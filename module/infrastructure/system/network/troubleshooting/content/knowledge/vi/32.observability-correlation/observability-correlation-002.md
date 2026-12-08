# Xác định địa chỉ và cổng trước sau từng tầng proxy hoặc NAT

## Mục tiêu học tập

Trong chương **Liên kết dữ liệu quan sát** của mô-đun **NETWORK_TROUBLESHOOTING**, nhiều cuộc điều tra bắt đầu bằng một câu như: “Ứng dụng nói client là `10.10.2.8`, nhưng thiết bị firewall thấy `203.0.113.18`, còn access log gateway lại ghi `192.0.2.44` — vậy gói nào thuộc cùng request?” Nếu nhìn địa chỉ nguồn/đích ở từng thiết bị như một danh tính bất biến, ta có thể gán nhầm lỗi cho sai hop, bỏ sót chặng mất SYN-ACK, cấu hình firewall cho sai dải IP hoặc xem một yêu cầu hợp lệ là tấn công.

**NAT (Network Address Translation)** có thể viết lại địa chỉ IP và, với NAPT/PAT, cả cổng của **cùng một kết nối transport**. **Proxy L7** thường **kết thúc một kết nối** rồi **tạo kết nối mới** tới upstream, khiến source port, destination port, TCP sequence và TLS session thay đổi. Một đường thực còn có thể đi qua load balancer, sidecar service mesh, cloud NAT gateway, Kubernetes Service VIP và nhiều tầng policy.

Bài học này xây dựng một phương pháp để **xác định địa chỉ và cổng trước–sau từng tầng proxy hoặc NAT**, ghép các bản ghi theo đúng điểm đo, giao thức, thời gian và dấu vết request. Trọng tâm là **đo đạc, xác minh và khoanh vùng nguyên nhân**, không thay đổi route, firewall, NAT hoặc proxy config theo phỏng đoán.

Sau bài học, bạn có thể:

1. Xác định **5-tuple** của từng chặng: source IP/source port, destination IP/destination port, protocol, direction và thời gian.
2. Phân biệt **SNAT, DNAT, NAPT/PAT, port forwarding, hairpin NAT, NAT44, NAT64** với **TCP/HTTP reverse proxy** và load balancing có hoặc không có source-IP preservation.
3. Vẽ đường đi **client → edge NAT/LB → reverse proxy → service mesh proxy → backend**, tách **đường đi và đường về**.
4. Biết trường nào trong conntrack, flow logs, packet captures, Nginx/Envoy/HAProxy logs và application logs có thể hỗ trợ ghép flow, cùng giới hạn của từng trường.
5. Phân biệt **địa chỉ peer TCP mà ứng dụng nhìn thấy** với **địa chỉ client được khai báo trong HTTP headers** như `X-Forwarded-For` và `Forwarded`.
6. Hiểu khi nào **PROXY protocol** chuyển metadata source/destination qua L4 mà **không** làm peer TCP thật thành IP client.
7. Ghép nhiều upstream attempts/retries, pooled connections, HTTP/2 streams, NAT port reuse và thay đổi backend theo thời gian.
8. Chọn đúng interface/network namespace để bắt gói trước–sau NAT, cùng lệnh đọc Linux/Windows/Kubernetes an toàn.
9. Xác định lỗi ở **route, firewall, NAT state, TCP, TLS, HTTP/gRPC hoặc proxy**, tránh gán sai nguyên nhân vì tuple thay đổi.
10. Lập biên bản bằng chứng phân biệt **Observed (đã thấy), Configured (đã khai báo), Hypothesis (chưa chứng minh)**, bảo vệ dữ liệu nhạy cảm và chỉ đề xuất thay đổi có phê duyệt.

> **Nguyên tắc:** không tồn tại “một source IP:port duy nhất cho toàn request” nếu đường đi qua NAT và nhiều proxy. Mỗi log chỉ cho biết **địa chỉ và cổng ở điểm quan sát của chính nó**, và cần chứng cứ để nối các chặng.

## 1. Bắt đầu từ 5-tuple, giao thức và điểm quan sát

Với TCP hoặc UDP, **5-tuple** thường được ghi:

~~~text
(protocol, source IP, source port, destination IP, destination port)
~~~

Ví dụ:

~~~text
TCP 192.0.2.44:54010 -> 198.51.100.25:443
~~~

Đây là **đường đi tại một điểm đo**, không phải danh tính toàn bộ giao dịch. Hệ thống nên lưu thêm: UTC timestamp, direction, interface/network namespace, NAT zone, proxy/listener/cluster, TCP connection ID hoặc tracking ID, request/trace ID khi có.

### 1.1. Những trường thường bị nhầm

| Trường | Nó mô tả gì | Không tự chứng minh |
| --- | --- | --- |
| Source IP | Địa chỉ nguồn trong gói/flow **tại điểm thu** | Địa chỉ gốc trước tất cả NAT |
| Source port | Cổng source transport được nhìn thấy tại hop | Process ban đầu hoặc client identity |
| Destination IP | Đích của packet ở **giai đoạn hiện tại** | Backend cuối cùng sau DNAT/LB/proxy |
| Destination port | Cổng đích trong packet hiện tại | Port app thật sau dịch cổng |
| Protocol | TCP=6, UDP=17... theo nơi log | HTTP version/gRPC status |
| TCP connection ID | Một kết nối theo proxy/telemetry cụ thể | ID dùng chung xuyên tất cả proxies |
| HTTP request ID | Một request khi đã đi vào HTTP processing | Đương nhiên tồn tại ở TCP/TLS failure |
| Trace ID | Tập spans của distributed tracing nếu được truyền | Mỗi span đều phản ánh packet-level path |
| UTC timestamp | Mốc sự kiện tại nguồn log | Đồng hồ giữa nodes tuyệt đối đồng bộ |
| Interface/namespace | Điểm quan sát packet/socket | Mọi interface trên toàn đường đều có traffic giống nhau |

### 1.2. 5-tuple không luôn đủ phân biệt flow

Hai kết nối dùng cùng địa chỉ và cổng có thể xảy ra **ở những thời điểm khác nhau** do port reuse; cũng có thể có **nhiều network namespaces hoặc NAT zones** cùng dùng private IP:port. Với TCP, thêm **thời điểm SYN/connection creation, NAT conntrack state, interface/zone, TCP sequence context**; với HTTP qua proxy cần **request ID/trace ID**. Không nối hai dòng log cách nhau 20 phút chỉ vì trùng 5-tuple.

### 1.3. Địa chỉ RFC 5737 dùng trong bài

Bài dùng các địa chỉ **192.0.2.0/24**, **198.51.100.0/24** và **203.0.113.0/24** làm ví dụ tài liệu, cùng các dải private RFC 1918 như `10.0.0.0/8`. Địa chỉ ví dụ **không phải endpoint thật** để probe Internet; khi áp dụng, thay bằng địa chỉ được tổ chức cho phép và không đưa dữ liệu nhạy cảm lên kênh công khai.

### 1.4. Kết quả của mỗi hop phải ghi là “đã nhìn thấy”, không phải “chắc chắn đi qua”

Nếu capture tại edge có packet `192.0.2.44:54010 → 198.51.100.25:443`, kết luận chuẩn là “đã thấy packet tại điểm edge capture”. Chưa thể nói packet đến backend, qua NAT translation nào hoặc response về được client nếu chưa có chứng cứ thêm.

## 2. Vẽ topology với từng ranh giới translation và connection

Một đường đi minh họa nhiều tầng:

~~~text
Client browser
192.0.2.44:54010
      |
      | Flow A: TCP to public VIP 198.51.100.25:443
      v
Edge firewall / L4 load balancer
[DNAT public VIP -> proxy private IP, có thể SNAT]
      |
      | Flow A' after translation, still TCP connection A
      v
Reverse proxy / Ingress proxy
[terminates inbound TCP/TLS and HTTP request]
      |
      | Flow B: NEW TCP connection to upstream
      v
Service mesh / internal L7 proxy (nếu có)
[may terminate and originate another connection]
      |
      | Flow C: another connection or transparent forwarding
      v
Backend application
10.2.6.33:8080
~~~

Đây là **sơ đồ logic minh họa**. Có các đường không chứa L4 LB, có LB dùng direct server return (DSR), có load balancer L7 trực tiếp, có Kubernetes Service DNAT qua kube-proxy/eBPF và có ambient mesh thay sidecar. **Không tự giả định một sản phẩm luôn SNAT/DNAT hoặc luôn có hai proxy**.

### 2.1. Đánh dấu ranh giới trước khi đọc logs

Tại mỗi ô trong sơ đồ, hỏi:

- Đây là **NAT/forwarder L3–L4** hay **proxy kết thúc socket TCP**?
- Tầng này có **đổi IP nguồn, IP đích, cổng nguồn hoặc cổng đích** không?
- Điểm capture nằm **trước hay sau** translation, hay ở interface veth/tunnel khác?
- Proxy có **new upstream connection**, pool/retry hay một kết nối transparent forwarding?
- Đường reply quay theo **conntrack/NAT reverse mapping** hay theo một **TCP connection mới của proxy**?
- Có **metadata application** như `X-Forwarded-For`, `Forwarded`, `traceparent` hoặc **PROXY protocol** không?

### 2.2. Một dòng “Client IP” trên dashboard có thể là ba khái niệm

1. **TCP peer address:** socket IP:port được OS/proxy nhận.
2. **Original client address theo proxy chain:** giá trị được rút từ header hoặc PROXY protocol **sau khi áp trust policy**.
3. **Business identity:** authenticated account/session/user ID, không đồng nhất với public IP do nhiều người dùng chung NAT.

Không đặt một tên trường `clientIp` dùng lẫn cả ba mà không ghi nguồn/trust context.

## 3. NAT ở L3/L4: thay tuple nhưng không tự tạo HTTP request mới

Trong NAT cổ điển, gateway chuyển địa chỉ và/hoặc cổng trên packets và thường duy trì **trạng thái translation** để chiều trả lời được đảo ngược tương ứng.

### 3.1. SNAT/NAPT: đổi source IP và có thể source port

Giả sử ứng dụng nội bộ mở:

~~~text
Pre-NAT:
  TCP 10.10.2.8:52144 -> 198.51.100.80:443

Post-NAT:
  TCP 203.0.113.18:61008 -> 198.51.100.80:443
~~~

Gateway đổi source IP từ `10.10.2.8` thành `203.0.113.18` và source port từ `52144` sang `61008`. Đây là **source NAT có port translation**, thường gọi NAPT/PAT. **Không mặc định NAT luôn đổi port**; nhiều implementations cố giữ port cũ nếu có thể, đổi khi cần tránh collision hoặc theo policy.

### 3.2. DNAT/port forwarding: đổi destination

~~~text
Pre-DNAT:
  TCP 192.0.2.44:54010 -> 198.51.100.25:443

Post-DNAT:
  TCP 192.0.2.44:54010 -> 10.2.4.21:8443
~~~

Lúc này client vẫn tin mình gọi VIP/443; backend/service ở private `10.2.4.21:8443` nhận flow sau dịch địa chỉ/cổng đích. Nếu backend reply theo đúng state, reverse translation có thể làm client nhìn response từ `198.51.100.25:443`. **Đừng áp sơ đồ này cho L7 LB mở TCP connection mới.**

### 3.3. SNAT và DNAT có thể cùng xảy ra trên một flow

~~~text
Before edge:
  192.0.2.44:54010 -> 198.51.100.25:443

After edge:
  10.2.0.5:41002  -> 10.2.4.21:8443
~~~

Tại backend, TCP peer thực có thể là `10.2.0.5:41002` chứ không phải client. Điều này có thể là **NAT hai đầu**, **L4 proxy**, hoặc **L7 proxy** tùy thực tế; **chỉ dựa trên thay tuple không đủ phân loại**. Cần cấu hình dataplane và connection state/proxy logs.

### 3.4. Vì sao NAT phải có reverse mapping

~~~text
Forward original:   10.10.2.8:52144 -> 198.51.100.80:443
Forward translated: 203.0.113.18:61008 -> 198.51.100.80:443

Reply on Internet:  198.51.100.80:443 -> 203.0.113.18:61008
Reply to client:    198.51.100.80:443 -> 10.10.2.8:52144
~~~

Một packet chiều reply có thể không được nhận nếu conntrack state **không tồn tại, hết hạn, bị evict, lệch thiết bị hoặc policy/firewall chặn**. Do đó outbound flow log ACCEPT không bảo đảm reverse packet quay được.

### 3.5. Không xem IP và port dịch là công thức

NAT allocator có thể giữ nguyên source port, đổi port, map theo endpoint/address-dependent behavior, dùng nhiều public IPs và nhiều NAT zones. Không thể tính port sau NAT chỉ từ port gốc. Cần **NAT session/translation logs hoặc packet evidence ở hai phía** với thời gian chính xác.

## 4. Conntrack và NAT state: ghép original và reply tuple

Trên Linux Netfilter/conntrack (khi kernel/module được dùng), một connection entry có thể chứa **original-direction tuple** và **reply-direction tuple**, TCP state, timeout, zone, NAT status, packet/byte counters. Định dạng và những trường hiện ra khác theo kernel/tool/version, và **reply tuple không phải lúc nào là một dòng post-NAT forward được in theo cách bạn tưởng**.

### 4.1. Ví dụ khái niệm, không phải output bắt buộc

~~~text
original:
  src=10.10.2.8 dst=198.51.100.80 sport=52144 dport=443

reply:
  src=198.51.100.80 dst=203.0.113.18 sport=443 dport=61008

NAT binding:
  client source 10.10.2.8:52144
  translated source 203.0.113.18:61008
~~~

Khi thấy `src/dst/sport/dport` lặp hai lần trong một entry, phải xác định **original/reply direction**. Một số flows chưa thấy packet chiều về có state `UNREPLIED`; state `ASSURED` có nghĩa theo conntrack, **không đồng nghĩa HTTP 200**.

### 4.2. TCP state và NAT session lifetime

- `SYN_SENT`, `SYN_RECV`, `ESTABLISHED`, `TIME_WAIT` trong socket/TCP/conntrack **không có semantics hoàn toàn giống nhau** giữa OS socket state và conntrack state.
- NAT mapping cho UDP/QUIC có timeout khác TCP và có thể bị **idle eviction**.
- L4/L7 proxy có thể dùng một connection pool lâu dài, trong khi client-side socket đã đóng.
- Session table fullness/eviction có thể làm lỗi ngắt quãng, nhưng cần **drop counters, memory/state logs, flow correlation** chứ không suy từ “port changed”.

### 4.3. NAT mapping có thể được dùng lại

Ví dụ public tuple `203.0.113.18:61008` gắn với client A lúc 10:00, nhưng sau khi mapping hết hạn có thể cấp cho client B vào 10:20. **Không gán identity của client A cho tất cả log cùng port 61008 trong ngày.** Cần thời gian, destination/protocol, NAT device/zone, mapping lifecycle và logs/trace ID khi có.

### 4.4. Cùng private IP ở hai network namespaces

Hai Pods trong hai clusters có thể cùng địa chỉ `10.2.4.21`, hoặc nhiều container runtimes dùng subnets trùng nhau. Conntrack entries cần network namespace/zone/host/instance identity. Một 5-tuple không được xem là toàn cầu duy nhất khi private address spaces được tái sử dụng.

### 4.5. Dữ liệu conntrack cần bảo mật

Session table có thể lộ topology, IP endpoints, ports, flows liên quan người dùng. Truy vấn `conntrack -L` có thể cần đặc quyền `CAP_NET_ADMIN` và tải lớn trên gateway nhiều connections; **không dump toàn bảng trong production** khi chỉ cần flow hẹp và chưa có quyền.

## 5. Reverse proxy khác NAT ở bản chất transport

Khi Nginx, Envoy, HAProxy hoặc một HTTP proxy **kết thúc TCP/TLS** từ client rồi gửi HTTP tới backend, nó thường **tạo một upstream TCP connection độc lập**.

~~~text
TCP connection A:
  client 192.0.2.44:54010 -> ingress 198.51.100.25:443
  TLS session A / client TCP seq A / client source port 54010

Reverse proxy terminates A, parses HTTP:
  GET /v1/items, Host: api.example.test
  X-Request-ID: req-7f (nếu có)

TCP connection B:
  proxy 10.2.4.21:42128 -> backend 10.2.6.33:8080
  TCP seq B / possibly plaintext HTTP or TLS session B
~~~

**TCP sequence/ack numbers không nối tiếp từ A sang B.** Hệ thống backend không thấy TCP peer IP `192.0.2.44` mà có thể thấy `10.2.4.21`. Địa chỉ client gốc chỉ còn trong metadata nếu proxy **thêm và truyền đúng cách**.

### 5.1. Bốn khác biệt quyết định

| Cơ chế | Có tạo socket TCP mới? | Có thể đổi tuple? | Cách nối end-to-end |
| --- | --- | --- | --- |
| DNAT kernel cổ điển | Không nhất thiết | Đổi destination IP/port | NAT/conntrack map + pcap |
| SNAT/NAPT kernel | Không nhất thiết | Đổi source IP/port | NAT/conntrack map + pcap |
| HTTP reverse proxy | **Có**, giữa downstream/upstream | Hai 5-tuples độc lập | Request ID/trace/context + proxy logs |
| TCP stream proxy | **Có**, giữa downstream/upstream | Hai TCP connections độc lập | Connection ID/proxy session logs + timestamps |
| Transparent forwarding without socket termination | Phụ thuộc implementation | Có thể NAT/encapsulate | Data-plane translation/forwarding evidence |
| DSR/direct server return | Phụ thuộc LB mode | Có thể preserve source và bỏ qua LB ở reply | LB config + backend route/capture |

Không dùng bảng như định nghĩa mọi cloud LB; cùng một dịch vụ LB có thể hỗ trợ nhiều modes với source preservation, SNAT hay proxying khác nhau.

### 5.2. Nginx TCP peer và thông tin original client

Trong một access log Nginx HTTP, các biến thường dùng:

| Biến | Ý nghĩa trong bối cảnh phù hợp | Giới hạn |
| --- | --- | --- |
| `$remote_addr` | Remote client IP theo request sau các module như realip (nếu cấu hình) | Có thể khác peer socket ban đầu |
| `$remote_port` | Remote port theo connection/request context | Có thể bị thay theo realip/proxy-protocol |
| `$realip_remote_addr` | Original client address trước realip rewrite, khi module có dữ liệu | Không mặc định tồn tại/đúng trong mọi config |
| `$server_addr`/`$server_port` | Local listener IP/port | Chưa chắc public VIP trước DNAT |
| `$upstream_addr` | Upstream server addresses được thử/kết nối | Có thể nhiều values do retries |
| `$upstream_connect_time` | Upstream connection timing nếu được ghi | Không tự là end-to-end DNS+HTTP time |
| `$request_id` | Request ID do Nginx/context cung cấp | Không tự propagate qua mọi hop |
| `$proxy_protocol_addr` | Địa chỉ từ PROXY protocol khi listener bật nhận | Cần trusted sender và đúng protocol |

Nếu `real_ip_header X-Forwarded-For` được cấu hình, `$remote_addr` có thể thay theo một địa chỉ được suy từ header và danh sách proxy tin cậy. **Không gọi `$remote_addr` luôn là raw TCP source** nếu đã bật realip.

### 5.3. Envoy nhìn upstream/downstream theo chính nó

Envoy/access logging thường có khái niệm `downstream_remote_address`, `downstream_local_address`, `upstream_host`, `upstream_local_address`, `upstream_cluster`, `response_flags`, `request_id`. Ở proxy outbound nguồn, “upstream” có thể là gateway/sidecar đích; ở proxy inbound đích, upstream là app backend. Cần ghi **proxy identity, listener/direction, cluster và selected host**, không đồng nhất các fields của hai proxies.

### 5.4. HTTPS termination và TLS origination

~~~text
Client -- HTTPS/TLS A --> Gateway
Gateway -- HTTP/plain --> Backend
or
Gateway -- HTTPS/TLS B --> Backend
~~~

TLS SNI và peer certificate ở kết nối A khác với SNI/certificate ở kết nối B nếu có TLS re-origination. **Địa chỉ IP/cổng** trong socket logs chỉ mô tả hop; TLS hostname/HTTP Host hoặc `:authority` có thể là một tên khác IP destination. Không dùng cURL `https://10.2.6.33` thay phép thử `https://api.example.test` khi Host/SNI quyết định virtual host/routing.

## 6. Một ví dụ đầy đủ ba ranh giới translation/proxy

Giả sử client truy cập public VIP, load balancer DNAT sang ingress, ingress reverse proxy tạo TCP connection mới tới app. Đây là **mô hình giả định** phục vụ cách ghi chứng cứ, không áp cho mọi cloud.

~~~text
Client:
  192.0.2.44:54010 -> 198.51.100.25:443 (TCP connection A)

Edge L4 LB, trước translation:
  192.0.2.44:54010 -> 198.51.100.25:443

Edge L4 LB, sau DNAT:
  192.0.2.44:54010 -> 10.2.4.21:8443 (vẫn connection A)

Ingress reverse proxy inbound socket:
  TCP peer 192.0.2.44:54010
  TCP local 10.2.4.21:8443
  HTTP request ID req-7f

Ingress reverse proxy upstream socket (new connection B):
  10.2.4.21:42128 -> 10.2.6.33:8080

Backend application socket:
  peer 10.2.4.21:42128
  local 10.2.6.33:8080
  HTTP request ID req-7f (nếu được truyền)
~~~

### 6.1. Bảng nối từng chặng

| Chặng | Điểm quan sát | Source IP:port | Destination IP:port | Quan hệ |
| --- | --- | --- | --- | --- |
| A0 | Client egress | 192.0.2.44:54010 | 198.51.100.25:443 | TCP A |
| A1 | LB ingress | 192.0.2.44:54010 | 198.51.100.25:443 | TCP A trước DNAT |
| A2 | LB egress | 192.0.2.44:54010 | 10.2.4.21:8443 | TCP A sau DNAT |
| A3 | Ingress downstream | 192.0.2.44:54010 | 10.2.4.21:8443 | TCP A kết thúc |
| B0 | Ingress upstream | 10.2.4.21:42128 | 10.2.6.33:8080 | TCP B mới |
| B1 | Backend inbound | 10.2.4.21:42128 | 10.2.6.33:8080 | TCP B |

**Không** nối A0 với B1 bằng cách lấy source port 54010 tìm trên backend. Chúng thuộc **hai TCP connections khác nhau**. Nối A→B bằng log proxy thể hiện request/stream được forward tới `10.2.6.33:8080`, request ID/trace ID và khoảng thời gian khớp.

### 6.2. Nếu LB còn SNAT, cả client IP tại ingress cũng đổi

~~~text
A2 after DNAT + SNAT:
  10.2.0.5:41002 -> 10.2.4.21:8443
~~~

Lúc đó `$remote_addr` ở ingress có thể là `10.2.0.5`. **Original client IP** có thể được truyền bằng L7 header do LB thêm hoặc PROXY protocol nếu thiết kế hỗ trợ. Nếu không có metadata tin cậy, ingress không thể đoán chính xác `192.0.2.44` từ socket tuple `10.2.0.5:41002`.

### 6.3. Khi có thêm service mesh

Nếu ingress upstream gọi service proxy Pdst, và Pdst mở kết nối riêng tới app, lại có **connection C**:

~~~text
B: ingress:42128 -> Pdst:15006 (port ví dụ, phụ thuộc mesh)
C: Pdst:newSourcePort -> app:8080
~~~

Không coi port 15006 là quy tắc chung; Istio sidecar, ambient waypoint và các implementation khác định tuyến theo cấu hình. Có thể có **mTLS giữa proxies** và plaintext tới app, hoặc app TLS riêng. Mỗi ranh giới phải ghi cả **địa chỉ socket** lẫn **identity/request metadata**.

## 7. Chiều về và flow có trạng thái: một bảng chỉ chiều đi là chưa đủ

Với NAT kernel, reply đi qua **reverse translation**. Với proxy, reply đi ngược qua **một connection khác ở mỗi proxy**. Hai cơ chế dẫn đến cách điều tra khác nhau.

### 7.1. Reply qua DNAT có thể được đảo lại

~~~text
Forward after DNAT:
  192.0.2.44:54010 -> 10.2.4.21:8443

Reply before reverse DNAT:
  10.2.4.21:8443 -> 192.0.2.44:54010

Reply after reverse DNAT:
  198.51.100.25:443 -> 192.0.2.44:54010
~~~

Nếu reply bypass stateful NAT device, client có thể thấy response từ private backend không đúng expected peer, hoặc packet bị drop do route/firewall/state. Đừng chỉ xác nhận request SYN đã vào backend; phải kiểm tra **SYN-ACK/response** ở cả hai phía.

### 7.2. Reply qua reverse proxy có hai kết nối

~~~text
Backend app:
  10.2.6.33:8080 -> 10.2.4.21:42128 (TCP B reply)

Ingress proxy:
  198.51.100.25:443 -> 192.0.2.44:54010 (TCP A reply after LB translation)
~~~

Proxy đọc HTTP response trên B rồi gửi response xuống A; có thể buffer/modify status, headers/body, retry upstream hoặc cắt connection. **TCP ACK của backend trên B không phải ACK được client gửi trên A**. Nếu lỗi “upstream reset before response started”, cần log/capture ở B và ở A để phân biệt.

### 7.3. Full duplex và direction trong flow logs

Một flow log có thể tóm tắt ingress/egress theo network interface hoặc metadata riêng. “Incoming” ở backend NIC và “outgoing” ở proxy NIC không phải cùng một khái niệm tùy provider/tap point. Luôn ghi **điểm quan sát, local interface, chiều thực của packet, và transport state** trước khi ghép counts.

### 7.4. Stateless firewall và asymmetric routing

Với stateful NAT/firewall, nếu chiều đi đi qua thiết bị A nhưng reply đi qua thiết bị B không có state, B có thể drop. Với stateless ACL, cần rule cho cả source/destination ports đúng **sau translation ở hop đang xét**. Không sửa một inbound rule cho original client CIDR khi backend thật thấy NAT source CIDR khác.

## 8. X-Forwarded-For và Forwarded: thông tin khai báo, không phải IP packet

Khi L7 proxy cần chuyển thông tin client gốc cho backend, nó có thể gửi:

~~~http
GET /v1/items HTTP/1.1
Host: api.example.test
X-Forwarded-For: 192.0.2.44, 10.2.0.5
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Request-ID: req-7f
~~~

**Header không thay đổi source IP thật của TCP connection upstream.** Backend socket có thể nhận peer `10.2.4.21:42128`, trong khi HTTP header chứa `192.0.2.44`.

### 8.1. XFF là một chuỗi theo quy ước, không có xác thực mặc định

Theo quy ước phổ biến, proxy append địa chỉ remote peer vào `X-Forwarded-For`, nhưng có proxy rewrite, preserve hoặc bỏ hoàn toàn header. Client trên Internet cũng có thể **tự gửi giá trị XFF giả**. Nếu edge proxy chuyển nguyên header từ untrusted client, phần tử đầu chuỗi **không thể được tin là IP gốc**.

### 8.2. Tin đúng các proxy hops

~~~text
Untrusted client
   |  Can forge X-Forwarded-For
   v
Trusted edge ingress
   - Observe actual downstream socket peer
   - Sanitize/replace untrusted headers according to policy
   - Append trusted client metadata
   v
Trusted internal proxy
   - Check immediate upstream peer identity/IP
   - Append/preserve only under trusted-hop policy
   v
Backend
   - Parse forwarded chain using documented trusted-proxy rules
~~~

Trong Nginx, `set_real_ip_from`, `real_ip_header`, `real_ip_recursive` quyết định trusted senders và cách chọn IP từ chain. Trong Envoy/HAProxy có các thiết lập riêng. Không mặc định phần tử đầu tiên hay cuối cùng là client hợp lệ nếu chưa biết chain và chính sách tin cậy.

### 8.3. Header Forwarded theo RFC 7239

~~~http
Forwarded: for=192.0.2.44;proto=https;host=api.example.test
Forwarded: for=192.0.2.44;by=10.2.0.5;proto=https
~~~

`Forwarded` có thể mang `for`, `by`, `host`, `proto` với quoting/IPv6 syntax đặc thù. Nó **không tự đáng tin** chỉ vì tuân theo RFC; cần kiểm tra hop tạo header. `Forwarded` và `X-Forwarded-For` có thể đồng thời có giá trị **không trùng** nếu chain có rules khác nhau.

### 8.4. Phân biệt Host/SNI/authority với IP destination

| Trường | Layer/nguồn | Ý nghĩa |
| --- | --- | --- |
| TCP destination `10.2.6.33:8080` | Transport socket | Đích thật tại hop upstream |
| HTTP/1.1 `Host` | HTTP header | Virtual host/routing theo HTTP |
| HTTP/2 `:authority` | HTTP/2 pseudo-header | Authority của request |
| TLS SNI | TLS ClientHello | Tên TLS server được client đề nghị |
| `X-Forwarded-Host` | Proxy metadata | Host phía trước nếu sender tin cậy |
| `X-Forwarded-Proto` | Proxy metadata | Scheme phía ngoài theo trusted proxy |
| `X-Forwarded-For` | Proxy metadata | Chuỗi client/intermediaries theo policy |

Không cần Host/SNI trùng IP literal, nhưng tên và route phải khớp thiết kế/certificate. Khi debug virtual host, không dùng cURL vào IP backend thay URL hostname rồi mặc định kết quả tương đương.

### 8.5. IP gốc khác danh tính người dùng

Một địa chỉ public client có thể đại diện nhiều người dùng sau CGNAT/VPN doanh nghiệp; một request ID có thể do client tự đặt. Không dùng `XFF` chưa xác thực làm nguồn duy nhất cho authorization/rate-limit/audit. Để quy danh tính cần auth identity và trust chain riêng.

## 9. PROXY protocol: metadata source/destination ở đầu kết nối mới

Một L4 LB/TCP proxy có thể gửi **PROXY protocol v1 hoặc v2** để báo source/destination tuple ban đầu cho downstream listener.

~~~text
Client TCP:
  192.0.2.44:54010 -> 198.51.100.25:443

LB TCP upstream:
  10.2.0.5:41002 -> 10.2.4.21:8443

First bytes of PROXY v1 on LB->listener connection:
  PROXY TCP4 192.0.2.44 198.51.100.25 54010 443\r\n

Then application bytes (e.g., TLS ClientHello)
~~~

- PROXY **v1** là textual preamble, **v2** là binary format có thể mang TLVs.
- Listener phải **được cấu hình hỗ trợ PROXY protocol** và chỉ tin sender được phép.
- Một TLS listener không hỗ trợ PROXY có thể lỗi parsing khi thấy `PROXY` bytes trước TLS.
- Listener yêu cầu PROXY nhưng kết nối trực tiếp không gửi sẽ fail theo implementation.
- Đọc PROXY header **không làm raw TCP peer IP đổi**: backend vẫn thấy `10.2.0.5` ở socket.

### 9.1. Trường PROXY và XFF có thể xuất hiện cùng lúc

~~~text
TCP peer at ingress:     10.2.0.5:41002
PROXY original source:   192.0.2.44:54010
PROXY original dest:     198.51.100.25:443
XFF passed to backend:   192.0.2.44, 10.2.4.21
TCP peer at backend:     10.2.4.21:42128
~~~

Các giá trị này mô tả **những lớp khác nhau**, không nhất thiết mâu thuẫn. Nhưng cả XFF và PROXY đều cần **trust boundary**: người lạ có thể forge metadata nếu được kết nối tới listener không bảo vệ.

### 9.2. Không dùng PROXY protocol làm phép kiểm tự phát

Không gửi tay PROXY preamble vào production listener hoặc bật `proxy_protocol` trên gateway để xem có đổi IP không. Đây là thay đổi protocol wire format và có thể làm hỏng TLS/HTTP của traffic hợp lệ. Chỉ dùng cấu hình/log đang có hoặc lab/canary có approval.

## 10. Logs proxy: cần cả socket downstream và socket upstream

Một access log phục vụ correlation nên có: timestamp UTC, proxy instance/listener/direction, downstream remote/local address, upstream selected host, upstream local socket address khi được hỗ trợ, route/cluster, HTTP request/trace ID, response status, retry attempts, duration và error details.

### 10.1. Nginx biến địa chỉ và port thường dùng

| Biến | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `$remote_addr` | Client IP theo Nginx request context | Có thể đã bị realip module rewrite |
| `$remote_port` | Remote port ở context | Có thể đổi theo realip/PROXY policy |
| `$realip_remote_addr` | Address trước realip rewrite khi có | Không mặc định được log |
| `$server_addr` / `$server_port` | Local listening address/port | Có thể là private socket sau LB DNAT |
| `$upstream_addr` | Upstream endpoint(s) | Có thể nhiều values do retries |
| `$upstream_connect_time` | Upstream connection time | Không phải DNS+HTTP total |
| `$request_id` | HTTP request ID trong Nginx context | Không tự được backend ghi log |
| `$proxy_protocol_addr` | Original address từ PROXY metadata khi nhận | Cần sender trusted và listener đúng |

Ví dụ log format chỉ dùng trong **môi trường được phê duyệt**:

~~~nginx
log_format hoptrace escape=json
  '{"time":"$time_iso8601",'
  '"id":"$request_id",'
  '"remote":"$remote_addr:$remote_port",'
  '"pre_realip":"$realip_remote_addr",'
  '"proxy_protocol":"$proxy_protocol_addr",'
  '"local":"$server_addr:$server_port",'
  '"host":"$host",'
  '"upstream":"$upstream_addr",'
  '"status":$status,'
  '"upstream_connect":"$upstream_connect_time",'
  '"request_time":"$request_time"}';
~~~

**Đây chỉ là cấu hình minh họa**, không phải `nginx.conf` hoàn chỉnh; biến có thể trống, log có thể rất lớn và chứa dữ liệu nhạy cảm. Không chỉnh production logging trước khi có approval và biết retention/masking.

### 10.2. Envoy fields thay đổi theo proxy/hop

Các khái niệm Envoy đáng theo dõi gồm `downstream_remote_address`, `downstream_local_address`, `upstream_local_address`, `upstream_host`, `upstream_cluster`, `response_flags`, `response_code_details`, `request_id`. Upstream ở **proxy nguồn** không nhất thiết là app backend: có thể là proxy/waypoint ở đích. Phải ghi **proxy name, inbound/outbound, route và selected endpoint**.

### 10.3. Ví dụ Envoy JSON dạng tự dựng

~~~json
{
  "time": "2026-12-08T03:10:12.120Z",
  "proxy": "edge-ingress-1",
  "request_id": "req-7f",
  "downstream_remote_address": "10.2.0.5:41002",
  "downstream_local_address": "10.2.4.21:8443",
  "upstream_cluster": "api-v1",
  "upstream_host": "10.2.6.33:8080",
  "upstream_local_address": "10.2.4.21:42128",
  "response_code": 503,
  "response_flags": "UC",
  "response_code_details": "upstream_reset_before_response_started{connection_termination}",
  "duration_ms": 38
}
~~~

Log này **không phải dữ liệu production** hoặc cam kết schema của mọi Envoy. `UC` mô tả upstream termination theo góc nhìn proxy ghi log, **không tự chứng minh app phía đích phát TCP RST**. Cần so proxy destination và backend logs.

### 10.4. Request ID một-nhiều khi retry

Một request `req-7f` có thể có ba upstream attempts tới ba IP khác nhau. `$upstream_addr` có thể ghi nhiều endpoints và log phía backend có nhiều entries. Do đó **không đòi 1:1** giữa downstream HTTP request và upstream TCP connections. Ghi attempt count, idempotency, duration và selected upstream từng attempt. Một source TCP connection HTTP/2 còn chứa nhiều streams/requests song song.

### 10.5. Request ID là công cụ nối, không phải bằng chứng xác thực

Nếu client tùy ý đặt `X-Request-ID` và proxy không normalize, nhiều requests có thể trùng/giả. Đối chiếu thêm timestamp, proxy identity, route, remote tuple, stream ID, trace parent và backend logs; không gán toàn bộ flow chỉ từ một chuỗi ID.

## 11. Flow logs, firewall logs và PCAP khác độ phân giải

| Nguồn | Quan sát mạnh | Giới hạn |
| --- | --- | --- |
| Application access log | HTTP method/path/status, request ID, socket peer nếu log | Không tự biết SNAT/DNAT trước gateway |
| Reverse proxy access log | Downstream/upstream peer, route, retry, response | Không luôn có upstream local port |
| NAT session/conntrack log | Original/reply tuples, translation/state/lifetime | Không có URL/gRPC status |
| Cloud VPC/VNet flow log | Tuple được ghi ở interface/scope, direction, counts, action | Aggregated/sampled, không có packet order |
| Firewall rule log | Disposition tại thiết bị/policy | Không chứng minh backend HTTP success |
| PCAP tại một interface | SYN/SYN-ACK/ACK/RST/FIN, sequence, times | Không tự nêu rule cloud match |
| Distributed trace | Request/span boundaries, retries/latency | Không bao mọi L3/L4 hop không instrument |
| LB logs | Frontend/backend target, timing khi được hỗ trợ | Có thể thiếu connection-level NAT mapping |

### 11.1. ACCEPT không phải end-to-end success

Một cloud flow record có `ACCEPT` ở source không bảo đảm backend đã nhận packet hoặc reply đã quay. Một PCAP ở client thấy SYN cũng không xác định hop drop. Ghép records theo **đúng resource, interface, direction, tuple và UTC** trước khi kết luận.

### 11.2. Không có log khác không có packet

HTTP access logging có thể xảy ra **sau khi parse headers**. TLS handshake fail trước HTTP parsing sẽ không để lại HTTP request ID. Cloud flow logs có sampling, aggregation, delivery delay/excluded flows. PCAP có wrong interface/namespace/filter hoặc collector drops. Vắng record chỉ là bằng chứng âm tính tại phạm vi đã đo.

### 11.3. Packet count không phải số HTTP requests

Một TCP connection HTTP/2 có thể phục vụ nhiều streams; một request có thể trigger nhiều upstream retries, và một NAT mapping có thể phục vụ nhiều HTTP calls trên connection. Không lấy số session/flow rows/packet counts làm request count nếu thiếu HTTP/trace correlation.

## 12. Packet capture trước/sau NAT: filter phải theo tuple tại từng điểm

~~~text
Client 10.10.2.8:52144 -> Server 198.51.100.80:443

Gateway LAN point L (pre-SNAT):
  10.10.2.8:52144 -> 198.51.100.80:443

Gateway WAN point W (post-SNAT):
  203.0.113.18:61008 -> 198.51.100.80:443
~~~

Ví dụ trên Linux gateway có interface tương ứng:

~~~bash
# Chỉ khi sở hữu gateway và có quyền capture.
# Tối đa 10 giây hoặc 120 packets, snaplen 128 byte.
sudo timeout -s INT 10 tcpdump -ni lan0 -nn -c 120 -s 128 \
  'tcp and host 10.10.2.8 and host 198.51.100.80 and port 443'

sudo timeout -s INT 10 tcpdump -ni wan0 -nn -c 120 -s 128 \
  'tcp and host 203.0.113.18 and host 198.51.100.80 and port 443'
~~~

### 12.1. Không lọc cùng source port ở hai phía

Sau NAT source port `61008` có thể khác `52144`, nên filter `port 52144` trên WAN có thể trả rỗng dù flow đang đi. Dùng NAT session log để xác định translated tuple, hoặc filter hẹp theo IP/destination port trong cửa sổ nhỏ với privacy approval.

### 12.2. Capture phải có chiều reply

~~~text
Pre-SNAT reply on WAN:
  198.51.100.80:443 -> 203.0.113.18:61008
Post-reverse-NAT reply on LAN:
  198.51.100.80:443 -> 10.10.2.8:52144
~~~

Nếu WAN thấy SYN-ACK mà LAN không thấy reply, nghi NAT state/return route/firewall tại gateway **sau khi loại trừ capture loss**. Nếu WAN không thấy SYN-ACK, điều tra đường Internet/server/return trước khi quy gateway lỗi.

### 12.3. NIC offload, tunnel và captures không đồng dạng

TSO/GSO/GRO, checksum offload và overlay encapsulation có thể làm packet lengths/checksum khác ở các points. NAT forwarding thường giữ TCP sequence relation nếu không có termination/adjustment; **L7 proxy tạo sequence space mới**, không thể so seq trực tiếp qua proxy. Không xem “bad checksum” trên TX host capture là packet corruption chắc chắn.

### 12.4. Giới hạn dữ liệu và tác động

PCAP có thể lộ API tokens, cookies, PII và private topology. Không thu full payload vô hạn, không bật privileged/NET_ADMIN tùy tiện, không gửi pcap thô qua ticket công khai. Ghi interface, filter, snaplen, start/end UTC, packets dropped và tool version.

## 13. Linux: socket, NAT mapping và rules đọc an toàn

~~~bash
# Trên đúng source/proxy host và network namespace:
ip -br address
ip route
ip rule show
ip route get 198.51.100.25
ss -tn
ss -lnt

# Chỉ trên NAT gateway có conntrack-tools/CAP_NET_ADMIN và quyền:
sudo conntrack -L -p tcp \
  --orig-src 10.10.2.8 \
  --orig-dst 198.51.100.80

# Chỉ đọc rules/counters nếu được phép:
sudo nft -a list ruleset
sudo iptables -t nat -vnL
~~~

### 13.1. Original và reply trong conntrack

Một entry conntrack thường có `src/dst/sport/dport` cho **original direction** và **reply direction**; cần đọc đúng thứ tự và kernel/tool format. Reply tuple không đơn giản là “new forward tuple” theo mọi NAT mode. Xem state, timeout, zone, NAT status và counter delta; không coi `ASSURED` là HTTP 200.

### 13.2. Không flush NAT/rules

`conntrack -F`, `conntrack -D`, `iptables -F`, thay route hay NAT chain là **hành động can thiệp**, có thể làm đứt sessions. Không dùng để “xem reset có hết không” khi chưa lưu bằng chứng, có owner/approval và rollback.

### 13.3. NAT counters không nhất thiết tăng từng packet

Một số Netfilter NAT rule chủ yếu được đánh giá khi tạo binding ở đầu connection; counters của chain/rule không thay cho toàn bộ packet throughput của established flow. Không suy traffic vắng chỉ vì NAT rule counters tăng ít. Đo conntrack, interface counters/PCAP và scope thích hợp.

### 13.4. Cloud managed NAT/eBPF không lộ conntrack ở nơi bạn dự đoán

Kubernetes Service dataplane eBPF hoặc cloud NAT Gateway có thể quản lý mappings ở thành phần khác host Linux thông thường. Không có conntrack entry trên VM app không chứng minh traffic không NAT. Tìm product telemetry và điểm đo có thật.

## 14. Windows, Kubernetes và cloud: điểm nào có thể thấy mapping?

Windows có thể đọc route/socket trên máy nguồn hoặc backend, nhưng **không trực tiếp thấy NAT session mapping** của cloud NAT gateway bên ngoài. Tương tự, một Kubernetes Pod không mặc định nhìn được conntrack hoặc eBPF Service map của node.

### 14.1. Windows: đọc local/remote socket

~~~powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 198.51.100.25
Get-NetTCPConnection -RemoteAddress 198.51.100.25 -ErrorAction SilentlyContinue
Test-NetConnection -ComputerName 198.51.100.25 -Port 443 -InformationLevel Detailed
~~~

Nếu Windows backend nhận connection từ reverse proxy `10.2.4.21:42128`, `Get-NetTCPConnection` cho biết **peer socket của connection B**, không cung cấp IP client gốc `192.0.2.44`. `Test-NetConnection` tạo connection mới với source port có thể khác, không phải replay packet production.

### 14.2. Kubernetes Service VIP khác Pod endpoint

~~~text
Service ClusterIP: 10.96.20.30:8080
EndpointSlice target: 10.244.3.16:9090

Client connects to VIP:8080
Service dataplane selects a Pod and may translate destination to PodIP:9090
Ingress controller / service mesh can originate additional TCP connections
~~~

Trên cluster dùng kube-proxy iptables/IPVS hoặc eBPF, việc chọn endpoint và NAT/source preservation có khác biệt. Không thấy `iptables` chain trên node **không tự chứng minh Service không hoạt động** nếu thực tế dataplane dùng eBPF.

### 14.3. Lệnh đọc metadata Kubernetes

~~~bash
kubectl config current-context
kubectl -n shop get svc api -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
kubectl -n shop get pods -o wide

# Đọc logs ingress đúng Pod đã xác minh, có giới hạn:
kubectl -n ingress-nginx logs ingress-controller-abc \
  --since=10m --tail=200
~~~

Tên Pod/namespace là ví dụ. `externalTrafficPolicy: Local` có thể hỗ trợ source IP preservation ở một số Service topologies; cloud LB SNAT, ingress L7 proxy và service mesh vẫn có thể thay peer IP ở backend. Không coi một field của Service là cam kết source IP end-to-end.

### 14.4. Cloud flow logs và LB target logs

VPC/VNet flow logs cho tuple theo **scope/interface/time/direction** được bật, có thể có aggregation/sampling. Managed LB logs có thể ghi client source, frontend VIP, backend target, status/timing theo product. Để nối các chặng, phải biết **LB là L4 DNAT, L4 TCP proxy, L7 reverse proxy hay DSR**, không áp một sơ đồ NAT cho mọi provider/SKU.

### 14.5. Source port có thể không hiện ở application log

Một HTTP access log thường ghi IP client hoặc XFF nhưng **không ghi remote source port**, đặc biệt nếu có realip rewrite. Khi cần correlation tới NAT binding, bổ sung **downstream socket port** từ proxy log/connection telemetry hoặc capture; đừng đoán ephemeral port từ thời điểm HTTP request.

## 15. Các biến thể cần đánh dấu rõ trên bản đồ

### 15.1. Hairpin NAT/reflection

Client nội bộ gọi public VIP của server trong cùng mạng:

~~~text
10.2.1.10:52010 -> 198.51.100.25:443
       |
       v
Hairpin gateway/LB
  DNAT -> 10.2.4.21:8443
  may SNAT source -> 10.2.0.5:41002
       |
       v
Backend sees translated peer
~~~

Nếu backend trả lời trực tiếp client mà không đi qua NAT mapping, có thể sinh bất đối xứng. **Không mặc định mọi hairpin NAT luôn bắt buộc SNAT**; phụ thuộc topology, routing và thiết bị. Kiểm tra pre/post tuples và reply.

### 15.2. Direct Server Return (DSR)

Trong DSR, LB có thể chọn backend cho chiều request nhưng backend reply **đi thẳng về client**, không trở lại LB theo cùng đường. Nếu LB capture không có reply, đó có thể là **hành vi đúng thiết kế**. Xác minh forwarding mode, backend VIP handling và capture/source routing trước khi gọi packet loss.

### 15.3. NAT64/DNS64 và IPv6

~~~text
IPv6 client 2001:db8:10::8:53000
    -> synthesized IPv6 destination:443
NAT64 translates to IPv4 tuple using its mapping/pool
    -> 198.51.100.80:443
~~~

Với NAT64/DNS64 hoặc 464XLAT, IPv6 flow ở source có thể thành IPv4 flow ở server. Đừng tìm địa chỉ IPv6 client trong IPv4 backend log; cần translator/NAT64 prefix, source mapping và thời điểm. IPv6 cũng có thể qua proxy/NPTv6/NAT66; không mặc định IPv6 không thay source.

### 15.4. UDP, QUIC và NAT rebinding

UDP không có TCP SYN/FIN. NAT UDP có session lifetime/mapping/filter semantics riêng, có thể hết hạn nhanh. QUIC/HTTP3 dùng UDP Connection IDs, có thể tiếp tục connection logic qua **NAT rebinding/5-tuple change** theo implementation. Không dùng TCP flags để điều tra UDP/443; flow-log ACCEPT không chứng minh QUIC handshake thành công.

### 15.5. HTTP CONNECT / forward proxy

~~~text
Client TCP -> explicit proxy:3128
CONNECT api.example.test:443
Proxy TCP -> api.example.test:443
TLS tunnel/application bytes flow across two sockets
~~~

Ở client, socket destination là proxy, **không phải API IP**. Proxy có thể resolve API hostname. Sau CONNECT, proxy có thể chỉ forward bytes hoặc can thiệp TLS theo chính sách. Không yêu cầu client PCAP thấy SYN tới API IP khi app dùng proxy.

### 15.6. Sidecar/waypoint trong service mesh

Mỗi proxy có downstream/upstream riêng; mTLS có thể được kết thúc/tạo lại giữa các hops. Một Envoy outbound ở source có thể gọi waypoint thay vì app backend; Envoy inbound ở destination có thể tiếp tục kết nối local app. Ghép request ID và proxy identity/cluster, không nối TCP seq/port xuyên các connections đã bị proxy terminate.

## 16. Quy tắc correlation: lưu quan hệ nhiều-nhiều theo hop

Một hệ thống truy vết tốt **không join chỉ theo `source_ip`**.

~~~text
A. Client attempt:
   time, source namespace/IP:port, destination VIP:port, protocol

B. Edge translation:
   pre-NAT tuple, post-NAT tuple, device/zone, binding lifetime

C. Proxy downstream:
   remote/local socket, connection ID, request/stream ID

D. Proxy upstream attempt:
   selected upstream IP:port, local ephemeral port, attempt number

E. Backend:
   socket peer/local, request ID, response/error/log timestamp

F. Reverse path:
   SYN-ACK/RST/FIN, reverse NAT state, proxy response, client receipt
~~~

### 16.1. Không phải quan hệ một-một

Một NAT binding có thể phục vụ nhiều HTTP requests khi connection được reuse; một HTTP request có thể tạo nhiều upstream attempts do retry; một H2 connection chứa nhiều streams; một QUIC connection logic có thể đổi UDP 5-tuples. **NAT session**, **TCP connection**, **HTTP request** và **trace span** là các đơn vị khác nhau.

### 16.2. Gắn thời gian theo bốn loại

| Nguồn thời gian | Điều nó biểu thị | Giới hạn |
| --- | --- | --- |
| PCAP timestamp | Packet tại capture point | Clock skew/offload/mirror latency |
| Proxy access log time | Request/response event của proxy | Buffering và time semantics khác product |
| Conntrack create/expiry | NAT/session lifetime | Có thể refresh/reuse |
| Cloud flow log start/end/ingest | Aggregation window và delivery | Không phải từng SYN timestamp |

Nếu một NAT source port được dùng lại sau khi session cũ hết hạn, hai logs trùng 5-tuple ở thời điểm khác nhau có thể thuộc **hai clients khác**. Cần session lifetime, tuple cả chiều, NAT zone và time window trước khi quy attribution.

### 16.3. Request IDs và trusted headers

`X-Request-ID` hoặc `traceparent` có thể bị client đặt giả, bị proxy rewrite, không xuất hiện trước HTTP parsing hoặc bị sampling. Dùng chúng như correlation keys **có điều kiện**, ghép thêm proxy identity, route, upstream host và timestamps. Không coi request ID là cryptographic identity.

### 16.4. XFF và TCP source phải được lưu tách

Ví dụ log data model:

~~~json
{
  "observed_tcp_peer": "10.2.0.5:41002",
  "trusted_original_client_ip": "192.0.2.44",
  "original_client_source": "proxy_protocol_v2",
  "trusted_proxy_identity": "edge-lb-1",
  "proxy_upstream_local": "10.2.4.21:42128",
  "proxy_upstream_remote": "10.2.6.33:8080",
  "request_id": "req-7f",
  "observed_at": "2026-12-08T03:10:12.120Z"
}
~~~

Đây là **schema minh họa**, không cam kết source metadata đúng nếu trusted LB chưa xác minh. Tách các fields tránh sửa/ghi đè raw observed peer theo giá trị được truyền trong header.

## 17. Ma trận triệu chứng và phép xác minh có sức phân biệt

| Triệu chứng | Không nên suy ngay | Cần đo tiếp |
| --- | --- | --- |
| Backend chỉ thấy private LB IP | Client IP gốc bị giả | LB SNAT/proxy mode và trusted metadata |
| Không thấy source port client ở backend | Gói chưa đến | NAT translation mapping hoặc upstream TCP socket |
| XFF chỉ public client, TCP peer là proxy | Dữ liệu mâu thuẫn | Header trust chain và downstream socket |
| XFF chứa IP lạ | Chắc chắn tấn công hoặc đúng client | Edge sanitize, trusted hops và raw peer |
| Source flow log ACCEPT, app timeout | Mọi firewall đều allow | LB selected target, backend ingress/reply |
| HTTP 503 ở ingress, backend log HTTP 200 | Backend trả 503 | Proxy local reply, retry attempts, request IDs |
| Proxy upstream reset, app không có HTTP log | App chủ động reset | TCP/TLS parser/connection logs hai phía |
| NAT entry UNREPLIED | Internet drop | WAN/LAN reverse packet, conntrack/capture quality |
| IP:port translated xuất hiện lại sau 20 phút | Cùng một client | NAT session lifecycle và endpoint/protocol |
| Kubernetes VIP:8080 chuyển PodIP:9090 | Application tự đổi port | Service targetPort/EndpointSlice/dataplane |
| TCP được nhưng HTTPS fail | DNS/NAT là root cause | TLS SNI/cert/ALPN/proxy policy |
| LB capture không thấy reply | Packet loss | LB mode DSR và backend return route |
| Hairpin client timeout | Cloud gateway hỏng | NAT reflection/source preservation/return path |
| QUIC UDP tuple đổi vẫn hoạt động | Correlation sai chắc chắn | QUIC rebinding/Connection ID và app telemetry |
| Proxy XFF có client public IP nhưng socket local port khác | NAT sai | L7 proxy tạo independent TCP connection |

## 18. Quy trình 10 bước từ nguồn tới đích

### Bước 1 — Khoá request/flow thật

Ghi lỗi nguyên văn, UTC, hostname/IP/port/protocol, source network/namespace, selected destination, request/trace ID khi có. Không lấy `clientIp` từ app log làm raw source nếu chưa biết nguồn field.

### Bước 2 — Vẽ ranh giới dịch địa chỉ và kết thúc TCP

Liệt kê NAT, L4/L7 LB, ingress/egress proxy, mesh/sidecar, Kubernetes Service VIP, backend. Đánh dấu hop nào **giữ TCP connection và rewrite tuple** và hop nào **kết thúc rồi tạo connection mới**.

### Bước 3 — Thu original tuple ở source

Từ socket/PCAP/source logs xác định actual local IP:port, remote IP:port, protocol, time, route. Với explicit proxy, remote của source là proxy.

### Bước 4 — Thu NAT binding đúng session

Ghi pre/post tuples, NAT device/zone, session create/expire, direction và counters. Không tự suy port mapping hoặc flush conntrack.

### Bước 5 — Đối chiếu frontend LB và selected backend

Ghi listener/VIP, LB mode, target IP:port, target health, source preservation và selected instance. Nếu L7 LB, có TCP connection mới tới target.

### Bước 6 — Đối chiếu proxy downstream/upstream

Lấy remote/local addresses, upstream local/remote socket, request ID, Host/SNI, response flags/details và attempts. Phân biệt TCP peer với XFF/PROXY metadata có trust policy.

### Bước 7 — Kiểm tra backend đã nhận đến tầng nào

Quan sát backend socket/PCAP, listener, TLS/HTTP logs và exact request ID. Thiếu HTTP log có thể do lỗi trước parser chứ không nhất thiết packet không tới.

### Bước 8 — Lần chiều reply

Tìm SYN-ACK/RST/FIN, reverse NAT mapping, asymmetric route/state, proxy response hoặc H2 stream reset. Không gán root cause từ một chiều packet duy nhất.

### Bước 9 — Kiểm tra độ tin cậy

Xem log sampling/aggregation/delivery, pcap drops/filter, clock skew, realip/XFF trust, port reuse, Kubernetes dataplane mode. Nếu logs lệch, xác minh cùng attempt/connection trước khi nghi corruption.

### Bước 10 — Kết luận và đề xuất thay đổi

Tách **Observed / Configured / Hypothesis**, ghi hop đã chứng minh, dữ kiện còn thiếu và phép thử ít tác động tiếp theo. Nếu thay NAT, route, LB config, XFF trust hoặc firewall, có owner, approval, baseline, canary và rollback.

## 19. Mười tám tình huống chẩn đoán có lời giải

### Tình huống A — Client port không còn trên backend

**Dữ kiện:** Client log `192.0.2.44:54010 → 198.51.100.25:443`. Backend thấy TCP peer `10.2.4.21:42128`; ingress log có request `req-7f`, upstream `10.2.6.33:8080`.

**Phân tích:** ingress proxy **tạo connection B** từ `10.2.4.21:42128` tới backend; source port 54010 thuộc **connection A**, không phải connection B. Nối theo request ID/proxy downstream–upstream logs/time, không tìm port 54010 trên backend.

### Tình huống B — L4 LB DNAT giữ source

**Dữ kiện:** VIP `198.51.100.25:443` được LB chuyển tới `10.2.4.21:8443`; ingress thấy source `192.0.2.44:54010`.

**Phân tích:** phù hợp LB **DNAT destination** mà giữ source ở đường đó, nhưng cần xác minh mode/config và capture. Đây có thể vẫn là **cùng TCP connection A** trước khi ingress terminate. Không áp kết luận cho LB khác có SNAT.

### Tình huống C — LB SNAT source và đổi source port

**Dữ kiện:** Client là `192.0.2.44:54010`, LB backend-facing flow là `10.2.0.5:41002 → 10.2.4.21:8443`.

**Phân tích:** ingress thấy **translated peer** `10.2.0.5`. Muốn biết client gốc cần LB session logs/PROXY protocol hoặc trusted forwarded metadata. Không thể đoán 54010 từ 41002 hay từ private IP.

### Tình huống D — XFF bị giả mạo

**Dữ kiện:** Client trực tiếp gửi `X-Forwarded-For: 203.0.113.100` dù TCP source là `192.0.2.44`. Backend ghi `clientIp=203.0.113.100` vì lấy phần tử đầu.

**Phân tích:** đó có thể là untrusted client-supplied metadata. Cần ingress sanitize/trust policy, log raw TCP peer và chỉ nhận forwarded headers từ trusted proxy. **Không sửa NAT** để chữa client-IP spoofing.

### Tình huống E — Nginx realip làm $remote_addr đổi

**Dữ kiện:** Nginx có realip module, access log `$remote_addr=192.0.2.44` nhưng raw socket peer từ LB là `10.2.0.5`.

**Phân tích:** `$remote_addr` có thể đã được realip rewrite theo trusted header; `$realip_remote_addr` có thể hỗ trợ xem peer trước rewrite. Không tuyên bố LB preserve source IP chỉ vì remote_addr là public client.

### Tình huống F — PROXY protocol listener không khớp

**Dữ kiện:** LB thêm PROXY v1 header nhưng downstream TLS listener không được bật PROXY parsing; request bị đóng trước TLS handshake.

**Phân tích:** lỗi **wire protocol mismatch** tại listener, không chứng minh DNS/TCP route lỗi. Kiểm tra cấu hình cả sender/receiver với owner, không tự bật/tắt PROXY trên production trước khi đánh giá blast radius.

### Tình huống G — Một request ba upstream attempts

**Dữ kiện:** Ingress access log một `req-9a`, list upstream IP `10.2.6.31`, `10.2.6.32`, `10.2.6.33`; backend có ba log lines.

**Phân tích:** một downstream request tạo **nhiều upstream attempts** vì retries. Ghép attempt index, selected upstream, errors và timestamps. Không kết luận log bị duplicate hoặc ba clients cùng source port.

### Tình huống H — Public NAT port bị tái sử dụng

**Dữ kiện:** Mapping `203.0.113.18:61008` thuộc client A lúc 10:00; một log cùng source port lúc 10:25 được gán A trong báo cáo.

**Phân tích:** NAT mapping có thể đã hết hạn rồi cấp cho B. Phải so **session start/end, destination IP:port, protocol, NAT zone/device**. Port reuse làm attribution theo source port đơn lẻ không an toàn.

### Tình huống I — Hairpin NAT reply lệch đường

**Dữ kiện:** Client `10.2.1.10` gọi public VIP nội bộ; gateway DNAT tới server cùng subnet, server reply trực tiếp tới client làm TCP fail.

**Phân tích:** phù hợp asymmetric/hairpin path thiếu reverse translation; xác minh pcap hai chiều, NAT binding và route. Không khẳng định mọi hairpin phải SNAT; sửa chỉ sau khi rõ topology.

### Tình huống J — DSR không có reply ở load balancer

**Dữ kiện:** LB capture thấy inbound SYN và forward tới backend; backend reply thẳng tới client, LB không thấy SYN-ACK.

**Phân tích:** có thể là **Direct Server Return đúng thiết kế**. Kiểm tra LB mode và capture ở backend/client. Không gọi LB packet loss chỉ vì reply bypass LB.

### Tình huống K — Service ClusterIP DNAT sang Pod targetPort

**Dữ kiện:** Java client kết nối `10.96.20.30:8080`; backend Pod thấy request tới `10.244.3.16:9090`.

**Phân tích:** Service port và targetPort khác là bình thường. Đọc Service/EndpointSlices và dataplane, không xem ứng dụng cố tình gọi sai port. Nếu có ingress L7, còn một connection mới cần ghép.

### Tình huống L — externalTrafficPolicy Local mà app vẫn thấy proxy IP

**Dữ kiện:** Kubernetes Service có `externalTrafficPolicy: Local`, nhưng app thấy source là ingress Pod IP.

**Phân tích:** source preservation của Service chỉ liên quan các **hops nó xử lý**; ingress L7 tạo upstream connection từ IP của chính nó. Muốn original client IP, cần trusted metadata và app parsing đúng.

### Tình huống M — Connection pool làm source port cũ xuất hiện nhiều requests

**Dữ kiện:** Backend thấy `10.2.4.21:42128` cho nhiều HTTP/2 streams với request IDs khác nhau.

**Phân tích:** một upstream pooled TCP connection có thể mang nhiều HTTP/2 streams. Không lấy cùng 5-tuple kết luận requests là cùng giao dịch. Dùng HTTP stream/request IDs để tách.

### Tình huống N — Không có conntrack trên host dùng eBPF

**Dữ kiện:** Kubernetes eBPF dataplane định tuyến Service; operator tìm iptables NAT rule/conntrack entry trên một node nhưng không thấy.

**Phân tích:** bản đồ điểm đo sai có thể giải thích; dataplane có thể chọn endpoint qua eBPF socket/service maps hoặc ở node khác. Xác định product/mode và đúng node/namespace, không tuyên bố Kubernetes Service hỏng vì iptables trống.

### Tình huống O — NAT64 tạo IPv4 source khác IPv6 source

**Dữ kiện:** IPv6-only client gọi synthesized AAAA; backend IPv4 log thấy source `203.0.113.18:61008` từ NAT64 pool.

**Phân tích:** cần NAT64 mapping/translated tuple cùng time, không tìm literal IPv6 client address trên backend IPv4 logs. DNS64, translator policy và IPv6/IPv4 route quyết định path.

### Tình huống P — QUIC NAT rebinding

**Dữ kiện:** Một HTTP/3 session đổi UDP source port do NAT mapping được tái cấp, application stream vẫn tiếp tục.

**Phân tích:** QUIC có cơ chế connection ID/migration để hỗ trợ thay đổi path; một UDP 5-tuple mới không nhất thiết là application session mới. Phải dùng QUIC endpoint telemetry/connection IDs, không chỉ ghép source port.

### Tình huống Q — TCP OK nhưng TLS SNI sai

**Dữ kiện:** Đã ghép đủ NAT mapping và TCP handshake; operator gọi HTTPS trực tiếp bằng IP `10.2.6.33`, certificate mismatch.

**Phân tích:** TLS/virtual-host identity bị đổi khi bỏ hostname URL. Giữ SNI/Host như request thật, dùng `curl --resolve` với quyền và endpoint hợp lệ để pin IP mà không tắt verification. Không thay NAT.

### Tình huống R — Firewall ACCEPT trước SNAT, REJECT sau SNAT

**Dữ kiện:** Source firewall log ACCEPT flow từ `10.10.2.8`; destination SG chỉ cho private source CIDR cũ, nhưng post-SNAT source là `203.0.113.18`.

**Phân tích:** hai policies đang kiểm tra **hai tuples khác nhau**. Giải quyết bằng cách xác định source được thấy tại đúng security boundary và rule intended access, không tự mở toàn inbound ports. Lưu translation và return path evidence trước thay đổi.

## 20. Hai mươi bài tập tự đánh giá có đáp án

### Bài 1 — 5-tuple gồm những thành phần nào?

**Đề:** TCP từ `192.0.2.44:54010` tới `198.51.100.25:443`: ghi đầy đủ 5-tuple.

**Đáp án:** `(TCP, 192.0.2.44, 54010, 198.51.100.25, 443)`; khi đưa vào báo cáo còn cần timestamp, direction, interface/namespace.

### Bài 2 — SNAT và DNAT khác nhau ở đâu?

**Đề:** Source `10.10.2.8` thành `203.0.113.18`; destination `198.51.100.25:443` thành `10.2.4.21:8443`.

**Đáp án:** thay source là SNAT, thay destination là DNAT; thay cả port là port translation. Hai phép có thể cùng xuất hiện trong một NAT binding.

### Bài 3 — NAT có luôn đổi port không?

**Đề:** SNAT từ private sang public IP có bắt buộc đổi source port?

**Đáp án:** không. NAT allocator có thể giữ port cũ hoặc đổi do collision/chính sách; phải đọc mapping hoặc capture, không dự đoán.

### Bài 4 — TCP connection sau reverse proxy?

**Đề:** Ingress nhận connection A rồi tạo upstream B. TCP seq của B có tiếp nối A không?

**Đáp án:** không. B là TCP connection độc lập, có source port/sequence/TLS state riêng; ghép bằng proxy request/connection logs.

### Bài 5 — Source port gốc biến mất

**Đề:** Client `54010`, backend `42128`. Có chắc firewall làm rơi packet?

**Đáp án:** không. 42128 có thể là port của connection mới do proxy tạo, hoặc NAT dịch port. Xác định hop/translation để giải thích.

### Bài 6 — $remote_addr là TCP peer luôn đúng?

**Đề:** Nginx bật realip, `$remote_addr` trả client public IP. Có chắc raw TCP peer là IP đó?

**Đáp án:** không. Realip có thể rewrite request client address; xem trusted proxy config và `$realip_remote_addr`/socket info.

### Bài 7 — XFF đầu tiên có đáng tin?

**Đề:** Backend lấy `X-Forwarded-For` phần tử đầu làm client IP nhưng edge chuyển header của người ngoài nguyên vẹn.

**Đáp án:** không an toàn. Client có thể giả header; edge phải sanitize và backend chỉ tin known proxies/hops.

### Bài 8 — PROXY protocol đổi socket peer?

**Đề:** Backend nhận PROXY v2 original source `192.0.2.44`, TCP peer là LB `10.2.0.5`. TCP peer đã thành 192.0.2.44 chưa?

**Đáp án:** chưa. PROXY là metadata có định dạng, không đổi TCP socket peer; cả sender và receiver phải được cấu hình/tin cậy.

### Bài 9 — Listener không hỗ trợ PROXY?

**Đề:** LB thêm PROXY v1 vào trước TLS nhưng app listener chờ TLS ClientHello ngay byte đầu. Giai đoạn nào lỗi?

**Đáp án:** protocol parsing/handshake tại listener; không mặc định DNS hoặc TCP route lỗi.

### Bài 10 — Một HTTP/2 connection nhiều requests

**Đề:** Backend thấy cùng 5-tuple cho 15 requests. Chúng có phải một HTTP request không?

**Đáp án:** không. HTTP/2 multiplexing/connection pooling có thể mang nhiều streams trên một TCP connection; phân biệt bằng request/stream ID.

### Bài 11 — Retry tạo nhiều upstream hosts

**Đề:** Ingress một request ID nhưng ba upstream attempts. Số backend log có bắt buộc là một?

**Đáp án:** không. Một request downstream có thể đi nhiều attempts, cần attempt index/selected host/UTC và idempotency analysis.

### Bài 12 — NAT public port reuse

**Đề:** Hai log cách nhau 25 phút có cùng public source IP:port. Có thể gán cùng client?

**Đáp án:** không đủ. Cần NAT session lifetime, destination/protocol, zone/device và correlation metadata để loại trừ port reuse.

### Bài 13 — Cloud ACCEPT là HTTP 200?

**Đề:** VPC flow log tại source ghi ACCEPT. Backend đã trả 200?

**Đáp án:** không. ACCEPT là verdict/flow disposition tại logging scope; chưa chứng minh full TCP/TLS/HTTP success.

### Bài 14 — Pcap sau SNAT lọc port trước NAT

**Đề:** WAN tcpdump filter source port 52144, NAT đã dịch thành 61008. Không thấy packet chứng minh WAN drop?

**Đáp án:** không. Filter sai tuple. Xem binding để dùng post-NAT tuple, kiểm tra interface/capture drops.

### Bài 15 — Hairpin NAT và chiều reply

**Đề:** Client nội bộ gọi public VIP của server cùng subnet; SYN tới server nhưng reply bypass gateway. Điều gì có thể xảy ra?

**Đáp án:** reply source/path không khớp state mong đợi, TCP failure; cần vẽ reverse NAT/return route. Không áp SNAT nếu chưa đánh giá topology.

### Bài 16 — DSR không thấy reply tại LB

**Đề:** LB chạy DSR, capture không thấy response. Có chắc mạng mất gói?

**Đáp án:** không. Server có thể direct-return tới client theo thiết kế; xác minh mode và backend/client captures.

### Bài 17 — Service targetPort

**Đề:** Client gọi ClusterIP `10.96.20.30:8080`, app nhận `10.244.3.16:9090`. Có sai NAT?

**Đáp án:** không nhất thiết. Đây có thể là Service VIP/servicePort → PodIP/targetPort translation bình thường.

### Bài 18 — NAT64 source family

**Đề:** IPv6 client đi qua NAT64, backend IPv4 log có source IPv4 khác. Phải tìm source IPv6 ở backend log?

**Đáp án:** không. Ghép translator mapping IPv6→IPv4/port với UTC và đúng address family.

### Bài 19 — CONNECT proxy và DNS

**Đề:** Client dùng explicit HTTP CONNECT proxy, client pcap không thấy SYN tới backend API IP. Có chắc request chưa đi?

**Đáp án:** không. Client TCP peer là forward proxy, proxy có thể resolve API và mở upstream socket. Cần proxy CONNECT/access logs và backend evidence.

### Bài 20 — Phép kiểm ít tác động

**Đề:** Backend log chỉ có private proxy source IP; đồng nghiệp muốn đổi toàn bộ LB SNAT mode và tắt firewall để “xem client IP có hiện không”. Nên làm gì?

**Đáp án:** đọc LB mode, proxy downstream/upstream logs, trusted XFF/PROXY config và NAT mappings cùng timestamp trước. Chỉ đổi có owner/approval/canary/rollback và đã đánh giá ảnh hưởng routing/security.

## 21. Bài thực hành tổng hợp: ghép bốn điểm log thành một yêu cầu

Giả sử một người dùng gọi HTTPS API qua edge LB và ingress reverse proxy. Các điểm quan sát sau được đưa ra trong một incident, toàn bộ địa chỉ/IDs đều **giả định**:

~~~text
2026-12-08T03:10:12.100Z - Client capture:
  TCP 192.0.2.44:54010 -> 198.51.100.25:443  SYN

2026-12-08T03:10:12.104Z - LB front session:
  TCP client 192.0.2.44:54010 -> VIP 198.51.100.25:443

2026-12-08T03:10:12.105Z - LB translation mapping:
  Pre:  192.0.2.44:54010 -> 198.51.100.25:443
  Post: 10.2.0.5:41002   -> 10.2.4.21:8443

2026-12-08T03:10:12.110Z - Ingress HTTP access log:
  req=req-7f, TCP peer=10.2.0.5:41002
  trusted client from PROXY protocol=192.0.2.44
  local=10.2.4.21:8443, Host=api.example.test
  selected upstream=10.2.6.33:8080
  upstream local=10.2.4.21:42128

2026-12-08T03:10:12.116Z - Backend:
  TCP peer=10.2.4.21:42128
  local=10.2.6.33:8080, request_id=req-7f
  responded HTTP 200

2026-12-08T03:10:12.139Z - Ingress:
  downstream HTTP 200, request_id=req-7f

2026-12-08T03:10:12.151Z - Client:
  received HTTP 200, request_id=req-7f
~~~

### 21.1. Vẽ ba bộ nhận dạng khác nhau

- **TCP connection A:** client đến LB/ingress, với pre/post NAT tuples và session lifetime.
- **TCP connection B:** ingress upstream đến backend, có source port `42128`.
- **HTTP request R:** `req-7f` được proxy xử lý trên A và gửi trên B; trong ví dụ, backend/ingress có cùng request ID, nhưng phải xem nó có được propagate đúng trong thực tế hay không.

**Không** xem source port `41002` là port do client mở ở `192.0.2.44`, và không xem `42128` là một NAT mapping của chính client khi chưa có chứng cứ LB/ingress. Trên đường thực, `41002` là port sau SNAT của A; `42128` là source port của B.

### 21.2. Bảng xác minh chặng và chiều

| Quan sát | Source IP:port | Dest IP:port | Connection/session | Bằng chứng nối |
| --- | --- | --- | --- | --- |
| Client→LB trước NAT | 192.0.2.44:54010 | 198.51.100.25:443 | A | Client pcap/LB front |
| LB→ingress sau NAT | 10.2.0.5:41002 | 10.2.4.21:8443 | A / LB translation | Pre/post binding record |
| Ingress downstream socket | 10.2.0.5:41002 | 10.2.4.21:8443 | A terminates | Socket/access log |
| Ingress upstream socket | 10.2.4.21:42128 | 10.2.6.33:8080 | B created | Proxy request+upstream fields |
| Backend inbound socket | 10.2.4.21:42128 | 10.2.6.33:8080 | B | Backend/socket log |
| Backend HTTP response | B reply to ingress | - | R on B | req-7f/application log |
| Ingress HTTP response | A reply to client through LB mapping | - | R on A | req-7f/proxy/client log |

Ở ví dụ này, có đủ bằng chứng để nói **request R thành công qua toàn đường vào thời điểm thử**. Nhưng chưa chứng minh mọi requests/ports/clients đều thành công hoặc không có retransmissions ngoài phạm vi logs.

### 21.3. Nếu thiếu bản ghi LB translation?

Giả sử chỉ có client capture và ingress log cùng thời gian. Có thể **nghi** `192.0.2.44` và `10.2.0.5` thuộc cùng request nếu trusted PROXY metadata đã có, nhưng cần:

1. Xác minh PROXY source chỉ đến từ **LB sender được tin cậy**.
2. Đọc LB listener/target config cho đúng thời điểm.
3. Ghép request ID/session timeline hoặc frontend log.
4. Loại trừ concurrent requests/port reuse/clock skew.

Nếu không thể truy cập LB mapping, ghi **“không có bằng chứng session pre/post NAT trực tiếp”** thay vì tạo cặp port mapping giả.

### 21.4. Nếu ingress ghi HTTP 503 còn backend trả 200?

Có thể request `req-7f` được retry tới endpoint khác, response 200 thuộc attempt không được sử dụng, request ID bị trùng, hoặc proxy trả 503 local do khác timing/route. Cần **attempt list, response flags/details, upstream host/time/bytes** và log backend đúng endpoint. Chưa được quy đó là NAT issue chỉ vì HTTP statuses không khớp.

### 21.5. Nếu chỉ có flow log ACCEPT nhưng client timeout?

Flow log không xác nhận backend đã nhận SYN hoặc HTTP response. Phép đo tiếp theo có sức phân biệt là thu **backend-side SYN/SYN-ACK** hoặc LB/ingress transport logs cho đúng tuple/time. Không thay firewall/target selection dựa trên một dòng ACCEPT.

### 21.6. Tách observed/configured/hypothesis trong bài thực hành

| Mã | Loại | Nội dung | Phạm vi |
| --- | --- | --- | --- |
| O1 | Observed | Client capture thấy SYN tại 03:10:12.100Z | Source interface/flow |
| O2 | Observed | LB log mapping pre→post A | Device/zone/time cụ thể |
| O3 | Observed | Ingress socket và selected upstream B | Proxy instance |
| O4 | Observed | Backend log request_id=req-7f, HTTP 200 | Application backend |
| C1 | Configured | LB listener VIP443 → ingress8443 | Snapshot LB config |
| C2 | Configured | Ingress trusted PROXY sender range | Proxy trust config |
| H1 | Hypothesis | Một incident khác timeout do NAT state expiry | Chưa đo ở thời điểm khác |
| H2 | Hypothesis | Một incident khác 503 do upstream retry | Chưa có attempt logs |

Bài tập mở: nếu bỏ O2, độ tin cậy của mối nối giữa client socket và ingress socket giảm. Nếu bỏ O4, bạn chưa chứng minh backend app xử lý thành công dù proxy có thể báo 200. Hãy ghi **điều thiếu** thay vì nối bằng cảm giác.

## 22. Mẫu biên bản điều tra địa chỉ/cổng qua nhiều lớp

~~~text
Incident ID / owner / người ghi nhận:
Thời gian UTC và sai lệch clock nếu biết:
Triệu chứng nguyên văn (DNS/TCP/TLS/HTTP/gRPC):
Hostname URL/Host/:authority, SNI, method, request ID:
Actual source device, network namespace, source IP:port:
Destination DNS A/AAAA, VIP IP:port, actual selected endpoint:
Layer 0 client socket/PCAP tuple và timestamp:
Layer 1 firewall/LB original packet tuple và direction:
Layer 1 NAT binding ID/device/zone/session created/expired:
Layer 1 post-NAT translated tuple (cả source/destination nếu đổi):
Layer 2 proxy downstream remote/local socket:
Layer 2 raw TCP peer và trusted client metadata phải ghi riêng:
X-Forwarded-For/Forwarded/PROXY protocol value và sender trust:
TLS termination/origination points, SNI và cert identity:
Layer 2 proxy upstream cluster/host/local source port:
Layer 2 HTTP request/trace ID, stream ID, retry attempts:
Layer 3 mesh sidecar/waypoint downstream/upstream nếu có:
Layer 4 Kubernetes Service VIP:servicePort / PodIP:targetPort:
Layer 5 backend socket peer/local, process listener:
Backend request log/tracing, HTTP/gRPC status/timing:
Connection A, connection B, NAT binding, request R relations:
Reverse path SYN-ACK/RST/FIN/reverse NAT and proxy response:
Cloud flow log scope/sampling/aggregation/action/time window:
Capture point/interface/filter/snaplen/dropped stats:
NAT port reuse/overlapping private subnet/IP family caveats:
LB mode L4/DNAT/SNAT/L7/DSR, source-preservation:
OS routing/VRF/host firewall/NetworkPolicy at each hop:
Observed O1/O2/O3, source and timestamp for each:
Configured C1/C2 and time config snapshot taken:
Hypotheses H1/H2 and their falsifying observations:
What remains unknown; confidence for each hop:
Next lowest-impact evidence-gathering step:
If change proposed: owner, approval, canary, baseline, rollback:
PII/secret redaction, retention and access classification:
~~~

### 22.1. Một mẫu kết luận đúng phạm vi

> Trong cửa sổ 03:10:12.100–03:10:12.151 UTC, client `192.0.2.44:54010` kết nối public VIP `198.51.100.25:443`. LB session log ghi ánh xạ sau DNAT/SNAT thành `10.2.0.5:41002 → 10.2.4.21:8443`. Ingress proxy ghi downstream peer tương ứng và upstream connection riêng `10.2.4.21:42128 → 10.2.6.33:8080`. Backend có request `req-7f` và trả HTTP 200; ingress và client cũng ghi nhận HTTP 200. Như vậy đã chứng minh yêu cầu **cụ thể này** thành công; địa chỉ `10.2.4.21` tại backend là **proxy upstream peer**, không phải original client. Chưa có bằng chứng về một lỗi intermittent xảy ra ngoài cửa sổ đã đo.

### 22.2. Tách metadata tin cậy và dữ liệu tự khai

Nếu header `X-Forwarded-For` không có trusted proxy chain đã xác minh, ghi nó là **untrusted claimed client IP**. Không đưa vào kết luận “source packet IP” hoặc dùng để quy trách nhiệm người dùng. Nếu có PROXY metadata từ LB trusted, lưu cả sender identity và socket peer, không xoá dữ liệu gốc.

## 23. An toàn vận hành và checklist trước khi kết luận

### 23.1. Những hành động không nên dùng làm phép thử đầu tiên

- Reset/xóa conntrack sessions, flush firewall/NAT rules, đổi source NAT mode.
- Chuyển L4 LB sang L7 hoặc bật PROXY protocol trên listener production khi backend chưa tương thích.
- Cho phép toàn bộ public IPs vào backend để xem client IP xuất hiện.
- Thay trusted proxy ranges bằng `0.0.0.0/0` hoặc tin toàn bộ XFF của Internet.
- Bật verbose HTTP header logging và full PCAP trên production không giới hạn.
- Restart ingress/sidecar hoặc disable TLS verification chỉ để “loại trừ mạng”.
- Dùng một tool đổi source IP/proxy path rồi coi phép thử là tương đương app thật.

Những hành động trên **đổi trạng thái mạng và có thể ảnh hưởng khách hàng/an ninh**. Chỉ thực hiện sau owner approval, blast-radius review, canary, monitoring và rollback.

### 23.2. Checklist xác minh từng chặng

- [ ] Tôi đã ghi actual client source/destination 5-tuple và UTC.
- [ ] Tôi biết flow dùng TCP hay UDP/QUIC, IPv4 hay IPv6.
- [ ] Tôi xác định source OS/netns/VRF và proxy settings.
- [ ] Tôi vẽ rõ NAT, LB, ingress, service mesh, Service VIP và backend.
- [ ] Tôi ghi pre/post NAT source IP:port và destination IP:port, không chỉ IP.
- [ ] Tôi phân biệt SNAT, DNAT, port translation và proxy connection termination.
- [ ] Tôi không đoán NAT allocated port theo port gốc.
- [ ] Tôi kiểm tra NAT session start/expiry và nguy cơ port reuse.
- [ ] Tôi biết NAT zone/device khi private CIDR trùng nhau.
- [ ] Tôi ghi LB mode và selected target, không mặc định preserve source.
- [ ] Tôi phân biệt TCP peer thật với trusted original client metadata.
- [ ] Tôi kiểm tra XFF/Forwarded chain và trusted proxy boundaries.
- [ ] Tôi không chọn XFF đầu tiên làm client identity mặc định.
- [ ] Tôi kiểm tra PROXY protocol sender/receiver cùng cấu hình.
- [ ] Tôi biết Host, SNI, :authority và IP:port nằm ở các lớp khác nhau.
- [ ] Tôi thu downstream và upstream socket addresses của proxy nếu có.
- [ ] Tôi không nối TCP sequence numbers qua L7 reverse proxy.
- [ ] Tôi ghi request/trace IDs và khả năng spoofing/sampling/rewrites.
- [ ] Tôi xét một request có nhiều upstream retries/attempts.
- [ ] Tôi xét nhiều HTTP/2 streams dùng cùng TCP connection pool.
- [ ] Tôi biết Kubernetes Service VIP và endpoint PodIP/targetPort khác nhau.
- [ ] Tôi không dùng iptables-only giả định cho mọi eBPF dataplane.
- [ ] Tôi kiểm tra Source IP preservation theo toàn bộ LB/ingress/mesh chain.
- [ ] Tôi đã vẽ chiều reply với reverse NAT/state.
- [ ] Tôi xét hairpin NAT/DSR/asymmetric routing khi topology phù hợp.
- [ ] Tôi không tìm IPv6 source literal trong IPv4 backend log qua NAT64.
- [ ] Tôi không tìm TCP SYN trong QUIC UDP/443 traffic.
- [ ] Tôi biết flow log ACCEPT tại một interface không chứng minh HTTP success.
- [ ] Tôi kiểm tra capture filter trước/sau translation theo đúng tuple.
- [ ] Tôi kiểm tra capture drops/offload/tunnel/clock skew.
- [ ] Tôi không dump toàn bộ conntrack/ruleset hoặc PCAP chứa dữ liệu nhạy cảm.
- [ ] Tôi có bằng chứng cho từng hop được kết luận; không điền giá trị đoán.
- [ ] Tôi phân biệt Observed, Configured và Hypothesis.
- [ ] Mọi thay đổi được đề xuất có owner, approval, baseline, canary và rollback.

## 24. Tổng kết và quy tắc ghi nhớ

### 24.1. Năm câu hỏi để tránh kết luận sai

1. **IP:port này được thấy ở đâu?** Source host, LB frontend, LB backend, proxy downstream, proxy upstream hay app backend?
2. **Có translation hay connection termination tại hop đó không?** SNAT/DNAT giữ một TCP connection khác với L7 proxy tạo TCP connection mới.
3. **Tôi có session mapping hoặc request/attempt evidence nào?** Không nối các chặng chỉ từ source IP, port hoặc giây timestamp.
4. **Original client IP đến từ đâu và ai có thể giả nó?** Raw socket, trusted PROXY protocol hay HTTP header qua proxy chain?
5. **Chiều reply và tầng ứng dụng đã được chứng minh chưa?** TCP SYN/ACK, TLS handshake, HTTP/gRPC status và proxy-generated errors là các câu hỏi khác nhau.

### 24.2. Kết luận bài học

**Kết luận bài học:** để **xác định địa chỉ và cổng trước sau từng tầng proxy hoặc NAT**, phải ghi 5-tuple, direction, UTC và điểm quan sát ở **mỗi ranh giới**. NAT có thể dịch source/destination IP/port trong cùng connection và sử dụng state để đảo chiều reply; reverse proxy thường kết thúc TCP/TLS rồi tạo **kết nối mới** với source port/sequence riêng. Thông tin client gốc trong `X-Forwarded-For`, `Forwarded` hoặc PROXY protocol chỉ được coi là đáng tin khi đã xác minh **trusted sender và parsing rules**. Kết hợp NAT session mappings, LB/proxy downstream–upstream logs, request IDs, Service/EndpointSlice, flow logs và packet capture hai phía giúp nối đúng các chặng, phân biệt lỗi routing/firewall/TCP/TLS/HTTP, và **không thay cấu hình mạng theo phỏng đoán**.










