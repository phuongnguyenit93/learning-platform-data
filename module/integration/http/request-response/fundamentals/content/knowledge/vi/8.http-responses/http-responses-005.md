# Phản hồi không có nội dung với HEAD, 204 và 304

Một HTTP response có thể chứa **status line/status**, các **response headers** và **không có response body**. Điều này thường là hành vi **đúng theo giao thức**, không phải dấu hiệu mạng làm mất dữ liệu. Ba trường hợp quan trọng khi đọc phản hồi là **request dùng method `HEAD`**, **status `204 No Content`** và **status `304 Not Modified`**.

Hãy so sánh ba tình huống:

- Client dùng `HEAD /files/manual.pdf` để hỏi thông tin về tài nguyên mà không tải file: server có thể trả `200 OK` với `Content-Type` và `Content-Length`, nhưng **không gửi byte nội dung của file**.
- Client gửi yêu cầu cập nhật cấu hình, server trả `204 No Content`: thao tác thành công và **không có nội dung để client đọc**.
- Client đã lưu một bản GET và hỏi server bản đó còn mới hay không. Server trả `304 Not Modified`: client **tái sử dụng representation đã cache** thay vì đợi body mới trong `304`.

Trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, đây là kiến thức nối giữa method, status code, headers, cache, body, phiên bản HTTP và quản lý kết nối. Đọc đúng những phản hồi này giúp tránh lỗi parse JSON rỗng, treo khi đọc sai độ dài và tải lại tài nguyên không cần thiết.

## 1. “Không có nội dung” nghĩa là gì?

Trong bài này, **không có response content/body** nghĩa là sau phần header, **không có byte nào thuộc phần nội dung của phản hồi hiện tại**. Response vẫn có thể có status code và các header rất hữu ích.

Với HTTP/1.1, một phản hồi thông thường được biểu diễn:

```text
HTTP/1.1 200 OK\r\n
Content-Type: application/json\r\n
Content-Length: 11\r\n
\r\n
{"ok":true}
```

Đối với response không có nội dung, thông điệp kết thúc ngay sau dòng trống chấm dứt phần header (ngoại trừ việc kết nối có thể được tái sử dụng để phục vụ request khác):

```text
HTTP/1.1 204 No Content\r\n
Cache-Control: no-store\r\n
\r\n
[Hết response; không có body]
```

Trong hai ví dụ, các chuỗi `\r\n` minh họa cặp byte **CRLF** và dòng trống giữa header/content. Dòng `[Hết response; không có body]` là lời chú thích, **không phải byte được gửi**.

**Không có body** khác với các dạng dữ liệu sau:

| Trường hợp | Có content hay không? | Ý nghĩa |
|---|---|---|
| `204 No Content` | **Không** | Thành công và không có response content theo ngữ nghĩa mã |
| `200 OK` kèm JSON `null` | **Có**, bốn byte ASCII `null` | Response có một giá trị JSON là `null` |
| `200 OK` kèm JSON `{}` | **Có**, hai byte ASCII `{}` | Response có một object JSON rỗng |
| `200 OK` với `Content-Length: 0` | Không có byte content, nhưng status là `200` | Phải hiểu theo method và contract; không tự đổi nghĩa thành `204` |
| `HEAD` trả `200` và `Content-Length: 1024` | **Không** | `1024` có thể mô tả độ dài content **nếu là GET tương ứng**, không phải số byte hiện đang truyền |
| `304 Not Modified` | **Không** | Client dùng bản đã lưu nếu có bản phù hợp |

Đặc biệt, **kết thúc response không đồng nghĩa đóng kết nối**. Trên HTTP/1.1, một kết nối có thể tiếp tục phục vụ request khác. Trên HTTP/2 và HTTP/3, việc kết thúc được biểu diễn qua stream/frame; cũng không cần đóng toàn bộ kết nối.

## 2. Bảng so sánh nhanh HEAD, 204 và 304

Ba khái niệm nằm ở **hai lớp khác nhau**: `HEAD` là **HTTP request method**; `204` và `304` là **response status codes**. Chúng có thể kết hợp, ví dụ một request `HEAD` có thể nhận status `200` hoặc `304`.

| Khía cạnh | Response cho `HEAD` | `204 No Content` | `304 Not Modified` |
|---|---|---|---|
| Điều kiện xuất hiện | Client gửi method `HEAD` | Server chọn mã trạng thái `204` | Request `GET` hoặc `HEAD` có điều kiện xác nhận representation phù hợp |
| Thông điệp chính | Trả metadata như khi lấy tài nguyên bằng `GET`, nhưng không truyền content | Request đã thành công, không có content để trả | Representation được client lưu vẫn phù hợp theo điều kiện đã gửi |
| Response body | **Không có** với bất kỳ status của response cho `HEAD` | **Không có** | **Không có** |
| `Content-Length` | **Có thể có**, khi bằng kích thước content của `GET` tương ứng | **Không được gửi** | **Có thể có**, chỉ khi bằng độ dài content của response `200` tương ứng |
| Header cần chú ý | `Content-Type`, `Content-Length`, `ETag`, `Last-Modified` | Metadata trạng thái mới, `ETag`/`Cache-Control` nếu phù hợp | `ETag`, `Cache-Control`, `Date`, `Vary` và quy tắc cập nhật cache |
| Hành động client | Đọc metadata, **không đọc body** | Xác nhận thành công, **không parse JSON** | Cập nhật metadata cache và dùng lại bản đã lưu theo quy tắc |

Đừng dùng điều kiện kiểu `status == 200` để suy ra chắc chắn có body: `HEAD` có thể trả `200` mà không truyền content. Cũng đừng dùng `Content-Length > 0` để suy ra phải đợi body: giá trị này có ý nghĩa **đặc biệt** với `HEAD` và `304`.

## 3. HEAD: lấy metadata mà không tải representation

### 3.1. Ngữ nghĩa của method HEAD

`HEAD` tương tự `GET` ở mục đích truy xuất thông tin tài nguyên, nhưng server **MUST NOT** gửi response content cho request HEAD. Một HEAD thành công thường trả các header mà server sẽ gửi cho GET cùng URL và các điều kiện request, trừ những trường chỉ có thể xác định khi thực sự tạo content hoặc có quy tắc khác.

Ứng dụng của HEAD gồm:

- Kiểm tra tài nguyên có tồn tại và có thể truy cập trong ngữ cảnh hiện tại hay không.
- Xem `Content-Type` trước khi quyết định có tải file.
- Lấy `Content-Length` để ước lượng kích thước **representation của GET tương ứng**, nếu server có cung cấp chính xác.
- Xem `ETag`/`Last-Modified` để quyết định có cần kiểm tra lại bản cache.
- Kiểm tra headers HTTP, redirect hoặc chính sách cache mà không cần truyền body.

HEAD là method **safe** và **idempotent** theo định nghĩa HTTP. Nhưng **không nên giả định HEAD luôn rẻ**: server vẫn có thể cần truy vấn cơ sở dữ liệu hoặc tính toán metadata. Đồng thời, một HEAD `200` không cam kết GET thực hiện **sau đó** sẽ chắc chắn `200`, vì dữ liệu, quyền, headers và điều kiện mạng có thể thay đổi.

### 3.2. GET và HEAD trên cùng tài nguyên

Giả sử tại thời điểm quan sát, representation trả về khi GET `/hello` có đúng **11 byte ASCII** là `Hello world`:

```http
GET /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11
ETag: "hello-v1"

Hello world
```

Khi gửi HEAD tương ứng:

```http
HEAD /hello HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 11
ETag: "hello-v1"

```

Phản hồi HEAD **kết thúc tại dòng trống**. Không có `Hello world` phía sau, dù header `Content-Length: 11` vẫn xuất hiện. Số 11 ở đây mô tả độ dài nội dung server sẽ gửi trong GET tương ứng, **không phải 11 byte mà client phải tiếp tục đọc trong HEAD**.

Nếu server không thể biết độ dài GET tương ứng, nó có thể **bỏ `Content-Length`**; không được gửi một giá trị suy đoán thiếu chính xác. Các header cũng có thể phụ thuộc thương lượng nội dung như `Accept`, `Accept-Encoding`, ngôn ngữ, xác thực hoặc trạng thái tài nguyên.

### 3.3. HEAD không đảm bảo status là 200

HEAD có thể nhận:

- `301`/`302`/`307`/`308` nếu tài nguyên được chuyển hướng; xem `Location` và quy tắc redirect của method.
- `404 Not Found` nếu tài nguyên không tìm thấy trong ngữ cảnh request.
- `401 Unauthorized` nếu cần xác thực thích hợp; xem `WWW-Authenticate`.
- `304 Not Modified` khi một HEAD có điều kiện xác nhận bản cache phù hợp.
- `500`/`503` khi server gặp lỗi.

**Bất kể status nào trong các trường hợp trên, response cho method HEAD không có response content.** Nếu endpoint lỗi và bình thường sẽ trả body lỗi cho GET, HEAD cũng chỉ trả headers thích hợp.

### 3.4. Đừng dùng HEAD như phép kiểm tra bảo đảm thao tác tương lai

Ví dụ client gửi HEAD để kiểm tra file tồn tại rồi GET:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEAD /files/manual.pdf
    S-->>C: 200 OK + Content-Length (không có body)
    Note over C,S: Tài nguyên có thể thay đổi giữa hai request
    C->>S: GET /files/manual.pdf
    S-->>C: 404 Not Found (có thể xảy ra)
```

HEAD không tạo khóa giữ trạng thái cho request tiếp theo. Khi cần bảo đảm phiên bản representation, client nên dùng điều kiện thích hợp với validator như `ETag`, `If-Match` hoặc `If-None-Match` theo yêu cầu của thao tác và contract.

## 4. 204 No Content: thành công và không có body

### 4.1. Khi nào dùng 204?

`204 No Content` có nghĩa server đã thực hiện thành công request và không cần gửi nội dung phản hồi. Nó thường phù hợp khi client đã có giao diện/representation cần thiết và chỉ cần biết thao tác đã được áp dụng.

Ví dụ một API cập nhật cài đặt:

```http
PUT /v1/users/42/preferences HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 16

{"theme":"dark"}
```

Server xác nhận cập nhật:

```http
HTTP/1.1 204 No Content
ETag: "preferences-v8"
Cache-Control: no-store

```

Đây là **kết quả thành công**. Client có thể cập nhật trạng thái giao diện theo contract mà không phải parse JSON. `ETag` có thể cung cấp validator cho representation hiện tại sau cập nhật. Request có 16 byte JSON; điều đó **không** có nghĩa response phải có 16 byte.

Một API cũng có thể chọn `200 OK` kèm representation mới sau cập nhật, hoặc `202 Accepted` nếu mới **tiếp nhận** tác vụ để xử lý sau. Chọn mã dựa trên **kết quả thực tế mà endpoint cam kết**.

### 4.2. Quy tắc framing đặc biệt của 204

Với `204`:

1. **Không được gửi response content/body.** Phần phản hồi kết thúc ngay sau vùng header.
2. **Không được gửi `Content-Length` trong response 204**, kể cả `Content-Length: 0`. Quy tắc này nghiêm hơn việc “giá trị bằng không”.
3. Không dùng framing nội dung kiểu `Transfer-Encoding: chunked` cho response này.
4. Server vẫn có thể gửi header hợp lệ như `ETag` hoặc `Cache-Control` khi có ý nghĩa.

Ví dụ **không phù hợp**:

```http
HTTP/1.1 204 No Content
Content-Length: 0

```

Điều làm ví dụ sai là **header `Content-Length` bị cấm cho 204**; nó không trở nên hợp lệ chỉ vì giá trị bằng 0. Tương tự, một server gửi JSON sau `204` là vi phạm ngữ nghĩa thông điệp. Các byte dư đó có thể làm rối bộ đọc giao thức và gây sự cố cho phản hồi tiếp theo nếu kết nối được tái sử dụng.

### 4.3. 204 không đồng nghĩa xóa tài nguyên

Nhiều API dùng `204` sau `DELETE`, nhưng đó chỉ là một cách sử dụng. Server có thể trả `204` sau `PUT` hoặc `PATCH`, và một request `DELETE` cũng có thể trả `200` kèm representation kết quả hoặc `202` nếu việc xóa diễn ra bất đồng bộ.

Không suy ra “đã xóa tài nguyên” chỉ vì nhìn thấy `204`. Hãy đọc **method, URL và API contract**. Đồng thời, `204` không tự có nghĩa “không được cache”: chính sách cache còn phụ thuộc method và các chỉ dẫn cache. Với dữ liệu nhạy cảm hay nhanh đổi, hãy cấu hình `Cache-Control` phù hợp.

### 4.4. 204 khác 200 có body rỗng

`200 OK` có thể trả content dài 0 byte. Còn `204` **có ý nghĩa rõ ràng là không có response content**. Nếu một API quy định `200` với JSON cho kết quả thành công, client nên kiểm tra đúng format/contract; không tự coi body không hợp lệ là `204`. Ngược lại, với `204`, client tuyệt đối không nên gọi JSON parser trên response.

## 5. 304 Not Modified: xác nhận cache, không gửi lại nội dung

### 5.1. Cơ chế conditional request

Khi client đã lưu một representation của GET, server có thể cấp validator như `ETag` hoặc `Last-Modified`. Lần sau, client gửi request có điều kiện để kiểm tra liệu bản lưu còn dùng được.

Lần đầu:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=0
ETag: "catalog-v5"
Vary: Accept
Connection: close

{"version":5,"items":[]}
```

Client lưu body và các metadata cần thiết. Khi bản lưu cần xác thực lại, nó gửi:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "catalog-v5"

```

Nếu representation vẫn phù hợp điều kiện, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v5"
Cache-Control: private, max-age=120
Vary: Accept

```

**304 kết thúc ở dòng trống cuối phần header, không có body JSON.** Cache có thể dùng lại body `{"version":5,"items":[]}` đã lưu, đồng thời cập nhật metadata theo quy tắc HTTP caching. Việc nhận `304` là kết quả xác thực representation; không phải một redirect sang URL mới.

Nếu phiên bản đã thay đổi, server thường trả `200 OK` kèm content mới (trong ngữ cảnh một conditional GET thành công). Nếu client không có representation đã lưu phù hợp, `304` **không thể tự cung cấp dữ liệu**; client/cache có thể phải thực hiện GET không điều kiện hoặc xử lý theo chính sách của mình.

```mermaid
sequenceDiagram
    participant C as Client / HTTP cache
    participant S as Server
    C->>S: GET /v1/catalog
    S-->>C: 200 OK + ETag + JSON
    Note over C: Lưu representation và metadata
    C->>S: GET /v1/catalog + If-None-Match
    alt Validator vẫn phù hợp
        S-->>C: 304 Not Modified + metadata, không có body
        Note over C: Dùng lại body đã cache
    else Representation đã thay đổi
        S-->>C: 200 OK + representation mới
        Note over C: Cập nhật bản cache
    end
```

### 5.2. If-None-Match và If-Modified-Since

Hai cơ chế phổ biến:

| Validator của response | Điều kiện client gửi khi xác thực lại | Ý tưởng |
|---|---|---|
| `ETag: "catalog-v5"` | `If-None-Match: "catalog-v5"` | So sánh entity tag để nhận biết representation còn phù hợp |
| `Last-Modified: Sun, 29 Nov 2026 08:00:00 GMT` | `If-Modified-Since: Sun, 29 Nov 2026 08:00:00 GMT` | Xác thực theo thời gian chỉnh sửa do server công bố |

`ETag` thường phù hợp hơn khi cần phân biệt phiên bản chính xác, kể cả nhiều cập nhật gần nhau. Thời gian `Last-Modified` có độ chính xác giới hạn và có thể không phản ánh mọi khác biệt. Nếu request gửi cả `If-None-Match` và `If-Modified-Since`, server áp dụng quy tắc ưu tiên điều kiện HTTP, trong đó `If-None-Match` được xét trước.

Kết quả `304` xuất hiện trong bối cảnh **GET/HEAD có điều kiện** khi điều kiện cho phép xác nhận bản lưu; các điều kiện tương tự trên method cập nhật có thể dẫn đến mã khác, chẳng hạn `412 Precondition Failed`. Không tùy tiện dùng `304` để biểu thị “không có bản ghi trong cơ sở dữ liệu”.

### 5.3. 304 có headers nhưng không có body

`304` cần truyền những metadata quan trọng để cache hoạt động đúng. Những trường có thể xuất hiện gồm `Date`, `ETag`, `Cache-Control`, `Expires`, `Content-Location` và `Vary`, theo quy tắc của phản hồi GET tương ứng. Server nên hạn chế các representation metadata không cần thiết ngoài những trường hỗ trợ cập nhật cache.

**Content-Length là ngoại lệ đáng chú ý:** server **được phép** gửi `Content-Length` trong response `304` **chỉ khi giá trị bằng độ dài content mà server sẽ gửi trong response `200` cho cùng request**. Dù có header đó, `304` vẫn **không có response content**.

Ví dụ minh họa:

```http
HTTP/1.1 304 Not Modified
ETag: "hello-v1"
Content-Length: 11

```

Giá trị 11 ở đây chỉ hợp lệ nếu response `200` tương ứng thực sự sẽ có **11 byte content**. Client không được đọc 11 byte sau header của `304`. Khi không xác định được độ dài tương ứng, server nên bỏ trường này.

### 5.4. Vary và thương lượng nội dung

Một URL có thể trả JSON hoặc HTML, gzip hoặc không nén, tiếng Việt hoặc tiếng Anh tùy headers request. Nếu server dùng `Vary: Accept` hay `Vary: Accept-Encoding`, cache phải chọn đúng representation/variant trước khi xác thực.

Không dùng ETag của bản JSON chưa nén để kết luận bản HTML hoặc bản nén tương ứng chắc chắn không thay đổi. Cần xét cache key, `Vary` và validator của đúng representation. `304` không có body nên cũng không tự giải quyết lỗi `Content-Type` hoặc chọn nhầm phiên bản.

## 6. Những điểm khác nhau thường gây lỗi

### 6.1. Content-Length không luôn có nghĩa “hãy đọc từng ấy byte”

| Tình huống | Header `Content-Length` | Cách client đúng |
|---|---|---|
| `GET 200 OK`, representation dài 11 byte | Thường là `11` nếu server sử dụng trường này và không có framing xung đột | Đọc body đầy đủ theo framing |
| `HEAD 200 OK` cho tài nguyên trên | Có thể là `11` | **Không** đọc body |
| `204 No Content` | **Không được gửi** | Kết thúc response ngay sau headers |
| `304 Not Modified` | Có thể là `11` nếu giống content của `200` giả định | **Không** đọc body; dùng cache |

Nếu client tự viết HTTP/1.1 parser và đọc tiếp byte sau `HEAD 200 Content-Length: 11`, nó có thể **lấy nhầm đầu của response kế tiếp** thành body của HEAD. Đây là lỗi framing nguy hiểm. Parser phải xét **method của request tương ứng** và **status response** trước khi áp dụng quy tắc xác định độ dài content.

Với HTTP/2 và HTTP/3, body và điểm kết thúc response được biểu diễn bằng stream/frame thay vì dòng văn bản HTTP/1.1. Tuy nhiên, ngữ nghĩa **HEAD, 204 và 304 không mang response content** vẫn giữ nguyên.

### 6.2. Body rỗng khác lỗi mạng

Các tình huống sau không tương đương:

1. Nhận đúng `204`, header đã kết thúc và không có body: response **hoàn chỉnh và hợp lệ**.
2. Nhận đúng `304` nhưng client không có cache: response có nghĩa theo giao thức, nhưng client **chưa có representation để sử dụng**.
3. Gửi HEAD, nhận status và headers: không có content là hành vi **đúng**; không cần chờ byte nữa.
4. Gửi GET, nhận `200` kèm `Content-Length: 5000` nhưng mới nhận 2000 byte rồi kết nối ngắt: response **chưa hoàn chỉnh**.
5. DNS/TLS/timeout trước khi nhận HTTP response: client **không có mã trạng thái** để xử lý.

Đặc biệt với các request có tác dụng phụ như PUT hoặc DELETE, lỗi mạng khiến client có thể **không biết server đã thực hiện thao tác hay chưa**. Không tự gán `204` hoặc kết luận thất bại khi chưa thấy phản hồi; khi retry phải xét tính idempotent và API contract.

### 6.3. Phân biệt 204 với 304

`204` thuộc nhóm `2xx`, nghĩa là **request thành công và không có content**; nó không yêu cầu client có bản cache trước đó. `304` thuộc nhóm `3xx`, nghĩa là **representation đã lưu còn phù hợp theo điều kiện**; để lấy dữ liệu, client cần bản representation đã cache. `304` không phải “thao tác ghi đã hoàn tất nhưng không có dữ liệu”; `204` không có nghĩa “hãy dùng lại bản GET cũ”.

### 6.4. HEAD và 304 có thể xuất hiện cùng nhau

Ví dụ client có validator và chỉ muốn kiểm tra metadata:

```http
HEAD /hello HTTP/1.1
Host: api.example.test
If-None-Match: "hello-v1"

HTTP/1.1 304 Not Modified
ETag: "hello-v1"

```

Trong tình huống này, **cả method HEAD lẫn status 304** đều dẫn tới không có body. Client không nên hiểu rằng đây là hai response, hay rằng server phải gửi nội dung vì status đã thay đổi.

## 7. Thực hành đọc response bằng curl

Các ví dụ dùng endpoint giả định `api.example.test`. Hãy thay bằng dịch vụ thử nghiệm bạn kiểm soát; những lệnh này minh họa cú pháp chứ không mặc định URL tồn tại.

```bash
# HEAD thực sự: xem metadata, không lấy body.
curl --http1.1 -I https://api.example.test/hello

# GET để so sánh status, headers và nội dung.
curl --http1.1 -i https://api.example.test/hello

# Cập nhật ví dụ, quan sát 204 nếu endpoint triển khai theo contract.
curl --http1.1 -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"theme":"dark"}' \
  https://api.example.test/v1/users/42/preferences

# Conditional GET: chỉ nhận 304 nếu validator còn phù hợp.
curl --http1.1 -i \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "catalog-v5"' \
  https://api.example.test/v1/catalog

# Xem chi tiết trao đổi HTTP/1.1 và các header trên kết nối.
curl --http1.1 -v https://api.example.test/hello
```

Ghi nhớ khi dùng curl:

- `-I`/`--head` **gửi request HEAD**. Dùng `-i` trên GET để nhìn headers **và** body; chúng không thay thế nhau.
- Không dùng `-X HEAD` như cách mặc định để mô phỏng HEAD nếu không hiểu lựa chọn body-handling của curl; `-I` diễn đạt đúng ý định hơn.
- `-i` hiển thị header blocks; nếu request đi qua proxy, có `1xx` hoặc redirect, có thể nhìn thấy nhiều status của các **giai đoạn/request khác nhau**.
- `If-None-Match` **không buộc** server luôn gửi `304`; nếu validator không trùng hoặc điều kiện không áp dụng, server có thể gửi response khác.
- `-v` có thể hiển thị token/cookie; không chia sẻ log chứa thông tin nhạy cảm.

## 8. Xử lý trong Java và JavaScript

### 8.1. Java 11+: xét method và status trước khi parse body

Ví dụ sử dụng `java.net.http.HttpClient` để đọc metadata HEAD và một conditional GET. API cao cấp đã xử lý framing; code vẫn cần phân biệt khi nào dữ liệu body có ý nghĩa.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class NoContentResponses {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI uri = URI.create("https://api.example.test/hello");

        HttpRequest headRequest = HttpRequest.newBuilder(uri)
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();
        HttpResponse<byte[]> headResponse =
                client.send(headRequest, HttpResponse.BodyHandlers.ofByteArray());

        inspect("HEAD", headResponse);

        HttpRequest conditionalGet = HttpRequest.newBuilder(uri)
                .header("If-None-Match", "\"hello-v1\"")
                .GET()
                .build();
        HttpResponse<byte[]> getResponse =
                client.send(conditionalGet, HttpResponse.BodyHandlers.ofByteArray());

        inspect("GET", getResponse);
    }

    private static void inspect(String method, HttpResponse<byte[]> response) {
        int status = response.statusCode();
        System.out.println(method + " -> HTTP " + status);
        System.out.println("Content-Length header: " + response.headers()
                .firstValue("Content-Length").orElse("(không có)"));

        if ("HEAD".equals(method) || status == 204 || status == 304) {
            System.out.println("Không có response content để parse.");
            if (status == 304) {
                System.out.println("Cần representation đã cache phù hợp.");
            }
            return;
        }

        if (status >= 200 && status < 300) {
            System.out.println("Đã nhận " + response.body().length + " byte.");
            // Xác thực Content-Type/schema trước khi đọc dữ liệu nghiệp vụ.
        } else {
            System.out.println("Xử lý HTTP status và body lỗi theo API contract.");
        }
    }
}
```

Lệnh `BodyHandlers.ofByteArray()` lưu content trong bộ nhớ và chỉ thích hợp cho ví dụ/tài nguyên nhỏ. Với file lớn, nên dùng cơ chế streaming hoặc handler ghi file; với dữ liệu thực cần giới hạn tài nguyên, timeout và xử lý ngoại lệ I/O. Ví dụ trên không tự cấu hình HTTP cache; một status `304` không tạo ra bản cache trong ứng dụng nếu bạn chưa lưu nó. Mục đích là minh họa **không đọc body đối với HEAD/204/304**, không phải triển khai bộ cache hoàn chỉnh.

### 8.2. JavaScript fetch: tránh parse JSON trên response không có body

```javascript
async function inspectResource(url) {
  const head = await fetch(url, { method: "HEAD" });
  console.log("HEAD status:", head.status);
  console.log("GET size estimate:", head.headers.get("content-length"));
  // Không gọi head.json(): HEAD không có response content.

  const response = await fetch(url);
  if (response.status === 204) {
    return { kind: "success-no-content" };
  }
  if (response.status === 304) {
    // Chỉ áp dụng nếu ứng dụng sở hữu và quản lý cache tương ứng.
    return { kind: "not-modified" };
  }
  if (!response.ok) {
    return { kind: "http-error", status: response.status };
  }

  const type = response.headers.get("content-type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) {
    return { kind: "unexpected-content-type", contentType: type };
  }
  return { kind: "data", value: await response.json() };
}
```

Lưu ý: trong trình duyệt, **HTTP cache có thể xử lý `304` nội bộ** rồi cung cấp representation đã lưu cho JavaScript, nên `fetch` thường không phơi bày `304` như khi dùng curl để xem trao đổi mạng thô. Hàm trên chỉ minh họa nhánh khi thực sự quan sát thấy status; nó không triển khai cache. Tương tự, `response.ok` chỉ cho biết status thuộc `2xx`; `HEAD` với `200` có `ok=true` mà vẫn **không có body**.

Với API trả JSON theo contract, code production còn cần xử lý `Content-Type` có tham số/biến thể, kiểm tra schema và các trường hợp `205`, lỗi mạng hoặc response bất thường. Không gọi `response.json()` chỉ vì `response.ok` là true.

## 9. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Luôn parse JSON sau `2xx` | `204` hoặc `HEAD 200` gây lỗi đọc body | Xét method/status trước khi parse |
| Đọc `Content-Length` ở HEAD như số byte đang tải | Chờ không cần thiết, parser socket có thể đọc nhầm message kế tiếp | Dùng độ dài như **metadata của GET tương ứng** |
| Gửi `Content-Length: 0` trong `204` | Không đúng ràng buộc của 204 | Bỏ `Content-Length` hoàn toàn |
| Đợi body sau `304` | Timeout hoặc đọc nhầm bytes | Dùng representation đã cache, cập nhật metadata |
| Gọi `304` là redirect và chờ `Location` | Không sử dụng được cache | Xử lý `304` là xác nhận điều kiện |
| Xem `200` body rỗng là `204` | Đánh mất contract và ngữ nghĩa trạng thái | Phân biệt status thực tế |
| Không xét `Vary` khi cache | Trả nhầm ngôn ngữ/định dạng hoặc dữ liệu | Chọn đúng variant và validator |
| Gộp timeout với `204` | Báo thành công khi chưa nhận response | Phân biệt network exception và HTTP status |

Khi debug ở giữa nhiều tầng proxy/CDN, hãy ghi rõ **method, URL, HTTP version, status, headers, cache state và đoạn kết thúc response**. Một client dùng HTTP/2 có thể nối đến proxy, rồi proxy dùng HTTP/1.1 về origin; status vẫn có cùng ngữ nghĩa dù encoding/framing khác.

## 10. Bài tập đọc phản hồi

Xét từng trường hợp và trả lời: có body không, cần đọc `Content-Length` như thế nào, client nên làm gì?

**A — Truy vấn metadata:**

```http
HEAD /files/report.pdf HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 8192

```

**B — Cập nhật thành công:**

```http
HTTP/1.1 204 No Content
ETag: "profile-v4"

```

**C — Xác nhận bản cache:**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v5"
Cache-Control: max-age=120

```

**D — Nội dung thật bị thiếu do mạng:**

```text
Request: GET /files/report.pdf
Status: 200 OK
Content-Length: 8192
Đã nhận 4000 byte, sau đó kết nối bị ngắt.
```

**E — Header không phù hợp:**

```http
HTTP/1.1 204 No Content
Content-Length: 0

```

**Giải thích:**

1. **A:** Không có body do method `HEAD`. `8192` có thể biểu thị độ dài content của GET tương ứng; client không đợi nhận 8192 byte.
2. **B:** Status `204` báo request thành công, không có content để parse. `ETag` là metadata có thể hữu ích cho phiên bản hiện tại.
3. **C:** Status `304` không có body. Nếu có bản cache phù hợp, client tái sử dụng body đã lưu theo quy tắc cache và cập nhật metadata; nếu không có, cần xử lý tình huống thiếu representation.
4. **D:** Đây là **body truyền thiếu**, không phải phản hồi không có nội dung theo ngữ nghĩa. Status `200` đã nhận nhưng response chưa hoàn chỉnh.
5. **E:** `Content-Length` bị cấm với `204`, kể cả giá trị 0; server phải bỏ header này.

## 11. Checklist triển khai

1. **Đọc request method trước.** Nếu là `HEAD` thì response không có content, dù status và headers có thể giống GET tương ứng.
2. **Đọc status thật.** `204` báo thành công không kèm body; `304` báo representation đã lưu còn dùng được theo điều kiện.
3. **Không dùng Content-Length để phủ quyết quy tắc không có body.** Với `HEAD` và `304`, độ dài có thể mô tả representation GET giả định; với `204` thì header này bị cấm.
4. **Đọc headers đúng mục đích.** `ETag`, `Last-Modified`, `Cache-Control`, `Vary` và `Content-Type` có ý nghĩa ngay cả khi không có body.
5. **Phân biệt body rỗng và body bị cắt.** Nếu response cho GET hứa nội dung nhưng tải chưa đủ, cần xử lý lỗi truyền tải.
6. **Đọc API contract.** `204` không có JSON; `200` JSON `null` hoặc `{}` là dữ liệu thực và cần xử lý khác.
7. **Áp dụng cache có kiểm soát.** `304` chỉ hữu ích khi có representation phù hợp để tái sử dụng; xét validator và `Vary`.
8. **Kiểm tra phiên bản giao thức.** HTTP/1.1 dùng status line và quy tắc framing riêng; HTTP/2/3 dùng `:status` và frames, nhưng không thay đổi ngữ nghĩa HEAD/204/304.

**Nguyên tắc cốt lõi:** `HEAD` trả **metadata không kèm representation**, `204` thông báo **thao tác thành công mà không có content**, và `304` cho biết **dùng lại representation đã cache** theo điều kiện đã xác nhận. Phân biệt chúng bằng **method + status + headers + ngữ cảnh cache** giúp client đọc đúng HTTP response và không nhầm “không có body” với lỗi hoặc mất dữ liệu.
