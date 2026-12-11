# Ý nghĩa checksum bằng 0 trong IPv4

Trong UDP chạy trên IPv4, trường **Checksum** dài 16 bit có một quy ước đặc biệt: nếu toàn bộ trường này bằng `0x0000`, bên gửi đang biểu thị rằng **nó không sử dụng UDP checksum** cho datagram đó. Đây là trường hợp ngoại lệ của UDP trên IPv4; nó không có nghĩa checksum đã được tính và kết quả kiểm tra hợp lệ bằng 0.

Nếu phép tính checksum UDP thực sự tạo ra kết quả 16 bit bằng 0, bên gửi phải truyền giá trị `0xFFFF` trong trường Checksum để phân biệt với trạng thái bỏ checksum. Sự khác biệt giữa hai giá trị này rất quan trọng khi đọc packet capture, chẩn đoán lỗi dữ liệu và đánh giá khả năng phát hiện hỏng dữ liệu.

## 1. Trường UDP Checksum nằm ở đâu?

UDP header cơ bản dài 8 byte, gồm bốn trường:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Source Port | 16 bit | Cổng nguồn; có thể bằng 0 nếu không dùng cổng nguồn |
| Destination Port | 16 bit | Cổng đích |
| Length | 16 bit | Tổng độ dài UDP header và UDP data, tính bằng byte |
| Checksum | 16 bit | Giá trị kiểm tra lỗi hoặc giá trị đặc biệt 0 trong UDP/IPv4 |

Sơ đồ UDP header:

~~~text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-------------------------------+-------------------------------+
 |          Source Port          |       Destination Port        |
 +-------------------------------+-------------------------------+
 |             Length            |            Checksum           |
 +-------------------------------+-------------------------------+
 |                         UDP data ...                          |
 +---------------------------------------------------------------+
~~~

Trường Checksum không chỉ kiểm tra UDP header và dữ liệu. Khi UDP chạy trên IPv4, phép tính còn bao gồm một **IPv4 pseudo-header** chứa địa chỉ IP nguồn, địa chỉ IP đích, số hiệu giao thức và độ dài UDP. Pseudo-header chỉ tham gia phép tính; nó không được chèn thành một phần riêng của UDP datagram.

## 2. `0x0000` có nghĩa gì trong UDP/IPv4?

Theo quy ước của UDP trên IPv4, giá trị Checksum `0x0000` có nghĩa là bên gửi không tạo checksum cho datagram. Đây là một lựa chọn được giao thức cho phép trong IPv4.

Điều đó có nghĩa:

- Bên gửi không cung cấp giá trị UDP checksum để đầu nhận xác minh.
- Đầu nhận không thể dùng UDP checksum để phát hiện lỗi trong UDP header, dữ liệu UDP hoặc các trường pseudo-header của datagram đó.
- Datagram vẫn có thể được chuyển và giao cho ứng dụng nếu các kiểm tra khác cùng điều kiện giao thức đều đạt.
- Giá trị 0 không phải bằng chứng datagram chắc chắn bị hỏng; nó chỉ cho biết checksum UDP đã bị bỏ qua.

Cần phân biệt rõ hai tình huống:

| Giá trị trên dây | Ý nghĩa |
|---|---|
| `0x0000` | Bên gửi không sử dụng UDP checksum trong IPv4 |
| `0xFFFF` | Giá trị checksum được truyền đi; trong trường hợp phép tính bù một cho kết quả 0, giá trị 0 được mã hóa thành toàn bit 1 |

Do đó, khi Wireshark hiển thị UDP checksum bằng 0 trong một packet IPv4, không nên diễn giải nó là “checksum đúng bằng 0” hoặc “checksum hợp lệ”. Cách hiểu chính xác là **checksum không được sử dụng**.

## 3. Vì sao kết quả checksum bằng 0 được truyền thành `0xFFFF`?

UDP dùng phép cộng bù một 16 bit (*one's-complement sum*) để tính checksum. Trong phép tính này, kết quả cuối được đảo bit. Có một trường hợp đặc biệt khi kết quả sau phép tính là toàn bit 0 (`0x0000`).

Nếu bên gửi ghi trực tiếp `0x0000`, đầu nhận sẽ hiểu nhầm rằng bên gửi đã chọn bỏ checksum. Vì vậy, UDP/IPv4 quy định mã hóa kết quả tính bằng 0 thành `0xFFFF` trước khi ghi vào trường Checksum.

Quy tắc này tạo ra sự phân biệt không nhập nhằng:

- `0x0000`: checksum vắng mặt.
- `0xFFFF`: checksum có mặt, và có thể chính là cách mã hóa kết quả phép tính bằng 0.

`0xFFFF` không phải giá trị báo lỗi. Nó là một giá trị checksum hợp lệ trên dây.

## 4. UDP checksum tính trên những phần nào?

Khi checksum được sử dụng, phép tính bao gồm ba phần theo thứ tự:

1. IPv4 pseudo-header.
2. UDP header, với trường Checksum tạm đặt bằng 0 trong lúc tính.
3. Toàn bộ UDP data.

IPv4 pseudo-header dài 12 byte:

| Trường pseudo-header | Kích thước | Nội dung |
|---|---:|---|
| Source Address | 4 byte | Địa chỉ IPv4 nguồn |
| Destination Address | 4 byte | Địa chỉ IPv4 đích |
| Zero | 1 byte | Byte dành riêng, đặt bằng 0 |
| Protocol | 1 byte | Giá trị 17 cho UDP |
| UDP Length | 2 byte | Độ dài UDP header cộng UDP data |

~~~text
  +-------------------------------+
  |       IPv4 Source Address     | 4 byte
  +-------------------------------+
  |     IPv4 Destination Address | 4 byte
  +---------------+---------------+
  |     Zero      |   Protocol    | 1 + 1 byte
  +-------------------------------+
  |           UDP Length          | 2 byte
  +-------------------------------+
~~~

Pseudo-header giúp checksum gắn datagram UDP với địa chỉ nguồn, địa chỉ đích, giao thức và độ dài tương ứng. Nó hỗ trợ phát hiện một số lỗi như datagram bị chuyển đến ngữ cảnh địa chỉ không phù hợp hoặc trường liên quan đến độ dài bị thay đổi mà checksum không được cập nhật.

Pseudo-header không phải một header bổ sung được gửi trên mạng. Khi nhận packet, UDP lấy các giá trị cần thiết từ IPv4 header để dựng lại pseudo-header cho phép kiểm tra.

## 5. Thuật toán tính UDP checksum

Quy trình tính checksum khi bên gửi chọn sử dụng nó:

1. Dựng IPv4 pseudo-header từ địa chỉ nguồn, đích, Protocol và UDP Length.
2. Tạo UDP header; tạm đặt trường Checksum bằng 0.
3. Ghép UDP header và UDP data sau pseudo-header.
4. Nếu tổng số byte lẻ, thêm một byte 0 ở cuối chỉ để tính checksum.
5. Chia chuỗi byte thành các từ 16 bit theo thứ tự byte mạng.
6. Cộng các từ bằng phép cộng bù một 16 bit; bit nhớ vượt quá 16 bit được gấp vòng về phần thấp.
7. Đảo bit tổng cuối để thu được checksum.
8. Nếu kết quả là `0x0000`, ghi `0xFFFF` vào trường Checksum; các kết quả khác được ghi nguyên giá trị.

Công thức khái quát:

\[
Checksum = \sim \operatorname{One'sComplementSum}_{16}
(PseudoHeader + UDPHeader + Data)
\]

Ký hiệu `~` biểu thị đảo bit. Khi tính, trường Checksum trong UDP header phải bằng 0. Byte đệm nếu cần không được truyền như một phần của datagram và không làm tăng UDP Length.

Ở đầu nhận, nếu trường Checksum khác 0, UDP tính lại trên pseudo-header, UDP header, dữ liệu và checksum đã nhận. Tổng bù một sau khi gấp bit nhớ phải là `0xFFFF` để datagram vượt qua kiểm tra. Nếu trường Checksum bằng 0 trong IPv4, đầu nhận hiểu rằng checksum không được cung cấp và bỏ qua bước xác minh UDP checksum.

## 6. Ví dụ đọc một UDP datagram IPv4

Giả sử một máy gửi UDP datagram:

~~~text
IPv4 source:      192.0.2.10
IPv4 destination: 198.51.100.20
Protocol:         17 (UDP)
UDP source port:  53000
UDP dest port:    9000
UDP Length:       28 bytes
UDP Checksum:     0x0000
UDP data:         20 bytes
~~~

UDP Length 28 byte gồm 8 byte header và 20 byte dữ liệu. Checksum bằng `0x0000` cho biết bên gửi đã bỏ kiểm tra UDP checksum theo cơ chế IPv4.

Từ packet này có thể kết luận:

- Datagram có UDP header dài 8 byte và payload dài 20 byte.
- Giao thức IP bên ngoài là UDP (Protocol 17).
- UDP checksum không được cung cấp.
- Không thể dựa vào UDP checksum để xác minh tính toàn vẹn của UDP header, payload và pseudo-header.

Không thể kết luận rằng payload chắc chắn không bị lỗi. Các cơ chế khác như kiểm tra ở liên kết Ethernet, checksum IPv4 header hoặc kiểm tra ở tầng ứng dụng có thể vẫn tồn tại, nhưng chúng có phạm vi bảo vệ khác nhau.

## 7. Phân biệt UDP checksum với IPv4 header checksum

IPv4 có trường Header Checksum riêng, chỉ kiểm tra IPv4 header. UDP checksum kiểm tra pseudo-header, UDP header và UDP data. Hai trường checksum có phạm vi khác nhau:

| Đặc điểm | IPv4 Header Checksum | UDP Checksum |
|---|---|---|
| Vị trí | IPv4 header | UDP header |
| Độ dài | 16 bit | 16 bit |
| Phạm vi | Chỉ IPv4 header | Pseudo-header + UDP header + UDP data |
| Kiểm tra payload ứng dụng | Không | Có, nếu checksum được sử dụng |
| Có thể bằng 0 theo ý nghĩa bỏ checksum? | Không theo quy ước UDP/IPv4 | Có, `0x0000` biểu thị không dùng checksum |
| Router cập nhật khi TTL thay đổi? | Có, vì TTL thuộc IPv4 header | Không, vì TTL không nằm trong UDP pseudo-header |

Router giảm TTL của IPv4 packet phải cập nhật IPv4 Header Checksum. Việc giảm TTL không làm thay đổi UDP checksum vì TTL không tham gia pseudo-header. Ngược lại, nếu NAT thay đổi địa chỉ IP nguồn/đích hoặc cổng UDP, checksum UDP đang được sử dụng cần được cập nhật vì các giá trị đó tham gia phép tính.

## 8. NAT xử lý UDP checksum bằng 0 như thế nào?

NAT thường thay đổi địa chỉ IP và có thể thay đổi cả cổng UDP. Những trường này có liên quan đến checksum UDP:

- Địa chỉ IP nguồn và đích thuộc pseudo-header.
- Source Port và Destination Port thuộc UDP header.
- UDP Length thuộc UDP header và pseudo-header.

Nếu datagram UDP/IPv4 có checksum khác 0, NAT phải cập nhật checksum để phản ánh các trường mới. Thiết bị có thể tính lại checksum hoặc dùng phép cập nhật gia tăng phù hợp.

Nếu trường UDP Checksum bằng 0, datagram đang sử dụng chế độ bỏ checksum của IPv4. NAT có thể giữ giá trị 0 khi dịch địa chỉ/cổng; nó không cần tạo một checksum mới chỉ vì đã thay đổi các trường đó. Các quy tắc và hành vi cụ thể vẫn cần tuân thủ giao thức và thiết bị NAT đang sử dụng.

Đây là một khác biệt quan trọng khi phân tích packet ở hai phía NAT: địa chỉ IP và cổng có thể khác nhau, trong khi UDP Checksum vẫn bằng 0 ở cả hai phía.

## 9. Vì sao IPv4 cho phép bỏ UDP checksum?

UDP được thiết kế như một transport protocol đơn giản, giữ ranh giới datagram và không tích hợp cơ chế ACK hoặc retransmission. Trong một số môi trường IPv4, ứng dụng hoặc hệ thống có thể chọn bỏ UDP checksum để giảm chi phí tính toán. Đây là lựa chọn tùy trường hợp, không phải khuyến nghị mặc định cho mọi ứng dụng.

Khi bỏ checksum, cần hiểu các đánh đổi:

- Đầu nhận không phát hiện được nhiều dạng hỏng dữ liệu mà UDP checksum có thể bắt được.
- Packet có thể được giao lên ứng dụng dù payload bị thay đổi do lỗi trên đường truyền mà các lớp khác không phát hiện.
- Ứng dụng phải có cơ chế kiểm tra tính toàn vẹn riêng nếu nội dung cần được bảo vệ.
- Không có checksum cũng không làm UDP trở thành giao thức tin cậy; UDP vốn không bảo đảm truyền lại hoặc thứ tự.

Với ứng dụng truyền dữ liệu quan trọng, việc dùng checksum UDP thường là lựa chọn an toàn hơn. Nếu cần bảo vệ chống sửa đổi có chủ đích, checksum 16 bit không đủ; cần cơ chế xác thực mật mã như TLS, DTLS hoặc giao thức bảo mật phù hợp.

## 10. So sánh UDP/IPv4 và UDP/IPv6

Quy tắc checksum khác nhau rõ rệt giữa hai phiên bản IP:

| Nội dung | UDP trên IPv4 | UDP trên IPv6 |
|---|---|---|
| UDP checksum | Có thể bỏ bằng trường `0x0000` | Bắt buộc trong trường hợp thông thường |
| Pseudo-header | Địa chỉ IPv4 nguồn/đích, Zero, Protocol, UDP Length | Địa chỉ IPv6 nguồn/đích, Upper-Layer Packet Length và Next Header |
| Trường Checksum bằng 0 | Biểu thị không sử dụng checksum | Không hợp lệ trong hoạt động UDP/IPv6 thông thường |
| Ngoại lệ checksum bằng 0 | Là quy ước chuẩn của UDP/IPv4 | Chỉ có một số chế độ tunnel chuyên biệt được tiêu chuẩn cho phép với điều kiện chặt chẽ |

IPv6 yêu cầu UDP checksum để bảo vệ tính toàn vẹn của datagram và pseudo-header. Có ngoại lệ được chuẩn hóa cho một số tunnel UDP/IPv6 chuyên biệt, nhưng chúng cần đáp ứng các điều kiện cụ thể về encapsulation và kiểm tra lỗi ở lớp khác. Không nên suy rộng ngoại lệ tunnel thành quy tắc chung cho ứng dụng UDP/IPv6.

Vì vậy, nếu Wireshark hiển thị UDP checksum bằng 0, trước tiên hãy xác định packet đang dùng IPv4 hay IPv6. Với UDP/IPv4, giá trị 0 biểu thị checksum bị bỏ qua. Với UDP/IPv6 thông thường, checksum bằng 0 là dấu hiệu bất thường cần điều tra, trừ khi đang dùng một cơ chế tunnel thuộc ngoại lệ được tiêu chuẩn cho phép.

## 11. UDP checksum bằng 0 có đồng nghĩa packet không được bảo vệ không?

Không thể kết luận tuyệt đối như vậy. Nó chỉ cho biết **UDP checksum không bảo vệ datagram đó**. Packet vẫn có thể được kiểm tra bởi các cơ chế khác:

- Ethernet FCS có thể phát hiện một số lỗi trên một chặng liên kết Ethernet.
- IPv4 Header Checksum bảo vệ IPv4 header, không bảo vệ UDP payload.
- Ứng dụng có thể dùng checksum, hash hoặc mã xác thực riêng cho nội dung.
- TLS/DTLS hoặc một giao thức bảo mật khác có thể bảo vệ tính toàn vẹn và xác thực ở tầng cao hơn.

Tuy nhiên, các cơ chế này không thay thế lẫn nhau. Ethernet FCS thường được kiểm tra và loại bỏ ở từng chặng liên kết; nó không tạo bảo đảm end-to-end cho nội dung ứng dụng. IPv4 Header Checksum chỉ bao phủ header IP. Hash không có khóa có thể phát hiện thay đổi nhưng không tự xác thực nguồn dữ liệu. TLS/DTLS cung cấp bảo vệ mật mã theo mô hình bảo mật của chúng.

## 12. Quan sát UDP checksum bằng Wireshark

Chọn packet UDP trong Wireshark, mở **User Datagram Protocol** và xem trường `Checksum`. Có thể gặp các trạng thái như:

- `0x0000`: checksum không được sử dụng trong UDP/IPv4.
- `Good`: Wireshark xác minh checksum hợp lệ theo dữ liệu capture.
- `Bad`: checksum không khớp với phép tính mà Wireshark thực hiện.
- `Unverified` hoặc trạng thái tương tự: công cụ không có đủ dữ liệu hoặc không thực hiện xác minh.

Tên và cách hiển thị trạng thái phụ thuộc phiên bản Wireshark và vị trí bắt gói.

Một số display filter hữu ích:

~~~text
# UDP traffic
udp

# Trường checksum UDP
udp.checksum

# UDP checksum bằng 0
udp.checksum == 0

# UDP datagram có độ dài lớn hơn header cơ sở
udp.length > 8

# Chỉ UDP trên IPv4
ip && udp

# UDP trên IPv6
ipv6 && udp
~~~

Khi thấy checksum bằng 0, kiểm tra IP version trước. Nếu là IPv4, giá trị 0 biểu thị checksum bị bỏ qua. Nếu là IPv6 thông thường, cần kiểm tra ngoại lệ tunnel, cách capture và packet có thực sự được tạo đúng hay không.

### Cẩn thận với checksum offload

Ở máy gửi, card mạng có thể được giao tính checksum sau khi hệ điều hành hoặc công cụ capture quan sát packet. Vì vậy, Wireshark đôi khi hiển thị checksum chưa hoàn tất hoặc cảnh báo sai checksum trong bản capture cục bộ. Đây là hiện tượng checksum offload.

Nếu thấy `Bad` ở capture phía gửi:

1. Kiểm tra packet có được bắt trước khi card mạng tính checksum không.
2. Đối chiếu với capture ở máy nhận hoặc thiết bị trung gian.
3. Xem card mạng có bật UDP checksum offload không.
4. Xác minh packet thực tế trên đường truyền trước khi kết luận dữ liệu bị hỏng.

Checksum bằng 0 theo quy ước UDP/IPv4 khác hoàn toàn với checksum sai do offload hoặc dữ liệu bị hỏng.

## 13. Thu packet bằng tcpdump

Có thể dùng tcpdump để thu và xem UDP datagram:

~~~bash
# Thu UDP trên giao diện cần quan sát
sudo tcpdump -ni eth0 -s 0 -w udp-checksum.pcap 'udp'

# Hiển thị packet với thông tin chi tiết
tcpdump -nn -vv -r udp-checksum.pcap
~~~

Thay `eth0` bằng giao diện thực tế. Để kiểm tra chính xác trường checksum, mở file pcap bằng Wireshark và xem phần UDP header. Tcpdump có thể không trình bày mọi trường theo cách trực quan như Wireshark.

## 14. Checklist chẩn đoán khi thấy checksum bằng 0

Khi kiểm tra một packet có UDP checksum 0, hãy đi theo thứ tự:

1. **Xác định IP version:** xem packet là IPv4 hay IPv6.
2. **Đọc đúng trường UDP:** xác nhận giá trị nằm ở UDP Checksum, không phải IPv4 Header Checksum.
3. **Kiểm tra UDP Length:** độ dài phải ít nhất 8 byte và phù hợp với UDP datagram được mang trong IP packet.
4. **Xác định vị trí capture:** packet được bắt tại máy gửi, máy nhận, router hay sau NAT?
5. **Kiểm tra NAT:** nếu địa chỉ/cổng thay đổi, xem checksum ban đầu có bằng 0 hay đang được cập nhật.
6. **Xem ứng dụng:** xác định ứng dụng hoặc stack có chủ ý tắt checksum UDP trên IPv4 không.
7. **Đánh giá yêu cầu toàn vẹn:** nếu payload quan trọng, xác định ứng dụng có cơ chế kiểm tra hoặc bảo mật riêng không.
8. **Đối chiếu IPv6:** nếu packet là UDP/IPv6 thông thường, điều tra vì checksum 0 không được phép theo quy tắc chung.

Không nên kết luận packet bị hỏng chỉ vì UDP checksum bằng 0 trong IPv4. Cũng không nên coi datagram được bảo vệ đầy đủ chỉ vì IPv4 Header Checksum hợp lệ.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| UDP checksum bằng 0 nghĩa là phép tính ra checksum hợp lệ bằng 0 | Trong UDP/IPv4, `0x0000` biểu thị bên gửi bỏ checksum. |
| `0xFFFF` luôn báo checksum lỗi | Đây là giá trị checksum có mặt và cũng là cách mã hóa kết quả tính bằng 0. |
| IPv4 Header Checksum bảo vệ UDP payload | Nó chỉ bảo vệ IPv4 header. |
| UDP/IPv6 cũng được phép bỏ checksum như IPv4 | UDP/IPv6 bắt buộc checksum trong hoạt động thông thường, ngoại trừ một số tunnel chuyên biệt. |
| NAT phải tạo checksum mới khi trường ban đầu bằng 0 | Với UDP/IPv4 đã bỏ checksum, NAT có thể giữ trường 0 khi dịch địa chỉ/cổng. |
| Checksum bằng 0 nghĩa datagram không thể bị lỗi | Nó chỉ bỏ cơ chế kiểm tra UDP; các lỗi khác vẫn có thể xảy ra. |
| Ethernet FCS thay thế UDP checksum end-to-end | FCS bảo vệ một chặng liên kết, không tạo bảo đảm end-to-end cho UDP payload. |
| Checksum là cơ chế xác thực chống giả mạo | UDP checksum không phải mã xác thực mật mã. |

## 16. Tự kiểm tra

1. **UDP/IPv4 có Checksum = `0x0000`.** Bên gửi không sử dụng UDP checksum; đầu nhận không xác minh datagram bằng trường này.
2. **Phép tính UDP checksum cho kết quả `0x0000`.** Bên gửi truyền `0xFFFF` để biểu thị checksum có mặt với kết quả đặc biệt đó.
3. **UDP/IPv4 có Checksum = `0xFFFF`.** Không được coi đây là trạng thái bỏ checksum; đầu nhận thực hiện xác minh như checksum được cung cấp.
4. **NAT thay địa chỉ nguồn của datagram có UDP checksum khác 0.** NAT phải cập nhật checksum vì địa chỉ nguồn nằm trong pseudo-header.
5. **NAT dịch địa chỉ của datagram UDP/IPv4 có checksum bằng 0.** Có thể giữ trường checksum ở 0 theo chế độ bỏ checksum.
6. **UDP/IPv6 thông thường có Checksum = 0.** Đây là dấu hiệu bất thường; cần kiểm tra ngoại lệ tunnel chuyên biệt và tính hợp lệ của packet.
7. **Wireshark báo checksum sai ở capture máy gửi.** Kiểm tra checksum offload và đối chiếu capture phía nhận trước khi kết luận packet thực tế sai.
8. **IPv4 Header Checksum hợp lệ nhưng UDP checksum bằng 0.** Chỉ có thể kết luận IPv4 header đã vượt qua kiểm tra checksum; UDP payload không được UDP checksum bảo vệ.

Điểm cốt lõi là phải phân biệt **checksum vắng mặt** với **checksum có giá trị bằng 0 sau phép tính**. Trong UDP/IPv4, `0x0000` mang nghĩa đặc biệt là không sử dụng checksum, còn kết quả phép tính bằng 0 được mã hóa thành `0xFFFF`. Khi phân tích packet, hãy xác định IP version, đọc đúng trường UDP Checksum, kiểm tra pseudo-header và xem vị trí capture trước khi kết luận về tính toàn vẹn của datagram.
