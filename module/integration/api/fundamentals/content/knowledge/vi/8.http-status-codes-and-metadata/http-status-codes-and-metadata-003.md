# Mã 304 khi xác thực cache và 206 khi trả một phần nội dung

## 1. Hai mã HTTP cùng thuộc nhóm 2xx–3xx nhưng giải quyết hai nhu cầu khác nhau

Một ứng dụng tích hợp thường phải đọc lại dữ liệu nhiều lần và tải những nội dung lớn qua mạng có thể gián đoạn. Có hai câu hỏi khác nhau:

1. **“Dữ liệu tôi đã lưu còn mới không?”** — Có thể dùng **304 Not Modified** trong một request có điều kiện để xác thực bản biểu diễn đã lưu mà không cần truyền lại body.
2. **“Tôi chỉ cần một đoạn nội dung, có thể tải phần đó không?”** — Có thể dùng **206 Partial Content** cho một yêu cầu lấy *range* của biểu diễn, thường là một khoảng byte.

Ví dụ, client của hệ thống bán hàng đã có bản danh mục sản phẩm 2 MB. Thay vì tải lại mọi lần mở ứng dụng, nó gửi điều kiện kiểm tra phiên bản: nếu chưa đổi, server trả 304. Trái lại, client đang tải tệp báo cáo lớn và đường truyền bị ngắt sau 8 MB; nếu server hỗ trợ byte range, client có thể yêu cầu các byte còn thiếu và nhận 206.

**304 và 206 không phải hai cách gọi cùng một thứ.** Mã 304 nói về **xác thực một biểu diễn đã có**; mã 206 nói về **nội dung được chuyển giao một phần**. Cả hai cần được hiểu cùng request headers, response headers, cache, quyền truy cập và chính sách API.

Bài học thuộc chương **“Mã trạng thái HTTP và metadata của phản hồi”** trong module **INTEGRATION_API_FUNDAMENTALS**, nơi API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Để tích hợp đúng, không thể chỉ đọc status: còn phải phân tích `ETag`, `If-None-Match`, `Range`, `Content-Range`, `Cache-Control`, `Vary`, lỗi và khả năng phục hồi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khi nào server trả 304, vì sao **304 không có response body**, và client lấy dữ liệu từ đâu.
- Phân biệt `ETag`/`If-None-Match` với `Last-Modified`/`If-Modified-Since`.
- Đọc và tạo ví dụ byte range bằng `Range`, `Content-Range`, `Accept-Ranges` và 206.
- Hiểu 200, 206, 304 và 416 trong các luồng cache, tải tệp và tải tiếp.
- Thiết kế client an toàn với thay đổi phiên bản tài nguyên, quyền truy cập và phản hồi không đúng kỳ vọng.
- Đặt các cam kết về cache/range vào tài liệu API và kiểm thử hợp đồng.

## 2. Bản đồ nhanh: 200, 206, 304 và 416

| Status | Thường xuất hiện khi | Có body biểu diễn? | Điều client nên làm |
| --- | --- | --- | --- |
| **200 OK** | GET thành công, server trả toàn bộ biểu diễn đã chọn | Có, đối với GET thông thường | Đọc và lưu/thay thế nội dung theo metadata |
| **206 Partial Content** | GET có `Range` hợp lệ được server đáp ứng toàn bộ hoặc một phần | Có, nhưng chỉ là những khoảng được công bố | Xác minh `Content-Range`, ghép/lưu đúng vị trí |
| **304 Not Modified** | GET/HEAD có điều kiện cho thấy bản biểu diễn đã lưu vẫn phù hợp | **Không** | Dùng bản đã lưu, cập nhật metadata cache |
| **416 Range Not Satisfiable** | Range không thể đáp ứng theo quy tắc xử lý range | Có thể có body lỗi | Xác minh kích thước, phiên bản và yêu cầu lại cho phù hợp |

Những khẳng định quan trọng:

- **206 thuộc nhóm 2xx**, nghĩa là request lấy một phần nội dung đã được thực hiện thành công theo chính sách range.
- **304 thuộc nhóm 3xx**, nhưng **không phải redirect đến một URL mới**. Nó báo rằng biểu diễn đã lưu có thể được tái sử dụng theo ngữ nghĩa xác thực cache.
- **416 thuộc nhóm 4xx**, thường xuất hiện khi client yêu cầu một khoảng nằm ngoài nội dung hiện tại.
- **206 không phải “JSON có ít item hơn”**. Đó là cơ chế *range requests* ở tầng HTTP; phân trang của API là một hợp đồng khác, thường vẫn trả 200.

## 3. Kiến thức nền: representation, validator và cache

### 3.1. Tài nguyên và biểu diễn được chọn

Một URL như `/v1/catalog` nhận diện tài nguyên danh mục. Tài nguyên có thể được biểu diễn bằng JSON, XML hoặc định dạng khác. HTTP gọi nội dung phù hợp với request và metadata liên quan là **selected representation**.

Khi client nhận:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"
Date: Fri, 27 Nov 2026 09:00:00 GMT

{
  "version": 42,
  "products": [
    { "sku": "BOOK-01", "name": "Sổ tay" }
  ]
}
~~~

nó nhận **body** và một số **metadata**. `Cache-Control: public, max-age=60` là chính sách cache minh họa: một cache được phép lưu phù hợp có thể xem response là *fresh* trong khoảng thời gian quy định, xét theo các quy tắc tính tuổi cache của HTTP. `ETag` là validator cho biểu diễn đã chọn.

Sau khi response không còn fresh, client/cache có thể **xác thực lại** thay vì tự động tải toàn bộ body.

### 3.2. Validator dùng để làm gì?

**Validator** giúp bên gọi kiểm tra một representation đã biết còn tương ứng với bản hiện tại hay không.

| Validator | Response header | Request header thường dùng | Cách hiểu |
| --- | --- | --- | --- |
| **Entity tag** | `ETag: "catalog-v42"` | `If-None-Match: "catalog-v42"` | Kiểm tra so khớp entity tag |
| **Thời điểm sửa đổi** | `Last-Modified: Fri, 27 Nov 2026 08:58:00 GMT` | `If-Modified-Since: Fri, 27 Nov 2026 08:58:00 GMT` | Kiểm tra biểu diễn có được sửa đổi sau mốc thời gian không |

`ETag` là một opaque validator: client không nên giả định chuỗi `"catalog-v42"` là phiên bản số có thể cộng/trừ. Server có thể tạo ETag từ hash, version hoặc cơ chế nội bộ; client chỉ cần bảo toàn và dùng đúng theo hợp đồng HTTP.

Entity tag có thể là:

- **Strong ETag** như `"catalog-v42"`: dùng trong so sánh mạnh về tính tương đương biểu diễn.
- **Weak ETag** như `W/"catalog-v42"`: phục vụ xác thực ngữ nghĩa trong những trường hợp cho phép khác biệt nhỏ ở byte-level.

`If-None-Match` khi dùng với GET/HEAD áp dụng **weak comparison** theo HTTP semantics. Ngược lại, `If-Match` cho các điều kiện ghi thường dựa trên **strong comparison**; `If-Range` với entity tag cũng đòi hỏi validator mạnh thích hợp. Không coi strong/weak là hai cách viết tùy ý có thể hoán đổi.

### 3.3. Cache tươi, cache cũ và xác thực lại

~~~text
Client/Cache                        Origin API
     |                                  |
     |--- GET /catalog ---------------->|
     |<-- 200 + body + ETag ------------| lưu biểu diễn
     |                                  |
     |   Trong thời gian còn fresh      |
     |--- đọc bản cache --------------->| (không cần liên hệ origin)
     |                                  |
     |   Khi cần xác thực lại           |
     |--- GET + If-None-Match --------->|
     |<-- 304 + metadata, không body ---| dùng lại body đã lưu
~~~

**Cache có dữ liệu** là điều kiện rất quan trọng của cách dùng 304: nếu client nhận 304 mà **không còn body tương ứng**, nó không thể dùng status 304 như một tài liệu JSON rỗng để hiển thị kết quả. Cần bỏ điều kiện thích hợp và yêu cầu lại biểu diễn đầy đủ, theo chính sách cache.

## 4. Mã 304 Not Modified: không truyền lại body đã có

### 4.1. Luồng ETag và If-None-Match

Bước 1: client lấy dữ liệu, lưu body và ETag:

~~~http
GET /v1/catalog HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"

{
  "version": 42,
  "products": [
    { "sku": "BOOK-01", "name": "Sổ tay" }
  ]
}
~~~

Bước 2: sau khi bản lưu cần xác thực, client hỏi liệu entity tag còn khớp:

~~~http
GET /v1/catalog HTTP/1.1
Accept: application/json
If-None-Match: "catalog-v42"
~~~

Bước 3: nếu điều kiện khớp và yêu cầu không cần body mới, server trả:

~~~http
HTTP/1.1 304 Not Modified
Date: Fri, 27 Nov 2026 09:02:00 GMT
ETag: "catalog-v42"
Cache-Control: public, max-age=60
~~~

**Không có body trong phản hồi 304**. Client dùng bản JSON của response 200 đã lưu và cập nhật metadata cache theo các quy tắc phù hợp. Nếu tài nguyên đã thay đổi, server trả **200 OK với body mới** và validator thích hợp:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-v43"
Cache-Control: public, max-age=60

{
  "version": 43,
  "products": [
    { "sku": "BOOK-01", "name": "Sổ tay" },
    { "sku": "PEN-02", "name": "Bút" }
  ]
}
~~~

Đừng viết client theo kiểu `if (status == 304) JSON.parse(body)`. Response 304 không phải nơi chứa dữ liệu JSON, và parser nên được gọi trên **body đã lưu** hoặc body mới của 200.

### 4.2. Khi nào 304 có thể xảy ra?

304 là phản hồi cho **GET hoặc HEAD có điều kiện**, thường khi `If-None-Match` hoặc `If-Modified-Since` cho thấy biểu diễn hiện hành không cần truyền lại. HTTP không cho phép lấy 304 như một câu trả lời tùy ý cho mọi phương thức.

Ví dụ, với **GET/HEAD** có `If-None-Match` khớp, 304 là kết quả phù hợp. Với **phương thức khác** có `If-None-Match` khớp (chẳng hạn PUT create-only dùng `If-None-Match: *` khi tài nguyên đã tồn tại), điều kiện không đạt thường dẫn đến **412 Precondition Failed**, không phải 304.

Cũng không nên hiểu “Not Modified” là tài nguyên không bao giờ thay đổi. Nó chỉ có nghĩa: **trong ngữ cảnh request và validator đang được đánh giá, không cần truyền biểu diễn mới**.

### 4.3. Xác thực bằng Last-Modified và If-Modified-Since

Khi server cung cấp thời gian sửa đổi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Last-Modified: Fri, 27 Nov 2026 08:58:00 GMT
Cache-Control: public, max-age=60

{ "version": 42 }
~~~

client có thể gửi:

~~~http
GET /v1/catalog HTTP/1.1
If-Modified-Since: Fri, 27 Nov 2026 08:58:00 GMT
~~~

Nếu trạng thái thời gian phù hợp, server có thể trả 304. Nếu không, trả 200 với biểu diễn hiện hành.

Thời gian sửa đổi có **độ phân giải và giới hạn**: nhiều thay đổi nhanh có thể xảy ra trong cùng giây; đồng hồ các thành phần có thể không hoàn hảo. Khi API hỗ trợ ETag thích hợp, ETag thường là lựa chọn đáng tin cậy hơn cho xác thực biểu diễn.

Nếu request có **cả** `If-None-Match` và `If-Modified-Since`, server có hỗ trợ đúng phải đánh giá **`If-None-Match`** và bỏ qua `If-Modified-Since` theo thứ tự ưu tiên trong HTTP semantics. Client không nên tạo logic mâu thuẫn bằng cách tự coi hai điều kiện luôn có trọng số ngang nhau.

### 4.4. Metadata đi kèm 304

304 không có body nhưng vẫn có **response headers quan trọng**. Theo HTTP semantics, server tạo 304 phải gửi các header thích hợp trong nhóm `Cache-Control`, `Content-Location`, `Date`, `ETag`, `Expires`, `Vary` nếu những header đó sẽ được gửi trong response 200 tương ứng. Metadata giúp cache cập nhật bản đã lưu.

| Header | Mục đích |
| --- | --- |
| `ETag` | Validator của representation hiện tại |
| `Cache-Control` | Quy tắc cache/tái sử dụng response |
| `Date` | Thời điểm tạo response, hỗ trợ tính tuổi cache |
| `Expires` | Thời điểm hết freshness khi dùng cơ chế này |
| `Vary` | Chỉ rõ request headers ảnh hưởng lựa chọn representation |
| `Content-Location` | Thông tin về vị trí representation khi có |

**Không gửi representation body với 304.** `Content-Length` trong 304, nếu được gửi, chịu ràng buộc đặc biệt của HTTP về độ dài của nội dung giả định trong response 200 tương ứng; nó **không có nghĩa có một body dài như vậy kèm 304**. Để tránh nhầm lẫn trong ví dụ cơ bản, có thể bỏ `Content-Length` khỏi 304.

### 4.5. `Cache-Control: no-cache` không phải `no-store`

Hai chỉ thị dễ bị hiểu sai:

- **`no-cache`** không có nghĩa cấm lưu. Nó yêu cầu cache **không được dùng bản đã lưu để đáp ứng request tiếp theo nếu chưa xác thực thành công** với origin.
- **`no-store`** yêu cầu cache **không lưu response** theo quy tắc của chỉ thị. Một client không có body được phép lưu sẽ không có lợi ích thông thường của luồng nhận 304 rồi lấy body trong cache.

Với dữ liệu cá nhân, cần xem `private`, `no-store` và chính sách xác thực phù hợp. `public` trong ví dụ catalog chỉ hợp lý nếu dữ liệu thực sự có thể chia sẻ và cache công khai.

## 5. Mã 206 Partial Content: server trả đúng đoạn được yêu cầu

**206 Partial Content** xuất hiện khi server thực hiện thành công một **range request** của GET. Ví dụ một tệp dài 26 byte, nội dung ASCII là:

~~~text
ABCDEFGHIJKLMNOPQRSTUVWXYZ
~~~

Client muốn byte từ vị trí 10 đến vị trí 19 (đếm từ 0) thay vì tải cả 26 byte:

~~~http
GET /v1/files/file-01/content HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Range: bytes=10-19
Accept-Encoding: identity
~~~

Nếu server hỗ trợ byte range và điều kiện phù hợp, phản hồi:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Content-Range: bytes 10-19/26
Content-Length: 10
Accept-Ranges: bytes
ETag: "file-01-v7"

KLMNOPQRST
~~~

Giải nghĩa:

- `Range: bytes=10-19` yêu cầu **từ byte 10 tới byte 19, tính cả hai đầu**.
- `Content-Range: bytes 10-19/26` thông báo khoảng thực tế của representation: bắt đầu 10, kết thúc 19, tổng độ dài 26 byte.
- `Content-Length: 10` là số byte của **body đang gửi trong response này**, không phải tổng kích thước tệp.
- Body `KLMNOPQRST` đúng 10 ký tự ASCII, tương ứng 10 byte.
- `Accept-Ranges: bytes` công bố server có thể hỗ trợ đơn vị range `bytes`; header này không bắt buộc phải có ở mọi response hỗ trợ range.
- `ETag` giúp nhận diện phiên bản representation; quan trọng khi tải nhiều đoạn để ghép lại.

**206 không có nghĩa server chỉ trả “một số field” trong JSON.** HTTP byte range là các vị trí byte của representation, không biết gì về cấu trúc câu lệnh SQL, các trường JSON hay nghiệp vụ đơn hàng.

### 5.1. Cú pháp Range thường gặp

Với representation dài 26 byte:

| Request header | Ý nghĩa | Phần được yêu cầu |
| --- | --- | --- |
| `Range: bytes=0-9` | 10 byte đầu tiên | `ABCDEFGHIJ` |
| `Range: bytes=10-19` | Byte 10 tới 19 | `KLMNOPQRST` |
| `Range: bytes=20-` | Từ byte 20 tới hết | `UVWXYZ` |
| `Range: bytes=-5` | 5 byte cuối | `VWXYZ` |
| `Range: bytes=0-3,10-13` | Hai khoảng riêng | `ABCD` và `KLMN` |

Đây là cú pháp **byte ranges** của HTTP. `bytes=0-9` có 10 byte vì điểm kết thúc **được tính vào khoảng**. Với request `bytes=-5`, dấu trừ biểu thị **suffix range**, không phải vị trí âm trong tệp.

### 5.2. Một request Range không bảo đảm luôn nhận 206

Server có thể **bỏ qua Range** và trả **200 OK với toàn bộ representation**, chẳng hạn khi không hỗ trợ range hoặc quyết định không thực hiện yêu cầu range. Vì vậy client không được gửi `Range` rồi mặc định mọi response body là một đoạn cần nối thêm.

Các lựa chọn cần phân biệt:

~~~text
GET không Range                    -> thường 200 + toàn bộ body
GET Range hợp lệ được thực hiện    -> 206 + Content-Range + body phần
GET Range bị bỏ qua               -> 200 + toàn bộ body
GET Range không thể đáp ứng       -> có thể 416 theo HTTP semantics
GET có điều kiện cache trùng      -> có thể 304 trước khi xét Range
~~~

Trong thiết kế client, status **quyết định cách ghi dữ liệu**. Nối body của 200 vào đoạn đã lưu có thể tạo tệp bị trùng nội dung. Chỉ nối hoặc ghi vào vị trí được xác minh khi nhận 206 hợp lệ.

### 5.3. Accept-Ranges là tín hiệu khả năng, không phải bắt buộc

Response toàn bộ tệp có thể kèm:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 26
Accept-Ranges: bytes
ETag: "file-01-v7"

ABCDEFGHIJKLMNOPQRSTUVWXYZ
~~~

`Accept-Ranges: bytes` cho biết server hỗ trợ byte range cho tài nguyên. `Accept-Ranges: none` có thể thể hiện server không hỗ trợ range; server **không cần gửi `Accept-Ranges`** mới có thể xử lý `Range`. Client vẫn phải kiểm tra **kết quả thực tế** của request.

## 6. Content-Range: đọc đúng đoạn và kích thước

Cấu trúc thông dụng:

~~~text
Content-Range: bytes <first>-<last>/<complete-length>
~~~

Với `Content-Range: bytes 1000-1999/5000`:

- Đoạn body đại diện cho byte từ **1000 đến 1999**, tức **1000 byte**.
- Representation đầy đủ dài **5000 byte**.
- Nếu mọi đoạn khác được ghép **đúng phiên bản** và **đúng vị trí**, client có thể tái tạo representation đầy đủ.
- `Content-Length` (nếu có) mô tả **độ dài body truyền của response**, còn `complete-length` mô tả chiều dài representation đầy đủ.

### 6.1. 416 Range Not Satisfiable

Nếu tệp chỉ có 26 byte mà client yêu cầu bắt đầu ở byte 100, không có byte nào để gửi:

~~~http
GET /v1/files/file-01/content HTTP/1.1
Range: bytes=100-
~~~

Một phản hồi phù hợp là:

~~~http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */26
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/range-not-satisfiable",
  "title": "Requested range not satisfiable",
  "status": 416,
  "detail": "Khoảng byte yêu cầu không nằm trong representation hiện tại."
}
~~~

`Content-Range: bytes */26` thông báo **độ dài hiện tại** là 26, không phải một đoạn `start-end` được truyền. 416 có thể xảy ra khi client lưu nhầm offset, nội dung đã thay đổi hoặc yêu cầu không thể được đáp ứng. Client nên xác minh metadata và trạng thái tệp, không lặp vô hạn chính `Range` sai.

Lưu ý rằng response 416 có thể chứa body mô tả lỗi hoặc không; client không nên bắt buộc mọi server trả cùng cấu trúc JSON lỗi.

### 6.2. Nhiều range và multipart/byteranges

HTTP cho phép một request yêu cầu nhiều khoảng:

~~~http
GET /v1/files/file-01/content HTTP/1.1
Range: bytes=0-3,10-13
~~~

Server có thể trả **206 với body dạng multipart/byteranges**:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RANGE_DEMO

--RANGE_DEMO
Content-Type: text/plain
Content-Range: bytes 0-3/26

ABCD
--RANGE_DEMO
Content-Type: text/plain
Content-Range: bytes 10-13/26

KLMN
--RANGE_DEMO--
~~~

Mỗi phần có `Content-Range` riêng và cần được xử lý theo quy tắc multipart. Ví dụ chỉ minh họa cấu trúc dễ đọc; trên đường truyền thật, dấu phân cách và các phần dùng định dạng dòng phù hợp MIME/HTTP.

Server **không buộc phải trả mỗi khoảng đúng như client liệt kê**. Nó có thể gộp khoảng, từ chối yêu cầu nhiều range bất hợp lý hoặc chọn trả full 200 khi thích hợp. Client tải tệp đơn giản thường chỉ cần **một khoảng mỗi lần**, giúp giảm độ phức tạp của xử lý multipart.

## 7. 206 và tải tiếp: If-Range ngăn ghép hai phiên bản khác nhau

Đây là tình huống có rủi ro lớn. Giả sử client tải được 10 byte đầu `ABCDEFGHIJ` từ representation có ETag `"file-01-v7"`. Trong lúc ngắt kết nối, server thay nội dung tệp sang phiên bản khác. Nếu client tiếp tục lấy từ byte 10 của **phiên bản mới** rồi nối vào 10 byte cũ, tệp có thể bị hỏng mà khó phát hiện.

HTTP cung cấp **`If-Range`** để nói: “Chỉ trả range nếu representation còn khớp validator tôi có; nếu không, trả toàn bộ representation”.

~~~http
GET /v1/files/file-01/content HTTP/1.1
Range: bytes=10-
If-Range: "file-01-v7"
Accept-Encoding: identity
~~~

**Khi validator khớp và range được hỗ trợ:**

~~~http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Content-Range: bytes 10-25/26
Content-Length: 16
ETag: "file-01-v7"

KLMNOPQRSTUVWXYZ
~~~

Client nối hoặc ghi đoạn 16 byte vào sau 10 byte đầu của **đúng phiên bản**; tệp hoàn chỉnh là `ABCDEFGHIJKLMNOPQRSTUVWXYZ`.

**Khi validator không khớp:** server bỏ qua `Range` và trả **200 OK với representation đầy đủ hiện tại**, thay vì trả đoạn thuộc phiên bản mới để client ghép nhầm.

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
ETag: "file-01-v8"
Content-Length: 26

ABCDEFGHIJKLMNOPQRSTUVWXYZ
~~~

Body minh họa ở 200 có cùng chữ để đơn giản, nhưng ETag đã đổi; trong thực tế nội dung mới có thể khác. **Client phải thay bản cũ bằng body đầy đủ**, không nối vào dữ liệu còn dang dở.

### 7.1. Vì sao cần strong ETag cho If-Range?

`If-Range` có thể dùng entity tag hoặc HTTP-date theo các điều kiện của HTTP semantics. Khi dùng entity tag, client **không được gửi weak entity tag** như `W/"file-01-v7"` trong `If-Range`, vì việc ghép byte đòi hỏi kiểm tra chính xác biểu diễn. Nên dùng strong ETag do server cung cấp; chỉ dùng HTTP-date khi đó là validator phù hợp theo quy tắc HTTP.

So sánh:

| Header | Mục đích | Hành vi khi không khớp |
| --- | --- | --- |
| `If-None-Match` trên GET | “Tôi có representation này; nếu còn trùng thì không cần body” | Thường trả 200 với body mới |
| `If-Match` trên thao tác ghi | “Chỉ ghi nếu phiên bản tôi biết còn đúng” | Thường trả 412 |
| `If-Range` cùng `Range` | “Chỉ lấy đoạn nếu nội dung chưa đổi; nếu đổi, lấy toàn bộ” | Thường trả 200 với toàn bộ nội dung |

Không thể thay `If-Range` bằng `If-None-Match` rồi kỳ vọng tải tiếp giống hệt. Chúng giải quyết **những điều kiện khác nhau**.

### 7.2. Thuật toán client tải tiếp an toàn

Một luồng khái niệm:

~~~text
1. Tải lần đầu:
   - Nhận 200 và lưu từng byte thành công.
   - Lưu URI, độ dài đã nhận, strong ETag nếu có.

2. Khi bị ngắt:
   - Nếu có strong ETag phù hợp, gửi Range: bytes=<offset>-
     cùng If-Range: "<etag>".
   - Nếu không có validator đáng tin, cân nhắc tải lại toàn bộ
     thay vì ghép mù hai phiên bản.

3. Nhận response:
   - 206: xác minh Content-Range bắt đầu đúng offset và
          tổng chiều dài/validator phù hợp trước khi ghép.
   - 200: bỏ đoạn tạm hoặc khởi tạo lại tệp; ghi body đầy đủ.
   - 416: kiểm tra offset/kích thước và trạng thái phiên bản.
   - 401/403: giải quyết quyền; không coi đây là dữ liệu tệp.
   - 429/503: theo chính sách retry/backoff, có giới hạn.

4. Sau khi hoàn tất:
   - Xác nhận tổng số byte và kiểm tra checksum/digest nếu
     hợp đồng có cung cấp cơ chế kiểm tra toàn vẹn.
~~~

Client không nên chỉ kiểm tra `Content-Length` rồi tin dữ liệu đúng vị trí. Với 206, **`Content-Range` là metadata thiết yếu** để diễn giải đoạn nhận được.

## 8. 304 và 206 khi cùng có điều kiện trong một request

HTTP có quy tắc thứ tự xử lý **conditional requests** và **range requests**. Về ý tưởng: server đánh giá các điều kiện áp dụng cho request trước; chỉ xét Range khi các điều kiện cho phép tiếp tục xử lý như GET bình thường.

Ví dụ:

~~~http
GET /v1/files/file-01/content HTTP/1.1
If-None-Match: "file-01-v7"
Range: bytes=10-19
~~~

Nếu `If-None-Match` khớp biểu diễn hiện tại và điều kiện GET dẫn tới **304**, server không thực hiện gửi khoảng byte 206 chỉ vì client cũng đính kèm `Range`. Client phải dùng body đã lưu tương ứng, không tìm `Content-Range` trong 304.

Nếu tài nguyên đã thay đổi nên `If-None-Match` không khớp, request có thể tiếp tục được xử lý; lúc đó `Range` có thể được xét, tùy server. Nhưng nếu client định **tải tiếp theo phiên bản cũ**, đây thường **không phải cách an toàn nhất**, vì có nguy cơ lấy một đoạn của biểu diễn mới. Hợp đồng tải tiếp nên dùng `If-Range` với validator mạnh khi có thể.

### 8.1. Lược đồ quyết định ở client

~~~mermaid
flowchart TD
    A["GET request"] --> B{"Có cache validator?"}
    B -->|"Có, cần xác thực"| C["If-None-Match hoặc If-Modified-Since"]
    C --> D{"Response?"}
    D -->|"304"| E["Dùng body cache đã lưu, cập nhật metadata"]
    D -->|"200"| F["Lưu body và validator mới"]
    B -->|"Không, cần byte range"| G["Range; If-Range nếu tải tiếp"]
    G --> H{"Response?"}
    H -->|"206"| I["Kiểm Content-Range, ghép đúng byte"]
    H -->|"200"| J["Dùng toàn bộ body, không nối"]
    H -->|"416"| K["Đọc lại kích thước/phiên bản"]
~~~

Sơ đồ nhấn mạnh hai mục đích khác nhau: **xác thực bản cache** hoặc **lấy một phần representation**. Trong hệ thống thực tế, request có thể có nhiều điều kiện; cần tuân thủ chính xác HTTP semantics và thư viện HTTP mà client đang sử dụng.

## 9. Metadata phải được hiểu đúng với biểu diễn và content coding

Một số metadata liên quan trực tiếp:

| Header | Dùng với | Ý nghĩa cần hiểu |
| --- | --- | --- |
| `ETag` | 200, 206, 304 khi thích hợp | Validator cho selected representation |
| `Last-Modified` | 200; điều kiện dùng để xác thực | Mốc sửa đổi được server công bố |
| `Cache-Control` | 200/304 và response có thể cache | Quy tắc lưu và tái sử dụng |
| `Vary` | Response có nhiều biến thể | Những request headers ảnh hưởng việc chọn representation |
| `Range` | Request GET | Đơn vị và khoảng dữ liệu client yêu cầu |
| `Content-Range` | Thường 206 hoặc 416 thích hợp | Vị trí đoạn/tổng độ dài hoặc kích thước hiện hành |
| `Accept-Ranges` | Response | Tín hiệu server hỗ trợ đơn vị range |
| `Content-Length` | Response khi phù hợp | Độ dài nội dung được truyền, không đồng nghĩa độ dài toàn resource |
| `Content-Encoding` | Response | Content coding của representation |
| `Content-Type` | Response có body | Media type của nội dung |

### 9.1. Vary: cache phải chọn đúng biến thể

Nếu API trả nội dung khác nhau theo `Accept-Language`, `Accept-Encoding` hoặc những request headers khác có ảnh hưởng representation, response có thể dùng `Vary` để cache không ghép nhầm các biến thể.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Vary: Accept-Encoding
ETag: "file-plain-v7"
~~~

Một cache phải xét `Vary` theo quy tắc của HTTP, không tự ý dùng cùng bản lưu cho request chọn biểu diễn khác. Với dữ liệu theo người dùng hoặc tenant, còn phải áp dụng chính sách `Cache-Control` và phân quyền; `Vary` không phải phép thay thế cho chính sách bảo mật.

### 9.2. Range và nén: byte thuộc representation nào?

Một lỗi triển khai thường gặp là lấy offset theo **tệp gốc không nén**, nhưng server lại trả biểu diễn có `Content-Encoding: gzip`. Trong HTTP, **byte ranges áp dụng cho các byte của selected representation**, bao gồm content coding áp dụng, không tự động là các byte của tài liệu gốc sau giải nén.

Vì vậy:

- Nếu client tính offset trên nội dung không nén, cần có **hợp đồng và cách chọn biểu diễn phù hợp**, ví dụ yêu cầu `Accept-Encoding: identity` và kiểm tra response thực tế.
- Server và client phải thống nhất cách diễn giải `ETag` đối với từng biểu diễn.
- Không ghép byte của representation được nén theo cách khác với các byte đã tải từ representation không nén.
- CDN/proxy có thể chuyển đổi hoặc chọn content coding; hãy kiểm tra `Content-Encoding`, `Vary`, validator và `Content-Range`, thay vì mặc định tất cả byte offset giống nhau.

`Accept-Encoding: identity` là một yêu cầu lựa chọn biểu diễn, **không bảo đảm vô điều kiện** server sẽ trả kiểu không nén mà client muốn. Client phải xác minh response thật.

## 10. Cache và 206: có thể lưu một phần nhưng không được giả là toàn bộ

Một cache có thể lưu partial responses theo các quy tắc HTTP thích hợp. Nhưng **body của 206 không phải biểu diễn đầy đủ**, và client không được coi nó là 200 chỉ vì có thể parse một số byte.

Khi lưu nhiều đoạn để ghép:

1. Kiểm tra **cùng target URI, selected representation và phiên bản phù hợp**.
2. Dùng validator mạnh hoặc cơ chế kiểm tra tương đương được thiết kế đúng.
3. Xác minh **range không thiếu, không chồng sai và nằm đúng offset**.
4. Chỉ coi bộ dữ liệu hoàn chỉnh khi đã nhận đủ các byte và kiểm tra toàn vẹn phù hợp.
5. Không dùng nội dung từ cache của tenant khác, token khác hoặc biến thể khác theo `Vary` nếu không được phép.

Trong HTTP cache, quy tắc kết hợp các incomplete/partial responses bị ràng buộc bởi validator và điều kiện lưu trữ; một thư viện HTTP/cache đúng chuẩn nên xử lý những chi tiết này. Client ứng dụng chỉ nên tự ghép byte khi thực sự cần và đã hiểu toàn bộ điều kiện.

## 11. Chọn 304, 206 hay phân trang API cho tình huống nào?

| Bài toán | Giải pháp thường phù hợp | Vì sao |
| --- | --- | --- |
| Danh mục sản phẩm ít đổi, nhiều lượt đọc | 200 lần đầu + ETag, sau đó 304 khi xác thực | Tránh truyền lại body giống nhau |
| Hồ sơ cá nhân chỉ được cache phía người dùng | Cache private có kiểm soát hoặc không lưu, tùy yêu cầu bảo mật | Bảo vệ dữ liệu nhạy cảm |
| Tải tệp PDF 300 MB bị ngắt | Range + 206 + If-Range | Có thể tiếp tục từ đoạn đã nhận nếu tệp chưa đổi |
| Phát nội dung media dạng byte | Range/206 nếu server và client hỗ trợ | Lấy đoạn phục vụ seek hoặc streaming |
| Lấy 20 đơn tiếp theo trong danh sách | Pagination bằng cursor/page theo hợp đồng | Đang chọn **phần tử nghiệp vụ**, không phải khoảng byte |
| Cần chỉ lấy vài field của JSON | Query/filter/field selection nếu API hỗ trợ | Byte range không biết ranh giới field JSON |
| Chặn ghi đè cập nhật bằng phiên bản cũ | `If-Match` + 412 khi không khớp | Đây là điều kiện ghi, không phải 304 |
| Kiểm tra tệp khách hàng đã tải còn đúng | ETag/Last-Modified, checksum/digest nếu cần | Xác thực dữ liệu và toàn vẹn, không chỉ status |

### 11.1. Vì sao 206 không thay thế phân trang JSON?

Giả sử API trả danh sách 10.000 đơn hàng theo JSON. Tách `Range: bytes=0-999` có thể trả **1000 byte đầu của chuỗi JSON**, thường kết thúc giữa một object hoặc chuỗi và **không tạo thành JSON hợp lệ**. Client không thể xem đó là “trang 1 có 20 đơn”.

Phân trang cần quy tắc riêng: `limit`, `cursor`, thứ tự ổn định, bộ lọc, quyền và cách tránh bỏ sót khi dữ liệu thay đổi. Mã phản hồi thông thường của các trang JSON vẫn là 200. Một số API có quy ước range theo đơn vị tùy biến, nhưng đó là hợp đồng riêng và không được tự suy ra từ `bytes`.

### 11.2. Khi nào không nên tối ưu bằng 304 hoặc 206?

- Biểu diễn rất nhỏ và thay đổi quá thường xuyên khiến kiểm tra điều kiện không có lợi ích đáng kể.
- Dữ liệu nhạy cảm yêu cầu không lưu trữ, khiến luồng cache thông thường không phù hợp.
- Backend không hỗ trợ truy cập ngẫu nhiên có hiệu quả hoặc phải giải nén/tính toán toàn bộ trước khi trả range.
- Các byte thay đổi thường xuyên và không có validator đủ đáng tin để ghép nhiều lần tải.
- Chi phí quản lý nhiều đoạn, kiểm chứng và xử lý sai lệch lớn hơn lợi ích tiết kiệm băng thông.

**Một status code không tự tạo hiệu năng tốt**; lợi ích chỉ có khi hợp đồng, dữ liệu và triển khai phù hợp.

## 12. An toàn thông tin, độ tin cậy và giới hạn vận hành

### 12.1. Bảo mật với nội dung riêng tư

Một URL tệp tải xuống có thể chỉ dành cho một tenant. Dù trả 206, server vẫn phải kiểm tra **authentication và authorization** như khi trả 200. Phải bảo đảm:

- Không trả đoạn dữ liệu nhạy cảm cho người không có quyền.
- Không dùng cache chia sẻ chứa nội dung cá nhân khi chính sách cấm.
- ETag, `Last-Modified` và metadata không tiết lộ nội dung hoặc lịch sử không được phép.
- Một thay đổi quyền không bị bỏ qua chỉ vì client có bản cache cũ hoặc dùng request điều kiện.
- URL chứa mã truy cập tạm thời không bị ghi log hoặc chia sẻ ngoài ý muốn.

### 12.2. Ngăn lạm dụng Range

Client có thể gửi nhiều đoạn rất nhỏ, nhiều khoảng trùng hoặc range rất lớn gây CPU/memory/network overhead. Server nên cân nhắc:

- Giới hạn số range trong một request hoặc từ chối/gộp trường hợp bất hợp lý.
- Giới hạn kích thước/độ dài request và thời gian xử lý.
- Rate limit theo client/tenant khi cần.
- Theo dõi lỗi 416, tần suất 206 và các mẫu truy cập không bình thường.
- Không để multipart/byteranges gây khuếch đại bộ nhớ hoặc tiêu thụ quá nhiều tài nguyên.

### 12.3. Retry và tải tiếp

Sau timeout, client không thể kết luận server không gửi byte nào hoặc tệp không thay đổi. Cần lưu **số byte thực sự đã ghi thành công**, validator và cách kiểm chứng phiên bản; không chỉ lưu offset dự kiến gửi.

Khi nhận 429 hoặc 503, nên tuân theo chính sách retry được công bố, có giới hạn thời gian, exponential backoff và jitter. Những status này **không có body dữ liệu tệp**, nên không được append vào tệp đang tải.

### 12.4. Observability và khả năng tương thích

Metrics hữu ích có thể gồm tỷ lệ cache hit, tỷ lệ xác thực 304, băng thông tiết kiệm, số lượng 206/416, lỗi validator và lần resume thành công. `requestId` hoặc trace context giúp điều tra lỗi giữa client, CDN, gateway và origin.

Khi thay đổi API từ **không hỗ trợ Range** sang hỗ trợ Range, hoặc khi đổi thuật toán ETag, nội dung nén, cache policy hay quyền truy cập, cần kiểm tra client đang lưu bản cũ, xử lý 200/206/304 và ghép file. Đây là một phần của **hợp đồng tương thích và vận hành**, không chỉ là tối ưu nội bộ.

## 13. Tình huống xuyên suốt: đồng bộ danh mục và tải báo cáo

Giả sử hệ thống A gọi API của hệ thống B theo hai mục đích: lấy danh mục hàng hóa nhiều lần trong ngày và tải tệp báo cáo cuối ngày.

### 13.1. Đồng bộ danh mục bằng 304

**Hợp đồng đề xuất:**

- `GET /v1/catalog` trả JSON và `ETag`.
- Response có `Cache-Control` phù hợp; có `Vary` nếu biểu diễn thay đổi theo request header.
- Khi client có body cache và validator, dùng `If-None-Match` để xác thực.
- **304**: dùng body cũ, cập nhật metadata.
- **200**: thay bằng body mới và ETag mới.
- **401/403**: giải quyết xác thực và quyền, không dùng 304 thay thế kiểm tra quyền.

~~~text
GET /catalog
    |
    +-- 200 + ETag "catalog-v42" -> lưu body
    |
GET /catalog + If-None-Match "catalog-v42"
    |
    +-- 304 -> dùng lại body v42
    |
    +-- 200 + ETag "catalog-v43" -> thay body bằng v43
~~~

### 13.2. Tải báo cáo bị gián đoạn bằng 206

**Hợp đồng đề xuất:**

- `GET /v1/reports/report-2026-11/content` trả tệp nhị phân, strong ETag và có thể hỗ trợ byte range.
- Client tải thành công 8.000.000 byte rồi mất mạng.
- Client gửi `Range: bytes=8000000-` và `If-Range` với ETag của lần tải trước.
- **206**: xác minh `Content-Range` bắt đầu ở 8.000.000 và validator còn phù hợp rồi ghi tiếp.
- **200**: server trả full body (ví dụ tệp đã đổi), client thay tệp tạm và tải lại từ đầu.
- **416**: kiểm tra offset, độ dài hiện hành và tính nhất quán dữ liệu.
- **401/403/429/503**: xử lý theo chính sách xác thực hoặc phục hồi, không nối response lỗi vào tệp.

~~~http
GET /v1/reports/report-2026-11/content HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=8000000-
If-Range: "report-2026-11-v5"
Accept-Encoding: identity
~~~

**Điều chưa thể tự suy ra:** liệu hệ thống B có hỗ trợ Range không, ETag có mạnh không, tệp được lưu bao lâu, có đổi trong khi tải không, và quyền truy cập tệp có thay đổi theo phiên người dùng hay tenant. Các điều đó phải được xác nhận trước khi cam kết cơ chế resume.

### 13.3. Tiêu chí nghiệm thu tích hợp

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| GET danh mục lần đầu | 200, body hợp lệ, validator/cache metadata đúng hợp đồng |
| GET kèm `If-None-Match` khớp | 304, **không có body**, metadata đúng |
| GET kèm validator cũ | 200, body mới và validator mới |
| GET có `Range: bytes=10-19` | 206 với `Content-Range` và 10 byte tương ứng, nếu hỗ trợ |
| Request Range được bỏ qua | 200 toàn bộ; client không append |
| Range vượt quá độ dài | 416 và metadata kích thước phù hợp khi hỗ trợ |
| `If-Range` khớp | 206 với đoạn thuộc cùng representation |
| `If-Range` không khớp | 200 với representation đầy đủ |
| Request `If-None-Match` khớp kèm Range | 304 theo xử lý điều kiện, không trả body partial |
| Tệp có content coding khác hoặc quyền thay đổi | Không ghép sai byte, không rò rỉ dữ liệu |
| Mất kết nối giữa chừng | Resume đúng đoạn hoặc tải lại an toàn, kiểm tra tính toàn vẹn |

Đây là tình huống minh họa. Những số liệu, ETag, URI và chính sách chỉ có hiệu lực khi được hai bên tích hợp chấp thuận.

## 14. Những lỗi thiết kế và ngộ nhận thường gặp

| Ngộ nhận/lỗi | Vì sao sai | Hướng xử lý |
| --- | --- | --- |
| “304 là thành công với JSON rỗng.” | 304 không có body và phụ thuộc bản biểu diễn đã lưu | Dùng cache body, cập nhật metadata |
| “304 là redirect.” | Nó không cung cấp URL đích mới để điều hướng | Hiểu đây là cache validation |
| “Có `If-None-Match` thì chắc chắn nhận 304.” | Server có thể trả 200 khi validator không khớp hoặc điều kiện không phù hợp | Xử lý cả 200 lẫn 304 |
| “`no-cache` cấm lưu cache.” | Chỉ thị yêu cầu xác thực trước khi tái sử dụng | Phân biệt `no-cache` và `no-store` |
| “ETag là số version có thể tính toán.” | ETag là opaque validator | Giữ nguyên giá trị để so sánh |
| “`Content-Length` của 206 là kích thước toàn bộ tệp.” | Nó mô tả body response partial | Dùng `Content-Range` để biết tổng |
| “Range đếm byte từ 1.” | Byte range bắt đầu từ 0 | `bytes=0-9` là 10 byte |
| “Gửi Range lúc nào cũng nhận 206.” | Server có thể bỏ qua và trả full 200 | Kiểm tra status trước khi append |
| “206 là phân trang danh sách JSON.” | Byte range không theo ranh giới object nghiệp vụ | Dùng cursor/page/filter |
| “Tải tiếp không cần kiểm tra tệp có đổi.” | Có thể ghép hai phiên bản khác nhau | Dùng strong ETag và `If-Range` |
| “Weak ETag dùng được trong If-Range.” | Không đáp ứng yêu cầu so khớp mạnh để ghép byte | Dùng validator mạnh phù hợp |
| “304 và 206 có thể xử lý bằng chung một nhánh body.” | 304 không có body; 206 có body một phần | Phân nhánh rõ theo status |
| “Range qua CDN luôn là byte của file gốc.” | Content coding và representation được chọn có thể khác | Kiểm tra `Content-Encoding`, `Vary`, validator |
| “Cache và range không liên quan bảo mật.” | Có rủi ro lộ nội dung qua cache hoặc đoạn dữ liệu | Kiểm tra quyền và policy ở mọi lần đọc |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Client đã lưu response 200 của `GET /catalog` với ETag `"cat-v1"`. Lần sau client gửi `If-None-Match: "cat-v1"` và server trả 304. Client lấy danh mục ở đâu?

**Trả lời:** Từ **body của bản lưu 200** tương ứng. Response 304 chỉ mang metadata thích hợp, không có body JSON mới.

**Câu 2.** Tệp dài 1000 byte. `Range: bytes=100-199` yêu cầu bao nhiêu byte và một response 206 cho khoảng này cần công bố gì?

**Trả lời:** **100 byte**, vì tính cả vị trí 100 và 199. Response 206 một khoảng cần `Content-Range: bytes 100-199/1000`, body đúng đoạn và metadata thích hợp.

**Câu 3.** Client gửi `Range: bytes=500-` nhưng nhận 200 cùng toàn bộ file. Có nên nối body vào 500 byte đã lưu?

**Trả lời:** **Không.** Đây là body toàn bộ representation, phải xử lý như bản đầy đủ, không append; nếu nối sẽ làm hỏng file.

**Câu 4.** Client đang tải tiếp tệp có ETag `"f-v1"`, gửi `Range` kèm `If-Range`. Server đã có ETag `"f-v2"`. Hành vi kỳ vọng là gì?

**Trả lời:** Server bỏ qua range và trả **200 với toàn bộ representation hiện tại** theo điều kiện If-Range không khớp. Client tải lại bản mới.

**Câu 5.** Một API dùng `Range: bytes=0-999` để cố lấy 20 đơn hàng đầu từ danh sách JSON. Vì sao chưa đúng?

**Trả lời:** Đây là **khoảng byte**, không phải trang dữ liệu. Body có thể cắt ngang object JSON; phải dùng cơ chế phân trang được API thiết kế.

**Câu 6.** Một request GET có cả `If-None-Match` khớp và `Range`. Server nên ưu tiên cơ chế nào?

**Trả lời:** Đánh giá **conditional request** trước. Nếu GET dẫn đến 304, không trả body một phần 206.

**Câu 7.** `Cache-Control: private, no-cache` có nghĩa response không được lưu ở client?

**Trả lời:** Không. `private` giới hạn cho cache riêng tư; `no-cache` yêu cầu xác thực trước khi tái sử dụng. Muốn cấm lưu, cần xem `no-store` và chính sách phù hợp.

## 16. Checklist thiết kế hợp đồng và client 304/206

- [ ] Client biết **khi nào có thể lưu body**, theo chính sách `Cache-Control` và quyền dữ liệu.
- [ ] API trả validator như `ETag` hoặc `Last-Modified` phù hợp với representation đã chọn.
- [ ] Client dùng `If-None-Match`/`If-Modified-Since` đúng phương thức và hiểu ưu tiên.
- [ ] **304 không được parse như body JSON**; metadata được dùng để cập nhật bản cache đã lưu.
- [ ] Khi không còn body cache, client có cách lấy lại **200 đầy đủ**.
- [ ] API chỉ công bố hỗ trợ **byte range** khi thực sự xử lý được; client không dựa duy nhất vào `Accept-Ranges`.
- [ ] Client kiểm tra **206, `Content-Range`, offset, độ dài và validator** trước khi ghi đoạn.
- [ ] Client phân biệt **200 full** và **206 partial** ngay cả khi request có Range.
- [ ] Với tải tiếp, dùng **`If-Range` với strong validator** nếu có; khi không khớp, không ghép hai phiên bản.
- [ ] Client xử lý **416** bằng cách đọc lại kích thước và trạng thái tài nguyên.
- [ ] Cần xét **`Content-Encoding`, `Vary`** và những biến thể representation khi dùng range/cache.
- [ ] Các nội dung riêng tư đều có kiểm tra xác thực/phân quyền phù hợp, không rò rỉ qua shared cache.
- [ ] Có giới hạn số lượng range, kích thước request, retry và backoff nhằm tránh lạm dụng.
- [ ] Kiểm thử các trường hợp 200/206/304/416, timeout, validator đổi, quyền đổi, cache miss và nội dung nén.
- [ ] Thay đổi quy tắc ETag, cache, range hoặc media type được xem xét như **thay đổi hợp đồng tích hợp**.

## 17. Ghi nhớ

**304 Not Modified** là phản hồi **không có body** cho request GET/HEAD có điều kiện khi biểu diễn đã lưu còn phù hợp; client dùng lại body cũ và cập nhật metadata cache. **206 Partial Content** là phản hồi cho GET có Range được đáp ứng, mang **một hoặc nhiều đoạn nội dung**, kèm thông tin vị trí như `Content-Range`.

Hai cơ chế cùng giúp tiết kiệm băng thông nhưng giải quyết **hai bài toán khác nhau**. Muốn dùng đúng trong tích hợp, phải xét **validator, cache policy, range offsets, phiên bản tài nguyên, content coding, quyền truy cập, timeout, retry và khả năng tương thích**. Đó là lý do mã HTTP và metadata luôn phải được thiết kế như **một phần của hợp đồng API**, không chỉ như các số trả về từ server.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*: conditional requests, range requests, mã 206/304/416); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*). Các endpoint, ETag, dữ liệu và chính sách trong bài là ví dụ học tập, không phải cam kết mặc định của mọi API.
