# MSS được quảng bá ở đâu và không phải MTU

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền một luồng byte có kết nối, còn UDP gửi các datagram độc lập. TCP dùng handshake, ACK và truyền lại để hỗ trợ truyền dữ liệu tin cậy; đồng thời điều khiển luồng và điều khiển tắc nghẽn để thích ứng với khả năng của hai đầu và mạng. Khi truyền dữ liệu, TCP còn phải chọn kích thước mỗi đoạn sao cho phù hợp với khả năng nhận của đối tác và giới hạn của đường truyền. Hai khái niệm thường bị nhầm ở đây là **MSS (Maximum Segment Size)** và **MTU (Maximum Transmission Unit)**.

MSS được một đầu TCP quảng bá trong tùy chọn của gói SYN để cho đầu kia biết lượng dữ liệu TCP tối đa mà nó sẵn sàng nhận trong một segment. MTU là giới hạn kích thước gói ở tầng IP trên một liên kết. MSS và MTU có liên quan, nhưng đo hai phần khác nhau của gói tin.

## 1. MSS là gì?

MSS là số byte dữ liệu TCP tối đa được mang trong một TCP segment. Giá trị MSS **không bao gồm** header TCP và header IP. Nó chỉ tính phần dữ liệu ứng dụng mà TCP mang theo.

Ví dụ, nếu một đầu TCP quảng bá MSS là `1460`, điều đó có nghĩa đầu đối tác nên giới hạn phần dữ liệu TCP gửi đến nó ở mức tối đa 1460 byte cho mỗi segment. Đây không phải cam kết rằng mọi segment đều có đúng 1460 byte dữ liệu. Segment thực tế có thể nhỏ hơn vì ứng dụng ghi ít dữ liệu, cửa sổ nhận, cửa sổ tắc nghẽn, dữ liệu còn lại hoặc giới hạn MTU trên đường truyền.

MSS có trường độ dài 16 bit và được mã hóa trong TCP option:

| Thuộc tính | Giá trị |
|---|---|
| Tên tùy chọn | Maximum Segment Size (MSS) |
| TCP option kind | `2` |
| Độ dài tùy chọn | `4` byte |
| Nội dung | Kind (1 byte), Length (1 byte), MSS (2 byte) |
| Thời điểm gửi | Trong segment có cờ SYN |

MSS là giới hạn cho dữ liệu TCP trong một segment theo hướng gửi đến đầu đã quảng bá giá trị đó. Nó không phải kích thước toàn bộ gói IP và cũng không phải kích thước của một lần `send()` hoặc `write()` từ ứng dụng.

## 2. MSS được quảng bá ở đâu trong TCP handshake?

MSS nằm trong **TCP Options của header TCP**, thường xuất hiện trong gói SYN và SYN-ACK khi hai đầu thiết lập kết nối. Tùy chọn MSS chỉ được gửi trong segment có cờ SYN. Mỗi đầu tự quảng bá MSS của mình; hai giá trị có thể khác nhau.

Giả sử máy khách A kết nối đến máy chủ B:

```text
Máy khách A                                      Máy chủ B
    |                                                |
    | SYN, MSS = 1460 ------------------------------>|
    |                                                |
    |<------------------------------ SYN-ACK, MSS = 1200
    |                                                |
    | ACK ------------------------------------------>|
    |                                                |
```

Đọc hai giá trị theo hướng dữ liệu:

- Trong SYN, A quảng bá `MSS = 1460`. A đang nói với B rằng A có thể nhận tối đa 1460 byte dữ liệu TCP trong mỗi segment. Vì vậy, khi B gửi dữ liệu đến A, B phải tôn trọng MSS 1460 mà A đã quảng bá.
- Trong SYN-ACK, B quảng bá `MSS = 1200`. B đang nói với A rằng B có thể nhận tối đa 1200 byte dữ liệu TCP trong mỗi segment. Vì vậy, khi A gửi dữ liệu đến B, A phải tôn trọng MSS 1200 mà B đã quảng bá.

Do đó, trong ví dụ này, giới hạn MSS được quảng bá cho chiều A → B là 1200 byte dữ liệu TCP mỗi segment; giới hạn cho chiều B → A là 1460 byte. **Bên gửi sử dụng MSS do bên nhận quảng bá**, chứ không dùng giá trị MSS do chính mình gửi để giới hạn dữ liệu đi ra.

MSS được xét độc lập theo từng chiều. Một kết nối TCP có thể có kích thước dữ liệu tối đa khác nhau ở chiều gửi lên và chiều gửi xuống. Khi một đầu không gửi tùy chọn MSS, TCP áp dụng giá trị mặc định theo tiêu chuẩn; trong thực tế, các TCP stack hiện đại thường quảng bá MSS rõ ràng trong SYN.

### Phân biệt MSS với các tùy chọn TCP khác

TCP có thể mang nhiều tùy chọn trong SYN, chẳng hạn:

| Tùy chọn | Mục đích |
|---|---|
| MSS | Giới hạn lượng dữ liệu TCP tối đa mà đầu gửi tùy chọn sẵn sàng nhận trong một segment. |
| Window Scale | Cho phép biểu diễn cửa sổ nhận lớn hơn giới hạn trường Window cơ bản. |
| SACK Permitted | Thông báo khả năng sử dụng Selective Acknowledgment. |
| Timestamps | Mang dấu thời gian, hỗ trợ đo RTT và một số cơ chế bảo vệ TCP. |

Các tùy chọn này nằm trong TCP header. Chúng không phải trường của IP header và không thay đổi ý nghĩa của MSS.

## 3. MSS khác MTU như thế nào?

MTU là kích thước tối đa của một gói ở tầng liên kết hoặc gói IP được phép đi qua một giao diện/liên kết theo cấu hình. MSS là số byte dữ liệu TCP tối đa trong một segment. MTU tính toàn bộ gói IP; MSS chỉ tính dữ liệu TCP.

| Tiêu chí | MTU | MSS |
|---|---|---|
| Thuộc phạm vi | Liên kết/giao diện mạng ở tầng IP hoặc tầng dưới | TCP ở tầng vận chuyển |
| Đo lường | Kích thước gói IP tối đa có thể truyền trên liên kết | Số byte dữ liệu TCP tối đa trong một segment |
| Có tính header IP? | Có, vì MTU áp dụng cho toàn bộ gói IP | Không |
| Có tính header TCP? | Có, vì header TCP nằm trong gói IP | Không |
| Ví dụ | Ethernet thường có MTU IP 1500 byte | IPv4/TCP thường có MSS 1460 byte khi dùng MTU 1500 và header cơ bản |

Với IPv4 không có IP option và TCP option, công thức thường dùng là:

```text
MSS = MTU - IPv4 header - TCP header
    = 1500 - 20 - 20
    = 1460 byte
```

Với IPv6 cơ bản, header IP dài 40 byte:

```text
MSS = 1500 - 40 - 20
    = 1440 byte
```

Đây là phép tính minh họa cho MTU 1500 và các header cơ bản. IP extension headers, TCP options và giới hạn cấu hình khác có thể làm giảm lượng dữ liệu thực tế được gửi trong một gói. TCP phải tính phần header bổ sung khi tạo segment để gói IP không vượt giới hạn kích thước áp dụng.

Một cách nhớ hữu ích:

```text
+----------------------- Một gói IP -----------------------+
| IP header | TCP header |           TCP data               |
+-----------------------------------------------------------+
|<--------------------------- MTU ------------------------->|
                         |<------------- MSS -------------->|
```

MSS chỉ bao phủ vùng `TCP data`; MTU bao phủ toàn bộ gói IP. Vì vậy, nói “MSS là MTU” hoặc “MSS 1460 nghĩa là gói tin dài 1460 byte” đều không chính xác.

## 4. Vì sao MSS quảng bá không luôn bằng kích thước dữ liệu thực tế?

MSS trong SYN cho biết giới hạn nhận của đối tác. Khi gửi dữ liệu, TCP còn phải tuân theo các giới hạn khác. Một cách khái quát, kích thước dữ liệu TCP trong segment không vượt quá giới hạn nhỏ nhất có liên quan:

- MSS mà đầu nhận đã quảng bá.
- Kích thước payload còn lại sau khi trừ header IP và TCP khỏi Path MTU.
- Giới hạn gửi cục bộ và các điều kiện vận hành của TCP.

**Path MTU (PMTU)** là MTU nhỏ nhất trên toàn bộ đường đi từ nguồn đến đích. Ví dụ, hai máy có thể kết nối qua Ethernet MTU 1500, nhưng một đường hầm VPN trên tuyến chỉ hỗ trợ gói IP 1400 byte. Với IPv4 và các header cơ bản, giới hạn payload theo PMTU 1400 là:

```text
1400 - 20 byte IPv4 header - 20 byte TCP header = 1360 byte
```

Ngay cả khi đối tác quảng bá MSS 1460, bên gửi vẫn cần giảm dữ liệu mỗi segment xuống mức phù hợp với PMTU. Nếu có TCP options trong segment dữ liệu, phần header tăng lên và payload có thể cần nhỏ hơn nữa.

Ngược lại, nếu đối tác quảng bá MSS 1200 nhưng PMTU cho phép gói lớn hơn, bên gửi vẫn phải tôn trọng MSS 1200. Đường truyền có thể chuyển gói lớn hơn, nhưng đầu nhận đã thông báo giới hạn dữ liệu TCP mà nó chấp nhận trong mỗi segment.

Ngoài ra, TCP không nhất thiết lấp đầy MSS trong mọi segment. Ứng dụng có thể ghi một lượng dữ liệu nhỏ; TCP có thể trì hoãn hoặc gom dữ liệu; cửa sổ nhận và congestion window cũng có thể giới hạn lượng dữ liệu đang được truyền. MSS là mức trần theo segment, không phải kích thước cố định.

## 5. MTU, Path MTU Discovery và MSS clamping

MTU có thể khác nhau giữa các liên kết. Khi gói IP đi qua nhiều router hoặc tunnel, giới hạn nhỏ nhất trên tuyến quyết định PMTU. TCP cần điều chỉnh kích thước segment để tránh tạo gói vượt giới hạn đó.

**Path MTU Discovery (PMTUD)** giúp thiết bị tìm ra giới hạn kích thước gói trên đường đi. Với IPv4, cơ chế truyền thống dựa vào việc không phân mảnh gói (DF) và thông báo ICMP “Fragmentation Needed” khi một router không thể chuyển tiếp gói quá lớn. Với IPv6, router không phân mảnh gói thay cho nguồn; nó gửi ICMPv6 Packet Too Big để nguồn giảm kích thước gói.

Nếu thông báo ICMP cần thiết bị chặn, nguồn có thể tiếp tục gửi các gói quá lớn mà không nhận được tín hiệu phải giảm kích thước. Hiện tượng này thường được gọi là **PMTU black hole**. Một dấu hiệu có thể gặp là handshake TCP thành công và trao đổi dữ liệu nhỏ hoạt động, nhưng truyền dữ liệu lớn bị treo hoặc liên tục retransmit.

**MSS clamping** là kỹ thuật trên router hoặc firewall điều chỉnh giá trị MSS trong TCP SYN/SYN-ACK đi qua thiết bị. Thiết bị có thể hạ MSS xuống mức phù hợp với MTU của đường hầm hoặc tuyến mạng. Ví dụ, router VPN có thể giảm MSS quảng bá để các segment TCP tránh tạo gói IP vượt giới hạn của tunnel.

MSS clamping tác động đến giá trị MSS trong TCP option; nó không thay đổi MTU vật lý của liên kết và không phải cơ chế chung cho mọi loại lưu lượng. Nó thường là biện pháp tương thích khi PMTUD gặp vấn đề hoặc khi thiết bị cần áp giới hạn rõ ràng cho kết nối TCP. Vẫn nên cấu hình MTU và cho phép các thông báo ICMP cần thiết để PMTUD hoạt động đúng.

## 6. Quan sát MSS bằng công cụ phân tích gói tin

Để biết MSS thực tế mà hai đầu quảng bá, hãy bắt gói trong lúc tạo một kết nối TCP mới. Gói SYN và SYN-ACK là nơi cần quan sát; các gói dữ liệu sau đó không mang tùy chọn MSS.

### 6.1. Wireshark

Trong Wireshark, dùng display filter:

```text
tcp.options.mss_val
```

Hoặc lọc riêng các gói bắt tay TCP:

```text
tcp.flags.syn == 1
```

Chọn gói SYN hoặc SYN-ACK, mở phần **Transmission Control Protocol**, rồi mở **Options** để tìm **Maximum segment size**. Ghi lại địa chỉ nguồn/đích, cổng nguồn/đích, cờ SYN/ACK và giá trị MSS. So sánh giá trị trong SYN với SYN-ACK để xác định giới hạn mà mỗi bên quảng bá cho chiều nhận của mình.

### 6.2. tcpdump trên Linux

Có thể bắt các gói SYN với chế độ hiển thị chi tiết:

```bash
sudo tcpdump -ni eth0 -vv 'tcp[tcpflags] & tcp-syn != 0'
```

Thay `eth0` bằng tên giao diện mạng thực tế. Tùy phiên bản tcpdump và cách giải mã, phần verbose có thể hiển thị các TCP options như MSS, window scale, SACK permitted và timestamps.

Để lưu capture rồi phân tích bằng Wireshark:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-handshake.pcap 'tcp[tcpflags] & tcp-syn != 0'
```

### 6.3. tshark

Nếu đã có file capture, có thể trích giá trị MSS cùng hai đầu giao tiếp:

```bash
tshark -r tcp-handshake.pcap -Y 'tcp.options.mss_val' \
  -T fields \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.options.mss_val
```

Lệnh trên dùng các trường địa chỉ IPv4; nếu capture chứa IPv6, bổ sung các trường `ipv6.src` và `ipv6.dst` để hiển thị địa chỉ tương ứng.

## 7. Kiểm tra MTU và PMTU khi kích thước gói có vấn đề

Quan sát MSS trong handshake giúp biết hai đầu đã quảng bá gì. Để tìm giới hạn của đường đi, cần kiểm tra MTU giao diện và PMTU.

Trên Linux:

```bash
# Xem MTU và trạng thái giao diện
ip link show dev eth0

# Xem tuyến được chọn đến địa chỉ đích
ip route get 203.0.113.20

# Thăm dò PMTU bằng tracepath nếu công cụ có sẵn
tracepath -n 203.0.113.20
```

Với IPv4 trên Linux, có thể thử một gói ICMP không cho phép phân mảnh:

```bash
ping -M do -s 1472 203.0.113.20
```

Trong ví dụ này, 1472 byte là dữ liệu ICMP; cộng 8 byte ICMP header và 20 byte IPv4 header sẽ thành gói IP 1500 byte. Nếu đường đi không hỗ trợ kích thước đó, kết quả có thể báo cần phân mảnh hoặc không nhận được phản hồi. Thử giảm dần kích thước để khảo sát giới hạn; cần lưu ý firewall có thể chặn ICMP nên kết quả ping không phải lúc nào cũng phản ánh chính xác PMTU.

Trên Windows, có thể xem MTU của các giao diện:

```powershell
Get-NetIPInterface | Select-Object InterfaceAlias, AddressFamily, NlMtu
```

Với đích IPv4, có thể thử kích thước gói bằng cờ không phân mảnh:

```powershell
ping -f -l 1472 203.0.113.20
```

Ở đây `-l 1472` chỉ định số byte dữ liệu ICMP; `-f` yêu cầu đặt cờ Don't Fragment trong gói IPv4. Như ví dụ Linux, kích thước IP tổng cộng là 1500 byte với header cơ bản. Hãy điều chỉnh giá trị theo MTU cần kiểm tra và chính sách mạng.

## 8. Ví dụ chẩn đoán: kết nối được nhưng truyền tệp lớn bị treo

Một máy khách có thể hoàn tất TCP handshake đến máy chủ. Ứng dụng trao đổi vài byte ban đầu thành công, nhưng khi tải tệp lớn thì tốc độ dừng lại và TCP retransmit nhiều lần. Có thể kiểm tra theo trình tự:

1. **Xác nhận handshake:** bắt SYN và SYN-ACK; đọc MSS hai phía quảng bá. Kiểm tra xem router hoặc firewall có thay đổi giá trị MSS hay không.
2. **Kiểm tra giao diện:** xem MTU trên máy khách, máy chủ và các giao diện tunnel/VPN trên đường đi.
3. **Ước lượng PMTU:** dùng `tracepath` hoặc phép thử ICMP phù hợp để xem đường đi có giới hạn nhỏ hơn MTU giao diện hay không.
4. **Quan sát gói dữ liệu:** trong capture, so sánh kích thước gói IP với PMTU dự kiến; tìm retransmission, ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.
5. **Kiểm tra đường hầm và firewall:** xác nhận tunnel có overhead làm giảm MTU, và các thông báo ICMP cần thiết có được chuyển tiếp hay không. Nếu thiết bị đang dùng MSS clamping, kiểm tra giá trị sau khi gói SYN đi qua thiết bị.

Ví dụ: giao diện Ethernet có MTU 1500, nhưng tunnel chỉ hỗ trợ PMTU 1400. Một đầu quảng bá MSS 1460. Giá trị đó không đảm bảo có thể gửi 1460 byte TCP data qua tunnel trong một gói IP duy nhất. Với IPv4 và header cơ bản, payload phù hợp với PMTU 1400 là 1360 byte. Nếu PMTUD không hoạt động, thiết bị trung gian có thể cần clamp MSS để tránh segment quá lớn; sau đó vẫn nên xử lý nguyên nhân khiến PMTUD thất bại.

## 9. MSS có áp dụng cho UDP không?

Không. MSS là khái niệm của TCP vì TCP chia luồng byte thành các segment và quảng bá giới hạn dữ liệu nhận trong handshake. UDP gửi datagram độc lập và không có TCP handshake để trao đổi MSS.

UDP vẫn chịu giới hạn MTU và PMTU ở tầng IP. Nếu datagram UDP quá lớn so với đường truyền, gói IP có thể cần phân mảnh ở IPv4 hoặc bị loại bỏ và báo Packet Too Big ở IPv6. Ứng dụng dùng UDP cần chọn kích thước datagram phù hợp với đường đi hoặc có cơ chế xử lý kích thước và mất gói riêng. Không thể dùng MSS để mô tả kích thước payload UDP.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| MSS nằm trong IP header. | MSS là TCP option trong TCP header. |
| MSS được gửi trong mọi TCP segment. | MSS được quảng bá trong segment có SYN, thường là SYN và SYN-ACK của handshake. |
| Một đầu dùng MSS do chính nó gửi để giới hạn dữ liệu gửi đi. | Bên gửi dùng MSS mà bên nhận quảng bá. |
| MSS 1460 nghĩa là toàn bộ gói IP dài 1460 byte. | MSS 1460 là 1460 byte TCP data; IP và TCP headers nằm ngoài giá trị này. |
| MSS luôn bằng MTU trừ 40 byte. | Đó chỉ là phép tính cơ bản cho IPv4 với header 20 byte mỗi tầng; IPv6, options, tunnel và cấu hình khác làm thay đổi kết quả. |
| MSS quảng bá là kích thước mọi segment thực tế. | Segment có thể nhỏ hơn do PMTU, cửa sổ, ứng dụng và các giới hạn khác. |
| UDP có MSS. | UDP không có MSS; datagram UDP vẫn phải phù hợp với MTU/PMTU. |

## 11. Ghi nhớ

- MSS là lượng dữ liệu TCP tối đa trong một segment, không tính IP header và TCP header.
- MSS được quảng bá bằng TCP option kind `2`, dài 4 byte, trong các segment có cờ SYN.
- Mỗi đầu quảng bá giới hạn nhận của chính mình; bên gửi sử dụng giá trị do bên nhận gửi.
- MTU giới hạn kích thước toàn bộ gói IP trên liên kết; MSS chỉ giới hạn phần TCP data.
- PMTU là giới hạn nhỏ nhất trên đường đi và có thể buộc TCP gửi payload nhỏ hơn MSS đã quảng bá.
- MSS clamping điều chỉnh MSS trong SYN để thích ứng với đường truyền hoặc tunnel; nó không thay đổi MTU.
- Wireshark, tcpdump và tshark giúp quan sát MSS trong handshake; công cụ kiểm tra MTU/PMTU giúp tìm giới hạn của đường đi.
- UDP không có MSS nhưng vẫn phải xử lý giới hạn kích thước datagram theo MTU/PMTU.

Khi đọc một capture TCP, hãy tìm MSS trong SYN và SYN-ACK, xác định mỗi giá trị áp dụng cho chiều nào, rồi so sánh với MTU và PMTU. Cách đọc này giúp phân biệt giới hạn do đầu nhận quảng bá với giới hạn do đường truyền áp đặt.
