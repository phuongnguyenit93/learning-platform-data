# OPTIONS và Allow: tìm hiểu lựa chọn giao tiếp với tài nguyên

**`OPTIONS` là phương thức HTTP dùng để yêu cầu thông tin về những lựa chọn giao tiếp đang có với tài nguyên đích hoặc với server nói chung.** Header phản hồi **`Allow`** cho biết tập phương thức HTTP hiện được tài nguyên hỗ trợ. Kết hợp hai cơ chế này, client có thể tìm hiểu một phần khả năng giao tiếp trước khi quyết định dùng GET, POST, PUT, PATCH hay DELETE.

Tuy nhiên, **OPTIONS không phải lệnh yêu cầu server thực hiện một thao tác nghiệp vụ**, và **Allow không cấp quyền cho người gọi**. Nếu response ghi `Allow: GET, HEAD, OPTIONS, PATCH`, điều đó không chứng minh client hiện tại được phép sửa tài nguyên bằng PATCH. Quyền thực tế vẫn phụ thuộc authentication, authorization, trạng thái tài nguyên và hợp đồng API. Header Allow cũng không có nghĩa mỗi method luôn thành công với mọi request body.

Bài thuộc chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Ta đặt OPTIONS và Allow trong toàn bộ hành trình HTTP request-response: URI, method, request/response header, status code, body, HTTP/1.1–HTTP/3, kết nối, cache, redirect, content negotiation và lỗi truyền tải. Một trường hợp đặc biệt cần phân biệt rõ là **CORS preflight**, vốn dùng OPTIONS nhưng giải quyết một câu hỏi khác.

Sau bài học, bạn có thể:

- Phân biệt **`OPTIONS /resource`** để hỏi về một tài nguyên và **`OPTIONS *`** để hỏi về server nói chung.
- Giải thích `Allow`, trường hợp bắt buộc đi kèm **`405 Method Not Allowed`**, và khác biệt với `501 Not Implemented`.
- Hiểu vì sao **method được công bố là hỗ trợ** không đồng nghĩa **caller có quyền sử dụng** hoặc endpoint chấp nhận bất kỳ định dạng dữ liệu nào.
- Đọc `Accept-Patch` và các metadata bổ sung về lựa chọn giao tiếp.
- Phân biệt **OPTIONS thông thường** với **OPTIONS trong CORS preflight**, nhất là `Access-Control-Allow-Methods` và `Access-Control-Max-Age`.
- Gửi request với cURL/Java HttpClient, đọc status và headers, và chẩn đoán lỗi do proxy, redirect, xác thực hoặc kết nối.

## 1. OPTIONS hỏi về những lựa chọn giao tiếp nào?

Một request HTTP thường dùng method để yêu cầu một hành động: GET để đọc representation, PUT để thiết lập trạng thái tại URI, PATCH để áp dụng thay đổi, DELETE để gỡ quan hệ với chức năng hiện tại của tài nguyên. **OPTIONS khác những phương thức ấy**: nó hỏi server về cách client *có thể* giao tiếp, thay vì yêu cầu đọc hay sửa chính tài nguyên.

Ví dụ tài nguyên:

```text
https://api.example.com/profiles/u42
```

Một client có thể hỏi:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

```

Server có thể đáp:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

Kết quả cho ta biết hai lớp thông tin:

1. **`Allow`**: tài nguyên đích công bố các method `GET`, `HEAD`, `OPTIONS` và `PATCH` là những method hiện được hỗ trợ.
2. **`Accept-Patch`**: nếu dùng PATCH, server công bố hai **media type của patch document** có thể được chấp nhận: JSON Patch và JSON Merge Patch.

**`204 No Content`** là một kết quả thành công phù hợp khi server chỉ cần trả metadata qua response headers. Nó không chứa response body.

Không phải server nào cũng trả `Allow` hoặc `Accept-Patch` cho mỗi OPTIONS. Thông tin về các lựa chọn có thể được cung cấp trong header khác hoặc một representation ở response `200 OK`. Vì thế OPTIONS không bảo đảm sẽ tự khám phá được **toàn bộ** hợp đồng của mọi API.

### Quan hệ giữa URL, method và header

| Phần của request-response | Vai trò khi hỏi OPTIONS |
|---|---|
| Scheme, host và port | Chỉ origin/server cần hỏi |
| Path/query của request target | Chọn tài nguyên cần hỏi khi dùng dạng tài nguyên cụ thể |
| Method `OPTIONS` | Yêu cầu thông tin lựa chọn giao tiếp |
| Request `Accept` | Nếu server có response content, client có thể nêu kiểu representation mong muốn |
| Response status | Cho biết request OPTIONS có được xử lý hay gặp lỗi |
| Response `Allow` | Liệt kê những HTTP method hiện được tài nguyên hỗ trợ |
| Response `Accept-Patch` | Liệt kê các media type PATCH được chấp nhận nếu server công bố |
| Response body | Có thể vắng mặt, hoặc chứa mô tả khả năng theo định dạng của ứng dụng |

Phương thức được công bố cho một URI có thể thay đổi theo thời gian, cấu hình hoặc trạng thái của tài nguyên. **Không lưu cứng kết quả Allow như một quyền vĩnh viễn.**

## 2. Hai dạng request target: OPTIONS /path và OPTIONS *

HTTP phân biệt hai câu hỏi mà OPTIONS có thể đặt ra.

### 2.1. OPTIONS với URI tài nguyên cụ thể

```http
OPTIONS /reports/42 HTTP/1.1
Host: api.example.com

```

Request này hỏi về lựa chọn giao tiếp đối với **tài nguyên được xác định bởi `/reports/42`**. Server có thể công bố:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS

```

Điều này **không có nghĩa server chỉ hỗ trợ ba method trên mọi endpoint**. Một tài nguyên khác như `/reports` có thể hỗ trợ POST, hoặc `/reports/42` có thể thay đổi tập method theo chính sách.

### 2.2. OPTIONS với request target dấu sao (*)

HTTP/1.1 còn định nghĩa dạng:

```http
OPTIONS * HTTP/1.1
Host: api.example.com

```

Dấu `*` ở đây là **request target đặc biệt**, biểu đạt câu hỏi về server nói chung, không phải đường dẫn `/*` và cũng không có nghĩa “quét tất cả tài nguyên”. Theo RFC 9110, dạng này hữu ích để thăm dò khả năng giao tiếp của server, đôi khi giống phép kiểm tra giao thức không gây tác dụng nghiệp vụ.

Một server có thể đáp:

```http
HTTP/1.1 204 No Content

```

Việc server trả thành công **không chứng minh mọi URI đều hỗ trợ DELETE, PUT hay PATCH**. Tập method của một endpoint cụ thể còn phụ thuộc vào resource. Một số proxy/gateway không chuyển tiếp hoặc không hỗ trợ tốt dạng `OPTIONS *`; khi tích hợp, cần kiểm tra hệ thống đích.

| Câu hỏi | Request target | Độ rộng thông tin |
|---|---|---|
| “Endpoint hồ sơ hỗ trợ method nào?” | `OPTIONS /profiles/u42` | Gắn với tài nguyên cụ thể |
| “Server có thể xử lý một yêu cầu OPTIONS tổng quát không?” | `OPTIONS *` | Gắn với server nói chung |
| “Mọi URI của server hỗ trợ method nào?” | Không có request OPTIONS chuẩn tự liệt kê mọi URI | Cần API docs hoặc hợp đồng discovery riêng |

Trong HTTP/2 và HTTP/3, method và request target được diễn đạt bằng pseudo-header, ví dụ `:method = OPTIONS` và `:path = /reports/42`; dạng asterisk dùng `:path = *` khi được hỗ trợ. **Ngữ nghĩa của OPTIONS không thay đổi theo phiên bản HTTP.**

## 3. Header Allow: danh sách method được tài nguyên hỗ trợ

**`Allow` là response header liệt kê tập phương thức hiện được tài nguyên đích hỗ trợ.** Cú pháp cơ bản là một danh sách method token, phân tách bằng dấu phẩy:

```http
Allow: GET, HEAD, OPTIONS, PATCH
```

Cần đọc đúng ba lớp:

- **Hỗ trợ method:** API/route biết xử lý yêu cầu với những method nào cho tài nguyên đó.
- **Quyền sử dụng:** caller có được phép gọi method ấy trên tài nguyên cụ thể không, phụ thuộc authentication và authorization.
- **Tính hợp lệ của request:** ngay cả khi có quyền, body, `Content-Type`, validator và trạng thái nghiệp vụ vẫn có thể khiến request bị từ chối.

Ví dụ `Allow: PATCH` chỉ cho biết PATCH là một lựa chọn được tài nguyên hỗ trợ. Nó **không** cho biết phải gửi JSON Patch hay Merge Patch, user nào được chỉnh sửa, hoặc field nào được phép thay. Những điều đó do `Accept-Patch`, hợp đồng API và logic kiểm tra quyền xác định.

### 3.1. Khi nào server bắt buộc gửi Allow?

Theo RFC 9110, **origin server phải tạo header Allow trong response `405 Method Not Allowed`**. Ví dụ client gửi nhầm POST tới một tài nguyên chỉ cho đọc:

```http
POST /reports/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 2

{}
```

Server đáp:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
Content-Length: 0

```

Thông điệp `405` nói rằng **server nhận biết method POST**, nhưng **tài nguyên đích không hỗ trợ method đó**. Header Allow cho client biết những lựa chọn hiện được công bố; client không nên tự động đổi POST thành GET nếu mục tiêu ban đầu là thực hiện một thao tác ghi.

Ngoài `405`, server **có thể** gửi Allow trong response khác, ví dụ `OPTIONS 200/204`; đây là khả năng **được phép, không bắt buộc trên mọi response**.

### 3.2. Allow có thể thay đổi, kể cả danh sách rỗng

Tập method cho một tài nguyên có thể thay đổi động. Một response:

```http
Allow: GET, HEAD, OPTIONS
```

hôm nay không cam kết thứ tự, quyền hoặc sự sẵn có ngày mai. Theo ngữ nghĩa Allow, **trường Allow rỗng** có thể được dùng để chỉ ra rằng tài nguyên hiện không cho phép method nào, ví dụ trong một cấu hình tạm thời.

**Đừng suy quyền truy cập từ sự hiện diện của một method trong Allow.** Với REST API có phân quyền, endpoint có thể công bố PATCH trong Allow nhưng trả `401`/`403` cho caller không đủ quyền. Đồng thời, một response OPTIONS thiếu Allow không đủ cơ sở để kết luận mọi method đều bị cấm.

### 3.3. Allow có giúp biết mọi chức năng nghiệp vụ không?

Không. Method token chỉ mô tả **kiểu hành động HTTP**, không mô tả:

- URL nào tạo đơn hàng hay hủy đơn hàng;
- JSON schema phải gửi ở POST/PUT;
- PATCH hỗ trợ đường dẫn và điều kiện nào;
- người gọi có quyền gì với một bản ghi;
- rate limit, quota, các yêu cầu domain, transaction hoặc trạng thái cho phép thực hiện.

Vì vậy, Allow hữu ích cho **HTTP-level discovery**; để tích hợp đầy đủ vẫn cần hợp đồng API, ví dụ OpenAPI và tài liệu nghiệp vụ mà nhóm phát triển công bố.

## 4. 405 Method Not Allowed khác 501 Not Implemented như thế nào?

Hai status này dễ bị nhầm khi kiểm tra method.

| Status | Ý nghĩa | Tình huống minh họa | Cần làm |
|---|---|---|---|
| `405 Method Not Allowed` | Server biết method nhưng tài nguyên đích không hỗ trợ | `POST /reports/42` trên tài nguyên chỉ đọc | Xem `Allow`; kiểm tra URI/hợp đồng |
| `501 Not Implemented` | Server không nhận biết hoặc không hỗ trợ chức năng cần để xử lý method của request | Server không triển khai một method HTTP nhất định | Kiểm tra khả năng của server, proxy và method |
| `401 Unauthorized` | Thiếu/không hợp lệ credentials | Caller cần đăng nhập trước khi dùng PATCH | Xem `WWW-Authenticate` và xác thực |
| `403 Forbidden` | Server hiểu yêu cầu nhưng từ chối | Caller không có quyền ghi tài nguyên | Kiểm tra phân quyền |
| `404 Not Found` | Tài nguyên không tìm thấy hoặc server không muốn tiết lộ | Gửi OPTIONS tới URI sai hoặc bị che giấu | Kiểm tra URI/quyền, không đoán method |
| `400 Bad Request` | Request sai cú pháp hoặc không hợp lệ | Header/request target bị lỗi | Sửa request |

Sự khác biệt thực tế:

```text
405: "Tôi biết method này; nhưng resource hiện không cho dùng nó."
501: "Server không hỗ trợ khả năng cần thiết cho method này."
403: "Tôi hiểu yêu cầu nhưng từ chối cho caller thực hiện."
404: "Tại URI này tôi không công bố một tài nguyên phù hợp."
```

**`405` cần có Allow; `501` không có yêu cầu như vậy.** Không phải mọi response `403`/`404` đều phải có Allow. Việc một gateway trả `405` hoặc `501` thay cho origin cũng có thể cho biết request chưa tới đúng handler; khi chẩn đoán cần xét mọi tầng trung gian.

## 5. OPTIONS có các thuộc tính safe, idempotent và cacheable không?

| Thuộc tính | OPTIONS | Giải thích |
|---|---|---|
| **Safe** | **Có** | Client yêu cầu đọc thông tin khả năng giao tiếp, không yêu cầu đổi trạng thái nghiệp vụ |
| **Idempotent** | **Có** | Lặp lại OPTIONS giống nhau không tích lũy tác động nghiệp vụ do method yêu cầu |
| **Cacheable** | **Không** theo HTTP Semantics | **Response của OPTIONS không cacheable** theo RFC 9110 |

**Safe** không có nghĩa server không bao giờ cập nhật log hoặc thống kê: đây là các tác dụng phụ ngoài ý định nghiệp vụ mà client yêu cầu. OPTIONS không nên kích hoạt gửi email, xác nhận thanh toán hoặc xóa dữ liệu.

**Idempotent** không có nghĩa mỗi response Allow phải giống nhau. Server có thể thay đổi cấu hình, quyền hoặc trạng thái tài nguyên giữa hai lần gọi.

**Không cacheable** nói đến **HTTP response caching thông thường** đối với method OPTIONS. Phần CORS preflight có **cơ chế cache riêng của trình duyệt**, được điều khiển bởi `Access-Control-Max-Age`; đây là hai cơ chế khác nhau, tránh nhầm lẫn.

Ví dụ một client GET trả `Cache-Control: max-age=120` có thể tận dụng HTTP cache theo điều kiện phù hợp. Ngược lại, không nên kỳ vọng OPTIONS được cache như GET chỉ vì nó là method safe.

## 6. OPTIONS có thể trả response body hoặc nhận request body không?

### 6.1. Response OPTIONS có thể không có body

Response `204 No Content` thích hợp khi chỉ cần header `Allow` hoặc `Accept-Patch`. Client không được cố parse JSON body từ `204`.

Server cũng có thể trả **`200 OK` kèm một representation mô tả các lựa chọn giao tiếp**. Ví dụ dưới đây dùng **định dạng JSON riêng của ứng dụng**, không phải schema tiêu chuẩn cho mọi OPTIONS:

```http
HTTP/1.1 200 OK
Allow: GET, HEAD, OPTIONS, PATCH
Content-Type: application/json
Content-Length: 44

{"methods":["GET","HEAD","OPTIONS","PATCH"]}
```

Body giúp mô tả API theo cách ứng dụng chọn, nhưng **không có JSON schema discovery chung được HTTP bắt buộc**. Các hệ thống khác có thể chỉ phát headers, trả HTML, JSON riêng hoặc không công bố thêm chi tiết.

### 6.2. Request OPTIONS có body được không?

HTTP Semantics không định nghĩa một công dụng chung cho **request content** của OPTIONS. Thông thường, client gửi OPTIONS **không có body**. Nếu một extension thật sự gửi content trong OPTIONS, RFC 9110 yêu cầu client gửi `Content-Type` hợp lệ để mô tả media type; server không hỗ trợ extension đó có thể không xử lý nội dung.

Không tự gửi JSON body `{"methods":["GET"]}` rồi mong mọi server hiểu thành câu hỏi. **Method + URI + các header chuẩn** mới là điểm khởi đầu chung của OPTIONS; bất kỳ định dạng hỏi khả năng chuyên biệt nào cần được thỏa thuận trước.

## 7. Accept-Patch: lựa chọn về định dạng cập nhật từng phần

`Allow` chỉ liệt kê **method**. Đối với PATCH, client thường còn cần biết **định dạng patch document** được server chấp nhận.

Ví dụ:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

Theo RFC 5789:

- **`Accept-Patch: application/json-patch+json`** cho biết server công bố hỗ trợ JSON Patch (RFC 6902), sử dụng mảng thao tác như `add`, `remove`, `replace`.
- **`Accept-Patch: application/merge-patch+json`** cho biết server công bố hỗ trợ JSON Merge Patch (RFC 7396), dùng object theo quy tắc merge, trong đó `null` có ý nghĩa xóa thuộc tính.
- Nếu response có `Accept-Patch` thì đó là dấu hiệu server hỗ trợ PATCH đối với tài nguyên; một server hỗ trợ PATCH **có thể không gửi header này**, nên vắng mặt không đồng nghĩa chắc chắn không hỗ trợ.

Các header không nên đánh đồng:

| Header | Chiều truyền | Câu hỏi trả lời |
|---|---|---|
| Response `Allow` | Server → client | Những HTTP method nào được tài nguyên hỗ trợ? |
| Response `Accept-Patch` | Server → client | PATCH document có thể dùng những media type nào? |
| Request `Content-Type` | Client → server | Body thực tế tôi gửi có media type gì? |
| Request `Accept` | Client → server | Tôi ưu tiên nhận representation phản hồi ở media type nào? |
| Response `Content-Type` | Server → client | Body thực tế server gửi có media type gì? |

Ví dụ client muốn dùng JSON Patch có thể gửi `Content-Type: application/json-patch+json` với PATCH. Việc chỉ ghi `Accept: application/json` trên request OPTIONS **không chứng minh** rằng PATCH nhận JSON Patch; đó là hai cơ chế negotiation khác nhau.

**Content negotiation** còn có thể dùng `Accept-Language` và `Accept-Encoding` để chọn representation phản hồi. Nếu server cung cấp body mô tả khả năng ở nhiều định dạng/ngôn ngữ, các header này có thể ảnh hưởng representation và `Vary` cho biết các yếu tố lựa chọn; không tự đưa mọi header vào `Vary` nếu server không sử dụng chúng.

## 8. OPTIONS thường và CORS preflight là hai ngữ cảnh khác nhau

Trong browser, khi JavaScript muốn gửi request **cross-origin** mà không thuộc nhóm CORS-safelisted, trình duyệt thường gửi một **preflight request bằng OPTIONS** trước request thực tế.

Ví dụ web app chạy tại `https://app.example` muốn cập nhật hồ sơ trên `https://api.example.com` bằng PATCH kèm `Authorization` và `Content-Type: application/json-patch+json`. Trình duyệt cần biết **origin gọi có được phép dùng method/headers đó hay không**.

Sơ đồ:

```mermaid
sequenceDiagram
    participant B as Browser tại app.example
    participant S as api.example.com
    B->>S: OPTIONS /profiles/u42 + Origin + Access-Control-Request-Method: PATCH
    S-->>B: 204 + Access-Control-Allow-Origin/Methods/Headers
    Note over B: Chính sách CORS cho phép request thực tế?
    B->>S: PATCH /profiles/u42 + Authorization + patch document
    S-->>B: 204 No Content + Access-Control-Allow-Origin
    Note over B: JavaScript chỉ đọc được response khi kiểm tra CORS thành công
```

Đây là luồng **CORS preflight**. Nó tận dụng OPTIONS để hỏi chính sách CORS dành cho một origin, method và tập header dự kiến. **Nó không có cùng câu hỏi với OPTIONS thông thường dùng `Allow` để khám phá method hỗ trợ tại tài nguyên.**

### 8.1. Đọc request CORS preflight

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

Các header quan trọng:

1. **`Origin`**: origin của trang đang gửi request cross-origin, ở ví dụ là `https://app.example`.
2. **`Access-Control-Request-Method: PATCH`**: method của request thực tế mà JavaScript muốn gửi sau preflight.
3. **`Access-Control-Request-Headers`**: những request header không thuộc nhóm tự được cho phép mà client định sử dụng, ví dụ `authorization` và `content-type`.

Tại thời điểm này, preflight chỉ là **câu hỏi về chính sách**. Server không nên coi nó là thao tác PATCH thực sự; không được sửa hồ sơ hoặc yêu cầu JSON Patch body trong OPTIONS.

### 8.2. Đọc response CORS preflight

Ví dụ origin được cho phép:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Ý nghĩa:

| Header | Vai trò |
|---|---|
| `Access-Control-Allow-Origin` | Chỉ ra origin được phép truy cập theo chính sách CORS |
| `Access-Control-Allow-Methods` | Liệt kê method được cho phép trong giao tiếp cross-origin theo chính sách CORS |
| `Access-Control-Allow-Headers` | Cho phép các request header được hỏi trong preflight |
| `Access-Control-Max-Age` | Thời gian trình duyệt có thể lưu kết quả preflight trong **preflight cache** theo quy tắc browser |
| `Vary` | Giúp phân biệt response khi chính sách thay đổi theo Origin, method hoặc các header đề nghị |

Sau khi preflight hợp lệ, browser có thể gửi PATCH thật. Tuy nhiên **PATCH thật vẫn phải trải qua authentication, authorization, validation và điều kiện phiên bản**; preflight thành công không chứng minh caller có quyền ghi hồ sơ. Response của request thật cũng cần CORS headers phù hợp để JavaScript có thể sử dụng nội dung.

Nếu request cross-origin có credentials (cookie hoặc thông tin xác thực do trình duyệt quản lý), cần cấu hình CORS cho trường hợp credentials, chẳng hạn `Access-Control-Allow-Credentials: true` khi đúng chính sách; không thể sử dụng wildcard `*` cho `Access-Control-Allow-Origin` trong trường hợp request dùng credentials như một cách thay thế origin cụ thể.

### 8.3. Allow khác Access-Control-Allow-Methods

| So sánh | `Allow` | `Access-Control-Allow-Methods` |
|---|---|---|
| Nền tảng | HTTP Semantics (RFC 9110) | Fetch/CORS |
| Trả lời câu hỏi | Tài nguyên hiện hỗ trợ những HTTP method nào? | Origin của trang được cho phép dùng những method nào trong giao tiếp CORS? |
| Thường xuất hiện | `405` bắt buộc; có thể xuất hiện ở `OPTIONS` hoặc response khác | Response CORS preflight |
| Có phải cấp quyền nghiệp vụ? | Không | Không |
| Có phải chỉ dẫn định dạng PATCH? | Không | Không |
| Bản chất cache | Theo ngữ nghĩa response/method HTTP | Quy tắc preflight cache của trình duyệt áp dụng cho preflight |

Ví dụ một server có thể công bố:

```http
Allow: GET, HEAD, OPTIONS, PATCH, DELETE
Access-Control-Allow-Methods: GET, PATCH
```

Điều này có thể có nghĩa resource hỗ trợ cả DELETE nhưng chính sách CORS của origin đang hỏi **chỉ cho phép GET/PATCH**. Một native HTTP client vẫn có thể gửi DELETE nếu API hỗ trợ và caller đủ quyền, bởi **CORS là cơ chế áp dụng cho browser**, không phải firewall hay thay thế server-side authorization.

**Không dùng Allow thay cho Access-Control-Allow-Methods** khi triển khai CORS, và cũng không dùng response preflight để kết luận toàn bộ hợp đồng business API.

### 8.4. Vì sao OPTIONS “không cacheable” mà preflight vẫn được cache?

HTTP Semantics nói **response OPTIONS không cacheable** theo cơ chế HTTP cache thông thường. CORS lại có **preflight cache riêng** của trình duyệt, được kiểm soát bởi `Access-Control-Max-Age` và các khóa/giới hạn theo Fetch/triển khai browser. Đó là hai chính sách khác nhau.

Ví dụ response preflight có `Access-Control-Max-Age: 600` cho phép trình duyệt cân nhắc dùng lại kết quả trong khoảng quy định, dù mỗi browser có thể áp dụng giới hạn tối đa và chính sách riêng. Nó **không có nghĩa response OPTIONS trở thành một GET response cacheable**.

**CORS có thể chặn JavaScript đọc kết quả dù server đã xử lý request.** Khi debug, kiểm tra cả preflight lẫn actual request; đặc biệt với thao tác ghi, đừng retry chỉ vì browser báo lỗi CORS khi chưa đối soát trạng thái server.

## 9. Status code và redirect khi gọi OPTIONS

Các response có thể gặp:

| Status | Cách hiểu trong luồng OPTIONS | Hướng xử lý |
|---|---|---|
| `200 OK` | Server xử lý thành công, có thể trả body mô tả khả năng | Xem headers và `Content-Type` trước khi đọc body |
| `204 No Content` | Xử lý thành công, không có body | Đọc `Allow`/`Accept-Patch` hoặc CORS headers |
| `301` / `308` | Địa chỉ mới mang tính lâu dài | Xem `Location`; kiểm tra method và URI mới |
| `302` / `307` | Redirect tạm thời | Kiểm tra policy client và mục tiêu redirect |
| `400 Bad Request` | Request/header/request target không hợp lệ | Kiểm tra cú pháp |
| `401 Unauthorized` | Server yêu cầu credentials hợp lệ | Kiểm tra auth; với preflight kiểm tra chính sách của gateway |
| `403 Forbidden` | Server từ chối request | Kiểm tra chính sách hoặc quyền |
| `404 Not Found` | URI không tồn tại hoặc không được tiết lộ | Xác minh đường dẫn và origin |
| `405 Method Not Allowed` | OPTIONS không được hỗ trợ tại tài nguyên | Xem `Allow`; đây là header bắt buộc cho `405` |
| `406 Not Acceptable` | Server không tạo được representation phù hợp với negotiation đã yêu cầu | Kiểm tra `Accept` nếu OPTIONS có body trả về |
| `429 Too Many Requests` | Vượt giới hạn gọi | Giảm tần suất; cân nhắc `Retry-After` |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần cho method | Kiểm tra server/gateway |
| `500` / `502` / `503` / `504` | Lỗi server/gateway/upstream | Chẩn đoán theo từng tầng |

**Với preflight, chỉ nhận status thành công chưa đủ.** Browser còn kiểm tra `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` có cho phép request dự kiến không. Một `OPTIONS 204` thiếu CORS headers cần thiết vẫn có thể khiến trình duyệt không gửi request thực tế.

### Redirect và OPTIONS

Ví dụ:

```http
OPTIONS /v1/reports/42 HTTP/1.1
Host: api.example.com

HTTP/1.1 307 Temporary Redirect
Location: /v2/reports/42

```

Nếu client theo `307` hoặc `308`, method của request tiếp theo phải được giữ nguyên là OPTIONS. Nhưng browser có những quy tắc riêng về redirect trong CORS preflight, và proxy có thể hạn chế đường đi. Khi preflight bị redirect ngoài dự kiến, thường cần sửa cấu hình endpoint/gateway hoặc sử dụng URI đích chuẩn ngay từ đầu.

Không tự động chuyển OPTIONS thành một method ghi chỉ vì redirect cho biết URL khác. Nếu mục tiêu là khám phá method tại URI mới, cần thực hiện OPTIONS đối với đúng tài nguyên đó và kiểm tra response.

## 10. HTTP/1.1, HTTP/2, HTTP/3: cùng ngữ nghĩa, khác cách truyền

| Phiên bản | Cách biểu diễn request | Điều cần lưu ý |
|---|---|---|
| HTTP/1.1 | `OPTIONS /path HTTP/1.1`, `Host`, headers và dòng trống kết thúc phần header | Dạng `OPTIONS * HTTP/1.1` dùng asterisk request target |
| HTTP/2 | Pseudo-header như `:method`, `:scheme`, `:authority`, `:path` và HTTP/2 frames trên TCP | Method/header vẫn mang cùng ngữ nghĩa OPTIONS/Allow |
| HTTP/3 | HTTP streams/frames qua QUIC | Thay đổi truyền tải không đổi ý nghĩa method/status/header |

Ví dụ ý nghĩa metadata HTTP/2/HTTP/3:

```text
:method = OPTIONS
:scheme = https
:authority = api.example.com
:path = /profiles/u42
```

Trong HTTP/1.1, một request OPTIONS thông thường không mang body; thông điệp kết thúc sau phần headers. Với response `204`, không có body; với response `200` chứa body, framing vẫn phải được client/server HTTP xử lý đúng theo giao thức. Một lần đọc TCP không tự đồng nghĩa một thông điệp hoàn chỉnh.

Khi gọi qua HTTPS, còn có DNS, thiết lập kết nối, bắt tay TLS và các tầng proxy/gateway trước khi ứng dụng nhận response. Nếu lỗi xảy ra **trước khi client nhận được HTTP response**, không tồn tại status HTTP ở phía client để đọc.

Đừng gọi timeout hoặc lỗi TLS là “HTTP 500”. Chỉ gọi `500` nếu thực sự nhận được status `500 Internal Server Error` từ một HTTP response.

## 11. Bảo mật và giới hạn của khả năng tự khám phá

Một response OPTIONS có thể tiết lộ tập method và đặc điểm API. Việc công bố metadata phải được thiết kế theo chính sách của hệ thống, nhưng **không thể dựa vào việc ẩn method để thay thế xác thực**.

Những nguyên tắc quan trọng:

1. **Authentication/authorization áp dụng cho request thực tế**, ngay cả khi OPTIONS hoặc CORS preflight đã thành công.
2. **`Allow` không chứng minh quyền của caller**. Gọi PATCH/DELETE vẫn có thể bị từ chối bằng `401`/`403`, hoặc `404` nếu server giấu sự tồn tại.
3. **CORS không phải bảo mật API tổng thể**. cURL và Java HttpClient không bị browser chặn bởi CORS; server phải kiểm tra quyền trên mọi thao tác cần thiết.
4. **CORS preflight có thể không mang credentials như actual request**. Nếu middleware auth chặn OPTIONS trước khi chính sách CORS được xử lý, trình duyệt có thể báo preflight thất bại ngay cả khi actual endpoint hỗ trợ method. Cần thiết kế xử lý preflight phù hợp mà vẫn xác thực request thật.
5. **Giới hạn method và header được cho phép** theo nguyên tắc cần thiết; không trả `Access-Control-Allow-Origin: *` một cách tùy tiện cho dữ liệu riêng tư hoặc luồng có credentials.
6. **Kiểm tra proxy/API gateway**. Một reverse proxy có thể tự trả OPTIONS, viết lại Allow hoặc chặn CORS preflight trước khi request tới ứng dụng.
7. **Giữ log an toàn**. Ghi status, request ID và nguyên nhân lỗi khi cần, nhưng không log token và dữ liệu nhạy cảm không cần thiết.

Trình duyệt còn có chính sách **CSRF** cho ứng dụng dùng cookie: preflight thành công không tự giải quyết tấn công giả mạo yêu cầu; cần kiểm tra CSRF, origin và cookie theo mô hình xác thực của ứng dụng.

## 12. Thực hành OPTIONS với cURL

Các URI `example.com` và `api.example.com` dưới đây là **địa chỉ minh họa**, không khẳng định tồn tại endpoint tương ứng.

### 12.1. Hỏi tài nguyên cụ thể

```bash
curl -i -X OPTIONS \
  'https://api.example.com/profiles/u42'
```

`-X OPTIONS` chọn method; `-i` in status và response header/body (nếu có). Hãy tìm `Allow`, `Accept-Patch`, status và header redirect. Nếu server chỉ trả `204`, **không có body để đọc**.

### 12.2. Hỏi server nói chung bằng OPTIONS *

```bash
curl --http1.1 -i -X OPTIONS \
  --request-target '*' \
  'https://api.example.com/'
```

Tùy phiên bản cURL và các thành phần trung gian, tùy chọn `--request-target '*'` yêu cầu dạng **asterisk-form request target** của HTTP/1.1. Khác biệt quan trọng: `curl -X OPTIONS https://api.example.com/` thông thường gửi `OPTIONS /`, **không phải `OPTIONS *`**.

Một số proxy hoặc origin không hỗ trợ dạng này; vì vậy kết quả không phải danh sách đầy đủ các endpoint và method trên server.

### 12.3. Tái hiện CORS preflight để quan sát header

```bash
curl -i -X OPTIONS \
  'https://api.example.com/profiles/u42' \
  -H 'Origin: https://app.example' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Kiểm tra `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers` và `Access-Control-Max-Age`. Nếu response thiếu một điều kiện được yêu cầu, browser có thể từ chối luồng CORS.

**cURL không tự áp dụng chính sách CORS của trình duyệt.** Một lệnh cURL thành công chỉ chứng minh server gửi response; không bảo đảm JavaScript cross-origin đọc được response hoặc browser chấp thuận preflight. Để xác minh, kiểm tra Network tab trong trình duyệt và response của request thực tế.

### 12.4. So sánh OPTIONS với 405

```bash
# OPTIONS: hỏi khả năng giao tiếp
curl -i -X OPTIONS 'https://api.example.com/reports/42'

# POST đến tài nguyên giả định chỉ đọc: có thể trả 405 và Allow
curl -i -X POST 'https://api.example.com/reports/42' \
  -H 'Content-Type: application/json' \
  --data-raw '{}'
```

Đừng thực hiện request ghi trên hệ thống thật chỉ để đoán method hỗ trợ. Các ví dụ này giả định môi trường test được kiểm soát; trong thực tế, hợp đồng API và OPTIONS là điểm bắt đầu tốt hơn.

Trong Windows PowerShell 5.1, dùng `curl.exe` để gọi cURL thực thay vì alias `curl`; dấu `\` nối dòng dùng cho shell Unix, còn PowerShell có cú pháp riêng hoặc có thể viết mỗi lệnh trên một dòng.

## 13. Java HttpClient: gửi OPTIONS và đọc headers

Java 11+ có `java.net.http.HttpClient`. Không có builder `.OPTIONS()` riêng; dùng `.method("OPTIONS", BodyPublishers.noBody())`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class OptionsExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/profiles/u42"))
                .timeout(Duration.ofSeconds(10))
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Allow: "
                + response.headers().firstValue("Allow").orElse("(absent)"));
        System.out.println("Accept-Patch: "
                + response.headers().firstValue("Accept-Patch").orElse("(absent)"));
        System.out.println("Location: "
                + response.headers().firstValue("Location").orElse("(none)"));
    }
}
```

Các điểm cần hiểu:

- `method("OPTIONS", noBody())` tạo OPTIONS không có request body.
- `BodyHandlers.discarding()` phù hợp khi chỉ cần status/header; nếu API trả body mô tả khả năng và bạn muốn đọc, chọn handler khác như `ofString()` rồi kiểm tra `Content-Type`.
- `Redirect.NEVER` giữ lại response redirect ban đầu để ứng dụng tự quyết định có theo `Location` hay không.
- `firstValue(...).orElse(...)` xử lý trường hợp server **không gửi Allow/Accept-Patch**.
- Nếu `send(...)` ném `IOException` hoặc `InterruptedException` vì lỗi transport/ngắt luồng, chương trình có thể **không có HTTP status**.

### 13.1. Quan sát response CORS bằng Java

Java client có thể gửi **một request HTTP OPTIONS mô phỏng preflight** để kiểm tra server trả header gì:

```java
HttpRequest preflight = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/profiles/u42"))
        .header("Origin", "https://app.example")
        .header("Access-Control-Request-Method", "PATCH")
        .header("Access-Control-Request-Headers",
                "authorization,content-type")
        .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<Void> preflightResponse = client.send(
        preflight, HttpResponse.BodyHandlers.discarding());

System.out.println(preflightResponse.statusCode());
System.out.println(preflightResponse.headers()
        .firstValue("Access-Control-Allow-Methods").orElse("(absent)"));
```

Đoạn này dùng lại biến `client` từ ví dụ trước; khi tách thành chương trình riêng cần khởi tạo `HttpClient`. **Java HttpClient không phải trình duyệt**: nó không tự thực hiện đầy đủ kiểm tra CORS hoặc preflight cache như browser. Muốn kiểm tra hành vi JavaScript thực sự, quan sát request trong trình duyệt.

## 14. Quy trình chẩn đoán khi OPTIONS hoặc Allow “không đúng”

Kiểm tra theo thứ tự:

1. **Xác nhận đích:** đang hỏi `OPTIONS /path` hay `OPTIONS *`? Scheme, host, port, path và query có đúng không?
2. **Kiểm tra method thực tế:** client đã gửi OPTIONS hay bị middleware/redirect đổi method? Trình duyệt đang gửi preflight tự động hay ứng dụng gọi OPTIONS chủ động?
3. **Đọc status trước:** `200`/`204` thường là thành công; `405` cần `Allow`; `501` liên quan hỗ trợ method ở server; `401`/`403` liên quan quyền/chính sách.
4. **Đọc Allow đúng nghĩa:** header có mặt không? Nó nói về method tài nguyên hỗ trợ, **không chứng minh quyền của caller** và không đưa ra JSON schema của PATCH.
5. **Nếu là PATCH:** có `Accept-Patch` không? Header này liệt kê media type PATCH, không thay cho `Content-Type` của request PATCH thật.
6. **Nếu là CORS:** request có `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` không? Response có cho phép đầy đủ origin/method/headers không?
7. **Phân biệt cache:** OPTIONS response không cacheable trong HTTP cache thông thường; browser có thể dùng preflight cache theo `Access-Control-Max-Age`.
8. **Kiểm tra gateway/proxy:** OPTIONS hoặc asterisk-form có bị chặn/định tuyến sai trước khi tới origin? Header `Allow` và CORS headers có bị thay đổi?
9. **Kiểm tra kết nối:** có nhận HTTP response hay chỉ timeout, lỗi DNS/TLS? Nếu chưa có response, không gán là `405`/`500`.
10. **Kiểm tra request thật:** sau OPTIONS/preflight, method ghi vẫn cần auth, validation, content negotiation và xử lý lỗi riêng. Một `204` ở preflight không chứng minh PATCH tiếp theo đã thành công.

Một số tình huống thường gặp:

| Hiện tượng | Nhận định có thể đúng | Hướng xử lý |
|---|---|---|
| OPTIONS trả `204` nhưng không có body | Bình thường, thông tin có thể nằm trong headers | Đọc `Allow`/`Accept-Patch` hoặc CORS headers |
| OPTIONS trả `204` và không có `Allow` | RFC không bắt buộc Allow trong mọi response OPTIONS | Xem API docs; thử method phù hợp trong môi trường test |
| POST trả `405` kèm `Allow: GET, HEAD` | Resource không hỗ trợ POST | Dùng đúng URI/method theo hợp đồng |
| `Allow: PATCH` nhưng PATCH trả `403` | Method được hỗ trợ nhưng caller không đủ quyền | Kiểm tra authorization, không suy Allow là quyền |
| `Allow: PATCH` nhưng PATCH trả `415` | Server không hỗ trợ media type body được gửi | Kiểm tra `Accept-Patch` và `Content-Type` |
| CORS preflight trả `204` nhưng browser vẫn chặn | Thiếu/mâu thuẫn CORS headers hoặc phương thức/header không được phép | Kiểm tra `Access-Control-Allow-*` chính xác |
| Browser báo lỗi preflight trong khi cURL thành công | cURL không thực thi chính sách CORS browser | Kiểm tra Network, Origin, credentials, preflight |
| `OPTIONS *` lỗi nhưng `OPTIONS /` thành công | Server/proxy không hỗ trợ asterisk-form | Dùng URI cụ thể, kiểm tra đường truyền |
| `OPTIONS 405` thiếu Allow | Server/gateway không tuân thủ yêu cầu của response `405` | Sửa handler/gateway; dùng tài liệu API để tìm method |
| Sau preflight thành công, PATCH vẫn `401` | Preflight chỉ xác nhận chính sách CORS | Bổ sung credentials đúng và xác thực actual request |
| Chỉ thấy timeout, không có status code | Lỗi transport hoặc response chưa tới | Kiểm tra DNS, TLS, gateway, kết nối và log |
| Gửi OPTIONS nhiều lần, Allow thay đổi | Cấu hình hoặc trạng thái resource có thể thay đổi | Không coi metadata là lời hứa vĩnh viễn |

## 15. Tình huống tự kiểm tra

**Tình huống 1.** Client nhận `Allow: GET, HEAD, OPTIONS, DELETE` từ OPTIONS. Có thể kết luận mọi người dùng đã đăng nhập đều có quyền DELETE không?

*Trả lời:* Không. Allow nói resource **hỗ trợ method**, không cấp quyền. DELETE thực tế vẫn phải qua authorization và điều kiện nghiệp vụ.

**Tình huống 2.** Client gửi POST tới `/reports/42`, server trả `405 Method Not Allowed`. Header nào origin server bắt buộc gửi theo RFC 9110?

*Trả lời:* **`Allow`**, liệt kê tập method hiện được tài nguyên đích hỗ trợ.

**Tình huống 3.** Server trả `501 Not Implemented` thay vì `405`. Hai mã này khác nhau thế nào?

*Trả lời:* `501` cho biết server không hỗ trợ chức năng cần để xử lý method; `405` nói server nhận biết method nhưng resource đích không cho dùng nó.

**Tình huống 4.** `OPTIONS * HTTP/1.1` có nghĩa là truy vấn tất cả URI của server, mỗi URI một response không?

*Trả lời:* Không. `*` là request target đặc biệt hỏi **server nói chung**. Nó không quét endpoints và không bắt buộc server trả danh sách resource.

**Tình huống 5.** OPTIONS response không có Allow. Có thể kết luận endpoint không hỗ trợ GET hoặc PATCH không?

*Trả lời:* Không. Allow bắt buộc trong `405` nhưng chỉ là tùy chọn trong nhiều response khác. Hợp đồng API hoặc request được xử lý trong môi trường test mới cho biết khả năng thực tế.

**Tình huống 6.** Một server có `Allow: PATCH` và `Accept-Patch: application/json-patch+json`. Client gửi PATCH với `Content-Type: application/merge-patch+json`. Có chắc được hỗ trợ không?

*Trả lời:* Không. Header Accept-Patch chỉ công bố JSON Patch, không công bố Merge Patch. Client cần gửi đúng media type và nội dung theo định dạng được hỗ trợ, hoặc tham chiếu API docs.

**Tình huống 7.** Browser muốn gửi cross-origin PATCH, preflight `OPTIONS` trả `204` nhưng không có `Access-Control-Allow-Methods`. `Allow: PATCH` có đủ để browser chấp nhận không?

*Trả lời:* Không. CORS preflight cần chính sách CORS phù hợp như `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods` và các header liên quan. Allow không thay cho CORS.

**Tình huống 8.** Response OPTIONS không cacheable theo RFC 9110, nhưng browser giữ kết quả preflight trong vài phút. Có mâu thuẫn không?

*Trả lời:* Không. Browser có **preflight cache riêng** theo Fetch và `Access-Control-Max-Age`, khác HTTP response cache thông thường.

**Tình huống 9.** CORS preflight `204` và browser gửi PATCH thật. PATCH nhận `403`. Preflight có bị sai không?

*Trả lời:* Không nhất thiết. Preflight xác nhận chính sách giao tiếp cross-origin, còn PATCH thật kiểm tra quyền nghiệp vụ và có thể từ chối.

**Tình huống 10.** cURL gửi OPTIONS nhận response có CORS headers hợp lệ. Có thể kết luận JavaScript từ mọi website được phép gọi API không?

*Trả lời:* Không. Phải xét đúng `Origin` được phép, credentials, method, headers dự kiến và response thực tế. cURL không áp dụng các kiểm tra browser.

**Tình huống 11.** Java HttpClient gửi OPTIONS bị timeout, không nhận response. Có nên báo “HTTP 405” không?

*Trả lời:* Không. Timeout trước response không có status code HTTP. Cần chẩn đoán kết nối/proxy/TLS và thử lại theo chính sách phù hợp.

**Tình huống 12.** Server trả `Allow: GET, HEAD, OPTIONS, PATCH`; liệu PATCH có luôn cập nhật được với bất kỳ JSON nào không?

*Trả lời:* Không. Hợp đồng PATCH còn yêu cầu media type, schema, precondition, validation và quyền. `Allow` chỉ công bố method.

## 16. Ghi nhớ để vận dụng

**OPTIONS = hỏi về các lựa chọn giao tiếp** đối với tài nguyên đích hoặc server nói chung; **Allow = danh sách method hiện được tài nguyên hỗ trợ**. Origin server **phải** gửi Allow trong `405 Method Not Allowed` nhưng không bắt buộc gửi ở mọi OPTIONS thành công. `Accept-Patch` có thể công bố các định dạng patch document. OPTIONS là method **safe**, **idempotent** và có response **không cacheable** theo HTTP Semantics.

Trong browser, **CORS preflight dùng OPTIONS cho một mục đích riêng**: hỏi origin/method/headers có được phép cho request cross-origin hay không. `Access-Control-Allow-Methods` là chỉ dẫn CORS, khác `Allow` của HTTP; `Access-Control-Max-Age` điều khiển preflight cache riêng. Không lấy kết quả OPTIONS làm bằng chứng caller có quyền, thao tác ghi sẽ thành công, hoặc server đã xử lý request thực tế.

Khi tích hợp client-server, luôn kiểm tra **URI + method + request header**, **status + response header + body**, các tầng proxy/redirect và lỗi kết nối. Các công cụ như cURL và Java giúp đọc metadata, nhưng hành vi CORS cuối cùng phải được xác minh trong trình duyệt.

### Tài liệu chuẩn để tra cứu thêm

- [RFC 9110 — HTTP Semantics, mục 9.3.7 OPTIONS](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.7): mục đích OPTIONS, asterisk request target, request/response content và caching.
- [RFC 9110 — mục 10.2.1 Allow](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1): ý nghĩa và cú pháp header Allow.
- [RFC 9110 — mục 15.5.6 405 Method Not Allowed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6): yêu cầu Allow trong `405`.
- [RFC 9110 — mục 15.6.2 501 Not Implemented](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2): phân biệt method không được server hỗ trợ.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): header `Accept-Patch` và các định dạng PATCH.
- [Fetch Standard — CORS-preflight request](https://fetch.spec.whatwg.org/#cors-preflight-fetch): cơ chế browser preflight, CORS headers và preflight cache.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): truyền HTTP method, URI và headers qua các phiên bản giao thức.
