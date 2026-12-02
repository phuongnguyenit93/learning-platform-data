# GET: lấy biểu diễn tài nguyên theo ngữ nghĩa đọc

Trong HTTP, `GET` là phương thức dùng để **yêu cầu máy chủ chuyển về một biểu diễn (representation) hiện tại của tài nguyên được xác định bởi URI đích**. Đây là phương thức nền tảng để trình duyệt tải trang, ứng dụng đọc dữ liệu API, công cụ tìm kiếm truy xuất kết quả hoặc client tải hình ảnh, tài liệu. Ý nghĩa quan trọng nhất của GET là **đọc**: client không yêu cầu server thực hiện hành động thay đổi trạng thái nghiệp vụ.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Để hiểu GET chính xác, cần đặt nó trong toàn bộ hành trình HTTP request-response: URL chỉ ra tài nguyên, method diễn đạt ý định, request header nêu khả năng/yêu cầu của client, server lựa chọn representation, rồi trả status code, response header và body qua một kết nối HTTP. Các cơ chế cache, redirect, content negotiation và lỗi truyền tải đều có thể ảnh hưởng đến điều client quan sát được.

Sau bài học, bạn có thể:

- Giải thích sự khác biệt giữa **tài nguyên**, **biểu diễn** và **nội dung body** của phản hồi GET.
- Phân biệt tính **safe**, **idempotent** và **cacheable** với các hành vi thực tế của hệ thống.
- Đọc request/response GET, phân tích `200`, `206`, `304`, redirect và các lỗi phổ biến.
- Dùng `Accept`, `ETag`, `If-None-Match`, `Cache-Control`, `Vary`, `Range` đúng mục đích.
- Kiểm tra một yêu cầu GET bằng `curl` hoặc Java `HttpClient`, bao gồm những tình huống không có response HTTP.

## 1. GET thực sự yêu cầu điều gì?

Xét tài nguyên được định danh bởi URL:

```text
https://api.example.com/products/42
```

Ở đây:

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Scheme | `https` | Chỉ định cách truy cập an toàn qua HTTPS |
| Host | `api.example.com` | Xác định máy chủ đích |
| Path | `/products/42` | Xác định tài nguyên trong phạm vi server |
| Method | `GET` | Yêu cầu lấy biểu diễn của tài nguyên |
| Header `Accept` | `application/json` | Cho biết client ưu tiên nhận JSON |
| Response `Content-Type` | `application/json` | Cho biết kiểu dữ liệu thực sự được trả về |
| Response body | `{"id":42,...}` | Chứa nội dung biểu diễn được chuyển về |

**Tài nguyên không đồng nhất với một bản JSON.** Tài nguyên là khái niệm mà URI định danh: sản phẩm số 42, một trang tin hoặc một ảnh. *Biểu diễn* là dữ liệu server chọn để mô tả trạng thái của tài nguyên ở thời điểm đáp ứng yêu cầu. Tùy thiết kế, cùng URI có thể trả JSON cho ứng dụng và HTML cho trình duyệt; ngôn ngữ và cách nén cũng có thể khác nhau.

Sơ đồ hành trình đọc đơn giản:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: GET /products/42 + Accept: application/json
    Note over S: Xác định tài nguyên, kiểm tra quyền, chọn biểu diễn
    S-->>C: 200 OK + headers + JSON body
```

GET mô tả **ý định của request**, chứ không cam kết dữ liệu bất biến. Ví dụ giá sản phẩm có thể thay đổi giữa hai lần GET; điều đó không làm phương thức GET mất ngữ nghĩa đọc.

## 2. Đọc một thông điệp GET từ đầu đến cuối

Ví dụ minh họa theo cú pháp HTTP/1.1:

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi

```

Server phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: private, max-age=60
ETag: "p42-v3"
Vary: Accept, Accept-Language

{"id":42,"name":"Bàn phím","price":850000}
```

Những chi tiết cần đọc chính xác:

1. **`GET`** là method; **`/products/42`** là request target ở dạng đường dẫn, không phải tên method hoặc body. Với HTTP/1.1, `Host` kết hợp cùng target để xác định địa chỉ được yêu cầu.
2. **`Accept`** là mong muốn của client. **`Content-Type`** mô tả loại nội dung server đã gửi. Hai trường có vai trò khác nhau.
3. **`200 OK`** cho biết yêu cầu được xử lý thành công; với GET thông thường, body chứa biểu diễn đã chọn.
4. **`Cache-Control: private, max-age=60`** cho phép cache phù hợp lưu phản hồi và coi là còn mới trong 60 giây; `private` ngăn cache dùng chung lưu phản hồi.
5. **`ETag`** là định danh phiên bản biểu diễn do server cung cấp để hỗ trợ xác thực cache. Đây không nhất thiết là phiên bản nghiệp vụ hay mã băm của sản phẩm.
6. **`Vary`** thông báo rằng việc chọn biểu diễn phụ thuộc các request header được liệt kê. Cache phải tính đến chúng khi chọn phản hồi lưu sẵn.

Dòng trống phân tách **header** với **body**. Response body của ví dụ là JSON; GET request ở trên không có body. Các header như `Content-Length` có thể xuất hiện tùy cách truyền dữ liệu; đừng giả định phản hồi nào cũng chứa nó.

### Cú pháp HTTP/1.1 và HTTP/2, HTTP/3

Cú pháp `GET /products/42 HTTP/1.1` giúp quan sát thông điệp rõ ràng, nhưng HTTP/2 và HTTP/3 mã hóa thông điệp theo frame và sử dụng các pseudo-header như `:method`, `:scheme`, `:authority`, `:path` thay cho request line dạng văn bản. Chẳng hạn, `:method = GET` và `:path = /products/42` vẫn mang cùng ý nghĩa.

HTTP/1.1 thường tái sử dụng kết nối TCP; HTTP/2 ghép nhiều stream trên một kết nối; HTTP/3 dùng QUIC. Khi gọi HTTPS, còn có bước thiết lập bảo mật và truyền tải trước khi ứng dụng nhận được response. **Thay đổi phiên bản giao thức hoặc kết nối không làm thay đổi ý nghĩa của GET.**

## 3. Ba thuộc tính thường bị nhầm lẫn: safe, idempotent, cacheable

| Thuộc tính | Ý nghĩa theo ngữ nghĩa HTTP | Cách hiểu đúng khi dùng GET |
|---|---|---|
| **Safe (an toàn về ngữ nghĩa)** | Client không yêu cầu hay trông đợi hành động làm thay đổi trạng thái nghiệp vụ của tài nguyên | Đọc chi tiết sản phẩm được; đặt hàng hay xóa sản phẩm bằng GET là sai thiết kế |
| **Idempotent (lũy đẳng)** | Nhiều request giống nhau có cùng **tác động được yêu cầu** lên server như một request | Gửi lại GET không tích lũy thay đổi nghiệp vụ do request gây ra |
| **Cacheable (có thể lưu cache)** | Phản hồi có thể được sử dụng lại nếu thỏa các điều kiện cache | Không có nghĩa mọi GET đều được cache hoặc luôn trả cùng dữ liệu |

**Safe không có nghĩa server tuyệt đối không thay đổi bất cứ thứ gì.** Server có thể ghi log truy cập, tăng bộ đếm thống kê, cập nhật số liệu vận hành. Đó là tác dụng phụ ngoài ý định mà client yêu cầu. Tuy nhiên, dùng `GET /orders/123/confirm` để xác nhận đơn hàng hoặc `GET /users/42/delete` để xóa người dùng là lỗi nghiêm trọng: link preview, trình thu thập thông tin, trình duyệt prefetch hoặc người dùng refresh có thể vô tình thực hiện thao tác.

**Idempotent không có nghĩa response giống hệt nhau.** Ví dụ:

```text
10:00  GET /stock/42  → 200 {"available":12}
10:05  GET /stock/42  → 200 {"available":10}
```

Kho có thể đổi do giao dịch của người khác; GET vẫn idempotent nếu bản thân thao tác đọc không yêu cầu trừ hàng. Khi mạng lỗi, client có thể xem xét gửi lại GET, nhưng vẫn cần giới hạn retry để tránh tăng tải, tôn trọng `429`/`503` và thời hạn yêu cầu.

**Cacheable không có nghĩa được lưu vô điều kiện.** Header, chính sách của cache, `Authorization`, trạng thái phản hồi và tính mới quyết định một response có được lưu hoặc tái sử dụng. Dữ liệu nhạy cảm cần chính sách cache thích hợp.

## 4. URL, path và query khi đọc tài nguyên

GET thường chứa tham số đọc trong phần query của URI:

```http
GET /products?category=keyboard&sort=price&page=2 HTTP/1.1
Host: api.example.com
Accept: application/json

```

Ở đây, path `/products` chỉ tập tài nguyên; query diễn đạt yêu cầu lọc, sắp xếp và phân trang. Server quyết định ý nghĩa từng tham số theo hợp đồng API. Các biến thể URI như `?page=1` và `?page=2` thường là những đích request khác nhau và cache cần xem chúng như các URI khác nhau.

Khi xây dựng URL:

- Mã hóa thành phần query đúng chuẩn, ví dụ khoảng trắng thường được biểu diễn bằng mã hóa URL phù hợp thay vì ghép chuỗi tùy tiện.
- Không đặt mật khẩu, access token, số định danh bí mật hoặc thông tin cá nhân nhạy cảm trong query nếu có thể tránh. URL có thể xuất hiện trong lịch sử trình duyệt, log, công cụ giám sát hoặc dữ liệu giới thiệu trang.
- Chỉ dùng query cho hành vi đọc. Việc đặt tên tham số `action=delete` hoặc `confirm=true` không biến thao tác có tác dụng phụ thành GET hợp lệ.

Một GET đôi khi bắt đầu công việc tính toán tốn thời gian để tạo báo cáo hoặc danh sách kết quả. Điều cốt lõi là **client yêu cầu đọc kết quả**, không yêu cầu phát sinh một giao dịch nghiệp vụ có tác động thay đổi. Nếu cần khởi tạo job, thanh toán hoặc ghi nhận lệnh, hãy dùng phương thức phù hợp như `POST` theo thiết kế API.

### GET request có body không?

Thông điệp HTTP có thể mang nội dung trong một request GET ở mức đóng gói, nhưng **HTTP không định nghĩa ngữ nghĩa chung cho nội dung đó**. Body của GET không được dùng để đổi ý nghĩa hoặc đích của request; một số client, proxy, cache và server có thể từ chối hoặc xử lý không nhất quán. Theo hướng dẫn của HTTP Semantics, client không nên tạo nội dung cho GET nếu chưa có thỏa thuận rõ ràng với origin server hỗ trợ nó.

Trong API thông thường, hãy đặt tham số đọc trong URI hoặc dùng phương thức khác khi thật sự cần một body có ngữ nghĩa được định nghĩa trong hợp đồng API. Không thiết kế luồng nghiệp vụ dựa trên giả định rằng mọi hệ thống đều chấp nhận GET kèm JSON body.

## 5. Content negotiation: cùng tài nguyên, nhiều cách biểu diễn

Client có thể khai báo khả năng và ưu tiên bằng các request header:

| Request header | Ví dụ | Điều nó yêu cầu |
|---|---|---|
| `Accept` | `application/json` | Ưu tiên kiểu media JSON |
| `Accept-Language` | `vi, en;q=0.8` | Ưu tiên tiếng Việt, sau đó tiếng Anh |
| `Accept-Encoding` | `gzip, br` | Chấp nhận các dạng mã hóa/nén dữ liệu được liệt kê |

Server mô tả kết quả đã chọn bằng response header, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

...body đã nén bằng gzip...
```

Điều cần phân biệt:

- `Accept` là đề nghị; `Content-Type` là sự thật về kiểu biểu diễn đã gửi. Server có thể trả `406 Not Acceptable` nếu không thể cung cấp biểu diễn chấp nhận được, nhưng không phải mọi server đều chọn cách này.
- `Content-Encoding: gzip` cho biết body đã được mã hóa/nén; cần giải mã trước khi đọc nội dung thực. Đây không phải kiểu media, và không đồng nghĩa với `Transfer-Encoding` của HTTP/1.1.
- `Content-Language` mô tả ngôn ngữ của biểu diễn được gửi.
- `Vary` giúp các cache không tái sử dụng nhầm bản tiếng Anh cho yêu cầu tiếng Việt hoặc bản HTML cho client yêu cầu JSON.

API có thể chọn luôn một dạng JSON cố định. Khi đó không cần đưa mọi header vào `Vary` một cách máy móc: chỉ liệt kê những header thật sự ảnh hưởng đến cách server chọn representation.

## 6. Đọc status code của GET theo nhóm tình huống

| Status | Cách hiểu trong luồng GET | Phản ứng phù hợp |
|---|---|---|
| `200 OK` | Đọc thành công, thường có representation trong body | Kiểm tra `Content-Type` rồi đọc body |
| `206 Partial Content` | Server trả một hoặc nhiều phần theo yêu cầu `Range` | Đọc `Content-Range` hoặc cấu trúc multipart nếu có |
| `301` / `308` | Tài nguyên được chuyển địa chỉ lâu dài | Kiểm tra `Location`, chính sách redirect và cache |
| `302` / `307` | Chuyển hướng tạm thời | Theo địa chỉ mới nếu client và nghiệp vụ cho phép |
| `303 See Other` | Kết quả được tham chiếu bởi URI khác, thường được truy xuất bằng GET | Theo `Location` để đọc tài nguyên đích |
| `304 Not Modified` | Điều kiện cache của request GET/HEAD cho thấy có thể dùng bản đã lưu | Dùng body từ cache; `304` tự nó không mang body |
| `400 Bad Request` | Request không hợp lệ về cú pháp hoặc xử lý đầu vào | Kiểm tra đường dẫn, query, header |
| `401 Unauthorized` | Cần xác thực hợp lệ; tên status mang ý nghĩa thiếu/không hợp lệ thông tin xác thực | Kiểm tra cách cung cấp credentials và `WWW-Authenticate` |
| `403 Forbidden` | Server hiểu yêu cầu nhưng từ chối | Kiểm tra phân quyền hoặc chính sách truy cập |
| `404 Not Found` | Không tìm thấy representation của tài nguyên tại đích hoặc server không muốn tiết lộ sự tồn tại | Kiểm tra URI và quyền truy cập |
| `405 Method Not Allowed` | Đích tồn tại nhưng không hỗ trợ GET | Xem header `Allow` |
| `406 Not Acceptable` | Server không chọn được representation phù hợp với yêu cầu đàm phán nội dung | Kiểm tra `Accept`, `Accept-Language` |
| `410 Gone` | Tài nguyên được cho biết là không còn và tình trạng có khả năng lâu dài | Ngừng dựa vào URI cũ |
| `416 Range Not Satisfiable` | Khoảng byte được yêu cầu không đáp ứng được | Kiểm tra `Range` và kích thước tài nguyên |
| `429 Too Many Requests` | Client vượt giới hạn tần suất | Giảm tốc độ; xem `Retry-After` nếu có |
| `500` / `502` / `503` / `504` | Lỗi nội bộ, gateway hoặc dịch vụ/đường lên không sẵn sàng | Kiểm tra máy chủ, proxy và chính sách retry |

**Status HTTP chỉ tồn tại khi đã nhận được HTTP response.** Lỗi phân giải DNS, bắt tay TLS, kết nối bị đóng hoặc timeout trước response không phải là “HTTP 500”. Khi chẩn đoán phải phân biệt lỗi tại tầng truyền tải và phản hồi lỗi do server gửi.

### Redirect và GET

Ví dụ:

```http
GET /docs/latest HTTP/1.1
Host: example.com

HTTP/1.1 302 Found
Location: /docs/v2
```

Client có thể gửi tiếp `GET /docs/v2` để lấy nội dung. Redirect tạo thêm một hoặc nhiều lượt request-response nên status cuối cùng có thể là `200` dù request đầu nhận `302`. Để debug cần xem cả chuỗi redirect, địa chỉ đích và khả năng cookie/credentials được gửi theo chính sách của client.

Các mã `307` và `308` yêu cầu giữ nguyên method khi chuyển hướng; với GET, method vẫn là GET. Trường hợp `303` hướng client sang yêu cầu truy xuất URI khác. Không cho phép redirect không kiểm soát dẫn đến vòng lặp hoặc làm lộ dữ liệu xác thực.

## 7. GET có điều kiện và cache: vì sao nhận 304 mà không có JSON?

Cache giúp tránh tải lại representation khi bản đã lưu còn dùng được. Một chu trình phổ biến:

**Bước 1 — tải lần đầu.**

```http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "p42-v3"

{"id":42,"name":"Bàn phím","price":850000}
```

Client/cache có thể lưu response tùy chính sách. Trong khoảng còn mới, cache phù hợp có thể dùng lại representation mà không gửi request tới origin server.

**Bước 2 — xác thực lại bản đã lưu khi cần.**

```http
GET /products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "p42-v3"

HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Cache-Control: private, max-age=60

```

Nếu điều kiện phù hợp và representation chưa thay đổi, `304` xác nhận có thể dùng representation đã lưu. **`304` không chứa body**; cache cập nhật metadata theo quy tắc HTTP rồi phục vụ nội dung đã có. Nếu representation thay đổi, server thường trả `200 OK` cùng body và `ETag` mới.

Với thời điểm sửa đổi, server có thể gửi `Last-Modified`; client gửi `If-Modified-Since`. `ETag` thường chính xác và linh hoạt hơn thời gian sửa đổi. Khi request có cả `If-None-Match` và `If-Modified-Since`, server phải ưu tiên đánh giá `If-None-Match` theo quy tắc conditional request.

Các chỉ thị cache hay gặp:

| Header/chỉ thị | Ý nghĩa thực tế |
|---|---|
| `Cache-Control: max-age=60` | Response được coi còn mới đến 60 giây theo phép tính tuổi của cache |
| `Cache-Control: no-cache` | Có thể lưu, nhưng phải xác thực lại trước khi tái sử dụng |
| `Cache-Control: no-store` | Cache không được lưu request/response theo chính sách `no-store` |
| `Cache-Control: private` | Cache dùng chung không được lưu; cache riêng có thể lưu nếu đáp ứng điều kiện |
| `Cache-Control: public` | Cho phép cache dùng chung lưu phản hồi ngay cả trong một số tình huống bình thường bị hạn chế, nếu các điều kiện khác đáp ứng |
| `Vary: Accept-Language` | Cache phải xét giá trị `Accept-Language` khi khớp bản lưu |
| `ETag: "p42-v3"` | Validator để gửi `If-None-Match` trong GET có điều kiện |

`no-cache` **không** đồng nghĩa “cấm cache”; `no-store` mới diễn đạt yêu cầu không lưu. Cần đặc biệt thận trọng với dữ liệu riêng tư, response có xác thực và cache dùng chung. Phản hồi cho request chứa `Authorization` bị hạn chế nghiêm ngặt khi tái sử dụng trong shared cache trừ khi có chỉ thị cho phép theo chuẩn; không dựa vào giả định rằng chỉ cần method GET là có thể đưa vào CDN công khai.

Không nhầm `If-None-Match` của GET phục vụ kiểm tra cache với `If-Match` thường dùng để bảo vệ cập nhật có điều kiện ở các method ghi.

## 8. GET một phần dữ liệu với Range

Khi tải tài liệu lớn, client có thể yêu cầu một phần byte thay vì toàn bộ representation:

```http
GET /assets/manual.pdf HTTP/1.1
Host: static.example.com
Range: bytes=0-1023

HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Accept-Ranges: bytes
Content-Range: bytes 0-1023/4096
Content-Length: 1024

...1024 byte đầu...
```

`Range: bytes=0-1023` yêu cầu 1.024 byte đầu (hai đầu mút đều được tính). `Content-Range` cho biết đoạn thực nhận và tổng kích thước biểu diễn. Server **có thể bỏ qua `Range`** và gửi `200 OK` với toàn bộ dữ liệu. Nếu không có đoạn nào thỏa mãn, server có thể trả `416 Range Not Satisfiable`, thường kèm `Content-Range: bytes */4096` để công bố chiều dài hiện tại.

`If-Range` giúp chỉ nhận một phần nếu biểu diễn vẫn khớp validator; nếu đã thay đổi, server gửi toàn bộ nội dung thay vì ghép sai các đoạn từ những phiên bản khác nhau. Với nội dung nén, khoảng byte áp dụng cho các byte của biểu diễn đã mã hóa được chọn; đừng mặc định chúng tương ứng vị trí trong văn bản sau giải nén.

Các tình huống thường dùng Range: tiếp tục tải tệp gián đoạn, xem video, đọc một phần đối tượng lớn. `206` là kết quả thành công hợp lệ của GET, không phải lỗi.

## 9. Ví dụ thực hành với curl và Java

Các hostname `example.com` dưới đây dùng cho minh họa cú pháp, không phải API đang hoạt động.

### Quan sát request và response với curl

```bash
# Hiện cả response headers và body
curl -i -H 'Accept: application/json' \
  'https://api.example.com/products/42'

# Gửi một GET có điều kiện; xem liệu server trả 304 hay 200
curl -i -H 'If-None-Match: "p42-v3"' \
  'https://api.example.com/products/42'

# Xem chuỗi redirect, TLS và trao đổi HTTP (có thể rất nhiều dòng)
curl -v -L 'https://example.com/docs/latest'

# Yêu cầu 1.024 byte đầu của tài liệu
curl -i -H 'Range: bytes=0-1023' \
  'https://static.example.com/assets/manual.pdf'
```

Tùy shell, cách nối dòng khác nhau; có thể viết mỗi lệnh trên một dòng. Trong Windows PowerShell 5.1, sử dụng `curl.exe` để gọi cURL thật thay vì alias `curl` của PowerShell. Lệnh `curl -I` gửi **HEAD**, không phải GET; muốn chỉ xem header mà vẫn thực hiện GET có thể dùng `curl -sS -D - -o /dev/null URL` (thay đầu ra cho phù hợp hệ điều hành).

Khi thử, kiểm tra cả request header, status, `Location`, `Content-Type`, `Cache-Control`, `ETag` và kết nối. `curl -L` tự đi theo redirect, nên cần xem từng lượt nếu đang điều tra lỗi.

### GET bằng Java HttpClient

Java 11+ có `java.net.http.HttpClient` để thực hiện GET:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class GetExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/products/42"))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
                response.headers().firstValue("Content-Type").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println(response.body());
        } else {
            System.out.println("Cần xử lý status " + response.statusCode());
        }
    }
}
```

Ở ví dụ, `GET()` thể hiện method, `uri(...)` chọn resource, `header("Accept", ...)` yêu cầu kiểu media, `statusCode()` là mã HTTP, `headers()` đọc metadata và `body()` đọc nội dung. `Redirect.NORMAL` có thể khiến client tự theo redirect trước khi trả response cho chương trình; muốn quan sát chính xác `301`/`302` đầu tiên, dùng chính sách redirect mặc định hoặc `Redirect.NEVER`.

Trong hệ thống thật, cần đặt timeout, xử lý `IOException` / `InterruptedException` hợp lý, kiểm tra `Content-Type` trước khi parse JSON và giới hạn dung lượng response theo nhu cầu. Nếu kết nối hoặc TLS lỗi trước khi có response, `send(...)` có thể ném ngoại lệ; lúc đó **không có status code để đọc**.

## 10. Quy trình chẩn đoán khi GET không ra kết quả mong muốn

Khi một API GET bị lỗi hoặc “trả dữ liệu sai”, kiểm tra theo thứ tự:

1. **URI và method:** scheme, host, port, path, query có đúng không? Client có vô tình gửi `HEAD`, `POST` hoặc tạo GET kèm body ngoài hợp đồng không?
2. **Tầng kết nối:** DNS, TCP/QUIC, proxy, TLS có thành công không? Nếu chưa nhận response HTTP, đừng quy thành lỗi status code.
3. **Status và redirect:** phản hồi là `200`, `206`, `304`, `3xx`, `4xx` hay `5xx`? Có `Location` và nhiều lượt chuyển hướng không?
4. **Xác thực và phân quyền:** request đã cung cấp credentials hợp lệ chưa? `401` khác `403`; GET không được bỏ qua kiểm soát truy cập chỉ vì nó là method đọc.
5. **Biểu diễn:** `Accept`, `Content-Type`, `Content-Language`, `Content-Encoding` có khớp không? Có đang đọc nhầm dữ liệu nén hoặc HTML như JSON không?
6. **Cache và điều kiện:** response có `ETag`/`Last-Modified`, `Cache-Control` và `Vary` gì? Client có gửi `If-None-Match` và nhận `304` nên body trống không? Bản lưu có được phân biệt theo ngôn ngữ/định dạng không?
7. **Truyền dữ liệu:** response trả toàn bộ hay `206`? Request có `Range` không? Có timeout, body chưa tải xong hoặc lỗi giải mã không?

Trong trình duyệt, lỗi CORS có thể ngăn JavaScript đọc response dù server đã nhận request và phát ra status HTTP. Hãy kiểm tra thông báo của trình duyệt cùng các header CORS thay vì kết luận rằng GET không được gửi. Không tắt kiểm soát bảo mật để “sửa” lỗi tích hợp; cấu hình CORS đúng ở phía server/API gateway.

Các lỗi thiết kế đáng tránh:

| Hiện tượng | Sai lầm gốc | Hướng sửa |
|---|---|---|
| Chỉ cần mở link là đơn hàng bị hủy | Dùng GET cho thao tác thay đổi trạng thái | Chuyển sang phương thức ghi phù hợp, xác thực và kiểm tra quyền |
| Hai lượt GET cho ra tồn kho khác nhau, cho rằng GET không lũy đẳng | Nhầm response biến đổi với tác động nghiệp vụ của request | Đánh giá trạng thái mà **GET gây ra**, không so sánh byte response |
| Nhận `304` nhưng cố parse JSON từ body trống | Coi `304` như `200` | Sử dụng body trong cache và cập nhật metadata |
| User A nhận dữ liệu User B từ cache | Cache riêng tư bị đưa vào cache dùng chung hoặc khóa cache sai | Kiểm tra cache policy, quyền, biến thể và key của cache |
| Client yêu cầu JSON nhưng parse lỗi với trang HTML | Không kiểm tra `Content-Type` hoặc chuỗi redirect | Đối chiếu content negotiation và response thực tế |
| Tải tệp ghép đoạn bị hỏng | Nối các byte Range từ phiên bản khác nhau | Dùng validator/`If-Range` và xử lý `200` thay thế |

## 11. Tự kiểm tra hiểu biết

**Tình huống 1:** Một endpoint `GET /payments/123/charge` khiến tài khoản bị trừ tiền khi người dùng mở URL. Endpoint có đúng ngữ nghĩa GET vì server trả `200` không?

*Trả lời:* Không. `200` chỉ nói request được xử lý thành công; thiết kế endpoint sai vì client dùng GET để yêu cầu thay đổi trạng thái nghiệp vụ. Tác động trừ tiền cần một thao tác ghi phù hợp với cơ chế xác thực, chống thực hiện trùng và quy tắc nghiệp vụ.

**Tình huống 2:** Hai lần gọi `GET /products/42` trả giá khác nhau. GET có mất tính idempotent không?

*Trả lời:* Không nhất thiết. Giá có thể thay đổi do các tác nhân khác. Tính idempotent nói đến tác động được yêu cầu của nhiều GET giống nhau, không đòi hỏi hai bản biểu diễn phải luôn giống nhau.

**Tình huống 3:** Browser có JSON cũ cùng `ETag`, gọi GET với `If-None-Match` và nhận `304` không body. Đây có phải lỗi server “quên trả JSON”?

*Trả lời:* Không. `304` cho biết có thể dùng lại representation đã lưu nếu cache và validator hợp lệ. Cache lấy body cũ để phục vụ client.

**Tình huống 4:** Client gửi `Range: bytes=0-1023` nhưng nhận `200` cùng toàn bộ file. Server có bắt buộc phải trả `206` không?

*Trả lời:* Không. Server có thể bỏ qua header Range và trả `200` với toàn bộ representation. Client cần xử lý cả hai trường hợp.

**Tình huống 5:** Một service nhận header `Accept-Language: vi`, nhưng CDN luôn gửi nội dung tiếng Anh lưu từ lần trước. Cần kiểm tra điều gì?

*Trả lời:* Kiểm tra logic chọn ngôn ngữ của origin và header `Vary: Accept-Language` cùng cấu hình khóa cache của CDN. Nếu biểu diễn phụ thuộc ngôn ngữ mà cache không phân biệt, các client có thể nhận sai phiên bản.

## 12. Ghi nhớ để áp dụng

**GET = lấy representation của tài nguyên theo ngữ nghĩa đọc.** Method, URI và request header cùng xác định server cần xử lý và chọn nội dung nào; status code cho biết kết quả; response header mô tả cách diễn giải, cache và điều kiện; body thường mang representation ở `200` nhưng không tồn tại trong một số phản hồi như `304`. GET là safe, idempotent và có thể cache theo quy tắc HTTP, song không đảm bảo nội dung bất biến hay mọi request đều có response thành công.

Khi thiết kế hoặc tích hợp API, hãy kiểm tra ngữ nghĩa đọc trước, rồi xác nhận cache, negotiation, redirect, Range, quyền truy cập và lỗi kết nối. Đó là nền tảng để client-server giao tiếp đúng ý nghĩa thay vì chỉ dựa vào việc “gọi URL thấy trả dữ liệu”.

### Tài liệu chuẩn để tra cứu thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): định nghĩa GET, safe/idempotent, negotiation, conditional request, Range và status code.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cơ chế lưu cache, tính mới, xác thực và `Cache-Control`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cách mang cùng ngữ nghĩa HTTP trên các phiên bản giao thức.
