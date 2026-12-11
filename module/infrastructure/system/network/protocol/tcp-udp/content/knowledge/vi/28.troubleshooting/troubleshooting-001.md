# Connection Refused và kiểm tra cổng lắng nghe

Lỗi **Connection Refused** thường xuất hiện khi client cố mở kết nối TCP đến một địa chỉ và port nhưng phía đích chủ động từ chối kết nối. Trường hợp phổ biến nhất là máy đích có thể truy cập được, nhưng không có tiến trình nào đang lắng nghe trên đúng địa chỉ IP và port đó. TCP stack thường trả về một segment RST để từ chối SYN; ứng dụng client nhận lỗi như ECONNREFUSED trên Unix-like systems hoặc WSAECONNREFUSED trên Windows.

Tuy nhiên, “không có server lắng nghe” không phải nguyên nhân duy nhất. Firewall có thể chủ động REJECT bằng TCP reset, dịch vụ có thể chỉ bind vào loopback hoặc một địa chỉ IP khác, container có thể chưa publish port, hoặc client đang kết nối nhầm địa chỉ/port. Cũng cần phân biệt Connection Refused với timeout: firewall DROP hoặc packet bị mất thường khiến client chờ rồi hết thời gian, trong khi RST hoặc một phản hồi từ chối thường làm lỗi xuất hiện nhanh.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này hướng dẫn kiểm tra listener từ hệ điều hành đến packet capture. Sau bài học, bạn có thể xác định tiến trình sở hữu port, kiểm tra bind/listen, phân biệt RST với timeout, kiểm tra IPv4/IPv6 và NAT/container port mapping, rồi xác nhận nguyên nhân bằng tcpdump hoặc công cụ tương đương trên Windows.

## 1. Connection Refused xảy ra ở giai đoạn nào?

TCP cần thiết lập kết nối trước khi trao đổi dữ liệu ứng dụng. Client gửi SYN đến địa chỉ IP và port đích. Nếu đích có socket ở trạng thái LISTEN trên địa chỉ/port phù hợp, TCP stack có thể trả SYN-ACK. Nếu không có listener phù hợp, TCP stack thường trả RST để từ chối kết nối.

~~~text
Trường hợp có listener:

Client                         Server
  |                               |
  |------------- SYN ------------>|
  |<---------- SYN, ACK -----------|
  |------------- ACK ------------>|
  |                               |
  |        Kết nối được mở         |

Trường hợp không có listener:

Client                         Server
  |                               |
  |------------- SYN ------------>|
  |<------------- RST -------------|
  |                               |
  |     connect() báo lỗi          |
~~~

RST là segment TCP có cờ Reset. Nó kết thúc nỗ lực thiết lập kết nối hiện tại. Client thường không cần đợi hết timeout để biết rằng kết nối bị từ chối.

Trên Linux/macOS, lời gọi connect() thường trả lỗi ECONNREFUSED. Trên Windows Winsock, mã lỗi thường là WSAECONNREFUSED. Ngôn ngữ lập trình có thể bọc các lỗi này trong exception hoặc thông báo riêng, nhưng nguyên nhân tầng socket tương tự.

## 2. Phân biệt Refused, Timeout và No Route

Các lỗi kết nối có thể trông giống nhau ở giao diện người dùng nhưng chỉ ra những trạng thái mạng khác nhau:

| Triệu chứng | Hành vi thường thấy | Hướng điều tra đầu tiên |
|---|---|---|
| Connection Refused | Nhận RST hoặc phản hồi từ chối nhanh; connect trả ECONNREFUSED | Listener, bind address/port, firewall REJECT |
| Connection Timed Out | Không nhận phản hồi phù hợp trong thời gian chờ | Firewall DROP, packet loss, route, host không phản hồi |
| No route to host / Network unreachable | Local stack hoặc router báo không có đường đi | Routing table, gateway, subnet, interface |
| Host unreachable | Có thông báo không thể tới host hoặc lỗi từ neighbor/routing | ARP/ND, gateway, VLAN, route |
| Connection reset | Kết nối đã hoặc đang được thiết lập rồi nhận RST | Process đóng socket, middlebox reset, ứng dụng hoặc trạng thái kết nối |
| TLS/protocol error | TCP đã kết nối nhưng trao đổi tầng ứng dụng thất bại | TLS, certificate, protocol mismatch, proxy |

Firewall có thể được cấu hình DROP hoặc REJECT. DROP âm thầm bỏ packet nên client thường timeout. REJECT có thể gửi TCP RST hoặc ICMP error, khiến client nhận lỗi nhanh. Do đó, một RST không chứng minh tuyệt đối rằng máy chủ không có listener; cần xác định packet RST được tạo ở host đích hay bởi middlebox.

Một lỗi TLS sau khi TCP handshake hoàn tất cũng không phải Connection Refused. Nếu client đã gửi dữ liệu TLS ClientHello, kết nối TCP đã được mở; hãy điều tra TLS version, certificate, SNI, proxy hoặc cấu hình dịch vụ.

## 3. Cổng lắng nghe là gì?

Một server TCP thường thực hiện các bước:

1. Tạo socket với địa chỉ family phù hợp (IPv4 hoặc IPv6).
2. Bind socket vào địa chỉ local và port.
3. Gọi listen() để chuyển socket thành listening socket.
4. Chờ kết nối mới bằng accept() hoặc event loop.
5. Xử lý dữ liệu trên connected socket được accept.

~~~text
socket()
   |
   v
bind(address, port)
   |
   v
listen(backlog)
   |
   v
accept() / readiness event
   |
   v
connected socket
   |
   v
recv() / send()
~~~

Một tiến trình đang chạy chưa chắc đã lắng nghe trên port mà client cần. Ví dụ web server có thể đang hoạt động nhưng chỉ bind vào port 8080 trong khi client kết nối port 80. Hoặc server bind vào 127.0.0.1 nên chỉ nhận kết nối từ chính máy đó, không nhận từ máy khác.

UDP khác TCP ở điểm không có trạng thái LISTEN và handshake TCP. Ứng dụng UDP thường tạo socket rồi bind vào địa chỉ/port để nhận datagram. Kiểm tra “UDP port đang mở” cần hiểu theo nghĩa socket đã bind và ứng dụng đang nhận dữ liệu; không thể dùng TCP SYN/RST để kiểm tra UDP.

## 4. Kiểm tra listener trên Linux

Lệnh ss là cách nhanh để xem socket đang lắng nghe:

~~~bash
# Liệt kê các TCP listening socket, không phân giải tên
sudo ss -lnt

# Hiển thị tiến trình sở hữu socket
sudo ss -lntp

# Kiểm tra riêng local port 8080
sudo ss -lntp 'sport = :8080'

# Xem cả UDP socket đã bind
sudo ss -lunp
~~~

Các cột thường cần đọc:

- Local Address:Port: địa chỉ và port mà socket bind.
- Peer Address:Port: địa chỉ peer; với listener thường là địa chỉ chưa xác định.
- State: LISTEN cho TCP listening socket.
- Process: tiến trình sở hữu socket nếu có đủ quyền xem.

Ví dụ:

~~~text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:* users:(("api-server",pid=2450,fd=7))
~~~

Đầu ra trên cho thấy tiến trình api-server đang lắng nghe port 8080 trên mọi địa chỉ IPv4 local. Nếu kết quả chỉ là:

~~~text
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:*
~~~

listener chỉ bind vào loopback IPv4. Client từ máy khác kết nối đến địa chỉ LAN của server sẽ không khớp listener này.

Có thể dùng lsof để tìm tiến trình:

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Netstat vẫn có trên nhiều hệ thống:

~~~bash
sudo netstat -lntp
~~~

Trên Linux hiện đại, ss thường được ưu tiên. Nếu không thấy tên process, có thể cần quyền phù hợp hoặc socket nằm trong network namespace khác.

## 5. Kiểm tra listener trên Windows

PowerShell có thể liệt kê TCP listening endpoint:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Tra tiến trình sở hữu port:

~~~powershell
$listener = Get-NetTCPConnection -State Listen -LocalPort 8080
$listener | ForEach-Object { Get-Process -Id $_.OwningProcess }
~~~

Hoặc dùng netstat:

~~~powershell
netstat -ano -p tcp | findstr ":8080"
~~~

Cột cuối của netstat là PID. Dùng Get-Process để xem tên tiến trình tương ứng. Nếu chỉ có quyền người dùng thông thường, một số thông tin process hoặc socket hệ thống có thể không hiển thị đầy đủ.

Kiểm tra UDP endpoint:

~~~powershell
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

UDP endpoint cho biết socket đã bind vào port, nhưng không chứng minh ứng dụng xử lý datagram đúng hoặc peer có thể gửi qua firewall.

## 6. Kiểm tra địa chỉ bind: loopback, wildcard và địa chỉ cụ thể

Một lỗi cấu hình phổ biến là server bind vào địa chỉ khác với địa chỉ mà client sử dụng.

| Địa chỉ bind | Ý nghĩa |
|---|---|
| 127.0.0.1 | Chỉ nhận kết nối IPv4 từ loopback của chính host |
| 0.0.0.0 | Nhận trên mọi địa chỉ IPv4 local phù hợp |
| ::1 | Chỉ nhận kết nối IPv6 loopback |
| :: | Wildcard IPv6; có thể nhận cả IPv4-mapped traffic tùy IPV6_V6ONLY và hệ điều hành |
| 192.0.2.10 | Chỉ nhận trên địa chỉ IPv4 cụ thể đó |
| 2001:db8::10 | Chỉ nhận trên địa chỉ IPv6 cụ thể đó |

Ví dụ:

- Server bind 127.0.0.1:9000; client trên máy khác gọi 192.0.2.10:9000: không khớp listener.
- Server bind 192.0.2.10:9000; client gọi một địa chỉ IP khác của cùng host: có thể không khớp listener.
- Server chỉ mở IPv6 trên ::1; client kết nối 127.0.0.1:9000: có thể bị từ chối vì không có listener IPv4.

Đừng mặc định bind :: luôn nhận IPv4. Trên một số hệ thống, socket IPv6 wildcard có thể nhận IPv4-mapped connection; trên hệ thống khác hoặc khi IPV6_V6ONLY bật, IPv4 cần socket riêng. Hãy kiểm tra cấu hình thực tế bằng ss/netstat và thử riêng IPv4/IPv6.

## 7. Kiểm tra từ client bằng công cụ đơn giản

### netcat (nc)

Trên Linux/macOS, nc có thể thử mở TCP connection:

~~~bash
# Kiểm tra TCP port 8080 trên localhost
nc -vz -w 3 127.0.0.1 8080

# Kiểm tra địa chỉ server từ máy khác
nc -vz -w 3 192.0.2.10 8080

# Ép thử IPv6
nc -6 -vz -w 3 2001:db8::10 8080
~~~

Các phiên bản netcat có khác biệt về tùy chọn; hãy kiểm tra nc -h nếu cú pháp không được hỗ trợ. Kết quả “succeeded” chỉ cho biết TCP handshake thành công, không chứng minh HTTP hoặc giao thức ứng dụng hoạt động đúng.

### curl

Với HTTP service:

~~~bash
curl -v --connect-timeout 3 http://192.0.2.10:8080/
~~~

curl phân biệt lỗi kết nối với lỗi HTTP sau khi kết nối. Nếu TCP được mở nhưng server trả HTTP 404, 401 hoặc 500, đó không phải Connection Refused.

### PowerShell Test-NetConnection

Trên Windows:

~~~powershell
Test-NetConnection -ComputerName 192.0.2.10 -Port 8080 -InformationLevel Detailed
~~~

Trường TcpTestSucceeded cho biết TCP connect test có thành công hay không. Nếu False, hãy xem RemoteAddress, SourceAddress, route và kiểm tra listener/firewall ở phía server.

Test-NetConnection kiểm tra TCP, không kiểm tra UDP. Với UDP, cần gửi một datagram phù hợp với giao thức ứng dụng và xác minh phản hồi hoặc quan sát tại server.

## 8. Kiểm tra firewall: DROP và REJECT

Firewall có thể quyết định packet đến một port theo nhiều cách:

- ACCEPT: cho phép packet đi tiếp.
- DROP: loại packet im lặng.
- REJECT: loại packet và gửi phản hồi từ chối, ví dụ TCP reset hoặc ICMP error.

Điều này tạo ra hai kiểu triệu chứng:

~~~text
Firewall DROP:
Client -- SYN --> Firewall --X--> Server
Client chờ SYN-ACK hoặc RST, sau đó timeout.

Firewall REJECT bằng TCP reset:
Client -- SYN --> Firewall
Client <-- RST -- Firewall
connect() báo Connection Refused nhanh.
~~~

Trên Linux, nếu dùng nftables, có thể xem ruleset:

~~~bash
sudo nft list ruleset
~~~

Nếu hệ thống dùng iptables:

~~~bash
sudo iptables -S
sudo iptables -L -n -v
~~~

Trên Windows, có thể xem các rule firewall liên quan trong Windows Defender Firewall with Advanced Security hoặc PowerShell:

~~~powershell
Get-NetFirewallProfile
Get-NetFirewallRule -Enabled True -Direction Inbound |
  Select-Object DisplayName, Action, Profile
~~~

Không nên tắt toàn bộ firewall để thử một port trên môi trường đang hoạt động. Hãy xác định rule cụ thể, kiểm tra log và chỉ thử thay đổi có phạm vi rõ ràng theo quy trình vận hành.

## 9. Connection Refused có thể đến từ middlebox

RST quan sát ở client có thể được tạo bởi:

1. TCP stack của host đích khi không có listener phù hợp.
2. Firewall hoặc router được cấu hình REJECT.
3. Load balancer, proxy hoặc NAT gateway khi không có backend/port mapping phù hợp.
4. Một thiết bị bảo mật chặn kết nối theo chính sách.

Để phân biệt, cần bắt packet ở nhiều điểm:

- Client: thấy SYN đi ra và RST quay về.
- Server: xác nhận SYN có đến server không; server có gửi RST không.
- Firewall/load balancer: kiểm tra log rule hoặc backend health.

Nếu client thấy RST nhưng server không thấy SYN, hoặc server không gửi RST, có khả năng middlebox tạo phản hồi. TTL, MAC address và packet timing có thể cung cấp manh mối, nhưng không đủ để kết luận một mình.

## 10. Container và port mapping

Một service chạy trong container có thể lắng nghe port bên trong container nhưng không được publish ra host. Ví dụ ứng dụng bind 0.0.0.0:8080 trong container, nhưng lệnh chạy container không publish port 8080 thì client từ bên ngoài host có thể không kết nối được qua host:8080.

Kiểm tra Docker:

~~~bash
# Xem container và port mapping
docker ps
docker port <container-name>

# Xem socket listener bên trong container nếu image có ss
docker exec <container-name> ss -lntp
~~~

Phân biệt:

- Container process đang chạy.
- Ứng dụng đã bind/listen trong network namespace của container.
- Port đã được publish hoặc route từ host đến container.
- Firewall host và network policy cho phép traffic.

Trong Kubernetes, Service port, targetPort, EndpointSlice, Pod readiness và NetworkPolicy đều có thể ảnh hưởng. Một Service không có endpoint sẵn sàng có thể dẫn đến hành vi khác nhau tùy kube-proxy, CNI và loại Service; không nên mặc định mọi trường hợp sẽ trả cùng một kiểu RST.

## 11. NAT và port forwarding

Khi client kết nối đến public IP của router, NAT cần có quy tắc chuyển tiếp public port đến private IP/port của server. Nếu mapping sai hoặc không tồn tại, kết quả phụ thuộc thiết bị: drop, reject hoặc chuyển đến dịch vụ khác.

Kiểm tra theo thứ tự:

1. Server có listener trên private IP/port không?
2. Host firewall có cho phép inbound traffic không?
3. Router/NAT có port forwarding đúng private IP và port không?
4. Public IP có thực sự thuộc router đang kiểm tra không?
5. Có double NAT hoặc CGNAT ở phía ISP không?
6. Có hairpin NAT khi client truy cập public IP từ cùng LAN không?

Nếu truy cập bằng private IP thành công nhưng public IP thất bại từ mạng ngoài, điều tra NAT/firewall/ISP. Nếu truy cập public IP thất bại chỉ từ cùng LAN, kiểm tra hairpin NAT hoặc dùng private address khi ở nội bộ.

## 12. UDP khác TCP ở lỗi “port không mở”

UDP không có handshake. Một lần sendto() có thể thành công dù phía đích không có ứng dụng bind port tương ứng, vì local kernel chỉ biết gửi datagram ra mạng; nó không chờ ACK từ peer.

Nếu UDP datagram đến một host nhưng không có socket phù hợp, host có thể gửi ICMP Destination Unreachable, Port Unreachable (IPv4) hoặc ICMPv6 Destination Unreachable, Port Unreachable. Ứng dụng gửi có thể nhận lỗi đồng bộ hoặc bất đồng bộ tùy hệ điều hành, API và thời điểm đọc socket. Một số firewall có thể chặn ICMP, khiến sender không biết port không có listener.

| TCP | UDP |
|---|---|
| connect() thực hiện handshake | Không có handshake UDP |
| Không có listener thường dẫn đến RST và ECONNREFUSED | Không có socket phù hợp có thể dẫn đến ICMP Port Unreachable |
| Client thường biết kết quả ngay khi connect | sendto() thành công không chứng minh peer nhận |
| ss -lnt kiểm tra TCP LISTEN | ss -lun kiểm tra UDP socket đã bind |

Trên UDP, gọi connect() cho UDP socket chỉ đặt peer mặc định và lọc datagram theo peer đó; nó không gửi TCP handshake và không xác nhận server đang hoạt động. Lỗi ICMP có thể được chuyển đến socket sau đó, nhưng chi tiết phụ thuộc nền tảng.

## 13. Dùng tcpdump để xác nhận RST

Trên Linux, có thể bắt TCP SYN và RST đến/đi từ host:

~~~bash
# Xem handshake và reset giữa hai host
sudo tcpdump -ni eth0 -nn -tttt 'host 192.0.2.10 and host 192.0.2.20 and tcp'

# Chỉ xem TCP RST
sudo tcpdump -ni eth0 -nn 'tcp[tcpflags] & tcp-rst != 0'

# Xem SYN và SYN-ACK
sudo tcpdump -ni eth0 -nn 'tcp[tcpflags] & (tcp-syn|tcp-ack) != 0'
~~~

Một mẫu thường thấy khi không có listener:

~~~text
client.53000 > server.8080: Flags [S]
server.8080 > client.53000: Flags [R.]
~~~

RST có thể được gửi với ACK tùy trạng thái và quy tắc TCP. Cách hiển thị cờ phụ thuộc phiên bản tcpdump. Hãy đọc source/destination, port, sequence/acknowledgment và timestamp để ghép packet.

Nếu bắt ở server:

- Thấy SYN đến và RST đi: server host hoặc thành phần local có thể từ chối.
- Không thấy SYN đến: điều tra route, firewall, NAT hoặc capture sai interface.
- Thấy SYN đến, không thấy RST/SYN-ACK đi: kiểm tra host firewall, TCP stack, overload hoặc capture point.

## 14. Dùng tcpdump để kiểm tra UDP Port Unreachable

Bắt UDP và ICMP cùng lúc:

~~~bash
sudo tcpdump -ni eth0 -nn -vv '(udp or icmp or icmp6)'
~~~

Nếu sender gửi UDP đến port không có socket, có thể thấy ICMP Port Unreachable quay về. Tuy nhiên, không thấy ICMP không chứng minh port đang mở: firewall có thể lọc ICMP, host có thể giới hạn tốc độ ICMP hoặc packet có thể mất trên đường.

UDP service nên có health check ở tầng ứng dụng, ví dụ gửi một request hợp lệ và xác minh response theo giao thức. Một datagram tùy ý có thể bị server bỏ qua mà không phản hồi, ngay cả khi socket đang bind.

## 15. Các nguyên nhân ứng dụng và cấu hình thường gặp

Khi không thấy listener đúng port, kiểm tra:

- Ứng dụng chưa khởi động hoặc đã crash.
- Ứng dụng khởi động lỗi vì thiếu cấu hình, secret, certificate hoặc dependency.
- Server bind sai port do biến môi trường hoặc cấu hình deploy.
- Port đang được tiến trình khác sử dụng; bind() có thể báo EADDRINUSE.
- Ứng dụng không có quyền bind một số port đặc quyền trên Unix-like systems; bind() có thể báo EACCES.
- Server bind vào IP không còn được gán cho host; bind() có thể báo EADDRNOTAVAIL.
- Ứng dụng chỉ bind loopback hoặc chỉ một address family.
- Process đã bind nhưng chưa gọi listen() cho TCP.
- Container port chưa publish hoặc Service không trỏ đến endpoint.
- Proxy/load balancer chưa có backend healthy.

Hãy kiểm tra log khởi động của ứng dụng và kết quả bind/listen, thay vì chỉ nhìn trạng thái process. Một process có thể sống nhưng listener đã đóng hoặc chưa được tạo.

## 16. Backlog đầy có phải Connection Refused?

TCP listen backlog giới hạn số kết nối đang chờ được accept hoặc hoàn tất theo cách triển khai. Nếu ứng dụng không gọi accept() kịp, hàng đợi có thể đầy. Hệ điều hành có thể drop SYN, trì hoãn phản hồi hoặc xử lý theo chính sách riêng; client thường thấy retransmission hoặc timeout, không nhất thiết nhận RST ngay.

Đây là lý do cần phân biệt:

- Không có listener: thường RST nhanh.
- Listener có nhưng ứng dụng quá tải: có thể tăng SYN retry, accept queue overflow, timeout hoặc lỗi phụ thuộc kernel/cấu hình.
- Firewall REJECT: có thể RST nhanh dù listener tồn tại.

Trên Linux, ss -lnt có thể hiển thị Recv-Q và Send-Q của listener. Các bộ đếm TCP và log kernel có thể giúp phát hiện overflow. Hãy kiểm tra khả năng accept, CPU và thời gian xử lý ứng dụng trước khi chỉ tăng backlog.

## 17. Quy trình xử lý Connection Refused

Khi client báo Connection Refused, làm theo trình tự:

1. **Xác nhận đích:** kiểm tra hostname phân giải ra IP nào, port nào và client đang dùng IPv4 hay IPv6.
2. **Kiểm tra listener trên server:** dùng ss -lntp hoặc Get-NetTCPConnection -State Listen.
3. **Kiểm tra địa chỉ bind:** xác định listener bind loopback, wildcard hay IP cụ thể.
4. **Xác định tiến trình:** kiểm tra PID, log khởi động và cấu hình port của ứng dụng.
5. **Thử từ server local:** dùng nc hoặc curl tới 127.0.0.1, ::1 và địa chỉ LAN phù hợp.
6. **Thử từ client:** dùng nc -vz hoặc Test-NetConnection đến đúng IP/port.
7. **Kiểm tra firewall:** phân biệt DROP và REJECT; kiểm tra cả host firewall và middlebox.
8. **Kiểm tra NAT/container:** xác nhận publish port, forwarding, service endpoint và network namespace.
9. **Bắt packet hai đầu:** xem SYN có đến server không, RST phát sinh ở đâu và phản hồi có quay lại client không.
10. **Kiểm tra tầng ứng dụng:** nếu TCP handshake thành công, chuyển sang điều tra TLS, HTTP hoặc protocol cụ thể.

Ghi lại thời điểm thử nghiệm, source IP/port, destination IP/port, address family và kết quả syscall. Các thông tin này giúp đối chiếu log server và packet capture chính xác.

## 18. Bảng quyết định nhanh

| Bằng chứng | Khả năng cao | Bước kế tiếp |
|---|---|---|
| ss/Get-NetTCPConnection không thấy listener | Service chưa bind/listen hoặc sai port | Kiểm tra log, cấu hình và trạng thái service |
| Listener chỉ ở 127.0.0.1 | Bind loopback | Bind vào địa chỉ LAN hoặc wildcard nếu phù hợp |
| Local connect thành công, remote bị refused | Firewall REJECT, bind address, NAT hoặc middlebox | Bắt SYN/RST ở cả client và server |
| SYN đến server, server gửi RST | Không có listener phù hợp hoặc local reject | Kiểm tra port/address family và firewall host |
| Client nhận RST nhưng server không thấy SYN | Middlebox hoặc route khác | Kiểm tra firewall, load balancer, NAT |
| Không có RST, client timeout | DROP, loss, route hoặc server không phản hồi | Kiểm tra đường đi và capture hai đầu |
| TCP handshake thành công nhưng HTTP lỗi | Tầng ứng dụng/TLS | Kiểm tra protocol, certificate, virtual host và log app |
| UDP send thành công nhưng không có response | Chưa đủ bằng chứng port mở | Bắt UDP/ICMP và dùng health check ứng dụng |

## 19. Những nhầm lẫn thường gặp

- **Connection Refused không đồng nghĩa server host không hoạt động.** Host có thể reachable nhưng port không có listener.
- **Process đang chạy không có nghĩa port đang LISTEN.** Kiểm tra socket và PID sở hữu port.
- **Bind 127.0.0.1 không nhận kết nối từ máy khác.** Cần bind đúng địa chỉ hoặc wildcard theo yêu cầu.
- **0.0.0.0 và :: không hoàn toàn tương đương.** Hành vi IPv4-mapped của IPv6 wildcard phụ thuộc IPV6_V6ONLY và nền tảng.
- **RST không luôn được tạo bởi server ứng dụng.** Firewall hoặc middlebox có thể REJECT bằng reset.
- **Timeout khác Refused.** DROP và mất packet thường chờ hết timeout; RST thường làm connect thất bại nhanh.
- **UDP không có TCP LISTEN hoặc handshake.** Kiểm tra socket bind và phản hồi tầng ứng dụng.
- **UDP sendto() thành công không chứng minh peer có port mở.** ICMP Port Unreachable có thể bị chặn hoặc đến bất đồng bộ.
- **MSS và TCP handshake không kiểm tra ứng dụng đã sẵn sàng.** TCP listener có thể accept rồi ứng dụng vẫn lỗi ở tầng cao hơn.
- **Một phép thử từ localhost chưa xác nhận NAT/firewall từ bên ngoài.** Phải kiểm tra từ đúng mạng và điểm quan sát.

## Tự kiểm tra

1. Client gửi TCP SYN và nhận RST ngay. Nguyên nhân phổ biến nhất ở server là gì?
2. Vì sao bind vào 127.0.0.1 khiến client ở máy khác không kết nối được?
3. Lệnh ss nào giúp xem tiến trình đang LISTEN trên TCP port 8080?
4. Firewall DROP và REJECT khác nhau thế nào đối với triệu chứng client?
5. Client nhận RST nhưng server không thấy SYN đến. Nên điều tra thành phần nào?
6. Vì sao sendto() UDP thành công không chứng minh server đang bind port?
7. TCP handshake thành công nhưng curl báo lỗi TLS. Vì sao đây không phải Connection Refused?
8. Nếu local connect thành công nhưng remote connect bị refused, cần kiểm tra những điểm nào?

**Gợi ý trả lời:** (1) Không có TCP listener phù hợp trên địa chỉ/port đích; cũng cần loại trừ firewall REJECT. (2) 127.0.0.1 chỉ là loopback của chính host, không nhận packet từ interface mạng bên ngoài. (3) ss -lntp 'sport = :8080'. (4) DROP im lặng thường dẫn đến timeout; REJECT có thể gửi RST/ICMP khiến lỗi xuất hiện nhanh. (5) Firewall, NAT, load balancer hoặc route/middlebox nằm trước server. (6) UDP không có handshake; local kernel chỉ chấp nhận datagram để gửi, còn ICMP Port Unreachable có thể bị lọc hoặc báo bất đồng bộ. (7) TCP đã thiết lập; lỗi xảy ra sau đó ở TLS/application layer. (8) Kiểm tra bind address, host firewall, route, NAT/port forwarding, container mapping và packet capture ở hai đầu.
