# Phản hồi 502, 503 và 504 phát sinh ở các vị trí khác nhau

Bạn gọi `GET https://api.example/orders/42` và nhận `502 Bad Gateway`. Người trực ứng dụng kiểm tra backend nhưng thấy API vừa xử lý một request thành công. Một phút sau, client thấy `503 Service Unavailable` dù backend có nhiều CPU rảnh. Cuối ngày, một `POST /payments` nhận `504 Gateway Timeout` nhưng tài khoản khách hàng đã bị trừ tiền. Ba hiện tượng này **không nhất thiết mâu thuẫn**: trong hành trình HTTP nhiều tầng, CDN, reverse proxy, API gateway, service mesh và origin có thể **tự tạo response**, forward response của tầng khác hoặc mất khả năng trả response sau khi đã gửi một phần dữ liệu.

Mục tiêu của bài là giúp phân biệt **ngữ nghĩa HTTP của 502/503/504** với **vị trí phát sinh và cách ánh xạ lỗi cụ thể của từng sản phẩm proxy**. Chỉ nhìn status code không đủ để kết luận origin hỏng, kết nối TLS thất bại, pool cạn hay request chưa được thực thi. Cần ghép **request ID, nguồn tạo response, lỗi ở pha nào, dấu vết kết nối, timeout và retry policy** để biết điều gì đã thực sự xảy ra.

Đây là một bài độc lập trong chương **Trung gian HTTP**, thuộc mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mô-đun bao quát URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời rèn cách đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để client–server giao tiếp đúng ngữ nghĩa. Ở đây, ta tập trung vào **lỗi giữa các hop**, đặc biệt khi client chỉ thấy mã cuối cùng.

Sau bài, bạn có thể:

1. Giải thích đúng ngữ nghĩa `502`, `503`, `504` theo HTTP và phân biệt với `400`, `401`, `403`, `408`, `429`, `431`.
2. Vẽ được chuỗi **client → CDN/WAF → gateway → service mesh → origin** và chỉ ra mỗi nơi có thể tự phát lỗi hoặc forward lỗi upstream.
3. Tách lỗi DNS/connect/TLS/ALPN, HTTP parsing/framing, connection pool, unhealthy endpoints, queue saturation, response-header timeout và response-body stall.
4. Phân biệt **origin trả 503** với **gateway tự tạo 503**; **gateway chờ origin quá hạn** với **CDN chờ gateway quá hạn**.
5. Đọc H1/H2/H3, `Host`/`:authority`, `Via`, `Forwarded`, correlation IDs và log sao cho không giả định metadata tự khai là bằng chứng đáng tin.
6. Xử lý HTTP retries, timeouts, response streaming và các request có tác dụng phụ mà không vô tình tạo duplicate transactions.
7. Thiết kế budget, health probes, admission control và log/metrics để khoanh vùng lỗi theo **hop và phase**.
8. Phân tích các tình huống bằng ví dụ Java 11 **mô phỏng trong bộ nhớ, không kết nối mạng** và bài tập có lời giải.

## 1. Câu hỏi đầu tiên: ai thực sự tạo response?

Trong một hành trình minh họa:

~~~mermaid
flowchart LR
    C["Client"] -->|"H3/HTTPS"| E["CDN + WAF"]
    E -->|"H2/TLS"| G["API gateway"]
    G -->|"H2 hoặc H1"| M["Service mesh"]
    M --> O["Origin service"]
    O --> M
    M --> G
    G --> E
    E --> C
~~~

Một request có thể có **nhiều kết cục hợp lệ về mặt kiến trúc**:

- CDN không thể kết nối gateway, nên **CDN tạo final response** mà origin chưa nhận request.
- Gateway không tìm thấy một upstream healthy, nên **gateway tạo 503**; backend hoàn toàn không nhận request này.
- Origin chủ động trả `503` do maintenance; gateway **forward response 503 đó** về client mà không phải chính gateway đang overload.
- Gateway chuyển request tới origin và chờ quá thời hạn, nên **gateway tạo 504**; origin có thể vẫn đang xử lý.
- Origin trả HTTP headers không hợp lệ, gateway không thể dùng response ấy, nên **gateway có thể tạo 502** tùy tình huống/proxy.
- CDN có một bản cache hợp lệ hoặc được phép dùng stale response khi origin lỗi, nên client có thể thấy `200` trong lúc origin vừa gặp sự cố.

### 1.1. Phân biệt ba vai trò trên mỗi hop

| Thuật ngữ | Nghĩa trong ngữ cảnh điều tra |
|---|---|
| **Response producer** | Thành phần thực sự tạo status, headers và content của response đang xét |
| **Response forwarder** | Thành phần nhận response rồi chuyển tiếp về phía client, có thể biến đổi một số fields theo chính sách |
| **Upstream dependency** | Server hoặc proxy mà một intermediary đang liên hệ để hoàn thành request |

Một thành phần có thể **vừa là server đối với hop downstream, vừa là client đối với hop upstream**. Ví dụ gateway nhận request từ CDN trong vai trò HTTP server; khi gọi origin, nó là HTTP client. Vì vậy “gateway timeout” chỉ có nghĩa khi bạn biết gateway **nào**, chờ **ai** và đang chờ **điều gì**.

### 1.2. Ma trận điểm tạo response

| Response client nhận | Có thể do ai tạo? | Origin có chắc đã thấy request? |
|---|---|---|
| `502 Bad Gateway` | CDN, gateway, service proxy hoặc một thành phần gateway khác | **Không** |
| `503 Service Unavailable` | CDN, gateway, service proxy, hoặc chính origin | **Không** |
| `504 Gateway Timeout` | CDN, gateway, service proxy hoặc tầng timeout đang làm gateway | **Không** |
| `200 OK` | Origin hoặc cache/intermediary được phép | **Không** nếu cache hit |

Các dòng là **khả năng**, không phải phép phân loại tuyệt đối. Một response `503` do origin tạo có thể được CDN forward về client; một `502` do gateway tạo có thể mang `Server` header của CDN sau khi response được đóng gói lại. Không coi tên phần mềm trong một header là bằng chứng duy nhất về nguồn.

### 1.3. Một status cuối có thể che nhiều attempts

~~~text
Client request 1 lần
  └─ CDN gửi tới Gateway lần 1
       └─ Gateway thử Origin A → lỗi connect
       └─ Gateway thử Origin B → timeout
  └─ CDN retry Gateway lần 2 theo policy
       └─ Gateway không có backend sẵn sàng → 503
  └─ Client chỉ nhìn final status = 503
~~~

Không thể suy “toàn bộ quá trình chỉ có một lỗi 503” từ status cuối. Ngược lại, một client có thể được nhận response thành công dù có lỗi ở attempt trước. **Attempt logs và correlation IDs** mới giúp khôi phục diễn biến.

## 2. Ba mã 502, 503, 504: ngữ nghĩa HTTP trước khi xét sản phẩm

Ba status đều thuộc họ **5xx Server Error** nhưng diễn tả vấn đề khác nhau.

| Status | Tên chuẩn | Ý chính theo HTTP Semantics |
|---|---|---|
| `502` | **Bad Gateway** | Server đang đóng vai gateway/proxy đã nhận một response **không hợp lệ** từ upstream/inbound server khi cố hoàn thành request |
| `503` | **Service Unavailable** | Server hiện không thể xử lý request do **quá tải tạm thời hoặc bảo trì** theo ngữ nghĩa trạng thái |
| `504` | **Gateway Timeout** | Server đang đóng vai gateway/proxy **không nhận được phản hồi đúng hạn** từ upstream mà nó cần để hoàn thành request |

Các mô tả tóm tắt ngữ nghĩa HTTP theo **RFC 9110**. Trong triển khai, một proxy có thể ánh xạ DNS failure, TCP connection refused, TLS handshake failure, stream reset, upstream connection close hoặc no healthy upstream thành `502`, `503` hoặc lỗi/đóng kết nối khác **theo sản phẩm và chính sách**. Không biến những quy ước phổ biến thành khẳng định RFC bắt buộc mọi sản phẩm trả một status giống nhau.

### 2.1. `502 Bad Gateway`

Một response:

~~~http
HTTP/1.1 502 Bad Gateway
Content-Length: 0

~~~

có thể xuất hiện khi gateway không sử dụng được upstream response theo chính sách/protocol, ví dụ upstream gửi HTTP status line malformed, field syntax/framing không hợp lệ hoặc một lỗi chuyển đổi giao thức cụ thể. Các sản phẩm cũng thường dùng `502` cho một số lỗi kết nối/TLS upstream. **Cần đọc lý do cụ thể trong gateway log**; status không cho biết chính xác exception.

### 2.2. `503 Service Unavailable`

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Length: 0

~~~

`503` có thể do origin đang bảo trì, quá tải, gateway không có endpoint healthy, hàng đợi đầy, hoặc một loại unavailable được chính sách proxy ánh xạ thành `503`. `Retry-After: 30` là **gợi ý chờ 30 giây**, không bảo đảm service sẽ hồi phục hoặc request được phép chạy lại an toàn.

### 2.3. `504 Gateway Timeout`

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Length: 0

~~~

`504` nói về việc gateway/proxy không nhận được **timely response** từ upstream cần thiết. Đó có thể là proxy chờ headers upstream quá hạn, hoặc một deadline upstream theo cách triển khai. Nhưng một **client-local timeout** không tự là `504`: nếu client hủy kết nối trước khi server trả status, có thể không có HTTP response nào.

### 2.4. 5xx không nhất thiết đồng nghĩa backend đã trả 5xx

~~~text
Client GET → CDN → Gateway → Origin

Origin trả 200  → Gateway forward → CDN trả 200
Origin trả 503  → Gateway forward → CDN trả 503
Origin không trả response kịp → Gateway tạo 504 → CDN forward 504
Gateway không kết nối Origin → Gateway tạo 502/503 theo policy
CDN không kết nối Gateway → CDN tự tạo lỗi, Origin không nhận request
~~~

Phải hỏi **“status phát sinh ở đâu?”** trước khi hỏi **“tại sao backend trả 5xx?”**.

## 3. Cùng một status nhưng nguyên nhân và vị trí khác nhau

### 3.1. 502 do CDN, gateway hoặc service mesh

Ví dụ:

~~~text
Scenario A
Client → CDN ─X─ Gateway
CDN không dùng được response/kết nối upstream → CDN tạo 502 theo policy.

Scenario B
Client → CDN → Gateway ─X─ Origin
Gateway không dùng được upstream response → Gateway tạo 502.

Scenario C
Client → CDN → Gateway → Sidecar ─X─ Origin
Sidecar phát hiện upstream protocol error → Sidecar tạo lỗi;
gateway/CDN chuyển tiếp hoặc biến đổi thành response client thấy.
~~~

Trong A, origin có thể không biết request tồn tại. Trong B/C, origin có thể đã nhận **một phần** request hoặc đã xử lý, tùy thời điểm lỗi.

### 3.2. 503 do origin khác 503 do gateway

~~~mermaid
flowchart TD
    C["Client"] --> G["Gateway"]
    G --> Q{"Có upstream healthy / slot?"}
    Q -->|"Không"| X["Gateway tự tạo 503"]
    Q -->|"Có"| O["Origin"]
    O --> S{"Origin có sẵn sàng?"}
    S -->|"Không"| Y["Origin tự trả 503"]
    S -->|"Có"| Z["Origin trả kết quả"]
    X --> C
    Y --> G
    Z --> G
~~~

Hai đường đều có thể dẫn tới client nhìn thấy `503`, nhưng cách sửa khác nhau:

- **Gateway-generated 503:** kiểm tra route, service discovery, health check, circuit breaker, upstream pool, queue và admission control.
- **Origin-generated 503:** kiểm tra maintenance, load, DB/thread pool, readiness của origin, cùng policy bảo vệ khi không thể phục vụ.

### 3.3. 504 ở gateway khác 504 ở CDN

~~~text
Client → CDN (timeout chờ gateway = 6s)
            → Gateway (timeout chờ origin = 10s)
                      → Origin
~~~

Nếu origin cần 8 giây, **CDN có thể hết hạn 6 giây trước**, ngay cả khi gateway vẫn đang chờ origin trong 10 giây. Client có thể nhận lỗi do CDN tạo; gateway có thể tiếp tục xử lý hoặc hủy upstream theo cancellation policy. **Không kết luận gateway-origin timeout bằng 6 giây** chỉ từ thời gian client thấy lỗi.

### 3.4. Phản hồi có thể bị thay đổi tại tầng sau

Một gateway có thể chuẩn hóa một số upstream 5xx thành error body JSON, thêm correlation ID hoặc che các chi tiết nội bộ; một CDN có thể có trang lỗi riêng. Khi đó:

~~~text
Origin status = 503
Gateway downstream status = 503 hoặc status thay đổi theo policy
CDN public status = 503 hoặc status thay đổi theo policy
Client final status = thứ thực sự nhận được
~~~

Đối với hệ thống cần truy vết, nên ghi **upstream_status, gateway_response_status, downstream_status và source** tách biệt. Không dùng response text hoặc `Server` header làm bằng chứng duy nhất.

### 3.5. Một lỗi có thể xảy ra trước khi request tới origin

Các giai đoạn như DNS lookup, mở TCP connection, TLS handshake, chọn upstream pool hay chờ queue đều có thể thất bại **trước khi origin đọc HTTP message**. Ngược lại, timeout trong lúc chờ response body có thể xảy ra **sau khi origin đã hoàn thành tác dụng nghiệp vụ**. Cần đánh dấu thời điểm **upstream request bytes sent** và **response bytes received**, không chỉ status.

## 4. Những lỗi thường được proxy ánh xạ thành 502

### 4.1. Upstream trả HTTP response malformed

Một gateway HTTP/1.1 mong đợi một status-line hợp lệ, chẳng hạn:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2

{}
~~~

Nếu upstream thay bằng text không phải HTTP response hợp lệ, ví dụ:

~~~text
THIS IS NOT AN HTTP RESPONSE
~~~

gateway có thể không parse được response và phát `502`. Không nên cố đưa nội dung text malformed về client như một response đã được xác thực.

### 4.2. Framing không hợp lệ hoặc message incomplete

HTTP/1.1 có quy tắc xác định message body bằng `Content-Length`, transfer codings, status/method và connection close phù hợp. Nếu upstream:

- Khai `Content-Length` mâu thuẫn hoặc không hợp lệ.
- Gửi H1 chunked coding không đúng cú pháp.
- Đóng kết nối khi response body còn thiếu so với độ dài đã công bố.
- Gửi fields/status không hợp lệ theo HTTP parser của gateway.

thì gateway có thể báo **upstream protocol error**, reset stream hoặc tạo `502` nếu **chưa commit response** về client.

### 4.3. DNS/connect/TLS failures: thường thấy với 502 nhưng không phải định luật

~~~text
Gateway
  ├─ DNS lookup service.internal: failed
  ├─ TCP connect: connection refused
  ├─ TLS handshake: certificate name mismatch
  ├─ ALPN / HTTP version: không tương thích
  └─ Upstream connection reset before valid response
~~~

Nhiều proxy ánh xạ một hoặc vài lỗi trên thành `502` hoặc một status gateway khác. **RFC 9110 không quy định bảng “mỗi exception → đúng một status” cho mọi implementation**. Do đó khi debug phải đọc error reason và phase thật, không dừng tại mã 502.

### 4.4. Ví dụ đổi protocol H1 sang H2/H3

Một gateway nhận H1 rồi forward H2 cần đổi start-line, `Host`, `:authority`, body framing và connection-specific fields đúng chuẩn. Nếu nó copy:

~~~http
Connection: keep-alive
Transfer-Encoding: chunked
~~~

vào H2 field block như thường fields, thông điệp không hợp lệ theo H2. Lỗi protocol chuyển đổi có thể bị middleware/gateway surface dưới dạng 502 hoặc stream error. **Giải pháp là sửa protocol translation**, không chỉ tăng timeout.

### 4.5. Khi upstream trả `503` hợp lệ

Một upstream response:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Length: 0

~~~

là **một HTTP response hợp lệ**. Gateway có thể forward `503` theo chính sách, không nên mặc định biến thành `502` chỉ vì nó là status 5xx. Tương tự, origin trả `404` không đồng nghĩa gateway không kết nối được origin.

### 4.6. Những điều 502 không chứng minh

- Không chứng minh **origin application code** đã chạy.
- Không chứng minh **origin bị quá tải**; có thể là TLS/config/protocol.
- Không chứng minh **mọi gateway đều lỗi**; có thể chỉ một upstream connection.
- Không chứng minh request an toàn để thử lại; origin có thể đã đọc request trước khi response malformed.
- Không chứng minh endpoint public TLS có vấn đề; TLS có thể hỏng ở hop **gateway→origin**.

## 5. Những tình huống 503 từ origin, gateway và edge

### 5.1. Origin chủ động bảo trì

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 02 Dec 2026 10:00:00 GMT
Content-Length: 0

~~~

`Retry-After` có thể là một **HTTP-date** như trên hoặc một số giây. Đây là hướng dẫn thời điểm thử lại; caller vẫn cần kiểm tra session/authorization, deadlines và idempotency. Giá trị ngày tháng ở đây chỉ là ví dụ cú pháp, không mô tả lịch bảo trì thật.

### 5.2. Gateway không thấy healthy endpoints

Một gateway có route hợp lệ nhưng:

~~~text
orders-service:
  instance A: readiness false
  instance B: TLS handshake failing
  instance C: draining
~~~

Gateway có thể từ chối vì không có upstream phù hợp (thường gặp `503` trong một số sản phẩm). **Không phải mọi endpoint đều đã chết**; readiness false, discovery stale hoặc route mapping sai cũng khiến pool được coi là không khả dụng.

### 5.3. Saturated queue hoặc connection pool

~~~text
Inbound 500 req/s → Gateway queue → Backend capacity 100 req/s
                           ↑
                 queue đầy / quá hạn chờ
~~~

Khi lưu lượng đến vượt khả năng phục vụ ổn định, gateway có thể thực hiện **load shedding** và trả `503` hoặc status policy khác. Tăng queue vô hạn chỉ dời thời điểm thất bại, làm tăng latency và chiếm RAM.

### 5.4. Circuit breaker và per-service budgets

Gateway có thể ngừng gửi requests vào upstream khi tỷ lệ lỗi vượt ngưỡng, hoặc khi concurrent calls đang ở mức giới hạn. Một `503` trong trạng thái circuit open **không nhất thiết** cho biết origin đã nhận request hiện tại. Cần log:

~~~text
response_source=gateway
decision=circuit_open
upstream_attempts=0
downstream_status=503
~~~

Các field trong log là **tên minh họa**, không phải định dạng bắt buộc của một proxy.

### 5.5. `503` không tự chứng minh công suất CPU

CPU origin rảnh nhưng `503` vẫn có thể do:

- DB connection pool cạn.
- Worker/thread/stream concurrency limit đầy.
- Queue wait time vượt policy.
- Không có healthy endpoints do readiness probe hoặc discovery.
- Một dependency nội bộ không khả dụng.
- Mismatch host/route khiến không có upstream.

Cần đo **active requests, queue, pool, readiness, memory và downstream/upstream metrics**, không chỉ CPU.

## 6. 504 và câu hỏi quan trọng: gateway đã chờ ở pha nào?

HTTP exchange không phải một thao tác chờ duy nhất. Một gateway có thể:

~~~text
Nhận request từ client
   ↓
Chọn route / pool
   ↓
Chờ slot trong hàng đợi
   ↓
DNS → TCP/QUIC connect → TLS handshake
   ↓
Gửi request headers và body
   ↓
Chờ upstream response headers
   ↓
Đọc upstream response body / trailers
   ↓
Chuyển response về client
~~~

Mỗi pha có thể có timeout/deadline riêng, và **việc ánh xạ sang 504 phụ thuộc trạng thái HTTP và implementation**. Ví dụ một gateway chờ upstream response headers quá lâu có thể tạo `504` trước khi gửi response cho client. Nếu nó đã chuyển `200` và body một phần xuống client, lỗi body idle về sau thường phải reset/đóng stream thay vì thay status thành `504`.

### 6.1. Connect timeout

Gateway không mở được kết nối upstream trong khoảng cho phép:

~~~text
gateway.connect(upstream) → timeout
~~~

Đây là timeout **thiết lập hop**. Một số proxy thể hiện bằng `502`, `503`, `504` hoặc lỗi khác tùy chính sách và giai đoạn; không suy `504` là bắt buộc cho mọi TCP connect timeout. Điều chắc chắn hơn từ log là `phase=connect` và `upstream_request_sent=false`, nếu các giá trị này được quan sát chính xác.

### 6.2. TLS handshake timeout hoặc certificate failure

~~~text
Gateway → TLS handshake → Origin
             |
             +-- timeout / certificate validation error
~~~

Đây có thể xảy ra **trước khi gửi HTTP request upstream**. Certificate error không đơn thuần là backend “xử lý quá chậm”. Cần xem peer identity, certificate SAN, trust store, SNI, ALPN và TLS logs. Không tắt TLS hostname verification chỉ để khiến `502` biến mất.

### 6.3. Upstream response-header timeout

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /reports
    G->>O: Request headers
    Note over O: Tính toán 15 giây
    Note over G: Header wait timeout 5 giây
    G-->>C: 504 Gateway Timeout
    O-->>G: 200 OK đến quá muộn
~~~

Đây là tình huống điển hình dễ hiểu cho `504`: gateway không có response upstream đủ sớm để hoàn thành request theo deadline. Nhưng origin có thể vẫn chạy khi gateway đã trả lỗi, trừ khi cancellation được truyền và origin thực sự dừng.

### 6.4. Response body idle timeout

Origin trả headers:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Transfer-Encoding: chunked

~~~

Gateway đã forward `200` về client và bắt đầu chuyển các event. Sau đó origin im lặng quá idle timeout. Gateway không thể hợp lệ “đổi” status của **cùng response** thành `504` đã xảy ra sau `200`. Nó có thể đóng/reset stream hoặc phát lỗi theo protocol/application contract. Client có thể báo stream interrupted dù server logs có `upstream_body_timeout`.

### 6.5. Absolute deadline và idle timeout khác nhau

| Loại timer | Cách hết hạn | Ví dụ |
|---|---|---|
| **Response-header timeout** | Chưa nhận headers đủ sớm | Origin tính toán lâu trước headers |
| **Response body idle timeout** | Không có activity được tính trong khoảng quy định | SSE thiếu heartbeat hoặc proxy buffer heartbeat |
| **Absolute request deadline** | Tổng thời gian đã hết, dù vẫn có dữ liệu | gRPC stream còn event nhưng deadline 60s hết |
| **Connect timeout** | Không thiết lập được hop transport | TCP/QUIC không kết nối kịp |
| **Queue wait timeout** | Không nhận được upstream slot trước hạn | Pool/concurrency cạn |

Một SSE stream có event mỗi 5 giây có thể tránh idle timeout 20 giây **nếu sự kiện thực sự được forward**, nhưng vẫn bị cắt bởi absolute deadline 60 giây. Không sửa bằng cách chỉ tăng response-header timeout nếu stream đã bắt đầu.

### 6.6. 504 không chứng minh backend chưa thực thi

Với `POST /payments`, một backend có thể commit transaction rồi gặp lỗi khi gửi response hoặc response tới gateway quá hạn:

~~~text
t=0s   Gateway forward POST
t=1s   Origin commit payment
t=3s   Gateway chờ response
t=5s   Gateway phát 504 tới client
t=7s   Origin response về trễ/không còn người nhận
~~~

Caller không được tự chạy lại POST một cách mù quáng. Phải xác minh kết quả bằng transaction ID/idempotency key và hợp đồng API.

## 7. 502, 503, 504 theo từng vị trí trên đường đi

Để phân biệt, hãy lập bảng có **hai chiều**: *nơi phát hiện lỗi* và *giai đoạn*. Cùng một nguyên nhân logic ở các hop khác nhau sẽ tạo logs khác nhau.

### 7.1. CDN chờ gateway

~~~text
Client --HTTPS--> CDN ──upstream──> Gateway ──> Origin
                    ^
                    CDN chịu trách nhiệm deadline chờ gateway
~~~

Nếu CDN hết hạn chờ gateway trước khi có HTTP response hợp lệ, client có thể thấy lỗi do **CDN** tạo. Logs tại gateway/origin có thể tiếp tục thể hiện request hoàn tất sau đó. Cần lấy **edge request ID** và đối chiếu upstream attempt IDs, không chỉ tìm final 504 trong gateway log.

### 7.2. Gateway chờ origin

~~~text
Client → CDN → Gateway ──upstream──> Origin
                 ^
                 Gateway chịu trách nhiệm deadline chờ origin
~~~

Gateway có thể tạo `504` trước khi origin trả response; CDN chỉ forward `504`. Nếu debug chỉ nhìn CDN status mà gọi “CDN timeout”, rất dễ sửa sai tầng.

### 7.3. Service mesh sidecar chờ workload

~~~text
Gateway → Sidecar A → Service B
               ^
          Sidecar timeout / circuit breaker
~~~

Sidecar/proxy có thể reset một H2 stream, trả local response hoặc phát lỗi lên gateway. Gateway có thể map kết quả này thành final 5xx. Vì vậy cần **sidecar access logs**, local response flags/phase và stream reset reason bên cạnh gateway logs.

### 7.4. Origin chủ động trả 503

~~~text
Client → CDN → Gateway → Origin
                             |
                       503 maintenance
                       Retry-After: 30
~~~

Nếu response hợp lệ và được forward nguyên status, client thấy `503` nhưng gateway **không phải nơi ra quyết định bảo trì**. Một log tốt ghi `response_source=origin` và `upstream_status=503`; không dùng tên header `Server` một cách đơn độc để xác nhận.

### 7.5. Bảng chéo nguồn–lý do

| Thành phần trả lỗi | Ví dụ 502 | Ví dụ 503 | Ví dụ 504 |
|---|---|---|---|
| **CDN/WAF edge** | Gateway trả malformed response; edge–gateway protocol error | Edge không còn capacity hoặc policy unavailable | Edge chờ gateway quá hạn |
| **API gateway** | Origin response malformed/translation error | No healthy upstream, queue/circuit open | Chờ response origin quá hạn |
| **Service proxy** | Workload response protocol invalid | Cluster/service không khả dụng | Deadline gọi workload hết |
| **Origin application** | **Không phải mã điển hình nếu nó không đang đóng vai gateway** | App chủ động báo overload/maintenance | **Không phải mã điển hình nếu app không đang đóng vai gateway** |
| **Origin trong vai API aggregator** | Dependency downstream trả dữ liệu/protocol không hợp lệ | Chính aggregator đang unavailable | Aggregator chờ dependency quá hạn |

**Ghi chú:** Một origin cũng có thể là HTTP gateway đối với dependency khác; khi ấy `502`/`504` có thể phù hợp về ngữ nghĩa. Bảng mô tả vai trò trong request đang xét, không phân loại vĩnh viễn theo tên service.

## 8. Phân biệt HTTP lỗi thật với lỗi trước hoặc sau HTTP

### 8.1. TLS handshake thất bại trước khi có status

Nếu client không tin certificate của public CDN:

~~~text
Client ── TLS certificate validation failed ──> Edge
        HTTP request chưa được xử lý thành công
~~~

Client có thể báo **TLS error** mà không có `502`, `503` hay `504` nào. Nếu gateway thất bại TLS với origin **sau khi đã nhận HTTP request từ client**, gateway có thể tạo một HTTP 5xx cho client. Hai trường hợp khác tầng, khác status visibility.

### 8.2. Client tự hết hạn

HTTP client đặt total timeout 2 giây; gateway deadline 10 giây; origin trả sau 3 giây.

~~~text
t=0  Client gửi
t=2  Client timeout và có thể hủy connection/stream
t=3  Origin response sẵn sàng
~~~

Client có thể chỉ thấy local `TimeoutException` hoặc connection reset, **không có HTTP status `504`**. Backend có thể ghi 200 thành công dù client đã bỏ đi. Muốn điều tra, so client timeout với server/gateway deadlines và cancellation logs.

### 8.3. Response đã commit

Trình tự:

~~~text
Origin → Gateway: HTTP/1.1 200 OK + body phần đầu
Gateway → Client: đã forward status 200 và phần đầu
Origin connection reset giữa body
~~~

Gateway không thể gửi **một HTTP response mới** trên cùng exchange với status 502 chỉ để thay cho 200. Tùy protocol, nó đóng connection, reset H2/H3 stream hoặc sử dụng một kênh báo lỗi ứng dụng phù hợp. Client phải phát hiện incomplete body/end-of-stream mismatch và không coi “đã thấy 200” là thành công nếu content quan trọng chưa hoàn tất.

### 8.4. HTTP/1.1 framing không hợp lệ

~~~http
HTTP/1.1 200 OK
Content-Length: 100

hello
~~~

Nếu server đóng connection sau 5 byte `hello` trong khi response thực sự cần 100 byte theo framing, message chưa hoàn tất. Nếu gateway **chưa forward status**, nó có thể chọn trả một lỗi gateway theo policy. Nếu đã forward, nó phải xử lý incomplete response thích hợp; không gửi thêm 95 byte giả hoặc đổi status.

### 8.5. HTTP/2 stream reset khác HTTP status

HTTP/2 truyền `:status` trong response headers và dùng stream reset/protocol errors riêng. Một `RST_STREAM` không tự là response `502`. Một gateway có thể map reset từ upstream thành một downstream HTTP error **nếu chưa commit response**, nhưng client H2 có thể cũng chỉ nhận stream error. HTTP/3/QUIC có stream reset/connection close tương ứng; không ép mọi lỗi transport thành 5xx.

### 8.6. Redirect và authentication lỗi không thuộc nhóm này

Nếu client nhận `301`/`302`/`307`/`308`, hãy xem `Location` và follow policy. Nếu `401`/`407`, kiểm tra challenge của origin/proxy; nếu `403`, kiểm tra authorization/WAF policy. Đừng sửa những trường hợp này bằng cách tăng upstream response timeout. Tương tự, `429` về quota/rate không đồng nghĩa `503`, dù overload policy có thể tương tác.

## 9. HTTP/1.1, HTTP/2 và HTTP/3 làm đường đi phức tạp ra sao?

### 9.1. Mỗi hop có HTTP version riêng

~~~text
Browser --H3/QUIC--> CDN --H2/TLS--> Gateway --H1/TCP--> Origin
~~~

CDN có thể tạo HTTP/3 response từ một lỗi H2 upstream; gateway có thể tạo H2 5xx từ lỗi H1 upstream. **Status code có ngữ nghĩa chung**, nhưng wire framing, streams, connection errors và timeouts không đồng nhất.

### 9.2. HTTP/1.1 request/response boundaries

H1 uses start-line, header fields, content framing và TCP connection management. `Content-Length`/`Transfer-Encoding` mâu thuẫn, malformed chunked coding và premature close có thể tạo upstream protocol errors. Một gateway phải parse đúng và không để H1 request smuggling/desynchronization xảy ra khi chuyển qua H2.

~~~http
POST /import HTTP/1.1
Host: api.example
Content-Length: 100
Transfer-Encoding: chunked

~~~

Sender không được tạo request H1 với cả hai indications nêu trên. Một gateway không được chỉ chọn đại một cách diễn giải khác backend; cần xử lý theo HTTP rules và security policy.

### 9.3. HTTP/2 pseudo-headers và 421

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /orders/42
~~~

Một server có thể trả `421 Misdirected Request` khi connection/origin routing không phù hợp. Đây **không phải 502/503/504**, dù người dùng nhìn cùng một triệu chứng API thất bại. Nếu host/`:authority` sai, chỉ tăng pool hoặc timeout sẽ không sửa đúng nguyên nhân.

H2 connections có multiplexed streams và flow control. Một stream reset không nhất thiết đóng toàn connection; một connection failure có thể ảnh hưởng đồng thời nhiều streams. Khi nhiều requests cùng fail, hãy kiểm tra shared connection và GOAWAY/drain behavior.

### 9.4. HTTP/3 trên QUIC

H3 dùng QUIC streams; có handshake/transport/stream error và idle timeout riêng. Một QUIC connection close trước khi HTTP response được tạo có thể khiến client không thấy status. Nếu CDN là H3 endpoint và gọi H2 upstream, một lỗi H2 có thể được chuyển thành HTTP 5xx H3 khi còn có thể tạo response. **Không suy QUIC error code từ số 502/504**, cũng không tự gộp H3 timeout với H2 stream timeout.

### 9.5. TLS/ALPN trên từng chặng

`proto=https` trong `Forwarded` thường mô tả public scheme được proxy khai, **không** nói upstream hop dùng H2/H3 hay mTLS. Muốn biết:

- TLS handshake nào thất bại,
- certificate của bên nào không hợp lệ,
- ALPN chọn `h2`/`http/1.1` hay một protocol khác,
- stream/connection nào bị reset,

thì cần telemetry transport của **đúng hop**, không chỉ `Forwarded` hoặc `Via`.

## 10. Request buffering, response buffering và thời điểm tạo 5xx

### 10.1. Proxy nhận đủ request body trước khi forward

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /uploads + body phần 1
    C->>G: Body phần 2...end
    Note over G: Full request buffering / WAF
    G->>O: Request body sau khi kiểm tra
    O-->>G: Response
    G-->>C: Response
~~~

Nếu gateway không có upstream healthy, nó có thể phát `503` **sau khi client đã upload xong**, dù origin chưa nhận byte nào. Thanh upload “100%” của client chỉ có thể xác nhận hop client→gateway theo đo lường cụ thể, không chứng minh origin đã xử lý.

### 10.2. Streaming request tới origin

Khi gateway forward chunks sớm, origin có thể đọc body và làm việc trước khi client gửi xong. Nếu upstream lỗi giữa request body, gateway có thể phát lỗi hoặc đóng connection theo policy, nhưng backend đã có thể nhận một phần content. **Retry một POST với body đã được gửi một phần không tự an toàn**.

### 10.3. Response buffering trước khi commit

Nếu gateway giữ toàn upstream response trước khi gửi cho client, nó có thể phát hiện malformed/incomplete upstream body **trước khi commit final status** và tạo một 5xx phù hợp. Trade-off là tăng TTFB, memory/disk và thời gian chờ.

### 10.4. Streaming response sau khi commit

Nếu gateway đã gửi headers/body tới client, khi upstream body bị reset nó **không thể phát một final status mới trên cùng response**. Đó là lý do một client có thể báo “incomplete response” hoặc “stream terminated” thay vì `502`, dù gateway log ghi `upstream_reset`.

### 10.5. SSE và gRPC: timeout khác unary API

SSE `text/event-stream` có thể phát event/heartbeat lâu dài; gRPC streaming trên H2 dùng DATA frames và trailers chứa `grpc-status`. Một timeout đợi **toàn response** phù hợp với JSON unary có thể làm hỏng stream dự kiến tồn tại lâu. Nên phân biệt:

- Time to response headers.
- Time to first body event/message.
- Inter-event/body idle timeout.
- Absolute deadline/cancellation.
- H2/H3 stream flow control và max concurrent streams.

Đặc biệt với gRPC, client có thể nhận HTTP status `200` nhưng `grpc-status` báo RPC failure; không coi HTTP 200 là RPC success khi trailers chưa được xử lý.

### 10.6. WebSocket không phải một HTTP body vô hạn

WebSocket H1 upgrade dùng `101 Switching Protocols`, sau đó trao đổi frames; trên H2/H3 có extended CONNECT khi supported. Proxy phải xử lý tunnel/connection lifecycle và idle timeout tương ứng, không chờ “toàn response body” rồi mới forward. Khi mất kết nối, client có thể thấy WebSocket close/transport error, **không có final HTTP 504 mới**.

## 11. Cache tại CDN có thể che hoặc biến đổi cách client thấy 5xx

Một CDN không nhất thiết phải gọi origin cho **mỗi** request. Nếu có cache entry hợp lệ, nó có thể trả response ngay và origin không có log cho request hiện tại.

~~~mermaid
flowchart TD
    C["Client GET /docs"] --> E["CDN edge"]
    E --> H{"Có cache entry dùng được?"}
    H -->|"Fresh hit"| R["Trả cached 200"]
    H -->|"Miss / cần validation"| G["Gọi Gateway"]
    G --> O["Origin"]
    O --> E
    E --> R
    R --> C
~~~

### 11.1. Cache hit và trạng thái hệ thống thực

Origin có thể đang trả `503` cho những requests mới, nhưng một số clients vẫn nhận `200` do CDN có representation cacheable còn fresh. Khi debug, không kết luận “origin đã khỏi bệnh” từ việc một client nhận 200. Cần kiểm tra:

- Cache status/hit/miss ở CDN.
- Target URI và cache key bao gồm authority đúng.
- `Cache-Control` và freshness.
- `Age`, `Vary` và các điều kiện sử dụng representation.
- Authorization/private response constraints.

### 11.2. Stale response khi xảy ra lỗi upstream

Trong những điều kiện được phép theo HTTP caching directives và cache policy, cache có thể sử dụng **stale response** nếu quá trình gọi upstream gặp lỗi. Extension `stale-if-error` (RFC 5861) có thể cho phép tái sử dụng stale response trong một cửa sổ lỗi nhất định. Ví dụ:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-if-error=300
Content-Type: text/plain
Content-Length: 5

hello
~~~

Giả sử response từng được lưu hợp lệ, sau 80 giây gateway/origin đang lỗi, cache **có thể** trả bản stale trong khoảng cho phép tùy cache implementation và các điều kiện khác. Điều đó không có nghĩa một request hiện tại đã nhận `200` từ origin. Không mặc định mọi CDN đều triển khai `stale-if-error` hoặc cache được mọi 5xx.

### 11.3. `Cache-Status` và `Age` có ích nhưng không phải chứng cứ tuyệt đối

Một cache có thể phát field `Cache-Status` theo RFC 9211 khi được hỗ trợ. `Age` mô tả tuổi ước lượng của cached response theo RFC 9111. Chúng giúp đặt giả thuyết về cache behavior, nhưng dữ liệu vẫn cần được đối chiếu với **trusted edge logs và policy**. Tên riêng của field do vendor cung cấp cũng không phải ngữ nghĩa HTTP chuẩn nếu chưa xem tài liệu sản phẩm.

### 11.4. Caching 5xx không tự tương đương negative caching đúng

Một response `502`/`503`/`504` không mặc nhiên cacheable như một `200` có freshness hợp lệ. Những response khác nhau có quy tắc heuristic cacheability khác nhau; shared cache phải tuân thủ RFC 9111, explicit freshness/directives, auth constraints và tình trạng stale. Không tự lưu một `503` chứa dữ liệu riêng rồi trả cho tenant khác chỉ vì muốn giảm tải origin.

### 11.5. `Cache-Control: no-cache` không yêu cầu proxy không đệm response

`no-cache` trong HTTP Caching liên quan điều kiện tái sử dụng stored response sau validation, **không phải công tắc universal tắt response buffering**. Một gateway đang buffer body để chuyển đổi content vẫn có thể tạo `502` do upstream response hỏng. Nếu SSE bị gom event, cần kiểm tra response buffering/flush, không cố giải quyết toàn bộ bằng cache headers.

## 12. Retry, failover và vì sao 504 sau POST nguy hiểm

### 12.1. Một request của client có thể thành nhiều upstream attempts

~~~text
Client 1 request
  └─ CDN attempt 1 → Gateway
       ├─ Origin A: connect refused
       └─ Origin B: response header timeout
  └─ CDN attempt 2 → Gateway
       └─ Origin C: 503 overload
  └─ Final response client = 503
~~~

Một **final status** không mô tả tất cả upstream attempts. Logs nên phân biệt:

~~~text
client_request_id
edge_attempt_id
gateway_attempt_id
origin_instance
attempt_start / attempt_end
attempt_error_phase
attempt_status
downstream_final_status
~~~

Không tự suy có ba attempts chỉ từ ba `Via` entries: `Via` ghi nhận forwarding intermediaries, **không phải bộ đếm retry hay danh sách instance được thử**.

### 12.2. Những tình huống retry ít rủi ro hơn

Request `GET` đọc dữ liệu là idempotent theo HTTP semantics, nên có thể phù hợp để thử lại sau một số lỗi transient nếu:

- Còn đủ total deadline.
- Không vượt rate-limit/retry budget.
- Cache/authorization đúng.
- Không tạo quá tải thêm.
- Không có request body không thể phát lại.

“Idempotent” ở đây là tính chất **hiệu ứng mong muốn của method** theo RFC, không phải lời hứa không có logging, metrics hoặc hiệu ứng thứ cấp nào.

### 12.3. POST có thể đã commit dù gateway trả 504

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Payment service
    C->>G: POST /payments + Idempotency-Key
    G->>O: POST /payments
    O->>O: Commit giao dịch
    Note over G: Upstream wait quá hạn
    G-->>C: 504
    O-->>G: 201 (đến muộn)
    C->>G: Tra cứu kết quả theo transaction ID
~~~

Client không thể biết chắc kết quả chỉ từ `504`. Với payments, nên:

1. Dùng idempotency key theo hợp đồng API và lưu deduplication ở backend.
2. Có transaction ID/status endpoint để tra cứu kết quả.
3. Không replay vô điều kiện vì response mất.
4. Giới hạn retries/backoff và xử lý tình trạng outcome unknown rõ ràng.

### 12.4. Buffering body không cấp phép replay

Nếu gateway đã lưu toàn request body trong RAM/disk, nó **có khả năng kỹ thuật** gửi lại byte payload. Nhưng nếu upstream A đã đọc request rồi timeout, thử upstream B cho một POST có tác dụng phụ có thể tạo **duplicate charge/order**. Policy retry phải dựa trên **method semantics/idempotency**, không dựa trên việc body còn nằm trong buffer.

### 12.5. Retry-After không bắt buộc retry

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Length: 0

~~~

Đây là gợi ý thời gian chờ; client vẫn cần đánh giá có nên thử lại, credential còn hợp lệ không, deadline đã hết chưa, rate limit thế nào. Một `504` không bắt buộc có `Retry-After` và không có ngữ nghĩa rằng “thử lại ngay luôn an toàn”.

### 12.6. Retry storm làm tăng 503

Giả sử client retry 3 lần, CDN retry 2 lần và gateway retry 2 lần cho cùng một request theo cách lồng nhau. **Nếu mọi lớp đều thực hiện tối đa số lần tương ứng**, số attempts cuối tới origin có thể lớn hơn rất nhiều lần một request gốc, tùy chính sách tính số attempts/retries. Không tự nhân số lần mà không biết mỗi giá trị có tính cả attempt đầu hay không. Cần thống nhất **retry ownership**, max attempts, exponential backoff, jitter, circuit breaker và deadline.

### 12.7. Failover cần xem trạng thái response đã commit

Khi chưa gửi response về client, gateway có thể thử upstream khác theo policy nếu request retryable. Khi đã gửi `200` và một phần body, không thể đổi origin giữa chừng một cách tùy tiện mà không phá integrity/semantics. Với streamed downloads, ranged requests hoặc resumable protocols cần hợp đồng riêng trước khi tiếp tục dữ liệu từ một nguồn khác.

## 13. Budget thời gian xuyên tầng và nguồn của 504

### 13.1. Ví dụ ba deadline khác nhau

~~~text
Client total deadline:        8 s
CDN wait-for-gateway timeout: 6 s
Gateway wait-for-origin:     10 s
Origin handler budget:        9 s
~~~

Nếu origin cần 8 giây mới phát headers, một CDN chờ gateway tối đa 6 giây có thể hết hạn trước **dù gateway còn chờ origin**. Client nhận lỗi theo policy CDN hoặc local timeout trước/đúng 8 giây, không thể suy từ status cuối rằng origin đã dùng hết 10 giây.

### 13.2. Phân chia remaining deadline

Một kiến trúc thường hiệu quả hơn khi xác định:

~~~text
end-to-end deadline từ caller
  - ingress validation/queue budget
  - upstream connect + TLS budget
  - per-try response budget
  - backoff/retry budget
  - downstream write budget
~~~

Deadline tổng không nên cộng cơ học những timers không đồng nhất: một số pha có thể **chồng lấp**, có streaming body và cancellation. Nhưng nếu mọi hop đặt timeout tùy ý lớn hơn caller, thì người dùng có thể đã bỏ đi khi backend vẫn chiếm tài nguyên thực thi.

### 13.3. Một timeline để phân biệt queue và execution

~~~text
t=0.0   Edge nhận request
t=0.4   Gateway nhận request
t=0.5   Request vào gateway queue
t=4.5   Có upstream slot, rời queue
t=4.8   Connect/TLS hoàn tất
t=5.0   Origin bắt đầu xử lý
t=6.0   Origin có response
t=6.2   Client nhận response
~~~

Nếu client deadline là 5 giây, request có thể thất bại từ phía client **dù origin thực sự xử lý trong 1 giây**. Tăng origin handler timeout không làm queue wait 4 giây biến mất. Cần đo time-in-queue, connection pool và admission control.

### 13.4. Timeout đợi headers khác time-to-first-body

Một origin có thể phát headers `200` sớm rồi chờ rất lâu mới có byte body đầu. Khi ấy:

~~~text
header wait = nhanh
first body/event = chậm
body complete = rất chậm
~~~

Với SSE/gRPC streaming, cần đo **time to first event/message** và **inter-event delay**, không chỉ `time_starttransfer` nếu công cụ tính tới first byte headers. Một body-idle timeout có thể cắt stream dù header wait hợp lệ.

### 13.5. Đồng hồ giữa các hop

Khi so timestamps giữa CDN, gateway và origin, phải biết clock đồng bộ đến mức nào. Với thời gian **elapsed** trong process, dùng monotonic clock/timer tương ứng khi triển khai; không suy chính xác millisecond tuyệt đối từ wall clocks lệch nhau. Distributed tracing cần correlation theo span/parent và phải cân nhắc sampling/missing spans.

### 13.6. Bounded queues và load shedding

Một gateway có 100 upstream slots mà nhận ổn định 500 requests/s cho workload chỉ phục vụ 100 requests/s sẽ nhanh chóng tích backlog. Tăng queue quá lớn có thể làm tăng `504` do request già trong hàng đợi, sau đó retry storm làm tình hình tệ hơn. Cần giới hạn queue depth/wait, reject sớm khi không có capacity, và phân biệt `429` (quota caller) với `503` (service availability/overload) theo policy.

## 14. Tracing và log: cách chứng minh 5xx do hop nào tạo

### 14.1. Các nhãn nên có trong telemetry

Một log gateway có ích:

~~~text
timestamp=2026-11-29T10:00:00Z
request_id=req-example-42
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
hop=gateway-prod
route=orders-v1
downstream_http_version=2
upstream_http_version=1.1
upstream_cluster=orders-service
upstream_attempts=1
upstream_status=none
downstream_status=504
response_source=local_gateway
error_phase=upstream_response_headers_timeout
queue_wait_ms=12
connect_ms=20
upstream_wait_ms=3000
~~~

Đây là **log minh họa**, không phải log từ hệ thống thật. Giá trị `upstream_status=none` có thể có ý nghĩa “gateway chưa nhận HTTP status upstream”; mỗi sản phẩm đặt tên khác nhau. Điều quan trọng là **tách status upstream khỏi status mà gateway trả xuống**.

### 14.2. Ví dụ origin 503 được forward

~~~text
hop=gateway-prod
upstream_status=503
upstream_response_valid=true
downstream_status=503
response_source=origin
error_phase=none
~~~

So với:

~~~text
hop=gateway-prod
upstream_status=none
downstream_status=503
response_source=local_gateway
error_phase=no_healthy_upstream
upstream_attempts=0
~~~

**Hai request đều có downstream 503**, nhưng đường xử lý khác nhau. Một dashboard chỉ gom theo final status sẽ bỏ mất khác biệt quan trọng nhất.

### 14.3. `Via` hữu ích nhưng không tự xác thực nguồn

~~~http
Via: 2 cdn-edge, 1.1 gateway-a
~~~

`Via` ghi nhận forwarding intermediaries và **received protocol** theo ngữ nghĩa RFC 9110, không phải nơi tạo response hoặc upstream error phase. Request và response có thể có Via khác thứ tự theo hai chiều. Một attacker cũng có thể tự gửi Via; **không xác thực proxy chỉ vì tên trong Via trông quen**.

### 14.4. `Forwarded` và X-Forwarded-* khác request ID

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
X-Request-ID: req-example-42
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

- `Forwarded` mô tả một số thuộc tính request trước proxy theo lời khai (source node, scheme, host).
- `X-Request-ID` thường là custom correlation field, không có ngữ nghĩa chuẩn chung.
- `traceparent` là W3C Trace Context, hỗ trợ liên kết spans.

**Cả ba đều có thể bị client tự khai nếu không được ingress xử lý.** Gateway có thể sanitize/replace correlation IDs theo policy; không dùng trace ID hay forwarded IP làm authentication token hoặc bằng chứng chắc chắn request đã đi qua CDN.

### 14.5. `Server`, response body và header vendor không phải chứng cứ độc lập

Một response có:

~~~http
HTTP/1.1 502 Bad Gateway
Server: edge-proxy
Content-Type: text/html

~~~

không đủ để khẳng định lỗi được **tạo** ở edge: CDN có thể thay `Server` hoặc trang lỗi khi forward response. Một reverse proxy cũng có thể che/xóa `Via`, thêm request ID hoặc normalize response. Khi có vendor-specific diagnostic fields, hãy xem tài liệu/độ tin cậy của chúng, không gán nghĩa chung cho mọi sản phẩm.

### 14.6. Những byte counts hữu ích

~~~text
request_bytes_received_downstream
request_bytes_sent_upstream
response_headers_received_upstream
response_body_bytes_received_upstream
response_bytes_sent_downstream
upstream_attempts
response_started_downstream
~~~

Nếu `response_started_downstream=true`, nhưng upstream body reset ở giữa, một final 502 mới có thể không xuất hiện cho client. Nếu `upstream_attempts=0`, xem route/circuit/queue/service-discovery local failure thay vì tìm exception trong origin controller cho request này.

### 14.7. Không log secrets để điều tra 5xx

Khi bật debug, không ghi raw `Authorization`, `Cookie`, `Proxy-Authorization`, password-reset token, request body chứa PII hoặc API keys. Nên log **sanitized IDs, status source, error phase, byte counts và durations**. Correlation IDs từ client phải kiểm tra độ dài/ký tự để tránh log injection và excessive cardinality.

## 15. Quy trình chẩn đoán 5xx theo thứ tự ít giả định nhất

### 15.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Client thấy lỗi"] --> B{"Có HTTP status thật?"}
    B -->|"Không"| T["DNS / TCP / QUIC / TLS / local timeout"]
    B -->|"Có 502/503/504"| C["Tìm response producer và request ID"]
    C --> D{"Upstream HTTP response hợp lệ đã nhận?"}
    D -->|"Có, upstream 503"| E["Origin/dependency chủ động unavailable"]
    D -->|"Không có upstream response"| F["Đọc error phase và số attempts"]
    D -->|"Có nhưng malformed"| G["Protocol/framing/translation issue"]
    F --> H{"Pha lỗi?"}
    H -->|"No healthy / pool / circuit"| I["Capacity, route, readiness"]
    H -->|"Connect / TLS"| J["Network, TLS identity, ALPN"]
    H -->|"Waiting upstream"| K["Queue, processing, deadlines"]
    H -->|"Streaming body"| L["Reset/idle/cancel, committed status"]
~~~

### 15.2. Bước 1: xác định client đã thực sự nhận gì

Ghi:

- URL (đã che secrets), method và thời điểm.
- HTTP version của connection client, final status nếu có.
- Response headers hữu ích như `Retry-After`, `Age`, `Cache-Status` nếu xuất hiện.
- Lỗi local TCP/TLS/QUIC/stream reset nếu **không có status**.
- Client total timeout và có follow redirect/retry tự động không.

Không coi message “gateway timeout” của một HTTP client library là bằng chứng server thật sự trả `504` nếu chưa thấy HTTP response.

### 15.3. Bước 2: tìm hop tạo status

Đối chiếu cùng request ID/trace giữa CDN, gateway, sidecar và origin. Tìm các field kiểu:

~~~text
response_source
upstream_status
downstream_status
local_reply_reason
upstream_attempt_count
route
cluster
cache_hit
~~~

Trường nào không có thì ghi **unknown**, đừng tự tạo một origin status. Nếu CDN trả cache hit, origin không nhận request hiện tại là điều hợp lý.

### 15.4. Bước 3: tìm pha lỗi cụ thể

Nếu response được gateway tạo:

| Pha được log | Hướng điều tra |
|---|---|
| DNS/service discovery | Tên upstream, TTL, stale endpoints, resolver |
| Queue/admission | Active requests, pending queue, circuit breaker |
| TCP/QUIC connect | Network route, firewall, listener, refused/timed out |
| TLS/ALPN | Trust store, certificate/SAN, SNI, protocol negotiation |
| Request send/body | Upload buffering, content length, client cancel |
| Response headers | Handler queue, DB waits, upstream response deadline |
| Response body | Streaming, idle timeout, length mismatch, reset |
| Response translation | H1/H2/H3 framing, pseudo-headers, invalid fields |

### 15.5. Bước 4: kiểm tra khả năng retry và kết quả nghiệp vụ

Nếu method có side effects, kiểm tra transaction/idempotency trước khi replay. Một `504` không trả lời câu hỏi “đã ghi database chưa?”. Một `502` sau khi upstream gửi request body cũng có thể là kết quả response bị hỏng **sau khi handler thực thi**.

### 15.6. Bước 5: sửa đúng tầng và xác minh lại

Ví dụ:

- `502` do cert upstream: sửa trust/SNI/hostname, không tăng application timeout.
- `503` no healthy endpoints: sửa readiness/route/service discovery/health, không chỉ tăng CPU.
- `503` overloaded: bounded concurrency/queue, capacity và load shedding.
- `504` response-header wait: xem origin handler/DB queue và per-hop deadlines.
- Stream reset sau `200`: xem flow control, body idle, chunk flush và client cancellation.

Khi xác minh, chạy tests qua **đúng public path** gồm CDN/gateway, không chỉ gọi localhost origin.

## 16. Java 11: mô phỏng nơi tạo 502/503/504 trong bộ nhớ

Ví dụ dưới đây chỉ mô phỏng **quyết định của một gateway ở một thời điểm**; nó **không tạo HTTP connection, không khởi động server, không thực thi retry, không đo timeout thật và không truy cập mạng**. Các tín hiệu như `INVALID_UPSTREAM_HTTP` hoặc `RESPONSE_HEADER_TIMEOUT` được đưa vào như **kết quả giả định đã quan sát từ proxy**.

Đặc biệt, việc một product cụ thể chọn `502` cho lỗi TLS hoặc upstream connection reset là **chính sách sản phẩm** trong ví dụ, không phải quy tắc mọi HTTP gateway bắt buộc phải tuân theo.

~~~java
public final class Gateway5xxAttributionDemo {
    enum Signal {
        VALID_UPSTREAM_RESPONSE,
        INVALID_UPSTREAM_RESPONSE,
        NO_HEALTHY_UPSTREAM,
        RESPONSE_HEADER_TIMEOUT,
        UPSTREAM_TLS_FAILURE,
        RESPONSE_BODY_RESET,
        CLIENT_LOCAL_TIMEOUT
    }

    static final class Outcome {
        final String producer;
        final Integer finalHttpStatus; // null = không phát status mới
        final String action;
        final String reason;

        Outcome(String producer, Integer finalStatus,
                String action, String reason) {
            this.producer = producer;
            this.finalHttpStatus = finalStatus;
            this.action = action;
            this.reason = reason;
        }

        @Override
        public String toString() {
            String status = finalHttpStatus == null
                ? "NO_NEW_HTTP_STATUS"
                : finalHttpStatus.toString();
            return producer + " => " + status
                + " [" + action + "] " + reason;
        }
    }

    static Outcome decide(
        String hop,
        Signal signal,
        Integer upstreamStatus,
        boolean downstreamResponseCommitted
    ) {
        // Một HTTP response đã bắt đầu thì không được tự thay final status.
        if (downstreamResponseCommitted) {
            return new Outcome(
                hop, null, "RESET_OR_CLOSE_STREAM",
                "Downstream final status already committed");
        }

        switch (signal) {
            case VALID_UPSTREAM_RESPONSE:
                // Giản lược cho final responses trong bài; không xử lý 1xx.
                if (upstreamStatus == null ||
                    upstreamStatus < 200 || upstreamStatus > 599) {
                    throw new IllegalArgumentException(
                        "Need a valid final upstream HTTP status");
                }
                return new Outcome(
                    "upstream", upstreamStatus, "FORWARD",
                    "Upstream returned a valid HTTP response");

            case INVALID_UPSTREAM_RESPONSE:
                return new Outcome(
                    hop, 502, "LOCAL_REPLY",
                    "Proxy cannot use malformed upstream response");

            case NO_HEALTHY_UPSTREAM:
                return new Outcome(
                    hop, 503, "LOCAL_REPLY",
                    "No upstream is available by demo policy");

            case RESPONSE_HEADER_TIMEOUT:
                return new Outcome(
                    hop, 504, "LOCAL_REPLY",
                    "Upstream did not provide response headers in time");

            case UPSTREAM_TLS_FAILURE:
                return new Outcome(
                    hop, 502, "LOCAL_REPLY",
                    "Demo-specific mapping for upstream TLS error");

            case RESPONSE_BODY_RESET:
                return new Outcome(
                    hop, 502, "LOCAL_REPLY",
                    "Demo-specific mapping before response was committed");

            case CLIENT_LOCAL_TIMEOUT:
                return new Outcome(
                    "client", null, "CLIENT_ABORT",
                    "Client timer expired before HTTP response");

            default:
                throw new IllegalStateException("Unhandled signal");
        }
    }

    public static void main(String[] args) {
        // Origin trả 503 hợp lệ; gateway không phải nơi tạo status này.
        System.out.println(decide(
            "gateway", Signal.VALID_UPSTREAM_RESPONSE, 503, false));
        // upstream => 503 [FORWARD] ...

        // Gateway không có healthy upstream nên TỰ tạo 503.
        System.out.println(decide(
            "gateway", Signal.NO_HEALTHY_UPSTREAM, null, false));
        // gateway => 503 [LOCAL_REPLY] ...

        // Gateway đợi origin quá deadline.
        System.out.println(decide(
            "gateway", Signal.RESPONSE_HEADER_TIMEOUT, null, false));
        // gateway => 504 [LOCAL_REPLY] ...

        // CDN đợi gateway quá deadline: cùng 504, khác producer.
        System.out.println(decide(
            "cdn", Signal.RESPONSE_HEADER_TIMEOUT, null, false));
        // cdn => 504 [LOCAL_REPLY] ...

        // Origin trả HTTP malformed.
        System.out.println(decide(
            "gateway", Signal.INVALID_UPSTREAM_RESPONSE, null, false));
        // gateway => 502 [LOCAL_REPLY] ...

        // Upstream TLS error -> 502 chỉ theo policy ví dụ.
        System.out.println(decide(
            "gateway", Signal.UPSTREAM_TLS_FAILURE, null, false));
        // gateway => 502 [LOCAL_REPLY] ...

        // Gateway đã gửi 200 + body phần đầu về client.
        System.out.println(decide(
            "gateway", Signal.RESPONSE_BODY_RESET, null, true));
        // gateway => NO_NEW_HTTP_STATUS [RESET_OR_CLOSE_STREAM] ...

        // Client timeout cục bộ trước khi nhận HTTP response.
        System.out.println(decide(
            "client", Signal.CLIENT_LOCAL_TIMEOUT, null, false));
        // client => NO_NEW_HTTP_STATUS [CLIENT_ABORT] ...
    }
}
~~~

### 16.1. Hai 503 có cùng số nhưng khác producer

So sánh hai lần gọi:

~~~text
Signal=VALID_UPSTREAM_RESPONSE, status=503
  → Producer = upstream
  → Gateway action = FORWARD

Signal=NO_HEALTHY_UPSTREAM
  → Producer = gateway
  → Gateway action = LOCAL_REPLY
~~~

Đây là khác biệt đầu tiên cần tìm trong production logs. Nếu origin tự trả `503`, xem origin readiness/maintenance/dependencies; nếu gateway local-reply `503`, xem route, discovery, pool, circuit và queue.

### 16.2. Hai 504 khác tầng

Trong demo, cùng `RESPONSE_HEADER_TIMEOUT` có thể được gán cho `hop="gateway"` hoặc `hop="cdn"`. Số status như nhau nhưng **proxy đang chờ một peer khác**. Lệnh “tăng timeout backend” không có ý nghĩa nếu chưa biết proxy nào hết hạn trước.

### 16.3. Một 502 là policy, không phải luật exception chung

`INVALID_UPSTREAM_RESPONSE` là tình huống sát ngữ nghĩa 502 của RFC. Ngược lại `UPSTREAM_TLS_FAILURE` chỉ được demo **ánh xạ** thành `502` để minh họa một proxy có thể làm như vậy. Một proxy thật có thể có status hoặc reset behavior khác; muốn biết phải đọc version/config/log của nó.

### 16.4. Response commit là ranh giới không thể đảo ngược tùy tiện

Nếu gateway đã phát final `200`, demo trả `NO_NEW_HTTP_STATUS` khi body reset. Không thể “gửi một final `504` tiếp theo” trên **cùng HTTP response**. H1 có thể close connection; H2/H3 có thể reset stream. Application protocol có thể có cơ chế báo lỗi riêng nhưng không thay HTTP final status đã gửi.

### 16.5. Những gì ví dụ không mô phỏng

- Không đo DNS/TCP/TLS/QUIC thật, ALPN hoặc peer certificate.
- Không phân biệt connection pool errors/health check policies cụ thể của Nginx/Envoy/HAProxy/CDN.
- Không parse HTTP/1.1 frames, `Content-Length`, `Transfer-Encoding`, H2/H3 pseudo-headers/trailers.
- Không có caching, stale-if-error, request/response buffering hoặc nhiều retries.
- Không có cancellation propagation, transaction commit/idempotency, partial writes hoặc concurrency.
- Không dùng Java `HttpClient` để gọi endpoint; chương trình chỉ thực hành **reasoning dựa trên trạng thái quan sát giả lập**.
- Không thay thế hệ thống logging hoặc integration tests qua đường ingress thật.

Trong production, một gateway nên ghi rõ **error phase, upstream status nếu có, local-reply reason, response committed state và attempt identity**. Đó mới là cơ sở phân biệt lỗi, chứ không phải một switch statement đơn giản tự tin suy từ status.

## 17. Những ranh giới tin cậy và lỗi vận hành làm 5xx khó hiểu

### 17.1. Không dùng `Forwarded` hoặc `Via` như chứng cứ đã đi qua một hop

Client Internet có thể gửi:

~~~http
GET /admin HTTP/1.1
Host: api.example
Via: 1.1 trusted-gateway
Forwarded: for=127.0.0.1;host=admin.example;proto=https

~~~

Một field đúng syntax không có chữ ký. Nếu backend tin `Via` để bỏ security policy hoặc tin `Forwarded: for=127.0.0.1` để cấp quyền admin, đó là **trust-boundary vulnerability**. Xác thực socket/mTLS peer; trusted edge phải strip/normalize các forwarded assertions theo contract, và authentication/authorization phải độc lập.

### 17.2. Host/route mismatch có thể trông như upstream failure

Gateway có thể định tuyến theo public `Host`/`:authority`, rewrite sang `orders.internal`, rồi chọn backend pool. Nếu metadata host mâu thuẫn hoặc certificate SNI không phù hợp, hậu quả có thể là:

- Route không tồn tại.
- Chọn sai upstream service.
- TLS certificate name mismatch.
- H2 `421 Misdirected Request`.
- Một lỗi 5xx theo policy gateway khi không có valid upstream.

Không sửa mọi `502` bằng cách tăng keep-alive timeout. Đọc `Host`/`:authority` đã **validate**, upstream address/SNI và route selection trên **từng hop**.

### 17.3. Health check thất bại không luôn nghĩa service chết

Một readiness endpoint có thể trả lỗi vì dependency chưa sẵn sàng, traffic khác dùng host/path khác, hoặc probe thực hiện HTTP/1.1 trong khi service chỉ chấp nhận TLS/H2 theo cấu hình. Một gateway không có healthy endpoints có thể local-reply `503` **ngay cả khi gọi thẳng service bằng curl cho 200**. Hai đường đi khác nhau về TLS, route, auth và readiness semantics.

### 17.4. DNS và service discovery có stale data

Gateway có thể đang gọi một IP cũ của origin sau khi deployment đổi instances; client thì gọi một hostname public khác qua CDN. Nếu DNS/service discovery hoặc connection draining không thống nhất, một số requests có thể lỗi `502` hoặc `503` còn một số thành công. Cần đối chiếu **upstream IP/instance thực sự được chọn và thời điểm resolve** trong log có thẩm quyền.

### 17.5. Client timeout và gateway timeout có hai ngân sách

Client có `requestTimeout=2s`, gateway chờ origin 10s, origin xử lý 4s:

~~~text
Client timeout trước ở t=2s
Gateway/Origin vẫn có thể đang xử lý
Client không nhất thiết nhận HTTP 504
~~~

Nếu client API chỉ cho exception “timeout” mà người vận hành quy thành 504 trong dashboard, dashboard sẽ cho thấy **mã không thực sự được truyền qua HTTP**. Tách **transport/local errors** khỏi **observed HTTP status**.

### 17.6. 503 overload và 429 quota không hoàn toàn đồng nghĩa

Một client vượt API key quota có thể nhận `429`. Khi service không có capacity, `503` có thể phù hợp. Tuy nhiên gateway policy có thể định nghĩa load shedding/quota khác nhau. Không dùng spoofable XFF hoặc header tenant để tạo quota buckets; phải dùng authenticated principal/API key/trusted ingress.

### 17.7. Lộ dữ liệu trong trang lỗi

Proxy-generated error page không nên lộ internal hostnames, ports, certificate details, stack traces, full request URLs có token hoặc credential values. Có thể trả một **public correlation ID**, status chuẩn và thông báo ổn định; phần lý do kỹ thuật chỉ ở logs có quyền truy cập. Error body có thể là HTML/JSON theo content negotiation/hợp đồng API, nhưng không tự che mọi trường hợp bằng status 200.

### 17.8. Không bỏ qua các giới hạn request khi debug 5xx

Một request body vượt hạn mức CDN có thể trả `413` trước khi gateway kết nối origin. Header section quá lớn có thể trả `431`; request target quá dài có thể trả `414`. Nếu những status này xuất hiện, tăng upstream timeout thường không giải quyết được. Phải biết request **có qua được parsing và admission control hay chưa**.

## 18. Ma trận kiểm thử 5xx theo hop, phase và hành vi client

Không chỉ test “backend trả 503” rồi kỳ vọng gateway forward đúng. Cần negative/chaos tests có kiểm soát để chứng minh response producer, cancellation và retry behavior.

| Tình huống | Điều muốn quan sát | Không nên kết luận vội |
|---|---|---|
| Origin trả `503` hợp lệ | Upstream status 503, response source origin | Gateway cũng đang overload |
| Gateway không có healthy upstream | Local-reply reason, attempts=0 | Origin đã thực thi request |
| CDN không gọi được gateway | CDN error phase, gateway không có request log | Backend controller bị lỗi |
| Origin trả status-line malformed H1 | Gateway protocol error/502 nếu chưa commit | Origin trả một HTTP 502 hợp lệ |
| Upstream TLS certificate mismatch | TLS validation failure trên đúng hop | Public certificate client–CDN sai |
| Origin response-header wait vượt hạn | Gateway local 504 theo policy | Origin chưa xử lý |
| CDN timeout ngắn hơn gateway | Response source CDN hoặc client local timeout | Gateway đã hết hạn cùng lúc |
| Response body reset sau `200` | Incomplete/reset stream, không có 5xx mới | Client chắc chắn nhận full response |
| H2 RST_STREAM trước headers | Transport/protocol error hoặc local mapping | RST_STREAM tự là HTTP 502 |
| H3 QUIC connection close | Transport error, có thể không có status | Client đã nhận 504 |
| Gateway queue đầy | Local reply/fail-fast, queue metrics | CPU origin chắc chắn 100% |
| Sidecar circuit open | Attempts=0 hoặc local sidecar reply | Origin hỏng với request hiện tại |
| CDN cache hit khi origin 503 | Client 200 hợp lệ theo cache policy | Origin vừa trả 200 |
| Stale-if-error được cho phép | Cache trả stale với metadata phù hợp | Cache luôn được phép bỏ qua mọi 5xx |
| Retry GET trên transient 502 | Attempt count, deadline, no storm | Mỗi request chỉ có một attempt |
| POST commit trước gateway 504 | Transaction status/idempotency | Có thể replay tự động |
| `Retry-After: 30` | Client xét delay theo policy | Request chắc chắn thành công sau 30s |
| Redirect tới host khác | New request, TLS/route/pool khác | Cùng origin và budget |
| `401`/`407` auth challenge | Challenge từ origin/proxy | Cần tăng upstream timeout |
| `429` per-API-key quota | Authenticated quota key và retry policy | Gateway không có backend healthy |
| Body upload quá lớn | Edge/gateway 413 nếu policy | Cứ tăng max size origin là đủ |
| Client local timeout | Không có actual HTTP final status | Server đã trả 504 |
| Gateway đã commit 200 rồi origin lỗi | Reset/close stream | Gateway có thể đổi 200 thành 502 |
| Cache bị sai authority/tenant | Target URI, cache key, auth, Vary | Status 200 luôn an toàn |

### 18.1. Kiểm thử từng vị trí với đường ingress thật

Khi có môi trường test riêng, tạo controlled failures ở đúng tầng: tắt upstream listener, làm readiness fail, giới hạn queue, trì hoãn response headers hoặc reset một stream. **Không làm hỏng production để thử**, không gửi payload tấn công nặng qua Internet public. Ghi lại **response source, status upstream/downstream, elapsed time và attempt count**.

### 18.2. Điều kiện thành công không chỉ là status đúng

Với request gây tác dụng phụ, kiểm thử phải xác minh **không có duplicate transaction** khi gateway timeout/retry. Với response streaming, xác minh client thấy incomplete/reset thay vì success giả; với cache, xác minh không lộ dữ liệu private khi stale content được trả. Với mTLS, xác minh không biến TLS verification failure thành kết nối không mã hóa chỉ để tránh 502.

### 18.3. Kiểm thử nhiều phiên bản HTTP

Client H3 → edge H2 upstream → gateway H1 origin là một chuỗi khác client H1 gọi trực tiếp origin. Hãy kiểm tra framing, H2 pseudo-headers/trailers, stream reset, QUIC close, TLS/ALPN và authority theo mỗi hop; không dùng cùng một giá trị `Via` để chứng minh protocol thực của mọi kết nối.

## 19. Bài tập tình huống có lời giải

### Bài A — Ngữ nghĩa cơ bản của ba status

**Hỏi:** Hãy ghép 502, 503, 504 lần lượt với các mô tả: *server chưa sẵn sàng*, *gateway không nhận timely response*, *gateway nhận upstream response không hợp lệ*.

**Lời giải:**

- `502 Bad Gateway` → gateway/proxy nhận response không hợp lệ từ upstream khi xử lý request.
- `503 Service Unavailable` → server hiện không thể phục vụ do overload/maintenance theo ngữ nghĩa.
- `504 Gateway Timeout` → gateway/proxy không nhận timely response upstream cần thiết.

Đó là **ngữ nghĩa chuẩn**. Cụ thể exception DNS/TLS/connect được sản phẩm ánh xạ ra status nào cần xem tài liệu/log của chính sản phẩm.

### Bài B — Origin chủ động trả 503

Origin trả:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 20
Content-Length: 0

~~~

Gateway nhận response hợp lệ rồi chuyển tiếp status 503 về CDN.

**Hỏi:** Ai tạo status 503 trong tình huống này?

**Lời giải:** **Origin** tạo status, gateway là **forwarder**. Kiểm tra origin maintenance/overload/dependency; không được quy ngay cho gateway pool vì gateway đã có upstream response hợp lệ.

### Bài C — Gateway không có healthy backend

Request tới gateway nhưng discovery cho biết mọi backend của route đang unhealthy. Gateway trả 503 trước khi gửi bất kỳ request upstream nào.

**Lời giải:** `503` do **gateway tạo**; origin không nhận request hiện tại. Cần xem readiness, health probes, service discovery, routing, pool/circuit state. Không đi tìm controller exception với request ID chưa từng đến origin.

### Bài D — CDN tạo 502

Client gọi CDN; CDN kết nối tới gateway nhưng nhận upstream response malformed. CDN trả 502; origin xử lý request không có log mới.

**Lời giải:** Có thể CDN là response producer của 502. Hãy kiểm tra **CDN→gateway protocol and framing**, response headers/status, connection reset và gateway logs. Không suy origin gửi 502.

### Bài E — Gateway tạo 502 vì origin response không hợp lệ

Origin H1 gửi một status-line không đúng cú pháp HTTP/1.1. Gateway chưa phát response về client.

**Lời giải:** Gateway có thể tạo `502 Bad Gateway` phù hợp ngữ nghĩa “invalid upstream response”. Phải sửa upstream HTTP message/protocol conversion, không tăng request body limit.

### Bài F — TCP connect refused

Gateway gọi origin, TCP connection bị từ chối. Client thấy 502.

**Hỏi:** Có thể kết luận “RFC bắt buộc mọi gateway trả 502 cho ECONNREFUSED” không?

**Lời giải:** Không. Lỗi TCP connect diễn ra trước upstream HTTP response, và **ánh xạ sang 502/503/504 hoặc cách báo lỗi khác** tùy proxy/product policy. Cần đọc `phase=connect`, destination, port và listener state.

### Bài G — TLS upstream hỏng

Gateway nhận HTTPS client request hợp lệ, nhưng khi gọi origin bằng TLS thì chứng thư không khớp hostname và gateway trả 502.

**Lời giải:** Lỗi nằm ở **gateway→origin TLS verification**. Public TLS client→gateway có thể hoàn toàn hợp lệ. Kiểm tra SNI, certificate SAN, trust store và upstream endpoint, không tắt verification để né 502.

### Bài H — 503 nhưng CPU rảnh

Origin CPU chỉ dùng 15%, nhưng gateway trả 503 cho nhiều request.

**Lời giải:** CPU thấp không loại trừ no healthy upstream, DB pool cạn, queue đầy, circuit open, max active requests, readiness false hoặc routing sai. Cần tìm producer 503 và **resource đang cạn** thay vì chỉ tăng CPU.

### Bài I — Gateway chờ origin 504

Gateway đã forward GET tới origin; timeout chờ response headers là 3 giây. Origin bắt đầu trả headers sau 5 giây; gateway chưa commit response và trả 504.

**Lời giải:** Đây là tình huống gateway-generated `504` vì **upstream response-header timeout**. Origin có thể vẫn thực thi. Cần xem handler/DB/queue và deadline budget, không tự kết luận origin không nhận request.

### Bài J — CDN timeout trước gateway

CDN chờ gateway tối đa 6 giây; gateway chờ origin tối đa 10 giây. Origin trả response sau 8 giây.

**Lời giải:** CDN có thể hết hạn và trả lỗi theo policy trước khi gateway nhận origin response. Một final 504 ở client **có thể do CDN tạo**, không nhất thiết gateway. Đối chiếu edge/gateway timestamps và cancellation.

### Bài K — Client-local timeout

HTTP client đặt timeout tổng 2 giây và báo exception; server origin hoàn tất sau 3 giây. Không có HTTP response 504 trên wire.

**Lời giải:** Đây là **client-local timeout**, không được thống kê như một HTTP 504 quan sát được. Cần phân biệt client exception, transport reset và actual HTTP status trong metrics.

### Bài L — Response 200 đã commit rồi upstream reset

Gateway đã gửi final `200 OK` và 100 KiB body về client. Origin đóng stream bất ngờ trước khi hoàn tất.

**Lời giải:** Gateway không thể “thay `200` bằng final `502`” trên cùng response. Nó có thể reset/close stream; client phải phát hiện body incomplete theo framing/protocol. Kiểm tra `response_started_downstream` và reset phase.

### Bài M — Một 503 được forward hay local reply?

Hai log:

~~~text
Case 1:
upstream_status=503 downstream_status=503
response_source=origin

Case 2:
upstream_status=none downstream_status=503
response_source=gateway error_phase=no_healthy_upstream
~~~

**Lời giải:** Case 1 có HTTP response upstream 503; Case 2 gateway tự phát 503 trước khi có response upstream. Giống status nhưng phải điều tra nguyên nhân khác nhau. Không lấy số 503 làm grouping duy nhất cho triage.

### Bài N — gRPC stream timeout

Gateway đã forward H2 `:status=200` và vài gRPC messages tới client; origin dừng phát message quá idle timeout.

**Lời giải:** HTTP status đã commit nên không thể đổi thành 504. Gateway có thể reset stream; client cần kiểm tra gRPC status/trailers và lỗi stream. Cấu hình deadline/idle timeout phải phù hợp streaming, không lấy từ unary API một cách máy móc.

### Bài O — HTTP/2 RST_STREAM

Gateway nhận H2 `RST_STREAM` từ upstream **trước** khi nhận response headers.

**Hỏi:** `RST_STREAM` có phải một response `502`?

**Lời giải:** Không. Đây là tín hiệu HTTP/2 stream/protocol. Gateway có thể map sang một downstream 5xx theo policy nếu chưa commit response, hoặc propagate reset/error. Cần đọc reason và behavior cụ thể.

### Bài P — HTTP/3 không có status

Client dùng H3 đến CDN, QUIC connection bị đóng trước khi CDN gửi response headers.

**Lời giải:** Client có thể chỉ nhận QUIC/transport error, **không có HTTP 502/503/504**. Phải phân biệt transport failure với final status thực truyền qua HTTP.

### Bài Q — `Via` không chứng minh producer

Response có:

~~~http
Via: 2 cdn-a, 1.1 gateway-b
Server: edge-proxy
~~~

**Hỏi:** Có thể khẳng định CDN đã tạo 503 chỉ từ hai fields này không?

**Lời giải:** Không. `Via` mô tả forwarding/received protocols theo lời khai, `Server` có thể được proxy thay đổi. Cần trusted logs: local reply reason, upstream/downstream statuses, response source và request ID.

### Bài R — `Forwarded` không phải authentication

Client gửi:

~~~http
Forwarded: for=127.0.0.1;proto=https;host=admin.example
~~~

**Hỏi:** Có thể cho qua WAF vì client tự nhận là localhost/HTTPS?

**Lời giải:** Không. Metadata do client tự khai không chứng minh socket peer, TLS state hoặc identity. Trusted ingress phải strip/normalize; authorization độc lập. Giả mạo này có thể dẫn tới bypass policy và lỗi route/host.

### Bài S — Cache hit khi origin lỗi

Origin hiện trả 503 nhưng CDN vẫn trả 200 cho một số clients từ fresh cache entry.

**Lời giải:** Điều đó có thể hợp lệ theo HTTP caching nếu response cacheable và còn fresh. Origin không nhận request trong cache hit. Kiểm tra `Age`/`Cache-Status` nếu có, `Cache-Control`, `Vary`, target URI và auth restrictions.

### Bài T — Stale-if-error

Response cacheable có `max-age=60, stale-if-error=300`; lúc 80 giây sau cache đang gặp lỗi upstream.

**Lời giải:** Một cache hỗ trợ extension và các điều kiện tương ứng **có thể** dùng stale response trong error window, không bắt buộc mọi implementation đều làm vậy. Client có thể thấy 200 trong khi origin unavailable. Không lưu/trả sai dữ liệu riêng của user.

### Bài U — Retry-After sau 503

Server trả `503` với `Retry-After: 30` cho `POST /payments` đã được forward một phần.

**Hỏi:** Có bắt buộc caller retry đúng sau 30 giây không?

**Lời giải:** Không. `Retry-After` là gợi ý về thời gian chờ, không cấp phép replay một POST có side effects. Cần idempotency key, tra cứu transaction và retry budget/contract.

### Bài V — 504 sau payment đã commit

Gateway đã forward POST, origin commit thanh toán rồi trả response quá hạn; gateway phát 504.

**Lời giải:** Kết quả nghiệp vụ **không xác định từ 504**. Caller phải tra cứu transaction theo idempotency key hoặc transaction ID. Không tạo yêu cầu thanh toán thứ hai chỉ vì không nhận 2xx.

### Bài W — Cache và body buffering

Gateway nhận hết upstream response trước khi trả; phát hiện response body ngắn hơn `Content-Length`. Nó chưa gửi final status cho client.

**Lời giải:** Gateway có cơ hội **tạo local error**, trong đó `502` có thể phù hợp do upstream response invalid/incomplete. Đó là **response buffering hiện tại**, không tự đồng nghĩa HTTP caching cho request tương lai.

### Bài X — Tổng hợp ba tầng

Kiến trúc giả định:

~~~text
Client → CDN (wait gateway 6 s)
       → Gateway (wait origin 9 s)
       → Origin (readiness có thể false)
~~~

Xét **bốn request độc lập**:

1. Gateway không có backend healthy, trả local `503` ngay.
2. Gateway nhận từ origin một HTTP/1.1 response malformed, chưa commit status.
3. Origin cần 8 giây, gateway còn chờ theo giới hạn 9 giây nhưng CDN hết hạn 6 giây.
4. Origin chủ động trả HTTP `503` hợp lệ trong 1 giây, gateway forward nguyên status.

**Lời giải:**

1. **Producer là gateway**, thường biểu diễn `503` do không có upstream sẵn sàng; origin không nhận request.
2. **Producer có thể là gateway**, `502` phù hợp vì upstream response không hợp lệ, tùy policy cụ thể.
3. **CDN có thể tạo timeout response** trước gateway; client có thể thấy 504 nếu CDN mapping như vậy, trong khi gateway/origin còn xử lý. Không suy gateway đã chờ đủ 9 giây.
4. **Producer là origin**, gateway là forwarder; client thấy 503 nhưng không chứng minh gateway overload.

**Kết luận của bài tập:** Muốn xử lý 5xx đúng, luôn xác định **hop phát lỗi, phase, upstream response đã tồn tại hay chưa, final response đã commit chưa, và request có thể đã gây tác dụng phụ hay không**.

## 20. Checklist ứng dụng và tài liệu tham khảo

### 20.1. Checklist cho HTTP client

1. **Phân biệt actual HTTP status và local error.** TLS failure, socket reset, deadline exception không tự là `502`/`504`.
2. Ghi public URL, method, status, elapsed time, response headers hữu ích và correlation ID đã che thông tin nhạy cảm.
3. Đặt **connect timeout** và **total deadline** riêng, đồng thời cho phép cancellation có kiểm soát.
4. Với response streaming, xử lý body/trailers/reset đến khi stream hoàn tất; không coi nhận `200` là đã có toàn bộ dữ liệu.
5. Chỉ retry requests theo **method semantics, idempotency contract, remaining deadline và retry budget**.
6. Với thanh toán/đơn hàng, dùng idempotency/transaction status lookup khi `502`/`504` khiến outcome chưa rõ.
7. Tôn trọng `Retry-After` khi có và phù hợp, nhưng không hiểu nó như lệnh bắt buộc replay POST.
8. Giới hạn redirect count và xem xét host/scheme/port/credentials trên **request mới**.
9. Không dựa vào `Server` hoặc `Via` từ response như bằng chứng duy nhất về nơi phát lỗi.

### 20.2. Checklist cho CDN và public edge

1. Log **response_source**: local edge, cache, forwarded gateway response hay error policy.
2. Ghi **upstream attempt IDs**, trạng thái upstream (nếu có), connect/TLS/response-header/body error phases.
3. Có giới hạn URI/headers/body, connection/stream quotas và WAF policies trước khi cấp tài nguyên tốn kém.
4. Cấu hình retry/failover để **không nhân attempts ngoài ý muốn** với gateway retry và client retry.
5. Thống nhất deadline edge→gateway với ngân sách end-to-end; đừng đặt edge timeout ngắn vô tình cắt streaming hợp lệ.
6. Phân biệt cache hit/miss, stale-if-error và origin error; tuân thủ freshness, `Vary`, auth và privacy.
7. Không che hoàn toàn nguồn gốc lỗi trong error page; xuất **safe public request ID** và giữ chi tiết nội bộ trong logs.
8. Strip/normalize các `Forwarded`/`X-Forwarded-*` từ nguồn không đáng tin và chỉ tin proxy metadata từ peer được xác thực.
9. Kiểm thử H1/H2/H3, TLS termination, QUIC, HTTP field parsing, framing và stream resets qua public path.

### 20.3. Checklist cho API gateway và service mesh

1. Tách **upstream status** và **downstream final status**, cùng **response producer** và **local reply reason**.
2. Phân loại DNS, connect, TLS, ALPN, queue, no healthy upstream, response-header timeout, body reset và malformed response.
3. Theo dõi current connections, H2/H3 streams, active requests, pending queue, DB/upstream pool saturation và health checks.
4. Áp deadline per-hop/per-try phù hợp total budget; hỗ trợ cancellation và graceful drain.
5. Hạn chế retries, backoff/jitter và không tự replay request có side effects không được bảo vệ bằng idempotency.
6. Khi response đã commit, không thử “thay status 200 bằng 502/504” trên cùng exchange; xử lý stream error đúng protocol.
7. Không map mọi upstream `503` hợp lệ thành `502` mà không có policy và telemetry rõ.
8. Bảo đảm `Host`/`:authority`, SNI, mTLS identity, route và protocol conversion nhất quán; không tắt TLS validation để giảm 502.
9. Giới hạn request/response buffering, decompression, header size và resource quota; chống parser desynchronization.
10. Đo thời gian theo pha, ghi attempts và correlation identifiers không chứa secrets.

### 20.4. Checklist cho origin/backend

1. Trả `503` rõ ràng khi overload/maintenance theo hợp đồng; `Retry-After` khi có thông tin đáng tin về khoảng chờ.
2. Ghi readiness/health riêng với user request success; một readiness probe fail có thể khiến gateway local-reply 503.
3. Với HTTP/1.1, gửi response có status line, field syntax và message framing hợp lệ.
4. Với H2/H3, kiểm tra pseudo-headers, content length consistency, DATA/trailers/end-of-stream và không phát fields connection-specific kiểu H1.
5. Giới hạn worker/DB connection pools và xử lý overload bằng backpressure/admission control thay vì queue vô hạn.
6. Ghi request ID/transaction ID được sanitize, thời điểm request received, thời điểm commit và thời điểm response emitted.
7. Xử lý cancellation có chủ đích, nhưng không suy client đã timeout nghĩa transaction phải rollback.
8. Hỗ trợ idempotency/deduplication cho operations có tác dụng phụ để client có thể phục hồi khi outcome chưa rõ.
9. Với SSE/gRPC/WebSocket, có timeout và streaming semantics riêng, không áp mặc định deadline của JSON unary endpoint.

### 20.5. Bảng quyết định ngắn cho lần trực sự cố

| Dấu hiệu đáng tin | Hướng xử lý đầu tiên | Tránh cách sửa sai |
|---|---|---|
| Gateway `upstream_status=503`, đã nhận response hợp lệ | Origin maintenance/load/dependency | Chỉ tăng gateway timeout |
| Gateway `upstream_attempts=0`, local 503 | Pool/health/route/circuit/admission | Tìm HTTP 503 trong origin logs |
| Edge local 502 vì gateway malformed response | HTTP parsing/framing edge–gateway | Sửa origin controller chưa thấy request |
| Gateway upstream TLS certificate invalid | SAN/SNI/trust/peer identity | Tắt TLS verification |
| Gateway timeout chờ response headers | Queue, origin handler, deadline | Chỉ tăng body upload limit |
| CDN hết hạn trước gateway | Đối chiếu budgets và cancellation | Quy ngay lỗi cho origin |
| Client `TimeoutException`, không có status | Client local deadline và transport | Đếm nhầm HTTP 504 |
| H2 stream reset sau `200` | Body/flow control/trailers, response incomplete | Cố thay final status đã gửi |
| `503` chỉ lúc deploy | Readiness, draining, discovery, pool | Retry storm không giới hạn |
| Client 200 khi origin đang 503 | Cache hit/freshness/stale-if-error | Khẳng định origin đã hồi phục |
| `504` sau POST payment | Transaction lookup/idempotency | Gửi lại POST không kiểm soát |

### 20.6. Một phương pháp đọc logs từ ngoài vào trong

~~~text
1. Client:
   Đã có HTTP status 502/503/504 thật chưa?
             ↓
2. CDN:
   Cache hit? Local reply hay forwarded status?
             ↓
3. Gateway:
   Upstream attempt count? Upstream status hợp lệ?
   Local reply reason? Lỗi pha nào?
             ↓
4. Service mesh:
   Upstream identity, route, cluster health, resets?
             ↓
5. Origin:
   Request đã tới? Body đã nhận đủ?
   Transaction đã commit? Response đã gửi?
             ↓
6. Kết luận:
   Hop phát lỗi, phase, status source,
   retry safety và root cause có bằng chứng
~~~

Nếu một bước không có log, hãy ghi **thiếu quan sát** và tìm signal thay thế; không điền một upstream status không tồn tại. Nếu nhiều attempts, giữ timeline **theo attempt** thay vì ghép mọi events thành một lần xử lý duy nhất.

### 20.7. Mười nguyên tắc cần nhớ

1. **502:** response upstream không hợp lệ theo ngữ nghĩa gateway; một số lỗi kết nối/TLS có thể được sản phẩm map thành 502.
2. **503:** server tạm chưa sẵn sàng/overload; có thể do origin hoặc intermediary tự tạo.
3. **504:** gateway không nhận timely response từ upstream; không tự chứng minh origin chưa thực thi.
4. **Cùng status, khác producer:** CDN, gateway, sidecar và origin đều có thể tham gia tạo hoặc forward response.
5. **HTTP status ≠ transport exception:** TLS/QUIC/reset/client timeout có thể không có HTTP response.
6. **Response đã commit không thay status tùy tiện**; stream failure cần xử lý theo protocol.
7. **Một final status có thể che nhiều attempts**, và retries có thể làm nhân tải.
8. **POST timeout cần idempotency/transaction lookup**, không replay mù quáng.
9. **Cache có thể làm client thấy 200 khi origin lỗi**, nhưng phải đúng caching/auth semantics.
10. **Tìm hop + phase + upstream/downstream status + attempts**, không chỉ nhìn một dashboard 5xx tổng.

**Kết luận:** `502`, `503` và `504` không phải ba nhãn tùy ý cho “backend lỗi”. Chúng có ngữ nghĩa HTTP khác nhau, và trong hệ thống nhiều intermediary còn phải phân biệt **nơi tạo response**, **nơi phát hiện lỗi**, **giai đoạn kết nối/HTTP**, **response đã bắt đầu hay chưa** và **request có thể đã gây tác dụng phụ hay chưa**. Chẩn đoán đúng bắt đầu từ bằng chứng của từng hop, sau đó mới quyết định sửa route/TLS, health/capacity, deadline/streaming hay retry/idempotency.

### 20.8. Nguồn quy phạm và đọc thêm

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): định nghĩa HTTP response status, intermediaries, message forwarding, methods, idempotency, `Retry-After` và các lỗi gateway.
- [RFC 9110 — 502 Bad Gateway](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.3): upstream/inbound server response không hợp lệ khi gateway/proxy cố thực hiện request.
- [RFC 9110 — 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4): server chưa sẵn sàng xử lý do overload hoặc maintenance, có thể sử dụng `Retry-After`.
- [RFC 9110 — 504 Gateway Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.5): gateway/proxy không nhận timely response upstream cần thiết.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): response framing, `Content-Length`, `Transfer-Encoding`, keep-alive và request smuggling risks.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `:status`, streams, resets, GOAWAY, flow control và protocol error semantics.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC streams, field sections và reset/error handling.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): transport connection/stream close, flow control và idle timeout.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache freshness, `Age`, `Vary`, shared/private caching và stale response constraints.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): `stale-if-error` và `stale-while-revalidate`.
- [RFC 9211 — Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html): structured metadata về cache behavior khi được triển khai.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` và `431 Request Header Fields Too Large`, phân biệt với 503 và các giới hạn.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded` metadata qua proxies, source scheme/host và trust/privacy.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake, peer identity và giới hạn bảo vệ trên từng kết nối.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`/`tracestate` cho distributed tracing, **không phải cơ chế authentication**.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client, version negotiation, timeouts và cách nhận status, tách khỏi ví dụ mô phỏng không mạng.





