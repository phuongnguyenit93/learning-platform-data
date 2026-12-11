# Cấu trúc đoạn TCP và độ dài phần đầu

TCP truyền dữ liệu dưới dạng luồng byte. Trước phần dữ liệu ứng dụng, mỗi đoạn TCP (*TCP segment*) có một **phần đầu (header)** chứa thông tin để hai đầu kết nối xác định cổng, theo dõi thứ tự byte, xác nhận dữ liệu, điều khiển luồng và kiểm tra lỗi. Đọc được cấu trúc header giúp giải thích vì sao Wireshark hiển thị một segment có `SYN`, `ACK`, `Window`, `Options` hoặc `Checksum` như thế nào.

Phần đầu TCP có độ dài tối thiểu **20 byte** và tối đa **60 byte**. Độ dài thay đổi khi segment mang các tùy chọn TCP. Trường `Data Offset` cho biết nơi bắt đầu dữ liệu, vì vậy thiết bị nhận có thể xác định chính xác ranh giới giữa header và payload.

## 1. TCP segment nằm ở đâu trong gói tin?

Khi gửi qua mạng Ethernet, dữ liệu thường được đóng gói qua nhiều lớp. TCP tạo segment, IP đặt segment vào payload của một IP packet, sau đó lớp liên kết đóng gói packet vào frame để truyền trên liên kết.

```text
+----------------------+------------------------------------------+
| Ethernet frame       |                                          |
|  +-------------------+--------------------------------------+   |
|  | IP packet         |                                      |   |
|  |  +----------------+----------------------------------+  |   |
|  |  | TCP segment    |                                  |  |   |
|  |  |  +-------------+-------------------------------+  |  |   |
|  |  |  | TCP header  | TCP payload (có thể rỗng)      |  |  |   |
|  |  |  +-------------+-------------------------------+  |  |   |
|  |  +--------------------------------------------------+  |   |
|  +--------------------------------------------------------+   |
+--------------------------------------------------------------+
```

Trong cách gọi thông dụng, người ta đôi khi gọi toàn bộ IP packet là “gói TCP”. Khi phân tích chính xác, cần phân biệt header Ethernet, header IP, header TCP và dữ liệu TCP. Ví dụ, trường `Total Length` của IPv4 hoặc `Payload Length` của IPv6 thuộc header IP; `Data Offset` thuộc header TCP.

## 2. Bố cục phần đầu TCP cố định

Mọi segment TCP đều bắt đầu bằng 20 byte header cố định. Các trường có độ dài và vị trí xác định như sau:

| Vị trí byte trong TCP header | Trường | Độ dài | Chức năng |
|---:|---|---:|---|
| 0–1 | Source Port | 16 bit | Cổng nguồn của socket gửi |
| 2–3 | Destination Port | 16 bit | Cổng đích của socket nhận |
| 4–7 | Sequence Number | 32 bit | Số thứ tự của byte đầu tiên trong phần dữ liệu; trong segment SYN, số này là ISN dùng để khởi tạo không gian số thứ tự |
| 8–11 | Acknowledgment Number | 32 bit | Byte tiếp theo mà bên gửi ACK mong đợi nhận, khi cờ ACK được bật |
| 12–13 | Data Offset, Reserved và Flags | 16 bit | Cho biết độ dài header và các cờ điều khiển |
| 14–15 | Window | 16 bit | Cửa sổ nhận được quảng bá, trước khi áp dụng Window Scale nếu đã thương lượng |
| 16–17 | Checksum | 16 bit | Kiểm tra lỗi trên pseudo-header, TCP header và dữ liệu TCP |
| 18–19 | Urgent Pointer | 16 bit | Thông tin vị trí dữ liệu khẩn khi cờ URG được bật |
| Từ byte 20 | Options và Padding | Thay đổi | Tùy chọn mở rộng TCP và phần đệm căn chỉnh |
| Sau header | Data | Thay đổi | Byte dữ liệu của ứng dụng |

Các số cổng, sequence number, acknowledgment number và những trường nhiều byte được truyền theo thứ tự byte mạng (*network byte order*, byte có trọng số cao trước). Khi đọc dữ liệu thô, phải ghép đúng các byte theo thứ tự này trước khi chuyển thành số.

## 3. `Data Offset` quyết định độ dài header

`Data Offset` là trường 4 bit ở đầu byte thứ 12 của TCP header (đếm từ byte 0). Giá trị của nó biểu diễn số **từ 32 bit**, tức số nhóm 4 byte, tính từ đầu header TCP đến đầu payload.

\[
\text{TCP Header Length} = \text{Data Offset} \times 4\text{ byte}
\]

Vì trường có 4 bit nên giá trị có thể biểu diễn từ 0 đến 15. Một header hợp lệ phải dài ít nhất 20 byte, do đó `Data Offset` tối thiểu là 5. Giá trị lớn nhất là 15, tương ứng 60 byte. Như vậy, tối đa 40 byte có thể dành cho Options và Padding.

| Data Offset | Độ dài header | Độ dài tối đa dành cho Options và Padding |
|---:|---:|---:|
| 5 | 20 byte | 0 byte |
| 6 | 24 byte | 4 byte |
| 10 | 40 byte | 20 byte |
| 15 | 60 byte | 40 byte |

Ví dụ, nếu `Data Offset = 8`, header TCP dài `8 × 4 = 32` byte. Trong đó 20 byte là phần cố định và 12 byte còn lại là Options cùng Padding. Payload bắt đầu tại byte thứ 32 tính từ đầu TCP header.

Nếu một bộ phân tích đọc `Data Offset` bằng 5 thì nó tìm payload ngay sau 20 byte đầu. Nếu đọc bằng 8, nó phải bỏ qua thêm 12 byte tùy chọn. Đọc sai trường này sẽ khiến mọi byte phía sau bị diễn giải sai vị trí.

## 4. Các cờ điều khiển TCP

Trong 16 bit ở byte 12–13, bốn bit đầu là `Data Offset`, ba bit tiếp theo được dành riêng, và chín bit còn lại là các cờ điều khiển hiện đại. Tám cờ nằm ở byte thứ 13 thường thấy trong bản capture; cờ NS nằm cạnh nhóm bit dành riêng ở byte thứ 12.

| Cờ | Ý nghĩa và cách dùng |
|---|---|
| SYN | Đồng bộ số thứ tự khi thiết lập kết nối. Segment SYN tiêu thụ một số thứ tự dù không mang byte dữ liệu ứng dụng. |
| ACK | Cho biết trường Acknowledgment Number có hiệu lực. Sau khi thiết lập kết nối, phần lớn segment thường bật ACK. |
| FIN | Báo bên gửi đã hoàn tất gửi dữ liệu theo chiều của mình; TCP có thể đóng hai chiều độc lập. FIN tiêu thụ một số thứ tự. |
| RST | Đặt lại kết nối khi segment hoặc trạng thái kết nối không thể được xử lý bình thường. |
| PSH | Gợi ý cho TCP phía nhận chuyển dữ liệu đến ứng dụng một cách kịp thời. PSH không tạo ranh giới thông điệp và không bảo đảm một lần `send` tương ứng một lần `recv`. |
| URG | Cho biết trường Urgent Pointer có ý nghĩa. Cơ chế dữ liệu khẩn ít được ứng dụng hiện đại sử dụng. |
| ECE | Tham gia báo hiệu ECN (Explicit Congestion Notification) theo trạng thái và quy tắc ECN của kết nối. |
| CWR | Báo bên gửi đã phản ứng với thông báo tắc nghẽn ECN bằng cách giảm cửa sổ tắc nghẽn. |
| NS | Bit ECN nonce trong thiết kế lịch sử; hiếm gặp trong lưu lượng TCP thông thường ngày nay. |

Một số tổ hợp cờ quen thuộc:

- `SYN`: yêu cầu bắt đầu kết nối TCP.
- `SYN, ACK`: xác nhận yêu cầu SYN và gửi thông tin đồng bộ của đầu bên kia.
- `ACK`: xác nhận dữ liệu hoặc trạng thái đã nhận.
- `FIN, ACK`: báo hoàn tất gửi dữ liệu theo một chiều và xác nhận thông tin đã nhận.
- `RST, ACK` hoặc `RST`: đặt lại kết nối trong tình huống lỗi hoặc không thể tiếp tục.

Không nên diễn giải một cờ riêng lẻ mà bỏ qua trạng thái kết nối, sequence number và các segment trước đó. Ví dụ, `SYN` bình thường xuất hiện khi mở kết nối; `RST` có thể là phản hồi cho một cổng không có dịch vụ lắng nghe hoặc cho trạng thái TCP không hợp lệ.

## 5. Ý nghĩa các trường quan trọng khác

### Source Port và Destination Port

Hai trường cổng có độ dài 16 bit, cho phép biểu diễn giá trị từ 0 đến 65535. Chúng giúp hệ điều hành ghép segment với đúng socket. Kết hợp địa chỉ IP ở header IP, giao thức TCP và hai cặp địa chỉ/cổng nguồn–đích, hệ điều hành có thể phân biệt nhiều kết nối đồng thời.

### Sequence Number và Acknowledgment Number

TCP đánh số theo **byte trong luồng**, không đánh số theo từng segment. `Sequence Number` của segment có dữ liệu là số thứ tự byte đầu tiên trong payload. Trong segment SYN, trường này mang Initial Sequence Number (ISN); byte SYN tiêu thụ một vị trí trong không gian số thứ tự. FIN cũng tiêu thụ một vị trí.

Khi `ACK = 1`, `Acknowledgment Number` thường biểu thị byte tiếp theo mà bên nhận đang mong đợi. Chẳng hạn, nếu nhận liên tục các byte từ 1000 đến 1499, bên nhận có thể gửi `ACK = 1500`. Đây là ACK cộng dồn: nó xác nhận phần dữ liệu liên tục trước số 1500 đã được nhận ở tầng TCP.

Hai trường này quay vòng theo modulo \(2^{32}\). Vì thế, khi xem lưu lượng dài hoặc phân tích số thứ tự tương đối, cần hiểu cách công cụ hiển thị sequence number và tránh so sánh như các số nguyên không giới hạn.

### Window

Trường `Window` có độ dài 16 bit và quảng bá lượng dữ liệu mà bên nhận sẵn sàng tiếp nhận thêm. Nó phục vụ điều khiển luồng. Nếu hai đầu thương lượng tùy chọn Window Scale trong các segment SYN, giá trị cửa sổ được quảng bá trong các segment không phải SYN được dịch trái theo hệ số đã thương lượng:

\[
\text{Advertised Window} = \text{Window Field} \times 2^{\text{Scale Factor}}
\]

Trường Window thô trong header vẫn chỉ rộng 16 bit; tùy chọn Window Scale cho phép biểu diễn cửa sổ lớn hơn. Không áp dụng hệ số này cho trường Window trong segment SYN. Khi đọc Wireshark, cần phân biệt giá trị thô trong header với cửa sổ đã được giải mã sau khi tính Window Scale.

### Checksum

TCP checksum phát hiện lỗi trên TCP header và payload, đồng thời đưa một phần thông tin IP vào phép tính qua **pseudo-header**. Pseudo-header không phải là trường được chèn vào TCP segment; nó được dùng khi tính checksum để kiểm tra segment có gắn với địa chỉ nguồn, địa chỉ đích và giao thức đúng hay không.

Pseudo-header IPv4 gồm địa chỉ IPv4 nguồn và đích, một trường zero, số hiệu giao thức TCP và độ dài TCP. Với IPv6, pseudo-header dùng địa chỉ IPv6 nguồn và đích, độ dài tầng trên và Next Header tương ứng. Phép tính checksum dùng tổng bù một (*one's-complement sum*) trên các từ 16 bit; kết quả checksum được đặt vào trường Checksum của TCP header.

Checksum giúp phát hiện hỏng dữ liệu nhưng không sửa dữ liệu. Khi checksum không hợp lệ, segment thường bị loại bỏ; TCP có thể phát hiện thiếu dữ liệu qua ACK hoặc timeout và truyền lại theo cơ chế của nó.

### Urgent Pointer

Urgent Pointer chỉ có ý nghĩa khi cờ URG được bật. Nó xác định vị trí kết thúc vùng dữ liệu khẩn theo quy tắc TCP, tính tương đối từ Sequence Number. Nhiều ứng dụng hiện đại không dựa vào cơ chế urgent data; khi đọc capture, không nên suy ra rằng toàn bộ payload là dữ liệu khẩn chỉ vì thấy URG.

## 6. Options và Padding

Options mở rộng khả năng của TCP mà không thay đổi phần header cố định. Vì mỗi option có độ dài khác nhau, `Data Offset` cho biết tổng độ dài header sau khi đã tính cả Options và Padding.

Một option thường có cấu trúc `Kind`, `Length` và `Data`. Hai option đặc biệt không cần trường Length:

- **End of Option List (Kind 0):** đánh dấu kết thúc danh sách option.
- **No-Operation (Kind 1):** một byte đệm, thường dùng để căn chỉnh option tiếp theo.

Một số tùy chọn thường gặp:

| Tùy chọn | Mục đích | Khi thường xuất hiện |
|---|---|---|
| MSS (Maximum Segment Size) | Cho biết lượng dữ liệu TCP tối đa mà đầu gửi muốn nhận trong một segment, không tính TCP/IP header | Trong SYN |
| Window Scale | Thương lượng hệ số mở rộng trường Window để hỗ trợ receive window lớn hơn 65535 byte | Trong SYN và SYN-ACK khi hai bên thương lượng |
| SACK Permitted | Thương lượng khả năng dùng Selective Acknowledgment | Trong SYN và SYN-ACK |
| SACK | Báo các khối byte đã nhận ngoài phần liên tục, giúp bên gửi biết chính xác hơn dữ liệu nào còn thiếu | Trong ACK khi đã thương lượng SACK |
| Timestamp | Mang giá trị thời gian và echo timestamp, hỗ trợ đo RTT và một số chức năng bảo vệ số thứ tự | Trong các segment khi đã thương lượng |

Độ dài tổng của Options phải được đệm để header TCP kết thúc ở ranh giới 32 bit. Vì vậy, `Data Offset` luôn biểu diễn số từ 4 byte. Padding không phải payload ứng dụng và không làm tăng dữ liệu ứng dụng được gửi.

## 7. Ví dụ tính độ dài và đọc header

Giả sử một segment TCP có các giá trị sau trong bản phân tích:

```text
Source Port:       51514
Destination Port:  443
Sequence Number:   100000
Acknowledgment:    200001
Flags:             ACK, PSH
Window:            64240
Data Offset:       8
Checksum:          0x7A31
```

Từ `Data Offset = 8`, ta tính được:

```text
Độ dài TCP header = 8 × 4 = 32 byte
Header cố định    = 20 byte
Options + Padding = 32 - 20 = 12 byte
```

Nếu IP packet chứa 120 byte TCP segment, payload TCP là:

```text
TCP payload = 120 - 32 = 88 byte
```

Giá trị này giả định 120 byte là độ dài toàn bộ TCP segment, không phải độ dài toàn bộ IP packet hay Ethernet frame. Nếu con số ban đầu là IP packet length, cần trừ thêm độ dài IP header trước khi tính TCP payload.

## 8. Quan sát TCP header bằng công cụ phân tích gói tin

### Wireshark

Khi chọn một packet trong Wireshark, mở phần **Transmission Control Protocol** để xem các trường được giải mã. Những mục nên kiểm tra gồm:

- `Src Port` và `Dst Port`: xác định hai cổng của segment.
- `Sequence Number` và `Acknowledgment Number`: kiểm tra thứ tự byte và tiến độ xác nhận.
- `Header Length`: xem số byte header sau khi phân tích Data Offset.
- `Flags`: kiểm tra SYN, ACK, FIN, RST, PSH, URG, ECE và CWR.
- `Window`: đối chiếu giá trị thô và thông tin cửa sổ đã tính Window Scale.
- `Options`: xem MSS, SACK, Window Scale, Timestamp và các tùy chọn khác.
- `Checksum`: xem giá trị và trạng thái kiểm tra checksum nếu capture có đủ dữ liệu.

Một số bộ lọc hữu ích:

```text
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.window_size_value == 0
tcp.options.mss_val
tcp.len > 0
```

`tcp.len` trong Wireshark biểu diễn độ dài dữ liệu TCP được giải mã, không phải tổng độ dài TCP header. Bộ lọc hiển thị các packet khớp điều kiện; nó không thay thế việc xem luồng packet xung quanh để hiểu trạng thái kết nối.

### tcpdump

Trên Linux hoặc hệ thống có `tcpdump`, có thể thu header TCP để phân tích:

```bash
# Hiển thị chi tiết header TCP và các cờ
sudo tcpdump -ni eth0 -vv 'tcp port 443'

# Ghi lưu lượng TCP ra file để mở bằng Wireshark
sudo tcpdump -ni eth0 -s 0 -w tcp-capture.pcap 'tcp port 443'
```

Thay `eth0` bằng giao diện mạng thực tế. Bản capture cần được thu tại điểm phù hợp và có đủ byte để giải mã; nếu snap length quá ngắn, phần header hoặc payload có thể bị cắt.

### Lưu ý về checksum offload

Khi bắt gói ngay trên máy gửi, Wireshark hoặc tcpdump đôi khi hiển thị TCP checksum có vẻ sai. Một nguyên nhân phổ biến là checksum offload: hệ điều hành giao phần tính checksum cho card mạng sau thời điểm phần mềm capture quan sát packet. Vì vậy, packet trong capture cục bộ có thể chưa chứa checksum cuối cùng. Hãy cân nhắc vị trí bắt gói, trạng thái offload và một bản capture ở máy nhận hoặc điểm trung gian trước khi kết luận segment thực sự bị hỏng.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| TCP header luôn dài 20 byte | 20 byte là độ dài tối thiểu; Options làm header dài hơn, tối đa 60 byte. |
| Data Offset là số byte | Đây là số từ 32 bit; nhân giá trị với 4 để ra số byte. |
| Sequence Number đếm segment | TCP đánh số byte trong luồng; SYN và FIN cũng tiêu thụ một số thứ tự. |
| ACK xác nhận ứng dụng đã xử lý dữ liệu | ACK xác nhận tiến độ nhận ở tầng TCP, không chứng minh ứng dụng đã đọc hoặc lưu dữ liệu. |
| PSH đánh dấu ranh giới thông điệp | TCP vẫn là luồng byte; PSH không tạo ranh giới message. |
| Window là cửa sổ tắc nghẽn | Window trong header là cửa sổ nhận do bên kia quảng bá; `cwnd` là trạng thái điều khiển tắc nghẽn do bên gửi duy trì. |
| TCP checksum chỉ kiểm tra payload | Checksum bao gồm pseudo-header, TCP header và payload. |
| Options nằm ngoài độ dài header | Options và Padding nằm trong TCP header và được tính vào Data Offset. |

## 10. Tự kiểm tra

1. **Một segment có `Data Offset = 5`.** Header dài 20 byte và không có chỗ cho Options.
2. **Một segment có `Data Offset = 12`.** Header dài 48 byte; 28 byte sau phần cố định dành cho Options và Padding.
3. **Một SYN có Sequence Number là 5000.** Byte dữ liệu đầu tiên sau SYN, nếu có, bắt đầu ở số thứ tự 5001 vì SYN tiêu thụ một vị trí.
4. **Một ACK có Acknowledgment Number là 9001.** Bên gửi ACK đang mong đợi byte có số thứ tự 9001 tiếp theo; phần byte liên tục trước đó đã được xác nhận ở tầng TCP.
5. **Một packet có Window Field là 1000 và Window Scale đã thương lượng bằng 3.** Với segment không phải SYN, cửa sổ được diễn giải là `1000 × 2³ = 8000` byte.
6. **Wireshark đánh dấu checksum sai khi capture ở máy gửi.** Hãy kiểm tra checksum offload và vị trí bắt gói trước khi kết luận dữ liệu trên mạng bị hỏng.

Khi phân tích một TCP segment, hãy đọc `Data Offset` trước để xác định ranh giới header và payload. Sau đó kiểm tra cổng, sequence/acknowledgment number, flags, window, checksum và options. Cách đọc theo thứ tự này giúp hiểu đúng cấu trúc segment và tránh nhầm các trường điều khiển TCP với dữ liệu ứng dụng.
