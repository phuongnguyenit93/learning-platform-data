# Packetization Layer PMTU Discovery và đường truyền chặn ICMP

Một gói tin nhỏ có thể đi đến máy đích trong khi gói lớn hơn lại bị mất trên cùng đường truyền. Tình huống này thường xuất hiện khi đường đi có nhiều loại liên kết, VPN hoặc tunnel làm giảm kích thước gói tối đa, hay khi thiết bị mạng chặn thông báo ICMP cần thiết cho cơ chế Path MTU Discovery (PMTUD).

PMTU là kích thước gói IP lớn nhất có thể đi qua toàn bộ đường truyền mà không cần phân mảnh. Nếu máy gửi không biết giới hạn này, nó có thể phát gói quá lớn. Khi thông báo ICMP bị chặn, gói lớn bị loại bỏ âm thầm và ứng dụng chỉ thấy kết nối chậm, treo hoặc truyền dữ liệu không hoàn tất. Packetization Layer Path MTU Discovery (PLPMTUD) giải quyết vấn đề bằng cách dùng phản hồi ở tầng vận chuyển hoặc tầng ứng dụng để kiểm tra kích thước gói, giảm sự phụ thuộc vào ICMP.

Sau bài học, bạn có thể:

- Phân biệt MTU của một liên kết, PMTU của đường đi và PLPMTU mà tầng đóng gói có thể sử dụng.
- Mô tả PMTUD cổ điển dựa vào ICMP cho IPv4 và IPv6.
- Nhận biết hiện tượng PMTU black hole khi thông báo ICMP bị lọc.
- Giải thích cách PLPMTUD dò kích thước gói bằng probe và phản hồi tích cực.
- Phân biệt PLPMTUD với DPLPMTUD dành cho giao thức datagram.
- Dùng ping, tracepath, tcpdump, Wireshark và công cụ hệ điều hành để khoanh vùng lỗi MTU.
- Chọn biện pháp khắc phục phù hợp, bao gồm cho phép ICMP cần thiết, điều chỉnh MTU hoặc MSS và triển khai dò PMTU ở tầng đóng gói.

## 1. MTU, PMTU và PLPMTU

**MTU (Maximum Transmission Unit)** là kích thước tối đa của gói ở tầng mạng mà một giao diện hoặc liên kết có thể chuyển trong một lần truyền mà không cần phân mảnh ở tầng mạng. MTU thường được cấu hình theo byte. Ethernet thông thường có MTU IP là 1500 byte, nhưng một số công nghệ truy cập, tunnel hoặc VPN có giới hạn nhỏ hơn.

**PMTU (Path MTU)** là MTU nhỏ nhất trong số các liên kết trên đường đi từ nguồn đến đích. Một đường truyền có thể đi qua Ethernet, router, liên kết WAN và tunnel VPN. Dù giao diện đầu cuối hỗ trợ gói 1500 byte, một đoạn giữa đường chỉ hỗ trợ gói nhỏ hơn thì giới hạn của đoạn đó sẽ chi phối PMTU.

**PLPMTU (Packetization Layer Path MTU)** là kích thước gói tối đa mà tầng đóng gói của giao thức có thể sử dụng an toàn sau khi dò đường truyền. Tầng đóng gói có thể là TCP hoặc một giao thức datagram như QUIC hay giao thức ứng dụng chạy trên UDP. PLPMTUD là phương pháp tìm kích thước này bằng tín hiệu phản hồi ở tầng đó.

```text
Máy gửi         Mạng truy cập       Router / VPN        Mạng đích       Máy nhận
 MTU 1500  --->   MTU 1500   --->   MTU 1380    --->    MTU 1500   --->
                                      ^
                             liên kết nhỏ nhất

PMTU của đường đi không vượt quá 1380 byte.
```

Số 1380 trong sơ đồ chỉ là ví dụ. PMTU thực tế phụ thuộc đường đi hiện tại và có thể thay đổi khi định tuyến, tunnel hoặc chính sách mạng thay đổi. Hai chiều của một phiên cũng có thể có PMTU khác nhau vì đường đi về có thể khác đường đi đi.

### 1.1. Kích thước IP không phải kích thước dữ liệu ứng dụng

MTU áp dụng cho gói IP, gồm header IP và phần dữ liệu mang theo. Phần dữ liệu đó lại có thể chứa header TCP/UDP và dữ liệu ứng dụng. Vì vậy, ứng dụng không thể mặc định rằng mình có thể gửi một thông điệp đúng bằng MTU.

Với MTU 1500 và header không có tùy chọn:

| Trường hợp | Header IP | Header tầng vận chuyển | Phần dữ liệu tối đa theo phép tính cơ bản |
|---|---:|---:|---:|
| IPv4 + TCP | 20 byte | 20 byte | 1460 byte |
| IPv6 + TCP | 40 byte | 20 byte | 1440 byte |
| IPv4 + UDP | 20 byte | 8 byte | 1472 byte |
| IPv6 + UDP | 40 byte | 8 byte | 1452 byte |

Đây là phép tính minh họa với header cơ bản. Tùy chọn TCP, header mở rộng IPv6, encapsulation và các header bổ sung làm giảm phần dữ liệu thực tế có thể đặt trong một gói. Với TCP, kích thước dữ liệu tối đa trong một segment thường được gọi là MSS (Maximum Segment Size); MSS không phải MTU.

## 2. Vì sao cần Path MTU Discovery?

Máy gửi thường chỉ biết MTU của giao diện cục bộ. Nó không nhất thiết biết các liên kết trung gian trên đường đi có MTU thấp hơn. Nếu phát một gói lớn hơn MTU của liên kết kế tiếp, router phải xử lý gói theo quy tắc của phiên bản IP và các cờ liên quan.

### 2.1. PMTUD cổ điển với IPv4

Với IPv4, PMTUD cổ điển thường gửi các gói có cờ DF (Don't Fragment) được bật. DF yêu cầu router không phân mảnh gói IPv4 đó. Nếu gói quá lớn so với MTU của liên kết kế tiếp, router loại bỏ gói và gửi thông báo ICMP Destination Unreachable, Type 3 Code 4 (Fragmentation Needed and Don't Fragment was Set) về nguồn. Thông báo có thể kèm MTU của chặng kế tiếp.

Nguồn nhận thông báo, giảm kích thước gói và thử lại. Quá trình này tiếp tục cho đến khi gói có thể đi qua đường truyền. Việc không phân mảnh giữa đường giúp tránh chi phí ghép lại và mất cả datagram khi một mảnh bị thất lạc.

### 2.2. PMTUD với IPv6

Router IPv6 không phân mảnh gói thay cho nguồn. Nếu gói IPv6 quá lớn đối với liên kết kế tiếp, router loại bỏ gói và gửi ICMPv6 Packet Too Big (Type 2, Code 0) cho nguồn, kèm MTU của liên kết. Nguồn điều chỉnh kích thước gói; nếu cần phân mảnh IPv6, việc đó do nút nguồn thực hiện bằng Fragment extension header.

ICMPv6 Packet Too Big là thành phần quan trọng của hoạt động IPv6. Chặn toàn bộ ICMPv6 có thể làm hỏng PMTUD và nhiều chức năng mạng khác, kể cả khi các gói nhỏ vẫn đi qua được.

### 2.3. ICMP là thông báo điều khiển, không phải dữ liệu ứng dụng

ICMP và ICMPv6 mang thông báo về tình trạng chuyển tiếp gói, lỗi đích và các chức năng chẩn đoán. Chúng không phải giao thức vận chuyển thay thế TCP hoặc UDP. Trong PMTUD, router gửi thông báo về nguồn để nguồn biết gói đã vượt quá giới hạn MTU ở một chặng.

Firewall có thể lọc ICMP vì chính sách bảo mật, nhưng nếu chặn nhầm các thông báo cần thiết cho PMTUD, nguồn không nhận được tín hiệu giảm kích thước. Một chính sách tốt cần cho phép các thông báo ICMP/ICMPv6 liên quan đi đến đúng nguồn, với kiểm tra trạng thái và giới hạn hợp lý, thay vì chặn toàn bộ chỉ dựa trên tên giao thức.

## 3. PMTU black hole: gói nhỏ đi qua, gói lớn biến mất

**PMTU black hole** xảy ra khi gói lớn hơn PMTU bị loại bỏ trên đường truyền, nhưng thông báo ICMP báo kích thước quá lớn không đến được nguồn. Máy gửi tiếp tục sử dụng kích thước không phù hợp hoặc chờ phản hồi; nó không biết cần giảm kích thước.

Một ví dụ thường gặp:

1. Client thiết lập được kết nối TCP vì bắt tay chỉ cần các gói tương đối nhỏ.
2. Ứng dụng gửi yêu cầu nhỏ và nhận được phản hồi.
3. Server gửi một lượng dữ liệu lớn hơn, tạo các gói IP vượt quá MTU của một tunnel trên đường đi.
4. Router loại bỏ các gói quá lớn và phát ICMP báo cần giảm kích thước.
5. Firewall hoặc thiết bị trung gian chặn ICMP đó.
6. Client không nhận được dữ liệu cần thiết; TCP có thể truyền lại nhiều lần rồi timeout.

Triệu chứng có thể gồm:

- Kết nối TCP được thiết lập nhưng truyền dữ liệu lớn bị treo.
- Trang web tải được phần đầu nhưng không tải xong nội dung hoặc phiên TLS bị dừng ở một giai đoạn trao đổi dữ liệu.
- Ping với payload nhỏ thành công nhưng ping với payload lớn thất bại.
- TCP retransmission tăng ở một chiều truyền, trong khi các kết nối hoặc yêu cầu nhỏ vẫn hoạt động.
- Sự cố chỉ xuất hiện khi đi qua VPN, PPPoE, tunnel hoặc một tuyến mạng cụ thể.

Các dấu hiệu này gợi ý vấn đề MTU, nhưng không tự chứng minh đó là nguyên nhân. Mất gói do tắc nghẽn, firewall lọc lưu lượng ứng dụng, lỗi định tuyến, máy chủ quá tải hoặc timeout cũng có thể tạo triệu chứng tương tự. Cần kết hợp phép thử kích thước, capture và phản hồi của ứng dụng.

## 4. PLPMTUD: dò PMTU ở tầng đóng gói

PLPMTUD (Packetization Layer Path MTU Discovery) được thiết kế để tìm kích thước gói sử dụng được bằng phản hồi mà tầng đóng gói có thể quan sát, chẳng hạn ACK của transport hoặc phản hồi của giao thức ứng dụng. Cách tiếp cận này không cần phụ thuộc hoàn toàn vào việc ICMP có được chuyển về nguồn hay không. Thông báo ICMP Packet Too Big/Fragmentation Needed vẫn có thể được dùng làm tín hiệu hữu ích khi nhận được.

Thay vì chỉ gửi gói lớn rồi chờ ICMP báo lỗi, tầng đóng gói chủ động gửi **probe** với kích thước được chọn. Nếu probe được xác nhận là đã đến đích, kích thước đó được xem là có thể sử dụng. Sau đó, tầng đóng gói có thể thử kích thước lớn hơn để tìm giới hạn tốt hơn.

### 4.1. Quy trình dò ở mức khái niệm

Một quy trình đơn giản hóa có thể mô tả như sau:

```mermaid
flowchart TD
    A[Chọn PLPMTU cơ sở an toàn] --> B[Gửi dữ liệu bình thường]
    B --> C[Chọn kích thước probe lớn hơn]
    C --> D[Gửi probe có thể nhận diện]
    D --> E{Có phản hồi xác nhận probe?}
    E -->|Có| F[Xác nhận kích thước mới]
    F --> G{Còn muốn dò lớn hơn?}
    G -->|Có| C
    G -->|Không| H[Dùng PLPMTU đã xác nhận]
    E -->|Không| I[Chờ / thử lại theo chính sách]
    I --> J{Có bằng chứng kích thước quá lớn?}
    J -->|Có| K[Giảm kích thước và dùng mức đã xác nhận]
    J -->|Chưa rõ| B
    K --> B
```

Các bước quan trọng:

1. **Chọn kích thước cơ sở:** bắt đầu từ một kích thước an toàn mà giao thức và môi trường hỗ trợ.
2. **Gửi dữ liệu bình thường:** duy trì truyền dữ liệu ở mức đã xác nhận để kết nối không phụ thuộc vào probe đang thử.
3. **Tạo probe lớn hơn:** tầng đóng gói phát một gói hoặc nhóm gói có kích thước ứng viên cao hơn. Probe cần được nhận diện để phản hồi có thể gắn với kích thước đang thử.
4. **Xác nhận bằng phản hồi tích cực:** ACK hoặc phản hồi tương ứng cho biết probe đã đi qua và đến được tầng có thể xác nhận.
5. **Tăng dần hoặc tìm kiếm giới hạn:** sau khi một mức được xác nhận, có thể thử mức lớn hơn trong phạm vi hợp lệ.
6. **Xử lý probe không được xác nhận:** chờ theo bộ định thời, thử lại có giới hạn và kiểm tra các tín hiệu khác. Nếu có bằng chứng gói quá lớn, quay về kích thước đã xác nhận gần nhất.

Không nhận được ACK của probe chưa chắc chứng minh MTU quá nhỏ. Gói có thể bị mất do tắc nghẽn, peer không phản hồi, ứng dụng bị treo hoặc ACK bị mất trên chiều về. Vì vậy PLPMTUD cần tránh giảm kích thước quá sớm chỉ từ một lần không có phản hồi. Thuật toán thực tế dùng bộ định thời, probe lặp lại, giới hạn thử và cơ chế phát hiện black hole để phân biệt lỗi kích thước với mất gói thông thường.

### 4.2. PLPMTUD và DPLPMTUD

PLPMTUD là phương pháp tổng quát ở tầng đóng gói. DPLPMTUD (Datagram Packetization Layer PMTU Discovery) áp dụng phương pháp này cho các giao thức datagram, nơi mỗi gói được gửi độc lập và transport không nhất thiết có ACK tích hợp.

Với TCP, ACK và số thứ tự byte cung cấp phản hồi vận chuyển để xác nhận dữ liệu. TCP có thể sử dụng thông tin đó cùng các probe được thiết kế phù hợp để dò kích thước segment.

Với UDP thuần, UDP không có ACK. Nếu ứng dụng muốn dò kích thước datagram bằng DPLPMTUD, giao thức ứng dụng hoặc transport phía trên phải cung cấp phản hồi có thể xác nhận probe. Ví dụ, một giao thức có thể gửi probe chứa mã nhận diện và yêu cầu peer phản hồi. Nếu không có phản hồi, ứng dụng cần thận trọng vì datagram có thể mất do nhiều nguyên nhân.

QUIC chạy trên UDP nhưng có cơ chế ACK ở tầng QUIC và có thể thực hiện dò PMTU theo cơ chế của giao thức. Điều này minh họa rằng việc quan sát UDP ở tầng IP không có nghĩa dữ liệu phía trên không có xác nhận hoặc cơ chế tin cậy.

## 5. TCP MSS, UDP và kích thước gói

### 5.1. MSS không phải PMTU

Trong bắt tay TCP, mỗi đầu cuối có thể quảng bá MSS để cho biết lượng dữ liệu TCP tối đa mà nó sẵn sàng nhận trong một segment. MSS thường không bao gồm header IP và header TCP. TCP stack phải tính đến PMTU, header thực tế và các giới hạn khác khi tạo segment.

Với MTU IPv4 1500 và header cơ bản, MSS thường là 1460 byte. Nếu đường truyền có PMTU thấp hơn, TCP cần giảm kích thước dữ liệu trong segment để tổng gói IP không vượt giới hạn. MSS được quảng bá trong SYN là thông tin về khả năng nhận của peer; nó không tự khám phá toàn bộ PMTU của đường đi.

### 5.2. MSS clamping là biện pháp hỗ trợ cho TCP

Một số router hoặc firewall có thể điều chỉnh MSS trong gói SYN để hai đầu TCP chọn segment nhỏ hơn. Kỹ thuật này thường được gọi là **MSS clamping**. Nó hữu ích khi tunnel có overhead cố định và thiết bị biên biết cần dành bao nhiêu byte cho phần encapsulation.

MSS clamping chỉ ảnh hưởng TCP. Nó không sửa kích thước datagram UDP, không thay thế PLPMTUD cho giao thức datagram và có thể che khuất nguyên nhân nếu áp dụng một giá trị tùy tiện. Giá trị MSS phải dựa trên MTU thực tế và overhead của đường đi.

### 5.3. UDP phải quản lý kích thước datagram

UDP giữ ranh giới datagram và không tự chia một thông điệp ứng dụng lớn thành nhiều datagram an toàn. Nếu ứng dụng gửi datagram quá lớn, IP có thể phân mảnh ở IPv4 khi được phép; IPv6 yêu cầu nguồn thực hiện phân mảnh nếu muốn dùng Fragment header. Mất một mảnh có thể khiến toàn bộ datagram không thể ghép lại.

Ứng dụng UDP nên chọn kích thước datagram phù hợp với PLPMTU đã xác nhận. Nếu cần gửi nội dung lớn, hãy chia dữ liệu ở tầng ứng dụng hoặc dùng một transport có cơ chế phân đoạn, xác nhận và kiểm soát tắc nghẽn phù hợp. Không nên mặc định rằng mọi mạng đều hỗ trợ datagram có kích thước gần MTU Ethernet 1500.

## 6. Chẩn đoán PMTU và ICMP bị chặn

Khi nghi ngờ PMTU black hole, hãy so sánh hành vi với gói nhỏ và gói lớn, xác định đường đi, sau đó quan sát xem thông báo ICMP có xuất hiện và có đến được nguồn hay không.

### 6.1. Xác nhận giao diện và tuyến đường

Trên Linux:

```bash
# Xem MTU và trạng thái giao diện
ip link show

# Xem tuyến được chọn đến một địa chỉ đích
ip route get 203.0.113.20

# Dò đường và quan sát thông tin PMTU nếu có
tracepath -n 203.0.113.20
```

Thay địa chỉ ví dụ bằng địa chỉ đích thực tế. `ip link` cho biết MTU cục bộ; nó không trực tiếp cho biết PMTU của toàn tuyến. `tracepath` có thể giúp quan sát giới hạn theo chặng, nhưng kết quả phụ thuộc phản hồi ICMP và chính sách mạng.

Trên Windows:

```powershell
# Xem MTU của các giao diện IPv4
netsh interface ipv4 show subinterfaces

# Xem thông tin địa chỉ và MTU của các giao diện IP
Get-NetIPInterface |
    Format-Table InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# Xem tuyến đến đích
Get-NetRoute -AddressFamily IPv4
```

### 6.2. Thử kích thước gói bằng ping

Ping giúp kiểm tra sơ bộ kích thước gói có thể đi qua. Với IPv4 trên Linux, có thể yêu cầu không phân mảnh bằng `-M do`:

```bash
# 1472 byte ICMP payload + 8 byte ICMP + 20 byte IPv4 = 1500 byte
ping -M do -s 1472 203.0.113.20

# Thử lại với payload nhỏ hơn
ping -M do -s 1352 203.0.113.20
```

Trên Windows, `-f` đặt cờ Don't Fragment cho IPv4 và `-l` chọn kích thước dữ liệu ICMP:

```powershell
# Tổng gói IPv4 cơ bản là 1500 byte
ping -f -l 1472 203.0.113.20

# Thử với kích thước nhỏ hơn
ping -f -l 1352 203.0.113.20
```

Với IPv6, có thể thử payload ICMPv6 theo kích thước phù hợp:

```bash
# 1452 byte payload + 8 byte ICMPv6 + 40 byte IPv6 = 1500 byte
ping -6 -s 1452 2001:db8::20
```

Các con số trên giả định header IP cơ bản và MTU mục tiêu 1500 byte. Nếu MTU mục tiêu khác, điều chỉnh payload theo công thức: MTU trừ header IP và header ICMP/ICMPv6. Cú pháp và cách xử lý PMTU của `ping` có thể khác theo hệ điều hành hoặc bản triển khai.

Nếu kích thước lớn thất bại, hãy giảm dần hoặc tìm kiếm nhị phân để khoanh vùng ngưỡng, rồi thử lại. Tuy nhiên, ping không phải phép đo PMTU tuyệt đối: đích có thể chặn ICMP Echo, router có thể giới hạn tốc độ ICMP, đường đi và đường về có thể khác nhau, hoặc thông báo lỗi ICMP bị lọc. Kết quả ping cần được đối chiếu với lưu lượng ứng dụng và capture.

### 6.3. Bắt ICMP và TCP retransmission

Trên Linux, dùng tcpdump để quan sát ICMP, ICMPv6 và lưu lượng TCP liên quan:

```bash
# Quan sát thông báo ICMP và ICMPv6
sudo tcpdump -ni any 'icmp or icmp6'

# Quan sát kết nối TCP đến máy chủ ứng dụng
sudo tcpdump -ni any 'host 203.0.113.20 and tcp'

# Lưu capture để mở bằng Wireshark
sudo tcpdump -ni any 'host 203.0.113.20' -w pmtu-check.pcap
```

Trong Wireshark, các display filter hữu ích gồm:

```text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
```

Filter thứ nhất tìm thông báo IPv4 Fragmentation Needed; filter thứ hai tìm ICMPv6 Packet Too Big. Các filter TCP giúp quan sát dấu hiệu truyền lại và ACK trùng. Nếu capture ở nguồn không thấy ICMP, có thể thông báo chưa được phát, bị chặn trước điểm bắt hoặc đi qua giao diện khác. Capture tại router hoặc đầu bên kia có thể giúp xác định vị trí bị mất.

### 6.4. Diễn giải kết quả

| Quan sát | Ý nghĩa có thể có | Bước tiếp theo |
|---|---|---|
| Gói nhỏ và lớn đều thành công | Đường đi có thể hỗ trợ kích thước đang thử | Kiểm tra đúng giao thức, địa chỉ và đường đi của ứng dụng |
| Gói nhỏ thành công, gói lớn nhận thông báo Fragmentation Needed / Packet Too Big | Có một chặng MTU thấp hơn kích thước đang thử | Xác nhận nguồn nhận được ICMP và điều chỉnh kích thước |
| Gói nhỏ thành công, gói lớn im lặng | Có thể là PMTU black hole, nhưng cũng có thể do lọc Echo hoặc mất gói | Bắt ICMP ở hai đầu và thử bằng lưu lượng ứng dụng |
| TCP retransmission tăng khi truyền phản hồi lớn | Có thể có gói lớn bị loại bỏ hoặc mất gói trên đường truyền | Kiểm tra PMTU, ICMP và capture hai chiều |
| Chỉ lỗi khi bật VPN hoặc tunnel | Encapsulation có thể làm giảm MTU hữu dụng | Đo MTU của tunnel và kiểm tra overhead |

## 7. Ví dụ: VPN làm phát sinh PMTU black hole

Một ứng dụng nội bộ chạy bình thường khi máy client kết nối trực tiếp vào mạng công ty. Khi người dùng bật VPN, đăng nhập vẫn thành công nhưng tải tệp lớn thường dừng giữa chừng.

Điều tra có thể cho thấy:

1. Socket TCP được thiết lập và yêu cầu nhỏ nhận được phản hồi.
2. Giao diện vật lý có MTU 1500, trong khi tunnel VPN có MTU thấp hơn do phải thêm header encapsulation.
3. Một số gói IP được tạo theo kích thước phù hợp với giao diện vật lý nhưng vượt quá MTU hữu dụng của tunnel.
4. Thiết bị tunnel hoặc router loại bỏ các gói đó và phát thông báo ICMP báo kích thước quá lớn.
5. Firewall chặn thông báo ICMP trước khi chúng đến máy nguồn.
6. Máy nguồn không giảm kích thước phù hợp, dẫn đến truyền lại và timeout.

Có thể xác nhận giả thuyết bằng cách so sánh kết quả khi bật/tắt VPN, kiểm tra MTU giao diện tunnel, thử kích thước ping có kiểm soát và bắt ICMP tại các điểm phù hợp. Nếu điều chỉnh tạm thời MTU tunnel thấp hơn làm ứng dụng hoạt động, đó là bằng chứng hỗ trợ cho giả thuyết, nhưng vẫn cần xác định cấu hình đúng và phạm vi ảnh hưởng.

## 8. Biện pháp khắc phục

Chọn cách sửa dựa trên vị trí gây mất gói và giao thức đang sử dụng:

1. **Cho phép thông báo ICMP cần thiết:** cấu hình firewall/router để ICMPv4 Fragmentation Needed và ICMPv6 Packet Too Big có thể đến được nguồn tương ứng. Với IPv6, không chặn toàn bộ ICMPv6 vì nhiều chức năng cốt lõi phụ thuộc vào nó.
2. **Đặt MTU phù hợp cho tunnel:** tính đến overhead của encapsulation và kiểm tra cả chiều đi lẫn chiều về. MTU thấp hơn có thể làm giảm hiệu suất vì tăng số gói, nên chỉ chọn sau khi đo.
3. **Dùng MSS clamping khi phù hợp:** có thể giảm kích thước segment TCP qua tunnel, nhưng không giải quyết datagram UDP và không thay thế PMTU discovery tổng quát.
4. **Triển khai PLPMTUD hoặc DPLPMTUD:** giao thức ở tầng đóng gói chủ động dò kích thước bằng phản hồi có thể xác nhận, giúp hoạt động tốt hơn khi ICMP không đáng tin cậy.
5. **Giữ thông điệp UDP trong giới hạn an toàn:** ứng dụng cần chọn kích thước dựa trên PLPMTU, chia nhỏ dữ liệu nếu cần và có cơ chế phát hiện thiếu mảnh hoặc hết hạn.

Không nên khắc phục bằng cách chặn thêm ICMP, tắt cơ chế PMTU một cách rộng rãi hoặc đặt MTU tùy tiện trên mọi giao diện. Những thay đổi này có thể khiến một số tuyến hoạt động trong khi làm giảm hiệu năng hoặc gây lỗi cho tuyến khác.

## 9. Những nhầm lẫn thường gặp

- **“MTU của card mạng chính là PMTU.”** MTU cục bộ chỉ mô tả một liên kết; PMTU bị giới hạn bởi liên kết nhỏ nhất trên toàn tuyến.
- **“Chặn ICMP chỉ ảnh hưởng ping.”** Chặn thông báo lỗi cần thiết có thể làm PMTUD thất bại và khiến TCP hoặc UDP mất các gói lớn.
- **“Ping nhỏ thành công nghĩa là đường truyền hoàn toàn ổn.”** Ping nhỏ chỉ xác nhận một gói ICMP nhỏ đã nhận được phản hồi; nó không kiểm tra mọi kích thước hoặc mọi giao thức.
- **“Không có ACK của probe chắc chắn là MTU quá lớn.”** Probe hoặc ACK có thể mất do tắc nghẽn, lỗi peer hay đường về; PLPMTUD cần xác minh trước khi hạ kích thước.
- **“MSS bằng MTU.”** MSS chỉ tính phần dữ liệu TCP, còn MTU áp dụng cho gói IP và bao gồm các header.
- **“MSS clamping sửa được mọi PMTU black hole.”** Kỹ thuật này chỉ tác động TCP; ứng dụng UDP cần cơ chế riêng.
- **“IPv6 router sẽ phân mảnh gói quá lớn.”** Router IPv6 không phân mảnh gói; nguồn phải điều chỉnh kích thước hoặc tự phân mảnh theo quy tắc IPv6.

## 10. Ghi nhớ

PMTU là giới hạn kích thước gói IP trên toàn đường truyền. PMTUD cổ điển dùng thông báo ICMP để báo cho nguồn biết khi gói vượt quá MTU của một chặng. Nếu thông báo đó bị chặn, gói nhỏ vẫn có thể hoạt động trong khi gói lớn bị loại bỏ âm thầm, tạo ra PMTU black hole.

PLPMTUD dò kích thước bằng probe và phản hồi tích cực ở tầng đóng gói, giảm sự phụ thuộc vào ICMP. Với datagram, DPLPMTUD cần giao thức phía trên cung cấp tín hiệu xác nhận phù hợp. Khi chẩn đoán, hãy kiểm tra MTU giao diện và tunnel, thử nhiều kích thước có kiểm soát, bắt ICMP/ICMPv6, quan sát retransmission và xác nhận bằng lưu lượng ứng dụng thực tế.
