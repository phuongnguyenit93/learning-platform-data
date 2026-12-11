# Data Offset, vùng dự trữ và cách xác định tải hữu ích

Một TCP segment gồm phần header và phần dữ liệu theo sau. Header TCP có độ dài thay đổi: phần cố định dài 20 byte, còn các TCP options có thể làm header dài thêm. Khi đọc packet capture hoặc phân tích dữ liệu thô, chương trình cần biết chính xác header kết thúc ở đâu để không nhầm option với payload. Trường **Data Offset** trong TCP header cung cấp độ dài đó.

Trong header còn có các bit dự trữ để duy trì khả năng mở rộng của giao thức. Chúng thường phải được gửi với giá trị 0. Cần phân biệt các bit dự trữ này với bit cờ NS và các cờ điều khiển TCP khác. Khi kết hợp Data Offset với độ dài segment do tầng IP cung cấp, ta có thể xác định số byte payload TCP.

Sau bài học, bạn có thể:

- Xác định vị trí và ý nghĩa của trường Data Offset trong TCP header.
- Chuyển giá trị Data Offset thành độ dài header theo byte.
- Giải thích vai trò của các bit dự trữ, bit NS và các cờ điều khiển lân cận.
- Mô tả cách TCP options và padding làm thay đổi độ dài header.
- Tính độ dài TCP payload từ độ dài TCP segment hoặc thông tin độ dài IP.
- Nhận biết các trường hợp header không hợp lệ, packet bị cắt cụt và các lỗi thường gặp khi phân tích capture.

## 1. TCP segment gồm header và payload

TCP cung cấp cho ứng dụng một luồng byte có thứ tự. Ở tầng mạng, luồng byte được vận chuyển trong các TCP segment. Mỗi segment có header chứa thông tin như cổng, số thứ tự, ACK, cửa sổ nhận, checksum và các cờ điều khiển. Nếu segment mang dữ liệu ứng dụng, phần dữ liệu đó nằm sau header.

```text
+-----------------------------+------------------------------+
| TCP header                  | TCP payload                  |
| 20 đến 60 byte               | 0 byte hoặc nhiều byte       |
+-----------------------------+------------------------------+
             Một TCP segment
```

Header TCP có phần cố định 20 byte. Trường Options có thể xuất hiện sau phần cố định và làm header dài hơn. Do đó, không thể luôn giả định payload bắt đầu ngay sau byte thứ 20. Data Offset cho biết độ dài tổng cộng của header, bao gồm phần cố định, options và padding.

Payload có thể dài bằng 0. Ví dụ, một segment chỉ dùng để bắt đầu kết nối hoặc xác nhận dữ liệu có thể không mang byte dữ liệu ứng dụng. Ngược lại, một segment có payload chứa byte ứng dụng vẫn có thể mang các cờ điều khiển như ACK hoặc PSH.

## 2. Trường Data Offset

**Data Offset** là trường 4 bit trong TCP header, còn được gọi là *Header Length* trong một số công cụ và tài liệu. Giá trị của nó không tính trực tiếp theo byte mà tính theo số đơn vị 32 bit, tức số từ 4 byte.

Quy tắc tính:

\[
\text{TCP header length (byte)} = \text{Data Offset} \times 4
\]

Vì phần header cố định đã dài 20 byte, giá trị Data Offset hợp lệ tối thiểu là 5. Trường 4 bit có thể biểu diễn tối đa 15, nên header TCP dài tối đa 60 byte.

| Data Offset | Độ dài header | Ý nghĩa thường gặp |
|---:|---:|---|
| 5 | 20 byte | Chỉ có phần header cố định, không có options |
| 6 | 24 byte | Có 4 byte dành cho options và/hoặc padding |
| 7 | 28 byte | Có 8 byte dành cho options và/hoặc padding |
| 10 | 40 byte | Có 20 byte dành cho options và/hoặc padding |
| 15 | 60 byte | Độ dài header tối đa; có 40 byte dành cho options và padding |

Các giá trị nhỏ hơn 5 không thể mô tả đầy đủ phần header TCP cố định và được xem là không hợp lệ. Giá trị lớn hơn 15 không thể xuất hiện trong trường 4 bit. Khi parser gặp Data Offset không hợp lệ hoặc lớn hơn số byte thực có trong capture, nó cần báo packet không hợp lệ hoặc dữ liệu bị cắt cụt thay vì đọc payload tại một vị trí phỏng đoán.

### Ví dụ chuyển Data Offset sang byte

Giả sử packet capture hiển thị Data Offset bằng 8. Header dài:

\[
8 \times 4 = 32\text{ byte}
\]

Như vậy, 20 byte đầu là phần header cố định, 12 byte tiếp theo thuộc vùng options/padding, và payload TCP bắt đầu sau tổng cộng 32 byte tính từ đầu TCP header.

Nếu Data Offset bằng 5, payload bắt đầu ngay sau 20 byte header cố định. Nếu Data Offset bằng 10, payload bắt đầu sau 40 byte, dù phần cố định vẫn chỉ dài 20 byte.

## 3. Vị trí Data Offset và các bit dự trữ

Data Offset nằm ở byte thứ 12 của TCP header nếu đếm từ 0. Byte này gồm 4 bit Data Offset ở nửa cao và 4 bit điều khiển ở nửa thấp. Trong cách bố trí TCP hiện đại, 4 bit thấp gồm 3 bit Reserved và 1 bit NS (Nonce Sum). Byte kế tiếp chứa tám cờ điều khiển thông dụng.

```text
Byte 12                         Byte 13
+-------------------------------+--------------------------------+
| Data Offset | Reserved | NS   | CWR | ECE | URG | ACK | PSH | RST | SYN | FIN |
|    4 bit    |  3 bit   | 1 bit|              8 bit              |
+-------------------------------+--------------------------------+
```

Sơ đồ cho thấy vị trí logic của các trường trong hai byte liên tiếp; khi đọc bit thô, cần nhớ thứ tự bit được biểu diễn từ bit có trọng số cao xuống bit có trọng số thấp.

### 3.1. Ba bit Reserved

Các bit Reserved được giữ lại cho khả năng mở rộng của TCP trong tương lai. Theo định dạng TCP thông thường, bên gửi đặt chúng bằng 0. Một bộ phân tích không nên tự gán ý nghĩa ứng dụng cho các bit này nếu không có đặc tả mở rộng xác định cách dùng.

Nếu capture cho thấy một hoặc nhiều bit Reserved khác 0, đó là dấu hiệu cần điều tra: có thể packet được tạo sai, có một cơ chế mở rộng đặc biệt, hoặc công cụ đang diễn giải sai vị trí bit. Không nên nhầm các bit này với cờ NS hay các cờ CWR/ECE ở byte tiếp theo.

### 3.2. Bit NS và các cờ điều khiển

Bit NS nằm cạnh ba bit Reserved trong byte 12. Nó được định nghĩa như một bit điều khiển riêng, liên quan đến cơ chế ECN nonce từng được đề xuất cho TCP. Trong phần lớn phân tích TCP thông thường, bạn hiếm khi cần dựa vào bit này, nhưng vẫn nên phân biệt nó với ba bit Reserved.

Byte 13 chứa tám cờ:

| Cờ | Tên | Ý nghĩa khái quát |
|---|---|---|
| CWR | Congestion Window Reduced | Báo bên gửi đã phản ứng với chỉ báo tắc nghẽn ECN |
| ECE | ECN-Echo | Dùng trong trao đổi thông tin ECN theo trạng thái TCP |
| URG | Urgent | Cho biết trường Urgent Pointer có ý nghĩa |
| ACK | Acknowledgment | Trường Acknowledgment Number có hiệu lực |
| PSH | Push | Yêu cầu chuyển dữ liệu đã nhận lên ứng dụng theo ngữ nghĩa push; không tạo ranh giới message |
| RST | Reset | Yêu cầu đặt lại hoặc từ chối trạng thái kết nối TCP |
| SYN | Synchronize | Thiết lập và đồng bộ số thứ tự khi mở kết nối |
| FIN | Finish | Báo bên gửi không còn dữ liệu để gửi theo chiều đó |

Các cờ này là một phần của TCP header và không làm thay đổi cách tính Data Offset. Khi phân tích packet, hãy đọc Data Offset để tìm vị trí payload, sau đó đọc các cờ để hiểu mục đích điều khiển của segment.

## 4. TCP options và padding làm header dài thêm

TCP options nằm sau phần header cố định 20 byte. Chúng cho phép hai đầu thương lượng hoặc trao đổi thêm thông tin mà không phải thay đổi kích thước phần cố định. Một số option phổ biến gồm:

| Option | Mục đích |
|---|---|
| MSS (Maximum Segment Size) | Thông báo kích thước TCP payload tối đa mà đầu gửi sẵn sàng nhận trong một segment |
| Window Scale | Mở rộng cách biểu diễn Receive Window để hỗ trợ cửa sổ lớn hơn 65.535 byte |
| SACK Permitted | Cho biết đầu gửi hỗ trợ Selective Acknowledgment |
| SACK | Chỉ ra các khối dữ liệu đã nhận ngoài vùng liên tục được xác nhận thông thường |
| Timestamps | Trao đổi timestamp, hỗ trợ các chức năng như đo RTT và bảo vệ số thứ tự trong một số tình huống |

Options có định dạng riêng. Phần lớn option có trường Kind và Length, sau đó là dữ liệu option. Hai trường hợp đặc biệt thường gặp là:

- **EOL (End of Option List):** đánh dấu kết thúc danh sách options; các byte còn lại có thể là padding.
- **NOP (No Operation):** một byte đệm có thể dùng để căn chỉnh option tiếp theo.

Tổng độ dài options và padding phải làm cho TCP header kết thúc tại ranh giới 32 bit. Vì thế, phần sau 20 byte cố định luôn có độ dài là bội số của 4 byte. Data Offset tính cả padding, không chỉ tính số byte chứa option có ý nghĩa.

Ví dụ, nếu một TCP header có 10 byte options thực tế, cần thêm 2 byte padding để phần mở rộng dài 12 byte. Tổng header khi đó là 20 + 12 = 32 byte và Data Offset bằng 8. Nếu bỏ qua padding, parser sẽ tính sai vị trí bắt đầu payload.

### Minh họa cấu trúc header có options

```text
+---------------------------------------+
| TCP header cố định                    | 20 byte
+---------------------------------------+
| TCP options                           | biến đổi
+---------------------------------------+
| Padding (nếu cần)                     | 0-3 byte
+---------------------------------------+
| TCP payload                           | phần còn lại của TCP segment
+---------------------------------------+
```

Vì header tối đa là 60 byte, vùng options cộng padding không thể vượt quá 40 byte. Nếu một packet khai báo Data Offset là 15, payload bắt đầu sau byte thứ 60 của TCP segment.

## 5. Xác định độ dài TCP payload

Để xác định payload, cần biết hai thông tin: tổng độ dài TCP segment và độ dài TCP header. Data Offset cung cấp thông tin thứ hai.

\[
\text{TCP payload length} = \text{TCP segment length} - \text{TCP header length}
\]

Thay công thức Data Offset:

\[
\text{TCP payload length} = \text{TCP segment length} - (\text{Data Offset} \times 4)
\]

Nếu chỉ có thông tin từ IP packet, trước hết phải xác định chính xác phần dữ liệu IP chứa TCP segment. Với IPv4, trường Total Length bao gồm IPv4 header và payload IP; trường IHL cho biết độ dài IPv4 header theo đơn vị 4 byte. Với packet IPv4 không bị phân mảnh và có TCP ngay sau IPv4 header:

\[
\text{TCP payload length} = \text{IPv4 Total Length} - (\text{IHL} \times 4) - (\text{Data Offset} \times 4)
\]

Với IPv6, trường Payload Length không bao gồm IPv6 base header nhưng có thể bao gồm các extension header trước TCP. Khi có extension header, cần trừ độ dài của chúng trước khi xác định TCP segment length. Nếu packet IP bị phân mảnh, cần lắp ráp IP packet hoàn chỉnh trước khi phân tích TCP header và payload.

### Ví dụ tính từ IPv4 Total Length

Giả sử Wireshark cho thấy:

- IPv4 Total Length = 1500 byte.
- IPv4 IHL = 5, tương ứng header IP dài 5 × 4 = 20 byte.
- TCP Data Offset = 8, tương ứng TCP header dài 8 × 4 = 32 byte.

Độ dài TCP payload là:

\[
1500 - 20 - 32 = 1448\text{ byte}
\]

Có thể kiểm tra lại bằng cách cộng các phần:

```text
IPv4 header       20 byte
TCP header        32 byte
TCP payload     1448 byte
                ---------
IPv4 Total      1500 byte
```

Nếu Data Offset trong cùng packet là 5, TCP header chỉ dài 20 byte và payload sẽ dài 1460 byte, giả sử các thông tin IP khác giữ nguyên. Nếu Data Offset tăng, vùng header tăng và vùng payload giảm tương ứng khi tổng độ dài segment không đổi.

### Segment không có payload

Không phải TCP segment nào cũng chứa dữ liệu ứng dụng. Ví dụ, một SYN segment thường chứa các TCP options nhưng có thể không mang payload. ACK thuần túy cũng thường không có payload. Trong những trường hợp này, tổng độ dài TCP segment bằng độ dài TCP header và phép tính trả về 0.

Đừng suy ra payload có tồn tại chỉ vì segment có kích thước lớn hơn 20 byte: phần tăng thêm có thể là TCP options. Ngược lại, đừng suy ra payload rỗng chỉ vì segment có cờ ACK; ACK có thể đi kèm dữ liệu trong một segment.

## 6. Đọc Data Offset trong packet capture

Trong Wireshark, mở một packet TCP và mở rộng phần **Transmission Control Protocol**. Tên hiển thị có thể là `Header Length` hoặc `Data Offset`, tùy phiên bản và cách trình bày. Kiểm tra các trường:

1. **Header Length:** độ dài TCP header theo byte.
2. **Options:** danh sách TCP options nếu có.
3. **Flags:** các cờ điều khiển của segment.
4. **TCP Segment Len:** độ dài dữ liệu TCP, nếu trường này được công cụ hiển thị.

Một số display filter hữu ích:

| Wireshark display filter | Mục đích |
|---|---|
| `tcp` | Hiển thị các packet TCP |
| `tcp.hdr_len > 20` | Tìm TCP header dài hơn phần cố định, thường có options |
| `tcp.hdr_len == 20` | Tìm TCP header không có phần mở rộng |
| `tcp.len > 0` | Tìm segment có payload TCP |
| `tcp.len == 0` | Tìm segment không mang payload TCP |
| `tcp.flags.syn == 1` | Tìm segment có cờ SYN |

Hãy so sánh một SYN segment với một ACK mang dữ liệu. SYN thường có Data Offset lớn hơn 5 vì mang MSS, SACK Permitted, Window Scale hoặc Timestamp. Một ACK thuần túy có thể có Data Offset bằng 5. Các giá trị cụ thể phụ thuộc hệ điều hành, cấu hình và những option hai đầu hỗ trợ.

### Khi packet capture không đầy đủ

Nếu capture bắt đầu giữa một kết nối, bạn vẫn có thể đọc Data Offset và các trường header trong segment đã bắt được, nhưng không nhất thiết biết các option đã thương lượng lúc bắt tay. Nếu capture cắt cụt packet, phần bytes cần thiết để đọc hết TCP header hoặc options có thể không có sẵn.

Một số card mạng và hệ điều hành dùng cơ chế offload để xử lý phân đoạn hoặc checksum. Capture ngay trên máy gửi đôi khi hiển thị segment lớn hơn kích thước truyền thực tế hoặc checksum có vẻ chưa hợp lệ vì checksum được phần cứng tính sau điểm bắt gói. Khi kết quả bất thường, hãy cân nhắc vị trí capture và so sánh với capture ở đầu nhận hoặc tại một điểm mạng trung gian.

## 7. Đọc Data Offset từ byte thô

Nếu đã có byte đầu của TCP segment sau khi tầng IP xử lý header và lắp ráp fragment, có thể lấy Data Offset từ 4 bit cao của byte thứ 12. Ví dụ Python sau chỉ minh họa cách xác định độ dài header và phần payload; `tcp_segment` phải bắt đầu đúng tại byte đầu tiên của TCP header.

```python
def split_tcp_header_and_payload(tcp_segment: bytes):
    # TCP header cố định tối thiểu là 20 byte.
    if len(tcp_segment) < 20:
        raise ValueError("TCP segment quá ngắn để chứa header cố định")

    # 4 bit cao của byte 12 là Data Offset, tính theo đơn vị 4 byte.
    data_offset_words = tcp_segment[12] >> 4
    tcp_header_length = data_offset_words * 4

    if data_offset_words < 5:
        raise ValueError("Data Offset nhỏ hơn 5: TCP header không hợp lệ")
    if tcp_header_length > len(tcp_segment):
        raise ValueError("Capture không chứa đủ byte của TCP header")

    header = tcp_segment[:tcp_header_length]
    payload = tcp_segment[tcp_header_length:]
    return header, payload
```

Phép dịch phải `>> 4` bỏ 4 bit thấp của byte 12 và giữ lại 4 bit Data Offset. Nhân kết quả với 4 để chuyển từ đơn vị 32 bit sang byte. Sau đó dùng độ dài này làm điểm bắt đầu payload.

Đoạn code không thay thế một TCP/IP parser hoàn chỉnh. Trong hệ thống thực tế, cần kiểm tra phiên bản IP, xử lý IPv4 options hoặc IPv6 extension headers, lắp ráp IP fragments, xác minh độ dài packet và xử lý dữ liệu capture bị cắt cụt trước khi gọi hàm này.

## 8. Những lỗi phân tích thường gặp

- **Coi Data Offset là số byte:** Data Offset đếm số từ 32 bit. Phải nhân 4 để ra byte.
- **Luôn đặt TCP header bằng 20 byte:** header có thể dài đến 60 byte khi chứa options và padding.
- **Bỏ qua padding:** options được căn chỉnh theo ranh giới 32 bit; Data Offset bao gồm cả padding.
- **Nhầm Reserved với NS:** trong cách bố trí hiện đại, có ba bit Reserved và một bit NS riêng trong byte 12.
- **Đọc payload ngay sau byte 20:** nếu Data Offset lớn hơn 5, vị trí đó vẫn thuộc options hoặc padding.
- **Trừ nhầm độ dài IP:** IPv4 Total Length bao gồm IPv4 header; IPv6 Payload Length không bao gồm IPv6 base header nhưng có thể gồm extension headers.
- **Cho rằng segment có cờ ACK thì không mang dữ liệu:** ACK có thể đi kèm payload; phải dựa vào độ dài thực tế.
- **Cho rằng mọi byte sau TCP header đều là một message ứng dụng:** TCP là luồng byte; ranh giới segment không nhất thiết trùng với ranh giới lần ghi hoặc thông điệp ứng dụng.
- **Bỏ qua IP fragmentation và capture truncation:** không thể tính chính xác TCP payload nếu chưa có đủ TCP segment hoặc chưa lắp ráp IP packet cần thiết.

## 9. Bài thực hành

1. **Tìm Data Offset trong SYN:** bắt đầu một kết nối TCP mới trong môi trường lab và lọc `tcp.flags.syn == 1`. Mở TCP header, ghi lại Data Offset, Header Length và từng option được giải mã.
2. **So sánh header có và không có options:** tìm một segment có `tcp.hdr_len == 20` và một segment có `tcp.hdr_len > 20`. Tính độ dài options cộng padding bằng Header Length trừ 20.
3. **Tính payload bằng tay:** chọn một packet IPv4 không phân mảnh, ghi Total Length, IHL và Data Offset, rồi tính TCP payload theo công thức. So sánh kết quả với `tcp.len` trong Wireshark.
4. **Quan sát segment không có payload:** lọc `tcp.len == 0`, xem các cờ SYN/ACK/FIN và kiểm tra xem header có options hay không. Giải thích vì sao header có thể dài hơn 20 byte trong khi payload vẫn bằng 0.
5. **Thử parser:** cung cấp cho hàm Python một TCP segment đã tách khỏi IP header. Thử trường hợp Data Offset bằng 5, bằng 8, nhỏ hơn 5 và lớn hơn số byte hiện có. Xác định trường hợp nào được chấp nhận và trường hợp nào cần báo lỗi.

Chỉ bắt gói trên thiết bị và mạng mà bạn được phép quan sát. Khi ghi kết quả, nêu rõ điểm capture, packet có bị phân mảnh hay cắt cụt không và những giả định dùng trong phép tính.

## 10. Kiểm tra mức độ nắm vững

Trước khi chuyển sang nội dung TCP tiếp theo, hãy tự trả lời:

- [ ] Data Offset nằm ở đâu trong TCP header và có bao nhiêu bit?
- [ ] Vì sao Data Offset được tính theo đơn vị 4 byte?
- [ ] Giá trị Data Offset nhỏ nhất và lớn nhất tương ứng với bao nhiêu byte?
- [ ] Data Offset có tính phần TCP options và padding không?
- [ ] Có bao nhiêu bit Reserved trong cách bố trí hiện đại, và chúng khác bit NS như thế nào?
- [ ] Làm thế nào tính TCP payload length từ TCP segment length?
- [ ] Khi dùng IPv4 Total Length, cần trừ những thành phần nào?
- [ ] Vì sao phải xử lý IPv6 extension headers và IP fragmentation trước khi tính payload?
- [ ] Vì sao một SYN segment có thể có TCP header dài hơn 20 byte nhưng không có payload?
- [ ] Làm thế nào nhận biết packet capture thiếu byte cần thiết để đọc hết header?

Bạn đã nắm vững chủ đề khi có thể nhìn vào Data Offset, tính được độ dài header, xác định đúng điểm bắt đầu payload và giải thích được ảnh hưởng của options, padding cùng các giới hạn của dữ liệu capture.

## Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Data Offset | Trường 4 bit cho biết độ dài TCP header theo đơn vị 4 byte |
| TCP header length | Tổng độ dài phần header TCP, gồm phần cố định, options và padding |
| Reserved bits | Các bit giữ chỗ cho khả năng mở rộng; thông thường phải được gửi bằng 0 |
| NS | Bit điều khiển riêng nằm cạnh các bit Reserved |
| TCP options | Các trường mở rộng như MSS, Window Scale, SACK và Timestamp |
| Padding | Byte đệm để TCP header có độ dài là bội số của 4 byte |
| TCP payload | Phần dữ liệu nằm sau TCP header trong một segment |
| IHL | Trường IPv4 cho biết độ dài IPv4 header theo đơn vị 4 byte |
| Total Length | Trường IPv4 cho biết tổng độ dài IPv4 packet, gồm header và payload |
| Capture truncation | Tình trạng dữ liệu packet lưu trong capture thiếu một phần byte ban đầu |
