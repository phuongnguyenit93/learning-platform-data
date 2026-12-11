# Head-of-Line Blocking trên một luồng TCP

TCP cung cấp cho ứng dụng một luồng byte có thứ tự. Bên nhận chỉ giao byte cho ứng dụng theo đúng trình tự sequence number, kể cả khi các segment đến mạng theo thứ tự khác nhau. Cơ chế này giúp ứng dụng không phải tự sắp xếp lại dữ liệu, nhưng cũng tạo ra một hệ quả: nếu một đoạn byte ở đầu luồng bị mất, dữ liệu phía sau có thể đã đến nhưng vẫn phải chờ đoạn thiếu được truyền lại.

Hiện tượng đó gọi là **Head-of-Line Blocking (HOL blocking)**: dữ liệu đang đứng sau một phần dữ liệu chưa sẵn sàng bị chặn lại, dù bản thân dữ liệu phía sau đã có thể đến nơi. Trên một kết nối TCP, một khoảng byte bị mất có thể trì hoãn mọi byte tiếp theo trong cùng luồng. Nếu một giao thức ứng dụng ghép nhiều luồng logic vào cùng kết nối TCP, sự chậm trễ có thể lan sang nhiều yêu cầu hoặc luồng logic.

Trong module NETWORK_PROTOCOL_TCP_UDP, hiểu HOL blocking giúp giải thích sự đánh đổi giữa tính đơn giản, thứ tự và độ tin cậy của TCP với các giao thức đa luồng trên UDP như QUIC. Sau bài học, bạn có thể mô tả HOL bằng sequence number, phân tích ảnh hưởng của mất segment lên ứng dụng, giải thích vì sao HTTP/2 vẫn có HOL ở tầng TCP, so sánh với HTTP/3/QUIC và dùng công cụ bắt gói để tìm dấu hiệu.

## 1. TCP là một luồng byte có thứ tự

TCP không bảo toàn ranh giới thông điệp mà ứng dụng gửi. Ứng dụng ghi byte vào socket; TCP chia luồng thành các segment phù hợp với MSS, cửa sổ truyền và điều kiện mạng. Ở phía nhận, TCP sắp xếp byte theo sequence number, loại bỏ dữ liệu trùng và chỉ giao phần byte liên tục theo thứ tự cho ứng dụng.

Ví dụ, ứng dụng gửi ba phần dữ liệu liên tiếp:

~~~text
Ứng dụng ghi:
[Thông điệp A][Thông điệp B][Thông điệp C]

TCP xem như một luồng byte:
|---------------- A ----------------|------ B ------|------ C ------|
1001                              2000            2500            3000
~~~

Các ranh giới A, B và C chỉ là cách ứng dụng tổ chức dữ liệu. TCP chỉ nhìn thấy dải byte liên tục. Một lần gọi write() có thể được chia thành nhiều segment; nhiều lần write() cũng có thể được gộp trong cùng một segment. Tương tự, một lần read() ở đầu nhận có thể trả về ít hơn, bằng hoặc nhiều hơn dữ liệu của một lần write() cụ thể.

Tính chất quan trọng là **thứ tự byte**. Nếu ứng dụng đọc được byte ở vị trí 2501, TCP phải bảo đảm các byte trước đó trong luồng đã được nhận liên tục và có thể giao theo thứ tự.

## 2. Mất một segment làm chặn dữ liệu phía sau

Giả sử máy gửi truyền bốn segment liên tiếp:

| Segment | Sequence Number | Dải byte | Kết quả |
|---|---:|---|---|
| A | 1001 | 1001–1500 | Đến nơi |
| B | 1501 | 1501–2000 | Bị mất |
| C | 2001 | 2001–2500 | Đến nơi |
| D | 2501 | 2501–3000 | Đến nơi |

Bên nhận đã có A, C và D, nhưng thiếu B. ACK tích lũy vẫn là 1501 vì byte tiếp theo được mong đợi là 1501:

~~~text
Máy gửi                                      Máy nhận
  |                                             |
  | Seq=1001 Len=500 (A)                        |
  |-------------------------------------------->|
  | ACK=1501                                    |
  |<--------------------------------------------|
  |                                             |
  | Seq=1501 Len=500 (B)                        |
  |---------------------- X  mất                |
  |                                             |
  | Seq=2001 Len=500 (C)                        |
  |-------------------------------------------->|
  | ACK=1501, dữ liệu C được buffer             |
  |<--------------------------------------------|
  |                                             |
  | Seq=2501 Len=500 (D)                        |
  |-------------------------------------------->|
  | ACK=1501, dữ liệu D được buffer             |
  |<--------------------------------------------|
~~~

TCP có thể lưu C và D vào bộ đệm ngoài thứ tự (out-of-order queue). Tuy nhiên, nó không giao C và D cho ứng dụng trước B. Ứng dụng có thể đọc phần A đã liên tục đến byte 1500, nhưng không thể đọc vượt qua khoảng trống bắt đầu tại 1501.

Khi B được truyền lại và đến thành công, TCP có thể ghép B với C và D đã buffer, rồi giao toàn bộ dải byte liên tục cho ứng dụng:

~~~text
Trước khi B được phục hồi:
Ứng dụng đọc được: A
TCP giữ lại:       C, D
ACK tích lũy:      1501

Sau khi B retransmit đến:
Ứng dụng đọc được: A + B + C + D
ACK tích lũy:      3001
~~~

Khoảng thời gian từ lúc phát hiện thiếu byte đến lúc dữ liệu được phục hồi là thời gian HOL blocking của luồng đó. Nó có thể bao gồm thời gian phát hiện mất, chờ retransmission, truyền lại qua mạng và xử lý tại bên nhận.

## 3. Vì sao gọi là Head-of-Line Blocking?

Hãy hình dung dữ liệu như một hàng người xếp hàng qua cửa hẹp. Người đứng đầu chưa thể đi qua thì những người đứng sau phải chờ, dù họ đã sẵn sàng. Trong TCP, byte đầu tiên còn thiếu tạo thành điểm chặn; mọi byte phía sau trong cùng luồng phải chờ để giữ thứ tự.

~~~text
Luồng byte theo thứ tự:

[Đã nhận][Đã nhận][MẤT][Đã đến][Đã đến][Đã đến]
                    ^
                    |
             Điểm chặn của luồng

Ứng dụng đọc được đến trước khoảng mất.
Các byte phía sau được buffer nhưng chưa thể giao.
~~~

HOL blocking không có nghĩa toàn bộ mạng hoặc mọi kết nối trên máy đều dừng. Nó giới hạn phạm vi theo luồng TCP đang có khoảng byte bị thiếu. Một kết nối TCP độc lập khác vẫn có thể truyền dữ liệu nếu tài nguyên và đường mạng cho phép.

Điểm quan trọng là TCP ưu tiên bảo toàn thứ tự của luồng byte. Đây là đặc tính hữu ích cho nhiều ứng dụng, nhưng cũng có chi phí về độ trễ khi mất dữ liệu.

## 4. ACK, retransmission và thời gian bị chặn

TCP dùng ACK tích lũy để cho biết byte tiếp theo được mong đợi. Khi B mất nhưng C và D đến, bên nhận tiếp tục gửi ACK=1501. Các ACK lặp này có thể giúp bên gửi phát hiện khoảng trống và kích hoạt fast retransmit. Nếu không đủ tín hiệu, TCP có thể phải chờ retransmission timeout (RTO).

Quá trình phục hồi thường gồm:

1. Bên nhận phát hiện dữ liệu ngoài thứ tự và giữ dữ liệu đó trong bộ đệm.
2. Bên nhận gửi ACK lặp cho byte đầu tiên còn thiếu; nếu đã thương lượng SACK, nó có thể báo các block đã nhận.
3. Bên gửi suy luận segment nào có khả năng bị mất.
4. Bên gửi retransmit dữ liệu còn thiếu.
5. Khi khoảng trống được lấp, ACK tích lũy tiến lên và TCP giao dữ liệu liên tục cho ứng dụng.

SACK giúp bên gửi biết các dải phía sau đã đến, nhưng không loại bỏ HOL blocking của một luồng TCP. Dù bên gửi biết C và D đã có ở máy nhận, ứng dụng vẫn không thể đọc byte sau B cho đến khi B được phục hồi.

Ví dụ, nếu RTT là 40 ms và mất gói được phát hiện nhanh qua duplicate ACK, thời gian chờ có thể thấp hơn trường hợp phải chờ RTO. Nếu không có đủ ACK phản hồi hoặc đường truyền bị gián đoạn, thời gian chặn có thể dài hơn đáng kể. Không nên dùng một con số cố định cho mọi kết nối vì nó phụ thuộc RTT, thuật toán phục hồi, cửa sổ truyền và vị trí mất gói.

## 5. HOL blocking trên một luồng logic và trên nhiều luồng logic

Cần phân biệt hai phạm vi:

- **HOL trong một luồng TCP:** byte phía sau một khoảng byte bị mất không được giao cho ứng dụng trước khi khoảng thiếu được phục hồi.
- **HOL giữa nhiều luồng logic dùng chung một TCP connection:** các luồng ứng dụng được multiplex trên cùng luồng byte TCP có thể cùng bị ảnh hưởng bởi một khoảng mất ở tầng TCP.

Ví dụ, một ứng dụng dùng một kết nối TCP để truyền dữ liệu của ba tác vụ logic:

~~~text
Một TCP connection
  └── Byte stream duy nhất
       ├── Frame của luồng logic A
       ├── Frame của luồng logic B
       └── Frame của luồng logic C

Mất một segment TCP chứa byte ở giữa stream
       |
       v
TCP chưa giao các byte sau khoảng mất
       |
       v
Frame của A, B hoặc C nằm phía sau cũng phải chờ
~~~

TCP không biết ranh giới của các luồng logic A, B và C. Nó chỉ bảo toàn một thứ tự byte duy nhất. Vì thế, một segment mất có thể làm trì hoãn frame thuộc nhiều luồng ứng dụng, kể cả khi frame của một luồng khác đã đến đầy đủ ở phía sau.

## 6. Ví dụ HTTP/2: multiplexing vẫn chịu HOL ở tầng TCP

HTTP/2 cho phép nhiều stream HTTP logic dùng chung một kết nối TCP. Các frame của nhiều stream có thể được xen kẽ trên cùng connection. Cách này giảm nhu cầu mở nhiều kết nối và cho phép multiplexing ở tầng HTTP/2.

Tuy nhiên, toàn bộ frame HTTP/2 vẫn được vận chuyển trong một byte stream TCP có thứ tự. Nếu một TCP segment bị mất, TCP giữ lại các byte phía sau cho đến khi khoảng trống được phục hồi. HTTP/2 không thể xử lý các frame nằm sau khoảng byte thiếu chỉ vì chúng thuộc một stream logic khác.

~~~text
Một HTTP/2 connection trên TCP

Byte stream:
[Frame A1][Frame B1][Frame C1][Frame A2][Frame B2]
                         ^
                         |
                 Segment chứa byte này bị mất

TCP giữ các byte phía sau:
Frame A2 và B2 chưa được giao lên HTTP/2
~~~

Do đó, HTTP/2 multiplexing tránh một số vấn đề của HTTP/1.1 như việc xếp hàng yêu cầu ở tầng ứng dụng, nhưng không loại bỏ HOL blocking do mất packet ở tầng TCP. Một lỗi mất segment có thể ảnh hưởng nhiều HTTP/2 stream trên cùng connection.

Điều này không có nghĩa HTTP/2 luôn chậm hơn HTTP/1.1. Multiplexing, nén header, tái sử dụng kết nối và các tối ưu khác vẫn có thể cải thiện hiệu năng đáng kể. HOL là một đánh đổi cụ thể xuất hiện khi TCP phải phục hồi byte bị thiếu.

## 7. Mở nhiều TCP connection có giải quyết được không?

Nếu hai tác vụ dùng hai TCP connection độc lập, mất segment trên connection A không trực tiếp ngăn TCP giao dữ liệu của connection B. Mỗi connection có sequence space và trạng thái phục hồi riêng:

~~~text
Connection A: [A1][A2][MẤT][A4]  -> A4 chờ retransmission

Connection B: [B1][B2][B3][B4]  -> vẫn có thể được giao
~~~

Đây là một cách giảm ảnh hưởng HOL giữa các tác vụ. Tuy nhiên, mở nhiều connection có chi phí:

- Mỗi connection cần trạng thái TCP, bộ đệm và tài nguyên socket riêng.
- Có thể cần thêm handshake TCP và TLS.
- Nhiều connection có thể cạnh tranh congestion control trên cùng đường truyền.
- Máy chủ, NAT và firewall phải duy trì nhiều trạng thái hơn.
- Tăng số connection không loại bỏ HOL bên trong từng connection.

Vì vậy, mở nhiều connection là một lựa chọn kiến trúc có đánh đổi, không phải giải pháp miễn phí. Ứng dụng cần cân nhắc độ trễ, mức song song, giới hạn tài nguyên và cách máy chủ quản lý kết nối.

## 8. QUIC và HTTP/3 giảm HOL giữa các stream như thế nào?

QUIC chạy trên UDP và cung cấp nhiều stream logic độc lập trong một connection. Mỗi QUIC stream có thứ tự byte riêng. Nếu dữ liệu của một stream bị mất, QUIC chỉ cần phục hồi dữ liệu thuộc stream đó; dữ liệu đã nhận đầy đủ của stream khác có thể tiếp tục được giao cho ứng dụng mà không phải chờ khoảng trống ở stream bị mất.

~~~text
Một QUIC connection
  ├── Stream A: [A1][A2][MẤT][A4] -> A4 chờ A3
  ├── Stream B: [B1][B2][B3][B4] -> tiếp tục được giao
  └── Stream C: [C1][C2][C3][C4] -> tiếp tục được giao
~~~

HTTP/3 dùng QUIC để multiplex các HTTP stream. Khác với HTTP/2 trên một TCP byte stream, mất dữ liệu thuộc một QUIC stream không buộc dữ liệu của mọi stream khác phải chờ ở tầng giao nhận stream.

Tuy nhiên, QUIC không xóa mọi dạng HOL:

- Trong cùng một QUIC stream, dữ liệu vẫn có thứ tự. Nếu một phần byte của stream đó bị mất, byte phía sau trong cùng stream phải chờ được phục hồi.
- Congestion control thường được quản lý ở cấp connection. Mất packet có thể làm giảm tốc độ gửi của connection và ảnh hưởng gián tiếp đến nhiều stream.
- Nếu một packet chứa dữ liệu của nhiều stream bị mất, các dữ liệu thuộc các stream đó cần được phục hồi; stream khác không có dữ liệu trong packet mất có thể tiếp tục.
- Việc giải mã packet, flow control và xử lý ứng dụng vẫn có các phụ thuộc riêng.

Vì vậy, cách diễn đạt chính xác là QUIC giảm HOL blocking giữa các stream ở tầng truyền tải; nó không loại bỏ HOL bên trong từng stream hoặc mọi tác động của tắc nghẽn chung.

## 9. So sánh TCP, HTTP/2 và QUIC/HTTP/3

| Đặc điểm | TCP thuần | HTTP/2 trên TCP | QUIC / HTTP/3 |
|---|---|---|---|
| Đơn vị giao cho ứng dụng | Một luồng byte có thứ tự | Frame HTTP/2 trên một luồng TCP | Nhiều QUIC stream có thứ tự riêng |
| Mức multiplexing | Do ứng dụng tự xây dựng | Nhiều HTTP/2 stream trên một TCP connection | Nhiều stream trên một QUIC connection |
| Mất dữ liệu | Byte sau khoảng mất trong cùng TCP stream chờ phục hồi | Có thể chặn frame của nhiều HTTP/2 stream trên connection | Chủ yếu chặn dữ liệu phía sau trong stream bị ảnh hưởng |
| Phục hồi | TCP retransmission, ACK/SACK | TCP retransmission, ACK/SACK | QUIC loss recovery |
| Điều khiển tắc nghẽn | Theo TCP connection | Chung cho TCP connection | Thường chung cho QUIC connection |
| Ranh giới stream | Không có sẵn trong TCP | HTTP/2 định nghĩa stream/frame | QUIC định nghĩa stream ở tầng transport |

QUIC vẫn dùng UDP làm nền vận chuyển datagram, nhưng QUIC tự cung cấp reliability, sequencing, congestion control, encryption và stream multiplexing ở tầng giao thức. UDP đơn thuần không có những bảo đảm này.

## 10. Cách giảm tác động HOL trong thiết kế ứng dụng

Không có một giải pháp phù hợp cho mọi ứng dụng. Có thể chọn cách xử lý dựa trên yêu cầu về thứ tự, độ trễ và tài nguyên:

- **Dùng nhiều TCP connection cho các nhóm tác vụ độc lập:** giảm ảnh hưởng mất dữ liệu giữa các nhóm, đổi lại tăng trạng thái kết nối và chi phí handshake.
- **Dùng QUIC/HTTP/3 khi phù hợp:** nhiều stream độc lập giúp hạn chế việc một stream bị mất làm chặn các stream khác.
- **Giữ thông điệp nhỏ và có giới hạn:** giảm lượng dữ liệu phải phục hồi trong một đơn vị truyền, nhưng không loại bỏ HOL nếu một byte trước đó trong cùng luồng bị mất.
- **Tách dữ liệu có yêu cầu độ trễ khác nhau:** không ghép dữ liệu tương tác nhạy độ trễ với một luồng tải lớn nếu kiến trúc cho phép tách thành các connection/stream phù hợp.
- **Thiết kế framing rõ ràng:** vì TCP là byte stream, ứng dụng cần length prefix, delimiter hoặc framing khác để xác định ranh giới thông điệp sau khi byte được giao.
- **Đo retransmission và RTT:** xác định thời gian HOL đến từ mất gói, độ trễ đường truyền hay xử lý ứng dụng.
- **Cân nhắc thứ tự có thực sự cần thiết không:** nếu các đơn vị dữ liệu độc lập, giao thức datagram hoặc stream độc lập có thể phù hợp hơn một luồng byte duy nhất.

Nếu dùng UDP trực tiếp để tránh thứ tự TCP, ứng dụng phải tự quyết định cách xử lý mất, trùng lặp, sắp xếp, flow control và congestion control. Không nên chuyển sang UDP mà không thiết kế các cơ chế cần thiết cho loại dữ liệu và tải mạng.

## 11. Đọc HOL blocking trong Wireshark

Một trace có thể cho thấy dấu hiệu HOL khi ACK tích lũy dừng ở một sequence number, trong khi các segment phía sau đã đến hoặc được báo bằng SACK. Bên nhận có dữ liệu ngoài thứ tự nhưng ứng dụng chưa thể nhận byte sau khoảng trống.

Các display filter hữu ích:

~~~text
# Chọn một TCP stream; thay N bằng số stream
tcp.stream eq N

# Segment có dữ liệu
tcp.len > 0

# Duplicate ACK
tcp.analysis.duplicate_ack

# Retransmission
tcp.analysis.retransmission

# Dữ liệu đến ngoài thứ tự
tcp.analysis.out_of_order

# SACK option
tcp.options.sack
~~~

Quy trình đọc trace:

1. Chọn đúng TCP stream và xác định chiều dữ liệu.
2. Ghi lại sequence number, TCP segment length và dải byte từng segment mang.
3. Tìm ACK tích lũy dừng lại tại byte tiếp theo còn thiếu.
4. Xem các segment phía sau có đến ngoài thứ tự hay không.
5. Kiểm tra SACK block nếu có để xác định những dải byte đã được nhận.
6. Tìm retransmission lấp khoảng trống.
7. Xem ACK có tiến lên sau retransmission không và thời gian từ lúc mất đến lúc phục hồi.
8. Đối chiếu với thời điểm ứng dụng nhận được dữ liệu hoặc hoàn tất request.

Wireshark có thể đánh dấu duplicate ACK, retransmission và out-of-order dựa trên heuristic. Nhãn phân tích không tự chứng minh chính xác packet bị mất ở đâu. Nếu có thể, bắt gói ở cả hai đầu để phân biệt mất trên chiều dữ liệu với mất ACK trên chiều về.

### Bắt gói bằng tcpdump

~~~bash
# Bắt một TCP stream theo IP và cổng
sudo tcpdump -ni any -s 0 -w stream-hol.pcap 'host 203.0.113.20 and tcp port 443'

# Xem nhanh sequence và ACK number trên terminal
sudo tcpdump -ni any -S -vv 'host 203.0.113.20 and tcp port 443'
~~~

Tùy chọn -S hiển thị sequence number tuyệt đối. Khi phân tích, lưu ý TSO/GSO/GRO và các offload của card mạng có thể làm bản bắt tại host hiển thị segment khác với packet thực sự xuất hiện trên dây.

## 12. Ví dụ chẩn đoán một ứng dụng HTTP/2 bị chậm

Người dùng báo rằng một trang web tải nhiều tài nguyên song song nhưng đôi lúc tất cả tài nguyên trên cùng phiên kết nối đều chậm. Bản bắt gói cho thấy:

1. TCP connection đã thiết lập thành công.
2. HTTP/2 multiplex nhiều stream trên cùng connection.
3. Một TCP segment mang byte ở giữa luồng bị mất.
4. Máy nhận tiếp tục nhận các segment phía sau và gửi duplicate ACK/SACK.
5. TCP chưa giao byte phía sau khoảng trống lên HTTP/2.
6. Sau retransmission, ACK tích lũy tiến lên và các frame HTTP/2 phía sau mới được xử lý.

Hướng điều tra:

- Xác định segment bị mất và retransmission mất bao lâu.
- Kiểm tra có mất gói theo cụm hoặc retransmission timeout không.
- So sánh RTT và thời gian phản hồi ứng dụng.
- Kiểm tra lỗi có ảnh hưởng mọi HTTP/2 stream trên connection hay chỉ một request.
- So sánh với HTTP/3 nếu client/server hỗ trợ, đồng thời giữ nguyên điều kiện mạng khi đo.

Nếu HTTP/3 cải thiện tình trạng khi một stream bị mất dữ liệu, điều đó có thể phù hợp với khác biệt HOL giữa TCP và QUIC. Tuy nhiên, phép đo phải kiểm soát cache, DNS, TLS, server load, đường mạng và congestion control để tránh quy kết mọi chênh lệch cho HOL.

## 13. Những nhầm lẫn thường gặp

- **TCP HOL không có nghĩa mọi kết nối trên máy đều bị chặn.** Nó ảnh hưởng luồng TCP có khoảng byte chưa được phục hồi.
- **TCP có thể nhận dữ liệu ngoài thứ tự nhưng không giao byte vượt khoảng trống cho ứng dụng.** Dữ liệu phía sau có thể nằm trong bộ đệm.
- **SACK không loại bỏ HOL của TCP.** SACK giúp sender phục hồi hiệu quả hơn; thứ tự byte vẫn được giữ.
- **HTTP/2 multiplexing không loại bỏ HOL ở tầng TCP.** Nhiều stream HTTP/2 vẫn chia sẻ một byte stream TCP.
- **Mở nhiều TCP connection giảm HOL giữa các connection nhưng tăng tài nguyên và chi phí.** Mỗi connection vẫn có HOL riêng.
- **QUIC giảm HOL giữa các stream, không loại bỏ HOL trong cùng một stream.**
- **Congestion control của QUIC vẫn có thể ảnh hưởng nhiều stream cùng connection.** Mất packet có thể làm giảm tốc độ chung.
- **UDP đơn thuần không cung cấp reliability hay multiplexed stream.** QUIC là giao thức chạy trên UDP với các cơ chế bổ sung.

## Tự kiểm tra

1. TCP đã nhận segment A, C và D nhưng segment B bị mất. Vì sao ứng dụng có thể đọc A nhưng chưa đọc được C và D?
2. Một HTTP/2 connection có bốn stream logic. Một TCP segment bị mất ở giữa byte stream. Vì sao các stream khác cũng có thể bị trì hoãn?
3. Mở hai TCP connection riêng có thể giảm loại HOL nào, và chi phí đi kèm là gì?
4. QUIC có loại bỏ hoàn toàn HOL blocking không? Giải thích phạm vi còn bị chặn.
5. Trong Wireshark, ACK tích lũy đứng yên nhưng SACK block tăng dần. Điều đó cho biết điều gì về dữ liệu nhận?

**Gợi ý trả lời:** (1) TCP giao byte theo thứ tự; A nằm trước khoảng mất nên có thể được đọc, còn C và D nằm sau khoảng thiếu B nên phải chờ. (2) Các frame của mọi HTTP/2 stream được đặt trong cùng một TCP byte stream; TCP chưa giao byte phía sau khoảng trống lên HTTP/2. (3) Nó giảm HOL lan giữa hai connection; đổi lại cần thêm socket, trạng thái, handshake và tài nguyên, đồng thời mỗi connection vẫn có HOL riêng. (4) Không; QUIC giảm HOL giữa các stream độc lập, nhưng byte phía sau một khoảng mất trong cùng stream vẫn chờ phục hồi và congestion control vẫn có thể ảnh hưởng cả connection. (5) Bên nhận đang nhận thêm dữ liệu ngoài thứ tự ở các dải được SACK báo, nhưng vẫn thiếu byte tại ACK tích lũy nên chưa thể giao phần sau khoảng trống theo thứ tự.
