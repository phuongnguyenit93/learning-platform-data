# Các nhóm thuật ngữ và trình tự học nền tảng

## 1. Vì sao cần một bản đồ thuật ngữ trước khi học HTTP?

Khi mới học tích hợp client–server, người học dễ gặp hàng loạt từ xuất hiện cùng lúc: URL, URI, method, endpoint, resource, representation, status code, header, body, cache, ETag, TLS, HTTP/2, proxy, timeout, retry, REST và API. Nếu học theo thứ tự ngẫu nhiên, ta có thể biết từng định nghĩa mà vẫn không trả lời được câu hỏi quan trọng: **một thao tác của người dùng biến thành HTTP request, đi đến server rồi quay lại thành kết quả như thế nào?**

Tài liệu này là bản đồ cho chương **Bức tranh tổng thể** thuộc module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Phạm vi module là hiểu đầy đủ hành trình HTTP request–response qua **URL, method, status code, header, body, phiên bản giao thức và kết nối**, đồng thời đọc thông điệp, phân tích **cache, redirect, content negotiation và lỗi truyền tải** để client–server giao tiếp đúng ngữ nghĩa.

Trong bài, các thuật ngữ được tổ chức thành **nhóm có quan hệ nhân–quả**, thay vì một danh sách từ điển đơn thuần. Cuối bài là một **lộ trình học theo bước**, một ví dụ xuyên suốt, các bài tập tự kiểm tra và checklist có thể dùng khi đọc một HTTP trace lần đầu.

> Quy tắc học quan trọng nhất: **đọc một cặp request–response thực tế trước khi tối ưu, làm cache hay xử lý retry**. Phải hiểu server đang được yêu cầu làm gì và status mang nghĩa gì thì mới quyết định được request có an toàn để gửi lại hoặc lưu vào cache hay không.

## 2. Sơ đồ các nhóm thuật ngữ

```mermaid
flowchart TD
    U["Nhu cầu người dùng / hệ thống"] --> C["Nhóm A: client, server, API, resource"]
    C --> I["Nhóm B: URI, URL, endpoint, path, query"]
    I --> Q["Nhóm C: request, method, headers, body"]
    Q --> N["Nhóm D: DNS, HTTPS/TLS, TCP/QUIC, HTTP/1.1–3"]
    N --> S["Server / proxy / gateway xử lý"]
    S --> R["Nhóm E: response, status, headers, representation"]
    R --> X["Nhóm F: cache, validators, content negotiation, redirect"]
    X --> A["Ứng dụng diễn giải kết quả"]
    A --> F["Nhóm G: timeout, retry, idempotency, observability"]
```

Mỗi nhóm trả lời một câu hỏi:

| Nhóm | Câu hỏi trung tâm | Một vài thuật ngữ |
|---|---|---|
| **A — Vai trò và đối tượng** | Ai gọi ai, và giao diện nào đang được cung cấp? | Client, server, API, resource, representation |
| **B — Định danh đích** | Gửi yêu cầu đến đâu? | URI, URL, origin, scheme, host, port, path, query, endpoint |
| **C — Thông điệp yêu cầu** | Muốn làm gì và gửi thông tin gì? | Request, method, request target, headers, body, media type |
| **D — Đường truyền** | Các byte đi qua mạng thế nào? | DNS, TCP, TLS, HTTPS, HTTP/1.1, HTTP/2, HTTP/3, QUIC |
| **E — Kết quả** | Server đã trả lời điều gì? | Response, status code, response headers, representation |
| **F — Điều kiện và trung gian** | Tại sao cùng URL có thể trả dữ liệu khác hoặc không đến origin? | Cache, ETag, `Vary`, content negotiation, redirect, proxy |
| **G — Sự cố và vận hành** | Nếu chậm, lỗi hoặc gửi lại thì sao? | Timeout, retry, idempotency, rate limit, trace, request ID |

Không nhất thiết phải học mọi chuẩn chi tiết ngay vòng đầu. Điều cần đạt là **nhận dạng đúng tầng**: ví dụ timeout khi không có HTTP response là một vấn đề khác với server đã trả HTTP `504 Gateway Timeout`; REST là phong cách kiến trúc chứ không phải tên một phiên bản HTTP.

## 3. Nhóm A — client, server, API, resource và representation

### Client và server là vai trò của từng lượt gọi

- **Client:** bên khởi xướng một HTTP request. Có thể là trình duyệt, ứng dụng di động, lệnh `curl` hay dịch vụ Java gọi đến một API khác.
- **Server:** bên nhận request và trả HTTP response. Có thể là API server, reverse proxy, gateway hoặc CDN đang phục vụ từ cache.
- **API (Application Programming Interface):** hợp đồng để các thành phần phần mềm tương tác. **Web API** thường dùng HTTP; API thư viện như `java.util.List` không cần HTTP.
- **Endpoint:** địa chỉ/điểm vào của một thao tác theo hợp đồng API. Một endpoint thường được mô tả bằng **method + path + các điều kiện liên quan**, không chỉ là một URL trơ trọi.

Ví dụ dịch vụ Order API là **server** khi nhận `POST /orders` từ browser, nhưng trở thành **client** khi nó gửi `GET /inventory/P-42` sang Inventory API. Mỗi chặng có request và response riêng.

### Resource khác representation

- **Resource:** đối tượng hoặc khái niệm được định danh, ví dụ sản phẩm mã `P-42`, đơn hàng mã `O-501`, tập hợp sản phẩm, công việc xuất báo cáo.
- **Representation:** thông tin được chuyển nhằm diễn tả trạng thái resource tại thời điểm nhất định. Có thể là JSON, HTML, ảnh, CSV, PDF hoặc chuỗi sự kiện.

Một sản phẩm không phải “chính là JSON”. Server có thể trả JSON cho ứng dụng và HTML cho trình duyệt; cả hai là **representation** của một tài nguyên nếu hợp đồng thiết kế như vậy.

| Cụm thường gặp | Đọc chính xác |
|---|---|
| “Gọi API” | Một thành phần sử dụng giao diện/hợp đồng đã công bố |
| “Client gọi server” | Vai trò tại **một request cụ thể**, không mô tả cố định loại máy |
| “Resource sản phẩm” | Đối tượng nghiệp vụ cần định danh hoặc thao tác |
| “JSON sản phẩm” | Một representation của resource, theo schema API |
| “Endpoint lấy sản phẩm” | Thường là `GET` tới một URI/path mà API định nghĩa |
| “REST API” | API được thiết kế theo những ràng buộc của phong cách kiến trúc REST; không đồng nghĩa “bất kỳ HTTP API trả JSON” |

**Mốc hiểu bài:** từ một URL sản phẩm, hãy trả lời được “resource là gì?”, “ai đóng vai client/server?” và “body JSON có phải chính resource không?”.

## 4. Nhóm B — URI/URL, scheme, origin, path và query

Xét địa chỉ tài liệu giả định:

```text
https://api.shop.example:443/v1/products/P-42?currency=VND&include=stock#specs
```

| Thành phần | Giá trị | Công dụng |
|---|---|---|
| **Scheme** | `https` | Chỉ cách truy cập qua HTTP được bảo vệ |
| **Host** | `api.shop.example` | Tên máy chủ để định tuyến/kết nối |
| **Port** | `443` | Cổng HTTPS mặc định; có thể lược khỏi URL |
| **Authority** | `api.shop.example:443` | Phần authority của URL trong ví dụ |
| **Path** | `/v1/products/P-42` | Định danh đích theo mô hình API |
| **Query** | `currency=VND&include=stock` | Tham số theo hợp đồng endpoint |
| **Fragment** | `specs` | Tham chiếu phía client; **không gửi trong HTTP request** |

**URI** là khái niệm chung về định danh tài nguyên. **URL** thường là loại URI cho biết cách truy cập tài nguyên qua scheme/authority/path. Trong giao tiếp web, các địa chỉ `https://...` thường được gọi là URL.

**Origin** trong ngữ cảnh web thường là bộ **scheme + host + port**. Hai URL `https://shop.example` và `https://api.shop.example` là **khác origin** dù cùng một tên miền gốc; đây là điểm quan trọng khi học CORS. Path và query không đổi origin.

### Request target khác URL đầy đủ

Trong HTTP/1.1 gửi tới origin server, request thường bắt đầu:

```http
GET /v1/products/P-42?currency=VND&include=stock HTTP/1.1
Host: api.shop.example

```

Đường đầu chứa **method + request target + HTTP version**; host nằm ở header `Host`. Client dùng URL đầy đủ để xác định scheme, host và kết nối, nhưng request line dạng *origin-form* gửi **path + query**, không có fragment. Nếu qua forward proxy hoặc dùng `CONNECT`, dạng target có thể khác; HTTP/2–3 dùng pseudo-header tương ứng.

### Quy tắc thực hành về URI

1. Dùng **path** cho định danh resource cụ thể, ví dụ `/v1/products/P-42`; **query** thường dùng cho lọc, phân trang, lựa chọn representation. Đây là **quy ước API**, không phải luật cứng của HTTP.
2. Không đưa mật khẩu hoặc access token vào path/query; URL có thể xuất hiện trong log, lịch sử trình duyệt hoặc liên kết được chia sẻ.
3. Mã hóa giá trị động **theo từng thành phần URI**. Các ký tự `?`, `#`, `/`, `&` có nghĩa cấu trúc, nên không ghép tùy tiện đầu vào người dùng vào URL.
4. Phân biệt URI tuyệt đối `https://api.shop.example/v1/orders/O-501` với URI tương đối `/v1/orders/O-501`; header `Location` có thể dùng URI tương đối, được resolve theo URI của request.

**Mốc hiểu bài:** từ một URL đầy đủ, tách được scheme, host, port, path, query và chỉ rõ phần nào sẽ không xuất hiện trong HTTP request.

## 5. Nhóm C — cấu trúc HTTP request

Một request cần ba nhóm thông tin:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Thông tin điều khiển** | Method, request target và phiên bản trong biểu diễn HTTP/1.1 | `POST /v1/orders HTTP/1.1` |
| **Header fields** | Metadata và điều kiện: host, format, credential, cache, tracing... | `Content-Type: application/json` |
| **Content/body** | Dữ liệu của thông điệp khi cần | JSON tạo đơn hàng |

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-intent-501

{"sku":"P-42","quantity":2}
```

Đọc theo thứ tự:

1. `POST`: client muốn server **xử lý** payload tại resource đích; trong hợp đồng ví dụ, đó là tạo đơn.
2. `/v1/orders`: collection/endpoint nhận yêu cầu.
3. `Authorization`: credential nếu API yêu cầu; server phải xác thực và phân quyền **theo request**, không chỉ tin token có mặt.
4. `Content-Type`: body **đang gửi** được mô tả là JSON.
5. `Accept`: client muốn **nhận response** dạng JSON.
6. `Idempotency-Key`: một quy ước của **API giả định**, chỉ có tác dụng nếu server triển khai khử trùng lặp.
7. Dòng trống phân cách headers với body; JSON chứa dữ liệu đặt hàng.

Các mẫu HTTP/1.1 trong bài được **rút gọn** để học ngữ nghĩa. Trên dây truyền thật phải tuân thủ framing của thông điệp như `Content-Length` hoặc cách đóng khung hợp lệ khác; các dòng HTTP/1.1 dùng CRLF. HTTP/2 và HTTP/3 truyền bằng frame nhị phân, không gửi nguyên request line văn bản.

### Method là loại ý định, không phải tên đường dẫn

| Method | Ngữ nghĩa HTTP căn bản | Safe? | Idempotent? |
|---|---|---|---|
| `GET` | Lấy representation của resource | Có | Có |
| `HEAD` | Nhận metadata như `GET` nhưng không có response body | Có | Có |
| `POST` | Gửi dữ liệu để resource đích xử lý; thường tạo mới theo API | Không | Không mặc định |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên đích theo representation gửi lên | Không | Có |
| `PATCH` | Áp dụng sửa đổi một phần theo định dạng patch của API | Không | Không mặc định |
| `DELETE` | Yêu cầu loại bỏ association/trạng thái của resource | Không | Có |
| `OPTIONS` | Hỏi lựa chọn giao tiếp được hỗ trợ | Có | Có |

*Safe* nghĩa là client không có ý định yêu cầu thay đổi trạng thái nghiệp vụ; ghi log, đo metrics vẫn có thể xảy ra. *Idempotent* nghĩa là tác động **mong muốn** của việc gửi cùng yêu cầu nhiều lần tương đương gửi một lần; nó **không** yêu cầu status hoặc body của mọi lần giống nhau.

Ví dụ `DELETE /v1/products/P-42` lần đầu trả `204`, lần sau có thể trả `404` khi tài nguyên không còn. Điều đó không phủ nhận ngữ nghĩa idempotent.

**Mốc hiểu bài:** đọc request và chỉ ra method, target, header nào mô tả body gửi, header nào mô tả response mong muốn, request có body hay không.

## 6. Nhóm D — kết nối, HTTPS và các phiên bản giao thức

Trước khi nhận response, một request có thể đi qua các bước sau:

```mermaid
flowchart TD
    U["Client có URL HTTPS"] --> D["Phân giải DNS nếu cần"]
    D --> C{"Chọn hoặc tái sử dụng kết nối"}
    C --> T["TCP + TLS cho HTTP/1.1/2"]
    C --> Q["QUIC/TLS 1.3 cho HTTP/3"]
    T --> P["Proxy / gateway / origin"]
    Q --> P
    P --> R["HTTP response"]
```

Đây là sơ đồ logic: DNS có thể được cache; kết nối có thể đã tồn tại; request có thể đi qua CDN hoặc reverse proxy; mỗi chặng có thể dùng phiên bản HTTP khác nhau.

### Bộ từ vựng kết nối

| Từ | Ý nghĩa cần nhớ |
|---|---|
| **DNS** | Hỗ trợ phân giải host name thành địa chỉ để kết nối khi cần; không phải HTTP method. |
| **TCP** | Giao thức truyền tải cung cấp luồng byte đáng tin cậy, thường dùng cho HTTP/1.1 và HTTP/2. |
| **TLS** | Bảo mật kênh: mã hóa, toàn vẹn và xác thực endpoint theo cấu hình/chứng chỉ. |
| **HTTPS** | HTTP trao đổi qua kênh được bảo vệ bằng TLS/QUIC; method/status/headers vẫn giữ ngữ nghĩa HTTP. |
| **QUIC** | Giao thức truyền tải trên UDP, tích hợp TLS 1.3 và nhiều stream; dùng cho HTTP/3. |
| **Connection reuse** | Tái sử dụng kết nối để giảm chi phí thiết lập; **không** có nghĩa hai request là một giao dịch nghiệp vụ. |
| **Multiplexing** | Truyền nhiều HTTP stream đồng thời trên một kết nối, nổi bật ở HTTP/2 và HTTP/3. |
| **Gateway/reverse proxy** | Thành phần nhận request rồi xử lý/chuyển tới upstream; cũng có thể trả response lỗi hoặc dữ liệu cache. |

### So sánh HTTP/1.1, HTTP/2 và HTTP/3

| Phiên bản | Cách truyền thông điệp | Điểm cần tránh nhầm |
|---|---|---|
| **HTTP/1.1** | Biểu diễn văn bản trên TCP; HTTPS thông thường thêm TLS; có kết nối bền và tái sử dụng. | Không phải cứ một request là một TCP connection. |
| **HTTP/2** | Frame nhị phân, nén header và nhiều stream trên một kết nối TCP. | Không có status line văn bản trên dây dù status code vẫn tồn tại. |
| **HTTP/3** | Frame và stream qua QUIC trên UDP, TLS 1.3 tích hợp. | Không phải một giao thức API mới; vẫn giữ ngữ nghĩa method, header, status. |

**HTTPS khác HTTP/2/3:** HTTPS nói về bảo vệ kết nối; HTTP/1.1, 2, 3 là các phiên bản cách biểu diễn/truyền tải HTTP. Có thể dùng HTTP/2 qua HTTPS; HTTP/3 sử dụng QUIC có TLS tích hợp.

HTTP có ngữ nghĩa *stateless*: không tự duy trì một phiên nghiệp vụ của người dùng giữa các request. Nhưng ứng dụng vẫn có thể duy trì session bằng cookie/token, và TCP/TLS/QUIC vẫn có trạng thái kết nối. Đây là **các loại trạng thái khác nhau**.

**Mốc hiểu bài:** giải thích được vì sao Java `HttpClient.sendAsync()` không đồng nghĩa HTTP/2, và vì sao một kết nối HTTP/2 có thể chứa nhiều request–response độc lập.

## 7. Nhóm E — cấu trúc response và cách đọc status

Một response minh họa cho request tạo đơn:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","total":240000,"currency":"VND"}
```

**Đọc từ ngoài vào trong:**

1. **HTTP status:** `201 Created` báo server đã tạo resource theo ngữ nghĩa HTTP.
2. **Headers:** `Content-Type` mô tả body là JSON; `Location` chỉ URI resource mới tạo; `Cache-Control: no-store` yêu cầu cache không lưu.
3. **Body:** `id`, `total`, `status` là dữ liệu nghiệp vụ theo schema API.

**`201 Created` không có nghĩa đã thanh toán.** Trạng thái `pending_payment` là trạng thái **đơn hàng** còn chờ thanh toán. Tương tự, `202 Accepted` chỉ cho biết request đã được chấp nhận để xử lý, không đảm bảo job đã hoàn tất.

### Năm nhóm status code

| Nhóm | Ý nghĩa chung | Các mã cần nhớ |
|---|---|---|
| **1xx — Informational** | Thông tin tạm trong trao đổi | `100 Continue`, `103 Early Hints` |
| **2xx — Successful** | Request được xử lý thành công theo HTTP | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| **3xx — Redirection** | Chuyển hướng hoặc xử lý điều kiện cache | `301`, `302`, `303`, `304`, `307`, `308` |
| **4xx — Client Error** | Request/điều kiện phía client có vấn đề | `400`, `401`, `403`, `404`, `405`, `409`, `412`, `415`, `422`, `429` |
| **5xx — Server Error** | Server hoặc thành phần trung gian không xử lý được | `500`, `502`, `503`, `504` |

### Những status dễ nhầm nhất

| Cặp hoặc nhóm | Khác biệt quyết định |
|---|---|
| `200 OK` / `201 Created` / `202 Accepted` | Xử lý thành công, tạo tài nguyên, hoặc **mới tiếp nhận** công việc. |
| `200 OK` / `204 No Content` | Cùng thành công, nhưng `204` **không có response body**. |
| `301/302` / `307/308` | Hành vi đổi method khi đi theo redirect có thể khác; `307/308` **giữ method và body**. |
| `304 Not Modified` / `307 Temporary Redirect` | `304` xác thực cache và **không phải chuyển URL**; `307` chuyển hướng tạm. |
| `401 Unauthorized` / `403 Forbidden` | Thiếu/không hợp lệ credential so với có danh tính nhưng bị từ chối quyền. |
| `400 Bad Request` / `415 Unsupported Media Type` / `422 Unprocessable Content` | Request sai; media type body không hỗ trợ; nội dung đúng cú pháp nhưng không thể xử lý theo quy tắc API. |
| `409 Conflict` / `412 Precondition Failed` | Xung đột với trạng thái resource; điều kiện request như `If-Match` không thỏa. |
| `500 Internal Server Error` / `502 Bad Gateway` / `503 Service Unavailable` / `504 Gateway Timeout` | Lỗi nội bộ; gateway nhận response upstream không hợp lệ; dịch vụ không sẵn sàng; gateway chờ upstream quá lâu. |

**Mốc hiểu bài:** với status `201`, `202`, `204` và `304`, người học phải nói được body có hay không và điều gì đã được xác nhận. Không đoán ý nghĩa nghiệp vụ chỉ từ status HTTP.

## 8. Nhóm F — headers, media type và content negotiation

Header là **metadata có ngữ nghĩa**; không phải các dòng chuỗi tùy tiện. Trong HTTP, **tên header không phân biệt chữ hoa/chữ thường**; `Content-Type` và `content-type` là cùng tên field về ngữ nghĩa. Giá trị phải tuân thủ quy tắc riêng của field.

| Header | Xuất hiện thường gặp | Cần nhớ |
|---|---|---|
| `Host` / `:authority` | Request | Host/authority theo phiên bản HTTP. |
| `Authorization` | Request | Credential; server vẫn phải kiểm tra quyền. |
| `Cookie` / `Set-Cookie` | Request / response | Cơ chế browser và ứng dụng duy trì session. |
| `Content-Type` | Request hoặc response có body | **Body đang gửi** có media type gì. |
| `Accept` | Request | **Response mong nhận** có media type gì. |
| `Accept-Language` / `Content-Language` | Request / response | Ngôn ngữ ưu tiên / ngôn ngữ representation. |
| `Accept-Encoding` / `Content-Encoding` | Request / response | Các content coding có thể nhận / đã áp dụng, ví dụ `gzip`. |
| `Cache-Control`, `ETag`, `If-None-Match` | Response, request có điều kiện | Cache và xác thực representation đã lưu. |
| `Location` | Response | URI chuyển hướng hoặc resource mới tạo, tùy status. |
| `Retry-After` | Response | Gợi ý thời điểm thử lại cho một số trường hợp phù hợp. |
| `traceparent` / request ID riêng | Trong các chặng phù hợp | Hỗ trợ liên kết log và tracing. |

**Content negotiation** là quá trình client cho biết representation nào chấp nhận được và server lựa chọn theo năng lực/chính sách. Ví dụ:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Response có thể dùng `Content-Type: application/json`, `Content-Language: vi` và `Content-Encoding: gzip`. Khi body được nén gzip, byte thật trên đường truyền **không còn là chuỗi JSON dễ đọc** cho đến khi được giải nén phù hợp.

Nếu server chọn các biến thể theo `Accept-Language` hoặc `Accept`, `Vary` cho cache biết header request nào ảnh hưởng đến lựa chọn. Trường hợp client không chấp nhận được media type response có thể dẫn đến `406 Not Acceptable`; còn request body gửi dạng server không hỗ trợ có thể nhận `415 Unsupported Media Type`.

**Mốc hiểu bài:** phân biệt rõ `Content-Type` với `Accept`; phân biệt “định dạng body” với “cách nén body” và “ngôn ngữ body”.

## 9. Nhóm F — cache, validator và conditional request

**Cache** giúp tái dùng representation theo các quy tắc HTTP, giảm số request tới origin và giảm thời gian chờ. Một response có thể có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "product-p42-v7"

{"id":"P-42","price":120000,"available":3}
```

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Freshness** | Trong khoảng thời gian cho phép, cache có thể tái sử dụng representation mà chưa cần hỏi origin theo quy tắc. |
| **`max-age=30`** | Chỉ thị về thời gian response được xem là fresh trong điều kiện cache thích hợp. |
| **`private`** | Cache riêng tư có thể lưu; shared cache không được lưu response đó. |
| **`public`** | Cho phép shared cache lưu nếu đáp ứng các điều kiện khác. |
| **`no-store`** | Yêu cầu cache không lưu request/response. |
| **`no-cache`** | **Không cấm lưu**; yêu cầu xác thực lại trước khi dùng bản đã lưu. |
| **ETag** | Validator cho một selected representation, dùng để kiểm tra thay đổi. |
| **Conditional request** | Request có điều kiện như `If-None-Match` hoặc `If-Match`. |

### Ví dụ xác thực lại cache

Client/cache lưu representation có ETag `"product-p42-v7"` và muốn kiểm tra:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-p42-v7"

```

Nếu representation được chọn vẫn phù hợp với validator, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v7"
Cache-Control: private, max-age=30

```

**`304` không có response body**; cache dùng lại body trước đó và cập nhật metadata phù hợp. Nếu representation đổi, server có thể trả `200 OK` kèm bản mới.

### Validator còn giúp tránh ghi đè

Ở thao tác cập nhật, client có thể dùng `If-Match: "product-p42-v7"` với `PUT/PATCH` khi hợp đồng hỗ trợ. Nếu resource đã được sửa và điều kiện không đạt, server có thể trả `412 Precondition Failed`. Đây là cơ chế chống *lost update*; nó khác ý định tái sử dụng body trong `GET` với `If-None-Match`.

**Cache không giữ hàng.** `GET` trả `available: 3` chỉ là dữ liệu tại thời điểm representation được tạo; `POST` đặt hàng phải xác nhận tồn kho hiện tại. Đừng biến một response có cache thành lời hứa nghiệp vụ.

**Mốc hiểu bài:** giải thích được vì sao `304` không có body và vì sao `no-cache` khác `no-store`.

## 10. Nhóm F — redirect và đường đi thực của một lời gọi

**Redirect** là response hướng client thực hiện request đến URI khác. Ví dụ:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v2/products/P-42

```

Các mã cơ bản:

| Status | Loại chuyển hướng | Method/body khi theo |
|---|---|---|
| `301 Moved Permanently` | Chuyển lâu dài | Một số client theo lịch sử có thể đổi `POST` thành `GET` |
| `302 Found` | Chuyển tạm | Một số client theo lịch sử có thể đổi `POST` thành `GET` |
| `303 See Other` | Xem tài nguyên kết quả khác | Thường dùng `GET` (hoặc `HEAD` khi thích hợp) |
| `307 Temporary Redirect` | Chuyển tạm | **Giữ method và body** |
| `308 Permanent Redirect` | Chuyển lâu dài | **Giữ method và body** |
| `304 Not Modified` | Cache validation | **Không** yêu cầu chuyển URL |

Một lời gọi ở cấp ứng dụng có thể dẫn tới nhiều HTTP request do redirect tự động. Proxy, CDN hoặc gateway cũng có thể xử lý request trước origin. Khi theo redirect, không được gửi token/cookie nhạy cảm sang origin mới không đáng tin.

**Mốc hiểu bài:** gặp `Location` phải nhìn **status đi kèm**, không tự hiểu mọi `Location` đều có nghĩa redirect; `Location` của `201 Created` thường xác định resource mới tạo.

## 11. Nhóm G — timeout, lỗi truyền tải, retry và idempotency

Một trong những sự phân biệt có giá trị nhất khi đọc log là: **client có nhận được HTTP response hay không?**

| Tình huống | Có status HTTP? | Hướng diễn giải |
|---|---|---|
| Server trả `404` | Có | Đích không được tìm thấy theo chính sách server. |
| Server trả `409` | Có | Xung đột trạng thái nghiệp vụ/tài nguyên theo hợp đồng. |
| Gateway trả `504` | Có | Gateway chờ upstream quá lâu; kết quả upstream có thể chưa rõ. |
| DNS không phân giải | Thường không | Lỗi trước khi có HTTP response. |
| TLS certificate không hợp lệ | Thường không | Lỗi bảo mật/kết nối; không phải status `401`. |
| TCP/QUIC kết nối bị ngắt | Có thể không | Không biết chắc phía server đã nhận/xử lý bao nhiêu. |
| Client timeout trước response | Có thể không | Không được kết luận chắc request chưa thực hiện. |

### Retry phải xét method và tác động nghiệp vụ

Giả sử client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: checkout-P42-501

{"sku":"P-42","quantity":2}
```

Server **đã ghi đơn** nhưng response `201 Created` bị mất trên đường truyền. Client chỉ thấy timeout. Nếu gửi lại `POST` mà server không có chống lặp, có thể **tạo hai đơn**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order API
    C->>S: POST /v1/orders + Idempotency-Key
    Note over S: Ghi đơn O-501 thành công
    S--xC: 201 Created bị mất
    Note over C: Timeout, trạng thái chưa rõ
    C->>S: Tra cứu kết quả theo mã tương quan nếu API hỗ trợ
    S-->>C: Xác nhận O-501 đã được tạo
```

**Idempotency key** là cơ chế do API thiết kế; chỉ có tác dụng khi server lưu/đối chiếu khóa và nội dung trong một phạm vi/thời hạn phù hợp. Không lấy việc client thêm một header tùy ý làm bảo đảm chống trùng. Gửi lại một `GET` thường an toàn hơn về ngữ nghĩa; `PUT` và `DELETE` có tính idempotent ở cấp method, nhưng vẫn cần xét tính đúng của dữ liệu và điều kiện nghiệp vụ.

**Retry/backoff/jitter:** khi cho phép thử lại, phải giới hạn số lần, giãn khoảng chờ tăng dần nếu phù hợp và thêm jitter để tránh dồn tải. Khi server trả `429` hoặc `503` cùng `Retry-After`, nên cân nhắc chỉ dẫn đó.

**Mốc hiểu bài:** sau timeout `POST`, trả lời “chưa biết” thay vì khẳng định “chưa tạo đơn”; đề xuất bước tra cứu trạng thái hoặc chống lặp theo hợp đồng.

## 12. Nhóm G — quan sát và debug theo từng tầng

Các công cụ quan sát không thay thế ngữ nghĩa HTTP, nhưng giúp xác minh điều thật sự xảy ra:

| Công cụ/từ khóa | Nhìn thấy gì | Giới hạn |
|---|---|---|
| **Browser Developer Tools → Network** | Request URL, method, status, headers, body, timing, cache/redirect | Không thể tự thấy toàn bộ xử lý nội bộ server. |
| **`curl -i`** | Response status, headers và body | Không giải thích mọi bước nghiệp vụ server. |
| **`curl -v`** | Chi tiết kết nối, TLS, request/response headers theo mức hỗ trợ | Có thể chứa token/cookie trong output, cần che khi chia sẻ. |
| **Application logs** | Xử lý nghiệp vụ, exception, validation, DB/downstream call | Phải cấu hình không lộ bí mật. |
| **Trace/request ID** | Liên kết các chặng qua gateway, service, worker | Cần truyền context đúng qua async/thread/hệ thống khác. |
| **Metrics** | Latency, throughput, error rate, saturation | Cần phân loại theo endpoint và loại lỗi. |

Khi thấy một request mất nhiều thời gian, đừng ngay lập tức đổ lỗi cho code Java server. Độ trễ có thể đến từ DNS, thiết lập kết nối, TLS, hàng đợi gateway, upstream, database, đọc body, cache revalidation hoặc các redirect trung gian.

**Mốc hiểu bài:** từ một lỗi “không tải được sản phẩm”, tìm được nó xảy ra ở lớp giao diện, request sai, status HTTP lỗi, body không đúng schema hay không có HTTP response.

## 13. Lộ trình học nền tảng theo thứ tự phụ thuộc

Học HTTP hiệu quả hơn khi đi từ **một lời gọi có thể giải thích được** đến **các cơ chế phụ thuộc vào lời gọi đó**. Lộ trình sau là đề xuất thứ tự, không bắt buộc mỗi bước phải kéo dài một khoảng thời gian cố định.

| Bước | Nội dung học | Điều cần biết từ bước trước | Sản phẩm tự kiểm tra |
|---|---|---|---|
| **1. Nhìn bức tranh client–server** | Client, server, API, resource/representation | Chưa cần | Vẽ được client → server → client và nêu ai gửi request. |
| **2. Phân tích URL/URI** | Scheme, host, port, path, query, fragment, endpoint | Hiểu resource | Tách được URL và viết request target phù hợp. |
| **3. Đọc request** | Method, header, body, `Content-Type`, `Accept` | URL/endpoint | Chú giải được một `GET` và một `POST`. |
| **4. Đọc response** | Status code, headers, body, schema | Request | Phân biệt `200/201/202/204/304/4xx/5xx`. |
| **5. Nối thành hành trình** | DNS, HTTPS, TLS, proxy, kết nối, HTTP versions | Đọc trọn request–response | Phân biệt giao thức HTTP với truyền tải. |
| **6. Hiểu representation và negotiation** | JSON, HTML, media type, language, encoding, `Vary` | Header/body | Giải thích được cùng URI có nhiều biến thể. |
| **7. Hiểu cache và điều kiện** | `Cache-Control`, `ETag`, `If-None-Match`, `304` | GET + response | Phân biệt response mới với body dùng lại từ cache. |
| **8. Hiểu redirect** | `Location`, `301/302/303/307/308` | Status + URI | Theo được chuỗi chuyển đích, không làm rò credential. |
| **9. Xử lý lỗi và retry** | Timeout, `429/503/504`, idempotency, backoff | Method + status + kết nối | Biết khi nào retry và khi nào phải tra cứu trạng thái. |
| **10. Thực hành tích hợp** | `curl`, DevTools, Java HttpClient, tracing | Toàn bộ các bước | Phân tích một trace hoàn chỉnh và giải thích mỗi quyết định client. |

Trong bước 5, không nhất thiết học toàn bộ frame định dạng HTTP/2 ngay; chỉ cần hiểu tại sao HTTP/2 có multiplexing mà method/status vẫn cùng ngữ nghĩa. Trong bước 9, không nên học retry chỉ bằng cách viết một vòng `for`; phải biết **tác động nghiệp vụ của method** trước.

### Vì sao thứ tự này quan trọng?

- Nếu chưa hiểu `Content-Type` và `Accept`, lỗi `406/415` dễ bị giải thích sai.
- Nếu chưa hiểu `GET` và representation, `ETag/304` có thể bị nhầm với một redirect hoặc một response JSON rỗng.
- Nếu chưa hiểu `POST` và `201/202`, một timeout có thể dẫn đến retry tạo trùng.
- Nếu chưa hiểu URL/origin, lời gọi HTTP qua proxy và CORS sẽ khó chẩn đoán.
- Nếu chưa hiểu status so với lỗi mạng, `504` và “client timeout” dễ bị gom thành một loại.

## 14. Thực hành xuyên suốt một ca sử dụng

Ta dùng một ví dụ tưởng tượng: khách mở sản phẩm `P-42` rồi đặt hai cuốn. Miền `api.shop.example` **được dùng cho tài liệu**, không phải máy chủ API thật.

### Bước A — đọc sản phẩm

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "product-p42-v7"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

**Câu cần trả lời:** resource nào được đọc? Path và query khác nhau ở đâu? `Content-Type` nói gì? `available: 3` có cam kết giữ ba sản phẩm không?

### Bước B — đặt hàng

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-P42-501

{"sku":"P-42","quantity":2}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","total":240000,"currency":"VND"}
```

**Câu cần trả lời:** đây là một request hay hai request so với bước A? `201` khẳng định gì? `Location` dùng làm gì? Vì sao `pending_payment` không phải thanh toán thành công?

### Bước C — xác thực cache

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "product-p42-v7"

```

Nếu response là `304 Not Modified`, **body mới không tồn tại trong response này**; cache dùng representation từ bước A. Nếu sản phẩm đã đổi, server có thể trả `200` kèm JSON và ETag mới.

### Bước D — mô phỏng lỗi để nghĩ cách xử lý

Giả sử lời gọi `POST` ở bước B **đã đến server và tạo đơn**, nhưng response bị mất. Client timeout. Người học phải đề xuất cách **tra cứu trạng thái đơn theo mã tương quan hoặc retry có idempotency thật ở server** thay vì cứ gửi lại `POST` với khóa mới.

### Bước E — suy luận từ status mà không suy diễn quá mức

Một số kết quả khác của cùng hệ thống:

| Nhận được | Điều biết | Không được kết luận |
|---|---|---|
| `404` khi GET sản phẩm | Không tìm thấy đích theo chính sách API | Hệ thống đã mất kết nối |
| `409` khi POST đơn | Có xung đột nghiệp vụ/trạng thái hiện tại | Request không tới server |
| `202` khi POST job báo cáo | Yêu cầu đã được tiếp nhận để xử lý | Báo cáo đã xuất xong |
| `304` khi GET có ETag | Validator khớp và có thể dùng lại cache | Server đã chuyển URI |
| `504` từ gateway | Gateway đã trả HTTP status chờ upstream quá lâu | Chắc chắn upstream chưa ghi dữ liệu |
| Lỗi TLS, không có HTTP status | Không nhận được HTTP response | Status là `500` hoặc `401` |

## 15. Thực hành `curl`: đọc thông điệp từ ngoài vào trong

Các lệnh sau **không kỳ vọng chạy được với miền `.example`**; thay bằng API thử nghiệm hợp lệ khi thực hành.

**Đọc response headers và body:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json'
```

**Quan sát kết nối/TLS và request/response:**

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

**Gửi JSON tạo đơn:**

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: checkout-demo-501' \
  --data '{"sku":"P-42","quantity":2}'
```

Tùy chọn `--data` làm `curl` mặc định dùng `POST`. Trước khi chạy trên môi trường có dữ liệu thật, cần hiểu tác động tạo đơn, xác thực và chính sách chống trùng.

**Đọc conditional request:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42?currency=VND' \
  -H 'If-None-Match: "product-p42-v7"'
```

**Đọc redirect:** không dùng `-L` lúc đầu để quan sát status `3xx` và `Location`. Khi cần theo chuyển hướng, `-L` có thể làm `curl` gửi thêm request; phải kiểm soát credential và method, nhất là với `POST`.

Trong `curl -v`, đầu ra có thể chứa Authorization/Cookie. **Không chia sẻ log thô có token hoặc dữ liệu cá nhân.** Khi công cụ báo một mã như `000` do không nhận HTTP response, đó **không phải status code HTTP**.

## 16. Thực hành Java: nhìn status trước khi đọc dữ liệu

Với Java 11 trở lên, `java.net.http.HttpClient` giúp học các khái niệm từ một lời gọi cụ thể:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpBasicsRoadmap {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.shop.example/v1/products/P-42?currency=VND"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status = " + response.statusCode());
        System.out.println("Version = " + response.version());
        System.out.println("Content-Type = " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("ETag = " +
            response.headers().firstValue("ETag").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println("Body = " + response.body());
        } else if (response.statusCode() == 304) {
            System.out.println("304 không có body; cần representation đã cache");
        } else {
            System.out.println("Đọc status và hợp đồng lỗi API");
        }
    }
}
```

**Hai loại lỗi khác nhau:**

- Nếu server trả `404/503`, Java HttpClient thông thường vẫn trả `HttpResponse` với mã HTTP để chương trình kiểm tra.
- Nếu DNS/TLS/kết nối thất bại, `send()` có thể ném exception trước khi có response; khi ấy không được tự gán `statusCode=500`.

Code minh họa không chứa token thật, xử lý ngoại lệ đầy đủ hoặc parse/validate schema JSON. Trong ứng dụng thực tế cần phân quyền, logging an toàn, timeout/retry phù hợp và kiểm tra body trước khi dùng.

### Chuyển sang bất đồng bộ có đổi ý nghĩa HTTP không?

Không. Java `client.sendAsync(...)` trả `CompletableFuture` để client không phải chặn ngay thread gọi; HTTP method/status/headers vẫn giữ nguyên. Một API cũng có thể trả `202 Accepted` để báo **xử lý nghiệp vụ nền**. Đây là hai loại “async” khác nhau: cách client chờ và cách server hoàn thành nghiệp vụ.

## 17. Lộ trình đọc một request thất bại

Khi tích hợp không hoạt động, dùng sơ đồ chẩn đoán:

```mermaid
flowchart TD
    A["Thao tác không cho kết quả mong muốn"] --> B{"Có thấy request được tạo?"}
    B -- "Không" --> C["Kiểm tra UI event, logic client, cache/service worker"]
    B -- "Có" --> D{"Có HTTP response/status?"}
    D -- "Không" --> E["Kiểm tra DNS, TLS, kết nối, timeout, CORS/đọc response"]
    D -- "Có" --> F{"Status thuộc nhóm nào?"}
    F -- "2xx" --> G["Kiểm tra Content-Type, body, schema và trạng thái nghiệp vụ"]
    F -- "3xx" --> H["Kiểm tra Location, redirect hoặc ETag/cache 304"]
    F -- "4xx" --> I["Kiểm tra request, quyền, format, điều kiện, rate limit"]
    F -- "5xx" --> J["Kiểm tra gateway/upstream, log, retry policy"]
    E --> K["Đánh giá khả năng tác động đã xảy ra trước khi retry POST"]
```

Sơ đồ là công cụ định hướng. Trên browser, lỗi CORS có thể làm JavaScript không đọc được response dù request đã tới server; cần quan sát cả Network panel và log server để kết luận.

**Nếu có status `2xx` nhưng UI vẫn lỗi**, hãy kiểm tra schema JSON, body rỗng hay không, parse exception, quyền truy cập và trạng thái nghiệp vụ. **Nếu timeout trên `POST`**, cần tra cứu trạng thái thay vì mặc định gửi lại.

## 18. Bảng các cặp thuật ngữ dễ bị lẫn

| Cặp thuật ngữ | Ranh giới cần nhớ |
|---|---|
| **HTTP / HTTPS** | HTTPS dùng ngữ nghĩa HTTP nhưng bảo vệ dữ liệu trên kết nối bằng TLS/QUIC. |
| **HTTP / REST** | HTTP là giao thức; REST là phong cách kiến trúc, không bắt buộc JSON. |
| **API / endpoint** | API là hợp đồng giao diện; endpoint là điểm vào cụ thể của một thao tác/tài nguyên. |
| **Resource / representation** | Resource là đối tượng được định danh; representation là nội dung mô tả trạng thái của nó. |
| **URI / URL** | URI định danh; URL thường xác định cách truy cập resource. |
| **URL / method** | URL xác định đích; method mô tả ý định thao tác. |
| **Path / query / fragment** | Path và query góp phần chọn đích/biến thể theo hợp đồng; fragment không được gửi trong HTTP request. |
| **Request header / response header** | Header có ngữ nghĩa trong **thông điệp chứa nó**, ví dụ `Content-Type` request và response khác nhau. |
| **`Content-Type` / `Accept`** | Kiểu **body đang gửi** so với kiểu **response muốn nhận**. |
| **HTTP status / business status** | `201` là trạng thái HTTP; `pending_payment` là trạng thái đơn hàng. |
| **`201` / `202`** | Đã tạo tài nguyên so với mới tiếp nhận yêu cầu để xử lý. |
| **`204` / `304`** | Thành công không body so với validator cache khớp và không có body. |
| **`401` / `403`** | Credential hợp lệ/chưa hợp lệ so với bị từ chối quyền. |
| **`404` / lỗi DNS** | `404` là HTTP response; lỗi DNS thường xảy ra trước response. |
| **`504` / client timeout** | `504` là status do gateway trả; timeout client có thể không có status. |
| **`no-cache` / `no-store`** | Có thể lưu nhưng phải xác thực lại, so với yêu cầu không lưu. |
| **`304` / `307`** | Xác thực lại cache so với redirect tạm thời. |
| **Stateless HTTP / session ứng dụng** | HTTP không tự duy trì session bắt buộc; ứng dụng vẫn có thể dùng cookie/token và session store. |
| **Connection reuse / nghiệp vụ cùng phiên** | Tái dùng socket không tự làm các request có cùng quyền hay transaction. |
| **Async client / async job** | Không chặn thread khi chờ so với server xử lý công việc nền. |
| **Idempotent / exactly once** | Lặp có tác động mong muốn tương đương không phải bảo đảm chỉ xử lý một lần ở mọi tầng. |

## 19. Bài tập tự kiểm tra theo thứ tự học

### Phần A — nhận dạng

1. Trong `GET /v1/products/P-42 HTTP/1.1`, phần nào là method, phần nào là target?
2. Với `https://api.shop.example/v1/products/P-42?currency=VND#details`, server có nhận fragment `#details` không?
3. Một sản phẩm có thể được trả JSON và HTML từ cùng URI không? Trong trường hợp đó có nhất thiết là hai resource?
4. Server trả `Content-Type: application/json`, client đã gửi `Accept: application/json`. Hai header diễn đạt cùng một hướng dữ liệu hay khác nhau?

### Phần B — đọc kết quả

5. Server trả `201 Created` với `{"status":"pending_payment"}`. Đơn đã thanh toán chưa?
6. Client nhận `304 Not Modified`. Có body JSON mới để parse không?
7. Server trả `202 Accepted` kèm `jobId`. Công việc đã hoàn tất hay chưa biết?
8. Redirect `307` khác `303` ở điều gì cần nhớ khi request ban đầu là `POST`?

### Phần C — vận hành

9. Client timeout khi gửi `POST`, không nhận HTTP status. Có thể biết chắc đơn chưa tạo không?
10. Tại sao dùng `sendAsync()` không có nghĩa lời gọi đang chạy HTTP/2?
11. Browser và API khác origin; browser gửi `OPTIONS` trước `POST`. Có phải client đã tạo hai đơn?
12. Cache nhận `max-age=30` và `ETag`. Tại sao dữ liệu tồn kho hiển thị vẫn có thể khác trạng thái khi đặt hàng?

### Gợi ý đáp án

1. `GET` là method; `/v1/products/P-42` là target; `HTTP/1.1` là phiên bản biểu diễn request line.
2. Không. Fragment không đi trong request HTTP.
3. Có thể có hai representation cho **một resource** nếu server hỗ trợ và hợp đồng định nghĩa vậy.
4. Khác nhau: `Accept` là kiểu response mong nhận; `Content-Type` response mô tả body server đã trả.
5. Chưa thể nói đã thanh toán. `201` xác nhận resource đơn đã tạo, `pending_payment` vẫn chờ thanh toán.
6. Không. `304` không mang body; dùng representation đã cache.
7. Chưa biết kết quả cuối; `202` chỉ xác nhận đã tiếp nhận xử lý.
8. `307` giữ method/body khi đi theo; `303` thường dẫn tới request `GET` lấy tài nguyên khác.
9. Không. Server có thể đã tạo đơn nhưng response bị mất; cần tra cứu/chống trùng.
10. `sendAsync()` là API bất đồng bộ ở client; phiên bản HTTP được chọn ở tầng giao thức/kết nối.
11. Không. `OPTIONS` có thể là CORS preflight; nó không phải lệnh tạo đơn `POST`.
12. Cache phản ánh representation được lưu, không khóa tồn kho; server cần xác nhận lại khi xử lý `POST`.

## 20. Checklist đánh giá đã nắm nền tảng HTTP

Tự đánh dấu từng năng lực khi đã giải thích được bằng **một thông điệp thực tế**, không chỉ nhắc lại định nghĩa:

- [ ] Xác định đúng ai là client và server **của từng chặng**, kể cả gateway và lời gọi microservice.
- [ ] Phân biệt API, endpoint, resource, representation, HTTP, HTTPS và REST.
- [ ] Tách URL thành scheme, host, port, path, query và fragment; biết fragment không được gửi.
- [ ] Đọc được request line HTTP/1.1, method, target, headers, dòng trống và body.
- [ ] Giải thích `GET/HEAD/POST/PUT/PATCH/DELETE`, safe và idempotent.
- [ ] Đọc status `1xx–5xx`, đặc biệt `200/201/202/204/304/401/403/404/409/429/502/503/504`.
- [ ] Phân biệt `Content-Type`, `Accept`, content encoding, language và `Vary`.
- [ ] Giải thích `Cache-Control`, `ETag`, `If-None-Match` và body được dùng lại khi `304`.
- [ ] Theo được redirect `301/302/303/307/308` và kiểm soát chuyển credential.
- [ ] Phân biệt HTTP/1.1, HTTP/2, HTTP/3, HTTPS/TLS và tái sử dụng kết nối.
- [ ] Phân biệt status HTTP với lỗi truyền tải **không có response**.
- [ ] Biết vì sao timeout `POST` gây kết quả mơ hồ và khi nào cần idempotency key.
- [ ] Dùng `curl`/DevTools/Java HttpClient đọc một cặp request–response và ghi được đường đi xử lý.
- [ ] Chọn được mô hình hỏi–đáp thông thường hoặc `202` + job/polling khi công việc kéo dài.

**Điểm cần ghi nhớ:** học HTTP theo **hành trình thông điệp**, từ “ai gọi tài nguyên nào?” → “request có method/header/body gì?” → “đi qua kết nối và server nào?” → “response có status/header/representation gì?” → “cache, redirect, content negotiation và lỗi mạng ảnh hưởng ra sao?” Mỗi nhóm thuật ngữ là một phần của cùng bức tranh. Khi có khả năng đọc chính xác từng lượt request–response và phân biệt rõ ngữ nghĩa giao thức với trạng thái nghiệp vụ, bạn đã có nền tảng để thiết kế, tích hợp và gỡ lỗi hệ thống client–server an toàn.
