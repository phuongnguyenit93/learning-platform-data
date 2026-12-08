# Khoanh vùng 429, 502, 503 và 504 qua từng tầng trung gian

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa **HTTP 429 Too Many Requests**, **502 Bad Gateway**, **503 Service Unavailable** và **504 Gateway Timeout** mà không suy đoán máy chủ nào gây lỗi chỉ từ mã trạng thái.
- Lập bản đồ đường đi **client → CDN/WAF → API gateway/ingress → proxy/service mesh → ứng dụng → dependency**, nhận ra nơi phát sinh phản hồi khác nơi chuyển tiếp phản hồi.
- Thu đủ bằng chứng theo **thời gian, nguồn, FQDN/IP, method/path, request ID, trace ID, upstream host, timeout, retry và log** để truy vết từng chặng.
- Phân biệt lỗi HTTP thông thường với **gRPC transport status** và **`grpc-status`** ở cuối response; nhận biết việc proxy chuyển đổi giữa gRPC và HTTP không phải lúc nào cũng ánh xạ một-một.
- Dùng `curl`, `grpcurl`, log gateway/ingress, metrics và distributed tracing để khoanh vùng lỗi, tránh nhầm DNS/TCP/TLS với lỗi backend.
- Đề xuất bước kiểm tra và khắc phục an toàn: đúng điểm, đúng chủ sở hữu, có giới hạn tác động, baseline, kiểm chứng và rollback; không đổi timeout/quota hoặc tăng retry theo phỏng đoán.

Bài thuộc chương **HTTP và gRPC** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán từ triệu chứng, phạm vi ảnh hưởng đến DNS, IP, routing, TCP, TLS và HTTP, dùng số liệu, gói tin và log để khoanh vùng nguyên nhân. Trọng tâm ở đây là một tình huống dễ gây nhầm lẫn: **cùng một mã HTTP có thể được tạo bởi những tầng trung gian khác nhau**.

## 1. Xác định tầng nào trả mã lỗi, không chỉ đọc mã lỗi

Một yêu cầu API trên kiến trúc hiện đại có thể đi theo đường:

```text
Thiết bị client
  |
  | DNS / TCP hoặc QUIC / TLS / HTTP
  v
CDN / WAF / Edge rate limiter
  |                      [có thể trả 429, 502, 503, 504]
  v
External Load Balancer / API Gateway
  |                      [có thể trả 429, 502, 503, 504]
  v
Ingress Controller / Reverse Proxy
  |                      [có thể trả 429, 502, 503, 504]
  v
Service Mesh Sidecar / Internal LB
  |                      [có thể trả 429, 502, 503, 504]
  v
Ứng dụng HTTP / gRPC
  |                      [có thể trả 429/503 hoặc grpc-status khác 0]
  v
DB / Cache / Queue / RPC dependency
                         [có thể gây lỗi lan ngược lên các tầng]
```

Đường trên là **mô hình**, không phải mọi hệ thống đều có đủ từng tầng. Có thể có nhiều cụm, region, route theo header, endpoint, proxy egress hoặc service-to-service TLS. Một yêu cầu qua proxy có thể tạo **nhiều kết nối TCP/TLS độc lập**; chứng cứ tại client không tự tiết lộ lỗi trên kết nối proxy → backend.

Ví dụ: client nhận `HTTP 502` từ ingress, nhưng tại ingress log thấy `upstream connect error` tới một pod. Client → ingress đã hoàn thành đủ TCP/TLS và nhận phản hồi HTTP; lỗi thực nằm ở **ingress → pod**, không phải ở DNS của client.

### 1.1. “Nơi nhận mã” khác “nơi sinh mã”

Xét ba loại luồng:

```text
A. Edge tự sinh:
Client <--- HTTP 429 --- CDN/WAF       [request không cần tới origin]

B. Origin sinh, edge chuyển tiếp:
Client <--- HTTP 503 --- Gateway <--- HTTP 503 --- Backend

C. Proxy sinh do upstream lỗi:
Client <--- HTTP 504 --- Gateway --- request ---> Backend
                           [upstream không trả đúng hạn]
```

Từ **chỉ** response status phía client không biết A, B hay C. Cần đối chiếu request ID, thời gian, log của mỗi hop, nguồn `upstream_status` nếu có, host/cluster được chọn và quyết định policy.

**HTTP 429/502/503/504 là phản hồi HTTP**. Nếu client báo “Could not resolve host”, TCP connect timeout hoặc TLS certificate error và **không nhận được HTTP response**, không được gán nhãn sự cố là 502/504 chỉ vì trang giao diện mô tả “gateway error”. Hãy xác minh mã do client thật sự nhận, hay một thành phần bên trong ghi nhận mã ấy.

### 1.2. Các số liệu tối thiểu của một request

| Thành phần | Dữ liệu cần ghi | Lý do |
| --- | --- | --- |
| Nguồn | Client/app, site, subnet, user/tenant dạng đã ẩn danh, IP sau NAT nếu biết | Quota và policy thường gắn theo source identity. |
| Đích | FQDN, remote IP, port, HTTP method, route/path, scheme, version | Hai path trên cùng host có thể qua service khác; GET và POST có rủi ro retry khác. |
| Danh tính request | Request ID, `traceparent`, correlation ID, upstream request ID | Ghép log qua các hop; có thể mỗi proxy tạo ID khác. |
| Mốc thời gian | ISO 8601 và timezone, thời điểm bắt đầu/kết thúc, clock sync | Kiểm tra thứ tự retry, rollout, deadline và log proxy/backend. |
| Phản hồi | HTTP status, response headers, body/error type, mã gRPC nếu có | Không bỏ qua `grpc-status` trong trailers. |
| Timing | DNS, TCP, TLS, TTFB, total; thời gian tại gateway/upstream | Xác định lỗi xuất hiện trước hay sau khi vào tầng ứng dụng. |
| Policy | Rate-limit key/quota, route, retry, circuit breaker, timeout budget | Giải thích vì sao tầng trung gian sinh response. |
| Hạ tầng | Region/AZ, ingress, gateway, upstream cluster, pod/backend, version | Khoanh vùng shard/region/release bị ảnh hưởng. |

Dữ liệu như token, cookie, API key, session ID, địa chỉ người dùng và payload cá nhân phải **được loại bỏ hoặc che** trong log/ticket. Không tạo thêm request header tùy ý có thể làm đổi chính sách trên production nếu chưa kiểm soát.

## 2. Đọc 429, 502, 503, 504 đúng ý nghĩa và giới hạn

| HTTP code | Tên | Diễn giải hữu ích | Không thể kết luận chỉ từ code |
| --- | --- | --- | --- |
| **429** | Too Many Requests | Có chính sách giới hạn tần suất/quota hoặc thành phần quyết định từ chối vì quá nhiều request trong một ngữ cảnh. | Không chứng minh CPU backend cao; limiter có thể ở edge, tenant, user hoặc app. |
| **502** | Bad Gateway | Một gateway/proxy không nhận được phản hồi hợp lệ từ upstream tương ứng với vai trò gateway. | Không nhất thiết server chết; có thể upstream reset, sai protocol, lỗi TLS, header không hợp lệ. |
| **503** | Service Unavailable | Dịch vụ tạm thời không khả dụng hoặc không thể phục vụ; có thể do bảo trì/quá tải, no healthy endpoints, chính sách. | Không chứng minh database lỗi hay pod đã crash; cần xem lớp tạo 503. |
| **504** | Gateway Timeout | Gateway/proxy không nhận phản hồi kịp từ upstream theo hạn chờ của nó. | Không khẳng định backend “không chạy”, hoặc client TCP connect timeout; có thể upstream xử lý chậm, mạng làm mất gói chiều về. |

Một backend có thể **chủ động trả 429 hoặc 503**. Gateway cũng có thể nhận nguyên mã đó rồi chuyển tiếp. Ngược lại, gateway có thể tự sinh 502/503/504 khi **chưa nhận một HTTP response hợp lệ** từ upstream.

Không dựa hoàn toàn vào tên mã trong trang HTML lỗi. Một trang “Service Unavailable” có thể chứa mã 502 hoặc 504; luôn đọc HTTP status trên wire hoặc log được xác minh.

### 2.1. Khi xuất hiện `Retry-After`

`Retry-After` có thể được trả kèm 429 hoặc 503, giá trị thường là **số giây** hoặc một **HTTP-date**, giúp client biết khi nào nên thử lại. Header không phải lúc nào cũng có và không bảo đảm retry sẽ thành công. Đọc cùng quota, idempotency, tình trạng overload và policy, tránh cùng lúc hàng nghìn client đồng loạt retry.

Một số hệ thống còn cung cấp các trường liên quan RateLimit hoặc header riêng của nhà cung cấp; tên, đơn vị, cách tính và độ tin cậy **phụ thuộc chuẩn/triển khai cụ thể**. Không suy nghĩa một giá trị `X-RateLimit-Remaining` mà chưa biết policy áp dụng và nó đại diện user, tenant, IP hay API key.

## 3. Khoanh vùng HTTP 429: ai đang rate-limit ai?

### 3.1. Các tầng có thể sinh 429

```text
Client  --> CDN/WAF (IP / bot / burst limit)
               |
               v
          API Gateway (API key / tenant / token bucket)
               |
               v
          Application (user quota / business rule)
               |
               v
          Dependency (quota service, DB/queue policy)
```

**429 ở edge:** request có thể chưa tới origin. Bằng chứng thường là CDN/WAF edge log có action `block/throttle`, rule ID, limit key đã được ẩn danh, và không có request tương ứng ở origin trong khoảng thời gian đã ghép chính xác.

**429 ở API gateway:** request vượt limit per API key, tenant, route, token, concurrency hay một cơ chế bảo vệ riêng. Cần log decision/metric limiter, route và tính năng shared/distributed limiter; không mặc định số lượng request của một host là lượng quota toàn tenant.

**429 do ứng dụng:** logic nghiệp vụ có thể áp mức giới hạn cao hơn chính sách edge (ví dụ số lần gọi API theo tài khoản, hạn mức ngày, số tác vụ đồng thời); gateway chỉ chuyển tiếp mã.

**429 sau một lỗi khác:** retry quá mạnh do 502/503/504 có thể khuếch đại lưu lượng, rồi sinh 429. Nếu chỉ nhìn mã cuối, người trực sẽ mở rộng quota trong khi nguồn cơn là retry storm.

### 3.2. Bằng chứng cần ghép

| Câu hỏi | Điểm đo |
| --- | --- |
| 429 được tạo trước hay sau khi request tới origin? | Edge request log và ingress access log cùng request ID/time. |
| Hạn mức gắn theo đối tượng nào? | Rule ID, route, tenant/API key đã ẩn danh, IP sau proxy/NAT, header được tin cậy. |
| Đây là burst, quota dài hạn hay concurrency limit? | Limiter counter, window/reset time, rejection reason và metrics. |
| Client đã tự retry không? | Client SDK logs, retry count, backoff, status lịch sử, original request ID. |
| Có sự thay đổi rollout/policy gần đây? | Version cấu hình, route match, feature flags, deployment timestamp. |

Không tự gửi nhiều request để cố “đánh bật quota” trên production. Dùng logs/metrics hiện có, hoặc thử một lượng nhỏ được owner cho phép. Việc tăng quota tùy ý có thể đẩy quá tải xuống backend.

### 3.3. Ví dụ minh họa

Client nhận:

```text
HTTP/2 429
retry-after: 30
x-request-id: req-4e12
```

Trong log edge (minh họa):

```text
time=2026-12-08T09:31:01+07:00
request_id=req-4e12 route=/v1/orders status=429
policy=tenant-burst action=throttle upstream_attempts=0
```

Nếu gateway/ứng dụng không có request tương ứng và edge log xác nhận `upstream_attempts=0`, kết luận có cơ sở: **edge tạo 429 theo policy tenant-burst**. Bước tiếp: xem request rate thực, key partition, retry logic, thay đổi policy; không điều tra connection pool của backend như nguyên nhân trực tiếp cho request này.

Không có log origin **một mình** chưa chứng minh edge không forward: logging có thể sampling, pipeline delay hoặc sai request ID. Hãy ghép ít nhất thêm decision log/trace tại edge.

## 4. Khoanh vùng HTTP 502: upstream có trả phản hồi hợp lệ không?

### 4.1. Nhiều nguồn gây 502

Một reverse proxy/gateway có thể phát 502 khi kết nối upstream thất bại hoặc upstream không cung cấp một **HTTP response hợp lệ**, tùy sản phẩm và cấu hình:

- TCP tới upstream bị **connection refused** hoặc RST bất ngờ.
- Upstream đóng kết nối trước khi gửi response headers.
- TLS handshake tới upstream lỗi: certificate/SNI/trust/cipher/mTLS.
- Proxy mong HTTP nhưng upstream nói giao thức khác, trả headers sai định dạng hoặc vi phạm giới hạn.
- Route upstream sai port, endpoint là sidecar không phục vụ protocol kỳ vọng.
- Upstream response mang HTTP/2 hoặc gRPC protocol error, proxy không thể chuyển tiếp.

Một số gateway có thể dùng `503` hoặc mã khác cho các lỗi kết nối nêu trên. **502 không có ánh xạ duy nhất với một loại lỗi TCP/TLS**; phải xem `response_code_details`, `upstream_status`, error log và backend selected.

### 4.2. Phân biệt hai kết nối

```text
Client ------- TCP/TLS A ------> Gateway
Client <----------- HTTP 502 --- Gateway
                                  |
                                  +--- TCP/TLS B ---> Backend
                                          RST / TLS fail /
                                          EOF trước headers
```

Từ góc nhìn client, kết nối A có thể **hoàn toàn thành công**. Mã 502 là kết quả gateway tạo vì kết nối B thất bại. Điều cần điều tra là **gateway → backend**, dùng source IP của gateway và route/NAT/policy ở chặng đó.

**Các trường log hữu ích**, khi triển khai có hỗ trợ:

- `request_id`, `upstream_cluster`, `upstream_host`, `upstream_addr`, `upstream_status`.
- Chi tiết fail như `connect() failed`, `upstream reset`, `TLS certificate verify failed`, `invalid upstream response`.
- Thời gian connect upstream, thời gian tới first byte, số lần upstream attempt và trạng thái retry.
- Pod/server logs đúng timestamp, instance version, listener, IP/port/SNI.

Có thể gateway chuyển 502 từ một gateway **ở xa hơn**, nên phải xem log tầng kế tiếp, không dừng ở proxy đầu tiên.

### 4.3. Trình tự điều tra an toàn

1. Xác minh client đã nhận **HTTP 502** chứ không phải TCP reset mà SDK đổi tên.
2. Lấy request ID và upstream host được chọn của request lỗi.
3. Đọc gateway error log để phân biệt: connection failure, upstream reset, TLS validation, malformed headers hoặc policy.
4. So listener và health của backend **tại IP/port thực**, kiểm tra DNS/service discovery, route/ACL/NAT của gateway.
5. Nếu có TLS upstream, dùng SNI và CA trust **của gateway**, không dùng kết quả TLS client → gateway thay thế.
6. So backend/pod khác cùng service, xác định chỉ một endpoint hoặc toàn pool lỗi.
7. Chỉ sửa cấu hình backend/LB hoặc chain TLS khi bằng chứng chỉ ra sai lệch, có rollback.

**Không** tự mở toàn bộ firewall hoặc tắt TLS certificate verification trên proxy để “thử 502”; các thay đổi ấy vừa rủi ro vừa làm mất dấu nguyên nhân.

## 5. Khoanh vùng HTTP 503: không có năng lực phục vụ hay chủ động từ chối?

503 có thể được sinh ở nhiều tầng với hai nhóm nguyên nhân lớn:

1. **Chủ động không phục vụ:** maintenance, overload protection, queue/concurrency limit, circuit breaker, admission control, drain hoặc policy.
2. **Không tìm được upstream sẵn sàng:** không có healthy endpoint, service discovery trả rỗng, tất cả pod đang unready, LB health check fail hoặc route không có cluster/endpoint phù hợp.

### 5.1. Phân biệt 503 từ gateway và từ ứng dụng

```text
A. Gateway không chọn được backend:
Client --request--> Gateway --x--> [no healthy upstream]
Client <--503------ Gateway

B. Backend có nhận request và chủ động trả 503:
Client --request--> Gateway ---> Backend
Client <--503------ Gateway <--- 503 Backend
```

Trong A, gateway có thể ghi lỗi `no healthy upstream`, `no endpoint` hoặc circuit breaker open. Trong B, có upstream attempt hợp lệ và backend access/application log trả `503`.

Một dịch vụ có endpoint healthy theo health check **vẫn có thể** trả 503 do quá tải hoặc dependency hỏng. Ngược lại, pod đang `Running` chưa đủ nói nó `Ready`; phải xem endpoint discovery, readiness, app health và gate chính sách.

### 5.2. Quy trình thu bằng chứng

- Ghi `upstream_cluster`, **healthy/total endpoints**, lý do health fail, readiness, version và region.
- Đối chiếu thời gian rollout: drain, scale-down, readiness flap, config reload, service discovery propagation.
- Xem backend queue depth, CPU, memory, worker saturation, connection pool, circuit breaker trạng thái và error rates.
- Nếu application trả 503, kiểm tra request ID và upstream dependency logs (DB, cache, queue, RPC), tránh chỉ nhìn metrics cổng 443.
- Xem `Retry-After` nếu có; nó là **gợi ý cho client** chứ không phải bảo đảm backend sẵn sàng sau đúng số giây.

**Không** đánh đồng 503 với “cần tăng số pod”. Nếu thật sự không có endpoint do cấu hình selector sai, thêm replica không sửa selector. Nếu overload do retry storm, tăng retry khiến tình hình tệ hơn.

### 5.3. Ví dụ

Gateway log minh họa:

```text
2026-12-08T09:35:00+07:00
request_id=req-503a route=/v1/catalog status=503
upstream_cluster=catalog-v2 healthy_endpoints=0
upstream_attempts=0 detail=no_healthy_upstream
```

Đây là bằng chứng mạnh cho **gateway tự sinh 503 vì không có endpoint khỏe** trong thời điểm đó. Cần hỏi nhóm quản lý service discovery/rollout tại sao endpoints rỗng; không kết luận backend trả 503 nếu request chưa được gửi tới backend.

## 6. Khoanh vùng HTTP 504: timeout ở hop nào?

### 6.1. Nguồn sinh mã 504

504 thường được **gateway/proxy** tạo khi đã chờ upstream quá hạn. Hạn chờ có thể gồm:

- **Upstream connect timeout:** không thiết lập được TCP/TLS tới upstream trong thời gian proxy quy định; tùy sản phẩm có thể trả 502/503/504.
- **Response headers/first-byte timeout:** upstream đã nhận request nhưng chưa gửi headers trong thời gian cho phép.
- **Read/idle timeout giữa response stream:** kết nối tồn tại nhưng không có dữ liệu đúng hạn; cách phản ánh phụ thuộc trạng thái headers đã được gửi.
- **Overall request deadline / per-try timeout:** route có tổng ngân sách 15 s nhưng một upstream attempt chỉ 5 s; retry tiếp có thể cạn deadline.

**Nếu proxy đã gửi HTTP headers tới client**, lỗi xảy ra giữa chừng có thể dẫn tới đóng/reset stream thay vì gửi một HTTP 504 mới; HTTP không thể tùy tiện thay status đã gửi. Vì vậy client thấy stream reset nhưng gateway log ghi upstream timeout là điều có thể xảy ra.

### 6.2. Phân biệt các mốc thời gian

```text
T0       T1             T2                T3               T4
| DNS/TCP/TLS | gateway nhận | upstream connect | backend xử lý | response
                request
|---------------- client total timeout -----------------|
                |----- gateway route deadline ---------|
                       |--- per-try timeout ---|
```

Nếu **client timeout ở 8 giây** còn gateway đặt upstream timeout **30 giây**, client có thể chỉ thấy mã lỗi timeout của SDK và **không nhận HTTP 504**. Sau 30 giây, gateway vẫn có thể ghi 504 hoặc hủy request tùy hành vi disconnect/cancel. Không kết luận chỉ từ log gateway rằng client đã nhận 504.

Nếu edge timeout **15 giây** nhưng ingress timeout **30 giây** và backend xử lý **20 giây**, client có thể nhận **504 do edge** trước khi ingress/backend hoàn tất. Đổi timeout ingress lên 60 giây không sửa lỗi ở edge, thậm chí tăng thời gian giữ tài nguyên.

### 6.3. Ví dụ điều tra

```text
Client -> Edge        : request lúc 09:40:00
Edge -> Gateway       : chuyển tiếp lúc 09:40:00.020
Gateway -> Backend    : kết nối tốt, backend bắt đầu xử lý
Edge timeout         : 15.000 s, edge sinh HTTP 504
Backend trả HTTP 200 : sau khoảng 19.500 s
```

Kết luận đúng: **504 của request đó được sinh ở edge vì thời gian upstream vượt deadline edge**, dù backend sau cùng tạo 200. Cần xác minh backend latency và chính sách timeout của **các tầng trước nó**, không gán mọi 504 cho việc “backend không trả gì”.

Thử nghiệm cải thiện nên bắt đầu từ **nguyên nhân latency**: query/lock/queue, dependency, cold start, tail latency, retry và tải. Chỉ điều chỉnh timeout khi hành vi nghiệp vụ và SLO cho phép, đồng thời đánh giá tác động tài nguyên.

### 6.4. Những câu hỏi nên trả lời

| Câu hỏi | Bằng chứng |
| --- | --- |
| Tầng nào phát 504? | Edge/gateway access log, response code details và thời điểm headers gửi. |
| Upstream connect đã xong chưa? | Upstream connection timing, TCP/TLS trace, proxy error log. |
| Backend có nhận và xử lý request không? | Backend request ID, start/end, response code, span và log hủy request. |
| Timeout do một attempt hay tổng request? | Route timeout, per-try timeout, retry count, propagated deadline. |
| Client đã cancel trước chưa? | Client SDK timeout, canceled span, stream reset, proxy downstream disconnect. |
| Vấn đề nằm ở thời gian xử lý hay đường mạng? | Backend latency, p95/p99, network retransmission, proxy timing, upstream byte counts. |

## 7. gRPC: đọc `grpc-status` chứ không chỉ HTTP status

gRPC thường sử dụng HTTP/2 làm nền tảng vận chuyển. Trong **gRPC native**, HTTP status, HTTP/2 stream state và **gRPC status trong trailers** có vai trò khác nhau:

```text
HTTP/2 response headers:
  :status: 200
  content-type: application/grpc

DATA frames (có thể có message)

HTTP/2 trailing metadata:
  grpc-status: 14
  grpc-message: upstream%20unavailable
```

Trong ví dụ, **HTTP status là 200**, nhưng RPC **thất bại** với `grpc-status: 14` (**UNAVAILABLE**). Dashboard chỉ đếm HTTP 5xx sẽ **bỏ sót** lỗi RPC này. Ngược lại, reverse proxy có thể sinh HTTP `502`, `503`, `504` trước khi một response gRPC hợp lệ được tạo; SDK gRPC có thể chuyển lỗi transport thành một gRPC status.

### 7.1. Những mã gRPC quan trọng

| gRPC status | Số | Ý nghĩa chung | Tình huống |
| --- | --- | --- | --- |
| `OK` | 0 | RPC hoàn tất thành công. | Nhận `grpc-status: 0` đúng ngữ cảnh. |
| `DEADLINE_EXCEEDED` | 4 | Deadline RPC đã hết trước khi hoàn tất. | Client timeout/call deadline, hoặc server trả mã này. |
| `RESOURCE_EXHAUSTED` | 8 | Tài nguyên/quota cạn hoặc rate limit theo ứng dụng. | Giới hạn tenant, concurrency, memory/queue theo policy. |
| `UNKNOWN` | 2 | Lỗi không phân loại rõ hơn trong ngữ cảnh gRPC. | Chuyển đổi lỗi bất thường/thiếu thông tin. |
| `INTERNAL` | 13 | Lỗi nội bộ hoặc invariant bị vi phạm. | RPC server/gateway gặp lỗi không thể phục vụ. |
| `UNAVAILABLE` | 14 | Dịch vụ hiện không sẵn sàng, thường tạm thời. | Không có upstream, kết nối gián đoạn, proxy transport failure. |

**Hai chiều ánh xạ cần phân biệt:**

- Khi **gateway transcoding gRPC → HTTP/JSON**, một cách ánh xạ thường gặp là `RESOURCE_EXHAUSTED` → HTTP 429, `UNAVAILABLE` → HTTP 503, `DEADLINE_EXCEEDED` → HTTP 504. Đây **không phải quy tắc bất biến** cho mọi gateway và mọi lỗi.
- Khi **client gRPC nhận một HTTP non-200 mà không có `grpc-status` hợp lệ**, thư viện có thể áp quy tắc suy diễn từ HTTP transport. Trong bảng ánh xạ dự phòng phổ biến của gRPC, HTTP **429/502/503/504 có thể cùng được suy thành `UNAVAILABLE`**, chứ không nhất thiết thành ba gRPC status khác nhau.
- HTTP `502` trong một gateway thường có thể trở thành `UNAVAILABLE`, `UNKNOWN` hoặc lỗi transport theo stack/policy. Không suy chỉ từ `grpc-status: 14` rằng client đã thấy HTTP 503.

Vì vậy **ghi cả** HTTP status, `grpc-status`, headers/trailers, peer, method RPC, request/deadline, proxy response details và log backend. Nếu chỉ có gRPC SDK exception, chưa thể xác định tầng nào sinh lỗi.

### 7.2. gRPC retries, deadline và idempotency

gRPC client có thể retry các failure được cấu hình cho phép, nhưng **không phải mọi RPC an toàn để retry**. Đặc biệt các RPC ghi/mutation có thể đã được server thực thi trước khi client mất phản hồi. Các yếu tố cần thu:

- Deadline phía client, propagated deadline ở gateway/service mesh nếu có.
- Số lần attempt, mã gRPC của từng attempt, backoff/jitter và hedge policy nếu triển khai.
- Method RPC, khả năng idempotent, retry budget và rate-limit policy.
- Tỷ lệ `UNAVAILABLE`/`DEADLINE_EXCEEDED` cuối cùng so với số lượng attempts thực.

Một request có thể trải qua **hai lần `UNAVAILABLE` và một lần `OK`**; metrics backend đếm ba attempts còn client chỉ thấy một RPC thành công. Nếu không đối chiếu retry, rất dễ nhầm nguyên nhân của lượng request tăng.

### 7.3. Thử bằng `grpcurl` khi được phép

Nếu server triển khai **gRPC Health Checking Protocol** và cho phép gọi health RPC, có thể thử read-only:

```bash
# Chỉ khi endpoint hỗ trợ server reflection hoặc có descriptor/proto tương ứng.
grpcurl -vv -d '{"service":""}' \
  api.example.test:443 grpc.health.v1.Health/Check
```

Lệnh là mẫu từ môi trường lab; `api.example.test` là tên ví dụ, không phải endpoint Internet. `grpcurl` có thể cần `-proto`/`-protoset` khi reflection bị tắt, cần CA hợp lệ cho TLS và credentials tùy cấu hình. Lỗi reflection **không** chứng minh RPC không khỏe. Không dùng `-plaintext` hoặc `-insecure` trên production để né TLS trust.

Một health check `SERVING` không chứng minh mọi RPC method/backend/dependency hoạt động. Nếu ứng dụng gặp lỗi tại method cụ thể, nên dùng **một RPC đọc an toàn** do owner phê duyệt, ghi deadline/metadata và request ID theo quy trình. Không bắn RPC mutation chỉ để tái hiện lỗi.

### 7.4. gRPC qua proxy/ingress có thể lỗi riêng

- HTTP/2 bị terminate hoặc downgrade không tương thích.
- Proxy timeout tính theo stream/idle khác deadline RPC.
- Upstream h2c/TLS/ALPN/mTLS cấu hình sai.
- Response thiếu `grpc-status` trailers, intermediary tạo HTTP error page thay vì gRPC response.
- Message size/flow control/stream reset gây lỗi mặc dù TCP/TLS vẫn nối được.
- Service mesh route gRPC method/authority sai hoặc backend không có healthy endpoint.

Khi debug gRPC, lấy **method** dạng `package.Service/Method`, `:authority`, TLS SNI, content type, HTTP/2 code, gRPC code/trailers và source/destination của từng hop, không dùng thành công của một `curl GET /` để loại trừ vấn đề RPC.

## 8. Quy trình thực hành: từ client tới upstream

### Bước 1 — Xác minh phản hồi ở client

Trên Linux/macOS với `curl` hỗ trợ HTTP/2, dùng một endpoint **đọc an toàn** được phép. Mẫu:

```bash
date --iso-8601=seconds
curl --http2 -sS --connect-timeout 5 --max-time 20 \
  -D - -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} dns_s=%{time_namelookup} tcp_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

`curl -V` cho biết build có HTTP/2 không; `--http2` thường yêu cầu/tương tác theo ALPN khi dùng HTTPS, phải xem **HTTP version thực** nếu cần so protocol. `-D -` in response headers, **có thể chứa Set-Cookie hoặc thông tin riêng tư**, nên chỉ lưu bản đã lọc. `http=000` khi không nhận HTTP response **không phải** HTTP status do server trả. Time fields là **thời gian tích lũy từ đầu phép thử** cho từng mốc, không tự cộng chúng để ra latency tổng.

Windows PowerShell có thể sử dụng `curl.exe` thực thay vì alias trên một số phiên bản cũ:

```powershell
Get-Date -Format o
curl.exe --connect-timeout 5 --max-time 20 -v https://api.example.test/health
```

`-v` có thể in thông tin auth/header nhạy cảm; cần loại bỏ trước khi chia sẻ.

### Bước 2 — Ghi response headers hữu ích

Các trường có thể hỗ trợ truy vết:

| Header/trường | Công dụng | Giới hạn |
| --- | --- | --- |
| `date` | Mốc server/edge nhận hoặc sinh response. | Đồng hồ có thể lệch, hop có thể thay đổi header. |
| `x-request-id` hoặc correlation ID riêng | Ghép request qua tầng gateway/backend. | Không phải mọi hop giữ nguyên ID, có thể do client cung cấp và bị ghi đè. |
| `traceparent` | Liên kết distributed trace theo chuẩn khi hệ thống hỗ trợ. | Sampling có thể làm thiếu span; không tự đảm bảo mọi hop được instrument. |
| `retry-after` | Gợi ý thời gian chờ khi rate-limit/unavailable. | Có thể không có, không bảo đảm retry an toàn hay thành công. |
| `server`, `via`, `x-cache` | Manh mối có CDN/proxy/cache trên đường. | Có thể bị loại, thay hoặc giả; **không chứng minh nơi sinh lỗi**. |
| Header rate limit do vendor cung cấp | Gợi ý policy/quota. | Chỉ diễn giải khi biết ngữ nghĩa và phạm vi của nhà cung cấp. |

Không mặc định `Server: nginx` nghĩa nginx là **nguồn gốc** của mã 503: nó có thể chỉ là tầng chuyển tiếp. Tương tự thiếu `Via` không chứng minh không có proxy.

### Bước 3 — Xác minh route và IP thực nếu có nghi vấn hạ tầng

```bash
ip -br addr
ip route get 203.0.113.20
getent ahosts api.example.test
```

Địa chỉ `203.0.113.20` là ví dụ. Ghi IP client thực kết nối vì load balancing/CDN có thể trả IP khác nhau. `ip route get` dự đoán interface/source cho IP cụ thể nhưng **không chứng minh** lưu lượng của proxy/process đi cùng route, đặc biệt khi có VPN, network namespace, policy routing hoặc outbound proxy.

Nếu cần giữ hostname/SNI nhưng thử một IP backend công khai của ingress đã được phép:

```bash
curl --resolve api.example.test:443:203.0.113.20 \
  --connect-timeout 5 --max-time 20 -sS -o /dev/null \
  -w 'remote=%{remote_ip} http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
```

`--resolve` **bỏ qua lựa chọn IP của DNS trong request thử**, nên thành công không chứng minh DNS hoạt động đúng. Nếu có HTTP proxy, phép thử có thể vẫn đi qua proxy; cần ghi rõ điểm đo thực. Không thử trực tiếp IP riêng của backend nếu không được phép vượt gateway/WAF hoặc thay đổi đường bảo mật.

### Bước 4 — Lần theo request ID qua từng hop

Bắt đầu với **một request lỗi cụ thể**:

```text
req-4e12
  client     : HTTP 504, t = 09:40:15
  edge       : status=504, origin_status chưa hoàn tất, total=15.0s
  gateway    : request nhận lúc 09:40:00.02, chưa kết thúc lúc edge trả 504
  backend    : xử lý xong lúc 09:40:19.50, status=200
```

Đây là **log giả định**, dùng để minh họa tương quan. Ghép `req-4e12` nếu hệ thống propagate ID. Nếu ID thay đổi qua proxy, cần dùng trace ID, upstream span/link, client-generated diagnostic ID được chấp thuận, source/port/timestamp hoặc access-log mapping; không tự tạo khẳng định “không có request” chỉ vì tìm sai ID.

Từ trace, đánh dấu từng span:

- `client_send`, `edge_received`, `gateway_received`, `upstream_connect`, `backend_start/end`, `edge_response`, `client_received`.
- Trạng thái mỗi hop: **nhận**, **forward**, **tạo response**, **hủy/cancel** hay **retry**.
- Timeouts: downstream idle, route/request deadline, upstream connect/read, per-try và gRPC deadline.
- Số lần upstream attempts và endpoint được chọn ở mỗi attempt.

Nếu không có distributed tracing, dùng access log và metrics cùng time window. Thiếu trace do sampling **không chứng minh request không tới**.

### Bước 5 — Đọc log của ingress/gateway theo công nghệ thực tế

**Nginx/ingress có logging thích hợp** có thể ghi những trường như `$status`, `$request_time`, `$upstream_status`, `$upstream_addr`, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, `$request_id`. Phải kiểm tra chúng **có thực sự được cấu hình log không**; thiếu một trường không đồng nghĩa bằng 0.

Ví dụ định dạng log minh họa:

```text
time=09:40:15 request_id=req-504a
downstream_status=504 upstream_addr=10.50.2.11:8080
upstream_status=504 request_time=15.002 upstream_time=15.000
error="upstream timed out while reading response header"
```

`upstream_status` hoặc `upstream_time` trong proxy thực có thể bao gồm nhiều attempts hoặc thể hiện khác nhau; không đọc một chuỗi giá trị ngăn dấu phẩy như chỉ một backend. Quan trọng hơn là **message lỗi, điểm chờ và trạng thái từng attempt**.

**Envoy/service mesh** thường có thông tin `response_code_details`, `response_flags`, `upstream_cluster`, `upstream_host`, retry attempts và histograms. Tên flags/counters thay theo phiên bản, nên đọc tài liệu và cấu hình thực; các gợi ý như *no healthy upstream*, *upstream reset*, *upstream request timeout* hỗ trợ phân loại, không thay thế packet/application logs.

**CDN/WAF** có ray/request ID, action/rule ID, origin status, origin latency, cache hit/miss và thiết lập timeout. Không mặc định code client thấy cũng là code origin. Cần biết cache có trả một response cũ, WAF tạo một phản hồi mới hay CDN tự sinh do origin unreachable.

### Bước 6 — Chuyển từ proxy sang backend/dependency

Sau khi biết upstream host/cluster:

1. Xác minh service discovery và endpoint có tồn tại/healthy tại thời điểm lỗi.
2. Đối chiếu backend access log cùng request ID, HTTP method/path, request start/end và status **thực**.
3. Xem queue/CPU/memory/worker, connection pool và dependency latency cho 503/504.
4. Xem listener, TCP reset, TLS/SNI và proxy protocol cho 502.
5. Kiểm tra **chiều trả về**, NAT/ACL/route khi upstream connect timeout; tránh khẳng định app không nhận request từ capture một phía.
6. Nếu lỗi chỉ ở một pod/region/version, so cùng route từ các endpoint khác nhau và lịch rollout.

Chỉ chạy test có kiểm soát, không bắn tải hoặc restart cả service để “xác nhận” một giả thuyết.

## 9. Phân biệt HTTP error với DNS, TCP, TLS và QUIC

Một lỗi mạng ở tầng thấp có thể được **biến thành HTTP 502/503/504 ở gateway**, nhưng phía client gateway vẫn nhận được mã HTTP. Ngược lại, nếu lỗi thấp xảy ra ngay trên client → gateway, client có thể không có HTTP status.

| Quan sát của client | Điều đang được xác nhận | Nhánh kiểm tra |
| --- | --- | --- |
| DNS lookup fail, không có remote IP | Chưa chọn được IP đích cho flow đó. | DNS/stub resolver/view/DoH. |
| TCP connect timeout, `http_code=000` | Client chưa thiết lập TCP đúng hạn. | Route, ACL, NAT, listener, mất gói đi/về. |
| TLS certificate verify failed | TCP có thể đã kết nối; client từ chối TLS identity/trust. | SNI, SAN, chain, trust store, proxy/TLS interception. |
| HTTP 429 từ CDN | Có HTTP response từ edge; quota/policy cần kiểm tra. | Rate-limit decision, source identity và retry. |
| HTTP 502 từ ingress | Client → ingress có phản hồi HTTP; upstream có thể gặp connect/TLS/protocol failure. | Ingress logs, upstream endpoint và network path của ingress. |
| HTTP 503 từ gateway | Gateway không thể/không muốn phục vụ, có thể không có healthy endpoints. | Health/discovery/circuit breaker hoặc upstream HTTP 503. |
| HTTP 504 từ edge | Edge hết thời gian chờ upstream trong lần đó. | Deadline từng hop, backend latency, response timing. |
| HTTP/3 không bắt tay QUIC trên UDP/443 | Chưa có HTTP response; không gán 502/504 nếu không thấy mã. | QUIC listener/handshake, UDP firewall/NAT, MTU, proxy. |
| HTTP/2 `:status 200`, gRPC `grpc-status 14` | HTTP transport có response nhưng RPC thất bại. | gRPC method/metadata/trailers, deadline/upstream gRPC. |

Đây là bảng **định hướng**, không phải một hệ thống suy luận tự động: có retry, proxy và fallback protocol khiến client log tóm lược khác với từng attempt. Cần phân tích theo **một request cụ thể**.

## 10. Timeout, retry và circuit breaker có thể làm triệu chứng nặng hơn

### 10.1. Ngân sách thời gian của request

Giả sử client cho phép 12 giây, edge 10 giây, gateway 15 giây, backend 25 giây. Lớp đặt deadline **ngắn hơn** thường là nơi giới hạn trải nghiệm người dùng, dù backend hoàn thành sau đó.

```text
Client deadline:       |----------- 12 s -----------|
Edge timeout:         |--------- 10 s ---------|
Gateway timeout:      |-------------- 15 s --------------|
Backend xử lý:        |---------------------- 20 s ----------------------|
```

Ở ví dụ này client có thể nhận **504 do edge lúc khoảng 10 giây**, chứ không đợi tới deadline 12 giây. Nếu client cancel trước, có thể không có HTTP response ở phía client và tầng proxy ghi cancellation. Thời gian không tính theo một quy tắc cộng đơn giản; mỗi tầng có thời điểm bắt đầu/đích của deadline riêng.

### 10.2. Retry amplification

```text
Một request người dùng
    |
    +-- client retry tối đa 3 attempts
             |
             +-- gateway lại retry tối đa 2 attempts/attempt
                        |
                        +-- backend có thể thấy tới 6 upstream attempts
```

Số attempt thực phụ thuộc lỗi, cấu hình và thời điểm; hình trên chỉ minh họa khả năng khuếch đại, **không phải đảm bảo luôn có 6 request**. Khi có 503/504 ở một backend chậm, retry đồng loạt có thể làm backend quá tải nặng hơn rồi sinh thêm 429/503.

Trước khi thay retry:

- Xác định **mã HTTP/gRPC được phép retry**, idempotency, client timeout và yêu cầu nghiệp vụ.
- Kiểm tra `Retry-After`, exponential backoff, jitter, retry budget và circuit breaker.
- Với POST/RPC ghi, tránh retry mù khi server có thể đã xử lý nhưng response bị mất. Dùng idempotency key hoặc cơ chế dedup do dịch vụ hỗ trợ.
- Giới hạn số retries ở **toàn chuỗi client/gateway/mesh**, không chỉ một tầng.

### 10.3. Circuit breaker không đồng nghĩa backend chết

Một gateway có thể trả 503 khi circuit breaker đang mở do số kết nối/requests đang active vượt ngưỡng hoặc tỉ lệ lỗi tăng. Backend vẫn có thể trả health 200 khi kiểm tra trực tiếp. Cần xem circuit state, bộ đếm threshold, retry load, thời điểm và cluster, không bỏ qua breaker để ép lưu lượng xuống backend đang chịu tải.

## 11. Ví dụ phân tích A — 429 chỉ xuất hiện ở edge

**Triệu chứng:** nhóm mobile client báo request `GET /v1/catalog` thỉnh thoảng trả `429`; API backend có CPU bình thường. Người trực muốn tăng replicas.

**Dữ liệu minh họa:**

```text
2026-12-08T09:31:01+07:00
client: HTTP/2 429; Retry-After: 30; request_id=req-4e12
edge: action=throttle; rule=tenant-burst; upstream_attempts=0
origin: không ghi request tương ứng trong sampled log
client SDK: 5 retries cho một yêu cầu người dùng, không có jitter
```

**Phân tích đúng:**

1. Edge decision log chỉ ra **edge sinh 429** theo tenant policy ở attempt này; `upstream_attempts=0` củng cố bằng chứng request không được forward.
2. Backend CPU bình thường không phủ nhận 429; quota có thể độc lập năng lực backend.
3. Retry thiếu jitter có thể tạo burst đồng bộ, làm tăng lượng 429.
4. Cần so quota/key, tổng request per tenant và logic retry; **tăng replicas không nhất thiết làm 429 giảm**.

**Phép thử tiếp:** từ một client được phép, kiểm tra request rate thực, chính sách edge và hành vi sau `Retry-After`. Không tự tăng quota, bỏ WAF hoặc phát nhiều request để “stress thử”.

## 12. Ví dụ phân tích B — 502 do TLS gateway → backend

**Triệu chứng:** client thấy `HTTP 502` từ gateway; TLS client → gateway xác thực thành công. Gateway log ghi upstream TLS verification failure tới một backend sau đợt đổi certificate.

**Dữ liệu minh họa:**

```text
client -> gateway : TLS OK; HTTP/2 502; id=req-502b
gateway -> backend : TCP connect OK, TLS handshake/verify FAILED
upstream host      : 10.50.2.11:8443
upstream SNI       : backend.internal.example.test
gateway CA bundle  : chưa có intermediate/root phù hợp hoặc sai chain
```

**Diễn giải:** client không hỏng trust store cho gateway. Sự cố liên quan **chặng TLS gateway → backend**; cần xác minh chi tiết certificate chain/SNI/trust của **gateway**, không tắt TLS verify để “sửa” 502.

**Phép kiểm chứng:** đọc mã lỗi TLS thực, so CA bundle của gateway, chain backend và endpoint khác, kiểm tra cert rotation. Sau thay đổi được phê duyệt, test request từ chính gateway/luồng bị ảnh hưởng và cả chặng client.

## 13. Ví dụ phân tích C — 503 do không có endpoint khỏe

**Triệu chứng:** một route mới `/v2/orders` trả `503` ngay sau rollout. Backend pods phần lớn báo `Running` nhưng ingress log cho biết `no healthy upstream`.

**Dữ liệu minh họa:**

```text
client: status 503, latency 8 ms
ingress: route=/v2/orders cluster=orders-v2
         healthy_endpoints=0, upstream_attempts=0
service: endpoint selector trỏ nhãn phiên bản mới
pods: Running nhưng readiness chưa đạt / selector chưa khớp
```

**Kết luận hợp lệ:** ingress tạo 503 do không có endpoint đủ điều kiện phục vụ tại thời điểm đó. Bước tiếp là kiểm tra readiness, endpoint discovery, service selector, rollout và circuit policy. Không quy lỗi cho DB nếu request chưa tới pod.

**Giới hạn:** log `no healthy upstream` là bằng chứng về nhận định **của ingress**, vẫn cần tìm nguyên nhân vì sao pool rỗng; có thể là health configuration, route, cluster discovery hoặc hạ tầng chứ không phải số pod bằng 0.

## 14. Ví dụ phân tích D — 504 do edge chờ ngắn hơn backend

**Triệu chứng:** báo cáo giao dịch `GET /v1/report/summary` đôi khi trả 504 sau khoảng 15 giây, trong khi backend access log thấy status 200 sau khoảng 19 giây.

**Dữ liệu minh họa:**

| Tầng | Mốc thời gian | Trạng thái |
| --- | --- | --- |
| Client | 09:40:00 gửi request | Chờ kết quả. |
| Edge | 09:40:00 nhận | Chờ origin; timeout configured 15 s. |
| Gateway | 09:40:00.02 forward | Upstream connect thành công. |
| Backend | 09:40:00.04 bắt đầu | Query/report mất khoảng 19 s. |
| Edge | 09:40:15 | Sinh HTTP 504 gửi client. |
| Backend | 09:40:19.50 | Tạo 200 nhưng đã quá deadline edge. |

**Kết luận hợp lệ:** mã 504 phía client do **edge timeout trước khi backend trả lời**. Việc backend có 200 không phủ nhận 504, vì **thời điểm khác nhau**. Cần ưu tiên giảm latency backend hoặc thay thiết kế tác vụ bất đồng bộ nếu phù hợp; chỉ chỉnh deadline sau khi đánh giá SLO, khả năng giữ kết nối và các tầng timeout liên quan.

**Phép thử đối chứng:** cùng request nhẹ, cùng nguồn/tầng, kiểm tra p95/p99 latency và trace; không dùng một backend 200 muộn để tuyên bố user request thành công.

## 15. Mẫu biên bản điều tra HTTP và gRPC

Dưới đây là **dữ liệu giả định** để minh họa cách bàn giao. Không coi những địa chỉ hoặc số liệu này là đo từ hệ thống thật.

```yaml
incident_id: NET-HTTP-20261208-004
title: "Phân biệt HTTP 429/502/503/504 theo tầng phát sinh"
status: "investigating"
impact: "Một nhóm client ở VPN A gặp HTTP 504 ngắt quãng"
window:
  start: "2026-12-08T09:40:00+07:00"
  end: "2026-12-08T09:41:00+07:00"
  clock_sync: "đang xác minh giữa edge và backend"
request:
  source: "client-vpn-07"
  method: "GET"
  url: "https://api.example.test/v1/report/summary"
  remote_ip: "203.0.113.20"
  http_version: "2"
  request_id: "req-504a"
  trace_id: "đã ghi riêng trong hệ thống tracing"
  auth_data: "không lưu token/cookie"
client_result:
  http_status: 504
  exit_code: 0
  total_time_seconds: 15.01
  tls_client_to_edge: "OK"
edge:
  status: 504
  source_of_status: "edge generated"
  configured_origin_timeout_seconds: 15
  response_time_seconds: 15.00
  rule_or_cache_status: "origin fetch; không phải WAF throttle"
gateway:
  received_request: true
  selected_upstream: "report-svc"
  upstream_connect: "OK"
  attempts: 1
  log_result: "chưa xác minh trạng thái khi client đã ngắt"
backend:
  received_request: true
  response_status: 200
  processing_time_seconds: 19.5
  response_completed_after_edge_timeout: true
grpc:
  applicable: false
  grpc_status: null
observed:
  - "Client có HTTP 504 do edge phát sinh"
  - "Backend có ghi HTTP 200 sau mốc edge timeout"
hypothesis:
  - "Backend xử lý lâu hơn ngân sách origin timeout của edge"
not_proven:
  - "Chưa xác định DB/query nào tạo tail latency"
  - "Chưa xác định các attempt khác có retry ở các tầng không"
next_actions:
  - "Thu trace và breakdown backend latency theo request ID"
  - "Đối chiếu timeout policy của edge/gateway/client"
  - "Kiểm tra cùng nguồn và cùng endpoint sau thay đổi được phê duyệt"
changes_made: "Không tăng timeout, retry hoặc quota"
owner: "đội API gateway phối hợp đội backend và SRE"
```

Với một **RPC gRPC**, thay phần `grpc` bằng method, deadline, authority, HTTP status, `grpc-status`, trailer metadata đã lọc, attempt count và upstream status. Nếu flow qua CDN/WAF/service mesh, thêm log từng hop; nếu không có một log nào, ghi rõ **chưa xác minh** chứ không tự suy ra tầng ấy không tham gia.

## 16. Bài tập thực hành và đáp án định hướng

### Bài A — 429 nhưng backend không quá tải

**Đề bài:** Client nhận 429 từ CDN với `Retry-After: 60`; origin CPU chỉ 20%. Edge log có rate-limit decision theo tenant, `upstream_attempts=0`. Có nên thêm pod backend?

**Đáp án:** Chưa có bằng chứng thêm pod giúp. 429 được edge tạo trước origin; cần kiểm tra quota, tenant key, lưu lượng thực, retry storm và policy rollout. Tôn trọng `Retry-After` và retry budget; đừng vượt rate limit trong production.

### Bài B — 502 khi backend certificate rotate

**Đề bài:** Browser TLS tới API gateway thành công nhưng nhận HTTP 502. Gateway log cho thấy TLS handshake tới backend báo certificate verification failed.

**Đáp án:** Kiểm tra chặng **gateway → backend**, SNI, hostname/SAN, chain và trust store của gateway. Không thêm CA vào browser của người dùng và không bật chế độ bỏ kiểm tra chứng thư để né 502.

### Bài C — 503 ngay sau deploy

**Đề bài:** Ingress ghi `503 no healthy upstream`, backend log không có request tương ứng, pods `Running` nhưng readiness fail.

**Đáp án:** Ingress có thể tự phát 503 vì không có endpoint hợp lệ. Kiểm tra readiness, service selector, endpoint discovery, health check và rollout; trạng thái `Running` chưa đủ chứng minh pod đủ điều kiện nhận request.

### Bài D — 504 nhưng backend 200

**Đề bài:** Edge trả 504 sau 15 s; backend ghi HTTP 200 sau 19 s trên cùng request ID. Người trực nói “backend đã thành công nên 504 là lỗi giả”.

**Đáp án:** Không đúng. User nhận 504 vì edge hết hạn trước backend. Cần so timeline và timeout các tầng, giảm thời gian xử lý hoặc điều chỉnh thiết kế theo SLO. Backend 200 muộn không chuyển thành HTTP 200 tại client.

### Bài E — gRPC status 14 cùng HTTP 200

**Đề bài:** Client gRPC thấy `grpc-status: 14` nhưng HTTP/2 `:status` là 200. Dashboard HTTP 5xx bằng 0 nên nhóm trực kết luận không có lỗi.

**Đáp án:** `grpc-status: 14` là `UNAVAILABLE`, RPC thất bại dù HTTP transport có response. Phải ghi metrics gRPC status, method, deadline, upstream attempts, log gateway và backend; HTTP status không phản ánh đầy đủ kết quả RPC.

### Bài F — HTTP 429 bị SDK gRPC báo UNAVAILABLE

**Đề bài:** Proxy trả HTTP 429 **không có gRPC trailers** cho một RPC; client SDK báo `UNAVAILABLE` thay vì `RESOURCE_EXHAUSTED`.

**Đáp án:** Có thể đúng theo ánh xạ dự phòng HTTP → gRPC của một số thư viện. Đừng suy rằng 429 “đã biến mất”; thu HTTP status ở proxy, `grpc-status` nếu có, rule rate limiter và log SDK. Phân biệt với gateway JSON transcoding gRPC `RESOURCE_EXHAUSTED` → HTTP 429.

### Bài G — Retry storm làm 429 và 503 tăng

**Đề bài:** Sau một khoảng backend chậm, client retry 3 lần, mesh retry 2 lần mỗi attempt, lưu lượng backend tăng mạnh và quota 429 xuất hiện; một đồng nghiệp đề nghị tăng retry lên 10.

**Đáp án:** Cần đánh giá amplification, idempotency, per-layer retry budget, backoff/jitter, circuit breaker và root cause latency. Tăng retry có thể nhân tải, làm thêm 429/503/504. Chỉ điều chỉnh khi có phép đo, owner và rollback.

### Bài H — Client timeout nhưng ingress log ghi 504 muộn

**Đề bài:** Client SDK hết hạn sau 5 s và báo timeout, ingress có upstream timeout 30 s rồi ghi 504. Người trực nói client đã nhận HTTP 504.

**Đáp án:** Chưa chắc. Client có thể đã cancel/ngắt trước khi ingress tạo status; phải xem client wire/log và thời gian downstream disconnect. Phân biệt mã HTTP trong log ingress với mã **thực được client nhận**.

## 17. Checklist điều tra tại hiện trường

1. **Mã nào thực sự tới client?** HTTP status hay chỉ là ngoại lệ DNS/TCP/TLS/timeout của SDK?
2. **Đúng flow chưa?** Client source, FQDN, remote IP, method/path, HTTP version hoặc gRPC method/authority, timestamp?
3. **Request ID/tracing đầy đủ chưa?** Có mapping qua CDN, gateway, ingress, mesh, backend và các retry?
4. **Tầng nào sinh mã và tầng nào chỉ chuyển tiếp?** Có log nguồn `response_code_details` hoặc decision policy không?
5. **429:** rate-limit key, quota/burst/concurrency, rule ID, Retry-After, client retry được xác minh chưa?
6. **502:** upstream connect/TLS/protocol/response parsing, backend IP:port/SNI và error log đã kiểm tra chưa?
7. **503:** no healthy endpoint, health/readiness, circuit breaker, maintenance hoặc application-generated đã phân biệt chưa?
8. **504:** deadline tầng nào, connect/read/overall timeout, backend start/end và client cancel đã xác định chưa?
9. **gRPC:** có đọc `grpc-status` trong trailers, status HTTP, deadline, retries và error mapping không?
10. **Tác động retry:** số attempts end-to-end, idempotency, retry budget, backoff/jitter và khả năng tạo tải thêm?
11. **Log có đáng tin?** Timezone/clock sync, sampling, header bị thay, proxy NAT, tracing span bị thiếu đã ghi chưa?
12. **An toàn vận hành:** phép thử read-only, không lộ credentials, không gây load lớn hoặc thay policy khi chưa được duyệt?
13. **Trước khi sửa:** có owner, giả thuyết, bằng chứng, một biến thay đổi, baseline, SLO, rollback và phép đo sau thay đổi?
14. **Sau khắc phục:** đã xác minh chính request/nguồn bị ảnh hưởng, HTTP/gRPC thành công và không có tác động phụ ở route khác chưa?

## Ghi nhớ

**HTTP 429, 502, 503 và 504 mô tả kết quả phản hồi, không tự xác định thiết bị tạo lỗi.** Với 429, tìm tầng giới hạn tần suất và danh tính quota; với 502, xem gateway nhận được gì từ upstream; với 503, phân biệt service chủ động từ chối với không có endpoint đủ điều kiện; với 504, xác định **deadline của tầng nào hết trước**. Khi dùng gRPC, phải xem thêm `grpc-status` và trailers, không chỉ HTTP status. Để khoanh vùng đáng tin, lấy **một request cụ thể**, ghép thời gian, IDs, log, endpoint, attempts và trace qua từng hop. Chỉ thay timeout, retry, quota, routing hoặc backend sau khi có bằng chứng, giới hạn tác động và khả năng kiểm chứng/rollback.
