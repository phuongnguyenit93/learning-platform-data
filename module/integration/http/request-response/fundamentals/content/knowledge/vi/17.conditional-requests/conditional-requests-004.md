# If-None-Match để kiểm tra lại biểu diễn đã lưu

Một client tải danh sách sách bằng HTTP `GET`, nhận JSON và lưu vào cache. Vài phút sau, người dùng mở lại trang. Nếu dữ liệu ở server chưa thay đổi, **vì sao phải tải lại toàn bộ JSON?** HTTP cung cấp một cách hỏi có điều kiện: client gửi **`If-None-Match`** kèm entity tag (ETag) đã nhận từ lần trước. Nếu biểu diễn hiện tại vẫn phù hợp với tag ấy, bên nhận request có thể trả **`304 Not Modified`** mà **không gửi lại representation content**.

Điểm cần hiểu không phải chỉ là ghi nhớ “ETag dẫn tới `304`”. Ta cần biết ETag thuộc **biểu diễn được chọn**, `If-None-Match` dùng **phép so sánh yếu (weak comparison)**, khi nào `304` được phép xuất hiện, khi nào phải gửi dữ liệu mới, và cache phải xử lý metadata thế nào. Nếu không hiểu các phần này, ứng dụng rất dễ xóa nhầm body đã lưu, dùng sai biến thể ngôn ngữ hoặc chờ một JSON body vốn không tồn tại trong response `304`.

**Mục tiêu bài học:** Đọc được một vòng request–response có `If-None-Match` từ đầu đến cuối; hiểu cú pháp ETag, cách so sánh, status `200`/`304`/`412`; biết chọn đúng bản cache theo `Vary`; thực hành bằng `curl` và Java HttpClient, đồng thời phân biệt lỗi cache với lỗi truyền tải.

## 1. Bài toán: tải lại một biểu diễn đã lưu

Giả sử tài nguyên `https://api.example.test/books/7` có biểu diễn JSON sau:

```json
{"id":7,"name":"Book"}
```

Biểu diễn này dài **22 byte ASCII**. Trong lần `GET` đầu, server có thể cung cấp:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Cache-Control: max-age=60
ETag: "book-7-v3"
Content-Length: 22

{"id":7,"name":"Book"}
```

Nếu quy tắc HTTP caching cho phép, cache lưu **cả content và metadata** của response. ETag là một **validator** giúp xác định liệu **biểu diễn được chọn** hiện tại còn tương ứng với bản lưu ấy không.

| Thành phần | Vai trò trong lần tải đầu |
| --- | --- |
| `GET /books/7` và `Host` | Xác định tài nguyên đích của request |
| `200 OK` | Gửi kết quả `GET` thông thường |
| `Content-Type: application/json` | Mô tả dạng biểu diễn được chuyển |
| `ETag: "book-7-v3"` | Validator do server cung cấp |
| `Cache-Control: max-age=60` | Chỉ dẫn để cache xác định freshness theo quy tắc |
| `Content-Length: 22` | Độ dài byte body được truyền trong ví dụ HTTP/1.1 |
| JSON body | **Representation data** được lưu để dùng lại |

ETag **không phải** chính JSON, thời gian hết hạn cache, token đăng nhập hay ID duy nhất toàn Internet. Client nên giữ nguyên giá trị validator server cấp, kể cả dấu nháy kép và tiền tố `W/` nếu có.

### 1.1. Khi nào mới cần hỏi lại server?

Nếu response vẫn **fresh**, cache có thể dùng lại bản đã lưu mà **không cần gửi request tới origin**. `If-None-Match` thường được sử dụng khi cache phải hoặc muốn **revalidate** một response, ví dụ khi nó đã stale hoặc một cache directive đòi xác thực trước khi dùng.

Hai cách tránh tải dữ liệu không cần thiết không giống nhau:

| Tình huống | Có gửi request ra mạng? | Có tải lại representation body? |
| --- | --- | --- |
| Bản đã lưu còn fresh và có thể tái sử dụng | Thường **không** | **Không** |
| Bản cần revalidation, validator khớp | **Có**: conditional request | **Không**: thường nhận `304` |
| Bản cần revalidation, validator không khớp | **Có** | Có thể nhận biểu diễn mới trong `200` |

Vì vậy, **không phải lần dùng cache nào cũng phát sinh `304`**. `304` là một response của một cuộc kiểm chứng có điều kiện, không phải tên gọi chung cho mọi cache hit.

## 2. Một vòng kiểm chứng đầy đủ với If-None-Match

Hãy theo dõi cùng tài nguyên từ lần tải đầu đến lần kiểm chứng. Các code block HTTP/1.1 dưới đây được trình bày thành dòng dễ đọc; trên mạng thật, start-line và field lines kết thúc bằng **CRLF**.

### 2.1. Lần đầu: client chưa có bản lưu phù hợp

**Request:**

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
ETag: "book-7-v3"
Cache-Control: max-age=60
Content-Length: 22

{"id":7,"name":"Book"}
```

Client hoặc cache lưu ETag **gắn với đúng response đã nhận**. Trong hệ thống có nhiều biến thể, còn phải lưu/đối chiếu các metadata lựa chọn representation, không chỉ một cặp URL–ETag.

### 2.2. Lần sau: gửi validator của biểu diễn đã lưu

Giả sử cần kiểm chứng lại lúc 09:05:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "book-7-v3"

```

Đọc request theo từng phần:

1. **`GET`** vẫn là method lấy representation; thêm điều kiện **không biến request thành một method mới**.
2. **`/books/7` và `Host`** vẫn xác định tài nguyên đích.
3. **`Accept`** ảnh hưởng đến việc chọn loại representation có thể trả.
4. **`If-None-Match: "book-7-v3"`** yêu cầu xử lý theo điều kiện: *không có biểu diễn hiện tại nào được chọn khớp tag đã biết*.
5. Sau dòng trống kết thúc header, request này không có body trong ví dụ.

### 2.3. Trường hợp A: biểu diễn chưa thay đổi — 304

Giả sử selected representation hiện tại vẫn khớp `"book-7-v3"`:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:05:00 GMT
ETag: "book-7-v3"
Cache-Control: max-age=60

```

**Đây là response hoàn chỉnh và không có body.** Client không được chờ thêm 22 byte JSON sau dòng trống. Không được hiểu `304` là tài nguyên đã trở thành rỗng. Nội dung JSON **đã tồn tại trong bản lưu phù hợp**; response `304` cung cấp thông tin để bên nhận xác thực và cập nhật metadata cache theo quy tắc.

`304` có thể giúp tiết kiệm lượng lớn byte content, nhưng vẫn cần truyền request, response headers và chịu một phần độ trễ mạng. Nếu bản cache đã bị xóa và không còn representation phù hợp, **riêng `304` không cung cấp đủ dữ liệu để hiển thị tài nguyên**.

### 2.4. Trường hợp B: biểu diễn đã thay đổi — 200 mới

Nếu tên sách đã đổi, server có thể chọn biểu diễn mới với ETag mới:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Content-Type: application/json
ETag: "book-7-v4"
Cache-Control: max-age=60
Content-Length: 25

{"id":7,"name":"Book v2"}
```

JSON mới gồm **25 byte ASCII**. Client/cache sử dụng representation mới theo quy tắc, thay vì ghép byte của hai body hay giữ nguyên bản cũ vì thấy cùng URL.

**Lưu ý:** Điều kiện không khớp không bắt buộc response cuối cùng luôn là `200`. Server vẫn xử lý `GET` theo ngữ nghĩa thông thường và có thể trả status khác nếu tài nguyên không còn, request bị từ chối hoặc có lỗi. `200` là ví dụ phổ biến khi tài nguyên vẫn đọc được và có biểu diễn mới.

```mermaid
sequenceDiagram
    participant C as Client/Cache
    participant S as Server
    C->>S: GET /books/7
    S-->>C: 200 + ETag "book-7-v3" + JSON
    Note over C: Lưu representation và validator nếu được phép
    C->>S: GET /books/7 + If-None-Match "book-7-v3"
    alt Validator khớp theo weak comparison
        S-->>C: 304 + metadata, không có body
        Note over C: Dùng representation đã lưu phù hợp
    else Validator không khớp
        S-->>C: 200 + ETag "book-7-v4" + JSON mới
    end
```

## 3. Cú pháp If-None-Match và quy tắc so sánh

`If-None-Match` là **request field**. Giá trị có thể là **danh sách một hoặc nhiều entity tags** hoặc dấu sao `*`:

```http
If-None-Match: "book-7-v3"
```

```http
If-None-Match: "book-7-v2", "book-7-v3", W/"book-7-preview"
```

```http
If-None-Match: *
```

Đây là **ba lựa chọn ví dụ trên ba request riêng**, không phải lời khuyên gửi cả ba dòng vào cùng một request.

### 3.1. Nếu là danh sách ETag, chỉ cần một tag khớp

Khi giá trị là danh sách, bên nhận so **selected representation** với các entity tags trong danh sách bằng phép **weak comparison**:

- Nếu **ít nhất một tag khớp**, điều kiện “none match” **không thỏa**.
- Nếu **không tag nào khớp**, điều kiện **thỏa** và request được xử lý tiếp theo các quy tắc còn lại.

Đối với `GET` hoặc `HEAD`, khi điều kiện không thỏa do tag khớp, response thường là **`304 Not Modified`**. Đối với các method khác, kết quả thất bại của `If-None-Match` thường là **`412 Precondition Failed`**.

Không được bỏ dấu nháy kép, tự chèn khoảng trắng bên trong opaque tag, hoặc chuẩn hóa hoa/thường của giá trị để làm phép so sánh.

### 3.2. Vì sao gọi là weak comparison?

ETag có hai cách biểu diễn:

```http
ETag: "v3"
```

```http
ETag: W/"v3"
```

`W/` đánh dấu **weak entity tag**. `If-None-Match` dùng phép so sánh **yếu**: chỉ yêu cầu phần **opaque tag** giống nhau, dù một hoặc hai tag có tiền tố `W/`.

| ETag của selected representation | ETag trong `If-None-Match` | Weak comparison | Với `GET`, nếu các điều kiện khác cho phép |
| --- | --- | --- | --- |
| `"v3"` | `"v3"` | Khớp | `304` |
| `W/"v3"` | `W/"v3"` | Khớp | `304` |
| `W/"v3"` | `"v3"` | Khớp | `304` |
| `"v3"` | `W/"v3"` | Khớp | `304` |
| `"v3"` | `"v4"` | Không khớp | Xử lý `GET` bình thường |
| `"V3"` | `"v3"` | Không khớp | Xử lý `GET` bình thường |

**Weak comparison vẫn phân biệt hoa/thường trong phần opaque tag.** `"V3"` và `"v3"` không phải cùng validator. Quy tắc **không phân biệt hoa/thường của tên HTTP field** không áp dụng tùy ý lên field value.

### 3.3. Weak validation khác mạnh ở mục tiêu sử dụng

Một server có thể coi hai JSON chỉ khác khoảng trắng là **tương đương về ý nghĩa**, và cấp cùng weak ETag cho chúng. Điều này có thể phù hợp với cache revalidation, nhưng **không chứng minh mọi byte representation đều giống nhau**.

Ngược lại, `If-Match` dùng **strong comparison** vì thường được dùng để bảo vệ cập nhật không dựa trên một phiên bản sai. Một weak ETag `W/"v3"` **không thể khớp** khi điều kiện `If-Match` yêu cầu strong comparison. Không được tự bỏ `W/` để biến weak tag thành strong tag.

**Kết luận:** `If-None-Match` phù hợp để hỏi “có cần chuyển lại một biểu diễn phù hợp không?”, không phải công cụ để chứng minh hai byte range ở hai thời điểm hoàn toàn giống nhau. Khi muốn tải tiếp theo byte range, cần xét `If-Range` với strong validator.

## 4. Dấu sao If-None-Match: * nghĩa là gì?

`If-None-Match: *` là một dạng điều kiện đặc biệt, **không phải chuỗi ETag literal tên `"*"`**:

```http
If-None-Match: *
```

Nó kiểm tra **sự tồn tại của biểu diễn hiện tại** cho tài nguyên đích:

| Tình trạng của tài nguyên đích | `If-None-Match: *` | Nếu method là `GET`/`HEAD` | Nếu method là `PUT` |
| --- | --- | --- | --- |
| Có biểu diễn hiện tại | Điều kiện **không thỏa** | Thường `304` | Thường `412`, không ghi đè |
| Không có biểu diễn hiện tại | Điều kiện **thỏa** | Xử lý `GET`/`HEAD` bình thường (có thể `404`) | Có thể tạo tài nguyên theo ngữ nghĩa `PUT` nếu các điều kiện khác cho phép |

Với mục đích **tạo tài nguyên chỉ khi chưa tồn tại**, request có thể là:

```http
PUT /configs/team-a HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 15

{"name":"Book"}
```

JSON mẫu dài **15 byte ASCII**. Nếu URI đã có biểu diễn hiện tại thì điều kiện thất bại, thông thường trả `412`. Nếu chưa có, server có thể xử lý yêu cầu tạo mới và trả `201 Created` theo ngữ nghĩa HTTP.

**Phân biệt mục tiêu:** Dạng dấu sao thường hữu ích để **tránh ghi đè khi tạo**, còn dạng danh sách ETag trên `GET` thường dùng để **kiểm chứng lại biểu diễn đã lưu**. Cả hai cùng dùng field `If-None-Match` nhưng khác cách diễn giải.

## 5. Selected representation và Vary: không phải ETag nào cũng dùng cho mọi bản

Một URI không nhất thiết tương ứng đúng một chuỗi byte. Server có thể chọn **biểu diễn JSON hoặc HTML**, **tiếng Việt hoặc tiếng Anh**, **identity hoặc gzip** dựa trên content negotiation và trạng thái tài nguyên.

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

Server có thể trả một bản tiếng Việt với:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v5"
Content-Length: 16

{"title":"HTTP"}
```

Nếu một request khác có `Accept-Language: en`, server có thể chọn **biểu diễn khác**, với metadata, body và validator tương ứng. Vì vậy:

1. **`If-None-Match` được so với selected representation** trong ngữ cảnh request hiện tại, không phải một “ETag toàn cục” của bất cứ response nào có cùng URI.
2. **`Vary`** cho cache biết **những request fields nào ảnh hưởng đến khả năng tái sử dụng response**. Cache phải xét các field đó và các điều kiện caching khác khi lựa chọn bản đã lưu.
3. **ETag không thay thế `Vary`.** Nếu có hai biến thể khác ngôn ngữ hoặc content coding, một cache không được lấy nhầm body của biến thể khác chỉ vì tìm thấy một chuỗi ETag quen thuộc.
4. **Strong ETag** cần phân biệt các representation data thực sự khác byte, ví dụ một bản gzip và một bản identity. Weak ETag có thể dùng cho những biểu diễn khác byte nhưng được server đánh giá tương đương về ngữ nghĩa trong phạm vi phù hợp.

Ví dụ bảng quản lý biến thể:

| Request lựa chọn | Representation data được chọn | Validator minh họa |
| --- | --- | --- |
| `Accept: application/json`, `Accept-Language: vi` | JSON tiếng Việt | `"manual-json-vi-v5"` |
| `Accept: application/json`, `Accept-Language: en` | JSON tiếng Anh | `"manual-json-en-v5"` |
| `Accept: text/html`, `Accept-Language: vi` | HTML tiếng Việt | `"manual-html-vi-v5"` |

Những tag trong bảng là **giá trị giả định**, không phải quy tắc đặt tên bắt buộc. Client cần dùng tag **thực tế** từ server và đảm bảo request kiểm chứng có các header lựa chọn phù hợp với bản đang dùng.

### 5.1. Không chuyển ETag từ URI này sang URI khác để suy ra cùng dữ liệu

Giả sử `/manual` và `/help` cùng trả `ETag: "v5"`. Điều đó **không đủ chứng minh** chúng là cùng tài nguyên hoặc có byte content giống nhau. ETag là **opaque validator trong ngữ cảnh biểu diễn và tài nguyên được chọn**; không phải một mã định danh duy nhất toàn Internet.

## 6. 304 Not Modified cần được xử lý ra sao?

Response `304` có vai trò rất cụ thể: **không gửi lại representation content** vì điều kiện của một `GET`/`HEAD` không thỏa theo quy tắc. Nhưng nó có thể mang một số **response fields** để cập nhật metadata của response đã lưu.

Ví dụ:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 10 Nov 2026 09:05:00 GMT
ETag: "book-7-v3"
Cache-Control: max-age=120

```

Cache đã giữ JSON từ lần trước có thể cập nhật metadata phù hợp, ví dụ freshness theo `max-age=120`, và phục vụ dữ liệu đã lưu nếu đủ điều kiện.

**Không làm những việc sau:**

- Không parse body của `304` như một JSON document mới: **nó không có content**.
- Không thay object cache thành chuỗi rỗng, `null` hay `[]` chỉ vì response không mang body.
- Không coi bản đã lưu hợp lệ cho mọi request nếu chưa xét URI, method, `Vary`, cache directives và những điều kiện liên quan.
- Không trộn bất kỳ body cũ nào với metadata `304` mới: phải xác định đúng **stored response phù hợp**.

### 6.1. Mạng có thể trả 304, còn ứng dụng có thể nhận representation đã lưu

Ví dụ một HTTP cache hoặc browser nhận `304` từ origin, xác thực bản đã lưu, rồi cung cấp representation cho tầng gọi ứng dụng. Vì thế công cụ mạng có thể hiển thị **status `304` của giao dịch kiểm chứng**, trong khi ứng dụng vẫn nhận một nội dung đã cache.

Không nên dựa vào một con số status trong giao diện ứng dụng để khẳng định “origin vừa chuyển lại toàn bộ JSON”. Cần phân biệt **response trên đường kết nối** và **response/content được cache tái sử dụng**.

### 6.2. Nếu có If-None-Match nhưng không còn bản lưu thì sao?

Trường hợp client còn giữ ETag trong một biến, nhưng đã mất body đã lưu (ví dụ sau khi xóa cache), request có điều kiện vẫn **có thể** nhận `304` khi tag khớp. Khi ấy client **không có representation data để dùng lại**. Cách xử lý an toàn là thực hiện một `GET` không kèm validator ấy để lấy lại dữ liệu đầy đủ, hoặc làm theo cơ chế cache HTTP của thư viện.

Đừng tự tạo JSON giả từ `304`; việc nhận `304` **không phải** bằng chứng body sẽ được tải thêm ở phần tiếp theo của cùng message.

## 7. If-None-Match và If-Modified-Since: trường nào được ưu tiên?

HTTP còn hỗ trợ kiểm chứng dựa trên ngày qua `Last-Modified` và `If-Modified-Since`. Server có thể gửi cả ETag và thời điểm sửa đổi:

```http
HTTP/1.1 200 OK
ETag: "book-7-v3"
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Book"}
```

Client có thể vô tình hoặc chủ động gửi cả hai điều kiện:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-None-Match: "book-7-v3"
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

**Quy tắc bắt buộc:** Nếu `If-None-Match` xuất hiện, bên nhận **bỏ qua `If-Modified-Since`** khi đánh giá các precondition theo HTTP. Đây không phải hai điều kiện ngang hàng mà server được phép chọn kết quả thuận tiện.

Lý do thực tế: mốc HTTP-date có **độ phân giải một giây**, có thể bỏ sót những sửa đổi gần nhau. ETag thường là lựa chọn tốt hơn để phân biệt phiên bản biểu diễn do server quản lý.

### 7.1. Vị trí của If-None-Match trong thứ tự precondition

Theo quy tắc đánh giá của RFC 9110, các điều kiện có thứ tự:

1. Xét `If-Match` trước khi thích hợp; nếu có `If-Match` thì `If-Unmodified-Since` bị bỏ qua.
2. Nếu không có `If-Match`, xét `If-Unmodified-Since` trong trường hợp áp dụng.
3. Sau đó xét **`If-None-Match`**; khi trường này có mặt, **`If-Modified-Since` bị bỏ qua**.
4. Xét `If-Modified-Since` khi phù hợp với `GET`/`HEAD` và không có `If-None-Match`.
5. Với `Range`/`If-Range` còn có quy tắc đánh giá riêng cho việc gửi byte range.

Server cũng phải xét **kết quả request nếu không có precondition**. Ví dụ một request vốn đã bị từ chối vì không được phép truy cập không tự biến thành `304` chỉ vì client gửi một tag trông giống.

## 8. If-None-Match trên method ghi: khác với If-Match

Tên `If-None-Match` khiến nhiều người tưởng nó chỉ dành cho `GET` và cache. Thực ra field này còn có thể dùng với các method khác, nhất là để **tránh ghi đè khi tạo**.

| Mục đích | Field phù hợp | Cách kiểm tra | Khi không thỏa |
| --- | --- | --- | --- |
| Tránh tải lại representation đã lưu | `GET` + `If-None-Match: "v3"` | **Weak comparison** | `304` |
| Chỉ tạo tài nguyên nếu chưa tồn tại | `PUT` + `If-None-Match: *` | Kiểm tra có biểu diễn hiện tại không | Thường `412` |
| Tránh lost update khi sửa bản đã đọc | `PUT/PATCH` + `If-Match: "v3"` | **Strong comparison** | Thường `412` |

**Đừng dùng `If-None-Match` như một phép kiểm tra “chỉ cập nhật nếu đúng bản cũ”.** Với ETag cụ thể, `If-None-Match` có nghĩa **chỉ xử lý nếu không khớp**. Để cập nhật đúng phiên bản client đã đọc, `If-Match` với strong validator phù hợp mới là lựa chọn thường dùng.

`412 Precondition Failed` cho biết precondition không thỏa theo ngữ nghĩa HTTP, không tự chứng minh body JSON sai, server mất kết nối hay người dùng không có quyền truy cập. Quyền truy cập vẫn phải được kiểm tra độc lập.

## 9. Dòng HTTP, framing và khác biệt HTTP/2–HTTP/3

Trong HTTP/1.1, một request `GET` có điều kiện được biểu diễn như sau:

```text
GET /books/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-None-Match: "book-7-v3"\r\n
\r\n
```

Mỗi `\r\n` là **hai byte CR và LF**, không phải ký tự in nguyên văn. Dòng trống `CRLF` kết thúc header section. Request này không có body theo quy tắc framing HTTP/1.1 khi không khai báo `Content-Length` hay `Transfer-Encoding`.

Với response `304`, **status quy định không có response content**. Không chờ `Content-Length: 22` byte của body cũ. Nếu `Content-Length` được gửi trong response `304` theo điều kiện mà HTTP cho phép, giá trị đó chỉ mô tả độ dài content của response `200 GET` tương ứng, **không phải body của `304`**.

### 9.1. HTTP/2 và HTTP/3 vẫn dùng đúng If-None-Match

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method / target | Request line dạng text | Pseudo-header `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| Conditional field | Dòng `If-None-Match: ...` | Field `if-none-match` trong HEADERS block (HPACK) | Field `if-none-match` trong HEADERS block (QPACK) |
| Response status | `HTTP/1.1 304 Not Modified` | `:status: 304` | `:status: 304` |
| Body của `304` | Không có | Không có | Không có |
| Ranh giới truyền tải | HTTP/1.1 framing | HTTP/2 frames, kết thúc stream | HTTP/3 frames trên QUIC request stream |
| Ngữ nghĩa weak ETag comparison | Theo RFC 9110 | **Không đổi** | **Không đổi** |

Ví dụ logic của conditional `GET` trong HTTP/2 hoặc HTTP/3 (không phải byte trên mạng):

```text
REQUEST HEADERS:
  :method: GET
  :scheme: https
  :authority: api.example.test
  :path: /books/7
  if-none-match: "book-7-v3"

RESPONSE HEADERS:
  :status: 304
  etag: "book-7-v3"
  cache-control: max-age=120
  [stream kết thúc, không có response DATA content]
```

HTTP/2/3 không dùng start-line và dòng field `Name: value\r\n` trên wire. Nhưng việc chuyển sang HEADERS/DATA frames, TCP hoặc QUIC **không thay đổi phép so sánh entity tag**.

## 10. Thực hành quan sát bằng curl

Ví dụ sau dành cho **API kiểm thử do bạn quản lý** tại `http://localhost:8080/books/7`. Không có server thật ở địa chỉ đó thì lệnh không tự chạy thành công.

### 10.1. Lấy ETag lần đầu

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/books/7
```

Đọc status `200`, các response fields và ETag **thực tế** do server cấp. Nếu response không có ETag, không tự bịa validator từ body hoặc ngày hiện tại rồi giả định server hiểu.

### 10.2. Gửi request kiểm chứng

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "book-7-v3"' \
  http://localhost:8080/books/7
```

Thay `"book-7-v3"` bằng giá trị ETag thực sự đã nhận. Nếu tag khớp và các điều kiện áp dụng, request `GET` có thể nhận `304` không có body; nếu dữ liệu đổi, server có thể trả `200` với representation mới.

Thử gửi danh sách:

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "book-7-v1", "book-7-v3"' \
  http://localhost:8080/books/7
```

Nếu selected representation có ETag `"book-7-v3"`, **chỉ một tag khớp trong danh sách là đủ** khiến `If-None-Match` không thỏa.

**Lưu ý môi trường:** Trong Windows PowerShell, dùng `curl.exe` và kiểm tra quy tắc dấu nháy của shell; trong Bash, dấu nháy đơn giữ nguyên chuỗi header. Khi chia sẻ trace, loại bỏ token, cookie và dữ liệu nhạy cảm.

## 11. Java 11+: minh họa kiểm chứng bằng HttpClient

Đoạn code sau tạo một `GET` đầu để lấy ETag và body, rồi tạo `GET` có `If-None-Match`. Khi nhận `304`, chương trình **sử dụng body đã giữ từ response đầu**; nó không cố parse response `304` như JSON mới.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfNoneMatchExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/books/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest firstRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> first = client.send(
                firstRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        if (first.statusCode() != 200) {
            System.out.println("Lan dau: HTTP " + first.statusCode());
            return;
        }

        String storedBody = first.body();
        String etag = first.headers().firstValue("ETag").orElse(null);
        if (etag == null) {
            System.out.println("Server khong cung cap ETag.");
            return;
        }

        // Dung nguyen gia tri ETag, ke ca W/ va dau nhay kep.
        HttpRequest revalidation = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-None-Match", etag)
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                revalidation,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        if (result.statusCode() == 304) {
            System.out.println("Khong co content moi.");
            System.out.println("Su dung ban da luu: " + storedBody);
        } else if (result.statusCode() == 200) {
            System.out.println("Nhan bieu dien moi: " + result.body());
            // Mot ung dung that can cap nhat metadata va cache.
        } else {
            System.out.println("Status: " + result.statusCode());
        }
    }
}
```

**Giới hạn của bản demo:** Đây là cách minh họa một **cặp request kiểm chứng**, không phải một thư viện cache HTTP đầy đủ. Một cache thật cần xét `Cache-Control`, `Vary`, thời hạn fresh, điều kiện lưu, metadata `304` và URI/biểu diễn tương ứng. Nếu chạy ở những thời điểm khác nhau, server có thể trả nhiều status khác nhau; không có cam kết luôn nhận `304`.

## 12. Lỗi thường gặp khi dùng If-None-Match

| Triệu chứng | Sai lầm dễ mắc | Hướng kiểm tra đúng |
| --- | --- | --- |
| `304` nhưng màn hình rỗng | Parse response `304` như JSON mới | Lấy representation đã lưu phù hợp; `304` không có body |
| Gửi `If-None-Match` nhưng vẫn nhận `200` | Cho rằng field bị bỏ qua | Có thể ETag/selected representation đã đổi hoặc request còn điều kiện khác |
| Một weak tag vẫn dẫn tới `304` | Nghĩ chỉ strong ETag mới có thể revalidate | `If-None-Match` dùng **weak comparison** |
| `"V3"` không khớp `"v3"` | Tự chuẩn hóa toàn bộ header value | Opaque tag phân biệt hoa/thường |
| Nhận `304` nhưng không có bản cache | Nghĩ server sẽ gửi body sau đó | Gửi lại `GET` không có validator, hoặc xử lý cache phù hợp |
| Tiếng Việt bị thay bằng tiếng Anh | Chỉ khóa cache theo URL/ETag | Xét `Vary`, `Accept-Language` và selected representation |
| Bản gzip và identity bị dùng lẫn | Tưởng một ETag đủ mô tả mọi encoding | Xét `Content-Encoding`, `Accept-Encoding`, `Vary`, validator của biến thể |
| PUT với `If-None-Match` trả `412` | Tưởng `If-None-Match` lúc nào cũng trả `304` | `304` dành cho `GET`/`HEAD`; method khác thường `412` |
| Gửi cả `If-None-Match` và `If-Modified-Since` | Muốn server áp dụng cả hai độc lập | `If-None-Match` được ưu tiên, ngày bị bỏ qua |
| 304 không xuất hiện dù cache hoạt động | Nghĩ mỗi cache hit phải revalidate | Bản fresh có thể dùng lại **không cần request mạng** |
| JSON thiếu byte hoặc stream bị reset | Đổ lỗi cho ETag | Kiểm tra `Content-Length`, HTTP framing, connection/stream và transport |
| Server trả lỗi xác thực dù tag khớp | Nghĩ ETag cấp quyền truy cập | Xác thực/ủy quyền độc lập với validator |

**Quy trình chẩn đoán:** Xác định method và URI → nhận diện selected representation → kiểm tra ETag đúng cú pháp → xác định danh sách hoặc dấu sao → áp dụng weak comparison → xét thứ tự precondition → đọc status `200`/`304`/`412` → xử lý body và cache metadata theo đúng ngữ nghĩa.

## 13. Bài tập tự kiểm tra có đáp án

**Câu 1.** `If-None-Match` nằm ở request hay response? ETag ban đầu thường nằm ở đâu?

**Đáp án:** `If-None-Match` là **request field**; server cung cấp validator qua **response field `ETag`**. Client/cache dùng giá trị đã nhận ở request sau.

**Câu 2.** Client có `ETag: "v3"` rồi gửi `GET` kèm `If-None-Match: "v3"`. Nếu selected representation vẫn khớp, status thường là gì?

**Đáp án:** **`304 Not Modified`**, không có response content. Cache/client có thể dùng representation đã lưu phù hợp.

**Câu 3.** Tại sao không được parse body của `304` thành JSON `null` hoặc `[]`?

**Đáp án:** `304` **không có content**. JSON `null`, `[]` là những dữ liệu có byte; `304` chỉ mang metadata để xác thực bản đã lưu.

**Câu 4.** ETag hiện tại là `W/"v3"`, client gửi `If-None-Match: "v3"`. Có khớp không?

**Đáp án:** **Có** theo weak comparison, vì phần opaque `v3` giống nhau dù một tag weak và một tag strong.

**Câu 5.** ETag hiện tại là `"V3"`, client gửi `If-None-Match: "v3"`. Có khớp không?

**Đáp án:** **Không**. Phần opaque của entity tag **phân biệt hoa/thường**.

**Câu 6.** Client gửi `If-None-Match: "v1", "v3"` và selected representation có ETag `"v3"`. Có cần cả hai tag cùng khớp không?

**Đáp án:** **Không.** Chỉ cần **một tag khớp** là điều kiện “none match” không thỏa. Với `GET`, kết quả thường là `304`.

**Câu 7.** `If-None-Match: *` trên request `PUT` có nghĩa gì nếu URI đã có biểu diễn hiện tại?

**Đáp án:** Điều kiện **không thỏa**; thông thường server trả **`412 Precondition Failed`** và không thực hiện tạo/ghi đè trái điều kiện.

**Câu 8.** Với một `PUT` muốn tránh lost update dựa trên phiên bản client đã đọc, nên dùng `If-None-Match` hay `If-Match`?

**Đáp án:** Thường dùng **`If-Match` với strong ETag**, vì cần yêu cầu biểu diễn hiện tại **vẫn khớp phiên bản cũ**, không phải yêu cầu nó khác phiên bản đó.

**Câu 9.** Nếu request có cả `If-None-Match` và `If-Modified-Since`, trường nào được dùng?

**Đáp án:** **`If-None-Match`** được ưu tiên; `If-Modified-Since` bị bỏ qua theo thứ tự đánh giá precondition.

**Câu 10.** Cache có bản fresh và dùng lại mà không gửi request. Tại sao không thấy `304`?

**Đáp án:** Vì **không có cuộc revalidation với origin** trong trường hợp đó. Cache hit khi fresh có thể tránh cả request lẫn việc truyền lại body.

**Câu 11.** Một `304` có `Cache-Control: max-age=120` nhưng không có body. Cache nên làm gì?

**Đáp án:** Xác định đúng stored response phù hợp, cập nhật metadata theo quy tắc RFC 9111, rồi tái sử dụng representation đã lưu nếu các điều kiện caching thỏa mãn. Không tạo body mới từ `304`.

**Câu 12.** Tại sao một ETag của bản JSON tiếng Việt không mặc nhiên phù hợp với bản HTML tiếng Anh?

**Đáp án:** Vì đó có thể là **hai selected representations khác nhau** của cùng URI. Cache phải xét `Vary` và metadata lựa chọn; validator không phải ID duy nhất toàn cục.

## Ghi nhớ

- **`If-None-Match` là request field dùng entity tag để đánh giá selected representation.** Nó thường xuất hiện trong conditional `GET` nhằm xác thực lại biểu diễn đã lưu mà không chuyển lại body không đổi.
- Với danh sách ETag, chỉ cần **một tag khớp** theo **weak comparison** để điều kiện không thỏa; với `GET`/`HEAD`, response thường là **`304 Not Modified`**.
- **`304` không có content.** Client/cache phải dùng đúng representation đã lưu, có thể cập nhật metadata; không thay body cũ bằng JSON rỗng.
- Nếu validator không khớp, `GET` được xử lý bình thường, thường dẫn tới **`200` và representation mới** nếu tài nguyên vẫn sẵn có.
- **`If-None-Match: *`** kiểm tra sự tồn tại của biểu diễn hiện tại; hữu ích với `PUT` để tạo khi chưa tồn tại, với precondition thất bại thường trả **`412`**.
- **`If-None-Match` được ưu tiên hơn `If-Modified-Since`**, nhưng không thay thế `If-Match` trong bài toán kiểm soát cập nhật đồng thời.
- Cache cần xét **URI, selected representation, `Vary`, freshness và các quy tắc RFC 9111**, không chỉ một ETag. Ngữ nghĩa này giữ nguyên trên HTTP/1.1, HTTP/2 và HTTP/3.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): entity tags, strong/weak comparison, `If-None-Match` (§13.1.2), conditional requests, `304` và thứ tự đánh giá precondition.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): chọn stored response, `Vary`, freshness, validation và cập nhật metadata khi nhận `304`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): field lines, CRLF, message framing và body.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP fields trên HEADERS frames và content trên streams.
