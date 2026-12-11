# Checksum TCP và phần đầu giả IP

Mỗi TCP segment có trường **Checksum** dài 16 bit. Trường này giúp đầu nhận phát hiện một số dạng hỏng dữ liệu trong quá trình truyền. Điểm đặc biệt là phép tính checksum TCP không chỉ dùng TCP header và dữ liệu ứng dụng: nó còn dùng một cấu trúc bổ sung gọi là **pseudo-header (phần đầu giả)**, lấy một số thông tin từ IP header.

Pseudo-header không được gửi như một phần riêng trong packet. Nó chỉ tham gia phép tính ở hai đầu TCP. Nhờ đưa địa chỉ IP nguồn, địa chỉ IP đích và thông tin giao thức vào phép tính, checksum có thể phát hiện một số trường hợp segment bị chuyển nhầm hoặc không còn khớp với thông tin IP bao quanh nó.

## 1. Checksum TCP bảo vệ những phần nào?

Phép tính checksum TCP bao gồm ba phần theo thứ tự:

1. **Pseudo-header IP:** địa chỉ IP nguồn, địa chỉ IP đích và các trường nhận diện TCP cùng độ dài segment.
2. **TCP header:** toàn bộ header TCP, bao gồm các cổng, sequence number, acknowledgment number, flags, window, options và padding. Khi tính checksum để gửi, trường Checksum được đặt về 0 tạm thời.
3. **TCP data:** toàn bộ byte dữ liệu được mang trong segment.

```text
                 Dữ liệu tham gia tính TCP checksum

    +----------------------------------------------+
    | IPv4 hoặc IPv6 pseudo-header                  |
    | Địa chỉ nguồn, đích, giao thức, độ dài        |
    +----------------------------------------------+
    | TCP header                                    |
    | Checksum được đặt về 0 trong lúc tính         |
    +----------------------------------------------+
    | TCP data                                      |
    +----------------------------------------------+
                         |
                         v
                Phép cộng bù một 16 bit
                         |
                         v
                 Đảo bit kết quả
                         |
                         v
              Ghi 16 bit vào TCP Checksum
```

Do pseudo-header được lấy từ IP header, thay đổi địa chỉ IP nguồn hoặc đích có thể làm checksum TCP không còn hợp lệ nếu thiết bị thay đổi packet không cập nhật checksum tương ứng. Đây là lý do NAT phải điều chỉnh checksum TCP khi dịch địa chỉ IP; nếu NAT còn dịch cổng TCP thì checksum cũng phải phản ánh giá trị cổng mới.

## 2. Pseudo-header của IPv4

Với TCP chạy trên IPv4, pseudo-header có độ dài 12 byte:

| Trường | Độ dài | Nội dung |
|---|---:|---|
| Source Address | 4 byte | Địa chỉ IPv4 nguồn |
| Destination Address | 4 byte | Địa chỉ IPv4 đích |
| Zero | 1 byte | Giá trị 0, dành riêng |
| Protocol | 1 byte | Số hiệu giao thức tầng trên; TCP có giá trị 6 |
| TCP Length | 2 byte | Tổng độ dài TCP header và TCP data, tính bằng byte |

Sơ đồ pseudo-header IPv4:

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-------------------------------+-------------------------------+
 |                    Source Address                              |
 +-------------------------------+-------------------------------+
 |                 Destination Address                            |
 +---------------+---------------+-------------------------------+
 |      Zero     |    Protocol   |          TCP Length            |
 +---------------+---------------+-------------------------------+
```

Ví dụ, một kết nối có địa chỉ nguồn `192.0.2.10`, địa chỉ đích `198.51.100.20` và giao thức TCP. Pseudo-header chứa hai địa chỉ đó, byte Zero bằng 0, Protocol bằng 6 và độ dài TCP segment. TCP Length **không** bao gồm IPv4 header hoặc Ethernet header.

Độ dài TCP segment được tính bằng:

\[
\text{TCP Length} = \text{TCP Header Length} + \text{TCP Data Length}
\]

Nếu IPv4 packet không bị phân mảnh, có thể xác định TCP segment length từ IPv4 Total Length trừ đi độ dài IPv4 header (`IHL × 4`). Nếu packet bị phân mảnh, cần ghép lại datagram IP trước khi xử lý đầy đủ TCP segment; một fragment riêng lẻ có thể không chứa toàn bộ TCP header và dữ liệu.

## 3. Pseudo-header của IPv6

Với TCP chạy trên IPv6, pseudo-header có độ dài 40 byte và dùng các trường có kích thước lớn hơn để phù hợp với địa chỉ IPv6:

| Trường | Độ dài | Nội dung |
|---|---:|---|
| Source Address | 16 byte | Địa chỉ IPv6 nguồn |
| Destination Address | 16 byte | Địa chỉ IPv6 đích dùng cho phép tính pseudo-header |
| Upper-Layer Packet Length | 4 byte | Độ dài TCP header và TCP data, không tính IPv6 extension headers |
| Zero | 3 byte | Ba byte bằng 0, dành riêng |
| Next Header | 1 byte | Giá trị nhận diện giao thức tầng trên; TCP có giá trị 6 |

```text
  +---------------------------------------------------------------+
  |                    IPv6 Source Address                        |
  |                         16 byte                                |
  +---------------------------------------------------------------+
  |                    IPv6 Destination Address                   |
  |                         16 byte                                |
  +---------------------------------------------------------------+
  | Upper-Layer Packet Length (4 byte)                             |
  +-------------------------------+-------------------------------+
  |        Zero (3 byte)           |       Next Header (1 byte)    |
  +-------------------------------+-------------------------------+
```

Giá trị Next Header trong pseudo-header phải nhận diện TCP (6). Nếu IPv6 packet có extension headers, các extension headers nằm giữa IPv6 header cơ sở và TCP header không được tính vào Upper-Layer Packet Length. Độ dài này chỉ tính TCP header và TCP data. Tương tự IPv4, pseudo-header IPv6 không được chèn vào TCP segment khi truyền.

TCP checksum được dùng cho cả IPv4 và IPv6. Với IPv6, TCP checksum là bắt buộc; không có cơ chế tắt checksum TCP như một tùy chọn thông thường của giao thức.

## 4. Thuật toán tính checksum

TCP dùng phép cộng bù một (*one's-complement sum*) trên các từ 16 bit. Quy trình khái quát như sau:

1. Ghép pseudo-header, TCP header và TCP data thành chuỗi byte dùng cho phép tính.
2. Đặt trường Checksum trong TCP header về 0.
3. Chia chuỗi byte thành các từ 16 bit theo thứ tự byte mạng (byte có trọng số cao đứng trước).
4. Cộng các từ 16 bit bằng phép cộng bù một. Nếu phép cộng sinh bit nhớ vượt quá 16 bit, đưa bit nhớ đó quay vòng và cộng vào phần thấp 16 bit (*end-around carry*).
5. Đảo tất cả bit của tổng 16 bit sau khi đã gấp các bit nhớ để thu được checksum.
6. Ghi kết quả 16 bit vào trường Checksum của TCP header.

Nếu tổng số byte tham gia phép tính là số lẻ, thêm một byte 0 ở cuối **chỉ để tính checksum**. Byte đệm này không được truyền như dữ liệu TCP và không làm tăng TCP Length.

### Ví dụ nhỏ về phép cộng bù một

Giả sử một phần dữ liệu dùng trong phép tính tạo ra các từ 16 bit minh họa sau:

```text
0x1234
0x5678
0x9ABC
0xDEF0
```

Ta cộng các từ, gấp bit nhớ quay vòng về 16 bit thấp, rồi đảo bit tổng. Đây chỉ là ví dụ minh họa cách cộng; checksum thực tế của một segment phải tính trên **toàn bộ** pseudo-header, TCP header và TCP data, không phải chỉ một vài từ được chọn.

Ở phía nhận, phép kiểm tra có thể cộng cả pseudo-header, TCP header, dữ liệu và trường Checksum đã nhận. Sau khi gấp các bit nhớ, tổng hợp lệ có giá trị `0xFFFF`. Nếu kết quả không khớp, segment bị xem là có lỗi và thường bị loại bỏ.

## 5. Vì sao phải đưa pseudo-header vào phép tính?

Nếu checksum chỉ bao gồm TCP header và dữ liệu, một segment có thể vẫn vượt qua phép kiểm tra checksum sau một số thay đổi ở lớp IP mà không được phát hiện bởi checksum TCP. Pseudo-header bổ sung ngữ cảnh để ràng buộc segment với địa chỉ nguồn, địa chỉ đích, giao thức và độ dài tương ứng.

Pseudo-header giúp phát hiện một số lỗi như:

- Địa chỉ IP nguồn hoặc đích bị thay đổi mà checksum TCP không được cập nhật.
- Segment bị chuyển đến ngữ cảnh địa chỉ hoặc giao thức không phù hợp.
- Độ dài segment được dùng trong phép tính không khớp với dữ liệu TCP thực tế.

Pseudo-header **không** phải một cơ chế định tuyến, không được gửi thành một header bổ sung và không thay thế kiểm tra địa chỉ của IP. Nó chỉ đưa một số trường IP vào phép tính checksum TCP.

## 6. Phân biệt TCP checksum với IP checksum

TCP checksum và IPv4 header checksum có phạm vi bảo vệ khác nhau:

| Đặc điểm | TCP checksum | IPv4 header checksum |
|---|---|---|
| Độ dài trường | 16 bit | 16 bit |
| Phần được kiểm tra | Pseudo-header, toàn bộ TCP header và TCP data | Chỉ IPv4 header |
| Có kiểm tra dữ liệu ứng dụng TCP? | Có | Không |
| Có dùng địa chỉ IP? | Có, qua pseudo-header | Có, trực tiếp trong IPv4 header |
| Thiết bị trung gian cần cập nhật khi đổi địa chỉ IP? | Có, nếu thay đổi làm pseudo-header thay đổi | Có, khi IPv4 header thay đổi |

IPv4 header checksum chỉ bảo vệ header IPv4. Khi router giảm TTL, router phải cập nhật IPv4 header checksum, nhưng việc giảm TTL không làm thay đổi TCP checksum vì TTL không nằm trong TCP pseudo-header. Nếu thiết bị NAT thay địa chỉ IP hoặc cổng TCP, nó phải cập nhật TCP checksum vì các giá trị liên quan đến phép tính đã thay đổi.

IPv6 không có checksum cho header IPv6 cơ sở. Các lớp và giao thức liên quan sử dụng cơ chế kiểm tra lỗi riêng; TCP vẫn tính checksum có pseudo-header IPv6 như đã mô tả.

## 7. Checksum phát hiện lỗi nhưng không xác thực dữ liệu

Checksum là cơ chế phát hiện lỗi truyền dẫn có chi phí thấp. Nó không phải hàm băm mật mã và không cung cấp xác thực nguồn gửi. Hai bộ dữ liệu khác nhau có thể tạo ra cùng giá trị checksum 16 bit; vì vậy không thể dùng TCP checksum để chứng minh dữ liệu không bị cố ý sửa đổi.

Trong các ứng dụng cần bảo vệ nội dung trước việc nghe lén hoặc sửa đổi có chủ đích, cần dùng giao thức bảo mật như TLS. TLS cung cấp cơ chế xác thực và bảo vệ toàn vẹn ở tầng ứng dụng; TCP checksum vẫn giữ vai trò phát hiện lỗi truyền dẫn ở tầng TCP.

TCP checksum cũng không bảo đảm phát hiện tuyệt đối mọi lỗi. Đây là giá trị 16 bit, có khả năng phát hiện nhiều dạng hỏng dữ liệu nhưng vẫn tồn tại xác suất một số thay đổi không bị phát hiện. Các lớp khác như Ethernet hoặc những cơ chế kiểm tra trên đường truyền có thể cung cấp thêm khả năng phát hiện lỗi.

## 8. Tác động của NAT và thiết bị trung gian

Vì địa chỉ IP nằm trong pseudo-header, thiết bị thay đổi địa chỉ nguồn hoặc đích phải cập nhật TCP checksum. Nếu thiết bị còn thay đổi Source Port hoặc Destination Port, nó cũng phải cập nhật checksum do các trường cổng nằm trong TCP header.

Ví dụ, máy nội bộ `192.168.1.20:51000` mở kết nối đến `203.0.113.80:443`. Router NAT có thể đổi địa chỉ nguồn thành `198.51.100.5` và đổi cổng nguồn thành `62000`. Khi đó TCP header và pseudo-header đã thay đổi; router phải tính lại hoặc cập nhật gia tăng TCP checksum để segment vẫn hợp lệ khi đến đầu nhận.

Ngược lại, các trường như TTL của IPv4 hoặc Hop Limit của IPv6 không nằm trong pseudo-header TCP. Việc router giảm các trường này không yêu cầu cập nhật TCP checksum. Điều này giúp phân biệt thay đổi chỉ ảnh hưởng IP header với thay đổi ảnh hưởng trực tiếp đến phép tính TCP checksum.

## 9. Chẩn đoán checksum bằng Wireshark và tcpdump

### Trong Wireshark

Chọn một packet TCP, mở phần **Transmission Control Protocol** và kiểm tra trường `Checksum`. Wireshark có thể hiển thị giá trị checksum, trạng thái xác minh và cảnh báo nếu checksum không hợp lệ. Khi điều tra, cần xem thêm địa chỉ IP nguồn/đích, cổng, độ dài segment và vị trí bắt gói.

Một số cách lọc hữu ích:

```text
tcp
tcp.checksum
tcp.checksum.status == 0
tcp.checksum.status == 1
ip.src == 192.0.2.10 && tcp
ipv6 && tcp
```

Tên trường lọc và trạng thái có thể thay đổi theo phiên bản Wireshark. Có thể dùng thanh Filter Expression để tra tên trường hiện có trong phiên bản đang chạy. Lọc checksum chỉ giúp tìm packet cần xem; hãy kiểm tra packet gốc và các lớp bao quanh để xác định nguyên nhân.

### Trong tcpdump

Có thể thu lưu lượng TCP để phân tích chi tiết hơn bằng Wireshark:

```bash
# Thu TCP trên cổng 443 và lưu toàn bộ packet
sudo tcpdump -ni eth0 -s 0 -w tcp-checksum.pcap 'tcp port 443'

# Hiển thị header và thông tin chi tiết khi đọc file
tcpdump -nn -vv -r tcp-checksum.pcap
```

Thay `eth0` bằng giao diện mạng cần quan sát. `-s 0` yêu cầu thu toàn bộ packet theo hỗ trợ của phiên bản tcpdump/libpcap, giúp tránh trường hợp dữ liệu bị cắt làm bộ phân tích thiếu byte để xác minh checksum.

### Cẩn thận với checksum offload

Một packet bắt ngay trên máy gửi đôi khi bị Wireshark đánh dấu checksum TCP không hợp lệ, dù packet truyền ra mạng thực tế là đúng. Nguyên nhân phổ biến là **TCP checksum offload**: hệ điều hành giao cho card mạng tính checksum sau thời điểm phần mềm bắt gói quan sát packet. Bản capture ở máy gửi vì vậy có thể chứa checksum chưa hoàn tất.

Khi thấy cảnh báo checksum sai, hãy kiểm tra theo thứ tự:

1. Capture được lấy ở máy gửi, máy nhận hay một thiết bị trung gian?
2. Packet có bị cắt ngắn do snap length hoặc do vị trí bắt gói không?
3. Card mạng có bật checksum offload không?
4. Cảnh báo xuất hiện ở mọi segment hay chỉ một vài packet?
5. Có thể đối chiếu với bản capture ở máy nhận hoặc điểm trung gian không?

Không nên kết luận dữ liệu trên đường truyền bị hỏng chỉ dựa trên cảnh báo checksum trong một bản capture cục bộ ở máy gửi.

## 10. Tự kiểm tra

1. **TCP chạy trên IPv4.** Pseudo-header có địa chỉ nguồn 4 byte, địa chỉ đích 4 byte, Zero 1 byte, Protocol 1 byte và TCP Length 2 byte; tổng cộng 12 byte.
2. **TCP chạy trên IPv6.** Pseudo-header dùng hai địa chỉ 16 byte, Upper-Layer Packet Length 4 byte, ba byte Zero và Next Header 1 byte; tổng cộng 40 byte.
3. **Một segment có TCP header 32 byte và dữ liệu 500 byte.** TCP Length trong pseudo-header IPv4 là 532 byte; không cộng IPv4 header hoặc Ethernet header.
4. **Payload TCP có số byte lẻ.** Khi tính checksum, thêm một byte 0 ở cuối để đủ từ 16 bit; byte đệm này không được truyền.
5. **Router chỉ giảm TTL IPv4.** Router cập nhật IPv4 header checksum; không cần thay TCP checksum chỉ vì TTL đổi.
6. **NAT đổi địa chỉ nguồn và cổng nguồn.** NAT phải cập nhật TCP checksum vì địa chỉ IP tham gia pseudo-header và cổng tham gia TCP header.
7. **Wireshark báo checksum sai trong capture tại máy gửi.** Cần kiểm tra checksum offload và vị trí capture trước khi kết luận packet thực sự sai trên mạng.

Khi phân tích TCP checksum, hãy xác định đúng IP version trước để dựng pseudo-header tương ứng. Sau đó tính độ dài TCP segment, xem toàn bộ TCP header và dữ liệu, rồi kiểm tra cách công cụ bắt gói xử lý checksum offload. Quy trình này giúp phân biệt lỗi dữ liệu thật với cảnh báo do cách quan sát packet.
