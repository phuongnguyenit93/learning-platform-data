# Phân tích phân mảnh IPv4 và gói có cờ không phân mảnh

Một dịch vụ HTTPS kết nối TCP thành công nhưng tải nội dung lớn thường bị treo; gói nhỏ đi qua VPN bình thường, trong khi một số gói lớn biến mất. Kỹ sư bắt gói thấy `Don't Fragment (DF)` và thông điệp ICMP `Fragmentation needed`. Có phải router «bị lỗi phân mảnh» hay server «không hỗ trợ HTTPS»? **Chưa thể kết luận như vậy.** Cần biết gói nào vượt MTU ở chặng nào, router có được phép chia nhỏ gói IPv4 không, thông báo lỗi có quay về nguồn không, và tại sao endpoint không điều chỉnh kích thước gói.

Bài học thuộc chương **MTU và phân mảnh** của mô-đun **NETWORK_TROUBLESHOOTING**. Mục tiêu là đọc chính xác header IPv4, nhận diện phân mảnh và cờ DF, tính kích thước fragment, hiểu Path MTU Discovery (PMTUD) và thực hành đối chiếu packet capture, ICMP, log TCP/TLS/HTTP, định tuyến cùng tunnel. Cách tiếp cận là **đo bằng chứng theo từng chặng thay vì giảm MTU hay chỉnh firewall theo phỏng đoán**.

> **Dữ liệu ví dụ:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` là các dải IPv4 dành cho tài liệu; `10.20.30.40` là IP nội bộ minh họa. MTU, RTT, thời lượng và các dòng capture trong bài là **giả định**, không phải kết quả từ mạng thực. Chỉ đo endpoint được cấp quyền và tránh thu payload/token trong pcap không cần thiết.

## 1. Tại sao MTU ảnh hưởng tới một gói IPv4?

**Maximum Transmission Unit (MTU)** trên một interface ở ngữ cảnh IP thường là số byte lớn nhất mà interface có thể chở trong **một gói IP** không phải phân mảnh ở chặng đó. Với Ethernet thông dụng, IP MTU thường là **1.500 byte**; phần Ethernet header, FCS và các overhead lớp 2 khác **không tính vào 1.500 byte IP MTU** ấy. Tunnel, PPPoE, VPN, overlay hoặc cấu hình jumbo frame có thể thay đổi MTU hữu dụng.

Một IPv4 datagram chứa:

- **IPv4 header:** tối thiểu 20 byte nếu không có IP options; Internet Header Length (IHL) chỉ ra chiều dài header, có thể lớn hơn 20 byte.
- **IP payload:** TCP segment, UDP datagram, ICMP message hoặc nội dung của protocol IP khác.
- **Total Length:** độ dài **toàn bộ IPv4 packet** = IPv4 header + payload; trường dài 16 bit, giới hạn IPv4 datagram lý thuyết 65.535 byte (không nói rằng chặng Ethernet sẽ chuyển nguyên gói).

~~~mermaid
flowchart LR
    A["IPv4 packet\nTotal Length = header + payload"] --> B{"Total Length ≤ outgoing MTU?"}
    B -- "Có" --> C["Forward bình thường\n(nếu policy/route cho phép)"]
    B -- "Không" --> D{"DF = 1?"}
    D -- "Không" --> E["Router có thể phân mảnh IPv4\nnếu khả năng và policy cho phép"]
    D -- "Có" --> F["Không được phân mảnh\nDrop, thường gửi ICMPv4 3/4 về nguồn"]
~~~

**Path MTU (PMTU)** là kích thước IP packet lớn nhất có thể đi theo **một tuyến tại thời điểm xét** mà không cần phân mảnh trong IP path đó. Nó thường bị giới hạn bởi chặng có MTU nhỏ nhất, nhưng các chính sách encapsulation, tunnel, routing và thiết bị thực tế làm việc xác định nó phức tạp hơn việc xem MTU của NIC nguồn.

### Ba kích thước thường bị lẫn

| Thuật ngữ | Chỉ kích thước gì? | Ví dụ với IPv4 MTU 1500, không có IP options |
| --- | --- | --- |
| **MTU** | Gói IP tối đa của một chặng | 1500 byte **gồm IP header** |
| **TCP MSS** | Dữ liệu TCP hữu dụng tối đa trong một TCP segment, chịu giới hạn TCP/IP header và negotiated MSS | Thường **1460 byte** trong ví dụ header IPv4 20 + TCP 20, chưa xét tùy chọn và PMTU khác |
| **ICMP Echo data size** | Số byte dữ liệu do lệnh ping tạo, thường chưa tính ICMP header | **1472 byte** + ICMP 8 + IPv4 20 = 1500 byte |
| **UDP payload** | Dữ liệu ứng dụng trong UDP datagram, chưa tính UDP/IP headers | **1472 byte** + UDP 8 + IPv4 20 = 1500 byte |

Đừng cộng nhầm **ICMP 8 byte** với **TCP header 20 byte**. Đừng lấy TCP MSS cố định 1460 để kết luận mọi UDP/QUIC datagram đều phù hợp với tuyến; UDP không thương lượng TCP MSS. TCP segmentation do endpoint tạo nhiều segment **khác** việc router chia một IPv4 packet thành nhiều IP fragments.

## 2. Các trường IPv4 kiểm soát phân mảnh

Trong IPv4 header, các trường quan trọng:

| Trường | Ý nghĩa | Khi phân tích capture |
| --- | --- | --- |
| **Identification (ID)** | Giá trị được dùng để giúp receiver ghép các fragment của cùng datagram trong bối cảnh phân mảnh | So IP nguồn/đích, Protocol, ID và timestamp; **không dùng ID đơn lẻ** vì có thể lặp |
| **Flags: Reserved** | Một bit dành riêng, thông thường bằng 0 | Không nhầm với DF/MF |
| **Flags: DF (Don't Fragment)** | Nếu bằng 1, thiết bị chuyển tiếp **không được chia** datagram thành các fragment IPv4 | DF=1 không phải lỗi: chỉ gây vấn đề nếu packet vượt outgoing MTU |
| **Flags: MF (More Fragments)** | Bằng 1 nghĩa là còn fragment phía sau; fragment cuối có MF=0 | MF=0 **chưa đủ** xác định packet nguyên vẹn, phải xem offset |
| **Fragment Offset** | Vị trí dữ liệu của fragment trong IP payload gốc, tính theo **đơn vị 8 byte** | Offset=185 nghĩa là bắt đầu tại byte 1480 của payload gốc |
| **Total Length** | Số byte IPv4 header + dữ liệu trong **fragment hiện tại** | Không suy kích thước datagram gốc từ một fragment đầu |
| **IHL** | Kích thước IPv4 header theo từ 32-bit | Phải trừ đúng header; options có thể làm payload ít đi |
| **Protocol** | Giao thức được chở, ví dụ TCP=6, UDP=17, ICMP=1 | Không phải mọi fragment đều chứa TCP/UDP header |
| **TTL/Header Checksum** | Các trường IP được xử lý tại router | Header checksum được tính lại khi header thay đổi |

Minh họa cách phân biệt:

~~~text
Packet nguyên vẹn thông thường:
  DF=0 hoặc 1, MF=0, Fragment Offset=0

Fragment đầu:
  MF=1, Fragment Offset=0

Fragment ở giữa:
  MF=1, Fragment Offset>0

Fragment cuối:
  MF=0, Fragment Offset>0
~~~

**Quy tắc quan trọng:** `MF=0` có thể xuất hiện ở **gói hoàn chỉnh** hoặc **fragment cuối**. Để nhận diện gói đã phân mảnh, xem cả **MF và Fragment Offset**, cùng ID, IP nguồn/đích, Protocol. Một datagram được gửi với `DF=1` và `MF=0, offset=0` là tình huống rất bình thường trong PMTUD, không thể nói đó là «gói bị phân mảnh».

### Các bit DF/MF ở Wireshark

Trong phần Internet Protocol Version 4, thường có các trường tương ứng:

~~~text
Identification: 0x4a12
Flags: 0x2 (Don't Fragment)
    Reserved bit: Not set
    Don't fragment: Set
    More fragments: Not set
Fragment Offset: 0
Total Length: 1500
~~~

Đây là ví dụ hình thức hiển thị, không phải capture thật. Trường **Flags trong lời diễn giải GUI** có thể được hiển thị khác với cặp byte 16-bit chứa cả Flags và Offset; khi trích giá trị raw để so, hãy dùng **display fields và tài liệu đúng phiên bản công cụ**, không so nhầm hai hệ biểu diễn.

## 3. Tính chính xác các fragment khi DF=0

Giả sử một datagram IPv4 có **Total Length 2000 byte**, IPv4 header **20 byte** (không options). Như vậy **IP payload = 1980 byte**. Datagram cần vượt một chặng có outgoing IP MTU **1500 byte**, router được phép phân mảnh vì **DF=0**.

Mỗi fragment đều có **IPv4 header riêng 20 byte**. Với fragment **chưa phải cuối**, chiều dài dữ liệu phải phù hợp đơn vị **8 byte** để offset fragment kế tiếp biểu diễn được:

\[
\text{Payload mỗi fragment không cuối} =
\left\lfloor \frac{\text{MTU} - \text{IP header length}}{8}\right\rfloor \times 8
\]

Thay số: `floor((1500 − 20)/8) × 8 = 1480 byte`. Phần payload còn lại: `1980 − 1480 = 500 byte`.

| Fragment | IP header | IP payload | Total Length | Offset (đơn vị 8 B) | MF | DF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Thứ nhất** | 20 | 1480 | **1500** | **0** | **1** | 0 |
| **Thứ hai, cuối** | 20 | 500 | **520** | **185** | **0** | 0 |

Số `185` chính là `1480 / 8`. Cả hai fragment có cùng IPv4 **Identification**, IP nguồn, IP đích và Protocol theo datagram gốc. Dữ liệu gốc dài 1980 byte; trên wire có thêm một IPv4 header 20 byte so với datagram ban đầu, nên tổng độ dài IP của hai fragment là **2020 byte**, chưa tính overhead lớp 2.

~~~mermaid
flowchart TB
    A["Datagram gốc\nIPv4 header 20 B + payload 1980 B\nTotal Length 2000 B; DF=0"] --> B["Chặng MTU=1500 B\nrouter phân mảnh"]
    B --> C["Fragment #1\n20 + 1480 = 1500 B\noffset 0, MF=1"]
    B --> D["Fragment #2\n20 + 500 = 520 B\noffset 185, MF=0"]
    C --> E["Endpoint đích\nreassemble 1980 B payload"]
    D --> E
~~~

### Những chi tiết cần kiểm khi tính

1. **IP options:** IPv4 header không phải luôn 20 byte. Một số options được sao chép sang các fragment và một số không; kích thước header từng fragment có thể khác. Bảng ở trên **giả định không có options**.
2. **Fragment offset đơn vị 8 byte:** offset không tính bằng byte trực tiếp; `offset=185` có nghĩa payload bắt đầu ở byte `1480`.
3. **Fragment cuối:** có thể mang payload không chia hết cho 8; fragment **không cuối** cần payload theo bội số 8 để định vị fragment tiếp theo.
4. **Thứ tự:** fragment có thể tới sai thứ tự, trễ hoặc mất. Chúng **không phải TCP segments** và IP không tự bảo đảm retransmission.
5. **Đích ghép lại:** trong định tuyến IPv4 thông thường, router chuyển tiếp fragment, còn **endpoint đích** mới reassemble trước khi chuyển payload lên UDP/TCP. Nếu thiếu fragment, datagram gốc không thể hoàn tất.
6. **Router vẫn có thể drop:** DF=0 **cho phép** phân mảnh ở mức IPv4, nhưng firewall/policy, cấu hình hoặc giới hạn thiết bị có thể từ chối/loại gói; không được đồng nhất «DF=0» với «gói lớn chắc chắn đi qua».

### Một fragment mất làm mất gì?

Giả sử gói UDP lớn bị chia thành hai fragment. Đích nhận fragment đầu nhưng mất fragment cuối. UDP **không** có cơ chế retransmit fragment riêng; datagram chưa thể reassemble thành một UDP message hợp lệ. Ứng dụng có thể nhận **timeout**, mặc dù capture phía đích cho thấy **một số IPv4 fragments đã đến**.

Với TCP, TCP stack của endpoint có cơ chế truyền lại dữ liệu ở mức TCP segment khi không được ACK; việc này không có nghĩa router/IP tự gửi lại đúng fragment đã mất. TCP thường cố **giảm kích thước segment theo MSS/PMTU** để tránh phân mảnh IPv4. Lúc capture ở phía nhận, chỉ nhìn **TCP retransmission** mà không kiểm fragmentation/PMTU có thể bỏ sót nguyên nhân gốc.

## 4. DF=1: tại sao router không thể tự chia gói?

DF là viết tắt của **Don't Fragment**. Khi router chuẩn bị chuyển tiếp một IPv4 packet có **Total Length lớn hơn outgoing interface MTU**:

- **Nếu DF=0:** router **có thể phân mảnh IPv4** để phù hợp MTU (nếu được hỗ trợ và policy cho phép).
- **Nếu DF=1:** router **không được phân mảnh** datagram. Nó phải loại gói quá lớn và **thông thường phát ICMPv4 Destination Unreachable, Type 3 / Code 4** về phía nguồn để nguồn giảm kích thước.
- **Nếu DF=1 nhưng packet đã đủ nhỏ:** router có thể chuyển tiếp bình thường. Không phải cứ thấy DF là bị chặn.

Ví dụ một client gửi datagram **1500 byte, DF=1** qua tunnel có IP MTU hữu dụng **1400 byte**:

~~~text
Client -> Gateway: IPv4 Total Length=1500, DF=1
Gateway outgoing path MTU=1400
Gateway: không được fragment -> drop gói 1500 B
Gateway -> Client: ICMPv4 Destination Unreachable
                 Type=3, Code=4 (Fragmentation needed)
                 Next-Hop MTU=1400 nếu thông tin được cung cấp
Client: cập nhật PMTU / giảm packetization nếu TCP/IP stack hỗ trợ
~~~

Đây là **cơ chế PMTUD dự kiến**, không nhất thiết là hỏng thiết bị. **Sự cố** xảy ra nếu nguồn không nhận/không xử lý tín hiệu, ICMP bị chặn, packetization không điều chỉnh hoặc một phần đường đi thay đổi nhưng endpoint vẫn dùng PMTU cũ.

### Type/Code: đừng nhầm ba loại ICMP

| Trường hợp | ICMP type/code | Cách hiểu |
| --- | --- | --- |
| IPv4 cần phân mảnh nhưng DF ngăn | **Destination Unreachable Type 3, Code 4** | **Fragmentation needed**; thường liên quan PMTUD |
| IPv4 không có UDP listener | **Destination Unreachable Type 3, Code 3** | **Port Unreachable**, không phải vấn đề MTU |
| IPv4 TTL hết khi đang chuyển tiếp | **Time Exceeded Type 11, Code 0** | Có thể thấy trong traceroute; không phải Fragmentation needed |
| IPv6 router gặp gói quá lớn | **Packet Too Big Type 2, Code 0** của ICMPv6 | Khác type/code IPv4; router IPv6 **không phân mảnh** |

**IPv4 và IPv6 khác nhau:** router IPv6 **không chia fragment** của gói quá lớn; source có thể dùng IPv6 Fragment Header theo quy tắc IPv6 khi cần, còn đường truyền dùng ICMPv6 Packet Too Big. Không lấy lệnh/cách hiểu IPv4 DF chuyển thẳng thành cách đọc cờ phân mảnh IPv6.


## 5. Path MTU Discovery và «PMTU black hole»

**Path MTU Discovery (PMTUD)** giúp máy gửi biết kích thước packet phải tôn trọng trên tuyến, tránh router liên tục phân mảnh IPv4. Trong cơ chế IPv4 cổ điển theo RFC 1191:

1. Máy gửi tạo IPv4 packet có **DF=1** theo kích thước hiện tại.
2. Router phát hiện packet lớn hơn outgoing MTU nên **không được fragment**, phải drop.
3. Router cố trả **ICMPv4 Destination Unreachable Type 3/Code 4** tới nguồn, có thể mang giá trị **Next-Hop MTU**.
4. Source kiểm tra ICMP liên quan packet/flow nào, điều chỉnh PMTU/packetization và truyền các packet nhỏ hơn.
5. Các tầng TCP/UDP/ứng dụng nhận kết quả theo khả năng triển khai; việc cập nhật PMTU có thể thay đổi khi đường đi đổi.

~~~mermaid
sequenceDiagram
    participant C as Client (DF=1)
    participant G as Tunnel gateway (MTU 1400)
    participant S as Server
    C->>G: IPv4 packet 1500 B, DF=1
    Note over G: Outgoing MTU 1400, không thể fragment
    G-->>C: ICMPv4 Type 3 Code 4, next-hop MTU 1400
    Note over C: Cập nhật PMTU và giảm packetization
    C->>G: IPv4 packet ≤1400 B, DF=1
    G->>S: Forward qua chặng phù hợp
    S-->>C: Response theo mạng thực tế
~~~

### 5.1. ICMP Fragmentation Needed chứa gì cần đọc?

ICMPv4 lỗi thường chứa **outer IP header** với IP nguồn là thiết bị gửi thông báo và một đoạn **quoted original IP packet** cho phép máy nguồn ghép lỗi với packet gây ra nó. Khi điều tra, ghi:

- **IP nguồn của ICMP:** router/tunnel gateway có thể là người phát, không phải server đích.
- **ICMP type/code:** đúng `3/4` hay một loại khác như `3/3` Port Unreachable hoặc `11/0` Time Exceeded?
- **Next-Hop MTU:** có giá trị không, đơn vị byte, có hợp lý với tunnel/link đó không? Một số thiết bị cũ có thể không điền tin cậy.
- **Quoted IP source/destination, Protocol, Total Length, ID, DF:** lỗi tương ứng với IPv4 datagram nào?
- **Timestamp, interface và log router:** có khớp thời điểm ứng dụng treo và outgoing MTU không?

Thông điệp ICMP có thể bị giả mạo/rate-limit/chặn hoặc không phù hợp NAT flow; TCP/IP stack cần xác minh ngữ cảnh trước khi điều chỉnh PMTU. **Không hạ MTU của cả mạng chỉ dựa vào một gói ICMP đơn lẻ chưa đối chiếu**.

### 5.2. PMTU black hole: DF=1 nhưng không có phản hồi ICMP hữu ích

Một **PMTU black hole** có thể xảy ra khi packet lớn DF=1 bị router loại do MTU nhưng thông báo ICMP `3/4` không tới được source, hoặc source không thể sử dụng nó. Dấu hiệu thực tế:

- TCP SYN/SYN-ACK nhỏ đi được, ứng dụng báo **TLS handshake timeout** hoặc HTTP body lớn treo khi dữ liệu vượt kích thước có thể chuyển.
- UDP datagram nhỏ nhận phản hồi, UDP lớn thất bại hoặc chỉ vài fragment tới đích.
- Traffic qua VPN/tunnel lỗi theo kích thước gói, trong khi tuyến trực tiếp tốt.
- Một số packet bị TCP retransmission nhiều lần, nhưng không có ACK tương ứng từ phía nhận.

**Không thấy ICMP không chứng minh không có MTU issue**: gateway có thể không tạo ICMP, firewall chặn ICMP, NAT không trả thông điệp về flow, control plane rate-limit hoặc capture sai interface. Nhưng **ping lớn timeout cũng không tự chứng minh** PMTU black hole: ICMP Echo có thể bị chặn/rate-limit theo chính sách khác với TCP/UDP.

### 5.3. PMTUD, PLPMTUD, TCP và UDP khác nhau

| Cơ chế | Dựa vào tín hiệu nào? | Hạn chế cần nhớ |
| --- | --- | --- |
| **IPv4 PMTUD cổ điển** | ICMP Type 3/Code 4 khi DF=1 quá lớn | Nếu ICMP mất/bị chặn, có thể black hole |
| **Packetization Layer PMTUD (PLPMTUD)** | Probe/feedback ở tầng packetization/transport | Phụ thuộc stack/protocol và chính sách triển khai |
| **TCP MSS và segment sizing** | TCP MSS negotiation, PMTU cache, TCP options, stack logic | MSS clamp chỉ tác động TCP phù hợp, không chữa mọi UDP/QUIC |
| **UDP ứng dụng** | Lỗi socket/ICMP hoặc logic dò kích thước do ứng dụng thiết kế | UDP không tự retransmit các IP fragment bị mất |
| **QUIC/DPLPMTUD** | QUIC/UDP packetization, probe và path state theo triển khai | Không thể suy kết quả HTTP/3 từ TCP/443 |

Trong một số hệ điều hành, TCP stack có cơ chế dò giảm MTU khi nhiều lần retransmit packet lớn (black-hole detection/probing); không được giả định mọi hệ đều bật hoặc hoạt động giống nhau. Nếu thay **TCP MSS clamp** làm tải web hoạt động, điều đó **ủng hộ** hướng điều tra packetization/PMTU cho TCP, nhưng chưa xác định điểm giới hạn trên đường và **không** khắc phục UDP/QUIC một cách tự động.

## 6. Tunnel/VPN và sự khác biệt inner MTU – outer MTU

Khi traffic đi qua GRE, IPsec, VXLAN, WireGuard hoặc một loại tunnel, gateway có thể bọc **inner IPv4 datagram** trong **outer IP packet** với thêm header/overhead. Một inner packet 1500 byte có thể trở thành outer packet **lớn hơn MTU đường WAN**.

~~~mermaid
flowchart LR
    A["Inner IPv4 datagram\n1500 B"] --> B["Encapsulation\nOuter IP + tunnel headers"]
    B --> C["Outer packet\n>1500 B nếu thiếu headroom"]
    C --> D{"Outer path MTU 1500 B?"}
    D -- "Quá lớn" --> E["PMTUD/fragmentation/drop\nphụ thuộc DF/policy"]
    D -- "Phù hợp" --> F["Forward qua tunnel"]
~~~

Ví dụ có giả định rõ: outer path MTU **1500**, encapsulation tăng **60 byte** trên đường đó, vậy inner packet tối đa không phân mảnh xấp xỉ `1500 − 60 = 1440 byte`. **60 byte không phải overhead cố định của mọi tunnel**. Outer IPv4/IPv6, NAT-T, cipher, tùy chọn và cách đóng gói có thể làm con số thay đổi; phải kiểm thật.

| Điểm đo | Loại packet nhìn thấy | Điều dễ bị nhầm |
| --- | --- | --- |
| Client trước VPN | Inner IPv4/TCP/UDP | Tưởng NIC 1500 đảm bảo WAN MTU cũng 1500 |
| Tunnel ingress | Inner và cấu hình virtual interface | Quên encapsulation overhead |
| Tunnel WAN egress | Outer IPv4/IPv6 packet và DF khác | Gộp outer fragmentation với inner fragmentation |
| Tunnel remote WAN ingress | Outer packet hoặc fragment | Chưa thể kết luận inner đã được giải mã và giao tới app |
| Sau decapsulation | Inner packet tới đích qua route còn lại | Tưởng app đã nhận dù chưa thấy ở interface cuối |

### Inner DF và outer DF không phải lúc nào cũng giống

Trong tunnel, cần kiểm **DF của inner IPv4** và chính sách **outer DF** khi outer header là IPv4. Thiết bị có thể copy hoặc áp chính sách riêng cho DF theo loại tunnel. Một datagram inner với DF=0 không bảo đảm outer chắc được phân mảnh; ngược lại, outer path có thể báo ICMP `3/4` cho tunnel gateway, rồi gateway phải xử lý PMTU về inner source theo thiết kế.

**VLAN 802.1Q** thường tăng overhead lớp 2 nhưng không tự giảm IP MTU từ 1500 trên mọi thiết bị; còn **PPPoE** hoặc nhiều loại tunnel thực sự có thể giảm MTU IP hữu dụng. Đừng tính MTU bằng cách cộng mọi header theo trí nhớ: đọc interface/tunnel config và outer packet size tại đúng chặng.

## 7. Linux: phép thử có DF và xem tuyến

Các lệnh sau là phép đo có kiểm soát, không chỉnh cấu hình và chỉ gửi một số ICMP Echo tới endpoint **được phép**:

~~~bash
# Đọc interface, MTU, route và địa chỉ nguồn dự kiến:
ip -br address
ip -d link show
ip route get 198.51.100.20

# Ping IPv4 với DF; payload 1472 + ICMP 8 + IPv4 20 = 1500 B:
ping -4 -M do -s 1472 -c 3 198.51.100.20

# Tăng 1 byte để kiểm giới hạn trong cùng mô hình:
ping -4 -M do -s 1473 -c 3 198.51.100.20

# Nếu có tracepath, xem tín hiệu MTU theo đường probe của chính nó:
tracepath -n 198.51.100.20
~~~

`-M do` là lựa chọn trong nhiều bản **iputils ping** Linux dùng PMTU discovery với DF và ràng buộc PMTU ở kernel. Không phải mọi phiên bản ping/hệ điều hành có cùng option. `ping -s 1473` có thể báo `message too long` **ngay tại máy nguồn** khi vượt MTU interface hoặc PMTU đã cache, chứ không nhất thiết một router xa vừa phát ICMP.

Trong ví dụ IPv4 header 20 byte không options, ICMP Echo header 8 byte:

\[
\text{Ping data size} = \text{Path MTU} - 20 - 8
\]

| Giả định MTU trên path | IPv4 ping data `-s` | IPv4 packet total |
| ---: | ---: | ---: |
| 1500 | **1472** | 1500 |
| 1492 | **1464** | 1492 |
| 1440 | **1412** | 1440 |
| 1400 | **1372** | 1400 |
| 1280 | **1252** | 1280 |

Đây là bảng cho **IPv4 không IP options**. Nếu tunnel đóng gói thêm header trên path thì phải xác định đang thử **inner hay outer packet**. Echo Reply cần quay về nên kết quả bị ảnh hưởng cả tuyến về, định tuyến bất đối xứng và policy ICMP. Đường probe `tracepath` cũng có thể khác ứng dụng theo UDP/TCP/ECMP.

### Diễn giải kết quả DF ping

| Kết quả | Có thể nói | Không được kết luận ngay |
| --- | --- | --- |
| Echo Reply với data size N | ICMP probe có kích thước đó trao đổi thành công lúc thử | Mọi TCP/UDP packet tương tự đều đi qua |
| `message too long` từ kernel local | Source thấy kích thước vượt MTU/PMTU hiện đang dùng | Router xa chắc đã drop packet |
| Nhận ICMP Type 3/Code 4, quoted packet khớp | Một chặng thông báo lỗi PMTU cho probe | Tất cả dịch vụ hoặc cả link đã hỏng |
| Timeout không ICMP | Không thấy reply trong khoảng đo | MTU chắc nhỏ hơn N hay port bị đóng |
| Nhỏ thành công, lớn thất bại | Nên điều tra giới hạn kích thước/ICMP/policy | Đã tìm được chính xác router gây lỗi |

`tracepath` có thể giúp thấy ước lượng PMTU khi phản hồi ICMP phù hợp, nhưng ICMP/UDP filtering, rate-limit, thay route hoặc ECMP có thể làm kết quả không đầy đủ. Không dùng tracepath trống để loại trừ MTU issue.

## 8. Windows: DF trong ping không phải chứng cứ độc lập

Dùng PowerShell/CMD trên Windows:

~~~powershell
# Interface IPv4 và MTU cấu hình:
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias,NlMtu,ConnectionState

# Kiểm MTU các subinterface (tùy bản Windows):
netsh interface ipv4 show subinterfaces

# Ping IPv4 có DF, ICMP data size 1472, 3 lần:
ping -4 -f -l 1472 -n 3 198.51.100.20

# Thử mức ứng với MTU 1400 trong mô hình 20+8 byte:
ping -4 -f -l 1372 -n 3 198.51.100.20

# Phép thử TCP mới, KHÔNG phải phép đo PMTU:
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed
~~~

`ping -f` của Windows dành cho **Don't Fragment trên IPv4**; `-l` đặt độ lớn dữ liệu ICMP Echo, không phải toàn bộ IP packet. Không dùng kết quả lệnh `-f` IPv4 để suy chức năng IPv6 fragmentation. Nếu thấy thông báo tương đương **Packet needs to be fragmented but DF set**, vẫn phải phân biệt lỗi local PMTU với ICMP từ router trên đường.

`Test-NetConnection` mở một phép thử TCP với segment nhỏ; TCP/443 thành công **không loại trừ** PMTU black hole khi ứng dụng tải dữ liệu lớn. Một HTTP response hàng megabyte **không được gửi thành một datagram IP hàng megabyte**: TCP thực hiện segmentation. Hãy đo IP Total Length, TCP MSS, sequence/ACK và retransmission thật trên đường, thay vì lấy HTTP Content-Length làm kích thước IPv4 packet.


## 9. Đọc Wireshark: DF, MF, Offset và ICMP đúng gói

Khi Wireshark đã bắt được IPv4 packets, các **display filter** tham khảo:

~~~text
ip
ip.flags.df == 1
ip.flags.mf == 1
ip.frag_offset > 0
icmp.type == 3 && icmp.code == 4
ip.id == 0x4a12
~~~

Mỗi dòng là **một filter độc lập**. Nếu cần lọc tất cả IP fragments, có thể kết hợp:

~~~text
ip.flags.mf == 1 || ip.frag_offset > 0
~~~

Filter tìm ICMP PMTUD:

~~~text
icmp.type == 3 && icmp.code == 4
~~~

Điểm cần hiểu: **`ip.flags.df == 1` có thể match rất nhiều IPv4 packets hoàn toàn bình thường**, không nói những packet đó đã bị drop. Để xác định packet đang phân mảnh, xem **MF hoặc Fragment Offset khác 0**, cùng địa chỉ/Protocol/ID và chuỗi capture.

### 9.1. Khôi phục câu chuyện từ các fragments

Với datagram IPv4 `Total Length=2000` bị chia theo bài tính ở mục 3, một capture ở chặng sau router có thể thấy:

~~~text
Time     Source          Destination     ID       Total len  MF  Offset(raw)
0.0000   192.0.2.10      198.51.100.20  0x4a12   1500       1   0
0.0001   192.0.2.10      198.51.100.20  0x4a12    520       0   185
~~~

**Offset(raw)=185** trong bảng nghĩa là 185 đơn vị 8 byte, tức data của fragment thứ hai bắt đầu tại byte 1480. **Wireshark/pcap tool có thể hiển thị offset đã đổi sang byte** (1480) trong giao diện thay vì số raw 185; cần đọc đúng nhãn/đơn vị của field, không nhân 8 hai lần.

Nếu chỉ thấy mảnh đầu, có thể đoạn còn lại mất **hoặc** filter/điểm capture không thu đúng; không được viết «router xóa mảnh cuối» khi chưa có quan sát. Nếu thấy fragment cuối mà thiếu đầu, không có TCP/UDP header để phân biệt port dựa trên mảnh cuối; phải ghép IP source/dest, Protocol, Identification, timestamp và các mảnh liên quan.

### 9.2. Bẫy filter theo TCP/UDP port

Với IPv4 fragmentation, **TCP/UDP header thường chỉ xuất hiện trong fragment đầu**, còn fragment thứ hai/trở đi chỉ mang phần tiếp theo của IP payload. Vì vậy:

- Filter `udp.port == 443` có thể chọn được fragment đầu và bỏ sót fragment tiếp theo trong một số loại capture/dissector.
- Nếu chỉ bắt từ đầu bằng BPF `udp port 443` tại NIC, các IP fragments **không đầu** có thể không lọt filter, khiến pcap thiếu mảnh.
- Để đánh giá phân mảnh, nên bắt theo **source/destination IP + protocol**, trong phạm vi vừa đủ, hoặc dùng filter dành cho IPv4 fragments rồi ghép sau.
- Trong Wireshark, chế độ reassembly/display có thể làm view về UDP datagram khác số gói thật trên wire. Đếm **IP packets/fragments thật**, không coi một dòng reassembled là chỉ có một packet ngoài mạng.

Ví dụ bắt có giới hạn trên Linux:
 
~~~bash
# Bắt IPv4/ICMP liên quan đích; không phụ thuộc UDP dest port
# để tránh bỏ sót fragment không đầu.
sudo tcpdump -ni eth0 -vv -s 160 -c 120 \
  '(icmp or (ip and host 198.51.100.20))'

# Nếu đang điều tra UDP theo IPv4 Protocol=17, tránh chỉ lọc port:
sudo tcpdump -ni eth0 -vv -s 160 -c 120 \
  '(ip proto 17 or icmp)'
~~~

Thay `eth0`, đích và scope bằng thực tế được phép; `ip proto 17` có thể thu nhiều luồng UDP nên cần giới hạn thời gian/số gói. `-s 160` chỉ lấy đầu packet, thích hợp để đọc header trong tình huống đơn giản nhưng có thể không đủ nếu tunnel/options phức tạp. Pcap có thể chứa metadata nhạy cảm, phải bảo vệ theo chính sách.

### 9.3. Nhận biết các dấu hiệu từ ICMP

~~~text
IPv4 source (outer):     203.0.113.1 (gateway minh họa)
IPv4 destination:        192.0.2.10 (client)
ICMP:                    Destination Unreachable
Type:                    3
Code:                    4  (Fragmentation needed)
Next-Hop MTU:            1400   (nếu được cung cấp)
Quoted IPv4 destination: 198.51.100.20
Quoted IPv4 DF:          Set
Quoted IPv4 length:      1500
~~~

Ở đây, gói ICMP **được gateway gửi tới client**, còn quoted IPv4 packet là **datagram client đã cố gửi**. Không dùng outer destination của ICMP thay cho destination của dữ liệu gốc. Kiểm tính hợp lý của Next-Hop MTU với cấu hình tunnel/outgoing interface và xem client sau đó có giảm kích thước gói hay vẫn retransmit cùng kích thước cũ.

### 9.4. Bẫy ở capture trên host: TSO/GSO/GRO/LRO

Với **TCP Segmentation Offload (TSO)**, **Generic Segmentation Offload (GSO)** hoặc **Generic Receive Offload (GRO)/LRO**, capture tại host có thể hiển thị một packet nội bộ rất lớn hoặc nhiều TCP segments được gộp theo cách **không phản ánh trực tiếp packet Ethernet trên wire**.

Ví dụ capture tại sender có thể thấy một TCP buffer lớn được trao NIC, trong khi NIC chia nó thành các packets phù hợp MSS để phát ra. **Không gọi đó là IPv4 fragmentation tại router** khi chưa nhìn thấy các flags/offset và packet thật trên đường. Muốn so kích thước thực, ưu tiên capture ở điểm mạng thích hợp hoặc kết hợp NIC/OS counters, giữ rõ vị trí capture và offload đang hoạt động. Không tắt offload production chỉ vì pcap trông khác thường nếu chưa có phương án được phê duyệt.

## 10. Phân biệt TCP MSS, TCP segmentation và IPv4 fragmentation

Một kết nối TCP qua chặng IP MTU 1400 có thể hoạt động tốt nếu **TCP data segments nhỏ đủ**; không cần để router phân mảnh. Với IPv4 header 20 và TCP header 20, một ví dụ đơn giản:

\[
\text{TCP MSS phù hợp} \approx 1400 - 20 - 20 = 1360\ \text{byte}
\]

Đây là ví dụ **không IP/TCP options bổ sung** trong việc ước tính packet; TCP MSS trong SYN là giới hạn **TCP data** mà peer nhận, và TCP stack phải còn tính header options/PMTU thực khi packet hóa. Không suy ra tất cả TCP segment luôn đúng 1360 hoặc mọi nơi dùng cùng MSS.
 
### Những tín hiệu TCP cần so với PMTU

| Quan sát | Có thể gợi ý | Bằng chứng cần thêm |
| --- | --- | --- |
| SYN/SYN-ACK thành công, dữ liệu lớn đứng | PMTU black hole, loss, server stall hoặc TCP flow control | Packet lengths/DF, ICMP 3/4, retransmissions, receiver ACK/zero-window |
| TCP MSS được quảng bá 1460, path MTU thật khoảng 1400 | Sender có thể cần giảm segment theo PMTU | TCP stack sizing, IP Total Length trên wire, ICMP, route |
| Bật MSS clamp theo policy rồi HTTPS hoạt động | TCP packetization theo kích thước có liên quan | So SYN MSS, IP lengths trước/sau và path MTU, không bỏ qua UDP |
| TCP retransmit nhiều packet cùng kích thước lớn | Có thể mất theo MTU hoặc network congestion | Fragment/DF/ICMP, receiver capture, RTT/cwnd/drops |
| TCP receive window = 0 | **Flow control phía nhận**, không phải dấu hiệu trực tiếp MTU | ACK/window update/Recv-Q/app read rate |
| RTT tăng, cwnd giảm, loss ở cả gói nhỏ | Congestion/loss rộng hơn, không đặc trưng MTU | Capture hai đầu, interface counters, policy |

**MSS clamping không phải «giảm MTU của cả tuyến».** Đó là việc điều chỉnh TCP MSS advertised (thường trong SYN/SYN-ACK) để ảnh hưởng kích thước TCP data segments về sau. Cần kiểm **hướng dữ liệu nào** đang bị giới hạn, tunnel overhead và peer MSS. Một chiều upload có thể tốt nhưng download lỗi do path MTU hoặc route về khác; đừng chỉ kiểm một hướng.

### TLS/HTTP trông như lỗi MTU ra sao?

- **TLS handshake:** ClientHello/ServerHello có thể nhỏ; certificate chain hoặc extension nhiều có thể làm một số TLS records phải chia thành nhiều TCP segments; nếu packetization/path lỗi, ứng dụng có thể báo timeout/EOF/chứng chỉ đọc không trọn.
- **HTTP:** GET/HEAD nhỏ thành công, response body lớn treo; đó chỉ là **triệu chứng**. TLS record size hoặc HTTP body size **không bằng** kích thước một IPv4 packet.
- **gRPC/HTTP/2:** TCP connection h2 có thể established nhưng một RPC lớn timeout. Kiểm bytes được ACK, retransmissions, flow-control window và deadline; đừng gọi mọi `DEADLINE_EXCEEDED` là PMTU.
- **QUIC/HTTP/3:** chạy UDP, không sử dụng TCP MSS; cùng địa chỉ HTTPS nhưng HTTP/3 và HTTP/2 có thể đi theo policy/path khác nhau.

**Đừng tắt kiểm tra TLS hoặc nới firewall để «chạy được HTTPS»** khi nghi MTU. Trước tiên đo transport, IP packet size và ICMP; nếu thật sự cần chỉnh MSS/MTU, phải kiểm an toàn và phạm vi tác động.

## 11. UDP fragmentation, NAT và firewall stateful

Một UDP message có thể được đặt trong một IPv4 datagram lớn và **bị phân mảnh khi DF=0**. Tại receiver, chỉ khi có đủ fragments thì IP mới ghép thành datagram có thể chuyển lên UDP và ứng dụng. Mất một fragment có thể làm **toàn bộ UDP datagram không tới ứng dụng**.

| Trường hợp | Dấu hiệu | Nguy cơ chẩn đoán nhầm |
| --- | --- | --- |
| Fragment đầu tới server, mảnh sau bị drop | Server thấy IP fragment nhưng app không có UDP message | Quy thành ứng dụng không đọc UDP |
| Fragment sau thiếu UDP ports | Firewall/ACL chỉ nhìn port có thể cần reassembly/state | Filter theo `udp.port` khiến pcap thiếu fragment |
| NAT xử lý fragments | Bản dịch/conntrack cần liên hệ mảnh sau với datagram gốc | Mọi fragment được xử lý như UDP flow độc lập |
| Fragmentation timeout ở receiver | Fragment đầu đến nhưng không đủ mảnh để ghép kịp | Không nhận app response rồi mặc định cổng UDP đóng |
| Fragment overlap hoặc bất thường | Có thể bị firewall/IDS drop vì bảo mật | Nới rule fragment mà không xem rủi ro evasion |
| UDP DF=1 lớn hơn path | Router drop và có thể gửi ICMP Type 3/Code 4 | Nhầm thành UDP Port Unreachable Type 3/Code 3 |

**Các fragment không đầu không có đủ thông tin L4 port** để một thiết bị chỉ nhìn từng packet tự phân loại dịch vụ đơn giản. Stateful NAT, firewall và IDS có thể lưu context, xử lý mảnh, reassemble hoặc chặn bất thường. Thiết bị khác nhau về timeout, giới hạn bộ nhớ reassembly, chống **overlapping fragments** và chống né tránh filter (evasion).

Đừng khắc phục bằng cách **cho phép mọi IPv4 fragments không giới hạn**: fragment flood, overlap và memory exhaustion có rủi ro bảo mật. Hãy xác định ứng dụng thực cần UDP datagram kích thước nào, protocol có hỗ trợ packetization/PLPMTUD không, thiết bị nào drop và tại sao. Nên ưu tiên message size phù hợp thiết kế path thay vì cố tạo IPv4 fragments lớn trên Internet.

### DNS/UDP và QUIC

- **DNS:** truy vấn nhỏ có thể chạy, response lớn liên quan EDNS UDP payload size, TC bit và fallback TCP, hoặc bị chặn fragments. DNS trả `NXDOMAIN`/`SERVFAIL` là **response hợp lệ ở tầng DNS**, khác timeout do drop.
- **QUIC:** dùng UDP nhưng có packetization, ACK/connection IDs và recovery ở QUIC; path MTU/PMTUD có thể ảnh hưởng Initial và dữ liệu lớn khác nhau. Không dùng kết quả TCP/443 thay thế phép đo UDP/443.
- **RTP/VoIP:** jitter/loss và UDP datagram sizes liên quan trải nghiệm thoại/video; phải xem cả thống kê receiver thay vì chỉ từ ping.

Nếu chỉ thấy **ICMP Port Unreachable**, đừng kết luận path MTU; hãy kiểm Type 3/Code 3 khác Type 3/Code 4. Khi không thấy ICMP, dùng capture hai đầu và counter NAT/firewall để khoanh vùng datagram mất.


## 12. Khoanh vùng theo hai chiều và nhiều điểm quan sát

**Một packet không xuất hiện trong capture không đồng nghĩa nó chưa từng được gửi.** Nếu nghi fragment bị drop trên firewall/tunnel, tạo bảng theo dõi **cùng một datagram/flow** ở nhiều điểm:

~~~mermaid
flowchart LR
    C["Client capture\nIPv4 total length, DF, ID"] --> L["LAN gateway ingress"]
    L --> T["Tunnel ingress\ninner -> outer"]
    T --> W["Tunnel WAN egress\nouter packet/ICMP"]
    W --> R["Remote tunnel ingress"]
    R --> S["Server/receiver\nfragment reassembly/ACK"]
    W -. "ICMP Type 3 Code 4 nếu quá MTU và DF" .-> C
    S -. "Response/ACK theo return path" .-> C
~~~

| Điểm đo | Đối chiếu được | Nếu thiếu dữ liệu cần làm gì? |
| --- | --- | --- |
| **Client TCP/IP** | Gói đã được OS/NIC gửi, local PMTU, retransmission, ICMP nhận | Kiểm offload/capture trước NIC, source interface và actual route |
| **Gateway LAN ingress** | Inner packet thực tới gateway, Total Length/DF/MF/ID | Nếu không có, kiểm L2/VLAN, route, local firewall hoặc filter |
| **Tunnel WAN egress** | Outer packet đã encapsulate, kích thước/DF và source outer | Nếu không có, xem encapsulation/drop reason/MTU và ICMP |
| **Remote WAN ingress** | Outer packet/fragment thực tới peer | Nếu thiếu, kiểm path WAN, ACL, return ICMP, ECMP |
| **Sau decapsulation** | Inner IP fragments còn đủ để chuyển tiếp tới server | Kiểm tunnel reassembly/drop counters, inner routing |
| **Server ingress** | IP fragments có đầy đủ, TCP/UDP payload có tới stack | Nếu một mảnh thiếu, kiểm fragment filtering/reassembly timeout |
| **Response/ACK path** | Phản hồi có trở lại client đúng IP/route không | Phân biệt blackhole chiều đi và chiều về |

Ghi **interface, timestamp, VLAN/VRF/namespace, IP nguồn/đích và chiều**. NAT có thể thay đổi tuple, tunnel có thể thay đổi **Protocol và Identification của outer IP**. Không dùng IP ID của outer packet để ghép trực tiếp với inner datagram. Nếu có load balancer, mỗi nhánh có thể kết thúc TLS/TCP và tạo flow mới; phải đối chiếu theo request ID/connection metadata khi không còn cùng 5-tuple.

### Quan sát firewall: đừng chỉ nhìn allow/deny

Cần phân biệt:

- **Fragmentation Needed được phát** nhưng phản hồi ICMP bị policy khác chặn.
- **DF=0 packet bị drop** do firewall policy không chấp nhận fragments, thiếu reassembly state hoặc giới hạn tài nguyên.
- **IPv4 fragment không đầu** bị lọc vì không có TCP/UDP header/port ở chính fragment đó.
- **Packet có DF=1 đã đủ nhỏ** nhưng vẫn bị drop do ACL/routing; DF không liên quan nguyên nhân.
- **Tunnel đã fragment outer packet** nhưng remote tunnel peer thiếu fragments, dẫn tới việc không thể decapsulate.
- **CPU/control-plane rate limiting** khiến số lượng ICMP quan sát không tương ứng số packet bị loại.

Nếu counter `frag_needed`, `fragment_drop`, `mtu_exceeded` hoặc tương tự có trong thiết bị, tên và nghĩa phụ thuộc hãng; ghi **định nghĩa bộ đếm và hướng interface**. Không suy ra số fragment mất bằng cách lấy chênh lệch packet count của toàn interface đang có nhiều flow.

### Một phép đối chứng đúng cách

Giữ cố định hostname/IP, route, giao thức, source interface và số lần thử. Chỉ thay **kích thước IPv4 packet** và **DF** trong phạm vi được phép. Nếu nhỏ thành công, lớn DF=1 nhận ICMP 3/4, lớn DF=0 xuất hiện thành những mảnh đầy đủ ở server, bằng chứng cho thấy **giới hạn MTU ở đúng chặng đã đo**. Nếu lớn DF=0 cũng lỗi, kiểm firewall fragment policy và reassembly, không mặc định «router không fragment được».

Chú ý: lệnh ping DF với kích thước được đặt thử **không bảo đảm ứng dụng thực gửi packet giống hệt** về đường đi/ECMP, IP protocol, tunnel options và DSCP. Đối chứng chỉ hỗ trợ chẩn đoán, kết luận phải gắn với flow lỗi thực.

## 13. Bảy ca chẩn đoán thực hành

### Ca A — HTTPS tải nhỏ tốt, tải lớn treo qua VPN

**Triệu chứng giả định:** browser gọi GET health trả `200` nhanh. Một HTTPS download lớn qua tunnel thường timeout; đường trực tiếp không bị. TCP handshake/TLS bước đầu thành công, sau đó server retransmit các segment lớn.

**Đo được:** packet ở server trước tunnel có IPv4 Total Length khoảng 1500, DF=1; tunnel WAN path chỉ hỗ trợ outer MTU 1400; tunnel gateway trả ICMP 3/4 hoặc có MTU drop counter. Bắt phía client không thấy segment tải lớn tới đúng kỳ.

**Nhận định:** phù hợp **PMTU/encapsulation issue** nếu đo được packet bị loại đúng chặng. Kiểm outer overhead thực, PMTUD return ICMP, TCP MSS theo hai chiều. Không tự tắt TLS verify, không hạ MTU mọi interface chỉ vì một VPN có ngưỡng riêng.

### Ca B — Ping nhỏ thành công, ping DF lớn timeout nhưng không có ICMP

**Triệu chứng giả định:** `ping -4 -M do -s 1000` thành công; `-s 1472` timeout. Không thu được ICMP type 3/code 4 tại client.

**Bằng chứng hiện có:** chỉ biết **các ICMP probes khác kích thước có hành vi khác**. Chưa biết liệu router loại do MTU hay firewall rate-limit Echo packets lớn, path thay đổi, source interface khác hoặc ICMP reply bị chặn.

**Phép đo kế:** capture tại client/gateway/server và kiểm router PMTU counters. Nếu giao thức TCP thật không gặp vấn đề, không được quy mọi lỗi ứng dụng cho MTU chỉ từ ping này.

### Ca C — Firewall bỏ các fragment UDP không đầu

**Triệu chứng giả định:** DNS/UDP nhỏ hoạt động, một UDP response lớn bị timeout; phía trước firewall có IPv4 fragments của một datagram, phía sau chỉ thấy mảnh đầu. Truy vấn DNS tương đương qua TCP trả lời.

**Bằng chứng:** mảnh đầu MF=1 offset=0, mảnh cuối MF=0 offset>0 với cùng IP ID và tuple IP/Protocol; counter firewall ghi drop cho fragment non-initial.

**Nhận định:** phù hợp **fragment handling/filtering** trên firewall, chưa chắc DNS application lỗi. Xem EDNS UDP size/TC fallback và policy thiết bị; xử lý đúng thiết kế an toàn thay vì «allow all fragments» không kiểm soát.

### Ca D — Đổi MSS trên TCP làm web hoạt động, QUIC vẫn lỗi

**Triệu chứng giả định:** sau một thay đổi được phê duyệt, TCP SYN MSS được clamp phù hợp chặng tunnel MTU thấp; HTTP/2 trên TCP tải lớn hoạt động. HTTP/3/QUIC qua UDP/443 vẫn timeout khi gửi dữ liệu lớn.

**Nhận định:** MSS clamp giải quyết **TCP packetization**, không điều chỉnh tự động UDP datagram size. Điều tra QUIC datagram size, DPLPMTUD, outer tunnel MTU và ICMP xử lý. Không gọi đây là «giải pháp MTU chung cho mọi protocol».

### Ca E — Cùng IPv4 ID xuất hiện nhưng không phải cùng datagram

**Triệu chứng giả định:** trong pcap dài, có hai packets từ hai nguồn hoặc thời điểm cách xa cùng Identification `0x4a12`. Người vận hành gộp thành một datagram bị mất mảnh.

**Nhận định:** **IP ID 16-bit không phải định danh toàn cục**. Ghép bằng source/destination IP, Protocol, ID, thời điểm và ngữ cảnh NAT/tunnel. ID có thể được tái sử dụng, đặc biệt khi nhiều flow hoặc traffic cao; không kết luận reassembly failure chỉ từ cùng một ID.

### Ca F — Lỗi chỉ một hướng do path MTU bất đối xứng

**Triệu chứng giả định:** client upload 100 MB thành công; server download 100 MB timeout. Capture thấy segment lớn do server gửi đi bị mất qua tunnel ở chiều server→client, trong khi chiều client→server dùng route khác với MTU phù hợp.

**Nhận định:** PMTU có thể khác nhau theo chiều và ECMP/policy routing. Đo **server→client và client→server riêng**, cả source MSS/DF/ICMP. Một phép ping từ client với kích thước Echo Request nhất định chưa xác nhận tải lớn của server có cùng path.

### Ca G — Lỗi được báo thành TLS handshake failure nhưng gốc ở PMTU

**Triệu chứng giả định:** TCP SYN/SYN-ACK/ACK có đủ, client gửi ClientHello, server bắt đầu trả TLS handshake/certificate; client log `TLS handshake timeout`, không báo hostname mismatch. Pcap gần server thấy các TCP segments mang TLS record được gửi/retransmit, nhưng không tới phía client; gateway có ICMP Fragmentation Needed cho packet DF lớn.

**Nhận định:** có bằng chứng từ transport cho thấy **packetization/PMTU** làm handshake không hoàn tất. Đây khác lỗi SAN/CA: không nhận được đủ thông tin để xác minh chứng chỉ. Kiểm ICMP đến server, PMTU/MSS, outer path và capture các điểm; không bỏ qua validation hoặc phát hành chứng chỉ mới theo phỏng đoán.


## 14. Cây quyết định: phân biệt MTU với lỗi đường mạng, TLS và ứng dụng

~~~mermaid
flowchart TD
    A["Có triệu chứng truyền gói lớn/ứng dụng treo"] --> B["Ghi đúng flow, route, interface, TCP/UDP, inner/outer tunnel"]
    B --> C{"Gói thực sự vượt MTU của chặng nào?"}
    C -- "Chưa biết" --> D["Capture IPv4 Total Length, MTU, DF, inner/outer và offset"]
    D --> C
    C -- "Không" --> E["Kiểm route, ACL, packet loss, TCP rwnd/cwnd, TLS/HTTP/app"]
    C -- "Có" --> F{"DF=1 trên packet gặp MTU thấp?"}
    F -- "Có" --> G["Router phải drop gói quá lớn; tìm ICMPv4 Type 3/Code 4"]
    G --> H{"ICMP đến và được nguồn sử dụng?"}
    H -- "Có" --> I["Kiểm PMTU cache và packet mới có giảm size không"]
    H -- "Không" --> J["Kiểm ICMP return path, NAT, rate limit, firewall và PLPMTUD"]
    F -- "Không" --> K["Có IPv4 fragments tại egress không?"]
    K -- "Có" --> L["Theo dõi MF/offset/ID, đủ fragment ở receiver/reassembly?"]
    K -- "Không" --> M["Kiểm device capability, drop counter, tunnel/fragment policy"]
    I --> N["Thử lại trên đúng app flow và đo latency/loss"]
    J --> N
    L --> N
    M --> N
    E --> N
~~~

Trình tự thực hành nên cố định:

1. **Xác định triệu chứng:** lỗi DNS, TCP handshake, TLS, HTTP body, UDP message hoặc QUIC; khi nào lỗi xảy ra, gói nhỏ có thành công không, có chỉ một client/đường/VPN hay mọi tuyến?
2. **Xác định path thực:** IP nguồn/đích từ DNS, route, interface, VLAN/VRF/VPN, NAT, tunnel và hướng truyền dữ liệu. Với CDN/load balancer, IP có thể đổi giữa hai lần thử.
3. **Ghi kích thước thực:** capture **IPv4 Total Length** và DF/MF/offset ở nơi packet được phát, sau encapsulation và gần receiver. Đừng dùng kích thước TLS record hay HTTP body thay IP Total Length.
4. **Nếu DF=1 và packet vượt outgoing MTU:** tìm ICMPv4 Type 3/Code 4, IP nguồn của ICMP, quoted original packet và Next-Hop MTU. Xác định ICMP có quay về endpoint không.
5. **Nếu DF=0:** kiểm router có chia ra fragments không; đích có đủ các offset/MF/ID cần thiết để reassemble không? Kiểm policy với **non-initial fragments**.
6. **Kiểm transport:** TCP MSS, SYN/SYN-ACK, retransmission, ACK, cwnd/rwnd; với UDP/QUIC, datagram size, phản hồi và cơ chế PMTUD/PLPMTUD nếu có.
7. **Tách các nguyên nhân khác:** ACL/drop, ICMP rate limiting, PMTU cache cũ, một chiều route khác, tunnel overhead, offloading, CPU/queue ở server hoặc application timeout.
8. **Thay đổi có phê duyệt và đúng chặng:** có thể là chỉnh inner MTU/tunnel, cập nhật TCP MSS theo policy, sửa ICMP PMTUD path hay giới hạn UDP message size. Không tắt DF, không allow-all fragments và không hạ MTU cả hệ thống bằng phỏng đoán.
9. **Xác minh sau thay đổi:** gói vừa giới hạn đi qua, không còn retransmission/fragment drop bất thường, các TCP/UDP ứng dụng thực hoạt động và log/tỷ lệ lỗi ổn định cả hai hướng.

### Phép đối chứng cần ghi rõ biến được đổi

| Đối chứng | Biến thay | Biến phải giữ nhất quán |
| --- | --- | --- |
| Ping DF dữ liệu 1372 so với 1472 byte | **IP Total Length** của Echo Request | Đích, source interface, thời điểm, IP version và policy |
| TCP/HTTPS qua VPN và đường trực tiếp | **Đường đi/tunnel** | Hostname/SNI, IP nếu kiểm được, payload, client version |
| Cùng route nhưng MSS được điều chỉnh có phê duyệt | **TCP packet sizing** | Endpoint, server response, TLS, mức tải |
| UDP application datagram nhỏ/lớn | **UDP payload size** | Destination, source network, API semantics, timestamp |
| Capture trước/sau tunnel | **Điểm quan sát** | Cùng request/packet gốc, chú ý inner/outer translation |
| ICMP reply thấy ở router và client | **Chặng ICMP có đi qua** | Đúng quoted packet, ICMP type/code, timestamp |

**Không kết luận** nếu phép đối chứng thay đồng thời route, protocol, SNI, source IP và kích thước packet; sự khác biệt đó có quá nhiều nguyên nhân.

## 15. Bài tập tự đánh giá có lời giải

| Dữ kiện | Câu hỏi | Lời giải |
| --- | --- | --- |
| IPv4 header 20 B, Total Length 1500 B, outgoing MTU 1500 | Cần fragment không? | **Không**; vừa đủ MTU |
| IPv4 Total Length 1500 B, DF=1, outgoing MTU 1400 | Router được chia không? | **Không**; drop và thường gửi ICMP Type 3/Code 4 |
| IPv4 Total Length 1500 B, DF=0, outgoing MTU 1400 | Bắt buộc thành công? | **Không**; phân mảnh có thể được phép nhưng policy/capability vẫn có thể drop |
| IPv4 `MF=0` và `Fragment Offset=185` | Đây là packet nguyên vẹn? | **Không**; là fragment cuối, bắt đầu tại byte 1480 payload gốc |
| IPv4 `DF=1`, `MF=0`, offset=0 | Đã bị phân mảnh? | **Không**; gói không phân mảnh thường có cấu hình này |
| IPv4 Total Length 2000 B, header 20 B, MTU 1500, DF=0 | Có mấy fragment? | **Hai**: 1500 B payload1480 offset0 MF1; 520 B payload500 offset185 MF0 |
| ICMPv4 Type 3/Code 4 | Ý nghĩa? | **Fragmentation needed**, thường giúp PMTUD |
| ICMPv4 Type 3/Code 3 | Đây là MTU lỗi? | **Không**; là Port Unreachable |
| IPv6 ICMP Type 2/Code 0 | Có phải IPv4 fragmentation needed? | **Không**; ICMPv6 Packet Too Big cho IPv6 |
| Linux `ping -M do -s 1472`, header IPv4 thường 20 B | Packet IPv4 lớn bao nhiêu? | **1500 B**: 1472 + 8 + 20 |
| Windows `ping -4 -f -l 1372` | Tổng IPv4 Echo Request theo mô hình? | **1400 B** |
| Path MTU 1400, IPv4/TCP không options | MSS ước lượng tối đa? | **1360 byte TCP data**; TCP options/stack còn phải xét |
| HTTPS TCP hoạt động sau MSS clamp, QUIC vẫn timeout | Có mâu thuẫn? | **Không**; QUIC/UDP không dùng TCP MSS |
| UDP fragment đầu thấy ở server nhưng fragment cuối mất | Ứng dụng nhận một phần UDP datagram? | **Không** theo API UDP thông thường; datagram cần reassemble đầy đủ |
| Wireshark filter `udp.port == 443` không thấy fragment thứ hai | Fragment chắc không tồn tại? | **Không**; mảnh không đầu có thể không có UDP header/port |
| Gói lớn thấy trên sender capture nhưng không thấy trên switch | Chắc router fragment? | **Chưa**; có thể do TSO/GSO tại host |
| Không có ICMP và ping lớn timeout | PMTU black hole đã được chứng minh? | **Chưa**; cần packet/drop evidence, đường ICMP về và policy |
| Server gửi tải lớn lỗi, upload từ client bình thường | PMTU cả hai chiều giống nhau? | **Không mặc định**; kiểm route/tunnel/ICMP chiều server→client |
| Inner MTU 1500, outer path MTU 1500, tunnel overhead 60 B | Có headroom? | **Không**; inner MTU phù hợp xấp xỉ 1440 B nếu overhead thực đúng 60 B |
| Cùng `ip.id` nhưng khác source IP hoặc cách xa thời gian | Là một datagram duy nhất? | **Không suy ra được**; ID chỉ 16 bit và cần thêm tuple/context |

### Bài tập tính fragment ba mảnh

**Đề:** Một IPv4 datagram có Total Length **4000 byte**, header **20 byte**, DF=0, phải qua outgoing MTU **1500 byte**. Giả sử không có IP options và router cho phép phân mảnh. Tính số fragment, Total Length, MF và Fragment Offset raw từng fragment.

**Lời giải:**

- Payload gốc = `4000 − 20 = 3980 byte`.
- Payload không cuối lớn nhất = `floor((1500 − 20) / 8) × 8 = 1480 byte`.
- Hai fragment đầu chở `1480 + 1480 = 2960 byte`, còn `3980 − 2960 = 1020 byte` cho fragment cuối.
- Bảng kết quả:

| Fragment | IP payload | IP Total Length | Offset (đơn vị 8B) | MF |
| --- | ---: | ---: | ---: | ---: |
| #1 | 1480 | **1500** | **0** | **1** |
| #2 | 1480 | **1500** | **185** | **1** |
| #3 (cuối) | 1020 | **1040** | **370** | **0** |

Offset cuối `370 × 8 = 2960 byte`, đúng vị trí payload gốc trước mảnh thứ ba. Tổng chiều dài IP fragment ngoài wire là `1500 + 1500 + 1040 = 4040 byte`, lớn hơn Total Length gốc 4000 byte **40 byte** vì hai IP headers bổ sung. Mỗi fragment có Identification phù hợp với datagram gốc; receiver cần đủ dữ liệu các offset để reassemble thành payload 3980 byte.

### Bài tập chẩn đoán theo bằng chứng

**Bài A:** Các request nhỏ của API thành công. Client gửi packet 1500 B DF=1 qua VPN; gateway có outgoing MTU 1400, log drop packet và phát ICMP Type 3/Code 4. Client capture lại **không thấy ICMP**, ứng dụng vẫn retransmit packet lớn. Cần làm gì trước khi thay MSS?

**Gợi ý:** kiểm đường ICMP gateway→client qua NAT/firewall, quoted packet, PMTU cache và policy kernel, đồng thời capture hai điểm. Nếu ICMP được cho phép và tới source nhưng stack vẫn không giảm packetization, kiểm TCP stack/driver/route. Chỉ đề xuất MSS/inner MTU phù hợp với thiết kế sau khi xác định lý do PMTUD không hoạt động.

**Bài B:** UDP message lớn, DF=0, router chia thành ba fragment. Receiver capture thấy hai fragments đầu, không thấy mảnh cuối; IDS báo drop `non-initial fragment`. Có thể chỉ tăng UDP timeout không?

**Gợi ý:** không. Đây là thiếu fragment hoặc lọc tại IDS, không phải thời gian chờ ứng dụng đơn thuần. Xác minh ID/offset và chính xác nơi mảnh cuối bị loại; cân nhắc giảm datagram size, xử lý fragmentation theo policy an toàn hoặc protocol fallback đúng thiết kế.

**Bài C:** Máy A trên cùng VLAN chạy HTTPS bình thường, máy B qua tunnel gặp timeout, trong khi `ping -s 100` của cả hai đều tốt. Nên so gì?

**Gợi ý:** IP đích và route thực, interface/tunnel MTU, TLS/TCP packet lengths/DF, SYN MSS hai chiều, outer overhead, ICMP Type 3/Code 4 trên tunnel và retransmission. Không kết luận server khỏe với mọi path chỉ vì ICMP Echo nhỏ thành công.

## 16. Mẫu biên bản điều tra IPv4 MTU/fragmentation

~~~text
Thời gian/múi giờ và client/server thực:
Service, giao thức: TCP/TLS/HTTP, UDP, QUIC hay ICMP:
Hostname, DNS A/AAAA, source IP, destination IP, source/dest port:
Path: local interface/MTU, route, VPN/tunnel, NAT, gateway, reverse path:
Vị trí capture: client, LAN, tunnel inner/outer, WAN, server:
IPv4 Total Length, IHL, DF, MF, Fragment Offset, Identification:
DF=1 và outgoing MTU nhỏ hơn packet? Chặng cụ thể:
Nếu DF=0: các fragment với IP lengths, ID/offset/MF; đủ mảnh không:
ICMPv4 Type 3/Code 4, nguồn phát, Next-Hop MTU, quoted packet:
ICMP có về đến source không; kernel PMTU cache/route status:
TCP SYN MSS, segment sizes, retransmissions, ACK/rwnd/cwnd:
UDP datagram size, response, reassembly/drop ở firewall/receiver:
Inner MTU vs outer overhead và encapsulation policy nếu có tunnel:
Firewall/NAT counters, frag drops, ICMP filters, IDS/reassembly logs:
Đối chứng gói nhỏ/lớn có cùng endpoint/path, kết quả hai chiều:
Điều chứng minh được, điều chưa chứng minh:
Thay đổi có phê duyệt, phương án rollback, kiểm chứng sau thay đổi:
~~~

## 17. Điều cần ghi nhớ

**IPv4 fragmentation xảy ra khi packet lớn hơn MTU cần đi qua và cơ chế phân mảnh được phép.** `DF=1` cấm router chia packet; `DF=0` cho phép nhưng không bảo đảm đi qua firewall/tunnel. Fragment cần được đọc bằng **MF, Fragment Offset theo đơn vị 8 byte, Identification, IP nguồn/đích và Protocol**; `MF=0` một mình không có nghĩa packet không phân mảnh.

**ICMPv4 Type 3/Code 4 là tín hiệu PMTUD quan trọng**, nhưng việc nó bị chặn hoặc không được xử lý có thể tạo PMTU black hole. Không đồng nhất **TCP MSS**, **ICMP Echo data size**, **UDP payload** với **IPv4 Total Length**, và không áp kết quả TCP MSS clamp cho QUIC/UDP. Khi mạng qua tunnel, phải phân biệt **inner và outer IP MTU/DF/fragmentation** cùng hướng đi/về.

Quy trình đáng tin cậy là: **xác định đúng flow và path → đo IPv4 Total Length/DF/MF/offset → so outgoing MTU → tìm ICMP/reassembly/drop đúng chặng → đối chiếu TCP/UDP và ứng dụng → chỉ sửa có phê duyệt → kiểm lại traffic thật**. Một kết nối nhỏ thành công hoặc một phép ping lớn timeout không đủ để quy trách nhiệm cho router hay chứng minh đường truyền bị đứt; hãy dùng gói tin và log để khoanh vùng, thay vì thay cấu hình theo phỏng đoán.
