# Đọc một đoạn TCP từ bản chụp lưu lượng

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định các trường chính trong header TCP và hiểu kích thước của từng trường.
- Đọc cổng nguồn, cổng đích, sequence number, acknowledgment number, flags và receive window.
- Tính độ dài header TCP, độ dài payload và nhận biết các TCP options phổ biến.
- Diễn giải một segment TCP trong ngữ cảnh của kết nối thay vì chỉ nhìn từng gói riêng lẻ.
- Dùng Wireshark để lọc, đọc và đối chiếu các segment khi chẩn đoán sự cố.

## 1. TCP segment gồm những phần nào?

TCP nhận dữ liệu từ ứng dụng, gắn header TCP rồi chuyển segment cho IP. Một segment gồm hai phần: **header TCP** và **payload TCP**. Header mang thông tin điều khiển để hai đầu xác định luồng, quản lý dữ liệu và điều chỉnh tốc độ truyền; payload là dữ liệu ứng dụng.

Header TCP cơ bản có độ dài 20 byte. Khi có options, header có thể dài hơn, tối đa 60 byte. Trường Data Offset cho biết độ dài header theo đơn vị 4 byte, giúp bên nhận xác định chính xác vị trí bắt đầu payload.

~~~mermaid
flowchart TD
    A[Ứng dụng tạo dữ liệu] --> B[TCP thêm header]
    B --> C[IP đóng gói segment TCP]
    C --> D[Liên kết truyền frame]
    D --> E[Máy nhận đọc IP rồi TCP]
    E --> F[Kiểm tra header và đưa byte vào luồng]
~~~

Khi đọc một bản chụp lưu lượng (packet capture), hãy bắt đầu từ gói ở tầng liên kết, xác định header IP, sau đó mới đọc TCP. Địa chỉ IP cho biết hai đầu giao tiếp; cổng TCP cho biết ứng dụng hoặc socket liên quan. Các trường còn lại giúp giải thích trạng thái truyền dữ liệu.

## 2. Bố cục header TCP

Header TCP có cấu trúc như sau. Mỗi hàng trong sơ đồ biểu diễn 32 bit (4 byte):

~~~text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |          Source Port          |       Destination Port        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                        Sequence Number                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Acknowledgment Number                      |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 | Data | Res |N| C | E | U | A | P | R | S | F |          Window         |
 |Offset|     |S| W | C | R | C | S | S | Y | I |                          |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |            Checksum           |         Urgent Pointer          |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Options (if present)                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Padding (if required)                       |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Application Data ...                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
~~~

Các trường chính:

| Trường | Kích thước | Cách đọc |
|---|---:|---|
| Source Port | 16 bit | Cổng của tiến trình gửi trong chiều segment đang xét. |
| Destination Port | 16 bit | Cổng đích mà segment hướng đến. |
| Sequence Number | 32 bit | Vị trí đầu tiên segment chiếm trong không gian số thứ tự; với segment dữ liệu thông thường, đây là số thứ tự của byte đầu payload. SYN/FIN cũng tiêu thụ số thứ tự. |
| Acknowledgment Number | 32 bit | Byte tiếp theo mà bên gửi segment đang chờ từ đầu kia, khi ACK được bật. |
| Data Offset | 4 bit | Độ dài header TCP tính theo số từ 32 bit. |
| Reserved và NS | 4 bit | Các bit dành riêng và bit NS; cách diễn giải phụ thuộc các phần mở rộng TCP được sử dụng. |
| Flags | 8 bit | Các cờ điều khiển như CWR, ECE, URG, ACK, PSH, RST, SYN và FIN. |
| Window | 16 bit | Receive window được quảng bá ở chiều gửi này. |
| Checksum | 16 bit | Kiểm tra lỗi cho pseudo-header IP, header TCP và payload TCP. |
| Urgent Pointer | 16 bit | Có ý nghĩa khi URG được bật; chỉ vị trí kết thúc vùng dữ liệu khẩn theo quy ước TCP. |
| Options và Padding | Thay đổi | Các tùy chọn thương lượng hoặc điều khiển bổ sung; padding căn header theo bội số 4 byte. |

Với segment dữ liệu thông thường không mang SYN, Sequence Number là số thứ tự của byte đầu tiên trong payload. Nếu SYN và payload cùng xuất hiện (chẳng hạn TCP Fast Open), SYN chiếm một số thứ tự nên byte payload đầu tiên bắt đầu ở `Seq + 1`.

Các trường số nhiều byte được truyền theo thứ tự byte mạng (big-endian): byte có trọng số cao xuất hiện trước. Vì vậy, hai byte `01 BB` biểu diễn giá trị thập phân 443, không phải 0xBB01.

## 3. Độ dài header và vị trí payload

Data Offset là trường 4 bit cho biết số từ 32 bit trong header TCP. Giá trị nhỏ nhất hợp lệ là 5, tương ứng 20 byte; giá trị lớn nhất là 15, tương ứng 60 byte.

`Độ dài header TCP = Data Offset × 4 byte`

Ví dụ:

| Data Offset | Độ dài header |
|---:|---:|
| 5 | 20 byte |
| 6 | 24 byte |
| 8 | 32 byte |
| 10 | 40 byte |
| 15 | 60 byte |

Phần còn lại sau header là payload TCP. Khi đọc gói IPv4 không có phân mảnh, có thể tính:

`TCP payload length = IPv4 Total Length − IPv4 Header Length − TCP Header Length`

Ví dụ, một gói IPv4 có Total Length 80 byte, IHL là 20 byte và Data Offset TCP là 5. Độ dài segment TCP là `80 − 20 = 60` byte; header TCP dài 20 byte; payload TCP dài `60 − 20 = 40` byte.

Với IPv6, cần trừ độ dài header IPv6 cơ bản và tất cả extension headers nằm trước TCP khỏi IPv6 Payload Length để xác định độ dài segment TCP. Nếu gói IP bị phân mảnh, chỉ fragment đầu tiên chứa phần đầu header TCP; các fragment sau không nhất thiết có đủ thông tin để giải mã cổng và các trường TCP.

## 4. Đọc các cờ TCP (flags)

Flags cho biết segment đang thực hiện hành động điều khiển nào. Một segment có thể bật nhiều cờ cùng lúc, ví dụ SYN-ACK hoặc PSH-ACK.

| Cờ | Ý nghĩa thường gặp | Dấu hiệu trong kết nối |
|---|---|---|
| SYN | Đồng bộ số thứ tự và mở kết nối | SYN đầu tiên thường bắt đầu bắt tay TCP; SYN-ACK là phản hồi của phía nhận. |
| ACK | Trường Acknowledgment Number có hiệu lực | Hầu hết segment sau khi bắt tay đều bật ACK. |
| FIN | Kết thúc chiều gửi của luồng byte | Đầu gửi không còn dữ liệu mới ở chiều đó; chiều ngược lại có thể tiếp tục. |
| RST | Đặt lại kết nối | Có thể xuất hiện khi cổng không có dịch vụ lắng nghe hoặc kết nối bị từ chối/hủy. |
| PSH | Yêu cầu chuyển dữ liệu đã nhận lên ứng dụng sớm theo ngữ nghĩa TCP | Có thể xuất hiện ở segment mang dữ liệu; không đánh dấu ranh giới thông điệp ứng dụng. |
| URG | Urgent Pointer có hiệu lực | Được dùng bởi cơ chế dữ liệu khẩn của TCP; hiếm gặp trong nhiều ứng dụng hiện đại. |
| ECE | ECN-Echo | Dùng trong thương lượng ECN và báo hiệu tắc nghẽn theo cơ chế ECN. |
| CWR | Congestion Window Reduced | Bên gửi báo đã phản ứng với tín hiệu tắc nghẽn ECN. |
| NS | ECN-nonce sum (bit mở rộng lịch sử) | Hiếm gặp; thường không cần diễn giải trong phân tích cơ bản. |

Một số cách đọc nhanh:

- `SYN = 1, ACK = 0`: thường là yêu cầu mở kết nối ban đầu.
- `SYN = 1, ACK = 1`: thường là phản hồi SYN-ACK.
- `ACK = 1` cùng `PSH = 1`: segment có dữ liệu và bật cờ PSH; điều này không có nghĩa payload chứa đúng một thông điệp ứng dụng.
- `FIN = 1, ACK = 1`: thường là một bước trong quá trình đóng kết nối có trật tự.
- `RST = 1`: kết nối bị đặt lại; cần kiểm tra chiều gửi, thời điểm và trạng thái socket để hiểu nguyên nhân.

Không nên suy luận toàn bộ trạng thái kết nối từ một cờ riêng lẻ. Hãy xem các segment trước và sau nó trong cùng TCP stream.

## 5. Window, Checksum và Urgent Pointer

### Window

Trường Window 16 bit quảng bá lượng dữ liệu mà bên gửi segment sẵn sàng nhận thêm, tính theo byte. Đây là cơ chế **flow control**: bên nhận thông báo dung lượng còn có thể tiếp nhận để bên kia điều chỉnh lượng dữ liệu đang gửi.

Giá trị Window trong header có thể được mở rộng bằng tùy chọn Window Scale đã thương lượng trong SYN. Sau khi thương lượng, với các segment không phải SYN, cửa sổ hiệu dụng được tính bằng:

`Receive Window hiệu dụng = Window trong header × 2^(Window Scale shift)`

Ví dụ, nếu Window là 16.384 và shift đã thương lượng là 7, cửa sổ hiệu dụng là 2.097.152 byte. Không áp dụng phép dịch này cho trường Window trong chính các segment SYN. Nếu không thương lượng Window Scale, trường Window chỉ biểu diễn giá trị 16 bit được quảng bá.

Window bằng 0 thường có nghĩa bên nhận tạm thời không còn chỗ trống để nhận thêm dữ liệu mới. TCP có cơ chế zero-window probe để kiểm tra khi nào cửa sổ mở lại; ứng dụng có thể vẫn hoạt động nhưng tốc độ truyền bị tạm dừng do flow control.

### Checksum

Checksum giúp phát hiện hỏng dữ liệu trong quá trình truyền. Nó được tính trên **pseudo-header IP**, header TCP và payload TCP. Pseudo-header chứa một số thông tin IP như địa chỉ nguồn, địa chỉ đích, giao thức/Next Header và độ dài segment TCP, giúp phát hiện trường hợp segment bị chuyển nhầm đến endpoint hoặc giao thức khác.

Checksum không phải cơ chế mã hóa hay xác thực bảo mật. Một checksum đúng không chứng minh dữ liệu đáng tin cậy về mặt ứng dụng; nó chỉ cho biết phép kiểm tra checksum không phát hiện lỗi trong phần được bảo vệ.

Khi bắt gói ngay trên máy gửi, Wireshark đôi khi đánh dấu TCP checksum là sai vì card mạng chưa tính checksum cuối cùng tại thời điểm hệ điều hành đưa gói cho công cụ capture. Đây có thể là ảnh hưởng của checksum offload. Hãy đối chiếu bản bắt ở máy nhận hoặc tắt offload trong môi trường kiểm thử trước khi kết luận gói thực sự bị lỗi.

### Urgent Pointer

Urgent Pointer chỉ có ý nghĩa khi cờ URG được bật. Nó được diễn giải tương đối với Sequence Number để xác định vị trí kết thúc vùng dữ liệu khẩn trong không gian số thứ tự. Cơ chế urgent data có ngữ nghĩa đặc biệt và ít được sử dụng trong nhiều giao thức ứng dụng hiện đại; không nên nhầm nó với một cơ chế ưu tiên mạng tổng quát.

## 6. TCP options thường gặp

Options mở rộng khả năng TCP mà không làm thay đổi cấu trúc của header cơ bản. Mỗi option có Kind, Length và dữ liệu riêng; các option được căn chỉnh bằng padding để toàn bộ header có độ dài là bội số 4 byte.

| Option | Kind | Vai trò |
|---|---:|---|
| End of Option List (EOL) | 0 | Đánh dấu kết thúc danh sách options. |
| No-Operation (NOP) | 1 | Một byte đệm để căn chỉnh option tiếp theo. |
| Maximum Segment Size (MSS) | 2 | Quảng bá kích thước payload TCP tối đa mà đầu gửi sẵn sàng nhận; thường xuất hiện trong SYN. |
| Window Scale | 3 | Thương lượng hệ số mở rộng receive window; trao đổi trong SYN. |
| SACK Permitted | 4 | Cho biết đầu gửi hỗ trợ Selective Acknowledgment; thương lượng trong SYN. |
| SACK | 5 | Báo các khối dữ liệu đã nhận ngoài vùng ACK tích lũy. |
| Timestamps | 8 | Mang TSval/TSecr, hỗ trợ đo RTT và cơ chế bảo vệ số thứ tự trong một số tình huống. |

Một SYN có thể mang MSS, Window Scale, SACK Permitted và Timestamps. Những option được thương lượng sẽ ảnh hưởng cách hai đầu xử lý dữ liệu trong suốt kết nối. Khi đọc capture, hãy xem phần TCP Options thay vì chỉ nhìn các trường 20 byte đầu tiên.

Nếu Data Offset lớn hơn 5, phần chênh lệch so với 20 byte là vùng chứa options và padding. Ví dụ, Data Offset bằng 8 cho biết header dài 32 byte, nên có tối đa 12 byte dành cho options và padding.

## 7. Ví dụ giải mã một TCP segment

Giả sử phần TCP header trong một bản chụp được biểu diễn bằng các byte hex sau. Đây là dữ liệu minh họa để luyện đọc trường; giá trị checksum được đặt làm ví dụ và không dùng để kết luận checksum hợp lệ.

~~~text
CF 16 01 BB  00 00 03 E9  00 00 07 D1
50 18 40 00  12 34 00 00
~~~

Đọc theo thứ tự từ trái sang phải:

| Byte | Trường | Giá trị giải mã |
|---|---|---|
| `CF 16` | Source Port | `0xCF16` = 53014 |
| `01 BB` | Destination Port | `0x01BB` = 443 |
| `00 00 03 E9` | Sequence Number | `0x000003E9` = 1001 |
| `00 00 07 D1` | Acknowledgment Number | `0x000007D1` = 2001 |
| `50` | Data Offset và bit điều khiển đầu | Data Offset = 5, header dài 20 byte; các bit Reserved/NS trong ví dụ bằng 0 |
| `18` | Flags | `0x18` = ACK (`0x10`) + PSH (`0x08`) |
| `40 00` | Window | `0x4000` = 16.384 byte trước khi áp dụng Window Scale nếu đã thương lượng |
| `12 34` | Checksum | Giá trị minh họa `0x1234` |
| `00 00` | Urgent Pointer | 0; không có ý nghĩa đặc biệt khi URG không bật |

Từ các trường trên có thể mô tả segment như sau:

- Segment đi từ cổng 53014 đến cổng 443, thường là phía máy khách gửi đến dịch vụ HTTPS qua TCP.
- Sequence Number 1001 cho biết byte dữ liệu đầu tiên trong segment có số thứ tự 1001.
- Acknowledgment Number 2001 cho biết bên gửi đang chờ byte 2001 từ chiều ngược lại.
- ACK và PSH được bật; segment đang xác nhận dữ liệu chiều ngược và có thể mang payload.
- Data Offset bằng 5 nên không có TCP options trong header minh họa này.
- Window quảng bá là 16.384 byte trước khi xét Window Scale đã thương lượng.

Giả sử header IP cho biết segment TCP dài 60 byte. Vì header TCP dài 20 byte, payload TCP là 40 byte. Nếu phía nhận nhận đủ 40 byte này và mọi byte trước đó đã liên tục, ACK gửi ngược lại sẽ là `1001 + 40 = 1041`.

Khi đọc một capture thật, cần đối chiếu các giá trị với địa chỉ IP, hướng gói, TCP stream và những segment liền kề. Một segment riêng lẻ không đủ để kết luận ứng dụng đã trao đổi thành công.

## 8. Quy trình đọc một segment trong Wireshark

Trong Wireshark, chọn một packet rồi mở cây giao thức **Transmission Control Protocol**. Có thể đọc theo thứ tự sau:

1. **Xác định endpoint:** đọc IP nguồn/đích ở header IP và cổng nguồn/đích ở header TCP. Ghi lại chiều gói đang xem.
2. **Kiểm tra flags:** xác định đây là SYN, SYN-ACK, ACK mang dữ liệu, FIN hay RST.
3. **Đọc sequence và acknowledgment:** bật Relative Sequence Numbers nếu muốn theo dõi số tương đối; đối chiếu ACK với chiều truyền ngược.
4. **Kiểm tra header length:** xem Header Length/Data Offset để biết payload bắt đầu ở đâu và có options hay không.
5. **Đọc Window:** xem receive window và Window Scale đã thương lượng để đánh giá flow control.
6. **Đọc Checksum:** kiểm tra trạng thái checksum, đồng thời cân nhắc checksum offload nếu đang capture trên máy gửi.
7. **Xem payload:** kiểm tra TCP segment Len và giao thức ứng dụng được Wireshark nhận diện. Nếu dữ liệu được mã hóa TLS, nội dung ứng dụng có thể không đọc được nếu không có khóa giải mã.
8. **Đối chiếu toàn stream:** dùng Follow TCP Stream hoặc lọc theo `tcp.stream` để xem handshake, dữ liệu, ACK và quá trình đóng kết nối.

Các display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.port == 443` | Hiển thị TCP có cổng nguồn hoặc đích 443. |
| `tcp.flags.syn == 1` | Tìm các segment có SYN. |
| `tcp.flags.reset == 1` | Tìm các segment có RST. |
| `tcp.len > 0` | Chỉ hiển thị segment có payload TCP. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK được Wireshark nhận diện. |
| `tcp.window_size_value == 0` | Tìm segment quảng bá receive window bằng 0. |

Tên và cách hiển thị một số trường có thể khác đôi chút giữa các phiên bản Wireshark. Bộ lọc là display filter, không phải capture filter; chúng lọc các packet đã có trong bản chụp.

## 9. Những điều cần cẩn trọng khi đọc capture

- **Một packet không phải lúc nào cũng tương ứng một lần gửi của ứng dụng.** TCP có thể gộp dữ liệu hoặc chia luồng byte thành nhiều segment; ranh giới lời gọi `send()` không được bảo toàn.
- **PSH không phải dấu kết thúc thông điệp.** Ứng dụng phải tự xác định ranh giới thông điệp bằng framing, độ dài hoặc quy tắc giao thức.
- **Sequence Number có thể là số tương đối.** Wireshark thường hiển thị số tương đối để dễ đọc; không nên nhầm chúng với giá trị ISN trên dây.
- **Checksum sai trên máy gửi có thể do offload.** Kiểm tra capture ở đầu nhận hoặc cấu hình NIC trước khi kết luận dữ liệu hỏng.
- **Gói bị phân mảnh IP có thể thiếu header TCP ở các fragment sau.** Chỉ fragment đầu tiên bắt đầu bằng header TCP; hãy kiểm tra việc tái lắp IP trước khi phân tích TCP.
- **Một nhãn retransmission là dấu hiệu phân tích, không phải bằng chứng tuyệt đối.** Mất packet trong chính quá trình capture hoặc bắt gói ở một điểm không phù hợp có thể làm Wireshark suy luận nhầm.
- **Payload mã hóa không thể đọc như văn bản thông thường.** Khi dùng TLS, header TCP vẫn quan sát được nhưng nội dung ứng dụng đã được mã hóa.

## Ghi nhớ

Đọc một TCP segment bằng cách xác định endpoint, sau đó phân tích các trường trong header theo thứ tự. Data Offset cho biết vị trí payload; flags mô tả trạng thái điều khiển; Sequence Number và Acknowledgment Number theo dõi byte của hai chiều; Window thể hiện khả năng tiếp nhận; Checksum kiểm tra lỗi; Options bổ sung MSS, Window Scale, SACK và timestamps. Luôn đối chiếu segment với toàn bộ TCP stream, chiều truyền và ngữ cảnh IP để tránh kết luận sai từ một packet riêng lẻ.
