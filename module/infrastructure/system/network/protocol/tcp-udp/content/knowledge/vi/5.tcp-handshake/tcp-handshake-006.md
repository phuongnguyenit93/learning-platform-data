# ACK cuối bị mất và cách kết nối tiếp tục được xác nhận

TCP thiết lập kết nối bằng bắt tay ba bước: SYN, SYN-ACK và ACK. Gói ACK thứ ba xác nhận rằng máy khách đã nhận SYN-ACK của máy chủ. Nếu gói ACK này bị mất trên đường truyền, hai đầu có thể tạm thời ở hai trạng thái khác nhau: máy khách đã chuyển sang ESTABLISHED, còn máy chủ vẫn ở SYN-RECEIVED. TCP có cơ chế phục hồi tình huống này: máy chủ gửi lại SYN-ACK, máy khách nhận ra gói lặp và gửi lại ACK. Khi ACK được nhận, máy chủ cũng chuyển sang ESTABLISHED.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào handshake, ACK, retransmission và cách chẩn đoán bằng packet capture. Hiểu tình huống mất ACK cuối giúp giải thích vì sao một gói điều khiển bị mất không nhất thiết làm kết nối thất bại ngay lập tức.

## Mục tiêu

Sau bài học, bạn có thể:

- Trình bày vai trò của ACK thứ ba trong bắt tay TCP.
- Theo dõi sequence number và acknowledgment number qua ba gói SYN, SYN-ACK, ACK.
- Giải thích trạng thái của máy khách và máy chủ khi ACK cuối bị mất.
- Mô tả cách SYN-ACK được truyền lại và cách máy khách xác nhận lại.
- Phân biệt ACK cuối của handshake với ACK xác nhận dữ liệu thông thường.
- Dùng Wireshark hoặc tcpdump để tìm dấu hiệu bắt tay lặp và xác định giới hạn của bằng chứng capture.

## 1. Ôn lại bắt tay TCP ba bước

TCP là giao thức hướng kết nối. Trước khi trao đổi dữ liệu thông thường, hai đầu đồng bộ trạng thái và số thứ tự ban đầu thông qua three-way handshake.

Giả sử máy khách có Initial Sequence Number (ISN) là 1000, máy chủ có ISN là 5000. Các số này chỉ là ví dụ; trên hệ thống thật, ISN được chọn theo cơ chế của ngăn xếp TCP.

| Bước | Hướng | Cờ | Sequence number | Acknowledgment number | Ý nghĩa |
|---|---|---|---:|---:|---|
| 1 | Client → Server | SYN | 1000 | — | Client yêu cầu mở kết nối và gửi ISN |
| 2 | Server → Client | SYN, ACK | 5000 | 1001 | Server chấp nhận, gửi ISN của mình và xác nhận SYN của client |
| 3 | Client → Server | ACK | 1001 | 5001 | Client xác nhận SYN của server |

SYN tiêu thụ một số thứ tự dù không mang byte dữ liệu ứng dụng. Vì vậy:

- Sau khi gửi SYN có sequence number 1000, client dùng số thứ tự tiếp theo là 1001.
- Server nhận SYN 1000 và gửi ACK number 1001, nghĩa là byte điều khiển SYN đã được xác nhận.
- Server gửi SYN với sequence number 5000; client xác nhận bằng ACK number 5001.

Sau khi gửi ACK thứ ba, client chuyển sang trạng thái ESTABLISHED. Server chỉ chuyển sang ESTABLISHED khi nhận được segment hợp lệ xác nhận SYN của mình. Đây là điểm tạo ra tình huống hai đầu tạm thời không cùng trạng thái nếu ACK cuối bị mất.

## 2. Điều gì xảy ra khi ACK thứ ba bị mất?

Xét trường hợp client gửi ACK cuối nhưng gói bị mất trước khi đến server.

Trạng thái sau lần gửi đầu tiên:

| Thiết bị | Đã thực hiện | Trạng thái TCP |
|---|---|---|
| Client | Gửi SYN, nhận SYN-ACK, gửi ACK thứ ba | ESTABLISHED |
| Server | Nhận SYN, gửi SYN-ACK, chưa nhận ACK cuối | SYN-RECEIVED |

Client đã gửi đủ thông tin cần thiết để hoàn tất phía mình. Tuy nhiên, server chưa có bằng chứng rằng client nhận được SYN-ACK. Server vì thế vẫn giữ yêu cầu kết nối đang chờ xác nhận.

Đây không phải lỗi bất thường của giao thức. TCP được thiết kế để xử lý mất gói trên mạng, kể cả gói điều khiển trong quá trình thiết lập kết nối.

## 3. Server truyền lại SYN-ACK

Server giữ trạng thái SYN-RECEIVED và chờ ACK xác nhận. Nếu ACK cuối không đến trước thời hạn chờ, bộ định thời truyền lại của server hết hạn. Server gửi lại SYN-ACK, thường với cùng thông tin số thứ tự và xác nhận của lần bắt tay đó:

~~~text
Server -> Client
Flags: SYN, ACK
Seq:   5000
Ack:   1001
~~~

Đây là SYN-ACK lặp lại của cùng nỗ lực thiết lập kết nối, không phải một kết nối TCP mới. Server muốn client xác nhận lại rằng nó đã nhận SYN-ACK.

Thời gian chờ và số lần truyền lại phụ thuộc ngăn xếp TCP, cấu hình hệ điều hành và điều kiện mạng. Bộ định thời truyền lại thường áp dụng backoff, tức khoảng chờ có thể tăng sau các lần gửi lại liên tiếp. Vì vậy, không nên gán một số giây hoặc số lần thử cố định cho mọi hệ thống.

## 4. Client nhận SYN-ACK lặp và gửi ACK lại

Client đã ở trạng thái ESTABLISHED, nhưng nhận thêm SYN-ACK có sequence number và acknowledgment number phù hợp với lần bắt tay vừa hoàn thành. Client nhận ra đây là gói SYN-ACK lặp do ACK trước đó có thể đã bị mất.

Client gửi lại ACK xác nhận SYN của server:

~~~text
Client -> Server
Flags: ACK
Seq:   1001
Ack:   5001
~~~

Khi server nhận được ACK này, nó xác nhận SYN của mình đã được client nhận. Server chuyển từ SYN-RECEIVED sang ESTABLISHED. Hai đầu lúc này đã đồng bộ trạng thái và có thể tiếp tục trao đổi dữ liệu TCP.

Luồng sự kiện có thể biểu diễn như sau:

~~~text
Client                                      Server
  |                                           |
  |---- SYN, Seq=1000 ----------------------->|
  |                                           |
  |<--- SYN-ACK, Seq=5000, Ack=1001 ----------|
  |                                           |
  |---- ACK, Seq=1001, Ack=5001 ----X          |
  |                 ACK bị mất                |
  |                                           |
  |        Client: ESTABLISHED                |
  |        Server: SYN-RECEIVED               |
  |                                           |
  |<--- SYN-ACK lặp, Seq=5000, Ack=1001 ------|
  |                                           |
  |---- ACK, Seq=1001, Ack=5001 ------------->|
  |                                           |
  |        Server: ESTABLISHED                |
  |                                           |
  |<=========== Trao đổi dữ liệu ============>|
~~~

Sơ đồ giả định SYN-ACK truyền lại đến được client và ACK gửi lại đến được server. Mạng thực tế có thể làm mất thêm gói, khiến quá trình truyền lại tiếp tục.

## 5. Dữ liệu đầu tiên cũng có thể xác nhận SYN

Trong TCP, ACK có thể đi kèm dữ liệu. Nếu client đã gửi ACK thứ ba nhưng ACK thuần bị mất, ứng dụng phía client vẫn có thể bắt đầu gửi dữ liệu. Segment dữ liệu đầu tiên từ client có thể mang bit ACK và acknowledgment number xác nhận SYN của server:

~~~text
Client -> Server
Flags: ACK, PSH
Seq:   1001
Ack:   5001
Payload: dữ liệu ứng dụng
~~~

Khi server nhận được một segment hợp lệ có ACK xác nhận SYN của nó, server có thể hoàn tất việc chuyển trạng thái sang ESTABLISHED và xử lý dữ liệu theo quy tắc TCP. Đây là một lý do khác khiến mất gói ACK thuần không nhất thiết làm kết nối thất bại.

Ví dụ này chỉ minh họa nguyên tắc ACK có thể được piggyback cùng dữ liệu. Ứng dụng không nên dựa vào việc dữ liệu đầu tiên luôn đến trước lần truyền lại SYN-ACK; thời điểm gửi dữ liệu và các bộ định thời phụ thuộc hệ thống.

## 6. Nếu SYN-ACK truyền lại cũng không đến thì sao?

TCP có thể thử gửi lại SYN-ACK nhiều lần. Nếu mọi lần truyền lại đều thất bại hoặc hết giới hạn chờ, server sẽ từ bỏ trạng thái kết nối đang chờ và giải phóng tài nguyên tương ứng. Chi tiết thời gian và số lần thử do triển khai điều khiển.

Trong tình huống này, client có thể đã chuyển sang ESTABLISHED sau khi gửi ACK thứ ba, nhưng server cuối cùng không giữ được trạng thái kết nối. Khi client gửi dữ liệu, nó có thể không nhận được phản hồi; lần truyền lại dữ liệu có thể tiếp tục cho đến khi kết nối bị báo lỗi hoặc bị đóng. Nếu server đã quên trạng thái kết nối, gói đến sau đó có thể nhận phản hồi RST tùy trạng thái và chính sách của ngăn xếp.

Điều đó cho thấy trạng thái ESTABLISHED ở một đầu không chứng minh đầu kia chắc chắn đã hoàn tất handshake. Phía client biết mình đã gửi ACK; chỉ khi có phản hồi tiếp theo từ server, client mới có thêm bằng chứng server đang tham gia kết nối.

## 7. Phân biệt ACK cuối handshake với ACK dữ liệu

Cả hai đều dùng trường acknowledgment number trong TCP header, nhưng ngữ cảnh khác nhau.

| Đặc điểm | ACK thứ ba của handshake | ACK dữ liệu |
|---|---|---|
| Mục đích | Xác nhận SYN của server | Xác nhận byte dữ liệu đã nhận |
| Thời điểm | Giai đoạn thiết lập kết nối | Sau khi kết nối đã đồng bộ |
| Số thứ tự được xác nhận | SYN tiêu thụ một số thứ tự | Byte tiếp theo được mong đợi trong luồng |
| Khi ACK bị mất | Server có thể gửi lại SYN-ACK | Sender có thể truyền lại dữ liệu khi không nhận được ACK cần thiết |
| Phản hồi thường gặp | Client gửi lại ACK khi nhận SYN-ACK lặp | Receiver có thể ACK lại khi nhận dữ liệu trùng hoặc dữ liệu tiếp theo |

### ACK dữ liệu bị mất không có nghĩa receiver phải truyền lại ACK ngay

TCP ACK thường là ACK tích lũy. Nếu một ACK bị mất nhưng ACK sau đó xác nhận một phạm vi byte lớn hơn, sender vẫn có thể biết dữ liệu trước đó đã được nhận. Nếu sender không nhận được ACK tiến triển, nó có thể dùng retransmission timeout hoặc cơ chế phát hiện mất gói khác để gửi lại dữ liệu.

Khi receiver nhận dữ liệu trùng do sender truyền lại, receiver thường gửi ACK phản ánh byte tiếp theo đang mong đợi. Vì vậy, việc ACK dữ liệu bị mất thường được phục hồi thông qua hoạt động truyền lại dữ liệu và ACK tích lũy, khác với trường hợp handshake nơi server gửi lại SYN-ACK để kích hoạt client xác nhận lại.

## 8. Ảnh hưởng đến hàng đợi kết nối và ứng dụng

Trong thời gian server ở SYN-RECEIVED, yêu cầu kết nối chưa hoàn tất bắt tay. Hệ điều hành thường quản lý các kết nối chờ hoàn tất trong cấu trúc/hàng đợi riêng, có giới hạn tài nguyên.

Nếu ACK cuối thường xuyên bị mất hoặc server không nhận được ACK do firewall hay thiết bị trung gian, số lượng yêu cầu ở trạng thái chờ có thể tăng. Điều này có thể góp phần làm cạn tài nguyên hoặc ảnh hưởng khả năng nhận kết nối mới, đặc biệt khi có lượng lớn SYN không hoàn tất.

Một số hệ thống dùng SYN cookies hoặc kỹ thuật bảo vệ khác để giảm chi phí giữ trạng thái cho các yêu cầu chưa hoàn tất. Các cơ chế này thay đổi cách server quản lý yêu cầu trong giai đoạn bắt tay, nhưng không làm thay đổi nguyên tắc giao thức: server cần nhận được bằng chứng hợp lệ rằng phía client đã nhận SYN-ACK trước khi xem kết nối là hoàn tất.

Ở phía ứng dụng:

- Client có thể thấy thao tác connect thành công sau khi gửi ACK thứ ba, tùy API và hệ điều hành.
- Server thường chỉ đưa kết nối vào hàng đợi accept hoàn tất sau khi bắt tay được xác nhận.
- Một kết nối có thể tạm thời chỉ được một phía xem là ESTABLISHED.
- Nếu quá trình xác nhận không hoàn tất, ứng dụng có thể gặp timeout, lỗi gửi dữ liệu hoặc reset khi tiếp tục trao đổi.

## 9. Chẩn đoán bằng Wireshark và tcpdump

### Dấu hiệu trong Wireshark

Bắt gói ở phía client hoặc server, lọc các gói TCP của địa chỉ và cổng đang điều tra. Một số display filter hữu ích:

- tcp.flags.syn == 1 && tcp.flags.ack == 0 — SYN mở kết nối.
- tcp.flags.syn == 1 && tcp.flags.ack == 1 — SYN-ACK.
- tcp.flags.ack == 1 — segment có bit ACK.
- tcp.analysis.retransmission — các segment Wireshark phân tích là truyền lại.
- tcp.stream == 0 — giới hạn vào một TCP stream cụ thể sau khi xác định đúng stream.

Trong trường hợp ACK thứ ba bị mất, capture tại server có thể cho thấy:

1. SYN từ client.
2. SYN-ACK từ server.
3. Không thấy ACK thứ ba đến server.
4. Một hoặc nhiều SYN-ACK được server gửi lại.

Capture tại client có thể cho thấy SYN-ACK đầu tiên, ACK gửi đi, rồi SYN-ACK lặp lại và ACK được gửi lại. Nếu chỉ bắt gói ở một phía, không thể luôn xác định chắc chắn ACK bị mất ở đâu; gói có thể không được capture, bị lọc hoặc bị mất ở một điểm khác trên đường truyền.

### Lưu capture bằng tcpdump

Trên Linux, có thể lưu lưu lượng TCP của một máy chủ/cổng để mở bằng Wireshark:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w handshake.pcap 'host 192.0.2.10 and tcp port 443'
~~~

Địa chỉ 192.0.2.10 thuộc dải dành cho tài liệu; thay bằng địa chỉ thực trong môi trường được phép kiểm tra. Chọn đúng giao diện và cổng của dịch vụ.

Khi đọc capture, kiểm tra:

- Địa chỉ nguồn/đích và cổng để xác định đúng kết nối.
- Sequence number và acknowledgment number của SYN, SYN-ACK và ACK.
- Thời điểm giữa SYN-ACK đầu tiên và các lần truyền lại.
- ACK thứ ba có xuất hiện tại điểm capture phía server hay không.
- Client có gửi dữ liệu đầu tiên mang ACK trước khi nhận SYN-ACK lặp hay không.
- Có RST, ICMP hoặc lỗi khác xuất hiện sau các lần truyền lại hay không.

Một SYN-ACK lặp là bằng chứng server chưa quan sát được ACK xác nhận tại điểm TCP của nó trước thời điểm truyền lại. Nó không tự chứng minh ACK đã bị mất trên đường truyền: có thể gói không được capture, bị thiết bị trung gian loại bỏ hoặc đường về bị gián đoạn. So sánh capture hai đầu và log hệ thống sẽ giúp khoanh vùng tốt hơn.

## 10. Những nguyên nhân cần kiểm tra

Nếu capture cho thấy server liên tục gửi lại SYN-ACK, hãy xem xét các khả năng sau:

- **Mất gói trên đường client → server:** ACK thứ ba hoặc segment dữ liệu mang ACK bị mất.
- **Firewall hoặc thiết bị trung gian:** chính sách lọc trạng thái, NAT hoặc cân bằng tải xử lý sai gói ACK hoặc làm thay đổi đường đi.
- **Đường đi bất đối xứng:** SYN-ACK đi về một đường, ACK đi theo đường khác và bị lọc ở một thiết bị không có trạng thái phù hợp.
- **Capture không đầy đủ:** điểm bắt gói không nhìn thấy ACK dù server có thể đã nhận ở giao diện khác, hoặc cơ chế offload làm cách hiển thị khác dự kiến.
- **Server quá tải:** xử lý gói, hàng đợi hoặc tài nguyên mạng bị chậm, làm việc nhận/xử lý xác nhận bị trễ.
- **Định tuyến hoặc NAT thay đổi:** ánh xạ địa chỉ/cổng không nhất quán giữa các gói của cùng phiên.

Không nên chỉ tăng timeout hoặc giới hạn retransmission để che triệu chứng. Trước tiên hãy xác định ACK có rời client không, có đến giao diện server không và server có xử lý nó cho đúng socket hay không.

## 11. Những nhầm lẫn thường gặp

- **“ACK thứ ba bị mất thì client lập tức quay về trạng thái SYN-SENT.”** Không đúng. Client đã gửi ACK và chuyển sang ESTABLISHED; server có thể vẫn ở SYN-RECEIVED.
- **“Server gửi lại SYN-ACK nghĩa là nó đang tạo kết nối mới.”** Không đúng. Đây thường là truyền lại phản hồi của cùng lần bắt tay.
- **“ACK cuối bị mất thì phải gửi lại đúng gói ACK ban đầu bằng bộ định thời ACK.”** Trong tình huống handshake, server gửi lại SYN-ACK để kích hoạt xác nhận; client trả lời bằng ACK mới. TCP không cần một bộ định thời truyền lại riêng cho ACK thuần ở client.
- **“Client connect thành công chứng minh server đã nhận ACK.”** Không nhất thiết. API phía client có thể báo kết nối đã thiết lập sau khi gửi ACK, trong khi ACK chưa đến server.
- **“Mọi ACK bị mất đều khiến kết nối đóng.”** Không đúng. ACK tích lũy, truyền lại dữ liệu và ACK đi kèm dữ liệu giúp TCP phục hồi nhiều tình huống.
- **“Thấy SYN-ACK lặp là chắc chắn firewall chặn ACK.”** Chưa đủ bằng chứng. Cần capture ở hai đầu và kiểm tra đường đi, trạng thái socket, NAT và log.

## 12. Tự kiểm tra

**Câu 1:** Sau khi gửi ACK thứ ba nhưng gói bị mất, trạng thái của client và server thường là gì?

**Trả lời:** Client đã chuyển sang ESTABLISHED; server vẫn ở SYN-RECEIVED vì chưa nhận được ACK xác nhận SYN của mình.

**Câu 2:** Server làm gì khi bộ định thời chờ ACK cuối hết hạn?

**Trả lời:** Server truyền lại SYN-ACK của cùng lần bắt tay. Khi client nhận SYN-ACK lặp, client gửi ACK xác nhận lại.

**Câu 3:** Client có thể gửi dữ liệu trước khi nhận SYN-ACK lặp không?

**Trả lời:** Có. Segment dữ liệu đầu tiên có thể mang bit ACK và acknowledgment number xác nhận SYN của server. Nếu server nhận segment hợp lệ đó, nó có thể hoàn tất bắt tay và xử lý dữ liệu.

**Câu 4:** Nếu server tiếp tục không nhận được ACK hoặc dữ liệu mang ACK thì chuyện gì xảy ra?

**Trả lời:** Server có thể truyền lại SYN-ACK theo bộ định thời và cuối cùng từ bỏ yêu cầu đang chờ khi hết giới hạn của triển khai. Client sau đó có thể gặp timeout, lỗi gửi dữ liệu hoặc RST nếu server đã quên trạng thái.

**Câu 5:** Vì sao nên bắt gói ở cả client và server khi điều tra SYN-ACK lặp?

**Trả lời:** Capture phía client cho biết ACK có được gửi ra hay không; capture phía server cho biết ACK có đến được điểm nhận hay không. Đối chiếu hai phía giúp phân biệt mất gói trên đường truyền với thiếu sót của capture hoặc xử lý tại máy.

## Ghi nhớ

ACK thứ ba xác nhận SYN-ACK của server. Nếu ACK bị mất, client có thể đã ở ESTABLISHED trong khi server vẫn ở SYN-RECEIVED. Server sẽ truyền lại SYN-ACK; client nhận ra gói lặp và gửi lại ACK. Dữ liệu đầu tiên từ client cũng có thể mang ACK xác nhận SYN của server. Nếu xác nhận không đến sau các lần truyền lại, server cuối cùng sẽ từ bỏ yêu cầu đang chờ. Khi chẩn đoán, hãy so sánh sequence/ACK number, trạng thái hai đầu, thời điểm retransmission và capture tại cả client lẫn server.

