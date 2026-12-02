# Các lớp giao thức, mô hình TCP/IP và vai trò tham chiếu của OSI

Khi một trình duyệt tải trang web, dữ liệu đi qua nhiều thành phần: ứng dụng tạo yêu cầu HTTP, giao thức vận chuyển chuyển dữ liệu giữa hai tiến trình, IP đưa gói tin qua các mạng, Ethernet hoặc Wi-Fi chuyển frame trên từng liên kết, còn phần cứng mạng biến bit thành tín hiệu. Mỗi tầng giải quyết một nhóm vấn đề và cung cấp dịch vụ cho tầng phía trên.

Mô hình OSI và bộ giao thức TCP/IP giúp chia hệ thống mạng thành những lớp có trách nhiệm rõ ràng. OSI là mô hình tham chiếu gồm bảy lớp; TCP/IP mô tả bộ giao thức Internet đang được sử dụng rộng rãi với cách phân lớp gọn hơn. Hiểu cách hai mô hình liên hệ giúp xác định một lỗi thuộc ứng dụng, vận chuyển, định tuyến, liên kết dữ liệu hay đường truyền vật lý.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối mạng với hệ điều hành, tiến trình, bộ nhớ và kiến trúc máy tính. Người học sẽ lần theo một yêu cầu ứng dụng qua từng lớp, phân biệt địa chỉ MAC, địa chỉ IP và cổng, đồng thời hiểu cách đóng gói và tháo gói dữ liệu khi nó đi từ máy gửi đến máy nhận.

## 1. Vì sao cần chia mạng thành các lớp?

Truyền dữ liệu giữa hai ứng dụng đòi hỏi nhiều chức năng khác nhau. Ứng dụng cần một định dạng thông điệp chung; hai tiến trình cần cách trao đổi dữ liệu; các mạng cần cơ chế định địa chỉ và định tuyến; từng liên kết cần cách truy cập môi trường truyền; phần cứng cần tín hiệu để biểu diễn bit.

Nếu một giao thức phải giải quyết tất cả các vấn đề đó trong một khối duy nhất, việc thay đổi công nghệ mạng sẽ kéo theo thay đổi ở ứng dụng. Phân lớp tạo ra ranh giới và hợp đồng:

- Mỗi lớp cung cấp dịch vụ cho lớp phía trên.
- Mỗi lớp sử dụng dịch vụ của lớp phía dưới.
- Các giao thức cùng lớp ở hai đầu giao tiếp theo những quy tắc chung.
- Có thể thay một công nghệ ở một lớp mà không cần thiết kế lại toàn bộ hệ thống, miễn là giao diện và hành vi cần thiết vẫn được giữ.

Ví dụ, ứng dụng web có thể dùng HTTP trên TCP/IP qua Ethernet, Wi-Fi hoặc một kết nối di động. HTTP vẫn giữ ngữ nghĩa yêu cầu và phản hồi; tầng dưới thay đổi cách chuyển dữ liệu trên từng loại mạng.

## 2. Mô hình tham chiếu OSI gồm bảy lớp

OSI (Open Systems Interconnection) mô tả truyền thông mạng bằng bảy lớp, đánh số từ thấp lên cao:

| Lớp | Tên | Trách nhiệm chính | Ví dụ khái niệm/giao thức |
|---:|---|---|---|
| 7 | Application — Ứng dụng | Cung cấp dịch vụ mạng trực tiếp cho ứng dụng người dùng | HTTP, DNS, SMTP, SSH |
| 6 | Presentation — Trình bày | Biểu diễn dữ liệu, mã hóa ký tự, chuyển đổi định dạng, nén và mã hóa mật mã theo cách phân lớp OSI | ASN.1, định dạng dữ liệu, mã hóa ký tự, chức năng mã hóa/nén |
| 5 | Session — Phiên | Thiết lập, quản lý và kết thúc phiên; điều phối hội thoại và điểm đồng bộ | Quản lý phiên/hội thoại trong các hệ thống cần chức năng này |
| 4 | Transport — Giao vận | Trao đổi dữ liệu đầu cuối giữa các tiến trình; phân đoạn, ghép kênh, kiểm soát lỗi và luồng tùy giao thức | TCP, UDP, SCTP |
| 3 | Network — Mạng | Địa chỉ logic và chuyển tiếp gói tin giữa các mạng | IPv4, IPv6, ICMP, định tuyến IP |
| 2 | Data Link — Liên kết dữ liệu | Truyền frame trên một liên kết, địa chỉ cục bộ, phát hiện lỗi và điều khiển truy cập môi trường | Ethernet, Wi-Fi MAC, VLAN, PPP |
| 1 | Physical — Vật lý | Truyền bit qua môi trường bằng tín hiệu điện, quang hoặc vô tuyến | Cáp đồng, cáp quang, sóng vô tuyến, đặc tính tín hiệu |

Có thể nhớ theo hướng từ ứng dụng xuống phần cứng: ứng dụng → trình bày → phiên → giao vận → mạng → liên kết dữ liệu → vật lý. Khi nhận dữ liệu, các lớp xử lý theo chiều ngược lại.

```mermaid
flowchart BT
    L1["1. Physical — Tín hiệu và bit"] --> L2["2. Data Link — Frame và MAC"]
    L2 --> L3["3. Network — Packet và IP"]
    L3 --> L4["4. Transport — Segment/Datagram và port"]
    L4 --> L5["5. Session — Quản lý phiên"]
    L5 --> L6["6. Presentation — Biểu diễn dữ liệu"]
    L6 --> L7["7. Application — Giao thức ứng dụng"]
```

OSI là mô hình tham chiếu để phân tích và thiết kế. Không phải mọi hệ thống thực tế đều có một thành phần phần mềm riêng tương ứng chính xác với từng lớp. Nhiều giao thức Internet gộp chức năng của một số lớp OSI hoặc đặt chức năng ở ranh giới khác.

## 3. Mô hình TCP/IP và cách liên hệ với OSI

TCP/IP là tên bộ giao thức làm nền tảng cho Internet. Một cách trình bày phổ biến dùng bốn lớp:

1. **Application:** giao thức và định dạng mà ứng dụng sử dụng.
2. **Transport:** giao tiếp đầu cuối giữa các tiến trình, ví dụ TCP và UDP.
3. **Internet:** địa chỉ IP và định tuyến giữa các mạng.
4. **Link / Network Access:** truyền frame trên liên kết và các chức năng vật lý cần thiết để gửi bit.

Trong một số tài liệu giảng dạy, lớp Link được tách thành Data Link và Physical để tạo mô hình năm lớp. Cách tách này thuận tiện khi học Ethernet, Wi-Fi và tín hiệu đường truyền.

| TCP/IP bốn lớp | Lớp OSI gần tương ứng | Ví dụ |
|---|---|---|
| Application | Application, Presentation, Session (7–5) | HTTP, DNS, SMTP, SSH, định dạng dữ liệu, TLS theo cách phân tích chức năng |
| Transport | Transport (4) | TCP, UDP, SCTP |
| Internet | Network (3) | IPv4, IPv6, ICMP, định tuyến |
| Link / Network Access | Data Link và Physical (2–1) | Ethernet, Wi-Fi, cáp, sóng vô tuyến |

Sự tương ứng này mang tính khái niệm, không phải phép ghép một-một tuyệt đối. Ví dụ, TLS thường được đặt giữa ứng dụng và TCP trong mô hình triển khai phổ biến, nhưng chức năng bảo mật của nó có thể được giải thích bằng lớp Presentation trong cách nhìn OSI. HTTP/3 dùng QUIC trên UDP; QUIC cung cấp nhiều chức năng vận chuyển và bảo mật, nên không thể gán toàn bộ nó vào một lớp OSI duy nhất mà không đơn giản hóa.

## 4. Vai trò của từng lớp TCP/IP

### Application: ngữ nghĩa trao đổi giữa ứng dụng

Lớp ứng dụng xác định thông điệp, phương thức, trường dữ liệu và quy tắc trao đổi mà chương trình hiểu. Ví dụ:

- HTTP định nghĩa yêu cầu và phản hồi web.
- DNS định nghĩa cách hỏi và trả lời thông tin tên miền.
- SMTP định nghĩa cách chuyển thư điện tử giữa các hệ thống.
- SSH cung cấp giao thức truy cập và điều khiển từ xa an toàn.
- DHCP giúp máy khách nhận cấu hình mạng như địa chỉ IP, gateway và DNS server.

Ứng dụng thường gọi API socket hoặc thư viện mạng của hệ điều hành. Nó không cần tự tạo frame Ethernet hay điều khiển tín hiệu vô tuyến.

### Transport: giao tiếp giữa các tiến trình

Tầng giao vận dùng số cổng để đưa dữ liệu đến đúng dịch vụ hoặc socket ở máy đích. TCP cung cấp luồng byte tin cậy, có thứ tự, kiểm soát luồng và điều khiển tắc nghẽn. UDP cung cấp datagram với cơ chế tối thiểu, không bảo đảm giao hàng, thứ tự hay loại bỏ trùng lặp ở mức giao thức.

Một máy có thể đồng thời chạy web server, DNS resolver, SSH server và nhiều ứng dụng khác. Địa chỉ IP xác định máy/giao diện đích ở tầng mạng; cổng giao vận giúp phân biệt các endpoint ứng dụng.

### Internet: địa chỉ và định tuyến giữa các mạng

IP cung cấp địa chỉ logic và cơ chế chuyển tiếp datagram qua nhiều mạng. Router xem địa chỉ IP đích, tra bảng định tuyến và chọn next hop. IP là giao thức best-effort: bản thân IP không bảo đảm gói tin đến nơi, đến đúng thứ tự hoặc chỉ đến một lần.

ICMP hỗ trợ thông báo lỗi và chẩn đoán, chẳng hạn Destination Unreachable hoặc Time Exceeded. IPv4 và IPv6 có cấu trúc địa chỉ và một số quy tắc xử lý khác nhau, nhưng cùng phục vụ việc chuyển gói giữa các mạng.

### Link / Network Access: chuyển dữ liệu trên liên kết kế cận

Lớp liên kết dữ liệu đóng gói packet thành frame để truyền trên một liên kết cụ thể. Ethernet và Wi-Fi có định dạng frame, địa chỉ MAC và quy tắc truy cập môi trường riêng. Trong mạng Ethernet chuyển mạch, switch học địa chỉ MAC và chuyển frame đến cổng phù hợp trong LAN.

Lớp vật lý truyền chuỗi bit qua tín hiệu điện, quang hoặc vô tuyến. Tốc độ đường truyền, kiểu điều chế, đầu nối, băng tần và chất lượng tín hiệu thuộc những khía cạnh vật lý.

## 5. Đóng gói và tháo gói dữ liệu

Khi dữ liệu đi từ ứng dụng xuống mạng, mỗi lớp thêm thông tin điều khiển của mình. Quá trình này gọi là **encapsulation (đóng gói)**. Khi nhận dữ liệu, các lớp lần lượt đọc và loại bỏ phần thông tin tương ứng; đó là **decapsulation (tháo gói)**.

```mermaid
flowchart TD
    A["Application data"] --> B["TCP header + data"]
    B --> C["IP header + TCP segment"]
    C --> D["Link header + IP packet + trailer"]
    D --> E["Bits / tín hiệu trên môi trường"]
    E --> F["Frame tại máy nhận"]
    F --> G["IP packet"]
    G --> H["TCP segment"]
    H --> I["Application data"]
```

Các đơn vị dữ liệu giao thức (PDU) thường được gọi như sau:

| Lớp | PDU thường gọi | Thông tin tiêu biểu |
|---|---|---|
| Application | Data / Message | Nội dung và cấu trúc giao thức ứng dụng |
| Transport | TCP segment hoặc UDP datagram | Cổng nguồn/đích; TCP sequence/acknowledgment và flags |
| Internet / Network | IP packet hoặc datagram | IP nguồn/đích, TTL hoặc Hop Limit, protocol/next header |
| Data Link | Frame | MAC nguồn/đích, loại payload, FCS hoặc thông tin kiểm tra lỗi |
| Physical | Bits / symbols | Tín hiệu biểu diễn dữ liệu trên môi trường |

Tên PDU là quy ước phổ biến. Một số tài liệu gọi chung đơn vị tầng giao vận là segment; với UDP, thuật ngữ datagram chính xác hơn. Ở tầng ứng dụng, payload có thể là một phần thông điệp, một thông điệp hoàn chỉnh hoặc nhiều thông điệp tùy giao thức.

### Header và trailer

Header chứa thông tin điều khiển được đặt trước payload, ví dụ IP source/destination hoặc TCP port. Trailer được đặt sau payload trong một số giao thức liên kết; Ethernet thường có Frame Check Sequence (FCS) để phát hiện lỗi frame. Không phải lớp nào cũng có trailer.

Khi một ứng dụng gửi HTTP qua TCP/IP/Ethernet, dữ liệu HTTP trở thành payload của TCP; TCP segment trở thành payload của IP packet; IP packet trở thành payload của Ethernet frame. Frame được chuyển thành tín hiệu trên dây hoặc sóng vô tuyến.

## 6. Địa chỉ MAC, địa chỉ IP và cổng khác nhau thế nào?

Ba loại định danh thường xuất hiện trong cùng một kết nối nhưng giải quyết các bài toán khác nhau:

| Định danh | Lớp | Phạm vi và mục đích | Ví dụ |
|---|---|---|---|
| MAC address | Data Link | Địa chỉ giao diện trên liên kết/LAN; dùng để chuyển frame đến next hop trên liên kết hiện tại | `00:1A:2B:3C:4D:5E` |
| IP address | Network | Địa chỉ logic dùng để định tuyến packet giữa các mạng | `192.0.2.10`, `2001:db8::10` |
| Port number | Transport | Xác định endpoint dịch vụ/socket trong một máy | TCP port `443`, UDP port `53` |

MAC address không thay thế IP address. Khi máy gửi dữ liệu đến một máy ở mạng khác, frame Ethernet thường có MAC đích là MAC của default gateway (next hop), còn IP đích vẫn là địa chỉ của máy cuối. Router nhận frame, bỏ phần đóng gói liên kết cũ, xử lý IP packet rồi đóng gói lại packet vào frame mới trên liên kết tiếp theo.

Với IPv4 trong LAN, ARP thường tìm MAC tương ứng với địa chỉ IPv4 của next hop. Với IPv6, Neighbor Discovery (ND) dùng ICMPv6 để thực hiện chức năng khám phá láng giềng. Cơ chế này cho thấy địa chỉ tầng liên kết được giải quyết theo từng liên kết, trong khi IP hỗ trợ định tuyến qua nhiều mạng.

## 7. Thiết bị mạng thường hoạt động ở lớp nào?

| Thiết bị/chức năng | Lớp thường gắn với | Hoạt động chính |
|---|---|---|
| Repeater, hub | Physical (1) | Tái tạo hoặc phát lại tín hiệu/bit trên môi trường |
| Ethernet switch | Data Link (2) | Chuyển frame dựa trên MAC address; VLAN phân chia miền broadcast logic |
| Router | Network (3) | Chuyển tiếp IP packet dựa trên bảng định tuyến |
| Firewall stateful | Nhiều lớp, thường xét L3/L4 và có thể cao hơn | Áp dụng chính sách theo địa chỉ, giao thức, cổng và trạng thái kết nối |
| Load balancer | L4 hoặc L7 tùy loại | Phân phối kết nối theo IP/port hoặc hiểu nội dung giao thức ứng dụng |
| Proxy HTTP | Application (7) | Nhận và xử lý yêu cầu HTTP, có thể xác thực, cache hoặc chuyển tiếp |

Phân lớp thiết bị chỉ là cách mô tả chức năng chính. Thiết bị hiện đại có thể kết hợp nhiều chức năng, ví dụ switch layer 3 vừa chuyển frame vừa định tuyến IP; firewall có thể phân tích cả metadata ứng dụng.

## 8. Ví dụ xuyên suốt: trình duyệt mở một trang HTTPS

Giả sử máy tính A mở `https://www.example.com`. Địa chỉ IP của máy chủ chưa có trong cache DNS. Luồng dưới đây mô tả các bước khái quát; chi tiết phụ thuộc DNS cache, proxy, TLS, HTTP version và cấu hình mạng.

1. **Ứng dụng:** trình duyệt phân tích URL, cần phân giải hostname và chuẩn bị yêu cầu HTTP.
2. **DNS:** stub resolver gửi truy vấn DNS đến resolver được cấu hình. Kết quả có thể là bản ghi A hoặc AAAA; resolver có thể trả từ cache hoặc thực hiện truy vấn tiếp.
3. **Transport:** với HTTPS qua HTTP/1.1 hoặc HTTP/2, trình duyệt thường thiết lập TCP đến cổng 443 rồi thực hiện TLS handshake. Với HTTP/3, trình duyệt dùng QUIC trên UDP; QUIC tích hợp cơ chế bảo mật và chức năng vận chuyển.
4. **Internet:** IP packet mang địa chỉ nguồn của máy A và địa chỉ đích của server (có thể thay đổi do NAT hoặc proxy trên đường đi). Router chuyển packet theo bảng định tuyến.
5. **Link:** trên LAN, máy A đóng gói IP packet vào frame Ethernet hoặc Wi-Fi. Nếu server ở mạng ngoài, MAC đích của frame đầu tiên thường là MAC của default gateway.
6. **Physical:** frame được biểu diễn thành tín hiệu trên cáp hoặc sóng vô tuyến.
7. **Tại server:** các lớp xử lý theo chiều ngược lại. IP đưa payload đến TCP hoặc UDP tương ứng; transport đưa dữ liệu đến socket; TLS và HTTP xử lý nội dung ứng dụng.
8. **Phản hồi:** server gửi dữ liệu theo chiều ngược lại. Trình duyệt nhận, giải mã TLS nếu có, phân tích HTTP và hiển thị nội dung.

```mermaid
sequenceDiagram
    participant B as Browser
    participant OS as OS / TCP-IP stack
    participant GW as Router / Gateway
    participant S as Web server
    B->>OS: DNS lookup và yêu cầu kết nối
    OS->>GW: Frame chứa IP packet tới server
    GW->>S: Chuyển tiếp qua các mạng
    S-->>GW: Packet phản hồi
    GW-->>OS: Frame trên LAN của máy A
    OS-->>B: Dữ liệu qua socket
```

Địa chỉ MAC nguồn/đích trong frame thay đổi theo từng liên kết. Địa chỉ IP nguồn/đích thường được giữ qua các router, ngoại trừ trường hợp NAT, tunnel hoặc proxy làm thay đổi cách nhìn địa chỉ. Router giảm TTL của IPv4 hoặc Hop Limit của IPv6 khi chuyển tiếp. Port TCP/UDP xác định endpoint giao vận và cũng có thể bị NAT ánh xạ lại.

## 9. TCP và UDP ở lớp giao vận

TCP và UDP đều dùng port để ghép kênh dữ liệu đến tiến trình, nhưng cung cấp dịch vụ khác nhau.

| Đặc điểm | TCP | UDP |
|---|---|---|
| Kiểu truyền | Luồng byte | Datagram |
| Thiết lập kết nối | Có handshake trước khi trao đổi dữ liệu thông thường | Không cần handshake của UDP |
| Độ tin cậy và thứ tự | Sequence number, ACK, retransmission và sắp xếp lại dữ liệu | Không bảo đảm giao hàng hoặc thứ tự |
| Kiểm soát luồng/tắc nghẽn | Có cơ chế trong TCP | Ứng dụng hoặc giao thức phía trên phải tự xử lý nếu cần |
| Ranh giới thông điệp | TCP không giữ ranh giới message của ứng dụng | Mỗi datagram giữ ranh giới riêng |
| Ví dụ sử dụng | HTTP/1.1, HTTP/2, SSH, SMTP | DNS thường dùng UDP; thoại/video thời gian thực; QUIC chạy trên UDP |

TCP cung cấp luồng byte tin cậy, không phải một chuỗi thông điệp có ranh giới như ứng dụng gửi. Nếu ứng dụng gửi hai lần `send()`, phía nhận có thể nhận dữ liệu qua một hoặc nhiều lần `recv()` với kích thước khác; ứng dụng cần tự định nghĩa framing của thông điệp.

UDP giữ ranh giới datagram nhưng không tự truyền lại khi mất gói. Ứng dụng dùng UDP phải chấp nhận mất gói hoặc tự triển khai cơ chế phục hồi nếu yêu cầu. QUIC là ví dụ về giao thức xây dựng trên UDP để cung cấp truyền tải tin cậy theo luồng và TLS tích hợp.

## 10. Đơn vị dữ liệu, MTU và phân đoạn

Mỗi lớp có giới hạn kích thước và quy tắc đóng gói riêng. MTU (Maximum Transmission Unit) của một liên kết cho biết kích thước payload tối đa mà liên kết có thể chuyên chở trong một frame theo định nghĩa của công nghệ đó. Với Ethernet thông thường, MTU IP phổ biến là 1500 byte; header/trailer Ethernet không được tính vào con số MTU IP này.

Transport có thể chia dữ liệu ứng dụng thành nhiều segment hoặc datagram. Với TCP, MSS (Maximum Segment Size) giới hạn lượng dữ liệu TCP tối đa trong một segment, thường được suy ra từ MTU đường truyền sau khi trừ header IP và TCP. Nếu packet IP lớn hơn MTU của liên kết kế tiếp, có thể phát sinh vấn đề fragmentation hoặc cần điều chỉnh kích thước gửi.

IPv4 hỗ trợ fragmentation theo các quy tắc của giao thức; router có thể phân mảnh nếu được phép và cần thiết. IPv6 router không phân mảnh packet trên đường đi; chỉ nguồn gửi mới có thể tạo fragment bằng Fragment extension header. Nguồn thường dùng Path MTU Discovery để chọn kích thước packet phù hợp. Thực tế vận hành thường ưu tiên tránh fragmentation bằng cách chọn kích thước segment phù hợp.

Không nên nhầm lẫn:

- **Segmentation:** tầng giao vận chia dữ liệu thành các đơn vị nhỏ phù hợp với giao thức.
- **IP fragmentation:** tầng IP chia một packet thành các fragment để đi qua liên kết có MTU nhỏ hơn (IPv4 có cơ chế này; IPv6 chỉ nguồn mới phân mảnh).
- **Framing:** tầng liên kết dữ liệu đặt packet vào frame của một liên kết cụ thể.

## 11. Phân tích lỗi theo lớp

Mô hình lớp giúp khoanh vùng lỗi. Một ứng dụng không kết nối được có thể gặp vấn đề ở nhiều tầng khác nhau:

| Triệu chứng | Lớp có thể liên quan | Kiểm tra gợi ý |
|---|---|---|
| Wi-Fi không kết nối hoặc cáp không có link | Physical / Data Link | Kiểm tra tín hiệu, cáp, access point, card mạng và trạng thái link |
| Máy không nhận được cấu hình IP | Link / Internet configuration | Kiểm tra DHCP, VLAN, DHCP relay và cấu hình giao diện |
| Có IP nhưng không tới được gateway | Data Link / Network | Kiểm tra ARP/ND, subnet mask/prefix, VLAN và gateway |
| Tới gateway nhưng không tới mạng đích | Network | Kiểm tra route, next hop, ACL, firewall và ICMP |
| IP đích truy cập được nhưng tên miền không phân giải | Application (DNS) | Kiểm tra resolver, DNS record, cache và cổng UDP/TCP 53 |
| TCP connection bị timeout hoặc reset | Transport hoặc firewall | Kiểm tra port, listener, handshake, packet filtering và đường đi |
| TCP kết nối được nhưng HTTPS báo lỗi chứng chỉ | Bảo mật ứng dụng/TLS | Kiểm tra certificate, hostname, thời gian hệ thống và chuỗi tin cậy |
| HTTP trả 404 hoặc 500 | Application | Kiểm tra URL, route ứng dụng, server log và backend |

Một lớp có thể phụ thuộc trạng thái của lớp dưới. Ví dụ, DNS timeout có thể do resolver không phản hồi, nhưng cũng có thể do IP routing hoặc firewall ngăn truy cập. Cần dùng nhiều phép thử để phân biệt nguyên nhân thay vì chỉ gán lỗi theo tên giao thức.

## 12. Thực hành quan sát từng lớp trên Linux

Các lệnh sau giúp kiểm tra cấu hình và trạng thái mạng. Một số lệnh cần quyền quản trị hoặc gói công cụ bổ sung.

### Kiểm tra giao diện, địa chỉ và route

```bash
ip link
ip addr
ip route
ip neigh
```

- `ip link` hiển thị giao diện và trạng thái liên kết.
- `ip addr` hiển thị địa chỉ IP và prefix gắn với giao diện.
- `ip route` hiển thị bảng định tuyến, bao gồm default route nếu có.
- `ip neigh` hiển thị cache láng giềng như ánh xạ IPv4/ARP hoặc IPv6/ND.

### Kiểm tra kết nối và phân giải tên

```bash
ping -c 4 192.0.2.1
getent hosts www.example.com
dig www.example.com A
```

`ping` dùng ICMP Echo để kiểm tra khả năng trao đổi ở tầng IP; việc không có phản hồi không nhất thiết chứng minh host không hoạt động vì firewall có thể chặn ICMP. `getent hosts` kiểm tra phân giải tên qua cơ chế Name Service Switch của hệ thống. `dig` gửi truy vấn DNS và hiển thị response.

### Kiểm tra cổng và socket

```bash
ss -lntup
ss -tn
curl -v https://www.example.com/
```

`ss -lntup` liệt kê socket đang lắng nghe; `ss -tn` hiển thị kết nối TCP; `curl -v` cho thấy các bước kết nối, TLS và trao đổi HTTP ở mức chi tiết hơn.

### Quan sát packet

```bash
sudo tcpdump -ni any 'host 192.0.2.10'
sudo tcpdump -ni eth0 'tcp port 443'
```

`tcpdump` giúp quan sát frame/packet mà giao diện thấy được. Tên giao diện và cú pháp filter cần điều chỉnh theo hệ thống. Khi capture qua nhiều giao diện hoặc điểm trong đường đi, packet có thể xuất hiện với checksum chưa hoàn tất do checksum offload; điều đó không nhất thiết là lỗi trên dây.

## 13. Tương đương trên Windows

Windows có các công cụ tích hợp để quan sát nhiều tầng:

```powershell
ipconfig /all
route print
arp -a
ping 192.0.2.1
nslookup www.example.com
netstat -ano
Test-NetConnection www.example.com -Port 443
tracert www.example.com
```

`ipconfig /all` hiển thị cấu hình giao diện; `route print` xem bảng route; `arp -a` xem cache ARP IPv4; `nslookup` truy vấn DNS; `netstat -ano` xem socket và PID; `Test-NetConnection` kiểm tra kết nối TCP đến cổng; `tracert` dùng TTL/hop limit và phản hồi ICMP để ước lượng đường đi. Firewall có thể làm một số hop không trả lời, nên kết quả traceroute không nhất thiết liệt kê đầy đủ mọi router.

## 14. Các điểm dễ nhầm khi học mô hình lớp

**OSI là mô hình tham chiếu, TCP/IP là bộ giao thức được triển khai.** OSI giúp phân tích trách nhiệm; TCP/IP mô tả các giao thức thực tế của Internet. Không nên cố ép mọi giao thức vào một lớp OSI duy nhất nếu chức năng của nó trải qua nhiều lớp.

**Địa chỉ MAC không đi xuyên Internet như địa chỉ IP.** Frame được thay mới tại mỗi liên kết định tuyến. Router dùng IP để chọn next hop rồi tạo frame mới phù hợp với liên kết kế tiếp.

**IP không bảo đảm giao hàng.** IP cung cấp chuyển tiếp best-effort. TCP bổ sung độ tin cậy và thứ tự cho luồng byte; UDP giữ datagram nhưng không tự bảo đảm giao hàng.

**Cổng không phải địa chỉ máy.** IP xác định giao diện/đích ở tầng mạng; port xác định endpoint giao vận trong máy. Một dịch vụ có thể lắng nghe trên cùng port ở nhiều địa chỉ IP hoặc giao thức khác nhau.

**Mã hóa không chỉ thuộc một lớp duy nhất.** TLS có thể được mô tả ở ranh giới ứng dụng và giao vận trong TCP/IP; trong mô hình OSI, một số chức năng của nó gần với Presentation. Đây là ánh xạ chức năng, không phải vị trí bắt buộc.

**Một kết nối ứng dụng không phải lúc nào cũng tương ứng một TCP connection.** HTTP/2 có thể ghép nhiều stream trên một TCP connection; HTTP/3 dùng nhiều stream trong một kết nối QUIC qua UDP. Proxy, load balancer và connection pooling cũng làm thay đổi số lượng kết nối giữa các thành phần.

## 15. Checklist lần theo một thông điệp mạng

Khi phân tích một trao đổi dữ liệu, hãy trả lời theo thứ tự:

- [ ] Ứng dụng đang dùng giao thức và định dạng thông điệp nào?
- [ ] Dữ liệu đi qua TCP, UDP hay một giao thức vận chuyển khác?
- [ ] Cổng nguồn và cổng đích là gì; tiến trình nào sở hữu socket?
- [ ] IP nguồn và IP đích là gì; route nào được chọn?
- [ ] Next hop là ai và MAC đích của frame trên liên kết hiện tại là gì?
- [ ] Công nghệ liên kết là Ethernet, Wi-Fi hay loại nào khác?
- [ ] MTU có phù hợp với kích thước packet/segment không?
- [ ] Nếu lỗi xảy ra, bằng chứng nằm ở lớp nào và đã kiểm tra lớp dưới chưa?

## 16. Kết nối với hệ điều hành và hệ phân tán

Một ứng dụng thường dùng socket API để gửi và nhận dữ liệu. Kernel quản lý socket, bộ đệm, TCP/UDP, IP, route và giao diện mạng; driver giao tiếp với card mạng; thiết bị thực hiện truyền frame qua môi trường. Khi packet đến, card mạng và kernel xử lý theo cơ chế nhận, xác định giao thức, đưa payload đến socket phù hợp và đánh thức tiến trình đang chờ dữ liệu.

Phân lớp cho phép một ứng dụng giao tiếp qua nhiều công nghệ mạng mà vẫn giữ giao thức ứng dụng. Nó cũng tạo ra các điểm chẩn đoán: lỗi socket và port thuộc góc nhìn transport; lỗi route thuộc network; lỗi MAC/VLAN thuộc link; lỗi tín hiệu thuộc physical; lỗi định dạng yêu cầu thuộc application.

Trong hệ phân tán, mỗi máy chỉ nhìn thấy một phần đường đi và có thể gặp độ trễ, mất gói, phân vùng mạng hoặc lỗi thiết bị. Các lớp không loại bỏ những vấn đề đó, nhưng cung cấp cách chia nhỏ trách nhiệm và công cụ để quan sát. Khi lần theo đường đi từ ứng dụng đến tín hiệu, ta có thể giải thích dữ liệu được đóng gói thế nào, định danh ra sao và được chuyển qua từng mạng bằng cơ chế nào.
