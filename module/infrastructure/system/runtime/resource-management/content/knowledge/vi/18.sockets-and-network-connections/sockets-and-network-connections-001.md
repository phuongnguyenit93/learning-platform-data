# Vòng đời socket từ mở kết nối đến đóng kết nối

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Socket là tài nguyên runtime kết nối process với mạng. Một socket đang mở có thể giữ file descriptor/handle, kernel send/receive buffer, trạng thái TCP, địa chỉ và cổng cục bộ, cùng các object Java liên quan.

Vòng đời kết nối cần được quản lý từ lúc tạo socket, bind hoặc connect, truyền dữ liệu, xử lý timeout/cancellation, cho đến shutdown và close. Đóng socket giải phóng quyền sở hữu tài nguyên của ứng dụng và yêu cầu hệ điều hành kết thúc kết nối theo giao thức. Tuy nhiên, đóng socket không đồng nghĩa mọi trạng thái TCP biến mất tức thì, và timeout của caller không tự đóng socket hay dừng tác vụ đang sử dụng nó.

## 1. Socket và kết nối mạng

**Socket** là endpoint giao tiếp mạng mà ứng dụng dùng để gửi và nhận dữ liệu. Với TCP, socket đại diện một kết nối byte stream giữa hai endpoint. Mỗi endpoint được nhận diện bởi địa chỉ IP và cổng; một kết nối TCP được xác định bởi bộ bốn địa chỉ/cổng nguồn và đích (cùng giao thức).

Một socket Java thường gắn với:

- File descriptor trên Unix/Linux hoặc handle tương ứng trên Windows.
- Kernel send buffer và receive buffer.
- Trạng thái giao thức TCP hoặc UDP.
- Địa chỉ/cổng local và remote.
- Timeout, keepalive và các socket option.
- Stream/channel và object ứng dụng đang tham chiếu socket.

Socket vì thế tiêu thụ nhiều ngân sách cùng lúc: FD, cổng ephemeral, kernel memory, connection pool slot, thread/task và heap object. Tạo kết nối mới cho mỗi request có thể làm tăng handshake, CPU, latency và số socket ở trạng thái đóng chưa hoàn tất.

### TCP và UDP khác nhau về lifecycle

- **TCP** là kết nối hướng kết nối, cung cấp byte stream có thứ tự và retransmission. Hai phía thiết lập kết nối trước khi trao đổi dữ liệu và có quá trình đóng kết nối.
- **UDP** gửi datagram độc lập, không có handshake TCP và không có trạng thái kết nối FIN/TIME_WAIT tương tự. `DatagramSocket` vẫn là tài nguyên hệ điều hành cần đóng, nhưng một socket UDP có thể gửi/nhận datagram tới nhiều peer.

Bài học tập trung vào TCP socket và các Java API thường dùng; phần UDP được đề cập ở mức phân biệt để tránh áp dụng nhầm trạng thái TCP.

## 2. Vòng đời tổng quát của TCP socket

Ở phía client, luồng cơ bản là:

1. Tạo socket.
2. Chọn local address/port nếu cần; thông thường hệ điều hành tự chọn ephemeral port.
3. Connect tới server và hoàn thành TCP handshake.
4. Cấu hình/kiểm tra socket option và TLS nếu có.
5. Gửi và nhận dữ liệu theo framing của giao thức ứng dụng.
6. Kết thúc trao đổi: shutdown một chiều nếu cần, hoặc close toàn bộ socket.
7. Giải phóng reference/slot trong connection pool và cập nhật metric.

Ở phía server:

1. Tạo `ServerSocket` hoặc `ServerSocketChannel`.
2. Bind vào local address/port và bắt đầu listen.
3. Accept kết nối đến.
4. Nhận một socket riêng cho từng kết nối được accept.
5. Phục vụ giao thức trên socket được accept.
6. Đóng socket của client khi session kết thúc.
7. Đóng server socket khi server ngừng nhận kết nối mới.

Server socket và accepted socket là hai tài nguyên khác nhau. Đóng `ServerSocket` ngừng listener và làm `accept()` đang chờ thoát; nó không tự động đóng mọi accepted socket đang được worker xử lý. Server phải quản lý lifecycle của các kết nối đã accept riêng.

## 3. Tạo và connect client socket

`java.net.Socket` là API blocking quen thuộc cho TCP client. Có thể tạo socket chưa kết nối rồi gọi `connect()` với timeout:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.TimeUnit;

try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress("api.example.internal", 8443),
        (int) TimeUnit.SECONDS.toMillis(3));

    // Sử dụng socket sau khi kết nối thành công.
    communicate(socket);
}
```

Khi thoát try block, `Socket.close()` được gọi kể cả khi connect hoặc xử lý dữ liệu ném exception. Socket được tạo trước khi connect nên nếu connect thất bại, try-with-resources vẫn đóng nó.

### Connect timeout

`Socket.connect(endpoint, timeout)` giới hạn thời gian chờ thiết lập kết nối ở API socket. Giá trị `0` có nghĩa chờ vô hạn. Timeout có thể ném `SocketTimeoutException`; lỗi khác có thể gồm `ConnectException`, `NoRouteToHostException` hoặc `UnknownHostException` tùy giai đoạn và môi trường.

Tên host có thể cần DNS resolution trước khi socket connect. Không nên mặc định timeout connect cũng giới hạn mọi thời gian DNS trong mọi implementation. Nếu cần deadline end-to-end, đo và giới hạn DNS/endpoint discovery riêng hoặc dùng client có deadline tổng.

### Bind local address/port

Thông thường OS tự chọn local ephemeral port. Chỉ bind local address/port tường minh khi có yêu cầu như chọn network interface, source IP hoặc chính sách firewall:

```java
Socket socket = new Socket();
socket.bind(new InetSocketAddress("192.0.2.10", 0));
socket.connect(new InetSocketAddress("198.51.100.20", 443), 3000);
```

Port `0` yêu cầu OS chọn cổng trống. Không bind một local port cố định cho mọi outbound connection nếu không có lý do rõ ràng; việc đó có thể tạo xung đột và giới hạn khả năng mở nhiều kết nối.

## 4. ServerSocket: bind, listen và accept

`ServerSocket` sở hữu listener endpoint. Tạo server socket, bind địa chỉ và accept kết nối:

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.InetSocketAddress;

try (ServerSocket server = new ServerSocket()) {
    server.setReuseAddress(true);
    server.bind(new InetSocketAddress("0.0.0.0", 8080), 128);

    while (!Thread.currentThread().isInterrupted()) {
        Socket client = server.accept();
        dispatch(client);
    }
}
```

`bind()` gắn listener với địa chỉ/cổng và đưa server socket vào trạng thái listen. `accept()` chờ một kết nối đến và trả về một `Socket` mới đại diện cho kết nối đó. Server socket tiếp tục listen để nhận kết nối khác. Khi server cần shutdown, đóng `ServerSocket` sẽ làm `accept()` đang block thoát bằng lỗi I/O; vòng accept phải nhận biết trạng thái shutdown thay vì coi đây là lỗi phục vụ thông thường.

Trong server thực tế, `dispatch(client)` phải chuyển ownership của accepted socket cho handler/connection manager. Nếu dispatch thất bại trước khi chuyển ownership, caller phải đóng socket để tránh leak. Không để accepted socket không có owner.

### Backlog không phải application queue

Tham số backlog là gợi ý/giới hạn cho hàng đợi kết nối chưa được accept mà OS duy trì. Hành vi và giới hạn thực tế phụ thuộc OS, kernel configuration và network stack. Backlog không phải queue chứa request nghiệp vụ sau khi kết nối đã được accept.

Một backlog quá nhỏ có thể khiến kết nối mới bị delay hoặc từ chối khi server accept chậm. Tăng backlog không giải quyết được worker pool hoặc application queue đang quá tải. Cần đo riêng connection accept rate, active connections và request queue.

### Timeout cho accept

`ServerSocket.setSoTimeout(ms)` đặt timeout cho `accept()`. Nếu hết thời gian, `accept()` ném `SocketTimeoutException`, nhưng listener vẫn mở và có thể tiếp tục accept. Timeout này không tự đặt read timeout cho các socket được accept; nếu handler cần read timeout, cấu hình trên từng accepted socket.

## 5. Ownership của accepted socket

Socket được accept cần một owner rõ ràng. Có thể dùng worker trực tiếp:

```java
void handleAccepted(Socket client) {
    try (client) {
        serve(client);
    } catch (IOException error) {
        recordConnectionFailure(error);
    }
}
```

Đoạn mã giả định handler được gọi bởi một worker và ownership đã được chuyển cho handler. Nếu `serve()` tạo child task đọc/ghi bất đồng bộ, socket chỉ được đóng sau khi mọi child operation đã kết thúc hoặc cancellation được xác nhận.

### Dispatch vào executor

```java
import java.io.IOException;
import java.util.concurrent.RejectedExecutionException;

Socket client = server.accept();
try {
    connectionExecutor.execute(() -> handleAccepted(client));
} catch (RejectedExecutionException rejected) {
    try {
        client.close();
    } catch (IOException closeFailure) {
        rejected.addSuppressed(closeFailure);
    }
    throw rejected;
}
```

Khi executor nhận task thành công, worker handler chịu trách nhiệm đóng socket. Nếu submit bị từ chối, accept loop vẫn là owner và phải đóng socket. Với server chịu tải cao, cần bounded admission/concurrency để không accept nhiều socket hơn số session có thể phục vụ.

## 6. Đọc và ghi: TCP là byte stream

TCP không bảo toàn ranh giới message của ứng dụng. Một lần `write()` không tương ứng một lần `read()`. Receiver có thể nhận một phần message, nhiều message gộp lại hoặc dữ liệu chia thành nhiều lần đọc.

Vì vậy, giao thức ứng dụng cần framing, ví dụ:

- Fixed length: mọi message có kích thước cố định.
- Length prefix: gửi độ dài trước payload.
- Delimiter: kết thúc message bằng dấu phân cách được escape đúng cách.
- Structured framing: format như HTTP hoặc protocol binary tự mô tả.

Ví dụ đọc một message có length prefix:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.Socket;

void exchange(Socket socket) throws IOException {
    DataInputStream input = new DataInputStream(socket.getInputStream());
    DataOutputStream output = new DataOutputStream(socket.getOutputStream());

    byte[] payload = "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8);
    output.writeInt(payload.length);
    output.write(payload);
    output.flush();

    int length = input.readInt();
    if (length < 0 || length > 1_048_576) {
        throw new IOException("Invalid message length");
    }
    byte[] response = new byte[length];
    input.readFully(response);
    processResponse(response);
}
```

Trong ví dụ, stream được lấy từ socket và socket là owner; đóng socket sẽ đóng các stream liên quan. Nếu bọc stream bằng `BufferedInputStream`/`BufferedOutputStream`, phải flush output trước khi chờ phản hồi hoặc shutdown output khi protocol yêu cầu.

### Giới hạn kích thước message

Không cấp phát byte array theo length nhận từ peer mà không kiểm tra. Peer lỗi hoặc độc hại có thể gửi length rất lớn để gây heap exhaustion. Đặt max frame size, kiểm tra integer overflow và giới hạn tổng dữ liệu buffered cho mỗi connection.

## 7. EOF và đóng một chiều

TCP hỗ trợ half-close: một phía có thể ngừng gửi dữ liệu nhưng vẫn tiếp tục nhận dữ liệu từ peer.

- `socket.shutdownOutput()` gửi tín hiệu kết thúc luồng gửi (FIN) sau dữ liệu đã ghi, trong khi vẫn cho phép đọc.
- `socket.shutdownInput()` ngừng nhận dữ liệu ở phía local; dữ liệu đến sau đó có thể bị loại bỏ theo semantics của socket.
- `socket.close()` đóng toàn bộ socket và giải phóng resource.

Ví dụ client gửi request rồi báo hết dữ liệu gửi nhưng vẫn chờ response:

```java
try (Socket socket = new Socket("service.internal", 9000)) {
    socket.getOutputStream().write(requestBytes);
    socket.getOutputStream().flush();
    socket.shutdownOutput();

    byte[] response = socket.getInputStream().readAllBytes();
    handleResponse(response);
}
```

Pattern này chỉ phù hợp với protocol mà server hiểu EOF trên chiều gửi là kết thúc request. `readAllBytes()` chờ đến EOF và có thể giữ bộ nhớ theo kích thước response; với response lớn hoặc không có giới hạn, đọc theo chunk và áp max size/deadline.

### EOF khi đọc

Với `InputStream`, `read()` trả `-1` khi peer đã đóng chiều gửi và không còn dữ liệu để đọc. EOF không nhất thiết có nghĩa cả socket đã đóng ở hai phía; peer có thể đã half-close output nhưng vẫn đang đọc response.

## 8. Đóng socket và TCP FIN/RST

Gọi `Socket.close()` đóng socket local. Trong trường hợp đóng TCP bình thường, stack mạng thường thực hiện quá trình FIN để báo kết thúc một chiều và nhận FIN từ peer theo trạng thái kết nối. Ứng dụng không nên giả định close đồng nghĩa peer đã nhận/đọc hết mọi byte ngay lập tức.

Một số yếu tố ảnh hưởng quá trình đóng:

- Dữ liệu còn trong send buffer.
- Peer có đang đọc hay đã đóng kết nối.
- `SO_LINGER` và timeout linger.
- Lỗi mạng, reset hoặc process bị dừng đột ngột.
- Firewall/NAT/load balancer có idle timeout riêng.

### SO_LINGER

`Socket.setSoLinger(true, seconds)` thay đổi hành vi `close()` khi còn dữ liệu chưa gửi. Với linger dương, close có thể block tối đa thời gian cấu hình để chờ dữ liệu được gửi; hết thời hạn có thể đóng cưỡng bức. Linger bật với giá trị `0` thường yêu cầu abortive close/reset. Không bật linger tùy tiện vì nó có thể làm request thread bị block hoặc làm peer nhận reset thay vì đóng bình thường.

### Close là thao tác kết thúc ownership

Sau khi đóng, socket không được tái sử dụng để kết nối mới. Nếu cần kết nối mới, tạo socket mới. Một số API `close()` có thể an toàn khi gọi nhiều lần, nhưng không nên dựa vào nhiều owner cùng đóng socket; một lifecycle owner duy nhất giúp tránh race với I/O đang chạy.

## 9. Timeout: connect, accept, read và write

Timeout phải được đặt theo thao tác cụ thể. Một timeout ở caller không tự giới hạn mọi pha của socket.

| Timeout | API/biện pháp | Giới hạn |
|---|---|---|
| Connect timeout | `Socket.connect(endpoint, timeout)` | Thời gian thiết lập kết nối ở socket API |
| Accept timeout | `ServerSocket.setSoTimeout(ms)` | Thời gian chờ kết nối đến trong `accept()` |
| Read timeout | `Socket.setSoTimeout(ms)` | Thời gian chờ dữ liệu trong blocking read |
| Write timeout | Không có socket write timeout portable tương đương trong `Socket` cổ điển | Dùng deadline/client API phù hợp hoặc non-blocking I/O và kiểm soát tiến độ |
| Overall deadline | Tự tính deadline monotonic và truyền xuống từng thao tác | Giới hạn toàn bộ operation nếu mọi tầng đều hợp tác |

`Socket.setSoTimeout()` chỉ áp dụng cho blocking read trên socket; giá trị `0` nghĩa là vô hạn. Nó không giới hạn connect, write hoặc thời gian xử lý CPU sau khi dữ liệu đã đọc. Khi read timeout xảy ra, socket thường vẫn còn mở; caller cần quyết định retry đọc, hủy protocol session hay đóng socket theo trạng thái nghiệp vụ.

### Read timeout không phải idle timeout toàn connection

Một read timeout chỉ giới hạn một lần chờ đọc dữ liệu. Nếu code lặp nhiều lần đọc, tổng thời gian có thể dài hơn timeout từng lần. Nếu cần deadline tổng, dùng `System.nanoTime()` và tính thời gian còn lại trước mỗi lần chờ.

### Write có thể block

Blocking `OutputStream.write()` có thể bị chặn khi send buffer đầy và peer không đọc. `Socket` cổ điển không cung cấp một write timeout tổng quát portable. Cần kiểm soát bằng deadline cấp ứng dụng, protocol flow control, giới hạn payload, client library hỗ trợ write timeout hoặc `SocketChannel` non-blocking với selector/deadline.

## 10. Keepalive và connection reuse

`SO_KEEPALIVE` cho phép kernel gửi TCP keepalive probe khi connection idle theo chính sách hệ điều hành. Nó có thể phát hiện một số kết nối đã chết, nhưng thời gian mặc định thường dài và phụ thuộc OS. Keepalive không phải health check nghiệp vụ và không thay thế timeout của request.

Phân biệt:

- **TCP keepalive:** cơ chế ở tầng TCP để kiểm tra peer trên kết nối idle.
- **HTTP keep-alive/persistent connection:** chính sách giao thức ứng dụng cho phép tái sử dụng một TCP connection cho nhiều request.
- **Connection pool:** component giữ và cấp phát các kết nối đã tạo để giảm chi phí connect/TLS handshake.

Ví dụ cấu hình:

```java
socket.setKeepAlive(true);
socket.setTcpNoDelay(true);
```

`TCP_NODELAY` tắt Nagle algorithm để giảm việc gom các segment nhỏ; có thể hữu ích cho protocol latency-sensitive nhưng làm tăng số packet. Cần benchmark theo workload thay vì bật mặc định cho mọi socket.

### Pooling connection

Với HTTP/JDBC, nên ưu tiên client/driver có connection pool và lifecycle được quản lý. Không tạo một TCP socket mới cho mỗi request nếu protocol cho phép reuse. Pool cần giới hạn:

- Maximum total và maximum per destination.
- Connection acquisition timeout.
- Idle timeout và maximum lifetime.
- Validation/health check phù hợp.
- Eviction và cleanup khi server/load balancer đóng connection idle.
- Số request hoặc transaction đồng thời trên mỗi connection theo protocol.

Socket thô không tự có semantics an toàn để nhiều request đồng thời dùng chung. Với TCP byte stream, nhiều writer cần framing/serialization rõ; nhiều reader có thể tranh dữ liệu. Chỉ reuse khi protocol và client library hỗ trợ.

## 11. Stale connection và idle timeout

Một connection trong pool có thể bị server, NAT, firewall hoặc load balancer đóng khi idle. Pool vẫn còn object Java nhưng socket phía dưới đã stale. Request kế tiếp có thể gặp `SocketException`, EOF hoặc timeout.

Biện pháp:

- Đặt idle timeout của pool thấp hơn giới hạn idle phía server/network khi có thể.
- Dùng validation hoặc keepalive theo semantics client.
- Đặt maximum connection lifetime để luân chuyển kết nối cũ.
- Retry chỉ với operation an toàn/idempotent hoặc có cơ chế deduplication.
- Không retry mù khi không biết server đã xử lý request trước khi connection đứt hay chưa.

Một socket stale không nhất thiết là FD leak. Cần phân biệt connection object còn trong pool, FD đang mở, TCP state ở kernel và request failure.

## 12. TLS socket và handshake

`SSLSocket` bọc TCP socket bằng TLS. Ngoài lifecycle của TCP connection, TLS có handshake, session state, record buffer và quá trình đóng TLS (`close_notify`) theo protocol.

```java
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

SSLSocketFactory factory = (SSLSocketFactory)
    SSLSocketFactory.getDefault();

try (SSLSocket socket = (SSLSocket) factory.createSocket(
        "api.example.com", 443)) {
    socket.setSoTimeout(5_000);
    socket.startHandshake();
    communicateSecurely(socket);
}
```

Trong ví dụ, socket TLS được đóng khi rời scope. Cần cấu hình hostname verification và trust/key material đúng cách trong client thực tế; không tắt xác thực certificate để “sửa” lỗi kết nối. `SO_TIMEOUT` có thể ảnh hưởng các thao tác đọc trong handshake nhưng không phải deadline tổng cho toàn bộ DNS, connect, TLS và application exchange.

### Đóng TLS

Đóng `SSLSocket` cho phép implementation thực hiện TLS shutdown/close alert theo khả năng và trạng thái. Nếu ứng dụng đóng TCP thô hoặc reset connection bất ngờ, peer có thể báo TLS truncation/incomplete close. Dùng API TLS client/server và đóng theo contract của thư viện.

## 13. SocketChannel và non-blocking I/O

`SocketChannel` cung cấp API channel cho TCP và có thể hoạt động blocking hoặc non-blocking. Trong non-blocking mode, `connect()` có thể trả `false` nếu chưa hoàn tất; ứng dụng đăng ký `OP_CONNECT` với `Selector`, rồi gọi `finishConnect()` khi channel sẵn sàng.

```java
import java.net.InetSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;

try (Selector selector = Selector.open();
     SocketChannel channel = SocketChannel.open()) {
    channel.configureBlocking(false);
    boolean connected = channel.connect(
        new InetSocketAddress("api.example.com", 443));
    channel.register(selector,
        connected ? SelectionKey.OP_READ : SelectionKey.OP_CONNECT);

    // Event loop xử lý OP_CONNECT và gọi finishConnect() nếu chưa kết nối.
    // Sau khi connect hoàn tất, chuyển interest sang OP_READ/OP_WRITE phù hợp.
}
```

Đây là khung minh họa, chưa phải event loop hoàn chỉnh. Trong non-blocking mode, `read()`/`write()` có thể trả `0`; code phải giữ buffer và tiếp tục khi selector báo sẵn sàng. Một lần `write()` không đảm bảo toàn bộ buffer đã gửi, nên cần quản lý phần còn lại.

### Selector cũng là resource

`Selector` cần đóng. `SelectionKey` cần cancel khi channel không còn tham gia event loop. Khi đóng channel, các key liên quan bị invalid theo semantics của NIO; event loop phải dọn state và loại key. Một selector/event loop có thể quản lý nhiều socket, nhưng cần giới hạn số connection, buffer và queued bytes trên mỗi connection.

## 14. AsynchronousSocketChannel

`AsynchronousSocketChannel` cung cấp API I/O bất đồng bộ thông qua `Future` hoặc completion handler. Channel phải được đóng và các operation đang chạy cần được quản lý theo lifecycle.

Khi dùng completion handler:

- Buffer truyền vào operation không được tái sử dụng cho đến khi completion/failure callback được gọi.
- Phải xử lý partial read/write và tiếp tục operation nếu protocol cần toàn bộ dữ liệu.
- Nếu channel đóng, operation đang chờ có thể hoàn tất bất thường.
- Không đóng buffer/channel từ owner khác khi operation vẫn có thể truy cập chúng, trừ khi cancellation contract đã bảo đảm.
- Cần giới hạn số operation in-flight và dung lượng buffer.

Async API không làm resource vô hạn. Mỗi connection vẫn tiêu thụ FD, kernel memory, channel object và state của operation.

## 15. Cancellation và đóng socket từ thread khác

Một request có thể timeout trong khi worker đang đọc/ghi socket. Hủy `Future` hoặc interrupt worker không phải lúc nào cũng dừng mọi I/O trong mọi API/native library. Với Java interruptible channel, interrupt khi I/O đang block có thể đóng channel và ném `ClosedByInterruptException`; đóng channel từ thread khác có thể làm thao tác đang block nhận `AsynchronousCloseException`. Với `Socket` cổ điển, close có thể làm read/write đang block thất bại.

Thiết kế cancellation cần xác định:

1. Ai sở hữu socket và được quyền đóng?
2. Task nào đang đọc/ghi socket?
3. Có operation khác đang dùng cùng stream/channel không?
4. Khi timeout, có cần gửi protocol cancellation hay chỉ đóng TCP connection?
5. Resource đã được release và worker đã dừng trước khi slot pool được trả chưa?

Nếu một socket được chia sẻ qua nhiều task, việc caller tùy ý close có thể phá hỏng task khác. Ưu tiên một connection owner điều phối request queue, cancellation và close. Với connection pool, pool manager chịu trách nhiệm loại connection khỏi pool và chỉ trả slot sau khi connection không còn được sử dụng.

## 16. TCP connection states sau khi close

Đóng socket ở ứng dụng không làm kernel state biến mất tức thì. TCP có các trạng thái như:

| State | Ý nghĩa khái quát | Điều cần kiểm tra |
|---|---|---|
| `LISTEN` | Server đang chờ kết nối mới | Listener lifecycle và bind address |
| `ESTABLISHED` | Kết nối đang hoạt động | Owner, pool usage, traffic và idle duration |
| `FIN_WAIT_1` / `FIN_WAIT_2` | Local side đã bắt đầu đóng và chờ tiến trình đóng tiếp | Peer/network có phản hồi FIN không |
| `CLOSE_WAIT` | Peer đã gửi FIN; local app chưa đóng socket | Ứng dụng có quên close hoặc session bị kẹt không |
| `LAST_ACK` | Local đã gửi FIN sau khi nhận FIN và chờ ACK cuối | Network/peer có hoàn tất không |
| `TIME_WAIT` | Kernel giữ trạng thái sau khi active closer đóng | Thường là hành vi TCP bình thường; xem tốc độ connection churn |
| `CLOSED` | Không còn kết nối TCP | Resource đã kết thúc |

### CLOSE_WAIT thường chỉ ra close thiếu

Khi peer gửi FIN, local nhận EOF ở chiều đọc. Nếu ứng dụng không đóng socket, local có thể ở `CLOSE_WAIT` lâu. Nhiều socket `CLOSE_WAIT` thường gợi ý owner không đóng sau khi peer kết thúc, task bị kẹt hoặc connection lifecycle không được xử lý đúng.

### TIME_WAIT không đồng nghĩa FD leak

`TIME_WAIT` thường được giữ bởi kernel sau khi một phía chủ động đóng để xử lý segment trễ và bảo vệ kết nối mới. Socket Java có thể đã đóng và FD đã được giải phóng trong khi kernel vẫn giữ TCP state. Số `TIME_WAIT` cao có thể phản ánh connection churn lớn, không tự chứng minh ứng dụng giữ FD.

## 17. Ephemeral port và connection churn

Outbound TCP connection thường dùng local ephemeral port do OS chọn. Khi ứng dụng mở/đóng kết nối liên tục, cổng và TCP state có thể bị giữ trong một khoảng thời gian. Tạo quá nhiều kết nối ngắn hạn tới cùng đích có thể làm cạn ephemeral port hoặc tăng `TIME_WAIT`.

Biện pháp:

- Reuse persistent connection qua client pool khi protocol hỗ trợ.
- Giới hạn connection creation rate và concurrency.
- Tránh mở connection mới trong mỗi vòng lặp hoặc mỗi request nhỏ.
- Đặt pool idle/max lifetime phù hợp với server/network timeout.
- Theo dõi local ephemeral port usage, connect failure và `TIME_WAIT`.
- Không cố giảm `TIME_WAIT` bằng thay đổi kernel một cách tùy tiện; hiểu rủi ro protocol trước.

## 18. Socket buffer và memory budget

TCP socket có send buffer và receive buffer do kernel quản lý. Ngoài ra, framework/client có thể giữ application buffer trong heap hoặc direct memory. Một connection vì thế có thể tiêu thụ memory đáng kể ngay cả khi không có request đang chạy.

Ước lượng sơ bộ:

\[
M_{connections} \approx N_{active} \times (B_{send} + B_{receive} + B_{application})
\]

Đây là mô hình gần đúng; kernel có thể cấp phát buffer linh hoạt, autotuning và accounting khác nhau theo OS. Không cộng trực tiếp giá trị socket option thành RSS chính xác.

Với 5.000 connection, nếu application giữ trung bình 64 KiB buffer mỗi connection, riêng application buffer đã xấp xỉ 312,5 MiB. Kernel buffer và object graph chưa tính. Vì vậy, giới hạn connection và per-connection buffered bytes quan trọng cả với server dùng event loop lẫn virtual thread.

### Backpressure trên socket

Nếu producer tạo dữ liệu nhanh hơn peer đọc, send buffer/application queue tăng. Cần giới hạn queued bytes, áp flow control và dừng đọc thêm từ upstream khi downstream chậm. Không giữ payload không giới hạn trong heap chỉ vì socket write đang block.

## 19. Connection pool và ownership

Pool quản lý kết nối đã mở và cấp lease cho caller. Caller không sở hữu vòng đời vật lý của socket pooled; caller sở hữu lease và phải trả lease đúng một lần. Pool manager quyết định giữ connection idle, validate, evict hoặc close.

| Thành phần | Trách nhiệm |
|---|---|
| Pool manager | Tạo, validate, cấp phát, thu hồi và đóng physical connection |
| Borrower/caller | Dùng connection trong lease và trả lease trong `finally` |
| Physical socket owner | Đảm bảo socket chỉ đóng khi pool loại khỏi service và không còn borrower |
| Evictor | Đóng connection stale/idle/expired theo policy |
| Shutdown hook/service lifecycle | Ngừng borrow mới, chờ borrower, đóng toàn bộ physical connection |

Không gọi `Socket.close()` trực tiếp nếu socket thuộc pool và API yêu cầu trả lease. Với JDBC, `Connection.close()` trên pooled connection thường trả logical connection về pool thay vì đóng physical socket; hành vi phụ thuộc datasource/pool implementation. Dùng đúng contract của pool.

## 20. Giới hạn và admission control

Số connection tối đa không nên chỉ dựa vào số thread. Cần xét:

- FD limit của process/container.
- Ephemeral port range cho outbound connections.
- Kernel memory và socket buffers.
- Server-side connection limit và backlog.
- Connection pool max total/per destination.
- CPU, TLS handshake và request processing capacity.
- Application buffer và queued bytes.
- Database/HTTP downstream concurrency và rate limit.

Đặt giới hạn ở tầng nhận connection và tầng request. Có thể từ chối sớm khi active connection vượt capacity, giới hạn số request in-flight trên mỗi connection và áp rate limit theo client/tenant. Tăng `ulimit` hoặc pool size không tạo thêm capacity ở downstream.

## 21. Lỗi kết nối thường gặp

| Lỗi | Ý nghĩa có thể có | Hướng điều tra |
|---|---|---|
| `ConnectException: Connection refused` | Không có listener hoặc firewall chủ động từ chối | Kiểm tra service, port, bind address và network policy |
| `SocketTimeoutException: connect timed out` | Không hoàn thành connect trong timeout | Kiểm tra route, firewall drop, server load và timeout |
| `SocketTimeoutException: Read timed out` | Không có dữ liệu trong khoảng read timeout | Kiểm tra server latency, protocol, peer health và deadline |
| `NoRouteToHostException` | Không có route/host unreachable theo network stack | Kiểm tra routing, subnet, policy và địa chỉ đích |
| `UnknownHostException` | DNS resolution thất bại | Kiểm tra DNS, resolver và tên host |
| `EOFException` / read `-1` | Peer đóng chiều gửi hoặc stream kết thúc | Kiểm tra protocol, peer restart và framing |
| `Broken pipe` / `Connection reset` | Peer hoặc network đã đóng/reset khi app ghi/đọc | Kiểm tra idle timeout, stale pool connection và peer logs |
| `Too many open files` | Process chạm FD limit | Kiểm tra socket/file leak và FD budget |
| `BindException: Address already in use` | Local address/port không thể bind | Kiểm tra listener trùng, port lifecycle và reuse semantics |

Một exception riêng lẻ không đủ xác định nguyên nhân. Ghi remote endpoint, phase (DNS/connect/TLS/read/write/close), timeout cấu hình, connection age và correlation ID nhưng tránh log dữ liệu nhạy cảm.

## 22. Chẩn đoán socket trên Linux

Các lệnh thường dùng:

```bash
# Liệt kê TCP socket và trạng thái
ss -tanp

# Tổng hợp số socket theo state
ss -tan | awk 'NR > 1 {count[$1]++} END {for (s in count) print s, count[s]}'

# FD của process
ls -1 /proc/<PID>/fd | wc -l

# Xem socket/file mà process giữ
lsof -nP -p <PID>

# Giới hạn open files của process
grep -i "open files" /proc/<PID>/limits
```

`ss` giúp phân biệt `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, `SYN-SENT` và các state khác. `lsof` giúp map socket FD về process. Cần quyền phù hợp để xem PID/process details.

### Đọc số liệu theo ngữ cảnh

- `ESTABLISHED` cao: có thể là tải hợp lệ, connection pool lớn hoặc session idle chưa được evict.
- `CLOSE_WAIT` tăng liên tục: kiểm tra app có nhận EOF nhưng không đóng socket không.
- `TIME_WAIT` cao: xem connection churn và phía nào chủ động close; không mặc định là FD leak.
- `SYN-SENT` tăng: connect đang chờ, có thể liên quan route/firewall/server accept capacity.
- FD count tăng nhưng TCP socket count ổn định: có thể leak file/pipe hoặc resource khác, không chỉ socket.

## 23. Metrics vận hành

Theo dõi theo process, destination và pool:

| Metric | Mục đích |
|---|---|
| Open socket/FD count | Đo tài nguyên socket đang được process giữ |
| Active/idle/leased connections | Đo trạng thái connection pool |
| Connection creation/close rate | Phát hiện churn hoặc leak |
| Connect latency/failure | Đo chất lượng thiết lập kết nối |
| TLS handshake duration/failure | Phát hiện chi phí hoặc lỗi TLS |
| Read/write timeout count | Phát hiện peer chậm hoặc deadline sai |
| Connection age/idle age | Phát hiện connection stale hoặc pool lifetime không phù hợp |
| Pending acquire/wait duration | Phát hiện pool exhaustion |
| Bytes queued/read/written | Theo dõi backpressure và buffer growth |
| TCP states | Phân biệt kết nối hoạt động, đóng dở và churn |
| Rejected connections/requests | Đo admission control và overload |
| Per-destination error rate | Tìm dependency đang lỗi |

Metric nên phân biệt physical socket với logical lease. Một pool có 100 physical connection và 1.000 request đã dùng lần lượt không có nghĩa 1.000 socket.

## 24. Checklist review và vận hành

Khi review code mở hoặc sử dụng socket, hãy kiểm tra:

1. Ai tạo và sở hữu socket; ai đóng nó trên success, exception, timeout và shutdown?
2. Server socket và accepted socket có lifecycle/owner riêng không?
3. Connect timeout, accept timeout, read timeout và overall deadline đã được phân biệt chưa?
4. Có giới hạn payload/frame size và queued bytes không?
5. Protocol có framing rõ ràng, xử lý partial read/write và EOF đúng không?
6. Có dùng half-close chỉ khi protocol yêu cầu không?
7. Connection pool có giới hạn size, acquire timeout, idle timeout và max lifetime không?
8. Caller có trả lease thay vì đóng physical socket pooled không?
9. TLS handshake, hostname verification và close lifecycle có đúng không?
10. Cancellation có điều phối worker, socket close và resource cleanup không?
11. Có giới hạn FD, ephemeral port, kernel buffer, connection và downstream concurrency không?
12. Có metric connect/read/write timeout, connection age, pool wait, TCP state và FD count không?
13. Có điều tra `CLOSE_WAIT` khác với `TIME_WAIT` không?
14. Shutdown có ngừng accept mới, drain/cancel session và đóng accepted socket không?

## 25. Những điểm cần ghi nhớ

- Socket là tài nguyên hệ điều hành; một kết nối có thể giữ FD/handle, kernel buffers, TCP state và object Java.
- Client mở socket rồi connect; server bind/listen rồi accept; accepted socket có lifecycle riêng với server listener.
- TCP là byte stream, không bảo toàn ranh giới message; ứng dụng phải có framing và giới hạn frame size.
- `shutdownInput()`/`shutdownOutput()` đóng một chiều; `close()` kết thúc socket local.
- Connect, accept, read và overall timeout là các giới hạn khác nhau; `SO_TIMEOUT` chỉ áp dụng blocking read/accept theo loại socket.
- Timeout caller không tự đóng socket hoặc dừng task đang sử dụng nó; cancellation cần owner điều phối.
- TCP keepalive khác HTTP persistent connection và connection pool.
- Pool caller trả lease; pool manager sở hữu physical socket và đóng khi evict/shutdown.
- `CLOSE_WAIT` kéo dài thường gợi ý local app chưa close sau khi peer FIN; `TIME_WAIT` thường là TCP state bình thường sau close, không tự chứng minh FD leak.
- Connection churn có thể làm tăng ephemeral port pressure, handshake cost và `TIME_WAIT`.
- Giới hạn connection, buffer, FD, task và downstream concurrency; virtual thread không làm các tài nguyên này vô hạn.
- Theo dõi socket/FD, pool wait, connect latency, read/write timeout, TCP state và connection age để phát hiện leak hoặc nghẽn.

Quản lý socket đúng cách là quản lý một tài nguyên có owner, timeout và trạng thái giao thức rõ ràng. Khi kết hợp try-with-resources, connection pool có giới hạn, deadline theo từng pha, framing an toàn và quan sát TCP/FD metrics, ứng dụng có thể tránh leak kết nối, giảm connection churn và bảo vệ các dịch vụ phía sau.
