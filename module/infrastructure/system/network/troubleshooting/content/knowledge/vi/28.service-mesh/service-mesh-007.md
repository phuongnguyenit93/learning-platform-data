# Phân tích reset hoặc lỗi giao thức tại proxy của từng phía

## Mục tiêu học tập

Trong chương **Service mesh** thuộc mô-đun **NETWORK_TROUBLESHOOTING**, cùng một lỗi “connection reset” có thể xuất phát từ ứng dụng client, proxy outbound bên nguồn, mạng giữa hai workload, proxy inbound bên đích hoặc ứng dụng server. Những lỗi như HTTP 503, gRPC `UNAVAILABLE`, TLS alert, HTTP/2 `RST_STREAM` và TCP `RST` thường bị gom lại thành “proxy reset”, mặc dù **chúng xảy ra ở các lớp khác nhau và có ý nghĩa khác nhau**.

Một lỗi khác cũng rất thường gặp: operator nhìn access log của Envoy tại Pod nguồn thấy `upstream_reset_before_response_started`, lập tức kết luận “ứng dụng đích chủ động reset”. Nhưng **upstream theo góc nhìn proxy nguồn** chỉ là đầu kế tiếp mà proxy đó kết nối tới; nó có thể là proxy đích, gateway, waypoint hoặc một upstream khác. Chưa thể từ một dòng log quy trách nhiệm cho ứng dụng đích.

Bài học này xây dựng cách **phân tích reset hoặc lỗi giao thức tại proxy của từng phía** bằng bản đồ chặng, trạng thái TCP/TLS/HTTP/2/gRPC, bộ trường access log, timeline, trace và packet capture có giới hạn. Mục tiêu là **thu bằng chứng và khoanh vùng nguyên nhân**, không tắt mTLS, đổi protocol policy, nâng timeout hay khởi động lại proxy theo phỏng đoán.

Sau bài học, bạn có thể:

1. Phân biệt chính xác **downstream** và **upstream** ở **mỗi proxy**, không nhầm tên với client/server cuối cùng.
2. Vẽ đường từ application nguồn → outbound proxy → network → inbound proxy → application đích, cùng các trường hợp sidecar, gateway, waypoint, ambient mesh và proxy bypass.
3. Phân biệt TCP `RST`/`FIN` với TLS alert, HTTP/1.1 connection close, HTTP/2 `RST_STREAM`/`GOAWAY` và gRPC status; hiểu lớp nào thực sự bị ngắt.
4. Đọc các dấu hiệu Envoy có điều kiện như `response_flags`, `response_code_details`, `upstream_transport_failure_reason`, `upstream_cluster`, `upstream_host`, connection ID, route và request ID.
5. Khoanh vùng lỗi **trước connect, trong TCP/TLS handshake, trong gửi request, trước response headers, giữa response body/stream, hoặc khi drain/close**.
6. Điều tra HTTP/1.1 ↔ HTTP/2, gRPC/h2c, TLS/mTLS, ALPN, SNI, SAN, HTTP Host/:authority, protocol sniffing và proxy config khác nhau.
7. Phân biệt lỗi reset do **timeout, retry budget, max streams/overload, connection pool, policy/auth, stale pooled connection hoặc deploy drain**.
8. Ghép logs **ở nguồn, proxy nguồn, proxy đích, ứng dụng đích**, kèm Kubernetes Service/EndpointSlice, DNS, IP, routing và capture hai chiều.
9. Đề xuất kiểm tra **ít tác động**, cảnh báo khi tăng log level/capture hoặc đổi mesh policy.
10. Viết báo cáo có **mốc UTC, hop phát hiện lỗi, điểm đã thấy RST/alert/RST_STREAM và các giả thuyết chưa được chứng minh**.

> **Nguyên tắc:** “Proxy ghi upstream reset” cho biết một proxy **quan sát lỗi ở chặng upstream của chính nó**; không tự nói rằng “remote application gửi TCP RST”. Phải xác định cả **proxy đang ghi log**, **connection/stream cụ thể**, **hop kế tiếp** và **các log đối chứng**.

## 1. Hai proxy, ít nhất ba kết nối: vẽ trước khi đọc log

Mô hình sidecar tương đối phổ biến trong service mesh:

~~~text
Source Pod (web)                                 Destination Pod (api)
+----------------------------+                   +-----------------------------+
| Application client         |                   | Application server          |
|       |                    |                   |           ^                 |
|       v                    |                   |           |                 |
| Outbound proxy Psrc        |                   | Inbound proxy Pdst          |
|    downstream = app web    |                   |   downstream = peer Psrc    |
|    upstream   = proxy/api  |                   |   upstream = app api        |
+---------|------------------+                   +-----------^-----------------+
          |                                                   |
          +------------ mesh / CNI / L3-L4 network -----------+
                      mTLS, H2/H1, TCP, etc.
~~~

Chữ **downstream/upstream là vai trò tương đối theo proxy**, không phải nhãn cố định trên toàn hệ thống:

| Điểm quan sát | Downstream của proxy | Upstream của proxy |
| --- | --- | --- |
| Proxy outbound `Psrc` | Ứng dụng `web`, local app socket | Proxy inbound `Pdst`, waypoint, gateway hoặc endpoint được định tuyến |
| Proxy inbound `Pdst` | Proxy `Psrc` hoặc một peer ở phía client | Ứng dụng `api` trong Pod đích |
| Ingress gateway | Client/LB phía ngoài | Backend Service/sidecar/waypoint |
| Egress gateway | Workload nguồn/mesh client | Upstream ngoài mesh |
| Waypoint/ambient proxy | Workload/gateway/ztunnel trước nó | Backend/waypoint/peer tiếp theo |

Điều này có hệ quả quan trọng: `upstream_remote_reset` tại `Psrc` có thể là **Pdst hoặc một gateway** reset/chấm dứt stream; `upstream_remote_reset` tại `Pdst` có thể liên quan kết nối **Pdst → ứng dụng api**. Không thể suy ra chặng nào nếu thiếu tên proxy và route/upstream host.

### 1.1. Không phải mọi cluster đều có hai sidecars

- **Sidecar mesh:** thường có outbound proxy nguồn và inbound proxy đích, nhưng có thể bypass hoặc có gateway trung gian.
- **Ambient mesh:** có thể dùng ztunnel/waypoint, không có sidecar ở từng Pod; đường và proxy process khác mô hình trên.
- **Một phía không injected:** nguồn/đích có thể không có sidecar hoặc traffic được exclude.
- **Application dùng explicit HTTP proxy:** đường có thể thêm một proxy độc lập trước mesh.
- **Service gọi qua ingress/egress gateway:** có thêm một hoặc nhiều kết nối riêng.

**Bước đầu tiên luôn là xác minh topology thực**, ví dụ Pod containers, mesh mode, waypoint/gateway, port capture/exclusions và policy. Không dựa vào tên sản phẩm để khẳng định hai sidecar luôn tồn tại.

### 1.2. App response, proxy-generated response và socket reset là ba việc khác nhau

Một HTTP 503 có thể do backend tự trả, do inbound proxy local reply, do outbound proxy local reply hoặc gateway. Một TCP RST có thể được tạo bởi kernel/proxy/host phía bên kia/middlebox; một HTTP/2 stream reset có thể không đóng TCP connection. Cần phân loại trước khi gán trách nhiệm.

## 2. Tách control plane khỏi data plane trong service mesh

~~~text
Mesh control plane:
  Service discovery, endpoints, routes, clusters, listeners,
  mTLS certificates, authorization and traffic policies
            |
            v
  Proxy/ztunnel/waypoint active configuration

Data plane:
  Application socket --> proxy connection/stream --> next hop
                                   |
                           TCP/TLS/HTTP/gRPC events
~~~

Control plane có thể cập nhật Envoy xDS/config, định tuyến tới endpoint, mTLS cert và policy. Nhưng **proxy xử lý packets/streams ở data plane**, không phải control plane gửi từng HTTP request tới server.

Nếu proxy access log ghi `no_healthy_upstream` hoặc `route_not_found`, hãy hỏi **active config của chính proxy ở thời điểm lỗi** có route/cluster/endpoint nào, thay vì mặc định Service YAML hay Kubernetes EndpointSlice đã được proxy áp dụng kịp thời.

### 2.1. Một Service Kubernetes Ready không đủ chứng minh proxy healthy endpoint

Kubernetes Service/EndpointSlice có thể báo backend ready, nhưng proxy có thể nhìn endpoint set khác do discovery delay, mesh health, outlier detection, subset routing, workload identity, locality hoặc stale config. Ngược lại, local proxy có thể có cached endpoint metadata trong lúc Kubernetes object đã đổi.

### 2.2. Proxy admin/config và Kubernetes API là hai nguồn khác nhau

- Kubernetes API mô tả **desired/current control-plane objects**.
- Envoy config dump hoặc `istioctl proxy-config` giúp xem **điều proxy thực đang biết** tại thời điểm đo (phụ thuộc product/version/RBAC).
- Access logs/stats/packet capture mô tả **data plane events** đã xảy ra.
- Application logs mô tả **request processing** sau khi vượt các lớp trước.

Không lấy một nguồn thay thế hoàn toàn ba nguồn còn lại.

## 3. Bảng phân biệt reset theo lớp giao thức

| Tín hiệu | Phạm vi bị ảnh hưởng | Quan sát ở đâu | Không tự kết luận |
| --- | --- | --- | --- |
| TCP `RST` | TCP connection | Pcap TCP flags, socket error | HTTP/2 stream nào chủ động reset |
| TCP `FIN` | Một chiều đóng TCP có trật tự | Pcap/connection lifecycle | Đó là sự cố |
| TLS fatal alert | TLS session/handshake | TLS/proxy log, capture khi nhìn được alert | Router gây mất gói |
| HTTP/1.1 close / parser error | HTTP connection/request | Proxy details, headers/logs | Chắc chắn backend gửi RST |
| HTTP/2 `RST_STREAM` | **Một stream**, TCP connection có thể còn | H2 frames/proxy debug logs | Toàn bộ TCP đã reset |
| HTTP/2 `GOAWAY` | Connection không nhận streams mới sau ngưỡng | H2 frames/proxy lifecycle logs | Mọi stream đang chạy đều thất bại |
| HTTP/2 `PING` timeout | Connection/proxy liveness | Proxy timer/log, H2 frame trace | Một router cụ thể drop |
| gRPC status `UNAVAILABLE` (14) | RPC status | gRPC client/server logs/trailers | TCP RST đã xảy ra |
| gRPC `DEADLINE_EXCEEDED` (4) | RPC deadline | Client/server logs và timeout config | Chính backend xử lý chậm |
| HTTP 502/503/504 | HTTP response code, có thể do proxy sinh | Access logs + details | Backend trực tiếp trả code đó |

**Đây là phân biệt then chốt:** TCP RST đóng **connection**, HTTP/2 RST_STREAM đóng **stream**, còn gRPC status mô tả kết quả **RPC ở tầng ứng dụng**. Chúng có thể liên quan cùng một incident nhưng không tương đương một-một.

### 3.1. TCP RST và FIN

**RST** là reset TCP connection bất thường/đột ngột theo semantics TCP. RST có thể phát sinh khi không có listener, socket bị đóng theo cách abortive, middlebox chủ động reset hoặc một sidecar/proxy/kernel phát RST. **FIN** là một bước đóng chiều gửi TCP có trật tự; nhận FIN không đồng nghĩa timeout hay failure.

Không suy “port đang mở nhưng RST = firewall chặn” nếu chưa đối chiếu IP source của RST, packet sequence, socket/process logs và NAT.

### 3.2. HTTP/2 RST_STREAM

Một TCP/TLS connection HTTP/2 có thể mang **nhiều streams đồng thời**. `RST_STREAM` với stream ID và error code chỉ kết thúc stream đó; connection có thể tiếp tục phục vụ streams khác. Các code như `CANCEL`, `REFUSED_STREAM`, `INTERNAL_ERROR`, `PROTOCOL_ERROR`, `FLOW_CONTROL_ERROR` cần đọc cùng **bên phát frame, stream ID và thời điểm**.

Không đọc `CANCEL` là lỗi server chắc chắn: client có thể hủy RPC sau khi hết deadline, hoặc proxy tự hủy upstream request khi downstream đã rời đi.

### 3.3. HTTP/2 GOAWAY

`GOAWAY` báo endpoint không tiếp nhận thêm streams mới theo `last_stream_id`; thường xảy ra trong drain/connection lifecycle và **không mặc định là sự cố**. Một client/proxy khỏe có thể mở connection mới và retry các streams được phép. Cần xem GOAWAY error code, last stream ID, active streams, thời gian rollout và retry handling.

### 3.4. TLS alert

TLS alert như `unknown_ca`, `bad_certificate`, `certificate_required`, `handshake_failure`, `protocol_version` thuộc **TLS handshake/session**. Chúng khác TCP RST và H2 RST_STREAM; một lỗi TLS có thể khiến proxy đóng TCP sau đó, nên pcap chỉ thấy close/RST ở cuối chưa đủ mô tả nguyên nhân đầu tiên.

Với TLS 1.3, phần lớn alert sau ServerHello được mã hóa, nên **không luôn đọc được alert code từ packet capture ngoài proxy**. Dùng TLS/proxy logs ở endpoint nếu được phép.

## 4. Đánh dấu năm ranh giới kết nối/stream

Một lần gọi `web → api` có thể có nhiều ngữ cảnh:

~~~text
[1] Application web
     |
     | local TCP/Unix socket or transparent interception
     v
[2] Source outbound proxy Psrc
     |
     | upstream TCP connect + TLS/mTLS + HTTP/2 streams
     v
[3] In-between network / gateway / ztunnel (nếu có)
     |
     | downstream TCP/TLS at destination proxy
     v
[4] Destination inbound proxy Pdst
     |
     | local TCP/Unix, H1/H2/h2c depending on config
     v
[5] Application api
~~~

Mỗi chặng có thể có **connection ID, 4-tuple, TLS identity, HTTP protocol version, idle/stream timeouts và retry policy riêng**. Không ép tất cả vào một TCP connection duy nhất hoặc một dòng `response_code_details`.

### 4.1. Định nghĩa một flow đủ để ghép bằng chứng

Ghi:

- Timestamp UTC của request, cả nguồn và đích.
- Pod/namespace/node/source IP và port.
- Proxy name/container/process/version và direction **inbound/outbound**.
- Client protocol: HTTP/1.1, HTTP/2, h2c, gRPC, raw TCP hay TLS passthrough.
- SNI/`:authority`/Host, route name, upstream cluster, upstream host.
- HTTP request ID / trace ID / gRPC method và stream ID nếu có.
- Connection ID, local/remote socket tuple khi proxy có trường này.
- Response status, response flags/details, reset reason và duration.

Request ID có thể không tồn tại ở raw TCP, bị proxy tạo lại, bị ứng dụng bỏ qua hoặc bị lỗi trước HTTP parsing. Một log không có request ID **không chứng minh request chưa từng đi qua chặng TCP/TLS**.

### 4.2. Tránh một bẫy về khái niệm

Ở proxy outbound, `downstream_remote_disconnect` thường nói tới **ứng dụng web/downstream side** rời connection/stream; ở proxy inbound, downstream là **mesh peer phía trước**, không phải ứng dụng api. Vì vậy cùng một chuỗi details trong hai access logs có thể đề cập **hai bên hoàn toàn khác nhau**.

## 5. Timeline: lỗi xảy ra trước headers hay sau response bắt đầu?

Thời điểm reset quyết định khả năng log/HTTP response:

~~~text
T0  App bắt đầu request
T1  Psrc nhận request/headers
T2  Psrc connect tới Pdst/gateway
T3  TCP established; TLS/mTLS negotiated
T4  Pdst nhận request và forward tới api
T5  Api xử lý, response headers đầu tiên trở về
T6  Response body / gRPC streams
T7  Stream hoàn tất hoặc reset/timeout/close
~~~

| Lỗi tại thời điểm | Triệu chứng khả dĩ | Nguồn nên đọc |
| --- | --- | --- |
| Trước T1 | App DNS/connect/sidecar capture problem | App logs, outbound listener, socket |
| T2 (connect) | Upstream connect failure/refused/timeout | Psrc upstream cluster/host, SYN trace |
| T3 (TLS) | mTLS cert/SNI/ALPN mismatch | Psrc/Pdst transport failure reason, TLS logs |
| T4 (request forwarding) | HTTP parser/protocol/method, policy | Pdst downstream access logs, auth logs |
| Trước T5 | No response headers, upstream reset/timeout | Both proxy logs, backend listener |
| Sau T5 | Response started, stream truncated/reset | H2 stream logs, response bytes, backend logs |
| T6–T7 | Stream idle, deadline, flow control, client cancel | gRPC deadlines, H2 frames, timers |

### 5.1. Response trước khi headers và sau headers khác nhau

Khi upstream fail **trước response headers**, proxy có thể sinh HTTP local reply (ví dụ 503/504) nếu downstream chưa nhận response. Khi upstream fail **sau headers/body đã được gửi**, proxy không thể đơn giản thay thế response bằng HTTP 503 mới trên cùng stream; nó có thể **reset downstream stream hoặc đóng connection**. Vì vậy client có thể báo gRPC `UNAVAILABLE` hoặc truncated response mà không thấy HTTP 503 rõ ràng.

### 5.2. Nhiều clock chạy độc lập

- TCP connect timeout và retransmission timers.
- TLS handshake timeout.
- Proxy per-try timeout, route timeout, request/response idle timer.
- gRPC application deadline.
- HTTP/2 connection idle/stream idle.
- Backend processing timeout/DB deadline.

**Lỗi “timeout” không xác định đồng hồ nào hết hạn**. Ghi tần suất thời gian thực tế (ví dụ 1 giây, 5 giây, 30 giây), config của đúng hop và event đầu tiên, thay vì chỉ tăng tất cả timeout.

### 5.3. Mốc UTC và độ lệch đồng hồ

Log proxy nguồn ở `02:10:03.200Z`, proxy đích ở `02:10:03.250Z` có thể khác vài chục mili giây do NTP/time sync, buffering, log flushing, hoặc cơ chế lấy timestamp. Đối chiếu **request ID, upstream host, connection/stream ID và duration**; không kết luận thứ tự tuyệt đối từ timestamps khác nodes nếu chưa biết clock skew.

## 6. Access log của Envoy: trường cần có để khoanh vùng

Envoy hoặc proxy tương đương có thể phát các trường dưới đây nếu access-log format được cấu hình. Không phải mọi bản phân phối/Istio installation đều log đủ các trường theo mặc định; một số giá trị có thể là `-`/null/empty. **Các trường và chuỗi mã chi tiết tùy proxy version và filter chain.**

| Trường/khái niệm | Dùng để làm gì | Hạn chế |
| --- | --- | --- |
| `start_time` | Gắn mốc UTC | Clock skew/log buffering |
| `downstream_remote_address` | Bên mà proxy coi là downstream | NAT/proxy/sidecar có thể đổi địa chỉ |
| `downstream_local_address` | Listener nhận request | Không tự bằng PodIP app |
| `upstream_cluster` | Cluster/routing target của proxy | Không tự là Kubernetes Service name |
| `upstream_host` | Endpoint host/port được chọn | Có thể thiếu nếu chưa chọn/connect |
| `upstream_local_address` | Local socket phía upstream của proxy | Có thể bị SNAT ở ngoài |
| `protocol` | HTTP/1.1 hoặc HTTP/2 khi recognized | Có thể khác protocol hop kế tiếp |
| `response_code` | HTTP code nếu có | Có thể là local reply do proxy |
| `response_flags` | Nhóm lỗi/điều kiện proxy phân loại | Code và semantics phụ thuộc version |
| `response_code_details` | Lý do cụ thể ở HTTP layer | Không phải root cause cuối cùng |
| `upstream_transport_failure_reason` | Lỗi transport/TLS upstream nếu cung cấp | Có thể rỗng dù lỗi tồn tại |
| `connection_termination_details` | Chi tiết đóng downstream connection khi hỗ trợ | Không phải mọi lỗi có trường này |
| `duration`, `upstream_service_time` | So thời gian tổng và backend | Field semantics phụ thuộc timing/logging |
| `bytes_received`/`bytes_sent` | Khối lượng traffic quan sát | Không thay packet trace |
| `request_id`, trace ID | Ghép request giữa các hops | Có thể vắng hoặc bị thay |
| `route_name` | Route thực được match | Không chứng minh backend đã nhận |

### 6.1. Ví dụ log dạng JSON có chọn lọc

~~~json
{
  "ts": "2026-12-08T02:10:03.200Z",
  "pod": "web-7a",
  "proxy_direction": "outbound",
  "request_id": "req-abc",
  "authority": "api.shop.svc.cluster.local:8080",
  "protocol": "HTTP/2",
  "upstream_cluster": "outbound|8080||api.shop.svc.cluster.local",
  "upstream_host": "10.244.2.21:8080",
  "response_code": 503,
  "response_flags": "UC",
  "response_code_details": "upstream_reset_before_response_started{connection_termination}",
  "upstream_transport_failure_reason": "",
  "duration_ms": 33
}
~~~

**Đây là log minh họa**, không phải dữ liệu thực hay cam kết các string sẽ được tạo nguyên văn bởi mọi phiên bản Envoy. Cần xác minh cụ thể log format, protocol và flags thực từ cluster.

### 6.2. Cách đọc thận trọng log mẫu

- Proxy **web outbound** là bên ghi 503, không nhất thiết ứng dụng api trả 503.
- `UC` có thể biểu diễn upstream connection termination trong Envoy; nó không tự chỉ ra ai ở tầng ứng dụng chủ động đóng.
- `upstream_host=10.244.2.21:8080` là endpoint mà proxy chọn trong context; để xác định đó là Pdst/ztunnel/gateway hay app trực tiếp phải xem mesh topology.
- Details **before response started** gợi ý chưa có upstream response headers; cần log phía đích và handshake/connection traces.
- `duration_ms=33` không tự là TCP timeout; ngắn như vậy có thể do close/reset, policy, TLS hoặc race.

## 7. Response flags Envoy thường gặp và giới hạn diễn giải

Bảng sau mô tả **cách hiểu tham khảo**, không coi tất cả flags có mặt/giữ nguyên semantics ở mọi bản Envoy, Istio hoặc proxy khác:

| Flag | Nhóm hiện tượng thường gắn với Envoy | Việc cần đối chiếu |
| --- | --- | --- |
| `UF` | Upstream connection failure | TCP connect, TLS handshake, endpoint/listener |
| `UC` | Upstream connection termination | Remote close/RST, connection reuse, drain |
| `UR` | Upstream remote reset (ở một số phiên bản/logging) | RST_STREAM hay connection, proxy hop kế tiếp |
| `URX` | Upstream retry limit exceeded | Per-try timeout, reset/circuit breaker, attempt count |
| `UH` | No healthy upstream | Cluster endpoints/health/outlier, discovery |
| `UO` | Upstream overflow/circuit breaker | Connection pool, pending requests, resource limits |
| `UT` | Upstream request timeout | Route/per-try timeout, deadline, backend latency |
| `DC` | Downstream connection termination | Client/proxy downstream disconnect và timeline |
| `LR` | Local reset | Proxy tự chấm dứt request/connection; xem details |
| `NR` | No route configured/matched | Host/:authority/path/route config |
| `NC` | Upstream cluster not found | Cluster discovery/routing config |
| `DPE` | Downstream protocol error | HTTP parser, H1/H2 framing, client/proxy protocol |
| `UPE` | Upstream protocol error | Backend/proxy upstream framing/headers |
| `FI` | Fault injection/filter induced failure khi có | Fault policy/filter config và logs |

**Không học thuộc flag rồi dừng điều tra.** Một flag là cách proxy **phân loại hiện tượng tại chính nó**. Cần `response_code_details`, transport failure, route/cluster/host, các logs hai phía và đúng phiên bản proxy.

### 7.1. Trường nào quan trọng hơn HTTP 503?

`response_code` chỉ báo code phía downstream thấy; `response_flags` + `response_code_details` thường giúp biết **local reply hay upstream failure**. Ví dụ hai HTTP 503 có thể khác hoàn toàn:

- `no_healthy_upstream`: có thể không chọn được backend.
- `upstream_reset_before_response_started`: proxy đã chọn một upstream path nhưng có sự kiện reset/termination trước headers.
- `via_upstream` hoặc details khác biểu diễn response bình thường từ upstream, nếu có.

### 7.2. Flags không phải mã TCP hoặc gRPC

`UC` không phải TCP flag; `URX` không phải gRPC status. **Đừng nối trực tiếp một code Envoy với một packet RST** nếu chưa có bằng chứng trên dây. Cũng không suy gRPC status 14 nhất định tương ứng với `UC`: mapping phụ thuộc protocol, filters và proxy behavior.

## 8. Reset ở proxy nguồn và proxy đích: ghép log đúng chiều

Giả sử web outbound proxy Psrc báo:

~~~text
Psrc outbound:
  req=req-abc upstream=10.244.2.21:8080
  response=503 flags=UC
  details=upstream_reset_before_response_started{connection_termination}
~~~

Cần truy vết tới proxy bên đích hoặc next hop tương ứng:

| Psrc báo | Pdst báo ở cùng thời điểm/flow | Giả thuyết tăng/giảm |
| --- | --- | --- |
| `UC`, before headers | Pdst không có HTTP access log | Có thể lỗi TCP/TLS trước HTTP parsing; hoặc log tắt/sampling/sai instance |
| `UF` | Pdst không thấy connection | Có thể route/firewall/connect trước Pdst |
| `UC` | Pdst có downstream disconnect/log local reset | Có thể Pdst đóng stream/connection; cần phân biệt trigger |
| `UR` | Pdst báo upstream reset tới app | Có thể lỗi chặng Pdst→app dẫn tới Pdst xử lý downstream |
| `UT` | Pdst backend xử lý lâu nhưng chưa headers | Phân biệt timeout budget của hai proxy |
| `UH` | Pdst không nhận request | Psrc cluster không healthy / không chọn peer |
| Không có log Psrc | Pdst có request | Có thể request theo path khác, log bị thiếu, source không injected |

**Không có access log Pdst chưa chắc Pdst không nhận TCP**: TLS handshake có thể fail trước HTTP logging, log có thể bị disable/sampled, proxy instance/route sai, hoặc request được xử lý bởi waypoint/gateway khác.

### 8.1. Cùng request ID vẫn cần ghép địa chỉ/connection

Request ID có thể được truyền qua `x-request-id` hoặc trace headers, nhưng có thể bị thay, không tồn tại hoặc bị cắt trước HTTP headers. Cần ghép cùng time window, upstream host/port, downstream peer identity và connection/stream context. Không in headers chứa auth tokens trong báo cáo.

### 8.2. Không chỉ so số lượng HTTP errors

Psrc có thể retry upstream trước khi trả một downstream response. Một request client có thể tạo **nhiều attempts tới nhiều endpoints**, trong khi mỗi proxy đích log một attempt. Vì vậy số access logs Psrc/Pdst không luôn bằng nhau. Xem attempt count, response flags, retry policy và logs theo endpoint.

### 8.3. Hai proxy có thể đặt timeout khác nhau

Một proxy nguồn có per-try timeout 1 giây trong khi destination backend có read timeout 5 giây. Khi Psrc cancel upstream request ở giây thứ 1, Pdst có thể ghi downstream reset/disconnect, còn backend vẫn xử lý. Đây là chuỗi **proxy nguồn timeout trước → proxy đích quan sát client rời**, không chứng minh backend đã chủ động reset.

## 9. Lỗi HTTP/1.1, HTTP/2, h2c và gRPC giữa các proxy

Một mesh có thể nhận HTTP/1.1 từ ứng dụng nguồn, chuyển thành HTTP/2 hoặc HTTP/1.1 ở chặng mesh, rồi lại nối HTTP/1.1 tới backend. Protocol trên **mỗi hop** có thể khác nhau:

~~~text
App web -- HTTP/1.1 --> Psrc -- mTLS + H2 --> Pdst -- HTTP/1.1 --> Api

App gRPC -- h2c --> Psrc -- mTLS + H2 --> Pdst -- h2c --> gRPC server
~~~

Nếu có protocol mismatch, reset có thể đến từ parser, handshake hoặc backend đóng kết nối. **Không mặc định mọi gRPC flow trong mesh luôn có H2 end-to-end theo cùng một connection.**

### 9.1. Những điểm có thể sai

| Điểm cấu hình/đường gói | Cơ chế lỗi | Dấu hiệu |
| --- | --- | --- |
| Client gửi HTTP/2 prior knowledge tới server H1 | Backend không hiểu H2 preface | Parser/protocol error, close/RST |
| Proxy nghĩ upstream là HTTP/2 nhưng backend chỉ H1 | Protocol selection/upgrade sai | `UPE`, upstream reset/truncated response |
| h2c (cleartext H2) bị hiểu thành H1 | ALPN không áp dụng vì không có TLS | 400/505, parser error, GOAWAY/RST_STREAM |
| TLS ALPN chọn `http/1.1` nhưng app cần H2 | gRPC H2 requirement không đáp ứng | gRPC transport error / protocol mismatch |
| HTTP/1 header hoặc H2 pseudo-headers không hợp lệ | HTTP parser reject | DPE/UPE hoặc local reply |
| gRPC bị HTTP proxy chuyển đổi không phù hợp | Trailers/content-type/method bị thay | HTTP 200 nhưng grpc-status lỗi/không hợp lệ |
| H2 connection có max concurrent streams thấp | Stream queue/backpressure/reset | RESOURCE_EXHAUSTED, reset/timeout tùy implementation |
| H2 header list size/frame/flow-control vi phạm | Protocol-level stream/connection error | RST_STREAM/GOAWAY với error code |

### 9.2. H2, h2c và ALPN

- **HTTP/2 over TLS:** ALPN thường thương lượng token `h2`; `http/1.1` là protocol khác.
- **h2c:** HTTP/2 cleartext, có thể dùng prior knowledge hoặc upgrade; ALPN TLS **không hoạt động cho chặng cleartext**.
- **gRPC chuẩn trên HTTP/2:** cần HTTP/2 framing và trailers/status semantics phù hợp. Nếu proxy chỉ hỗ trợ H1 cho upstream, giao tiếp gRPC thường thất bại trừ khi có thành phần chuyển đổi tương thích.
- **Protocol sniffing/auto detection:** proxy có thể tự nhận diện HTTP hay TCP dựa trên dữ liệu/port naming; mTLS, encryption hoặc stream không chuẩn có thể khiến nhận diện khác mong đợi.

Khi điều tra, đọc **Service port name/appProtocol**, proxy listener/cluster protocol config và request logs. Không đổi một cách máy móc port name thành `http` hoặc `grpc` khi không biết proxy/version và backend protocol.

### 9.3. HTTP/2 RST_STREAM không đồng nghĩa socket TCP reset

Nếu backend proxy gửi `RST_STREAM(CANCEL)` cho stream ID 17, các streams ID 19/21 trên cùng TLS connection có thể tiếp tục. Pcap chỉ lọc TCP `rst` sẽ **không thấy H2 stream reset**. Với H2 trong mTLS, frames bị mã hóa; cần proxy/HTTP2 debug telemetry thay vì trông chờ decode plaintext trong pcap thông thường.

### 9.4. GOAWAY lúc rollout có phải lỗi?

Không nhất thiết. Khi proxy drain, nó có thể phát `GOAWAY` để yêu cầu peer ngừng tạo streams mới trên connection đó. Một client/retry-aware proxy có thể tạo connection mới và tiếp tục request. Chỉ gọi là incident khi gắn được **reset/unprocessed streams/user errors** vào thời điểm drain và có bằng chứng client retry/timeout handling kém.

## 10. TLS/mTLS giữa hai proxy: tách từng handshake

Một call có thể có ba TLS contexts khác nhau:

~~~text
App web --> Psrc:
  HTTP plain / TLS do app tự thực hiện / intercepted stream

Psrc --> Pdst:
  Mesh mTLS with workload identity, SNI, ALPN, peer verification

Pdst --> App api:
  Plaintext local HTTP, TLS origination/passthrough, or app mTLS
~~~

Không suy mọi connection là end-to-end TLS do application thiết lập. Trên sidecar mesh phổ biến, mTLS của **proxy-to-proxy** có thể khác TLS mà ứng dụng tự sử dụng.

### 10.1. Nguyên nhân handshake fail theo phía

| Vấn đề | Chặng thường liên quan | Bằng chứng quan sát |
| --- | --- | --- |
| Trust root/CA mismatch | Psrc↔Pdst mesh mTLS hoặc proxy↔app TLS | TLS alert, transport failure reason, cert chain |
| SNI không khớp virtual host/cert | Proxy upstream TLS | Handshake failure, routing/SAN mismatch |
| SAN/peer identity không được chấp nhận | mTLS auth/trust | Proxy identity/verification log |
| Client cert thiếu hoặc expired | mTLS handshake | TLS alert, secret/cert status |
| TLS protocol/cipher không tương thích | TLS connection setup | Handshake negotiation failure |
| ALPN không chọn `h2` | gRPC/H2 over TLS | Protocol negotiation, gRPC transport error |
| Plaintext tới listener TLS | Client→proxy hoặc proxy→backend | Wrong version/record type, disconnect/reset |
| TLS tới plaintext listener | Proxy→backend | Parser error/connection close |
| Cert rotation/drain không đồng bộ | Proxy side mới/cũ | Time-correlated intermittent handshake failures |

**Mỗi hướng cần biết ai là TLS client và ai là TLS server.** Ở chặng Psrc→Pdst, Psrc thường là TLS client, Pdst TLS server; ở Pdst→app nếu origination TLS thì vai trò đổi theo chặng.

### 10.2. TLS fatal alert khác lỗi authorization HTTP

Một peer có thể hoàn tất mTLS handshake nhưng sau đó bị **mesh authorization policy** từ chối request ở layer HTTP/identity, tạo 403 hoặc reset tùy filter. Ngược lại, handshake fail do certificate chưa đạt tới HTTP authorization. Đọc thứ tự **TCP established → TLS negotiated → HTTP headers/filter decision**.

### 10.3. Không dùng openssl từ toolbox để chứng minh mesh mTLS

Một lệnh `openssl s_client` từ debug container có thể không mang **workload certificate/identity** mà Psrc sử dụng, hoặc bypass sidecar interception. Nó có thể fail trong khi proxy-to-proxy mTLS vẫn khỏe, hoặc succeed theo đường khác. Dùng để kiểm tra một **TLS endpoint xác định** với quyền, nhưng không thay thế logs/cert state của proxy thật.

### 10.4. Lệnh TLS có giới hạn nếu endpoint và CA phù hợp

~~~bash
# Chỉ dùng với TLS listener được phép, đúng hostname/certificate.
# Không có client certificate thì KHÔNG tái hiện mTLS proxy-to-proxy.
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1 \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

**Không dùng `curl -k` hoặc tắt peer verification làm phép đo chính**. Nếu không có CA phù hợp, báo đây là giới hạn phép thử thay vì tuyên bố backend cert sai.

## 11. Timeout, retry và cancellation tạo chuỗi reset liên hoàn

Nhiều incidents có logic nhân-quả như sau:

~~~text
T0 App web gửi request qua Psrc
T1 Psrc mở upstream attempt 1 tới Pdst
T2 Backend api đang xử lý chậm
T3 Psrc per-try timeout / app deadline hết hạn
T4 Psrc hủy stream upstream (H2 RST_STREAM/CANCEL)
T5 Pdst ghi downstream remote reset / disconnect
T6 Api hoàn tất công việc nhưng reply không còn nơi nhận
T7 App web báo DEADLINE_EXCEEDED hoặc 504
~~~

Ở đây **Pdst log downstream reset không chứng minh Pdst gây ra lỗi đầu tiên**. Hủy stream của Psrc hoặc client deadline có thể là sự kiện gốc dẫn đến Pdst quan sát downstream disconnect.

### 11.1. Xếp thứ tự các ngân sách thời gian

Giả sử:

| Timer | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Application gRPC deadline | 2 s | Client có thể cancel sau 2 s |
| Psrc route timeout | 5 s | Proxy có thể hủy request theo route policy |
| Psrc per-try timeout | 1 s | Một upstream attempt |
| Pdst upstream request timeout | 10 s | Proxy đích chờ app theo policy |
| Pdst/mesh idle timeout | 60 s | Không có activity/progress theo semantics riêng |

Nếu attempt đầu bị hủy ở 1 s và retry, Pdst có thể log nhiều cancels cho một app request. Nếu client deadline hết ở 2 s, chuỗi errors ở sau đó có thể do **downstream client đã cancel**, không phải Pdst timeout 10 s.

Các con số là **ví dụ**; phải xem active proxy configs và thời gian thực tế. Không mặc định route timeout/per-try timeout áp dụng identically cho streaming gRPC và unary HTTP; hành vi có ngoại lệ theo proxy/version/config.

### 11.2. Retry có thể khuếch đại errors và phá tính idempotent

Retry sau reset/connect failure có thể tạo nhiều attempts và thêm tải vào backend. Với POST/thao tác ghi không idempotent, retry có thể **lặp side effects** nếu upstream đã xử lý request trước khi connection reset. Không tăng retry count hoặc bật retry-all theo suy đoán. Cần đối chiếu idempotency, request IDs và attempt counts.

### 11.3. Idle timeout khác request deadline

- **Connection idle timeout:** có thể áp khi connection không có active streams/requests.
- **Stream idle timeout:** đo khoảng không có activity/progress trên stream, tùy HTTP/2 proxy.
- **Route request timeout:** có thể là ngân sách end-to-end cho HTTP request.
- **gRPC deadline:** thuộc application RPC, có thể được truyền qua metadata nhưng proxy/sidecar vẫn có timers riêng.
- **TCP keepalive:** probes ở TCP layer, không đảm bảo một HTTP/gRPC stream đang tạo tiến độ.

Một streaming gRPC có các khoảng idle dài hợp lệ có thể bị proxy stream idle reset nếu cấu hình chưa tương thích. Không giải quyết bằng cách tắt mọi timeout; đánh giá heartbeat, semantics stream và security/resource caps.

## 12. Connection pool, stale keepalive, max streams và circuit breaker

Một Envoy proxy thường dùng **pool** để tái sử dụng các upstream TCP/TLS connections. Điều này hiệu quả nhưng tạo các race khi peers đóng idle connection hoặc drain.

### 12.1. Stale connection reuse

~~~text
Psrc giữ idle upstream connection trong pool
Pdst đóng idle connection (FIN hoặc GOAWAY)
Psrc gần như đồng thời tái sử dụng connection cũ
Request mới có thể gặp close/reset trước headers
Psrc ghi upstream connection termination
~~~

Không phải mọi trường hợp là lỗi mạng: có thể là **idle timeout không đồng bộ, close/reuse race hoặc drain**. Cần xem timeline FIN/GOAWAY, pool reuse stats, proxy uptime/restarts và retry config. Một vài lỗi ngẫu nhiên khi connections hết hạn khác với một đợt lỗi liên tục do chứng chỉ sai.

### 12.2. Upstream overflow

`UO` hoặc stats về circuit breaker/pending overflow có thể cho thấy **connection pool/queue/resources đạt ngưỡng**. Không nhất thiết là socket TCP bị reset trên đường. Đọc cluster pending requests, active connections, requests overflow, CPU/memory/worker saturation, upstream health và retry storms.

### 12.3. Max concurrent streams

H2 hỗ trợ multiplexing nhưng có giới hạn số streams đồng thời do mỗi peer quảng bá/thực thi. Nếu proxy/ứng dụng vượt quá giới hạn hoặc flow control backpressure, có thể queue, từ chối streams, tăng latency hoặc reset. Đừng xem số TCP connections ít là bằng chứng ít requests; một TCP connection có thể phục vụ nhiều streams.

### 12.4. Outlier detection và unhealthy endpoints

Một chuỗi failures có thể khiến proxy tạm loại một endpoint khỏi load balancing. Từ đó Psrc bắt đầu log `UH` hoặc `no_healthy_upstream` dù endpoint còn trong Kubernetes EndpointSlice. Cần xem outlier ejection, active health checks, subset routing, xDS endpoint set và config của đúng proxy.

## 13. Deploy drain, preStop, readiness và termination race

Trong rolling update, một backend hoặc sidecar có thể bắt đầu draining trong khi client vẫn giữ long-lived connections:

~~~text
T0 Pod api-b marked terminating / readiness changes
T1 EndpointSlice/control plane propagates updates
T2 Psrc has existing TCP/H2 pool connection to api-b
T3 Pdst enters drain, may send GOAWAY / close idle connection
T4 App api exits or closes listener
T5 New/old streams encounter reset depending on timing
~~~

Kubernetes readiness và EndpointSlice propagation **không đóng ngay mọi kết nối đã được thiết lập**. Cần xem `terminationGracePeriodSeconds`, `preStop`, sidecar shutdown ordering, Envoy drain behavior, retry handling và ứng dụng server graceful shutdown.

### 13.1. Dấu hiệu drain thường gặp

- H2 `GOAWAY` với last stream ID phù hợp.
- Connection close/RST gần sát thời điểm deploy/Pod termination.
- `upstream_reset_before_response_started` tăng khi pool đang tái dùng upstream cũ.
- Proxy uptime vừa reset hoặc sidecar Pod restart count tăng.
- Backend Pod Ready thay đổi, nhưng một số long-lived streams còn trên connection cũ.

**Không kết luận “GOAWAY = lỗi”**. Drain có thể được xử lý bình thường. Cần chứng minh request user-visible thực thất bại và cơ chế retry/graceful shutdown không đủ.

### 13.2. Không restart sidecar để “chữa reset” trước khi lưu bằng chứng

Restart proxy/Pod có thể xóa pooled connections và tạm giảm symptom, nhưng đồng thời mất dấu timeline, gây thêm resets và che nguyên nhân. Trước thay đổi, lưu config/stats/logs, xem bản phát hành proxy và điều kiện rollout, có owner và rollback.

## 14. Trường hợp proxy chủ động từ chối chứ không phải upstream reset

Một request có thể bị **Psrc/Pdst tự từ chối** ngay khi đọc headers/policy, không phải remote backend reset:

| Loại policy/filter | Hiện tượng | Dấu vết cần xem |
| --- | --- | --- |
| Authorization/RBAC deny | HTTP 403 hoặc reset/local reply tùy filter | Authz filter, workload identity, principal |
| Rate limiting | HTTP 429, local reply, có thể reset tùy config | Rate-limit service/log, tokens/counters |
| WAF/ext_authz | Local reject/timeout | External authorization upstream, filter chain |
| Route not found | `NR`, 404/503 tùy config | Host/:authority, path, SNI, routes |
| Cluster not found | `NC` | Active xDS cluster/routing config |
| Payload/header limit | 413/431 hoặc parser rejection | Header size/body limit, details |
| HTTP protocol parsing failure | `DPE`/`UPE` hoặc H2 reset | Request/response headers framing |
| Fault injection | Delays/aborts do policy | Fault config và feature flag |

**Một HTTP 503 không tự có upstream network connection**. Nếu proxy tạo local reply trước khi chọn cluster/endpoint, packet capture ở backend sẽ không thấy HTTP request, và đây có thể là điều hợp lý. Trước khi đi tìm SYN drop, kiểm tra **response flags/details và active route**.

### 14.1. Server trả HTTP 503 khác proxy tạo HTTP 503

Nếu upstream server trả 503 hợp lệ qua HTTP, proxy có thể chuyển nguyên code xuống downstream, đôi khi details hiển thị như response from upstream; nếu proxy thiếu healthy endpoint hoặc connect fail, nó có thể tạo **local 503**. Cần so backend access logs và response_code_details. Chỉ nhìn status không phân biệt được.

### 14.2. Authz lỗi sau mTLS handshake

Peer identity có thể hợp lệ về certificate nhưng không được policy cho gọi method/namespace cụ thể. Điều này là **authorization**, không phải TLS handshake failure. Đừng xoá hoặc hạ mTLS mode chỉ vì nhận 403/reset ở filter.

## 15. Lệnh đọc Kubernetes logs và proxy config theo đúng phía

Những lệnh dưới chỉ thu **bằng chứng**; xác minh context, namespace, pod name/container name và quyền RBAC trước. Ví dụ dùng mô hình **Istio sidecar có Envoy**; cluster ambient hoặc mesh khác có cách xem proxy khác. Nếu container `istio-proxy` không tồn tại, **không suy mesh hỏng** — có thể đây là ambient/waypoint hoặc sidecar không injected.

### 15.1. Xác nhận hai Pods và containers

~~~bash
# Không tạo/sửa tài nguyên.
kubectl config current-context
kubectl -n shop get pods -o wide

# Kiểm tra container names và owner từ Pod spec.
kubectl -n shop get pod web-7a -o yaml
kubectl -n shop get pod api-a -o yaml

# Service/EndpointSlice backend metadata.
kubectl -n shop get svc api -o wide
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
~~~

Giữ output tối thiểu, không xuất env/token/secret volumes lên kênh công khai. `Pod Ready` không chứng minh Envoy active cluster config đã đồng bộ với endpoint set.

### 15.2. Đọc log outbound proxy tại nguồn

~~~bash
# Chỉ khi pod có sidecar tên istio-proxy.
# Giới hạn 10 phút / 200 dòng, không tail -f vô hạn.
kubectl -n shop logs web-7a \
  -c istio-proxy --since=10m --tail=200
~~~

Lọc theo time window, request ID, upstream cluster/host, `response_flags`, response details. Nếu mặc định log format không có những trường đó, **đừng bịa giá trị**; xin quyền dùng telemetry sẵn có hoặc quy trình chỉnh access-log có phê duyệt.

### 15.3. Đọc log inbound proxy tại đích

~~~bash
kubectl -n shop logs api-a \
  -c istio-proxy --since=10m --tail=200

# Application log để xác định request có đến app chưa.
kubectl -n shop logs api-a \
  -c app --since=10m --tail=200
~~~

Ghép mốc UTC, request ID và endpoint. Lưu ý một Service có thể chọn **api-b** thay vì `api-a`; không xem thiếu request trong log api-a là Pdst không nhận khi traffic thực sang Pod khác.

### 15.4. Xem active proxy config nếu có istioctl và được phép

~~~bash
# Syntax/vùng hỗ trợ tùy phiên bản Istio.
istioctl proxy-status

istioctl proxy-config listeners web-7a -n shop
istioctl proxy-config routes web-7a -n shop
istioctl proxy-config clusters web-7a -n shop
istioctl proxy-config endpoints web-7a -n shop

# Đối chiếu inbound phía backend.
istioctl proxy-config listeners api-a -n shop
istioctl proxy-config clusters api-a -n shop
~~~

Các lệnh này thường để **đọc config/diagnostics** nhưng có thể gọi admin endpoints thông qua control channel. Chúng cần phiên bản/cú pháp phù hợp và quyền; không tự động thành công ở ambient mesh hoặc proxy khác Envoy. Không dump toàn bộ secrets/config chứa material nhạy cảm; nếu cần kiểm tra certificate expiration, sử dụng công cụ/status được phép **mà không chia sẻ private key**.

### 15.5. Đừng chạy config dump “sau khi lỗi qua lâu” rồi tái dựng sự kiện như chắc chắn

XDS config có thể thay theo service discovery, endpoints, cert rotation và rollout. Một config dump hiện tại chỉ cho thấy **trạng thái hiện tại**, không chứng minh giá trị active lúc incident nếu chưa có snapshots/audit logs. Trong báo cáo ghi thời điểm lấy và proxy version.

## 16. Các phép thử TCP/HTTP/TLS có giới hạn tại đúng nguồn

Nếu cần tái hiện request từ source Pod đã được cho phép, dùng `kubectl exec` hoặc ephemeral với caveat về UID/cert/mesh path. Các lệnh tạo request thật, nên chỉ dùng endpoint an toàn và số lần ít.

### 16.1. cURL phân biệt HTTP/1.1 với HTTP/2

~~~bash
# Trong container được phép và có curl build hỗ trợ.
# Endpoint là giả định, thay bằng endpoint thật được phép.
curl --http1.1 \
  --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  https://api.example.test/health

curl --http2 \
  --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} remote=%{remote_ip} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`--http2` cần cURL build hỗ trợ HTTP/2, và kết quả **phải kiểm tra negotiated protocol/ALPN** thay vì mặc định request chắc chắn được H2. Với TLS, cURL có thể fallback tùy server; với h2c có option khác (`--http2-prior-knowledge`) và phải chắc backend hỗ trợ trước khi gửi.

**Không gửi payload gây tác dụng phụ** hoặc mở nhiều connections để “xem reset có tăng không” nếu không có phê duyệt.

### 16.2. Giữ SNI/Host khi thử một IP đã biết

~~~bash
# Chỉ ví dụ HTTPS endpoint thật có cert cho hostname này.
curl --resolve api.example.test:443:198.51.100.20 \
  --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`--resolve` gán DNS mapping cho hostname:port cụ thể nhưng giữ hostname URL cho SNI/Host và TLS verification. Tuy nhiên **không bỏ qua** service mesh interception hoặc mTLS identity; debug process có thể chạy theo path khác app.

### 16.3. Ghi timings nhưng không coi đó là dấu RST

~~~bash
curl --connect-timeout 3 --max-time 10 \
  --silent --show-error --output /dev/null \
  --write-out 'connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.test/health
~~~

`time_connect`, `time_appconnect` và `time_starttransfer` là timings của **cURL process/socket path**. Trong transparent proxy/mTLS mesh, đó không phải chắc chắn durations của remote sidecar-to-sidecar handshake. Ghép Envoy upstream connect/handshake telemetry mới có kết luận.

### 16.4. gRPC cần công cụ/trailer đúng

Nếu có `grpcurl` hoặc gRPC diagnostic client được tổ chức duyệt, chọn endpoint/service/method và credentials hợp lệ. `grpcurl` không mặc định thay thế được client application có mTLS/token/deadline khác; nhiều gRPC servers không bật reflection. Với gRPC, ghi **grpc-status, grpc-message, deadline, H2 reset/GOAWAY và peer identity** — HTTP status 200 riêng lẻ có thể đi cùng `grpc-status != 0`.

### 16.5. Không dùng thử nghiệm bypass mesh để tuyên bố mesh khỏe

Một request gửi thẳng PodIP có thể bỏ qua Service name, route/authority, mTLS policy hoặc waypoint. Nếu PodIP-direct OK còn Service VIP fail, có thể nghi Service/mesh routing, nhưng cũng phải xét **Host/SNI/protocol** và active route. Cần so cùng request semantics trước khi quy nguyên nhân.

## 17. Packet capture: xác định reset thuộc TCP hay HTTP/2 stream

Packet capture là một nguồn quan trọng để **chứng minh packet TCP thực xuất hiện tại interface/thời điểm nào**, nhưng trong service mesh còn nhiều giới hạn: TLS/mTLS mã hóa H2 frames, traffic có thể đi vòng qua sidecar/ztunnel, CNI thay IP theo DNAT/SNAT và các proxy có thể tạo connections riêng.

### 17.1. Vẽ điểm capture trước khi chạy

~~~text
Pod web (source)                  Network                    Pod api (destination)
+--------------------+                                     +-----------------------+
| Application         |                                     | Application           |
|  point A: local app |                                     | point F: local app    |
|        |            |                                     |     ^                 |
|        v            |                                     |     |                 |
| Psrc outbound       |                                     | Pdst inbound          |
|  point B: upstream  |-- point C: node/underlay ---------->| point D: downstream   |
+--------------------+                                     +-----------------------+
                                    ^ 
                             gateway/ztunnel?
                                    |
                             point E if exists
~~~

**Điểm A/F** có thể là loopback/Unix socket hoặc transparent interception, không nhất thiết một NIC bình thường. **Điểm B/D** có thể là TCP/TLS connection proxy-to-proxy. Nếu có gateway/ambient mesh, cần bổ sung các hops. Phải đối chiếu actual CNI/mesh topology và namespace trước khi chọn interface capture.

### 17.2. TCP RST filter không thấy RST_STREAM

~~~bash
# Chỉ ví dụ trên interface hợp lệ, khi đã được cấp quyền.
# Có giới hạn 10 giây hoặc 100 packets, snaplen hẹp.
sudo timeout -s INT 10 tcpdump -ni eth0 -c 100 -s 128 \
  'tcp and host 10.244.2.21 and (tcp[tcpflags] & tcp-rst != 0)'
~~~

Lệnh này có thể thấy TCP RST trên network, nhưng **không bắt HTTP/2 RST_STREAM đã được TLS mã hóa**. Nếu stream bị reset trong một connection H2 vẫn còn, có thể không có TCP RST nào. Cần proxy HTTP/2 telemetry, access log details hoặc capture/decode ở một điểm có quyền truy cập plaintext được phép.

### 17.3. Khi capture ở underlay chỉ có NodeIPs

Với VXLAN/Geneve/IP-in-IP hoặc các đường overlay, outer packet có thể mang **node IP**, inner traffic có PodIP/proxy port. BPF filter theo PodIP tại physical NIC có thể không match. Cũng có thể traffic same-node hoàn toàn không rời node; **vắng traffic không tự là lỗi**. Chọn đúng tunnel/virtual interface theo CNI được dùng.

### 17.4. RST source IP chưa chắc chứng minh process nào gửi

Một TCP RST mang source IP đích có thể do remote kernel, proxy/sidecar, SNAT/connection tracking hoặc middlebox tạo/tái viết. NAT và sidecar có thể đổi 4-tuple. Ghép **RST sequence, TTL/hop context, hai điểm capture, socket logs và process lifecycle** để xác định origin; không chỉ nhìn IP trong một pcap.

### 17.5. SYN/SYN-ACK/RST giúp tách connect fail và post-connect reset

- **SYN không tới peer:** nghi routing/ACL/CNI, nhưng kiểm tra capture loss trước.
- **SYN tới peer, có RST:** nghi no-listener/active rejection hoặc middlebox, đối chiếu peer listener.
- **TCP established, sau đó TLS alert/close:** nghi TLS/protocol config hoặc policy trước HTTP.
- **TCP established và H2 stream reset:** có thể không có TCP RST; cần stream-level data.
- **HTTP response headers đã gửi, sau đó body bị cắt:** nghi reset giữa stream, deadline, flow control hoặc upstream close.

### 17.6. Giới hạn kỹ thuật và an toàn

Không capture cả mesh plaintext full payload trên production khi chỉ cần TCP flags, không chạy `tcpdump -i any` vô hạn và không tự thêm `NET_ADMIN`/`NET_RAW`/privileged container. Snapshot ngắn và filter hẹp giảm data exposure, CPU load và pcap dropped packets. Ghi `packets dropped by kernel` nhưng biết rằng NIC/driver/SPAN còn có thể drop trước collector.

## 18. Ma trận ghép bằng chứng: lỗi thuộc proxy nào?

Một báo cáo đáng tin phải có **tối thiểu hai nguồn độc lập** khi quy trách nhiệm cho một chặng. Dùng ma trận sau để xác định phép kiểm tiếp theo, không dùng làm kết luận tuyệt đối:

| Quan sát nguồn | Quan sát phía đích | Giả thuyết có cơ sở | Cần loại trừ |
| --- | --- | --- | --- |
| Psrc `NR`/no route | Không có request phía Pdst | Psrc route/Host/:authority match sai | Mesh gateway khác, log sampling |
| Psrc `UH` | Kubernetes endpoints Ready | Proxy discovery/health/subset bị lệch | Outlier ejection, stale xDS |
| Psrc `UF` + connect refused | Pdst no listener hoặc restart | Proxy-to-proxy connect fail | Route, IP/port, RST from middlebox |
| Psrc `UF` + transport failure TLS | Pdst TLS alert/cert log | mTLS/SNI/SAN/trust mismatch | Config/cert rotation, app-level TLS |
| Psrc `UC` before headers | Pdst close/GOAWAY lúc drain | Idle pool reuse/drain race | Backend/local reset, policy |
| Psrc `UR` | Pdst inbound protocol reject | H2/H1/headers mismatch | Peer/mesh version/route |
| Psrc `UT` tại 1 s | Pdst còn chờ backend | Psrc timer/cancel đầu tiên | Clock skew, retry attempt |
| Psrc `URX` | Pdst nhiều attempts | Retry budget exhausted | Retry amplification, backend overload |
| Psrc `UO` | Pdst ít/không nhận attempts | Circuit breaker/queue saturation tại Psrc | Cluster stats, worker capacity |
| Psrc HTTP 503 với local reply | Pdst không thấy request | Psrc filter/route/circuit breaker | Gateway route, logging disabled |
| Psrc downstream `DC` | Pdst sau đó log downstream cancel | Client/app web đã ngắt hoặc deadline | Chuỗi sự kiện, retries |
| Psrc status 200 | Client gRPC error | gRPC trailers/stream reset/protocol | Không chỉ đọc HTTP status |
| Pdst upstream reset tới app | App log nhận request/abrupt close | Chặng Pdst→app/protocol/timeout | App shutdown, worker/crash |

**Nếu quan sát không khớp**, đừng “chọn hàng gần nhất” để chữa. Xác minh cùng request/attempt, proxy instance thực, time window, connection ID và log format/version.

### 18.1. Khi Psrc không thấy Pdst log

Có bốn nhóm khả dĩ:

1. **Không đến Pdst:** connect failure, route/firewall, wrong endpoint IP/port.
2. **Có đến TCP/TLS nhưng chưa HTTP:** mTLS handshake fail, parser reject trước HTTP access logging.
3. **Đến một Pdst khác:** Service chọn endpoint khác, waypoint/gateway hoặc retry.
4. **Đã đến nhưng thiếu telemetry:** access log disabled, sampling, log drop, clock skew, output được filter sai.

Chỉ khi có transport/capture evidence thích hợp mới gọi là “packet không tới đích”.

### 18.2. Khi cả hai proxy ghi reset ngược nhau

Psrc có thể ghi **upstream remote reset**, Pdst ghi **downstream remote disconnect** cho một chuỗi cancellation do application client deadline, hoặc Pdst thực sự reset trước khiến Psrc phản ứng. Quy trách nhiệm cần **mốc event đầu tiên + stream/connection ID + reset reason**, không phải chỉ so từ “upstream/downstream”.

### 18.3. Khi log Pdst có request nhưng app không có

Xem Pdst local reply filter, authentication/authorization, downstream HTTP parser, mTLS/route mismatch, hoặc Pdst→app connect/reset. **App không log** cũng có thể do app access logging không bao phủ request/worker crash, nên không tự xác định Pdst drop packet.

## 19. Quy trình phân tích sự cố từ hai phía trong chín bước

### Bước 1 — Đóng khung triệu chứng và phạm vi

Ghi lỗi gốc client: `ECONNRESET`, `connection reset by peer`, HTTP 503/504, gRPC UNAVAILABLE/DEADLINE_EXCEEDED, TLS handshake error. Ghi URL/method, protocol, time UTC, app source/destination, số requests ảnh hưởng, liệu lỗi tập trung theo node/endpoint/rollout không.

### Bước 2 — Vẽ tất cả proxy hops và directions

Liệt kê Psrc outbound, Pdst inbound và gateway/waypoint/ztunnel nếu có. Gắn **downstream/upstream của từng proxy**, tránh gọi application server “upstream của cả mesh” như một định nghĩa cố định.

### Bước 3 — Xem Kubernetes Service, EndpointSlice và Pod lifecycle

Xác minh DNS A/AAAA, Service port/targetPort, endpoints/node, Pod readiness, proxy injection/mode, restart/terminating, sidecar health và labels. Không đổ lỗi CNI khi active proxy có route/cluster khác metadata.

### Bước 4 — Thu logs có giới hạn từ đúng instances

Lấy Psrc, Pdst, app nguồn/đích, mesh gateway nếu có, cùng cửa sổ UTC và request ID. Đặc biệt thu response flags/details, upstream cluster/host, transport failure, protocol, timeouts/retries và connection termination.

### Bước 5 — Xác định reset thuộc tầng nào

Nếu có TCP RST ở pcap, xác định chặng và side phát. Nếu H2 stream reset, xem stream ID/error/GOAWAY và HTTP2 telemetry. Nếu TLS alert, xem handshake/SNI/ALPN/peer identity. Nếu gRPC status, đọc trailers, deadline và HTTP2 event.

### Bước 6 — Xác định event đầu tiên trong timeline

So Psrc/Pdst request timestamps/durations, retry attempts, app deadline, per-try timeout, drain timestamp và backend logs. Hỏi “ai hủy trước?” và “proxy nào chỉ báo hậu quả sau?”. Không áp causal order từ timestamps giữa hai nodes chưa đồng bộ.

### Bước 7 — Kiểm tra active config và protocol contract

Đọc route/cluster/endpoint/protocol settings của proxy đang lỗi, mTLS cert/identity và policy, H1/H2/h2c, SNI/:authority, circuit breaker/timeouts/retry/drain settings. Nếu xDS config đã đổi sau incident, ghi giới hạn không thể tái dựng chắc chắn.

### Bước 8 — Chọn một phép thử nhỏ có tính phân biệt

Ví dụ:

- Từ đúng source context, thử TCP/HTTP tới Service đúng hostname/port.
- So H1/H2 khi endpoint thực cho phép.
- So lỗi trên backend node A/B.
- Đọc proxy logs/sockets tại Pdst khi Psrc báo connect failure.
- Capture ngắn SYN/RST hai phía nếu cần network proof.

Không bật verbose TLS secrets, không tự disable mTLS/filter, không tăng retries/timeouts trước khi đo, không dùng load test trên production.

### Bước 9 — Báo cáo bằng chứng, giới hạn và quyết định thay đổi

Báo cáo riêng **observed**, **configured**, **hypothesis**, chỉ rõ chặng chắc chắn đã thấy event và chặng chưa chứng minh. Thay đổi route/policy/TLS/proxy timeouts/drain cần owner/approval, baseline, canary, metric giám sát và rollback.

## 20. Mười sáu tình huống thực hành có lời giải

### Tình huống A — Psrc báo upstream reset, Pdst báo downstream disconnect

**Dữ kiện:** Psrc `UT` sau 1 s. Pdst sau đó ghi downstream reset/cancel, backend vẫn xử lý hơn 2 s. App client có deadline 1 s.

**Giải thích:** phù hợp **source-side deadline/timeout đã hủy upstream trước**, khiến destination-side proxy quan sát downstream rời. Không coi Pdst là bên phát động lỗi chỉ từ từ “downstream reset”. Xem gRPC deadline, per-try/route timeout và retry attempts.

### Tình huống B — Psrc HTTP 503, Pdst hoàn toàn không có request HTTP log

**Dữ kiện:** Psrc ghi `UF` và transport failure reason liên quan handshake; Pdst không ghi HTTP request.

**Giải thích:** TLS/mTLS có thể fail **trước HTTP parsing**, nên thiếu HTTP access log ở Pdst không chứng minh packet chưa tới. Cần TLS logs/cert state và capture handshake có giới hạn tại Psrc/Pdst.

### Tình huống C — mTLS certificate không được tin cậy

**Dữ kiện:** Psrc log certificate verification failure và `upstream_transport_failure_reason` có lỗi trust; Pdst ghi TLS alert. Không có HTTP request log từ app.

**Giải thích:** nghi CA root, workload cert SAN/identity, expiry/rotation hoặc SNI. Kiểm tra cert chain/mesh trust policy và thời điểm rotation; không chuyển mTLS thành permissive để “test”.

### Tình huống D — h2c gửi tới H1 backend

**Dữ kiện:** Pdst upstream cluster được cấu hình HTTP/2 cleartext, app api chỉ parse HTTP/1.1. TCP connect thành công, sau đó parser error/close và Psrc có reset before headers.

**Giải thích:** sai **HTTP protocol contract** trên chặng Pdst→app, không nhất thiết mất packet ở CNI. So app protocol support, H2/h2c settings, named port/appProtocol và Envoy cluster config.

### Tình huống E — H2 RST_STREAM(CANCEL) mà pcap không thấy TCP RST

**Dữ kiện:** gRPC client báo UNAVAILABLE; Psrc logs cho thấy HTTP/2 stream reset; các streams khác tiếp tục trên cùng connection. TCP pcap không có RST.

**Giải thích:** stream reset **không đóng TCP connection**. Cần stream ID/H2 error code, downstream cancellation/retry, không thể dùng TCP RST filter để xác nhận lỗi ở H2.

### Tình huống F — GOAWAY khi sidecar rollout

**Dữ kiện:** Pdst vừa restart/drain, Psrc nhận H2 GOAWAY; đa số requests retry được, vài streaming RPC fail.

**Giải thích:** GOAWAY có thể bình thường trong drain. Tập trung last stream ID, streams không được xử lý, retry semantics, shutdown grace và gRPC stream recovery; không gọi mọi GOAWAY là proxy crash.

### Tình huống G — No healthy upstream dù Pods Ready

**Dữ kiện:** EndpointSlice có 3 Pods ready=True, nhưng Psrc ghi `UH` và không có upstream_host.

**Giải thích:** proxy active cluster endpoints có thể khác Kubernetes metadata do xDS delay, outlier ejection, subset/locality routing hoặc mesh health. Đọc proxy-config endpoints/stats của Psrc và thời điểm data sync.

### Tình huống H — Upstream overflow

**Dữ kiện:** Psrc `UO`, pending overflow tăng, Pdst không thấy request tương ứng. App web mở nhiều streams đồng thời.

**Giải thích:** có thể circuit breaker/connection pool/pending queue đạt ngưỡng **tại Psrc**, không phải Pdst TCP reset. Xem stats, pool limits, backend capacity và retry storm. Không nâng ngưỡng vô hạn theo phỏng đoán.

### Tình huống I — Stale pooled connection sau idle close

**Dữ kiện:** Lỗi UC trước headers thỉnh thoảng xảy ra ở request đầu sau 60 s idle; Pdst idle timeout 55 s, Psrc pool reuse connection khoảng 60 s.

**Giải thích:** nghi stale keepalive/idle close race. Xem FIN/GOAWAY/pool reuse timeline và retry handling. Không kết luận firewall mất gói khi error tập trung ngay request đầu sau idle.

### Tình huống J — Psrc retries làm backend xử lý lặp

**Dữ kiện:** Một client POST với request ID R có ba upstream attempts, app backend log xử lý R hai lần; Psrc cuối cùng trả 503 `URX`.

**Giải thích:** retry đã khuếch đại số attempts và có thể gây side effects. Kiểm tra idempotency keys, per-try timeout, retry conditions và attempt logs; không tăng số retries để cải thiện thành công trước khi kiểm soát semantics.

### Tình huống K — Protocol mismatch HTTP/1.1 và gRPC

**Dữ kiện:** Psrc kết nối H1 tới route backend cần H2 cho gRPC; TCP handshake thành công, gRPC status lỗi, Pdst có protocol error.

**Giải thích:** lỗi **gRPC over H2 contract/ALPN/route protocol**, không được chữa bằng tăng TCP keepalive. Kiểm tra service port naming/appProtocol, cluster protocol và gRPC trailers.

### Tình huống L — Pdst deny authorization dù mTLS thành công

**Dữ kiện:** Mesh mTLS handshake hoàn tất, Pdst local reply HTTP 403, app backend không thấy request, Psrc hiển thị 403.

**Giải thích:** nghi **authorization filter/RBAC identity**, không phải certificate mismatch hay server TCP listener down. Cần principal, path/method và policy match; không tắt toàn bộ mTLS.

### Tình huống M — HTTP 503 do chính backend trả

**Dữ kiện:** Psrc HTTP 503, response details cho biết response via upstream; Pdst/app log trùng request ID và backend chủ động trả 503.

**Giải thích:** lỗi ứng dụng hoặc dependency của backend, không phải proxy tự tạo local 503. Chuyển sang app/DB/downstream dependency logs; không chỉnh mesh timeout nếu chưa có bằng chứng.

### Tình huống N — Reset sau response headers

**Dữ kiện:** Client đã nhận HTTP 200 headers nhưng body bị ngắt giữa chừng; proxy ghi upstream reset after response started.

**Giải thích:** proxy không thể đơn giản thay bằng một HTTP 503 mới trên stream đã bắt đầu; có thể reset stream/close connection. Xem response bytes sent/received, H2 error, backend crash/stream idle/client cancel. Không chỉ dựa vào HTTP code 200 để gọi request thành công.

### Tình huống O — Mesh proxy nguồn bypass, proxy đích vẫn active

**Dữ kiện:** Pod web không injected hoặc outbound port được exclude; người điều tra tìm Psrc access log nhưng không thấy. Pdst thấy connection từ PodIP web.

**Giải thích:** topology thực không có/không dùng outbound Psrc cho flow đó. Vẽ lại đường direct web→Pdst và policy/mTLS mode tương ứng; không gọi “Psrc mất log” khi Psrc không nằm trên data path.

### Tình huống P — TCP RST từ host firewall hay sidecar?

**Dữ kiện:** Psrc nhìn RST source IP tương ứng remote endpoint sau NAT; Pdst app log trống, capture một phía cho thấy RST. Operator muốn kết luận sidecar đích gửi RST.

**Giải thích:** source IP ở pcap **chưa xác định process**: có thể Pdst/kernel, middlebox, connection tracking hoặc SNAT. Cần capture cả hai phía, socket/listener logs và NAT mapping trước khi quy nguồn reset.

## 21. Quy tắc phản bác giả thuyết trước khi kết luận

Một điều tra viên giỏi không chỉ tìm bằng chứng ủng hộ ý tưởng đầu tiên; họ chủ động tìm quan sát có thể **bác bỏ** nó.

| Giả thuyết | Dữ kiện ủng hộ | Dữ kiện có thể bác bỏ |
| --- | --- | --- |
| “Pdst chủ động reset” | Pdst local reset cùng flow xảy ra trước | Psrc deadline hủy stream trước, Pdst chỉ nhận downstream cancel |
| “CNI làm mất SYN” | SYN rời nguồn, không thấy ở đích với capture khỏe | SYN tới Pdst, TLS alert phát ra |
| “Backend app crash” | Process restart đúng thời gian, Pdst upstream close | App log vẫn xử lý và trả response trong cửa sổ, reset do Psrc |
| “Cert mismatch” | TLS verification failure/alert/SNI mismatch | Handshake/mTLS hoàn tất, filter auth deny sau đó |
| “HTTP/2 lỗi” | H2 protocol error/RST_STREAM frames | H1/H2 both fail tại TCP connect trước TLS |
| “Proxy pool overload” | UO/circuit breaker stats và queue tăng | Pool stats bình thường, không có upstream endpoints |
| “Chỉ rollout gây lỗi” | Errors trùng drain/GOAWAY | Errors cả khi không deploy và từ endpoint không drain |
| “503 do app trả” | App log 503 theo request ID, via_upstream | Proxy local reply với no healthy upstream, không chọn backend |
| “DNS hỏng” | NXDOMAIN/SERVFAIL/timeout tại Pod nguồn | DNS trả VIP đúng, TCP fail sau đó |
| “Thiếu retry” | transient upstream fail trước headers, safe idempotent request | Non-idempotent side effects bị lặp, backend overload do retry |

### 21.1. Không thử một thay đổi phá huỷ để “bác bỏ” giả thuyết

Tắt mTLS, xoá AuthorizationPolicy/NetworkPolicy, reset iptables, nâng timeout vô hạn, restart tất cả sidecars hay bật traffic replay lớn đều làm đổi hệ thống và có thể che bằng chứng. Ưu tiên config/stats/logs/capture có giới hạn và thử nghiệm canary đã phê duyệt.

### 21.2. Kiểm tra nhiều lớp trong một incident không phải “quá mức”

Một vấn đề có thể khởi đầu là DB latency, dẫn tới Psrc timeout, tạo H2 RST_STREAM, Pdst log downstream reset, client thấy gRPC UNAVAILABLE. **Root cause tại DB**, trong khi các proxy chỉ ghi hậu quả hợp lệ. Đừng dừng điều tra ở layer nơi lỗi đầu tiên được **báo cho người dùng**.

## 22. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — Downstream của Pdst là ai?

Psrc outbound gọi Pdst inbound, Pdst forward tới app api. Ai là downstream và upstream của Pdst?

**Đáp án:** downstream của Pdst là **peer gửi tới Pdst**, thường Psrc/gateway/ztunnel; upstream của Pdst là **app api** mà nó forward tới. Không mặc định downstream là app web trong mọi log của Pdst.

### Bài 2 — UC tại Psrc chỉ ra process nào reset?

Psrc ghi `UC` trước response headers. Có kết luận app api gửi TCP RST không?

**Đáp án:** không. Nó là sự kiện upstream connection termination theo góc nhìn Psrc; cần xác định upstream host và Pdst/next-hop logs, phân biệt TCP close, proxy drain, retries và app lỗi.

### Bài 3 — HTTP/2 RST_STREAM có TCP RST không?

Pdst gửi `RST_STREAM(CANCEL)` cho stream 13. Có chắc TCP connection đóng?

**Đáp án:** không. RST_STREAM kết thúc stream cụ thể; các streams khác vẫn có thể chạy trên cùng HTTP/2 connection. TCP capture có thể hoàn toàn không thấy RST flag.

### Bài 4 — GOAWAY lúc rollout

Psrc nhận `GOAWAY` khi proxy đích đang drain. Có chắc outage?

**Đáp án:** không. Đây có thể là graceful shutdown. Cần xem last stream ID, active streams, retry/connection re-establish và user-visible failures.

### Bài 5 — TLS alert và TCP RST

Psrc log `unknown_ca` trước khi TCP đóng. Có nên sửa route hoặc tăng TCP keepalive trước không?

**Đáp án:** chưa. Lỗi TLS trust/verification xảy ra trước. Xem CA chain, SNI, peer identity, cert rotation và mTLS policy của đúng chặng.

### Bài 6 — H2 qua TLS cần gì?

gRPC cần HTTP/2 trên một upstream TLS hop. ALPN chỉ thương lượng `http/1.1`. Cần xem gì?

**Đáp án:** client/server H2 support, ALPN `h2`, proxy cluster protocol, Service port naming/appProtocol và TLS settings. TCP established không chứng minh gRPC over H2 đúng.

### Bài 7 — h2c có dùng ALPN TLS không?

Pdst→api là HTTP/2 cleartext (h2c). Có thể chỉ dùng TLS ALPN để debug chặng này không?

**Đáp án:** không. h2c là cleartext, cần kiểm tra HTTP/2 preface/prior knowledge/upgrade, parser và proxy upstream protocol; TLS ALPN không áp dụng trên chặng không TLS.

### Bài 8 — Psrc timeout trước Pdst

Psrc per-try timeout 1 s, Pdst upstream timeout 10 s. Ở giây 1 Psrc cancel request, Pdst ghi downstream disconnect. Ai có thể gây sự kiện đầu tiên?

**Đáp án:** Psrc per-try timeout hoặc app client deadline. Pdst có thể chỉ quan sát hậu quả downstream rời, chưa chứng minh Pdst tự reset.

### Bài 9 — 503 local hay backend 503?

Client nhận HTTP 503. Làm sao phân biệt proxy local reply với app api trả 503?

**Đáp án:** đọc response_flags/details, upstream cluster/host và backend access log cùng request ID. `no_healthy_upstream` khác response 503 thực do app gửi.

### Bài 10 — UC khi connection reuse

Một request đầu sau 60 s idle hay gặp UC trước headers, sau đó retry thành công. Giả thuyết phù hợp?

**Đáp án:** stale pooled connection, race giữa idle close/GOAWAY và reuse, hoặc drain. Cần connection lifetime/timers, FIN/GOAWAY logs và proxy pool stats.

### Bài 11 — Nhiều HTTP requests vẫn một endpoint

Client gửi 100 gRPC requests trên cùng H2 connection và đều đến api-a. Có chứng minh load balancing sai?

**Đáp án:** không. H2 multiplexing và connection pooling có thể giữ nhiều streams trên cùng upstream endpoint. Cần xem connection/attempt counts, policies và nhiều flows.

### Bài 12 — URX có phải một TCP packet?

Psrc access log có `URX`. Có thể nói nó là TCP RST packet?

**Đáp án:** không. URX thường là nhóm upstream retry limit exceeded trong Envoy. Kiểm tra số attempts, retry policy, per-try timeout và nguyên nhân mỗi attempt; nó không phải TCP flag.

### Bài 13 — UH khi EndpointSlice ready

Kubernetes EndpointSlice có 2 Pods ready=True, nhưng Psrc `UH`. Điều gì cần so?

**Đáp án:** proxy active xDS endpoint set/cluster, health/outlier ejection, subset routing, locality, sync delay và proxy version. Kubernetes readiness không bảo đảm Envoy chọn được healthy upstream.

### Bài 14 — Pcap không có TCP RST

Client gRPC UNAVAILABLE, H2 logs có RST_STREAM. TCP pcap không có RST. Capture có sai chắc chắn không?

**Đáp án:** không. RST_STREAM không phải TCP RST; H2 frames có thể còn bị mTLS mã hóa nên cần stream-level telemetry.

### Bài 15 — Source IP của RST

Một RST có source IP là Pod api nhưng đường qua SNAT/sidecar. Có đủ chứng minh app api chủ động gửi RST?

**Đáp án:** không. Cần packet trace ở hai đầu, NAT mapping, socket logs và process lifecycle. IP source ở một capture point chưa xác định origin process.

### Bài 16 — Không có access log Pdst

Psrc UF, Pdst không có HTTP access log. Có chắc network drop trước Pod đích?

**Đáp án:** không. TLS handshake/parser có thể fail trước access logging, log có thể disable/sampled, request sang endpoint khác hoặc qua gateway/ambient mesh.

### Bài 17 — Sidecar nào có thể trả 403?

Psrc nhận 403, Pdst ghi authorization deny, backend không có log. Đây là lỗi mTLS handshake?

**Đáp án:** chưa. mTLS có thể đã thành công; Pdst HTTP/RBAC authorization tạo local reply. Cần workload principal/method/path/policy match, không tắt TLS verify.

### Bài 18 — Retry POST không idempotent

Một POST timeout rồi mesh retry làm backend xử lý hai lần. Có nên tăng retries để giảm 503?

**Đáp án:** không trước khi kiểm tra idempotency/side effects. Cần idempotency key, attempt correlation, retry conditions và backend logs. Retry có thể khuếch đại tải và dữ liệu ghi lặp.

### Bài 19 — Response đã bắt đầu

Client nhận HTTP 200 headers nhưng body bị cắt do upstream reset. Psrc có thể đổi thành HTTP 503 sạch trên cùng stream không?

**Đáp án:** thường không. Khi headers đã gửi, proxy có thể reset stream/close connection; cần byte counts, H2 reset reason, backend/transport logs. Không lấy 200 làm bằng chứng thành công.

### Bài 20 — Chọn bước chẩn đoán ít tác động nhất

Trong lúc production gRPC UNAVAILABLE, một kỹ sư đề xuất tắt mTLS, restart tất cả sidecars và tăng timeout 10 lần để “thử”. Lựa chọn phù hợp hơn?

**Đáp án:** thu logs/cấu hình **Psrc, Pdst, app** cùng UTC/request ID; xác định tầng reset, TLS/ALPN, timers và flow path; thử request nhỏ có giới hạn trên nguồn thật. Bất kỳ thay đổi nào cần owner, phê duyệt, baseline, canary và rollback.

## 23. Mẫu biên bản điều tra reset/protocol error hai phía

~~~text
Incident ID / người thu thập:
Triệu chứng nguyên văn ở client và mốc UTC:
Ứng dụng, HTTP method/gRPC service.method, hostname, port:
Namespace, Pod nguồn/đích, node, PodIP, container names:
Mesh mode sidecar/ambient/waypoint/gateway/explicit proxy:
Sơ đồ Psrc/Pdst/gateway, downstream và upstream của mỗi proxy:
Source app -> Psrc listener, local/remote socket:
Psrc upstream cluster/host, selected endpoint, attempt count:
Psrc response_code, response_flags, response_code_details:
Psrc upstream_transport_failure_reason và duration:
Psrc protocol H1/H2/h2c, TLS/mTLS/SNI/ALPN:
Psrc connection ID/request ID/trace ID, timestamp:
Pdst downstream peer identity/IP:port, TLS negotiated:
Pdst response flags/details, local reply filter:
Pdst upstream to app: IP:port/protocol/connection:
Pdst connection/stream IDs, RST_STREAM/GOAWAY nếu có:
App api listener, request ID, xử lý và response:
Service selector/port/targetPort, EndpointSlice readiness:
Proxy active routes/clusters/endpoints/xDS sync state:
Authorization/RateLimit/outlier/health/connection pool:
Route timeout/per-try timeout/stream idle/gRPC deadline:
Retry attempts/circuit breaker/active streams:
Sidecar/proxy uptime, restart, deploy/drain window:
NetworkPolicy, CNI routing/NAT, return path:
Packet capture points, time, BPF, snaplen, dropped stats:
RST sender point và RST sequence/tuple nếu xác định được:
TLS alert source/phase hoặc H2 stream ID/error nếu biết:
Lỗi trước/sau response headers, bytes đã gửi/nhận:
Observed O1/O2/O3 với nguồn/timestamp:
Configured C1/C2 với nguồn/timestamp:
Hypotheses H1/H2 và bằng chứng bác bỏ:
Phép đo tiếp theo ít tác động nhất:
Thay đổi được đề xuất, owner, approval, canary, rollback:
Điều đã chứng minh, điều chưa chứng minh, mức tự tin:
~~~

### 23.1. Báo cáo mẫu tránh đổ lỗi nhầm proxy

> Trong cửa sổ 02:10:00–02:10:08 UTC, ứng dụng `web` báo gRPC `DEADLINE_EXCEEDED` ở mốc khoảng 2 giây. Access log của **Psrc outbound** ghi `UT` cho upstream attempt tới `api-a` trước khi response headers đến. Log của **Pdst inbound** tại `api-a` ghi downstream stream cancellation sau đó, còn backend application ghi request đã bắt đầu xử lý và hoàn tất sau 3 giây. Đường DNS/Service/endpoint đã được kiểm tra và Pdst có nhận request theo ID tương ứng. Những dữ kiện này **ủng hộ giả thuyết timeout/deadline phía nguồn xảy ra trước khi backend hoàn thành**, làm proxy đích quan sát downstream đã hủy stream. Chưa chứng minh nguyên nhân backend chậm hoặc có packet loss giữa nodes. Bước tiếp theo là so gRPC deadline, Psrc per-try/route timeout, backend latency histogram và database dependency; chưa thay mTLS hay timeout trên production.

Báo cáo trên tách **lỗi quan sát được ở từng proxy** khỏi **root cause chưa được chứng minh**. Đây là điểm khác biệt giữa phân tích có bằng chứng và việc “thấy reset thì restart sidecar”.

### 23.2. Khi không có đủ dữ kiện, nói rõ giới hạn

Nếu không có access logging trên Pdst, chưa có HTTP/2 frame telemetry và capture TLS bị mã hóa, nên ghi: “Có upstream reset tại Psrc trước headers; chưa xác định remote process phát stream/connection reset”. Không bịa origin từ tên flag, không khẳng định server app đã nhận request khi thiếu backend trace.

## 24. Checklist thao tác và kết luận cuối

- [ ] Đã ghi lỗi gốc client, protocol, URL/method/RPC, thời gian UTC và request ID.
- [ ] Đã xác định **mesh topology thực**: sidecar, ambient, waypoint, gateway hay bypass.
- [ ] Đã ghi downstream/upstream **riêng cho Psrc và Pdst**.
- [ ] Đã phân biệt control-plane Service/xDS config với data-plane packet/stream.
- [ ] Đã biết Service port, targetPort, EndpointSlice và Pod đích thực được chọn.
- [ ] Đã không xem HTTP 503 là bằng chứng backend tự trả 503.
- [ ] Đã ghi response flags, response_code_details và transport failure reason nếu có.
- [ ] Đã kiểm tra **proxy name/container/version** tương ứng với mỗi log.
- [ ] Đã xác nhận log Pdst thuộc **đúng endpoint/attempt**, không chỉ đúng Service name.
- [ ] Đã phân biệt TCP RST, TCP FIN, TLS alert, H2 RST_STREAM, H2 GOAWAY và gRPC status.
- [ ] Đã xác định lỗi xảy ra trước connect, TLS handshake, HTTP headers hay sau response started.
- [ ] Đã xem HTTP/1.1, HTTP/2, h2c, gRPC protocol contract và ALPN/SNI.
- [ ] Đã kiểm tra TLS/mTLS identity, trust, SAN/expiry/rotation ở **đúng hop**.
- [ ] Đã xét mesh authorization/filter local reply khác TLS handshake failure.
- [ ] Đã ghi app deadline, proxy route/per-try timeout, idle/stream timers riêng.
- [ ] Đã ghép retry attempts và idempotency trước khi cân nhắc thay retries.
- [ ] Đã xét pool connection reuse, stale keepalive, H2 max streams và circuit breaker.
- [ ] Đã xét restart/deploy/drain/GOAWAY, termination grace và readiness.
- [ ] Không gọi missing Pdst HTTP access log là network drop khi chưa kiểm tra TLS/logging/gateway path.
- [ ] Đã xét rằng một HTTP/2 stream reset có thể **không tạo TCP RST**.
- [ ] Đã kiểm tra CNI/NAT/proxy path trước khi gán RST source IP cho một process.
- [ ] Nếu dùng pcap, đã chọn đúng điểm, filter, duration và kiểm tra capture drops.
- [ ] Không lấy `istioctl proxy-config` snapshot hiện tại làm chắc chắn là config lúc incident cũ.
- [ ] Không dùng một cURL debug có CA/UID/mesh path khác để phủ định lỗi application.
- [ ] Không tắt mTLS, flush conntrack, reset iptables, restart mọi sidecar hay tăng timeout/retries trước khi lưu bằng chứng.
- [ ] Báo cáo tách **observed / configured / hypothesis**, nêu điều chưa chứng minh.
- [ ] Mọi đề xuất sửa policy/protocol/timeout/circuit breaker đều có owner, baseline, canary, metrics và rollback.

### 24.1. Năm câu hỏi kiểm tra cuối trước khi kết luận

1. **Proxy nào ghi lỗi?** Outbound nguồn, inbound đích, gateway hay waypoint?
2. **Upstream/downstream nghĩa là ai trong chính log này?** Chỉ ra socket/peer/cluster/endpoint, không dùng tên trừu tượng.
3. **Sự kiện đầu tiên là gì?** Connect failure, TLS alert, HTTP parser error, H2 reset, timeout, client cancel hay shutdown drain?
4. **Bằng chứng hai phía có khớp cùng request/attempt/stream không?** Nếu chưa khớp, chưa quy nguồn reset.
5. **Một phép đo ít tác động nào có thể bác bỏ giả thuyết hàng đầu?** Ưu tiên log/config/capture hẹp, không thay cấu hình tùy tiện.

**Kết luận bài học:** muốn **phân tích reset hoặc lỗi giao thức tại proxy của từng phía** trong service mesh, phải bắt đầu bằng sơ đồ **ứng dụng nguồn → proxy outbound → network/gateway → proxy inbound → ứng dụng đích**, ghi downstream/upstream theo **từng proxy**. Sau đó tách **TCP RST/FIN, TLS alert, HTTP/2 RST_STREAM/GOAWAY và gRPC status**, xác định lỗi trước hay sau response headers, và ghép `response_flags`, `response_code_details`, upstream cluster/host, retry/timeout/drain state với logs của proxy bên kia và backend. Một log `upstream_reset` nói rằng proxy quan sát reset trên chặng của nó, **không tự khẳng định backend phát TCP RST hoặc CNI mất packet**. Việc đối chiếu đúng request, mốc UTC, active config, socket/stream telemetry và capture hai phía có giới hạn cho phép khoanh vùng nguyên nhân một cách thận trọng, **không thay đổi mTLS, policy, route hay proxy timeout theo phỏng đoán**.




