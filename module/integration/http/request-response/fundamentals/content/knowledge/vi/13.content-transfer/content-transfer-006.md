# Quy tắc không có nội dung phản hồi và cách đọc metadata của HEAD

## 1. Có status và headers nhưng không có body: đó có phải lỗi?

Khi học HTTP, chúng ta thường bắt đầu bằng hình ảnh quen thuộc: client gửi request, server trả status code, headers và một JSON body. Tuy nhiên, **không phải response HTTP nào cũng có phần nội dung (response content/body)**. Một số response hoàn toàn hợp lệ dù không truyền byte content nào:

- `HEAD /v1/products/P-42`: client muốn biết metadata tương ứng với việc lấy sản phẩm nhưng **không nhận representation body**.
- `204 No Content`: thao tác đã thành công và server không gửi content.
- `304 Not Modified`: server xác nhận điều kiện cache, không gửi lại representation đã được lưu.
- `100 Continue` hoặc `103 Early Hints`: response thông tin tạm, không có content.
- `205 Reset Content`: server yêu cầu client reset góc nhìn/biểu mẫu, đồng thời **không tạo content**, nhưng phải phân định body-length bằng cách hợp lệ.

Ví dụ response cho yêu cầu `HEAD`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Cache-Control: private, max-age=30

```

**Đừng cố đọc thêm 28 byte sau dòng trống.** Trong trường hợp trên, `Content-Length: 28` có thể mô tả độ dài representation mà `GET` tương ứng **sẽ gửi**, không có nghĩa `HEAD` gửi 28 byte body.

> **Quy tắc cần nhớ:** *Có metadata mô tả representation* không đồng nghĩa *response hiện tại mang representation đó*. Ngữ nghĩa của **request method** và **status code** được xét trước khi diễn giải `Content-Length` hay việc đóng kết nối.

Bài thuộc chương **Truyền nội dung** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, với mục tiêu hiểu hành trình HTTP request–response qua URL, method, status, headers, body, phiên bản và kết nối; đồng thời diễn giải cache, redirect, content negotiation và lỗi truyền tải đúng ngữ nghĩa.

### Sau bài này bạn làm được gì?

1. Xác định một HTTP response có được phép gửi body hay **bắt buộc không có body**.
2. Đọc status, `Content-Type`, `Content-Length`, `ETag`, `Last-Modified`, `Cache-Control`, `Vary` và `Content-Encoding` trong response `HEAD`.
3. Giải thích vì sao `HEAD 200` khác `GET 200`, `204` khác `205`, `304` khác redirect.
4. Không đọc nhầm byte của response kế tiếp thành body của response hiện tại trong HTTP/1.1.
5. Phân biệt response không có content theo HTTP với request lỗi mạng, response có body 0 byte hoặc body JSON trống.
6. Thực hành `curl`, Java 11+ `HttpClient` và browser `fetch` để kiểm tra metadata mà không tải body.

## 2. Ba câu hỏi phải tách khi đọc một response

Hãy phân biệt ba tầng:

| Câu hỏi | Câu trả lời lấy từ đâu? | Ví dụ |
|---|---|---|
| **Server đã phản hồi kết quả HTTP gì?** | Status code | `200`, `204`, `304`, `404` |
| **Metadata nói gì về resource hoặc selected representation?** | Headers theo ngữ nghĩa từng field | `ETag`, `Content-Type`, `Content-Length` |
| **Response hiện tại thực sự truyền content bytes nào?** | Method/status và quy tắc framing | `GET 200` có JSON; `HEAD 200` không có byte content |

**Resource** là đối tượng được định danh, chẳng hạn sản phẩm `P-42`. **Representation** là dạng biểu diễn thông tin về resource, chẳng hạn JSON hoặc HTML. **Response content** là nội dung thực sự được gửi trong response hiện tại, nếu có.

Ví dụ:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"

{"id":"P-42","price":120000}
```

Body JSON của ví dụ này dài **28 byte UTF-8** (tất cả ký tự ASCII). Với `GET 200` thông thường, 28 byte đó là body thực sự của response. Còn với `HEAD 200` tương ứng, metadata có thể mô tả cùng representation nhưng **body không được gửi**.

**Không đồng nhất HTTP content với dữ liệu nghiệp vụ:** response có thể thành công và không có body, nhưng ứng dụng vẫn có trạng thái đã đổi trong database. Ngược lại, `200 OK` với JSON có `"status":"pending"` chưa chắc quy trình nghiệp vụ đã hoàn tất.

## 3. Ma trận nhanh: response nào không có content?

| Request/status | Có response content? | Cách nhận biết điểm kết thúc ở HTTP/1.1 | Ghi chú |
|---|---|---|---|
| **Bất kỳ response nào cho `HEAD`** | **Không** | Ngay sau header section | Kể cả `200`, `404`, `500`; một số metadata có thể mô tả GET tương ứng |
| **`1xx Informational`** | **Không** | Ngay sau header section | Có thể còn response cuối |
| **`204 No Content`** | **Không** | Ngay sau header section | Không được gửi `Content-Length` |
| **`304 Not Modified`** | **Không** | Ngay sau header section | Có thể có CL với nghĩa đặc biệt, dùng lại cache |
| **`2xx` cho `CONNECT` truyền thống** | Không có HTTP response body | Sau headers chuyển sang tunnel | Byte tiếp theo thuộc tunnel |
| **`205 Reset Content`** | **Không được tạo content** | Phải báo body length bằng 0 theo cách hợp lệ | Khác chi tiết framing của `204` |
| `GET 200` với `Content-Length: 0` | Có thể có **body dài 0 byte** | CL = 0 | Không đồng nghĩa response thuộc nhóm bắt buộc không content |
| `GET 200` không CL/TE | Có thể có content | Đọc tới khi connection đóng | Close-delimited response |
| `GET 200` có `Transfer-Encoding: chunked` | Có thể có content | Last chunk và trailer end | Không dựa vào kết nối đóng |
| `307 Temporary Redirect` | **Có thể** có content giải thích | Framing thông thường | Không phải mọi 3xx đều không có body |

Ở nhóm HEAD, `1xx`, `204`, `304` và CONNECT thành công, **đừng** chạy quy tắc mặc định “không có CL/TE thì đọc đến EOF” trước khi kiểm tra ngoại lệ.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Nhận headers và biết method/status"] --> B{"Response cho HEAD, hoặc 1xx/204/304?"}
    B -- "Có" --> C["Không có body, kết thúc ở dòng trống cuối headers"]
    B -- "Không" --> D{"Response 2xx của CONNECT H1?"}
    D -- "Có" --> E["Chuyển sang tunnel, không đọc body HTTP thông thường"]
    D -- "Không" --> F{"Status 205?"}
    F -- "Có" --> G["Không có content; framing zero-length theo quy tắc H1"]
    F -- "Không" --> H{"Có Transfer-Encoding hợp lệ?"}
    H -- "Có" --> I["Theo TE: chunked hoặc quy tắc tương ứng"]
    H -- "Không" --> J{"Content-Length hợp lệ?"}
    J -- "Có" --> K["Đọc đúng N byte"]
    J -- "Không" --> L["Response thông thường kết thúc bằng đóng connection"]
```

Sơ đồ dùng để học ngữ nghĩa, **không thay thế HTTP parser chuẩn**. Những tình huống framing không hợp lệ hoặc mâu thuẫn phải được từ chối/xử lý theo quy tắc giao thức, không tự “chữa” bằng cách đoán body length.

## 4. HEAD là gì? Hỏi metadata của GET nhưng không yêu cầu body

Theo HTTP semantics, **HEAD** giống **GET** về ý định lấy thông tin của target resource, ngoại trừ server **không được gửi response content** trong response HEAD. Nó thường được dùng khi client quan tâm tới metadata hơn là representation bytes.

Ví dụ:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Last-Modified: Sat, 28 Nov 2026 10:00:00 GMT
Cache-Control: private, max-age=30
Vary: Accept

```

Đọc từng ý:

- **`HEAD`**: method nằm ở request; server không gửi content dù status là `200`.
- **`200 OK`**: target được xử lý thành công theo HEAD. Điều này **không nói** response có JSON body.
- **`Content-Type`**: metadata của representation JSON mà response GET tương ứng có thể trả.
- **`Content-Length: 28`**: con số hợp lệ khi trùng byte length mà một GET tương ứng đã có thể gửi; **không phải số byte đi theo response HEAD**.
- **`ETag` và `Last-Modified`**: validators/metadata phiên bản giúp quản lý cache và thao tác có điều kiện.
- **`Cache-Control` và `Vary`**: quy tắc cache và lựa chọn biến thể.

### HEAD là safe và idempotent

HEAD thuộc nhóm method **safe** và **idempotent** trong ngữ nghĩa HTTP. Nghĩa là client không yêu cầu thay đổi trạng thái tài nguyên và việc lặp cùng yêu cầu có cùng tác động mong muốn.

Điều đó **không** cấm server ghi access log, đo metric hoặc cập nhật số liệu vận hành. Safe không phải là tuyên bố “server tuyệt đối không ghi bất kỳ dữ liệu nào”.

### HEAD áp dụng cho resource, không phải “chỉ kiểm tra server còn sống”

`HEAD /v1/products/P-42` hỏi metadata của **resource cụ thể**. Để kiểm tra sức khỏe hệ thống, API có thể có endpoint health riêng với hợp đồng status/độ sẵn sàng; HEAD trên resource nghiệp vụ có thể yêu cầu xác thực, trả `404` hoặc tốn chi phí tính toán metadata.

## 5. GET và HEAD cùng URI: so sánh chính xác

Chọn cùng URI, cùng headers `Accept` và tại cùng phiên bản resource:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Vary: Accept

{"id":"P-42","price":120000}
```

Còn khi gửi HEAD:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Vary: Accept

```

| Điểm so sánh | GET | HEAD |
|---|---|---|
| Target resource | `/v1/products/P-42` | Cùng resource |
| Method | `GET` | `HEAD` |
| Status ví dụ | `200 OK` | `200 OK` |
| `Content-Type` | Mô tả body gửi lần này | Mô tả selected representation của GET tương ứng |
| `Content-Length: 28` | Đúng 28 byte content theo framing H1 | Metadata độ dài hypothetical GET, **không đọc 28 byte** |
| `ETag` | Validator của selected representation | Có thể cung cấp cùng validator |
| Response body | JSON 28 byte | **Không có byte content** |
| Tác dụng | Lấy representation | Khám phá metadata, không tải representation |

**Lưu ý quan trọng:** “cùng URI” chưa đủ để hai response chắc chắn có metadata giống nhau. Client phải tính tới **content negotiation**, xác thực, cookies, cache, tình trạng resource và thời điểm gọi. Ngay cả khi không có biến thể, resource có thể thay đổi giữa hai request.

## 6. HEAD có bắt buộc trả y hệt mọi header của GET?

Về nguyên tắc, server nên gửi **cùng các header fields** mà một GET tương ứng sẽ gửi, nhưng server có thể **bỏ qua một số field chỉ xác định được khi tạo content**. Ví dụ, khi phát báo cáo động, server có thể không biết trước kích thước JSON/CSV để tạo `Content-Length` trong HEAD.

Do đó:

| HEAD trả gì? | Điều nên hiểu |
|---|---|
| `Content-Type: application/json` | Server cung cấp thông tin media type dự kiến của selected representation |
| `ETag: "p42-v7"` | Có validator cho representation trong ngữ cảnh chọn biến thể |
| `Content-Length: 28` | Nếu gửi hợp lệ, đó là byte length mà GET tương ứng **đã có thể** gửi |
| **Không có `Content-Length`** | **Không biết kích thước từ HEAD**; không được suy ra 0 |
| **Không có `ETag`** | Không có validator ETag trong response này; không tự bịa mã phiên bản |
| `Cache-Control` khác theo điều kiện thực tế | Phải dùng metadata nhận được theo hợp đồng, không copy mặc định từ lần gọi cũ |

**HEAD không cam kết truyền tải “miễn phí”.** Server vẫn có thể phải truy vấn database, tính phân quyền, chọn biến thể hoặc kiểm tra metadata. Nếu server phải kết xuất toàn bộ nội dung để tính một field, nó có thể bỏ field chỉ xác định được khi tạo content theo quy tắc cho phép.

### Mức độ chắc chắn

HEAD là **nguồn metadata để ra quyết định**, không phải bản snapshot khóa vĩnh viễn tài nguyên. Sau khi HEAD báo kích thước 28 byte, GET sau đó có thể nhận 34 byte vì giá hoặc cách mã hóa đã đổi. Khi cần nhất quán, dùng validators và conditional requests thích hợp.

## 7. `Content-Length` trong HEAD: trường hợp quan trọng nhất

Đây là nguyên nhân gây rất nhiều lỗi parser tự viết: thấy `Content-Length: N` và cố đọc N byte sau headers của HEAD.

Quy tắc đúng:

1. **Response của HEAD không có content**.
2. Server **chỉ được gửi `Content-Length` trong response HEAD** nếu giá trị bằng số octet của content mà **GET tương ứng** đã có thể gửi.
3. Sự xuất hiện của field **không biến HEAD thành một response có body**.
4. Server có thể bỏ CL khi không biết chính xác độ dài, thay vì đoán hoặc đặt `0`.

Ví dụ HEAD với content metadata tiếng Việt:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 34

```

Con số 34 có thể tương ứng với body GET UTF-8:

```json
{"id":"P-42","name":"Sổ tay A5"}
```

JSON compact này **34 byte UTF-8** vì ký tự `ổ` chiếm 3 byte. Nó có 32 UTF-16 code units, không phải 34 ký tự thông thường. **Dù vậy response HEAD ở trên không gửi JSON ấy.**

### `Content-Length: 0` cũng phải đọc đúng

| Response | Diễn giải `Content-Length: 0` |
|---|---|
| `GET 200` | Body theo CL có **0 byte** |
| `HEAD 200` | Khi hợp lệ, GET tương ứng có thể gửi **0 byte**; HEAD vẫn không có body |
| `205 Reset Content` | Một cách hợp lệ để biểu thị **zero-length body** |
| `204 No Content` | **Không được gửi** Content-Length |
| `304 Not Modified` | Nếu được gửi, CL phải phù hợp độ dài content của `200 OK` tương ứng, không phải chiều dài body `304` |

**Không sửa HEAD để luôn gửi `Content-Length: 0` chỉ vì HEAD không có body.** Điều đó có thể nói sai metadata của GET.

## 8. Các header metadata nên biết khi đọc HEAD

| Header | HEAD giúp biết gì? | Lưu ý giới hạn |
|---|---|---|
| `Content-Type` | Selected representation có media type gì | Không chắc body sẽ thực sự được gửi ở lần GET sau |
| `Content-Length` | Kích thước content của GET tương ứng, **nếu field hợp lệ và có mặt** | Đếm **byte**, không đếm Unicode code points |
| `Content-Encoding` | Representation có content coding gì, ví dụ `gzip` | CL nếu có liên quan byte **đã mã hóa**, không phải độ dài text giải nén |
| `Content-Language` | Ngôn ngữ của representation | Khác `Accept-Language` của request |
| `ETag` | Validator cho selected representation | Không phải mọi server đều cung cấp; weak/strong semantics khác nhau |
| `Last-Modified` | Thời điểm sửa đổi theo server | Độ chính xác và ý nghĩa phụ thuộc nguồn dữ liệu |
| `Cache-Control` | Chính sách cache | `no-cache` không giống `no-store` |
| `Expires` | Thời điểm freshness theo cách thức HTTP cache | Có thể kết hợp với Cache-Control |
| `Vary` | Những header request ảnh hưởng việc chọn representation | Cần so sánh đúng biến thể |
| `Accept-Ranges` | Gợi ý server hỗ trợ range requests | Không tự chứng minh range cuối cùng sẽ được chấp nhận |
| `Content-Disposition` | Gợi ý filename hoặc cách hiển thị khi tải | Không thay quyền truy cập hoặc kiểm tra file |
| `Content-Location` | URI liên quan đến representation được chọn | Khác `Location` trong redirect/creation |
| `Date` | Thời điểm tạo HTTP response theo quy tắc | Không mặc định là thời gian cập nhật resource |
| `Location` | URI trong response redirect hoặc tạo resource | Phải đọc **status đi kèm** |
| `WWW-Authenticate` | Challenge xác thực trên `401` | HEAD cũng có thể cần xác thực |

### Đừng nhầm `Content-Language` với `Accept-Language`

- `Accept-Language: vi` ở request: client **ưu tiên** representation tiếng Việt.
- `Content-Language: vi` ở response: server cho biết ngôn ngữ của representation đã chọn.
- `Vary: Accept-Language`: cache cần phân biệt các representation được chọn theo request header ấy.

### Đừng nhầm `Content-Encoding` với `Transfer-Encoding`

`Content-Encoding: gzip` nói selected representation đã được mã hóa/nén theo content coding. Nó **không phải** dấu hiệu response HEAD đang truyền gzip bytes. HTTP/1.1 `Transfer-Encoding: chunked` là transfer coding/framing; nó thuộc tầng truyền thông điệp, không phải định dạng JSON.

## 9. HEAD và content negotiation: cùng resource, nhiều representations

Giả sử resource `/v1/products/P-42` có thể trả JSON tiếng Việt hoặc HTML tiếng Anh.

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip

```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
ETag: "p42-vi-json-gzip-v7"
Vary: Accept, Accept-Language, Accept-Encoding
Cache-Control: private, max-age=30

```

**Không có CL trong ví dụ** vì server chưa cung cấp một con số độ dài đã xác minh; cũng không có body. Nếu server biết độ dài chính xác của **gzip content bytes** mà GET tương ứng đã có thể trả, nó có thể gửi CL đúng giá trị ấy.

So sánh một request khác:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: text/html
Accept-Language: en

```

Nó có thể nhận metadata hoàn toàn khác: `Content-Type: text/html`, ETag khác, CL khác hoặc không có CL. Vì thế không được dùng kích thước của biến thể JSON gzip để cấp phát bộ nhớ hay kiểm tra độ dài cho HTML.

**Hai status dễ nhầm:**

- `406 Not Acceptable`: server không thể tạo response phù hợp với những định dạng client chấp nhận theo chính sách.
- `415 Unsupported Media Type`: server không hỗ trợ media type của **request content** đang gửi; HEAD thường không có request content.

Trong cả hai trường hợp, nếu response là cho HEAD thì **không có response body**, dù status thuộc nhóm 4xx.

## 10. HEAD có thể trả lỗi hoặc redirect, vẫn không có body

HEAD không chỉ nhận `200 OK`. Một API có thể trả:

| Response cho HEAD | Điều có thể hiểu | Có body không? |
|---|---|---|
| `200 OK` | Resource và điều kiện cho phép lấy metadata | **Không** |
| `301 Moved Permanently` | Resource đã được chuyển theo thông tin `Location` | **Không** |
| `307 Temporary Redirect` | Có địa chỉ tạm thời khác | **Không** |
| `304 Not Modified` | Conditional HEAD phù hợp validator | **Không** |
| `401 Unauthorized` | Cần credential/challenge hợp lệ | **Không** |
| `403 Forbidden` | Bị từ chối quyền truy cập | **Không** |
| `404 Not Found` | Không tìm thấy target theo chính sách trả lời | **Không** |
| `405 Method Not Allowed` | Method HEAD bị từ chối theo policy/resource | **Không** |
| `429 Too Many Requests` | Bị giới hạn tốc độ | **Không** |
| `500 Internal Server Error` | Server gặp lỗi xử lý | **Không** |

**Vì sao `404` cho HEAD không mang JSON error body?** Do HEAD không được có response content **ở mọi status**, không chỉ 2xx. Server có thể cung cấp error metadata như `WWW-Authenticate`, `Allow` hoặc `Retry-After` khi phù hợp, nhưng body phải vắng mặt.

### HEAD có phải luôn rẻ hơn GET?

Không. Server thường tiết kiệm chi phí **truyền** body và có thể tránh việc tạo body, nhưng tính metadata vẫn có thể đòi query dữ liệu. Không giả định HEAD là health check “rẻ” hoặc dùng nó để quét hàng triệu resource nếu API có rate limits.

## 11. `1xx Informational`: không có body, có thể còn response sau

Status `1xx` báo thông tin tạm trong cùng HTTP exchange. Ví dụ:

```http
HTTP/1.1 100 Continue

```

Khi client gửi request có `Expect: 100-continue`, server có thể trả `100 Continue` trước khi client gửi request content theo cơ chế phù hợp. Sau đó còn **response cuối cùng**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST headers + Expect: 100-continue
    S-->>C: 100 Continue (không có body)
    C->>S: Request content
    S-->>C: 201 Created + representation nếu có
```

Một ví dụ khác là `103 Early Hints`: server có thể cung cấp gợi ý header như `Link` để client bắt đầu chuẩn bị tài nguyên trước khi response cuối đến.

| Status | Ý nghĩa | Body hiện tại |
|---|---|---|
| `100 Continue` | Có thể tiếp tục gửi request content theo cơ chế tương ứng | Không |
| `101 Switching Protocols` | Chuyển giao thức theo yêu cầu/thỏa thuận H1 | Không có HTTP response content; dữ liệu tiếp theo thuộc giao thức mới |
| `103 Early Hints` | Gợi ý sơ bộ trước response cuối | Không |

**Lỗi parser điển hình:** gặp `100 Continue` rồi đợi content length đến EOF; thực tế message `1xx` đã kết thúc sau headers, và trình đọc tiếp tục xử lý response tiếp theo.

## 12. `204 No Content`: thành công, nhưng không gửi body

Một API có thể xử lý cập nhật thành công mà không cần trả JSON:

```http
PATCH /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Content-Type: application/json
If-Match: "o501-v3"
Content-Length: 18

{"note":"Da nhan"}
```

Ví dụ response:

```http
HTTP/1.1 204 No Content
ETag: "o501-v4"
Cache-Control: no-store

```

**`204` không có response content**; người dùng không cần một JSON body như `{"success":true}` để xác nhận status thành công theo HTTP.

### Trường nào không được gửi?

Trong response `204`, server **không được gửi `Content-Length`** và **không được gửi `Transfer-Encoding`**. Response hoàn tất tại dòng trống sau headers. `ETag` và các metadata thích hợp khác vẫn có thể có ý nghĩa, chẳng hạn validator của trạng thái sau cập nhật.

### So sánh 200 rỗng với 204

```http
HTTP/1.1 200 OK
Content-Length: 0

```

Đây là một **`200` có body dài 0 byte** theo framing. Nó không phải `204`. Cả hai đều không có byte nội dung ở ví dụ, nhưng **status semantics khác nhau**.

| Response | Có `Content-Length: 0` được không? | Content |
|---|---|---|
| `200 OK` | Có, khi phù hợp | Có body dài 0 byte |
| `204 No Content` | **Không** | Không được có response content |
| `205 Reset Content` | **Có**, đây là một cách biểu thị zero-length | Không được tạo content |

**Đừng trả `204` rồi nối thêm `null` hoặc `{}`:** `null` là 4 byte JSON và `{}` là 2 byte JSON, **không phải không có body**.

## 13. `205 Reset Content`: cũng không có content nhưng framing có khác

`205 Reset Content` cho biết server đã hoàn thành yêu cầu và mong client **reset document view** (ví dụ đưa form về trạng thái ban đầu). Theo HTTP semantics, server **không được tạo response content** cho `205`.

Tuy nhiên, **đừng đánh đồng cách đóng khung của `205` với `204`**:

```http
HTTP/1.1 205 Reset Content
Content-Length: 0
Cache-Control: no-store

```

Đây là cách rõ ràng để thể hiện zero-length content trong HTTP/1.1.

Các cách phân định body rỗng ở `205` có thể là:

1. Gửi `Content-Length: 0`.
2. Dùng `Transfer-Encoding: chunked` với **một last chunk độ dài 0** và phần kết thúc hợp lệ.
3. Đóng kết nối ngay sau dòng trống kết thúc header section.

Phương án 1 thường dễ đọc nhất trong ví dụ. Với `204`, `Content-Length` lại **bị cấm**.

| Status | Ý nghĩa nghiệp vụ gợi ý | Điều về body |
|---|---|---|
| `204 No Content` | Thành công, không có content để gửi | Kết thúc ngay sau headers; không CL/TE |
| `205 Reset Content` | Thành công và yêu cầu reset góc nhìn | Không tạo content, **phải phân định độ dài 0** |

**Lưu ý:** nhiều browser/UI framework không tự reset một biểu mẫu chỉ vì fetch trả `205`; ứng dụng phải hiện thực hành vi dựa trên giao ước giao diện của mình.

## 14. `304 Not Modified`: cache validation, không phải một JSON rỗng

Client đã lưu representation của sản phẩm với ETag:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Cache-Control: private, max-age=30

{"id":"P-42","price":120000}
```

Khi muốn xác thực lại:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-v7"

```

Nếu selected representation chưa thay đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: private, max-age=30

```

**`304` không có response content.** Bên nhận có representation thích hợp đã lưu có thể dùng lại body của lần `200` trước đó, đồng thời cập nhật metadata cache theo quy tắc. **`304` không phải `302/307` redirect**, không yêu cầu chuyển URI.

### Nếu chưa có bản cache?

Một response `304` **không cung cấp đủ body để vẽ sản phẩm** nếu client/cache không còn representation tương ứng. Hợp đồng phía client phải xử lý tình huống này, thường bằng cách lấy lại representation không điều kiện hoặc dựa vào cache HTTP của trình duyệt đã quản lý.

### `304` có được gửi `Content-Length`?

**Có, nhưng chỉ trong điều kiện chặt chẽ:** nếu server gửi `Content-Length` ở `304`, giá trị phải bằng độ dài content mà `200 OK` tương ứng đã có thể gửi. Nó **không** có nghĩa body của `304` dài từng ấy byte.

Ví dụ hợp lệ về ý nghĩa:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Content-Length: 28

```

Khi đọc response trên, client **kết thúc ngay sau headers**. Nếu nó chờ 28 byte, byte của response kế tiếp có thể bị nhận nhầm là body, dẫn tới desynchronization trên kết nối HTTP/1.1.

## 15. HEAD cũng có thể được gọi có điều kiện

Vì HEAD sử dụng nhiều ngữ nghĩa truy vấn của GET, client có thể gửi conditional headers:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-v7"

```

Nếu precondition phù hợp với việc representation chưa đổi, server có thể trả `304 Not Modified`; response vẫn **không có body**. Nếu thay đổi, server có thể trả `200 OK` với metadata mới và **vẫn không có body vì method là HEAD**.

### Phân biệt `If-None-Match` và `If-Match`

| Điều kiện | Mục đích thường gặp | Kết quả cần biết |
|---|---|---|
| `If-None-Match: "p42-v7"` trên GET/HEAD | Tránh lấy representation nếu chưa đổi | Có thể nhận `304` |
| `If-Match: "p42-v7"` trên PUT/PATCH | Tránh ghi đè khi validator đã đổi | Điều kiện không đạt thường `412 Precondition Failed` |
| `If-Modified-Since` trên GET/HEAD | Xác thực theo thời gian thay đổi | Có thể nhận `304` theo quy tắc |

**ETag không phải timestamp.** Nó là validator của selected representation, có thể là strong hoặc weak. Weak ETag có quy tắc so sánh khác, và một response HEAD không biến ETag thành bảo đảm giữ nguyên tài nguyên giữa các lời gọi sau.

### HEAD có làm thay một GET khi cần nội dung?

Không. HEAD chỉ giúp biết metadata; nếu cần JSON sản phẩm, ứng dụng vẫn phải dùng GET, hoặc dùng representation đã có từ cache. HEAD + GET đôi khi còn **tốn thêm một round trip** so với chỉ GET; chọn HEAD khi câu hỏi thực sự là về metadata.

## 16. Redirect: HEAD không có body ngay cả khi status 3xx

Giả sử:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

Server phản hồi:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v2/products/P-42
Cache-Control: max-age=3600

```

Response này **không có body** vì request là HEAD. `Location` cho biết URI chuyển hướng; nếu client theo redirect, nó phải áp dụng semantics của status và chính sách client.

| Status | Ngữ nghĩa redirect tổng quát | Ghi chú khi request gốc là HEAD |
|---|---|---|
| `301 Moved Permanently` | Chuyển lâu dài | Cách tự theo redirect tùy client; không đòi body |
| `302 Found` | Chuyển tạm thời | Theo quy tắc client/hợp đồng, response HEAD vẫn không body |
| `303 See Other` | Xem tài nguyên khác | HEAD có thể giữ HEAD theo trường hợp được phép; không suy đoán GET body xuất hiện trong chính response redirect |
| `307 Temporary Redirect` | Chuyển tạm, không đổi method khi theo | HEAD được giữ là HEAD |
| `308 Permanent Redirect` | Chuyển lâu dài, không đổi method khi theo | HEAD được giữ là HEAD |
| `304 Not Modified` | **Không phải redirect** | Xác thực cache, không có body |

**Không đồng nhất header `Location` với redirect trong mọi response.** `201 Created` cũng có thể dùng `Location` để chỉ resource mới tạo; status quyết định ngữ nghĩa.

Khi redirect sang origin mới, không gửi credential nhạy cảm tùy tiện. HEAD không gửi content nhưng **vẫn có thể chứa Authorization/Cookie**; bảo vệ thông tin xác thực và kiểm soát CORS nếu gọi từ browser.

## 17. CONNECT thành công: không có body HTTP, nhưng vẫn có byte tiếp theo

Trong HTTP/1.1 truyền thống, một client có thể yêu cầu proxy mở tunnel:

```http
CONNECT example.org:443 HTTP/1.1
Host: example.org:443

```

Proxy chấp nhận:

```http
HTTP/1.1 200 Connection Established

```

Sau dòng trống, kết nối chuyển sang **tunnel**. Byte tiếp theo **không phải body của response HTTP `200`**, mà thuộc luồng giao tiếp được tunnel chuyển tiếp.

Trong response `2xx` thành công cho CONNECT, server **không được gửi `Content-Length` hoặc `Transfer-Encoding`** theo quy tắc HTTP/1.1. Nếu có xuất hiện, client không được để chúng điều khiển cách đọc tunnel.

**Đây là trường hợp đặc biệt:** “không có HTTP response content” **không đồng nghĩa socket không còn byte nào**. Phải biết trạng thái giao thức đã chuyển sang tunnel.

HTTP/2 và HTTP/3 có cơ chế CONNECT trên stream riêng, không được áp dụng máy móc cách đọc TCP tunnel từ HTTP/1.1 sang các phiên bản đó.

## 18. Thứ tự framing trong HTTP/1.1: ngoại lệ phải được xét trước

Một HTTP/1.1 response thông thường có thể dùng `Content-Length`, `Transfer-Encoding: chunked` hoặc trong một số trường hợp **đóng kết nối** để báo kết thúc body. Nhưng parser cần biết request method và status **trước khi** đếm byte.

```mermaid
flowchart TD
    A["HTTP/1.1 parser đọc request method, response status và headers"] --> B{"HEAD hoặc 1xx, 204, 304?"}
    B -- "Có" --> C["Response kết thúc ngay tại dòng trống sau headers"]
    B -- "Không" --> D{"2xx cho CONNECT?"}
    D -- "Có" --> E["Từ đây byte là tunnel, không phải HTTP response content"]
    D -- "Không" --> F{"Có Transfer-Encoding?"}
    F -- "Có" --> G{"Coding cuối là chunked?"}
    G -- "Có" --> H["Đọc đến last chunk + trailer end"]
    G -- "Không: response" --> I["Close-delimited response"]
    F -- "Không" --> J{"Có Content-Length hợp lệ?"}
    J -- "Có" --> K["Đọc đúng N byte"]
    J -- "Không có field" --> L["Response thông thường: close-delimited"]
    J -- "Field sai/mâu thuẫn" --> M["Lỗi framing; không đoán byte"]
```

Lưu ý `205`: status này không được sinh content nhưng **phải báo zero-length đúng cách**, chẳng hạn CL=0. Không được phát nội dung rồi mong client bỏ qua mà vẫn coi response hợp lệ.

### Ví dụ: HEAD có CL nhưng response kế tiếp bắt đầu ngay

Hãy giả sử một HTTP/1.1 connection được dùng cho hai exchanges theo thứ tự và ở phía client đã biết method tương ứng:

```text
Response cho HEAD:
HTTP/1.1 200 OK\r\n
Content-Length: 28\r\n
\r\n

Response cho GET tiếp theo:
HTTP/1.1 200 OK\r\n
Content-Length: 5\r\n
\r\n
hello
```

Đây là **ký hiệu escape** giúp nhìn ranh giới, không phải một đoạn raw packet capture đúng nguyên văn. Parser HEAD phải **dừng ngay sau dòng trống**, không được đọc 28 byte của response GET tiếp theo. Sau đó parser GET mới đọc 5 byte `hello`.

Nếu parser cố đọc 28 byte theo CL của HEAD, nó có thể nuốt mất status line/headers của response kế và làm **lệch hàng đợi request–response** trên connection. Trong hệ thống thật, dùng HTTP client/server parser chuẩn thay vì tự viết một vòng đọc dựa vào CL duy nhất.

## 19. HTTP/2 và HTTP/3: không có content thì stream vẫn có kết thúc rõ

HTTP/2 và HTTP/3 giữ nguyên ngữ nghĩa `HEAD`, `204`, `205`, `304`, cache và validators, nhưng sử dụng **frame/stream framing** thay vì văn bản request/status line và chunked.

| Câu hỏi | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Thể hiện method/status | Request/status line văn bản | Pseudo-headers như `:method`, `:status` | Pseudo-headers tương tự |
| Truyền content | Byte stream với CL/TE/close theo quy tắc | DATA frames trên HTTP/2 stream | DATA frames trong QUIC request stream |
| Response HEAD không body | Kết thúc ở headers | HEADERS có tín hiệu `END_STREAM` phù hợp | Header section rồi QUIC stream kết thúc hợp lệ |
| `Content-Length` của HEAD có thể mô tả GET? | Có | Có | Có |
| Có dùng `Transfer-Encoding: chunked`? | Có cho message thích hợp, **không** để sinh body HEAD | **Không** | **Không** |
| Đóng toàn bộ connection để biết HEAD xong? | **Không**, headers xác định xong | **Không** | **Không** |

Sơ đồ HEAD HTTP/2:

```mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS :method=HEAD, :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-length=28, etag="p42-v7", END_STREAM
    Note over C: Không có DATA; response đã hoàn tất
    Note over C,S: TCP connection có thể tiếp tục phục vụ stream khác
```

**`END_STREAM` của HTTP/2 không phải đóng TCP connection.** Một connection có thể chứa nhiều stream đồng thời; HEAD kết thúc một stream còn các stream khác tiếp tục chạy.

HTTP/3 sử dụng QUIC stream với các HTTP/3 frames và kết thúc stream hợp lệ, **không phát chunk size `0` của HTTP/1.1**. Khi stream bị reset hoặc connection lỗi, client phải phân biệt kết thúc hợp lệ với thất bại; không lấy việc thiếu DATA làm lỗi nếu method/status vốn không có content.

### Metadata CL trên H2/H3

`Content-Length` có thể xuất hiện trên H2/H3 và phải tuân thủ ngữ nghĩa riêng của method/status. Với HEAD, giá trị có thể mô tả GET hypothetical, **không phải một yêu cầu DATA frame chứa N byte**.

## 20. HEAD và HTTP cache: cập nhật metadata không đồng nghĩa tải body mới

Một HTTP cache có thể có bản GET đã lưu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-v7"
Cache-Control: private, max-age=30
Content-Length: 28

{"id":"P-42","price":120000}
```

HEAD tới cùng selected representation có thể nhận metadata mới, ví dụ:

```http
HTTP/1.1 200 OK
ETag: "p42-v7"
Cache-Control: private, max-age=60
Content-Length: 28

```

Theo các điều kiện của HTTP caching, một cache có thể **sử dụng response HEAD để cập nhật metadata của stored GET response**, hoặc đánh dấu bản lưu cần xác thực lại khi validator/độ dài không còn phù hợp. Nhưng **HEAD không cung cấp body mới** để thay thế bytes của GET.

### Tại sao HEAD đôi khi hữu ích?

- Kiểm tra validator của file/resource mà không tải toàn bộ nội dung.
- Kiểm tra media type hoặc gợi ý kích thước trước khi quyết định tải.
- Lấy metadata gần nhất trong một số quy trình cache đồng bộ.
- Kiểm tra `Last-Modified`/`ETag` để quyết định có cần GET lại hay không.

### Vì sao không nên gọi HEAD trước mọi GET?

1. Có thể tăng số round trips: HEAD rồi GET.
2. HEAD có thể không gửi `Content-Length`/ETag vì server chưa biết.
3. Resource có thể thay đổi giữa HEAD và GET.
4. Cache/browser có thể đã tối ưu GET bằng cache freshness hoặc conditional GET.
5. Server có thể có middleware khác nhau hoặc chính sách `405`; client phải tôn trọng hợp đồng.

**HEAD không thay thế `If-None-Match` với GET khi mục tiêu là “lấy body nếu đã đổi”.** Conditional GET thường diễn tả mục tiêu đó trực tiếp: nhận `304` nếu chưa đổi, hoặc `200` với representation mới nếu đã đổi.

## 21. HEAD để kiểm tra kích thước file: biết khi nào con số đáng tin

Một ví dụ tải file:

```http
HEAD /v1/files/F-42/download HTTP/1.1
Host: api.shop.example
Accept: application/pdf

```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 1048576
Accept-Ranges: bytes
ETag: "report-f42-v3"
Cache-Control: private, no-cache

```

`1048576` là **số byte** content mà GET tương ứng đã có thể gửi, theo biến thể được chọn. Không có dữ liệu PDF nào được tải trong response HEAD này.

### Dùng metadata vào việc gì?

- Hiển thị **ước lượng kích thước tải xuống**, nếu header có mặt và đáng tin trong ngữ cảnh.
- Quyết định có tải ở mạng di động hay chờ Wi-Fi.
- Lưu ETag để phối hợp với conditional GET hoặc tải range.
- Kiểm tra `Accept-Ranges` như thông tin về hỗ trợ range, **không phải lời hứa rằng mọi Range sẽ thành công**.

### Những giả định không hợp lệ

| Giả định | Vì sao không chắc đúng |
|---|---|
| “HEAD không có Content-Length nghĩa là file có 0 byte.” | Server có thể không biết trước hoặc bỏ field |
| “Content-Length của HEAD bằng file size gốc trên đĩa.” | Representation có thể được transform/nén hoặc server chọn biến thể |
| “HEAD trả 1 MiB thì GET sau đó chắc đúng 1 MiB.” | Resource có thể đổi hoặc content negotiation khác |
| “HEAD có Accept-Ranges thì GET Range chắc luôn trả 206.” | Có thể bị từ chối/không áp dụng theo điều kiện cụ thể |
| “Gửi Range cùng HEAD sẽ cho 100 byte đầu.” | Range được đánh giá cho **GET**; server phải bỏ qua Range trên method khác theo quy tắc |

Khi thực sự cần resume download, kiểm tra status `206 Partial Content`, `Content-Range`, validator và bytes thực nhận; đừng dùng HEAD đơn lẻ làm bằng chứng tải đã hoàn chỉnh.

## 22. CORS và quyền đọc headers trong browser

Một trang web gọi API khác origin bằng `fetch({method:"HEAD"})` vẫn chịu các quy tắc **CORS**, authentication và quyền truy cập. HEAD nằm trong nhóm method CORS-safelisted, nhưng **custom request headers** hoặc điều kiện khác vẫn có thể dẫn tới preflight.

Về khả năng đọc response metadata, hãy phân biệt:

- **Headers trên Network panel:** trình duyệt có thể hiển thị headers đã nhận.
- **Headers mà JavaScript được phép đọc:** chịu giới hạn CORS đối với response cross-origin.
- **Headers CORS-safelisted:** một số headers như `Content-Type`, `Content-Length`, `Cache-Control` thường được phép truy cập theo quy tắc.
- **ETag:** thường cần server xuất `Access-Control-Expose-Headers: ETag` để JavaScript cross-origin có thể đọc nó; với credential còn có những điều kiện CORS riêng.

**Không thay CORS bằng việc dùng HEAD.** HEAD không có response content nhưng URL, credential, headers và status vẫn được bảo vệ theo origin policy và hợp đồng API.

## 23. JavaScript: kiểm tra metadata bằng HEAD mà không gọi `response.json()`

Trong browser:

```javascript
async function inspectProductMetadata() {
  const response = await fetch("/v1/products/P-42", {
    method: "HEAD",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    // Ví dụ HEAD 404 cũng không có JSON error body để đọc.
    throw new Error("HEAD thất bại: HTTP " + response.status);
  }

  const result = {
    status: response.status,
    contentType: response.headers.get("Content-Type"),
    contentLength: response.headers.get("Content-Length"),
    etag: response.headers.get("ETag"),
    lastModified: response.headers.get("Last-Modified"),
    cacheControl: response.headers.get("Cache-Control")
  };

  console.log(result);
  return result;
}
```

**Lưu ý:**

1. `response.headers.get(...)` có thể trả `null` khi field không có hoặc không được CORS expose. `null` không có nghĩa kích thước 0.
2. `Content-Length` được đọc ra dưới dạng **chuỗi**, không phải số; khi chuyển đổi cần kiểm tra định dạng/giới hạn. Với kích thước lớn, tránh mất chính xác khi ép thẳng thành `Number`.
3. HEAD không có body; **không gọi `await response.json()`**. Phép parse thường lỗi vì body rỗng.
4. `fetch()` không tự reject chỉ vì response `404`/`500`; cần kiểm tra status. Lỗi DNS/TLS/kết nối lại có thể khiến Promise reject trước khi có `Response`.
5. Browser có thể tự xử lý redirect và cache; một lời gọi `fetch` không nhất thiết tương ứng một HTTP message duy nhất trên mạng.

### Bẫy với các response không có content khi dùng JSON client chung

Một helper API đôi khi được viết như sau:

```javascript
async function badRequest(url) {
  const response = await fetch(url);
  return await response.json(); // Có thể lỗi với 204/205 hoặc body rỗng
}
```

Thay bằng việc đọc **status và method trước**, rồi mới quyết định parse:

```javascript
async function readJsonWhenPresent(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const response = await fetch(url, options);

  if (method === "HEAD") {
    if (!response.ok) throw new Error("HTTP " + response.status);
    return { status: response.status, headers: response.headers };
  }
  if (response.status === 204 || response.status === 205) {
    return null; // Thành công theo API nhưng không có content
  }
  if (response.status === 304) {
    return { notModified: true }; // Cần có cached representation riêng
  }
  if (!response.ok) throw new Error("HTTP " + response.status);

  const type = response.headers.get("Content-Type") || "";
  if (!type.includes("application/json")) {
    throw new Error("Response không phải JSON theo hợp đồng");
  }
  return await response.json();
}
```

Code trên chỉ là **mẫu phân nhánh**, không phải client production toàn diện: `304` thường đã được browser HTTP cache xử lý ở tầng dưới; ứng dụng cần đúng hợp đồng lưu representation, authentication, error schema và timeout. Đừng tự biến `304` thành một object thay thế dữ liệu mà không có cache đi kèm.

## 24. Java HttpClient: gửi HEAD và đọc headers mà không tải body

Java 11+ dùng `java.net.http.HttpClient`, có thể tạo HEAD request bằng `method("HEAD", BodyPublishers.noBody())`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HeadMetadataClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest head = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8092/product"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .method("HEAD", HttpRequest.BodyPublishers.noBody())
            .build();

        HttpResponse<Void> response = client.send(
            head, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Content-Length: " +
            response.headers().firstValue("Content-Length").orElse("(none)"));
        System.out.println("ETag: " +
            response.headers().firstValue("ETag").orElse("(none)"));
        // Không có JSON body trong response HEAD để deserialize.
    }
}
```

Ở đây, `BodyHandlers.discarding()` thể hiện rõ chương trình chỉ cần metadata. Trên HTTP stack chuẩn, status/headers được đọc đúng ngữ nghĩa HEAD mà không cố tiêu thụ content theo CL giả định.

**Không được ép `Content-Length: 0` cho HEAD bằng code client.** Đó là field **response metadata** do server xác định; trong request HEAD thông thường không có request content.

### So sánh bằng GET trong Java

```java
HttpRequest get = HttpRequest.newBuilder()
    .uri(URI.create("http://127.0.0.1:8092/product"))
    .GET()
    .build();

HttpResponse<String> getResponse = client.send(
    get, HttpResponse.BodyHandlers.ofString());

System.out.println(getResponse.statusCode());
System.out.println(getResponse.body());
```

Đây là mảnh code đặt **trong cùng phạm vi đã có biến `client`**. GET có thể mang JSON body, còn HEAD không. Khi thấy `404`/`500`, Java HttpClient thường vẫn trả `HttpResponse` chứa status; sự cố mạng/DNS/TLS/timeout có thể ném exception.

## 25. Java loopback server: so sánh HEAD và GET trên cùng URI

Để kiểm nghiệm bằng HTTP/1.1 mà không dùng endpoint bên ngoài, ví dụ Java sau chỉ lắng nghe `127.0.0.1:8092`, trả cùng metadata cho GET/HEAD và **chỉ ghi JSON bytes khi method là GET**.

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class HeadGetDemoServer {
    public static void main(String[] args) throws Exception {
        byte[] json = "{\"id\":\"P-42\",\"price\":120000}"
            .getBytes(StandardCharsets.UTF_8);

        try (ServerSocket server = new ServerSocket(
                8092, 20, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("http://127.0.0.1:8092/product");
            while (true) { // Dừng bằng Ctrl+C tại môi trường thử nghiệm
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(5000);
                    BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                            socket.getInputStream(), StandardCharsets.US_ASCII));

                    String requestLine = reader.readLine();
                    if (requestLine == null) continue;

                    String headerLine;
                    int headerLines = 0;
                    while ((headerLine = reader.readLine()) != null &&
                            !headerLine.isEmpty()) {
                        if (++headerLines > 100) {
                            throw new IllegalStateException("Headers quá nhiều");
                        }
                    }
                    if (headerLine == null) continue;

                    boolean head = requestLine.startsWith("HEAD /product ");
                    boolean get = requestLine.startsWith("GET /product ");
                    OutputStream out = socket.getOutputStream();

                    if (!head && !get) {
                        out.write(("HTTP/1.1 405 Method Not Allowed\r\n" +
                            "Allow: GET, HEAD\r\n" +
                            "Content-Length: 0\r\n" +
                            "Connection: close\r\n\r\n")
                            .getBytes(StandardCharsets.US_ASCII));
                        out.flush();
                        continue;
                    }

                    String headers =
                        "HTTP/1.1 200 OK\r\n" +
                        "Content-Type: application/json; charset=utf-8\r\n" +
                        "Content-Length: " + json.length + "\r\n" +
                        "ETag: \"p42-v7\"\r\n" +
                        "Cache-Control: no-store\r\n" +
                        "Connection: close\r\n" +
                        "\r\n";
                    out.write(headers.getBytes(StandardCharsets.US_ASCII));
                    if (get) out.write(json); // HEAD tuyệt đối không ghi body
                    out.flush();
                }
            }
        }
    }
}
```

**Ví dụ chỉ phục vụ mục tiêu học**, không phải HTTP server production: parser request line/header được giản lược, không có authentication, request body handling, concurrency, TLS, limits đầy đủ hoặc shutdown mềm. Server đóng mỗi connection ngay sau response để đơn giản việc quan sát; **điều đó không thay đổi quy tắc HEAD không có content**.

### Điều cần quan sát

- GET `/product` trả body JSON **28 byte**, vì array `json` dài đúng 28 byte UTF-8.
- HEAD `/product` trả `Content-Length: 28` nhưng **không phát 28 byte body**.
- Header `Connection: close` có ở cả GET và HEAD; không vì thế mà HEAD phải chờ EOF để hiểu ranh giới body.
- Method khác trả `405` và `Content-Length: 0`; đây không phải response của HEAD và không thuộc nhóm bắt buộc không có content theo status.

## 26. Thực hành với curl: nhìn status, headers và body

Lưu server thành `HeadGetDemoServer.java`, biên dịch/chạy bằng JDK trong **môi trường test riêng**:

```bash
javac HeadGetDemoServer.java
java HeadGetDemoServer
```

Sau đó mở một terminal khác:

```bash
# HEAD: chỉ lấy headers
curl --http1.1 -I http://127.0.0.1:8092/product

# GET: headers kèm JSON body
curl --http1.1 -i http://127.0.0.1:8092/product

# Xem trao đổi và kết nối ở mức verbose
curl --http1.1 -v -I http://127.0.0.1:8092/product
```

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Khi muốn đúng curl binary, dùng:

```powershell
curl.exe --http1.1 -I http://127.0.0.1:8092/product
curl.exe --http1.1 -i http://127.0.0.1:8092/product
```

### Vì sao dùng `-I` thay vì `-X HEAD`?

`curl -I`/`--head` **chọn hành vi HEAD của curl**, bao gồm việc biết response không có content. Còn `-X HEAD` chỉ ép tên method; nó không nhất thiết kích hoạt toàn bộ hành vi tương ứng của công cụ và có thể khiến việc xử lý response bất tiện. Khi học HEAD, **dùng `-I`**.

### Đừng tin số byte hiển thị trong terminal là body length

Với GET, output `curl -i` gồm **response headers + body**; số byte in ra màn hình không chỉ là content. Với HEAD, terminal hiển thị header và **không có JSON**. Với `Content-Encoding: gzip` hoặc HTTP/2–3, cách công cụ hiển thị nội dung có thể đã qua decoding.

Domain `api.shop.example` trong các ví dụ lý thuyết chỉ là tên tài liệu, không phải server thật; localhost ở mục này được chọn để thực hành an toàn. Không đưa secret/token vào log `curl -v`.

## 27. Những lỗi lập trình phổ biến và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Với HEAD, đọc body theo `Content-Length: N` | Chờ vô hạn hoặc ăn nhầm response tiếp theo | HEAD kết thúc tại headers |
| HEAD không có CL thì coi file 0 byte | Ước lượng sai, cấp phát sai | Xem CL là metadata tùy chọn |
| HEAD có CL=0 vì “HEAD body rỗng” | Có thể báo sai kích thước GET tương ứng | Chỉ gửi CL khớp hypothetical GET |
| `204` đi kèm `Content-Length: 0` | Vi phạm quy tắc HTTP | Không gửi CL/TE trong `204` |
| `204` đi kèm JSON `{}` | Gửi content nơi bị cấm | Chỉ gửi status và metadata thích hợp |
| `205` không chỉ rõ zero-length nhưng giữ H1 connection mở | Parser có thể chờ kết thúc sai | Dùng CL=0, chunked zero hoặc close hợp lệ |
| `304` được parse như JSON rỗng | Lỗi parse, mất dữ liệu đã cache | Tái sử dụng representation tương ứng |
| `304 Content-Length: N` bị hiểu là N byte body | Desynchronization trên HTTP/1.1 | Kết thúc tại headers |
| HEAD trả `404` nhưng client vẫn cố đọc error JSON | Parse lỗi hoặc giao diện treo | Dựa trên status/metadata, không parse body |
| Cache HEAD metadata nhưng thay body GET bằng empty | Làm mất stored representation | Theo HTTP cache rules, không tạo body giả |
| So sánh CL giữa biến thể gzip và không gzip | Báo sai mismatch | So sánh đúng `Accept-Encoding` và `Vary` |
| Dùng HEAD để tải dải byte đầu | Không có byte content để tải | Dùng GET + Range đúng hợp đồng |
| Dùng HEAD như lệnh không cần authentication | Rò metadata của resource | Phân quyền/scope như resource yêu cầu |
| Nhận `200 OK` rồi coi giao dịch nghiệp vụ hoàn tất | Sai tầng ngữ nghĩa | Kiểm tra business status/contract khi cần |
| Xử lý HTTP/2 HEAD như H1 chunked | Đọc sai frame/stream | Để HTTP/2 stack dùng `END_STREAM` |

## 28. Tình huống chẩn đoán thực tế

### Tình huống A — HEAD báo 2 MiB, GET tải 2,2 MiB

**Câu hỏi:** server chắc chắn vi phạm HTTP?

**Không thể kết luận ngay.** Resource có thể thay đổi giữa hai lần, hoặc GET dùng `Accept-Encoding`/`Accept-Language` khác, có `Vary`, hoặc middleware biến đổi representation. Hãy kiểm tra thời điểm, ETag, Content-Encoding, selected representation và kích thước bytes thực.

### Tình huống B — HEAD 200 có Content-Type nhưng client `json()` lỗi

**Nguyên nhân:** HEAD không có body. `Content-Type: application/json` là metadata cho GET hypothetical; nó không khiến response HEAD có JSON để parse. Hãy đọc headers.

### Tình huống C — POST trả 204 nhưng browser báo unexpected end of JSON

**Nguyên nhân:** client helper luôn gọi `response.json()`. Với `204` không có content, hãy xử lý status thành công theo hợp đồng mà không parse body.

### Tình huống D — GET có If-None-Match trả 304

**Câu hỏi:** có nên gọi API tiếp vì nhận “không có dữ liệu”?

**Chỉ khi không có bản cache phù hợp.** `304` thường có nghĩa representation đã lưu còn dùng được. Nếu ứng dụng tự quản lý cache và không có body cũ, cần chiến lược khôi phục, không xem `304` là JSON empty.

### Tình huống E — HEAD trả Content-Length 28 rồi server giữ kết nối

**Câu hỏi:** có cần đợi đủ 28 byte hay EOF?

**Không.** Response HEAD hoàn tất ngay sau headers. Kết nối có thể tái sử dụng để thực hiện HTTP exchange tiếp theo.

### Tình huống F — 205 Reset Content trả status nhưng UI không reset form

**Nguyên nhân có thể:** ứng dụng không thực hiện hành vi reset theo contract. Status `205` có ý nghĩa yêu cầu reset view; browser JavaScript không nhất thiết tự reset bất kỳ state component nào.

### Tình huống G — HEAD 404 không có error body, nhưng GET 404 có JSON lỗi

**Đây có thể là hành vi đúng**: response HEAD luôn không body, còn GET error response có thể mang representation mô tả lỗi. Client vẫn cần hiểu status `404` ở cả hai trường hợp.

### Tình huống H — 304 gửi `Content-Length: 28`, parser đợi 28 byte

**Lỗi ở parser** nếu nó áp dụng CL trước ngoại lệ status. 304 kết thúc tại headers dù CL có thể mô tả hypothetical `200`; byte kế tiếp không thuộc body 304.

### Tình huống I — HEAD cross-origin đọc được Content-Type nhưng ETag là null

**Có thể do CORS expose headers**, không phải ETag chắc chắn không tồn tại trên mạng. Kiểm tra `Access-Control-Expose-Headers`, credentials và response policy.

### Tình huống J — một request HEAD gửi Range

**Không dùng HEAD để lấy byte range.** Range được đánh giá cho GET; server phải bỏ qua Range trên các method khác theo ngữ nghĩa HTTP. Để nhận body một dải, dùng GET có `Range` và kiểm tra status/Content-Range.

## 29. Bài tập tự kiểm tra và đáp án gợi ý

### Bài 1 — status và body

Server trả `HTTP/1.1 200 OK` cho HEAD kèm `Content-Length: 120`. Client phải đọc bao nhiêu byte body?

**Đáp án:** **0 byte**. CL (nếu hợp lệ) mô tả kích thước content của GET tương ứng.

### Bài 2 — HEAD không có CL

Server trả HEAD 200, `Content-Type: application/pdf`, không có Content-Length. File có 0 byte?

**Đáp án:** **Không biết kích thước** từ response này; không có CL không đồng nghĩa kích thước 0.

### Bài 3 — 204

Server trả `204 No Content` với `Content-Length: 0`. Có phải cách tốt nhất để diễn đạt body rỗng?

**Đáp án:** **Không.** `204` không được gửi CL; response kết thúc ở headers.

### Bài 4 — 205

Server trả `205 Reset Content` và `Content-Length: 0`. Nó có được phát `{}` tiếp theo không?

**Đáp án:** **Không.** `205` không được tạo content; CL=0 là một cách biểu thị body length bằng 0.

### Bài 5 — 304

GET có `If-None-Match` nhận `304 Not Modified`. JSON mới sẽ tới sau headers?

**Đáp án:** **Không.** Dùng representation đã cache phù hợp; 304 không có body.

### Bài 6 — 304 có CL

`304` chứa `Content-Length: 28`. Client cần đợi 28 byte?

**Đáp án:** **Không.** CL chỉ có thể mô tả hypothetical 200 content length theo điều kiện chuẩn, không phải body 304.

### Bài 7 — 100 Continue

Một request POST nhận `100 Continue`, rồi cuối cùng `201 Created`. Có bao nhiêu response?

**Đáp án:** Có response thông tin tạm `100` và response cuối `201` trong cùng exchange; `100` không có body.

### Bài 8 — GET rỗng

`GET 200` với `Content-Length: 0` có giống `204 No Content` về status semantics không?

**Đáp án:** Không. GET 200 body 0 byte và 204 là hai status khác nhau, dù không có byte content trong hai ví dụ.

### Bài 9 — lỗi HEAD

HEAD nhận `404 Not Found`. JavaScript có nên gọi `response.json()` để lấy lỗi không?

**Đáp án:** Không. Response HEAD không có content ngay cả khi status 4xx; đọc status/headers.

### Bài 10 — content encoding

HEAD có `Content-Encoding: gzip` và `Content-Length: 100`. Một GET tương ứng sẽ trả JSON text giải nén dài 500 byte. CL HEAD có sai không?

**Đáp án:** Không nhất thiết. Nếu 100 là số byte **content đã gzip** mà GET tương ứng sẽ gửi, đó có thể là metadata hợp lệ.

### Bài 11 — cache

HEAD nhận ETag mới, client hiện có body GET cũ. HEAD đã cung cấp đủ bytes để thay body bằng bản mới?

**Đáp án:** Không. HEAD chỉ cung cấp metadata; cache phải cập nhật/đánh dấu lại trạng thái theo quy tắc, và GET mới cung cấp representation khi cần.

### Bài 12 — H2

HEAD HTTP/2 có `content-length: 120`, HEADERS kết thúc stream, không có DATA. Đây có phải response thiếu 120 byte?

**Đáp án:** Không. HEAD không truyền body; CL có thể mô tả GET tương ứng.

### Bài 13 — CONNECT

Sau response `200 Connection Established` của CONNECT H1, byte tiếp theo có phải JSON body response không?

**Đáp án:** Không. Đó là dữ liệu tunnel.

### Bài 14 — redirect

HEAD nhận `308 Permanent Redirect` với `Location`. Response có thể có JSON body để client parse không?

**Đáp án:** Không. Vì method là HEAD, response redirect cũng không có content. Client có thể theo URI mới theo chính sách redirect.

### Bài 15 — byte UTF-8

HEAD có CL=34; GET tương ứng trả `{"id":"P-42","name":"Sổ tay A5"}` ở UTF-8. Điều đó có khớp không?

**Đáp án:** Có nếu body GET đúng chuỗi compact này, không thêm newline/biến đổi/nén. Chuỗi có 34 byte UTF-8.

### Bài 16 — Range với HEAD

Client gửi HEAD với `Range: bytes=0-99` để “lấy 100 byte đầu”. Cách dùng đúng là gì?

**Đáp án:** Dùng GET + Range theo hợp đồng và kiểm tra `206 Partial Content`/`Content-Range`; HEAD không cung cấp body range.

### Bài 17 — không có response

Java HttpClient gọi HEAD nhưng DNS/TLS thất bại trước khi nhận headers. Status có phải `500` không?

**Đáp án:** Không. Đây có thể là lỗi truyền tải **chưa có HTTP response**, không tự gán status 500.

## 30. Checklist đọc metadata HEAD và response không có content

1. **Request method:** đây là HEAD, GET, POST hay CONNECT? Response của HEAD luôn không có body.
2. **Status code:** có thuộc `1xx`, `204`, `304` hoặc `205` không? Có phải CONNECT 2xx không?
3. **Framing:** đã xét ngoại lệ method/status **trước** `Content-Length`, `Transfer-Encoding` và connection close chưa?
4. **Content-Length HEAD:** nếu có, đó là kích thước GET hypothetical **theo byte**, không phải bytes response HEAD.
5. **Content-Length vắng mặt:** có tránh suy ra file/body kích thước 0 không?
6. **204 vs 205:** 204 không CL/TE, 205 cần biểu thị zero-length bằng cách hợp lệ.
7. **304:** có selected representation lưu sẵn để sử dụng không? Có tránh parse JSON body 304 không?
8. **Status 4xx/5xx với HEAD:** có dùng status/headers thay vì chờ JSON error body không?
9. **Metadata:** Content-Type, Content-Encoding, ETag, Last-Modified, Cache-Control, Vary, Date, Accept-Ranges đã được đọc đúng ngữ nghĩa chưa?
10. **Negotiation:** HEAD và GET có dùng cùng Accept/Accept-Language/Accept-Encoding, cookies và authorization không?
11. **Biến động resource:** có cần validator để giữ nhất quán giữa HEAD và GET không?
12. **Cache:** HEAD metadata có được dùng theo caching rules, không thay body GET bằng empty không?
13. **Redirect:** HEAD tự theo Location có làm thay đổi URI/origin không? Có bảo vệ credential không?
14. **CORS:** browser JavaScript có được phép đọc ETag hoặc header custom qua expose headers không?
15. **HTTP version:** H1 kết thúc ở headers; H2/H3 có kết thúc stream mà không gửi DATA không?
16. **Client code:** có tránh `json()` khi HEAD/204/205/304 và xử lý `response.ok`/status đúng không?
17. **Quan sát:** đã so sánh `curl -I` với GET, đọc đúng headers và không suy body từ màn hình hiển thị chưa?
18. **Truyền tải:** lỗi DNS/TLS/timeout khác response HTTP `404/500/504` ở đâu?

**Điểm cần ghi nhớ:** **HEAD cung cấp metadata của một GET tương ứng mà không truyền response content**. Trường `Content-Length` trong HEAD (khi có và hợp lệ) mô tả số byte **GET có thể đã gửi**, không phải byte sẽ xuất hiện sau headers của HEAD. Ngoài HEAD, response `1xx`, `204`, `304` và CONNECT thành công có quy tắc không-body/tunnel đặc biệt; `205` không tạo content nhưng phải báo **zero-length** đúng cách. Hãy đọc **method và status trước khi đọc framing**, phân biệt representation metadata với body thực, và sử dụng HTTP client chuẩn để tránh parse sai JSON, làm hỏng cache hoặc nuốt nhầm bytes của message kế tiếp.
