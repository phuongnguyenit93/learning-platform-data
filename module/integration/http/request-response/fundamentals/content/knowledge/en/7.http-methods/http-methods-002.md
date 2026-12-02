# HEAD: lấy thông tin phản hồi tương ứng mà không nhận nội dung phản hồi

**HEAD** là phương thức HTTP yêu cầu server trả về **các thông tin phản hồi tương ứng với một yêu cầu GET**, nhưng **không gửi phần nội dung (response content/body)**. Nếu chỉ cần biết tài nguyên có được phục vụ hay không, loại nội dung, kích thước dự kiến, phiên bản cache hoặc địa chỉ redirect, client có thể dùng HEAD để tránh nhận toàn bộ tệp hoặc tài liệu.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình request-response, URI xác định tài nguyên, method biểu đạt mục đích, request header mô tả điều kiện/khả năng của client, còn status và response header cho biết server đã xử lý yêu cầu ra sao. HEAD thể hiện rõ rằng **kết quả HTTP không chỉ nằm trong body**: client vẫn nhận được status code và metadata dù không tải representation.

Sau bài học, bạn có thể:

- Giải thích chính xác quan hệ giữa **GET** và **HEAD**, nhất là ý nghĩa của `Content-Length` khi không có response body.
- Phân tích các response HEAD gồm status code, `Content-Type`, `ETag`, `Last-Modified`, `Cache-Control`, `Location` và `Vary`.
- Dùng HEAD để kiểm tra metadata, hỗ trợ cache hoặc phát hiện redirect mà không suy diễn sai về sự tồn tại hay khả năng tải tài nguyên.
- Phân biệt HEAD với GET có `Range` và với trường hợp “GET rồi bỏ qua body”.
- Tự thực hành với `curl` và Java `HttpClient`, đồng thời nhận diện lỗi ở tầng HTTP so với lỗi kết nối.

## 1. Ngữ nghĩa cốt lõi: HEAD là GET không nhận response content

Theo HTTP Semantics (RFC 9110), HEAD **giống GET** về mục đích yêu cầu một representation của tài nguyên, **ngoại trừ server không được gửi nội dung trong response**. Server nên gửi cùng các response header mà GET tương ứng sẽ gửi trong cùng điều kiện; tuy nhiên server được phép bỏ qua một số header chỉ xác định được sau khi tạo nội dung.

Ví dụ, với cùng URI `https://static.example.com/downloads/guide.pdf`:

| Đặc điểm | `GET /downloads/guide.pdf` | `HEAD /downloads/guide.pdf` |
|---|---|---|
| Mục đích | Đọc representation của tệp | Đọc thông tin phản hồi tương ứng |
| Status | Có, ví dụ `200 OK` | Có, ví dụ `200 OK` |
| Response headers | Có | Có, thường tương ứng với GET |
| Response body | Thường có nội dung PDF khi `200` | **Không có**, kể cả khi `200` |
| `Content-Type` | Có thể cho biết `application/pdf` | Có thể cho biết `application/pdf` |
| `Content-Length` | Có thể chỉ kích thước nội dung GET | Nếu có, phải phản ánh kích thước nội dung GET tương ứng |
| Thích hợp để | Tải, đọc hoặc xử lý tệp | Kiểm tra metadata trước khi quyết định tải |

**Lưu ý về chữ “tương ứng”:** Khi so sánh HEAD và GET, phải dùng **cùng URI, các request header liên quan và điều kiện tương đương**. Ví dụ, nếu GET nhận bản `gzip` còn HEAD nhận bản không nén do `Accept-Encoding` khác nhau, các giá trị kích thước có thể khác mà không nhất thiết là lỗi. Server cũng có thể thay đổi tài nguyên ở khoảng thời gian giữa hai request.

Sơ đồ minh họa:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEAD /downloads/guide.pdf
    S-->>C: 200 OK + Content-Type + Content-Length + ETag (không có body)
    Note over C: Quyết định có cần tải file không
    C->>S: GET /downloads/guide.pdf
    S-->>C: 200 OK + headers + nội dung PDF
```

HEAD không thay thế GET khi chương trình thực sự cần ảnh, HTML, JSON, PDF hoặc dữ liệu để phân tích. HEAD chỉ cung cấp **thông tin mô tả phản hồi**, không cung cấp nội dung biểu diễn.

## 2. Đọc request và response HEAD ở mức thông điệp

Ví dụ minh họa HTTP/1.1:

```http
HEAD /downloads/guide.pdf HTTP/1.1
Host: static.example.com
Accept: application/pdf

```

Một response hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 12582912
ETag: "guide-v7"
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
Cache-Control: public, max-age=300
Accept-Ranges: bytes

```

Ở ví dụ này:

1. **`HEAD`** là method; `/downloads/guide.pdf` là request target; `Host` xác định host trong HTTP/1.1.
2. **`200 OK`** xác nhận xử lý yêu cầu thành công; client không được suy ra là body PDF sẽ theo sau.
3. **`Content-Type: application/pdf`** cho biết kiểu media của representation tương ứng.
4. **`Content-Length: 12582912`** mô tả kích thước nội dung mà GET tương ứng sẽ gửi nếu header này được cung cấp đúng; đó là 12 MiB, **không phải 12 MiB vừa được truyền trong response HEAD**.
5. **`ETag`** và **`Last-Modified`** giúp nhận diện phiên bản/thời điểm sửa đổi để xác thực cache hoặc hỗ trợ quyết định tải.
6. **`Cache-Control`** xác định chính sách cache; **`Accept-Ranges`** quảng bá đơn vị Range được server hỗ trợ cho các request phù hợp.

Dòng trống sau header là **điểm kết thúc response HEAD**. Trong HTTP/1.1, nếu server gửi `Content-Length: 12582912` ở response HEAD, client vẫn phải biết rằng không có response content theo ngữ nghĩa HEAD, không chờ đọc tiếp 12 MiB. Server phải kết thúc đúng phần header để client nhận diện hết thông điệp.

### Tại sao HEAD vẫn có Content-Length lớn hơn 0?

`Content-Length` không đơn giản là “số byte nằm sau dòng trống trong mọi phản hồi”. Với HEAD, chuẩn cho phép server gửi `Content-Length` **chỉ khi giá trị bằng số octet của nội dung mà một GET tương ứng sẽ gửi**.

So sánh:

```text
GET  /downloads/guide.pdf → 200, Content-Length: 12582912, body: 12582912 byte
HEAD /downloads/guide.pdf → 200, Content-Length: 12582912, body: 0 byte
```

Điều này bình thường. Các tình huống cần cẩn trọng:

- **Không có `Content-Length` không có nghĩa tệp có kích thước 0.** Server được phép bỏ header này, ví dụ với nội dung động mà chưa tạo representation.
- **`Content-Length: 0` không phải điều bắt buộc của HEAD.** Không tự thay bằng 0 chỉ vì HEAD không gửi body.
- **Kích thước có thể phụ thuộc cách biểu diễn.** Nếu GET tương ứng dùng `Content-Encoding: gzip`, độ dài liên quan đến nội dung representation đã mã hóa được gửi chứ không nhất thiết là dung lượng file chưa nén.
- **Giá trị có thể trở nên cũ.** Sau HEAD, representation có thể thay đổi trước khi GET tiếp theo được xử lý; muốn phát hiện thay đổi, cần validator phù hợp.

Các header khác cũng không được bảo đảm xuất hiện trong mọi HEAD. RFC 9110 cho phép server bỏ qua trường mà giá trị chỉ xác định được khi thực sự tạo content, ví dụ một số metadata của nội dung sinh động.

### Cùng ý nghĩa ở HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 không truyền request line như chuỗi `HEAD /... HTTP/1.1`. Chúng mang ý nghĩa method và URI qua pseudo-header, chẳng hạn:

```text
:method = HEAD
:scheme = https
:authority = static.example.com
:path = /downloads/guide.pdf
```

HTTP/2 dùng stream/frame trên kết nối TCP; HTTP/3 dùng QUIC. Phản hồi HEAD vẫn có status và header, **không chứa dữ liệu response content**, bất kể hình thức framing hoặc giao thức truyền tải khác nhau. Việc không có body là **ngữ nghĩa HTTP**, không phải lỗi đọc dữ liệu của client.

## 3. HEAD có an toàn, lũy đẳng và cache được không?

HEAD giống GET ở những thuộc tính quan trọng:

| Thuộc tính | HEAD có thuộc tính này? | Ý nghĩa |
|---|---|---|
| **Safe** | Có | Client chỉ yêu cầu đọc metadata, không yêu cầu server thay đổi trạng thái nghiệp vụ |
| **Idempotent** | Có | Lặp lại cùng HEAD không tích lũy tác động nghiệp vụ do method yêu cầu |
| **Cacheable** | Có, theo điều kiện | Response HEAD có thể dùng cho cơ chế cache, không có nghĩa mọi HEAD luôn được lưu hoặc dùng lại |

Server vẫn có thể ghi log truy cập, cập nhật bộ đếm thống kê hoặc đo hiệu năng. Các tác dụng phụ như vậy không khiến HEAD mất ngữ nghĩa safe, miễn là client **không yêu cầu** hành động đổi trạng thái nghiệp vụ.

Ngược lại, endpoint `HEAD /orders/9/confirm` mà chỉ cần được gọi là xác nhận đơn hàng là thiết kế sai. Các hệ thống kiểm tra link, monitor và trình thu thập metadata có thể chủ động gửi HEAD; thao tác đó không được phát sinh giao dịch.

Idempotent cũng không có nghĩa metadata luôn giống nhau:

```text
09:00 HEAD /prices/today → ETag: "prices-v12"
09:10 HEAD /prices/today → ETag: "prices-v13"
```

Tài nguyên thay đổi do hoạt động khác; HEAD vẫn là thao tác đọc. Khi retry vì lỗi mạng, vẫn cần timeout, giới hạn số lần thử và tôn trọng rate limit, bởi HEAD có thể kích hoạt công việc tốn tài nguyên ở phía server.

### HEAD request có body không?

Tương tự GET, **HTTP không định nghĩa ngữ nghĩa chung cho nội dung trong request HEAD**. Client không nên tạo body cho HEAD trừ khi có thỏa thuận cụ thể với origin server; một số thành phần trung gian có thể từ chối hoặc diễn giải không nhất quán. Trong ứng dụng thông thường, hãy dùng URI/query và request header để đưa tham số cần thiết cho việc đọc metadata.

## 4. HEAD hữu ích trong những tình huống nào?

### 4.1. Kiểm tra metadata trước khi tải

Giả sử ứng dụng cần quyết định có tải tệp dung lượng lớn hay không:

```text
Bước 1: HEAD /downloads/archive.zip
         200 OK
         Content-Length: 734003200
         Content-Type: application/zip
         ETag: "archive-v5"

Bước 2: Ứng dụng xem dung lượng, loại tệp, phiên bản

Bước 3: Nếu cần dữ liệu → GET /downloads/archive.zip
```

Ở bước 1, client không tải 700 MiB nội dung tệp. Tuy nhiên HEAD không tự bảo đảm GET sẽ luôn thành công, hoặc kích thước tiếp theo không đổi; tài nguyên, quyền truy cập hoặc biến thể nội dung có thể thay đổi.

Những metadata có ích khác: `Content-Disposition` gợi ý tên file tải xuống; `Last-Modified` cho biết mốc sửa đổi; `ETag` hỗ trợ phát hiện phiên bản; `Accept-Ranges` gợi ý khả năng tải từng phần. Chúng chỉ có giá trị nếu server thực sự phát ra.

### 4.2. Kiểm tra link/đường dẫn

Một công cụ kiểm tra link có thể gửi HEAD để giảm lượng dữ liệu chuyển tải. Kết quả cần diễn giải thận trọng:

| Kết quả HEAD | Có thể suy ra | Chưa thể kết luận |
|---|---|---|
| `200 OK` | Server chấp nhận HEAD cho URI ở thời điểm này | Nội dung GET sẽ tải được sau đó hoặc body có định dạng mong đợi |
| `301`, `302`, `307`, `308` | Có chuyển hướng | Đích cuối cùng tồn tại và truy cập được |
| `401`, `403` | Có yêu cầu xác thực hoặc bị từ chối | Tài nguyên chắc chắn không tồn tại |
| `404 Not Found` | Server không tìm thấy hoặc không tiết lộ tài nguyên qua yêu cầu này | GET nhất thiết cũng trả 404 nếu server triển khai HEAD chưa đúng |
| `405 Method Not Allowed` | Server không cho dùng HEAD tại đích; thường có `Allow` | URI không tồn tại hoặc GET cũng không được hỗ trợ |
| Lỗi DNS/TLS/timeout | Chưa nhận response HTTP hợp lệ | Đây là một status code HTTP |

Nếu server chỉ hỗ trợ GET hoặc xử lý HEAD sai, công cụ có thể **fallback có kiểm soát sang GET**. Để giảm tải, dùng cơ chế streaming và dừng đọc khi đã thu đủ thông tin. Không mặc định một request GET có `Range` chắc chắn chỉ tải ít byte: server có thể bỏ qua Range và trả toàn bộ.

### 4.3. Theo dõi phiên bản mà không tải lại toàn bộ

Một client đã tải tài liệu có thể dùng HEAD để xem `ETag` hoặc `Last-Modified` có thay đổi không. Nếu validator khác, client cân nhắc GET mới. Nếu giống, chưa chắc mọi điều kiện sử dụng cache đều đã thỏa: phải xét thêm `Cache-Control`, các biến thể theo `Vary`, thông tin xác thực và chính sách cache.

Dùng validator mạnh là tốt khi cần so khớp byte chính xác. `ETag` có thể yếu, dạng `W/"..."`, biểu thị tương đương về ngữ nghĩa chứ không bảo đảm byte hoàn toàn giống; điều này quan trọng với tải từng phần hoặc ghép dữ liệu.

### 4.4. Quan sát redirect, media type và chính sách cache

HEAD cho phép đọc `Location` khi redirect, `Content-Type` khi server công bố loại nội dung và `Cache-Control` trước khi quyết định gửi GET. Tuy nhiên client tự động theo redirect có thể chỉ trả về status cuối cùng; muốn kiểm tra trung gian, cần tắt auto-redirect hoặc dùng công cụ ghi lại chuỗi.

Không xem HEAD như một cơ chế xác minh tuyệt đối: reverse proxy, CDN, quy tắc xác thực hoặc code xử lý từng method có thể tạo kết quả HEAD và GET khác nhau ngoài dự kiến.

## 5. Đọc response header của HEAD

| Header | Ví dụ | Ý nghĩa khi thấy trong HEAD | Lưu ý |
|---|---|---|---|
| `Content-Type` | `application/json` | Loại media của representation tương ứng | Không chứng minh body JSON đã được gửi trong HEAD |
| `Content-Length` | `1048576` | Kích thước nội dung GET tương ứng nếu server cung cấp giá trị này | Có thể vắng mặt; không phải số byte HEAD tải về |
| `Content-Encoding` | `gzip` | Representation được chọn có áp dụng content coding | Kích thước representation có thể khác bản giải nén |
| `Content-Language` | `vi` | Ngôn ngữ của representation | Có thể thay đổi theo `Accept-Language` |
| `ETag` | `"file-v3"` | Validator của representation | Có thể là strong hoặc weak |
| `Last-Modified` | `Wed, 21 Oct 2015 07:28:00 GMT` | Mốc sửa đổi server công bố | Không thay thế hoàn toàn validator mạnh |
| `Cache-Control` | `private, max-age=120` | Quy tắc về lưu và tái sử dụng response | Cần xét status, xác thực và cache tương ứng |
| `Vary` | `Accept-Encoding` | Chỉ ra request header ảnh hưởng đến chọn biểu diễn | Cache phải so khớp biến thể |
| `Location` | `/docs/new` | URI đích khi server trả redirect | Có thể là URI tương đối |
| `Accept-Ranges` | `bytes` | Server quảng bá hỗ trợ Range theo byte | Không làm HEAD nhận body |
| `WWW-Authenticate` | `Bearer ...` | Thông tin thử thách xác thực khi thích hợp, thường `401` | HEAD vẫn phải tuân thủ quyền truy cập |

**Header chỉ có ý nghĩa theo ngữ cảnh.** Chẳng hạn, `Content-Type` nói về kiểu biểu diễn khi GET; `Vary` giải thích cách chọn biến thể, `ETag` thường chỉ một representation đã chọn; `Cache-Control: no-cache` cho phép lưu nhưng yêu cầu xác thực trước khi tái sử dụng, trong khi `no-store` yêu cầu không lưu theo quy tắc cache.

Cần chú ý đến `Authorization`, cookie hoặc các header nhạy cảm. HEAD không gửi response body nhưng **header vẫn có thể tiết lộ thông tin** như kiểu tài liệu, kích thước, thời gian sửa đổi hoặc khả năng truy cập. Vì vậy server phải áp dụng kiểm tra xác thực và phân quyền phù hợp như với GET.

## 6. Content negotiation: “cùng URI” chưa chắc cùng representation

Giả sử một API hỗ trợ cả HTML và JSON tại cùng URI. Client gửi:

```http
HEAD /reports/monthly HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip

```

Server có thể phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding
ETag: "report-json-vi-gzip-v4"

```

GET sau đó với `Accept: text/html` hoặc `Accept-Encoding: identity` có thể nhận representation khác, `ETag` khác và độ dài khác. HEAD không thể tự nói kích thước của *mọi* biểu diễn từ cùng URI.

Khi so sánh HEAD và GET, hãy kiểm tra:

1. **Cùng scheme, host, path và query** của URI.
2. **Cùng các request header quyết định representation**, nhất là `Accept`, `Accept-Language` và `Accept-Encoding`.
3. **Cùng điều kiện xác thực và quyền** để tránh so metadata của tài nguyên công khai với nội dung riêng tư.
4. **Thời điểm kiểm tra** và validator, vì tài nguyên có thể thay đổi theo thời gian.

`Vary` là chỉ dẫn quan trọng để cache không tái sử dụng nhầm metadata/ngôn ngữ/định dạng giữa các client. Không tự thêm mọi header vào `Vary` nếu server không dùng chúng để chọn representation.

## 7. Status code: HEAD có status, dù không có body

Các status của HEAD mang ngữ nghĩa HTTP thông thường; điểm khác là **response của HEAD không chứa content** ở mọi trường hợp.

| Status | Cách đọc khi gửi HEAD | Xử lý thường gặp |
|---|---|---|
| `200 OK` | Server chấp nhận và có thể cung cấp metadata cho đích | Đọc response headers, không tìm body |
| `204 No Content` | Request thành công, response vốn không có content | Đọc header phù hợp |
| `301 Moved Permanently` / `308 Permanent Redirect` | Địa chỉ mới mang tính lâu dài | Xem `Location` |
| `302 Found` / `307 Temporary Redirect` | Chuyển hướng tạm thời | Theo dõi hoặc xử lý redirect |
| `303 See Other` | Được hướng tới URI khác để truy xuất | Xem `Location` và quy tắc redirect client |
| `304 Not Modified` | Điều kiện xác thực cache thành công theo nghĩa representation chưa đổi | Dùng metadata/representation lưu sẵn theo quy tắc cache |
| `400 Bad Request` | Request không hợp lệ | Kiểm tra URI và header |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực | Kiểm tra `WWW-Authenticate` và credentials |
| `403 Forbidden` | Server từ chối truy cập | Kiểm tra phân quyền/chính sách |
| `404 Not Found` | Server không thấy hoặc không công bố tài nguyên tại đích | Kiểm tra URI; so sánh với GET khi nghi server xử lý HEAD sai |
| `405 Method Not Allowed` | Đích không hỗ trợ HEAD | Xem `Allow`, cân nhắc GET fallback |
| `406 Not Acceptable` | Không có representation phù hợp yêu cầu negotiation | Kiểm tra `Accept` và header liên quan |
| `429 Too Many Requests` | Quá giới hạn yêu cầu | Giảm tốc, xử lý `Retry-After` nếu có |
| `500` / `502` / `503` / `504` | Server hoặc gateway gặp lỗi | Xem log, phụ thuộc, retry có giới hạn |

Một status lỗi như `404` hoặc `500` **không cho phép gửi error page trong body của response HEAD**. Server có thể gửi metadata của error representation, nhưng client không được đòi đọc thông điệp lỗi từ body. Đây là khác biệt thực tế khi debug một hệ thống chỉ ghi chi tiết lỗi trong JSON response của GET.

### Redirect của HEAD

Ví dụ:

```http
HEAD /docs/latest HTTP/1.1
Host: example.com

HTTP/1.1 302 Found
Location: /docs/v2

```

Ứng dụng có thể tiếp tục HEAD tới URI mới nếu client hỗ trợ và chính sách redirect cho phép. `307` và `308` yêu cầu giữ nguyên method khi chuyển hướng; `303` cho phép truy xuất tài nguyên ở URI khác bằng GET hoặc HEAD. Cách client tự động xử lý từng loại redirect cần được kiểm tra cụ thể, đặc biệt khi URI đích chuyển sang domain khác hoặc có yêu cầu xác thực.

HEAD không làm việc theo redirect “miễn phí”: vẫn có thêm lượt kết nối/request-response. Tránh vòng lặp chuyển hướng, đặt giới hạn số redirect, kiểm tra credentials và host đích trước khi gửi tiếp.

## 8. HEAD có điều kiện, ETag và mối quan hệ với cache GET

Conditional request có thể áp dụng với HEAD như GET. Ví dụ server đã trả trước `ETag: "guide-v7"`, client gửi:

```http
HEAD /downloads/guide.pdf HTTP/1.1
Host: static.example.com
If-None-Match: "guide-v7"

```

Nếu validator vẫn khớp với representation được chọn, server có thể phản hồi:

```http
HTTP/1.1 304 Not Modified
ETag: "guide-v7"
Cache-Control: public, max-age=300

```

`304` là dấu hiệu dữ liệu đã lưu còn phù hợp khi áp dụng điều kiện; response `304` **không có body** theo chính status code, kể cả với GET. Nếu biểu diễn đã đổi, server thường trả `200` cùng metadata mới; với HEAD response đó vẫn không có body. Tương tự, client có thể dùng `If-Modified-Since` với mốc `Last-Modified`, nhưng `If-None-Match` được ưu tiên khi cả hai có mặt theo quy tắc HTTP.

**HEAD có thể hỗ trợ cập nhật cache lưu response GET.** Chẳng hạn:

```mermaid
sequenceDiagram
    participant C as Cache hoặc Client
    participant S as Origin
    Note over C: Có GET body cũ và ETag "guide-v7"
    C->>S: HEAD /downloads/guide.pdf
    S-->>C: 200 OK + ETag "guide-v7" + metadata (không body)
    Note over C: Kiểm tra validator/metadata và cập nhật GET cache nếu hợp lệ
    Note over C: Nếu khác phiên bản, cần GET để lấy body mới
```

Theo quy tắc cache của RFC 9111, một response HEAD có thể giúp cache làm mới metadata của response GET đã lưu khi các điều kiện khớp; nếu metadata chứng tỏ body cũ không còn đúng, cache không được tùy tiện ghép header mới vào body cũ như thể là cùng một bản biểu diễn. Cơ chế này **khác** với `304`: một HEAD `200` cũng có thể mang thông tin hỗ trợ kiểm tra response GET lưu sẵn.

Không dùng HEAD để vượt qua chính sách bảo mật cache. Ví dụ `private` hạn chế cache dùng chung; `no-store` ngăn lưu theo chính sách; `no-cache` yêu cầu xác thực trước khi tái sử dụng; các response có `Authorization` có quy tắc đặc biệt cho shared cache. Cache key phải xét `Vary` và URI, đồng thời không trộn dữ liệu khác quyền truy cập.

### HEAD có đủ để khẳng định nội dung không thay đổi?

Không trong mọi trường hợp. HEAD cung cấp những validator mà server chọn gửi; một số response không có `ETag` hoặc `Last-Modified`. Đồng thời, việc hai request cho kết quả giống nhau không loại trừ thay đổi xảy ra giữa các request. Khi cần dữ liệu byte chính xác, hãy dùng GET kết hợp kiểm tra validator/điều kiện phù hợp.

## 9. HEAD và Range: phân biệt “không lấy body” với “lấy một phần body”

Hai nhu cầu này rất khác nhau:

- **HEAD:** không lấy content ở bất cứ phần nào, chỉ đọc response status/header.
- **GET có `Range`:** yêu cầu một phần representation, ví dụ các byte đầu của tệp. Response có thể là `206 Partial Content` **với body thật** hoặc `200` nếu server bỏ qua Range.

Ví dụ dùng GET tải 1.024 byte đầu:

```http
GET /downloads/guide.pdf HTTP/1.1
Host: static.example.com
Range: bytes=0-1023

HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/12582912
Content-Length: 1024
Content-Type: application/pdf

...1024 byte nội dung...
```

Theo RFC 9110, **server phải bỏ qua `Range` trong request không phải GET**. Vì vậy `HEAD` kèm `Range: bytes=0-1023` không phải cách chuẩn để lấy `Content-Range` hay kiểm tra đoạn byte. Một response `206` của GET có body không tương đương một response HEAD `200` không body.

Không nhầm `Accept-Ranges: bytes` (thông báo hỗ trợ khoảng byte) với `Range: bytes=...` (request chọn đoạn). Muốn tiếp tục download an toàn qua nhiều lượt GET, hãy dùng validator và `If-Range` khi phù hợp để tránh ghép các phần từ phiên bản khác nhau.

## 10. Thực hành với curl

Các domain `example.com` trong ví dụ là tên minh họa và không được giả định cung cấp những endpoint này.

### Chỉ lấy status và header bằng HEAD

```bash
# -I (hay --head) thật sự dùng phương thức HEAD
curl -I 'https://static.example.com/downloads/guide.pdf'

# Xem trao đổi HTTP chi tiết, đặt timeout
curl -v -I --max-time 10 \
  'https://static.example.com/downloads/guide.pdf'

# Quan sát cả chuỗi redirect
curl -I -L --max-redirs 5 \
  'https://example.com/docs/latest'

# Kiểm tra HEAD có điều kiện theo ETag đã biết
curl -I -H 'If-None-Match: "guide-v7"' \
  'https://static.example.com/downloads/guide.pdf'
```

Chú ý:

- **`curl -I` gửi HEAD**. Trong khi đó **`curl -i` mặc định gửi GET** và hiển thị cả response header lẫn body.
- Không dùng `curl -X HEAD` thay cho `-I` chỉ để xem header; `-X` đổi tên method nhưng không thiết lập đầy đủ cách xử lý “không nhận body” như chế độ HEAD của cURL.
- Trong Windows PowerShell 5.1, nên dùng `curl.exe` để chắc chắn gọi đúng cURL thay vì alias `curl`. Ký tự nối dòng phụ thuộc shell, nên có thể viết từng lệnh trên một dòng.
- `curl -L` tự đi theo redirect; muốn xem từng response trung gian, quan sát verbose output hoặc header được in của mỗi lượt.

### So sánh với GET và Range

```bash
# GET thông thường: trả status, headers và body
curl -i 'https://api.example.com/products/42'

# GET có Range; ghi nội dung nhận được ra part.bin
curl -D - -o part.bin -r 0-1023 \
  'https://static.example.com/downloads/guide.pdf'
```

Khi dùng `-r`, phải kiểm tra status: `206` cho biết server đã áp dụng Range; `200` có thể đồng nghĩa server gửi toàn bộ dữ liệu vào `part.bin`. Không coi file kết quả luôn chỉ có 1.024 byte nếu chưa xác minh status và header.

## 11. Gửi HEAD bằng Java HttpClient

Với Java 11+, `java.net.http.HttpClient` cho phép chọn rõ method HEAD và yêu cầu không có request body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HeadExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://static.example.com/downloads/guide.pdf"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/pdf")
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
                response.headers().firstValue("Content-Type").orElse("(absent)"));
        System.out.println("Content-Length (GET tương ứng): " +
                response.headers().firstValue("Content-Length").orElse("(unknown)"));
        System.out.println("ETag: " +
                response.headers().firstValue("ETag").orElse("(absent)"));
        System.out.println("Location: " +
                response.headers().firstValue("Location").orElse("(none)"));
    }
}
```

Giải thích mã:

1. **`method("HEAD", BodyPublishers.noBody())`** tạo request HEAD không có request body. Java `HttpRequest.Builder` không có phương thức tiện ích `.HEAD()` như `.GET()`.
2. **`BodyHandlers.discarding()`** thể hiện rõ chương trình không cần nhận response body; kết quả được biểu diễn bằng `HttpResponse<Void>`.
3. **`Redirect.NEVER`** giúp quan sát trực tiếp response `3xx` và `Location` thay vì chỉ nhìn kết quả cuối cùng; có thể chọn chính sách khác khi ứng dụng cần tự theo redirect.
4. **`firstValue(...).orElse(...)`** cho phép xử lý khi header vắng mặt, đặc biệt `Content-Length`.

Ví dụ tập trung vào cách gọi, không thể chạy với URI minh họa nếu origin không cung cấp endpoint đó. Khi tích hợp thực tế, phải xử lý `IOException`, `InterruptedException`, timeout, retry và phân quyền. Nếu DNS, kết nối hoặc TLS thất bại trước khi nhận được HTTP response, `send(...)` có thể ném ngoại lệ: **lúc đó không tồn tại status code HTTP** để kiểm tra.

Nếu cần nội dung sau khi xem HEAD, gửi GET riêng và xử lý body theo `Content-Type`; không lấy dữ liệu từ `response.body()` của HEAD. Với tệp lớn, dùng streaming khi GET và giới hạn dung lượng/đường dẫn lưu phù hợp.

## 12. Chẩn đoán khi HEAD trả kết quả bất ngờ

| Hiện tượng | Cách hiểu có thể đúng | Cách xử lý |
|---|---|---|
| `HEAD 200` và `Content-Length: 12582912`, nhưng không có body | Hành vi chuẩn: header mô tả GET tương ứng | Không chờ đọc 12 MiB từ HEAD |
| HEAD không có `Content-Length` | Server không cung cấp kích thước, có thể do nội dung động | Coi kích thước là chưa biết, không mặc định 0 |
| HEAD trả `405` nhưng GET trả `200` | Server không hỗ trợ HEAD ở endpoint đó | Xem `Allow`; dùng GET fallback có giới hạn nếu cần |
| HEAD trả `404` nhưng GET trả `200` | Có thể là lỗi triển khai, routing, proxy hoặc phân quyền khác nhau | So cùng URI/header, kiểm tra origin, proxy và log |
| HEAD thấy `ETag` khác GET | Representation hoặc thời điểm/negotiation khác nhau | Kiểm tra `Vary`, `Accept-Encoding`, quyền và cập nhật phiên bản |
| HEAD gửi `Range` nhưng không nhận `206` | `Range` chỉ được áp dụng cho GET | Gửi GET có Range nếu cần các byte |
| HEAD trả `304` và không có body | Conditional request phù hợp; `304` vốn không có body | Xác thực cache/validator, không parse JSON |
| HEAD trả `302` nhưng ứng dụng chỉ thấy `200` | Client có thể tự theo redirect | Tắt auto-redirect để xem trung gian |
| HEAD phản hồi `401`, GET có thông điệp JSON lỗi | HEAD không gửi content kể cả khi lỗi | Đọc status/header và kiểm tra quyền |
| Không có status, chỉ thấy timeout/TLS error | Chưa nhận được HTTP response | Chẩn đoán DNS, mạng, proxy, TLS và timeout |

Khi debug, kiểm tra theo thứ tự:

1. **URL và method:** Có đúng `HEAD`, scheme, host, path, query không? Có nhầm lệnh `curl -i` với `curl -I` không?
2. **Kết nối:** DNS/TCP/QUIC, proxy và TLS có thành công không? Nếu chưa có response, không tự gán thành `500`.
3. **Status và chuỗi redirect:** Có `3xx`, `Location`, `405` hoặc lỗi phân quyền không? Client có tự theo redirect?
4. **Metadata:** Header có thật sự xuất hiện không? `Content-Length` được hiểu là kích thước GET tương ứng chứ không phải số byte HEAD nhận.
5. **Content negotiation:** `Accept`, `Accept-Language`, `Accept-Encoding`, `Vary` và thông tin xác thực có khớp với GET đem so không?
6. **Cache và phiên bản:** Có `ETag`, `Last-Modified`, `If-None-Match`, `Cache-Control` hoặc dữ liệu lưu cũ không? Cache có đang dùng sai biến thể?
7. **Đường đi qua trung gian:** CDN, reverse proxy, API gateway, middleware có chuyển HEAD đúng cách và giữ nguyên headers cần thiết không?

Trong trình duyệt, JavaScript có thể gặp ràng buộc CORS khi đọc response từ origin khác; việc HEAD không có body không bỏ qua quy tắc CORS. Dữ liệu về nội dung, kích thước hoặc validator vẫn có thể nhạy cảm; server phải kiểm tra quyền trước khi tiết lộ metadata.

## 13. Tình huống tự kiểm tra

**Tình huống 1.** Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Length: 734003200

```

Client vừa gửi HEAD. Có phải đã tải 700 MiB tệp ZIP hay không?

*Trả lời:* Không. `Content-Length`, nếu được cung cấp đúng, là độ dài nội dung GET tương ứng. Response HEAD không có body.

**Tình huống 2.** Một công cụ kiểm tra link nhận `405 Method Not Allowed` từ HEAD. Có nên xóa link vì chắc chắn tài nguyên không tồn tại?

*Trả lời:* Không. `405` nói method không được phép, không chứng minh tài nguyên vắng mặt. Hãy xem `Allow` và cân nhắc GET fallback có kiểm soát.

**Tình huống 3.** Client dùng HEAD với `Accept-Encoding: gzip` và đọc `Content-Length: 10240`, nhưng GET với `Accept-Encoding: identity` nhận 40000 byte. Đây có chắc chắn là server sai chuẩn?

*Trả lời:* Không. Hai request có thể chọn các representation khác nhau về mã hóa. Cần đối chiếu header negotiation và `Vary`, và bảo đảm điều kiện so sánh tương ứng.

**Tình huống 4.** Client gửi `HEAD /movie.mp4` kèm `Range: bytes=0-1023` để tải 1.024 byte đầu nhưng không nhận đoạn dữ liệu. Vì sao?

*Trả lời:* HEAD không nhận response content. `Range` chỉ áp dụng cho GET theo HTTP Semantics; muốn lấy đoạn byte cần gửi GET có Range và kiểm tra `206`.

**Tình huống 5.** Một cache có body GET cũ với `ETag: "v1"`. HEAD mới trả `200` và `ETag: "v2"`. Có thể giữ body v1 rồi chỉ thay header thành v2 không?

*Trả lời:* Không. Metadata mới không còn khớp validator của nội dung cũ. Cache phải tuân theo quy tắc xử lý HEAD và lấy lại representation GET mới khi cần, không ghép sai các phiên bản.

**Tình huống 6.** Server giới hạn quyền đọc hóa đơn bằng GET, nhưng cho mọi người gửi HEAD và thấy `Content-Length`, `ETag` và `Last-Modified`. Đó có phải vì HEAD “an toàn” nên không cần xác thực?

*Trả lời:* Không. Safe nghĩa là client không yêu cầu thay đổi trạng thái nghiệp vụ; nó không miễn trừ xác thực hoặc bảo mật. Metadata cũng có thể nhạy cảm, nên HEAD cần được kiểm soát truy cập tương ứng.

## 14. Ghi nhớ để áp dụng

**HEAD = lấy status và metadata của phản hồi GET tương ứng mà không nhận response content.** HEAD là phương thức safe, idempotent và có thể tham gia vào caching; server nên trả các response header tương ứng với GET nhưng có thể bỏ những trường chỉ xác định được khi tạo nội dung. `Content-Length` có thể lớn hơn 0 dù HEAD không có body, vì nó diễn đạt kích thước nội dung GET tương ứng.

Khi dùng HEAD, hãy kiểm tra đầy đủ URI, biến thể representation, status, header, cache, redirect, quyền truy cập và tình trạng kết nối. HEAD hỗ trợ quyết định **có nên gửi GET tiếp theo**; nếu cần byte dữ liệu hoặc cần xác nhận nội dung thực tế, client vẫn phải dùng GET và xử lý response theo đúng ngữ nghĩa.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics, mục 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2): định nghĩa method HEAD, quan hệ với GET và giới hạn response content.
- [RFC 9110 — mục 8.6 Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6): yêu cầu đối với `Content-Length` trong response HEAD.
- [RFC 9110 — mục 14.2 Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.2): áp dụng `Range` cho GET.
- [RFC 9111 — HTTP Caching, mục 4.3.5 Freshening Responses with HEAD](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.3.5): cách HEAD góp phần xác thực/cập nhật response GET đã lưu.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): biểu diễn thông điệp HTTP trên các phiên bản giao thức.
