# NOP, End of Option List và giới hạn vùng tùy chọn

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta tìm hiểu TCP truyền một luồng byte có kết nối, còn UDP gửi các datagram độc lập. TCP dùng handshake, ACK và truyền lại để hỗ trợ độ tin cậy; các tùy chọn trong TCP header giúp hai đầu thương lượng hoặc thông báo những khả năng như MSS, Window Scale, SACK và Timestamps. Tuy nhiên, vùng dành cho tùy chọn có giới hạn và phải được mã hóa sao cho bên nhận có thể phân tích chính xác từng byte.

Hai tùy chọn đặc biệt thường xuất hiện khi đọc gói tin là **NOP (No-Operation)** và **EOL (End of Option List)**. Chúng chỉ chiếm một byte, không mang giá trị cấu hình như MSS hay Window Scale, nhưng giữ vai trò điều khiển cách phân tích và căn chỉnh danh sách tùy chọn. Bài học này giải thích cấu trúc vùng TCP Options, giới hạn độ dài header, cách NOP và EOL hoạt động, cùng cách nhận diện chúng trong capture.

## 1. TCP Options nằm ở đâu trong TCP header?

TCP header có độ dài tối thiểu 20 byte. Khi cần mang tùy chọn, TCP đặt chúng sau các trường header cơ bản và trước dữ liệu ứng dụng. Trường **Data Offset** trong TCP header cho biết tổng độ dài header TCP tính theo đơn vị 32 bit (mỗi đơn vị là 4 byte).

- Data Offset có độ dài 4 bit.
- Giá trị nhỏ nhất là `5`, tương ứng header dài `5 × 4 = 20` byte, tức không có vùng tùy chọn.
- Giá trị lớn nhất là `15`, tương ứng header dài `15 × 4 = 60` byte.
- Vì header cơ bản chiếm 20 byte, vùng TCP Options tối đa là `60 - 20 = 40` byte.

Sơ đồ khái quát:

```text
+---------------------- TCP segment -----------------------+
| TCP header cơ bản | TCP Options và padding | TCP data    |
|      20 byte      |       0 đến 40 byte    |             |
+----------------------------------------------------------+
                    ^                        ^
                    |                        |
             Data Offset xác định tổng độ dài TCP header
```

Nếu Data Offset bằng `5`, dữ liệu TCP bắt đầu ngay sau 20 byte header cơ bản. Nếu Data Offset bằng `8`, TCP header dài 32 byte, trong đó có 12 byte dành cho tùy chọn và padding. Nếu Data Offset bằng `15`, header đạt giới hạn tối đa 60 byte.

Data Offset rất quan trọng khi phân tích gói tin: nó cho biết parser phải đọc bao nhiêu byte trước khi xem phần còn lại là dữ liệu TCP. Không thể giả định dữ liệu TCP luôn bắt đầu ngay sau byte thứ 20.

## 2. Cấu trúc chung của một TCP option

Phần lớn TCP option có cấu trúc gồm ba phần:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Kind | 1 byte | Mã nhận diện loại tùy chọn. |
| Length | 1 byte | Tổng độ dài tùy chọn, tính cả Kind và Length. |
| Data | Thay đổi | Giá trị hoặc dữ liệu của tùy chọn. |

Ví dụ, tùy chọn MSS có Kind `2`, Length `4` và hai byte chứa giá trị MSS. Tùy chọn Window Scale có Kind `3`, Length `3` và một byte dữ liệu biểu diễn hệ số dịch cửa sổ.

NOP và EOL là hai trường hợp đặc biệt: chúng chỉ có **một byte Kind**, không có trường Length và không có Data. Vì thế, khi đọc danh sách tùy chọn, parser phải nhận diện chúng trước khi cố đọc byte tiếp theo như trường Length.

Các TCP option thông dụng:

| Kind | Tên | Độ dài thường gặp | Mục đích |
|---:|---|---:|---|
| `0` | End of Option List (EOL) | 1 byte | Đánh dấu kết thúc danh sách tùy chọn. |
| `1` | No-Operation (NOP) | 1 byte | Bỏ qua một byte, thường dùng để căn chỉnh hoặc đệm. |
| `2` | Maximum Segment Size (MSS) | 4 byte | Quảng bá lượng dữ liệu TCP tối đa mà đầu nhận chấp nhận trong một segment. |
| `3` | Window Scale | 3 byte | Thương lượng hệ số mở rộng trường cửa sổ nhận. |
| `4` | SACK Permitted | 2 byte | Cho biết hỗ trợ Selective Acknowledgment. |
| `8` | Timestamps | 10 byte | Mang giá trị timestamp và echo timestamp. |

## 3. NOP (No-Operation) hoạt động như thế nào?

NOP có Kind bằng `1` (`0x01`) và chỉ chiếm đúng một byte. Khi parser gặp NOP, nó bỏ qua byte đó rồi tiếp tục phân tích option ngay sau nó. NOP không kết thúc danh sách, không mang dữ liệu và không thay đổi trạng thái kết nối TCP.

NOP thường được dùng để:

- **Căn chỉnh tùy chọn:** đưa tùy chọn tiếp theo đến vị trí phù hợp, thường là ranh giới 4 byte.
- **Đệm vùng tùy chọn:** thêm một byte khi cần làm cho bố cục các tùy chọn hoặc phần còn lại đạt độ dài mong muốn.
- **Tạo khoảng cách giữa các tùy chọn:** giúp một số tùy chọn có độ dài thay đổi được đặt ở vị trí thuận tiện để đọc.

Ví dụ, giả sử một danh sách có MSS dài 4 byte, SACK Permitted dài 2 byte và sau đó là Timestamps dài 10 byte. Sau MSS và SACK Permitted, tổng độ dài là 6 byte. Thêm hai NOP (mỗi NOP một byte) sẽ đưa vị trí bắt đầu của Timestamps đến offset 8, là ranh giới 4 byte:

```text
Offset trong vùng options
0..3   MSS                 4 byte
4..5   SACK Permitted      2 byte
6     NOP                  1 byte
7     NOP                  1 byte
8..17 Timestamps          10 byte
```

Trong ví dụ này, hai NOP không mang thông tin thương lượng. Chúng chỉ chiếm chỗ để tùy chọn Timestamps bắt đầu tại offset 8. Các tùy chọn có thể được sắp xếp theo những thứ tự khác nhau tùy quy tắc và cách triển khai; khi đọc capture, hãy dựa vào Kind và Length của từng tùy chọn thay vì giả định một thứ tự cố định.

NOP cũng không đồng nghĩa với padding cuối danh sách. Nếu parser gặp NOP, nó phải tiếp tục đọc tùy chọn tiếp theo. Chỉ EOL mới báo rằng không còn tùy chọn nào cần phân tích.

## 4. EOL (End of Option List) hoạt động như thế nào?

EOL có Kind bằng `0` (`0x00`) và dài đúng một byte. Khi parser gặp EOL, nó xem danh sách tùy chọn đã kết thúc. Những byte còn lại trong vùng options, nếu có, được bỏ qua như padding để phần TCP header vẫn có độ dài là bội số của 4 byte.

EOL thường được đặt sau tùy chọn cuối cùng khi tổng độ dài các tùy chọn chưa lấp đầy toàn bộ vùng options. Do Data Offset mô tả tổng độ dài header, parser vẫn biết điểm bắt đầu dữ liệu TCP dù danh sách tùy chọn đã kết thúc sớm.

Ví dụ về một vùng options dài 12 byte:

```text
02 04 05 b4   03 03 07   00 00 00 00
|--- MSS ---| |-- WS --| | EOL + padding |
```

Diễn giải:

- `02 04 05 b4`: MSS, Kind `2`, Length `4`, giá trị `0x05b4` = 1460.
- `03 03 07`: Window Scale, Kind `3`, Length `3`, giá trị shift `7`.
- Byte `00` đầu tiên: EOL, kết thúc danh sách tùy chọn.
- Ba byte `00` còn lại: padding; parser không tiếp tục diễn giải chúng thành các tùy chọn mới sau khi đã gặp EOL.

Trong capture, có thể thấy nhiều byte `00` liên tiếp ở cuối vùng options. Không nên coi từng byte sau EOL là một tùy chọn EOL độc lập. Parser đã dừng ở EOL đầu tiên và bỏ qua phần padding còn lại.

## 5. Vì sao TCP cần NOP, EOL và padding?

Data Offset chỉ biểu diễn độ dài TCP header theo đơn vị 4 byte. Vì vậy, tổng độ dài vùng TCP Options cũng phải là bội số của 4 byte. Nhưng các tùy chọn có độ dài khác nhau: MSS dài 4 byte, Window Scale dài 3 byte, SACK Permitted dài 2 byte và Timestamps dài 10 byte. Ghép các tùy chọn này có thể tạo ra tổng độ dài chưa chia hết cho 4.

NOP và EOL giúp xử lý bố cục đó:

- NOP có thể được đặt giữa các tùy chọn để căn chỉnh tùy chọn tiếp theo hoặc thêm một byte đệm.
- EOL đánh dấu điểm dừng của danh sách tùy chọn.
- Các byte sau EOL có thể được dùng làm padding cho đến hết vùng options.
- Toàn bộ TCP header, bao gồm header cơ bản, options và padding, phải khớp với giá trị Data Offset.

Ví dụ: nếu các tùy chọn có tổng độ dài 11 byte, cần thêm một byte để vùng options dài 12 byte. Có thể dùng NOP nếu muốn parser tiếp tục sau byte đó, hoặc EOL nếu đã hết tùy chọn và phần còn lại chỉ là padding. Chọn cách nào phụ thuộc vào việc còn tùy chọn nào cần được phân tích hay không.

## 6. Giới hạn 40 byte ảnh hưởng thế nào đến TCP?

Vùng TCP Options tối đa 40 byte là giới hạn cứng do kích thước trường Data Offset. Các tùy chọn như MSS, Window Scale, SACK Permitted và Timestamps cùng chia sẻ vùng giới hạn này. Nếu một SYN đã sử dụng phần lớn 40 byte cho các tùy chọn, sẽ còn ít chỗ cho tùy chọn khác.

Ví dụ độ dài một số tùy chọn:

| Tùy chọn | Số byte |
|---|---:|
| MSS | 4 |
| Window Scale | 3 |
| SACK Permitted | 2 |
| Timestamps | 10 |
| SACK block (mỗi block) | 8 |

SACK Permitted và SACK block là hai nội dung khác nhau. SACK Permitted thường được thương lượng trong SYN và dài 2 byte. Các SACK block có thể xuất hiện trong ACK sau đó để mô tả những vùng dữ liệu đã nhận ngoài thứ tự; mỗi block chiếm 8 byte, vì vậy số block được mang trong một ACK bị giới hạn bởi không gian options còn lại.

Giới hạn này cũng có nghĩa một TCP segment mang nhiều tùy chọn có header dài hơn. Với cùng MTU, header TCP dài hơn làm giảm số byte còn lại cho dữ liệu TCP trong gói IP đó. TCP cần tính cả các tùy chọn hiện diện trên segment khi xác định kích thước dữ liệu có thể gửi để tránh vượt PMTU.

Điều này liên hệ với MSS nhưng không làm MSS trở thành MTU. MSS là giới hạn dữ liệu TCP mà đầu nhận quảng bá; MTU/PMTU giới hạn kích thước gói IP trên đường đi. Header TCP có options làm thay đổi lượng payload tối đa thực tế có thể đặt trong một gói IP.

## 7. Cách parser đọc vùng TCP Options

Một parser TCP cần dùng Data Offset để xác định điểm kết thúc header, từ đó tính chính xác số byte thuộc vùng options. Sau đó, parser đọc lần lượt từ đầu vùng options:

1. Nếu Kind bằng `0`, gặp EOL và dừng phân tích options; bỏ qua phần byte còn lại như padding.
2. Nếu Kind bằng `1`, gặp NOP; bỏ qua đúng một byte rồi tiếp tục.
3. Với Kind khác `0` và `1`, đọc byte Length kế tiếp.
4. Kiểm tra Length hợp lệ: ít nhất là `2` byte và không vượt quá số byte còn lại trong vùng options.
5. Đọc Data theo độ dài `Length - 2`, rồi chuyển đến tùy chọn kế tiếp.

Minh họa bằng mã giả:

```text
position = start_of_options
end = start_of_tcp_header   # lấy từ Data Offset

while position < end:
    kind = byte_at(position)

    if kind == 0:            # EOL
        break

    if kind == 1:            # NOP
        position += 1
        continue

    if position + 1 >= end:
        report_malformed_options()
        break

    length = byte_at(position + 1)
    if length < 2 or position + length > end:
        report_malformed_options()
        break

    parse_option(kind, bytes[position : position + length])
    position += length
```

Việc kiểm tra biên rất quan trọng. Parser không được đọc vượt khỏi phần header do Data Offset xác định, cũng không được chấp nhận Length bằng `0` hoặc `1` đối với tùy chọn dạng Kind-Length-Data. Nếu chấp nhận độ dài sai, parser có thể đọc nhầm dữ liệu ứng dụng thành option, gây sai lệch phân tích hoặc tạo lỗ hổng xử lý gói tin.

## 8. Quan sát NOP, EOL và độ dài header bằng Wireshark

Để kiểm tra TCP Options, hãy bắt một kết nối mới, thường là các gói SYN và SYN-ACK. Trong Wireshark:

```text
tcp.flags.syn == 1
```

Chọn một gói, mở phần **Transmission Control Protocol**, sau đó xem:

- **Header Length:** độ dài TCP header, tương ứng với Data Offset nhân 4.
- **Options:** danh sách tùy chọn được Wireshark giải mã, gồm MSS, NOP, Window Scale, SACK Permitted, Timestamps hoặc EOL nếu có.
- **Padding:** các byte đệm còn lại sau EOL hoặc để hoàn thành độ dài vùng options.

Có thể lọc những gói có TCP header dài hơn mức tối thiểu:

```text
tcp.hdr_len > 20
```

Trên Linux, `tcpdump` có thể hiển thị các TCP options với chế độ verbose:

```bash
sudo tcpdump -ni eth0 -vvv 'tcp[tcpflags] & tcp-syn != 0'
```

Thay `eth0` bằng tên giao diện thực tế. Tùy phiên bản công cụ, output có thể mô tả các tùy chọn theo tên như `mss`, `nop`, `wscale`, `sackOK` hoặc `TS val`. Nếu cần xem byte thô, có thể lưu capture và mở bằng Wireshark để đối chiếu Kind, Length và vị trí từng byte.

Khi đọc capture, hãy kiểm tra ba điều:

1. Data Offset cho biết header TCP dài bao nhiêu byte.
2. NOP chỉ tiêu thụ một byte và parser tiếp tục sau nó; EOL làm parser dừng danh sách tùy chọn.
3. Tổng độ dài options và padding phải vừa trong tối đa 40 byte và phù hợp với Data Offset.

## 9. Ví dụ phân tích một vùng tùy chọn

Giả sử Wireshark cho thấy vùng options sau trong một gói SYN:

```text
02 04 05 b4  04 02  01 01  08 0a 00 00 00 01 00 00 00 00  00 00
```

Ta phân tích lần lượt:

| Byte | Diễn giải | Độ dài |
|---|---|---:|
| `02 04 05 b4` | MSS, giá trị 1460 | 4 |
| `04 02` | SACK Permitted | 2 |
| `01` | NOP | 1 |
| `01` | NOP | 1 |
| `08 0a 00 00 00 01 00 00 00 00` | Timestamps, TSval = 1, TSecr = 0 | 10 |
| `00` | EOL | 1 |
| `00` | Padding sau EOL | 1 |

Tổng cộng vùng options dài 20 byte. TCP header vì thế dài `20 + 20 = 40` byte, tương ứng Data Offset bằng `40 / 4 = 10`. Parser gặp hai NOP thì tiếp tục đọc; sau khi đọc Timestamps, parser gặp EOL và bỏ qua byte padding cuối cùng.

Ví dụ này cho thấy NOP và EOL không phải tùy chọn thương lượng tính năng. Chúng giúp parser biết phải đi tiếp thế nào và dừng ở đâu trong một vùng byte có độ dài giới hạn.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| NOP và EOL đều chỉ là byte đệm. | NOP bỏ qua một byte rồi tiếp tục phân tích; EOL kết thúc danh sách tùy chọn. |
| NOP có trường Length như MSS. | NOP chỉ dài một byte, không có Length hay Data. |
| EOL kết thúc toàn bộ TCP segment. | EOL chỉ kết thúc việc phân tích TCP Options; TCP header vẫn tiếp tục đến vị trí Data Offset chỉ định. |
| Mọi byte `00` sau EOL là một option EOL mới. | Parser dừng ở EOL đầu tiên; các byte còn lại là padding và được bỏ qua. |
| TCP Options có thể dài tùy ý. | Vùng options tối đa 40 byte vì Data Offset có 4 bit và tính theo đơn vị 4 byte. |
| Data Offset chỉ tính header cơ bản 20 byte. | Data Offset tính toàn bộ TCP header, bao gồm options và padding. |
| Có NOP nghĩa là TCP đang bật một tính năng. | NOP không thương lượng tính năng; nó chỉ điều khiển vị trí đọc và căn chỉnh. |

## 11. Ghi nhớ

- TCP header dài từ 20 đến 60 byte; Data Offset đo độ dài theo đơn vị 4 byte.
- Vùng TCP Options có tối đa 40 byte và chứa các tùy chọn như MSS, Window Scale, SACK và Timestamps.
- NOP có Kind `1`, dài một byte, parser bỏ qua nó rồi tiếp tục.
- EOL có Kind `0`, dài một byte, parser dừng danh sách tùy chọn tại đó.
- Byte sau EOL, nếu còn, là padding; parser không diễn giải chúng như tùy chọn tiếp theo.
- NOP có thể căn chỉnh tùy chọn kế tiếp; EOL đánh dấu kết thúc danh sách khi không còn tùy chọn cần đọc.
- Parser phải kiểm tra Length và biên vùng options theo Data Offset để tránh đọc vượt header.
- Options làm TCP header dài hơn; với cùng MTU, phần dữ liệu TCP còn chỗ trong gói có thể giảm.

Khi phân tích một TCP segment, hãy đọc Data Offset trước, sau đó giải mã từng option theo Kind và Length. Nhận diện đúng NOP và EOL giúp xác định chính xác nơi danh sách tùy chọn tiếp tục hoặc kết thúc, đồng thời tránh nhầm padding với dữ liệu tùy chọn.
