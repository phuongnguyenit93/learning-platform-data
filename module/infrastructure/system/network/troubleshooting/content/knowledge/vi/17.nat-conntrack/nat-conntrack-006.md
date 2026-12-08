# Chẩn đoán hairpin NAT và truy cập dịch vụ bằng địa chỉ công khai từ mạng trong

Một ứng dụng được công bố ra Internet bằng địa chỉ công khai `198.51.100.10`. Khách hàng ở ngoài công ty mở `https://app.lab.test` bình thường, nhân viên cùng LAN truy cập trực tiếp địa chỉ riêng `10.20.0.20` cũng thành công, nhưng khi nhân viên dùng **tên miền công khai** `app.lab.test` thì trình duyệt timeout. Vì sao một dịch vụ vừa hoạt động từ Internet vừa hoạt động bằng IP riêng lại không hoạt động **từ bên trong tới public IP của chính nó**?

Một giả thuyết cần kiểm là **hairpin NAT**, còn được gọi là *NAT loopback*, *NAT reflection* hoặc *NAT U-turn* tùy thiết bị và tài liệu. Khi client nội bộ gửi đến địa chỉ public được ánh xạ về server nội bộ, thiết bị NAT phải xử lý **chiều đi và chiều về** nhất quán. Nếu chỉ chuyển **địa chỉ đích** mà đường trả lời đi thẳng từ server về client, trạng thái kết nối có thể không khớp và ứng dụng thất bại. Nhưng không phải mọi lỗi truy cập public FQDN từ LAN đều là lỗi hairpin: DNS split-horizon, IPv6, proxy, ACL, VPN, CDN, cấu hình load balancer và TLS cũng có thể tạo triệu chứng tương tự.

Bài thuộc chương **NAT và conntrack** của module **NETWORK_TROUBLESHOOTING**. Cách tiếp cận là xác định triệu chứng, phạm vi ảnh hưởng, so DNS/IP/routing/TCP/TLS/HTTP, lấy bằng chứng từ packet capture, bảng connection tracking và log rồi **khoanh đúng chặng lỗi trước khi thay đổi cấu hình**.

> **Ví dụ đều giả lập.** `198.51.100.10`, `203.0.113.45` và tên miền `.test` dành cho mục đích minh họa, không phải endpoint có thể kiểm thực tế. Các địa chỉ RFC1918 `10.20.0.0/24` chỉ là topology phòng lab. Chỉ chạy lệnh trên mạng/thiết bị và dịch vụ được phép kiểm tra; các lệnh tham khảo là **đọc, quan sát hoặc yêu cầu GET được giới hạn**, không phải bản cấu hình có thể sao chép vào production.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả thế nào là **hairpin NAT** và vì sao client nội bộ gọi **public IP/FQDN** của server nội bộ tạo trường hợp đặc biệt.
2. Vẽ chính xác gói **trước và sau DNAT/SNAT**, giải thích tại sao đường hồi đáp cần đi qua thiết bị giữ trạng thái NAT.
3. Phân biệt **DNAT port forwarding**, **SNAT/MASQUERADE cho hairpin**, **conntrack**, routing, ACL, split DNS và TLS termination.
4. Thiết kế ma trận đối chứng từ LAN/VLAN khác/Internet tới private IP, public IP, FQDN và cổng dịch vụ mà không lẫn điều kiện đo.
5. Dùng `dig`/`Resolve-DnsName`, `ip route get`, `curl --resolve`, `ss`, `tcpdump`, `nft list`, `iptables -t nat -S`, `conntrack -L` và công cụ Windows để thu bằng chứng đúng tầng.
6. Phân biệt các dấu hiệu **SYN mất**, **SYN-ACK đi vòng**, **RST**, **conntrack không có entry**, **TLS cert mismatch** và **HTTP backend error**.
7. Chọn phương án kiến trúc đúng theo yêu cầu bảo mật, ghi nguyên nhân có chứng cứ và xác minh cả đường nội bộ lẫn Internet sau thay đổi.

## 2. Hairpin NAT là gì? Cùng một dịch vụ nhưng hai đường đi

### 2.1. Mạng giả lập

```text
                        Internet
                           |
                  External client
                  203.0.113.45
                           |
                     WAN / Firewall
                public IP 198.51.100.10
                           |
                 Router/NAT R1
                 LAN IP 10.20.0.1
                           |
            +--------------+---------------+
            |                              |
      Client nội bộ                  Web server
      10.20.0.30                     10.20.0.20:443

Public DNS: app.lab.test -> 198.51.100.10
Port forward: 198.51.100.10:443 -> 10.20.0.20:443
```

- **Client ở Internet** gửi tới `198.51.100.10:443`; router/firewall chuyển tiếp về server `10.20.0.20:443` theo quy tắc công bố dịch vụ.
- **Client nội bộ** truy cập `https://10.20.0.20` (bỏ qua kiểm TLS tên nếu dùng IP) có thể có đường L2 trực tiếp tới server; nó **không kiểm nghiệm** quy tắc port forwarding qua địa chỉ công khai.
- **Client nội bộ** truy cập `https://app.lab.test` có thể resolve tới `198.51.100.10` rồi gửi packet **vào router và quay ngược trở lại LAN**. Đây là luồng hairpin/U-turn nếu chính thiết bị NAT tiếp nhận và chuyển tiếp đúng kiểu đó.

Trong hình, client và server nằm **cùng subnet** `10.20.0.0/24`. Đây là tình huống làm lộ rõ yêu cầu duy trì đường hồi đáp qua NAT. Nếu client và server ở **hai subnet khác nhau** và routing bắt buộc đi qua cùng thiết bị NAT cả hai chiều, một cấu hình DNAT có thể hoạt động mà không cần cùng kiểu SNAT; phụ thuộc topology, định tuyến, stateful firewall và thiết bị. **Không có quy tắc “mọi hairpin đều phải SNAT” đúng cho mọi kiến trúc.**

### 2.2. Hai cách triển khai phổ biến

| Cách | Hành vi | Được dùng khi nào? |
|---|---|---|
| **Hairpin NAT/NAT reflection** | Client trong LAN truy cập public IP; gateway áp dụng translation phù hợp để forward đến private server và reverse trên gói trả về | Muốn giữ cách dùng một public FQDN/IP cho cả trong và ngoài |
| **Split-horizon DNS/split DNS** | Resolver nội bộ trả private IP của dịch vụ; resolver bên ngoài trả public IP | Có thể dùng để tránh U-turn qua public NAT cho ứng dụng nội bộ |
| **Reverse proxy/LB thống nhất** | Public FQDN dẫn đến proxy/VIP có đường tới server; chính proxy/LB kết thúc hoặc chuyển kết nối | Kiến trúc được thiết kế để phục vụ nhiều mạng và chính sách |
| **Truy cập qua địa chỉ riêng trực tiếp** | Client gọi private IP/server endpoint | Chỉ là phép thử reachability hoặc yêu cầu vận hành riêng; không nhất thiết giữ TLS hostname đúng |

Các cách trên có thể kết hợp. **Split DNS không “sửa” một hairpin rule sai**; nó thay **đường đi của client nội bộ** và có thể là giải pháp kiến trúc phù hợp nếu tất cả ứng dụng/nguồn cần được phục vụ đúng. Ngược lại, nếu app cố dùng literal public IP hoặc dùng DNS riêng, split DNS có thể không tác động.

### 2.3. “Đi ra rồi quay vào” không nhất thiết rời khỏi doanh nghiệp

Hairpin không đòi hỏi packet phải thực sự ra Internet rồi quay lại. Đôi khi router nhận packet có đích là địa chỉ WAN/public **trên interface LAN** và thực hiện DNAT/SNAT ngay trên cùng thiết bị, thậm chí cùng physical LAN interface. Vì vậy packet capture tại WAN của router **có thể không thấy** luồng hairpin dù nó đang được xử lý trên gateway. Không dùng “WAN capture không có packet” làm bằng chứng hairpin chưa hề tới router nếu packet được xử lý nội bộ.

## 3. Theo dõi packet: external port forwarding thông thường

Với một máy ngoài mạng:

```text
External client: 203.0.113.45:55000
Public VIP:      198.51.100.10:443
Private server:  10.20.0.20:443

1. WAN ingress:
   203.0.113.45:55000 -> 198.51.100.10:443

2. Router sau DNAT, LAN egress:
   203.0.113.45:55000 -> 10.20.0.20:443

3. Server reply hướng về gateway (vì đích 203.0.113.45 ở ngoài subnet):
   10.20.0.20:443 -> 203.0.113.45:55000

4. Router reverse NAT trên reply, WAN egress:
   198.51.100.10:443 -> 203.0.113.45:55000
```

Đây là đường đi thường gặp: server trả lời đích ngoài subnet qua default gateway/NAT, thiết bị NAT có trạng thái mapping và có thể **đảo ngược DNAT**. Không được suy cấu hình hairpin LAN từ việc truy cập bên ngoài thành công: nhiều router chỉ áp dụng port-forward cho packet đi vào **WAN**, không khớp packet có cùng public destination nhưng tới từ LAN.

Nếu dịch vụ đi qua **upstream NAT/CGNAT** hoặc public IP thuộc cloud LB/CDN chứ không phải trực tiếp của R1, packet có thể tới thiết bị khác; phải kiểm sơ đồ sở hữu địa chỉ trước khi suy router R1 có thể reflection.

## 4. Khi client và server cùng subnet: vì sao chỉ DNAT có thể thất bại?

### 4.1. Luồng không hoàn chỉnh nếu router chỉ đổi đích

Client nội bộ `10.20.0.30:53000` gửi TCP SYN tới `198.51.100.10:443`. Giả sử router nhận packet từ LAN và **chỉ áp dụng DNAT**:

```text
Client -> R1 (trước NAT):
  10.20.0.30:53000 -> 198.51.100.10:443 [SYN]

R1 -> Server (chỉ DNAT):
  10.20.0.30:53000 -> 10.20.0.20:443 [SYN]

Server thấy client 10.20.0.30 cùng subnet:
  gửi trực tiếp 10.20.0.20:443 -> 10.20.0.30:53000 [SYN-ACK]
  (không qua R1 để reverse translation)

Client đang chờ:
  198.51.100.10:443 -> 10.20.0.30:53000 [SYN-ACK]
Nhưng nhận:
  10.20.0.20:443 -> 10.20.0.30:53000 [SYN-ACK]
```

TCP stack của client không coi SYN-ACK từ `10.20.0.20` là phản hồi phù hợp của socket đang connect tới **`198.51.100.10`**. Client có thể drop hoặc phát RST theo trạng thái; tùy host/firewall/capture, bạn chỉ thấy SYN retransmission hoặc RST lạ. Đây là **asymmetric return path bỏ qua NAT**: router đã đổi đích trên chiều đi nhưng không nhìn thấy chiều về để đảo translation.

**Phân biệt quan trọng:** không chỉ hỏi “DNAT rule có match không?” mà phải hỏi **server trả về IP/port nào, theo route nào, NAT có thấy reply không?**

### 4.2. Luồng hoàn chỉnh khi hairpin có SNAT phù hợp

Một triển khai thường gặp tạo thêm source translation cho đúng lưu lượng hairpin. Ví dụ trên đường ra server, thiết bị dùng IP LAN của chính nó làm source:

```text
Client -> R1:
  10.20.0.30:53000 -> 198.51.100.10:443

R1 -> Server, sau DNAT + SNAT:
  10.20.0.1:61000 -> 10.20.0.20:443

Server -> R1, vì source dịch là 10.20.0.1:
  10.20.0.20:443 -> 10.20.0.1:61000

R1 -> Client, sau reverse NAT:
  198.51.100.10:443 -> 10.20.0.30:53000
```

Cổng `61000` chỉ là giá trị **minh họa**; NAT có thể giữ cổng nguồn khi không bị xung đột hoặc thay đổi theo chính sách. Điểm mấu chốt là **server gửi lại qua R1**, router còn state để phục hồi tuple mà client đang chờ.

| Điểm quan sát | Source IP:port | Destination IP:port |
|---|---|---|
| Client egress | `10.20.0.30:53000` | `198.51.100.10:443` |
| NAT ingress LAN | `10.20.0.30:53000` | `198.51.100.10:443` |
| NAT egress tới server | `10.20.0.1:61000` | `10.20.0.20:443` |
| Server trả về | `10.20.0.20:443` | `10.20.0.1:61000` |
| NAT egress về client | `198.51.100.10:443` | `10.20.0.30:53000` |

Lưu ý SNAT khiến server thấy **IP gateway thay vì IP gốc của client**. Điều này có thể ảnh hưởng audit, rate limiting, ACL theo nguồn, session affinity và chính sách ứng dụng. Không được coi SNAT là biện pháp miễn phí; hãy xác định yêu cầu lưu IP nguồn và kiến trúc LB/reverse proxy trước khi đề xuất.

### 4.3. DNAT và SNAT hoạt động theo điều kiện, không theo “mọi gói”

Một rule reflection tốt thường cần giới hạn **nguồn nội bộ được phép**, **public destination/port đã công bố**, **dịch vụ private đúng đích**, **interface/zone/VRF** và **đường đi hợp lệ**. Nếu SNAT quá rộng, các kết nối nội bộ khác có thể bị che source IP, làm mất thông tin an ninh hoặc tạo truy cập ngoài ý muốn. Nếu DNAT chỉ match `iifname wan`, packet từ LAN sẽ không được dịch dù port-forward từ Internet vẫn tốt.

Một số firewall có tính năng **NAT reflection** dạng GUI tự sinh DNAT/SNAT tương ứng; một số thiết bị dùng policy NAT, central SNAT hoặc proxy thay vì các chuỗi netfilter. Do đó kiểm **packet sau chuyển đổi** và NAT session/flow table hữu ích hơn đoán cấu hình cụ thể từ tên tính năng.

## 5. Connection tracking (conntrack) liên quan gì?

### 5.1. NAT không chỉ sửa header của một packet

NAT stateful cần giữ ánh xạ kết nối/luồng để gói chiều về được dịch ngược nhất quán. Trong Linux netfilter, **conntrack** theo dõi traffic theo tuple, trạng thái giao thức, timeout và khi NAT được áp dụng thì có thông tin translation liên quan.

```text
Flow gốc (client nhìn thấy):
  10.20.0.30:53000 -> 198.51.100.10:443 TCP

Gói forward sau hairpin translation:
  10.20.0.1:61000 -> 10.20.0.20:443 TCP

Gói trả lời tại server:
  10.20.0.20:443 -> 10.20.0.1:61000 TCP

Gói trả lời sau reverse translation:
  198.51.100.10:443 -> 10.20.0.30:53000 TCP
```

Tùy kernel/toolchain, `conntrack -L` trình bày **original tuple, reply tuple, state, flags** theo mô hình nội bộ. Đừng kỳ vọng bảng đó in ra **chính xác từng giai đoạn packet** như sơ đồ trên; các trường original/reply và các địa chỉ sau NAT phải được đối chiếu capture. Đặc biệt khi có nhiều tầng NAT, thông tin của conntrack trên một gateway chỉ phản ánh trạng thái **của gateway đó**.

### 5.2. Những trạng thái thường thấy

| Hiện tượng | Cách hiểu có điều kiện |
|---|---|
| TCP SYN xuất hiện và entry `SYN_SENT` / `[UNREPLIED]` | Conntrack thấy một chiều, chưa có phản hồi phù hợp; cần kiểm có forward thật không |
| Reply traffic đến và entry chuyển state | Thiết bị thấy thêm chiều về; chưa tự chứng minh app/TLS/HTTP thành công |
| TCP `ESTABLISHED` / `[ASSURED]` | Conntrack có bằng chứng trạng thái theo implementation, không thay cho xác nhận nghiệp vụ |
| Entry bị thiếu khi client thử | Có thể traffic không qua thiết bị, rule bypass/offload/notrack, timeout, quota hoặc lệnh đọc sai namespace/zone |
| Entry tồn tại nhưng client timeout | Có thể translation/route/policy sai, response không về, firewall drop hoặc app không phản hồi |
| Bảng conntrack gần/đạt giới hạn | Có nguy cơ tạo kết nối mới thất bại, nhưng cần counters/log và điều kiện tải thực tế |

**Conntrack không đồng nhất với firewall allow.** Một packet có thể đã tạo/khớp trạng thái rồi vẫn bị rule filter loại, hoặc traffic được xử lý bởi hardware offload, policy riêng. Ngược lại, một rule NAT có counter tăng chưa chứng minh hoàn tất bắt tay TCP, TLS hay HTTP.

### 5.3. First-packet matching và conntrack lifetime

Trong nhiều triển khai stateful NAT, quyết định NAT cho **gói đầu của flow** được dùng để thiết lập ánh xạ cho các packet tiếp theo. Khi vừa sửa NAT rule, một flow cũ đang còn state có thể tiếp tục theo mapping cũ, khiến phép thử nhìn như “rule mới không tác dụng”. Không xóa sạch conntrack table để ép kết quả trên hệ thống đang phục vụ: thao tác ấy có thể ngắt nhiều kết nối. Thay vào đó, quan sát **một kết nối mới được phép thử**, ghi tuple và thời điểm, đối chiếu session entry mới.

UDP không dùng TCP handshake; conntrack ước lượng trạng thái và timeout theo cách khác. Với DNS, QUIC/UDP443 hoặc VoIP, **không thấy SYN không phải lỗi**; phải đọc UDP request/response và timeout/session theo giao thức.

## 6. Phân biệt triệu chứng trước khi đổ lỗi cho hairpin

| Quan sát | Giả thuyết ưu tiên | Bằng chứng phân biệt |
|---|---|---|
| External→public OK, internal→private OK, internal→public timeout | Hairpin translation/routing/ACL, DNS và proxy | Cố định public IP, capture client/NAT/server |
| Internal FQDN lỗi nhưng cố định public IP lại OK | DNS/AAAA/split view/cache/DoH | So resolver, answer A/AAAA và IP thực |
| Internal→public có TCP SYN-ACK nhưng TLS báo cert lỗi | TLS SNI, cert/chain/clock, TLS terminator | Đọc TCP handshake, cert được phục vụ, verify error |
| Internal→public TCP RST tức thì | Firewall active reject, listener/VIP, default local service | Xác định bên phát RST bằng capture nhiều điểm |
| Server nhận SYN từ client private và trả thẳng client | DNAT-only với reply bypass NAT cùng subnet | Capture server egress và NAT ingress reply |
| Server chỉ thấy source IP gateway, client kết nối được | SNAT hairpin đang được áp | Xem NAT translation, app log/source-IP requirement |
| Internal→public lỗi chỉ ở TCP/443, UDP/443 OK | Port/protocol-specific NAT/policy, HTTP3 routing | Thử đúng TCP/UDP và endpoint riêng |
| Internal→public chỉ lỗi một VLAN | NAT policy theo nguồn, gateway/VRF, DNS view | Ma trận nhiều VLAN, route/NAT log |
| Internal→public chỉ lỗi sau thời gian idle | NAT/conntrack timeout, keepalive, session re-use | So conntrack lifetime, packet return, app logs |
| Chỉ HTTPS qua proxy lỗi, direct OK | Proxy/DNS/inspection và TLS chặng khác | Xác định IP/port thực sự client kết nối |

Lỗi **hairpin thực** cần bằng chứng packet nhằm tới **public endpoint** từ phía trong và mapping/đường hồi đáp xử lý không đúng kỳ vọng. Nếu FQDN đã được split DNS trả private IP và client dùng private IP, luồng đó **không kiểm NAT hairpin**, dù ứng dụng vẫn hoạt động hoặc lỗi vì lý do khác.

## 7. Lập ma trận đối chứng trước khi kiểm NAT

Các nguồn và đích phải được phân biệt: **FQDN** có thể trỏ public IP ở ngoài, private IP ở trong; cùng một client cũng có thể dùng proxy hoặc IPv6 khiến thực tế không đi qua NAT IPv4.

| Nguồn \ Phép thử HTTPS cùng FQDN/SNI | Qua public IPv4 `198.51.100.10` | Qua private IPv4 `10.20.0.20` |
|---|---|---|
| External E1, không VPN | OK HTTP 200 | Không định tuyến/không áp dụng |
| Client A `10.20.0.30` cùng subnet server | FAIL-TCP, SYN timeout | OK HTTP 200 |
| Client B `10.30.0.40` ở subnet khác | OK HTTP 200 | OK HTTP 200 |

**Đây là ma trận giả lập, không phải đặc tính mặc định của thiết bị NAT.** Mẫu cùng subnet lỗi qua public IP gợi ý reflection hoặc đường về bypass NAT. Nhưng chỉ kiểm một host không đủ để kết luận tất cả LAN bị lỗi; thêm máy nguồn cùng VLAN, VLAN khác và một host ngoài **thực sự** (không VPN).

Mỗi ô cần ghi: timestamp, IP nguồn và source port, DNS A/AAAA, router/VRF/proxy, IP đích thực tế, TCP/UDP port, HTTP method/path, TLS SNI, số phép thử và **bước đầu tiên thất bại**. Không đánh dấu `FAIL-TLS` nếu TCP SYN còn chưa nhận SYN-ACK. Với connection pooling/HTTP2, 20 HTTP request có thể chỉ thuộc một TCP flow.

### 7.1. Ghi mẫu một phép thử

```text
INC-HAIRPIN-006 (mô phỏng)
Time:         2026-12-08T10:00:00+07:00
Client:       10.20.0.30, LAN-A, no VPN
FQDN:         app.lab.test
Resolved:     A 198.51.100.10; AAAA none
Transport:    TCP/443, new connection
TLS SNI:      app.lab.test
HTTP:         GET /health, cert verification enabled
Result:       5/5 TCP connect timeout via public IPv4
Control:      5/5 HTTP 200 via private IPv4, same hostname
External:     5/5 HTTP 200 from authorized outside host
Unknown:      drop location / reverse NAT
```

Số lần và kết quả chỉ là ví dụ; thực tế cần giữ raw evidence của từng ô. Nếu bên ngoài thành công còn bên trong thất bại, có thể là **rule chỉ khớp WAN ingress**, **lọc LAN→LAN**, **reply path trực tiếp** hoặc **DNS/proxy**. Ma trận giúp chọn capture, không tự trả lời nguyên nhân.

## 8. Phân biệt DNS với hairpin NAT

### 8.1. Hỏi đúng resolver và quan sát IP thật

```bash
# Chỉ dùng khi resolver lab đã được cấu hình tại các IP ví dụ
dig @10.20.0.53 app.lab.test A +time=2 +tries=1 +comments +stats
dig @10.20.0.53 app.lab.test AAAA +time=2 +tries=1 +comments +stats

# Hệ điều hành và route IPv4 hiện tại
getent ahosts app.lab.test
ip -4 route get 198.51.100.10
```

Nếu client LAN nhận `10.20.0.20` từ split DNS và kết nối thẳng server, nó **không đi vào hairpin IPv4**. Nếu lại có AAAA public IPv6, client hoặc trình duyệt có thể chọn IPv6 trước; kết quả TCP/443 qua IPv6 không nói gì về NAT IPv4. Resolver của `dig` cũng có thể khác cache, hosts file, DoH hoặc policy DNS của ứng dụng.

**Chứng minh hairpin cần chốt IP public thực sự được client sử dụng**, không chỉ biết tên miền công khai xuất hiện trên thanh địa chỉ.

### 8.2. Ép IP nhưng vẫn giữ Host/SNI và xác thực

```bash
# Thử public IP từ máy trong LAN, giữ hostname và TLS verification
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:198.51.100.10 \
  https://app.lab.test/health

# Thử IP riêng với cùng hostname/SNI và path
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.20.0.20 \
  https://app.lab.test/health
```

Nếu chỉ dùng `https://10.20.0.20`, tên trong URL/SNI khác và chứng thư thường không có SAN cho IP riêng, gây lỗi TLS không liên quan NAT. `--resolve` giúp giữ hostname và cố định IP cho phép so. Tuy nhiên **forward proxy** có thể khiến client kết nối proxy thay vì public/private IP theo tham số; phải đọc `curl -v`, proxy environment và packet capture trước khi diễn giải. Không dùng `-k` hoặc tắt proxy trái chính sách để làm kết quả đẹp.

### 8.3. Split DNS có thể tránh hairpin nhưng cần thiết kế

Resolver nội bộ có thể trả private IP cho FQDN, trong khi resolver Internet trả public IP. Cách này tránh đi vòng NAT khi ứng dụng ở mạng nội bộ nhưng **thay đổi đường truy cập**, có thể bypass WAF/reverse proxy, access logging, ACL hoặc TLS termination bắt buộc. Client dùng literal public IP, DoH riêng hoặc nhiều view VPN cũng có thể không hưởng lợi.

Giải pháp split DNS phải do chủ ứng dụng/mạng/an ninh duyệt, bảo đảm cùng FQDN/SNI, chức năng, quyền truy cập và khả năng hồi quy. **Không tùy tiện sửa public DNS hay bỏ bảo vệ DNS rebinding** chỉ để thấy nội bộ truy cập được.

## 9. Linux client: kiểm route, TCP handshake và địa chỉ phản hồi

```bash
ip -br addr
ip -4 route
ip -4 rule
ip -4 route get 198.51.100.10
ip neigh show

# Socket ở thời điểm phép thử
ss -nt state syn-sent
ss -nt state established

# Chỉ kiểm TCP connect; chưa kiểm TLS/HTTP
nc -vz -w 4 198.51.100.10 443

# Theo dõi SYN/SYN-ACK/RST và địa chỉ nguồn thực của phản hồi
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and port 443 and (host 198.51.100.10 or host 10.20.0.20)'
```

Lệnh `ip route get` cho biết hướng đi dự kiến từ **máy chạy lệnh**, không cho biết thiết bị kế tiếp đã DNAT/SNAT hay chưa. `nc` thành công chỉ nói TCP handshake thành công. `ss` có thể bỏ lỡ trạng thái SYN-SENT vì snapshot quá muộn. Đừng mặc định interface là `eth0` khi có bond, WLAN, VPN, container hoặc VLAN.

Ba quan sát cần phân biệt:

- SYN tới `198.51.100.10:443` bị retransmit, không có reply: **chưa xác định** chiều đi hay về lỗi.
- Server private `10.20.0.20:443` trả trực tiếp SYN-ACK cho client đang gọi public IP: nghi **DNAT-only với return bypass**, cần capture server/router.
- Client nhận SYN-ACK từ đúng public IP rồi gửi ACK/TLS ClientHello: TCP hairpin **có dấu hiệu hoạt động**; nếu app lỗi tiếp thì kiểm TLS/HTTP.

Ping/traceroute tới public IP là phép thử ICMP/TTL riêng. ICMP có thể bị chặn/rate-limit hoặc public IP được xử lý như địa chỉ local của router; kết quả không đủ để kết luận rule TCP/443 có hiệu lực.

## 10. Windows client: phân biệt cổng TCP và dịch vụ HTTPS

```powershell
Get-NetIPConfiguration
Get-NetRoute
Get-DnsClientServerAddress
Resolve-DnsName -Name app.lab.test -Type A
Resolve-DnsName -Name app.lab.test -Type AAAA

# Thử TCP connect qua public và private IP
Test-NetConnection -ComputerName 198.51.100.10 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.20.0.20 -Port 443 -InformationLevel Detailed

# Thử HTTPS có giữ SNI/hostname khi curl.exe hỗ trợ --resolve
curl.exe -4 -v --connect-timeout 4 --max-time 15 --resolve app.lab.test:443:198.51.100.10 https://app.lab.test/health
curl.exe -4 -v --connect-timeout 4 --max-time 15 --resolve app.lab.test:443:10.20.0.20 https://app.lab.test/health

Get-NetTCPConnection -RemotePort 443 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
```

`TcpTestSucceeded=True` chỉ cho biết TCP/443 đã kết nối được tới điểm trả lời, không xác nhận chứng thư/TLS/HTTP. Windows Wireshark/Npcap hoặc Packet Monitor có thể dùng capture theo chính sách và quyền hiện hành; cần giới hạn phạm vi để tránh ghi payload hoặc dữ liệu nhạy cảm. Không reset adapter, flush cache hay tắt firewall trước khi giữ baseline.

## 11. Router/firewall Linux: kiểm DNAT, SNAT, filter và conntrack

**Chỉ dùng quyền hợp lệ; dưới đây là lệnh đọc, không phải lệnh sửa cấu hình.** Thiết bị riêng của nhà cung cấp hoặc cloud NAT có hệ thống policy/log khác; không áp đặt semantics netfilter lên mọi router.

### 11.1. Xem NAT và route trên nftables

```bash
# Liệt kê, không thay rule (có thể cần quyền quản trị)
sudo nft list ruleset
ip -br addr
ip -4 route
ip -4 rule

# Conntrack tools khi đã cài trên thiết bị
sudo conntrack -L -p tcp
sudo conntrack -S
```

Đọc cùng topology:
- DNAT tới private server có match packet từ **LAN ingress** hay chỉ `iifname wan`?
- Sau khi đổi destination, router có forward về `10.20.0.20` đúng interface/zone không?
- Có SNAT thích hợp cho **client cùng subnet server** để bảo đảm reply qua R1 không?
- Firewall có cho **LAN→LAN/hairpin path** theo zone và stateful policy không?
- Conntrack có ghi original/reply tuple tương ứng và nhận reply không?

`nft list ruleset` có thể tiết lộ cấu trúc mạng; tránh chia sẻ nguyên file cấu hình ngoài phạm vi vận hành. Kernel/hardware flow offload có thể làm counter/capture tại CPU thiếu gói. Một rule DNAT có hit counter **không chứng minh** handshake/TLS hoàn tất.

### 11.2. Khi thiết bị dùng iptables hoặc frontend tương thích

```bash
sudo iptables -t nat -S
sudo iptables -t nat -L -n -v
sudo iptables -t filter -S
sudo iptables -t filter -L -n -v

# Lệnh đọc, không xóa conntrack state
sudo conntrack -L -p tcp
sudo conntrack -S
```

Một số hệ thống dùng `iptables-nft`, policy routing, namespace hoặc mạng container/k8s có thêm lớp translation. Cần biết thiết bị thật nào giữ NAT state. **Không chạy** `iptables -F`, `nft flush ruleset`, `conntrack -F`, reset firewall hay thay `MASQUERADE` để “test”; các thao tác ấy có thể phá hàng loạt phiên đang hoạt động.

### 11.3. Ý nghĩa một entry conntrack

Ví dụ hiển thị rút gọn, **không đại diện mọi kernel**:

```text
tcp ... SYN_SENT src=10.20.0.30 dst=198.51.100.10 sport=53000 dport=443 [UNREPLIED] ...
```

Các dòng thường chứa original direction, reply tuple, state, timeout và có thể thông tin NAT/zone. Không mặc định thứ tự trường in ra tương đương packet trên từng interface. `UNREPLIED` chỉ cho biết conntrack **chưa quan sát phản hồi phù hợp**; server có thể chưa nhận SYN, reply đi ngoài router hoặc thiếu capture đúng flow. `ESTABLISHED`/`ASSURED` không tự chứng minh HTTP 200.

Nếu không có entry, kiểm đúng network namespace, conntrack zone, hardware offload, `notrack` và thời gian snapshot; không lập tức quy lỗi “NAT không match”. Nếu bảng gần giới hạn, xem counters/drops, traffic và log trong cửa sổ lỗi; đừng xóa toàn conntrack state hoặc mở rộng hạn mức theo phỏng đoán.

### 11.4. First-packet NAT và phiên cũ

Nhiều triển khai stateful NAT quyết định mapping ở **gói đầu của flow**, rồi dùng mapping đó cho phần còn lại. Sau một thay đổi được phê duyệt, một kết nối cũ có thể vẫn còn translation trước đó. Để kiểm đúng rule mới, dùng **kết nối mới trong phạm vi an toàn**, ghi source port/5-tuple và phiên ứng với timestamp. Không xóa session table toàn mạng để “ép” một gói đi rule mới.

## 12. Capture đa điểm: theo cùng một flow trước và sau NAT

### 12.1. Các điểm đo và giới hạn quan sát

```text
                   R1 NAT: 10.20.0.1 (LAN)
             +------------------------------+
Client       | LAN ingress     LAN egress    |       Server
10.20.0.30 --+--> DNAT ------> SNAT --------+----> 10.20.0.20:443
     ^       |       ^             |         |          |
     |       |   reverse NAT <-----+---------+<---------+
     +-------+------------------------------+
```

Một luồng hairpin có thể **vào và ra cùng interface** của router; WAN capture không thấy traffic chưa chứng minh NAT loopback không hoạt động. Bắt tại bridge/vSwitch/namespace/hook nào, trước hay sau translation, là thông tin phải ghi. Capture `-i any` hoặc SPAN có thể hiển thị cùng packet nhiều lần; không đếm trùng thành retransmission.

### 12.2. Lệnh thu gói ở từng điểm

```bash
# Client: xem SYN và mọi SYN-ACK/RST từ public lẫn private server
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and port 443 and (host 198.51.100.10 or host 10.20.0.20)'

# Server: xem source IP/port đã được NAT và chiều phản hồi
sudo tcpdump -ni eth0 -tttt -c 100 \
  'tcp and host 10.20.0.20 and port 443'

# R1: tên interface br-lan chỉ là ví dụ; lọc cả trước/sau translation
sudo tcpdump -ni br-lan -tttt -c 150 \
  'tcp and port 443 and (host 10.20.0.30 or host 10.20.0.20 or host 198.51.100.10)'
```

Bộ lọc có thể không bắt **gói đã SNAT source sang IP router** nếu chỉ lọc theo client; nên xem 5-tuple sau NAT, session logs, TCP sequence/time. Chọn cửa sổ nhỏ và bảo vệ dữ liệu PCAP theo chính sách.

### 12.3. Ba mẫu capture cần phân biệt

**A — Chỉ DNAT, reply bypass NAT:**

```text
Client egress:  10.20.0.30:53000 -> 198.51.100.10:443 SYN
R1 to server:   10.20.0.30:53000 -> 10.20.0.20:443 SYN
Server egress:  10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
Client ingress: 10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
R1 reply:       không thấy reply đi qua R1
```

Server cùng subnet trả thẳng client, tránh router reverse translation. Đây là bằng chứng mạnh về **đường hồi đáp sai với kết nối qua public IP** khi capture đủ tin cậy.

**B — Không DNAT từ LAN:**

```text
Client egress:  SYN tới 198.51.100.10:443
R1 LAN ingress: nhận SYN
R1 egress:      không thấy SYN hướng tới 10.20.0.20
DNAT match:     chỉ theo incoming WAN interface (mô phỏng)
```

Có thể do rule chỉ khớp WAN, packet được router xử lý như đích local hoặc firewall/filter drop; **chưa đến bước bàn SNAT** khi DNAT chưa diễn ra.

**C — Hairpin hoạt động cho TCP/443:**

```text
Client egress:  10.20.0.30:53000 -> 198.51.100.10:443 SYN
R1 to server:   10.20.0.1:61000 -> 10.20.0.20:443 SYN
Server reply:   10.20.0.20:443 -> 10.20.0.1:61000 SYN-ACK
Client ingress: 198.51.100.10:443 -> 10.20.0.30:53000 SYN-ACK
Client egress:  ACK tới 198.51.100.10:443
```

Sau ba bước TCP, kiểm SSL/TLS, SNI và HTTP response. **Không thấy packet** tại một capture có thể do filter/interface sai, offload, SPAN không đầy đủ, state/NAT zone khác hoặc fast path; cần đối chiếu log và cặp ingress/egress.

## 13. Quy trình quyết định lỗi hairpin theo tầng

1. **DNS:** client có thực sự chọn public IPv4 của R1? Có DNS split view, proxy, IPv6, DoH hoặc CDN khác?
2. **Route:** client gửi SYN/UDP datagram tới gateway nào?
3. **Gateway ingress:** R1 nhận packet từ LAN chưa?
4. **DNAT:** địa chỉ/cổng đích có được dịch về server? Nếu chưa, kiểm NAT match LAN/local address.
5. **Filter/forward:** sau translation, có ACL/zone/VRF/rp_filter hoặc policy route làm drop?
6. **SNAT/return path:** server nhìn source gì và gửi reply qua đâu?
7. **Conntrack:** flow có reply tuple/state phù hợp không, translation chiều về có tới client?
8. **TCP/TLS:** client nhận SYN-ACK đúng public tuple chưa, certificate/SNI hợp lệ không?
9. **HTTP/ứng dụng:** sau TLS có redirect, authentication, proxy hoặc backend lỗi không?
10. **Đối chứng:** ngoài Internet và private IP vẫn hoạt động sau các thay đổi được duyệt chứ?

```mermaid
flowchart TD
    A["LAN client không vào được public FQDN"] --> B["Chốt DNS, IP, port, proxy, IPv4/IPv6"]
    B --> C{"Thật sự tới public IP của NAT?"}
    C -->|"Không"| D["Kiểm DNS view, proxy và endpoint khác"]
    C -->|"Có"| E["Capture tại client và gateway"]
    E --> F{"Gateway nhận request?"}
    F -->|"Không"| G["Kiểm client route/VLAN/VRF/firewall"]
    F -->|"Có"| H{"DNAT có forward tới server?"}
    H -->|"Không"| I["Kiểm ingress match, firewall, local delivery"]
    H -->|"Có"| J{"Server reply đi đâu?"}
    J -->|"Thẳng client"| K["Kiểm hairpin SNAT hoặc thiết kế route"]
    J -->|"Qua NAT"| L{"Client nhận reply đúng tuple?"}
    L -->|"Không"| M["Kiểm conntrack/reverse NAT/return filter"]
    L -->|"Có"| N["Kiểm TLS/HTTP/ứng dụng"]
    D --> O["Ghi bằng chứng và đối chứng"]
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
```

Sơ đồ dùng để đặt câu hỏi, không thay thế topology. Không phải mọi NAT vendor đều dùng cùng tên rule hay hook; chứng minh bằng gói trước/sau và đường reply thực.

## 14. Firewall zone, policy routing và NAT không nằm trên cùng một thiết bị

### 14.1. Một packet có thể vào và ra cùng LAN interface

Một firewall chỉ có rule `WAN→LAN allow 443` chưa chắc cho phép traffic `LAN→LAN` hoặc hairpin `LAN→WAN-IP→LAN`. Quy tắc filter có thể đánh giá packet **sau DNAT**, hoặc theo original destination, policy zone và connection state tùy nền tảng. Nếu public IP là **local address trên gateway**, packet LAN tới địa chỉ ấy có thể được chuyển vào local input thay vì forward tới server khi thiếu DNAT match thích hợp.

Để phân biệt, xác nhận **nat ingress match**, route sau dịch, filter action, source NAT trên egress và reply tuple; đừng kết luận từ mỗi tên chain `WAN-PORT-FORWARD`.

### 14.2. Bất đối xứng giữa các router NAT

Giả sử R1 forward SYN qua DNAT+SNAT, nhưng server reply qua gateway R2 không giữ NAT state. Client có thể timeout dù R1 forward chiều đi thành công. Trong mạng IP thuần, routing bất đối xứng đôi khi hợp lệ; trong NAT stateful, chiều về qua thiết bị không có mapping thường sẽ thất bại. Kiểm route server, VRF, ECMP, failover state sync và NAT session trên đúng gateway. Không xóa hoặc đổi route để ép traffic chạy khi chưa hiểu ảnh hưởng các flow khác.

**SNAT không bắt buộc trong mọi topology:** nếu client và server ở các subnet khác nhau, **đường về đã đi qua R1** giữ state, chỉ DNAT có thể đủ trong một số thiết kế. Với client/server cùng subnet, SNAT về IP gateway là cách thường thấy để buộc reply qua R1, nhưng cần giới hạn policy và đánh giá logging.

### 14.3. Hai lớp NAT, CGNAT, cloud và CDN

```text
External user -> ISP CGNAT / CDN / Cloud LB
                     |
                Edge router R1
                     |
                 LAN clients + private server
```

Public IP trong DNS có thể **thuộc ISP/cloud/CDN, không nằm trên router LAN**. Khi đó R1 không thể chỉ áp một local reflection rule rồi tin rằng mọi request public IP sẽ đi vào đúng nó. Cần tìm IP owner, routing, upstream port-forward, cloud load balancer/proxy và nơi TLS termination thật.

Một dịch vụ Kubernetes/VM còn có thể qua NodePort/ingress/controller, service DNAT, node SNAT và vSwitch/bridge. `conntrack -L` trên host sai hoặc namespace sai sẽ không cho thấy mọi translation. Cần vẽ **mỗi thiết bị có quyền thay đổi tuple**.

### 14.4. Bridge hairpin mode khác L3/L4 NAT reflection

Một số Linux bridge/vSwitch có *hairpin mode* cho phép frame quay trở lại cùng port bridge. Đây là **tính năng L2**, không tự tạo DNAT/SNAT ở IP/TCP. Hai thuật ngữ cùng chữ hairpin nhưng thuộc cơ chế khác nhau; không bật bridge hairpin như “cách sửa NAT loopback” nếu chưa chứng minh lỗi nằm ở bridge forwarding.

## 15. Nếu TCP đã hoàn tất, tiếp tục chẩn đoán TLS và HTTP

| Quan sát | Đã chứng minh | Đích điều tra tiếp |
|---|---|---|
| SYN timeout | TCP chưa hoàn tất tại client | DNAT/filter/return path/conntrack |
| SYN-ACK từ private IP khi client gọi public IP | Có dấu hiệu reply bypass NAT | Route server/SNAT |
| SYN-ACK từ public IP và ACK được gửi | Client đã tiến gần/qua handshake TCP | Xác nhận server nhận ACK và thử TLS |
| TCP OK, cert hostname mismatch | Đã tới TLS, nhưng tên/cert không khớp | SNI, SAN, TLS terminator |
| TCP OK, cert expired/not-yet-valid | Client đánh giá cert ngoài thời hạn | UTC verifier, chain, node |
| TLS OK, HTTP 301/302 tới URL mới | Server/proxy phản hồi redirect | Location, DNS, scheme/cổng mới |
| TLS OK, HTTP 403 | Có thành phần ứng dụng từ chối | Identity, WAF, ACL, IP nguồn sau SNAT |
| TLS OK, HTTP 502/504 | Gateway trả lỗi ứng dụng/upstream | Proxy→backend TCP/TLS/log |
| HTTP 200 nhưng đăng nhập không hoạt động | Luồng nghiệp vụ khác health check | Callback URL, cookies, CSRF, session, proxy |

Nếu SNAT khiến mọi client hairpin xuất hiện với source IP `10.20.0.1`, ứng dụng có thể mất **IP thực** phục vụ audit, anti-abuse, rate limiting, geo policy hoặc ACL. Reverse proxy có thể chuyển IP gốc trong một header được xử lý theo **chuỗi proxy đáng tin**; NAT L3/L4 không tự thêm `X-Forwarded-For`. Không tin header do client tự gửi nếu không qua lớp proxy được cấp phép.

Cảnh báo TLS sau khi TCP đã xong **không phải lỗi không có hairpin**. Không thêm `curl -k` để giả vờ đã sửa; và đừng mở rộng ACL TCP khi HTTP đã trả mã rõ ràng.

## 16. QUIC/UDP: hairpin không chỉ có TCP SYN

Với HTTP/3, QUIC chạy trên **UDP/443**, không có TCP SYN/SYN-ACK/ACK. NAT reflection cũng có thể cần translation cho UDP:

```text
Client 10.20.0.30:54000 -> Public 198.51.100.10:443/UDP
R1 DNAT/SNAT nếu topology cần -> Server 10.20.0.20:443/UDP
Server reply -> R1 reverse NAT -> Client
```

**Gửi UDP không nhận reply** không tự chứng minh port mở hay đóng. QUIC Initial, token, version, Retry, anti-amplification và mã hóa có thể làm endpoint im lặng nếu datagram sai format hoặc quá trình handshake chưa hoàn tất. Dùng client HTTP3/QUIC thực và log của server khi có, không gửi chữ ngẫu nhiên bằng `nc -u` rồi kết luận hairpin đã hỏng.

```bash
# Chỉ nếu curl -V cho thấy build hỗ trợ HTTP/3
curl -V

# Trên endpoint lab được phép, bắt buộc thử QUIC/HTTP3
curl --http3-only -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health

# Đối chứng HTTP/2 qua TCP/TLS
curl --http2 -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health
```

Nếu dùng `--http3` không có `-only`, một số curl có thể fallback TCP. Kết quả thành công khi fallback không chứng minh UDP hairpin hoạt động. Với UDP flow lâu không có packet, NAT/conntrack mapping có thể timeout khiến reply đến muộn bị drop; nhưng UDP/443 cũng có thể bị chặn theo policy, QUIC server yêu cầu token hoặc VPN/PMTU làm gói Initial kích thước lớn không qua. Cần capture hai chiều và conntrack counters trong cửa sổ lỗi.

## 17. Case study A — DNAT-only và reply trực tiếp làm TCP timeout

**Bối cảnh giả lập:** công ty vừa công bố web `app.lab.test` ra Internet. External HTTPS và internal private HTTPS đều OK, nhưng laptop `10.20.0.30` cùng subnet server `10.20.0.20` không truy cập được public FQDN.

### Bước 1 — Kết quả đối chứng

```text
Outside:         203.0.113.45 -> 198.51.100.10:443  OK
Inside/private:  10.20.0.30 -> 10.20.0.20:443     OK
Inside/public:   10.20.0.30 -> 198.51.100.10:443 FAIL-TCP
DNS inside:      app.lab.test -> 198.51.100.10
```

Đã kiểm cùng hostname/SNI và port, không VPN/proxy. Không kết luận NAT đã sai chỉ từ ma trận; cần capture.

### Bước 2 — Bằng chứng packet cùng flow

```text
LAN client egress:  10.20.0.30:53000 -> 198.51.100.10:443 SYN
R1 server-side:     10.20.0.30:53000 -> 10.20.0.20:443 SYN
Server egress:      10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
Client ingress:     10.20.0.20:443 -> 10.20.0.30:53000 SYN-ACK
R1 sees reply?      No (same-subnet direct reply)
```

Server nhận SYN, router có DNAT, nhưng server trả trực tiếp client; R1 không reverse NAT. **Nguyên nhân cơ chế** là thiếu đường đi-về qua translation, thường do thiếu source NAT dành cho hairpin cùng subnet trong thiết kế này.

### Bước 3 — Phương án và kiểm chứng

Owner đánh giá SNAT giới hạn chỉ các nguồn/đích/port hairpin cần thiết, hoặc thay đường truy cập bằng split DNS/reverse proxy **nếu giữ an ninh và yêu cầu logging**. Sau thay đổi đã duyệt, capture server nhìn source gateway/đường reply qua R1 (hoặc đường kiến trúc mới), client thấy SYN-ACK đúng public tuple, hoàn tất TLS/HTTP. Kiểm external/public và internal/private vẫn OK, app log không mất dấu client nếu cần audit.

**Không làm:** tự thêm MASQUERADE cho toàn LAN vì nhìn thấy một trường hợp DNAT-only; SNAT rộng có thể che source các kết nối không liên quan.

## 18. Case study B — WAN port forward hoạt động nhưng LAN không match

**Bối cảnh giả lập:** router có rule chuyển `198.51.100.10:443` về `10.20.0.20:443`, điều kiện match được cấu hình **chỉ khi packet vào interface WAN**. External access OK; internal→public SYN đến R1 nhưng server không thấy.

### Bằng chứng

```text
WAN ingress external: rule DNAT matched -> private server, TCP OK
LAN ingress hairpin: SYN to 198.51.100.10:443 captured at R1
LAN flow DNAT match: no match (iifname WAN-only)
Server capture: no SYN for LAN hairpin flow
```

**Phân loại:** chưa có DNAT đối với packet từ LAN. Đây không phải ca thiếu SNAT sau DNAT, vì packet chưa được forward. Có thể public IP được router xử lý local, hoặc firewall local input/filter chặn request.

### Cách xử lý có kiểm soát

Chủ sở hữu xác minh hệ thống có hỗ trợ NAT loopback theo thiết kế, kiểm rule/zone/policy cho ingress LAN, routing và các hạn chế của firmware. Nếu reflection được cho phép, áp chính sách **đúng nguồn, public destination và port cần công bố** sau khi được duyệt; kiểm tiếp reply SNAT khi client cùng subnet server.

**Hậu kiểm:** LAN client nhận đúng public SYN-ACK, TLS/HTTP OK; external port forward và các port không được công bố vẫn theo chính sách. Không đổi quyền truy cập WAN hoặc mở toàn bộ traffic LAN vì một NAT rule không match.

## 19. Case study C — DNS split view tạo triệu chứng giống hairpin

**Bối cảnh giả lập:** người dùng trong LAN nói FQDN lỗi, trong khi nhập public IPv4 vào công cụ TCP thì có phản hồi. Một client dùng OS DNS nội bộ, client khác có trình duyệt dùng DoH.

| Nguồn/đường phân giải | Bản ghi trả về | Thử thực tế |
|---|---|---|
| Internal DNS view | `app.lab.test → 10.20.0.20` | Private HTTPS OK |
| Public/DoH resolver | `app.lab.test → 198.51.100.10` | Hairpin HTTPS timeout |
| Trình duyệt qua corporate proxy | Proxy resolver chọn backend khác | HTTPS OK qua proxy |

Ma trận ban đầu “cùng LAN, người A tốt người B lỗi” thực ra **không kiểm cùng IP đích**. Cố định IP bằng client được phép, giữ hostname/SNI, so browser proxy settings và DNS behavior. Khi buộc public IP chỉ lỗi ở mạng trong và capture cho thấy DNAT/SNAT thiếu, khi đó mới có bằng chứng hairpin; nếu buộc public IP hoạt động nhưng FQDN lỗi, ưu tiên DNS/IPv6/proxy.

**Lựa chọn:** thống nhất split DNS theo thiết kế hoặc hỗ trợ reflection cho tất cả client cần public path. Đừng tùy tiện tắt DoH trên toàn doanh nghiệp hoặc bypass proxy/WAF nếu chính sách không cho phép.

## 20. Case study D — Public IP thuộc nhà cung cấp, không thuộc router LAN

**Bối cảnh giả lập:** `app.lab.test` trỏ đến VIP của CDN/cloud LB; máy trong văn phòng truy cập public FQDN lỗi, máy bên ngoài tốt. Kỹ sư dự định thêm DNAT tới public IP vào router nội bộ.

**Kiểm đầu tiên:** địa chỉ public có thật được gán/định tuyến trên thiết bị nội bộ? Packet client tới IP ấy thực đi gateway nào? CDN có edge theo vùng, WAF/ACL theo source public NAT, split DNS hay regional policy không? Nếu public IP thuộc bên ngoài và **router LAN không tiếp nhận traffic như một VIP local**, NAT reflection trên R1 có thể không phải giải pháp.

Nếu người dùng trong LAN đi qua **egress SNAT** tới CDN và bị chặn bởi WAF/rate limit, lỗi thuộc **đường public external** hoặc policy của dịch vụ, không phải hairpin giữa R1 và private server. Cần phối hợp owner của LB/CDN/WAF và dùng logs nguồn public/Request ID; không thiết lập DNAT giả một địa chỉ cloud vào server riêng khi chưa có thiết kế/quyền.

## 21. Case study E — Hairpin TCP OK nhưng source IP bị che gây 403

**Bối cảnh giả lập:** sau khi bật hairpin SNAT, TCP/TLS đến backend hoạt động, nhưng ứng dụng từ chối API vì server thấy mọi nguồn nội bộ là `10.20.0.1`.

```text
Client 10.20.0.30 -> Public VIP -> R1 SNAT 10.20.0.1 -> Server
TCP: SYN/SYN-ACK/ACK hoàn tất
TLS: certificate verified, handshake OK
HTTP: 403 từ middleware allowlist theo source IP
```

Đây là lỗi **chính sách ứng dụng sau khi source identity thay đổi**, không còn là lỗi chưa thiết lập TCP hairpin. Kiểm server access log, WAF/ACL middleware và yêu cầu bảo tồn IP client. Giải pháp có thể là kiến trúc reverse proxy với thông tin client IP tin cậy, hoặc chọn route/split DNS tránh SNAT trong phạm vi được duyệt; không mở source allowlist `0.0.0.0/0` chỉ để nhận HTTP 200.

**Điểm học:** tính đúng đắn của NAT gồm cả **tác động bảo mật và khả năng quan sát**, không chỉ khiến curl nhận 200.





## 22. Case study F — NAT state không đồng bộ hoặc mapping hết hạn

**Bối cảnh giả lập:** hai firewall R1/R2 có thể xử lý traffic trong cụm HA; khi failover, một số connection TCP/UDP qua public IP bị gián đoạn, kết nối mới đôi khi thành công. Một số log `no session` hoặc `untracked` xuất hiện trên node mới.

### Phân biệt ba giả thuyết

| Giả thuyết | Dấu hiệu phù hợp | Phép thử phân biệt |
|---|---|---|
| **State không được chuyển khi failover** | Session đã tồn tại trên R1, reply tới R2 bị drop vì không có mapping | Session sync/HA logs, capture trước và sau failover |
| **Asymmetric routing** | SYN qua R1, SYN-ACK qua R2 không biết translation | FIB/route chiều đi-về, tuple và device session logs |
| **UDP mapping hết hạn** | Request/response cách xa nhau, NAT đã xóa trạng thái | So timeout/state aging, timestamps và reply path |

Một số kết nối TCP mới có thể hoạt động vì tạo state trên node đang active, trong khi connection cũ bị mất khi chuyển node. Với QUIC/UDP, mapping expiry và NAT rebinding có thể biểu hiện bằng retries/connection migration, không nhất thiết có TCP-like reset.

**Cần chứng minh:** ghi thời điểm failover, original/translated tuple, session ID, firewall ingress/egress và conntrack status cùng flow. Chỉ có `[UNREPLIED]` không đủ kết luận “conntrack đã hết hạn”; nó cũng có thể chỉ ra reply đi đường khác.

**Khắc phục:** phối hợp nhóm sở hữu HA/routing và ứng dụng để kiểm chính sách state sync, return path, session timeout hoặc retry/keepalive được thiết kế. Không xóa conntrack toàn mạng, tăng timeout vô hạn hoặc bật cho phép bất đối xứng thiếu kiểm soát bảo mật.

## 23. Những bẫy làm chẩn đoán hairpin NAT sai hướng

1. **“Ngoài Internet vào được nên trong LAN public IP chắc chắn vào được.”** Port-forward có thể chỉ match WAN ingress, không có reflection.
2. **“Trong LAN gọi private IP được nên hairpin đã hoạt động.”** Luồng private IP có thể đi thẳng L2, không qua NAT.
3. **“Server nhận SYN nên NAT đã ổn.”** Server có thể trả trực tiếp client, bỏ qua reverse NAT; cần quan sát SYN-ACK.
4. **“Hairpin luôn phải SNAT.”** SNAT thường cần khi cùng subnet để buộc reply qua NAT; topology khác có thể route reply về R1 mà không cần như vậy.
5. **“Chỉ cần DNAT rule hit counter.”** Counter chỉ cho biết rule nhận packet, không chứng minh filter/return path/TLS/HTTP.
6. **“`conntrack -L` không có entry nghĩa là client không gửi packet.”** Packet có thể qua namespace/zone khác, offload, notrack, thiết bị khác hoặc đã timeout.
7. **“WAN capture trống thì packet không đến router.”** Hairpin có thể được xử lý hoàn toàn trên LAN interface.
8. **“Ping public IP tốt nên port-forward TCP443 tốt.”** Router có thể trả ICMP local trong khi không DNAT TCP.
9. **“SYN timeout chắc chắn do DNAT.”** Route chiều về, policy filter, NAT state, server listener hoặc capture sai cũng có thể gây timeout.
10. **“DNS tên công khai giống nhau nghĩa là hai máy dùng cùng IP.”** Split DNS, DoH, AAAA, CDN và proxy có thể dẫn tới endpoint khác.
11. **“`curl --resolve` luôn ép được IP origin.”** Forward proxy có thể thay đường kết nối; đọc verbose/capture.
12. **“Thêm `-k` làm HTTPS chạy tức đã sửa NAT.”** Bỏ TLS verification che vấn đề chứng thư và không chứng minh bảo mật.
13. **“HTTP 403 hay 502 nghĩa là TCP NAT timeout.”** HTTP responder đã phản hồi; phải đọc WAF, auth hoặc upstream logs.
14. **“Bật bridge hairpin mode sẽ tự sửa NAT.”** L2 bridge hairpin khác NAT L3/L4.
15. **“Bật SNAT toàn LAN không có tác động.”** Source IP có thể bị che, gây mất audit, rate limiting và ACL theo nguồn.
16. **“Xóa conntrack table là phép thử vô hại.”** Có thể làm đứt tất cả session đang được theo dõi.
17. **“Một lần request được chứng minh mọi NAT member tốt.”** Có thể chỉ thử một 5-tuple, một gateway/HA node hoặc một LB backend.
18. **“TCP/443 tốt thì QUIC/UDP443 chắc chắn tốt.”** Hai giao thức dùng rule/state/proxy khác nhau.
19. **“Public IP trên DNS chắc chắn thuộc router nội bộ.”** Có thể thuộc CDN/cloud LB/ISP CGNAT.
20. **“Sửa hairpin xong khỏi kiểm đường Internet.”** Rule quá rộng có thể ảnh hưởng external port-forward và policy chặn.
21. **“Không thấy SYN-ACK ở client là chắc chắn server không trả.”** Server có thể đã trả private SYN-ACK trực tiếp hoặc reply qua đường khác.
22. **“Server thấy source gateway nghĩa là có lỗi.”** Trong hairpin SNAT đó có thể là hành vi bắt buộc, nhưng phải giải quyết yêu cầu logging/an ninh.
23. **“Rule giống nhau trên giấy thì hành vi trên mọi zone giống nhau.”** NAT/ACL interface match, policy routing và conntrack zone có thể khác.
24. **“Đổi DNS chỉ ảnh hưởng tên miền.”** Split DNS có thể bypass WAF, đổi TLS termination, source policy và endpoint.
25. **“Lỗi lúc được lúc không là do NAT ngẫu nhiên.”** Cần kiểm 5-tuple, HA failover, conntrack timeout, ECMP, LB affinity và thời gian.

## 24. Bài luyện tập kèm lời giải

**Bài 1.** Ngoài Internet gọi public IP nhận HTTP 200, trong LAN gọi private IP nhận HTTP 200, nhưng trong LAN gọi public IP SYN timeout. Có khẳng định router không hỗ trợ hairpin không?

*Đáp án:* Chưa. Cần chốt client dùng đúng public IP qua TCP/443, capture tại LAN gateway và server, xem DNAT có match LAN và đường SYN-ACK về có qua NAT không. Port forwarding external không kiểm NAT reflection.

**Bài 2.** Router DNAT `198.51.100.10:443→10.20.0.20:443`; server và client cùng `10.20.0.0/24`. Server thấy SYN từ `10.20.0.30` và trả thẳng SYN-ACK từ `10.20.0.20` về client. Vì sao TCP không lên?

*Đáp án:* Client đang chờ peer `198.51.100.10`, nhưng nhận SYN-ACK private không được reverse NAT vì reply bypass router. Cần thiết kế để reply đi qua R1, thường dùng SNAT hairpin có phạm vi phù hợp, hoặc kiến trúc khác được duyệt.

**Bài 3.** Hairpin DNAT và SNAT hoạt động: R1 forward thành `10.20.0.1:61000→10.20.0.20:443`. Server reply gửi tới đâu?

*Đáp án:* `10.20.0.1:61000`, vì source mà server nhìn thấy là IP/port đã SNAT. R1 dùng state để đảo mapping, trình bày reply tới client như từ `198.51.100.10:443`.

**Bài 4.** Rule port forwarding chỉ có `iifname WAN`. Client LAN gửi SYN tới public IP, router nhận nhưng server không thấy. Đã chứng minh cần SNAT chưa?

*Đáp án:* Chưa. DNAT không match LAN nên chưa chuyển tiếp tới server. Điều tra local delivery, ingress condition và firewall; sau khi DNAT thực sự chạy mới đánh giá SNAT/return path.

**Bài 5.** Client LAN truy cập `app.lab.test` được, nhưng `curl --resolve` tới public IP không được. Điều này chứng minh gì?

*Đáp án:* FQDN thường có thể đã được split DNS trả private IP hoặc app đi qua proxy; đường bình thường không cần hairpin. Kiểm DNS answer/AAAA/DoH/proxy và packet để chốt.

**Bài 6.** `conntrack -L` có entry `[UNREPLIED]`. Có chắc router đã drop return packet không?

*Đáp án:* Không. Conntrack chưa thấy reply hợp lệ, nhưng server có thể chưa nhận packet, reply qua gateway khác hoặc NAT/capture không đúng zone. Cần server egress, return route và session logs.

**Bài 7.** Client nhận SYN-ACK đúng public IP, gửi ACK và nhận HTTP 403. Có thể tiếp tục gọi đây là lỗi “không có NAT hairpin” không?

*Đáp án:* Không phù hợp với flow đã thử; TCP translation hoạt động đủ để tới tầng HTTP. Kiểm auth/WAF/ACL ứng dụng, đặc biệt việc SNAT làm mất IP client gốc.

**Bài 8.** Một máy Windows có `Test-NetConnection 198.51.100.10 -Port 443` thành công. Dịch vụ TLS chắc chắn tốt?

*Đáp án:* Không. Đây chỉ là TCP connect; cần curl với FQDN/SNI và xác thực cert, rồi HTTP/ứng dụng.

**Bài 9.** HTTP/2 trên TCP/443 hoạt động, HTTP/3 trên UDP/443 không. Có thể kết luận NAT reflection TCP lỗi?

*Đáp án:* Không. Hai giao thức có rule và state khác nhau; kiểm QUIC Initial/response, UDP path, conntrack timeout, token/version, MTU và log HTTP3.

**Bài 10.** Public IP trên DNS nằm ở CDN, không gán cho router LAN. Có nên thêm local DNAT cho IP đó ngay không?

*Đáp án:* Không. Xác định ownership/routing, đường tới CDN, WAF/ACL và TLS termination. Local NAT reflection không thay thế kiến trúc upstream và có thể bypass policy.

**Bài 11.** SNAT hairpin được bật, server thấy tất cả client nội bộ là `10.20.0.1`; hệ thống chống abuse áp limit theo IP. Rủi ro?

*Đáp án:* Nhiều client chia cùng identity IP, bị rate-limit chung, khó audit/phân quyền. Đánh giá kiến trúc proxy tin cậy, logging và policy; không tự bỏ SNAT làm hỏng return path.

**Bài 12.** Sau sửa rule, một curl HTTPS public từ LAN thành công. Đủ đóng ticket?

*Đáp án:* Chưa. Thử nhiều kết nối mới, nguồn VLAN/cùng subnet, TCP/TLS/HTTP và nghiệp vụ thật; xác nhận external/public, internal/private, các port không công bố và log/conntrack không bị ảnh hưởng.

**Bài 13.** Server ở subnet khác client; reply luôn đi qua cùng NAT gateway. Có bắt buộc thêm SNAT hairpin không?

*Đáp án:* Không nhất thiết. Nếu DNAT và reverse path qua đúng thiết bị có state đã hoạt động, SNAT có thể không cần; cần xác nhận bằng capture và policy, không áp công thức từ trường hợp cùng subnet.

**Bài 14.** Trên router, capture WAN không thấy packet khi client LAN truy cập public IP. Có thể khẳng định SYN không tới router?

*Đáp án:* Không. Hairpin có thể ingress/egress qua LAN và được xử lý cục bộ; bắt ở LAN/forwarding hooks và xem session/NAT counters.

**Bài 15.** Sau HA failover, các session UDP cũ timeout nhưng UDP request mới từ cùng client được trả. Có chắc ứng dụng UDP down?

*Đáp án:* Không. Có thể conntrack/NAT state cũ không được đồng bộ hoặc mapping đã aging; đối chiếu session ID/translation, reply path và HA log trước khi đề xuất thay đổi.

## 25. Mẫu báo cáo sự cố hairpin NAT

| Mục | Ghi nhận giả lập |
|---|---|
| Ticket, thời điểm và múi giờ | INC-HAIRPIN-006, 2026-12-08T10:00:00+07:00 |
| Triệu chứng | LAN cùng subnet server gọi public FQDN TCP timeout; bên ngoài OK |
| Client nội bộ | `10.20.0.30:53000`, VLAN LAN-A, không VPN |
| FQDN và bản ghi | `app.lab.test` → A `198.51.100.10`; AAAA không có trong mẫu |
| Public service | `198.51.100.10:443/TCP` |
| Backend private | `10.20.0.20:443/TCP` |
| Gateway/NAT | R1 public `198.51.100.10`, LAN `10.20.0.1` |
| Đối chứng ngoài Internet | External `203.0.113.45` đến public IP: HTTP 200 |
| Đối chứng private LAN | LAN `10.20.0.30` tới private IP, giữ SNI: HTTP 200 |
| Kết quả nội bộ public | 5/5 SYN timeout trong cửa sổ đo |
| Capture client egress | SYN tới `198.51.100.10:443` |
| Router egress tới server | Sau DNAT: `10.20.0.30:53000→10.20.0.20:443` |
| Server reply | `10.20.0.20:443→10.20.0.30:53000` trực tiếp |
| Conntrack | Không thấy reply tương ứng qua R1 tại cửa sổ đo (cần xác nhận đúng zone) |
| Kết luận đã chứng minh | Return path bypass NAT sau DNAT-only trong topology cùng subnet |
| Hạn chế bằng chứng | Chưa đo mọi port/VLAN/IPv6 hoặc HA state |
| Phương án được đề xuất | Hairpin SNAT có phạm vi đúng hoặc kiến trúc split DNS/proxy theo policy |
| Hành động đã được phê duyệt | Chủ sở hữu hệ thống ghi change ID và rollback plan |
| Kiểm chứng sau sửa | Client nhận public SYN-ACK, TLS/HTTP OK; external/private vẫn OK |
| Tác động cần theo dõi | SNAT che source IP, audit, ACL, load balancer session, abuse limits |

Mẫu này chỉ đúng khi **mỗi quan sát có capture/log thực**. Nếu chỉ nhìn client SYN retransmission, cột root cause phải ghi **“chưa xác định điểm mất SYN/SYN-ACK”**, không điền sẵn `SNAT missing`. Một báo cáo phải phân biệt giữa **gói đã quan sát**, **giả thuyết** và **nguyên nhân được chứng minh**.

### 25.1. Cách diễn đạt một kết luận có đủ bằng chứng

> Trong khoảng thời gian được ghi nhận, client `10.20.0.30` kết nối `198.51.100.10:443` nhưng không hoàn tất bắt tay TCP. R1 đã DNAT SYN về `10.20.0.20:443` và vẫn giữ source private của client. Server trả SYN-ACK trực tiếp về client cùng subnet, không đi qua R1, nên client không nhận phản hồi từ public tuple đang connect. Đối chứng ngoài Internet và đường private hoạt động. Theo topology và capture ở ba điểm, đường hồi đáp bypass R1 là nguyên nhân cơ chế của lỗi hairpin trong flow đã đo; phương án thay đổi cần giữ chính sách bảo mật và khả năng theo dõi source IP.

Không mở rộng một kết luận đúng cho **một flow** thành “tất cả NAT của doanh nghiệp đã lỗi”. Nếu có multiple public IP, VPN/VRF hoặc edge device, cần đo thêm từng nhóm.

## 26. Xác minh sau thay đổi theo bốn chiều

Sau khi chủ quản trị triển khai thay đổi được duyệt, kiểm lại:

1. **Client nội bộ cùng subnet server** → public FQDN/IP: DNS theo design, TCP handshake, TLS hostname/chain và HTTP/ứng dụng hoàn thành.
2. **Client VLAN khác** → public IP: policy, NAT state và chức năng tiếp tục đúng; không phát sinh SNAT sai phạm vi.
3. **Client bên ngoài thật** → public IP: port forwarding, WAF/LB, TLS, HTTP còn hoạt động; không có rule mới vô tình tác động WAN.
4. **Client nội bộ** → private IP hoặc private endpoint theo thiết kế: không bị ảnh hưởng, source IP logging/ACL còn đúng.

Ngoài ra ghi kết quả **kết nối mới sau idle**, source port/translated port, số mẫu, NAT table counters và sự kiện failover nếu liên quan. Với app dùng QUIC/UDP443, đo **HTTP3 thực** riêng; HTTP2/TCP không thay thế. Với ứng dụng có authentication, kiểm login/callback và host headers, không chỉ `/health`.

Nếu đổi sang split DNS, kiểm resolver nội bộ, thiết bị dùng DoH/hosts/VPN, TTL/cache, IPv6 và việc vẫn đi qua các lớp proxy/WAF bắt buộc. Nếu bật SNAT, kiểm audit/rate-limit theo source IP và quyền truy cập của các nguồn **không được phép**, không chỉ yêu cầu của một client thành công.

### 26.1. Điều kiện đóng ca

Không đóng ca khi chỉ có “một curl thành công”. Cần ít nhất: chứng minh đúng chặng lỗi trước sửa, change/approval rõ, đối chứng sau sửa lặp lại thành công, không ảnh hưởng đường external/private, bảo mật không bị mở rộng, cùng bằng chứng app thực hoạt động và các phần chưa kiểm được ghi thành rủi ro cần theo dõi.

## 27. Checklist chẩn đoán và thông điệp cuối

- [ ] Có triệu chứng, thời gian, phạm vi, source VLAN/VRF/VPN và app/port cụ thể.
- [ ] Xác nhận **FQDN chọn public hay private IP**, có AAAA/IPv6, DoH, hosts hoặc proxy.
- [ ] Đã so **internal→public**, **internal→private** và **external→public** cùng FQDN/SNI và tiêu chí.
- [ ] Phân biệt timeout TCP, RST, TLS error, HTTP error và UDP/QUIC silence.
- [ ] Xác định public IP do thiết bị nào sở hữu: router nội bộ, upstream NAT, CDN hay cloud LB.
- [ ] Capture client đúng interface và 5-tuple, biết SYN/UDP request có đến NAT gateway không.
- [ ] Kiểm DNAT rule có **match LAN ingress**, port và zone đúng; tránh suy từ WAN port-forward.
- [ ] Kiểm route/filter sau DNAT tới private server và đúng backend/namespace.
- [ ] Capture tại server để xem **source đã SNAT hay chưa** và reply gửi qua gateway hay thẳng client.
- [ ] Kiểm conntrack original/reply tuple, flags, timeout, zone/namespace và hạn chế offload.
- [ ] Đã phân biệt thiếu DNAT, thiếu SNAT, return path sai và stateful firewall drop.
- [ ] Nếu TCP/TLS đã tốt, chuyển sang SNI/cert/Host/HTTP/auth/backend thay vì tiếp tục đổ lỗi NAT.
- [ ] Nếu dùng UDP/QUIC, đã thử giao thức hợp lệ và kiểm timeout, mapping, PMTU, packet hai chiều.
- [ ] Đánh giá tác động SNAT tới IP gốc, audit, WAF/ACL, abuse rate limits và truy cập không được cấp quyền.
- [ ] Chỉ thay đổi theo quy trình, giữ bằng chứng baseline, có rollback và người chịu trách nhiệm.
- [ ] Đã kiểm lại các nhóm nguồn/đích, public/private, external, app thật và các port không công bố.

**Ghi nhớ:** Lỗi truy cập public IP từ LAN có thể thuộc **DNS, routing, DNAT, SNAT, conntrack, firewall, TLS hoặc HTTP**. Hairpin NAT đúng nghĩa là việc packet từ mạng trong đi tới **public endpoint** rồi được chuyển về dịch vụ nội bộ mà vẫn bảo toàn logic **cả hai chiều**. Muốn chẩn đoán chính xác, phải nhìn ba tuple: **client→public**, **gateway→private server**, và **reply được dịch ngược về client**. Chỉ thay đổi khi xác định chặng sai bằng capture/log và xác nhận thiết kế, thay vì bật NAT reflection hoặc sửa DNS theo cảm tính.



