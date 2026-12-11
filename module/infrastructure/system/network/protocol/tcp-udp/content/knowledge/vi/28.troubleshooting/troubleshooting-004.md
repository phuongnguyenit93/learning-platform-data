# Connection Reset và xác định bên gửi RST

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của TCP RST và phân biệt reset với FIN đóng kết nối theo cách graceful.
- Nhận biết các tình huống endpoint phát RST như không có listener, ứng dụng đóng socket kiểu abortive hoặc nhận dữ liệu trong trạng thái không hợp lệ.
- Phân biệt RST do client, server, proxy, firewall, load balancer hoặc thiết bị trung gian tạo ra.
- Đọc source/destination, sequence number, acknowledgment number, flags và TTL/hop limit của packet RST.
- Dùng capture ở hai phía cùng socket state và log để khoanh vùng nguồn reset.
- Hiểu giới hạn của một packet capture đơn lẻ khi có NAT, proxy, routing bất đối xứng hoặc RST giả mạo.
- Lập quy trình điều tra có thể tái hiện và ghi rõ mức độ chắc chắn của kết luận.

## 1. RST là gì?

TCP Reset (RST) là một cờ trong TCP header dùng để báo rằng segment hoặc kết nối không thể được xử lý theo trạng thái TCP hiện tại. Khi một endpoint nhận RST hợp lệ cho một kết nối, TCP stack thường hủy trạng thái kết nối tương ứng và thông báo lỗi cho ứng dụng đang sử dụng socket.

RST thường xuất hiện trong các tình huống như:

- Client kết nối đến một port không có process lắng nghe.
- Một endpoint nhận segment thuộc kết nối mà nó không còn trạng thái tương ứng.
- Ứng dụng đóng socket theo kiểu abortive hoặc stack cần hủy kết nối do lỗi.
- Firewall, NAT, proxy hoặc load balancer chủ động reset flow theo policy hoặc khi không thể chuyển tiếp.
- Một thiết bị gửi RST giả mạo hoặc không thuộc endpoint thực sự.

RST không phải thông điệp ở tầng ứng dụng. Nó không giải thích lý do nghiệp vụ như “server quá tải” hoặc “request sai định dạng”; nó chỉ cho biết TCP connection bị reset. Để tìm nguyên nhân cần kết hợp packet capture, socket state và log của process/thiết bị.

## 2. Phân biệt RST với FIN

FIN và RST đều có thể làm ứng dụng nhận lỗi hoặc EOF, nhưng ý nghĩa khác nhau:

| Thuộc tính | FIN | RST |
|---|---|---|
| Ý nghĩa | Đóng một chiều truyền một cách có trật tự | Hủy/reset trạng thái kết nối |
| Dữ liệu đã gửi trước đó | Có thể được đọc hết trước khi EOF xuất hiện | Có thể làm mất dữ liệu chưa được giao cho ứng dụng |
| Half-close | Hỗ trợ; một chiều đóng nhưng chiều kia có thể tiếp tục | Không phải cơ chế half-close |
| Ứng dụng thường thấy | EOF khi đọc hết dữ liệu đã nhận | Lỗi như connection reset hoặc connection aborted, tùy OS/API |
| Dấu hiệu capture | `FIN` flag | `RST` hoặc `RST, ACK` flags |

Một TCP connection có thể đóng graceful bằng FIN theo từng chiều. Ví dụ client gửi hết request rồi `shutdownOutput()`; server nhận EOF ở chiều request nhưng vẫn có thể gửi response. Ngược lại, RST thường hủy connection ngay và không biểu diễn quá trình đóng hai chiều theo thứ tự.

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: FIN
    B-->>A: ACK
    Note over B: B vẫn có thể gửi dữ liệu
    B->>A: FIN
    A-->>B: ACK
    Note over A,B: Đóng graceful bằng FIN
~~~

Với reset, một phía gửi RST và phía còn lại hủy trạng thái kết nối:

~~~mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: TCP segment
    B-->>A: RST hoặc RST, ACK
    Note over A,B: Kết nối bị hủy; ứng dụng có thể nhận lỗi reset
~~~

Không phải mọi RST đều có cùng cách hiển thị trong capture. Tùy trạng thái TCP và segment kích hoạt, packet có thể mang RST đơn lẻ hoặc RST kèm ACK. Hãy đọc sequence/acknowledgment number cùng luồng, không chỉ nhìn tên cờ.

## 3. Những trường hợp endpoint thường phát RST

### Kết nối đến port không có listener

Khi host nhận SYN đến một TCP port không có socket ở trạng thái LISTEN, TCP stack thường trả RST để báo rằng kết nối không được chấp nhận. Đây là lý do phổ biến khiến `connect()` nhận lỗi connection refused.

Ví dụ: client kết nối đến `192.0.2.20:8080`, nhưng server chỉ listen trên port `8081`. Nếu packet đến đúng host và không có firewall thay đổi hành vi, server kernel có thể trả RST.

Không nên kết luận port không có listener chỉ từ một RST ở client. Firewall hoặc middlebox cũng có thể chủ động tạo RST để từ chối kết nối. Cần capture gần server và kiểm tra listener trên đúng host.

### Socket đã đóng hoặc không còn state

Nếu một endpoint nhận segment thuộc kết nối mà TCP stack không còn state phù hợp, stack có thể phản hồi RST theo quy tắc TCP. Tình huống có thể xảy ra khi:

- Ứng dụng đã đóng socket và kernel đã xóa trạng thái kết nối.
- Server restart hoặc process bị dừng khiến socket bị đóng.
- NAT/firewall state đã hết hạn, sau đó packet cũ hoặc packet mới đi vào thiết bị/endpoint không còn mapping phù hợp.
- Một packet đến sai host/port do DNS, routing hoặc cấu hình endpoint sai.

Tùy trạng thái, segment cũ có thể bị drop hoặc reset. Không phải mọi packet đến một port không có state đều luôn tạo RST; firewall policy và TCP state ảnh hưởng phản ứng.

### Ứng dụng đóng socket theo kiểu abortive

Ứng dụng có thể yêu cầu đóng socket theo cách abortive, thường bằng cách cấu hình linger với timeout bằng 0 trước khi close. Trên nhiều hệ điều hành, thao tác này khiến TCP stack gửi RST thay vì chờ quá trình đóng graceful. Cách cấu hình và chi tiết hành vi phụ thuộc nền tảng.

Trong Java, `Socket.setSoLinger(true, 0)` yêu cầu kiểu đóng abortive trên các nền tảng hỗ trợ semantics tương ứng. Không nên dùng tùy tiện: peer có thể mất dữ liệu đang chờ và nhận lỗi reset.

### Lỗi giao thức hoặc policy

Một số server, proxy hoặc middlebox có thể reset connection khi phát hiện protocol violation, request không được hỗ trợ, giới hạn tài nguyên hoặc policy bảo mật. Tuy nhiên, nhiều ứng dụng chọn trả lỗi ở tầng ứng dụng rồi đóng FIN; RST không tự nói lên chính sách cụ thể nào.

## 4. Vì sao cần xác định bên gửi RST?

Khi client báo `Connection reset`, thông báo lỗi chỉ cho biết TCP stack phía client nhận thấy kết nối bị reset. Nó không luôn xác định được ai đã tạo packet RST đầu tiên trên đường đi.

Các nguồn có thể gồm:

1. **Client host:** process hoặc TCP stack phía client phát RST.
2. **Server host:** process hoặc TCP stack phía server phát RST.
3. **Reverse proxy/load balancer:** reset kết nối client-facing hoặc backend-facing.
4. **Firewall/NAT:** thiết bị trung gian tạo RST theo policy hoặc khi state không còn hợp lệ.
5. **Thiết bị khác hoặc nguồn giả mạo:** một host có khả năng đưa packet vào đường đi tạo RST có tuple phù hợp.

Với proxy L7, client-facing và backend-facing là hai TCP connection độc lập. RST trên connection backend không nhất thiết là cùng packet được chuyển nguyên vẹn đến client; proxy có thể phát RST riêng trên connection frontend hoặc trả lỗi ứng dụng.

Vì vậy, câu hỏi điều tra cần cụ thể: “RST đầu tiên xuất hiện tại điểm capture nào, theo chiều nào, và packet đó có đến từ endpoint dự kiến không?”

## 5. Đọc packet RST trong Wireshark

Bắt đầu bằng cách chọn đúng TCP stream, sau đó lọc RST:

~~~text
tcp.flags.reset == 1
~~~

Để xem RST trong một stream cụ thể:

~~~text
tcp.stream == 7 && tcp.flags.reset == 1
~~~

`7` chỉ là stream index ví dụ; chọn đúng index trong capture của bạn. Các field cần kiểm tra:

| Field | Ý nghĩa khi điều tra RST |
|---|---|
| Source IP / port | Địa chỉ và port nguồn được ghi trong packet tại điểm capture. |
| Destination IP / port | Endpoint đích mà packet hướng tới. |
| TCP flags | Xác nhận có RST; kiểm tra có kèm ACK hay không. |
| Sequence number | Vị trí byte sequence mà packet reset sử dụng. |
| Acknowledgment number | Giá trị ACK nếu cờ ACK được đặt. |
| Window | Trường window trong header; thường không phải yếu tố chính để xác định nguồn RST. |
| TTL / Hop Limit | Có thể hỗ trợ so sánh packet với packet khác, nhưng không phải bằng chứng định danh nguồn. |
| Ethernet source MAC | Hữu ích trên cùng segment/LAN; qua router thường là MAC của next hop. |
| Timestamp | Xác định RST xuất hiện trước hay sau sự kiện khác trong cùng clock domain. |

Wireshark có thể hiển thị nhãn như `[RST]`, `[RST, ACK]` hoặc thông tin phân tích bổ sung. Nhãn là cách diễn giải packet; hãy kiểm tra header thực tế và packet trước/sau nó.

## 6. Xác định chiều và nguồn phát RST bằng capture hai đầu

Phương pháp đáng tin cậy nhất là capture đồng thời ở gần client và gần server, hoặc ở hai phía của middlebox nghi ngờ. Cần biết rõ interface, vị trí capture, NAT và proxy.

Ví dụ topology trực tiếp:

~~~mermaid
flowchart LR
    C[Client host<br/>Capture C] <-->|TCP flow| N[Network / firewall] <-->|TCP flow| S[Server host<br/>Capture S]
~~~

Quy trình:

1. Bắt đầu capture ở client và server trước khi tái hiện lỗi.
2. Ghi lại 5-tuple của connection: protocol, source IP/port, destination IP/port.
3. Tái hiện lỗi một lần với timestamp và request ID rõ ràng.
4. Tìm packet RST đầu tiên trong mỗi capture.
5. So sánh tuple, sequence/ACK, TCP options, TTL/hop limit và timestamp sau khi hiệu chỉnh clock nếu hai host khác nhau.
6. Xác định packet RST có xuất hiện ở capture phía phát trước khi xuất hiện ở phía nhận hay không.
7. Đối chiếu socket state và log của process/thiết bị tại cùng thời điểm.

Diễn giải thường gặp:

| Capture client | Capture server | Diễn giải có thể |
|---|---|---|
| Thấy RST đi ra từ client | Không thấy RST tương ứng đi vào server | Client hoặc thiết bị gần client có thể tạo RST; kiểm tra host capture point và đường đi. |
| Thấy RST đi vào client | Thấy RST đi ra từ server | Bằng chứng hỗ trợ server-side origin, nếu hai capture quan sát đúng cùng packet và không có NAT/proxy làm thay đổi flow. |
| Thấy RST đi vào client | Không thấy RST đi ra từ server | Có thể middlebox tạo RST, capture server bị thiếu packet hoặc packet đi qua đường khác. |
| Thấy RST đi ra từ server | Không thấy RST ở client | Có thể RST bị drop trên đường về hoặc capture client không ghi nhận; kiểm tra route và capture drops. |
| Cả hai capture thấy RST nhưng tuple khác | Có thể NAT/proxy dịch địa chỉ hoặc hai capture thuộc hai connection khác nhau. |

Một packet xuất hiện ở capture host không nhất thiết đã rời dây mạng tại đúng thời điểm timestamp được ghi. Offload, driver và vị trí capture có thể ảnh hưởng quan sát. Với yêu cầu chứng minh chính xác nguồn phát, dùng thêm SPAN/TAP hoặc capture ở interface của middlebox.

## 7. Capture bằng tcpdump

Capture RST trên một host:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 'tcp[tcpflags] & tcp-rst != 0'
~~~

Capture toàn bộ flow giữa hai endpoint để giữ ngữ cảnh trước/sau RST:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.10 and host 192.0.2.20 and tcp port 8443' \
  -w connection-reset.pcap
~~~

Capture filter theo bit TCP RST có thể hữu ích, nhưng trong điều tra ban đầu nên giữ toàn bộ flow thay vì chỉ giữ RST. Nếu chỉ capture RST, bạn sẽ mất SYN, FIN, payload và ACK cần thiết để hiểu trạng thái trước khi reset.

Để xem RST và cả ICMP liên quan:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  '((host 192.0.2.10 and host 192.0.2.20) and tcp port 8443) or icmp or icmp6' \
  -w reset-with-context.pcap
~~~

Thay interface, địa chỉ và port theo môi trường. Khi capture ở phía sau NAT, địa chỉ nhìn thấy có thể đã được dịch. Ghi lại vị trí capture để không so sánh nhầm tuple trước và sau NAT.

## 8. Kiểm tra socket state trên endpoint

Packet capture cho biết packet quan sát được trên interface; công cụ socket cho biết TCP stack của host đang giữ trạng thái gì.

### Linux

~~~bash
ss -tanp
ss -tanp state established
ss -ltnp
~~~

- `ss -tanp` liệt kê TCP socket và process nếu quyền cho phép.
- `state established` lọc connection đang ở trạng thái ESTABLISHED tại thời điểm chạy lệnh.
- `ss -ltnp` hiển thị listener TCP, địa chỉ bind và process sở hữu socket.

Lệnh `ss` là ảnh chụp trạng thái tức thời. Nếu RST làm socket đóng nhanh, chạy lệnh sau sự kiện có thể không còn thấy connection. Hãy kết hợp log, `ss` sampling hoặc tracing nếu cần quan sát lifecycle.

### Windows PowerShell

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State Listen
~~~

Các trường `LocalAddress`, `LocalPort`, `RemoteAddress`, `RemotePort`, `State` và `OwningProcess` giúp xác định socket và process. Có thể tra PID bằng `Get-Process -Id <PID>`. Quyền quản trị có thể cần thiết để xem đầy đủ thông tin process.

Socket state ở endpoint không cho biết trực tiếp state table của NAT, firewall hoặc load balancer. Muốn xác định thiết bị trung gian, cần log/counter hoặc capture ở thiết bị đó.

## 9. Các tình huống thường gặp và cách khoanh vùng

### Tình huống A: RST ngay khi SYN đến port server

Dấu hiệu:

- Client gửi SYN đến `server:port`.
- Một RST hoặc RST/ACK quay về ngay.
- Không có SYN/ACK và không hình thành connection.

Kiểm tra:

1. Server có listener đúng IP và port không?
2. Process có bind vào loopback hoặc interface khác thay vì địa chỉ client truy cập không?
3. Server vừa restart hoặc listener chưa khởi động xong không?
4. Firewall/load balancer có policy reject bằng TCP reset không?
5. Capture phía server có thấy SYN và RST do host phát không?

Nếu server capture thấy SYN đến và RST đi ra, đồng thời `ss -ltnp` không có listener trên địa chỉ/port đó, giả thuyết “không có listener” được củng cố. Nếu server không thấy SYN nhưng client nhận RST, hãy kiểm tra middlebox hoặc endpoint khác trên đường đi.

### Tình huống B: RST sau khi gửi request

Dấu hiệu:

- Handshake hoàn tất.
- Client gửi payload và có thể nhận ACK.
- Sau đó một RST xuất hiện trước response ứng dụng.

Kiểm tra:

- Server có đọc được frame đầy đủ không?
- Parser có từ chối request hoặc phát hiện length/encoding không hợp lệ không?
- Ứng dụng có gọi abortive close hoặc process crash không?
- Proxy/WAF có reset khi phát hiện policy violation không?
- RST xuất hiện ở server-side capture hay chỉ ở client-side capture?

Nếu TCP ACK đã xác nhận payload, dữ liệu đã đến TCP stack nhận nhưng chưa chắc process đã đọc hoặc xử lý. Ghép packet timestamp với log parser, worker và exception.

### Tình huống C: Connection reset khi đang idle

Nguyên nhân có thể gồm server đóng idle connection, NAT/firewall/load balancer hết hạn state, proxy eviction hoặc ứng dụng tái sử dụng socket đã stale.

Kiểm tra thời gian idle, timer của từng middlebox, TCP keepalive, connection pool và packet cuối trước reset. Một số thiết bị drop state âm thầm; RST chỉ xuất hiện khi một endpoint hoặc thiết bị khác phát packet sau đó. Không mặc định RST luôn do NAT timeout.

### Tình huống D: RST chỉ xuất hiện khi truyền payload lớn

Kiểm tra MTU/MSS, PMTUD, firewall inspection, giới hạn request body và parser. Handshake nhỏ có thể thành công trong khi data packet lớn gặp vấn đề. Tìm ICMP Fragmentation Needed hoặc Packet Too Big, retransmission và capture ở hai phía của middlebox.

### Tình huống E: RST chỉ xảy ra qua load balancer

So sánh client-to-LB và LB-to-backend. Nếu backend connection bị reset, LB có thể trả lỗi hoặc phát RST riêng về client. Kiểm tra backend health, idle timeout, pool reuse, connection draining và log của LB. Không coi frontend và backend là cùng một TCP connection trong proxy L7.

## 10. TTL, MAC và các dấu hiệu nhận diện nguồn

Một số thuộc tính packet có thể giúp so sánh RST với packet do endpoint dự kiến gửi:

- **TTL (IPv4) hoặc Hop Limit (IPv6):** RST có TTL khác đáng kể so với packet khác từ cùng endpoint có thể gợi ý packet được tạo ở một hop khác. Tuy nhiên, đường đi, hệ điều hành và cấu hình ban đầu cũng ảnh hưởng giá trị.
- **Ethernet source MAC:** trên cùng LAN, MAC nguồn có thể giúp xác định thiết bị phát frame. Qua router, MAC nguồn chỉ thường là MAC của next hop chứ không phải host IP nguồn.
- **IP ID và TCP options:** có thể hỗ trợ fingerprint so sánh, nhưng giá trị có thể thay đổi theo OS, offload, NAT hoặc thiết bị trung gian và không phải bằng chứng định danh chắc chắn.
- **Sequence/ACK number:** kiểm tra packet có phù hợp với trạng thái TCP và byte sequence của flow không. RST có sequence không hợp lệ có thể bị stack bỏ qua.
- **Timestamp và thứ tự quan sát:** capture đồng thời ở nhiều điểm giúp xác định RST xuất hiện trước ở đâu, nhưng cần tính đến clock offset và capture buffering.

Không dùng riêng TTL, MAC, IP ID hoặc fingerprint TCP để khẳng định một thiết bị cụ thể đã tạo RST. Hãy xem chúng là dấu hiệu hỗ trợ và xác nhận bằng capture ở các phía của thiết bị nghi ngờ hoặc log thiết bị.

## 11. NAT, proxy và thay đổi tuple

NAT có thể dịch source/destination IP hoặc port. Một packet RST quan sát trước NAT và sau NAT có thể có tuple khác nhau nhưng vẫn thuộc cùng một flow. Cần ghi lại mapping hoặc dùng các thuộc tính khác để liên kết packet.

Proxy L4 có thể chuyển tiếp flow hoặc duy trì state flow theo cách riêng. Proxy L7 thường kết thúc TCP ở frontend và tạo connection khác đến backend. Vì vậy:

- RST từ backend có thể chỉ xuất hiện trên backend-side connection.
- Proxy có thể tự phát RST về client khi frontend bị đóng hoặc policy yêu cầu.
- Một lỗi backend có thể được chuyển thành HTTP 502/503 thay vì RST.
- Cùng địa chỉ IP proxy có thể đại diện cho nhiều process/instance hoặc node khác nhau.

Khi có proxy, thu thập frontend capture, backend capture và log correlation ID. Đối chiếu timestamp, client connection ID, backend connection ID và lý do đóng nếu thiết bị cung cấp.

## 12. RST giả mạo và giới hạn của kết luận

TCP RST là packet trên mạng và có thể bị giả mạo nếu một nguồn có khả năng gửi packet với tuple phù hợp. TCP stack hiện đại có kiểm tra sequence number và một số biện pháp tăng khả năng chống reset ngoài luồng, nhưng không nên coi mọi RST nhìn thấy trong một capture là bằng chứng chắc chắn endpoint có source IP trong header đã tạo ra nó.

Dấu hiệu cần điều tra thêm:

- RST có sequence/ACK không phù hợp với flow.
- TTL hoặc đặc điểm packet khác hẳn packet trước đó.
- RST xuất hiện tại một capture point nhưng không có ở điểm kế tiếp.
- Endpoint log không ghi nhận đóng socket, trong khi client nhận reset.
- Nhiều connection không liên quan cùng bị reset tại một thời điểm.

Các dấu hiệu trên không tự chứng minh spoofing. Có thể có capture drops, NAT, proxy, bất đối xứng đường đi hoặc một thiết bị bảo mật chủ động reset. Muốn xác nhận, cần capture tại các ranh giới tin cậy, log firewall/load balancer và kiểm tra state trên endpoint.

## 13. Mẫu quy trình điều tra

Sử dụng checklist sau cho một incident:

1. Ghi thời điểm lỗi, client/server endpoint, port, protocol và request/trace ID.
2. Bắt đầu capture ở hai đầu trước khi tái hiện; capture toàn flow, không chỉ RST.
3. Tái hiện một lần và ghi chính xác thao tác ứng dụng gây lỗi.
4. Xác định TCP stream và packet RST đầu tiên trong từng capture.
5. Ghi chiều packet, tuple, flags, sequence/ACK, TTL/hop limit và Ethernet source MAC nếu cùng LAN.
6. So sánh capture trước/sau NAT, proxy hoặc load balancer nếu có.
7. Kiểm tra listener, socket state, process log, exception và hành vi close trên endpoint.
8. Kiểm tra firewall/LB policy, idle timeout, connection pool và backend health.
9. Đối chiếu clock offset nếu capture ở nhiều host.
10. Phân loại kết luận: xác nhận endpoint phát, xác nhận middlebox phát, hoặc chưa đủ bằng chứng.

### Cây quyết định rút gọn

~~~mermaid
flowchart TD
    A[Client báo Connection Reset] --> B[Capture toàn flow ở client và server]
    B --> C{RST có thấy ở server-side capture?}
    C -->|Có, hướng đi từ server| D[Kiểm tra server socket, process và log]
    C -->|Không| E{RST có xuất hiện sau middlebox?}
    E -->|Có| F[Kiểm tra NAT / firewall / proxy / LB]
    E -->|Không rõ| G[Kiểm tra capture drops, route bất đối xứng và điểm capture]
    D --> H[Đối chiếu listener, close mode, crash và policy]
    F --> I[Đối chiếu log, state table và capture hai phía thiết bị]
    G --> J[Thêm SPAN/TAP hoặc điểm quan sát trung gian]
    H --> K[Kết luận theo bằng chứng]
    I --> K
    J --> K
~~~

## 14. Ghi nhận bằng chứng và báo cáo

Một báo cáo tốt nên tách điều quan sát được khỏi giả thuyết:

| Mục | Ví dụ nội dung |
|---|---|
| Sự kiện | Client nhận `ECONNRESET` lúc 10:15:22 UTC. |
| Flow | TCP client:53000 → service:8443; ghi cả tuple trước/sau NAT nếu có. |
| Packet cuối bình thường | Server ACK đến sequence X; client gửi payload Y byte. |
| RST đầu tiên | Capture server thấy RST đi ra từ interface server; capture client thấy packet tương ứng sau khoảng thời gian hợp lý. |
| Socket/process | PID, listener, process log và lý do đóng socket. |
| Middlebox | LB/firewall log, backend mapping và reset reason nếu có. |
| Giới hạn | Capture drops, clock offset, offload hoặc vị trí capture chưa quan sát được. |
| Kết luận | Endpoint hoặc thiết bị nào được xác nhận; mức độ tin cậy và bằng chứng còn thiếu. |

Không ghi “server gửi RST” chỉ vì source IP trong packet là IP server. Nếu chưa có capture gần server hoặc log tương ứng, hãy ghi “RST có source IP là server tại điểm capture client; nguồn phát thực tế chưa được xác minh”. Cách viết này tránh biến suy đoán thành kết luận.

## 15. Những nhầm lẫn thường gặp

- **“Connection reset luôn do server.”** Client, server hoặc middlebox đều có thể tạo RST.
- **“Source IP trong RST chứng minh host đó phát packet.”** IP source có thể bị giả mạo hoặc được giữ nguyên qua một số thiết bị; cần đối chiếu capture ở nhiều điểm.
- **“RST và FIN giống nhau.”** FIN đóng một chiều theo thứ tự; RST hủy trạng thái kết nối.
- **“RST nghĩa là ứng dụng server đã đọc request rồi từ chối.”** RST có thể được tạo bởi kernel hoặc middlebox trước khi process đọc dữ liệu.
- **“Port không listen luôn tạo RST nhìn thấy ở client.”** Firewall có thể drop hoặc phản hồi theo policy khác.
- **“TTL thấp hơn chứng minh firewall tạo RST.”** TTL chỉ là dấu hiệu; route và initial TTL có thể khác.
- **“Một capture ở client đủ tìm nguồn reset.”** Cần capture server-side hoặc hai phía thiết bị trung gian để xác định điểm xuất hiện đầu tiên.
- **“RST trong backend flow chính là packet RST client nhận.”** Proxy L7 có hai TCP connection độc lập và có thể tạo phản hồi riêng.
- **“Không thấy RST trong capture server nghĩa là server không phát.”** Capture có thể drop packet, chọn sai interface hoặc bỏ lỡ đường đi bất đối xứng.
- **“Đóng socket abortive không ảnh hưởng dữ liệu.”** RST có thể khiến peer mất dữ liệu chưa được giao ở tầng ứng dụng.

## Ghi nhớ

RST hủy trạng thái TCP; FIN đóng một chiều theo cách graceful và cho phép half-close. RST có thể do client, server, kernel, proxy, firewall, NAT hoặc load balancer tạo ra. Source IP trong packet không đủ để chứng minh nguồn phát. Hãy capture toàn flow đồng thời ở hai đầu, tìm RST đầu tiên, so sánh tuple, sequence/ACK, TTL, MAC và timestamp, rồi đối chiếu socket state, process log và middlebox log. Khi có NAT hoặc proxy L7, theo dõi từng connection riêng và mapping giữa frontend/backend. Chỉ kết luận bên gửi RST khi có bằng chứng tại điểm phát hoặc ranh giới thiết bị; nếu chưa đủ, ghi rõ giới hạn quan sát thay vì suy đoán.
