# Handshake thành công nhưng không truyền được dữ liệu

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao TCP three-way handshake thành công chưa chứng minh ứng dụng có thể trao đổi dữ liệu.
- Phân biệt trạng thái TCP đã thiết lập với trạng thái sẵn sàng của giao thức ứng dụng.
- Lần theo dữ liệu từ lời gọi `send()`/`write()` qua socket buffer, TCP stack, mạng và socket nhận.
- Nhận biết các nguyên nhân như ứng dụng chưa gửi, server chưa `accept()`/đọc, receive window bằng 0, queue bị nghẽn, TLS chưa hoàn tất hoặc middlebox can thiệp.
- Đọc sequence number, ACK, window, retransmission, FIN và RST trong packet capture.
- Dùng `ss`, `tcpdump`, Wireshark và log ứng dụng để khoanh vùng lỗi.
- Xây dựng quy trình chẩn đoán từ hai đầu mà không nhầm lỗi ứng dụng với lỗi đường truyền.

## 1. TCP handshake thành công chứng minh điều gì?

TCP three-way handshake thiết lập trạng thái kết nối giữa hai TCP endpoint. Client gửi SYN, server trả SYN-ACK, rồi client gửi ACK. Sau khi handshake hoàn tất, hai TCP stack có thể trao đổi dữ liệu theo kết nối đã thiết lập.

Handshake thành công cho thấy tại thời điểm đó:

- Client đã gửi được SYN đến một endpoint có thể phản hồi.
- Một TCP stack phía server hoặc thiết bị đại diện đã trả SYN-ACK.
- Client nhận được SYN-ACK và gửi ACK hoàn tất handshake.
- Các tham số TCP cơ bản như sequence number ban đầu, MSS và một số TCP options đã được thương lượng theo khả năng hai bên.

Handshake **không chứng minh** rằng:

- Process ứng dụng phía server đã nhận kết nối hoặc đang chạy khỏe.
- Ứng dụng server đã đọc dữ liệu từ socket.
- Giao thức tầng ứng dụng đã hoàn tất handshake riêng, chẳng hạn TLS hoặc authentication.
- Request có đúng định dạng, đúng cổng logic hoặc được xử lý thành công.
- Đường truyền sẽ không mất packet sau handshake.
- Client và server có thể truyền dữ liệu với tốc độ mong muốn.

Một load balancer, proxy hoặc kernel có thể hoàn tất TCP handshake trước khi request đến được backend ứng dụng. Vì vậy, cần phân biệt TCP connection đã thiết lập với phiên ứng dụng đã sẵn sàng.

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP server / endpoint
    participant A as Server application
    C->>S: SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection ở trạng thái ESTABLISHED
    Note over S,A: Ứng dụng vẫn có thể chưa accept, chưa đọc hoặc chưa sẵn sàng
    C->>S: Application data
    alt Ứng dụng đọc và xử lý
        S->>A: Byte được giao qua socket
        A-->>C: Response theo giao thức ứng dụng
    else Ứng dụng hoặc đường truyền có vấn đề
        Note over C,A: Dữ liệu có thể chờ, bị drop, reset hoặc timeout
    end
~~~

## 2. Phân biệt TCP connection với ứng dụng sẵn sàng

Một kết nối TCP là luồng byte hai chiều. TCP không biết nội dung byte là HTTP request, lệnh điều khiển, thông điệp game hay TLS record. Sau handshake, ứng dụng hai đầu vẫn phải thống nhất giao thức, framing, encoding và trạng thái phiên.

Ví dụ, một HTTPS client có thể hoàn tất TCP handshake đến cổng 443 nhưng chưa truyền HTTP request. Trước HTTP, client và server còn phải hoàn tất TLS handshake. Nếu TLS certificate không hợp lệ, cipher suite không tương thích hoặc một bên không gửi tiếp TLS message, TCP vẫn có thể ở trạng thái ESTABLISHED trong một khoảng thời gian.

Các lớp cần kiểm tra theo thứ tự:

| Lớp | Câu hỏi chẩn đoán |
|---|---|
| TCP handshake | SYN, SYN-ACK và ACK có hoàn tất không? |
| TCP data transfer | Có segment mang payload không? Sequence/ACK có tiến triển không? |
| Socket API | Ứng dụng có gọi `send()`/`write()` và có đọc được byte không? |
| TLS hoặc protocol handshake | TLS/STARTTLS/authentication có hoàn tất không? |
| Application framing | Header, length prefix, delimiter hoặc message ID có hợp lệ không? |
| Application processing | Request có vào worker và được xử lý không? |

Đừng kết luận “mạng không truyền dữ liệu” chỉ vì ứng dụng không nhận response. Có thể client chưa gửi request, server đang chờ byte còn thiếu, parser chờ delimiter, hoặc ứng dụng đã nhận nhưng chưa trả lời.

## 3. Bắt đầu từ hai phía ứng dụng

Trước khi phân tích packet, xác nhận hai process thực sự thực hiện thao tác I/O.

### Phía client

Ghi lại các mốc sau với request ID và timestamp:

1. Bắt đầu connect và thời điểm connect hoàn tất.
2. Bắt đầu TLS hoặc application handshake nếu có.
3. Thời điểm ứng dụng gọi `send()`/`write()`.
4. Số byte mà lời gọi ghi chấp nhận; xử lý partial write nếu API có thể ghi một phần.
5. Thời điểm bắt đầu chờ response và timeout áp dụng.
6. Số byte thực tế đọc được, EOF, reset hoặc timeout.

Lời gọi `send()` thành công thường chỉ cho biết dữ liệu đã được chấp nhận vào buffer của socket hoặc runtime; nó không chứng minh packet đã rời NIC, server đã nhận hay nghiệp vụ đã xử lý xong.

### Phía server

Kiểm tra:

- Listener có bind đúng địa chỉ/cổng không?
- Server có `accept()` kết nối mới không, hay chỉ TCP stack đã hoàn tất handshake?
- Socket đã accept có được chuyển đến worker không?
- Worker có gọi `read()`/`recv()` không?
- Parser có chờ đủ header hoặc payload theo framing không?
- Queue công việc, thread pool hoặc event loop có bị nghẽn không?
- Server có gửi response không, và response có được ghi hết vào socket không?

Log nên ghi endpoint cục bộ/từ xa, connection ID, request ID, byte count và lý do đóng. Tránh log toàn bộ payload nhạy cảm chỉ để chẩn đoán.

## 4. Kiểm tra có payload TCP sau handshake hay không

Mở packet capture và lọc đúng luồng TCP. Sau handshake, tìm segment có payload (`tcp.len > 0`). Nếu chỉ thấy SYN, SYN-ACK, ACK rồi không có payload, có thể ứng dụng chưa gửi dữ liệu, đang chờ bước giao thức khác hoặc log/capture chưa chọn đúng interface.

Nếu thấy client gửi payload:

- Kiểm tra sequence number có tăng theo số byte đã gửi không.
- Kiểm tra server có ACK xác nhận các byte đó không.
- Kiểm tra ACK có tiến triển hay lặp lại cùng một giá trị.
- Kiểm tra server có gửi payload ngược lại không.
- Kiểm tra retransmission, duplicate ACK, zero window và RST.

Nếu thấy server ACK payload nhưng ứng dụng không phản hồi, điều đó cho thấy TCP stack phía server đã nhận dữ liệu vào phạm vi TCP của nó. Nó chưa chứng minh process đã đọc hoặc xử lý byte. Kiểm tra socket receive queue, scheduling, parser và worker.

Display filter Wireshark hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.stream == 0` | Cô lập một TCP stream cụ thể. |
| `tcp.len > 0` | Chỉ hiển thị segment có payload TCP. |
| `tcp.flags.syn == 1` | Xem SYN/SYN-ACK trong handshake. |
| `tcp.analysis.retransmission` | Tìm retransmission được Wireshark nhận diện. |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK. |
| `tcp.analysis.zero_window` | Tìm thông báo receive window bằng 0. |
| `tcp.flags.reset == 1` | Tìm TCP RST. |
| `tcp.flags.fin == 1` | Tìm FIN khi một phía đóng chiều gửi. |

Tên field hoặc cách phân tích có thể thay đổi theo phiên bản Wireshark. Nếu filter không được nhận diện, chọn packet và kiểm tra trường trong cây TCP.

## 5. Nguyên nhân 1: ứng dụng chưa gửi dữ liệu

Một TCP socket có thể ở trạng thái ESTABLISHED trong khi client chưa gọi `send()` hoặc `write()`. Điều này thường xảy ra khi:

- Ứng dụng đang chờ người dùng hoặc một sự kiện khác.
- TLS handshake hoặc authentication chưa hoàn tất.
- Client đang chờ token, DNS lookup phụ, service discovery hoặc response của một giao thức khác.
- Logic ứng dụng bị deadlock hoặc worker chưa được lập lịch.
- Dữ liệu đã được tạo nhưng còn nằm trong buffer của framework và chưa flush theo cơ chế của framework.

Kiểm tra log ngay trước và sau lời gọi ghi. Nếu không có lời gọi ghi và capture cũng không có payload, TCP stack không có dữ liệu ứng dụng để truyền. Tập trung vào state machine và thread của client thay vì điều tra retransmission.

Với Java `OutputStream`, `flush()` đẩy dữ liệu trong buffer của stream xuống lớp bên dưới, nhưng không phải TCP ACK. Với thư viện async, cần kiểm tra callback hoàn tất write và queue nội bộ; việc enqueue message chưa chắc đồng nghĩa message đã được đưa xuống socket.

## 6. Nguyên nhân 2: server chưa accept hoặc chưa đọc

TCP handshake có thể hoàn tất trong kernel trước khi server process gọi `accept()`. Kết nối có thể nằm trong accept queue trong một khoảng thời gian. Nếu server quá tải, backlog đầy hoặc process không chạy, client có thể thấy connect thành công nhưng request không được ứng dụng xử lý kịp.

Sau khi accept, server có thể không đọc socket vì:

- Worker pool hết thread hoặc queue công việc đầy.
- Event loop không đăng ký hoặc xử lý `OP_READ`.
- Thread bị block bởi lock, I/O khác hoặc xử lý nghiệp vụ lâu.
- Ứng dụng đang chờ đủ frame nhưng client chưa gửi đủ byte.
- Socket receive buffer đầy hoặc ứng dụng đọc chậm.

Trên Linux, xem listener và kết nối:

~~~bash
ss -ltnp
ss -tnp state established
~~~

Trong output của `ss`, listener có thể hiển thị hàng đợi accept đang dùng và giới hạn backlog ở cột tương ứng; chi tiết phụ thuộc phiên bản. Kiểm tra thêm log server, thread dump và metrics worker. Không suy ra process đã xử lý request chỉ từ việc `ss` hiển thị ESTABLISHED.

## 7. Nguyên nhân 3: framing khiến một bên chờ byte còn thiếu

TCP không bảo toàn ranh giới message. Giả sử client gửi header length-prefix 4 byte khai báo payload dài 1.000 byte. Nếu client chỉ gửi 600 byte rồi dừng, server có thể đã ACK tất cả 604 byte hiện có nhưng parser vẫn chờ 400 byte còn lại.

Trong trường hợp này:

- TCP handshake thành công.
- Packet mang dữ liệu đến server và được ACK.
- TCP connection vẫn có thể ở ESTABLISHED.
- Ứng dụng server không trả lời vì frame chưa hoàn chỉnh.

Các lỗi framing phổ biến:

- Hai đầu dùng byte order khác nhau khi đọc length.
- Một bên tính length gồm header, bên kia hiểu length chỉ gồm payload.
- Sai charset hoặc delimiter khiến parser không tìm thấy điểm kết thúc.
- Client gửi header nhưng không gửi đủ body.
- Parser đọc một lần rồi giả định đã nhận toàn bộ frame.
- Length không hợp lệ khiến parser cấp phát quá lớn hoặc chờ vô hạn.

Đặt giới hạn frame, read deadline và kiểm tra parser state. Với NIO, giữ byte chưa xử lý bằng `compact()` hoặc buffer tương đương; không `clear()` khi frame còn thiếu.

## 8. Nguyên nhân 4: receive window bằng 0 hoặc cửa sổ quá nhỏ

TCP flow control dùng receive window để receiver thông báo lượng dữ liệu mới mà nó có thể tiếp nhận. Nếu ứng dụng nhận chậm và receive buffer đầy, receiver có thể quảng bá **zero window**. Sender phải tạm dừng gửi dữ liệu mới cho đến khi receiver mở lại cửa sổ, ngoài một số probe theo quy tắc TCP.

Dấu hiệu:

- Wireshark hiển thị `TCP Window Full` hoặc `ZeroWindow`/`Window Update` tùy trường hợp.
- Receiver quảng bá window bằng 0.
- Sender ngừng truyền payload mới hoặc gửi zero-window probe theo thời gian.
- Ứng dụng nhận không đọc socket hoặc đọc quá chậm.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: TCP data
    R-->>S: ACK, Window = 0
    Note over S: Tạm dừng gửi dữ liệu mới
    S->>R: Zero-window probe (khi cần)
    R-->>S: Window Update, Window > 0
    S->>R: Tiếp tục gửi dữ liệu
~~~

Đây thường là dấu hiệu receiver không tiêu thụ dữ liệu đủ nhanh, socket buffer hoặc ứng dụng nhận bị nghẽn. Kiểm tra receive queue, thread xử lý, GC pause, CPU saturation và backpressure. Không chỉ tăng socket buffer mà bỏ qua nguyên nhân ứng dụng đọc chậm; buffer lớn hơn có thể chỉ trì hoãn thời điểm nghẽn xuất hiện.

## 9. Nguyên nhân 5: congestion, packet loss hoặc retransmission

TCP congestion control giới hạn lượng dữ liệu đang bay để tránh làm quá tải đường truyền. Khi packet bị mất hoặc có dấu hiệu congestion, sender có thể giảm congestion window và truyền lại dữ liệu cần thiết. Vì vậy, kết nối đã thiết lập vẫn có thể truyền rất chậm hoặc tạm thời không tiến triển.

Kiểm tra:

- Retransmission và fast retransmission.
- Duplicate ACK hoặc SACK block nếu được thương lượng.
- RTT tăng bất thường hoặc biến động lớn.
- Congestion window và bytes in flight nếu công cụ/endpoint cung cấp.
- Packet loss ở interface, NIC, router hoặc đường truyền không dây.
- Pacing, shaping hoặc QoS đang giới hạn tốc độ.

Một packet capture ở sender có retransmission không tự chứng minh packet gốc mất trên mạng; receiver capture có thể bỏ lỡ packet do capture drops. So sánh hai đầu và kiểm tra bộ đếm drop của công cụ.

Nếu handshake thành công nhưng payload bị retransmit liên tục, kiểm tra đường truyền sau thời điểm handshake, MTU/PMTUD, firewall và thiết bị trung gian. Đừng chỉ kiểm tra khả năng mở cổng vì SYN/SYN-ACK có thể đi qua trong khi data packet bị xử lý khác.

## 10. Nguyên nhân 6: TLS hoặc giao thức ứng dụng chưa hoàn tất

Với HTTPS, TCP handshake chỉ là bước đầu. Client tiếp tục TLS handshake để xác thực server, thương lượng cipher/key và hoàn tất bảo vệ dữ liệu. Nếu TLS handshake bị treo, TCP vẫn có thể được thiết lập nhưng HTTP request chưa được gửi.

Các nguyên nhân có thể gồm:

- Server không gửi tiếp TLS handshake message.
- Certificate, hostname hoặc trust chain không hợp lệ.
- Client/server không có cipher suite hoặc TLS version chung.
- Middlebox chặn hoặc làm hỏng TLS record.
- Server cần client certificate nhưng client không cung cấp phù hợp.
- TLS inspection proxy hoặc load balancer có lỗi cấu hình.
- MTU/PMTUD làm mất một packet chứa TLS handshake lớn, dẫn đến retransmission hoặc timeout.

Trong Wireshark, có thể quan sát TLS handshake metadata nếu packet được nhận diện, nhưng payload TLS thường được mã hóa sau khi khóa sẵn sàng. Dùng log TLS của client/server hoặc TLS key log trong môi trường được phép để giải mã khi cần. Không kết luận TLS thành công chỉ từ TCP ACK.

Với giao thức khác, có thể có bước application greeting, STARTTLS, authentication, protocol version negotiation hoặc subscription. Xác định chính xác byte/message mà hai bên đang chờ.

## 11. Nguyên nhân 7: firewall, NAT, proxy hoặc load balancer xử lý data khác handshake

Một số middlebox xử lý SYN và data packet theo policy khác nhau. Ví dụ:

- Load balancer hoàn tất TCP handshake ở frontend nhưng backend connection chưa được tạo hoặc backend đang lỗi.
- Firewall cho phép thiết lập connection nhưng rule/inspection chặn payload theo signature hoặc policy tầng ứng dụng.
- NAT mapping bị thay đổi hoặc hết hạn sau một khoảng idle.
- Proxy yêu cầu TLS hoặc authentication riêng trước khi chuyển tiếp request.
- MTU hoặc fragmentation khiến packet data lớn bị drop dù SYN/SYN-ACK nhỏ vẫn đi qua.
- Thiết bị có state table quá tải và bắt đầu drop packet mới hoặc packet thuộc flow.

Trong mô hình proxy L7, có hai TCP connection độc lập: client-to-proxy và proxy-to-backend. Handshake ở phía client không chứng minh handshake backend thành công. Cần capture/log ở cả frontend và backend hoặc xem metrics của load balancer.

Kiểm tra tuple trước/sau NAT, backend health, connection pool, idle timeout, firewall counters và log reset/drop. Nếu có thể, capture tại hai phía của thiết bị nghi ngờ để xác định packet có đi qua hay không.

## 12. MTU, MSS và Path MTU Discovery

SYN/SYN-ACK thường nhỏ, còn data packet có thể lớn hơn đáng kể. Do đó, handshake có thể thành công dù packet data bị drop vì MTU, tunnel overhead hoặc lỗi Path MTU Discovery (PMTUD).

Các dấu hiệu:

- Request nhỏ hoạt động nhưng payload lớn bị treo.
- Một số segment nhỏ được ACK, nhưng các segment lớn hơn bị retransmit.
- ICMP “Fragmentation Needed” trong IPv4 hoặc ICMPv6 “Packet Too Big” không đến được sender.
- VPN/tunnel làm giảm MTU hiệu dụng nhưng endpoint vẫn gửi packet quá lớn.

Kiểm tra MSS được thương lượng trong SYN, MTU trên interface/tunnel, ICMP cần thiết cho PMTUD và packet size thực tế. Không chặn toàn bộ ICMP một cách máy móc; một số thông báo ICMP là cần thiết để hoạt động mạng chính xác.

Nếu chỉ payload lớn bị lỗi, hãy thử có kiểm soát với kích thước nhỏ hơn, đồng thời capture ở hai đầu. Không coi việc giảm MSS thủ công là giải pháp đầu tiên nếu chưa xác định nguyên nhân.

## 13. FIN, RST và half-close

Một kết nối có thể được thiết lập rồi một phía đóng chiều gửi trước khi ứng dụng trao đổi xong. TCP hỗ trợ half-close: một endpoint gửi FIN để báo không gửi thêm byte, nhưng vẫn có thể nhận dữ liệu ở chiều ngược lại.

- **FIN:** đóng graceful một chiều; peer có thể đọc hết dữ liệu trước FIN rồi nhận EOF.
- **RST:** reset kết nối; thường làm thao tác socket thất bại ngay hoặc làm mất dữ liệu chưa được giao ở tầng ứng dụng.
- **EOF:** ứng dụng đọc thấy hết luồng ở chiều nhận; đây là biểu hiện API của việc peer đã đóng chiều gửi, không nhất thiết toàn bộ kết nối đã đóng.

Nếu handshake thành công rồi server gửi FIN/RST ngay, xem log server, policy, protocol validation và thiết bị trung gian. Nếu client gửi FIN trước khi gửi request hoàn chỉnh, server có thể kết thúc parser theo giao thức hoặc trả lỗi.

## 14. Quy trình chẩn đoán có hệ thống

Thực hiện theo thứ tự để tránh điều tra sai lớp:

1. **Xác nhận đúng endpoint:** IP, port, protocol, DNS result, route và interface.
2. **Xác nhận TCP handshake:** SYN, SYN-ACK, ACK có hoàn tất không? Ghi thời gian và tuple.
3. **Xác nhận ứng dụng có gửi:** log lời gọi write/send, byte count và thời điểm flush/enqueue.
4. **Kiểm tra payload tại sender capture:** có segment `tcp.len > 0` rời interface không?
5. **Kiểm tra payload tại receiver capture:** cùng sequence range có đến điểm nhận không?
6. **Kiểm tra ACK:** receiver TCP stack có ACK dữ liệu không? Window có bằng 0 hoặc nhỏ không?
7. **Kiểm tra ứng dụng server:** accept, read, parser, worker, queue và response log.
8. **Kiểm tra TLS/application handshake:** xác định message cuối cùng mỗi bên gửi/nhận.
9. **Kiểm tra retransmission, RST, FIN, MTU và middlebox:** đối chiếu capture/log hai phía.
10. **Thử request nhỏ và lớn có kiểm soát:** giúp phân biệt lỗi framing, MTU và giới hạn kích thước.
11. **Ghi kết luận theo bằng chứng:** chỉ rõ packet cuối cùng nhìn thấy ở mỗi điểm, byte count, ACK state, clock offset và phần còn chưa xác định.

~~~mermaid
flowchart TD
    A[TCP handshake thành công] --> B{Có payload từ client?}
    B -->|Không| C[Kiểm tra client state, TLS/app handshake, write queue]
    B -->|Có| D{Payload đến receiver capture?}
    D -->|Không| E[Kiểm tra route, loss, firewall, NAT, MTU và capture drops]
    D -->|Có| F{TCP ACK tiến triển?}
    F -->|Không| G[Kiểm tra receiver, loss, zero window và retransmission]
    F -->|Có| H{Server application đọc được?}
    H -->|Không| I[Kiểm tra socket queue, accept, worker, event loop]
    H -->|Có| J{Application response được tạo?}
    J -->|Không| K[Kiểm tra parser, TLS/app protocol và nghiệp vụ]
    J -->|Có| L[Kiểm tra write queue và chiều response]
~~~

## 15. Bộ công cụ kiểm tra

### Linux

~~~bash
# Listener TCP và tiến trình sở hữu socket
ss -ltnp

# Kết nối TCP đang tồn tại
ss -tnp state established

# Xem thông tin TCP chi tiết như RTT, retransmission và queue
ss -tinm

# Capture một flow TCP; thay interface, host và port theo môi trường
sudo tcpdump -i eth0 -nn -s 0 'host 203.0.113.20 and tcp port 443' -w flow.pcap
~~~

`ss` hiển thị trạng thái socket ở host đang chạy lệnh; nó không hiển thị state của NAT hoặc load balancer ở nơi khác. `tcpdump` chỉ ghi packet mà interface/filter/capture engine quan sát được. Kiểm tra thống kê packet drops khi kết thúc capture.

### Windows PowerShell

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State Listen
~~~

Đối chiếu `LocalAddress`, `LocalPort`, `RemoteAddress`, `RemotePort`, `State` và `OwningProcess`. Sau đó dùng PID để xác định process và kiểm tra log/thread của ứng dụng.

### Kiểm tra nhanh bằng công cụ ứng dụng

- `curl -v` giúp quan sát DNS, connect, TLS và HTTP ở mức client; với HTTPS, chú ý giai đoạn nào dừng.
- `openssl s_client -connect host:port -servername host` có thể kiểm tra TLS handshake và certificate; chỉ dùng khi endpoint thực sự nói TLS.
- `nc`/`ncat` có thể kiểm tra kết nối TCP cơ bản, nhưng không chứng minh giao thức ứng dụng hoạt động.
- Log ứng dụng cần ghi request ID, endpoint, byte count, timeout và exception để liên kết với packet capture.

Không dùng một lệnh probe duy nhất để kết luận toàn bộ đường truyền tốt. Ví dụ `nc` connect thành công chỉ xác nhận TCP handshake, không xác nhận server hiểu HTTP, TLS hoặc protocol riêng.

## 16. Ví dụ đọc một timeline

Giả sử capture và log cho thấy:

| Thời điểm tương đối | Quan sát |
|---:|---|
| 0 ms | Client gửi SYN. |
| 12 ms | Server trả SYN-ACK. |
| 13 ms | Client gửi ACK; TCP connection được thiết lập. |
| 14 ms | Client gửi 200 byte payload. |
| 26 ms | Server trả ACK cho 200 byte. |
| 27 ms | Không có response payload từ server. |
| 5.000 ms | Client báo request timeout. |

Kết luận hợp lý từ timeline: TCP stack phía server đã ACK 200 byte, nên dữ liệu đã đến TCP endpoint server. Nhưng chưa có bằng chứng process ứng dụng đã đọc hoặc xử lý request. Cần xem server socket queue, log read/parser, worker và application protocol. Không thể kết luận network drop ở chiều đi chỉ từ việc không có response.

Một timeline khác có SYN/SYN-ACK/ACK, client gửi payload và retransmit nhiều lần nhưng server không ACK. Khi đó, ưu tiên điều tra packet data trên đường đi, firewall, MTU, capture point và receiver host. Hai tình huống có cùng triệu chứng ở client nhưng nguyên nhân ở các lớp khác nhau.

## 17. Những nhầm lẫn thường gặp

- **“Connect thành công nghĩa là service hoạt động.”** TCP stack có thể chấp nhận connection dù ứng dụng chưa accept, chưa đọc hoặc giao thức tầng trên chưa sẵn sàng.
- **“`send()` trả số byte nghĩa là server đã nhận.”** Nó thường chỉ xác nhận byte được chấp nhận vào buffer phía gửi.
- **“ACK nghĩa là ứng dụng đã xử lý request.”** TCP ACK xác nhận byte ở tầng transport, không phải kết quả nghiệp vụ.
- **“Không có response nghĩa là request không đến server.”** Server có thể đã ACK nhưng ứng dụng bị treo, parser chờ frame hoặc worker queue nghẽn.
- **“Handshake nhỏ thành công chứng minh MTU đúng.”** Payload lớn có thể gặp lỗi MTU/PMTUD mà handshake không gặp.
- **“TCP ESTABLISHED chứng minh NAT/firewall vẫn giữ state.”** Middlebox có thể đã xóa state trong khi endpoint chưa biết.
- **“Chỉ cần xem capture ở client.”** Cần capture hoặc telemetry phía server để biết packet có đến và được ACK hay không.
- **“Một lần read nhận đủ request.”** TCP là byte stream; parser phải xử lý partial read và framing.
- **“Zero window là lỗi mạng bên ngoài.”** Nó thường chỉ ra receiver không tiêu thụ dữ liệu kịp; cần kiểm tra ứng dụng và socket buffer.
- **“`nc` connect thành công là kiểm tra xong service.”** Nó chỉ kiểm tra TCP connect, không kiểm tra TLS hoặc giao thức ứng dụng.

## Ghi nhớ

TCP three-way handshake thành công chỉ chứng minh hai TCP endpoint đã thiết lập trạng thái kết nối tại thời điểm đó. Để tìm lý do không truyền được dữ liệu, hãy lần theo từng lớp: client có gọi write không, payload có rời sender không, receiver có thấy và ACK không, ứng dụng có accept/read/parse không, TLS hoặc application handshake có hoàn tất không, và response có được ghi ra không. Kiểm tra sequence/ACK, retransmission, receive window, FIN/RST, MTU và middlebox bằng capture hai đầu. Kết hợp packet với socket state, byte count, request ID, worker/queue metrics và log ứng dụng. Không đồng nhất TCP ACK với việc ứng dụng đã xử lý request; chỉ kết luận theo điểm quan sát cuối cùng có bằng chứng.
