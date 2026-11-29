# If-Match và kiểm soát cập nhật đồng thời

Hãy tưởng tượng hai người cùng mở trang chỉnh sửa một cuốn sách. Người A đổi tên thành “Revised” rồi lưu. Người B vẫn đang nhìn bản cũ, đổi tên thành “Mine” và nhấn lưu sau đó. Nếu server chấp nhận cả hai lần ghi mà không kiểm tra phiên bản, thay đổi của A có thể **bị ghi đè âm thầm**. Đây là lỗi **lost update** — một vấn đề cập nhật đồng thời thường gặp trong API.

HTTP cung cấp một cách để client nói rõ **“chỉ thực hiện thao tác này nếu biểu diễn hiện tại vẫn đúng phiên bản tôi đã đọc”**: request field **`If-Match`**. Client nhận **ETag mạnh (strong ETag)** từ response trước, lưu nguyên giá trị, rồi gửi lại ETag đó trong request `PUT`, `PATCH` hoặc một method thích hợp khác. Server kiểm tra điều kiện **trước khi thực hiện thao tác**. Nếu validator không còn khớp, server thông thường trả **`412 Precondition Failed`** thay vì ghi đè dữ liệu mới.

Bài học tập trung vào cách sử dụng `If-Match` trong hành trình HTTP request–response: URL xác định tài nguyên, method thể hiện ý định ghi, header mang validator, body mang dữ liệu đề nghị cập nhật, status phản ánh kết quả, và server phải kết hợp điều kiện với **cơ chế cập nhật nhất quán ở tầng lưu trữ**. Cách hiểu này áp dụng trên HTTP/1.1, HTTP/2 và HTTP/3.

**Sau khi học, bạn có thể:**

1. Giải thích lost update và vì sao một request `PUT` bình thường không tự ngăn được lỗi này.
2. Đọc đúng cú pháp `If-Match`, phép **strong comparison**, danh sách ETag và ký hiệu `*`.
3. Theo dõi luồng `GET → ETag → PUT/PATCH + If-Match → 2xx/412`.
4. Phân biệt `412` với `409`, `428`, `304` và các lỗi HTTP khác.
5. Thiết kế thao tác kiểm tra phiên bản và cập nhật dữ liệu **nguyên tử/nhất quán**, không chỉ “đọc trước rồi ghi sau”.
6. Thực hành bằng `curl`, Java HttpClient và tình huống xử lý xung đột.

## 1. Lost update: lỗi gì xảy ra nếu không kiểm tra phiên bản?

Xét tài nguyên `/books/7` đang có biểu diễn:

```json
{"id":7,"name":"Book"}
```

Đồng thời:

1. **Client A** gọi `GET /books/7` và nhận tên `Book`.
2. **Client B** cũng gọi `GET /books/7` và nhận cùng tên `Book`.
3. A cập nhật thành `Revised`. Server lưu thành công.
4. B, không biết thay đổi của A, cập nhật từ bản mình đang xem thành `Mine`.
5. Nếu server ghi thẳng yêu cầu của B, tên `Revised` của A bị mất.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /books/7
    S-->>A: 200, name=Book
    B->>S: GET /books/7
    S-->>B: 200, name=Book
    A->>S: PUT name=Revised (không có điều kiện)
    S-->>A: 204, đã lưu
    B->>S: PUT name=Mine (không có điều kiện)
    S-->>B: 204, đã lưu
    Note over S: Thay đổi của A có thể đã bị ghi đè
```

**Vấn đề không nằm ở độ nhanh của HTTP.** Kể cả tất cả request đều đúng cú pháp, TLS hoạt động tốt và mọi response đều là `2xx`, nghiệp vụ vẫn sai vì B ghi trên **trạng thái đã lỗi thời** (*stale state*).

### 1.1. Vì sao `PUT` idempotent vẫn có thể gây lost update?

Theo HTTP semantics, `PUT` là **idempotent**: nhiều request `PUT` giống nhau liên tiếp có cùng hiệu ứng dự định như một request đó, nếu xét theo ngữ nghĩa method. Nhưng idempotency **không đồng nghĩa kiểm soát cập nhật đồng thời** giữa **những request khác nhau từ các client khác nhau**.

- A gửi `PUT` với nội dung `Revised`.
- B gửi `PUT` với nội dung `Mine`.
- Hai nội dung **khác nhau**; server không thể tự biết B đã xem bản trước khi A sửa nếu client không mang thông tin phiên bản.

`If-Match` giúp client đưa **precondition về phiên bản** vào request, còn server chịu trách nhiệm kiểm tra đúng điều kiện ấy.

## 2. ETag mạnh: thông tin phiên bản mà client nhận từ response

Để sử dụng `If-Match`, client thường đọc ETag từ một response trước đó:

**Request:**

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v3"
Cache-Control: no-cache
Content-Length: 22

{"id":7,"name":"Book"}
```

Đọc từng thành phần:

| Thành phần | Vai trò |
| --- | --- |
| `GET` | Lấy biểu diễn hiện tại của tài nguyên đích |
| `/books/7` cùng `Host` | Xác định tài nguyên mà client đang đọc |
| `200 OK` | Request thành công và trả representation content |
| `Content-Type: application/json` | Mô tả representation JSON |
| `{"id":7,"name":"Book"}` | Body dài **22 byte ASCII** |
| `ETag: "book-7-v3"` | **Strong entity tag** của selected representation |
| `Cache-Control: no-cache` | Response có thể được lưu nếu quy tắc cho phép nhưng phải được xác thực lại trước khi tái sử dụng theo phạm vi chỉ dẫn |

ETag là **validator**, không phải mật khẩu, token xác thực hay chữ ký số. Phần bên trong dấu nháy kép là **opaque**: client không tự giải nghĩa `book-7-v3` thành một lệnh “version = 3” rồi suy đoán validator tương lai. Client phải **lưu nguyên giá trị**, kể cả dấu nháy.

### 2.1. Strong ETag khác weak ETag

```http
ETag: "book-7-v3"
```

là **strong ETag** theo cú pháp, còn:

```http
ETag: W/"book-7-v3"
```

là **weak ETag**. Đây là **hai ví dụ tách biệt**, không phải hai field có thể gộp tùy ý.

Strong validator phải phản ánh sự khác nhau của representation data theo yêu cầu mạnh của HTTP. Weak validator có thể coi các biểu diễn khác byte nhưng tương đương ý nghĩa là cùng một nhóm. **`If-Match` dùng phép so sánh mạnh**, nên không được bỏ `W/` để “nâng cấp” weak ETag thành strong ETag.

### 2.2. Selected representation là phạm vi cần so sánh

Một URI có thể có nhiều biểu diễn do `Accept`, `Accept-Language` hoặc `Accept-Encoding`, chẳng hạn JSON/HTML hoặc bản gzip/identity. Validator thuộc **selected representation** trong ngữ cảnh request.

Do đó, khi thiết kế API:

- Không dùng một strong tag giống hệt cho hai representation data khác byte theo cách vi phạm yêu cầu strong validator.
- Nếu server biến đổi representation data, phải bảo đảm validator vẫn đại diện đúng cho biểu diễn mà client nhận.
- Không lấy ETag từ một URI khác rồi suy rằng nó kiểm chứng được `/books/7`.
- Cache còn phải xét `Vary` và những điều kiện lựa chọn response, không chỉ ETag.

## 3. Cú pháp If-Match và quy tắc strong comparison

`If-Match` là **request field**. Giá trị có thể là một entity tag, **danh sách entity tags**, hoặc ký hiệu đặc biệt `*`.

```http
If-Match: "book-7-v3"
```

```http
If-Match: "book-7-v2", "book-7-v3"
```

```http
If-Match: *
```

Ba khối trên là **ba lựa chọn độc lập**, không phải yêu cầu gửi cả ba trong cùng một request.

### 3.1. Điều kiện có ý nghĩa gì?

Với danh sách ETag, `If-Match` về cơ bản hỏi:

> “Có ít nhất một entity tag tôi gửi **khớp mạnh** với entity tag của selected representation hiện tại không?”

- Nếu **ít nhất một** tag khớp theo strong comparison, điều kiện **thỏa**.
- Nếu **không có** tag nào khớp, điều kiện **không thỏa**.
- Điều kiện thỏa **không bảo đảm** việc cập nhật sẽ thành công: còn các kiểm tra khác như quyền truy cập, định dạng body, ràng buộc nghiệp vụ và tình trạng tài nguyên.

### 3.2. Bảng phép so sánh mạnh

| ETag hiện tại | Một ETag trong `If-Match` | Strong comparison | Ý nghĩa |
| --- | --- | --- | --- |
| `"v3"` | `"v3"` | **Khớp** | Có thể tiếp tục xử lý nếu các điều kiện khác cho phép |
| `"v3"` | `"v4"` | Không khớp | Precondition thất bại nếu được đánh giá |
| `W/"v3"` | `"v3"` | Không khớp | Một phía là weak tag |
| `"v3"` | `W/"v3"` | Không khớp | Một phía là weak tag |
| `W/"v3"` | `W/"v3"` | Không khớp | **Hai weak ETag không khớp mạnh**, dù opaque giống |
| `"V3"` | `"v3"` | Không khớp | Opaque tag phân biệt hoa/thường |

**Strong comparison yêu cầu cả hai tag đều strong và phần opaque giống hệt nhau.** Nó không phải phép so “gần giống”, không tự bỏ tiền tố `W/` và không tự chuẩn hóa chữ hoa/thường.

**Phân biệt với `If-None-Match`:** field đó dùng **weak comparison**, phù hợp cho revalidation cache của `GET`. Không đổi hai field cho nhau vì tên nghe gần giống:

| Field | Câu hỏi cần trả lời | Phép so ETag | Trường hợp thường gặp |
| --- | --- | --- | --- |
| `If-Match: "v3"` | Selected representation **vẫn khớp** v3 chứ? | **Strong** | Cập nhật có điều kiện, ngăn lost update |
| `If-None-Match: "v3"` | Selected representation **không khớp** v3 chứ? | **Weak** | Conditional GET/cache revalidation |
| `If-None-Match: *` | Có **không** tồn tại biểu diễn hiện tại? | Kiểm tra tồn tại | `PUT` chỉ tạo khi chưa có |

## 4. Luồng cập nhật thành công: GET v3 → PUT If-Match v3

Giả sử client A đã đọc response với ETag `"book-7-v3"`. Client A muốn thay thế representation theo ngữ nghĩa `PUT`:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"name":"Revised"}
```

**Giải thích từng phần:**

1. Method `PUT` yêu cầu server tạo hoặc thay thế trạng thái tài nguyên đích bằng representation data trong request theo ngữ nghĩa PUT của API.
2. Request target `/books/7` và `Host` xác định tài nguyên cần cập nhật.
3. `If-Match: "book-7-v3"` là **precondition** kiểm tra biểu diễn hiện tại trước khi ghi.
4. `Content-Type: application/json` cho biết request content được gửi ở dạng JSON.
5. Body `{"id":7,"name":"Revised"}` dài **25 byte ASCII**, khớp `Content-Length: 25`.

Nếu selected representation hiện tại còn khớp mạnh với `"book-7-v3"`, server có thể thực hiện cập nhật, đáp ứng các điều kiện khác, rồi trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

**`204 No Content`** có nghĩa thao tác thành công và response không có content. Dòng trống kết thúc header section cũng kết thúc response; **không thêm `Content-Length` vào response `204` của HTTP/1.1**.

Server có thể chọn một status thành công khác (ví dụ `200` với representation) tùy hợp đồng API. Không giả định mọi `PUT` thành công đều phải trả `204`.

### 4.1. Lấy lại phiên bản mới

Sau cập nhật, một request `GET` mới có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v4"
Content-Length: 25

{"id":7,"name":"Revised"}
```

ETag mới `"book-7-v4"` là ví dụ server thay validator sau khi dữ liệu biểu diễn thay đổi. **Client không tự suy ra giá trị v4**: nó phải lấy validator thật từ response do server cung cấp.

**Lưu ý RFC 9110 về `PUT`:** Server chỉ được gửi validator như `ETag` hoặc `Last-Modified` trong response thành công của `PUT` khi đáp ứng điều kiện chuẩn về việc lưu representation data **không biến đổi** và validator phản ánh biểu diễn mới. Vì thế ví dụ response `204` ở trên **không tự phát ETag mới**; một lần `GET` có thể lấy bản mới và validator chắc chắn tương ứng.

## 5. Luồng xung đột: client B giữ ETag cũ → 412

Giả sử cùng lúc A và B đã nhận ETag `"book-7-v3"`. Sau khi A cập nhật thành công, ETag hiện tại của server đã đổi thành `"book-7-v4"`. B vẫn gửi:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Mine"}
```

Server so sánh:

```text
Current selected representation ETag: "book-7-v4"
Client If-Match:                    "book-7-v3"
Strong comparison:                 KHÔNG KHỚP
```

Kết quả thông thường:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**`412` nghĩa là precondition gửi trong request không thỏa**. Server không thực hiện thao tác ghi mà precondition đã thất bại theo quy tắc, nên thay đổi của A không bị B ghi đè một cách âm thầm.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /books/7
    S-->>A: 200 + ETag "v3"
    B->>S: GET /books/7
    S-->>B: 200 + ETag "v3"
    A->>S: PUT + If-Match "v3" + Revised
    Note over S: Kiểm tra v3 và ghi nhất quán
    S-->>A: 204 No Content
    Note over S: Biểu diễn mới có ETag "v4"
    B->>S: PUT + If-Match "v3" + Mine
    S-->>B: 412 Precondition Failed
    Note over B: Tải lại bản hiện tại và giải quyết xung đột
```

### 5.1. Client nên làm gì sau `412`?

Một luồng an toàn:

1. **Không tự động bỏ `If-Match` rồi gửi lại `PUT`.** Làm vậy có thể hủy chính cơ chế bảo vệ.
2. **Đọc lại tài nguyên** bằng một request thích hợp để lấy representation hiện tại và validator mới.
3. **So sánh bản người dùng đã chỉnh với bản server vừa trả**. Có thể hiển thị xung đột, yêu cầu người dùng chọn, hoặc áp dụng thuật toán hợp nhất được API cho phép.
4. **Chỉ khi đã quyết định cách giải quyết**, gửi một request có điều kiện mới với ETag tương ứng.
5. Nếu gặp xung đột lần nữa, xử lý lại thay vì âm thầm ghi đè.

`412` có thể trả body giải thích lỗi theo hợp đồng API; ví dụ trên chỉ chọn `Content-Length: 0` để làm rõ status. **Không coi body rỗng ở `412` là một response `304`**.

## 6. If-Match: * và danh sách nhiều ETag

### 6.1. Dấu sao kiểm tra có biểu diễn hiện tại

```http
If-Match: *
```

Ký hiệu `*` **không phải** literal entity tag `"*"`. Nó có nghĩa điều kiện chỉ thỏa nếu origin có **biểu diễn hiện tại của tài nguyên đích** theo ngữ nghĩa HTTP.

Ví dụ một request chỉ cho phép thao tác với tài nguyên đã có:

```http
DELETE /books/7 HTTP/1.1
Host: api.example.test
If-Match: *

```

Nếu có biểu diễn hiện tại, precondition này thỏa; server còn phải quyết định có cho phép xóa hay không. Nếu **không có biểu diễn hiện tại** và server đánh giá precondition, điều kiện thất bại.

**Hạn chế quan trọng:** `If-Match: *` chỉ kiểm tra sự hiện diện, **không kiểm tra “vẫn là phiên bản tôi vừa đọc”**. Nó không thay thế một strong ETag cụ thể khi mục tiêu là chống lost update.

### 6.2. Danh sách nhiều tag

```http
If-Match: "book-7-v2", "book-7-v3"
```

Nếu selected representation hiện tại có strong ETag `"book-7-v3"`, **một phần tử trong danh sách khớp mạnh là đủ** để precondition thỏa. Nếu hiện tại là `"book-7-v4"` thì không có phần tử nào khớp.

Không gửi danh sách khi ứng dụng thực sự chỉ biết **một phiên bản đã dùng để chỉnh sửa** mà không có lý do chính đáng. Với kiểm soát cập nhật đồng thời, một ETag cụ thể thường khiến ý nghĩa của request rõ ràng hơn.

### 6.3. So sánh `If-Match: *` với `If-None-Match: *`

| Điều kiện | Ý nghĩa | Trường hợp điển hình |
| --- | --- | --- |
| `If-Match: *` | Chỉ xử lý nếu **có biểu diễn hiện tại** | Xóa/sửa chỉ khi tài nguyên còn hiện diện |
| `If-None-Match: *` | Chỉ xử lý nếu **không có biểu diễn hiện tại** | `PUT` tạo mới mà không ghi đè |
| `If-Match: "v3"` | Chỉ xử lý nếu **selected representation khớp mạnh v3** | Sửa đúng phiên bản đã đọc |

Ví dụ cùng URI có tài nguyên nhưng đã đổi từ `v3` thành `v4`: `If-Match: *` vẫn có thể thỏa, trong khi `If-Match: "v3"` **không thỏa**.

## 7. Điều kiện ghi phải được kiểm tra nguyên tử với thao tác cập nhật

Chỉ viết code “đọc ETag → so sánh → ghi dữ liệu” **chưa đủ** để chống lost update nếu ba bước ấy không được đồng bộ.

### 7.1. Lỗi race condition dù có If-Match

```text
T0: Server xử lý A, đọc current ETag = "v3".
T1: Server xử lý B, đọc current ETag = "v3".
T2: A so If-Match "v3" -> khớp.
T3: B so If-Match "v3" -> khớp.
T4: A ghi tên "Revised", trạng thái thành v4.
T5: B ghi tên "Mine", trạng thái thành v5.
KẾT QUẢ: thay đổi của A vẫn bị ghi đè.
```

Ở đây cả hai request **đã gửi precondition**, nhưng server kiểm tra và ghi **không nhất quán**, nên vẫn gây lost update.

### 7.2. So sánh và ghi trong cùng một thao tác nhất quán

Một cách triển khai là **compare-and-swap** ở tầng lưu trữ, ví dụ cột `version` trong database và một cập nhật SQL có điều kiện:

```sql
-- Ví dụ minh họa; :... là tham số do tầng truy cập dữ liệu truyền vào
UPDATE books
SET name = :new_name,
    version = version + 1
WHERE id = :book_id
  AND version = :expected_version;
```

Nếu ảnh hưởng đúng **một hàng**, điều kiện version khớp tại thời điểm ghi và cập nhật đã được thực hiện theo cơ chế nguyên tử của database. Nếu **không cập nhật hàng nào**, server phải xác định nguyên nhân thích hợp: phiên bản đã đổi, tài nguyên không tồn tại, hoặc trạng thái khác. Với precondition `If-Match` không thỏa được đánh giá, response thường là `412`.

**Không mặc định ETag phải trùng chuỗi số version của database.** Tầng API có thể ánh xạ một strong ETag sang version nội bộ, nhưng phải đảm bảo quan hệ đó phản ánh **selected representation** và mọi thay đổi có ý nghĩa với tính mạnh của validator.

### 7.3. Mẫu xử lý phía server

```text
1. Xác thực request và kiểm tra quyền truy cập thích hợp.
2. Xác định tài nguyên đích và selected representation.
3. Kiểm tra cú pháp/giá trị If-Match theo HTTP semantics.
4. Thực hiện so sánh strong ETag và cập nhật trạng thái một cách
   nguyên tử/nhất quán với các thao tác ghi cạnh tranh.
5. Nếu precondition thất bại: không thực hiện ghi, trả 412
   (trừ ngoại lệ cụ thể của RFC 9110 khi kết quả đã được áp dụng).
6. Nếu điều kiện thỏa và ghi thành công: trả 2xx thích hợp.
7. Quản lý validator của representation mới cho những lần đọc tiếp theo.
```

Việc **khóa tài nguyên, transaction, optimistic locking, version column hoặc CAS** là lựa chọn triển khai. HTTP quy định ngữ nghĩa precondition, **không tự cung cấp transaction của database**. Nếu thao tác ảnh hưởng nhiều bảng hoặc nhiều tài nguyên, server còn phải bảo vệ các ràng buộc nhất quán liên quan.

### 7.4. Không phải mọi loại xung đột đều là lost update

Ví dụ còn đủ version nhưng số lượng tồn kho không đáp ứng một đơn đặt hàng. Đây có thể là **xung đột nghiệp vụ** được API phản ánh bằng `409 Conflict` hoặc status thích hợp khác, **không nhất thiết** là precondition `If-Match` thất bại. Điều kiện HTTP là một lớp bảo vệ, không thay thế validation và transaction nghiệp vụ.

## 8. Phân biệt 412, 428, 409, 304 và các status thường gặp

| Status | Ngữ nghĩa chính | Khi nào liên quan tới If-Match? |
| --- | --- | --- |
| **`200 OK`** | Thành công, response có thể mang biểu diễn kết quả | Cập nhật thành công và API trả content |
| **`204 No Content`** | Thành công, không có response content | Cập nhật thành công mà không trả body |
| **`201 Created`** | Thành công, một hoặc nhiều tài nguyên được tạo | Có thể xuất hiện khi điều kiện thích hợp và method tạo tài nguyên |
| **`412 Precondition Failed`** | Một precondition trong request không thỏa | **Kết quả thông thường khi If-Match thất bại** |
| **`428 Precondition Required`** | Server yêu cầu request có precondition | Request thiếu điều kiện mà chính sách API bắt buộc |
| **`409 Conflict`** | Xung đột với trạng thái hiện tại của tài nguyên | Có thể là xung đột nghiệp vụ dù If-Match thỏa |
| **`304 Not Modified`** | Revalidation trên `GET`/`HEAD`, không trả content | **Không phải** status cho If-Match thất bại |
| **`401/403`** | Vấn đề xác thực/ủy quyền | If-Match **không cấp quyền** |
| **`404 Not Found`** | Không tìm thấy hoặc không muốn tiết lộ biểu diễn hiện tại | Precondition không mặc nhiên có ưu tiên hơn lỗi này |

### 8.1. Nếu server bắt buộc If-Match nhưng client quên gửi

Một API có chính sách **“mọi PUT/PATCH phải kèm precondition”** có thể trả:

```http
HTTP/1.1 428 Precondition Required
Content-Length: 0

```

Đây là một status từ RFC 6585. **`428` khác `412`**:

- `428`: server yêu cầu **có precondition**, nhưng request không đáp ứng chính sách đó.
- `412`: request có điều kiện được đánh giá, nhưng **điều kiện không thỏa**.

Việc có bắt buộc field hay dùng status `428` là **quyết định thiết kế API**, không phải quy tắc tất cả HTTP servers đều phải yêu cầu `If-Match`.

### 8.2. Precondition không bỏ qua xác thực/ủy quyền

Một request `PUT` với `If-Match: "v3"` **không được phép tự vượt qua** `401 Unauthorized`, `403 Forbidden`, kiểm tra media type hoặc ràng buộc nghiệp vụ. RFC 9110 quy định việc đánh giá conditional request sau khi xét request sẽ được xử lý ra sao **nếu bỏ precondition**.

Do đó, không được kết luận “mọi request có ETag cũ luôn trả 412” khi chúng có thể bị từ chối hợp lệ bởi những điều kiện khác trước đó.

## 9. Thứ tự ưu tiên các precondition

Nếu client gửi nhiều trường điều kiện, server phải tuân thủ thứ tự đánh giá trong RFC 9110 thay vì so tùy ý.

| Tình huống | Quy tắc nổi bật |
| --- | --- |
| Có `If-Match` | Đánh giá theo **strong comparison** ở vị trí ưu tiên cao |
| Có cả `If-Match` và `If-Unmodified-Since` | **Bỏ qua `If-Unmodified-Since`** |
| Không có `If-Match` nhưng có `If-Unmodified-Since` | Có thể đánh giá điều kiện thời gian khi thích hợp |
| Có `If-None-Match` | Đánh giá theo **weak comparison**, và bỏ qua `If-Modified-Since` nếu cùng hiện diện |
| Có `If-Range` với `Range` | Quy tắc riêng cho gửi byte range, sau các điều kiện liên quan |

Ví dụ:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Mine"}
```

Với request này, nếu `If-Match` có mặt, server **bỏ qua `If-Unmodified-Since`**, không xét ngày để tìm cách chấp nhận một request đã thất bại khi so ETag.

**Vì sao nên ưu tiên ETag mạnh?** HTTP-date như `Last-Modified` có độ phân giải **một giây**. Nếu hai lần sửa xảy ra trong cùng một giây, phép so thời gian có thể bỏ sót thay đổi. Một strong ETag được quản lý đúng thường phù hợp hơn cho kiểm soát cập nhật đồng thời.

## 10. Retry, timeout và trường hợp thao tác đã được áp dụng

Hãy xét client gửi `PUT` với `If-Match: "v3"`, server ghi thành công thành v4, nhưng **kết nối ngắt trước khi client đọc response**. Client không biết request đã hoàn thành hay chưa và gửi lại cùng request.

Trong lần lặp:

- Current ETag có thể đã là `"v4"`, nên `If-Match: "v3"` **không còn khớp**.
- Theo mặc định, server sẽ **không ghi tiếp** và trả `412` nếu precondition thất bại.
- RFC 9110 cho phép một **ngoại lệ hẹp**: origin có thể trả **một status thành công 2xx** nếu đã xác minh rằng **thay đổi trạng thái đã được áp dụng** và trạng thái cuối của tài nguyên tương ứng với điều request yêu cầu.
- Trong ngoại lệ đó, server **không được gửi validator field trong 2xx**, trừ khi có thể xác minh request là bản lặp của thay đổi ngay trước đó do cùng user agent thực hiện theo quy tắc chuẩn.

**Không suy rằng `412` sau timeout chứng minh lần ghi đầu thất bại.** Nó có thể là kết quả của lần ghi đầu đã thành công, hoặc do một client khác cập nhật. Client cần kiểm tra trạng thái hiện tại, sử dụng transaction/operation ID của ứng dụng nếu thích hợp, và tránh retry mù quáng.

### 10.1. PUT, PATCH và idempotency không phải “exactly once”

- `PUT` có ngữ nghĩa idempotent, nhưng những lần retry có **precondition** vẫn có thể trả status khác nhau sau khi trạng thái đã đổi.
- `PATCH` không mặc định idempotent; dùng `If-Match` có thể giúp tránh áp dụng một patch dựa trên phiên bản cũ, nhưng **không tự bảo đảm exactly-once**.
- API xử lý tiền, kho hàng hoặc các sự kiện không thể đảo ngược còn có thể cần **idempotency key**, transaction và cơ chế đối soát riêng.

**Kết luận:** `If-Match` bảo vệ điều kiện phiên bản của tài nguyên; nó không thay toàn bộ cơ chế xử lý retry, mất kết nối và nghiệp vụ phân tán.

## 11. Cache, content negotiation và validator sau cập nhật

### 11.1. If-Match không phải conditional GET để tiết kiệm body

Một conditional `GET` thường dùng:

```http
If-None-Match: "book-7-v3"
```

Khi selected representation chưa đổi, server có thể trả `304 Not Modified` và cache dùng bản đã lưu. Trong khi đó:

```http
If-Match: "book-7-v3"
```

nghĩa là **yêu cầu selected representation hiện tại phải khớp mạnh**; khi không khớp, kết quả thông thường là `412`, **không phải `304`**.

| Nhu cầu | Field ưu tiên | Kết quả hay gặp |
| --- | --- | --- |
| Tránh gửi lại representation không đổi | `GET` + `If-None-Match` | `304` hoặc `200` với content mới |
| Tránh mất cập nhật khi ghi | `PUT/PATCH` + `If-Match` | `2xx` hoặc `412` |
| Chỉ tạo khi URI chưa có biểu diễn | `PUT` + `If-None-Match: *` | `201` hoặc `412` |

### 11.2. Biến thể gzip/identity và strong validator

Giả sử cùng URI trả JSON identity hoặc bản gzip tùy `Accept-Encoding`. Hai selected representations có **representation data khác byte**. Server phải quản lý strong ETag phù hợp với yêu cầu đồng nhất biểu diễn, không dùng một tag mạnh giống nhau tùy tiện.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "book-7-json-identity-v3"
Content-Length: 22

{"id":7,"name":"Book"}
```

Một response gzip sẽ có `Content-Encoding: gzip` và byte body đã mã hóa khác; khi cấp strong validator, server phải quản lý tag tương ứng. Nếu client mang ETag của một biến thể sang request chọn biến thể khác, kết quả so sánh có thể không như mong đợi.

**Trong API**, nên thiết kế quy tắc validator rõ ràng cho tài nguyên có nhiều representations, đồng thời đảm bảo việc lưu và gửi dữ liệu có `Content-Type`/`Content-Encoding`/`Vary` nhất quán.

### 11.3. Cache cần xử lý thay đổi sau request ghi

Khi một request không an toàn như `PUT` hoặc `PATCH` thành công, các cache liên quan phải xét quy tắc **invalidating stored responses** theo RFC 9111. Một ETag mới **không tự làm** mọi bản cache ở mọi proxy/CDN lập tức được làm mới nếu hệ thống không áp dụng đúng cơ chế invalidation.

Không đồng nhất **conditional write** với **cache validation**:

- Conditional write dùng phiên bản để quyết định có được thay đổi trạng thái không.
- Cache validation dùng validator để quyết định có thể tái sử dụng một representation đã lưu mà không chuyển lại content không.

Hai cơ chế bổ trợ nhau nhưng bảo vệ những vấn đề khác nhau.

## 12. Đọc thông điệp If-Match trên HTTP/1.1, HTTP/2 và HTTP/3

### 12.1. HTTP/1.1: request line, fields, CRLF và body

Một request trong HTTP/1.1 trên đường truyền có dạng logic:

```text
PUT /books/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "book-7-v3"\r\n
Content-Type: application/json\r\n
Content-Length: 22\r\n
\r\n
{"id":7,"name":"Mine"}
```

Mỗi `\r\n` biểu diễn **hai byte CR và LF**. Dòng trống sau `Content-Length` kết thúc header section; sau đó bên nhận đọc chính xác **22 byte** body trong ví dụ.

**Không gộp sai framing:** `If-Match` không xác định độ dài body, cũng không thay thế `Content-Length` hay các quy tắc chunked. Trường hợp truyền thiếu byte hoặc sai ranh giới message là lỗi giao thức/truyền tải, không phải một lỗi `412` của precondition.

### 12.2. HTTP/2 và HTTP/3: cùng semantics, khác wire format

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method và target | Request line và `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| If-Match | Field line kết thúc CRLF | Field `if-match` trong HEADERS block (HPACK) | Field `if-match` trong HEADERS block (QPACK) |
| Request content | Message body theo HTTP/1.1 framing | DATA frames trên HTTP/2 stream | DATA frames trên QUIC request stream |
| Response status `412` | `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| Response status `204` | `HTTP/1.1 204 No Content` | `:status: 204` | `:status: 204` |
| Strong comparison | Theo RFC 9110 | **Không đổi** | **Không đổi** |

Biểu diễn logic trên HTTP/2/3 (**không phải byte nguyên dạng trên mạng**):

```text
REQUEST HEADERS:
  :method: PUT
  :scheme: https
  :authority: api.example.test
  :path: /books/7
  if-match: "book-7-v3"
  content-type: application/json
  content-length: 22
REQUEST DATA:
  {"id":7,"name":"Mine"}

RESPONSE HEADERS:
  :status: 412
  content-length: 0
```

HTTP/2 dùng frames/streams trên TCP, HTTP/3 dùng QUIC streams. Nhiều request đồng thời có thể nằm trên nhiều stream, nhưng **multiplexing không tự bảo vệ một bản ghi khỏi lost update**. Server vẫn phải thực thi precondition và thao tác ghi nhất quán.

## 13. Thực hành với curl trên môi trường thử nghiệm

Các lệnh sau dùng endpoint giả định `http://localhost:8080/books/7`. Chúng chỉ chạy nếu bạn có server/API thử nghiệm phù hợp; **không dùng PUT trên dữ liệu sản xuất nếu chưa xác nhận quyền và tác động**.

### 13.1. Đọc ETag ban đầu

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/books/7
```

Tìm response `ETag`. Nếu server cung cấp `W/"..."`, đó là weak ETag và **không thể dùng như strong ETag trong `If-Match`**.

### 13.2. Gửi PUT kèm validator

```bash
curl --http1.1 -i -v -X PUT \
  -H 'If-Match: "book-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"name":"Revised"}' \
  http://localhost:8080/books/7
```

Giá trị `"book-7-v3"` chỉ là ví dụ: phải thay bằng **ETag thật** server đã trả cho biểu diễn client đọc. Body mẫu dài **25 byte ASCII**. Nếu validator vẫn khớp, server có thể trả `2xx`. Nếu không khớp, thường nhận `412`.

### 13.3. Mô phỏng hai client tranh chấp

1. Dùng hai client (hoặc hai terminal) **đọc cùng phiên bản** và ghi nhận cùng ETag.
2. Client A gửi `PUT` kèm ETag ấy; kiểm tra status thành công.
3. Client B gửi `PUT` **với ETag cũ** và nội dung khác.
4. Kiểm tra B nhận `412` nếu server hỗ trợ đúng cơ chế.
5. Gọi `GET` mới, xác nhận nội dung của A không bị B ghi đè.

**Trên Windows PowerShell:** Dùng `curl.exe` và chỉnh cách trích dẫn JSON/header phù hợp với shell. Không công khai log có `Authorization`, cookie, token hoặc dữ liệu riêng tư.

## 14. Java 11+: GET lấy ETag, PUT có If-Match và xử lý 412

Đoạn Java sau minh họa **client-side optimistic concurrency**: lấy ETag từ `GET`, gửi `PUT` kèm validator, phân biệt success và conflict. Chương trình không tự tạo server, không giả định endpoint thật sự tồn tại, và không tự động retry khi gặp `412`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfMatchUpdateExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/books/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest get = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> initial = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (initial.statusCode() != 200) {
            System.out.println("Cannot read: HTTP " + initial.statusCode());
            return;
        }

        String etag = initial.headers().firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Need a strong ETag for If-Match.");
            return;
        }

        String json = "{\"id\":7,\"name\":\"Revised\"}";
        HttpRequest put = HttpRequest.newBuilder(uri)
                .header("If-Match", etag) // Giữ nguyên dấu nháy và opaque tag
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update succeeded.");
                break;
            case 412:
                System.out.println("Stale version: reload and resolve conflict.");
                // KHÔNG tự bỏ If-Match rồi gửi lại dữ liệu cũ.
                break;
            case 428:
                System.out.println("Server requires an acceptable precondition.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Giới hạn của ví dụ:** Không có cơ chế hợp nhất dữ liệu hoặc quản lý cache đầy đủ. Code chỉ bảo đảm **client gửi precondition đúng cú pháp**; việc ngăn lost update thực sự phụ thuộc **server đánh giá strong ETag và cập nhật nguyên tử**. Nếu endpoint trả `200` với body lỗi do hợp đồng không chuẩn hoặc trả một status thành công khác, client còn phải tuân theo API contract thực tế.

## 15. Checklist thiết kế và chẩn đoán lỗi

| Triệu chứng | Điều cần kiểm tra | Cách hiểu đúng |
| --- | --- | --- |
| `PUT` trả `412` | Current ETag đã đổi? Request dùng đúng tag/URI/biến thể? | Precondition không thỏa, không tự ghi đè |
| `If-Match: W/"v3"` luôn không khớp | Weak vs strong comparison | Weak ETag không khớp mạnh |
| Hai client đều cập nhật thành công rồi mất dữ liệu | Server có CAS/transaction gắn kiểm tra với ghi? | Chỉ kiểm tra trước rồi ghi sau vẫn có race |
| `If-Match: *` cho phép ghi đè v4 dù client đọc v3 | Dấu sao chỉ kiểm tra sự hiện diện | Không dùng `*` để chống lost update |
| `PUT` thiếu If-Match trả `428` | API có chính sách bắt buộc precondition? | `428` khác `412` |
| `PUT` có If-Match đúng vẫn trả `409` | Ràng buộc nghiệp vụ hay trạng thái khác? | Không phải mọi xung đột là ETag mismatch |
| Sau timeout, retry PUT với ETag cũ trả `412` | Lần đầu đã ghi thành công chưa? | Đọc lại trạng thái, không suy chắc thất bại |
| `GET` có `If-None-Match` trả `304` | Đây là cache revalidation | Không nhầm với `If-Match` khi ghi |
| API trả weak ETag nhưng yêu cầu If-Match | Thiết kế validator/phạm vi selected representation | Cần strong validator thích hợp |
| Body báo thiếu byte nhưng không có `412` | Framing/Content-Length hoặc stream reset | Lỗi truyền tải khác precondition |
| Kết quả thay đổi qua proxy hoặc CDN | Proxy chuyển HTTP version, cache/validator selection | Ngữ nghĩa phải giữ, nhưng các chặng khác nhau |
| ETag từ bản gzip không khớp bản identity | `Vary`, `Content-Encoding`, strong validators | Không tự coi hai biến thể byte khác nhau là đồng nhất |

**Trình tự đọc trace:** (1) URI và method; (2) ETag server đã cấp; (3) `If-Match` có đúng cú pháp, là strong hay weak, có dấu sao không; (4) selected representation hiện tại; (5) kết quả so sánh mạnh; (6) server có cập nhật nguyên tử không; (7) status; (8) body/framing; (9) bước khắc phục của client.

## 16. Bài tập tự kiểm tra có đáp án

**Câu 1.** Lost update là gì?

**Đáp án:** Một client ghi dựa trên bản đã lỗi thời và **ghi đè thay đổi mới** do client khác vừa lưu, khiến cập nhật trước bị mất mà không được xử lý như xung đột.

**Câu 2.** `If-Match` nằm ở request hay response? Validator ban đầu thường nằm ở đâu?

**Đáp án:** `If-Match` là **request field**. Client thường lấy validator từ **response field `ETag`** của một lần đọc trước.

**Câu 3.** Server có strong ETag `"v4"`, client gửi `If-Match: "v3"` với `PUT`. Kết quả thường là gì?

**Đáp án:** Strong comparison **không khớp**; server thông thường **không ghi** và trả **`412 Precondition Failed`**, khi request đủ điều kiện để đánh giá precondition.

**Câu 4.** Hai tag `W/"v3"` và `"v3"` có khớp trong `If-Match` không?

**Đáp án:** Không. `If-Match` dùng **strong comparison**, yêu cầu **cả hai tag đều strong** và opaque tag giống nhau.

**Câu 5.** `If-Match: "v2", "v3"` với current ETag `"v3"` cần cả hai phần tử khớp không?

**Đáp án:** Không. **Chỉ một entity tag khớp mạnh** trong danh sách là đủ để precondition thỏa.

**Câu 6.** `If-Match: *` có ngăn client ghi đè khi server đổi từ v3 sang v4 không?

**Đáp án:** Không chắc. Ký hiệu `*` chỉ yêu cầu **có biểu diễn hiện tại**, không ràng buộc một phiên bản cụ thể. Muốn chống lost update nên dùng **strong ETag đã đọc**.

**Câu 7.** Vì sao hai thao tác “kiểm tra current ETag” và “ghi dữ liệu” tách rời có thể vẫn gây lost update?

**Đáp án:** Một request khác có thể ghi **giữa hai thao tác**, khiến điều kiện đã kiểm tra không còn đúng tại thời điểm ghi. Cần transaction/CAS/optimistic locking nhất quán.

**Câu 8.** `PUT` thành công trả `204 No Content` có phải chứa JSON body dài 0 byte được tạo từ `null` không?

**Đáp án:** Không. `204` **không có response content**; không tự tạo JSON `null` hoặc `{}` từ việc không nhận body.

**Câu 9.** Phân biệt `412` và `428`.

**Đáp án:** `412` là **precondition không thỏa**; `428` là server **yêu cầu client gửi precondition** theo chính sách, nhưng request chưa đáp ứng.

**Câu 10.** Nếu một `PUT` thất bại vì ràng buộc tồn kho dù ETag vẫn khớp, có buộc phải trả `412` không?

**Đáp án:** Không. Có thể là xung đột nghiệp vụ, ví dụ `409 Conflict` theo hợp đồng API. `If-Match` không thay thế validation nghiệp vụ.

**Câu 11.** Nếu request có cả `If-Match` và `If-Unmodified-Since`, server ưu tiên field nào?

**Đáp án:** **`If-Match`**; khi field đó hiện diện, `If-Unmodified-Since` bị bỏ qua theo thứ tự precondition.

**Câu 12.** Sau timeout của `PUT`, client retry với cùng `If-Match` và nhận `412`. Có chắc lần `PUT` đầu thất bại không?

**Đáp án:** Không. Lần đầu có thể đã ghi thành công và đổi ETag. Cần kiểm tra trạng thái hiện tại hoặc dùng cơ chế đối soát/idempotency phù hợp.

**Câu 13.** Vì sao `PUT` là idempotent vẫn không tự ngăn lost update?

**Đáp án:** Idempotency nói về việc **lặp lại cùng một yêu cầu**, không bảo đảm hai yêu cầu khác nhau từ hai client không xung đột. Cần điều kiện phiên bản và xử lý nhất quán ở server.

**Câu 14.** `If-None-Match` và `If-Match` khác nhau thế nào?

**Đáp án:** `If-None-Match` yêu cầu **không khớp** (dùng weak comparison) và thường giúp kiểm chứng cache; `If-Match` yêu cầu **khớp mạnh** và thường bảo vệ cập nhật dựa trên phiên bản đã đọc.

**Câu 15.** Chuyển từ HTTP/1.1 sang HTTP/3 có giải quyết xung đột cập nhật giữa hai client không?

**Đáp án:** Không. HTTP/3 thay cách truyền bằng frames và QUIC streams, **không thay đổi ngữ nghĩa `If-Match`** và không tự cung cấp transaction dữ liệu.

## Ghi nhớ

- **`If-Match` là request precondition** cho phép client yêu cầu server chỉ thực hiện thao tác khi **selected representation hiện tại khớp** validator đã gửi.
- `If-Match` dùng **strong ETag comparison**. Weak tag `W/"..."` **không khớp** trong phép so sánh này; đừng bỏ `W/` hoặc tự bịa ETag mới.
- Với cập nhật đồng thời, dùng luồng **`GET → ETag mạnh → PUT/PATCH + If-Match → 2xx hoặc 412`**, rồi tải lại và giải quyết xung đột nếu nhận `412`.
- **`If-Match: *` chỉ kiểm tra sự tồn tại của biểu diễn hiện tại**, không bảo vệ một phiên bản cụ thể. Dấu sao của `If-None-Match` mang điều kiện ngược lại.
- **`412` là precondition thất bại**, **`428` là thiếu điều kiện theo chính sách**, còn `409` có thể là xung đột nghiệp vụ. `304` thuộc conditional GET/cache, không phải kết quả thông thường của If-Match thất bại.
- **Server phải gắn so sánh validator với thao tác ghi một cách nguyên tử/nhất quán.** Nếu chỉ đọc rồi kiểm tra rồi ghi tách rời, lost update vẫn có thể xảy ra.
- Retry sau timeout cần thận trọng: `412` ở lần retry **không chứng minh** lần ghi trước chưa từng thành công.
- HTTP/1.1, HTTP/2 và HTTP/3 **giữ cùng ngữ nghĩa If-Match**; chỉ khác cách biểu diễn thông điệp, framing và kết nối.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 về validators, §13.1.1 về `If-Match`, §13.2 về thứ tự precondition, §9.3.4 về `PUT` và validator, §15.5.13 về `412`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache validation, invalidation sau unsafe methods và `Vary`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, CRLF, Content-Length và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams và biểu diễn các HTTP fields.
