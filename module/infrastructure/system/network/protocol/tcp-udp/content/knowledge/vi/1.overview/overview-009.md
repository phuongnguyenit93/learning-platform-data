# Lộ trình học và kiến thức IP cần chuẩn bị

TCP và UDP là hai giao thức ở tầng giao vận. Chúng giúp chương trình trên các máy tính trao đổi dữ liệu, nhưng cả hai đều cần IP để đưa gói tin qua các mạng đến đúng địa chỉ đích. Vì vậy, trước khi tìm hiểu handshake, ACK, retransmission hay socket, bạn cần nắm được IP định địa chỉ và chuyển tiếp gói tin như thế nào.

Bài này xây dựng nền tảng đó và đưa ra lộ trình học TCP/UDP theo từng bước. Bạn không cần trở thành chuyên gia định tuyến trước khi bắt đầu; mục tiêu là hiểu đủ đường đi của một gói tin để giải thích được điều gì thuộc trách nhiệm của IP, điều gì thuộc trách nhiệm của TCP hoặc UDP, và nên quan sát ở đâu khi kết nối gặp lỗi.

Sau bài học, bạn có thể:

- Mô tả vị trí của IP, TCP và UDP trong ngăn xếp mạng.
- Đọc một địa chỉ IPv4 kèm tiền tố CIDR ở mức cơ bản, nhận biết default gateway và hiểu vai trò của router.
- Phân biệt địa chỉ IP, cổng giao vận và socket.
- Giải thích vì sao IP không bảo đảm gói tin đến nơi, đúng thứ tự hoặc chỉ đến một lần.
- Chọn thứ tự học phù hợp để tiếp cận TCP, UDP, socket và phân tích gói tin.
- Dùng một số công cụ phổ biến để thu thập bằng chứng ban đầu khi chẩn đoán mạng.

## 1. Bức tranh tổng thể: dữ liệu đi qua các tầng

Một ứng dụng thường không tự tạo đường truyền vật lý đến ứng dụng ở máy bên kia. Dữ liệu đi qua nhiều tầng, mỗi tầng bổ sung thông tin điều khiển của mình. Cách đóng gói này được gọi là *encapsulation*.

| Tầng (mô hình TCP/IP) | Vai trò | Ví dụ dữ liệu hoặc giao thức |
|---|---|---|
| Ứng dụng | Định nghĩa nội dung và quy tắc trao đổi mà chương trình hiểu | HTTP, DNS, SSH |
| Giao vận | Chuyển dữ liệu giữa các tiến trình; xác định cổng và cách truyền | TCP segment, UDP datagram |
| Internet | Địa chỉ hóa và chuyển tiếp gói tin giữa các mạng | IPv4, IPv6, ICMP |
| Truy cập mạng | Truyền frame trên liên kết cục bộ như Ethernet hoặc Wi-Fi | Ethernet frame, Wi-Fi frame |

Luồng gửi có thể hình dung như sau:

```text
Ứng dụng
   │ dữ liệu ứng dụng
   ▼
TCP hoặc UDP
   │ TCP segment hoặc UDP datagram
   ▼
IP
   │ IP packet
   ▼
Ethernet hoặc Wi-Fi
   │ frame trên liên kết hiện tại
   ▼
Mạng vật lý / vô tuyến
```

Ở máy nhận, các tầng tháo phần thông tin điều khiển tương ứng để chuyển dữ liệu lên ứng dụng. Tên gọi thường gặp là *segment* đối với dữ liệu TCP, *datagram* đối với dữ liệu UDP, *packet* đối với IP và *frame* đối với tầng liên kết. Trong giao tiếp hằng ngày, đôi khi mọi đơn vị dữ liệu đều được gọi chung là “gói tin”, nhưng phân biệt tên gọi giúp đọc tài liệu và Wireshark chính xác hơn.

Ví dụ, khi trình duyệt mở một trang HTTPS, dữ liệu ứng dụng được chuyển cho TCP (trong trường hợp kết nối HTTPS dùng TCP), TCP chia luồng byte thành các segment và gắn cổng nguồn/cổng đích, IP gắn địa chỉ IP nguồn/đích, rồi tầng liên kết tạo frame để gửi đến next hop trên mạng cục bộ. Router xử lý phần IP để chuyển tiếp packet; frame của liên kết cũ được thay bằng frame phù hợp với liên kết kế tiếp. Máy đích tháo các lớp bao bọc theo chiều ngược lại.

Điểm cần nhớ: **IP lo việc đưa packet giữa các địa chỉ mạng; TCP và UDP lo cách dữ liệu được trao đổi giữa các tiến trình ở hai đầu.**

## 2. Kiến thức IP cần chuẩn bị

### 2.1. Địa chỉ IP và tiền tố mạng

Địa chỉ IP giúp xác định một giao diện mạng để các thiết bị có thể gửi packet đến đó. Một máy có thể có nhiều giao diện và nhiều địa chỉ, chẳng hạn Ethernet, Wi-Fi, VPN và loopback. Vì thế, không nên mặc định một máy chỉ có một địa chỉ IP.

Hai phiên bản địa chỉ chính là:

- **IPv4:** địa chỉ dài 32 bit, thường viết thành bốn số thập phân ngăn cách bằng dấu chấm, ví dụ `192.0.2.34`.
- **IPv6:** địa chỉ dài 128 bit, thường viết bằng các nhóm hệ thập lục phân ngăn cách bằng dấu hai chấm, ví dụ `2001:db8::34`.

Địa chỉ thường đi kèm tiền tố mạng theo ký hiệu CIDR. Ví dụ `192.0.2.34/24` có nghĩa là 24 bit đầu dùng để xác định phần mạng; 8 bit còn lại thuộc phần địa chỉ trong mạng đó. Với ví dụ này, địa chỉ mạng là `192.0.2.0/24`. Một địa chỉ `192.0.2.80/24` nằm trong cùng mạng, còn `192.0.3.10/24` nằm trong mạng khác.

Các địa chỉ `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` được dành riêng cho tài liệu và ví dụ. Chúng hữu ích khi minh họa cấu hình mà không nhầm với địa chỉ máy chủ công cộng thực tế.

Bạn chưa cần tính subnet phức tạp ngay từ đầu. Hãy tập trả lời ba câu hỏi: địa chỉ của máy là gì, tiền tố mạng là bao nhiêu, và địa chỉ đích có nằm trong cùng mạng hay không.

### 2.2. Default gateway và định tuyến

Khi máy gửi dữ liệu đến một địa chỉ cùng mạng cục bộ, nó có thể tìm địa chỉ liên kết của máy đích trên liên kết đó. Khi đích ở mạng khác, máy thường gửi packet cho **default gateway** — router được cấu hình làm chặng kế tiếp mặc định.

Router xem địa chỉ IP đích và bảng định tuyến của nó để chọn next hop hoặc giao diện gửi tiếp. Trên Internet, packet có thể đi qua nhiều router. Mỗi router chỉ cần quyết định chặng tiếp theo dựa trên thông tin định tuyến; nó không cần biết ứng dụng đang gửi HTTP, DNS hay dữ liệu của một chương trình khác.

Có thể hình dung đường đi đơn giản như sau:

```text
Máy A                 Router mạng A          Router mạng B             Máy B
192.0.2.34  ───────►  Gateway  ────────────►  Next hop  ─────────────►  203.0.113.20
       packet IP có địa chỉ nguồn và đích được chuyển tiếp qua các chặng
```

Địa chỉ MAC và frame Ethernet/Wi-Fi phục vụ việc chuyển dữ liệu trên một liên kết. Địa chỉ IP phục vụ việc chuyển packet giữa các mạng. Khi packet đi qua router, địa chỉ IP nguồn/đích thường được giữ nguyên trong trường hợp định tuyến thông thường, trong khi thông tin frame ở mỗi liên kết được tạo lại. NAT là một trường hợp đặc biệt có thể thay đổi địa chỉ IP và thường cả cổng; bạn sẽ gặp khái niệm này khi quan sát mạng gia đình hoặc mạng doanh nghiệp.

### 2.3. IP cung cấp dịch vụ best-effort

IP được thiết kế theo mô hình *best-effort*: mạng cố gắng chuyển packet, nhưng bản thân IP không cam kết packet chắc chắn đến nơi, đến đúng thứ tự, không bị lặp hoặc được giao cho ứng dụng đúng một lần. Packet có thể bị mất do tắc nghẽn, lỗi liên kết, chính sách lọc hoặc thiết bị trung gian; các packet khác nhau cũng có thể đi qua những đường khác nhau.

Đây là lý do tầng giao vận quan trọng. TCP bổ sung cơ chế để cung cấp luồng byte tin cậy, có thứ tự cho ứng dụng. UDP cung cấp cách gửi datagram đơn giản hơn và để ứng dụng tự quyết định có cần thêm xác nhận, gửi lại hoặc sắp xếp dữ liệu hay không.

IP cũng không tạo một “đường dây riêng” giữa hai ứng dụng. TCP có trạng thái kết nối ở hai đầu, nhưng trạng thái đó được duy trì bằng phần mềm và thông tin trao đổi qua mạng gói tin.

### 2.4. TTL, Hop Limit và MTU

IPv4 có trường **TTL (Time To Live)**; IPv6 có **Hop Limit**. Router giảm giá trị này khi chuyển tiếp packet. Khi giá trị về 0, packet bị loại bỏ. Cơ chế này ngăn packet lưu chuyển vô hạn nếu có vòng lặp định tuyến. Công cụ `traceroute` hoặc `tracert` tận dụng hành vi này để khám phá các chặng trên đường đi, dù một số router có thể không trả lời gói thăm dò.

**MTU (Maximum Transmission Unit)** là kích thước packet tối đa có thể truyền trên một liên kết mà không cần xử lý phân mảnh ở tầng IP. Nếu packet lớn hơn khả năng của đường đi, nó có thể cần được xử lý bằng phân mảnh hoặc bị loại bỏ kèm thông báo ICMP để nguồn điều chỉnh kích thước. IPv4 có cơ chế phân mảnh tại router trong một số điều kiện; router IPv6 không phân mảnh packet, việc phân mảnh IPv6 do nút nguồn thực hiện. Cơ chế Path MTU Discovery giúp đầu gửi tìm kích thước phù hợp với đường đi.

Bạn chỉ cần nắm khái niệm MTU ở giai đoạn này: kích thước dữ liệu không phải lúc nào cũng có thể tăng tùy ý; vấn đề MTU có thể gây ra hiện tượng kết nối hoạt động với dữ liệu nhỏ nhưng thất bại với dữ liệu lớn.

### 2.5. IP nhận diện giao thức tầng trên

Header IP cho biết phần dữ liệu bên trong thuộc giao thức nào. Trong IPv4, trường này tên là `Protocol`; trong IPv6, trường liên quan là `Next Header` (có thể trỏ đến header mở rộng trước khi đến TCP hoặc UDP). Các giá trị thường gặp:

| Giao thức | Số giao thức IP |
|---|---:|
| ICMP | 1 trong IPv4 |
| TCP | 6 |
| UDP | 17 |

Số giao thức IP **khác với số cổng**. Giá trị `6` cho biết payload IP là TCP; nó không có nghĩa là cổng TCP 6. Cổng chỉ xuất hiện ở tầng giao vận.

ICMP hỗ trợ thông báo lỗi và chẩn đoán mạng. Lệnh `ping` thông thường sử dụng ICMP Echo Request/Echo Reply, không mở một kết nối TCP hay gửi UDP đến dịch vụ web. Do đó, ping thành công chỉ cho thấy một dạng trao đổi IP/ICMP hoạt động; ping thất bại cũng chưa đủ kết luận máy chủ hoặc dịch vụ TCP/UDP đang ngừng hoạt động vì ICMP có thể bị chặn.

## 3. Từ địa chỉ IP đến cổng và socket

Địa chỉ IP đưa packet đến giao diện mạng của máy đích. Nhưng một máy có thể chạy nhiều ứng dụng cùng lúc. Tầng giao vận dùng **port (cổng)** để phân phối dữ liệu đến đúng socket của tiến trình.

Port là số 16 bit, có giá trị từ 0 đến 65535. Một số cổng được đăng ký hoặc sử dụng phổ biến cho dịch vụ, ví dụ TCP 443 cho HTTPS và UDP 53 thường được dùng cho truy vấn DNS. Ứng dụng phía máy khách thường nhận một cổng tạm thời (*ephemeral port*) do hệ điều hành cấp khi mở giao tiếp.

Ví dụ một máy khách có thể gửi dữ liệu như sau:

```text
TCP: 192.0.2.34:53000  ─────►  198.51.100.20:443
     IP máy khách:cổng tạm thời   IP máy chủ:cổng HTTPS
```

**Socket** là điểm cuối giao tiếp mà chương trình thao tác thông qua API của hệ điều hành. Với TCP, một kết nối được phân biệt bởi địa chỉ và cổng ở hai đầu cùng giao thức. Một cách biểu diễn luồng thường dùng khi phân tích là bộ năm giá trị (*5-tuple*): giao thức, IP nguồn, cổng nguồn, IP đích và cổng đích. Bộ giá trị này giúp phân biệt nhiều luồng cùng đi qua một máy hoặc thiết bị mạng.

Ở mức khái niệm:

- IP trả lời “máy/giao diện mạng nào là đích?”.
- Port trả lời “dữ liệu thuộc dịch vụ hoặc socket nào trên máy đó?”.
- Socket API cho phép chương trình bind, listen, accept, connect, send hoặc receive theo mô hình của giao thức.

TCP và UDP dùng chung khái niệm cổng nhưng có cách giao tiếp khác nhau. TCP tạo kết nối và cung cấp luồng byte; UDP gửi từng datagram độc lập, không cần thiết lập kết nối ở tầng UDP. Chi tiết về vòng đời socket sẽ được học ở phần chuyên sâu.

## 4. Lộ trình học TCP và UDP

Học theo thứ tự dưới đây giúp mỗi khái niệm mới dựa trên nền tảng đã có. Bạn có thể chia mỗi chặng thành một buổi đọc lý thuyết và một buổi quan sát thực tế.

| Chặng | Nội dung cần học | Câu hỏi cần tự trả lời |
|---|---|---|
| 1. Đường đi của packet | Địa chỉ IP, CIDR, gateway, route, TTL/Hop Limit, MTU | Máy gửi packet đến mạng khác qua đâu? Router quyết định chuyển tiếp dựa trên gì? |
| 2. Cổng và socket | Port nguồn/đích, cổng tạm thời, bind/listen/connect, 5-tuple | Làm sao hệ điều hành phân phối dữ liệu đến đúng ứng dụng? |
| 3. TCP cơ bản | Kết nối, three-way handshake, sequence number, ACK, retransmission, đóng kết nối | TCP thiết lập trạng thái và phục hồi dữ liệu bị mất như thế nào? |
| 4. Điều khiển TCP | Luồng byte, receive window, flow control, congestion control, timeout | TCP bảo vệ bộ đệm bên nhận và phản ứng với tắc nghẽn ra sao? |
| 5. UDP cơ bản | Datagram, ranh giới thông điệp, checksum, multicast/broadcast trong phạm vi phù hợp | Ứng dụng nhận biết một thông điệp UDP kết thúc ở đâu và tự xử lý mất gói thế nào? |
| 6. Ứng dụng và công cụ | DNS, DHCP ở góc nhìn mạng, HTTP, QUIC, Wireshark, tcpdump | Quan sát nào cho biết sự cố nằm ở phân giải tên, IP, TCP hay ứng dụng? |

### Chặng 1: nắm đường đi của packet IP

Hãy bắt đầu bằng cách xem địa chỉ IP trên máy, tìm default gateway và xem bảng định tuyến. Tiếp theo, dùng `ping` để hiểu phản hồi ICMP và `tracert`/`traceroute` để quan sát các chặng. Khi đọc kết quả, nhớ rằng thiết bị trung gian có thể lọc hoặc bỏ qua gói thăm dò; đường đi hiển thị không phải lúc nào cũng đầy đủ.

### Chặng 2: hiểu cổng và socket

Quan sát một dịch vụ đang lắng nghe trên máy. Phân biệt địa chỉ local với địa chỉ remote, cổng local với cổng remote, và trạng thái lắng nghe với trạng thái kết nối. Sau đó tìm hiểu các thao tác socket thường gặp: `bind` gắn socket với địa chỉ/cổng cục bộ, `listen` chờ kết nối TCP, `accept` nhận kết nối mới, `connect` chủ động kết nối, còn `send`/`recv` trao đổi dữ liệu.

### Chặng 3: học TCP như một luồng byte tin cậy

TCP bắt đầu bằng handshake ba bước: SYN, SYN-ACK và ACK. Sau khi thiết lập, hai đầu dùng số thứ tự và ACK để theo dõi dữ liệu; dữ liệu chưa được xác nhận có thể được truyền lại. TCP cung cấp dữ liệu theo thứ tự cho ứng dụng dưới dạng **luồng byte**, không bảo toàn ranh giới từng lần `send` của chương trình.

Hãy học riêng hai cơ chế thường bị nhầm:

- **Flow control** điều chỉnh lượng dữ liệu bên gửi dựa trên khả năng tiếp nhận và bộ đệm của bên nhận.
- **Congestion control** điều chỉnh tốc độ gửi để phản ứng với tình trạng tắc nghẽn trên mạng.

ACK và retransmission góp phần tạo độ tin cậy; chúng không đồng nghĩa TCP có thể bảo đảm ứng dụng đích đã xử lý hoặc lưu bền vững dữ liệu. Ứng dụng vẫn cần quy tắc xác nhận ở cấp nghiệp vụ nếu cần biết một thao tác đã hoàn tất.

### Chặng 4: học UDP như giao thức datagram gọn nhẹ

UDP gửi từng datagram và giữ ranh giới thông điệp ở phía nhận. UDP không tự thiết lập handshake, không bảo đảm giao hàng, thứ tự hay gửi lại, và không có cơ chế flow control/congestion control tích hợp tương đương TCP. Ứng dụng có thể bổ sung các cơ chế này nếu bài toán yêu cầu.

UDP thường phù hợp khi ứng dụng cần datagram độc lập, chấp nhận mất một phần dữ liệu hoặc tự kiểm soát cách phục hồi, chẳng hạn một số luồng thoại, trò chơi trực tuyến, truy vấn DNS và giao thức thời gian thực. Tuy nhiên, dùng UDP không tự động làm ứng dụng nhanh hơn: ứng dụng vẫn có thể cần handshake, mã hóa, xác nhận và gửi lại ở tầng cao hơn.

QUIC là ví dụ quan trọng: nó chạy trên UDP nhưng tự cung cấp nhiều chức năng giao vận như thiết lập kết nối, mã hóa, truyền dữ liệu tin cậy và điều khiển tắc nghẽn. Vì vậy, khi thấy UDP trong packet capture, không thể kết luận ứng dụng đang dùng một giao thức “không tin cậy” ở toàn bộ ngăn xếp.

### Chặng 5: kết nối kiến thức với phân tích gói tin

Sau khi hiểu header IP, port và hành vi TCP/UDP, hãy mở một capture trong Wireshark. Bắt đầu bằng việc tìm packet theo giao thức, rồi thu hẹp theo địa chỉ, cổng và cờ TCP. Đừng cố đọc mọi trường ngay từ đầu; hãy đặt một câu hỏi cụ thể cho mỗi lần quan sát, ví dụ “máy khách đã gửi SYN chưa?” hoặc “có datagram UDP nào được gửi đến cổng DNS không?”.

## 5. Công cụ nền tảng để tự quan sát

Các lệnh sau giúp kiểm tra cấu hình và thu thập dấu hiệu ban đầu. Tên lệnh có thể khác giữa Windows, Linux và macOS.

| Mục tiêu | Windows | Linux/macOS hoặc công cụ phổ biến |
|---|---|---|
| Xem cấu hình IP | `ipconfig /all` | `ip addr` (Linux), phần Network Settings hoặc `ifconfig` tùy hệ thống |
| Xem bảng định tuyến | `route print` | `ip route` (Linux), `netstat -rn` |
| Kiểm tra phản hồi ICMP | `ping <địa_chỉ>` | `ping <địa_chỉ>` |
| Xem các chặng mạng | `tracert <tên_miền>` | `traceroute <tên_miền>` |
| Tra cứu DNS | `nslookup <tên_miền>` | `dig <tên_miền>` hoặc `nslookup` |
| Xem socket/kết nối | `netstat -ano` | `ss -lntup` hoặc `netstat -an` |
| Kiểm tra cổng TCP | `Test-NetConnection <máy_chủ> -Port 443` trong PowerShell | `nc -vz <máy_chủ> 443` nếu có netcat |
| Bắt và phân tích packet | Wireshark | Wireshark hoặc `tcpdump -ni any 'tcp or udp'` trên Linux |

Wireshark có các display filter hữu ích khi mới bắt đầu:

| Bộ lọc | Ý nghĩa |
|---|---|
| `ip` hoặc `ipv6` | Chỉ xem packet IPv4 hoặc IPv6 |
| `tcp` | Chỉ xem segment TCP |
| `udp` | Chỉ xem datagram UDP |
| `tcp.port == 443` | TCP có cổng nguồn hoặc đích bằng 443 |
| `udp.port == 53` | UDP có cổng nguồn hoặc đích bằng 53 |
| `tcp.flags.syn == 1` | TCP segment có cờ SYN |
| `icmp` hoặc `icmpv6` | Xem thông điệp ICMP tương ứng |

Một vài giới hạn cần nhớ khi đọc kết quả:

- `ping` kiểm tra ICMP, không kiểm tra trực tiếp một cổng TCP hoặc UDP.
- `Test-NetConnection -Port` và `nc -vz` theo cách dùng trên kiểm tra kết nối TCP; chúng không chứng minh một dịch vụ UDP đang hoạt động.
- `netstat` hoặc `ss` cho biết socket trên máy đang quan sát; chúng không cho biết toàn bộ trạng thái ở máy đối diện.
- Capture chỉ nhìn thấy những packet đi qua giao diện và vị trí bắt gói. NAT, firewall, VPN, offload của card mạng và mã hóa có thể làm cách diễn giải phức tạp hơn.

## 6. Bài thực hành gợi ý

Bạn có thể thực hiện các bài sau trên máy của mình hoặc một môi trường lab được phép sử dụng.

1. **Khám phá cấu hình IP:** chạy `ipconfig /all` hoặc `ip addr`, ghi lại địa chỉ, tiền tố mạng, DNS và default gateway. Xác định địa chỉ nào thuộc loopback và địa chỉ nào thuộc giao diện đang kết nối mạng.
2. **Quan sát đường đi:** ping gateway, sau đó ping một địa chỉ ngoài mạng và chạy `tracert`/`traceroute`. Giải thích vì sao kết quả ping không đủ để kết luận một dịch vụ web đang hoạt động.
3. **Tìm một kết nối TCP:** mở một trang HTTPS, xem kết nối trong `netstat`/`ss` hoặc Wireshark. Xác định IP nguồn/đích, cổng tạm thời/cổng dịch vụ và các bước SYN, SYN-ACK, ACK nếu capture bắt đầu đủ sớm.
4. **So sánh TCP và UDP:** trong Wireshark, lọc lần lượt `tcp` và `udp`. Quan sát header, cổng và cách từng datagram/segment xuất hiện. Với UDP, dùng một ứng dụng hoặc bài lab UDP echo cục bộ để thấy mỗi lần gửi tạo một datagram riêng.
5. **Đặt giả thuyết khi có lỗi:** nếu tên miền không phân giải được, kiểm tra DNS; nếu không có route phù hợp, xem cấu hình IP/gateway; nếu TCP không bắt tay được, kiểm tra địa chỉ, cổng và chính sách lọc; nếu kết nối đã thiết lập nhưng ứng dụng lỗi, xem thêm log và giao thức tầng ứng dụng.

Khi thực hành, hãy ghi lại câu hỏi, lệnh hoặc bộ lọc đã dùng, kết quả quan sát và kết luận có thể rút ra. Phân biệt rõ điều gì đã được chứng minh và điều gì mới chỉ là giả thuyết.

## 7. Những nhầm lẫn thường gặp

- **“IP bảo đảm packet đến nơi.”** Không đúng. IP là dịch vụ best-effort; TCP hoặc logic của ứng dụng có thể bổ sung cơ chế phục hồi.
- **“Port 6 là TCP.”** Không đúng. `6` là số giao thức TCP trong header IPv4; port là trường riêng ở header TCP/UDP.
- **“TCP gửi từng message giống như ứng dụng gọi send.”** Không đúng. TCP cung cấp luồng byte; một lần ghi có thể được đọc thành nhiều lần và nhiều lần ghi có thể được đọc gộp lại.
- **“UDP luôn nhanh hơn TCP.”** Không thể kết luận như vậy. UDP có ít chức năng tích hợp hơn, nhưng hiệu năng thực tế phụ thuộc ứng dụng, mạng và các cơ chế mà ứng dụng phải tự bổ sung.
- **“Ping được thì cổng dịch vụ chắc chắn mở.”** Không đúng. ICMP và TCP/UDP là các giao thức khác nhau; cần kiểm tra đúng giao thức và cổng của dịch vụ.
- **“Không thấy packet trong capture nghĩa là packet không được gửi.”** Chưa chắc. Có thể bạn bắt sai giao diện, bắt đầu quá muộn, dùng sai bộ lọc hoặc packet không đi qua điểm capture đó.

## 8. Kiểm tra mức độ sẵn sàng

Trước khi chuyển sang bài chuyên sâu về TCP và UDP, hãy tự kiểm tra xem bạn có thể:

- [ ] Giải thích được dữ liệu ứng dụng được đóng gói qua tầng giao vận, IP và tầng liên kết.
- [ ] Đọc được một địa chỉ IPv4 có tiền tố `/24` và xác định hai địa chỉ có cùng mạng hay không.
- [ ] Nêu được vai trò của default gateway và router khi đích nằm ngoài mạng cục bộ.
- [ ] Giải thích được vì sao IP không bảo đảm giao hàng hoặc thứ tự packet.
- [ ] Phân biệt địa chỉ IP, port, socket và bộ năm giá trị của một luồng mạng.
- [ ] Nói được `ping` đang kiểm tra ICMP và vì sao nó không thay thế kiểm tra TCP/UDP.
- [ ] Tìm được một kết nối TCP hoặc datagram UDP trong Wireshark bằng bộ lọc phù hợp.

Nếu chưa chắc ở mục nào, hãy quay lại phần tương ứng và thực hiện bài thực hành trước khi học cơ chế nội bộ của TCP. Khi nền tảng IP và cổng đã rõ, handshake, ACK, retransmission, flow control, congestion control và socket sẽ dễ liên kết thành một bức tranh thống nhất hơn.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn gọn |
|---|---|
| IP address | Địa chỉ của giao diện mạng ở tầng Internet |
| CIDR prefix | Số bit dùng để xác định phần mạng của địa chỉ |
| Default gateway | Router mặc định nhận packet đi đến mạng khác |
| Route | Quy tắc chọn next hop hoặc giao diện để chuyển tiếp packet |
| TTL / Hop Limit | Giới hạn số chặng packet có thể đi qua |
| MTU | Kích thước packet tối đa trên một liên kết theo quy tắc của liên kết đó |
| Port | Số định danh điểm cuối giao vận trên một máy |
| Socket | Điểm cuối giao tiếp mà ứng dụng sử dụng qua hệ điều hành |
| Segment | Đơn vị dữ liệu của TCP |
| Datagram | Đơn vị dữ liệu độc lập của UDP |
| 5-tuple | Giao thức, IP nguồn, cổng nguồn, IP đích và cổng đích |
