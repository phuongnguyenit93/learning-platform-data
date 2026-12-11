# Vùng Options và Padding

TCP có một phần header cố định dài tối thiểu 20 byte và một vùng mở rộng có độ dài thay đổi gọi là **Options**. Vùng này cho phép hai đầu kết nối trao đổi các khả năng như kích thước segment tối đa (MSS), mở rộng cửa sổ nhận (Window Scale), xác nhận chọn lọc (SACK) và timestamp. Vì các option có độ dài khác nhau, TCP còn cần **Padding** để header luôn có kích thước là bội số của 4 byte.

Options và Padding ảnh hưởng đến cách đọc TCP header, kích thước dữ liệu tối đa trong một packet, khả năng tương thích với thiết bị trung gian và việc chẩn đoán kết nối. Ví dụ, một kết nối có thể bắt tay thành công nhưng hiệu năng kém nếu option quan trọng bị loại bỏ; hoặc một packet capture có thể hiển thị TCP header dài 40 byte thay vì 20 byte vì có nhiều option.

Sau bài học, bạn có thể:

- Xác định vị trí và giới hạn kích thước của vùng TCP Options.
- Giải thích trường Data Offset và vai trò của Padding.
- Đọc cấu trúc Kind-Length-Value của các option phổ biến.
- Hiểu MSS, Window Scale, SACK và Timestamp được dùng trong kết nối TCP như thế nào.
- Phân tích TCP Options trong Wireshark hoặc `tcpdump` và nhận biết dấu hiệu bất thường.

## 1. Vị trí của Options trong TCP header

### 1.1. Header cố định và vùng mở rộng

TCP header có phần cố định 20 byte. Nếu có Options, vùng này nằm ngay sau phần cố định và trước dữ liệu ứng dụng. Padding, nếu cần, cũng nằm trong header và được tính vào độ dài header.

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-------------------------------+-------------------------------+
 |          Source Port           |       Destination Port        |
 +-------------------------------+-------------------------------+
 |                        Sequence Number                         |
 +---------------------------------------------------------------+
 |                    Acknowledgment Number                       |
 +----+------+-------------------+-------------------------------+
 |Data|Reserved|      Flags       |          Window Size           |
 |Offset|      |                  |                               |
 +-------------------------------+-------------------------------+
 |           Checksum            |         Urgent Pointer         |
 +-------------------------------+-------------------------------+
 |                  Options (0-40 bytes)                           |
 +---------------------------------------------------------------+
 |                  Padding (if required)                          |
 +---------------------------------------------------------------+
 |                         Application Data                        |
 +---------------------------------------------------------------+
```

Sơ đồ tập trung vào vị trí tương đối của Options. Trong header thật, Data Offset, các bit Reserved/NS và các cờ TCP được đóng gói trong những bit của cùng các byte theo định dạng TCP.

### 1.2. Data Offset cho biết độ dài header

Trường **Data Offset** (còn gọi là Header Length) dài 4 bit và biểu diễn tổng độ dài TCP header theo đơn vị 32 bit, tức mỗi đơn vị bằng 4 byte. Trường này tính cả phần header cố định, Options và Padding.

- Giá trị nhỏ nhất là `5`: `5 × 4 = 20 byte`, không có Options.
- Giá trị lớn nhất là `15`: `15 × 4 = 60 byte`.
- Do đó, vùng Options cộng Padding có thể chiếm tối đa 40 byte.

Ví dụ, nếu Data Offset bằng `10`, độ dài TCP header là `10 × 4 = 40 byte`. Phần vượt quá 20 byte cố định gồm Options và Padding.

Data Offset không cho biết riêng độ dài Options. Khi đọc packet, cần phân tích các option và điểm kết thúc option để phân biệt byte option thực sự với byte padding.

### 1.3. Vì sao phải căn chỉnh theo 4 byte?

TCP header được biểu diễn theo các đơn vị 32 bit. Vì thế tổng độ dài header phải chia hết cho 4. Tuy nhiên, từng option có thể dài 2, 3, 4, 10 byte hoặc độ dài biến đổi. Padding giúp bù phần thiếu để tổng độ dài đạt bội số 4.

Ví dụ, nếu các option chiếm 19 byte thì cần thêm 1 byte để vùng mở rộng dài 20 byte. Header tổng cộng là `20 + 20 = 40 byte`, tương ứng Data Offset bằng `10`.

Padding không mang dữ liệu ứng dụng và không làm thay đổi ý nghĩa của các option. Tuy vậy, các byte này vẫn nằm trong TCP header và được tính vào TCP checksum.

## 2. Cấu trúc của một TCP option

### 2.1. Định dạng Kind-Length-Value

Phần lớn TCP option dùng cấu trúc tổng quát:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Kind | 1 byte | Mã nhận diện loại option. |
| Length | 1 byte | Tổng độ dài option, gồm Kind, Length và phần Value. |
| Value | Thay đổi | Dữ liệu của option, nếu có. |

Hai option đặc biệt chỉ dài 1 byte và không có trường Length:

- **EOL (End of Option List), Kind 0:** đánh dấu kết thúc danh sách option. Các byte còn lại trong vùng mở rộng là padding.
- **NOP (No-Operation), Kind 1:** không mang giá trị; thường được dùng để căn chỉnh vị trí option tiếp theo.

Với option có trường Length, độ dài phải bao gồm cả hai byte Kind và Length. Ví dụ, option MSS có Kind `2`, Length `4` và Value dài 2 byte. Một parser không được coi con số Length là số byte Value.

### 2.2. Ví dụ cách đọc option MSS

Giả sử hai byte đầu của option là:

```text
02 04 05 B4
```

Đọc lần lượt:

1. `02`: Kind 2, tức MSS.
2. `04`: tổng độ dài option là 4 byte.
3. `05 B4`: giá trị 16 bit ở dạng big-endian.

`0x05B4` bằng `1460` ở hệ thập phân. Đầu gửi đang quảng bá MSS 1460 byte cho kết nối TCP tương ứng.

### 2.3. Giới hạn kích thước

Vùng Options có tối đa 40 byte vì Data Offset chỉ có thể biểu diễn header tối đa 60 byte. Khi một SYN cần mang nhiều option, các option phải cùng chia sẻ giới hạn này. Một số option có độ dài cố định, một số có độ dài thay đổi, chẳng hạn SACK có thể mang nhiều block xác nhận.

Không phải mọi option đều xuất hiện trong mọi packet. Nhiều option được gửi trong SYN để trao đổi khả năng; một số option sau đó xuất hiện trong ACK hoặc các segment khác khi hai đầu đã thống nhất cách sử dụng.

## 3. Các TCP option thường gặp

### 3.1. MSS — Maximum Segment Size

MSS có Kind `2`, Length `4`, Value dài 2 byte. Nó quảng bá lượng dữ liệu TCP tối đa mà bên nhận sẵn sàng nhận trong một segment, không bao gồm IP header và TCP header.

MSS thường được gửi trong SYN. Mỗi đầu TCP có thể quảng bá MSS riêng, vì vậy giá trị hai chiều không nhất thiết giống nhau. Sender sử dụng MSS mà peer quảng bá cùng với PMTU và kích thước header thực tế để chọn lượng dữ liệu trong segment.

Ví dụ, với MTU 1500 và header IPv4/TCP cơ bản, MSS phổ biến là 1460 byte. Nếu kết nối đi qua tunnel làm MTU hiệu dụng giảm xuống 1400, MSS an toàn cho IPv4 với header cơ bản sẽ xấp xỉ 1360 byte. Cần phân biệt MSS được quảng bá với kích thước segment thực tế: sender vẫn phải xét PMTU và các header đang dùng.

### 3.2. Window Scale — mở rộng cửa sổ nhận

Window Scale có Kind `3`, Length `3`, Value dài 1 byte. Nó cho phép TCP biểu diễn receive window lớn hơn giới hạn 16 bit của trường Window trong header cơ bản.

Trường Window cơ bản có 16 bit, nên giá trị tối đa trực tiếp là 65.535 byte. Trên đường truyền có băng thông cao và RTT lớn, cửa sổ này có thể quá nhỏ để giữ đủ dữ liệu đang bay trên đường truyền. Window Scale cung cấp một hệ số dịch bit để diễn giải trường Window thành cửa sổ lớn hơn.

Các điểm cần nhớ:

- Window Scale được trao đổi trong SYN; mỗi hướng có hệ số shift riêng do đầu nhận quảng bá.
- Hệ số shift hợp lệ được giới hạn theo đặc tả TCP Window Scale; giá trị thường gặp nằm trong khoảng 0 đến 14.
- Sau khi thương lượng thành công, trường Window trong các segment tiếp theo được diễn giải cùng hệ số tương ứng.
- Nếu option không được thương lượng trong bắt tay, hai đầu không thể tự ý áp dụng Window Scale cho kết nối đó.

Giá trị cửa sổ được diễn giải theo công thức `receive window = Window field × 2^shift`. Ví dụ, nếu trường Window là 30.000 và shift count là 7 thì cửa sổ được quảng bá là `30.000 × 128 = 3.840.000 byte`.

Window Scale mở rộng khả năng quảng bá cửa sổ nhận. Nó không tự tăng tốc độ kết nối nếu ứng dụng, congestion window, RTT, mất gói hoặc tài nguyên máy vẫn là nút thắt.

### 3.3. SACK Permitted và SACK

**Selective Acknowledgment (SACK)** giúp bên nhận báo chính xác những vùng sequence number đã nhận được, ngay cả khi có một đoạn dữ liệu bị thiếu ở giữa. Nhờ đó, sender có thể truyền lại những phần còn thiếu thay vì phải suy luận rằng mọi dữ liệu sau điểm mất đều chưa đến.

Hai option liên quan:

- **SACK Permitted**, Kind `4`, Length `2`: được gửi trong SYN để cho biết đầu gửi hỗ trợ SACK.
- **SACK**, Kind `5`, độ dài biến đổi: xuất hiện trong ACK sau khi SACK đã được cho phép; mang một hoặc nhiều block sequence đã nhận.

Mỗi SACK block chiếm 8 byte để biểu diễn hai biên sequence number; độ dài option là `2 + 8 × số_block`. Không gian Options tối đa 40 byte nên số block có thể mang trong một ACK bị giới hạn, đặc biệt khi packet còn cần các option khác.

Ví dụ, receiver nhận được các byte thuộc vùng sequence 1000–1999 và 3000–3999 nhưng thiếu vùng 2000–2999. ACK tích lũy có thể vẫn chỉ xác nhận đến byte 1999, trong khi SACK báo thêm block 3000–3999 đã đến. Sender có thể tập trung retransmission vào vùng còn thiếu.

SACK giúp phục hồi hiệu quả hơn khi có nhiều segment bị mất hoặc khi dữ liệu đến không liên tục. SACK không thay thế ACK tích lũy và không có nghĩa receiver đã nhận mọi byte trước block SACK cao nhất.

### 3.4. Timestamp

TCP Timestamp có Kind `8`, Length `10`, gồm hai trường 32 bit:

- **TSval:** giá trị timestamp do bên gửi đưa vào segment.
- **TSecr:** timestamp mà bên gửi phản hồi lại từ segment đã nhận trước đó.

Timestamp có hai công dụng quan trọng:

1. Hỗ trợ đo RTT bằng cách đối chiếu timestamp gửi và phản hồi.
2. Hỗ trợ PAWS (Protection Against Wrapped Sequences), giúp nhận biết segment cũ khi sequence number có thể quay vòng trong kết nối tốc độ cao hoặc kéo dài.

Timestamp thường được trao đổi trong SYN và có thể xuất hiện trong các segment tiếp theo khi hai đầu đã sử dụng tính năng này. Giá trị timestamp không nhất thiết là đồng hồ thời gian thực hoặc thời gian Unix; nó thường dựa trên bộ đếm tăng theo thời gian của TCP stack.

### 3.5. Một số option khác

| Option | Kind | Mục đích khái quát |
|---|---:|---|
| End of Option List | 0 | Đánh dấu kết thúc danh sách option. |
| No-Operation | 1 | Căn chỉnh option tiếp theo hoặc tạo khoảng đệm. |
| MSS | 2 | Quảng bá kích thước dữ liệu TCP tối đa được nhận trong một segment. |
| Window Scale | 3 | Mở rộng cách biểu diễn receive window. |
| SACK Permitted | 4 | Thương lượng khả năng dùng SACK. |
| SACK | 5 | Báo các block dữ liệu đã nhận chọn lọc. |
| Timestamp | 8 | Mang TSval/TSecr để hỗ trợ RTT và PAWS. |
| TCP Fast Open | 34 | Hỗ trợ dữ liệu sớm trong quá trình mở kết nối khi được triển khai và cho phép. |

TCP Fast Open là tính năng tùy chọn có các cân nhắc về cookie, triển khai và bảo mật. Không phải hệ điều hành hoặc dịch vụ nào cũng bật. Bảng chỉ nêu mục đích tổng quát; khi giải mã packet cần dùng Kind, Length và định dạng Value đúng theo đặc tả của từng option.

## 4. Options và quá trình thiết lập kết nối TCP

### 4.1. SYN mang các khả năng

Trong quá trình three-way handshake, SYN và SYN-ACK thường mang những option dùng để thống nhất khả năng của kết nối. Một SYN có thể quảng bá MSS, Window Scale, SACK Permitted và Timestamp.

Không phải tất cả option đều là một cuộc thương lượng hai chiều giống nhau. Ví dụ, mỗi đầu quảng bá MSS mà nó có thể nhận; Window Scale quảng bá hệ số của cửa sổ nhận theo hướng tương ứng; SACK Permitted cho biết khả năng hỗ trợ; Timestamp được bật khi hai đầu trao đổi và sử dụng option đó.

Nếu một option không xuất hiện trong SYN/SYN-ACK, ứng dụng không nên mặc định rằng tính năng đó đã được bật cho kết nối. Một thiết bị trung gian có thể lọc hoặc thay đổi option, do đó packet capture tại hai phía có thể cho thấy các option khác nhau.

### 4.2. Options sau handshake

Sau khi kết nối được thiết lập, một số option tiếp tục xuất hiện:

- Timestamp có thể được mang trong các segment để đo RTT và hỗ trợ PAWS.
- SACK có thể xuất hiện trong ACK khi SACK đã được thương lượng và receiver cần báo các block đã nhận.
- MSS và Window Scale là thông tin được trao đổi trong SYN; không được lặp lại như option điều khiển thông thường trên mọi segment.
- NOP và EOL phục vụ cấu trúc, căn chỉnh và kết thúc danh sách option.

Options không làm thay đổi bản chất TCP là giao thức truyền luồng byte có kết nối. Chúng bổ sung thông tin để TCP sử dụng mạng hiệu quả và đáng tin cậy hơn.

## 5. Padding và căn chỉnh

### 5.1. NOP dùng để căn chỉnh

NOP là option một byte. Nó thường được đặt giữa các option để đưa option tiếp theo đến vị trí mong muốn hoặc để tổng chiều dài vùng option đạt bội số 4 byte.

Ví dụ, một vùng Options có thể gồm MSS dài 4 byte, SACK Permitted dài 2 byte, NOP dài 1 byte, Window Scale dài 3 byte và Timestamp dài 10 byte. Tổng cộng là 20 byte, đã chia hết cho 4 nên không cần thêm padding.

NOP là một TCP option có Kind 1, nhưng không mang Value và không có trường Length. Không nên nhầm NOP với một byte dữ liệu ứng dụng.

### 5.2. EOL kết thúc danh sách option

EOL có Kind 0 và dài 1 byte. Khi parser gặp EOL, danh sách option kết thúc; các byte còn lại trong vùng Options là padding, thường được đặt bằng 0. EOL không phải ký hiệu “option rỗng” có thể đặt tùy ý giữa hai option rồi tiếp tục parse option phía sau.

Ví dụ, nếu các option có tổng độ dài 19 byte, thêm một byte EOL sẽ làm vùng mở rộng dài 20 byte. Nếu có 18 byte option, có thể thêm EOL và một byte padding để đạt 20 byte. Cách cụ thể phụ thuộc danh sách option và vị trí kết thúc; Data Offset vẫn phải biểu diễn tổng header theo bội số 4 byte.

### 5.3. Ví dụ một vùng option được mã hóa

Đoạn byte sau minh họa một tập option có tổng chiều dài 20 byte:

```text
02 04 05 B4   04 02   01   03 03 07   08 0A 00 00 03 E8 00 00 00 00
|--------|   |----|   |   |--------|   |--------------------------|
    MSS       SACK    NOP  Window Scale          Timestamp
             Permitted
```

Giải mã:

| Byte | Ý nghĩa |
|---|---|
| `02 04 05 B4` | MSS, Kind 2, Length 4, giá trị 1460. |
| `04 02` | SACK Permitted, Kind 4, Length 2. |
| `01` | NOP, một byte căn chỉnh. |
| `03 03 07` | Window Scale, Kind 3, Length 3, shift count 7. |
| `08 0A 00 00 03 E8 00 00 00 00` | Timestamp, Kind 8, Length 10, TSval 1000 và TSecr 0. |

Tổng độ dài vùng Options là 20 byte. TCP header gồm 20 byte cố định cộng 20 byte Options, tổng 40 byte. Data Offset vì thế bằng `40 / 4 = 10`. Ví dụ này minh họa cách đếm; thứ tự option thực tế có thể khác tùy TCP stack.

## 6. Tác động của Options đến kích thước packet và hiệu năng

### 6.1. Header dài hơn làm payload mỗi packet nhỏ đi

MTU giới hạn tổng kích thước IP packet. Khi TCP header có Options, phần dành cho dữ liệu TCP giảm tương ứng nếu vẫn giữ nguyên MTU.

Ví dụ với IPv4 MTU 1500:

- Header IPv4 cơ bản: 20 byte.
- TCP header cơ bản: 20 byte.
- TCP Options: 12 byte.
- Dữ liệu TCP tối đa theo phép trừ đơn giản: `1500 - 20 - 20 - 12 = 1448 byte`.

Trong thực tế, TCP stack phải xét MSS đã thương lượng, PMTU và header có mặt trong từng segment. MSS thường được tính từ header IP/TCP cơ bản, còn các option xuất hiện trong segment làm giảm chỗ còn lại trong packet nếu tổng kích thước không được vượt MTU.

Timestamp thường làm TCP header dài thêm 12 byte trong cách bố trí phổ biến có NOP để căn chỉnh. Vì vậy, không nên giả định một segment luôn mang đúng MSS byte dữ liệu chỉ vì MSS đã được quảng bá.

### 6.2. Giới hạn 40 byte và lựa chọn tính năng

SYN chỉ có tối đa 40 byte cho Options và Padding. Khi nhiều tính năng cùng được bật, chúng phải chia sẻ không gian này. Một option có độ dài biến đổi như SACK có thể cần nhiều byte hơn khi báo nhiều block; nếu không đủ chỗ, số block có thể bị giới hạn.

Việc chọn option là cân bằng giữa khả năng TCP và overhead. Các option như Window Scale, SACK và Timestamp thường mang lại lợi ích đáng kể cho kết nối hiện đại, nhưng mỗi option chiếm không gian header và cần được hỗ trợ đúng ở hai đầu.

### 6.3. Tác động của middlebox

Firewall, NAT, load balancer hoặc thiết bị kiểm tra gói tin có thể phân tích TCP Options. Một số thiết bị cũ có thể xử lý sai option lạ, loại bỏ option, thay đổi MSS hoặc làm mất các trường cần thiết. Khi đó, hai endpoint có thể không nhìn thấy cùng một tập option.

Nếu một tính năng không hoạt động như mong đợi, cần kiểm tra capture gần client và server để xác định option bị mất ở đâu. Không nên kết luận TCP stack không hỗ trợ chỉ từ một capture duy nhất.

## 7. Phân tích Options và Padding bằng công cụ

### 7.1. Wireshark

Trong Wireshark, chọn một packet TCP rồi mở phần **Transmission Control Protocol**. Mở mục **Options** để xem tên option, Kind, Length và Value đã được giải mã.

Các trường hữu ích khi phân tích:

- Header Length: tổng chiều dài TCP header, gồm Options và Padding.
- Maximum Segment Size: MSS được quảng bá trong SYN.
- Window Scale: hệ số shift được quảng bá.
- SACK Permitted và SACK blocks: khả năng và các block xác nhận chọn lọc.
- Timestamps: TSval và TSecr.
- Malformed hoặc invalid option: dấu hiệu cấu trúc option không hợp lệ theo parser.

Một số display filter hữu ích:

```text
tcp.hdr_len > 20
tcp.options.mss_val
tcp.options.wscale.shift
tcp.options.sack_perm
tcp.options.timestamp.tsval
```

Tên trường filter có thể thay đổi theo phiên bản Wireshark. Có thể dùng thanh tìm kiếm filter và tính năng autocomplete để xác nhận trường hiện có.

### 7.2. tcpdump

Trên Linux, `tcpdump` với chế độ verbose có thể hiển thị một số TCP option trong SYN và các packet liên quan:

```bash
sudo tcpdump -ni eth0 -vvv 'tcp port 443'
```

Đầu ra thường có thể cho biết MSS, SACK permitted, timestamp và window scale khi những option đó xuất hiện. Để phân tích sâu hơn, lưu capture thành tệp rồi mở bằng Wireshark:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-options.pcap 'tcp port 443'
```

Capture chỉ nên thực hiện trên hệ thống và lưu lượng bạn có quyền kiểm tra. Tệp có thể chứa địa chỉ IP, metadata kết nối và dữ liệu ứng dụng không mã hóa.

### 7.3. Checklist chẩn đoán

Khi cần xác minh một kết nối TCP có sử dụng option mong đợi hay không:

1. Bắt đầu capture trước khi kết nối được thiết lập để không bỏ lỡ SYN và SYN-ACK.
2. Kiểm tra Data Offset để biết tổng độ dài header.
3. Đọc từng option theo Kind và Length; xác định EOL/NOP và padding.
4. So sánh MSS, Window Scale, SACK Permitted và Timestamp giữa hai hướng.
5. Kiểm tra option có còn xuất hiện sau khi đi qua firewall, NAT hoặc load balancer hay không.
6. Liên hệ với hiện tượng thực tế: cửa sổ nhỏ, retransmission, RTT hoặc thông lượng thấp.
7. Đối chiếu packet capture với cấu hình hệ điều hành và thống kê socket.

Một header dài hơn 20 byte là dấu hiệu có vùng mở rộng, nhưng chưa đủ để kết luận option nào đang được sử dụng. Cần giải mã nội dung vùng Options.

## 8. Các lỗi và nhầm lẫn thường gặp

| Nhầm lẫn hoặc triệu chứng | Giải thích |
|---|---|
| Data Offset bằng 5 nghĩa là có 5 option | Sai. Data Offset đếm số từ 32 bit của toàn bộ TCP header; giá trị 5 nghĩa là 20 byte và không có vùng Options. |
| MSS là kích thước toàn bộ packet IP | MSS chỉ tính dữ liệu TCP, không gồm IP header và TCP header. |
| Padding là dữ liệu ứng dụng | Padding nằm trong TCP header, dùng để căn chỉnh và được tính trong checksum. |
| NOP và EOL giống nhau | NOP là option một byte không làm kết thúc danh sách; EOL đánh dấu kết thúc danh sách option. |
| Mọi TCP packet đều có đủ MSS, SACK, Window Scale và Timestamp | Không. Việc xuất hiện phụ thuộc loại packet, thương lượng trong SYN và hỗ trợ của hai đầu. |
| SACK xác nhận tất cả dữ liệu trước block cao nhất | SACK chỉ báo các block đã nhận; ACK tích lũy vẫn biểu diễn byte tiếp theo đang chờ theo thứ tự. |
| Header có Options thì MSS quảng bá tự động thay đổi | MSS được quảng bá trong SYN; sender vẫn cần tính header thực tế và PMTU khi tạo từng segment. |
| Wireshark không hiển thị option nghĩa là TCP stack không hỗ trợ | Option có thể không được thương lượng, bị thiết bị trung gian loại bỏ hoặc packet capture bắt đầu sau handshake. |

## 9. Tự kiểm tra

**Tình huống 1:** Một packet có Data Offset bằng 8. Tổng độ dài TCP header là bao nhiêu byte? Vùng Options và Padding chiếm bao nhiêu byte?

**Gợi ý:** Header dài `8 × 4 = 32 byte`. Phần cố định là 20 byte, nên Options cộng Padding dài 12 byte.

**Tình huống 2:** Một SYN quảng bá MSS 1460, SACK Permitted và Window Scale. Điều đó cho biết điều gì?

**Gợi ý:** Peer quảng bá khả năng nhận segment với MSS 1460 byte, hỗ trợ SACK và đề xuất hệ số Window Scale. Các option phải được đọc theo từng hướng và được sử dụng theo quy tắc thương lượng tương ứng.

**Tình huống 3:** Một TCP header có 19 byte option. Vì sao Data Offset vẫn phải biểu diễn header có độ dài chia hết cho 4?

**Gợi ý:** TCP cần thêm Padding để tổng header (20 byte cố định cộng Options và Padding) là bội số 4. Có thể dùng EOL để kết thúc danh sách và các byte padding theo định dạng quy định.

**Tình huống 4:** Wireshark cho thấy SYN từ client có Timestamp và SACK Permitted, nhưng SYN-ACK không có những option này. Bạn nên kết luận gì?

**Gợi ý:** Chưa thể kết luận chỉ từ một packet. Cần kiểm tra capture ở cả hai phía, cấu hình TCP stack và thiết bị trung gian. Một option không được chấp nhận hoặc không được gửi lại có thể không được sử dụng theo cách ứng dụng mong đợi.

## Kết luận

TCP Options mở rộng header cố định để trao đổi các khả năng như MSS, Window Scale, SACK và Timestamp. Data Offset biểu diễn tổng chiều dài header theo đơn vị 4 byte, còn Padding bảo đảm phần header luôn được căn chỉnh đúng. NOP hỗ trợ căn chỉnh option; EOL đánh dấu kết thúc danh sách. Vùng Options tối đa 40 byte, vì vậy các tính năng phải chia sẻ không gian hữu hạn này. Khi chẩn đoán, hãy đọc Data Offset, Kind, Length, Value và so sánh SYN/SYN-ACK ở hai phía để xác định TCP đã thương lượng và sử dụng những option nào.
