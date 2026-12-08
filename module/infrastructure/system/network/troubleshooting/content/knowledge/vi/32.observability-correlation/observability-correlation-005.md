# Dùng trace để chọn yêu cầu lỗi rồi kiểm chứng bằng dữ liệu mạng

## 1. Tình huống mở đầu: một yêu cầu HTTP 504 giữa hàng triệu yêu cầu thành công

Ứng dụng `checkout-api` xử lý hàng nghìn yêu cầu mỗi giây. Dashboard báo tỷ lệ HTTP 504 tăng từ 0,1% lên 2,4% trong 15 phút, nhưng `curl /healthz` và `ping` từ laptop người trực đều thành công. Log của một reverse proxy nói “upstream request timeout”; nhóm vận hành muốn tăng tất cả timeout, restart DNS và mở firewall.

Thay vì đổi cấu hình theo phỏng đoán, kỹ sư chọn **một distributed trace của yêu cầu 504**, tái tạo chuỗi gọi, kiểm thời gian ở chặng đáng nghi và lấy **bằng chứng mạng cùng flow, cùng nguồn, cùng khoảng thời gian**.

~~~text
Incident: INC-428, 10:14:30–10:29:30 UTC
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Root span: HTTP POST /checkout, status=504, duration=4.99 s

child: checkout-api -> inventory-api HTTP, 21 ms, success
child: checkout-api -> payment-api HTTP, 4.82 s, timeout
  service instance: checkout-api-7d9, Pod IP: 10.42.7.18
  remote service: payment-api, resolved target: 10.58.3.27:8443
  protocol: HTTP/2 over TLS; connection reused?
  missing: connect, TLS, remote socket tuple, backend receipt

Observed:
  app timeout 4.82 s
  proxy access log has upstream time ~4.80 s
  no decision yet whether network loss or backend stall
~~~

**Trace cho biết yêu cầu nào chậm và span nào có vấn đề; nó không tự chứng minh packet bị mất ở đâu.** Một span có tên `HTTP GET` kéo dài 4,82 giây có thể bao pool wait, DNS, TCP SYN, TLS handshake, proxy queue, server processing, streamed body, retries hoặc application timeout. Cần thêm logs, metrics, socket state, TCP capture và dữ liệu phía đích.

Bài thuộc chương **Liên kết dữ liệu quan sát** của module **NETWORK_TROUBLESHOOTING**. Nội dung rèn quy trình từ triệu chứng/phạm vi đến DNS, IP, routing, TCP, TLS, HTTP, sử dụng trace để chọn **mẫu lỗi có ý nghĩa**, sau đó xác minh bằng network evidence ở đúng ranh giới. Đây là bài học kỹ thuật tự chứa; không mặc định có công cụ APM hay cloud provider cố định.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Chọn trace đại diện cho lỗi theo **status, latency, error type, route, source Pod, availability zone và thời điểm**, tránh cherry-picking.
2. Hiểu **trace ID, span ID, parent/child, links, span attributes, events, status, sampling**, phân biệt thời gian span với thời gian network.
3. Dùng W3C `traceparent` và application request ID để ghép các chặng, nhưng không gán một trace bằng một TCP connection.
4. Từ một span lỗi xác định **service instance, destination IP:port, network namespace, proxy hop, time window và candidate 5-tuple**.
5. Đọc DNS, route, TCP SYN/SYN-ACK/RST/retransmission, TLS, HTTP/2/gRPC, NAT/conntrack, Kubernetes/CNI, proxy và remote backend evidence.
6. Thiết kế **capture có filter/time limit** và đối chứng hai phía để xác nhận loss, delay, no-route, policy deny, reset hay backend chưa phản hồi.
7. Tránh kết luận sai do **sampling bias, clock skew, asynchronous spans, retries, multiplexing, NAT/source port reuse và encryption**.
8. Viết RCA có mức độ tin cậy, kiểm chứng giả thuyết và đề xuất thay đổi hẹp có approval/rollback.

> **An toàn và dữ liệu:** Trace có thể chứa user ID, URL, SQL, IP, baggage, exception text; packet capture/log có thể chứa PII, tokens và authentication material. Chỉ đo trên tài nguyên được cấp quyền, giới hạn thời gian/dung lượng, che dữ liệu trước chia sẻ; không tắt mTLS, không thu private keys, không mở all firewall rules hoặc bật full-body tracing trên production không có approval. Địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` trong ví dụ là dải dành cho tài liệu.

## 2. Distributed trace là gì và không phải là gì?

### 2.1. Trace, span, event, attributes và context

- **Trace:** mô tả một luồng công việc xuyên các bước và dịch vụ, nhận diện bởi `trace_id`.
- **Span:** một operation có `span_id`, thời gian bắt đầu/kết thúc và context; span con thường tham chiếu parent. Không phải mọi hệ có cây hoàn chỉnh; có links và async continuation.
- **Span attributes:** metadata mô tả operation như `service.name`, HTTP method/route, server address/port, peer/service instance, error type.
- **Events:** mốc bên trong span như retry, DNS lookup, exception, connection acquired; chỉ có nếu instrumentation thực sự ghi.
- **Span status:** success/error/unset theo semantic convention/instrumentation; không nhất thiết phản ánh HTTP status code một cách đồng nhất trong mọi SDK.
- **Trace context:** dữ liệu truyền để nối parent/child qua process/network; thường dùng W3C Trace Context.
- **Links:** liên kết quan hệ khác parent/child, hữu ích với queue/batch/fan-in; thứ tự thời gian có thể không tuân theo cây đơn giản.

**Span duration không mặc định là network RTT.** Một HTTP client span 4 giây có thể chiếm 3,5 giây trong client pool và 0,5 giây network + server; một DB span 10 giây có thể chờ lock, không gửi packet nào suốt phần lớn thời gian.

### 2.2. Trace và network evidence trả lời các câu khác nhau

| Tín hiệu | Trả lời tốt nhất | Không tự trả lời |
| --- | --- | --- |
| Distributed trace | Yêu cầu nào lỗi, nhánh nào chiếm latency, đã đi dịch vụ nào | Packet có đi qua firewall nào, có TCP retrans thực không |
| Application log | Exception, request ID, business outcome, pool timeout | SYN-ACK trên đường đã mất ở đâu |
| Metrics | Error/latency rate, saturation, phân bố theo nhóm | Chính xác packet nào thuộc yêu cầu lỗi |
| Proxy/LB access logs | Downstream/upstream outcome, route/cluster, retry | Payload/packet delivery toàn end-to-end |
| OS socket states | SYN-SENT/ESTABLISHED, RTO, retrans và tuple | Client request ID nếu không instrument |
| Packet capture | TCP flags, sequence, ACK, timestamps, ICMP/TLS records ở điểm thu | App nghiệp vụ đã hoàn tất hay không |
| VPC/CNI/flow logs | Flow/policy/route verdict, NAT/source-dest evidence | Có HTTP 200/response body đủ không |
| Server-side trace/log | Server nhận và xử lý operation, backend wait | Những packet không bao giờ đến có thể không được log |

Trace là **bộ chọn mẫu và bản đồ ứng dụng**; packet/flow/logs là **phép kiểm độc lập** để phân biệt lý thuyết.

### 2.3. Mô hình end-to-end hai mặt

~~~mermaid
flowchart LR
  U["User request / Trace root"] --> A["Checkout client span"]
  A --> P["Proxy / ingress span"]
  P --> B["Payment server span"]
  A -. "correlate by instance, time, socket" .-> C["Client TCP capture"]
  C --> N["CNI / NAT / firewall logs"]
  N --> D["Server TCP capture"]
  D -. "match receipt and request ID" .-> B
~~~

Bản đồ trên **không có nghĩa proxy sẽ tự tạo span** hoặc tất cả hops truyền header `traceparent`. Trace thiếu một chặng có thể do instrumentation/sampling, protocol không truyền context, proxy không tạo span, hoặc request không đến; cần xác minh coverage.

## 3. Đặt câu hỏi chính xác trước khi chọn trace

### 3.1. Triệu chứng phải có denominator và phạm vi

Thay vì “payment timeout”, báo:

~~~text
Metric window: 10:14:30–10:29:30 UTC
Eligible requests: 120,000
Error requests: 2,880 (2.40%)
Previous comparable window: 0.10%
Route: POST /checkout
Error types: 504 from gateway; client deadline exceeded
Affected: checkout-api version 2.9, zone-b more than zone-a
Unaffected: GET /catalog; inventory-api calls from same service
~~~

Con số là minh họa. Không dùng sample trace được chọn sẵn để suy **tỷ lệ lỗi** nếu không biết sampling: một trace lỗi không nói 100% requests lỗi, và tỷ lệ traces lỗi không nhất thiết bằng error rate toàn population.

### 3.2. Chọn trace theo câu hỏi cần phân biệt

Có thể lấy nhiều nhóm có kiểm soát:

1. **Error trace:** HTTP 504, gRPC `DEADLINE_EXCEEDED`, exception network, high-latency request.
2. **Slow success trace:** request trên p99 nhưng hoàn tất; giúp so latency pha thay vì chỉ success/error.
3. **Normal control:** cùng route/destination/instance/zone/protocol nhưng nhanh.
4. **Cross-zone/instance contrast:** cùng payload nhưng một Pod/zone hỏng và một khỏe.
5. **Before/after contrast:** cùng service version/source/target trước và sau một rollout/incident window.

Nếu trace chậm chỉ có ở một service instance, nó có thể bị local thread/conntrack/CNI; nếu tất cả zones cùng chậm nhưng backend spans tăng, server bottleneck có khả năng cao hơn. **Chỉ nên so các mẫu tương đương**.

### 3.3. Chọn trace không phải chọn “lâu nhất” vô điều kiện

Một trace p99.999 có thể là cold start, GC pause, client cancellation hoặc sampling outlier, không đại diện cho số đông lỗi. Nên chọn theo **error class, route, source, thời điểm và frequency**, ít nhất một mẫu đối chứng. Ưu tiên trace có đầy đủ context, nhưng ghi rõ **selection bias**: trace có vẻ đầy đủ không nhất thiết là mẫu đại diện.

## 4. Sampling: tại sao không thấy trace không đồng nghĩa không có request?

### 4.1. Các phương thức sampling

- **Head-based sampling:** quyết định sớm từ đầu request/context; có thể bỏ những requests sau này mới fail.
- **Parent-based sampling:** quyết định liên quan parent context; với upstream not sampled, downstream thường không thu full spans theo cấu hình.
- **Tail-based sampling:** quyết định sau khi đủ thông tin về trace/error/latency; tăng khả năng giữ lỗi nhưng có buffer/timeout, resource và trace completeness tradeoffs.
- **Adaptive/probabilistic sampling:** thay tỷ lệ theo traffic/source/route; nếu không biết weights không được dùng sampled traces để tính incidence trực tiếp.
- **Exemplars:** liên kết một metric observation với trace (nếu hệ hỗ trợ), có ích để chọn trace đúng anomaly nhưng không bảo đảm capture toàn bộ errors.

### 4.2. Sampling bias dễ dẫn đến kết luận sai

~~~text
Real traffic: 100,000 requests, 500 errors (0.5%)
Sampling: 1% of normal requests; 100% of error requests retained
Collected traces:
  success sampled ≈ 995
  error sampled = 500
Error fraction among stored traces ≈ 33.4%
~~~

**33,4% không phải tỷ lệ lỗi thực 0,5%.** Vì vậy lấy rate từ request metrics/counts có denominator biết rõ, dùng trace làm evidence ở một flow cụ thể. Tail sampling có thể trễ hoặc bỏ toàn bộ trace nếu collector memory/timeout overload; theo dõi collector drops/ingest latency.

### 4.3. “Span không tồn tại” có nhiều cách giải thích

| Quan sát | Khả năng khác ngoài network drop |
| --- | --- |
| Không có server span | Server không instrument, sampling, propagation failure, server không nhận |
| Child span chưa kết thúc | Request vẫn ongoing, exporter delay, async instrumentation bug |
| Parent kết thúc trước child | Async tasks, clock skew, orphan spans |
| Trace còn thiếu vài hops | Proxy không instrument, exporter dropped, baggage/tracecontext mất |
| Span status unset nhưng HTTP 504 | Instrumentation status không mapping giống kỳ vọng |
| Error trace bị bỏ | Head sampling đã quyết định không sample |

Khi root cause là **missing trace**, cần xác nhận hệ tracing hoạt động, không tự quy firewall chặn. Dùng logs/proxy metrics/packets độc lập.

## 5. Trace ID, span ID và W3C Trace Context

### 5.1. Cấu trúc `traceparent`

Một ví dụ định dạng header:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             ^^ ^------------------------------^ ^--------------^ ^^
             v    trace-id (16 bytes / 32 hex)  parent-id (8 B)  flags
~~~

Trong W3C version `00`, `traceparent` có **version-trace-id-parent-id-trace-flags**. `trace_id` dùng để liên kết cùng trace, `span_id` khác nhau theo operation. **Sampled flag** không bảo đảm tất cả spans được lưu; exporter/drop/sampling còn phụ thuộc các hệ.

`tracestate` có thể chứa vendor-specific state, còn `baggage` có thể truyền key-values ứng dụng qua hop. **Không đưa secrets, tokens, email hoặc dữ liệu nhạy cảm vào baggage/header chỉ để correlation**, vì có thể lan sang hệ bên ngoài.

### 5.2. Trace không bằng TCP connection

Một HTTP/1.1 keep-alive connection có thể phục vụ nhiều request IDs/traces nối tiếp. HTTP/2 multiplex nhiều traces/streams trên cùng socket. gRPC channel sống lâu, streaming một trace có thể sử dụng connection cũ từ hàng giờ trước. Ngược lại một request có thể tạo **nhiều TCP connections** vì retry, redirect, hedging, failover hoặc proxy upstream fan-out.

~~~text
Trace A -> HTTP2 stream #1 ----+
Trace B -> HTTP2 stream #3 ----+--> same TCP 5-tuple
Trace C -> HTTP2 stream #5 ----+

Trace D -> retry attempt #1 via 10.58.3.27:8443
        -> retry attempt #2 via 10.58.3.28:8443
        -> two different TCP sockets and maybe distinct proxy hops
~~~

Do đó **không lọc pcap bằng trace ID** trên encrypted TLS payload rồi mong thấy một TCP flow duy nhất. Ghép qua **instance, request/connection ID, timestamps, actual socket 5-tuple, stream ID, attempt index** và network path nếu có.

### 5.3. Header propagation có thể bị mất

API gateway, service mesh sidecar, proxies và async messaging có thể:
- Không forward `traceparent`/`tracestate` theo cấu hình;
- Tạo trace mới tại trust boundary;
- Gộp nhiều messages hoặc links, không dùng parent/child đơn giản;
- Thay đổi `Host`/`:authority`, downstream/upstream connection ID;
- Dùng B3/vendor headers song song, gây duplicates/mismatched context;
- Chặn/giới hạn baggage để bảo vệ metadata.

**Đừng tùy tiện tin client-supplied trace IDs từ Internet** như định danh đáng tin cho security/rate-limit. Xác minh/normalize tracing context tại gateway và tách authentication context khỏi trace correlation.


## 6. Từ trace lỗi tới nơi cần đo mạng: xác định instance và flow

### 6.1. Chuyển “payment-api chậm” thành mục tiêu đo cụ thể

Một span lỗi có thể có attributes liên quan service/operation, nhưng nhiều trường **không được instrument mặc định**. Đọc thông tin sau và điền UNKNOWN nếu thiếu:

~~~text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id: 00f067aa0ba902b7
span kind: CLIENT
service.name: checkout-api
service.instance.id: checkout-pod-7d9 (if configured)
k8s.namespace.name: shop
k8s.pod.name: checkout-7d9f
k8s.pod.uid: <UID at event time>
host.name / host.id: node-b-14
source Pod IP: 10.42.7.18
server.address: payment-api.shop.svc
server.port: 8443
actual backend IP: 10.58.3.27 (requires verification)
transport: TCP + TLS/HTTP2; connection reused?
start/end: 10:21:31.100–10:21:35.920 UTC
error: deadline/timeout, not yet verified network loss
~~~

`service.name`, `service.instance.id`, `k8s.pod.uid`, `server.address`, `server.port` là ví dụ resource attributes/semantic conventions của OpenTelemetry, **không phải mọi SDK tự cung cấp**. `server.address` thường là logical hostname, không bảo đảm actual socket remote IP. `net.peer.*` hoặc `peer.service` ở schema/SDK khác có thể khác ý nghĩa và version. Đừng tạo metadata từ suy luận rồi trình bày như evidence.

### 6.2. Ưu tiên Pod UID và identity ở thời điểm lỗi

Pod name, Pod IP và endpoint IP có thể đổi sau rollout. Giữ **Pod UID, container ID (nếu biết), node, namespace, deployment version, creation/deletion times, exact UTC window**. Kubernetes Service ClusterIP có thể load balance tới nhiều endpoints; trạng thái EndpointSlice hiện tại không phải ảnh chụp đúng ngày/giờ xảy ra request lỗi.

### 6.3. Logical destination không nhất thiết là actual TCP peer

~~~text
Client trace logical:
  https://payment-api.shop.svc:8443

DNS:
  payment-api.shop.svc -> Service VIP 10.96.13.22

Kubernetes Service datapath:
  10.96.13.22:8443 -> Pod endpoint 10.58.3.27:8443

Mesh/proxy example:
  app -> local intercepted socket
  Envoy opens independent upstream TCP to 10.58.3.27:8443
~~~

Tại mỗi hop có thể thay **source/destination IP:port**, TLS termination, connection ID và network namespace. Nếu lọc chỉ VIP `10.96.13.22` trên node uplink sau DNAT, có thể không thấy gì; không kết luận request bypass vì sai điểm capture. Ngược lại nếu không có proxy thật, không được tự vẽ sidecar vào path chỉ vì cluster có Envoy triển khai ở nơi khác.

### 6.4. Lập bảng định danh cho mỗi ranh giới

| Hop | Định danh và tuple cần giữ | Nguồn kiểm chứng |
| --- | --- | --- |
| Client app | Trace ID, request ID, service/Pod UID, logical URI | App trace/log và runtime |
| Client socket | Netns, local ephemeral IP:port, peer IP:port | Socket events, `ss`, pcap |
| Sidecar/node proxy | Downstream/upstream connection IDs, cluster/host | Proxy telemetry/config và app intercept |
| Node/CNI/NAT | Pre/post NAT source/dest tuple, verdict | Conntrack/flow logs/eBPF telemetry |
| Backend socket | Remote peer source IP:port và server destination IP:port | Server socket/pcap/access logs |
| Backend handler | Server span, request ID, processing stages | Server trace/app logs |

Nếu một hop không có chứng cứ, ghi **UNKNOWN** và đo tiếp. Không thể suy “request có đi qua proxy” chỉ từ sự tồn tại của proxy Pod hoặc service-mesh label.

## 7. Thời gian: tránh biến clock skew thành network latency

### 7.1. Span duration và wall-clock từ hai hosts khác nhau

Distributed spans có timestamps từ nhiều process. Nếu node A nhanh hơn node B 120 ms, server span có thể trông như bắt đầu trước client gửi. **Latency một chiều không tính bằng chênh timestamp hai hosts khi clock accuracy chưa biết**.

- Trong một process, durations thường dựa monotonic time khi implementation hỗ trợ; event timestamps có thể dùng wall-clock.
- Với nhiều hosts, giữ UTC timezone, NTP/chrony quality và known offset khi có.
- Clock step/slew có thể làm log ordering sai; request ID/sequence và span duration per-process giúp đối chiếu.
- Network RTT là round-trip measurement; không suy RTT từ chênh lệch client start và server start không hiệu chỉnh clock.

### 7.2. Cửa sổ capture cần biên an toàn

~~~text
Client span: 10:21:31.100–10:21:35.920 UTC
Clock uncertainty: source ±50 ms, backend ±100 ms

Suggested narrow capture window:
  10:21:30.500–10:21:36.500 UTC
Include prior connection metadata if reused.
~~~

Nếu socket reused từ 10 phút trước, không thấy SYN trong 6 giây là bình thường. Cần nhìn data/ACK và client connection ID của socket hiện có; muốn kiểm handshake phải thu trước khi connection được tạo hoặc làm new-connection test riêng có kiểm soát.

### 7.3. Child spans có thể song song hoặc lệch clock

~~~text
Parent client operation: 5.0 seconds
  pool acquire duration: 0.8 seconds
  TCP connect duration: 0.04 seconds (new socket)
  TLS setup: 0.03 seconds
  server processing span: 3.8 seconds
  response read: 0.3 seconds
~~~

Không cộng mọi child span duration vô điều kiện: chúng có thể **overlap, run concurrently, có missing gaps, retries hoặc clock skew**. Hai downstream spans cùng kéo dài 3 giây nhưng song song có thể chỉ đóng góp hơn 3 giây vào root latency, không phải 6 giây.

### 7.4. Lệnh read-only kiểm context thời gian

~~~bash
# Chỉ quan sát, không đổi đồng hồ hệ thống
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
chronyc tracking   # only when chrony installed/authorized
~~~

`timedatectl` cho biết trạng thái tổng quan, không tự chứng minh precision đến 1 ms. Windows có `w32tm /query /status` (nếu dịch vụ có); không gọi resync hoặc đổi time settings trong bước read-only.

## 8. Bốn chìa khóa ghép trace với network evidence

### 8.1. Định danh, thời gian và 5-tuple

Để ghép tin cậy cần ít nhất:

1. **Request key:** `trace_id`, `span_id`, application `request_id`, gRPC call ID.
2. **Workload key:** service instance, Pod UID/node/container, process, version, proxy identity.
3. **Flow key:** L4 protocol, source IP:port, destination IP:port **tại một capture point cụ thể**, direction và IP family.
4. **Time key:** UTC window, clock quality, capture/log sampling coverage.

Trace ID thường không xuất hiện trong encrypted packets; một HTTP/2 socket chở nhiều traces; source/destination tuple bị NAT/proxy đổi. **Một trong bốn key riêng lẻ không đủ xác nhận end-to-end mapping**.

### 8.2. Bảng đối chiếu nguồn chứng cứ

| Key | Trace | App/proxy logs | Network capture/flow |
| --- | --- | --- | --- |
| Trace ID | Root và child spans | Log correlation nếu propagates | Không hiện trong TLS encrypted payload |
| Request ID | Span attr/event tùy app | Access log, x-request-id nếu dùng | Không nằm trong TCP header |
| Time | Span start/end | Log wall-clock | Pcap timestamps |
| Source | Service resource attributes | Pod UID, connection ID | Local socket/ENI source IP:port |
| Destination | Logical service/route | Upstream cluster/host | Actual dst IP:port |
| Protocol | HTTP/gRPC attrs | TLS/ALPN/HTTP version | TCP/UDP/TLS records |
| Attempts | Retry events/spans nếu instrument | Proxy per-attempt status | Một/nhiều TCP sockets hoặc streams |
| Outcome | Span status, error type | HTTP/gRPC code, exception | SYN loss, RST, retrans, PTB |

Bằng chứng ghép được phải ghi **mức chắc chắn**: VERIFIED khi có connection/request IDs và tuples map đầy đủ; LIKELY khi chỉ dựa time+instance+IP; UNKNOWN khi chưa kiểm coverage.

### 8.3. Metrics chọn cửa sổ, trace chọn mẫu, logs và pcap chứng minh

~~~mermaid
flowchart TD
    A["Metrics: error/latency spike by route, zone"] --> B["Trace: error sample + success control"]
    B --> C["Logs: Pod UID, target, retries, connection ID"]
    C --> D["Socket/CNI/proxy: actual 5-tuple and route"]
    D --> E["Packet/flow capture: SYN, TLS, data, ACK, RST"]
    E --> F["Backend: request receipt and work timeline"]
    F --> G["H1/H2 supported or falsified"]
~~~

Không dùng sampled trace counts để tính error rate khi sampling bias. Metrics request counters cần denominator và labels đúng; proxy logs không có request ID chưa chứng minh request chưa đến.

### 8.4. Negative evidence phải công bố coverage

Một server không có log cho trace lỗi có thể do:
- Không nhận request do network/route/proxy;
- Log disabled/sampled hoặc exporter chậm/drop;
- Trace ID không propagate, proxy đổi request ID;
- Request gửi đến replica khác hoặc đang ở ingress queue;
- Process crash trước khi ghi log;
- Retention/search window sai UTC.

Để kết luận “request không đến server”, phải chứng minh **đúng instance, đúng window, logging capture tất cả eligible requests**, hoặc có network capture ở server ingress xác nhận absence với filter/coverage phù hợp.


## 9. DNS, IP và route: kiểm trước khi nói TCP timeout

### 9.1. Trace logical hostname không cho biết DNS answer thực

Span `server.address=payment-api.shop.svc` chưa chứng minh JVM/runtime đã resolve IP nào, A hay AAAA, TTL/cache và route. App có thể dùng hosts override, split DNS, DNS cache của JVM, HTTP proxy resolving, DNS over HTTPS, service discovery hoặc Kubernetes Service VIP.

~~~bash
# Chỉ đọc trên đúng workload environment, nếu có lệnh và quyền
getent ahosts payment-api.shop.svc
dig payment-api.shop.svc A
dig payment-api.shop.svc AAAA
ip -4 route get 10.58.3.27
ip -6 route show
~~~

`dig` là truy vấn DNS trực tiếp, có thể khác `getent` (NSS)/app resolver. `ip route get` chỉ báo route kernel trong netns hiện tại, không hiển thị đầy đủ cloud SDN routing, CNI eBPF, firewall hoặc proxy interception. **Đáp án DNS đúng ở hiện tại không bác bỏ lỗi DNS tại thời điểm incident** nếu endpoint/TTL/route vừa thay.

### 9.2. Ghi actual destination trong incident window

~~~text
Trace logical hostname/URI:
Client DNS resolver/cache and selected A/AAAA if known:
Selected IP and port per connection attempt:
Kubernetes Service VIP and endpoint IP:
Source netns, PodIP/node IP, egress route:
Proxy configuration and actual upstream peer:
IP family, TCP vs UDP transport:
Time window, TTL, change/audit events:
~~~

Một hostname CDN có nhiều IP; hai trace cùng FQDN có thể chọn targets khác. Nếu chỉ zone-b lỗi, kiểm resolver answers/endpoint placement theo zone, không gộp mọi traffic dưới “DNS bình thường”.

### 9.3. ICMP Echo không là phép thay thế cho HTTPS

Ping có policy/return path/rate limit riêng, không kiểm TCP/8443, TLS SNI/mTLS, HTTP/2 flow control, gRPC deadline hoặc backend transaction. “Ping OK” không phủ định TCP connect/read lỗi, và “ping fail” chưa chứng minh packet loss của TCP. Thử đúng **protocol, source identity, IP family, port và path**.

## 10. TCP packet evidence: SYN, retransmission, ACK và RST

### 10.1. Các mốc TCP cần ghép với span

- Client kernel gửi **SYN cho new connection**, nếu reuse thì không cần SYN mới;
- SYN-ACK tới client và ACK hoàn tất establishment;
- TLS ClientHello/ServerHello nếu encrypted HTTP;
- Request data, ACK progression và TCP retransmissions;
- Server response data, receive window, zero-window hoặc RTO;
- FIN/RST và bên nào phát, idle duration;
- Peer/proxy upstream tuple và NAT translated tuple.

**Một trace là một logical request; packet capture mô tả truyền tải trên connection.** Với HTTP/2 một TCP socket có nhiều streams, loss ở socket không tự gắn với đúng một trace nếu thiếu stream-level instrumentation.

### 10.2. `ss` trong đúng network namespace

~~~bash
# Read-only, tại node/Pod được phép. Lọc đúng target khi có.
ss -tani state syn-sent
ss -tani state established
ss -ti dst 10.58.3.27
ip -4 route get 10.58.3.27
~~~

- `SYN-SENT` kéo dài + retrans gợi ý TCP connect không thành, cần capture/lệnh route.
- `ESTABLISHED` có RTO/retrans tăng gợi ý loss/congestion/return path, **chưa biết hop drop**.
- `ESTABLISHED`, không có retrans đáng kể và backend span chậm: nghi backend processing.
- Không thấy socket ở app có thể do sidecar giữ upstream connection hoặc capture sai netns.
- Không thấy SYN trong cửa sổ trace là bình thường khi connection reused.

### 10.3. Capture TCP có giới hạn và đúng lớp

~~~bash
# Interface eth0 là ví dụ, không giả định mọi Pod/VM có tên này
sudo tcpdump -ni eth0 -tttt -s 160 -c 180 \
  'host 10.58.3.27 and tcp port 8443'

# Khi nghi RST, SYN hoặc ICMP PTB; kiểm filter theo environment
sudo tcpdump -ni eth0 -tttt -s 160 -c 100 \
  '(tcp[tcpflags] & (tcp-rst|tcp-syn) != 0) or icmp or icmp6'
~~~

Giới hạn `-c`/snaplen/time; kiểm pcap drop counters. Nếu Service VIP bị DNAT, proxy dùng loopback/sidecar, nguồn SNAT, IPv6 hay QUIC UDP/443, filter trên có thể **không match flow thực**. `tcpdump -i any` có thể ghi duplicate trên veth/lo/tunnel; host capture có GSO/TSO/GRO tạo super-packets lớn hơn wire MTU.

### 10.4. SYN lặp và không có SYN-ACK

~~~text
10:21:31.200  10.42.7.18:49312 -> 10.58.3.27:8443 SYN
10:21:32.224  10.42.7.18:49312 -> 10.58.3.27:8443 SYN retry
10:21:34.240  10.42.7.18:49312 -> 10.58.3.27:8443 SYN retry
client trace span ends: deadline exceeded
~~~

Ở source, đây là bằng chứng **new TCP connect chưa hoàn tất**. Nếu server capture không thấy SYN trong cùng cửa sổ, packet có thể bị drop trước server; kiểm route/CNI/ACL/NAT và capture coverage. Nếu server thấy SYN và phát SYN-ACK nhưng client không nhận, nghi return route/asymmetry/ACL. Nếu client đã thấy SYN-ACK và gửi ACK, TCP connect đã thành công; chuyển sang TLS/HTTP.

### 10.5. TCP thành công nhưng response chậm

~~~text
Client TCP ESTABLISHED, request data ACKed
Backend server span starts promptly
Server waits SQL lock for 4.5 seconds
No meaningful TCP retransmission
Gateway deadline 5 s -> HTTP 504
~~~

Bằng chứng ủng hộ **server-side wait** hơn packet loss. Nhưng một TCP connection established không chứng minh HTTP response body đã đến client; cần request IDs và server/proxy logs cùng thời điểm.

## 11. TLS, HTTP/2, gRPC và streaming: bằng chứng không nằm hết trong pcap

### 11.1. TLS handshake khác TCP connect và HTTP read

Đường HTTPS thường là:

~~~text
DNS -> new TCP handshake (or reuse)
    -> TLS ClientHello / ServerHello / certificate validation (if new)
    -> HTTP request headers/body
    -> HTTP response headers/body
~~~

Một TLS alert `unknown_ca` hoặc certificate name mismatch là **trust/identity issue**, không tự là TCP packet loss. Nếu ClientHello gửi nhưng ServerHello/certificate flight không đến, kiểm capture hai bên, SNI, ALPN, MTU/PMTUD, proxy/WAF và TLS timeout. Không dùng `curl -k` hay tắt hostname verification để che nguyên nhân.

### 11.2. Encrypted pcap thường không thấy traceparent

W3C `traceparent` là HTTP header (với HTTP/2 là header field), được mã hóa trong TLS/QUIC ở đường truyền. Trong pcap không có key, bạn thường chỉ thấy **TCP/UDP metadata, TLS handshake fields khả dụng, packet lengths/timing**, không trực tiếp đọc HTTP status, stream ID hay trace ID.

Không xuất private keys để giải mã; nếu deep inspection được phép thì dùng bảo mật/retention phù hợp. App/sidecar/proxy trace và logs là cách an toàn hơn để nối request ID với encrypted flow.

### 11.3. HTTP/2 multiplexing khiến 5-tuple không đủ

~~~text
TCP 10.42.7.18:49312 -> 10.58.3.27:8443
   HTTP2 stream 3 : trace A, GET /healthz, success
   HTTP2 stream 5 : trace B, POST /pay, deadline
   HTTP2 stream 7 : trace C, GET /config, success
~~~

TCP retransmission trên connection có thể ảnh hưởng nhiều streams; muốn biết stream B hỏng do **backend processing, HTTP/2 flow control hoặc network**, cần per-stream timings/window/server spans và connection events. Nếu proxy kết thúc HTTP/2 ở upstream rồi mở TCP khác, chia request correlation thành hai chặng riêng.

### 11.4. gRPC deadline không chứng minh network timeout

`DEADLINE_EXCEEDED` có thể xảy ra:
- Trước khi RPC ra network vì wait-for-ready, resolver, channel queuing;
- Sau khi gửi nhưng server chậm/DB wait;
- Proxy timeout/cancel;
- Flow-control/backpressure;
- TCP/QUIC packet loss hoặc path MTU;
- Application CPU/GC pause.

Ghi channel target, pick/subchannel, stream creation, request/response bytes, server trace, proxy upstream timings và deadline. Một reused gRPC channel có thể không tạo TCP SYN suốt hàng giờ.

### 11.5. HTTP success code chưa chứng minh body tới client đủ

Proxy có thể log status 200 khi headers được gửi, nhưng body 200 MB bị stall hoặc client cancel; server có thể ghi “request complete” khi client không nhận đủ bytes. Đo **response body received bytes, stream closed, TCP ACK progression, gRPC trailers/status và client completion**. Trace span có thể kết thúc tại response headers tùy instrumentation, không phải lúc body consumed.

### 11.6. QUIC/HTTP3 và UDP dùng đường quan sát khác

Nếu traffic thực dùng **HTTP/3 over QUIC UDP/443**, không tìm TCP SYN hoặc TCP retrans rồi bảo path bypass. Theo dõi QUIC connection IDs (có giới hạn/migration), UDP 5-tuple, loss recovery/PMTU probing, NAT rebinding, qlog nếu được bật và đủ quyền. **Connection ID có thể đổi và không được dùng như định danh bất biến duy nhất**; IP:port có thể migrate. Chọn protocol thực bằng ALPN/browser/SDK telemetry, không suy từ URL `https://`.

## 12. Proxy, load balancer, NAT và mesh: một trace qua nhiều flows

### 12.1. Full proxy tạo connection riêng

~~~mermaid
flowchart LR
    A["Java app<br/>client trace"] --> P["Envoy sidecar<br/>downstream socket"]
    P --> G["Ingress/LB<br/>upstream/downstream"]
    G --> B["Backend Pod<br/>server trace"]
    A -. "app network evidence" .-> C["Pod TCP pcap"]
    P -. "proxy metrics" .-> D["Proxy upstream connection IDs"]
    G -. "NAT/flow logs" .-> F["Translated 5-tuples"]
~~~

Tại proxy L7, request và trace context có thể được forward, nhưng **TCP source port và sequence numbers sẽ đổi**. Không ghép outer TCP sequence trước/sau proxy như cùng một connection. Phải nối **request ID/trace ID + proxy downstream→upstream mapping, target host, timestamps, retries**.

### 12.2. NAT thay source IP/port, không nhất thiết tạo trace span

~~~text
Before node SNAT:
  10.42.7.18:49312 -> 10.58.3.27:8443 TCP

After node SNAT in a hypothetical setup:
  10.30.0.12:52114 -> 10.58.3.27:8443 TCP

After public SNAT (if traversing cloud NAT):
  198.51.100.12:40107 -> 203.0.113.40:8443 TCP
~~~

Đây là **minh họa nhiều tầng SNAT**, không phải mặc định mọi Pod-to-Pod flow qua NAT public. Với traffic nội bộ cluster, có thể chỉ CNI DNAT/masquerade hoặc direct routing. Đọc source socket/conntrack, cloud flow logs và remote observed source để xác nhận **actual path**. NAT mappings có TTL và port reuse; 5-tuple giống về sau có thể thuộc **connection khác** ở thời điểm khác.

### 12.3. Request proxy log phải chứa đủ chiều

Một log hữu ích có thể gồm:

~~~text
UTC timestamp:
downstream remote/local address:
request-id / traceparent if allowed:
method, path template, host/:authority, protocol:
selected upstream cluster and host:
upstream local/remote address and connection ID:
attempt count / retry reason:
downstream response code:
upstream response code, connect time, request duration:
response bytes sent and reset flags:
~~~

Không phải mọi Envoy/nginx/HAProxy triển khai có toàn bộ fields; phải xem **log format thực**. Access logs chỉ ghi khi request kết thúc có thể vắng đối với operation chưa finish hoặc dropped trước L7. **Không bật full headers/body** hoặc thêm traceparent vào public logs khi chưa đánh giá dữ liệu.

### 12.4. “No healthy upstream” khác “TCP SYN mất”

Nếu proxy trả 503 ngay với flag no healthy upstream/cluster không có endpoints, Java client có thể nhận HTTP 503 mà **không hề mở TCP connect tới backend** cho request đó. Trace span có thể fail tại client request, server span vắng. Phải kiểm proxy route/cluster/endpoints và load balancing config; chạy tcpdump tìm SYN ở server rồi suy firewall drop là sai.

### 12.5. Reused upstream connection và retries

Một proxy có thể retry HTTP request trên upstream khác mà không đổi downstream TCP. Trace có thể chỉ có một client span dù upstream attempts là 2–3. Nếu backend 1 trả 503 và backend 2 hoàn tất 200, application thấy 200; muốn chẩn đoán intermittent backend lỗi phải xem **per-attempt proxy logs**, không dùng final client outcome làm đại diện mọi hops.

## 13. Kubernetes/CNI: chọn đúng vị trí capture của yêu cầu lỗi

### 13.1. Phân biệt Pod IP, Service VIP, node, endpoint

~~~bash
# Read-only, cần kube context/namespace đúng
kubectl config current-context
kubectl get pod -n shop checkout-7d9f -o wide --show-labels
kubectl get pod -n shop payment-5c4a -o wide --show-labels
kubectl get service -n shop payment-api -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payment-api -o wide
~~~

Một Service có nhiều EndpointSlices, ports và readiness/terminating conditions; proxy có thể route đến subset khác. `kubectl get` là snapshot **hiện tại**, không cho biết endpoint selection của trace 20 phút trước nếu rollout đã thay đổi. Thu rollout/audit timestamps bằng nguồn có quyền.

### 13.2. CNI eBPF, NetworkPolicy và service mesh

Kubernetes NetworkPolicy/CNI có thể drop L3/L4 trước khi sidecar/waypoint L7 log được. Một proxy pod có thể hiện diện nhưng **flow cụ thể không được intercept** do protocol/port/exclusion/ambient enrollment. Với service mesh, cần xác định source outbound, node tunnel, waypoint L7 và destination inbound **từng chặng**.

Nếu CNI flow verdict **DENY**, đó là bằng chứng policy tại hook. Nếu proxy thiếu access log, có thể request bị drop trước proxy hoặc logging disabled/sampling; **không lấy absence của L7 log làm chứng cứ tuyệt đối**. Xem effective policy, CNI flow logs, proxy downstream receive và backend server trace.

### 13.3. Debug container có thể thay source identity

Nếu application container không có `ss`/`tcpdump`, dùng approved ephemeral/debug container hoặc process/host telemetry theo chính sách. Tuy nhiên **diagnostic Pod khác** có source IP, service account, NetworkPolicy/mesh identity, DNS và route khác; một test thành công từ Pod debug không chứng minh original source khỏe. Ghi tất cả khác biệt của context.

### 13.4. Định vị bằng flow verdict thay vì nhảy đến thay policy

~~~text
Trace client: payment span fails, no server span
Pod app socket: SYN to Service VIP
CNI: source workload identity -> destination endpoint:8443, DROPPED
Proxy upstream: no record for request
Server pcap: no SYN
~~~

Nếu mọi field cùng request/time/identity, nguyên nhân mạnh là **CNI/NetworkPolicy drop**, không phải HTTP2 server latency. Nhưng vẫn cần xác minh CNI verdict semantics, hook order, alternate route/flow và log coverage trước khi sửa rule hẹp có approval.


## 14. Flow logs, firewall counters và NAT: bằng chứng của hop, không phải application success

### 14.1. Flow log `ACCEPT` không chứng minh HTTP 200

Cloud VPC/VNet flow logs, firewall flow records và CNI eBPF observability thường ghi **flow direction, source/dest, protocol/ports, action, time window**. Nhưng chúng có thể aggregate/sampling theo period, có gaps và không ghi payload hoặc request ID.

| Thông tin trong flow log | Kết luận có cơ sở | Không được tự kết luận |
| --- | --- | --- |
| `ACCEPT` tại source ENI | Flow không bị policy đó reject tại điểm ghi | Remote server đã nhận SYN hoặc HTTP |
| `DENY/REJECT` tại CNI hook | Policy chặn flow theo identity/tuple tại hook | Ứng dụng chắc chắn có trace server span |
| NAT connection/mapping record | Có translated tuple hoặc state theo semantics sản phẩm | TCP/HTTP request hoàn tất |
| No record ở NAT gateway | Có thể traffic bypass hoặc log missing | Gateway drop chắc chắn |
| SYN ở backend ingress | Packet đến điểm capture | Handler đã nhận/trace context propagated |
| HTTP 504 ở gateway | Gateway trả timeout response | Underlay loss chắc chắn |
| TCP RST từ address gateway | RST nhìn thấy từ nguồn ở điểm capture | Thiết bị/logic thực phát phải là gateway nếu có NAT/proxy |

Một `ACCEPT` ở nguồn có thể cùng tồn tại với NAT port allocation failure downstream. Một `DENY` ở CNI có thể ngăn SYN đến proxy/backend, khiến traces phía server vắng **đúng như thiết kế policy**.

### 14.2. Phải map original và translated tuples

Ví dụ mạng lai dùng outbound SNAT:

~~~text
Original, at Pod before SNAT:
  10.42.7.18:50214 -> 203.0.113.40:443 TCP

At node after SNAT:
  10.30.0.12:58022 -> 203.0.113.40:443 TCP

At remote after public NAT:
  198.51.100.12:41005 -> 203.0.113.40:443 TCP
~~~

Ba tuples trên **chỉ tương ứng cùng một flow nếu mapping state/connection IDs/timing khẳng định**. Cùng public IP có thể phục vụ hàng nghìn Pods; không gán trace A với translated port 41005 chỉ từ request time gần nhau. Với NAT port reuse, cần connection lifetime và protocol/destination để tránh false match.

### 14.3. Timestamp aggregation và rate delta

~~~text
App errors:
  10:21:30.100–10:21:31.100 (1-second buckets)
VPC flow logs:
  10:21:00–10:22:00 (aggregated 60-second interval)
Firewall counters:
  sampled at 10:20 and 10:25
Trace:
  10:21:31.100–10:21:35.920
~~~

Không so các buckets như thể cùng độ phân giải. Với cumulative counter \(C(t)\), chỉ lấy delta trên window:

\[
\Delta C=C(t_2)-C(t_1)
\]

Nếu counter reset/restart hoặc overflow, negative delta không phải “drops âm”; cần audit state. Cloud log timestamps có thể là **flow start/end/aggregation interval/ingest time**, khác event capture time. Đọc schema cụ thể trước khi ghép.

### 14.4. Một NAT/firewall không có trace cũng là hop

NAT gateway thường không propagate `traceparent` hay tự tạo application span. Trace có thể đi xuyên NAT về mặt logical HTTP request nhưng **trace tree không biểu diễn NAT**. Đo hop này bằng resource ID, route, original/translated tuple, allocation failures, state/idle timeouts, flow logs và các capture points. Không coi thiếu NAT span là lỗi telemetry.

## 15. Playbook trace-first cho một incident nhiều tầng

~~~mermaid
flowchart TD
    A["Alert: error/latency rate increases"] --> B["Fix scope and denominator"]
    B --> C["Pick failing trace and matched success control"]
    C --> D["Inspect critical path, stage events, retries, missing spans"]
    D --> E["Map exact Pod UID, source/target and time"]
    E --> F["Determine real path: DNS, VIP, proxy, CNI, NAT"]
    F --> G{"Did caller obtain a socket/connection?"}
    G -->|Unknown| H["Client pool/connection events and thread stack"]
    G -->|Yes or no, measured| I["Targeted socket/CNI/proxy flow evidence"]
    H --> I
    I --> J{"SYN/TLS/HTTP data reached next boundary?"}
    J -->|No| K["Capture upstream/downstream, policy, route, PTB"]
    J -->|Yes| L["Backend request and processing/response bytes"]
    K --> M["Hypotheses with falsification tests"]
    L --> M
    M --> N["Approved minimal change and same-path retest"]
~~~

### Bước 1 — Định lượng triệu chứng và blast radius

Ghi status/errors, eligible request count, p50/p95/p99, route, zone, version, source IP/Pod UID, user-visible symptom, time window và recent changes. Nếu 5% `payment-api` calls lỗi ở zone-b nhưng 0,1% ở zone-a, bắt đầu từ **một source zone-b lỗi** và một control tương đương zone-a, không capture cả cluster.

### Bước 2 — Chọn trace lỗi và trace đối chứng có kiểm soát

Chọn ít nhất một trace error status 504/`DEADLINE_EXCEEDED`/connect timeout; một trace success cùng method/route/payload, source service/version, target IP/protocol và comparable load. Tránh so một failed 20 MB upload với successful `/healthz` 1 KB.

### Bước 3 — Vẽ critical path trong trace

Xem root span, child spans/links, các nhánh song song, stages có events, retries, cancellations, pool wait, DNS/connect/TLS và first response bytes. Nếu một span 4,8 s nhưng không có network sub-events, kết luận **“unknown inside client span”**, không gán nó là TCP RTT.

### Bước 4 — Tìm instance/process và remote endpoint thực

Từ trace resource attributes, logs và Kubernetes/cloud metadata xác định **source Pod UID/node/container**, connection reuse, client library, logical hostname, actual resolved IP, target port, proxy/sidecar/ingress path, backend Pod UID và route per direction. Một Service name có nhiều endpoints; phải cố định instance của failed trace.

### Bước 5 — Xác nhận propagation và coverage

Xác minh tracecontext được forward qua các hop, sampling policies, exporter queues/drop counts và server logging. Một child span không có có thể do **sampling**, không có nghĩa request chưa đến. Nếu thiếu coverage, ưu tiên proxy access log/flow metrics/capture có quyền thay vì tuyên bố packet loss.

### Bước 6 — Thu application và proxy logs cùng time window

Dựa trace ID/request ID ghép source app error, pool acquire timing, connect/read timeout, Envoy/nginx upstream cluster/host, retries và backend request logs. Nếu có HTTP 503/504 từ gateway, xem **upstream failure reason** và thời gian gửi response, không coi status duy nhất là network verdict.

### Bước 7 — Kiểm socket/tunnel tại đúng nơi

Dùng `ss`, route/NAT/CNI telemetry, socket local/destination 5-tuple; nếu connect stage fail, tìm SYN-SENT, SYN-ACK/RST; nếu read stage fail, tìm request data ACK/response bytes/retrans/window. Với HTTP2/gRPC reuse, lấy stream/channel ID nếu có, **không chờ SYN trong trace window**.

### Bước 8 — Capture ở tối thiểu hai ranh giới cần phân biệt

Chọn **source** và **next boundary** như proxy upstream hoặc server ingress; nếu packet mất giữa, đặt thêm CNI/firewall/NAT flow logs. Tối ưu BPF filter theo protocol/port/destination, cap thời gian/size, kiểm clock/capture drops, giữ outer/inner tuple. **Không bắt toàn bộ traffic production chỉ để tìm một request**.

### Bước 9 — Đặt giả thuyết có phép kiểm bác bỏ

Ví dụ:

~~~text
H1: CNI egress policy drops payment-api TCP/8443 in zone-b.
Predicted:
  source Pod sends SYN
  CNI deny verdict matches source UID/dest/port/time
  backend ingress no SYN despite adequate capture coverage
  source in zone-a with allowed policy succeeds
Falsify:
  failing flow reaches backend TCP ingress and gets SYN-ACK;
  or CNI action verified ACCEPT and drops are elsewhere.

H2: Payment backend SQL lock causes gateway 504.
Predicted:
  TCP/TLS established, request reaches server handler
  server trace/log shows SQL lock wait ~4.5 s
  no relevant TCP retransmission spike
  gateway times out after configured deadline
Falsify:
  backend never receives request with verified coverage;
  or source SYN is dropped before backend in failing flow.
~~~

Không đòi một phép thử có tính xâm lấn; **đọc logs và capture trước**, thay config chỉ theo incident/change policy.

### Bước 10 — Chốt ranh giới và báo kết luận theo mức chắc chắn

Báo **last confirmed successful boundary**, **first failing/unknown boundary**, causal evidence và alternative hypotheses. Nếu trace được sample và backend logs thiếu, có thể kết luận LIKELY, chưa VERIFIED. Nếu cả hai phía capture cho thấy server đã phát packet nhưng client không nhận với clocks/tuples đúng, loss giữa capture points có chứng cứ mạnh hơn.

### Bước 11 — Chọn remediation hẹp có rollback

Chỉ thay CNI policy, proxy timeout, route, server query, pool concurrency hoặc NIC/MTU/PMTUD khi đã khoanh lỗi. Định nghĩa owner/approval, change object, canary source/zone, expected effect, abort thresholds, rollback và các dịch vụ dùng chung hạ tầng.

### Bước 12 — Đo lại cùng request class và coverage

So trước–sau cùng source identity/zone, route, destination IP/protocol, payload, load và sample count. Theo dõi user error rate, request latency, proxy upstream/connect errors, TCP retrans/packet drops, backend duration và collector sampling. Một `curl` HTTP 200 sau restart không phải RCA cho intermittent traffic.

## 16. Phép tìm trace lỗi và metadata: mẫu truy vấn có điều kiện

### 16.1. Mẫu pseudo-query trong hệ tracing

Mỗi backend (Jaeger, Tempo/Grafana, OpenSearch, vendor APM) có **ngôn ngữ và hỗ trợ query khác nhau**. Đừng copy ví dụ pseudo-query như cú pháp chuẩn của mọi hệ:

~~~text
Conceptual search filter:
  service.name = checkout-api
  span.kind = CLIENT
  http.route = POST /checkout
  error/status = error or http.response.status_code >= 500
  timestamp within 10:14:30–10:29:30 UTC
  resource.zone = zone-b

Sort / sample:
  high latency errors and normal success controls
  preserve trace ID, span ID, timestamps, Pod UID, destination
~~~

Trong OpenTelemetry semantic conventions, HTTP attributes và status semantics có thể thay theo **instrumentation/schema version**; `http.route` là route template ở server span trong nhiều SDK, không chắc có ở client span. `http.response.status_code` có thể hiện theo convention mới; hệ cũ dùng `http.status_code`. Kiểm attributes thật bằng cách xem một trace trước khi viết filter.

### 16.2. Metrics exemplars giúp chọn trace nhưng không đảm bảo phổ đại diện

Một latency histogram với exemplar có thể link tới trace của observation p99, rất hữu ích để nhảy từ **metric spike** vào **request cụ thể**. Tuy nhiên:
- Exemplar không bảo đảm sampled trace còn tồn tại trong backend/retention;
- Tail sampling có thể ưu tiên errors, gây selection bias;
- Exemplar có thể đại diện một measurement trong bucket, không phải “trace duy nhất gây spike”;
- Không nên dùng trace exemplar làm denominator của SLO.

### 16.3. SQL/pseudocode ghép logs theo trace ID

~~~sql
-- Pseudocode: adapt field names to actual log storage/schema
SELECT
    ts_utc,
    service_name,
    instance_id,
    trace_id,
    span_id,
    request_id,
    peer_ip,
    peer_port,
    error_class,
    message
FROM app_logs
WHERE trace_id = '4bf92f3577b34da6a3ce929d0e0e4736'
  AND ts_utc >= '2026-12-08T10:21:30Z'
  AND ts_utc <  '2026-12-08T10:21:37Z'
ORDER BY ts_utc;
~~~

Query mang tính **minh họa**, không khẳng định có bảng `app_logs` hoặc các cột đó. **Không ghi nguyên HTTP headers, tokens hay SQL parameters** chỉ để tăng correlation.

### 16.4. Khi trace không có peer IP: ứng dụng phải instrument điểm nào?

Có thể bổ sung event vào **connection acquired/new connect** của client SDK, gắn actual remote address/connection ID, client pool name và route key với span/request context, nếu instrumentation hỗ trợ và xét cardinality/privacy. Với OkHttp có EventListener, Reactor Netty có connection/pool metrics, Java HTTP clients và gRPC có instrumentation riêng; không có một hook chung cho mọi runtime. Nếu proxy dùng TLS upstream riêng, cần **proxy access log tương ứng** thay vì tự đo peer từ app socket rồi mặc định đó là backend.

## 17. Chọn phương pháp kiểm chứng theo ba loại nghi vấn

### 17.1. Khi nghi **DNS/route/connect**

~~~text
Trace: client span timeout, no server span
Evidence desired:
  app resolver selected actual IP? source route?
  client pool wait or TCP connect?
  SYN and SYN-ACK at source and destination?
  CNI/firewall verdict or cloud flow record?
  proxy upstream connect error?
Next test:
  same Pod identity, same dest IP:port, bounded TCP attempt
~~~

Nếu chưa lấy được connection từ HTTP/JDBC pool, không có TCP SYN cho yêu cầu ấy **không phải route drop**. Cần chứng minh caller đã thực hiện connect stage trước.

### 17.2. Khi nghi **TLS/proxy/MTU**

~~~text
Trace: client span lasts, server span missing
Source TCP: SYN handshake completes
TLS: ClientHello seen, ServerHello/alert missing or fragmented
Proxy: handshake error, SNI or certificate mismatch?
Path: ICMP PTB/Fragmentation Needed, retransmissions?
Next test:
  verify TLS chain/SNI/ALPN and packet-size dependent failure
~~~

Một explicit TLS certificate verify failure khác silent MTU black hole; nếu certificate validation error đã rõ, không đổi MSS/route để sửa trust. Nếu chỉ large TLS flight fail, capture **hai phía** và xem ICMP PTB; không tắt TLS.

### 17.3. Khi nghi **HTTP/server/read/queue**

~~~text
Trace: client payment span ~5 s, timeout
TCP: connection ESTABLISHED; request bytes ACKed
Server: request ID found, processing starts
Backend: SQL lock/CPU/proxy queue ~4.7 s
Network: no significant retransmission or reset
Next test:
  compare server wait timeline with proxy/client deadline
~~~

Bằng chứng ủng hộ backend processing; sửa SQL/transaction/queue/backpressure hợp lý hơn tăng firewall allowance. Nếu server phát response data nhưng client không ACK/retrans nhiều, chuyển sang **return path** thay vì chỉ backend queue.

### 17.4. Ma trận bằng chứng và điều kiện chưa đủ

| Giả thuyết | Evidence hỗ trợ | Chưa đủ một mình | Phép bác bỏ |
| --- | --- | --- | --- |
| DNS lookup sai | Actual client resolver trả IP sai, trace target mismatch | `dig` từ máy khác | Actual client chọn đúng IP và gọi thành công cùng path |
| TCP SYN bị chặn | Source SYN, CNI DENY hoặc server không nhận với coverage | Server span vắng | Backend nhận SYN/SYN-ACK đầy đủ |
| TCP return path hỏng | Backend phát SYN-ACK/data, client không nhận | Một bên capture | Cặp capture chứng minh client nhận đủ |
| TLS trust failure | TLS alert/cert verify error, SNI mismatch | Client span chậm | Valid handshake complete then HTTP begins |
| Proxy upstream route lỗi | Proxy 503/no healthy upstream, selected cluster empty | HTTP 503 ở client | Proxy sends request to healthy endpoint, server handles it |
| Backend SQL lock | Server trace/query wait và TCP healthy | Span duration dài | Server không nhận request hoặc query nhanh |
| NAT/conntrack exhaustion | Flow allocation failures/insert_failed cùng time/tuple | Một packet drop counter tổng | Failed request đã có healthy NAT mapping và response |
| Sampling thiếu server span | Collector drops/propagation/log mismatch | Server span vắng | Verified full trace coverage và packet never reaches server |

Các phép bác bỏ yêu cầu data **cùng source/destination/time** và coverage đủ. Thiếu telemetry nên ghi UNKNOWN; không biến “không quan sát” thành “không xảy ra”.


## 18. Mười ca chẩn đoán trace-first có bằng chứng phản biện

### Ca A — Không có server span, nhưng request đã tới server

**Triệu chứng:** trace của HTTP 500 từ client chỉ có span outbound `payment-api` kéo dài 850 ms; không thấy server span. Người trực kết luận network/firewall đã chặn request trước backend.

**Bằng chứng:** server access log có `request_id=req-717` và HTTP 500 do validation bug. Server trace instrumentation đang dùng sampling 1%, client error spans được tail-sample giữ 100%; proxy downstream/upstream logs xác nhận request tới backend cùng UTC window. Server không ghi span cho request ấy vì sampling/collector dropped.

**Kết luận:** **thiếu server span là vấn đề coverage**, không phải chứng cứ packet loss. Phân loại incident thành application 500 và tracing completeness; sửa validation logic theo owner, cân nhắc sampling/propagation nhất quán. **Bác bỏ network drop** bằng backend request log/capture cùng request ID/connection mapping.

### Ca B — CNI NetworkPolicy chặn SYN sau rollout ở một namespace

**Triệu chứng:** lỗi `POST /checkout` chỉ xảy ra ở Pods mới trong namespace `shop-v2`, client span hết `connect timeout`, không có server span.

**Bằng chứng:** failed trace map tới source Pod UID và IP `10.42.7.18`; DNS chọn `10.58.3.27:8443`, app socket SYN-SENT. CNI flow verdict ở node nguồn ghi **DENY** với đúng workload identity, dest PodIP:8443/TCP, thời điểm; server ingress capture không có SYN, nhưng capture ở source thấy SYN attempt. Pods phiên bản cũ ở namespace `shop` có allow policy và control trace success.

**Kết luận:** **L3/L4 policy drop** có bằng chứng mạnh ở CNI hook; sửa rule theo source identity/destination/port đã phê duyệt, không tăng HTTP read timeout. **Điểm cần tránh:** nếu CNI verdict chỉ thuộc một flow khác cùng IP/time, chưa được gán cho trace.

### Ca C — DNS cache cũ chọn endpoint bị thu hồi

**Triệu chứng:** phần lớn requests ổn, nhưng một JVM instance tạo connect timeouts đến backend sau rolling deploy. Traces của instance lỗi đều có một target hostname giống instances khỏe.

**Bằng chứng:** JVM/client socket events cho biết IP đã chọn **`10.58.3.19`** trong khi current EndpointSlice không còn endpoint ấy; service discovery/DNS TTL/cache behavior không đồng bộ. Source SYN tới `10.58.3.19:8443` không có SYN-ACK; các instances khỏe chọn `10.58.3.27`. Shell `dig` từ laptop trả IP mới nhưng không phủ định JVM cache cũ.

**Kết luận:** phân loại **stale resolution/discovery hoặc stale connection target** (cần xác minh JVM resolver/service discovery), không mặc định routing lỗi toàn cluster. Kiểm app-specific DNS cache, TTL, endpoint updates và connection reuse; canary sửa lifecycle theo approval. **Bác bỏ:** JVM failed flow đã thực sự chọn IP mới; khi ấy cần xét route/policy/backend.

### Ca D — Reverse path mất SYN-ACK, không phải server “không phản hồi”

**Triệu chứng:** client span báo TCP connect timeout; backend server không tạo HTTP span.

**Bằng chứng:** source pcap có SYN retrans. Server ingress pcap nhìn thấy SYN cùng candidate tuple, server kernel phát SYN-ACK, nhưng source không nhận SYN-ACK. Cloud stateless ACL/route logs của return path có DENY/next hop lệch sau thay đổi subnet route; hai capture points có clocks đủ kiểm và path mapping rõ.

**Kết luận:** vấn đề ở **đường trả SYN-ACK**, không phải “backend không xử lý HTTP” vì HTTP chưa bắt đầu. Sửa đúng reverse route/ACL theo approval; không tăng application pool. **Hạn chế:** nếu NAT/proxy thay tuple, cần mapping state; không ghép chỉ theo sequence/timestamp gần nhau.

### Ca E — TLS SNI/certificate mismatch bị gọi nhầm network outage

**Triệu chứng:** Java client `payment` có `SSLHandshakeException`; trace client error nhưng TCP connect duration rất ngắn. Kỹ sư định bật port 443 ở firewall.

**Bằng chứng:** source capture cho thấy TCP handshake hoàn tất và TLS alert; client log nêu certificate name mismatch, SNI gửi cho `api-old.example.test` nhưng endpoint hiện có certificate cho `api-new.example.test`. Server logs xác nhận lựa chọn virtual host tương ứng SNI; không có TCP retrans spike.

**Kết luận:** **TLS name/trust configuration**, không phải chặn TCP. Sửa endpoint/SNI/certificate mapping với security approval; **không tắt hostname verification**. **Bác bỏ:** TLS handshake verified và application request đã gửi, khi đó phải điều tra HTTP layer.

### Ca F — HTTP/2 stream lỗi trên connection chung vẫn có các stream thành công

**Triệu chứng:** một trace gRPC `GetBalance` trả `DEADLINE_EXCEEDED` sau 3 s, hai traces `GetConfig` và `CheckHealth` cùng thời điểm thành công.

**Bằng chứng:** cả ba streams dùng chung TCP/TLS connection `10.42.7.18:50214→10.58.3.27:8443`, không có new SYN. TCP retrans thấp. Server trace `GetBalance` nhận request, chờ DB lock 4 s, trong khi hai handlers kia hoàn tất 30 ms. Proxy stream timing không cho thấy connection-level packet loss.

**Kết luận:** **RPC/server-processing timeout của stream cụ thể**, không là TCP connect outage. Kiểm DB lock/query và gRPC deadline; không thêm SNAT ports hay tăng HTTP2 connections vô điều kiện. **Bác bỏ:** nếu tất cả streams cùng stall với TCP RTO spike, xem network connection-level issue.

### Ca G — Retry storm làm tăng NAT/conntrack pressure, final span che attempts

**Triệu chứng:** `payment-api` error rate tăng khi downstream SaaS không ổn định; client trace tổng chỉ hiện một HTTP 504 sau 5 s. Proxy logs ghi ba upstream attempts.

**Bằng chứng:** attempts #1–#3 tạo nhiều TCP flows tới cùng `203.0.113.40:443`. Node conntrack insertion failures và cloud NAT allocation errors tăng đồng thời new connection attempts/s. Một phần requests đến remote có HTTP 429, phần còn lại không hoàn thành TCP. Client-side retry policy không có jitter làm nhiều Pods dồn attempts.

**Kết luận:** có thể **nhiều bottlenecks đồng thời**: SaaS throttle + NAT/conntrack pressure gây amplification. Điều tra từng attempt và resource first-failure; không dùng một final trace span kết luận duy nhất remote 504. Mitigation ưu tiên retry budget/backoff/concurrency có kiểm soát và sizing NAT/conntrack khi quota verified.

### Ca H — HTTP 200 headers nhưng body streaming bị cắt

**Triệu chứng:** client tải 500 MB qua API, trace server span status OK, gateway access log HTTP 200, nhưng client báo body truncated/timeout.

**Bằng chứng:** server phát response headers và body chunks; gateway gửi 200, client nhận 120 MB rồi TCP receive window/cancellation events. Một upstream proxy reset stream khi body idle timeout, client read gap lớn; packet capture một phía thấy RST nhưng chưa xác minh RST origin. Backend span kết thúc khi enqueue body, không đợi client consume toàn bộ.

**Kết luận:** **stream completion/response body path** cần được chẩn đoán riêng; HTTP 200/server span OK không chứng minh client nhận đủ. Kiểm proxy per-stream reset/timeouts, received bytes, TCP two-sided capture và read consumer backpressure. Không sửa DNS khi body đã truyền phần lớn.

### Ca I — PMTUD black hole chỉ ở đường VPN cho payload lớn

**Triệu chứng:** trace `POST /upload` lỗi từ on-prem qua IPsec, small requests cùng host trả 200. Một nhân viên thấy server span vắng và nói “firewall không cho route”.

**Bằng chứng:** TCP handshake, TLS ClientHello và small HTTP headers đi qua; các data segments lớn bị retransmit liên tục. Outer ESP/NAT-T packets vượt underlay PMTU; ICMPv4 Fragmentation Needed/PTB bị drop ở gateway firewall. Remote ingress không thấy các data packets lớn; MTU-size threshold tái hiện trên đúng tunnel/chiều.

**Kết luận:** **PMTUD black hole** với chứng cứ per-size/per-boundary, không phải no-route hay server refusing requests. Chỉ sửa PTB allowance/inner MTU/MSS tại đúng tunnel sau approval, kiểm cả TCP/UDP/IPv6 liên quan và transfer data lớn trước–sau.

### Ca J — Clock skew khiến trace trông như backend xử lý trước client gửi

**Triệu chứng:** client span bắt đầu 10:21:31.100 UTC, backend server span bắt đầu 10:21:30.990 UTC; dashboard gợi ý “negative network latency”. Người trực cho rằng trace IDs bị nhầm.

**Bằng chứng:** `chronyc tracking` trên backend có wall-clock offset khoảng -150 ms so với nguồn tin cậy trong cửa sổ đó; request ID/HTTP headers và proxy connection maps match, server nhận request sau client gửi trong capture order. Per-process server handler duration 75 ms, network RTT khoảng vài ms; chỉ cross-host wall-clock thứ tự bị lệch.

**Kết luận:** **clock skew/telemetry timestamp mismatch**, không phải packet đi ngược thời gian. Sửa time sync theo owner, ghi offset/uncertainty và không lấy cross-host start-time delta làm network delay. **Bác bỏ:** nếu trace IDs/connection IDs mismatch thật, phải tìm propagation bug thay vì chỉ quy đồng hồ.

### 18.1. Kết luận chung từ mười ca

Các ca A–J trải nhiều tầng: instrumentation/sampling, DNS, CNI/ACL, reverse routing, TLS, gRPC/HTTP2, NAT/conntrack, streaming, VPN PMTU và clock skew. **Trace là công cụ chọn request và sắp thứ tự giả thuyết**; root cause chỉ xác minh được khi data độc lập từ logs/flow/capture/server tương quan đúng source/time/tuple/attempt.


## 19. Mười bài tập thực hành có hướng giải

### Bài 1 — Phân biệt error rate thật với sampled trace error rate

**Đề:** Trong một giờ có **200.000 HTTP requests**, trong đó **1.000 requests lỗi**. Tracing giữ **100% error traces** và **2% success traces**. Có người báo “trace error rate gần 20%” và yêu cầu rollback toàn site. Tính tỷ lệ lỗi thực và tỷ lệ error trên trace đã lưu (giả sử sampling đúng như trên, đủ retention).

**Giải:**

\[
\mathrm{ErrorRate}_{\mathrm{requests}}=\frac{1000}{200000}=0.5\%
\]

Số success requests là 199.000; sampled success khoảng \(199000\times0.02=3980\). Traces giữ lại khoảng 1.000 errors + 3.980 successes = 4.980. Do đó:

\[
\mathrm{ErrorFraction}_{\mathrm{stored\ traces}}\approx
\frac{1000}{4980}=20.08\%
\]

Tỷ lệ lỗi thật là **0,5%**, không phải 20,08%. **Trace để xem lỗi xảy ra thế nào; metrics/request counters để tính tỷ lệ lỗi.** Nếu sampling còn phụ thuộc zone/route hoặc export drops, ước lượng cần mô hình riêng.

### Bài 2 — Chọn trace đối chứng tương đương

**Đề:** Lỗi xảy ra với `POST /upload` 20 MB, source Pod `edge-7` ở zone-b, HTTPS/HTTP2 qua VPN. Ba ứng viên làm control:
- A: `GET /healthz` 1 KB từ laptop zone-a;
- B: `POST /upload` 20 MB từ `edge-8` zone-b, cùng backend IP/protocol và cùng 1 phút;
- C: `POST /upload` 20 MB từ zone-a nhưng dùng proxy khác.

**Đáp án:** **B phù hợp nhất**, vì gần cùng source zone, backend/protocol/payload và thời điểm. C giúp kiểm **zone/path difference** nhưng khác proxy cần ghi lại; A không đại diện traffic lớn. Nếu muốn so zone A/B, dùng C như control **có thay đổi một biến được nêu rõ**, không trộn với B.

### Bài 3 — Chọn capture window khi đồng hồ lệch

**Đề:** Client span bắt đầu 10:00:00.200 và kết thúc 10:00:04.800 UTC. Nguồn có sai số ±80 ms, backend ±150 ms. Muốn capture packet cho một request qua hai hosts, chỉ chọn cửa sổ 10:00:00.200–10:00:04.800 có đủ không?

**Đáp án:** **Không chắc.** Mốc wall-clock khác hosts không thể ghép chính xác nếu clock skew đến 230 ms tổng worst-case. Chọn một cửa sổ rộng hơn, chẳng hạn **09:59:59.5–10:00:05.5 UTC**, tùy buffer/clock source, giữ request ID và actual connection tuple. Nếu socket đã reuse từ trước, không cần thấy SYN trong window; cần connection ID để map data vào request. Kết quả không cho phép tính one-way network latency chính xác đến mili giây.

### Bài 4 — Trace ID có ghép một TCP socket duy nhất?

~~~text
trace A -> payment HTTP2 stream 3
trace B -> payment HTTP2 stream 5
trace C -> payment HTTP2 stream 7
All share 10.42.7.18:49312 -> 10.58.3.27:8443 TCP
~~~

**Đáp án:** Không. **Một TCP 5-tuple có thể chở nhiều HTTP/2 streams/traces**; TCP packet sequence không tự cho biết stream nào đang lỗi. Cần HTTP/2 stream metrics/server traces/proxy per-request logs. Khi trace A lỗi, không được tự gán một TCP retransmission gần thời điểm đó riêng cho A nếu không có stream/connection correlation.

### Bài 5 — NAT đổi cổng, ghép đúng theo stage

~~~text
P1 client: 10.42.7.18:49312 -> 203.0.113.40:443
P2 node:   10.30.0.12:58022 -> 203.0.113.40:443
P3 remote: 198.51.100.12:41005 -> 203.0.113.40:443
~~~

**Hỏi:** đây có chắc là cùng một TCP flow không? Tại remote nên lọc IP nào?

**Đáp án:** Có thể là **ba biểu diễn của cùng một flow qua hai SNAT layers**, nhưng chưa đủ chắc nếu chỉ dựa time/hostname; cần conntrack/NAT translation mapping hoặc correlated connection IDs/timing/TCP signatures. Remote nhìn **public source `198.51.100.12:41005`**, không thấy private Pod IP. Khi gateway có nhiều Pods chia sẻ một IP, chỉ public IP không thể suy source request ID.

### Bài 6 — SYN tới backend nhưng client connect timeout

**Đề:** Client pcap có SYN retries; backend pcap ghi nhận SYN, phát SYN-ACK; client pcap không thấy SYN-ACK. Backend không có HTTP span. Điều gì nên kiểm tiếp?

**Đáp án:** **Reverse TCP path** là nghi vấn mạnh: route bất đối xứng, stateless ACL chiều về, NAT mapping, firewall state hoặc capture mismatch. Tạo connection chưa hoàn tất nên backend HTTP span vắng là hợp lý; không gọi lỗi backend processing khi server handler chưa được kích hoạt. Phải xác minh **cùng tuple sau NAT**, clock/capture quality và flow direction; trace không nói chính xác router nào mất packet.

### Bài 7 — Server span vắng nhưng server log có request

**Đề:** Trace client timeout và không có server span. Server access log lưu request ID giống client với HTTP 503; tracing tail collector báo dropped spans và server instrumentation chỉ sample 1%.

**Đáp án:** Không được kết luận request không tới server. Server log cùng request ID **xác nhận request đi vào lớp L7** nếu correlation đáng tin; missing server span do instrumentation/sampling có thể giải thích. Điều tra **HTTP 503 root cause** và tracing completeness; pcap có thể bổ sung nhưng không nên bật capture rộng chỉ vì thiếu một span.

### Bài 8 — HTTP 200 nhưng body không đến đủ

~~~text
Server trace: status OK, duration 200 ms
Proxy: HTTP 200, 100 MiB response started
Client: received 14 MiB then read timeout at t=12 s
TCP: connection reused, ACK progress stops after t=5 s
~~~

**Đáp án:** **Response body path/read/stall** là nơi cần điều tra, không phải DNS/TCP connect mới. Kiểm proxy upstream/downstream bytes, stream reset flags, client body consumption/backpressure, TCP window/retransmissions ở hai phía và server body generation. HTTP headers/status 200 chỉ cho biết response bắt đầu/thành công theo semantics log, **không chứng minh full body được nhận**.

### Bài 9 — Ước lượng mức ảnh hưởng của error traces đã sample

Có 50.000 eligible requests ở zone-b trong 5 phút và 1.500 HTTP 504. Trace retention dùng head-sampling 2% đồng đều cho zone-b. Người trực thấy **29 traces 504**. Hỏi: có thể nói tỷ lệ lỗi là 29/1.000=2,9% khi có 1.000 sampled traces không? Có thể nói 29 traces đại diện đủ cho mọi root cause không?

**Đáp án:** Theo metrics requests, error rate \(1500/50000=3.0\%\). \(29/1000=2.9\%\) là một **ước lượng mẫu**, gần 3% do ngẫu nhiên, không thay được metric denominator thật; sampling/exemplar/collector drops có thể khiến mẫu lệch. **29 traces không bảo đảm bao tất cả error modes**: cần stratify theo source/zone/backend IP, HTTP status, retries, protocol. Nếu head sampling không thực sự đồng đều thì tỷ lệ trace không có ý nghĩa ước lượng trực tiếp.

### Bài 10 — Lập playbook từ trace tới chứng cứ cho HTTP 504

**Đề:** Trong cluster K8s, 2% `POST /checkout` trả 504, chủ yếu ở zone-b. Trace lỗi có client `payment-api` span 4,8 s nhưng không có DNS/connect/TLS child events; backend server span thiếu ở phần lớn lỗi. App dùng HTTP/2, service mesh sidecar, CNI eBPF và cloud NAT cho Internet egress. Hãy thiết kế bước đo mà không sửa production.

**Hướng giải:**

1. Ghi incident window UTC, eligible request/error counts và route/version/zone.
2. Chọn 2–3 failed traces zone-b và success controls cùng method/payload/source version/protocol/backend.
3. Tìm span critical path, retries, request IDs và status; **không gán 4,8 s là TCP latency**.
4. Xác minh sampling/collector drops, server instrumentation/traceparent propagation.
5. Lấy Pod UID, node, app source identity, logical hostname và actual selected IP.
6. Kiểm Service VIP, EndpointSlices, CNI redirect, sidecar downstream/upstream cluster/host.
7. Đọc app HTTP client pool/HTTP2 channel connection reuse, request/stream-level timings.
8. Đối chiếu proxy access logs với trace/request IDs, upstream attempts và HTTP status.
9. Kiểm `ss` trong đúng netns, TCP SYN-SENT/ESTABLISHED/retrans; xác định có **new socket** cho request không.
10. Nếu nghi connect, lấy giới hạn pcap ở source và backend/next hop; map tuples trước/sau NAT, CNI verdict.
11. Nếu nghi read, kiểm backend request ID/DB wait/proxy queue/body bytes và TCP ACK/retrans.
12. Nếu external SaaS qua NAT, đọc đúng NAT gateway allocation/drop metrics, không gán public NAT cho Pod-to-Pod mặc định.
13. Đặt ít nhất H1 policy/connect drop, H2 backend response delay, nêu phép đo bác bỏ cho từng giả thuyết.
14. Ghi data gaps (sampling, missing log, clock offsets) và mức tin cậy.
15. Chỉ đề xuất change hẹp có owner/approval/canary/rollback và đo lại cùng source/path/protocol/load.

**Không đạt:** “Không có server span nên firewall chặn; mở tất cả outbound, tăng timeout, restart pods”. Câu này không có flow/path evidence và có thể làm mất dữ liệu phục vụ RCA.


## 20. Bộ lệnh quan sát read-only để theo một trace đến đúng flow

### 20.1. Kubernetes context và workload source

~~~bash
# Read-only; đổi names đúng cluster và workload cần xem
kubectl config current-context
kubectl get pod -n shop checkout-7d9f -o wide --show-labels
kubectl get pod -n shop checkout-7d9f \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.podIP}{"\n"}{.spec.serviceAccountName}{"\n"}'
kubectl get service -n shop payment-api -o wide
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payment-api -o wide
~~~

**Nhớ:** `kubectl config current-context` cho biết client đang nói với cluster nào; Pod UID cần lấy ở **thời điểm request** nếu có rollout. API reads hiện tại không hoàn nguyên lịch sử; dùng audit/metrics retained nếu trace cũ. Không dump cluster secrets/tokens hoặc kubeconfig vào ticket.

### 20.2. Logs theo request ID và thời điểm

~~~bash
# Ví dụ app container; thay đúng Pod/namespace/container
kubectl logs -n shop checkout-7d9f -c app \
  --since=15m --tail=250 --timestamps

# Nếu Pod có container sidecar thật, container name đúng
kubectl logs -n shop checkout-7d9f -c istio-proxy \
  --since=15m --tail=250 --timestamps

# Server-side app logs nếu được phép
kubectl logs -n shop payment-5c4a -c app \
  --since=15m --tail=250 --timestamps
~~~

Một số proxies không ghi access log stdout, hoặc log được sampling. **Không có dòng trong `kubectl logs` không tự chứng minh request bypass**. Với log quá rộng, kết hợp query backend theo trace ID/request ID và window; logs có thể chứa token/PII, cần redaction. `kubectl logs` chạy sau khi Pod cũ bị xóa có thể không trả logs lịch sử.

### 20.3. Từ application tới socket

~~~bash
# Nếu container image có tiện ích; không cài đặt gì trong bước read-only
kubectl exec -n shop checkout-7d9f -c app -- ss -tani
kubectl exec -n shop checkout-7d9f -c app -- \
  sh -c 'ip route get 10.58.3.27'
~~~

Nếu image không có shell/`ss`, dùng approved debug container, socket/JFR metrics hoặc node telemetry với **đúng namespace/source identity**; ghi khác biệt. `kubectl exec Forbidden` là hạn chế RBAC, không phải network failure. Tránh `kubectl debug --privileged` trên production nếu không có approval.

### 20.4. TCP capture giới hạn

~~~bash
# Cần quyền capture, đúng netns/interface; dừng sau 200 packets
sudo tcpdump -ni eth0 -tttt -s 128 -c 200 \
  'tcp and host 10.58.3.27 and port 8443'

# Chỉ nếu cần kiểm ICMP PTB/route errors
sudo tcpdump -ni eth0 -tttt -s 128 -c 80 \
  'icmp or icmp6'
~~~

Nếu cần lưu pcap, chọn storage được quản lý, tên file chứa incident ID chứ không chứa user identity, đặt giới hạn size/time và access/retention; lệnh trên **không ghi file**. Chú ý TCP offload/duplicate capture và packet drops. Với HTTP3/QUIC, dùng filter UDP/443/QUIC network evidence theo path và privacy policy, không tìm TCP SYN.

### 20.5. Windows source host

~~~powershell
# Read-only, trên đúng host chạy app khi được phép
Get-NetTCPConnection -State SynSent |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Get-NetRoute -AddressFamily IPv4 |
  Select-Object DestinationPrefix, NextHop, InterfaceIndex, RouteMetric

Resolve-DnsName payment-api.shop.svc
Test-NetConnection payment-api.shop.svc -Port 8443 -InformationLevel Detailed
~~~

`Test-NetConnection` kiểm TCP reachability tại **host đang test**, không đo HTTP/gRPC/TLS hoặc chính xác Pod/proxy source identity. Windows tracing bằng `pktmon`/ETW cần phiên bản/cấp quyền và file output riêng, chỉ bật theo quy trình security khi cần.

### 20.6. Lệnh hay thao tác *không* phù hợp read-only

~~~text
Require separate authorization:
- Restart all workloads/sidecars or database
- Patch NetworkPolicy/firewall/route/CNI configs
- Flush conntrack/NAT mappings
- Disable TLS or mTLS; export TLS private keys
- Turn on full payload capture across production fleet
- Increase trace/log sampling to 100% without scope/retention assessment
- Open Envoy admin interface externally to inspect data
- Run unbounded load tests against third-party endpoints
~~~

Các hành động trên có thể che lỗi, phá connection states, tăng CPU/log costs hoặc rò dữ liệu. Nếu emergency remediation được phê duyệt, ghi baseline evidence trước khi đổi và đánh dấu root cause chưa chắc chắn nếu vừa thay nhiều biến.

## 21. Phép đo định lượng: tránh đánh đồng latency của span, TCP và server

### 21.1. Ví dụ waterfall với missing spans

~~~text
Trace total: 5,000 ms
Client payment HTTP span: 4,820 ms
  connection acquisition: 600 ms
  DNS: cached
  new TCP connect: 30 ms
  TLS: 40 ms
  request sent: t=760 ms
  response headers: none by t=4,820 ms
Server payment span: unavailable
Proxy logs: upstream request timeout after ~4,000 ms
~~~

Từ đây có thể nói **600 ms tại pool acquisition** và gateway timeout diễn ra trong phần lớn thời gian còn lại, nhưng không nói toàn bộ 4,82 s là **network RTT**. Cần phân tích proxy/server logs và TCP data ACK để biết request tới backend không, hoặc proxy nằm trong queue.

### 21.2. Ghép hai phía bằng TCP thời gian có kiểm chứng

~~~text
Source capture:
  10:21:31.200 SYN client -> server
  10:21:31.210 SYN-ACK server -> client
  10:21:31.211 ACK client -> server
  10:21:31.250 TLS handshake done (application event)
  10:21:31.270 HTTP request written

Server:
  10:21:31.290 request handler started
  10:21:35.900 response generated

Client:
  10:21:35.920 HTTP gateway 504
~~~

**Đừng trực tiếp lấy 20 ms client→server one-way delay** từ hai wall-clock stamps nếu clocks chưa đồng bộ. Các events cho biết order khi ghép request ID/flow; per-host durations, TCP RTT hoặc measurement clocks chuẩn mới cho phép nhận định latency đáng tin.

### 21.3. Phân biệt RTT, retransmission và request latency

RTT là thời gian round trip ở TCP/ICMP/transport; server processing 4,5 s có thể cùng tồn tại với TCP RTT 2 ms. Ngược lại RTT tăng do queueing có thể làm HTTP p99 tăng dù server processing ổn. `ss -ti`/TCP_INFO có `rtt`/`rto`/`retrans` tùy kernel và quyền, nhưng snapshot không tự nói **request nào** đang chậm khi connection multiplexed.

### 21.4. Phân biệt timeouts bằng thời điểm và packet evidence

| Quan sát | Ranh giới nghi ngờ | Chưa được khẳng định |
| --- | --- | --- |
| Pool wait 2 s, không có socket mới | Client resource acquisition | Network outage |
| SYN retries 3 s, no SYN-ACK | TCP establishment/path | Router nào drop |
| TCP established, TLS alert bad certificate | TLS trust/identity | DNS/TCP connect problem |
| Request ACKed, server DB wait 4 s | Server processing | Packet loss |
| Server response sent nhưng client không ACK | Return-path loss/window/proxy | Request handler chưa chạy |
| Proxy 503 no healthy upstream | Discovery/route/cluster | Backend TCP attempted |
| Client read timeout 5 s, body partially received | Body/stream lifecycle | Full HTTP success |
| No server span, sampling 1% | Unknown instrument coverage | Firewall blocked |
| Tail collector queue overflow | Trace loss | Application request loss |

Bảng dùng để sắp câu hỏi, **không thay thế timeline và flow correlation**.

### 21.5. Head/tail sampling ảnh hưởng xác suất quan sát

Nếu mỗi trace lỗi được head-sample độc lập xác suất \(p\) và có \(n\) requests lỗi, số error traces kỳ vọng là:

\[
E[\mathrm{sampledErrors}]=np
\]

Với `n=300`, `p=0.01`, kỳ vọng chỉ **3 error traces**; có thể thấy 0–nhiều hơn 3 do ngẫu nhiên. Nếu tail sampling giữ lỗi 100% nhưng drop do collector overload, kỳ vọng khác. Cần **sampling config, collector drop metrics và trace retention** để đánh giá thiếu dữ liệu, không coi “không tìm thấy trace lỗi” là application hết lỗi.

### 21.6. Quan hệ giữa latency và concurrent in-flight

Một hệ có request rate \(\lambda\) và mean end-to-end latency \(W\) thường có số yêu cầu in-flight trung bình:

\[
L\approx\lambda W
\]

Ví dụ 500 req/s, mean 0,2 s → khoảng 100 requests in-flight. Nếu mean tăng lên 2 s cùng arrival rate → khoảng 1.000 in-flight; điều này có thể làm **client pools, proxy queues, server threads hoặc conntrack states** tăng, tạo vòng khuếch đại. Đây là **giả định steady-state**; bursts, retries, asynchronous fanout, long-lived streaming làm mô hình phải tinh chỉnh. **Không lấy sampled traces p99 thay mean \(W\)** trong công thức.

## 22. Bảo mật, quyền và chất lượng dữ liệu quan sát

### 22.1. Dữ liệu trong trace không mặc định vô hại

Trace có thể chứa full URL query string, HTTP headers, `user.id`, account ID, SQL text, database connection strings, JWT claims và exception stack traces. Những fields không cần cho network diagnosis nên **minimize, hash/redact theo policy, hạn chế retention và quyền truy cập**. Không copy token/credential/PII vào ticket hoặc dashboards chỉ vì “cần correlation”.

### 22.2. Trace propagation là metadata qua trust boundary

`traceparent`/`tracestate`/`baggage` do client gửi có thể bị giả mạo. Application không nên dùng trace ID làm authorization token hoặc identity đáng tin; gateway nên có policy normalizing/limiting headers theo trust domain. Baggage truyền sang upstream/vendor có thể làm lộ thông tin, nên chỉ chứa data an toàn được phép.

### 22.3. Tăng sampling hoặc bật debug có chi phí và rủi ro

- Tail sampling đòi buffer memory và có thể tạo incomplete traces.
- Full tracing/stack traces tăng CPU/network/storage và PII.
- High-cardinality metric labels như raw request IDs, full URLs hoặc IPs động làm chi phí nổ.
- Proxy HTTP header/body logging có thể ghi Authorization bearer tokens và user payload.
- Packet captures tại production có thể chứa TLS ciphertext nhưng vẫn có metadata nhạy cảm và có thể thấy cleartext ở một hop nội bộ.
- JFR/heap dumps có thể chứa application internals và references nhạy cảm.

Chỉ bật mức đo **scoped theo route/instance/time**, có approval, retention và stop condition. Không hạ mTLS hoặc xuất keys để “xem rõ packet”.

### 22.4. Bảng chất lượng evidence trong báo cáo

| Thuộc tính | PASS khi nào | Nếu không đạt |
| --- | --- | --- |
| Scope | Exact source instance, destination/path, protocol | Ghi UNKNOWN, không quy kết toàn fleet |
| Time | UTC window, clock quality/offset được ghi | Không tính one-way latency |
| Capture | Đúng interface/netns/filter, không dropped đáng kể | Negative packet evidence yếu |
| Trace | Sampling/collector coverage và propagation đã biết | Thiếu span không là packet drop |
| Proxy | Effective route/cluster và access log coverage đã biết | Log rỗng chưa chứng minh bypass |
| NAT | Original/translated tuple mapping theo time | Không ghép request chỉ bằng public IP |
| Backend | Exact request ID/attempt, replica đã kiểm | “Không thấy server log” chưa đủ |
| Privacy | PII/tokens được che và lưu đúng quyền | Không chia sẻ raw data |
| Retest | Cùng source/path/protocol/load và đủ samples | Không khẳng định fix đã ổn định |

### 22.5. Ưu tiên bằng chứng có tính bác bỏ

Một giả thuyết tốt có “dấu hiệu nếu đúng” và “dấu hiệu nếu sai”. Ví dụ “network packet loss” cần TCP retrans/ACK mismatch, capture điểm A/B hoặc interface drop counters cùng flow/time; nếu backend xử lý 4,5 s với TCP sạch, đó là bằng chứng chống lại packet loss cho **yêu cầu đã xác minh**. Nếu thiếu per-request packet mapping, nêu mức chắc chắn thấp hơn.


## 23. Ba mươi ngộ nhận dễ làm sai root cause khi dùng trace

| Ngộ nhận | Cách kiểm chứng đúng |
| --- | --- |
| “Một client span 5 giây nghĩa TCP RTT 5 giây.” | Span có thể bao pool/DNS/connect/TLS/server/retries |
| “Không có server span nghĩa request không tới server.” | Kiểm sampling/exporter, server logs, proxy và capture |
| “Một trace ID tương đương một TCP connection.” | HTTP2/gRPC multiplex và connection reuse |
| “Một TCP 5-tuple chỉ chứa một API request.” | Keep-alive, HTTP2, retries/streams và time scope |
| “`traceparent` luôn hiện trong tcpdump HTTPS.” | TLS/QUIC mã hóa HTTP headers |
| “Client báo 504 nghĩa firewall drop packet.” | Gateway/backend/read/overall deadline cũng có thể gây 504 |
| “Error span status=unset nghĩa HTTP đã thành công.” | Status mapping và instrumentation không đồng nhất |
| “Trace error percentage là user error rate.” | Sampling có bias; dùng request metrics có denominator |
| “Một exemplar là trace duy nhất gây latency spike.” | Exemplar chỉ sample measurement liên kết |
| “Tail sampling 100% errors nên không thể thiếu traces.” | Collector buffer/queue/export drops vẫn có |
| “`server.address` là actual TCP remote IP.” | Có thể là hostname, Service VIP hoặc proxy target |
| “Current EndpointSlice là endpoint tại incident time.” | Rollout/Pod deletion/DNS caches thay đổi |
| “`dig` laptop đúng nghĩa JVM DNS lúc lỗi đúng.” | Namespace/resolver/cache/DoH/proxy và time khác |
| “Ping OK chứng minh HTTPS TCP/TLS/HTTP2 OK.” | ICMP có path/policy/stack khác |
| “Không có SYN trong trace window nghĩa network bypass.” | Socket có thể reuse từ trước |
| “SYN ở source nghĩa backend đã nhận request.” | SYN còn cần handshake, TLS và HTTP |
| “TCP ESTABLISHED nghĩa backend nhận HTTP.” | Proxy queue, TLS, application write có thể chưa |
| “Client read timeout chứng minh mất packet.” | Server có thể chưa phát bytes do lock/CPU |
| “Server trả 200 nghĩa client nhận đủ body.” | Streaming/reset/cancel/truncated response |
| “Server ghi request log nghĩa mọi proxies khỏe.” | Các hops sau hoặc return path còn lỗi |
| “VPC Flow Log ACCEPT chứng minh HTTP 200.” | ACCEPT là policy verdict tại điểm log |
| “Không thấy NAT span nghĩa request bypass NAT.” | NAT thường không tạo application span |
| “Public egress IP xác định duy nhất source Pod.” | Nhiều Pods qua một SNAT IP |
| “TCP sequence phải giống qua full proxy.” | Full proxy mở socket với sequence space khác |
| “Một HTTP2 retransmission xác định trace bị lỗi.” | Multiplexed streams chia một socket |
| “gRPC DEADLINE_EXCEEDED luôn do network.” | Channel wait, server queue, DB, stream flow control |
| “Một span bắt đầu trước parent chứng minh propagation sai.” | Async tasks/clock skew có thể giải thích |
| “Mất trace đồng nghĩa mất packet.” | Sampling/collector/retention/SDK có thể làm thiếu trace |
| “Chỉ capture càng nhiều càng nhanh ra RCA.” | Filter sai/volume/privacy làm quá tải và nhiễu |
| “Sau restart request 200 là đã chứng minh root cause.” | Restart đồng thời đổi pool, routes, DNS, sockets, load |

### 23.1. Phân biệt các mức khẳng định

- **OBSERVED:** “Client-side capture thấy ba SYN retransmitted trong cửa sổ này.”
- **SUPPORTED:** “CNI DENY record tương ứng source/destination/time ủng hộ policy drop.”
- **LIKELY:** “Kết hợp source SYN và CNI DENY, lỗi có khả năng ở CNI policy; chưa có backend capture.”
- **VERIFIED:** “Cặp captures + flow verdict + request/connection mapping cùng source/time xác nhận điểm drop đầu tiên.”
- **UNKNOWN:** “Không thể map HTTP2 stream cụ thể vào socket packets do thiếu instrumentation; chưa phân biệt read stall và backend queue.”

**Không đưa một nhận định LIKELY lên VERIFIED chỉ vì có nhiều dashboards lặp cùng một log nguồn.** Bằng chứng độc lập và điều kiện bác bỏ mới nâng mức chắc chắn.

## 24. Mẫu phiếu điều tra và bàn giao RCA trace-to-network

### 24.1. Mẫu tổng hợp cho một yêu cầu lỗi

~~~text
INCIDENT ID / severity / owner:
UTC time window, local timezone and clock quality:
User-visible error, request route/method, eligible count/error rate:
Affected service/version/source Pod UID/node/zone:
Trace backend, sampling policy, collector drops/retention:
Trace ID and failing CLIENT span ID:
Root/parent span and critical path, links/retries:
Selected success-control trace ID and comparability:
Expected vs actual application HTTP/gRPC outcome:
Instrumentation gaps (DNS/connect/TLS/response/body):
Logical hostname/URI, actual A/AAAA and IP:port if known:
Client library, connection reuse, HTTP1/HTTP2/HTTP3/gRPC:
Source network namespace, socket local IP:port:
Service VIP, endpoint Pod IP, proxy/sidecar/CNI path:
Upstream proxy cluster/host/connection ID and attempts:
Translated pre/post-NAT tuples and mapping evidence:
Backend Pod UID/instance and selected endpoint at event time:
DNS/cache/route/firewall/NetworkPolicy verdict:
Client SYN/SYN-ACK/RST/retrans/TLS/data/ACK evidence:
Capture points, interface, filter, time, snaplen, drops:
Cloud flow logs/NAT counters and provider metric semantics:
Server request ID, handler start, SQL/backend wait:
Proxy status/upstream errors, bytes sent/reset flags:
HTTP body streaming/gRPC trailers/deadline outcome:
Clock offsets and time window uncertainty:
Last confirmed successful boundary:
First confirmed failed boundary or next UNKNOWN boundary:
Hypothesis H1, support evidence, falsification:
Hypothesis H2, support evidence, falsification:
Confidence VERIFIED/LIKELY/UNKNOWN and evidence gaps:
Proposed narrow remediation and rationale:
Change owner/approval/canary/abort/rollback:
Before/after same-source/destination/route/protocol/load:
Application error rate, p95/p99 and network metrics after:
PII/token redaction, evidence permissions and retention:
Next action owner and monitoring improvement:
~~~

### 24.2. RCA mẫu có bằng chứng TCP SYN drop

> “Từ 10:14:30 đến 10:29:30 UTC, lỗi HTTP 504 của `POST /checkout` tăng ở source Pods zone-b. Error trace `4bf92f...` cho thấy client `payment-api` span kết thúc sau khoảng 5 giây, không có server span. Sau xác minh sampling, app socket events cho thấy new TCP connect từ Pod UID đã xác định đến endpoint `10.58.3.27:8443`; source pcap thấy SYN lặp, backend ingress pcap không nhận SYN. CNI flow verdict có DENY phù hợp source identity/destination/port/time. Kết luận **L3/L4 policy chặn new connects trước backend** có bằng chứng mạnh. Đề xuất sửa rule scoped cho namespace/workload/port theo approval, canary một Pod và đo new-connect success/HTTP error rate, đồng thời ghi rollback.”

Kết luận trên phụ thuộc **đã xác minh flow và capture coverage**. Nếu CNI verdict chỉ tổng hợp 1 phút cho nhiều flows, mức confidence phải hạ khi không map được request cụ thể.

### 24.3. RCA mẫu có server xử lý chậm

> “Một trace lỗi `checkout→payment` 4,82 giây được ghép với request ID ở payment backend. Client TCP connection đã reused; không có SYN mới trong cửa sổ là đúng dự kiến. Proxy upstream request gửi tới backend và data đã ACK; server span/DB metrics chỉ ra transaction lock wait 4,4 giây. TCP retransmission không tăng đáng kể. Proxy trả 504 khi deadline 5 giây đến. **Immediate symptom:** gateway timeout; **underlying cause có evidence:** backend SQL lock wait, không phải TCP packet loss. Owner ứng dụng/DB sẽ canary giảm transaction hold, đo lại cùng request class; không thay firewall.”

### 24.4. Báo cáo khi chỉ có trace nhưng chưa có dữ liệu mạng

> “Có một sampled client span 4,8 giây nhưng chưa biết connection được reused hay tạo mới, actual peer IP chưa instrument, server span thiếu và collector sampling đang ở 1%. Không thể xác định timeout nằm ở pool, TCP connect, TLS hay backend read. Chưa có packet captures/flow verdicts cùng time. Mức tin cậy **UNKNOWN**. Bước tiếp: thu application connection events và proxy upstream mapping tại đúng Pod/time, sau đó mới chọn filter capture cần thiết. Không thay network policy hay timeout khi chưa có evidence.”

Đây là cách kết luận **trung thực và hữu ích**: nói rõ lỗ hổng dữ liệu, có kế hoạch đo cụ thể, không suy root cause từ một timeline trống.

### 24.5. Bảng bàn giao cho các nhóm sở hữu

| Ranh giới có evidence | Nhóm phối hợp | Handoff tối thiểu |
| --- | --- | --- |
| Tracing/sampling/exporter | Observability/platform | Trace IDs, collector drop stats, propagation coverage |
| App pool/scheduler | Application owner | Instance, pool metrics, stack/stage events |
| DNS/discovery | DNS/Kubernetes platform | Actual selected IP, resolver/cache, endpoint history |
| CNI/firewall/routing | Network/platform/security | Exact 5-tuple, verdict, route, capture window |
| Service mesh/proxy | Mesh/ingress owner | Downstream/upstream IDs, route/cluster, status, retries |
| NAT/conntrack | Cloud/network owner | Source/node/NAT IDs, translation/alloc counters |
| TLS/SNI/mTLS | Security/identity owner | Peer cert/SNI/alert, trust config without secrets |
| Backend/DB | Service/database owner | Request ID, query/lock/queue timings |
| HTTP/2/gRPC streaming | Client/server/proxy owners | Stream ID/timings, body bytes, window/deadline |
| Clock sync | Infrastructure/observability | Source offsets, NTP/chrony status, timestamp quality |

Một incident có thể cần nhiều nhóm, nhưng gửi cho **nhóm sở hữu ranh giới đã chứng minh**, không chuyển vô điều kiện mọi 504 sang network.

## 25. Tổng kết: trace chọn đúng yêu cầu, mạng chứng minh đúng ranh giới

- **Bắt đầu từ metric có denominator**, xác định lỗi theo service, route, zone, instance và time; chọn một error trace cùng một success control có điều kiện tương đương.
- **Trace là bản đồ ứng dụng, không là packet capture**. Span latency có thể bao pool, DNS, connect, TLS, proxy, backend, retry và body streaming; không lấy client span duration làm network RTT.
- **Sampling và propagation tạo khoảng trống hợp lệ**. Thiếu server span có thể do tracing instrumentation/collector, không chứng minh packet bị drop.
- **Giữ trace/request ID + Pod UID + UTC window + per-hop 5-tuple**. Hostname/Service VIP khác actual backend, NAT có thể đổi source IP/port, full proxy mở socket khác.
- **Một trace không bằng một TCP connection**. HTTP/2/gRPC multiplex, keep-alive, retries và proxy tạo quan hệ nhiều-nhiều; cần connection ID/attempt/stream metadata để ghép.
- **Đọc DNS/IP/route trước TCP**, rồi SYN/SYN-ACK/RST/ACK/retrans, TLS alerts, HTTP response/stream và backend processing. Ping/`curl` từ máy khác không thay thế source request.
- **Capture ít nhưng đúng chỗ**: chọn đúng netns/interface, source/destination/port/protocol, thời gian, giới hạn packet, kiểm drops/offload; dùng hai phía và flow verdict khi cần xác định packet mất ở đâu.
- **Flow log ACCEPT và HTTP 200 đều có phạm vi hẹp**. ACCEPT không chứng minh delivery; HTTP 200 headers chưa chắc body được client nhận đủ; server trace tồn tại không chứng minh return path khỏe.
- **Clock skew/aggregation ảnh hưởng kết luận**. Không tính one-way latency từ timestamps chưa đồng bộ; không so metrics một giây với flow logs một phút như từng packet.
- **Luôn đặt hai giả thuyết có phép bác bỏ**, ghi evidence độc lập, trạng thái VERIFIED/LIKELY/UNKNOWN và lỗ hổng quan sát; không gán kết luận mạnh hơn chất lượng dữ liệu.
- **Không restart/dỡ bảo mật/tăng mọi timeout để thử** khi chưa thu data. Sửa thành phần hẹp nhất với owner/approval/canary/rollback và đo trước–sau cùng source/path/protocol/load.

**Nguyên tắc cuối:** khi thấy một trace lỗi, hỏi **“tại span nào request không tiến triển, source instance nào tạo flow, request này dùng socket/stream/attempt nào, tuple tại từng proxy/NAT là gì, packet nào tới hoặc không tới ranh giới tiếp theo, và chứng cứ logs/capture/server nào xác minh điều đó?”**. Chỉ khi nối được **mẫu lỗi ở application layer** với **đúng network boundary** mới đề xuất thay đổi; nếu chưa, tiếp tục đo có mục tiêu và báo rõ mức độ chưa chắc chắn.
