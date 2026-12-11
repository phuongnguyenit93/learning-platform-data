# Đo ảnh hưởng của HTTP/1.1, HTTP/2 và số stream đồng thời

Một HTTP client có thể gửi cùng một request, tới cùng một server và nhận cùng một JSON, nhưng hiệu năng thay đổi đáng kể tùy giao thức và mức đồng thời. Với HTTP/1.1, client thường cần nhiều TCP connections để phục vụ nhiều request cùng lúc; với HTTP/2, nhiều request có thể được multiplex thành các streams trên một connection. Sự khác biệt này ảnh hưởng đến số socket, TLS handshakes, hàng đợi, latency, throughput, memory và cách upstream bị quá tải.

Tuy nhiên, **HTTP/2 không mặc định nhanh hơn HTTP/1.1 trong mọi tình huống**. Multiplexing giảm nhu cầu mở nhiều connections và tránh một số dạng xếp hàng ở tầng HTTP, nhưng tất cả streams trên cùng TCP connection vẫn chia sẻ congestion control và chịu ảnh hưởng khi packet loss. Giới hạn concurrent streams, flow control, CPU mã hóa/giải mã, kích thước payload, server worker pool và network latency đều có thể thay đổi kết quả.

Bài thuộc chương **Hiệu năng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Ta sẽ thiết kế phép đo công bằng giữa HTTP/1.1 và HTTP/2, tăng dần số request/stream đồng thời, quan sát connection pool và latency percentiles, thực hành với JDK HttpClient và Spring client, rồi diễn giải kết quả để chọn cấu hình phù hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt connection, request, HTTP/2 stream, concurrency và parallelism.
2. Giải thích cách HTTP/1.1 và HTTP/2 xử lý nhiều request đồng thời.
3. Hiểu vai trò của keep-alive, connection pool, multiplexing và SETTINGS_MAX_CONCURRENT_STREAMS.
4. Nhận diện head-of-line blocking ở tầng HTTP/1.1 và ảnh hưởng packet loss ở TCP.
5. Thiết kế benchmark kiểm soát payload, concurrency, TLS, server capacity và connection reuse.
6. Đo throughput, p50/p95/p99, time-to-first-byte, body completion, error rate và resource usage.
7. Cấu hình JDK HttpClient để yêu cầu HTTP/1.1 hoặc HTTP/2 và xác minh protocol thực tế được thương lượng.
8. Phân biệt số HTTP/2 streams với số TCP connections và giới hạn pool.
9. Kiểm tra ảnh hưởng của concurrency tới connection pool, event loops, queue và upstream.
10. Đưa ra lựa chọn protocol dựa trên workload và SLO thay vì dựa vào một con số throughput.

## 2. Những khái niệm cần tách biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **TCP connection** | Kênh truyền byte giữa hai đầu TCP; với HTTPS, TLS được thiết lập trên connection |
| **HTTP request** | Một yêu cầu logic gửi tới server |
| **HTTP/1.1 exchange** | Request và response trên một connection theo cơ chế tuần tự thông dụng |
| **HTTP/2 stream** | Một luồng trao đổi request/response độc lập về mặt framing trong một connection |
| **Concurrency** | Số công việc đang được tiến hành trong cùng khoảng thời gian |
| **Parallelism** | Số công việc thực sự chạy đồng thời trên CPU/worker |
| **Connection pool** | Quản lý connections có thể tái sử dụng, giới hạn số lượng và thời gian chờ |
| **In-flight requests** | Số request đã bắt đầu nhưng chưa hoàn tất |
| **Active streams** | Số HTTP/2 streams đang hoạt động trên connection hoặc toàn client |
| **Throughput** | Số request hoàn thành trong một đơn vị thời gian |
| **Latency** | Thời gian từ mốc bắt đầu được chọn tới mốc hoàn tất được chọn |

Một client có 100 requests in-flight không có nghĩa có 100 TCP connections. Với HTTP/1.1, thư viện có thể mở nhiều connections hoặc xếp request vào hàng chờ. Với HTTP/2, nhiều streams có thể dùng chung một connection, nhưng số stream được phép hoạt động còn phụ thuộc peer và implementation.

### Concurrency không phải số thread

WebClient có thể xử lý nhiều request concurrent trên một nhóm event-loop threads. Một test dùng 100 threads không đồng nghĩa client đang dùng 100 connections hoặc server chạy 100 CPU tasks song song. Hãy đo riêng số workers, in-flight requests, active connections và active streams.

## 3. HTTP/1.1: nhiều request thường cần nhiều connections

HTTP/1.1 hỗ trợ persistent connections qua keep-alive. Sau khi một response được đọc hết, connection có thể được dùng lại cho request tiếp theo. Tuy nhiên, cách sử dụng thông dụng của các client hiện đại là **một exchange tại một thời điểm trên mỗi connection**; HTTP/1.1 pipelining không được dùng rộng rãi vì các vấn đề ordering và middlebox compatibility.

~~~text
HTTP/1.1 — 4 request đồng thời (minh họa)

Client                    Server
  |--- TCP connection A ----->| GET /a
  |<---------------------------| 200 /a
  |
  |--- TCP connection B ----->| GET /b
  |<---------------------------| 200 /b
  |
  |--- TCP connection C ----->| GET /c
  |<---------------------------| 200 /c
  |
  |--- TCP connection D ----->| GET /d
  |<---------------------------| 200 /d

Mỗi connection có thể được keep-alive để tái sử dụng.
~~~

Nếu chỉ có một connection HTTP/1.1 và không dùng pipelining, nhiều requests đồng thời có thể phải đợi exchange trước kết thúc. Một client có thể mở thêm connections tới cùng host để tăng concurrency, trong giới hạn pool và chính sách server.

### Chi phí khi tăng connections

- Nhiều TCP handshakes nếu connection không được tái sử dụng.
- Nhiều TLS handshakes và TLS state nếu dùng HTTPS.
- Tăng socket, file descriptors, kernel buffers và memory.
- Có thể làm server tốn threads/connection slots hoặc chạm giới hạn.
- Nhiều connections không đồng nghĩa throughput tăng tuyến tính; server hoặc network vẫn có giới hạn.

**Keep-alive rất quan trọng trong benchmark.** Nếu mỗi request mở một connection mới, phép đo chủ yếu phản ánh connection setup/TLS handshake và không so sánh đúng workload persistent HTTP client.

## 4. HTTP/2: multiplex nhiều streams trên connection

HTTP/2 dùng binary framing và một connection có thể mang nhiều streams. Frames của các streams được xen kẽ trên cùng TCP connection, trong khi mỗi stream giữ state riêng cho request/response.

~~~text
HTTP/2 — 4 streams trên một TCP connection

Client                         Server
  |======= TCP + TLS =============|
  |                               |
  |-- HEADERS stream 1 ---------->|
  |-- HEADERS stream 3 ---------->|
  |-- HEADERS stream 5 ---------->|
  |-- HEADERS stream 7 ---------->|
  |<-- DATA stream 5 -------------|
  |<-- DATA stream 1 -------------|
  |<-- DATA stream 7 -------------|
  |<-- DATA stream 3 -------------|
  |                               |
  |======= same connection =======|

Các frames có thể xen kẽ; stream ID phân biệt exchange.
~~~

Lợi ích thường gặp:

- Nhiều request đồng thời mà không cần một TCP connection cho mỗi request.
- Giảm số lần TCP/TLS setup khi reuse connection.
- Header compression bằng HPACK giảm overhead header lặp.
- Multiplexing giảm xếp hàng kiểu một-request-mỗi-connection ở HTTP/1.1.
- Flow control theo stream và connection giúp kiểm soát lượng DATA đang truyền.

Nhưng HTTP/2 **không loại bỏ mọi head-of-line blocking**: các streams vẫn dùng chung một TCP byte stream. Packet bị mất có thể làm TCP chờ retransmission trước khi dữ liệu sau đó được giao lên HTTP/2 layer. HTTP/3 dùng QUIC để xử lý vấn đề ở transport theo cách khác; đó là giao thức khác và nằm ngoài phép so sánh HTTP/1.1 với HTTP/2 trong bài này.

## 5. Số stream đồng thời và SETTINGS_MAX_CONCURRENT_STREAMS

HTTP/2 peer có thể gửi setting `SETTINGS_MAX_CONCURRENT_STREAMS` để giới hạn số streams đồng thời mà peer cho phép phía bên kia mở. Đây là giới hạn **theo hướng** của stream initiation; client và server có thể quảng bá giá trị khác nhau.

Ví dụ minh họa:

~~~text
Server quảng bá:
SETTINGS_MAX_CONCURRENT_STREAMS = 100

Client muốn gửi:
  1..100 streams -> Có thể mở đồng thời
  101..200       -> Có thể phải chờ hoặc dùng connection khác
~~~

Không hiểu setting này như “toàn server chỉ xử lý 100 request”. Giá trị có thể áp dụng theo connection, server có thể có nhiều connections, và implementation có thể mở connection mới hoặc xếp hàng khi đạt giới hạn. Hãy đo số connections thực và stream behavior của thư viện đang sử dụng.

### Giới hạn stream không phải giới hạn concurrency toàn ứng dụng

Một service có thể có:

- 500 in-flight application operations.
- 2 HTTP/2 connections tới cùng host.
- 100 active streams trên mỗi connection theo giới hạn peer.
- Phần còn lại đang đợi ở client-side queue hoặc pool.

Số liệu thực tế phụ thuộc HTTP client, peer settings, flow control, connection coalescing và proxy. Đừng lấy một setting riêng lẻ để dự đoán throughput toàn hệ thống.

## 6. Flow control và backpressure trong HTTP/2

HTTP/2 có flow control cho DATA frames ở cả stream và connection level. Receiver quảng bá window; sender không được vượt giới hạn flow-control window chưa được cập nhật. Cơ chế này giúp receiver không bị tràn buffer, nhưng có thể làm throughput giảm nếu window nhỏ so với bandwidth-delay product hoặc consumer đọc chậm.

Các yếu tố liên quan:

- Stream-level flow control window.
- Connection-level flow control window.
- WINDOW_UPDATE frames.
- Consumer tốc độ chậm, buffer và backpressure.
- Kích thước response body và số streams cùng truyền dữ liệu.
- Proxy/gateway có thể có flow-control policy khác origin server.

Ví dụ một response download lớn chia sẻ connection với nhiều request nhỏ: stream lớn có thể chiếm phần đáng kể bandwidth/window, trong khi các stream khác vẫn cạnh tranh cùng transport. Cần benchmark hỗn hợp payload nhỏ/lớn, không chỉ thử nhiều JSON response 1 KB giống nhau.

**Không kết luận “multiplexing bằng nhau với tốc độ độc lập”.** Streams không bị tuần tự hóa theo HTTP exchange như HTTP/1.1 thông thường, nhưng vẫn chia sẻ network, TCP congestion window, CPU, flow-control windows và server capacity.

## 7. Khi nào HTTP/2 có lợi, khi nào không?

| Workload | HTTP/1.1 có thể phù hợp | HTTP/2 có thể có lợi |
| --- | --- | --- |
| Ít request, payload nhỏ | Đủ nhanh, đơn giản | Khác biệt có thể không đáng kể |
| Nhiều request nhỏ đồng thời | Cần pool nhiều connections | Multiplex giảm connection count |
| Nhiều request tới cùng host | Pool/keep-alive hoạt động tốt | Reuse một vài connections/streams |
| Upload/download lớn đồng thời | Nhiều connections cạnh tranh bandwidth | Flow control và multiplex cần đo |
| Network có packet loss | Nhiều connections có thể cô lập một số luồng | Một TCP loss có thể ảnh hưởng nhiều streams trên connection |
| Server giới hạn connection | Có thể chạm max connections | Ít connections hơn, nhưng stream limit vẫn tồn tại |
| Proxy/legacy middlebox | HTTP/1.1 có thể tương thích rộng | Cần xác nhận proxy hỗ trợ HTTP/2 end-to-end |
| TLS setup là chi phí lớn | Connection reuse giảm chi phí | Có thể giảm số TCP/TLS handshakes thêm |
| Server CPU-bound | Protocol ít thay đổi bottleneck | Multiplex không tăng năng lực CPU server |

Đây là xu hướng để hình thành giả thuyết, không phải kết quả benchmark. **Đo workload thật** với latency, payload, error rate và giới hạn server thực tế.

## 8. Connection pool và HTTP/2 không phải một khái niệm

| Thành phần | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| TCP connection | Thường cần nhiều để đạt concurrency cao | Có thể ít connections hơn |
| Exchange per connection | Thông dụng là một exchange active | Nhiều streams active |
| Pool limit | Giới hạn số connections | Giới hạn connections; stream limit riêng |
| Pending queue | Chờ connection rảnh hoặc mở connection mới | Có thể chờ stream slot/connection hoặc mở connection khác |
| Connection reuse | Quan trọng | Vẫn quan trọng |
| Server overload | Nhiều sockets có thể làm tăng connection pressure | Nhiều streams có thể làm tăng request pressure |
| Metrics cần xem | Active/idle/pending connections | Connections + active/pending streams |

Một WebClient sử dụng Reactor Netty có thể cấu hình `ConnectionProvider`; Apache HttpClient 5 có connection manager; JDK HttpClient quản lý kết nối bên trong. Các API và khả năng cấu hình khác nhau. Không chuyển trực tiếp một giá trị `maxConnections=100` từ thư viện này sang thư viện kia rồi cho rằng concurrency tương đương.

### Một ví dụ pool saturation

Nếu HTTP/1.1 pool cho phép 10 connections và mỗi connection chỉ xử lý một exchange tại một thời điểm, 100 request cùng tới có thể có 10 request đang chạy và phần còn lại chờ. Với HTTP/2, một connection có thể hỗ trợ nhiều streams, nhưng stream limit và server processing capacity quyết định số request thực sự tiến triển. Dù protocol nào, pending queue không giới hạn có thể làm memory và latency tăng không kiểm soát.

## 9. Concurrency cần tăng theo từng mức

Không bắt đầu benchmark với hàng nghìn requests đồng thời ngay lập tức. Chạy nhiều mức tải để nhìn thấy điểm gãy:

~~~text
Concurrency
  1  -> baseline latency
  4  -> low concurrency
  8  -> moderate
 16  -> typical service load
 32  -> higher load
 64  -> stress
128  -> saturation exploration
        |
        v
Measure p50/p95/p99, throughput, errors, CPU, pool, streams
~~~

Các mức 1, 4, 8, 16, 32, 64, 128 chỉ là ví dụ. Chọn theo số in-flight requests thật của ứng dụng và capacity của môi trường. Có thể dùng **closed-loop** load (mỗi worker gửi request mới sau khi request trước hoàn tất) hoặc **open-loop** load (đưa request theo arrival rate độc lập). Hai mô hình trả lời câu hỏi khác nhau.

### Closed-loop và coordinated omission

Trong closed-loop, khi server chậm, worker gửi ít request hơn. Một benchmark có thể báo latency của requests đã được gửi thấp hơn thực tế của một hệ thống có arrival rate cố định. Đây là một dạng coordinated omission.

Nếu production nhận request theo arrival rate gần cố định, hãy bổ sung open-loop load test và dùng công cụ/thiết lập có khả năng ghi nhận thời gian chờ từ lúc request **đáng lẽ** được phát. Đừng chỉ dùng worker blocking để mô phỏng mọi workload.

## 10. Chọn metric để so sánh

Ít nhất cần ghi:

| Metric | Ý nghĩa |
| --- | --- |
| Requests completed/sec | Throughput thực tế |
| p50 latency | Trải nghiệm điển hình |
| p95 latency | Độ trễ ở nhóm request chậm |
| p99 latency | Tail latency |
| Error/timeout rate | Độ tin cậy khi tải tăng |
| Active TCP connections | Số kết nối đang dùng |
| Idle connections | Khả năng reuse |
| Pending connection acquires | Áp lực pool |
| Active HTTP/2 streams | Multiplex concurrency |
| Pending stream/request queue | Chờ do stream limit/transport |
| TLS handshake count/time | Chi phí kết nối bảo mật |
| Bytes/request | Ảnh hưởng payload/compression |
| Client CPU, heap, thread count | Chi phí phía client |
| Server CPU, queue, memory | Bottleneck phía server |
| TCP retransmits/resets | Ảnh hưởng mạng |
| Negotiated protocol | HTTP/1.1 hay HTTP/2 thực sự |

### Đừng chỉ nhìn throughput trung bình

Hai cấu hình có thể đạt cùng 10.000 requests/s, nhưng một cấu hình có p99 80 ms còn cấu hình kia p99 2 giây và timeout tăng. Nếu SLO yêu cầu 99% request dưới 300 ms, cấu hình thứ hai không thể coi là tốt hơn chỉ vì throughput cao hơn.

### Đo đúng ranh giới latency

- **Client end-to-end latency:** từ lúc application bắt đầu call tới khi response body được consume/validate.
- **Time to first byte/headers:** từ lúc gửi tới khi response headers tới.
- **Body completion time:** từ mốc đã nhận headers tới khi body hoàn tất.
- **Pool wait/acquire latency:** thời gian chờ connection hoặc stream capacity.
- **Server processing time:** đo tại server nếu cần tách network và application.
- **Overall operation latency:** bao gồm retries/backoff/fallback nếu đó là trải nghiệm caller.

Không so p95 của time-to-headers bên này với p95 của full-body completion bên kia.

## 11. Kiểm soát biến số trong benchmark

Muốn so HTTP/1.1 với HTTP/2, giữ các yếu tố sau giống nhau:

1. **Cùng endpoint và server build:** không thay code server giữa hai phép đo.
2. **Cùng payload:** response body, request body và content encoding.
3. **Cùng network path:** cùng host/region/proxy/TLS termination.
4. **Cùng TLS policy:** cipher suites, cert chain, resumption và trust config.
5. **Cùng keep-alive strategy:** tránh một bên mở connection mỗi request.
6. **Cùng concurrency và request arrival model:** không so 50 workers với 50.000 RPS.
7. **Cùng client library/runtime:** nếu mục tiêu là so protocol; nếu so thư viện, tách thí nghiệm riêng.
8. **Warm-up trước khi đo:** JIT, connection pool, DNS và TLS session.
9. **Đo protocol negotiated:** HTTP/2 request có thể fallback xuống HTTP/1.1.
10. **Chạy nhiều vòng:** đảo thứ tự hoặc xen kẽ protocol để giảm bias do nhiệt/CPU/background load.
11. **Không đặt load generator và server trên cùng máy khi đo capacity thật:** nếu buộc phải local, ghi rõ đây chỉ là micro/integration benchmark.
12. **Lưu cấu hình và raw results:** protocol, concurrency, payload, version JDK/library/server, p95/p99 và errors.

### Warm connection và cold connection là hai thí nghiệm khác nhau

- **Warm:** connection đã mở, TLS đã handshake, pool đã có connection; đo exchange và body.
- **Cold:** connection mới, DNS/TCP/TLS setup được tính vào latency.
- **Mixed:** workload thực có tỷ lệ connection mới/reuse cụ thể.

Không dùng warm-only benchmark để kết luận cold-start latency; cũng không dùng new-client-per-request nếu production tái sử dụng singleton client.

## 12. HTTP/2 phải được thương lượng thật

Với HTTPS, HTTP/2 thường được thương lượng qua TLS ALPN. Client yêu cầu HTTP/2 không đồng nghĩa server đã chọn HTTP/2. Nếu server/proxy không hỗ trợ, client có thể dùng HTTP/1.1 tùy API và runtime.

Cần xác minh:

- Server listener có HTTP/2 enabled không.
- TLS ALPN có quảng bá `h2` không.
- Proxy/load balancer có giữ HTTP/2 hay terminate rồi chuyển HTTP/1.1 tới backend.
- Client response báo protocol nào.
- Dashboard/load test phân nhóm theo negotiated protocol.
- Có connection coalescing hoặc nhiều origin/authority làm thay đổi connection count không.

**Không kết luận từ cấu hình builder.** Trong JDK, kiểm tra `HttpResponse.version()` của từng response. Với Reactor Netty, quan sát protocol/connection metrics và server access logs theo khả năng version; không giả định mọi API expose negotiated protocol theo cùng cách.

## 13. JDK HttpClient: yêu cầu protocol và xác minh response

JDK HttpClient hỗ trợ yêu cầu phiên bản qua `HttpClient.Builder.version(...)`. Ví dụ:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient http1 = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpClient http2 = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .build();
~~~

Dùng cùng một URI, request headers, body handler và concurrency để so sánh. Với HTTPS endpoint hỗ trợ ALPN, JDK có thể thương lượng HTTP/2; nếu không hỗ trợ, kết quả có thể dùng HTTP/1.1. Ghi actual version:

~~~java
var response = http2.send(
        request, java.net.http.HttpResponse.BodyHandlers.ofString());

System.out.println("Negotiated: " + response.version());
~~~

Trong benchmark thật, **đếm phân bố** `response.version()` của mọi response, không chỉ in một response đầu tiên. Nếu muốn so protocol riêng biệt, loại hoặc báo riêng các requests đã fallback.

### Một client instance cho mỗi scenario

Tạo một `HttpClient` cho scenario HTTP/1.1 và một client cho HTTP/2, sau đó tái sử dụng mỗi client cho toàn bộ requests của scenario. Không tạo client per request, vì sẽ làm thay đổi connection reuse và TLS handshakes.

### HTTP/2 server fixture cần TLS/ALPN

JDK HttpClient có thể kiểm tra HTTP/1.1 dễ với local server; để test HTTP/2 cần server fixture thật sự hỗ trợ HTTP/2 theo cách JDK client thương lượng. Hãy dùng local TLS server phù hợp (ví dụ Jetty/Netty có HTTP/2 module) với test certificate và trust config. Đừng dùng HTTP/1.1-only WireMock rồi kết luận HTTP/2 benchmark thành công chỉ vì builder đã đặt `HTTP_2`.

Nếu muốn đo ảnh hưởng của stream limit, cấu hình server fixture quảng bá một giá trị `SETTINGS_MAX_CONCURRENT_STREAMS` xác định (ví dụ 16 hoặc 64) và ghi lại setting/connection count trong log. Chạy cùng workload với concurrency thấp hơn, bằng và cao hơn giới hạn. Quan sát client queue, số connections và active streams để biết client xếp hàng hay mở connection bổ sung. Giá trị setting chỉ có ý nghĩa trong phạm vi connection/direction; không suy ra đó là giới hạn xử lý toàn server.

## 14. JDK HttpClient: benchmark harness với concurrency cố định

Đoạn code dưới đây là **integration benchmark tối giản**, không phải microbenchmark chính xác. Nó dùng một thread pool cố định để giới hạn số calls đồng thời, một HttpClient được tái sử dụng và BodyHandler bỏ body sau khi nhận để tránh giữ dữ liệu trong test. Nó ghi latency từng request, status, protocol thực tế và throughput toàn vòng chạy.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

public class HttpProtocolBenchmark {

    record Sample(
            long latencyNanos,
            int status,
            HttpClient.Version version,
            String error) {}

    record Report(
            int requests,
            int success,
            int errors,
            double requestsPerSecond,
            long p50Micros,
            long p95Micros,
            long p99Micros,
            String negotiatedVersions) {}

    static HttpClient newClient(HttpClient.Version requestedVersion) {
        return HttpClient.newBuilder()
                .version(requestedVersion)
                .connectTimeout(Duration.ofSeconds(2))
                .build();
    }

    static Report run(
            HttpClient client,
            URI uri,
            int concurrency,
            int totalRequests) throws Exception {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        ExecutorService workers =
                Executors.newFixedThreadPool(concurrency);

        try {
            List<Callable<Sample>> jobs = new ArrayList<>();
            for (int i = 0; i < totalRequests; i++) {
                jobs.add(() -> {
                    long start = System.nanoTime();
                    try {
                        HttpResponse<Void> response = client.send(
                                request,
                                HttpResponse.BodyHandlers.discarding());

                        return new Sample(
                                System.nanoTime() - start,
                                response.statusCode(),
                                response.version(),
                                null);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        return new Sample(
                                System.nanoTime() - start,
                                -1, null, "INTERRUPTED");
                    } catch (IOException failure) {
                        return new Sample(
                                System.nanoTime() - start,
                                -1, null,
                                failure.getClass().getSimpleName());
                    }
                });
            }

            long wallStart = System.nanoTime();
            List<Future<Sample>> futures = workers.invokeAll(jobs);
            long wallNanos = System.nanoTime() - wallStart;

            List<Sample> samples = new ArrayList<>();
            for (Future<Sample> future : futures) {
                samples.add(future.get());
            }

            List<Long> latencies = samples.stream()
                    .map(Sample::latencyNanos)
                    .sorted()
                    .toList();

            int success = (int) samples.stream()
                    .filter(s -> s.status() >= 200 && s.status() < 300)
                    .count();

            int errors = totalRequests - success;

            String versions = samples.stream()
                    .filter(s -> s.version() != null)
                    .collect(Collectors.groupingBy(
                            s -> s.version().toString(),
                            Collectors.counting()))
                    .toString();

            double seconds = wallNanos / 1_000_000_000.0;

            return new Report(
                    samples.size(),
                    success,
                    errors,
                    samples.size() / seconds,
                    percentileMicros(latencies, 0.50),
                    percentileMicros(latencies, 0.95),
                    percentileMicros(latencies, 0.99),
                    versions);
        } finally {
            workers.shutdownNow();
            workers.awaitTermination(3, TimeUnit.SECONDS);
        }
    }

    static long percentileMicros(List<Long> sortedNanos, double p) {
        if (sortedNanos.isEmpty()) return 0;
        int index = (int) Math.ceil(p * sortedNanos.size()) - 1;
        index = Math.max(0, Math.min(index, sortedNanos.size() - 1));
        return TimeUnit.NANOSECONDS.toMicros(sortedNanos.get(index));
    }

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(args[0]);
        int concurrency = Integer.parseInt(args[1]);
        int totalRequests = Integer.parseInt(args[2]);

        HttpClient h1 = newClient(HttpClient.Version.HTTP_1_1);
        HttpClient h2 = newClient(HttpClient.Version.HTTP_2);

        // Chạy warm-up riêng trước phần đo; không cộng vào report.
        run(h1, uri, concurrency, 200);
        run(h2, uri, concurrency, 200);

        Report h1Report = run(h1, uri, concurrency, totalRequests);
        Report h2Report = run(h2, uri, concurrency, totalRequests);

        System.out.println("HTTP/1.1: " + h1Report);
        System.out.println("HTTP/2:   " + h2Report);
    }
}
~~~

### Cách đọc kết quả

- `requestsPerSecond` là throughput của vòng chạy gồm các request hoàn tất hoặc thất bại; xem cùng success/error count.
- p50/p95/p99 tính từ từng request duration, không chỉ latency trung bình.
- `negotiatedVersions` đếm version trả về từ mỗi response. Nếu cấu hình H2 nhưng nhiều response là HTTP_1_1, phép đo không phải HTTP/2 thuần.
- `BodyHandlers.discarding()` tiêu thụ body mà không giữ toàn bộ payload; nếu workload thật cần JSON decode/file streaming, chạy thêm benchmark body processing riêng.
- Hai client được tạo một lần và tái sử dụng; không mở client per request.
- Mỗi scenario dùng cùng concurrency và tổng số requests.

### Giới hạn của harness

- Đây là **closed-loop** với số worker cố định, không mô phỏng arrival rate độc lập.
- Warm-up 200 requests chỉ là ví dụ; xác định warm-up theo JIT, TLS và pool stabilization của môi trường.
- Chạy nhiều vòng và đảo thứ tự H1/H2 để giảm bias.
- Harness này tính latency từ lúc worker bắt đầu gọi client; thời gian task chờ trong executor queue không nằm trong từng request latency. Throughput wall-clock vẫn tính toàn vòng chạy. Với workload arrival-rate cố định, dùng open-loop generator.
- Nếu server không hỗ trợ H2, client có thể fallback; kiểm tra protocol distribution trước khi so.
- Không đặt load generator và server trên cùng host khi cần đo năng lực production.
- Với payload lớn, dùng bounded streaming consumer và đo full-body completion thay vì `discarding`.
- Nếu client có retry, ghi số attempts riêng; harness cơ bản này không tự retry.
- Dùng một benchmark runner độc lập như k6/Gatling/Locust hoặc công cụ load test nội bộ để xác minh kết quả dưới open-loop traffic.

**JMH không phải lựa chọn mặc định để đo end-to-end HTTP qua mạng.** JMH phù hợp đo micro-operation như serialization, mapping hoặc header preparation; socket, server scheduling, TLS, network jitter và external service cần integration/load benchmark có kiểm soát.

## 15. Chạy ma trận benchmark thay vì một lần đo

Không chỉ chạy H1 với concurrency 50 và H2 với concurrency 50 rồi kết luận. Tạo ma trận:

| Protocol | Concurrency | Payload | Mục đích |
| --- | ---: | --- | --- |
| HTTP/1.1 | 1 | 1 KB | Baseline |
| HTTP/2 | 1 | 1 KB | Overhead protocol khi không multiplex |
| HTTP/1.1 | 8 | 1 KB | Concurrency thấp |
| HTTP/2 | 8 | 1 KB | Multiplex ở mức thấp |
| HTTP/1.1 | 32 | 1 KB | Tăng pool/connection pressure |
| HTTP/2 | 32 | 1 KB | Stream concurrency |
| HTTP/1.1 | 128 | 1 KB | Stress |
| HTTP/2 | 128 | 1 KB | Stream limit/saturation |
| HTTP/1.1 | 32 | 64 KB | Payload trung bình |
| HTTP/2 | 32 | 64 KB | Flow control và bandwidth |
| HTTP/1.1 | 16 | 1 MB | Body lớn |
| HTTP/2 | 16 | 1 MB | Stream/connection flow control |

Chỉ tăng một chiều mỗi lần. Sau khi có kết quả baseline, thêm các thí nghiệm payload mix, latency cao, packet loss, server concurrency limit và cold connection.

### Tăng concurrency theo step

~~~text
Run 1: concurrency = 1
Run 2: concurrency = 4
Run 3: concurrency = 8
Run 4: concurrency = 16
Run 5: concurrency = 32
Run 6: concurrency = 64
Run 7: concurrency = 128
        |
        v
Plot throughput and p95/p99 against concurrency
        |
        v
Identify saturation knee and SLO boundary
~~~

Điểm đáng quan tâm là **saturation knee**: vùng tăng concurrency thêm nhưng throughput tăng ít, trong khi p95/p99, pending queue hoặc errors tăng mạnh. Không cần đẩy tải tới khi server crash để biết cấu hình vượt SLO.

## 16. Spring RestClient: dùng cùng JDK transport để so protocol

Nếu ứng dụng dùng Spring RestClient và muốn so HTTP/1.1/HTTP/2 với JDK transport, có thể cấu hình JDK HttpClient theo version rồi bọc qua `JdkClientHttpRequestFactory`.

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class RestClientProtocolConfiguration {

    @Bean
    RestClient http1RestClient(RestClient.Builder builder) {
        HttpClient transport = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        return builder
                .baseUrl("https://api.example")
                .requestFactory(new JdkClientHttpRequestFactory(transport))
                .build();
    }

    @Bean
    RestClient http2RestClient(RestClient.Builder builder) {
        HttpClient transport = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        return builder
                .baseUrl("https://api.example")
                .requestFactory(new JdkClientHttpRequestFactory(transport))
                .build();
    }
}
~~~

Đây là cấu hình minh họa cho Spring Framework có `JdkClientHttpRequestFactory` (Spring 6+). Xác nhận request factory và JDK runtime của dự án hỗ trợ protocol mong muốn. Client H2 vẫn cần server TLS/ALPN tương thích.

### Điều kiện để phép đo RestClient công bằng

- Cùng Spring version, message converters, interceptors và observation settings.
- Cùng body type và cùng điểm kết thúc đo.
- Không để một client dùng JDK transport, client kia dùng Apache mà lại kết luận khác biệt do HTTP version.
- Nếu Spring request factory không expose negotiated version, lấy bằng transport/server instrumentation hoặc chạy đối chiếu trực tiếp với JDK client.
- Đo request factory/connection setup và body handling; đừng chỉ so số dòng code cấu hình.

## 17. Spring WebClient với Reactor Netty: chọn HTTP protocol

Reactor Netty hỗ trợ các protocol HTTP client như `HTTP11`, `H2` và `H2C` tùy phiên bản. Với HTTPS HTTP/2, cấu hình transport yêu cầu H2 và để TLS ALPN thương lượng với server:

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;

HttpClient h1Transport = HttpClient.create()
        .protocol(HttpProtocol.HTTP11);

HttpClient h2Transport = HttpClient.create()
        .protocol(HttpProtocol.H2);

WebClient h1Client = WebClient.builder()
        .baseUrl("https://api.example")
        .clientConnector(new ReactorClientHttpConnector(h1Transport))
        .build();

WebClient h2Client = WebClient.builder()
        .baseUrl("https://api.example")
        .clientConnector(new ReactorClientHttpConnector(h2Transport))
        .build();
~~~

Phần cần dùng là `reactor.netty.http.HttpProtocol`. Tên enum và behavior cần kiểm tra theo Reactor Netty version đã pin. `H2` thường là HTTP/2 over TLS; `H2C` là HTTP/2 cleartext và không tương đương HTTPS + ALPN trong production.

### Đừng tạo connector/provider mới cho mỗi request

Tạo transport/client một lần theo dependency hoặc benchmark scenario, rồi tái sử dụng. Nếu mỗi request có một ConnectionProvider riêng, số connections/threads tăng không kiểm soát và benchmark không còn đo đúng connection reuse.

### HTTP/2 protocol được chọn nhưng server không hỗ trợ

Nếu H2 được yêu cầu mà endpoint không thương lượng được H2, request có thể thất bại hoặc hành vi fallback tùy transport/config. Hãy ghi actual negotiated protocol bằng instrumentation của client/server; không suy ra chỉ từ việc `protocol(HttpProtocol.H2)` đã được gọi.

### Đặt giới hạn số exchanges đồng thời trong WebClient

Với WebClient reactive, có thể giới hạn số operations đang được subscribe bằng `flatMap(..., concurrency)`. Đây là giới hạn concurrency **ở tầng ứng dụng**, không phải cấu hình SETTINGS của HTTP/2:

~~~java
import java.time.Duration;
import java.util.List;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record WebSample(long elapsedNanos, int status, String error) {}

List<WebSample> runReactiveLoad(
        WebClient client, int totalRequests, int concurrency) {

    return Flux.range(0, totalRequests)
            .flatMap(index -> {
                long start = System.nanoTime();
                return client.get()
                        .uri("/bench/{id}", index)
                        .exchangeToMono(response ->
                                response.bodyToMono(String.class)
                                        .defaultIfEmpty("")
                                        .map(body -> new WebSample(
                                                System.nanoTime() - start,
                                                response.statusCode().value(),
                                                null)))
                        .onErrorResume(error -> Mono.just(
                                new WebSample(
                                        System.nanoTime() - start,
                                        -1,
                                        error.getClass().getSimpleName())));
            }, concurrency)
            .collectList()
            .block(Duration.ofMinutes(2));
}
~~~

Đoạn code minh họa closed-loop reactive load: khi một operation hoàn tất, `flatMap` có thể subscribe operation tiếp theo, giữ tối đa số operations theo tham số concurrency. `block()` chỉ chạy ở thread benchmark/main, **không** gọi từ Reactor event-loop. Nó đọc body thành String nên chỉ phù hợp payload nhỏ; với file lớn hãy stream vào bounded sink và đo tới khi hoàn tất ghi/validate. Với phép đo HTTP status, đoạn code giữ status của mọi response, kể cả 4xx/5xx; error transport được đánh dấu `-1`.

Đây là application-level concurrency, không chứng minh có cùng số HTTP/2 streams đang active. Client có thể queue, mở thêm connection, hoặc peer giới hạn stream count. Cần đọc transport/server metrics để biết số streams thực tế.

## 18. Spring Boot observation và Reactor Netty metrics

Để diễn giải hiệu năng, bật observability ở hai lớp:

**Spring HTTP client observation** mô tả request/response ở tầng framework, như method, URI template, status và duration.

**Reactor Netty transport metrics** mô tả connection pool, active/idle/pending connections, acquire time và transport behavior khi được bật.

Không phải mọi Reactor Netty version tự bật mọi metrics. Kiểm tra `ConnectionProvider`/HttpClient metrics configuration và Micrometer registry đang dùng.

JDK HttpClient không cung cấp một API public ổn định để đọc trực tiếp toàn bộ connection-pool state hoặc số HTTP/2 streams đang active. Với JDK client, kết hợp response protocol, JFR/OS socket metrics, server-side stream metrics và application-level in-flight counters. Không phụ thuộc vào system properties hoặc class nội bộ không được cam kết ổn định giữa các JDK releases.

Các nhóm metrics nên thu thập:

| Nhóm | Ví dụ dữ liệu |
| --- | --- |
| HTTP exchange | Count, duration, status/outcome |
| Connection provider | Active, idle, total, pending |
| Pool acquisition | Acquire time, timeout, rejection |
| HTTP/2 | Active streams/stream limits nếu transport expose |
| Event loop | Thread count, pending tasks, utilization |
| JVM | CPU, heap, allocation, GC pause, direct memory |
| OS/network | Socket count, retransmits, resets, bandwidth |
| Server | Request queue, worker utilization, CPU, response time |

### Cardinality và tags

Dùng URI template/operation name hữu hạn. Không gắn productId, tenantId, requestId hoặc URL query vào metrics. Nếu cần phân tích theo protocol, tag `protocol=HTTP_1_1|HTTP_2` có số giá trị hữu hạn. Đừng gắn connection ID hoặc stream ID thành metric labels; đó là định danh mỗi connection/request và tạo cardinality lớn.

### Dashboard tối thiểu

- Throughput và error rate theo protocol.
- p50/p95/p99 theo concurrency level.
- Active/idle/pending connections.
- Active/pending HTTP/2 streams nếu có.
- Pool acquire latency/timeouts.
- Client/server CPU và GC.
- Network retransmits/resets.
- Tỷ lệ negotiated H2 so với H1 fallback.

## 19. Đọc kết quả: tìm bottleneck trước khi chọn protocol

### Trường hợp A: HTTP/2 giảm connections, p95 tương đương

Đây vẫn có thể là lợi ích: ít sockets/TLS sessions và tài nguyên client/server thấp hơn. Nếu SLO không cải thiện, lợi ích chính có thể là resource efficiency thay vì latency.

### Trường hợp B: HTTP/2 tăng throughput nhưng p99 xấu đi

Có thể server nhận nhiều requests đồng thời hơn nhưng queue/worker/database bị bão hòa. Multiplexing giúp đưa request tới server nhanh hơn, không tự tăng khả năng xử lý backend. Giảm concurrency/bulkhead hoặc tối ưu server thay vì tiếp tục tăng streams.

### Trường hợp C: HTTP/2 chậm hơn ở concurrency thấp

Chi phí protocol/ALPN/flow-control/implementation hoặc server configuration có thể lấn át lợi ích multiplexing khi chỉ có vài requests. Ở tải thấp, chênh lệch có thể không đáng kể; đo warm/cold và payload thực tế.

### Trường hợp D: HTTP/1.1 có nhiều connections nhưng p99 thấp hơn

Nhiều TCP connections có thể phân tán packet loss hoặc tận dụng server architecture tốt hơn trong một số network. Nhưng cần xem resource cost và connection churn; không kết luận H1 luôn tốt hơn.

### Trường hợp E: HTTP/2 active streams thấp hơn concurrency yêu cầu

Có thể peer giới hạn concurrent streams, client queue hoặc flow-control/connector đang giữ backpressure. Kiểm tra SETTINGS, connection count, pending acquisitions và stream metrics; không chỉ tăng client worker threads.

## 20. Vì sao tăng concurrency có thể làm mọi thứ tệ hơn?

Concurrency giúp che latency khi có tài nguyên rảnh, nhưng khi vượt capacity:

- Server queue tăng, p95/p99 tăng.
- Thread pool/database pool bị cạn.
- HTTP client pool pending queue tăng.
- HTTP/2 stream limit khiến requests chờ.
- Memory tăng do response bodies/buffers đang chờ consumer.
- Retry làm traffic amplification và upstream càng quá tải.
- Timeout/cancellation tạo thêm churn và công việc cleanup.
- TCP congestion/loss tăng retransmits.

~~~text
Throughput
   ^
   |                   ________
   |               ___/
   |           ___/
   |       ___/
   |   ___/
   |__/
   +----------------------------> Concurrency
                  |
                  | saturation knee
                  v
          Latency/errors tăng mạnh
          Throughput gần như đứng yên
~~~

Đường cong minh họa không phải dữ liệu thực. Tìm saturation knee bằng số đo, rồi đặt concurrency limit/bulkhead **thấp hơn vùng vi phạm SLO**.

## 21. HTTP/2 có thể chia sẻ một connection cho nhiều origin?

HTTP/2 connection coalescing có thể cho phép reuse một connection cho nhiều origins nếu các điều kiện authority/certificate/address và client policy đáp ứng. Tuy nhiên không nên dựa vào điều này để thiết kế security boundary hoặc giả định mọi host sẽ share connection.

Trong benchmark:

- Dùng một origin cố định để so protocol cơ bản.
- Không trộn nhiều hosts/authority trong phép đo đầu tiên.
- Nếu production dùng nhiều host, tạo một scenario riêng.
- Đo connection count và TLS sessions thực.
- Đảm bảo credentials, cookies và authority routing không bị trộn lẫn.

Một số proxy/gateway terminate HTTP/2 từ client rồi mở HTTP/1.1 hoặc connection khác tới backend. **Protocol client ↔ proxy** có thể khác **protocol proxy ↔ server**. Benchmark phải xác định rõ hop đang được đo.

## 22. TLS, ALPN và cold-start costs

HTTP/2 qua HTTPS thường dùng ALPN để chọn `h2` hoặc `http/1.1`. Để so công bằng:

1. Cùng certificate chain, TLS version và cipher configuration.
2. Cùng truststore và hostname verification.
3. Ghi số lần TLS handshake và handshake duration nếu có.
4. Tách lần đầu cold connection khỏi warm pooled connections.
5. Nếu có session resumption, giữ cùng policy.
6. Nếu proxy terminate TLS, đo riêng client-to-proxy và proxy-to-origin.
7. Không vô hiệu hóa TLS validation để tăng benchmark throughput.

Một benchmark chỉ dùng warm connection có thể che giấu chi phí TLS; một benchmark mở client mới mỗi request lại phóng đại handshake. Chọn tỷ lệ cold/warm theo workload production.

## 23. Payload và workload mix

Chạy tối thiểu ba nhóm payload:

| Nhóm | Ví dụ | Điều muốn quan sát |
| --- | --- | --- |
| Small | JSON 0.5–2 KB | Request overhead, headers, multiplex |
| Medium | JSON 32–128 KB | Serialization, bandwidth, buffering |
| Large | File 1–10 MB | Flow control, backpressure, memory |
| Mixed | 80% small, 15% medium, 5% large | Workload gần thực tế |

Các tỷ lệ chỉ là ví dụ. Đo cả request body và response body; upload và download có flow-control behavior khác nhau. Nếu payload có compression, giữ cùng `Content-Encoding` và compression level, hoặc đo compression như một biến độc lập.

### Không dùng response body rỗng cho mọi benchmark

Một response body rỗng đo rất nhiều protocol/header/scheduler overhead nhưng bỏ qua data transfer. Nếu production tải JSON hoặc file, thêm body thực với kích thước và phân bố tương tự.

## 24. Benchmark có latency mạng và packet loss

Local loopback có latency rất thấp và không phản ánh đường đi qua vùng mạng, proxy hoặc cloud load balancer. Sau baseline local:

- Chạy client và server ở hai host/zone thực tế.
- Thêm latency có kiểm soát để mô phỏng RTT.
- Thêm packet loss/retransmission trong network sandbox nếu cần.
- Giữ load generator đủ mạnh, không để nó trở thành bottleneck.
- Theo dõi TCP retransmits và socket states.
- Chạy warm/cold connections.
- Ghi rõ mọi network shaping parameters trong report.

HTTP/2 multiplexing có thể giảm connection count nhưng nhiều streams chia sẻ một TCP congestion window. Khi packet loss tăng, tác động tới streams cùng connection có thể khác H1 có nhiều TCP connections. Không dùng một test local không packet loss để kết luận về network WAN.

## 25. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cho rằng HTTP/2 luôn nhanh hơn | Chọn protocol sai workload | Đo theo SLO và payload thật |
| Đặt HTTP_2 trong builder rồi tin là đã dùng H2 | Server có thể fallback | Đo negotiated protocol |
| Dùng HTTP/1.1-only mock server | Không có H2 thực tế | Dùng TLS server có ALPN/H2 |
| Tạo client mới mỗi request | Mất pool reuse, tăng handshakes | Tái sử dụng client |
| So hai client library khác nhau trong cùng phép đo protocol | Không biết khác biệt đến từ đâu | Cùng library, đổi protocol trước |
| So cold H1 với warm H2 | Kết quả thiên lệch | Tách cold/warm, giữ cùng điều kiện |
| Chỉ đo average latency | Che tail latency | Ghi p50/p95/p99 |
| Chỉ đo throughput | Có thể vượt SLO | Đo error rate và p99 |
| Đồng nhất connections với streams | Đếm sai concurrency | Theo dõi hai loại riêng |
| Coi MAX_CONCURRENT_STREAMS là server-wide limit | Dự đoán sai queue/capacity | Xem scope per connection/direction |
| Bỏ qua pool pending queue | Không thấy bottleneck client | Đo acquire wait và timeout |
| Tăng concurrency không giới hạn | Queue, memory và errors tăng | Bulkhead/limit theo SLO |
| Dùng local benchmark để kết luận WAN | Thiếu RTT/loss/proxy | Thêm network scenario |
| Đặt load generator chung máy server | CPU cạnh tranh | Tách host hoặc ghi rõ giới hạn |
| Không warm-up JIT/TLS/pool | Đo startup thay vì steady state | Warm-up riêng |
| Dùng closed-loop cho workload open-loop | Coordinated omission | Thêm arrival-rate test |
| Chỉ dùng body rỗng | Bỏ qua bandwidth/flow control | Payload mix thực |
| Không đo server CPU/queue | Quy nhầm bottleneck cho protocol | Đo cả hai đầu |
| Bật retry trong benchmark nhưng không ghi attempts | Traffic amplification bị che | Ghi attempts và overall operation |

## 26. Ma trận thử nghiệm đề xuất

| ID | Protocol | Concurrency | Payload | Điều kiện | Assertion |
| --- | --- | ---: | --- | --- | --- |
| P01 | H1 | 1 | Small | Warm | Baseline latency |
| P02 | H2 | 1 | Small | Warm | Negotiated H2 |
| P03 | H1 | 16 | Small | Warm | Pool connections và p95 |
| P04 | H2 | 16 | Small | Warm | Active streams và p95 |
| P05 | H1 | 64 | Small | Warm | Pending acquire/error |
| P06 | H2 | 64 | Small | Warm | Stream limit/queue |
| P07 | H1 | 32 | Medium | Warm | Throughput/CPU |
| P08 | H2 | 32 | Medium | Warm | Throughput/flow control |
| P09 | H1 | 16 | Large | Warm | Memory/body completion |
| P10 | H2 | 16 | Large | Warm | Flow-control windows |
| P11 | H1/H2 | 32 | Mixed | RTT cao | Tail latency |
| P12 | H1/H2 | 32 | Mixed | Packet loss | Retransmit/errors |
| P13 | H1/H2 | 1 | Small | Cold TLS | Handshake cost |
| P14 | H1/H2 | 64 | Small | Server CPU limit | Saturation knee |
| P15 | H1/H2 | 64 | Mixed | Proxy | Negotiation theo từng hop |

Mỗi run nên có warm-up, measurement window, cooldown và ít nhất vài lần lặp. Giữ nguyên server build/config giữa các runs và ghi raw results để so sánh lại.

## 27. Checklist trước khi kết luận benchmark

- [ ] Server thực sự hỗ trợ HTTP/1.1 và HTTP/2 trên endpoint được đo.
- [ ] Negotiated protocol đã được ghi cho mọi response hoặc phân bố response.
- [ ] Cùng client library/runtime khi chỉ so sánh protocol.
- [ ] Client được tái sử dụng; connection reuse đúng với production.
- [ ] Concurrency và arrival model giống nhau.
- [ ] Payload, headers, compression và response body completion giống nhau.
- [ ] TLS/ALPN/certificate/proxy policy giống nhau.
- [ ] Warm-up tách khỏi measurement.
- [ ] Đo p50/p95/p99, throughput, errors và timeout.
- [ ] Đo active/idle/pending connections và active streams nếu có.
- [ ] Đo CPU/memory/GC ở client và server.
- [ ] Có cả cold và warm connection scenarios.
- [ ] Có payload small/medium/large hoặc workload mix.
- [ ] Không dùng cùng host cho load generator và server khi đo capacity thật.
- [ ] Có kiểm tra SLO, saturation knee và queue growth.
- [ ] Có lưu JDK, Spring, Reactor Netty, OS, server và benchmark versions.
- [ ] Không gắn dynamic IDs/connection IDs/stream IDs vào metric labels.
- [ ] Có nhiều lần lặp và kiểm tra sai lệch do background load.

## 28. Bài tập thực hành

**Tình huống:** Một dịch vụ tích hợp gọi Catalog API với 300 request đồng thời vào giờ cao điểm. Hiện tại client dùng HTTP/1.1, pool 50 connections. Khi tải tăng, p95 từ 120 ms lên 900 ms; pending pool acquire tăng và server connection count cao. Server đã hỗ trợ HTTP/2 nhưng chưa có benchmark.

**Yêu cầu:**

1. Thiết kế benchmark H1/H2 dùng cùng JDK HttpClient và server endpoint.
2. Chạy concurrency 1, 16, 32, 64, 128 và 300.
3. Dùng payload 1 KB và 128 KB.
4. Ghi negotiated protocol, throughput, p50/p95/p99, errors, active connections và streams.
5. Tách cold TLS và warm keep-alive runs.
6. Xác định saturation knee và kiểm tra server CPU/worker queue.
7. Đánh giá nếu H2 giảm connections nhưng p99 không cải thiện.
8. Đề xuất connection/stream/concurrency limits theo SLO.
9. Lập dashboard và điều kiện rollback nếu error rate tăng.
10. Viết report nêu rõ giới hạn phép đo và quyết định protocol.

**Hướng giải:** dùng một client instance cho mỗi protocol scenario; server hỗ trợ TLS/ALPN; kiểm tra response version; giữ payload và request distribution giống nhau. Nếu H2 giảm socket nhưng server stream queue/p99 tăng, giới hạn in-flight requests hoặc tăng capacity server trước khi tăng streams. Nếu H1 pool pending acquire là bottleneck, đánh giá pool sizing và reuse trước khi kết luận cần đổi protocol. Chọn cấu hình theo SLO và capacity, không dựa vào số connections đơn lẻ.

## 29. Câu hỏi tự kiểm tra

1. Một TCP connection HTTP/2 có thể mang bao nhiêu streams đồng thời?
2. `SETTINGS_MAX_CONCURRENT_STREAMS` có phải giới hạn toàn server không?
3. HTTP/1.1 keep-alive có nghĩa là nhiều requests đồng thời trên cùng connection không?
4. Vì sao HTTP/2 vẫn có head-of-line blocking ở tầng TCP?
5. Flow control của HTTP/2 có vai trò gì?
6. Concurrency và parallelism khác nhau thế nào?
7. Vì sao 100 in-flight requests không có nghĩa 100 TCP connections?
8. Tại sao HTTP/2 có thể giảm socket nhưng không tăng throughput?
9. JDK HttpClient `version(HTTP_2)` có bảo đảm mọi response là HTTP/2 không?
10. Vì sao phải kiểm tra `HttpResponse.version()`?
11. Cold connection và warm connection khác nhau gì?
12. Tại sao chỉ đo average latency là chưa đủ?
13. Closed-loop load có thể che giấu vấn đề nào?
14. Tại sao phải đo active/pending streams cùng connection pool?
15. Một connection HTTP/2 có thể bị giới hạn bởi flow-control window không?
16. Vì sao HTTP/2 multiplexing có thể làm tail latency xấu khi server quá tải?
17. Tại sao không tạo HttpClient mới cho mỗi request?
18. Nếu proxy nhận H2 nhưng origin nhận H1, benchmark đang đo hop nào?
19. Khi nào H1 có thể tốt hơn H2 trong môi trường có packet loss?
20. Saturation knee là gì và dùng để làm gì?
21. Vì sao benchmark local loopback không đủ cho workload WAN?
22. Nếu H2 giảm connections nhưng p95/p99 tương đương, có thể vẫn có lợi ích nào?

**Đáp án gợi ý:** (1) Theo giới hạn peer quảng bá và implementation. (2) Không, thường là giới hạn theo connection và hướng. (3) Không; persistent connection cho phép reuse, không đồng nghĩa multiplexing. (4) Các streams cùng nằm trên TCP byte stream. (5) Giới hạn DATA để receiver kiểm soát buffer. (6) Concurrency là nhiều việc đang tiến triển, parallelism là chạy thực sự cùng lúc. (7) H2 multiplex hoặc client queue. (8) Server CPU/database có thể là bottleneck. (9) Không, server/ALPN có thể khiến fallback. (10) Xác nhận protocol đã thương lượng. (11) Cold có DNS/TCP/TLS setup, warm reuse connection. (12) Che tail latency. (13) Coordinated omission. (14) Phân biệt queue ở pool và stream limit. (15) Có. (16) Multiplex đưa nhiều work vào backend cùng lúc và tăng queue/flow-control contention. (17) Mất reuse và tăng handshake/resource. (18) Client-to-proxy. (19) Nhiều TCP connections H1 có thể cô lập một phần loss giữa các luồng. (20) Vùng throughput chững trong khi latency/errors tăng. (21) Không có RTT/loss/proxy thực. (22) Giảm socket, TLS state và resource usage.

## Tài liệu tham khảo

- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, multiplexing, SETTINGS_MAX_CONCURRENT_STREAMS và flow control.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): persistent connections và message semantics.
- [Oracle JDK — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): protocol preference và response version.
- [Oracle JDK — HttpResponse.version()](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): phiên bản HTTP thực tế của response.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client và connector.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): protocol, HTTP/2, connection provider và metrics.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): metrics/observability cho HTTP client.
- [wrk2 — Constant Throughput Benchmarking](https://github.com/giltene/wrk2): open-loop/constant-throughput load và coordinated omission.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/): telemetry HTTP client/server.

**Ghi nhớ:** HTTP/1.1 thường đạt concurrency bằng nhiều keep-alive connections; HTTP/2 multiplex nhiều streams trên ít connections hơn, nhưng vẫn chịu stream limits, flow control, TCP loss và server capacity. Một phép so sánh đáng tin cậy phải đo **protocol thực tế, throughput, tail latency, errors, connections, streams và tài nguyên ở cả client lẫn server** trong cùng workload.
