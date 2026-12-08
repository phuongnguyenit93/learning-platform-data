# Theo dõi địa chỉ và cổng trước sau SNAT hoặc DNAT

## Mục tiêu học tập

Trong chương **NAT và conntrack** của mô-đun **NETWORK_TROUBLESHOOTING**, một lỗi mạng dễ bị chẩn đoán sai khi địa chỉ IP và cổng mà client gửi **khác** địa chỉ và cổng mà server nhận. Một TCP connection có thể thành công ở lớp client → gateway nhưng thất bại ở lớp gateway → backend; một bản capture ở hai interface có thể nhìn như hai luồng khác nhau dù đó là **cùng một phiên NAT**. Các báo cáo “server không thấy IP client”, “gói SYN đi nhưng SYN-ACK không về”, “đổi cổng bất thường”, “chỉ lỗi sau một thời gian idle” thường đòi hỏi đọc **NAT mapping và conntrack** theo cả hai chiều.

Bài học hướng dẫn theo dõi **IP nguồn, cổng nguồn, IP đích, cổng đích** trước và sau **SNAT** hoặc **DNAT**, giải thích cách kernel Linux/netfilter ghi trạng thái phiên và áp dụng phép chuyển dịch ngược ở chiều trả lời. Nội dung gắn với quy trình chẩn đoán từ **DNS → IP/routing → TCP/UDP → TLS → HTTP**, sử dụng log, công cụ đọc trạng thái và packet capture có giới hạn, không tự thay đổi cấu hình theo phỏng đoán.

Sau khi học, bạn có thể:

1. Đọc **5-tuple** (protocol, source IP:port, destination IP:port) để định danh một luồng và nhận ra phần nào thay đổi khi NAT.
2. Phân biệt **SNAT**, **DNAT**, **PAT/NAPT**, **MASQUERADE**, hairpin NAT và trường hợp dùng cả SNAT lẫn DNAT.
3. Vẽ **hai chiều** của một kết nối trước/sau NAT, bao gồm gói trả về đã được dịch ngược.
4. Đọc **conntrack original tuple, reply tuple, trạng thái và timeout**, tránh nhầm chúng với bốn trường địa chỉ trên một interface cụ thể.
5. Hiểu các điểm quan sát **ingress/egress, PREROUTING/POSTROUTING**, đường forward và local output trong netfilter.
6. Dùng `ip route`, `ss`, `conntrack`, `nft`/`iptables`, `tcpdump` và log firewall/LB theo phạm vi an toàn.
7. Nhận diện những lỗi có thể do **NAT mapping hết hạn, cạn cổng, conntrack table đầy, asymmetric routing, hairpin sai và packet capture thiếu**.
8. Viết báo cáo với bằng chứng theo **đúng flow, đúng chiều, đúng mốc thời gian** và điều kiện cần kiểm tra tiếp.

> **Nguyên tắc:** NAT thay đổi địa chỉ hoặc cổng của **gói IP**, không tự xác định DNS, TLS hoặc HTTP thành công. Nếu server không trả lời, phải xem địa chỉ/cổng mà server **thực sự nhận**, đường trả về và trạng thái phiên thay vì sửa rule NAT dựa trên một dòng ping hay log lỗi.

## 1. Bắt đầu từ 5-tuple: luồng nào đang được theo dõi?

Một TCP hoặc UDP flow thường được mô tả bằng năm thành phần:

~~~text
(protocol, source IP, source port, destination IP, destination port)

Ví dụ:
(tcp, 10.10.1.25, 51514, 203.0.113.20, 443)

Diễn giải:
10.10.1.25:51514  --TCP-->  203.0.113.20:443
~~~

Trong TCP, một kết nối được định danh theo các endpoint/transport và đi qua trạng thái SYN, ESTABLISHED, FIN/RST. Trong UDP, không có handshake TCP: một hệ thống conntrack có thể **tạo trạng thái theo datagram quan sát được** và sử dụng timer để nhận diện gói trả lời.

### 1.1. Địa chỉ nào là trước NAT?

Phải nói rõ **trước hay sau ở giao diện nào và theo chiều nào**. Ví dụ:

- **Phía LAN gateway:** `10.10.1.25:51514 → 203.0.113.20:443`.
- **Phía WAN gateway sau SNAT/PAT:** `198.51.100.5:40117 → 203.0.113.20:443`.
- **Gói trả lời từ Internet trước khi dịch ngược:** `203.0.113.20:443 → 198.51.100.5:40117`.
- **Gói trả lời sau khi gateway dịch ngược về LAN:** `203.0.113.20:443 → 10.10.1.25:51514`.

Một kết nối, nhưng các snapshot có **cặp endpoint khác nhau** trên hai phía NAT. Nếu chỉ so IP/cổng mà không biết vị trí capture, bạn có thể nhầm bốn snapshot này là bốn kết nối.

### 1.2. Phân biệt source port, destination port và stream ID

- **Source port** là cổng nguồn TCP/UDP của gói tại điểm quan sát; có thể bị PAT đổi.
- **Destination port** là cổng đích TCP/UDP; có thể bị DNAT/port forwarding đổi, ví dụ public 443 → private 8443.
- **TCP sequence/ACK** hoặc **HTTP/2 stream ID** là các trường khác; thay đổi cổng NAT **không đồng nghĩa** TCP sequence được reset hay HTTP/2 stream mới được tạo.
- **ICMP Echo** không có TCP/UDP source/destination port. Khi cần theo dõi ICMP qua NAT, công cụ có thể dùng identifier/type/code để tạo trạng thái theo implementation; không áp bảng 5-tuple TCP cho mọi giao thức.
- Với **IPv6**, nhiều mạng được định tuyến trực tiếp không dùng NAT; chỉ giả định NAT nếu hệ thống thực sự cấu hình. Cần xác định IPv4/IPv6 trước khi điều tra.

Các dải `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` trong bài là **địa chỉ phục vụ tài liệu**, không phải địa chỉ public production thực tế.

## 2. SNAT, DNAT, PAT và MASQUERADE khác nhau như thế nào?

| Cơ chế | Thuộc tính được thay | Trường hợp điển hình | Điều cần chú ý |
| --- | --- | --- | --- |
| **SNAT** | IP nguồn, đôi khi cả cổng nguồn | Máy LAN ra Internet qua IP egress chung | Server thấy IP/cổng đã dịch, không phải source gốc |
| **DNAT** | IP đích, đôi khi cả cổng đích | Public VIP:443 chuyển tới backend private:8443 | Backend thấy destination sau DNAT |
| **PAT/NAPT** | NAT có dịch cổng để phân biệt nhiều flows | Nhiều máy cùng dùng một public IP:port space | Cổng **có thể** đổi khi trùng hoặc theo chính sách |
| **MASQUERADE** | Biến thể SNAT thường dùng địa chỉ trên interface egress | Egress có IP động, gateway LAN | Địa chỉ nguồn phụ thuộc interface/trạng thái |
| **Hairpin NAT / NAT reflection** | Client nội bộ gọi public VIP rồi được chuyển về backend nội bộ | Cùng mạng dùng hostname public của service | Thường cần xét cả DNAT, đường trả và có thể SNAT |
| **Double NAT / CGNAT** | Hai hoặc nhiều lớp chuyển dịch | CPE → ISP CGNAT, WAN nhiều tầng | Mapping ở mỗi thiết bị khác nhau, cần theo dõi từng hop |

**SNAT ≠ luôn đổi cổng.** Một NAT có thể cố giữ source port nếu còn hợp lệ và không xung đột; PAT có thể chọn cổng mới. Vì thế, không lấy việc cổng không đổi làm bằng chứng “không có NAT”. **DNAT ≠ luôn đổi destination port**: có thể chỉ đổi IP mà vẫn giữ cổng 443.

**NAT ≠ load balancing proxy.** DNAT thường sửa header IP/transport rồi forward; một **reverse proxy L7** có thể chấm dứt TCP/TLS/HTTP phía client và tạo kết nối TCP khác tới backend. Với L7 proxy, phải phân tích **hai phiên**, không cố tìm một conntrack tuple duy nhất nối liền hai TCP connections độc lập.

## 3. Ví dụ SNAT/PAT: theo dõi đủ bốn điểm quan sát

Giả sử:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Client LAN A | `10.10.1.25:51514` |
| Gateway IP trên LAN | `10.10.1.1` |
| Gateway public egress | `198.51.100.5` |
| Server Internet B | `203.0.113.20:443` |
| Cổng do NAT chọn | `40117` |
| Giao thức | TCP |

### 3.1. Gói đi A → B

~~~text
Client A                       NAT Gateway G                         Server B
10.10.1.25:51514               public 198.51.100.5                    203.0.113.20:443
       |                                |                                      |
       | TCP SYN                       |                                      |
       | src=10.10.1.25:51514          |                                      |
       | dst=203.0.113.20:443          |                                      |
       |------------------------------>|                                      |
       |                                | SNAT: đổi nguồn                      |
       |                                | 10.10.1.25:51514                    |
       |                                |   → 198.51.100.5:40117              |
       |                                | TCP SYN                              |
       |                                | src=198.51.100.5:40117              |
       |                                | dst=203.0.113.20:443                |
       |                                |------------------------------------->|
~~~

Trong ví dụ, **source IP và source port đổi**; **destination IP và destination port giữ nguyên**.

| Điểm bắt gói | Source | Destination |
| --- | --- | --- |
| A: ngay trước gateway/NAT (LAN ingress) | `10.10.1.25:51514` | `203.0.113.20:443` |
| B: sau NAT (WAN egress) | `198.51.100.5:40117` | `203.0.113.20:443` |

Nếu PAT giữ nguyên port trong một flow khác, B có thể là `198.51.100.5:51514`; phải **đọc mapping thực tế**, không đoán port chỉ từ địa chỉ public.

### 3.2. Gói trả lời B → A

~~~text
Server B                              Gateway G                            Client A
   |                                      |                                    |
   | TCP SYN-ACK                          |                                    |
   | src=203.0.113.20:443                 |                                    |
   | dst=198.51.100.5:40117               |                                    |
   |------------------------------------->|                                    |
   |                                      | Dịch ngược mapping SNAT             |
   |                                      | đích public → đích nội bộ            |
   |                                      | src=203.0.113.20:443                |
   |                                      | dst=10.10.1.25:51514                |
   |                                      |-----------------------------------> |
~~~

| Điểm bắt gói | Source | Destination |
| --- | --- | --- |
| C: Internet → WAN ingress trước dịch ngược | `203.0.113.20:443` | `198.51.100.5:40117` |
| D: LAN egress sau dịch ngược | `203.0.113.20:443` | `10.10.1.25:51514` |

**Kết luận từ sơ đồ:** server B chưa từng thấy private source `10.10.1.25` trong kết nối này. Nếu backend access log ghi source `198.51.100.5`, đó **có thể là hành vi SNAT bình thường**, không tự chứng minh header bị giả mạo hay proxy làm sai.

### 3.3. Bảng đối chứng phải ghi đủ hai chiều

~~~text
SNAT A->B:
  Original forward: 10.10.1.25:51514  -> 203.0.113.20:443
  Translated out:   198.51.100.5:40117 -> 203.0.113.20:443

Reply B->A:
  Return at WAN:    203.0.113.20:443 -> 198.51.100.5:40117
  Restored at LAN:  203.0.113.20:443 -> 10.10.1.25:51514
~~~

Phép đo **chỉ trên WAN** không cho biết trực tiếp A là ai nếu không có conntrack mapping hoặc log tương ứng. Phép đo **chỉ trên LAN** không cho biết source public/port đã dùng. Đó là lý do cần ghép qua **thời gian, 5-tuple và NAT state**.

## 4. Ví dụ DNAT/port forwarding: theo dõi IP và cổng đích

Giả sử người dùng bên ngoài gọi public VIP:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Client ngoài X | `198.51.100.77:53000` |
| Public VIP tại gateway G | `203.0.113.10:443` |
| Backend private S | `10.20.0.8:8443` |
| Policy tại G | DNAT VIP:443 → S:8443 |
| Giao thức | TCP |

### 4.1. Gói đi client → VIP → backend

~~~text
Client X                          Gateway G                       Backend S
198.51.100.77:53000              VIP 203.0.113.10:443             10.20.0.8:8443
     |                                  |                                   |
     | SYN                              |                                   |
     | src=198.51.100.77:53000         |                                   |
     | dst=203.0.113.10:443            |                                   |
     |--------------------------------->|                                   |
     |                                  | DNAT destination:                 |
     |                                  | 203.0.113.10:443                 |
     |                                  |     → 10.20.0.8:8443             |
     |                                  | SYN                               |
     |                                  | src=198.51.100.77:53000          |
     |                                  | dst=10.20.0.8:8443               |
     |                                  |---------------------------------->|
~~~

| Điểm | Source | Destination |
| --- | --- | --- |
| A: WAN ingress trước DNAT | `198.51.100.77:53000` | `203.0.113.10:443` |
| B: LAN egress sau DNAT | `198.51.100.77:53000` | `10.20.0.8:8443` |

Ở ví dụ **DNAT-only**, source vẫn là IP thật của client X. Backend có thể thấy source đó ở tầng IP nếu packet đến trực tiếp và không có proxy/SNAT khác trên đường.

### 4.2. Gói trả lời backend → client

~~~text
Backend S                           Gateway G                       Client X
   |                                     |                                |
   | SYN-ACK                             |                                |
   | src=10.20.0.8:8443                  |                                |
   | dst=198.51.100.77:53000             |                                |
   |------------------------------------>|                                |
   |                                     | Dịch ngược DNAT ở chiều reply:   |
   |                                     | source backend → source VIP      |
   |                                     | src=203.0.113.10:443            |
   |                                     | dst=198.51.100.77:53000          |
   |                                     |-------------------------------> |
~~~

| Điểm | Source | Destination |
| --- | --- | --- |
| C: từ backend, trước reverse NAT | `10.20.0.8:8443` | `198.51.100.77:53000` |
| D: WAN egress sau reverse DNAT | `203.0.113.10:443` | `198.51.100.77:53000` |

Nếu backend trả lời **đi đường khác không qua gateway G**, client có thể nhận gói từ `10.20.0.8:8443` (thường không route được qua Internet) hoặc không có gói; **reverse DNAT không diễn ra tại G**. Đây là một nguyên nhân phổ biến của hiện tượng **SYN tới backend nhưng TCP handshake không hoàn tất**.

### 4.3. Cần kiểm tra return route của backend

Trên backend, hỏi:

- Route đến `198.51.100.77` sẽ đi qua G hay một gateway khác?
- Có policy routing, ECMP, VPN/VRF hoặc route tĩnh khiến SYN-ACK tránh G?
- G có thấy SYN tới và backend có gửi SYN-ACK không?
- Chặng return có SNAT/DNAT khác làm biến đổi flow?
- Conntrack entry trên G còn tồn tại khi gói trả lời đến không?

**Không sửa DNAT rule chỉ vì backend không thấy SYN-ACK đến client.** Kiểm tra **đường trả về** và state mapping trước.

## 5. Đọc conntrack original tuple và reply tuple trên Linux

**Conntrack** là cơ chế theo dõi trạng thái flow của netfilter/Linux và có thể lưu thông tin phục vụ NAT. Bản ghi thường bao gồm **original direction tuple** (phía khởi tạo theo cách conntrack nhìn flow) và **reply direction tuple** (phía trả lời mà conntrack dùng để ghép flow). Khi NAT được áp dụng, hai tuple **không nhất thiết là hai đảo chiều địa chỉ/port trực tiếp** của nhau.

### 5.1. Ví dụ conntrack cho SNAT

Bản ghi dưới đây là **output minh họa về cấu trúc**, không phải kết quả lệnh được chạy:

~~~text
tcp 6 431999 ESTABLISHED \
  src=10.10.1.25    dst=203.0.113.20 sport=51514 dport=443 \
  src=203.0.113.20 dst=198.51.100.5 sport=443   dport=40117 \
  [ASSURED] mark=0 use=1
~~~

Đọc từng phần:

| Trường | Diễn giải |
| --- | --- |
| `tcp 6` | Protocol TCP, số giao thức IP 6 |
| `431999` | Timeout còn lại theo đơn vị/kiểu hiển thị conntrack-tools, thay đổi theo thời gian |
| `ESTABLISHED` | Trạng thái TCP mà conntrack theo dõi, không tự chứng minh ứng dụng HTTP đã trả dữ liệu |
| Tuple 1 `src=10.10.1.25 dst=203.0.113.20 sport=51514 dport=443` | **Original tuple** theo hướng khởi tạo trước dịch SNAT ở ví dụ |
| Tuple 2 `src=203.0.113.20 dst=198.51.100.5 sport=443 dport=40117` | **Reply tuple**, khớp gói quay về public IP:cổng sau SNAT |
| `[ASSURED]` | Flag trạng thái/độ chắc chắn theo conntrack; tùy giao thức, không phải SLA bảo đảm dữ liệu |
| `mark=0 use=1` | Metadata phụ thuộc môi trường/phiên bản, không phải số bytes trao đổi |

**Lưu ý rất quan trọng:** tuple thứ hai của bản ghi **không phải** “gói mà server trả về sau reverse NAT trên LAN”. Nó mô tả hướng reply trong conntrack; khi gói reply đi qua G, NAT có thể dịch nó thành destination `10.10.1.25:51514` ở LAN egress.

### 5.2. Ví dụ conntrack cho DNAT

~~~text
tcp 6 431999 ESTABLISHED \
  src=198.51.100.77 dst=203.0.113.10 sport=53000 dport=443 \
  src=10.20.0.8     dst=198.51.100.77 sport=8443 dport=53000 \
  [ASSURED] mark=0 use=1
~~~

Cách đọc:

- **Original tuple**: client `198.51.100.77:53000` gọi VIP `203.0.113.10:443`.
- **Reply tuple**: conntrack ghép phản hồi từ backend `10.20.0.8:8443` tới client `198.51.100.77:53000`.
- Khi phản hồi rời WAN qua đúng gateway, reverse DNAT khiến IP/cổng nguồn trên wire trở thành VIP `203.0.113.10:443`.

Đừng đoán “hai tuple là hai phép NAT độc lập” hoặc “tuple thứ hai cho biết IP cuối cùng sau khi ra WAN”. Muốn biết gói tại một interface, phải xem capture ở interface đó và thứ tự các hook.

### 5.3. Cách suy luận tuple nào bị thay đổi

Đặt original và reply theo hai hướng đối ứng:

~~~text
Không NAT:
  Original: A:a -> B:b
  Reply:    B:b -> A:a

SNAT A:a -> P:p:
  Original: A:a -> B:b
  Reply:    B:b -> P:p

DNAT V:v -> S:s:
  Original: C:c -> V:v
  Reply:    S:s -> C:c
~~~

Trong trường hợp forwarding thông thường và một lần SNAT hoặc DNAT, khác biệt giữa cặp đối ứng giúp nhận ra chiều thay đổi. Tuy nhiên, **double NAT, hairpin, policy routing, conntrack zones, helpers hoặc proxy L7** có thể làm tình huống phức tạp hơn. Không chỉ nhìn một flag rồi bỏ qua dữ liệu trên wire.

### 5.4. Conntrack state không bằng TCP/application state

- Một flow mới được ghi nhận có thể mang trạng thái như **NEW**, **UNREPLIED** hoặc các trạng thái TCP đang theo dõi tùy công cụ và phiên bản.
- Một UDP flow có thể được conntrack theo dõi và trở thành **replied/assured** theo policy, dù **UDP không có TCP handshake**.
- TCP **ESTABLISHED** trong conntrack không chứng minh TLS handshake, HTTP status 200 hoặc backend business transaction thành công.
- **[UNREPLIED]** gợi ý conntrack chưa thấy gói trả lời phù hợp tại điểm đó, không tự kết luận gói không đến server.
- **[ASSURED]** là flag của conntrack, không cam kết zero packet loss hoặc application health.

Nếu không thấy conntrack entry, có thể flow **không qua đúng namespace/gateway**, connection đã timeout/evict, có offload/hardware NAT, vùng conntrack khác, rule NOTRACK, hoặc phép tìm kiếm sai tuple. **Không thấy trong một lệnh** chưa đủ kết luận gateway không NAT.

## 6. Thứ tự xử lý DNAT, routing và SNAT trong netfilter

Với **IPv4 forwarded traffic** qua một gateway Linux dùng netfilter NAT phổ biến:

~~~text
Ingress interface
    |
    v
PREROUTING: conntrack nhận biết flow; có thể DNAT
    |
    v
Routing decision (xem destination sau DNAT)
    |
    v
FORWARD: chính sách lọc forwarded traffic
    |
    v
POSTROUTING: có thể SNAT/MASQUERADE
    |
    v
Egress interface
~~~

**Điểm cốt lõi:**

- **DNAT thường diễn ra trước quyết định định tuyến** trong `PREROUTING` cho lưu lượng forwarded: gateway cần biết **destination sau DNAT** để chọn đường tới backend private.
- **SNAT thường diễn ra sau quyết định routing**, gần `POSTROUTING` trước khi rời egress interface.
- Các gói **phát ra từ chính gateway** đi qua đường **local OUTPUT** và các hook liên quan, không hoàn toàn giống forwarded traffic.
- NAT là **stateful** trong triển khai netfilter điển hình: phép chọn mapping thường được thiết lập khi flow bắt đầu, sau đó dùng conntrack để xử lý các gói tiếp theo và chiều trả về.

**Không đồng nhất** `PREROUTING` với “packet capture trước NAT” trong mọi ngữ cảnh kernel/bridge/tunnel. Tcpdump ở NIC ingress thường cho góc nhìn sớm của gói, còn egress sau khi forwarding thường cho gói đã được sửa, nhưng **offload, bridge, namespace, tunnel, interface ảo, XDP/TC và hardware acceleration** có thể thay đổi điểm quan sát. Xác minh vị trí hook thật khi kết quả có vẻ mâu thuẫn.

### 6.1. Chú ý rule selection và NAT mapping đã tồn tại

Trong stateful NAT, các gói sau của một connection đã có mapping thường đi theo mapping conntrack; việc **đổi rule NAT** không đảm bảo ngay lập tức thay mapping của mọi connection đang tồn tại. Đây là lý do thay rule trực tiếp để “test” có thể tạo kết quả không rõ ràng và ảnh hưởng phiên đang mở.

Trong bài này, chỉ đọc rules/counters; **không xóa conntrack entries, flush NAT tables hay restart firewall**. Nếu một can thiệp được chấp nhận, phải có baseline, owner, cửa sổ thay đổi và rollback.

## 7. SNAT và DNAT cùng xuất hiện: hai chiều mapping có thể khác cả bốn trường

Một gateway có thể vừa **DNAT public VIP tới backend**, vừa **SNAT source client** để đảm bảo backend trả lời qua gateway hoặc vì policy/hairpin.

Ví dụ:

| Thành phần | Giá trị |
| --- | --- |
| Client X | `198.51.100.77:53000` |
| Public VIP | `203.0.113.10:443` |
| Gateway source dùng cho backend | `10.20.0.1:61000` |
| Backend S | `10.20.0.8:8443` |

~~~text
Trước NAT (WAN ingress):
  TCP 198.51.100.77:53000 -> 203.0.113.10:443

Sau DNAT + SNAT (LAN egress tới backend):
  TCP 10.20.0.1:61000 -> 10.20.0.8:8443

Backend reply (LAN ingress):
  TCP 10.20.0.8:8443 -> 10.20.0.1:61000

Sau reverse SNAT + reverse DNAT (WAN egress):
  TCP 203.0.113.10:443 -> 198.51.100.77:53000
~~~

**Kết quả:** backend chỉ thấy source **gateway `10.20.0.1`**; client X thấy peer là **public VIP `203.0.113.10`**. Nếu ứng dụng backend cần IP client để làm audit, **NAT thuần không tự tạo HTTP X-Forwarded-For**. Muốn truyền danh tính/địa chỉ gốc có thể cần cơ chế riêng như **PROXY protocol** hoặc forwarding header do **trusted L7 proxy** tạo, với cấu hình phù hợp và đánh giá spoofing/trust boundary. Không tự tin cậy một `X-Forwarded-For` do client bên ngoài gửi.

### 7.1. Conntrack cho phép suy ra hai phép biến đổi

Bản ghi minh họa:

~~~text
tcp 6 431999 ESTABLISHED \
  src=198.51.100.77 dst=203.0.113.10 sport=53000 dport=443 \
  src=10.20.0.8     dst=10.20.0.1   sport=8443  dport=61000 \
  [ASSURED]
~~~

Từ tuple:

- **Original** cho biết client đã gọi public VIP và port trước NAT.
- **Reply** cho biết backend và endpoint mà backend trả về sau khi DNAT+SNAT.
- Gói thật ở WAN/LAN được suy bằng mapping và kiểm chứng bằng capture; **không coi tuple là bản chụp tại mọi interface**.

Khi cả source và destination đều đổi, việc ghép flow bằng cách **chỉ so IP nguồn** sẽ thất bại. Hãy dùng conntrack state + timestamp + protocol/ports và điểm capture tương ứng.

## 8. Hairpin NAT: vì sao client trong LAN gọi public VIP lại lỗi?

**Hairpin NAT (NAT reflection)** xảy ra khi client trong mạng nội bộ truy cập **public VIP** nhưng backend cũng ở trong phạm vi nội bộ.

Ví dụ:

~~~text
Client A:   10.20.0.25:50100
VIP:        203.0.113.10:443
Backend S:  10.20.0.8:8443
Gateway G:  10.20.0.1
~~~

### 8.1. Chỉ DNAT có thể làm đường trả bất đối xứng

~~~text
A -> G: 10.20.0.25:50100 -> 203.0.113.10:443
G -> S: 10.20.0.25:50100 -> 10.20.0.8:8443   (chỉ DNAT)
S -> A: 10.20.0.8:8443   -> 10.20.0.25:50100 (đi thẳng nếu cùng subnet)
~~~

Nếu S và A nằm trong cùng mạng L2, S có thể trả trực tiếp cho A **không đi lại qua G**, nên reverse DNAT không áp dụng. Client mong peer là VIP `203.0.113.10:443` nhưng nhận từ `10.20.0.8:8443`; TCP handshake có thể không khớp phiên.

### 8.2. Hairpin SNAT giữ đường trả qua gateway

Một thiết kế có thể SNAT chiều G→S:

~~~text
A -> G:
  10.20.0.25:50100 -> 203.0.113.10:443

G -> S (DNAT + SNAT):
  10.20.0.1:61000 -> 10.20.0.8:8443

S -> G:
  10.20.0.8:8443 -> 10.20.0.1:61000

G -> A (reverse NAT):
  203.0.113.10:443 -> 10.20.0.25:50100
~~~

Backend thấy IP gateway thay vì IP client. Đây là đánh đổi kỹ thuật, không phải **mọi hairpin NAT đều bắt buộc dùng SNAT**: thiết kế routing, subnet, policy và khả năng đảm bảo return path có thể khác. Phải xác định topology thực tế trước khi sửa rule.

### 8.3. Hairpin NAT và split-horizon DNS

Một mạng có thể dùng **split-horizon DNS** để client nội bộ phân giải hostname sang private VIP thay vì public VIP. Điều đó có thể tránh hairpin trong một số thiết kế, nhưng làm **đường đi của client nội bộ và bên ngoài khác nhau**. Khi điều tra, ghi DNS A/AAAA **thực trả cho mỗi client** và IP TCP/UDP thực kết nối. Không tự kết luận NAT bị lỗi khi hai nhóm máy nhận IP khác nhau do chính sách DNS đã được thiết kế.

## 9. Theo dõi NAT khi có nhiều lớp gateway hoặc CGNAT

Ví dụ client LAN ra Internet qua hai thiết bị:

~~~text
Client A:   10.10.1.25:51514
CPE egress: 100.64.1.10:45000
ISP CGNAT:  198.51.100.5:40117
Server B:   203.0.113.20:443

A -> CPE trước NAT:
  10.10.1.25:51514 -> 203.0.113.20:443
CPE -> ISP:
  100.64.1.10:45000 -> 203.0.113.20:443
ISP -> Internet:
  198.51.100.5:40117 -> 203.0.113.20:443
~~~

Dải `100.64.0.0/10` dành cho shared address space trong một số bối cảnh CGNAT. Ví dụ chỉ minh họa cấu trúc mapping. **Một conntrack table ở CPE không cho biết chắc cổng public do CGNAT chọn**; cần thông tin từ thiết bị ISP hoặc log được cấp phép.

Nếu điều tra một request từ public IP dùng chung, chỉ IP public **không đủ** xác định client bên trong: cần **thời điểm UTC chính xác, source port, destination IP/port, protocol và NAT mapping/log của từng hop**. Lưu ý vòng đời port reuse: cùng public IP:port có thể phục vụ flow khác ở thời điểm khác. Xử lý log định danh theo quy định bảo mật, không công bố dữ liệu thuê bao.

### 9.1. Bản đồ mapping theo từng chặng

| Hop | Source trước | Source sau | Destination có đổi? | Nguồn bằng chứng |
| --- | --- | --- | --- | --- |
| Client → CPE | `10.10.1.25:51514` | `100.64.1.10:45000` | Không, theo ví dụ | CPE conntrack/capture |
| CPE → ISP CGNAT | `100.64.1.10:45000` | `198.51.100.5:40117` | Không, theo ví dụ | ISP NAT logs khi được cấp phép |
| ISP → server | `198.51.100.5:40117` | Giữ nguyên | Không | Server packet/access log |

Khi thấy server báo source IP/cổng khác client, **đừng mặc định server log sai**; có thể là NAT nhiều tầng.

## 10. Lệnh đọc trạng thái Linux: không sửa rule trong bước đầu

Tất cả lệnh trong phần này nhằm **quan sát**. Quyền đọc NAT rules/conntrack thường cần đặc quyền; chỉ thực hiện trên gateway hoặc namespace được phép. Không chạy `conntrack -F`, `-D`, `nft flush`, thay `sysctl` hay thêm rule để “thử nhanh” trên production.

### 10.1. Xác định route, interface và địa chỉ

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Các interface và IP đang có (chỉ đọc).
ip -br address

# Cách host này chọn route tới IP đích minh họa.
ip route get 203.0.113.20

# Kiểm tra route đến client/backend ở các bước khác nhau.
ip route get 10.10.1.25
ip route get 10.20.0.8

# Các counters interface, đọc trên đúng NIC.
ip -s link show dev eth0
~~~

Nếu mạng dùng **VRF, policy routing, network namespace, containers, tunnel hoặc overlay**, một lệnh `ip route get` ở default namespace có thể không phản ánh quyết định routing của gói thật. Ghi **namespace, interface ingress/source, fwmark/VRF** và nguồn route phù hợp; không tự sửa default route.

### 10.2. Đọc các bộ đếm conntrack

~~~bash
# Trên Linux có nf_conntrack và các đường procfs/sysctl tương ứng.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Bộ đếm conntrack tổng nếu công cụ đã được cài và quyền cho phép.
sudo conntrack -S
~~~

`nf_conntrack_count` là số entry hiện tại; `nf_conntrack_max` là giới hạn bảng. Tỷ lệ count/max **không phải tỷ lệ mất packet**. Cần theo dõi sự thay đổi theo thời gian, thống kê `insert_failed`/`drop`/`early_drop` khi có, log kernel và hành vi tại flow cần điều tra. Tên/bộ đếm cụ thể tùy phiên bản và kernel; bảng có thể phân phối theo namespace/zone.

**Không tăng `nf_conntrack_max` chỉ vì một ảnh chụp count cao.** Phải xét memory, hash sizing, số flows/rate, timer, NAT port capacity và nguyên nhân tạo quá nhiều flow.

### 10.3. Tìm đúng entry theo tuple original

Trên các bản **conntrack-tools** hỗ trợ lọc original source/destination, ví dụ:

~~~bash
# Đọc các TCP entries từ client LAN tới một IP đích cụ thể.
# Đầu ra cần giới hạn theo flow/thời gian ở hệ thống thực.
sudo conntrack -L -f ipv4 -p tcp \
  --orig-src 10.10.1.25 --orig-dst 203.0.113.20
~~~

Nếu phiên bản đang dùng không hỗ trợ cùng cú pháp, xem `conntrack --help` rồi chọn bộ lọc tương đương. Đọc cả **original tuple** và **reply tuple**; nếu nhiều entries cùng IP, đối chiếu source/destination port, protocol và thời gian. Lệnh liệt kê bảng có thể tốn tài nguyên khi số entries lớn; **không dump toàn bảng liên tục** trên gateway quá tải.

Một số hệ thống không cài `conntrack` CLI nhưng vẫn có kernel conntrack; khi đó dùng telemetry/firewall UI hoặc log được phép, **không cài tool trực tiếp trên máy sự cố** nếu cần thay đổi package/đặc quyền.

### 10.4. Đọc NAT rules có phạm vi

Một số môi trường dùng nftables:

~~~bash
# Chỉ ví dụ khi thật sự tồn tại table 'ip nat'.
sudo nft list table ip nat
~~~

Hoặc môi trường dùng giao diện iptables:

~~~bash
# Chỉ đọc NAT policy/rules và counters, không đổi rule.
sudo iptables -t nat -S
sudo iptables -t nat -L -n -v --line-numbers
~~~

**Cảnh báo:** tên table/chain của nftables khác nhau theo hệ thống; `ip nat` trong ví dụ **không phải** table bắt buộc trên mọi gateway. `iptables` có thể là legacy hoặc wrapper tới nftables. Một thiết bị có thể dùng iptables, nftables, eBPF/TC, appliance offload hoặc NAT riêng của cloud; cần biết **thực tế dataplane nào áp rule**.

Chỉ đọc rule không đủ kết luận gói đã match: cần **counter tăng theo flow/thời gian**, conntrack entry, điểm capture và rule priority/policy. Rule rộng có thể chứa IP nội bộ/chi tiết bảo mật; không đăng nguyên output ra nơi công cộng.

### 10.5. Phân biệt host-local sockets và forwarded traffic

~~~bash
# Xem các TCP sockets thuộc đúng host đang chạy lệnh.
ss -tan
ss -tin
~~~

**`ss` trên gateway chủ yếu hiển thị các socket TCP/UDP của chính gateway**, không tự liệt kê mọi phiên forwarded đi qua NAT. Để xem forwarded flows, phải dùng **conntrack hoặc telemetry dataplane** tương ứng. Không thấy connection trong `ss` không chứng minh không có forwarded NAT traffic.

## 11. Packet capture hai phía: ghép gói trước và sau NAT

Để thấy mapping thật, cần đặt điểm đo **hai bên gateway** theo đúng direction; ghi giao diện, VLAN/VRF và giới hạn thời gian. Không phải lúc nào một pcap trên `any` cũng đủ: có thể trùng gói trên các interface, mất thông tin Ethernet và khó phân biệt trước/sau NAT.

### 11.1. Capture có giới hạn trên LAN ingress

Ví dụ theo luồng SNAT phần 3:

~~~bash
# Chỉ chạy khi được phép và LAN_IF thực là interface nhận từ A.
# Tối đa 15 giây hoặc 100 gói, snaplen ngắn.
sudo timeout 15 tcpdump -ni lan0 -c 100 -s 128 \
  'tcp and host 10.10.1.25 and host 203.0.113.20'
~~~

### 11.2. Capture có giới hạn trên WAN egress

~~~bash
# Sau SNAT, public source và cổng có thể khác.
# Đây là mapping giả định từ ví dụ, không phải giá trị mặc định.
sudo timeout 15 tcpdump -ni wan0 -c 100 -s 128 \
  'tcp and host 198.51.100.5 and host 203.0.113.20'
~~~

**Lưu ý:** nếu source NAT IP/port **chưa biết**, đừng hardcode cổng `40117` rồi kết luận không có packet khi lọc sai. Lấy mapping từ conntrack/log hoặc lọc cặp host phù hợp có giới hạn. Khi có nhiều flows đồng thời, lọc theo TCP flags, port và mốc thời gian để ghép chính xác.

### 11.3. Bốn điểm cần khớp

| Điểm | Giao diện/hướng | Source → Destination |
| --- | --- | --- |
| 1 | LAN ingress, gói đi trước SNAT | `10.10.1.25:51514 → 203.0.113.20:443` |
| 2 | WAN egress, gói đi sau SNAT | `198.51.100.5:40117 → 203.0.113.20:443` |
| 3 | WAN ingress, reply trước reverse SNAT | `203.0.113.20:443 → 198.51.100.5:40117` |
| 4 | LAN egress, reply sau reverse SNAT | `203.0.113.20:443 → 10.10.1.25:51514` |

Cùng logic áp dụng DNAT nhưng trường đổi là **destination ở chiều đi** và **source ở chiều reply**. Nếu cả SNAT+DNAT, cả hai endpoint có thể đổi.

### 11.4. Khi capture có vẻ không khớp conntrack

Những nguyên nhân cạnh tranh:

- Bắt **sai interface, namespace, VRF, VLAN, port mirror** hoặc traffic chạy qua tunnel.
- Một luồng đang dùng mapping cũ sau khi NAT rule thay đổi.
- NIC GRO/GSO/TSO, checksum offload, hardware forwarding/flow offload làm packet capture trông khác on-wire.
- Bản capture bị drop do CPU/buffer/SPAN oversubscription hoặc filter quá hẹp.
- Packet trên đường được TCP retransmit; timestamp và port của attempt khác bị ghép nhầm.
- Capture được lấy trước/sau hook không như người điều tra tưởng, hoặc NAT ở **một thiết bị khác**.
- Connection đi qua **proxy L7** nên thật ra là hai TCP connections độc lập.

Khi ghép TCP flow, đối chiếu thêm **TCP SYN/ACK sequence behavior, timing, flags, checksum trong ngữ cảnh offload**; NAT thông thường có thể chỉnh checksums do header thay đổi. Nhưng **TCP sequence tương tự không đủ** nếu có TCP proxy terminate connection. Với TLS/HTTP, packet capture thụ động còn bị giới hạn bởi mã hóa; ưu tiên conntrack/proxy logs khi cần.

### 11.5. Bảo vệ dữ liệu khi capture

Tcpdump có thể ghi IP nội bộ, cổng, DNS, hostnames và một phần payload/metadata nhạy cảm. Dùng `-c`, `timeout`, `-s` và filter hẹp; lưu trữ theo quyền truy cập/thời hạn của tổ chức, không chia sẻ pcap chứa token/cookie/PII. Không bật bắt gói toàn mạng dài hạn hoặc thay đổi offload trên production chỉ để “dễ nhìn NAT”.

## 12. NAT và kết nối UDP: mapping tồn tại bao lâu?

UDP không có handshake TCP, nên NAT/conntrack thường dựa vào **datagram và timer** để duy trì mapping. Nếu một ứng dụng gửi UDP mỗi vài phút nhưng NAT mapping hết hạn sớm hơn khoảng idle, chiều trả về có thể bị drop vì **không còn state**.

Ví dụ:

~~~text
T0   Client gửi UDP 10.10.1.25:55000 -> 203.0.113.20:5000
T0   Gateway SNAT -> 198.51.100.5:42000
T0.1 Server trả lời -> mapping còn, reply về client
T+N  Khoảng idle đủ làm mapping hết hạn (theo policy)
T+N+1 Server chủ động gửi tới public:42000
       Gateway không còn entry hoặc không có policy chấp nhận
       => có thể drop, không tự biết private client cũ
~~~

**Timeout cụ thể là giá trị cấu hình triển khai**, khác theo UDP unreplied/replied, NAT device và policy. Không dùng một con số cố định như “UDP NAT luôn 30 giây” cho mọi nền tảng.

Với QUIC, UDP/443 có cơ chế connection IDs, ACK, idle timeout và NAT rebinding/migration ở lớp QUIC. **QUIC Connection ID không phải cổng NAT** và một thay đổi source port có thể liên quan NAT rebinding, connection migration hoặc flow mới. Phải đọc application QUIC logs/transport metrics khi cần; conntrack chỉ theo dõi **UDP/IP mapping**, không tự xác nhận stream QUIC hoặc HTTP/3 thành công.

### 12.1. DNS và UDP bị trả lời từ nguồn khác

Một DNS query UDP từ client tới resolver có thể đi qua SNAT. Khi server/anycast/resolver forwarding trả lời từ IP/port khác với tuple mà conntrack kỳ vọng, stateful firewall/NAT có thể không ghép reply theo policy. Không kết luận “DNS resolver lỗi” chỉ vì client timeout; đối chiếu query ID, resolver IP:port thực, NAT mapping và reply source.

Một số hệ thống sử dụng DNS over TCP/TLS/HTTPS: trong trường hợp đó, cách theo dõi và timer khác. Ghi **giao thức và port thực**, không mặc định mọi DNS đều là UDP/53.

## 13. Khi nào NAT lỗi do cạn cổng hoặc bảng conntrack đầy?

### 13.1. Cạn nguồn cổng SNAT/PAT

Nhiều flows từ LAN cùng truy cập một server IP:port qua một public IP có thể cạnh tranh không gian source port mà NAT có thể dùng. Ví dụ các kết nối:

~~~text
10.10.1.25:51001 -> 203.0.113.20:443
10.10.1.26:51001 -> 203.0.113.20:443
10.10.1.27:51001 -> 203.0.113.20:443
...
SNAT source chung: 198.51.100.5:?????
~~~

NAT cần đảm bảo **các tuples sau chuyển dịch không xung đột** trong cùng bối cảnh kết nối. Vì vậy nó có thể đổi source port, phân phối nhiều public IP hoặc từ chối tạo mapping khi hết tài nguyên.

**Dấu hiệu có thể có:** chỉ một số connect mới thất bại, kết nối đang hoạt động vẫn ổn, lỗi tăng khi số outbound flows tới cùng destination lớn, NAT allocation errors/port usage cao. Tuy vậy, **không khẳng định cạn port từ số conntrack_count cao**: port pool và tổng state table là hai giới hạn khác nhau.

### 13.2. Bảng conntrack đầy

Khi số lượng entries tiến gần giới hạn và thêm flows mới không được cấp state:

- Kernel/firewall có thể ghi **table full/insert_failed/drop** tùy bản và policy.
- Kết nối mới có thể lỗi, trong khi flows đã có state vẫn tiếp tục.
- NAT mapping mới có thể không được tạo; không phải mọi gói không có state đều do một rule DNAT sai.
- Tốc độ tạo flows, timeout dài, scan/attack, ứng dụng retry không kiểm soát hoặc rò rỉ connections có thể góp phần.

**Cách kiểm chứng:** đo số entries, max, insert_failed/early_drop/drop theo thời gian, per-source/destination flow rate, memory và điểm bắt gói. Đối chiếu với cửa sổ lỗi; **không tự tăng max hoặc flush table** khi chưa có đánh giá memory/ảnh hưởng session.

### 13.3. Trùng cổng public không luôn nghĩa lỗi

Hai connections với **cùng source public IP:port nhưng destination khác nhau** có thể được phép trong một số chiến lược NAT tùy tuple uniqueness/policy. Vì vậy, không gọi tất cả port reuse là xung đột. Phải xác định **đầy đủ protocol + source/destination IP:port**, NAT type và state của thiết bị.

## 14. Routing bất đối xứng và NAT: gói đi được nhưng gói về mất

Conntrack trên gateway cần thấy **những gói liên quan** để xử lý reverse mapping. Khi return path vòng qua thiết bị khác, gói reply có thể không gặp state:

~~~text
Client X -> Gateway G1 (DNAT) -> Backend S
                               |
                               +---- reply qua Gateway G2 ----> Client X
                                     (G2 không có mapping của G1)
~~~

Các dấu hiệu:

- G1 thấy client SYN và forward tới S.
- S thấy SYN và gửi SYN-ACK.
- G1 **không thấy** SYN-ACK từ S.
- G2 có thể thấy SYN-ACK lạ, không có conntrack state tương ứng.
- Client không hoàn tất TCP handshake tới public VIP.

Các giả thuyết cần phân biệt:

- Backend default route/policy route khác tuyến mong đợi.
- HA firewall/LB active-standby không đồng bộ state hoặc active-active chia flow sai.
- ECMP không sticky/symmetric theo flow; overlay/VRF làm return path khác.
- SNAT hairpin thiếu khiến backend trả trực tiếp thay vì về gateway.
- NAT mapping hết hạn trước khi reply hoặc bị evict.
- Packet capture sai interface/thiếu dữ liệu.

**Không sửa route ngay.** Đầu tiên chứng minh bằng route lookup, conntrack mapping và capture ở **hai phía**; nếu cần đổi đường, phải xét toàn bộ lưu lượng, HA, session continuity và rollback.

## 15. NAT và firewall policy: có mapping không có nghĩa gói được phép

NAT và stateful filtering có liên hệ, nhưng **không đồng nghĩa**:

- **DNAT rule match** có thể đổi destination tới backend, nhưng **FORWARD filter** sau đó có thể DROP.
- **Conntrack entry tồn tại** không chứng minh packet đã đi tới server hay server đã trả application data.
- **Firewall ACCEPT ở một chain** không đảm bảo routing, interface, security group hoặc chain/thiết bị khác sẽ cho gói đi.
- **NAT rule counter tăng** không chứng minh mọi gói tiếp theo cùng flow đều đi qua rule; trong stateful NAT, mapping có thể được áp dựa trên conntrack.
- TCP **ESTABLISHED** trong conntrack không chứng minh TLS handshake, HTTP response, gRPC RPC thành công.

Ví dụ khi DNAT VIP:443 → S:8443:

~~~text
Ingress WAN packet:
  src=198.51.100.77:53000 dst=203.0.113.10:443

Sau DNAT:
  src=198.51.100.77:53000 dst=10.20.0.8:8443

FORWARD policy phải xét destination sau DNAT theo hook/flow phù hợp.
Nếu DROP ở FORWARD:
  conntrack/NAT có thể ghi nhận flow nhưng S chưa nhận SYN.
~~~

Cần biết rule/chains theo triển khai và cách matching pre/post NAT. Một rule chỉ ghi destination **VIP public** ở chain filter sau DNAT có thể không khớp như người viết tưởng; phải xem hiệu lực thực và ngữ cảnh netfilter, không chỉnh trong khi sự cố chưa đủ bằng chứng.

### 15.1. Conntrack zones, namespaces và state sync

Trong container, Kubernetes, VRF hoặc HA firewall, flow có thể được quản lý theo **namespace/zone/dataplane cụ thể**. Chạy `conntrack -L` ở host namespace không chắc thấy entries trong namespace khác; HA peers có thể cần đồng bộ state theo sản phẩm.

Nếu conntrack entry “biến mất”, kiểm tra trước **đúng thiết bị/namespace/zone, timeout và state sync**, thay vì suy NAT table bị xóa. Đừng thực hiện flush/clear sessions trên toàn HA cluster khi chưa được phê duyệt.

## 16. Mẫu quy trình 8 bước theo dõi địa chỉ/cổng

### Bước 1 — Xác định ứng dụng và điểm đo

Ghi service/URL/RPC, thời điểm UTC, nguồn client, IP thực sau DNS, IPv4/IPv6, transport TCP/UDP, cổng, VPN/VRF/namespace, gateway và hạ tầng proxy/LB.

### Bước 2 — Vẽ 5-tuple gốc của flow

Từ client hoặc capture tại ingress:

~~~text
Proto:
Src IP:port:
Dst IP:port:
TCP flags (nếu có):
Timestamp:
Interface/namespace:
~~~

Nếu tên hostname trả nhiều IP, phải ghi **IP thực được kết nối**; không lấy IP dự đoán từ DNS cache khác làm đích.

### Bước 3 — Tìm thiết bị thực sự chuyển dịch NAT

Đọc topology, route, NAT rules/telemetry và gateway ownership. Có thể có nhiều NAT hops hoặc proxy L7 terminate connections; đừng dựa tên folder/app để suy chỉ có một NAT.

### Bước 4 — Đọc original và reply tuple

Dùng `conntrack` hoặc NAT session UI/log với filter theo **đúng flow**. Ghi timeout, original/reply fields, NAT mapping/flags nếu hiển thị và thời điểm. Nếu không tìm thấy, kiểm tra đúng namespace/zone và timing trước.

### Bước 5 — Lập bảng bốn snapshot

Điền **before NAT forward, after NAT forward, before reverse NAT reply, after reverse NAT reply**. Với DNAT, tập trung destination chiều đi/source chiều về; với SNAT, tập trung source chiều đi/destination chiều về.

### Bước 6 — Đối chiếu capture và route hai chiều

Nếu cần, bắt gói giới hạn ở hai interface, cùng giờ UTC, đúng protocol/ports, xem SYN/SYN-ACK hoặc request/response tương ứng. Kiểm tra capture drop, offload, firewall policy và return route.

### Bước 7 — Đặt giả thuyết có thể bác bỏ

Ví dụ: “Server gửi SYN-ACK trực tiếp qua G2, không qua G1 nên reverse DNAT của G1 không được áp dụng.” Giả thuyết dự đoán **S có gửi SYN-ACK**, **G1 không thấy**, **G2 có thể thấy**. Nếu G1 thực sự thấy và dịch ngược SYN-ACK, giả thuyết này phải được sửa.

### Bước 8 — Không thay đổi cấu hình trước khi có baseline

Nếu cần sửa SNAT/DNAT, NAT timeout, route, state sync, pool hoặc firewall, ghi cấu hình cũ, owner, tác động, canary, tiêu chí xác minh, giám sát connections hiện có và rollback. NAT rule changes có thể không ảnh hưởng mappings đã có và có thể phá session hiện tại; không dùng flush làm “phép thử nhanh”.

## 17. Chín tình huống thực hành có lời giải

### Tình huống A — Backend ghi sai IP client sau SNAT

**Bối cảnh:** client `10.10.1.25` gọi API ngoài mạng qua gateway public `198.51.100.5`. Server log chỉ thấy `198.51.100.5`.

**Quan sát:** conntrack original source `10.10.1.25:51514`, reply destination `198.51.100.5:40117`; WAN capture khớp public source. **Kết luận:** backend thấy IP sau SNAT/PAT theo thiết kế, chưa có bằng chứng lỗi mạng. Nếu cần truy dấu client, dùng NAT log/telemetry hoặc cơ chế proxy đáng tin cậy phù hợp, không tin trực tiếp `X-Forwarded-For` bất kỳ.

### Tình huống B — DNAT VIP:443 tới S:8443 nhưng client timeout

Gateway thấy:

~~~text
WAN: 198.51.100.77:53000 -> 203.0.113.10:443 (SYN)
LAN: 198.51.100.77:53000 -> 10.20.0.8:8443   (SYN)
Backend: nhận SYN, gửi SYN-ACK
Gateway LAN: không thấy SYN-ACK
~~~

**Giả thuyết:** backend return path tránh gateway hoặc capture thiếu; chưa chắc DNAT sai vì SYN đã tới S. **Kiểm tra:** `ip route get` tới client ở backend, default route, policy/VRF, capture trên return path, state HA. Không tự đổi DNAT rule chỉ vì client timeout.

### Tình huống C — Hairpin NAT lỗi chỉ với client nội bộ

Client LAN gọi `api.example.test` phân giải public VIP, SYN đến backend sau DNAT nhưng SYN-ACK trả trực tiếp từ private backend cho client.

**Diễn giải:** phù hợp với **hairpin return-path asymmetry**. **Đối chứng:** WAN/client outside tới VIP thành công, LAN client tới private backend trực tiếp thành công; capture A/G/S chứng minh reply bỏ qua G. **Giải pháp có thể xem xét sau phê duyệt:** hairpin SNAT hoặc thiết kế route/split-DNS đúng nhu cầu, cân nhắc log client IP.

### Tình huống D — UDP hoạt động rồi mất sau idle

Một ứng dụng dùng UDP/5000 thiết lập luồng NAT, reply lúc đầu bình thường; sau 90 giây không traffic, server gửi datagram tới public mapping cũ nhưng gateway không còn state.

**Quan sát:** cần xác minh conntrack timeout/mapping eviction và flow source/destination. **Giả thuyết:** idle mapping đã hết, không phải DNS bất ổn. Đọc UDP timeout policy, app keepalive/QUIC behavior và NAT logs; không mở rộng idle timer toàn gateway trước khi đánh giá tài nguyên.

### Tình huống E — Conntrack table gần đầy, connection mới lỗi

Gateway `nf_conntrack_count` gần max, `insert_failed` tăng trong cùng cửa sổ, new outbound TCP connects lỗi, một số established flows vẫn hoạt động.

**Kết luận có điều kiện:** có dấu hiệu exhaustion ở conntrack state allocation; cần xác minh flow volume, rate, timeout, memory, NAT port capacity và nguyên nhân nguồn. Không khẳng định chỉ tăng max là cách sửa; không flush entries có thể làm đứt các phiên đang hoạt động.

### Tình huống F — Cùng public IP nhưng cổng khác nhau giữa hai request

Hai client LAN cùng truy cập `203.0.113.20:443`; WAN capture thấy `198.51.100.5:40117` và `198.51.100.5:40118`. Backend log ghi cả hai từ một public IP.

**Giải thích:** NAT/PAT phân biệt flows bằng tuple và có thể cấp cổng ngoài khác nhau. Không gọi việc đổi source port là lỗi TLS. Dùng thời điểm + protocol/source/destination/port + NAT log để ghép từng client.

### Tình huống G — Sau khi đổi rule, session cũ vẫn dùng mapping cũ

Admin thay SNAT policy trong cửa sổ thay đổi, nhưng các TCP connections đang hoạt động vẫn hiện source public cũ; connections mới theo policy mới.

**Diễn giải:** phù hợp với **stateful NAT giữ mapping của phiên đang tồn tại**. Không vội flush conntrack production để “ép áp rule” nếu chưa đánh giá tác động và quyền; dùng test flow mới/canary, theo dõi mapping cũ hết vòng đời.

### Tình huống H — Firewall cho DNAT nhưng backend không nhận SYN

Conntrack có original tuple đến VIP, DNAT mapping được tạo; rule counter FORWARD DROP tăng, backend capture không thấy SYN.

**Kết luận:** có bằng chứng hướng tới **filtering sau DNAT**; cần đọc đúng chain/hook/priority và match destination đã dịch. Không kết luận chỉ vì DNAT mapping tồn tại là toàn path được cho phép.

### Tình huống I — Internet backend nhận kết nối nhưng HTTPS vẫn lỗi

Client A qua SNAT tới `203.0.113.20:443`; TCP SYN/SYN-ACK thành công và conntrack ESTABLISHED, nhưng client báo `certificate verify failed`.

**Diễn giải:** NAT/TCP reachability đã có bằng chứng thành công; tiếp tục kiểm tra **SNI, certificate chain, SAN, trust store, thời gian hệ thống và TLS alert**. Không đổi SNAT port để “sửa SSL”; TCP ESTABLISHED không chứng minh TLS thành công.

## 18. Những lỗi suy luận phổ biến

### 18.1. “Reply tuple phải giống original tuple đảo chiều”

Không đúng khi có NAT. Với SNAT, reply destination có thể là public IP:port; với DNAT, reply source có thể là backend private IP:port. Chỉ đối chiếu sau khi đặt vào đúng direction và dịch ngược.

### 18.2. “NAT luôn thay source port”

Không đúng. NAT có thể giữ port nếu không xung đột và policy cho phép. Phải đọc mapping thực.

### 18.3. “Không thấy TCP session trong ss nên NAT không có phiên”

Không đúng. `ss` trên gateway liệt kê sockets của host, không phải tất cả forwarded flows. Dùng conntrack/NAT session telemetry.

### 18.4. “Ping VIP được nghĩa DNAT TCP/443 đúng”

Không đúng. ICMP và TCP/443 có rule, state và routing khác nhau. Một ping được trả lời bởi **chính gateway** có thể không hề đi tới backend DNAT.

### 18.5. “DNAT match là backend chắc chắn nhận gói”

Không đúng. Sau DNAT còn routing, filtering, tunneling, transport và return path. Cần capture egress/ingress.

### 18.6. “Conntrack ASSURED nghĩa HTTP 200”

Không đúng. ASSURED là flag của conntrack; TLS/HTTP/gRPC là các tầng khác.

### 18.7. “Client public IP xuất hiện trong backend log chứng minh không có proxy”

Không chắc. Có thể L4 DNAT giữ source, có PROXY protocol hoặc trusted L7 proxy ghi địa chỉ client trong field ứng dụng. Phải xác định trường log là **socket remote IP** hay **HTTP forwarded header**.

### 18.8. “Bất kỳ X-Forwarded-For đều cho biết IP gốc đáng tin”

Không đúng. Header do client gửi có thể bị giả mạo nếu không có trusted proxy boundary. NAT L3/L4 thuần không tự điền header HTTP.

### 18.9. “Chỉ một pcap trên WAN đủ tìm mất gói”

Không đủ. WAN capture cho địa chỉ đã dịch, nhưng cần mapping và đường LAN/backend để biết client và nơi reply bị mất. Kiểm tra capture drops/offload.

### 18.10. “Tăng nf_conntrack_max hoặc timeout luôn tốt”

Không chắc. Có thể làm tăng memory, kéo dài state rác và che port exhaustion. Phải xác định tài nguyên nào thiếu và vì sao.

## 19. Mẫu biên bản điều tra NAT/conntrack

~~~text
Incident ID / người ghi:
Thời gian UTC, cửa sổ lỗi, timezone của các log:
Ứng dụng, URL/RPC, triệu chứng gốc, HTTP/gRPC/TCP/UDP status:
Client thực (IP:port), server/vip theo DNS và IP chọn thực:
Protocol TCP/UDP/ICMP, IPv4/IPv6, 5-tuple ban đầu:
NAT topology/hops, namespace/VRF/zone, interface ingress/egress:
Có proxy terminate TCP/TLS không? Nếu có, ghi hai connections:
Original tuple conntrack:
Reply tuple conntrack:
Timeout và state của conntrack tại thời điểm:
SNAT source before -> after (IP:port):
DNAT destination before -> after (IP:port):
Forward trước NAT: source -> destination:
Forward sau NAT: source -> destination:
Reply trước reverse NAT: source -> destination:
Reply sau reverse NAT: source -> destination:
NAT rule hoặc policy đang hiệu lực và counter liên quan:
FORWARD/firewall policy/counters liên quan:
Routing ở gateway và return routing phía backend:
Mốc TCP SYN/SYN-ACK/ACK, UDP datagram/response:
TLS/HTTP/gRPC kết quả nếu đã hoàn thành transport:
Conntrack count/max, allocation/drop stats (nếu liên quan):
Source port/conntrack capacity và flow rate (nếu liên quan):
Capture point, interface, filter, snaplen, dropped packets:
Độ đồng bộ UTC giữa capture/log, NAT port reuse:
Quan sát E1/E2/E3 có nguồn và thời điểm:
Giả thuyết H1/H2; điều ủng hộ/bác bỏ:
Phép kiểm tra tiếp theo ít tác động:
Thay đổi được phép (nếu có), cấu hình cũ, canary, rollback:
Kết luận giới hạn theo flow/hop/thời gian:
~~~

**Ví dụ kết luận có căn cứ:**

> Trong khoảng 02:10:00–02:10:05 UTC, client `198.51.100.77:53000` gửi TCP SYN tới public VIP `203.0.113.10:443`. Conntrack tại G ghi original tuple đó và reply tuple từ `10.20.0.8:8443`; LAN capture xác nhận DNAT đã forward SYN tới backend S. Backend capture ghi SYN-ACK rời S, nhưng gateway G không thấy SYN-ACK trong cùng cửa sổ; hiện chưa xác định gói mất tại đường trả, route khác hay do capture thiếu. Bước tiếp là đối chiếu route và capture trên đường từ S về G. **Chưa có bằng chứng cần thay DNAT rule.**

Một báo cáo tốt phân biệt **“thấy ở điểm nào”** với **“được suy ra tại điểm khác”**, không chỉ in nguyên output conntrack mà không giải thích địa chỉ/cổng.

## 20. Bài tập tự đánh giá có đáp án

### Bài 1 — Đọc SNAT mapping

Client `10.10.1.25:51514` kết nối `203.0.113.20:443`; gateway SNAT thành `198.51.100.5:40117`. Server nhìn thấy source nào?

**Đáp án:** `198.51.100.5:40117`. Server không thấy `10.10.1.25:51514` ở IP/TCP source của kết nối đó.

### Bài 2 — Gói trả lời SNAT

Server gửi `203.0.113.20:443 → 198.51.100.5:40117` tới gateway. Sau reverse NAT, đích ở LAN là gì?

**Đáp án:** `10.10.1.25:51514`. Source server thường giữ `203.0.113.20:443` trong ví dụ SNAT-only.

### Bài 3 — Đọc DNAT

Client `198.51.100.77:53000` gọi VIP `203.0.113.10:443`, DNAT tới `10.20.0.8:8443` và **không có SNAT**. Backend thấy source/destination nào?

**Đáp án:** source `198.51.100.77:53000`, destination `10.20.0.8:8443`. DNAT đổi đích, không đổi source trong giả định này.

### Bài 4 — Reply của DNAT

Backend S gửi `10.20.0.8:8443 → 198.51.100.77:53000` qua đúng gateway. Sau reverse DNAT, source ngoài WAN là gì?

**Đáp án:** `203.0.113.10:443`, để client tiếp tục nhìn thấy peer là public VIP.

### Bài 5 — Phân biệt original/reply tuple

Conntrack ghi:

~~~text
orig:  src=10.10.1.25 dst=203.0.113.20 sport=51514 dport=443
reply: src=203.0.113.20 dst=198.51.100.5 sport=443 dport=40117
~~~

Đây phù hợp với SNAT hay DNAT?

**Đáp án:** phù hợp **SNAT/PAT** source `10.10.1.25:51514` → `198.51.100.5:40117` ở chiều đi. Reply tuple mô tả gói trả về public mapping, không phải snapshot đã dịch ngược tới LAN.

### Bài 6 — Cùng IP, khác source ports

Hai clients LAN dùng chung `198.51.100.5` ra server, bên ngoài thấy source ports 40117 và 40118. Đây có bắt buộc là lỗi không?

**Đáp án:** không. PAT có thể cấp cổng khác nhau để phân biệt flows. Cần xem đầy đủ 5-tuple và NAT logs.

### Bài 7 — Hairpin routing

Client và backend cùng subnet. Gateway chỉ DNAT public VIP sang private backend, backend trả trực tiếp cho client. Nguyên nhân TCP có thể lỗi là gì?

**Đáp án:** reply không đi qua gateway để **reverse DNAT**, nên source của SYN-ACK khác VIP mà client mong đợi. Xác minh bằng capture/route; hairpin SNAT hoặc thiết kế routing/split-DNS có thể được cân nhắc sau khi kiểm tra.

### Bài 8 — Conntrack ESTABLISHED nhưng HTTPS lỗi

Gateway conntrack hiển thị TCP ESTABLISHED, còn cURL báo TLS certificate verify failed. Nên sửa NAT không?

**Đáp án:** chưa. Transport đã có dấu hiệu nối được; điều tra **SNI, SAN, chain, CA trust, đồng hồ và TLS alert**, không đổi NAT theo suy đoán.

### Bài 9 — DNAT có entry nhưng không thấy backend SYN

Gateway có original/reply tuple và rule DNAT match, nhưng FORWARD DROP counter tăng. Có thể kết luận packet đã tới backend không?

**Đáp án:** không. Packet có thể bị lọc sau DNAT. Phải đọc đúng filter chain và capture egress/backend.

### Bài 10 — UDP reply sau idle

Một UDP flow từng hoạt động, nhưng sau thời gian idle lớn server gửi tới public source port cũ mà gateway không có conntrack entry. Giả thuyết đầu tiên?

**Đáp án:** **NAT mapping/conntrack state hết hạn** hoặc bị evict, nên không còn thông tin đích private cho reply. Kiểm tra timer thực tế, flow state, logs và ứng dụng, không mặc định NAT luôn có một timeout cố định.

### Bài 11 — Count gần max có phải cạn cổng?

`nf_conntrack_count` gần `nf_conntrack_max` nhưng không có dữ liệu source port usage. Có đủ khẳng định SNAT public port exhaustion không?

**Đáp án:** chưa. Conntrack table capacity và source port NAT pool là hai giới hạn khác nhau. Cần counters allocation/drop/insert_failed, tuple distribution và flow rate.

### Bài 12 — Hai lớp NAT

CPE chuyển `10.10.1.25:51514` thành `100.64.1.10:45000`, ISP CGNAT chuyển tiếp thành `198.51.100.5:40117`. Conntrack trên CPE có thể tự xác nhận port public cuối không?

**Đáp án:** không. CPE chỉ biết mapping tại hop của nó; phải đối chiếu log ISP CGNAT hoặc dữ liệu có quyền từ hop tiếp theo. Timestamp, protocol và full tuple cần để ghép.

## 21. Checklist chẩn đoán trước khi sửa NAT

- [ ] Đã xác định **đúng IP thực sau DNS, protocol, port, 5-tuple và thời gian UTC**.
- [ ] Đã biết có SNAT, DNAT, PAT, MASQUERADE, hairpin, double NAT hay proxy terminate connection.
- [ ] Đã ghi **source/destination trước và sau NAT** ở chiều đi.
- [ ] Đã ghi **source/destination trước và sau reverse NAT** ở chiều trả.
- [ ] Không coi conntrack reply tuple là gói sau reverse NAT ở mọi interface.
- [ ] Đã đối chiếu full original/reply tuples, timeout, state và đúng namespace/zone.
- [ ] Đã phân biệt forwarded flows trong conntrack với sockets host-local của `ss`.
- [ ] Đã xác định DNAT trước routing, SNAT sau routing trong forwarded netfilter path áp dụng.
- [ ] Đã kiểm tra firewall FORWARD/filter, route chiều đi và **return path** của backend.
- [ ] Nếu client nội bộ gọi public VIP, đã kiểm tra hairpin NAT và source IP backend thấy.
- [ ] Nếu lỗi xuất hiện sau idle, đã xem UDP/TCP conntrack timeout và NAT mapping age.
- [ ] Nếu chỉ lỗi khi tải cao, đã tách conntrack table exhaustion khỏi SNAT port pool exhaustion.
- [ ] Khi có nhiều NAT hops, đã map mapping theo từng thiết bị; không gán public port cuối cho CPE.
- [ ] Capture đã giới hạn gói/thời gian, đúng interface/hướng, có kiểm tra drop/offload.
- [ ] Đã phân biệt NAT/TCP thành công với TLS/HTTP/gRPC thành công.
- [ ] Không tự flush conntrack, đổi rule, restart firewall hoặc tăng max/timeout trước khi có bằng chứng.
- [ ] Nếu thay đổi được phép, đã có baseline, owner, tác động các sessions, canary và rollback.
- [ ] Kết luận nêu rõ flow/hop/chiều, điều đã thấy, giả thuyết cạnh tranh và phép thử tiếp.

**Kết luận bài học:** Khi theo dõi **SNAT**, hãy tìm thay đổi **source IP:port ở chiều đi** và destination được khôi phục ở chiều trả; với **DNAT**, hãy tìm thay đổi **destination IP:port ở chiều đi** và source được khôi phục khi trả về client. Conntrack ghi **original/reply tuples** để ghép trạng thái, nhưng chúng không thay thế packet capture tại các interface. Bằng cách so đủ bốn snapshot, kiểm tra route hai chiều, filter, conntrack lifetime và NAT resource constraints, bạn có thể xác định gói thất bại ở đâu mà không phải sửa SNAT/DNAT theo phỏng đoán.

