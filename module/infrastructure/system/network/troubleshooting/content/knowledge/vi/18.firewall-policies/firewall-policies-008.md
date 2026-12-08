# Đối chiếu nhật ký chặn với bắt gói tại các điểm trước sau

## Mục tiêu bài học

Trong chương **Firewall và chính sách** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này rèn một kỹ năng quan trọng: **đối chiếu quyết định ALLOW/DROP/REJECT trong log với đường đi thực tế của gói tin trước và sau thiết bị kiểm soát**. Khi một ứng dụng không kết nối được, dòng “firewall blocked” có thể là bằng chứng hữu ích, nhưng cũng có thể là sự kiện từ flow khác, ở thời điểm khác hoặc ở một lớp chính sách không liên quan trực tiếp. Tương tự, **không thấy log chặn không có nghĩa không có gói bị chặn**.

Sau bài học, bạn có thể:

- Lập sơ đồ các điểm đo **trước firewall, sau firewall, phía server và chiều phản hồi**, ghi rõ interface, zone, nguồn và địa chỉ/cổng trước–sau NAT.
- Ghép log chặn với **5-tuple**, direction, thời điểm, policy/rule ID, action, session/connection ID và dấu vết packet capture.
- Phân biệt **DROP âm thầm**, **REJECT bằng TCP RST/ICMP**, **ALLOW nhưng lỗi ở chặng sau** và **HTTP/WAF 403**, tránh đánh đồng các tầng.
- Dùng `tcpdump`, Wireshark, `tshark`, `ss`, `ip route`, `nft`, `iptables` và `conntrack` theo hướng **quan sát, không sửa policy**.
- Nhận biết giới hạn của firewall logs, counters, packet capture, conntrack state, hardware offload, eBPF, cloud flow logs và log lấy mẫu.
- Khoanh vùng vị trí mất gói bằng **hai hay nhiều điểm bắt đồng bộ**, xác định giả thuyết và làm phép thử tối thiểu có kiểm soát.
- Viết báo cáo kết luận dựa trên bằng chứng, phân biệt kết luận đã xác minh với nguyên nhân vẫn chưa rõ.

> **Nguyên tắc:** Một log `DROP` cho biết **một quyết định hoặc sự kiện tại một điểm quan sát**. Một PCAP cho biết **gói hiện diện tại một điểm quan sát**. Muốn nói chính xác “firewall này đã làm mất request đó”, phải chứng minh **log, gói, interface, tuple và thời điểm thuộc cùng flow**, đồng thời loại trừ khả năng sai điểm bắt hoặc thay đổi địa chỉ.

## 1. Vì sao phải đối chiếu log với packet capture?

Tình huống mẫu: client `10.10.1.15` gọi `https://api.example.com/health`, DNS trả `203.0.113.80`, nhưng `curl` báo TCP connection timeout. Nhóm bảo mật thấy hàng trăm bản ghi DENY TCP/443 trong cùng thời gian. Liệu đã xác định được nguyên nhân chưa?

**Chưa.** Các bản ghi DENY có thể áp dụng cho source khác, destination khác, IP trước/sau NAT khác, cổng nguồn khác, flow khác hoặc một firewall không nằm trên đường thực. Ngược lại, một log ALLOW có thể chỉ xác nhận gói qua một rule, nhưng gói vẫn bị chặn ở interface kế tiếp hoặc chiều về.

Để kết luận, cần tối thiểu:

1. Xác định **flow thật** của request lỗi từ đúng tiến trình/network namespace.
2. Xác định địa chỉ/cổng và thời gian thực tế ở **mỗi cạnh**.
3. Biết firewall xử lý traffic ở **interface/zone/hook nào**.
4. Thu gói ở **trước và sau** ranh giới nghi ngờ.
5. Ghép với log quyết định và counter/session đúng cùng flow.
6. Theo dõi **reply** thay vì chỉ chiều request.
7. Xác nhận TCP, TLS, HTTP/gRPC hoặc nghiệp vụ đã đi đến giai đoạn nào.

### 1.1. Phân biệt bốn loại bằng chứng

| Loại | Chứng minh điều gì? | Không tự chứng minh điều gì? |
|---|---|---|
| **Packet capture tại interface** | Gói khớp filter đã được thấy ở điểm bắt và thời điểm đo | Gói đã qua tất cả policy hoặc được ứng dụng xử lý |
| **Firewall action log** | Hệ thống ghi một hành động/policy decision theo ngữ cảnh của nó | Client đã nhận phản hồi, hoặc log thuộc chính request đang điều tra |
| **Counter/rule hits** | Rule/hook đã đếm các packet phù hợp ở một khoảng hoặc tới lúc đọc | Packet cụ thể nào gây tăng nếu có nhiều flow đồng thời |
| **Client/proxy/backend log** | Kết quả hoặc lỗi ở tầng ứng dụng/protocol tại endpoint đó | Packet đã đi qua chính xác router/firewall nào |

Một kết luận mạnh thường dùng **ít nhất hai nguồn độc lập**; ví dụ PCAP ingress ghi SYN, PCAP egress không ghi SYN, đồng thời firewall log có DENY cùng tuple, rule và timestamp.

### 1.2. Các tên “lỗi mạng” phải phân loại lại

```text
A. DNS lookup failed         -> chưa có IP đích hợp lệ trong phép thử
B. TCP SYN timeout           -> chưa hoàn tất TCP connect
C. TCP RST sau SYN           -> có một thiết bị/peer chủ động reset
D. TLS handshake failed      -> TCP đã kết nối, TLS chưa hoàn tất
E. HTTP 403                  -> đã có HTTP response; có thể WAF/app/gateway
F. HTTP 502/504              -> đã có response từ gateway; xem upstream
G. gRPC UNAVAILABLE          -> xem gRPC transport/status, không suy ra HTTP 503
```

Nếu client **nhận HTTP 403**, kết nối tới HTTP endpoint đã hoạt động đủ để đọc response; không thể cùng lúc kết luận “TCP SYN bị firewall này drop hoàn toàn” cho chính connection đó nếu không có dữ kiện về những attempt khác.

## 2. Vẽ đúng hai phía của firewall và cả đường về

Không vẽ một mũi tên đơn giản “Client → Firewall → Server” nếu chưa biết NAT, interface và proxy. Một sơ đồ troubleshooting có **các điểm bắt được định danh**.

### 2.1. Mô hình cơ bản không NAT

```text
  Client A                Firewall                 Server B
  10.10.1.15                                       203.0.113.80
      |                     |                           |
      | SYN ---------------->|                           |
      |       P1: ingress    |                           |
      |                      |---- SYN ----------------->|
      |                      |    P2: egress     P3: receive
      |                      |                           |
      |                      |<--- SYN,ACK -------------|
      |                      |    P4: reply ingress      |
      |<----- SYN,ACK -------|                           |
      | P5: reply receive    | P5-before: reply egress   |
```

Đặt tên chuẩn cho các điểm:

- **P0:** client egress.
- **P1:** firewall ingress ở phía client.
- **P2:** firewall egress ở phía server.
- **P3:** server ingress.
- **P4:** firewall ingress trên **chiều trả lời**.
- **P5:** client ingress sau khi firewall gửi về.

Ở phần sau, P1/P2 và P4/P5 chỉ là nhãn logic; trên firewall thực **ingress/egress có thể là những interface vật lý khác**, và việc packet capture xảy ra trước/sau các hook lọc còn tùy nền tảng.

### 2.2. Cần chứng minh điều gì ở từng cặp điểm?

| So sánh | Nếu điểm trước thấy gói, điểm sau không thấy | Những khả năng cần phân biệt |
|---|---|---|
| P0 → P1 | Gói rời client nhưng chưa thấy ở firewall | Route/next hop, L2, interface sai, tunnel/NAT, capture filter |
| P1 → P2 | Firewall thấy ingress nhưng không thấy egress | Policy drop, NAT/forwarding, route lỗi, local delivery, offload, capture sai |
| P2 → P3 | Gói rời firewall nhưng server không thấy | Chặng mạng sau firewall, LB, NAT, backend host firewall, điểm đo |
| P3 → P4 | Server gửi reply nhưng firewall không thấy | Return route bất đối xứng, firewall khác, đường về, filter |
| P4 → P5 | Firewall nhận reply nhưng client không thấy | State/NAT mapping, reverse translation, policy reply, route/neighbor |

**Thiếu gói ở điểm sau chưa tự động bằng DROP.** Một interface hoặc BPF filter sai, đích NAT đã đổi, hoặc luồng đi qua path khác đều có thể tạo hiện tượng đó. Cần log/counter/route để nâng độ chắc chắn.

### 2.3. Sơ đồ minh họa có NAT

Giả sử firewall thực hiện SNAT:

```text
PHÍA TRONG                    FIREWALL / SNAT                  PHÍA NGOÀI
P1 ingress                    mapping flow #demo-17          P2 egress
10.10.1.15:51500                                        198.51.100.25:62011
    -> 203.0.113.80:443                 ->                  -> 203.0.113.80:443

CHIỀU PHẢN HỒI:
203.0.113.80:443 -> 198.51.100.25:62011
                   (reply trước reverse NAT)
           -> 203.0.113.80:443 -> 10.10.1.15:51500
                   (reply sau reverse NAT)
```

Hai capture của **cùng flow** có thể có địa chỉ source/port khác nhau. Không so sánh literal tuple một cách máy móc. Cần NAT mapping/session ID, TCP sequence/ACK, timestamp và địa chỉ/port từng phía.

**Lưu ý:** Với tcpdump trên Linux, gói được nhìn tại các hook/interface tùy packet path, không có một bảo đảm chung rằng “capture interface inside luôn trước mọi NAT” và “outside luôn sau mọi NAT”. Phải xác nhận vị trí bắt và datapath thực tế (netfilter, tc, eBPF, NIC offload).

## 3. Xác định flow trước khi tìm log

### 3.1. Flow identity

Với TCP/UDP, dùng **5-tuple**:

```text
Protocol : TCP
Source   : 10.10.1.15:51500
Dest     : 203.0.113.80:443
Time     : 2026-12-08 09:10:07.351 +07:00  (minh họa)
Direction: client -> public VIP
```

Với ICMP, cần type/code và các trường định danh thích hợp; **không áp dụng máy móc source port/destination port** như TCP. Với NAT, bổ sung pre/post NAT tuple, firewall zone và translated port. Với một proxy terminate TCP, có **hai TCP flows** khác nhau, không chỉ một flow được NAT.

### 3.2. Vì sao cùng TCP/443 vẫn chưa đủ?

Có thể hàng nghìn clients dùng `203.0.113.80:443` cùng lúc. Một firewall event:

```text
action=DENY proto=tcp src=10.10.2.20:53011 dst=203.0.113.80:443
```

**Không liên quan trực tiếp** tới flow `10.10.1.15:51500`, dù cùng port đích. Tương tự, khi client thử lại, source port thường đổi; cần phân biệt **attempt #1 và attempt #2**.

Một socket có thể được tái sử dụng; một request HTTP mới không nhất thiết có SYN mới. Với HTTP/2, nhiều streams có thể chạy trên một TCP connection. Vì vậy không thể dùng “một request = một kết nối TCP” để ghép log khi ứng dụng có connection pool.

### 3.3. Đồng bộ timestamp và múi giờ

Cần ghi:

- Timestamp từ client, firewall, LB/proxy và backend với **timezone/UTC offset**.
- Clock sync status (NTP hoặc nguồn đồng bộ tương đương).
- Precision: microsecond/millisecond, độ trễ của log exporter, batching/sampling.
- Event time khác **ingest time** trong log platform.

Một bản ghi hiển thị 09:10:07 UTC có thể bị nhầm với 09:10:07 ICT nếu không quy đổi; lệch bảy giờ khiến người điều tra tìm sai rule. Với hệ thống log tập trung, dùng **event timestamp**, không mặc định giờ tải log lên là giờ drop thật.

### 3.4. Thông tin bắt buộc khi match

| Nhóm | Cần thu |
|---|---|
| Định danh kết nối | Protocol, source/destination IP và port, family IPv4/IPv6 |
| Translation | Pre-NAT tuple, post-NAT tuple, NAT rule/session ID |
| Context | Interface, ingress/egress zone, VRF, tenant/network namespace |
| Policy | Rule/policy ID, action, match conditions, counters |
| Trạng thái | Conntrack/session state, session owner, timeout |
| Thời gian | Timestamp đủ chính xác, timezone, capture window |
| Ứng dụng | Request ID, HTTP/gRPC method, outcome/attempt nếu có |

## 4. Hiểu ý nghĩa ALLOW, DROP, DENY và REJECT

Các firewall vendor dùng tên action khác nhau. Không có ánh xạ tuyệt đối “DENY luôn là TCP RST” hoặc “BLOCK luôn silent drop”; đọc policy và log definitions của nền tảng đang vận hành.

### 4.1. DROP — chặn không tạo phản hồi tại điểm xử lý

Trong trường hợp firewall quyết định **DROP** và không sinh reject packet, client TCP thường có biểu hiện:

```text
Client                            Firewall
  | ---- SYN ---------------------> | X (DROP)
  | ---- SYN retransmission ------> | X
  | ---- SYN retransmission ------> | X
  | .... connect timeout .......... |
```

Nhưng **SYN retransmission không đủ để khẳng định firewall drop**: server down, route sai, đường về rơi SYN-ACK, ARP/NDP, thiết bị LB khác hoặc capture sai cũng có thể tạo cùng triệu chứng.

### 4.2. REJECT — chặn và có thể thông báo lỗi

Khi policy REJECT, thiết bị có thể gửi:

- **TCP RST** cho TCP theo khả năng/cấu hình.
- **ICMP Destination Unreachable** với type/code phù hợp.
- Thông điệp reject đặc thù của nền tảng.

```text
Client                             Firewall
  | ---- TCP SYN --------------------> |
  | <------------------------ RST ---- |   (một cách triển khai)
  |  connect refused / reset          |
```

TCP RST nhận tại client **chưa chứng minh** firewall tạo nó: một service không listen trên port, proxy hoặc OS backend cũng có thể trả RST. Hãy xem capture trước/sau firewall, log reject cùng flow và packet ở endpoint.

### 4.3. ALLOW — được cho phép ở một điểm, chưa xong đường đi

Log:

```text
action=ALLOW src=10.10.1.15:51500 dst=203.0.113.80:443
```

chỉ nói về event/phạm vi của logging mechanism. Packet có thể:

- Vẫn không có route ra interface dự kiến.
- Bị chặn bởi **rule hoặc hook khác** ở cùng host, hoặc firewall kế tiếp.
- Bị drop ở chiều về do conntrack/session thiếu state.
- Được chuyển tiếp nhưng backend không listen, TLS lỗi hoặc ứng dụng HTTP 500.
- Qua NAT/proxy rồi thay đổi địa chỉ hoặc đích.

Do đó, “ALLOW” và “HTTPS thành công” là hai kết luận khác nhau. Đối chứng bằng **egress PCAP, reply capture và application logs**.

### 4.4. HTTP 403 khác firewall DROP ở tầng mạng

WAF/API gateway có thể **chủ động trả HTTP 403**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"request blocked by policy","rule":"waf-demo-17"}
```

Đây là **một HTTP response hợp lệ**; TCP và TLS tới thành phần phát HTTP 403 đã hoạt động đủ để client đọc response. Cần xem WAF rule ID, HTTP Host/path, header/body classification, client identity và log gateway. Không thể dùng HTTP 403 riêng lẻ để chứng minh L3/L4 firewall đã drop TCP SYN trên **cùng connection**.

## 5. Một packet có thể qua nhiều điểm xử lý trước khi ra interface

### 5.1. Sơ đồ khái niệm về forwarding

```text
NIC ingress
    |
    v
XDP / hardware / tc ingress (nếu có)
    |
    v
L3 routing và netfilter hooks phù hợp
    |
    +--> local INPUT path đến socket trên firewall
    |
    +--> FORWARD path qua router/firewall
    |       |
    |       v
    |     NAT/filter/state/checks
    |       |
    +----> route / output interface
               |
               v
         tc egress / NIC offload (nếu có)
               |
               v
          NIC egress
```

Đây là mô hình định hướng, **không phải thứ tự hooks chính xác áp cho mọi kernel/platform**. Trên Linux netfilter có các hook `prerouting`, `input`, `forward`, `output`, `postrouting` với priorities khác nhau. Kết quả NAT, policy routing, connection tracking, bridge/overlay và eBPF có thể khiến packet đi qua những phần khác nhau.

### 5.2. Vì sao capture thấy ingress nhưng không thấy egress?

Có ít nhất sáu giả thuyết:

1. **Policy drop** tại một hook/chặng sau điểm ingress.
2. **Không có route**, ARP/NDP hoặc neighbor resolution thất bại.
3. Packet là **local delivery** tới firewall chứ không phải forwarded.
4. **NAT/DNAT** đổi địa chỉ/port, filter egress không còn match.
5. **Interface/VRF/tunnel/path khác** so với interface đang bắt.
6. **Hardware/eBPF offload** hoặc capture loss khiến điểm bắt không quan sát như kỳ vọng.

Chỉ khi **log drop cùng tuple + counter/rule + ingress PCAP** và egress/đích không thấy packet mới có căn cứ mạnh quy gói bị chặn ở firewall. Nếu không có log, cần thêm điểm đo hoặc kiểm tra route/hook.

### 5.3. Vì sao capture “sau firewall” vẫn chưa bảo đảm đã tới server?

Một gói hiện diện trong PCAP egress cho biết Linux/thiết bị đã đưa gói tới điểm bắt, nhưng còn có:

- Driver/NIC, switch, router tiếp theo, tunnel.
- L4 LB hoặc firewall khác.
- MTU/PMTUD, packet loss, lỗi L2.
- Routing tới backend và policy ở chính backend.

Cần **capture server ingress** hoặc log từ thiết bị kế tiếp để nói packet thực sự đến server. Nếu capture server thấy SYN nhưng server không gửi SYN-ACK, kiểm tra listener, host firewall, `rp_filter`, overload và TCP stack.

## 6. Chuẩn bị phép đo không thay đổi chính sách

Trước khi thu gói, thực hiện theo trình tự:

1. Xác nhận **quyền truy cập** và phạm vi được phép bắt traffic.
2. Chọn một **flow cụ thể** và cửa sổ ngắn, có request ID hoặc timestamp.
3. Ghi tất cả IP/port và **địa chỉ trước–sau NAT** nếu biết.
4. Chọn ít nhất hai interface/điểm đo **đứng hai bên ranh giới cần kiểm chứng**.
5. Đồng bộ đồng hồ, lấy thông tin interface/zone.
6. Bật capture **trước** lúc gửi request thử.
7. Dùng thử nghiệm **đọc dữ liệu**, ít lượt, không gây tải đáng kể.
8. Giữ log decision, rule IDs và kết quả ở client/server.
9. Dừng capture và phân tích ngoại tuyến, che dữ liệu nhạy cảm.

**Không** flush conntrack, đổi iptables/nftables, tắt firewall, thêm allow-all rule, restart proxy hoặc thay route chỉ để “xem có được không” trong lúc thu bằng chứng. Những thao tác đó có thể vừa gây sự cố mới, vừa xóa chứng cứ.

### 6.1. Các địa chỉ dùng trong bài

Bài sử dụng các IP minh họa:

```text
Client            10.10.1.15:51500
Firewall SNAT     198.51.100.25:62011
VIP / Server      203.0.113.80:443
DNS resolver      10.20.0.53
Backend private   10.30.0.20:8443
```

`192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` là các dải địa chỉ dành cho ví dụ tài liệu. Không áp dụng các lệnh trực tiếp tới hệ thống ngoài phạm vi kiểm thử được cấp phép.

## 7. Bắt gói trước và sau firewall bằng tcpdump

### 7.1. Xác định interface và route

Trên một Linux firewall hoặc host được cấp quyền đọc:

```bash
# Xem interface, IP và trạng thái.
ip -br address

# Xem route và policy routing; chỉ đọc.
ip -4 route show table all
ip -4 rule show

# Tra route tới VIP/destination trong namespace hiện tại.
ip -4 route get 203.0.113.80

# Kiểm tra IPv6 riêng nếu ứng dụng thực dùng AAAA.
ip -6 route show
```

Nếu firewall có nhiều VRF, network namespaces hoặc VPN, route lookup mặc định từ shell **chưa chắc phản ánh flow**. Cần biết source interface, mark, zone và namespace; có thể nhờ nhóm quản trị thiết bị cung cấp effective route/session lookup.

### 7.2. Bắt đồng thời ở interface phía trong và ngoài

Giả định:

- `lan0` nhìn traffic client trước SNAT.
- `wan0` nhìn traffic phía public sau SNAT.
- Cổng ứng dụng TCP 443.

Ví dụ:

```bash
# Capture phía client/inside, gồm SYN/TLS/ACK và ICMPv4 liên quan.
sudo tcpdump -ni lan0 -s 0 -w fw-inside.pcap \
  '((host 10.10.1.15 or host 203.0.113.80) and tcp port 443) or icmp'

# Capture phía outside; thêm SNAT IP public.
sudo tcpdump -ni wan0 -s 0 -w fw-outside.pcap \
  '((host 198.51.100.25 or host 203.0.113.80) and tcp port 443) or icmp'
```

**Hai lệnh phải chạy ở những terminal/session khác nhau để thu cùng cửa sổ thời gian**, không chạy tuần tự rồi giả định cùng một request đã được ghi ở cả hai phía.

**Các giới hạn phải nhớ:**

- TCP capture chọn `tcp port 443` có thể bỏ sót port **sau DNAT** nếu đích thực bị dịch thành `8443`. Điều chỉnh filter theo tuple thực tại interface đó.
- ICMP error có thể được gửi bởi **router trung gian**, source IP không trùng server; filter `or icmp` mở rộng để không bỏ sót.
- Nếu IPv6, thêm `icmp6` và chọn IPv6 addresses/flow.
- Capture trên bridge, overlay, container, NIC offload có thể hiển thị tuple hoặc checksum khác suy đoán.
- Với production lưu lượng lớn, giới hạn thời lượng/kích thước, tránh bắt mọi traffic. Có thể dùng `-c` để dừng sau số packet hoặc `-C`/`-W` theo chính sách vận hành; xác minh khả năng của phiên bản tcpdump.

### 7.3. Bắt tại client và server để chia nhỏ chặng

```bash
# Client: xem đúng TCP connection tới VIP.
sudo tcpdump -ni eth0 -s 0 -w client.pcap \
  'host 203.0.113.80 and tcp port 443'

# Server: nếu thấy SNAT source public.
sudo tcpdump -ni eth1 -s 0 -w server.pcap \
  'host 198.51.100.25 and tcp port 443'
```

Nếu VIP ở L4 LB và backend là `10.30.0.20:8443`, capture backend cần filter **chặng thực** `backend:8443` và source IP mà backend thật sự thấy, không lọc cứng VIP:443. Nếu có TCP proxy hoặc TLS termination, đây là **kết nối mới** và phải ghép qua log request/upstream connection ID, không bằng TCP sequence.

### 7.4. Đọc PCAP sau khi thu

```bash
# Liệt kê timestamp, IP và TCP flags.
tcpdump -nn -tttt -r fw-inside.pcap 'tcp port 443'

# Chỉ các SYN/FIN/RST.
tcpdump -nn -tttt -r fw-inside.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'

# Tra ICMP trong capture outside.
tcpdump -nn -tttt -r fw-outside.pcap 'icmp'
```

Đọc kỹ các dòng `S`, `S.`, `R`, `F`, ACK, retransmission. Trên Wireshark, chọn đúng conversation/`tcp.stream` của file đang xem; ID stream trong hai PCAP **không bảo đảm giống nhau**. NAT còn có thể đổi source IP/port, nên cần mapping/counter/timestamp để ghép.

## 8. Wireshark và tshark: tìm gói mất, reset và ICMP

### 8.1. Bộ lọc Wireshark gợi ý

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.flags.fin == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
icmp
icmpv6
tcp.stream == 4
ip.addr == 203.0.113.80 && tcp.port == 443
```

Các filter là **display filters** trong Wireshark, không phải toàn bộ cú pháp dùng cho capture BPF của tcpdump. Một label `tcp.analysis.retransmission` được dissector suy từ dữ liệu đã thu; mất gói trong chính PCAP hoặc offloading có thể làm phân loại không chính xác.

### 8.2. Trích trường với tshark

```bash
# Chọn các packet SYN/FIN/RST từ một PCAP, kèm timestamp và 5-tuple.
tshark -r fw-inside.pcap \
  -Y 'tcp.flags.syn == 1 || tcp.flags.fin == 1 || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.stream -e tcp.flags

# Tìm conversations trong một file.
tshark -r fw-outside.pcap -q -z conv,tcp
```

Mục tiêu không phải chỉ liệt kê flags; cần khớp từng packet **cùng flow, cùng thời điểm** với log chặn và kiểm tra điểm sau có thấy nó hay không.

### 8.3. Quan sát ICMP reject và PMTUD

Một TCP connection có thể bắt tay được nhưng TLS handshake bị treo vì gói lớn trên tunnel không qua được. Hãy xem các ICMP liên quan:

- IPv4 ICMP Destination Unreachable và type/code, bao gồm một số trường hợp cần fragmentation.
- IPv6 ICMPv6 Packet Too Big.
- ICMP administratively prohibited khi policy được cấu hình trả thông báo kiểu đó.

**Không suy rằng cứ thấy ICMP là firewall chặn.** ICMP có thể do router báo MTU/route hoặc diagnostic control plane bình thường. Đối chiếu source router, quoted original packet (nếu capture cho thấy) và trạng thái TCP.

Nếu nghi Path MTU Discovery black hole, ghi các TCP sequence/ACK và retransmissions hai phía; chỉ kết luận sau khi loại trừ server slowness và policy inspection.

## 9. Cách đọc firewall log để không nhầm flow

Một dòng log minh họa (không phải định dạng cố định của vendor):

```text
timestamp=2026-12-08T09:10:07.355+07:00
device=fw-edge-01
direction=inbound
in_if=lan0 out_if=wan0
src=10.10.1.15 sport=51500
dst=203.0.113.80 dport=443
proto=tcp tcp_flags=SYN
action=DROP rule_id=deny-demo-214
conn_state=NEW
session_id=flow-demo-83
```

Khi điều tra, đối chiếu:

| Trường | Câu hỏi |
|---|---|
| Timestamp | Có cùng cửa sổ của request lỗi và gói SYN không? Có timezone/clock skew? |
| Device/interface | Đây có thật là thiết bị và interface nằm trên path không? |
| Source/destination | Tuple là pre-NAT hay post-NAT? IPv4/IPv6? |
| Ports/protocol | TCP/UDP khác nhau; đã khớp attempt cụ thể chưa? |
| Direction/zone | Inbound/outbound theo định nghĩa của vendor là hướng nào? |
| Rule/action | DROP/REJECT/ALLOW có nghĩa và thứ tự policy gì trong sản phẩm? |
| Session/conntrack | Packet NEW/ESTABLISHED/INVALID? Session đã có hay hết hạn? |
| Reason | Policy deny, threat prevention, quota, malformed packet hay timeout? |
| Bytes/packets | Counter/lưu lượng bao nhiêu, sample hay tổng hợp? |

Một số logs ghi destination port **trước DNAT**, số khác ghi destination **sau policy/NAT**. Một số action `DENY` có thể bao gồm cả silent drop lẫn reject tùy option. Phải biết **ngữ nghĩa trường từ sản phẩm**, không chỉ tìm chuỗi “deny”.

### 9.1. Tại sao log chặn có thể không đầy đủ?

- Logging có thể **tắt** tại rule chặn mặc định.
- Thiết bị có thể **sample hoặc rate-limit** logs.
- Một số rule ghi **start/end của session**, không ghi từng packet.
- Offload/fast path có thể tránh một số log path thông thường.
- Aggregator có delay/batching; bản ghi có thể bị drop khi quá tải.
- Một thiết bị khác có thể chặn trước khi packet tới firewall đang quan sát.
- Rule đang log ở zone khác hoặc traffic bypass policy đang lọc.

Do đó, không thấy bản ghi `DROP` **không chứng minh đã ALLOW**. Cần capture/counters cùng lúc và kiểm tra chế độ logging.

### 9.2. Cách dùng counters có giá trị

Nếu một rule có counter trước phép thử và sau phép thử:

```text
Before: rule deny-demo-214 packets=1000
After : rule deny-demo-214 packets=1001
```

Nếu trong cửa sổ chỉ phát **một packet được kiểm soát** và không có traffic khác match rule, counter tăng một cùng log/PCAP sẽ củng cố kết luận. Nếu có nhiều clients cùng match, tăng 1 không thể chắc thuộc flow của bạn.

Counters có thể bị reset khi deploy/reload, thay generation hoặc offload. Luôn ghi thời gian đọc, rule ID và instance; không gộp counters của nhiều firewall đang chạy active-active.

## 10. Linux nftables/iptables/conntrack: ưu tiên lệnh chỉ đọc

### 10.1. nftables

```bash
# Chỉ đọc ruleset hiệu lực, theo quyền được cấp.
sudo nft list ruleset

# Đọc counters/rules trong một table/chain cụ thể khi đã biết tên:
# sudo nft list chain inet filter forward

# Chỉ quan sát trace events nếu hệ thống ĐÃ cấu hình nftrace.
sudo nft monitor trace
```

**Quan trọng:** `nft monitor trace` chỉ hiển thị sự kiện trace cho packet mà tracing đã được bật bằng rule/configuration tương ứng. Nó **không mặc định trace mọi packet**. Việc thêm rule `meta nftrace set 1` hoặc bật logging có thể là **thay đổi cấu hình** có tác động tài nguyên/bảo mật, nên không được tự thực hiện trong bài lab trên production. Chỉ bật khi có sự phê duyệt và kế hoạch dừng/rollback.

Khi đọc `nft list ruleset`, cần chú ý:

- Family/table: `ip`, `ip6`, `inet`, `bridge`, `netdev`.
- Base chain hook, priority và policy.
- Rule order, sets/maps, source/destination match.
- `ct state` và các NAT actions.
- Logging và counters có tồn tại đúng chain không.

Không mặc định một `accept` trong chain đầu tiên nghĩa gói sẽ được tất cả base chains/hook khác cho qua. Cần đọc toàn bộ **đường xử lý có liên quan**.

### 10.2. iptables (hệ thống dùng iptables hoặc compatibility layer)

```bash
# In rule definitions và thứ tự chain; chỉ đọc.
sudo iptables -S
sudo iptables -t nat -S

# Đọc counters của FORWARD chain nếu hệ thống dùng.
sudo iptables -L FORWARD -n -v --line-numbers

# IPv6 cần công cụ/quy tắc tương ứng.
sudo ip6tables -S
```

Trên Linux hiện đại, `iptables` có thể là frontend tới backend nftables; trong môi trường eBPF/CNI, không nhất thiết mọi rule/flow hiển thị trong iptables. Hãy xác nhận policy engine thực.

### 10.3. Conntrack và stateful rule

```bash
# Liệt kê TCP entries; dùng filter khi table lớn.
sudo conntrack -L -p tcp

# Ví dụ lọc original source/destination nếu công cụ hỗ trợ.
sudo conntrack -L -p tcp \
  --orig-src 10.10.1.15 --orig-dst 203.0.113.80

# Thống kê pressure/drop theo conntrack tool và kernel.
sudo conntrack -S

# Chỉ đọc số entry và giới hạn.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

Các mục cần xác định:

- Original/reply tuples và mapping SNAT/DNAT.
- State `NEW`, `ESTABLISHED`, `RELATED`, `INVALID`, `UNTRACKED` theo ngữ cảnh.
- `[UNREPLIED]`: chưa thấy reply tương ứng tại state owner.
- `[ASSURED]`: cờ theo conntrack, **không chứng minh HTTP đã thành công**.
- State expiry, table insert/drop counters, zone/namespace.
- Có flow state nằm tại firewall khác, NAT gateway ngoài hoặc datapath eBPF không?

Không được chạy `conntrack -F` (flush), `conntrack -D` (delete) hoặc tự hạ/tăng conntrack timers để “xem có hết lỗi không” trên môi trường đang chạy.

### 10.4. Khi một PCAP không thấy như kỳ vọng

Một số packet có thể đi qua **XDP, tc/eBPF, bridge, IPsec, tunnel, NIC hardware offload** hoặc một network namespace khác. Với offloading, một số checksum trong capture trên host có vẻ sai trước khi NIC hoàn tất; không xem mỗi “bad checksum” trong PCAP outbound là bằng chứng packet trên dây hỏng.

Nếu `nft list ruleset` không thấy rule chặn, không mặc định hệ thống không có policy; có thể policy tại cloud security group, LB, switch ACL hoặc CNI/eBPF. Hỏi chủ sở hữu network path, không tự khám phá mọi file hoặc thay engine.

## 11. Gắn log chặn với gói qua NAT, DNAT và proxy

### 11.1. Ghép flow khi SNAT

```text
CLIENT TRACE:
  10.10.1.15:51500 -> 203.0.113.80:443 SYN

FIREWALL NAT MAPPING:
  orig src 10.10.1.15:51500
  translated src 198.51.100.25:62011
  dst 203.0.113.80:443

OUTSIDE TRACE:
  198.51.100.25:62011 -> 203.0.113.80:443 SYN
```

Muốn nói outside packet khớp client request, ưu tiên **mapping thực của session**, sau đó mới dùng timestamp/TCP sequence hỗ trợ. Một địa chỉ SNAT public có thể được chia sẻ bởi nhiều clients, source port có thể đổi, nên match “cùng public IP” là quá yếu.

### 11.2. Ghép khi DNAT

```text
FRONTEND:
  Client -> VIP 203.0.113.80:443

DNAT RULE:
  VIP 203.0.113.80:443 -> backend 10.30.0.20:8443

BACKEND SIDE:
  Client/SNAT source -> 10.30.0.20:8443
```

Capture backend phải theo **port 8443**, không chỉ 443. Firewall log có thể ghi VIP hoặc backend tùy điểm hook; cần map cả hai. Nếu load balancer chạy **TCP proxy**, backend connection có source IP/port và TCP sequence **hoàn toàn mới**, không nối ghép như DNAT của cùng flow. Khi đó cần upstream connection ID, gateway logs hoặc trace ID.

### 11.3. Đường về qua thiết bị khác

```text
                     request
Client -> FW-A (state/NAT owner) -> Server
   ^                                 |
   |                                 |
   +-------------- FW-B <------------+
                    reply
```

FW-A có thể ghi `ALLOW` và `conntrack [UNREPLIED]`, còn FW-B ghi `DROP/INVALID` hoặc policy reject với SYN-ACK. Đây là **giả thuyết asymmetric routing gây lỗi stateful inspection**, nhưng cần kiểm tra:

1. SYN đến server và server thật sự gửi SYN-ACK.
2. SYN-ACK đi interface/router nào theo capture/route thực.
3. FW-B có nhận và chặn chính SYN-ACK thuộc flow đó không.
4. FW-A có mapping/session state nhưng không thấy reply không.
5. Hai firewall có session synchronization/DSR được thiết kế không.

Bất đối xứng không tự là lỗi; một thiết kế stateless hoặc đồng bộ state phù hợp có thể hoạt động tốt. Điều quan trọng là **policy và NAT state owner**.

## 12. Phân tích chiều về và packet không được xác nhận

### 12.1. SYN đi qua, SYN-ACK không về

Một trường hợp kinh điển:

```text
P0 client          : SYN sent
P1 firewall inside : SYN seen
P2 firewall outside: SYN forwarded
P3 server          : SYN received; SYN-ACK sent
P4 firewall reply  : SYN-ACK not seen
P5 client          : SYN retransmissions
```

Đây không còn là bằng chứng chặn chiều **SYN request** tại firewall. Cần kiểm tra return route từ server **tới source sau SNAT**, ECMP, firewall khác, NAT ownership và đường về. Nếu P4 không thấy reply, firewall P4 có thể không nằm trên đường về.

### 12.2. Firewall thấy SYN-ACK nhưng không gửi về client

```text
P4 outside reply   : SYN-ACK received
Firewall log       : DROP due to state/policy, matching flow
P5 inside/client   : no SYN-ACK
```

Có bằng chứng tốt hơn cho một drop tại firewall, nhưng vẫn xác minh:

- NAT reply tuple có khớp session không?
- Log action là quyết định thực hay chỉ warning?
- Rule/hook nào drop, có counter tăng tương ứng?
- Packet có đi ra interface khác vì route không?
- Capture phía trong đúng trước/sau reverse NAT không?

### 12.3. RST/ICMP reject: cần xác định điểm phát sinh

Nếu client nhận RST ngay khi SYN:

- Không kết luận endpoint từ IP source trên packet một cách tuyệt đối; NAT/LB/firewall có thể tạo reset hoặc proxy đóng kết nối.
- Capture **trước và sau** firewall để xem RST được tạo tại đâu.
- Với ICMP, đọc type/code và packet gốc được trích dẫn, kiểm tra route/ACL/MTU.
- Đối chiếu rule `REJECT` hoặc backend listener/log.

Mục tiêu không phải làm RST biến mất; mục tiêu là **biết ai đã từ chối và vì sao**.

## 13. Khi có nhiều lớp policy: host firewall, CNI, WAF, cloud và thiết bị mạng

### 13.1. Firewall không nhất thiết là hộp mạng vật lý

Một yêu cầu từ Pod Kubernetes có thể qua:

```text
Pod process
  -> Pod namespace / host firewall
  -> CNI NetworkPolicy (iptables/eBPF)
  -> Node gateway / SNAT
  -> Cloud security group / network ACL
  -> Network firewall appliance
  -> Load balancer / WAF / ingress
  -> Backend host firewall
  -> Application
```

Không phải mọi hệ thống có đủ các lớp trên. Hãy vẽ **các lớp thực sự có mặt** và xác định điểm đo được phép. Nếu một firewall log `ALLOW`, gói vẫn có thể bị policy của lớp sau chặn.

### 13.2. Kubernetes NetworkPolicy và eBPF

Trong cluster:

- Pod có thể bị chặn ở **egress policy** trước khi gói ra node.
- Backend Pod có thể bị chặn ở **ingress policy** hoặc listener.
- Một eBPF datapath có thể xử lý mà `iptables -S` không mô tả hết.
- Conntrack/NAT state có thể nằm tại node namespace, egress gateway, firewall ngoài hoặc BPF maps.

Khi một Pod lỗi nhưng Pod khác cùng cluster tốt, ghi **node, Pod IP, namespace, policy selector, source sau SNAT**, rồi so capture/hubble/flow logs **nếu nền tảng có cung cấp**. Không dùng `conntrack -L` trong một Pod thiếu quyền để kết luận node không giữ state.

### 13.3. Cloud flow logs không phải raw packet capture

Flow logs của cloud thường ghi **metadata đã tổng hợp**: interface, source/destination IP/port, protocol, action như ACCEPT/REJECT, bytes/packets, window start/end. Chúng có thể:

- Không có từng TCP flag/packet cụ thể.
- Bị delay hoặc sampling/aggregation.
- Có action mang ý nghĩa đặc thù nền tảng.
- Không thể hiện rõ packet bị drop tại một hop khác.

Vì vậy một record `ACCEPT` từ cloud flow logs không đủ nói client đã nhận HTTP 200; một record `REJECT` cần ghép với interface, direction, tuple và thời gian tương ứng. Đừng coi mỗi cloud flow record tương đương một packet.

### 13.4. WAF và API gateway

Nếu client nhận HTTP 403 do WAF, đó là **lỗi/policy ở HTTP layer**, không phải IP firewall âm thầm drop SYN. Phân tích:

- WAF rule ID, action, request path/Host, request ID.
- Có TLS termination ở đâu?
- WAF có trả challenge, redirect hay response trực tiếp?
- Có bypass từ internal network hoặc khác source geo/IP policy không?
- Request có đi tới backend hay bị WAF dừng ở edge?

Tương tự HTTP 429 có thể do rate limiting, HTTP 502/504 có thể do upstream; không diễn giải thành DROP TCP nếu đã có response.

## 14. DNS, TCP, TLS, HTTP: kiểm tra tầng trước khi quy lỗi firewall

### 14.1. Thử nghiệm từ client

```bash
# Kết quả tên qua NSS/resolver mà host sử dụng.
getent ahosts api.example.com

# Tra route dự kiến tới IP đích nếu không dùng explicit proxy.
ip -4 route get 203.0.113.80

# Thử TCP mới; không kiểm tra TLS.
nc -vz -w 3 203.0.113.80 443

# Thử HTTPS đúng SNI/Host và IP cụ thể.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.80 \
  https://api.example.com/health
```

`curl --resolve` giữ hostname từ URL để kiểm tra SNI và Host trong một phép thử tới IP chỉ định, **nhưng nếu ứng dụng/curl đang dùng forward proxy**, TCP thực có thể tới proxy. Xem log `curl -v` để biết đang kết nối với ai.

### 14.2. Đọc kết quả theo giai đoạn

| Kết quả | Lớp nên kiểm tra | Có nên quy ngay firewall DROP? |
|---|---|---|
| DNS `NXDOMAIN`/`SERVFAIL` | Resolver, authoritative DNS, split DNS, search suffix | Không, chưa có bằng chứng TCP |
| SYN không nhận SYN-ACK | TCP/IP/route/ACL/đường về | Chỉ khi có log/capture chặn cùng flow |
| SYN→RST,ACK | Listener, firewall REJECT, LB/host reset | Chưa xác định ai tạo RST |
| TCP OK, TLS ClientHello không có reply | TLS endpoint, đường byte TLS, MTU/inspection | Có thể, nhưng cần capture hai đầu |
| TLS verify failed | SNI, hostname, CA, certificate chain | Không phải chặn IP/TCP nếu TLS đã có trao đổi |
| HTTP 403 từ WAF | HTTP policy/rule ở edge | Không phải silent TCP DROP trên connection đó |
| HTTP 502/504 | Proxy/upstream connection hoặc timeout | Xem đoạn proxy→backend, không chỉ client→proxy |
| gRPC `UNAVAILABLE` | gRPC transport/proxy/backend | Không tương đương HTTP 503 hay DROP chắc chắn |

Nếu client đang dùng HTTP/3, transport là **QUIC/UDP**; TCP 443 capture có thể hoàn toàn không thấy ứng dụng. Ghi protocol thật (HTTP/1.1/2/3), IPv4/IPv6 và proxy.

## 15. Quy trình đối chiếu ba nguồn: log, PCAP và kết quả ứng dụng

### Bước 1 — Chọn một request lỗi

Chỉ chọn một hoặc vài attempts có thời gian rõ. Ghi source process/IP/port, destination IP/port, DNS answer, transport, error nguyên văn, request ID, timezone.

### Bước 2 — Dựng đường đi và đường về

Vẽ client, gateway, firewall ingress/egress, NAT, LB/proxy, server, firewall reply. Ghi **nơi kết thúc TCP/TLS**: nếu proxy tách connection, phải lập bản đồ cho **mỗi leg**.

### Bước 3 — Xác minh có packet từ client thật

Bắt trước request ở client, xem có SYN/data đi ra không. Nếu không có SYN, có thể là socket reuse, DNS/app failure hoặc proxy connection khác. Không tìm firewall DROP cho một packet chưa từng được gửi.

### Bước 4 — Bắt trước/sau ranh giới nghi ngờ

Thu P1/P2 đồng thời với BPF filter thích hợp cho từng phía NAT. Cố gắng có P3/server capture để tránh kết luận chỉ từ một cặp interface. Đọc dropped packets của tcpdump/capture loss metrics.

### Bước 5 — Tìm firewall event theo tuple và thời gian

Match source/destination IP và port, protocol, zone/direction, rule ID, action, translated tuple, session ID, event timestamp. Nếu logging bị rate-limited, ghi rõ không thể thấy mọi packet.

### Bước 6 — Kiểm tra route, conntrack và rule order

Nếu P1 thấy SYN nhưng P2 không thấy, đọc route egress, NAT mapping, state, effective policy; không nhảy ngay tới rule đầu tiên có chữ `DROP`. Trên Linux ưu tiên `nft list ruleset`, counters, `conntrack -L/-S`; trên appliance đọc policy và session tables theo hướng dẫn vận hành.

### Bước 7 — Kiểm tra chiều về

Server có SYN và gửi SYN-ACK không? Gói trả về đi qua firewall nào, tới source **sau SNAT** nào? Có state/translation ở đúng owner không? Nếu reply đi qua FW khác, xem asymmetric routing và session sync.

### Bước 8 — Kiểm tra lớp ứng dụng

Nếu TCP/TLS đã hoàn tất, xem HTTP/gRPC status, WAF, proxy/backend logs. Một HTTP 502 không có nghĩa client SYN bị drop; có thể upstream TCP/TLS lỗi.

### Bước 9 — Lập giả thuyết có thể bác bỏ

Ví dụ:

> “Firewall fw-edge-01 drop SYN từ 10.10.1.15:51500 tới 203.0.113.80:443 do rule deny-demo-214 lúc 09:10:07.355 ICT.”

Chứng cứ cần: P1 thấy SYN đúng tuple; rule/log DROP đúng tuple/time; P2 không thấy SYN sau khi xác minh filter/interface; client retransmit. Nếu P2 thấy SYN, **giả thuyết drop ở firewall này bị bác bỏ** cho packet tương ứng.

### Bước 10 — Chỉ đề xuất thay đổi khi đã có phạm vi

Nếu xác minh rule block sai đối tượng, đề xuất rule change nhỏ nhất theo policy, có owner, approval và rollback. Nếu route/reply/NAT state mới là nguyên nhân, **không mở rộng allow rule vô căn cứ**. Sau thay đổi, lặp phép thử với cùng điều kiện, theo dõi cả traffic khác và business outcome.

## 16. Bảng định vị điểm rơi theo bằng chứng

| P1 firewall ingress | P2 firewall egress | Server thấy? | Log phù hợp | Kết luận có thể bảo vệ |
|---|---|---|---|---|
| SYN có | SYN không | Không | DROP đúng flow/rule/time | Có căn cứ mạnh firewall chặn ở chặng giữa P1–P2 |
| SYN có | SYN không | Không | Không log | Chưa rõ: policy không log, route, NAT, hook khác, capture/path |
| SYN có | SYN có | Không | ALLOW đúng flow | Gói đã tới P2; điều tra chặng P2→server hoặc filter server |
| SYN có | SYN có | SYN có, SYN-ACK ra | ALLOW chiều đi | Chiều đi tới server tốt; kiểm tra đường về |
| SYN có | SYN có | SYN có, server RST | ALLOW | Có reset ở phía server/next hop; kiểm tra listener/policy và source RST |
| SYN có | SYN có | SYN có, TLS reply ra | ALLOW | TCP tiến triển; lỗi có thể là TLS/MTU/byte path sau connect |
| Không thấy | Không thấy | Không | DENY flow khác | Chưa có packet xác nhận; kiểm tra client/socket/proxy/điểm capture |
| HTTP 403 nhận ở client | — | Có thể chưa tới backend | WAF BLOCK | Lỗi HTTP-layer ở WAF/proxy nếu log khớp request |
| HTTP 502 nhận ở client | — | Chưa rõ | Proxy upstream error | Điều tra leg proxy→backend |

Bảng không thay thế việc kiểm tra đúng interface và NAT. Nếu P1/P2 capture không đồng bộ hoặc sai filter, cả kết luận “có/không” đều cần xem lại.

## 17. Sáu tình huống chẩn đoán có lời giải

### Tình huống A — Ingress thấy SYN, rule chặn và egress không có gói

**Bối cảnh:** Một client trong VLAN `10.10.1.0/24` không truy cập được API `203.0.113.80:443`.

**Bằng chứng:**

```text
Client capture    09:10:07.351 10.10.1.15:51500 -> VIP:443 SYN
Firewall P1       09:10:07.353 cùng SYN
Firewall log      09:10:07.355 DROP, rule deny-demo-214, same tuple
Firewall P2       không thấy SYN trong cùng cửa sổ (filter đã kiểm tra)
Client            SYN retransmission, TCP connect timeout
```

**Kết luận:** Có bằng chứng mạnh gói bị drop tại firewall ở đường P1→P2 do policy tương ứng. Cần xác minh rule semantics và thứ tự match, chủ sở hữu ứng dụng yêu cầu cổng gì, sau đó mới đề xuất thay đổi nhỏ nhất được duyệt. Không cần thay DNS khi client đã dùng đúng VIP.

**Kiểm tra xác nhận:** Sau khi thay đổi hợp lệ, P1/P2 đều thấy SYN, server thấy SYN, client nhận SYN-ACK, TLS/HTTP hoàn tất.

### Tình huống B — Firewall ALLOW chiều đi, SYN-ACK mất trên đường về

**Bối cảnh:** Firewall log có ALLOW TCP 443, server capture thấy SYN và đã gửi SYN-ACK. Client vẫn timeout.

```text
P1/P2           SYN forwarded
P3 server       SYN received; SYN-ACK sent to 198.51.100.25:62011
FW-A conntrack  original entry, reply [UNREPLIED]
FW-B            SYN-ACK observed; policy drop due to missing state
Client          SYN retransmissions
```

**Phân tích:** Chứng cứ chỉ về **asymmetric return path và stateful firewall FW-B**, không phải firewall FW-A chặn chiều đi. Cần so route server→IP sau SNAT, NAT ownership, session sync và FW-B rule; không sửa rule frontend inbound vô cớ.

**Cẩn trọng:** `[UNREPLIED]` trên FW-A chỉ nói nó chưa thấy reply; chứng cứ FW-B drop là phần quyết định định vị nguyên nhân.

### Tình huống C — Không có DENY log nhưng TCP vẫn timeout

**Bối cảnh:** Firewall không tìm thấy event DENY; P1 thấy SYN nhưng P2 không thấy. Firewall có rule logging theo sample và một interface dự kiến có thay đổi route.

**Phân tích:** Không log không chứng minh allow. Cần xác định log sampling, effective rule/hook, source/dest đã DNAT, route egress/neighbor, offloading và capture đúng interface. Có thể một packet được gửi ra interface thứ ba hoặc bị policy không log chặn.

**Phép kiểm tra:** Ghi route/policy thực, thử filter rộng hơn trong thời gian ngắn, xem counters trước–sau request, đọc NAT mapping và capture interface thật. Chỉ quy lỗi cho rule cụ thể khi log/counter hỗ trợ.

### Tình huống D — HTTP 403 do WAF, không phải DROP TCP/443

**Bối cảnh:** `curl -v` cho thấy TCP connect, TLS handshake, HTTP 403 có response body và request ID. WAF log ghi rule block một URI; L4 firewall log có ALLOW flow.

**Kết luận:** Endpoint WAF đã xử lý đến HTTP và từ chối request theo policy. Điều tra WAF rule, Host/path, authentication hoặc request signature, không mở thêm TCP/443 hay thay route. Đảm bảo WAF event khớp request ID và timestamp để tránh nhầm một deny khác.

**Đối chứng:** Dùng request được phép/endpoint kiểm thử theo quy trình bảo mật, xác minh rule và backend logs; không bypass WAF tùy tiện.

### Tình huống E — TCP tốt, TLS certificate bị treo do packet lớn

**Bối cảnh:** SYN/SYN-ACK/ACK hoàn tất, ClientHello tới server, server gửi TLS handshake data nhưng client không nhận hết qua VPN. Firewall có ALLOW TCP 443; không có deny event trùng flow.

**Giả thuyết:** MTU/PMTUD, packet loss, TLS inspection hoặc return path bất thường; **chưa thể kết luận** “firewall không liên quan” hay “certificate sai”.

**Phép kiểm tra:** Bắt packet ở hai đầu VPN, xem TCP sequence/ACK/retransmission, packet size, ICMP fragmentation needed/Packet Too Big, đường về và thiết bị inspection. Nếu server gửi segment nhưng firewall ingress nhận mà egress không có, tiếp tục kiểm tra policy/MTU tại firewall.

### Tình huống F — Kubernetes NetworkPolicy chặn trước firewall ngoài

**Bối cảnh:** Pod A gọi backend TCP 8443 timeout; Pod B khác namespace thành công. Firewall ngoài không có DENY cho Pod A. PCAP tại Pod A thấy SYN rời process; node egress không thấy packet.

**Giả thuyết:** CNI NetworkPolicy/eBPF hoặc host firewall chặn ở node/Pod path, trước khi gói tới firewall ngoài.

**Phép kiểm tra:** Đối chiếu Pod/node/namespace labels, egress policy, CNI flow logs nếu có, capture tại veth/node interface, route, SNAT và namespace. Không lấy việc firewall ngoài “không log” làm bằng chứng hệ thống đã cho phép toàn tuyến.

**Kết luận:** Nếu log CNI có policy DENY cùng flow và node egress không thấy SYN, phạm vi lỗi được khoanh về **chặng Pod→node/CNI**, không phải API backend.

## 18. Mẫu báo cáo sự cố với bằng chứng hai phía

Ví dụ giả định phục vụ học tập:

```text
INCIDENT              : INC-DEMO-108
Triệu chứng           : HTTPS TCP connect timeout từ VLAN 20 tới API
Cửa sổ lỗi            : 2026-12-08 09:10:00–09:12:00 ICT (UTC+07:00)
Source process        : client service orders, host 10.10.1.15
Client flow           : TCP 10.10.1.15:51500 -> 203.0.113.80:443
SNAT mapping          : Không áp dụng ở packet bị drop (chưa được SNAT)
Firewall              : fw-edge-01, lan0 ingress, wan0 egress dự kiến
Client PCAP           : SYN lúc 09:10:07.351, SYN retransmissions
Inside PCAP P1        : Có SYN cùng tuple lúc 09:10:07.353
Outside PCAP P2       : Không thấy SYN (đã so interface/filter/time)
Firewall event        : DROP, rule deny-demo-214, 09:10:07.355, cùng tuple
Policy counter        : Có tăng trong phép thử cô lập
Server PCAP           : Không thấy SYN trong cùng khoảng thử
Kết luận có chứng cứ  : SYN bị drop trên chặng fw-edge-01 P1 -> P2
Điều chưa xác định    : Rule được áp đúng thiết kế hay là misconfiguration
Thay đổi được đề xuất : Chủ mạng/bảo mật xác minh business requirement và rule
                      scope theo source/destination/service tối thiểu
Không thực hiện       : Chưa sửa firewall rule, NAT, route hoặc conntrack
Sau xử lý cần kiểm tra: P1/P2/server đều thấy SYN; client nhận SYN-ACK;
                      TLS verify OK; HTTP response và business check OK
Rủi ro                : Log/capture chứa IP nội bộ; lưu kho có kiểm soát
```

**Mức độ chắc chắn:** Nếu không có rule log mà chỉ thấy P1 có SYN và P2 không có, thay dòng “Kết luận có chứng cứ” thành **“Chưa phân biệt policy drop với forwarding/route/capture issue”**. Không viết tên rule/thiết bị như sự thật khi chưa ghép đúng flow.

### 18.1. Mẫu yêu cầu hỗ trợ nhóm vận hành firewall

```text
Đề nghị kiểm tra:
- Flow: src IP:port, dst IP:port, proto, timestamp, timezone
- Đường dự kiến: interface/zone ingress và egress, VRF, NAT mapping
- Log: policy/rule ID, action, conntrack/session ID, drop reason
- Packet: PCAP tại hai phía, filter, thời gian, loss counters
- Return path: source sau NAT, reverse translation, state owner
- Tác động: chỉ một client/subnet hay mọi sources? IPv4/IPv6?
- Yêu cầu thay đổi: chỉ sau khi xác nhận rule không đáp ứng policy dự kiến
```

## 19. Những sai lầm cần tránh

- **Thấy DENY cùng port 443 là quy lỗi ngay.** Thiếu match source/dest/port, thời gian và NAT tuple.
- **Không thấy DENY thì kết luận firewall ALLOW.** Logging có thể tắt, rate-limit, sample hoặc packet chưa đến thiết bị.
- **Thấy ALLOW là kết luận server nhận được.** ALLOW chỉ là thông tin ở một điểm, chưa chứng minh egress hay reply.
- **Bắt một interface rồi tuyên bố firewall drop.** Có thể route qua interface khác, NAT đổi tuple hoặc capture sai.
- **Chỉ bắt chiều đi.** Return path, conntrack hoặc asymmetric routing có thể khiến SYN-ACK không về.
- **Match hai PCAP theo source IP/port y nguyên qua SNAT.** NAT có thể thay source/port.
- **Nhầm TCP proxy với NAT.** TCP proxy có hai connections riêng, sequence và ports khác.
- **Quên DNAT từ VIP:443 sang backend:8443.** Filter egress chỉ :443 sẽ bỏ sót.
- **Coi một RST có source IP backend là do backend tạo.** Middlebox hoặc proxy có thể reset thay flow.
- **Coi mọi ICMP là firewall reject.** Có thể do routing/PMTUD.
- **Coi HTTP 403/502 là TCP firewall chặn client connect.** Đó là HTTP response từ một endpoint; xem WAF/proxy/upstream.
- **Coi TCP connect thành công là TLS/HTTP thành công.** Cần xác minh lớp sau.
- **Tin 100% vào tcp.analysis.retransmission.** Capture loss/offload làm nhãn heuristics sai.
- **Quên log ingestion delay và timezone.** Ghép nhầm flow khác.
- **Không kiểm tra rule order và hook priority.** ACCEPT ở một chain chưa bảo đảm pass toàn tuyến.
- **Không xác định packet đi qua eBPF/CNI/cloud SG hay firewall vật lý.** Sai thiết bị dẫn tới false negative.
- **Đo route ở host thay cho Pod/VRF.** Flow thật có source/routing domain khác.
- **Tự bật nft tracing/logging toàn bộ production.** Có thể tăng CPU/log volume và lộ dữ liệu nhạy cảm.
- **Flush conntrack hoặc mở allow-all để thử.** Có thể phá flow khác và làm mất chứng cứ.
- **Sửa nhiều rule/NAT/route cùng lúc.** Không thể quy hiệu quả cho một nguyên nhân.
- **Chia sẻ PCAP, Authorization, cookie, TLS secrets hoặc thông tin người dùng.** Cần hạn chế và che dữ liệu theo quyền truy cập.

## 20. Bài tập tự đánh giá

### Bài tập 1 — Có log DROP nhưng là flow khác

Client lỗi có tuple `10.10.1.15:51500 → 203.0.113.80:443`. Firewall log có `DROP 10.10.2.20:53011 → 203.0.113.80:443` cùng phút. Có thể coi log là nguyên nhân request client không?

**Đáp án:** Không. Source IP/port khác, timestamp không đủ chính xác. Tìm log đúng tuple hoặc NAT-translated tuple, đối chiếu request attempt và PCAP trước/sau.

### Bài tập 2 — P1 thấy SYN, P2 không thấy, không có log

Bạn bắt được SYN ở firewall ingress, egress không có và không tìm thấy DROP log. Có thể kết luận firewall chặn theo policy chưa?

**Đáp án:** Chưa. Cần kiểm tra interface egress thực, route, local delivery, NAT/DNAT, BPF filter, log sampling, offload, counter và rule order. Chỉ khi log/counter chứng minh decision hoặc loại trừ các nguyên nhân khác mới nâng mức kết luận.

### Bài tập 3 — ALLOW nhưng client vẫn timeout

Firewall log ALLOW và capture egress thấy SYN, server thấy SYN và gửi SYN-ACK, client không nhận. Ưu tiên bước nào?

**Đáp án:** Theo **đường về**: source IP sau SNAT, route server→source, firewall state owner, reverse NAT, capture reply ingress/egress và client. Không mở thêm inbound TCP 443 chỉ dựa trên timeout.

### Bài tập 4 — Nhận RST có phải firewall reject?

Client SYN→RST; firewall policy có rule REJECT ở cổng 443 nhưng không có event cho tuple cụ thể. Có thể kết luận firewall tạo RST không?

**Đáp án:** Chưa. Listener không chạy, LB hoặc server có thể reset. Cần log/counter của rule REJECT, capture ở hai phía firewall và backend để xác minh điểm phát sinh.

### Bài tập 5 — Hai capture qua SNAT không trùng source

Inside: `10.10.1.15:51500 → 203.0.113.80:443`. Outside: `198.51.100.25:62011 → 203.0.113.80:443`. Có thể là cùng flow không?

**Đáp án:** Có, nếu NAT session mapping khớp; cần đối chiếu original/reply tuples, timestamp, protocol và packet sequence. Không bác bỏ vì source khác và không kết luận chỉ từ IP public.

### Bài tập 6 — HTTP 403 và firewall L4

Client nhận TLS handshake thành công và HTTP 403 có request ID từ WAF. Đây có phải TCP SYN bị L4 firewall DROP hoàn toàn trên cùng connection không?

**Đáp án:** Không. Client đã trao đổi HTTP qua kết nối đó. Hãy xem WAF rule và HTTP context, trừ khi có nhiều attempts/hops cần kiểm tra riêng.

### Bài tập 7 — Egress Pod bị CNI chặn

Pod A gửi SYN nhưng node egress không thấy packet; firewall ngoài không có DENY. Có thể loại trừ policy ở node không?

**Đáp án:** Không. CNI NetworkPolicy/eBPF, host firewall, veth/route có thể chặn trước firewall ngoài. Xem flow logs CNI, Pod/node captures, effective policy và source sau SNAT.

### Bài tập 8 — HTTP 502 nhưng frontend TCP tốt

Client nhận 502 từ reverse proxy; log proxy có `upstream connection reset`. Cần bắt gói ở đâu?

**Đáp án:** Ưu tiên **proxy→backend**, ngoài việc xác nhận frontend đã trả HTTP 502. Client→proxy TCP/TLS đủ để đọc HTTP status; nguyên nhân có thể ở upstream connection hoặc backend response.

### Bài tập 9 — Lệch timezone

Client PCAP ghi 09:10:07 ICT, SIEM log được hiển thị 02:10:07 UTC. Hai sự kiện có thể trùng thời điểm không?

**Đáp án:** Có, vì ICT là UTC+07:00. Cần đổi về cùng timezone và so độ chính xác của event time trước khi ghép 5-tuple và rule ID.

### Bài tập 10 — Vì sao ACCEPT rule counter tăng chưa đủ?

Một rule allow TCP 443 tăng từ 1000 lên 1020 trong lúc bạn thử một request. Có chắc request của bạn được allow không?

**Đáp án:** Chưa. Có thể nhiều flows khác match rule. Cần matching tuple, timestamp, per-flow session log/capture, kiểm tra có hook/policy khác ở sau hay không. Counter tổng hợp một mình không xác nhận request cụ thể.

### Bài tập 11 — TLS timeout sau TCP connect

SYN/SYN-ACK/ACK hoàn tất; client gửi ClientHello, server gửi các TCP segments lớn nhưng client không nhận đầy đủ. Một log firewall có ALLOW. Nên điều tra gì?

**Đáp án:** Packet path sau TCP connect, TLS records, retransmissions, MTU/PMTUD/ICMP, inspection và route chiều về. ALLOW không bảo đảm TLS bytes tới client; cũng không đủ để kết luận certificate sai.

### Bài tập 12 — Vì sao không flush conntrack?

Bạn nghi conntrack entry sai; đồng nghiệp đề xuất chạy `conntrack -F` trên firewall production để thử. Cách này có phù hợp không?

**Đáp án:** Không. Flush có thể xóa state/NAT mapping của vô số flows và tạo gián đoạn. Ưu tiên đọc entry đúng tuple, conntrack events/counters, capture hai chiều, NAT owner và route; chỉ thay đổi có kiểm soát sau phê duyệt, có phạm vi và rollback.

---

**Điểm cần ghi nhớ:** Muốn đối chiếu nhật ký chặn với bắt gói **trước và sau firewall**, phải trả lời theo thứ tự: **(1) request thực dùng flow nào và lúc nào, (2) tuple ở mỗi phía NAT là gì, (3) packet có xuất hiện tại ingress/egress đúng interface không, (4) log rule/action/counter có khớp flow không, (5) gói phản hồi có về đúng state owner và client không, (6) TCP/TLS/HTTP/gRPC đã hoàn tất giai đoạn nào?**. Chỉ dựa trên chuỗi bằng chứng ấy mới xác định nơi chặn và đề xuất thay đổi policy nhỏ nhất, thay vì chỉnh firewall theo phỏng đoán.

