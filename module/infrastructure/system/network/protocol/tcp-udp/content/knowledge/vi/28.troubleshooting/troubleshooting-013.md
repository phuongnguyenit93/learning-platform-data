# Lập giả thuyết, thu bằng chứng và kiểm chứng nguyên nhân

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Chuyển một báo cáo lỗi mạng mơ hồ thành triệu chứng có thể quan sát và đo lường.
- Xây dựng nhiều giả thuyết cạnh tranh ở các lớp ứng dụng, socket, TCP/UDP, host và middlebox.
- Chọn bằng chứng có khả năng phân biệt các giả thuyết thay vì thu thập dữ liệu tràn lan.
- Thiết kế phép thử có kiểm soát, thay đổi từng yếu tố và xác định trước kết quả mong đợi.
- Dùng log, metrics, socket state và packet capture để kiểm tra giả thuyết.
- Phân biệt tương quan với quan hệ nhân quả, đồng thời ghi nhận bằng chứng phản bác.
- Xác nhận nguyên nhân bằng cách tái hiện, loại bỏ và kiểm tra lại sau khi sửa.
- Viết báo cáo sự cố có mức độ tin cậy, giới hạn quan sát và bước tiếp theo rõ ràng.

## 1. Vì sao cần lập giả thuyết trước khi điều tra?

Một báo cáo như “TCP chậm”, “UDP mất packet” hoặc “kết nối thỉnh thoảng bị reset” chưa mô tả đủ một sự cố. Cùng một triệu chứng có thể xuất phát từ nhiều nguyên nhân: ứng dụng chưa gửi dữ liệu, parser chờ frame chưa đủ, socket receive queue đầy, congestion, packet loss, firewall, NAT timeout, MTU không phù hợp hoặc server quá tải.

Nếu bắt đầu bằng cách chạy nhiều lệnh hoặc thay đổi cấu hình ngay, ta dễ thu được nhiều dữ liệu nhưng không biết dữ liệu nào trả lời câu hỏi nào. Một quy trình tốt bắt đầu bằng triệu chứng cụ thể, tạo ra một số giả thuyết có thể kiểm chứng, rồi chọn phép đo giúp phân biệt chúng.

Ví dụ, thay vì ghi “TCP không hoạt động”, hãy mô tả:

> Client hoàn tất TCP handshake đến `server:8443`, gửi một request 2 KiB, nhận ACK cho toàn bộ byte request nhưng không nhận response trong 5 giây. Lỗi chỉ xuất hiện trên connection được tái sử dụng sau ít nhất 10 phút idle.

Mô tả này đã thu hẹp vấn đề: TCP handshake thành công, dữ liệu request được TCP stack phía nhận ACK, và lỗi có liên hệ với connection idle. Tuy nhiên, nó chưa chứng minh process server đã đọc request hoặc NAT là nguyên nhân. Các giả thuyết cần được kiểm tra tiếp.

~~~mermaid
flowchart TD
    A[Triệu chứng được mô tả rõ] --> B[Thu thập baseline và phạm vi]
    B --> C[Lập giả thuyết cạnh tranh]
    C --> D[Chọn bằng chứng phân biệt]
    D --> E[Thực hiện phép thử có kiểm soát]
    E --> F{Kết quả phù hợp giả thuyết?}
    F -->|Không| G[Loại bỏ hoặc điều chỉnh giả thuyết]
    G --> C
    F -->|Có| H[Tìm bằng chứng xác nhận độc lập]
    H --> I[Thử loại bỏ nguyên nhân]
    I --> J{Lỗi biến mất và tái hiện được?}
    J -->|Không| C
    J -->|Có| K[Ghi kết luận và theo dõi sau sửa]
~~~

## 2. Xác định triệu chứng và phạm vi

Trước khi đặt giả thuyết, xác định chính xác điều gì thất bại, xảy ra ở đâu và trong điều kiện nào.

### Mô tả sự cố bằng dữ kiện

Ghi lại:

- **Thời điểm:** bắt đầu, kết thúc, múi giờ và nguồn timestamp.
- **Phạm vi ảnh hưởng:** một client, một subnet, một tenant, một server hay tất cả traffic.
- **Endpoint:** source/destination IP, port, protocol, interface và route liên quan.
- **Tác vụ:** connect, gửi request, nhận response, truyền file, streaming hay heartbeat.
- **Tần suất:** luôn xảy ra, ngẫu nhiên, theo burst, sau thời gian idle hoặc chỉ khi tải cao.
- **Điều kiện kích hoạt:** payload lớn, nhiều connection, một vùng mạng, TLS, VPN, NAT hoặc một phiên bản ứng dụng.
- **Kết quả mong đợi và thực tế:** byte/packet nào cần được gửi, nhận hoặc xác nhận; timeout hoặc lỗi cụ thể là gì.

Không gộp nhiều lỗi khác nhau thành một triệu chứng chung. “Connect timeout”, “connection refused”, “connection reset”, “read timeout” và “UDP response không đến” có thể xảy ra ở những giai đoạn hoàn toàn khác nhau.

### Phân biệt các giai đoạn TCP

| Giai đoạn | Câu hỏi | Dấu hiệu cần ghi |
|---|---|---|
| DNS/route | Client tìm đúng địa chỉ và đường đi chưa? | DNS result, route, interface, next hop. |
| TCP connect | Handshake có hoàn tất không? | SYN, SYN-ACK, ACK, timeout hoặc RST. |
| TLS/application handshake | Giao thức tầng trên có sẵn sàng không? | TLS alert, handshake message, auth result. |
| Request write | Ứng dụng có gửi byte không? | Write call, byte count, payload segment. |
| Server receive | TCP stack và process có nhận/đọc byte không? | ACK, socket queue, read log, parser state. |
| Application processing | Request có được xử lý không? | Worker queue, trace, exception, thời gian xử lý. |
| Response | Server có tạo và gửi response không? | Response log, write queue, segment chiều về. |
| Client receive | Client có đọc đủ response không? | ACK, receive log, framing và timeout. |

Với UDP, không có handshake hay ACK mặc định ở tầng transport. Phải xác định ứng dụng có gửi datagram, datagram có đến socket nhận, và protocol ứng dụng có response hoặc sequence number riêng hay không.

## 3. Lập giả thuyết cạnh tranh

Một giả thuyết tốt có ba phần:

1. **Nguyên nhân dự kiến:** điều gì có thể gây lỗi.
2. **Dự đoán quan sát:** nếu giả thuyết đúng, ta sẽ thấy gì trong log, metrics hoặc packet capture.
3. **Điều kiện bác bỏ:** bằng chứng nào cho thấy giả thuyết không phù hợp.

Ví dụ bảng giả thuyết cho lỗi “request TCP bị treo sau khi tái sử dụng connection nhàn rỗi”:

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng có thể bác bỏ |
|---|---|---|
| NAT/firewall đã xóa idle state | Packet đầu sau idle không qua được middlebox; log state/timeout hoặc capture hai phía cho thấy điểm mất | Middlebox còn mapping và packet request đến server đầy đủ. |
| Backend đã đóng socket nhưng pool vẫn giữ connection | Backend capture/log thấy FIN/RST hoặc pool validation không loại connection stale | Backend xác nhận socket vẫn tồn tại và nhận request. |
| Server process không đọc socket | Server TCP ACK request nhưng không có read/handler log; receive queue tăng | Server log xác nhận đọc đủ frame và chuyển đến handler. |
| Parser chờ frame chưa hoàn chỉnh | Byte count không đủ length-prefix/delimiter; parser state đứng chờ | Capture và log cho thấy frame hợp lệ đã được parse đầy đủ. |
| Worker pool bị nghẽn | Request được đọc nhưng queue wait tăng, worker bão hòa | Worker còn capacity và request được xử lý ngay. |
| Packet loss hoặc congestion | Retransmission, RTT tăng, duplicate ACK hoặc loss ở capture/counters | Packet đến và ACK tiến triển ổn định, không có dấu hiệu congestion liên quan. |

Không chọn một giả thuyết chỉ vì nó quen thuộc hoặc từng gây lỗi trước đây. Giữ ít nhất hai khả năng hợp lý cho đến khi có bằng chứng phân biệt. Có thể xếp hạng theo phạm vi ảnh hưởng, mức phù hợp với triệu chứng, chi phí kiểm chứng và rủi ro của phép thử.

### Dùng giả thuyết để chọn phép đo

Nếu hai giả thuyết dự đoán cùng một kết quả ở một điểm capture, capture đó không đủ để phân biệt chúng. Hãy chọn một phép đo ở điểm khác hoặc một metric khác.

Ví dụ: “server chưa đọc socket” và “parser chờ frame thiếu byte” đều có thể dẫn đến không có response. Kiểm tra TCP ACK chỉ chứng minh TCP stack đã nhận byte; cần thêm read log, parser state hoặc socket queue để phân biệt.

## 4. Lập bản đồ đường đi và ranh giới tin cậy

Vẽ đường đi từ client đến server, bao gồm các thiết bị có thể thay đổi packet hoặc giữ trạng thái:

~~~mermaid
flowchart LR
    C[Client process] --> CS[Client socket / TCP stack]
    CS --> N[NIC / access network]
    N --> FW[Firewall / NAT]
    FW --> LB[Load balancer / proxy]
    LB --> S[Server NIC / TCP stack]
    S --> A[Server process]
    A --> W[Worker / application handler]
~~~

Không phải hệ thống nào cũng có đủ các thành phần trên. Hãy vẽ đúng topology thực tế và đánh dấu:

- Vị trí NAT và tuple trước/sau dịch địa chỉ.
- Điểm kết thúc TCP: end-to-end hay proxy L7 tạo hai connection độc lập.
- Firewall rule, VPN, tunnel và thiết bị inspection.
- Interface capture ở từng host hoặc middlebox.
- Nơi ghi log ứng dụng, metrics và trace ID.
- Nguồn thời gian và clock offset nếu cần đối chiếu nhiều host.

Sơ đồ giúp tránh giả định sai rằng packet quan sát ở client có cùng tuple hoặc cùng connection với packet quan sát ở backend.

## 5. Thu thập baseline trước khi tái hiện

Baseline là dữ liệu của một lần chạy bình thường trong cùng điều kiện gần nhất có thể. Không có baseline, ta khó biết số đo hiện tại có bất thường hay vốn là đặc tính của hệ thống.

Thu thập các thông tin tối thiểu:

| Nhóm | Baseline nên ghi |
|---|---|
| Ứng dụng | Version, request ID, latency, error rate, byte count, timeout cấu hình. |
| Host | CPU, memory, load, file descriptor, process/thread count. |
| Socket | TCP state, send/receive queue, retransmission, RTT, window. |
| Mạng | Interface counters, drops, errors, bandwidth, route và MTU. |
| Middlebox | Connection count, state table usage, timeout, reset/drop counters. |
| Capture | Interface, filter, snap length, timestamp type, capture drop count. |

Ví dụ lệnh chỉ đọc trên Linux:

~~~bash
ip addr
ip route get 192.0.2.20
ss -tinm
ss -s
ip -s link show dev eth0
~~~

Thay `192.0.2.20` và `eth0` bằng endpoint/interface của lab. `ss -tinm` có thể hiển thị thông tin TCP như RTT, retransmission và socket memory tùy kernel; `ip -s link` cung cấp counters của interface. Các lệnh này là ảnh chụp tại thời điểm chạy, vì vậy cần ghi timestamp và lấy mẫu lặp lại khi điều tra sự cố thoáng qua.

Trên Windows có thể dùng:

~~~powershell
Get-NetTCPConnection
Get-NetAdapterStatistics
Get-Counter '\TCPv4\Segments Retransmitted/sec'
~~~

Tên performance counter có thể khác theo phiên bản Windows và ngôn ngữ hệ điều hành. Xác nhận counter có tồn tại trước khi dùng trong automation.

## 6. Chọn bằng chứng phù hợp với từng giả thuyết

Không phải công cụ nào cũng trả lời được mọi câu hỏi. Ghép bằng chứng từ nhiều lớp:

| Nguồn bằng chứng | Trả lời tốt câu hỏi nào? | Không tự chứng minh được |
|---|---|---|
| Application log/trace | Request có vào handler, lỗi ở bước nào, xử lý mất bao lâu? | Packet đã đi qua từng hop mạng nào. |
| Socket state/queue | Host đang giữ connection nào, queue có tăng không? | State table của NAT/firewall ở thiết bị khác. |
| Packet capture | Packet/flag/sequence nào xuất hiện tại interface capture? | Process đã đọc hoặc xử lý payload. |
| Interface counters | NIC/interface có drop/error không? | Packet cụ thể nào bị mất nếu không có capture tương quan. |
| Host metrics | CPU, memory, worker, file descriptor có bão hòa không? | Nguyên nhân duy nhất của một request lỗi. |
| Middlebox logs | Flow bị reset/drop/expire ở thiết bị nào theo log? | Hành vi của endpoint nếu log thiếu hoặc không tương quan được. |
| Active probe | Đường đi hiện tại có kết nối/đáp ứng không? | Sự cố lịch sử hoặc workload ứng dụng thực tế. |

### Ví dụ chọn bằng chứng

- Nghi **port không listen**: kiểm tra listener trên server và capture SYN/RST gần server.
- Nghi **packet mất**: capture cùng flow ở sender và receiver, kiểm tra capture drops, retransmission và interface counters.
- Nghi **receive window bằng 0**: xem ACK/window trong capture và socket receive queue phía nhận.
- Nghi **parser chờ frame**: đối chiếu byte count, length-prefix/delimiter và parser state.
- Nghi **NAT idle timeout**: so sánh packet trước/sau NAT và log/conntrack timer; tái hiện sau các khoảng idle khác nhau.
- Nghi **UDP datagram bị drop**: gắn sequence number ở tầng ứng dụng, so sánh số gửi/nhận và socket receive drops.

## 7. Thu thập packet capture có mục tiêu

Capture nên được bắt đầu trước khi tái hiện và giữ đủ ngữ cảnh của flow. Tránh chỉ capture packet cuối cùng hoặc chỉ filter RST nếu chưa hiểu chuỗi sự kiện.

Ví dụ capture một TCP flow trên Linux:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.20 and tcp port 8443' \
  -w incident-client-side.pcap
~~~

Capture UDP:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.20 and udp port 9000' \
  -w incident-udp.pcap
~~~

Ghi lại interface, filter, thời gian bắt đầu/kết thúc, host, timezone, timestamp source và thống kê packet dropped khi dừng capture. Với dữ liệu nhạy cảm, giới hạn thời gian, quyền truy cập và retention của file pcap.

Khi so sánh hai host, đồng bộ thời gian hoặc ghi clock offset. Nếu không, thứ tự timestamp giữa hai capture có thể sai. Với TCP, ghép segment bằng tuple và sequence range; với UDP, nên có message ID/sequence number do ứng dụng đặt trong payload.

### Đọc các dấu hiệu TCP

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| SYN lặp lại, không có SYN-ACK | Route, firewall drop, server down, listener hoặc SYN backlog. |
| SYN nhận RST ngay | Không có listener hoặc thiết bị reject bằng reset. |
| Handshake hoàn tất nhưng không có payload | Client chưa gửi, TLS/application handshake đang chờ hoặc capture sai điểm. |
| Payload lặp lại với cùng sequence range | Retransmission; kiểm tra ACK, loss và capture drops. |
| ACK quảng bá window bằng 0 | Receiver không tiêu thụ dữ liệu kịp hoặc receive buffer đầy. |
| Payload được ACK nhưng không có response | Kiểm tra process read, parser, worker, application logic và chiều response. |
| FIN/RST xuất hiện | Xác định chiều, điểm capture đầu tiên và lý do đóng. |

### Đọc các dấu hiệu UDP

UDP không có ACK, sequence number hoặc retransmission mặc định ở transport. Một capture sender có datagram không chứng minh receiver đã nhận. Hãy dùng message ID, sequence number và response/telemetry ở tầng ứng dụng nếu cần xác định loss, duplicate hoặc reorder.

Nếu datagram xuất hiện tại sender nhưng không có tại receiver, kiểm tra route, ACL, NAT mapping, MTU/fragmentation, NIC counters, kernel receive queue và capture drops. Nếu datagram đến interface receiver nhưng ứng dụng không xử lý, kiểm tra socket bind, receive buffer, process scheduling và parser.

## 8. Thiết kế phép thử có kiểm soát

Một phép thử tốt chỉ thay đổi một yếu tố chính, có baseline, thời lượng và kết quả dự đoán rõ ràng.

Ví dụ kiểm tra giả thuyết “idle timeout của middlebox làm connection pool tái sử dụng socket stale”:

1. Tạo connection mới và gửi một request thành công.
2. Để connection idle trong một khoảng ngắn, ví dụ 30 giây; gửi request thứ hai.
3. Lặp lại với các khoảng idle tăng dần, ví dụ 2 phút, 5 phút và 10 phút.
4. Capture ở client và server; ghi log pool, endpoint và middlebox nếu có.
5. So sánh packet đầu tiên sau idle, RST/FIN, retransmission và response.
6. Lặp với connection mới cho mỗi request để kiểm tra lỗi có phụ thuộc reuse hay không.
7. Nếu có thể, thay đổi riêng idle eviction của pool hoặc timer middlebox trong môi trường được phép rồi lặp lại.

Nếu chỉ connection cũ sau một khoảng idle cố định thất bại, còn connection mới hoạt động, giả thuyết stale state được củng cố. Tuy nhiên, vẫn cần xác định thiết bị nào đóng hoặc xóa state bằng capture/log tại ranh giới phù hợp.

### Ma trận phép thử

| Biến thử nghiệm | Giá trị so sánh | Điều giữ nguyên |
|---|---|---|
| Thời gian idle | Ngắn / trung bình / dài | Cùng client, server, request và route. |
| Connection reuse | Reuse / connection mới | Cùng payload và thời điểm tải. |
| Payload size | Nhỏ / vừa / lớn | Cùng protocol, concurrency và đường đi. |
| Concurrency | 1 / 10 / 100 phiên | Cùng thời lượng và payload. |
| Network impairment | Baseline / delay / loss | Chỉ thay một tham số `netem` mỗi lần. |
| Protocol | TCP / UDP | Cùng endpoint và điều kiện, nhưng diễn giải metric theo semantics từng protocol. |

Không thay đổi đồng thời timeout, MTU, firewall, payload và số worker. Nếu lỗi biến mất sau nhiều thay đổi cùng lúc, không thể biết thay đổi nào là nguyên nhân.

## 9. Dùng công cụ active test đúng phạm vi

Các công cụ chủ động có thể giúp tách lỗi transport khỏi lỗi ứng dụng, nhưng mỗi công cụ chỉ chứng minh một phần:

- `ping`: kiểm tra ICMP echo giữa hai điểm nếu ICMP được phép; không chứng minh TCP/UDP port hoạt động.
- `nc`/`ncat`: kiểm tra khả năng mở TCP connection hoặc gửi/nhận dữ liệu đơn giản; không kiểm tra đầy đủ TLS và protocol ứng dụng.
- `curl -v`: quan sát DNS, TCP connect, TLS và HTTP theo giai đoạn.
- `openssl s_client`: kiểm tra TLS handshake đến endpoint TLS.
- `iperf3`: đo throughput TCP hoặc bitrate/loss/jitter UDP trong workload thử nghiệm.
- `traceroute`/`tracepath`: cung cấp dấu hiệu về đường đi và MTU, nhưng router có thể không phản hồi probe.

Ví dụ kiểm tra TCP port và TLS:

~~~bash
nc -vz 192.0.2.20 8443
openssl s_client -connect 192.0.2.20:8443 -servername service.example
~~~

Địa chỉ `192.0.2.20` là ví dụ tài liệu; thay bằng endpoint được phép kiểm tra. Nếu service không dùng TLS, `openssl s_client` không phù hợp. Kết quả `nc` connect thành công chỉ chứng minh TCP handshake, không chứng minh server xử lý request đúng.

## 10. Kiểm chứng giả thuyết và tìm bằng chứng phản bác

Một phép thử không chỉ nhằm tìm dữ liệu ủng hộ. Cần xác định trước dữ liệu nào sẽ khiến ta từ bỏ giả thuyết.

Ví dụ:

**Giả thuyết:** firewall xóa TCP state sau 5 phút idle.

- Dự đoán: connection reuse sau khoảng idle lớn hơn 5 phút thất bại; capture trước firewall có packet nhưng capture sau firewall không có; log firewall có entry expire/drop tương ứng.
- Bằng chứng phản bác: firewall vẫn có state và packet đi qua; server capture nhận request đầy đủ; lỗi xuất hiện cả trên connection mới không idle.
- Phép thử bổ sung: kiểm tra một flow không đi qua firewall đó hoặc thay idle duration có kiểm soát trong môi trường thử nghiệm.

Nếu giả thuyết không phù hợp, cập nhật bảng thay vì cố giải thích mọi dữ liệu theo giả thuyết ban đầu. Một kết quả “không tái hiện” cũng cần ghi điều kiện thử nghiệm, số lần lặp và độ tin cậy; nó không chứng minh lỗi không tồn tại.

### Tránh thiên kiến xác nhận

- Ghi dự đoán trước khi chạy test.
- Giữ lại packet/log không phù hợp với giả thuyết.
- Tìm ít nhất một giả thuyết cạnh tranh.
- Dùng phép thử có thể phân biệt hai giả thuyết.
- Không thay đổi nhiều biến cùng lúc.
- Nhờ người khác xem lại kết luận khi tác động sự cố lớn.

## 11. Xác nhận nguyên nhân bằng can thiệp

Một tương quan như “lỗi xảy ra khi CPU cao” chưa chứng minh CPU là nguyên nhân. Để tăng độ tin cậy, cần một can thiệp có kiểm soát:

1. Xác định biến nghi ngờ có thể thay đổi an toàn.
2. Ghi baseline trước khi thay đổi.
3. Thay đổi một biến trong môi trường thử nghiệm hoặc cửa sổ được phê duyệt.
4. Kiểm tra triệu chứng có thay đổi đúng như dự đoán không.
5. Khôi phục giá trị ban đầu để xem lỗi có quay lại không, nếu việc tái lập an toàn và phù hợp.
6. Kiểm tra rằng thay đổi không chỉ che triệu chứng bằng cách tăng timeout hoặc buffer quá mức.

Ví dụ: nếu tăng `SO_RCVBUF` làm lỗi giảm, điều đó gợi ý receive queue có liên quan nhưng chưa chứng minh đây là nguyên nhân gốc. Có thể ứng dụng đọc chậm; buffer lớn hơn chỉ trì hoãn thời điểm đầy. Cần đo tốc độ đọc, queue occupancy, worker latency và CPU để hiểu cơ chế.

Không thực hiện thay đổi firewall, route, MTU hoặc rate limit trên production khi chưa có quyền và kế hoạch rollback. Trong lab, ghi lại lệnh thay đổi và lệnh khôi phục để kết quả có thể lặp lại.

## 12. Phân biệt nguyên nhân gốc với yếu tố góp phần

Một sự cố có thể cần nhiều điều kiện cùng xuất hiện. Ví dụ:

- NAT idle timeout xóa mapping là nguyên nhân trực tiếp.
- Connection pool giữ socket lâu hơn timeout là yếu tố làm ứng dụng tái sử dụng socket stale.
- Thiếu retry an toàn làm lỗi hiển thị cho người dùng.
- Thiếu metric pool age khiến phát hiện chậm.

Không nhất thiết chỉ có một yếu tố. Báo cáo nên phân loại:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Nguyên nhân trực tiếp | Sự kiện làm thao tác thất bại | Mapping bị xóa trước request tiếp theo. |
| Điều kiện kích hoạt | Điều kiện khiến nguyên nhân xuất hiện | Connection không có traffic trong 8 phút. |
| Yếu tố góp phần | Làm lỗi dễ xảy ra hoặc tăng tác động | Pool không evict connection theo idle age. |
| Yếu tố phát hiện | Làm chậm hoặc tăng tốc nhận biết | Thiếu log close reason và stale reuse counter. |
| Biện pháp giảm tác động | Hạn chế hậu quả nhưng không loại nguyên nhân | Reconnect và retry request idempotent. |

Phân loại này giúp nhóm chọn giải pháp phù hợp: sửa timer, pool policy, giao thức phục hồi, quan sát hoặc nhiều lớp kết hợp.

## 13. Ví dụ: điều tra UDP datagram loss

Giả sử ứng dụng gửi 10.000 datagram UDP nhưng receiver chỉ xử lý 9.700. Chưa thể kết luận 300 datagram mất trên mạng.

Các giả thuyết:

| Giả thuyết | Bằng chứng cần thu |
|---|---|
| Sender không thực sự gửi đủ | Sender send counter, return value, application sequence number. |
| Packet mất trên đường truyền | Capture sender và receiver, capture drops, router/NIC counters. |
| Datagrams bị fragment và một fragment mất | Datagram size, MTU, IP fragmentation và ICMP feedback. |
| Kernel receiver drop do socket buffer đầy | UDP receive queue, socket drop counters, process read rate. |
| Process nhận nhưng parser loại bỏ | Application receive count, parse error và sequence gap. |
| Duplicate/reorder làm bộ đếm sai | Message ID, sequence number và quy tắc deduplicate/reorder. |

Thiết kế test:

1. Đặt sequence number tăng dần trong mỗi datagram payload.
2. Ghi số datagram và byte sender đã gửi.
3. Capture ở sender và receiver cùng thời gian.
4. Ghi socket receive drops và số datagram process đọc được.
5. Chạy baseline ở bitrate thấp, sau đó tăng bitrate từng bước.
6. Lặp lại với datagram nhỏ hơn để kiểm tra MTU/fragmentation.
7. Đối chiếu các sequence gap ở từng điểm quan sát.

Nếu sender capture có đủ packet nhưng receiver capture thiếu, cần kiểm tra đường truyền hoặc capture receiver. Nếu receiver capture có đủ packet nhưng process chỉ đọc 9.700, tập trung vào kernel receive queue, scheduling và parser. Nếu process đọc đủ nhưng ứng dụng ghi nhận ít hơn, lỗi nằm sau socket receive.

## 14. Ví dụ: điều tra TCP throughput thấp

Giả sử một transfer TCP đạt 20 Mbit/s trong khi đường truyền dự kiến hỗ trợ 1 Gbit/s. Không nên kết luận ngay congestion control hoặc NIC lỗi.

Các giả thuyết cạnh tranh:

- RTT cao khiến một flow đơn không lấp đầy bandwidth-delay product.
- Packet loss làm TCP giảm congestion window và retransmit.
- Receive window hoặc socket buffer giới hạn lượng dữ liệu đang bay.
- Server/client CPU hoặc encryption là bottleneck.
- NIC/interface negotiation hoặc shaping giới hạn tốc độ.
- Ứng dụng đọc/ghi theo chunk nhỏ hoặc worker bị block.

Bằng chứng cần đối chiếu:

- `iperf3` một luồng và nhiều luồng trong cùng điều kiện.
- RTT, retransmission, congestion window và receive window.
- CPU user/system, NIC throughput, drops/errors.
- Socket send/receive queue và tốc độ ứng dụng tiêu thụ dữ liệu.
- Capture hai đầu để xác định retransmission, window update và khoảng ngừng truyền.

Nếu nhiều luồng cải thiện tổng throughput đáng kể, đó là dấu hiệu một flow đơn có thể bị giới hạn bởi RTT/window/congestion behavior, nhưng cần đo thêm trước khi kết luận. Nếu cả nhiều luồng cũng thấp và CPU server đạt 100%, giả thuyết CPU bottleneck đáng ưu tiên hơn.

## 15. Quản lý timeline và chất lượng timestamp

Đối chiếu log và capture từ nhiều host cần timestamp có timezone và clock offset được biết. NTP/chrony thường phù hợp cho đồng bộ server thông thường; PTP/hardware timestamping hữu ích khi cần độ chính xác cao và hạ tầng hỗ trợ.

Khi không thể đồng bộ đồng hồ:

- Dùng monotonic clock để đo duration trong cùng một process.
- Dùng RTT đo tại một host nếu câu hỏi phù hợp.
- Ghép packet bằng sequence number, request ID hoặc payload fingerprint thay vì chỉ dựa vào timestamp.
- Ghi rõ rằng one-way delay giữa hai host chưa thể kết luận chính xác.

Không dùng timestamp nanosecond như bằng chứng rằng clock chính xác nanosecond. Ghi nguồn thời gian, offset ước lượng và capture drops cùng báo cáo.

## 16. Xác nhận sau khi sửa

Sau khi xác định và sửa nguyên nhân, cần kiểm tra rằng biện pháp giải quyết đúng cơ chế lỗi và không tạo regression:

1. Chạy lại đúng kịch bản gây lỗi với cùng payload, concurrency, idle duration và topology.
2. So sánh với baseline trước sửa.
3. Xác nhận metric trực tiếp liên quan đã thay đổi như dự đoán, ví dụ không còn stale connection reuse hoặc receive queue không còn đầy.
4. Kiểm tra các trường hợp biên: tải cao, connection mới, connection lâu ngày, payload lớn và peer chậm.
5. Theo dõi error rate, latency p95/p99, retransmission, drop và resource usage sau rollout.
6. Xác nhận rollback hoặc phương án phục hồi đã được thử và có thể thực hiện.

Một thay đổi làm lỗi biến mất trong một lần chạy chưa đủ chứng minh đã sửa nguyên nhân. Lặp lại nhiều lần, kiểm tra các điều kiện kích hoạt và theo dõi sau triển khai.

## 17. Mẫu ghi chép điều tra

Có thể dùng mẫu sau cho từng sự cố:

~~~text
Incident ID:
Thời gian UTC:
Người/nhóm phụ trách:

Triệu chứng quan sát được:
Phạm vi ảnh hưởng:
Endpoint / protocol / port:
Điều kiện tái hiện:
Kết quả mong đợi:
Kết quả thực tế:

Topology và điểm capture:
Clock source / offset:
Application logs / trace IDs:
Socket state / host metrics:
Packet capture / drop counters:
Middlebox logs:

Giả thuyết A:
- Dự đoán:
- Bằng chứng ủng hộ:
- Bằng chứng phản bác:
- Kết quả test:

Giả thuyết B:
- Dự đoán:
- Bằng chứng ủng hộ:
- Bằng chứng phản bác:
- Kết quả test:

Nguyên nhân được xác nhận:
Yếu tố góp phần:
Biện pháp sửa:
Kết quả kiểm chứng sau sửa:
Giới hạn / điều chưa xác định:
Hành động theo dõi:
~~~

Không điền dữ liệu suy đoán như thể đã được quan sát. Nếu chưa có capture ở phía server, ghi rõ điều đó; nếu timestamp chưa đồng bộ, không đưa ra one-way delay chính xác.

## 18. Những nhầm lẫn thường gặp

- **“Một giả thuyết hợp lý là nguyên nhân.”** Giả thuyết chỉ là điều cần kiểm tra; phải có dự đoán và điều kiện bác bỏ.
- **“TCP ACK nghĩa là ứng dụng đã xử lý request.”** ACK xác nhận byte ở tầng TCP, không xác nhận parser hoặc nghiệp vụ.
- **“Không thấy packet trong pcap nghĩa là packet mất trên mạng.”** Capture có thể drop packet, chọn sai interface hoặc dùng filter quá hẹp.
- **“UDP receiver thiếu packet nghĩa là router làm mất.”** Packet có thể bị drop ở NIC, kernel queue hoặc process; cần sequence number và counters theo từng lớp.
- **“Một lần test thành công chứng minh lỗi đã hết.”** Lỗi phụ thuộc idle time, burst hoặc tải cần được tái hiện đủ điều kiện và lặp lại.
- **“Thay nhiều cấu hình cùng lúc giúp tìm lỗi nhanh.”** Nếu lỗi biến mất, không biết thay đổi nào tác động; thay từng yếu tố giúp kiểm chứng quan hệ nhân quả.
- **“Tăng buffer luôn sửa được throughput.”** Buffer lớn có thể che triệu chứng và tăng memory/latency nếu ứng dụng tiêu thụ dữ liệu chậm.
- **“RTT chia đôi là one-way delay.”** Đường đi bất đối xứng và thời gian xử lý đầu xa khiến phép chia đôi không đáng tin.
- **“Source IP trong RST xác định chắc chắn bên phát.”** NAT, proxy và spoofing có thể làm nguồn quan sát khác nguồn phát thực tế.
- **“Không tái hiện được nghĩa là không có lỗi.”** Có thể điều kiện kích hoạt chưa được tái tạo hoặc lỗi chỉ xảy ra không thường xuyên.

## Ghi nhớ

Điều tra mạng hiệu quả bắt đầu từ triệu chứng cụ thể và phạm vi rõ ràng. Lập nhiều giả thuyết cạnh tranh, ghi dự đoán và điều kiện bác bỏ cho từng giả thuyết. Chọn bằng chứng phân biệt được chúng: application log, socket state, metrics, packet capture hai đầu và log middlebox. Với TCP, theo dõi handshake, payload, ACK, window, retransmission và trạng thái ứng dụng; với UDP, dùng sequence/message ID và counters ở sender, receiver, kernel và process vì transport không có ACK mặc định. Thay đổi một yếu tố mỗi lần, giữ baseline, kiểm tra cả bằng chứng ủng hộ lẫn phản bác. Chỉ xác nhận nguyên nhân khi phép thử có kiểm soát và can thiệp cho kết quả đúng dự đoán; sau sửa phải tái hiện lại điều kiện lỗi và theo dõi regression. Báo cáo tách dữ kiện, giả thuyết, kết luận và giới hạn quan sát.
