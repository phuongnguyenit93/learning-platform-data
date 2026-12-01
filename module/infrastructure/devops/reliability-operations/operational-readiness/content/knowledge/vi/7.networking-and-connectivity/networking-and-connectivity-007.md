# Đánh giá ảnh hưởng của độ trễ, mất gói và phân vùng mạng

Một dịch vụ có thể có đủ replica, database dự phòng và dashboard nhưng vẫn không đáp ứng được SLO khi đường truyền gặp vấn đề. Độ trễ tăng làm request chờ lâu; mất gói khiến dữ liệu phải truyền lại hoặc bị mất; phân vùng mạng làm các thành phần không thể trao đổi với nhau dù từng thành phần vẫn đang chạy. Những hiện tượng này có thể gây timeout, retry dây chuyền, cạn connection pool, backlog, sai lệch trạng thái hoặc mất quorum.

Đánh giá readiness vì vậy cần xem mạng như một phần của đường đi nghiệp vụ. Nhóm phải xác định luồng kết nối quan trọng, đo chất lượng mạng ở đúng vị trí, hiểu cách ứng dụng phản ứng khi mạng suy giảm và thử các tình huống lỗi có kiểm soát. Kết luận cần dựa trên ảnh hưởng đến SLI/SLO, tính đúng đắn của dữ liệu và khả năng phục hồi.

## 1. Phân biệt ba hiện tượng mạng

### Độ trễ (latency)

Độ trễ là thời gian cần để dữ liệu hoặc một thao tác đi từ điểm gửi đến điểm nhận hay hoàn thành một vòng trao đổi. Với request-response, nhóm thường quan tâm đến thời gian khứ hồi (round-trip time, RTT) và thời gian hoàn thành đầu cuối.

Độ trễ có thể đến từ nhiều nguồn:

- **Propagation delay:** thời gian tín hiệu di chuyển qua khoảng cách vật lý.
- **Transmission/serialization delay:** thời gian đưa số byte lên đường truyền, phụ thuộc kích thước gói và tốc độ liên kết.
- **Queueing delay:** thời gian chờ trong hàng đợi thiết bị mạng, proxy, load balancer hoặc hệ thống trung gian.
- **Processing delay:** thời gian router, firewall, proxy hoặc endpoint xử lý gói và request.
- **Application delay:** thời gian ứng dụng, database hoặc phụ thuộc xử lý trước khi phản hồi.

Latency không chỉ là một giá trị trung bình. p50 cho biết mức điển hình, còn p95 và p99 giúp nhận ra tail latency ảnh hưởng đến một phần người dùng. Một số ít request rất chậm có thể làm timeout ở caller, giữ thread và connection lâu hơn, khiến tải chờ tăng dù latency trung bình vẫn thấp.

### Mất gói (packet loss)

Packet loss xảy ra khi gói tin không đến được đích hoặc bị loại bỏ trên đường truyền. Nguyên nhân có thể là nghẽn hàng đợi, lỗi cáp hoặc thiết bị, tín hiệu không ổn định, cấu hình MTU không phù hợp, lỗi Wi-Fi, firewall hoặc bộ đếm giới hạn tài nguyên.

Tác động phụ thuộc giao thức:

- Với **TCP**, mất gói có thể dẫn đến retransmission, giảm cửa sổ congestion và tăng thời gian hoàn thành. Một gói bị mất có thể làm các byte phía sau phải chờ được xác nhận theo cơ chế của TCP, tạo hiện tượng head-of-line blocking trong một luồng.
- Với **UDP**, giao thức không tự đảm bảo truyền lại. Ứng dụng có thể mất datagram, tự triển khai cơ chế phục hồi hoặc chấp nhận dữ liệu thiếu tùy chức năng.
- Với **HTTP/3 trên QUIC**, luồng được tách ở tầng transport nên mất dữ liệu của một stream không nhất thiết chặn mọi stream khác như TCP chung; tuy vậy loss vẫn làm giảm hiệu năng và tăng thời gian hoàn tất của dữ liệu bị ảnh hưởng.

Mất gói thấp nhưng kéo dài có thể làm throughput giảm đáng kể, đặc biệt trên kết nối có RTT cao. Tỷ lệ loss cần được xem cùng RTT, retransmission, congestion window, throughput và vị trí đo; một con số loss tổng hợp không đủ để xác định nguyên nhân.

### Phân vùng mạng (network partition)

Network partition là tình trạng một nhóm thành phần không thể trao đổi thông tin với nhóm khác qua một phần hoặc toàn bộ đường mạng. Các node vẫn có thể hoạt động cục bộ, nhưng mỗi nhóm có thể không nhìn thấy trạng thái mới của nhóm còn lại.

Phân vùng có thể:

- **Toàn phần hoặc một chiều:** hai phía không liên lạc được, hoặc chỉ một chiều bị chặn.
- **Đối xứng hoặc bất đối xứng:** một nhóm bị cô lập hoàn toàn, hoặc một số đường đi vẫn hoạt động trong khi đường khác lỗi.
- **Ngắn hạn hoặc kéo dài:** kết nối gián đoạn vài giây, chập chờn hoặc mất trong thời gian dài.
- **Theo phạm vi:** giữa node và node, zone và zone, region và region, ứng dụng và database, hoặc giữa workload với dịch vụ nền tảng.

Phân vùng khác với việc một node tắt. Hai phía có thể vẫn nhận request, ghi dữ liệu cục bộ hoặc phát sinh tác vụ, làm tăng nguy cơ split-brain, ghi xung đột hoặc trạng thái không nhất quán nếu ứng dụng không có cơ chế điều phối phù hợp.

## 2. Vì sao phải đánh giá theo luồng nghiệp vụ?

Một kiểm tra ping thành công chỉ chứng minh ICMP đi được giữa hai điểm tại thời điểm kiểm tra. Nó không chứng minh request qua DNS, TLS, load balancer, firewall, service mesh, database và ứng dụng sẽ hoàn thành trong SLO.

Hãy lập bản đồ các luồng quan trọng, ví dụ:

- Người dùng → DNS → CDN/WAF → load balancer → API.
- API → identity provider hoặc dịch vụ xác thực.
- API → database hoặc cache.
- Producer → message broker → consumer → dịch vụ downstream.
- Workload → secret manager/KMS, logging, metrics và alerting.
- Region chính → region dự phòng qua replication và traffic management.

Với mỗi luồng, ghi nhận nguồn và đích, giao thức, port, hướng kết nối, DNS name, vùng, tuyến mạng, thành phần trung gian, timeout, tần suất, kích thước payload và mức độ quan trọng. Đừng bỏ qua kết nối quản trị và vận hành: khi mạng lỗi, nhóm vẫn cần truy cập console, telemetry, secret và công cụ khôi phục.

### Phân biệt network latency và application latency

Thời gian hoàn thành request có thể gồm DNS lookup, thiết lập TCP, TLS handshake, truyền dữ liệu, xử lý tại các tầng và chờ phụ thuộc. Kết nối đã được tái sử dụng có thể không cần handshake ở mỗi request. Vì vậy, cần đo từng pha khi điều tra:

- DNS resolution và thời gian kết nối TCP.
- TLS handshake, certificate validation và thời gian thiết lập session.
- RTT và thời gian truyền dữ liệu giữa các hop.
- Queueing tại proxy, load balancer, service mesh và network interface.
- Thời gian xử lý ở ứng dụng, database và downstream.

Distributed tracing giúp nối các span của một request; network telemetry và packet capture giúp xác định phần thời gian ở tầng truyền tải. Cần đồng bộ thời gian giữa các máy và hiểu sai số clock trước khi so sánh timestamp từ nhiều host.

## 3. Độ trễ ảnh hưởng đến dịch vụ như thế nào?

### Tăng thời gian phản hồi đầu cuối

Nếu một request gọi tuần tự nhiều dịch vụ, thời gian chờ ở các phụ thuộc có thể cộng dồn. Một API gọi lần lượt identity, inventory, pricing và database có thể vượt deadline dù từng phụ thuộc chỉ chậm thêm một lượng nhỏ. Nếu các lời gọi độc lập chạy song song, thời gian chờ có thể gần với nhánh chậm nhất, nhưng tài nguyên và xử lý lỗi trở nên phức tạp hơn.

Đối với request có nhiều bước đồng bộ, cần xác định critical path và ngân sách latency cho từng bước. Không chia timeout bằng nhau một cách máy móc; bước quan trọng hoặc có phân bố latency khác nhau cần ngân sách phù hợp.

### Tăng số request đang chờ và tiêu thụ tài nguyên

Theo định luật Little, trong trạng thái ổn định, số công việc đang ở trong hệ thống xấp xỉ tốc độ đến nhân với thời gian lưu lại:

\[
L = \lambda \times W
\]

Trong đó \(L\) là số request đang xử lý hoặc chờ, \(\lambda\) là tốc độ request đến và \(W\) là thời gian trung bình một request ở trong hệ thống. Nếu traffic giữ nguyên nhưng latency tăng gấp đôi, số request đồng thời có thể tăng tương ứng. Thread, connection, memory và queue có thể bị chiếm lâu hơn, dẫn đến saturation và tạo thêm latency.

### Gây timeout và retry dây chuyền

Khi latency vượt timeout, caller có thể coi request thất bại dù server vẫn đang xử lý. Nếu caller gửi lại thao tác, server có thể tiếp tục thực hiện cả request cũ lẫn request mới. Tải tăng thêm làm downstream chậm hơn, khiến nhiều caller timeout và retry tiếp. Đây là một dạng retry storm hoặc cascading failure.

### Ảnh hưởng đồng bộ dữ liệu và replication

Độ trễ liên vùng có thể làm replication lag tăng, khiến replica đọc dữ liệu cũ hơn hoặc làm thao tác ghi đồng bộ mất nhiều thời gian. Nếu hệ thống cần quorum qua nhiều zone/region, RTT cao có thể tăng thời gian commit và ảnh hưởng availability khi một đường truyền chậm.

Nhóm cần xác định yêu cầu consistency, read-after-write, freshness và cách ứng dụng xử lý dữ liệu stale. Không nên chuyển đọc sang replica bất đồng bộ mà không đánh giá khả năng người dùng nhìn thấy trạng thái cũ.

## 4. Mất gói ảnh hưởng đến dịch vụ như thế nào?

### TCP retransmission và congestion control

TCP sử dụng xác nhận và truyền lại để bảo đảm luồng byte được giao theo thứ tự. Khi mất gói, sender có thể phải truyền lại sau khi nhận duplicate ACK hoặc hết retransmission timeout. TCP cũng điều chỉnh tốc độ gửi để phản ứng với dấu hiệu nghẽn. Vì vậy, loss có thể làm giảm throughput ngay cả khi băng thông danh nghĩa của liên kết còn cao.

Trên đường truyền có RTT lớn, thời gian phát hiện và phục hồi mất gói thường kéo dài hơn. Một luồng TCP có thể giảm tốc độ mạnh sau loss; ứng dụng thấy request chậm, kết nối tồn tại lâu và số request đang chờ tăng. Nếu nhiều kết nối đồng thời gặp loss, ảnh hưởng có thể lan đến pool và worker.

### UDP và giao thức ở tầng ứng dụng

Với UDP, packet loss có thể làm mất một datagram mà không có retransmission ở transport. RTP, DNS, telemetry, game hoặc giao thức ứng dụng riêng có thể có cách xử lý khác nhau. Nếu ứng dụng tự retry mọi datagram bị mất, cần giới hạn tốc độ và tránh tạo bão lưu lượng.

### MTU, fragmentation và black hole

MTU không nhất quán trên đường đi có thể làm gói lớn bị phân mảnh hoặc bị loại bỏ. Với một số đường TCP, Path MTU Discovery cần ICMP phản hồi để điều chỉnh kích thước segment; nếu ICMP cần thiết bị chặn, kết nối có thể rơi vào tình trạng PMTU black hole: gói nhỏ đi được nhưng gói lớn bị treo hoặc mất.

Kiểm tra MTU, MSS clamping, tunnel/VPN overhead, ICMP policy và kích thước payload. Không nên giải quyết mọi vấn đề bằng cách giảm MTU toàn hệ thống mà chưa xác định đường truyền và tác động hiệu năng.

### Mất gói ở một chiều hoặc theo luồng

Một phép đo loss trung bình có thể che giấu loss chỉ xảy ra trên một hướng, một subnet, một node hoặc một nhóm packet có kích thước nhất định. Khi điều tra, cần so sánh hai đầu, từng hop nếu có thể, các giao thức và thời điểm lỗi. Packet capture phải được thực hiện có kiểm soát vì capture ở một điểm không nhất thiết cho thấy gói đã đến hoặc rời khỏi toàn bộ đường đi.

## 5. Phân vùng mạng ảnh hưởng đến tính đúng đắn và availability

Phân vùng mạng tạo ra bài toán khó: các node không biết trạng thái mới nhất của nhau. Một hệ thống cần vừa tiếp tục xử lý vừa bảo đảm không có hai phía cùng ghi dữ liệu xung đột phải có cơ chế điều phối và ranh giới quyền ghi rõ ràng.

### Quorum và majority

Trong hệ thống dựa trên majority quorum, một cụm có N voting member thường cần ít nhất \(\lfloor N/2 \rfloor + 1\) thành viên để duy trì quorum. Khi mạng bị chia thành hai nhóm, chỉ nhóm có majority mới có thể tiếp tục các thao tác cần quorum; nhóm thiểu số phải dừng hoặc chuyển sang chế độ hạn chế theo thiết kế.

Ví dụ, cụm ba voting member được phân bố qua ba failure domain. Nếu một node bị cô lập, hai node còn lại có thể giữ majority. Tuy nhiên, điều này phụ thuộc vào topology, cơ chế bầu leader, kết nối thực tế và cấu hình sản phẩm. Không phải mọi database hay broker đều dùng cùng một mô hình quorum.

### Split-brain và xung đột ghi

Split-brain xảy ra khi hai phía của hệ thống cùng tin rằng mình có quyền làm primary hoặc leader. Nếu cả hai cùng nhận ghi, dữ liệu có thể phân nhánh và cần giải quyết xung đột. Các cơ chế thường dùng để hạn chế gồm:

- Majority quorum hoặc consensus protocol để chỉ một phía có quyền commit.
- Lease có thời hạn và kiểm tra thời gian hợp lệ; cần xử lý clock skew và gia hạn thất bại.
- Fencing token hoặc epoch tăng dần để storage/resource từ chối thao tác từ leader cũ.
- Single-writer ownership hoặc cơ chế khóa có thẩm quyền.
- Quy trình failover và failback có bước xác minh trạng thái, tránh mở hai phía cùng ghi.

Chỉ dựa vào timeout để tuyên bố node cũ đã chết là chưa đủ. Mạng chậm hoặc mất gói có thể khiến node khỏe bị hiểu nhầm là không hoạt động. Fencing giúp bảo vệ tài nguyên trước writer cũ sau khi quyền đã chuyển.

### Chọn hành vi fail-open hay fail-closed

Khi không liên lạc được với một phụ thuộc, dịch vụ cần quyết định có tiếp tục chức năng hay từ chối thao tác. Quyết định phụ thuộc vào tính chất nghiệp vụ:

- Nếu không thể xác minh quyền truy cập, dịch vụ thường phải từ chối hoặc giới hạn thao tác để bảo vệ dữ liệu.
- Nếu không thể kiểm tra tồn kho, hệ thống có thể từ chối đặt hàng hoặc chấp nhận đơn ở trạng thái chờ xác nhận theo quy tắc nghiệp vụ đã định.
- Nếu dịch vụ gợi ý sản phẩm không khả dụng, trang bán hàng có thể bỏ phần gợi ý và vẫn cho phép chức năng chính.
- Nếu hệ thống thanh toán không rõ giao dịch đã thành công hay chưa, cần truy vấn trạng thái hoặc đối soát trước khi gửi lại thao tác có thể tạo giao dịch trùng.

Không có một lựa chọn fail-open/fail-closed phù hợp cho mọi dịch vụ. Phải xét bảo mật, tính toàn vẹn, trải nghiệm người dùng và hậu quả của trạng thái không chắc chắn.

## 6. Timeout, deadline và retry cần được thiết kế theo đường đi

Timeout quá dài giữ tài nguyên và làm lỗi được phát hiện muộn. Timeout quá ngắn tạo false timeout khi hệ thống chỉ chậm tạm thời. Nhóm cần đặt timeout theo phân bố latency, yêu cầu người dùng và deadline đầu cuối.

### Deadline và ngân sách timeout

Một request nên có deadline tổng thể. Các lời gọi con phải sử dụng phần thời gian còn lại thay vì mỗi tầng bắt đầu một timeout đầy đủ mới. Ví dụ, nếu API có deadline 2 giây và đã dùng 700 ms cho xác thực cùng xử lý ban đầu, các lời gọi phụ thuộc còn khoảng 1,3 giây, cần chừa thời gian serialize, trả response và xử lý dự phòng.

Timeout cần áp dụng cho connect, TLS handshake, đọc/ghi, pool acquisition và thao tác downstream theo đúng thư viện. Chỉ cấu hình read timeout mà không giới hạn thời gian chờ lấy connection có thể vẫn khiến request treo trong pool.

### Retry có kiểm soát

Retry chỉ nên dùng cho lỗi tạm thời và thao tác có thể thực hiện lại an toàn. Các nguyên tắc:

- Giới hạn số lần thử và tổng thời gian retry trong deadline.
- Dùng exponential backoff và jitter để tránh nhiều client retry đồng thời.
- Chỉ retry lỗi phù hợp; không retry lỗi validation, authorization hoặc lỗi nghiệp vụ không thể tự hết.
- Với thao tác ghi, dùng idempotency key, transaction hoặc cơ chế kiểm tra trạng thái trước khi gửi lại.
- Tính cả retry ở SDK, service mesh, proxy, gateway và ứng dụng để tránh nhân số lần gọi ngoài dự kiến.
- Có giới hạn retry budget hoặc retry rate khi downstream suy giảm.

Ví dụ, nếu mỗi tầng trong chuỗi ba tầng đều tự retry tối đa ba lần, một request có thể tạo nhiều lần gọi đến tầng cuối. Cần thiết kế retry ở một lớp có đủ ngữ cảnh và phối hợp với các lớp còn lại.

### Circuit breaker, bulkhead và backpressure

- **Circuit breaker:** tạm ngừng gọi phụ thuộc khi lỗi hoặc timeout vượt ngưỡng, sau đó thử lại có kiểm soát.
- **Bulkhead:** tách pool kết nối, thread, worker hoặc quota để lỗi một phụ thuộc không chiếm toàn bộ tài nguyên.
- **Backpressure:** giảm tốc độ nhận thêm công việc khi downstream không xử lý kịp.
- **Rate limit:** giới hạn tốc độ request theo client, tenant hoặc chức năng để bảo vệ tài nguyên.
- **Queue có giới hạn:** hấp thụ burst trong khoảng thời gian cho phép; cần theo dõi tuổi message và thời gian drain, không để backlog tăng vô hạn.

Các cơ chế cần được quan sát và thử. Circuit breaker mở quá lâu có thể giữ chức năng không khả dụng sau khi mạng đã phục hồi; backpressure không rõ ràng có thể khiến producer tiếp tục retry và tạo tải thêm.

## 7. Connection management và các giới hạn mạng

Suy giảm mạng có thể làm connection tồn tại lâu, half-open hoặc tích tụ trong pool. Một số giới hạn không hiển thị trực tiếp trên dashboard CPU/memory của ứng dụng.

Kiểm tra:

- **Connection pool:** max/min connections, acquisition timeout, idle timeout, validation và cách loại connection hỏng.
- **Ephemeral port:** cạn port phía client khi tạo quá nhiều kết nối ngắn đến cùng đích hoặc NAT.
- **Conntrack table:** giới hạn theo dõi connection của kernel/firewall; đầy bảng có thể làm gói mới bị loại.
- **NAT gateway:** số lượng kết nối, port allocation, quota và đường egress dự phòng.
- **Load balancer:** connection limit, idle timeout, health check, keepalive và phân bố backend.
- **DNS:** cache, TTL, negative caching, resolver capacity và cách ứng dụng xử lý địa chỉ cũ.
- **TLS:** handshake rate, certificate expiry, OCSP/CRL dependency và rotation.
- **MTU/MSS:** kích thước packet trên các đường VPN, overlay network, service mesh và tunnel.

Giữ connection lâu có thể giảm chi phí handshake nhưng cũng làm lỗi mạng kéo dài qua connection cũ. Cần kiểm tra keepalive, idle timeout và cơ chế tái kết nối để tránh đồng loạt reconnect sau khi một đường mạng phục hồi.

## 8. Đo lường và giám sát chất lượng mạng

Một bộ quan sát phù hợp cần kết hợp chỉ số ở hạ tầng mạng, transport và ứng dụng. Không nên dùng ping làm SLI duy nhất.

### Chỉ số cần theo dõi

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Latency | RTT, p50/p95/p99, connect time, TLS handshake time | Phát hiện đường truyền hoặc thiết lập kết nối chậm |
| Loss/retransmission | Packet loss, TCP retransmits, duplicate ACK, RTO | Phát hiện mất gói và phục hồi truyền tải |
| Jitter | Biến động độ trễ giữa các mẫu | Quan trọng với media, streaming và giao thức nhạy thời gian |
| Throughput | Bytes/packets per second, goodput, interface utilization | Đánh giá năng lực và nghẽn liên kết |
| Queue/congestion | Queue depth, drops, buffer utilization, ECN marks | Phát hiện nghẽn tại thiết bị hoặc interface |
| Connection | Active/idle connections, resets, SYN failures, conntrack/NAT usage | Phát hiện cạn tài nguyên hoặc lỗi thiết lập kết nối |
| DNS/TLS | Resolution latency, SERVFAIL, timeout, handshake errors, certificate expiry | Phát hiện phụ thuộc nền tảng và xác thực kết nối |
| Application | Request latency, error rate, timeout, retry, saturation, queue age | Đo tác động thực tế đến người dùng và workload |

### Đặt điểm đo phù hợp

Đo ở nhiều vị trí để khoanh vùng: client hoặc edge, ingress/load balancer, node ứng dụng, subnet, gateway và endpoint phụ thuộc. So sánh cùng thời điểm và cùng luồng. Nếu chỉ đo từ một máy monitoring, kết quả có thể không phản ánh tuyến mạng mà workload thực sự sử dụng.

Synthetic probe giúp kiểm tra định kỳ một hành trình đại diện. Distributed tracing nối các lời gọi giữa dịch vụ. Flow log và network telemetry cho biết nguồn/đích, volume và drop. Packet capture hỗ trợ phân tích sâu nhưng cần giới hạn phạm vi, thời gian và dữ liệu nhạy cảm.

### Phân biệt lỗi mạng với lỗi ứng dụng

Một request timeout không tự chứng minh mạng có vấn đề. Có thể ứng dụng xử lý chậm, database lock, connection pool cạn hoặc queue đầy. Hãy đối chiếu trace, socket metrics, retransmission, interface drops, server processing time và log của hai đầu. Ghi rõ điểm đo và đồng bộ thời gian để tránh kết luận sai.

## 9. Thử nghiệm latency, packet loss và network partition

Fault injection giúp xác nhận ứng dụng phản ứng đúng với điều kiện mạng không lý tưởng. Thử nghiệm phải có phạm vi, môi trường, giới hạn, giám sát và tiêu chí dừng. Không gây lỗi diện rộng trên production khi chưa có quy trình phê duyệt và biện pháp bảo vệ phù hợp.

### Thử latency và jitter

- Thêm độ trễ cố định và độ trễ biến thiên trên một luồng hoặc một nhóm workload.
- Thử RTT trong cùng zone, liên zone và liên region theo topology thực tế.
- Quan sát p95/p99, timeout, số request đang chờ, connection pool và queue age.
- Xác minh deadline được truyền qua các tầng và caller kết thúc đúng hạn.

### Thử packet loss

- Tạo loss có tỷ lệ giới hạn trên một interface hoặc luồng test.
- Thử loss một chiều nếu công cụ và môi trường hỗ trợ.
- Kiểm tra TCP retransmission, throughput, reset và thời gian phục hồi.
- Với UDP, xác minh ứng dụng xử lý datagram thiếu, sequence gap và jitter.
- Thử payload lớn và đường tunnel để phát hiện MTU/PMTU issue.

### Thử network partition

- Cô lập một node khỏi một node hoặc dịch vụ cụ thể.
- Chặn một chiều hoặc một nhóm port để kiểm tra hành vi bất đối xứng.
- Mô phỏng mất kết nối giữa các AZ hoặc giữa primary và replica trong môi trường kiểm thử.
- Kiểm tra quorum, leader election, fencing, lease, read/write behavior và cảnh báo.
- Khôi phục kết nối và xác minh hệ thống hội tụ, đồng bộ dữ liệu và loại bỏ trạng thái split-brain.

### Đánh giá kết quả

Mỗi thử nghiệm cần ghi:

- Giả thuyết, mục tiêu và failure mode được kiểm tra.
- Workload, endpoint, giao thức, topology và phạm vi tác động.
- Độ trễ/loss/partition được đưa vào, thời lượng và công cụ thực hiện.
- SLI/SLO trước, trong và sau thử nghiệm.
- Retry, timeout, connection, queue, quorum và dữ liệu bị ảnh hưởng.
- Thời gian phát hiện, thời gian phục hồi và hành động thủ công.
- Giới hạn, phát hiện, owner và bằng chứng cần có để đóng.

## 10. Ví dụ: mạng liên vùng chậm và mất gói

Một API đơn hàng chạy ở Region A và gọi dịch vụ inventory ở cùng region, đồng thời phát event sang hệ thống phân tích ở Region B. Bình thường, p95 request là 180 ms. Trong một giai đoạn, đường truyền liên vùng có RTT tăng và packet loss xuất hiện.

Nhóm quan sát thấy:

- Request API chậm hơn vì một số luồng đồng bộ chờ inventory qua tuyến bị ảnh hưởng.
- TCP retransmission tăng, throughput hiệu dụng giảm và p99 tăng mạnh hơn p50.
- Producer gửi event thành công vào broker nhưng consumer ở Region B xử lý chậm, khiến consumer lag và freshness SLI suy giảm.
- Một số caller timeout rồi retry, làm tăng request đến inventory trong khi phụ thuộc đang chậm.

Nhóm kiểm tra trace, RTT, retransmission, queue age và route metrics để xác định phần latency tăng nằm trên tuyến liên vùng. Họ giới hạn retry, truyền deadline, bổ sung backoff/jitter, bảo vệ inventory bằng bulkhead và đặt alert theo p99 cùng retry rate. Với event analytics, nhóm xác nhận queue có retention đủ và đặt cảnh báo freshness/lag.

Sau khi tuyến mạng phục hồi, nhóm theo dõi drain time, duplicate handling và tính nhất quán của event. Kết quả thử nghiệm và thay đổi được đưa vào ORR cùng giới hạn còn lại. Nếu giao dịch cốt lõi vẫn phụ thuộc đồng bộ vào một tuyến liên vùng không có phương án phù hợp, đó là rủi ro kiến trúc cần giải quyết trước khi kết luận readiness.

## 11. Ví dụ: phân vùng giữa hai node của cụm dữ liệu

Một cụm dữ liệu có ba voting member phân bố qua ba failure domain. Khi một node mất kết nối với hai node còn lại, nhóm majority tiếp tục hoạt động theo giao thức của hệ thống; node bị cô lập không được phép tiếp tục commit như leader cũ. Khi kết nối phục hồi, node cần đồng bộ lại theo cơ chế được hỗ trợ.

Trong ORR, nhóm không chỉ trình bày sơ đồ ba node. Họ cung cấp kết quả thử partition, log election, bằng chứng fencing hoặc cơ chế bảo vệ writer, hành vi read/write ở nhóm thiểu số, thời gian phục hồi và kiểm tra dữ liệu sau hội tụ. Nếu cả hai phía vẫn có thể nhận ghi hoặc runbook yêu cầu người trực tự chọn primary mà không có quy trình xác minh, nguy cơ split-brain chưa được kiểm soát.

## 12. Đưa chất lượng mạng vào SLI/SLO và cảnh báo

Không phải lúc nào cũng cần đặt SLO riêng cho packet loss hoặc RTT. Với dịch vụ hướng người dùng, SLI đầu cuối như latency và tỷ lệ request thành công thường phản ánh tác động trực tiếp hơn. Chỉ số mạng là tín hiệu chẩn đoán và cảnh báo sớm.

Một thiết kế có thể gồm:

- **SLI đầu cuối:** tỷ lệ request hợp lệ thành công, p95/p99 latency, tỷ lệ giao dịch hoàn tất.
- **SLI phụ thuộc:** latency và error rate của API quan trọng, replication lag, queue freshness.
- **Network indicators:** RTT, packet loss, retransmission, interface drops, connection resets và DNS latency.
- **Alert:** cảnh báo theo triệu chứng người dùng hoặc SLO; dùng chỉ số mạng để phân loại nguyên nhân và định tuyến đến nhóm phù hợp.

Alert chỉ dựa trên một ngưỡng ping hoặc loss có thể tạo nhiễu nếu không ảnh hưởng dịch vụ. Ngược lại, chỉ theo dõi SLI đầu cuối có thể phát hiện muộn khi phụ thuộc đã suy giảm. Nên kết hợp cảnh báo triệu chứng và tín hiệu nguyên nhân, có cửa sổ đánh giá và ngưỡng phù hợp với baseline.

## 13. Những nhầm lẫn thường gặp

- **Ping thành công nghĩa là ứng dụng khỏe:** ping không kiểm tra DNS, TLS, port, xác thực, database hoặc giao dịch nghiệp vụ.
- **Latency trung bình thấp nghĩa là không có vấn đề:** p95/p99 có thể rất cao và ảnh hưởng một nhóm người dùng.
- **Packet loss nhỏ không đáng kể:** loss có thể làm TCP giảm throughput và kéo dài thời gian hoàn thành, nhất là trên RTT cao.
- **TCP sẽ tự xử lý mọi lỗi mạng:** retransmission không loại bỏ timeout, tail latency, connection exhaustion hoặc tác động lên ứng dụng.
- **UDP không thể phục hồi:** ứng dụng có thể tự thiết kế sequence, FEC hoặc retry, nhưng cần kiểm soát tải và ngữ nghĩa dữ liệu.
- **Node không phản hồi tức là node đã chết:** có thể chỉ là partition hoặc đường truyền chậm; hành động failover phải bảo vệ khỏi split-brain.
- **Timeout càng dài càng an toàn:** timeout dài giữ tài nguyên và có thể làm sự cố lan rộng.
- **Retry luôn tăng độ tin cậy:** retry không giới hạn có thể tạo retry storm và thao tác trùng.
- **Mất kết nối phục hồi là hệ thống tự ổn định:** cần xác minh quorum, dữ liệu, queue, leader và trạng thái sau hội tụ.
- **Có hai tuyến mạng là đã dự phòng:** hai tuyến có thể chia sẻ thiết bị, nhà cung cấp, conduit, DNS hoặc cấu hình chung.

## 14. Bằng chứng cần có trong Operational Readiness Review

Hồ sơ ORR nên có:

| Nhóm bằng chứng | Nội dung | Câu hỏi cần trả lời |
|---|---|---|
| Network/dependency map | Luồng, endpoint, port, giao thức, zone/region, gateway và phụ thuộc | Request quan trọng đi qua những thành phần nào? |
| Baseline | RTT, p95/p99, loss, retransmission, throughput, DNS/TLS và interface drops | Hành vi bình thường và ngưỡng cảnh báo là gì? |
| Application telemetry | Trace, timeout, retry, connection pool, queue lag và error rate | Suy giảm mạng ảnh hưởng giao dịch ra sao? |
| Resilience configuration | Deadline, timeout, retry policy, circuit breaker, bulkhead, rate limit | Ứng dụng có giới hạn tải và thời gian chờ không? |
| Partition behavior | Quorum, leader election, lease, fencing, read/write policy | Có ngăn split-brain và ghi xung đột không? |
| Test evidence | Latency/loss/partition injection, failover và recovery | Hệ thống có đạt SLI/SLO và hội tụ đúng sau thử nghiệm không? |
| Operations | Dashboard, alert, runbook, owner, on-call và escalation | Ai phát hiện, điều tra và xử lý sự cố mạng? |

Mỗi bằng chứng cần có ngày, môi trường, topology, phiên bản cấu hình, điểm đo và kết quả. Kết quả ping hoặc packet capture đơn lẻ không thay thế được kiểm thử giao dịch đầu cuối. Nếu thử nghiệm chưa bao phủ một vùng, một hướng kết nối hoặc một phụ thuộc quan trọng, ghi rõ giới hạn đó.

### Câu hỏi review trước go-live

- Các luồng nghiệp vụ quan trọng và phụ thuộc mạng đã được lập bản đồ chưa?
- Có baseline RTT, p95/p99, loss, retransmission và throughput ở các đường quan trọng không?
- Timeout và deadline có được truyền qua các tầng; tổng thời gian có nằm trong ngân sách người dùng không?
- Retry có giới hạn, backoff, jitter và idempotency phù hợp không?
- Connection pool, NAT, conntrack, DNS, MTU và load balancer đã được đánh giá chưa?
- Khi partition xảy ra, hệ thống có quorum, fencing hoặc quy tắc single-writer để tránh split-brain không?
- Fail-open/fail-closed đã được chọn theo yêu cầu nghiệp vụ và bảo mật chưa?
- Dashboard và alert phát hiện được suy giảm trước khi vi phạm SLO không?
- Thử nghiệm latency, packet loss và partition đã được thực hiện an toàn và có đo tác động không?
- Runbook, owner và escalation đã rõ; hệ thống đã được kiểm tra sau khi mạng phục hồi chưa?

## 15. Checklist đánh giá mạng trước go-live

1. Đã lập bản đồ các luồng request, event, replication, quản trị và observability quan trọng chưa?
2. Đã xác định giao thức, endpoint, port, hướng kết nối, vùng và thành phần trung gian chưa?
3. Có baseline latency theo percentile, RTT, packet loss, retransmission, jitter và throughput chưa?
4. Đã phân biệt thời gian DNS, TCP, TLS, network transit và application processing chưa?
5. Timeout, deadline, retry budget, backoff, jitter và idempotency đã được kiểm tra xuyên suốt chưa?
6. Connection pool, ephemeral port, conntrack, NAT, DNS, load balancer và MTU có đủ năng lực không?
7. Hệ thống dữ liệu có quorum, fencing, lease và quy tắc read/write an toàn khi partition không?
8. Hành vi fail-open/fail-closed có phù hợp với bảo mật và tính đúng đắn nghiệp vụ không?
9. Đã thử latency, packet loss, một chiều và network partition trong môi trường phù hợp chưa?
10. SLI/SLO, dashboard, alert và runbook có phát hiện, định tuyến và hỗ trợ phục hồi không?
11. Sau khi mạng phục hồi, dữ liệu, queue, replication và trạng thái leader có hội tụ đúng không?
12. Các rủi ro còn lại có owner, thời hạn và người có thẩm quyền chấp nhận chưa?

Đánh giá độ trễ, mất gói và phân vùng mạng giúp nhóm hiểu điều gì xảy ra khi các thành phần không thể trao đổi như mong đợi. Khi luồng mạng được lập bản đồ, hành vi ứng dụng được giới hạn và thử nghiệm có đo lường, ORR có thể xác nhận dịch vụ chịu được suy giảm mạng trong phạm vi mục tiêu và phục hồi an toàn khi kết nối trở lại.
