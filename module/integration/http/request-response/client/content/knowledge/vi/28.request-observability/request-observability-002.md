# Tách thời gian DNS, connect, TLS, chờ pool và nhận body

## 1. Vì sao không thể chỉ nhìn một con số “HTTP request mất 2 giây”?

Trong chương **Quan sát lời gọi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chúng ta thiết kế HTTP client đáng tin cậy cho ứng dụng tích hợp dịch vụ: từ URI, headers, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.

Một hệ thống gọi Catalog API và thấy:

~~~text
GET https://catalog.partner.example/v1/items/SKU-17
HTTP 200
elapsed = 2,430 ms
~~~

Con số 2.430 ms **chưa cho biết nguyên nhân**. Có thể DNS chậm, chưa kết nối được, TLS negotiation tốn thời gian, phải xếp hàng chờ connection pool, origin xử lý lâu, hoặc response body tải xuống quá chậm. Nếu chỉ tăng `readTimeout` hoặc `connectTimeout` lên 10 giây, chúng ta có thể che giấu vấn đề thay vì giải quyết.

Ví dụ hai calls đều mất khoảng 2,4 giây:

| Call | DNS | TCP connect | TLS | Pool wait | Gửi + chờ headers | Đọc body | Ý nghĩa |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| A: tạo kết nối mới | 900 ms | 600 ms | 400 ms | 0 ms | 300 ms | 200 ms | Nghi DNS/network/TLS |
| B: tái dùng connection | 0 ms | 0 ms | 0 ms | 1.500 ms | 600 ms | 300 ms | Nghi pool bị bão hòa |

*Bảng là số liệu minh họa, với các khoảng được xây dựng tuần tự và không chồng lấp.* Trong vận hành thật, phải biết từng metric đo **mốc nào** và có chồng lên metric khác hay không trước khi cộng.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ timeline của một outbound HTTP exchange từ lúc application yêu cầu gửi đến lúc body được tiêu thụ.
2. Phân biệt DNS, chờ pool, TCP connect, TLS handshake, request upload, TTFB/headers và body download.
3. Hiểu vì sao kết nối keep-alive/HTTP/2, DNS cache, proxy và redirects làm thay đổi timeline.
4. Phân biệt thời gian ở application layer, HTTP transport và upstream server; không gán phần chưa đo thành “server latency”.
5. Dùng JDK `HttpClient` để đo header-ready và body-read duration một cách trung thực, kèm hạn chế đo phase.
6. Kích hoạt và đọc metrics theo giai đoạn của Reactor Netty khi dùng Spring `WebClient`.
7. Hiểu những gì Spring `RestClient`, Micrometer Observation và Apache HttpClient 5 có hoặc không tự cung cấp.
8. Thiết kế histogram, trace spans/events, sampling, labels thấp cardinality và phân loại lỗi.
9. Kiểm thử DNS delay, pool starvation, TLS failure, slow headers, slow body và cancellation với local test setup.
10. Ra quyết định tăng pool, giảm fan-out, chỉnh deadline hoặc sửa upstream dựa trên dấu hiệu được đo.

### 1.2. Thuật ngữ cần phân biệt

- **Logical operation**: một thao tác nghiệp vụ như `getCatalogPage()`; có thể gồm nhiều outbound calls hoặc retries.
- **HTTP attempt/exchange**: một lần thực sự gửi request qua transport; có thể dùng kết nối đã tồn tại.
- **Pool acquire**: lấy quyền sử dụng connection hoặc stream cho exchange.
- **DNS resolution**: biến hostname thành địa chỉ để kết nối; có thể lấy từ cache.
- **TCP connect**: bắt tay TCP hoặc kết nối transport tương ứng; không đồng nghĩa toàn bộ TLS setup.
- **TLS handshake**: thỏa thuận bảo mật và xác thực endpoint qua TLS.
- **TTFB (time to first byte)**: thời gian tới byte đầu tiên của response theo điểm quan sát đã định nghĩa.
- **Headers-ready**: thời điểm client library đã đọc/parse xong response headers.
- **Body read/receive**: thời gian tiêu thụ response body; có thể bao gồm network, buffers, decompression và ứng dụng nếu đo rộng.
- **End-to-end duration**: thời gian caller cảm nhận cho toàn bộ operation, thường lớn hơn một attempt.

## 2. Timeline cơ bản của HTTP client

Với HTTPS request sử dụng connection **mới**, một mô hình minh họa đơn giản:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Pool as Connection pool
    participant DNS as Resolver
    participant TCP as TCP layer
    participant TLS as TLS layer
    participant Origin as Upstream
    App->>Pool: Request exchange / acquire
    Note over Pool: Wait if no suitable capacity
    Pool->>DNS: Resolve hostname (if needed)
    DNS-->>Pool: Address
    Pool->>TCP: Connect (if new connection)
    TCP-->>Pool: Connected
    Pool->>TLS: TLS handshake (for HTTPS)
    TLS-->>Pool: Secure connection
    App->>Origin: Write request headers/body
    Origin-->>App: First response bytes
    Origin-->>App: Complete response headers
    Origin-->>App: Stream response body
    App-->>App: Decode, validate and close
~~~

Lưu ý: **thứ tự pool acquire và DNS không giống nhau ở mọi implementation**. Có stack resolve hostname trước khi chọn route/pool, stack khác tìm pooled connection trước rồi mới resolve khi cần tạo socket. Sơ đồ là mô hình khái niệm, không phải mô tả một state machine tiêu chuẩn áp cho tất cả JDK/Apache/Netty.

### 2.1. Các mốc cần lưu

~~~text
t0   Application bắt đầu logical call
t1   HTTP exchange được lập lịch/subscribed
t2   Pool wait kết thúc hoặc kết nối bắt đầu được tạo
t3   DNS resolution hoàn tất (nếu thực hiện)
t4   TCP connect hoàn tất (nếu thực hiện)
t5   TLS handshake hoàn tất (nếu thực hiện)
t6   Request headers/body được ghi xong
t7   Response byte đầu tiên được quan sát
t8   Response headers đã parse xong
t9   Response body đến EOF / consumed
t10  Deserialize, validate, business adapter hoàn tất
~~~

**Không khẳng định mọi mốc đều có trên mọi request.** Trên keep-alive connection, có thể không có t3/t4/t5 mới. Trên response lỗi trước headers hoặc cancel trong lúc chờ pool, có thể không có t8/t9. Các callback trong client libraries cũng có thể không bộc lộ tất cả mốc ở cùng mức chính xác.

### 2.2. Định nghĩa các duration

Trong **một exchange theo đường tuần tự** có đủ timestamps:

\[
T_{\text{dns}} = t_{\text{dns-end}} - t_{\text{dns-start}}
\]

\[
T_{\text{tcp}} = t_{\text{connect-end}} - t_{\text{connect-start}}
\]

\[
T_{\text{tls}} = t_{\text{tls-end}} - t_{\text{tls-start}}
\]

\[
T_{\text{pool}} = t_{\text{acquired}} - t_{\text{acquire-start}}
\]

\[
T_{\text{headers}} = t_{\text{headers-ready}} - t_{\text{request-start}}
\]

\[
T_{\text{body}} = t_{\text{body-consumed}} - t_{\text{headers-ready}}
\]

Các đại lượng này **không mặc nhiên cộng được**: `T_headers` có thể đã chứa pool/DNS/TCP/TLS/upload, và `T_pool` có thể chứa connect/TLS nếu library định nghĩa “acquire” là “connection sẵn sàng để dùng”. Chỉ cộng các spans được thiết kế **không chồng lấp** trên cùng một attempt; biểu diễn parent/child khi có overlap.

## 3. Hai đường đi khác nhau: fresh connection và reused connection

### 3.1. Lần đầu gọi hoặc pool không có connection phù hợp

~~~text
Application queue / scheduler
  -> DNS (có thể hit/miss cache)
  -> TCP connect
  -> TLS handshake
  -> write request
  -> wait response headers
  -> consume response body
  -> decode/validate
~~~

Tùy stack, chờ pool/permit có thể xảy ra trước DNS; TCP connect và TLS là **setup** để tạo usable channel, không phải lần nào cũng phát sinh.

### 3.2. Reused connection

~~~text
Application queue / scheduler
  -> acquire existing connection/HTTP2 stream
  -> write request
  -> wait response headers
  -> consume body
  -> decode/validate
~~~

Ở đường reused connection:

- DNS may be **not executed** cho exchange này.
- TCP connect và TLS handshake có thể **không xuất hiện** ở exchange này.
- Thời gian pool wait vẫn có thể cao nếu tất cả connections/streams đang bận.
- Latency có thể bị ảnh hưởng bởi network RTT/packet loss dù không có connect/TLS mới.
- Connection được tái sử dụng có thể stale và thất bại, dẫn tới attempt mới hoặc re-connect tùy library/policy.

Không gán `dns_ms=0` cho một call nếu không có bằng chứng DNS đã được **bỏ qua**. Với instrumentation không hỗ trợ, báo `not_observed`; khi có reuse marker đáng tin, có thể báo `skipped_reused_connection`.

### 3.3. Connection reuse khác HTTP response cache

Reuse socket/TLS connection không có nghĩa trả cached HTTP body. Ngược lại, một response cache hit có thể không thực hiện network call nào. Hãy phân biệt:

| Đường đi | Có network request? | DNS/TCP/TLS mới? | Body nguồn nào? |
| --- | --- | --- | --- |
| Fresh HTTPS connection | Có | Có thể có cả ba | Origin |
| Keep-alive connection reused | Có | Thường không | Origin |
| HTTP/2 stream mới trên connection cũ | Có | Thường không | Origin |
| Local response cache hit còn fresh | Không | Không | Cache |
| Cache revalidation nhận 304 | Có | Tùy connection | Stored body + 304 metadata |
| Proxy cache hit | Có thể client vẫn gọi proxy | Client→proxy tùy connection | Proxy cache |

Vì thế bảng latency chỉ có `total_ms` mà không có `cache_outcome` và `connection_reuse` rất dễ dẫn tới kết luận sai.

## 4. DNS: đo resolution, hiểu cache và phân biệt nguồn của delay

DNS latency là thời gian resolver cần để chọn/giải quyết hostname thành endpoint address, không phải thời gian request đến server. Nó có thể chịu ảnh hưởng của:

- Cache DNS trong JVM/native resolver/OS.
- DNS server phản hồi chậm, timeout, retries hoặc network packet loss.
- Search domains, IPv4/IPv6 preference, nhiều records và fallback.
- DNS-over-HTTPS hay resolver tùy cấu hình.
- Kubernetes/CoreDNS, service discovery và local stub resolver.
- DNS TTL và client giữ pooled connections tới địa chỉ cũ.
- Proxy: client có thể chỉ resolve hostname của **proxy**, còn proxy resolve origin.

### 4.1. Không đo toàn bộ request rồi gọi tên “DNS time”

Sai:

~~~java
long start = System.nanoTime();
HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
long dnsMs = (System.nanoTime() - start) / 1_000_000;
~~~

Con số này bao gồm nhiều phase, thậm chí body download và decoding. JDK HttpClient public API không cung cấp trực tiếp một breakdown DNS/TCP/TLS/pool cho mỗi `HttpResponse`.

### 4.2. DNS cache và số 0 không đồng nghĩa

Nếu resolver cache đã có địa chỉ, một DNS lookup logic có thể rất nhanh hoặc không xảy ra ở network. Cần phân biệt:

- `dns_attempts_total`: số lần resolver activity được instrument, nếu stack phát dữ liệu.
- `dns_resolution_duration`: thời gian được recorder quan sát, không phải tổng network DNS packets.
- `dns_cache_hit`: chỉ gắn khi resolver thật cung cấp signal; không tự suy từ duration thấp.
- `dns_failure`: NXDOMAIN, timeout hay lỗi resolver khác nhau nếu có khả năng phân loại.
- `dns_phase_absent`: không có DNS phase mới, không phải `0 ms measured`.

### 4.3. DNS không nhất thiết trước pool trong mỗi attempt

Nếu client chọn một existing channel trước khi resolve lại hostname, DNS chỉ xuất hiện khi mở connection mới. Nhưng thay đổi IP ở DNS cũng **không lập tức** làm connection cũ chuyển địa chỉ. Connection TTL, idle eviction và endpoint draining ảnh hưởng đến việc client bắt đầu dùng IP mới.

### 4.4. Cảnh báo đo thủ công InetAddress

Chạy `InetAddress.getAllByName(host)` trước HTTP call rồi xem đó là DNS time của HttpClient là sai về phương pháp: nó có thể làm ấm JVM DNS cache, và HTTP transport có resolver khác hoặc proxy. Nó chỉ là **synthetic probe**, không đại diện request thật nếu không chứng minh được đường resolver trùng nhau.

## 5. Chờ pool: phân biệt pending acquire và tạo connection mới

Connection pooling tái sử dụng sockets/HTTP2 streams để tránh setup quá thường xuyên. Khi request tới mà không có connection/stream phù hợp và không thể tạo thêm theo policy, nó có thể **chờ trong pending queue**.

### 5.1. Những nguyên nhân làm pending tăng

1. Pool maxConnections thấp so với concurrent load.
2. Upstream xử lý chậm, các connections đang giữ bởi requests lâu.
3. Response body chưa được đọc/đóng, socket/stream lease chưa trả về.
4. Download lớn dùng chung pool với JSON calls nhỏ.
5. Retry storms tăng số attempts/queue.
6. HTTP/2 đạt max concurrent streams hoặc bị flow-control.
7. Global bulkhead/connection provider ở trạng thái saturation.
8. Một dependency dùng chung pool với tác vụ nền chạy quá mạnh.

### 5.2. Chờ pool không đồng nghĩa TCP connect chậm

| Quan sát | Giải thích khả dĩ |
| --- | --- |
| Pending connections cao, connect time thấp | Nhu cầu vượt capacity; socket có thể vẫn khỏe |
| Pending gần 0, connect time cao | Không queue nhưng mở socket chậm |
| Pending cao, active connections sát max | Pool saturation/slow downstream |
| Idle connections cao, pending cũng cao | Khả năng route/key/pool partitions khác nhau hoặc instrumentation mismatch |
| P99 pool wait cao sau rollout | Thay connection limits, load pattern hoặc body cleanup |
| Pending streams cao trên HTTP/2 | Tắc stream capacity dù ít TCP connections |

### 5.3. Tối ưu trước khi tăng pool

Không tăng ngay `maxConnections` lên 10.000. Hãy kiểm:

- Body có được consume/release không?
- Có N+1 calls, fan-out hoặc retry amplification không?
- Pool có bị dùng chung giữa calls streaming và API nhanh không?
- Hạn mức upstream concurrent connections/streams là bao nhiêu?
- Rate limiter/bulkhead có cấu hình đúng?
- Upstream service time tăng làm Little's Law tăng số in-flight requests?

Ước lượng theo Little’s Law:

\[
L = \lambda W
\]

Với arrival rate 200 requests/s và thời gian một exchange giữ connection trung bình 0,25 s, cần khoảng 50 concurrent in-flight exchanges ở trạng thái ổn định trước khi xét headroom, bursts, HTTP/2 multiplexing và queueing.

### 5.4. Pool acquire timeout khác connect timeout

`pendingAcquireTimeout` giới hạn chờ lấy capacity từ pool. `connectTimeout` giới hạn lập kết nối mới. Khi request đã xếp hàng 800 ms trong pool rồi mới connect 200 ms, chỉ nhìn connect timeout không giải thích được độ trễ 1 giây.

## 6. TCP connect: đo riêng thời gian thiết lập kênh

Ở kết nối mới, TCP connect trải qua SYN/SYN-ACK/ACK và các yếu tố routing/firewall/load balancer/NAT. Connect time có thể tăng do:

- Packet loss hoặc retransmission.
- IPv6/IPv4 failover, địa chỉ IP không reachable.
- Network security rules hoặc firewall dropping packets.
- Proxy hoặc load balancer gần client bị quá tải.
- Route thay đổi, connection limit phía origin.
- Socket resource exhaustion, ephemeral ports hoặc SYN backlog.
- Process scheduling trước khi callback connect được xử lý.

### 6.1. Không dùng số connect time của tất cả requests

Nếu 95% calls reuse connection, connect timer chỉ có mẫu từ **5% calls mở connection mới**. So p99 connect time với p99 end-to-end trên toàn traffic không cho biết connect chiếm bao nhiêu phần của một request điển hình.

Nên có thêm:

- `connections_opened_total` hoặc tương đương từ stack.
- Tỷ lệ reused/new connection nếu instrument được.
- `tcp_connect_duration` histogram chỉ cho **new connection samples**.
- Connect failures theo dependency/route/address family nếu labels thấp cardinality.
- Connection lifetime, idle/active counts và pool wait.

### 6.2. Proxy, tunnels và địa chỉ kết nối

Với HTTPS qua HTTP CONNECT proxy, TCP client có thể connect **đến proxy**, sau đó tạo tunnel và TLS tới origin. `connect_duration` do socket recorder đo có thể chỉ là client→proxy, không bao gồm tunnel establishment hoặc origin TLS. Trong một số triển khai, SOCKS/forward proxy resolve hostname khác nơi client resolve. Biểu diễn `connect_target=proxy/origin` khi có evidence; không đo proxy connect rồi gán “TCP đến upstream”.

### 6.3. TCP với HTTP/3

HTTP/3 chạy qua QUIC/UDP, **không có TCP handshake** giống HTTP/1.1/H2 trên TCP. Nếu module/transport sau này dùng HTTP/3, phải thay timeline và naming metric theo QUIC/handshake semantics; không bịa `tcp_connect_ms` cho HTTP/3.

## 7. TLS handshake: chỉ khi có bảo mật kết nối mới

Với HTTPS qua TCP, TLS handshake thường diễn ra sau connect, trước khi HTTP application data được gửi (ngoại trừ các cơ chế protocol/version như TLS 1.3 early data có ràng buộc riêng). Handshake có thể liên quan:

- Chọn protocol/cipher suite và ALPN (HTTP/1.1 vs HTTP/2).
- Xác minh certificate chain, trust, hostname, expiry.
- mTLS client certificate trong hệ thống yêu cầu.
- Key exchange và crypto cost.
- OCSP/CRL/revocation checking tùy stack/chính sách.
- TLS session resumption khi có session hợp lệ.
- Proxy tunnel và các thiết lập trung gian.

### 7.1. TLS time không phải toàn bộ HTTPS request time

Một cuộc gọi reused TLS connection có thể gửi hàng trăm HTTP requests mà **không handshake lại**. Nếu TLS timer p95 cao, trước tiên xem tỷ lệ connections mới, rotation, connection churn, TLS resumption và CPU/trust validation.

### 7.2. Đừng “sửa” TLS chậm bằng bỏ verification

Bỏ hostname verification hoặc trust-all manager là lỗ hổng bảo mật. Nếu TLS failures tăng, cần chẩn đoán certificate chain, SNI/ALPN, expiry, clocks, truststore, mTLS credentials và protocol compatibility thay vì vô hiệu hóa bảo vệ.

### 7.3. TLS failure trước HTTP status

Nếu handshake thất bại, **không có HTTP response status** từ origin. Metric/tracing cần `outcome=TLS_FAILURE` hoặc error class tương đương, không tự gán `http.status=500`.

### 7.4. Resumption và certificate rotation

TLS resumption có thể làm handshake nhanh hơn, nhưng cache/session policy phụ thuộc JDK/Netty/provider. Certificate rotation có thể khiến các fresh connections gặp handshake failures trong khi reused connections còn hoạt động; so sánh fresh vs reused samples giúp tìm nguyên nhân.

## 8. Từ request upload đến TTFB, headers-ready và body EOF

Sau khi có usable connection/stream:

~~~text
request write start
  -> request headers sent
  -> request body upload (nếu POST/PUT)
  -> server/proxy receives & processes
  -> first response byte (TTFB)
  -> complete response headers available
  -> response body bytes/stream consumed
  -> JSON parsing/validation/business mapping
~~~

### 8.1. TTFB không luôn tương đương server compute time

TTFB có thể gồm request upload, network RTT, proxy/CDN queues, upstream work, response scheduling và client read/event-loop delays. Nếu đo từ lúc bắt đầu request, TTFB còn có thể bao gồm **pool/DNS/connect/TLS**. Vì vậy phải công bố **start marker** của TTFB.

Ví dụ:

- `ttfb_from_request_start`: tính từ lúc app bắt đầu HTTP exchange tới first response byte.
- `ttfb_after_upload`: tính từ lúc request body được ghi xong tới first response byte.
- `headers_ready_after_send`: thời gian tới khi library trả headers.
  
Các số này không đồng nghĩa. Nhiều APIs chỉ cho phép đo `headers_ready`, không expose time first byte một cách chính xác.

### 8.2. Body bytes khác body processing

`body_receive_time` lý tưởng đo thời gian nhận bytes network. Nhưng client app thường đo từ khi headers sẵn sàng tới lúc đọc EOF, bao gồm:

- Network delivery, TCP/HTTP2 flow control.
- Pooled buffer scheduling và backpressure.
- Decompression nếu library bật gzip.
- Consumer read speed và parsing nếu đọc/parse inline.
- Disk I/O nếu ghi file trong cùng loop.

Vì vậy nhãn `body_consume_duration` trung thực hơn `pure_network_download_ms` khi chưa có transport events độc lập.

### 8.3. Body nhỏ nhưng vẫn chậm

Một JSON 2 KiB vẫn có thể mất 2 giây sau headers do server drip bytes hoặc client event-loop bị block. Ngược lại, body 100 MiB có thể tải nhanh trên mạng nội bộ nhưng JSON parsing/mapping chậm. Bảng dashboard nên có cả bytes, body time, parse time và CPU/resource pressure.

### 8.4. Nếu status 204/304 hoặc HEAD

Response hợp lệ có thể **không mang body**. 304 thuộc cache revalidation, không phải “download lỗi”. 204 cũng không có content. Body duration không phát sinh hoặc rất ngắn; không suy zero body bytes là timeout.

### 8.5. Streaming vô hạn hoặc dài hạn

Server-Sent Events, streaming downloads và long polling không có cùng định nghĩa “completion” với JSON request. Request span kéo dài 30 phút có thể là bình thường. Phải đo setup/headers-ready, byte intervals, idle gaps, time-to-first-event và cancel/EOF riêng, không đưa vào một SLO JSON 300 ms.

## 9. Không cộng trùng timers: parent duration và phase spans

Một lỗi dashboard phổ biến là cộng tất cả timers:

~~~text
http_client_duration         900 ms
dns_resolution_time           50 ms
pool_acquire_time            100 ms
tcp_connect_time              80 ms
tls_handshake_time            70 ms
http_response_time           650 ms
body_consume_time            150 ms
~~~

Rồi kết luận tổng thời gian 2.000 ms. Điều đó sai: HTTP total và response timer có thể đã **bao gồm** một số phase khác.

### 9.1. Trace theo phân cấp

~~~text
Logical operation: getCatalogPage            1020 ms
  └─ outbound attempt                          900 ms
       ├─ pending pool capacity                100 ms
       ├─ new connection creation              200 ms
       │    ├─ DNS resolution                   50 ms
       │    ├─ TCP connect                      80 ms
       │    └─ TLS handshake                    70 ms
       ├─ write request / wait for headers     420 ms
       └─ consume response body                180 ms
  + application mapping/business validation   120 ms
~~~

**Đây là timeline minh họa**, được xây sao cho các intervals có nghĩa rõ. Trong một client implementation, pool acquire có thể bao hàm tạo connection, khi đó connection-creation span phải nằm **bên trong** acquire chứ không được cộng cả hai.

### 9.2. Hợp đồng của mỗi measurement

Trước khi gắn tên timer, cần định nghĩa:

1. Start event và end event cụ thể của thư viện.
2. Đơn vị đo (nanos, milliseconds, seconds).
3. Scope: logical operation, physical HTTP attempt, pool acquire hay new connection.
4. Có bao gồm queue/event-loop scheduling không?
5. Có bao gồm request upload, response body, parse/IO không?
6. Có chồng lấp hoặc bao hàm metric khác không?
7. Có phát sinh khi reuse connection, cache hit, DNS failure hoặc cancellation không?
8. Metric được thu phía client, proxy hay upstream server?
9. Samples lỗi/canceled có được đếm trong histogram không?
10. Labels có bảo vệ dữ liệu và hạn chế cardinality không?

Nếu không có measurement contract, dashboard có nhiều tên metric vẫn có thể dẫn tới chẩn đoán sai.

### 9.3. Duration không tồn tại khác với duration bằng 0

- Một reused connection có thể không có DNS/TCP/TLS phase mới.
- Một attempt lỗi DNS không có HTTP response status/body duration.
- Một request cancel khi chờ pool có thể không có TCP connect sample.
- Một HTTP cache hit ở client có thể không có network attempt.
- Một HTTP2 stream mới thường không làm TLS handshake mới.

Đối với dữ liệu “không quan sát”, dùng `not_observed` hoặc absence theo schema, **không tạo giá trị 0** rồi kéo trung bình xuống.

## 10. JDK HttpClient: những gì public API đo được

JDK `java.net.http.HttpClient` có `send()/sendAsync()`, connect timeout, per-request timeout và nhiều BodyHandlers. Tuy nhiên, public `HttpResponse` **không bộc lộ tự động per-request DNS milliseconds, TCP connect milliseconds, TLS handshake milliseconds hoặc pool-acquire milliseconds**.

### 10.1. BodyHandler ảnh hưởng thời điểm response hoàn tất

| Handler | Response được trả khi nào? | Ý nghĩa timing |
| --- | --- | --- |
| `BodyHandlers.ofString()` | Body đã được nhận và giải mã | Send duration gồm body |
| `BodyHandlers.ofByteArray()` | Body đã được thu vào array | Send duration gồm body |
| `BodyHandlers.ofInputStream()` | Đã đọc đủ headers, body có thể chưa xong | Có thể đo riêng caller body consumption |
| `BodyHandlers.ofFile(...)` | Body subscriber đã ghi file | Send duration gồm file/body processing |
| `BodyHandlers.ofPublisher()` | Có publisher để consume body riêng | Subscriber/caller phải quản lý request/cancel |

JDK Javadoc nói rõ với `ofInputStream()`, response object được trả **sau headers**, không cần chờ toàn bộ body. Cần đọc đến EOF hoặc gọi `close()` để release resources.

### 10.2. Code ví dụ: headers-ready khác body-consumed

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class JdkStageTiming {
    private static final int MAX_BYTES = 256 * 1024;

    public record Result(
            int status,
            long toHeadersNanos,
            long consumeBodyNanos,
            int bytes) {}

    public static Result get(
            HttpClient client, URI fixedTrustedUri)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest
                .newBuilder(fixedTrustedUri)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

        long t0 = System.nanoTime();
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        long tHeaders = System.nanoTime();

        try (InputStream stream = response.body()) {
            byte[] bytes = stream.readNBytes(MAX_BYTES + 1);
            long tBody = System.nanoTime();

            if (bytes.length > MAX_BYTES) {
                throw new IOException(
                        "Response body exceeds bound");
            }

            Result result = new Result(
                    response.statusCode(),
                    tHeaders - t0,
                    tBody - tHeaders,
                    bytes.length);

            // Chỉ minh họa ở local test:
            System.out.println("headers_ms="
                    + TimeUnit.NANOSECONDS.toMillis(
                            result.toHeadersNanos()));
            System.out.println("body_ms="
                    + TimeUnit.NANOSECONDS.toMillis(
                            result.consumeBodyNanos()));

            return result;
        }
    }
}
~~~

### 10.3. Đọc kết quả đúng

- `toHeadersNanos` bao gồm những phase trước headers xuất hiện trên attempt, như pool/DNS/TCP/TLS, request send và wait server/proxy. Nó là **headers-ready latency**, không là precise wire TTFB.
- `consumeBodyNanos` là thời gian caller đọc/tiêu thụ body, có thể gồm network/buffers/processing; không phải pure TCP transfer time.
- Parse JSON sau khi đọc stream cần một timer riêng.
- Nếu `client.send` ném exception trước headers, hãy ghi `elapsed_to_failure` và error kind trong `catch/finally` của production; không tạo HTTP status giả.
- Nếu response body oversized, ghi outcome `BODY_LIMIT_EXCEEDED`, đóng stream.
- Dùng `System.nanoTime()` để đo elapsed, không lấy chênh lệch wall-clock `Instant.now()`.
- Trong histogram giữ độ phân giải đủ cao, đừng làm tròn tất cả submillisecond durations thành 0 ms.

### 10.4. Transport reuse và version note

~~~java
HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkStageTiming.Result timing = JdkStageTiming.get(
        transport,
        URI.create(
                "https://catalog.partner.example/v1/items/SKU-17"));
~~~

Không tạo client mới cho mỗi request. Java 21 có API lifecycle `close/shutdown` cho HttpClient, còn Java 17 khác. Đọc/đóng InputStream đúng; request timeout và connect timeout không thay thế một deadline do application kiểm soát cho những bước sau khi đã nhận response.

### 10.5. Điều không thể suy từ đoạn code

Không có `dns_ms`, `connect_ms`, `tls_ms` và `pool_acquire_ms` đúng cho mỗi request. Không thể suy ra chúng bằng phép trừ `toHeadersNanos - responseTimeout`. Muốn stage metrics, chọn transport có hooks/metrics tương ứng và xác minh chúng trong runtime.

## 11. Spring RestClient: observation toàn exchange khác phase metrics

Spring `RestClient` có thể phát Micrometer Observation như `http.client.requests` khi ObservationRegistry/monitoring backend được cấu hình. Observation này mô tả **client exchange theo framework**, không tự là DNS/TCP/TLS/pool breakdown.

### 11.1. Gắn ObservationRegistry và request factory

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkTransport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkTransport);

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.partner.example")
        .requestFactory(factory)
        .observationRegistry(observationRegistry)
        .build();
~~~

`observationRegistry` do application tạo/inject; cần Micrometer handlers/exporter phù hợp để metrics/traces xuất hiện. Tạo registry không tự bảo đảm Prometheus có dữ liệu. JDK request factory cũng không sinh DNS/pool/TLS breakdown chỉ vì Spring có observation.

### 11.2. exchange callback đo headers-ready và body-consumed

~~~java
import java.io.IOException;
import org.springframework.http.MediaType;

record RestTiming(
        int status, long toHeadersNanos,
        long bodyConsumeNanos, int bytes) {}

RestTiming getTimed(RestClient client, String itemId) {
    if (itemId == null ||
            !itemId.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid ID");
    }

    long t0 = System.nanoTime();

    return client.get()
            .uri("/v1/items/{id}", itemId)
            .accept(MediaType.APPLICATION_JSON)
            .exchange((request, response) -> {
                long headersReady = System.nanoTime();

                byte[] data = response.getBody()
                        .readNBytes(256 * 1024 + 1);
                long bodyRead = System.nanoTime();

                if (data.length > 256 * 1024) {
                    throw new IOException(
                            "Response exceeds byte limit");
                }

                return new RestTiming(
                        response.getStatusCode().value(),
                        headersReady - t0,
                        bodyRead - headersReady,
                        data.length);
            });
}
~~~

Giới hạn: `headersReady` đo thời điểm callback có ClientHttpResponse, không phải first byte wire-level. `bodyRead` đo ứng dụng đọc body, không phải pure network. `exchange()` tự xử lý statuses; các handlers của `retrieve()` không được áp dụng. Lưu ý nếu cần tự phân loại status 404/429/503 thì phân nhánh trước khi decode JSON.

### 11.3. Interceptor không đảm bảo bao gồm body stream

Một `ClientHttpRequestInterceptor` đo từ `execution.execute(req, body)` tới khi trả `ClientHttpResponse` có thể **chưa tiêu thụ response body**, tùy request factory. Không đặt tên duration đó “full network download” nếu không bọc và quản lý input stream lifecycle.

### 11.4. Transport khác nhau thì phase visibility khác nhau

RestClient có thể dùng JDK, Apache HC5 hoặc request factory khác tùy Boot/classpath. Nếu muốn pool wait của Apache HC5, phải instrument Apache pool/manager; muốn DNS/TLS phases của Netty, cần Netty-based transport metrics. Không coi mọi RestClient sẽ tự có năm timers ở request-level.

## 12. Spring WebClient: subscription, headers và body có thời điểm khác nhau

Spring `WebClient` thường được dùng với Reactor Netty và cho phép đo cả HTTP client observation lẫn transport metrics. Với reactive code, thời điểm tạo publisher **không phải** thời điểm network request chạy. Nếu đặt timestamp quá sớm, số đo có thể gồm cả thời gian publisher bị giữ lại trước subscription.

### 12.1. Dùng Mono.defer để lấy mốc tại subscription

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record ReactiveTiming(
        int status,
        long toHeadersNanos,
        long bodyConsumeNanos,
        int bytes) {}

Mono<ReactiveTiming> measureOnce(
        WebClient client, String itemId) {

    if (itemId == null ||
            !itemId.matches("[A-Za-z0-9_-]{1,64}")) {
        return Mono.error(
                new IllegalArgumentException("Invalid ID"));
    }

    return Mono.defer(() -> {
        long t0 = System.nanoTime();

        return client.get()
                .uri("/v1/items/{id}", itemId)
                .exchangeToMono(response -> {
                    long headersReady = System.nanoTime();

                    return response.bodyToMono(byte[].class)
                            .defaultIfEmpty(new byte[0])
                            .map(body -> {
                                long consumed = System.nanoTime();
                                if (body.length > 256 * 1024) {
                                    throw new IllegalStateException(
                                            "Response too large");
                                }
                                return new ReactiveTiming(
                                        response.statusCode().value(),
                                        headersReady - t0,
                                        consumed - headersReady,
                                        body.length);
                            });
                });
    });
}
~~~

### 12.2. Diễn giải và hạn chế

1. `Mono.defer` bắt đầu đồng hồ khi subscription xảy ra.
2. `exchangeToMono` callback có `ClientResponse` và headers; đây là milestone phía library, không phải chính xác first wire byte.
3. `bodyToMono(byte[].class)` gom body vào bộ nhớ. Ví dụ chỉ dùng JSON nhỏ **đã có codec limits**. Muốn hard-cap bytes lúc stream, dùng bounded `Flux<DataBuffer>` pipeline và quản lý release/cancel theo API.
4. `map` ở đây xảy ra sau body đã được buffer; `bodyConsumeNanos` gồm network/buffer/scheduler overhead, không thuần network.
5. Nếu DNS/TCP/TLS/HTTP exchange lỗi trước headers, callback chưa chạy; production cần `doOnError`/`doFinally` hoặc observation end handler ghi `elapsed_to_failure`.
6. Với `retryWhen`, một subscription logical operation có thể resubscribe và tạo nhiều HTTP attempts; instrument cả attempt và operation với scope riêng.
7. SSE/file streaming cần time-to-first-event, per-chunk, throughput, idle gaps và time-to-cancel/EOF, không dùng `byte[]` cho nội dung rất lớn.
8. Spring observation `http.client.requests` và Reactor Netty `response.time` có scope/mốc khác nhau. Không cộng cả hai.

### 12.3. Cấu hình observation của WebClient

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .observationRegistry(observationRegistry)
        .build();
~~~

Cần đăng ký Registry handlers, metrics/tracing exporters theo stack thực; chỉ tạo registry không có nghĩa spans/metrics tự được gửi ra backend. Nếu muốn transport phases, phải bật Reactor Netty metrics trên connector ở phần tiếp theo.

## 13. Reactor Netty: metrics native cho DNS, connect, TLS và body

Reactor Netty HTTP client hỗ trợ Micrometer metrics. Các meter names được tài liệu hóa (cần kiểm đúng version khi deploy):

| Metric | Loại / ý nghĩa | Có mẫu khi nào |
| --- | --- | --- |
| `reactor.netty.http.client.address.resolver` | Timer cho hostname/address resolution | Resolver có activity ghi được |
| `reactor.netty.http.client.connect.time` | Timer cho kết nối remote address | Tạo connection mới |
| `reactor.netty.http.client.tls.handshake.time` | Timer cho TLS handshake | TLS handshake xảy ra |
| `reactor.netty.http.client.data.sent.time` | Timer ghi HTTP request data | Client gửi data |
| `reactor.netty.http.client.data.received.time` | Timer tiêu thụ HTTP response data | Có incoming data events |
| `reactor.netty.http.client.response.time` | Timer cho request/response ở tầng Netty | Exchange được instrument |
| `reactor.netty.http.client.data.sent` | DistributionSummary số bytes sent | Có data sent |
| `reactor.netty.http.client.data.received` | DistributionSummary số bytes received | Có data received |
| `reactor.netty.http.client.errors` | Counter errors | Khi recorder ghi error |

**Không tự đặt `response.time` = TTFB.** Tài liệu mô tả đây là total time cho request/response theo HTTP client metrics recorder. Nó có thể khác application elapsed và khác thời điểm caller đọc/parse JSON. `data.received.time` cũng khác timer `System.nanoTime()` bao quanh body decoder.

### 13.1. Bật Micrometer cho HTTP client và pool

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("catalog-pool")
                .maxConnections(50)
                .pendingAcquireMaxCount(100)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .metrics(true)
                .build();

HttpClient transport = HttpClient.create(pool)
        .responseTimeout(Duration.ofSeconds(4))
        .metrics(true, actualUri -> {
            if (actualUri.startsWith("/v1/items/")) {
                return "/v1/items/{id}";
            }
            return "/other";
        });

WebClient client = WebClient.builder()
        .baseUrl("https://catalog.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .build();
~~~

Giá trị pool/timeout minh họa, không phải defaults. Đoạn code là setup ứng dụng; trong Spring production, dùng beans có **owner dispose custom ConnectionProvider khi shutdown**. Metrics không tự có nếu application chưa có Micrometer integration/registry/exporter thích hợp.

### 13.2. Vì sao bật ở hai vị trí?

- `ConnectionProvider.metrics(true)`: pool gauges và pending-acquire timer.
- `HttpClient.metrics(true, uriMapper)`: resolver/connect/TLS/data/response metrics.
- `WebClient.builder().observationRegistry(...)`: observation của Spring HTTP exchange.

Ba tầng bổ sung cho nhau, **không đồng nghĩa cùng một timer**. Nếu bật nhiều instrumentation hooks, kiểm tránh duplicate spans và tag explosion.

### 13.3. Cardinality URI label

Đừng dùng full path chứa customer ID, order ID, access token hay arbitrary query làm tag. Ví dụ `/v1/items/SKU-17` nên được map thành route template `/v1/items/{id}`. Thêm meter filter giới hạn số URI tag values, có thể dùng `MeterFilter.maximumAllowableTags(...)` theo Micrometer version.

### 13.4. Exporter có thể đổi tên metrics

Micrometer meters gốc với dấu chấm có thể trở thành Prometheus names với underscores, suffix `_seconds_count`/`_seconds_sum` hoặc histogram buckets. **Kiểm metric names thực tế ở runtime** trước khi viết query. Nếu metric không có sample trên reused connection, đó có thể là expected, không phải lỗi scrape.

## 14. Reactor Netty: pool wait và HTTP/2 streams

Các meters chính của ConnectionProvider:

| Metric | Loại | Mục đích |
| --- | --- | --- |
| `reactor.netty.connection.provider.total.connections` | Gauge | Tổng connections của provider |
| `reactor.netty.connection.provider.active.connections` | Gauge | Connections đang sử dụng |
| `reactor.netty.connection.provider.idle.connections` | Gauge | Connections idle |
| `reactor.netty.connection.provider.max.connections` | Gauge | Giới hạn active connections |
| `reactor.netty.connection.provider.pending.connections` | Gauge | Số acquire đang chờ |
| `reactor.netty.connection.provider.max.pending.connections` | Gauge | Giới hạn hàng đợi |
| `reactor.netty.connection.provider.pending.connections.time` | Timer | Thời gian pending acquire |
| `reactor.netty.connection.provider.connections.lifetime` | Timer | Connection lifetime |
| `reactor.netty.connection.provider.active.streams` | Gauge HTTP/2 | Streams đang active |
| `reactor.netty.connection.provider.pending.streams` | Gauge HTTP/2 | Streams chờ mở |

Tùy phiên bản, protocol H1/H2/H3 và cấu hình, một số metrics có thể không tồn tại. Đặc biệt **active/pending streams** không phải metrics của một HTTP/1.1 connection pool thông thường.

### 14.1. Chẩn đoán bằng nhiều metrics

~~~text
active connections       = 50
max connections          = 50
pending connections      = 180
pending-acquire p95      = 400 ms
tcp-connect p95          = 15 ms
~~~

Trường hợp này **đáng nghi pool capacity hoặc downstream giữ slot lâu**, không phải chậm TCP connect. Hãy kiểm body cleanup, N+1/fan-out, retries, long-running streams và upstream latency trước khi tăng maxConnections.

### 14.2. Gauge khác Timer

`pending.connections` là snapshot của số requests đang chờ tại thời điểm scrape. `pending.connections.time` là histogram/timer của các acquire samples. Gauge bằng 0 trong một scrape không chứng minh không hề có pool wait 300 ms giữa hai scrapes.

### 14.3. Pending timer không nhất thiết bao trùm setup time

Tài liệu gọi `pending.connections.time` là **thời gian ở trạng thái pending acquire**. Nó không mặc nhiên bao gồm mọi DNS, TCP, TLS và request waiting. Không gắn `pool_wait_ms` cho toàn khoảng “request start → usable connection” nếu khoảng đó có phases setup được đo riêng.

### 14.4. HTTP/2 có thể nghẽn streams dù ít sockets

Một TCP/TLS connection HTTP/2 có thể multiplex nhiều streams. Nếu max concurrent streams bị chạm, requests có thể chờ stream dù `active.connections` thấp. Cần quan sát stream metrics, flow control, upstream H2 settings và workload characteristics, không chỉ chỉnh maxConnections.

## 15. Apache HttpClient 5: pool stats là tình trạng, chưa phải duration

Nếu Spring RestClient dùng Apache HC5 classic, `PoolingHttpClientConnectionManager` cung cấp snapshots về pool. Ví dụ:

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.pool.PoolStats;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

PoolStats stats = manager.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int maximum = stats.getMax();
~~~

`getTotalStats()` cung cấp snapshot leased/available/pending/max; **không phải duration per request** và không cho biết DNS/TCP/TLS chia bao nhiêu milliseconds.

### 15.1. Cần thêm gì để đo acquire duration chính xác?

- Instrument per-connection lease/acquire lifecycle bằng hooks hoặc wrapper APIs được hỗ trợ ở Apache version đang dùng.
- Không lấy `getPending()` nhân scrape interval rồi gọi là thời gian chờ từng request.
- Nếu chỉ có pool snapshots, ghi rõ `pool_pressure`, không khẳng định `pool_wait_ms`.
- Tách HTTP response status/headers/body consumption bằng adapter/response handler.
- Tránh tự triển khai custom ConnectionManager nếu không hiểu lifecycle/pool contracts.

### 15.2. Thí dụ dùng pool cho classic client

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

try (CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .build()) {
    // Gọi GET bằng response handler phù hợp.
    // Thu pool stats từ manager ở metrics collector riêng.
}
~~~

Quy tắc resource owner: với manager dùng riêng, client/pool phải đóng đúng lúc. Nếu connection manager được chia sẻ giữa nhiều Apache clients, cần `setConnectionManagerShared(...)` theo version/lifecycle contract và một owner đóng manager, tránh đóng khi client khác đang sử dụng.

### 15.3. So sánh hai stack

| Nhu cầu | Reactor Netty | Apache HttpClient 5 classic |
| --- | --- | --- |
| DNS timer | Có native metric khi instrument | Không tự giả per-call DNS từ PoolStats |
| TCP connect timer | Có native metric khi instrument | Cần hook/wrapper phù hợp |
| TLS timer | Có native metric khi instrument | Cần hook/wrapper phù hợp |
| Pool pending gauge | Có ConnectionProvider metric | Có PoolStats snapshot |
| Pool pending timer | Có native metric | Cần instrumentation bổ sung nếu cần per-acquire |
| Headers/body app timer | WebClient exchangeToMono + consume | Response handler/caller instrumentation |

Không chọn thư viện chỉ vì một metric name; cân nhắc API needs, security, connection behavior, version compatibility và chi phí vận hành.

## 16. Một bảng đo có ích: scope, unit, denominator và outcome

Để phân tích latency, ít nhất cần tách hai nhóm:

**Logical operation metrics**

~~~text
operation = catalog.getItem
start = application decision to fetch
end = domain result/failure decided
attempts = 1..N
overallDeadline = 3000ms
~~~

**Transport/HTTP attempt metrics**

~~~text
attempt = 1
dependency = catalog
protocol = h1/h2 when known
connection = reused/new/unknown
dns/connect/tls phases = observed or absent
headersReady/bodyConsumed = client-observed
outcome = http_200 / dns_error / tls_error / pool_timeout / cancel ...
~~~

Không trộn p95 của logical operation với p95 của connect samples như thể cùng population.

### 16.1. Data schema minh họa

~~~json
{
  "event": "outbound_http_attempt",
  "dependency": "catalog",
  "route": "/v1/items/{id}",
  "operation": "getCatalogItem",
  "attempt": 1,
  "protocol": "h2",
  "connectionMode": "REUSED",
  "networkStatus": 200,
  "outcome": "COMPLETE",
  "durationMs": {
    "attempt": 412,
    "headersReady": 240,
    "bodyConsume": 172
  },
  "phases": {
    "dns": "NOT_OBSERVED_REUSED",
    "tcpConnect": "NOT_OBSERVED_REUSED",
    "tlsHandshake": "NOT_OBSERVED_REUSED",
    "poolPending": "NOT_OBSERVED"
  },
  "responseBytes": 38000
}
~~~

Đây là **format ứng dụng minh họa**, không phải JSON OpenTelemetry/Micrometer tự sinh. Không suy “REUSED” từ absence DNS nếu transport không cung cấp dấu hiệu reuse đáng tin.

### 16.2. Lưu null/absence cho phase không phát sinh

Một biểu diễn gọn hơn:

| Phase | Duration | State |
| --- | --- | --- |
| DNS | absent | reused/unknown |
| TCP connect | absent | reused/unknown |
| TLS | absent | reused/unknown |
| Pending pool | 16 ms | measured |
| Headers-ready | 240 ms | measured application |
| Body consume | 172 ms | measured application |

Không tạo `dns_ms=0, tcp_ms=0, tls_ms=0` cho mọi call reused rồi dùng trung bình đó để chứng minh DNS/TCP/TLS “rất nhanh”.

### 16.3. Ghi attempts theo logical operation

Một GET được retry có thể có:

~~~text
catalog.getItem logical duration 1100 ms
  attempt 1: TLS handshake failure after 350 ms
  backoff: 200 ms
  attempt 2: 200 OK, headers-ready 350 ms + body 200 ms
~~~

Logical duration gồm cả backoff/scheduling/validation; không nên chỉ xem attempt 2 là thời gian caller thực sự chờ. Với mutation, retry phải tuân idempotency và remote outcome policy.

## 17. Tracing với OpenTelemetry: HTTP span và phase events

OpenTelemetry HTTP client instrumentation thường tạo span cho outbound HTTP exchange, với attributes về method, route/url đã sanitize, status/error và peer information theo semantic conventions.

### 17.1. Những span hữu ích

~~~text
CheckoutUseCase (logical span)
  └─ CatalogPort.getProduct (dependency logical span)
      ├─ attempt 1 HTTP client span (failed)
      │   ├─ event: pool acquire waited (if instrumented)
      │   ├─ event: DNS failure
      │   └─ status: error
      ├─ retry backoff 200ms
      └─ attempt 2 HTTP client span (success)
          ├─ event: new connection setup (if instrumented)
          ├─ event: headers ready
          ├─ event: response body consumed
          └─ status: HTTP 200
~~~

Đây là mô hình trace mục tiêu, **không phải những spans mà OpenTelemetry tự phát trên mọi client**. Các sự kiện DNS/pool/TLS cần instrumentation thật từ transport; khi không có thì không vẽ “synthetic measured spans”.

### 17.2. Parent/child và phase overlap

Nếu `pool.acquire` bao gồm cả connect/TLS, biểu diễn:

~~~text
http.attempt
  └─ pool.acquire
      ├─ pool.capacity.wait
      └─ connection.create
           ├─ dns
           ├─ tcp
           └─ tls
~~~

Nếu stack phân rã khác, giữ đúng events, không ép trace vào shape lý tưởng. Dùng span durations theo events thật thay vì subtract p95 metrics.

### 17.3. Kết nối trace với logs/metrics

Một trace ID có thể giúp xem attempt cụ thể cùng metrics aggregate (pool gauge, DNS timer). Tuy nhiên không phải mọi metric histogram sample đều liên kết với một trace ID; nếu sử dụng exemplars, xác minh sampling/exporter.

Tags cardinality thấp:

- `dependency=catalog`
- `operation=getItem`
- `route=/v1/items/{id}`
- `outcome=tls_error`
- `protocol=h2`
- `connection_mode=reused/new/unknown` nếu có nguồn đáng tin.

Tránh raw query/URL đầy đủ, token, cookie, email, customer/order ID, IP riêng không cần thiết và mTLS material trong labels/spans. Các attributes chuẩn OpenTelemetry có thể thay đổi giữa các version; áp semantic conventions tương ứng với SDK.

### 17.4. Lấy mẫu không làm thay đổi phép đo aggregate

Tracing có thể dùng sampling (ví dụ một tỷ lệ nhỏ requests), còn metrics counters/histograms có thể bao quát traffic rộng hơn. Không dùng 10 traces được sample rồi tuyên bố p99 toàn hệ thống chính xác. Trace để giải thích từng case, metric histogram để thấy phân phối.

## 18. Timeouts theo giai đoạn và end-to-end deadline

Các timeout cần hợp với nơi trễ xuất hiện:

| Timeout | Thường bảo vệ | Không thay thế |
| --- | --- | --- |
| DNS resolver/query timeout | Chờ lookup/resolve | TCP connect timeout |
| Pool pending-acquire timeout | Chờ connection/stream slot | DNS/connect/response deadline |
| TCP connect timeout | Thiết lập new connection | Đọc response body |
| TLS handshake timeout | TLS negotiation | Chờ headers/body |
| Response timeout | Theo semantics library, thường hoạt động quanh chờ response/read | Logical deadline cho toàn workflow |
| Read-idle timeout | Không nhận bytes trong một khoảng | Absolute body completion deadline |
| Request/attempt timeout | Một exchange theo client contract | Tổng retry/backoff/calls |
| Logical operation deadline | Toàn use case, retry, parsing, downstream calls | Các limit cho từng tài nguyên |

**Phải kiểm API/phiên bản cụ thể** để biết response timeout có áp cho toàn body hay khoảng không hoạt động. Cùng tên `readTimeout` trong JDK factory, Apache, Netty hoặc OkHttp có thể khác semantics.

### 18.1. Tổng deadline không phải max của timeout con

Một operation có budget 3 s:

~~~text
pool wait = 300ms
DNS       = 100ms
TCP       = 150ms
TLS       = 200ms
upload    = 100ms
headers   = 900ms
body      = 800ms
parse     = 200ms
total     = 2750ms
~~~

Nếu lúc này còn 250 ms mà một retry được cấu hình 3 s, operation có thể vượt SLA nếu không truyền remaining deadline.

### 18.2. Retry không tái tạo ngân sách toàn cục

~~~java
long started = System.nanoTime();
long budgetNanos = Duration.ofSeconds(3).toNanos();

// Trước mỗi attempt:
long elapsed = System.nanoTime() - started;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new DeadlineExceededException();
}

// Per-attempt settings phải nhỏ hơn remaining,
// và tính cả backoff, parse, downstream follow-ups.
~~~

`DeadlineExceededException` là domain/application abstraction minh họa. Không khuyến nghị mutating chung một HttpClient global mỗi attempt; request/operation specific timeouts cần áp qua API có hỗ trợ và phù hợp stack.

### 18.3. Timeout error không có HTTP status

- Pool acquire timeout: request chưa có usable connection.
- DNS error: chưa connect đến origin.
- Connect timeout: chưa hoàn thành socket connect.
- TLS handshake timeout: chưa có secure channel.
- Read timeout sau gửi POST: **remote outcome unknown** nếu side effect đã xảy ra.
- Application deadline exceeded: có thể một transport exchange vẫn đang chạy nếu cancellation không propagate.

Cần ghi `phase_at_failure` và `outcome` nếu stack cung cấp evidence; không gán 500 giả cho mọi timeout.

### 18.4. Không tăng timeout trước khi phân tích phân phối

Nếu p99 DNS tăng mạnh, tăng body read timeout không sửa DNS. Nếu pool pending p99 tăng do response body không đóng, tăng connect timeout càng không có ích. Chọn intervention đúng phase và xác minh p95/p99/calls, không chỉ giảm exception count.

## 19. HTTP/1.1, HTTP/2, connection coalescing và multiplexing

### 19.1. HTTP/1.1 persistent connections

Thông thường một connection HTTP/1.1 phục vụ nhiều sequential requests qua keep-alive. Khi một response body chưa được tiêu thụ/đóng, connection có thể chưa rảnh để reuse. Pool capacity thường liên hệ chặt với số in-flight exchanges, tùy implementation.

### 19.2. HTTP/2 multiplexing

Một HTTP/2 connection có thể mang nhiều streams đồng thời. Vì vậy:

- Một TCP/TLS connection **không** chỉ phục vụ một request tại một thời điểm.
- `maxConnections=20` không trực tiếp đồng nghĩa max 20 HTTP requests concurrent.
- Có thể chờ capacity do HTTP/2 max concurrent streams dù socket count thấp.
- HTTP/2 flow control và prioritization có thể ảnh hưởng body delivery.
- Một stream lỗi không nhất thiết giết toàn connection; một connection-level GOAWAY/close có thể ảnh hưởng nhiều streams.

Xem connection + stream metrics cùng nhau nếu stack hỗ trợ.

### 19.3. Connection coalescing

Một số HTTP/2 clients có thể coalesce requests tới những origins phù hợp trên một connection khi TLS/certificate/authority/routing constraints cho phép. Vì vậy mapping “mỗi host tạo một TLS handshake” không luôn đúng. Không trộn credentials hoặc cache/private state giữa origins chỉ vì transport có thể share một connection; đánh giá security boundaries của library.

### 19.4. ALPN và protocol fallback

TLS handshake có thể chọn HTTP/2 hoặc HTTP/1.1 qua ALPN. Một rollout đổi server protocol có thể đổi connection reuse, stream concurrency, queue wait và body flow-control; cần theo dõi `protocol` khi có signal, không chỉ so latency toàn kỳ trước/sau.

### 19.5. HTTP/3 cần timeline khác

HTTP/3 dùng QUIC/UDP, không có TCP connect như H1/H2-over-TCP. Khi bật H3, thay phase naming/metrics cho QUIC setup và TLS integration; không cố hiển thị `tcp_connect_ms` giả.

## 20. Upload/request write và server processing: phần dễ bị quy sai

Với GET JSON nhỏ, request upload thường rất ngắn. Với POST multipart/stream 500 MiB, nó có thể là phần lớn thời gian:

~~~text
POST /files
headers sent
upload 500 MiB over slow link
server validation
first response header
response body
~~~

### 20.1. Đừng gán elapsed-to-headers thành “server xử lý”

Nếu `headersReady = 3s` nhưng upload mất 2,5 s, server có thể xử lý chỉ vài trăm ms. Cần request-body upload timing, bytes-sent và backpressure; nếu stack không expose thì giữ “unknown split” thay vì tuyên bố server CPU chậm.

### 20.2. TTFB có nhiều định nghĩa trên thị trường

- From request initiation to first response byte: có thể gồm pool/DNS/connect/TLS.
- From request fully sent to first response byte: tập trung network RTT/proxy/server wait sau upload.
- From connection ready to first response byte: gồm write request + upstream response.
- From headers ready: **không phải** TTFB mà đã vượt qua first byte.

Không so dashboard từ hai clients nếu một bên dùng “first byte since request start” còn bên kia dùng “headers completion since send”.

### 20.3. Server timing headers chỉ là bổ sung

Một upstream có thể gửi `Server-Timing` hoặc trace context. Đó là thông tin phía server/intermediary, có thể giúp phân biệt DB/cache/service processing, nhưng:

- Không nhất thiết có hoặc đáng tin trên mọi vendor.
- Không bao gồm toàn bộ client-side pool/DNS/TCP/TLS.
- Có thể có nhiều intermediaries hoặc server time skew.
- Không trừ trực tiếp `Server-Timing` khỏi client total rồi gọi remainder “network”.

Nếu có distributed traces xuyên cả client/upstream, so theo duration của spans đã định nghĩa, và tránh đo one-way network time bằng wall-clock từ hai máy chưa đồng bộ.

## 21. Đọc response body, decompression, parsing và persistence

Thời gian nhận body có thể bị ảnh hưởng bởi cả network và client.

### 21.1. Tách ba mốc nếu có thể

~~~text
response headers ready
  -> body bytes consumed/EOF
  -> decompression/JSON parse
  -> business mapping/validation
  -> persistence/cache update
  -> operation returned to caller
~~~

Trong một số transports, decompression/decoding diễn ra **ngay trong body consumption pipeline**, nên không thể tách chúng thành các spans rời nếu không có hooks. Đừng cộng decompression timer vào total body timer khi nó đã nested.

### 21.2. Body byte counters

Lưu:

- Response bytes on wire nếu transport cung cấp.
- Decoded/uncompressed bytes nếu application hoặc codecs cung cấp.
- Body duration từ headers tới EOF hoặc cancellation.
- Processing/parse duration nếu tách được.
- Content-Encoding và response status theo dạng label đã whitelist.
- Memory/Buffer pressure của consumer.

Không dùng content size của `Content-Length` như sự thật tuyệt đối: có thể absent/chunked, compressed length khác decoded length, hoặc response bị ngắt. Hard byte cap phải kiểm actual bytes.

### 21.3. Khi caller đọc chậm

Giả sử upstream gửi body nhanh nhưng client deserialize, ghi disk hoặc xử lý từng chunk chậm; TCP/HTTP2 flow control có thể làm việc truyền bị kìm lại. Body time cao **không nhất thiết** do network kém. Test với consumer không xử lý/đọc hết và với consumer đọc thẳng tới sink, so throughput và client CPU.

### 21.4. Slow body drip

Một server trả headers ngay rồi gửi 1 byte mỗi 500 ms sẽ có `headersReady` thấp nhưng `bodyConsume` cao. Đây là case cần phân biệt response timeout/read-idle timeout, absolute total deadline và cancel; không chỉ tăng connect timeout.

### 21.5. Resource cleanup gắn liền với pool health

Nếu JDK `InputStream`, Apache response entity hoặc WebClient `DataBuffer` không được tiêu thụ/release đúng, pool lease có thể bị giữ lâu hoặc rò memory. Pending acquire tăng là **triệu chứng** có thể đến từ code đọc body, không nhất thiết lỗi pool config. Có kiểm thử nhiều requests nối tiếp và hủy giữa chừng.

## 22. DNS/TLS và proxy: xác định điểm quan sát

Với corporate proxy hoặc service mesh sidecar:

~~~text
Application / HTTP client
   -> local sidecar or proxy
   -> gateway/load balancer
   -> upstream service
~~~

Nếu HTTP client connect tới proxy, thời gian `tcp_connect` có thể chỉ đo client→proxy. Proxy tiếp tục DNS, TCP/TLS tới origin **ngoài khả năng nhìn trực tiếp của client**. Nếu proxy tái dùng upstream connection, client metrics càng không diễn giải được origin TLS.

### 22.1. Quy tắc mô tả

- `client_to_proxy_connect_ms` nếu bạn biết recorder đo TCP tới proxy.
- `origin_tls_handshake_ms` chỉ khi thực sự có measurement cho handshake tới origin.
- `proxy_upstream_wait_ms` từ proxy telemetry nếu có.
- `end_to_end_http_attempt_ms` là góc nhìn client, không quy hết cho origin.

### 22.2. Redirect tạo nhiều HTTP exchanges

Một `GET /items` nhận 302 rồi follow URL khác có thể có DNS/connect/TLS và headers/body riêng cho từng hop. Nếu library auto-follow redirects, application chỉ thấy final response và một tổng duration. Muốn phân tích chính xác, collect redirect chain ở lớp được cho phép, áp max redirects và origin allowlist, không forward Authorization/cookies sai origin.

### 22.3. Service mesh và sampling

Phía client span và proxy span có thể đo hai đoạn khác nhau, và sidecar metrics có thể đã được scrape/sampled. Không cộng p95 của client với p95 proxy để ra p95 end-to-end; cần correlate requests theo trace và timeline thật nếu muốn giải thích từng case.

## 23. Lỗi và cắt ngang giữa phase: state machine quan sát

~~~mermaid
flowchart TD
    A["Start attempt"] --> B{"Need connection?"}
    B -- "Use existing" --> G["Send HTTP request"]
    B -- "New" --> C["Resolve hostname"]
    C --> D["TCP connect"]
    D --> E["TLS handshake if HTTPS"]
    E --> G
    G --> H["Wait for response headers"]
    H --> I["Consume body"]
    I --> J["Decode and validate"]
    J --> K["Finish"]
    C --> X["DNS failure"]
    D --> X2["Connect timeout"]
    E --> X3["TLS failure"]
    H --> X4["Response timeout"]
    I --> X5["Body timeout / cancel"]
~~~

Sơ đồ lược bỏ pool acquire, có thể xảy ra trước/chồng lên connection creation. Một attempt hỏng ở phase nào nên kết thúc ở phase đó, không tự thêm các phase sau bằng 0 ms.

| Lỗi | HTTP status? | Có headers-ready? | Có body time hoàn chỉnh? |
| --- | --- | --- | --- |
| DNS resolve error | Không | Không | Không |
| Pool acquire timeout | Không | Không | Không |
| TCP connect timeout | Không | Không | Không |
| TLS handshake failure | Không | Không | Không |
| Response headers timeout | Không | Không | Không |
| HTTP 503 có body | Có 503 | Có | Có nếu đọc hết |
| Body bị ngắt sau 200 headers | Có 200 | Có | Không hoàn chỉnh |
| Caller cancel trước body EOF | Có thể có | Có thể có | Không hoàn chỉnh |
| Validation JSON fail sau EOF | Có thể 200 | Có | Body đã nhận nhưng business fail |

### 23.1. Không gán HTTP 500 giả cho lỗi network

Một DNS exception không phải origin trả 500. Dùng các trường riêng `httpStatus=null`, `failureStage=DNS` và `outcome=RESOLUTION_FAILED` nếu telemetry backend hỗ trợ. Đừng đánh tráo error categories khi group dashboards.

### 23.2. Interrupted/cancelled khác timeout

Caller cancellation có thể vì user rời trang hoặc deadline/circuit breaker. Cần phân loại, không tự ghi upstream error rate cho mọi cancel. Nhưng nếu cancel xảy ra sau mutation POST, business outcome vẫn cần xử lý riêng.

### 23.3. Lỗi parsing sau body hoàn tất

Nếu HTTP 200 và nhận đủ bytes nhưng JSON invalid, đó là **schema/contract failure**, không phải TCP/SSL/connect issue. Có thể tách `bodyConsumed=true`, `parseOutcome=INVALID_RESPONSE`, `logicalOutcome=FAILED`.

## 24. Kiểm thử controlled server: delay headers và delay body là hai lỗi khác nhau

Không dùng vendor production để cố tình gây timeout. Có thể tạo một HTTP server cục bộ bằng JDK nhằm kiểm chứng `headers-ready` và `body-consume`.

### 24.1. Local server với hai routes

~~~java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);

server.createContext("/slow-headers", exchange -> {
    sleepForTest(400);

    byte[] body = "{\"ok\":true}".getBytes(
            StandardCharsets.UTF_8);

    exchange.getResponseHeaders()
            .add("Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);

    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body);
    }
});

server.createContext("/slow-body", exchange -> {
    byte[] body = "{\"ok\":true}".getBytes(
            StandardCharsets.UTF_8);

    exchange.getResponseHeaders()
            .add("Content-Type", "application/json");
    exchange.sendResponseHeaders(200, body.length);

    try (OutputStream out = exchange.getResponseBody()) {
        out.write(body, 0, 1);
        out.flush();
        sleepForTest(400);
        out.write(body, 1, body.length - 1);
    }
});

server.start();
int port = server.getAddress().getPort();

// Test helper:
static void sleepForTest(long millis) throws IOException {
    try {
        Thread.sleep(millis);
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IOException(interrupted);
    }
}
~~~

Đoạn code là bộ khung test minh họa; đặt các câu lệnh vào một test fixture/class thích hợp và gọi `server.stop(0)` ở teardown. Header/body timing không chính xác đến mili-giây do scheduling/OS; dùng thresholds rộng và lặp lại samples.

### 24.2. Test đích

Với `/slow-headers`, mong `timeToHeaders` tăng đáng kể so với baseline vì server **chưa gửi headers**. Với `/slow-body`, mong `timeToHeaders` ngắn hơn, nhưng `bodyConsume` tăng vì server **đã gửi headers rồi mới nhỏ giọt body**.

Nếu dùng `BodyHandlers.ofString()` cho cả hai, thời gian `send()` có thể bao trùm body delay, khiến hai tình huống trông như nhau. Test có `ofInputStream()` sẽ làm sự khác biệt dễ nhìn hơn.

### 24.3. Status 200 chưa có nghĩa body đã xong

Ở route slow-body, client có thể đã nhận status 200 và content type nhưng còn phải chờ body. Không ghi `operationSuccess=true` ngay khi có headers nếu nghiệp vụ cần JSON hoàn chỉnh/đúng schema. Khi timeout giữa body, ghi network/consume failure thay vì success.

## 25. Kiểm thử pool starvation với một connection

Mục tiêu là tạo nhiều requests nhưng chỉ cho một HTTP/1.1 connection active, đồng thời server giữ một response chưa hoàn tất.

### 25.1. Test harness ý tưởng

~~~java
import java.time.Duration;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("pool-test")
                .maxConnections(1)
                .pendingAcquireMaxCount(2)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .metrics(true)
                .build();

HttpClient client = HttpClient.create(pool)
        .protocol(HttpProtocol.HTTP11)
        .responseTimeout(Duration.ofSeconds(3));
~~~

Từ test, phát nhiều requests tới một local endpoint trả headers rồi chậm gửi body, xác minh:

1. Một request giữ connection/response resource.
2. Các requests sau phải pending khi pool không mở thêm socket.
3. Pending gauge/timer tăng nếu recorder và registry bật.
4. Một request có thể fail pending-acquire timeout dù **DNS/TCP connect không chậm**.
5. Khi response đầu tiên được consume/close, một pending request có thể được phục vụ.
6. Cuối test cancel/close các calls, dispose provider và xác minh không còn leak.

### 25.2. Tránh test không tái lập được

Dùng local server hỗ trợ barrier/latch để đảm bảo request đầu thực sự giữ connection trước khi bắt đầu các request tiếp. Không dùng `Thread.sleep(50)` như bằng chứng scheduling luôn đúng. Với HTTP/2, một connection có thể multiplex nhiều streams nên phải ép HTTP/1.1 nếu muốn test **one connection = one active exchange**.

### 25.3. Test connection leak

Cố tình không đọc/đóng body ở một phiên bản negative test (giới hạn, cleanup cuối test), rồi quan sát pool pending tăng. Sau đó sửa dùng try-with-resources/response release và xác minh throughput phục hồi. Không triển khai negative behavior trên production.

## 26. Kiểm thử DNS, connect và TLS theo từng phase

### 26.1. DNS: harness có kiểm soát

Muốn đo resolver thực của Netty, dùng resolver test/dedicated DNS service có chủ sở hữu hoặc inject `AddressResolverGroup` phù hợp API/version; tạo delay/failure trong môi trường riêng. Cần xác minh recorder đang sử dụng đúng resolver đó. Không thể “đo DNS thực của HTTP call” bằng một `InetAddress.getByName` chạy độc lập trước request.

Test cases:

- Lookup nhanh từ local resolver cache.
- Resolver delay có kiểm soát.
- NXDOMAIN hoặc temporary resolver failure.
- IPv4/IPv6 candidate/fallback behavior.
- Tái dùng connection: không có resolver activity mới.
- DNS đổi IP nhưng pooled connection còn giữ endpoint cũ.

Tách `dns_resolution_duration` khỏi resolver hit rate và connection creation count; không assume một DNS record query cho mỗi GET.

### 26.2. TCP connect delay/failure

Dùng network fault injection trong test namespace/container hoặc fake endpoint có thể tạo connect timeout/refusal. Phân biệt:

- **Connection refused:** thường fail nhanh, không phải cùng semantics timeout.
- **Packets dropped/route unreachable:** có thể timeout theo connect deadline.
- **Slow accept handler ở server:** không nhất thiết làm TCP connect chậm, vì kernel có thể hoàn tất handshake trước khi application gọi `accept()`.
- **Pool exhaustion:** có thể fail trước khi socket connect được thử.

Không chỉ dùng `server.sleep()` trong HTTP handler rồi gọi đó là “TCP connect delay”; nó thường là delay ở **headers**.

### 26.3. TLS handshake

Dùng local HTTPS test server với truststore/test CA phù hợp. Các cases:

- TLS success với cert hợp lệ.
- Cert expired/hostname mismatch/unknown CA: expected TLS validation failure.
- mTLS thiếu client cert: handshake/authorization failure theo server behavior.
- TLS setup delay và session resumption nếu test harness hỗ trợ.
- Old vs new connection để thấy TLS timer samples xuất hiện khác nhau.
- ALPN H1/H2 negotiation nếu stack/server hỗ trợ.

**Không dùng trust-all SSLContext** để “giúp test pass”: đó là bỏ qua điều cần kiểm. Test cert/self-signed CA phải được trust riêng trong test configuration; không đưa test truststore vào production.

### 26.4. Đừng gán sai lỗi phase

Lỗi hostname verification có thể biểu hiện dưới lớp exception của SSL/TLS; DNS NXDOMAIN dưới UnknownHostException; pool acquire timeout có thể là exception riêng của provider. Tạo mapping dựa trên type/cause có giới hạn và version test, không chỉ kiểm message string tiếng Anh.

## 27. Một bộ integration test matrix cho từng loại thời gian

| Kịch bản | DNS timer | Connect timer | TLS timer | Pool pending | Headers-ready | Body-consume |
| --- | --- | --- | --- | --- | --- | --- |
| Fresh HTTPS connection | Có thể có | Thường có | Thường có | Tùy capacity | Có khi thành công | Có nếu body |
| Reused H1 connection | Có thể không | Không có connect mới | Không có handshake mới | Có thể có | Có | Có |
| H2 new stream reused channel | Có thể không | Không có connect mới | Không có handshake mới | Stream pending có thể có | Có | Có |
| HTTP cache fresh hit | Không có network attempt | Không | Không | Không | Theo cache API | Body từ cache |
| DNS delay | Cao nếu instrument | Chưa tới hoặc sau DNS | Chưa tới hoặc sau connect | Không suy được | Cao/không có | Có nếu response |
| Connect refusal | Tùy lookup | Fail nhanh | Không | Tùy pool | Không | Không |
| Connect timeout | Tùy lookup | Fail/timeout | Không | Tùy pool | Không | Không |
| TLS cert invalid | Tùy lookup | Có thể có | Fail | Tùy pool | Không | Không |
| Pool saturated | Có thể không | Có thể không | Có thể không | Cao | Cao/không có | Có nếu thành công |
| Slow headers | Bình thường | Bình thường | Bình thường | Bình thường | Cao | Có thể thấp |
| Slow body | Bình thường | Bình thường | Bình thường | Bình thường | Thấp | Cao |
| JSON parse CPU-heavy | Bình thường | Bình thường | Bình thường | Bình thường | Thấp | Body/parse tùy scope |
| Body truncated after HTTP 200 | Bình thường | Bình thường | Bình thường | Bình thường | Có | Incomplete/error |
| Caller canceled before headers | Có thể có | Có thể có | Có thể có | Có thể có | Không | Không |
| Redirect tới host khác | Nhiều stages qua hops | Có thể nhiều | Có thể nhiều | Theo routes | Có final headers | Có final body |

“Có thể” nghĩa là tùy HTTP stack, cache/reuse state và instrumentation: **không ép test phải có tất cả meter samples** khi không có tương ứng phase thực.

### 27.1. Assert latency event chứ không assert mili-giây tuyệt đối

Một test slow body 400 ms có thể thực tế cho 370–700 ms do scheduling, buffering và OS. Assert khoảng và tương quan rộng, lặp lại khi cần; với deterministic logical clock/fake scheduler chỉ test code đo time, không chứng minh transport network behavior.

### 27.2. Assert resource cleanup

Khi timeout/cancel xảy ra, số active/pending connections phải quay về trạng thái ổn định sau cleanup; không yêu cầu idle count bằng 0 nếu pool giữ connections keep-alive đúng thiết kế.

### 27.3. Assert không có sự nhầm lẫn status

DNS/TLS/pool failures không được tự ghi status 500; HTTP 503 có headers/body mới là response-level error. Một body read failure sau 200 vẫn có `httpStatus=200` nhưng `attemptOutcome=BODY_FAILURE`.

## 28. Dashboard: đọc theo thứ tự thay vì đoán qua p99

Một dashboard hữu ích có thể chia:

| Nhóm | Biểu đồ |
| --- | --- |
| Business | Logical operation duration p50/p95/p99, success/failure |
| HTTP attempts | Request count, status classes, transport failures |
| Pool | Active/idle/max/pending gauges, pending wait p95/p99 |
| DNS | Resolver duration histogram, failures, sampled new-connection count |
| TCP | Connect duration, new connections, connect failure |
| TLS | Handshake duration, handshake failures |
| Request upload | Sent bytes/duration khi có |
| Headers | Headers-ready timing nếu adapter có |
| Body | Received bytes/time, body consume duration |
| Parse | JSON decode/validation time, body-size errors |
| Retry | Attempts/logical operation, backoff, retry-after waits |
| Protocol | H1/H2 ratio, active/pending streams nếu có |

### 28.1. Histograms mới có p95/p99 đáng tin

Đừng lấy p95 từ một Gauge hoặc chỉ vẽ average. Với Micrometer/Prometheus, cần bật histogram/SLO buckets đúng và có đủ samples ở mỗi label group.

PromQL dưới đây **chỉ là hình dạng truy vấn minh họa**; metric names có thể được backend đổi, histogram có thể chưa bật và pool label chưa chắc tên `name`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, name) (
    rate(
      reactor_netty_connection_provider_pending_connections_time_seconds_bucket[5m]
    )
  )
)
~~~

Cần kiểm actual exported metric names, labels và bucket exposure trước khi đưa query vào production.

### 28.2. Không trừ p95 của hai histograms

`p95(total) - p95(connect)` **không phải** p95(server). Percentile không cộng/trừ tuyến tính, đặc biệt khi samples thuộc hai populations khác nhau (all HTTP calls vs new connection only). Để phân tích một request cụ thể, dùng correlated trace events; để đo distribution, dùng đúng per-stage histogram và counts.

### 28.3. Đường cơ sở cold vs warm

Dashboard nên phân biệt:
- Cold start / connection rotation / cert renewal.
- Warm steady-state với reused connections.
- Load burst khiến pending acquire queue tăng.
- Background download tải lớn làm chiếm pool.
- HTTP/2 rollout thay stream concurrency.
- Cache hit vs network revalidation vs full 200.

Không so kết quả load-test cold 100 requests với warm production 10.000 requests/s mà không phân nhóm.

## 29. Runbook chẩn đoán khi p99 HTTP client tăng đột biến

Khi alert `catalog.getItem p99 > 2s` xuất hiện, đừng ngay lập tức tăng mọi timeout. Thực hiện theo một thứ tự có thể kiểm chứng:

### 29.1. Bước 1: định vị phạm vi

- Dependency nào? Catalog, Shipping, Billing hay tất cả?
- Một operation hay mọi URI routes?
- Client instance/region/AZ/cluster nào?
- Logical duration tăng hay chỉ một HTTP attempt?
- Error rate tăng cùng latency hay chỉ traffic burst?
- Thay đổi config, library, certificate, DNS, proxy, network policy hoặc upstream rollout gần nhất?
- Cold start/new connections hay warm steady-state?

### 29.2. Bước 2: kiểm pool pressure

Nếu `pending.connections` tăng và `active.connections ≈ max.connections`:

1. Kiểm connection/stream leak và response body cleanup.
2. Kiểm long-running file downloads/SSE và N+1 calls.
3. Kiểm retry amplification và per-tenant concurrency.
4. So upstream latency trước/sau.
5. Điều chỉnh pool/bulkhead hoặc tách workload chỉ sau khi biết quota phía server.

Nếu pool không pending mà DNS/connect/TLS cao, xem bước 3.

### 29.3. Bước 3: phân loại setup phase

- **DNS cao:** resolver cache miss, CoreDNS, retries, packet loss, search domains, proxy resolution.
- **TCP cao:** route/firewall, address family, packet loss, connect target là proxy hay origin.
- **TLS cao:** cert chain, mTLS, SNI/ALPN, CPU, handshake churn, resumption.
- **Setup phase không có samples:** có thể reused connection; không tự kết luận tất cả setup = 0.
- **H2 pending streams cao:** stream limit/flow control, không đơn thuần socket count.

### 29.4. Bước 4: headers và body

- **Headers-ready cao, body thấp:** request upload, proxy/server wait, network RTT; đối chiếu upstream tracing nếu có.
- **Headers nhanh, body chậm:** large payload, drip body, flow control, client read/decompression/disk.
- **Body EOF nhanh, parse chậm:** JSON schema/CPU/GC, mapping, disk persistence.
- **Errors trước headers:** DNS/connect/TLS/pool; không có HTTP status.
- **Response 200 nhưng body truncated:** HTTP status đã có, logical operation vẫn fail.

### 29.5. Bước 5: quyết định, ghi kết quả kiểm chứng

Ghi rõ hypothesis, bằng chứng, thay đổi và phép đo sau rollout. Ví dụ:

~~~text
Hypothesis: P99 cao do pool starvation, không do DNS.
Evidence:
  active_connections ≈ max_connections
  pending_connections tăng từ ~0 lên 200
  pending_acquire_p95 từ 10ms lên 650ms
  connect_p95 của new connections vẫn ~15ms
Action:
  fix response body cleanup + bound download concurrency
Validation:
  pending_acquire_p95 giảm, overall p99 giảm
  no increase in upstream errors or memory
~~~

Không chỉ thấy symptom “p99 giảm sau khi tăng pool” rồi cho rằng nguyên nhân đã được khắc phục; có thể bạn chỉ chuyển tắc nghẽn sang upstream.

## 30. Ba tình huống: tổng thời gian gần bằng nhau, cách xử lý khác nhau

### 30.1. Case A: DNS/connection churn

Giả sử mỗi phút ứng dụng tạo hàng nghìn HTTP client instances theo từng request, dẫn tới open sockets và TLS handshakes nhiều:

| Metric | Quan sát minh họa |
| --- | ---: |
| New connections/s | 2.000 |
| DNS resolution p95 trên fresh connects | 180 ms |
| TCP connect p95 trên fresh connects | 120 ms |
| TLS handshake p95 | 160 ms |
| Pending pool wait | Gần 0 |
| Body consume p95 | 20 ms |
| Logical GET p95 | 650 ms |

**Khả năng:** clients/pools không được tái dùng, resolver/proxy chịu tải. Hành động: reuse client theo upstream trust boundary, giám sát connection open/close, chọn TTL/idle policy và test certificate/TLS behavior. Không giảm TLS verification.

### 30.2. Case B: pool starvation

Cùng API, nhưng các requests download file lớn dùng chung pool JSON:

| Metric | Quan sát minh họa |
| --- | ---: |
| Active connections | 40/40 |
| Pending connections | 250 |
| Pool acquire p95 | 1.400 ms |
| TCP connect p95 (new connections) | 18 ms |
| TLS handshake p95 (new connections) | 35 ms |
| Headers-ready từ app | 1.650 ms |
| Body consume p95 cho JSON | 25 ms |

**Khả năng:** pool bị chiếm bởi long-lived bodies hoặc fan-out. Hành động: tách download pool/bulkhead, đóng streams đúng, giới hạn concurrency, loại bỏ N+1/retry amplification. Không tăng DNS timeout.

### 30.3. Case C: slow body, headers nhanh

Upstream gửi headers rồi stream response rất chậm:

| Metric | Quan sát minh họa |
| --- | ---: |
| Pool acquire p95 | 2 ms |
| Headers-ready p95 | 95 ms |
| Body consume p95 | 1.500 ms |
| Response bytes | 2 MiB |
| JSON parse p95 sau EOF | 25 ms |

**Khả năng:** bandwidth/flow control/upstream drip hoặc consumer backpressure. Hành động: kiểm received byte throughput, read-idle gaps, decompression và application sink speed, rồi chọn streaming/bandwidth/buffering improvements. Không tăng maxConnections chỉ vì total p95 cao.

### 30.4. Đừng so p95 across different populations như một timeline

Những bảng là **minh họa điều tra**, không chứng minh 180+120+160+... phải bằng một p95 end-to-end. Chỉ khi có correlated per-request timestamps cùng measurement contract mới tái dựng được một timeline cho request cụ thể.

## 31. Bảo mật và chi phí của việc quan sát phase durations

Quan sát không được biến HTTP client thành nguồn rò dữ liệu.

### 31.1. Không log dữ liệu nhạy cảm để “debug latency”

Không ghi:

- Raw `Authorization`, `Cookie`, `Set-Cookie`, API keys.
- Request/response body chứa payment, customer profile, secret.
- Full URI query có email, token hoặc order/customer IDs.
- DNS query names nội bộ không cần thiết theo security policy.
- TLS private key, truststore passwords, client certificate material.
- Arbitrary exception stack chứa vendor response body.
- Session IDs/ETag/correlation secrets như metric labels.

Log route template và logical dependency:

~~~json
{
  "dependency": "catalog",
  "routeTemplate": "/v1/items/{id}",
  "attempt": 2,
  "phaseAtFailure": "TLS_HANDSHAKE",
  "outcome": "CERTIFICATE_VALIDATION_FAILED",
  "elapsedMs": 190
}
~~~

### 31.2. Trace sampling và high-cardinality labels

Một HTTP client có hàng trăm ngàn item IDs, nếu mỗi URI path là một tag value riêng, Micrometer registry và monitoring backend có thể dùng quá nhiều memory/CPU. Dùng route templates và meter filters; đặt upper bounds cho URI/dependency/host labels.

Nếu tracing sampling thấp, đừng dùng traces sample để tính p99 latency toàn bộ traffic. Histograms aggregate có sampling/persistence policy riêng.

### 31.3. Overhead của wire logging và body capture

Bật debug logs cho tất cả bytes của outbound traffic có thể làm thay đổi latency đang đo, tạo OOM/log throughput và lộ secrets. Khi cần network diagnostic, dùng sampling và redaction, giữ phiên ngắn, ưu tiên metrics/timestamps trước. Với TLS traffic, packet capture không tự cung cấp application headers/TTFB nếu không có quyền giải mã; không cố lấy private key ra ngoài policy.

### 31.4. Quan sát multi-tenant

Một tenant có thể tạo nhiều slow requests làm pool chung pending cao. Có thể dùng per-tenant quotas/bulkheads để bảo vệ fairness, nhưng **không dùng tenant ID raw làm high-cardinality metric label**; trong logs truy cập hạn chế, một opaque correlation ID có thể phục vụ điều tra.

## 32. Những anti-pattern làm phân tích latency sai

| Anti-pattern | Sai ở đâu? | Cách sửa |
| --- | --- | --- |
| Lấy `HttpClient.send()` tổng rồi đặt tên DNS time | Bao gồm nhiều phase và body | Đặt đúng tên method elapsed |
| `ofString()` send time được gọi headers-ready | Handler đã tiêu thụ body | Dùng `ofInputStream()` để tách gần đúng |
| Trừ p95(total) - p95(connect) | Percentiles không cộng/trừ | Correlated trace/histograms |
| Mặc định DNS/TLS = 0 trên reuse | Không có sample khác 0 | Mark phase absent/skip |
| Coi pool pending gauge là duration | Gauge chỉ là số lượng | Pending-acquire timer/trace |
| Coi active sockets = concurrent HTTP/2 requests | H2 multiplexes streams | Stream metrics |
| Coi TCP connect đến proxy là origin TCP | Sai connect target | Gắn proxy/origin semantics |
| Tăng connect timeout để sửa slow body | Không đúng phase | Điều tra body read/decode |
| Tăng pool khi response streams leak | Chuyển nghẽn, tăng resource | Đóng streams + fix lifecycle |
| Bật `retry(3)` ở mọi layer | Khuếch đại attempts | Một retry owner/budget |
| Đo từ lúc tạo Mono | Bao gồm publisher idle time | `Mono.defer` khi subscribe |
| Coi HTTP 200 là operation success trước EOF | Body có thể bị cắt/JSON lỗi | Complete body + validation |
| Đọc `Content-Length` làm actual bytes | Có thể compressed/missing | Count actual bytes |
| Coi Spring http.client.requests = Netty connect time | Khác tầng instrumentation | Đọc meter contract |
| Đọc Netty response.time là TTFB | Semantics rộng hơn | Dùng mốc first byte nếu có hook |
| Bật wire logging mọi request | Overhead/secret leakage | Sampling + redaction |
| URL raw làm metric URI label | Cardinality tăng vọt | Route templates/tag ceiling |
| Không ghi cancel/transport errors | Histogram thiên về success | Outcome metrics |
| So cold and warm mà không phân nhóm | DNS/TCP/TLS mẫu khác nhau | Stratify by connection mode |
| Ghi upstream 500 cho DNS failure | Không có HTTP response | Separate transport outcome |
| Dùng trust-all để tránh TLS fail | Vô hiệu bảo mật | Sửa trust/cert/SNI thật |
| Thử TCP connect delay bằng sleep handler | Sleep ở application response path | Network fault injection đúng tầng |
| Dùng một SLO cho SSE và JSON GET | Khác completion semantics | Operation-specific SLO |

## 33. Bài tập tổng hợp: tối ưu client Catalog có p99 cao

Hệ thống có:

- 500 inbound requests/s vào API tổng hợp.
- Mỗi request có thể gọi Catalog một hoặc nhiều lần.
- Catalog dùng `WebClient + Reactor Netty` với HTTPS và pool max 40 connections.
- Một số calls dùng HTTP/2; background export tải body lớn.
- p99 `getCatalogPage` tăng từ 500 ms lên 2,5 s.
- Thỉnh thoảng gặp DNS timeout, HTTP 429 và TLS handshake errors khi rotate cert.
- Ứng dụng đang log raw URI path chứa customer IDs.

### 33.1. Nhiệm vụ

1. Định nghĩa logical operation và HTTP attempt, bao gồm retries.
2. Vẽ timeline DNS/pool/TCP/TLS/request/headers/body/parse.
3. Cho biết phase nào không xuất hiện khi connection reuse.
4. Bật Micrometer metrics cho Netty HTTP client và custom ConnectionProvider.
5. Liệt kê tên native meters DNS/connect/TLS/pending/received.
6. Tạo route template `/v1/items/{id}` thay raw URI để chống cardinality leak.
7. Thiết lập histogram/distribution với p50/p95/p99 và counts.
8. Định nghĩa các labels an toàn: dependency, operation, protocol, outcome.
9. Chọn một local server test slow-headers và một slow-body case.
10. Tạo controlled pool saturation với maxConnections=1, không dùng production.
11. Tạo TLS invalid-cert test **không** tắt hostname verification.
12. Mô phỏng DNS failure bằng controlled resolver/proxy.
13. Kiểm cancellation trước/giữa body read không leak connections.
14. Phân biệt HTTP 429 với DNS/TLS/pool errors, không gán HTTP status giả.
15. Xem body/codec cap và nguồn download lớn có chiếm pool không.
16. Đánh giá N+1, batch read và retry attempts trên một logical operation.
17. Lập bảng giả thuyết cùng evidence trước khi tăng pool/timeout.
18. Ghi runbook rollout/canary và kiểm p99 cùng error rate sau thay đổi.

### 33.2. Tiêu chí đạt

- Không cộng các timer chồng lấp hoặc trừ p95 khác population.
- Có per-attempt error reason và completion marker rõ.
- DNS/connect/TLS chỉ có samples khi thực sự phát sinh và được instrument.
- Pending pool wait phân biệt với TCP connect.
- Headers-ready tách body-consume đối với JDK/RestClient/WebClient.
- Metrics/logs không có raw PII/token/cookie.
- Kết luận nguyên nhân dựa trên load tests và correlated traces, không suy đoán từ một tổng elapsed time.
- Thay đổi không làm tăng connection leak, retry storm hoặc vendor quota violation.

## 34. Checklist production

1. Có định nghĩa “HTTP client total duration” start/end và body scope chưa?
2. Có tách logical operation khỏi network attempt và retry backoff chưa?
3. Có biết exact transport stack: JDK, Apache HC5, Reactor Netty hoặc khác không?
4. Những phase nào native instrumentation thực sự hỗ trợ và version nào?
5. DNS timer được ghi ở resolver thực của HTTP transport chưa?
6. DNS cache/reuse/proxy behavior có được hiểu đúng không?
7. TCP connect target là origin hay proxy?
8. TLS handshake sample chỉ từ new connections hay có TLS renegotiation/resumption đặc biệt?
9. Có tránh gán elapsed-to-headers thành “server compute” không?
10. Có phân biệt TTFB, headers-ready và response.body EOF không?
11. Có đo request upload time/bytes cho POST/file uploads không?
12. Có body-receive duration và parsing/decompression time hợp lý không?
13. Có biết pool pending gauge khác pending duration timer không?
14. Có theo dõi active/idle/max/pending pool và HTTP/2 streams không?
15. Có phân biệt fresh/reused connections và HTTP cache hit không?
16. Có khai báo absent phase thay vì bịa 0 ms chưa?
17. Có bảo đảm spans/timers chồng lấp không bị cộng hai lần không?
18. Có histograms đủ samples và p95/p99 đúng populations không?
19. Có xử lý lỗi DNS/connect/TLS/pool trước HTTP status không?
20. HTTP 200 body truncated có được ghi logical failure không?
21. Timeout mỗi phase và overall operation deadline có owner rõ không?
22. Retry có budget/idempotency, tránh duplicate mutation và retry storm không?
23. Body stream/Netty buffers được consume/release khi error/cancel không?
24. Có tests local slow-headers vs slow-body và pool saturation không?
25. Có TLS/cert test đúng trust chain, không dùng trust-all không?
26. Có test DNS resolver/IPv4/IPv6/proxy trong môi trường kiểm soát không?
27. Có bounded response bytes, codec memory và streaming rules không?
28. Có route-template labels, meter tag ceiling và redaction không?
29. Có tách streaming SSE/download SLO khỏi JSON GET SLO không?
30. Có runbook phân tích DNS/pool/TCP/TLS/headers/body từng bước không?

## 35. Tài liệu chuẩn và API chính thức

- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): metrics DNS resolver/connect/TLS/data/response, pool metrics, timeout và transport.
- [Reactor Netty — ConnectionProvider](https://projectreactor.io/docs/netty/release/reference/http-client.html#connection-pool): maxConnections, pendingAcquireTimeout, connection lifecycle.
- [Reactor Netty — HTTP Client API](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html): `metrics(enable, uriTagValue)` và client configuration.
- [Spring Framework — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): `http.client.requests` và Micrometer Observation.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/request factory, exchange callback và status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive exchange/body handling.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): connector/ObservationRegistry/codec limits.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connectTimeout, send/sendAsync và lifecycle.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofString/ofByteArray/ofInputStream và header/body timing.
- [Java SE 21 — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): streaming body ownership và close/cancel.
- [Apache HttpClient 5 — Connection Management](https://hc.apache.org/httpcomponents-client-5.5.x/current/tutorial/html/connmgmt.html): pooling, per-route limits và resources.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html): `getTotalStats()` và pool configuration.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP client span conventions và error semantics.
- [OpenTelemetry — Span specification](https://opentelemetry.io/docs/specs/otel/trace/api/): spans, events, attributes và sampling.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency distribution và units.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): p95/p99, histogram configuration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, GET/POST, conditional requests.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing/streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): QUIC transport khác TCP.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log redaction và dữ liệu nhạy cảm.

**Kiểm đúng version** khi triển khai. Các tên meter của Reactor Netty, semantics timeout JDK/Spring/Apache, exporter naming và callback timestamps có thể khác theo bản thư viện; đối chiếu metric samples thực tế trước khi cam kết dashboard/SLO. Các con số trong bảng và faults là mô hình học tập, không phải benchmark production được thực thi trong bài này.

## 36. Ghi nhớ

1. **Total HTTP latency không phải chỉ server time**: có thể bao gồm queue, DNS, TCP, TLS, upload, headers, body và parsing.
2. **Pool wait khác TCP connect**; active/pending pool metrics giúp nhận ra nghẽn capacity.
3. **DNS/connect/TLS không luôn xảy ra trên mỗi attempt** khi connection được tái dùng; missing sample không bằng 0 ms.
4. **HTTP/2 dùng streams multiplexed**, nên socket count không thay thế stream concurrency.
5. **TTFB, headers-ready và body EOF là ba mốc khác nhau**; phải định nghĩa start/end trước khi so sánh.
6. **JDK HttpClient không tự cung cấp full per-request DNS/connect/TLS/pool breakdown**, nhưng `ofInputStream()` giúp tách headers-ready khỏi body consumption.
7. **Spring observations đo client exchange**, không tự biến thành transport phase timers.
8. **Reactor Netty có native resolver/connect/TLS/data/pool meters** khi bật Micrometer và hỗ trợ đúng version.
9. **Apache HC5 PoolStats là snapshots**, không phải một per-request pool-wait timer.
10. **Không cộng timers bị nested/chồng lấp hoặc trừ p95 khác population**.
11. **Phân loại lỗi trước HTTP status riêng** với HTTP 4xx/5xx và body read/parse failure.
12. **Timeout theo phase khác overall deadline**, retry cần budget và idempotency.
13. **Body chưa đọc/đóng có thể làm pool nghẽn**, dù DNS/connect/TLS rất nhanh.
14. **Metric labels phải thấp cardinality và được redact**: không log tokens, cookies hay raw IDs.
15. **Fault injection ở đúng layer** mới chứng minh nguyên nhân; sleep trong server handler đo slow headers, không đo TCP connect.
16. **Tối ưu dựa trên evidence**: sửa pool cleanup, DNS, TLS, upstream headers hay body theo phase đang chi phối.

Khi thiết kế HTTP client tin cậy, câu hỏi không chỉ là **“request mất bao lâu?”** mà là **“thời gian trôi qua ở đâu, trên exchange nào, với kết nối mới hay tái sử dụng, và dữ liệu đo có thực sự phản ánh phase đó không?”**. Tách DNS, TCP connect, TLS handshake, pool wait, headers-ready và body consumption theo đúng phạm vi quan sát giúp chọn timeout, pool size, retry và hướng tối ưu mà không đánh đổi bảo mật, tính chính xác hay khả năng vận hành.











