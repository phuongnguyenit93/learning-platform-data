# Phân nhóm lỗi theo backend, vùng, địa chỉ IP và họ giao thức

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Biến nhận xét “mạng lúc được lúc không” thành **nhóm quan sát có thể so sánh** theo backend thực xử lý, vùng/zone, IP nguồn/đích và họ IPv4/IPv6.
- Phân biệt **logical request, upstream attempt, TCP connection, HTTP/2 stream và unique user**, tính error rate theo cùng đơn vị, cùng định nghĩa và cửa sổ thời gian.
- Thiết kế ma trận **backend × region × source/destination IP × address family** có số lỗi, tổng số mẫu, mức ảnh hưởng và đối chứng.
- Phát hiện nhầm lẫn do DNS A/AAAA, CDN/anycast, load balancer, NAT/CGNAT, Happy Eyeballs, TCP keepalive, HTTP/2 pooling và retries che lỗi.
- Tách lỗi của client→CDN, CDN→LB, LB→backend và backend→dependency; hiểu cùng một request có nhiều IP/family khác nhau ở mỗi leg.
- Đọc logs, metrics và packet captures để kiểm chứng lỗi chỉ trên một backend, một vùng, một egress IP hay một family, thay vì dựa vào dashboard tổng.
- Dùng Linux, Windows, Kubernetes và HTTP/TLS probes được cấp quyền, trong đó **ghim IP đích nhưng vẫn giữ URL hostname/SNI và kiểm tra chứng thư**.
- Nhận biết thống kê sai vì **mẫu số nhỏ, sampling, retries, thời điểm, chênh lệch lưu lượng, Simpson’s paradox và các yếu tố gây nhiễu**.
- Báo cáo rõ **observed / hypothesis / not proven**, mức tin cậy, việc đã kiểm tra, bước kế tiếp, owner và rollback; không đổi DNS, xóa AAAA, đổi routing/LB hoặc restart production theo phỏng đoán.

Bài thuộc chương **Lỗi gián đoạn** của mô-đun **NETWORK_TROUBLESHOOTING**, tập trung vào quy trình tìm phạm vi lỗi từ DNS/IP/routing/TCP/TLS/HTTP bằng đo đạc, packet capture và log.

> **Phạm vi an toàn:** Mọi IP `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32` và hostname `api.example.test` là dữ liệu giả định. Chỉ kiểm tra endpoint được phép với tải nhỏ; lệnh `curl`, `ping`, `traceroute` và packet capture có tác động hoặc có thể thu dữ liệu nhạy cảm. Không chạy flood, không quét nhiều IP, không xóa AAAA/tắt IPv6, không thay NAT/firewall/route/LB, không ép chuyển backend hoặc vô hiệu TLS certificate verification chỉ để tạo kết quả tốt.

## 1. Lỗi gián đoạn là một mẫu quan sát, không phải một nguyên nhân

### 1.1. Vì sao một bộ phận người dùng lỗi còn phần lớn vẫn hoạt động?

~~~text
User device
  ├─ DNS/cache -> A hoặc AAAA
  ├─ IPv4/IPv6 selection / Happy Eyeballs
  ├─ ISP, corporate proxy, VPN, source NAT
  └─ TCP/TLS, HTTP/2/gRPC or QUIC/HTTP3 client
                         |
                         v
           CDN / anycast / edge PoP
                         |
              Regional load balancer
                   /     |     \
                  v      v      v
                 AZ-A   AZ-B   AZ-C
                 app-1  app-2  app-3
                   \     |     /
                    Database, cache
                         |
                       Reply
~~~

Một sự cố có thể chỉ xảy ra với **IPv6 client tới một địa chỉ AAAA ở PoP A**, hoặc **request trúng backend app-2 trong AZ-B**, hoặc **source public IP thuộc NAT pool bị đối tác chặn**. Nếu dashboard chỉ hiển thị toàn bộ HTTP success rate, phần lỗi ấy có thể bị chìm.

Cần trả lời ít nhất: **Ai bị lỗi? Từ đâu? Lúc nào? Gọi FQDN/IP nào? Ứng dụng/port/phương thức nào? Qua IP family nào? Có đến backend không? Backend nào? Có reply không?**

### 1.2. Những dạng gián đoạn thường thấy

| Nhóm hiện tượng | Ví dụ | Giả thuyết mở đầu, chưa phải kết luận |
| --- | --- | --- |
| Theo thời điểm | Lỗi từ 10:00 đến 10:05 | Deployment, routing change, traffic burst, autoscaling |
| Theo backend | app-2 timeout, app-1/3 tốt | Revision, health, CPU, DB pool, node network |
| Theo vùng | Chỉ edge East lỗi | CDN PoP, cloud route, DNS, AZ dependency |
| Theo IP đích | `203.0.113.21` lỗi, `.20` tốt | Edge config, TLS chain, listener, firewall |
| Theo IP nguồn | Chỉ SNAT IP `198.51.100.44` bị 403 | WAF/allowlist, quota, NAT identity |
| Theo họ IP | IPv6 timeout, IPv4 thành công | AAAA, IPv6 route, firewall, ICMPv6 PMTU |
| Theo protocol | HTTP/1.1 tốt, gRPC/HTTP2 lỗi | ALPN, stream reset, proxy routing |
| Theo tải/kích thước | Payload nhỏ tốt, lớn stall | MTU/MSS, PMTUD, proxy/body limits |
| Theo kết nối | Request sau idle lỗi, retry tốt | Stale keepalive, LB idle timeout |
| Theo tenant/method | Tenant X/POST lỗi | Rate limiting, shard, policy, authorization |

Một request có thể đồng thời thuộc nhiều nhóm. **Đừng gán mọi lỗi IPv6 cho IPv6** nếu các IPv6 requests chủ yếu được đưa vào một backend vừa deploy sai.

### 1.3. Ba lớp thông tin phải tách riêng

1. **Client outcome:** DNS/connect/TLS timeout, HTTP code, gRPC status, latency hoặc retry/reconnect.
2. **Điều kiện quan sát:** Backend ID, AZ/region, source IP sau NAT, destination IP/port, IPv4/IPv6, connection reuse, client version.
3. **Bằng chứng cơ chế:** Route không có return path, packet drop verdict, server thiếu certificate intermediate, target unhealthy, backend DB timeout, firewall ACL hit hoặc TCP reset.

Tương quan mạnh theo một nhãn chỉ giúp **ưu tiên phép kiểm tra**, không tự chứng minh nhãn ấy gây lỗi.

## 2. Đơn vị đo và mẫu số quyết định kết luận

### 2.1. Một logical request có nhiều network attempts

~~~text
User action R-42
  Client SDK attempt 1 -> LB -> backend B -> 503
  Client SDK attempt 2 -> LB -> backend A -> 200
  User-facing final response: 200, 1.3 s
~~~

Cách đo:

- User-facing: **0 lỗi / 1 logical request**.
- Backend upstream attempts: **1 lỗi / 2 attempts**.
- Backend B: **1 lỗi / 1 attempt**.
- Backend A: **0 lỗi / 1 attempt**.

Không có con số nào tự động sai, nhưng chúng giải đáp câu hỏi khác nhau. Đừng cộng retry attempts và gọi đó là số yêu cầu thực từ người dùng; cũng đừng lấy tỷ lệ final 200 để nói upstream hoàn toàn khỏe.

### 2.2. Một bảng định nghĩa có thể tái sử dụng

| Đại lượng | Mẫu số | Ý nghĩa |
| --- | --- | --- |
| Logical requests | User operations | Người dùng cuối có nhận thất bại không? |
| SDK attempts | Client tries, gồm retries | Client có đang khuếch đại tải không? |
| Proxy upstream attempts | Proxy gửi tới target | Backend/route lỗi ở đâu? |
| TCP connections | 5-tuple và connection generation | Connect/reset/keepalive/reuse |
| HTTP/2 streams | Stream IDs | Nhiều RPC trên một TCP session |
| QUIC connections/paths | Connection IDs/path events | UDP/QUIC migration/reachability |
| Unique affected users | Users/sessions (đã bảo vệ privacy) | Blast radius |
| Packets/bytes | Cùng interface, time window, direction | Network loss/capacity/MTU |

Một logical request có thể được ghi ở CDN, gateway, outbound sidecar, inbound sidecar và application. **Không cộng các reporters thành một mẫu số**.

### 2.3. Công thức error rate và các tình huống không xác định

\[
p_{g,t} = \frac{\operatorname{failed}_{g,t}}{\operatorname{eligible}_{g,t}}
\]

Trong đó `g` là nhóm (backend/region/IP/family), `t` là cửa sổ thời gian, còn `eligible` là các requests hoặc attempts cùng định nghĩa.

~~~text
Backend A: 0 failed / 0 requests    -> N/A, KHÔNG phải 0%.
Backend B: 6 failed / 40 requests   -> 15%.
Backend C: 3 failed / 3000 requests -> 0.1%.
~~~

Backend A có thể đã bị LB eject nên **không nhận lưu lượng**. Nhóm không có mẫu phải ghi N/A/unknown; không gọi là “hoàn toàn khỏe”.

### 2.4. Các lỗi trước HTTP cũng cần đếm

Nếu chỉ có HTTP access logs, bạn có thể bỏ sót:

- `UnknownHostException`/DNS failure.
- TCP connect timeout/refused.
- TLS handshake/certificate validation error.
- HTTP/2 stream reset trước khi có response.
- Client cancellation hoặc deadline exceeded.
- Load balancer drop trước khi vào backend.

Với gRPC, HTTP/2 response status 200 có thể đi kèm `grpc-status` lỗi. Với retry, backend 5xx có thể bị final 200 che mất. Phải công bố **error definition** và nguồn dữ liệu.

### 2.5. So cùng thời gian, cùng scope

Ví dụ giả định:

~~~text
10:00–10:01: IPv4 1/2000; IPv6 300/500
10:01–10:02: IPv4 2/2000; IPv6 290/500
10:02–10:03: IPv4 1/2000; IPv6 10/500
~~~

Một dashboard tổng 1 giờ có thể che cửa sổ hai phút rất nghiêm trọng. Cần đối chiếu buckets 1m/5m (nếu đủ lưu lượng), incident window, baseline trước/sau, UTC/timezone, clock skew, log ingestion delay và counter resets.

Công bố **tỷ lệ + số lỗi tuyệt đối + tổng request + mức ảnh hưởng**. 80% lỗi trong subset 1% global vẫn là incident đáng kể với subset ấy.

### 2.6. Tính cỡ mẫu và độ tin cậy

| Nhóm | Lỗi | Tổng | Rate | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| East/IPv6/B | 9 | 12 | 75% | Tín hiệu cần kiểm tra, cỡ mẫu nhỏ |
| East/IPv6/A | 0 | 4 | 0% | Không đủ chứng minh A luôn tốt |
| West/IPv6/B | 10 | 5000 | 0.2% | Ước lượng ổn định hơn |
| East/IPv4/B | 20 | 10000 | 0.2% | Đối chứng có cỡ mẫu lớn |
| West/IPv4/A | 0 | 0 | N/A | Không có traffic hoặc thiếu telemetry |

Zero errors trong bốn lần thử không chứng minh xác suất lỗi bằng 0. Khi cần định lượng độ tin cậy, có thể dùng Wilson interval, nhưng requests theo burst/retry/common failures không nhất thiết độc lập; chú ý clustering, thời gian và shared causes.

## 3. Bốn trục chính của ma trận phân nhóm

### 3.1. Backend là instance thực, không chỉ service name

Các field nên có:

- Logical service, target group hoặc upstream cluster.
- **Instance/Pod UID/VM ID**, backend address:port và revision/build/config version.
- Backend zone/region, node identity và health status.
- Request/trace ID để biết instance thực xử lý một attempt.
- Application error, CPU/GC/DB pool/queue, restart/readiness events.

Backend Pod IP có thể tái sử dụng sau rollout; service name lại có thể trỏ hàng trăm instances. Cần identity ổn định trong incident window và mapping theo timestamps, không dựa vào IP/service name đơn lẻ.

### 3.2. Vùng: ghi rõ loại vùng

| Nhãn | Ý nghĩa | Sai lầm phổ biến |
| --- | --- | --- |
| User origin region | Khu vực thiết bị/user, nếu thực sự biết | Lấy GeoIP của VPN egress làm vị trí người |
| Client egress region | Vị trí proxy/NAT/ISP gateway | Gộp với backend region |
| CDN edge/PoP | Nơi edge xử lý TLS/HTTP | Nhầm với cloud LB |
| LB region | Vùng của regional LB | Tất cả downstream ở đúng vùng ấy |
| Backend region/AZ | Nơi application instance chạy | Nhầm với dependency DB region |
| Database/dependency region | Nơi downstream call chạy | Quên DB traffic cross-region |
| Synthetic probe region | Vị trí đặt monitoring agent | Tưởng là vị trí user thực |

VPN, CGNAT, anycast, mobile ISP, corporate proxy và GeoIP sai lệch có thể làm vị trí suy từ IP khác hoàn toàn vị trí client. Ghi nguồn thông tin và chỉ thu dữ liệu khu vực đủ cần thiết.

### 3.3. Địa chỉ IP có nhiều vai trò

| IP role | Ví dụ | Cần khi nào |
| --- | --- | --- |
| Client local source | `192.0.2.10` | OS socket/route, network namespace |
| Client public egress/SNAT | `198.51.100.44` | Partner ACL/WAF/quota/ISP |
| DNS A/AAAA candidates | `203.0.113.20`, `2001:db8:40::20` | Split DNS, GeoDNS, cache, family |
| TCP destination VIP | `203.0.113.20` | Target IP socket thực |
| CDN anycast VIP | `203.0.113.20` | Cùng VIP có thể đến nhiều PoPs |
| LB target IP | `10.40.5.20` | Backend target selected |
| Post-DNAT IP | `10.40.5.20` | Route/firewall after translation |
| Post-SNAT IP tại server | `10.42.0.7` | Server thấy client là ai |
| Reverse-path destination | Source sau NAT | Kiểm tra reply route/conntrack |

Một số IP chỉ thuộc một connection leg. Phải ghi **source, destination, NAT stage, observation point và direction**, không chỉ trích một IP “lỗi”.

### 3.4. IPv4/IPv6 khác TCP/UDP/HTTP

Họ địa chỉ `IPv4/IPv6` quyết định DNS A/AAAA, source address, route/FIB, firewall, NAT/NAT64, ICMP/PMTU, LB listener. Giao thức vận chuyển `TCP/UDP/QUIC` và giao thức ứng dụng `HTTP/1.1/HTTP/2/HTTP/3/gRPC` là **các trục khác**.

Ví dụ Java client dùng IPv6/TCP/HTTP2 tới CDN; CDN dùng IPv4/TCP tới backend. Ghi `client_to_edge_family=IPv6` và `edge_to_origin_family=IPv4`, không suy backend nhận IPv6.

### 3.5. Nhóm nhiều chiều

Ví dụ hoàn toàn giả định:

| Backend | Backend region | IPv4 failed/total | IPv6 failed/total |
| --- | --- | --- | --- |
| A | East | 1/1000 = 0.1% | 2/980 ≈ 0.2% |
| B | East | 3/1030 ≈ 0.3% | 105/600 = 17.5% |
| A | West | 2/990 ≈ 0.2% | 1/1020 ≈ 0.1% |
| B | West | 1/1050 ≈ 0.1% | 3/970 ≈ 0.3% |

Nhóm đáng chú ý là **B × East × IPv6**, nhưng còn phải kiểm soát revision, source IP pool, method, client version và time window. Một metric tổng “backend B lỗi” không chỉ ra tổ hợp này.

### 3.6. Chiều tương quan chỉ là bước đầu

Giả sử East tất cả request IPv6 được route tới backend B, West route tới backend A. Hai biến `family` và `backend` không còn độc lập. Muốn tách nguyên nhân cần **đối chứng khác family trên cùng B**, hoặc **cùng family trên backend A** (nếu hệ thống cho phép), ngoài việc so East với West.

Không cố “điều chỉnh load balancer” trong production để tạo nhóm đối chứng. Dùng logs đang có hoặc synthetic/canary route được owner cho phép.

## 4. Thu thập trường dữ liệu đủ để phân nhóm

### 4.1. Bản ghi quan sát ví dụ

~~~json
{
  "timestamp": "2026-12-08T10:20:01.420+07:00",
  "observer": "edge-gateway",
  "logical_request_id": "action-129",
  "request_id": "req-0042",
  "attempt_index": 2,
  "outcome": "http_503",
  "response_origin": "proxy-local",
  "duration_ms": 802,
  "route_id": "orders-read",
  "client_egress_region": "region-east",
  "edge_pop": "pop-east-1",
  "backend_region": "region-east",
  "backend_zone": "az-b",
  "backend_service": "orders-api",
  "backend_instance": "pod-uid-abc",
  "backend_revision": "rev-42",
  "client_source_public_ip": "198.51.100.44",
  "client_to_edge_family": "IPv6",
  "destination_vip": "2001:db8:40::20",
  "edge_to_origin_family": "IPv4",
  "upstream_target_ip": "10.40.5.20",
  "transport": "TCP",
  "http_protocol": "HTTP/2",
  "tls_sni": "api.example.test",
  "trace_id": "trace-0042",
  "sampled": true
}
~~~

Đây là **schema minh họa**, không phải log chuẩn của một sản phẩm. Ghi `unknown` nếu dữ liệu không có; đừng gán backend bằng cách suy từ vùng hay VIP. Một gateway có thể chỉ biết client family, còn backend nhận IPv4 từ proxy.

### 4.2. Cần liên kết nhiều nguồn quan sát

| Dữ liệu | Khóa liên kết | Các trường quan trọng |
| --- | --- | --- |
| Client/SDK | Logical request ID | Final outcome, retries, chosen IP |
| CDN edge | Edge request ID | PoP, client source/family, error details |
| Regional LB | Request/connection ID | Selected target, target status, region |
| Sidecar/proxy | Trace ID/attempt | Upstream cluster/IP, flags, retries |
| Backend | Request ID/Pod UID | Revision, application status, latency |
| DNS/resolver | Name/client/time | A/AAAA, TTL, split horizon |
| Flow/NAT | Original/transformed 5-tuple | Accept/drop, source/dest after NAT |
| PCAP | Interface/5-tuple/timestamp | SYN/RST/retransmits/ICMP |
| Rollout/alerts | Component/time | Config revision, health, restarts |

Có lỗi **không tới backend**: DNS timeout, TCP connect failure, TLS error và LB local reply. Chúng phải nằm trong nhóm `backend=not_selected/unknown` khi phân tích phía client/edge; nếu chỉ join vào backend access logs, những lỗi này biến mất khỏi mẫu.

### 4.3. ID, thời gian và tính tin cậy

Request ID có thể bị đổi qua CDN/gateway, SDK retry có thể tái sử dụng hoặc tạo mới ID, trace có thể sampled, và HTTP/2 multiplex nhiều streams trên một TCP connection. Khi không có correlation ID end-to-end, dùng 5-tuple, timestamps đã đồng bộ, upstream target, trace parent/span và attempt order để nối **có giới hạn**, ghi mức chắc chắn. Không gọi hai dòng cùng IP và cùng giây là cùng request nếu chưa chứng minh.

### 4.4. Ghi IPv4/IPv6 riêng cho từng đoạn

~~~text
Client IPv6 ─────► CDN IPv6 VIP
                      |
                      +──── IPv4 to origin LB
                                  |
                                  +──── IPv4 to app Pod
client_to_edge_family = IPv6
edge_to_lb_family     = IPv4
lb_to_app_family      = IPv4
~~~

Ở đây backend app chỉ thấy IPv4 nhưng sự cố có thể ở đoạn IPv6 client→edge. Cần biết TLS/HTTP/TCP terminate ở đâu để phân nhóm đúng leg.

### 4.5. Privacy, tính đầy đủ và cardinality

Source IP, tenant/user IDs, URL paths và traces có thể nhạy cảm. Tập trung metrics theo region, pool, IP family, status class và backend instance có giới hạn; tránh biến mọi raw IP/user ID thành nhãn Prometheus high-cardinality. Truy vấn logs với RBAC và retention, dùng egress pool/ASN/CIDR khi phù hợp. Kiểm tra log ingestion lag, sampling và dropped records trước khi tính error rate.

## 5. Bẫy thống kê khi phân nhóm

### 5.1. Không tính trung bình thô của các phần trăm

~~~text
Backend A:
  East: 2 failures / 100 requests = 2%
  West: 3 failures / 900 requests = 0.333%
  Total: 5 failures / 1000 requests = 0.5%

Trung bình sai: (2% + 0.333%) / 2 = 1.1665%
Tỷ lệ đúng:     (2 + 3) / (100 + 900) = 0.5%
~~~

Gộp nhóm chỉ khi **không trùng bản ghi** và các nhóm có cùng định nghĩa numerator/denominator. Đừng cộng hai reporters ghi cùng logical request.

### 5.2. Simpson’s paradox có thể đảo chiều kết luận

| Vùng | Backend A | Backend B |
| --- | --- | --- |
| Easy | 1/100 = 1% lỗi | 8/400 = 2% lỗi |
| Hard | 90/900 = 10% lỗi | 11/100 = 11% lỗi |
| **Gộp** | **91/1000 = 9.1%** | **19/500 = 3.8%** |

Trong cả Easy và Hard, A **ít lỗi hơn B**, nhưng khi gộp A lại **có tỷ lệ lỗi cao hơn**, do A nhận nhiều traffic từ vùng Hard. Vì vậy nếu tổng A xấu hơn B, phải so cùng region/time/method/source/family trước khi quy lỗi cho backend.

### 5.3. Retry và fallback có thể che một nhánh lỗi

~~~text
IPv6 first connect attempt -> timeout
IPv4 fallback attempt      -> success
Final application status   -> HTTP 200
~~~

User có thể chỉ thấy latency tăng. Nếu đo final status sẽ bỏ sót IPv6 attempt failures. Nếu đo per-attempt, không được nhầm số attempts là số user requests. Thu first-choice family, fallback family, duration và final outcome.

### 5.4. Sampling có thể khiến tỷ lệ sai nhiều lần

Nếu access logs giữ 100% errors nhưng chỉ 1% successes, `failures / log_lines` không phải traffic error rate. Trace sampling có thể thiên về slow requests. Ưu tiên counters/histograms không sampled với labels có scope đúng; nếu chỉ có sample, báo observed sample không gọi tỷ lệ population.

### 5.5. Group quá nhỏ hoặc không có traffic

`0 lỗi / 0 request` là N/A, không phải 0%. `0/4` chưa chứng minh healthy; `9/10` cần chú ý sample size. Có thể dùng Wilson confidence interval khi quyết định định lượng, nhưng requests trong một burst hoặc retry storm không độc lập. Cần so nhiều time windows và connections/clients.

### 5.6. Multiple comparisons và confounders

Nếu lọc hàng nghìn tổ hợp backend×region×IP×family×method, sẽ có nhóm “rất tệ” do tình cờ. Ghi minimum count, giả thuyết, baseline và đối chứng mới. Các yếu tố gây nhiễu thường gặp: backend revision chỉ deploy một AZ, một family chỉ đi một CDN PoP, một source IP phục vụ tenant lớn, HTTP/2 app version khác, time-of-day hoặc method khác.

### 5.7. Mức ảnh hưởng cục bộ khác tỷ lệ toàn cầu

~~~text
All traffic:      1,000,000 requests / 5 min
Affected subset:     10,000 requests
Subset errors:         8,000
Subset error rate:       80%
Global error rate:      0.8%
~~~

Báo song song global và subset rates, absolute failures và customer impact. Dashboard tổng xanh có thể che một tuyến thanh toán/region cực kỳ xấu.

### 5.8. Phân biệt liên hệ và quan hệ nhân quả

Ví dụ toàn bộ IPv6 traffic qua PoP East còn IPv4 qua PoP West. Quan sát IPv6 lỗi không tách được **family** và **PoP**. Cần IPv4 tại East hoặc IPv6 tại West làm đối chứng, nếu hạ tầng cho phép; nếu không, báo `not proven`. Không bật/tắt route sản xuất để tạo đối chứng mà thiếu phê duyệt.

## 6. DNS, IP đích và IPv4/IPv6: vì sao cùng FQDN cho kết quả khác?

### 6.1. DNS answer khác remote socket IP

~~~text
api.example.test. 60 IN A    203.0.113.20
api.example.test. 60 IN A    203.0.113.21
api.example.test. 60 IN AAAA 2001:db8:40::20
~~~

Một client có thể thực sự kết nối tới một IP khác với IP thấy từ `dig` sau incident, vì stub resolver, split-horizon, cache của browser/JVM/app, GeoDNS/EDNS Client Subnet, HTTP CONNECT proxy, Happy Eyeballs, CDN/anycast hoặc connection reuse. Phải thu **DNS candidates, actual remote IP, thời điểm và network namespace**, không chỉ lookup hostname một lần.

### 6.2. Hai họ địa chỉ có đường đi và policy khác nhau

| Thành phần | IPv4 | IPv6 |
| --- | --- | --- |
| DNS | A | AAAA |
| Source | IPv4 local, NAT/CGNAT thường gặp | IPv6 global/ULA hoặc NAT64 |
| Route | IPv4 FIB/default route | IPv6 FIB/default route riêng |
| Firewall | IPv4 ACL/NAT | IPv6 ACL/ICMPv6 policies |
| PMTU | DF và ICMP Fragmentation Needed | Router không fragment, ICMPv6 Packet Too Big |
| LB | IPv4 VIP/target | IPv6 listener, có thể backend IPv4 |
| Protocol | TCP/UDP/TLS/HTTP | TCP/UDP/TLS/HTTP tương ứng |

IPv4 PASS không chứng minh IPv6 route/firewall/PMTU đúng. Nhưng IPv6 FAIL chưa chứng minh toàn bộ family lỗi nếu chỉ một VIP hoặc một PoP bị lỗi.

### 6.3. Happy Eyeballs và fallbacks

~~~text
Client IPv6 first attempt -> slow or timeout
Client IPv4 fallback       -> TCP/TLS/HTTP 200
User final status          -> 200 with increased latency
~~~

Thứ tự và độ trễ thử khác theo implementation/OS; không được giả định v6 luôn thử trước. Để nhìn ra lỗi, thu first-attempt choice, per-attempt outcome, final socket IP/family, latency và retries. Dashboard chỉ ghi final 200 sẽ bỏ sót v6 failure.

### 6.4. Anycast IP không đại diện một PoP duy nhất

Cùng anycast VIP `203.0.113.20` có thể được phục vụ ở hai CDN PoPs khác nhau theo source ASN, BGP và thời gian. Nếu cả hai tests cùng IP mà một bên lỗi, cần edge/PoP ID từ provider logs hoặc thông tin đáng tin; không kết luận “backend giống nhau” vì VIP giống.

### 6.5. NAT, CGNAT, SNAT và source identity

Client local `192.0.2.10` có thể egress qua `198.51.100.44`; khi chuyển WAN/gateway/region thành `198.51.100.45`, partner allowlist hoặc WAF có thể chặn. Thu NAT translation và partner-observed source IP đúng request/time; generic public website PASS không chứng minh partner allowlist PASS.

Một public source IP có thể đại diện hàng nghìn users qua CGNAT hoặc proxy; cần đối chiếu tenant/method/route/rate-limit key nếu có quyền, không tự gán mỗi IP một người.

### 6.6. NAT64/DNS64 và IPv6-only networks

~~~text
IPv6-only client
    -> DNS64 synthesized AAAA (nếu áp dụng)
    -> NAT64 gateway
    -> IPv4-only service
~~~

Nếu chỉ lỗi trên mobile IPv6-only users, phân biệt native AAAA với DNS64 synthetic response, NAT64 session capacity, routing chiều về, IPv4 literals/464XLAT và proxy policy. Không mặc định mọi IPv6 request đi IPv6 end-to-end.

### 6.7. MTU và ICMPv6

Nếu SYN/TLS nhỏ tốt nhưng response lớn qua IPv6 stall, kiểm tra PMTU/MSS, ICMPv6 Packet Too Big, encapsulation overhead và retransmissions. Với IPv4, kiểm tra DF/ICMP fragmentation-needed tương ứng. Cần loại trừ application body-size limits, server latency hoặc HTTP/2 flow control trước khi giảm interface MTU; không tắt IPv6 để che lỗi.

### 6.8. IP family phải gắn với từng network leg

~~~text
Client IPv6 -> CDN IPv6 VIP
                  |
                  +-- IPv4 TCP to origin LB
                         |
                         +-- IPv4 TCP to backend Pod
client_to_edge_family = IPv6
edge_to_origin_family = IPv4
origin_to_app_family  = IPv4
~~~

Backend Pod chỉ nhìn thấy IPv4 không phủ nhận lỗi thuộc **IPv6 client→CDN leg**. Khi group theo family, ghi hop/observer và TCP termination boundary.

## 7. Backend, load balancing và connection reuse

### 7.1. Một service có thể có nhiều targets

Phân biệt logical service `orders-api`, LB target group `orders-east`, backend instance/Pod UID `pod-B-42`, actual upstream target `10.40.5.20:8080` và deployment revision `rev42`.

Một DNS lookup tới VIP không chứng minh request đi instance nào. Cần LB/sidecar upstream target logs, tracing hoặc backend request ID. Một HTTP 503 do gateway local reply có thể không có target nào được chọn; đặt backend `not_selected` thay vì gán cho một instance gần thời điểm.

### 7.2. Tại sao backend B có vẻ lỗi 10%?

~~~text
Target group:
  app-A: weight 45%, healthy
  app-B: weight 10%, almost all requests fail
  app-C: weight 45%, healthy

Global observed failure rate ≈ 10%, IF distribution as expected.
~~~

Đây là **giả thuyết**, không kết luận. LB weights khác actual traffic do retries, stickiness, health ejection, queue and connection-level routing. Cần per-target attempts, error origin và backend logs.

### 7.3. Instance identity phải có thời gian

Kubernetes Pod IP có thể được tái sử dụng sau rollout, service ClusterIP không phải PodIP, backend app revision có thể khác dù tên Pod tương tự. Group logs bằng **Pod UID/instance ID + revision + time interval**; không group một IP của cả tuần như một server bất biến.

### 7.4. Connection reuse khiến new-flow probe không đại diện existing-flow

~~~text
T0: HTTP/2 TCP connection C1 -> backend B, several gRPC streams
T1: B becomes unhealthy, new LB selection excludes B
T2: New TCP C2 -> backend A -> success
T3: Existing C1 continues to B -> streams fail until reconnect
~~~

Nếu `curl` mở C2 PASS mà app vẫn lỗi trên C1, không phải mâu thuẫn. Cần connection generation, 5-tuple, HTTP2 streams, GOAWAY/RST_STREAM, idle timeout, LB draining và SDK retry.

### 7.5. Backend health check chỉ đại diện health endpoint

Backend trả `GET /health = 200` chưa chứng minh `POST /v1/payments`/DB/cache/authorization hoạt động. Nhóm theo method/route/tenant nếu phù hợp, nhưng giữ định nghĩa SLO chung khi so. Backend đang bị LB eject có thể `0 app errors` vì không còn request; `0/0=N/A`.

### 7.6. AZ/node/dependency có thể là root cause ẩn

Nếu app-B và app-D ở AZ-B fail, còn app-A/C ở AZ-A PASS, shared cause có thể là CNI/node network, AZ NAT gateway, DB replica, resolver, storage hoặc same revision. Dùng bảng **backend × AZ × revision × route × time**; không tuyên bố zone networking lỗi nếu B/D cũng là revision duy nhất có bug.

### 7.7. Chiều trả về và stateful firewall

SYN có thể tới backend nhưng SYN-ACK đi qua firewall/NAT khác thiếu state hoặc route asymmetric, gây timeout. Ghi source sau NAT, exact destination/port, return FIB và flow logs. Forward path đúng chưa đủ chứng minh full connection; client capture chỉ thấy outbound không chứng minh backend có reply.

### 7.8. Kết luận cấp backend cần dữ liệu

Ví dụ câu kết luận được hỗ trợ:

> “Trong 10:20–10:25 UTC, 145/800 upstream attempts đến Pod UID B (rev42, AZ-B) timeout/503; cùng route ở Pod UID A (rev42, AZ-A) là 4/770. LB log xác nhận selected target; 503 do gateway tự tạo được tách. Giả thuyết: node/AZ-B path hoặc phụ thuộc của Pod B. Chưa chứng minh toàn bộ AZ-B network lỗi.”

Không dùng “backend có vấn đề” để hợp lý hóa restart/reroute thiếu approval.

## 8. Phân biệt vùng/zone, PoP, egress và backend region

### 8.1. Có nhiều nghĩa khác nhau của “region”

~~~text
User origin U
    -> corporate VPN egress E
    -> CDN PoP C
    -> regional ingress I
    -> application backend region B / AZ-b
    -> database region D
~~~

User region, VPN egress, CDN PoP, ingress region, backend region/AZ, database region và synthetic probe region **không tương đương**. GeoIP có thể sai vì VPN, CGNAT, mobile ISP, satellite, anycast. Ghi `region_type`, source của dữ liệu và observation point; không suy vị trí cá nhân khi không cần.

### 8.2. Region correlation có thể do revision hoặc dependency

Nếu backend r42 chỉ triển khai ở AZ-B, lỗi “AZ-B” cũng có thể là lỗi release r42. Nếu các Pods ở AZ-B cùng timeout khi gọi DB replica D, root cause có thể nằm ở dependency region D, không phải client→AZ-B network. So **backend × AZ × revision × route × window** và trace span tới dependency.

### 8.3. Cross-zone, locality và LB health

Kiểm tra LB target health/ejection, cross-zone balancing, locality routing, weighted targets, endpoint traffic allocation và return route. Khi một AZ bị healthy probe eject, traffic dồn sang AZ khác khiến error rate ở AZ mới tăng; điều này không chứng minh AZ mới là origin của sự cố.

### 8.4. Anycast/ASN tạo “một IP, nhiều đường”

Cùng VIP `203.0.113.20` có thể được announce từ PoP East và West. Source ASN-A đến East PASS, ASN-B đến East FAIL do peering/return path, ASN-B tới West PASS. Cần PoP ID và source network từ edge logs/provider, không gọi VIP cùng IP là cùng physical backend.

### 8.5. Regional failover không chỉ là DNS

DNS/GSLB/anycast có thể đổi remote edge/backend region. Existing TCP connections có thể tiếp tục tới edge cũ do keepalive, trong khi new sessions đã vào region mới. Cloud failover cũng có thể đổi NAT source IP/partner ACL, route chiều về, TLS certificate, DB replica consistency và firewall policy. Group new connection và reused connection riêng, không tuyên bố toàn bộ người dùng cùng chuyển region tại một thời điểm.

## 9. Metrics và logs: nhóm có mẫu số và provenance

### 9.1. Metric example cần kiểm schema trước khi chạy

Ví dụ PromQL **chỉ mang tính hình thức**, metric/labels phải xác minh trong hệ thống thực:

~~~promql
sum by (backend_region, backend_zone, backend, ip_family) (
  rate(http_requests_total{reporter="gateway",outcome="error"}[5m])
)
/
sum by (backend_region, backend_zone, backend, ip_family) (
  rate(http_requests_total{reporter="gateway"}[5m])
)
~~~

Chỉ áp dụng nếu numerator là subset của denominator, labels/counter units tương ứng, reporter được chọn ghi đúng một observation unit/record. `http_requests_total` và những nhãn này có thể **không tồn tại** trên môi trường cụ thể.

### 9.2. Ghi cả failed/total/observer/window

~~~text
Group: B / East / IPv6
Window: 10:20–10:25 UTC
Reporter: edge
Unit: upstream attempt
Failures: 105
Total: 600
Error rate: 17.5%
Data completeness: must verify log sampling and counter resets
~~~

Không gọi missing metric bằng 0. Nếu backend target chưa được chọn do proxy 503 local reply, giữ nhóm backend=unknown/not_selected để tránh mất lỗi.

### 9.3. SQL group theo same attempt unit

Giả sử bảng `gateway_upstream_attempts` có **một record mỗi upstream attempt**, full sampled và `request_outcome` chỉ `success`/`error`:

~~~sql
SELECT
    backend_region,
    backend_zone,
    backend_instance,
    client_ip_family,
    COUNT(*) AS total_attempts,
    SUM(CASE WHEN request_outcome = 'error' THEN 1 ELSE 0 END)
       AS failed_attempts,
    100.0 * SUM(CASE WHEN request_outcome = 'error' THEN 1 ELSE 0 END)
      / NULLIF(COUNT(*), 0) AS error_pct
FROM gateway_upstream_attempts
WHERE event_time >= TIMESTAMP '2026-12-08 03:20:00'
  AND event_time <  TIMESTAMP '2026-12-08 03:25:00'
  AND route_id = 'orders-read'
GROUP BY backend_region, backend_zone, backend_instance, client_ip_family
ORDER BY failed_attempts DESC;
~~~

Ví dụ UTC 03:20 tương ứng +07:00 10:20. Với database kiểu `timestamp with time zone` và timezone config, phải xác minh cách parse trước; đây không phải query phù hợp mọi database. Nếu dữ liệu đã có duplicate reporter/attempt logs, phải dedup trước.

### 9.4. Tách final requests và retry attempts

~~~text
User final_error_rate = final_errors / logical_requests
Upstream_error_rate   = failed_attempts / all_attempts
Retry amplification   = all_attempts / logical_requests
~~~

Một final HTTP 200 có thể che hai failed attempts. Khi retry amplification tăng, backend offered load có thể tăng, gây overload; cần so p99, queue và error budgets, không tự tăng retries.

### 9.5. Một HTTP status không chỉ ra ai tạo lỗi

| Kết quả | Phải phân biệt |
| --- | --- |
| HTTP 429 | CDN/gateway/app rate limit, IP/tenant quota |
| HTTP 502 | Proxy-local reset/TLS/protocol error hay app upstream |
| HTTP 503 | No healthy upstream/overflow hay app maintenance |
| HTTP 504 | Gateway/route deadline, backend xử lý muộn |
| HTTP 403 | WAF/allowlist/auth/identity policy |
| gRPC UNAVAILABLE | Stream/transport/route/backend |
| gRPC DEADLINE_EXCEEDED | Client deadline, proxy timeout, app wait |
| No HTTP status | DNS/TCP/TLS failure trước HTTP response |

Cần response source, gateway/Envoy flags/details và app logs, không gán proxy-local 503 cho backend gần thời gian xảy ra.

### 9.6. Từ request đơn đến group population

1. Lấy một request lỗi và một request tốt cùng route/time, xác minh flow/hops.
2. Thu client final status, per-attempt IP/family, proxy upstream target, backend ID.
3. So DNS/SNI, source NAT, return path, response origin.
4. Chỉ sau đó dùng các labels đã xác minh để tính grouped rates.
5. So baseline, sample count, revision, client version và route.
6. Nếu group nổi bật, xác minh bằng request/trace độc lập cùng điều kiện.

### 9.7. Chi tiết từ thấp lên cao nhưng tránh high cardinality

Group theo region và family để nhìn xu hướng, theo VIP/PoP/target pool để thu hẹp, rồi backend instance/revision hoặc source NAT pool khi nghi vấn. Raw client IP/tenant IDs trong logs cần RBAC/retention, **không biến mọi raw IP thành metric labels** khiến số time series nổ và lộ thông tin.

## 10. Linux: kiểm tra cùng source, hostname, IP và family

### 10.1. Ghi context trước phép thử

~~~text
Timestamp/timezone:
Source host, Pod, namespace, VRF, interface:
Destination FQDN, port, HTTP method:
Actual remote IP / IP family:
Client local source IP / egress NAT IP:
Proxy, VPN, mesh and DNS resolver:
TLS SNI and HTTP Host:
Client final outcome, retries and duration:
~~~

Test từ laptop ngoài production VPC có thể dùng CDN PoP, DNS resolver, CA store và NAT khác. Dùng **đúng network context bị lỗi** hoặc đánh dấu đây là đối chứng khác bối cảnh. Chỉ thử endpoint read-only được owner chấp thuận.

### 10.2. Xem A/AAAA và NSS

~~~bash
date --iso-8601=seconds
dig +short api.example.test A
dig +short api.example.test AAAA
getent ahostsv4 api.example.test
getent ahostsv6 api.example.test
~~~

`dig` dùng resolver/config của nó; `getent` qua NSS; browser/JVM/HTTP proxy có DNS cache riêng. Lệnh chạy **sau lỗi** không chứng minh client đã nhận chính IP đó khi lỗi. Cần actual peer IP từ socket/log/PCAP.

### 10.3. Xem route IPv4 và IPv6

~~~bash
ip -br addr
ip -4 rule show
ip -6 rule show
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
ip -4 route show table all
ip -6 route show table all
~~~

Phải chạy trong đúng network namespace/VRF. `ip route get` là route lookup, **không chứng minh chiều về**, NAT/PBR/flow hash hoặc toàn bộ packet đã chuyển. Khi có nguồn hợp lệ trên host:

~~~bash
ip -4 route get 203.0.113.20 from 192.0.2.10
~~~

Lưu ý `ip rule`, fwmark và policy route có thể dẫn flow app theo table khác.

### 10.4. So HTTPS IPv4 và IPv6 riêng

~~~bash
curl -4 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'

curl -6 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`time_*` là mốc tích lũy từ đầu transfer, không phải mỗi phase duration độc lập. `http_code=000` thường nghĩa chưa có response HTTP hợp lệ. Curl có thể dùng HTTP proxy và TLS backend khác app; quan sát verbose/header/remote IP. **Một PASS đơn lẻ không chứng minh tỷ lệ lỗi bằng 0**.

### 10.5. Ghim IPv4 IP vẫn giữ URL host/SNI

~~~bash
curl -v --resolve 'api.example.test:443:203.0.113.20' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null

curl -v --resolve 'api.example.test:443:203.0.113.21' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

`--resolve` chọn IP cho host:port trong phép thử, giữ hostname trong URL để curl dùng cho SNI, HTTP Host và certificate verification; nếu có proxy CONNECT, đường đi/DNS có thể do proxy điều khiển, phải kiểm tra thực. Phép thử này **không chứng minh DNS resolver production đúng**, vì đã ghim IP.

Không dùng URL `https://203.0.113.20` rồi chỉ thêm HTTP header `Host: api.example.test`: Host nằm sau TLS, không bảo đảm SNI/hostname verifier tương đương.

### 10.6. Ghim IPv6 IP cùng FQDN

~~~bash
curl -v --resolve 'api.example.test:443:[2001:db8:40::20]' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Dạng IPv6 brackets được nhiều phiên bản libcurl hỗ trợ; ghi phiên bản/proxy path và actual remote IP. Nếu connect fail trước TLS, không quy về SAN/CA. Không tắt certificate check bằng `-k`.

### 10.7. Phân biệt HTTP/1.1 và HTTP/2

~~~bash
curl --http1.1 -v --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null

curl --http2 -v --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Điều kiện curl build hỗ trợ HTTP/2, server/proxy negotiation qua ALPN. Kiểm tra protocol thực từ output. Nếu `--http2` FAIL, đừng gọi IPv6 hỏng khi hai thử nghiệm có thể chọn IP/family khác nhau; ghim các biến khi cần.

### 10.8. Kết nối TCP hiện hữu khác kết nối mới

~~~bash
ss -tn
ss -tin
ss -s
~~~

`ss -tin` ở client hiển thị TCP sockets/timers/retransmissions tùy kernel; forwarded flows trên gateway không phải local sockets, cần conntrack/NAT logs đúng thiết bị. HTTP/2 stream connection pool có thể giữ TCP cũ tới backend lỗi; curl mở connection mới PASS không phủ nhận app đang lỗi.

### 10.9. Route/path probes chỉ là tín hiệu phụ

~~~bash
tracepath -4 203.0.113.20
tracepath -6 2001:db8:40::20
~~~

Option support thay đổi theo version. ICMP hop responses bị lọc và ECMP hash khác TCP/443, nên traceroute thiếu hop không chứng minh packet app bị drop. Không dùng probe liên tục/cường độ cao để tạo tải.

### 10.10. Kiểm chứng TLS với IP đã chọn và SNI

~~~bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

OpenSSL sử dụng CA store/provider riêng, không tự tương đương Java/Windows/browser. Nếu không có `-servername`, server có thể gửi default certificate; nếu không có `-verify_hostname`, kết quả CONNECTED chưa chứng minh SAN khớp. So server leaf/intermediate fingerprints giữa IPs khi nghi LB rollout.

### 10.11. Giới hạn quyền và bối cảnh

Không tự cài tools hay tạo privileged debug Pod vào production khi không được phê duyệt. Khi không thể chạy trực tiếp trong namespace lỗi, ưu tiên logs/metrics/flow logs và yêu cầu operator có quyền chạy phép thử tương đương. Ghi `not verified` cho những biến còn thiếu.

## 11. Windows: đối chứng DNS/route/TCP/HTTPS

### 11.1. Đọc interface và route family

PowerShell trên Windows host đã được cấp quyền:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration -All
Get-NetIPAddress | Select-Object InterfaceAlias,IPAddress,AddressFamily,PrefixLength
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetIPInterface | Select-Object InterfaceAlias,AddressFamily,InterfaceMetric,AutomaticMetric
~~~

Lệnh trên mô tả Windows host; WSL/Hyper-V/Docker, enterprise VPN driver và per-app proxy có thể dùng path khác. Không giả định client application thực có cùng route nếu chỉ đo PowerShell shell.

### 11.2. A/AAAA và route lookup cụ thể

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Get-DnsClientServerAddress
Find-NetRoute -RemoteIPAddress 203.0.113.20
Find-NetRoute -RemoteIPAddress 2001:db8:40::20
~~~

Nếu browser dùng DoH hoặc app có DNS cache riêng, `Resolve-DnsName` không tự đại diện request lỗi. Ghi remote socket IP, interface/source address và timestamp.

### 11.3. TCP connect và existing sockets

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
~~~

`Test-NetConnection` mở TCP kết nối **mới**; không xác minh TLS SNI/SAN hoặc HTTP. `Get-NetTCPConnection` snapshot có thể bỏ lỡ reconnect rất nhanh; ứng dụng dùng HTTP/2/gRPC còn phải đọc stream/connection generation tại client.

### 11.4. Dùng curl.exe chứ không nhầm PowerShell alias

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; nếu muốn libcurl, dùng executable `curl.exe` khi có:

~~~powershell
curl.exe -4 -v --connect-timeout 3 --max-time 10 --resolve "api.example.test:443:203.0.113.20" -o NUL "https://api.example.test/health"
curl.exe -6 -v --connect-timeout 3 --max-time 10 --resolve "api.example.test:443:[2001:db8:40::20]" -o NUL "https://api.example.test/health"
curl.exe -V
~~~

Kiểm tra curl build backend (Schannel/OpenSSL...) và proxy settings; CA trust có thể khác Java, trình duyệt và máy Linux. `-4`/`-6` là hướng chọn family, nhưng **trong chế độ proxy**, actual connection path có thể khác; xác minh verbose remote IP.

### 11.5. Kết luận về nhóm Windows

Một lỗi chỉ xảy ra trên Windows có thể do VPN/NRPT/split DNS, proxy PAC, IPv6 route, certificate trust store, OS/client version hoặc HTTP/2 connection pooling. Group theo **client OS/version × family × proxy/egress × remote IP**, không kết luận “Windows không hỗ trợ backend” nếu chưa có phép thử cùng mạng/đích.

## 12. Kubernetes, service mesh, cloud LB và CDN: bằng chứng backend thực

### 12.1. Kiểm tra workload theo đúng context/namespace

Nếu đã có Kubernetes RBAC read-only:

~~~bash
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl get deployments -n shop
~~~

Kiểm tra:

- Pod UID, Pod IP, node, labels, revision, readiness.
- Service targetPort/port, EndpointSlice address type IPv4/IPv6.
- Pod restarts, recent deployment, node/AZ topology labels.
- LB target selected và proxy route, không chỉ Service ClusterIP.
- Namespace, service account, NetworkPolicy và IP family của source.

`kubectl get endpointslices` có thể cần Kubernetes API resource/RBAC thích hợp; thiếu quyền thì ghi hạn chế, không tự cấp cluster-admin. Một Pod Ready không có nghĩa mọi HTTP methods/dependencies hoạt động.

### 12.2. Xác định Pod UID và revision, không chỉ Pod IP

~~~bash
kubectl get pods -n shop -o wide --show-labels
kubectl describe pod -n shop orders-abc-example
kubectl get endpointslices -n shop -o wide
~~~

Tên `orders-abc-example` là placeholder. `kubectl describe` và `-o yaml` có thể lộ metadata, cấu hình và topology; chỉ thu phần phục vụ incident và bảo vệ logs. Pod IP có thể tái sử dụng sau rollout; Pod UID và creation timestamp giúp join theo thời gian.

### 12.3. Nếu mesh/Envoy, đọc đúng outbound target

Istio sidecar deployments có thể cho phép (khi `istioctl` có quyền/phiên bản tương ứng):

~~~bash
istioctl proxy-status
istioctl proxy-config routes frontend-abc-example -n shop
istioctl proxy-config clusters frontend-abc-example -n shop
istioctl proxy-config endpoints frontend-abc-example -n shop
~~~

Kiểm tra effective route theo Host/URI/port, cluster, actual endpoints, locality/health, outlier ejection và retries. Cú pháp tùy version. `SYNCED` không tự chứng minh request đã chọn đúng backend; nếu app ở ambient/waypoint mode, mô hình quan sát có thể khác sidecar.

### 12.4. Kết hợp gateway logs với backend app logs

~~~text
Gateway access log:
  request_id=r-42, client_family=IPv6, upstream_target=10.40.5.20
  final_status=503, response_flag=UO

Backend B app log:
  no request with r-42
~~~

`UO` thường gợi ý proxy upstream overflow; phải đối chiếu exact Envoy version/response details và pool counters. Một HTTP 503 do gateway local reply **không chứng minh backend B tự trả 503** dù upstream target/cluster label có mặt. Nếu client nhận 504 còn app log 200 muộn, deadline tại gateway khác app completion.

### 12.5. Regional/AZ labels có thể là confounder

Trước khi nói lỗi AZ-B, kiểm tra liệu tất cả Pods AZ-B cùng revision, cùng node pool, DB replica, CNI config hoặc autoscaling epoch không. So cross-AZ cùng revision và same route/method/time. Không restart toàn AZ hoặc chuyển traffic production chỉ để kiểm chứng thống kê.

### 12.6. AWS, Azure và GCP: chỉ báo generic, không giả định route policy

Cloud LB/CDN/managed gateway có access/flow logs và target health metrics khác nhau. Tùy architecture:

- AWS: Application/Network Load Balancer target health/logs, VPC Flow Logs, CloudFront/Route 53/TGW khi liên quan.
- Azure: Application Gateway/Front Door/LB diagnostic logs, effective routes, NSG flow logs theo version/availability.
- Google Cloud: Cloud Load Balancing/CDN logs, VPC Flow Logs, Cloud DNS/Cloud Router nếu liên quan.

Các tên tính năng và khả năng lưu source IP/backend ID có thể thay đổi. Cần đọc **cloud account/project/subscription và cấu hình thực** bằng owner, không tự giả định một log luôn chứa mọi trường.

### 12.7. CDN và cache hit/miss

Một CDN edge có thể trả `HIT` từ cache nên **không vào backend**, trong khi cache MISS chuyển tới origin bị 502/504. Nếu group chỉ theo backend logs, HIT successes sẽ không tồn tại và denominators khác. Cần edge cache status, origin fetch status, PoP, client IP family và response source.

Ví dụ lỗi chỉ cache MISS từ PoP East không tự nghĩa backend East lỗi; có thể là đường PoP East→origin hoặc origin shield policy. Đối chứng cùng object/cache policy, đúng thời điểm và được phép, không xóa cache toàn CDN để làm test.

### 12.8. Nếu nhiều LB hops, phải chọn hop cần group

~~~text
Client (IPv6)
    -> CDN PoP East (HTTP 200/502)
    -> Global LB (origin fetch)
    -> Regional LB East
    -> Pod B (IPv4)
    -> DB West
~~~

“backend” trong CDN log có thể là **regional LB**, còn backend trong app log là Pod B. Ghi `backend_level`: origin cluster, target group, Pod, downstream dependency. Không so hai fields tên backend nhưng khác tầng như cùng một phân loại.

### 12.9. Đối chứng canary đúng identity, không ép route sản xuất

Nếu có môi trường lab/canary đã được triển khai và owner cho phép, có thể thử cùng Host/route/method tới một backend target, một region hoặc family, với tải rất nhỏ. Không bypass authentication/mTLS để gọi direct PodIP rồi kết luận Service path bị lỗi; test direct chỉ cho biết một đường khác. Với production, ưu tiên logs/metrics/trace hiện có thay vì can thiệp LB weights/health target.

## 13. Packet capture và flow logs: tìm điểm đầu tiên không chuyển tiếp được

### 13.1. Vẽ các điểm quan sát theo từng connection leg

~~~text
C1 client socket/network namespace
  -> C2 enterprise egress NAT/proxy
  -> C3 CDN/edge VIP
  -> C4 regional LB/ingress
  -> C5 backend Pod/node
  -> C6 backend dependency
  -> chiều phản hồi có thể đi đường khác
~~~

Nếu CDN/LB terminate TLS/TCP rồi mở upstream connection mới, 5-tuple, TCP sequence và IP family **thay đổi theo leg**. Dùng request ID/trace/spans để nối logical request, còn 5-tuple để kiểm tra mỗi TCP leg. Không ghép TCP sequence của C1 với C5 như cùng một connection nếu có reverse proxy.

### 13.2. Capture nhỏ, theo quyền và đúng interface

Trên endpoint Linux được phép:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 100 '((host 203.0.113.20 and tcp port 443) or (host 2001:db8:40::20 and tcp port 443))'
~~~

Nếu nghi ICMP/path MTU:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 100 'icmp or icmp6'
~~~

`-c 100` giới hạn packet count **nhưng không giới hạn thời gian** khi traffic ít; dùng supervision/stop theo runbook. Snaplen nhỏ vẫn có thể lộ topology và dữ liệu nhạy cảm. Không chuyển raw PCAP ra ngoài RBAC/retention. Capture qua SPAN/cloud flow logs có thể sampling/drops, NIC offloads có thể làm kích thước packet quan sát khác wire.

### 13.3. Bảng tín hiệu và bằng chứng bổ sung

| Pattern ở đúng hop | Nhánh cần kiểm tra | Chưa thể khẳng định |
| --- | --- | --- |
| Client SYN, không thấy SYN-ACK | Forward/return route, firewall, listener | Backend đã nhận SYN |
| Backend nhận SYN và gửi SYN-ACK, client không nhận | Return path, NAT, stateful firewall | DNS sai |
| Server phát RST sau SYN | Listener/app/LB reject, stale state | Mạng drop mọi packets |
| ClientHello có, TLS certificate không đến | TLS server/edge/PMTU/packet loss | Truststore thiếu CA |
| TLS alert sau certificate | PKIX/SNI/mTLS/algorithm | Một nguyên nhân TLS duy nhất |
| TLS hoàn thành, HTTP 503 | Gateway local reply hay backend response | Backend luôn tạo 503 |
| Retransmissions trên payload lớn | PMTU/MSS/congestion hoặc ứng dụng chậm | Chắc chắn PMTU blackhole |
| C1 stale fail, new C2 PASS | Connection reuse/NAT/route state | Backend hoàn toàn khỏe |
| IPv6 Packet Too Big bị lọc | PMTUD blackhole có thể | Mọi IPv6 flows đều fail |

Một packet không thấy ở một điểm **không đủ** kết luận bị drop: interface/VRF sai, NAT đổi tuple, IPsec mã hóa inner traffic, ECMP path khác, filter/capture loss hoặc timestamp lệch.

### 13.4. Source IP trước và sau NAT

~~~text
C1: 192.0.2.10:50123 -> 203.0.113.20:443
C2: 198.51.100.44:62011 -> 203.0.113.20:443
C2 return: 203.0.113.20:443 -> 198.51.100.44:62011
C1 return: 203.0.113.20:443 -> 192.0.2.10:50123
~~~

NAT gateway logs và partner-observed IP là bằng chứng về public egress source; client socket source không tự nói partner thấy gì. Với intermittent failures theo source IP, phải kiểm tra cả NAT mapping, firewall session và chiều reply.

### 13.5. TLS/HTTP và QUIC bị mã hóa

PCAP không tự giải mã HTTP request/response trong TLS/QUIC. TLS 1.3 mã hóa phần lớn handshake sau ServerHello; SNI có thể không nhìn thấy nếu có ECH. QUIC/HTTP3 trên UDP không dùng TCP SYN/RST semantics. Đọc structured edge/app/client logs để xác định HTTP/gRPC status và request ID, dùng PCAP để đo timing/transport behavior. Không bật TLS session-key logging trên production trái security policy.

## 14. Thử nghiệm nhóm có đối chứng nhưng không phá đường đi

### 14.1. Một biến mỗi lần

Nếu nghi một IPv4 destination IP lỗi, có thể dùng `curl --resolve` trên source được phép:

| Biến | Test A | Test B |
| --- | --- | --- |
| Source/egress | Same Pod/VPN | Same |
| FQDN/Host/SNI | `api.example.test` | `api.example.test` |
| Target IP | `203.0.113.20` | `203.0.113.21` |
| Port/method | TCP 443, GET health | Same |
| TLS CA/proxy | Same | Same |
| Time/load | Cửa sổ gần nhau | Same |
| Outcome | Code/error + phase times | Code/error + phase times |

`--resolve` ghim VIP IP nhưng **không** chắc ghim backend sau CDN/LB. Nếu proxy tự resolve, phải xác minh actual path. Đừng gọi test direct PodIP (bypass mTLS/NetworkPolicy) tương đương service path.

### 14.2. Factorial matrix chỉ gồm các tổ hợp có thật

Ví dụ so hai A-record IP, một AAAA-record IP và hai source egress regions; mỗi IP đã gắn với family tương ứng. Không có tổ hợp “IPv4 IP với IPv6 family” để tạo đủ ô ma trận nhân giả. Nhóm theo **các tổ hợp hợp lệ** và ghi không có mẫu (N/A) thay vì điền 0.

### 14.3. Giảm nhiễu theo thời gian

Không chạy 100 tests A lúc 10:00 và 100 tests B lúc 11:00 rồi quy mọi khác biệt cho IP; deploy/load có thể thay. Nếu có canary được phép, luân phiên A/B rate nhỏ trong cùng window, theo dõi external events. Nếu app cần long-lived connection, chia riêng new connection và reused connection.

### 14.4. Probe read-only vẫn tạo traffic

GET/HEAD health có thể tăng logs, tiêu thụ worker/DB, hit quota. Chỉ dùng endpoint được owner chấp thuận, giới hạn số mẫu và tần suất; không gửi POST payment thật hay flood để chứng minh intermittent rate. Một CDN cache HIT không đi backend, nên không đại diện cache MISS; ghi cache status.

### 14.5. Không dùng bypass security để tạo PASS giả

`curl -k`, tắt hostname verification, bỏ mTLS hoặc gọi direct PodIP có thể thay đổi TLS identity/policy. Muốn so IP theo đúng HTTPS, giữ URL hostname, SNI và CA verification. Nếu production bắt buộc proxy/VPN, đối chứng phải đi cùng path hoặc ghi rõ khác biệt.

### 14.6. Khi không đủ đối chứng

Nếu chỉ có East IPv6 traffic và không có West IPv6, không thể tách family khỏi region. Thay thế bằng passive logs trước/sau rollout, source egress khác, same backend qua family khác nếu có, CDN PoP evidence hoặc canary lab được phê duyệt. Ghi `not proven` thay vì sửa routing/AAAA theo phỏng đoán.

## 15. Quy trình 14 bước khoanh vùng

1. **Định nghĩa triệu chứng:** DNS/TCP/TLS/HTTP/gRPC error, request route/method, UTC window và business impact.
2. **Chọn đơn vị đo:** logical requests, upstream attempts hay connections; không trộn denominator.
3. **Chụp baseline:** final errors, per-attempt errors, latency, relevant deployments và route changes.
4. **Chọn mẫu:** một request lỗi và một request thành công cùng route/time nếu có.
5. **Vẽ hops:** client, DNS/NAT/proxy, CDN/PoP, LB, backend, dependency và chiều về.
6. **Ghi IP/family thực:** A/AAAA, chosen socket IP, post-NAT source, family từng leg.
7. **Gắn backend identity:** target pool, Pod UID/instance, revision, region/AZ và response source.
8. **Lập nhóm:** backend × vùng × IP nguồn/đích × family với counts và time bucket.
9. **Chống thống kê sai:** sampling, retry, 0 denominator, double-count, small sample, confounders.
10. **Đọc control plane:** DNS, LB target health, route/FIB, firewall policy, endpoint discovery.
11. **Đọc data plane:** TCP/TLS/HTTP logs và flow/packet evidence tại hai chiều.
12. **Đối chứng an toàn:** đổi một biến, ghim IP giữ SNI khi phù hợp, rate nhỏ và đúng auth/proxy.
13. **Kết luận có điều kiện:** observed, hypothesis, not proven, owner và next evidence.
14. **Sửa hẹp có rollback:** nếu root cause được chứng minh, canary và đo lại chính affected subset, global health và security.

Có thể đồng thời có hai lỗi: ví dụ một IPv6 VIP/PoP sai route và một backend Pod bị DB timeout. Đừng ép tất cả requests vào một root cause khi các nhóm có dấu hiệu khác nhau.

## 16. Tình huống A — Chỉ IPv6 East trúng backend B có tỷ lệ 503 cao

**Bối cảnh giả định:** Gateway báo B-East-IPv6 có 105 lỗi / 600 attempts, còn A-East-IPv6 có 2/980 và B-East-IPv4 có 3/1030.

**Bằng chứng cần ghép:**

1. Tách `client_to_edge_family` với `edge_to_backend_family`. Backend có thể chỉ nhận IPv4.
2. Xác minh LB log đã chọn đúng backend B, và 503 do backend hay gateway local reply.
3. So Pod UID/revision/AZ, load, backend DB pool và gateway route/timeout.
4. Kiểm tra IPv6 clients có dùng một PoP/VIP/egress IP riêng dẫn tới B không.
5. Có cùng backend B nhận IPv4 cùng thời điểm không, và A có nhận IPv6 từ cùng PoP không?

**Kết luận:** Tín hiệu bất thường thuộc **tổ hợp ba chiều**, chưa đủ quy IPv6 hoặc backend B riêng là root cause. Ưu tiên split by PoP/revision and response source.

## 17. Tình huống B — Một A record IP có certificate chain sai

**Bối cảnh:** `api.example.test` trả `203.0.113.20` và `203.0.113.21`. Java/curl từ một số clients báo TLS error khi kết nối .21, trong khi .20 PASS.

**Cách kiểm chứng:**

- Thu actual remote IP của failing sockets, không dựa vào một DNS answer khác thời gian.
- Dùng `curl --resolve` tới từng IP với **cùng FQDN, SNI, Host và TLS validation**.
- Dùng `openssl s_client -servername api.example.test -verify_hostname api.example.test -verify_return_error` tới IP có lỗi.
- So server leaf/intermediate fingerprints/SAN và CDN edge deployment timestamps.
- Loại trừ proxy interception hoặc một PoP anycast khác.

**Kết luận:** Nếu chain của .21 khác và không hợp lệ, khả năng là **LB/CDN edge certificate rollout drift**. Không xóa A record vội khi chưa có owner, TTL/cache/failover plan.

## 18. Tình huống C — IPv6 connect timeout nhưng IPv4 fallback che lỗi

**Bối cảnh:** Dashboard user-facing 99.9% success; Java/browser clients có latency tăng 800ms từ một ISP; client telemetry thấy IPv6 connect attempt timeout rồi IPv4 PASS.

**Phân nhóm:** `source_ASN × client_to_edge_family × destination_AAAA × PoP × time`. So IPv6/IPv4 attempts cùng source, route/FIB, firewall và edge listener; dùng limited `curl -4`/`-6` từ đúng network.

**Kết luận:** Final HTTP 200 không chứng minh IPv6 healthy. Cần chứng minh first-attempt failures, fallback và latency, không tắt AAAA toàn cầu trước khi xác định VIP/path bị lỗi.

## 19. Tình huống D — IPv6 payload lớn stall, nhỏ PASS

**Bối cảnh:** TCP handshake, HEAD và small GET qua IPv6 PASS. HTTPS response lớn lặp retransmissions sau chuyển VPN/overlay.

**Evidence:** Actual IPv6 remote IP, payload-size correlation, SYN MSS, ICMPv6 Packet Too Big, capture cả hai chiều, encapsulation overhead và app response timings. So IPv4 cùng method/payload và IPv6 packet sizes từ nguồn giống nhau.

**Kết luận:** PMTU blackhole là giả thuyết mạnh **nếu** có loss theo size và PTB không về. Không giảm MTU hay xóa AAAA khi chưa loại application body limit/HTTP2 flow control và chưa có change plan.

## 20. Tình huống E — Một SNAT public IP bị partner WAF chặn

**Bối cảnh:** Partner API trả 403 hoặc TCP timeout từ egress `198.51.100.45`; egress `198.51.100.44` PASS, dù cùng backend/URL.

**Kiểm tra:**

- Mapping client→NAT pool, thời điểm đổi WAN/region và partner-observed source IP.
- Partner WAF/firewall/allowlist/rate limit key logs và response source.
- Proxy/CDN có rewrite source identity không?
- Same tenant/method/auth/target được giữ giữa tests không?
- HTTPS/Internet public PASS có thể không đại diện partner API.

**Kết luận:** Có thể là **egress identity/policy**, không phải backend app hỏng. Không mở broad allowlist hoặc sửa NAT production trước approval.

## 21. Tình huống F — Một CDN PoP lỗi cho ASN cụ thể dù anycast IP giống

**Bối cảnh:** Hai nguồn cùng kết nối VIP `203.0.113.20`. ASN-X PASS, ASN-Y timeout chỉ khi được route tới PoP East; ASN-Y qua PoP West tốt.

**Chứng minh:** Edge PoP ID và request ID trong CDN logs, source ASN/ISP, BGP/peering/return route evidence, connection attempts và path; không chỉ dựa vào traceroute thiếu hop. Backend logs có thể không nhận request từ failed PoP.

**Kết luận:** Có thể là CDN/ISP peering hoặc edge-specific policy. VIP cùng IP không chứng minh physical edge giống nhau.

## 22. Tình huống G — AZ-B app timeout vì DB replica, không phải ingress network

**Bối cảnh:** Pods ở AZ-B báo 504 khi gọi DB replica D, Pods AZ-A dùng replica khác PASS. Các Pods đều nhận TCP/HTTP requests từ LB bình thường.

**Evidence:** Traces/DB connection pool, app dependency endpoints, AZ-to-DB route, node CPU and DB replica health. So same revision/method/time; loại trường hợp AZ-B chỉ có revision cũ.

**Kết luận:** Group theo AZ phát hiện tập lỗi, nhưng **nguyên nhân nằm ở dependency path/app DB**, chưa phải client→AZ-B network.

## 23. Tình huống H — Chỉ connection cũ tới backend B lỗi

**Bối cảnh:** LB đã eject B, new curl requests tới A 200, nhưng gRPC service giữ HTTP/2 TCP C1 tới B và nhận UNAVAILABLE/stream resets.

**Cách phân tích:**

- Ghi C1 local/remote 5-tuple, connection age/generation, active HTTP2 streams.
- Đọc LB connection draining/idle timer và client pool reuse.
- So new TCP C2 cùng client/route/credentials, backend selected.
- Kiểm tra GOAWAY, RST_STREAM, TCP RST và SDK reconnect behavior.
- Không gộp attempts trên C1 và C2 như cùng traffic path.

**Kết luận:** Connection reuse làm lỗi xuất hiện theo **connection generation**. New-flow PASS không chứng minh existing flows khỏe; sửa keepalive/draining phải theo owner và SLA.

## 24. Tình huống I — Revision khác nhau gây giả tương quan với vùng

**Bối cảnh:** East có revision r43 vừa rollout, West còn r42. Dashboard cho rằng East network lỗi, nhưng tất cả request r43 có cùng application exception.

**Đối chứng:** Cross-tab `backend_region × app_revision × method × time`; đọc deploy timeline, app errors và per-revision rates. Nếu r43 ở West canary cũng lỗi, khả năng revision bug mạnh hơn. Không gọi “region outage” khi dependency là software rollout.

**Kết luận:** Region chỉ là **proxy variable** cho revision; canary/rollback cần team app và change owner.

## 25. Tình huống J — Simpson’s paradox che backend thật

**Bối cảnh:** Backend A nhận phần lớn traffic ở một region khó, backend B nhận phần lớn traffic ở region dễ. Overall A 9.1% lỗi, B 3.8%, nhưng trong mỗi region A lại ít lỗi hơn B.

**Giải:** Dựa trên ma trận ở mục 5.2, không xếp B tốt hơn chỉ từ overall percentages. Cần chuẩn hóa region mix hoặc so từng region/time/route. Nếu traffic mix đổi do LB weights, phải ghi weights trước/sau.

**Kết luận:** Phân tầng có thể **đảo ngược nhận định**, minh chứng tầm quan trọng của mẫu số và yếu tố gây nhiễu.

## 26. Tình huống K — HTTP 503 do proxy overflow, không phải backend B

**Bối cảnh:** Gateway log `503/UO`, upstream pending overflow tăng, backend app B không có request ID tương ứng. Logs vẫn gắn `upstream_cluster=orders-B`.

**Đo:** Proxy response flags/details, circuit-breaker pending/active/connection counters, backend CPU/DB queue và retry attempts. Khi queue đã đầy, proxy có thể trả local 503 trước khi gửi request tới backend.

**Kết luận:** Group lỗi theo `backend_response=503` sẽ sai nếu chỉ có cluster label. Cần nhóm `response_source=proxy-local` và tách overloaded pool khỏi app errors.

## 27. Tình huống L — LB health PASS nhưng business POST FAIL

**Bối cảnh:** `/health` trả 200 trên mọi backend, còn `POST /v1/orders` chỉ lỗi app-C vì DB pool/mTLS downstream hoặc tenant-specific policy.

**Kiểm tra:** Per-method/route, body size, auth/tenant, backend revision, DB dependency spans. LB health chỉ đo một endpoint; default curl GET không tương đương POST write. Không gửi POST tạo đơn thật để test, dùng sandbox/canary read-only hoặc app logs.

**Kết luận:** Đây là lỗi theo **request class/backend**, không tự động là packet loss.

## 28. Tình huống M — DNS split-horizon trả kết quả khác vùng

**Bối cảnh:** On-prem DNS trả private IP/route qua VPN; cloud resolver trả VIP public; một nhóm clients qua một resolver lỗi chỉ vào giờ chuyển policy.

**Evidence:** Resolver identity, DNS A/AAAA answers và TTL tại đúng thời điểm, Java/browser DNS cache, actual socket IP, route/FIB, proxy. Một `dig` sau sự cố có thể trả mới, trong khi active clients còn dùng cached IP cũ.

**Kết luận:** Split DNS/cache và IP routing cần được tách. Không flush DNS toàn tổ chức hoặc sửa global record khi chỉ một resolver policy sai.

## 29. Tình huống N — NAT64 chỉ lỗi trên mobile IPv6-only

**Bối cảnh:** IPv4 desktop PASSED; một số mobile IPv6-only networks dùng DNS64/NAT64 bị connection failures tới legacy IPv4 server.

**Phân tích:** Synthetic AAAA vs native AAAA, NAT64 gateway route/capacity, IPv4 literals trong app, DNS resolver, proxy, actual remote v6 IP và translated v4 backend. So native IPv6 path từ network khác, tránh kết luận IPv6 origin server fail nếu flow thật qua NAT64.

**Kết luận:** Family grouping chỉ là cửa vào, root cause có thể thuộc translation gateway hoặc client behavior.

## 30. Tình huống O — CDN cache HIT che origin failure

**Bối cảnh:** End users ở PoP West nhận cache HIT HTTP 200; PoP East MISS và origin fetch 502/504. Backend app logs có ít requests hơn edge metrics.

**Thu bằng chứng:** Cache status per request, PoP, origin target, edge error details và backend receipt. Không cộng CDN HIT requests vào backend denominator rồi kết luận app lỗi thấp; chúng không tới app.

**Kết luận:** Phân biệt cache HIT/MISS và selected origin là bắt buộc; không purge CDN cache toàn cầu chỉ để tái hiện.

## 31. Tình huống P — HTTP/3/QUIC khác HTTP/2/TCP

**Bối cảnh:** Một số mobile clients dùng QUIC/UDP 443 tới edge và gặp timeout, trong khi HTTPS HTTP/2/TCP 443 PASS.

**Kiểm tra:** Negotiated application protocol, transport UDP/TCP, IP family, client/edge PoP, UDP firewall/ISP filtering, QUIC connection IDs/path validation và edge logs. Không dùng TCP SYN capture để kết luận QUIC có connect refusal; QUIC không có TCP SYN/RST.

**Kết luận:** Cần group `family` và `transport`/`http_protocol` riêng; khác biệt protocol không tự chứng minh IPv6 là nguyên nhân.

## 32. Tình huống Q — Logs được sample thiên lệch

**Bối cảnh:** Dashboard từ log lines báo 40% lỗi tại backend B, nhưng access logging chỉ lưu 100% 5xx và 1% 2xx; Prometheus unsampled counters báo 0.6%.

**Cách phân tích:** Xác minh sampling settings theo outcome/region, drop/ingest delay, reporter duplicates, counter resets, time alignment và metrics scope. Nếu không hiệu chỉnh sampling đáng tin, chỉ báo tỷ lệ trong **mẫu log**, không gọi population error rate.

**Kết luận:** Trước khi tìm root cause của “40% lỗi”, kiểm tra **cách thu dữ liệu**. Sai mẫu số có thể tạo incident giả.

## 33. Tình huống R — Retry làm global success xanh dù backend xấu

**Bối cảnh:** App user request R-42 được gửi đầu tới backend B (503), SDK retry tới A (200). User-facing 200 nhưng retry attempts và backend B errors tăng.

**Cần báo song song:** final logical request success, upstream attempts/failed attempts theo backend, retry amplification, p99 latency, backend saturation và idempotency của methods. Một retry sau POST timeout có thể lặp side effect nếu backend đã commit.

**Kết luận:** Success cuối không phủ nhận upstream instability; không tăng retries không giới hạn để “cải thiện success rate”.

## 34. Ma trận dấu hiệu → phép đối chứng

| Quan sát có mẫu số và timestamp | Nhánh kiểm chứng | Không được kết luận |
| --- | --- | --- |
| B-East-IPv6 17.5%, các nhóm khác ~0.2% | PoP/family/backend/revision confounders | IPv6 toàn cầu hỏng |
| Chỉ IP đích .21 TLS FAIL | SNI/cert chain/LB edge/remote IP | Java/curl CA luôn sai |
| IPv6 first attempts fail, IPv4 final 200 | Happy Eyeballs/fallback latency | User không bị ảnh hưởng |
| Small payload PASS, large v6 FAIL | PMTU/MSS/ICMPv6/size policy | Mọi TCP v6 đều tốt |
| Chỉ egress NAT .45 bị 403 | Partner WAF/allowlist/quota/identity | Backend B chết |
| ASN-Y tới PoP East timeout | Peering/return path/edge policy | Anycast VIP sai ở mọi nơi |
| AZ-B app 504 khi gọi DB | App dependency/replica/zone path | Ingress IPv4 lỗi |
| New C2 PASS, old C1 fails | Connection reuse/draining/NAT state | LB tất cả targets healthy |
| East r43 lỗi, West r42 tốt | Deployment revision vs region | East routing hỏng |
| Overall A rate > B, mỗi region A < B | Simpson's paradox/traffic weighting | A chắc chắn kém hơn B |
| 503/UO proxy-local | Pending/active/connection overflow | Backend app trả 503 |
| Health PASS, POST lỗi | Business method/dependency | L4 không cần kiểm tra |
| Resolver khác trả IP khác | Split DNS/cache/actual socket IP | DNS toàn cầu lỗi |
| Mobile IPv6-only/NAT64 lỗi | DNS64/NAT64/IP literal/route | Native IPv6 origin lỗi |
| CDN HIT 200, MISS 504 | PoP→origin path, cache status | Backend app response rate là toàn traffic |
| HTTP3 FAIL, HTTP2 PASS | UDP path/QUIC/ALPN family | IPv6 là root cause |
| 40% errors chỉ từ sampled logs | Sampling/denominator/reporter | Backend đang 40% lỗi |
| Final 200, attempts 503 tăng | Retry masking/load/idempotency | Upstream không có sự cố |

## 35. Mẫu biên bản sự cố phân nhóm nhiều chiều

Mẫu này dùng **địa chỉ và số liệu giả định**, không phải dữ liệu thực. Cố tình có các ô `UNKNOWN` để nhắc rằng không được biến giả thuyết thành fact.

~~~yaml
incident_id: NET-INTERMITTENT-20261208-002
lesson: "Phân nhóm lỗi theo backend, vùng, địa chỉ IP và họ giao thức"
status: investigating
window:
  start_utc: "2026-12-08T03:20:00Z"
  end_utc: "2026-12-08T03:25:00Z"
  timezone_display: "Asia/Ho_Chi_Minh, UTC+07:00"
  clock_sync_between_hops: "chưa xác minh"
scope:
  service: orders-api
  endpoint_fqdn: api.example.test
  route_id: orders-read
  method: GET
  path_redacted: "/v1/orders/health"
  impact_type: "HTTP 503 / timeout"
  affected_user_count: "UNKNOWN"
  user_facing_error_rate: "UNKNOWN"
  affected_regions: ["region-east"]
  source_networks: ["ASN/source egress unknown"]
  service_slo: "owner cần cung cấp"
observations:
  observer: "ingress gateway (giả định)"
  event_unit: upstream_attempt
  sample_policy: "unsampled? chưa xác minh"
  retries_counted_separately: true
  reporter_deduplicated: "chưa xác minh"
  backend_selection_recorded: "chưa xác minh"
  response_source_recorded: "chưa xác minh"
  log_ingest_delay: "chưa đo"
  counter_resets: "chưa kiểm tra"
  grouping_dimensions:
    - backend_instance
    - backend_region
    - backend_zone
    - source_egress_ip
    - destination_vip
    - client_to_edge_family
    - edge_to_origin_family
  groups:
    - backend: "B"
      backend_instance_id: "pod-uid-abc (ví dụ)"
      backend_revision: "r42 (ví dụ)"
      backend_region: region-east
      backend_zone: az-b
      client_ip_family: IPv6
      egress_ip: "198.51.100.44 (ví dụ)"
      destination_vip: "2001:db8:40::20 (ví dụ)"
      failed_attempts: 105
      total_attempts: 600
      error_pct: 17.5
    - backend: "A"
      backend_instance_id: "pod-uid-def (ví dụ)"
      backend_revision: "r42 (ví dụ)"
      backend_region: region-east
      backend_zone: az-a
      client_ip_family: IPv6
      egress_ip: "same pool? cần xác minh"
      destination_vip: "2001:db8:40::20 (ví dụ)"
      failed_attempts: 2
      total_attempts: 980
      error_pct: 0.204
    - backend: "B"
      backend_instance_id: "pod-uid-abc (ví dụ)"
      backend_revision: "r42 (ví dụ)"
      backend_region: region-east
      backend_zone: az-b
      client_ip_family: IPv4
      egress_ip: "198.51.100.44 (ví dụ)"
      destination_vip: "203.0.113.20 (ví dụ)"
      failed_attempts: 3
      total_attempts: 1030
      error_pct: 0.291
path:
  client_real_location: "UNKNOWN; không suy từ GeoIP"
  client_egress_region: region-east
  cdn_pop: "chưa xác minh"
  cdn_anycast_or_dns_geo: "chưa xác minh"
  dns_candidates_a: ["203.0.113.20", "203.0.113.21"]
  dns_candidates_aaaa: ["2001:db8:40::20"]
  actual_remote_ip_of_failing_request: "UNKNOWN"
  client_local_source_ip: "UNKNOWN"
  source_ip_after_snat: "UNKNOWN"
  edge_to_lb_family: "UNKNOWN"
  lb_to_app_family: "UNKNOWN"
  lb_selected_target: "UNKNOWN"
  reverse_path: "NOT VERIFIED"
  tls_sni_and_certificate: "NOT VERIFIED"
  http_protocol_and_transport: "HTTP/2 over TCP; giả định"
  connection_reused_or_new: "UNKNOWN"
  retry_fallback_behavior: "UNKNOWN"
backend:
  target_health_and_outlier_ejection: "UNKNOWN"
  pod_uid_and_revision_at_time: "UNKNOWN"
  node_zone_dependency: "UNKNOWN"
  cpu_gc_db_pool_and_queue: "UNKNOWN"
  application_received_request: "UNKNOWN"
  proxy_local_response_flag: "UNKNOWN"
  app_or_gateway_response_origin: "UNKNOWN"
evidence:
  - "Gateway per-attempt aggregated table (ví dụ, chưa xác nhận)"
  - "Cần LB target selection logs cùng request ID"
  - "Cần client first-attempt/fallback và actual IP"
  - "Cần đúng-hop PCAP hoặc flow logs nếu lỗi transport"
hypotheses:
  - "Một IP/PoP/IPv6 client leg lỗi chỉ khi route tới B"
  - "Node/AZ-B hoặc revision B có dependency issue"
  - "Proxy local 503/timeout bị gán nhầm là backend 503"
not_proven:
  - "Chưa tách IP family khỏi PoP/target revision"
  - "Chưa chứng minh backend B thực trả lỗi"
  - "Chưa có route/return evidence của source sau NAT"
next_safe_actions:
  - "So một request lỗi và một request tốt cùng method/time"
  - "Thu LB target, proxy response flags và Pod UID"
  - "Đối chứng cùng FQDN/SNI bằng curl --resolve trên nguồn được phép"
  - "Tính lại logical request vs upstream attempt error rates"
  - "Theo dõi app CPU/DB, source NAT và return path nếu liên quan"
change_control:
  proposed_change: "NONE until evidence"
  owner: "networking, edge/CDN, SRE, backend service"
  approval: "NOT REQUIRED for read-only; probes cần owner cho phép"
  canary: "chỉ áp dụng khi được phê duyệt"
  rollback: "lập trước mọi change"
security:
  personal_ip_retention: "restricted"
  raw_pcap_access: "restricted"
  token_or_private_key_in_ticket: false
~~~

Điền dữ liệu thật **chỉ từ nguồn được kiểm chứng**: metrics/structured logs/traces, bản chụp route/health, result probes và packet captures theo quyền. Mẫu số phải có đầy đủ reporter, unit, window, sampling, source/destination/region meanings. Không đưa public client IP nguyên vẹn, token, certificate key, auth headers hay raw PCAP lên hệ thống không được phân quyền.

## 36. Mẫu bảng trình bày kết quả cho người trực sự cố

| Group | Failures / total | Error rate | Tương quan | Bằng chứng còn thiếu |
| --- | --- | --- | --- | --- |
| B-East-IPv6 | 105/600 | 17.5% | Nổi bật | Backend revision, edge PoP, response source |
| A-East-IPv6 | 2/980 | ~0.2% | Đối chứng | Same route/method/source? |
| B-East-IPv4 | 3/1030 | ~0.3% | Đối chứng | Same PoP/source/connection reuse? |
| B-West-IPv6 | 3/970 | ~0.3% | Đối chứng | Có same backend version không? |
| Unknown backend, East-IPv6 | 90/400 | 22.5% | Có thể lỗi trước backend | Proxy-local, DNS/TCP/TLS logs |
| A-West-IPv4 | 0/0 | N/A | Không nhận traffic | Ejection/health hoặc thiếu logs |

Khi báo cáo cho ứng dụng/đội mạng: **đưa số tuyệt đối và mẫu số cùng tỷ lệ, nêu observation unit và timeline**, đề xuất “tiếp tục xác minh selected backend + PoP” thay vì “restart backend B” khi chưa có root cause evidence.

### 36.1. Nhãn trạng thái điều tra

- **OBSERVED:** có log/counter/packet/request ID minh chứng, đã xác minh timestamp và scope.
- **HYPOTHESIS:** lời giải có thể kiểm chứng, gắn phép đo tiếp theo và owner.
- **NOT PROVEN:** dữ kiện chưa có, độ tin cậy thấp hoặc confounder chưa được tách.
- **REJECTED:** giả thuyết bị dữ liệu đối chứng phủ định, ghi lý do.
- **VERIFIED:** cơ chế lỗi đã được quan sát/kiểm chứng trong scope và thời gian định nghĩa, chưa đồng nghĩa sửa toàn production.

Đây là cách quản lý chất lượng kết luận, không cần tạo “PASS” giả vì một vài probes thành công.

## 37. Bài tập thực hành và đáp án định hướng

### Bài A — Tính lỗi của một nhóm

**Đề:** Backend X trong 5 phút có 12 failed upstream attempts trên tổng 300 attempts. Error rate?

**Đáp án:** `12/300 = 4%` theo đơn vị **upstream attempts**; chưa biết user-facing logical request error rate.

### Bài B — Không có request

**Đề:** Backend Y có 0 lỗi, 0 request vì LB đã eject. Được ghi error rate 0%?

**Đáp án:** Không. `0/0` không xác định (N/A); cần xem health/ejection và lý do backend không nhận requests.

### Bài C — Weighted average

**Đề:** Region East 2 lỗi/100 requests, West 3 lỗi/900 requests. Tổng rate bao nhiêu?

**Đáp án:** `(2+3)/(100+900)=5/1000=0.5%`, không phải trung bình cộng 2% và 0.333%.

### Bài D — Logical requests vs upstream attempts

**Đề:** Có 100 logical requests, 130 upstream attempts, 25 failed attempts và 5 requests cuối thất bại. Tính hai rates và amplification.

**Đáp án:** Final user-facing error `5/100 = 5%`; upstream attempt error `25/130 ≈ 19.23%`; amplification `130/100=1.3x`. Không dùng 19.23% để báo tỷ lệ users bị lỗi.

### Bài E — Simpson’s paradox

**Đề:** A có lỗi ít hơn B trong từng vùng nhưng tổng A có error rate cao hơn. Có mâu thuẫn?

**Đáp án:** Không. Traffic distributions khác nhau theo vùng có thể đảo ngược tổng; so cùng region/time/method và tính weighted rates.

### Bài F — B-East-IPv6 nổi bật

**Đề:** B-East-IPv6 105/600 lỗi, B-East-IPv4 3/1030, A-East-IPv6 2/980. Đã chứng minh IPv6 toàn cầu lỗi?

**Đáp án:** Chưa. Chỉ tổ hợp **B×East×IPv6** bất thường; cần kiểm soát PoP, backend revision, source egress, response origin và hop-specific family.

### Bài G — Backend không nhận request

**Đề:** Client thấy HTTP 503, backend logs không có request ID. Có thể group lỗi cho app backend B?

**Đáp án:** Chưa. Có thể proxy-local reply/no healthy upstream/overflow trước target; nhóm backend=unknown/not_selected và đọc gateway flags, LB target selection.

### Bài H — DNS AAAA và actual IP

**Đề:** `dig AAAA` hiện trả `2001:db8:40::20`; application lỗi lúc trước. Chứng minh app đã kết nối IP này?

**Đáp án:** Không. Cần resolver/cache, connection peer IP và timestamp từ client. DNS answer độc lập không đại diện socket đã mở.

### Bài I — Client IPv6 nhưng backend IPv4

**Đề:** Client vào CDN bằng IPv6, CDN tới app bằng IPv4. App không có IPv6 interface. Có phủ nhận vấn đề IPv6 của client?

**Đáp án:** Không. Phải group family theo **client→CDN leg** và origin leg riêng; backend có thể chỉ thấy IPv4.

### Bài J — Ghép IP với SNI đúng

**Đề:** Cần test IP `203.0.113.21` của hostname `api.example.test` mà vẫn verify TLS đúng. Dùng lệnh gì?

**Đáp án:** `curl --resolve 'api.example.test:443:203.0.113.21' https://api.example.test/health` trên nguồn được phép. Cần xem proxy path, giữ certificate verification và remote IP.

### Bài K — URL IP literal và Host

**Đề:** `curl https://203.0.113.21 -H 'Host: api.example.test'` có chắc kiểm TLS giống URL `https://api.example.test`?

**Đáp án:** Không. TLS SNI/hostname verification có thể khác; Host header gửi sau TLS. Ưu tiên FQDN URL + `--resolve`.

### Bài L — Một egress NAT IP bị chặn

**Đề:** Partner chỉ chặn source `198.51.100.45`, còn `.44` PASS. Điều gì cần đọc?

**Đáp án:** NAT translation, partner-observed source, WAF/allowlist/quota, proxy identity và same tenant/method/time. Không mở firewall allow-all.

### Bài M — Anycast VIP ở nhiều PoPs

**Đề:** Hai clients đều dùng VIP `203.0.113.20` nhưng một ở PoP East, một ở PoP West. Có phải cùng physical edge?

**Đáp án:** Không. Anycast IP có thể map nhiều PoPs; cần provider PoP/edge IDs và source ASN/route evidence.

### Bài N — Pod IP tái sử dụng

**Đề:** Pod IP `10.40.5.20` hôm qua PASS, hôm nay FAIL. Có chắc cùng backend instance?

**Đáp án:** Không. IP có thể được tái sử dụng; dùng Pod UID, start/end time, instance ID và revision.

### Bài O — New connection PASS, C1 lỗi

**Đề:** App giữ HTTP/2 connection cũ tới backend B; curl mới tới A PASS. Có phủ nhận app lỗi?

**Đáp án:** Không. Cần connection generation, C1/C2 5-tuples, LB draining/idle, HTTP2 GOAWAY/RST_STREAM và client retry behavior.

### Bài P — Health endpoint khác business method

**Đề:** `GET /health` luôn 200 nhưng `POST /payments` lỗi trên app-B. Có chắc LB network khỏe mọi request?

**Đáp án:** Không. Health path không exercise DB/auth/business code; so route/method/tenant/dependency. Không gửi POST tạo giao dịch thật làm test.

### Bài Q — QUIC khác TCP

**Đề:** HTTP/3/QUIC UDP 443 FAIL, HTTP/2/TCP 443 PASS, cả hai có thể IPv6. Vì sao không kết luận family IPv6 lỗi?

**Đáp án:** Transport/edge/protocol khác. So `family × transport × IP/PoP` và UDP firewall/QUIC logs; TCP SYN không kiểm QUIC.

### Bài R — Sampling thiên lệch

**Đề:** Log ghi 100% 5xx nhưng 1% 2xx. Có thể tính population error rate bằng `5xx_lines/all_lines`?

**Đáp án:** Không. Cần unsampled counters hoặc hiệu chỉnh sampling có dữ liệu; nếu không, chỉ báo rate trong sample.

### Bài S — Đồng bộ thời gian

**Đề:** Client log +07:00 lúc 10:20, backend logs UTC 03:20. Hai request có thể cùng thời điểm?

**Đáp án:** Có. Quy đổi UTC/+07:00; vẫn phải kiểm tra NTP clock skew, request IDs và durations. Không join chỉ theo đồng hồ hệ thống lệch.

### Bài T — HTTP 503/UO

**Đề:** Gateway trả HTTP 503 với cờ Envoy `UO`, backend không thấy request. Nguyên nhân ưu tiên?

**Đáp án:** Upstream overflow/circuit-breaking ở proxy, kiểm pending/active/connection thresholds và backend saturation; 503 chưa chắc do backend app phát.

### Bài U — PMTU IPv6

**Đề:** IPv6 SYN/TLS nhỏ PASS nhưng payload lớn stall, không thấy ICMPv6 PTB về sender. Nên làm gì?

**Đáp án:** So PMTU/MSS, packet sizes, capture completeness, route/firewall ICMPv6 và app limits; không tắt IPv6 trước khi chứng minh path MTU blackhole.

### Bài V — IPv6-only/NAT64

**Đề:** Chỉ mobile IPv6-only networks lỗi khi gọi IPv4 origin. Có chắc origin native AAAA bị lỗi?

**Đáp án:** Không. Kiểm DNS64 synthetic AAAA, NAT64 gateway, IPv4 literals và reverse route; có thể không có native IPv6 origin.

### Bài W — Backend AZ hay software revision?

**Đề:** Mọi Pod AZ-B fail nhưng AZ-B chỉ đang dùng revision r43. Có thể kết luận AZ-B route lỗi?

**Đáp án:** Chưa. Phải so cùng revision ở AZ khác hoặc r42/r43 trong AZ-B (nếu có), application logs, dependency và recent rollout. Zone và revision đang bị confounded.

### Bài X — Quyết định thay đổi khi chưa đủ chứng cứ

**Đề:** Một bảng nhóm nhỏ 3/4 lỗi IPv6-East; operator muốn xóa AAAA record toàn cầu. Quyết định hợp lý?

**Đáp án:** Chưa thay. Kiểm IP/PoP/region/backend/revision, tăng bằng chứng passively và canary đã duyệt; ghi N=4 có độ bất định cao, đánh giá blast radius, approval, rollback trước mọi DNS change.

## Checklist cuối bài

1. Đã ghi **source, FQDN/port, request method, timestamp UTC và triệu chứng** cụ thể?
2. Có phân biệt DNS/TCP/TLS/HTTP/gRPC phase và response source?
3. Có chọn đúng **logical request hoặc attempt hoặc connection** làm đơn vị thống kê?
4. Có tử số, mẫu số, cửa sổ và N/A khi total=0?
5. Có tách final response khỏi retries và client fallback latency?
6. Có kiểm tra logs/counters **sampled hay unsampled**, duplicate reporters và reset?
7. Có đưa **backend=unknown/not_selected** cho lỗi xảy ra trước target selection?
8. Có lấy backend **Pod UID/instance/revision/AZ** thay vì chỉ service name/IP?
9. Có xác định user origin, egress, CDN PoP, LB và backend **region types riêng**?
10. Có ghi source IP local, post-NAT egress, destination VIP và backend target IP?
11. Có phân biệt client-to-edge, edge-to-LB và LB-to-backend **IP family**?
12. Có đối chiếu DNS A/AAAA, TTL/cache với remote socket IP thực?
13. Có kiểm soát CDN anycast/PoP/ASN và GeoIP sai lệch?
14. Có so IPv4/IPv6 trên đúng source/host/proxy với phép thử được phép?
15. Khi ghim IP, có giữ URL hostname/SNI và **TLS certificate verification**?
16. Có kiểm tra NAT/partner allowlist, source IP và reply route ở cả hai chiều?
17. Có biết LB target health, outlier ejection và retry redistribution effects?
18. Có phân biệt old connection C1 với new connection C2, HTTP2 multiplex và QUIC?
19. Có kiểm tra method/tenant/revision/DB dependency để tránh nhầm với network?
20. Có kiểm tra MTU/MSS/ICMPv6 PTB khi small payload PASS, large payload FAIL?
21. Có biết cache HIT/MISS có đi vào backend không trước khi so denominators?
22. Có tránh Simpson’s paradox và so đúng **cùng region, time, route và revision**?
23. Có đánh dấu small groups, confidence và nhiều phép lọc (multiple comparisons)?
24. Có read-only flow logs/PCAP từ đúng interface/namespace, limit và RBAC?
25. Có đọc security/privacy policy trước khi thu IP, traces, payload, credentials?
26. Có phép đối chứng thay **một biến** và giữ những biến khác cố định?
27. Có giới hạn synthetic probes, không tạo DDoS/rate-limit hoặc traffic write thật?
28. Có ghi **observed / hypothesis / not proven** và đề xuất phép đo tiếp?
29. Có owner, impact assessment, approval, canary và rollback trước khi sửa DNS/LB/route/IPv6?
30. Sau thay đổi được duyệt, có đo lại **affected subset lẫn global SLO** và phát hiện regression nhóm khác?

## Ghi nhớ

**Lỗi gián đoạn phải được phân nhóm theo điều kiện thực của từng request, không phải một nhãn “mạng chập chờn”.** Hãy lấy đúng logical request hoặc upstream attempt làm đơn vị đo; tính failed/total theo cùng cửa sổ; ghép backend instance/revision, loại vùng và observation point, IP nguồn sau NAT/đích thật, IPv4/IPv6 của **từng connection leg**. Đối chiếu DNS, CDN/anycast, LB selection, connection reuse, route chiều về, TLS/SNI và application dependency trước khi gán nguyên nhân. Một tỷ lệ lỗi tổng thấp, một `curl` thành công hoặc một backend health check PASS **không phủ nhận** một nhóm đang lỗi nghiêm trọng. Kết luận tốt nhất là kết luận có evidence, mẫu số, đối chứng và giới hạn rõ ràng; chỉ sửa cấu hình khi giả thuyết được kiểm chứng và có owner, canary cùng rollback.
