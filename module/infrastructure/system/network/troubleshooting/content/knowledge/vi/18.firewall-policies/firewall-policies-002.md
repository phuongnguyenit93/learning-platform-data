# Phân biệt gói bị DROP với kết nối bị REJECT

Người dùng báo không kết nối được dịch vụ TCP/443. Ở máy A, lệnh kết nối treo rồi hết thời gian chờ; ở máy B, cùng cổng lại báo “Connection refused” gần như tức thì. Kỹ sư có thể vội kết luận “A bị firewall DROP, B bị firewall REJECT”. Đó là **hai giả thuyết có thể kiểm chứng**, không phải kết luận đã chứng minh: timeout còn có thể do định tuyến, mất SYN-ACK hoặc server quá tải; phản hồi TCP RST còn có thể do chính máy đích không có listener, proxy hoặc middlebox khác tạo ra.

Bài thuộc chương **Firewall và chính sách** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là phân biệt cơ chế **DROP** và **REJECT** trong bộ lọc gói và firewall stateful, đo dấu hiệu qua TCP, UDP và ICMP, kết hợp log, counters, conntrack, NAT và packet capture để khoanh vùng điểm tác động. Các phép thử phải đi từ nhận diện triệu chứng, phạm vi ảnh hưởng và đường đi thực tế, sau đó kiểm tra DNS, IP, routing, TCP, TLS, HTTP; **không thay chính sách bảo mật theo phỏng đoán**.

Các địa chỉ **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, tên miền **api.example.test**, kết quả lệnh và thời gian trong bài chỉ là **dữ liệu minh họa dành cho tài liệu**. Khi thực hành, thay bằng hệ thống do bạn quản trị hoặc có quyền kiểm tra.

## 1. DROP và REJECT khác nhau ở hành động của thiết bị

**DROP**: thiết bị quyết định không chuyển tiếp hoặc không đưa packet tiếp tục vào xử lý, thông thường **không phát phản hồi từ chối tương ứng** cho packet đó. Nguồn gửi có thể chờ phản hồi rồi thử lại hoặc timeout.

**REJECT**: thiết bị từ chối packet/luồng và **chủ động tạo tín hiệu phản hồi**, tùy giao thức và chính sách. Tín hiệu thường gặp là **TCP RST** đối với một số trường hợp TCP hoặc **ICMP/ICMPv6 Destination Unreachable** với code phù hợp. Một số thiết bị còn trả thông điệp ứng dụng/proxy thay vì packet-level reject, vì vậy phải ghi lớp đang quan sát.

| Thuộc tính | DROP | REJECT |
| --- | --- | --- |
| Hành động cốt lõi | Không chuyển tiếp packet phù hợp rule | Không cho phép và cố gắng báo từ chối |
| Phản hồi do firewall tạo | Thường không | Có thể TCP RST, ICMP/ICMPv6 hoặc tín hiệu phù hợp sản phẩm |
| Dấu hiệu TCP SYN từ client | SYN retransmissions, connect timeout nếu không nhận gì khác | Có thể RST/ICMP và connect thất bại nhanh |
| Dấu hiệu UDP | Không nhận response, app timeout | Có thể nhận ICMP unreachable, app báo lỗi socket tùy OS |
| Phản hồi đến được client? | Không có từ chính hành động DROP | **Không bảo đảm**: reply có thể bị lọc, rate-limit hoặc mất trên đường về |
| Log | Có thể có hoặc không tùy logging rule | Có thể có hoặc không; cần xem action/reject type |
| Kết luận chỉ từ client | Không đủ xác nhận nơi DROP | Không đủ xác nhận ai tạo phản hồi |

**Quan trọng:** DROP và REJECT mô tả **quyết định đối với gói/luồng tại một điểm**, không phải nhãn chung cho mọi tình huống “không kết nối được”. Một cuộc gọi HTTPS còn có thể thất bại tại DNS, TCP, TLS hoặc HTTP dù không có rule DROP/REJECT nào liên quan.

## 2. Kết nối TCP bắt đầu như thế nào?

Một phiên TCP bình thường cần tiến trình bắt tay ba bước:

~~~text
Client A                                      Server B
  | ---------- SYN --------------------------> |
  | <--------- SYN-ACK ----------------------- |
  | ---------- ACK --------------------------> |
  |                ESTABLISHED                  |
~~~

Nếu một firewall **DROP SYN** trên đường A→B, server có thể không bao giờ thấy SYN; client không có SYN-ACK/RST phù hợp sẽ truyền lại SYN theo TCP stack và cuối cùng báo timeout.

Nếu firewall **REJECT SYN bằng TCP reset**, một TCP RST có thể quay về client, làm connect thất bại nhanh. Nhưng nếu **server B không lắng nghe cổng đích**, chính B cũng có thể phát RST khi nhận SYN. Nếu một middlebox tạo RST mang IP nguồn giống B, client nhìn riêng RST cũng không biết chắc tác giả là ai.

~~~mermaid
flowchart TD
    A["Client phát SYN tới B:443"] --> F{"Thiết bị kiểm tra policy"}
    F -->|"ACCEPT / FORWARD"| B["SYN tới B; B xử lý TCP"]
    F -->|"DROP"| C["Không có phản hồi từ hành động DROP"]
    F -->|"REJECT tcp-reset"| D["Thiết bị thử phát TCP RST về A"]
    B --> E{"B có listener / policy phù hợp?"}
    E -->|"Có"| H["SYN-ACK về A"]
    E -->|"Không"| I["B có thể phát RST"]
    C --> J["A retransmit / timeout nếu vẫn thiếu reply"]
    D --> K["A có thể báo refused/reset nếu RST đến"]
    I --> K
~~~

Một firewall có thể áp quy tắc ở **chiều đi** hoặc **chiều về**. Nếu SYN A→B đi qua nhưng **SYN-ACK B→A bị DROP**, từ client vẫn chỉ thấy SYN retransmission/timeout. Khi đó đổ lỗi “DROP chiều đi” sẽ sai. Muốn phân biệt phải quan sát ít nhất hai điểm hoặc dùng log/counters tương ứng.

## 3. Những phản hồi REJECT thường gặp

### TCP RST

Một TCP RST hợp lệ theo trạng thái kết nối có thể khiến socket báo lỗi nhanh, chẳng hạn **ECONNREFUSED** trong lúc connect hoặc **ECONNRESET** khi kết nối đã thiết lập. Lỗi cụ thể phụ thuộc OS, API, trạng thái TCP, thời điểm RST và việc các thiết bị trung gian xử lý gói. Firewall không bắt buộc dùng TCP RST trong mọi rule REJECT.

### ICMP trên IPv4

Một số thông điệp có thể xuất hiện khi thiết bị muốn báo không thể tới đích:

| ICMPv4 | Ý nghĩa phổ biến | Điều cần phân biệt |
| --- | --- | --- |
| Type 3, Code 3 | Destination Unreachable: Port Unreachable | Có thể do UDP port đóng trên host hoặc firewall trả lời |
| Type 3, Code 13 | Communication Administratively Prohibited | Có thể liên quan chính sách lọc; không xác nhận thiết bị nào |
| Type 3, Code 1 | Host Unreachable | Có thể phản ánh reachability/routing, không mặc định là REJECT rule |
| Type 11 | Time Exceeded | TTL hết hạn, thường dùng cho traceroute; **không phải** bằng chứng REJECT của cổng dịch vụ |

Không xem **mọi ICMP Destination Unreachable đều do firewall REJECT**: router có thể không có route, host có thể không có UDP listener, hoặc thiết bị có chính sách khác. Cần nhìn **type/code, ICMP quotation của gói gốc, IP nguồn thực, vị trí capture, log**.

### ICMPv6

ICMPv6 Destination Unreachable là **Type 1**, với các code như **1 (Communication with destination administratively prohibited)** và **4 (Port unreachable)**. IPv6 phụ thuộc nhiều thông điệp ICMPv6 cho Neighbor Discovery và Path MTU Discovery; chặn ICMPv6 bừa bãi có thể làm hỏng kết nối dù TCP/UDP được cho phép.

**REJECT không phải HTTP 403 theo nghĩa packet-level.** HTTP 403 là **response ứng dụng** sau khi một đường TCP/TLS/HTTP tương ứng đã hoạt động tới HTTP server hoặc proxy. WAF có thể trả HTTP 403/429 trong khi firewall lớp 3/4 không DROP hay REJECT packet. Phải phân biệt đúng tầng.

## 4. Vì sao biểu hiện ở client không luôn phản ánh action firewall?

| Quan sát ở client | Những nguyên nhân có thể | Bằng chứng cần tiếp |
| --- | --- | --- |
| Connect timeout, SYN retrans | DROP trên đường đi/về, route sai, server không trả, SYN-ACK mất, stateful firewall | Capture SYN/SYN-ACK hai phía, logs và routes |
| “Connection refused” ngay | Server port đóng, firewall/proxy phát RST | Capture bên server, firewall action log |
| “Connection reset by peer” sau kết nối | RST từ peer, firewall state timeout, proxy, app reset | RST packet, flow state, log ứng dụng |
| ICMP administratively prohibited | Thiết bị báo cấm theo policy | Type/code, thiết bị phát, matching ACL/rule |
| ICMP port unreachable tới UDP | UDP listener đóng hoặc firewall báo không tiếp nhận | Capture server và firewall, loại luồng |
| ICMP ping thông, TCP 443 timeout | ICMP và TCP đi qua rule khác, không có listener, app/service, route | Test TCP 443, SYN capture và policy theo protocol |
| Traceroute có dấu sao | Hop hạn chế ICMP Time Exceeded hoặc đường quay về không trả | Đo tới đích và đúng cổng ứng dụng, không suy DROP |
| HTTPS trả HTTP 503 | App/backend/upstream hoặc proxy có lỗi HTTP | TCP/TLS thành công, HTTP/request logs |

**Phân biệt thời điểm lỗi:** connect() thất bại trước TCP established khác TLS handshake timeout sau TCP established, khác HTTP 403 sau khi request đã được xử lý. Cùng từ “bị chặn” của người dùng có thể mô tả bất kỳ tình huống nào trong số đó.

## 5. Tường lửa stateful: ACCEPT lúc đầu không bảo đảm mọi packet sau đó được qua

Firewall stateful và conntrack quan sát trạng thái luồng. Một chính sách điển hình cho phép packet thuộc flow đã thiết lập hoặc liên quan, nhưng có thể chặn **NEW, INVALID, asymmetrically routed** hoặc packet không khớp trạng thái mong đợi.

~~~text
Client A -- SYN --> Firewall F -- SYN --> Server B
Client A <-- SYN-ACK -- Firewall F <-- SYN-ACK -- Server B

Nếu hai chiều qua F và state hợp lệ: flow có thể ESTABLISHED.
Nếu chiều về đi qua F khác không có state: có thể bị DROP/REJECT
tùy policy, tính năng HA và cấu hình.
~~~

Các khái niệm cần kiểm tra:

- **NEW / ESTABLISHED / RELATED / INVALID** trong conntrack có ý nghĩa tùy giao thức và nền tảng.
- **NAT state** phải nhất quán: SYN có thể qua SNAT, nhưng SYN-ACK bị gửi tới node khác không có mapping.
- **HA failover** có thể làm mất session state hoặc áp chính sách khác ở active mới.
- **TCP sequence checks, idle timeouts, connection limits** có thể từ chối packet giữa phiên.
- **Rule order** quan trọng với cơ chế first-match; một rule ACCEPT ở phía dưới có thể không bao giờ được dùng nếu packet đã khớp DROP trước.
- **Default policy** có thể là DROP hoặc có kiểu xử lý khác khi không rule nào khớp; ghi lại rule chain/hook thực.

Trên Linux, conntrack và rule chain khác nhau về chức năng. **nf_conntrack_count** cao không tự chứng minh DROP do thiếu state; cần event/log/table-full counter phù hợp. Thiết bị có khả năng offload có thể tạo chênh lệch giữa số packet thấy trong Linux userspace, hardware counters và packet forwarding thực.

## 6. Vẽ đúng đường packet và vị trí policy

Đối với một request HTTPS qua firewall/NAT:

~~~text
Client A         Gateway/LAN        Firewall F        Server B
  [C1] ------------ [C2] ------------ [C3] ------------ [C4]

Chiều đi : A:53124 -> B:443     SYN, TCP data
Chiều về : B:443 -> A:53124     SYN-ACK, TCP ACK/data
~~~

Nếu có SNAT tại F, capture trước F có thể thấy **10.20.1.10:53124 → 203.0.113.80:443**; capture sau F thấy **198.51.100.10:42001 → 203.0.113.80:443**. Ghép đúng **NAT mapping** rồi mới nói hai gói ở hai phía là một flow.

Ghi tối thiểu:

| Thuộc tính | Ví dụ cần ghi | Vì sao cần |
| --- | --- | --- |
| Source thực | IP client, source port, interface, VPN | Tránh đo nhầm client/namespace |
| Destination thực | DNS A/AAAA, IP, TCP/UDP port | Firewall policy thường khớp tuple |
| Giao thức | ICMP, TCP, UDP, HTTP/2 hoặc QUIC | Action có thể khác nhau theo protocol |
| Chiều | Inbound/outbound, return path | SYN đi qua nhưng SYN-ACK bị chặn vẫn timeout |
| Security context | Zone, interface, VLAN, VRF, security group | Cùng IP/port có thể match rule khác |
| NAT | IP:port trước/sau dịch, session state | Phải ghép được flow giữa hai phía |
| Policy | Rule ID, chain/hook, action, priority/order | Biết rule nào thực khớp |
| Thời điểm | Timestamp, timezone, session ID | Liên kết log và capture |
| Kết quả dịch vụ | TCP connect, TLS handshake, HTTP status | Xác minh đúng thao tác người dùng |

**Không có một “firewall duy nhất” trong nhiều hệ thống cloud/container:** host firewall, VPC security group, network ACL, Kubernetes network policy, ingress, service mesh và WAF có thể cùng ảnh hưởng traffic. Network policy chỉ mô tả ý định; data plane/CNI mới quyết định xử lý packet. Khi tìm nguồn DROP/REJECT, phải khoanh từng ranh giới thực.

## 7. Phép thử đầu tiên: tách DNS, route và TCP

Trên Linux, chỉ dùng endpoint lab được cấp phép:

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
ip -4 neigh show
dig api.example.test A +short
dig api.example.test AAAA +short
~~~

Nếu route lookup chọn interface/next hop không mong đợi, hoặc DNS trỏ tới node khác, phép thử cổng có thể đi **không đúng policy** đang điều tra. Với IPv6, dùng route lookup IPv6 tương ứng. Với split DNS, proxy hoặc DoH, kết quả dig ở terminal có thể khác địa chỉ mà ứng dụng thực dùng.

### Đo TCP connect có giới hạn

~~~bash
nc -vz -w 3 203.0.113.80 443
~~~

Lệnh trên phù hợp một số triển khai netcat, nhưng tùy biến thể nc sẽ có tham số khác. Một kết quả “succeeded” chỉ chứng minh TCP connect tại thời điểm thử, không xác minh TLS/HTTP; “refused” và “timed out” là **dấu hiệu**, không phải vị trí firewall được chứng minh.

Đối chiếu bằng curl tới hostname:

~~~bash
curl -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

Đọc rõ giai đoạn lỗi:

1. DNS resolve được hay không?
2. TCP connect được thiết lập không?
3. TLS ClientHello, ServerHello, chứng thư và hostname verification hoàn tất không?
4. HTTP request đã gửi, status và response body thế nào?

Không dùng curl -k/--insecure để che lỗi TLS trong phép nghiệm thu. Nếu dùng proxy, curl có thể kết nối tới proxy thay vì endpoint web; phải ghi đúng đường đi.

### Windows

~~~powershell
Get-Date -Format o
Resolve-DnsName api.example.test -Type A
Resolve-DnsName api.example.test -Type AAAA
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed
curl.exe -v --connect-timeout 5 --max-time 15 https://api.example.test/health
~~~

Sử dụng curl.exe để gọi chương trình curl thực khi PowerShell có alias khác. Test-NetConnection kiểm tra TCP theo phương pháp của công cụ, không tự xác minh chứng thư hay HTTP.

## 8. Đọc firewall rule và counter trên Linux mà không thay đổi policy

### nftables

Trên hệ thống dùng nftables và có quyền đọc phù hợp:

~~~bash
sudo nft list ruleset -a
~~~

Những đoạn cấu hình **minh họa cú pháp**, không phải lệnh để tự áp dụng trên production:

~~~nft
table inet filter {
    chain forward {
        type filter hook forward priority filter; policy accept;

        ip saddr 10.20.1.10 ip daddr 203.0.113.80 tcp dport 443 counter drop
        ip saddr 10.20.1.11 ip daddr 203.0.113.80 tcp dport 443 counter reject with tcp reset
    }
}
~~~

Hai rule minh họa tác động với **hai source IP khác nhau**. Trong nftables, reject với **tcp reset** chỉ hợp lệ cho lưu lượng TCP theo ngữ cảnh thích hợp. Trong bảng inet, có thể gặp REJECT bằng **ICMPx** với kiểu administratively prohibited; cú pháp và khả năng hỗ trợ cần kiểm tra theo bản hệ thống.

**Không sao chép block này vào firewall.** Muốn hiểu behavior, chỉ đọc đúng chain/hook đang xử lý packet; counter được hiển thị khi rule có hỗ trợ và được cấu hình counter. Không có counter trên một rule **không có nghĩa** rule không khớp hoặc traffic không đi qua thiết bị.

### iptables / iptables-nft

Nếu hệ thống dùng iptables:

~~~bash
sudo iptables -S
sudo iptables -vnL INPUT
sudo iptables -vnL FORWARD
sudo iptables -t nat -S
~~~

Một số target minh họa trong output:

~~~text
-A FORWARD -s 10.20.1.10/32 -d 203.0.113.80/32 -p tcp --dport 443 -j DROP
-A FORWARD -s 10.20.1.11/32 -d 203.0.113.80/32 -p tcp --dport 443 -j REJECT --reject-with tcp-reset
~~~

iptables có thể là frontend tương thích với nftables; không mặc định output từ iptables phản ánh toàn bộ chính sách nếu thiết bị dùng nft, eBPF/XDP hoặc offload. Trong Linux firewall, **INPUT** xử lý packet có đích là local host, **FORWARD** xử lý packet đi xuyên qua host, **OUTPUT** xử lý packet do host tạo; kiểm tra chain/hook đúng luồng, chứ không chỉ xem INPUT vì “có firewall”.

Các counter packet/byte có thể tích lũy lâu dài. Chụp **hai mẫu theo thời gian**, ghi giờ và so delta với số probe. Counter tăng ở một rule **không tự chứng minh tất cả packet tăng đó thuộc đúng request lỗi** nếu rule khớp nhiều nguồn/đích.

### Conntrack

~~~bash
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
sudo conntrack -S
~~~

Chỉ chạy nếu hệ thống có conntrack tool và quyền thích hợp. Trên gateway lớn, không dump toàn bộ bảng conntrack để tìm một luồng khi chưa có giới hạn; lọc theo 5-tuple/điểm NAT, hoặc dùng log session đã có. **Conntrack table đầy** và **policy DROP/REJECT** là các cơ chế khác nhau, dù đều làm kết nối thất bại.

## 9. Trong một firewall vendor/cloud: cần tìm log gì?

Tên mục cấu hình và trường log của mỗi vendor khác nhau, nhưng logic chẩn đoán tương tự:

| Nhóm trường | Ví dụ thông tin cần | Cách dùng |
| --- | --- | --- |
| Action/verdict | allow, deny/drop, reject/reset, session end reason | Xác định thiết bị báo xử lý thế nào |
| Rule identity | Policy ID, rule UUID, order/priority, zone | Ghép đúng rule và chỗ khớp |
| Tuple và NAT | Source/destination IP:port, protocol, NAT trước/sau | Khớp đúng flow hai chiều |
| Thời gian | Start/end/last packet, timestamp, timezone | So capture và app errors |
| Stateful tracking | Session created, invalid-state, aged-out, HA failover | Phân biệt new flow và mid-session |
| Security subsystem | IPS, WAF, DLP, TLS inspection, DoS profile | Một engine khác có thể block sau rule allow |
| Counter/resource | Rule hits, drops, resets, session/conntrack capacity | Bằng chứng tác động cùng thời điểm |
| Routing | Egress interface, VRF/zone, selected next hop | Return path và asymmetric routing |

**“DENY” hay “BLOCK” trong log không phải lúc nào cũng là DROP im lặng.** Một số sản phẩm có thể log deny và phát RST, ICMP hoặc thông điệp ứng dụng; muốn gọi REJECT phải xác định action thực hoặc quan sát phản hồi. Ngược lại, không thấy deny log không chứng minh traffic được cho qua: logging có thể tắt, bị rate-limit, packet chết trước policy engine hoặc nằm ở thiết bị khác.

Trong cloud, **security group/stateful policy**, **network ACL/stateless policy**, firewall appliance, load balancer và network policy container có thể có hành vi khác nhau. Không giả định mọi cloud rule deny đều gửi REJECT hay đều silent DROP; kiểm tra tài liệu và flow logs của dịch vụ cụ thể.

## 10. Đối chiếu capture trước và sau firewall

Một phép bắt gói ở client Linux, được giới hạn số lượng:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 -c 200 \
  '(tcp and host 203.0.113.80 and port 443) or icmp'
~~~

Filter **or icmp** giúp quan sát ICMP lỗi do **router/firewall trung gian** phát, vì IP nguồn của ICMP không nhất thiết là IP server. Nếu cần IPv6, dùng bộ lọc có **icmp6** phù hợp và thực hiện phép đo trên đúng IPv6 destination.

Nếu có quyền đọc trên firewall hoặc TAP/SPAN hai phía:

~~~text
C1: Client egress
C2: Firewall inside ingress
C3: Firewall outside egress
C4: Server ingress
~~~

Ghi interface thực, NAT mapping, capture drops, timestamp và nơi capture nằm so với network stack/hardware offload. Trên Linux có thể có offload/GRO/TSO khiến packet trong host capture khác frame trên dây. Một capture thiếu packet không đồng nghĩa packet đã bị firewall DROP.

### Một bảng packet-level để đối chiếu

| C1 | C2 | C3 | C4 | Dấu hiệu mạnh hơn |
| --- | --- | --- | --- | --- |
| SYN phát | SYN vào F | Không thấy SYN ra | Không thấy | Đo rule drop/reject counters và route/ACL; nghi tác động tại F nếu capture tin cậy |
| SYN phát, sau đó RST về | SYN vào F | Không có SYN ra; F log reject tcp-reset | Không thấy SYN | Cơ chế REJECT tại F được củng cố |
| SYN phát | SYN vào F | SYN ra | SYN đến server, server gửi RST | Không phải F đã DROP SYN; cần kiểm tra listener tại server |
| SYN phát | SYN vào F | SYN ra | SYN đến server, server gửi SYN-ACK | Nếu client timeout, điều tra return path |
| TCP established | Flow có data | Dữ liệu đi một chiều | Server nhận data | Nếu HTTP 403, kiểm tra app/WAF chứ không gọi TCP DROP |

**Kết luận phải giới hạn theo điểm đo:** “SYN có tại C2, vắng ở C3, policy F log DROP khớp 5-tuple và timestamp” đáng tin hơn “ping không được nên firewall chặn”. Muốn xác định chính xác nơi mất khi có nhiều middlebox, cần capture hoặc counters ở các điểm chia nhỏ hơn.

### Ai tạo RST? Không kết luận chỉ bằng source IP

Một thiết bị trung gian có thể tạo TCP RST với địa chỉ nguồn tương ứng peer, khiến packet **trông như do server gửi**. TTL, TCP options, IP ID, MAC ở từng segment mạng và timing có thể là dấu hiệu, nhưng **không phải bằng chứng duy nhất**. So **capture phía server** và **firewall reject logs**, hoặc chụp trước/sau middlebox. Nếu server không phát RST nhưng client nhận RST và firewall có log reject, cơ sở xác nhận middlebox mạnh hơn.

## 11. Chẩn đoán TCP và UDP theo giao thức

### TCP: phân biệt SYN bị chặn với reset sau handshake

~~~mermaid
flowchart TD
    A["Connect TCP thất bại"] --> B{"Có SYN rời client không?"}
    B -->|"Không"| C["Kiểm tra local socket, route, bind, ephemeral port"]
    B -->|"Có"| D{"SYN đến server không?"}
    D -->|"Không"| E["So trước/sau firewall, NAT, ACL, capture fidelity"]
    D -->|"Có"| F{"Server trả SYN-ACK hay RST?"}
    F -->|"SYN-ACK"| G["Kiểm tra đường về và firewall state"]
    F -->|"RST"| H["Kiểm tra listener/server và thiết bị tạo reset"]
    E --> I["Đối chiếu rule action/counter/log"]
    I --> J{"DROP, REJECT hay cơ chế khác được chứng minh?"}
~~~

Nếu TCP **đã ESTABLISHED** rồi mới nhận RST, nó không giống REJECT ngay tại SYN. Kiểm tra idle timeout, proxy, TLS inspection, IPS, server application và state tracking. Một RST có thể đến sau nhiều packet được chấp nhận, không có nghĩa rule ban đầu là REJECT.

### UDP: không có TCP handshake hoặc TCP RST

Với UDP, application gửi datagram rồi chờ reply theo giao thức ứng dụng. **Không có response** có thể do DROP, UDP server không phản hồi theo logic, timeout, NAT, route hoặc reply mất. Một firewall/host có thể gửi ICMP Port Unreachable hoặc administratively prohibited; OS/ứng dụng có thể báo **ECONNREFUSED** cho UDP trong một số tình huống ICMP error được chuyển lên socket. Tuy nhiên cơ chế và timing khác TCP, không thể dùng nc TCP để suy ra behavior UDP.

Đối với DNS UDP/53, cần nhìn **request và reply DNS**: RCODE như REFUSED là **mã phản hồi DNS ở lớp ứng dụng**, không đồng nghĩa firewall REJECT packet. Nếu DNS resolver trả REFUSED, một UDP response đã đến; nguyên nhân có thể là policy của DNS server. Nếu UDP bị timeout nhưng TCP/53 DNS hoạt động, kiểm tra đúng protocol/ACL, EDNS, fragmentation, MTU và đường về.

### ICMP và traceroute

ICMP Echo Request bị DROP là một policy riêng với TCP/UDP. Traceroute có dấu sao tại hop trung gian có thể do router rate-limit ICMP Time Exceeded, không chứng minh forwarding DROP tại hop. Luôn đo **giao thức và cổng của ứng dụng thật**; chỉ dùng ICMP như tín hiệu bổ trợ.

## 12. Rule match, NAT, zone và thứ tự ưu tiên

Một firewall có thể có các bước xử lý như prerouting/NAT, route lookup, filter, security profile và postrouting/NAT; **thứ tự cụ thể tùy hệ thống**. Các yếu tố làm rule tưởng đúng nhưng không khớp:

1. **Địa chỉ trước/sau NAT**: rule tại một hook có thể thấy destination đã DNAT hoặc source chưa SNAT; đối chiếu flow log/tuple tại chính điểm áp policy.
2. **Source/destination port**: ephemeral port của client khác port dịch NAT; đừng dựa vào một số port quan sát phía ngoài để đối chiếu bên trong khi chưa biết mapping.
3. **Zone/VRF/interface**: cùng 5-tuple có thể vào interface khác nếu policy routing/VPN đổi.
4. **Priority/first-match/default action**: rule allow nằm dưới một rule block rộng có thể không được dùng.
5. **Stateful vs stateless**: kết nối mới và packet reply không được xử lý như nhau.
6. **IPv4 vs IPv6**: rule chỉ có IPv4 không có nghĩa IPv6 cũng được cho phép hoặc bị chặn.
7. **Sub-rules/security engines**: rule L3/L4 allow nhưng IDS/IPS, application control, WAF hoặc proxy có thể từ chối ở bước sau.
8. **Configuration rollout**: hai firewall HA hoặc hai node cùng pool có policy revision khác nhau.

Khi cần xác định một rule thực sự match, lấy **rule ID/counter delta/log theo tuple và thời điểm**; không sửa bằng cách thêm một rule allow rộng ở đầu danh sách. Thay đổi thử nghiệm có thể mở cổng không mong muốn hoặc phá cách ly tenant.

## 13. Phân tích dấu thời gian và độ trễ lỗi

Một nguồn đôi khi phát hiện từ chối rất nhanh:

~~~text
10:00:00.000 SYN client -> server
10:00:00.005 RST trả về client
10:00:00.006 connect báo ECONNREFUSED
~~~

Một nguồn khác thấy:

~~~text
10:00:00.000 SYN client -> server
10:00:01.xxx SYN retransmit
10:00:03.xxx SYN retransmit
... kết thúc theo timeout của OS/application
~~~

Thời gian trên **chỉ để minh họa**, không phải lịch retransmission cố định của mọi TCP stack. Timeout dài có thể phù hợp DROP, nhưng không đủ xác nhận; phản hồi nhanh có thể phù hợp REJECT, nhưng RST từ server cũng làm nhanh như vậy. ICMP reject có thể bị **rate-limit**, hoặc bị firewall khác lọc, khiến một policy REJECT ở F cuối cùng trông giống DROP tại client.

**Không dựa duy nhất vào số giây** để phân loại. Luôn thu packet capture và log đúng cửa sổ lỗi.

## 14. Tình huống A — DROP SYN chiều đi

**Bối cảnh giả định:** client 10.20.1.10 không kết nối được server 203.0.113.80:443. DNS và route lookup đã đúng. Client gửi SYN nhiều lần rồi timeout.

~~~text
C1 client: SYN, SYN retransmit
C2 firewall inside: cùng SYN
C3 firewall outside: không thấy SYN với tuple đã NAT
Firewall policy log: rule 207, action=DROP, đúng tuple/time
Server C4: không thấy SYN
~~~

**Kết luận trực tiếp có cơ sở:** F đã chặn SYN theo rule 207 trong mẫu đo, nếu capture/filter/counter được xác minh. **Nguyên nhân gốc chưa tự có:** cần xem rule 207 được chủ ý đặt để bảo vệ hệ thống hay cấu hình sai sau thay đổi; không tự thêm allow nếu security policy đang chủ ý chặn.

**Bước tiếp:** so rule order, source zone, destination, service object và change history. Nếu có phê duyệt sửa, thử lại TCP/TLS/HTTP từ đúng client, không chỉ ping.

## 15. Tình huống B — REJECT bằng TCP RST ở gateway

**Bối cảnh giả định:** client 10.20.1.11 kết nối cùng B:443 và nhận “Connection refused” tức thì.

~~~text
C1: SYN -> 203.0.113.80:443
C2: Firewall inside thấy SYN
C3: Không có SYN ra WAN
C2/C1: RST tương ứng được trả về client
Firewall log: rule 208, action=REJECT, reason=tcp-reset
C4 server: không hề nhận SYN
~~~

**Cơ chế trực tiếp:** firewall chủ động từ chối SYN bằng RST; việc server không thấy SYN loại trừ giả thuyết server port đóng trong lần này (khi capture đủ tin cậy). Nếu không có log/capture ở F và server, chỉ có ECONNREFUSED **chưa đủ** để nói F là nguồn RST.

**Kiểm tra tiếp:** rule 208 thuộc security zone nào, có chủ ý chặn nguồn .11 không, change request và expected policy. Không tự đổi REJECT sang DROP để làm thông báo lỗi “đẹp hơn”.

## 16. Tình huống C — Server không có listener, không phải firewall REJECT

**Bối cảnh giả định:** A gọi 203.0.113.80:8443 và nhận connection refused. Firewall log cho phép flow.

~~~text
Firewall inside: SYN tới B:8443
Firewall outside: SYN ra phía B:8443
Server capture: nhận SYN và tự phát RST
Firewall outside/inside: chuyển tiếp RST về A
Server: ss -ltn không có listener TCP/8443
~~~

**Kết luận:** TCP RST do server phát vì cổng không có listener theo phép đo; firewall chỉ forwarding, không REJECT. Kiểm tra service binding, process status, IP lắng nghe, cấu hình ứng dụng và deploy. Không mở rộng ACL vì mở firewall không tạo listener.

## 17. Tình huống D — SYN đi được nhưng SYN-ACK bị DROP chiều về

**Bối cảnh giả định:** sau failover firewall HA, A timeout dù server B đang hoạt động.

~~~text
A/C1: SYN được phát
Server/C4: SYN nhận, SYN-ACK đã phát
Firewall mới: nhận SYN-ACK nhưng log INVALID_STATE -> DROP
A/C1: không nhận SYN-ACK, tiếp tục retransmit SYN
HA log: session synchronization bất thường tại thời điểm failover
~~~

**Nhận định:** lỗi client giống DROP chiều đi nhưng bằng chứng chỉ ra vấn đề **return path/stateful inspection**. Nguyên nhân trực tiếp có thể là firewall drop SYN-ACK do state không hợp lệ. Nguyên nhân gốc về session sync cần log, cấu hình HA, route hai chiều và thời điểm chuyển active trước khi xác nhận.

**Không xử lý:** tắt kiểm tra trạng thái toàn bộ firewall hoặc flush sessions ngay. Thu snapshot, xác minh tuyến hai chiều và tuân quy trình giảm tác động/phê duyệt.

## 18. Tình huống E — UDP DNS trả REFUSED, không phải firewall REJECT

**Bối cảnh giả định:** ứng dụng không phân giải được tên nội bộ. Packet capture:

~~~text
Client -> Resolver: UDP 53 DNS Query
Resolver -> Client: UDP 53 DNS Response, RCODE=REFUSED
Firewall: allow DNS packet hai chiều, không có deny hits
~~~

**Diễn giải:** resolver đã trả một response DNS hợp lệ về mặt trao đổi gói, nhưng từ chối xử lý câu hỏi theo policy DNS. **DNS RCODE REFUSED** khác firewall **REJECT**; cũng không phải silent DROP vì response đã quay về client.

**Kiểm tra:** ACL/query policy của resolver, recursion permission, split DNS và client source; không chỉ đổi firewall rule. Nếu không có DNS response, xem UDP/53 path, MTU, firewall và resolver timeout rồi mới phân loại.

## 19. Tình huống F — TLS/HTTP bị chặn ở tầng cao hơn

**Bối cảnh giả định:** client kết nối TCP 443, TLS handshake thành công, sau khi gửi HTTP request nhận **HTTP 403** từ WAF hoặc ứng dụng.

~~~text
Client: TCP SYN/SYN-ACK/ACK thành công
TLS: chứng thư được xác minh, handshake OK
HTTP: GET /admin trả 403 Forbidden
WAF log: policy application deny, request ID R-403
Firewall L3/L4 log: flow TCP allowed
~~~

**Kết luận:** đường TCP/TLS đã qua; đây là chính sách **HTTP/WAF/application** trả 403, không phải bằng chứng packet-level DROP/REJECT ở L3/L4. Cần xác định request có thực sự hợp lệ và người dùng có quyền không. Không sửa toàn bộ firewall để bỏ 403.

## 20. Tình huống G — REJECT bị lọc nên client vẫn timeout

**Bối cảnh giả định:** một gateway F nhận SYN và log REJECT bằng ICMP administratively prohibited. Capture phía F có ICMP reply rời interface; capture client A không thấy ICMP và ứng dụng timeout.

**Giải thích:** thiết bị trung gian khác hoặc đường về có thể lọc ICMP, có thể có NAT/routing bất đối xứng hoặc capture sai. **Action REJECT tại F đã được quan sát**, nhưng **kết quả nhìn từ client giống DROP** vì thông điệp từ chối không tới đích.

Đây là lý do không thể đồng nhất “timeout = DROP” hoặc “REJECT = lỗi tức thì”. Kiểm tra đường về, ICMP policy, NAT và type/code. Không mở tất cả ICMP thiếu chọn lọc chỉ vì một phép thử; ICMP cần theo chính sách an toàn của mạng.

## 21. Các sai lầm vận hành cần tránh

| Kết luận vội | Cách làm tốt hơn |
| --- | --- |
| “Timeout nghĩa là firewall DROP.” | Chứng minh có SYN, packet biến mất tại đâu và rule/drop log nào khớp |
| “Connection refused nghĩa là firewall REJECT.” | Xác định bên phát RST bằng server/firewall capture và logs |
| “Có RST với source IP server thì do server phát.” | Middlebox có thể tạo RST thay peer; so hai phía |
| “Ping được nên mọi TCP/UDP đều được.” | Policy có thể phân theo protocol/port/source/destination |
| “Traceroute dấu sao chứng minh hop chặn.” | Hop có thể hạn chế ICMP control-plane; đo end-to-end |
| “HTTP 403 chính là firewall REJECT.” | Tách HTTP/WAF/application từ network firewall |
| “DNS REFUSED là UDP REJECT của firewall.” | DNS RCODE trả bởi resolver khác ICMP/TCP reject |
| “Rule ACCEPT tồn tại nên packet phải được qua.” | Kiểm tra priority, chain/hook, NAT, zone, counters |
| “Không có firewall log tức không có block.” | Logging có thể không bật, bị giới hạn hoặc block ở thiết bị khác |
| “Một counter DROP tăng là của request vừa thử.” | So counter delta, đúng tuple, thời gian và log ID |
| “REJECT luôn nhanh hơn DROP.” | ICMP/RST reply có thể bị lọc/rate-limit hoặc mất |
| “Chỉ xem chiều đi đã đủ.” | Đo cả return path, NAT state, HA và asymmetry |
| “Cùng IP:port thì IPv4 và IPv6 cùng policy.” | Hai họ IP và quy tắc có thể khác; ghi địa chỉ thật |
| “Thêm allow any-any sẽ nhanh tìm lỗi.” | Rủi ro phá phân đoạn/an ninh; dùng điều tra đọc và thay đổi có phê duyệt |

## 22. Quy trình điều tra theo thứ tự bằng chứng

1. **Chụp triệu chứng:** ai bị ảnh hưởng, thao tác nào, từ lúc nào, tần suất và lỗi gốc của app (timeout/refused/reset/TLS/HTTP).
2. **Xác định đúng flow:** source và destination IP:port, TCP/UDP/ICMP, DNS A/AAAA, interface, VPN, proxy, NAT và IPv4/IPv6 thực.
3. **Kiểm tra route và tầng dưới:** gateway/ARP/ND, next hop, đường đi và return path; nếu route sai, đừng quy vội cho firewall.
4. **Thử ứng dụng có kiểm soát:** một connect/HTTP/RPC theo quyền được cấp, đủ log timestamp và request ID.
5. **Capture tại client:** SYN, SYN retransmit, RST, ICMP type/code, TCP established, TLS/HTTP; ghi filter và capture loss.
6. **So capture hoặc flow log trước/sau thiết bị:** match NAT tuple, direction, session state, server phản hồi hay không.
7. **Đọc policy đang hiệu lực:** rule ID, thứ tự/hook/zone, action DROP/REJECT, log, counters, HA node và config revision.
8. **Đặt kết luận theo mức bằng chứng:** quan sát packet; nơi chặn; action; nguyên nhân trực tiếp; nguyên nhân gốc chỉ khi có config/history.
9. **Sửa đúng phạm vi nếu được duyệt:** áp rule tối thiểu, kế hoạch rollback, không tắt firewall hay rộng quyền hàng loạt.
10. **Nghiệm thu:** đo lại DNS, TCP, TLS, HTTP/gRPC từ đúng nguồn bị ảnh hưởng cùng điều kiện; theo dõi rule hits, drops/rejects và ứng dụng.

### Các nhánh cần chọn phép đo khác nhau

| Bằng chứng hiện có | Hướng nghi vấn | Công việc tiếp |
| --- | --- | --- |
| Client không phát SYN | Local socket/route/bind/DNS/proxy | Đọc errno, route, source port |
| SYN đến firewall; firewall log DROP và không forward | DROP tại F | Kiểm tra rule, zone, expected policy |
| SYN đến firewall; F tạo RST/ICMP, log REJECT | REJECT tại F | Kiểm tra reject mode, security policy |
| SYN tới server; server tạo RST | Port đóng/server policy | Kiểm tra listener/process và server firewall |
| SYN tới server; SYN-ACK mất trên đường về | Return path/stateful policy | So capture và HA/NAT/route ngược |
| TCP/TLS thành công; HTTP 403 | HTTP/WAF/application rule | Đọc request ID, user authorization và WAF |
| ICMP reject ở gateway nhưng client timeout | Return ICMP bị lọc/mất | So hai phía, type/code, ACL ICMP |

## 23. Bảng ghi nhận incident để không nhầm DROP và REJECT

~~~text
Incident ID / thời gian ISO 8601 và múi giờ:
User action và thông báo lỗi nguyên văn:
Nguồn: host, IP, interface, VLAN/VPN, proxy:
DNS resolver, A/AAAA, IP đích thực, TCP/UDP port:
Route lookup, gateway, policy routing và return path:
NAT trước/sau, session ID, zone và interface:
Client capture: SYN/retrans, RST, ICMP type/code, timestamp:
Firewall inside capture hoặc flow log:
Firewall outside capture hoặc flow log:
Server capture và listener trạng thái:
Rule ID, chain/hook, order, policy revision, HA node:
Action xác nhận: ACCEPT / DROP / REJECT / policy khác:
TCP connection state, conntrack, invalid-state/session expiry:
Capture drops, hardware offload, clock skew và giới hạn dữ liệu:
TLS handshake, certificate status nếu TCP thành công:
HTTP/gRPC request ID, status và server/WAF logs:
Nhóm nguồn/đích đối chứng; phiên lỗi có tái hiện được không:
Giả thuyết và phép thử loại trừ:
Nguyên nhân trực tiếp đã có bằng chứng:
Nguyên nhân gốc / thay đổi liên quan (nếu chứng minh được):
Hướng khắc phục đã được phê duyệt / rollback:
Đối chứng sau sửa: kết nối và tác vụ ứng dụng thật:
Chủ sở hữu, giám sát, tiêu chí hoàn tất:
~~~

### Ví dụ hai kiểu kết luận

**Chưa đủ bằng chứng:**

> “Client không kết nối được TCP 443 và xuất hiện timeout. Có thể có packet loss hoặc policy block ở đường đi; hiện chưa xác định được firewall rule hay thiết bị gây lỗi. Cần capture client, gateway và server cùng thời gian.”

**Đủ bằng chứng để nói về một cơ chế trực tiếp:**

> “Trong phiên thử 10:15:00–10:15:05, SYN từ A:53124 có ở interface inside F; không xuất hiện trên outside F theo NAT mapping đã xác minh. Firewall F log rule 207 action DROP đúng 5-tuple, zone và timestamp, counter rule tăng phù hợp. Server không nhận SYN. Cơ chế trực tiếp là DROP tại F theo rule 207; nguyên nhân gốc của rule này vẫn cần đối chiếu change history và yêu cầu bảo mật.”

Không sửa câu kết luận thành “phần mềm firewall có bug” khi mới chứng minh policy đã chặn.

## 24. Bài tự luyện và gợi ý đáp án

### Bài 1 — Timeout có chắc là DROP?

Client gọi TCP 443, gửi SYN ba lần rồi timeout. Bạn chưa có log firewall hoặc capture phía server. Có thể kết luận rule DROP không?

**Gợi ý:** chưa. Có thể mất SYN chiều đi, SYN-ACK chiều về, server không trả, route/NAT/state sai hoặc drop. Thu packet ở client và hai phía firewall, rồi đối chiếu log/counters.

### Bài 2 — Ai phát RST?

Client nhận RST mang source IP của server và báo connection refused. Capture server cho thấy server chưa từng nhận SYN; firewall log ghi reject tcp-reset đúng flow. Ai có bằng chứng là bên từ chối?

**Gợi ý:** firewall/middlebox đã tạo RST theo bằng chứng; source IP ở packet không đủ xác định tác giả. Kết hợp capture, log và điểm quan sát mới cho cơ sở.

### Bài 3 — Server port đóng

SYN vượt qua F, server nhận rồi phát RST; server không có listener ở TCP 8443. Một người đề nghị thêm firewall allow. Bạn phản hồi thế nào?

**Gợi ý:** firewall đang chuyển tiếp SYN và RST, lỗi trực tiếp là không có TCP listener phù hợp ở server. Kiểm tra service binding/process/config, không thay policy rộng.

### Bài 4 — ICMPv4 administratively prohibited

Client nhận ICMP Destination Unreachable type 3 code 13. Có thể nói “router X REJECT theo ACL” ngay không?

**Gợi ý:** đây là tín hiệu cấm theo chính sách, nhưng chưa rõ thiết bị phát hoặc rule nào; xem source IP, quoted original packet, firewall capture/log và đường đi. Không suy chỉ từ type/code.

### Bài 5 — DNS REFUSED

Ứng dụng nhận DNS response RCODE REFUSED qua UDP 53, nhưng người vận hành gọi đó là “firewall REJECT DNS”. Có đúng không?

**Gợi ý:** không. Resolver đã gửi DNS response ở lớp ứng dụng; xem recursion/query policy. Firewall REJECT là cơ chế packet-level thường qua ICMP hoặc reset phù hợp.

### Bài 6 — TCP bị timeout sau failover

Server phát SYN-ACK nhưng node firewall HA mới đánh dấu INVALID_STATE và DROP trên chiều về. Tại client hiện triệu chứng gì và nên điều tra phía nào?

**Gợi ý:** client có thể retransmit SYN và timeout, giống chặn chiều đi. Đối chiếu return path, conntrack/HA state sync và log node mới thay vì mở rule outbound.

### Bài 7 — HTTP 403 khác gì REJECT?

Client đã kết nối TCP, xác minh TLS xong và nhận HTTP 403 do WAF rule. Có phải L3/L4 REJECT không?

**Gợi ý:** không. HTTP 403 là response tầng HTTP; kiểm tra request/authorization, WAF log và policy ở lớp ứng dụng. TCP/TLS đã thành công cho phiên thử.

### Bài 8 — Đếm counter

Một rule DROP hiển thị 10.000 packets, sau khi test tăng lên 10.100. Có thể nói chính 100 packet thử bị drop không?

**Gợi ý:** chưa. Counter tổng hợp cho nhiều flow có thể tăng song song; cần thời điểm, rule match tuple cụ thể, log/capture và lưu ý counter reset/hardware offload.

### Bài 9 — Reject nhưng client vẫn timeout

Firewall đã tạo ICMP admin-prohibited và capture thấy gói rời interface; client không thấy ICMP, ứng dụng timeout. Hãy giải thích.

**Gợi ý:** reject reply có thể mất hoặc bị lọc/rate-limit trên đường về, NAT/asymmetry hoặc capture chưa đủ. Action ở F đã là REJECT nhưng quan sát cuối cùng giống silent DROP.

### Bài 10 — IPv6

IPv4 TCP 443 kết nối được, IPv6 TCP 443 timeout. Có thể kết luận ứng dụng server hỏng không?

**Gợi ý:** chưa. DNS A/AAAA và route IPv6 có thể chọn đường/firewall khác; kiểm tra IPv6 policy, ICMPv6 thiết yếu, listener IPv6, capture và return path.

### Bài 11 — Stateful ACL

Firewall policy có rule allow new flow theo chiều đi, nhưng response qua node khác không có conntrack state. Kết nối vẫn lỗi. Tại sao?

**Gợi ý:** stateful inspection yêu cầu tình trạng phù hợp cho packet chiều về; asymmetric routing hoặc HA sync thiếu có thể làm response bị DROP/REJECT. Đo cả hai chiều và state của từng node.

### Bài 12 — Viết kết luận có trách nhiệm

Bạn có log firewall rule 207 DROP khớp 5-tuple và timestamp, capture inside có SYN, outside không có, server không nhận. Hãy phân biệt cơ chế trực tiếp và nguyên nhân gốc.

**Gợi ý:** cơ chế trực tiếp là rule 207 tại F DROP SYN; nguyên nhân gốc vì sao rule tồn tại hoặc trở nên sai cần change history, policy intent, deployment và đối chứng trước/sau. Không gọi bug firmware chỉ từ packet loss.

## Ghi nhớ

**DROP** thường bỏ packet **không phản hồi chủ động**, còn **REJECT** từ chối và **thử phát tín hiệu** như TCP RST hoặc ICMP/ICMPv6. **Timeout không chứng minh DROP, connection refused không chứng minh firewall REJECT, và HTTP 403 hay DNS REFUSED là kết quả lớp ứng dụng khác với packet-level reject.** Hãy xác định đúng 5-tuple, protocol, zone, NAT, rule order, stateful/return path; so capture **client – trước firewall – sau firewall – server** với logs và counters đúng thời điểm. Chỉ thay chính sách sau khi chứng minh cơ chế, đánh giá mục tiêu bảo mật, có phê duyệt và rollback; nghiệm thu bằng DNS, TCP, TLS, HTTP/gRPC của tác vụ người dùng thực.
