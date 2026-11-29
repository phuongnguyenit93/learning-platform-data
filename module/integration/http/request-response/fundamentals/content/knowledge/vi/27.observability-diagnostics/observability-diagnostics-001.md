# Ghi nhận phương thức, đường dẫn, trạng thái, dung lượng và thời gian xử lý

Một khách hàng báo rằng “API tải hóa đơn mất 12 giây và đôi khi trả lỗi”. Dashboard cho thấy HTTP status `200` và thời gian xử lý controller chỉ `80 ms`. Có phải khách hàng nhầm? Chưa chắc: proxy có thể chờ upstream, client có thể tải tệp lớn qua mạng chậm, phản hồi có thể bị ngắt sau khi status `200` đã gửi, hoặc số liệu controller đơn giản không đo hết hành trình HTTP.

Để chẩn đoán đúng, mỗi request–response cần có **một bản ghi quan sát có ngữ nghĩa rõ ràng**: phương thức HTTP, đường dẫn hoặc route đã xử lý, status cuối quan sát được, dung lượng ở đúng điểm đo và khoảng thời gian được đo từ đâu đến đâu. Bản ghi này thường gọi là *HTTP access log* hoặc *request summary event*. Nó bổ sung cho metrics và distributed tracing, không thay thế chúng.

Bài thuộc chương **Quan sát và chẩn đoán** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, với mục tiêu hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời phân tích cache, redirect, content negotiation và lỗi truyền tải. Trọng tâm bài này không chỉ là “ghi ra năm giá trị”, mà là **định nghĩa, thu thập, bảo vệ và diễn giải năm nhóm tín hiệu đó để giải thích hành vi thực tế của client–server**.

Sau bài học, bạn có thể:

- Thiết kế bản ghi HTTP theo cấu trúc cho **method, route/path, status, byte counts và duration**.
- Phân biệt **raw URL**, **path**, **query string**, **route template** và **upstream path**; tránh lộ dữ liệu nhạy cảm hoặc bùng nổ metric cardinality.
- Phân biệt **status đã gửi**, **status ứng dụng định trả**, **informational `1xx`**, trạng thái tại proxy và lỗi truyền tải không có final status.
- Hiểu vì sao `Content-Length` không luôn bằng số byte thực nhận/gửi, nhất là khi streaming, compression, `206` hoặc kết nối bị ngắt.
- Đo latency theo từng đoạn, đọc p50/p95/p99, request rate và error rate mà không đánh đồng các phép đo.
- Dùng access logs tại proxy, Spring MVC request logs, Micrometer và OpenTelemetry theo đúng vai trò từng tầng.
- Áp dụng correlation IDs, trace/span IDs, sampling, redaction và giới hạn cardinality.
- Xây dựng bảng điều tra và bài kiểm thử cho `200`/`206`/`304`/`404`/`500`, timeout, redirect, cache hit và client disconnect.

## 1. Vì sao phải thống nhất nghĩa của một bản ghi HTTP?

Hãy xem dòng log sau:

```text
GET /v1/files/f-42/download 200 1048576 12000
```

Nó có vẻ cung cấp đủ năm giá trị, nhưng vẫn thiếu những câu hỏi thiết yếu:

- `GET` là method client gửi tới gateway, hay method proxy sử dụng khi gọi origin?
- `/v1/files/f-42/download` là path gốc hay path đã rewrite?
- `200` là status client thật sự nhận được hay chỉ là status controller **dự kiến**?
- `1048576` là byte request, response, file gốc, payload sau giải nén, hay tất cả byte trên mạng?
- `12000` là **microsecond**, **millisecond** hay một đơn vị khác? Tính từ lúc nào đến lúc nào?
- Đây là bản ghi của **một request** hay đã gộp nhiều retries/hops?
- Client có nhận hết body không, hay ngắt giữa chừng sau khi server phát headers?

Nếu không có schema và điểm đo, dashboard có thể trình bày những con số đúng cú pháp nhưng sai ý nghĩa.

### 1.1. Định nghĩa tối thiểu của một request summary

| Nhóm | Field ví dụ do hệ thống tự định nghĩa | Định nghĩa cần công bố |
|---|---|---|
| Method | `http.method` | Method của request **được chặng này nhận**. |
| Route | `http.route` | **Route template** đã match, như `/v1/files/{id}`; có thể không xác định. |
| Path | `url.path` | Path thực của request đã được xử lý/redact; có thể chứa ID nhạy cảm. |
| Status | `http.response.status_code` | Final HTTP response status **quan sát được** tại chặng đo, nếu có. |
| Request bytes | `http.request.body.bytes_received` | Số byte request content thực nhận ở **điểm đo đã nêu**. |
| Response bytes | `http.response.body.bytes_sent` | Số byte response content thực gửi từ **điểm đo đã nêu**. |
| Duration | `http.server.duration_ms` | Khoảng thời gian tính từ **mốc bắt đầu đến mốc kết thúc xác định**. |
| Correlation | `trace_id`, `request_id` | Dùng nối các sự kiện có liên quan, không phải tín hiệu thay cho status. |

Những tên như `http.request.body.bytes_received` ở bảng là **ví dụ schema nội bộ**, không phải lời khẳng định tất cả đều là thuộc tính OpenTelemetry chính thức. Khi dùng OpenTelemetry semantic conventions, phải theo **đúng phiên bản schema** và tên thuộc tính mà instrumentation đang hỗ trợ.

### 1.2. Log, metric và trace phục vụ những câu hỏi khác nhau

| Hình thức | Mạnh ở đâu? | Điểm cần lưu ý |
|---|---|---|
| **Structured access log** | Điều tra từng request, xem các field cùng lúc. | Khối lượng lớn, dữ liệu nhạy cảm, cần retention và search. |
| **Metrics** | Tốc độ yêu cầu, phân phối latency, error rates, byte throughput qua thời gian. | Không nên gắn raw URL/user ID vào labels gây cardinality nổ. |
| **Distributed tracing** | Liên kết gateway → service → database → object storage. | Traces có thể bị sampling, không thay thế số đếm metrics đầy đủ. |
| **Application events** | Trạng thái nghiệp vụ như upload accepted/committed. | Không thể suy HTTP body đã được truyền chỉ từ một business event. |

Một hệ thống vận hành tốt thường kết hợp cả ba: **metrics phát hiện**, **traces định vị**, **logs giải thích**. Đừng cố nhét toàn bộ body/header vào log để “có đủ dữ liệu”.

### 1.3. Một request có thể tạo nhiều bản ghi ở nhiều hop

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / CDN
    participant A as Java API
    participant D as Database / Storage
    C->>G: GET /v1/files/42
    G->>A: GET /internal/files/42
    A->>D: Read metadata/content
    D-->>A: Object data
    A-->>G: HTTP 200 + body
    G-->>C: HTTP 200 + body
    Note over G: access log gateway
    Note over A: HTTP server log + app spans
```

Gateway và API có thể ghi **cùng một giao dịch logic** nhưng hai request khác nhau theo điểm nhìn; retry của proxy còn có thể tạo **nhiều request tới origin** cho một request client. Vì vậy số đếm tại gateway và origin **không bắt buộc bằng nhau**.

## 2. Ghi nhận phương thức HTTP đúng nghĩa

Method là một phần của request semantics, không chỉ một chuỗi trang trí. `GET` thường đọc representation; `HEAD` lấy metadata mà không gửi response content; `POST` có thể tạo hành động; `PUT`/`PATCH` thay đổi trạng thái theo API; `DELETE` yêu cầu xóa. Cùng một path nhưng method khác nhau có thể ánh xạ tới hai handlers, quota và SLO khác nhau.

### 2.1. Dùng method mà chặng quan sát thực nhận

Ví dụ gateway nhận:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"A-10","quantity":1}
```

Gateway nên ghi `method=POST`. Nếu request bị redirect và client phát một request mới tới URL khác, **bản ghi tiếp theo** có thể mang method khác tùy redirect status và hành vi user agent. Không đổi method của request đầu tiên chỉ vì request sau đã được tạo.

### 2.2. Method có phân biệt chữ hoa/chữ thường

HTTP methods là token **case-sensitive** theo RFC 9110; phương thức phổ biến dùng chữ in hoa. Không âm thầm chuẩn hóa mọi unknown method thành `GET` hoặc gán một request `get` như thể chắc chắn tương đương `GET`.

### 2.3. Tránh nhầm method thực với method “đã override”

Một số ứng dụng web dùng convention như `X-HTTP-Method-Override` hoặc field form để mô phỏng `PUT`/`DELETE`. Nếu hệ thống hỗ trợ điều đó, nên tách:

```json
{
  "wire_method": "POST",
  "application_effective_method": "DELETE",
  "route": "/v1/items/{id}"
}
```

Không gộp hai nghĩa thành một field mơ hồ. Nếu không có cơ chế override trong hệ thống, đừng tự giả định nó tồn tại.

### 2.4. `HEAD` và `GET` không có byte body giống nhau

`HEAD /files/report.pdf` có thể trả `Content-Length: 1048576` mô tả lượng content của một GET tương ứng, nhưng **HEAD response không có message content**. Nếu access log ghi 1 MiB “bytes sent” cho HEAD chỉ vì đọc `Content-Length`, metric egress đã sai.

### 2.5. Không gắn method không kiểm soát vào metrics

Với methods chuẩn, label method có tập giá trị nhỏ. Với một request gửi chuỗi method lạ/hệ thống tự định nghĩa, instrumentation nên chọn chính sách giới hạn cardinality (ví dụ `_OTHER` hoặc một danh sách được phép) thay vì tạo vô hạn time series từ token do client điều khiển. Với logs, vẫn có thể lưu method đã được validate/escape ở phạm vi bảo mật phù hợp.

## 3. Đường dẫn: raw URL, path, query và route template

HTTP target có nhiều dạng hiển thị và được proxy/server chuyển đổi. Với request thông thường:

```http
GET /v1/users/573/orders?limit=20&token=SECRET HTTP/1.1
Host: api.example.test

```

Ta cần phân biệt:

| Giá trị | Ví dụ | Nên dùng để làm gì? |
|---|---|---|
| Scheme | `https` | Phân biệt transport/origin khi cần; phải xác định điểm tin cậy qua proxy. |
| Host/authority | `api.example.test` | Xác định virtual host; kiểm tra trust nếu dùng forwarded headers. |
| **Path** | `/v1/users/573/orders` | Truy vết request cụ thể; có thể chứa ID/PII. |
| **Query string** | `limit=20&token=SECRET` | Có thể chứa bí mật; **không log nguyên văn theo mặc định**. |
| **Route template** | `/v1/users/{userId}/orders` | Nhóm metrics, SLO, logs ít nhạy cảm và cardinality thấp. |
| Rewritten upstream path | `/internal/orders/user/573` | Chỉ đúng tại chặng đã rewrite; không phải target gốc. |

### 3.1. Ưu tiên route template cho metrics

Nếu client yêu cầu:

```text
/v1/users/1/orders
/v1/users/2/orders
/v1/users/99881/orders
```

mà metric label dùng raw path, mỗi user ID tạo time series riêng. Hệ thống lớn sẽ mất kiểm soát cardinality. Thay vào đó:

```text
http_route="/v1/users/{userId}/orders"
```

Nhờ vậy một route có thể được tổng hợp request rate, p95 latency, 4xx/5xx và bytes mà không lộ từng user ID.

### 3.2. Không tìm được route template thì làm gì?

Request 404 có thể không match bất kỳ route nào; request bị WAF/ingress chặn thậm chí chưa tới Spring MVC. Đừng tự đoán route bằng cách thay số thành `{id}` hoặc đặt raw URL làm fallback trong metrics.

Tùy schema, có thể **bỏ trống route**, dùng nhãn bounded `unmatched` hoặc tên route được gateway áp dụng. Trong **access log bảo mật**, có thể giữ sanitized path nếu cần điều tra và đã đánh giá rủi ro.

### 3.3. Cần biết path đã decode/normalize ở đâu

Các giá trị khác nhau:

```text
/files/a%2Fb
/files/a/b
/files//a
/files/../admin
```

Proxy, servlet container và router có thể áp các quy tắc decoding, canonicalization và normalization khác nhau. **Không xem mọi chuỗi này chắc chắn đại diện cùng một route**, và không suy quyết định authorization từ path trong log thay vì route/access check thực.

Nếu hệ thống cần ghi path để điều tra bảo mật, nên biết field đó là **raw request target**, **URI path đã normalize**, hay **route pattern**. Không ghi một field tên `path` rồi đổi nghĩa tùy đội triển khai.

### 3.4. Query string, signed URL và dữ liệu nhạy cảm

Query có thể chứa:

- OAuth code, token/session identifiers trong legacy flows;
- Signed URL hoặc access signature;
- Email, số điện thoại, tên tệp hoặc số tài khoản;
- Search text, địa chỉ, thông tin sức khỏe;
- Filter nghiệp vụ cho dữ liệu nội bộ.

Vì vậy **log raw `?query` theo mặc định là rủi ro**. Ưu tiên route template, hoặc allowlist **tên** tham số không nhạy cảm nếu thật sự cần, không dump toàn bộ giá trị. Đừng log `Authorization`, `Cookie`, `Set-Cookie` hoặc request body để giải bài toán ghi phương thức–đường dẫn–status.

### 3.5. Redirect tạo nhiều đường dẫn và có thể thay method

Ví dụ một client GET:

```text
GET /downloads/latest   → 302 Location: /downloads/v8
GET /downloads/v8       → 200 full content
```

Đây là **hai HTTP requests** với hai bản ghi status khác nhau. Nếu một metric tính cả 302 vào “download thành công”, phải ghi rõ định nghĩa; nếu muốn đo trải nghiệm người dùng *từ khi nhấn tải đến khi có đủ byte*, cần một đo lường end-to-end hoặc client-side, không chỉ latency của request redirect đầu.

## 4. Trạng thái HTTP: log status nào và từ chặng nào?

Status code là tín hiệu **HTTP response**, không phải kết luận nghiệp vụ toàn diện. `200` có nghĩa request thành công về HTTP semantics tại thời điểm trả response, nhưng chưa chắc client đã nhận đủ body hay file đã kiểm tra checksum. `404` có thể phát từ router, API hoặc CDN. Cùng một lỗi có thể thành status khác tại gateway.

### 4.1. Nên ghi final status, không lấy `100 Continue` làm kết quả

Một upload có thể nhận:

```http
HTTP/1.1 100 Continue

HTTP/1.1 201 Created
Content-Type: application/json

{"id":"f-42"}
```

`100 Continue` là **informational response**, còn `201 Created` là **final response status**. Với HTTP access summary, status chính cần thể hiện **`201`**, đồng thời có thể đo event informational `100` riêng nếu cần.

### 4.2. Phân nhóm status nhưng giữ mã gốc

| Nhóm | Ví dụ | Ý nghĩa quan sát |
|---|---|---|
| `1xx` | `100 Continue`, `103 Early Hints` | Informational, không phải final result thông thường. |
| `2xx` | `200`, `201`, `204`, `206` | Thành công về HTTP; vẫn cần kiểm tra business outcome và transfer completeness. |
| `3xx` | `301`, `302`, `304`, `307`, `308` | Redirect hoặc cache validation; `304` không có response content. |
| `4xx` | `400`, `401`, `403`, `404`, `408`, `413`, `416`, `429` | Client request hoặc precondition/policy; không phải tất cả đều do user cố ý sai. |
| `5xx` | `500`, `502`, `503`, `504` | Server/gateway không đáp ứng được; cần đối chiếu chặng phát và thời gian. |

Thực tế cần **phân tích theo từng status**: `404` do crawler quét URI khác với `429` do quota, `416` do Range nằm ngoài file, hoặc `401` vì token hết hạn.

### 4.3. Status ứng dụng định trả và status thực quan sát có thể khác

Các tình huống:

1. Controller trả `200`, nhưng gateway timeout và client nhận `504`.
2. Origin trả `500`, gateway chuyển thành trang lỗi tùy policy.
3. Application đã gửi headers `200`, rồi stream body ngắt vì lỗi I/O; status **không thể đổi thành `500`** trong cùng response đã commit.
4. Client hủy trước response; access log có thể ghi một mã **riêng của proxy** (ví dụ nginx `499`), không phải status được chuẩn hóa trong HTTP.
5. TLS handshake thất bại trước request HTTP: **không có final HTTP status** để ghi.

Vì vậy nên có **`observer=ingress|origin|client`** hoặc thông tin tương đương. Không gộp status từ các chặng mà không giải thích nguồn.

### 4.4. Khi không có final status: dùng outcome riêng

Một log có thể ghi:

```json
{
  "method": "GET",
  "http_route": "/v1/files/{id}",
  "response_status": null,
  "transport_outcome": "connection_reset_before_headers",
  "observer": "client"
}
```

`null` và `transport_outcome` là **schema ứng dụng**, không phải mã HTTP mới. Đừng tạo `status=0` hoặc `500` rồi gộp vào error rate như thể đã có response `500`, trừ khi hệ thống định nghĩa rõ một nhãn ngoài giao thức và tách khỏi HTTP status.

### 4.5. Cùng request nhưng khác trạng thái ở upstream

```text
Client → Gateway: GET /v1/reports
Gateway → Origin: GET /internal/reports
Origin → Gateway: 200 sau 3 giây
Gateway → Client: 504 sau deadline 2 giây
```

Trong tình huống phụ thuộc implementation và timeout config, gateway có thể đã chấm dứt chờ trước khi origin trả xong. **Gateway log 504 và origin log 200 không tự mâu thuẫn**: chúng đo hai response khác nhau ở hai hop với deadline khác nhau. Dùng correlation/trace ID và timestamps để ghép bối cảnh.

## 5. “Dung lượng” nào: header công bố hay số byte thực?

Một request–response có thể liên quan nhiều kích thước: request line + headers, request body, decoded request body, response headers, response body, representation đầy đủ, network framing và bytes ứng dụng thực ghi. **Không thể dùng một field `size` để đại diện tất cả.**

### 5.1. Nên định nghĩa các số đo riêng biệt

| Field minh họa | Phạm vi byte và điểm đo | Điều cần tránh |
|---|---|---|
| `request_content_length_declared` | Giá trị `Content-Length` của request, nếu hợp lệ và hiện diện. | Không gọi đây là “bytes thực nhận”. |
| `request_body_bytes_received` | Số byte request content chặng đo thực nhận/giải framing. | Không tự cộng request headers. |
| `request_total_bytes_received` | Nếu instrumentation hỗ trợ: request line/headers/body ở ranh giới được định nghĩa. | Không đồng nhất với decoded body. |
| `request_body_bytes_decoded` | Byte sau application content decoding, nếu có. | Không coi là wire bytes khi gzip. |
| `response_content_length_declared` | `Content-Length` của response, nếu có và có ý nghĩa. | Không dùng nó làm egress thực tế. |
| `response_body_bytes_sent` | Content bytes được đo là đã gửi tại proxy/server. | Không mặc định client đã lưu hết. |
| `response_total_bytes_sent` | Bytes response bao gồm những thành phần mà implementation đo. | Không so trực tiếp với app body bytes. |
| `representation_total_bytes` | Tổng bytes của selected representation khi biết. | Với `206`, không nhầm với độ dài body trả lần này. |
| `client_file_bytes_written` | Byte ứng dụng client ghi thành công vào file. | Không đồng nhất với bytes server định gửi. |

Các tên ở bảng là **schema gợi ý**. Để báo cáo nhất quán, mỗi số đo phải có đơn vị **byte** và **điểm đo rõ ràng**: edge, origin hay client; trước/sau giải nén; trước/sau HTTP framing; thực nhận, thực gửi hay chỉ được công bố.

### 5.2. `Content-Length` không phải bộ đếm thực truyền

Ví dụ server gửi:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576

[server dự định gửi 1 MiB nhưng kết nối ngắt sau 262144 byte]
```

`Content-Length: 1048576` là **độ dài content được khai báo** của response hoàn chỉnh. Nếu connection bị ngắt, byte client nhận có thể chỉ **262.144 byte**. Một access log ghi đơn thuần `response_content_length_declared=1048576` không chứng minh transfer đã hoàn thành.

Vì vậy, khi chẩn đoán truncated download, cần cả:

- **Độ dài kỳ vọng** theo `Content-Length`/`Content-Range` nếu có.
- **Số byte thực ghi/nhận** từ điểm quan sát có thể đo.
- **Outcome** stream có hoàn thành, client cancel hay transport reset.
- **Integrity** hoặc checksum của file khi contract yêu cầu.

### 5.3. `HEAD` và `304`: metadata không có nghĩa đã gửi body

`HEAD` có thể trả `Content-Length` thể hiện kích thước nội dung GET tương ứng, nhưng response `HEAD` **không có content**. `304 Not Modified` cũng **không mang message content**, dù response có thể chứa metadata cho cached representation trong những điều kiện của HTTP.

Nếu dashboard tính response egress từ `Content-Length` thay vì byte count thực, request HEAD/304 có thể bị tính thành hàng GiB “đã tải”.

### 5.4. `206 Partial Content`: độ dài đoạn khác total representation

Ví dụ:

```http
GET /files/archive.zip HTTP/1.1
Host: api.example.test
Range: bytes=400-999

```

Response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/zip
Content-Range: bytes 400-999/1000
Content-Length: 600

[đúng 600 byte của selected representation]
```

| Thông số | Giá trị | Ngữ nghĩa |
|---|---:|---|
| `Content-Range` total | 1.000 byte | Tổng độ dài **selected representation**. |
| `Content-Range` interval | 400–999 | Vị trí byte thực được chọn. |
| `Content-Length` | 600 byte | Độ dài **response content lần này**. |
| `response_body_bytes_sent` | Có thể 600 nếu truyền đủ | Byte được chặng đo ghi nhận là đã gửi. |

Nếu response `206` chứa nhiều đoạn dưới dạng `multipart/byteranges`, **response body còn có MIME boundaries/part headers**; độ dài body không đơn giản bằng tổng các đoạn hữu ích.

### 5.5. `416`: total resource khác error body

Một response có thể là:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`1000` mô tả chiều dài selected representation, còn `0` mô tả response content của lỗi này. Nếu metric egress hoặc request size lấy `Content-Range` total làm số byte đã gửi, dashboard sẽ sai.

### 5.6. Compression tạo nhiều kích thước hợp lệ

Giả sử server có identity representation dài **100 KiB**, nén thành gzip representation **20 KiB**:

| Tầng quan sát | Số byte giả định | Vì sao khác? |
|---|---:|---|
| Byte identity trước content coding | 102.400 | Dữ liệu chưa nén. |
| Byte gzip representation | 20.480 | Đã content-encode. |
| Byte response headers/framing | Thêm overhead | Có trường HTTP và framing theo phiên bản. |
| Byte ứng dụng client nhận sau tự giải nén | Có thể 102.400 | Client library decode trước khi trao dữ liệu cho code. |

Không so `Content-Length` của gzip response với số byte **sau giải nén** rồi kết luận “thiếu 80 KiB” khi hệ thống thực sự truyền đầy đủ gzip representation. Ngược lại, nếu bộ giải nén tạo 10 GiB từ 1 MiB nén, cần **giới hạn decoded bytes** để tránh compression bomb; access log encoded bytes không phản ánh đầy đủ chi phí.

### 5.7. HTTP/1.1 chunked và HTTP/2/3 DATA frames

HTTP/1.1 có thể gửi response với `Transfer-Encoding: chunked`; các chunk sizes, CRLF và trailer là **framing**, không phải byte của representation sau khi decoding transfer coding. HTTP/2/3 dùng DATA frames, **không dùng `Transfer-Encoding: chunked`**.

Do đó:

- Byte count của body trong ứng dụng **không nhất thiết bằng** bytes network/proxy tính.
- `Content-Length` có thể vắng mặt dù content đã truyền hoàn chỉnh.
- Bộ đếm ở origin và CDN có thể khác khi proxy thay content coding, cache hoặc gửi thêm headers.
- Không suy response đầy đủ chỉ từ status `200` hoặc số DATA frames.

### 5.8. `Content-Digest` và `Repr-Digest` giúp gì?

RFC 9530 định nghĩa `Content-Digest` cho **message content** và `Repr-Digest` cho **selected representation**. Chúng có thể giúp kiểm tra integrity khi được hỗ trợ và sử dụng đúng tập byte. Với `206`, digest của message content có thể chỉ bao phủ phần được gửi, không phải file đầy đủ.

**Digest không thay byte count trong access logs**: hash có thể xác thực nội dung trong hợp đồng thích hợp, còn metrics byte giúp hiểu lưu lượng, quota và lỗi truyền. Cũng không coi một digest từ nguồn không đáng tin là chữ ký xác thực publisher.

## 6. Thời gian xử lý: xác định mốc bắt đầu và kết thúc

Từ `method`, `path`, `status` và `bytes` vẫn chưa đủ để trả lời “API chậm ở đâu?”. Cần định nghĩa **điểm bắt đầu và điểm kết thúc** của `duration` tại mỗi chặng.

### 6.1. Hành trình thời gian có nhiều phần

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant E as Gateway
    participant A as Java API
    participant S as Database / Storage
    C->>E: Network + TLS + request headers/body
    E->>A: Forward request
    A->>S: Query / load object
    S-->>A: Data
    A-->>E: Response headers + streaming body
    E-->>C: Response headers + body
    Note over C,E: TTFB và transfer time phụ thuộc mạng
    Note over A,S: Origin processing, downstream spans
```

Một request có thể mất **12 giây end-to-end** nhưng controller chạy **80 ms** vì phần lớn thời gian nằm trong download lớn qua kết nối chậm, hàng đợi, gateway buffering hoặc DNS/TLS của client.

### 6.2. Các khoảng thời gian cần phân biệt

| Tên đo lường | Mốc thời gian | Trả lời câu hỏi |
|---|---|---|
| **Client total time** | Bắt đầu request client → hoàn tất/abort. | Người dùng phải đợi bao lâu? |
| **DNS/connect/TLS** | Client lookup/connect/handshake. | Chi phí thiết lập kết nối? |
| **Time to first byte (TTFB)** | Mốc client bắt đầu request → bắt đầu nhận response. | Chờ tới phản hồi đầu tiên bao lâu? |
| **Gateway request duration** | Mốc proxy nhận → kết thúc gửi/đóng request theo implementation. | Proxy giữ request trong bao lâu? |
| **Upstream response time** | Khoảng proxy trao đổi với origin theo cấu hình. | Chặng upstream chậm hay không? |
| **Origin handler duration** | Vào/ra handler hoặc middleware. | Code HTTP handler mất bao lâu? |
| **Database/storage span duration** | Bắt đầu → kết thúc downstream operation. | Gọi dependency mất bao lâu? |
| **Response transfer duration** | Bắt đầu gửi content → xong hoặc abort. | Gửi body mất bao lâu? |
| **Queue wait** | Đưa vào queue → bắt đầu được xử lý. | Có backlog/throttle không? |

Các khoảng này **có thể chồng lấn** (stream request đồng thời với xử lý, stream response đồng thời với đọc storage), nên **không luôn cộng được từng số để ra tổng thời gian**.

### 6.3. Dùng đồng hồ đơn điệu cho duration

Khi đo thời gian trong một process Java:

```java
long begin = System.nanoTime();
try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - begin;
    double durationMillis = elapsedNanos / 1_000_000.0;
    // Ghi metric/log theo đơn vị đã định nghĩa.
}
```

`System.nanoTime()` phù hợp đo **elapsed duration** trong cùng process, không dùng làm wall-clock timestamp giữa nhiều máy. Dùng thời điểm UTC `Instant.now()` hoặc timestamp từ instrumentation để sắp xếp sự kiện; không lấy hai wall-clock khác máy trừ nhau rồi mặc định chính xác khi đồng hồ lệch.

### 6.4. Milisecond, second, microsecond phải tách rõ

Một số `12000` có thể nghĩa **12.000 µs = 12 ms** hoặc **12.000 ms = 12 s**. Cần đặt field có đơn vị:

```json
{
  "origin_duration_ms": 80.2,
  "gateway_duration_ms": 11950.4,
  "client_total_duration_ms": 12040.8
}
```

Các số chỉ **minh họa** ba phép đo ở ba điểm khác nhau, không phải một trace đo được. Trong hệ thống metrics, hãy sử dụng **đơn vị nhất quán với thư viện**; ví dụ OpenTelemetry instrument duration thường biểu diễn theo đơn vị giây ở metrics, còn log ứng dụng có thể chọn `ms` và ghi rõ trong tên field.

### 6.5. `200` sau 12 giây chưa chứng minh controller chậm

Một download 100 MiB qua mạng thực nhận **10 MiB/s** lý tưởng mất **khoảng 10 giây truyền content**, chưa tính overhead và xử lý. Nếu handler chuẩn bị xong trong 50 ms và gửi stream dần, origin handler timing có thể được framework đo **khác** gateway request completion timing.

Với một route tải tệp, SLO nên làm rõ là **latency đến headers**, **latency đến byte cuối** hay **throughput/error rate**. So sánh p95 của download tệp 100 MiB với GET JSON 2 KiB mà không phân nhóm có thể gây hiểu sai.

### 6.6. Đừng coi duration application filter là thời điểm client nhận hết body

Trong Servlet/Spring MVC, filter có thể hoàn tất khi application đã giao dữ liệu cho container, trong khi client vẫn đang đọc qua network; với asynchronous responses, filter dispatch có thể kết thúc **trước khi response hoàn tất**. Vì vậy:

- Handler timer: giúp biết code chạy lâu không.
- Container/proxy completion timer: thường tốt hơn để biết server/proxy giữ kết nối bao lâu.
- Client RUM/synthetic timing: giúp biết người dùng thật đợi bao lâu.
- Muốn byte cuối, cần đo ở chặng có thể quan sát sự kiện gửi/hoàn thành và tách client abort.

### 6.7. p50/p95/p99 là phân phối, không phải từng request

Giả sử 100 requests hoàn thành trong một cửa sổ thời gian:

- p50 xấp xỉ median: khoảng một nửa request không chậm hơn ngưỡng đó.
- p95 xấp xỉ mức mà khoảng 95% request không vượt qua.
- p99 xấp xỉ tail latency của phần chậm nhất.

Percentiles phụ thuộc cách tính/interpolation và histogram buckets; không luôn bằng một quan sát chính xác. Một request chậm 12 giây có thể ảnh hưởng p99 mà hầu như không đổi p50.

**Không lấy trung bình các giá trị p95 từng pod để tạo p95 của toàn cluster.** Để tổng hợp percentile đúng qua nhiều instances, cần phân phối/histogram tương thích hoặc công cụ aggregation hỗ trợ, không cộng trung bình các quantiles.

### 6.8. Duration của request bị hủy cần gắn outcome

Client hủy download sau 2 giây, server lẽ ra phải stream 30 giây. Nếu log duration=2 s mà status ban đầu là `200`, không nên coi đó là “download thành công nhanh”. Ghi `outcome=client_cancelled`/`transfer_incomplete` ở điểm đo có thể biết, và phân tích riêng khỏi hoàn tất thành công.

## 7. Thiết kế một bản ghi JSON có cấu trúc

Một event HTTP summary nên **đủ để nhóm, so sánh và chẩn đoán**, nhưng không chứa toàn bộ request/response. Ví dụ một GET JSON thành công tại **origin**:

```json
{
  "timestamp": "2026-11-29T09:00:00.123Z",
  "event": "http_request_completed",
  "service": "file-api",
  "environment": "staging",
  "observer": "origin",
  "request_id": "req-7ca2",
  "trace_id": "9a45c0b62e66438fb036da41d83d8c07",
  "span_id": "e7bd3a8f841b3a91",
  "method": "GET",
  "route": "/v1/files/{id}/metadata",
  "status": 200,
  "status_observed": true,
  "request_content_length_declared": null,
  "request_body_bytes_received": 0,
  "response_content_length_declared": 212,
  "response_body_bytes_sent": 212,
  "duration_ms": 18.7,
  "duration_scope": "origin_request_completion",
  "outcome": "complete"
}
```

**Đây là schema minh họa và số giả định**, không phải format mặc định của OpenTelemetry, Java hay Nginx. Một ứng dụng Spring Filter **không tự đo được** `request_body_bytes_received` hoặc `response_body_bytes_sent` đúng như ví dụ chỉ bằng cách đọc `Content-Length`. Những trường **thực nhận/thực gửi** phải lấy từ instrumentation tại điểm có khả năng đo, hoặc bỏ trống/`null` nếu chưa có.

### 7.1. Một số field bổ trợ đáng cân nhắc

| Field | Khi hữu ích | Giới hạn |
|---|---|---|
| `http_version` | Debug khác biệt HTTP/1.1, HTTP/2, HTTP/3. | Không phải một giải thích đủ cho latency. |
| `scheme` | Biết HTTP hay HTTPS tại điểm quan sát. | Sau TLS termination có thể khác end-user scheme. |
| `host_group` | Phân biệt service/domain có kiểm soát. | Host header client-controlled; không làm metric label tùy ý. |
| `content_type_group` | JSON, image, video, binary. | Hạn chế nhiều giá trị MIME tùy ý. |
| `content_encoding` | Giải thích byte sau gzip/br. | Cần biết ở response cuối hay origin. |
| `cache_outcome` | Hit, miss, revalidate, bypass. | Tùy cache có field đáng tin. |
| `upstream_service` | Biết gateway chuyển tới đâu. | Không log private IP/hostname nếu policy cấm. |
| `retry_attempt` | Tách một client request thành nhiều upstream attempts. | Cần biết cơ chế retry do ai thực hiện. |
| `request_outcome` | Complete, abort, timeout, reset. | Không suy từ status đơn lẻ. |
| `error_type` | Nhóm failure có kiểm soát. | Không dùng exception message chứa input làm label. |

### 7.2. Quy ước đơn vị và trường null

Nên chuẩn hóa:

- Timestamp là **UTC ISO 8601** hoặc epoch theo contract.
- Duration có tên `_ms` nếu là millisecond, `_seconds` nếu là giây.
- Kích thước là **byte nguyên không âm** nếu được đo.
- Giá trị `null` nghĩa **chưa biết/không có phép đo hợp lệ**, khác số `0` nghĩa **đã biết là không có byte**.
- Status HTTP là **số nguyên** khi chặng thật sự quan sát một final status.
- Route là **template** hoặc nhãn bounded, không là raw dynamic path vô hạn.
- Có trường `observer` để biết chặng phát log.

Ví dụ `response_body_bytes_sent=0` với response `204` có thể hợp lệ, còn `response_body_bytes_sent=null` tại một ứng dụng không đo được byte là **không biết**, không phải đã gửi 0 byte.

### 7.3. Ghi một event khi nào?

Một thiết kế đơn giản phát **một request completion event** sau khi chặng đo biết kết quả cuối. Nếu có streaming/asynchronous operations, hãy chọn **completion callback thực sự**, không chỉ “method handler return”. Trong khi xử lý có thể có events phụ:

```text
http_request_started
http_response_headers_committed
http_request_completed
http_request_aborted
```

Không nhất thiết phải lưu tất cả: có thể ghi **một event kết thúc** kèm outcome và các timestamps nếu đủ. Quan trọng là **tránh đếm hai lần một request** vì filter chạy nhiều async dispatch hoặc gateway retry.

### 7.4. Phân biệt raw logs và metric labels

Trong log nội bộ được bảo vệ, có thể cần thêm một ID hoặc thông tin chi tiết sau redaction để debug một request cá biệt. Nhưng **metrics labels phải có cardinality được kiểm soát**. Không đặt:

```text
request_id=req-7ca2
user_id=573
file_name=private-report.pdf
path=/v1/users/573/orders
```

làm Prometheus labels cho request duration histogram; mỗi request có thể tạo các time series mới, làm tăng chi phí memory/storage và nguy cơ rò rỉ PII.

## 8. Correlation ID và distributed tracing qua nhiều hop

Khi gateway log `504` còn Java API log `200`, muốn biết hai dòng có liên quan cần một định danh xuyên suốt, nhưng phải tránh tin vô điều kiện headers do client gửi.

### 8.1. Request ID và trace ID khác nhau

- **Request ID**: ID do gateway/app quy định để tìm log của một request hoặc một logical operation; format và forwarding policy do hệ thống thiết kế.
- **Trace ID**: ID của distributed trace, dùng liên kết spans trên nhiều service, thường thông qua W3C Trace Context `traceparent`.
- **Span ID**: ID của một công việc trong trace, ví dụ HTTP server span hoặc database query span.
- **Business ID**: Order ID hoặc file ID; có thể nhạy cảm, không mặc nhiên là correlation ID cho logs công khai.

Một logical action có thể gồm **nhiều HTTP requests**, mỗi request có request ID riêng nhưng cùng trace hoặc parent trace context theo propagation policy. Tracing là công cụ liên kết, không phải bảo đảm toàn bộ requests đã được thu thập do sampling.

### 8.2. Ví dụ W3C `traceparent`

```http
GET /v1/reports HTTP/1.1
Host: api.example.test
traceparent: 00-9a45c0b62e66438fb036da41d83d8c07-e7bd3a8f841b3a91-01

```

Theo cấu trúc version 00: version, trace ID 16 byte (32 hex), parent ID 8 byte (16 hex), trace flags. Trường này phục vụ **truyền ngữ cảnh trace**, không là authentication. Gateway phải validate format, áp sampling/trust policy và không tự nâng quyền vì header `traceparent` đến từ bên ngoài.

### 8.3. Chọn request ID đáng tin

Nếu client tự gửi:

```http
X-Request-ID: admin-root-secret
```

không nên coi nó là bằng chứng tin cậy hoặc dùng trực tiếp làm metric label. Một ingress có thể **tạo ID mới** hoặc validate/bọc ID bên ngoài trong một field riêng, rồi chuyển ID nội bộ tới các service. Đừng để header được điều khiển tự do làm log injection hoặc tạo các giá trị quá dài.

### 8.4. Sơ đồ nối log

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as API
    participant O as Object storage
    C->>G: GET /download, trace context
    Note over G: request_id=gw-81; trace_id=t-xyz
    G->>A: Forward, sanitized trace context
    Note over A: server span a-42
    A->>O: Read immutable object
    Note over O: downstream span o-55
    O-->>A: Bytes
    A-->>G: 200 + streaming body
    G-->>C: 200 / aborted or complete
```

`trace_id=t-xyz` trong sơ đồ chỉ là **nhãn minh họa**, không phải trace ID hợp lệ để gửi qua `traceparent`. Trên wire phải tuân thủ định dạng W3C; trong logs có thể biểu diễn ngắn để giảng giải nhưng production cần ID có cú pháp hợp lệ.

### 8.5. Clock skew và timeline

Timestamp của ba máy có thể lệch. Nếu gateway ghi `12:00:01.000Z` và origin ghi `11:59:59.800Z`, đừng lập tức kết luận request đi ngược thời gian. Cần:

- Đồng bộ đồng hồ hệ thống.
- Dùng **monotonic duration** trong từng process.
- Xem context parent-child của trace cùng mốc timestamp.
- Cẩn trọng với span events đo ở host khác nhau.

Duration của mỗi span vẫn có thể hữu ích hơn phép trừ hai timestamp của hai máy khi đồng hồ chưa đồng bộ.

### 8.6. Sampling không được che giấu tình trạng request

Nếu chỉ thu **10% traces**, bạn vẫn cần metrics đếm requests/errors ở phạm vi phù hợp để tính tỉ lệ ổn định. Đừng lấy “có 2 trace 500” làm “toàn hệ thống chỉ có 2 lỗi”. Với access logs, có thể sampling theo policy, nhưng cần ghi rõ tỷ lệ và tránh dùng số log được sampling như số requests thực nếu không có hiệu chỉnh.

### 8.7. Propagation qua ranh giới tin cậy

Cross-organization, public internet, internal services và browser có các ranh giới khác nhau. Không gửi baggage chứa PII/tokens theo mặc định; không tin `tracestate` hoặc baggage như một nguồn phân quyền. Correlation phục vụ **chẩn đoán**, không thay hệ thống auth hoặc privacy review.

## 9. Ví dụ access log tại Nginx: hiểu từng biến

Nginx có các biến hữu ích cho HTTP access logs. Ví dụ đặt trong ngữ cảnh `http` của cấu hình Nginx, với **đường dẫn log tùy môi trường**:

```nginx
http {
    log_format http_summary escape=json
        '{"timestamp":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"method":"$request_method",'
        '"path":"$uri",'
        '"status":$status,'
        '"request_bytes_total":$request_length,'
        '"response_body_bytes_sent":$body_bytes_sent,'
        '"duration_seconds":$request_time,'
        '"upstream_response_time_raw":"$upstream_response_time"}';

    access_log /var/log/nginx/http_access.json http_summary;

    # server/location/proxy configuration được triển khai riêng.
}
```

**Ví dụ cấu hình, không được tự áp lên production mà chưa review**. Cấu hình `http` trong snippet là ngữ cảnh minh họa; nếu hệ thống đã có `http { ... }` thì chỉ thêm `log_format` và `access_log` vào nơi thích hợp, không lồng hai `http` blocks.

### 9.1. Mỗi biến đang đo gì?

| Nginx variable | Ý nghĩa cần biết |
|---|---|
| `$request_method` | HTTP method Nginx nhận. |
| `$uri` | URI path hiện đã được normalized theo Nginx; **không phải route template**. |
| `$request_uri` | URI gốc với arguments; có thể chứa **query secrets**, nên không log mặc định. |
| `$status` | Response status theo điểm nhìn Nginx; có thể có mã riêng như `499` khi client đóng request. |
| `$request_length` | Tổng độ dài request gồm **request line, headers và request body** theo Nginx, không chỉ file bytes. |
| `$body_bytes_sent` | Số byte response body Nginx ghi nhận gửi cho client, **không tính response headers**. |
| `$bytes_sent` | Tổng số byte Nginx ghi nhận gửi cho client, có tính headers. |
| `$request_time` | Thời gian Nginx xử lý request từ điểm đo của nó đến khi ghi log ở cuối, **đơn vị giây**, độ phân giải theo implementation. |
| `$upstream_response_time` | Thời gian upstream response; có thể là `-` hoặc danh sách giá trị khi retries/multiple upstreams. |
| `$request_id` | ID Nginx tạo theo cơ chế có trong phiên bản/build đang dùng. |

Đây là **các biến Nginx**, không phải field tên chuẩn chung cho tất cả proxies. Nginx có thể xử lý client disconnect, rewrites, buffered upstream response và retries khác với Java origin; xem tài liệu phiên bản đang chạy để xác minh thêm.

### 9.2. `$request_length` không bằng `Content-Length`

`$request_length` gồm request line + header fields + request body. Một GET không body vẫn có `request_length > 0`. Nếu dashboard đặt tên field đó là `upload_file_bytes`, bạn sẽ “đo” thấy nhiều GET đang upload dữ liệu, thực chất là header overhead.

### 9.3. `$body_bytes_sent` không nhất thiết bằng file gốc

`$body_bytes_sent` được đo tại Nginx, nên có thể phản ánh:

- Chỉ đoạn `206` được gửi;
- Response body đã gzip/br theo cấu hình;
- Body của trang lỗi do Nginx tạo;
- Ít byte hơn kỳ vọng nếu client ngắt;
- Không có body khi HEAD/`304`/`204`.

Nó **không** tự chứng minh client ghi thành công từng byte vào ổ đĩa.

### 9.4. `$request_time` không phải chỉ là controller duration

Nginx có thể phải đọc request body của client, chờ upstream và gửi response tới client. Vì vậy `$request_time` có thể lớn hơn rất nhiều thời gian business logic ở Java controller. So sánh với `$upstream_response_time` và metrics origin để biết chặng nào đóng góp nhiều, lưu ý các khoảng có thể có overlap/buffering.

### 9.5. `$uri` có thể chứa dữ liệu nhạy cảm

Đừng tưởng việc không ghi query là đã an toàn. Path có thể chứa:

```text
/v1/users/alice@example.test/orders
/download/signed-token-in-path
/files/private-customer-name.pdf
```

Nếu API có PII/secret trong path, cần **redact**, route allowlist hoặc thiết kế lại endpoint; metrics tốt hơn dùng route template từ application/router. Nginx không tự biết route pattern của Spring `/v1/users/{id}/orders`.

### 9.6. Log sau khi request kết thúc không tự đồng nghĩa body hoàn tất

Nếu client đóng kết nối, Nginx vẫn có thể tạo access log với outcome riêng. `499` là **mã quan sát của Nginx**, không phải một status code chuẩn mà mọi HTTP client được nhận. Khi tổng hợp tỷ lệ lỗi HTTP, cần tách client abort khỏi `5xx` backend; đồng thời theo dõi abort rate để không bỏ qua trải nghiệm download thất bại.

## 10. Spring MVC: đo method, route, status và duration ở application

Một ứng dụng Spring Boot có thể có sẵn HTTP server observations/metrics nếu đã cấu hình các thư viện quan sát phù hợp. Nhưng đôi khi đội dự án cần một log summary tối thiểu ở tầng ứng dụng. Cần hiểu rõ **giới hạn điểm đo**: Servlet Filter không tự biết bytes **thực gửi xuống network**, và với async/streaming thì mốc kết thúc dispatch không phải mốc gửi byte cuối.

### 10.1. Filter minh họa cho synchronous request dispatch

Ví dụ Java 17+, Spring Boot 3 và Jakarta Servlet:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerMapping;

@Component
public final class HttpSummaryFilter implements Filter {
    private static final Logger LOG =
            LoggerFactory.getLogger(HttpSummaryFilter.class);

    @Override
    public void doFilter(
            ServletRequest rawRequest,
            ServletResponse rawResponse,
            FilterChain chain) throws IOException, ServletException {

        if (!(rawRequest instanceof HttpServletRequest request)
                || !(rawResponse instanceof HttpServletResponse response)) {
            chain.doFilter(rawRequest, rawResponse);
            return;
        }

        long beginNanos = System.nanoTime();
        boolean threwException = false;

        try {
            chain.doFilter(rawRequest, rawResponse);
        } catch (IOException | ServletException | RuntimeException | Error e) {
            threwException = true;
            throw e;
        } finally {
            double elapsedMs =
                    (System.nanoTime() - beginNanos) / 1_000_000.0;

            Object pattern = request.getAttribute(
                    HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            String route = pattern == null
                    ? "unmatched"
                    : pattern.toString();

            boolean asyncStarted = request.isAsyncStarted();
            String status = threwException && !response.isCommitted()
                    ? "unresolved"
                    : Integer.toString(response.getStatus());

            String outcome = asyncStarted
                    ? "async_dispatch_started"
                    : threwException ? "exception"
                    : "synchronous_dispatch_finished";

            // SLF4J parameterized fields; do not append raw query/body.
            LOG.info(
                    "http_dispatch method={} route={} status={} "
                        + "duration_ms={} outcome={}",
                    request.getMethod(), route, status, elapsedMs, outcome);
        }
    }
}
```

Đây là ví dụ **ghi sự kiện kết thúc một synchronous dispatch**, không phải implementation đầy đủ của một **HTTP completion logger** cho mọi request. Những điều kiện cần nhớ:

- `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` có thể chưa tồn tại với 404, static resources, filter rejection hoặc một số servlet routes. Khi đó `unmatched` là nhãn bounded, **không dùng raw path làm fallback trong metrics**.
- Status của response có thể còn `200` mặc định khi exception được chuyển cho **error dispatch** sau filter; ví dụ dùng `unresolved` khi exception chưa commit, nhưng vẫn cần integration test với cơ chế error handling thật.
- Nếu `request.isAsyncStarted()`, filter ghi sự kiện **async dispatch bắt đầu** chứ **không ghi final completion**. Muốn đo hoàn tất streaming/async cần listener/callback phù hợp như Servlet `AsyncListener` và xử lý đúng những lần dispatch khác nhau.
- Khi `response.isCommitted()` mà lỗi xảy ra giữa body, status có thể vẫn là `200` dù transfer không hoàn tất. Field `outcome=exception` giúp tránh kết luận sai.
- **Không có field `response_body_bytes_sent` trong log này**, vì Servlet response status và `Content-Length` không phải bộ đếm network bytes.
- Logger ở đây không ghi raw URI/query, token, headers, request body hoặc file name. Một số method/route vẫn cần validation/escaping theo định dạng sink thực tế.

### 10.2. Vì sao không “đếm body” bằng cách cache toàn response?

Một số wrapper như `ContentCachingResponseWrapper` có thể lưu response content để ứng dụng đọc lại, hữu ích cho mục đích hạn chế. Nhưng nếu dùng nó trên download file 5 GiB chỉ để đếm byte, bạn có thể **vô tình buffer lượng dữ liệu khổng lồ trong heap**, phá mục tiêu streaming.

Nếu thực sự cần byte count tại ứng dụng, hãy dùng instrumentation streaming **đếm số byte thực đi qua** không tạo bản sao full body và phải tính đến:

- `write(int)`/`write(byte[], off, len)`/nonblocking write paths;
- `OutputStream` và `Writer` (encoding làm thay đổi bytes);
- Compression do container/proxy thực hiện **sau wrapper**;
- Response reset/error/async completion;
- Byte được app viết vào container khác byte đã gửi đến client;
- Backpressure, partial writes và client disconnect.

Thường **container/proxy byte counters** đáng tin cậy hơn cho egress tại chặng đó. Đừng buộc một Spring Filter tự giải mọi tầng bằng response caching.

### 10.3. `Content-Length` trong servlet là metadata khai báo

Ví dụ:

```java
long declaredRequestBytes = request.getContentLengthLong();
String declaredResponseBytes = response.getHeader("Content-Length");
```

`declaredRequestBytes` có thể là **-1** khi không biết. `declaredResponseBytes` có thể `null`, hoặc mô tả full representation trong ngữ cảnh phù hợp. Không đặt tên hai giá trị này thành `bytes_received` và `bytes_sent` khi chưa đo thực tế.

### 10.4. Handler timing, transaction timing và transfer timing

Một API tải tệp có thể:

1. Kiểm tra quyền trong 10 ms.
2. Đọc metadata storage trong 20 ms.
3. Trả `ResponseEntity<Resource>`.
4. Container tiếp tục stream 500 MiB tới client trong 30 giây.

Nếu chỉ log duration của handler method, bạn sẽ thấy **30 ms**, không phải 30 giây. Cả hai số có thể đúng trong phạm vi đo tương ứng. Để giải thích chậm ở client, đối chiếu Nginx/gateway completion duration và bytes gửi, hoặc đo trực tiếp phía client.

### 10.5. Exception mapping và nhiều dispatch

Servlet containers và Spring có thể dùng filter, controller exception handler, asynchronous dispatch, error dispatch và reverse proxy ở các điểm khác nhau. Vì vậy:

- Một exception trong controller có thể được `@ExceptionHandler` chuyển thành `400` hoặc `500` trước khi dispatch kết thúc.
- Một exception nổi ra khỏi filter có thể khiến servlet container tạo error response **sau đó**.
- Asynchronous request có thể chạy thêm `ASYNC` dispatch; log theo từng dispatch có thể đếm **một request nhiều lần**.
- Streaming đã commit headers có thể lỗi sau khi filter kết thúc.

Đối với **request count/latency SLO**, ưu tiên HTTP server instrumentation đã xử lý lifecycle đầy đủ, hoặc hiện thực đúng một sự kiện completion và kiểm thử riêng async/error paths.

## 11. Micrometer và OpenTelemetry: đo requests thay vì tự xử lý mọi thứ

Instrumentation phổ biến có thể cung cấp metric duration, request count và các thuộc tính method, route, status; tên chính xác phụ thuộc **framework, phiên bản, registry và semantic conventions**.

### 11.1. Spring Boot / Micrometer thường có HTTP server observations

Trong ứng dụng Spring Boot có Actuator/Micrometer và cấu hình quan sát phù hợp, bạn có thể thấy metric HTTP server như `http.server.requests` ở tầng Micrometer (tên và tags có thể khác theo phiên bản/cấu hình), phản ánh request count và duration.

Không mặc định **mọi ứng dụng Spring Boot đã bật endpoint công khai** hay metric có histogram: điều đó phụ thuộc dependencies, settings và exporter. Bảo vệ Actuator/metrics endpoints bằng authorization/network policy, vì chúng có thể tiết lộ route và hoạt động nội bộ.

### 11.2. OpenTelemetry semantic conventions

Ở những phiên bản semantic conventions hỗ trợ các tên hiện đại, HTTP server metrics có thể có:

```text
http.server.request.duration
http.request.method
http.route
http.response.status_code
```

Đây là **ví dụ các tên trong semantic conventions**, không bảo đảm exporter/agent của bạn đang phát tất cả chúng. Một instrumentation cũ có thể dùng tên khác; OpenTelemetry còn có cơ chế ổn định/migration semantic conventions. Phải kiểm tra **phiên bản instrumentation thực tế** trước khi viết dashboard.

### 11.3. Tránh tạo metric labels từ dữ liệu không giới hạn

Tốt:

```text
service="file-api"
method="GET"
route="/v1/files/{id}/download"
status_code="206"
```

Nguy hiểm:

```text
user_id="573"
raw_uri="/v1/files/f-42/download?sig=SECRET"
request_id="req-7ca2"
filename="private-report.pdf"
```

Các label ở ví dụ thứ hai có thể tạo vô hạn time series và lộ bí mật. Traces/logs có thể chứa ID sau redaction và theo retention thích hợp; metric labels cần được giới hạn.

### 11.4. Histogram là lựa chọn hợp lý cho latency phân phối

Để theo dõi p95/p99 trên nhiều instances, có thể dùng **histogram buckets** phù hợp với SLO. Nếu chỉ thu một con số `duration_ms` cuối cùng trong một gauge, không thể tính distribution latency đúng cho hàng nghìn requests.

Histogram buckets cũng có trade-off giữa độ phân giải và chi phí lưu trữ. Ví dụ một route JSON có SLO 300 ms cần buckets quanh 100–300 ms; một download video dài có thể cần phân phối khác. **Không chọn buckets chỉ vì mặc định** mà không quan sát traffic.

### 11.5. PromQL minh họa, phải đối chiếu tên exporter thực

Ví dụ một môi trường có Prometheus metric HTTP server theo dạng `http_server_requests_seconds_*` và label `status`:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

Ý nghĩa: **tỉ lệ requests `5xx` trong cửa sổ 5 phút**, với điều kiện denominator khác 0. Đây là **ví dụ**, không chạy nguyên xi nếu exporter đổi tên metric/label.

Ví dụ p95 từ histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Với Micrometer, `uri` thường là tag route/template khi HTTP instrumentation đúng. Nếu `uri` bị cấu hình thành raw path, **không nên dùng truy vấn đó để tạo hàng triệu series**. Tên label và việc bật histogram cần đối chiếu với Prometheus data thật.

### 11.6. Không suy byte egress từ latency metrics

Metric duration/count thường **không tự đo bytes thực gửi**. Muốn tính throughput, dùng bộ đếm có định nghĩa rõ từ proxy/container (ví dụ bytes response body ở ingress) hoặc instrumentation chuyên biệt. Không lấy `Content-Length` và nhân với request count để tuyên bố đã truyền đúng số byte khi có HEAD, `206`, gzip, cache hoặc truncated streams.

## 12. Từ năm tín hiệu cơ bản tới dashboard có ích

Một dashboard HTTP thông dụng thường nhóm theo **request rate, errors và duration** (thường gọi là các tín hiệu RED), bổ sung **bytes/throughput** và kết quả upload/download khi hệ thống có file lớn.

### 12.1. Request rate

Số requests nhận/hoàn tất mỗi giây:

\[
\operatorname{RPS} =
\frac{\text{số requests trong khoảng đo}}{\text{số giây của khoảng đo}}.
\]

Ví dụ **3.000 requests trong 60 giây** tương ứng **50 req/s** theo phép chia đơn giản. Nhưng cần xác định:

- Đếm tại **gateway** hay **origin**?
- Một retry origin có được đếm thêm một lần?
- Có bao gồm health checks, bots và preflight `OPTIONS`?
- Chỉ đếm request hoàn tất, hay cả request aborted/timed out?
- Đơn vị thời gian và các nhãn route/method/status có nhất quán?

Không so sánh origin RPS với gateway RPS mà quên cache hit và retry.

### 12.2. Error rate

Một định nghĩa thường dùng:

\[
\text{5xx rate} =
\frac{\text{số HTTP final responses thuộc nhóm 5xx}}
{\text{số HTTP final responses có status}}
\times100\%.
\]

Nếu có 1.000 final responses, 25 response `5xx`, tỉ lệ là **2,5%** trong tập đo ấy.

Tuy nhiên, cần có dashboard phụ cho:

- **Client aborts** không nhận full response;
- **Timeouts trước response** và network errors;
- **4xx theo loại** (đặc biệt `401`, `403`, `404`, `413`, `416`, `429`);
- **Business errors** bên trong response `200` nếu API dùng contract sai hoặc semantics riêng;
- **Unavailable resource** và error do upstream/proxy;
- **Retry attempts** có thể che lỗi ở lớp gọi.

Không gộp mọi `4xx` thành server error. `429` còn có thể là biểu hiện rate limiting **đúng chính sách** nhưng gây trải nghiệm kém nếu xuất hiện quá nhiều.

### 12.3. Duration percentiles

Nên phân tách latency theo route/method, và nhiều khi theo kiểu response:

```text
GET  /v1/users/{id}            → JSON nhỏ
GET  /v1/files/{id}/download   → có thể stream nhiều GiB
POST /v1/files                  → upload nhiều GiB
```

Nếu tính một p95 chung của cả ba, tỉ lệ download/upload trong traffic có thể làm thay đổi percentile dù API JSON không chậm đi.

### 12.4. Bytes và throughput

Giả sử ingress thực ghi nhận **150 MiB response body bytes** trong **30 giây**:

\[
\text{body throughput} = 150\ \mathrm{MiB}/30\ \mathrm{s}
=5\ \mathrm{MiB/s}.
\]

Nhưng đây là throughput **ở ingress** cho tập traffic đó, không phải tốc độ của một user hay số bytes origin đã đọc từ storage. Với CDN hit, origin có thể không xử lý request; với gzip, identity bytes có thể lớn hơn byte response gửi.

Nên phân biệt:

- Request inbound body throughput;
- Response outbound body throughput;
- Decoded body throughput nếu service thực sự decode;
- Storage read/write throughput;
- Cache hit/miss theo route;
- Per-tenant quotas nếu cần nhưng **không đưa tenant ID vô hạn vào metrics labels**.

### 12.5. Đặt SLO đúng chỗ đo

Một SLO ví dụ có thể là:

> 99% GET JSON ở route `/v1/profile` trả final status khác 5xx với origin duration không vượt 300 ms, trong một cửa sổ đo xác định.

Đó **không phải** SLO đo “user nhận xong video”. Đối với download lớn, có thể cần **transfer completion rate**, TTFB, throughput percentile, checksum success hoặc client observed completion time.

SLO phải định nghĩa rõ **population**, **observer**, **unit**, **success condition**, **window** và cách xử lý aborts, cache hits, retries.

### 12.6. Histogram buckets và cardinality

Lựa chọn tags:

```text
service, environment, method, route_template, status_class
```

thường có cardinality thấp hơn:

```text
request_id, raw_url, user_id, exact_filename, arbitrary_error_message
```

Số lượng time series gần bằng tích số khả năng của từng label, nhân với số buckets và loại metric. Một histogram với 20 buckets và hàng trăm nghìn raw paths có thể quá tốn kém. Dùng template route và nhóm status/exception theo danh sách bounded.

### 12.7. Dashboard nên cho phép drill-down nhưng không log data nhạy cảm

Một panel “5xx tăng ở `POST /v1/files`” có thể liên kết tới traces/logs theo **trace_id/request_id** hoặc khoảng thời gian/service. Logs/traces cần bảo vệ bằng RBAC/retention. Không cần log body, token hoặc raw query để điều tra một tăng đột biến 413/500.

## 13. Phía client: dùng `curl` để đối chiếu với access logs

Proxy metrics giúp hiểu phía server, nhưng chỉ client biết chính xác người dùng đã đợi bao lâu từ điểm bắt đầu request của mình. `curl` có thể đo thời gian ở những giai đoạn và kích thước mà chính nó quan sát.

### 13.1. Đo status, byte và thời gian từ một lượt request

Thực hành trên endpoint **giả định do bạn kiểm soát**:

```bash
curl --silent --show-error \
  --dump-header ./probe.headers \
  --output ./probe.body \
  --write-out 'status=%{http_code} bytes=%{size_download} dns_s=%{time_namelookup} connect_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  'https://api.example.test/v1/files/example/download'
```

`--dump-header` lưu response headers riêng; `--output` lưu response body riêng. Các thời gian `time_*` của curl có đơn vị **giây**, thường tính từ thời điểm bắt đầu transfer của libcurl tới mốc tương ứng, không phải durations độc lập luôn cộng được. `size_download` là số byte download được curl đo theo semantics của libcurl; **không đồng nghĩa số byte đã ghi bền vững xuống ổ đĩa** hoặc decoded bytes của ứng dụng trong mọi cấu hình.

Nếu server trả `401` hoặc `500`, `probe.body` có thể chứa **body lỗi**. Luôn xem status, không coi mọi file output là file download thành công.

### 13.2. Giải thích các mốc curl

| curl variable | Mô tả khái quát |
|---|---|
| `time_namelookup` | Thời gian tới khi hoàn thành name lookup. |
| `time_connect` | Thời gian tới khi kết nối tới remote được thiết lập. |
| `time_appconnect` | Thời gian tới khi TLS/ứng dụng connect setup hoàn tất khi áp dụng. |
| `time_starttransfer` | Thời gian tới khi bắt đầu nhận byte đầu response; gần với TTFB theo mốc curl. |
| `time_total` | Tổng thời gian transfer mà curl quan sát. |
| `size_download` | Số byte download theo bộ đếm của curl. |
| `http_code` | HTTP final response code nếu curl nhận được. |

Các time variables thường là **các mốc tích lũy từ cùng điểm bắt đầu**, không phải các khoảng độc lập. Muốn ước tính riêng một pha, phải biết chính xác các mốc và xử lý connection reuse, redirect, proxy và DNS/TLS không diễn ra trong lần gọi đó.

### 13.3. Ví dụ hai lượt request khi có redirect

```text
GET /downloads/latest  → 302 Found
GET /downloads/v8      → 200 OK
```

Nếu client tự động theo redirect, `time_total` có thể bao gồm nhiều bước; `http_code` thường phản ánh **final response**. Còn gateway access log sẽ có **mỗi HTTP request một dòng**. Không lấy một final status duy nhất rồi giả định hệ thống chỉ xử lý một HTTP request.

### 13.4. Phân biệt TTFB với body transfer

Ví dụ giả định:

```text
status=200
ttfb_s=0.080
total_s=10.200
bytes=104857600
```

Khoảng chênh lệch lớn giữa TTFB và total có thể phản ánh **thời gian truyền body** hoặc các yếu tố khác sau first byte, không chứng minh controller xử lý thêm 10 giây. Kết hợp proxy bytes, origin span và client network conditions để kết luận.

### 13.5. So với Nginx và Spring ở cùng một request

| Điểm đo | Ví dụ giả định | Cách đọc |
|---|---|---|
| Client curl `time_total` | 10,20 s | Thời gian curl quan sát toàn transfer. |
| Nginx `$request_time` | 10,11 s | Thời gian request ở Nginx, phụ thuộc network/buffering. |
| Nginx `$upstream_response_time` | 0,12 s | Upstream phase theo Nginx; có thể khác nếu response streaming/retries. |
| Spring handler timer | 0,08 s | Thời gian handler chạy; không nhất thiết tới byte cuối. |
| Nginx `$body_bytes_sent` | 100 MiB | Response body bytes gateway ghi nhận đã gửi. |

Những số này là **một tình huống giả định**, không phải kết quả thực nghiệm. Nếu các số không đồng nhất, hãy phân tích mốc thời gian, buffering, proxy cache hit và điểm đo trước khi kết luận có bug.

### 13.6. Dùng `curl -I` để kiểm tra HEAD, không coi là tải file

```bash
curl --head --dump-header - \
  'https://api.example.test/v1/files/example/download'
```

HEAD không có response content. `Content-Length` nếu có thể mô tả representation tương ứng, không phải số byte body curl vừa tải. Khi đối chiếu metrics phải biết client thật sự gửi **HEAD** chứ không phải GET.

### 13.7. Khi không có final HTTP response

DNS/TLS failure, reset trước response hoặc timeout có thể khiến curl hiển thị lỗi và không có HTTP final status. Đừng “điền” `500` vào dashboard phía client chỉ vì request thất bại ở transport. Theo dõi nhóm **network_error** riêng và giữ curl exit code/diagnostic trong phạm vi log an toàn.

## 14. Các tình huống chẩn đoán từ method, route, status, bytes và duration

### 14.1. API JSON chậm sau khi gọi database

Giả sử logs:

```json
{
  "observer": "origin",
  "method": "GET",
  "route": "/v1/users/{id}/orders",
  "status": 200,
  "response_body_bytes_sent": 2450,
  "duration_ms": 1850,
  "outcome": "complete"
}
```

Body chỉ **2.450 byte** nhưng origin duration **1,85 giây**. Vấn đề ít có khả năng chỉ vì file quá lớn; cần trace downstream spans:

- Query database có mất 1,5 giây?
- Có connection pool wait?
- Có lock hoặc rate limit?
- Có gọi dịch vụ khác?
- Có mất thời gian serialize JSON lớn bất thường không?

**Không kết luận database là nguyên nhân chỉ từ năm field**: chúng xác định request và triệu chứng, còn trace/profile mới giúp xác định bottleneck.

### 14.2. Tải file chậm nhưng app logic nhanh

Ví dụ:

```text
gateway: GET /v1/files/42/download, 200, body=100 MiB, duration=12.0 s
origin:  GET /v1/files/{id}/download, 200, handler=35 ms
client:  total=12.2 s, downloaded=100 MiB
```

Hướng kiểm tra:

1. Client network throughput và băng thông ingress;
2. Proxy buffering/throttling và egress limits;
3. File streaming có bị chặn theo I/O không;
4. CDN cache behavior và TLS overhead;
5. Sự khác nhau giữa handler return và last byte.

Không sửa SQL query chỉ vì người dùng báo “API chậm” khi chủ yếu là **truyền 100 MiB qua đường mạng**.

### 14.3. Origin `200` nhưng client nhận `504`

```text
gateway: GET /v1/reports, status=504, duration=2.00 s
origin:  GET /internal/reports, status=200, duration=3.20 s
```

Đây có thể là **gateway timeout 2 giây**, trong khi origin hoàn thành sau 3,2 giây. Cần trace/correlation cùng request để xác minh. Hướng xử lý có thể là giảm thời gian xử lý, áp async job API hoặc điều chỉnh deadline **có đánh giá SLO**, không chỉ tăng timeout vô hạn.

### 14.4. `304` làm byte metrics trông “quá nhỏ”

```text
GET /assets/logo.png → 304 Not Modified
response Content-Length: có thể vắng mặt/metadata theo semantics
response_body_bytes_sent: 0
duration: 4 ms
```

Nếu client cache hợp lệ, không cần gửi lại image bytes. Việc egress giảm khi `304` tăng có thể là hiệu quả cache, **không phải server đột nhiên gửi thiếu file**. Nhưng `304` cũng không tự mang dữ liệu cho client chưa có cached representation đầy đủ.

### 14.5. Request `206` dùng Range nhưng số byte nhỏ

```text
GET /files/movie.mp4
Range: bytes=0-999
Response: 206 Partial Content
Content-Range: bytes 0-999/2000000000
body bytes sent: 1000
```

`1.000` byte gửi là bình thường với một partial response; không lấy total representation **2.000.000.000** làm egress. Để đánh giá traffic video, xem lượng requests Range và byte sum, không đếm “mỗi request bằng kích thước full video”.

### 14.6. `416` khi resume nhưng không có content

```text
GET /files/object
Range: bytes=1000-
Response: 416 Range Not Satisfiable
Content-Range: bytes */1000
response_body_bytes_sent: 0
```

Server có thể trả lỗi vì không còn byte ở offset 1000 của representation dài 1.000. `416` không phải `413` (request body quá lớn), cũng không có nghĩa 1.000 byte đã được gửi trong response lỗi. Client cần kiểm tra local file version/integrity thay vì append response.

### 14.7. `413` của upload: request bytes ở ingress và app khác nhau

```text
gateway: POST /v1/files, 413, request_length=12 MiB
origin:  không có HTTP access log tương ứng
```

Có thể gateway đã áp giới hạn trước khi chuyển body tới origin. **Không có origin log không đồng nghĩa request chưa từng đến hệ thống**. Cần xem ingress access/error logs, config max-body-size, policy WAF và declared/received bytes.

Nếu API cho upload tối đa 100 MiB nhưng ingress từ chối ở 10 MiB, cần làm rõ hợp đồng và cấu hình ở các chặng. Đừng tự giải quyết bằng cách tăng Java heap.

### 14.8. Controller ghi `200`, client hủy stream

```text
origin handler: returned 200 in 40 ms
gateway: status may remain 200 or record a proxy-specific abort outcome
gateway response_body_bytes_sent: 7 MiB
expected representation size: 100 MiB
outcome: client_disconnected / transfer_incomplete
```

Một response đã commit headers `200` **không thể đổi thành `500` hợp lệ** ở giữa body. Vì vậy nếu dashboard chỉ dùng status code, transfer có thể bị tính là thành công. Thêm **outcome/bytes-completion** từ chặng có thể quan sát và kết hợp client-side checks.

### 14.9. Nhiều `404` từ đường dẫn khác nhau

Nếu raw path labels tạo hàng trăm nghìn series như:

```text
/admin/guess-1
/admin/guess-2
/admin/guess-3
...
```

có thể là crawler hoặc scanning. Với metrics, nhóm thành `route="unmatched"` và `status=404`; với security logs được bảo vệ, có thể giữ **sanitized path** hoặc hash/tập hợp mẫu cần điều tra. Không cho request path do người lạ gửi trở thành metric label vô hạn.

### 14.10. `429` tăng khi tải từng phần

Một downloader gửi hàng nghìn requests `Range` một byte có thể bị rate limit, dù response body bytes nhỏ. Request rate, CPU/IO, bytes và status `429` cần được xem cùng nhau; chỉ nhìn response bytes sẽ bỏ qua chi phí mỗi request.

### 14.11. Cache hit ở gateway khiến origin RPS giảm

```text
gateway: 1000 GET /assets/app.js, 200/304, cache hit
origin:  30 GET /assets/app.js
```

Nếu CDN serve từ cache, origin không nhất thiết nhận mọi request. So sánh RPS gateway với origin để tìm cache hit/miss, nhưng không gọi 970 request “bị mất” nếu chúng được phục vụ hợp lệ ở edge.

### 14.12. Một sự kiện client tạo nhiều origin attempts

Ngược lại, gateway có thể retry một request tới hai upstream servers; origin logs có nhiều attempt trong khi client chỉ thấy một response. Nên dùng `attempt_id`/retry metadata và correlation/trace ID. Không cộng logs của tất cả hops để tính số người dùng duy nhất.

### 14.13. Nhiều `502` không giống `500`

`500` thường là final error response do một server xử lý request không hoàn tất; `502 Bad Gateway` là gateway nhận phản hồi không hợp lệ từ upstream theo HTTP semantics. Từ access log, cần biết **chặng phát status**, upstream status, reset, TLS và connection health; không tự kết luận mọi `502` do exception trong business controller.

### 14.14. `204` có 0 byte body là hợp lệ

Một DELETE có thể trả `204 No Content`. Body byte count bằng 0 **không phải lỗi**. Nếu server phát `Content-Length`/body không phù hợp, cần sửa implementation; nhưng monitoring không nên tạo alert “mọi response 0 byte là mất dữ liệu”.

## 15. Bảo mật, quyền riêng tư và tính tin cậy của logs

HTTP access logs là dữ liệu vận hành có giá trị, nhưng cũng có thể trở thành nơi lưu tokens và dữ liệu khách hàng. Ghi “mọi thứ để debug” thường làm tăng rủi ro hơn lợi ích.

### 15.1. Danh sách thông tin không nên log nguyên văn theo mặc định

| Nguồn | Ví dụ rủi ro | Phương án |
|---|---|---|
| `Authorization` | Bearer token, API key. | Không log; chỉ ghi trạng thái auth, loại credentials được chuẩn hóa. |
| `Cookie`/`Set-Cookie` | Session secrets. | Redact; không đưa vào metrics/traces. |
| Query string | Signed URLs, OAuth code, email. | Không ghi raw query; allowlist keys không nhạy cảm khi cần. |
| Path | User ID, invoice number, file name. | Ưu tiên route template; sanitized path chỉ trong security logs có kiểm soát. |
| Request/response body | PII, binary files, passwords. | Không dump; chỉ log size/type/outcome khi phù hợp. |
| User-Agent/Referer | Có thể chứa dữ liệu không kiểm soát. | Giới hạn độ dài, sanitize và review trước khi ghi. |
| `X-Forwarded-*` | Có thể spoof từ Internet. | Chỉ tin sau trusted ingress và sanitization. |
| Exception message | Có thể chứa SQL, URL, token hoặc raw input. | Nhóm theo exception type/error code; redact message. |

### 15.2. Access log phải chống log injection

Nếu path có newline hoặc ký tự control đã được decode, nối trực tiếp raw string vào log text có thể tạo **dòng log giả**. Dùng JSON structured logging có escaping đúng, độ dài tối đa cho fields, và tránh interpolate raw user-supplied values vào format không an toàn.

Nginx `log_format ... escape=json` giúp escape giá trị khi xuất JSON, **không tự xóa PII hoặc tokens**. Khâu redaction vẫn cần thiết.

### 15.3. Correlation headers là untrusted input

Một người dùng có thể gửi `X-Request-ID` rất dài hoặc chứa chuỗi có chủ ý. Không dùng nó làm key truy vấn vô hạn, quyền truy cập hoặc metric label. Nếu cần correlation qua ranh giới public, tạo ID nội bộ, giới hạn kích thước/trust policy và lưu external ID sau validation trong field riêng.

### 15.4. Trusted proxy và source IP

`X-Forwarded-For` hoặc `Forwarded` có thể giúp xác định mạng client thật **chỉ khi** có chuỗi proxy được tin cậy và cấu hình sanitization đúng. Không lấy phần tử đầu tiên của header do caller tự gửi rồi coi như client IP đáng tin cho security/rate-limit logs.

Ngay cả IP địa chỉ thực cũng có thể là dữ liệu cá nhân cần retention và quyền truy cập phù hợp. Không đưa raw IP vào metric labels.

### 15.5. Logs có thể thiếu hoặc trùng

Async dispatch, application restarts, log pipeline retries, sidecar forwarding và network failures có thể làm mất hoặc nhân đôi một số log events. Nếu cần **billing chính xác tới từng byte**, nên có accounting source đáng tin với cơ chế idempotency, reconciliation và provenance; access logs tổng quát thường chỉ là một nguồn cần xác minh.

### 15.6. Phân quyền và retention cho observability

Nên xác định:

- Ai được xem access logs, traces và metrics?
- Logs được giữ bao lâu, có cơ chế xóa theo chính sách không?
- PII/token đã bị loại bỏ trước khi gửi tới bên cung cấp observability chưa?
- Có giới hạn kích thước/sampling khi logs bùng nổ không?
- Có cảnh báo khi telemetry pipeline bị mất dữ liệu hoặc ngừng nhận events không?
- Có dùng TLS và kiểm soát truy cập tới collectors/retention storage không?

Không đăng log chứa signed URLs, bearer tokens, nội dung file hoặc thông tin cá nhân vào ticket/chat chung để nhờ hỗ trợ.

### 15.7. High cardinality và cost/DoS

Một attacker có thể gửi hàng triệu paths ngẫu nhiên. Nếu mỗi path thành metric label hoặc log có chứa toàn bộ headers rất dài, hệ thống observability có thể bị tấn công **qua chính telemetry**. Giới hạn label values, record length, ingestion volume, sampling và cardinality budgets.

### 15.8. HTTP `Server-Timing` để hỗ trợ chẩn đoán phía client

Khi phù hợp, một server có thể trả:

```http
Server-Timing: app;dur=37.5, db;dur=12.0
```

Theo cơ chế Server Timing, các `dur` trong ví dụ là **millisecond** và giúp browser/developer tools hiểu server-reported stages. Nhưng đây là metadata được **server tự công bố**, không phải chứng cứ đo phía client, và có thể tiết lộ kiến trúc hoặc timing nhạy cảm. Chỉ công bố các metric đã review, không gửi tên database nội bộ hoặc thông tin bí mật nếu không cần.

## 16. Kiểm thử tính chính xác của bản ghi HTTP

Đây là một chủ đề cần **integration tests** chứ không chỉ unit tests của logger. Ghi đúng một chuỗi JSON là chưa đủ nếu logger lấy sai status sau exception hoặc số byte sau compression.

### 16.1. Bộ kiểm thử cơ bản

| Request/test | Response hoặc tình huống | Điều cần xác minh ở observability |
|---|---|---|
| `GET /v1/users/42` | `200` + JSON | Method GET, route template, status 200, duration có đơn vị. |
| `POST /v1/users` | `201` | Phân biệt method và status với GET cùng service. |
| `DELETE /v1/users/42` | `204 No Content` | Body bytes 0, không suy lỗi từ zero. |
| `HEAD /files/report.pdf` | `200` + metadata | Không tính `Content-Length` như body bytes đã gửi. |
| GET conditional | `304 Not Modified` | Final status 304, body bytes 0. |
| GET Range | `206 Partial Content` | Body bytes của đoạn, total ở `Content-Range` tách riêng. |
| GET Range không thỏa | `416` | Không lấy `bytes */N` làm egress. |
| POST quá lớn | `413` | Có thể chặn ở ingress trước origin; xác định observer. |
| Request headers quá lớn | `431` | Log đúng status ở chặng từ chối. |
| Route không tồn tại | `404` | Route label bounded `unmatched`; không dùng random raw URL làm metric label. |
| Controller exception được map | `500`/`400` theo handler | Access summary ghi final status sau exception mapping khi có thể quan sát. |
| Exception trước response | Không có final status ở một điểm đo | Outcome riêng; không giả status 500. |
| Status 200 rồi stream reset | Body chưa đầy đủ | Status 200 **và** outcome transfer incomplete ở điểm đo phù hợp. |
| Client disconnect | Nginx có thể ghi 499 | Tách proxy-specific abort khỏi HTTP standard status. |
| Proxy timeout | Gateway `504`, origin có thể `200` | Hai hop logs được correlate, không ép cùng status. |
| Proxy retry | Một client request → nhiều origin requests | Request IDs/attempt IDs phân biệt; không đếm gộp sai. |
| CDN cache hit | Origin không thấy request | Edge log status/bytes đúng; origin RPS khác được lý giải. |
| Gzip response | Body wire nhỏ hơn identity content | Byte counter ở đúng điểm đo, coding được ghi. |
| HTTP/1.1 chunked | Không có Content-Length | Vẫn đo byte thực, không mặc định length bằng 0. |
| HTTP/2 stream | DATA frames nhiều đoạn | Không coi số frames là file ranges. |
| Async `StreamingResponseBody` | Handler trả về trước khi stream xong | Application dispatch event không giả final completion. |
| Multipart upload | Request line/headers/parts | Request total bytes khác file-part bytes. |
| Signed URL trong query | GET `?signature=...` | Query bị redacted/không log, metric route bounded. |
| PII trong path | `/users/alice@example.test` | Logs theo policy; metrics không dùng raw path. |
| Malicious newlines | Encoded/decoded path có control chars | Log JSON escape, không có dòng log giả. |
| W3C traceparent hợp lệ | Qua gateway/origin | Trace context được propagate theo policy; không coi là auth. |
| X-Request-ID quá dài | Do client tự đặt | Validate/replace, không cardinality unbounded. |
| Sampling | 10% traces, 100% metric count | Error rate dựa trên nguồn số đếm phù hợp, không dùng trace count. |

### 16.2. Test route template thay vì raw path

Gửi ba request:

```text
GET /v1/users/1/orders
GET /v1/users/2/orders
GET /v1/users/12345/orders
```

Kỳ vọng metric route label (nếu router match được):

```text
/v1/users/{userId}/orders
```

Chỉ một route template thay vì ba giá trị ID. Test thêm request **không match route** để xác nhận fallback không tạo metric label mới từ raw path.

### 16.3. Test số byte với `HEAD` và `304`

Tạo resource có GET body đúng **1 MiB**. Thực hiện:

```text
GET  → 200, body 1 MiB
HEAD → 200, body 0
GET với If-None-Match khớp → 304, body 0
```

Không dùng `Content-Length` làm số byte đã gửi của HEAD/304. Cùng một tài nguyên nhưng egress **khác nhau**.

### 16.4. Test streaming bị ngắt sau khi headers đã gửi

Trong môi trường test do bạn kiểm soát:

1. Server gửi `200`, khai báo body 1 MiB.
2. Server hoặc client chủ động ngắt sau 256 KiB.
3. Access log ở chặng đo được byte ghi nhận **ít hơn 1 MiB** hoặc outcome incomplete.
4. Client xác định download chưa đủ; không chỉ thấy 200 rồi báo thành công.
5. Log ứng dụng không tạo thêm một fake response `500` sau status đã commit.

Nếu chặng quan sát không đo được transfer completion, phải ghi rõ **giới hạn instrumentation** thay vì báo `complete=true` mặc định.

### 16.5. Test timeout ở proxy với origin xử lý lâu

Thiết lập trong môi trường riêng:

```text
Gateway deadline: 2 s
Origin handler duration: 3 s
```

Gateway có thể trả `504` hoặc đóng connection tùy cấu hình và thời điểm; origin có thể hoàn tất và ghi status khác. Test cần xác nhận **chặng nào phát kết quả gì**, trace IDs được propagate và hai durations có điểm đo rõ.

### 16.6. Test `206` và `416` theo số học

Fixture: file đúng **1.000 byte**, không content coding.

| Request | Nếu Range được phục vụ | Ý nghĩa byte |
|---|---|---|
| `Range: bytes=0-99` | `206`, `bytes 0-99/1000` | 100 byte response body. |
| `Range: bytes=900-1200` | `206`, `bytes 900-999/1000` | 100 byte, có kẹp last. |
| `Range: bytes=1000-` | `416`, `bytes */1000` | Không có byte để phục vụ; error body có thể khác 0. |
| Không Range | `200` | Có thể gửi full 1.000 byte. |

Vì server **có quyền bỏ qua Range**, phải quan sát status thực thay vì ép mọi request trong bảng nhất thiết có đúng status ghi trong cột minh họa.

### 16.7. Test con số thời gian và phần trăm

Giả lập 100 GET JSON với latency phân bố:

```text
90 request: 20 ms
 9 request: 200 ms
 1 request: 5000 ms
```

Mean latency bị request 5.000 ms kéo lên, trong khi median vẫn gần 20 ms. Tính p95/p99 cần chọn phương pháp percentile và histogram đúng, không lấy mean thay thế. Kiểm tra unit conversion từ `ms` sang `s` trong exporter/dashboard để tránh sai ×1.000.

### 16.8. Kiểm thử log không làm hỏng download

Khi bật request logging, tải file test lớn qua endpoint streaming rồi so:

- RAM/RSS trước và sau khi bật instrumentation.
- Throughput, duration và bytes.
- File download SHA-256.
- Số worker threads và temp disk.
- Log pipeline load.

Nếu thêm một response-caching wrapper khiến RAM tăng gần bằng file size, instrumentation **đã làm thay đổi hành vi hệ thống** và cần sửa.

## 17. Bài tập tình huống có đáp án

### Bài 1 — Năm tín hiệu là gì?

Một request summary tối thiểu cho HTTP performance cần ghi những gì?

**Đáp án:** Method, route/path có ngữ nghĩa rõ, final status nếu có, các byte counts có điểm đo rõ, duration có mốc và đơn vị rõ. Request/trace ID và outcome giúp điều tra nhưng không thay năm trường cơ bản.

### Bài 2 — Route template hay raw path?

GET `/v1/users/573/orders` được Spring match `/v1/users/{userId}/orders`. Field nào phù hợp làm label latency metrics?

**Đáp án:** **Route template** `/v1/users/{userId}/orders`. Raw path chứa ID dễ gây high cardinality và rủi ro PII.

### Bài 3 — Query string chứa token

GET `/download?sig=SECRET`. Có nên log raw query trong access log mặc định?

**Đáp án:** Không. Query có thể chứa signed URL/token; nên bỏ hoặc redact có chính sách, sử dụng route template cho metrics.

### Bài 4 — `GET` khác `HEAD`

HEAD trả `Content-Length: 1048576`. Access log có được ghi `response_body_bytes_sent=1048576` chỉ dựa vào header đó không?

**Đáp án:** Không. HEAD response không có body; `Content-Length` có thể mô tả GET tương ứng, không phải byte thực gửi của HEAD.

### Bài 5 — `304` và egress

Client có cache hợp lệ, origin trả `304 Not Modified`. Body bytes có phải kích thước resource được cache không?

**Đáp án:** Không. `304` không mang response content; bytes egress của response body là 0 tại chặng có thể đo, dù cache có representation lớn.

### Bài 6 — Response `206` có hai kích thước

`Content-Range: bytes 400-999/1000` và `Content-Length: 600`. Total representation là bao nhiêu?

**Đáp án:** **1.000 byte**; response partial body lần này có **600 byte** nếu gửi đầy đủ.

### Bài 7 — Status `416`

`416` kèm `Content-Range: bytes */1000` và `Content-Length: 0`. Có phải server đã gửi 1.000 byte lỗi không?

**Đáp án:** Không. `1000` là total selected representation; response hiện có body 0 byte theo `Content-Length`.

### Bài 8 — Controller `200` rồi mất mạng

Controller trả `200` trong 50 ms, nhưng client chỉ nhận 5 MiB của file 100 MiB rồi disconnect. Có thể coi download hoàn tất vì status 200 không?

**Đáp án:** Không. Status đã commit không chứng minh client nhận đủ body. Cần transfer outcome, byte count và integrity ở điểm đo phù hợp.

### Bài 9 — `$request_length` trong Nginx

GET không body nhưng Nginx ghi `$request_length=600`. Có nghĩa client upload 600 byte file không?

**Đáp án:** Không. `$request_length` gồm request line, headers và body, nên GET không body vẫn có request length dương.

### Bài 10 — `$body_bytes_sent`

Nginx `$body_bytes_sent` có bao gồm response headers không?

**Đáp án:** **Không** theo ngữ nghĩa biến này; `$bytes_sent` là tổng byte sent của Nginx có bao gồm headers theo định nghĩa tương ứng.

### Bài 11 — `$request_time` đơn vị gì?

Nginx ghi `$request_time=12.345`. Đây là số millisecond không?

**Đáp án:** Không. Biến này đo **giây** theo ngữ nghĩa Nginx; 12.345 nghĩa khoảng 12,345 giây, không phải 12,345 ms.

### Bài 12 — Nginx `$uri` có phải route không?

`$uri=/v1/users/573/orders`. Có thể dùng nguyên giá trị này làm `http.route` để gộp p95 metrics không?

**Đáp án:** Không nên. `$uri` là path đã normalized theo Nginx, không phải template `/v1/users/{userId}/orders`; cần mapping/router information phù hợp.

### Bài 13 — `$upstream_response_time` vắng mặt

Nginx log `$upstream_response_time=-` với cache hit hoặc request không dùng upstream. Có nên parse `-` thành 0 ms rồi so với latency origin không?

**Đáp án:** Không. Đây là giá trị thiếu/không áp dụng theo ngữ cảnh, khác phép đo thật bằng 0; cần lưu null/nhóm thích hợp.

### Bài 14 — Status `499`

Nginx log `499` khi client đóng connection. Đây là status chuẩn HTTP mà client chắc chắn đã nhận?

**Đáp án:** Không. `499` là mã theo Nginx dùng quan sát client closed request, **không phải chuẩn HTTP final status**.

### Bài 15 — Origin `200`, gateway `504`

Gateway deadline 2 giây, origin xử lý xong sau 3 giây. Hai logs khác status có thể cùng đúng không?

**Đáp án:** Có. Hai chặng đo hai response/timeout khác nhau; cần correlation IDs và scopes để nối.

### Bài 16 — Cùng request có nhiều upstream attempts

Gateway retry một request tới hai origin instances. Có thể cộng hai origin log lines rồi nói có hai user requests không?

**Đáp án:** Không. Một client request có thể tạo nhiều upstream attempts; cần phân biệt correlation, attempt ID và observer.

### Bài 17 — Request ID và trace ID

Hai ID này có nhất thiết cùng format hoặc cùng ý nghĩa không?

**Đáp án:** Không. Request ID do hệ thống thiết kế để tìm request events; trace ID theo trace context giúp nối spans; chúng có phạm vi và policy riêng.

### Bài 18 — `traceparent` có phải token auth?

Caller gửi traceparent hợp lệ. Server có thể dùng trace ID làm bằng chứng quyền truy cập tệp không?

**Đáp án:** Không. Trace context dùng để quan sát, không xác thực hay phân quyền; phải validate format và trust boundaries.

### Bài 19 — X-Request-ID tùy ý

Client gửi `X-Request-ID` dài hàng chục KiB. Có nên đặt nguyên làm Prometheus label không?

**Đáp án:** Không. Nó là input không đáng tin, tạo high cardinality/chi phí và có rủi ro log injection. Validate/replace và không dùng làm metric label.

### Bài 20 — Đơn vị duration

Một log ghi `duration=12000` nhưng không có unit. Vì sao không đủ để kết luận?

**Đáp án:** 12.000 có thể là µs, ms hoặc đơn vị khác. Cần field và schema định nghĩa đơn vị, ví dụ `duration_ms`.

### Bài 21 — Duration dùng đồng hồ gì?

Trong một process Java, nên tính elapsed time bằng `System.nanoTime()` hay hiệu hai chuỗi wall-clock từ hai máy?

**Đáp án:** Nên dùng **đồng hồ đơn điệu** như `System.nanoTime()` cho elapsed duration trong cùng process; wall-clock giữa hai máy có thể bị clock skew.

### Bài 22 — TTFB khác total time

Client đo TTFB 80 ms, total 12 giây cho download lớn. Có chứng minh handler mất 12 giây không?

**Đáp án:** Không. Body transfer/network có thể chiếm phần lớn thời gian; cần quan sát gateway/origin spans và byte throughput.

### Bài 23 — Percentile trên nhiều instances

Pod A có p95 = 100 ms, pod B có p95 = 900 ms. Lấy trung bình ra 500 ms có chắc là p95 toàn service?

**Đáp án:** Không. Percentiles không cộng/trung bình trực tiếp thành percentile toàn tập; cần histogram/phân phối với trọng số phù hợp.

### Bài 24 — Mean che tail latency

99 requests rất nhanh, 1 request mất 20 giây. Chỉ theo dõi mean có đủ thấy người dùng chậm bất thường không?

**Đáp án:** Không. Cần percentiles (p95/p99), phân phối hoặc slow-request logs và số lượng/loại errors.

### Bài 25 — RPS tính theo cửa sổ

Trong 60 giây có 3.000 requests tại gateway. Request rate trung bình là bao nhiêu?

**Đáp án:** **50 requests/giây**, theo `3000 / 60`. Cần nêu rõ gateway là observer, retries/cache có thể khiến origin count khác.

### Bài 26 — 5xx rate

Trong 1.000 final HTTP responses có 25 responses `5xx`. Tỉ lệ 5xx là bao nhiêu?

**Đáp án:** **2,5%**, với denominator là 1.000 final responses trong cùng cửa sổ và phạm vi đo.

### Bài 27 — Có nên tính mọi `4xx` là server failure?

Một API có nhiều `404` từ crawler và `429` do rate limit. Có nên gộp hết thành “server lỗi”?

**Đáp án:** Không. `4xx` có ý nghĩa khác nhau; phân nhóm theo status, route, caller pattern và policy. Theo dõi ảnh hưởng tới trải nghiệm nhưng đừng đồng nhất với `5xx`.

### Bài 28 — Byte throughput

Ingress gửi tổng 150 MiB response body trong 30 giây. Trung bình là bao nhiêu?

**Đáp án:** **5 MiB/s** tại ingress cho tập traffic được đo. Không suy đây là tốc độ mạng của từng user hoặc throughput storage origin.

### Bài 29 — Identity và gzip

Ứng dụng tạo JSON 100 KiB, gateway gzip còn 20 KiB. Hai bộ đếm khác nhau có phải luôn lỗi?

**Đáp án:** Không. Chúng có thể đo **byte trước và sau content coding**. Cần tên field/observer/representation rõ ràng.

### Bài 30 — HTTP/1.1 chunked

Server gửi response chunked không có `Content-Length`. Có thể kết luận body length bằng 0 không?

**Đáp án:** Không. Body có thể được stream với framing chunked; instrumentation phải đếm byte thực nếu cần.

### Bài 31 — HTTP/2 DATA frames

Một response có 50 DATA frames. Có thể lấy số frame nhân với 16 KiB để ra số byte file chính xác không?

**Đáp án:** Không. DATA frame sizes thay đổi và không nhất thiết bằng 16 KiB; framing không đồng nghĩa selected representation bytes hoặc số byte ghi trên đĩa.

### Bài 32 — Content-Length khai báo và thực gửi

Response `200` khai `Content-Length: 1048576` nhưng client disconnect sau 262144 byte. Metric nào hữu ích để phát hiện?

**Đáp án:** Byte count thực ở điểm đo, transfer outcome/client disconnect và client integrity/complete status. `Content-Length` đơn lẻ chỉ là expected content length.

### Bài 33 — Spring HandlerMapping route attribute

Filter tìm không thấy `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` trên request 404. Có nên log raw path thành metric route?

**Đáp án:** Không. Dùng bounded fallback như `unmatched` hoặc để route absent theo semantic convention; raw path có thể tạo vô hạn series.

### Bài 34 — Spring Filter và async stream

Filter kết thúc dispatch trong 25 ms nhưng `StreamingResponseBody` còn gửi file 30 giây. Có thể gắn `duration_ms=25` nhãn “transfer complete” không?

**Đáp án:** Không. Đây chỉ là thời gian dispatch; cần async completion/transport instrumentation để đo thời gian tới byte cuối.

### Bài 35 — Đếm bytes bằng response caching wrapper

Đội dự án dùng wrapper cache toàn response 5 GiB để tính body length trong log. Rủi ro?

**Đáp án:** Có thể tạo buffer rất lớn trong RAM, gây OOM và phá streaming. Cần bộ đếm streaming hoặc proxy/container instrumentation.

### Bài 36 — Sampling và error rate

Hệ thống chỉ giữ 10% traces. Có 2 traces với status 500. Có thể kết luận cả ngày chỉ có 2 responses 500 không?

**Đáp án:** Không. Traces đã sampling; dùng request metrics/counters trong phạm vi phù hợp để tính tổng/tỉ lệ lỗi.

### Bài 37 — Cache hit

CDN ghi 1.000 GET, origin chỉ ghi 30 GET. Có chắc 970 requests bị mất không?

**Đáp án:** Không. CDN có thể phục vụ cached responses ở edge; cần cache status, routing/retry behavior và correlation.

### Bài 38 — `Server-Timing`

Response chứa `Server-Timing: db;dur=12.0`. Giá trị 12.0 là giây hay millisecond? Có chứng minh client chỉ chờ 12 ms không?

**Đáp án:** `dur` dùng **millisecond** trong Server Timing; chỉ là phép đo server công bố cho stage `db`, không phải tổng client latency.

### Bài 39 — Log injection

Đường dẫn chứa ký tự xuống dòng được decoder chuyển thành text rồi logger nối thẳng vào log. Nguy cơ?

**Đáp án:** Có thể giả mạo dòng log hoặc phá cấu trúc parser. Dùng structured JSON escaping, giới hạn độ dài và redaction.

### Bài 40 — Thiết kế một bản ghi hoàn chỉnh

Hãy mô tả một event cho `POST /v1/files` nhận 5 MiB body, trả `201` với JSON 120 byte sau 80 ms ở origin, giả sử **đã đo thực sự** bytes in/out.

**Đáp án minh họa:**

```json
{
  "observer": "origin",
  "method": "POST",
  "route": "/v1/files",
  "status": 201,
  "request_body_bytes_received": 5242880,
  "response_body_bytes_sent": 120,
  "duration_ms": 80.0,
  "duration_scope": "origin_request_completion",
  "outcome": "complete"
}
```

Ở production còn cần timestamp, correlation/trace ID khi có, chính sách sampling và định nghĩa trạng thái “complete” thật sự được đo. **Không tự ghi các byte counts đó bằng cách đọc `Content-Length` rồi gọi là đo thực**.

## 18. Checklist thiết kế ghi nhận HTTP request–response

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Đã xác định observer cho mỗi record? | Phân biệt client, CDN, ingress, origin và upstream attempts. |
| Method ghi theo request thực nhận? | Có, không suy từ route hay method override. |
| Method có được chuẩn hóa/cardinality-bounded cho metrics? | Không để unknown method tạo vô hạn label values. |
| Path và route đã phân biệt? | Route là template, path có thể là input nhạy cảm. |
| Raw query có được loại bỏ/redact? | Không log tokens, signed URLs, PII mặc định. |
| Host/authority và forwarded headers có trust policy? | Không dùng headers do Internet tự khai làm nguồn tin cậy. |
| Không match route thì xử lý sao? | `unmatched`/absent bounded, không raw path metrics. |
| Log có final status tại chặng đo? | Có khi status đã được quan sát thực. |
| Có tách informational `100` và final `201`? | Không gọi `100` là kết quả cuối của upload. |
| Có tách transport error không final status? | Không tự bịa HTTP `500` hoặc `status=0` không giải thích. |
| Có biết error/timeout được phát ở gateway hay origin? | Có source/observer và correlation. |
| Có tách proxy-specific `499` khỏi HTTP statuses chuẩn? | Có, không coi client đã nhận 499 chuẩn. |
| Request body bytes đo đúng? | Không nhầm `Content-Length` hoặc `$request_length` với body thực. |
| Response body bytes đo đúng? | Không lấy `Content-Length` làm bytes sent thực. |
| Có phân biệt response total bytes với body bytes? | Biết headers/framing/transport overhead. |
| `HEAD`/`204`/`304` có được xử lý body 0 đúng? | Không xem metadata length là egress. |
| `206` có phân biệt partial bytes và total representation? | Có `Content-Range` semantics đúng. |
| `416` có phân biệt `bytes */N` với body lỗi? | Không tính total N là bytes của response lỗi. |
| Compression/decompression có được gắn scope? | Không so encoded bytes với decoded bytes tùy tiện. |
| Thời gian có đơn vị rõ? | `_ms`, `_seconds` hoặc unit theo instrument. |
| Duration có mốc bắt đầu/kết thúc rõ? | Controller, origin, gateway, client và transfer completion không bị lẫn. |
| Dùng monotonic clock cho elapsed time trong process? | Không lấy wall-clock khác máy trừ nhau tùy tiện. |
| Có tách TTFB và total duration? | Đúng điểm đo, biết download có thể mất thời gian ở body. |
| Histogram/percentiles có hợp SLO? | Có buckets phù hợp, không lấy trung bình p95 các pods. |
| Có request rate và 4xx/5xx breakdown? | Có, chia theo route/method observer hợp lý. |
| Có client abort/transfer incomplete metric? | Không coi mọi `200` có headers là full success. |
| Có log/traces correlation? | Request ID và W3C trace context được áp chính sách. |
| Async/error dispatch có đếm đúng một lần? | Lifecycle instrumentation được kiểm thử. |
| Có tránh response caching wrapper cho file lớn? | Ghi count streaming hoặc dùng container/proxy. |
| Có biết Nginx `$request_length` gồm headers? | Không đặt tên nhầm “upload bytes”. |
| Có biết Nginx `$body_bytes_sent` không tính headers? | Dùng đúng scope tại Nginx. |
| Có kiểm thử `$request_time` đơn vị giây? | Không nhầm với application milliseconds. |
| Micrometer/OpenTelemetry schema đã xác minh phiên bản? | Không giả định mọi agent có cùng metric names/tags. |
| Metric labels đã được cardinality review? | Không raw URL, user ID, request ID, file name. |
| Logs có escaping/redaction/size limits? | Không log injection hoặc secrets. |
| Retention và RBAC cho observability rõ ràng? | Logs/traces chỉ người được phép đọc. |
| Có test failure trước/sau commit response? | Phân biệt HTTP status và lỗi transfer. |
| Có test proxy timeout và CDN cache? | Origin/gateway logs có thể khác nhưng giải thích được. |
| Có đối chiếu client timings và ingress durations? | Không coi handler timer là trải nghiệm end-to-end. |
| Có theo dõi tình trạng pipeline log/metric? | Phát hiện mất log, sampling hoặc exporter gián đoạn. |

## Ghi nhớ

**Một bản ghi HTTP hữu ích phải nói rõ method, route/path, final status, byte counts và duration thuộc chặng nào và có ngữ nghĩa gì.** Route template tốt cho metrics vì không chứa các ID thay đổi; raw path và query có thể tạo cardinality không giới hạn hoặc làm lộ dữ liệu nhạy cảm. Status cần phân biệt final response với informational `1xx`, proxy-specific outcomes và lỗi transport không hề có HTTP response.

**`Content-Length` là kích thước được khai báo, không phải bộ đếm byte đã hoàn tất.** Với HEAD/`304`, response không mang body; với `206`, response chỉ mang một phần representation; với gzip/chunking/HTTP/2 frames, byte counts thay đổi theo tầng. Cần đo byte thực ở chặng có khả năng đo, và không mặc định một response `200` đã được client nhận đầy đủ khi stream bị ngắt.

**Thời gian xử lý cũng phụ thuộc điểm đo:** controller duration, gateway request time, TTFB và client total time có thể rất khác nhưng đều đúng. Dùng logs để xem từng request, metrics để theo dõi rate/errors/latency và traces để nối các hops; đặt đơn vị, percentile và sampling policy rõ ràng. Các bộ đo phải **không làm hệ thống mất khả năng streaming**, không rò token/PII và không tạo metric labels vô hạn.

**Tài liệu tham khảo:** RFC 9110 (*HTTP Semantics*: methods, status codes, conditional requests, Range/Content-Range, content metadata); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 9530 (*Digest Fields*); W3C Trace Context; W3C Server Timing; tài liệu biến access log của Nginx; tài liệu Spring MVC/Spring Boot Actuator/Micrometer và OpenTelemetry Semantic Conventions. Luôn đối chiếu với **đúng phiên bản framework, proxy, instrumentation và điểm đo thực tế**.







