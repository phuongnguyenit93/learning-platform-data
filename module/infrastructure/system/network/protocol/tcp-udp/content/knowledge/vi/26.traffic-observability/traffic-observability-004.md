# Wireshark: phân tích phiên và Follow TCP Stream

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta phân biệt TCP truyền luồng byte có kết nối và UDP chuyển các datagram độc lập, cùng những đánh đổi về thứ tự, độ tin cậy và độ trễ. Khi cần chẩn đoán một ứng dụng mạng, chỉ nhìn từng packet riêng lẻ thường chưa đủ. Ta cần xác định đúng phiên giao tiếp, theo dõi hai chiều lưu lượng, hiểu handshake và quá trình đóng TCP, rồi ghép dữ liệu theo cách mà ứng dụng nhìn thấy.

**Wireshark** là công cụ phân tích packet capture. Nó giải mã nhiều giao thức, hiển thị trường header, hỗ trợ lọc gói và cung cấp các chức năng như **Statistics → Conversations** và **Follow → TCP Stream**. Follow TCP Stream giúp xem luồng byte TCP đã được tái lắp ghép theo thứ tự, thuận tiện khi điều tra giao thức ứng dụng dạng văn bản hoặc kiểm tra dữ liệu trao đổi. Với UDP, Wireshark có Follow UDP Stream và vẫn giữ ranh giới từng datagram. Bài học này hướng dẫn quy trình bắt gói, tìm phiên, đọc luồng, phân tích dấu hiệu TCP/UDP và tránh những kết luận vượt quá bằng chứng trong capture.

## 1. Packet, flow, conversation và stream

Các khái niệm này liên quan nhưng không giống nhau:

| Khái niệm | Ý nghĩa khi phân tích |
|---|---|
| Packet | Một gói được bắt tại giao diện mạng, có thể gồm header liên kết, IP, TCP/UDP và payload. |
| Flow | Tập gói có chung đặc điểm nhận diện, thường dựa trên địa chỉ IP, cổng và giao thức. |
| Conversation | Nhóm lưu lượng giữa hai endpoint theo cách Wireshark thống kê, thường hiển thị số gói, byte và thời gian. |
| TCP stream | Luồng byte của một kết nối TCP, được xác định từ kết nối và tái lắp ghép theo sequence number. |
| UDP conversation/stream | Nhóm datagram giữa các endpoint; UDP không tạo luồng byte tin cậy như TCP. |

Một TCP connection thường được nhận diện bằng bộ năm giá trị (5-tuple): IP nguồn, cổng nguồn, IP đích, cổng đích và giao thức TCP. Hướng ngược lại có tuple đảo chiều nhưng thuộc cùng một kết nối. Một máy chủ có thể dùng cùng cổng dịch vụ cho nhiều kết nối, vì vậy chỉ lọc `tcp.port == 443` thường sẽ cho nhiều phiên khác nhau.

Wireshark gán chỉ số `tcp.stream` cho các luồng TCP trong capture đang mở. Chỉ số này hữu ích để lọc một kết nối cụ thể, nhưng không phải ID bền vững giữa các file capture khác nhau. Mở một capture khác có thể tạo thứ tự stream index khác.

## 2. Bắt gói đúng điểm và đúng giao diện

Trước khi phân tích, cần bắt được lưu lượng liên quan. Chọn giao diện mạng mà traffic thực sự đi qua:

- Ethernet hoặc Wi-Fi đang hoạt động nếu ứng dụng kết nối qua mạng vật lý.
- Loopback nếu client và server chạy trên cùng máy và giao tiếp qua `127.0.0.1` hoặc `::1`.
- Giao diện VPN hoặc tunnel nếu muốn xem lưu lượng tại điểm trước/sau khi được encapsulate.
- Giao diện bridge, container hoặc virtual switch phù hợp nếu ứng dụng chạy trong môi trường ảo hóa.

Nếu chọn sai giao diện, capture có thể không có packet nào dù ứng dụng vẫn hoạt động. Trên máy có nhiều adapter, hãy quan sát lưu lượng hoặc kiểm tra địa chỉ IP của endpoint để chọn đúng interface.

### 2.1. Capture filter và display filter

Wireshark có hai loại filter với cú pháp và thời điểm áp dụng khác nhau:

| Loại filter | Áp dụng khi nào? | Cú pháp ví dụ | Mục đích |
|---|---|---|---|
| Capture filter | Trước và trong khi bắt gói | `tcp port 443` | Giới hạn packet được ghi vào file capture. |
| Display filter | Sau khi packet đã được bắt | `tcp.port == 443` | Ẩn/hiện packet trong danh sách để phân tích. |

Ví dụ capture filter theo BPF:

```text
tcp port 443
udp port 53
host 192.0.2.20 and (tcp or udp)
```

Ví dụ display filter của Wireshark:

```text
tcp.port == 443
udp.port == 53
ip.addr == 192.0.2.20 && (tcp || udp)
```

Không dùng cú pháp display filter trong ô capture filter hoặc ngược lại. Nếu chưa chắc traffic dùng giao thức/cổng nào, có thể bắt trong thời gian ngắn với phạm vi phù hợp rồi lọc sau; capture quá rộng sẽ tạo file lớn và nhiều dữ liệu không liên quan.

### 2.2. Ghi file capture có kiểm soát

Trước khi bắt gói, xác định:

1. Giao diện và địa chỉ endpoint cần quan sát.
2. Thời gian bắt và điều kiện tái hiện lỗi.
3. Capture filter nếu biết chính xác phạm vi cần thu.
4. Dung lượng file và cách xoay vòng file nếu capture kéo dài.
5. Có cần giữ toàn bộ payload hay chỉ header để giảm dữ liệu nhạy cảm.

Packet capture có thể chứa cookie, token, thông tin cá nhân hoặc dữ liệu nghiệp vụ ở dạng rõ. Lưu file ở vị trí có quyền truy cập phù hợp, chia sẻ qua kênh được phép và xóa theo chính sách lưu trữ. Khi chỉ cần chẩn đoán handshake hoặc retransmission, thường không cần thu payload ứng dụng đầy đủ.

## 3. Đọc cửa sổ chính của Wireshark

Một packet trong Wireshark thường được xem qua ba vùng:

1. **Packet List:** danh sách gói, gồm số thứ tự, thời gian, nguồn, đích, giao thức, độ dài và thông tin tóm tắt.
2. **Packet Details:** cây phân cấp các header và trường đã giải mã, ví dụ Ethernet, IP, TCP/UDP và giao thức ứng dụng.
3. **Packet Bytes:** byte thô của packet, thường hiển thị ở dạng hexadecimal và ASCII.

Khi chọn một packet, mở rộng các lớp để xác nhận:

- IP nguồn và đích.
- TCP hay UDP, cổng nguồn và cổng đích.
- Độ dài header và payload.
- TCP flags, sequence number và acknowledgment number nếu là TCP.
- UDP Length và Checksum nếu là UDP.
- Wireshark có nhận diện được giao thức ứng dụng hay chỉ hiển thị payload chưa giải mã.

Có thể tùy chỉnh cột để hiển thị `tcp.stream`, `tcp.seq`, `tcp.ack`, `tcp.len`, `tcp.window_size_value` hoặc `udp.length`. Cột phù hợp giúp so sánh các packet liên tiếp mà không phải mở từng cây header.

## 4. Tìm một phiên trong danh sách packet

Bắt đầu bằng địa chỉ hoặc cổng liên quan. Ví dụ, lọc traffic TCP đến hoặc đi từ cổng 8080:

```text
tcp.port == 8080
```

Lọc UDP port 9000:

```text
udp.port == 9000
```

Nếu biết endpoint server:

```text
ip.addr == 203.0.113.20 && tcp.port == 8080
```

Nếu muốn chỉ xem dữ liệu TCP có payload:

```text
tcp.len > 0
```

Để xem packet mở kết nối TCP mới thường gặp:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
```

Filter này tìm SYN không kèm ACK, thường là SYN đầu tiên của handshake. Tuy nhiên, capture ở giữa phiên hoặc capture thiếu packet đầu có thể không hiển thị SYN đó.

### 4.1. Dùng Conversations

Mở **Statistics → Conversations**, sau đó chọn tab TCP hoặc UDP. Bảng này nhóm các endpoint và cung cấp thông tin như địa chỉ/cổng hai đầu, số packet, số byte và thời gian liên quan đến conversation.

Conversation list hữu ích để:

- Tìm endpoint trao đổi nhiều dữ liệu nhất.
- Xác định client và server dựa trên địa chỉ/cổng đã biết.
- So sánh lưu lượng hai chiều.
- Chọn một conversation rồi áp dụng filter để chỉ xem packet của nó.
- Phát hiện traffic bất thường, chẳng hạn một client gửi rất nhiều datagram đến một dịch vụ.

Conversation là thống kê từ những packet có trong capture. Nếu capture bắt đầu giữa phiên hoặc chỉ nhìn thấy một chiều, số liệu có thể thiếu. Không nên coi tổng byte trong bảng là tổng byte ứng dụng chắc chắn đã xử lý; packet có thể bị retransmit, bị loại bỏ ở tầng khác hoặc không đến được tiến trình đích.

### 4.2. Dùng Endpoints

Mở **Statistics → Endpoints** để xem các endpoint xuất hiện trong capture, thường phân theo Ethernet, IPv4, IPv6, TCP hoặc UDP. Bảng này giúp xác định host nào đang tham gia lưu lượng và endpoint nào có số packet/byte lớn.

Endpoints trả lời câu hỏi “những host/cổng nào xuất hiện?”, còn Conversations giúp trả lời “hai endpoint nào đang trao đổi với nhau?”. Dùng cả hai khi chưa biết chính xác client/server hoặc khi kiểm tra một máy có nhiều kết nối.

## 5. Lọc đúng một TCP stream

Chọn một packet thuộc kết nối cần phân tích, mở chi tiết TCP và tìm trường **Stream index**. Wireshark cũng có thể tạo filter từ menu chuột phải hoặc từ chức năng Follow TCP Stream.

Ví dụ:

```text
tcp.stream eq 4
```

Filter này chỉ hiển thị các packet thuộc TCP stream có index 4 trong capture hiện tại. Để lọc các packet có payload trong stream đó:

```text
tcp.stream eq 4 && tcp.len > 0
```

Để tìm các packet có cờ FIN hoặc RST trong stream:

```text
tcp.stream eq 4 && (tcp.flags.fin == 1 || tcp.flags.reset == 1)
```

Stream index chỉ có ý nghĩa trong file đang mở. Khi gửi hướng dẫn cho đồng nghiệp, nên ghi thêm 5-tuple, thời điểm và file capture thay vì chỉ nói “stream 4”.

## 6. Follow TCP Stream: xem luồng byte đã tái lắp ghép

Chọn một packet thuộc kết nối, nhấn chuột phải và chọn **Follow → TCP Stream**. Wireshark mở cửa sổ hiển thị dữ liệu của hai chiều trong stream, thường phân biệt màu cho hai hướng. Có thể chọn cách hiển thị ASCII, UTF-8, hexadecimal hoặc dạng phù hợp với dữ liệu.

Follow TCP Stream hữu ích vì TCP cung cấp luồng byte liên tục. Wireshark dùng thông tin sequence number và cơ chế tái lắp ghép để trình bày dữ liệu theo thứ tự luồng, thay vì yêu cầu người phân tích tự nối payload của từng segment.

Ví dụ, capture có thể chứa các segment:

```text
Client -> Server: Seq=1001, Len=4, payload="PING"
Client -> Server: Seq=1005, Len=6, payload="\r\nUSER "
Client -> Server: Seq=1011, Len=5, payload="alice"
```

Follow TCP Stream có thể hiển thị nội dung liên tục:

```text
PING\r\nUSER alice
```

Ranh giới segment không phải ranh giới thông điệp ứng dụng. Nếu client gọi `send()` ba lần, server vẫn có thể đọc toàn bộ nội dung trong một lần `recv()` hoặc nhận thành nhiều phần khác nhau. Follow TCP Stream giúp xem byte liên tục, nhưng không tự suy ra mọi ranh giới request/response nếu giao thức ứng dụng không định nghĩa framing rõ.

### 6.1. Hai chiều trong stream

Một TCP connection là full-duplex. Follow TCP Stream thường hiển thị dữ liệu client-to-server và server-to-client với màu riêng, giúp đọc trao đổi theo hai hướng. Chọn một hướng cụ thể nếu cần tập trung vào request hoặc response; chọn hiển thị cả hai hướng khi cần hiểu trình tự hội thoại.

Lưu ý rằng cửa sổ Follow TCP Stream chỉ trình bày dữ liệu đã được bắt và tái lắp ghép từ capture. Nếu file thiếu packet, capture bắt đầu muộn hoặc một phần dữ liệu bị mã hóa, nội dung hiển thị có thể không đầy đủ hoặc không đọc được.

### 6.2. Lưu dữ liệu stream

Trong cửa sổ Follow Stream, Wireshark cho phép chọn cách hiển thị và lưu nội dung stream theo phiên bản công cụ. Khi xuất dữ liệu, cần ghi rõ:

- Stream index và 5-tuple.
- Hướng dữ liệu được xuất: cả hai chiều hay một chiều.
- Kiểu dữ liệu: ASCII, raw hoặc định dạng khác.
- File capture nguồn và thời gian liên quan.
- Có lọc hoặc bỏ qua packet nào trước khi xuất hay không.

Không nên coi file stream đã xuất là bản ghi đầy đủ của dữ liệu ứng dụng nếu capture bị mất packet hoặc không chứa toàn bộ thời gian kết nối.

## 7. Follow UDP Stream: xem datagram theo conversation

UDP không có sequence number và không cung cấp một luồng byte liên tục. Chọn một packet UDP rồi dùng **Follow → UDP Stream** để xem payload của các datagram thuộc conversation được Wireshark nhận diện, thường theo hai hướng và phân biệt màu.

Ví dụ, client gửi hai datagram riêng:

```text
Datagram 1: "QUERY id=17"
Datagram 2: "QUERY id=18"
```

Wireshark có thể hiển thị nội dung của từng datagram trong cửa sổ Follow UDP Stream. Khác với TCP, không có bước ghép các byte liên tiếp theo sequence number để tạo một stream tin cậy. Mỗi datagram vẫn là đơn vị riêng.

Khi phân tích UDP, hãy quay lại Packet List để kiểm tra:

- Thời điểm từng datagram đến.
- Địa chỉ IP/cổng nguồn và đích.
- UDP Length và payload length.
- Datagram có bị lặp hoặc đến sai thứ tự theo sequence number ứng dụng (nếu payload có trường này) hay không.
- Có phản hồi tương ứng từ server không.

Nếu giao thức ứng dụng có message ID, sequence number hoặc request ID, dùng các trường đó để ghép request và response. Không suy ra rằng hai datagram gần nhau về thời gian thuộc cùng một thao tác nếu payload không cung cấp định danh.

## 8. Đọc TCP handshake và đóng phiên

Để xem quá trình thiết lập TCP, dùng filter:

```text
tcp.flags.syn == 1
```

Handshake thông thường gồm:

```text
Client                                      Server
  |                                            |
  |---------------- SYN ---------------------->|
  |<--------------- SYN, ACK -----------------|
  |---------------- ACK ---------------------->|
  |                                            |
  |========== dữ liệu ứng dụng ===============>|
```

Có thể dùng filter cụ thể hơn để tìm SYN đầu:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
```

Để tìm FIN và RST:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
```

FIN thường biểu thị một phía đã hoàn tất gửi dữ liệu theo chiều đó; TCP có thể tiếp tục truyền dữ liệu chiều còn lại trước khi đóng hoàn toàn. RST biểu thị kết thúc/reset bất thường hoặc từ chối kết nối theo ngữ cảnh. Cần xem các packet xung quanh và trạng thái socket để hiểu nguyên nhân.

Không phải capture nào cũng chứa đủ handshake hoặc FIN. Nếu bắt đầu capture sau khi kết nối đã được thiết lập, packet đầu tiên nhìn thấy có thể là ACK hoặc dữ liệu. Một capture ở giữa đường cũng có thể bỏ lỡ chiều gói do định tuyến bất đối xứng.

## 9. Đọc sequence number, ACK và độ dài payload

Trong TCP header, Sequence Number xác định vị trí byte đầu tiên của payload trong luồng; Acknowledgment Number thường xác nhận byte tiếp theo mà bên nhận mong đợi từ hướng ngược lại. Wireshark thường hiển thị relative sequence number để số dễ đọc hơn.

Các trường hữu ích:

| Trường | Ý nghĩa |
|---|---|
| `tcp.seq` | Sequence number được Wireshark hiển thị theo thiết lập hiện tại. |
| `tcp.ack` | Acknowledgment number. |
| `tcp.len` | Số byte TCP payload trong segment. |
| `tcp.window_size_value` | Giá trị receive window được quảng bá sau khi áp dụng Window Scale nếu Wireshark có đủ thông tin. |
| `tcp.flags` | Các cờ như SYN, ACK, FIN, RST, PSH, URG. |

Ví dụ:

```text
Packet A: Seq=1001, Ack=5001, Len=100
Packet B: Seq=1101, Ack=5001, Len=200
Packet C: Seq=5001, Ack=1301, Len=0, ACK
```

Packet A mang 100 byte bắt đầu tại sequence 1001. Packet B tiếp tục ở byte 1101. Packet C xác nhận byte tiếp theo mà phía gửi mong đợi là 1301, nghĩa là dữ liệu đến byte 1300 đã được xác nhận theo cumulative ACK. Ví dụ giả định không có SYN/FIN xen giữa và dùng relative sequence number để minh họa.

PSH không đánh dấu ranh giới thông điệp ứng dụng. Sequence number đánh số byte TCP, không đánh số request. Muốn biết request kết thúc ở đâu, cần dựa vào framing của giao thức ứng dụng.

## 10. Tìm dấu hiệu mất gói và retransmission

Wireshark có các display filter phân tích TCP thường dùng:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.out_of_order
```

Các nhãn `tcp.analysis.*` là kết quả phân tích của Wireshark dựa trên những packet trong capture. Chúng là gợi ý để điều tra, không phải bằng chứng tuyệt đối về nguyên nhân hoặc vị trí mất gói.

Ví dụ, retransmission có thể xuất hiện vì:

- Segment thực sự bị mất trên đường truyền.
- ACK bị mất hoặc đến trễ.
- Capture bỏ lỡ packet do tải capture cao hoặc bắt ở một điểm không quan sát đủ hai chiều.
- Packet đến sai thứ tự khiến Wireshark đánh dấu bất thường.
- Offload trên máy gửi/nhận làm cách packet xuất hiện trong capture khác với packet trên dây.

Khi thấy retransmission, kiểm tra packet gốc, sequence range, ACK từ phía nhận, thời gian giữa lần gửi đầu và lần gửi lại, cùng capture ở đầu kia nếu có. Không kết luận “router X làm mất gói” chỉ từ một nhãn retransmission trong một file capture đơn lẻ.

### 10.1. Duplicate ACK và fast retransmission

Nếu phía nhận thấy một khoảng byte bị thiếu nhưng nhận các byte phía sau, nó có thể gửi nhiều ACK lặp lại cho cùng một byte tiếp theo đang mong đợi. Sender có thể dùng duplicate ACK như tín hiệu để retransmit nhanh mà không phải chờ retransmission timeout.

Trong Wireshark, filter `tcp.analysis.duplicate_ack` giúp tìm các ACK lặp mà công cụ nhận diện. Hãy xem chúng cùng sequence number, packet dữ liệu đến sau và segment retransmit. Một số thuật toán TCP hiện đại có hành vi phục hồi phức tạp hơn mô hình duplicate ACK đơn giản, nên cần xem toàn bộ luồng và trạng thái endpoint.

## 11. Phân tích độ trễ và thời gian phản hồi

Wireshark có thể giúp ước lượng thời gian giữa các packet và thời gian phản hồi TCP. Chọn một packet, xem các packet tiếp theo trong cùng stream, đối chiếu timestamp và ACK. Một số trường phân tích như `tcp.analysis.ack_rtt` có thể hiển thị ước lượng RTT từ packet dữ liệu đến ACK tương ứng khi Wireshark có đủ thông tin.

Để phân tích một request ứng dụng:

1. Xác định packet hoặc byte bắt đầu request.
2. Xác định response tương ứng bằng framing hoặc request ID.
3. Đo khoảng thời gian từ lúc gửi request đến lúc nhận đủ response theo yêu cầu.
4. Tách thời gian chờ mạng khỏi thời gian xử lý server bằng log hoặc trace ứng dụng nếu có.
5. So sánh nhiều request, không suy ra hiệu năng chung từ một mẫu.

RTT TCP được suy ra từ quan hệ dữ liệu/ACK không giống thời gian xử lý nghiệp vụ. Server có thể nhận request nhanh nhưng mất nhiều thời gian truy vấn database trước khi phản hồi. Ngược lại, mạng có thể chậm dù ứng dụng xử lý rất nhanh.

## 12. TLS và giới hạn của Follow TCP Stream

Follow TCP Stream vẫn hữu ích với kết nối TLS vì nó cho thấy dữ liệu byte của luồng, nhưng payload sau khi mã hóa thường không thể đọc như HTTP hoặc JSON thông thường. Wireshark có thể nhận diện TLS handshake, chứng thư và một số metadata, nhưng nội dung Application Data được bảo vệ bằng khóa phiên.

Nếu được phép và có cấu hình phù hợp, Wireshark có thể giải mã TLS khi được cung cấp session secrets, chẳng hạn file key log do client tạo. Việc giải mã cần đúng capture, đúng phiên và đúng secrets; không nên giả định chỉ có private key của server là đủ cho mọi cấu hình TLS hiện đại, đặc biệt khi dùng (EC)DHE hoặc TLS 1.3.

Không yêu cầu hoặc chia sẻ khóa riêng, session secret hay file key log nhạy cảm ngoài quy trình bảo mật được tổ chức cho phép. Khi mục tiêu chỉ là chẩn đoán handshake, RTT, retransmission hoặc kích thước gói, thường không cần giải mã payload.

## 13. UDP: phân tích datagram, loss và request/response

Với UDP, bắt đầu bằng filter theo cổng:

```text
udp.port == 9000
```

Kiểm tra trường `udp.length`. Độ dài này bao gồm header UDP 8 byte và payload; datagram rỗng có `udp.length == 8`. Filter tìm datagram có payload:

```text
udp.length > 8
```

UDP không có sequence number, ACK hay retransmission tích hợp. Nếu cần nhận diện mất hoặc sai thứ tự, giao thức ứng dụng thường phải mang message ID/sequence number và phản hồi ACK. Khi đó, có thể đối chiếu các ID trong payload hoặc dissector để tìm khoảng trống và bản lặp.

Ví dụ giao thức ứng dụng có header:

```text
Type:       1 byte  (DATA / ACK)
Session ID: 4 byte
Message ID: 4 byte
Payload:    phần còn lại
```

Nếu capture cho thấy DATA `100`, `101`, `103` nhưng không thấy `102`, chưa thể kết luận datagram `102` bị mất trên mạng: capture có thể bắt thiếu, sender có thể chưa gửi hoặc datagram đi qua giao diện khác. Cần so sánh log sender, capture ở nhiều điểm và ACK/NACK nếu giao thức có.

Với request/response, lọc theo cả cổng nguồn/đích và đối chiếu endpoint. UDP server có thể nhận từ nhiều client trên cùng một socket; cặp IP/cổng nguồn giúp ghép phản hồi với peer, nhưng không phải danh tính xác thực.

## 14. Statistics: IO Graphs, Protocol Hierarchy và Flow Graph

Wireshark có một số công cụ thống kê giúp xem lưu lượng tổng thể:

- **Statistics → Protocol Hierarchy:** cho biết tỷ lệ packet/byte theo giao thức đã giải mã, hữu ích để biết capture chủ yếu là TCP, UDP, DNS, TLS hay giao thức khác.
- **Statistics → IO Graphs:** vẽ số packet hoặc byte theo thời gian; có thể áp dụng display filter để so sánh một nhóm lưu lượng với toàn bộ capture.
- **Statistics → Conversations:** nhóm hai endpoint và thống kê packet/byte theo conversation.
- **Statistics → Flow Graph:** biểu diễn trao đổi giữa các endpoint theo thời gian, hữu ích để đọc handshake và request/response.
- **Statistics → Endpoints:** liệt kê endpoint xuất hiện trong capture.

IO Graph giúp phát hiện đợt tăng lưu lượng, khoảng im lặng hoặc burst. Flow Graph giúp xem thứ tự packet giữa các bên, nhưng không thay thế Follow TCP Stream khi cần đọc byte payload đã tái lắp ghép.

## 15. Quy trình phân tích một sự cố TCP/UDP

Giả sử người dùng báo ứng dụng chậm hoặc không nhận được phản hồi. Có thể làm theo quy trình sau:

1. **Xác định phạm vi:** ghi thời điểm lỗi, IP/cổng client và server, giao thức TCP hay UDP, thao tác ứng dụng và cách tái hiện.
2. **Chọn điểm capture:** bắt ở client, server hoặc thiết bị trung gian; nếu có thể, lấy capture ở hai đầu để so sánh.
3. **Lọc endpoint:** dùng `ip.addr`, `tcp.port` hoặc `udp.port` để thu hẹp danh sách packet.
4. **Tìm conversation:** dùng Statistics → Conversations/Endpoints để xác định đúng cặp endpoint và lượng traffic.
5. **Với TCP:** tìm SYN, SYN-ACK, ACK; xác định `tcp.stream`; dùng Follow TCP Stream để xem byte; kiểm tra FIN/RST, retransmission, duplicate ACK và RTT.
6. **Với UDP:** kiểm tra từng datagram, địa chỉ nguồn/đích, UDP Length, payload và phản hồi; nếu có message ID, đối chiếu ID và thứ tự.
7. **Xác định điểm dừng:** packet có rời client không, có đến server không, server có gửi phản hồi không, phản hồi có đến client không?
8. **Đối chiếu ứng dụng:** dùng timestamp, log và trace để xác định thời gian xử lý phía server và ghép đúng request/response.
9. **Ghi nhận giới hạn:** nêu rõ capture bắt ở đâu, bắt trong khoảng nào, có thiếu packet hay không và payload có mã hóa không.

Ví dụ: client gửi TCP request, handshake thành công, packet request xuất hiện ở capture server, nhưng không có response. Kiểm tra Follow TCP Stream để xác nhận byte request, sau đó xem log server và thời gian xử lý. Nếu server chưa gửi byte phản hồi, nguyên nhân có thể nằm trong ứng dụng hoặc backend. Nếu server đã gửi nhưng client không thấy, so sánh capture hai đầu và kiểm tra đường phản hồi.

## 16. Các lỗi thường gặp khi đọc Wireshark

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Một packet là một request ứng dụng. | TCP segment không tương ứng một-một với request; cần framing và Follow TCP Stream. |
| `tcp.stream eq 4` có ý nghĩa trên mọi file capture. | Stream index được gán trong capture hiện tại; cần ghi kèm 5-tuple và file nguồn. |
| Follow TCP Stream luôn hiển thị nội dung rõ. | TLS Application Data được mã hóa nếu không có session secrets phù hợp. |
| UDP Follow Stream ghép datagram thành một luồng tin cậy. | UDP vẫn giữ từng datagram riêng; Follow UDP Stream chỉ giúp xem payload của conversation. |
| Retransmission label chứng minh router cụ thể làm mất gói. | Nhãn phân tích là dấu hiệu từ capture; cần kiểm tra cả hai đầu, ACK và điều kiện bắt gói. |
| Không thấy SYN nghĩa là kết nối không có handshake. | Capture có thể bắt đầu giữa phiên hoặc bỏ lỡ packet. |
| Checksum sai trong capture luôn là lỗi trên đường truyền. | Checksum offload có thể làm capture trên host hiển thị checksum chưa hoàn tất. |
| Packet không xuất hiện ở capture nghĩa là ứng dụng không gửi. | Có thể chọn sai interface, capture filter quá hẹp hoặc packet bị mất tại điểm bắt. |
| Conversation có byte nghĩa là ứng dụng đã xử lý byte đó. | Wireshark thống kê packet quan sát được; không chứng minh ứng dụng đã đọc hoặc xử lý. |

## 17. Ghi nhớ

- Dùng capture filter để giới hạn packet lúc bắt và display filter để lọc sau khi đã bắt.
- Statistics → Conversations và Endpoints giúp tìm cặp giao tiếp và các host xuất hiện.
- `tcp.stream eq N` lọc một TCP stream trong capture hiện tại; luôn ghi kèm 5-tuple.
- Follow TCP Stream tái lắp ghép luồng byte theo thứ tự TCP, hữu ích để đọc giao thức ứng dụng không mã hóa.
- TCP segment và lời gọi `send()`/`recv()` không tương ứng một-một; framing thuộc giao thức ứng dụng.
- Follow UDP Stream giúp xem payload theo conversation nhưng UDP vẫn là các datagram độc lập.
- SYN, FIN, RST, sequence number, ACK và `tcp.analysis.*` giúp điều tra vòng đời và bất thường TCP.
- UDP cần đối chiếu từng datagram, endpoint và message ID ứng dụng nếu cần phát hiện loss/reorder.
- TLS làm payload khó đọc trong capture thông thường; chỉ giải mã khi có session secrets được phép và đúng phiên.
- IO Graphs, Protocol Hierarchy và Flow Graph bổ sung góc nhìn thống kê theo thời gian và giao thức.
- Capture chỉ phản ánh giao diện và khoảng thời gian được quan sát; hãy đối chiếu log/trace và capture ở hai đầu trước khi kết luận nguyên nhân.

Khi phân tích một phiên mạng, hãy tìm đúng conversation trước, sau đó dùng stream filter và Follow TCP Stream cho TCP hoặc kiểm tra từng datagram với UDP. Kết hợp packet details, thống kê, timestamp, log và trace sẽ giúp xác định dữ liệu dừng ở đâu mà không nhầm packet, stream và thông điệp ứng dụng.
