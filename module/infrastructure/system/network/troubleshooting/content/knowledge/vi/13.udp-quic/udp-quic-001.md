# Phân biệt không có phản hồi UDP với cổng chắc chắn đã mở hoặc đóng

Một kỹ sư gửi UDP tới máy chủ rồi không nhận được phản hồi. Có người kết luận “cổng đã đóng”; người khác cho rằng “không có gói từ chối, vậy cổng đang mở”. **Cả hai kết luận đều vượt quá bằng chứng.** UDP không có thủ tục bắt tay tương tự TCP SYN → SYN-ACK → ACK, nên một datagram được gửi thành công chỉ chứng minh hệ điều hành đã chấp nhận thao tác gửi, không chứng minh gói tới đích, không chứng minh có chương trình lắng nghe, cũng không chứng minh đích sẽ trả lời.

Bài thuộc chương **UDP và QUIC** của module **NETWORK_TROUBLESHOOTING**. Mục tiêu là rèn quy trình xác định triệu chứng và phạm vi ảnh hưởng, thu thập log/packet capture, kiểm tra IP, routing, UDP, ICMP và khi cần so sánh với TCP, TLS, HTTP. Mọi kết luận về trạng thái cổng cần gắn với **đúng giao thức, địa chỉ, cổng, payload, thời điểm và điểm quan sát**, tránh thay đổi firewall hoặc ứng dụng theo phỏng đoán.

Các địa chỉ `192.0.2.53`, `198.51.100.20`, `203.0.113.10` và tên miền `.test` là **địa chỉ/tên dùng cho tài liệu minh họa**. Lệnh chỉ có ý nghĩa thực nghiệm khi được thay bằng địa chỉ của môi trường lab hoặc hệ thống mà bạn có quyền kiểm tra. Output trong bài được dựng để học, không phải đo thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **không có UDP response** không tương đương với “port open” hay “port closed”.
2. Phân biệt phản hồi hợp lệ của ứng dụng UDP, **ICMP Destination Unreachable: Port Unreachable**, các ICMP unreachable khác và timeout.
3. Biết sự khác biệt giữa **UDP socket được bind** trên host, **port reachable trên đường mạng**, và **dịch vụ ứng dụng thực sự đáp ứng**.
4. Chọn phép thử có payload hợp lệ cho DNS/QUIC thay vì gửi byte ngẫu nhiên rồi suy tình trạng cổng.
5. Dùng `dig`, `tcpdump`, Wireshark, `ss`, `Get-NetUDPEndpoint` và phép thử QUIC phù hợp để thu bằng chứng từ nhiều chặng.
6. Đọc đúng các trạng thái như `open|filtered` của công cụ dò UDP, giới hạn của TCP port test và sự khác biệt giữa QUIC/UDP 443 với HTTPS/TCP 443.
7. Viết kết luận có độ chắc chắn và kế hoạch xác minh nguyên nhân bằng đối chứng, log và capture trước khi can thiệp.

## 2. UDP không có bắt tay xác nhận cổng như TCP

### 2.1. Một datagram UDP đi từ đâu đến đâu?

UDP là giao thức vận chuyển **không kết nối** theo nghĩa nó không dùng bắt tay TCP để tạo phiên giữa hai endpoint. Header UDP có source port, destination port, length và checksum; dữ liệu ứng dụng nằm trong payload. Khi ứng dụng gửi datagram, hệ điều hành có thể đưa nó qua routing, firewall, NAT và thiết bị mạng tới đích.

```text
Client 10.10.20.25:53001                  Server 198.51.100.20:4444
          |                                          |
          | UDP: source=53001, dest=4444, payload   |
          |----------------------------------------->|
          |                                          |
          |                   Có thể trả UDP response|
          |<-----------------------------------------|
          |                                          |
   Hoặc không có phản hồi vì nhiều nguyên nhân
```

Một ứng dụng có thể **chủ động không trả lời** payload không hợp lệ, gói không xác thực, request không đúng format hoặc datagram đã bị bỏ. Cổng vẫn có thể có listener. Ngược lại, một chương trình có thể nhận UDP nhưng lỗi xử lý, khiến client timeout dù đường vận chuyển tới cổng đã thông.

**Gửi UDP không trả về lỗi lập tức** từ API `sendto` hoặc `UdpClient.Send` chỉ xác nhận việc gửi được OS chấp nhận ở thời điểm đó; đây không phải xác nhận giao nhận end-to-end. Một số OS báo lỗi bất đồng bộ từ ICMP ở thao tác socket sau, hoặc không báo lỗi cho ứng dụng tùy socket và nền tảng.

### 2.2. So với TCP, thế nào là tín hiệu mạnh?

| Loại phép thử | Khi có phản hồi | Khi không có phản hồi |
|---|---|---|
| TCP SYN tới cổng đã mở và được cho phép | Thường nhận SYN-ACK; có bằng chứng endpoint/middlebox trả lời cho bắt tay TCP | SYN có thể bị drop hoặc SYN-ACK mất; timeout chưa chứng minh port đóng |
| TCP SYN tới cổng không nghe và được phản hồi | Thường nhận RST phù hợp | Không có RST không chứng minh port đang mở |
| UDP query có định dạng hợp lệ | Có thể nhận **UDP response của giao thức**, chứng minh ứng dụng/endpoint đã xử lý đủ để đáp | Không đủ phân loại port; có thể im lặng theo giao thức hoặc policy |
| UDP tới cổng không có listener | Một host có thể gửi **ICMP Port Unreachable** | ICMP có thể bị chặn/rate-limit; im lặng không chứng minh port mở |
| QUIC Initial hợp lệ tới endpoint QUIC | Có thể nhận QUIC Initial/Retry/Version Negotiation theo tình huống | Không phản hồi có rất nhiều nguyên nhân, cả hợp lệ lẫn lỗi |

Khi chẩn đoán, điều cần biết trước tiên không phải “cổng mở hay đóng?”, mà là **loại probe có phù hợp với giao thức máy đích mong đợi không, và phản hồi nào thực sự được nhìn thấy ở đâu?**

### 2.3. “Cổng UDP mở” có ít nhất ba nghĩa

- **Mở tại socket:** hệ điều hành có UDP endpoint bind vào local IP/port, chẳng hạn chương trình trên server đang listen/bind `0.0.0.0:5353`. Đây là bằng chứng tại server, không chứng minh client từ mạng khác tới được.
- **Có đường mạng tới port:** packet client tới được đúng interface/server và không bị policy/route drop. Bằng chứng này có thể thu bằng capture trên server, song chưa chứng minh app đã nhận hoặc đáp.
- **Ứng dụng hoạt động:** payload hợp lệ tới đúng endpoint, app xử lý và trả kết quả theo hợp đồng, client nhận được kết quả. Đây là mức sát mục tiêu người dùng nhất.

Các thuật ngữ `open`, `closed`, `filtered` từ công cụ dò cổng có **nghĩa quan sát theo loại probe**, không phải ảnh chụp tuyệt đối trạng thái trong mọi mạng và mọi thời điểm. Firewall có thể trả ICMP unreachable khi chặn một cổng thật sự có listener; NAT/proxy có thể trả lời thay endpoint.

## 3. Các loại phản hồi và ý nghĩa chẩn đoán

### 3.1. UDP response hợp lệ

Đối với giao thức có cơ chế hỏi/đáp, một phản hồi UDP hợp lệ có mã giao dịch hoặc định danh khớp, từ nguồn mong đợi và đúng nội dung protocol là bằng chứng tốt rằng **đường đi-về và một thành phần xử lý ứng dụng** đã hoạt động lúc thử.

Ví dụ: máy khách hỏi một resolver DNS qua UDP/53 và nhận DNS response có transaction ID/question phù hợp. Nhưng phản hồi đó vẫn có thể được trả bởi **DNS cache/forwarder**, không chứng minh các authoritative server phía sau đều tốt. Một DNS response `SERVFAIL` chứng minh resolver đã đáp qua UDP, song quá trình phân giải vẫn lỗi ở tầng DNS.

Một ứng dụng UDP có thể cố ý im lặng trước payload sai định dạng; vì vậy **gửi chữ `hello` tới UDP/53 rồi không thấy reply** không phải phép thử hợp lệ để phân loại DNS service.

### 3.2. ICMP Port Unreachable: tín hiệu có điều kiện về cổng

Khi một datagram UDP tới host mà không có socket phù hợp nhận ở port đích, host thường có thể phát ICMP lỗi:

- **IPv4:** ICMP Destination Unreachable (**Type 3, Code 3** – Port Unreachable).
- **IPv6:** ICMPv6 Destination Unreachable (**Type 1, Code 4** – Port Unreachable).

```text
Client                          Máy đích
  | UDP dst 4444 ----------------> |
  |                                | Không có UDP listener phù hợp
  | <--------- ICMP Port Unreachable
```

Đây là **bằng chứng mạnh hơn timeout** cho tình trạng không có endpoint nhận được datagram tại điều kiện đo, nếu ICMP được tạo bởi **host đích thật** và có phần header gốc khớp với probe.

Tuy nhiên cần thận trọng:

- **Firewall/router** cũng có thể trả ICMP unreachable hoặc policy reject, nên IP nguồn/phần gói gốc và vị trí capture phải được xác minh.
- Có thể có listener bind vào một IP/interface khác, trong VRF/namespace/container khác, hoặc ACL chỉ cho một tập nguồn.
- Trạng thái có thể thay đổi sau thời điểm đo.
- ICMP phản hồi bị NAT sửa địa chỉ, bị giới hạn tốc độ, bị lọc hoặc được tạo bởi middlebox.

Nên nói: **“Nhận ICMP Port Unreachable khớp với probe tại thời điểm X; cần xác định thiết bị phát và chính sách để kết luận listener/port ở đích.”** Đừng nói “UDP cổng 4444 đóng vĩnh viễn” chỉ từ một gói.

### 3.3. ICMP unreachable khác không có nghĩa “port closed”

| Phản hồi | Ý nghĩa gợi ý | Không được đồng nhất với |
|---|---|---|
| IPv4 Type 3 Code 3 / IPv6 Type 1 Code 4 | Port unreachable | Mọi UDP port bị đóng từ tất cả nguồn |
| Network/Host Unreachable | Đường mạng hoặc host không tới được theo thiết bị trả lỗi | UDP ứng dụng không có listener |
| Administratively Prohibited | Chính sách đang cấm một luồng theo cách một thiết bị báo | Port vật lý hoặc UDP socket chắc chắn đóng |
| IPv4 Fragmentation Needed / IPv6 Packet Too Big | PMTU/đường không mang được packet kích thước đó | Cổng UDP không mở |
| TTL Exceeded / Hop Limit Exceeded | Gói hết giới hạn hop trên đường | Port đích đã đóng |
| Không có ICMP hoặc UDP reply | Không nhìn thấy phản hồi phù hợp trong thời gian chờ | Bằng chứng chắc chắn rằng port mở hoặc đóng |

ICMP có thể bị rate limit ở host/router, bị policy chặn hoặc không gửi trong một số hoàn cảnh. Với UDP broadcast, multicast hay gói không hợp lệ, hành vi trả ICMP có thể khác unicast thông thường. Bởi vậy **im lặng là một kết quả không phân loại được nếu không có bằng chứng khác**.

## 4. “Không có phản hồi” có thể đến từ những đâu?

Một phép thử UDP có tối thiểu hai chiều cần kiểm:

```text
Client --> NIC --> switch/VLAN --> gateway --> firewall/NAT
          --> mạng --> server UDP socket / application
          <-- server reply / ICMP error
          <-- đường về, NAT state, firewall policy
Client <--
```

Các giả thuyết có thể cùng tạo timeout:

1. Client không gửi datagram do route/interface/permission hoặc công cụ thử sai.
2. Datagram gửi tới sai IP, sai UDP port, sai mạng IPv4/IPv6, sai proxy/VPN path.
3. Firewall chặn **chiều đi** mà không tạo ICMP.
4. Đường đi đến server bị lỗi, route/ECMP chỉ lỗi với một số tuple.
5. Server nhận packet nhưng **không có listener**, trong khi ICMP Port Unreachable bị lọc hoặc rate limit.
6. Server có listener nhưng **ứng dụng cố ý không phản hồi** payload không hợp lệ hoặc không có quyền.
7. Server trả response nhưng đường **chiều về** hỏng, NAT timeout, policy stateful hoặc route bất đối xứng.
8. Datagram lớn bị phân mảnh rồi thiếu fragment; response không thể tái lắp.
9. Ứng dụng xử lý quá chậm, đang quá tải, queue/drop ở NIC/socket/kernel.
10. Capture/công cụ lấy sai interface, lọc nhầm tuple sau NAT hoặc chỉ thu một chiều, nên **có phản hồi nhưng không nhìn thấy**.

Vì vậy, từ `no response` cần chuyển sang câu hỏi **“Gói có tới đâu, thiết bị nào đã nhận/không chuyển, ứng dụng đã làm gì, và có phản hồi trên đường về không?”**.

## 5. Khái niệm cần chuẩn hóa trước khi đo

### 5.1. Xác định flow bằng 5-tuple và payload

| Trường | Ví dụ UDP DNS | Vì sao cần |
|---|---|---|
| IP nguồn | `10.10.20.25` | ACL/NAT/policy theo mạng nguồn |
| Port nguồn | `53001` | NAT mapping, đối chiếu response |
| IP đích | `192.0.2.53` | Phải là resolver đích thực |
| Port đích | `53/UDP` | `53/TCP` là dịch vụ transport khác |
| Protocol | UDP (IP protocol 17) | Tránh nhầm TCP/53 hoặc TCP/443 |
| Payload/transaction ID | DNS query ID và QNAME/QTYPE | Server có thể chỉ đáp yêu cầu hợp lệ |
| Thời gian | ISO 8601 kèm múi giờ | Ghép capture và firewall log |

Với QUIC, cần ghi **UDP 5-tuple**, QUIC version, **Destination Connection ID / Source Connection ID** (khi đọc được) và loại packet. QUIC hỗ trợ connection ID để quản lý connection, nhất là khi địa chỉ/port thay đổi; việc đổi 5-tuple **không nhất thiết** tạo connection QUIC mới. Ngược lại, thiết bị mạng/Firewall có thể chỉ nhìn UDP 5-tuple và timeout state theo cổng.

### 5.2. Các đối chứng có ý nghĩa

- **Cùng client, cùng server, UDP probe khác payload:** Một payload đúng giao thức có thể nhận response, payload ngẫu nhiên thì bị bỏ.
- **Cùng payload hợp lệ, khác client/VLAN/VPN:** Giúp tìm policy hoặc đường đi khác nhau.
- **Cùng client, UDP và TCP của cùng dịch vụ khi có hỗ trợ:** Ví dụ DNS dùng cả UDP/53 và TCP/53; thành công TCP không chứng minh UDP tốt.
- **Cùng UDP IP/port nhưng thời điểm khác:** Phân biệt lỗi tức thời với lỗi lặp lại, với điều kiện server/policy không đổi.
- **IPv4 so với IPv6:** Listener và firewall policy có thể khác.
- **QUIC HTTP/3 so với HTTP/2 qua TCP:** Có ích để tách luồng UDP/443 và TCP/443 nhưng hai mode có thể đi qua endpoint/LB hoặc policy ứng dụng khác nhau.

Không lấy một mẫu một gói làm tỷ lệ packet loss dài hạn. Nếu phép đo làm phát sinh nhiều request, cần giới hạn lưu lượng và dùng hệ thống/đích được phép.

## 6. Công cụ Linux: xác minh địa chỉ nguồn, route và UDP socket

### 6.1. Route và trạng thái NIC trước khi thử

```bash
# Xem IP/interface đang hoạt động
ip -br addr

# Đường và IP nguồn dự kiến tới IP đích giả lập
ip route get 192.0.2.53

# Với IPv6 (nếu có đường IPv6 trong lab)
ip -6 route
ip -6 neigh
```

`ip route get` cho biết **lựa chọn route dự kiến** trong ngữ cảnh đang dùng, không chứng minh gói đã đến resolver hay ứng dụng. Linux có thể dùng VRF, policy routing, network namespace, container hoặc VPN, khiến đường đi của app khác máy host. Nếu ứng dụng chạy trong container, cần kiểm **đúng network namespace** và IP nguồn thật tại nơi packet ra khỏi node.

### 6.2. Xem listener UDP trên server Linux

```bash
# Các UDP socket được bind, chỉ đọc
ss -lun

# Nếu có quyền xem process sử dụng port
ss -lunp

# Ví dụ chỉ các socket địa phương dùng port 4444
ss -lun 'sport = :4444'
```

UDP socket `UNCONN` trong output `ss` **không có nghĩa cổng “chưa mở”**: UDP thường không có trạng thái ESTABLISHED theo cách TCP truyền thống, và `UNCONN` là trạng thái socket không kết nối tới một peer cụ thể.

Đọc **local address**: socket bind `127.0.0.1:4444` không đương nhiên nhận datagram gửi tới IP Ethernet của server. Bind `0.0.0.0:4444` có thể lắng nghe trên các IPv4 interface của namespace đó nhưng còn firewall, policy, cấu hình socket và xử lý ứng dụng. IPv6 socket `[::]:4444` có thể có hành vi dual-stack hoặc IPv6-only tùy OS/cấu hình.

**Socket hiển thị trong `ss` là bằng chứng host-level**, không chứng minh client ở VLAN khác được phép đi tới đó. Ngược lại, không thấy socket trong host namespace không chứng minh container/NAT/sidecar không có UDP endpoint ở namespace khác.

## 7. Thử UDP bằng dữ liệu hợp lệ: DNS là ví dụ dễ kiểm chứng

DNS classic có chuẩn hỏi/đáp rõ ràng, hữu ích làm ví dụ chẩn đoán UDP. Trong phòng lab có resolver `192.0.2.53` và zone `lab.test` được cấu hình:

```bash
# Hỏi DNS qua UDP/53: dig thường dùng UDP theo mặc định
dig @192.0.2.53 app.lab.test A +time=2 +tries=1 +comments +stats

# Cùng resolver, cùng QNAME/QTYPE, buộc đi TCP để đối chiếu
dig +tcp @192.0.2.53 app.lab.test A +time=2 +tries=1 +comments +stats

# Kiểm phản hồi lớn/EDNS nếu có DNSSEC trong lab
dig @192.0.2.53 signed.lab.test DNSKEY +dnssec +bufsize=1232
```

### 7.1. Ba kết quả phải tách riêng

| Kết quả UDP DNS | Đọc đúng | Bước tiếp |
|---|---|---|
| Nhận `NOERROR` và đáp án hợp lệ | Đường UDP đi-về tới responder hoạt động trong lần thử, DNS đã trả answer | Kiểm nội dung answer và ứng dụng dùng cùng resolver |
| Nhận `SERVFAIL` / `REFUSED` / `NXDOMAIN` | **Có DNS reply** dù xử lý/tên/policy có thể lỗi | Xem DNS RCODE/view/DNSSEC/upstream, không gọi là UDP timeout |
| `connection timed out; no servers could be reached` | Không nhận answer hợp lệ trong thời hạn của công cụ | Capture query/response, ICMP, route, ACL, resolver, return path |

Một UDP DNS reply không nói “mọi UDP port đều mở” và không nói “TCP/53 cũng mở”. `dig +tcp` có thể thành công khi UDP/53 bị chặn, và ngược lại UDP có thể trả lời trong khi TCP/53 không được cấp quyền.

### 7.2. Không nhầm DNS truncated với UDP port đóng

Với phản hồi lớn, DNS server có thể gửi UDP response có cờ **TC=1** (truncated), khiến client thử lại qua **TCP/53**. Đây là phản hồi UDP hợp lệ thể hiện giới hạn độ dài thông điệp DNS; **không phải UDP port closed**. Một số phiên bản `dig` tự retry TCP và cuối cùng in câu trả lời TCP; capture giúp nhận ra chuyển giao thức.

Nếu UDP response bị phân mảnh IP và thiếu một fragment, client có thể **timeout mà không nhận được TC=1**. Để phân biệt, xem capture ở server egress và client ingress, kích thước datagram, EDNS(0), PMTU, ICMP cần thiết và TCP fallback. Không tăng EDNS buffer tùy tiện như một cách “mở cổng UDP”.

## 8. Vì sao gửi UDP tùy ý bằng netcat dễ gây hiểu sai?

Một số triển khai `nc`/`netcat` có chế độ `-u`:

```bash
# Chỉ dùng trong lab có endpoint UDP echo/dịch vụ tự dựng được phép kiểm
# Tham số cụ thể của nc khác nhau giữa OpenBSD, GNU, BusyBox, Ncat...
printf 'test\n' | nc -u -w 2 198.51.100.20 4444
```

**Không nhận chữ “test” trả lại không nói cổng mở hay đóng**. Server có thể không phải echo server hoặc bỏ payload không phù hợp. Việc `nc -u` thoát với exit code 0, hoặc `-z -u` báo thành công, **không nhất thiết** nghĩa có chương trình đang lắng nghe: nhiều bản netcat không thể xác nhận UDP connectivity bằng một phép thử không có response.

Muốn kiểm UDP ứng dụng có hợp đồng request/reply rõ ràng, hãy dùng **client đúng giao thức** (DNS client với DNS, QUIC/HTTP3 client với QUIC), lấy phản hồi ứng dụng cùng packet capture tại client/server. Chỉ dùng UDP echo tự dựng trong lab khi endpoint phản hồi payload theo thiết kế và được phép chạy.

### 8.1. Dò UDP port trả `open|filtered` có nghĩa gì?

Một số công cụ quét, ví dụ Nmap khi dùng UDP scan, hiển thị các trạng thái như `open`, `closed`, `filtered` và **`open|filtered`**. Trường `open|filtered` biểu thị **công cụ không phân biệt được cổng có ứng dụng mở nhưng im lặng với cổng/gói bị thiết bị lọc bỏ**, dựa trên kết quả probe và ICMP nhận được.

Đây **không** phải nhãn chứng minh “cổng mở một nửa”, cũng không phải xác suất 50%. Một UDP response hợp lệ có thể giúp phân loại mạnh hơn; ICMP Port Unreachable khớp probe có thể dẫn tới trạng thái `closed` theo phương pháp quét. Firewall và ICMP rate limit vẫn ảnh hưởng kết luận.

Ví dụ cú pháp trong **lab đã được cấp quyền**, không dùng để quét hệ thống ngoài phạm vi:

```bash
# Chỉ đúng một host và một UDP port trong phòng lab có quyền kiểm tra
nmap -sU -Pn -p 4444 198.51.100.20
```

`-Pn` bỏ bước khám phá host trước khi scan, **không** cải thiện độ chắc chắn về trạng thái UDP port. Nếu chưa có quyền quét, ưu tiên log, socket/capture của endpoint và phép thử nghiệp vụ được cho phép; không tự động dò cả dải port/IP.

## 9. Thu packet capture: bằng chứng quan trọng hơn exit code

### 9.1. Trên client Linux

```bash
# Lưu gói UDP đến/từ đúng endpoint và ICMP liên quan;
# phải chọn đúng interface và có quyền bắt gói
sudo tcpdump -ni eth0 -tttt \
  '(host 198.51.100.20 and udp port 4444) or icmp or icmp6'

# DNS truyền thống: UDP/53, TCP/53 và ICMP
sudo tcpdump -ni eth0 -tttt \
  '(host 192.0.2.53 and (udp port 53 or tcp port 53)) or icmp or icmp6'
```

`tcpdump` cho biết packet **quan sát được tại vị trí capture**, không bảo đảm thực sự ra khỏi NIC khi TX offload hoặc tới NIC khi RX offload. Sai interface, VLAN/tunnel, namespace, SPAN direction hoặc filter có thể làm vắng gói trong capture dù packet đã đi theo đường khác. Khi nghi IP fragmentation, bộ lọc `udp port X` có thể bỏ **fragment không đầu tiên** vì fragment đó không chứa UDP header; cần capture ở IP layer rộng hơn theo địa chỉ/giao thức và phân tích fragment tại hai đầu.

### 9.2. Wireshark display filter gợi ý

```text
udp
udp.port == 4444
ip.addr == 198.51.100.20 && udp.port == 4444
icmp.type == 3 && icmp.code == 3
icmpv6.type == 1 && icmpv6.code == 4
quic
udp.port == 443
```

Công cụ thường giải mã ICMP và hiển thị **header gói UDP gốc được trích lại trong ICMP error**, rất quan trọng để ghép Port Unreachable với đúng datagram. Với ICMPv6 và IPv4, đọc đúng type/code theo phiên bản IP. Trên thực tế filter/version có thể khác; cần mở trực tiếp packet details nếu display filter không cho kết quả.

### 9.3. Quan sát cùng flow ở nhiều điểm

```text
Client                  Firewall/NAT                  UDP Server
  | UDP query ---------------->|                          |
  |                            |---- UDP query ---------->|
  |                            |<--- UDP response --------|
  | <--- UDP response ---------|                          |
```

Để kết luận nơi lỗi, so lần lượt:

1. Client egress có phát UDP datagram đúng tuple/payload không?
2. Firewall ingress có nhận gói và áp rule gì?
3. Firewall egress có chuyển packet (sau NAT) tới server không?
4. Server ingress có nhận và application/socket có xử lý không?
5. Server egress có trả UDP/ICMP không?
6. Gói phản hồi có qua đường về, NAT state và đến client không?

Một capture client thấy **không phản hồi** có thể do câu trả lời bị mất sau server. Nếu capture server thấy request đến mà không có reply, kiểm **protocol semantics, app log, socket receive queue, ACL host và resource** trước khi thay router. Nếu server đã phát response, tìm nó ở các điểm trung gian trên chiều về.

**Đồng bộ timestamp** trên client/server/firewall; khi NAT thay tuple, dùng session ID, translation logs, giao thức và thời điểm để ghép thay vì lọc một source port ở mọi điểm.


## 10. Windows: xem UDP endpoint và tránh dùng nhầm phép thử TCP

### 10.1. UDP endpoint được bind không có nghĩa đường mạng thông

Trên server Windows (PowerShell), sử dụng các lệnh quan sát:

```powershell
# UDP socket và process ID ở máy hiện tại
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Kiểm cổng ví dụ 4444 trên chính máy server
Get-NetUDPEndpoint -LocalPort 4444

Get-NetIPConfiguration
Get-NetRoute
```

`Get-NetUDPEndpoint` cho thấy socket được OS ghi nhận, nhưng chưa chứng minh gói từ mạng khác tới được hoặc ứng dụng sẽ trả lời payload tùy ý. Xem local address, firewall profile, process, container/VM và giao thức thực. Không tìm thấy endpoint ở host namespace không loại trừ endpoint trong lớp ảo hóa hay proxy riêng.

### 10.2. Test-NetConnection -Port kiểm TCP, không kiểm UDP

```powershell
# TCP/443, không phải UDP/443
Test-NetConnection -ComputerName 198.51.100.20 -Port 443

# TCP/53, không phải phép thử UDP DNS
Test-NetConnection -ComputerName 192.0.2.53 -Port 53

# Kiểm DNS thực qua resolver được chọn
Resolve-DnsName -Name app.lab.test -Type A -Server 192.0.2.53

# Đối chứng truy vấn DNS qua TCP nếu cmdlet hỗ trợ
Resolve-DnsName -Name app.lab.test -Type A -Server 192.0.2.53 -TcpOnly
```

`TcpTestSucceeded=True` chỉ cho biết phép thử bắt tay TCP tới endpoint trên cổng đó thành công, **không có ý nghĩa xác nhận UDP trên cùng số cổng**. HTTP/3 dùng QUIC/UDP 443 khác HTTP/2/TCP 443. Nếu TCP tốt và UDP timeout, chưa đủ nói firewall chặn UDP: server có thể không hỗ trợ QUIC hoặc payload thử sai.

Wireshark/Npcap, Packet Monitor (`pktmon`) hoặc `netsh trace` có thể dùng để thu UDP/ICMP trên Windows nếu được cấp quyền. Một số thao tác tạo file trace chứa thông tin riêng tư và cần quyền quản trị. Chọn đúng NIC/VPN interface, giới hạn thời gian/dung lượng, giữ timestamp rồi đối chiếu firewall/server.

## 11. QUIC là giao thức UDP có bắt tay riêng, không phải UDP echo

### 11.1. QUIC và HTTP/3 hoạt động ở tầng nào?

**QUIC** là giao thức transport qua UDP có thiết lập kết nối, mã hóa tích hợp với **TLS 1.3**, stream multiplexing và cơ chế phát hiện/phục hồi packet loss. **HTTP/3** chạy trên QUIC; HTTP/1.1 và HTTP/2 thường chạy qua TCP/TLS. QUIC không có ba gói `SYN, SYN-ACK, ACK` kiểu TCP.

```text
HTTPS qua HTTP/2                  HTTPS qua HTTP/3
  TCP handshake                     UDP datagrams
        |                                 |
  TLS handshake                   QUIC Initial/Handshake
        |                         (TLS 1.3 tích hợp)
    HTTP/2                              |
                                      HTTP/3
```

Cùng hostname có thể cho TCP/443 và UDP/443, nhưng hai transport có thể được phục vụ bởi listener, proxy, LB hoặc firewall policy khác nhau. Trình duyệt có thể sử dụng **Alt-Svc** hoặc bản ghi **HTTPS/SVCB** để khám phá HTTP/3 và có thể fallback HTTP/2/TCP. Do đó trang web tải được không chứng minh HTTP/3 đã hoạt động.

### 11.2. QUIC Initial không phải một payload UDP ngẫu nhiên

```text
QUIC Client                              QUIC Server
    |                                         |
    | UDP: QUIC Initial (TLS ClientHello) --> |
    |                                         |
    | <-- QUIC Initial/Handshake, hoặc Retry  |
    |                                         |
    | --> QUIC Handshake/ACK ...              |
    | <======== 1-RTT / HTTP/3 =============> |
```

Luồng thực tế có thể gộp nhiều QUIC packets vào cùng một UDP datagram, gửi thêm các flight hoặc dùng Retry/Version Negotiation. Một listener QUIC có thể **bỏ gói không hợp lệ** vì không có QUIC Initial đúng format, version, token hoặc context, nên không trả lời chữ `hello` gửi vào UDP/443.

Trong **QUIC v1**, UDP datagram mang **client Initial** phải có **UDP payload ít nhất 1200 byte** (khi cần dùng padding). Đây không phải IP MTU hay Ethernet frame size; cũng không phải mọi UDP datagram QUIC đều dài 1200 byte. Một mạng VPN xử lý gói UDP lớn kém có thể làm QUIC Initial thất bại dù DNS A nhỏ qua UDP/53 hoạt động.

### 11.3. Các phản hồi QUIC có ý nghĩa đến đâu?

| Phản hồi | Điều có thể nói | Điều chưa thể nói |
|---|---|---|
| QUIC Initial/Handshake từ endpoint | Có thành phần xử lý QUIC và đang trao đổi một phần handshake | HTTP/3 nghiệp vụ chắc chắn thành công |
| **Retry** | Endpoint đang yêu cầu client cung cấp token/xác thực địa chỉ trước bước tiếp | TLS/QUIC connection đã hoàn thành |
| **Version Negotiation** | Thành phần phản hồi về phiên bản không tương thích với gói đến | Server đã chấp nhận một phiên QUIC hợp lệ |
| QUIC CONNECTION_CLOSE (đọc được) | Có kết thúc connection với mã lý do transport/app | Nguyên nhân vật lý/firewall chắc chắn |
| ICMP Port Unreachable khớp UDP/443 | Thiết bị phát ICMP từ chối/không có listener phù hợp trong điều kiện đo | Tất cả client đều không thể dùng QUIC |
| Không có bất cứ phản hồi nào | Client không nhận response phù hợp trước timeout | Cổng chắc chắn mở hoặc chắc chắn đóng |

QUIC hỗ trợ **stateless reset** trong một số tình huống connection không còn trạng thái; packet có thể khó phân biệt nếu không có reset token phù hợp. Không gán nhãn stateless reset chỉ từ một UDP packet có dữ liệu trông ngẫu nhiên.

### 11.4. Anti-amplification, token và connection migration

Trước khi xác thực địa chỉ, QUIC giới hạn số byte server có thể gửi, về cơ bản không quá **ba lần số byte đã nhận từ địa chỉ chưa xác thực** theo cơ chế anti-amplification. Nếu server chưa đủ dữ liệu/không xác thực được client, nó có thể tạm thời **không phát thêm packet** dù socket QUIC tồn tại. Retry, rate limiting và policy anti-DDoS cũng ảnh hưởng phản hồi.

QUIC có **connection ID** để hỗ trợ quản lý kết nối khi IP/cổng nguồn thay đổi, như NAT rebinding hoặc roaming Wi-Fi. Một QUIC connection có thể tiếp tục qua 5-tuple mới; chỉ lọc một UDP source port cố định có thể làm capture tưởng traffic đã biến mất. Kiểm connection ID, path validation và log client/server thay vì mặc định đổi source port là một connection mới.

Phần lớn thông tin QUIC sau handshake được mã hóa; capture thường thấy IP/UDP tuple, QUIC long-header fields khi có và kích thước/thời điểm packet. Một số Initial của QUIC v1 có thể giải mã bằng khóa suy ra theo đặc tả, nhưng **không mặc định xem được toàn bộ HTTP/3/TLS nội dung**. Dùng QUIC endpoint logs hoặc qlog (nếu hỗ trợ) để phân biệt packet loss, TLS alert và lỗi ứng dụng.

## 12. Kiểm HTTP/3 bằng client thực, tránh fallback làm sai kết luận

### 12.1. curl hỗ trợ HTTP/3 tùy bản build

```bash
# Kiểm feature/protocol của curl hiện có
curl -V

# Chỉ dùng trên endpoint lab có HTTP/3 và curl hỗ trợ
curl --http3-only -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health

# Đối chứng với HTTP/2/TCP nếu server và curl hỗ trợ
curl --http2 -v --connect-timeout 5 --max-time 15 \
  https://app.lab.test/health
```

`--http3-only` yêu cầu dùng HTTP/3 thay vì âm thầm fallback HTTP/2; nếu curl bản hiện tại không hỗ trợ tùy chọn/HTTP3, phải ghi là **công cụ không đáp ứng yêu cầu**, không coi lỗi công cụ là UDP timeout. Với `--http3` không có `-only`, một số phiên bản có thể fallback TCP; luôn kiểm output protocol đã negotiated.

Khi dùng HTTPS hostname, kiểm IP đích thực, SNI, proxy, VPN và các cơ chế chọn IPv4/IPv6. TCP và UDP/443 có thể tới backend khác trong một hệ thống LB; thử cả hai vẫn là **đối chứng transport**, không nhất thiết hai yêu cầu qua cùng host backend.

### 12.2. Tách lỗi UDP path và lỗi trong QUIC handshake

| Quan sát có bằng chứng | Hướng kiểm tra tiếp |
|---|---|
| Client phát Initial, server không nhận | Route/ACL/NAT, MTU/VPN, capture interface và chiều đi |
| Server nhận Initial nhưng không trả lời | Payload/version/token, rate limiting, QUIC config, server logs |
| Server phát Retry/Initial, client không nhận | Đường về, stateful firewall, NAT mapping, asymmetric route |
| Hai phía trao đổi QUIC nhưng handshake không xong | TLS/QUIC version, transport parameters, ALPN, certificate và QUIC logs |
| QUIC hoàn tất, HTTP/3 trả 403/503 | Auth, WAF, reverse proxy/backend hoặc nghiệp vụ |
| HTTP/2/TCP tốt, HTTP/3/UDP timeout | Chính sách/đường UDP hoặc QUIC endpoint; không kết luận firewall khi chưa có log |
| HTTP/3 tốt, TCP/443 timeout | TCP listener/firewall/routing có thể khác; không quy UDP port lỗi |

Các thử nghiệm nên ở cùng cửa sổ thời gian, cùng IP đích khi có thể. Tránh tắt QUIC trên toàn tổ chức hoặc mở UDP/443 tự động trước khi có bằng chứng và quyền thay đổi.

## 13. Gói UDP lớn, MTU và QUIC trên VPN

Một đường mạng có thể truyền gói DNS UDP nhỏ, nhưng làm mất UDP datagram lớn do **PMTU, IP fragmentation, VPN tunnel overhead hoặc firewall xử lý fragment**. Trên IPv4, gói có thể được phân mảnh trong điều kiện cho phép; IPv6 router trung gian không phân mảnh, phụ thuộc ICMPv6 Packet Too Big và PMTUD.

**Cách xác minh có kiểm soát:**

1. Chốt nguồn, endpoint, protocol/version và UDP datagram size được quan sát.
2. So capture ở client VPN egress, VPN gateway và server ingress; có fragment, ICMP Packet Too Big hoặc fragmentation-needed không?
3. Kiểm đường về và NAT/session state trước khi quy lỗi MTU.
4. So với cùng endpoint ngoài VPN, cùng công cụ QUIC và thời điểm gần nhau.
5. Kiểm tài liệu thiết kế MTU/PMTU, tunnel và phép xử lý ICMP của hệ thống; chỉ đề xuất thay đổi có phê duyệt.

**Không kết luận “VPN MTU chắc chắn sai” chỉ từ DNS UDP/53 nhỏ thành công và QUIC UDP/443 không phản hồi.** Port, endpoint và chính sách khác nhau có thể giải thích tình huống. Nếu TCP/443 tốt, đó cũng chưa chứng minh mọi gói UDP có kích thước lớn sẽ truyền được.


## 14. Tình huống thực hành A: UDP không đáp vì payload sai

**Bối cảnh giả lập:** Server `198.51.100.20` chạy một dịch vụ UDP tự dựng trên port `4444`. Client gửi chuỗi `hello` qua netcat rồi thấy timeout, lập tức ghi trong ticket “UDP 4444 closed”.

### Bước 1 — Giữ nguyên quan sát

```text
09:10:00.000 client 10.10.20.25:53001 -> 198.51.100.20:4444 UDP
Payload: ASCII "hello"
Kết quả: không có UDP/ICMP reply trong cửa sổ 2 giây
```

Chỉ có thể kết luận **client không nhận phản hồi tương ứng ở thời điểm đo**, chưa phân loại port.

### Bước 2 — Kiểm socket và packet tại server

```bash
# Trên server Linux, nếu có quyền xem app
ss -lunp 'sport = :4444'

# Capture ingress và gói phản hồi
sudo tcpdump -ni eth0 -tttt 'udp port 4444 or icmp'
```

Giả sử `ss` cho thấy UDP socket bind `0.0.0.0:4444`; server capture nhận UDP request; app log ghi `invalid message type, ignored`. Đó là bằng chứng **port có listener, request đến, nhưng ứng dụng không trả lời do payload không hợp lệ**. Netcat không phải phép thử sức khỏe của giao thức riêng.

### Bước 3 — Thử request hợp lệ

Dùng ứng dụng/client chính thức gửi request đúng format được dịch vụ lab chấp nhận. Ghi request ID và response ID. Nếu server trả response và client nhận, đường UDP đi-về và ứng dụng được xác minh cho loại request đó.

Nếu server log đã trả response mà client vẫn timeout, chuyển sang capture đường về/NAT/firewall. **Không thay port, restart app hoặc mở rule chỉ vì netcat im lặng.**

## 15. Tình huống thực hành B: ICMP Port Unreachable thật sự đến từ máy đích

**Bối cảnh giả lập:** Một host test có IP `198.51.100.20` không có UDP socket phù hợp trên port `4444`. Client gửi unicast UDP có payload đúng với yêu cầu phép thử.

```text
09:12:00.100 client:53001 -> server:4444 UDP payload len 40
09:12:00.105 server -> client ICMPv4 type 3 code 3
              Destination Unreachable: Port Unreachable
              Embedded original header: client:53001 -> server:4444 UDP
```

Nếu capture **trực tiếp tại server** thấy datagram ingress và ICMP Port Unreachable egress, `ss -lun` không có socket bind vào local IP/port cần thiết, có cơ sở kết luận **host đích không tiếp nhận UDP datagram ở port đó tại thời điểm đo**.

Cần kiểm IP thực, network namespace, source interface và firewall reject rule. Nếu ICMP lại được phát bởi router/firewall, tình huống chỉ chứng minh **chính sách hoặc thiết bị trung gian từ chối probe**, không chứng minh server không có listener.

**Điểm học:** ICMP khớp probe là bằng chứng tích cực, khác hẳn sự im lặng; nhưng kết luận vẫn phải gắn với thiết bị phát ICMP, thời điểm và luồng.

## 16. Tình huống thực hành C: HTTP/2 được, HTTP/3 không được từ một VLAN

**Bối cảnh giả lập:** Hệ thống `app.lab.test` hỗ trợ HTTP/3/QUIC qua UDP/443 và HTTP/2 qua TCP/443. Người dùng VLAN 20 báo trình duyệt mở trang chậm vì thử QUIC rồi fallback; VLAN 10 không bị.

### Bước 1 — Tách hai đường transport

```text
Client VLAN 20 10.10.20.25 -> VIP 198.51.100.20 UDP/443: QUIC timeout
Client VLAN 20 10.10.20.25 -> VIP 198.51.100.20 TCP/443: HTTP/2 thành công
Client VLAN 10 10.10.10.25 -> VIP 198.51.100.20 UDP/443: HTTP/3 thành công
```

**Quan sát:** khác biệt theo mạng nguồn và giao thức, không phải toàn bộ kết nối đến host đã lỗi. Chưa đủ để xác định firewall nếu chưa có log hoặc capture.

### Bước 2 — Capture và log firewall

Giả sử client capture thấy QUIC Initial gửi tới đúng VIP và firewall ingress nhận packet. Firewall log ghi:

```text
09:15:01 src=10.10.20.25 sport=54822 dst=198.51.100.20 dport=443
proto=udp action=deny matched-rule=VLAN20-HTTPS-TCP-ONLY
```

Phía QUIC server không thấy Initial từ VLAN 20, trong khi thấy Initial và trả HTTP/3 cho VLAN 10. Đây là bằng chứng **policy deny UDP/443 của VLAN 20** giải thích sự khác biệt. Tuy nhiên phải hỏi nhóm quản trị chính sách: VLAN 20 có **được phép HTTP/3** không? Nếu không, fallback TCP có thể là hành vi dự kiến.

### Bước 3 — Xác minh sau thay đổi đúng chính sách

Nếu tổ chức phê duyệt HTTP/3 cho VLAN 20 và rule là sai lệch, thay đúng nguồn/đích/protocol theo change. Sau đó kiểm QUIC Initial/Handshake hai chiều, HTTP/3 thực sự negotiated (không fallback), response code/body nghiệp vụ, và hồi quy TCP/443 cùng các VLAN khác. **Không mở UDP mọi cổng cho mọi nguồn**.

## 17. Tình huống thực hành D: UDP reply từ server nhưng NAT làm mất chiều về

**Bối cảnh giả lập:** Client có IP riêng `10.10.20.25` gửi request hợp lệ qua NAT tới server `198.51.100.20:4444`. Server log cho thấy đã nhận và trả reply, nhưng client không thấy.

```text
Client 10.10.20.25:54001
       |
NAT 203.0.113.10:62015
       |
Server 198.51.100.20:4444
       |
Reply -> 203.0.113.10:62015
       |
NAT: mapping đã hết hạn hoặc policy drop -> client không nhận
```

UDP NAT state thường có timeout do nhà cung cấp và cấu hình quy định. Nếu response tới **sau khi mapping hết hạn**, NAT có thể bỏ reply. Ngoài timeout, còn có thể asymmetric routing, firewall policy hoặc tuple bị dịch sai.

**Để chứng minh:** so original/translated tuple, tạo request có ID, capture ingress/egress NAT, log session lifetime và thời điểm server phát response. Nếu NAT ingress nhận response nhưng NAT egress không phát và log ghi expired mapping/drop, đó là cơ sở đề xuất điều chỉnh chính sách **đúng ứng dụng**. Không tăng UDP timeout trên toàn hệ thống khi chưa xác định vì sao phiên hết hạn.

## 18. Tình huống thực hành E: không có response vì app cố ý rate-limit

**Bối cảnh giả lập:** Dịch vụ UDP trên server có listener và trả response cho request hợp lệ, nhưng khi client gửi quá nhiều datagram trong thời gian ngắn, một số request không được đáp. Server thống kê `rate limited` hoặc queue drop, client thấy timeout.

Khác với packet bị chặn ở mạng, server ingress vẫn có request; app log/counter chứng minh **đã nhận nhưng không xử lý/trả lời** một phần. Hãy kiểm ngưỡng rate limit, nguồn lưu lượng, CPU, UDP receive buffer và queue, không tự quy lỗi cho firewall. Nếu server egress có phản hồi nhưng client không nhận, lại phải kiểm network return path.

Trên Linux, tùy môi trường có thể có thống kê như:

```bash
# Thống kê stack UDP, nếu netstat được cài
netstat -su

# Thông tin socket/queue; không phải mọi kernel/driver đều hiển thị như nhau
ss -u -a -n
```

Counter tích lũy cần so **hai thời điểm** trong cửa sổ lỗi, và phân biệt kernel receive drops với ứng dụng chủ động rate-limit. Đừng tăng buffer, tắt throttling hay flood thử server trước khi biết mức tải phù hợp và có phê duyệt.

## 19. Quy trình khoanh vùng UDP timeout từ đầu đến cuối

### 19.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Không có UDP response"] --> B["Chốt nguồn, đích, port, payload hợp lệ và thời điểm"]
    B --> C{"Client có phát UDP ở interface thực?"}
    C -->|"Không"| D["Xem app, socket, route, VPN/namespace"]
    C -->|"Có"| E{"Có ICMP error khớp probe?"}
    E -->|"Port Unreachable"| F["Xác minh bên phát ICMP, bind socket và policy"]
    E -->|"Khác"| G["Xem code: route, ACL, host unreachable, MTU"]
    E -->|"Không"| H["Capture tại firewall và server ingress/egress"]
    H --> I{"Server có nhận request?"}
    I -->|"Không"| J["Tìm chặng đầu tiên thiếu packet, NAT, route, ACL"]
    I -->|"Có"| K{"App/server có phát response?"}
    K -->|"Không"| L["Kiểm payload, auth/token, rate limit, app log"]
    K -->|"Có"| M["Kiểm chiều về, NAT state, ACL, route, packet loss"]
    D --> N["Ghi quan sát, giả thuyết và phép thử phân biệt"]
    F --> N
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Thay đổi đúng phạm vi theo quy trình và xác minh giao thức thật"]
```

### 19.2. Cách rút kết luận có mức độ tin cậy

| Bằng chứng | Cách kết luận phù hợp |
|---|---|
| UDP client gửi, không có reply/ICMP | “Chưa thấy phản hồi hợp lệ trong timeout”; **không phân loại được port** |
| Nhận ICMP Port Unreachable khớp probe ở client | “Có thiết bị trả Port Unreachable”; xác minh nguồn phát và log |
| Server capture thấy UDP request ingress và socket bind | “Packet tới server, có endpoint bind”; chưa biết app đã xử lý |
| Server log trả `invalid payload, ignored` | “App bỏ request sai format”; không cần xem đó là port đóng |
| Server egress có UDP reply nhưng client ingress không thấy | “Nghi mất/blocked đường về”; cần chốt NAT, route và capture giữa hai điểm |
| QUIC Initial đến server, server không đáp | “Endpoint chưa gửi phản hồi”; kiểm valid Initial, token, rate limit, anti-amplification, log |
| QUIC/HTTP3 trao đổi thành công, HTTP 503 | “Đã có kết nối/quy trình HTTP3 tới thành phần trả 503”; kiểm backend |

Phải nêu rõ thời điểm, thiết bị và điểm bắt gói. Một câu “UDP 443 filtered” từ công cụ dò chỉ là **phân loại theo probe**, không thay thế log/policy/packet của dịch vụ.

## 20. Mẫu biên bản chẩn đoán UDP/QUIC

| Trường | Ví dụ giả lập |
|---|---|
| Ticket, thời điểm và múi giờ | INC-UDP-001, 2026-12-08 09:15 GMT+7 |
| Triệu chứng | HTTP/3 timeout từ VLAN 20, HTTP/2/TCP hoạt động |
| Client/source | `10.10.20.25`, VLAN 20, VPN tắt |
| Destination | `app.lab.test` → `198.51.100.20`, UDP/443 |
| Protocol/payload | QUIC v1 Initial hợp lệ, client HTTP/3 |
| 5-tuple quan sát | `10.10.20.25:54822 -> 198.51.100.20:443/UDP` |
| Đối chứng | VLAN 10 chạy cùng HTTP/3 thành công |
| Capture client | Initial egress; không nhận QUIC reply |
| Firewall ingress | Thấy Initial và rule match |
| Firewall log | `deny UDP 443 VLAN20-HTTPS-TCP-ONLY` |
| Server ingress | Không nhận Initial VLAN 20 trong cửa sổ kiểm |
| Kết luận có bằng chứng | UDP/443 bị rule deny trên đường thử; đối chiếu chính sách thiết kế |
| Hành động đã duyệt | Điều chỉnh đúng rule nếu policy yêu cầu cho HTTP/3 |
| Kiểm chứng | HTTP/3 negotiated, app response đúng, HTTP/2 và VLAN khác không bị ảnh hưởng |

Nếu chưa capture phía firewall/server, cột “root cause” phải ghi **chưa xác định** thay vì suy từ curl/netcat timeout. Với NAT, thêm translation mapping; với QUIC roaming, thêm connection ID và đường trước/sau đổi 5-tuple.

## 21. Bài tập tự kiểm tra có đáp án

**Bài 1.** Gửi UDP tới server:4444, không nhận UDP hoặc ICMP reply. Có thể khẳng định port đang mở không?

*Đáp án:* Không. Listener có thể im lặng, firewall drop, packet mất, server không nghe nhưng ICMP bị chặn, hoặc phản hồi mất chiều về. Chỉ biết không nhận phản hồi phù hợp trong thời gian chờ.

**Bài 2.** Client nhận IPv4 ICMP Type 3 Code 3 với embedded UDP packet trùng request. Điều đó khác timeout thế nào?

*Đáp án:* Có **phản hồi tích cực Port Unreachable**. Cần xác minh ICMP do host đích hay middlebox sinh, policy và socket bind tại thời điểm đó; không gán “port mãi mãi đóng” từ một phép thử.

**Bài 3.** Server Linux có `ss -lun` hiển thị `0.0.0.0:4444`, netcat gửi `hello` không có response. Listener có bị lỗi không?

*Đáp án:* Chưa đủ. Ứng dụng có thể yêu cầu format, token hoặc auth riêng và bỏ payload không hợp lệ. Thử client đúng protocol, kiểm packet ingress và app log.

**Bài 4.** `Test-NetConnection -Port 443` trả True. UDP/443 QUIC có chắc hoạt động không?

*Đáp án:* Không. Lệnh đó kiểm **TCP/443**, không kiểm UDP/443. Dùng QUIC/HTTP3 client thật và capture/log UDP.

**Bài 5.** `nmap -sU` trả `open|filtered`. Có thể ghi báo cáo “port chắc chắn mở” không?

*Đáp án:* Không. Công cụ chưa phân biệt được im lặng của port có service với packet bị lọc; cần probe hợp lệ, endpoint logs và capture.

**Bài 6.** DNS A qua UDP trả `SERVFAIL`. Có thể kết luận UDP port 53 bị chặn?

*Đáp án:* Không. Đã có DNS **response** qua UDP; SERVFAIL thuộc quá trình xử lý DNS/validation/upstream hoặc policy, cần xem resolver log.

**Bài 7.** HTTP/2/TCP thành công và HTTP/3/UDP timeout, client QUIC Initial không đến server nhưng firewall log deny UDP/443 khớp tuple. Kết luận phù hợp?

*Đáp án:* Có căn cứ rằng rule firewall đã chặn UDP/443 trên tuyến thử. Vẫn phải xác nhận quy tắc bảo mật mong đợi trước khi thay đổi; không tự động coi việc chặn QUIC là sai.

**Bài 8.** Client QUIC chuyển từ Wi-Fi sang 5G và source port thay đổi; capture lọc cổng cũ không còn packet. Connection có chắc đã kết thúc?

*Đáp án:* Không. QUIC có connection ID và hỗ trợ migration/NAT rebinding; xem CID, path validation và log server/client cùng cả hai tuple.

**Bài 9.** Server nhận UDP request, gửi response, NAT ingress nhìn thấy reply nhưng NAT egress không chuyển và log báo mapping expired. Lỗi ở đâu?

*Đáp án:* Có bằng chứng mất phản hồi tại bước NAT/session chiều về, không phải “server không mở cổng”. Kiểm policy và lifetime mapping theo ứng dụng trước khi thay đổi.

**Bài 10.** DNS UDP nhỏ được, QUIC Initial qua VPN không được. Có chắc chắn PMTU sai không?

*Đáp án:* Không. QUIC khác cổng, endpoint, payload, token và policy. Cần capture Initial, fragment/ICMP, server response và firewall trước khi kết luận MTU.

## 22. Checklist cuối bài

- [ ] Đã ghi triệu chứng, thời điểm, nguồn/đích, UDP port và **payload/giao thức phù hợp**.
- [ ] Hiểu rằng UDP `send` thành công chỉ là dấu hiệu OS chấp nhận gửi, **không phải ACK của đích**.
- [ ] Nếu không thấy response, **chưa** kết luận port mở hoặc đóng.
- [ ] Đã tìm UDP reply hợp lệ, ICMP Port Unreachable hoặc ICMP error khác và ghép embedded header với probe.
- [ ] Nếu có ICMP Port Unreachable, đã xác minh **bên phát** và chính sách trước khi kết luận listener.
- [ ] Nếu cần xem socket, đã kiểm **đúng host, IP bind, namespace/container và thời điểm**.
- [ ] Không dùng `Test-NetConnection -Port`, `nc -u` exit code hoặc `open|filtered` để chứng minh UDP port chắc chắn mở.
- [ ] Với QUIC, đã dùng client HTTP/3 đúng phiên bản, kiểm Initial/Retry/Handshake và không bị fallback TCP.
- [ ] Đã ghi IPv4/IPv6, NAT mapping, route chiều đi-về, VPN và khả năng IP fragmentation/PMTU.
- [ ] Đã so **client egress, firewall ingress/egress, server ingress/egress và chiều về** khi cần.
- [ ] Đã thu log ứng dụng, firewall, QUIC/qlog, DNS hoặc socket counters đúng giao thức.
- [ ] Có đối chứng cùng payload/đích/thời gian và kết quả ứng dụng thật sau thay đổi được duyệt.

**Kết luận:** **UDP không phản hồi là trạng thái chưa đủ thông tin**, không phải bằng chứng cổng chắc chắn mở hay đóng. Phản hồi ứng dụng đúng protocol, ICMP Port Unreachable có nguồn gốc xác thực, socket/capture phía server và log trung gian đều cung cấp những **mức bằng chứng khác nhau**. Với QUIC, phải phân tích Initial/Retry/Handshake/HTTP3 và đường UDP hai chiều chứ không suy từ TCP/443. Quy trình hiệu quả nhất là chốt đúng flow, đặt quan sát tại nhiều chặng, phân biệt lỗi transport với ứng dụng, rồi chỉ thay đổi khi đã chứng minh nơi dữ liệu bị loại hoặc không được xử lý.
