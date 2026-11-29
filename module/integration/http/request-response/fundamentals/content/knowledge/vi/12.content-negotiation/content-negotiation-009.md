# Vary và quan hệ giữa thương lượng nội dung với khóa lưu đệm

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích vì sao cùng **URI** có thể tạo ra nhiều response khác nhau khi server thương lượng qua `Accept`, `Accept-Language` hoặc `Accept-Encoding`.
2. Phân biệt **khóa cache sơ cấp** dựa trên method và URI đích với **các điều kiện lựa chọn response đã lưu** do `Vary` khai báo.
3. Đọc chính xác `Vary`: danh sách **tên request header** (không phải các giá trị được chọn), cách cache so khớp request cũ/mới, và ý nghĩa đặc biệt của `Vary: *`.
4. Phân tích cache hit/miss khi client đổi media type, ngôn ngữ hoặc khả năng giải nén.
5. Biết `Vary` phối hợp với `Cache-Control`, `ETag`, `304 Not Modified` và cache trung gian như CDN/reverse proxy ra sao.
6. Phát hiện các lỗi cache trả nhầm JSON/HTML, bản dịch hoặc content coding; tránh sử dụng `Vary` như cơ chế bảo vệ dữ liệu riêng tư.
7. Thiết kế kịch bản thực hành và đọc đúng request–response để xác minh cache hoạt động theo HTTP.

Bài thuộc chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module khảo sát toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức, kết nối và cache. Ở đây, điểm nối quan trọng là: **server chọn biểu diễn dựa trên request header; cache phải biết những request header nào có thể làm response thay đổi**.

> **Ý chính:** `Vary` giúp cache phân biệt các *biến thể* được phục vụ cho **cùng tài nguyên**. Nó bổ sung điều kiện so khớp request cho việc **dùng lại response đã lưu**; tự thân nó không quyết định một response có được lưu hoặc còn mới hay không.

---

## 1. Bài toán: cùng URL nhưng trả JSON hoặc HTML

Giả sử tài nguyên bài học được nhận diện bởi:

```text
https://learn.example.test/lessons/42
```

Server có hai biểu diễn:

| Client yêu cầu | Response thành công có thể trả |
| --- | --- |
| `Accept: application/json` | `Content-Type: application/json` và body JSON |
| `Accept: text/html` | `Content-Type: text/html` và body HTML |

Cả hai request có cùng method `GET`, cùng URI và cùng tài nguyên logic. Nhưng **body và metadata được chọn** có thể khác.

Xét tình huống cache ở giữa client và server:

```mermaid
sequenceDiagram
    participant A as Client A (JSON)
    participant K as Shared Cache
    participant S as Origin Server
    participant B as Client B (HTML)
    A->>K: GET /lessons/42 + Accept: application/json
    K->>S: Cache miss, chuyển request
    S-->>K: 200 JSON + Vary: Accept
    K-->>A: JSON
    B->>K: GET /lessons/42 + Accept: text/html
    Note over K: Phải so khớp Vary: Accept
    K->>S: Không dùng lại bản JSON
    S-->>K: 200 HTML + Vary: Accept
    K-->>B: HTML
```

Nếu cache chỉ quan tâm `GET` và URI mà bỏ qua yếu tố server dùng để chọn biểu diễn, B có nguy cơ nhận **JSON thay vì HTML**. B có thể hiển thị sai, parse sai dữ liệu hoặc gặp lỗi định dạng.

Cơ chế giải quyết là server khai báo **`Vary: Accept`** trong các response có lựa chọn biểu diễn phụ thuộc vào `Accept`. Cache từ đó biết request cần được so sánh theo `Accept` trước khi lấy response đã lưu cho một người gọi khác.

## 2. Khóa cache sơ cấp và điều kiện thứ cấp theo `Vary`

Khi quyết định dùng lại response đã lưu, cache HTTP thường bắt đầu từ **method** và **URI đích** (*cache key sơ cấp*). Với các response tương ứng, `Vary` cung cấp những **request header** bổ sung cần được so sánh giữa request tạo ra response đã lưu với request đang đến.

Một mô hình khái niệm:

```text
Primary key:
    request method + target URI

Candidates with the same primary key:
    stored HTTP responses

For each candidate response:
    read that stored response's Vary field
    compare listed request headers:
        original request that produced the response
        current incoming request

Only a matching, reusable, fresh/validated response
may be served from cache.
```

Đây là mô hình giúp hiểu cơ chế, **không phải định dạng khóa lưu trữ bắt buộc của từng CDN hay thư viện cache**. Một implementation có thể chuẩn hóa request, tổ chức chỉ mục riêng, hoặc lưu nhiều biểu diễn dưới cùng khóa sơ cấp.

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Khóa sơ cấp** | Request nào nhắm tới cùng tài nguyên/method để xét response đã lưu? | `GET https://learn.example.test/lessons/42` |
| **`Vary` / điều kiện lựa chọn thứ cấp** | Những request header nào cần khớp trước khi tái sử dụng một response? | `Accept`, `Accept-Language` |
| **Tính mới (freshness)** | Response đã lưu còn được dùng lại mà chưa revalidate không? | `Cache-Control: max-age=300` |
| **Khả năng lưu/dùng lại** | Policy có cho phép cache lưu và tái sử dụng không? | `Cache-Control: public`, `private`, `no-store` |
| **Xác thực lại (validation)** | Response đã lưu còn phù hợp với trạng thái tài nguyên không? | `ETag`, `If-None-Match`, `304` |

Nói “`Vary` thêm trường vào khóa cache” là cách nói tắt dễ hiểu, nhưng cần nhớ quy tắc chuẩn thực tế: **cache dùng thông tin `Vary` trong response đã lưu để kiểm tra request tạo ra response đó và request hiện tại**. `Vary` chỉ nêu **tên các trường**, không phải một giá trị được server chốt vào response.

## 3. Cú pháp `Vary` và cách đọc

`Vary` là **response header**. Giá trị thường là danh sách tên request header, phân tách bằng dấu phẩy:

```http
Vary: Accept
```

```http
Vary: Accept-Language
```

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Tên header không phân biệt chữ hoa/chữ thường; `accept-language` và `Accept-Language` trỏ tới cùng tên trường theo HTTP. Viết hoa đầu từ chỉ là quy ước trình bày.

**Không viết giá trị của client vào `Vary`.** Ví dụ sau diễn đạt sai mục đích của `Vary`:

```http
Vary: Accept: application/json
```

`Vary` yêu cầu **tên field** `Accept`, không phải chuỗi `Accept: application/json`. Giá trị `application/json` nằm trong **request** tạo response, được cache ghi nhận để so khớp.

### Khi có nhiều yếu tố quyết định biểu diễn

Server có thể thương lượng đồng thời:

| Header request ảnh hưởng lựa chọn | Header response mô tả biểu diễn đã chọn | Ví dụ `Vary` |
| --- | --- | --- |
| `Accept` | `Content-Type` | `Vary: Accept` |
| `Accept-Language` | `Content-Language` | `Vary: Accept-Language` |
| `Accept-Encoding` | `Content-Encoding` (khi có nén) | `Vary: Accept-Encoding` |
| Cả ba header | Cả ba nhóm metadata tương ứng | `Vary: Accept, Accept-Language, Accept-Encoding` |

Điểm mấu chốt: **`Content-Type`, `Content-Language`, `Content-Encoding` mô tả response đã chọn**; còn **`Vary` mô tả những input của quá trình chọn response cần cache chú ý**.

### Header trong `Vary` có cần luôn hiện diện trong request không?

Không. Nếu một response được chọn dựa trên việc request **có hoặc không có** `Accept-Language`, tên trường đó vẫn có thể nằm trong `Vary`.

Khi so khớp, cache phải xử lý đúng trường **vắng mặt** ở request gốc và request hiện tại. Trong những trường hợp thích hợp, cache có thể chuẩn hóa giá trị field theo ngữ nghĩa, ví dụ chuẩn hóa whitespace, ghép dòng hoặc thứ tự mục khi phép so sánh cho phép. Không nên suy rằng mọi cache đều so sánh từng byte của header một cách đơn giản, cũng không nên giả định hai danh sách khác thứ tự luôn đồng nghĩa.

## 4. Một lượt đọc cache hit/miss theo `Vary: Accept`

Giả sử server có JSON và HTML, response có thể được cache trong 5 phút. Client A:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
```

Server chọn JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

Cache lưu response cùng thông tin về request A, bao gồm `Accept: application/json`.

Sau đó client B gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
```

Nếu response còn **fresh**, phù hợp với quy tắc cache và các điều kiện khác, cache **có thể dùng lại** bản JSON vì request B khớp điều kiện `Vary: Accept`. Trường hợp này là **cache hit** có khả năng phục vụ trực tiếp, không cần gọi origin.

Client C gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
```

Cache xét bản JSON đã lưu: `Accept` trong request C **không khớp** `Accept` tương ứng từ request A theo ý nghĩa lựa chọn. Do đó cache **không được sử dụng bản JSON đó để trả cho C**. Cache có thể tìm một bản HTML khác đã lưu; nếu chưa có, chuyển request về origin.

Giả sử origin trả HTML:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: public, max-age=300
Vary: Accept

<!doctype html>
<html lang="vi">
  <body><h1>Hành trình HTTP</h1></body>
</html>
```

Bây giờ cache có thể giữ cả hai response JSON và HTML với cùng method/URI, mỗi response liên quan đến các giá trị request header tương ứng. Cách tổ chức storage tùy implementation, nhưng kết quả cần đúng: request cần JSON không nhận nhầm HTML, và ngược lại.

### Quy tắc quan trọng

- **Khớp `Vary` chưa đủ để dùng cache:** còn phải xét freshness, cache directives, điều kiện request/response và trạng thái đã được xác thực.
- **Không khớp `Vary` không nhất thiết phải truy cập origin:** có thể có một response đã lưu khác phù hợp.
- **`Vary` không phải yêu cầu origin trả cùng một body cho mọi request có giá trị header giống nhau:** tài nguyên vẫn có thể thay đổi theo thời gian, quyền truy cập và những yếu tố khác.
- **Request có nhiều lựa chọn trong `Accept`** có thể khác request chỉ có JSON dù cùng nhận JSON; cache tuân quy tắc đối sánh của HTTP, không đơn giản tự suy hai request giống nhau vì server đã chọn JSON lần trước.

## 5. `Vary: Accept-Language`: ngăn cache trả nhầm ngôn ngữ

Giả sử tài nguyên `/lessons/42` có bản tiếng Việt và tiếng Anh, đều được trả qua cùng URI. Client A:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: vi, en;q=0.5
```

Server chọn bản tiếng Việt:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=600
Vary: Accept-Language

<html lang="vi"><body><h1>Bài học HTTP</h1></body></html>
```

Client B lại muốn tiếng Anh:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: en, vi;q=0.5
```

Cache phải nhận biết rằng **`Accept-Language` đã thay đổi**, nên không được tái sử dụng bản tiếng Việt chỉ dựa vào URI. Origin có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Cache-Control: public, max-age=600
Vary: Accept-Language

<html lang="en"><body><h1>HTTP lesson</h1></body></html>
```

Nếu server **không** đặt `Vary: Accept-Language` dù nó dùng header này để chọn ngôn ngữ, cache có thể dùng lại sai biến thể. Nếu response được cache chung, người dùng nhận nội dung sai ngôn ngữ dù request hợp lệ.

**Lưu ý về fallback:** `Accept-Language` chỉ thể hiện sở thích. Server có thể trả ngôn ngữ mặc định khi thiếu bản dịch theo hợp đồng API. `Content-Language` phải mô tả ngôn ngữ thực tế, còn `Vary` phải phản ánh request header ảnh hưởng đến việc chọn bản dịch; hai trách nhiệm không thay thế nhau.

### Có phải thêm mọi ngôn ngữ vào `Vary`?

Không. `Vary` chứa **tên header** `Accept-Language` một lần, **không chứa `vi`, `en` hoặc giá trị `q`**. Danh sách ngôn ngữ cụ thể nằm trong request gốc và được cache dùng để so khớp.

Ngoài ra, không phải mọi hệ thống đa ngôn ngữ đều cần `Vary: Accept-Language`. Nếu URI đã cố định ngôn ngữ, ví dụ `/vi/lessons/42` và `/en/lessons/42`, server luôn trả đúng ngôn ngữ theo URI và **không dùng `Accept-Language` để thay đổi response tại URI đó**, thì riêng điều kiện `Vary: Accept-Language` thường không cần.

## 6. `Vary: Accept-Encoding` và các biến thể nén

Một response JSON có thể được gửi:

- Không nén (`identity`), thường **không có `Content-Encoding`**.
- Nén `gzip`, response có `Content-Encoding: gzip`.
- Nén `br`, response có `Content-Encoding: br`.

Cùng `Content-Type: application/json`, nhưng **byte body** khác nhau. Nếu cache trả body gzip cho client không giải mã được gzip, client có thể gặp lỗi.

Client A hỗ trợ gzip:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: gzip
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept-Encoding

[body là byte JSON đã nén gzip]
```

Client B yêu cầu rõ biểu diễn không nén:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: identity
```

Cache không thể dùng biến thể gzip đã lưu cho B vì `Accept-Encoding` không khớp. Origin có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept-Encoding

{"id":42,"title":"Hành trình HTTP"}
```

**Ngay cả response không nén cũng cần `Vary: Accept-Encoding` nếu server dùng request header này để chọn giữa bản nén và không nén.** `Vary` phụ thuộc vào cơ chế lựa chọn, không phụ thuộc việc response hiện tại có `Content-Encoding` hay không.

Đừng nhầm `Accept-Encoding: gzip` với “bắt buộc gửi gzip”: `identity` thường vẫn được chấp nhận khi không bị loại rõ. Và **header `Accept-Encoding` vắng mặt** theo ngữ nghĩa HTTP không đồng nghĩa “chỉ chấp nhận `identity`”. Trong ví dụ kiểm tra trường hợp chỉ nhận không nén, dùng `Accept-Encoding: identity` là cách diễn đạt rõ ràng hơn.

## 7. Nhiều chiều thương lượng và kích thước tập biến thể

Giả sử một endpoint có:

- **2 media type:** JSON và HTML.
- **3 ngôn ngữ:** Việt, Anh, Nhật.
- **2 cách truyền body:** không nén và gzip.

Nếu tất cả tổ hợp đều tồn tại, về lý thuyết có thể có:

```text
2 media types × 3 languages × 2 content codings
= 12 representation variants
```

Nếu server chọn theo cả ba request header, response có thể khai báo:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Một response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language, Accept-Encoding

[body HTML tiếng Việt đã nén gzip]
```

Cache cần xét **cả ba trường** trong request trước khi sử dụng lại response. Nếu một trường thay đổi, request có thể không khớp response đã lưu; phải so sánh theo cơ chế của HTTP, thay vì chọn chỉ theo một chiều thuận tiện.

### Tại sao nhiều giá trị header có thể làm cache hit giảm?

Trình duyệt A có thể gửi:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Trình duyệt B có thể gửi:

```http
Accept-Language: vi, en;q=0.7
```

Cả hai có thể được server trả bản tiếng Việt, nhưng **giá trị request header khác nhau**. Cache tuân `Vary` có thể phải coi chúng là các request không khớp khi chọn một response đã lưu, trừ khi có cơ chế chuẩn hóa hợp lệ theo ngữ nghĩa.

Vì vậy, đưa quá nhiều trường biến thiên không cần thiết vào `Vary` có thể làm giảm tỷ lệ cache hit. Tuy nhiên, **không được bỏ `Vary` cần thiết chỉ để tăng cache hit**: làm vậy có nguy cơ trả sai biểu diễn.

### Một số cách thiết kế hiệu quả

- Dùng **URI tường minh** cho ngôn ngữ hoặc định dạng khi sản phẩm cần link ổn định, dễ chia sẻ.
- Chỉ thương lượng những chiều mà server **thực sự hỗ trợ**.
- Đặt `Vary` đúng các input quyết định biến thể; không tự ý thêm tất cả request header.
- Tại CDN/reverse proxy, xem xét cơ chế chuẩn hóa header hoặc cache key **theo tài liệu của chính hệ thống**, đồng thời bảo đảm không làm sai sở thích và khả năng client.
- Đo cache hit/miss và kiểm tra response thực tế, thay vì chỉ nhìn cấu hình.

Các kỹ thuật cụ thể có thể khác nhau giữa server, framework, cache và CDN. HTTP cung cấp quy tắc ngữ nghĩa; tối ưu lưu trữ là quyết định triển khai.

## 8. `Vary` không thay thế `Cache-Control`

Một lỗi hiểu khái niệm thường gặp là: “Có `Vary` thì response sẽ được cache đúng và luôn được dùng lại.” Trên thực tế:

- `Vary` điều khiển **điều kiện khớp** với response đã lưu.
- `Cache-Control` và các quy tắc cache khác điều khiển **khả năng lưu, dùng lại và tính mới**.
- Khi response đã cũ, cache có thể cần **revalidate** với origin, kể cả khi `Vary` khớp.

Ví dụ response được phép lưu và còn mới trong thời gian nhất định:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
Vary: Accept

{"id":42,"title":"Hành trình HTTP"}
```

Nếu response này được cache phù hợp, cache có thể dùng lại khi còn mới **và** `Accept` khớp.

Ngược lại:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Accept

{"id":42,"title":"Dữ liệu không lưu trữ"}
```

`no-store` chỉ dẫn cache **không lưu** response theo các quy tắc tương ứng. `Vary` không vô hiệu hóa `no-store` và không làm response trở thành cacheable.

So sánh:

| Chỉ thị / header | Tác dụng liên quan đến cache |
| --- | --- |
| `Cache-Control: max-age=300` | Cho phép coi response còn mới tối đa 300 giây theo quy tắc freshness |
| `Cache-Control: public` | Cho phép shared cache lưu response trong các trường hợp phù hợp, kể cả một số response thường bị hạn chế |
| `Cache-Control: private` | Shared cache không được lưu response như một response dùng chung; cache riêng có thể lưu theo các quy tắc khác |
| `Cache-Control: no-store` | Cache không được lưu response theo chỉ thị |
| `Cache-Control: no-cache` | Có thể lưu, nhưng phải revalidate trước khi dùng lại |
| `Vary: Accept` | Chỉ dùng lại response khi request phù hợp về `Accept` và đáp ứng các điều kiện cache khác |

**`no-cache` không đồng nghĩa `no-store`.** Một response với `no-cache` vẫn có thể được lưu, nhưng cache phải xác thực lại trước khi sử dụng.

## 9. `Vary` không phải hàng rào bảo mật cho dữ liệu riêng tư

Giả sử response phụ thuộc vào **tài khoản đang đăng nhập**, cookie hoặc token. Chỉ ghi:

```http
Vary: Cookie
```

chưa đủ để đảm bảo rằng dữ liệu người dùng có thể được lưu an toàn trong **shared cache**. Các quy tắc cho request có `Authorization`, khả năng lưu response cá nhân hóa và cấu hình CDN cần được xem xét riêng.

Một response chứa dữ liệu nhạy cảm có thể cần chính sách như:

```http
Cache-Control: private
```

hoặc:

```http
Cache-Control: no-store
```

tùy mục đích và yêu cầu bảo vệ dữ liệu. Nếu cá nhân hóa dựa trên phiên, việc cache public sai có thể khiến dữ liệu của người này được phục vụ cho người khác; `Vary` không nên được dùng thay cho phân quyền, cơ chế bảo mật hay cấu hình shared cache đúng.

### Ngôn ngữ được chọn từ cookie hay từ `Accept-Language`?

Nếu server dùng **cookie `locale=vi`** để chọn bản dịch, nhưng lại trả:

```http
Vary: Accept-Language
```

thì cache vẫn có thể chọn sai vì **request header thực sự ảnh hưởng đến response là cookie**, chứ không phải `Accept-Language`. Cần thiết kế lại cache policy cho phù hợp: có thể tách URI theo ngôn ngữ, dùng cache riêng hoặc phương thức key được hỗ trợ chính thức của CDN.

Nguyên tắc chung: **`Vary` cần phản ánh input thực tế tham gia lựa chọn response**. Nhưng điều đó **không có nghĩa** cứ liệt kê một header cá nhân hóa là response được phép dùng chung công khai.

## 10. `Vary: *`: trường hợp đặc biệt

Ngoài danh sách tên header, `Vary` có thể có dạng đặc biệt:

```http
Vary: *
```

`*` ở đây **không giống** wildcard trong `Accept: */*` hay `Accept-Encoding: *`.

Ý nghĩa của `Vary: *`: những yếu tố đã ảnh hưởng đến lựa chọn biểu diễn **không thể được cache xác định đầy đủ bằng cách chỉ so sánh một danh sách request header được nêu**. Theo quy tắc cache HTTP, response lưu với `Vary: *` **luôn thất bại khi so khớp** để dùng lại cho một request mới.

| Header | Ý nghĩa |
| --- | --- |
| `Vary: Accept` | So sánh request header `Accept` |
| `Vary: Accept, Accept-Language` | So sánh cả hai request header |
| `Vary: *` | Không thể có request nào khớp `Vary` để dùng lại response đã lưu |

Vì thế, `Vary: *` làm giảm hoặc mất khả năng tái sử dụng response từ cache theo cơ chế bình thường. Nó **không phải lựa chọn tốt để "cache mọi biến thể"**. Nếu server muốn tối ưu CDN cho nhiều biến thể, cần xác định rõ request header/URI hoặc chiến lược cache key có thể quản lý, chứ không đặt `Vary: *` theo phản xạ.

Không được hiểu `Vary: *` là `Cache-Control: no-store`: hai trường có **ngữ nghĩa khác nhau**. Một bên nói về khả năng khớp khi dùng lại, một bên nói về lưu trữ.

## 11. `ETag`, `304 Not Modified` và xác thực lại từng biến thể

`Vary` cũng quan trọng khi response **đã hết hạn freshness** và cache muốn xác thực lại (*revalidation*) với origin.

Giả sử origin có hai bản:

- JSON, strong `ETag: "lesson42-json-v7"`.
- HTML, strong `ETag: "lesson42-html-v7"`.

Server trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept
ETag: "lesson42-json-v7"

{"id":42,"title":"HTTP"}
```

Sau khi response trở nên stale, cache có thể gửi **conditional request** cho biến thể JSON:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
If-None-Match: "lesson42-json-v7"
```

Nếu biểu diễn JSON vẫn đáp ứng điều kiện `If-None-Match`, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
Cache-Control: public, max-age=60
Vary: Accept
ETag: "lesson42-json-v7"
```

Response `304` **không có body biểu diễn**. Cache kết hợp metadata thích hợp từ `304` với response đã lưu theo quy tắc HTTP, rồi có thể dùng lại body JSON còn hợp lệ. `Vary` vẫn quan trọng: xác thực biến thể JSON **không có nghĩa** cache được phép tự phục vụ body JSON cho request `Accept: text/html`.

### `ETag` khi body khác byte

JSON và HTML là hai representation có byte khác nhau; do đó **không nên dùng cùng strong ETag** cho cả hai biến thể đó. Tương tự, body JSON không nén và body JSON gzip thường cần strong validator phân biệt nếu representation data khác nhau.

Một **weak ETag** (ví dụ `W/"lesson42-v7"`) có ý nghĩa so sánh yếu và có thể phù hợp khi hai biểu diễn được coi là tương đương theo ngữ nghĩa. Nhưng weak validator không thay thế yêu cầu khớp `Vary`, và cách dùng còn tùy conditional/range requests.

Đừng coi `ETag` là khóa chọn media type: **`ETag` xác thực một biểu diễn đã lưu**, còn **`Vary` xác định request nào có thể dùng lại biểu diễn đó**.

## 12. `Vary` ở origin, reverse proxy và CDN

Trong kiến trúc nhiều tầng:

```mermaid
flowchart LR
    C[Client] --> B[Browser Cache]
    B --> D[CDN hoặc Reverse Proxy]
    D --> O[Origin Server]
    O --> D
    D --> B
    B --> C
```

Mỗi tầng cache HTTP tuân thủ có thể lưu response và sử dụng `Vary` để so khớp. Tuy nhiên, CDN thực tế còn có **cache key/config riêng**, có thể chuẩn hóa hoặc bỏ qua một số header theo cấu hình; cần xác nhận hành vi cụ thể trên đường đi thực tế.

Ví dụ origin gửi:

```http
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language, Accept-Encoding
```

Nhưng CDN được cấu hình chỉ key theo URL và cố tình không xét `Accept-Language`, nó có thể phục vụ nhầm ngôn ngữ. Khi phát hiện, cần kiểm tra:

1. Origin **có phát `Vary` đúng** với những header nó dùng để chọn biến thể không?
2. Proxy/CDN **có chuyển tiếp các request header** mà origin cần không?
3. Cache policy ở từng tầng **có tôn trọng `Vary`** khi tái sử dụng không?
4. Có cơ chế **biến đổi nội dung** (nén, dịch, chuẩn hóa) tại CDN không, và metadata sau biến đổi còn chính xác không?
5. Các cơ chế cache key tùy chỉnh có làm tách đúng những biến thể mà ứng dụng thực sự trả không?

Một reverse proxy có thể tự nén body. Nếu nó biến body JSON không nén thành gzip, metadata như `Content-Encoding`, `Content-Length`, `ETag` (nếu có) và `Vary` cần nhất quán với response thực tế cuối cùng đến client.

**Cách kiểm thử đáng tin cậy** là quan sát cả origin và client qua proxy/CDN, thay vì chỉ đọc source code cấu hình origin.

## 13. Các sai sót phổ biến

| Sai sót | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Server trả JSON/HTML theo `Accept` nhưng thiếu `Vary: Accept` | Cache có thể trả sai media type | Khai báo `Vary: Accept` trên các response phụ thuộc header đó |
| Server trả `vi`/`en` theo `Accept-Language` nhưng thiếu `Vary` | Người dùng nhận sai ngôn ngữ | Thêm `Vary: Accept-Language` hoặc dùng URI theo ngôn ngữ |
| Chỉ thêm `Vary: Accept-Encoding` khi body có gzip | Biến thể không nén có thể được dùng lại sai | Khai báo nhất quán theo **tiêu chí lựa chọn** |
| Ghi `Vary: application/json` | Sai cú pháp/ý nghĩa vì đây là giá trị media type | Ghi tên trường: `Vary: Accept` |
| Thêm nhiều trường không ảnh hưởng đến response | Cache hit giảm, dữ liệu lưu phân mảnh | Chỉ kê request header thực sự ảnh hưởng lựa chọn |
| Cho rằng `Vary` tự làm response cacheable | Bỏ qua `Cache-Control` và freshness | Tách riêng điều kiện lưu và điều kiện dùng lại |
| Dùng `Vary: Cookie` để bảo vệ dữ liệu tài khoản trong shared cache | Nguy cơ rò rỉ dữ liệu nếu cache policy sai | Dùng chính sách riêng tư/no-store và cấu hình an toàn |
| Dùng `Vary: *` để “nhận tất cả phiên bản” | Response không thể khớp lại để dùng cache | Dùng danh sách tên header phù hợp nếu có thể xác định |
| Dùng cùng strong `ETag` cho body JSON và HTML khác byte | Xác thực biến thể sai ngữ nghĩa | Sử dụng strong validator phù hợp từng representation |
| Cache trả bản `406` không phù hợp cho client khác | Request hợp lệ có thể nhận lỗi sai | Kiểm tra cacheability và `Vary` của response lỗi theo chính sách |
| Chọn ngôn ngữ từ cookie nhưng chỉ `Vary: Accept-Language` | Cache so sánh sai input | Đồng bộ logic chọn biểu diễn và chính sách cache |
| Chỉ kiểm tra `Age` để kết luận hit/miss | Có thể suy sai tình trạng cache | Đối chiếu log/tín hiệu cache và response cuối cùng |

### Response lỗi có cần `Vary`?

Giả sử server có JSON nhưng không có XML; request `Accept: application/xml` nhận `406 Not Acceptable`, còn `Accept: application/json` có thể nhận `200 OK`.

Nếu response lỗi **được lưu và dùng lại**, cache phải phân biệt hai tình huống đó. Khi lựa chọn response theo `Accept`, server cần xét `Vary: Accept` và chính sách cache phù hợp. Một lựa chọn đơn giản cho response lỗi tùy ứng dụng là:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
Vary: Accept

{"title":"Not Acceptable","status":406}
```

`Cache-Control: no-store` trong ví dụ không phải yêu cầu bắt buộc cho tất cả response `406`; nó thể hiện chính sách không lưu response lỗi này.

## 14. Quy trình đọc và kiểm thử thực tế

### 14.1. Dùng `curl` quan sát biến thể

Các lệnh sau **giả định bạn đã tự triển khai** API ở `http://localhost:8080/lessons/42` có JSON/HTML và tiếng Việt/tiếng Anh. Không thể giả định có cache thực sự chỉ vì server chạy local; muốn kiểm tra cache hit/miss cần **bật cache của browser/reverse proxy/CDN hoặc một HTTP cache phù hợp**.

Yêu cầu JSON:

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Yêu cầu HTML cùng URI:

```bash
curl -i \
  -H 'Accept: text/html' \
  http://localhost:8080/lessons/42
```

Yêu cầu hai ngôn ngữ:

```bash
curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: vi' \
  http://localhost:8080/lessons/42

curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: en' \
  http://localhost:8080/lessons/42
```

Yêu cầu gzip rồi không nén:

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons/42

curl -i \
  -H 'Accept-Encoding: identity' \
  http://localhost:8080/lessons/42
```

Tùy phiên bản và cấu hình, `curl` có thể tự thêm một số request header và tự giải nén body khi dùng `--compressed`. Kiểm tra request thực tế bằng `curl -v` khi cần phân biệt byte trên mạng với body đã xử lý.

### 14.2. Những thứ cần quan sát

| Nhóm | Cần xác minh |
| --- | --- |
| **Request** | URI, method, `Accept`, `Accept-Language`, `Accept-Encoding` thực sự gửi |
| **Response status** | `200`, `304`, `406` hoặc status khác; có phù hợp hợp đồng không? |
| **Representation metadata** | `Content-Type`, `Content-Language`, `Content-Encoding` có khớp body không? |
| **Cache policy** | `Cache-Control`, `Expires` (nếu có) và khả năng lưu/dùng lại |
| **`Vary`** | Có nêu những request header thực sự ảnh hưởng đến lựa chọn response không? |
| **Validator** | `ETag`, `Last-Modified` (nếu có), có xử lý xác thực lại biến thể đúng không? |
| **Cache observation** | Log origin/proxy, response `Age` hoặc header chẩn đoán cache riêng của CDN khi có |
| **Body** | Có đúng media type, ngôn ngữ và cách mã hóa client chấp nhận? |

Một response có `Age` có thể cho biết sự liên quan đến cache, nhưng **`Age` riêng lẻ không chứng minh đầy đủ mọi quyết định hit/miss**. Một số CDN có header chẩn đoán riêng; nếu không có, so sánh log của origin với số request đến cache.

### 14.3. Bảng ca kiểm thử

Giả sử server chọn biến thể theo `Accept`, `Accept-Language` và `Accept-Encoding`, mỗi chiều có hai lựa chọn, và response được cache khi policy cho phép:

| Ca | Request thay đổi | Điều cần xác nhận |
| --- | --- | --- |
| T1 | Gửi lại request JSON/`vi`/gzip giống hệt | Nếu response còn mới, cache **có thể** phục vụ response đã lưu |
| T2 | JSON → HTML, giữ ngôn ngữ và coding | Không dùng nhầm JSON đã lưu cho HTML |
| T3 | `vi` → `en`, giữ media type và coding | Không dùng nhầm tiếng Việt đã lưu cho tiếng Anh |
| T4 | `gzip` → `identity` | Không dùng nhầm body gzip cho client yêu cầu không nén |
| T5 | Thiếu `Accept` | Server chọn default theo hợp đồng và cache so khớp đúng trường vắng mặt |
| T6 | `Accept` có `q=0` loại một media type | Không dùng nhầm biểu diễn bị từ chối trong lựa chọn response |
| T7 | Response `Cache-Control: no-store` | Không tái sử dụng như response được lưu, dù `Vary` khớp |
| T8 | Response stale với `ETag` | Conditional request và `304` diễn ra cho đúng biến thể |
| T9 | Server chọn ngôn ngữ theo cookie | Shared cache không được rò rỉ phản hồi giữa tài khoản/phiên |
| T10 | Response có `Vary: *` | Cache không so khớp thành công để dùng lại response đó |

Để phân biệt **cache miss vì `Vary`** với **cache miss vì response stale, không cacheable hoặc bị chính sách khác chặn**, cần ghi nhận trạng thái cache và request/response gốc.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Server trả JSON và HTML theo `Accept` cùng URI. Nếu cache chỉ key theo URI, lỗi gì có thể xảy ra? Header nào giúp cache phân biệt?

**Câu 2.** `Vary: Accept-Language` chứa tên của request header hay chứa danh sách `vi`, `en`?

**Câu 3.** Hai request đều có `GET /lessons/42` nhưng `Accept-Encoding` lần lượt là `gzip` và `identity`. Vì sao cache không được gửi tùy ý cùng byte body cho cả hai?

**Câu 4.** Cache đã lưu JSON với `Vary: Accept`. Một request có `Accept: text/html` tới cùng URI. Cache phải kiểm tra điều gì trước khi dùng lại bản JSON?

**Câu 5.** Server trả `Cache-Control: no-store` và `Vary: Accept`. Cache có được lưu response để tái sử dụng không? Vì sao?

**Câu 6.** `Vary: *` có nghĩa “chấp nhận mọi media type” không? Cache có thể dùng lại response khi so khớp `Vary` đó không?

**Câu 7.** Origin đổi cách chọn ngôn ngữ từ `Accept-Language` sang cookie, nhưng vẫn chỉ trả `Vary: Accept-Language`. Vấn đề gì có thể xảy ra?

**Câu 8.** Khi body JSON và HTML có byte khác nhau, dùng một strong `ETag` giống nhau có phù hợp không? `ETag` khác `Vary` ở điểm nào?

**Câu 9.** Vì sao thêm `Vary: User-Agent` cho một response hoàn toàn không phụ thuộc `User-Agent` có thể làm cache kém hiệu quả?

**Câu 10.** Một lần gọi trả `200` từ origin và lần gọi sau trả `200` từ cache. Cần kiểm tra thêm gì để kết luận cache đang chọn đúng biến thể?

### Gợi ý trả lời

1. Cache có thể phục vụ JSON cho client muốn HTML hoặc ngược lại. `Vary: Accept` giúp phân biệt những request liên quan đến lựa chọn biểu diễn.
2. `Vary` chứa **tên header `Accept-Language`**; giá trị `vi`, `en` thuộc request tương ứng.
3. Gzip và identity có byte body khác nhau; client chỉ nhận identity có thể không giải nén được gzip. `Vary: Accept-Encoding` cho cache biết phải so khớp sở thích/coding.
4. Đọc `Vary` của **response đã lưu** và so sánh `Accept` giữa request tạo response đó với request mới; khác nhau nên không dùng bản JSON này.
5. Không. `no-store` cấm lưu theo chính sách cache; `Vary` chỉ quy định điều kiện khớp khi có response đã lưu.
6. Không. `Vary: *` biểu thị không thể dựa vào danh sách tên header cụ thể để so khớp; response đã lưu luôn không khớp cho yêu cầu dùng lại.
7. Cache có thể trả nhầm bản dịch hoặc nội dung cá nhân hóa vì nó so sánh sai input; cần sửa chính sách cache, có thể dùng URI tường minh và kiểm soát shared cache.
8. Không nên dùng chung strong ETag cho biểu diễn khác byte. `ETag` là validator, `Vary` quyết định request có được dùng lại biểu diễn đã lưu hay không.
9. Request `User-Agent` rất đa dạng, dễ làm cache phân mảnh nhiều biến thể không cần thiết.
10. Kiểm tra status, request header thực tế, `Vary`, freshness/`Cache-Control`, metadata/body và log hoặc tín hiệu cache hit/miss đáng tin cậy.

## Ghi nhớ

- **`Vary` là response header** liệt kê **tên request header** đã ảnh hưởng đến lựa chọn biểu diễn hoặc mô tả điều kiện lựa chọn mà cache cần xét.
- **Khóa sơ cấp** thường xét **method + URI đích**; **`Vary` bổ sung điều kiện so khớp** giữa request gốc của response đã lưu với request hiện tại.
- Server thương lượng theo `Accept`, `Accept-Language`, `Accept-Encoding` thì phải khai báo `Vary` phù hợp để tránh cache trả nhầm định dạng, ngôn ngữ hoặc content coding.
- **`Vary: *` không phải wildcard chấp nhận mọi định dạng**; nó khiến response đã lưu không thể khớp để dùng lại theo quy tắc thông thường.
- **`Vary` không thay `Cache-Control`**: freshness, quyền lưu/dùng lại, dữ liệu riêng tư và xác thực lại bằng `ETag` là các trách nhiệm riêng.
- Với CDN, reverse proxy hoặc cache của trình duyệt, cần kiểm tra **header thực sự được truyền qua từng tầng** và body cuối cùng đến client.

Khi đọc một hành trình HTTP, hãy liên kết **URI/method → request header thương lượng → quyết định chọn biểu diễn → response `Content-*` → `Vary` → cache policy → tái sử dụng hoặc revalidate**. Nhìn đủ các bước giúp bạn giải thích và sửa lỗi cache theo đúng ngữ nghĩa của hệ thống client–server.
