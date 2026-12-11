# Đóng gói dữ liệu từ ứng dụng xuống tầng liên kết

Khi một ứng dụng gửi dữ liệu qua mạng, nội dung do ứng dụng tạo ra không đi thẳng lên dây truyền. Hệ điều hành và các giao thức mạng lần lượt bổ sung thông tin điều khiển để dữ liệu có thể được chuyển đến đúng máy, đúng tiến trình và đúng giao diện mạng. Quá trình này gọi là **đóng gói dữ liệu (encapsulation)**. Ở máy nhận, các lớp giao thức gỡ bỏ phần thông tin tương ứng để đưa dữ liệu trở lại cho ứng dụng.

Trong module NETWORK_PROTOCOL_TCP_UDP, cần phân biệt TCP truyền một luồng byte có kết nối với UDP chuyển các datagram độc lập. Sự khác biệt đó quyết định cách tầng vận chuyển chia dữ liệu, giữ ranh giới thông điệp và phối hợp với IP. Kích thước MTU của đường truyền cũng ảnh hưởng đến cách dữ liệu được chia thành segment, datagram, packet và frame.

## 1. Hành trình của dữ liệu qua các tầng

Giả sử ứng dụng gửi một yêu cầu đến máy chủ. Ứng dụng tạo nội dung theo giao thức của mình, chẳng hạn một thông điệp HTTP hoặc một bản tin của giao thức trò chơi. Sau đó, dữ liệu đi xuống các tầng:

1. **Tầng ứng dụng:** tạo nội dung và định dạng thông điệp theo giao thức ứng dụng.
2. **Tầng vận chuyển:** TCP hoặc UDP thêm header để xác định cổng nguồn, cổng đích và các thông tin điều khiển cần thiết.
3. **Tầng mạng:** IP thêm địa chỉ IP nguồn, địa chỉ IP đích và thông tin phục vụ định tuyến.
4. **Tầng liên kết:** Ethernet, Wi-Fi hoặc công nghệ liên kết khác đóng gói IP packet trong frame phù hợp với chặng truyền trên liên kết hiện tại.
5. **Tầng vật lý:** tín hiệu được truyền qua cáp, sóng vô tuyến hoặc môi trường vật lý khác.

Mỗi tầng xem dữ liệu của tầng phía trên như phần tải (payload) của mình. Ví dụ, TCP xem dữ liệu ứng dụng là payload của TCP segment; IP xem TCP segment là payload của IP packet; Ethernet xem IP packet là payload của Ethernet frame.

~~~mermaid
flowchart TD
    A["Dữ liệu ứng dụng"] --> B["TCP segment hoặc UDP datagram"]
    B --> C["IP packet"]
    C --> D["Frame tầng liên kết"]
    D --> E["Tín hiệu trên môi trường truyền"]
~~~

Ở máy nhận, quá trình diễn ra theo chiều ngược lại, gọi là **gỡ đóng gói (decapsulation)**. Frame được kiểm tra và bỏ header/trailer liên kết; IP kiểm tra packet và chuyển payload đến TCP hoặc UDP; tầng vận chuyển xử lý dữ liệu rồi đưa nội dung cho socket của ứng dụng đích.

Địa chỉ IP giúp đưa packet đến máy đích, còn số cổng TCP/UDP giúp hệ điều hành phân phối dữ liệu đến đúng socket. Vì vậy, địa chỉ IP và cổng có vai trò khác nhau. Hai ứng dụng trên cùng máy có thể cùng giao tiếp với một máy chủ nhưng dùng các cổng nguồn khác nhau để phân biệt luồng kết nối.

## 2. Đóng gói ở tầng ứng dụng và socket

Ứng dụng quyết định ý nghĩa của dữ liệu. Ví dụ, một yêu cầu HTTP có thể chứa dòng yêu cầu, header và phần thân. Một trò chơi có thể gửi tọa độ, trạng thái nhân vật hoặc sự kiện điều khiển. Tầng vận chuyển không cần hiểu ý nghĩa nghiệp vụ của các trường này; nó chỉ xử lý dữ liệu theo cách TCP hoặc UDP quy định.

Ứng dụng dùng socket để trao đổi dữ liệu với ngăn xếp mạng của hệ điều hành. Với TCP, ứng dụng kết nối socket đến máy chủ, sau đó đọc và ghi một luồng byte. Với UDP, ứng dụng có thể gửi datagram đến một địa chỉ đích bằng **sendto()** hoặc dùng socket đã gắn địa chỉ đích để gửi và nhận datagram.

### TCP là luồng byte

TCP không giữ ranh giới giữa các lần ứng dụng gọi **send()** hoặc **write()**. Nếu ứng dụng ghi chuỗi **HELLO** rồi ghi tiếp **WORLD**, phía nhận có thể đọc thành **HELLOWORLD**, **HEL** rồi **LOWORLD**, hoặc nhiều phần khác tùy thời điểm và bộ đệm. Một lần gọi **recv()** không tương ứng bắt buộc với một lần gọi **send()**.

Do đó, giao thức ứng dụng chạy trên TCP phải tự quy định cách nhận biết điểm kết thúc thông điệp, chẳng hạn:

- Dùng dấu phân cách, ví dụ ký tự xuống dòng, nếu nội dung không chứa dấu phân cách theo cách gây mơ hồ.
- Dùng trường độ dài ở đầu thông điệp để cho biết cần đọc bao nhiêu byte.
- Dùng định dạng có cấu trúc với quy tắc framing rõ ràng.

Ví dụ, nếu một thông điệp có header độ dài cố định 4 byte cho biết payload dài 120 byte, bên nhận phải đọc đủ 4 byte header, giải mã độ dài, rồi tiếp tục đọc đủ 120 byte payload. Một lần **recv()** có thể chỉ trả về một phần dữ liệu, nên mã ứng dụng phải lặp đọc cho đến khi đủ hoặc gặp lỗi/kết thúc kết nối.

### UDP giữ ranh giới datagram

Với UDP, mỗi lần gửi thành công một datagram tạo ra một đơn vị dữ liệu độc lập ở tầng UDP. Bên nhận đọc datagram theo từng đơn vị; nếu bộ đệm nhận nhỏ hơn datagram, phần dữ liệu còn lại có thể bị cắt bỏ tùy API và hệ điều hành. Ứng dụng cần chọn kích thước bộ đệm phù hợp và xử lý lỗi khi datagram quá lớn.

UDP không đảm bảo datagram đến nơi, đến đúng thứ tự hoặc chỉ đến một lần. Nếu ứng dụng cần các bảo đảm đó, ứng dụng hoặc giao thức chạy phía trên phải tự cung cấp. Dù giữ ranh giới datagram, UDP vẫn phải tuân theo giới hạn kích thước của IP và đường truyền.

## 3. Các header được thêm vào khi đóng gói

Mỗi tầng thêm thông tin cần thiết cho chức năng của mình. Các trường dưới đây là những trường thường gặp; header thực tế có thể dài hơn khi sử dụng tùy chọn hoặc phần mở rộng.

| Tầng | Phần thông tin thường được thêm | Mục đích |
|---|---|---|
| TCP | Cổng nguồn/đích, số thứ tự, số ACK, cờ, cửa sổ, checksum và tùy chọn | Ghép dữ liệu vào kết nối, sắp thứ tự, xác nhận và điều khiển truyền |
| UDP | Cổng nguồn/đích, độ dài và checksum | Phân phối datagram đến ứng dụng và kiểm tra lỗi |
| IPv4 | Địa chỉ IP nguồn/đích, TTL, Protocol, độ dài và thông tin phân mảnh | Định tuyến packet và xác định giao thức tầng vận chuyển |
| IPv6 | Địa chỉ IPv6 nguồn/đích, Hop Limit, Next Header và các trường khác | Định tuyến packet và liên kết với header kế tiếp |
| Ethernet | Địa chỉ MAC nguồn/đích, EtherType hoặc trường tương ứng, FCS | Chuyển frame trên liên kết Ethernet và phát hiện lỗi frame |

Ví dụ, khi ứng dụng gửi dữ liệu bằng TCP qua IPv4 và Ethernet, cấu trúc khái quát như sau:

~~~text
Ethernet frame
┌──────────────── Ethernet header ────────────────┐
│ MAC nguồn | MAC đích | EtherType                │
├──────────────── IP packet ─────────────────────┤
│ IPv4 header: IP nguồn | IP đích | Protocol=TCP │
├──────────────── TCP segment ───────────────────┤
│ TCP header: port | sequence | ACK | flags ...  │
├────────────────────────────────────────────────┤
│ Payload: dữ liệu của ứng dụng                   │
└────────────────────────────────────────────────┘
~~~

Khi dùng UDP, phần payload của IP packet chứa UDP header và dữ liệu ứng dụng. Trường Protocol trong IPv4 hoặc Next Header trong IPv6 cho biết payload thuộc TCP, UDP hoặc giao thức khác. EtherType trong Ethernet giúp xác định loại payload tầng mạng, ví dụ IPv4 hay IPv6.

Độ dài header không phải lúc nào cũng cố định. TCP có thể thêm tùy chọn như MSS, Window Scale, Timestamp hoặc SACK Permitted trong giai đoạn thiết lập kết nối. IPv4 có thể có options; IPv6 có thể dùng extension headers. Những phần bổ sung này tiêu thụ thêm dung lượng trong packet.

## 4. MTU là gì và nằm ở đâu?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của đơn vị dữ liệu tầng mạng có thể được chuyển qua một liên kết mà không cần phân mảnh ở tầng mạng trên liên kết đó. Với Ethernet thông thường, MTU IP phổ biến là 1500 byte. Con số 1500 tính kích thước IP packet, bao gồm IP header và payload; nó không bao gồm Ethernet header và FCS.

Một Ethernet frame không gắn VLAN thường có 14 byte header, tối đa 1500 byte payload và 4 byte FCS, tổng cộng 1518 byte từ header đến FCS. Preamble và inter-frame gap là các phần phục vụ truyền ở tầng vật lý, không nằm trong giá trị MTU 1500. Khi gắn thẻ VLAN 802.1Q, frame có thêm 4 byte tag; thiết bị mạng thường hỗ trợ phần tăng thêm này mà vẫn giữ MTU IP 1500, nhưng cần kiểm tra cấu hình thực tế của thiết bị và đường truyền.

MTU là thuộc tính của liên kết hoặc giao diện mạng. Một đường đi từ máy gửi đến máy nhận có thể đi qua nhiều liên kết với MTU khác nhau. **Path MTU (PMTU)** là MTU nhỏ nhất trên đường đi theo hướng đang xét. Một packet lớn hơn PMTU có thể cần phân mảnh trong IPv4 nếu được phép, hoặc bị loại bỏ và báo lỗi để bên gửi điều chỉnh kích thước.

Một số ví dụ về MTU nhỏ hơn Ethernet chuẩn:

- PPPoE thường làm giảm MTU IP khả dụng xuống 1492 byte nếu không có cơ chế hỗ trợ MTU lớn hơn.
- Đường hầm VPN hoặc giao thức encapsulation thêm header bên ngoài, làm giảm phần dung lượng còn lại cho packet bên trong nếu MTU underlay không được tăng tương ứng.
- Một liên kết di động hoặc một mạng overlay có thể có giới hạn MTU riêng.

Không nên giả định mọi giao diện đều dùng MTU 1500. Cần kiểm tra MTU trên từng đoạn và cách các giao thức đường hầm tính overhead.

## 5. Từ MTU đến TCP MSS và kích thước UDP

MTU giới hạn kích thước IP packet, trong khi TCP và UDP phải dành chỗ cho header của mình. Vì vậy, payload ứng dụng tối đa trong một packet nhỏ hơn MTU.

### TCP MSS

**MSS (Maximum Segment Size)** là lượng dữ liệu TCP tối đa mà một đầu TCP thông báo sẵn sàng nhận trong một segment, không tính TCP header và IP header. Với MTU 1500, IPv4 header tối thiểu 20 byte và TCP header tối thiểu 20 byte, phép tính thường gặp là:

\[
MSS = 1500 - 20 - 20 = 1460\ \text{byte}
\]

Với IPv6 không có extension header và TCP header tối thiểu 20 byte:

\[
MSS = 1500 - 40 - 20 = 1440\ \text{byte}
\]

Đây là ví dụ cho header cơ bản. Nếu có TCP options, IP options hoặc extension headers, phần dữ liệu có thể nằm trong một packet có cùng MTU sẽ nhỏ hơn. Hai đầu TCP trao đổi MSS trong SYN và SYN-ACK; bên gửi dùng thông tin này cùng với giới hạn PMTU để chọn kích thước dữ liệu phù hợp. MSS quảng bá là giới hạn dữ liệu nhận của đầu kia, không phải cam kết rằng toàn bộ đường đi luôn có MTU tương ứng.

TCP có thể chia luồng byte thành nhiều segment. Kích thước segment thực tế còn chịu ảnh hưởng của dữ liệu đang chờ gửi, cửa sổ nhận, cửa sổ tắc nghẽn, thuật toán gửi và các cơ chế offload của hệ điều hành/NIC.

### UDP datagram

UDP header cơ bản dài 8 byte. IP packet chứa UDP header cộng với dữ liệu ứng dụng. Nếu datagram lớn hơn phần tải IP có thể mang trong một packet, IPv4 có thể phân mảnh nếu được phép; IPv6 router không phân mảnh packet trên đường đi. Phân mảnh làm tăng rủi ro mất toàn bộ datagram nếu thiếu một fragment và tạo thêm công việc ghép lại ở máy nhận.

Vì vậy, ứng dụng UDP thường nên giữ datagram nhỏ hơn PMTU để tránh phân mảnh IP. Kích thước phù hợp tùy môi trường; không có một con số duy nhất bảo đảm cho mọi đường đi. Giao thức ứng dụng có thể dùng nhiều datagram nhỏ, đánh số chúng và tái lắp ghép ở tầng ứng dụng nếu thực sự cần chuyển một nội dung lớn.

Đừng nhầm giới hạn tối đa lý thuyết của UDP với kích thước nên gửi trong thực tế. Một datagram hợp lệ theo giới hạn độ dài của IP vẫn có thể lớn hơn MTU đường truyền và phải phân mảnh hoặc bị loại bỏ.

## 6. Phân mảnh IP và vì sao nên tránh

Phân mảnh (fragmentation) xảy ra khi một IP packet lớn hơn MTU của liên kết tiếp theo và giao thức/thiết lập cho phép chia packet thành nhiều mảnh. Các fragment được chuyển như những packet riêng. Máy nhận phải thu thập đủ các mảnh để tái lắp thành packet ban đầu trước khi chuyển payload lên tầng vận chuyển.

### IPv4

Trong IPv4, trường Identification giúp nhận diện các fragment thuộc cùng packet; cờ More Fragments (MF) cho biết còn fragment phía sau; Fragment Offset cho biết vị trí dữ liệu fragment trong packet gốc. Offset được tính theo đơn vị 8 byte. Mỗi fragment có IPv4 header riêng.

Nếu bit Don't Fragment (DF) được bật, router IPv4 không được phân mảnh packet đó. Khi packet quá lớn để chuyển tiếp, router có thể loại bỏ nó và gửi thông báo ICMP Destination Unreachable, Fragmentation Needed. Path MTU Discovery truyền thống dựa vào phản hồi này để bên gửi giảm kích thước packet.

### IPv6

Router IPv6 không phân mảnh packet trên đường đi. Nếu packet quá lớn đối với liên kết kế tiếp, router loại bỏ packet và gửi ICMPv6 Packet Too Big để nguồn điều chỉnh kích thước. Nguồn IPv6 có thể tạo Fragment Header khi cần phân mảnh theo cơ chế IPv6, nhưng việc đó thuộc trách nhiệm của nút nguồn.

### Hệ quả của phân mảnh

- Nếu một fragment bị mất, toàn bộ IP packet ban đầu không thể được tái lắp đầy đủ.
- Nhiều fragment làm tăng số packet phải xử lý và tiêu tốn header cho mỗi mảnh.
- Một số thiết bị tường lửa, NAT hoặc thiết bị kiểm tra lưu lượng xử lý fragment khác nhau; fragment có thể bị lọc hoặc làm giảm hiệu năng.
- Fragmentation và reassembly làm tăng bộ nhớ, CPU và độ trễ ở thiết bị nhận.

TCP thường điều chỉnh kích thước segment để IP packet phù hợp PMTU, nên truyền TCP bình thường thường tránh được phân mảnh IP. UDP không có cơ chế điều chỉnh kích thước datagram ở tầng giao thức, vì vậy ứng dụng cần chủ động quan tâm PMTU.

## 7. Path MTU Discovery và hiện tượng black hole

**Path MTU Discovery (PMTUD)** giúp bên gửi tìm kích thước packet lớn nhất có thể đi qua đường mạng mà không cần phân mảnh tại router.

Với IPv4, cách truyền thống là gửi packet có DF. Nếu packet quá lớn ở một chặng, router loại bỏ và gửi ICMP báo cần phân mảnh. Bên gửi giảm kích thước rồi thử lại. Với IPv6, ICMPv6 Packet Too Big thông báo giới hạn MTU của chặng gặp vấn đề.

Một lỗi phổ biến là **PMTU black hole**: thiết bị trung gian loại bỏ packet quá lớn nhưng thông báo ICMP cần thiết lại bị chặn hoặc thất lạc. Máy gửi tiếp tục gửi packet lớn, máy nhận không nhận được dữ liệu và kết nối có thể bị treo. Triệu chứng thường thấy là bắt tay TCP thành công, trao đổi một ít dữ liệu nhỏ được, nhưng phản hồi lớn hoặc tải nội dung lớn bị đứng.

Các triển khai hiện đại có thể dùng **Packetization Layer Path MTU Discovery (PLPMTUD)** để thăm dò kích thước packet ở tầng giao thức cao hơn và phát hiện giới hạn đường đi ngay cả khi ICMP không đáng tin cậy. Cách triển khai cụ thể tùy giao thức và hệ điều hành.

Khi chẩn đoán, không nên kết luận MTU sai chỉ từ việc một trang web tải chậm. Hãy kiểm tra kích thước packet, phản hồi ICMP, cấu hình tunnel, firewall và kết quả ở hai đầu.

## 8. Encapsulation trong VPN và mạng overlay

Một số công nghệ tạo thêm một lớp đóng gói bên ngoài packet gốc. Ví dụ, VPN có thể bọc IP packet ban đầu vào một packet IP mới; VXLAN bọc Ethernet frame bên trong UDP/IP để chuyển mạng lớp 2 qua hạ tầng lớp 3.

Khi có encapsulation, packet bên ngoài phải chứa:

- Header của IP bên ngoài để định tuyến giữa hai đầu tunnel.
- Header của giao thức tunnel, ví dụ UDP và VXLAN.
- Packet hoặc frame gốc làm payload.

Các header bổ sung tiêu thụ một phần MTU underlay. Nếu underlay vẫn chỉ cho phép packet 1500 byte nhưng tunnel thêm overhead, packet bên trong đủ 1500 byte có thể khiến packet bên ngoài vượt giới hạn. Quản trị viên có thể tăng MTU của underlay nếu toàn tuyến hỗ trợ, giảm MTU của giao diện tunnel hoặc điều chỉnh MSS TCP để dữ liệu bên trong vừa với đường hầm.

Không có một mức overhead cố định cho mọi VPN. IPsec, WireGuard, GRE, VXLAN và các chế độ tunnel khác có cấu trúc header, xác thực, mã hóa và padding khác nhau. Phải tính theo cấu hình thực tế, bao gồm IPv4 hay IPv6 ở lớp ngoài và các tùy chọn đang bật.

## 9. Offload ở hệ điều hành và NIC

Khi đọc packet capture, bạn có thể thấy một đơn vị dữ liệu lớn hơn MTU hoặc checksum có vẻ sai. Điều đó không nhất thiết có nghĩa packet thực sự được gửi trên dây như vậy.

Để giảm tải CPU, hệ điều hành và card mạng có thể thực hiện các chức năng offload:

- **TSO (TCP Segmentation Offload):** hệ điều hành chuyển một khối dữ liệu TCP lớn cho NIC; NIC chia thành các segment phù hợp trước khi truyền.
- **GSO (Generic Segmentation Offload):** ngăn xếp mạng trì hoãn việc chia dữ liệu thành các segment nhỏ đến một điểm xử lý muộn hơn.
- **GRO (Generic Receive Offload):** hệ điều hành có thể gộp nhiều packet nhận được thành một khối lớn hơn để xử lý hiệu quả.
- **Checksum offload:** NIC tính hoặc kiểm tra checksum thay cho CPU.

Nếu bắt gói trên máy gửi trước khi NIC phân đoạn, công cụ có thể hiển thị một TCP packet lớn hơn MTU. Nếu bắt gói ở máy nhận sau khi GRO gộp dữ liệu, một bản ghi cũng có thể trông như chứa packet lớn. Tương tự, checksum có thể được ghi nhận chưa hoàn tất ở thời điểm capture nhưng được NIC tính trước khi truyền.

Khi cần xác minh kích thước thật trên đường truyền, hãy bắt gói ở một điểm mạng bên ngoài máy gửi/nhận, chẳng hạn cổng mirror của switch hoặc thiết bị TAP, và kiểm tra cấu hình offload. Tránh tắt offload trên hệ thống đang phục vụ lưu lượng quan trọng nếu chưa đánh giá tác động.

## 10. Thực hành kiểm tra MTU và đóng gói

### Xem MTU của giao diện

Trên Linux, dùng:

~~~bash
ip link show
~~~

Kết quả có thể hiển thị **mtu 1500** bên cạnh giao diện. Có thể xem route đến một địa chỉ cụ thể để kiểm tra thông tin giao diện và gateway được chọn:

~~~bash
ip route get 203.0.113.10
~~~

Trên Windows, có thể xem MTU của các giao diện bằng:

~~~powershell
netsh interface ipv4 show subinterfaces
~~~

### Thử tìm kích thước packet không phân mảnh

Trên Linux với IPv4, lệnh sau gửi ICMP Echo Request có tổng kích thước IP packet là 1500 byte nếu không có IP options:

~~~bash
ping -M do -s 1472 203.0.113.10
~~~

Phép tính là 1472 byte dữ liệu ICMP + 8 byte ICMP header + 20 byte IPv4 header = 1500 byte. Nếu đường đi không hỗ trợ kích thước này, hệ điều hành có thể báo cần phân mảnh hoặc packet không đến được đích. Thử giảm dần kích thước để khảo sát giới hạn, đồng thời nhớ rằng đích hoặc firewall có thể lọc ICMP.

Trên Windows, tùy phiên bản và công cụ:

~~~powershell
ping -f -l 1472 203.0.113.10
~~~

**-f** yêu cầu đặt bit Don't Fragment cho IPv4; **-l** đặt số byte dữ liệu ICMP. Thay địa chỉ ví dụ bằng máy đích được phép kiểm tra. Với IPv6, cấu trúc header khác IPv4 và cách chọn tùy chọn ping phụ thuộc hệ điều hành; không dùng nguyên phép tính IPv4 cho IPv6.

### Quan sát đóng gói bằng tcpdump và Wireshark

Có thể bắt gói trên Linux:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/encapsulation.pcap 'tcp or udp'
~~~

Mở tệp bằng Wireshark và chọn một packet để xem các lớp Ethernet, IP, TCP/UDP và payload ứng dụng. Một số display filter hữu ích:

~~~text
tcp
udp
ip.flags.mf == 1 || ip.frag_offset > 0
ipv6.fragment
tcp.len > 0
udp.length > 8
~~~

**udp.length** bao gồm UDP header và dữ liệu UDP, còn **tcp.len** biểu thị số byte payload TCP trong segment được Wireshark phân tích. Bộ lọc phân mảnh IPv4 tìm các fragment có cờ MF hoặc offset khác 0; với IPv6, cần kiểm tra Fragment Header nếu có. Khi bắt gói ngay trên máy đang dùng offload, hãy cân nhắc khả năng kích thước và checksum trong capture phản ánh điểm bắt gói trước/sau offload.

### Đọc một ví dụ kích thước

Giả sử MTU của đường đi là 1500 byte, ứng dụng gửi 4000 byte qua TCP trên IPv4. Với header IP 20 byte và TCP 20 byte, MSS cơ bản là 1460 byte. TCP có thể chia 4000 byte thành ba segment mang lần lượt 1460, 1460 và 1080 byte dữ liệu. Mỗi packet IP tương ứng có kích thước 1500, 1500 và 1120 byte, chưa tính các tùy chọn header nếu có.

Nếu cùng 4000 byte được gửi trong một datagram UDP duy nhất, datagram có 8 byte UDP header và 4000 byte dữ liệu. Với IPv4 header 20 byte, IP packet có kích thước 4028 byte. Packet này vượt MTU 1500 nên IPv4 có thể phải phân mảnh nếu cho phép; nếu không, nó sẽ bị loại bỏ và có thể phát sinh ICMP báo cần phân mảnh. Một lựa chọn khác là ứng dụng chia nội dung thành nhiều datagram nhỏ hơn và tự quản lý số thứ tự hoặc tái lắp ghép.

Ví dụ này cho thấy cùng một lượng dữ liệu ứng dụng có thể được đóng gói rất khác nhau tùy giao thức vận chuyển và cách ứng dụng gửi.

## 11. Những lỗi thường gặp khi thiết kế và vận hành

- **Giả định một lần send() tương ứng một lần recv() trên TCP:** có thể làm ứng dụng đọc thiếu hoặc ghép nhầm thông điệp. Hãy dùng framing rõ ràng và vòng lặp đọc đủ dữ liệu.
- **Gửi datagram UDP quá lớn:** có thể dẫn đến phân mảnh, mất toàn bộ thông điệp khi thiếu một fragment hoặc bị loại bỏ bởi thiết bị trung gian. Hãy cân nhắc PMTU và chia nhỏ dữ liệu ở tầng ứng dụng khi cần.
- **Đồng nhất MTU với kích thước frame Ethernet:** MTU 1500 là kích thước IP packet trong Ethernet chuẩn, không phải tổng kích thước frame.
- **Quên overhead của tunnel:** packet bên trong vừa MTU vẫn có thể khiến packet bên ngoài vượt MTU underlay.
- **Chặn toàn bộ ICMP:** có thể làm PMTUD hoạt động không đúng và tạo PMTU black hole. Cần cho phép các thông báo ICMP/ICMPv6 cần thiết theo chính sách an ninh.
- **Kết luận packet lớn trong capture chắc chắn đã đi trên dây:** TSO, GSO hoặc GRO có thể làm thay đổi cách packet xuất hiện tại điểm capture.
- **Cho rằng UDP luôn nhẹ và nhanh hơn trong mọi trường hợp:** nếu ứng dụng tự thêm xác nhận, retry, phân mảnh ở tầng ứng dụng và điều khiển tắc nghẽn, tổng chi phí có thể tăng đáng kể.

## 12. Ghi nhớ

- Đóng gói là quá trình mỗi tầng thêm header (và ở tầng liên kết có thể thêm trailer) để chuyển dữ liệu; gỡ đóng gói diễn ra ở máy nhận.
- TCP cung cấp luồng byte nên ứng dụng phải tự xác định ranh giới thông điệp. UDP giữ ranh giới datagram nhưng không bảo đảm giao hàng hay thứ tự.
- MTU giới hạn kích thước IP packet trên một liên kết. PMTU là giới hạn nhỏ nhất trên đường đi.
- MSS giới hạn lượng dữ liệu TCP trong một segment; kích thước payload thực tế phải dành chỗ cho các header IP và TCP.
- Phân mảnh IP làm tăng overhead và rủi ro mất dữ liệu. IPv6 router không phân mảnh packet; nguồn xử lý khi cần.
- Tunnel thêm overhead và có thể làm giảm MTU hữu dụng cho dữ liệu bên trong.
- Khi phân tích capture, cần tính đến điểm bắt gói và các chức năng offload của hệ điều hành/NIC.

Khi hiểu dữ liệu được đóng gói qua từng tầng và MTU tác động đến từng đơn vị như thế nào, bạn có thể đọc packet capture chính xác hơn, chọn kích thước dữ liệu phù hợp và tìm ra lỗi kết nối do phân mảnh hoặc overhead đường hầm.
