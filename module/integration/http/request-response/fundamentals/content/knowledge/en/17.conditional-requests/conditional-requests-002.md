# ETag mạnh, ETag yếu và phạm vi so sánh biểu diễn

Khi client gọi `GET /books/7`, server có thể trả JSON kèm một giá trị như `ETag: "book-7-v5"`. Lần sau, client gửi giá trị ấy trong `If-None-Match` để hỏi: *“Biểu diễn tôi đã lưu còn dùng được không?”* Nhưng nếu muốn cập nhật tài nguyên mà không ghi đè bản sửa của người khác, client lại dùng `If-Match`: *“Hãy ghi chỉ khi phiên bản hiện tại vẫn đúng là phiên bản tôi đã đọc.”*

**Cả hai trường đều dùng entity tag nhưng không so sánh theo cùng một cách.** HTTP phân biệt **ETag mạnh (strong ETag)** và **ETag yếu (weak ETag)**, đồng thời phân biệt **phép so sánh mạnh (strong comparison)** và **phép so sánh yếu (weak comparison)**. Sự khác biệt quan trọng nhất nằm ở việc cần biết **representation data có giống nhau ở mức byte hay chỉ tương đương về ý nghĩa**.

Bài học tập trung vào phạm vi của validator đối với **biểu diễn được chọn** (*selected representation*) trong một giao dịch HTTP: URL, method, status code, header, body, content negotiation, cache, range request và cập nhật có điều kiện. Các ví dụ minh họa bằng HTTP/1.1; ngữ nghĩa vẫn áp dụng cho HTTP/2 và HTTP/3.

## 1. Trước hết: ETag là gì và kiểm chứng cái gì?

**ETag** là một HTTP response field chứa **entity tag**, tức dấu hiệu do bên cung cấp tài nguyên tạo ra để kiểm chứng một biểu diễn. Ví dụ:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v5"
Cache-Control: max-age=60
Content-Length: 22

{"id":7,"name":"Book"}
```

Trong cặp message này:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Target URI** | `/books/7` và `Host: api.example.test` | Tài nguyên được yêu cầu |
| **Selected representation** | JSON của sách số 7 | Biểu diễn mà server chọn để đáp ứng request |
| **Representation metadata** | `Content-Type: application/json` | Cách diễn giải dữ liệu biểu diễn |
| **Representation data** | `{"id":7,"name":"Book"}` | 22 byte ASCII của biểu diễn ở ví dụ này |
| **Validator** | `ETag: "book-7-v5"` | Giá trị giúp kiểm tra tính tương ứng với biểu diễn |
| **Cache directive** | `Cache-Control: max-age=60` | Thông tin về khả năng sử dụng lại bản đã lưu |

ETag **không phải** tên một phương thức HTTP, status code, nội dung JSON, mật khẩu, hay mã định danh tài nguyên bắt buộc phải duy nhất trên toàn hệ thống. Giá trị bên trong ETag là **opaque** đối với client: không tự suy ra phiên bản số mấy, thời gian tạo hay hàm hash từ chữ `v5`.

**Phạm vi quan trọng:** ETag dùng để kiểm chứng **biểu diễn được chọn của tài nguyên đích** trong ngữ cảnh request. Không nên lấy ETag của một URI bất kỳ đem so với ETag URI khác rồi khẳng định hai tài nguyên hoặc hai bộ dữ liệu là một.

## 2. Cú pháp strong ETag và weak ETag

Hai ví dụ hợp lệ về cú pháp entity tag:

```http
ETag: "book-7-v5"
```

```http
ETag: W/"book-7-v5"
```

Đây là **hai ví dụ response field riêng**, không phải hai dòng cần gửi cùng lúc trong một response.

| Thành phần cú pháp | Strong ETag | Weak ETag |
| --- | --- | --- |
| Dạng thường gặp | `"v5"` | `W/"v5"` |
| Tiền tố `W/` | **Không có** | **Có**, đúng vị trí trước dấu nháy |
| Phần giá trị opaque | `v5` | `v5` |
| Vai trò | Dấu hiệu đủ mạnh để xác nhận tính đồng nhất cần thiết ở cấp representation data | Dấu hiệu có thể nhóm những biểu diễn khác byte nhưng được server đánh giá tương đương về ngữ nghĩa |
| Có thể dùng cho cache validation? | Có | Có |
| Phù hợp cho điều kiện kiểm tra đồng nhất tuyệt đối? | Có, khi dùng strong comparison đúng quy tắc | **Không** |

**Không bỏ tiền tố `W/`.** `W/"v5"` không được biến thành `"v5"` chỉ vì client muốn gửi một yêu cầu cập nhật. Việc bỏ `W/` là **thay đổi ngữ nghĩa của validator**.

### 2.1. Entity tag có dấu nháy kép và phân biệt chữ hoa/thường

```text
"Book-v5"       khác "book-v5"
W/"Book-v5"     khác W/"book-v5"
```

Dấu nháy kép thuộc **cú pháp entity tag**. Phần opaque bên trong có phân biệt hoa/thường. Không chuẩn hóa toàn bộ giá trị ETag bằng cách viết thường, cắt dấu nháy hoặc tách lấy phần sau dấu gạch nối. Việc tên field `ETag` và `etag` tương đương nhau về tên **không kéo theo** hai giá trị ETag trên sẽ tương đương.

Trong code, nên lưu và dùng lại nguyên giá trị trường do server trả về, ví dụ `"book-7-v5"`, thay vì tự xây dựng ETag từ số phiên bản nghiệp vụ.

### 2.2. ETag không bắt buộc là checksum mật mã

Server có thể sinh validator từ bộ đếm phiên bản, hash dữ liệu, version của đối tượng lưu trữ, hoặc cơ chế khác. HTTP không yêu cầu ETag phải là SHA-256, UUID, chữ ký số, hay một token bí mật. Một hash không được quản lý đúng **cũng không tự bảo đảm** validator đáp ứng yêu cầu strong nếu đầu vào hash không đại diện đúng cho representation data đang được cung cấp.

ETag không thay thế xác thực người dùng, `Authorization`, HTTPS hoặc kiểm tra toàn vẹn tải xuống bằng cơ chế chuyên dụng. Nó nhằm phục vụ **điều kiện HTTP và kiểm chứng biểu diễn**.

## 3. Strong validator: khi cần phân biệt thay đổi ở cấp byte

**Strong validator** phải thay đổi mỗi khi representation data thay đổi theo cách có thể quan sát được ở phần dữ liệu của một response `200 OK` cho `GET`, theo tiêu chí của HTTP. Với strong ETag, server phải bảo đảm việc dùng cùng một strong tag phù hợp với yêu cầu **đồng nhất representation data**.

Ví dụ hai representation data JSON:

```json
{"id":7,"name":"Book"}
```

và:

```json
{"id":7, "name":"Book"}
```

Ở cấp ứng dụng, hai JSON object có thể mang cùng thông tin, nhưng **byte khác nhau** do có một dấu cách sau dấu phẩy.

| Representation data | Độ dài ASCII | Kết quả parse JSON |
| --- | ---: | --- |
| `{"id":7,"name":"Book"}` | **22 byte** | Object có `id=7`, `name="Book"` |
| `{"id":7, "name":"Book"}` | **23 byte** | Object có `id=7`, `name="Book"` |

Nếu server trước đó dùng strong ETag `"book-7-format-a"` cho bản 22 byte, nó **không được coi cùng strong ETag ấy là bằng chứng đồng nhất** cho bản 23 byte. Nó có thể phát một strong ETag khác, ví dụ `"book-7-format-b"`.

**Ứng dụng thực tế:** strong validator đặc biệt quan trọng khi:

- Client muốn tải đúng một phần byte của representation bằng `Range` và `If-Range`.
- Server muốn bảo vệ cập nhật dựa trên một phiên bản cụ thể bằng `If-Match`.
- Hệ thống cần biết dữ liệu representation có thay đổi đủ để không thể dùng thay nhau ở cấp byte.

Không nhầm **strong** với “chắc chắn không ai giả mạo được”: đây là **mức bảo đảm về so sánh biểu diễn trong HTTP**, không phải cấp độ bảo mật của thuật toán mã hóa.

## 4. Weak validator: khi biểu diễn có thể khác byte nhưng tương đương ý nghĩa

Một **weak validator** có thể giữ nguyên trong những trường hợp representation data **khác nhau ở cấp byte** nhưng server xem chúng **tương đương về ngữ nghĩa** đối với mục đích kiểm chứng.

Ví dụ, hai JSON object ở phần trước chỉ khác dấu cách. Server có thể chọn:

```http
ETag: W/"book-7-logical-v5"
```

cho cả hai dạng nếu đó là cách phân nhóm tương đương hợp lệ theo chính sách của server. Khi client chỉ muốn biết liệu có cần tải lại **biểu diễn phục vụ sử dụng thông thường** hay không, weak validator có thể là lựa chọn hữu ích.

**Không suy diễn ngược:** Một weak ETag giống nhau **không chứng minh hai bản có cùng byte**. Nó cũng không phải lời hứa rằng mọi dạng khác biệt đều được phép dùng chung một tag. Server là bên thiết lập tiêu chí tương đương; một thay đổi nội dung quan trọng phải được phản ánh để tránh cache tái sử dụng sai.

### 4.1. Khi nào nên chọn strong, khi nào nên chọn weak?

| Nhu cầu | Strong ETag | Weak ETag |
| --- | --- | --- |
| Xác thực lại cache khi biểu diễn không đổi về ngữ nghĩa | Phù hợp | **Phù hợp** |
| Khẳng định những byte representation cần khớp chặt chẽ | **Phù hợp** | Không đủ |
| `If-Match` chống cập nhật dựa trên phiên bản cũ | **Phù hợp** | Không khớp theo strong comparison |
| `If-Range` để tiếp tục tải theo byte-range | **Cần** strong entity tag khi dùng dạng ETag | **Không được dùng** weak entity tag |
| Chấp nhận thay đổi cách định dạng nhưng vẫn xem là cùng dữ liệu logic | Có thể phải sinh strong tag mới | Có thể giữ cùng weak tag nếu ngữ nghĩa tương đương |

Nhiều API chọn strong ETag để đơn giản hóa kiểm soát phiên bản, nhưng không có quy tắc rằng mọi API đều phải dùng strong validator. Quan trọng là **mức bảo đảm mà server thật sự duy trì**.

## 5. Strong comparison và weak comparison: cách kiểm tra khác nhau

Không nên nhầm **mức độ của một ETag** với **phép so sánh mà HTTP field yêu cầu**. Hai entity tag được so theo quy tắc:

- **Strong comparison:** hai tag **đều không có `W/`** và phần opaque bên trong **giống hệt nhau**.
- **Weak comparison:** phần opaque **giống hệt nhau**; phép so sánh **không yêu cầu** cả hai tag đều strong.

| ETag A | ETag B | Strong comparison | Weak comparison |
| --- | --- | --- | --- |
| `"v5"` | `"v5"` | **Khớp** | **Khớp** |
| `"v5"` | `W/"v5"` | Không khớp | **Khớp** |
| `W/"v5"` | `W/"v5"` | Không khớp | **Khớp** |
| `"v5"` | `"v6"` | Không khớp | Không khớp |
| `"V5"` | `"v5"` | Không khớp | Không khớp |

**Kết luận:** Phép so sánh yếu không phải là “cắt chuỗi ở đâu cũng được”; nó vẫn yêu cầu **phần opaque tag bằng nhau**, có phân biệt chữ hoa/thường.

### 5.1. Field nào yêu cầu phép so sánh nào?

| Conditional request field | Kiểu so sánh ETag | Tác dụng thường gặp |
| --- | --- | --- |
| `If-Match` | **Strong comparison** | Chỉ thực hiện thao tác khi phiên bản biểu diễn khớp chặt chẽ |
| `If-None-Match` | **Weak comparison** | Không tải lại bản chưa đổi; cũng có thể kiểm tra tài nguyên chưa tồn tại |
| `If-Range` (dạng entity tag) | **Strong comparison**, chỉ gửi **strong ETag** | Chỉ trả byte range nếu biểu diễn vẫn đúng phiên bản |

`If-Modified-Since` và `If-Unmodified-Since` dùng **HTTP-date**, không dùng hai phép so sánh entity tag trên. Các trường này hữu ích khi không có ETag nhưng thường không đạt độ chính xác như một strong ETag được quản lý đúng.

### 5.2. Ví dụ vì sao `If-None-Match` có thể dùng weak tag

Server hiện cung cấp:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: W/"book-7-logical-v5"
Content-Length: 22

{"id":7,"name":"Book"}
```

Lần sau client gửi:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-None-Match: W/"book-7-logical-v5"

```

Nếu selected representation hiện tại vẫn khớp theo **weak comparison**, server có thể trả `304 Not Modified`, **không gửi lại response content**. Trong bối cảnh revalidation, client/cache có thể dùng biểu diễn đã lưu phù hợp theo quy tắc cache.

Thậm chí nếu client gửi `If-None-Match: "book-7-logical-v5"` (strong syntax) còn server dùng `W/"book-7-logical-v5"`, phép **weak comparison** vẫn thấy phần opaque tag khớp. Điều đó **không** khiến weak tag của server trở thành strong tag.

### 5.3. Ví dụ vì sao weak tag không dùng được với `If-Match`

Server hiện có:

```http
ETag: W/"book-7-logical-v5"
```

Client thử cập nhật:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: W/"book-7-logical-v5"
Content-Type: application/json
Content-Length: 25

{"id":7,"name":"Revised"}
```

`If-Match` đòi **strong comparison**; weak entity tag không khớp theo phép so sánh này, dù phần opaque giống nhau. Với một precondition thất bại trên thao tác ghi, kết quả thông thường là:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

Client **không được tự bỏ `W/`** để vượt qua điều kiện. Nếu API cần kiểm soát ghi đồng thời, server nên cung cấp một strong ETag được quản lý đúng hoặc một cơ chế phù hợp khác.

## 6. Phạm vi so sánh: URI, selected representation và biến thể

ETag gắn với **selected representation** của một tài nguyên, không phải một “số phiên bản duy nhất” áp đặt lên mọi bản dịch, định dạng hoặc mức mã hóa của mọi URI.

Từ một URI như `https://api.example.test/books/7`, server có thể lựa chọn các biểu diễn khác nhau dựa trên:

- `Accept: application/json` hoặc `Accept: text/html`.
- `Accept-Language: vi` hoặc `Accept-Language: en`.
- `Accept-Encoding: gzip` hoặc khả năng nhận bản không nén.
- Trạng thái của tài nguyên ở từng thời điểm.

Những trường này được gọi là một phần của **content negotiation**. Biểu diễn được chọn có thể có representation data khác nhau; cache cần xét `Vary` để phân biệt khi dùng lại response.

### 6.1. Một URI, hai dạng biểu diễn khác byte

**Yêu cầu bản không nén:**

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: identity

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "book-7-json-identity-v5"
Content-Length: 22

{"id":7,"name":"Book"}
```

**Yêu cầu bản có content coding gzip:**

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip

```

Server có thể gửi response với các field sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "book-7-json-gzip-v5"
```

Khối cuối **chỉ minh họa header**, không phải một message hoàn chỉnh có body/framing. Body thực tế của response đó phải là dữ liệu gzip phù hợp; không đưa JSON thuần vào dưới `Content-Encoding: gzip`.

**Vì sao dùng hai strong ETag khác nhau?** Representation data của bản nén và bản không nén **khác byte**. Nếu server tạo strong validator cho từng bản, phải quản lý để không dùng cùng strong tag cho hai biểu diễn byte khác nhau. Điều này đặc biệt quan trọng với **Range** và `If-Range`, vì byte offset phụ thuộc representation data đang được gửi.

### 6.2. Cùng weak tag có thể phù hợp trong trường hợp nào?

Nếu hai biểu diễn khác byte nhưng được server đánh giá là **tương đương ngữ nghĩa** theo tiêu chí hợp lệ, server có thể gán cùng weak ETag, ví dụ:

```text
Biểu diễn 1: {"id":7,"name":"Book"}   → W/"book-7-logical-v5"
Biểu diễn 2: {"id":7, "name":"Book"}  → W/"book-7-logical-v5"
```

Điều này hữu ích cho **weak validation**, nhưng **không cho phép** client coi chúng là cùng chuỗi byte để ghép byte range. Ngược lại, hai bản dịch tiếng Việt/tiếng Anh **không mặc nhiên tương đương về ngữ nghĩa** chỉ vì cùng URI: server phải thiết kế validator phù hợp với từng selected representation.

### 6.3. `Vary` và ETag giải quyết hai câu hỏi khác nhau

| Thành phần | Câu hỏi mà nó giải quyết |
| --- | --- |
| `Vary: Accept-Encoding` | **Request nào** có thể sử dụng lại response đã lưu trong quá trình chọn biến thể? |
| `ETag: "..."` | **Biểu diễn được chọn** còn khớp validator đã biết theo phép so sánh thích hợp không? |
| `If-None-Match: "..."` | Có cần gửi lại biểu diễn hay có thể trả `304`? |
| `If-Range: "..."` | Có thể trả các byte range của **cùng biểu diễn** hay cần gửi bản đầy đủ? |

Cache không được bỏ qua `Vary` chỉ vì thấy ETag giống nhau. ETag cũng không thể thay thế toàn bộ khóa cache: khi dùng lại response, cache còn phải xét URI, method, các trường lựa chọn, freshness, authorization và những quy tắc khác của RFC 9111.

### 6.4. Không so ETag giữa hai tài nguyên khác nhau để kết luận đồng nhất

Giả sử cả `/books/7` và `/books/8` đều trả `ETag: "v5"`. Điều đó **không chứng minh** hai tài nguyên có cùng nội dung; phía server có thể sử dụng một giá trị opaque trùng nhau trong các phạm vi tài nguyên khác nhau. Client phải giữ ngữ cảnh **URI và selected representation** khi lưu validator.

Tương tự, server có thể sinh ETag từ version của một đối tượng nghiệp vụ, nhưng các response JSON/HTML khác nhau không thể tự nhận cùng **strong ETag** nếu không đáp ứng yêu cầu đồng nhất representation data.

## 7. Conditional GET và response `304 Not Modified`

Đây là tình huống phổ biến nhất của weak validation: **tránh truyền lại byte content của biểu diễn không đổi**.

### 7.1. Lần đầu đọc biểu diễn

```http
GET /books/7 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: W/"book-7-logical-v5"
Cache-Control: max-age=60
Content-Length: 22

{"id":7,"name":"Book"}
```

Client hoặc cache lưu representation và validator **nếu các quy tắc lưu cache cho phép**.

### 7.2. Khi cần kiểm chứng lại

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-None-Match: W/"book-7-logical-v5"

```

Nếu điều kiện `If-None-Match` **không thỏa** vì selected representation hiện tại khớp entity tag theo **weak comparison**, đối với `GET`/`HEAD` server trả:

```http
HTTP/1.1 304 Not Modified
ETag: W/"book-7-logical-v5"
Cache-Control: max-age=60

```

**`304` không có response content.** Nó không có nghĩa biểu diễn gốc dài 0 byte hoặc bỗng nhiên trở thành JSON `null`. Cache có thể cập nhật metadata và dùng lại biểu diễn đã lưu phù hợp. Trong HTTP/1.1, response `304` không được có body; nếu có `Content-Length` trong những điều kiện được phép, đó là metadata về response `200 GET` tương ứng, **không phải số byte cần đọc sau dòng trống**.

Nếu selected representation đã đổi đủ để validator không còn khớp, server xử lý `GET` bình thường, thường gửi `200 OK`, representation mới và ETag mới.

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Server
    C->>S: GET /books/7
    S-->>C: 200 + ETag W/"v5" + content
    Note over C: Lưu biểu diễn và validator khi hợp lệ
    C->>S: GET + If-None-Match W/"v5"
    alt Weak comparison khớp
        S-->>C: 304 + metadata, không có content
        Note over C: Dùng bản đã lưu phù hợp
    else Không khớp
        S-->>C: 200 + ETag mới + content mới
    end
```

### 7.3. So sánh với `If-Modified-Since`

`If-Modified-Since` dùng ngày `Last-Modified` thay cho entity tag. Do độ phân giải thời gian và cách ghi nhận chỉnh sửa, một mốc ngày có thể không phân biệt được những thay đổi rất gần nhau. Nếu request có cả `If-None-Match` và `If-Modified-Since`, bên nhận phải **bỏ qua `If-Modified-Since`** theo thứ tự đánh giá điều kiện HTTP.

Cache có thể sử dụng một bản còn **fresh** theo `Cache-Control` mà không cần gửi conditional request đến origin. `304` chỉ phát sinh khi thật sự có giao dịch xác thực lại theo điều kiện thích hợp.

## 8. Cập nhật có điều kiện với `If-Match`: vì sao cần strong ETag?

Giả sử client A và B cùng đọc biểu diễn có strong ETag `"book-7-v5"`:

1. Client A gửi `PUT` kèm `If-Match: "book-7-v5"`, server ghi thành công và đổi validator.
2. Client B vẫn dựa vào bản `v5`. Nếu B gửi `PUT` **không có điều kiện**, dữ liệu của B có thể ghi đè sửa đổi của A.
3. Khi B gửi `If-Match: "book-7-v5"` mà biểu diễn hiện tại đã mang ETag `"book-7-v6"`, **strong comparison không khớp**, nên server thông thường trả `412 Precondition Failed` mà không thực hiện ghi.

Ví dụ request của B:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
If-Match: "book-7-v5"
Content-Type: application/json
Content-Length: 25

{"id":7,"name":"Revised"}
```

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

Đây là ví dụ đơn giản của **optimistic concurrency control**. HTTP đưa ra ngữ nghĩa precondition; server cần bảo đảm việc **kiểm tra phiên bản và ghi dữ liệu** được thực hiện nhất quán ở tầng lưu trữ, tránh race condition giữa hai thao tác.

**Nếu response chỉ có weak ETag**, client không thể dùng chính weak tag đó để chứng minh yêu cầu `If-Match` khớp theo strong comparison. API muốn hỗ trợ cập nhật có điều kiện một cách đáng tin cậy nên cung cấp **strong validator phù hợp** hoặc thiết kế cơ chế kiểm soát phiên bản khác được công bố rõ.

### 8.1. Khác biệt giữa `If-Match: *` và một strong tag cụ thể

`If-Match: *` kiểm tra tài nguyên đích **có biểu diễn hiện tại**, không chứng minh biểu diễn ấy chính xác là bản client đã đọc. Ngược lại, `If-Match: "book-7-v5"` kiểm tra selected representation theo một phiên bản cụ thể. Khi chống **lost update**, strong tag cụ thể hữu ích hơn chỉ kiểm tra sự tồn tại.

`If-None-Match: *` kiểm tra điều ngược lại: **không có biểu diễn hiện tại**. Với một `PUT` nhằm tạo tài nguyên khi chưa tồn tại, nếu URI đã có biểu diễn hiện tại thì điều kiện thất bại, thông thường trả `412`.

### 8.2. `412` không đồng nghĩa mọi loại lỗi API

`412 Precondition Failed` cho biết **điều kiện HTTP gửi trong request không thỏa** theo ngữ nghĩa áp dụng. `409 Conflict` có thể phản ánh một xung đột khác của tài nguyên hoặc nghiệp vụ. `428 Precondition Required` có thể được server dùng khi **bắt buộc client gửi điều kiện** nhưng request không có precondition thích hợp. Cả ba không phải dấu hiệu rằng kết nối TCP/QUIC tự nhiên bị lỗi.

Không nên tự động retry một `PUT` bằng ETag mới mà chưa đọc lại dữ liệu hiện tại và giải quyết thay đổi đồng thời; làm vậy có thể vô hiệu hóa chính cơ chế tránh ghi đè.

## 9. Byte range với `If-Range`: strong ETag có vai trò đặc biệt

Một client tải tài liệu lớn có thể muốn tải tiếp từ byte chưa nhận. Nhưng nếu tài nguyên đã đổi giữa hai lần tải, ghép các đoạn của **hai representation data khác nhau** có thể tạo thành dữ liệu hỏng.

Giả sử server có representation data:

```text
HelloWorld
```

Chuỗi này dài **10 byte ASCII** và có strong ETag `"file-10-v1"`.

### 9.1. Client yêu cầu đoạn cuối của đúng biểu diễn đang giữ

```http
GET /files/sample.txt HTTP/1.1
Host: files.example.test
Range: bytes=5-9
If-Range: "file-10-v1"

```

Nếu validator strong vẫn khớp và server xử lý byte range, response có thể là:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
ETag: "file-10-v1"
Content-Range: bytes 5-9/10
Content-Length: 5

World
```

Đoạn `World` dài **5 byte**, thuộc các vị trí byte 5 đến 9 của representation dài 10 byte. `Content-Length: 5` là độ dài **content của response này**, không phải kích thước đầy đủ của representation.

### 9.2. Khi validator không khớp

Nếu server đã đổi biểu diễn và `If-Range` không khớp, server **bỏ qua `Range`** và xử lý `GET` không có yêu cầu range tương ứng; ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
ETag: "file-10-v2"
Content-Length: 10

HelloThere
```

Khi nhận `200`, client phải xử lý như một representation đầy đủ phù hợp, **không nối** 10 byte mới vào đoạn cũ để tạo ra dữ liệu giả.

**Điểm quyết định:** Khi `If-Range` mang entity tag, client **không được gửi weak ETag** và server dùng quy tắc kiểm chứng mạnh. `W/"file-10-v1"` không thể là cơ sở tin cậy để ghép byte range của hai lần tải, ngay cả khi nội dung ứng dụng có vẻ tương đương. Các content coding như gzip còn làm thay đổi byte offset; byte range áp dụng cho representation data đã mã hóa tương ứng.

## 10. Chọn ETag và xử lý biến thể trong ứng dụng Java/API

Khi thiết kế một API Java, hãy quyết định trước:

1. **Selected representation là gì?** JSON compact, JSON pretty, HTML, gzip hay identity? Có dùng `Accept`, `Accept-Language`, `Accept-Encoding` không?
2. **Validator cần mạnh đến mức nào?** Có cần hỗ trợ `If-Match`, `If-Range`, hay chỉ revalidation cache?
3. **ETag được tạo từ đâu?** Bộ đếm version trong database, representation data được chuẩn hóa phù hợp, hay thuật toán khác? Khi thay đổi representation data, strong ETag có đổi đúng không?
4. **Cache chọn đúng biến thể không?** Có `Vary` và các metadata phù hợp với những request field ảnh hưởng lựa chọn không?
5. **Việc ghi có nguyên tử không?** Kiểm tra `If-Match` và cập nhật version cần được ràng buộc với cùng thao tác nhất quán.
6. **Response body có phù hợp status không?** `304` không có content; `412` có thể có body giải thích tùy API; `206` phải có `Content-Range` phù hợp.

### 10.1. Ví dụ Java HttpClient: lưu và sử dụng ETag đúng cú pháp

Đoạn Java dưới đây minh họa **conditional GET**. Server tại địa chỉ kiểm thử phải hỗ trợ endpoint tương ứng; ví dụ không tự tạo server hoặc dữ liệu có thật.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class ConditionalGetExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/books/7");
        try (HttpClient client = HttpClient.newHttpClient()) {
            HttpRequest first = HttpRequest.newBuilder(uri)
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            HttpResponse<String> initial = client.send(
                    first, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            String etag = initial.headers().firstValue("ETag").orElse(null);

            if (etag == null) {
                System.out.println("Server khong tra ETag");
                return;
            }

            // Gửi nguyên giá trị, kể cả W/ và dấu nháy kép.
            HttpRequest revalidate = HttpRequest.newBuilder(uri)
                    .header("Accept", "application/json")
                    .header("If-None-Match", etag)
                    .GET()
                    .build();

            HttpResponse<String> checked = client.send(
                    revalidate, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            if (checked.statusCode() == 304) {
                System.out.println("Khong co body moi; can dung ban da luu phu hop.");
            } else if (checked.statusCode() == 200) {
                System.out.println("Nhan bieu dien moi: " + checked.body());
            } else {
                System.out.println("Status: " + checked.statusCode());
            }
        }
    }
}
```

**Lưu ý tính tương thích Java:** `HttpClient` chỉ implement `AutoCloseable` để dùng trực tiếp trong `try-with-resources` từ **Java 21**; nếu dùng Java 11–20, tạo `HttpClient client = HttpClient.newHttpClient();` bên ngoài khối `try` thay vì dùng cú pháp trên. Đoạn ví dụ còn cố tình **không lưu cache thật**: khi nhận `304`, ứng dụng thực tế phải có representation đã lưu phù hợp và tuân thủ các field như `Vary`, `Cache-Control` trước khi sử dụng lại.

### 10.2. Ví dụ curl để quan sát strong/weak validator

```bash
# Lấy response và quan sát ETag
curl --http1.1 -i http://localhost:8080/books/7

# Xác thực lại cache: weak ETag được chấp nhận trong If-None-Match
curl --http1.1 -i -H 'If-None-Match: W/"book-7-logical-v5"' \
  http://localhost:8080/books/7

# Điều kiện ghi: chỉ dùng strong ETag cụ thể do server cung cấp
curl --http1.1 -i -X PUT \
  -H 'If-Match: "book-7-v5"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"name":"Revised"}' \
  http://localhost:8080/books/7
```

Đây là các lệnh dành cho **server thử nghiệm**; không áp dụng lệnh `PUT` lên dữ liệu quan trọng nếu chưa xác nhận quyền và tác động. Trên Windows PowerShell có thể dùng `curl.exe` và điều chỉnh quoting phù hợp. Không tự tạo mạnh/yếu tùy ý nếu server chưa cung cấp validator tương ứng.

## 11. HTTP/1.1, HTTP/2 và HTTP/3: cùng phép so sánh, khác cách truyền

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Response ETag | Field line `ETag: "v5"` kết thúc CRLF | `etag` trong HEADERS block, nén HPACK | `etag` trong HEADERS block, nén QPACK |
| Request `If-None-Match` | Field line trong header section | Request HEADERS trên stream | HEADERS trên QUIC request stream |
| Response `304` | Status line `HTTP/1.1 304 Not Modified`; không có body | `:status: 304`, không có content | `:status: 304`, không có content |
| Response `412` | Status line chứa mã `412` | `:status: 412` | `:status: 412` |
| Nội dung khi `200` | Message body với HTTP/1.1 framing | DATA frames trên stream | DATA frames trên QUIC stream |
| Strong/weak comparison | **Theo RFC 9110** | **Cùng ngữ nghĩa** | **Cùng ngữ nghĩa** |

Những field như `If-Match` không mất ý nghĩa khi chuyển sang HTTP/2/3. Điều thay đổi là cú pháp và transport; HTTP/2/3 không truyền một request line text `GET /books/7 HTTP/1.1` và không dùng `Transfer-Encoding: chunked` kiểu HTTP/1.1. Một CDN/gateway có thể đổi phiên bản theo từng chặng nhưng vẫn phải tôn trọng ý nghĩa validator khi xử lý các conditional requests.

## 12. Lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Sai lầm thường gặp | Cách đọc đúng |
| --- | --- | --- |
| `If-Match: W/"v5"` nhận `412` | Nghĩ weak tag cùng chữ nên phải khớp | `If-Match` dùng **strong comparison** |
| `If-None-Match: W/"v5"` nhận `304` | Nghĩ response không có data vì server lỗi | `304` là revalidation; không gửi content mới |
| `"Book-V5"` khác `"book-v5"` | Tự hạ chữ thường field value | Opaque tag **phân biệt hoa/thường** |
| JSON chỉ đổi whitespace nhưng strong ETag đổi | Nghĩ strong ETag “không ổn định” | Representation data đã **đổi byte** |
| JSON gzip và identity có strong ETag khác nhau | Nghĩ hai URI/tài nguyên khác nhau | Có thể là **hai biểu diễn khác byte của cùng URI** |
| Cache dùng bản sai ngôn ngữ/encoding | Chỉ lưu ETag, bỏ `Vary` | Phải chọn đúng **selected representation** |
| `If-Range: W/"v5"` không tải tiếp như mong đợi | Dùng weak ETag để ghép byte range | `If-Range` dạng ETag cần **strong** |
| Hai URI trả cùng `ETag: "v5"` | Kết luận hai tài nguyên có cùng content | ETag phải đọc trong **ngữ cảnh URI/biểu diễn** |
| PUT trả `412` rồi client tự retry với ETag mới | Bỏ qua thay đổi của người khác | Tải lại và xử lý xung đột trước khi ghi |
| Body bị cắt dù ETag vẫn khớp | Nghĩ validator bảo đảm truyền tải hoàn chỉnh | Kiểm tra `Content-Length`/framing, kết nối hoặc stream reset |
| Client không nhận `304` khi response cache còn fresh | Nghĩ cache bị hỏng | Cache fresh có thể dùng lại mà **không hỏi origin** |

**Checklist chẩn đoán:** (1) URI đích và method là gì; (2) selected representation là biến thể nào; (3) ETag có tiền tố `W/` không; (4) request dùng `If-Match`, `If-None-Match` hay `If-Range`; (5) cần strong hay weak comparison; (6) status `200`/`206`/`304`/`412` nói gì; (7) response content có đầy đủ theo framing và content coding không.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** `ETag: "v5"` và `ETag: W/"v5"` khác nhau ở đâu?

**Đáp án:** Cái đầu là **strong entity tag**, cái sau là **weak entity tag**. Tiền tố `W/` làm thay đổi mức bảo đảm về đồng nhất representation data.

**Câu 2.** `"v5"` và `W/"v5"` có khớp trong weak comparison không? Trong strong comparison không?

**Đáp án:** **Có** trong weak comparison vì phần opaque giống nhau; **không** trong strong comparison vì một tag là weak.

**Câu 3.** Client lưu `W/"v5"` rồi gửi `If-None-Match: W/"v5"`. Khi selected representation còn khớp, `GET` thường nhận gì?

**Đáp án:** **`304 Not Modified`**, không có response content; cache/client dùng bản đã lưu phù hợp.

**Câu 4.** Vì sao `If-Match: W/"v5"` không bảo vệ cập nhật chính xác?

**Đáp án:** `If-Match` sử dụng **strong comparison**, mà weak ETag không thể khớp theo phép đó; nó không chứng minh các byte biểu diễn cần thiết là đồng nhất.

**Câu 5.** Hai JSON chỉ khác khoảng trắng. Có thể dùng cùng strong ETag cho cả hai không?

**Đáp án:** Không, nếu representation data thực tế khác byte theo tiêu chí strong validator. Server có thể dùng strong tag khác nhau; nếu đánh giá hai bản tương đương ngữ nghĩa, server có thể dùng cùng **weak ETag**.

**Câu 6.** Cùng URI trả bản gzip và bản identity. Strong ETag có thể giữ nguyên tùy ý không?

**Đáp án:** Không. Content coding làm representation data khác byte, nên khi cung cấp strong validators, server phải phân biệt các biến thể phù hợp; cache còn cần xét `Vary`.

**Câu 7.** Vì sao `If-Range` không cho phép weak ETag?

**Đáp án:** Tải tiếp theo byte range cần biết biểu diễn có cùng **dữ liệu ở cấp byte**. Weak tag chỉ có thể bảo đảm mức tương đương ngữ nghĩa, không đủ để ghép các phần byte.

**Câu 8.** Hai tài nguyên ở URI khác nhau trả cùng chuỗi `"v5"`. Có thể kết luận chúng có nội dung giống nhau không?

**Đáp án:** Không. Validator phải được dùng trong ngữ cảnh **tài nguyên và selected representation**, không phải ID duy nhất trên toàn Internet.

**Câu 9.** Khi `If-Match` không khớp trong một `PUT`, status thường gặp là gì?

**Đáp án:** **`412 Precondition Failed`**. Server không thực hiện thao tác ghi mà điều kiện đã thất bại theo quy tắc HTTP, với các ngoại lệ chuẩn cần xét riêng.

**Câu 10.** `304` có phải một biểu diễn JSON dài 0 byte và làm mất bản cache đang lưu không?

**Đáp án:** Không. `304` không mang response content; cache sử dụng lại biểu diễn phù hợp đã lưu và xử lý metadata theo quy tắc cache.

## Ghi nhớ

- **Strong ETag** được thiết kế để phân biệt các representation data cần đồng nhất ở cấp byte. **Weak ETag** có thể nhóm những biểu diễn khác byte nhưng tương đương ý nghĩa theo tiêu chí hợp lệ của server.
- **Strong comparison** chỉ khớp khi **cả hai tag đều strong** và opaque tag giống nhau. **Weak comparison** chỉ yêu cầu opaque tag giống nhau, không phân biệt có `W/` hay không.
- `If-Match` dùng **strong comparison**, `If-None-Match` dùng **weak comparison**, còn `If-Range` dạng ETag cần **strong validator** để tải đúng byte range.
- **ETag thuộc ngữ cảnh selected representation**, không phải mã định danh duy nhất cho mọi URI. Content negotiation, content coding và `Vary` quyết định biến thể nào đang được kiểm chứng.
- `304` tránh truyền lại content khi cache còn khớp; `412` ngăn thao tác ghi không thỏa precondition; `206` mang một phần representation khi range được chấp nhận.
- **Ngữ nghĩa validator không đổi** giữa HTTP/1.1, HTTP/2 và HTTP/3; chỉ khác cú pháp thông điệp, frame, stream và kết nối.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 về validator/ETag, §8.8.3 về entity tag và §13 về conditional requests, strong/weak comparison, `If-Match`, `If-None-Match`, `If-Range`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache selection, `Vary`, freshness và validation với `304`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, `Content-Length` và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA và cách truyền fields, content trên streams.
