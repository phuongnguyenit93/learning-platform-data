# Connection refused, connect timeout và network unreachable

Khi một Netty client không thể mở kết nối TCP, ba lỗi thường gặp là **Connection refused**, **connect timeout** và **Network is unreachable**. Cả ba đều khiến **Bootstrap.connect(...)** thất bại, nhưng chúng mô tả những điểm khác nhau trên đường đi của gói tin. Chẩn đoán đúng giúp xác định nên kiểm tra tiến trình server, cổng lắng nghe, tuyến mạng hay chính sách firewall.

Trong bài này, ta dùng TCP client với **NioSocketChannel** làm ví dụ. Các nguyên tắc cũng áp dụng cho transport TCP khác của Netty; tên exception cụ thể có thể thay đổi theo hệ điều hành, resolver và transport đang sử dụng.

## 1. Kết nối TCP thất bại ở giai đoạn nào?

Một kết nối TCP mới thường đi qua các bước sau:

1. Client xác định địa chỉ đích. Nếu dùng hostname, hostname cần được phân giải thành địa chỉ IP.
2. Hệ điều hành chọn interface và route để gửi gói SYN đến địa chỉ IP và cổng đích.
3. Server hoặc thiết bị mạng trên đường đi xử lý SYN.
4. Nếu server chấp nhận, nó trả SYN-ACK; client trả ACK và kết nối TCP được thiết lập.
5. Sau khi TCP kết nối thành công, ứng dụng mới tiếp tục trao đổi giao thức, chẳng hạn TLS handshake rồi đến giao thức nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant C as Netty client
    participant OS as Network stack / route
    participant S as Server hoặc firewall
    C->>OS: connect(host, port)
    OS->>S: TCP SYN
    alt Không có route hợp lệ
        OS-->>C: Network unreachable
    else Đích từ chối kết nối
        S-->>OS: TCP RST hoặc reject
        OS-->>C: Connection refused
    else Không nhận được phản hồi kịp thời
        Note over OS,S: SYN hoặc phản hồi bị drop / thất lạc
        OS-->>C: Connect timeout
    else Server chấp nhận
        S-->>OS: SYN-ACK
        OS->>S: ACK
        OS-->>C: TCP connected
        C->>S: TLS handshake / dữ liệu ứng dụng
    end
~~~

Sơ đồ thể hiện cách phân biệt phổ biến. Trong thực tế, firewall có thể chủ động reject hoặc âm thầm drop gói tin; thiết bị mạng cũng có thể trả ICMP unreachable. Vì vậy, hãy kết hợp exception, thời gian thất bại và kiểm tra từ đúng môi trường chạy client thay vì chỉ dựa vào một dòng log.

## 2. Phân biệt ba lỗi

| Dấu hiệu | Ý nghĩa ở tầng mạng | Exception thường gặp | Nguyên nhân thường gặp |
|---|---|---|---|
| **Connection refused** | Địa chỉ đích có thể tiếp cận, nhưng kết nối đến cổng bị từ chối; TCP thường nhận RST hoặc firewall chủ động reject | java.net.ConnectException với thông báo chứa Connection refused; Netty có thể bọc exception trong exception khác | Không có tiến trình lắng nghe ở cổng đó, sai cổng, server chỉ bind vào loopback/interface khác, service chưa sẵn sàng, firewall reject |
| **connect timeout** | Client gửi yêu cầu kết nối nhưng không nhận được kết quả handshake trước thời hạn chờ | io.netty.channel.ConnectTimeoutException hoặc exception timeout của transport/hệ điều hành | Firewall hoặc network policy drop gói, route một chiều, IP đích không phản hồi, server quá tải, SYN backlog hoặc timeout cấu hình quá ngắn |
| **Network is unreachable** | Network stack không tìm được đường đi phù hợp hoặc nhận được thông báo mạng không thể tới | java.net.NoRouteToHostException hoặc thông báo lỗi mạng tương đương | Thiếu route, interface/VPN chưa hoạt động, sai subnet, policy routing, cấu hình mạng container hoặc IPv4/IPv6 không phù hợp |

### 2.1. Connection refused

Lỗi này thường xuất hiện nhanh. Client đã thử mở kết nối đến một địa chỉ và cổng, nhưng đầu bên kia hoặc một thiết bị trung gian từ chối. Trường hợp điển hình là server chưa chạy hoặc không lắng nghe trên cổng mà client đang gọi.

Ví dụ server chỉ lắng nghe ở **127.0.0.1:9000**, trong khi client kết nối đến IP LAN **192.168.1.20:9000**. Kết nối qua loopback trên chính server có thể thành công, nhưng máy khác không thể kết nối vào socket chỉ bind loopback. Tương tự, server có thể lắng nghe cổng **9001** trong khi client cấu hình **9000**.

Hãy kiểm tra tiến trình server, địa chỉ bind và cổng thực tế. Nếu chạy trong container, cần kiểm tra cả cổng bên trong container lẫn port publishing hoặc service mapping ở host/orchestrator. Một cổng được mở trong container không tự động có nghĩa là cổng đó được công bố ra mạng bên ngoài.

Connection refused cũng có thể là hành vi chủ động của firewall hoặc proxy. Do đó, nếu chắc chắn server đang listen đúng địa chỉ và cổng, hãy kiểm tra rule reject trên host, security group, network policy và thiết bị trung gian.

### 2.2. connect timeout

Timeout thường có nghĩa là client không nhận được phản hồi hoàn tất TCP handshake trong thời gian cho phép. Một firewall âm thầm drop SYN, route không đối xứng hoặc server không phản hồi có thể tạo ra biểu hiện này. Một timeout quá ngắn so với độ trễ mạng cũng có thể khiến kết nối hợp lệ bị xem là thất bại.

Timeout không chứng minh server đã nhận được SYN. Gói tin có thể bị chặn trước khi tới server. Ngược lại, server có thể nhận SYN nhưng SYN-ACK bị chặn trên đường về. Vì vậy, hãy so sánh log ở client, server và firewall nếu có thể.

Trong Netty, **ChannelOption.CONNECT_TIMEOUT_MILLIS** giới hạn thời gian chờ cho thao tác thiết lập kết nối. Nó không phải thời hạn cho một request sau khi TCP đã kết nối. Nếu kết nối thành công nhưng ứng dụng không nhận được phản hồi, cần xem xét timeout ở tầng giao thức, deadline của request hoặc **ReadTimeoutHandler** tùy thiết kế.

### 2.3. Network is unreachable

Lỗi này hướng sự chú ý đến route và cấu hình mạng của máy chạy client. Ví dụ, container không có default route, VPN chưa cài route đến mạng nội bộ, interface bị down hoặc subnet đích không nằm trong bất kỳ route hợp lệ nào.

Nếu hostname phân giải ra cả IPv4 và IPv6, hãy kiểm tra địa chỉ mà client thực sự đang kết nối. Một route IPv6 thiếu có thể làm một lần kết nối thất bại dù đường IPv4 hoạt động, hoặc ngược lại. Kiểm tra cả DNS, địa chỉ được chọn và route tương ứng trước khi kết luận server không hoạt động.

Thông báo **No route to host** và **Network is unreachable** có thể được ánh xạ khác nhau tùy hệ điều hành. Hãy giữ nguyên exception gốc và thông báo của hệ điều hành trong log để phục vụ chẩn đoán.

## 3. Loại trừ các lỗi ở giai đoạn khác

Không phải mọi lỗi xảy ra quanh thao tác connect đều thuộc ba nhóm trên:

- **UnknownHostException** thường cho biết hostname không phân giải được. Kiểm tra DNS, tên service, search domain và resolver của môi trường chạy client.
- **UnresolvedAddressException** có thể xuất hiện khi địa chỉ chưa được phân giải trước khi transport sử dụng nó. Kiểm tra cách tạo SocketAddress và resolver của Netty.
- Lỗi **TLS handshake** xảy ra sau khi TCP đã kết nối. Với Netty, kiểm tra **SslHandler.handshakeFuture()** và chứng thư, hostname verification, trust store, protocol hoặc cipher suite.
- **ReadTimeoutException** thường liên quan đến việc không nhận được dữ liệu trong khoảng thời gian quy định sau khi channel đã hoạt động. Nó khác với timeout thiết lập TCP.
- Lỗi đóng kết nối hoặc reset sau khi kết nối thành công cần được chẩn đoán ở giai đoạn truyền dữ liệu, chẳng hạn server restart, peer đóng socket, idle timeout hoặc lỗi giao thức.

Phân biệt giai đoạn giúp tránh thay đổi **CONNECT_TIMEOUT_MILLIS** để xử lý một lỗi TLS hoặc request timeout vốn không liên quan đến TCP connect.

## 4. Quy trình chẩn đoán từ ngoài vào trong

Thực hiện kiểm tra từ đúng máy, container, pod hoặc network namespace đang chạy Netty client. Một phép thử thành công trên laptop của lập trình viên không chứng minh rằng container production có cùng DNS, route hoặc firewall policy.

### Bước 1: Xác nhận endpoint

Ghi lại hostname, port, scheme/giao thức, địa chỉ IP sau phân giải và cấu hình môi trường đang được áp dụng. Kiểm tra biến môi trường, file cấu hình, service discovery và cấu hình theo profile để loại trừ trường hợp ứng dụng đang dùng endpoint cũ.

Nếu hostname trả về nhiều địa chỉ, thử từng địa chỉ phù hợp và ghi nhận địa chỉ nào thành công. Không thay hostname bằng IP cố định như một cách sửa lâu dài nếu hệ thống phụ thuộc vào DNS hoặc service discovery.

### Bước 2: Kiểm tra server có listen đúng địa chỉ và cổng

Trên Linux, có thể dùng:

~~~bash
ss -lntp
ss -lntp 'sport = :9000'
~~~

Trên Windows, dùng PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 9000
~~~

Đối chiếu địa chỉ local với địa chỉ mà client truy cập. **127.0.0.1** hoặc **::1** chỉ phục vụ loopback tương ứng; **0.0.0.0** và **::** thường biểu thị bind trên các interface tương ứng, nhưng hành vi IPv4/IPv6 còn phụ thuộc cấu hình hệ điều hành. Xác minh port mapping nếu server chạy trong container.

### Bước 3: Thử TCP từ đúng môi trường client

Trên Linux hoặc môi trường có netcat:

~~~bash
nc -vz -w 3 example.internal 9000
~~~

Trên Windows:

~~~powershell
Test-NetConnection -ComputerName example.internal -Port 9000 -InformationLevel Detailed
~~~

Các lệnh này kiểm tra khả năng mở TCP connection độc lập với pipeline xử lý dữ liệu của ứng dụng. Nếu lệnh cũng thất bại, tập trung vào DNS, route, firewall, port mapping và listener. Nếu lệnh thành công nhưng Netty thất bại, so sánh hostname/IP được chọn, proxy hoặc resolver, thời điểm thử, network namespace và cấu hình transport của ứng dụng.

**ping** chỉ kiểm tra ICMP echo nếu mạng cho phép. Nhiều hệ thống chặn ICMP nhưng vẫn cho phép TCP, nên ping thất bại không đủ để kết luận cổng TCP không truy cập được.

### Bước 4: Kiểm tra route và interface

Trên Linux:

~~~bash
ip addr
ip route
ip route get 192.0.2.10
~~~

Thay **192.0.2.10** bằng địa chỉ IP đích thực tế. Lệnh **ip route get** cho biết kernel dự kiến dùng route/interface nào để tới địa chỉ đó. Trên Windows, dùng **ipconfig /all** và **route print** để xem interface, gateway và bảng định tuyến.

Nếu route không tồn tại hoặc chọn sai interface, xử lý cấu hình mạng, VPN, subnet hoặc route table. Nếu route có vẻ đúng nhưng kết nối timeout, tiếp tục kiểm tra đường đi hai chiều và chính sách lọc gói.

### Bước 5: Kiểm tra firewall, security group và NAT

Kiểm tra rule inbound ở server, rule outbound ở client, firewall giữa hai mạng, security group, network ACL, Kubernetes NetworkPolicy và port forwarding. Xác định rule đang **REJECT** hay **DROP**: reject thường tạo lỗi từ chối nhanh, còn drop thường khiến client chờ đến timeout.

Với NAT hoặc container networking, kiểm tra địa chỉ/port sau khi dịch và chiều phản hồi. Một rule cho phép SYN đi đến server nhưng chặn SYN-ACK quay về vẫn có thể tạo timeout.

### Bước 6: Đối chiếu log và tải của server

Kiểm tra thời điểm server khởi động, thời điểm bắt đầu listen, số lượng kết nối, backlog, giới hạn file descriptor và tài nguyên hệ thống. Nếu lỗi chỉ xuất hiện khi tải tăng, xem xét khả năng server hoặc thiết bị mạng không xử lý kịp kết nối mới. Đối chiếu timestamp giữa client và server để tránh kết luận sai do log không cùng thời điểm.

| Kết quả kiểm tra | Hướng xử lý tiếp theo |
|---|---|
| Không có listener ở cổng đích | Khởi động đúng service, sửa port hoặc cấu hình bind; kiểm tra readiness trước khi client kết nối |
| Listener chỉ bind loopback | Bind vào interface phù hợp với phạm vi truy cập và kiểm tra firewall |
| TCP probe bị refused | Xác minh listener, port mapping và rule reject |
| TCP probe timeout | Kiểm tra route hai chiều, firewall drop, security group, NAT và khả năng phản hồi của server |
| Route lookup không có đường đi | Sửa route, interface, VPN hoặc cấu hình mạng của container/pod |
| TCP probe thành công nhưng Netty thất bại | So sánh endpoint được resolve, transport/resolver, thời điểm kết nối và cấu hình thực tế của ứng dụng |

## 5. Quan sát lỗi kết nối trong Netty

**Bootstrap.connect(...)** trả về **ChannelFuture**. Đăng ký listener để xử lý kết quả bất đồng bộ và ghi lại endpoint cùng exception gốc:

~~~java
EventLoopGroup group = new NioEventLoopGroup();

Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
    .handler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel channel) {
            channel.pipeline().addLast(new MyClientHandler());
        }
    });

ChannelFuture connectFuture = bootstrap.connect("example.internal", 9000);
connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        Channel channel = future.channel();
        log.info("TCP connected: remote={}, local={}",
            channel.remoteAddress(), channel.localAddress());
    } else {
        log.warn("TCP connect failed: remote=example.internal:9000",
            future.cause());
    }
});
~~~

**MyClientHandler** đại diện cho handler của ứng dụng. Trong mã thực tế, hãy lấy hostname và port từ cấu hình đã xác thực, đồng thời ghi chúng cùng correlation ID hoặc tên service để đối chiếu log. Không chỉ ghi **connect failed** mà bỏ mất **future.cause()**: exception gốc thường chứa loại lỗi và thông báo hệ điều hành cần thiết để phân biệt refused, timeout và unreachable.

Một số kiểu exception hữu ích khi đọc log:

- **ConnectTimeoutException** của Netty thường biểu thị timeout do cơ chế connect timeout của Netty.
- **ConnectException** của Java thường xuất hiện khi kết nối bị từ chối, nhưng cần đọc cả message và cause vì exception có thể được bọc.
- **NoRouteToHostException** thường hướng đến lỗi route hoặc thông báo unreachable từ network stack.

Tên class và message không phải giao ước thống nhất trên mọi nền tảng. Không nên viết logic phân loại chỉ dựa trên so khớp chuỗi **refused** hoặc **unreachable** rồi bỏ qua cause. Hãy log đầy đủ exception, endpoint, thời gian thử và môi trường chạy; có thể bổ sung phân loại phục vụ metric sau khi đã xác minh trên các transport/hệ điều hành được hỗ trợ.

### 5.1. Đặt connect timeout đúng mục đích

**CONNECT_TIMEOUT_MILLIS** đặt giới hạn cho giai đoạn thiết lập TCP. Giá trị **3_000** trong ví dụ chỉ minh họa một cấu hình; hệ thống cần chọn giá trị dựa trên độ trễ mạng, vị trí triển khai, yêu cầu latency và deadline tổng thể của request.

Giảm timeout có thể giúp ứng dụng phát hiện kết nối không phản hồi sớm hơn, nhưng cũng có thể làm tăng lỗi giả khi mạng chậm. Tăng timeout chỉ khiến client chờ lâu hơn; nó không sửa được route sai hoặc firewall đang drop gói. Không dùng **SO_KEEPALIVE** để thay thế connect timeout: keepalive phục vụ phát hiện peer không còn phản hồi trên một kết nối đã thiết lập.

### 5.2. Giữ EventLoop không bị chặn

Không gọi **connectFuture.sync()**, **await()** hoặc **Thread.sleep()** bên trong handler hay callback đang chạy trên EventLoop. Việc chặn EventLoop có thể làm các channel khác cùng EventLoop chậm xử lý, khiến triệu chứng timeout lan rộng.

Dùng listener như ví dụ để xử lý kết quả. Nếu cần chờ đồng bộ trong một đoạn khởi tạo, chỉ thực hiện ở luồng điều phối bên ngoài EventLoop và cân nhắc tác động đến thời gian khởi động. Không chuyển một thao tác chờ sang handler chỉ để viết luồng điều khiển tuần tự.

## 6. Khắc phục và phục hồi theo từng loại lỗi

### Khi gặp Connection refused

1. Xác nhận service đã khởi động và đã bind đúng địa chỉ, port.
2. Kiểm tra readiness của server; tránh cho client kết nối trước khi server bắt đầu listen.
3. Kiểm tra port mapping, service discovery và rule firewall reject.
4. Nếu server khởi động chậm, dùng retry có giới hạn và backoff để chờ service sẵn sàng.

### Khi gặp connect timeout

1. Kiểm tra route hai chiều, firewall drop, security group và NAT.
2. Đối chiếu thời gian timeout với độ trễ bình thường và deadline của request.
3. Kiểm tra tải server, backlog và khả năng xử lý kết nối mới.
4. Chỉ retry khi lỗi có khả năng tạm thời; giới hạn số lần thử và dùng exponential backoff kèm jitter để tránh nhiều client đồng loạt tạo tải.

### Khi gặp Network is unreachable

1. Xác nhận interface, gateway, VPN và route table của đúng network namespace.
2. Kiểm tra route đến từng địa chỉ IP mà DNS trả về, bao gồm cả IPv4 và IPv6 nếu được sử dụng.
3. Sửa cấu hình mạng hoặc policy routing trước khi bật retry.

Retry không thể tạo ra route còn thiếu. Một vòng lặp kết nối liên tục trong trường hợp này chỉ tạo log và tải không cần thiết. Với cả ba loại lỗi, chỉ retry tự động khi chính sách phục hồi của ứng dụng cho phép; cần giới hạn số lần thử, thời gian tổng và tốc độ retry. Với thao tác nghiệp vụ không idempotent, không suy luận rằng có thể gửi lại request chỉ vì lần kết nối trước thất bại.

Nếu client dùng kết nối dài hạn, hãy lên lịch reconnect bằng cơ chế scheduler phù hợp của ứng dụng hoặc **EventLoop.schedule(...)**, có backoff và jitter. Không ngủ trên EventLoop. Khi dừng ứng dụng, đóng channel đang hoạt động và gọi **shutdownGracefully()** cho **EventLoopGroup** theo vòng đời quản lý tài nguyên của ứng dụng.

## 7. Checklist khi xử lý sự cố production

- [ ] Ghi nhận hostname, port, IP đã resolve, thời điểm và môi trường chạy client.
- [ ] Giữ exception đầy đủ từ **ChannelFuture.cause()** và xác định lỗi xảy ra trước hay sau TCP handshake.
- [ ] Xác minh server listen đúng địa chỉ/port và container đã publish cổng cần thiết.
- [ ] Thử TCP từ cùng máy hoặc network namespace với Netty client.
- [ ] Kiểm tra route, interface, VPN, firewall, security group, NAT và network policy.
- [ ] Đối chiếu log client/server và kiểm tra tải nếu lỗi xảy ra theo đợt.
- [ ] Xem lại **CONNECT_TIMEOUT_MILLIS**, retry policy và deadline tổng thể.
- [ ] Bảo đảm callback không chặn EventLoop và tài nguyên được đóng đúng vòng đời.

## 8. Tình huống thực hành

Một Netty client trong container gọi **api.internal:9000**. Khi triển khai phiên bản mới, client báo **Connection refused** ngay lập tức. Kiểm tra từ máy host cho thấy **localhost:9000** hoạt động, nhưng kiểm tra từ container thất bại.

Hãy lần lượt xác minh địa chỉ mà DNS trong container trả về, địa chỉ server đang bind, cổng service trong container và port mapping. Nếu server chỉ bind **127.0.0.1**, kết nối từ container hoặc máy khác sẽ không đi đến socket đó. Nếu service trong container nghe ở **9000** nhưng service mapping trỏ nhầm sang **9001**, client cũng sẽ không thể kết nối đúng cổng. Sau khi sửa bind hoặc mapping, thử TCP từ chính container rồi mới kiểm tra lại Netty.

Ở một tình huống khác, cùng endpoint ban đầu hoạt động nhưng đôi lúc timeout. Hãy ghi lại IP được chọn ở mỗi lần thử, thời gian connect, route và trạng thái firewall. Nếu chỉ một địa chỉ IPv6 timeout trong khi IPv4 thành công, điều tra route IPv6 hoặc cấu hình listener tương ứng. Nếu mọi địa chỉ cùng timeout vào giờ tải cao, đối chiếu backlog, tài nguyên server và thiết bị mạng. Tăng timeout có thể thay đổi tần suất quan sát lỗi, nhưng chỉ dữ liệu từ các bước kiểm tra mới chỉ ra nguyên nhân.

Khi đọc log Netty, luôn trả lời ba câu hỏi: client đang kết nối đến endpoint nào, thao tác TCP thất bại sau bao lâu, và exception gốc là gì? Kết hợp ba dữ kiện này với phép thử TCP từ đúng môi trường chạy sẽ thu hẹp nhanh phạm vi giữa listener, route và chính sách mạng.
