# Phân biệt capture filter với display filter

## 1. Tình huống mở đầu: “Không thấy gói” có nghĩa gì?

Ứng dụng trên máy `192.0.2.10` kết nối đến `api.example.com` gặp lỗi: TCP 443 đôi khi thành công nhưng TLS chờ rất lâu, còn HTTP/3 không hoạt động. Kỹ sư mở Wireshark, đặt **capture filter** `tcp port 443` và bắt gói trong hai phút. Anh không thấy DNS, ICMP hay UDP; sau đó kết luận “không có DNS lỗi, không có ICMP báo MTU và client không thử QUIC”.

Kết luận này **không được bằng chứng hỗ trợ**. Capture filter `tcp port 443` chủ động **loại bỏ** DNS qua UDP/TCP 53, ICMP và QUIC qua UDP 443 trước khi những gói đó được giữ trong capture. Không thể dùng một file chỉ chứa TCP 443 để chứng minh các giao thức khác không xuất hiện trên đường mạng. Nếu dùng **display filter** `tcp.port == 443` sau khi thu một capture rộng hơn, có thể xóa filter hiển thị để quay lại xem DNS/ICMP/UDP **đã được thu**; hai thao tác có hệ quả hoàn toàn khác.

Bài này thuộc chương **Bắt gói tin**, mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là luyện quy trình chẩn đoán theo tầng DNS, IP, routing, TCP, TLS, HTTP/gRPC và QUIC; dùng công cụ và log để khoanh vùng nguyên nhân **không thay cấu hình theo phỏng đoán**. Trọng tâm là **phân biệt capture filter với display filter**, biết khi nào dùng từng loại, viết đúng cú pháp và giải thích giới hạn chứng cứ.

Sau khi học, bạn có thể:

1. Giải thích nơi và thời điểm **capture filter** tác động, sự khác biệt với **display filter** trong Wireshark/TShark.
2. Viết biểu thức capture theo cú pháp **libpcap/pcap-filter (thường được biên dịch thành BPF)** và biểu thức display theo **Wireshark display-filter language**, không trộn cú pháp.
3. Chuyển những câu hỏi phổ biến (host, subnet, chiều nguồn/đích, TCP/UDP port, SYN/RST, DNS, TLS, ICMP) thành bộ lọc thích hợp.
4. Hiểu vì sao **HTTP code, DNS query name, TCP analysis retransmission, TLS handshake type** thường phải phân tích bằng display filter sau khi đã bắt đủ packet.
5. Dùng `tcpdump`, Wireshark và `tshark` có giới hạn về thời gian, số packet, snaplen, interface và quyền riêng tư.
6. Phân biệt “packet không được capture”, “packet được capture nhưng bị display filter ẩn”, “packet mất ngay ở capture engine” và “packet không đi qua điểm đo”.
7. Biết thiết kế capture đủ rộng để không bỏ sót chứng cứ **nhưng không thu thập dữ liệu ngoài mục đích**, rồi bàn giao báo cáo có thể tái lập.

> **Nguyên tắc nền:** Một gói không có trong **tập dữ liệu đã giữ** không thể được display filter làm xuất hiện trở lại. Ngược lại, gói đã giữ nhưng đang bị ẩn bởi display filter vẫn có thể quan sát khi thay/clear bộ lọc.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và `2001:db8::/32` là dải ví dụ dành cho tài liệu. Tên `api.example.com` là minh họa. Chỉ bắt lưu lượng và truy cập thiết bị mà bạn được phép; mọi đường dẫn lưu pcap dưới đây phải thay bằng nơi lưu được tổ chức phê duyệt.

## 2. Hai loại filter nằm ở hai bước khác nhau

### 2.1. Capture filter: chọn packet *trước khi ghi lại*

**Capture filter** được cấu hình ở thời điểm thu packet. Với hệ sinh thái libpcap/Npcap, nó dùng ngôn ngữ **pcap-filter** (thường gọi *BPF filter*). Bộ lọc chọn packet nào được **chuyển tới tiến trình capture/ghi lại** từ luồng packet tại điểm quan sát. Tùy hệ điều hành, interface, driver và capture backend, phần lọc có thể được thực thi trong kernel/driver hoặc một lớp phần mềm; không mặc định mọi thiết bị đều offload/áp kernel giống nhau.

Ví dụ:

~~~text
host 192.0.2.10 and tcp port 443
~~~

Trong một capture tại interface Ethernet phù hợp, điều kiện này chọn TCP traffic cổng 443 có **một đầu IP** là `192.0.2.10`. Những packet DNS, ICMP, UDP/QUIC và TCP từ/đến các host khác **không được giữ** theo điều kiện đó, dù chúng thực sự có đi qua interface.

Ưu điểm: giảm dữ liệu cần xử lý/lưu, giảm rủi ro thu thập quá rộng, có thể giảm áp lực tài nguyên. Nhược điểm: nếu điều kiện sai hoặc quá chặt, **mất chứng cứ không thể khôi phục** từ chính file capture đó; phải tạo phép thu mới ở thời điểm có thể tái hiện.

### 2.2. Display filter: chọn packet *sau khi có dữ liệu*

**Display filter** của Wireshark/TShark được đánh giá trên packet đã được giữ và **giải mã/dissect** theo giao thức mà công cụ nhận ra. Nó chọn những frame/packet **được hiển thị hoặc đưa vào phân tích sau lọc**, không tự thay đổi packet gốc trong file đã mở.

Ví dụ:

~~~text
ip.addr == 192.0.2.10 && tcp.port == 443
~~~

Khi mở cùng file pcap/pcapng, có thể thay display filter thành `dns`, `icmp`, `tcp.analysis.retransmission` hoặc xóa filter để xem tập dữ liệu đầy đủ **nếu những packet đó đã được thu từ đầu**.

Ưu điểm: biểu thức giàu ngữ nghĩa ở nhiều tầng, lọc được header field và một số thông tin ứng dụng đã được giải mã, có thể thay đổi nhiều lần. Nhược điểm: không lấy lại packet bị capture filter bỏ, không giải mã được nội dung mã hóa nếu thiếu thông tin hợp lệ, và không thay thế giới hạn nguồn đo/capture loss.

### 2.3. Sơ đồ pipeline

~~~text
Traffic đi qua điểm đo (NIC, veth, VPN, SPAN, loopback...)
                         |
                         v
             Capture backend / tap
                         |
                         v
          CAPTURE FILTER (pcap/BPF syntax)
          - gói không match bị bỏ khỏi tập thu
          - gói match tiếp tục tới ứng dụng capture
                         |
                         v
      Snaplen, buffer, file pcap/pcapng hoặc live packets
                         |
                  Dissector/protocol analysis
                         |
                         v
          DISPLAY FILTER (Wireshark syntax)
          - gói không match tạm ẩn khỏi view
          - có thể đổi/clear để xem lại packet đã giữ
                         |
                         v
               Packet list, stream, statistics
~~~

Sơ đồ cố ý lược giản: thứ tự copy, truncate snaplen, BPF thực thi ở kernel/driver và UI hiển thị có thể khác giữa môi trường. **Điều không đổi về mặt chẩn đoán:** capture filter hạn chế **những gì còn trong capture**, còn display filter hạn chế **những gì nhìn thấy từ capture**.

### 2.4. So sánh nhanh

| Tiêu chí | Capture filter | Display filter |
| --- | --- | --- |
| Thời điểm | Khi thu packet, trước khi giữ vào tập capture | Khi xem/phân tích packet đã thu, kể cả live view |
| Cú pháp thường dùng | libpcap/pcap-filter, BPF | Wireshark display-filter language |
| Ví dụ IP | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| Ví dụ TCP port | `tcp port 443` | `tcp.port == 443` |
| Kết quả với packet không match | Không được giữ theo filter đó | Đã giữ thì chỉ bị ẩn khỏi view |
| Thay đổi sau khi thu | Không phục hồi packet bị bỏ | Đổi/clear dễ dàng trên file đang có |
| Lọc HTTP status, DNS name | Không trực tiếp theo field đã decode như Wireshark | Có thể dùng `http.response.code`, `dns.qry.name` khi protocol được decode |
| Lọc retransmission qua phân tích TCP | Không có cùng semantic Wireshark expert analysis | Có heuristic `tcp.analysis.retransmission` |
| Thu dữ liệu nhạy cảm | Giảm phạm vi thu nếu chọn đúng | **Không giảm dữ liệu đã nằm trong file gốc** |
| Hiệu năng | Có thể giảm lượng packet đến ứng dụng capture | Có thể tốn CPU để decode/filter một file lớn |
| Sai sót điển hình | Lọc quá hẹp dẫn đến thiếu gói quyết định | Tưởng “không hiển thị” nghĩa “không có trong pcap” |

## 3. Cú pháp capture filter: đọc từ bên trái là điều kiện packet

Ngôn ngữ pcap-filter dùng các qualifier như **type, direction, protocol**:

~~~text
host 192.0.2.10
src host 192.0.2.10
dst host 198.51.100.20
net 192.0.2.0/24
tcp port 443
udp dst port 53
src port 53124
not arp
tcp and (port 443 or port 8443)
(host 192.0.2.10) and (tcp or udp)
~~~

Các biểu thức là ví dụ dùng khi capture backend hỗ trợ pcap-filter với link-layer type tương ứng.

### 3.1. Host, nguồn, đích, subnet

| Câu hỏi | Capture filter | Lưu ý |
| --- | --- | --- |
| Packet liên quan một IP (hai chiều)? | `host 192.0.2.10` | Thường match IP nguồn **hoặc** đích |
| Chỉ packet do client gửi? | `src host 192.0.2.10` | Không có reply từ server |
| Chỉ packet đến client? | `dst host 192.0.2.10` | Không có chiều request client gửi |
| Packet thuộc subnet nguồn? | `src net 192.0.2.0/24` | Không thay cho mọi nguồn sau NAT |
| Packet tới server IP cụ thể? | `dst host 198.51.100.20` | Qua LB/DNAT server backend có thể khác |
| IPv6 theo một địa chỉ? | `ip6 and host 2001:db8::20` | Không match IPv4 |
| Chỉ IPv4? | `ip` | Loại ARP, IPv6 và nhiều giao thức khác |
| Chỉ IPv6? | `ip6` | ICMPv6 nằm trong IPv6 |
| Chỉ Ethernet MAC? | `ether host 02:00:00:00:00:10` | Chỉ phù hợp link type có Ethernet address khả dụng |

**Bẫy quan trọng:** `src host 192.0.2.10` chỉ lấy **một chiều**; nếu đang điều tra TCP timeout/return path, phải bắt cả packet từ server và tới client hoặc có capture đối xứng tại hai điểm. `host 192.0.2.10` dễ hơn khi chưa biết chiều mất.

### 3.2. Protocol, port và logic

| Ý định | Capture filter | Điều không được suy |
| --- | --- | --- |
| TCP port 443 hai chiều | `tcp port 443` | Không thấy QUIC UDP 443 |
| UDP port 443 hai chiều | `udp port 443` | Không thấy TCP/TLS 443 |
| TCP hoặc UDP port 443 | `(tcp or udp) and port 443` | Không thấy ICMP Packet Too Big |
| DNS cổng truyền thống | `udp port 53 or tcp port 53` | Không thấy DoH/DoT chỉ nhờ cổng 53 |
| Client tới server HTTPS TCP | `src host 192.0.2.10 and dst host 198.51.100.20 and tcp dst port 443` | Không giữ chiều server→client |
| Cả TCP 443 và ICMP | `tcp port 443 or icmp or icmp6` | Phạm vi ICMP có thể lớn, cần quản trị lượng thu |
| Không lấy ARP | `not arp` | Có thể mất chứng cứ ARP khi lỗi L2 |
| Chỉ TCP SYN có bit SYN | `tcp[tcpflags] & tcp-syn != 0` | Bao gồm SYN-ACK; không chỉ SYN khởi đầu |

Luôn thêm **dấu ngoặc** khi pha `and`/`or`/`not` để người đọc thấy đúng logic mong muốn. Ví dụ:

~~~text
host 192.0.2.10 and (tcp port 443 or udp port 443 or icmp or icmp6)
~~~

vẫn **không bảo đảm** giữ mọi ICMP error có liên quan: IP nguồn/đích của chính gói ICMP có thể là **router trung gian** và client/VPN gateway, không khớp host của inner service. Nếu đang điều tra PMTUD, cần xét packet ICMP quote flow và nơi nhận thông báo.

### 3.3. Không đặt cú pháp Wireshark trong ô capture

Hai câu dưới đây **không tương đương về ngôn ngữ**:

~~~text
CAPTURE FILTER:
    host 192.0.2.10 and tcp port 443

DISPLAY FILTER:
    ip.addr == 192.0.2.10 && tcp.port == 443
~~~

`ip.addr == ...` là tên field/cú pháp so sánh của Wireshark, **không** phải pcap-filter hợp lệ. Ngược lại, `host 192.0.2.10` là cú pháp pcap, không phải display-filter expression tương ứng. Hai công cụ có grammar riêng; không thể copy y nguyên giữa hai ô.

### 3.4. BPF ở đây không đồng nghĩa mọi eBPF program

Thuật ngữ **BPF** trong việc viết capture filter thường nói đến biểu thức libpcap được biên dịch sang dạng bytecode/filter mà backend hỗ trợ. Linux còn có **eBPF** phục vụ XDP, tc, tracing, security và dataplane. Không mặc định một câu pcap-filter như `tcp port 443` có thể dùng nguyên văn như một chương trình XDP/eBPF; đó là các ngữ cảnh và API khác nhau.

## 4. Cú pháp display filter: lọc theo trường protocol đã được decode

Display filter Wireshark/TShark dùng tên field và toán tử:

~~~text
ip.addr == 192.0.2.10
ip.src == 192.0.2.10
ip.dst == 198.51.100.20
ipv6.addr == 2001:db8::20
tcp.port == 443
tcp.srcport == 443
tcp.dstport == 443
udp.port == 443
dns
tls
icmp
icmpv6
~~~

Các toán tử phổ biến gồm `==`, `!=`, `>`, `<`, `>=`, `<=`, `&&`, `||`, `!`. Nên đặt ngoặc rõ nhóm:

~~~text
(ip.addr == 192.0.2.10) && (tcp.port == 443)
(tcp.port == 443) || (udp.port == 443)
(ip.src == 192.0.2.10) && (ip.dst == 198.51.100.20)
!(arp) && (ip || ipv6)
~~~

### 4.1. Display filter có ngữ nghĩa ứng dụng

| Câu hỏi | Display filter ví dụ | Điều kiện/giới hạn |
| --- | --- | --- |
| DNS packets Wireshark nhận diện | `dns` | Một số DNS qua TLS/HTTPS/QUIC không nhìn thấy nội dung |
| Query tên cụ thể | `dns.qry.name == "api.example.com"` | Phải decode được DNS; chuỗi/tên có thể được chuẩn hóa |
| DNS trả NXDOMAIN | `dns.flags.rcode == 3` | Xem thêm query ID/server và response flag |
| TCP SYN đầu, không ACK | `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Chỉ trong TCP đã được giải mã |
| TCP RST | `tcp.flags.reset == 1` | RST không tự chỉ ra ai gây lỗi |
| TCP retransmission nghi vấn | `tcp.analysis.retransmission` | Heuristic phụ thuộc dữ liệu capture đủ và trình tự quan sát |
| HTTP response 5xx | `http.response.code >= 500` | Chỉ với HTTP được giải mã; HTTPS mã hóa thường không hiện status |
| TLS ClientHello | `tls.handshake.type == 1` | Phụ thuộc version, dissector và packet có đủ bytes |
| ICMPv4 fragmentation needed | `icmp.type == 3 && icmp.code == 4` | Chỉ IPv4 ICMP; cần xét PTB về đúng endpoint |
| ICMPv6 Packet Too Big | `icmpv6.type == 2` | Chỉ ICMPv6 |
| Một TCP conversation | `tcp.stream == 4` | Stream index do Wireshark gán theo file; không phải định danh giao thức toàn cục |
| Một UDP conversation | `udp.stream == 2` | Chỉ khi trường/phiên bản Wireshark hỗ trợ |
| Packet được ghi với frame dài | `frame.len > 1500` | Offload/encapsulation/capture point có thể làm hiểu sai “trên dây” |

Field tồn tại và tên chính xác có thể thay đổi qua các bản Wireshark hoặc cách nhận diện protocol. Dùng danh sách field/autocomplete của bản đã cài và mở phần **Packet Details** để xem field nào thực sự xuất hiện. Một filter cú pháp hợp lệ nhưng không match gì **không chứng minh** protocol không tồn tại: có thể do mã hóa, sai dissector, thiếu packet hoặc capture filter ban đầu.

### 4.2. Display filter không tự giải mã traffic mã hóa

Ví dụ bạn bắt đủ TCP 443 tới `api.example.com`:

- `tcp.port == 443` có thể hiện nhiều packet.
- `tls.handshake.type == 1` có thể tìm ClientHello khi giao thức được nhận diện và bytes đủ.
- `http.response.code >= 500` thường **không match HTTPS payload mã hóa**, trừ khi có cơ chế giải mã hợp pháp được cấu hình hoặc traffic HTTP plaintext nằm trong file.

Không có `http.response.code` trong capture HTTPS **không** chứng minh server chưa trả HTTP response. Ở TLS 1.3, nhiều handshake messages sau ServerHello cũng được mã hóa; packet capture không có bí mật phiên có giới hạn quan sát.

Không thu private key, secrets, TLS key log hoặc dữ liệu người dùng trái phạm vi được phép để “làm display filter thấy HTTP”. Với HTTPS có thể cần access log tại TLS termination, request ID, response status và tracing được cấp quyền.

### 4.3. Display filter dựa trên phân tích nhiều gói

`tcp.analysis.retransmission`, `tcp.analysis.duplicate_ack` và một số Expert Information là **kết quả suy luận của Wireshark**, không phải flag retransmission được ghi trong một TCP header. Nó phụ thuộc chiều bắt, packet loss trong capture, sequence/timestamp và thứ tự decode. Nếu capture filter làm mất nửa conversation, snaplen quá ngắn hoặc capture ở một điểm chỉ thấy một hướng, các đánh dấu phân tích có thể sai lệch.

Do đó, một gói hiện với `tcp.analysis.retransmission` **gợi ý** TCP truyền lại nhưng chưa tự chứng minh network path lỗi; cần đối chiếu TCP sequence/ACK, packet timing, counters, client/server capture.

## 5. Bảng chuyển đổi BPF ↔ Wireshark theo mục đích

**Chỉ chuyển đổi những điều kiện mô tả packet headers cơ bản**. Một số display expressions không có capture-filter tương đương trực tiếp vì pcap-filter không thực hiện dissector/stream reassembly như Wireshark.

| Mục đích | Capture filter (pcap) | Display filter (Wireshark) |
| --- | --- | --- |
| IPv4 IP liên quan client | `host 192.0.2.10` | `ip.addr == 192.0.2.10` |
| IPv4 source client | `src host 192.0.2.10` | `ip.src == 192.0.2.10` |
| IPv4 destination server | `dst host 198.51.100.20` | `ip.dst == 198.51.100.20` |
| TCP port 443 hai chiều | `tcp port 443` | `tcp.port == 443` |
| Chỉ TCP destination 443 | `tcp dst port 443` | `tcp.dstport == 443` |
| Chỉ UDP destination 53 | `udp dst port 53` | `udp.dstport == 53` |
| TCP hoặc UDP 443 | `(tcp or udp) and port 443` | `tcp.port == 443 || udp.port == 443` |
| Cả packet IPv4/IPv6 | `ip or ip6` | `ip || ipv6` |
| ARP | `arp` | `arp` |
| ICMPv4 hoặc ICMPv6 | `icmp or icmp6` | `icmp || icmpv6` |
| TCP bit SYN được set | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| TCP bit RST được set | `tcp[tcpflags] & tcp-rst != 0` | `tcp.flags.reset == 1` |
| Một DNS tên cụ thể | Không có tương đương đơn giản/đáng tin ở pcap | `dns.qry.name == "api.example.com"` |
| HTTP 5xx | Không có tương đương đơn giản ở pcap | `http.response.code >= 500` (khi được decode) |
| TCP retransmission qua suy luận | Không có tương đương BPF cùng semantics | `tcp.analysis.retransmission` |
| TLS ClientHello được decode | Không có tương đương đơn giản/đáng tin ở pcap | `tls.handshake.type == 1` |

**Khác biệt tinh tế:** `host 192.0.2.10` trong pcap-filter có thể được hiểu theo nhiều họ địa chỉ tùy cách biểu diễn, nhưng ví dụ ở đây là IPv4 cụ thể. `ip.addr` trong Wireshark là trường **IPv4**; cần `ipv6.addr` cho IPv6. Khi muốn bao phủ dual-stack, dùng biểu thức kết hợp rõ ràng thay vì mặc định một filter cho mọi family.

### 5.1. Sai cú pháp phổ biến

~~~text
SAI trong Capture Filter:
    ip.src == 192.0.2.10 && tcp.port == 443

ĐÚNG trong Capture Filter:
    src host 192.0.2.10 and tcp port 443

SAI trong Display Filter:
    src host 192.0.2.10 and tcp port 443

ĐÚNG trong Display Filter:
    ip.src == 192.0.2.10 && tcp.port == 443
~~~

Ngay cả khi hai biểu thức đều đúng cú pháp, **chúng phải được so theo điều kiện tương đương**. Nếu phía capture dùng `src host` và phía display dùng `ip.addr`, một bên chỉ chiều đi còn một bên gồm cả chiều trả lời.

## 6. Đừng bắt đầu bằng filter quá hẹp

Một nhiệm vụ chẩn đoán lỗi mạng thường cần **bối cảnh ngay trước và ngay sau lỗi**. Nếu chỉ giữ gói ở cổng ứng dụng, bạn có thể bỏ qua nguyên nhân thật:

| Triệu chứng | Capture quá hẹp | Bằng chứng có thể bị bỏ |
| --- | --- | --- |
| Không kết nối HTTPS theo tên | `tcp port 443` | DNS query/response, ICMP unreachable, ARP/Neighbor Discovery |
| TLS handshake treo khi response lớn | `tcp port 443` | ICMP Fragmentation Needed / ICMPv6 Packet Too Big |
| HTTP/3 không chạy | `tcp port 443` | QUIC UDP 443 và UDP path |
| SYN được gửi nhưng không thấy SYN-ACK | `src host CLIENT` | SYN-ACK có source SERVER, destination CLIENT |
| VPN thất bại khi gói lớn | `host INNER_SERVER` tại underlay | Outer UDP peer IP/port khác inner IP |
| NAT hoặc LB route sai | `dst host BACKEND` tại client interface | Client thực kết nối tới VIP; backend khác IP |
| DNS qua HTTPS (DoH) | `udp or tcp port 53` | DNS nằm trong TLS/HTTPS trên cổng khác |
| Có packet retransmission | Chỉ bắt SYN/RST | Data/ACK/sequence cần thiết để suy loss |
| Chỉ một HTTP 502 | Capture tại backend | Proxy có thể trả 502 trước khi request tới backend |

### 6.1. Chọn phạm vi theo câu hỏi, không theo công cụ

Ví dụ đang điều tra **HTTPS có thể do DNS, TCP, TLS hoặc ICMP PMTU** trên một client:

~~~text
Mục tiêu: xác định packet từ client có tới endpoint không,
          có DNS/ICMP/PTB liên quan và có vấn đề TCP/TLS không.

Capture filter định hướng đầu tiên có thể là:
    host 192.0.2.10 or icmp or icmp6

Sau đó display filter:
    dns || tcp || tls || icmp || icmpv6

Hoặc thu có kiểm soát rộng hơn trong cửa sổ ngắn,
  rồi display theo flow/stream khi biết IP endpoint thực.
~~~

Biểu thức capture trên vẫn **không bảo đảm thu mọi sự kiện liên quan** nếu DNS dùng local resolver ở host khác, outer VPN đi qua địa chỉ không phải client, NAT thay source, hoặc ICMP đến tunnel gateway. Phải xác minh **điểm capture và địa chỉ được quan sát**.

### 6.2. Khi nào capture filter hẹp là đúng?

Khi bạn **đã biết** endpoint, protocol, IP/port, vị trí bắt và cần giới hạn dữ liệu vì lưu lượng lớn hoặc quyền riêng tư, capture filter hẹp là lựa chọn tốt. Ví dụ trong một cửa sổ kiểm chứng SYN/SYN-ACK tới backend:

~~~text
host 192.0.2.10 and host 198.51.100.20 and tcp port 443
~~~

Điều kiện trên giữ **hai chiều** của TCP flow giữa hai IP khi chúng thực sự xuất hiện trên interface. Nhưng nếu nghi NAT, return path bất đối xứng, TCP reset do middlebox hoặc ICMP error, phải thiết kế **capture bổ sung** ở đúng điểm; không dùng file hẹp để loại trừ các giả thuyết khác.

### 6.3. Quy tắc hai giai đoạn

1. **Giai đoạn định hướng:** capture vừa đủ rộng, thời gian ngắn, bảo vệ dữ liệu; kiểm tra interface, IP/port thực, DNS/proxy/NAT và protocol.
2. **Giai đoạn xác minh:** sau khi biết tuple/đường đi, dùng capture filter hẹp hơn và display filter sâu hơn cho stream/field cần phân tích; ghi rõ những gì giai đoạn hai **không còn thu**.

Quy trình này cân bằng **chi phí, quyền riêng tư và nguy cơ bỏ chứng cứ**. Nó không cho phép thu tràn lan dữ liệu người dùng hoặc bỏ qua quy trình phê duyệt chỉ vì “chẩn đoán đang khó”.

## 7. Thực hành với tcpdump: filter trên dòng lệnh là capture/BPF

### 7.1. Quan sát live, không ghi file

~~~bash
# Ví dụ tại máy Linux được phép, interface eth0 cần thay cho đúng.
# -nn: không resolve IP/port thành tên, tránh thêm DNS traffic khi phân tích.
# -s 160: snaplen giới hạn bytes của mỗi packet được lưu/hiển thị.
# -c 200: dừng sau số packet được capture theo công cụ.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 200 \
  'host 192.0.2.10 and (tcp port 443 or udp port 443)'
~~~

Những điều cần phân biệt:

- `-i eth0`: **điểm quan sát**, không phải chỉ tùy chọn hiển thị. Nếu traffic qua `wg0`, `tun0`, veth, loopback hoặc overlay khác, eth0 có thể chỉ thấy **outer traffic**.
- Biểu thức trong dấu nháy là **capture filter**. Packet không match không đến đầu ra của lần thu này.
- `-nn` ngăn đổi địa chỉ và số cổng thành tên khi hiển thị; các tra cứu tên có thể làm nhiễu khi debug DNS.
- `-tttt` tăng khả năng đọc thời gian nhưng phải ghi timezone/đồng bộ clock khi so nhiều máy.
- `-s 160` có thể **cắt ngắn TLS ClientHello/DNS payload** và hạn chế Wireshark decode sau đó; chọn snaplen theo câu hỏi và quy định bảo vệ dữ liệu.
- `-c 200` là giới hạn lượng packet xử lý theo hành vi của công cụ, không thay thế giám sát drop rate hay thời hạn cho mọi trường hợp.

### 7.2. Ghi pcap để phân tích bằng Wireshark

~~~bash
# Ví dụ trong môi trường được phê duyệt.
# Dùng nơi lưu có kiểm soát, không phải /tmp dùng chung.
sudo tcpdump -i eth0 -nn -s 256 -c 300 \
  -w /secure/approved/capture.pcap \
  'host 192.0.2.10 and (tcp port 443 or udp port 443 or icmp or icmp6)'
~~~

`-w` ghi packet bytes đã thu vào file pcap. Mở file bằng Wireshark rồi dùng **display filter** để khám phá. Bất cứ packet nào không match biểu thức capture **không xuất hiện trong file**, cho dù bạn xóa mọi display filter.

Không tự dùng `-s 0` để thu toàn payload trên production nếu không có nhu cầu và quyền tương ứng; pcap có thể chứa HTTP plaintext, DNS query, URL, token, cookie, payload ứng dụng và topology nội bộ. Nếu cần giải thích một packet bị cắt bởi snaplen, ghi rõ **captured length** nhỏ hơn **original frame length**.

### 7.3. Đọc lại file với tcpdump là một trường hợp riêng

~~~bash
# Truy vấn một pcap đã có; không đi bắt traffic lại
tcpdump -nn -r /secure/approved/capture.pcap \
  'tcp port 443'
~~~

Ở đây `tcpdump -r` dùng **biểu thức pcap-filter để lọc các record đã nằm trong file** khi đọc. Nó **không phải Wireshark display-filter language** và không lấy lại packet bị bỏ trong lúc ghi file. Vì vậy không nên nói quá đơn giản “mọi filter của tcpdump luôn chỉ chạy trước capture”: **khi đọc offline, nó có thể lọc trên tập packet đã ghi**, nhưng grammar vẫn là pcap-filter/BPF.

### 7.4. Kiểm tra expression trước khi chạy lâu

~~~bash
# Một số bản tcpdump hỗ trợ -d/-dd/-ddd để xem
# biểu diễn filter đã được biên dịch thay vì chạy thu.
# Kiểm tra tcpdump --help/man của bản cài.
tcpdump -d 'tcp port 443'
~~~

Việc compile biểu thức thành công chỉ xác nhận **cú pháp/filter có thể được tạo trong ngữ cảnh thử**, không chứng minh nó match traffic bạn cần trên interface thật. Link-layer type của interface thực và hỗ trợ backend còn quan trọng; khi có thiết bị đặc thù hãy kiểm tra bằng capture rất ngắn.

## 8. Thực hành với Wireshark: hai ô khác nhau

### 8.1. Capture filter trong Wireshark

1. Xác định **interface** thực sự có lưu lượng cần xem: Ethernet/Wi-Fi, loopback, VPN tunnel, VM vNIC, SPAN/TAP hoặc container namespace.
2. Mở **Capture Options**, tìm ô **Capture Filter** cho interface/phiên thu đang thiết lập.
3. Nhập biểu thức pcap như `host 192.0.2.10 and tcp port 443`.
4. Đảm bảo biểu thức được công cụ chấp nhận; xác nhận interface/link type và phạm vi được phép.
5. Bắt trong cửa sổ ngắn, tái hiện một thao tác, dừng và lưu pcap/pcapng có kiểm soát.

Đặt filter trong Capture Options **trước khi thu** khác với nhập text vào thanh Display Filter ở phía trên packet list **sau khi dữ liệu đã có**. Không giả định giao diện mọi phiên bản Wireshark bố trí nút giống nhau; dựa vào nhãn **Capture Filter** và **Display Filter**, không dựa vào màu thanh nhập.

### 8.2. Display filter trong Wireshark

Trong file capture đã có:

~~~text
tcp.port == 443
dns
icmp || icmpv6
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tls.handshake.type == 1
~~~

Hãy nhập một biểu thức trong **Display Filter bar**, Apply, rồi **clear filter** để quay lại toàn bộ tập record đã thu. Kiểm tra thông tin **Displayed** so với **Captured** trong status bar (tên/số hiển thị tùy phiên bản). Nếu tổng captured là 10.000, display chỉ 50 thì 9.950 packet kia có thể vẫn nằm trong file; chúng chỉ đang bị ẩn khỏi danh sách.

### 8.3. Click “Apply as Filter” không thay dữ liệu capture gốc

Wireshark có thể tạo display expression khi chọn field từ Packet Details, ví dụ **Apply as Filter → Selected**. Đây là cách ít sai tên field hơn gõ thủ công. Nhưng một **export** chỉ các packet hiển thị có thể tạo file mới **chỉ chứa subset**. Nếu dùng file subset để báo cáo, cần ghi rõ nó **không phải full capture**; chỉ việc thay display filter trên file gốc không tương đương xóa packet.

### 8.4. Follow TCP/UDP Stream là thao tác phân tích

Khi Wireshark nhận diện stream, `Follow → TCP Stream` có thể giúp ghép các chiều của cùng TCP connection. Wireshark thường tạo/áp một biểu thức dạng:

~~~text
tcp.stream == 4
~~~

`4` là **số thứ tự do file/công cụ gán**, có thể thay nếu đổi thứ tự packet, ghép file hoặc thiếu phần đầu. Nó **không** phải TCP header field truyền trên mạng. Không thể dùng `tcp.stream == 4` làm capture filter trước khi bắt. Đối với TLS mã hóa, Follow TCP Stream không tự cho biết HTTP URL/body plaintext nếu không được giải mã hợp lệ.

## 9. TShark: một công cụ có cả `-f` và `-Y`

TShark là Wireshark dòng lệnh, thuận tiện để minh họa hai loại filter trong một công cụ:

~~~bash
# Live capture có giới hạn thời gian 15 giây.
# -f: capture filter theo cú pháp pcap/BPF
# -Y: display filter theo ngôn ngữ Wireshark
tshark -i eth0 \
  -f 'host 192.0.2.10 and (tcp port 443 or udp port 443)' \
  -Y 'tcp.flags.syn == 1 || udp.port == 443' \
  -a duration:15
~~~

Diễn giải:

1. `-f` quyết định tập packet được thu trên interface.
2. Bộ giải mã phân tích packet đã tới TShark.
3. `-Y` chọn packet được trình bày trong output theo ngữ nghĩa display.
4. Nếu UDP packet không match `-f`, không thể làm nó xuất hiện bằng `-Y 'udp'`.

### 9.1. Lọc offline bằng `-Y`

~~~bash
# Chỉ đọc file đã được phép lưu; không làm thay đổi pcap gốc.
tshark -r /secure/approved/capture.pcap \
  -Y 'tcp.analysis.retransmission' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e tcp.seq
~~~

Khi `-r` mở file, `-Y` lọc **những packet đã được ghi**; `-f` là tùy chọn dành cho **live capture**, không phải cú pháp thay thế tương đương cho phân tích field Wireshark trên file. Nếu cần lọc record offline bằng pcap-filter, `tcpdump -r file 'tcp port 443'` có thể phù hợp; nếu cần filter HTTP/DNS/TCP expert fields, dùng TShark `-Y`.

### 9.2. Chú ý khi kết hợp `-w` với display filter

TShark có tùy chọn ghi file `-w`, đọc lại `-r`, điều khiển pipeline và các hạn chế/tương tác của filter tùy phiên bản. Để tránh hiểu nhầm **file đã ghi chứa toàn bộ capture hay chỉ subset**, nên tách thành **hai pha rõ ràng** trong bài học:

~~~bash
# Pha A: Thu bằng capture filter, ghi file có quyền phù hợp
tshark -i eth0 \
  -f 'host 192.0.2.10 and (tcp or udp or icmp or icmp6)' \
  -a duration:10 \
  -w /secure/approved/sample.pcapng

# Pha B: Đọc file, lọc hiển thị theo từng câu hỏi
tshark -r /secure/approved/sample.pcapng \
  -Y 'tcp.port == 443'
~~~

Trong hiện trường, cần đọc tài liệu `tshark -h` của bản cài để biết ngữ nghĩa chính xác khi phối `-Y` với ghi file/live capture. Không tuyên bố một display filter lúc live luôn có cùng hiệu ứng lưu trữ trong mọi cách dùng TShark, và luôn kiểm tra số packet thực sự có trong file đầu ra.

## 10. Case DNS: vì sao chỉ bắt TCP 443 sẽ bỏ mất bằng chứng

### 10.1. Thiết kế đo đầu tiên

Giả định client `192.0.2.10` dùng DNS truyền thống rồi kết nối HTTPS TCP 443:

~~~text
T0 client hỏi DNS
T1 DNS server trả A/AAAA
T2 client mở TCP tới IP đã chọn
T3 TLS ClientHello/ServerHello
T4 HTTP request/response
~~~

Một capture filter mở đầu có thể là:

~~~text
host 192.0.2.10 and (udp port 53 or tcp port 53 or tcp port 443)
~~~

Sau khi thu, thử các display filters:

~~~text
dns
dns.qry.name == "api.example.com"
dns.flags.rcode == 3
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.port == 443
tls.handshake.type == 1
~~~

Nhưng phải kiểm tra xem client dùng DNS qua **OS resolver, local stub 127.0.0.53, container resolver, VPN DNS, DoH/DoT hoặc proxy**. `udp port 53 or tcp port 53` không capture DoH qua HTTPS hay DoT trên TCP 853; filter có thể bỏ IP resolver thực vì DNS xảy ra ở loopback/namespace khác.

### 10.2. Điều được và chưa được chứng minh

| Quan sát | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| DNS response có `rcode 3` | Resolver quan sát được đã trả NXDOMAIN cho query đó | Mọi resolver/client cache đều cùng kết quả |
| Chỉ thấy TCP SYN tới IP đích | Client đã thử kết nối từ điểm đo | Server đã nhận SYN nếu chưa có capture phía server |
| Không có DNS packet trong pcap lọc TCP 443 | Capture đó không lưu DNS | Client không hề phân giải tên |
| TLS ClientHello thấy trong file | ClientHello có đi qua điểm đo | TLS handshake đã thành công hoặc HTTP 200 |
| Không thấy TLS field nhưng thấy TCP 443 | Chưa có evidence TLS được decode | Chắc chắn không có TLS, do có thể là custom port/snaplen/decoder |

Nếu cần phân tích split DNS hoặc resolver của container, so **nguồn đo, resolver IP và network namespace**. Một file bắt tại host `eth0` chưa chắc ghi loopback DNS trong pod; không gọi đó là DNS failure.

## 11. Case TCP/TLS: tìm SYN, RST, retransmission đúng cách

### 11.1. Capture đủ cho TCP handshake

~~~text
host 192.0.2.10 and tcp port 443
~~~

Đây là capture filter hợp lý **nếu** client IP thật chưa bị NAT ở interface đó và mục tiêu là TCP flow. Sau khi mở Wireshark:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.port == 443
~~~

**Không dùng `tcp.flags.syn == 1` để tuyên bố chỉ có “SYN mới”**, bởi SYN-ACK cũng có SYN=1. Khi xem retransmission, kiểm tra sequence, ACK, window, timing và **capture drop counters**, không chỉ màu Expert Info.

### 11.2. Khi nào cần thêm ICMP?

Nếu handshake hoặc truyền dữ liệu lớn bị stall, capture chỉ TCP sẽ **không có ICMPv4 Fragmentation Needed/ICMPv6 Packet Too Big**, vốn quan trọng trong PMTUD. Một capture filter có thể cân nhắc:

~~~text
(host 192.0.2.10 and tcp port 443) or icmp or icmp6
~~~

Với mạng đông, ICMP toàn interface có thể quá rộng. Hãy ưu tiên capture time ngắn, điểm đo phù hợp, hoặc một capture riêng tại tunnel gateway/điểm nhận ICMP dự kiến. Nếu ICMP error đến IP của VPN gateway chứ không phải client inner, một điều kiện `host 192.0.2.10` đơn lẻ sẽ bỏ nó.

### 11.3. Trường TLS cần hiển thị

~~~text
tls.handshake.type == 1
tls.handshake.type == 2
tls.alert_message
~~~

Field và khả năng decode phụ thuộc Wireshark version, TLS version, record fragmentation và việc handshake data có được capture đủ. TLS 1.3 mã hóa nhiều handshake messages sau ServerHello; filter không thể “nhìn xuyên” encryption. Cần log server/client TLS nếu muốn biết certificate validation, signature selection, handshake status hoặc HTTP response.

### 11.4. Header sai không phải packet mất

Nếu `tcp.analysis.retransmission` không match, chưa thể khẳng định không có TCP loss: capture có thể không gồm các packet liên quan, sequence bị offload, hoặc lỗi thể hiện dưới dạng timeout/ACK behavior khác. Ngược lại, một retransmission trong capture chưa đủ nói firewall drop: có thể do packet loss, reordering, spurious retransmission hoặc capture artifact.

## 12. Case HTTP/gRPC: display filter có thể hiểu sâu hơn, nhưng không vượt mã hóa

Với HTTP plaintext trên cổng nội bộ, display filter hữu ích:

~~~text
http.request
http.request.method == "GET"
http.request.uri contains "/health"
http.response.code >= 500
http.response.code == 302
~~~

Không có capture filter BPF trực tiếp tương đương với `http.response.code >= 500` ở mọi môi trường: status ở tầng ứng dụng, có thể bị phân mảnh qua nhiều TCP segments, còn HTTPS thì mã hóa. Để ghi đầy đủ HTTP response ở một test network plaintext, hãy bắt đúng IP/port hai chiều, đủ snaplen, rồi lọc hiển thị.

### 12.1. HTTP/2 và gRPC

HTTP/2 có thể có nhiều streams trên một TCP connection, vì vậy:

- `tcp.stream == N` chọn **TCP connection**, chưa phân biệt từng HTTP/2 stream.
- `http2.streamid == N` (khi dissector nhận diện) chọn HTTP/2 stream ID trong kết nối phù hợp; stream ID có thể trùng giữa nhiều TCP connections, nên cần kết hợp đúng conversation.
- gRPC sử dụng HTTP/2 (thông thường) và metadata/trailers như `grpc-status`; nếu TLS mã hóa, các trường này không tự có trong pcap.
- Sử dụng **access logs, request IDs, gRPC telemetry** ở proxy/backend nếu packet payload không được giải mã hợp lệ.

Một gRPC RPC fail với `UNAVAILABLE` nhưng TCP/TLS còn hoạt động có thể do proxy upstream reset, HTTP/2 GOAWAY hoặc app; không gán tất cả cho “không có gói” chỉ vì display filter `http` không match.

### 12.2. Redirect và proxy

Khi lỗi HTTP 301/302/307/308 chỉ xuất hiện qua reverse proxy, so Location/Host/X-Forwarded-* từ **log tại TLS termination**, không chỉ dựa vào pcap mã hóa giữa client và proxy. Capture filter chọn IP frontend sẽ không tự thấy backend IP nếu proxy terminate và mở một kết nối khác. Nếu muốn kiểm hai chặng, thiết kế **hai capture points** hoặc quan sát proxy logs, ghi chú mỗi chặng có NAT/SNI/port khác nhau.

## 13. Case UDP/QUIC: protocol khác dù cùng port

HTTP/3 chạy trên QUIC/UDP, trong khi HTTPS HTTP/1.1 hoặc HTTP/2 thường dùng TCP/TLS. Cùng số **443** không đồng nghĩa cùng flow:

~~~text
TCP 443: client ── TCP SYN ──► server
                TLS handshake over TCP
                HTTP/1.1 hoặc HTTP/2

UDP 443: client ── QUIC datagram ──► server
                TLS 1.3 handshake trong QUIC
                HTTP/3
~~~

Để bắt **cả hai transport** ở điểm đo:

~~~text
host 192.0.2.10 and (tcp port 443 or udp port 443)
~~~

Để phân biệt trong Wireshark:

~~~text
tcp.port == 443
udp.port == 443
quic
~~~

`quic` chỉ match khi Wireshark nhận diện QUIC; `udp.port == 443` hữu ích hơn để biết datagram có được thu kể cả khi dissector không decode QUIC. Lưu ý một UDP packet ở cổng 443 **chưa đủ chứng minh** đó là QUIC; có thể là giao thức UDP khác tùy ứng dụng.

Khi QUIC handshake không tiến triển, một capture filter chỉ TCP 443 không cho phép kết luận client không gửi UDP. Khi capture thấy UDP datagram rời client nhưng không tới server, cần so cả firewall/LB UDP, NAT, tunnel MTU và điểm bắt. Quá trình QUIC packet hóa/mã hóa khiến nhiều field không thể hiện rõ trong pcap; dùng qlog/telemetry endpoint khi được phép.

### 13.1. QUIC/UDP và ICMP Packet Too Big

Điều tra MTU cho QUIC cần có thể thấy outer UDP datagram size và ICMPv4/ICMPv6 PTB; capture filter `udp port 443` **bỏ ICMP**. Nếu VPN đóng gói QUIC, packet underlay có thể là UDP tới **VPN peer port**, không còn port 443 ngoài tunnel. Đừng dùng một filter theo port của inner app để tìm outer encrypted packet ở interface vật lý.

## 14. NAT, load balancer, container và tunnel: filter đúng ở từng điểm

### 14.1. Một flow có thể đổi tuple sau NAT

~~~text
Client C 192.0.2.10:53124
    |
    | trước NAT:
    | src 192.0.2.10:53124 → dst 198.51.100.20:443
    v
Load balancer / NAT
    |
    | sau DNAT/SNAT, minh họa:
    | src 198.51.100.50:40001 → dst 203.0.113.20:8443
    v
Backend B
~~~

Capture tại client muốn chọn `host 192.0.2.10 and tcp port 443`. Capture tại backend có thể cần `host 203.0.113.20 and tcp port 8443` hoặc filter theo IP nguồn proxy. Sử dụng filter ở chặng A để capture ở chặng B dễ cho kết quả 0 packet vì **tuple đã thay đổi**, không phải không có lưu lượng.

**Đừng coi `X-Forwarded-For` là IP source của gói IP.** Nó là metadata HTTP mà proxy có thể đặt; capture BPF ở interface sau SNAT thấy **source IP tầng IP** thực tế, không tự đọc X-Forwarded-For.

### 14.2. Network namespace và interface

Trên Linux container/Kubernetes:

- `eth0` của pod/container có thể là **veth** trong namespace riêng.
- Node `eth0` có thể chỉ thấy **outer IP/UDP VXLAN, Geneve, IPsec, WireGuard**.
- `lo` trong pod chứa loopback traffic của pod; capture host `lo` thường không đại diện.
- Kubernetes Service/Ingress có thể dịch IP/port trước khi packet tới backend.
- CNI/eBPF, service mesh sidecar và overlay có thể thêm bọc hoặc redirect flow.

Một filter cho inner pod IP/port đặt trên node underlay interface có thể không thấy packet vì outer packet mang **node IP và tunnel port**; cần capture tại pod interface hoặc giải thích quá trình encapsulation. Ngược lại, capture trên VPN `wg0` có thể thấy inner IP, trong khi `eth0` thấy outer UDP mã hóa.

### 14.3. Wi-Fi, VLAN, loopback và link-layer type

Cú pháp/ý nghĩa bộ lọc capture còn bị ảnh hưởng bởi **link-layer header** mà capture backend cung cấp:

| Điểm capture | Điều cần kiểm tra |
| --- | --- |
| Ethernet untagged | IP/TCP/UDP offsets thường theo Ethernet DLT |
| 802.1Q VLAN | `vlan` trong pcap-filter có thể đổi cách tính offsets; cấu trúc tag và offload ảnh hưởng |
| Wi-Fi monitor mode | 802.11/radiotap, encryption và driver support khác Ethernet |
| Linux cooked capture (`any` hoặc SLL/SLL2) | Không có Ethernet header giống raw NIC; MAC và VLAN fields có thể khác |
| Loopback | DLT/headers riêng; không giả định Ethernet |
| Tunnel interface | Thấy inner traffic hoặc loại bọc tùy interface |
| SPAN/TAP | Thấy traffic được mirror, có thể mất gói tại SPAN khi quá tải |

Ví dụ, pcap filter cố đọc byte offset từ Ethernet/IP bằng biểu thức thấp như `tcp[13]` có thể không áp như dự kiến nếu packet là fragment, VLAN tag hoặc link type khác. Khi chưa chắc, dùng điều kiện cấp cao `tcp port 443` hoặc `host ...` và **xác nhận output ngắn**; không mặc định mọi adapter giải mã/tính offset giống nhau.

### 14.4. Fragmentation làm capture filter theo port bỏ fragment

Với IPv4 fragmentation, **non-initial fragments** có thể không chứa TCP/UDP header gốc. BPF dựa trên `tcp port 443` hay `udp port 53` có thể không chọn được các fragment tiếp theo vì không còn cổng ở vị trí parser mong đợi. Nếu vấn đề nghi phân mảnh/MTU, cần thiết kế filter dựa trên IP host/protocol hoặc capture rộng hơn và dùng Wireshark reassembly/analysis, thay vì tưởng mọi fragment đều có field port.

Trường hợp này rất quan trọng với VPN, GRE/IPsec hoặc UDP datagram lớn: một capture filter hẹp theo L4 port có thể làm file thiếu một phần fragment, khiến việc reassembly thất bại **ngay trong bản capture** dù mạng thật không mất gói.

## 15. Snaplen, capture drop, offload và giới hạn bằng chứng

### 15.1. Snaplen khác filter

`snaplen` giới hạn **bao nhiêu byte của mỗi packet được giữ**. Nó không mang cùng ý nghĩa với capture filter chọn packet nào:

~~~text
Packet thật: 1514 byte trên frame
Capture filter match: CÓ
Snaplen: 160

File giữ: khoảng 160 byte đầu packet,
          kèm metadata độ dài gốc tùy format/backend.
Không giữ phần payload còn lại.
~~~

Nếu chỉ cần IP/TCP tuple, một snaplen giới hạn có thể phù hợp và giảm dữ liệu nhạy cảm. Nhưng để phân tích DNS query name dài, TCP options, TLS ClientHello, HTTP plaintext hoặc inner headers của nhiều tunnel, snaplen ngắn có thể cắt mất field cần decode. Display filter không thể lấy lại **bytes đã không được lưu**.

**Không sử dụng `-s 0` như mặc định an toàn.** Nó thường yêu cầu bắt đầy đủ packet bytes và có thể chứa dữ liệu riêng tư, credential hoặc payload. Cân đối mục tiêu kỹ thuật và quyền thu thập; lưu file có phân quyền/retention.

### 15.2. Capture drops không phải firewall drops

Các công cụ capture có thể báo:

- Packets received/captured by capture engine theo điều kiện của backend.
- Packets dropped by kernel/capture buffer khi collector không theo kịp.
- Packets dropped by interface/driver nếu được báo.

Những số liệu này **không đồng nghĩa** với packet bị firewall, router, ứng dụng hoặc NIC phía đối diện drop. Nếu pcap thiếu SYN-ACK, phải xem **capture loss**, điểm bắt, filter, chiều route và log; không kết luận SYN-ACK không tồn tại dựa trên một tập dữ liệu có drop lớn.

Một bản pcap không có drop counters rõ ràng cũng **không bảo đảm** capture hoàn chỉnh. Với SPAN mirror, packet có thể bị bỏ ở thiết bị mirror trước khi tới collector; công cụ thu ở collector không nhất thiết nhận ra.

### 15.3. Offload làm packet size/checksum khó diễn giải

NIC/kernel có thể dùng `TSO`, `GSO`, `GRO`, `LRO` hoặc checksum offload. Capture ở host có thể thấy buffer packet lớn hơn MTU hoặc checksum “bad” trước khi NIC tính checksum cuối cùng. Đó **chưa** là bằng chứng gói quá MTU thực sự đi trên dây hay checksum mạng sai.

~~~bash
# Chỉ đọc offload features nếu công cụ ethtool có sẵn
ethtool -k eth0

# Đọc counters interface
ip -s -s link show dev eth0
~~~

Không tự tắt offload trong production chỉ để debug. Khi cần xác nhận on-wire behavior, so capture tại điểm khác, NIC counters và trạng thái offload; ghi rõ các điểm đo.

### 15.4. Thời gian và đồng bộ clock

Khi ghép client pcap, firewall log và backend pcap, cần timestamp có **timezone, nguồn đồng hồ và độ lệch ước lượng**. Packet có vẻ “đến server trước khi client gửi” có thể chỉ do clock drift. Đừng dùng chỉ frame number hoặc `tcp.stream` của hai file độc lập để ghép; ưu tiên 5-tuple, TCP sequence/timing, NAT mapping và request ID được phép.

## 16. Bộ lọc theo tầng: từ DNS đến HTTP/QUIC

Bảng này giúp chọn **tầng điều tra** mà không nhầm cú pháp:

| Tầng/câu hỏi | Capture filter định hướng | Display filter sau khi thu | Điều còn thiếu |
| --- | --- | --- | --- |
| L2 ARP có tìm MAC đúng? | `arp` | `arp` | Không bao gồm IPv6 Neighbor Discovery |
| IPv6 Neighbor Discovery | `icmp6` | `icmpv6` | Cần xem type/neighbor fields theo decoder |
| DNS truyền thống | `udp port 53 or tcp port 53` | `dns`, `dns.qry.name == "api.example.com"` | DoH/DoT/private DNS nằm ngoài |
| TCP đến API | `host 192.0.2.10 and tcp port 443` | `tcp.flags.syn == 1`, `tcp.flags.reset == 1` | Không bao gồm ICMP PTB |
| ICMP PMTU | `icmp or icmp6` | `icmp.type == 3 && icmp.code == 4`, `icmpv6.type == 2` | Source của PTB có thể khác flow |
| TLS handshake | `tcp port 443` (theo flow) | `tls.handshake.type == 1` | TLS decode và phần mã hóa |
| HTTP status | `tcp port 80` (nếu plaintext đúng port) | `http.response.code >= 500` | HTTPS mã hóa, custom port, h2/h3 |
| HTTP/2 hoặc gRPC | Theo IP/port transport thật | `http2`, các gRPC fields nếu được decode | TLS, stream-level metadata/trailers |
| QUIC/HTTP3 | `udp port 443` | `quic` hoặc `udp.port == 443` | QUIC encryption, path/connection ID |
| VPN outer WireGuard | `udp port 51820` nếu port thật đúng | `udp.port == 51820` | Inner traffic mã hóa, endpoint có thể dùng port khác |
| VXLAN overlay | Theo outer VTEP IP/UDP port thực | Decoder `vxlan` khi có | Inner MAC/IP sau decapsulation/fragment |

**Không có một capture filter “vạn năng”.** Quy trình đúng là xác định *câu hỏi*, *điểm đo*, *tuple thấy được tại điểm đo*, *điều kiện thu tối thiểu không bỏ chứng cứ* và *display filter phân tích*.

## 17. Bảy tình huống chẩn đoán có lời giải

### Tình huống A — “Không có DNS” vì chỉ capture TCP 443

**Bối cảnh:** Người dùng báo truy cập `api.example.com` thất bại. Kỹ sư dùng `tcpdump 'tcp port 443'` và không thấy DNS.

**Bằng chứng:** File chỉ chứa TCP 443; trước đó client dùng DNS qua UDP 53 ở interface khác. Display filter `dns` trên file TCP 443 không có packet nào.

**Nhận định:** Không thể kết luận DNS không xảy ra. Capture filter đã loại DNS ở đầu vào. Chọn interface đúng, điều kiện capture gồm DNS tương ứng và TLS flow, đối chiếu DNS resolver thực/cached lookup. Nếu dùng DoH hoặc local stub, cần xem đường DNS phù hợp, không chỉ UDP 53.

### Tình huống B — “Không có SYN-ACK” vì bắt một chiều

**Bối cảnh:** Client `192.0.2.10` gọi server `198.51.100.20:443`. Capture filter `src host 192.0.2.10 and tcp port 443` chỉ thấy SYN.

**Bằng chứng:** Filter chỉ cho packet source IP client; SYN-ACK của server có source IP server và destination IP client nên **không match**.

**Nhận định:** Kết luận “server không trả lời” sai về mặt logic filter. Để kiểm handshake ở một interface thấy cả hai hướng, dùng `host 192.0.2.10 and tcp port 443`, rồi display theo SYN/SYN-ACK/ACK. Nếu return path khác interface, cần capture trên interface/host bổ sung.

### Tình huống C — Capture TCP 443 bỏ ICMP Fragmentation Needed

**Bối cảnh:** HTTPS request nhỏ chạy nhưng response lớn treo qua VPN; file pcap TCP 443 có retransmissions, không thấy ICMP.

**Bằng chứng:** Filter ban đầu `tcp port 443`. Tại VPN gateway, ICMPv4 Type 3 Code 4 đã phát đến outer peer, nhưng không được thu vào file TCP-only ở client.

**Nhận định:** Không thấy ICMP do **phạm vi lọc và điểm đo**, không chứng minh ICMP không được tạo. Bổ sung capture có kiểm soát tại gateway/underlay và filter ICMP, so PMTU, TCP MSS/sequence. Không thay MTU toàn hệ thống chỉ vì một pcap thiếu thông báo.

### Tình huống D — TCP 443 tốt, QUIC UDP 443 không có trong file

**Bối cảnh:** Trình duyệt fallback từ HTTP/3 sang HTTP/2. Capture filter `tcp port 443` cho rất nhiều packet TLS.

**Bằng chứng:** File không chứa UDP vì capture filter; một phép thu được phép khác với `udp port 443` cho thấy QUIC Initial datagrams bị drop ở thiết bị giữa đường.

**Nhận định:** Không có QUIC trong file ban đầu **không chứng minh client chưa thử HTTP/3**. Phải tách TCP 443 khỏi UDP 443, đọc telemetry browser/QUIC và capture UDP hai đầu. Không áp cách suy của TCP SYN cho QUIC UDP.

### Tình huống E — NAT làm filter backend sai IP/port

**Bối cảnh:** Client tới VIP `198.51.100.20:443`; load balancer forward vào backend `203.0.113.20:8443` với SNAT. Trên backend node, kỹ sư vẫn dùng capture filter `dst host 198.51.100.20 and tcp dst port 443`.

**Bằng chứng:** Tại backend, packet thực đã có destination `203.0.113.20:8443`; filter cũ không match, nhưng backend access log có request và phản hồi.

**Nhận định:** Không phải backend không nhận packet: **điểm capture đã thấy tuple post-NAT**. Ghi mapping tại LB, dùng filter đúng backend IP/port và ghép request IDs/timestamps. Không gửi report “không có traffic” từ một filter không phù hợp vị trí.

### Tình huống F — Offload làm Wireshark báo frame lớn hơn MTU

**Bối cảnh:** Capture trên Linux host thấy `frame.len > 9000` khi interface MTU 1500, đội mạng nghi tunnel tạo oversized frames.

**Bằng chứng:** Host bật TSO/GSO; capture lấy buffer trước khi NIC phân đoạn. Capture tại điểm on-wire phù hợp hoặc counters không ghi nhận frame Ethernet vượt giới hạn.

**Nhận định:** Đây có thể là **offload/capture artifact**, không tự chứng minh MTU mismatch. Dùng `ethtool -k`, packet length/segment metadata và capture ở điểm khác, không tự tắt offload/đổi MTU trên production.

### Tình huống G — “Không có HTTP 503” vì traffic được mã hóa

**Bối cảnh:** Client nhận HTTP 503 từ HTTPS gateway. Wireshark capture đủ TCP 443, nhưng display filter `http.response.code == 503` không match.

**Bằng chứng:** TLS đã được thiết lập; HTTP response được mã hóa trong TLS records, pcap không có cơ chế giải mã được phép. Proxy access log ghi `status=503` và request ID tương ứng.

**Nhận định:** Display filter không thấy HTTP field vì **lớp ứng dụng không đọc được trong capture**, không chứng minh HTTP 503 không tồn tại. Dùng log ở TLS termination hoặc telemetry hợp lệ; không thu private key/session secrets để “làm hiện” payload.

### Tình huống H — TCP retransmission giả do capture bị thiếu packet

**Bối cảnh:** Wireshark tô nhiều `tcp.analysis.retransmission`; đội vận hành định chỉnh retransmission timeout ở server.

**Bằng chứng:** Bộ đếm capture drop ở SPAN collector rất cao; bắt trên server và client trực tiếp cho thấy chuỗi ACK/dữ liệu bình thường hơn; packet order ở SPAN không đầy đủ.

**Nhận định:** Cần phân biệt **mất packet trong quá trình đo** với mất packet trên đường truyền. Các trường TCP expert là suy luận từ dữ liệu được thu, có thể sai nếu thiếu nhiều packet. Cải thiện điểm đo/cửa sổ/filer/snaplen/collector trước khi quy nguyên nhân cho TCP stack.

## 18. Một quy trình chẩn đoán có thể lặp lại

~~~text
Người dùng báo kết nối lỗi/chậm, cần packet capture
                         |
                         v
         Xác định câu hỏi theo tầng và điểm đo
         (client / proxy / gateway / backend / pod)
                         |
                         v
         Điểm đo thực thấy IP/port nào?
         (pre/post NAT, inner/outer, IPv4/IPv6)
                         |
                         v
         Thiết kế CAPTURE FILTER đủ rộng
         để không bỏ bằng chứng cho câu hỏi
                         |
                         v
         Thu có giới hạn thời gian/số packet,
         snaplen và quyền truy cập phù hợp
                         |
                         v
         Kiểm captured count, drops, truncation
                         |
                         v
         Dùng DISPLAY FILTER để soi DNS/TCP/TLS/
         HTTP/ICMP/QUIC, đổi nhiều lần khi cần
                         |
                         v
         Gói không hiển thị?
            |-- Bị display filter ẩn → clear/đổi
            |-- Không có trong file → xét capture filter,
            |   snaplen, capture loss, interface, NAT
            |-- Giao thức mã hóa/không decode → logs
            |   endpoint hoặc dissector phù hợp
                         |
                         v
         Ghép bằng chứng hai điểm + app/proxy logs
         → kết luận và phép thử bác bỏ giả thuyết
~~~

### Chín bước tác nghiệp

1. **Chốt triệu chứng và phạm vi:** URL/hostname, nguồn client, IP/proxy/VPN, giao thức (TCP/UDP/QUIC), thời gian, lỗi nguyên văn và thao tác tái hiện an toàn.
2. **Chọn vị trí bắt gói:** client interface nào, resolver, VPN `wg0` hay physical `eth0`, proxy upstream hay backend, pod namespace hay node underlay. Xác nhận thấy **inner hay outer traffic**.
3. **Xây 5-tuple thật:** source/destination IP:port, protocol, chiều, trước/sau NAT; xác định DNS có A/AAAA và proxy có thay peer không.
4. **Chọn capture filter theo câu hỏi:** ưu tiên đủ để thấy request/reply và protocol control quan trọng (DNS, ICMP, ARP/NDP nếu cần), nhưng giới hạn host/port/thời lượng hợp pháp.
5. **Thu và lưu có kiểm soát:** công cụ/phiên bản, interface/link type, timezone, thời gian, snaplen, file hash/retention nếu quy trình yêu cầu; không thu tràn lan payload cá nhân.
6. **Kiểm capture quality:** packet captured/displayed counts, capture drops, truncated bytes, offload và clock drift; ghi rõ nếu thiếu một chiều.
7. **Phân tích bằng display filter:** TCP SYN/RST/retransmission, DNS query/response, ICMP PTB, TLS handshake, HTTP fields nếu plaintext/được giải mã hợp lệ, QUIC UDP, flow/stream IDs.
8. **Đối chiếu ít nhất một nguồn độc lập:** server/ingress logs, firewall counters, TCP_INFO, application telemetry hoặc second capture point. Không quy nguyên nhân chỉ từ “không thấy gói” trong một filter hẹp.
9. **Bàn giao kết luận:** nêu bằng chứng thấy/không thấy, giới hạn capture/filter và giả thuyết còn lại; chọn phép thử đổi **một biến** để bác bỏ giả thuyết trước khi thay firewall/routing/timeout.

## 19. Mẫu báo cáo capture filter vs display filter

~~~text
Sự cố/nghiệp vụ ảnh hưởng: ...
Ngày giờ/múi giờ, cửa sổ tái hiện: ...
Client/runtime, DNS/URL/proxy/VPN, source/dest thật: ...
Chặng được quan sát (client→proxy hoặc proxy→backend): ...
Host/interface, network namespace, link-layer type: ...
Inner hay outer tunnel? Pre/post NAT tuple?: ...
Điều cần kiểm tra/giả thuyết ban đầu: ...
CAPTURE FILTER nguyên văn: ...
Lý do chọn filter, protocol/traffic có thể bị loại: ...
Tool/version/backend (tcpdump/Wireshark/TShark, libpcap/Npcap): ...
Snaplen, packet/time limit, file format, nơi lưu an toàn: ...
Captured count, drop counts, truncated packets, offload: ...
DISPLAY FILTER nguyên văn cho mỗi lần phân tích: ...
Displayed count so với captured count: ...
5-tuple, TCP flags/sequence, DNS/ICMP/TLS/HTTP findings: ...
Source/dest của packet không thấy và điểm capture khác: ...
Log/counter/request ID đối chiếu: ...
Bằng chứng dương tính đã quan sát: ...
Điều không thể suy vì capture/filter/crypto giới hạn: ...
Giả thuyết cạnh tranh và phép thử tiếp theo: ...
Người chịu trách nhiệm, thay đổi tối thiểu và rollback: ...
~~~

**Bảo vệ dữ liệu:** Pcap có thể chứa URL query, DNS names, IP nội bộ, token, cookie, plaintext body, chứng chỉ và metadata định danh. Display filter **không xóa dữ liệu khỏi file gốc**. Capture filter có thể giảm rủi ro ngay từ đầu nhưng không tự biến pcap thành “ẩn danh”. Dùng quyền tối thiểu, mục đích rõ, snaplen thích hợp, thời hạn lưu, bảo vệ file và cách chia sẻ đã được phê duyệt. Không bật promiscuous/monitor mode hoặc thu traffic người khác ngoài phạm vi cho phép.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Capture filter khác display filter ở hệ quả quan trọng nhất nào?

**Đáp án:** Capture filter quyết định packet nào được giữ trong lần thu; display filter ẩn/hiện packet đã có sau khi giải mã. Packet bị loại khi capture không thể phục hồi từ file đó.

**Câu 2.** `ip.addr == 192.0.2.10 && tcp.port == 443` có phải biểu thức hợp lệ trong ô Capture Filter Wireshark không?

**Đáp án:** Không. Đó là Wireshark display-filter syntax. Capture tương ứng thường là `host 192.0.2.10 and tcp port 443`.

**Câu 3.** `src host 192.0.2.10` có đảm bảo thấy packet SYN-ACK của server gửi về client không?

**Đáp án:** Không. SYN-ACK có source là server, destination là client; cần filter hai chiều như `host 192.0.2.10` nếu interface thấy cả hai hướng.

**Câu 4.** Sau khi bắt bằng `tcp port 443`, đổi display filter thành `dns` có thể hiện DNS qua UDP 53 không?

**Đáp án:** Không nếu DNS đã bị capture filter loại và không được lưu. Cần thu lại với điều kiện bao gồm DNS tại điểm đo thích hợp.

**Câu 5.** Trong TShark, `-f` và `-Y` thường khác nhau thế nào?

**Đáp án:** `-f` nhận capture filter pcap/BPF; `-Y` nhận display filter Wireshark. Chúng áp ở hai bước khác nhau; không dùng chung grammar.

**Câu 6.** Vì sao `tcp.analysis.retransmission` không có BPF capture-filter tương đương đơn giản?

**Đáp án:** Đó là phân tích chuỗi TCP từ nhiều packet/sequence/timing, không phải một bit trong header. BPF capture filter cơ bản không giữ trạng thái/dissection theo cùng semantics.

**Câu 7.** `tcp.flags.syn == 1` có thể thấy những loại packet nào?

**Đáp án:** Cả SYN khởi đầu và SYN-ACK (vì cả hai có bit SYN=1). Để chọn SYN không ACK, kết hợp `tcp.flags.ack == 0`.

**Câu 8.** `http.response.code >= 500` không match gì trong capture HTTPS đã có TCP/TLS. Có thể nói server không trả HTTP 500 không?

**Đáp án:** Không. HTTP response có thể đã mã hóa trong TLS nên Wireshark không decode được status. Cần logs tại TLS termination hoặc telemetry hợp lệ.

**Câu 9.** TCP 443 nhìn thấy nhưng QUIC UDP 443 không có trong file `tcp port 443`. Có loại trừ HTTP/3 được không?

**Đáp án:** Không. Capture filter loại UDP. Cần kiểm UDP path và telemetry QUIC bằng capture/điểm đo phù hợp.

**Câu 10.** Một pcap chỉ chứa packet đi từ client không thấy reply. Có mấy nhánh cần xét trước kết luận server im lặng?

**Đáp án:** Ít nhất: capture filter chỉ `src host`, điểm capture không thấy chiều về, NAT/route bất đối xứng, capture packet loss hoặc server thật không trả. Phải kiểm từng nhánh.

**Câu 11.** Vì sao filter theo port có thể thiếu non-initial IPv4 fragments?

**Đáp án:** Những fragment sau có thể không chứa TCP/UDP header/cổng để BPF nhận diện. Nếu điều tra fragmentation, cần filter IP/host phù hợp và reassembly trên capture đầy đủ.

**Câu 12.** Snaplen 128 có phải capture filter chỉ giữ 128 packet không?

**Đáp án:** Không. Snaplen giới hạn số **byte của mỗi packet** được lưu, còn `-c` (ở tcpdump) giới hạn số packet. Hai khái niệm khác nhau.

**Câu 13.** Wireshark hiển thị `frame.len > 1500` trên host MTU 1500. Có chắc có frame jumbo trên dây không?

**Đáp án:** Không. TSO/GSO/GRO, tunnel/encapsulation và điểm capture có thể tạo kích thước quan sát khác on-wire; cần xác minh offload và capture khác.

**Câu 14.** `tcpdump` báo packets dropped by kernel. Có nghĩa firewall đã drop đúng số packet đó?

**Đáp án:** Không. Có thể là capture buffer/kernel collector không theo kịp. Firewall drop và capture loss là các metric khác.

**Câu 15.** Trong Kubernetes, capture trên node `eth0` không thấy pod IP dù pod↔pod hoạt động. Có thể do đâu?

**Đáp án:** Outer VXLAN/Geneve/IPsec có node/VTEP IP thay cho inner pod IP; còn namespace/veth, Service NAT hoặc dataplane eBPF. Cần chọn điểm inner/outer đúng.

**Câu 16.** `tcp.stream == 4` có dùng làm live capture filter được không?

**Đáp án:** Không. Nó là Wireshark display filter, stream index phát sinh khi phân tích file, không có trong TCP header để pcap filter chọn trước.

**Câu 17.** Filter `udp port 53` có đủ để chứng minh tất cả DNS của ứng dụng không?

**Đáp án:** Không. DNS có thể đi TCP 53, DoH/DoT, proxy hoặc cached resolver; phải xác định đường DNS thực của ứng dụng.

**Câu 18.** Cần dùng gì để xác định ICMPv4 PTB và ICMPv6 PTB trong file capture đủ dữ liệu?

**Đáp án:** Display `icmp.type == 3 && icmp.code == 4` cho IPv4 Fragmentation Needed, `icmpv6.type == 2` cho IPv6 Packet Too Big; capture filter phải giữ ICMP ở điểm quan sát thích hợp.

**Câu 19.** Capture filter hẹp có lợi gì và rủi ro gì?

**Đáp án:** Giảm dung lượng/CPU và hạn chế thu dữ liệu ngoài mục tiêu; rủi ro loại mất packet điều tra quan trọng và không phục hồi được từ file đã ghi.

**Câu 20.** Một file full capture và file “export displayed packets” có tương đương không?

**Đáp án:** Không nhất thiết. Export subset có thể chỉ chứa packet đang hiển thị, không còn toàn bộ dữ liệu của file gốc. Báo cáo phải ghi file nào là full capture, file nào là subset.

## 21. Bài tập tổng hợp: một lỗi HTTPS gói lớn qua VPN

Trong **lab được phép**, dựng hoặc dùng bản ghi traffic đã làm sạch gồm client, DNS resolver, một VPN tunnel và HTTPS server. Giả lập hai lần truy cập: request nhỏ hoạt động, response lớn treo. Thiết kế:

1. **Capture A tại client inner interface** đủ thấy DNS (nếu có), TCP 443 và ICMP liên quan. Ghi capture filter chính xác và lý do không loại chiều SYN-ACK.
2. **Capture B ở outer VPN interface** dùng đúng peer IP, UDP tunnel port và ICMP; ghi vì sao filter theo inner server IP có thể không match outer encrypted packets.
3. **Display các bước:** DNS query/response, SYN/SYN-ACK, TLS ClientHello, TCP retransmission/ACK, ICMPv4 fragmentation-needed hoặc ICMPv6 PTB (nếu xuất hiện).
4. **So chất lượng thu:** captured vs displayed, capture drops, truncated bytes, offload và timestamp synchronization.
5. **Đề xuất hai giả thuyết cạnh tranh:** Ví dụ PMTU black hole so với proxy/backend response timeout. Chọn một phép đo ở gateway/endpoint hoặc log để bác bỏ từng giả thuyết.

Điều kiện đạt bài: nộp bảng gồm **capture filter**, **display filter**, **điểm bắt**, **những packet chắc chắn được giữ**, **những packet có thể đã bị loại**, **bằng chứng đã quan sát và giới hạn của nó**. Kết luận phải chỉ ra phân biệt được “**không có trong file**”, “**đang bị ẩn bởi display filter**”, “**chưa decode được giao thức**” và “**có thể mất gói trong quá trình capture**”, trước khi đề xuất thay đổi cấu hình mạng hoặc ứng dụng.
