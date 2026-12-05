# Keepalive và phát hiện kết nối không còn sử dụng được

Một socket có thể vẫn tồn tại trong JVM và hiển thị ở trạng thái TCP ESTABLISHED dù đường truyền đã hỏng hoặc peer không còn xử lý được request. Khi một đầu mạng mất điện, process bị treo, NAT/proxy xóa mapping hoặc firewall loại bỏ trạng thái kết nối, ứng dụng có thể không nhận được FIN/RST để biết ngay rằng kết nối đã mất. Lần đọc/ghi tiếp theo có thể chờ lâu, timeout hoặc thất bại sau khi TCP retransmit.

Keepalive giúp phát hiện một số kết nối TCP idle không còn phản hồi bằng các probe ở tầng transport. Tuy nhiên, TCP keepalive không chứng minh ứng dụng phía bên kia còn khỏe; kernel của peer có thể trả lời probe dù process ứng dụng bị deadlock. Để kiểm tra khả năng xử lý ở tầng ứng dụng, cần heartbeat theo protocol hoặc health request có phản hồi.

Bài học này phân biệt TCP keepalive với HTTP connection reuse và application heartbeat; giải thích half-open connection, timeout, stale connection trong pool; đồng thời hướng dẫn cấu hình Java socket, theo dõi trạng thái mạng và thiết kế vòng đời kết nối để tránh giữ socket không còn sử dụng được.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích TCP keepalive và lý do một kết nối có thể ở trạng thái half-open.
- Phân biệt TCP keepalive, HTTP persistent connection và application heartbeat.
- Hiểu giới hạn của Socket.isConnected(), isClosed() và TCP ESTABLISHED.
- Cấu hình SO_KEEPALIVE trong Java và nhận biết tùy chọn mở rộng phụ thuộc nền tảng.
- Phân biệt connect timeout, read timeout, write deadline và request deadline.
- Phát hiện stale connection trong HTTP client, JDBC pool và socket pool.
- Chọn giữa validation-on-borrow, keepalive cho idle connection và connection lifetime.
- Thiết kế ping/pong, missed-heartbeat policy và retry an toàn.
- Chẩn đoán bằng ss, lsof, thread dump, JFR và metrics.
- Đóng, thay thế hoặc trả connection về pool theo ownership và protocol state.

## 1. Vì sao kết nối có thể không còn sử dụng được?

TCP cung cấp một kết nối byte stream có trạng thái. Sau khi handshake hoàn tất, hai đầu có thể gửi dữ liệu. Nhưng trạng thái trong kernel không phải bằng chứng rằng ứng dụng ở đầu kia vẫn xử lý công việc.

Một kết nối có thể trở nên không dùng được vì:

- Process peer bị kill hoặc crash.
- Máy peer mất điện hoặc mất mạng mà không gửi FIN/RST.
- Firewall, NAT hoặc load balancer xóa trạng thái kết nối idle.
- Proxy đóng connection sau idle timeout.
- Network route thay đổi hoặc thiết bị trung gian drop packet.
- Ứng dụng peer còn sống nhưng thread xử lý bị treo.
- Server đã restart và connection cũ không còn hợp lệ.
- Connection pool giữ socket lâu hơn thời gian server cho phép.

### Kết nối half-open

Half-open thường mô tả tình huống hai đầu không còn cùng nhận thức về trạng thái kết nối. Một đầu vẫn nghĩ connection còn tồn tại; đầu kia hoặc đường mạng đã mất.

Ví dụ:

1. Client mở TCP connection đến server.
2. Server hoặc network bị mất đột ngột.
3. Client không nhận được FIN/RST.
4. Socket trong client vẫn có thể được hiển thị là ESTABLISHED.
5. Client gửi dữ liệu sau đó và chờ ACK/response.
6. Chỉ khi có retransmission failure, timeout, keepalive probe thất bại hoặc application deadline, client mới phát hiện vấn đề.

Không có một phép đọc thuộc tính local đơn giản nào bảo đảm phát hiện mọi half-open connection ngay lập tức.

## 2. TCP keepalive hoạt động như thế nào?

TCP keepalive là cơ chế ở tầng transport. Khi một TCP socket đủ lâu không có traffic, hệ điều hành có thể gửi probe để kiểm tra peer còn phản hồi ở mức TCP hay không.

Nếu peer TCP stack còn hoạt động và đường mạng cho phép, peer thường trả lời ACK. Nếu không nhận được phản hồi sau số lần thử và khoảng thời gian cấu hình, kernel có thể coi connection đã chết và thông báo lỗi cho ứng dụng ở lần I/O tiếp theo hoặc qua cơ chế socket tương ứng.

Các thông số thường gặp:

| Thông số | Ý nghĩa |
|---|---|
| Keepalive idle time | Thời gian socket không có traffic trước probe đầu tiên |
| Probe interval | Khoảng cách giữa các probe tiếp theo |
| Probe count | Số probe thất bại trước khi kernel kết luận connection không còn phản hồi |
| SO_KEEPALIVE | Bật/tắt TCP keepalive cho socket |

Keepalive thường chỉ hoạt động khi socket idle. Traffic TCP bình thường làm reset thời gian idle. Probe không phải payload nghiệp vụ và không kiểm tra response của ứng dụng.

### Ước lượng thời gian phát hiện

Một mô hình ước lượng đơn giản:

**Detection time ≈ idle time + probe interval × số probe**

Đây chỉ là phép tính gần đúng. Kernel có thể có quy tắc retransmission, scheduling và cách tính số lần thử riêng. Cần kiểm tra hệ điều hành thực tế và đo thời gian phát hiện trong môi trường triển khai.

Nếu idle time được đặt quá dài, ứng dụng có thể giữ connection hỏng trong thời gian dài. Nếu đặt quá ngắn, probe tạo traffic và có thể đóng nhầm connection trong mạng có độ trễ hoặc mất gói tạm thời.

### TCP keepalive không phải health check ứng dụng

TCP ACK có thể được kernel peer trả lời mà không cần process ứng dụng chạy. Vì vậy:

- TCP keepalive có thể phát hiện peer host/network không phản hồi.
- TCP keepalive không phát hiện chắc chắn ứng dụng bị deadlock.
- TCP keepalive không xác nhận request gần nhất đã được xử lý.
- TCP keepalive không kiểm tra database query hoặc service dependency có thể hoàn tất.
- TCP keepalive không thay thế read timeout, request deadline hoặc application heartbeat.

Nếu yêu cầu là biết service còn xử lý được công việc, cần một request kiểm tra ở tầng ứng dụng và xác nhận response đúng protocol.

## 3. Phân biệt TCP keepalive, HTTP keep-alive và heartbeat

Các thuật ngữ thường giống nhau nhưng có ý nghĩa khác nhau.

| Cơ chế | Tầng | Mục đích | Có xác nhận ứng dụng xử lý? |
|---|---|---|---|
| TCP keepalive | TCP/OS | Kiểm tra peer/network trên socket idle | Không |
| HTTP persistent connection/reuse | HTTP và client connection manager | Tái sử dụng TCP connection cho nhiều request | Không tự nó |
| HTTP/2 PING | HTTP/2 | Kiểm tra đường truyền và hoạt động của peer theo protocol | Có phản hồi protocol, nhưng không chứng minh mọi dependency khỏe |
| WebSocket Ping/Pong | WebSocket | Kiểm tra peer phản hồi control frame | Có phản hồi protocol |
| Application heartbeat | Tầng ứng dụng | Kiểm tra service hoặc session còn xử lý được thông điệp | Có, nếu peer thực thi logic heartbeat |
| JDBC validation | JDBC/driver/database | Kiểm tra connection có thể dùng cho thao tác database | Có phản hồi từ driver/database theo cơ chế validation |

### HTTP persistent connection

HTTP/1.1 thường cho phép persistent connection và client có thể gửi nhiều request trên cùng TCP connection theo protocol. HTTP connection reuse giúp giảm handshake và chi phí thiết lập kết nối.

Keep-Alive header hoặc cấu hình pool liên quan đến thời gian/điều kiện tái sử dụng connection; nó không đồng nghĩa bật TCP SO_KEEPALIVE. Một connection HTTP idle vẫn có thể bị proxy/server đóng mà client chưa biết cho đến lần request tiếp theo.

### HTTP/2 PING và WebSocket Ping/Pong

HTTP/2 PING là frame ở tầng HTTP/2. WebSocket Ping/Pong là control frame của WebSocket. Chúng giúp kiểm tra phản hồi ở tầng protocol, nhưng phạm vi health check phụ thuộc peer implementation.

Nếu một HTTP/2 connection có nhiều stream, lỗi connection có thể ảnh hưởng nhiều request đồng thời. Client cần xử lý connection failure và retry theo semantics của từng request.

### Application heartbeat

Application heartbeat có thể mang thông tin session, version, load hoặc trạng thái dependency. Nó có thể xác nhận process ứng dụng đang xử lý message. Tuy nhiên, nếu heartbeat chỉ được trả lời bởi một thread riêng, nó vẫn có thể thành công trong khi worker pool hoặc database đang bão hòa.

Thiết kế heartbeat cần chọn đúng thành phần muốn kiểm tra: TCP peer, protocol endpoint, event loop, worker pool hay dependency nghiệp vụ.

## 4. Bật TCP keepalive trong Java

Với java.net.Socket, có thể bật TCP keepalive bằng setKeepAlive(true):

~~~java
try (Socket socket = new Socket()) {
    socket.connect(
        new InetSocketAddress(host, port),
        2_000
    );

    socket.setKeepAlive(true);
    socket.setSoTimeout(3_000);

    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();

    sendRequest(output);
    Response response = readResponse(input);
    return response;
}
~~~

Ví dụ thể hiện các bước chính:

- connect timeout giới hạn thời gian thiết lập connection.
- setKeepAlive(true) bật TCP keepalive trên socket.
- setSoTimeout(3000) đặt timeout cho thao tác read trên InputStream.
- Socket được đóng khi try-with-resources kết thúc.

Đây là ví dụ minh họa; các hàm sendRequest/readResponse phụ thuộc protocol. Không giữ Socket sau khi method kết thúc nếu ownership không được chuyển cho component khác.

### Socket mặc định không tự bật keepalive

Không giả định mọi Java socket đều bật TCP keepalive. Hãy kiểm tra cấu hình thực tế và bật rõ ràng khi cần.

Keepalive interval/idle/count mặc định do OS quyết định nếu ứng dụng chỉ gọi setKeepAlive(true). Các giá trị mặc định có thể khác giữa Linux, Windows, macOS, kernel và cấu hình host.

### Tùy chọn TCP keepalive mở rộng

Một số JDK/platform hỗ trợ các tùy chọn mở rộng trong jdk.net.ExtendedSocketOptions, ví dụ:

- TCP_KEEPIDLE: thời gian idle trước probe đầu tiên.
- TCP_KEEPINTERVAL: khoảng cách giữa các probe.
- TCP_KEEPCOUNT: số probe trước khi kết luận lỗi.

Ví dụ trên JDK/platform hỗ trợ các option này:

~~~java
import jdk.net.ExtendedSocketOptions;

socket.setKeepAlive(true);
socket.setOption(ExtendedSocketOptions.TCP_KEEPIDLE, 60);
socket.setOption(ExtendedSocketOptions.TCP_KEEPINTERVAL, 10);
socket.setOption(ExtendedSocketOptions.TCP_KEEPCOUNT, 5);
~~~

Các giá trị minh họa tính bằng giây. API thuộc module jdk.net và hỗ trợ phụ thuộc JDK, OS và socket implementation. Ứng dụng modular có thể cần khai báo requires jdk.net. Nếu option không được hỗ trợ, lời gọi có thể thất bại; xử lý IOException hoặc UnsupportedOperationException theo chính sách cấu hình.

Không ép các giá trị trên mọi nền tảng. Hãy xác minh option được hỗ trợ và kiểm thử thời gian phát hiện thực tế.

## 5. Cấu hình keepalive ở hệ điều hành

Trên Linux, có thể đọc các giá trị TCP keepalive mặc định:

~~~bash
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Các tham số thường có nghĩa:

- tcp_keepalive_time: idle time trước probe đầu.
- tcp_keepalive_intvl: interval giữa probe.
- tcp_keepalive_probes: số probe trước khi bỏ connection.

Các giá trị sysctl là mặc định hệ thống cho socket sử dụng keepalive, trừ khi socket có option riêng ghi đè. Chúng không nhất thiết chỉ áp dụng cho một JVM.

Có thể xem cấu hình hiện tại trong container/host theo namespace và kernel. Đừng thay đổi sysctl toàn host chỉ để xử lý một connection pool trước khi xác định ảnh hưởng đến các service khác.

### Chọn thời gian phù hợp

Giả sử load balancer đóng connection idle sau 10 phút. Nếu client muốn giữ connection sống, chu kỳ probe hoặc heartbeat cần ngắn hơn ngưỡng idle đó với headroom đủ lớn. Nếu client không cần giữ connection, có thể để pool retire connection trước khi upstream đóng.

Không có một bộ giá trị keepalive đúng cho mọi hệ thống. Cần xem:

- Idle timeout của server.
- Idle timeout của proxy/load balancer/NAT.
- Network latency và packet loss.
- Yêu cầu phát hiện peer mất kết nối.
- Số lượng socket và traffic probe.
- Thời gian request deadline.
- Khả năng reconnect và retry.

## 6. Keepalive và timeout là các lớp bảo vệ khác nhau

Keepalive không thay thế timeout của thao tác. Một socket có thể chưa đủ idle để gửi probe nhưng request đã chờ quá deadline. Ngược lại, socket có keepalive nhưng ứng dụng không đọc/ghi, vẫn cần request timeout để giới hạn thời gian giữ công việc.

| Timeout | Kiểm soát điều gì | Ví dụ Java/cơ chế |
|---|---|---|
| Connect timeout | Thời gian thiết lập TCP connection | Socket.connect(address, timeout) |
| Read timeout | Thời gian chờ dữ liệu trong một lần read | Socket.setSoTimeout(ms) |
| Write deadline | Thời gian cho phép ghi dữ liệu hoàn tất | NIO non-blocking/selector hoặc client-specific timeout |
| Request deadline | Tổng thời gian cho toàn bộ request | Deadline truyền qua các tầng |
| Pool acquisition timeout | Thời gian chờ lấy connection từ pool | Pool configuration |
| Idle timeout | Thời gian connection không được sử dụng trước khi đóng | Pool/server/proxy policy |
| TCP keepalive | Thời gian phát hiện một số peer/network không phản hồi trên socket idle | SO_KEEPALIVE và OS options |

### Connect timeout

~~~java
try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(host, port), 2_000);
}
~~~

Timeout giới hạn thao tác connect theo API. Việc phân giải DNS tên host có thể diễn ra trước hoặc ngoài khoảng timeout của connect tùy resolver/runtime; nếu DNS cũng cần deadline, cần quản lý riêng.

Nếu connect thất bại, đóng socket chưa kết nối và xử lý retry theo policy. Không giữ object/socket lỗi trong pool.

### Read timeout

~~~java
socket.setSoTimeout(3_000);
int firstByte = socket.getInputStream().read();
~~~

SO_TIMEOUT áp dụng cho read từ InputStream của Socket. Nếu hết thời gian, read ném SocketTimeoutException; socket không tự động đóng chỉ vì timeout.

Read timeout thường áp dụng cho từng lần read, không phải tổng deadline của cả response. Một peer gửi từng byte trước khi mỗi timeout hết hạn có thể kéo dài operation vượt xa thời gian mong muốn. Dùng deadline tổng cho protocol/request.

Với SocketChannel, asynchronous channel hoặc framework networking, semantics timeout phụ thuộc API tương ứng; không giả định setSoTimeout kiểm soát mọi đường đọc qua channel.

### Write timeout

Classic java.net.Socket không cung cấp một SO_TIMEOUT tương đương cho write. Ghi có thể block khi send buffer đầy hoặc peer không đọc. Với yêu cầu write deadline, dùng API client/framework có write timeout, hoặc non-blocking SocketChannel kết hợp Selector/deadline. Đóng socket có thể giúp hủy I/O trong một số API, nhưng phải kiểm tra contract và xử lý kết quả ghi không xác định.

### Timeout không tự chứng minh request chưa được xử lý

Nếu client timeout sau khi đã gửi request, server có thể đã nhận và thực thi request nhưng response bị mất. Retry một thao tác không idempotent có thể tạo giao dịch trùng.

Dùng idempotency key, operation ID hoặc cơ chế deduplication khi cần retry request có side effect.

## 7. Các thuộc tính Socket không phải phép kiểm tra liveness

Một số method của Socket chỉ mô tả trạng thái local:

- isConnected(): socket đã từng kết nối thành công; không kiểm tra peer còn sống.
- isClosed(): socket đã bị đóng ở phía local.
- isInputShutdown(): input half của socket đã bị shutdown ở phía local.
- isOutputShutdown(): output half đã được shutdown ở phía local.

Một Socket có isConnected() == true và isClosed() == false vẫn có thể trỏ đến một connection đã stale. Chỉ thao tác I/O, protocol heartbeat hoặc cơ chế kiểm tra transport mới cung cấp thêm bằng chứng.

### TCP ESTABLISHED không bảo đảm ứng dụng hoạt động

Lệnh ss có thể hiển thị ESTABLISHED cho một socket mà ứng dụng không còn dùng được. Điều đó chỉ cho biết kernel vẫn giữ state TCP theo quan sát hiện tại.

Có thể xảy ra:

- Peer host còn sống nhưng application process đã deadlock.
- Network middlebox đã mất state nhưng client chưa phát hiện.
- Peer đã gửi FIN nhưng ứng dụng local chưa xử lý kịp.
- Connection vẫn established nhưng server không còn capacity xử lý request.

Không dùng một trạng thái TCP duy nhất để quyết định service health.

## 8. FIN, RST và các trạng thái TCP cần hiểu

Khi peer đóng kết nối một cách có trật tự, TCP gửi FIN. Phía nhận thường thấy read trả về -1 khi đã đọc hết dữ liệu trước FIN. Nếu peer reset connection, thao tác I/O có thể ném IOException/SocketException tùy thời điểm.

Một số trạng thái thường gặp:

| Trạng thái | Ý nghĩa khái quát | Điều cần kiểm tra |
|---|---|---|
| ESTABLISHED | TCP connection đang được kernel duy trì | Không đồng nghĩa ứng dụng peer khỏe |
| LISTEN | Socket đang chờ kết nối mới | Thường là listener có chủ đích |
| CLOSE_WAIT | Peer đã gửi FIN; local endpoint chưa đóng | Kiểm tra app có quên close socket không |
| FIN_WAIT1/FIN_WAIT2 | Local endpoint đang trong quá trình đóng | Kiểm tra close/shutdown và peer response |
| TIME_WAIT | Kernel giữ state sau khi đóng để xử lý segment trễ | Không đồng nghĩa process còn giữ FD |
| SYN_SENT | Đang chờ hoàn tất kết nối outbound | Kiểm tra connect timeout và network |
| SYN_RECV | Đang xử lý handshake phía server | Xem backlog và tải kết nối |

### Half-close

TCP hỗ trợ đóng một chiều. Peer có thể đóng hướng gửi dữ liệu nhưng vẫn tiếp tục nhận dữ liệu ở hướng còn lại. Khi InputStream.read() trả -1, không phải lúc nào toàn bộ socket đã mất khả năng ghi; điều đó phụ thuộc protocol và semantics ứng dụng.

Không coi EOF là một response hợp lệ nếu protocol đang chờ message. Cần phân biệt graceful shutdown, half-close và connection failure.

### CLOSE_WAIT và TIME_WAIT khác nhau

CLOSE_WAIT thường cho thấy peer đã đóng phía gửi và ứng dụng local vẫn chưa đóng socket của mình. Số lượng CLOSE_WAIT tăng kéo dài có thể gợi ý app không đóng socket hoặc worker không hoàn tất cleanup.

TIME_WAIT thường do kernel duy trì sau khi socket đã đóng. Nó không phải open descriptor của process. Đừng cộng TIME_WAIT vào số socket FD đang mở của JVM.

## 9. Application heartbeat và ping/pong

Nếu cần xác nhận ứng dụng peer còn xử lý được message, dùng heartbeat ở tầng protocol.

Một chu trình:

1. Client gửi ping có sequence hoặc nonce.
2. Server nhận ping ở application layer.
3. Server tạo pong tương ứng.
4. Client xác nhận pong khớp với ping đang chờ.
5. Client đo round-trip time và cập nhật last-success time.
6. Nếu quá deadline, client đánh dấu connection suspect và thực hiện policy.

Ví dụ pseudocode:

~~~java
long sentAt = System.nanoTime();
long nonce = nextNonce();

protocol.sendPing(nonce);

Pong pong = protocol.awaitPong(nonce, heartbeatTimeout);

long rttNanos = System.nanoTime() - sentAt;
recordHeartbeatRtt(rttNanos);
~~~

Các method protocol là abstraction minh họa, không phải API Java chuẩn. Implementation cần bảo đảm ping/pong được serialize đúng protocol và không cho phép nhiều heartbeat chồng lấn ngoài dự kiến.

### Chọn heartbeat interval và timeout

Heartbeat interval phải cân bằng:

- Idle timeout của NAT/proxy/load balancer.
- Mức độ nhanh cần phát hiện lỗi.
- Số lượng connection.
- Traffic nền vốn đã đủ để giữ connection active.
- Network latency và jitter.
- Khả năng server xử lý heartbeat khi tải cao.

Heartbeat timeout nên dựa trên latency distribution và SLO, không chỉ dựa vào một con số tùy ý. Có thể yêu cầu nhiều heartbeat liên tiếp thất bại trước khi đóng connection để giảm false positive do mất gói ngắn hạn.

### Tránh heartbeat storm

Nếu hàng chục nghìn connection cùng ping vào đúng một thời điểm, hệ thống có thể tạo spike CPU/network. Thêm jitter vào lịch heartbeat, giới hạn số ping outstanding và tránh gửi ping mới khi ping cũ chưa được xử lý.

Khi server đang overload, heartbeat cũng có thể bị trễ. Cần phân biệt peer chết với peer còn sống nhưng đang quá tải bằng metrics về queue, CPU và response latency.

## 10. Phát hiện stale connection trong connection pool

Connection pool thường giữ socket idle để tái sử dụng. Nhưng server, database, proxy hoặc load balancer có thể đóng connection sau một khoảng idle nhất định. Pool vẫn có thể giữ object Connection trong trạng thái local chưa biết nó đã chết.

Các chính sách thường dùng:

- Validation on borrow: kiểm tra connection khi lấy ra khỏi pool.
- Keepalive for idle connections: gửi validation/heartbeat định kỳ cho connection idle.
- Idle timeout: đóng connection không được dùng trong khoảng thời gian cấu hình.
- Max lifetime: retire connection sau lifetime tối đa.
- Connection validation after failure: loại connection lỗi và tạo connection mới.
- Leak detection: phát hiện connection được mượn quá lâu.

### Validation on borrow

Với JDBC, Connection.isValid(timeoutSeconds) có thể kiểm tra connection theo driver:

~~~java
try (Connection connection = dataSource.getConnection()) {
    if (!connection.isValid(2)) {
        throw new SQLException("Connection validation failed");
    }

    runQuery(connection);
}
~~~

Ví dụ minh họa; pool thường có cơ chế validation riêng. Không nhất thiết phải chạy validation thủ công trên mọi borrow nếu pool đã quản lý nó, vì validation query có thể tăng latency và tải database.

Validation có race: connection có thể hợp lệ lúc kiểm tra nhưng bị server đóng ngay sau đó. Code vẫn phải xử lý SQLException/connection reset khi sử dụng thật.

### Keepalive cho idle connection

Một số pool hỗ trợ gửi validation query hoặc ping cho connection đang idle. Mục tiêu là giữ connection qua idle timeout của hạ tầng hoặc phát hiện connection đã hỏng trước khi borrower nhận nó.

Keepalive interval nên nhỏ hơn idle timeout của upstream với headroom. Không cấu hình heartbeat quá dày làm tăng query/traffic và gây tải không cần thiết cho database.

### Max lifetime và idle timeout

Một chính sách phổ biến:

- maxLifetime ngắn hơn connection lifetime tối đa do database/proxy quy định.
- idleTimeout ngắn hơn idle timeout của hạ tầng nếu muốn pool chủ động retire.
- keepaliveTime đủ ngắn để giữ idle connection nếu cần tái sử dụng.
- Có jitter hoặc phân tán thời điểm retire để tránh đóng/reconnect hàng loạt.

Giá trị chính xác phụ thuộc pool implementation, server và proxy. Không dùng một con số cố định cho mọi hệ thống.

## 11. HTTP client và stale keep-alive connection

HTTP client có thể giữ connection trong pool sau khi response hoàn tất. Server hoặc proxy có thể đóng socket khi idle; client chỉ phát hiện khi gửi request tiếp theo.

Một client tốt thường có các chính sách:

- Evict idle connection sau một khoảng thời gian.
- Retire connection trước maximum lifetime của upstream.
- Validate hoặc kiểm tra trạng thái khi borrow nếu client hỗ trợ.
- Xử lý retry/reconnect khi socket stale.
- Giới hạn tổng connection và connection mỗi route/host.
- Đóng pool khi application owner shutdown.

Không tạo HTTP client mới cho từng request nếu client được thiết kế để tái sử dụng. Ngược lại, không giữ pool vô hạn nếu component owner đã kết thúc.

### HTTP/1.1 và HTTP/2

HTTP/1.1 client có thể reuse một connection cho request kế tiếp. Nếu server đóng idle socket, request tiếp theo có thể gặp EOF/reset.

HTTP/2 multiplex nhiều stream trên một connection. Một connection failure có thể làm nhiều stream bị lỗi cùng lúc. Client có thể thiết lập connection mới, nhưng cần phân biệt request đã được server xử lý hay chưa trước khi retry.

Một HTTP Keep-Alive timeout không phải bảo đảm rằng server sẽ giữ socket đúng thời gian đó. Client cần coi connection reuse là tối ưu hóa có thể thất bại và xử lý lỗi bình thường.

## 12. Heartbeat cho WebSocket và kết nối dài hạn

WebSocket là kết nối dài hạn, thường cần Ping/Pong để phát hiện peer hoặc đường truyền không còn phản hồi. Nếu ứng dụng chỉ gửi message khi có event, một kết nối idle có thể bị proxy đóng mà hai phía chưa biết.

Thiết kế cần:

- Ping interval nhỏ hơn idle timeout của proxy/NAT.
- Pong timeout đủ lớn cho network jitter.
- Theo dõi last ping và last pong.
- Giới hạn ping outstanding.
- Đóng connection khi policy xác định peer không phản hồi.
- Cleanup session và buffer khi connection đóng.
- Reconnect với backoff và jitter.
- Phân biệt lỗi transport với lỗi authentication/protocol.

Không gửi heartbeat sau khi connection đã vào trạng thái CLOSING/CLOSED. Khi reconnect, không tái sử dụng session state hoặc sequence nếu protocol yêu cầu handshake mới.

## 13. Xử lý lỗi khi connection không còn sử dụng được

Khi read/write thất bại hoặc heartbeat timeout:

1. Đánh dấu connection là suspect/closing để không cấp thêm request.
2. Ngừng gửi công việc mới lên connection đó.
3. Xác định request đang in-flight có thể hoàn tất hay đã ở trạng thái không xác định.
4. Hủy hoặc kết thúc các operation phụ thuộc connection theo contract.
5. Đóng socket/channel khi owner quyết định không thể tái sử dụng.
6. Trả/loại connection khỏi pool đúng cách.
7. Reconnect với backoff và jitter.
8. Chỉ retry operation an toàn hoặc có idempotency key.
9. Ghi nhận lỗi, thời gian phát hiện và thời gian phục hồi.

### Không retry mù quáng

Nếu client đã gửi request nhưng không nhận response, server có thể đã thực thi side effect. Retry có thể tạo giao dịch trùng.

Các cách bảo vệ:

- Idempotent HTTP methods hoặc nghiệp vụ idempotent.
- Idempotency key.
- Operation ID và deduplication ở server.
- Transaction ID.
- Query trạng thái operation trước khi gửi lại.
- Retry chỉ với lỗi và request type được xác định an toàn.

### Backoff và jitter

Khi nhiều connection cùng chết do proxy restart hoặc network outage, reconnect đồng thời có thể tạo connection storm. Dùng exponential backoff có giới hạn và jitter:

~~~text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Đặt maximum attempt hoặc chuyển sang circuit breaker/admission control khi dependency tiếp tục lỗi. Không retry vô hạn ở mọi tầng vì có thể nhân số request lên nhiều lần.

## 14. Chẩn đoán socket và connection trên Linux

### ss

Xem TCP sockets:

~~~bash
ss -tanp
~~~

Một số tùy chọn hữu ích:

- -t: TCP.
- -a: tất cả trạng thái socket.
- -n: không phân giải tên.
- -p: hiển thị process nếu có quyền.
- -o: timer/socket timer.
- -i: thông tin TCP nội bộ.

Xem chi tiết socket tới một peer:

~~~bash
ss -ti dst <IP>
~~~

Kết quả có thể giúp quan sát RTT, retransmission và timer tùy kernel. Không kết luận liveness chỉ từ ESTABLISHED.

### lsof

Liệt kê socket thuộc JVM:

~~~bash
lsof -nP -iTCP -p <PID>
~~~

Có thể đối chiếu local/remote address, port và trạng thái. lsof có overhead khi process có nhiều socket; dùng snapshot có giới hạn.

### Thread dump

~~~bash
jcmd <PID> Thread.print -l
~~~

Tìm worker đang chờ trong SocketInputStream, SocketDispatcher, channel read/write, driver hoặc HTTP client. Thread dump cho biết Java thread đang ở đâu; nó không tự xác nhận packet có đi qua network hay peer còn sống.

### Packet capture

Khi cần phân biệt packet loss, retransmission và peer response, có thể dùng tcpdump trong môi trường được phép:

~~~bash
tcpdump -i any host <IP> and port <PORT>
~~~

Packet capture có thể chứa payload nhạy cảm nếu không giới hạn filter/snapshot. Dùng filter cụ thể, thời gian ngắn và theo chính sách bảo mật. TLS làm payload khó đọc nhưng TCP flags, timing và retransmission vẫn có thể quan sát.

## 15. Theo dõi connection bằng metrics

Một dashboard hữu ích nên có các nhóm:

### Socket/transport

- Số socket open theo service và remote endpoint.
- Số connection ESTABLISHED, CLOSE_WAIT và SYN states.
- Connection creation/close rate.
- Connect timeout, reset và read timeout.
- TCP retransmission hoặc RTT nếu có telemetry OS.
- Connection age và idle age.

### Application heartbeat

- Last successful ping/pong.
- Heartbeat RTT p50/p95/p99.
- Missed heartbeat count.
- Heartbeat timeout count.
- Số connection suspect/closing.
- Reconnect success/failure rate.

### Connection pool

- Active/idle/pending/max.
- Acquisition wait time.
- Validation failure.
- Connection lifetime và idle duration.
- Connection leak detection.
- Connection creation rate.

### Request

- In-flight request theo connection/host.
- Request timeout và error rate.
- Retry count.
- Idempotency conflict/dedup count nếu có.
- p95/p99 latency.

Metric label cần ổn định như service, pool, host group và connection type. Không tạo label theo từng socket ID, request ID hoặc remote ephemeral port vì cardinality có thể tăng không giới hạn.

## 16. Phân biệt các triệu chứng thường gặp

| Triệu chứng | Khả năng | Bằng chứng cần tìm |
|---|---|---|
| Socket ESTABLISHED nhưng request đầu sau idle timeout | Stale connection bị proxy/server đóng | Lỗi read/write đầu tiên, upstream idle timeout |
| TCP keepalive probe thành công nhưng request vẫn treo | TCP stack còn trả ACK nhưng app không xử lý | Application heartbeat/worker queue/CPU |
| CLOSE_WAIT tăng kéo dài | App chưa đóng local socket sau FIN | Thread dump, ownership, close path |
| TIME_WAIT tăng sau reconnect burst | Nhiều connection được đóng ở tầng TCP | Không coi là open FD leak; xem connection churn |
| Pool idle nhiều, validation fail khi borrow | Upstream đóng idle connection | Pool idle timeout/keepalive/max lifetime |
| Heartbeat RTT tăng trước timeout | Network hoặc peer đang chậm | RTT, retransmission, server load |
| Nhiều request lỗi cùng một HTTP/2 connection | Một connection failure ảnh hưởng nhiều stream | GOAWAY/RST_STREAM/connection error |
| Reconnect tăng đột biến | Network/proxy/server restart hoặc retry storm | Backoff, deployment event, endpoint health |

## 17. Ví dụ: TCP keepalive và application heartbeat phục vụ hai mục tiêu

Giả sử một service giữ socket TCP lâu dài tới gateway.

- TCP keepalive được bật để kernel phát hiện peer/network không phản hồi sau một thời gian idle.
- Application heartbeat gửi ping/pong mỗi khoảng thời gian ngắn hơn idle timeout của gateway.
- Request deadline giới hạn thời gian một nghiệp vụ chờ response.
- Reconnect dùng exponential backoff và jitter.
- Socket bị đánh dấu suspect khi heartbeat vượt ngưỡng; request mới không dùng socket đó.
- Operation đã gửi nhưng chưa có response chỉ retry nếu idempotent hoặc có idempotency key.

~~~mermaid
flowchart TD
    A[Socket connected] --> B[Idle or exchange traffic]
    B --> C[TCP keepalive probe]
    B --> D[Application ping]
    C --> E{TCP peer responds?}
    D --> F{Pong received before deadline?}
    E -- No --> G[Transport failure]
    E -- Yes --> H[TCP peer reachable]
    F -- No --> I[Application connection suspect]
    F -- Yes --> J[Protocol peer responds]
    H --> K[Continue with request deadline]
    J --> K
    G --> L[Stop new work and close socket]
    I --> L
    L --> M[Reconnect with backoff and jitter]
~~~

Sơ đồ thể hiện hai lớp kiểm tra độc lập. TCP probe thành công không thay thế pong; pong thành công cũng không bảo đảm mọi dependency phía sau peer đều khỏe.

## 18. Quy trình chọn chính sách keepalive

1. Xác định loại connection: database, HTTP, WebSocket, raw TCP hay message broker.
2. Xác định idle timeout của server, proxy, NAT và load balancer.
3. Xác định yêu cầu phát hiện lỗi: transport hay application.
4. Chọn TCP keepalive nếu cần kiểm tra peer/network ở tầng TCP.
5. Chọn application heartbeat nếu cần xác nhận protocol/application response.
6. Đặt connect/read/write/request timeout phù hợp.
7. Cấu hình pool idle timeout và max lifetime theo giới hạn upstream.
8. Chọn validation-on-borrow hoặc idle keepalive theo latency và tải dependency.
9. Đặt backoff/jitter và retry policy an toàn.
10. Đo RTT, missed heartbeat, validation failure, connection age và reconnect.
11. Kiểm thử proxy idle close, peer restart, packet drop và app stall.
12. Xác minh socket cũ được đóng và pool không tích lũy stale connection.

Không bật mọi loại heartbeat trên mọi connection. Chọn cơ chế theo failure mode cần phát hiện và chi phí traffic/CPU mà hệ thống có thể chịu.

## 19. Kiểm thử kết nối không còn sử dụng được

Một bộ test nên bao gồm:

- Peer đóng graceful bằng FIN.
- Peer reset connection bằng RST.
- Peer process dừng đột ngột.
- Network drop packet nhưng không gửi FIN/RST.
- NAT/proxy đóng connection idle.
- Peer TCP stack còn sống nhưng application handler bị treo.
- Read timeout khi server không gửi response.
- Write deadline khi peer không đọc.
- Heartbeat response chậm hoặc mất.
- Connection pool cấp stale socket sau idle.
- Server restart khi nhiều request đang in-flight.
- Reconnect storm và backoff.
- Request timeout sau khi side effect có thể đã được thực thi.

Quan sát:

- Thời gian từ lỗi thực tế đến khi client phát hiện.
- Số connection suspect/stale được cấp cho caller.
- Số socket/FD sau khi connection được đóng.
- Số request bị retry và duplicate side effect.
- Pool active/idle/pending sau phục hồi.
- Heartbeat RTT và missed count.
- Worker còn chạy sau cancellation.
- Reconnect rate và thời gian phục hồi.

Không chỉ test rằng SocketException xuất hiện. Cần xác nhận connection được loại khỏi pool, resource được đóng và request được xử lý theo retry semantics.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi isConnected() là peer còn sống | Dùng lại socket stale | Dùng I/O, validation hoặc heartbeat |
| Coi TCP ESTABLISHED là app khỏe | Bỏ sót application deadlock | Application-level health response |
| Nghĩ HTTP Keep-Alive bật TCP keepalive | Cấu hình sai tầng | Phân biệt connection reuse và SO_KEEPALIVE |
| Chỉ bật SO_KEEPALIVE nhưng giữ OS timeout quá dài | Phát hiện lỗi chậm | Kiểm tra và cấu hình interval phù hợp |
| Heartbeat quá dày | Tăng traffic và CPU | Chọn interval, jitter và số outstanding |
| Timeout mỗi lần read được coi là request deadline | Slow peer có thể kéo dài operation | Deadline tổng cho request |
| Read timeout được coi là tự đóng socket | Socket stale còn trong pool | Loại bỏ/đóng theo policy |
| Validation thành công được coi là bảo đảm request kế tiếp thành công | Connection có thể chết ngay sau validation | Xử lý I/O failure bình thường |
| Retry mọi request sau timeout | Side effect bị thực hiện trùng | Idempotency key và retry policy |
| Retire toàn pool cùng thời điểm | Reconnect storm | Jitter và rolling lifetime |
| Đếm TIME_WAIT là open FD | Chẩn đoán sai leak | Đếm FD process riêng |
| Không đóng CLOSE_WAIT | Giữ socket/FD lâu dài | Cleanup socket trong mọi đường lỗi |

## 21. Checklist vận hành

- [ ] Đã phân biệt TCP keepalive với HTTP connection reuse.
- [ ] Đã xác định cần kiểm tra transport hay application health.
- [ ] SO_KEEPALIVE được bật rõ ràng khi cần.
- [ ] Đã xác minh keepalive defaults của OS/JDK triển khai.
- [ ] Tùy chọn TCP_KEEPIDLE/INTERVAL/COUNT chỉ dùng khi platform hỗ trợ.
- [ ] Connect timeout được cấu hình.
- [ ] Read timeout và request deadline được phân biệt.
- [ ] Write timeout/deadline có cơ chế phù hợp.
- [ ] Pool idle timeout và max lifetime phù hợp upstream timeout.
- [ ] Có validation/heartbeat cho idle connection nếu cần.
- [ ] Heartbeat có timeout, jitter và giới hạn ping outstanding.
- [ ] Không coi Socket.isConnected() hoặc TCP ESTABLISHED là liveness.
- [ ] CLOSE_WAIT và TIME_WAIT được diễn giải đúng.
- [ ] Connection lỗi được loại khỏi pool.
- [ ] Retry chỉ áp dụng cho thao tác an toàn hoặc có idempotency.
- [ ] Reconnect có backoff và jitter.
- [ ] Metrics theo dõi connection age, idle age, RTT, validation và reconnect.
- [ ] Shared client/pool chỉ được đóng bởi owner.
- [ ] Đã kiểm thử peer crash, network drop, idle close và application stall.

## Kết luận

TCP keepalive giúp kernel kiểm tra một số kết nối idle có còn phản hồi ở tầng TCP hay không. Nó không chứng minh application peer đang khỏe hoặc có thể xử lý request. HTTP persistent connection chỉ mô tả việc tái sử dụng connection; heartbeat ở tầng protocol/application mới cung cấp phản hồi ở mức cao hơn.

Trong Java, bật SO_KEEPALIVE bằng Socket.setKeepAlive(true), cấu hình connect/read timeout và deadline riêng cho request. Tùy chọn keepalive chi tiết phụ thuộc JDK/OS. Với connection pool, kết hợp idle timeout, max lifetime, validation hoặc keepalive phù hợp với timeout của server/proxy. Validation vẫn có race nên code phải xử lý lỗi khi sử dụng thật.

Khi connection không còn dùng được, ngừng cấp việc mới, loại socket khỏi pool, xử lý request in-flight theo semantics, đóng resource đúng owner và reconnect có backoff. Theo dõi heartbeat RTT, missed pong, pool state, socket state và reconnect rate giúp phân biệt network failure, stale connection và application stall. Cách quản lý này giữ socket hữu ích trong lifetime đã định và tránh để connection hỏng chiếm descriptor, thread hoặc connection slot trong production.

