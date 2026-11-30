# Đóng gói, tháo gói và đơn vị dữ liệu ở từng lớp

Khi một ứng dụng gửi dữ liệu qua mạng, dữ liệu không đi nguyên vẹn từ chương trình này sang chương trình kia dưới một định dạng duy nhất. Mỗi lớp mạng bổ sung thông tin điều khiển của mình để lớp tương ứng ở đầu nhận có thể xử lý dữ liệu. Quá trình thêm thông tin theo từng lớp được gọi là **đóng gói** (*encapsulation*); quá trình đọc và loại bỏ phần thông tin tương ứng ở đầu nhận được gọi là **tháo gói** (*decapsulation*).

Bài học thuộc chương **Nền tảng mạng** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Chủ đề kết nối cách ứng dụng, hệ điều hành, giao thức IP, Ethernet, card mạng và thiết bị định tuyến phối hợp khi truyền dữ liệu. Hiểu đơn vị dữ liệu ở từng lớp giúp đọc packet capture, phân tích MTU, xác định lỗi giao thức và giải thích vì sao cùng một nội dung ứng dụng lại được biểu diễn thành nhiều cấu trúc khác nhau trên đường truyền.

Sau bài này, bạn có thể:

- Giải thích encapsulation và decapsulation trong mô hình TCP/IP và OSI.
- Phân biệt dữ liệu ứng dụng, segment, datagram, packet, frame và bit.
- Nhận diện header, payload và trailer trong các giao thức phổ biến.
- Lần theo quá trình đóng gói HTTP qua TCP, IP và Ethernet.
- Giải thích vai trò của địa chỉ MAC, địa chỉ IP, port và thông tin kiểm tra lỗi.
- Phân biệt switch, router và host xử lý đơn vị dữ liệu nào.
- Mô tả MTU, fragmentation, segmentation và tác động của tunnel.
- Đọc packet capture theo lớp mà không nhầm ranh giới của các PDU.

## 1. Vì sao cần đóng gói dữ liệu?

Một ứng dụng gửi yêu cầu tới máy chủ cần nhiều loại thông tin để dữ liệu tới đúng nơi và được xử lý đúng cách:

- Ứng dụng cần biết nội dung yêu cầu và cách phân biệt các trường.
- TCP hoặc UDP cần biết port để chuyển dữ liệu tới đúng socket.
- IP cần địa chỉ nguồn/đích để chuyển packet qua các mạng.
- Ethernet hoặc Wi-Fi cần thông tin liên kết để chuyển frame trên chặng mạng cục bộ.
- Lớp vật lý cần biểu diễn frame thành tín hiệu hoặc bit để truyền trên môi trường.

Mỗi lớp giải quyết một phần vấn đề và dùng header (hoặc trailer) của giao thức mình để mang thông tin điều khiển. Payload của một lớp thường là PDU của lớp phía trên.

### 1.1. Ý tưởng đóng gói

Giả sử ứng dụng tạo một thông điệp HTTP. Khi dữ liệu đi xuống stack:

```text
HTTP message
    |
    v
TCP segment = TCP header + HTTP bytes
    |
    v
IP packet = IP header + TCP segment
    |
    v
Ethernet frame = Ethernet header + IP packet + FCS
    |
    v
Bits / tín hiệu trên môi trường truyền
```

Đây là mô hình khái quát cho Ethernet II không gắn VLAN và không tính các trường tiền tố vật lý. Giao thức khác có cấu trúc header/trailer khác; Wi-Fi, PPP, tunnel và các công nghệ liên kết khác không dùng nguyên cấu trúc Ethernet này.

### 1.2. Ý tưởng tháo gói

Ở đầu nhận, các lớp xử lý theo chiều ngược lại:

1. Lớp vật lý nhận tín hiệu và khôi phục bit.
2. Lớp liên kết kiểm tra frame, địa chỉ MAC và thông tin kiểm tra lỗi; payload được chuyển lên.
3. IP kiểm tra header và địa chỉ IP; payload được chuyển tới TCP hoặc UDP phù hợp.
4. TCP/UDP dùng port để phân phối dữ liệu tới socket.
5. Ứng dụng đọc payload và phân tích message theo giao thức ứng dụng.

Mỗi lớp chỉ xử lý phần thông tin thuộc giao thức của mình và chuyển phần dữ liệu còn lại lên lớp trên. Trên thực tế, một số bước có thể được thực hiện bằng phần cứng NIC, kernel, offload hoặc thư viện; mô hình lớp mô tả trách nhiệm logic chứ không bắt buộc mỗi lớp phải là một chương trình riêng.

## 2. PDU là gì?

**PDU (Protocol Data Unit)** là đơn vị dữ liệu mà một giao thức ở một lớp xử lý. Tên gọi PDU thay đổi theo lớp và theo tài liệu:

| Lớp trong mô hình TCP/IP | Ví dụ giao thức | Tên PDU thường dùng |
| --- | --- | --- |
| Application | HTTP, DNS, SSH | Message, data hoặc application data |
| Transport | TCP | TCP segment |
| Transport | UDP | UDP datagram |
| Internet / Network | IPv4, IPv6 | IP packet hoặc IP datagram |
| Link / Network access | Ethernet, Wi-Fi | Frame |
| Physical | Ethernet PHY, Wi-Fi PHY | Bits hoặc symbols/signals |

Một số giáo trình dùng từ segment rộng hơn cho PDU tầng vận chuyển, hoặc gọi dữ liệu IP là datagram. Vì vậy, hãy đọc cách đặt tên trong ngữ cảnh giao thức cụ thể. Điểm quan trọng là phân biệt đơn vị dữ liệu của từng lớp.

### 2.1. Payload của lớp dưới là PDU của lớp trên

Ví dụ với TCP/IP trên Ethernet:

- HTTP message là dữ liệu được TCP vận chuyển.
- TCP segment là payload của IP packet.
- IP packet là payload của Ethernet frame.
- Ethernet frame được biểu diễn thành chuỗi bit/tín hiệu trên môi trường vật lý.

Khi lớp dưới thêm header, nó không cần hiểu đầy đủ ý nghĩa nghiệp vụ của payload. Ethernet không cần biết payload là HTTP hay DNS; IP không cần hiểu nội dung câu lệnh HTTP; TCP không cần biết trường JSON trong message.

### 2.2. Không phải mọi lớp đều có một PDU riêng nhìn thấy được

PDU là khái niệm logic. Trong hệ thống thật, ranh giới có thể bị thay đổi bởi segmentation, aggregation, offload, tunnel hoặc cách packet capture được thực hiện. Một lần gọi API không nhất thiết tương ứng một PDU; một PDU cũng không nhất thiết tương ứng một lần đọc ở lớp trên.

## 3. Header, payload và trailer

Một PDU thường có thể gồm:

- **Header:** thông tin điều khiển ở đầu PDU, ví dụ địa chỉ, port, độ dài, sequence number hoặc loại giao thức.
- **Payload:** dữ liệu mà giao thức đang vận chuyển.
- **Trailer:** thông tin điều khiển ở cuối PDU, thường dùng để kiểm tra lỗi hoặc đánh dấu kết thúc.

Ví dụ cấu trúc Ethernet II:

```text
+----------------------+--------------------+------------------+
| Ethernet header      | Payload            | FCS (trailer)    |
+----------------------+--------------------+------------------+
| MAC đích, MAC nguồn, | Thường là IP packet| CRC-32           |
| EtherType, VLAN nếu  |                    |                  |
| có                   |                    |                  |
+----------------------+--------------------+------------------+
```

Header và trailer không phải lúc nào cũng có đủ trong mọi giao thức. IP có header nhưng không có trailer kiểm tra toàn bộ payload theo kiểu Ethernet FCS. TCP có header nhưng không có trailer riêng; checksum của TCP bao phủ header và payload TCP cùng pseudo-header IP.

### 3.1. Vì sao mỗi lớp cần header riêng?

Thông tin của một lớp phục vụ một phạm vi khác:

| Thông tin | Lớp | Câu hỏi được giải quyết |
| --- | --- | --- |
| HTTP method, path, content type | Application | Ứng dụng muốn thực hiện thao tác gì và nội dung có định dạng nào? |
| TCP source/destination port | Transport | Dữ liệu thuộc kết nối/socket nào? |
| TCP sequence/ACK number | Transport | Byte nào đã gửi, đã nhận và còn thiếu? |
| IP source/destination address | Internet | Packet cần đi từ host nào tới host nào? |
| IP TTL / Hop Limit | Internet | Packet còn được phép đi qua bao nhiêu hop? |
| MAC source/destination | Link | Frame cần được chuyển tới thiết bị nào trên liên kết hiện tại? |
| Ethernet FCS | Link | Frame có lỗi bit trong quá trình truyền trên liên kết không? |

Không nên dùng một loại địa chỉ thay thế cho loại khác. MAC address phục vụ chuyển frame trên một liên kết; IP address phục vụ định tuyến giữa các mạng; port xác định endpoint dịch vụ ở tầng vận chuyển.

## 4. Đóng gói theo mô hình OSI và TCP/IP

Hai mô hình thường dùng để học mạng:

| OSI | Vai trò khái quát | TCP/IP thường quy chiếu |
| --- | --- | --- |
| 7. Application | Giao tiếp và định dạng dữ liệu ứng dụng | Application |
| 6. Presentation | Biểu diễn, mã hóa, nén dữ liệu | Thường gộp vào Application |
| 5. Session | Quản lý phiên giao tiếp | Thường gộp vào Application hoặc thư viện |
| 4. Transport | Giao tiếp đầu cuối, port, độ tin cậy, flow control | Transport |
| 3. Network | Địa chỉ logic và định tuyến | Internet |
| 2. Data Link | Frame và truyền trên liên kết | Link / Network access |
| 1. Physical | Bit, tín hiệu và môi trường truyền | Link / Network access (thường mô tả chung) |

Mô hình OSI chia chức năng thành bảy lớp để phân tích. Mô hình TCP/IP thường được trình bày thành bốn hoặc năm lớp tùy tài liệu. Không nên ép mọi giao thức thực tế vào một lớp OSI duy nhất: TLS, DNS, ARP, VLAN và tunnel có thể nằm ở ranh giới hoặc phục vụ nhiều vai trò khác nhau tùy cách mô hình hóa.

### 4.1. Encapsulation trong mô hình năm lớp

```mermaid
flowchart TB
    A["Application data / message"] --> B["Transport PDU<br/>TCP segment hoặc UDP datagram"]
    B --> C["Internet PDU<br/>IP packet"]
    C --> D["Link PDU<br/>Frame"]
    D --> E["Physical<br/>Bits / symbols / signals"]
```

Mỗi bước đi xuống bổ sung thông tin điều khiển phù hợp. Ở chiều nhận, dữ liệu đi lên và phần header/trailer của từng giao thức được xử lý tại lớp tương ứng.

## 5. Ví dụ đóng gói một yêu cầu HTTP

Giả sử trình duyệt gửi một yêu cầu HTTP tới máy chủ web. Để minh họa, giả sử kết nối dùng TCP và packet được truyền trên Ethernet trong mạng LAN:

```http
GET /products HTTP/1.1
Host: example.test
Accept: application/json

```

Ứng dụng tạo các byte của HTTP request. Nếu dùng HTTPS, dữ liệu ứng dụng HTTP trước khi đi vào TCP thường được TLS mã hóa thành TLS records; khi đó TCP mang byte của TLS chứ không nhìn thấy HTTP plaintext. Trong ví dụ dưới đây, bỏ qua TLS để tập trung vào encapsulation cơ bản.

### 5.1. Tầng ứng dụng

Ứng dụng tạo message gồm request line, header và phần body (nếu có). Nội dung và ranh giới message do HTTP quy định. HTTP/1.1 có quy tắc framing riêng cho body như Content-Length hoặc Transfer-Encoding; HTTP/2 dùng frame ở tầng HTTP/2. TCP không tự hiểu các quy tắc này.

### 5.2. Tầng vận chuyển: TCP

TCP nhận byte từ ứng dụng và tạo segment. Header TCP có các trường như:

- Source port và destination port.
- Sequence number và acknowledgment number.
- Data offset, flags và receive window.
- Checksum và các TCP options nếu có.

Port đích thường là port dịch vụ của máy chủ; port nguồn thường là port tạm thời do client sử dụng. TCP segment có thể mang một phần hoặc nhiều phần byte của message ứng dụng.

### 5.3. Tầng Internet: IP

IP đặt TCP segment vào payload của IP packet. Header IPv4/IPv6 chứa địa chỉ IP nguồn và đích, trường xác định payload tiếp theo, cùng các trường điều khiển khác.

Ở đây, địa chỉ IP đích là địa chỉ của host đích (hoặc địa chỉ đích sau khi áp dụng các cơ chế mạng như NAT). Nếu host đích nằm ngoài mạng cục bộ, frame Ethernet đầu tiên thường được gửi tới MAC address của default gateway, không phải MAC address của server từ xa.

### 5.4. Tầng liên kết: Ethernet

Host đặt IP packet vào payload của Ethernet frame. Header Ethernet II thông thường chứa:

- MAC đích: MAC của next hop trên liên kết hiện tại.
- MAC nguồn: MAC của giao diện gửi trên liên kết.
- EtherType: chỉ loại payload, ví dụ IPv4 hoặc IPv6.

Frame Ethernet thường có FCS ở cuối để phát hiện lỗi truyền trên liên kết. VLAN tag 802.1Q có thể được chèn vào frame khi dùng VLAN trunk hoặc cấu hình phù hợp.

### 5.5. Tầng vật lý

NIC và PHY biến frame thành chuỗi bit/symbol/tín hiệu phù hợp với Ethernet PHY và môi trường truyền (cáp đồng, quang hoặc phương tiện tương ứng). Bên nhận khôi phục bit và chuyển frame lên logic liên kết.

### 5.6. Sơ đồ tổng hợp

```text
HTTP request bytes
  + TCP header (port, sequence, ACK, flags, ...)
  = TCP segment

TCP segment
  + IP header (source IP, destination IP, TTL/Hop Limit, ...)
  = IP packet

IP packet
  + Ethernet header (source MAC, destination MAC, EtherType)
  + Ethernet FCS
  = Ethernet frame

Ethernet frame
  -> bits / symbols / signals trên môi trường
```

Sơ đồ không thể hiện tất cả trường của các header. Mục đích là cho thấy PDU của lớp trên trở thành payload của lớp dưới.

## 6. Tháo gói ở máy nhận

Khi frame tới card mạng của server, dữ liệu được xử lý theo chiều ngược lại. NIC có thể kiểm tra FCS ở phần cứng và chuyển frame hợp lệ tới driver/kernel. Sau đó:

1. **Ethernet:** kiểm tra frame và EtherType, xác định payload là IPv4, IPv6 hoặc giao thức khác.
2. **IP:** kiểm tra header, địa chỉ đích, TTL/Hop Limit và trường giao thức kế tiếp; chuyển payload tới TCP hoặc UDP.
3. **TCP/UDP:** xác định socket phù hợp bằng port và thông tin endpoint; TCP sắp xếp byte, kiểm tra checksum và xử lý ACK/retransmission.
4. **Socket/application:** dữ liệu được cung cấp cho tiến trình đang nhận; ứng dụng phân tích message theo giao thức của mình.

Mỗi lớp chỉ loại bỏ hoặc xử lý header/trailer mà nó chịu trách nhiệm. HTTP parser không cần tháo Ethernet header; Ethernet không cần hiểu nội dung HTTP.

### 6.1. Tháo gói không nhất thiết là thao tác xóa byte vật lý

Trong phần mềm, decapsulation thường là cách mô tả việc lớp dưới chuyển một vùng dữ liệu hoặc buffer cùng metadata lên lớp trên. Kernel có thể điều chỉnh con trỏ tới payload, dùng nhiều buffer hoặc giữ metadata riêng thay vì sao chép và xóa header khỏi bộ nhớ.

Vì vậy, encapsulation/decapsulation là mô hình logic của giao thức. Cách triển khai bộ nhớ phụ thuộc hệ điều hành, driver và phần cứng.

## 7. Điều gì thay đổi khi packet đi qua switch và router?

Một điểm quan trọng: **frame liên kết thường kết thúc tại mỗi hop**, trong khi IP packet có thể tiếp tục qua nhiều router.

### 7.1. Switch lớp 2

Switch Ethernet học địa chỉ MAC nguồn trên các port và dùng bảng MAC để chuyển frame tới port phù hợp trong cùng VLAN. Trong hoạt động chuyển tiếp thông thường, switch xử lý header Ethernet và không cần tháo TCP/UDP để quyết định port đầu ra.

Nếu MAC đích chưa có trong bảng, switch có thể flood frame tới các port phù hợp trong VLAN (ngoại trừ port nhận), tùy loại frame và trạng thái bảng. Switch cũng có thể áp dụng VLAN, spanning tree, ACL hoặc các tính năng khác.

### 7.2. Router lớp 3

Router nhận frame trên một interface, xử lý header liên kết để lấy IP packet, kiểm tra header IP và tra bảng định tuyến. Nếu cần chuyển tiếp, router đóng gói IP packet vào frame mới phù hợp với liên kết đầu ra.

```text
Host A             Router                    Host B
  |                   |                         |
  | Ethernet frame 1  |                         |
  |------------------>|                         |
  |                   | bỏ header Ethernet cũ   |
  |                   | xử lý IP packet         |
  |                   | tạo Ethernet frame mới  |
  |                   |------------------------>|
  |                   |     Ethernet frame 2    |
```

Ở mỗi hop Ethernet:

- MAC nguồn/đích thay đổi theo hai interface của liên kết đó.
- IP nguồn/đích thường giữ nguyên trong định tuyến thông thường end-to-end, trừ khi có NAT, proxy hoặc cơ chế biến đổi địa chỉ.
- TTL của IPv4 giảm một tại mỗi router; Hop Limit của IPv6 cũng giảm một. Router cập nhật checksum header IPv4 khi TTL thay đổi; IPv6 không có header checksum.
- TCP segment thường được giữ nguyên khi router chỉ chuyển tiếp IP packet, nhưng các cơ chế như NAT có thể sửa port/địa chỉ và cập nhật checksum liên quan.

### 7.3. Default gateway và MAC next hop

Nếu host A muốn gửi packet tới IP ở mạng khác, host A so sánh địa chỉ đích với subnet của mình. Khi đích không nằm trong subnet cục bộ, host gửi frame tới MAC của default gateway. Host cần biết MAC gateway (thường qua ARP với IPv4 hoặc Neighbor Discovery với IPv6).

Router sau đó chọn next hop tiếp theo và dùng địa chỉ liên kết của interface đầu ra để tạo frame mới. Host A không cần biết MAC của server ở mạng xa; địa chỉ MAC chỉ có ý nghĩa trên liên kết cục bộ tương ứng.

## 8. Địa chỉ và trường điều khiển ở từng lớp

| Thành phần | Ví dụ | Phạm vi sử dụng |
| --- | --- | --- |
| Application identifier | HTTP path /products, DNS query name | Xác định tài nguyên hoặc thao tác ứng dụng |
| Port TCP/UDP | TCP 443, UDP 53 | Phân phối tới dịch vụ/socket trên host |
| IP address | IPv4/IPv6 source và destination | Định danh interface/điểm cuối trong hệ thống định tuyến |
| MAC address | Ethernet source/destination | Chuyển frame trên liên kết lớp 2 |
| Physical signal | Điện áp, ánh sáng hoặc sóng vô tuyến được mã hóa | Truyền bit trên môi trường |

Địa chỉ ở các lớp phối hợp với nhau:

- IP xác định host/interface đích ở phạm vi liên mạng.
- Port xác định ứng dụng hoặc socket nhận trên host.
- MAC xác định next hop trên liên kết hiện tại.
- Giao thức ứng dụng xác định message và tài nguyên logic.

Một máy có thể có nhiều interface, nhiều IP, nhiều địa chỉ MAC ảo hoặc nhiều socket. Vì vậy, không nên coi một địa chỉ MAC hay IP là danh tính người dùng hoặc danh tính dịch vụ có thể xác thực.

## 9. MTU, segmentation và fragmentation

Các lớp có giới hạn kích thước PDU. **MTU (Maximum Transmission Unit)** của một liên kết thường là kích thước payload lớp 3 tối đa mà liên kết có thể mang trong một frame, không tính header/trailer lớp 2. Với Ethernet phổ biến, MTU IP thường là 1500 byte, nhưng cấu hình và công nghệ có thể khác.

### 9.1. Segmentation ở TCP

TCP chia byte stream thành các segment phù hợp với MSS (Maximum Segment Size) và điều kiện truyền. MSS là giới hạn TCP payload mà endpoint quảng bá trong SYN. Với Ethernet MTU 1500 byte, MSS TCP IPv4 thường là 1460 byte nếu không có IP/TCP options làm thay đổi phần header được tính.

Đây là ví dụ điển hình:

```text
Ethernet MTU (IP packet):       1500 bytes
IPv4 header không options:        20 bytes
TCP header không options:         20 bytes
-------------------------------------------
TCP payload tối đa thường gặp:  1460 bytes
```

Nếu có TCP options, phần header tăng và kích thước payload trong một segment có thể nhỏ hơn. Các cơ chế offload cũng có thể làm packet capture trên host hiển thị buffer lớn hơn một segment thực sự đi trên dây.

### 9.2. IPv4 fragmentation

Nếu một IPv4 packet lớn hơn MTU của liên kết kế tiếp và không thể được gửi nguyên vẹn, router có thể phân mảnh packet khi cờ DF (Don't Fragment) không được đặt và các điều kiện IPv4 cho phép. Các mảnh có header IP riêng và được lắp lại ở host đích; việc lắp lại không diễn ra ở từng router trung gian.

Fragmentation làm tăng độ phức tạp và rủi ro mất toàn bộ datagram nếu thiếu một fragment. Trong thực tế, Path MTU Discovery thường được dùng để sender điều chỉnh kích thước packet thay vì dựa vào router fragmentation.

### 9.3. IPv6 và fragmentation

Router IPv6 không phân mảnh packet trên đường chuyển tiếp. Nếu packet quá lớn so với MTU của next hop, router loại bỏ packet và có thể gửi ICMPv6 Packet Too Big để nguồn điều chỉnh. Chỉ host nguồn mới có thể tạo fragment bằng Fragment extension header khi cần.

Do đó, không nên mô tả fragmentation IPv4 và IPv6 là cùng một cơ chế. Khác biệt này có ảnh hưởng đến cách cấu hình firewall và chẩn đoán lỗi Path MTU.

### 9.4. Tunnel và overhead

Tunnel thêm một header bên ngoài để mang packet gốc qua một mạng khác. Ví dụ, một IP packet có thể được bọc trong UDP/IP hoặc IP-in-IP; frame lớp 2 ở mạng vận chuyển lại bọc packet ngoài đó.

Mỗi header bổ sung làm tăng overhead và giảm phần dữ liệu còn lại trong MTU của đường truyền. Nếu không tính overhead tunnel, packet có thể vượt MTU và gây fragmentation, ICMP Packet Too Big hoặc black-hole MTU khi thông báo bị chặn.

### 9.5. Phân biệt segmentation, fragmentation và framing

| Thuật ngữ | Lớp thường liên quan | Ý nghĩa |
| --- | --- | --- |
| Application framing | Application | Chia byte stream thành message theo giao thức ứng dụng |
| TCP segmentation | Transport | Chia byte stream thành TCP segment |
| IP fragmentation | Internet / Network | Chia một IPv4 datagram thành fragment khi cần |
| Ethernet framing | Link | Đóng gói IP packet vào Ethernet frame |

Các thao tác này không thể thay thế cho nhau. Ví dụ, một HTTP message có thể được chia thành nhiều TCP segment; mỗi segment được đặt trong IP packet; mỗi IP packet được đặt trong một frame cho từng liên kết.

## 10. Kiểm tra lỗi ở từng lớp

Nhiều lớp có cơ chế kiểm tra lỗi nhưng phạm vi bảo vệ khác nhau:

| Cơ chế | Phạm vi kiểm tra | Giới hạn |
| --- | --- | --- |
| Ethernet FCS (CRC-32) | Frame trên liên kết Ethernet | Không bảo vệ end-to-end qua nhiều router; frame thường bị loại tại liên kết có lỗi |
| IPv4 header checksum | Chỉ header IPv4 | Không kiểm tra payload IP; IPv6 không có header checksum |
| TCP checksum | TCP header, payload và pseudo-header IP | Phát hiện lỗi truyền; không xác thực mật mã |
| UDP checksum | UDP header, payload và pseudo-header IP (theo quy tắc IPv4/IPv6) | IPv4 cho phép checksum bằng 0 trong một số trường hợp; IPv6 yêu cầu trong hầu hết trường hợp |
| TLS authentication/integrity | Record TLS giữa hai endpoint TLS | Phụ thuộc cấu hình, phiên bản và xác thực peer |
| Application checksum/hash | Dữ liệu theo quy tắc ứng dụng | Chỉ có ý nghĩa theo cách ứng dụng tính và xác minh |

CRC/FCS chủ yếu phát hiện lỗi ngẫu nhiên trên một liên kết. Checksum TCP/UDP mở rộng phạm vi tới hai endpoint vận chuyển nhưng không chống giả mạo có chủ ý như MAC mật mã hoặc chữ ký số. TLS bổ sung xác thực và bảo vệ toàn vẹn ở tầng cao hơn khi được cấu hình đúng.

## 11. Đọc packet capture theo từng lớp

Khi dùng Wireshark hoặc tcpdump, một packet capture thường hiển thị nhiều giao thức lồng nhau. Hãy đọc từ ngoài vào trong:

1. **Frame:** interface/link type, MAC nguồn/đích, VLAN tag, EtherType.
2. **IP:** phiên bản, source/destination IP, TTL/Hop Limit, protocol/next header, độ dài và fragment fields.
3. **TCP/UDP:** port nguồn/đích, flags, sequence/ACK hoặc length/checksum.
4. **Application:** HTTP, DNS hoặc giao thức khác nếu parser nhận diện được và dữ liệu không bị mã hóa.

Ví dụ một packet:

```text
Ethernet II
  Destination: MAC của gateway
  Source:      MAC của host client
  Type:        IPv4

Internet Protocol Version 4
  Source:      192.0.2.10
  Destination: 198.51.100.20
  Protocol:    TCP

Transmission Control Protocol
  Source Port:      51514
  Destination Port: 443
  Flags:            SYN
```

Đây là packet minh họa cho bước bắt đầu kết nối TCP; không có HTTP payload vì SYN dùng để thiết lập kết nối. Các địa chỉ thuộc dải tài liệu dùng minh họa, không đại diện một dịch vụ thực.

### 11.1. Capture ở host có thể khác frame trên dây

Packet capture trên máy gửi có thể được thực hiện trước khi NIC hoàn tất checksum hoặc segmentation offload. Vì vậy, công cụ có thể báo checksum chưa hợp lệ hoặc hiển thị một buffer lớn hơn segment thực sự truyền. Trên máy nhận, GRO/LRO có thể gộp nhiều segment trước khi packet capture nhìn thấy.

Khi cần xác nhận chính xác frame trên dây, hãy hiểu điểm capture, driver, NIC offload và có thể dùng capture tại switch mirror port hoặc thiết bị độc lập phù hợp. Không kết luận lỗi mạng chỉ từ một cảnh báo checksum trong capture ở host.

### 11.2. Checklist phân tích

- Xác định capture đang ở host gửi, host nhận hay thiết bị trung gian.
- Xác định giao thức liên kết thực tế: Ethernet, Wi-Fi, loopback, tunnel...
- Đọc EtherType hoặc trường tương đương để biết payload lớp trên.
- Đọc địa chỉ IP và trường protocol/next header.
- Xác định port và trạng thái TCP/UDP.
- Kiểm tra có fragmentation, retransmission, out-of-order hay MTU issue không.
- Xác định payload có bị TLS mã hóa hay không trước khi tìm HTTP/DNS plaintext.

## 12. Ví dụ tổng hợp: một packet đi qua hai mạng

Giả sử client A ở mạng 192.0.2.0/24 gửi packet tới server B ở mạng 198.51.100.0/24, đi qua router R. Các địa chỉ chỉ dùng minh họa:

| Thiết bị/interface | IP | MAC |
| --- | --- | --- |
| Client A | 192.0.2.10 | AA-AA-AA-AA-AA-AA |
| Router R phía A | 192.0.2.1 | R1-R1-R1-R1-R1-R1 |
| Router R phía B | 198.51.100.1 | R2-R2-R2-R2-R2-R2 |
| Server B | 198.51.100.20 | BB-BB-BB-BB-BB-BB |

Client A xác định server B nằm ngoài subnet cục bộ nên gửi Ethernet frame đầu tiên tới router R:

```text
Frame trên mạng A:
  Ethernet source MAC      = AA-AA-AA-AA-AA-AA
  Ethernet destination MAC = R1-R1-R1-R1-R1-R1
  IP source                = 192.0.2.10
  IP destination           = 198.51.100.20
```

Router R nhận frame, xử lý header Ethernet, tra route cho IP đích và tạo frame mới trên mạng B:

```text
Frame trên mạng B:
  Ethernet source MAC      = R2-R2-R2-R2-R2-R2
  Ethernet destination MAC = BB-BB-BB-BB-BB-BB
  IP source                = 192.0.2.10
  IP destination           = 198.51.100.20
```

Trong ví dụ không có NAT:

- MAC nguồn/đích đổi theo từng liên kết.
- IP nguồn/đích giữ nguyên.
- TTL giảm một khi router chuyển tiếp packet.
- Header checksum IPv4 được cập nhật sau khi TTL thay đổi.
- TCP port và sequence number không đổi chỉ vì router chuyển tiếp bình thường.

Nếu có NAT, firewall stateful, tunnel hoặc proxy, một số trường khác có thể được thay đổi hoặc đóng gói thêm. Vì vậy, khi phân tích thực tế phải biết đường đi và các thiết bị trung gian.

## 13. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Một lần gửi tạo ra một TCP segment và một lần nhận nhận đúng segment đó.” | TCP là byte stream; ranh giới lời gọi gửi/đọc không được bảo toàn. |
| “IP packet và Ethernet frame là một.” | IP packet là payload của frame lớp liên kết trên một chặng; router có thể đóng gói lại thành frame mới. |
| “MAC đích luôn là MAC của server.” | Khi server ở mạng khác, MAC đích trên frame đầu tiên thường là MAC của default gateway. |
| “Router chuyển tiếp nguyên Ethernet frame qua mọi mạng.” | Router xử lý frame vào, lấy IP packet và tạo frame mới trên interface ra. |
| “Port là địa chỉ của máy.” | Port xác định endpoint dịch vụ/socket ở tầng vận chuyển trên host; IP định địa chỉ mạng. |
| “Ethernet FCS bảo vệ dữ liệu end-to-end.” | FCS kiểm tra frame trên liên kết Ethernet; frame được tạo lại ở mỗi hop. |
| “MSS là kích thước message ứng dụng.” | MSS giới hạn TCP payload trong một segment; message ứng dụng có thể lớn hơn và trải qua nhiều segment. |
| “IPv4 và IPv6 fragmentation hoạt động giống nhau.” | Router IPv4 có thể fragment nếu điều kiện cho phép; router IPv6 không fragment packet khi chuyển tiếp. |
| “Packet capture báo checksum sai thì chắc chắn mạng làm hỏng packet.” | Capture trên host có thể xảy ra trước checksum/segmentation offload hoàn tất. |
| “Decapsulation luôn xóa header khỏi bộ nhớ.” | Đó là mô hình logic; triển khai có thể dùng buffer và metadata mà không sao chép/xóa byte. |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Khi một HTTP message được truyền qua TCP/IP/Ethernet, PDU nào trở thành payload của Ethernet frame?

**Trả lời:** IP packet. IP packet chứa TCP segment; TCP segment mang byte của HTTP message (hoặc TLS record nếu dùng HTTPS).

**Câu 2.** Phân biệt TCP segment, IP packet và Ethernet frame.

**Trả lời:** TCP segment là PDU tầng vận chuyển; IP packet là PDU tầng Internet mang segment; Ethernet frame là PDU liên kết mang IP packet trên một chặng Ethernet.

**Câu 3.** Client gửi packet tới server ở mạng khác. MAC đích của frame đầu tiên thường là ai?

**Trả lời:** MAC của default gateway/next hop trên liên kết cục bộ, không phải MAC của server từ xa.

**Câu 4.** Router chuyển tiếp packet từ Ethernet interface này sang Ethernet interface khác. Trường nào thường đổi và trường nào thường giữ nguyên nếu không có NAT?

**Trả lời:** Header Ethernet được tạo lại nên MAC nguồn/đích đổi; IP nguồn/đích thường giữ nguyên. TTL/Hop Limit giảm một và checksum IPv4 header được cập nhật.

**Câu 5.** MTU Ethernet 1500 byte, IPv4 header 20 byte và TCP header 20 byte, không có options. TCP payload tối đa thường gặp là bao nhiêu?

**Trả lời:** 1500 - 20 - 20 = 1460 byte.

**Câu 6.** Một message ứng dụng dài 5.000 byte có thể được gửi qua bao nhiêu TCP segment?

**Trả lời:** Có thể nhiều segment; số lượng phụ thuộc MSS, options, điều kiện truyền và cách stack chia dữ liệu. TCP không giữ message boundary.

**Câu 7.** Ethernet FCS có thể phát hiện lỗi trên toàn bộ đường đi qua nhiều router không?

**Trả lời:** Không. FCS kiểm tra frame của liên kết Ethernet hiện tại; mỗi hop tạo frame mới và có FCS tương ứng.

**Câu 8.** Vì sao IPv6 router không fragment packet khi chuyển tiếp?

**Trả lời:** Theo thiết kế IPv6, nguồn điều chỉnh kích thước packet dựa trên Path MTU Discovery; router gửi ICMPv6 Packet Too Big khi packet vượt MTU của next hop. Chỉ host nguồn mới có thể tạo fragment khi cần.

## Ghi nhớ

**Encapsulation** là quá trình mỗi lớp thêm header hoặc trailer để mang thông tin điều khiển; **decapsulation** là quá trình lớp tương ứng xử lý phần thông tin đó ở đầu nhận. PDU thường được gọi là application message/data, TCP segment hoặc UDP datagram, IP packet và link-layer frame; ở lớp vật lý, dữ liệu được biểu diễn thành bit/symbol/tín hiệu.

Hãy nhớ payload của lớp dưới thường là PDU của lớp trên. MAC phục vụ chuyển frame trên liên kết hiện tại, IP phục vụ định tuyến giữa các mạng, port phân phối tới socket và giao thức ứng dụng định nghĩa message. Router thường đóng gói IP packet vào frame mới ở mỗi hop; MTU, segmentation và fragmentation quyết định dữ liệu được chia như thế nào. Khi đọc packet capture, hãy đi từ frame vào IP, TCP/UDP rồi tới ứng dụng, đồng thời luôn xác định vị trí capture và các cơ chế offload.
