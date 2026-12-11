# Phân biệt lỗi DNS, IP, transport và giao thức ứng dụng

Khi một ứng dụng không kết nối được dịch vụ, biểu hiện bên ngoài thường giống nhau: request timeout, trang không tải, client báo lỗi hoặc dữ liệu không đến nơi. Nhưng nguyên nhân có thể nằm ở nhiều lớp khác nhau. DNS có thể không phân giải được tên; IP có thể không tìm được route hoặc packet bị chặn; TCP/UDP có thể không chuyển dữ liệu đến đúng socket; hoặc kết nối đã hoạt động nhưng giao thức ứng dụng từ chối request.

Cách chẩn đoán hiệu quả là tách vấn đề thành từng chặng và dùng bằng chứng phù hợp cho mỗi lớp. **DNS phân giải tên thành địa chỉ; IP chuyển packet đến địa chỉ; transport đưa dữ liệu đến socket/port; giao thức ứng dụng quyết định request có hợp lệ và được xử lý hay không.** DNS cũng là một giao thức tầng ứng dụng, nhưng thường được kiểm tra riêng vì nó là bước phụ thuộc trước khi client biết địa chỉ đích.

Bài học này trình bày cách nhận diện lỗi ở bốn nhóm: DNS, IP, transport TCP/UDP và giao thức ứng dụng như TLS, HTTP hoặc giao thức nghiệp vụ. Các lệnh minh họa dành cho Linux và Windows; hãy thay hostname, IP, port và interface bằng giá trị của môi trường đang điều tra.

## 1. Bốn nhóm lỗi và ranh giới của chúng

| Nhóm | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| DNS | Tên dịch vụ có phân giải thành địa chỉ đúng không? | NXDOMAIN, SERVFAIL, timeout, record sai |
| IP | Máy có route và chuyển packet đến địa chỉ đích không? | No route, gateway lỗi, ARP/ND thất bại, ICMP unreachable |
| Transport | TCP có thiết lập được kết nối hoặc UDP có đến đúng socket không? | SYN timeout, RST, port unreachable, receive queue drop |
| Giao thức ứng dụng | Peer có hiểu, xác thực và xử lý request không? | TLS alert, HTTP 401/404/429/500, sai framing hoặc schema |

Các nhóm này phụ thuộc lẫn nhau. Một request HTTPS thông thường có thể đi qua chuỗi:

~~~text
Tên dịch vụ
    |
    v
DNS: hostname -> IP address
    |
    v
IP: route và chuyển packet đến IP đích
    |
    v
TCP: thiết lập kết nối đến port 443
    |
    v
TLS: thương lượng phiên mã hóa và xác thực chứng thư
    |
    v
HTTP: gửi request, nhận status và response
    |
    v
Logic nghiệp vụ: xử lý dữ liệu và trả kết quả
~~~

Nếu DNS thất bại, client có thể chưa gửi packet đến IP dịch vụ. Nếu TCP thất bại, TLS và HTTP chưa thể chạy trên kết nối đó. Nếu TCP đã established nhưng HTTP trả 401, đường mạng có thể đang hoạt động bình thường; vấn đề nằm ở xác thực hoặc quyền của request.

## 2. Bắt đầu bằng cách ghi lại triệu chứng

Trước khi chạy lệnh, xác định chính xác điều gì đang thất bại:

- Ứng dụng dùng hostname hay IP literal?
- Lỗi xảy ra với mọi client hay chỉ một máy, subnet hoặc vùng?
- Một port cụ thể bị lỗi hay toàn bộ host không truy cập được?
- Lỗi xảy ra liên tục hay chỉ theo thời điểm?
- Kết nối timeout, bị từ chối ngay, hay có phản hồi lỗi từ ứng dụng?
- Có thay đổi gần đây về DNS, route, firewall, certificate, deployment hoặc cấu hình dịch vụ không?
- Một request nhỏ thành công nhưng response lớn bị treo không?
- Có thể tái hiện bằng công cụ độc lập với ứng dụng không?

Ghi lại thời điểm và múi giờ, hostname, IP đã phân giải, port, giao thức, client/source network, thông báo lỗi nguyên văn và request ID nếu có. Không ghi token, mật khẩu, cookie hoặc payload nhạy cảm vào log chẩn đoán.

### Phân biệt timeout, refused và lỗi ứng dụng

| Triệu chứng | Ý nghĩa thường gặp | Bước kiểm tra tiếp theo |
|---|---|---|
| `Name or service not known`, `NXDOMAIN` | Không tìm được record tên được hỏi | DNS resolver, zone và record |
| `No route to host`, `Network is unreachable` | Không có đường đi phù hợp hoặc có ICMP báo lỗi | Route, gateway, subnet và ICMP |
| TCP connection timeout | SYN hoặc phản hồi không đến trong thời hạn | Route, firewall drop, server và đường về |
| `Connection refused` | Có RST hoặc hệ điều hành từ chối kết nối | Listener, port, bind address và firewall reject |
| TCP established nhưng request timeout | Transport đã kết nối; ứng dụng hoặc response path có thể bị treo | TLS, protocol, server log, queue và backend |
| TLS certificate/handshake error | TCP thường đã kết nối; TLS không hoàn tất | Certificate, SNI, thời gian hệ thống, phiên bản TLS |
| HTTP 401/403 | Server hoặc gateway đã nhận và từ chối quyền truy cập | Credential, role, policy |
| HTTP 404 | Endpoint hoặc resource không tồn tại theo routing của ứng dụng | Path, Host header, API version |
| HTTP 429 | Bị giới hạn tốc độ | Rate limit và retry policy |
| HTTP 5xx | Server/gateway gặp lỗi khi xử lý | Server log, dependency và request ID |

Các dấu hiệu chỉ là hướng dẫn ban đầu. Ví dụ, `Connection refused` thường là RST nhưng cũng có thể do firewall chủ động reject; HTTP 502 có thể do reverse proxy không kết nối được backend. Cần đối chiếu packet và log để xác nhận.

## 3. Kiểm tra DNS: hostname có phân giải đúng không?

DNS ánh xạ tên miền hoặc tên nội bộ thành record như A (IPv4), AAAA (IPv6), CNAME, SRV hoặc các record khác. Một client có thể thất bại trước khi bắt đầu kết nối nếu resolver trả lời sai hoặc không trả lời.

### Linux: dùng dig

~~~bash
# Tra cứu A và AAAA qua resolver hệ thống
dig app.example.test A
dig app.example.test AAAA

# Hỏi một resolver cụ thể
dig @192.0.2.53 app.example.test A

# Xem câu trả lời ngắn gọn
dig app.example.test A +noall +answer

# Thử DNS qua TCP
dig +tcp @192.0.2.53 app.example.test A

# Kiểm tra record SRV nếu ứng dụng dùng service discovery
dig _service._tcp.example.test SRV
~~~

### Windows: dùng nslookup và Resolve-DnsName

~~~powershell
# Tra cứu qua cấu hình resolver mặc định
nslookup app.example.test

# Hỏi một DNS server cụ thể
nslookup app.example.test 192.0.2.53

# Xem A/AAAA bằng PowerShell
Resolve-DnsName app.example.test -Type A
Resolve-DnsName app.example.test -Type AAAA

# Xem cache DNS cục bộ
Get-DnsClientCache
~~~

Thay `app.example.test` và `192.0.2.53` bằng tên và resolver thực tế. Tên miền `.test` cùng các địa chỉ trong ví dụ là giá trị minh họa.

### Đọc DNS response code

| RCODE | Tên | Cách hiểu |
|---:|---|---|
| 0 | NOERROR | DNS server xử lý truy vấn thành công; cần kiểm tra Answer có record mong muốn hay không |
| 1 | FORMERR | DNS server không hiểu định dạng query |
| 2 | SERVFAIL | Server không thể hoàn tất truy vấn, có thể do upstream, DNSSEC hoặc lỗi zone |
| 3 | NXDOMAIN | Tên được hỏi không tồn tại theo dữ liệu DNS |
| 4 | NOTIMP | Server không hỗ trợ loại operation được yêu cầu |
| 5 | REFUSED | Server từ chối query theo policy hoặc quyền |

`NOERROR` không luôn có nghĩa hostname có địa chỉ. Một response NOERROR với Answer rỗng có thể là NODATA: tên tồn tại nhưng không có record thuộc type được hỏi. Ví dụ, A có thể rỗng trong khi AAAA có dữ liệu.

### Phân biệt DNS timeout với NXDOMAIN

- **NXDOMAIN:** resolver đã trả lời rằng tên không tồn tại. Kiểm tra spelling, search suffix, zone, split-horizon DNS và record.
- **SERVFAIL:** resolver trả lời nhưng không hoàn tất truy vấn. Kiểm tra upstream resolver, authoritative server, DNSSEC và lỗi cấu hình zone.
- **Timeout:** không nhận được response trong thời gian chờ. Kiểm tra IP resolver, route, UDP/TCP port 53, firewall và trạng thái DNS service.
- **Trả IP sai:** DNS hoạt động nhưng record, cache hoặc view nội bộ có thể không đúng với client đang hỏi.

Không kết luận DNS hỏng chỉ vì ứng dụng không kết nối được. Nếu ứng dụng dùng IP literal, DNS có thể hoàn toàn không nằm trên đường thực thi request đó.

### Kiểm tra cache và DNS nội bộ

Client có thể nhận kết quả khác nhau do cache resolver, cache hệ điều hành, DNS forwarder, split-horizon DNS hoặc load balancing. So sánh:

1. Kết quả từ resolver mặc định của client.
2. Kết quả khi hỏi trực tiếp DNS server nội bộ được cấu hình.
3. Kết quả từ authoritative server nếu có quyền kiểm tra.
4. Kết quả A và AAAA riêng.
5. Thời gian TTL và thời điểm record được thay đổi.

Không tự ý thay resolver production hoặc xóa cache trên máy dùng chung khi chưa hiểu tác động. Ghi lại kết quả trước khi thay đổi để có thể so sánh.

## 4. Kiểm tra IP: route và khả năng đến địa chỉ đích

Sau khi có IP đích, kiểm tra máy có route phù hợp và có thể chuyển packet ra đúng giao diện hay không. IP là lớp định tuyến; nó không bảo đảm port đang mở hoặc ứng dụng đang chạy.

### Xem địa chỉ và route

Linux:

~~~bash
# Địa chỉ và trạng thái giao diện
ip address show

# Bảng route
ip route show

# Route mà kernel chọn cho một IP đích
ip route get 198.51.100.20

# Neighbor cache IPv4/IPv6
ip neigh show
~~~

Windows:

~~~powershell
# Cấu hình địa chỉ và gateway
ipconfig /all

# Bảng định tuyến
route print

# Xem route IPv4
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
~~~

Một địa chỉ đích có thể được route qua gateway khác với điều bạn dự đoán do subnet mask, VPN, policy routing hoặc route metric. Nếu chỉ một subnet bị ảnh hưởng, so sánh route và gateway giữa máy hoạt động bình thường và máy lỗi.

### Ping: hữu ích nhưng không phải kết luận cuối

~~~bash
# Linux
ping -c 4 198.51.100.20
~~~

~~~powershell
# Windows
ping -n 4 198.51.100.20
~~~

Ping dùng ICMP Echo. Ping thành công chứng minh một loại ICMP packet có thể đi-về đến đích, nhưng không chứng minh TCP port 443 mở hoặc ứng dụng khỏe. Ping thất bại cũng không chứng minh IP route hỏng: firewall có thể chặn ICMP Echo trong khi TCP/UDP vẫn hoạt động.

Hãy dùng ping như một phép thử phụ, kết hợp với route, traceroute, kiểm tra transport và packet capture.

### Traceroute: xem đường đi từng hop

~~~bash
# Linux
traceroute -n 198.51.100.20

# Một số hệ thống có tracepath để xem PMTU
tracepath -n 198.51.100.20
~~~

~~~powershell
# Windows
tracert -d 198.51.100.20
~~~

Traceroute khai thác TTL của IPv4 hoặc Hop Limit của IPv6 để nhận thông báo ICMP từ các hop. Một hop không phản hồi có thể chỉ đang lọc hoặc giới hạn ICMP; các hop sau vẫn có thể chuyển tiếp packet. Vì vậy, dấu `*` ở một hop không tự chứng minh tuyến bị đứt tại đó.

Route có thể bất đối xứng: chiều đi và chiều về qua các thiết bị khác nhau. Một traceroute chỉ quan sát một chiều không cho thấy toàn bộ đường về.

### ARP và Neighbor Discovery

Trong LAN, máy cần ánh xạ IPv4 next-hop thành MAC bằng ARP; IPv6 dùng Neighbor Discovery qua ICMPv6. Nếu neighbor entry ở trạng thái FAILED hoặc INCOMPLETE kéo dài, máy có thể không gửi được frame đến gateway hoặc peer cùng subnet.

Linux:

~~~bash
ip neigh show
ip neigh get 192.0.2.1
~~~

Windows:

~~~powershell
arp -a
Get-NetNeighbor -AddressFamily IPv4
~~~

Chỉ xóa neighbor cache khi có lý do rõ ràng và biết tác động. Trước tiên hãy xác minh subnet mask, VLAN, gateway, địa chỉ trùng lặp và trạng thái switch/port.

## 5. ICMP giúp nhận diện lỗi IP và MTU

ICMP thường mang thông tin lỗi của lớp IP. Một số loại thông báo hữu ích:

| Thông báo | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| Destination Network Unreachable | Không có đường đến mạng đích | Route, gateway, routing policy |
| Destination Host Unreachable | Không đến được host/next-hop | Neighbor, LAN, gateway hoặc route |
| Destination Port Unreachable | Host đích báo không có UDP listener hoặc từ chối port theo cách tương ứng | UDP service và port |
| Time Exceeded | TTL/Hop Limit hết trên đường đi hoặc timeout reassembly | Routing loop, TTL và traceroute |
| Fragmentation Needed (IPv4) | Packet có DF vượt MTU của next hop | PMTU, ICMP filtering và tunnel overhead |
| Packet Too Big (IPv6) | Packet IPv6 vượt MTU liên kết kế tiếp | PMTU và ICMPv6 filtering |

IPv4 router có thể trả ICMP Fragmentation Needed khi packet có DF vượt MTU. IPv6 router không phân mảnh packet khi chuyển tiếp; nó gửi ICMPv6 Packet Too Big để nguồn điều chỉnh kích thước. Nếu firewall chặn các thông báo PMTU cần thiết, kết nối có thể bắt tay được nhưng dữ liệu lớn bị treo — một dạng PMTU black hole.

Nếu request nhỏ hoạt động nhưng truyền response lớn thất bại, hãy kiểm tra MTU, VPN/tunnel, MSS và ICMP. Đừng vội quy lỗi cho DNS hoặc port.

## 6. Kiểm tra transport TCP: port có nhận kết nối không?

TCP tạo kết nối bằng three-way handshake. Với một kết nối mới, client gửi SYN; server có listener phù hợp có thể trả SYN-ACK; client gửi ACK cuối. Nếu kết nối không thiết lập, quan sát trạng thái handshake giúp phân biệt drop, reject và không có listener.

### Linux: kiểm tra port

~~~bash
# Thử mở TCP connection đến host và port
nc -vz -w 3 app.example.test 443

# Xem TCP socket đang lắng nghe trên máy server
ss -ltnp

# Xem kết nối TCP và trạng thái
ss -tan
~~~

### Windows: kiểm tra port

~~~powershell
Test-NetConnection app.example.test -Port 443 -InformationLevel Detailed

# Xem listener TCP cục bộ
Get-NetTCPConnection -State Listen
~~~

`Test-NetConnection` có thể cho biết DNS result, route/interface và kết quả TCP connect. Một kết quả `TcpTestSucceeded: True` chứng minh TCP handshake tới endpoint đã thành công tại thời điểm kiểm tra; nó chưa chứng minh TLS, HTTP hoặc nghiệp vụ hoạt động.

### Diễn giải TCP handshake

| Quan sát trong capture | Diễn giải có thể |
|---|---|
| SYN lặp lại, không thấy phản hồi | Packet hoặc phản hồi bị drop, route/firewall hoặc server không phản hồi |
| SYN rồi RST từ đích | Port không có listener hoặc endpoint chủ động reject |
| SYN → SYN-ACK → ACK | TCP connection đã thiết lập |
| SYN-ACK đến nhưng ACK cuối không quay lại | Chiều về, firewall/state tracking hoặc client path có thể có vấn đề |
| Handshake xong rồi FIN/RST ngay | Peer hoặc ứng dụng đóng kết nối; cần xem lý do ở tầng ứng dụng/log |
| Connection established nhưng không có payload | Ứng dụng chưa gửi, đang chờ hoặc bị kẹt trước bước protocol tiếp theo |

Firewall có thể DROP (im lặng) hoặc REJECT (trả lỗi). DROP thường biểu hiện timeout; REJECT có thể tạo RST hoặc ICMP. Chính sách thiết bị quyết định biểu hiện cụ thể.

## 7. Kiểm tra transport UDP: không có handshake

UDP không có three-way handshake. Một lệnh gửi datagram thành công chỉ cho biết hệ điều hành đã chấp nhận dữ liệu cục bộ theo API; nó không xác nhận datagram đã đến peer hay ứng dụng đã xử lý.

Với UDP, hãy kiểm tra:

- Có datagram rời khỏi giao diện sender không?
- Có datagram đến giao diện receiver không?
- Receiver có socket bind đúng IP/port không?
- Kernel có tăng counter receive-buffer drop không?
- Ứng dụng có trả lời theo protocol không?
- Có ICMP Port Unreachable hoặc ICMPv6 Destination Unreachable không?
- Ứng dụng có sequence number/request ID để phát hiện mất hoặc đảo thứ tự không?

Một số phép thử:

~~~bash
# Xem UDP socket và queue trên Linux
ss -u -a -m

# Counter UDP trên Linux
netstat -su

# Thu UDP và ICMP
sudo tcpdump -ni eth0 -s 0 -w udp-check.pcap 'udp or icmp or icmp6'
~~~

~~~powershell
# Xem endpoint UDP trên Windows
Get-NetUDPEndpoint

# Thống kê UDP
netstat -s -p udp
~~~

Không thể suy ra UDP port đang mở chỉ từ việc không nhận ICMP Port Unreachable. ICMP có thể bị lọc hoặc giới hạn; ứng dụng có thể không phản hồi; datagram cũng có thể mất trên đường đi.

## 8. Phân biệt lỗi DNS với lỗi IP/transport bằng IP literal

Một cách cô lập DNS là thử cùng dịch vụ bằng IP literal, nhưng phải giữ đúng hostname ở tầng ứng dụng khi giao thức yêu cầu Host header hoặc TLS SNI.

Ví dụ với HTTPS:

~~~bash
# Dùng hostname bình thường
curl -v --connect-timeout 3 --max-time 10 https://app.example.test/health

# Ép hostname dùng một IP cụ thể nhưng giữ Host/SNI của URL
curl -v --connect-timeout 3 --max-time 10 \
  --resolve app.example.test:443:198.51.100.20 \
  https://app.example.test/health
~~~

Nếu lệnh thứ hai hoạt động trong khi lệnh thứ nhất thất bại, DNS resolution hoặc đường chọn IP có thể là nguyên nhân. Nếu cả hai cùng thất bại, vấn đề có thể nằm ở route, transport, TLS hoặc ứng dụng.

Không thay URL bằng `https://198.51.100.20/` rồi so sánh trực tiếp nếu server dùng virtual hosting hoặc certificate theo hostname. Khi dùng IP literal, Host header và SNI có thể thay đổi, tạo ra lỗi ứng dụng/TLS khác với lỗi DNS ban đầu.

## 9. Kiểm tra giao thức ứng dụng: kết nối đã mở nhưng request có hợp lệ?

Khi TCP connect thành công, tiếp tục kiểm tra giao thức phía trên. Với HTTPS, các bước thường gồm TLS handshake, xác thực certificate, chọn ALPN, gửi HTTP request, rồi server trả status và body.

### TLS: certificate, SNI và ALPN

~~~bash
# Kiểm tra TLS handshake, certificate và SNI
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -showcerts

# Thử chọn ALPN HTTP/2 hoặc HTTP/1.1
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -alpn h2,http/1.1
~~~

Các vấn đề TLS thường gặp:

- Certificate hết hạn, chưa có hiệu lực hoặc hostname không khớp SAN.
- Client thiếu CA tin cậy hoặc chain server gửi không đầy đủ.
- Đồng hồ hệ thống sai làm kiểm tra thời hạn certificate thất bại.
- SNI không đúng khiến server chọn virtual host/certificate khác.
- TLS version hoặc cipher suite không tương thích.
- ALPN không thống nhất protocol ứng dụng mong muốn.
- Proxy/TLS inspection can thiệp vào handshake.

Không tắt xác minh certificate như một “cách sửa” lâu dài. Có thể dùng tùy chọn bỏ verify trong một thử nghiệm cô lập có kiểm soát để xác định nhóm nguyên nhân, nhưng phải khôi phục xác minh và sửa trust chain/hostname đúng cách.

### HTTP: status code là bằng chứng tầng ứng dụng

~~~bash
# Xem request/response chi tiết
curl -v --connect-timeout 3 --max-time 10 \
  https://app.example.test/health

# Chỉ xem header response
curl -sS -D - -o /dev/null https://app.example.test/health
~~~

| HTTP status | Ý nghĩa phổ biến | Kiểm tra |
|---|---|---|
| 200–299 | Request được xử lý theo semantics của endpoint | Nội dung và trạng thái nghiệp vụ |
| 301/302/307/308 | Redirect | Location, scheme, hostname và redirect loop |
| 400 | Request sai định dạng hoặc thiếu dữ liệu | Method, path, header, body/schema |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Token, session, authentication scheme |
| 403 | Đã nhận diện nhưng không được phép | Role, policy, ACL và authorization |
| 404 | Resource hoặc route không tồn tại | Path, API version, Host header và routing |
| 405 | Method không được endpoint hỗ trợ | GET/POST/PUT/PATCH/DELETE |
| 408 | Server timeout khi chờ request | Client gửi chậm, proxy và server timeout |
| 409 | Xung đột trạng thái | Version, duplicate operation hoặc concurrency |
| 413 | Payload quá lớn | Giới hạn body ở proxy/server |
| 429 | Rate limit | Quota, burst và Retry-After |
| 500 | Lỗi nội bộ server | Application log và exception |
| 502 | Gateway nhận phản hồi không hợp lệ từ upstream | Proxy-to-backend transport/protocol |
| 503 | Service tạm thời không sẵn sàng | Health, overload, maintenance |
| 504 | Gateway timeout khi chờ upstream | Backend latency, route và timeout chain |

HTTP 4xx/5xx là phản hồi của tầng ứng dụng hoặc gateway. Khi nhận được status, ít nhất một phần đường DNS/IP/transport/TLS đã hoạt động đủ để đưa request đến nơi tạo response. Tuy nhiên, một proxy có thể trả lỗi dù backend phía sau đang unreachable.

### Giao thức ứng dụng khác

Các giao thức khác có dấu hiệu riêng:

- SSH: lỗi host key, authentication hoặc phiên bản thuật toán thường xuất hiện sau khi TCP đã kết nối.
- SMTP: mã phản hồi 4xx/5xx thể hiện trạng thái giao dịch mail; cần phân biệt connect port với lệnh SMTP bị từ chối.
- Database protocol: lỗi authentication, schema, transaction hoặc query có thể xuất hiện sau khi TCP/TLS đã hoạt động.
- DNS: RCODE và Answer section thể hiện kết quả của chính giao thức DNS.
- QUIC: chạy trên UDP nhưng có handshake, TLS và transport/application error riêng; kiểm tra UDP reachability chưa đủ để kết luận QUIC session thành công.

## 10. Ma trận chẩn đoán theo bằng chứng

| Bằng chứng quan sát | DNS | IP | TCP/UDP | Ứng dụng |
|---|---|---|---|---|
| Hostname không phân giải, IP literal hoạt động | Nghi ngờ cao | Có thể hoạt động | Có thể hoạt động | Chưa kiểm tra đầy đủ |
| DNS trả đúng IP nhưng route không tồn tại | Đã qua bước phân giải | Nghi ngờ cao | Chưa kết luận | Chưa đến |
| TCP SYN không có phản hồi | Không phải bằng chứng DNS lỗi nếu IP đã biết | Có thể có vấn đề | Nghi ngờ drop/path/listener | Chưa đến |
| TCP nhận RST ngay | Không phải lỗi DNS | IP đã chuyển được RST | Port/listener/reject | Có thể chưa đến |
| TCP handshake thành công | Không chứng minh mọi DNS record đều đúng | Đường IP hai chiều đủ cho handshake | TCP hoạt động | Chưa chứng minh TLS/app |
| TLS alert/certificate error | DNS có thể đúng | IP path có thể đúng | TCP hoạt động | Lỗi TLS |
| HTTP 401/403/404 | DNS đã không ngăn request này | IP path hoạt động | Transport hoạt động | Lỗi auth/authorization/routing |
| HTTP 502/504 | DNS của client có thể đúng | Đường đến gateway hoạt động | Gateway có thể lỗi đường đến backend | Kiểm tra upstream |
| UDP request không có response | Có thể đã phân giải | Chưa chắc | UDP không có handshake; có thể mất/drop | Có thể không phản hồi |
| ICMP Port Unreachable sau UDP | Địa chỉ đã đến được host tạo ICMP | Có đường đến host đó | Không có UDP listener hoặc bị reject | Chưa xử lý request |

Một dấu hiệu không phải lúc nào cũng xác định duy nhất một lớp. Hãy ghi lại chính xác điểm capture và thành phần tạo ra phản hồi.

## 11. Quy trình cô lập lỗi theo từng bước

~~~mermaid
flowchart TD
    A[Ứng dụng báo lỗi] --> B{Client dùng hostname?}
    B -->|Có| C[Tra cứu A/AAAA và DNS response]
    B -->|Không, dùng IP| D[Đã có IP đích]
    C --> E{Record đúng và có phản hồi?}
    E -->|Không| F[Điều tra DNS resolver, zone, cache]
    E -->|Có| D
    D --> G[Kiểm tra route, gateway, neighbor và ICMP]
    G --> H{IP path hợp lý?}
    H -->|Không| I[Điều tra route, VLAN, firewall, MTU]
    H -->|Có| J{TCP hay UDP?}
    J -->|TCP| K[Kiểm tra SYN/SYN-ACK/RST và listener]
    J -->|UDP| L[Capture datagram, socket queue, ICMP]
    K --> M{TCP handshake thành công?}
    M -->|Không| N[Điều tra port, listener, firewall và return path]
    M -->|Có| O[Kiểm tra TLS và protocol ứng dụng]
    L --> P{Ứng dụng có phản hồi?}
    P -->|Không| Q[Kiểm tra protocol, receiver, drop và timeout]
    P -->|Có| O
    O --> R[Đọc TLS alert, HTTP status, app log và request ID]
~~~

Quy trình thực tế:

1. Tái hiện lỗi và ghi lại hostname, port, protocol, thời gian và thông báo nguyên văn.
2. Nếu dùng hostname, kiểm tra A/AAAA/CNAME/SRV và RCODE qua resolver thực tế.
3. Nếu cần, dùng `curl --resolve` hoặc công cụ tương đương để kiểm tra cùng endpoint bằng IP mà vẫn giữ hostname/SNI.
4. Kiểm tra route và next-hop trên client; xác minh gateway và neighbor nếu đích cùng LAN.
5. Kiểm tra TCP port hoặc quan sát UDP datagram tại sender/receiver.
6. Khi TCP đã kết nối, kiểm tra TLS handshake rồi mới đọc HTTP/protocol response.
7. Ghép packet capture với log ứng dụng bằng timestamp và request ID.
8. So sánh với một client hoặc đường mạng đang hoạt động tốt.
9. Chỉ thay đổi cấu hình sau khi có bằng chứng xác định lớp hoặc thành phần cần sửa.
10. Chạy lại cùng phép thử sau thay đổi và lưu kết quả trước/sau.

## 12. Ví dụ thực tế: website không truy cập được

Một client mở `https://app.example.test` và báo timeout. Hãy điều tra theo thứ tự:

**Bước A — DNS**

~~~bash
dig app.example.test A
dig app.example.test AAAA
~~~

Nếu nhận NXDOMAIN, kiểm tra tên và zone. Nếu nhận SERVFAIL, kiểm tra resolver/upstream. Nếu nhận IP, ghi lại tất cả địa chỉ trả về; client có thể thử IPv6 trước IPv4.

**Bước B — IP path**

~~~bash
ip route get 198.51.100.20
ping -c 3 198.51.100.20
traceroute -n 198.51.100.20
~~~

Ping có thể bị chặn, nên dùng kết quả route và traceroute cùng phép thử port.

**Bước C — TCP port**

~~~bash
nc -vz -w 3 198.51.100.20 443
~~~

Nếu timeout, kiểm tra SYN tại client và server, firewall, route hai chiều và listener. Nếu refused, kiểm tra server có listen đúng địa chỉ/port hay firewall đang reject.

**Bước D — TLS/HTTP**

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve app.example.test:443:198.51.100.20 \
  https://app.example.test/health
~~~

Nếu TLS certificate lỗi, kiểm tra SAN, CA chain, thời gian hệ thống và SNI. Nếu nhận HTTP 401, mạng và TLS đã đưa request đến endpoint; kiểm tra credential. Nếu nhận 502, kiểm tra gateway và upstream backend.

## 13. Ví dụ thực tế: UDP query không nhận response

Một client gửi UDP request đến port 9000 nhưng không thấy response. UDP không có handshake nên không thể chỉ nhìn trạng thái socket client để kết luận server có nhận request.

Quy trình:

1. Kiểm tra hostname có phân giải đúng IP server không.
2. Xem route và giao diện gửi.
3. Capture UDP tại client để xác nhận datagram rời máy.
4. Capture tại server để xác nhận datagram đến interface.
5. Kiểm tra `ss -u -a -m` và listener bind address/port.
6. Kiểm tra firewall, ICMP Port Unreachable và counter receive-buffer drop.
7. Kiểm tra log ứng dụng: request có parse được không, có bị từ chối bởi schema/auth không?
8. Nếu server có response, capture chiều về và kiểm tra route/firewall của chiều đó.

Nếu datagram rời client nhưng không đến server, tập trung vào IP path, firewall và thiết bị trung gian. Nếu datagram đến server nhưng ứng dụng không phản hồi, kiểm tra socket binding, receive queue, parser, policy và log. Nếu server gửi response nhưng client không thấy, điều tra đường về và NAT/firewall state.

## 14. Công cụ capture và display filter

### tcpdump

~~~bash
# DNS qua UDP hoặc TCP port 53
sudo tcpdump -ni eth0 -s 0 'port 53'

# ICMP/ICMPv6
sudo tcpdump -ni eth0 'icmp or icmp6'

# TCP tới port 443
sudo tcpdump -ni eth0 -s 0 'tcp port 443'

# UDP tới port 9000
sudo tcpdump -ni eth0 -s 0 'udp port 9000'

# Lưu capture để mở trong Wireshark
sudo tcpdump -ni eth0 -s 0 -w incident.pcap \
  'port 53 or tcp port 443 or udp port 9000 or icmp or icmp6'
~~~

Dùng interface phù hợp và filter hẹp để giảm lượng dữ liệu thu. Capture payload có thể chứa thông tin nhạy cảm; tuân thủ chính sách truy cập, retention và xử lý dữ liệu của tổ chức.

### Wireshark display filters

~~~text
# DNS query/response
dns

# DNS response có lỗi
dns.flags.rcode != 0

# ICMP và ICMPv6
icmp || icmpv6

# TCP handshake SYN
tcp.flags.syn == 1

# TCP reset
tcp.flags.reset == 1

# TCP retransmission do Wireshark phân tích
tcp.analysis.retransmission

# HTTP response
http.response

# TLS handshake
tls.handshake

# UDP traffic
udp
~~~

Wireshark display filter chỉ lọc packet đã capture. Nếu capture bắt đầu sau khi handshake hoặc DNS query đã diễn ra, các packet trước đó sẽ không xuất hiện. Đồng hồ máy capture và máy ứng dụng cũng có thể lệch nhau; dùng cùng nguồn thời gian hoặc correlation ID khi ghép log.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| Ping được nghĩa là ứng dụng hoạt động | ICMP không kiểm tra listener, TLS hay HTTP | Kiểm tra tiếp transport và ứng dụng |
| Ping thất bại nghĩa IP route hỏng | ICMP Echo có thể bị chặn | Dùng route, traceroute và phép thử port |
| DNS trả NOERROR nghĩa là có IP | Answer có thể rỗng (NODATA) hoặc chỉ có record type khác | Đọc Answer và hỏi A/AAAA riêng |
| TCP port mở nghĩa HTTPS hoạt động | TCP chỉ xác nhận kết nối transport | Kiểm tra TLS, HTTP và logic nghiệp vụ |
| UDP không phản hồi nghĩa port đóng | UDP không có handshake; ICMP có thể bị lọc | Capture hai đầu và kiểm tra listener/app |
| HTTP 401 là lỗi mạng | Request đã đến thành phần trả HTTP response | Kiểm tra authentication |
| HTTP 502 chắc chắn là lỗi client | Gateway có thể không kết nối được backend | Kiểm tra proxy-to-upstream path và backend |
| Một hop traceroute không trả lời nghĩa tuyến đứt | Router có thể lọc ICMP nhưng vẫn forward | Quan sát các hop sau và kiểm tra đích |
| Đổi DNS ngay khi gặp timeout | Timeout có thể ở route, transport hoặc app | Xác định lớp trước khi thay cấu hình |
| Dùng IP literal rồi bỏ hostname/SNI | Virtual host có thể trả certificate hoặc site khác | Dùng `--resolve` để giữ Host/SNI khi kiểm tra |

## 16. Tự kiểm tra

1. **`dig` trả NXDOMAIN.** Resolver đã phản hồi; kiểm tra tên, zone và record thay vì bắt đầu bằng TCP port.
2. **DNS trả NOERROR nhưng Answer rỗng cho A.** Có thể là NODATA; kiểm tra AAAA, CNAME và record type ứng dụng cần.
3. **Route đến IP đích không tồn tại.** Điều tra IP layer, subnet, gateway, VPN hoặc policy routing.
4. **Ping thất bại nhưng `nc -vz host 443` thành công.** ICMP có thể bị chặn; TCP port vẫn reachable.
5. **SYN lặp lại mà không có SYN-ACK hoặc RST.** Nghi ngờ packet/response bị drop, firewall hoặc đường về; capture hai đầu để khoanh vùng.
6. **Server trả RST ngay khi client connect.** Kiểm tra listener, bind address, port và firewall reject.
7. **TCP handshake thành công nhưng TLS báo hostname mismatch.** Transport đã hoạt động; kiểm tra SNI và certificate SAN.
8. **HTTPS trả 403.** Request đã đến thành phần trả HTTP response; kiểm tra authorization, policy và quyền.
9. **UDP datagram đến server interface nhưng không có response.** Kiểm tra socket binding, receive queue, parser, authentication và logic ứng dụng.
10. **Request nhỏ thành công nhưng payload lớn bị treo.** Kiểm tra PMTU, fragmentation, ICMP Packet Too Big/Fragmentation Needed và tunnel overhead.

## 17. Ghi nhớ

Chẩn đoán theo lớp giúp tránh thay đổi sai thành phần. DNS trả lời câu hỏi hostname ánh xạ đến đâu; IP trả lời packet có route và đi đến next-hop/đích không; TCP/UDP trả lời dữ liệu có đến đúng socket/port theo đặc tính transport không; giao thức ứng dụng trả lời peer có hiểu và xử lý request không.

Dùng `dig`/`nslookup` cho DNS, `ip route`/`ping`/`traceroute` cho IP, `nc`/`Test-NetConnection`/`ss` và packet capture cho transport, rồi dùng `curl`/`openssl` cùng log ứng dụng cho TLS và protocol. Luôn ghép kết quả ở nhiều điểm và phân biệt timeout, reject, protocol error cùng status nghiệp vụ. Một kết nối TCP thành công không chứng minh ứng dụng khỏe; một ping thất bại không chứng minh route hỏng; một UDP timeout không chỉ ra chính xác packet đã mất ở đâu.
