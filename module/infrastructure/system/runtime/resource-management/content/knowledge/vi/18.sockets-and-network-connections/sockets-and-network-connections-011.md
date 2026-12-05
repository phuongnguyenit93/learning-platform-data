# Nhận diện socket leak và kết nối giữ lâu bất thường

## 1. Socket là tài nguyên runtime có giới hạn

Mỗi kết nối mạng đang mở có thể giữ một socket trong kernel và một file descriptor/handle trong process. Socket còn giữ bộ đệm gửi/nhận, trạng thái TCP, thông tin peer, timer và đôi khi cả TLS state, request context hoặc connection-pool entry ở tầng ứng dụng.

Một socket tồn tại lâu không tự động là leak. HTTP keep-alive, WebSocket, gRPC stream, database connection pool và message broker thường giữ kết nối trong thời gian dài để tái sử dụng. Vấn đề xuất hiện khi số kết nối hoặc tuổi kết nối vượt chính sách dự kiến, owner không còn quản lý được chúng, hoặc kết nối không hoạt động nhưng vẫn chiếm descriptor, memory và capacity của dependency.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần nhận diện được:

- Socket nào thuộc listener, client request, connection pool hay background worker.
- Kết nối nào đang hoạt động, idle hợp lệ, chờ I/O hay đã mất peer.
- Ai sở hữu socket và ai phải đóng nó.
- Kết nối được giữ bao lâu, lần cuối có hoạt động khi nào và vì sao chưa đóng.
- Số socket có nằm trong giới hạn file descriptor, ephemeral port và capacity của dependency không.

**Socket leak** là trường hợp ứng dụng giữ hoặc làm mất quyền quản lý một socket mà không đóng nó khi vòng đời công việc kết thúc. **Long-lived connection** là kết nối tồn tại lâu; nó có thể hợp lệ nếu có owner, mục đích, giới hạn idle/lifetime và cơ chế health check rõ ràng.

## 2. Socket, file descriptor và connection pool

Trong Java, một đối tượng **Socket** đại diện cho một endpoint kết nối mạng. Trên hệ điều hành, socket thường được gắn với một file descriptor trên Unix-like systems hoặc một socket handle trên Windows.

Một ứng dụng có thể mở nhiều loại socket:

- **Listening socket:** chờ kết nối đến, ví dụ HTTP server.
- **Accepted socket:** kết nối cụ thể được server chấp nhận.
- **Outbound socket:** kết nối client tới database, HTTP service, broker hoặc endpoint khác.
- **Pooled socket:** kết nối vật lý được giữ để tái sử dụng.
- **Datagram socket:** endpoint UDP, không có TCP connection state như ESTABLISHED/CLOSE_WAIT.

Cần phân biệt ba lớp:

| Lớp | Đối tượng | Vòng đời |
|---|---|---|
| Application handle | Java Socket, SocketChannel, HTTP response, JDBC Connection lease | Được code/component tạo và đóng hoặc trả lại |
| OS socket | TCP/UDP endpoint và file descriptor/handle | Được tạo/đóng qua system call, giữ state trong kernel |
| Logical connection | Request, stream, transaction hoặc lease trong pool | Có thể kết thúc trước khi socket vật lý đóng |

Đặc biệt, **JDBC Connection.close()** trong connection pool thường trả lease về pool để tái sử dụng. Nó không nhất thiết đóng TCP socket vật lý ngay. Ngược lại, đóng socket vật lý khi pool vẫn nghĩ connection còn hợp lệ có thể khiến lần mượn tiếp theo gặp lỗi.

HTTP/2 và multiplexing cũng làm thay đổi cách đếm: một TCP socket có thể mang nhiều logical stream đồng thời. Không lấy số request đang chạy làm số socket và cũng không giả định một request tương ứng một TCP connection.

## 3. Socket leak và kết nối dài hạn hợp lệ

| Dấu hiệu | Có thể là leak | Có thể là hợp lệ |
|---|---|---|
| ESTABLISHED tồn tại lâu | Không có owner, không traffic, không timeout | WebSocket, gRPC, pool idle hoặc session dài hạn |
| CLOSE_WAIT tăng liên tục | Ứng dụng chưa đóng socket sau khi peer gửi FIN | Có thể là lỗi xử lý đóng kết nối ở một call path cụ thể |
| TIME_WAIT nhiều | Tạo/đóng kết nối quá nhanh, áp lực ephemeral port | Bình thường sau các kết nối client đóng chủ động |
| FD count tăng không giảm | Socket/stream bị mất handle hoặc không cleanup | Pool tăng tới max rồi giữ ổn định |
| Pool active tăng và không giảm | Lease không được trả hoặc task treo | Workload thực sự đang tăng |
| Pool idle nhiều | Có thể cấu hình idle retention quá cao | Pool giữ kết nối ấm để giảm connect/TLS cost |
| Kết nối tuổi cao nhưng có traffic | Có thể thiếu max lifetime nếu peer giới hạn tuổi | Connection reuse có chủ đích |

Không dùng một ngưỡng tuổi chung cho mọi kết nối. WebSocket có thể sống nhiều giờ; HTTP client pool có thể giữ socket idle vài chục giây; database connection có thể được tái sử dụng theo max lifetime của pool. Đánh giá theo loại kết nối và contract của dependency.

## 4. TCP state giúp định hướng điều tra

TCP state là trạng thái của endpoint trong quá trình mở, truyền dữ liệu và đóng kết nối. Công cụ hệ điều hành thường hiển thị state ở góc nhìn của máy đang kiểm tra.

| State | Ý nghĩa thực tế | Điều cần kiểm tra |
|---|---|---|
| LISTEN | Socket server chờ kết nối đến | Số listener có đúng cấu hình không |
| SYN_SENT | Đã gửi SYN, đang chờ phản hồi mở kết nối | Endpoint, firewall, connect timeout, network path |
| SYN_RECV | Đã nhận SYN và đang chờ hoàn tất handshake | Backlog, tải kết nối đến và peer |
| ESTABLISHED | TCP connection đã mở | Active/idle hợp lệ, tuổi, traffic và owner |
| CLOSE_WAIT | Peer đã gửi FIN; local endpoint nhận được EOF nhưng ứng dụng chưa đóng socket | Call path thiếu close, task bị treo hoặc response body chưa đóng |
| FIN_WAIT_1 | Local đã bắt đầu đóng và chờ ACK/FIN | Đóng kết nối có tiến triển không |
| FIN_WAIT_2 | Local đã nhận ACK cho FIN và chờ peer đóng chiều còn lại | Half-close, peer giữ chiều gửi mở hoặc timeout policy |
| LAST_ACK | Local đã gửi FIN và chờ ACK cuối | Peer/network có phản hồi không |
| TIME_WAIT | Kernel giữ trạng thái sau khi active close để xử lý segment trễ và tránh nhầm connection mới | Connection churn, ephemeral port pressure |

### 4.1. CLOSE_WAIT thường là tín hiệu cần xem code

Khi peer gửi FIN, TCP báo EOF ở phía local. Ứng dụng phải quyết định kết thúc phiên và đóng socket. Nếu socket ở CLOSE_WAIT tồn tại lâu, thường cần tìm nơi đã đọc EOF nhưng không đóng Socket/stream hoặc task bị kẹt trước khi cleanup.

Một vài socket CLOSE_WAIT có thể xuất hiện trong lúc ứng dụng đang xử lý phần dữ liệu cuối cùng. Điều đáng chú ý là số lượng tăng liên tục, tuổi state kéo dài và không giảm sau khi tải ngừng.

### 4.2. TIME_WAIT không phải socket descriptor bị leak

TIME_WAIT thường xuất hiện sau khi endpoint chủ động đóng kết nối TCP. Kernel giữ state trong một khoảng thời gian để xử lý segment đến muộn và bảo vệ việc tái sử dụng tuple kết nối.

Socket đã được đóng ở tầng process có thể không còn file descriptor, dù kernel vẫn hiển thị TIME_WAIT. Vì vậy, nhiều TIME_WAIT thường phản ánh connection churn hoặc đóng kết nối nhiều, không tự nó chứng minh ứng dụng quên close.

TIME_WAIT tăng có thể gây áp lực lên ephemeral port khi client mở quá nhiều kết nối mới tới cùng endpoint. Giải pháp thường nằm ở connection reuse, pool, keep-alive và giới hạn tạo kết nối; không tùy tiện giảm TCP timer hoặc bật tùy chọn kernel thiếu hiểu biết.

### 4.3. FIN_WAIT_2 và half-close

TCP cho phép một phía đóng chiều gửi nhưng vẫn nhận dữ liệu. FIN_WAIT_2 có thể xuất hiện khi local đã gửi FIN và peer chưa đóng chiều còn lại. Đây có thể là hành vi half-close hợp lệ hoặc dấu hiệu peer không kết thúc phiên.

Cần xem protocol có dùng half-close không, ứng dụng có chờ EOF không và có deadline cho phần còn lại của phiên không. Không đồng nhất FIN_WAIT_2 với CLOSE_WAIT: hai state mô tả hai phía và hai giai đoạn khác nhau của quá trình đóng.

## 5. Các nguyên nhân socket leak thường gặp

### 5.1. Không đóng socket trong mọi nhánh

Một method mở socket rồi chỉ đóng ở cuối đường thành công có thể leak khi connect, read, parse hoặc business logic ném exception. Cách khắc phục là gắn resource với scope bằng try-with-resources và để close chạy trên mọi đường thoát.

### 5.2. Accepted socket không được giao hoặc đóng

Server accept kết nối rồi submit handler vào executor. Nếu executor từ chối task, socket đã accept vẫn phải được đóng. Nếu code bỏ qua nhánh rejection, client socket sẽ tồn tại mà không có worker xử lý.

### 5.3. HTTP response body không được consume/close

Một HTTP client có thể tái sử dụng kết nối sau khi response body được tiêu thụ. Nếu body là stream mà ứng dụng bỏ quên, connection có thể không trở về trạng thái có thể tái sử dụng hoặc resource vẫn bị giữ.

### 5.4. JDBC connection lease không được trả

Một method lấy Connection từ pool rồi quên close sau exception có thể làm pool hết connection. Physical socket vẫn được pool quản lý nhưng lease bị giữ; nhìn ở tầng TCP có thể thấy các connection ESTABLISHED lâu, trong khi metric pool báo active cao và idle thấp.

### 5.5. Task bị treo khi đang giữ socket

Một worker có thể chờ read vô hạn hoặc chờ protocol peer không gửi đủ frame. Socket và thread cùng bị giữ. Nếu không có read timeout, request deadline hoặc cancellation, số kết nối đang giữ có thể tăng theo tải.

### 5.6. Retry tạo kết nối mới nhưng không đóng kết nối cũ

Nếu mỗi lần retry mở socket mới, còn socket lần trước bị bỏ lại do timeout/exception, số descriptor có thể tăng nhanh hơn số request đang hoạt động.

### 5.7. Pool không có giới hạn hoặc giữ idle quá lâu

Pool không giới hạn max size có thể mở nhiều kết nối hơn dependency chịu được. Pool giữ idle vô hạn có thể tiêu thụ FD và memory ngay cả khi request giảm. Cần đặt max size, idle timeout, max lifetime và quy tắc validate connection theo nhu cầu.

## 6. Ownership và vòng đời Socket trong Java

Một component mở Socket phải xác định owner đóng nó. Ownership có thể được chuyển giao, nhưng phải có một điểm bàn giao rõ ràng.

Một quy tắc đơn giản:

- Method tạo Socket chịu trách nhiệm đóng nếu không bàn giao.
- Khi chuyển Socket cho handler/task, handler nhận ownership và phải đóng.
- Caller không đóng socket đã chuyển cho một owner khác trừ khi cancellation protocol quy định.
- Pool sở hữu physical socket; caller sở hữu lease và phải trả lease.
- Server component sở hữu ServerSocket listener và đóng nó khi shutdown.
- Accepted socket có lifecycle riêng, không tự động được đóng chỉ vì listener đóng.

### 6.1. Client socket với connect timeout và read timeout

Ví dụ dưới đây giả định protocol trả đúng số byte đã biết. Socket được đóng ngay cả khi connect, write hoặc read thất bại.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;

byte[] exchange(
        InetSocketAddress endpoint,
        byte[] request,
        int expectedResponseBytes) throws IOException {

    try (Socket socket = new Socket()) {
        socket.connect(endpoint, 3_000);
        socket.setSoTimeout(5_000);

        OutputStream output = socket.getOutputStream();
        output.write(request);
        output.flush();

        InputStream input = socket.getInputStream();
        byte[] response = input.readNBytes(expectedResponseBytes);

        if (response.length != expectedResponseBytes) {
            throw new EOFException("Peer closed before full response arrived");
        }

        return response;
    }
}
~~~

Trong ví dụ:

- **connect timeout** giới hạn thời gian thiết lập kết nối.
- **SO_TIMEOUT** giới hạn thời gian một thao tác read đang block.
- try-with-resources đóng socket trên cả nhánh thành công và lỗi.
- Protocol framing quyết định số byte cần đọc; không dùng readAllBytes nếu peer giữ kết nối mở và không gửi EOF.

SO_TIMEOUT không phải deadline tổng cho toàn request. Nhiều lần read có thể mỗi lần chờ đủ timeout. Cần deadline monotonic ở tầng request và tính thời gian còn lại cho từng bước. Java Socket cổ điển cũng không cung cấp một write timeout portable tương đương SO_TIMEOUT; với write có thể block, cân nhắc non-blocking I/O, client API có deadline hoặc cancellation đóng socket theo contract.

### 6.2. Server accept và chuyển ownership cho worker

Listener sở hữu ServerSocket. Mỗi Socket được accept phải được chuyển cho handler hoặc đóng nếu không thể submit.

~~~java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

void acceptLoop(ServerSocket listener, Executor executor)
        throws IOException {

    while (!Thread.currentThread().isInterrupted()) {
        Socket client = listener.accept();

        try {
            executor.execute(() -> handleClient(client));
        } catch (RejectedExecutionException rejected) {
            try {
                client.close();
            } catch (IOException closeFailure) {
                rejected.addSuppressed(closeFailure);
            }
            throw rejected;
        }
    }
}

void handleClient(Socket client) {
    try (Socket socket = client) {
        socket.setSoTimeout(10_000);
        processProtocol(socket.getInputStream(), socket.getOutputStream());
    } catch (IOException failure) {
        recordClientFailure(failure);
    }
}
~~~

Đây là ví dụ minh họa ownership. Trong service thực tế, listener cần lifecycle shutdown riêng: đóng ServerSocket để giải phóng accept đang block, ngừng nhận task mới và chờ executor theo deadline. Nếu executor dùng chung, component chỉ được đóng accepted socket bị từ chối; không được shutdown toàn executor.

Nếu task submit thành công, handler là owner của client socket và đóng nó trong try-with-resources. Không giữ thêm reference để một component khác vô tình đóng giữa lúc handler đang dùng.

## 7. HTTP client và response body

HTTP client thường giữ connection pool để tái sử dụng TCP/TLS connection. Số connection ESTABLISHED cao có thể là bình thường nếu pool có max size và idle policy rõ.

Với response body dạng InputStream, phải consume hoặc close body:

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
~~~

Đóng body giải phóng resource gắn với response và cho phép HTTP client quản lý connection theo semantics của implementation. Nếu dùng BodyHandlers.ofString() hoặc ofByteArray(), body được materialize trước khi send trả về, nhưng cần lưu ý memory cost với payload lớn.

Với async request, completion stage phải xử lý response body ngay cả khi parent bị cancel hoặc xử lý lỗi. Không bỏ body reference trong callback. Nếu dùng WebSocket hoặc streaming response, kết nối sống lâu có thể hợp lệ nhưng cần close handshake, idle policy và owner rõ ràng.

HTTP/2 có thể multiplex nhiều stream trên một TCP connection. Một connection lâu năm không đồng nghĩa một request bị giữ lâu. Theo dõi logical stream/request và connection riêng biệt.

## 8. JDBC connection pool: lease khác physical socket

Khi dùng connection pool, ứng dụng mượn một logical Connection lease. Khi gọi close, pool thường trả lease về pool; physical TCP connection có thể vẫn mở để tái sử dụng.

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
         "select status from orders where id = ?")) {

    statement.setLong(1, orderId);

    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("status");
        }
    }
}
~~~

Không close Connection lease có thể làm pool cạn dù số socket vật lý không tăng. Cần theo dõi cả pool metrics lẫn socket state.

Các metric quan trọng:

- Active/leased connections.
- Idle connections.
- Pending borrowers.
- Connection acquisition latency và timeout.
- Usage/hold duration.
- Connection creation và validation failures.
- Physical connection age và idle duration nếu pool cung cấp.

Một connection active lâu có thể là transaction hợp lệ hoặc leak. Dùng leak detection threshold như tín hiệu điều tra, không tự động coi mọi lease vượt ngưỡng là lỗi; query dài hoặc transaction hợp lệ có thể cần thời gian.

### 8.1. Idle timeout, max lifetime và keepalive

Pool thường cung cấp các chính sách:

- **Maximum pool size:** giới hạn số physical connection.
- **Idle timeout:** đóng connection idle dư thừa sau một thời gian.
- **Maximum lifetime:** thay connection sau tuổi tối đa để tránh giữ socket qua giới hạn của proxy/database.
- **Keepalive/validation:** kiểm tra hoặc duy trì connection theo policy.
- **Acquisition timeout:** giới hạn thời gian caller chờ lease.

Chọn các giá trị theo timeout của database, load balancer, NAT và proxy. Max lifetime thường cần ngắn hơn giới hạn tuổi kết nối của dependency một khoảng an toàn nếu muốn pool chủ động recycle trước khi peer đóng. Không đặt keepalive quá dày vì probe cũng tiêu thụ network và tài nguyên.

### 8.2. Trả lease khi task bị hủy

Nếu task bị interrupt trong lúc query, driver cần phản hồi cancellation theo contract. Dùng try-with-resources để Connection, Statement và ResultSet được đóng khi method thoát. Có thể cần query timeout hoặc driver-specific cancel; chỉ interrupt thread không bảo đảm mọi JDBC driver dừng I/O ngay lập tức.

Không trả Connection về pool khi một thread khác vẫn đang sử dụng nó. Cancellation phải kết thúc thao tác trước khi lease được trả lại.

## 9. Kết nối giữ lâu bất thường: phân loại theo tuổi và hoạt động

Tuổi connection và idle duration là hai khái niệm khác nhau:

- **Connection age:** thời gian từ lúc TCP connection được tạo.
- **Idle duration:** thời gian từ lần hoạt động cuối.
- **Lease duration:** thời gian caller mượn connection từ pool.
- **Request duration:** thời gian một request/stream đang chạy.
- **Time since last successful I/O:** thời gian từ lần gửi/nhận dữ liệu thành công gần nhất.

Một connection có age 4 giờ nhưng traffic đều có thể hợp lệ. Connection age 20 phút và idle 19 phút có thể vượt idle policy. Một JDBC lease chỉ 30 giây nhưng vẫn giữ connection có thể bất thường nếu query đã xong.

Đặt policy riêng theo loại kết nối:

| Loại | Chính sách cần xem |
|---|---|
| HTTP keep-alive pool | Max idle, max lifetime, pool size, stale validation |
| WebSocket | Ping/pong, idle timeout, max session age, close handshake |
| gRPC stream | Deadline, keepalive, max connection age, graceful shutdown |
| JDBC pool | Max pool size, lease duration, idle timeout, max lifetime |
| Message broker | Heartbeat, consumer lifecycle, reconnect/backoff |
| Raw TCP client | Connect/read deadline, framing, heartbeat và close protocol |

## 10. Timeout và keepalive ở các tầng

Không có một timeout duy nhất giải quyết mọi kiểu kết nối bị giữ lâu.

### 10.1. Connect timeout

Giới hạn thời gian thiết lập TCP connection. Nếu không đặt, một lần connect có thể kéo dài đáng kể tùy network path và OS behavior.

### 10.2. Read timeout

Giới hạn thời gian một thao tác read block. Với Java Socket, SO_TIMEOUT áp dụng cho read; hết thời gian thường ném SocketTimeoutException nhưng không tự động đóng socket. Ứng dụng phải quyết định retry, tiếp tục hoặc close.

### 10.3. Request deadline

Giới hạn tổng thời gian cho DNS, connect, TLS handshake, gửi request, chờ response và đọc body. Deadline phải được truyền qua các bước; timeout riêng lẻ không được cộng vượt ngân sách tổng.

### 10.4. TCP keepalive

TCP keepalive là probe ở tầng hệ điều hành để phát hiện peer không còn phản hồi trên kết nối idle. Khoảng thời gian probe mặc định có thể dài và khác theo OS. Nó không thay thế application heartbeat hoặc request timeout.

### 10.5. Application heartbeat

WebSocket ping/pong, gRPC keepalive hoặc heartbeat của protocol giúp xác nhận peer ở tầng ứng dụng. Cần giới hạn tần suất, timeout và hành vi khi heartbeat thất bại. Không gửi heartbeat liên tục tới mọi connection nếu workload và network policy không yêu cầu.

### 10.6. Idle timeout và maximum lifetime

Idle timeout đóng connection không có hoạt động trong khoảng thời gian chính sách. Maximum lifetime recycle connection theo tuổi kể cả khi nó vẫn hoạt động, thường dùng để tránh giới hạn tuổi từ proxy/database hoặc phân phối lại kết nối.

Timeout phải phối hợp giữa client, pool, proxy, load balancer và server. Nếu server đóng sau 60 giây idle nhưng client pool giữ 5 phút, caller có thể mượn stale connection rồi gặp reset. Đặt client idle timeout thấp hơn server idle timeout một khoảng phù hợp hoặc bật validation/keepalive theo contract.

## 11. Phát hiện leak từ file descriptor và socket state

### 11.1. Linux

Các lệnh thường dùng:

~~~bash
ss -tanp
ss -s
lsof -nP -p <pid> -iTCP
ls -l /proc/<pid>/fd
cat /proc/<pid>/limits
~~~

- **ss -tanp** hiển thị TCP socket và process association khi quyền cho phép.
- **ss -s** tóm tắt socket state.
- **lsof** liên kết socket với process/file descriptor.
- **/proc/<pid>/fd** liệt kê descriptor mà process đang giữ.
- **/proc/<pid>/limits** hiển thị giới hạn resource, gồm open files.

Đếm descriptor có thể dùng:

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

Đây là tổng FD, không chỉ socket. Muốn đếm socket, xem symlink target có dạng socket inode hoặc lọc bằng lsof/ss. Lệnh cần quyền phù hợp và kết quả có thể thay đổi trong lúc đọc vì process vẫn mở/đóng descriptor.

### 11.2. Windows

PowerShell có thể nhóm TCP connection theo state và process owner:

~~~powershell
Get-NetTCPConnection -OwningProcess <pid> |
    Group-Object State |
    Select-Object Name, Count
~~~

Có thể dùng:

~~~powershell
netstat -ano
~~~

PID trong output giúp đối chiếu process. Quyền quản trị, phiên bản Windows và network namespace có thể ảnh hưởng dữ liệu nhìn thấy.

### 11.3. Container và network namespace

Trong container, chạy công cụ ở đúng PID/network namespace hoặc dùng host-level tooling để xem process tương ứng. Một socket có thể không xuất hiện trong namespace khác. Đối chiếu PID container với host PID và quyền truy cập /proc.

Không so sánh số socket trong container với toàn host nếu phạm vi namespace khác nhau. Cũng cần tính file descriptor limit của process/container và ephemeral port range của node.

## 12. Đọc mẫu TCP state để khoanh vùng

Một vài mẫu thường gặp:

| Mẫu quan sát | Hướng điều tra |
|---|---|
| CLOSE_WAIT tăng theo thời gian | Ứng dụng không close sau EOF, response/stream bị bỏ quên |
| ESTABLISHED tăng nhưng pool idle/active không giải thích được | Socket ngoài pool, task orphan hoặc client chưa đóng |
| ESTABLISHED idle vượt policy | Keep-alive mismatch, pool idle timeout hoặc heartbeat |
| TIME_WAIT rất cao | Connection churn, thiếu reuse, client mở/đóng liên tục |
| SYN_SENT tăng | Connect timeout, endpoint không phản hồi, routing/firewall |
| FD count tăng nhưng socket count ổn định | Leak file, pipe, event handle hoặc resource không phải socket |
| Pool active cao, pending tăng, socket count ổn định | Lease bị giữ, query chậm hoặc pool nhỏ hơn workload |
| Socket count cao nhưng request thấp | Idle pool quá lớn, long-lived stream hoặc orphan connection |

Đây là tín hiệu điều tra, không phải chẩn đoán chắc chắn. Chụp nhiều snapshot theo thời gian và đối chiếu với application metrics.

## 13. Metrics để phát hiện socket leak sớm

Nên thu thập ở cả process, network client và pool.

| Metric | Ý nghĩa |
|---|---|
| process_open_fds | Tổng file descriptor process đang giữ |
| process_fd_limit | Giới hạn descriptor |
| tcp_connections_by_state | Số TCP connection theo state |
| sockets_open | Socket handle đang mở theo component |
| connection_age | Tuổi connection |
| connection_idle_duration | Thời gian từ lần I/O cuối |
| active_connections | Connection đang phục vụ |
| idle_connections | Connection pool đang giữ nhưng không mượn |
| pending_borrowers | Caller đang chờ connection |
| connection_acquire_duration | Thời gian lấy connection |
| connection_lease_duration | Thời gian giữ lease |
| connect_latency | Thời gian thiết lập connection |
| tls_handshake_duration | Thời gian TLS handshake |
| read_timeout_total | Số lần read timeout |
| connection_reset_total | Số kết nối bị reset |
| connection_close_total | Số lần đóng theo component/reason |
| rejected_connections_total | Số kết nối bị từ chối do capacity |

Không đưa remote IP, port, socket ID, request ID hoặc connection ID có cardinality cao vào metric labels. Dùng label bounded như service, pool, dependency name, protocol và connection role. Trace/log có thể giữ peer address khi cần điều tra và được bảo vệ phù hợp.

### 13.1. Theo dõi xu hướng, không chỉ snapshot

Một pool có 100 idle connection có thể là bình thường nếu max size là 100 và service vừa trải qua burst. Nếu số connection tăng đều từ 10 lên 100 rồi 200 trong khi cấu hình max là 100, có thể có nhiều pool instance hoặc socket ngoài pool.

Theo dõi:

- Current value và peak.
- Rate of change.
- Tuổi lớn nhất và idle duration lớn nhất.
- Số connection vượt idle/lifetime policy.
- Chênh lệch giữa OS socket count và pool-reported physical connections.
- Tốc độ mở/đóng connection.
- FD usage so với process limit.

Nếu FD usage tiến gần limit, ứng dụng có thể gặp lỗi mở file/socket mới, dù CPU và heap vẫn bình thường.

## 14. Quy trình điều tra socket leak

### Bước 1: Xác định process và giới hạn

Ghi nhận PID, container/namespace, open FD count và file descriptor limit. Xác định service có bao nhiêu listener, pool và client component.

### Bước 2: Chụp TCP state và peer

Dùng ss/lsof hoặc công cụ nền tảng để nhóm connection theo state, local port, remote endpoint và owning process. Phân biệt listener, outbound client và accepted socket.

### Bước 3: So với metric ứng dụng

Đối chiếu socket count với HTTP/JDBC/broker pool size, active/idle/pending và số request/stream đang chạy. Chênh lệch lớn có thể chỉ ra socket được mở ngoài pool hoặc pool metrics không bao phủ mọi client.

### Bước 4: Tìm nhóm bất thường

Ưu tiên CLOSE_WAIT tăng, ESTABLISHED idle vượt policy, FD count tăng không giảm hoặc connection age vượt max lifetime. Không coi TIME_WAIT đơn lẻ là FD leak.

### Bước 5: Correlate với thread/task

Chụp thread dump và tìm worker đang block ở socket read, TLS handshake, JDBC, HTTP body hoặc queue. Đối chiếu stack trace với connection owner và request trace.

### Bước 6: Tìm call path không cleanup

Kiểm tra exception, timeout, cancellation, rejection và callback paths. Tìm nơi mở socket/response/lease mà không có try-with-resources hoặc completion cleanup.

### Bước 7: Sửa và kiểm chứng

Thêm owner rõ ràng, timeout, pool limits và cleanup. Chạy tải đại diện, sau khi tải giảm xác minh FD/socket count có quay về mức nền và không tăng qua nhiều chu kỳ.

## 15. Ví dụ: CLOSE_WAIT tăng sau khi peer đóng

Một HTTP client hoặc raw TCP client có thể đọc EOF nhưng không thoát khỏi handler hoặc không đóng socket. Điều tra:

1. Xác định socket CLOSE_WAIT thuộc PID và component nào.
2. Tìm thread hoặc task đang xử lý socket đó.
3. Kiểm tra code có đọc EOF và kết thúc vòng lặp không.
4. Kiểm tra mọi nhánh exception/cancellation có chạy cleanup không.
5. Kiểm tra response body/stream có bị bỏ quên không.
6. Đặt read timeout và deadline nếu protocol có thể chờ vô hạn.
7. Đảm bảo handler đóng socket trong finally/try-with-resources.
8. Chạy lại workload và xác minh CLOSE_WAIT giảm về mức nền.

Ví dụ vòng đọc cần kết thúc khi EOF:

~~~java
void copyUntilEof(InputStream input, OutputStream output)
        throws IOException {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
    output.flush();
}
~~~

Hàm trên chỉ kết thúc khi peer gửi EOF hoặc read ném lỗi/timeout. Nếu protocol dùng keep-alive và không gửi EOF giữa các message, phải dùng framing (length prefix, delimiter hoặc protocol parser) thay vì đọc tới EOF. Socket owner bên ngoài vẫn phải đóng socket khi session kết thúc.

## 16. Ngăn connection leak trong client và server

Một số quy tắc thực hành:

- Mở socket trong scope có owner và close rõ ràng.
- Đặt connect timeout, read timeout và deadline tổng.
- Đóng response body của HTTP client.
- Trả JDBC lease trong try-with-resources.
- Giới hạn pool size, idle duration và maximum lifetime.
- Đóng accepted socket nếu executor reject task.
- Đóng ServerSocket để giải phóng accept đang block khi shutdown.
- Không giữ connection khi xử lý công việc CPU dài hoặc chờ user.
- Không tạo kết nối mới cho từng request nếu protocol/pool hỗ trợ reuse.
- Có backoff khi reconnect để tránh connection storm.
- Dùng heartbeat và idle timeout cho protocol long-lived.
- Không dựa vào garbage collection/finalization để đóng socket.

## 17. Socket, ephemeral port và file descriptor limit

Mỗi outbound TCP connection thường dùng một local ephemeral port và một file descriptor. Có hai loại áp lực khác nhau:

- **FD exhaustion:** process chạm giới hạn open files; không mở thêm socket/file được.
- **Ephemeral port exhaustion:** không còn tuple/port phù hợp cho kết nối outbound mới, thường thấy rõ khi mở/đóng kết nối quá nhanh tới cùng destination.

Một process có thể còn FD nhưng gặp lỗi tạo kết nối do ephemeral port pressure. Ngược lại, process có thể cạn FD dù port range còn rộng.

Giải pháp cần dựa trên nguyên nhân:

- Reuse connection qua pool/keep-alive.
- Giới hạn số connection đồng thời.
- Đặt connect timeout và retry backoff.
- Giảm connection churn.
- Theo dõi FD limit và ephemeral port usage.
- Tránh mở socket mới trong mỗi vòng retry.
- Không tùy tiện tăng ulimit hoặc port range khi chưa kiểm tra capacity hệ thống.

## 18. Graceful shutdown và đóng kết nối

Khi service shutdown:

1. Ngừng nhận request/kết nối mới.
2. Đóng listener hoặc ngừng accept.
3. Ngừng cấp lease mới từ pool.
4. Cho request/stream đang chạy thời gian hoàn tất theo deadline.
5. Hủy task còn lại theo cancellation policy.
6. Đóng socket do component sở hữu và giải phóng pool.
7. Chờ executor và connection manager terminated.
8. Ghi nhận connection còn mở sau deadline.

Đóng listener không tự động đóng mọi accepted socket. Pool hoặc HTTP client cần được đóng theo lifecycle của owner. Với WebSocket/gRPC, có thể cần gửi close handshake/goaway hoặc graceful shutdown protocol trước khi đóng TCP.

Không để shutdown chờ vô hạn một peer im lặng. Deadline và cancellation phải truyền tới operation đang giữ socket.

## 19. Những sai lầm thường gặp

- **Coi mọi ESTABLISHED lâu là leak:** có thể là keep-alive hoặc long-lived stream hợp lệ.
- **Coi TIME_WAIT là FD leak:** thường là state do kernel giữ sau active close.
- **Bỏ qua CLOSE_WAIT tăng:** có thể ứng dụng chưa đóng sau khi peer gửi FIN.
- **Chỉ xem socket count:** cần so với FD, pool, request và thread/task metrics.
- **Không đặt connect/read timeout:** task có thể giữ socket vô hạn.
- **Coi SO_TIMEOUT là deadline request:** timeout áp dụng cho một lần read block.
- **Quên close HTTP response body:** connection có thể không được tái sử dụng hoặc resource bị giữ.
- **Quên trả JDBC lease:** pool có thể cạn dù physical socket count ổn định.
- **Shutdown shared executor hoặc client từ request:** phá hủy tài nguyên của component khác.
- **Không đóng accepted socket khi task bị reject:** socket không có handler owner.
- **Dựa vào GC để thu hồi socket:** cleanup không xác định thời điểm.
- **Bật TCP keepalive và cho rằng đã có application heartbeat:** hai cơ chế khác tầng.
- **Retry connect không backoff:** có thể tạo connection storm và ephemeral port pressure.
- **Tăng FD limit mà không tìm leak:** chỉ trì hoãn sự cố.
- **Không tính namespace/container:** số liệu host và process có thể không cùng phạm vi.

## 20. Checklist nhận diện và ngăn socket leak

- [ ] Mỗi Socket/SocketChannel có owner và điểm close rõ ràng.
- [ ] Listener, accepted socket và outbound socket có lifecycle riêng.
- [ ] Mọi nhánh success, exception, timeout, cancellation và rejection đều cleanup.
- [ ] HTTP response body được consume hoặc close.
- [ ] JDBC Connection lease được trả về pool.
- [ ] Pool có max size, idle timeout, max lifetime và acquisition timeout.
- [ ] Có connect timeout, read timeout và request deadline.
- [ ] Long-lived connection có owner, heartbeat/idle policy và close protocol.
- [ ] Theo dõi FD count, FD limit và TCP state theo process.
- [ ] Phân biệt CLOSE_WAIT, TIME_WAIT, FIN_WAIT_2 và ESTABLISHED.
- [ ] Đối chiếu OS socket count với pool metrics và application in-flight work.
- [ ] Theo dõi connection age, idle duration, lease duration và pending borrowers.
- [ ] Kiểm tra ephemeral port pressure và connection churn.
- [ ] Có reconnect backoff và giới hạn concurrency.
- [ ] Shutdown có deadline, đóng listener và chờ connection owner kết thúc.
- [ ] Chạy load/soak test và xác minh socket count trở về mức nền sau tải.

## 21. Nguyên tắc áp dụng

- Socket là tài nguyên kernel có giới hạn; mỗi kết nối cần owner và lifecycle rõ.
- Phân biệt application handle, OS socket và logical connection/lease.
- Kết nối sống lâu không tự động là leak; đánh giá theo age, idle duration, traffic và policy của protocol.
- CLOSE_WAIT kéo dài thường hướng tới thiếu close ở phía ứng dụng; TIME_WAIT thường là kernel state sau active close.
- ESTABLISHED idle có thể là pool hoặc session hợp lệ; đối chiếu với owner và idle timeout.
- Dùng try-with-resources cho socket và trả connection lease trong mọi đường đi.
- Đặt connect timeout, read timeout, deadline tổng, pool limit và reconnect backoff.
- Đóng response body, accepted socket bị reject và listener khi shutdown.
- Theo dõi FD, TCP state, connection pool, task/thread và ephemeral port cùng nhau.
- Kiểm chứng sau tải rằng số socket/FD giảm về mức nền và không tăng dần qua nhiều chu kỳ.

Nhận diện socket leak cần kết hợp trạng thái TCP, số file descriptor, tuổi/idle duration và metric ở tầng pool/task. Khi mỗi kết nối có owner, timeout và cleanup rõ ràng, ứng dụng có thể tái sử dụng kết nối dài hạn hợp lệ mà vẫn phát hiện được socket bị bỏ quên, connection pool cạn hoặc tài nguyên mạng tăng ngoài ngân sách.
