# Vẽ sơ đồ đường đi qua DNS, gateway, proxy, firewall và backend

## Mục tiêu bài học

Bài học thuộc chương **Bối cảnh sự cố** của mô-đun **NETWORK_TROUBLESHOOTING**. Khi người dùng báo “API không truy cập được”, câu hỏi đầu tiên không phải “nên đổi DNS hay mở firewall?” mà là **“yêu cầu này đã đi qua những thành phần nào, theo hướng nào, ở chặng nào đã có bằng chứng thành công hoặc thất bại?”**.

Mục tiêu của bài là dựng **sơ đồ đường đi có thể kiểm chứng** từ máy nguồn, phân giải DNS, gateway, định tuyến, proxy, firewall/NAT, load balancer, TLS endpoint đến backend; phân biệt **đường dự kiến** với **đường quan sát thực** rồi khoanh vùng sự cố mà không sửa cấu hình theo phỏng đoán.

Sau bài học, bạn có thể:

- Vẽ ít nhất **hai lớp sơ đồ tách biệt**: đường **DNS resolution** để tìm IP và đường **data/connection path** mang TCP, TLS, HTTP hoặc gRPC.
- Chỉ rõ **nguồn gửi thực**, đích IP/port, interface/gateway, policy/VRF, forward proxy, reverse proxy, firewall/NAT và backend ở từng chặng.
- Biết thiết bị nào chỉ **chuyển tiếp packet**, thiết bị nào **kết thúc TCP/TLS rồi mở kết nối mới**, và thành phần nào **tạo HTTP status**.
- Ghi được **chiều đi và chiều về**, IP/port trước–sau NAT, ranh giới các mạng và phần chưa biết thay vì giả định mọi gói đi một đường duy nhất.
- Dùng `dig`, `getent`, `ip route get`, `traceroute`, `curl`, `nc`, `ss`, `tcpdump`, Wireshark, log proxy/firewall/backend và distributed tracing để kiểm chứng từng cạnh sơ đồ.
- Thiết lập bản đồ bằng chứng **expected vs observed**, định vị lớp DNS, IP/routing, TCP, TLS, HTTP và ứng dụng trước khi đề xuất phép thử hoặc thay đổi cấu hình.

> **Nguyên tắc cốt lõi:** Sơ đồ không phải tranh minh họa cho đẹp. Mỗi mũi tên cần có **nguồn, đích, giao thức/cổng, điểm đo và mức tin cậy**. Một thành phần chưa đo được phải được đánh dấu **“chưa xác minh”**, không vẽ như chắc chắn đã có traffic đi qua.

## 1. Vì sao sơ đồ đường đi quan trọng khi xử lý sự cố?

Một người dùng mở `https://api.example.com/orders/42` và nhận timeout. Cùng triệu chứng có thể xuất hiện khi:

- Resolver không phân giải được hostname hoặc trả IP thuộc môi trường sai.
- Host chọn route qua VPN thay vì gateway Internet, hoặc nguồn thực ở container có route khác host.
- Firewall chặn TCP SYN, chặn gói chiều về hoặc NAT state hết hạn.
- Forward proxy bắt kết nối nhưng không mở được đường tới origin.
- TCP tới load balancer thành công, TLS handshake lỗi do SNI/chứng chỉ.
- Reverse proxy nhận HTTPS bình thường nhưng kết nối upstream backend lỗi.
- Backend đã nhận request, nhưng DB chậm và gateway phát HTTP 504.
- Backend trả HTTP 200 nhưng nội dung báo lỗi nghiệp vụ.

Nếu không có sơ đồ, nhóm mạng có thể điều tra tuyến tới **backend IP** trong khi client chỉ kết nối TCP tới **proxy IP**; nhóm ứng dụng có thể nhìn HTTP 502 mà tưởng client không kết nối TCP được.

Một sơ đồ tốt phải làm rõ **những kết nối mạng thật**, không nối tất cả tên công nghệ thành chuỗi mặc định.

### 1.1. Ba câu hỏi mà sơ đồ phải trả lời

| Câu hỏi | Nội dung cần có trên sơ đồ |
|---|---|
| **Ai giao tiếp với ai?** | Hostname, IP thực, source IP/port, destination IP/port, namespace, tenant, môi trường |
| **Qua đâu và ở tầng nào?** | DNS resolver, gateway, route, firewall, NAT, proxy, LB, TLS termination, ingress, backend, dependency |
| **Điều gì đã được quan sát?** | DNS QNAME/answer, SYN/SYN-ACK, ClientHello, HTTP status, gRPC status, request/trace ID, log và timestamp |

Lỗi phổ biến là vẽ một sơ đồ “Client → DNS → Gateway → Firewall → Backend” như thể DNS server là **router chuyển tiếp gói HTTPS**. Thông thường **không phải vậy**: client gửi truy vấn DNS tới resolver; sau khi nhận IP, client tạo kết nối dữ liệu theo **một đường riêng**. Chỉ trong kiến trúc proxy/chuyên dụng mới có nhiều yếu tố bổ sung và cần vẽ đúng cơ chế thực.

### 1.2. Các tầng không nhất thiết là các máy riêng

Trong một thiết kế:

- Gateway có thể đồng thời là **router, firewall và thiết bị NAT**.
- Reverse proxy có thể tích hợp **load balancing, WAF và TLS termination**.
- DNS forwarder và cache có thể chạy trên máy client hoặc node.
- Kubernetes ingress controller, service mesh sidecar và gateway có thể thay đổi nơi kết thúc kết nối.
- Một địa chỉ công khai có thể đại diện cho **VIP** của nhiều backend.

Hãy gắn **vai trò kỹ thuật** lên node thiết bị, nhưng chỉ tạo node riêng khi có **ranh giới quan sát hoặc ranh giới kết nối thật**. Nếu không biết firewall và NAT là cùng một thiết bị, ghi rõ đang là giả thuyết.

## 2. Trước khi vẽ: thu bối cảnh của đúng sự cố

Vẽ từ dữ liệu có thật. Trước tiên ghi một **incident context** ngắn:

| Trường | Ví dụ giả định | Tại sao quan trọng |
|---|---|---|
| Triệu chứng | 30% yêu cầu GET bị timeout sau 10 giây | Nói về kết quả ứng dụng, chưa quy lỗi cho mạng |
| Thời gian | 09:00–09:15 ICT, UTC+07:00 | Ghép log/router events và tránh nhầm múi giờ |
| Máy nguồn | Pod `orders-api`, namespace `orders`, IP `10.42.5.17` | Khác với IP của node/laptop người đo |
| Người dùng đối chứng | Host `192.0.2.10` trong VLAN 20 không lỗi | So sánh những đường khác nhau |
| Tên đích | `api.example.com` | DNS, SNI và HTTP Host liên quan |
| IP đích thực | `203.0.113.20:443` tại lượt lỗi | Không mặc định hostname luôn trỏ cùng IP |
| Giao thức | HTTPS, HTTP/2 trên TCP/TLS | Khác HTTP/3 trên QUIC/UDP 443 |
| Proxy/VPN | Có egress proxy ở một nhóm Pod | Có thể thay endpoint TCP thật của client |
| Request ID | `req-demo-42` | Ghép log ở gateway và backend |
| Tỷ lệ và đối chứng | 7/20 lỗi ở Pod; 0/20 ở host | Giúp khoanh vùng phạm vi |
| Phần chưa biết | Firewall có NAT? Proxy terminate TLS? | Không điền phỏng đoán vào sơ đồ |

Các mạng `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` trong bài là **địa chỉ dành cho tài liệu**. Dải `10.0.0.0/8` minh họa địa chỉ riêng; không dùng địa chỉ ví dụ để đo các hệ thống trên Internet.

### 2.1. Xác định thời điểm của từng bản vẽ

Đường đi có thể đổi theo DNS TTL, CDN, thay đổi BGP, VPN reconnect, failover, policy routing, autoscaling hoặc Kubernetes endpoint updates. Một sơ đồ **lúc 09:00** không chứng minh đường **lúc 09:07** còn giống vậy.

Nên giữ ba trạng thái:

1. **Expected:** Theo cấu hình/thiết kế được chủ hệ thống xác nhận.
2. **Observed at incident:** Những hop/connection đã đo đúng thời điểm lỗi.
3. **Observed after recovery:** Những hop/connection sau khi dịch vụ khôi phục.

Nếu thiếu một trong các trạng thái, đánh dấu; không tự suy rằng cấu hình hiện tại phản ánh quá khứ.

### 2.2. Xác định “tài nguyên đích” theo nhiều tầng

Một URL có ít nhất ba định danh liên quan:

- **Hostname:** `api.example.com` — dùng cho DNS, TLS SNI, HTTP Host hoặc `:authority`.
- **IP/socket endpoint:** `203.0.113.20:443` — đích kết nối TCP mà client chọn, hoặc **IP proxy** nếu đang dùng proxy.
- **Ứng dụng logic:** `GET /orders/42` — có thể được router HTTP định tuyến tới backend khác tùy Host/path/header.

Một IP có thể phục vụ nhiều hostname; cùng hostname có thể ánh xạ nhiều IP; cùng một HTTP status có thể đến từ nhiều tầng. Sơ đồ phải lưu cả ba.

## 3. Bước đầu: tách đường DNS khỏi đường dữ liệu

### 3.1. Đường phân giải DNS là một chuỗi giao tiếp riêng

Sơ đồ minh họa khi ứng dụng **tự phân giải** hostname:

```text
                            NHÁNH DNS (control-plane cho việc chọn IP)

Ứng dụng / host 10.42.5.17
          |
          | getaddrinfo("api.example.com")
          v
Stub resolver / NSS / cache trong Pod hoặc host
          |
          | UDP/TCP 53 hoặc phương thức DNS được cấu hình
          v
DNS resolver nội bộ 10.20.0.53
          |
          | cache hit / forward / recursive resolution / split DNS
          v
DNS answer: api.example.com. -> 203.0.113.20 (minh họa)


                            NHÁNH DỮ LIỆU (không đi qua resolver theo mặc định)

Client 10.42.5.17
          |
          | TCP SYN tới 203.0.113.20:443
          v
Route / gateway -> firewall/NAT -> TLS endpoint -> backend
```

Một resolver recursive có thể truy vấn thêm nhiều DNS authoritative server; không cần vẽ toàn bộ cây DNS lên sơ đồ chính nếu sự cố không liên quan. Tuy nhiên, nếu nghi lỗi lookup, tạo **sơ đồ phụ DNS** gồm stub, forwarder, split DNS, cache và upstream có liên quan.

### 3.2. Không đoán tên thực sự được hỏi

Với search domain và `ndots`, yêu cầu `api.example.com` có thể làm resolver thử các tên ghép suffix trước khi hỏi `api.example.com.` tuyệt đối. Các client DNS cũng có thể dùng `/etc/hosts`, cache hoặc resolver nhúng.

Ví dụ trong Pod Kubernetes:

```text
nameserver 10.96.0.10
search orders.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

Tên `api.example.com` có 2 dấu chấm, nhỏ hơn `ndots:5`, nên trong một số resolver nó có thể tạo các QNAME nối suffix trước khi hỏi dạng tuyệt đối. **Đó là danh sách có thể thử**, không cam kết mọi resolver sẽ gửi toàn bộ theo cùng thứ tự.

Ghi lên sơ đồ DNS:

| Thông tin | Cần đo |
|---|---|
| Resolver của ứng dụng | `/etc/resolv.conf` trong container, NSS, custom resolver, DoH/DoT nếu có |
| QNAME/QTYPE thực | A/AAAA, tên suffix, CNAME, RCODE |
| DNS server nhận gói | Stub local, cluster DNS, DNS nội bộ/VPN, DNS upstream |
| Kết quả | IP, TTL, NXDOMAIN/SERVFAIL/timeout hoặc cache hit |
| Thời điểm | Cùng lượt sự cố, tránh lấy kết quả sau khi TTL đổi |

### 3.3. Proxy có thể thay đổi phía nào phân giải tên

Nếu client sử dụng **explicit forward proxy** cho HTTPS, client có thể:

1. Phân giải **hostname của proxy**.
2. Kết nối TCP tới proxy.
3. Gửi HTTP `CONNECT api.example.com:443`.
4. Proxy tự phân giải `api.example.com` rồi thiết lập kết nối tới origin.

Trong kiến trúc này, `ip route get 203.0.113.20` tại client **không nhất thiết liên quan đường TCP thật của ứng dụng**: client có thể chỉ gửi TCP tới **proxy IP**. Tùy cơ chế proxy, tên origin và trách nhiệm DNS có thể khác nhau.

Vì vậy phải xác định ai làm DNS cho **proxy** và ai làm DNS cho **origin**. Nếu dùng transparent proxy hoặc service mesh, kết nối có thể được chuyển hướng mà ứng dụng không chủ động khai báo forward proxy; lúc đó cần xem rules/sidecar/egress gateway.

## 4. Vẽ đường IP: host, interface, gateway và routing domain

Một kết nối bắt đầu từ **máy/namespace của process**, không nhất thiết từ laptop của người điều tra.

### 4.1. Những điểm cần có trên đường IP

```text
Process trong Pod / container / VM
           |
           v
Interface / network namespace
           |
           v
Route lookup: đích IP, source IP, table/VRF, policy
           |
           v
Next hop / default gateway / overlay tunnel
           |
           v
Các router hoặc gateway trung gian
           |
           v
Đích TCP được chọn (có thể là proxy hoặc LB)
```

Tại **mỗi ranh giới L3**, ghi nếu có bằng chứng:

- Source IP và destination IP trước khi rời interface.
- Prefix/route và next hop đã chọn.
- Interface, VRF/network namespace và trạng thái tunnel/VPN.
- Có thay đổi địa chỉ do NAT hoặc chuyển đích qua proxy không?
- Phép đo nào đã xác minh đường đó: route lookup, capture hay router log?

### 4.2. Lệnh đọc trên Linux

```bash
# Chạy từ đúng máy/namespace của ứng dụng.
ip -br -4 address
ip -4 rule show
ip -4 route show table all

# Tra đường kernel dự kiến tới đúng IP đã quan sát.
ip -4 route get 203.0.113.20

# Tra thử với source IP cụ thể khi cần.
ip -4 route get 203.0.113.20 from 10.42.5.17

# Kiểm tra IPv6 riêng nếu ứng dụng dùng AAAA.
ip -6 route get 2001:db8:20::20

# Neighbor của next hop L2, khi liên quan.
ip -4 neigh show
```

`ip route get` cho quyết định dự kiến trong **ngữ cảnh tra cứu**, không chứng minh packet đã qua firewall hoặc tới đích. Policy mark, VRF, socket bind, network namespace, ECMP và proxy có thể làm kết quả của **flow ứng dụng** khác phép tra mặc định. Hãy vẽ route được đo đúng ngữ cảnh.

### 4.3. Không nhầm gateway là điểm kết thúc kết nối

Một gateway/router thường **forward** IP packet; nó không nhất thiết kết thúc TCP/TLS. Kết nối có thể xuyên qua nhiều router mà vẫn dùng cùng TCP sequence space tới endpoint. Ngược lại, L7 proxy có thể **kết thúc một TCP connection và tạo connection mới**.

Khi vẽ, dùng ký hiệu rõ:

- **Mũi tên liền**: luồng dữ liệu đã đo/đang mô tả.
- **Mũi tên đứt**: giả thuyết hoặc đường thiết kế chưa xác minh.
- **Nhãn “TCP terminate” / “TLS terminate”**: ranh giới kết nối thật.
- **Nhãn “NAT src/dst”**: thay đổi tuple địa chỉ/cổng.
- **Nhãn “?”**: thiếu chứng cứ.

Không giả định gói TCP đi qua router R1 chỉ vì traceroute một lần hiện IP của R1: probe traceroute có thể theo nhánh ECMP khác và ICMP reply dùng đường về khác.

## 5. Firewall và NAT: vẽ cả chính sách lẫn biến đổi địa chỉ

Firewall là điểm thực thi **chính sách**, có thể chạy L3/L4 hoặc ứng dụng. NAT biến đổi source/destination IP/port và có thể đi cùng firewall.

### 5.1. Phân biệt firewall với NAT

| Cơ chế | Chức năng | Bằng chứng quan trọng |
|---|---|---|
| Stateful firewall | Cho phép/từ chối flow dựa trên IP, port, giao thức, state và policy | Accept/deny logs, session table, interface in/out, timestamp |
| Source NAT (SNAT) | Thay source IP/port ra khỏi miền mạng | Source trước/sau NAT, session mapping, địa chỉ mà server thấy |
| Destination NAT (DNAT) | Thay IP/port đích tới một endpoint khác | VIP/public address → private/backend IP theo connection |
| Application proxy | Nhận request và tạo yêu cầu/connection khác, có thể đổi headers | Request ID, frontend/upstream connection IDs, Host/SNI, HTTP status |
| TLS inspection/WAF | Phân tích/chính sách ở tầng TLS/HTTP khi có quyền truy cập phù hợp | TLS termination, certificate, policy rule, HTTP logs |

Một firewall có thể **vừa NAT vừa terminate proxy**, nhưng các vai trò cần ghi tách bạch để không nhầm nguồn lỗi.

### 5.2. Vẽ NAT trước và sau cùng một kết nối

Giả định client gửi TCP tới đích công khai:

```text
TRƯỚC NAT (phía client)
  10.42.5.17:51520 -> 203.0.113.20:443  TCP

               |
               v
         Firewall + SNAT
         Mapping #fw-req-17
               |
               v

SAU NAT (phía Internet)
  198.51.100.25:62011 -> 203.0.113.20:443  TCP

              [đường về phải khớp NAT/session mapping]
```

Backend hoặc LB sẽ thấy `198.51.100.25:62011`, không nhất thiết thấy source IP `10.42.5.17`. Nếu có DNAT từ VIP `203.0.113.20:443` sang private server `10.30.0.25:8443`, bổ sung **destination translation** tại đúng điểm.

**Không chỉ ghi “firewall mở port 443”**. Cần biết chính sách áp dụng ở hướng nào, source/destination là **trước hay sau NAT**, có trạng thái cho **đường về** không và flow có đi qua cùng một firewall stateful không.

### 5.3. Đường về bất đối xứng

```text
                     chiều đi
Client -> FW-A (tạo state/NAT) -> Backend
  ^                                  |
  |                                  |
  +--------------- FW-B <------------+
                  chiều về
```

Nếu hệ thống yêu cầu return traffic đi qua FW-A để khớp state, đường về qua FW-B có thể bị drop dù đường đi đã tới backend. Client chỉ thấy SYN lặp hoặc read timeout. Khi chẩn đoán, lấy route **từ backend tới source IP mà backend thực sự thấy**, xét NAT mapping và policy/VRF. Một lệnh traceroute từ client không tự hiển thị đầy đủ đường về.

### 5.4. Lưu ý khi dùng flow logs

Một log `ALLOW` có thể chỉ chứng minh flow **được phép theo chính sách tại điểm đó**, không chứng minh server xử lý thành công. Một log `DROP` cần xem:

- Thiết bị/hop cụ thể, direction, interface/zone.
- Source/destination tuple mà log dùng (trước hay sau NAT).
- Rule/policy ID và timestamp.
- Có packet thực sự tới thiết bị không?
- Có retransmission, session timeout hoặc state mismatch không?

Tránh đề xuất mở rộng allow rule chỉ vì thiếu log: cần tái hiện và kiểm tra đúng flow trước.

## 6. Forward proxy, reverse proxy, load balancer: ba vai trò khác nhau

### 6.1. Forward proxy: client chủ động nói chuyện với proxy

Sơ đồ cho một HTTPS request qua explicit proxy:

```text
Client 10.10.1.15                      Forward proxy 10.20.0.10
       |                                         |
       | TCP tới 10.20.0.10:3128                 |
       |---------------------------------------->|
       | CONNECT api.example.com:443             |
       |---------------------------------------->|
       |<--------------------- 200 Connection Established (nếu cho phép)
       |                                         |
       |                  Proxy DNS origin -> IP 203.0.113.20
       |                                         |
       |                              TCP tới 203.0.113.20:443
       |                                         |-------> Origin/LB
       |              TLS tới origin trong tunnel hoặc TLS terminate theo policy
```

Nếu proxy chỉ **tunnel CONNECT**, TLS tới origin có thể diễn ra xuyên qua tunnel mà proxy không giải mã. Nếu proxy làm **TLS interception**, client sẽ kết thúc TLS với thiết bị trung gian, rồi thiết bị tạo TLS khác tới origin. Đây là ranh giới bảo mật và chẩn đoán phải vẽ rõ, không mặc định mọi proxy đều giải mã TLS.

Khi có proxy, host `api.example.com` trong URL chưa chắc là **IP đích TCP của client**. Phải hỏi chính kết nối TCP đầu tiên đi tới đâu.

### 6.2. Reverse proxy: phía người dùng trỏ vào một VIP/frontend

Ví dụ:

```text
Client
  |
  | TCP/TLS tới api.example.com:443
  v
Reverse proxy / Ingress VIP 203.0.113.20
  | [TCP terminate? TLS terminate?]
  |
  | HTTP request / upstream TCP connection mới
  +-------------------------> Backend A 10.30.0.25:8080
  |
  +-------------------------> Backend B 10.30.0.26:8080
```

Sơ đồ cần ghi:

- Proxy có **terminate TLS** hay chỉ **TCP passthrough**?
- Nếu terminate TLS, có re-encrypt bằng TLS trên chặng proxy→backend không?
- Route theo hostname, HTTP Host/`:authority`, path, header hoặc mTLS identity?
- Upstream backend được chọn bằng cơ chế nào (pool, health check, sticky session, round robin, consistent hash)?
- Proxy trả lỗi gì khi upstream lỗi: 502, 503, 504, reset hay gRPC status?

HTTP 502 trên client có thể do proxy tạo khi **upstream connection lỗi**, dù client→proxy TCP/TLS đã hoàn toàn tốt.

### 6.3. Load balancer L4 so với L7

| Đặc tính | L4 load balancer | L7 reverse proxy/API gateway |
|---|---|---|
| Quyết định thường dùng | Source/dest IP, port, protocol, flow state | Host, path, header, cookie, HTTP/gRPC method |
| Kết thúc TCP/TLS | Tùy chế độ: passthrough, NAT, TCP proxy hoặc TLS offload | Thường terminate HTTP/TLS, nhưng thiết kế có biến thể |
| Header/HTTP status | Không nhất thiết thấy hoặc tạo HTTP status | Có thể tạo hoặc biến đổi HTTP status và body |
| Bằng chứng | Flow mapping, backend health, connection state | Access/error logs, upstream timings, request ID, status |
| Khi vẽ | Ghi mode L4 cụ thể, không đoán “LB luôn kết thúc TCP” | Ghi frontend/upstream connection và TLS re-encryption |

Một LB có thể là proxy TCP với **hai kết nối TCP độc lập** nhưng không đọc HTTP; một LB NAT có thể forward packet mà không tạo HTTP status. Dùng cấu hình và flow log để xác định chế độ.

## 7. TLS/HTTP/gRPC: vẽ điểm kết thúc giao thức

Sau TCP connect, HTTPS thông thường có TLS handshake, rồi HTTP request/response. Chúng ta cần phân biệt **gói ở tầng dưới** với **thông tin mà thành phần tầng trên biết**.

### 7.1. TLS termination là một cạnh quan trọng

```text
Client               API Gateway                   Backend
  |                       |                           |
  | TCP #A                |                           |
  | TLS #A ===============|                           |
  | HTTP GET ------------>|                           |
  |                       | TCP #B                    |
  |                       | TLS #B (nếu re-encrypt)   |
  |                       |==========================>|
  |                       | HTTP GET ---------------->|
  |                       |<---------- HTTP 200/503 --|
  |<--- HTTP 200/502/504 -|                           |
```

Phép đo tại client chỉ cho biết **TLS #A**; một HTTP 502 từ gateway có thể do lỗi **TLS #B**. Sơ đồ nếu chỉ vẽ “Client → Backend: HTTPS” sẽ che mất vấn đề.

Ghi với mỗi TLS đoạn:

- TLS peer/endpoint: client→gateway hay gateway→backend?
- Hostname/SNI, certificate được chọn, trust CA, mTLS nếu có.
- TLS 1.2/1.3, ALPN (HTTP/1.1, HTTP/2) theo bằng chứng.
- Thành phần nào thấy request HTTP ở dạng đã giải mã?
- Lỗi xuất hiện trước TCP, trong TLS handshake hay sau TLS?

### 7.2. Sự khác biệt giữa HTTP status và lỗi vận chuyển

| Quan sát | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| SYN không nhận SYN-ACK | TCP connect chưa hoàn tất tại điểm client | Server không hoạt động hay firewall nào chặn |
| TCP kết nối, TLS ClientHello nhưng không nhận ServerHello | TLS chưa hoàn tất ở phép thử | Chứng chỉ sai; có thể do đường, policy hoặc MTU |
| TLS hoàn tất, nhận HTTP 503 | Frontend đã trả response HTTP qua TLS | Backend có nhận request hay không |
| Nhận HTTP 504 từ gateway | Gateway timeout upstream theo logic của nó | Backend chưa thực hiện giao dịch |
| HTTP 200 + body lỗi nghiệp vụ | HTTP response thành công theo status | Kết quả nghiệp vụ thành công |
| gRPC HTTP/2 200 + `grpc-status: 14` | Có phản hồi HTTP/2, RPC nhận UNAVAILABLE | Backend trả HTTP 503; cần xem nguồn status |
| HTTP/2 headers 200 rồi stream reset | Headers đã đến nhưng stream có lỗi | Toàn response đã được nhận đủ |

Nếu client không nhận HTTP response, một số công cụ hiển thị `http_code=000` hoặc `status=0`; đó **không phải mã HTTP chuẩn**. Dùng cả exit code, lỗi transport, packet và log để phân loại.

### 7.3. gRPC cần đánh dấu trailers và streaming

gRPC truyền thống chạy trên HTTP/2. Một response có thể có HTTP `:status: 200` nhưng gRPC `grpc-status: 5` (NOT_FOUND) hoặc `14` (UNAVAILABLE) trong **trailers**. Nếu RPC streaming nhận một số message rồi bị HTTP/2 `RST_STREAM`, chưa thể coi hoàn tất chỉ vì thấy HTTP 200 headers.

Trên sơ đồ gRPC, ghi thêm:

- RPC method và deadline.
- Proxy/sidecar có terminate HTTP/2 hay chuyển gRPC-Web/JSON không?
- Final `grpc-status` tại client, trailers có nhận đủ không?
- Stream ID, GOAWAY/RST_STREAM/cancellation nếu liên quan.
- Request/trace ID được duy trì xuyên các hop thế nào?

Điều này phân biệt lỗi hạ tầng với trạng thái nghiệp vụ như NOT_FOUND hoặc FAILED_PRECONDITION.

## 8. Backend không phải điểm cuối của toàn bộ giao dịch

Sơ đồ không nên dừng ở “backend” khi triệu chứng liên quan dependency như DB, cache, message broker, identity provider hoặc API bên thứ ba.

```text
Client --> Ingress/API Gateway --> Order service
                                     |
                                     +--> PostgreSQL / DB
                                     |
                                     +--> Redis cache
                                     |
                                     +--> Inventory gRPC service
                                     |
                                     +--> Message broker (async job)
```

Có hai kiểu kết quả quan trọng:

1. **Đường đồng bộ**: request đang chờ DB/Redis/Inventory. Nếu dependency chậm, gateway có thể trả 504 trước khi backend xử lý xong.
2. **Đường bất đồng bộ**: backend trả HTTP 202 Accepted và đẩy job vào queue; chưa có bằng chứng nghiệp vụ hoàn thành. Cần sơ đồ thêm worker, broker, DB và cách theo dõi trạng thái.

### 8.1. Xác định vị trí chậm bằng các mốc

Ví dụ giả định, tổng thời gian 4.2 giây:

```text
Client DNS      0.01s
Client TCP      0.04s
Client TLS      0.08s
Gateway queue   0.15s
Backend API     4.00s
  -> DB query   3.70s
Client timeout  3.00s
```

Các số được minh họa để học cách lập luận; tùy client, những mốc đo có thể **tích lũy**, không được cộng nhầm. Nếu client timeout trước backend hoàn thành, backend có thể vẫn commit. Sơ đồ phải cho thấy **deadline** của client/gateway/backend, trạng thái request sau khi client rời đi, và quy tắc retry/idempotency.

### 8.2. Khi chỉ có log một phía

Nếu backend log có “request received”, có thể khẳng định request đã tới **một instance backend** nhưng chưa biết response đã tới client. Nếu gateway log có 502, không chứng minh backend hỏng: cần xem loại lỗi upstream và được backend gửi response hay chưa.

Tạo bảng **điểm quan sát** thay vì chỉ một đường mũi tên:

| Điểm đo | Có thể quan sát | Thiếu bằng chứng gì? |
|---|---|---|
| Client | DNS result, TCP/TLS, HTTP status/timeout | Không thấy trực tiếp backend đã commit |
| Gateway | Request ID, upstream selected, status/timing | Có thể không thấy NAT/route trước gateway |
| Backend | Request nhận, business result, dependency timing | Không biết client đã nhận response |
| Database | Query/transaction commit | Không biết HTTP response đã tới client |
| Firewall | Packet allow/drop, NAT/session | Không biết nội dung HTTPS hoặc business result |

## 9. Vẽ cả chiều về: packet path không luôn đối xứng

Lỗi phổ biến khi dựng sơ đồ là chỉ vẽ mũi tên từ client tới server. Với mạng stateful, **chiều về** đôi khi là nguyên nhân chính.

### 9.1. Hai chiều của cùng một kết nối

```text
                 Chiều đi (request)
Client 10.42.5.17 --> FW-A/SNAT --> LB --> Backend
      ^                                     |
      |                                     |
      +------------- FW-B -----------------+
                 Chiều về (response?)
```

Nếu FW-B không có state của flow tại FW-A, gói trả lời có thể bị drop. Ở client, triệu chứng có thể là TCP SYN retry, read timeout, TLS handshake timeout hoặc retransmission. Phải kiểm tra:

- Route trên backend/LB **về IP nguồn sau NAT** mà nó thấy.
- NAT/session table: mapping source/destination, timeout và thiết bị sở hữu state.
- Có ECMP, policy routing hoặc failover khiến flow hai chiều đi qua firewall khác không?
- Có proxy terminate TCP giữa hai đoạn không? Nếu có, đường về của mỗi **connection độc lập** phải được vẽ riêng.

### 9.2. Traceroute không vẽ được tất cả hop

`traceroute`/`mtr` giúp tìm **những router trả lời probe** khi TTL/Hop Limit hết. Giới hạn:

- Một hop không trả ICMP có thể hiện `*` dù chuyển tiếp traffic bình thường.
- ICMP, UDP, TCP probe có thể chịu ACL/ECMP khác traffic ứng dụng.
- Traceroute từ A→B không thể hiện đầy đủ B→A.
- Proxy/LB/overlay/MPLS có thể che các ranh giới kết nối hoặc hop.
- RTT của một hop gồm đường **ICMP reply quay về** và thời gian xử lý ICMP, không đơn thuần là latency forwarding qua hop đó.

Vì thế đặt trace trên sơ đồ ở mức **“probe observations”**, không chép mọi IP từ traceroute như đường duy nhất chắc chắn đã mang request.

## 10. Hai bản sơ đồ mẫu: expected và observed

### 10.1. Sơ đồ dự kiến cho ứng dụng không dùng forward proxy

Đây là **môi trường giả định**, không đại diện một hệ thống đang triển khai:

```mermaid
flowchart LR
    C["Pod orders<br/>10.42.5.17"] -->|DNS A/AAAA| D["Cluster DNS<br/>10.96.0.10"]
    D -.->|answer 203.0.113.20| C
    C -->|TCP 443| G["Node / Gateway"]
    G -->|forward| F["Firewall + SNAT<br/>10.42.5.17 → 198.51.100.25"]
    F -->|TCP 443| L["Ingress VIP<br/>203.0.113.20<br/>TLS terminate"]
    L -->|HTTP upstream 8080| B["Order API<br/>10.30.0.25"]
    B -->|DB query| DB["Database"]
```

**Phải đọc sơ đồ cùng những giả định:**

- Client phân giải hostname thông qua Cluster DNS.
- DNS resolver trả IP VIP; DNS **không nằm trên đường TCP tới ingress**.
- Firewall làm SNAT, còn ingress kết thúc TLS.
- Backend port 8080 được ví dụ là HTTP nội bộ; nếu triển khai thực có mTLS hoặc service mesh thì **đường này phải vẽ khác**.
- Một số node có thể trùng thiết bị vật lý; sơ đồ chỉ nhằm trình bày **vai trò logic**.

### 10.2. Sơ đồ quan sát khi lỗi xảy ra ở upstream

Giả sử phép đo cho kết quả:

```text
[OK] Pod -> DNS: A api.example.com = 203.0.113.20
[OK] Pod -> gateway: route get qua eth0/gateway được xác minh
[OK] Pod -> ingress 203.0.113.20:443: TCP handshake thành công
[OK] Pod -> ingress: TLS handshake thành công với SNI
[OK] Pod <- ingress: HTTP 502, request_id=req-demo-42
[OK] Ingress log: upstream_connect_failed tới 10.30.0.25:8080
[?]  Ingress -> backend: nguyên nhân connect failed chưa xác minh
[?]  Firewall giữa ingress và backend: chưa có log/capture
[?]  Backend: chưa biết listener/capacity tại thời điểm lỗi
```

Sơ đồ **observed**:

```text
Pod --DNS OK--> Resolver --A record--> VIP
 |
 | TCP/TLS OK
 v
Ingress / reverse proxy --TCP 8080 ERROR--> Backend
 |                 ^
 | HTTP 502        |
 +-----------------+
          |
          v
       Client

Đoạn lỗi thực tế cần thu thập:
Ingress --> firewall? --> network backend? --> listener backend?
```

**Kết luận đúng mức:** “Client đã tới ingress và nhận HTTP 502; ingress báo lỗi thiết lập upstream TCP đến backend theo log. Chưa đủ bằng chứng xác định firewall, route hay backend listener là nguyên nhân”. Không sửa DNS hoặc certificate frontend khi chưa có dấu hiệu liên quan.

### 10.3. Nếu có forward proxy: tạo một sơ đồ khác

Không cố nhét forward proxy vào sơ đồ như router mặc định. Ví dụ **client bắt đầu kết nối TCP tới proxy**:

```text
[Client]
   |
   | DNS query cho proxy.corp.example (nếu cần)
   v
[DNS resolver] --> IP proxy 10.20.0.10

[Client] --TCP:3128--> [Forward proxy 10.20.0.10]
                             |
                             | DNS api.example.com (nếu proxy tự resolve)
                             | TCP:443 tới origin/VIP
                             v
                        [Firewall / NAT]
                             |
                             v
                    [Ingress api.example.com]
                             |
                             v
                         [Backend]
```

Trong kiểu HTTPS tunnel `CONNECT`, nếu không có TLS inspection, client có thể thương lượng TLS end-to-end với origin **thông qua TCP connection tới proxy**. Nếu proxy có inspect/terminate TLS, hãy vẽ một TLS endpoint riêng tại proxy và một phiên mới tới origin.

## 11. Công cụ kiểm chứng từng cạnh sơ đồ

Mỗi lệnh dưới đây có **mục tiêu đo cụ thể**. Thay IP/hostname theo hệ thống được phép kiểm tra. Ưu tiên lệnh đọc/quan sát; không thay đổi route, firewall rule hay DNS config trong giai đoạn thu bằng chứng.

### 11.1. DNS: tên, bản ghi, resolver

```bash
# Phân giải qua NSS/resolver của host (nếu hệ thống có getent).
getent ahosts api.example.com

# Hỏi DNS tuyệt đối; xem A, AAAA và CNAME nếu có.
dig api.example.com. A
dig api.example.com. AAAA
dig api.example.com. CNAME

# Nếu systemd-resolved được dùng, xem resolver/domain theo interface.
resolvectl status

# Xem cấu hình stub resolver truyền thống.
cat /etc/resolv.conf
```

**Giới hạn:** `dig` không nhất thiết dùng cùng NSS/cache/split DNS với ứng dụng. Một trình duyệt có DoH, ứng dụng Java/Go có resolver riêng và Pod có `dnsPolicy` riêng. Nếu cần chính xác, thu QNAME và IP tại **chính process/container** đang lỗi.

### 11.2. Route/gateway: tới IP nào, đi bằng interface nào?

```bash
ip -4 route get 203.0.113.20
ip -br address
ip -4 rule show

# Quan sát các hop trả lời TCP probe đến 443 khi traceroute hỗ trợ.
traceroute -n -T -p 443 203.0.113.20
```

`traceroute` là đối chứng, không phải bằng chứng duy nhất của đường ứng dụng. Nếu kết quả route lookup khác traffic do proxy/NAT/VRF, ghi ngữ cảnh khác biệt trước khi vẽ.

### 11.3. TCP/TLS: phân biệt chặn kết nối với lỗi handshake

```bash
# TCP-only connect, chưa kiểm tra TLS/HTTP.
nc -vz -w 3 203.0.113.20 443

# Thử HTTPS đúng hostname và cố định IP của VIP.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/health

# Tra certificate/handshake với SNI và xác minh hostname.
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error < /dev/null
```

`nc` thành công chỉ cho biết TCP connect đã hoàn tất, không chứng minh TLS hợp lệ. `curl --resolve` giúp giữ SNI/HTTP Host theo URL trong phép thử dùng cùng IP, **nhưng nếu môi trường có HTTP proxy**, request có thể kết nối tới proxy; phải quan sát log `curl -v` và proxy configuration.

**Không dùng `curl -k` như biện pháp khắc phục**: tắt xác minh chứng chỉ che mất lỗi danh tính/trust. Nếu bài toán là kiểm tra TLS certificate, hãy giữ xác minh bật theo trust store phù hợp.

### 11.4. HTTP: lấy status, IP kết nối và mốc thời gian

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

# Đọc response headers và HTTP status cho một endpoint được phép.
curl -sS -D - -o /dev/null \
  -w '\nstatus=%{http_code}\n' \
  https://api.example.com/health
```

Các mốc của `curl -w` là **thời gian tích lũy từ đầu**, không cộng trực tiếp các giá trị. Khi dùng proxy/connection reuse, mốc TCP/TLS cần diễn giải riêng. `curl` mặc định có thể exit code 0 dù HTTP trả 404/500; ghi **cả công cụ exit code và HTTP status**.

### 11.5. gRPC: kiểm tra status cuối cùng thay vì chỉ HTTP 200

```bash
# Khi gRPC server hỗ trợ reflection, được phép truy cập và có TLS.
grpcurl api.example.com:443 list

# Ví dụ một RPC đọc; method/schema phải tồn tại ở hệ thống thực.
grpcurl -vv -d '{"id":"item-demo-1"}' \
  api.example.com:443 \
  inventory.v1.InventoryService/GetItem
```

Nếu server không bật reflection, cần proto/protoset phù hợp; lỗi reflection **không tự chứng minh** gRPC runtime lỗi. Ghi final `grpc-status`, request ID, deadline và trailers. Không dùng RPC tạo/sửa dữ liệu làm phép thử nếu chưa có điều kiện an toàn/idempotent.

### 11.6. Packet capture: thấy packet đi qua interface nào

```bash
# Ở đúng interface nguồn, bắt TCP đến VIP trong khoảng ngắn.
sudo tcpdump -ni eth0 -s 0 -w client-https.pcap \
  'host 203.0.113.20 and tcp port 443'

# Lưu TCP và ICMPv4; ICMP từ router trung gian có IP khác VIP.
sudo tcpdump -ni eth0 -s 0 -w client-path.pcap \
  '(host 203.0.113.20 and tcp port 443) or icmp'

# Quan sát DNS truyền thống, nếu client có gửi trên cổng 53.
sudo tcpdump -ni any -tttt -s 0 \
  '(udp port 53 or tcp port 53)'

# Lọc TCP SYN, FIN, RST khi phân tích file đã thu.
tcpdump -nn -tttt -r client-https.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'
```

Trong Wireshark, các filter hữu ích:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
dns
tls.handshake.type == 1
http.response.code >= 400
http2
```

**Lưu ý kỹ thuật:** TLS mã hóa HTTP. Không thấy HTTP status trong PCAP chưa giải mã **không chứng minh** backend không trả HTTP. Với TLS 1.3, nhiều handshake message sau ServerHello cũng đã được mã hóa. Nếu client dùng HTTP/3, phải quan sát QUIC/UDP 443 thay vì lọc chỉ TCP.

**Lưu ý an toàn:** PCAP có thể chứa tên dịch vụ, IP nội bộ hoặc dữ liệu riêng tư. Giới hạn thời gian, interface, filter và quyền truy cập; không thu tràn lan ở production. Với nhiều điểm đo, đồng bộ đồng hồ và ghi đầy đủ source/destination **trước/sau NAT**.

## 12. Cách ghi bằng chứng trực tiếp lên sơ đồ

Thay vì vẽ một đường liền tới backend dù chưa đo, hãy gắn nhãn **trạng thái từng cạnh**.

### 12.1. Bảng bằng chứng theo hop

| Cạnh | Dự kiến | Đã quan sát | Bằng chứng | Mức tin cậy |
|---|---|---|---|---|
| Client → resolver | DNS trả VIP | A record `203.0.113.20` | `getent` + query log | Cao cho lượt đo |
| Client → gateway | Qua interface `eth0` | `ip route get` chọn gateway | Route lookup | Trung bình; chưa bắt gói |
| Gateway → firewall | SNAT source | Server thấy public IP | LB log + NAT table | Cao nếu khớp tuple/time |
| Firewall → ingress | TCP 443 được phép | Có SYN/SYN-ACK/ACK | Capture hai phía | Cao |
| Ingress TLS | SNI `api.example.com` | TLS handshake OK | Curl/ingress TLS log | Cao |
| Ingress → backend | HTTP upstream tới `10.30.0.25:8080` | Ingress báo upstream timeout | Proxy error log | Trung bình; chặng rơi gói chưa rõ |
| Backend → DB | DB query hoàn thành | Chưa có log | Không có | Chưa xác minh |

Một cạnh có thể có **route hợp lệ** nhưng chưa có gói đi qua; tương tự firewall allow log có thể cho biết policy hợp lệ nhưng không khẳng định backend xử lý. Nên phân biệt:

- **Config evidence:** bảng route, rule, service discovery, timeout policy.
- **Packet evidence:** SYN, ACK, TLS records, source/destination tuple, FIN/RST.
- **Application evidence:** request ID, HTTP/gRPC status, business result.
- **Inference:** giả thuyết chưa có phép đo trực tiếp.

### 12.2. Dùng giả thuyết có thể bác bỏ

Ví dụ giả thuyết: “HTTP 504 do backend mất route về gateway”.

Cần kiểm tra gì?

1. Backend có nhận request với cùng trace ID không?
2. Backend có gửi response hoặc TCP ACK tới upstream gateway không?
3. Route từ backend tới **địa chỉ upstream mà backend thấy** là gì?
4. Firewall có drop session hoặc asymmetric route không?
5. Nếu backend trả lời bình thường nhưng gateway vẫn 504, response mất ở cạnh nào?

Nếu backend chưa từng nhận request, giả thuyết về **đường về** ở backend có thể chưa phù hợp; ưu tiên kiểm tra **chiều đi từ gateway**.

## 13. Quy trình dựng sơ đồ trong một incident thật

### Bước 1 — Chọn một yêu cầu đại diện

Chọn một request lỗi hoặc một flow cụ thể. Lưu timestamp, source host/namespace, hostname/IP, method/path (ẩn dữ liệu nhạy cảm), port, protocol, request/trace ID và mã lỗi nguyên văn. Không cố tái hiện mọi request trong toàn hệ thống trên một sơ đồ duy nhất.

### Bước 2 — Vẽ sơ đồ DNS riêng

Ghi process → stub/cache → DNS resolver/forwarder → answer. Đánh dấu nếu chưa xác nhận resolver thực, split DNS hoặc proxy có thực hiện origin DNS. Gắn **IP thực** mà ứng dụng hoặc proxy cuối cùng chọn.

### Bước 3 — Vẽ hop IP đầu tiên

Từ đúng nguồn, vẽ interface, route/VRF và gateway. Nếu client đi đến **forward proxy**, đích IP đầu tiên là proxy, không phải origin. Nếu đi trực tiếp tới VIP, vẽ route tới VIP.

### Bước 4 — Ghi các ranh giới policy, NAT và termination

Với firewall, ghi tuple trước/sau NAT, rule/session ID và hướng. Với LB/proxy, ghi connection #A/#B, nơi terminate TCP/TLS, upstream IP/port và protocol. Không đánh đồng một mũi tên logic HTTP với một kết nối TCP duy nhất.

### Bước 5 — Vẽ backend/dependency chỉ khi liên quan

Từ proxy/ingress tới backend và từ backend tới DB/cache/queue, gắn HTTP/gRPC method, deadline, timeout và request ID khi có. Nếu ứng dụng trả 202 rồi chạy async, phải ghi **đường queue/worker** riêng.

### Bước 6 — Vẽ chiều trả lời

Với mỗi connection, xác định route chiều về, source/destination sau NAT và có stateful firewall nào yêu cầu đường đối xứng. Nếu đường về chưa đo, ghi rõ **unknown**.

### Bước 7 — Gắn dữ kiện thu được

Đính kèm command/output đã che dữ liệu, packet timestamps, log IDs và nguồn. Đánh dấu các cạnh:

- `PASS`: có bằng chứng phù hợp với chính phép thử.
- `FAIL`: có bằng chứng thất bại ở lớp/điểm đang đo.
- `UNKNOWN`: chưa có đủ dữ liệu.
- `EXPECTED ONLY`: thiết kế nói phải đi qua nhưng chưa đo được.

Không dùng PASS cho “đã cấu hình đúng” nếu chưa thấy lưu lượng thực.

### Bước 8 — Chọn phép thử tiếp theo ít gây tác động nhất

Lựa chọn cần **phân biệt hai giả thuyết**. Ví dụ:

- DNS trả IP sai hay route sai? Cố định IP và giữ hostname/SNI trong phép thử `curl --resolve`.
- TCP connect được nhưng TLS fail? Xem SYN/ACK rồi ClientHello/ServerHello và TLS endpoint log.
- Client nhận 502? Xem upstream error log và TCP giữa proxy→backend.
- Backend nhận request nhưng client timeout? Capture đường về, check deadline/NAT và log response.
- Chỉ một Pod lỗi? So route/DNS/proxy ở Pod và Pod đối chứng, không lấy cấu hình node đại diện.

### Bước 9 — Cập nhật sơ đồ sau mỗi phép đo

Nếu một giả thuyết bị bác bỏ, thay mũi tên đứt hoặc ghi **“not observed”**, không giữ sơ đồ cũ như sự thật. Sau xử lý, lặp cùng phép thử; đối chiếu expected/observed, TCP/TLS/HTTP/gRPC outcome và tác động nghiệp vụ.

## 14. Sáu tình huống thực hành

### Tình huống A — Laptop truy cập API được, Pod Kubernetes không được

**Triệu chứng:** `curl https://api.example.com/health` từ laptop thành công. Trong Pod `orders`, DNS trả cùng IP nhưng TCP connect timeout.

**Hai đường phải vẽ:**

```text
Laptop: 192.0.2.10 -> GW văn phòng -> FW egress -> VIP 203.0.113.20

Pod:    10.42.5.17 -> Pod netns -> Node CNI/overlay -> Node GW/NAT?
                      -> Egress FW/Policy? -> VIP 203.0.113.20
```

**Quy trình:**

1. Xác minh DNS từ **Pod** và laptop trả cùng IP A/AAAA tại thời điểm thử.
2. Trong Pod đọc route, policy, DNS/proxy config; trong node xem đường egress với quyền phù hợp.
3. Thử TCP đến cùng IP/cổng 443; ghi SYN/RST/timeout.
4. Thu capture tại Pod/node hoặc egress gateway khi được phép; phân biệt mất ở Pod policy, CNI, NAT, firewall hay ngoài cluster.
5. Ghi source IP sau SNAT mà LB thấy, vì IP Pod có thể không được định tuyến ngoài cluster.
6. Chỉ khi TCP tốt mới điều tra TLS/HTTP.

**Bài học:** laptop và Pod là **hai nguồn mạng khác nhau**. Không kết luận “DNS hỏng” nếu DNS đúng mà TCP SYN không có đường tới đích. Đừng vẽ Pod → Internet trực tiếp nếu CNI và egress NAT chưa xác minh.

### Tình huống B — HTTPS client thành công nhưng gateway trả 502

**Triệu chứng:** Client nhận HTTP 502, TLS handshake tới `api.example.com` tốt. Proxy log: `upstream_connect_failed 10.30.0.25:8080`.

**Sơ đồ chẩn đoán:**

```text
Client == TCP/TLS OK ==> Ingress --TCP 8080 ?--> Backend
   ^                       |
   |<---- HTTP 502 ---------+
```

**Phép kiểm tra:** đọc route từ ingress tới backend IP, listener/backend health, policy firewall/NetworkPolicy trên đoạn upstream và capture đồng bộ. Nếu ingress không gửi được SYN, xem route/host; nếu backend có SYN và gửi RST, xem listener/policy reject; nếu ingress thấy SYN retransmit, cần chia đường để tìm điểm drop.

**Kết luận đúng mức:** “Lỗi nằm ở upstream connection theo log ingress; chưa xác định nguyên nhân tại backend hay firewall”. Client→ingress TLS **không phải vấn đề đang được chứng minh**.

### Tình huống C — Chỉ lỗi khi bật VPN: sai DNS hay sai route?

**Triệu chứng:** Khi bật VPN, `api.corp.example` phân giải thành IP `10.50.20.15`; khi tắt VPN, tên trả IP khác hoặc không có. Một số ứng dụng lỗi TLS/HTTP.

**Bản vẽ cần có hai nhánh:**

```text
VPN OFF:
Client -> Resolver ngoài -> A: 203.0.113.20 -> GW Internet -> VIP ngoài

VPN ON:
Client -> Split DNS nội bộ -> A: 10.50.20.15 -> VPN tunnel -> FW nội bộ -> VIP trong
```

**Điều tra:** so QNAME/answer, DNS server theo link, IP đích được ứng dụng dùng, route cho mỗi IP, TLS SNI/cert và policy firewall. Nếu hostname trả IP nội bộ có chủ đích, đường đi khác nhau có thể là thiết kế; lỗi có thể do route VPN hoặc cert nội bộ chứ không phải “DNS sai”.

**Bài học:** DNS thay **đích cần đến**, route quyết định **đường đến đích đó**; phải vẽ và kiểm tra riêng, không đổi cả DNS lẫn VPN route cùng lúc.

### Tình huống D — Firewall allow nhưng backend không nhận request

**Triệu chứng:** Firewall log có `ALLOW TCP 443` cho source công khai, client vẫn timeout, backend không có request log.

**Giả thuyết:** Firewall cho qua SYN, nhưng kết nối chưa hoàn tất; NAT mapping sai, return path không qua firewall, TLS chưa đến ingress hoặc log backend không ghi handshake.

**Kiểm tra:**

1. Xác nhận policy ALLOW áp dụng đúng 5-tuple/timestamp và địa chỉ trước/sau NAT.
2. Capture trước và sau firewall; SYN/SYN-ACK/ACK có hiện tại cả hai điểm không?
3. Nếu TCP đến ingress tốt, kiểm tra TLS ClientHello/ServerHello và proxy request log.
4. Nếu proxy không tạo upstream request, backend không có log là điều dễ hiểu.
5. Nếu upstream request đã gửi, xem backend listener/route/firewall và thời gian.

**Kết luận:** “Firewall ALLOW” không đồng nghĩa API end-to-end thành công. Sơ đồ phải chỉ rõ đến **cạnh nào** có bằng chứng.

### Tình huống E — Backend commit thành công nhưng client nhận 504

**Triệu chứng:** Gateway trả 504 sau 3 giây; backend báo transaction đã commit ở giây thứ tư.

**Sơ đồ thời gian:**

```text
Client --------> Gateway ------------> Order Service --------> Database
   |               |                       |                     |
   |               | upstream request      | BEGIN, COMMIT       |
   |               |<--- chưa response ----|                     |
   |<--- HTTP 504 --| timeout 3s           |----- COMMIT 4s ---->|
```

**Bài học:** Có bằng chứng **gateway timeout** và **backend đã commit**, không có bằng chứng request chưa được thực thi. Đừng retry tạo đơn hàng vô điều kiện. Cần request/transaction ID, idempotency key, deadline từng hop và log kết quả. Sơ đồ phải mở rộng tới DB/queue khi đánh giá nghiệp vụ.

### Tình huống F — Explicit proxy khiến đo sai đích

**Triệu chứng:** Browser/ứng dụng qua corporate proxy không truy cập `api.example.com` được; kỹ thuật viên chạy `ip route get 203.0.113.20` và thấy route tốt, kết luận mạng không lỗi.

**Sơ đồ đúng hơn:**

```text
Browser --> TCP 10.20.0.10:3128 (Proxy) --> CONNECT api.example.com:443
                                             |
                                             v
                                       Proxy DNS/egress
                                             |
                                             v
                                      203.0.113.20:443
```

**Phép kiểm tra:** xác định client có dùng proxy không, proxy URL/IP, chính sách `CONNECT`, log `407 Proxy Authentication Required` hoặc `403`, proxy origin DNS, kết nối proxy→VIP và khả năng TLS handshake. Đường route từ browser tới `203.0.113.20` có thể **không liên quan** nếu browser chỉ mở TCP tới `10.20.0.10`.

**Bài học:** xác định **người thực hiện kết nối đến đích** trước khi chọn nơi đo và chạy lệnh.

## 15. Các sai lầm phải tránh

- **Đặt DNS server vào chuỗi TCP/HTTPS như một router bắt buộc:** DNS query và data path là hai luồng khác nhau.
- **Chỉ vẽ một hostname, không ghi IP thực của lượt lỗi:** DNS/CDN/A/AAAA có thể khiến các phép thử đi tới endpoint khác nhau.
- **Lấy route trên host thay cho container/Pod/VRF:** nguồn và routing domain có thể khác.
- **Mặc định mọi ứng dụng kết nối trực tiếp tới origin:** forward proxy, sidecar hoặc HTTP CONNECT thay đổi endpoint TCP.
- **Coi gateway, firewall, NAT, LB và proxy là một loại thiết bị:** các vai trò và bằng chứng khác nhau.
- **Không ghi trước–sau NAT:** backend nhìn thấy địa chỉ khác client thực, khiến log và route chiều về bị phân tích sai.
- **Không phân biệt TLS termination frontend với upstream TLS:** HTTP 502 vẫn có thể xảy ra dù TLS client→gateway tốt.
- **Tin rằng một HTTP 200 chứng minh nghiệp vụ thành công:** API có thể có domain error hoặc response stream bị cắt.
- **Coi gRPC HTTP/2 200 là grpc-status OK:** final gRPC status và trailers mới là thông tin cần đọc.
- **Không vẽ chiều về:** NAT state và asymmetric route có thể làm mất SYN-ACK hoặc response.
- **Chép toàn bộ traceroute thành tuyến chắc chắn:** ICMP rate limiting, ECMP, tunnel và đường ICMP trả lời gây sai lệch.
- **Coi “no backend log” là “request không đến mạng backend”:** log có thể bắt đầu sau TLS/proxy hoặc bị bỏ sót; cần capture và gateway log.
- **Coi firewall ALLOW là kết nối ứng dụng OK:** allow rule không bảo đảm TCP/TLS/HTTP thành công.
- **Tin một lần kiểm tra sau khi dịch vụ phục hồi phản ánh đường lúc lỗi:** phải ghép timestamp với route changes, DNS TTL và log.
- **Chỉnh đồng thời DNS, route, firewall và timeout:** làm mất khả năng kiểm định nguyên nhân và tăng rủi ro tác động ngoài phạm vi.
- **Chia sẻ PCAP/log chưa che dữ liệu:** có thể lộ IP nội bộ, credential, token, cookie và payload.

## 16. Mẫu hồ sơ/sơ đồ bàn giao sự cố

Ví dụ điền theo một incident giả định:

```text
INCIDENT ID       : INC-DEMO-042
Mốc thời gian     : 2026-12-08 09:00–09:15 ICT (UTC+07:00)
Triệu chứng       : 7/20 GET /health từ Pod orders timeout; host đối chứng OK
Mức ảnh hưởng     : Một namespace/nhóm Pod; chưa xác minh toàn cluster
Nguồn thật        : Pod orders-api, IP 10.42.5.17, namespace orders
Tên đích          : api.example.com
IP được chọn      : 203.0.113.20:443, IPv4
DNS route         : Pod -> CoreDNS 10.96.0.10 -> answer A 203.0.113.20
Proxy/VPN         : Chưa thấy explicit proxy; sidecar presence cần xác minh
Route ở Pod       : default qua eth0/CNI; tiếp theo gateway node
Firewall/NAT      : Dự kiến có SNAT ra 198.51.100.25; chưa có mapping log
TLS endpoint      : Ingress VIP 203.0.113.20:443
Backend kỳ vọng   : Order API 10.30.0.25:8080
HTTP/gRPC         : HTTPS HTTP/2, GET /health
Request ID        : req-demo-42
Đã quan sát       : DNS A đúng; TCP/TLS client -> ingress OK;
                    client nhận HTTP 502; ingress báo upstream connect failed
Còn thiếu         : Capture ingress -> backend; route backend; NAT/session log
Giả thuyết        : Upstream connection lỗi, không phải frontend DNS/TLS
Phép thử kế tiếp  : Tra upstream route/listener và capture 2 phía cho cùng flow
Chưa thực hiện    : Không thay cấu hình DNS, firewall hoặc route
Sau xử lý         : Lặp cùng IP/SNI/port; kiểm tra HTTP status,
                    upstream logs, request ID và error rate
```

### 16.1. Mẫu sơ đồ văn bản gọn khi gửi ticket

```text
DNS:
Client -> [resolver: x.x.x.x] -> [QNAME + QTYPE] -> [answer: y.y.y.y]

DATA:
[Client source IP:port]
   -> [Interface + Gateway / VRF]
   -> [Firewall policy + NAT mapping]
   -> [Proxy/LB IP:port; TCP/TLS terminate?]
   -> [Backend IP:port; HTTP/gRPC request ID]
   -> [DB/cache/queue nếu liên quan]

RETURN:
[Backend / Proxy] -> [route về source sau NAT] -> [stateful FW/NAT] -> Client

EVIDENCE:
[OK/FAIL/UNKNOWN] từng chặng + timestamp + command/log/capture
```

## 17. Bài tập tự kiểm tra

### Bài tập 1 — DNS có nằm trên đường HTTPS không?

Sơ đồ của đồng nghiệp: `Client → DNS Server → Firewall → API Server`. Có gì thiếu chính xác?

**Đáp án:** Nếu DNS server chỉ cung cấp phân giải tên, nó không phải router bắt buộc của TCP/HTTPS. Nên vẽ **nhánh DNS riêng** (client → resolver → IP answer) và **nhánh dữ liệu riêng** (client → gateway → firewall/NAT → API endpoint). Nếu có proxy đặc biệt, cần ghi rõ vai trò đó.

### Bài tập 2 — Chọn đúng đích khi dùng forward proxy

Ứng dụng HTTP client có `HTTPS_PROXY=http://proxy.corp.example:3128`. Host API là `api.example.com`. Để điều tra TCP connect đầu tiên, bạn nên kiểm tra route tới đâu?

**Đáp án:** Route tới **IP của proxy** mà HTTP client thực sự dùng, cùng TCP port 3128, rồi mới điều tra proxy→origin. Không mặc định route client→origin quyết định khả năng kết nối khi dùng explicit proxy.

### Bài tập 3 — NAT làm đổi source IP

Client `10.42.5.17:51520` qua SNAT trở thành `198.51.100.25:62011` khi đến server. Server cần route trả về địa chỉ nào?

**Đáp án:** Server/next hop phía server thường trả về **IP nguồn nó quan sát**: `198.51.100.25`. Thiết bị SNAT phải có mapping/state để chuyển phản hồi về `10.42.5.17:51520`. Cần vẽ cả hai tuple và các trường hợp proxy tách connection.

### Bài tập 4 — HTTP 502 ở frontend

Client nhận HTTP 502 từ ingress và hoàn tất TLS trước đó. Cần kiểm tra chặng nào?

**Đáp án:** Client→ingress TCP/TLS đã vận hành đủ để client nhận HTTP 502. Ưu tiên ingress upstream error log, connection ingress→backend, backend listener, firewall/NAT/route trên đoạn đó. Không bỏ qua DNS/frontend hoàn toàn nếu có nhiều đích, nhưng chưa có bằng chứng đó là nguyên nhân.

### Bài tập 5 — Cùng hostname nhưng IP khác

Hai lần chạy `traceroute api.example.com` có đường đi khác nhau. Có thể kết luận routing thay đổi không?

**Đáp án:** Chưa. Phải ghi **IP đích thực** và IPv4/IPv6 ở mỗi lần; DNS/CDN có thể trả IP khác. Sau đó cố định cùng IP, nguồn, phương pháp probe/port, timestamp và đối chiếu route/log mới đánh giá routing.

### Bài tập 6 — Gateway timeout, backend commit

Gateway trả 504 sau 3 giây, backend ghi COMMIT tại giây thứ tư. Client được phép retry POST không điều kiện không?

**Đáp án:** Không. Timeout phía client/gateway không chứng minh backend chưa xử lý. Cần idempotency key, transaction ID, chống xử lý trùng và xác minh kết quả nghiệp vụ. Sơ đồ phải vẽ tới DB và deadline mỗi hop.

### Bài tập 7 — Firewall cho phép nhưng TLS vẫn timeout

Firewall log ghi ALLOW TCP 443. Client gửi ClientHello nhưng không nhận ServerHello. Có thể coi firewall không liên quan và kết luận certificate sai ngay không?

**Đáp án:** Không. ALLOW chỉ là bằng chứng tại một điểm; cần packet capture phía client và TLS endpoint, kiểm tra retransmission, MTU/PMTUD, inspection và đường về. Chứng chỉ có thể còn chưa được client nhận; chưa đủ căn cứ xác định lỗi certificate.

### Bài tập 8 — gRPC 200 nhưng không thành công

Proxy log có HTTP/2 `:status 200`; client gRPC nhận `grpc-status: 14`. Kết luận thế nào?

**Đáp án:** Có HTTP/2 response nhưng RPC nhận **UNAVAILABLE**. Cần tra gRPC trailers/transport error, proxy/sidecar, upstream backend health và request/trace ID. Không xem HTTP 200 là kết quả RPC thành công.

### Bài tập 9 — Cạnh nào đã được xác minh?

Bạn có:

```text
ip route get -> gateway hợp lệ
curl -> Connected to ingress; TLS OK; HTTP 504
ingress log -> upstream response timeout
backend log -> request received
DB log -> không có dữ liệu
```

Hãy phân loại từng cạnh thành PASS, FAIL hoặc UNKNOWN.

**Đáp án gợi ý:** DNS/IP đích cần thêm bằng chứng nếu chưa ghi; host route mới được **cấu hình/lookup**, không chứng minh hết đường; client→ingress TCP/TLS PASS; HTTP đã nhận 504 do ingress; ingress→backend có bằng chứng backend nhận request nhưng **response không tới đúng hạn**; backend→DB UNKNOWN. Điều tra backend/dependency timing, chiều về và timeout budget, không kết luận DB đã lỗi.

---

**Ghi nhớ:** Muốn vẽ sơ đồ đường đi hữu ích cho troubleshooting, hãy hỏi: **“Ai phân giải tên? Ai mở TCP tới IP nào? Gateway/route chọn nhánh nào? Firewall/NAT thay đổi tuple ra sao? Proxy nào kết thúc TCP/TLS và mở upstream connection mới? Backend có nhận request, gửi response và hoàn tất nghiệp vụ không? Đường về đi qua đâu?”**. Ghi **đường dự kiến, đường quan sát, điểm chưa biết và bằng chứng tại từng chặng**. Chỉ khi sơ đồ trả lời được các câu hỏi đó, việc chẩn đoán mới có cơ sở để thử nghiệm và khắc phục mà không phải thay cấu hình theo phỏng đoán.

