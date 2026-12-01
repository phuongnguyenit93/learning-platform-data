# Kiểm tra timeout kết nối, số kết nối và giới hạn hàng đợi mạng

Một dịch vụ có thể có đủ CPU và bộ nhớ nhưng vẫn chậm hoặc không phản hồi khi số kết nối tăng, request phải chờ trong nhiều hàng đợi hoặc một phụ thuộc không trả lời trong thời gian cho phép. Ví dụ, API nhận lượng truy cập tăng đột ngột. Các request mới mở thêm kết nối đến database; kết nối cũ chưa được giải phóng; connection pool đạt giới hạn; request tiếp tục xếp hàng và cuối cùng hết thời gian chờ. Nếu client tự retry ngay lập tức, tải có thể tăng thêm và làm tình trạng tắc nghẽn kéo dài.

Để đánh giá khả năng vận hành của dịch vụ, cần kiểm tra ba nhóm thông số liên quan:

- **Timeout kết nối và request:** thời gian tối đa một thao tác được phép chờ ở từng giai đoạn, từ phân giải tên miền, thiết lập TCP/TLS đến gửi và nhận dữ liệu.
- **Số lượng kết nối:** số connection đang mở, số connection đồng thời, tốc độ tạo mới, giới hạn ở client, server, proxy, hệ điều hành và các phụ thuộc.
- **Giới hạn hàng đợi mạng:** lượng công việc hoặc kết nối có thể chờ tại kernel, load balancer, proxy, connection pool và ứng dụng trước khi được xử lý hoặc bị từ chối.

Ba nhóm này tác động lẫn nhau. Timeout quá dài giữ tài nguyên lâu hơn; số connection không được giới hạn có thể làm cạn file descriptor hoặc connection database; hàng đợi không có giới hạn có thể biến quá tải ngắn thành độ trễ kéo dài. Trong module DevOps Reliability Operations, việc đo và kiểm soát chúng giúp xác nhận năng lực phục vụ, SLI/SLO, khả năng chịu tải và hành vi khi phụ thuộc suy giảm trước khi đưa dịch vụ vào production.

## 1. Phân biệt các loại timeout

Timeout là giới hạn thời gian cho một thao tác hoặc một giai đoạn xử lý. Không có một giá trị timeout duy nhất phù hợp cho mọi lớp. Một request có thể trải qua DNS, TCP handshake, TLS handshake, chờ connection pool, gửi request, chờ phản hồi từ upstream và đọc response. Mỗi giai đoạn có thể có giới hạn riêng.

### Các timeout thường gặp

| Loại timeout | Giai đoạn được giới hạn | Khi hết thời gian |
|---|---|---|
| DNS resolution timeout | Phân giải hostname thành địa chỉ IP | Resolver hoặc client thử lại theo chính sách, hoặc trả lỗi phân giải |
| TCP connect timeout | Thiết lập kết nối TCP với peer | Kết nối thất bại; client có thể thử địa chỉ hoặc endpoint khác |
| TLS handshake timeout | Thương lượng TLS và xác thực chứng thư | Kết nối bảo mật không được thiết lập |
| Connection pool acquire timeout | Chờ lấy một connection có sẵn từ pool | Request không lấy được connection trong thời hạn |
| Proxy upstream connect timeout | Proxy thiết lập kết nối tới upstream | Proxy trả lỗi hoặc chuyển sang upstream khác theo cấu hình |
| Request / response timeout | Thời gian chờ xử lý hoặc nhận response | Client hoặc proxy ngừng chờ và đóng hoặc hủy request theo cơ chế hỗ trợ |
| Read timeout | Khoảng thời gian chờ dữ liệu tiếp theo khi đọc | Đọc bị gián đoạn nếu peer không gửi dữ liệu đúng hạn |
| Write timeout | Thời gian chờ ghi dữ liệu vào socket hoặc peer | Ghi thất bại hoặc bị hủy theo thư viện |
| Idle timeout | Thời gian connection không có hoạt động | Connection có thể bị đóng để giải phóng tài nguyên |
| Keepalive / liveness timeout | Phát hiện peer hoặc đường truyền không còn phản hồi | Connection được đánh dấu lỗi sau các lần kiểm tra |
| Queue wait timeout | Thời gian một request được phép chờ trong hàng đợi | Request bị từ chối hoặc hủy trước khi xử lý |

Tên gọi và ngữ nghĩa cụ thể phụ thuộc thư viện, proxy và nền tảng. Chẳng hạn, read timeout ở một thư viện có thể là thời gian chờ dữ liệu tiếp theo, trong khi response timeout có thể giới hạn toàn bộ thời gian nhận response. Cần đọc đúng hợp đồng của thành phần đang cấu hình.

### Connect timeout không phải request timeout

TCP connect timeout chỉ giới hạn thời gian thiết lập kết nối. Khi kết nối đã mở, thao tác gửi request hoặc chờ server xử lý có thể tiếp tục lâu hơn. Vì vậy, một client có connect timeout 2 giây vẫn có thể chờ response 60 giây nếu không có read hoặc request timeout phù hợp.

Ngược lại, request timeout tổng thể có thể bao gồm nhiều giai đoạn. Nếu request có deadline 3 giây, việc chờ connection pool 2 giây rồi mới bắt đầu gọi upstream sẽ để lại chưa đến 1 giây cho phần xử lý còn lại.

### Timeout ở các tầng mạng và ứng dụng

Một request đi qua nhiều lớp:

1. Client phân giải DNS và chọn địa chỉ.
2. Client thiết lập TCP connection.
3. Nếu dùng HTTPS, hai bên thực hiện TLS handshake.
4. Client có thể chờ lấy connection từ pool hoặc mở connection mới.
5. Request đi qua load balancer, ingress hoặc API gateway.
6. Proxy chọn upstream và thiết lập hoặc tái sử dụng connection.
7. Ứng dụng xử lý và gọi các phụ thuộc.
8. Response đi ngược lại qua proxy và client.

Mỗi lớp có thể áp dụng timeout khác nhau. Nếu timeout ở gateway ngắn hơn thời gian xử lý hợp lệ của upstream, gateway có thể trả lỗi dù backend vẫn đang xử lý. Nếu timeout ở client ngắn hơn timeout của server, client có thể bỏ cuộc trong khi server tiếp tục giữ tài nguyên và hoàn tất một thao tác ghi. Đây là lý do timeout cần được thiết kế theo một ngân sách đầu cuối thống nhất.

## 2. Thiết kế timeout budget cho request

**Timeout budget** là tổng thời gian tối đa được phân bổ cho các giai đoạn của một request. Ngân sách cần phù hợp với kỳ vọng người dùng, SLO độ trễ và deadline của các hệ thống gọi.

Giả sử một API có mục tiêu phản hồi trong 2 giây. Một cách phân bổ minh họa:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| DNS và chọn endpoint | 100 ms |
| Lấy connection từ pool hoặc connect mới | 200 ms |
| Xử lý tại gateway và ứng dụng | 300 ms |
| Gọi pricing service | 400 ms |
| Gọi inventory service | 400 ms |
| Ghi dữ liệu và tạo response | 400 ms |
| Khoảng dự phòng | 200 ms |
| **Tổng** | **2.000 ms** |

Đây chỉ là ví dụ để minh họa cách phân bổ. Trong thực tế, một số giai đoạn diễn ra song song, một số giai đoạn có thể được bỏ qua khi tái sử dụng connection, và thời gian phụ thuộc thay đổi theo tải. Cần đo latency thực tế và tránh cộng cơ học các percentile của từng thành phần để suy ra percentile đầu cuối.

### Timeout tuần tự và song song

Nếu hai upstream được gọi tuần tự, thời gian chờ của chúng thường cộng vào ngân sách tổng. Nếu hai upstream được gọi song song, thời gian chờ của nhánh chậm nhất có thể chi phối request, nhưng mỗi nhánh vẫn tiêu thụ connection, thread hoặc tài nguyên riêng.

Ví dụ:

- Gọi A trong tối đa 300 ms rồi gọi B trong tối đa 400 ms có thể tiêu thụ tới 700 ms, chưa tính overhead.
- Gọi A và B song song với mỗi nhánh tối đa 400 ms có thể hoàn tất trong khoảng 400 ms nếu cả hai đều trả lời, nhưng tải đồng thời lên hai upstream tăng.
- Nếu một nhánh là tùy chọn, có thể đặt deadline ngắn hơn và bỏ qua nhánh đó khi hết hạn, miễn là kết quả cốt lõi vẫn chính xác.

### Deadline propagation

Khi một request đi qua nhiều dịch vụ, nên truyền deadline hoặc thời gian còn lại để downstream không tiếp tục xử lý vượt quá thời hạn của caller. Nếu gateway còn 500 ms trong ngân sách, service không nên gọi một upstream với timeout 2 giây.

Một cách tiếp cận là:

- Xác định deadline tổng từ lúc nhận request.
- Trừ thời gian đã tiêu thụ và overhead dự kiến.
- Chỉ gửi downstream khi còn đủ thời gian cho thao tác có ý nghĩa.
- Hủy hoặc ngừng công việc không còn cần thiết khi caller đã hết deadline, nếu framework và thao tác hỗ trợ cancellation.
- Với thao tác ghi có thể đã commit, kiểm tra trạng thái thay vì giả định cancellation đã đảo ngược thay đổi.

Deadline propagation không thay thế timeout cục bộ. Mỗi socket, pool và upstream vẫn cần giới hạn riêng để bảo vệ tài nguyên.

### Chọn timeout dựa trên số liệu

Không nên chọn timeout chỉ bằng cảm tính hoặc sao chép cấu hình của một dịch vụ khác. Hãy xem:

- Latency distribution của request và phụ thuộc, gồm p50, p90, p95, p99.
- Thời gian xử lý ở tải bình thường, tải cao và khi có contention.
- SLO và latency budget dành cho luồng nghiệp vụ.
- Thời gian cần để hoàn tất thao tác ghi an toàn.
- Khả năng retry, idempotency và mức độ tác động khi hủy.
- Timeout của client, gateway, proxy, server và downstream.
- Thời gian phát hiện và chuyển sang phương án dự phòng.

Percentile giúp hiểu đuôi độ trễ nhưng không có nghĩa timeout phải bằng p99 trong mọi trường hợp. Nếu timeout quá gần p99, một phần request bình thường có thể bị cắt; nếu quá dài, tài nguyên bị giữ trong thời gian quá lâu khi phụ thuộc thực sự bị treo. Cần thử tải và đánh giá cả độ trễ lẫn mức tiêu thụ tài nguyên.

## 3. Số lượng connection và vòng đời kết nối

Một connection là kênh giao tiếp được thiết lập giữa hai endpoint. Với TCP, connection được xác định bởi địa chỉ IP và port ở hai đầu cùng trạng thái giao thức. Connection có thể được tái sử dụng cho nhiều request nếu giao thức và thư viện hỗ trợ.

Cần phân biệt:

- **Connection count:** số kết nối đang mở tại một thời điểm.
- **Concurrent requests:** số request đang được xử lý đồng thời.
- **Connection creation rate:** số kết nối mới được tạo trong một đơn vị thời gian.
- **Connection churn:** tốc độ connection được mở và đóng.
- **Connection occupancy:** tỷ lệ connection trong pool đang được sử dụng.
- **Pending acquire:** số request đang chờ lấy connection từ pool.
- **Idle connections:** connection đang mở nhưng hiện không xử lý request.

Số connection không bằng số request. HTTP/1.1 có thể dùng nhiều connection để xử lý request song song; HTTP/2 có thể multiplex nhiều stream trên một TCP connection; HTTP/3 dùng QUIC trên UDP và có mô hình stream khác. Cần quan sát cả số connection lẫn số request/stream đồng thời.

### Connection lifecycle

Với TCP, một kết nối thường đi qua các trạng thái:

- **SYN-SENT / SYN-RECEIVED:** đang thiết lập handshake.
- **ESTABLISHED:** kết nối đã được thiết lập và có thể truyền dữ liệu.
- **FIN-WAIT / CLOSE-WAIT:** một phía đã bắt đầu đóng kết nối hoặc đang chờ ứng dụng đóng.
- **TIME-WAIT:** hệ điều hành giữ trạng thái trong một khoảng thời gian để xử lý các segment đến muộn và tránh nhầm lẫn với kết nối mới.

Một số lượng lớn connection ở CLOSE-WAIT có thể gợi ý ứng dụng không đóng socket sau khi peer đã đóng. Nhiều connection ở TIME-WAIT có thể xuất hiện khi tạo và đóng connection liên tục; đây không tự động là lỗi nhưng có thể làm tăng churn và gây áp lực lên port hoặc bảng trạng thái trong một số môi trường.

### Keep-alive và connection reuse

Giữ connection mở và tái sử dụng thường giảm chi phí TCP handshake, TLS handshake và tạo socket. Tuy nhiên, connection idle vẫn tiêu thụ file descriptor, bộ nhớ, trạng thái ở proxy, NAT hoặc server.

Cần cấu hình:

- Số connection tối đa trong pool.
- Số connection idle tối thiểu và tối đa.
- Thời gian sống tối đa của connection.
- Idle timeout phù hợp với timeout ở proxy, load balancer và server.
- Kiểm tra connection còn sống trước khi tái sử dụng khi cần.
- Cơ chế đóng connection cũ và tạo lại có kiểm soát.
- Giới hạn số connection tới từng host hoặc upstream.

Nếu client giữ connection lâu hơn idle timeout của proxy, connection có thể bị proxy đóng trước. Request tiếp theo có thể gặp lỗi trên connection stale. Cấu hình idle timeout cần phối hợp giữa các thành phần và kiểm thử với connection được tái sử dụng sau thời gian nhàn rỗi.

### Connection pool

Connection pool giữ một tập connection có thể tái sử dụng. Pool giúp tránh tạo connection mới cho mọi request và giới hạn số kết nối tới phụ thuộc.

Các tham số thường gặp:

| Tham số | Ý nghĩa |
|---|---|
| max connections | Số connection tối đa pool có thể cấp |
| min idle | Số connection nhàn rỗi tối thiểu được duy trì |
| max idle | Số connection nhàn rỗi tối đa |
| acquire timeout | Thời gian tối đa chờ lấy connection |
| idle timeout | Thời gian connection được phép nhàn rỗi |
| max lifetime | Tuổi tối đa của connection trước khi được thay thế |
| validation / keepalive | Cách kiểm tra hoặc duy trì connection |
| pending acquire limit | Số request tối đa được phép chờ connection |

Nếu max connections quá thấp, request phải chờ pool dù upstream vẫn khỏe. Nếu quá cao, nhiều client instance có thể cùng mở quá nhiều connection tới database hoặc provider và làm cạn giới hạn phía server.

## 4. Tính toán giới hạn connection ở nhiều lớp

Giới hạn connection cần được xem xét xuyên suốt client, ứng dụng, proxy, hệ điều hành và upstream. Một cấu hình pool hợp lý ở từng instance vẫn có thể vượt giới hạn tổng khi số instance tăng.

### Tính tổng connection từ nhiều instance

Giả sử một dịch vụ có 12 instance, mỗi instance cấu hình tối đa 40 connection tới database. Trong trường hợp mọi pool đều đầy, tổng số connection có thể đạt:

\[
12 \times 40 = 480 \text{ connections}
\]

Nếu database có giới hạn 500 connection và cần giữ 80 connection cho quản trị, migration, monitoring và dịch vụ khác, cấu hình này không có đủ headroom. Cần tính cả:

- Số instance tối đa khi autoscaling.
- Rolling deployment có thể chạy đồng thời instance cũ và mới.
- Worker, scheduler và job nền.
- Connection từ dịch vụ khác dùng chung database.
- Connection dự phòng cho failover và tác vụ quản trị.
- Pool dành cho read/write hoặc nhiều database endpoint.

Một công thức lập ngân sách đơn giản:

\[
C_{\text{total}} =
\sum_{i=1}^{n} (N_i \times P_i) + C_{\text{other}}
\]

Trong đó \(N_i\) là số instance tối đa của nhóm dịch vụ i, \(P_i\) là pool tối đa trên mỗi instance và \(C_{\text{other}}\) là connection từ các thành phần còn lại. Tổng cần nhỏ hơn giới hạn vận hành an toàn của upstream, sau khi dành headroom.

### Giới hạn connection ở hệ điều hành

Các giới hạn thường cần xem xét:

- File descriptor hoặc socket limit của process.
- Giới hạn file descriptor toàn hệ thống.
- Ephemeral port range và thời gian giữ trạng thái TCP.
- Connection tracking table trên firewall hoặc NAT.
- Số connection và socket mà kernel có thể quản lý.
- Giới hạn conntrack hoặc bảng NAT ở hạ tầng mạng.
- Giới hạn connection trên load balancer, ingress hoặc proxy.

Không nên tăng giới hạn hệ điều hành một cách độc lập mà không đo bộ nhớ, CPU, NAT state, năng lực upstream và giới hạn của thiết bị mạng. Nâng một ngưỡng có thể chỉ chuyển điểm nghẽn sang lớp tiếp theo.

### Connection limit phía server

Server có thể áp dụng giới hạn riêng theo:

- Tổng connection.
- Connection trên mỗi IP hoặc tenant.
- Connection đang xác thực.
- Connection đồng thời tới một route hoặc upstream.
- Connection idle.
- Request hoặc stream đồng thời trên mỗi connection.
- Tốc độ tạo connection mới.

Giới hạn theo IP cần thận trọng khi nhiều người dùng đi qua cùng NAT hoặc corporate proxy. Một ngưỡng thấp có thể chặn nhầm nhiều người dùng hợp lệ. Ngược lại, giới hạn quá rộng có thể để một client lỗi hoặc bot chiếm hết connection.

### Connection mới và connection đang mở

Một dịch vụ có thể không vượt số connection đồng thời nhưng vẫn quá tải do tốc độ tạo connection mới quá cao. TCP và TLS handshake tiêu thụ CPU, và các kết nối ngắn tạo nhiều trạng thái TIME-WAIT hoặc áp lực NAT. Vì vậy cần đo cả connection count và connection creation rate.

Connection reuse, HTTP keep-alive, HTTP/2 multiplexing và pool có thể giảm churn, nhưng cần đặt giới hạn stream/request đồng thời để tránh một connection trở thành đường truyền cho quá nhiều công việc cùng lúc.

## 5. Hàng đợi mạng nằm ở đâu?

Hàng đợi xuất hiện ở nhiều tầng. Một request có thể đang chờ được kernel nhận, chờ proxy chọn upstream, chờ connection pool, chờ worker hoặc chờ database. Nếu chỉ theo dõi một queue, đội vận hành có thể bỏ sót nơi đang gây trễ.

### Các loại hàng đợi thường gặp

| Hàng đợi | Vị trí | Điều gì đang chờ? | Dấu hiệu quá tải |
|---|---|---|---|
| SYN backlog | TCP stack của server | TCP handshake chưa hoàn tất | SYN retransmission, listen drops, connection establishment chậm |
| Accept queue / listen backlog | Socket đang listen | Connection đã hoàn tất handshake nhưng ứng dụng chưa accept | Listen overflow, connection delay hoặc reset |
| NIC RX/TX ring | Network interface | Packet chờ được xử lý hoặc truyền | Packet drops, ring buffer errors |
| Kernel network queue / qdisc | Hệ điều hành | Packet chờ truyền ra interface | Queue backlog, drops, latency tăng |
| Firewall / conntrack | Thiết bị hoặc kernel network | Trạng thái và luồng cần theo dõi | Conntrack table full, packet drop |
| Load balancer / proxy queue | Proxy hoặc gateway | Request chờ upstream hoặc slot xử lý | Pending requests, upstream queue time tăng |
| Connection pool queue | Client hoặc ứng dụng | Request chờ connection | Pending acquire tăng, acquire timeout |
| Application worker queue | Runtime hoặc service | Công việc chờ worker | Queue depth và task wait time tăng |
| Database connection / lock queue | Database | Session chờ connection, lock hoặc tài nguyên | Pool wait, lock wait, query latency |
| Message queue | Broker | Message chờ consumer | Queue depth, oldest message age, consumer lag |

Không phải mọi queue đều được cấu hình bằng cùng một tham số. TCP listen backlog không phải application request queue; message queue không phải connection pool; NIC ring không phải nơi xếp request HTTP. Cần đo đúng loại queue và hiểu ngưỡng, hành vi khi đầy cùng cơ chế drop hoặc backpressure.

### SYN backlog và accept queue

Khi client mở TCP connection, server nhận SYN và gửi SYN-ACK; sau khi handshake hoàn tất, connection có thể chờ ứng dụng gọi accept. Kernel quản lý các trạng thái chờ này bằng những cấu trúc queue riêng.

- SYN backlog liên quan đến các kết nối đang trong quá trình handshake.
- Accept queue chứa các kết nối đã hoàn tất handshake nhưng chưa được ứng dụng accept.

Nếu ứng dụng accept chậm hoặc không đủ worker, accept queue có thể đầy. Tăng listen backlog có thể hấp thụ burst ngắn nhưng không giải quyết được việc ứng dụng xử lý chậm. Khi queue đầy, hành vi cụ thể phụ thuộc kernel và cấu hình: handshake có thể bị trì hoãn, retransmit hoặc connection bị từ chối/reset.

### Queue ở proxy và application

Proxy có thể giữ request chờ upstream connection, chờ worker hoặc chờ slot xử lý. Ứng dụng có thể giữ request trong executor queue, event loop hoặc pool. Nếu upstream chậm, queue ở phía trước thường tăng.

Một queue có thể che giấu quá tải trong thời gian ngắn nhưng làm tăng latency và lượng tài nguyên đang bị giữ. Khi queue quá dài, request có thể hết deadline trước khi được xử lý. Vì vậy, queue depth cần được xem cùng queue wait time, throughput, timeout và số request đang in-flight.

## 6. Giới hạn hàng đợi và backpressure

**Backpressure** là cơ chế làm chậm, giới hạn hoặc từ chối đầu vào khi thành phần phía sau không thể xử lý nhanh bằng tốc độ dữ liệu đến. Mục tiêu là bảo vệ tài nguyên, giữ độ trễ trong giới hạn và tránh để quá tải lan rộng.

Một queue cần có giới hạn rõ ràng:

- Maximum queue length hoặc số công việc chờ.
- Maximum queue age hoặc thời gian chờ tối đa.
- Giới hạn bộ nhớ hoặc dung lượng lưu trữ.
- Số worker hoặc consumer đồng thời.
- Chính sách khi queue đầy.
- Cơ chế ưu tiên, loại bỏ hoặc từ chối công việc.
- Cảnh báo khi queue tăng hoặc tuổi công việc vượt ngưỡng.

Nếu queue đầy, hệ thống có thể từ chối request sớm, trả mã quá tải phù hợp, áp dụng rate limit hoặc yêu cầu client thử lại sau. Với công việc đã được ghi bền vững vào message broker, cần xác định liệu producer có thể tiếp tục nhận công việc hay phải dừng khi broker không còn dung lượng.

### Unbounded queue nguy hiểm như thế nào?

Queue không giới hạn có thể làm hệ thống tiếp tục nhận request dù khả năng xử lý đã thấp hơn tốc độ đến. Hậu quả:

- Bộ nhớ tăng cho đến khi process bị OOM.
- Request chờ lâu hơn deadline của client.
- Tài nguyên bị giữ cho công việc không còn hữu ích.
- Khi upstream phục hồi, một lượng lớn request dồn vào cùng lúc.
- Retry từ client có thể tạo thêm bản sao công việc.
- Queue backlog làm thời gian phục hồi kéo dài sau khi nguyên nhân ban đầu đã hết.

Queue có giới hạn giúp biến quá tải thành một tín hiệu rõ ràng và có thể kiểm soát. Tuy nhiên, ngưỡng cần dựa trên latency budget, kích thước công việc, tốc độ xử lý và khả năng lưu trữ, không chọn tùy tiện.

### Little's Law và quan hệ giữa queue, throughput, latency

Little's Law mô tả mối quan hệ trong một hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\) là số lượng công việc trung bình trong hệ thống, bao gồm cả đang chờ và đang xử lý tùy ranh giới đo.
- \(\lambda\) là throughput trung bình, tức số công việc hoàn tất mỗi giây.
- \(W\) là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu một service xử lý trung bình 200 request mỗi giây và thời gian trung bình từ lúc vào đến lúc hoàn tất là 0,25 giây, số request trung bình đang ở trong hệ thống là:

\[
L = 200 \times 0.25 = 50
\]

Nếu throughput không đổi nhưng thời gian chờ tăng lên 2 giây, số request trung bình trong hệ thống tăng lên khoảng 400. Điều này giải thích vì sao latency tăng có thể làm số request in-flight và tài nguyên bị giữ tăng mạnh.

Little's Law áp dụng cho hệ thống ổn định và các đại lượng được đo trên cùng ranh giới. Không nên dùng một snapshot queue depth và một throughput tức thời để kết luận hệ thống đang ổn định. Khi arrival rate vượt service rate kéo dài, queue sẽ tiếp tục tăng và giả định ổn định không còn phù hợp.

### Chọn queue limit từ latency budget

Giả sử worker xử lý trung bình 100 công việc mỗi giây và mục tiêu thời gian chờ tối đa trong queue là 0,5 giây. Một ước lượng sơ bộ cho số công việc có thể chờ là:

\[
Q \approx \lambda \times W_q = 100 \times 0.5 = 50
\]

Đây chỉ là ước lượng ban đầu. Thực tế cần xét phân bố service time, burst, số worker, độ ưu tiên, kích thước payload, thời gian xử lý phụ thuộc và headroom. Nếu một công việc mất thời gian dài hơn nhiều so với trung bình, queue 50 phần tử vẫn có thể vượt latency budget.

### Backpressure ở các lớp

- **Client:** giới hạn số request in-flight, dùng deadline, rate limit và retry có jitter.
- **Load balancer / proxy:** giới hạn connection, pending request, queue time và request body size.
- **Application:** giới hạn worker queue, concurrency, thread pool và số tác vụ nền.
- **Connection pool:** giới hạn tổng connection và số request chờ acquire.
- **Message broker:** giới hạn retention, storage, producer buffer và consumer lag.
- **Database:** giới hạn session, transaction, lock wait và truy vấn đồng thời.

Các lớp nên phối hợp. Nếu application queue cho phép chờ 30 giây nhưng gateway timeout sau 5 giây, nhiều request có thể tiếp tục nằm trong queue sau khi caller đã bỏ cuộc. Cần cancellation hoặc cơ chế kiểm tra deadline để loại công việc không còn hữu ích, đồng thời bảo đảm thao tác ghi không bị hủy ở trạng thái không xác định.

## 7. Retry, timeout và connection pool có thể tạo vòng lặp quá tải

Retry có thể tăng khả năng vượt qua lỗi tạm thời, nhưng retry không giới hạn hoặc đồng loạt có thể tạo retry storm. Khi một upstream chậm, caller timeout và retry; số request tăng; upstream càng chậm; thêm caller timeout và retry.

Các nguyên tắc kiểm soát:

- Chỉ retry lỗi có khả năng tạm thời và thao tác có thể lặp an toàn.
- Đặt tổng retry budget trong deadline đầu cuối.
- Dùng exponential backoff và jitter để tránh đồng bộ.
- Giới hạn số lần thử và tổng thời gian retry.
- Dùng idempotency key cho thao tác ghi có thể được gửi lại.
- Không giữ connection hoặc worker trong lúc chờ backoff nếu không cần thiết.
- Dùng circuit breaker hoặc concurrency limit để bảo vệ upstream.
- Khi hết ngân sách, trả lỗi rõ ràng hoặc trạng thái pending/unknown phù hợp.

Ví dụ, nếu 1.000 client cùng retry sau đúng 1 giây, tải có thể dồn thành một đợt mới. Jitter phân tán thời điểm retry; retry budget giới hạn tổng số request bổ sung. Tuy vậy, nếu thao tác thanh toán đã được provider xử lý nhưng response bị mất, cần truy vấn trạng thái hoặc đối soát trước khi gửi thao tác mới.

## 8. Quan sát timeout, connection và queue

Một dịch vụ sẵn sàng vận hành cần có telemetry cho cả triệu chứng và nguyên nhân. Chỉ theo dõi CPU hoặc memory không đủ để nhận diện nghẽn kết nối.

### Metrics nên theo dõi

| Nhóm | Metric gợi ý | Câu hỏi được trả lời |
|---|---|---|
| DNS | Resolution latency, failure rate, timeout count | Tên miền có được phân giải nhanh và ổn định không? |
| TCP | Connect latency, connect errors, retransmits, resets | Kết nối có thiết lập thành công không? |
| TLS | Handshake latency, handshake failures, certificate expiry | Thiết lập kênh bảo mật có bị chậm hoặc lỗi không? |
| Connection pool | Active, idle, max, pending acquire, acquire timeout | Pool có cạn hoặc quá lớn không? |
| Server socket | Established, SYN-RECEIVED, CLOSE-WAIT, TIME-WAIT | Connection đang ở trạng thái nào? |
| Proxy / load balancer | Active connections, pending requests, upstream connect time, response time | Nghẽn nằm ở proxy hay upstream? |
| Queue | Depth, oldest item age, enqueue/dequeue rate, drops | Công việc có tích tụ và chờ quá lâu không? |
| Application | In-flight requests, worker utilization, rejected requests | Ứng dụng có đủ worker và concurrency không? |
| Network interface | RX/TX drops, errors, throughput, queue length | Packet có bị drop hoặc interface bão hòa không? |
| NAT / conntrack | Active entries, allocation failures, table utilization | Bảng trạng thái kết nối có gần đầy không? |

Nên phân biệt metric theo từng upstream và route. Một pool database có thể cạn trong khi pool gọi catalog vẫn bình thường. Tổng số connection ở cấp process có thể che giấu vấn đề tại một phụ thuộc cụ thể.

### Phân biệt thời gian chờ theo giai đoạn

Một trace hoặc log request hữu ích nên tách được:

- DNS lookup duration.
- TCP connect duration.
- TLS handshake duration.
- Connection pool acquire duration.
- Time to first byte (TTFB).
- Upstream processing duration.
- Response body transfer duration.
- Queue wait duration.

Nếu chỉ có tổng request duration, khó biết request chậm vì chờ connection, upstream xử lý lâu hay truyền dữ liệu chậm.

### Cảnh báo có thể hành động

Ví dụ cảnh báo nên tập trung vào xu hướng và tác động:

- Connection pool active gần max trong một khoảng thời gian và pending acquire tăng.
- Acquire timeout vượt ngưỡng hoặc tỷ lệ lỗi kết nối tăng.
- Upstream connect latency hoặc timeout tăng đột biến.
- Queue depth tăng liên tục và oldest item age vượt latency budget.
- Accept queue overflow hoặc SYN retransmission tăng.
- Network drops hoặc conntrack utilization tiến gần ngưỡng vận hành.
- Connection churn tăng bất thường.
- Số request in-flight tăng trong khi throughput hoàn tất giảm.

Không nên chỉ cảnh báo khi queue đạt 100%. Khi đó hệ thống có thể đã từ chối request hoặc gây tác động người dùng. Nên cảnh báo sớm dựa trên tốc độ tăng, thời gian chờ, tỷ lệ lỗi và SLO.

## 9. Quy trình điều tra khi kết nối hoặc hàng đợi bị nghẽn

Khi xuất hiện timeout hoặc connection errors, cần xác định chính xác lớp đang nghẽn trước khi tăng giới hạn.

1. **Xác định phạm vi:** dịch vụ, route, upstream, zone, instance, tenant và thời điểm bắt đầu.
2. **Kiểm tra tác động:** error rate, latency percentile, throughput, request in-flight và SLO.
3. **Phân tách giai đoạn:** DNS, TCP, TLS, pool acquire, proxy queue, upstream processing và response transfer.
4. **Kiểm tra connection:** active/idle/pending, creation rate, churn, trạng thái TCP và giới hạn file descriptor.
5. **Kiểm tra queue:** vị trí queue, depth, wait time, enqueue/dequeue rate, drops và giới hạn.
6. **Kiểm tra năng lực upstream:** connection limit, worker, CPU, lock, storage, rate limit và health.
7. **Xem xét retry và deadline:** số lần thử, backoff, request còn deadline hay đã hết hạn.
8. **Áp dụng kiểm soát:** rate limit, giảm concurrency, từ chối sớm, chuyển traffic hoặc tạm dừng workload không thiết yếu.
9. **Xác minh phục hồi:** queue giảm, connection ổn định, throughput phục hồi, timeout giảm và dữ liệu không bị mất hoặc trùng.
10. **Ghi nhận nguyên nhân và hành động:** owner, runbook, giới hạn mới, bằng chứng và điều kiện đánh giá lại.

### Ví dụ: connection pool database bị cạn

Một API có 10 instance, mỗi instance có pool tối đa 30 connection. Khi traffic tăng, tất cả pool đạt giới hạn. Request chờ acquire; acquire timeout tăng; client retry; database nhận nhiều kết nối và query hơn. Đội vận hành cần xác minh:

- Số connection thực tế trên database có gần giới hạn không?
- Query latency tăng do database quá tải hay do lock contention?
- Pool có connection bị giữ lâu hoặc rò rỉ không?
- Mỗi instance có cấu hình pool quá lớn so với số instance tối đa không?
- Có job nền hoặc migration dùng chung connection budget không?
- Client retry có làm tăng tải không?
- Request đang chờ còn deadline hữu ích không?

Tăng pool từ 30 lên 60 trên mỗi instance có thể làm tổng connection tăng từ 300 lên 600. Nếu database chỉ chịu được 400 connection cho workload này, thay đổi sẽ làm vấn đề nặng hơn. Cần đo thời gian giữ connection, tối ưu query, giới hạn concurrency, điều chỉnh pool và xử lý request quá tải.

### Ví dụ: queue proxy tăng nhưng upstream không quá tải CPU

Một gateway nhận request nhanh hơn tốc độ upstream trả response. Pending request tăng, queue wait time tăng, client timeout trước khi upstream hoàn tất. CPU upstream vẫn thấp có thể do upstream đang chờ database, lock hoặc giới hạn concurrency.

Điều tra cần xem upstream connect time, response time, số request in-flight, worker utilization, database wait và queue age. Chỉ tăng queue limit sẽ làm nhiều request chờ lâu hơn. Biện pháp có thể là giới hạn đầu vào, tăng năng lực upstream sau khi tìm đúng bottleneck, tối ưu dependency hoặc trả overload sớm.

## 10. Kiểm thử timeout, connection và queue trước production

Các thông số cần được kiểm chứng dưới tải bình thường, tải cao, burst và khi một phụ thuộc suy giảm.

### Các kịch bản kiểm thử

| Kịch bản | Mục tiêu | Bằng chứng cần thu |
|---|---|---|
| Connection reuse | Xác nhận pool tái sử dụng connection và giảm handshake | Connection creation rate, pool hit/reuse, latency |
| Connection pool exhaustion | Xác nhận acquire timeout và hành vi từ chối | Active/max, pending acquire, timeout count |
| Upstream connect delay | Xác nhận connect timeout đúng giới hạn | Connect duration, error classification |
| Slow response | Xác nhận read/response timeout và cancellation | TTFB, response duration, in-flight after timeout |
| Idle connection expiry | Kiểm tra stale connection sau proxy/server idle timeout | Reuse errors, reconnect rate |
| Connection burst | Kiểm tra tốc độ tạo connection và giới hạn server/NAT | New connections/s, SYN, conntrack, drops |
| Queue saturation | Xác nhận queue giới hạn và backpressure | Queue depth, wait time, reject/drop count |
| Slow consumer | Đánh giá backlog và oldest item age | Enqueue/dequeue rate, lag, recovery time |
| Retry storm | Kiểm tra backoff, jitter và retry budget | Retry rate, upstream load, request amplification |
| Dependency recovery | Xác nhận queue drain và connection phục hồi | Queue age, throughput, duplicate/lost work |

### Tiêu chí đạt

Một thử nghiệm có thể được coi là đạt khi:

- Timeout ở từng lớp phù hợp với deadline tổng và SLO.
- Connection pool không vượt ngân sách upstream ở quy mô instance tối đa.
- Connection stale được phát hiện hoặc xử lý an toàn.
- Queue có giới hạn, chính sách đầy rõ ràng và không tăng vô hạn.
- Backpressure bảo vệ downstream và không làm mất công việc đã xác nhận.
- Retry không tạo amplification vượt giới hạn.
- Request hết deadline được hủy hoặc kết thúc theo hợp đồng, không giữ tài nguyên vô ích.
- Sau khi phụ thuộc phục hồi, queue giảm có kiểm soát và không gây burst.
- Dashboard, alert và runbook giúp xác định đúng lớp nghẽn.
- Kết quả được so sánh với latency, availability và throughput objectives.

Thử nghiệm cần có phạm vi, môi trường, dữ liệu tải, phiên bản cấu hình, người thực hiện và điều kiện dừng. Không tạo connection flood hoặc làm đầy hàng đợi trên production nếu chưa có phê duyệt, giới hạn blast radius và phương án dừng.

## 11. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận dịch vụ có timeout và giới hạn connection phù hợp, hàng đợi được kiểm soát và đội vận hành có thể nhận biết khi nghẽn xảy ra.

Các câu hỏi nên được xem xét:

- Timeout DNS, connect, TLS, pool acquire, read/write và request đã được phân biệt chưa?
- Deadline có được truyền qua gateway và downstream không?
- Tổng connection ở mức autoscaling tối đa có nằm trong ngân sách của database và provider không?
- Pool có giới hạn active, idle, pending acquire và lifetime không?
- Proxy, server, kernel, NAT và conntrack có giới hạn phù hợp không?
- Các hàng đợi có owner, capacity, wait-time objective và hành vi khi đầy không?
- Retry có giới hạn, backoff, jitter và idempotency phù hợp không?
- Có metric cho connection churn, queue age, pool wait, timeout theo giai đoạn và network drops không?
- Runbook nêu cách điều tra, giảm concurrency, rate limit, từ chối sớm và xác nhận phục hồi không?
- Kết quả load test và failure test có bằng chứng phù hợp với SLO và capacity plan không?

Có thể dùng ba trạng thái ORR:

| Trạng thái | Diễn giải |
|---|---|
| **Ready** | Timeout, connection budget và queue limits đã được xác minh; có telemetry, cảnh báo và runbook phù hợp |
| **Ready with actions** | Còn khoảng trống trong giới hạn chấp nhận; có biện pháp bù, owner, hạn và người phê duyệt |
| **Not ready** | Không có giới hạn bảo vệ, tổng connection có thể vượt năng lực upstream, queue tăng không kiểm soát hoặc timeout không bảo vệ được tài nguyên và dữ liệu |

Một dịch vụ có thể dùng timeout dài hơn cho tác vụ batch và ngắn hơn cho API tương tác. Điều quan trọng là mỗi loại workload có deadline, queue policy và giới hạn connection tương ứng, không dùng một bộ thông số chung cho mọi luồng.

## 12. Mẫu hồ sơ cấu hình và bằng chứng

Mẫu dưới đây minh họa các thông tin có thể lưu trong service profile hoặc tài liệu vận hành. Đây không phải cấu hình triển khai trực tiếp; tên trường và giá trị phải được điều chỉnh theo nền tảng.

~~~yaml
networking:
  request_deadline_ms: 2000

  timeouts:
    dns_ms: 100
    tcp_connect_ms: 200
    tls_handshake_ms: 200
    pool_acquire_ms: 150
    upstream_response_ms: 900
    idle_connection_seconds: 60

  connection_pool:
    max_connections_per_instance: 30
    min_idle: 2
    max_idle: 10
    max_lifetime_seconds: 1800
    pending_acquire_limit: 50

  capacity:
    max_application_instances: 10
    upstream_connection_budget: 400
    reserved_connections: 80

  queues:
    application_max_pending: 100
    proxy_max_pending: 200
    max_queue_wait_ms: 300
    overflow_policy: reject_early

  retry:
    max_attempts: 2
    exponential_backoff: true
    jitter: true
    total_retry_budget_ms: 300

observability:
  metrics:
    - active_connections
    - pending_acquire
    - connect_timeout_count
    - request_timeout_count
    - queue_depth
    - oldest_queue_item_age
    - network_drops
  alerts:
    - connection_pool_saturation
    - queue_wait_budget_exceeded
    - upstream_connect_error_rate
  evidence:
    load_test_report: "link-to-approved-report"
    runbook: "link-to-network-runbook"
    reviewed_by: "service-owner-and-operations"
~~~

Giá trị số trong mẫu chỉ phục vụ minh họa. Cần tính lại từ SLO, latency budget, số instance tối đa, giới hạn upstream, kích thước request, throughput, thời gian xử lý và headroom. Không sao chép chúng thành giá trị production khi chưa được kiểm thử và phê duyệt.

## 13. Những sai lầm thường gặp

**Chỉ cấu hình connect timeout.** Connection có thể thiết lập nhanh nhưng server xử lý hoặc gửi response rất chậm. Cần timeout cho pool acquire, read/write và request tổng thể.

**Dùng một timeout cho mọi phụ thuộc.** Pricing, database, cache và tác vụ batch có đặc tính khác nhau. Timeout cần dựa trên latency budget và mức quan trọng.

**Tăng pool khi request chờ lâu.** Pool lớn hơn có thể làm upstream quá tải. Cần đo connection budget tổng và thời gian giữ connection trước khi tăng.

**Chỉ đếm connection đang mở.** Connection creation rate, churn, pending acquire và request/stream concurrency cũng ảnh hưởng đến tài nguyên.

**Tăng backlog để tránh lỗi từ chối.** Queue lớn chỉ trì hoãn việc thất bại, tăng latency và giữ tài nguyên. Cần giới hạn queue theo thời gian chờ và khả năng xử lý.

**Không phân biệt SYN backlog và accept queue.** Hai queue ở TCP stack có vai trò khác nhau; cần xác định đúng metric và bottleneck.

**Để timeout ở gateway ngắn hơn xử lý backend.** Client nhận lỗi trong khi backend vẫn xử lý, có thể tạo thao tác lặp hoặc giữ tài nguyên sau khi caller bỏ cuộc.

**Retry ngay và đồng loạt.** Retry storm làm tăng tải lên hệ thống đang suy giảm. Cần backoff, jitter, retry budget và idempotency.

**Không đo queue age.** Queue depth có thể ổn định nhưng message cũ vẫn chờ quá lâu nếu tốc độ xử lý thấp. Cần theo dõi cả tuổi phần tử lâu nhất hoặc percentile wait time.

**Không kiểm tra sau khi phục hồi.** Queue drain có thể tạo burst, duplicate hoặc cạnh tranh tài nguyên. Recovery phải nằm trong kịch bản kiểm thử.

## Kết luận

Kiểm tra timeout, số lượng connection và giới hạn hàng đợi mạng cần được thực hiện xuyên suốt từ client đến proxy, ứng dụng, hệ điều hành và upstream. Timeout phải phản ánh ngân sách đầu cuối; connection pool và tổng connection phải nằm trong năng lực của các phụ thuộc; queue cần có giới hạn, thời gian chờ và hành vi khi đầy.

Telemetry cần tách thời gian chờ theo giai đoạn, theo dõi connection lifecycle, pool occupancy, queue depth, queue age và packet drops. Kiểm thử tải, kiểm thử phụ thuộc chậm và kiểm thử queue saturation cung cấp bằng chứng để xác nhận hệ thống bảo vệ tài nguyên và giữ SLI/SLO trong giới hạn. Những kết quả này giúp ORR quyết định dịch vụ đã sẵn sàng vận hành và có runbook phù hợp hay chưa.

