# File descriptor, ephemeral port và trạng thái TCP TIME_WAIT

Một kết nối TCP tiêu thụ nhiều loại tài nguyên ở các lớp khác nhau. Trong process, socket thường được đại diện bởi một file descriptor trên Unix hoặc một socket handle trên Windows. Ở kernel, mỗi kết nối có trạng thái TCP, bộ đệm gửi/nhận và các cấu trúc quản lý giao thức. Khi client đóng kết nối, file descriptor có thể đã được giải phóng nhưng kernel vẫn giữ trạng thái TCP ở TIME_WAIT trong một khoảng thời gian.

Nếu ứng dụng tạo rồi đóng quá nhiều kết nối ngắn hạn, số kết nối TIME_WAIT và tốc độ cấp phát ephemeral port có thể tăng cao. Điều này có thể dẫn đến cạn cổng nguồn khả dụng cho một đích mạng, lỗi connect hoặc áp lực lên NAT. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần phân biệt vòng đời socket, file descriptor, ephemeral port và TCP state để chẩn đoán đúng loại tài nguyên đang bị giới hạn.

## 1. Một kết nối mạng tiêu thụ những tài nguyên nào?

Một kết nối TCP thường liên quan đến các tài nguyên sau:

- **Socket handle/file descriptor:** tham chiếu trong process tới socket do hệ điều hành quản lý.
- **TCP control block/state:** thông tin kernel theo dõi trạng thái handshake, sequence number, retransmission và đóng kết nối.
- **Ephemeral source port:** cổng tạm thời mà client thường dùng làm cổng nguồn cho kết nối outbound.
- **Send/receive buffer:** bộ đệm kernel cho dữ liệu gửi và nhận.
- **Network/NAT state:** trạng thái định tuyến hoặc ánh xạ địa chỉ/cổng nếu kết nối đi qua NAT, proxy hay load balancer.
- **Application resource:** object Socket, channel, connection pool entry, TLS session và các callback/task liên quan.

Các tài nguyên này có vòng đời liên quan nhưng không kết thúc cùng lúc. Ví dụ, close socket giải phóng handle của process, trong khi kernel có thể tiếp tục giữ TCP state ở TIME_WAIT. Ngược lại, một socket đang ở ESTABLISHED vẫn có thể bị ứng dụng giữ lâu vì connection pool hoặc callback chưa release.

## 2. File descriptor và socket handle

Trên Unix-like OS, file descriptor (FD) là một số nguyên nhỏ dùng làm chỉ mục trong bảng descriptor của process. File, pipe, socket, event descriptor và một số tài nguyên khác đều có thể được truy cập qua FD.

Trên Windows, socket được biểu diễn bằng SOCKET handle, còn file thường dùng HANDLE. Khái niệm và API không hoàn toàn giống POSIX file descriptor, dù ở tầng ứng dụng ta thường nói chung là handle.

Một TCP connection trong process thường cần một socket descriptor/handle. Với server, listener socket và mỗi accepted socket là các socket riêng. Một process có thể vì vậy giữ nhiều socket handle cùng lúc dù chỉ lắng nghe trên một port.

### Giới hạn descriptor

Trên Linux, có giới hạn theo process như RLIMIT_NOFILE và giới hạn tài nguyên file table ở cấp hệ thống. Khi vượt giới hạn theo process, thao tác mở file/socket có thể thất bại với EMFILE. Khi hệ thống hết file table toàn cục, có thể gặp ENFILE.

Trên Windows, giới hạn và quản lý socket handle khác với RLIMIT_NOFILE; cần theo dõi handle count và lỗi socket theo công cụ hệ điều hành.

Không nên lấy số connection làm số FD duy nhất của process. FD còn được dùng cho log file, file dữ liệu, pipe, event loop, thư viện, metrics exporter và nhiều resource khác. Hãy dành headroom cho những descriptor phát sinh trong lúc deploy, rotate log hoặc xử lý lỗi.

## 3. Vòng đời socket trong ứng dụng

Một client TCP thường đi qua các bước:

1. Tạo socket.
2. Gọi connect tới địa chỉ và port đích.
3. Trao đổi dữ liệu hai chiều.
4. Kết thúc giao tiếp hoặc quyết định tái sử dụng connection.
5. Đóng socket hoặc trả connection về pool.

Trong Java, một socket nên được quản lý bằng scope rõ ràng:

~~~java
try (Socket socket = new Socket()) {
    socket.connect(
            new InetSocketAddress(host, port),
            2_000
    );
    socket.setSoTimeout(5_000);

    try (InputStream input = socket.getInputStream();
         OutputStream output = socket.getOutputStream()) {
        output.write(requestBytes);
        output.flush();

        byte[] response = input.readNBytes(expectedLength);
        process(response);
    }
}
~~~

Ví dụ lược bỏ import và xử lý protocol. Timeout 2 giây áp dụng cho connect; SO_TIMEOUT 5 giây áp dụng cho thao tác đọc. Đây là hai giới hạn khác nhau. SO_TIMEOUT không tự giới hạn thời gian connect hoặc write.

Khi thoát khối try, stream và socket được đóng. Trong code thực tế, stream lấy từ socket thường được quản lý cùng vòng đời socket; không cần đóng socket nhiều lần qua nhiều owner khác nhau nếu hợp đồng API đã xác định một owner.

## 4. Close socket không có nghĩa TCP state biến mất ngay

Khi ứng dụng gọi close(), kernel bắt đầu quy trình đóng TCP. Hai endpoint trao đổi FIN/ACK hoặc có thể dùng RST tùy trạng thái và cách đóng. Kết nối không đơn giản biến mất khỏi kernel ngay tại thời điểm phương thức close() trả về.

Một số trạng thái quan trọng:

- **ESTABLISHED:** kết nối đang hoạt động.
- **FIN_WAIT_1 / FIN_WAIT_2:** endpoint đã bắt đầu đóng và chờ phản hồi tiếp theo.
- **CLOSE_WAIT:** endpoint đã nhận FIN từ peer nhưng ứng dụng local chưa đóng socket.
- **LAST_ACK:** endpoint local đã gửi FIN và chờ ACK cuối.
- **TIME_WAIT:** endpoint giữ trạng thái sau khi hoàn tất đóng chủ động theo TCP state machine.

Trạng thái cụ thể và thời gian tồn tại phụ thuộc tiến trình đóng, retransmission và implementation TCP của hệ điều hành.

## 5. TIME_WAIT là gì?

TIME_WAIT là trạng thái TCP được giữ ở endpoint thường thực hiện active close, tức endpoint gửi FIN để bắt đầu đóng kết nối trong quy trình thông thường. Trạng thái này giúp TCP:

- Cho phép retransmit ACK cuối nếu peer gửi lại FIN vì ACK trước đó bị mất.
- Chờ các segment cũ còn trễ trên mạng hết hiệu lực trước khi cùng tuple được tái sử dụng theo cách có thể gây nhầm lẫn.
- Bảo vệ tính đúng đắn của kết nối mới có thể dùng lại địa chỉ và port.

Theo mô hình TCP, thời gian TIME_WAIT thường được mô tả là 2MSL (hai lần Maximum Segment Lifetime). Thời lượng thực tế do implementation và cấu hình hệ điều hành quyết định; không nên giả định một con số cố định cho mọi OS.

TIME_WAIT là trạng thái TCP trong kernel. Nó không có nghĩa ứng dụng vẫn đang giữ socket descriptor mở. Process có thể đã đóng socket và FD đã được trả, trong khi kernel tiếp tục giữ TCP state.

## 6. Bên nào đi vào TIME_WAIT?

Trong quy trình đóng thông thường, endpoint chủ động gửi FIN đầu tiên thường đi vào TIME_WAIT sau khi hoàn tất trao đổi FIN/ACK. Endpoint nhận FIN trước thường đi qua CLOSE_WAIT, rồi LAST_ACK sau khi ứng dụng đóng socket.

Điều này giải thích vì sao client thường có nhiều TIME_WAIT khi client chủ động mở rồi đóng kết nối outbound. Tuy nhiên, server cũng có thể đi vào TIME_WAIT nếu server chủ động đóng trước. Trong trường hợp simultaneous close, cả hai phía có thể đi vào TIME_WAIT.

Không thể kết luận chỉ từ vai trò "client" hoặc "server". Cần xem endpoint nào thực hiện active close trong protocol thực tế.

### CLOSE_WAIT khác TIME_WAIT

CLOSE_WAIT thường đáng chú ý khi tăng liên tục trong process server. Nó cho biết peer đã gửi FIN nhưng ứng dụng local chưa đóng socket. Nguyên nhân có thể là code quên close, callback chưa hoàn tất hoặc connection pool không xử lý EOF/close đúng cách.

TIME_WAIT thường tồn tại sau khi socket đã đóng ở tầng ứng dụng. Vì vậy, tăng TIME_WAIT không tự động chứng minh FD leak; tăng CLOSE_WAIT mới thường gợi ý ứng dụng chưa hoàn tất đóng các socket đã nhận FIN.

## 7. Ephemeral port là gì?

Ephemeral port là cổng nguồn tạm thời mà hệ điều hành cấp cho client khi tạo kết nối outbound nếu ứng dụng không bind một local port cụ thể. Port này kết hợp với địa chỉ IP nguồn và thông tin peer để xác định TCP connection.

Một kết nối TCP thường được nhận diện bởi bộ bốn:

~~~text
source IP : source port
destination IP : destination port
~~~

Giao thức TCP cũng là một phần của định danh transport. Cùng một source port có thể xuất hiện trong các kết nối khác nhau nếu tuple đầy đủ khác nhau và các quy tắc bind/reuse của hệ điều hành cho phép. Do đó, không nên diễn giải ephemeral port như một pool toàn cục chỉ có thể cấp một lần cho mọi đích.

Với client gọi cùng một server liên tục, số kết nối mới và các tuple còn ở TIME_WAIT có thể làm giảm số source port có thể dùng ngay cho cùng đích.

## 8. Ephemeral port exhaustion

Ephemeral port exhaustion xảy ra khi hệ điều hành hoặc lớp NAT không còn tổ hợp địa chỉ/cổng nguồn khả dụng để tạo kết nối mới theo yêu cầu. Ứng dụng có thể gặp connect failure hoặc timeout dù server đích vẫn khỏe.

Các yếu tố ảnh hưởng:

- Kích thước dải ephemeral port của OS.
- Số địa chỉ IP nguồn mà client có thể sử dụng.
- Tốc độ tạo kết nối mới.
- Thời gian connection ở ESTABLISHED và TIME_WAIT.
- Số destination IP/port khác nhau.
- Chính sách port reuse của kernel.
- NAT gateway, container host hoặc proxy có thể có bảng port mapping riêng.
- Các kết nối đồng thời chưa đóng.

Đây thường là vấn đề churn và tuple availability, không nhất thiết là số FD của process đã chạm giới hạn. Một process có thể có FD count thấp nhưng vẫn không tạo được connection mới do ephemeral port hoặc NAT mapping bị cạn.

## 9. Ước lượng áp lực port từ connection churn

Một phép tính gần đúng để hình dung áp lực TIME_WAIT:

~~~text
potential TIME_WAIT tuples
    ~= new connections per second
       x average TIME_WAIT duration
~~~

Giả sử client tạo 250 kết nối mới mỗi giây tới cùng một đích, và trung bình mỗi tuple ở TIME_WAIT khoảng 60 giây:

~~~text
250 x 60 = 15,000 tuples
~~~

Nếu dải source port và các ràng buộc khác chỉ cho phép ít hơn số tuple cần dùng đồng thời cho đích đó, client có thể gặp áp lực cấp port.

Đây là ước lượng đơn giản, không phải công thức chính xác cho mọi kernel. Port allocation còn phụ thuộc source address, destination tuple, kết nối đang hoạt động, chính sách reuse và NAT. Dùng phép tính để phát hiện nguy cơ churn cao; xác minh bằng OS/network metrics trước khi kết luận exhaustion.

## 10. TIME_WAIT không phải lúc nào cũng là lỗi

Một lượng TIME_WAIT nhất định là bình thường khi ứng dụng mở và đóng TCP connection. TIME_WAIT là một phần của TCP để bảo vệ kết nối mới và xử lý segment trễ.

Cần điều tra khi có thêm bằng chứng:

- Số TIME_WAIT tăng nhanh và duy trì ở mức cao.
- Connect failure, timeout hoặc lỗi cấp port tăng cùng thời điểm.
- Client tạo connection mới cho từng request dù có thể reuse.
- NAT/proxy báo cạn port mapping.
- Throughput giảm trong khi connection creation rate tăng.
- Số destination tuple tập trung vào một vài endpoint.

Không đặt cảnh báo chỉ dựa trên một ngưỡng TIME_WAIT chung cho mọi service. Một batch job tạo nhiều connection trong thời gian ngắn có thể có TIME_WAIT cao nhưng không có lỗi. Cảnh báo nên kết hợp tỷ lệ lỗi connect, connection churn, port range và headroom.

## 11. Tái sử dụng connection bằng keep-alive và connection pool

Cách hiệu quả nhất để giảm connection churn thường là tái sử dụng connection thay vì tạo một TCP connection mới cho mỗi request.

Với HTTP, keep-alive cho phép nhiều request dùng lại một connection trong khi connection còn hợp lệ. Connection pool quản lý tập connection đang mở và phân phối chúng cho các request. Với HTTP/2, nhiều stream có thể multiplex trên một TCP connection, giảm nhu cầu mở nhiều connection cho cùng endpoint.

Không nên tạo HTTP client hoặc connection pool mới cho từng request. Hãy tái sử dụng client ở phạm vi service/application và quản lý lifecycle khi shutdown.

Các thông số cần quản lý trong pool:

- Maximum total connections và maximum per route/host.
- Idle timeout và maximum connection lifetime.
- Connection acquisition timeout.
- Connect timeout và read/response timeout.
- Số request đang chờ connection.
- Chính sách validate hoặc loại bỏ connection stale.
- Retry policy và idempotency.
- Cleanup connection idle và shutdown.

Pool quá nhỏ có thể làm request chờ lâu; pool quá lớn có thể làm server, NAT, FD và bộ nhớ chịu áp lực. Chọn kích thước theo năng lực downstream và concurrency thực tế.

## 12. Không nhầm connection pool với giới hạn task

Connection pool giới hạn số connection được giữ hoặc sử dụng đồng thời, nhưng không tự giới hạn số task đang chờ lấy connection. Hàng nghìn task có thể cùng chờ một pool nhỏ, giữ thread, request context và heap.

Cần đặt connection acquisition timeout và giới hạn admission/concurrency ở tầng ứng dụng nếu tải có thể tăng không kiểm soát. Theo dõi:

- Active connections.
- Idle connections.
- Pending/acquiring requests.
- Acquire wait time p50/p95/p99.
- Acquire timeout và connection creation failure.
- Connection hold duration.
- Request latency và downstream error rate.

Nếu pending tăng trong khi active luôn ở maximum, pool có thể đã bão hòa. Tăng maximum connection chỉ hợp lý khi database/service đích có đủ capacity.

## 13. CLOSE_WAIT, FIN_WAIT và TIME_WAIT trong chẩn đoán

Các TCP state cung cấp gợi ý về tiến trình đóng:

| State | Ý nghĩa tổng quát | Hướng điều tra |
|---|---|---|
| ESTABLISHED | Connection đang hoạt động | Pool usage, request lifetime, idle keep-alive |
| CLOSE_WAIT | Peer đã gửi FIN; local app chưa đóng | Leak hoặc callback/consumer chưa release |
| FIN_WAIT_1 | Local đã gửi FIN và chờ ACK/FIN | Peer/network response, close progress |
| FIN_WAIT_2 | Local đã nhận ACK cho FIN, chờ peer FIN | Peer chưa đóng; kiểm tra protocol/lifetime |
| LAST_ACK | Local đã gửi FIN, chờ ACK cuối | Network/peer behavior |
| TIME_WAIT | TCP giữ state sau active close | Connection churn, ephemeral port và NAT |

Tên state là góc nhìn của endpoint đang quan sát. Cần biết đang xem client hay server, local/remote address và hướng đóng để giải thích đúng.

Một số TIME_WAIT bình thường; CLOSE_WAIT tăng liên tục trong một process thường cần được kiểm tra sớm vì ứng dụng có thể chưa close socket.

## 14. Quan sát trên Linux

Các lệnh thường dùng:

~~~bash
# Tổng quan TCP socket states
ss -s

# Liệt kê các socket TIME_WAIT
ss -tan state time-wait

# Đếm TIME_WAIT
ss -tan state time-wait | wc -l

# Xem các kết nối CLOSE_WAIT
ss -tan state close-wait

# Dải ephemeral port được cấu hình
cat /proc/sys/net/ipv4/ip_local_port_range

# Giới hạn descriptor của process
cat /proc/<pid>/limits

# Liệt kê descriptor đang mở của process
ls /proc/<pid>/fd | wc -l

# Chi tiết socket/file của process (nếu có lsof)
lsof -nP -p <pid>
~~~

ss cho biết TCP state ở network stack. /proc/<pid>/fd và lsof cho biết handle/descriptor process đang giữ. Một socket TIME_WAIT thường không còn xuất hiện như FD mở của process đã close socket.

Khi kiểm tra container, chạy lệnh trong đúng network namespace hoặc kiểm tra host namespace tương ứng. Container có thể chia sẻ network namespace với pod hoặc đi qua SNAT trên node; số port khả dụng ở host/NAT có thể khác số port nhìn thấy bên trong container.

## 15. Quan sát trên Windows

Trên Windows, có thể xem TCP state và dynamic port range bằng PowerShell:

~~~powershell
# Đếm các kết nối TIME_WAIT
Get-NetTCPConnection -State TimeWait | Measure-Object

# Liệt kê kết nối theo trạng thái
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State CloseWait

# Xem kết nối thuộc process đang chạy
Get-NetTCPConnection -OwningProcess 1234

# Xem dynamic TCP port range
netsh int ipv4 show dynamicport tcp

# Tổng quan socket và PID
netstat -ano
~~~

Thay PID ví dụ bằng process cần kiểm tra. Sau khi socket đóng, TIME_WAIT entry có thể không còn gắn với process owner như một handle đang mở. Dùng thêm process handle count và công cụ theo dõi handle để kiểm tra tài nguyên của ứng dụng.

Windows và Linux có dải port, cách quản lý và thời gian giữ state khác nhau. Không sao chép giá trị cấu hình từ một OS sang OS khác mà không kiểm tra tài liệu và đo thực tế.

## 16. Phân biệt FD exhaustion, ephemeral port exhaustion và NAT exhaustion

Ba vấn đề có biểu hiện connect failure nhưng nguyên nhân khác nhau:

| Loại giới hạn | Tài nguyên cạn | Dấu hiệu gợi ý |
|---|---|---|
| FD/handle exhaustion | Descriptor hoặc socket handle trong process/hệ thống | EMFILE, ENFILE, open handle tăng liên tục |
| Ephemeral port exhaustion | Source port/tuple khả dụng ở host/network namespace | Connect lỗi khi churn cao, TIME_WAIT nhiều theo đích |
| NAT port exhaustion | Port mapping trong NAT/proxy/gateway | Một node hoặc subnet lỗi outbound, gateway báo hết mapping |

Không nên kết luận ephemeral port exhaustion chỉ vì TIME_WAIT cao. Kiểm tra dải port, địa chỉ nguồn, remote endpoint, lỗi connect và NAT telemetry.

Một process có thể gặp cả ba vấn đề cùng lúc: leak socket làm FD tăng, tạo connection mới liên tục làm TIME_WAIT tăng, và NAT gateway cạn mapping do nhiều replica dùng chung địa chỉ nguồn.

## 17. Tại sao tăng ephemeral port range không phải cách sửa đầu tiên?

Mở rộng dải ephemeral port có thể tăng số source port khả dụng trong một số môi trường. Nhưng đây là thay đổi cấu hình hệ điều hành và không sửa nguyên nhân tạo quá nhiều kết nối mới.

Trước khi thay đổi, hãy:

1. Xác nhận lỗi thật sự là port allocation exhaustion.
2. Đo connection creation rate và TIME_WAIT theo destination.
3. Kiểm tra connection reuse, keep-alive và pool.
4. Kiểm tra số source IP và NAT port mapping.
5. Xác minh dải port hiện tại và các port bị ứng dụng bind cố định.
6. Đánh giá tác động tới firewall, NAT, load balancer và policy mạng.
7. Thử thay đổi trong môi trường staging và theo dõi sau rollout.

Không chỉnh thời gian TIME_WAIT hoặc bật các kernel reuse option chỉ để làm số TIME_WAIT giảm. Những tùy chọn này có semantics và rủi ro riêng theo kernel; dùng sai có thể ảnh hưởng an toàn của TCP tuple reuse. Ưu tiên giảm connection churn bằng reuse và pool.

## 18. SO_REUSEADDR không phải nút xóa TIME_WAIT

SO_REUSEADDR ảnh hưởng quy tắc bind/reuse địa chỉ và port theo semantics của hệ điều hành. Nó thường hữu ích cho một số trường hợp server restart hoặc bind listener, nhưng không có nghĩa mọi TIME_WAIT có thể bị bỏ qua và không phải giải pháp phổ quát cho ephemeral port exhaustion của client.

SO_REUSEPORT có mục đích khác trên những hệ điều hành hỗ trợ, thường liên quan tới nhiều socket bind cùng địa chỉ/port để phân phối traffic. Không nhầm hai tùy chọn này với việc tái sử dụng connection TCP đã đóng.

Với ứng dụng Java, các socket option có thể được đặt qua API phù hợp như ServerSocket hoặc StandardSocketOptions cho channel. Cần đọc contract của API và test trên OS đích. Không bật option chỉ vì thấy TIME_WAIT nhiều.

## 19. Connection churn, TLS và chi phí CPU

Mỗi kết nối TCP mới có chi phí:

- TCP handshake.
- TLS handshake nếu dùng HTTPS/TLS.
- DNS resolution nếu cache chưa có hoặc hết hạn.
- Cấp phát socket, buffer và object ứng dụng.
- Authentication/session setup ở tầng protocol.
- Connection tracking ở firewall/NAT.
- Close và TCP state cleanup.

Tạo connection mới cho từng request làm tăng CPU, latency và số tuple cần cấp phát. Với TLS, handshake còn có thể tiêu thụ CPU đáng kể; session resumption giảm một phần chi phí nhưng không thay thế reuse connection.

Connection pooling giúp giảm churn, nhưng phải loại bỏ connection stale đúng cách và không giữ connection idle quá lâu nếu server/network có idle timeout ngắn. Client và server nên có timeout/lifetime tương thích để tránh request đầu tiên sau idle bị lỗi.

## 20. Tính ngân sách socket và connection

Một service cần ngân sách cho socket theo từng loại:

- Inbound listener socket.
- Inbound accepted connections.
- Outbound connections tới database, cache, HTTP service và message broker.
- Connection pool idle và active.
- DNS, telemetry, health check và control plane.
- Socket tạm thời khi reconnect hoặc retry.

Một cách lập ngân sách đơn giản:

~~~text
process socket budget
    = inbound active
    + outbound pool maximums
    + transient/retry headroom
    + control/health connections
~~~

FD budget tổng cần cộng thêm file log, data file, pipe và descriptor khác. Đừng cấu hình tổng pool maximum bằng đúng FD limit; cần chừa headroom cho spike, deployment và lỗi.

Ở tầng host/NAT, cần cộng tải của mọi process/container dùng chung source IP hoặc gateway. Một replica riêng lẻ có thể nằm trong giới hạn nhưng tổng nhiều replica có thể làm NAT port mapping cạn.

## 21. Retry có thể làm connection churn tệ hơn

Khi connect thất bại hoặc request timeout, retry ngay lập tức có thể tạo thêm connection mới và làm áp lực tăng. Nếu downstream đang quá tải, retry đồng loạt còn tạo retry storm.

Thiết kế retry nên có:

- Exponential backoff và jitter.
- Số lần retry tối đa.
- Deadline tổng cho request.
- Chỉ retry thao tác có semantics an toàn hoặc idempotent.
- Circuit breaker hoặc load shedding khi dependency lỗi kéo dài.
- Giới hạn concurrency của reconnect.
- Metric retry count và connection creation rate.

Không retry connect vô hạn trong vòng lặp sát nhau. Khi port hoặc NAT mapping đang cạn, retry nhanh làm tình hình tệ hơn.

## 22. Theo dõi metric và cảnh báo

Một dashboard socket/network resource có thể bao gồm:

| Metric | Loại | Mục đích |
|---|---|---|
| open_socket_handles | Gauge | Socket handle process đang giữ |
| open_file_descriptors | Gauge | Tổng descriptor của process |
| tcp_established | Gauge | Số kết nối ESTABLISHED |
| tcp_time_wait | Gauge | Số entry TIME_WAIT quan sát được |
| tcp_close_wait | Gauge | Số kết nối peer đã đóng nhưng local chưa close |
| outbound_connect_total | Counter | Số lần tạo kết nối outbound |
| outbound_connect_failure_total | Counter | Lỗi tạo kết nối |
| connect_duration_seconds | Histogram | Thời gian connect |
| connection_pool_active/idle/pending | Gauge | Mức sử dụng pool |
| connection_acquire_wait_seconds | Histogram | Thời gian chờ connection |
| connection_reuse_total | Counter | Số request dùng lại connection |
| retry_total | Counter | Số lần retry |

Nhãn nên có cardinality thấp như service, pool name, protocol và destination group. Tránh đưa full URL, request ID, client IP động hoặc ephemeral port vào label. Các chi tiết cần điều tra nên nằm trong log/trace có kiểm soát.

Cảnh báo có ích khi:

- FD/handle tăng liên tục và tiến gần limit.
- CLOSE_WAIT tăng và không giảm sau khi traffic hạ.
- TIME_WAIT tăng cùng connect failure hoặc NAT exhaustion.
- Connection pool pending và acquire timeout tăng.
- Connection creation rate tăng trong khi connection reuse giảm.
- Connect latency hoặc downstream error rate tăng đột biến.
- Số established connection vượt ngân sách đã định.

## 23. Quy trình điều tra sự cố kết nối

1. **Xác định triệu chứng:** lỗi connect, timeout, request chậm, FD limit hay NAT alert.
2. **Đo FD/handle:** xem process đang giữ bao nhiêu descriptor và giới hạn tương ứng.
3. **Đếm TCP state:** ESTABLISHED, CLOSE_WAIT, FIN_WAIT và TIME_WAIT.
4. **Xác định endpoint:** phân nhóm theo local/remote IP và port, đặc biệt các đích có churn cao.
5. **Kiểm tra pool:** active, idle, pending, acquire wait và reuse ratio.
6. **Kiểm tra ephemeral range:** đọc cấu hình OS và đối chiếu với số tuple cần dùng.
7. **Kiểm tra NAT/proxy:** xác minh port mapping và lỗi ở gateway.
8. **Đối chiếu thời gian:** connect rate, TIME_WAIT, retry và request latency trên cùng timeline.
9. **Tìm nguyên nhân ứng dụng:** socket không close, tạo client theo request, pool không reuse hoặc timeout không hợp lý.
10. **Khôi phục có kiểm soát:** giảm churn, giới hạn retry/concurrency và theo dõi port/FD headroom.

Đừng chỉ restart process khi thấy nhiều TIME_WAIT. Restart có thể giải phóng FD của process nhưng không nhất thiết làm biến mất ngay các TCP state còn được kernel hoặc NAT giữ. Nếu nguyên nhân là connection churn, ứng dụng có thể tái tạo vấn đề ngay sau khi khởi động.

## 24. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo TCP connection mới cho từng request | Tăng handshake, TIME_WAIT và port churn | Dùng keep-alive và connection pool |
| Tạo HTTP client/pool mới cho mỗi request | Mất khả năng reuse connection | Tái sử dụng client theo vòng đời service |
| Nghĩ TIME_WAIT là FD leak | Điều tra nhầm tài nguyên | Đo FD và TCP state riêng |
| Bỏ qua CLOSE_WAIT tăng cao | Socket local có thể chưa được đóng | Tìm owner và cleanup path |
| Dùng SO_REUSEADDR để xử lý mọi port exhaustion | Không sửa connection churn hoặc NAT limit | Xác minh nguyên nhân và dùng reuse/pool |
| Retry connect liên tục | Tăng tải và churn khi downstream lỗi | Backoff, jitter, deadline và retry budget |
| Pool không có acquisition timeout | Task chờ vô hạn và giữ heap/thread | Đặt timeout và admission control |
| Pool maximum vượt capacity downstream | Làm server/database quá tải | Chọn limit theo ngân sách dependency |
| Chỉ theo dõi số TIME_WAIT | Báo động sai hoặc bỏ sót lỗi thật | Ghép connect failure, port range, NAT và churn |
| Coi close() làm TCP state biến mất ngay | Hiểu sai vòng đời kernel | Phân biệt FD close và TCP state transition |

## 25. Checklist review

- [ ] Đã phân biệt FD/handle với TCP state trong kernel.
- [ ] Đã xác định socket nào inbound, outbound và socket nào được pool giữ.
- [ ] Mọi socket/stream/channel có owner và cleanup rõ ràng.
- [ ] Connect timeout, read timeout và request deadline được cấu hình riêng.
- [ ] Đã hiểu endpoint nào active close và vì sao có TIME_WAIT.
- [ ] TIME_WAIT không bị nhầm với CLOSE_WAIT hoặc FD leak.
- [ ] Có keep-alive/connection reuse thay vì tạo connection cho từng request.
- [ ] Pool có giới hạn total/per destination, idle/lifetime và acquisition timeout.
- [ ] Đã tính ngân sách FD và socket cùng headroom.
- [ ] Đã kiểm tra ephemeral port range và NAT mapping khi có connect failure.
- [ ] Retry có backoff, jitter, deadline và giới hạn concurrency.
- [ ] Không dùng SO_REUSEADDR hoặc kernel tuning như cách chữa mặc định.
- [ ] Có metric cho FD, TCP states, connect rate, failure, pool pending và reuse.
- [ ] Đã kiểm thử trên đúng OS, container network và NAT path production.

File descriptor, ephemeral port và TIME_WAIT thuộc các lớp tài nguyên khác nhau. Đóng socket giải phóng handle của process, nhưng kernel có thể tiếp tục giữ TCP state; TIME_WAIT thường xuất hiện ở endpoint active close để bảo vệ TCP, còn CLOSE_WAIT kéo dài thường gợi ý ứng dụng chưa đóng socket. Muốn tránh cạn port và giảm chi phí kết nối, hãy quản lý socket lifetime rõ ràng, tái sử dụng connection, đặt giới hạn pool và đo đồng thời FD, TCP state, connect failure cùng NAT capacity.

