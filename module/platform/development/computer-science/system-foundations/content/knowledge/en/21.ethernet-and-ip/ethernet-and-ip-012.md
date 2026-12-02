# Path MTU Discovery, phân mảnh và các lỗi đường truyền khó quan sát

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, người học kết nối cơ chế mạng, hệ điều hành và hiệu năng để giải thích vì sao một ứng dụng có thể hoạt động tốt trong mạng nội bộ nhưng lại treo hoặc mất dữ liệu khi đi qua Internet, VPN hay một đường hầm mạng. Bài này thuộc chương **Ethernet và IP**, tập trung vào kích thước gói IP tối đa mà một đường truyền có thể mang, cách thiết bị tìm ra giới hạn đó và những lỗi xuất hiện khi thông tin về MTU không đến được máy gửi.

Một kết nối mạng có thể truyền các gói nhỏ bình thường nhưng thất bại với gói lớn. Trang đăng nhập tải được nhưng nội dung lớn không tải xong; bắt tay TCP thành công nhưng truyền dữ liệu bị đứng; truy vấn DNS nhỏ có phản hồi nhưng câu trả lời lớn bị mất. Những hiện tượng này thường liên quan đến **Path MTU (PMTU)**, **Path MTU Discovery (PMTUD)**, phân mảnh IP hoặc thông báo ICMP bị lọc.

## 1. MTU và Path MTU là gì?

**MTU (Maximum Transmission Unit)** là kích thước tối đa của đơn vị dữ liệu mà một giao diện hoặc liên kết có thể chuyển trong một lần truyền ở lớp mạng liên quan. Với Ethernet thông dụng, MTU IP thường là 1500 byte: đây là kích thước tối đa của gói IP nằm trong payload Ethernet, không tính header Ethernet và FCS.

MTU không phải lúc nào cũng bằng 1500. Một liên kết PPPoE thường có MTU IP 1492; một VPN hoặc tunnel có thể phải dành chỗ cho header đóng gói bên ngoài, nên MTU của gói bên trong cần nhỏ hơn. Các công nghệ và cấu hình khác nhau có thể đặt MTU khác nhau.

**Path MTU (PMTU)** là kích thước gói IP lớn nhất có thể đi qua toàn bộ đường từ nguồn đến đích mà không cần phân mảnh tại một chặng. Nếu đường đi gồm nhiều liên kết có MTU khác nhau, PMTU bị giới hạn bởi liên kết có MTU nhỏ nhất trên đường đó:

\[
PMTU = \min(MTU_1, MTU_2, \ldots, MTU_n)
\]

Ví dụ, đường đi có ba chặng với MTU lần lượt là 1500, 1492 và 1400 byte thì PMTU theo chiều đó là 1400 byte. Một gói IP 1450 byte có thể đi qua hai chặng đầu nhưng không thể đi qua chặng cuối nếu thiết bị ở đó không phân mảnh gói.

PMTU có thể khác nhau theo chiều đi và chiều về vì định tuyến hai chiều không nhất thiết đối xứng. Nó cũng có thể thay đổi khi mạng đổi tuyến, VPN được bật/tắt hoặc một đường truyền dự phòng được sử dụng.

## 2. Vì sao kích thước gói lại quan trọng?

Gói IP phải vừa với MTU của liên kết kế tiếp. Nếu gói lớn hơn giới hạn, thiết bị gửi hoặc router phải xử lý theo quy tắc của phiên bản IP và các cờ trong gói.

Với IPv4, một số giao diện hoặc router có thể phân mảnh gói nếu gói không vừa MTU và bit DF (Don't Fragment) không được đặt. Nếu DF được đặt, router không được phân mảnh gói đó; nó loại bỏ gói và có thể gửi thông báo ICMP về nguồn.

Với IPv6, router trên đường truyền không phân mảnh gói. Nếu gói quá lớn so với MTU của liên kết kế tiếp, router loại bỏ gói và gửi ICMPv6 Packet Too Big về nguồn. Máy nguồn có thể điều chỉnh kích thước gói hoặc chủ động phân mảnh bằng Fragment Extension Header nếu giao thức và ứng dụng cần, nhưng việc phân mảnh do router thực hiện đã bị loại bỏ trong IPv6.

Kích thước MTU là kích thước gói IP, không phải kích thước dữ liệu ứng dụng. Một gói TCP còn có IP header và TCP header; một gói UDP còn có IP header và UDP header. Do đó, dữ liệu ứng dụng tối đa trong một gói thường nhỏ hơn PMTU.

Ví dụ với PMTU 1500 byte và header cơ bản:

| Loại gói | IP header | Transport header | Payload tối đa gần đúng |
|---|---:|---:|---:|
| IPv4 + TCP | 20 byte | 20 byte | 1460 byte |
| IPv6 + TCP | 40 byte | 20 byte | 1440 byte |
| IPv4 + UDP | 20 byte | 8 byte | 1472 byte |
| IPv6 + UDP | 40 byte | 8 byte | 1452 byte |

Các con số trên giả định không có IP options hoặc IPv6 extension headers và chưa tính TCP options vào phần dữ liệu thực tế của từng segment. TCP MSS (Maximum Segment Size) mô tả lượng dữ liệu TCP tối đa trong một segment, không bao gồm IP header và TCP header. TCP options chiếm chỗ trong TCP header của từng segment, nên payload thực tế có thể nhỏ hơn MSS đã thương lượng.

## 3. Phân mảnh IPv4 hoạt động như thế nào?

Khi một gói IPv4 lớn hơn MTU của liên kết kế tiếp và DF bằng 0, router hoặc máy nguồn có thể chia gói thành nhiều **fragment** nhỏ hơn. Mỗi fragment là một gói IP riêng, có IP header riêng và được truyền độc lập qua mạng. Máy đích chịu trách nhiệm ghép các fragment để khôi phục datagram ban đầu.

Các trường trong IPv4 header hỗ trợ việc ghép gồm:

- **Identification:** nhận diện các fragment thuộc cùng datagram.
- **Fragment Offset:** cho biết vị trí dữ liệu fragment trong datagram gốc; đơn vị offset là khối 8 byte.
- **MF (More Fragments):** cho biết còn fragment tiếp theo hay không. Fragment cuối cùng có MF bằng 0.
- **DF (Don't Fragment):** yêu cầu không phân mảnh gói.

Minh họa: một datagram có 4000 byte dữ liệu IP cần đi qua liên kết MTU 1500. Bỏ qua một số chi tiết header và giả sử IPv4 header dài 20 byte, mỗi fragment có thể mang tối đa 1480 byte dữ liệu. Vì fragment offset tính theo đơn vị 8 byte, kích thước dữ liệu của các fragment không cuối phải là bội số của 8. Router tạo các fragment với cùng Identification, offset tương ứng và MF được đặt cho các fragment chưa phải fragment cuối.

Phân mảnh có một số chi phí và rủi ro:

1. Mỗi fragment mang IP header riêng, làm tăng overhead.
2. Chỉ cần mất một fragment, toàn bộ datagram gốc không thể được ghép hoàn chỉnh; ứng dụng thường phải truyền lại dữ liệu ở tầng cao hơn.
3. Các fragment có thể đến sai thứ tự và phải được giữ lại trong bộ đệm chờ đủ mảnh.
4. Máy đích phải duy trì trạng thái reassembly; fragment thiếu hoặc đến quá muộn làm tiêu tốn tài nguyên rồi bị loại bỏ khi hết thời gian chờ.
5. Một số firewall, NAT, load balancer hoặc thiết bị trung gian xử lý fragment không nhất quán, đặc biệt khi chỉ fragment đầu chứa thông tin TCP/UDP port.

Vì vậy, phân mảnh IPv4 có thể giúp tương thích với một số đường truyền nhưng thường không phải mục tiêu tối ưu. PMTUD giúp nguồn điều chỉnh kích thước gói để tránh phải phân mảnh trên đường đi.

## 4. IPv6 và cách xử lý gói quá lớn

IPv6 thiết kế việc xử lý MTU khác IPv4. Router không phân mảnh gói. Khi gói quá lớn so với MTU của liên kết đầu ra, router gửi ICMPv6 **Packet Too Big** (Type 2) về nguồn, kèm MTU của chặng bị giới hạn nếu có thể cung cấp.

Nếu máy nguồn cần phân mảnh IPv6, việc đó phải được thực hiện ở nguồn bằng Fragment Extension Header. Tuy nhiên, các giao thức truyền tải và ứng dụng hiện đại thường tìm cách điều chỉnh kích thước packet để tránh phụ thuộc vào phân mảnh IPv6. IPv6 yêu cầu liên kết có MTU tối thiểu 1280 byte; nếu lớp liên kết không thể mang một gói 1280 byte trong một lần truyền, lớp đó phải cung cấp cơ chế phân mảnh và ghép lại ở tầng thấp hơn để đáp ứng yêu cầu IPv6.

ICMPv6 là một phần thiết yếu của hoạt động mạng IPv6, không chỉ dùng cho ping. Chặn toàn bộ ICMPv6 có thể làm hỏng PMTUD, Neighbor Discovery và các chức năng khác. Chính sách firewall cần cho phép các loại ICMPv6 cần thiết theo hướng và phạm vi phù hợp.

## 5. Path MTU Discovery (PMTUD)

PMTUD là cơ chế để máy nguồn tìm kích thước gói IP lớn nhất có thể đi đến đích mà không bị phân mảnh trên đường đi. Cơ chế cổ điển dựa vào việc gửi gói có yêu cầu không phân mảnh, sau đó sử dụng thông báo ICMP do router gửi về khi gói quá lớn.

### 5.1. PMTUD cổ điển với IPv4

Trong PMTUD IPv4 cổ điển, máy nguồn đặt bit DF trong gói. Nếu một router gặp gói lớn hơn MTU của liên kết đầu ra, router loại bỏ gói và gửi ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed and Don't Fragment was Set). Thông báo có thể chứa MTU của chặng kế tiếp.

Máy nguồn dùng thông tin đó để giảm kích thước gói gửi đi, rồi tiếp tục truyền. Nếu tuyến đường có MTU lớn hơn về sau, cơ chế thăm dò hoặc cập nhật PMTU có thể cho phép tăng kích thước trở lại.

### 5.2. PMTUD với IPv6

Trong IPv6, router không phân mảnh gói. Nếu gói quá lớn, router gửi ICMPv6 Packet Too Big (Type 2). Máy nguồn giảm kích thước packet để phù hợp với MTU được thông báo. Việc nhận và xử lý Packet Too Big vì vậy rất quan trọng cho kết nối IPv6.

### 5.3. PMTU là thông tin theo đường đi

PMTU không đơn giản là một giá trị cố định lấy từ card mạng. Nó liên quan đến đường đi cụ thể giữa nguồn và đích, và có thể thay đổi theo thời gian. Hệ điều hành có thể lưu thông tin PMTU trong cache gắn với đích hoặc tuyến, rồi điều chỉnh khi nhận thông báo phù hợp hoặc khi hết thời gian hiệu lực.

Các yếu tố khiến PMTU thay đổi gồm:

- Định tuyến thay đổi hoặc lưu lượng đi qua một router khác.
- VPN, GRE, IP-in-IP, VXLAN hoặc một lớp tunnel được thêm vào đường truyền.
- Giao diện chuyển sang mạng Wi-Fi, di động hoặc liên kết có MTU thấp hơn.
- Đường truyền dự phòng được kích hoạt sau khi liên kết chính gặp lỗi.

Do đường đi có thể bất đối xứng, thông tin PMTU của chiều A đến B không nhất thiết áp dụng cho chiều B đến A.

## 6. PMTU black hole: khi thông báo ICMP không đến được nguồn

Một lỗi khó quan sát xảy ra khi router loại bỏ gói quá lớn nhưng ICMP báo lỗi bị firewall, ACL hoặc thiết bị trung gian chặn. Máy nguồn không biết vì sao gói lớn biến mất, nên có thể tiếp tục gửi các gói vượt quá PMTU. Kết quả là các gói nhỏ vẫn đi qua nhưng dữ liệu lớn liên tục bị mất. Hiện tượng này thường được gọi là **Path MTU black hole**.

Các dấu hiệu phổ biến:

- Bắt tay TCP hoàn tất nhưng truyền một lượng dữ liệu lớn thì đứng hoặc timeout.
- Một trang web tải được phần đầu, nhưng một số ảnh hoặc nội dung lớn không xuất hiện.
- Kết nối SSH hoặc giao thức tương tác hoạt động khi gửi lệnh ngắn nhưng chậm hoặc treo khi truyền dữ liệu lớn.
- Truy vấn DNS nhỏ thành công nhưng phản hồi lớn, chẳng hạn có nhiều bản ghi hoặc DNSSEC, bị mất.
- Kết nối qua VPN thất bại với một số dịch vụ dù kết nối trực tiếp vẫn hoạt động.

Một lý do lỗi khó phát hiện là TCP ACK hoặc gói điều khiển thường nhỏ hơn gói dữ liệu. Các gói nhỏ vẫn đến nơi, khiến kết nối trông như còn hoạt động, trong khi các segment dữ liệu lớn bị loại bỏ. Nếu ứng dụng chỉ kiểm tra trạng thái socket hoặc khả năng ping, có thể không nhận ra vấn đề.

### 6.1. Vì sao không nên chặn toàn bộ ICMP?

ICMP truyền thông tin lỗi cần thiết để thiết bị nguồn điều chỉnh cách gửi. Chặn mọi ICMP có thể làm mất thông báo Fragmentation Needed của IPv4 hoặc Packet Too Big của IPv6. Một chính sách firewall quá rộng có thể khiến mạng trông có vẻ kín đáo hơn nhưng lại phá vỡ hoạt động bình thường của IP.

Thiết kế firewall nên cho phép các thông báo ICMP lỗi liên quan đến lưu lượng đang được phép, đồng thời áp dụng kiểm tra trạng thái, giới hạn tốc độ và xác thực tính hợp lệ phù hợp. Với IPv6, cần cho phép các thông điệp ICMPv6 cần thiết cho hoạt động giao thức.

### 6.2. TCP MSS clamping giải quyết phần nào?

**MSS clamping** là kỹ thuật thiết bị trung gian điều chỉnh giá trị MSS trong TCP SYN để hai đầu TCP gửi segment có payload nhỏ hơn, phù hợp hơn với MTU dự kiến. Cách này thường được dùng tại router VPN hoặc gateway khi khó sửa cấu hình MTU ở các đầu cuối.

MSS clamping có thể giảm lỗi PMTU black hole cho TCP, nhưng không phải giải pháp tổng quát:

- Không xử lý trực tiếp UDP, ICMP hay các giao thức không dùng TCP MSS.
- Giá trị MSS chỉ ảnh hưởng đến TCP; ứng dụng UDP/QUIC vẫn phải xử lý kích thước datagram phù hợp.
- Nếu đường đi thay đổi hoặc tunnel lồng nhau có overhead khác, giá trị đã clamp có thể vẫn quá lớn hoặc quá nhỏ.
- Nó che giấu một phần vấn đề PMTUD; thông báo ICMP hợp lệ vẫn cần được chuyển đến nguồn.

## 7. PMTUD ở tầng giao vận và PLPMTUD

PMTUD cổ điển phụ thuộc vào thông báo ICMP. Để giảm phụ thuộc này, có các kỹ thuật **Packetization Layer Path MTU Discovery (PLPMTUD)**, được chuẩn hóa trong RFC 4821 và được mở rộng thành **Datagram Packetization Layer PMTU Discovery (DPLPMTUD)** trong RFC 8899.

Thay vì chỉ chờ router báo gói quá lớn, tầng packetization có thể chủ động thăm dò bằng các packet probe có kích thước tăng dần và kiểm tra xem probe có được xác nhận ở tầng giao thức hay không. Nếu probe lớn hơn không được xác nhận trong điều kiện kiểm soát, giao thức có thể quay về kích thước nhỏ hơn đã hoạt động.

Ý tưởng cơ bản:

1. Bắt đầu với kích thước packet an toàn hoặc đã biết hoạt động.
2. Chọn một kích thước lớn hơn trong giới hạn hợp lý và gửi probe có thể nhận diện.
3. Dùng ACK hoặc phản hồi ở tầng giao thức để xác định probe có đến được đích hay không.
4. Nếu probe thành công, cập nhật kích thước packet có thể dùng; nếu thất bại, giữ hoặc giảm kích thước và thử lại theo bộ định thời.
5. Tiếp tục kiểm tra định kỳ để phát hiện khi đường truyền thay đổi.

PLPMTUD/DPLPMTUD hữu ích với giao thức không thể dựa vào ICMP hoặc muốn có thêm bằng chứng từ đầu cuối. TCP có thể dùng phản hồi ACK để suy luận kích thước segment; QUIC có cơ chế thăm dò PMTU ở tầng giao thức. Cách triển khai cụ thể tùy giao thức và hệ điều hành.

UDP không tự chia dữ liệu ứng dụng thành nhiều datagram nhỏ hơn. Nếu ứng dụng gửi datagram quá lớn, IP có thể phân mảnh IPv4 hoặc loại bỏ gói theo quy tắc PMTU; với IPv6, nguồn phải xử lý việc packetization hoặc phân mảnh. Ứng dụng UDP nên giới hạn kích thước datagram, hỗ trợ phân đoạn ở tầng ứng dụng khi cần, và có cơ chế phát hiện mất dữ liệu.

## 8. Tunnel và MTU hiệu dụng

Tunnel thêm header bên ngoài để mang gói hoặc frame bên trong. Các header này tiêu thụ một phần MTU của mạng bên dưới. Vì vậy, nếu underlay có MTU 1500 byte, MTU dành cho gói bên trong phải thấp hơn khi có encapsulation.

Ví dụ, VXLAN dùng UDP và header VXLAN để mang Ethernet frame bên trong. Với outer IPv4, phần overhead thường được tính khoảng 50 byte cho outer IPv4 (20), UDP (8), VXLAN (8) và inner Ethernet header (14), chưa tính VLAN tag hoặc các header bổ sung. Với outer IPv6, overhead tương ứng thường lớn hơn 20 byte. Con số thực tế phụ thuộc cấu hình, header tùy chọn và cách thiết bị tính MTU.

Nếu thiết bị đặt MTU của workload bằng 1500 trong khi đường underlay chỉ cho phép gói tunnel tổng thể 1500 byte, packet sau encapsulation có thể vượt giới hạn. Một số hệ thống giảm MTU của interface tunnel; một số hệ thống dùng TCP MSS clamping; một số dùng phân mảnh hoặc cơ chế offload. Cách đúng là xác định rõ MTU ở từng lớp và đảm bảo packet sau encapsulation vừa với underlay.

Với VPN IPsec, GRE, WireGuard hoặc các tunnel khác, overhead phụ thuộc thuật toán, chế độ encapsulation, xác thực, padding và địa chỉ IP bên ngoài. Không nên áp dụng một con số giảm MTU chung cho mọi tunnel. Hãy đo và kiểm tra gói thực tế trên đường truyền.

## 9. Chẩn đoán lỗi MTU và phân mảnh

Chẩn đoán PMTU cần kiểm tra cả gói nhỏ và gói lớn, cả thông báo ICMP lẫn trạng thái ở hai đầu. Chỉ ping thành công chưa đủ để kết luận MTU đúng.

### 9.1. Thử nghiệm bằng ping có giới hạn phân mảnh

Trên Linux, có thể dùng `ping -M do` để yêu cầu không phân mảnh đối với IPv4 và thử các kích thước payload khác nhau:

```bash
# Ví dụ: gửi IPv4 ICMP với payload 1472 byte, DF được đặt
ping -4 -M do -s 1472 <destination>

# Giảm kích thước để tìm ngưỡng có thể đi qua
ping -4 -M do -s 1400 <destination>
```

Với IPv4 không có options, tổng kích thước IP của ping gồm payload ICMP + 8 byte ICMP header + 20 byte IPv4 header. Do đó payload 1472 byte tạo gói IP 1500 byte. Với IPv6, phần header cơ bản dài 40 byte và ICMPv6 header dài 8 byte; phép tính payload cho MTU 1500 là 1452 byte.

Lệnh và tùy chọn ping khác nhau theo hệ điều hành. Trên Windows, `ping -f -l <payload>` thường dùng để đặt bit DF cho ping IPv4. Không phải mạng nào cũng cho phép ICMP Echo, vì vậy một ping không nhận phản hồi chưa chắc chứng minh gói dữ liệu thông thường bị mất.

### 9.2. Dùng tracepath và traceroute

Trên Linux, `tracepath <destination>` có thể hiển thị thông tin PMTU được phát hiện dọc đường đi nếu các router trả về thông báo phù hợp. `traceroute` hoặc `tracert` hữu ích để hiểu đường đi, nhưng không phải mọi biến thể đều kiểm tra PMTU và các router có thể không trả lời probe.

### 9.3. Quan sát ICMP và packet capture

Có thể bắt gói ở máy nguồn, gateway hoặc hai đầu tunnel để tìm:

- IPv4 ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed).
- IPv6 ICMPv6 Packet Too Big, Type 2.
- Fragment IPv4 có MF hoặc Fragment Offset khác 0.
- Gói TCP retransmission lặp lại, đặc biệt với segment có kích thước lớn.
- Kích thước gói trước và sau khi encapsulation.

Ví dụ trên Linux có thể dùng `tcpdump` để quan sát ICMP và ICMPv6:

```bash
sudo tcpdump -ni any 'icmp or icmp6'
```

Trong Wireshark, lọc `icmp.type == 3 && icmp.code == 4` để tìm thông báo IPv4 Fragmentation Needed; lọc `icmpv6.type == 2` để tìm IPv6 Packet Too Big. Cần lưu ý các bộ lọc và tên trường có thể khác đôi chút theo phiên bản công cụ.

### 9.4. Kiểm tra từ đầu đến cuối

Một quy trình thực tế:

1. Xác nhận MTU trên interface của máy nguồn, router, interface tunnel và interface đích.
2. Ghi nhận giao thức, địa chỉ nguồn/đích, chiều truyền và kích thước gói gây lỗi.
3. Thử các gói tăng dần kích thước, giữ nguyên đường đi và điều kiện kiểm tra.
4. Kiểm tra ICMP lỗi có được tạo ra ở router và có đến được máy nguồn hay không.
5. Bắt gói ở hai đầu để phân biệt gói không rời nguồn, bị router loại bỏ, hay đến đích nhưng không được xử lý.
6. Nếu có tunnel, tính overhead từng lớp và kiểm tra MTU hiệu dụng sau encapsulation.
7. Sau khi thay đổi MTU, MSS hoặc firewall, lặp lại kiểm tra cả TCP, UDP và IPv6 nếu các giao thức đó được sử dụng.

Các chỉ số bổ sung như số lần TCP retransmission, fragment reassembly failure, packet drop và ICMP rate limit có thể giúp xác định vị trí điểm nghẽn. Tên và vị trí các bộ đếm phụ thuộc hệ điều hành và thiết bị mạng.

## 10. Những điểm cần ghi nhớ

- MTU là giới hạn kích thước ở một liên kết; PMTU là giới hạn nhỏ nhất trên đường đi theo một chiều cụ thể.
- IPv4 có thể phân mảnh gói khi DF không được đặt; IPv6 router không phân mảnh gói và dùng ICMPv6 Packet Too Big để báo nguồn.
- Phân mảnh làm tăng overhead, yêu cầu reassembly và khiến mất một fragment có thể làm hỏng toàn bộ datagram.
- PMTUD cổ điển cần thông báo ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big đến được nguồn. Chặn chúng có thể tạo PMTU black hole.
- MSS clamping có thể giúp TCP nhưng không thay thế PMTUD và không giải quyết UDP/QUIC nói chung.
- PLPMTUD/DPLPMTUD dùng probe và phản hồi tầng giao thức để giảm phụ thuộc vào ICMP.
- Tunnel làm giảm MTU hiệu dụng; phải tính overhead theo encapsulation thực tế.
- Chẩn đoán cần thử gói nhiều kích thước, kiểm tra ICMP, capture ở hai đầu và xác minh MTU trên từng lớp.

Khi một ứng dụng chỉ thất bại với dữ liệu lớn, hãy xem kích thước packet là một biến cần kiểm tra bên cạnh định tuyến, firewall và trạng thái kết nối. Xác định PMTU, xác minh thông báo ICMP và tính overhead tunnel sẽ giúp phân biệt lỗi đường truyền với lỗi của ứng dụng.
