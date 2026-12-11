# Checklist rà soát trước khi đưa ứng dụng vào vận hành

Một ứng dụng TCP/UDP chạy được trên máy phát triển chưa có nghĩa là sẵn sàng phục vụ production. Môi trường thật có độ trễ thay đổi, packet loss, NAT/firewall, client gửi chậm, server quá tải, dependency gián đoạn và tiến trình phải khởi động lại trong khi còn kết nối. Checklist trước vận hành giúp nhóm phát triển kiểm tra những điều kiện này một cách có hệ thống, từ thiết kế giao thức đến giám sát và khôi phục sự cố.

TCP cung cấp byte stream tin cậy, có thứ tự và có trạng thái kết nối. UDP chuyển từng datagram, không tự bảo đảm giao hàng, thứ tự hay chống trùng lặp. Những khác biệt này ảnh hưởng trực tiếp đến timeout, retry, framing, giới hạn tài nguyên và cách đo độ tin cậy. Ứng dụng có thể dùng TCP, UDP hoặc cả hai; mỗi luồng cần có mục đích, giới hạn và cách quan sát rõ ràng.

Bài học này cung cấp checklist có thể dùng trong review thiết kế, staging sign-off và go/no-go trước khi phát hành. Mỗi mục nên có bằng chứng kiểm tra được như cấu hình, test report, dashboard, packet capture, runbook hoặc kết quả diễn tập. Đánh dấu hoàn thành chỉ khi có bằng chứng và người chịu trách nhiệm.

## Mục tiêu

Sau bài học, bạn có thể:

- Rà soát lựa chọn TCP/UDP dựa trên ngữ nghĩa dữ liệu và yêu cầu dịch vụ.
- Kiểm tra framing, lifecycle socket, timeout và xử lý lỗi.
- Xác định giới hạn connection, queue, buffer, file descriptor và dependency.
- Đánh giá flow control, congestion control và chính sách reliability của UDP.
- Kiểm tra TLS/DTLS/QUIC, xác thực, phân quyền và quản lý khóa.
- Xác minh NAT, firewall, DNS, IPv4/IPv6 và đường phản hồi.
- Xây dựng dashboard, alert và quy trình chẩn đoán bằng packet capture.
- Chuẩn bị capacity test, graceful shutdown, rollout và rollback.
- Đưa ra quyết định go/no-go dựa trên tiêu chí và bằng chứng cụ thể.

## 1. Xác định giao thức và hợp đồng ứng dụng

Trước khi rà soát cấu hình, hãy ghi lại luồng dữ liệu mà ứng dụng thực sự cần. Không chọn TCP hay UDP chỉ vì một giao thức có vẻ nhanh hơn trong thử nghiệm đơn giản.

### Checklist lựa chọn transport

- [ ] Mỗi luồng được phân loại rõ là TCP, UDP hay giao thức dựa trên QUIC.
- [ ] Tài liệu giải thích vì sao transport phù hợp với yêu cầu dữ liệu.
- [ ] Đã xác định dữ liệu có cần đầy đủ, đúng thứ tự và giao tới ứng dụng hay không.
- [ ] Đã xác định message có deadline hay trở nên vô dụng sau một khoảng thời gian.
- [ ] Đã xác định hành vi khi mất, trễ, lặp hoặc đảo thứ tự message.
- [ ] Đã xác định giới hạn kích thước message và tốc độ gửi.
- [ ] Đã xác định client/server nào chủ động mở kết nối hoặc gửi datagram.
- [ ] Đã xác định phiên bản giao thức, port, địa chỉ bind và dependency mạng.

| Nhu cầu | Hướng thiết kế thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| Dữ liệu cần đầy đủ và theo thứ tự | TCP hoặc stream tin cậy của QUIC | Ứng dụng có framing và deadline phù hợp không? |
| Message độc lập, có deadline ngắn | UDP hoặc QUIC DATAGRAM | Mất message có chấp nhận được không? |
| Datagram cần bảo mật | DTLS hoặc giao thức bảo mật phù hợp trên UDP | Ai xác thực peer và quản lý replay? |
| Giao tiếp HTTP hiện đại với nhiều stream | TLS/TCP hoặc HTTP/3 trên QUIC | Mạng đích có cho phép UDP không? |
| Lệnh cần xác nhận nghiệp vụ | TCP/UDP đều có thể dùng, nhưng cần ACK ứng dụng | ACK có xác nhận xử lý hay chỉ nhận dữ liệu? |

TCP ACK chỉ xác nhận tiến độ nhận byte ở tầng transport. Nó không chứng minh server đã parse request, ghi database hoặc hoàn thành nghiệp vụ. Nếu client cần biết kết quả thao tác, giao thức ứng dụng phải trả response có correlation ID và trạng thái rõ ràng.

Với UDP, nếu cần phát hiện mất hoặc trùng message, ứng dụng phải có sequence/message ID, timeout và chính sách retry hoặc drop. Không phải mọi UDP workload đều nên retransmit: với âm thanh/video thời gian thực, dữ liệu đến quá hạn có thể không còn giá trị.

### Hợp đồng message

- [ ] Message format được version hóa hoặc có quy tắc tương thích rõ ràng.
- [ ] TCP có framing tường minh: length prefix, delimiter có escaping hoặc framing cố định.
- [ ] Parser xử lý được header/body bị chia qua nhiều lần read và nhiều message trong một lần read.
- [ ] Parser từ chối length âm, length vượt giới hạn, trường thiếu và dữ liệu sai định dạng.
- [ ] UDP kiểm tra datagram tối thiểu/tối đa trước khi parse.
- [ ] Message ID, sequence number và correlation ID có phạm vi duy nhất phù hợp.
- [ ] Quy tắc duplicate, replay, out-of-order và version mismatch được tài liệu hóa.
- [ ] Client và server thống nhất encoding, byte order, đơn vị thời gian và ý nghĩa từng field.

TCP là byte stream, vì vậy một lần send không tương ứng với một lần recv. Nếu sender ghi header và body riêng, receiver có thể đọc một phần header, hoặc đọc cả header cùng một phần body. Không dùng ranh giới packet TCP để thay thế framing ở tầng ứng dụng.

## 2. Socket lifecycle và xử lý lỗi

Socket cần một lifecycle rõ ràng từ lúc tạo đến khi đóng. Mọi đường đi lỗi, timeout, cancel và shutdown đều phải giải phóng tài nguyên.

### Checklist TCP

- [ ] Server bind vào địa chỉ/interface dự định, không vô tình expose trên mọi interface.
- [ ] Listener có backlog phù hợp và có giám sát số kết nối chờ accept.
- [ ] Accept loop xử lý lỗi tạm thời và lỗi listener đã đóng.
- [ ] Mỗi connection có owner rõ ràng và một chính sách đóng socket.
- [ ] EOF từ recv/read được hiểu là peer đã đóng hướng gửi của nó.
- [ ] Có xử lý half-close nếu giao thức cần một chiều gửi tiếp sau khi chiều kia kết thúc.
- [ ] Lỗi reset, broken pipe, timeout và peer disconnect được phân loại.
- [ ] Không tiếp tục dùng socket sau khi đã đóng hoặc sau lỗi khiến trạng thái không còn tin cậy.
- [ ] Kết nối được đóng trong finally/context manager hoặc cơ chế tương đương.

### Checklist UDP

- [ ] Socket bind đúng địa chỉ và port.
- [ ] Ứng dụng phân biệt lỗi cục bộ khi gửi với mất datagram không thể quan sát trực tiếp.
- [ ] Receiver xử lý datagram độc lập và không giả định thứ tự đến.
- [ ] Có giới hạn kích thước datagram và chính sách với packet sai định dạng.
- [ ] Có xử lý ICMP errors hoặc socket errors theo khả năng của nền tảng.
- [ ] Có quy tắc phân biệt peer hợp lệ và datagram từ nguồn không mong muốn.
- [ ] Không giả định UDP socket connect() thực hiện handshake hay xác nhận peer còn hoạt động.

UDP socket connect() thường chỉ gắn peer mặc định cho thao tác gửi và lọc địa chỉ nguồn nhận theo hệ điều hành. Nó không tạo kết nối transport như TCP và không chứng minh peer đang lắng nghe.

## 3. Timeout, deadline và retry

Timeout phải phản ánh mục tiêu nghiệp vụ. Một giá trị timeout duy nhất cho toàn bộ request thường không đủ vì connect, đọc, ghi và chờ dependency có đặc tính khác nhau.

### Checklist timeout

- [ ] Có timeout thiết lập kết nối.
- [ ] Có timeout đọc và chính sách xử lý client gửi dữ liệu quá chậm.
- [ ] Có timeout ghi hoặc giới hạn thời gian chờ outbound queue/socket.
- [ ] Có deadline tổng thể cho request hoặc thao tác nghiệp vụ.
- [ ] Timeout của dependency nằm trong deadline còn lại của request.
- [ ] Có idle timeout và giới hạn lifetime cho connection dài hạn.
- [ ] Timeout được cấu hình tập trung, có thể quan sát và thay đổi an toàn.
- [ ] Timeout test bao gồm peer im lặng, peer gửi từng phần và peer ngắt giữa message.

Phân biệt:

| Loại thời gian | Giới hạn điều gì? | Ví dụ lỗi cần tránh |
|---|---|---|
| Connect timeout | Thời gian thiết lập TCP connection | Thread chờ connect vô hạn |
| Read timeout | Thời gian chờ một lần đọc có tiến triển | Client giữ connection bằng cách gửi rất chậm |
| Write timeout | Thời gian chờ gửi dữ liệu tiến triển | Client không đọc khiến send queue đầy |
| Request deadline | Tổng thời gian xử lý request | Nhiều thao tác con mỗi thao tác đều dùng timeout dài |
| Idle timeout | Thời gian không có hoạt động hợp lệ | Socket rảnh giữ tài nguyên mãi |
| UDP response timeout | Thời gian chờ response ứng dụng | Client chờ echo vô hạn |

Một read timeout thường không phải deadline tổng thể. Client có thể gửi một byte ngay trước mỗi lần timeout và giữ connection mở rất lâu. Dùng deadline tuyệt đối cho toàn bộ message hoặc request khi cần giới hạn tổng thời gian.

### Checklist retry

- [ ] Chỉ retry lỗi được phân loại là tạm thời.
- [ ] Retry có giới hạn số lần và tổng thời gian.
- [ ] Có exponential backoff và jitter để tránh nhiều client retry cùng lúc.
- [ ] Không retry thao tác không idempotent nếu không có idempotency key.
- [ ] Mỗi retry có request ID ổn định để server nhận diện cùng một thao tác.
- [ ] Có circuit breaker hoặc cơ chế ngừng gọi dependency khi lỗi kéo dài.
- [ ] Có giới hạn retry tổng thể để tránh retry storm.
- [ ] Log phân biệt lần gửi đầu và lần retry.

Nếu client mất kết nối sau khi gửi lệnh nhưng trước khi nhận response, kết quả nghiệp vụ có thể không xác định: server có thể chưa nhận, đã nhận nhưng chưa xử lý, hoặc đã xử lý xong nhưng response bị mất. Không nên tự động gửi lại lệnh tạo tác động nếu server không hỗ trợ idempotency hoặc truy vấn trạng thái theo request ID.

## 4. Flow control, congestion control và backpressure

TCP có hai giới hạn quan trọng: receive window (rwnd) do receiver quảng bá để bảo vệ receive buffer và congestion window (cwnd) do sender duy trì để tránh làm quá tải mạng. Lượng dữ liệu đang outstanding thường bị giới hạn bởi giá trị nhỏ hơn giữa hai cửa sổ.

UDP không có receive window hoặc congestion control tích hợp tương đương TCP. Ứng dụng gửi UDP cần có chính sách rate control và phản ứng với congestion phù hợp workload; không được giả định rằng UDP có thể gửi vô hạn mà không ảnh hưởng mạng.

### Checklist TCP

- [ ] Ứng dụng xử lý được receive window thu hẹp hoặc zero window.
- [ ] Queue nội bộ có giới hạn và có backpressure khi đầy.
- [ ] Producer không thể tạo hàng đợi vô hạn khi consumer chậm.
- [ ] Có giới hạn số connection và số request đang xử lý.
- [ ] Có đo send queue, receive queue, RTT và retransmission.
- [ ] Không giữ lock chung trong lúc chờ network I/O.
- [ ] Server đọc request đủ nhanh hoặc chủ động pause/resume theo capacity.

### Checklist UDP

- [ ] Có rate limit hoặc pacing ở sender.
- [ ] Có giới hạn số datagram/byte nhận trong một đơn vị thời gian.
- [ ] Có giới hạn queue và chính sách drop khi receiver quá tải.
- [ ] Có đo receive queue overflow và kernel drop counter nếu nền tảng hỗ trợ.
- [ ] Có quy tắc phản hồi overload hoặc giảm tốc độ.
- [ ] Retry không làm tăng tải khi receiver đang quá tải.
- [ ] Datagram có deadline; dữ liệu quá hạn được drop thay vì xử lý vô ích nếu phù hợp.

### Giới hạn tài nguyên

- [ ] Giới hạn active connection, concurrent request và concurrent outbound call riêng biệt.
- [ ] Giới hạn kích thước frame, datagram, buffer và queue.
- [ ] Giới hạn file descriptor và theo dõi mức sử dụng.
- [ ] Database pool có capacity hữu hạn và timeout chờ.
- [ ] CPU-bound work dùng pool hoặc semaphore có giới hạn.
- [ ] Có quota theo client, tenant hoặc nguồn khi cần.
- [ ] Load shedding có hành vi xác định khi hệ thống quá tải.

Virtual thread hoặc asynchronous I/O có thể giảm chi phí chờ, nhưng không tạo thêm socket, file descriptor, heap, CPU, database connection hoặc băng thông. Capacity phải được kiểm soát tại nơi tài nguyên thực sự bị tiêu thụ.

## 5. Bảo mật transport và danh tính peer

TCP và UDP không tự mã hóa payload. Nếu dữ liệu đi qua mạng không đáng tin cậy, cần lớp bảo mật phù hợp với transport và yêu cầu ứng dụng.

### Checklist TLS/DTLS/QUIC

- [ ] TLS được bật cho TCP khi dữ liệu hoặc danh tính cần bảo vệ.
- [ ] DTLS hoặc cơ chế bảo mật datagram phù hợp được dùng nếu ứng dụng UDP cần mã hóa/xác thực.
- [ ] QUIC dùng implementation được duy trì và cấu hình TLS 1.3 đúng cách.
- [ ] Phiên bản giao thức và cipher suite phù hợp chính sách hiện hành.
- [ ] Certificate chain được xác minh tới trust anchor đáng tin cậy.
- [ ] Hostname/SAN được xác minh; không tắt kiểm tra certificate để né lỗi.
- [ ] Certificate có quy trình cấp phát, gia hạn và thu hồi.
- [ ] Private key và PSK được lưu trong secret manager hoặc kho bảo vệ phù hợp.
- [ ] Có kế hoạch xoay vòng khóa và xử lý khóa bị lộ.
- [ ] mTLS được dùng khi cần xác thực client/service ở tầng transport.
- [ ] Authorization vẫn được kiểm tra riêng sau authentication.
- [ ] 0-RTT chỉ được bật cho thao tác an toàn khi replay; thao tác không idempotent không dùng early data.
- [ ] Log không ghi private key, token, session secret hoặc payload nhạy cảm.

Certificate hợp lệ chứng minh peer có danh tính được trust policy chấp nhận và sở hữu private key tương ứng. Nó không tự cấp quyền truy cập mọi API. Authorization phải kiểm tra role, tenant, scope và hành động.

### Checklist bảo vệ UDP

- [ ] Server xác minh nguồn hoặc danh tính peer theo giao thức.
- [ ] Có rate limit cho handshake và request mới.
- [ ] Không gửi response lớn cho request nhỏ chưa xác thực nếu có nguy cơ amplification.
- [ ] Có giới hạn kích thước và cấu trúc datagram.
- [ ] Có chống replay hoặc sequence validation khi giao thức yêu cầu.
- [ ] Có giới hạn số session/peer và thời gian giữ trạng thái.
- [ ] Có chính sách xử lý source address spoofing và traffic bất thường.

## 6. DNS, địa chỉ, NAT và firewall

Một dịch vụ có thể hoạt động trong staging nhưng thất bại trong production vì DNS, route, NAT hoặc firewall khác nhau. Kiểm tra cả chiều đi và chiều về.

### Checklist DNS và địa chỉ

- [ ] Tên dịch vụ phân giải đúng ở môi trường production.
- [ ] TTL và hành vi cache được hiểu rõ khi thay đổi địa chỉ.
- [ ] Có kiểm tra IPv4 và IPv6 nếu dịch vụ công bố cả hai.
- [ ] Bind address phù hợp: loopback, private interface hoặc public interface theo thiết kế.
- [ ] Không dùng địa chỉ test/documentation trong cấu hình thật.
- [ ] Route và source address được xác minh từ đúng host/container/network namespace.
- [ ] Có kiểm tra DNS failure, stale record và resolver timeout.

### Checklist NAT/firewall

- [ ] Firewall chỉ mở protocol và port cần thiết.
- [ ] Inbound access được giới hạn theo nguồn khi phù hợp.
- [ ] SNAT/DNAT và port forwarding được kiểm tra hai chiều.
- [ ] Có hiểu biết về NAT idle timeout cho TCP và UDP.
- [ ] UDP keepalive có chu kỳ hợp lý nếu cần duy trì mapping.
- [ ] Có kiểm tra double NAT hoặc CGNAT nếu dịch vụ cần nhận kết nối inbound.
- [ ] Đường phản hồi đi qua thiết bị có thể thực hiện reverse translation.
- [ ] Conntrack table, port pool và firewall counters được giám sát.
- [ ] Có xác minh MTU/path MTU và hành vi fragmentation.

NAT không thay thế firewall hay xác thực ứng dụng. Có mapping không có nghĩa mọi nguồn bên ngoài đều được phép gửi vào. Với UDP, mapping có thể hết hạn khi không có datagram trong một khoảng thời gian; timeout phụ thuộc thiết bị và trạng thái.

## 7. MTU, kích thước message và fragmentation

Datagram lớn có thể bị phân mảnh IP hoặc bị drop nếu đường truyền không hỗ trợ kích thước đó. Fragment loss làm mất toàn bộ datagram sau khi reassembly thất bại. Với TCP, MSS và path MTU ảnh hưởng kích thước segment; với UDP, ứng dụng phải chủ động giữ datagram ở kích thước phù hợp với đường đi.

- [ ] Có giới hạn kích thước message ở ứng dụng.
- [ ] TCP parser giới hạn length trước khi cấp phát buffer.
- [ ] UDP payload tránh vượt path MTU khi có thể.
- [ ] Có xử lý ICMP Packet Too Big/Fragmentation Needed theo nền tảng.
- [ ] Không phụ thuộc vào IP fragmentation để truyền message lớn nếu có thể dùng chunking ở ứng dụng.
- [ ] Có kiểm thử qua VPN, tunnel, overlay và đường mạng có MTU thấp.
- [ ] Có quan sát lỗi PMTUD black hole và retransmission bất thường.

Không có một kích thước UDP payload tối ưu cho mọi mạng. Hãy đo và chọn kích thước phù hợp với MTU thực tế, encapsulation overhead và yêu cầu của giao thức.

## 8. Observability và chẩn đoán

Một ứng dụng production cần trả lời được: có bao nhiêu kết nối, bao nhiêu request đang chờ, lỗi xuất hiện ở tầng nào, latency tăng ở đâu và packet có đi qua đúng đường không?

### Checklist metrics

- [ ] Active TCP connections và số UDP datagram/request mỗi giây.
- [ ] Connection attempts, accept failures và connection rejection.
- [ ] Request rate, success/error rate và timeout count.
- [ ] Latency p50, p95 và p99 theo endpoint/operation.
- [ ] TCP retransmission, RTT, reset và zero-window khi có thể quan sát.
- [ ] UDP missing response, sequence gap, duplicate và out-of-order nếu ứng dụng có sequence ID.
- [ ] Queue depth, queue wait time và dropped work.
- [ ] File descriptor, socket memory, heap và CPU.
- [ ] Database pool utilization và dependency latency.
- [ ] DNS lookup latency/failure.
- [ ] TLS handshake failure, certificate expiry và negotiated protocol.
- [ ] Firewall/conntrack drops và interface error/drop counters.

### Checklist logs và tracing

- [ ] Mỗi request có correlation ID hoặc trace ID.
- [ ] Log ghi protocol, peer identity, endpoint và kết quả mà không lộ secret.
- [ ] Lỗi được phân loại: connect, read, write, parse, timeout, reset, authentication, dependency.
- [ ] Có log cho retry, backoff, circuit breaker và load shedding.
- [ ] Có trace xuyên qua proxy và dependency khi kiến trúc hỗ trợ.
- [ ] Timestamp có timezone và đồng bộ giữa các máy.
- [ ] Sampling và retention phù hợp tải production.

### Checklist packet capture

- [ ] Người trực vận hành biết chọn interface và hướng bắt.
- [ ] Có lệnh capture hẹp theo host/port/protocol.
- [ ] Có thể bắt ở hai đầu hoặc hai phía middlebox khi cần.
- [ ] Có kiểm tra capture drops và NIC offload.
- [ ] Có quy trình bảo vệ, chia sẻ và xóa file pcap.
- [ ] Có thể nhận diện TCP handshake, ACK, retransmission, FIN/RST.
- [ ] Có thể đối chiếu UDP request/response bằng tuple hoặc message ID.
- [ ] Có runbook cho tcpdump, Wireshark và công cụ socket như ss.

Ví dụ lệnh chỉ đọc trạng thái socket trên Linux:

~~~bash
ss -s
ss -lntup
ss -tin
~~~

Ví dụ capture ngắn theo endpoint:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 -w service-check.pcap \
  'host 198.51.100.20 and (tcp port 443 or udp port 443)'
~~~

Thay interface, địa chỉ và port bằng giá trị của môi trường thực tế. Packet capture có thể chứa dữ liệu nhạy cảm; lưu ở nơi có quyền truy cập hạn chế và theo chính sách retention.

## 9. Capacity, load test và failure test

Một lần test thành công với một client không cho biết hệ thống sẽ hoạt động ra sao khi hàng nghìn client cùng kết nối hoặc dependency chậm.

### Checklist capacity

- [ ] Xác định mục tiêu throughput, concurrent connection và latency SLO.
- [ ] Load test theo traffic bình thường, peak và burst.
- [ ] Test số lượng connection idle lớn.
- [ ] Test client gửi chậm và client đọc chậm.
- [ ] Test message lớn nhất và message sai định dạng.
- [ ] Test queue đầy, database pool cạn và dependency chậm.
- [ ] Test connection churn và cạn ephemeral port/file descriptor.
- [ ] Test UDP burst và receive queue overflow.
- [ ] Theo dõi CPU, memory, socket, queue, network và dependency trong suốt test.
- [ ] Xác định headroom và ngưỡng load shedding.

### Checklist failure injection

- [ ] Mất packet và tăng latency.
- [ ] TCP reset hoặc peer đóng bất ngờ.
- [ ] UDP request/response bị drop, duplicate hoặc reorder.
- [ ] DNS tạm thời không phân giải được.
- [ ] NAT mapping hết hạn giữa phiên.
- [ ] Certificate hết hạn hoặc trust chain không hợp lệ trong môi trường test.
- [ ] Server restart khi còn connection.
- [ ] Dependency timeout và phục hồi sau sự cố.
- [ ] Client retry đồng loạt sau khi server trở lại.

Failure test phải chạy trong môi trường được phép, với phạm vi và thời gian rõ ràng. Ghi lại expected behavior trước khi chạy; nếu không có expected behavior, kết quả test khó dùng để quyết định release.

## 10. Deployment, graceful shutdown và rollback

Ứng dụng mạng thường giữ connection lâu hơn một request. Rolling deployment có thể ngắt phiên đang hoạt động nếu không có chính sách drain.

### Checklist shutdown

- [ ] Khi nhận tín hiệu shutdown, server ngừng nhận connection mới.
- [ ] Listener/socket được đóng để đánh thức accept đang chờ.
- [ ] Connection hiện tại được drain trong thời hạn cấu hình.
- [ ] Request đang chạy được hoàn tất hoặc hủy theo deadline.
- [ ] Client có quy tắc reconnect với backoff và jitter.
- [ ] UDP server dừng nhận datagram mới và xử lý/loại bỏ queue theo chính sách.
- [ ] Background task và timer được dừng.
- [ ] Socket, file descriptor và executor được giải phóng.
- [ ] Shutdown timeout có giới hạn; không chờ vô hạn.

Với TCP, đóng listener không tự hoàn tất mọi request đang chạy. Cần quản lý connection đang hoạt động và chính sách drain. Với UDP, không có connection để drain theo cách TCP; nhưng ứng dụng vẫn có thể có session, queue hoặc state theo peer cần xử lý.

### Checklist phát hành

- [ ] Cấu hình production được kiểm tra và version hóa.
- [ ] Secret được inject từ kho quản lý secret.
- [ ] Health check phân biệt process sống với khả năng phục vụ traffic.
- [ ] Readiness chỉ thành công khi dependency thiết yếu sẵn sàng theo chính sách.
- [ ] Có canary hoặc rollout từng phần nếu nền tảng hỗ trợ.
- [ ] Có tiêu chí tự động dừng rollout khi error rate/latency vượt ngưỡng.
- [ ] Có bản build/config trước đó để rollback.
- [ ] Thay đổi protocol/message tương thích ngược hoặc có migration plan.
- [ ] Có owner trực vận hành và kênh escalation.
- [ ] Runbook và dashboard đã được kiểm tra bởi người trực.

## 11. Runbook xử lý sự cố ban đầu

Runbook nên giúp người trực xác định lớp lỗi trước khi thay đổi cấu hình.

| Triệu chứng | Kiểm tra đầu tiên | Bằng chứng cần thu |
|---|---|---|
| Client không connect được TCP | DNS, route, listener, firewall, SYN/SYN-ACK | Socket state và capture hai đầu |
| TCP connect thành công nhưng request treo | Framing, read/write timeout, dependency, zero window | Application trace, queue và TCP window |
| TCP retransmission tăng | Loss, congestion, Wi-Fi, path MTU, capture drops | Sequence/ACK, RTT, interface counters |
| UDP client không nhận response | Server bind, firewall, NAT timeout, request/response path | Message ID, server log và capture hai chiều |
| UDP missing tăng dưới burst | Receiver queue, CPU, rate, packet size | Kernel drop counter, queue depth, app metrics |
| Chỉ một số client thất bại | IPv4/IPv6, NAT, source filtering, MTU, DNS cache | Client network context và route |
| TLS handshake thất bại | Certificate, hostname, clock, trust store, version | TLS alert, certificate chain và log |
| Lỗi sau idle period | NAT timeout, idle timeout, keepalive, stale session | Conntrack, socket state và packet capture |

Nguyên tắc điều tra:

1. Ghi thời điểm, client, endpoint, protocol và correlation ID.
2. Xác định lỗi ở DNS, routing, transport, security handshake hay application.
3. Kiểm tra trạng thái socket và metrics trước khi thay đổi cấu hình.
4. Bắt gói tại điểm phù hợp và ghi rõ interface/hướng.
5. So sánh hai phía nếu cần xác định packet mất ở đoạn nào.
6. Kiểm tra dependency và queue để tìm backpressure.
7. Áp dụng mitigation có phạm vi, ghi lại thay đổi và tiêu chí hoàn tác.
8. Sau sự cố, bổ sung test hoặc alert để phát hiện sớm lần sau.

## 12. Bảng checklist go/no-go

Dùng bảng sau trong buổi review trước release. Cột bằng chứng phải trỏ tới test report, dashboard, cấu hình đã review hoặc runbook thực tế.

| Nhóm | Điều kiện GO | Bằng chứng |
|---|---|---|
| Transport | TCP/UDP được chọn đúng theo semantics và deadline | Design note, protocol contract |
| Message | Framing, size limit, version và parser error rõ ràng | Parser tests, compatibility tests |
| Socket | Lifecycle, EOF, reset, close và shutdown được xử lý | Integration tests, shutdown test |
| Timeout | Connect/read/write/request/idle có giới hạn | Config review, timeout tests |
| Retry | Retry bounded, backoff, jitter và idempotency | Retry tests, request ID design |
| Capacity | Connection, queue, buffer, FD và dependency đều có giới hạn | Load test, resource dashboard |
| Flow/congestion | Backpressure TCP và rate control UDP được thiết kế | Slow receiver/burst tests |
| Security | TLS/DTLS/QUIC, identity, authorization và secret an toàn | Security review, handshake tests |
| Network path | DNS, route, NAT, firewall, MTU và return path đúng | Network test, rule review |
| Observability | Metrics, logs, traces, alerts và packet capture runbook có sẵn | Dashboard, alert test, runbook |
| Resilience | Dependency failure, packet loss và restart đã được test | Failure test report |
| Operations | Rollout, drain, rollback và owner trực đã sẵn sàng | Release checklist, rollback rehearsal |

**Quy tắc quyết định:**

- **GO:** tất cả mục bắt buộc đạt, bằng chứng có thể kiểm tra và không còn rủi ro nghiêm trọng chưa có phương án giảm thiểu.
- **GO có điều kiện:** chỉ dùng khi rủi ro còn lại được chấp thuận rõ ràng, có owner, thời hạn và biện pháp giảm thiểu.
- **NO-GO:** còn lỗi bảo mật nghiêm trọng, không có timeout/giới hạn tài nguyên, không thể quan sát lỗi chính, không có rollback hoặc hành vi mất dữ liệu chưa được chấp nhận.

Không đánh dấu GO chỉ vì ứng dụng chạy được trên máy phát triển. Mỗi ngoại lệ phải có người chấp thuận và ngày xem xét lại.

## 13. Mẫu ghi nhận review trước vận hành

Có thể sao chép mẫu này vào ticket hoặc tài liệu release:

~~~text
Service:
Release/version:
Environment:
Review date:
Owner:
Transport(s): TCP / UDP / QUIC

Traffic profile:
- Expected concurrent connections:
- Expected datagrams/requests per second:
- Peak/burst profile:
- Maximum message size:
- Latency and availability SLO:

Evidence:
- Protocol and message contract:
- Timeout/retry configuration:
- Capacity/load test:
- Security/certificate review:
- DNS/NAT/firewall/MTU validation:
- Metrics/dashboard/alerts:
- Packet capture/runbook:
- Shutdown/rollback rehearsal:

Open risks:
- Risk:
- Impact:
- Mitigation:
- Owner:
- Due date:

Decision: GO / CONDITIONAL GO / NO-GO
Approver:
Next review:
~~~

Mẫu cần được điền bằng dữ liệu thật của dịch vụ. Không dùng giá trị ví dụ hoặc số liệu staging để thay cho capacity và SLO production.

## 14. Những sai lầm thường gặp

- **TCP ACK nghĩa là nghiệp vụ đã hoàn tất.** Sai; ACK xác nhận byte ở tầng transport, không xác nhận commit hay xử lý ứng dụng.
- **UDP nhanh nên không cần congestion control.** Sai; ứng dụng UDP vẫn cần rate control và phản ứng với congestion để tránh gây hại mạng.
- **Chỉ cần một timeout cho mọi thao tác.** Sai; connect, read, write, request, idle và dependency deadline có ý nghĩa khác nhau.
- **Retry càng nhiều càng tăng độ tin cậy.** Sai; retry không giới hạn có thể tạo retry storm và lặp tác động nghiệp vụ.
- **Có virtual thread thì không cần giới hạn connection.** Sai; socket, descriptor, heap, CPU và dependency vẫn hữu hạn.
- **NAT thay thế firewall.** Sai; NAT dịch địa chỉ/port, firewall thực thi policy cho phép hoặc chặn.
- **Không thấy packet trong một capture nghĩa là packet chưa được gửi.** Sai; có thể chọn sai interface, namespace, hướng hoặc filter.
- **Health check process sống nghĩa là dịch vụ sẵn sàng.** Sai; readiness cần phản ánh khả năng nhận và xử lý traffic theo chính sách.
- **Đóng listener là graceful shutdown hoàn chỉnh.** Sai; connection và request đang chạy vẫn cần drain hoặc hủy có kiểm soát.
- **GO có thể dựa trên cảm nhận của nhóm.** Sai; quyết định cần tiêu chí, bằng chứng, owner và chấp thuận rủi ro.

## Tự kiểm tra

1. Vì sao TCP ACK không đủ để xác nhận một giao dịch đã hoàn tất?
2. Khi nào UDP cần sequence number và ACK ở tầng ứng dụng?
3. Phân biệt receive window với congestion window.
4. Vì sao read timeout không thay thế request deadline?
5. Retry một request thanh toán cần cơ chế nào để tránh xử lý trùng?
6. Tại sao virtual thread vẫn cần giới hạn connection và database concurrency?
7. Nếu UDP response mất sau khi server đã xử lý request, client nên làm gì để truy vấn kết quả an toàn?
8. Vì sao phải kiểm tra NAT idle timeout cho UDP?
9. Những metrics nào giúp phát hiện backpressure và queue saturation?
10. Vì sao graceful shutdown cần drain connection trước khi tiến trình kết thúc?
11. Khi nào một packet capture đơn lẻ không đủ để định vị packet loss?
12. Điều kiện nào khiến quyết định release phải là NO-GO?

**Gợi ý trả lời:** (1) TCP ACK chỉ xác nhận byte được nhận ở transport; cần response ứng dụng hoặc truy vấn trạng thái để xác nhận nghiệp vụ. (2) Khi cần phát hiện mất, duplicate, reorder hoặc ghép response; ứng dụng phải tự định nghĩa semantics. (3) rwnd bảo vệ receive buffer của peer; cwnd điều tiết lượng dữ liệu đang bay để tránh congestion. (4) Read timeout có thể được làm mới sau mỗi lần đọc; request deadline giới hạn tổng thời gian. (5) Idempotency key/request ID, deduplication và truy vấn trạng thái. (6) Socket, FD, heap, CPU và database vẫn hữu hạn. (7) Dùng request ID để hỏi trạng thái hoặc retry idempotent, không gửi lại lệnh mù quáng. (8) Mapping UDP có thể hết hạn khi idle và làm response không quay lại đúng endpoint. (9) Queue depth, queue wait, active connections, receive drops, latency, FD và dependency pool. (10) Để request hiện tại hoàn tất hoặc bị hủy theo deadline, tránh cắt phiên đột ngột. (11) Khi capture sai interface/hướng, bị drop hoặc chỉ quan sát một phía của middlebox. (12) Còn lỗ hổng nghiêm trọng, tài nguyên không giới hạn, thiếu quan sát, không rollback hoặc dữ liệu có thể mất ngoài mức chấp nhận.
