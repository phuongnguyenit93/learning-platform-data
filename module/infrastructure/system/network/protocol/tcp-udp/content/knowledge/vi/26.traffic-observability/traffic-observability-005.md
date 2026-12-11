# Đọc handshake, payload, ACK, FIN và RST theo thời gian

Packet capture là bản ghi các packet được quan sát tại một điểm trên đường truyền. Để hiểu một phiên TCP, hãy sắp xếp packet theo thời gian rồi đọc từng chiều: địa chỉ/cổng nguồn và đích, cờ TCP, sequence number, acknowledgment number, payload length và khoảng thời gian giữa các packet. Cách đọc theo timeline giúp nhận ra kết nối được thiết lập thế nào, byte nào được xác nhận, dữ liệu có bị retransmit hay không và kết nối kết thúc có trật tự hay bị reset.

TCP là byte stream. Packet capture cho thấy segment TCP, không trực tiếp cho biết ranh giới message của ứng dụng. Một lần `send()` có thể xuất hiện thành nhiều segment; nhiều lần ghi có thể được gom vào một segment. ACK xác nhận byte ở tầng TCP đã được nhận theo sequence space, không chứng minh ứng dụng đích đã parse hoặc xử lý request. FIN biểu thị một phía kết thúc gửi dữ liệu có trật tự; RST hủy trạng thái kết nối đột ngột.

Sau bài học, bạn có thể:

- Đọc tuple nguồn/đích và sắp xếp packet thành timeline hai chiều.
- Nhận biết SYN, SYN-ACK và ACK trong TCP three-way handshake.
- Theo dõi sequence number và acknowledgment number theo số byte.
- Phân biệt ACK thuần, ACK gộp, duplicate ACK và retransmission.
- Nhận biết payload TCP và hiểu giới hạn khi suy ra message ứng dụng.
- Đọc FIN, ACK và RST trong các tình huống đóng kết nối.
- Phân biệt TCP control flags với UDP datagram.
- Dùng Wireshark và tcpdump để lọc, kiểm tra và chẩn đoán một phiên.

## 1. Bắt đầu từ tuple và hướng truyền

Trước khi đọc cờ TCP, xác định đúng phiên bằng địa chỉ IP và port ở hai đầu. Một kết nối TCP được nhận diện bởi bộ bốn địa chỉ/cổng nguồn và đích, cùng protocol TCP; trên một host, nhiều connection có thể cùng dùng server port nhưng khác client ephemeral port.

Ví dụ:

```text
Client: 192.0.2.10:51514
Server: 198.51.100.20:443
Protocol: TCP
```

Trong packet từ client đến server:

- Source: `192.0.2.10:51514`
- Destination: `198.51.100.20:443`

Trong packet chiều ngược lại, source và destination đảo nhau. Khi đọc timeline, luôn phân biệt chiều client-to-server và server-to-client; ACK có thể xuất hiện ở cả hai chiều.

Một số khái niệm:

| Trường | Ý nghĩa |
|---|---|
| Source/Destination IP | Địa chỉ mạng của hai đầu packet tại điểm capture |
| Source/Destination port | Endpoint ứng dụng ở tầng transport |
| Flags | Các bit điều khiển như SYN, ACK, FIN, RST, PSH, URG, ECE, CWR |
| Sequence number | Vị trí bắt đầu của segment trong TCP sequence space; nếu có payload thì đây là vị trí byte đầu tiên, còn SYN/FIN cũng tiêu thụ một số thứ tự |
| Acknowledgment number | Số thứ tự byte tiếp theo mà bên gửi ACK đang mong đợi nhận |
| TCP payload length | Số byte dữ liệu ứng dụng nằm trong segment |
| Window | Receive window được quảng bá, giới hạn lượng byte chưa được ACK mà peer nên gửi |

Packet capture có thể được thực hiện trước hoặc sau NAT. Vì vậy, địa chỉ/cổng quan sát được có thể là địa chỉ private hoặc public tùy vị trí capture.

## 2. Đọc TCP three-way handshake

Một kết nối TCP thông thường bắt đầu bằng ba bước:

1. Client gửi SYN để yêu cầu mở kết nối và thông báo Initial Sequence Number (ISN) của mình.
2. Server trả SYN-ACK, xác nhận SYN của client và công bố ISN của server.
3. Client gửi ACK xác nhận SYN của server.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S-->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over C,S: TCP connection established
```

SYN tiêu thụ một vị trí trong sequence space dù không mang payload ứng dụng. Vì vậy, ACK của SYN có giá trị ISN + 1.

Trong Wireshark, handshake thường có thể lọc bằng:

```text
tcp.flags.syn == 1
```

Để xem packet có cả SYN và ACK:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 1
```

### 2.1. Ví dụ sequence number cụ thể

Giả sử client chọn ISN `1000`, server chọn ISN `5000`:

| Bước | Hướng | Flags | Seq | Ack | Ý nghĩa |
|---|---|---|---:|---:|---|
| 1 | Client → Server | SYN | 1000 | — | Client bắt đầu kết nối |
| 2 | Server → Client | SYN, ACK | 5000 | 1001 | Server xác nhận SYN client và gửi SYN của mình |
| 3 | Client → Server | ACK | 1001 | 5001 | Client xác nhận SYN server |

Sau bước 3, cả hai phía đã xác nhận SYN của phía kia. Sequence number đầu tiên dành cho payload của client là `1001`; của server là `5001`.

Các con số trong capture thực tế thường được Wireshark hiển thị ở dạng relative sequence number để dễ theo dõi. Giá trị tương đối được tính từ ISN của mỗi chiều; bật/tắt relative sequence number có thể làm con số hiển thị khác nhưng không thay đổi byte thực tế trên đường truyền.

### 2.2. TCP options trong handshake

SYN và SYN-ACK thường chứa TCP options để thương lượng hoặc thông báo đặc tính kết nối, ví dụ:

- MSS (Maximum Segment Size): payload TCP tối đa mà bên gửi muốn nhận trong một segment.
- Window Scale: hệ số mở rộng receive window.
- SACK Permitted: thông báo hỗ trợ Selective Acknowledgment.
- Timestamps: hỗ trợ đo thời gian và một số cơ chế bảo vệ sequence space.

Nếu handshake thất bại, hãy kiểm tra SYN có đến server không, SYN-ACK có được gửi về không, client có trả ACK không và có RST/ICMP/firewall drop nào xuất hiện. Chỉ thấy SYN lặp lại chưa đủ để kết luận server không chạy; packet có thể bị mất hoặc response bị chặn trên đường về.

## 3. Sequence number đếm byte, không đếm packet

TCP sequence number biểu thị vị trí trong luồng byte. Nếu một segment mang 500 byte bắt đầu ở sequence number 1001, byte tiếp theo sau segment đó có sequence number 1501.

Ví dụ:

```text
Client -> Server
Segment A: Seq=1001, Len=500  -> byte 1001..1500
Segment B: Seq=1501, Len=300  -> byte 1501..1800
```

TCP không yêu cầu mỗi segment có cùng kích thước. Segment có thể nhỏ hơn MSS, và một lần ghi của ứng dụng có thể được chia thành nhiều segment. Ngược lại, dữ liệu từ nhiều lần ghi có thể được gom lại trước khi phát.

Quy tắc theo dõi:

- Payload length dương làm sequence number tiến lên bằng số byte payload.
- SYN tiêu thụ một số thứ tự.
- FIN tiêu thụ một số thứ tự.
- ACK-only segment không có payload và không làm sequence number tiến lên.
- Retransmission gửi lại cùng một vùng sequence space; nó không tạo byte mới trong stream.

Sequence number là số 32 bit và có thể wrap-around. Wireshark thường dùng relative sequence numbers để người phân tích không phải đọc số lớn và xử lý wrap thủ công.

## 4. Đọc acknowledgment number

ACK number là số thứ tự byte tiếp theo mà receiver mong đợi. ACK `1501` có nghĩa receiver đã nhận liên tục các byte đến `1500` trong sequence space đó và đang chờ byte `1501`.

Giả sử server nhận được segment `Seq=1001, Len=500`. Nếu mọi byte trước đó đã có đủ, server có thể gửi `Ack=1501`.

```text
Client -> Server: Seq=1001, Len=500
Server -> Client: Ack=1501
```

ACK TCP cơ bản là cumulative: nó xác nhận một dải byte liên tục tính từ đầu vùng chưa xác nhận. Nếu một segment bị thiếu nhưng các segment sau đến, ACK cumulative có thể tiếp tục lặp cùng một giá trị vì vẫn còn gap.

ACK không xác nhận ứng dụng đã xử lý dữ liệu. Nó thường phản ánh dữ liệu đã đến TCP receive path và được TCP chấp nhận theo trạng thái kết nối. Ứng dụng có thể chưa gọi `recv()`, chưa parse frame hoặc đã gặp lỗi nghiệp vụ sau đó.

## 5. ACK thuần, delayed ACK và piggyback ACK

ACK có thể được gửi trong segment riêng hoặc kết hợp với dữ liệu chiều ngược lại.

- **Pure ACK:** segment có cờ ACK nhưng không mang payload.
- **Delayed ACK:** receiver trì hoãn ACK trong một khoảng ngắn để có thể xác nhận nhiều segment hoặc kết hợp ACK với dữ liệu gửi ngược chiều, theo thuật toán của hệ điều hành.
- **Piggyback ACK:** ACK được mang cùng segment có payload chiều ngược lại.
- **Cumulative ACK:** xác nhận toàn bộ byte liên tục đến trước ACK number.

Không phải mỗi segment dữ liệu đều cần một ACK riêng. Vì vậy, khi đọc capture, đừng đếm số ACK để suy ra chính xác số lần `recv()` hoặc số message ứng dụng.

Một ACK có thể xác nhận nhiều segment đã đến. Khoảng thời gian giữa data và ACK phụ thuộc delayed ACK, tải, ứng dụng, hệ điều hành và đường truyền. Nếu cần điều tra latency, xem timeline hai chiều và đối chiếu thời điểm ứng dụng gửi/nhận.

## 6. Duplicate ACK, SACK và retransmission

Nếu receiver nhận được byte ở phía sau một khoảng trống, nó không thể xác nhận dải byte chưa nhận. Nó có thể tiếp tục gửi ACK với cùng acknowledgment number. Nhiều ACK lặp như vậy thường được gọi là duplicate ACK.

Sender có thể dùng duplicate ACK để suy đoán segment bị mất và retransmit trước khi retransmission timeout hết hạn (fast retransmit). Nếu không nhận được xác nhận trong thời gian phù hợp, sender cũng có thể retransmit khi RTO hết hạn.

SACK (Selective Acknowledgment) cho phép receiver thông báo thêm những block byte đã nhận ngoài dải cumulative ACK. Điều này giúp sender biết chính xác vùng nào đã đến và vùng nào còn thiếu, đặc biệt khi nhiều segment bị mất.

Trong Wireshark, có thể tìm dấu hiệu:

```text
tcp.analysis.duplicate_ack
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.options.sack
```

Các nhãn phân tích của Wireshark là heuristic dựa trên packet capture. Capture thiếu packet, capture ở giữa đường, offload hoặc packet đến không đúng thứ tự tại điểm capture có thể làm nhãn gây hiểu nhầm. Hãy xem sequence/ACK và timestamp thực tế trước khi kết luận.

## 7. Ví dụ timeline có payload và ACK

Giả sử handshake đã hoàn tất như ví dụ ISN ở trên. Client gửi 5 byte `HELLO`; server phản hồi 2 byte `OK`:

| Thời điểm | Hướng | Flags | Seq | Ack | Payload length | Diễn giải |
|---|---|---|---:|---:|---:|---|
| t1 | Client → Server | ACK, PSH | 1001 | 5001 | 5 | Client gửi `HELLO` |
| t2 | Server → Client | ACK | 5001 | 1006 | 0 | Server xác nhận 5 byte client |
| t3 | Server → Client | ACK, PSH | 5001 | 1006 | 2 | Server gửi `OK` |
| t4 | Client → Server | ACK | 1006 | 5003 | 0 | Client xác nhận 2 byte server |

Từ timeline:

- Client bắt đầu payload ở Seq 1001 vì SYN đã tiêu thụ Seq 1000.
- `HELLO` dài 5 byte nên byte tiếp theo client sẽ gửi có Seq 1006.
- Server gửi Ack 1006 để xác nhận đã nhận đủ 5 byte.
- Server bắt đầu payload ở Seq 5001 vì SYN của server đã tiêu thụ Seq 5000.
- `OK` dài 2 byte nên client xác nhận bằng Ack 5003.

PSH thường được hiển thị trong packet có dữ liệu, nhưng không phải dấu phân cách message. Ứng dụng không được dựa vào PSH để biết một request đã hoàn chỉnh; framing phải được định nghĩa ở tầng ứng dụng.

## 8. Đọc FIN: đóng một chiều có trật tự

TCP hỗ trợ đóng độc lập hai chiều truyền. Khi một phía gửi FIN, nó thông báo không còn byte nào sẽ gửi thêm theo chiều đó. Phía kia vẫn có thể tiếp tục gửi dữ liệu cho đến khi đóng chiều còn lại.

FIN tiêu thụ một số thứ tự, giống SYN. Vì vậy, ACK của FIN thường xác nhận `FIN sequence + 1`.

Một quá trình đóng kết nối phổ biến:

1. Client gửi FIN để kết thúc chiều gửi của client.
2. Server gửi ACK xác nhận FIN.
3. Khi server cũng hoàn tất gửi, server gửi FIN.
4. Client gửi ACK xác nhận FIN của server.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: FIN, Seq=x
    S-->>C: ACK, Ack=x+1
    S-->>C: FIN, Seq=y
    C->>S: ACK, Ack=y+1
    Note over C,S: Hai chiều TCP đã đóng có trật tự
```

Trong thực tế, ACK và FIN từ server có thể được gộp thành một segment FIN,ACK. Hai phía cũng có thể đóng gần đồng thời (simultaneous close), nên timeline không phải lúc nào cũng đúng bốn packet tách biệt.

## 9. Ví dụ sequence number khi đóng kết nối

Tiếp tục ví dụ trước: sau khi client gửi `HELLO` và server gửi `OK`, byte tiếp theo của client là Seq 1006; byte tiếp theo của server là Seq 5003.

| Bước | Hướng | Flags | Seq | Ack | Ý nghĩa |
|---|---|---|---:|---:|---|
| 1 | Client → Server | FIN, ACK | 1006 | 5003 | Client đóng chiều gửi; FIN chiếm một số thứ tự |
| 2 | Server → Client | ACK | 5003 | 1007 | Server xác nhận FIN client |
| 3 | Server → Client | FIN, ACK | 5003 | 1007 | Server đóng chiều gửi |
| 4 | Client → Server | ACK | 1007 | 5004 | Client xác nhận FIN server |

Sau khi gửi FIN, client không gửi thêm payload mới theo chiều gửi đã đóng. Nhưng client có thể vẫn nhận dữ liệu từ server cho đến khi server gửi FIN. Đây là TCP half-close.

## 10. FIN khác RST như thế nào?

FIN là đóng kết nối có trật tự. Nó cho peer biết phía gửi đã hoàn tất stream theo chiều đó; dữ liệu đã gửi trước FIN vẫn có thể được nhận và xác nhận.

RST (Reset) yêu cầu hủy kết nối hoặc từ chối trạng thái TCP hiện tại. RST thường xuất hiện khi:

- Một packet đến port không có listener.
- Ứng dụng đóng socket theo cách abortive hoặc có lỗi.
- Packet không phù hợp với trạng thái kết nối mà TCP stack đang duy trì.
- Firewall, proxy hoặc middlebox chủ động gửi reset theo policy.

RST không phải một FIN nhanh hơn. Nó không cung cấp quy trình đóng stream có trật tự và dữ liệu chưa được ứng dụng nhận có thể bị mất. Khi thấy RST, cần xác định bên nào phát packet và thời điểm xảy ra.

Filter Wireshark:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
```

RST xuất hiện ngay sau SYN có thể cho biết port bị từ chối hoặc thiết bị trung gian chủ động reset. RST sau khi truyền dữ liệu có thể liên quan đến ứng dụng đóng socket, lỗi protocol, timeout hoặc policy firewall. Không thể kết luận nguyên nhân chỉ từ cờ RST.

## 11. TCP teardown và trạng thái TIME_WAIT

Sau khi một phía chủ động đóng kết nối, TCP có thể đi qua trạng thái FIN_WAIT_1, FIN_WAIT_2, TIME_WAIT và các trạng thái khác tùy thứ tự packet. Phía nhận FIN có thể đi qua CLOSE_WAIT cho đến khi ứng dụng đóng socket.

TIME_WAIT thường được giữ ở phía chủ động đóng cuối cùng để:

- Cho phép retransmit ACK cuối nếu FIN cuối cùng được gửi lại.
- Ngăn segment cũ của kết nối trước gây nhầm lẫn với kết nối mới dùng lại cùng tuple trong khoảng thời gian cần thiết.

Không nên xem TIME_WAIT mặc định là leak hoặc lỗi. Số lượng lớn có thể là dấu hiệu workload tạo nhiều kết nối ngắn, nhưng cần xem vai trò client/server, tốc độ kết nối và tài nguyên hệ thống trước khi thay đổi kernel tuning.

`CLOSE_WAIT` kéo dài thường gợi ý ứng dụng đã nhận FIN nhưng chưa đóng socket local. Kiểm tra code cleanup, worker đang giữ socket và đường xử lý exception.

## 12. UDP không có SYN, ACK, FIN hay RST ở tầng UDP

UDP header chỉ có source port, destination port, length và checksum. Nó không có các cờ SYN, ACK, FIN hoặc RST của TCP. Một UDP datagram có thể mang payload mà ứng dụng tự định nghĩa là heartbeat, request, response hoặc acknowledgment, nhưng đó là semantics ở tầng ứng dụng.

| Quan sát | TCP | UDP |
|---|---|---|
| Bắt đầu trao đổi | SYN, SYN-ACK, ACK | Không có transport handshake |
| Xác nhận nhận dữ liệu | ACK theo sequence space | Không có ACK mặc định |
| Kết thúc có trật tự | FIN và ACK | Không có FIN ở UDP header |
| Reset transport | RST | Không có RST ở UDP header; có thể nhận ICMP error tùy tình huống |
| Đơn vị dữ liệu | Byte stream | Datagram riêng biệt |
| Mất dữ liệu | TCP retransmit theo cơ chế transport | UDP không tự retransmit |

Nếu packet capture thấy chuỗi “HELLO”, “ACK” hoặc “BYE” trong UDP payload, không được nhầm các chuỗi này với TCP flags. Chúng là dữ liệu ứng dụng và chỉ có ý nghĩa theo protocol cụ thể.

## 13. Đọc một capture theo thứ tự thời gian

Một quy trình có thể áp dụng cho cả sự cố kết nối và sự cố truyền dữ liệu:

1. Chọn đúng interface và khoảng thời gian capture.
2. Lọc theo IP/port của hai endpoint hoặc dùng `tcp.stream` để giới hạn một TCP conversation.
3. Sắp xếp theo timestamp và tách hai chiều client/server.
4. Xác định SYN đầu tiên, SYN-ACK và ACK cuối handshake.
5. Ghi lại ISN hoặc relative sequence number của mỗi chiều.
6. Với mỗi segment dữ liệu, ghi Seq, Ack và payload length.
7. Theo dõi ACK tiến lên hay lặp lại; tìm SACK block và retransmission.
8. Kiểm tra khoảng thời gian giữa data và ACK để đánh giá RTT/Delayed ACK.
9. Xác định FIN/ACK hay RST ở cuối phiên.
10. Đối chiếu với log ứng dụng để biết request được parse và xử lý đến đâu.

Một bảng timeline ngắn thường dễ đọc hơn việc chỉ nhìn packet list. Ghi timestamp tương đối từ packet đầu tiên giúp so sánh các sự kiện mà không phụ thuộc đồng hồ tuyệt đối.

## 14. Wireshark: filter và trường cần xem

Các display filter thường dùng:

```text
tcp.stream == 0
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.ack == 1 && tcp.len == 0
tcp.len > 0
tcp.analysis.duplicate_ack
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.flags.fin == 1
tcp.flags.reset == 1
```

Khi chọn một packet, mở phần Transmission Control Protocol và kiểm tra:

- Source Port / Destination Port.
- Flags và các flag được bật cùng lúc.
- Sequence Number và Next Sequence Number.
- Acknowledgment Number.
- TCP Segment Len.
- Window size value và Window Scale nếu đã thương lượng.
- TCP options như MSS, SACK, Timestamp.
- Relative time hoặc delta time so với packet trước.

Wireshark có thể đánh dấu packet bằng nhãn như `TCP Retransmission`, `Dup ACK` hoặc `Previous segment not captured`. Đây là phân tích dựa trên capture; nếu capture bị mất packet hoặc chỉ thu ở một phía, nhãn có thể phản ánh thiếu dữ liệu tại điểm quan sát chứ không nhất thiết lỗi trên đường truyền.

## 15. tcpdump: bắt và đọc timeline cơ bản

Trên Linux, bắt một TCP conversation theo host và port:

```bash
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp port 443' -s 0 -w tcp-session.pcap
```

Đọc trực tiếp thông tin sequence/ACK ở dạng verbose:

```bash
sudo tcpdump -nn -tttt -vvv 'host 198.51.100.20 and tcp port 443'
```

Một số tùy chọn:

- `-nn`: không phân giải địa chỉ và port thành tên.
- `-i any`: bắt trên các interface mà nền tảng hỗ trợ.
- `-tttt`: hiển thị timestamp dạng ngày/giờ dễ đọc.
- `-vvv`: tăng mức chi tiết.
- `-s 0`: capture toàn bộ packet thay vì snap length ngắn.
- `-w`: lưu PCAP để phân tích sau.

Capture toàn bộ payload có thể lưu dữ liệu nhạy cảm. Chọn snap length, interface, filter và thời gian lưu theo mục tiêu điều tra và chính sách dữ liệu.

## 16. Tại sao capture có thể gây hiểu nhầm?

Packet capture không phải bản sao hoàn hảo của mọi sự kiện ứng dụng hoặc mọi packet trên dây. Một số yếu tố:

- **Capture point:** packet có thể được bắt trước/sau NAT, firewall hoặc tunnel.
- **Packet loss tại capture:** máy bận hoặc buffer capture không đủ có thể bỏ packet.
- **Offload:** TSO/GSO/GRO có thể khiến packet hiển thị lớn hoặc đã gom ở host.
- **Checksum offload:** capture outbound có thể hiển thị checksum chưa hoàn tất vì NIC sẽ tính sau.
- **Clock/timestamp:** timestamp giữa hai máy có thể lệch; timestamp trong cùng capture thường hữu ích hơn để xem thứ tự tương đối.
- **Encryption:** TLS che nội dung ứng dụng, nhưng vẫn để lộ metadata transport như địa chỉ, port, flags và kích thước tương đối.
- **Retransmission:** cùng vùng sequence space có thể xuất hiện nhiều lần; không đếm mỗi packet như payload mới.

Nếu thấy TCP segment lớn hơn MSS trong capture trên host, hãy kiểm tra offload trước khi kết luận packet vượt MTU trên dây. Nếu thấy checksum sai ở packet outbound, kiểm tra checksum offload và capture point.

## 17. Đọc dấu hiệu sự cố qua timeline

| Dấu hiệu | Diễn giải có thể | Cần kiểm tra tiếp |
|---|---|---|
| SYN lặp lại, không có SYN-ACK | Server không phản hồi, packet/response bị drop hoặc backlog/policy chặn | Capture hai đầu, firewall, listener và route |
| SYN-ACK đến client nhưng không thấy ACK cuối | Client không nhận/không gửi ACK hoặc capture thiếu chiều | Capture phía client, NAT và packet loss |
| ACK number đứng yên trong khi segment mới đến | Có gap trong byte stream hoặc receiver chưa thể xác nhận byte tiếp theo | Sequence range, duplicate ACK và SACK |
| Retransmission xuất hiện | Sender không nhận ACK đúng hạn hoặc nhận tín hiệu loss | RTO, duplicate ACK, congestion và capture loss |
| ACK tăng theo payload length | Receiver xác nhận thêm byte liên tục | Đối chiếu Seq, Len và Ack |
| FIN rồi ACK | Một phía đóng chiều gửi có trật tự | Xem FIN chiều còn lại và ứng dụng cleanup |
| RST bất ngờ | Kết nối bị reset bởi endpoint hoặc middlebox | Xác định nguồn RST, thời điểm và log ứng dụng/firewall |
| FIN nhưng ứng dụng vẫn gửi chiều ngược lại | Half-close hợp lệ có thể đang diễn ra | Xem protocol state và FIN phía còn lại |
| TCP ACK đầy đủ nhưng ứng dụng báo timeout | Byte đã đến TCP stack nhưng app chưa xử lý/response chưa hoàn tất | Log parser, worker, deadline và application ACK |

Không suy ra nguyên nhân duy nhất từ một flag. Ví dụ RST có thể do server không có listener, ứng dụng abort socket hoặc firewall inject reset. Cần kết hợp packet ở cả hai phía với log và trạng thái tiến trình.

## 18. Phân biệt transport ACK với application ACK

Một số protocol ứng dụng gửi message có tên `ACK`, `OK` hoặc response xác nhận request. Đây là application-level acknowledgment, khác với TCP ACK.

| Loại ACK | Xác nhận điều gì? | Điều không được bảo đảm |
|---|---|---|
| TCP ACK | Byte stream đã được nhận liên tục đến trước ACK number ở TCP layer | Ứng dụng đã parse, lưu database hoặc hoàn tất tác vụ |
| Application ACK | Theo định nghĩa protocol, request đã được nhận hoặc xử lý đến một trạng thái cụ thể | Không có bảo đảm ngoài semantics được định nghĩa; cần thiết kế retry/idempotency |
| UDP custom ACK | Peer gửi một datagram phản hồi để xác nhận theo protocol ứng dụng | UDP không bảo đảm datagram ACK sẽ đến; có thể mất, lặp hoặc sai thứ tự |

Ví dụ, server có thể TCP-ACK toàn bộ request ngay khi dữ liệu vào receive buffer, rồi mới parse JSON và gọi database. Nếu database lỗi, TCP ACK vẫn đã xảy ra. Nếu nghiệp vụ cần biết thao tác đã commit, server phải gửi application response sau khi commit thành công.

## 19. Những nhầm lẫn thường gặp

- **“Một packet SYN-ACK nghĩa kết nối đã hoàn tất.”** Client còn phải gửi ACK cuối để hoàn tất handshake thông thường.
- **“Sequence number đếm packet.”** Nó đếm vị trí byte; SYN và FIN cũng tiêu thụ một số thứ tự.
- **“ACK xác nhận ứng dụng đã xử lý request.”** TCP ACK xác nhận byte ở tầng transport, không xác nhận nghiệp vụ.
- **“Mỗi segment dữ liệu cần một ACK riêng.”** Delayed ACK, cumulative ACK và piggyback ACK có thể gộp xác nhận.
- **“Duplicate ACK luôn chứng minh packet mất.”** Có thể là dấu hiệu gap/reordering hoặc ảnh hưởng capture; cần kiểm tra sequence/SACK và packet ở hai đầu.
- **“PSH đánh dấu cuối message.”** PSH không thay thế framing ứng dụng.
- **“FIN đóng cả hai chiều ngay lập tức.”** FIN đóng chiều gửi của bên phát; peer có thể tiếp tục gửi đến khi đóng chiều còn lại.
- **“RST là một FIN nhanh.”** RST reset trạng thái, không phải teardown có trật tự.
- **“TIME_WAIT luôn là lỗi.”** Đây là trạng thái TCP bình thường sau active close và có mục đích bảo vệ kết nối mới.
- **“UDP cũng có SYN/ACK/FIN.”** UDP header không có các cờ TCP này; mọi ACK/heartbeat trong UDP là semantics ứng dụng.
- **“Packet capture cho thấy chính xác các lần send/recv.”** TCP có thể chia/gộp byte; offload và capture loss cũng làm hình ảnh khác với ứng dụng.

## 20. Ghi nhớ

Đọc một phiên TCP theo timeline bằng cách xác định tuple, tách hai chiều, theo dõi SYN/SYN-ACK/ACK, sequence number, acknowledgment number và payload length. Sequence number đếm byte; ACK number là byte tiếp theo receiver mong đợi. ACK xác nhận byte ở TCP layer chứ không xác nhận ứng dụng đã xử lý request. Duplicate ACK, SACK và retransmission giúp tìm gap hoặc dấu hiệu mất dữ liệu nhưng phải xem xét capture point và packet loss tại công cụ.

FIN đóng một chiều gửi có trật tự và tiêu thụ một số sequence; hai phía thường trao đổi FIN/ACK trước khi kết thúc hoàn toàn. RST reset kết nối đột ngột và cần xác định bên phát. UDP không có handshake, ACK, FIN hoặc RST trong transport header. Kết hợp Wireshark/tcpdump với log ứng dụng để phân biệt transport delivery, xử lý message và kết quả nghiệp vụ.
