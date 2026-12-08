# Phân biệt lỗi cạn cổng tạm thời ở máy khách với cạn cổng SNAT

Một ứng dụng tạo nhiều kết nối HTTPS ngắn và bắt đầu báo timeout. Trên máy khách, nhóm vận hành thấy hàng nghìn socket TIME_WAIT. Trên tường lửa NAT, biểu đồ số kết nối cũng tăng. Có người đề xuất mở rộng dải cổng tạm thời trên máy khách; người khác muốn thêm địa chỉ IP công cộng vào NAT gateway. **Hai thay đổi này xử lý hai tài nguyên khác nhau.** Nếu chưa biết cổng bị cạn ở đâu thì cả hai đều có thể không giải quyết được lỗi.

Bài thuộc chương **NAT và conntrack** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình chẩn đoán có bằng chứng: xác định triệu chứng và phạm vi ảnh hưởng, đọc trạng thái TCP tại máy khách, kiểm tra bảng dịch SNAT và conntrack, đối chiếu gói tin trước/sau thiết bị mạng, rồi xác minh DNS, IP, routing, TCP, TLS và HTTP ở đúng điểm. Không thay đổi cấu hình theo phỏng đoán.

Mọi IP, hostname, số lượng và output trong bài là **ví dụ minh họa**, không phải kết quả đo hệ thống thật. Chỉ thực hiện phép thử và thu log trên máy, thiết bị hoặc hệ thống được cấp quyền.

## 1. Hai loại cạn cổng, hai nơi cấp phát khác nhau

**Cổng nguồn tạm thời (ephemeral source port)** là cổng mà hệ điều hành máy khởi tạo kết nối thường tự chọn cho TCP hoặc UDP khi ứng dụng không chỉ định. **Cổng SNAT** là cổng nguồn phía sau phép dịch Source NAT mà NAT device chọn để nhiều luồng có thể chia sẻ một hoặc nhiều địa chỉ egress.

~~~mermaid
flowchart LR
    A["Client A<br/>10.20.1.10:51001"] -->|"Trước NAT<br/>SYN: 10.20.1.10:51001 → 203.0.113.80:443"| N["SNAT gateway"]
    N -->|"Sau NAT<br/>SYN: 198.51.100.10:42001 → 203.0.113.80:443"| S["Server<br/>203.0.113.80:443"]
    S -. "SYN-ACK tới 198.51.100.10:42001" .-> N
    N -. "Dịch ngược tới 10.20.1.10:51001" .-> A
~~~

Trong ví dụ, **51001** là cổng nguồn của client; **42001** là cổng bên ngoài của SNAT. NAT có thể **giữ nguyên** cổng 51001 nếu còn khả dụng hoặc dịch sang một cổng khác, tùy thuật toán và chính sách. Không được mặc định mọi luồng đều đổi cổng hoặc đều giữ nguyên cổng.

| Tiêu chí | Cạn ephemeral port ở máy khách | Cạn cổng SNAT tại gateway |
| --- | --- | --- |
| Ai chọn cổng? | TCP/UDP stack của client hoặc ứng dụng bind | NAT gateway/firewall/egress proxy thực hiện SNAT |
| Địa chỉ nguồn liên quan | IP nguồn cục bộ của máy/namespace | IP egress sau SNAT hoặc địa chỉ trong NAT pool |
| Giai đoạn lỗi điển hình | Client không cấp phát được cặp local address/port phù hợp trước hoặc khi khởi tạo kết nối | Client đã phát luồng tới gateway nhưng gateway không cấp được mapping SNAT phù hợp |
| Dấu hiệu ở ứng dụng | Có thể gặp EADDRNOTAVAIL, EADDRINUSE hoặc lỗi bind/connect cục bộ; tùy OS/API | Thường timeout/retransmission, đôi khi RST/ICMP hoặc lỗi từ gateway; tùy thiết bị |
| Bằng chứng trọng yếu | Socket/bind error, dải cổng, local sockets và nguồn IP thực | SNAT allocation failure, NAT pool/port utilization, luồng ở hai phía NAT |
| Phạm vi ảnh hưởng | Một host, IP nguồn, network namespace hoặc process | Nhiều client dùng chung NAT egress, một destination/pool hoặc một gateway |
| Cách xử lý tiềm năng | Giảm connection churn, pooling, quản lý TIME_WAIT và dải cổng theo thiết kế | Giảm churn, mở rộng SNAT capacity/pool, phân tán egress hoặc sửa allocation policy |

**Cùng một ứng dụng có thể bị cả hai loại giới hạn**, hoặc không bị loại nào. TCP TIME_WAIT cao, SYN retransmission hay HTTP timeout **không tự chứng minh** cạn cổng.

## 2. TCP connection được nhận diện bằng tuple, không chỉ một port

Về nguyên tắc, một TCP connection được nhận diện bởi:

~~~text
(protocol, source IP, source port, destination IP, destination port)
~~~

Ví dụ:

~~~text
TCP 10.20.1.10:51001 -> 203.0.113.80:443
TCP 10.20.1.10:51001 -> 203.0.113.81:443
~~~

Hai tuple có **đích khác nhau** nên không nhất thiết là cùng connection. Một số TCP stack có thể tái sử dụng cùng local port cho các kết nối tới các destination khác nhau theo quy tắc của nó. Vì vậy không suy rằng “máy có 28.000 ephemeral ports thì tổng cộng chỉ mở được đúng 28.000 TCP connections tới mọi đích”. Giới hạn phụ thuộc source IP, destination tuple, cách dùng bind/connect, trạng thái socket, reserved ports và chính sách OS.

Tại NAT gateway, mỗi flow cần một bản dịch cho phép phản hồi ngoài đi đúng về nguồn trong. Với nhiều client chia sẻ **một IP SNAT** và cùng remote destination, gateway có thể cần các **external source ports khác nhau** để tránh trùng tuple phía ngoài.

~~~text
Client A 10.20.1.10:51001 -> 203.0.113.80:443
    SNAT thành 198.51.100.10:42001 -> 203.0.113.80:443

Client B 10.20.1.11:51001 -> 203.0.113.80:443
    SNAT thành 198.51.100.10:42002 -> 203.0.113.80:443
~~~

Một số NAT implementation **có thể tái dùng external IP:port cho các destination khác nhau** theo chính sách mapping/filtering; các nền tảng khác yêu cầu hoặc dự trữ tài nguyên khác. Do đó capacity không thể tính chính xác từ “65.535 port × số IP public” nếu chưa biết thuật toán, reserved ports, giao thức, cấu hình và quota per-destination/per-private-IP của chính thiết bị.

### TCP, UDP, IPv4 và IPv6 có giới hạn khác nhau

- **TCP và UDP** có không gian cổng giao thức riêng và timeout/connection tracking khác nhau.
- **QUIC/HTTP/3** thường dùng UDP 443; không thể suy tình trạng UDP NAT từ số TCP TIME_WAIT.
- Với **IPv6 end-to-end không dùng NAT**, client vẫn cần cổng tạm thời nhưng không có áp lực SNAT IPv4 tại gateway tương ứng.
- Một hệ thống có thể dùng **NAT64, NAT66 hoặc proxy**; khi đó phải vẽ lại điểm cấp phát cổng thực, không mặc định toàn bộ IPv6 đi thẳng.
- **NAT và TCP proxy khác nhau**: proxy có thể terminate một TCP session và khởi tạo TCP session mới, tạo **một điểm cạn ephemeral port mới** ở phía proxy bên cạnh SNAT.

## 3. Dải cổng ephemeral: đọc giá trị thực, đừng học thuộc mặc định

Trên Linux, dải port cấp phát tự động cho nhiều kết nối IPv4/IPv6 được cấu hình qua tham số **net.ipv4.ip_local_port_range** trong network namespace thích hợp. Ví dụ minh họa:

~~~text
32768 60999
~~~

Nếu coi hai đầu đều được tính, khoảng này có:

\[
60999 - 32768 + 1 = 28232\ \text{cổng}.
\]

Đây chỉ là **số giá trị port trong dải cấu hình**, không phải cam kết số TCP connection đồng thời trên mọi remote endpoint. Cổng reserved, cổng đã bind, tuple trùng, TIME_WAIT và cơ chế chọn port của ứng dụng còn ảnh hưởng đến số kết nối có thể mở.

### Kiểm tra trên Linux

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
cat /proc/net/sockstat
ss -s
~~~

**Ý nghĩa:**

- ip route get cho biết **source address và route** dự kiến cho destination theo ngữ cảnh tra cứu. Trên host đa NIC, VPN hoặc policy routing, cần kiểm tra đúng source, mark và network namespace nếu có.
- ip_local_port_range và ip_local_reserved_ports giúp biết dải cấp phát và port loại trừ; không phải lệnh sửa.
- /proc/net/sockstat và ss -s cho thống kê socket tổng hợp ở góc nhìn của hệ thống đang đọc.
- Dữ liệu là **snapshot**, cần ghi timestamp và so với cửa sổ lỗi; một giá trị cao khi hết lỗi chưa đủ kết luận.

Nếu hệ thống chạy container, kết quả lệnh bên trong container có thể thuộc **network namespace riêng**; không được dùng socket count của host thay cho workload pod, hoặc ngược lại, khi chưa biết luồng tạo kết nối ở lớp nào.

### Kiểm tra trên Windows

~~~powershell
Get-Date -Format o
netsh int ipv4 show dynamicport tcp
netsh int ipv6 show dynamicport tcp
Get-NetTCPConnection | Group-Object State |
  Sort-Object Count -Descending |
  Select-Object Count, Name
Get-NetTCPConnection -State SynSent
~~~

Windows có dải dynamic TCP port có thể cấu hình; giá trị thường gặp trên một số bản là 49152–65535 nhưng **phải đọc cấu hình thực**, không mặc định tất cả Windows có cùng dải. Với ứng dụng UDP, kiểm tra dynamic port UDP riêng. Lệnh liệt kê toàn bộ kết nối trên máy tải lớn có thể rất dài và tốn tài nguyên; ưu tiên giới hạn theo process, trạng thái và destination, không chạy polling dày liên tục.

Một thao tác đọc có kiểm soát theo đích:

~~~powershell
Get-NetTCPConnection |
  Where-Object {
    $_.RemoteAddress -eq '203.0.113.80' -and $_.RemotePort -eq 443
  } |
  Group-Object State |
  Select-Object Name, Count
~~~

Nếu ứng dụng chạy qua HTTP proxy, remote address mà OS thấy có thể là **proxy**, không phải website; hãy phân tích theo endpoint TCP thực.

## 4. TIME_WAIT, SYN_SENT và lỗi từ socket: nhìn đúng trạng thái

TCP socket có nhiều trạng thái; chúng không có cùng ý nghĩa với việc cạn nguồn tài nguyên.

| Trạng thái/dấu hiệu | Điều mô tả | Giới hạn khi diễn giải |
| --- | --- | --- |
| **ESTABLISHED** | Kết nối TCP đã thiết lập | Có thể idle, pooled hoặc đang trao đổi dữ liệu |
| **SYN_SENT** | Máy khởi tạo đã gửi SYN, chờ tiến trình handshake | Có thể route/firewall/server/SNAT gây timeout; chưa đủ biết nơi drop |
| **TIME_WAIT** | Một phía giữ trạng thái sau đóng TCP để xử lý duplicate/late segment | Có thể giữ tuple một thời gian; không phải bản thân nó là lỗi |
| **CLOSE_WAIT** | Peer đã đóng chiều của nó, local app chưa hoàn tất đóng socket | Tăng kéo dài có thể gợi ý app không close đúng |
| **EADDRNOTAVAIL** | Không thể dùng local address theo thao tác socket; đôi khi do hết cổng thích hợp | Có thể do IP nguồn không tồn tại hoặc bind sai; phải đọc context |
| **EADDRINUSE** | Local bind/tuple đang xung đột theo quy tắc OS | Không tự chứng minh hết toàn bộ ephemeral range |
| **EMFILE/ENFILE** | Hết file descriptors của process/hệ thống | Tài nguyên FD, khác port exhaustion |
| **ETIMEDOUT** | Kết nối/hoạt động chờ không thành công trong timeout | Không tự chỉ ra SNAT, route hay server |

Ví dụ Linux:

~~~bash
ss -s
ss -tan state syn-sent
ss -tan state time-wait
ss -tan state established '( dst 203.0.113.80 and dport = :443 )'
~~~

Lưu ý: hai lệnh liệt kê theo trạng thái có thể tạo output rất lớn. Ở máy production cần **giới hạn kích thước và tần suất** hoặc lấy tổng hợp đã được hỗ trợ; tránh thu hàng triệu dòng socket vô ích.

**TIME_WAIT cao không đồng nghĩa đã cạn ephemeral port.** Nó là một yếu tố có thể làm giảm khả năng tái sử dụng tuple trong một số tình huống, đặc biệt nhiều kết nối ngắn tới cùng destination. Nhưng TCP stack có quy tắc tái sử dụng, source IP và remote tuple khác nhau; cần quan sát **lỗi cấp phát local port hoặc socket**, dải cổng và hành vi SYN thực.

**SYN_SENT cao không nhất thiết là client port exhaustion.** Nếu SYN đã được client phát ra, local port đã được chọn cho lần thử đó. Cần kiểm tra đường đi-về, NAT mapping và response; không quy hết cổng client chỉ dựa vào số lượng SYN_SENT.

## 5. SNAT mapping và bảng conntrack là hai khái niệm liên quan nhưng không đồng nhất

**Conntrack** theo dõi trạng thái luồng để hỗ trợ firewall stateful, NAT và những chức năng liên quan. **SNAT mapping** là thông tin thay đổi source IP/port cho một luồng. Một flow có thể được theo dõi mà **không bị SNAT**; ngược lại, SNAT trên các nền tảng khác nhau có thể quản lý tài nguyên và quota ngoài mô hình Linux conntrack truyền thống.

Các tình huống khác nhau:

1. **Conntrack table gần/đạt giới hạn:** không có chỗ theo dõi connection mới; có thể gây drop đối với nhiều loại traffic, kể cả flow không cần SNAT.
2. **SNAT port allocation thất bại:** vẫn có thể còn dung lượng theo dõi flow nhưng không còn external tuple/port phù hợp cho mapping được yêu cầu.
3. **Firewall policy drop:** một packet bị chặn do ACL, state hoặc security policy, không liên quan thiếu cổng.
4. **NAT mapping tồn tại nhưng response không về:** có thể route bất đối xứng, mất state ở node HA, upstream down hoặc lỗi return path.
5. **Application connection limit:** server/proxy/SDK đạt giới hạn kết nối hoặc file descriptors; không phải NAT port exhaustion.

**Không lấy một counter nf_conntrack_count cao làm bằng chứng cạn SNAT port.** Cần có drop reason hoặc allocation-failure log/counter, mapping count theo đúng NAT pool/destination và capture.

### Trên Linux làm NAT gateway

Lệnh chỉ đọc, yêu cầu công cụ và quyền thích hợp:

~~~bash
date -Is
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
conntrack -S
~~~

Nếu được phép đọc danh sách conntrack theo một luồng mục tiêu:

~~~bash
sudo conntrack -L -p tcp \
  --orig-src 10.20.1.10 \
  --orig-dst 203.0.113.80
~~~

Không phải tất cả phiên bản conntrack tool hoặc loại NAT đều biểu diễn output giống nhau; kiểm tra cú pháp của bản triển khai. **conntrack -L** trên gateway lớn có thể tiêu tốn tài nguyên và lộ địa chỉ/port của khách hàng; dùng filter và thời điểm ngắn, không dump cả bảng nếu chưa được cho phép.

Một entry **minh họa**:

~~~text
tcp ... ESTABLISHED
  src=10.20.1.10 dst=203.0.113.80 sport=51001 dport=443
  src=203.0.113.80 dst=198.51.100.10 sport=443 dport=42001
  ...
~~~

Tuple đầu cho thấy chiều gốc trước NAT; tuple phản hồi có thể giúp suy ra IP/port SNAT phía ngoài. Các flag/timeout và cấu trúc cụ thể phụ thuộc kernel, flow offload, netfilter hook và NAT implementation. Không dùng một dòng mẫu để đoán tất cả mapping của gateway.

### Nếu NAT dùng nftables/iptables hoặc thiết bị hãng

Có thể đọc rule NAT **khi được cấp quyền**, ví dụ:

~~~bash
sudo nft list ruleset
sudo iptables -t nat -S
~~~

Hai lệnh chỉ đọc nhưng output có thể rất dài, chứa topology và chính sách nhạy cảm; không nhất thiết cả hai cùng được sử dụng. Chọn công cụ thật của hệ thống và trích phần liên quan đến egress IP/NAT pool; **không sửa rule** trong bài kiểm tra.

Với firewall appliance hoặc cloud NAT gateway, hãy tìm trong tài liệu/chỉ số chính thức các trường tương ứng với **active translations**, **failed allocations**, **port utilization**, **dropped sessions**, **per-destination capacity** và **configured egress IPs**. Tên metric, đơn vị và giới hạn khác nhau theo vendor; không áp dụng ngưỡng cứng của một sản phẩm cho mọi thiết bị.

## 6. Phép đo nào phân biệt hai tình huống?

Giả sử client A gửi HTTPS tới server D thông qua gateway N.

~~~mermaid
flowchart TD
    A["App báo connect failure / timeout"] --> B{"Lỗi local socket rõ ràng?"}
    B -->|"EADDRNOTAVAIL / bind error"| C["Kiểm tra local IP, ephemeral range, socket tuple và TIME_WAIT"]
    B -->|"Timeout / SYN retries"| D["Thu SYN tại client và pre-NAT"]
    C --> E{"Client có phát SYN của lần lỗi?"}
    E -->|Không| F["Ưu tiên giả thuyết local bind/port/resource"]
    E -->|Có| D
    D --> G{"SYN có xuất hiện phía sau SNAT?"}
    G -->|Không| H["Kiểm tra SNAT allocation, conntrack, ACL, route, capture loss"]
    G -->|Có| I["Kiểm tra server, SYN-ACK đường về, firewall và TCP"]
    H --> J["Đối chứng log/counter đúng thời điểm và mapping"]
    F --> J
    I --> J
    J --> K["Chỉ kết luận cơ chế khi đủ bằng chứng"]
~~~

**Câu hỏi quan trọng nhất:** khi ứng dụng lỗi, có **SYN tương ứng được phát khỏi client** hay không? Nếu socket connect thất bại ngay vì không cấp được local port, thông thường sẽ **không có SYN của lần thử bị từ chối**. Nếu client đã phát SYN và NAT gateway không tạo được mapping thì **SYN có thể xuất hiện trước NAT nhưng vắng sau NAT**. Tuy nhiên thiết bị có thể drop vì firewall ACL, route, MTU hoặc capture miss — cần **allocation failure counter/log** để tách nguyên nhân.

| Bằng chứng | Ưu tiên kết luận | Phải loại trừ |
| --- | --- | --- |
| Client log EADDRNOTAVAIL tại connect; không thấy SYN tương ứng | Có khả năng lỗi cấp local source address/port | Sai source IP, bind explicit, interface down, capture miss |
| Socket source port range bị sử dụng dày tới một endpoint; local errors tăng | Ủng hộ port/tuple pressure tại client | Connection leaks, FD limit, address binding policy |
| Client có SYN; pre-NAT thấy SYN; post-NAT không có; SNAT allocation failures tăng | Ủng hộ cạn SNAT port hoặc policy mapping | ACL drop, capture fidelity, routing, platform quota |
| Pre/post NAT đều thấy SYN; server không có SYN-ACK | Không đủ để nói SNAT exhaustion | Server listener/firewall hoặc mất trên đường |
| Server đã phát SYN-ACK; client không nhận | Ưu tiên return path, NAT state/filtering hoặc capture | Asymmetric route, HA state, capture drop |
| nf_conntrack_count gần nf_conntrack_max và log table full | Conntrack table saturation là ứng viên | SNAT port shortage riêng; flow không cần NAT cũng bị ảnh hưởng |
| Nhiều client qua một public IP chỉ lỗi đến cùng destination | Có thể per-destination SNAT port pressure | Destination capacity, CDN IP, rate limiting, LB |

**Đừng chỉ suy từ thông báo “Cannot assign requested address”.** Nó thường gặp khi không có local ephemeral port phù hợp, nhưng cũng có thể do app yêu cầu bind vào IP không tồn tại hoặc network namespace không có source address ấy. Phải đọc dòng lệnh/socket code và route/source IP.

## 7. Thu bằng chứng trước và sau SNAT bằng packet capture

Đặt các điểm đo trong topology:

~~~text
Client A     Gateway N (inside)    Gateway N (outside)     Server D
  [C1]  -->       [C2]         -->          [C3]       -->    [C4]

C1: gói thật từ client
C2: gói đến thiết bị NAT trước khi dịch
C3: gói ra thiết bị NAT sau khi dịch
C4: gói đến server (nếu bạn quản trị được)
~~~

### Ví dụ tcpdump được giới hạn

Trên client A:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 -c 200 \
  'tcp and host 203.0.113.80 and port 443'
~~~

Trên interface inside của NAT gateway (ví dụ lan0):

~~~bash
sudo tcpdump -i lan0 -nn -tttt -s 0 -c 200 \
  'tcp and src host 10.20.1.10 and dst host 203.0.113.80 and dst port 443'
~~~

Trên interface outside của gateway (ví dụ wan0):

~~~bash
sudo tcpdump -i wan0 -nn -tttt -s 0 -c 200 \
  'tcp and src host 198.51.100.10 and dst host 203.0.113.80 and dst port 443'
~~~

Các tên eth0, lan0 và wan0 chỉ minh họa. Bộ lọc ở ngoài NAT dùng **IP đã dịch**, không phải IP riêng 10.20.1.10. Nếu thiết bị có nhiều WAN, policy routing, offload hoặc capture ở điểm khác netfilter hooks, vị trí bắt có thể khác; ghi rõ interface, hook hoặc điểm TAP/SPAN và cách quan sát.

**Quan trọng:** capture thiếu SYN ở C3 không tự chứng minh gateway đã drop — có thể NAT chọn IP khác, traffic đi interface khác, filter sai, capture buffer quá tải, route thay đổi hoặc hardware offload bỏ qua capture. Ghép **timestamp, TCP flags, IP/port tuple, NAT mapping/log và packet counters** trước khi kết luận.

### Cách ghép đúng một lần connect

| Điểm | Gói quan sát minh họa | Ý nghĩa |
| --- | --- | --- |
| C1 client | 10.20.1.10:51001 → 203.0.113.80:443, SYN | Client đã cấp port và phát SYN |
| C2 inside | 10.20.1.10:51001 → 203.0.113.80:443, SYN | SYN tới được gateway |
| C3 outside | 198.51.100.10:42001 → 203.0.113.80:443, SYN | SNAT mapping đã tạo và gửi ra |
| C3 outside | 203.0.113.80:443 → 198.51.100.10:42001, SYN-ACK | Phản hồi đã tới WAN NAT |
| C2 inside | 203.0.113.80:443 → 10.20.1.10:51001, SYN-ACK | Gateway đã dịch ngược và gửi về LAN |
| C1 client | SYN-ACK tương ứng | Client có thể hoàn thành handshake |

Với thiết bị tạo kết nối mới (L7 proxy), hai phía có thể có TCP sequence/ports độc lập; không thể dùng bảng trên như NAT translation một-một. Khi đó cần log proxy/request ID và cả hai TCP sessions riêng.

### Khi phải điều tra gói không tới NAT

Nếu C1 thấy SYN nhưng C2 không thấy, kiểm tra VLAN, switch, local gateway, ARP/ND, tunnel, route và capture; chưa có căn cứ gọi “SNAT hết cổng”. Nếu C2 thấy SYN và C3 không thấy mà NAT logs báo ACL drop, đó là **policy drop**, không phải port exhaustion.

## 8. Phân biệt SNAT exhaustion với conntrack table full

Trong Linux conntrack, trạng thái bảng có thể kiểm tra qua:

~~~bash
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
conntrack -S
~~~

Nếu count chạm max, log có sự kiện **table full** và flow mới không được theo dõi, ứng viên cơ chế là **cạn conntrack entries**. Nó có thể làm lỗi cả lưu lượng không SNAT. Ngược lại, gateway có thể chưa đầy bảng conntrack nhưng **không còn external source tuple thích hợp** trong port pool của SNAT cho một destination.

| Tình huống | Conntrack occupancy | SNAT port pool | Dấu hiệu xác nhận |
| --- | --- | --- | --- |
| Conntrack full | Gần/đạt max | Có thể vẫn còn port | Table-full/drop counters và log |
| SNAT pool cạn | Có thể chưa cao | Đạt giới hạn allocation của scope liên quan | SNAT allocation failures, per-destination/egress-IP metrics |
| ACL block | Có thể bình thường | Còn đủ | Firewall policy log drop |
| Server down | Có thể bình thường | Vẫn tạo translation | Post-NAT SYN đi ra nhưng không có phản hồi |
| Client ephemeral hết | Gateway không thấy SYN của lần lỗi | Không nhất thiết cạn | Local socket error, port pressure tại client |

Một số NAT gateway có **port block allocation** theo client IP, instance hoặc destination; số port đã **reserved/allocated** khác số port **đang có active flows**. Cần biết metric đo allocated blocks, mappings đang mở, attempts hay failures để diễn giải đúng. Không so trực tiếp hai biểu đồ khác đơn vị rồi kết luận “còn 20% là đủ”.

## 9. Mô hình sức chứa: vì sao connection churn gây áp lực?

Giả sử ứng dụng tạo nhiều kết nối ngắn tới cùng endpoint qua một gateway chia sẻ SNAT IP. Mỗi kết nối cần translation còn hiệu lực cho tới khi NAT xóa entry theo trạng thái/timeout. Tốc độ tạo mới cao và timeout giữ entry lâu có thể làm số mapping cùng tồn tại tăng mạnh.

Ước lượng bằng quan hệ đơn giản:

\[
N \approx \lambda \times T
\]

Trong đó **N** là số mapping đang tồn tại trung bình, **λ** là tốc độ tạo mapping mới (mappings/giây), **T** là thời gian tồn tại trung bình (giây). Đây chỉ là **ước lượng vận hành**, không phải công thức tính quota chính xác của mọi NAT.

Ví dụ, 400 mapping mới mỗi giây được giữ trung bình 90 giây sẽ cần xấp xỉ:

\[
400 \times 90 = 36\,000\ \text{mapping đồng thời}.
\]

Nếu tất cả tập trung vào một external destination qua một IP SNAT và thiết bị có giới hạn thấp hơn theo scope đó, allocation failures có thể xuất hiện. Nếu trải trên nhiều destination và thiết bị cho phép port reuse có điều kiện, kết quả khác. Nếu có quota theo client hoặc reserved port blocks, kết quả cũng khác.

### Những yếu tố đẩy λ hoặc T tăng

- Ứng dụng **không reuse HTTP keep-alive** mà mở TCP/TLS cho mỗi request.
- Retry storm khi backend chậm, retry không backoff hoặc deadline quá ngắn.
- Proxy/sidecar tạo upstream connection riêng cho từng request.
- Client bị timeout khi server unreachable, NAT giữ state chờ lâu.
- Idle timeout hoặc TCP state timeout không phù hợp kiểu lưu lượng.
- Nhiều pod/node cùng đi qua **một public SNAT IP** tới một dịch vụ.
- Batch job, health checker hoặc crawler được khởi động đồng thời.

**Giải pháp thường ưu tiên giảm connection churn** qua connection pooling/keep-alive, HTTP/2 hoặc gRPC long-lived connections khi phù hợp, retry có backoff và concurrency limits. Nhưng phải kiểm tra dịch vụ có yêu cầu isolate connection hay không; HTTP/2 pooling không phải giải pháp tự động cho mọi kiến trúc.

## 10. Các tình huống gây nhầm lẫn gần giống port exhaustion

### 10.1 Hết file descriptor

Nếu ứng dụng hoặc OS chạm giới hạn FD, tạo socket mới có thể lỗi EMFILE/ENFILE trước cả khi cần chọn source port. Trên Linux có thể xem theo quyền phù hợp:

~~~bash
ulimit -n
cat /proc/net/sockstat
ss -s
~~~

Không tăng ulimit hay giới hạn hệ thống theo cảm tính. Cần phân biệt FD leak, socket không được đóng, cấu hình service limits và lượng connection thực.

### 10.2 Local bind sai địa chỉ

Ứng dụng bind tới IP nguồn **không tồn tại** trên interface/namespace có thể nhận EADDRNOTAVAIL dù ephemeral range còn rảnh. Kiểm tra ip address, route lookup, bind source setting và VPN failover.

### 10.3 Server hoặc firewall áp connection rate limit

Client phát SYN và post-NAT đã thấy SYN; server hoặc firewall upstream có thể drop theo rate/policy. TCP SYN retries gây timeout giống SNAT exhaustion nhưng NAT allocation không thất bại.

### 10.4 DNS/CDN thay destination

DNS A/AAAA có thể chuyển request sang nhiều IP theo thời gian. NAT capacity per-destination và khả năng reuse port có thể khác, nên cần ghi **địa chỉ thực** mà mỗi connection dùng, không chỉ FQDN.

### 10.5 TCP TIME_WAIT hoặc conntrack timeout

TIME_WAIT tại máy khách và timeout state ở NAT gateway **không phải cùng một bộ đếm**. Thiết bị NAT có thể giữ mapping trong một thời gian khác host và có chính sách tái sử dụng riêng. Không lấy số TIME_WAIT của client bằng số port SNAT đang bị giữ.

### 10.6 Proxy và double NAT

Trong Kubernetes, có thể có **pod ephemeral port → node SNAT/masquerade → central egress gateway SNAT**. Một HTTP forward proxy có thể khởi tạo **TCP connection mới** tới upstream. Lỗi tại node SNAT, gateway trung tâm hay proxy outbound đều có thể biểu hiện như timeout ở pod; cần xác định từng điểm dịch trước khi thay cổng trên máy khách.

## 11. Quy trình chẩn đoán có thể tái hiện

1. **Xác nhận triệu chứng:** thao tác lỗi là connect, DNS lookup, TLS handshake hay HTTP response? Ghi mã lỗi gốc, timestamp, tần suất và tỷ lệ.
2. **Định danh luồng:** source IP/port, destination IP/port, protocol TCP/UDP, DNS kết quả, interface, gateway, namespace/VPN và proxy nếu có.
3. **Khoanh phạm vi:** một host/process hay nhiều máy dùng cùng NAT IP; một destination hay nhiều destination; có trùng batch workload không?
4. **Thu local socket evidence:** ephemeral range, reserved ports, ss/netstat trạng thái và số kết nối theo destination, process log (EADDRNOTAVAIL/EMFILE/ETIMEDOUT).
5. **Xác nhận SYN được phát:** capture client và điểm trước NAT cho đúng lần lỗi; so socket error để phân biệt local allocation.
6. **Đối chiếu SNAT:** mapping tuple, NAT pool/public IP, allocation counters, per-destination limits, pre/post-NAT capture và thời điểm.
7. **Tách conntrack và policy:** count/max, table-full logs, ACL/NAT rule hit, route và HA state; không gộp các bộ đếm.
8. **Kiểm tra đường về:** sau khi thấy post-NAT SYN, có SYN-ACK ngoài WAN và phản hồi đã dịch về client chưa?
9. **Đối chứng TCP/TLS/HTTP:** kết nối thực tới hostname và service có hoạt động hay chỉ ping được; nếu cần dùng request ID cùng thời điểm.
10. **Đề xuất biện pháp ít rủi ro nhất**, được phê duyệt, có rollback và tiêu chí đo lại. Không flush conntrack, đổi sysctl, xóa session hoặc restart gateway để “thử” trước khi ghi chứng cứ.

### Ma trận quyết định nhanh

| Phát hiện | Giả thuyết cần ưu tiên | Phép đo tiếp theo |
| --- | --- | --- |
| Một process báo EADDRNOTAVAIL, không SYN | Local bind/source IP/ephemeral port | ip route get, local range, process socket metrics |
| Nhiều pod trên một node cùng lỗi, NAT gateway trung tâm bình thường | Pod/node ephemeral hoặc node SNAT | Đo trong namespace/pod và điểm egress node |
| Nhiều client cùng NAT IP lỗi tới một destination, local SYN có | SNAT per-destination port pressure | NAT allocation failure metric và pre/post-NAT capture |
| NAT có table-full log, nhiều loại flow lỗi | Conntrack saturation | Conntrack count/max, drops, memory/policy |
| NAT đã SNAT SYN và gửi ra | Chưa có bằng chứng port exhaustion cho flow đó | Server SYN-ACK, return path, firewall |
| HTTP 429/503 sau TCP/TLS thành công | Server/app throttling hoặc lỗi backend | HTTP response headers, app logs, limits |

## 12. Tình huống A — Một client cạn local ephemeral ports

**Bối cảnh giả định:** một worker Linux gọi liên tục tới **203.0.113.80:443** và tạo một TCP connection cho mỗi request. Sau vài phút, log có lỗi:

~~~text
connect(): Cannot assign requested address (EADDRNOTAVAIL)
Destination: 203.0.113.80:443
Source IP selected: 10.20.1.10
~~~

Quan sát bổ sung:

~~~text
ip_local_port_range: 32768 60999
Nhiều local tuples tới cùng destination
Socket TIME_WAIT/ESTABLISHED tăng theo cửa sổ lỗi
Không có SYN mới tương ứng với các lần connect bị từ chối
SNAT gateway không báo allocation failure
~~~

**Nhận định:** có bằng chứng ủng hộ local source-port/tuple pressure. Nhưng phải loại trừ ứng dụng bind source IP sai, socket/FD limit và giới hạn cổng do policy. Nếu cùng lỗi chỉ ở process ấy, trong khi client khác dùng cùng SNAT gateway không lỗi, giả thuyết client càng mạnh.

**Hướng xử lý sau khi xác nhận:** giảm số lần tạo connection, dùng keep-alive/pool, backoff, điều chỉnh concurrency và cân nhắc dải ephemeral theo tiêu chuẩn hệ thống. Không tăng range tùy tiện vì có thể đụng reserved/service ports và policy; không giảm TIME_WAIT hoặc bật reuse nguy hiểm mà không đánh giá TCP behavior.

## 13. Tình huống B — Nhiều client chung egress IP bị cạn SNAT

**Bối cảnh giả định:** 100 pod dùng chung public SNAT IP **198.51.100.10** để gọi một payment API **203.0.113.80:443**. Mỗi pod có lượng socket vừa phải, không có EADDRNOTAVAIL, nhưng tất cả xuất hiện TCP SYN retransmission đúng lúc một batch khởi chạy.

~~~text
Tại pod: SYN có được phát, local port khác nhau
Tại gateway inside: thấy các SYN tương ứng
Tại gateway outside: thiếu một phần SYN sau khi dịch
NAT log: allocation failures của egress IP / destination tăng
Conntrack entry count: chưa gần giới hạn toàn cục
~~~

**Nguyên nhân trực tiếp theo bộ bằng chứng giả định:** gateway không cấp được SNAT mapping/port phù hợp cho một phần flow, dù client còn ephemeral ports. **Nguyên nhân gốc cần kiểm tra:** connection churn cao, nhiều pod hợp chung NAT IP, quota theo destination hoặc thay đổi port-block allocation.

**Xử lý có kiểm soát:** giảm connection churn/pool, backoff và concurrency, phân tán egress IP hoặc mở rộng SNAT capacity nếu nhà cung cấp và kiến trúc cho phép; theo dõi allocation failure và success rate. **Tăng ip_local_port_range trong pod không tự làm tăng SNAT ports của gateway.**

## 14. Tình huống C — Conntrack table full nhưng SNAT port còn

**Bối cảnh giả định:** gateway Linux theo dõi nhiều flow TCP và UDP; trong đợt tăng tải, kernel log có trạng thái **nf_conntrack table full** và số entries đạt giới hạn. Đồng thời một số luồng nội bộ **không qua SNAT** cũng lỗi.

**Diễn giải:** đây là bằng chứng về **saturation của conntrack table**, khác với SNAT per-destination port exhaustion. Việc mở rộng địa chỉ SNAT public chưa chắc giúp nếu conntrack max/memory là nút cổ chai.

**Phép đo:** đối chiếu nf_conntrack_count/max, conntrack -S, flow breakdown/timeout, những dịch vụ không NAT bị ảnh hưởng và memory. Chỉ điều chỉnh quota, timeout hay xử lý flow leak khi được phê duyệt; thu log/counter trước để tránh mất bằng chứng.

## 15. Tình huống D — Client có TIME_WAIT cao nhưng lỗi thật ở firewall ACL

**Bối cảnh giả định:** client có 8.000 TCP sockets TIME_WAIT và lệnh ping gateway ổn. HTTPS connect timeout tới một backend mới. NAT gateway vẫn còn port capacity, bên trong thấy SYN, nhưng firewall log ghi **deny TCP/443** theo security policy.

**Kết luận:** số TIME_WAIT cao là một quan sát có thể gây chú ý nhưng **không chứng minh nguyên nhân**. SYN đã được cấp cổng và đến firewall; chính policy drop mới là nguyên nhân trực tiếp theo log và flow cụ thể.

**Xử lý:** đối chiếu rule/policy change, correct source/destination/service match và phê duyệt ACL theo nguyên tắc tối thiểu. Không đổi ephemeral range hoặc tăng SNAT pool khi bằng chứng chỉ ra ACL.

## 16. Tình huống E — Double NAT tại node và gateway

**Bối cảnh giả định:** pod **10.244.2.7** gọi API; node Kubernetes masquerade thành **10.20.2.10**, sau đó egress gateway SNAT thành **198.51.100.10**. Pod báo timeout.

~~~text
Pod:           10.244.2.7:53001 -> 203.0.113.80:443
Node egress:   10.20.2.10:51020 -> 203.0.113.80:443
Central SNAT:  198.51.100.10:42020 -> 203.0.113.80:443
~~~

**Phép kiểm:** xác định nơi conntrack/NAT state được tạo ở node và central gateway, dùng capture/log ở từng ranh giới. Nếu node đã không tạo mapping, central gateway sẽ không thấy SYN; tăng IP SNAT trên central gateway không sửa cạn mapping ở node. Nếu node dịch thành công nhưng central gateway allocation fail, chỉnh ephemeral range trong pod không giải quyết nút cổ chai.

**Lưu ý:** NAT trong Kubernetes phụ thuộc CNI, eBPF, iptables/nftables, host routing và kiến trúc; không mặc định mọi cluster đều có hai lớp NAT như ví dụ.

## 17. Tình huống F — Backend đã nhận SYN nhưng trả lời không về

**Bối cảnh giả định:** client thấy SYN retries và kết luận NAT hết port. Capture cho thấy:

~~~text
Client: gửi SYN 10.20.1.10:51001
Gateway outside: gửi SYN đã SNAT từ 198.51.100.10:42001
Server: nhận SYN, phát SYN-ACK
Gateway outside: không thấy SYN-ACK trở lại
NAT allocation failure counter: không tăng
~~~

**Nhận định:** NAT mapping cho flow này đã được tạo; chưa có bằng chứng cạn SNAT port. Ưu tiên kiểm tra route chiều về, firewall upstream, return path, ECMP, DDoS filter hoặc capture ở đường khác. Nếu SYN-ACK đến outside nhưng không tới inside, kiểm tra NAT state, session policy và HA failover.

## 18. Cạm bẫy khi dùng số liệu tỷ lệ và ngưỡng

| Phát biểu dễ gây hiểu nhầm | Cách ghi chính xác hơn |
| --- | --- |
| “Có 30.000 TIME_WAIT nên client hết 30.000 cổng.” | “Có N TIME_WAIT trên tập source/destination được đo; chưa xác minh local port allocation failure.” |
| “NAT còn 20% nên không thể hết port.” | “Metric tổng thể còn 20%; cần xem quota per-destination, public IP và allocated port blocks.” |
| “Conntrack count cao nghĩa là SNAT hết cổng.” | “Conntrack occupancy cao; cần table-full và SNAT allocation counters riêng.” |
| “SYN timeout nghĩa là hết port máy khách.” | “Client đã gửi SYN; cần kiểm tra nơi SYN/SYN-ACK đi và bị chặn.” |
| “TCP 443 lỗi, UDP 443 chắc cũng cạn.” | “TCP và UDP có state, timeout và pool riêng theo triển khai; đo riêng.” |
| “Thêm một public IP luôn tăng gấp đôi capacity.” | “Tác động phụ thuộc thuật toán phân phối, quota, destination scope và cấu hình pool.” |
| “Đổi timeout là đủ.” | “Phải biết state timeout, connection churn, retry và tác động của session dài trước khi sửa.” |
| “Sửa NAT xong ping được là nghiệm thu.” | “Kiểm tra tỷ lệ kết nối TCP/TLS/HTTP và SNAT allocation failures từ đúng nguồn từng lỗi.” |

**Lưu ý với HTTP/gRPC:** một kết nối HTTP/2 có thể multiplex nhiều request, và gRPC thường giữ kênh lâu. Connection reuse giúp giảm số lượt cấp source port và NAT mapping, nhưng một TCP/TLS connection đơn có thể trở thành điểm nghẽn throughput hoặc stream limits. Cần thiết kế pool/concurrency theo SLO của ứng dụng chứ không chỉ cố giảm mọi kết nối xuống một.

## 19. Can thiệp an toàn và tiêu chí nghiệm thu

| Biện pháp | Khi nào cân nhắc? | Rủi ro/điều cần kiểm tra |
| --- | --- | --- |
| HTTP keep-alive / connection pooling | Connection churn cao, nhiều kết nối ngắn | Idle timeout, backend stream limits, stale connections |
| Retry backoff + jitter + concurrency limit | Retry storm làm tăng mapping rate | Deadline ứng dụng, user-facing latency, fairness |
| Mở rộng local ephemeral range | Đã xác minh source-port pressure tại host | Reserved ports, app bind behavior, chính sách OS, rollback |
| Thêm source IP hoặc thay source address policy | Đã xác minh giới hạn per-source tuple ở client | Routing, firewall policy, DNS/service identity |
| Mở rộng SNAT IP pool / capacity | Gateway allocation failures được chứng minh | Public IP cost, quota, NAT rule/route, allowlist bên đích |
| Phân tán egress theo workload/destination | Một egress IP hoặc destination tập trung | Observability, NAT consistency, deterministic routing |
| Điều chỉnh conntrack max/timeout | Table saturation đã được xác minh | RAM, CPU, state loss, session semantics |
| Rollback thay đổi gần nhất | Change diff và bằng chứng phù hợp | Phê duyệt, ảnh hưởng hệ thống khác, kế hoạch đo lại |

**Không chạy các thao tác như flush conntrack, clear NAT translations, thay sysctl, thay firewall rule hoặc restart gateway** chỉ để xem có hết lỗi không. Chúng thay đổi hiện trạng, ngắt session và làm mất bằng chứng. Với sự cố nghiêm trọng cần mitigation khẩn cấp, giữ snapshot/log/counter tối thiểu, change ID, người phê duyệt và cách rollback.

### Chỉ số đo trước–sau

1. Tỷ lệ connect success/timeout và lỗi EADDRNOTAVAIL/EMFILE của client.
2. Số local sockets theo trạng thái và destination trong cùng khoảng thời gian.
3. NAT allocation failures, active mappings, port-pool usage theo public IP/destination.
4. Conntrack occupancy, table-full logs và drops theo protocol nếu có.
5. Pre/post-NAT SYN và SYN-ACK match rate ở mẫu được cấp phép.
6. DNS resolution, TCP connect, TLS handshake, HTTP/gRPC status và latency của tác vụ thật.
7. Mức tải/concurrency và kết quả từ nhóm nguồn từng lỗi và nhóm đối chứng.

Đo trong **điều kiện tương đương** (cùng nguồn, đích, khung giờ/tải và đường egress). Nếu hết lỗi khi lưu lượng giảm, chưa đủ chứng minh thay đổi cấu hình là nguyên nhân phục hồi.

## 20. Mẫu biên bản điều tra cạn cổng

~~~text
Incident ID, thời điểm và múi giờ:
Triệu chứng người dùng, lỗi app nguyên văn, tỷ lệ thất bại:
Client host/process/pod/namespace, IP nguồn, OS/kernel:
Local ephemeral range, reserved ports, socket counters:
Local error EADDRNOTAVAIL/EADDRINUSE/EMFILE/ETIMEDOUT (nếu có):
FQDN, DNS A/AAAA, remote IP:port và protocol TCP/UDP:
Route/next hop, NAT topology (bao nhiêu lớp), proxy:
Tuple trước NAT tại client/inside, SYN quan sát được:
Tuple sau SNAT, egress public IP, port mapping:
SNAT rule/pool, quota scope, allocated ports/blocks:
SNAT allocation-failure logs/counters, timestamp:
Conntrack count/max, table-full logs và các flow không NAT:
Capture ở client, pre-NAT, post-NAT, server/return path:
Capture fidelity, drops, NAT/flow logs và clock offset:
Biến động connection churn, retry rate, TIME_WAIT, timeouts:
Nhóm lỗi/nhóm tốt, nguồn và destination đối chứng:
Giả thuyết local port, SNAT port, conntrack, ACL, server:
Phép thử bác bỏ mỗi giả thuyết:
Nguyên nhân trực tiếp đã xác minh và bằng chứng:
Nguyên nhân gốc/thay đổi liên quan nếu có:
Mitigation được duyệt, rollback, owner:
TCP/TLS/HTTP/gRPC success và NAT metrics sau sửa:
Biện pháp phòng ngừa và tiêu chí hoàn tất:
~~~

## 21. Bài tự luyện có gợi ý đáp án

### Bài 1 — Hai cổng ở hai ranh giới

Client gửi 10.20.1.10:51001 → 203.0.113.80:443; gateway chuyển thành 198.51.100.10:42001 → 203.0.113.80:443. Cổng nào do client chọn, cổng nào do SNAT chọn?

**Gợi ý:** client chọn 51001; SNAT gateway cấp hoặc giữ mapping với external port 42001. Cần ghép cả tuple chứ không chỉ so số cổng.

### Bài 2 — 28.232 ports có phải 28.232 TCP connections?

Linux ip_local_port_range là 32768–60999. Số giá trị cổng là bao nhiêu và có thể suy tổng TCP connections tối đa bằng số đó không?

**Gợi ý:** 60999 − 32768 + 1 = **28.232** giá trị port. Không suy tổng connections tuyệt đối vì còn source IP, remote tuple, port reuse, bind behavior và reserved ports.

### Bài 3 — EADDRNOTAVAIL

Ứng dụng báo EADDRNOTAVAIL, không có SYN tương ứng, TIME_WAIT cao. Có đủ chứng minh client hết cổng chưa?

**Gợi ý:** chưa hoàn toàn. Đây là ứng viên mạnh cho local allocation nhưng phải kiểm tra IP nguồn có tồn tại, bind explicit, port range và FD limits; cần cùng source/destination/time.

### Bài 4 — Cạn SNAT per-destination

Mười pod vẫn tạo SYN, gateway inside nhận, outside thiếu một phần; allocation failures tăng riêng tới một destination, conntrack chưa đầy. Thay ip_local_port_range trong pod có giải quyết không?

**Gợi ý:** không giải quyết giới hạn external SNAT mapping. Ưu tiên giảm churn và đánh giá SNAT capacity/pool/quota theo destination; so logs, route và capture.

### Bài 5 — Conntrack full hay SNAT ports?

Gateway báo nf_conntrack table full, cả flow nội bộ không SNAT cũng lỗi. Đây là bằng chứng cho cơ chế gì?

**Gợi ý:** conntrack table saturation. Phải xem count/max, drops và memory/timeout; không tự gọi đó là cạn SNAT source port.

### Bài 6 — TIME_WAIT là bằng chứng đủ?

Máy khách có nhiều TIME_WAIT nhưng gateway log ghi firewall deny đúng TCP 443 mới triển khai. Cơ chế trực tiếp hợp lý nhất?

**Gợi ý:** policy deny có log khớp tuple/timestamp là bằng chứng mạnh; TIME_WAIT chỉ là dấu hiệu tương quan, không phải nguyên nhân được xác nhận.

### Bài 7 — Hai lớp NAT

Pod → node SNAT → central SNAT. Node không tạo được mapping, central gateway không thấy SYN. Cần sửa thiết bị nào trước?

**Gợi ý:** kiểm tra node SNAT/conntrack và resource ở lớp trước, vì central chưa nhận luồng. Không tăng public IP của central như biện pháp duy nhất.

### Bài 8 — SNAT thành công, phản hồi mất

Outside NAT đã phát SYN với public IP:port; server phát SYN-ACK nhưng gateway không nhận. Có thể nói cạn SNAT port cho flow này không?

**Gợi ý:** không. Flow đã có mapping và SYN đã ra; cần kiểm tra return path, upstream firewall, route, capture và SYN-ACK đến gateway hay chưa.

### Bài 9 — Connection churn

Workload tạo 400 mapping mới/giây, NAT giữ trung bình 90 giây. Ước tính mapping tồn tại trung bình và giới hạn của phép tính?

**Gợi ý:** 400 × 90 ≈ **36.000 mappings**. Đây là phép ước lượng, không là quota port khả dụng của gateway; cần distribution theo destination, timeout và thuật toán port reuse.

### Bài 10 — Thống kê aggregate che lỗi

Dashboard NAT báo port pool tổng thể còn 20%, nhưng một dịch vụ vẫn timeout do allocation failures tăng tới đúng destination. Có mâu thuẫn không?

**Gợi ý:** không. Scope theo IP public/destination, reserved port blocks hoặc allocation quotas có thể cạn dù tỷ lệ tổng còn. Kiểm tra metric đúng đơn vị và đúng scope.

### Bài 11 — HTTP/2 và gRPC

Ứng dụng mở một TCP connection mới cho mỗi RPC gRPC dù thư viện hỗ trợ HTTP/2 multiplexing. Đây có thể ảnh hưởng NAT thế nào?

**Gợi ý:** tăng tốc độ tạo mapping, TIME_WAIT và TLS handshake; connection/channel pooling và retry backoff có thể giảm churn nếu phù hợp API/stream limits. Không tự sửa mọi pool mà không đo SLO.

### Bài 12 — Phát biểu nguyên nhân đúng mức bằng chứng

Bạn chỉ có TCP timeout ở client và số TIME_WAIT cao. Đồng nghiệp viết “NAT hết port”. Hãy viết lại báo cáo và nêu ba phép đo bổ sung.

**Gợi ý:** ghi “TCP connect timeout và TIME_WAIT tăng trên client; chưa xác định nguồn cạn cổng”. Thu local socket errors/ephemeral range, capture SYN client–pre/post NAT, NAT allocation counters/conntrack status cùng timestamp; thêm đối chứng từ client khác cùng egress.

## Ghi nhớ

**Cạn ephemeral ports là vấn đề cấp phát source port/tuple tại client; cạn SNAT ports là vấn đề cấp external mapping tại gateway.** Cả hai có thể gây lỗi kết nối nhưng khác điểm nghẽn, phạm vi và cách xử lý. Đừng suy từ TIME_WAIT, SYN retries hay conntrack count đơn lẻ. Hãy xác minh **source IP/namespace, port range, lỗi socket, SYN tại client, tuple trước/sau NAT, allocation counters, conntrack table và đường SYN-ACK quay về**. Chỉ kết luận cơ chế và nguyên nhân gốc khi bằng chứng nhiều điểm đồng nhất, rồi kiểm tra lại TCP, TLS, HTTP/gRPC dưới điều kiện tương đương. Các thay đổi NAT, sysctl và firewall đều cần phê duyệt, rollback và bảo vệ chứng cứ.
