# Những ngộ nhận thường gặp và cách kiểm chứng bằng thí nghiệm

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Nhận diện những kết luận sai thường gặp khi làm việc với TCP và UDP.
- Phân biệt hành vi của transport với hành vi của socket API và ứng dụng.
- Chuyển một nhận định thành giả thuyết có thể đo, có điều kiện kiểm soát và tiêu chí bác bỏ.
- Thiết kế thí nghiệm để kiểm tra framing, reliability, ordering, latency, throughput, congestion và socket lifecycle.
- Dùng `iperf3`, `tc netem`, `tcpdump`, Wireshark, `ss` và log ứng dụng để thu thập bằng chứng.
- Đọc kết quả có xét đến NAT, firewall, offload, capture drops, clock offset và workload.
- Tránh suy luận quan hệ nhân quả từ một lần benchmark hoặc một dấu hiệu đơn lẻ.
- Ghi lại phương pháp, cấu hình, kết quả và giới hạn để người khác lặp lại thí nghiệm.

## 1. Tại sao phải kiểm chứng thay vì dựa vào khẩu quyết?

TCP và UDP có semantics khác nhau, nhưng nhiều nhận định ngắn gọn về chúng dễ bị hiểu quá mức. Ví dụ, “TCP đáng tin cậy” không có nghĩa một giao dịch nghiệp vụ chắc chắn đã commit; “UDP nhanh” không có nghĩa mọi UDP application luôn có latency thấp; “connect thành công” không chứng minh ứng dụng ở đầu kia đã sẵn sàng.

Một ngộ nhận thường hình thành khi quan sát một kết quả trong một môi trường rồi áp dụng nó cho mọi workload. Throughput đo trong loopback không đại diện cho WAN. Một packet capture trên sender không chứng minh receiver đã nhận. Một lần timeout sau idle không đủ kết luận NAT đã xóa mapping.

Hãy dùng quy trình:

1. Viết nhận định cần kiểm chứng thành một câu có thể đúng hoặc sai.
2. Xác định cơ chế ở lớp nào: application, socket API, TCP/UDP, IP, NIC hay middlebox.
3. Nêu kết quả dự đoán nếu nhận định đúng.
4. Xác định phép đo có thể phân biệt giả thuyết với các nguyên nhân khác.
5. Chỉ thay đổi một yếu tố chính mỗi lần và giữ baseline.
6. Lặp lại đủ số lần, lưu raw output và kiểm tra độ ổn định.
7. Ghi cả bằng chứng phản bác và giới hạn của phép đo.

~~~mermaid
flowchart TD
    A[Ngộ nhận hoặc nhận định] --> B[Viết thành giả thuyết kiểm chứng được]
    B --> C[Xác định cơ chế và biến cần đo]
    C --> D[Thiết lập baseline]
    D --> E[Thay đổi một yếu tố]
    E --> F[Thu metrics, logs và packet capture]
    F --> G{Kết quả có phù hợp dự đoán?}
    G -->|Không| H[Bác bỏ hoặc sửa giả thuyết]
    H --> B
    G -->|Có| I[Lặp lại và kiểm tra giả thuyết cạnh tranh]
    I --> J[Viết kết luận kèm giới hạn]
~~~

## 2. Ngộ nhận: “TCP gửi một message thì receiver đọc một message”

**Thực tế:** TCP cung cấp byte stream có thứ tự. TCP không giữ ranh giới giữa các lần `write()` ở sender. Một lần ghi có thể được chia thành nhiều segment; nhiều lần ghi có thể được gom trong quá trình truyền. Một lần `read()` ở receiver có thể trả về một phần dữ liệu, nhiều phần dữ liệu gộp lại hoặc ít byte hơn số byte ứng dụng yêu cầu.

Ví dụ, client gọi `write()` hai lần với `HELLO` và `WORLD`. Receiver có thể đọc `HELLOWORLD` trong một lần, hoặc đọc `HEL`, rồi `LOWO`, rồi `RLD`. Cả hai hành vi đều phù hợp với TCP byte stream.

**Cách kiểm chứng:** viết một client gửi hai buffer liên tiếp và một server đọc với buffer nhỏ. Ghi lại số byte mỗi lần `read()` trả về. Lặp với kích thước buffer và timing khác nhau. Không dùng packet boundary để suy ra application message boundary.

Thiết kế đúng cần framing, ví dụ:

- Fixed-size record khi mọi message có cùng kích thước.
- Delimiter như newline khi dữ liệu text có quy tắc escape rõ.
- Length-prefix khi payload có kích thước thay đổi.

Với length-prefix, server phải đọc đủ header, kiểm tra length nằm trong giới hạn rồi đọc đủ payload. Không cấp phát theo length chưa xác thực và không giả định một lần `recv()` trả đủ frame.

## 3. Ngộ nhận: “UDP gửi một datagram là chắc chắn receiver nhận được”

**Thực tế:** UDP giữ ranh giới datagram nhưng không có ACK, retransmission hoặc delivery guarantee ở transport. `sendto()` thành công thường chỉ có nghĩa hệ điều hành đã chấp nhận datagram để gửi. Packet vẫn có thể bị mất, bị lọc, bị drop ở queue, đến trùng hoặc đến sai thứ tự.

**Cách kiểm chứng:** thêm sequence number tăng dần vào payload. Ghi số datagram sender đã gửi, capture ở sender và receiver, rồi đếm sequence number mà process receiver thực sự đọc được. So sánh ba số liệu:

1. Datagram mà ứng dụng sender định gửi.
2. Datagram được thấy tại capture point phía sender.
3. Datagram được thấy tại capture point và được process đọc ở receiver.

Nếu sender capture có packet nhưng receiver capture không có, packet có thể mất trên đường đi hoặc capture receiver đã bỏ lỡ nó. Nếu receiver capture thấy packet nhưng process không đếm được, kiểm tra socket receive queue, bind address, buffer, scheduling và parser.

Một sequence gap chỉ chứng minh receiver không quan sát được sequence đó trong tập dữ liệu đang xét. Nó không tự xác định packet bị mất ở router, NIC, kernel hay ứng dụng.

## 4. Ngộ nhận: “TCP ACK nghĩa là ứng dụng đã xử lý request”

**Thực tế:** TCP ACK xác nhận byte đã được TCP stack nhận theo semantics của TCP. Nó không xác nhận process đã đọc byte, parser đã hiểu message, database đã commit hay nghiệp vụ đã thành công.

Ví dụ, server kernel có thể ACK toàn bộ request rồi đặt byte vào receive buffer. Process server bị treo hoặc worker queue bị nghẽn nên ứng dụng chưa đọc request. Client vẫn thấy ACK nhưng không nhận response.

**Cách kiểm chứng:** đối chiếu packet capture với log ở các mốc:

- Client gọi `write()` và số byte được chấp nhận.
- Server TCP stack ACK byte.
- Server process gọi `read()`/`recv()` và nhận bao nhiêu byte.
- Parser hoàn tất frame.
- Handler bắt đầu và kết thúc xử lý.
- Response được ghi ra socket và client đọc được.

Nếu ACK tiến triển nhưng không có read log, điều tra server socket queue, event loop, thread pool và process scheduling. Nếu read hoàn tất nhưng không có response, tập trung vào parser và logic ứng dụng.

Đối với thao tác có tác động, dùng application acknowledgement hoặc idempotency key. Không suy ra trạng thái transaction từ TCP ACK.

## 5. Ngộ nhận: “UDP luôn nhanh hơn TCP”

**Thực tế:** UDP có header nhỏ hơn và không tự thực hiện TCP handshake/retransmission/ordered byte stream, nhưng latency của ứng dụng còn phụ thuộc nhiều yếu tố:

- RTT và route thực tế.
- Queueing delay, congestion và packet loss.
- Kích thước message và packet rate.
- Chi phí xử lý ở user space và kernel.
- Pacing, batching, encryption và serialization.
- Cơ chế reliability hoặc retry mà ứng dụng tự xây trên UDP.
- Hành vi của NAT, firewall và load balancer.

Một UDP application gửi datagram quá nhanh có thể tạo loss và retry ở tầng ứng dụng, khiến thời gian hoàn tất lớn hơn TCP. Một TCP connection đã persistent và có congestion state ổn định có thể phục vụ nhiều request với chi phí thấp hơn việc tạo một transport session mới cho từng datagram exchange.

**Cách kiểm chứng:** so sánh cùng một workload và cùng điều kiện mạng. Ghi latency p50/p95/p99, throughput nhận, loss, retransmission, CPU, packet rate và thời gian xử lý ứng dụng. Nếu protocol UDP tự triển khai ACK/retry, tính cả chi phí đó. Không so sánh một TCP file transfer với một UDP fire-and-forget rồi gọi kết quả là so sánh tốc độ tương đương.

## 6. Ngộ nhận: “TCP luôn chậm hơn UDP vì có handshake”

**Thực tế:** TCP handshake tạo chi phí khi mở connection mới. Nhưng ứng dụng có thể tái sử dụng persistent connection, dùng connection pool hoặc multiplexing ở tầng ứng dụng. Chi phí handshake được amortize qua nhiều request.

UDP không có handshake transport bắt buộc, nhưng protocol có thể cần application handshake, authentication, path validation, key exchange hoặc request-response để xác minh peer. QUIC chạy trên UDP nhưng có handshake và các cơ chế transport riêng.

**Cách kiểm chứng:** đo riêng hai trường hợp:

- Kết nối mới cho mỗi request.
- Một connection persistent phục vụ nhiều request.

Ghi thời gian DNS, TCP connect, TLS handshake, application handshake, request processing và response. Với UDP, ghi thời gian discovery/authentication nếu protocol có. So sánh cùng số request và cùng yêu cầu bảo mật.

## 7. Ngộ nhận: “UDP không cần congestion control”

**Thực tế:** UDP không có congestion control tích hợp như TCP. Nhưng ứng dụng/protocol gửi UDP qua mạng chia sẻ vẫn cần điều tiết tốc độ và phản ứng với congestion. Gửi không giới hạn có thể làm tăng packet loss, queueing delay và ảnh hưởng traffic của người khác.

Các cơ chế thường gặp ở tầng ứng dụng hoặc protocol cấp cao:

- Pacing để tránh burst quá lớn.
- Bitrate adaptation dựa trên feedback.
- Congestion controller được chuẩn hóa hoặc đã được đánh giá.
- Giới hạn packet rate và byte rate.
- Backoff khi không nhận feedback hoặc thấy loss tăng.

**Cách kiểm chứng:** chạy UDP ở nhiều bitrate mục tiêu, ví dụ 1, 5, 10 và 20 Mbit/s trong lab cô lập. Ghi send rate, receive rate, sequence gap, jitter, queue drops và latency. Nếu tăng send rate làm receive rate không tăng nhưng loss/latency tăng, đường truyền hoặc receiver đã chạm giới hạn.

Không dùng Internet hoặc mạng production làm nơi thử flood UDP. Chạy test trong lab được phép và đặt duration/rate cap.

## 8. Ngộ nhận: “TCP connection ESTABLISHED nghĩa là service sẵn sàng”

**Thực tế:** TCP handshake có thể hoàn tất trong kernel trước khi ứng dụng `accept()` hoặc xử lý request. Nếu endpoint là proxy/load balancer, handshake frontend có thể hoàn tất dù backend chưa sẵn sàng. TLS và application handshake còn có thể chưa diễn ra.

**Cách kiểm chứng:** tách các giai đoạn connect, TLS, application greeting, authentication và request. Dùng `curl -v`, `openssl s_client` hoặc client protocol tương ứng để xác định giai đoạn dừng. Trên server, đối chiếu listener, accept log, socket state và application log.

`nc -vz host port` thành công chỉ kiểm tra TCP connect. Nó không chứng minh HTTP, TLS, authentication hoặc protocol riêng hoạt động đúng.

## 9. Ngộ nhận: “Ping thành công nghĩa là TCP/UDP port hoạt động”

**Thực tế:** `ping` thường dùng ICMP Echo. ICMP có thể được cho phép trong khi TCP port bị firewall chặn; hoặc ICMP bị chặn nhưng TCP/UDP service vẫn hoạt động. Các giao thức có policy và đường xử lý riêng.

**Cách kiểm chứng:**

- Dùng `ping` để kiểm tra ICMP reachability khi policy cho phép.
- Dùng `nc`/`ncat` hoặc client phù hợp để kiểm tra TCP port.
- Dùng `curl`/`openssl s_client` để kiểm tra HTTP/TLS ở tầng ứng dụng.
- Dùng client UDP chuyên dụng hoặc `iperf3 -u` để gửi datagram đến đúng port.
- Capture ở hai đầu để xác định packet có đến đúng interface và process không.

Không dùng kết quả ping thay cho kiểm thử protocol.

## 10. Ngộ nhận: “Một lần `send()` tương ứng một packet trên dây”

**Thực tế:** socket API, TCP segmentation, buffering, Nagle, offload và NIC quyết định cách byte được đóng gói. Một lần `send()` có thể tạo nhiều TCP segment, nhiều lần `send()` có thể được gộp, và packet capture trên host có thể thấy packet trước/sau một số bước offload.

Với UDP, một lần gửi datagram tương ứng một datagram ở tầng UDP nếu thành công, nhưng IP fragmentation có thể tạo nhiều IP fragments trên đường truyền. Một datagram lớn hơn MTU hiệu dụng có thể bị phân mảnh hoặc bị drop theo chính sách mạng.

**Cách kiểm chứng:** ghi byte count từ ứng dụng và capture tại nhiều điểm. Với TCP, ghép theo sequence range và payload length thay vì số lần `send()`. Với UDP, đối chiếu UDP length, IP fragmentation và datagram ID ở tầng ứng dụng.

## 11. Ngộ nhận: “Packet không có trong pcap nghĩa là packet đã mất trên mạng”

**Thực tế:** packet có thể không xuất hiện trong capture vì:

- Capture filter quá hẹp hoặc sai hướng.
- Chọn nhầm interface hoặc capture point.
- Kernel/libpcap buffer bị tràn.
- NIC/driver offload làm hình dạng packet quan sát khác.
- Packet đi qua interface logic, bridge, bond hoặc tunnel khác.
- Capture bắt đầu sau khi packet đã đi qua.
- Routing bất đối xứng khiến chiều kia không qua điểm capture.

**Cách kiểm chứng:** kiểm tra thống kê packet dropped khi dừng tcpdump, capture cả hai đầu, xác nhận interface và filter, so sánh sequence/message ID và xem interface counters. Nếu cần biết packet thực sự có xuất hiện trên dây hay không, cân nhắc TAP hoặc SPAN ở vị trí phù hợp.

## 12. Ngộ nhận: “Checksum sai trong capture chứng minh packet hỏng”

**Thực tế:** checksum offload có thể khiến packet capture phía sender nhìn thấy checksum chưa được NIC tính xong. NIC có thể điền checksum sau điểm capture. Ở receiver, GRO/LRO có thể gộp nhiều segment trước khi một số công cụ quan sát.

**Cách kiểm chứng:** so sánh capture ở sender và receiver, kiểm tra trạng thái offload bằng `ethtool -k`, xem NIC counters và capture ở TAP/SPAN nếu cần. Chỉ tắt offload trong lab hoặc cửa sổ kiểm thử có kiểm soát vì việc này có thể thay đổi hiệu năng và CPU.

Không tắt offload trên production chỉ để làm capture “đẹp” nếu chưa đánh giá tác động.

## 13. Ngộ nhận: “RTT chia đôi là one-way latency”

**Thực tế:** RTT gồm chiều đi, xử lý ở đầu xa và chiều về. Đường đi có thể bất đối xứng; thời gian xử lý cũng có thể đáng kể. Vì vậy, `RTT / 2` chỉ là ước lượng thô trong một số giả định, không phải phép đo one-way delay.

**Cách kiểm chứng:** nếu cần one-way delay, đồng bộ clock hai host bằng NTP/PTP và ghi clock offset cùng sai số. Capture cùng packet tại hai đầu, ghép packet bằng sequence/message ID, rồi hiệu chỉnh chênh lệch clock. Nếu không thể đồng bộ đủ tốt, đo RTT tại cùng một host bằng monotonic clock và ghi rõ giới hạn.

## 14. Ngộ nhận: “TCP retransmission chứng minh network loss”

**Thực tế:** retransmission là dấu hiệu TCP chưa nhận ACK phù hợp trong điều kiện cần thiết; nguyên nhân có thể là packet data mất, ACK mất, reorder, congestion hoặc capture không quan sát đủ. Capture ở một đầu có thể không cho biết chính xác packet mất ở đâu.

**Cách kiểm chứng:** capture hai đầu, so sánh sequence range, ACK/SACK, duplicate ACK, RTO và interface counters. Xác nhận capture drops trước khi quy kết loss cho đường truyền.

Nếu sender retransmit nhưng receiver capture thấy segment gốc, có thể ACK bị mất hoặc capture timestamp/visibility gây nhầm lẫn. Kiểm tra cả chiều data lẫn chiều ACK.

## 15. Ngộ nhận: “UDP datagram lớn thì chỉ tốn thêm một ít overhead”

**Thực tế:** datagram lớn có thể vượt MTU và bị IP fragmentation. Nếu một fragment mất, toàn bộ datagram không thể được tái lắp đầy đủ. Một số firewall/NAT xử lý fragment khác nhau; một số đường đi drop fragment. Fragmentation còn làm tăng chi phí xử lý và giảm độ tin cậy.

**Cách kiểm chứng:** thử các kích thước payload tăng dần, capture IP fragmentation và quan sát ICMP Packet Too Big/Fragmentation Needed. Ghi MTU của từng interface và overhead tunnel. Giữ payload dưới giới hạn phù hợp với đường đi khi protocol cần hoạt động ổn định trên Internet.

Không lấy maximum UDP payload theo lý thuyết làm kích thước message mặc định.

## 16. Ngộ nhận: “TCP keepalive xác nhận ứng dụng peer còn khỏe”

**Thực tế:** TCP keepalive kiểm tra phản hồi ở tầng TCP. TCP stack của peer có thể ACK probe dù process ứng dụng đang treo hoặc không xử lý request. Timer mặc định cũng có thể dài hơn idle timeout của middlebox.

**Cách kiểm chứng:** so sánh TCP keepalive với application heartbeat có request/response. Ghi nhận probe/ACK ở capture, heartbeat result và health metric của process. Chọn interval thấp hơn idle timeout nhỏ nhất đã biết với safety margin, đồng thời tính packet rate và tải hệ thống.

## 17. Ngộ nhận: “UDP `connect()` tạo kết nối giống TCP”

**Thực tế:** với UDP, `connect()` trên datagram socket thường đặt peer mặc định cho thao tác gửi/nhận và có thể giới hạn datagram được nhận theo peer đó. Nó không gửi TCP SYN, không có three-way handshake và không xác nhận peer tồn tại.

**Cách kiểm chứng:** gọi `connect()` trên UDP socket đến một địa chỉ chưa có service, sau đó quan sát syscall và packet capture. Việc lời gọi thành công không chứng minh remote process đã nhận datagram. Gửi một datagram và cần response ở tầng ứng dụng nếu muốn kiểm tra peer.

## 18. Ngộ nhận: “TCP `TIME_WAIT` là socket bị kẹt hoặc lỗi”

**Thực tế:** TIME_WAIT là trạng thái TCP bình thường sau khi một endpoint chủ động đóng connection trong các điều kiện quy định. Nó giúp xử lý segment cũ còn trên mạng và bảo đảm ACK cuối có thể được gửi lại khi cần. Nhiều TIME_WAIT có thể xuất hiện ở hệ thống tạo và đóng nhiều connection ngắn hạn.

**Cách kiểm chứng:** quan sát phân bố TCP state bằng `ss -tan`, đo connection creation/close rate và xem endpoint nào thường chủ động đóng. Nếu số lượng gây áp lực tài nguyên, đánh giá connection reuse, pool và workload trước khi thay đổi kernel settings.

Không xóa TIME_WAIT hoặc giảm timer tùy tiện. Trước tiên xác định connection churn có phải nguyên nhân thực sự của cạn cổng ephemeral hoặc tài nguyên hay không.

## 19. Ngộ nhận: “Tăng socket buffer luôn làm TCP nhanh hơn”

**Thực tế:** buffer nhỏ có thể giới hạn throughput trên đường có BDP lớn, nhưng buffer quá lớn có thể tăng memory usage và queueing latency. Nếu ứng dụng đọc chậm, tăng receive buffer có thể chỉ trì hoãn lúc queue đầy.

**Cách kiểm chứng:** đo throughput, RTT, receive window, socket memory và application read rate trước/sau khi thay đổi buffer. Thay một phía một lần và giữ nguyên RTT, loss, bandwidth, concurrency. Dùng `ss -tinm` và host metrics để xác định buffer có thực sự là giới hạn.

## 20. Ngộ nhận: “Nhiều TCP connection luôn tăng throughput”

**Thực tế:** nhiều flow song song có thể đạt tổng throughput cao hơn một flow vì mỗi flow có congestion state riêng hoặc một flow đơn bị giới hạn bởi RTT/window. Nhưng nhiều flow cũng tăng CPU, memory, connection state và có thể làm traffic khác bị thiếu công bằng.

**Cách kiểm chứng:** dùng `iperf3` chạy `-P 1`, `-P 2`, `-P 4` trong cùng điều kiện. Ghi tổng throughput, throughput mỗi flow, retransmission, CPU, RTT và fairness. So sánh với workload ứng dụng thật trước khi tăng concurrency trong production.

## 21. Ngộ nhận: “Tắt Nagle luôn giảm latency”

**Thực tế:** Nagle algorithm có thể gom các write nhỏ để giảm số segment nhỏ. Tắt Nagle bằng `TCP_NODELAY` có thể giảm một số độ trễ khi ứng dụng gửi nhiều write nhỏ và cần gửi ngay, nhưng cũng có thể tăng packet rate và overhead. Delayed ACK ở peer và cách ứng dụng ghi dữ liệu cũng ảnh hưởng kết quả.

**Cách kiểm chứng:** tạo workload có các write nhỏ, so sánh bật/tắt `TCP_NODELAY`, ghi latency p50/p95/p99, packet count, throughput và CPU. Giữ nguyên server, RTT và message pattern. Không thay đổi chỉ dựa trên một packet capture hoặc một lần đo.

## 22. Ngộ nhận: “TCP handshake thành công chứng minh MTU đúng”

**Thực tế:** SYN/SYN-ACK thường nhỏ. Payload lớn có thể gặp vấn đề MTU/PMTUD dù handshake thành công. Nếu ICMP cần thiết bị chặn, Path MTU Discovery có thể thất bại và kết nối bị treo với một số kích thước dữ liệu.

**Cách kiểm chứng:** gửi payload tăng dần, kiểm tra MSS trong SYN, MTU interface/tunnel, retransmission và ICMP Packet Too Big/Fragmentation Needed. Capture ở hai phía của điểm nghi ngờ. Không kết luận MTU từ một ping nhỏ.

## 23. Ngộ nhận: “Một lần benchmark đủ để kết luận”

**Thực tế:** throughput và latency biến động theo CPU scheduling, background traffic, cache, warm-up, congestion, queue và virtual machine scheduling. Một lần chạy có thể là ngoại lệ.

**Cách kiểm chứng:**

1. Chạy baseline nhiều lần trong cùng điều kiện.
2. Ghi thời lượng, warm-up, payload, số flow và hướng truyền.
3. Lưu raw output và capture.
4. So sánh median, percentile và khoảng biến động.
5. Lặp lại sau mỗi thay đổi cấu hình.
6. Báo cáo các lần chạy lỗi thay vì loại bỏ chúng không có lý do.

## 24. Thiết kế lab để kiểm chứng các ngộ nhận

Một lab an toàn có thể dùng hai Linux network namespace nối bằng veth hoặc hai VM. Ví dụ topology:

~~~mermaid
flowchart LR
    C[Client namespace<br/>192.0.2.10] <-->|veth pair| S[Server namespace<br/>192.0.2.20]
    C --> PC[Capture sender]
    S --> PR[Capture receiver]
~~~

Các địa chỉ `192.0.2.0/24` dành cho tài liệu. Thay bằng dải riêng không xung đột trong lab thực tế. Xác nhận interface và namespace trước khi chạy lệnh thay đổi.

Chạy iperf3 server:

~~~bash
iperf3 -s -B 192.0.2.20 -p 5201
~~~

Chạy TCP baseline:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 20 -O 3 -i 1
~~~

Chạy UDP với bitrate mục tiêu:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -u -b 5M -l 1200 -t 20
~~~

Ví dụ áp dụng 20 ms delay egress ở client:

~~~bash
sudo tc qdisc replace dev veth-c root netem delay 20ms
~~~

Ví dụ loss 0,1%:

~~~bash
sudo tc qdisc replace dev veth-c root netem loss 0.1%
~~~

Xóa impairment sau test:

~~~bash
sudo tc qdisc del dev veth-c root
~~~

Các lệnh `tc` tác động traffic đi ra từ interface được chọn. Muốn mô phỏng cả hai chiều, cấu hình egress ở cả hai endpoint hoặc đặt impairment trên router namespace. Chỉ chạy trong lab cô lập; không gắn qdisc vào interface production.

## 25. Bảng thí nghiệm: nhận định, phép đo và kết luận hợp lệ

| Nhận định cần kiểm chứng | Phép thử | Chỉ số cần ghi | Kết luận có thể đưa ra |
|---|---|---|---|
| TCP write/read giữ message boundary | Gửi nhiều write, đọc với buffer nhỏ | Số byte mỗi read, framing result | TCP là byte stream; ứng dụng phải framing. |
| UDP luôn giao datagram | Gửi sequence tăng dần ở nhiều bitrate | Send/receive sequence, socket drops, pcap | Xác định loss trong điều kiện lab, không khái quát mọi mạng. |
| UDP nhanh hơn TCP | Cùng workload, đo cả hai transport | Latency percentile, goodput, CPU, loss | So sánh trong đúng workload và điều kiện đo. |
| TCP ACK nghĩa là request đã xử lý | So capture với read/handler log | ACK, bytes read, handler timing | Phân biệt transport receive với application processing. |
| TCP connect chứng minh service khỏe | Kiểm tra connect, TLS và request riêng | Thời gian từng giai đoạn, error | Xác định tầng nào thực sự hoạt động. |
| Packet vắng trong pcap đã mất trên mạng | Capture hai đầu, xem drop counters | Packet IDs, pcap drops, interface counters | Khoanh vùng điểm không quan sát được; cần thêm bằng chứng để xác định loss. |
| Tăng buffer luôn tăng throughput | Thay buffer từng bước | Throughput, RTT, rwnd, memory | Xác định buffer có phải giới hạn trong workload này. |
| Nhiều flow luôn tốt hơn | So sánh `iperf3 -P 1/2/4` | Tổng/per-flow rate, CPU, fairness | Đo tác động concurrency trong điều kiện cụ thể. |

## 26. Cách ghi kết quả thí nghiệm

Mỗi run nên lưu các trường sau:

~~~text
Experiment ID:
Hypothesis:
Expected observation:
Falsification condition:
Date/time UTC:
Topology and endpoints:
OS/kernel/tool versions:
TCP congestion control:
RTT / jitter / loss / bandwidth cap:
Payload size / message pattern:
Flow count / concurrency:
Warm-up / duration / repetitions:
Latency p50 / p95 / p99:
Throughput / goodput:
Retransmissions / sequence gaps:
CPU / socket queues / interface drops:
Capture files and capture-drop counters:
Observed result:
Limitations and alternative explanations:
Conclusion and confidence:
~~~

Không điền số liệu giả định như thể đã đo. Nếu dùng output của iperf3, giữ file gốc và ghi rõ phiên bản, command line và endpoint. Nếu dùng pcap, ghi interface, filter, timestamp type và vị trí capture.

## 27. Tránh các lỗi phương pháp khi thử nghiệm

- **Thay nhiều biến cùng lúc:** không thể biết biến nào làm kết quả đổi. Thay một yếu tố chính mỗi lần.
- **Không có baseline:** không biết kết quả sau thay đổi có khác trạng thái bình thường không.
- **Chỉ chạy một lần:** dễ bị ảnh hưởng bởi nhiễu ngẫu nhiên. Lặp lại và báo cáo độ phân tán.
- **Dùng workload không tương đương:** so sánh payload, duration hoặc concurrency khác nhau dẫn đến kết luận sai.
- **Chỉ xem một đầu:** khó phân biệt packet loss trên đường đi với capture/process drop ở endpoint kia.
- **Không kiểm tra capture drops:** có thể nhầm mất packet do công cụ với mất packet mạng.
- **Không dọn qdisc:** impairment cũ làm sai baseline kế tiếp.
- **Không đồng bộ clock:** timestamp hai host có thể đảo thứ tự hoặc làm sai one-way delay.
- **Bỏ qua CPU và ứng dụng:** throughput thấp không nhất thiết do transport hoặc link.
- **Khái quát quá mức:** kết quả một lab chỉ đúng trong điều kiện đã mô tả.

## 28. Những ngộ nhận thường gặp — tóm tắt

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Một `write()` tương ứng một `read()` | TCP là byte stream; phải dùng framing. |
| UDP datagram chắc chắn đến | UDP không có delivery guarantee mặc định. |
| TCP ACK xác nhận nghiệp vụ | ACK chỉ xác nhận byte ở transport. |
| UDP luôn nhanh hơn TCP | Hiệu năng phụ thuộc workload và điều kiện mạng. |
| UDP không cần congestion control | Ứng dụng UDP phải điều tiết và phản ứng với congestion. |
| TCP ESTABLISHED nghĩa là app khỏe | TLS/application handshake và process có thể chưa sẵn sàng. |
| Ping thành công nghĩa là port mở | ICMP và TCP/UDP service là các phép kiểm tra khác nhau. |
| Một `send()` là một packet | Buffering, segmentation và offload làm thay đổi cách đóng gói. |
| Packet không có trong pcap là network loss | Capture filter/drop/interface có thể làm thiếu packet. |
| RTT/2 là one-way delay | Cần clock sync và xét path asymmetry. |
| Retransmission chứng minh data packet mất | ACK loss, reorder và capture visibility cũng cần xem xét. |
| UDP payload càng lớn càng hiệu quả | Fragmentation và MTU có thể làm độ tin cậy giảm. |
| TCP keepalive kiểm tra app health | Nó kiểm tra phản hồi ở tầng TCP. |
| UDP `connect()` tạo handshake | Nó đặt peer mặc định ở socket API, không có TCP handshake. |
| TIME_WAIT là lỗi | Đây là trạng thái TCP bình thường sau close. |
| Tăng buffer luôn tốt | Buffer quá lớn tăng memory và queueing latency. |
| Nhiều flow luôn nhanh hơn | Có thể tăng throughput nhưng tăng resource use và giảm fairness. |
| Tắt Nagle luôn tốt | Phải đo latency, packet rate và throughput của workload. |
| Handshake chứng minh MTU đúng | Payload lớn vẫn có thể gặp PMTUD black hole. |
| Một benchmark đủ kết luận | Cần lặp lại và giữ điều kiện so sánh. |

## Ghi nhớ

Đừng biến đặc tính của TCP hoặc UDP thành khẩu quyết áp dụng cho mọi hệ thống. TCP cung cấp byte stream tin cậy và có thứ tự, nhưng không xác nhận nghiệp vụ; UDP giữ ranh giới datagram nhưng không bảo đảm delivery và vẫn cần congestion control ở protocol phía trên. Socket API, framing, buffering, offload, NAT và ứng dụng đều ảnh hưởng điều quan sát được. Mỗi nhận định cần được chuyển thành giả thuyết có dự đoán và điều kiện bác bỏ. Thiết lập baseline, thay đổi một biến, đo ở cả hai đầu, kiểm tra capture drops và lặp lại. Báo cáo kết quả trong phạm vi workload, topology và công cụ đã dùng; phân biệt điều đã quan sát với nguyên nhân mới chỉ được suy đoán.
