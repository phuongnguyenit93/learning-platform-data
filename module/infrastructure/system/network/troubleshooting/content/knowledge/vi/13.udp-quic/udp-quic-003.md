# Đọc ICMP Port Unreachable và giới hạn khi không nhận thông điệp lỗi

Máy khách gửi một gói UDP tới dịch vụ nhưng không nhận được phản hồi. Sau hai giây, công cụ báo *timeout*. Có phải cổng đích đã đóng? **Chưa thể kết luận.** UDP không có bước bắt tay kết nối tương đương TCP SYN/SYN-ACK; một ứng dụng có thể nhận gói mà không trả lời, thiết bị trung gian có thể loại gói trong im lặng hoặc thông điệp ICMP báo lỗi có thể không quay về được. Ngược lại, khi bắt gói thấy **ICMP Destination Unreachable – Port Unreachable**, ta có tín hiệu lỗi cụ thể hơn, nhưng vẫn phải xác minh ai phát thông điệp và nó liên quan đến gói UDP nào.

Bài học thuộc chương **UDP và QUIC** của mô-đun **NETWORK_TROUBLESHOOTING**. Người học sẽ thực hành diễn giải chính xác ICMP Port Unreachable, phân biệt với timeout và các loại ICMP khác, theo dõi DNS/UDP và QUIC/HTTP/3 qua packet capture, route và log. Trọng tâm là **bằng chứng ở đúng tầng giao thức và điểm quan sát** trước khi thay đổi firewall, NAT, DNS hoặc cấu hình dịch vụ theo phỏng đoán.

> **Giới hạn ví dụ:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là các dải địa chỉ dành cho tài liệu. `dns.example.test` và `api.example.test` cũng là tên minh họa. Thay bằng đích **được phép kiểm tra** và IP thực trước khi dùng lệnh. Không coi timeout khi gửi tới IP tài liệu là kết quả mạng thật.

## 1. UDP nói gì và không nói gì?

UDP (User Datagram Protocol) cung cấp cơ chế truyền **datagram** với cổng nguồn/đích và checksum, nhưng bản thân giao thức **không thiết lập phiên, không xác nhận đã nhận, không tự truyền lại, không bảo đảm thứ tự hoặc giao hàng**. Các giao thức chạy phía trên có thể tự xây dựng tính tin cậy: DNS thường có cơ chế retry ở resolver/client; QUIC triển khai ACK, loss recovery và congestion control ở tầng vận chuyển trên UDP.

~~~mermaid
flowchart LR
    A["Ứng dụng client"] -->|"Datagram UDP tới IP:port"| R["Router / firewall / NAT"]
    R --> B["Máy đích"]
    B -. "Có ứng dụng và muốn trả lời" .-> A
    B -. "Không có socket nhận phù hợp: có thể gửi ICMP Port Unreachable" .-> A
    R -. "Policy drop hoặc không có đường: có thể không trả gì" .-> A
~~~

Ba quan sát khác nhau cần tách:

| Quan sát phía client | Có thể kết luận | **Chưa** thể kết luận |
| --- | --- | --- |
| Nhận **phản hồi ứng dụng** hợp lệ, khớp request | Một đường trao đổi hai chiều của **giao thức đó** hoạt động tại thời điểm đo | Mọi loại lưu lượng UDP/QUIC hoặc mọi endpoint đều tốt |
| Nhận **ICMP Port Unreachable** liên quan gói UDP | Có một thiết bị trên đường phản hồi đã báo không thể chuyển giao gói tới cổng/đích theo ngữ cảnh cụ thể | Tất cả router trên tuyến đều hỏng; ứng dụng đích chắc chắn đã chết |
| Không nhận phản hồi ứng dụng **và** không nhận ICMP | Chưa thấy câu trả lời trong khoảng đo | Cổng mở, cổng đóng, datagram đã tới đích hay đang bị firewall lọc |

Tương tự, API `sendto()` trả thành công thường có nghĩa hệ điều hành **chấp nhận datagram để xử lý gửi**; nó không bảo đảm datagram đã tới ứng dụng đích. Một UDP socket gọi `connect()` trên Linux/Windows thường chỉ gán peer mặc định và lọc/mặc định hóa cách gửi/nhận; đó **không phải bắt tay kết nối qua mạng** như TCP.

## 2. ICMP Port Unreachable: xác định đúng type, code và họ IP

**ICMP là giao thức điều khiển/phản hồi lỗi của IP**, khác UDP. Một gói UDP đến nơi nhưng không có socket hoặc ứng dụng phù hợp nhận ở cổng đích có thể dẫn tới phản hồi ICMP Port Unreachable. Thiết bị bảo mật cũng có thể chủ động sinh thông điệp từ chối; không phải lúc nào IP nguồn của thông điệp cũng là máy đích ứng dụng.

| Họ IP | Thông điệp | Type | Code | Ý nghĩa cơ bản |
| --- | --- | ---: | ---: | --- |
| **ICMPv4** | Destination Unreachable | **3** | **3** | Port Unreachable |
| **ICMPv6** | Destination Unreachable | **1** | **4** | Port Unreachable |
| ICMPv4 | Destination Unreachable | 3 | 4 | Fragmentation needed and DF set; liên quan path MTU, **không phải port** |
| ICMPv6 | Packet Too Big | 2 | 0 | Gói quá lớn cho đường đi; liên quan PMTU, **không phải port** |
| ICMPv4 | Time Exceeded | 11 | 0 | TTL expired in transit; thường xuất hiện trong traceroute |
| ICMPv6 | Time Exceeded | 3 | 0 | Hop limit exceeded in transit; thường xuất hiện trong traceroute |

Chú ý **ICMPv4 type 3/code 3 khác ICMPv6 type 1/code 4**. Nếu chỉ nhớ «type 3 là Port Unreachable» sẽ đọc sai: trên IPv4 type 3 là cả **nhóm Destination Unreachable**, còn trên IPv6 type 3 là **Time Exceeded**.

Ví dụ rút gọn về IPv4:

~~~text
T = 0 ms:  Client 192.0.2.10:53000  -> Server 198.51.100.20:9999  UDP
T = 9 ms:  Server 198.51.100.20     -> Client 192.0.2.10        ICMP
           Type 3 (Destination Unreachable), Code 3 (Port Unreachable)
           Nội dung ICMP trích một phần gói UDP đã gây lỗi
~~~

Đây là **đầu ra minh họa**. Trong mạng thực, cần xác nhận phản hồi có đi đúng với gói đã gửi không; chỉ nhìn timestamp gần nhau mà không xem nội dung ICMP là chưa đủ.

### 2.1. ICMP báo lỗi cho một gói cụ thể, không phán quyết cả dịch vụ

Thông điệp ICMP lỗi thường mang một phần **gói IP gây lỗi**, bao gồm IP header và phần đầu dữ liệu để client ghép với datagram gốc. Với UDP, các trường quan trọng là:

- IP nguồn/đích **bên trong phần trích** của gói bị lỗi.
- Protocol `UDP`, cổng nguồn và cổng đích nếu phần trích đủ dài.
- IP nguồn của **gói ICMP ở ngoài** — thiết bị đã báo lỗi.
- Type, code, thời điểm, interface bắt gói và ngữ cảnh NAT.

Một firewall hoặc router có thể phản hồi bằng địa chỉ interface/loopback của nó. Vì vậy **IP nguồn ICMP không nhất thiết bằng IP đích của datagram UDP**. Đường đi có NAT có thể làm địa chỉ/cổng trong gói được trích khác giá trị trước NAT; ghép 5-tuple với bảng NAT/log nếu cần.

### 2.2. Nguyên nhân phổ biến dẫn đến Port Unreachable

1. Datagram unicast thực sự đến host, nhưng không có UDP socket phù hợp đang lắng nghe tại IP:port đó.
2. Dịch vụ chỉ bind ở interface/IP khác; chẳng hạn server chỉ bind `127.0.0.1:9999` nhưng gói đến `198.51.100.20:9999`.
3. Firewall/host policy chọn **reject** bằng ICMP Port Unreachable thay vì im lặng drop; hành vi phụ thuộc nền tảng và rule.
4. NAT/port-forward không có mapping phù hợp hoặc một thiết bị trung gian chủ động trả ICMP thay cho host đích.
5. Dịch vụ đã restart, socket đóng hoặc port thay đổi giữa thời điểm probe và khi phản hồi.

**Không đủ để kết luận:** «ứng dụng ngừng chạy». Cần xác nhận đúng địa chỉ IP, họ IP, namespace, socket bind, thời điểm và thiết bị tạo ICMP.

## 3. ICMP Port Unreachable khác gì với «không có phản hồi»?

~~~mermaid
flowchart TD
    A["Gửi một UDP datagram được phép kiểm tra"] --> B{"Client có nhận phản hồi?"}
    B -- "Phản hồi ứng dụng" --> C["Kiểm payload/protocol, source và thời gian"]
    B -- "ICMP Port Unreachable" --> D["Xem IP nguồn ICMP, type/code, quoted packet, NAT"]
    B -- "Không có phản hồi" --> E["Chưa biết trạng thái cổng; cần điểm đo khác"]
    E --> F["Kiểm capture client và server, route hai chiều, ACL/NAT, UDP listener"]
    D --> G["Đối chiếu socket bind / firewall reject / dịch vụ"]
    F --> H["Kết luận theo bằng chứng tại đúng chặng"]
    G --> H
~~~

Không nhận ICMP **không chứng minh cổng UDP đang mở**. Có nhiều lý do hợp lệ để không có thông điệp:

| Tình huống | Vì sao không có ICMP? | Cách tìm bằng chứng |
| --- | --- | --- |
| Dịch vụ thực sự nhận datagram nhưng **không cần trả lời** | Giao thức một chiều, gói không hợp lệ hoặc app bỏ qua request | Capture ở server, counter request, log parser hoặc ứng dụng |
| Firewall ở giữa dùng **DROP** | Rule bỏ gói trong im lặng, không sinh ICMP | Counter/trace của rule, capture trước–sau firewall |
| Router hoặc host **rate-limit ICMP** | Thông điệp lỗi bị giới hạn để bảo vệ control plane | So nhiều mẫu có giới hạn, log/rate-limit counters nếu có |
| **Đường trả ICMP bị chặn** | ICMP có thể phát ra nhưng không tới được client | Capture gần host gửi ICMP và phía client; kiểm route chiều về |
| **NAT/conntrack xử lý khác dự kiến** | Phần trích không khớp mapping hoặc policy không cho ICMP quay lại | NAT translation/session log, tuple trước/sau NAT |
| **Quy tắc không phát ICMP trong một số trường hợp** | Một số lớp gói đích broadcast/multicast, gói lỗi hoặc fragment không thích hợp thường không kích hoạt ICMP lỗi; chi tiết tùy IPv4/IPv6 | Xem loại địa chỉ, dạng gói, cấu hình protocol và điểm capture |
| **Ứng dụng/OS không trình bày lỗi** | ICMP tới host nhưng không hiển thị ngay cho công cụ UDP, hoặc đã ghép vào socket khác | Packet capture phía client, `recvmsg()`/socket error nếu ứng dụng hỗ trợ |
| **Lỗi route hoặc link** | Gói không tới được đích và thiết bị trên đường không tạo/phát thông báo có thể quan sát | Interface counters, route, ARP/ND, capture từng chặng |

Quy tắc không gửi ICMP lỗi cho một số tình huống giúp ngăn phản xạ/bão lỗi. Không nên dùng các quy tắc này để khẳng định **mọi** multicast hoặc mọi datagram lớn đều không thể có thông báo ICMP: chẳng hạn **ICMPv6 Packet Too Big** có ngoại lệ theo ngữ cảnh. Với một bài điều tra cụ thể, phải xét **đúng họ IP và loại gói**.

### Vì sao gửi nhiều gói liên tục có thể làm phép thử kém tin cậy?

Việc bắn UDP probe với tần suất lớn có thể kích hoạt ICMP rate limiting, firewall IPS hoặc chính sách chống abuse. Khi đó càng gửi nhiều càng dễ **không nhận ICMP**, tạo kết luận sai về trạng thái đích. Giới hạn số lần gửi, khoảng thời gian, TTL và phạm vi; chỉ gửi tới dịch vụ/thiết bị được cấp phép kiểm tra.

## 4. Vì sao UDP «không có handshake» quan trọng trong chẩn đoán?

TCP SYN được trả bằng SYN-ACK hoặc RST trong nhiều trường hợp, nhưng UDP không có cơ chế tương đương ở tầng vận chuyển. Kết quả của một chương trình gửi UDP phụ thuộc vào **giao thức ứng dụng**:

- **DNS trên UDP/53:** client gửi DNS query có transaction ID, QNAME, QTYPE; nếu resolver hoạt động và chấp nhận truy vấn, nó thường trả DNS response tương ứng (NOERROR, NXDOMAIN, SERVFAIL, REFUSED...). Timeout khác RCODE.
- **Syslog UDP/514:** một datagram log có thể được nhận mà không có phản hồi theo yêu cầu giao thức. Không có response từ server không chứng minh port đã đóng.
- **RTP/voice hoặc dữ liệu cảm biến:** có thể nhận theo một chiều; cần dựa vào số gói, jitter/loss báo cáo bởi ứng dụng/receiver, không chỉ một probe `nc -u`.
- **QUIC/HTTP/3 trên UDP/443:** QUIC có handshake, ACK và kiểm soát lỗi ở **tầng QUIC**, dù UDP không có handshake TCP. Client mong chờ phản hồi QUIC hợp lệ trong quá trình thiết lập phiên, không chỉ một ICMP.

Hãy phân biệt **«không có phản hồi ở tầng ứng dụng»** với **«không có ICMP lỗi»**. Hai hiện tượng có thể xảy ra đồng thời nhưng chúng là hai loại bằng chứng khác nhau.

### Một số công cụ báo «UDP port open» không đáng tin nếu không có phản hồi

Nhiều công cụ thử UDP không thể xác nhận port mở chỉ vì `sendto()` không lỗi. Ví dụ chế độ UDP của các biến thể `nc`/`netcat` khác nhau, `nc -u -z` có thể báo thành công trước khi ICMP quay về hoặc không có cách quyết định đích có nhận hay không. Trong thuật ngữ kiểm tra cổng, kết quả *open|filtered* nghĩa là **chưa phân biệt được** cổng mở nhưng im lặng hay bị firewall lọc; nó không phải xác nhận port mở.

**Phương pháp tốt hơn:** gửi một request đúng giao thức có response được định nghĩa, hoặc dùng capture/counter/log ở phía nhận. Nếu cần xác nhận syslog UDP, xem máy syslog **đã ghi đúng message và thời điểm** thay vì chờ syslog tự trả lời.

## 5. Đọc ICMP Port Unreachable trong packet capture

### 5.1. Bắt gói trên client Linux

Chọn **interface và đích được phép kiểm tra**; trước hết xác minh IP/interface thật. Ví dụ:

~~~bash
# Đọc IP nguồn, interface ra và route dự kiến:
ip -br address
ip route get 198.51.100.20

# Bắt giới hạn các gói ICMPv4/ICMPv6 và UDP (có thể phải dùng sudo).
# Thay interface nếu cần; -i any có giới hạn về thông tin lớp 2.
sudo tcpdump -ni any -vv -c 80 \
  '(icmp or icmp6 or udp port 9999)'

# Nếu chỉ kiểm DNS hoặc QUIC, giới hạn thêm theo port được phép:
sudo tcpdump -ni any -vv -c 80 \
  '(icmp or icmp6 or udp port 53 or udp port 443)'
~~~

Filter `udp port 443` cho thấy **gói UDP mang QUIC hoặc giao thức UDP khác**, không mặc nhiên chứng minh đã được QUIC giải mã. `icmp` trong BPF là ICMPv4; `icmp6` là ICMPv6 khi công cụ/libpcap hỗ trợ. Bắt ở cổng `any` trên Linux có thể dùng cooked capture và không hiển thị đầy đủ MAC/VLAN; cũng không tự nhìn thấy lưu lượng của namespace khác nếu không đúng điểm quan sát.

### 5.2. Phân biệt các trường trong Wireshark

Display filter tham khảo:

~~~text
# ICMPv4 Destination Unreachable / Port Unreachable
icmp.type == 3 && icmp.code == 3

# ICMPv6 Destination Unreachable / Port Unreachable
icmpv6.type == 1 && icmpv6.code == 4

# Tất cả UDP, hoặc tập trung UDP/53 và UDP/443
udp
udp.port == 53
udp.port == 443

# IPv4 fragmentation needed (PMTU), KHÁC Port Unreachable
icmp.type == 3 && icmp.code == 4

# ICMPv6 Packet Too Big (PMTU), KHÁC Port Unreachable
icmpv6.type == 2
~~~

Trong Wireshark, mỗi dòng trên là **một filter độc lập**; các dòng bắt đầu bằng dấu `#` là chú thích giải thích trong tài liệu, **không** phải một biểu thức cần dán cùng toàn bộ khối vào thanh Display Filter.

Khi xem một ICMP Port Unreachable, lưu lại:

1. **Outer IP source/destination:** ai gửi thông báo lỗi đến đâu?
2. **ICMP type/code:** có đúng Port Unreachable, hay Time Exceeded/Packet Too Big?
3. **Original IP/UDP packet được trích:** source/dest IP, source/dest UDP port, IP family; có khớp datagram đã gửi?
4. **Timestamp và interface:** gói được phát khi nào, ICMP tới khi nào; có NAT, tunnel, proxy hoặc firewall trên đường không?
5. **Tần suất:** một thông báo cho một gói không chứng minh mọi gói đến cùng cổng đều bị từ chối.

### 5.3. Tại sao đôi khi một ICMP không khớp được request?

- Gói ICMP có thể đến **muộn** sau khi ứng dụng đã retry với cổng nguồn khác hoặc socket đã đóng.
- ICMP có thể do router ở giữa gửi, trích gói trước/sau NAT, nên địa chỉ bên trong không khớp ngay với capture client.
- Packet capture có thể bắt giữa phiên, chỉ còn một đoạn nội dung trích hoặc đã bị offload/tunnel làm phức tạp việc ghép.
- Nhiều request UDP sử dụng cùng source port; phải dùng timestamp và payload/transaction ID của giao thức ứng dụng khi thích hợp.
- IP nguồn bên ngoài ICMP có thể không phải điểm đích; đừng gán lỗi cho server chỉ vì đó là tên IP trong URL.

Một công cụ hiển thị `Connection refused` khi dùng UDP có thể đang phản ánh **ICMP lỗi bất đồng bộ** từ kernel. Điều này hữu ích nhưng cần biết socket/API và lần gửi nào gây ra lỗi; thông báo hệ điều hành **không luôn ánh xạ một-một** với request ứng dụng cuối cùng.

## 6. Thực hành phân biệt DNS/UDP timeout và ICMP Port Unreachable

DNS là ví dụ phù hợp vì request UDP thường mong chờ phản hồi có cấu trúc. Trước khi chạy, xác nhận IP resolver được phép truy vấn, chính sách DNS nội bộ và quyền quan sát.

~~~bash
# 10.0.0.53 là resolver nội bộ GIẢ ĐỊNH.
# Một truy vấn UDP/53, giới hạn thời gian và số lần thử.
dig @10.0.0.53 example.com A +time=2 +tries=1

# Đối chứng bằng DNS qua TCP/53 (chỉ khi server/policy cho phép).
dig +tcp @10.0.0.53 example.com A +time=2 +tries=1

# Xem tuyến tới DNS server (không chứng minh UDP/53 được phép):
ip route get 10.0.0.53
~~~

### Phân biệt bốn trường hợp

| Kết quả quan sát | Diễn giải có căn cứ | Điều cần kiểm tra |
| --- | --- | --- |
| UDP nhận DNS response `NOERROR`, `NXDOMAIN`, `SERVFAIL` hoặc `REFUSED` | Resolver **đã trả lời ở tầng DNS**; đó không phải timeout | QNAME/QTYPE, RCODE, answer, authoritative/recursive policy |
| UDP nhận ICMPv4 type 3/code 3, trích UDP/53 đúng resolver | Có phản hồi báo không thể chuyển giao UDP tới port 53 trong đường đó | IP phát ICMP, socket DNS bind UDP/53, firewall reject, NAT |
| UDP timeout nhưng TCP/53 trả DNS response | **Có sự khác biệt theo protocol**; chưa xác định điểm chặn UDP | Firewall UDP 53, DNS listener UDP, đường phản hồi, DNS rate limit |
| UDP lẫn TCP đều timeout, không có ICMP | Chưa phân biệt host down, route lỗi, firewall drop hay DNS process không trả | Capture client/server, ARP/ND, route, ACL, listener, log |

**TCP/53 hoạt động không đồng nghĩa UDP/53 hoạt động** và ngược lại. Cả hai là hai vận chuyển có thể được firewall/ứng dụng xử lý khác nhau; khi cần trả lời DNS lớn hoặc có cờ truncated (TC), DNS có thể chuyển từ UDP sang TCP. Không sửa DNS record nếu quan sát chỉ ra chính gói UDP không tới được resolver.

Nếu cần xem socket UDP trên DNS server Linux được phép truy cập:

~~~bash
# Xem UDP listener với PID/process khi đủ quyền:
sudo ss -lunp

# Chỉ nhìn socket đang bind cổng 53 trong namespace hiện tại:
sudo ss -lunp '( sport = :53 )'

# Đọc UDP counters tổng quan; snapshot phải so theo thời gian:
nstat -az
~~~

`ss` báo một UDP socket ở `127.0.0.1:53` **không có nghĩa** resolver chấp nhận gói gửi tới `10.0.0.53:53`. Cần xem bind address thực tế, namespace, firewall và packet capture ở server. Trên hệ thống dùng proxy DNS, container hoặc service mesh, socket thật có thể nằm ở thành phần khác.

## 7. Trên Windows: giới hạn của công cụ khi thử UDP

Trong PowerShell, các phép đo đọc trạng thái:

~~~powershell
# Xem UDP socket/endpoint và PID của tiến trình:
Get-NetUDPEndpoint |
  Select-Object LocalAddress,LocalPort,OwningProcess

# Lọc nếu máy đang chạy dịch vụ UDP/53:
Get-NetUDPEndpoint -LocalPort 53

# Truy vấn DNS theo cấu hình resolver của Windows:
Resolve-DnsName -Name example.com -Type A

# Truy vấn một resolver xác định trong mạng được phép kiểm tra:
Resolve-DnsName -Name example.com -Type A -Server 10.0.0.53

# Chỉ thử TCP 443; KHÔNG dùng kết quả này để kết luận UDP/443:
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

`Get-NetUDPEndpoint` cho biết các endpoint UDP **trên chính máy chạy lệnh**, không phải cổng đang mở trên một server xa. `Test-NetConnection -Port` kiểm tra **TCP**, không cung cấp phép thử UDP tương đương chỉ bằng việc đổi số cổng.

Nếu DNS từ PowerShell lỗi, phải phân biệt **RCODE hợp lệ của DNS**, timeout và lỗi vận chuyển. Khi cần chứng minh có ICMPv4/ICMPv6, dùng công cụ capture được tổ chức cho phép, ví dụ Wireshark hoặc tracing tích hợp của Windows theo hướng dẫn vận hành. Không kết luận «cổng UDP mở» từ việc lệnh PowerShell kết thúc không lỗi nếu không có phản hồi ứng dụng.

## 8. Traceroute UDP: Port Unreachable đôi khi là dấu hiệu *thành công*

Một điểm dễ nhầm là **UDP traceroute cổ điển** thường gửi probe tới các cổng UDP cao, tăng TTL dần. Router trung gian thường trả **ICMP Time Exceeded** khi TTL hết; khi probe đến đích nhưng **không có UDP listener ở cổng cao được thử**, chính máy đích có thể trả **ICMP Port Unreachable**. Công cụ traceroute dùng thông điệp này để nhận biết **đã tới đích**.

~~~text
TTL=1: Client -> R1                 R1 -> Client: ICMP Time Exceeded
TTL=2: Client -> R1 -> R2           R2 -> Client: ICMP Time Exceeded
TTL=3: Client -> R1 -> R2 -> Host   Host -> Client: ICMP Port Unreachable
                                      ^ có thể là tín hiệu UDP traceroute đến đích
~~~

**Điều đó không có nghĩa «máy chủ không có Internet» hoặc «mọi dịch vụ đều tắt».** Nó chỉ nói gói UDP probe đã được phản hồi là không thể chuyển giao đến cổng UDP được thử (giả sử nguồn và phần trích phù hợp với host đích). Dịch vụ HTTPS/TCP/443 hoặc QUIC/UDP/443 có thể vẫn hoàn toàn bình thường.

Trên Linux, một số bản traceroute hỗ trợ:

~~~bash
# Ví dụ cấu trúc lệnh; thay IP tài liệu bằng đích được phép thử.
traceroute -n -q 3 -w 2 198.51.100.20

# Nếu cần so sánh phương pháp probe TCP/443:
traceroute -n -T -p 443 -q 3 198.51.100.20
~~~

`-n` bỏ reverse DNS, `-q` giới hạn probe mỗi TTL, `-w` liên quan timeout (đơn vị phụ thuộc công cụ). Traceroute TCP dùng giao thức khác, có thể đi qua firewall/ECMP khác; kết quả khác UDP traceroute không phải mâu thuẫn. Trên Windows, `tracert` truyền thống dùng ICMP Echo chứ không phải UDP port cao. Khi báo cáo phải ghi **công cụ, phiên bản, mode probe và cổng**.

## 9. QUIC trên UDP/443: không có ICMP chưa nói được điều gì

**QUIC** là giao thức vận chuyển hiện đại chạy trên UDP, cung cấp mã hóa TLS 1.3 tích hợp, multiplexed streams, ACK và cơ chế phục hồi mất gói/congestion control. **HTTP/3** sử dụng QUIC; HTTP/2 truyền thống thường đi qua TLS/TCP. Mặc dù cùng gọi API HTTPS, đường UDP/443 và TCP/443 có thể được quản lý bằng chính sách khác nhau.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Gateway / Firewall
    participant S as Server QUIC/UDP 443
    C->>F: UDP/443 QUIC Initial
    F->>S: Chuyển tiếp Initial nếu policy cho phép
    S-->>F: QUIC Initial/Handshake hoặc Retry/Version Negotiation nếu thích hợp
    F-->>C: Phản hồi QUIC hợp lệ
    Note over C,S: Bắt tay QUIC/TLS và xác thực hoàn tất theo giao thức
    C->>S: HTTP/3 request (sau khi phiên hỗ trợ)
    S-->>C: HTTP/3 response
~~~

Sơ đồ chỉ là **một luồng thành công minh họa**; đường đi thực tế có thể qua load balancer/CDN, NAT, proxy hoặc các lần thử lại.

### Các dấu hiệu cần phân biệt

| Dấu hiệu ở client/pcap | Điều nó hỗ trợ | Điều chưa được chứng minh |
| --- | --- | --- |
| Client phát **QUIC Initial** trên UDP/443 | Ứng dụng **đã cố gắng** khởi tạo QUIC tới một IP | Gói đến server, cổng mở hay QUIC handshake thành công |
| Có ICMP Port Unreachable khớp Initial | Thiết bị phản hồi thông báo không thể chuyển giao tới cổng UDP đích theo ngữ cảnh đó | Server QUIC chắc chắn đang tắt; cần kiểm IP nguồn ICMP và NAT |
| Không có ICMP và không có QUIC response | Chưa quan sát được phản hồi | UDP bị chặn, server im lặng, đường về lỗi, rate limit, QUIC không tương thích hay MTU |
| Có **Version Negotiation** hợp lệ | Server/endpoint QUIC đang phản hồi yêu cầu phiên bản (cần xác minh hợp lệ và ngữ cảnh) | HTTP/3 đã thiết lập thành công |
| Có **Retry** hợp lệ | Endpoint yêu cầu client xác thực địa chỉ/tiếp tục handshake theo cơ chế QUIC | Ứng dụng HTTP/3 đã hoạt động |
| Có **CONNECTION_CLOSE** của QUIC | Peer đang đóng kết nối theo nguyên nhân trong QUIC, nếu có thể giải mã và tin cậy | Nhất thiết là firewall/UDP port đóng |
| HTTP/3 trả response hợp lệ | Một phiên QUIC và HTTP/3 tới đích đo đã hoạt động | Toàn bộ mạng UDP đều tốt hoặc các path khác không có lỗi |

Không có **ICMP Port Unreachable** không phải bằng chứng handshake QUIC thành công. Một máy chủ QUIC có thể **im lặng với datagram không hợp lệ** hoặc không phản hồi một số packet theo chính sách chống lạm dụng. Ngược lại, packet loss hoặc ICMP unreachable có thể ảnh hưởng tới QUIC nhưng QUIC có cơ chế phát hiện/recovery riêng.

### 9.1. So HTTP/3 và HTTP/2 theo đúng năng lực công cụ

Trên hệ thống có `curl` bản hỗ trợ HTTP/3:

~~~bash
# Kiểm build hỗ trợ HTTP/3 không; tìm Features: HTTP3.
curl -V

# Chỉ chạy nếu curl build hỗ trợ --http3-only:
curl --http3-only -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health

# Đối chứng HTTP/2 trên TCP/TLS (nếu server và curl hỗ trợ):
curl --http2 -v --connect-timeout 5 --max-time 15 \
  https://api.example.test/health
~~~

Tên hostname là ví dụ; thay bằng endpoint thật có quyền thử. `--http3-only` **không khả dụng trên mọi bản/build curl**. Hãy xem `curl -V`, ghi protocol **thật sự được thương lượng** trong log; `--http2` có thể không ép thành công HTTP/2 nếu phía server không hỗ trợ. Ngoài ra `curl` có thể sử dụng proxy, DNS khác hoặc IP CDN khác; phải ghi **IP đích, hostname/SNI, proxy và thời điểm** trước khi so.

Nếu HTTP/2 qua TCP/443 thành công nhưng HTTP/3 qua UDP/443 thất bại, bằng chứng chỉ ra **sự khác biệt theo đường/protocol**, chưa kết luận firewall đang chặn UDP. Cần kiểm server có bật HTTP/3, bản QUIC tương thích, ALPN/TLS, tải, NAT, UDP port policy, gói Initial đến server không và phản hồi có quay về không.

### 9.2. PMTU và kích thước datagram: đừng nhầm với Port Unreachable

QUIC có yêu cầu liên quan kích thước datagram ban đầu và thực hiện Path MTU Discovery theo thiết kế. Trên tuyến có tunnel/overlay hoặc path MTU thấp, gói UDP lớn hơn khả năng truyền có thể gây blackhole hoặc cần cơ chế **Packet Too Big/fragmentation needed** để hỗ trợ phát hiện MTU.

Đó **không phải** ICMP Port Unreachable:

- **IPv4 Destination Unreachable type 3/code 4:** yêu cầu phân mảnh nhưng DF bật, liên quan PMTU.
- **ICMPv6 Packet Too Big type 2:** báo kích thước gói vượt MTU của chặng.
- **ICMP Port Unreachable:** IPv4 type 3/code 3 hoặc IPv6 type 1/code 4, liên quan chuyển giao tới cổng.

Ngay cả khi **không có** ICMP Packet Too Big, ứng dụng QUIC có thể có cơ chế **Datagram Packetization Layer PMTU Discovery (DPLPMTUD)** hoặc chiến lược kiểm tra kích thước khác tùy triển khai. Phép thử UDP payload nhỏ thành công **không chứng minh** các gói QUIC lớn sẽ đi qua ổn định.

## 10. Kết hợp packet capture, socket và firewall/NAT log

Một cách chắc chắn hơn là theo dõi **cùng datagram**, ở những điểm đo khác nhau:

~~~mermaid
flowchart LR
    C["Client capture\nCó phát UDP?"] --> F1["Firewall ingress\nCó nhận?"]
    F1 --> F2["Firewall egress\nCó chuyển tiếp?"]
    F2 --> S["Server capture\nCó nhận đúng port?"]
    S -. "Response / ICMP" .-> F2
    F2 -. "Return path" .-> C
~~~

Ghi IP nguồn/đích, cổng, IP family, timestamp, đường đi thực tế, NAT translations, policy action và phản hồi tương ứng. Trên một thiết bị, **counter trên ingress tăng nhưng egress không tăng** có thể là dấu hiệu cần xem rule/drop; phải loại trừ offload, queue, mirror sai vị trí và bộ đếm không tương đồng.

### 10.1. Quan sát trên máy chủ

~~~bash
# Trên server Linux, đọc trạng thái listener UDP:
sudo ss -lunp

# Xem listener UDP/443 nếu server thực sự phục vụ QUIC:
sudo ss -lunp '( sport = :443 )'

# Bắt giới hạn UDP/443 và ICMP trên đúng interface thực tế:
sudo tcpdump -ni any -vv -c 100 \
  '(udp port 443 or icmp or icmp6)'
~~~

**Có UDP listener `:443` không chứng minh HTTP/3 hoạt động**, vì có thể là QUIC của ứng dụng khác hoặc socket bind ở namespace khác. **Không có UDP listener trên host cũng chưa chứng minh dịch vụ không tồn tại** nếu QUIC terminate ở load balancer/CDN, proxy hoặc pod khác. Hỏi sơ đồ hệ thống và kiểm đúng nơi kết thúc kết nối.

### 10.2. NAT và đường về

Datagram UDP thường được NAT/conntrack theo tuple và thời gian; mapping có thể hết hạn nếu kết nối không có lưu lượng trong một khoảng. Nếu client giữ UDP session lâu nhưng thiết bị NAT xóa mapping, gói phản hồi có thể không tìm được đường về dù client vẫn nghĩ phiên đang hoạt động.

Khi ICMP lỗi quay lại, thiết bị NAT/firewall cũng phải **ghép thông điệp ICMP với flow gốc** dựa trên gói được trích; chính sách và hỗ trợ ICMP tracking phụ thuộc nền tảng. Sự vắng mặt ICMP ở client có thể là lỗi đường hồi đáp hoặc chính sách NAT, không nhất thiết máy đích chưa phát ICMP.

Nếu dùng firewall stateful và bất đối xứng, gói UDP hoặc ICMP phản hồi có thể qua thiết bị khác không có state phù hợp. Để đánh giá, cần xem **hai hướng tại cùng thời điểm**, không chỉ `ip route get` một chiều ở client.

## 11. Năm tình huống phân tích có bằng chứng

### Ca A — DNS/UDP 53 nhận Port Unreachable

**Dữ liệu giả định:** client `192.0.2.10:53000` gửi DNS query UDP/53 đến `198.51.100.20`; capture thấy ICMPv4 type 3/code 3 do `198.51.100.20` phát, trích đúng UDP source/dest. Trên host đích không có socket UDP/53 bind ở địa chỉ được hỏi.

**Nhận định:** bằng chứng nhất quán với gói DNS tới host nhưng **không có listener UDP phù hợp**. Kiểm dịch vụ DNS, bind address, namespace, firewall host, thời điểm restart. Không đổi record DNS hay cache của client khi UDP chưa tới được một resolver hợp lệ.

### Ca B — UDP không phản hồi vì firewall im lặng loại gói

**Dữ liệu giả định:** client phát UDP/9999; không nhận ứng dụng response hoặc ICMP. Capture phía server không thấy datagram; bộ đếm một rule `DROP UDP/9999` trên firewall trung gian tăng đúng thời điểm và tuple.

**Nhận định:** đây là bằng chứng mạnh về **policy drop**, không phải «cổng đích mở». Nếu cổng này được thiết kế không được phép truy cập, đây có thể là **hành vi bảo mật đúng**. Chỉ đề xuất thay đổi nếu đã đối chiếu chính sách và có phê duyệt.

### Ca C — Có UDP listener nhưng ứng dụng không có phản hồi

**Dữ liệu giả định:** server có socket UDP/514, capture thấy syslog datagram của client, log collector ghi nhận message; client không thấy ICMP hay UDP response.

**Nhận định:** ứng dụng **đã nhận và xử lý** theo cơ chế một chiều. Không có phản hồi là **bình thường của phép thử**, không được gọi là timeout giao dịch hai chiều nếu giao thức không yêu cầu reply.

### Ca D — TCP/443 tốt, QUIC/UDP/443 không hoàn tất

**Dữ liệu giả định:** `curl --http2` thành công; `curl --http3-only` gửi Initial nhưng không có QUIC response. Client cũng không thấy ICMP. Capture tại server chưa có, chưa biết server có bật HTTP/3 hay không.

**Nhận định:** mới chứng minh HTTP/2/TCP path hoạt động và **chưa có kết quả QUIC hợp lệ**. Kiểm capability HTTP/3, DNS/CDN endpoint, UDP policy, server bind, QUIC logs, đường đi/về và MTU. **Không** kết luận mặc định firewall drop hoặc port UDP đóng khi thiếu ICMP.

### Ca E — UDP traceroute đến đích sinh Port Unreachable

**Dữ liệu giả định:** traceroute Linux gửi probe UDP tới port cao, gặp ICMP Time Exceeded từ các router; hop cuối trả ICMPv4 type 3/code 3 có quoted packet khớp đích. HTTPS qua TCP/443 vẫn bình thường.

**Nhận định:** ICMP Port Unreachable ở đây **là tín hiệu traceroute đến cổng UDP thử nghiệm tại đích**, không phải lỗi kết nối HTTPS. Cần ghi phương pháp probe, không dùng thông báo của cổng cao để suy toàn bộ server không hoạt động.

## 12. Quy trình chẩn đoán thay vì dựa vào im lặng

~~~mermaid
flowchart TD
    A["Ghi ứng dụng, IP:port, UDP/QUIC, nguồn và thời điểm"] --> B["Xác nhận client có thực sự phát datagram?"]
    B --> C{"Có phản hồi ứng dụng hợp lệ?"}
    C -- "Có" --> D["Đối chiếu payload, txn/connection ID, RTT và log"]
    C -- "Không" --> E{"Có ICMP lỗi liên quan datagram?"}
    E -- "Có" --> F["Xác định IPv4/v6 type-code, quoted UDP, nguồn ICMP"]
    F --> G["Khoanh vùng host port closed / firewall reject / NAT / PMTU"]
    E -- "Không" --> H["Chưa biết closed hay filtered hay app im lặng"]
    H --> I["Capture client/server; xem listener, firewall/NAT logs và route hai chiều"]
    G --> J["Đối chiếu thiết kế trước thay đổi"]
    I --> J
    D --> J
~~~

Một quy trình thực tế:

1. **Xác định chính xác giao thức:** UDP thuần, DNS/UDP, QUIC/HTTP/3 hay traffic khác; nếu là tên miền, ghi IP A/AAAA **thực sự được chọn**.
2. **Xác nhận gói đi:** client có phát UDP không, IP nguồn và cổng nguồn nào, interface và gateway nào; kiểm route và VPN/proxy nếu có.
3. **Phân loại phản hồi:** response ứng dụng, ICMP Port Unreachable, ICMP lỗi loại khác, hay không có gì. Ghi type/code theo đúng **IPv4 hoặc IPv6**.
4. **Ghép ICMP với datagram:** xem outer IP, gói được trích, 5-tuple trước/sau NAT, timestamp. Nếu không ghép được, chỉ nói «quan sát thấy ICMP» chứ chưa quy nó cho lần gửi đang lỗi.
5. **Từ im lặng, chuyển sang đo tại điểm khác:** kiểm packet ở firewall ingress/egress và server; socket bind, logs, counters, return path, ICMP rate limit và offload.
6. **Với QUIC**, xem phản hồi QUIC/handshake, client/server logs và protocol thật đã thương lượng; so TCP/HTTP2 chỉ là đối chứng khác protocol.
7. **Với gói lớn/MTU**, phân biệt Packet Too Big/fragmentation needed với Port Unreachable, tránh gộp mọi ICMP type 3 thành «port đóng».
8. **Kết luận theo mức chứng cứ:** cổng không có listener ở host, firewall reject/drop, phản hồi bị chặn, hoặc chưa đủ dữ liệu; chỉ thay policy/route sau khi đối chiếu yêu cầu hệ thống.

### Mẫu biên bản sự cố UDP/QUIC

~~~text
Timestamp/múi giờ, thiết bị nguồn, namespace/VPN/proxy:
Ứng dụng và giao thức: DNS/UDP, syslog, QUIC/HTTP3, khác:
IP nguồn:port -> IP đích:port, IPv4 hay IPv6:
Hostname/QNAME nếu có, IP thực tế được chọn:
Cổng và socket listener ở đích (bind IP, PID, namespace):
Capture tại client: phát UDP? response/ICMP type-code? quoted packet?
Capture tại server: có nhận UDP? có gửi response/ICMP?
Firewall ingress/egress và NAT mapping/log:
Nếu QUIC: client Initial, Retry/VN/Handshake, HTTP3 negotiated?
Nếu MTU: datagram size, ICMP PTB/fragmentation needed, tunnel:
Giao dịch ứng dụng thành công/thất bại và log tương ứng:
Bằng chứng khẳng định:
Giả thuyết chưa kiểm chứng và phép đo kế tiếp:
Thay đổi được phê duyệt, tiêu chí kiểm chứng, phương án quay lui:
~~~

## 13. Bài tập tự đánh giá

| Quan sát | Kết luận hoặc bước kiểm tra hợp lý |
| --- | --- |
| UDP gửi tới cổng 9999, `sendto()` thành công, không thấy response | Chỉ biết kernel chấp nhận thao tác gửi; **không** có bằng chứng server nhận hay port mở |
| Capture thấy ICMPv4 type 3/code 3 trích đúng UDP/9999 | **Port Unreachable** trong IPv4; xác minh ai phát ICMP, listener, firewall reject hoặc NAT |
| Capture thấy ICMPv6 type 1/code 4 | **Port Unreachable** trong IPv6; khác type/code IPv4 |
| Capture thấy ICMPv4 type 3/code 4 | **Fragmentation needed/DF set**, vấn đề PMTU; không phải port đóng |
| ICMPv6 type 3/code 0 hiện trong traceroute | **Time Exceeded**; không nhầm với Destination Unreachable |
| DNS resolver trả `NXDOMAIN` bằng UDP | Đã có phản hồi DNS; tên không tồn tại trong ngữ cảnh trả lời, không phải UDP timeout |
| DNS UDP timeout, TCP/53 trả lời | Có sự khác biệt theo transport; kiểm UDP listener, firewall, NAT và đường trả về |
| Syslog UDP trên server đã ghi message, client không nhận UDP reply | Có thể **đúng thiết kế một chiều**; log server là bằng chứng nhận |
| TCP 443 hoạt động, QUIC UDP 443 không response và không ICMP | Chưa biết firewall drop hay server không hỗ trợ; kiểm QUIC Initial, endpoint, policy và capture phía đích |
| UDP traceroute nhận ICMP Port Unreachable từ đích | Có thể **đã đến đích** của probe UDP cổng cao; không suy HTTP/3 lỗi |
| Firewall có rule DROP cùng tuple và server không thấy UDP | Bằng chứng mạnh về policy drop; không nhận ICMP là điều có thể dự kiến |
| Không thấy QUIC response khi datagram lớn, vẫn có các gói nhỏ qua | Kiểm path MTU, tunnel overhead, ICMP PTB và cơ chế DPLPMTUD; chưa quy do port unreachable |

## 14. Điều cần ghi nhớ

**ICMP Port Unreachable là một phản hồi lỗi có cấu trúc; không thấy ICMP không phải tín hiệu cổng đang mở.** IPv4 dùng Destination Unreachable type 3/code 3; IPv6 dùng type 1/code 4. Đọc đúng họ IP, nguồn phát thông điệp, nội dung trích datagram và đường NAT/return path mới có thể ghép lỗi với một request cụ thể.

Với UDP, câu trả lời đáng tin cậy nhất thường là **phản hồi đúng giao thức ứng dụng** hoặc bằng chứng server đã nhận gói. Với QUIC, đánh giá QUIC Initial/Handshake và HTTP/3 thực sự, chứ không dùng kết quả TCP/443 hay sự vắng mặt ICMP làm bằng chứng thay thế. Nếu không có phản hồi, hãy kiểm đúng cổng, đúng protocol, capture hai đầu, firewall/NAT và log; chỉ kết luận lỗi sau khi chứng minh nơi datagram bị từ chối hoặc biến mất, thay vì thay cấu hình theo phỏng đoán.
