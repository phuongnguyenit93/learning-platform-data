# Liên kết log ứng dụng với luồng mạng bằng thời điểm và định danh yêu cầu

## Mục tiêu học tập

Bài thuộc chương **Ứng dụng Java** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình chẩn đoán lỗi mạng từ xác định triệu chứng, phạm vi ảnh hưởng đến kiểm tra DNS, IP, định tuyến, TCP, TLS và HTTP; sử dụng công cụ đo đạc, log và phân tích gói để khoanh vùng nguyên nhân thay vì đổi cấu hình theo phỏng đoán. Với Java, một request thất bại có thể được mô tả bằng **log ứng dụng**, **trace phân tán**, **access log proxy**, **dòng TCP trong PCAP** hoặc **flow log**, nhưng các nguồn này không có chung định danh tự nhiên.

Bài giải thích cách ghép chúng bằng **thời gian đã chuẩn hóa, định danh yêu cầu, metadata kết nối và bằng chứng tại từng chặng**. Phân tích không chỉ nhằm tìm một dòng lỗi, mà phải chứng minh một request cụ thể đã đến đâu, được xử lý bởi process nào, có phát sinh upstream attempt nào và kết thúc ở tầng DNS, TCP, TLS, HTTP/gRPC hay nghiệp vụ.

Sau bài, người học có thể:

- Thiết kế **log có cấu trúc** với `timestamp` UTC, `service`, `instance`, `request_id`, `trace_id`, `span_id`, `parent_span_id`, `attempt`, `remote_ip:port` và mã lỗi không chứa secrets.
- Phân biệt **correlation ID**, W3C Trace Context (`traceparent`/`tracestate`), **span ID**, session/user ID, **connection ID**, HTTP/2 stream ID và TCP 5-tuple.
- Tạo/xóa SLF4J **MDC** an toàn cho một request servlet; nhận ra context thất lạc qua `CompletableFuture`, Executor, Reactor, virtual threads và async callbacks.
- Phân biệt Java wall-clock (`Instant.now()`) và elapsed-time monotonic (`System.nanoTime()`); tính sai số khi ghép logs khác máy và đồng hồ lệch.
- Nối client→reverse proxy/API gateway→Java server→Java HTTP client→backend bằng **trace propagation**, request ID, logs và NAT/connection mappings.
- Hiểu vì sao **một TCP connection có nhiều HTTP requests**, một HTTP request có thể tạo **nhiều TCP connections/attempts**, và HTTP/2/gRPC còn multiplex streams.
- Đọc `UnknownHostException`, `ConnectException`, `HttpConnectTimeoutException`, `SSLHandshakeException`, `SocketTimeoutException`, HTTP 502/503/504 và gRPC statuses mà không suy nguyên nhân từ exception name đơn lẻ.
- Chọn đúng điểm bắt gói, BPF/display filter, dấu SYN/ACK/RST/FIN/retransmission, TLS ClientHello/SNI và tương quan log không cần giải mã payload.
- Thiết kế một quy trình điều tra có **giả thuyết bác bỏ**, mức chắc chắn Observed/Inferred/Confirmed, kiểm soát tác động và bảo vệ thông tin nhạy cảm.
- Thực hành với mẫu Java/JDK HTTP Client, Spring Servlet filter, structured logs, timeline nhiều hop, 12 tình huống và 20 bài tập có lời giải.

> **Nguyên tắc:** Một `request_id` xác định *lần yêu cầu logic*; một TCP 5-tuple xác định *luồng vận chuyển tại một điểm quan sát*. Chúng không tương đương 1:1, nhất là với keepalive, pooling, retries, proxy, NAT và HTTP/2.

## 1. Bài toán mở đầu: Java timeout, PCAP không thấy HTTP response

Một dịch vụ Java `orders-api` nhận request:

```text
2026-12-08T02:10:04.120Z orders-api
 request_id=req-f83 trace_id=4bf92f3577b34da6a3ce929d0e0e4736
 method=POST path=/v1/orders status=504 duration_ms=3012
 upstream=inventory.internal:8443 error=upstream_timeout
```

Các nhóm khác báo:

- Ingress/gateway ghi `status=504` nhưng backend inventory ghi đôi khi `200`.
- Một file PCAP trên node `orders-api` cho thấy SYN/SYN-ACK, TLS application data và ACK; **không đọc được nội dung HTTP vì TLS**.
- Network team nhìn thấy nhiều retransmission; application team thấy `java.net.http.HttpTimeoutException`.
- Từ `orders-api` tới `inventory` có một L7 proxy, một NAT và pool HTTP/2 connection tái sử dụng.

Có thể là response inventory đến sau timeout của caller, L7 gateway hết hạn trước Java, ACK/packet loss, TLS handshake chậm, queue/circuit breaker, DNS đổi IP hoặc kết nối được tái sử dụng nhưng đã idle-expire. Một file PCAP có TLS ciphertext không cho phép nói “server chưa trả HTTP”.

**Bài toán cần giải:** xác định **yêu cầu nào**, **attempt nào**, **đã đến proxy/backend nào**, **tại thời điểm nào**, **dòng TCP/TLS nào**, **hop nào gây timeout** và **bằng chứng nào bác bỏ giả thuyết khác**.

## 2. Sơ đồ luồng yêu cầu và luồng gói

```mermaid
flowchart LR
  U["User client<br/>trace/correlation"] --> G["Ingress / LB / WAF<br/>edge request log"]
  G --> A["orders-api JVM<br/>MDC + span + client pool"]
  A --> P["Egress proxy / NAT<br/>connection and flow logs"]
  P --> B["inventory JVM<br/>server request log"]
  A -. "outbound TCP/TLS" .-> N["PCAP client/container/host"]
  B -. "ingress TCP/TLS" .-> M["PCAP backend/node"]
```

Các lớp dữ liệu:

| Nguồn | Giúp xác nhận | Không đủ chứng minh |
|---|---|---|
| Java server access/application log | Method/path, thời điểm nhận, status, request ID, lỗi trong handler | Gói đã rời NIC, backend đã nhận |
| Java HTTP client log/span | Upstream target, attempt, timeout, response status, elapsed time | Connection mới hay reuse nếu không có metadata |
| Distributed trace | Quan hệ cha/con giữa RPCs, thời gian tương đối, service topology | Mọi network hop được instrument hoặc mọi span được sampled |
| Gateway/proxy access log | Frontend request, route/upstream, 5xx source, retries, upstream status | Client thực nhận response hay không nếu mất đường về |
| DNS/TCP/TLS telemetry | Resolver result, socket peer, handshake và socket errors | HTTP body/status khi mã hóa |
| PCAP | IP/port/flags/seq/ACK/time, TLS record length, path loss | `request_id` trong HTTPS nếu không có nguồn log riêng |
| Flow log/NAT/conntrack | Tuple translation, allow/deny, bytes/time | HTTP/gRPC kết quả hoặc business success |
| Backend application log | Request đã vào handler, app status, processing time | Client nhận response hay proxy timeout |

**Không có nguồn nào là chân lý toàn cục.** Kết luận phải được giới hạn bởi vị trí đo, thời gian, mức sampling, trạng thái đồng hồ và khả năng logging.

## 3. Định danh: request, trace, span và connection

### 3.1. Định danh dùng để làm gì?

| Định danh | Phạm vi thông thường | Bẫy thường gặp |
|---|---|---|
| `request_id` | Một inbound logical request tại ingress/service | Có thể được gateway tạo lại; retry có thể giữ hoặc đổi ID |
| `trace_id` | Một distributed trace xuyên nhiều services | Sampling hoặc propagation đứt; không phải secret/auth token |
| `span_id` | Một thao tác trong trace: server/client/internal | Một request có nhiều spans; span ID không phải HTTP2 stream ID |
| `parent_span_id` | Quan hệ nhân quả giữa các spans | Fan-out bất đồng bộ, links khác parent-child |
| `attempt` | Lần thử thứ n của một downstream call | HTTP retry có thể đổi connection/endpoint |
| `connection_id` | Một kết nối của process/proxy nếu instrumentation có | Có thể reuse cho nhiều requests; không bắt buộc tồn tại |
| HTTP/2 `stream_id` | Stream trên *một* HTTP/2 connection | Không duy nhất giữa connections; không phải trace/span ID |
| TCP 5-tuple | source IP:port, dest IP:port, protocol, **tại một chặng** | NAT/LB/proxy thay tuple; sau connection close tuple có thể reuse |
| User/session ID | Identity nghiệp vụ | Nhạy cảm; không dùng để ghép packet hay làm correlation ID công khai |
| `X-Request-ID` header | Carrier cho ID nếu môi trường hỗ trợ | Giá trị từ client không tin cậy có thể giả mạo hoặc log-injection |

Một trace có thể bao gồm nhiều inbound requests, tasks, queue operations và retries; một request có nhiều spans. Quan hệ **request→span→attempt→connection** thường là **nhiều-nhiều**, không phải chuỗi 1–1.

### 3.2. W3C Trace Context: carrier chuẩn phổ biến

Header `traceparent` theo W3C Trace Context có cấu trúc khái quát:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
               version     trace-id (16 B)          parent-id (8 B)      flags
```

- `trace-id` chứa 16 bytes biểu diễn bằng 32 ký tự hex, không được toàn 0.
- `parent-id` chứa 8 bytes biểu diễn bằng 16 ký tự hex, không được toàn 0.
- `trace-flags` thể hiện thông tin sampling theo semantics chuẩn; `01` không có nghĩa backend đã ghi tất cả logs.
- `tracestate` có thể mang vendor-specific fields; giới hạn và trust context theo policy.
- `baggage` là cơ chế propagation khác; **không đặt PII/token/credentials** trong baggage hoặc tracing attributes tùy tiện.

Trong môi trường triển khai thực, sử dụng **OpenTelemetry hoặc SDK/tracing instrumentation đã được hỗ trợ** để parse/inject/extract và tạo span; tránh tự viết parser `traceparent` không kiểm version/độ dài/format. Trace từ nguồn không tin cậy cần được kiểm kích thước và chính sách chấp nhận; `trace_id` không phải bằng chứng authorization.

### 3.3. Correlation ID độc lập khi tracing không sẵn

Một hệ thống chưa có tracing có thể dùng `request_id` ngẫu nhiên (UUID) do trusted ingress tạo và forward ở header nội bộ. Java service có thể tạo **ID nội bộ** cho inbound request, gắn vào logs/traces và truyền tiếp có kiểm soát.

Không tin mọi `X-Request-ID` do public client gửi để ghép incident; một attacker có thể đưa newline, ký tự kiểm soát hoặc giá trị trùng/giả. Trước khi chấp nhận, quy định **trusted boundary, độ dài, cú pháp, normalization và nguồn tạo**. Khi không bảo đảm, tạo server ID mới, có thể log incoming ID đã được sanitize như metadata tách biệt nếu policy cho phép.

### 3.4. ID và độ độc nhất không tự nối logs xuyên proxies

Proxy A có thể log `req-123`, proxy B tự sinh `pxy-999`; backend logs chỉ có `trace_id` từ OTel. Cần xác định **quy tắc propagate hoặc map**: gateway log cả incoming ID và generated outbound ID, hoặc logs đều có chung trace ID theo chuẩn. Không đoán dựa trên chuỗi giống nhau trong hai namespaces.

### 3.5. Một ID không thay flow evidence

Nếu hai logs cùng trace_id thì có bằng chứng chúng **tuyên bố cùng trace context**, chưa chứng minh packet cùng một TCP stream. Nếu hai PCAP match TCP 5-tuple cùng thời gian, có thể là cùng flow, nhưng NAT/port reuse, SYN sequence và location cần xác minh. Hai loại correlation bổ sung, không thay thế nhau.

## 4. Thời gian: chuẩn hóa wall clock và đo elapsed monotonic

### 4.1. Hai kiểu đồng hồ trong Java

- `Instant.now()`/`System.currentTimeMillis()`: **wall-clock time** dùng timestamp để so với hệ thống khác; có thể nhảy khi NTP chỉnh, VM clock reset, timezone formatting sai.
- `System.nanoTime()`: **monotonic elapsed measurement source** cho durations trong **cùng process/runtime**; giá trị origin tùy ý, không phải UNIX epoch và không được so trực tiếp giữa máy/process.
- Logs nên dùng **ISO 8601 UTC** có `Z` hoặc offset tường minh, độ chính xác milliseconds hoặc microseconds nếu exporter hỗ trợ, và ghi service/instance.

Ví dụ:

```java
import java.time.Duration;
import java.time.Instant;

Instant eventTime = Instant.now(); // timestamp để đối chiếu chéo nguồn
long started = System.nanoTime();

// ... thao tác được đo ...
long elapsedNs = System.nanoTime() - started;
long elapsedMs = Duration.ofNanos(elapsedNs).toMillis();

// Không chuyển System.nanoTime() thành Unix timestamp.
```

Không tính request latency bằng cách trừ hai wall-clock timestamps ở hai máy như một đo đạc chính xác nếu clock offset chưa được xác nhận.

### 4.2. Chuẩn hóa timestamp khác múi giờ

```text
Client event          2026-12-08T09:10:04.120+07:00
UTC equivalent        2026-12-08T02:10:04.120Z

Gateway event         2026-12-08T02:10:04.125Z
Backend event         2026-12-08T02:10:04.410Z
```

Hai mốc đầu có thể chỉ lệch 5 ms, **không lệch 7 giờ**. Trước khi ghép, chuyển mọi timestamp về UTC và giữ cả original offset/source.

### 4.3. Sai số và clock skew

Giả sử offset so với UTC ở ba thiết bị:

```text
Client:   +120 ms
Gateway:   -20 ms
Backend:   +65 ms
```

Event gateway log sớm hơn client không chứng minh gói đã đến gateway trước khi client gửi; có thể do clock skew. Nếu sai số ước tính của A là ±50 ms và B ±30 ms, chênh lệch A–B có uncertainty lên tới khoảng ±80 ms trong mô hình biên đơn giản. Không xếp thứ tự hai events chỉ cách nhau 10 ms khi sai số lớn.

### 4.4. Đồng bộ đồng hồ và nguồn đo

- Xác minh NTP/chrony/PTP/time sync status ở hosts/VMs và node clocks theo quyền.
- Ghi timestamp của app Java, kernel packet capture, proxy access log, cloud flow logs (có thể aggregate theo phút) và observability ingestion.
- **Event time** khác **ingestion time**: log có thể bị buffer, shipper retry và đến Elasticsearch/OpenSearch/Loki muộn.
- Ghi **clock skew bound**, độ phân giải timestamp, sampling và timezone; một chart “same minute” không đủ để đồng nhất requests.
- Trên containers/Kubernetes, process thường dùng host kernel clock; nhưng application log formatting, sidecars, remote collectors và provider timestamps vẫn có thể khác.

### 4.5. Timeout đo ở đâu?

```text
orders-api wall clock start: 02:10:04.120Z
Java monotonic duration:    3012 ms
orders-api wall clock end:  02:10:07.132Z
gateway upstream timeout:   3000 ms (policy khác)
```

Hai giá trị gần nhau chưa chứng minh cùng timeout được kích hoạt nếu không thấy hop và log. Kể cả clocks hoàn hảo, client timeout có thể khiến server tiếp tục xử lý rồi trả 200 **sau khi caller bỏ cuộc**.

## 5. Log schema có cấu trúc cho điều tra mạng Java

### 5.1. Một record log tốt

```json
{
  "timestamp": "2026-12-08T02:10:04.120Z",
  "level": "WARN",
  "service": "orders-api",
  "environment": "prod",
  "instance": "orders-api-7f5b",
  "zone": "zone-a",
  "request_id": "req-f83",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "event": "http.client.attempt.complete",
  "http_method": "GET",
  "http_route": "/internal/inventory/{sku}",
  "peer_service": "inventory",
  "peer_host": "inventory.internal",
  "peer_port": 8443,
  "attempt": 2,
  "duration_ms": 1508,
  "outcome": "timeout",
  "error_type": "java.net.http.HttpTimeoutException"
}
```

Đây là JSON **minh họa**, không phải output mặc định của Logback/OTel/Spring. Các trường có thể do app, instrumentation, MDC hoặc log pipeline cung cấp; không khẳng định một Java agent tự sinh toàn bộ `peer_host`, `attempt` hoặc `http_route`.

### 5.2. Trường nên có và nguồn tạo

| Trường | Lấy từ đâu? | Chú ý |
|---|---|---|
| `timestamp`/`timezone` | Logger UTC formatter | Chọn event time, không nhầm ingestion |
| `service/env/version/instance/node` | Deployment metadata | Pod IP/zone cần cập nhật khi reschedule |
| `request_id` | Trusted gateway hoặc app-generated | Không dùng raw client input |
| `trace_id/span_id` | Tracing SDK/agent | Sampling và async propagation có thể thiếu |
| `event`/`operation` | Instrumented code | Chọn low-cardinality enum |
| `method/route` | Servlet/WebFlux/gRPC metadata | Route template thay vì raw path có PII |
| `peer host/port/IP` | HTTP client / socket / tracing | Logical DNS name khác resolved IP |
| `attempt` | Retry wrapper/instrumentation | Tách logical call vs physical attempts |
| `http_status/grpc_status` | Protocol result | HTTP 200 không chứng minh gRPC OK |
| `duration_ms` | `nanoTime`/instrumentation | Ghi stage và start/end semantics |
| `error_type/phase` | Exception taxonomy | Không log message chứa token/URL query |
| `connection_id/local_ip/port` | Proxy/socket telemetry nếu có | Java HttpClient không tự expose luôn đủ tuple |
| `upstream_target/zone` | LB/proxy/backend telemetry | Có thể thay giữa attempts/retries |

### 5.3. Phân biệt event logs với narrative logs

```text
KÉM: Timeout gọi API, chắc network bị đứt.
TỐT: http.client.attempt.complete peer=inventory.internal:8443
      attempt=2 duration_ms=1508 outcome=timeout
      error_type=HttpTimeoutException request_id=req-f83
      trace_id=... sampling=recorded
```

Log “timeout” nên kèm **giai đoạn** (DNS lookup, TCP connect, TLS handshake, request write, response headers/body, pool acquisition) khi instrumentation có thể đo. Đừng ép gắn stage “TLS” chỉ từ việc tổng thời gian 3.012 ms.

### 5.4. Không log dữ liệu nhạy cảm để đổi lấy khả năng debug

Tránh log `Authorization`, `Cookie`, refresh/access tokens, passwords, signed URL query strings, session IDs, raw request/response bodies, TLS private keys và user PII. Dùng path template, allowlist headers, ID ngẫu nhiên không mang ý nghĩa và mask/anonymization có thể kiểm tra.

**Trace ID không phải bí mật** nhưng có thể giúp người khác lần ra nội bộ qua hệ thống observability; không dùng ID như quyền truy cập hay tấm vé xem dữ liệu. Thiết lập ACL, retention, mã hóa và giới hạn exporters.

## 6. Truyền context theo request và tránh nhiễm MDC

### 6.1. SLF4J MDC: tiện nhưng gắn với execution context

SLF4J MDC thường lưu dữ liệu tương quan gắn với thread/context của logging implementation, giúp log pattern tự điền `requestId`/`traceId`. Không mặc định MDC tự được copy qua mọi executor thread, reactive subscriber, virtual thread hoặc Java HTTP client callback.

Một server servlet dùng thread pool có thể tái sử dụng worker thread. Nếu quên `MDC.remove` trong `finally`, request B sẽ mang `request_id` của request A, tạo **tương quan giả** và có nguy cơ rò metadata giữa users.

### 6.2. Nguyên tắc scope

1. Tạo hoặc xác định **trusted request ID** tại inbound boundary.
2. Lưu vào MDC **trước** ghi log của request, không để raw client input vào log.
3. Thêm `trace_id`/`span_id` qua instrumentation/formatter phù hợp; không tự tạo span ID giả.
4. Khi qua async boundary, propagate **context** theo thư viện phù hợp.
5. Trong mọi đường exit (success/exception/cancel), **restore/remove** MDC.
6. Không dùng MDC để lưu auth credentials/session secrets.

### 6.3. Java 17/Spring Boot 3 khác framework cũ

Ví dụ ở phần tiếp theo dùng `jakarta.servlet.*` (Spring Boot 3+), không dùng `javax.servlet.*` của nhiều dự án Spring Boot 2. Với Spring WebFlux, Reactor context là cơ chế khác thread-local MDC; filter servlet dưới đây **không trực tiếp áp vào WebFlux**.

## 7. Một số giới hạn kỹ thuật trước khi viết code

### 7.1. Không tự viết tracing hoàn chỉnh bằng một filter

Spring filter có thể tạo một `request_id` cho inbound request và log begin/end. Nó **không** tự:

- Tạo distributed spans hợp lệ hoặc propagate W3C traceparent toàn bộ HTTP clients.
- Gắn trace_id qua CompletableFuture/Executor/Reactor callback.
- Phân biệt HTTP client retries bên dưới SDK.
- Expose local TCP port, DNS-resolved address hoặc connection pool identity.
- Gắn 1:1 HTTP/2 stream với TCP stream hoặc PCAP.

Cần tracing instrumentation/agent/SDK phù hợp version để có spans; các fields độc lập cần thiết kế và verify thực.

### 7.2. Không coi IP client do X-Forwarded-For là socket peer

Khi LB/proxy đứng trước app, `request.getRemoteAddr()` phản ánh TCP peer nhìn từ servlet container (có thể đã qua proxy/config). `X-Forwarded-For` hoặc `Forwarded` chỉ đáng tin khi được **trusted proxy chain** xử lý và giới hạn đúng đầu vào. Không copy tùy tiện raw XFF vào `peer_ip` rồi dùng để map packet.

### 7.3. Không buộc mọi lỗi nằm trong một HTTP request context

DNS resolution, TLS handshake và idle connection housekeeping có thể xảy ra **trước khi servlet nhận request** hoặc trong Java client pool background. Lỗi network-layer có thể không bao giờ tạo application request log. Khi log không có ID, hãy dùng **time window + socket/proxy connection metadata + trace thực có** chứ không bịa request ID cho packet.

## 8. Ví dụ thực tế: Spring Boot 3 servlet filter tạo request ID

Ví dụ dưới đây giả định Java 17+, Spring Boot 3+/Spring MVC, `jakarta.servlet` và SLF4J. Mục đích là **trình bày scope an toàn**, không thay thế distributed tracing production. Service tạo ID mới **bất kể client gửi gì**, để tránh nhận header không tin cậy làm ID chuẩn.

```java
package example.diagnostics;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class RequestCorrelationFilter extends OncePerRequestFilter {
    private static final Logger LOG =
        LoggerFactory.getLogger(RequestCorrelationFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Server-generated, not a raw untrusted X-Request-ID.
        String requestId = UUID.randomUUID().toString();
        long started = System.nanoTime();

        // Useful to client support, but not an authorization credential.
        response.setHeader("X-Request-ID", requestId);

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("request_id", requestId)) {
            LOG.info("http.server.filter.begin method={}", request.getMethod());
            try {
                chain.doFilter(request, response);
            } finally {
                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started
                );
                LOG.info(
                    "http.server.filter.exit status_at_exit={} duration_ms={}",
                    response.getStatus(), durationMs
                );
            }
        }
    }
}
```

### 8.1. Điểm tốt của mẫu

- Gắn một ID không chứa thông tin người dùng cho mỗi lần filter thực thi.
- MDC được dọn qua `try-with-resources` cả khi handler ném exception.
- Duration dùng `System.nanoTime()`, không tính từ timestamp tường minh.
- Không log URL query, cookies, JWT, body hoặc `X-Request-ID` không tin cậy.
- ID trả về response giúp support/client ghi lại khi request có HTTP response.

### 8.2. Giới hạn phải ghi rõ

- `filter.exit` nghĩa là **thời điểm `chain.doFilter` trả về**. Với servlet async, response có thể chưa hoàn tất; một error handler cũng có thể đổi status sau đó. Không gọi `status_at_exit` là final client status nếu chưa có completion hook.
- `OncePerRequestFilter` có semantics async/error dispatch; muốn end-to-end completion phải có `AsyncListener`/instrumentation và thiết kế bảo đảm dọn context cho dispatch tương ứng.
- OTel Java instrumentation có thể tự quản lý trace/span propagation; không tạo manual duplicate trace IDs qua filter.
- Mẫu cố ý sinh ID riêng tại service. Nếu cần **một ID xuyên gateway↔services**, nên do trusted ingress phát ID và propagate qua trusted transport với validation; hoặc dùng trace ID chung theo W3C. Nếu mỗi service độc lập sinh ID, hãy log mapping **parent_request_id → local_request_id** từ nguồn tin cậy hoặc dùng trace context.
- Filter chỉ áp cho request đi qua Spring MVC servlet. Nếu TLS handshake bị từ chối trước servlet, filter **không chạy**, không thể mong có `request_id` tại đây.

### 8.3. Structured logging và MDC layout

MDC là nơi chứa key/value theo context; **không tự sinh JSON**. Logging backend/encoder phải được cấu hình để xuất key phù hợp và có timestamp ISO 8601 UTC. Một dòng minh họa:

```json
{
  "timestamp": "2026-12-08T02:10:04.120Z",
  "service": "orders-api",
  "level": "INFO",
  "event": "http.server.filter.begin",
  "request_id": "f6aa747c-93a0-4c78-bc84-04db16fb60be",
  "method": "POST",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

`trace_id`/`span_id` chỉ có nếu tracing integration đã thực sự bổ sung; mã filter chỉ đặt `request_id`. Kiểm encoder có record field `request_id` hay `requestId` theo chuẩn nội bộ, tránh truy vấn cả hai mà tưởng chúng là hai ID khác nhau.

### 8.4. Xác định HTTP route thay vì raw URI

Đối với `/users/123456/orders?token=...`, không log raw URI. Khi MVC framework đã match route, logging/tracing có thể sử dụng template như `/users/{userId}/orders`. Nếu cần debug path matching, log route ID/template từ framework hoặc một bộ path được phép, không đưa user identifiers/secret query vào log.

## 9. Khi xử lý bất đồng bộ: propagation và MDC restoration

### 9.1. Vì sao async làm request ID “biến mất”?

`CompletableFuture.supplyAsync`, executor pools, Reactor pipelines, Kafka consumers, servlet async callbacks và custom Netty loops có thể chạy trên thread khác thread ban đầu. MDC thường **không tự truyền an toàn** qua các ranh giới đó. Ba triệu chứng:

- Request inbound có `request_id=req-A` nhưng outbound call logs thiếu ID.
- Worker thread của request B vô tình chứa `request_id=req-A` do không dọn.
- Trace có span con với trace_id mới vì context không propagated, dù cùng nghiệp vụ.

Không “fix” bằng static/global request ID hoặc InheritableThreadLocal tùy tiện trong thread pools; có thể gây rò chéo requests và sai tracing.

### 9.2. Cách được khuyến nghị

Ưu tiên cơ chế **context propagation của framework/OTel instrumentation**:

- Spring MVC async: integration tracing/logging thực sự hỗ trợ `Callable`, `DeferredResult` hoặc task executor được cấu hình.
- Reactor/WebFlux: Reactor Context + operator instrumentation/context propagation phù hợp, không lấy MDC của một arbitrary thread làm nguồn chân lý.
- gRPC: Context/call interceptors và tracing integration.
- Messaging: inject/extract trace context qua message headers phù hợp trusted boundary.
- Java virtual threads: thread-local không tự tạo liên kết phân tán; lifecycle/cancellation/context semantics cần xác minh.

### 9.3. Ví dụ bọc `Runnable` nếu ứng dụng tự dùng Executor

Chỉ dùng như minh họa **MDC scope**, không thay thế OTel context propagation:

```java
import java.util.Map;
import org.slf4j.MDC;

public final class DiagnosticMdc {
    private DiagnosticMdc() {}

    public static Runnable wrap(Runnable task) {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Ví dụ sử dụng khi **đã được owner code phê duyệt**:

```java
executor.execute(DiagnosticMdc.wrap(() -> {
    // Work logs will see the captured MDC only in this task.
    service.refreshSnapshot();
}));
```

**Chú ý:** Không gửi `captured` qua mạng, không copy auth secrets vào MDC; `MDC.getCopyOfContextMap()` có thể null. Wrapper không propagate OTel span/context, cancellation, deadline hay thread safety của các phần tử khác. Nếu dùng thư viện tracing, hãy giữ context API của nó làm nguồn chính. Một số executor hoặc instrumentation đã auto-propagate; bọc trùng có thể gây sai context/double scope.

### 9.4. Dọn đúng scope khi lồng requests

Nếu một function được gọi khi MDC đã có ID từ framework, `MDC.clear()` bừa bãi có thể xóa state của caller; vì vậy wrapper ví dụ **restore previous map**. Trong HTTP server filter tự sở hữu key `request_id`, `MDC.putCloseable` dọn đúng key đó, không phải clear mọi key như `tenant`/`trace_id` có thể do instrumentation quản lý.

### 9.5. Context trong retry callbacks

Một outbound logical call có thể lên lịch retry trên scheduler khác. Nếu lần thử thứ hai log thiếu `trace_id`/`request_id`, timeline trông như một request mới. Đảm bảo retry instrumentation ghi `attempt`, parent span và exception result, không trông chờ HTTP client library tự tạo MDC cho user code.

## 10. JDK HTTP Client: log thời gian và loại lỗi có ranh giới

Ví dụ Java 17+ dưới đây dùng `java.net.http.HttpClient` đồng bộ, đo duration toàn **một invocation `send()`**, không giả vờ đo riêng DNS/TCP/TLS. URL chỉ dùng tên miền tài liệu; không chứa token hoặc user ID.

```java
package example.diagnostics;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.SSLHandshakeException;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

public final class InventoryProbe {
    private static final Logger LOG =
        LoggerFactory.getLogger(InventoryProbe.class);

    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public int fetchStatus() throws IOException, InterruptedException {
        // In a real request, take the trusted ID from request context.
        String requestId = UUID.randomUUID().toString();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://inventory.example.test/stock"))
            .timeout(Duration.ofSeconds(5))
            .header("X-Request-ID", requestId)
            .GET()
            .build();

        long started = System.nanoTime();

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("request_id", requestId)) {
            try {
                HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding()
                );
                long duration = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started
                );
                LOG.info("http.client.complete peer=inventory.example.test"
                    + " status={} duration_ms={}",
                    response.statusCode(), duration);
                return response.statusCode();
            } catch (HttpConnectTimeoutException e) {
                logFailure("connect_timeout", started, e);
                throw e;
            } catch (HttpTimeoutException e) {
                logFailure("request_timeout", started, e);
                throw e;
            } catch (SSLHandshakeException e) {
                logFailure("tls_handshake_failure", started, e);
                throw e;
            } catch (IOException e) {
                logFailure("io_failure", started, e);
                throw e;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                LOG.warn("http.client.interrupted peer=inventory.example.test");
                throw e;
            }
        }
    }

    private static void logFailure(
            String category, long started, Exception error) {
        long duration = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - started
        );
        LOG.warn("http.client.failed category={} error_type={}"
                + " duration_ms={}",
            category, error.getClass().getName(), duration);
    }
}
```

### 10.1. Những điều mẫu này đo được

- Một logical invocation `send()` thành công hoặc gặp exception được nêu, với `duration_ms` monotonic.
- HTTP status nếu có HTTP response được Java client nhận.
- Phân loại exception giúp chọn bước kiểm tiếp theo, thay vì log toàn bộ `e.getMessage()` có thể chứa URI/user metadata.
- Kế hoạch timeout `connectTimeout=2s` và per-request timeout `5s` theo semantics của JDK HttpClient.

### 10.2. Những điều mẫu **không** đo được

- **Không đo chính xác DNS duration, TCP handshake duration, TLS handshake duration**: `send()` có thể dùng pooled/reused connection, HTTP/2, proxy, redirects (đang disable) hoặc implementation-specific retries.
- **Không cho biết local ephemeral port hay remote IP thực**: HTTP hostname có thể resolve ra nhiều A/AAAA và proxy/NAT thay socket peers.
- `connectTimeout` có ý nghĩa khi thiết lập **kết nối mới**, không phải một timer riêng cho mọi request được gửi trên pooled connection.
- `HttpTimeoutException` là request timeout theo API, không chứng minh packet loss hoặc TLS failure.
- `HttpResponse.BodyHandlers.discarding()` vẫn tiêu thụ response body và có side effects mạng theo HTTP; đây là một request thật, không phải thao tác quan sát thuần. Chỉ thực thi trong môi trường/endpoint được phép với số lần nhỏ.
- Code **tạo request ID mới cho mỗi lần gọi** để minh họa độc lập. Trong hệ thống thực, lấy ID đã được tạo từ inbound trusted context và ghi `attempt` cho mỗi retry.

### 10.3. Exception taxonomy theo tầng, không theo lời đoán

| Java exception/log | Gợi ý | Bằng chứng phân biệt |
|---|---|---|
| `UnknownHostException` | Resolver không tìm được address hoặc DNS lookup fail | DNS A/AAAA/search/ndots, cache, resolver logs |
| `ConnectException: Connection refused` | TCP RST/refusal ở connect stage | SYN/RST source, listener/service port, firewall |
| `HttpConnectTimeoutException` | HTTP client new connection attempt timeout | SYN/SYN-ACK, proxy/DNS, connect timer |
| `SocketTimeoutException` | Socket read/connect timeout theo API/call site | Stack/call stage, TCP ACK, application response |
| `HttpTimeoutException` | JDK HttpRequest timeout | Total request timer, reuse, server/proxy logs |
| `SSLHandshakeException` | TLS handshake/cert/protocol/trust issue | SNI/SAN/CA/ALPN, TLS alert, endpoint identity |
| `SSLException` | TLS-level failure rộng hơn handshake | TLS logs, RST/alerts, peer config |
| `EOFException`/`SocketException` | Connection close/reset hoặc transport error | FIN/RST direction, pool reuse/idle timeout |
| HTTP `502/503/504` | Một HTTP response đã được nhận | LB vs proxy vs app status, upstream logs |
| gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED` | gRPC transport/backend/deadline outcome | grpc-status/trailers, peer/proxy/backend logs |

Một exception có thể **bọc cause khác**. Ví dụ `CompletionException`/`ExecutionException` từ async Future chứa cause mạng; đọc error cause chain đã được sanitize, không dựa vào outer class duy nhất. Đối với Java `HttpClient`, các loại exception/timeout áp dụng theo version/implementation; đừng coi bảng là mô hình tuyệt đối cho Apache HttpClient, OkHttp, Reactor Netty hoặc JDBC.

## 11. OpenTelemetry cho Java: trace giữa nhiều services

### 11.1. Khác với tự log ID

Một tracer có thể tạo **server span** khi nhận request HTTP, **client span** cho outbound HTTP/gRPC, inject/extract `traceparent` qua carriers và liên kết spans với cùng trace_id. Instrumentation có thể hỗ trợ Spring MVC, WebFlux, gRPC, JDBC và HTTP clients, **tùy phiên bản thư viện/Java agent và cấu hình**.

Quan hệ giả định:

```text
Trace 4bf92f3577b34da6a3ce929d0e0e4736
 |
 +-- Server span orders-api POST /v1/orders
      |
      +-- Client span inventory GET /stock, attempt 1 (timeout)
      |
      +-- Client span inventory GET /stock, attempt 2 (200)
           |
           +-- Server span inventory GET /stock
```

Nếu instrumentation chỉ tạo **một** client span bao cả retries, attempts có thể là span events/attributes và không thành spans riêng. **Không tự suy mọi retry là một span**; verify instrumentation và proxy retry layer.

### 11.2. Log correlation qua trace context

Một log record trong span nên có trace ID và span ID **lấy từ active SDK context**, không tự sinh một số ngẫu nhiên để “trông như trace”. Java agent/SDK/logback appender có thể inject fields theo các key khác nhau. Cần chuẩn hóa schema và test propagation thực:

```text
orders-api log:
  request_id=req-f83 trace_id=4bf... span_id=00f...
inventory log:
  trace_id=4bf... span_id=9a8... parent=00f...
```

Khi trace sampled out hoặc logging pipeline không enrich, `trace_id` có thể vẫn xuất hiện ở logs (tùy instrumentation), nhưng tracing backend không có spans. Điều đó **không chứng minh request chưa đi qua**.

### 11.3. Propagation qua proxy và mesh

Proxy có thể:

- Forward `traceparent` nguyên trạng.
- Generate/replace request ID riêng.
- Tạo **new span** khi HTTP terminates.
- Không support W3C format hoặc convert sang B3/proprietary header qua configured propagators.
- Thêm retry/fan-out hoặc sửa SNI/Host.

Cần kiểm headers **được phép log** và tracing configuration đúng gateway/mesh; không in `tracestate`/baggage tùy tiện khi có nguy cơ chứa metadata nhạy cảm.

### 11.4. Async fan-out, queues và batch processing

Một inbound HTTP request có thể fan-out 3 outbound calls và một event Kafka. Parent-child trace links có thể khác do message queue consumer xử lý sau hoặc batch gồm nhiều producers; OTel **span links** có thể diễn tả nhiều causality sources hơn một parent span. Không buộc “tất cả cùng request_id” trong asynchronous workflows; lưu business operation ID đã pseudonymize và message ID nếu cần cùng trace links theo policy.

### 11.5. Không biến request ID thành tracking cookie

`trace_id` và `request_id` là debugging identifiers; không giữ cùng ID xuyên mọi phiên, nhiều ngày hoặc nhiều người dùng để theo dõi hành vi mà không có căn cứ privacy. Quản lý sampling/retention và phân quyền truy vấn traces/logs theo data classification.

## 12. Cách map logical request sang network flow

### 12.1. Bước map ở mỗi chặng

```text
Logical operation:
  request_id=req-f83, trace_id=4bf...
  orders-api calls inventory, attempt=2

At client socket (nếu telemetry ghi):
  10.12.1.25:51142 -> 10.25.2.80:8443 TCP

At egress proxy/NAT:
  10.40.1.5:60022 -> 10.35.1.42:8443 TCP

At backend:
  peer 10.40.1.5:60022 -> 10.35.1.42:8443
```

Các IP là dữ liệu ví dụ trong dải private hoặc documentation. Không tự kết luận hai tuples này là cùng request chỉ vì chúng nằm gần thời gian; cần **NAT mapping/egress proxy request log, connection lifecycle và clock sync**.

### 12.2. TCP 5-tuple không phải ID vĩnh viễn

TCP 5-tuple = protocol, source IP, source port, destination IP, destination port. Sau khi flow đóng, ephemeral port có thể được tái sử dụng ở chỗ khác. Với HTTP keepalive/multiplexing, nhiều requests dùng cùng 5-tuple đồng thời hoặc nối tiếp. Bắt gói giữa flow sẽ thiếu SYN sequence/initial options và không biết connection start.

### 12.3. Local và remote socket metadata trong Java

Không phải mọi HTTP client API expose local ephemeral port, resolved peer và connection ID. Một số thư viện cung cấp connection events/Netty channel ID, nhưng các ID đó **chỉ duy nhất trong phạm vi một runtime**. Dùng proxy logs, socket observability (nếu được phép) hoặc instrumentation phù hợp; không đoán local port từ stack trace `HttpTimeoutException`.

### 12.4. Chỉ dùng timestamp để thu nhỏ candidate flows

Trường hợp PCAP thấy 12 TLS connections đến `inventory:8443` trong 200 ms mà Java log có một timeout, timestamp **chưa đủ** để chọn đúng stream. Thêm instance/pod IP, local port khi có, backend target, trace/proxy request ID, NAT mapping, TLS SNI và event timeline. Khi không đủ unique evidence, ghi **multiple candidate flows** và yêu cầu đo thêm, không tự chọn một `tcp.stream`.

## 13. HTTP keepalive, pooling, HTTP/2 và gRPC làm tương quan phức tạp

### 13.1. Một connection chứa nhiều requests

Trong HTTP/1.1 keepalive, nhiều requests có thể dùng **cùng TCP connection theo thời gian**. Với HTTP/2, nhiều streams có thể dùng cùng TCP connection **đồng thời**, chia sẻ congestion window, TLS session và socket. Một network-layer retransmission của TCP segment có thể ảnh hưởng nhiều streams, không thể quy trực tiếp cho một `request_id`.

```text
TCP 10.12.1.25:51142 -> 10.25.2.80:8443
  TLS session
    HTTP/2 stream 1: request_id=A, GET /inventory/1
    HTTP/2 stream 3: request_id=B, GET /inventory/2
    HTTP/2 stream 5: request_id=C, GET /inventory/3
```

PCAP chỉ thấy TLS application data nếu không có decryption được phép; nó **không nhìn được stream ID hay request_id**. Dựa vào Java client/proxy HTTP/2 telemetry (nếu có) và per-stream tracing để nối logical requests, packet timing để tìm transport problems.

### 13.2. Một request tạo nhiều connections

Một outbound logical call có thể:

- Resolve hostname sang nhiều IPs và thử address khác theo client policy.
- Dùng proxy/TLS tunnel, tạo hai hoặc nhiều socket legs.
- Retry vì connect timeout, 503 hoặc deadline, có thể chọn endpoint khác.
- Được gateway tự retry **sau khi** Java client đã gửi một request.
- Failover kết nối vì pooled connection bị reset sau idle.
- Fan-out tới nhiều downstreams trong handler.

Vì thế một `request_id` có thể xuất hiện với nhiều TCP 5-tuples, hoặc một backend nhận **hai lần request** mặc dù client chỉ gửi một logical operation.

### 13.3. Retry amplification và idempotency

Ví dụ Java client retry 2 lần, API gateway cũng retry mỗi lần 2 upstream attempts:

```text
Logical request req-A
  Java outbound attempt 1
    Gateway upstream attempt 1 -> inventory Pod P1 (timeout)
    Gateway upstream attempt 2 -> inventory Pod P2 (200)
  Java outbound attempt 2 (nếu caller không biết lần 1 đã thành công)
    Gateway upstream attempt 1 -> inventory Pod P3 (200)
```

Có thể xuất hiện 2 backend success cho một logical action. Với POST không idempotent, đây là vấn đề **nghiệp vụ và an toàn dữ liệu**, không chỉ network. Khi điều tra, không bật retry rộng hơn để che timeout; kiểm retry budgets, idempotency keys được quản lý theo policy và khả năng side effects lặp.

### 13.4. Redirect và transparent middleware

HTTP 301/302/307/308, service mesh, SDK caching/automatic redirects hoặc proxy rewriting có thể làm final target host/port khác URL mà developer log. Ghi **redirect chain**, `Location` chỉ ở dạng sanitized, selected upstream và mỗi physical attempt. JDK HttpClient example đã đặt `followRedirects(NEVER)` cho phép thử nhằm giảm biến; production behavior có thể khác.

### 13.5. gRPC status khác HTTP status

gRPC thường chạy HTTP/2; `grpc-status` là kết quả RPC ở trailers, có thể trả HTTP 200 nhưng gRPC 14 `UNAVAILABLE` hoặc 4 `DEADLINE_EXCEEDED`. Một `CANCELLED` có thể do caller hủy request khi deadline, không phải backend “đã gửi RST TCP”. Cần log method/service, trace ID, deadline remaining, peer endpoint và gRPC status **cùng stream**, không chỉ TCP connection.

### 13.6. Stream, connection và socket IDs là những scope riêng

`tcp.stream` của Wireshark là **số thứ tự trong một capture file**, không được bảo toàn khi cắt file hoặc capture từ node khác. HTTP/2 stream ID chỉ có nghĩa **trong một connection**; có thể giống nhau trên hai sockets. JVM process PID/FD/channel ID chỉ có nghĩa **ở host/process/lifetime** của nó. Báo cáo phải gắn từng ID với scope và thời gian.

## 14. DNS và Java resolver: log hostname không phải IP cuối

### 14.1. Các bước có thể xảy ra trước TCP

```text
Application URI host: inventory.internal
    |
Java/JDK/framework resolver -> A/AAAA/search domains/cache
    |
Address selection -> IPv4/IPv6 target IP
    |
Optional proxy / mesh service discovery
    |
TCP SYN to effective destination
```

Java có thể dùng DNS cache của JVM/runtime, resolver của container/OS, custom DNS, service discovery client hoặc egress proxy, tùy thư viện và deployment. Một log `peer_host=inventory.internal` **không tự xác nhận resolved IP** cho attempt đó.

### 14.2. `UnknownHostException` có thể không tạo SYN

Nếu resolve fail trước connect, một `UnknownHostException` có thể xuất hiện trong application logs nhưng PCAP filter `tcp port 8443` trống hoàn toàn. Phải kiểm DNS query/reply/stack, cache và hostname, không kết luận firewall chặn TCP vì không thấy SYN.

Có trường hợp DNS lookup được cache nên **không thấy DNS packet cùng thời điểm request**; vắng query trong PCAP không chứng minh Java không resolve host. Một số Java HTTP clients/proxies tự resolve ở remote proxy, vì vậy DNS xảy ra tại chặng khác.

### 14.3. IPv4 và IPv6 không được gộp

Cùng hostname có A và AAAA. JVM/client chọn IPv6 nhưng vận hành chỉ bắt gói IPv4 sẽ “không thấy traffic”. Ghi **effective address family, resolved IP/port và destination tuple**, cả routing tới IPv6 nếu liên quan. Không tắt IPv6 trên production làm phép thử đầu tiên khi chưa có evidence.

### 14.4. Java DNS cache và TTL

`InetAddress` và Java security/network configuration có cache policies tùy JDK, property và môi trường. Không mặc định một TTL toàn JVM hoặc một flag cấu hình giống mọi JDK. Khi DNS thay sau failover, hãy kiểm **effective resolved endpoint** từ client logs/conn metadata, JVM/cache strategy và request mới; đừng gán chính xác cache TTL nếu không có cấu hình hoặc đo đạc đáng tin cậy.

### 14.5. Trace qua proxy thay đổi DNS boundary

Nếu Java client kết nối đến forward proxy, local DNS có thể chỉ resolve tên proxy; proxy có thể resolve hostname upstream. Không tìm inventory DNS query trong application container khi nó thực hiện hostname resolution ở proxy. Đọc proxy settings, request scheme, CONNECT tunnel behavior và logs của chặng sở hữu DNS.

## 15. TCP timeline: tìm SYN, ACK, retransmission và reset đúng chiều

### 15.1. Ví dụ transport sequence

```text
02:10:04.150 Client -> Server SYN, MSS 1460
02:10:04.172 Server -> Client SYN, ACK
02:10:04.173 Client -> Server ACK
02:10:04.180 Client -> Server TLS ClientHello
02:10:04.207 Server -> Client TLS ServerHello ...
02:10:04.240 Client -> Server TLS application data
02:10:04.480 Server -> Client TLS application data
02:10:07.120 Client -> Server FIN,ACK (hoặc RST theo tình huống)
```

Đây là timeline giả định; TLS 1.3, PSK/resumption, packet coalescing, offload và load balancer có thể thay thứ tự/mẫu. Một request Java `HttpTimeoutException` có thể xuất hiện tại 02:10:07.132 mà TCP đã nhận một số bytes trước đó. Muốn biết lỗi nằm ở HTTP response headers/body hay client cancellation phải có application/proxy telemetry.

### 15.2. TCP flags nói gì?

| Packet | Điều quan sát | Chưa đủ để kết luận |
|---|---|---|
| SYN không thấy SYN-ACK ở sender | Connect chưa hoàn tất tại điểm đo | Packet bị chặn ở hop nào; capture/filter/drops có thể sai |
| SYN→SYN/ACK→ACK | TCP handshake đã hoàn tất trên connection đó | TLS/HTTP/app sẽ thành công |
| RST từ một endpoint | Kết nối bị reset hoặc bị middlebox inject RST | Root cause nếu không biết process/flow/policy |
| FIN | Endpoint đóng half-close hướng truyền | Application request thành công; có thể intentional keepalive close |
| Retransmission | TCP sender gửi lại segment/range | Congestion vs MTU vs loss vs reordering vs capture artifact |
| Duplicate ACK/SACK | Receiver báo khoảng đã nhận/thiếu | Một HTTP request cụ thể bị ảnh hưởng nếu HTTP/2 multiplex |
| TLS alert/close_notify | TLS-level protocol/close signal khi thấy | Bản chất lỗi nếu payload encrypted/alert details không quan sát được |

### 15.3. Cần đúng capture point

Trên Java container, `eth0` có thể là Pod/container veth, trên host `eth0` là physical NIC, proxy namespace lại khác. Với Kubernetes, packet đi qua sidecar/ztunnel, kube-proxy/eBPF/overlay có thể đổi tuple/encapsulation. Không chọn interface chỉ vì có tên `eth0`; xác minh netns, Pod IP, bridge/veth, LB/NAT và hướng traffic.

### 15.4. TCP ACK không phải HTTP acknowledgement

Một ACK xác nhận **bytes TCP đã được kernel nhận** theo TCP semantics, không xác nhận Java server handler đã parse HTTP, ghi database hay gửi HTTP 200. Ngược lại backend log `http.status=200` có thể ghi trước khi response được truyền đủ tới client. Cần cả transport và application result.

### 15.5. PCAP quality và offload

- Capture có packet drops sẽ gây gaps giống network loss.
- TSO/GSO/GRO/LRO có thể tạo “giant segments” hoặc coalesced packets trong host PCAP, không đại diện on-wire MTU.
- `-i any` trên Linux host có thể cho duplicate observations ở nhiều interfaces.
- Một PCAP bắt giữa flow không có SYN/MSS/window scale nên thiếu bối cảnh.
- Clock offsets giữa PCAP files cần được kiểm trước khi suy packet “biến mất giữa hai hop”.
- VLAN/VXLAN/VPN/QUIC/HTTP3 có encapsulation hoặc transport khác với filter `tcp port 8443`.

Không gán Wireshark “TCP Retransmission” thành bằng chứng packet loss chính xác tại một hop khi chưa kiểm capture artifacts.

## 16. TCP/packet tools: ví dụ read-only và capture có giới hạn

### 16.1. Inventory TCP socket trên Linux host/container

```bash
# Chỉ xem sockets ở namespace/host được phép.
ss -tn
ss -tnp
ss -s

# Nếu có quyền và muốn quan sát process Java đã xác định:
ps -ef | grep '[j]ava'
```

`ss -tnp` có thể cần quyền để xem process names/PIDs. Snapshot socket không nhất thiết tồn tại khi sự cố đã kết thúc; ghi timestamp và PID namespace. Các lệnh `ps` có thể lộ command-line arguments chứa secrets nếu deployment không an toàn: không dán output nguyên bản.

### 16.2. Bắt gói giới hạn theo flow

```bash
# Chỉ tại interface/netns đã được xác nhận và được phép.
# Các IP 198.51.100.20/203.0.113.8 là địa chỉ tài liệu.
tcpdump -ni eth0 -p -s 128 -c 100 \
  '(host 203.0.113.8 and tcp port 8443) or icmp or icmp6'

# Ví dụ lấy file theo permission, không chia sẻ tự do.
tcpdump -ni eth0 -p -s 160 -c 200 \
  -w /secure/incident/java-outbound.pcap \
  '(host 203.0.113.8 and tcp port 8443) or icmp or icmp6'
```

`/secure/incident` là path minh họa phải có ACL, quota và retention. `-p` tránh promiscuous mode nhưng không thay quyền packet socket; `-s` giới hạn bytes trên mỗi packet **không loại hết metadata/credentials**. Nếu ứng dụng thật đi qua forward proxy, container không nhất thiết có socket tới `203.0.113.8:8443`; filter phải theo **peer thực tại capture point**.

### 16.3. Đọc PCAP để tìm connection timeline

```bash
# Chỉ đọc file đã được cấp phép, không giải mã payload.
tshark -r /secure/incident/java-outbound.pcap \
  -Y 'tcp.flags.syn==1 or tcp.flags.reset==1 or tcp.analysis.retransmission' \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags -e tcp.stream

# Tổng hợp conversation từ PCAP:
tshark -r /secure/incident/java-outbound.pcap -q -z conv,tcp
```

Các tùy chọn `-Y` là **Wireshark display filters**, khác BPF `tcpdump` capture filters. Syntax/field availability phụ thuộc tshark version, IPv6 có `ipv6.src/dst` thay vì `ip.src/dst`. `tcp.stream` chỉ là local file index, không xuất log Java sẵn; đọc file tại đúng host/namespace và so với request timeline.

### 16.4. Filter TLS trên PCAP

```text
Wireshark display filters (tùy phiên bản):
  tls.handshake.type == 1
  tls.handshake.extensions_server_name
  tcp.flags.reset == 1
  tcp.analysis.retransmission
```

TLS SNI (khi không bị ECH hoặc protocol obfuscation) có thể thấy trong ClientHello; nhưng TLS 1.3 encrypt phần lớn handshake sau ServerHello và application data. Không thấy HTTP status hay Authorization trong TLS ciphertext **không chứng minh chúng không tồn tại**. Không bật TLS keylog, giải mã payload hoặc tải private keys để làm bài tập bình thường.

### 16.5. Khi không được capture

Dùng `ss`, eBPF/socket telemetry đã được platform cấp quyền, gateway access logs, VPC flow logs, JVM client tracing và server logs. Ghi hạn chế “không có PCAP tại LB managed”, không giả định “không bắt được packet ⇒ mạng không có packet”.

## 17. TLS, SNI, certificate và nhiều chân mã hóa

### 17.1. Frontend và upstream TLS độc lập

```text
Mobile client --TLS #1--> API gateway
             gateway --TLS #2--> orders-api JVM
             orders-api --TLS #3--> inventory backend
```

Cả ba TLS legs có thể có SNI, certificate, trust roots, mTLS identities và lifetimes khác nhau. Một log `SSLHandshakeException` ở Java HTTP client là lỗi ở outbound leg của process ấy, không chứng minh public frontend TLS certificate bị sai.

### 17.2. SNI khác HTTP Host

TLS ClientHello SNI xác định hostname mong muốn trước khi HTTP được gửi; HTTP/1.1 Host hoặc HTTP/2 `:authority` nằm trong request sau handshake. Khi test qua IP:

```bash
# Ép VIP cụ thể nhưng giữ URL hostname cho SNI/Host.
curl -v --max-time 10 \
  --resolve inventory.example.test:8443:203.0.113.8 \
  https://inventory.example.test:8443/health

openssl s_client \
  -connect 203.0.113.8:8443 \
  -servername inventory.example.test \
  -verify_hostname inventory.example.test \
  -verify_return_error </dev/null
```

Tên/IP chỉ phục vụ minh họa. `curl -H 'Host: inventory.example.test' https://203.0.113.8` **không tương đương** vì URL host khác, làm TLS hostname verification/SNI khác. `--resolve` bypass DNS **trong phép thử**, không chứng minh DNS public đúng. Không dùng `-k/--insecure` như cách “kiểm TLS OK”.

### 17.3. TrustStore và Java runtime khác OpenSSL host

Một JDK có truststore/custom CA riêng (ví dụ `javax.net.ssl.trustStore` hoặc TLS provider config). OpenSSL/curl thành công trên host **không đảm bảo** JVM có cùng CA, cipher/TLS policy/SNI hay clock. Xác minh effective Java runtime, trust roots metadata và SSL exception cause mà **không in passwords/private keys**.

### 17.4. TLS handshake log có thể nhạy cảm và gây tải

Java JSSE có debugging qua `-Djavax.net.debug=ssl,handshake` hoặc tùy flags. Điều này có thể ghi nhiều certificate details/identities, SNI và protocol internals, tăng log volume, có thể lộ thông tin nhạy cảm. **Không bật trên production đại trà** hoặc restart JVM để thêm flag khi chưa có phê duyệt, time window và quy trình redaction. Ưu tiên TLS alert counters, sanitized exceptions, proxy TLS metrics và short diagnostics được owner duyệt.

### 17.5. mTLS và service mesh thay log location

Nếu Istio/Envoy sidecar terminate/establish mTLS, Java ứng dụng có thể chỉ nói HTTP plaintext tới local sidecar; TLS exception có thể ở Envoy, không ở JVM. Ngược lại Java app tự tạo HTTPS trên một mesh mTLS leg có thể dẫn tới double TLS. Xác định **ai sở hữu TLS handshake** và đọc log đúng proxy/JVM trước khi kết luận.

## 18. HTTP status, gRPC và nguồn tạo phản hồi

### 18.1. Cùng HTTP 504, ba nguồn

1. **Ingress gateway** trả 504 vì không chờ được `orders-api`; Java app có thể không nhận request.
2. **orders-api Java** trả 504 do outbound `inventory` deadline; ingress chỉ chuyển tiếp status.
3. **inventory proxy/backend** trả 504, Java HTTP client nhận rồi map/rethrow thành status khác.

Phải ghi: `downstream_status`, `upstream_status`, `selected_upstream`, `request_id`, `trace_id` và timestamps theo hop khi có. Không mặc định cùng status code nghĩa cùng nguồn.

### 18.2. Bảng phân biệt Java log và network reality

| Java hoặc proxy event | Có thể kết luận | Cần xem thêm |
|---|---|---|
| `server.request.begin` | Handler/filter đã bắt đầu trong JVM | Client→edge TLS và response outcome |
| `http.client.connect.start` từ instrumentation | Client bắt đầu kết nối theo instrumented stage | DNS effective IP, TCP SYN, proxy |
| `http.client.response.headers` | Header đã vào HTTP client | Body completion, cancel, server response log |
| `http.client.complete status=503` | Client nhận HTTP status 503 | Gateway vs backend, retries và selected target |
| `http.client.timeout` | Deadline/timeout xảy ra theo API | Server có tiếp tục xử lý? stage nào? |
| `server.complete status=200` | Server layer quyết định gửi 200 | Response bytes tới caller chưa? |
| `grpc-status=14` | gRPC call báo UNAVAILABLE | HTTP/2 transport, app errors, retries/deadline |
| `tcp.reset` | Một socket bị reset tại điểm quan sát | Ai gửi RST, seq/ACK, idle state |
| PCAP TLS application data | Bytes mã hóa đã truyền qua point đo | Nội dung HTTP/grpc, nếu không có app logs |

### 18.3. Status từ backend có thể tới sau caller deadline

```text
T0  orders-api -> inventory request (HTTP client timeout=3 s)
T1  inventory nhận request, bắt đầu xử lý 4 s
T3  orders-api hết deadline, trả 504 cho client
T4  inventory xử lý xong, server log 200
T4+ network response attempt tới socket caller đã hủy
```

Không có mâu thuẫn giữa “client 504” và “backend 200”; chúng đo **kết quả ở các ranh giới khác nhau**. Nếu operation có side effects, cần kiểm idempotency/cancellation propagation, không gửi request lặp tùy tiện để “xem có được 200 không”.

### 18.4. Khi proxy trả response không tới Java handler

WAF/auth gateway có thể trả 401/403/429; TLS handshake hoặc TCP connect fail xảy ra **trước** servlet. Không tìm inbound Java request_id rồi kết luận application log mất. Lần theo edge LB/proxy stage, TLS alert/connection logs hoặc packet capture trước app.

## 19. Từ một PCAP sang các candidate requests: quy trình thực chứng

### 19.1. Giới hạn tập ứng viên

1. Xác định packet capture host/netns/interface, time UTC, offset và mất gói.
2. Chọn IP family, destination IP:port, NAT/proxy translations và direction.
3. Liệt kê TCP connections/`tcp.stream` trong khung thời gian.
4. So timestamps SYN/handshake, FIN/RST, TLS record lengths và bytes/ACK với Java `connect`/`send`/timeout logs.
5. Ghép proxy connection ID, NAT mapping, local source port hoặc target backend ID nếu có.
6. Nếu HTTP/2/gRPC hoặc keepalive, tìm **stream/request attribution ở application/proxy log**, không gán một TCP stream cho một `request_id` đơn nhất.
7. Kết luận đúng mức chắc chắn; nếu không có socket ID/correlation, ghi “candidate flows 12, 13, 14” và yêu cầu telemetry hẹp hơn.

### 19.2. Vì sao trace_id không xuất hiện trong ciphertext?

HTTP headers, kể cả `traceparent`/`X-Request-ID`, thường được mã hóa khi nằm trong HTTPS/TLS. PCAP TLS không cho bạn grep `req-f83` hoặc `traceparent`. Ngoại lệ như plaintext leg sau TLS termination phải được xác minh theo điểm bắt; capture plaintext chứa credentials/PII và đòi kiểm soát nghiêm ngặt.

### 19.3. NAT mapping phải có thời gian

```text
10.12.1.25:51142 -> 10.25.2.80:8443 TCP
NAT at 02:10:04.180Z:
  10.40.1.5:60022 -> 10.35.1.42:8443 TCP
expires at 02:11:14Z (minh họa)
```

Một NAT tuple có thể tái sử dụng sau expiry; kết quả kiểm conntrack lúc 03:00 **không** chứng minh mapping đó tồn tại lúc 02:10 nếu state đã thay. Dùng logs/capture timeline và source state tương ứng. Không flush conntrack hoặc restart gateway để kiểm tra một request lỗi.

### 19.4. Nếu peer IP thay vì DNS failover

Java log logical host `inventory.internal` và capture thấy peer IP `10.35.1.42`, còn DNS lookup hiện tại trả `10.35.1.43`. Điều này chưa chứng minh Java dùng DNS cache sai: có thể kết nối được mở **trước DNS update** và tái sử dụng, hoặc proxy có destination mapping riêng. Kiểm connection creation time, endpoint selected bởi proxy và actual resolve event khi có.

## 20. Tối thiểu hóa dữ liệu chẩn đoán và rủi ro observability

### 20.1. Những thứ không nên thu chỉ để ghép log

Không bật full HTTP body logging, không thu toàn bộ Authorization/Cookie/JWT, không bật TLS key logging hay export private keys, không ghi toàn bộ Java system properties/environment vì có thể chứa secrets. Cũng không gửi raw PCAP/heap dump/traces chứa user data lên ticket/vendor/AI không được phép.

### 20.2. Thứ tự bằng chứng ít xâm lấn

1. Existing structured logs theo `request_id`/`trace_id` và time.
2. Existing proxy/gateway logs (route, target, upstream status, response flags).
3. Existing metrics: errors, RTT, connect/TLS latency, retries/pool saturation.
4. Socket/flow metadata ở đúng node, khi được phép.
5. Short packet capture **đúng flow/time/interface**, hạn chế snaplen và retention.
6. High-volume TLS debug/JFR/extended tracing chỉ theo owner approval và thời gian ngắn.

### 20.3. Tránh tăng cardinality metrics

`request_id` hoặc `trace_id` là giá trị có cardinality rất cao; **không dùng chúng làm Prometheus metric labels**. Đặt trong logs/traces, còn metrics dùng service, route template, peer service, status class, error category và zone/region với giới hạn dimensions.

### 20.4. Sampling và log loss

Trace sampling có thể bỏ request quan trọng, log pipeline có thể drop do backpressure, proxy access logs có thể disabled. Trước khi nói “request không đi qua X”, xác minh logging enabled, sampling policy, ingestion health và timestamps. “Không thấy log” thường là **bằng chứng âm có điều kiện**, không phải bằng chứng absence tuyệt đối.

### 20.5. Clock metadata và retention

Bằng chứng khó tái hiện nếu thiếu source timezone, clock uncertainty và file creation interval. Lưu artifacts trong kho có ACL, thời hạn lưu, redaction, checksum/manifest nếu cần chain of custody. Không coi `tcpdump -s 128` tự động bảo mật dữ liệu.

## 21. Runbook 16 bước: từ Java request log đến network flow

### Bước 1 — Chốt symptom của một yêu cầu

Ghi một request/call cụ thể: client network, host, method/route template, UTC time window, request_id/trace_id (nếu có), status/exception, p95/p99, retry behavior. “Java timeout” chưa phải symptom có thể định vị.

### Bước 2 — Xác nhận identity và trust boundary

ID do trusted gateway hay app sinh? Proxy có rewrite `X-Request-ID`? Trace propagator là W3C, B3 hay custom? Nếu logs không chung ID, tìm mapping ở gateway/request headers đã được sanitize. Không dùng raw user-provided ID làm căn cứ duy nhất.

### Bước 3 — Xác định service, instance và Java runtime

Ghi namespace/Pod/VM/node/zone, service version, container restart, JDK version và HTTP client implementation. Một JVM có thể có nhiều HttpClient instances/pools; DNS/TLS behavior khác theo JDK, libraries và mesh.

### Bước 4 — Chuẩn hóa timeline

Chuyển log timestamps/PCAP time sang UTC, ghi event time vs ingestion time, clock skew bound/NTP và time resolution. Dùng durations monotonic tại mỗi process khi có, tránh trừ wall clock giữa hai hosts để kết luận RTT.

### Bước 5 — Dựng causal chain từ trace hoặc logs

Tìm inbound server log/spans, outbound client attempts và backend server log tương ứng; vẽ parent-child links, proxy hops và gRPC/message fan-out. Gắn source cho từng cạnh; không nối hai events chỉ vì cùng URL.

### Bước 6 — Đọc lỗi theo stage, không chỉ class exception

Tách DNS lookup → connect/pool acquire → TCP handshake → TLS handshake → request write → response headers/body → application outcome. Nếu client không log stage cụ thể, ghi Unknown và chọn telemetry phù hợp, không tự gọi mọi timeout là packet loss.

### Bước 7 — Xác định effective destination

Logical hostname ≠ resolved IP/port nếu có DNS cache, proxy, LB, service mesh hoặc IPv6. So actual socket peer/proxy target và outbound config; ghi method/path/status, proxy type và DNS location.

### Bước 8 — Phân biệt logical calls và attempts

Retry ở Java client, SDK, proxy hoặc service mesh? Tạo bảng `request_id/trace_id → attempt → chosen endpoint/connection → outcome`. Kiểm idempotency với các POST/PUT có side effects, không bật retry ngoài approval.

### Bước 9 — Xác định các connection candidates

Dựa vào host/Pod IP, peer IP, source port (nếu có), time window, TCP 5-tuple và connection ID của proxy/client. Với keepalive/H2, một connection có nhiều requests; không ép map 1–1.

### Bước 10 — Đọc LB/proxy logs

Tìm listener/route/selected upstream, down/upstream status, reset flags, connect latency, TLS errors và retry counts, cùng request ID/timestamp. Nếu managed proxy không cung cấp packet capture, dùng telemetry đó làm hop evidence.

### Bước 11 — Đọc backend evidence

Backend có nhận request ID/trace? Nếu có, xử lý bao lâu, trả status gì, socket có bị client cancel không? Nếu không thấy, xác nhận log enable/sampling trước khi kết luận packet không đến.

### Bước 12 — Kiểm TCP/TLS hai phía nếu cần

Chọn đúng điểm đo, netns, IP family/tuple; xem SYN/SYN-ACK, retransmission/FIN/RST, TLS SNI/alert và response bytes, quality of capture. Không yêu cầu TLS keys để định vị TCP loss/timeout.

### Bước 13 — Loại trừ sai lệch do instrumentation

MDC thất lạc trên async, spans chưa sampled, proxy tự đổi ID, ingestion delay, client clock skew, `-i any` duplicates, NAT tuple reuse, HTTP2 stream reuse. Một trace thiếu span không tự chứng minh một hop không tồn tại.

### Bước 14 — Viết giả thuyết có phản chứng

Ví dụ: “Proxy idle timeout đã đóng socket, Java HttpClient tái dùng connection rồi gặp reset.” Dự đoán lỗi chỉ sau idle window, fresh connect thành công, FIN/RST timing từ proxy khớp, access log có reuse/attempt. Nếu lỗi xảy ra cả trên fresh connections và SYN timeout, phải đổi giả thuyết.

### Bước 15 — Báo mức độ chắc chắn

**Observed:** “Java attempt 2 timeouts sau 1508 ms, proxy log ghi upstream reset, capture có RST từ hop X.” **Inferred:** “Idle pool reuse là nghi vấn.” **Confirmed:** khi có config timeout, packet log/connection ID/timestamps và phép thử đối chứng nhất quán. Không nói “network packet lost” chỉ từ một exception.

### Bước 16 — Thay đổi đúng owner, xác minh đầy đủ

Chỉ đề xuất thay DNS/cache, connection pool timeout, TLS trust, retry budget, proxy idle timeout, backend readiness hoặc network policy khi xác định đúng lớp. Cần approval, blast radius, rollback và test end-to-end gồm positive/negative scenarios, error rate, latency, retries, security và business correctness.

## 22. Mười hai tình huống chẩn đoán theo thời gian và ID

### Tình huống A — Async CompletableFuture làm mất request ID

**Triệu chứng:** Inbound Spring controller log có `request_id=req-81`, outbound async HTTP call log chỉ có “timeout inventory” không có ID. Log collector hiển thị hàng chục timeouts gần nhau.

**Quan sát:** Controller dùng SLF4J MDC; outbound call chạy trên shared executor. Tracing instrumentation cho child span thiếu parent trace trên một số tasks.

**Giả thuyết:** Context không được propagate qua async boundary, khiến correlation bị đứt, không nhất thiết là nhiều requests không liên quan.

**Phép kiểm:** Dùng synthetic request, log thread name/task ID tối thiểu trong test, so context trước/đầu task và sau completion; kiểm OTel context propagation integration cho Executor, không dùng ThreadLocal static.

**Phản chứng:** Nếu task đã có cùng trace_id và request ID nhưng logs thiếu field do encoder/exporter mapping, đây là **logging pipeline problem**, không phải async propagation.

**Hướng xử lý:** App/observability owner sửa context propagation, thêm restoration/cleanup, test concurrent requests A/B để chắc không lẫn IDs.

### Tình huống B — Request ID từ client không tin cậy làm nhiễm log

**Triệu chứng:** Support tìm `request_id=req-good` nhưng cùng ID xuất hiện ở 30 users, một dòng log chứa ký tự xuống dòng giả. Gateway forward raw `X-Request-ID` từ Internet.

**Giả thuyết:** Client có thể tự đặt/giả mạo ID; việc ghép logs theo ID duy nhất tạo causal chain sai, có nguy cơ log-injection.

**Phép kiểm:** Đọc trusted ingress policy tạo/sanitize ID, log schema và nguồn carrier; thử ID synthetic có độ dài không hợp lệ trong lab, không dùng dữ liệu thật.

**Phản chứng:** Nếu gateway thật luôn regenerate ID có collision-resistant generator, trùng ID có thể đến từ pipeline duplicate ingestion hoặc test harness.

**Hướng xử lý:** Security/edge/app owner tạo trusted ID, whitelist charset/length cho incoming metadata, escape log values; dùng distributed tracing hợp lệ thay user IDs.

### Tình huống C — Đồng hồ Node A lệch +400 ms

**Triệu chứng:** Backend log “received” lúc 02:10:04.100Z, nhưng frontend log “sent” lúc 02:10:04.350Z. Kỹ sư bảo backend nhận request trước khi client gửi.

**Quan sát:** Node backend clock lệch âm khoảng 400 ms; frontend clock được đồng bộ. Mỗi process dùng `nanoTime` đo durations bình thường.

**Giả thuyết:** Thứ tự wall timestamps đảo do clock skew, không phải network/time travel.

**Phép kiểm:** Đọc NTP/clock offsets của nodes, UTC formatting/ingestion delay, monotonic durations và trace parent-child causality. Ghi uncertainty; không dựa vào chỉ 250 ms chênh lệch.

**Phản chứng:** Nếu clocks đều chuẩn trong vài ms và logs có request IDs đúng, xem message queue/fanout/cached response hoặc source timestamp semantics sai.

**Hướng xử lý:** Platform/observability owner khắc phục clock monitoring, đồng nhất UTC; không “sửa” code timeout bằng thay time offset.

### Tình huống D — Java DNS cache vẫn dùng IP trước failover

**Triệu chứng:** DNS hiện tại trả `10.25.2.81`, nhưng Java outbound kết nối `10.25.2.80` một lúc sau DNS cutover; một số requests timeout.

**Quan sát:** Java HTTP client pool có keepalive connection mở trước cutover hoặc JVM resolver cache giữ address cũ. Một proxy có thể tự resolve hostname.

**Giả thuyết:** Endpoint selection/connection reuse theo state cũ, chưa đủ kết luận Java DNS TTL bị cấu hình sai.

**Phép kiểm:** Ghép connection creation time, last DNS resolution, local/remote socket peer, proxy/mesh config, A/AAAA trả theo resolver thực. So request trên fresh connection trong lab nếu được phép.

**Phản chứng:** Nếu Java đã kết nối IP mới và timeout tại TLS handshake, DNS cache không giải thích lỗi đó.

**Hướng xử lý:** App/platform owner kiểm DNS/connection lifecycle, failover strategy và proxy owner; không flush DNS cache toàn cluster theo phỏng đoán.

### Tình huống E — Java timeout nhưng backend log 200

**Triệu chứng:** `orders-api` ghi `HttpTimeoutException` sau 3 s; `inventory` log 200 cho cùng trace_id lúc T+4 s.

**Quan sát:** Backend request duration 4 s; caller timeout 3 s; proxy có thể tiếp tục xử lý request sau caller cancel.

**Giả thuyết:** Client deadline hết trước khi backend hoàn thành, không phải backend không nhận request.

**Phép kiểm:** Parent/child spans, request ID, backend start/end, response socket FIN/RST và proxy timeout stage; clock skew bounds. Kiểm cancellation và side effects.

**Phản chứng:** Nếu backend log 200 là retry attempt khác cùng trace, phải tách attempts; không quy một result backend vào Java attempt đầu.

**Hướng xử lý:** Owner giải quyết latency/cancellation/idempotency hoặc timeout budget đúng tầng, không tăng timeout tùy tiện để che backend performance.

### Tình huống F — HTTP/2 multiplex trên một TCP stream

**Triệu chứng:** Java server log ba gRPC calls A/B/C gần nhau, PCAP chỉ có một TCP connection với TLS application data. Wireshark đánh dấu retransmission cùng thời điểm RPC B deadline.

**Giả thuyết:** Calls dùng chung HTTP/2/TLS socket; retransmission có thể ảnh hưởng latency của nhiều streams, nhưng không chứng minh segment đó chứa riêng B.

**Phép kiểm:** Tìm gRPC stream IDs và per-call spans/logs ở gateway/client, TCP seq/ACK/retrans ranges, RTT và response flags; ghi multiplexing và possible HOL blocking trên TCP.

**Phản chứng:** Nếu RPC B thực đi connection mới hoặc backend app đã tự trả deadline error không có network delay, không quy retransmission ở connection A là nguyên nhân của B.

**Hướng xử lý:** Network/Java/proxy owner đánh giá congestion, pool/stream behavior và upstream latency, không tự giảm MTU hoặc disable HTTP/2.

### Tình huống G — Proxy idle timeout và stale pooled socket

**Triệu chứng:** Request đầu sau 90 s idle thường `SocketException: Connection reset`; retry trên fresh socket thành công. Requests trong khoảng hoạt động liên tục không lỗi.

**Quan sát:** Proxy timeout đóng idle connection trước Java pool; FIN/RST/connection close logs gắn đúng tuple/timestamp.

**Giả thuyết:** Java client tái sử dụng connection đã hết hạn ở middlebox/proxy, gây reset trên lần gửi đầu sau idle.

**Phép kiểm:** So idle duration distribution, pool last-used time, FIN/RST phía proxy, fresh vs pooled requests, retry counts và timeout policies. Không khẳng định proxy lỗi chỉ từ reset.

**Phản chứng:** Nếu fresh TCP SYN cũng timeout hoặc reset trước TLS, có khả năng firewall/route/backend listener, không chỉ stale connection pool.

**Hướng xử lý:** App/proxy owner phối hợp idle timeouts, pool eviction/keepalive và controlled retries; không restart LB để xử lý một flow.

### Tình huống H — TLS SNI ở Java khác curl test

**Triệu chứng:** Curl trên host tới `inventory.example.test` thành công, JVM outbound gặp `SSLHandshakeException` “hostname mismatch”.

**Quan sát:** Java app dùng hostname IP khác, custom truststore/CA hoặc proxy CONNECT; curl dùng host OS truststore, SNI correct.

**Giả thuyết:** TLS endpoint identity/trust của Java request khác phép thử curl, không phải “mạng không thông”.

**Phép kiểm:** Effective URI host, resolved/remote IP, backend certificate SAN/issuer/chain và Java truststore metadata; dùng `curl --resolve`/`openssl s_client -servername` đúng hostname để đối chiếu.

**Phản chứng:** Nếu JVM TLS handshake thành công và lỗi phát sinh tại HTTP 503, TLS hostname mismatch không thể là nguyên nhân của request đó.

**Hướng xử lý:** PKI/Java client owner xác nhận SNI/trust/CA chain, không dùng `trustAllCerts` hoặc tắt hostname verification.

### Tình huống I — NAT đổi port làm match nhầm PCAP

**Triệu chứng:** Java log local socket `10.12.1.25:51142`; backend PCAP chỉ thấy `10.40.1.5:60022` nên network team kết luận request chưa tới backend.

**Quan sát:** Có egress NAT/proxy giữa hai chặng; conntrack/flow log đúng thời gian cho mapping. Backend app log request ID đã nhận.

**Giả thuyết:** Hai tuples đại diện các chặng của cùng logical request, không mâu thuẫn.

**Phép kiểm:** NAT state/log, gateway request ID/upstream target, clock sync và packet timestamps; không nối dựa vào IP suffix giống nhau.

**Phản chứng:** Nếu NAT mapping là của flow khác hoặc sau port reuse, không được khẳng định hai PCAP cùng flow; cần thêm socket/proxy evidence.

**Hướng xử lý:** Bổ sung topology/flow correlation metadata, không thay firewall để “giữ nguyên client port”.

### Tình huống J — Trace sampling làm mất backend span

**Triệu chứng:** orders-api log `trace_id=...`; tracing UI không có backend span. Backend access log lại có cùng trace ID và đã xử lý 200.

**Giả thuyết:** Sampling, exporter drop hoặc instrumentation thiếu khiến trace view không đầy đủ; không phải backend không nhận.

**Phép kiểm:** Sampling flags/decisions, propagation logs, OTel collector/exporter health, SDK version, backend instrumentation và log timestamps.

**Phản chứng:** Nếu backend log cùng ID là do reuse/untrusted carrier hoặc không cùng attempt, cần đổi cách correlation; một ID được copy không tự chứng minh causality nếu trust boundary sai.

**Hướng xử lý:** Observability owner cải thiện sampling/traces/log mapping, tránh tăng global sampling lên 100% trong production mà không tính tải/PII.

### Tình huống K — Gateway retry nhân đôi xử lý POST

**Triệu chứng:** Client gửi một POST với request ID `req-POST-1`, Java backend log hai requests cùng ID và hai transactions đã được tạo; client chỉ thấy cuối cùng HTTP 200.

**Quan sát:** Gateway upstream attempt 1 timeout sau khi backend đã commit; gateway retry attempt 2 tới Pod khác; idempotency key không được thực thi đúng.

**Giả thuyết:** Retry sau ambiguous timeout gây **at-least-once processing** và side effects trùng.

**Phép kiểm:** Gateway retry logs, per-attempt backend transaction IDs, timeline commit/cancel, idempotency contract. Không gọi lại POST production chỉ để tái hiện.

**Phản chứng:** Nếu hai server logs là duplicate ingestion từ một HTTP request và chỉ một transaction tồn tại, chưa có bằng chứng request thật được thực thi hai lần.

**Hướng xử lý:** API/gateway/application owner giới hạn retry theo semantics và thực thi idempotency phù hợp; không tự tăng retry count để tăng success metric.

### Tình huống L — Không thấy request ID vì TLS fail trước Servlet

**Triệu chứng:** Client báo TLS handshake failure với `orders-api`, Java HTTP application logs không có `request_id`, nhưng ingress TCP listener metrics có connection.

**Giả thuyết:** Failure diễn ra **trước Servlet filter**: TLS terminated tại ingress/Java connector/mesh sidecar, không vào request handler.

**Phép kiểm:** TLS listener/edge logs, SNI/certificate/mTLS, OpenSSL test đúng hostname, packet ClientHello/alerts và source IP/port, controller status. Kiểm app log sampling nhưng không đợi filter log chưa thể sinh.

**Phản chứng:** Nếu HTTP request đã được servlet nhận và trả 403 theo trace ID, handshake đã hoàn thành trên leg đó; phân biệt mTLS upstream leg khác.

**Hướng xử lý:** TLS owner/edge/platform điều tra trust/cert/protocol, không thêm request log vào Servlet để “bắt” ClientHello trước HTTP.

## 23. Ca thực hành end-to-end: 504 ở Java nhưng inventory trả 200

### 23.1. Dữ liệu giả định

Một client gửi `POST /v1/orders`; ứng dụng Java đồng bộ gọi inventory qua HTTPS, đi qua egress proxy. Các nguồn được chuẩn hóa về UTC:

```text
Time UTC         Source          Event
02:10:04.100     edge-gw         request_id=gw-901, route=orders, upstream=orders-a
02:10:04.120     orders-a JVM    request_id=req-f83, trace_id=4bf..., inbound.begin
02:10:04.132     orders-a JVM    trace_id=4bf..., inventory logical call begin
02:10:04.148     orders-a JVM    attempt=1, peer=inventory.internal:8443
02:10:04.160     egress-proxy    request_id=req-f83, upstream=inventory-pod-7
02:10:04.180     inventory-7    trace_id=4bf..., server.begin
02:10:06.172     orders-a JVM    attempt=1, category=request_timeout, elapsed=2024ms
02:10:06.190     orders-a JVM    attempt=2, peer=inventory.internal:8443
02:10:06.204     egress-proxy    request_id=req-f83, upstream=inventory-pod-9
02:10:06.235     inventory-9    trace_id=4bf..., server.begin
02:10:07.132     orders-a JVM    outbound logical deadline reached; status=504
02:10:07.140     edge-gw         request_id=gw-901, upstream_status=504, client_status=504
02:10:08.210     inventory-7    trace_id=4bf..., server.complete status=200
02:10:08.580     inventory-9    trace_id=4bf..., server.complete status=200
```

Giả định các source clocks được sync trong ±10 ms, nhưng log pipeline có ingestion lag đến 20 s; timestamps bên trên là **event time**, không phải ingestion time. Đây là một ca mô phỏng, không thể coi numbers là đo đạc production.

### 23.2. Cần bổ sung bản đồ ID

```text
Edge logical request:        gw-901
Gateway -> orders ID:        req-f83 (mapping trong edge log)
Distributed trace:           4bf...
orders outbound call:        inventory logical call #1
  Client attempt 1:         req-f83, upstream inventory-pod-7
  Client attempt 2:         req-f83, upstream inventory-pod-9
Potential physical sockets:  need client/proxy socket IDs and NAT mappings
```

Vì `request_id` giữ nguyên qua attempts, **chỉ dùng request_id không phân biệt được hai lần gọi inventory**. Cần `attempt`, client span ID, upstream target ID hoặc proxy attempt marker. Nếu proxy tự retry, số backend attempts có thể lớn hơn số Java client attempts.

### 23.3. Đặt câu hỏi theo lớp

1. **DNS:** Inventory logical hostname giải ra IP nào ở attempt 1/2? Có forward proxy resolve remote không?
2. **TCP:** Mỗi attempt có socket mới hay reuse? PCAP có SYN không, hay chỉ TLS application data? Nếu reused, vắng SYN là bình thường.
3. **TLS:** Có TLS handshake mới hay session tồn tại? TLS ciphertext không tiết lộ HTTP response status.
4. **Proxy:** Egress logs cho biết selected target Pod 7/9, response flags và upstream timeout stages nào?
5. **Backend:** Hai Pods đều log 200 nhưng xử lý mất 4.03 s và 2.345 s tương ứng; did caller wait?
6. **Deadline:** Java request timeout ~3 s, attempt 1 ~2 s, attempt 2 không đủ remaining budget hay có policy riêng?
7. **Side effects:** Inventory call là GET thuần hay có nghiệp vụ ghi? Retry có an toàn không?

### 23.4. Các phép suy luận đúng và sai

- **Observed:** orders-a trả 504 sau khoảng 3.012 s tính từ inbound begin, gateway chuyển 504 tới client.
- **Observed:** inventory-pod-7 và inventory-pod-9 ghi 200 cho cùng trace, nhưng **khác attempts**.
- **Inferred:** timeout budget phía orders-a hết trước khi backend trả 200; backend tiếp tục xử lý sau client timeout.
- **Unknown:** lần response 200 có đến egress proxy? Caller đã cancel stream/TCP connection chưa? Có side effects lặp? PCAP/egress logs cần xác minh.
- **Sai:** “Vì backend 200 nên mạng chắc chắn không có vấn đề.”
- **Sai:** “Vì PCAP không thấy plaintext HTTP 200 nên backend chưa gửi.”
- **Sai:** “Java 504 và backend 200 chứng minh clock lệch.” Clocks trong bài đã sync; deadlines vẫn gây kết quả khác.

### 23.5. Một PCAP ngắn giả định

```text
02:10:04.149 SYN 10.12.1.25:51142 -> 10.25.2.80:8443
02:10:04.168 SYN,ACK ...
02:10:04.175 ClientHello
02:10:04.210 TLS Application Data
02:10:07.131 RST from orders-a (ví dụ)
```

PCAP này có thể chứng minh một transport leg có TLS bytes và RST tại thời điểm deadline, **nhưng không gắn chắc RST với attempt 1/2 nếu không có socket/stream mapping**. Nếu gRPC/HTTP2 multiplex, RST TCP có thể làm ảnh hưởng nhiều RPCs, còn một RST_STREAM HTTP2 không nhất thiết tạo TCP RST.

### 23.6. Hướng xử lý không phá hiện trường

Kiểm timeout budget chain (edge→orders→inventory), backend latency p95/p99, pool utilization, retry policies và idempotency. Nếu cần tăng instrumentation, áp vào một canary/test account với owner phê duyệt. **Không** tăng timeout của mọi clients, tắt TLS validation hoặc nâng retry limit toàn fleet khi chỉ có một timeline.

## 24. Mẫu điều tra và bàn giao một request cho Network/Java/Platform team

### 24.1. Biên bản mẫu có thể sao chép

```text
INCIDENT ID       : JAVA-NETWORK-CORRELATION-DEMO-012
Service/module    : orders-api / NETWORK_TROUBLESHOOTING
Scope/time        : 2026-12-08 02:10:04-02:10:10Z
Clock assurance  : Host offsets within +/-10 ms (minh họa)
Request          : POST /v1/orders (route template)
Client request ID: gw-901 (trusted edge)
Java request ID  : req-f83 (mapping edge->Java verified)
Trace ID         : 4bf92f3577b34da6a3ce929d0e0e4736
Java instance    : orders-a, zone-a, JDK 17
Upstream host    : inventory.internal:8443
HTTP client      : JDK HttpClient; HTTP version/pool to verify
Attempts         : #1 timeout 2024ms; #2 started 02:10:06.190Z
Gateway selected : inventory-pod-7 then inventory-pod-9
Socket identity  : not captured (candidate flows only)
NAT mapping      : unknown; request netflow follow-up needed
Frontend TLS     : client->edge successful
Upstream TLS     : app/proxy legs not yet proven separately
Java outcome     : HTTP 504, duration 3012ms
Inventory result : Pod-7 200 at 02:10:08.210Z
Inventory result : Pod-9 200 at 02:10:08.580Z
Capture location : orders-a netns eth0, BPF scoped, drops unknown
Observed         : Java timeout before inventory completion
Inferred         : Deadline budget shorter than backend service time
Unknown          : Retry idempotency, cancellation, NAT/stream correlation
Next experiment  : Per-attempt spans/proxy logs and bounded socket telemetry
Other hypotheses : Idle connection reset, backend queueing, TLS delays
Not performed    : No restart, no DNS flush, no firewall/TLS changes
Owner            : orders-api + inventory + gateway/net platform
Potential fix    : Review timeout/retry/idempotency/performance
Verification     : Same synthetic route, 200/latency/retries and negative tests
Data handling    : Minimal logs, no tokens, ACL and retention approved
```

### 24.2. Checklist trước khi gọi FINISH ở một incident thực

```text
[ ] A request is specified (method/route, timestamp, client outcome)
[ ] Inbound request ID and distributed trace IDs are trusted/validated
[ ] Source system/instance/namespace/JDK and version identified
[ ] Wall times normalized to UTC; clock errors and ingestion lag noted
[ ] Java durations measured monotonic; timeout stage is explicit or unknown
[ ] Parent/child spans, async propagation, retry/attempt IDs verified
[ ] Effective DNS result, IPv4/IPv6, proxy and LB path identified
[ ] TCP peer local/remote port (if known), NAT mappings scoped by time
[ ] Per-connection vs per-request/HTTP2 stream distinction preserved
[ ] Gateway/access logs linked to backend request ID/trace/time
[ ] TCP/TLS/HTTP/gRPC outcomes distinguished, response source identified
[ ] Backend processed? latency/status/cancel/idempotency checked
[ ] Packet capture location/filter/drops/offload and timestamps recorded
[ ] Missing evidence and alternative explanations stated explicitly
[ ] Change owner/approval/rollback, test route and privacy scope documented
```

### 24.3. Viết kết luận theo ba cấp

| Mức | Mẫu diễn đạt | Không nên nói |
|---|---|---|
| **Observed** | “Proxy log chọn Pod-7 cho attempt 1; JVM timeout sau 2024 ms; Pod-7 hoàn thành 200 ở T+4 s.” | “Proxy đã làm mất packet.” |
| **Inferred** | “Timeout budget phía caller ngắn hơn backend processing time; request có thể bị cancel.” | “Backend hoàn toàn khỏe vì 200.” |
| **Confirmed** | “Có deadline config, per-attempt trace, response/cancel logs và phép thử đối chứng xác nhận caller hủy trước khi backend hoàn thành.” | “Mọi timeout sẽ do cùng lý do này.” |

### 24.4. Thông tin hạn chế cần nêu trung thực

Nếu không có access logs từ provider LB hoặc quyền đọc PCAP tại egress, ghi rõ. Nếu tracing sampled out, cần ghi “trace not recorded” chứ không nói backend không nhận. Nếu Java socket client không expose local port, không bịa ra 5-tuple; có thể đưa danh sách candidate flows và đề xuất telemetry phù hợp theo owner.

## 25. Các sai lầm thường gặp khi ghép Java log và gói mạng

- **“Cùng request_id là cùng TCP connection.”** HTTP keepalive, HTTP/2 và retries làm quan hệ nhiều-nhiều.
- **“Cùng trace_id nghĩa mọi spans đều được ghi.”** Sampling/exporter/drop có thể để trace không đầy đủ.
- **“Một trace_id giống nhau là bằng chứng người dùng đã được xác thực.”** Tracing context không phải auth token.
- **“Client gửi X-Request-ID gì cũng có thể tin.”** Có thể giả mạo/trùng/log injection.
- **“Java log không có request ID nghĩa packet không tới host.”** TCP/TLS fail có thể xảy ra trước Servlet.
- **“MDC tự truyền qua CompletableFuture.”** Thường không có bảo đảm nếu thiếu propagation.
- **“MDC.remove không cần vì một request/một thread.”** Server thread pool reuse dẫn đến nhiễm context.
- **“Dùng static request ID cho async sẽ giải quyết mọi lỗi.”** Gây rò chéo requests và không thread-safe.
- **“Java HttpClient có thể luôn log local TCP port.”** API mức HTTP không bảo đảm expose socket metadata.
- **“HTTP client connectTimeout là timeout cho mọi request kể cả pooled connection.”** Chỉ có ý nghĩa ở connection establishment phù hợp.
- **“HttpTimeoutException chắc chắn do packet loss.”** Có thể app chậm, queue, proxy timeout hoặc deadline.
- **“UnknownHostException chứng minh firewall đã drop TCP.”** Có thể chưa có TCP SYN.
- **“Không có DNS query khi timeout nghĩa Java chưa resolve.”** Cache/proxy có thể resolve trước hoặc remote.
- **“Hostname trong Java log là remote IP trên dây.”** DNS, NAT/proxy/service discovery thay destination.
- **“IPv4 PCAP trống nghĩa không có request.”** Có thể kết nối IPv6 hoặc qua namespace/proxy khác.
- **“Java and gateway timestamps có thể trừ trực tiếp để tính RTT.”** Clock skew/ingestion offset cần kiểm.
- **“System.nanoTime là Unix timestamp.”** Giá trị có arbitrary origin, chỉ dùng duration cùng runtime.
- **“Log ingestion time là event time.”** Shipper buffering và retries gây trễ.
- **“Request cùng giây là cùng request.”** High concurrency cần ID, instance và hop evidence.
- **“Một PCAP tcp.stream là định danh toàn hệ thống.”** Index chỉ duy nhất trong file được phân tích.
- **“TCP retransmission chắc chứng minh lỗi network ở đó.”** Offload, capture loss, congestion/reordering còn.
- **“TCP ACK nghĩa application đã xử lý và commit.”** ACK chỉ phản ánh TCP receive state.
- **“Không đọc được HTTP response trong TLS PCAP nghĩa backend không trả.”** Nội dung đã mã hóa.
- **“TLS 1.3 ClientHello lúc nào cũng có SNI plaintext.”** ECH/khác protocol có thể thay khả năng quan sát.
- **“curl host TLS OK nghĩa Java truststore giống curl.”** CA/TLS provider/cipher/SNI khác.
- **“Bật javax.net.debug đại trà là lệnh đọc nhẹ.”** Có thể lộ metadata và tạo rất nhiều logs.
- **“Java server log 200 nghĩa client nhận 200.”** Response có thể rơi/reset/cancel sau handler.
- **“Client 504 và backend 200 là mâu thuẫn.”** Deadline hết trước backend processing completion.
- **“HTTP/2 200 nghĩa gRPC success.”** Cần `grpc-status` trailers.
- **“Một gRPC stream reset là TCP RST.”** HTTP/2 RST_STREAM khác TCP RST.
- **“Một connection chỉ có một HTTP/2 request.”** Multiplexing có nhiều concurrent streams.
- **“Gateway retry và Java retry đều chỉ sinh một backend attempt.”** Có thể nhân retries lên nhiều lần.
- **“Retry POST timeout luôn vô hại.”** Side effects trùng nếu thiếu idempotency.
- **“NAT tuple hiện tại đúng là tuple lúc incident.”** State có thời hạn và port reuse.
- **“Không có access log nghĩa không có packet.”** Lỗi trước HTTP hoặc logging/sampling off.
- **“Thông số tcpdump -s 128 ẩn mọi PII.”** Headers/metadata và packet nhỏ vẫn nhạy cảm.
- **“Trace ID hợp lệ nên log query có thể truy cập công khai.”** ACL/retention vẫn bắt buộc.
- **“Đẩy request_id thành label Prometheus giúp debug tốt hơn.”** Cardinality cực cao gây hại.
- **“Restart JVM/LB để tạo log mới là kiểm tra thuần đọc.”** Thay trạng thái, làm mất bằng chứng.
- **“Một lỗi đã hết sau restart chứng minh root cause là connection pool.”** Restart đổi nhiều biến.
- **“Không có network packet capture là không thể làm gì.”** Existing metrics/trace/gateway logs vẫn hữu ích.
- **“Chỉ cần một log error class để kết luận.”** Cần phase, time, attempts, protocol và phép thử phản chứng.

## 26. Bài tập tự đánh giá có lời giải

### Bài tập 1 — Ghép UTC

Log Java lúc `2026-12-08T09:10:04.120+07:00`. Gateway log timestamp `2026-12-08T02:10:04.125Z`. Hai mốc cách nhau khoảng bao nhiêu?

**Đáp án:** **5 ms** sau khi chuyển Java time sang `02:10:04.120Z`. Tuy nhiên chưa thể kết luận one-way latency đúng 5 ms nếu clock offsets khác nhau hoặc timestamp đánh dấu giai đoạn khác.

### Bài tập 2 — nanoTime và elapsed

Một thao tác bắt đầu `System.nanoTime()=5_000_000_000` và kết thúc `6_500_000_000`. Duration bao nhiêu?

**Đáp án:** 1.500.000.000 ns = **1,5 giây = 1.500 ms**. Không diễn giải các số này là giây UNIX.

### Bài tập 3 — Clock offset

Hai máy có sai số đồng hồ tối đa ±50 ms và ±30 ms. Hai event timestamps cách nhau 10 ms. Có đủ để nói event A chắc trước B không?

**Đáp án:** **Không.** Chênh lệch có thể bị ảnh hưởng tối đa khoảng 80 ms từ sai số tương đối theo mô hình biên. Cần đồng bộ tốt hơn hoặc dùng causality/trace links và local monotonic metrics.

### Bài tập 4 — MDC trong thread pool

Request A đặt `MDC.request_id=A`, hoàn tất nhưng không dọn; request B được cùng worker thread xử lý. Điều gì có thể xảy ra?

**Đáp án:** Log request B bị gắn nhầm A. Sử dụng `MDC.remove`/`putCloseable` trong scope có `finally`, và kiểm restoration khi copy MDC qua executors.

### Bài tập 5 — CompletableFuture mất trace

HTTP inbound có trace_id, nhưng log callback `CompletableFuture` không có. Có nghĩa network đã bỏ header traceparent không?

**Đáp án:** Chưa. Callback chạy thread/context khác; cần kiểm OTel/MDC propagation và exporter mapping. Không quy network loss khi chưa kiểm async boundary.

### Bài tập 6 — W3C traceparent

Trong `traceparent`, trace-id có bao nhiêu bytes, parent-id bao nhiêu?

**Đáp án:** **Trace ID 16 bytes (32 hex), parent ID 8 bytes (16 hex)**; cả hai phải không toàn 0 theo format chuẩn. Trace flags không đồng nghĩa tất cả spans chắc đã được lưu.

### Bài tập 7 — Request ID từ public header

Một client gửi `X-Request-ID=req-abc` và nhiều requests khác cố dùng cùng ID. Có thể dùng nó làm chứng cứ một request duy nhất không?

**Đáp án:** Không nếu nguồn không tin cậy. Trusted ingress nên generate/validate/sanitize, hoặc dùng internal ID và mapping. ID không phải identity/security proof.

### Bài tập 8 — TCP 5-tuple và keepalive

Năm HTTP/1.1 requests dùng một TCP keepalive connection. Có mấy TCP tuples và mấy logical requests?

**Đáp án:** Có thể **một tuple tại một chặng** trong thời gian connection sống, nhưng **năm requests**. TCP tuple không xác định request nào.

### Bài tập 9 — HTTP/2 multiplex

Một TCP/TLS connection có ba HTTP/2 streams với trace IDs khác nhau. TCP retransmission xảy ra. Có thể chỉ ra stream nào bị ảnh hưởng từ TLS PCAP không giải mã không?

**Đáp án:** Không một cách chắc chắn. Cần HTTP/2 per-stream instrumentation/proxy logs và timing; ciphertext không cho biết plaintext headers/stream framing.

### Bài tập 10 — TLS ciphertext

Tshark không hiển thị `HTTP 503` trong PCAP của HTTPS/8443. Có nghĩa server không gửi 503?

**Đáp án:** Không. TLS application payload mã hóa; đối chiếu Java client/proxy/backend logs và TCP/TLS record timings. Không bật key logging như bước mặc định.

### Bài tập 11 — DNS không có SYN

Java HTTP client ném `UnknownHostException`; tcpdump chỉ filter TCP/8443 không có SYN. Có nên kết luận LB đang chặn TCP?

**Đáp án:** Không. Lookup có thể fail trước TCP. Kiểm resolver, hostname, search domains, A/AAAA, cache và proxy DNS boundary.

### Bài tập 12 — JDK HttpConnectTimeoutException

Java client ném `HttpConnectTimeoutException` khi gọi inventory. Có thể xác nhận data packet mất ở hop nào không?

**Đáp án:** Không. Đây là timeout khi thiết lập kết nối theo JDK client; cần actual peer, SYN/SYN-ACK hai phía, LB/flow logs, DNS/proxy/timeouts và quality of capture.

### Bài tập 13 — HttpTimeoutException và backend 200

Client request timeout sau 3 giây, backend log 200 sau 4 giây cho cùng attempt. Kết luận phù hợp?

**Đáp án:** Backend có thể xử lý sau khi caller hết deadline; chưa chắc client nhận 200. So monotonic durations, backend start/end, proxy timeouts và cancellation/side effects.

### Bài tập 14 — Two TLS legs

Public ingress certificate hợp lệ nhưng Java outbound `SSLHandshakeException` đến backend. Thay ingress TLS Secret có phải bước đầu không?

**Đáp án:** Không. Outbound TLS là chặng riêng; kiểm JVM URI host/SNI, backend cert/truststore/mTLS và proxy TLS logs. Không dùng trust-all.

### Bài tập 15 — NAT đổi port

orders-api source `10.12.1.25:51142`, backend thấy `10.40.1.5:60022`. Có nhất thiết là hai logical requests khác nhau?

**Đáp án:** Không. NAT/egress proxy có thể đổi IP:port. Phải có flow mapping đúng timestamp và request/proxy metadata để xác nhận; không nối tùy tiện chỉ vì gần thời gian.

### Bài tập 16 — Socket reuse và DNS đổi IP

DNS mới trả IP B, Java vẫn gửi tới IP A và HTTP response thành công. Có đủ để kết luận cache DNS sai không?

**Đáp án:** Không. HTTP client có thể reuse existing TCP connection tới A, mở trước cutover; cũng có thể proxy resolve riêng. Kiểm connection age và actual endpoint.

### Bài tập 17 — Java retry và proxy retry

Java client retry một logical call thành 2 attempts; mỗi attempt được gateway retry tối đa 2 backend attempts. Tối đa bao nhiêu backend attempts?

**Đáp án:** Trong mô hình giả định mỗi lần Java attempt đều thực hiện đủ 2 backend tries, có **tối đa 4 backend attempts**. Thực tế cấu hình và early success/cancellation có thể giảm số này; với POST phải kiểm idempotency.

### Bài tập 18 — gRPC status

HTTP/2 response 200 nhưng trailer `grpc-status=14`. RPC thành công không?

**Đáp án:** Không; gRPC code 14 là **UNAVAILABLE**. Cần per-call gRPC status và proxy/backend logs; HTTP status không thay gRPC outcome.

### Bài tập 19 — tcp.stream

Wireshark file A gán TCP connection vào `tcp.stream=7`, file B cũng có `tcp.stream=7`. Chắc chắn cùng connection không?

**Đáp án:** Không. `tcp.stream` là index cục bộ từng file; phải so 5-tuple tại điểm đo, SYN/lifecycle, NAT mapping và time sync.

### Bài tập 20 — TCP ACK và commit

PCAP thấy ACK xác nhận request bytes, nhưng backend app log không có commit. Có chứng minh database transaction đã thành công không?

**Đáp án:** Không. TCP ACK chỉ cho thấy bytes được TCP receiver xác nhận; application/parser/transaction có thể chưa xử lý hoặc đã thất bại.

### Bài tập 21 — Trace UI thiếu span

orders-api logs có trace ID, backend logs cùng ID nhưng trace backend không xuất hiện trên UI. Có thể khẳng định HTTP request không tới backend không?

**Đáp án:** Không. Sampling/exporter drops/disabled instrumentation/propagation khác có thể làm UI thiếu span; kiểm backend request log/trusted ID, sampling và client/proxy status.

### Bài tập 22 — Phân loại 503 từ ai

Gateway log client_status=503, upstream_status=503, selected_backend=inventory-7 và backend log cùng request ID ghi 503. Có bằng chứng gateway không có backend không?

**Đáp án:** Không. Có bằng chứng backend đã được chọn và trả 503. Kiểm app/dependencies, proxy có thể chỉ chuyển tiếp 503.

### Bài tập 23 — Dữ liệu nhạy cảm

Kỹ sư muốn log toàn bộ `Authorization`, raw URL query và TLS keys để ghép Java request ID với PCAP. Có nên không?

**Đáp án:** Không. Những dữ liệu đó có thể chứa credentials/PII và giải mã traffic không cần thiết; ưu tiên trusted trace/request IDs, log metadata có cấu trúc, socket/proxy mapping và short capture có phạm vi, ACL và retention.

### Bài tập 24 — Phép thử đối chứng

Một HTTP call chỉ fail sau 90 giây idle, retry ngay sau đó thành công. Nên làm gì trước khi tăng retry count?

**Đáp án:** Kiểm pool/idle timeout ở Java và proxy, FIN/RST/connection reuse, fresh vs reused sockets, network NAT state, retry idempotency và correlation. Chỉ điều chỉnh timeout/eviction/retry qua owner approval.

## 27. Tổng kết: nối bằng ID, chứng minh bằng thời gian và network path

Quy trình chẩn đoán có thể tóm tắt:

```mermaid
flowchart TD
  A["Một request lỗi<br/>host/path/time/status"] --> B["Trusted request_id<br/>trace_id/span_id"]
  B --> C["UTC timeline + clock uncertainty<br/>monotonic durations"]
  C --> D{"Có đủ causal logs/traces?"}
  D -->|Có| E["Ghép inbound, outbound attempts<br/>proxy/upstream/backend"]
  D -->|Không| F["Kiểm sampling, MDC async<br/>trust mapping và log coverage"]
  F --> E
  E --> G["Effective DNS IP / proxy / NAT<br/>candidate TCP socket tuples"]
  G --> H["PCAP / flow logs đúng point<br/>SYN ACK FIN RST TLS metadata"]
  H --> I{"Kết quả ở hop nào?"}
  I -->|Transport| J["DNS/TCP/TLS/route/MTU/conntrack"]
  I -->|Application| K["HTTP/gRPC/status/deadline/retry/side effects"]
  J --> L["Observed / Inferred / Confirmed"]
  K --> L
  L --> M["Owner + approved fix<br/>rollback + end-to-end verification"]
```

**Những điều bắt buộc ghi nhớ:**

1. **Request ID và trace ID nối được log nghiệp vụ**, nhưng chúng không thay cho TCP connection identity. Luôn phân biệt logical call, attempt, stream và 5-tuple.
2. **Timeline cần UTC chuẩn hóa và clock uncertainty.** Dùng `Instant`/wall-clock để ghép nguồn, `nanoTime`/duration để đo local elapsed; ingestion time không phải event time.
3. **Java logging phải đi đúng context.** SLF4J MDC cần được dọn và propagated qua async; OpenTelemetry giúp trace giữa services nhưng sampling/proxy propagation vẫn có giới hạn.
4. **DNS/TCP/TLS/HTTP/gRPC là các tầng khác nhau.** Từng exception/status chỉ thu hẹp giả thuyết; cần source/cause, actual peer, connection events và backend outcomes.
5. **TLS, pooling, HTTP/2, NAT và retries phá tương ứng 1:1.** Không dùng một `tcp.stream` hoặc một TCP ACK để tuyên bố một request đã xử lý xong.
6. **Bằng chứng tối thiểu, bảo mật tối đa.** Trích metadata cần dùng, không thu body/token/private keys hay phát tán raw PCAP/config dumps. Nếu thiếu data, ghi rõ không đủ chắc chắn.

**Kết luận:** Để **liên kết log ứng dụng Java với luồng mạng bằng thời điểm và định danh yêu cầu**, hãy bắt đầu từ **trusted request/trace ID**, dựng **timeline UTC có sai số**, kiểm **outbound attempts và proxy/backend logs**, sau đó map sang **socket/flow tại đúng chặng** bằng metadata TCP/TLS, DNS và NAT có timestamp. Chỉ xác nhận nguyên nhân khi nhiều nguồn chứng cứ và phép kiểm phản chứng phù hợp; **không thay cấu hình mạng hoặc ứng dụng theo phỏng đoán**.











