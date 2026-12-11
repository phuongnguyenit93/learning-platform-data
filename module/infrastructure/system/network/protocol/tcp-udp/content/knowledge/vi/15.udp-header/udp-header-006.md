# Yêu cầu checksum trong IPv6 và phạm vi ngoại lệ chuyên biệt

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao UDP checksum là bắt buộc trong IPv6 theo quy tắc thông thường.
- Xác định các thành phần của IPv6 pseudo-header được đưa vào phép tính checksum UDP.
- Mô tả cách tính checksum, cách xử lý payload có số byte lẻ và ý nghĩa của giá trị checksum bằng 0.
- Phân biệt quy tắc checksum UDP của IPv4 và IPv6.
- Giải thích ngoại lệ zero-checksum rất hẹp dành cho một số giao thức tunnel UDP được thiết kế và cấu hình chuyên biệt.
- Kiểm tra checksum trong Wireshark và tránh kết luận sai do checksum offload hoặc vị trí bắt gói.

## 1. Vì sao IPv6 yêu cầu UDP checksum?

UDP có header ngắn và không thiết lập kết nối. Header UDP gồm cổng nguồn, cổng đích, độ dài và checksum. Trong IPv4, checksum UDP có thể được đặt bằng 0 để biểu thị rằng sender không cung cấp checksum. Với IPv6, quy tắc thông thường khác: **UDP checksum phải được tính và gửi**, và receiver phải kiểm tra checksum trước khi giao datagram lên ứng dụng.

IPv6 không có checksum trong header IP cơ bản. Vì vậy, checksum UDP cung cấp một phép kiểm tra end-to-end cho header UDP và dữ liệu UDP, đồng thời ràng buộc datagram với địa chỉ IP nguồn, địa chỉ IP đích và giao thức tầng trên thông qua pseudo-header.

Checksum giúp phát hiện một số dạng hỏng dữ liệu hoặc lỗi giao nhận, chẳng hạn bit bị thay đổi, datagram bị chuyển nhầm địa chỉ hoặc thông tin giao thức không khớp. Nó không sửa lỗi, không bảo đảm datagram sẽ đến nơi và không phải cơ chế xác thực hay mã hóa.

| Thành phần | Có checksum riêng? | Vai trò liên quan |
|---|---|---|
| IPv6 base header | Không | Không có header checksum như IPv4. |
| UDP header | Nằm trong phép tính UDP checksum | Bảo vệ các trường UDP cùng payload. |
| UDP payload | Nằm trong phép tính UDP checksum | Phát hiện thay đổi dữ liệu trong quá trình truyền. |
| IPv6 pseudo-header | Nằm trong phép tính UDP checksum | Ràng buộc checksum với địa chỉ nguồn/đích, độ dài và Next Header. |

## 2. IPv6 pseudo-header gồm những gì?

Khi tính UDP checksum trong IPv6, sender không chỉ tính trên UDP header và payload. Nó còn tính trên một cấu trúc logic gọi là **pseudo-header**. Pseudo-header không được gửi như một header riêng trong packet; nó chỉ được dùng làm đầu vào cho phép tính checksum.

IPv6 pseudo-header cho UDP gồm:

1. Địa chỉ IPv6 nguồn: 128 bit.
2. Địa chỉ IPv6 đích cuối cùng: 128 bit.
3. Upper-Layer Packet Length: 32 bit, là độ dài UDP header cộng UDP payload.
4. Ba byte bằng 0.
5. Next Header: 8 bit, mang giá trị 17 để chỉ UDP.

~~~text
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |                                                               |
  +                                                               +
  |                 IPv6 Source Address (128 bits)                |
  +                                                               +
  |                                                               |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |                                                               |
  +                                                               +
  |              IPv6 Destination Address (128 bits)              |
  +                                                               +
  |                                                               |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |             Upper-Layer Packet Length (32 bits)               |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |                 Zero (24 bits)                | Next Header   |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
~~~

Đối với UDP, Next Header trong pseudo-header là 17. Nếu IPv6 có extension headers, độ dài pseudo-header vẫn là độ dài UDP header cộng UDP payload; không cộng độ dài các extension headers đứng trước UDP. Nếu có Routing Header, phép tính dùng địa chỉ đích cuối cùng theo quy tắc IPv6, không nhất thiết là địa chỉ đích trung gian đang xuất hiện trong base header tại một chặng.

Pseudo-header giúp receiver phát hiện một số lỗi mà chỉ checksum trên UDP header và payload không thể phát hiện, ví dụ datagram bị giao nhầm địa chỉ đích hoặc nhầm giao thức tầng trên.

## 3. Cách tính UDP checksum

UDP checksum dùng phép cộng bù một (one's-complement sum) trên các từ 16 bit của:

- IPv6 pseudo-header.
- UDP header, trong đó trường Checksum được đặt bằng 0 khi tính.
- UDP payload.

Sau khi cộng các từ 16 bit với phép cộng bù một (carry từ bit cao được cộng vòng trở lại bit thấp), lấy bù một của kết quả. Giá trị thu được được ghi vào trường Checksum của UDP header.

Nếu tổng dữ liệu có số byte lẻ, byte cuối được thêm một byte 0 ở cuối chỉ để tính checksum. Byte đệm này không được truyền như một phần UDP payload và không làm thay đổi UDP Length.

Ví dụ minh họa quy trình:

1. Xây dựng pseudo-header từ địa chỉ IPv6 nguồn/đích, độ dài UDP và Next Header = 17.
2. Đặt trường Checksum trong UDP header bằng 0.
3. Nối pseudo-header, UDP header và payload thành chuỗi byte tính checksum.
4. Chia chuỗi thành các từ 16 bit theo thứ tự byte mạng; nếu byte cuối lẻ, thêm byte 0 ở cuối.
5. Cộng các từ bằng phép cộng bù một.
6. Lấy bù một của tổng và ghi vào trường Checksum.

Receiver thực hiện phép kiểm tra tương ứng trên pseudo-header, UDP header và payload nhận được. Nếu kết quả không hợp lệ, datagram bị loại bỏ; UDP không yêu cầu gửi ACK hay truyền lại datagram đó.

### Trường hợp kết quả phép tính bằng 0

Nếu kết quả checksum tính được là 0, sender truyền giá trị `0xFFFF` trong trường Checksum. Giá trị 0 trong trường checksum UDP IPv6 được dành để biểu thị chế độ không có checksum trong các ngoại lệ tunnel được cho phép; vì vậy, giá trị checksum hợp lệ được tính ra bằng 0 phải được biểu diễn bằng toàn bit 1.

## 4. Quy tắc UDP checksum: IPv4 và IPv6

| Quy tắc | UDP trên IPv4 | UDP trên IPv6 |
|---|---|---|
| Có checksum | Có thể dùng checksum hoặc bỏ checksum | Bắt buộc theo quy tắc thông thường |
| Trường Checksum bằng 0 | Biểu thị sender không dùng checksum UDP | Không hợp lệ trong UDP IPv6 thông thường; chỉ được dùng trong ngoại lệ tunnel chuyên biệt được cho phép |
| Pseudo-header | Địa chỉ IPv4 nguồn/đích, protocol và UDP length | Địa chỉ IPv6 nguồn/đích, upper-layer length và Next Header |
| IPv6 base header checksum | Không áp dụng | IPv6 không có header checksum; UDP checksum vẫn bảo vệ datagram end-to-end |

Không được lấy thói quen triển khai UDP/IPv4 rồi áp dụng nguyên xi cho IPv6. Một ứng dụng UDP thông thường chạy trên IPv6 phải tính checksum. Nếu packet UDP/IPv6 có trường Checksum bằng 0 mà không thuộc chế độ tunnel được cho phép, receiver phải xem đó là lỗi và loại bỏ datagram.

## 5. UDP Length và IPv6 jumbogram

Trường UDP Length dài 16 bit và thông thường chứa tổng số byte của UDP header cộng UDP payload. Giá trị tối thiểu là 8 byte, tương ứng UDP header không có payload.

IPv6 hỗ trợ jumbogram thông qua Jumbo Payload option trong Hop-by-Hop Options header, cho phép IPv6 payload lớn hơn 65.535 byte. Trong trường hợp UDP chạy bên trong IPv6 jumbogram, trường UDP Length được đặt bằng 0 theo quy tắc đặc biệt; độ dài thực tế của UDP datagram được lấy từ ngữ cảnh Jumbo Payload của IPv6 và được dùng trong pseudo-header/checksum theo quy định.

Đây là trường hợp đặc biệt. Với datagram UDP thông thường, UDP Length khác 0 và bằng độ dài UDP header cộng payload. Không được hiểu UDP Length bằng 0 trong IPv6 là cách bỏ checksum; đó là quy tắc mã hóa độ dài cho jumbogram, còn yêu cầu checksum UDP vẫn áp dụng.

## 6. Ngoại lệ zero-checksum cho UDP tunnel trong IPv6

IPv6 có một ngoại lệ hẹp cho một số giao thức **UDP tunnel** được thiết kế để sử dụng chế độ checksum bằng 0. Ngoại lệ này được quy định trong RFC 6935 và khung yêu cầu áp dụng trong RFC 6936. Nó không phải quyền tùy ý để mọi ứng dụng UDP bỏ checksum nhằm giảm chi phí CPU.

Một tunnel encapsulation có thể mang một packet bên trong một UDP datagram bên ngoài. Một số thiết kế tunnel chuyên biệt có thể có cơ chế kiểm tra lỗi hoặc bảo vệ tính toàn vẹn ở lớp khác, hoặc có lý do kỹ thuật đã được đánh giá để không dùng UDP checksum bên ngoài. RFC 6935/6936 đặt điều kiện chặt chẽ cho việc sử dụng chế độ này nhằm hạn chế nguy cơ datagram bị hỏng hoặc chuyển nhầm mà không bị phát hiện.

Các nguyên tắc cần nhớ:

- Chỉ giao thức tunnel được thiết kế và triển khai theo các yêu cầu áp dụng mới được dùng zero-checksum mode trên IPv6.
- Sender và receiver phải được cấu hình/triển khai nhất quán để nhận diện đúng tunnel và chế độ checksum được phép.
- Receiver không được coi mọi UDP/IPv6 có checksum 0 là hợp lệ; datagram phải thuộc đúng trường hợp ngoại lệ được hỗ trợ.
- Việc dùng ngoại lệ phải đánh giá rủi ro lỗi bit, lỗi định tuyến, thay đổi địa chỉ và các cơ chế phát hiện lỗi ở lớp khác.
- Ứng dụng UDP thông thường, DNS, game, telemetry hoặc giao thức request/response không thể tự ý đặt checksum bằng 0 chỉ vì muốn tiết kiệm vài phép tính.

RFC 6935/6936 xác định phạm vi và điều kiện của ngoại lệ. Khi triển khai một tunnel cụ thể, cần tuân theo đặc tả tunnel và tài liệu hệ điều hành/thiết bị đang dùng; không suy ra rằng chỉ cần dùng UDP encapsulation là đương nhiên được phép bỏ checksum.

## 7. Vì sao ngoại lệ phải được giới hạn?

Checksum UDP IPv6 bảo vệ cả địa chỉ và dữ liệu của datagram. Nếu bỏ checksum mà không có cơ chế thay thế phù hợp, một số lỗi có thể đi qua mà không được phát hiện ở tầng UDP:

- Bit trong payload bị thay đổi nhưng vẫn được giao lên tunnel/application.
- Header hoặc địa chỉ bị hỏng theo cách khiến packet bị xử lý sai.
- Datagram bị chuyển nhầm đến một endpoint hoặc luồng khác.
- Lỗi trong đường truyền hoặc thiết bị trung gian không được phát hiện bởi checksum UDP.

FCS ở tầng liên kết có thể phát hiện lỗi trên một liên kết cụ thể, nhưng không thay thế hoàn toàn checksum end-to-end qua nhiều chặng, vì frame được tháo và đóng lại ở các router. Tương tự, checksum của packet bên trong tunnel không nhất thiết bảo vệ đầy đủ header UDP/IP bên ngoài.

Checksum cũng không phải bảo vệ chống tấn công chủ động. Kẻ tấn công có thể sửa payload và tính lại checksum. Nếu cần xác thực nguồn hoặc bảo vệ chống sửa đổi có chủ đích, hãy dùng cơ chế mật mã như IPsec hoặc TLS phù hợp với kiến trúc; không dựa vào checksum.

## 8. Ví dụ đọc hai packet UDP/IPv6

Giả sử Wireshark hiển thị hai datagram sau:

| Thuộc tính | Packet A | Packet B |
|---|---|---|
| IP version | IPv6 | IPv6 |
| Next upper-layer protocol | UDP (17) | UDP (17) |
| UDP Length | 120 byte | 120 byte |
| UDP Checksum | `0xA73C` | `0x0000` |
| Loại lưu lượng | UDP ứng dụng thông thường | Được khai báo là UDP tunnel zero-checksum mode |

Diễn giải:

- Packet A có checksum khác 0. Receiver tính lại checksum bằng IPv6 pseudo-header, UDP header và payload để kiểm tra.
- Packet B có checksum bằng 0. Với UDP/IPv6 thông thường, packet này không hợp lệ. Chỉ khi packet thuộc một tunnel được triển khai rõ ràng theo ngoại lệ RFC 6935/6936 và receiver cho phép đúng chế độ đó, zero checksum mới có thể được chấp nhận.
- Không thể chỉ nhìn số cổng hoặc payload trông giống tunnel rồi tự kết luận packet B được miễn checksum. Cần biết cấu hình, giao thức tunnel và chính sách receiver.

## 9. Đọc UDP checksum trong Wireshark

Trong Wireshark, chọn packet và mở **Internet Protocol Version 6** rồi **User Datagram Protocol**. Các trường nên kiểm tra:

- Source Address và Destination Address của IPv6.
- Next Header/extension headers để xác định UDP là upper-layer protocol.
- UDP Source Port và Destination Port.
- UDP Length.
- UDP Checksum và trạng thái kiểm tra checksum nếu Wireshark có thể xác minh.

Display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `ipv6 && udp` | Hiển thị UDP chạy trên IPv6. |
| `udp.checksum == 0` | Tìm UDP packet có trường checksum bằng 0. |
| `udp.checksum.status == 0` | Tìm packet mà Wireshark đánh dấu checksum không hợp lệ trong các phiên bản hỗ trợ trường này. |
| `udp.length < 8` | Tìm giá trị UDP Length nhỏ hơn kích thước header tối thiểu; cần lưu ý jumbogram có quy tắc riêng. |
| `udp.port == 4789` | Ví dụ lọc cổng UDP thường dùng cho VXLAN; việc khớp cổng không tự chứng minh zero-checksum mode hợp lệ. |

Tên field và giá trị trạng thái checksum có thể thay đổi theo phiên bản Wireshark. Nếu filter không được nhận diện, chọn packet và xem trường Checksum trực tiếp trong cây UDP.

### Cẩn thận với checksum offload

Khi capture ngay trên máy gửi, NIC có thể chưa tính checksum cuối cùng tại thời điểm packet capture nhìn thấy packet. Wireshark có thể đánh dấu checksum là sai dù packet được card mạng hoàn thiện trước khi truyền lên dây. Đây là hiện tượng checksum offload.

Để xác minh:

1. So sánh capture tại máy gửi với capture tại máy nhận hoặc điểm quan sát khác trên đường truyền.
2. Kiểm tra trạng thái checksum offload của NIC và driver.
3. Xem Wireshark có báo checksum chưa được xác minh hay chỉ báo checksum không hợp lệ.
4. Trong môi trường kiểm thử, có thể tạm tắt offload để so sánh, nhưng không thay đổi cấu hình production khi chưa đánh giá tác động.

Nếu trường checksum thực sự bằng 0 trong một packet UDP/IPv6 thông thường, đó là vấn đề khác với checksum offload chưa hoàn tất: zero checksum có ý nghĩa giao thức riêng và chỉ hợp lệ trong ngoại lệ được cho phép.

## 10. Quy trình chẩn đoán UDP/IPv6 checksum

Khi ứng dụng UDP/IPv6 không nhận được datagram hoặc receiver báo checksum error, hãy kiểm tra theo trình tự:

1. Xác định packet thực sự là IPv6 và upper-layer protocol là UDP.
2. Ghi địa chỉ nguồn/đích, cổng nguồn/đích, UDP Length và Checksum.
3. Nếu checksum bằng 0, xác định đây có phải tunnel zero-checksum mode được thiết kế và cấu hình theo RFC 6935/6936 hay không. Nếu không, packet không hợp lệ theo quy tắc thông thường.
4. Nếu checksum khác 0 nhưng bị đánh dấu sai, kiểm tra checksum offload và vị trí capture trước khi kết luận packet hỏng trên đường truyền.
5. Xem xét IPv6 extension headers, Routing Header hoặc jumbogram để xác định đúng độ dài và địa chỉ pseudo-header.
6. So sánh packet ở hai đầu để xác định lỗi xuất hiện trước hay sau điểm quan sát.
7. Nếu tunnel dùng zero checksum hợp lệ, kiểm tra các yêu cầu toàn vẹn và điều kiện vận hành của tunnel; không áp dụng ngoại lệ cho traffic UDP khác trên cùng máy.

## 11. Những nhầm lẫn thường gặp

- **“IPv6 không có header checksum nên UDP checksum cũng không cần.”** IPv6 bỏ checksum ở base header, nhưng UDP checksum vẫn bắt buộc theo quy tắc thông thường.
- **“UDP checksum bằng 0 có cùng ý nghĩa trên IPv4 và IPv6.”** Trên IPv4, 0 biểu thị checksum UDP không được dùng; trên IPv6, 0 không hợp lệ với UDP thông thường và chỉ được phép trong ngoại lệ tunnel chuyên biệt.
- **“Pseudo-header được truyền như một phần packet.”** Pseudo-header chỉ là dữ liệu logic đầu vào phép tính checksum, không phải header riêng trên dây.
- **“Checksum xác thực người gửi.”** Checksum phát hiện lỗi ngẫu nhiên; nó không chống giả mạo hoặc sửa đổi có chủ đích.
- **“Mọi UDP tunnel đều được bỏ checksum.”** Chỉ các trường hợp được thiết kế, triển khai và cấu hình theo yêu cầu ngoại lệ mới được dùng zero-checksum mode.
- **“Wireshark báo checksum sai là packet chắc chắn hỏng.”** Checksum offload có thể khiến capture ở sender hiển thị checksum chưa hoàn tất.
- **“UDP Length bằng 0 có nghĩa checksum bằng 0.”** Trong IPv6 jumbogram, UDP Length bằng 0 là quy tắc biểu diễn độ dài đặc biệt; checksum vẫn được yêu cầu.

## Ghi nhớ

UDP checksum là bắt buộc trong IPv6 theo quy tắc thông thường. Phép tính bao gồm IPv6 pseudo-header, UDP header và payload; pseudo-header ràng buộc datagram với địa chỉ nguồn/đích, độ dài upper-layer và Next Header = 17. Nếu checksum tính được bằng 0, sender ghi `0xFFFF`; trường checksum bằng 0 trong packet UDP/IPv6 chỉ được chấp nhận ở ngoại lệ tunnel chuyên biệt theo RFC 6935/6936. Ngoại lệ này không áp dụng cho UDP ứng dụng thông thường. Khi chẩn đoán, kiểm tra pseudo-header, extension headers, jumbogram, zero-checksum mode và checksum offload trước khi kết luận.
