# NAT và biến đổi địa chỉ, cổng của luồng

NAT (Network Address Translation) là cơ chế middlebox thay đổi một hoặc nhiều trường địa chỉ IP trong gói tin khi chuyển tiếp giữa các mạng. Với NAPT (Network Address and Port Translation), thiết bị còn thay đổi cổng TCP hoặc UDP để nhiều thiết bị dùng chung một địa chỉ IPv4 công cộng. Nhờ đó, các máy trong mạng riêng có thể giao tiếp với Internet dù địa chỉ nội bộ không được định tuyến công khai.

Khi một gói đi qua NAT, thiết bị thường tạo hoặc tra cứu một bản ghi ánh xạ giữa thông tin phía trong và phía ngoài. Gói phản hồi được dịch ngược dựa trên bản ghi đó để quay về đúng máy và socket ban đầu. NAT vì vậy tác động tới địa chỉ, cổng, checksum và trạng thái luồng; nó cũng có thể ảnh hưởng đến kết nối TCP, datagram UDP, khả năng nhận kết nối từ bên ngoài và việc chẩn đoán sự cố.

Bài học này giải thích cách NAT biến đổi địa chỉ và cổng, cách thiết bị duy trì mapping cho TCP/UDP, các kiểu SNAT/DNAT, port forwarding, hairpin NAT và những dấu hiệu cần kiểm tra khi lưu lượng không đi qua được middlebox.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích NAT, NAPT/PAT và lý do nhiều máy có thể dùng chung một địa chỉ IPv4 công cộng.
- Theo dõi sự thay đổi source/destination IP và port qua một thiết bị NAT.
- Phân biệt SNAT, DNAT, static NAT, dynamic NAT và port forwarding.
- Mô tả connection tracking và mapping timeout cho TCP và UDP.
- Giải thích vì sao NAT phải cập nhật checksum và xử lý các trường hợp IP fragmentation.
- Phân biệt chức năng dịch địa chỉ với chính sách firewall/filtering.
- Nhận biết hairpin NAT, double NAT và CGNAT.
- Dùng packet capture và bảng conntrack để chẩn đoán mapping, port exhaustion và luồng bị drop.

## 1. Vì sao cần NAT?

IPv4 có không gian địa chỉ hữu hạn. Mạng nội bộ thường sử dụng địa chỉ private không được định tuyến trực tiếp trên Internet. Ba dải địa chỉ private phổ biến theo RFC 1918 là:

| Dải IPv4 | Phạm vi |
|---|---|
| 10.0.0.0/8 | 10.0.0.0 đến 10.255.255.255 |
| 172.16.0.0/12 | 172.16.0.0 đến 172.31.255.255 |
| 192.168.0.0/16 | 192.168.0.0 đến 192.168.255.255 |

Một router biên có thể cho nhiều máy dùng chung một địa chỉ public. Khi mỗi máy mở một luồng TCP hoặc UDP ra ngoài, router dịch địa chỉ nguồn và thường cả cổng nguồn để tạo mapping riêng.

Ví dụ:

- Laptop có địa chỉ **192.168.1.10** mở kết nối TCP từ cổng nguồn **51514**.
- Router có địa chỉ public **203.0.113.7**.
- Máy chủ đích là **198.51.100.20:443**.
- NAT có thể đổi source tuple từ **192.168.1.10:51514** thành **203.0.113.7:40001**.

Các địa chỉ 203.0.113.0/24 và 198.51.100.0/24 trong ví dụ thuộc dải dành cho tài liệu, không phải địa chỉ Internet để triển khai thật.

NAT không làm cho địa chỉ private trở thành địa chỉ public có thể định tuyến. Nó dịch thông tin gói tại ranh giới mạng và giữ trạng thái để các gói phản hồi được chuyển về đúng endpoint nội bộ.

## 2. NAT, NAPT và PAT

Các thuật ngữ thường được dùng gần nghĩa nhau nhưng có khác biệt:

- **NAT:** thuật ngữ chung cho việc dịch địa chỉ IP nguồn hoặc đích.
- **Basic NAT:** dịch địa chỉ IP; trong mô hình đơn giản, mapping có thể là một địa chỉ trong tương ứng một địa chỉ ngoài.
- **NAPT:** dịch địa chỉ mạng và cổng transport. Một địa chỉ public có thể phục vụ nhiều endpoint nội bộ nhờ các cổng được ánh xạ khác nhau.
- **PAT (Port Address Translation):** tên thường gặp trong sản phẩm mạng để mô tả việc dịch cổng, thường là NAPT.

Trong mạng gia đình, khi nói “router NAT”, thường người ta đang nói tới NAPT: nhiều máy private dùng chung một địa chỉ IPv4 public và được phân biệt bằng các cổng ngoài.

Mapping thường gắn với giao thức và một phần hoặc toàn bộ thông tin của luồng. Một cách biểu diễn phổ biến để nhận diện luồng là 5-tuple:

1. Source IP.
2. Source port.
3. Destination IP.
4. Destination port.
5. Transport protocol, chẳng hạn TCP hoặc UDP.

NAT có thể dùng chính sách mapping và filtering khác nhau; không phải thiết bị nào cũng dùng cùng một khóa hoặc cùng hành vi cho mọi giao thức.

## 3. Một luồng đi qua NAPT thay đổi như thế nào?

Xét laptop trong mạng riêng mở kết nối HTTPS tới máy chủ bên ngoài.

~~~text
Mạng riêng                         NAT router                       Internet
192.168.1.10                       203.0.113.7                       198.51.100.20
    |                                  |                                  |
    | TCP SYN                          |                                  |
    | 192.168.1.10:51514               |                                  |
    | -> 198.51.100.20:443             |                                  |
    |--------------------------------->|                                  |
    |                                  | tạo mapping                      |
    |                                  |                                  |
    |                                  | TCP SYN                          |
    |                                  | 203.0.113.7:40001                |
    |                                  | -> 198.51.100.20:443             |
    |                                  |--------------------------------->|
    |                                  |                                  |
    |                                  | TCP SYN-ACK                      |
    |                                  | 198.51.100.20:443                |
    |                                  | -> 203.0.113.7:40001             |
    |                                  |<---------------------------------|
    |                                  | tra mapping và dịch ngược         |
    | TCP SYN-ACK                      |                                  |
    | 198.51.100.20:443                |                                  |
    | -> 192.168.1.10:51514            |                                  |
    |<---------------------------------|                                  |
~~~

Bảng mapping minh họa:

| Vị trí quan sát | Source | Destination |
|---|---|---|
| Phía LAN trước NAT | 192.168.1.10:51514 | 198.51.100.20:443 |
| Phía WAN sau NAT | 203.0.113.7:40001 | 198.51.100.20:443 |
| Gói phản hồi phía WAN | 198.51.100.20:443 | 203.0.113.7:40001 |
| Gói phản hồi phía LAN sau dịch ngược | 198.51.100.20:443 | 192.168.1.10:51514 |

Router ghi nhớ quan hệ giữa endpoint bên trong và endpoint được biểu diễn ở phía ngoài. Khi nhận gói phản hồi có đích 203.0.113.7:40001, nó tra mapping rồi thay destination trở lại 192.168.1.10:51514.

Một kết nối khác từ máy khác có thể dùng cùng public IP nhưng được cấp cổng ngoài khác, ví dụ 203.0.113.7:40002. Việc ánh xạ cổng cho phép router phân biệt các luồng.

## 4. SNAT và DNAT

NAT thường được mô tả theo phía của địa chỉ bị thay đổi.

**SNAT (Source NAT)** thay đổi địa chỉ nguồn của gói. Đây là kiểu thường dùng khi máy trong mạng private truy cập ra Internet. NAPT kết hợp SNAT với thay đổi source port.

Ví dụ:

~~~text
Trước SNAT:
192.168.1.10:51514 -> 198.51.100.20:443

Sau SNAT:
203.0.113.7:40001 -> 198.51.100.20:443
~~~

**DNAT (Destination NAT)** thay đổi địa chỉ đích. Một trường hợp phổ biến là port forwarding: router nhận kết nối tới địa chỉ public và chuyển nó tới server nội bộ.

Ví dụ:

~~~text
Trước DNAT:
198.51.100.50:53000 -> 203.0.113.7:8443

Sau DNAT:
198.51.100.50:53000 -> 192.168.1.50:443
~~~

Ở đây router chuyển kết nối từ public port 8443 tới server nội bộ 192.168.1.50 port 443. Server có thể cần default gateway phù hợp để gói phản hồi quay lại qua cùng thiết bị NAT; nếu đường về đi qua router khác, kết nối có thể thất bại do routing bất đối xứng.

| Kiểu | Trường bị thay đổi | Trường hợp sử dụng |
|---|---|---|
| SNAT | Source IP, có thể cả source port | Máy private đi ra mạng ngoài |
| DNAT | Destination IP, có thể cả destination port | Port forwarding hoặc chuyển lưu lượng tới dịch vụ nội bộ |
| Static NAT | Mapping địa chỉ cố định | Một máy trong được gắn với địa chỉ ngoài cố định |
| Dynamic NAT | Mapping được cấp từ pool địa chỉ ngoài | Dịch một địa chỉ trong sang một địa chỉ ngoài khả dụng |
| NAPT/PAT | Địa chỉ và cổng | Nhiều endpoint private chia sẻ một public IP |

SNAT và DNAT có thể cùng xuất hiện trong một đường đi. Ví dụ, một gói được chuyển tiếp giữa hai mạng có thể bị dịch đích ở router biên rồi bị dịch nguồn ở một thiết bị khác.

## 5. Connection tracking và bảng NAT

Để dịch gói phản hồi, NAT cần nhớ mapping đã tạo. Nhiều router/firewall dùng cơ chế **connection tracking (conntrack)** để theo dõi trạng thái luồng và liên kết gói với entry tương ứng.

Một entry có thể chứa:

- Giao thức: TCP, UDP hoặc loại lưu lượng được hỗ trợ.
- Tuple ban đầu nhìn thấy ở một phía.
- Tuple sau khi dịch.
- Trạng thái hoặc thông tin theo dõi của luồng.
- Thời điểm hoạt động gần nhất và timeout.
- Bộ đếm byte/gói và thông tin liên quan tùy nền tảng.

Ví dụ khái niệm:

~~~text
Original direction:
192.168.1.10:51514 -> 198.51.100.20:443

Translated direction:
203.0.113.7:40001 -> 198.51.100.20:443

Reply direction:
198.51.100.20:443 -> 203.0.113.7:40001

Reverse translation:
198.51.100.20:443 -> 192.168.1.10:51514
~~~

NAT không nhất thiết tạo một mapping cho mọi gói. Gói đầu tiên có thể tạo entry; các gói sau tra cứu entry để áp dụng cùng phép dịch. Gói phản hồi được nhận diện bằng tuple ngược hoặc thông tin liên quan rồi dịch về endpoint nội bộ.

Conntrack cũng có thể phục vụ firewall stateful. Tuy nhiên, cần phân biệt **translation** với **filtering**: một entry NAT không tự nói rằng mọi gói inbound đều được phép. Firewall có thể dùng trạng thái conntrack để quyết định cho phép hoặc drop gói theo policy.

## 6. NAT theo dõi TCP và UDP khác nhau ra sao?

TCP có trạng thái kết nối rõ ràng hơn ở tầng transport. NAT/firewall có thể quan sát SYN, ACK, FIN và RST để ước lượng vòng đời luồng. Mapping có thể được giữ trong các trạng thái khác nhau trong và sau khi kết nối đóng. Thiết bị có thể dùng timeout riêng cho kết nối đang thiết lập, đang hoạt động, đóng hoặc chưa hoàn tất handshake.

UDP không có handshake hay trạng thái kết nối ở tầng giao thức. Tuy nhiên, NAT vẫn thường tạo mapping stateful dựa trên datagram đầu tiên và làm mới bộ định thời khi có lưu lượng phù hợp. Nếu không có gói trong một khoảng thời gian, entry UDP có thể hết hạn và bị xóa.

| Đặc điểm | TCP qua NAT | UDP qua NAT |
|---|---|---|
| Tạo mapping | Thường khi thấy gói đầu của luồng, thường là SYN outbound | Thường khi thấy datagram đầu tiên phù hợp |
| Theo dõi transport | Có thể dùng trạng thái SYN/ACK/FIN/RST | Không có handshake; chủ yếu dựa trên tuple và thời gian hoạt động |
| Timeout | Thường khác nhau theo trạng thái TCP | Thường dựa trên thời gian idle, có thể ngắn |
| Gói inbound không có mapping | Thường bị firewall/NAT policy chặn hoặc không dịch được | Thường bị chặn hoặc không có endpoint để dịch |
| Tác động khi mapping hết hạn | Kết nối có thể bị ngắt dù endpoint vẫn nghĩ socket còn mở | Datagram tiếp theo có thể không khớp mapping cũ hoặc tạo mapping mới |

Không có một giá trị timeout chuẩn áp dụng cho mọi NAT. Thời hạn phụ thuộc thiết bị, cấu hình, trạng thái luồng và chính sách nhà cung cấp. Một ứng dụng UDP cần giữ mapping qua NAT có thể gửi keepalive, nhưng phải chọn chu kỳ phù hợp và tránh tạo lưu lượng thừa. Keepalive không bảo đảm mọi middlebox trên đường đi đều giữ mapping.

## 7. Mapping, filtering và khả năng nhận kết nối từ ngoài

Hai hành vi thường bị gộp chung là mapping và filtering:

- **Mapping behavior:** NAT quyết định endpoint bên ngoài nào được dùng để biểu diễn một endpoint nội bộ khi gửi đi.
- **Filtering behavior:** NAT/firewall quyết định gói từ endpoint bên ngoài nào được phép đi ngược vào endpoint nội bộ qua mapping đó.

Một số thiết bị cho phép gói phản hồi từ nhiều địa chỉ nguồn tới cùng mapping; thiết bị khác giới hạn nguồn phản hồi theo endpoint mà máy trong đã liên lạc. Hành vi cụ thể ảnh hưởng tới peer-to-peer và NAT traversal.

Không nên suy luận rằng có mapping là bất kỳ máy nào trên Internet cũng có thể gửi vào máy trong. Firewall policy, filtering behavior, port mapping và trạng thái conntrack đều có thể ảnh hưởng.

Với một dịch vụ cần nhận kết nối mới từ Internet, các phương án thường gặp là:

- Port forwarding/DNAT trên router mà người quản trị kiểm soát.
- Static mapping hoặc địa chỉ public trực tiếp.
- Reverse proxy hoặc load balancer ở mạng có thể định tuyến.
- Cơ chế NAT traversal phù hợp với ứng dụng, có thể cần relay.

Việc mở port cần đi cùng firewall rule giới hạn nguồn, giao thức và dịch vụ được phép. NAT không phải lớp xác thực ứng dụng.

## 8. Port forwarding và hairpin NAT

**Port forwarding** tạo quy tắc DNAT cố định hoặc bán cố định. Ví dụ, mọi TCP connection tới 203.0.113.7:8443 được chuyển tới 192.168.1.50:443.

Để port forwarding hoạt động, cần kiểm tra cả chiều đi và chiều về:

1. Router nhận gói trên public IP và port đã cấu hình.
2. DNAT đổi destination thành IP/port nội bộ.
3. Firewall cho phép gói được forward.
4. Server nội bộ có dịch vụ đang listen đúng địa chỉ và port.
5. Server gửi phản hồi qua gateway có thể thực hiện dịch ngược mapping.
6. Không có ACL hoặc middlebox khác chặn đường đi.

**Hairpin NAT (NAT loopback)** xảy ra khi một client trong mạng LAN truy cập public IP của chính router để tới một server cũng nằm trong LAN. Router phải dịch gói quay vào trong, và trong một số thiết kế còn cần SNAT để đảm bảo server trả phản hồi qua router. Nếu thiếu hairpin support, client nội bộ có thể truy cập server bằng private IP nhưng không truy cập được bằng public hostname/IP.

Ví dụ:

~~~text
Client LAN: 192.168.1.10
Public service: 203.0.113.7:8443
Internal server: 192.168.1.50:443

Client -> public endpoint -> NAT loopback -> internal server
~~~

Một giải pháp thay thế là split-horizon DNS: hostname dịch vụ phân giải thành private IP khi truy vấn từ LAN và public IP khi truy vấn từ bên ngoài. Cách này tránh hairpin NAT nếu DNS và kiến trúc mạng hỗ trợ.

## 9. Double NAT và CGNAT

**Double NAT** xảy ra khi gói đi qua hai thiết bị NAT liên tiếp, ví dụ router gia đình phía sau modem/router của nhà cung cấp. Mỗi thiết bị có mapping riêng. Port forwarding có thể cần cấu hình ở cả hai lớp; nếu chỉ cấu hình router trong nhà, kết nối từ Internet có thể vẫn dừng ở thiết bị NAT phía trước.

**Carrier-Grade NAT (CGNAT)** là NAT do nhà cung cấp dịch vụ vận hành để nhiều thuê bao chia sẻ địa chỉ IPv4 public. Router gia đình có thể nhận địa chỉ WAN thuộc dải private hoặc dải shared address 100.64.0.0/10, được dành cho shared address space. Trong trường hợp này, người dùng không kiểm soát NAT ở lớp nhà mạng, nên port forwarding trên router gia đình chưa chắc cho phép kết nối inbound từ Internet.

Dấu hiệu có thể gặp:

- Địa chỉ WAN trên router khác với địa chỉ public mà dịch vụ bên ngoài nhìn thấy.
- WAN address nằm trong RFC 1918 hoặc 100.64.0.0/10.
- Port forwarding cục bộ đã đúng nhưng kết nối inbound vẫn không tới router.
- Nhiều thuê bao dùng chung public IPv4 và mapping do nhà mạng quản lý.

Các giải pháp có thể là xin public IP từ ISP, dùng IPv6 nếu hai đầu hỗ trợ, triển khai VPN/tunnel tới một endpoint công khai hoặc dùng relay/reverse proxy. Lựa chọn phụ thuộc dịch vụ, nhà cung cấp và chính sách bảo mật.

## 10. NAT sửa checksum và xử lý packet như thế nào?

Khi NAT thay đổi địa chỉ IP hoặc cổng TCP/UDP, các checksum liên quan phải được cập nhật để gói vẫn hợp lệ.

- IPv4 header checksum bao phủ header IPv4. Nếu source hoặc destination IP thay đổi, checksum header IPv4 phải được điều chỉnh.
- TCP checksum bao phủ TCP header, TCP payload và pseudo-header IP có chứa địa chỉ IP nguồn/đích. Thay địa chỉ IP hoặc port làm checksum TCP cần được cập nhật.
- UDP checksum cũng dùng pseudo-header IP và bao phủ UDP header cùng payload. NAT phải điều chỉnh checksum UDP khi thay đổi thông tin được tính vào checksum.

Với UDP/IPv4, checksum bằng 0 có nghĩa sender không sử dụng UDP checksum; trường hợp này có quy tắc riêng. Với IPv6, UDP checksum thông thường là bắt buộc, ngoại trừ một số trường hợp đặc biệt do tiêu chuẩn quy định. NAT không thể tùy ý bỏ checksum UDP IPv6.

Nếu NAT thay đổi port, nó cũng cần cập nhật checksum transport. Thiết bị có thể tính lại toàn bộ checksum hoặc dùng phép điều chỉnh checksum gia tăng.

### IP fragmentation

Một IP packet có thể bị phân mảnh thành nhiều fragment. Chỉ fragment đầu thường chứa TCP/UDP header và port; các fragment sau chỉ chứa phần payload IP tiếp theo. Điều này gây khó cho NAT/NAPT vì nó cần port để xác định mapping.

Thiết bị NAT phải liên kết các fragment cùng datagram, xử lý fragment đầu để biết transport tuple và áp dụng phép dịch địa chỉ nhất quán cho các fragment liên quan. Nếu fragment bị mất, đến sai thứ tự hoặc bị firewall drop, datagram hoàn chỉnh có thể không tới được tầng transport.

Trong chẩn đoán, đừng giả định mọi fragment đều có TCP/UDP port. Hãy kiểm tra IP identification, fragment offset, cờ MF/DF ở IPv4 hoặc extension header Fragment ở IPv6.

## 11. NAT và giao thức nhúng địa chỉ trong payload

Một số giao thức cũ hoặc giao thức ứng dụng có thể nhúng địa chỉ IP hay port trong phần payload. NAT chỉ thay đổi header IP/transport có thể không biết các trường địa chỉ được nhúng bên trong.

Ví dụ, một giao thức có thể gửi thông điệp điều khiển chứa địa chỉ IP và port mà peer cần kết nối tới. Nếu NAT thay đổi header nhưng payload vẫn chứa địa chỉ private, peer bên ngoài có thể cố kết nối tới địa chỉ không thể định tuyến.

Một **Application Layer Gateway (ALG)** có thể phân tích giao thức ứng dụng và chỉnh sửa payload để phù hợp với địa chỉ/port sau NAT. Tuy nhiên, ALG cần hiểu đúng giao thức, có thể gặp vấn đề khi payload được mã hóa hoặc khi giao thức thay đổi. Một số ứng dụng hiện đại dùng cơ chế NAT traversal riêng thay vì dựa vào ALG.

Không nên mặc định rằng mọi NAT đều cần ALG hoặc ALG luôn giúp ích. ALG sai cấu hình có thể làm hỏng phiên; khi điều tra, hãy kiểm tra liệu thiết bị có bật helper cho giao thức liên quan hay không.

## 12. NAT traversal cho ứng dụng UDP

Ứng dụng peer-to-peer dùng UDP có thể cần hai endpoint phía sau NAT trao đổi trực tiếp. Do mapping và filtering phụ thuộc thiết bị, chỉ biết địa chỉ private của peer là chưa đủ.

Các cơ chế phổ biến:

- **STUN:** giúp endpoint khám phá địa chỉ IP/port public mà server STUN quan sát được và thu thập thông tin candidate.
- **ICE:** thử các cặp candidate và kiểm tra đường truyền để tìm tuyến peer-to-peer khả dụng.
- **TURN:** cung cấp relay khi hai endpoint không thể thiết lập đường trực tiếp.
- **UDP hole punching:** hai endpoint gửi datagram ra ngoài gần cùng thời điểm để tạo mapping; thành công phụ thuộc loại NAT, filtering và đường mạng.

Không có kỹ thuật nào bảo đảm xuyên qua mọi NAT/firewall. Symmetric hoặc endpoint-dependent mapping, CGNAT, firewall nghiêm ngặt và mạng di động có thể khiến đường trực tiếp thất bại. TURN hoặc relay là phương án dự phòng đáng tin cậy hơn khi direct path không khả dụng.

NAT traversal không thay thế bảo mật. Ứng dụng vẫn cần xác thực peer, mã hóa dữ liệu và chống giả mạo/replay theo yêu cầu.

## 13. NAT và IPv6

IPv6 có không gian địa chỉ lớn, cho phép nhiều thiết bị dùng địa chỉ global unicast có thể định tuyến mà không cần chia sẻ một địa chỉ IPv4 public bằng NAPT. Tuy vậy, firewall stateful vẫn thường được dùng để kiểm soát kết nối inbound/outbound.

Một số mạng triển khai NAT64 để cho IPv6-only client truy cập dịch vụ IPv4. NAT64 dịch giữa IPv6 và IPv4, thường kết hợp DNS64 để tạo địa chỉ IPv6 tổng hợp cho tên chỉ có bản ghi IPv4. Đây là cơ chế chuyển đổi giữa hai phiên bản IP, khác với NAPT IPv4 dùng để chia sẻ public IPv4.

Không nên kết luận rằng IPv6 không cần firewall chỉ vì không cần NAT44. Khả năng định tuyến trực tiếp không đồng nghĩa mọi kết nối inbound nên được phép.

## 14. Chẩn đoán NAT bằng conntrack, tcpdump và Wireshark

Khi một kết nối không đi qua NAT, hãy quan sát cả hai phía của thiết bị nếu có thể. Capture phía LAN cho biết tuple trước dịch; capture phía WAN cho biết tuple sau dịch.

### Kiểm tra bảng conntrack trên Linux

Trên Linux có công cụ conntrack thuộc gói conntrack-tools:

~~~bash
sudo conntrack -L
~~~

Có thể lọc theo giao thức hoặc địa chỉ nếu phiên bản công cụ hỗ trợ tùy chọn tương ứng:

~~~bash
sudo conntrack -L -p tcp
sudo conntrack -L -p udp
~~~

Lệnh này đọc trạng thái conntrack; quyền quản trị thường cần thiết. Output có thể hiển thị tuple gốc, tuple phản hồi và trạng thái của entry. Không nên chia sẻ nguyên output nếu nó chứa địa chỉ hoặc thông tin mạng nhạy cảm.

Để xem quy tắc firewall/NAT trên hệ thống dùng nftables:

~~~bash
sudo nft list ruleset
~~~

Đây là lệnh đọc cấu hình hiện tại. Cú pháp và backend thực tế phụ thuộc hệ điều hành và công cụ quản trị mạng của thiết bị.

### Bắt gói ở hai phía NAT

Ví dụ phía LAN:

~~~bash
sudo tcpdump -ni eth1 -nn 'host 192.168.1.10 and tcp port 443'
~~~

Ví dụ phía WAN:

~~~bash
sudo tcpdump -ni eth0 -nn 'host 198.51.100.20 and tcp port 443'
~~~

Trong Wireshark, kiểm tra:

| Trường/dấu hiệu | Điều cần so sánh |
|---|---|
| Source IP/port | Có đổi từ địa chỉ private sang public tuple không? |
| Destination IP/port | Có bị DNAT tới server nội bộ không? |
| TCP SYN/SYN-ACK/FIN/RST | Mapping TCP được tạo và đóng ra sao? |
| UDP datagram | Mapping UDP có tồn tại và còn hoạt động không? |
| TCP/UDP checksum | Có cảnh báo checksum; có cần xét checksum offload tại điểm capture không? |
| ICMP error | Có thông báo unreachable hoặc fragmentation-needed không? |
| IP fragments | Các fragment có đầy đủ và được dịch nhất quán không? |

Quy trình điều tra:

1. Xác định địa chỉ/port và protocol của socket ở phía LAN.
2. Bắt gói trước NAT để ghi lại tuple ban đầu.
3. Bắt gói sau NAT để xác nhận source/destination đã được dịch như dự kiến.
4. Tra conntrack để xem mapping có tồn tại, timeout còn hiệu lực và tuple phản hồi có khớp không.
5. Kiểm tra firewall policy và counter rule để phân biệt gói bị dịch sai với gói bị filter.
6. Kiểm tra đường về có đi qua đúng NAT hay không.
7. Với UDP, kiểm tra mapping timeout và chu kỳ keepalive.
8. Với port forwarding, kiểm tra listener nội bộ, default gateway và firewall trên server.
9. Nếu có double NAT hoặc CGNAT, xác định từng lớp NAT trên đường đi.

Nếu thấy gói SYN ở LAN nhưng không thấy tuple tương ứng ở WAN, vấn đề có thể nằm ở route, rule NAT, firewall hoặc interface. Nếu gói đi ra WAN nhưng phản hồi không trở lại, kiểm tra đường Internet, filtering, mapping timeout và NAT ở phía đối diện. Nếu phản hồi tới WAN nhưng không xuất hiện ở LAN, kiểm tra conntrack, reverse translation và firewall forward.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Máy trong truy cập Internet được nhưng Internet không truy cập máy trong | Không có DNAT/port forwarding hoặc firewall chặn | Kiểm tra mapping inbound và rule forward |
| TCP connection bị reset sau thời gian idle | Mapping hoặc state bị xóa; middlebox timeout | Kiểm tra TCP state timeout và log firewall |
| UDP request đầu thành công nhưng response sau đó không tới | UDP mapping hết hạn hoặc filtering không cho peer gửi | Kiểm tra conntrack và keepalive |
| Port forwarding đúng nhưng không truy cập được từ LAN bằng public IP | Không hỗ trợ hairpin NAT | Dùng hairpin rule hoặc split-horizon DNS |
| Port forwarding ở router gia đình không hoạt động từ Internet | Double NAT hoặc CGNAT | So sánh WAN IP với public IP quan sát từ ngoài |
| Một số luồng mới thất bại khi tải cao | NAT port pool hoặc conntrack table cạn | Theo dõi số entry và port allocation |
| Chỉ một chiều của luồng hoạt động | Routing bất đối xứng hoặc reverse NAT không khớp | Capture cả hai chiều và kiểm tra route |

Một public IP có số lượng cổng nguồn hữu hạn. Nếu nhiều endpoint mở quá nhiều luồng đồng thời tới cùng đích, NAT có thể thiếu cổng khả dụng hoặc chạm giới hạn conntrack. Thiết bị có thể từ chối tạo mapping mới hoặc loại bỏ entry cũ theo chính sách. Theo dõi port utilization, conntrack count và log NAT khi lỗi chỉ xuất hiện dưới tải.

## 16. Những nhầm lẫn thường gặp

- **NAT và firewall là cùng một chức năng.** Sai; NAT thay đổi địa chỉ/port, firewall quyết định cho phép hay chặn lưu lượng. Một thiết bị có thể làm cả hai.
- **Có NAT thì máy trong tự động an toàn.** Sai; NAT không thay thế xác thực, phân đoạn mạng hoặc firewall policy.
- **Mọi kết nối inbound đều bị NAT chặn.** Không nhất thiết; DNAT, static mapping hoặc mapping đã tạo có thể cho phép gói đi vào, tùy filtering.
- **UDP không có connection nên NAT không cần lưu trạng thái.** Sai; NAPT thường tạo mapping có timeout cho UDP datagram.
- **Mapping còn tồn tại nghĩa là mọi nguồn ngoài đều được phép gửi vào.** Sai; filtering behavior và firewall policy quyết định nguồn nào được nhận.
- **Port forwarding chỉ cần cấu hình router.** Chưa đủ; server phải listen đúng port, firewall phải cho phép và đường phản hồi phải quay qua đúng NAT.
- **IPv6 không cần kiểm soát inbound vì không cần NAPT.** Sai; firewall stateful vẫn cần thiết.
- **Checksum sai trong capture trên máy gửi luôn là lỗi NAT.** Sai; checksum offload có thể khiến capture trước NIC hoàn tất checksum hiển thị cảnh báo.

## Kết luận

NAT dịch địa chỉ IP và NAPT còn dịch cổng TCP/UDP để nhiều endpoint dùng chung địa chỉ ngoài. Thiết bị lưu mapping và tra cứu gói phản hồi để dịch ngược về đúng socket nội bộ. SNAT thường xử lý lưu lượng đi ra; DNAT và port forwarding chuyển lưu lượng tới dịch vụ bên trong. Mapping TCP và UDP có vòng đời, timeout và hành vi filtering khác nhau; NAT cũng phải cập nhật checksum và xử lý fragmentation. Khi chẩn đoán, hãy so sánh tuple trước/sau NAT, kiểm tra conntrack, firewall, đường phản hồi và từng lớp middlebox thay vì chỉ kiểm tra socket ở một đầu.
