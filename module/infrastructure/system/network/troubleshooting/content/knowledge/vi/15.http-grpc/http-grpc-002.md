# Đối chiếu HTTP status với lỗi vận chuyển và lỗi nghiệp vụ

## Mục tiêu bài học

Trong chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**, bài này rèn cách trả lời một câu hỏi quan trọng khi xử lý sự cố API: **“Một yêu cầu thất bại ở tầng kết nối, ở giao thức HTTP/gRPC hay ở quy tắc nghiệp vụ?”**. Ba nhóm lỗi có thể biểu hiện giống nhau trong log của ứng dụng nhưng đòi hỏi **điểm đo và cách khắc phục khác nhau**.

Người học cần:

- Xác định được chuỗi kiểm tra từ **DNS → IP/routing → TCP/QUIC → TLS → HTTP → gRPC → nghiệp vụ** và biết ở bước nào một yêu cầu thực sự nhận được HTTP response.
- Phân biệt **không có HTTP status** (transport/connectivity failure) với **HTTP 4xx/5xx**, rồi phân biệt HTTP status với **mã lỗi trong body** hoặc **gRPC status trong trailers**.
- Giải thích khi nào HTTP 200 vẫn có thể là một lỗi nghiệp vụ, và vì sao một HTTP 502/503/504 từ proxy không nhất thiết là status do backend tạo.
- Sử dụng `curl`, `grpcurl`, packet capture, access log, upstream log, trace ID và thời gian từng giai đoạn để xác minh vị trí phát sinh lỗi.
- Đánh giá các trường hợp timeout, cancellation, retry, partial success và streaming; tránh retry tác vụ ghi thiếu an toàn.
- Tạo báo cáo có **request ID, kết quả từng hop, bằng chứng, giả thuyết và phép thử xác nhận**, thay vì kết luận từ một dòng status code.

**Nguyên tắc:** **HTTP status chỉ mô tả kết quả giao tiếp HTTP ở điểm đã trả response**. Nó không luôn phản ánh toàn bộ tình trạng đường truyền, TLS, backend, gRPC hay trạng thái giao dịch nghiệp vụ.

## 1. Ba lớp kết quả cần đặt cạnh nhau

Có thể phân loại một yêu cầu thành ba lớp, nhưng một yêu cầu cũng có thể trải qua **nhiều hop** và mỗi hop có kết quả riêng.

| Lớp | Câu hỏi | Bằng chứng thường dùng | Ví dụ |
|---|---|---|---|
| **Vận chuyển (transport)** | Client có phân giải được đích, kết nối được và trao đổi byte cần thiết không? | DNS query, route, SYN/SYN-ACK/ACK, TLS logs, QUIC stats, TCP RST/timeout, cURL exit code | TCP connect timeout, TLS handshake failure, HTTP/2 stream reset |
| **Giao thức HTTP/gRPC** | Endpoint/proxy đã trả phản hồi hợp lệ với status nào? gRPC có kết thúc bằng status nào? | HTTP `:status` / status line, headers, gRPC `grpc-status` trailer, proxy logs | HTTP 404, 502, 200; gRPC UNAVAILABLE |
| **Nghiệp vụ (business/domain)** | Thao tác có đạt điều kiện và kết quả mà hệ thống định nghĩa không? | JSON/protobuf error code, transaction ID, DB state, application logs, audit events | Hết tồn kho, vượt hạn mức, đơn đã tồn tại |

Một HTTP response có thể đến thành công qua TCP/TLS nhưng vẫn có status 400/409/503. Ngược lại, một request không nhận được HTTP response **có thể đã được backend xử lý** trước khi response bị mất ở đường về.

### 1.1. Sơ đồ nhiều tầng

```text
Client                         API gateway                  Backend
  |                                |                           |
  |-- DNS -> kết quả IP            |                           |
  |-- TCP/TLS hoặc QUIC handshake  |                           |
  |======== HTTP request =========>|                           |
  |                                |-- request / RPC ---------->|
  |                                |<-- kết quả nội bộ ---------|
  |<======= HTTP response =========|                           |
  |                                |                           |
  + Transport?       + HTTP status từ ai?        + Kết quả nghiệp vụ?
```

Ví dụ, client nhận `HTTP/1.1 502 Bad Gateway` từ gateway. **TCP/TLS tới gateway đã đủ hoạt động để client đọc 502**. Nhưng kết nối gateway→backend có thể bị lỗi TCP, TLS, DNS, timeout hoặc nhận upstream response không hợp lệ. Không gọi đó là “TCP từ client tới gateway hỏng”.

### 1.2. Một yêu cầu thất bại có thể để lại nhiều trạng thái hợp lệ

Giả sử client mở kết nối HTTPS tới gateway, gateway gọi dịch vụ inventory và dịch vụ trả lỗi “hết hàng”:

- Transport: TCP/TLS và HTTP đã thực hiện được.
- HTTP status: tùy thiết kế API, có thể là `409 Conflict`, `422 Unprocessable Content` hoặc thậm chí `200 OK` cùng một payload kết quả.
- Business status: `OUT_OF_STOCK`.

Mỗi lớp trả lời câu hỏi riêng. Không thay đổi firewall để xử lý lỗi tồn kho; cũng không sửa dữ liệu tồn kho khi nguyên nhân thực là DNS không phân giải được.

## 2. Phân biệt không có HTTP response với HTTP status

### 2.1. Chưa có status không phải “HTTP 0”

Khi client báo:

```text
Could not resolve host
Connection timed out
Connection refused
TLS certificate verify failed
SSL handshake timeout
connection reset before response headers
```

thì ứng dụng có thể **chưa nhận được HTTP status hợp lệ**. Một số công cụ/log biểu diễn `status=0`, `status=-1` hoặc để trống để chỉ không có response; đây **không phải mã HTTP status chuẩn**.

Với `curl`, cần tách:

- **Exit code của tiến trình**: lệnh `curl` hoàn thành thành công hay lỗi theo ngữ nghĩa của curl.
- **HTTP response status**: mã do endpoint/proxy trả, ví dụ 200, 404, 502; có thể không tồn tại nếu kết nối lỗi sớm.

Theo mặc định, `curl` **có thể exit code 0 ngay cả khi server trả HTTP 404/500**, vì nó đã nhận một HTTP response bình thường ở lớp giao thức. Đừng nhầm exit code 0 với HTTP 200.

### 2.2. Thứ tự các mốc khi HTTPS qua TCP

```text
1. Phân giải hostname -> IP (có thể có cache, proxy hoặc nhiều A/AAAA)
2. Route, kết nối TCP tới đúng IP:port
3. Bắt tay TLS với hostname/SNI và xác minh chứng chỉ
4. Gửi HTTP request, chờ response headers
5. Nhận HTTP status và headers
6. Nhận response body đầy đủ theo framing
7. Giải mã payload, áp dụng điều kiện nghiệp vụ
```

Nếu lỗi ở bước 2, 3, 4 trước khi có response headers, **không nên gán HTTP 500 hay 504 cho server** khi không có bằng chứng server đã trả mã đó. Nếu lỗi ở bước 6 (response bị cắt giữa chừng), client đã **thấy HTTP 200 ở bước 5** nhưng request vẫn có thể thất bại về mặt transfer.

HTTP/3 sử dụng **QUIC trên UDP**, không có TCP three-way handshake cho cùng kết nối đó. Khi ứng dụng dùng HTTP/3, phải quan sát QUIC handshake, UDP/443, các error của stream/connection và cơ chế fallback tương ứng, không ép mọi lỗi vào mô hình TCP.

### 2.3. Ví dụ hai kết quả đều được gọi là “timeout”

**Trường hợp A — Không nhận HTTP status:**

```text
Client -> SYN -> ... retransmit -> timeout
HTTP status: không có
Loại lỗi: TCP connect / đường mạng / firewall / listener
```

**Trường hợp B — Nhận HTTP 504:**

```text
Client -> TCP/TLS OK -> Gateway
Gateway -> upstream timeout
Gateway -> HTTP/1.1 504 Gateway Timeout -> Client
HTTP status client nhận: 504
Loại lỗi: gateway trả status về vấn đề upstream, không phải TCP connect của client
```

Đều có chữ “timeout”, nhưng điểm cần kiểm tra khác nhau. Nếu client tự hết `read timeout` trước khi gateway gửi 504, client có thể ghi **không có HTTP status**, còn gateway sau đó ghi đã tạo 504; cần ghép request ID và thời gian.

## 3. Đọc HTTP status theo lớp và theo ngữ cảnh

HTTP status biểu diễn phản hồi của **HTTP server/proxy đã trả response**. Nhóm mã giúp định hướng, nhưng **không thay thế log hoặc body**.

| Nhóm | Ý nghĩa khái quát | Câu hỏi cần hỏi |
|---|---|---|
| **1xx** | Thông báo tạm thời, ví dụ `100 Continue` | Đã có final response chưa? Đừng coi 100 là kết quả cuối |
| **2xx** | Yêu cầu HTTP được xử lý thành công theo ngữ nghĩa của status | Payload có đáp ứng nghiệp vụ không? Nội dung đã nhận đủ chưa? |
| **3xx** | Chuyển hướng hoặc điều kiện cache, ví dụ `301`, `302`, `304` | Client có theo redirect không? 304 có đi với cache hợp lệ không? |
| **4xx** | Client-side request problem theo ngữ nghĩa HTTP | Sai input, authentication, authorization, conflict, rate limit hay có proxy/WAF can thiệp? |
| **5xx** | Server/proxy không hoàn thành yêu cầu theo ngữ nghĩa HTTP | Thành phần nào đã tạo status? Backend có nhận request không? |

**Không có quy luật “mọi 4xx do người dùng, mọi 5xx do hạ tầng”.** Một WAF có thể trả 403 khi chặn theo chính sách; một API có thể trả 400 do dữ liệu từ upstream hỏng; backend có thể trả 503 vì chủ động quá tải. Mọi kết luận về nguồn lỗi phải dựa trên thiết kế API và dấu vết.

### 3.1. Những mã thường gặp trong troubleshooting

| HTTP status | Ý nghĩa chính | Hướng kiểm tra thực tế |
|---|---|---|
| **200 OK** | Request HTTP được xử lý thành công theo ngữ nghĩa response | Kiểm tra payload, business code và body có đầy đủ không |
| **201 Created** | Tạo tài nguyên thành công | Kiểm tra Location/ID và trạng thái thực, tránh retry tạo trùng |
| **202 Accepted** | Yêu cầu đã được chấp nhận để xử lý, có thể chưa hoàn tất | Kiểm tra job/status endpoint hoặc asynchronous outcome |
| **204 No Content** | Xử lý thành công, không có body | Không chờ JSON body nếu hợp đồng API là 204 |
| **206 Partial Content** | Phản hồi một phần theo Range | Xác minh Content-Range/range requested; không nhầm với business partial success |
| **301/302/307/308** | Redirect, khác nhau về method semantics | Đọc Location, redirect chain, host/cổng mới, TLS/SNI |
| **304 Not Modified** | Phục vụ cơ chế cache có điều kiện | Cần xem cache hợp lệ; 304 không mang payload như 200 |
| **400 Bad Request** | Request không thể/không được xử lý do lỗi cú pháp hoặc kiểu lỗi liên quan client | URL, headers, JSON, method, giới hạn API |
| **401 Unauthorized** | Thiếu hoặc không hợp lệ thông tin xác thực theo challenge | Token/credential và `WWW-Authenticate` khi có |
| **403 Forbidden** | Server hiểu request nhưng từ chối | Authorization, WAF, ACL ở HTTP layer, tenant/policy |
| **404 Not Found** | Tài nguyên/đường dẫn không tìm thấy hoặc không muốn tiết lộ | Path, Host, ingress route, deployment, API version |
| **408 Request Timeout** | Server không nhận đủ request trong thời gian chờ | Đọc server/gateway log; không đồng nghĩa client connect timeout |
| **409 Conflict** | Xung đột với trạng thái hiện tại của tài nguyên | Version/ETag, duplicate ID, concurrent update |
| **412 Precondition Failed** | Điều kiện HTTP như `If-Match` không thỏa | ETag/conditional request, concurrency control |
| **413 Content Too Large** | Payload vượt giới hạn mà server/gateway áp dụng | Body size, proxy/gateway policy |
| **415 Unsupported Media Type** | Content-Type/format không được hỗ trợ | Content-Type, encoding, API contract |
| **422 Unprocessable Content** | Request có cú pháp hợp lệ nhưng nội dung không được xử lý | Validation và business constraints |
| **429 Too Many Requests** | Rate limiting | Retry-After, quota, concurrency, client backoff |
| **500 Internal Server Error** | Server gặp điều kiện bất ngờ | Application exception, dependency, trace, log |
| **501 Not Implemented** | Server không hỗ trợ chức năng được yêu cầu | Method/capability và server version |
| **502 Bad Gateway** | Gateway/proxy nhận phản hồi không hợp lệ từ upstream | Upstream TCP/TLS, reset, invalid headers, proxy log |
| **503 Service Unavailable** | Dịch vụ tạm thời không đáp ứng, ví dụ quá tải/bảo trì | Availability, queue/overload, upstream health, Retry-After |
| **504 Gateway Timeout** | Gateway/proxy không có phản hồi upstream kịp hạn | Upstream connect/read timeout, latency, trace nhiều hop |

**Lưu ý:** HTTP status **499** thường xuất hiện trong một số access log của nginx để biểu diễn **client đã đóng kết nối trước khi server trả lời**, nhưng **499 không phải mã HTTP tiêu chuẩn do server nhất thiết gửi trên dây**. Nếu log ghi `499`, đối chiếu FIN/RST/timeout ở client và proxy; đừng giả định client đã nhận HTTP 499.

### 3.2. HTTP 200 chưa chắc nghiệp vụ thành công

Một API có thể thiết kế response như:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "code": "INSUFFICIENT_BALANCE",
  "message": "Số dư không đủ để thực hiện giao dịch",
  "requestId": "req-demo-17"
}
```

Trong thiết kế này, **HTTP layer trả 200**, nhưng **nghiệp vụ trả thất bại**. Cần tôn trọng hợp đồng API và cách hệ thống định nghĩa success. Không khuyên đổi mọi business error thành HTTP 500: lỗi giới hạn số dư là **một kết quả nghiệp vụ dự kiến**, không nhất thiết là lỗi máy chủ.

Ngược lại, với API thiết kế theo HTTP semantics, một lỗi validation có thể được biểu diễn là `400` hoặc `422` cùng payload code cụ thể; cả hai tầng đều có ích. Khi giám sát, không nên chỉ dựa vào `http_status < 400` để tính tỷ lệ nghiệp vụ thành công nếu API dùng envelope chứa error code.

### 3.3. HTTP 2xx nhưng response bị cắt giữa chừng

Giả sử client nhận:

```text
HTTP/1.1 200 OK
Content-Length: 500000
[nhận 100000 byte rồi kết nối bị reset]
```

Một log ở proxy có thể đã ghi status `200` do headers được gửi, nhưng **client chưa nhận body đầy đủ**. Ở HTTP/2 có thể là `RST_STREAM` sau response headers; ở HTTP/3 có thể là stream/connection error. Do đó, cần kiểm tra **bytes transferred, response framing, stream completion và lỗi client** cùng với status.

## 4. HTTP và gRPC: có ít nhất hai lớp status

gRPC truyền thống (gRPC over HTTP/2) sử dụng HTTP/2 để vận chuyển các message protobuf, nhưng trạng thái gọi RPC **không đơn giản bằng HTTP `:status`**.

### 4.1. Cấu trúc gRPC qua HTTP/2

Một RPC thành công điển hình:

```text
HTTP/2 response headers
  :status: 200
  content-type: application/grpc

DATA frames
  [gRPC message bytes]

HTTP/2 trailers
  grpc-status: 0
  grpc-message: ... (nếu có)
```

RPC lỗi nghiệp vụ hoặc lỗi ứng dụng có thể đi như sau:

```text
HTTP/2 response headers
  :status: 200
  content-type: application/grpc

HTTP/2 trailers
  grpc-status: 5
  grpc-message: resource%20not%20found
```

Trong gRPC, `grpc-status: 0` là **OK**; `grpc-status: 5` là **NOT_FOUND**. Cả hai ví dụ đều có HTTP `:status: 200` trong mô hình truyền tải gRPC hợp lệ. Client gRPC phải **đọc grpc-status**, không chỉ nhìn HTTP status để quyết định RPC thành công.

Một số lỗi có thể được gửi bằng **trailers-only response** (không có message body); khi đó gRPC status có thể xuất hiện ngay trong phần headers kết thúc stream theo quy cách giao thức. Vì vậy “không thấy DATA frames” **không chứng minh** response lỗi thiếu định dạng.

### 4.2. gRPC status và HTTP status khác nhau ở điểm nào?

| Trường | Tầng | Giá trị điển hình | Cách đọc |
|---|---|---|---|
| HTTP/2 `:status` | HTTP transport | `200`, `404`, `503`... | HTTP peer/proxy đã trả mã gì |
| `grpc-status` | Kết quả RPC ở gRPC layer | `0`, `3`, `4`, `5`, `8`, `13`, `14`... | Trạng thái RPC; thường được truyền trong trailers |
| `grpc-message` | Mô tả lỗi gRPC | Chuỗi được mã hóa percent theo giao thức | Không thay thế structured error details; tránh giả định là bản tin hoàn chỉnh |
| gRPC error details | Payload/metadata RPC | Status details, protobuf Any, domain code | Có thể mô tả lỗi nghiệp vụ chính xác hơn |
| Application/domain code | Nghiệp vụ | `ORDER_ALREADY_PAID`, `QUOTA_EXCEEDED` | Cần đọc schema của API, không suy từ HTTP status |

**Không mặc định có ánh xạ một–một giữa HTTP status và gRPC status.** HTTP status khác 200 trong gRPC thường gợi ý **HTTP intermediary/proxy hoặc response không đúng gRPC protocol**, nhưng cơ chế client diễn giải còn tùy gRPC implementation. Một số client dùng bảng fallback khi `grpc-status` vắng mặt; **không dùng bảng fallback đó để kết luận server thật trả một mã gRPC cụ thể**.

### 4.3. Mã gRPC cần nhận biết

| gRPC code | Số | Hướng diễn giải |
|---|---:|---|
| `OK` | 0 | RPC hoàn tất thành công ở tầng gRPC; vẫn có thể cần kiểm tra kết quả nghiệp vụ bên trong message |
| `CANCELLED` | 1 | RPC bị hủy, thường liên quan client hoặc ngữ cảnh thực thi; kiểm tra ai cancel |
| `UNKNOWN` | 2 | Lỗi không rõ hoặc không được ánh xạ; cần exception/log chi tiết |
| `INVALID_ARGUMENT` | 3 | Đầu vào không hợp lệ, không phụ thuộc trạng thái hệ thống |
| `DEADLINE_EXCEEDED` | 4 | Hết thời hạn RPC; server có thể đã thực hiện một phần hoặc hoàn tất thao tác |
| `NOT_FOUND` | 5 | Không có thực thể được yêu cầu theo semantics dịch vụ |
| `ALREADY_EXISTS` | 6 | Thực thể đã tồn tại; kiểm tra duplicate và idempotency |
| `PERMISSION_DENIED` | 7 | Không đủ quyền cho thao tác |
| `RESOURCE_EXHAUSTED` | 8 | Vượt quota/tài nguyên, có thể cần backoff |
| `FAILED_PRECONDITION` | 9 | Điều kiện trạng thái hệ thống không phù hợp để thực hiện thao tác |
| `ABORTED` | 10 | Giao dịch hoặc thao tác bị hủy, thường liên quan concurrency |
| `OUT_OF_RANGE` | 11 | Vượt phạm vi dữ liệu cho phép |
| `UNIMPLEMENTED` | 12 | Method/service chưa được hỗ trợ hoặc proxy không định tuyến đúng |
| `INTERNAL` | 13 | Lỗi bất biến hoặc lỗi xử lý nội bộ |
| `UNAVAILABLE` | 14 | Dịch vụ tạm thời không dùng được, có thể liên quan kết nối hoặc backend |
| `DATA_LOSS` | 15 | Dữ liệu bị mất/hỏng theo nhận định của ứng dụng |
| `UNAUTHENTICATED` | 16 | Thiếu/không hợp lệ thông tin xác thực |

Một số mã như `INVALID_ARGUMENT` hoặc `NOT_FOUND` có thể là **kết quả hợp lệ của một yêu cầu nghiệp vụ không thỏa điều kiện**, không nhất thiết là lỗi hạ tầng. Các mã `UNAVAILABLE` và `DEADLINE_EXCEEDED` gợi ý kiểm tra khả năng sẵn sàng và thời gian, nhưng chưa chỉ ra chặng nào lỗi.

### 4.4. Deadline exceeded không chứng minh backend chưa xử lý

Một RPC có deadline 500 ms. Client hết hạn và nhận `DEADLINE_EXCEEDED`, nhưng server có thể đang xử lý và thậm chí **đã ghi dữ liệu** trước khi biết client bỏ cuộc. Tương tự, HTTP client timeout **không chứng minh request không đến server**.

Khi retry thao tác ghi, cần **idempotency key**, request ID, transaction ID hoặc thiết kế chống xử lý trùng, chứ không retry mù dựa trên HTTP 504/gRPC DEADLINE_EXCEEDED.

### 4.5. gRPC streaming: không chỉ xem headers đầu tiên

Với server-streaming hoặc bidirectional-streaming, client có thể nhận **nhiều message thành công**, rồi stream bị reset hoặc kết thúc với `grpc-status` khác 0. Vì vậy:

- HTTP/2 headers `:status: 200` xuất hiện ngay đầu không chứng minh toàn RPC thành công.
- Một số message protobuf đã nhận được không chứng minh stream kết thúc OK.
- Cần đọc **trailing metadata**, final status, số message đã xử lý, stream cancellation/RESET và application log.
- Khi stream kết thúc bất thường do network/proxy, client có thể tạo lỗi local dù không nhận `grpc-status` từ server.

gRPC-Web dùng cách đóng gói trailers khác gRPC HTTP/2 thuần, có thể qua HTTP/1.1 proxy. Đừng giả định mọi client gRPC-Web sẽ hiển thị `grpc-status` giống một native HTTP/2 gRPC client; cần chọn công cụ phù hợp với giao thức được triển khai.

## 5. So sánh HTTP lỗi, gRPC lỗi và lỗi nghiệp vụ bằng bảng quyết định

| Quan sát tại client | Có HTTP response hợp lệ? | Có kết quả RPC/ứng dụng? | Nhận định ban đầu |
|---|---|---|---|
| DNS lookup fail | Không | Không | DNS, search domain, resolver hoặc proxy |
| SYN timeout, connect error | Không | Không | TCP/IP route, firewall, listener, đường về |
| TLS handshake failed | Thường chưa | Không | TLS version/cipher/SNI/certificate/mTLS, path |
| HTTP 200 + JSON `success: true` | Có | Có, thành công theo contract | Kiểm tra payload/side effects khi cần |
| HTTP 200 + JSON `success: false` | Có | Có, lỗi nghiệp vụ | Domain code; không tự gọi là lỗi vận chuyển |
| HTTP 409 + JSON `VERSION_CONFLICT` | Có | Có, business conflict | Concurrency/precondition |
| HTTP 429 + `Retry-After` | Có | Bị giới hạn | Rate limit/quota; backoff theo hợp đồng |
| HTTP 502 ở gateway | Có | Backend có thể chưa có response hợp lệ | Upstream TCP/TLS/response; xem gateway log |
| HTTP 504 ở gateway | Có | Không kết luận backend chưa xử lý | Upstream timeout và deadline, request ID |
| HTTP/2 200 + `grpc-status: 0` | Có | RPC OK | Kiểm tra message nghiệp vụ nếu có |
| HTTP/2 200 + `grpc-status: 5` | Có | RPC NOT_FOUND | Semantics method và dữ liệu |
| HTTP/2 200 + `grpc-status: 14` | Có | RPC UNAVAILABLE | Backend/connection/load shedding; tra logs |
| HTTP/2 200 nhưng thiếu `grpc-status` | Có HTTP layer, RPC có thể không hoàn tất đúng chuẩn | Không xác nhận OK | Tra trailers/stream reset/intermediary và client status |
| HTTP 200 headers rồi body bị cắt | Có headers | Chưa có transfer hoàn tất | TCP reset, HTTP framing/stream error, body bytes |
| HTTP 200 đầu stream gRPC rồi stream reset | Có headers | Chưa có final RPC OK | HTTP/2 RST_STREAM, GOAWAY, proxy/network |

Bảng này giúp đặt **câu hỏi tiếp theo**, không phải quy tắc gán lỗi tự động. Khi nhiều hệ thống tạo status (CDN → WAF → ingress → API gateway → service), cần biết **status nào do hop nào tạo**.

## 6. Cách xem đúng response với curl

### 6.1. Tách HTTP status, cURL exit code và thời gian

Ví dụ phép thử HTTPS GET đọc dữ liệu, không gửi token thật vào log:

```bash
# In HTTP response code, remote IP, và các mốc thời gian.
# Các biến -w hỗ trợ tùy phiên bản curl; http_code/response_code có tính tương đương.
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

# In headers, giữ body để so sánh response JSON và status.
curl -sS -D - \
  -w '\nHTTP_STATUS=%{http_code}\n' \
  https://api.example.com/health
```

Nếu có redirect, response cuối và chuỗi trung gian có thể khác. Dùng `-v` hoặc `-D -` để quan sát, và ghi có dùng `-L` hay không. Trong nhiều HTTP request, `-D -` có thể in các headers trung gian như phản hồi proxy CONNECT/redirect; cần ghép đúng status cuối.

**Các mốc `time_*` của curl là tích lũy** từ lúc bắt đầu transfer, không cộng trực tiếp. `time_connect` là mốc kết nối transport, `time_appconnect` là mốc TLS/SSH handshake phù hợp, `time_starttransfer` phản ánh lúc bắt đầu nhận byte đầu response. Khi dùng proxy, HTTP/2 connection reuse hoặc kết nối được cache, việc quy từng hiệu thời gian cho một giai đoạn có giới hạn.

### 6.2. Phân biệt exit code khi có HTTP 500

```bash
# Mặc định curl thường exit 0 dù HTTP status là 500,
# miễn truyền tải response được xem là thành công theo curl.
curl -sS -o /dev/null -w 'HTTP=%{http_code}\n' \
  https://api.example.com/health

# Yêu cầu curl trả nonzero khi nhận HTTP >=400, vẫn giữ body để phân tích.
# --fail-with-body có trên các bản curl tương đối mới.
curl -sS --fail-with-body -D - \
  https://api.example.com/health
```

Với `--fail-with-body`, curl thường dùng **exit code 22** cho HTTP response từ 400 trở lên, đồng thời vẫn xuất body. Đây là **exit code công cụ** được thiết kế để phát hiện HTTP error, **không phải status 22 của HTTP**. Nếu muốn biết status và exit code chính xác, ghi cả hai và kiểm tra phiên bản curl. Tùy trường hợp proxy/authentication, việc dùng `--fail`/`--fail-with-body` còn có các giới hạn; không thay cho đọc headers và log.

Nếu HTTP status hiển thị `000` trong một số mẫu output của curl, thông thường đó là **không có status HTTP từ response** trong phép thử, chứ **không phải một HTTP code 000**. Cần đọc stderr/exit code để tìm lỗi DNS, TCP, TLS, timeout hoặc transfer.

### 6.3. Cố định IP nhưng giữ HTTP Host và TLS SNI

```bash
# Chỉ định IP thực cho host:port để so sánh DNS/CDN/load balancer,
# nhưng URL vẫn mang Host/SNI dùng trong xác minh chứng chỉ.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/health
```

`--resolve` hữu ích khi DNS trả nhiều địa chỉ; nó không mặc định loại trừ proxy đang cấu hình, và không bảo đảm request đã tới backend phía sau LB. Không dùng `-k` hoặc `--insecure` làm giải pháp khắc phục chứng chỉ; nếu chỉ dùng trong phép thử cô lập đã được phê duyệt thì phải đánh dấu **đã bỏ xác minh TLS** và không diễn giải kết quả như bảo mật đã đạt yêu cầu.

### 6.4. Cẩn trọng với header và body nhạy cảm

Chỉ ghi log các trường cần thiết: method, path (đã che thông tin nhạy cảm), status, request ID, elapsed time, upstream target, size và error class. `curl -v` có thể tiết lộ Authorization, cookie hoặc dữ liệu cá nhân nếu dùng trực tiếp trên request thật; hãy che/redact trước khi chia sẻ, tránh ghi secret vào ticket.

## 7. gRPC: kiểm tra status thực bằng grpcurl và công cụ client

`grpcurl` là công cụ hữu ích để gọi và kiểm tra gRPC service, nhưng cần **service hỗ trợ server reflection hoặc có file .proto/protoset**, và phiên bản/cách gọi phù hợp. Các câu lệnh dưới đây là ví dụ trong môi trường được phép; thay hostname, method và payload theo API đã triển khai.

### 7.1. Liệt kê dịch vụ và gọi method đọc dữ liệu

```bash
# Khi server bật reflection và dùng TLS bình thường.
grpcurl api.example.com:443 list

# Gọi method đọc dữ liệu được phép thử, payload minh họa.
# Method và schema phải tồn tại; không phải một API mẫu có sẵn.
grpcurl -vv \
  -d '{"id":"item-demo-1"}' \
  api.example.com:443 \
  catalog.v1.InventoryService/GetItem
```

Kết quả cần phân biệt:

- **Transport error**: không kết nối TCP được, TLS handshake failed, HTTP/2 không thiết lập được.
- **gRPC status non-OK**: ví dụ `NOT_FOUND`, `INVALID_ARGUMENT`, `UNAVAILABLE` — tìm final status và trailers.
- **gRPC OK nhưng payload chứa business rejection**: phải đọc định nghĩa response protobuf.
- **Reflection fail**: không có reflection hoặc quyền bị hạn chế, không tự coi dịch vụ gRPC lỗi; dùng `-proto`/`-protoset` phù hợp khi có tài liệu schema.

`grpcurl -vv` giúp xem chi tiết request/response và metadata tùy phiên bản. Những metadata nhạy cảm như bearer token hoặc business payload cần được che khi chia sẻ. Không dùng các RPC tạo/sửa dữ liệu làm phép thử nếu chưa có quyền và cơ chế cô lập.

### 7.2. gRPC h2c và TLS là hai cấu hình khác

```bash
# Chỉ dành cho một endpoint h2c plaintext đã được phê duyệt trong lab.
grpcurl -plaintext 127.0.0.1:50051 list
```

**Không dùng `-plaintext` để “sửa lỗi TLS” trên một endpoint cần mã hóa.** Nó chuyển sang h2c/plaintext và có thể bị từ chối vì giao thức khác; kết quả không chứng minh TLS certificate hay chính sách bảo mật có thể bỏ qua. Với hạ tầng mTLS, cần cấu hình client certificate và trust CA đúng theo tài liệu của hệ thống, không tùy tiện tắt verify.

### 7.3. HTTP/2 transport error khác gRPC application status

Trong giao thức HTTP/2, các sự kiện như `RST_STREAM` hoặc `GOAWAY` có thể khiến RPC thất bại **mà không nhận được grpc-status từ server**. Nếu có `grpc-status: 14` (UNAVAILABLE), đó là status RPC client nhận; vẫn cần xác định code này được server, gateway hay gRPC library sinh ra dựa trên lỗi nào.

Quan sát đúng vị trí:

1. Frontend HTTP/2 connection và stream ID.
2. `:status`, content-type, gRPC headers/trailers.
3. `grpc-status` cuối stream hoặc error local khi stream kết thúc không hợp lệ.
4. gRPC call deadline, cancellation, số lần retry, peer IP.
5. Log server với request/trace ID, tên method, error code và thời gian xử lý.

Nếu client in `UNAVAILABLE`, không được tự động coi đây là HTTP 503. Có thể lỗi xuất phát từ HTTP/2 GOAWAY, TCP reset hoặc retry machinery của client. Cần tìm bằng chứng lớp thấp hơn.

## 8. Làm rõ status do client, gateway hay backend tạo

Một yêu cầu trên hệ thống nhiều hop có thể đi qua CDN/WAF, ingress controller, API gateway, service mesh và backend:

```text
Mobile app
   |
   +-- CDN/WAF -------- Ingress -------- API gateway ------ Service A
                           |                                   |
                           +------ mTLS / service mesh --------+
                                                               |
                                                           Database B
```

Mỗi thành phần có thể:

- **Tự tạo HTTP response**: 401/403 do WAF, 429 rate limit, 502/504 do ingress.
- **Chuyển tiếp nguyên response** từ upstream (hoặc đổi một phần header/body).
- **Chuyển đổi lỗi vận chuyển thành HTTP 5xx**: ví dụ upstream reset → gateway 502.
- **Chuyển đổi gRPC status thành HTTP status** trong gateway/JSON transcoding theo policy riêng.
- **Ghi status khác phía client thấy**: client cancel trước khi proxy gửi response, hoặc proxy có thể ghi 499 nội bộ.

### 8.1. Ví dụ log ba điểm cho cùng một yêu cầu

Ví dụ dữ liệu giả định:

```text
Client:
  request_id=req-demo-82
  curl_exit=0
  http_status=504
  total_ms=3004

Ingress:
  request_id=req-demo-82
  downstream_status=504
  upstream_status=(empty)
  upstream_response_time=3.000s
  error=upstream timed out while reading response header

Service A:
  request_id=req-demo-82
  request_received=09:21:15.100
  processing_finished=09:21:19.250
  business_result=OK
```

Đọc bằng chứng:

- Client **đã nhận HTTP 504**, nên TCP/TLS tới ingress đủ hoạt động để chuyển status.
- Ingress **hết thời gian chờ response header upstream sau 3s**.
- Service A có thể đã xử lý xong lúc 4.15s; việc ingress 504 **không chứng minh backend chưa xử lý**.
- Cần kiểm tra tính đúng đắn retry, timeout budget và kết quả giao dịch; không chỉ tăng mọi timeout.

### 8.2. 502, 503, 504 thường cần phân biệt

| Quan sát | Giả thuyết thường gặp | Phép thử xác minh |
|---|---|---|
| **502 từ proxy** | Upstream reset, TLS fail, invalid response, protocol mismatch | Upstream error log, TCP/TLS capture proxy→backend, backend logs |
| **503 từ gateway** | Không có healthy backend, overcapacity, maintenance, circuit breaker | Backend health/routing, queue, autoscaling, log gateway |
| **504 từ gateway** | Kết nối hoặc phản hồi upstream quá hạn | Timer connect/read, downstream deadline, trace, backend processing time |
| **5xx do backend tạo** | Application exception hoặc dependency | Backend request ID, error stack, DB/cache/dependency health |
| **Không HTTP status ở client** | Client deadline/TCP reset/TLS/HTTP stream error trước response | Client log, bytes/headers đã nhận, packet capture và proxy log |

Không phải mọi sản phẩm dùng các mã đúng một cách giống nhau; xác nhận ý nghĩa trong nền tảng thực. Đặc biệt, **một gateway 502 không xác định ngay backend “down”**.

### 8.3. Header truy vết và tính tin cậy

Các header như `traceparent`, `x-request-id` hoặc `x-correlation-id` giúp ghép log xuyên nhiều hop. Nhưng header do client cung cấp có thể **không đáng tin cậy** nếu bị bên ngoài giả mạo; ingress/gateway thường cần policy tạo hoặc xác thực correlation ID. `X-Forwarded-For`, `Forwarded` cũng chỉ đáng tin khi đi qua chuỗi proxy được xác định; không dùng để kết luận source IP thật nếu không kiểm tra trust boundary.

## 9. Deadline, cancellation và retry có thể làm status mâu thuẫn

### 9.1. Các timeout không phải một timer duy nhất

Một thao tác có thể có:

```text
Client overall deadline         2.0s
Ingress request timeout         3.0s
Proxy upstream read timeout     5.0s
Service A business operation    4.0s
Database query timeout          1.5s
```

Nếu client timeout ở 2 giây, **client có thể không nhận HTTP status**. Ingress có thể tiếp tục đợi và về sau trả 504, trong khi backend có thể đã commit dữ liệu. Các log lúc đó sẽ không đồng nhất, nhưng không nhất thiết mâu thuẫn nếu biết **điểm nhìn** và **thời điểm**.

Đối với gRPC, deadline thường được client gửi qua metadata theo chuẩn gRPC và có thể được truyền qua các hop. Khi hết hạn, client nhận `DEADLINE_EXCEEDED`; server có thể thấy cancellation sau đó. Cần đối chiếu deadline budget và hoạt động đã hoàn thành.

### 9.2. Retry GET khác retry POST

Không retry mù khi nhận 429, 502, 503, 504 hoặc gRPC UNAVAILABLE/DEADLINE_EXCEEDED.

- Với GET/read-only operation, retry giới hạn và exponential backoff có jitter thường ít rủi ro hơn, nhưng vẫn cần kiểm tra tải.
- Với POST/ghi dữ liệu, một timeout không chứng minh request đầu chưa được xử lý. Cần idempotency key, transaction ID, deduplication hoặc cơ chế nghiệp vụ bảo vệ.
- Nếu response có `Retry-After`, đọc theo hợp đồng và status; không bỏ qua quota/rate policy.
- Với gRPC, cấu hình retry policy phụ thuộc **RPC semantics, service config, commit point và khả năng dùng lại stream**, không chỉ code.
- Ghi **attempt count và attempt ID** riêng, vì một request người dùng có thể tạo nhiều upstream attempts và nhiều status khác nhau.

Ví dụ:

```text
Logical request: order-create-77
  Attempt 1 -> client timeout, backend commit completed
  Attempt 2 -> backend returns ALREADY_EXISTS
Final HTTP response: 409

Không thể kết luận:
  "Attempt 1 thất bại nên đơn chưa được tạo."
```

Nếu có lỗi nghiệp vụ trong attempt thứ hai, cần tìm **trạng thái cuối cùng của giao dịch** và khả năng yêu cầu đầu đã hoàn tất, thay vì xem mã 409 như một lỗi routing.

### 9.3. Cancellation và log 499

Khi client hủy request hoặc đóng socket trước khi proxy trả lời, một số proxy ghi `499`. Backend có thể vẫn chạy hoặc đã dừng theo cancellation; status phía backend có thể khác status trong log gateway.

Hãy lấy request ID, thời gian client cancel, ingress log và backend trace để xác định. Đừng tự động coi `499` là một HTTP response mà client đã nhận, hoặc mặc định client “lỗi” do người dùng.

## 10. Partial success, async và business outcome

### 10.1. HTTP 202 là accepted, không phải processed

Một API gửi yêu cầu tạo báo cáo và nhận:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-demo-12","state":"QUEUED"}
```

Điều này nói rằng request được **chấp nhận**; chưa chứng minh báo cáo đã hoàn thành. Cần poll status endpoint, webhook hoặc hệ thống event theo contract. Nếu một phép đo đánh dấu 202 là “business success cuối cùng”, dashboard có thể báo tốt trong khi nhiều job bị thất bại sau đó.

### 10.2. Nhiều kết quả trong một batch

Một API batch trả:

```json
{
  "batchId": "batch-demo-1",
  "items": [
    {"id":"A","status":"APPLIED"},
    {"id":"B","status":"REJECTED","reason":"OUT_OF_STOCK"}
  ]
}
```

HTTP có thể trả 200 cho request batch được xử lý, trong khi item B bị từ chối theo domain rule. Một số API có thể dùng `207 Multi-Status` theo ngữ nghĩa áp dụng, nhưng không phải mọi batch API đều dùng 207. **Không tự suy số lượng item thành công từ một HTTP status duy nhất.**

### 10.3. Lỗi xảy ra sau khi đã gửi response headers

Server streaming qua HTTP có thể gửi `HTTP 200` rồi phát nhiều chunk; sau đó connection reset. Client đã nhận status 200 nhưng stream **không hoàn tất**. gRPC server streaming tương tự: client có thể nhận vài message rồi nhận status non-OK hoặc stream reset. Cần thu **số item/message đã nhận, final status/trailer, byte count, stream completion event** và trách nhiệm transaction của ứng dụng.

### 10.4. Một lỗi nghiệp vụ có thể có nhiều cách biểu diễn

Ví dụ “đơn hàng đã tồn tại”:

- HTTP REST API có thể trả `409 Conflict` với `code=ORDER_ALREADY_EXISTS`.
- Một API khác trả `200` với `success=false, code=ORDER_ALREADY_EXISTS` theo contract lịch sử.
- gRPC API có thể trả `ALREADY_EXISTS` (code 6).
- Một background job có thể trả HTTP 202 ban đầu rồi ghi `FAILED` hoặc `DUPLICATE` ở hệ thống quản lý job.

Không thể dịch một cách máy móc giữa chúng mà không đọc **API contract và mục tiêu đo lường**.

## 11. Quan sát gói tin, HTTP/2 stream và application logs

### 11.1. Bắt gói để định vị tầng giao vận

Trên Linux với quyền capture hợp lệ:

```bash
# Thu ngắn TCP 443 của địa chỉ đích được phép thử.
sudo tcpdump -ni eth0 -s 0 -w api-flow.pcap \
  'host 203.0.113.20 and tcp port 443'

# Xem SYN/FIN/RST và thời điểm, không giải mã HTTPS.
tcpdump -nn -tttt -r api-flow.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'

# Theo dõi DNS truyền thống khi nghi phân giải sai tên.
sudo tcpdump -ni any -tttt \
  '(udp port 53 or tcp port 53)'
```

Nếu traffic đi qua proxy, NAT, VPN hoặc sidecar, IP/cổng ở mỗi đoạn có thể khác nhau. Chọn điểm bắt **đúng với kết nối thực**, thay vì chỉ dùng IP origin. Nếu HTTP/3 qua QUIC/UDP 443, bộ lọc TCP nói trên sẽ **không thấy lưu lượng ứng dụng**.

Các biểu thức Wireshark có ích:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.reset == 1
tcp.analysis.retransmission
http.response.code >= 400
http2
http2.type == 3
http2.type == 7
tcp.stream == 1
```

`http2.type == 3` là RST_STREAM và `http2.type == 7` là GOAWAY theo loại frame HTTP/2; cách phân giải field phụ thuộc phiên bản dissector. Với TLS, HTTP/2 headers/data đã được mã hóa trong TLS, vì vậy bộ lọc `http2` chỉ hiển thị đầy đủ nếu capture được giải mã theo cách được phép hoặc điểm đo quan sát được lưu lượng plaintext. **Không thấy HTTP status trong PCAP TLS chưa giải mã không chứng minh server không trả status**.

### 11.2. Transport capture không thay thế ứng dụng log

Khi HTTPS được mã hóa, packet capture thường chỉ chứng minh:

- Kết nối TCP mới hay socket cũ, gói SYN/SYN-ACK, FIN/RST.
- Có byte dữ liệu TLS và ACK/retransmission không.
- Có đủ dữ liệu đi/đến theo thời gian ở điểm bắt hay không.

Để biết **HTTP status**, **gRPC status** và **business code**, dùng log/tracing ở endpoint phù hợp, hoặc thông tin từ client. Không lưu private key để giải mã tùy tiện; chỉ dùng cơ chế quan sát đã được tổ chức cho phép.

### 11.3. Những trường log cần đồng nhất

| Trường | Tại client | Gateway/proxy | Backend |
|---|---|---|---|
| Timestamp + timezone | Khi bắt đầu/kết thúc request | Khi nhận/forward/trả response | Khi nhận/commit/trả response |
| Request/trace ID | ID logic và attempt ID | ID inbound và upstream ID | ID inbound, span ID |
| Đích thực | Hostname, IP/port, protocol | Upstream cluster/IP:port | Service/DB dependency |
| Kết quả HTTP | Status đã nhận hoặc **none** | Downstream status, upstream status | Status do app phát nếu có |
| Kết quả gRPC | Final gRPC status hoặc transport error | Chuyển tiếp status/trailers? | Method, gRPC status được tạo |
| Kết quả nghiệp vụ | Domain code | Có thể không biết | Domain code, transaction ID |
| Thời gian | DNS, TCP, TLS, first byte, total | Queue/connect/read/upstream time | DB time, processing time |
| Cancellations/retries | Deadline, attempt count | Client abort, retry, circuit breaker | Cancelled status, idempotency |

Khi một hop không có log, báo cáo rõ **chưa đủ dữ liệu** thay vì điền giá trị giả định. Sự khác biệt múi giờ hoặc đồng hồ lệch giữa máy có thể làm bạn ghép nhầm hai request. Nếu log có traceparent hoặc trace ID, dùng nó song song với timestamp, source port và method để tránh nhầm các attempt cùng lúc.

## 12. Quy trình chẩn đoán thực tế theo bảy bước

### Bước 1 — Mô tả chính xác triệu chứng

Không viết chung “API down”. Ví dụ:

> Trong 10 phút, 17/100 lần gọi GET `/inventory/items/42` từ Pod `orders` tới `api.example.com:443` thất bại. 12 lần client nhận HTTP 504, 5 lần timeout trước HTTP response. API cùng URL từ site khác có tỷ lệ lỗi thấp hơn.

Ghi source, IP/port, method, HTTP version/gRPC method, tần suất, thời điểm, VPN, proxy và dữ liệu đối chứng. **Tách loại lỗi ngay từ đầu**.

### Bước 2 — Xác định endpoint và hop nào tạo kết quả

DNS có thể trả nhiều A/AAAA/CDN; HTTPS có thể đi qua proxy. Tra DNS/IP, route và đầu TCP/TLS đang kết nối. Nếu có LB/ingress, dựng sơ đồ các hop và vị trí kết thúc TLS.

### Bước 3 — Xác nhận có HTTP response hay không

Từ client, ghi `curl` exit code, HTTP status, stderr và các mốc DNS/TCP/TLS/first byte. Nếu không có response, điều tra đúng giai đoạn transport. Nếu nhận response, hỏi **nó do thành phần nào tạo**.

### Bước 4 — Đọc gRPC status và business code

Nếu giao thức gRPC, lấy final `grpc-status` và trailers hoặc client-side transport error. Nếu HTTP JSON, đọc contract, response code trong body, kết quả xử lý từng item/job. Đừng chỉ thấy `200` rồi đánh dấu thành công.

### Bước 5 — Ghép log qua các hop

Tra request ID và span ID ở gateway, upstream/backend và dependency. Với HTTP 502/503/504, quan tâm upstream connect/read error, backend healthy, timeout budget, cancellation và retry. Với business rejection, xem domain rule và DB state thay vì thay route.

### Bước 6 — Kiểm tra giả thuyết bằng phép thử ít gây tác động

Cố định IP bằng `curl --resolve`, so sánh nguồn khác, đối chiếu TCP-only nếu cần, gRPC reflection với method read-only, capture ngắn đúng điểm. Thay **một biến tại một thời điểm**; tránh test ghi dữ liệu hoặc làm quá tải endpoint.

### Bước 7 — Xác minh toàn chuỗi và tác dụng phụ

Sau khi chủ sở hữu khắc phục, đo lại request error rate theo **transport / HTTP / gRPC / business**, kiểm tra cùng nguồn/IP/method, latency, retries và trạng thái nghiệp vụ thực. Một thay đổi có thể giảm HTTP 504 nhưng tăng duplicate orders vì retry; chỉ nhìn 5xx là chưa đủ.

## 13. Sáu tình huống thực hành

### Tình huống A — Client báo “HTTP 0” khi TCP không kết nối

**Triệu chứng:** Monitoring hiển thị `http_status=0`, `curl` báo connect timeout, trong packet capture có SYN lặp nhưng không thấy SYN-ACK.

**Bằng chứng:**

```text
curl: Failed to connect to api.example.com port 443: Connection timed out
http_code: 000
tcpdump: SYN, SYN retransmission; no SYN-ACK at client
```

**Phân tích:** Không có HTTP status hợp lệ tại client. Đây là vấn đề **trước HTTP**; ưu tiên route, source IP, gateway/ARP, firewall, TCP listener và đường về. Đừng báo “server trả HTTP 500”.

**Kiểm tra tiếp:** Capture ở gateway/TLS endpoint nếu có quyền để xác định SYN có đến không và SYN-ACK có quay lại không; đối chiếu cùng IP/cổng, không chỉ hostname.

### Tình huống B — HTTP 200 nhưng tạo đơn bị từ chối

**Triệu chứng:** Metrics dựa trên HTTP status báo success 100%, nhưng người dùng vẫn thấy thao tác đặt hàng thất bại.

**Response:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"code":"OUT_OF_STOCK","orderId":null}
```

**Phân tích:** HTTP response đã được trả thành công theo contract hiện tại, nhưng nghiệp vụ từ chối. Không phải lỗi TCP hay TLS. Cần đối chiếu contract và metrics domain success/error; nếu tổ chức muốn chuẩn hóa HTTP 409/422, đó là thay đổi thiết kế API cần phối hợp client và backend, **không phải hotfix mạng**.

**Kiểm tra tiếp:** Backend log theo request ID, tồn kho, rule đặt hàng, tỷ lệ `OUT_OF_STOCK`. Dashboard nên tách `transport_success`, `http_success` và `business_success` thay vì chỉ một tỷ lệ 200.

### Tình huống C — Gateway trả HTTP 504, backend vẫn hoàn thành giao dịch

**Triệu chứng:** Client nhận 504 sau 3 giây; backend log ghi lệnh ghi dữ liệu hoàn tất ở giây thứ tư.

```text
Client -> Ingress: TCP/TLS OK
Ingress -> Backend: request forwarded
Ingress -> Client: HTTP 504 after 3s
Backend: transaction COMMITTED after 4s
```

**Phân tích:** 504 cho biết gateway đã hết hạn chờ upstream; **không chứng minh backend rollback**. Nếu client tự retry POST mà không có idempotency key, có nguy cơ ghi hai lần.

**Kiểm tra tiếp:** Ingress upstream read timeout, backend latency, request/transaction ID, DB commit, cancellation behavior, retry policy. Cách giải quyết có thể là cải thiện latency hoặc thiết kế tác vụ async/idempotent, không chỉ tăng timeout.

### Tình huống D — gRPC HTTP/2 200 nhưng RPC thất bại

**Triệu chứng:** Proxy access log ghi `:status=200` cho lời gọi `InventoryService/GetItem`; gRPC client báo `NOT_FOUND`.

**Trailers giả định:**

```text
:status: 200
content-type: application/grpc
grpc-status: 5
grpc-message: item%20not%20found
```

**Phân tích:** HTTP/2 transport đã trả response gRPC, còn final RPC status là **NOT_FOUND**. Kiểm tra method, ID, tenant và domain contract. Không báo rằng “HTTP/2 200 nên gRPC đã OK”.

**Kiểm tra tiếp:** `grpcurl -vv` với method đọc, log backend theo request ID và các trailer thực; không khẳng định lỗi DNS hay route khi transport thành công.

### Tình huống E — gRPC stream đang chạy bị reset giữa chừng

**Triệu chứng:** gRPC server streaming bắt đầu thành công, client nhận 12 message nhưng stream kết thúc với transport error; dashboard chỉ đọc HTTP `:status=200` nên đánh dấu thành công.

**Phân tích:** Status HTTP đầu stream không phải **final status của RPC**. Có thể có HTTP/2 `RST_STREAM`, deadline/cancellation hoặc proxy timeout. Cần xác minh `grpc-status` cuối, số message, GOAWAY/RST_STREAM, error log client/server, retry và semantics của dữ liệu đã nhận.

**Kiểm tra tiếp:** Log stream ID, gRPC method, deadline, cancellation, upstream proxy; một số chunk đã tới client không bảo đảm kết quả xử lý đã hoàn tất. Với streaming có side effects, retry từ đầu có thể tạo dữ liệu trùng.

### Tình huống F — HTTP 502 do upstream TLS, không phải TLS của client

**Triệu chứng:** `curl -v` từ client cho thấy TLS handshake tới gateway thành công, sau đó nhận HTTP 502. Gateway log ghi `upstream SSL certificate verify failed`.

**Phân tích:** Client→gateway TLS **đã hoàn tất**; gateway→backend là một TLS session khác và certificate upstream không đạt chính sách. Không sửa chứng chỉ hoặc CA trên client nếu chứng cứ cho thấy lỗi tại upstream proxy.

**Kiểm tra tiếp:** Hostname/SNI upstream, CA trust của gateway, certificate chain backend, TLS version, gateway log và capture phía gateway→backend nếu cần. Sau xử lý, xác minh HTTP response và backend business result, không chỉ TLS connect.

## 14. Mẫu báo cáo kết quả theo ba lớp

Báo cáo giả định, chỉ minh họa:

```text
Sự cố                : Inventory API có timeout và HTTP 504 chập chờn
Thời gian             : 2026-12-08 09:15–09:25 ICT (UTC+07:00)
Nguồn                 : Pod orders (namespace và IP ghi trong ticket)
Đích                  : api.example.com -> 203.0.113.20:443
Protocol              : HTTPS HTTP/2, GET /inventory/items/42
Proxy/LB              : Ingress -> API gateway -> inventory-service
Tổng số phép thử      : 100
Transport failures    : 5 không có HTTP status, TCP/read timeout phân loại riêng
HTTP errors           : 12 nhận 504 do ingress
HTTP 2xx              : 83 phản hồi đầy đủ theo phép thử
Business errors       : 7/83 có OUT_OF_STOCK; không tính là transport fail
Request IDs           : req-demo-101..req-demo-200 (dữ liệu minh họa)
Client evidence       : curl exit code và HTTP status tách riêng, có timestamps
Ingress evidence      : upstream_read_timeout tại 12 request IDs
Backend evidence      : 3 request dù ingress 504 vẫn đã hoàn tất xử lý
Giả thuyết            : Độ trễ upstream vượt giới hạn; một nhóm lỗi khác
                        liên quan transport phải điều tra riêng
Chưa xác nhận         : 5 transport errors do hop nào; timeout budget ra sao
Bước tiếp             : Ghép trace và capture hai điểm; đánh giá retry idempotent
Sau thay đổi          : Kiểm tra transport, HTTP, gRPC (nếu có), business metrics,
                        latency, duplicated transactions và tải upstream
```

Đừng gộp mẫu số không rõ ràng: `HTTP 2xx rate` chỉ tính **các request có response hợp lệ** hoặc tính trên **toàn bộ attempts** tùy định nghĩa; phải nêu rõ. Tỷ lệ **business success** dùng contract/domain outcome làm mẫu số thích hợp, có thể cần bỏ qua các request chưa đến ứng dụng. Nếu có retry, tách **logical request** và **attempt** để tránh đếm sai.

## 15. Sai lầm phổ biến khi nhìn HTTP status

- **“Không thấy HTTP status thì server trả 500.”** Không có response là một kết quả transport khác với 500 được gửi.
- **“curl exit 0 nghĩa HTTP 200.”** Mặc định curl có thể exit 0 khi nhận 404/500; phải đo cả `http_code`.
- **“HTTP 200 chứng minh nghiệp vụ thành công.”** Payload có thể báo domain error; với streaming, response có thể bị cắt.
- **“HTTP 502 chắc backend sập.”** Có thể upstream TLS failure, invalid response, reset, protocol mismatch hoặc gateway issue.
- **“HTTP 504 chứng minh backend không xử lý.”** Backend có thể vẫn hoàn thành sau khi gateway/client timeout.
- **“HTTP 429/503 nên retry ngay lập tức.”** Cần backoff, Retry-After và phân biệt thao tác idempotent/không idempotent.
- **“499 là status client nhận được.”** Trong một số sản phẩm đó chỉ là mã log nội bộ biểu thị client đóng trước.
- **“gRPC qua HTTP/2 200 nghĩa grpc-status 0.”** Cần đọc trailers/final status.
- **“UNAVAILABLE luôn là HTTP 503.”** gRPC library có thể sinh lỗi từ nhiều sự kiện transport, không phải HTTP status do server gửi.
- **“Không có grpc-status là RPC OK.”** Có thể stream reset/missing trailers/protocol error.
- **“Đã nhận vài message stream nên RPC thành công.”** Final status, trailers và stream completion mới quan trọng.
- **“Cứ 4xx là sai phía client; 5xx là network.”** Cần contract, điểm trả response, WAF, proxy và backend logs.
- **“Thay timeout ở tất cả hop sẽ sửa lỗi.”** Làm mất khả năng xác định nguyên nhân, có thể tăng tải và giữ request thất bại lâu hơn.
- **“Bỏ TLS verify cho nhanh.”** Làm mất xác minh danh tính; không phải cách sửa lỗi upstream certificate.
- **“Một lần curl thành công nghĩa toàn hệ thống khỏe.”** DNS có nhiều IP, load balancing, cache và intermittent errors cần đo mẫu đủ, theo từng endpoint.
- **“PCAP mã hóa phải có HTTP status rõ ràng.”** Với HTTPS và HTTP/2 trên TLS, nội dung thường không đọc được nếu không giải mã hợp lệ.

## 16. Câu hỏi và bài tập tự kiểm tra

### Bài tập 1 — Hai loại “timeout”

Lượt A không nhận SYN-ACK, `curl` có `http_code=000`; lượt B TCP/TLS thành công và nhận HTTP 504 sau 3 giây. Hãy phân loại.

**Đáp án:** A không có HTTP response, nghi lỗi trước HTTP ở TCP/IP/đường về/firewall. B có status 504 từ gateway/server đã phản hồi; cần kiểm tra upstream timeout và log cùng request ID. Không gọi cả hai là “backend trả 504”.

### Bài tập 2 — HTTP 200 nhưng payment thất bại

`HTTP/1.1 200 OK` cùng JSON `{"success":false,"code":"INSUFFICIENT_BALANCE"}`. Bộ giám sát chỉ đếm HTTP non-2xx là lỗi; kết quả có đáng tin không?

**Đáp án:** Không đủ cho nghiệp vụ. HTTP status thể hiện response HTTP OK theo contract, nhưng giao dịch bị từ chối. Cần đo business code và xác định success theo API contract, không tự phân loại lỗi hạ tầng.

### Bài tập 3 — Curl exit code và response status

`curl -sS -o /dev/null -w '%{http_code}' ...` in `500` nhưng shell exit code bằng 0. Có mâu thuẫn không?

**Đáp án:** Không. HTTP 500 là status được trả; curl không dùng `--fail` theo mặc định nên có thể hoàn tất việc nhận response thành công ở cấp công cụ. `--fail-with-body` có thể cho exit 22 với HTTP từ 400, nhưng vẫn phải ghi cả status lẫn body/log.

### Bài tập 4 — gRPC status trong trailers

Client nhận HTTP/2 `:status=200` và `grpc-status=8`. Kết quả gì?

**Đáp án:** RPC có final status **RESOURCE_EXHAUSTED**, không phải OK. Kiểm tra quota, tài nguyên, concurrency, rate limit và contract của method. HTTP/2 200 chỉ nói response gRPC đã được truyền theo giao thức HTTP.

### Bài tập 5 — 504 và trạng thái giao dịch

Client nhận 504 khi POST tạo đơn, backend ghi nhận đã commit. Có thể retry ngay cùng payload không?

**Đáp án:** Không an toàn nếu thiếu idempotency/deduplication. Cần tra transaction ID và trạng thái thực; sử dụng idempotency key hoặc semantics API có kiểm soát để tránh tạo trùng. Timeout không chứng minh request chưa được xử lý.

### Bài tập 6 — Streaming chỉ thấy 200

gRPC stream trả 20 message rồi kết thúc do `RST_STREAM`, không nhận `grpc-status: 0`. Dashboard ghi success vì HTTP 200. Cần sửa đo lường thế nào?

**Đáp án:** Theo dõi final gRPC status/transport error và stream completion, số message/bytes đã nhận, deadline và cancellation; HTTP 200 đầu stream không đủ. Phân biệt partial results và success toàn RPC.

### Bài tập 7 — Gateway status khác backend status

Ingress log `downstream_status=502`, `upstream_status=(empty)`, backend không có request ID tương ứng. Bạn có chắc backend process bị crash không?

**Đáp án:** Chưa. Có thể ingress không kết nối/không đọc được response upstream vì DNS, TCP/TLS, invalid response hoặc sai routing; backend log có thể không đầy đủ. Cần error detail ở ingress, endpoint/cluster health, capture và log đồng bộ.

### Bài tập 8 — Một request, ba mã khác nhau

Cùng logical request có hai attempts. Attempt 1 client timeout, backend đã xử lý thành công; attempt 2 nhận HTTP 409 `ORDER_ALREADY_EXISTS`. Hãy xác định điều gì cần đo.

**Đáp án:** Tách logical request ID/attempt IDs, client transport error, HTTP status từng attempt và trạng thái nghiệp vụ cuối cùng trong DB. Kết quả giao dịch có thể là “đã tạo thành công một lần” dù attempt cuối trả 409; dashboard chỉ nhìn status cuối có thể sai.

### Bài tập 9 — Phân biệt gRPC lỗi nghiệp vụ và transport

Một RPC trả `NOT_FOUND` cho ID không tồn tại; RPC khác trả `UNAVAILABLE` và client log kèm “HTTP/2 GOAWAY”. Có nên xử lý cả hai bằng tăng timeout?

**Đáp án:** Không. `NOT_FOUND` có thể là domain outcome dự kiến; kiểm tra ID và dữ liệu. `UNAVAILABLE` kèm GOAWAY gợi ý sự kiện transport/connection/gateway, cần xem gRPC client/server log, connection lifetime, proxy/retry; tăng timeout có thể không đúng nguyên nhân.

---

**Ghi nhớ:** Một lần gọi API phải được đọc qua **ba câu hỏi riêng**: **(1) dữ liệu có đi qua đường mạng và kết nối thành công không; (2) HTTP/gRPC thực sự trả mã nào, tại hop nào; (3) thao tác nghiệp vụ có đạt kết quả không?**. Dùng status code cùng packet capture, proxy/backend logs, request ID, deadlines và phép thử có kiểm soát để khoanh vùng nguyên nhân; đừng để một con số 200, 500 hoặc 504 thay thế toàn bộ chẩn đoán.

