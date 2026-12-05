# Connect timeout, read timeout và idle timeout

## Vì sao một timeout duy nhất không đủ cho kết nối mạng?

Một request mạng đi qua nhiều giai đoạn: phân giải DNS, lấy connection từ pool, thiết lập TCP, bắt tay TLS, gửi request, chờ dữ liệu phản hồi, đọc response và trả connection về pool. Mỗi giai đoạn có thể chờ vì một nguyên nhân khác nhau. Nếu chỉ đặt một timeout ở một API, các giai đoạn còn lại có thể vẫn chờ vô hạn hoặc giữ tài nguyên lâu hơn deadline của request.

Ba khái niệm thường bị nhầm lẫn là:

- **Connect timeout**: giới hạn thời gian thiết lập kết nối tới endpoint.
- **Read timeout**: giới hạn thời gian một thao tác đọc đang block chờ dữ liệu.
- **Idle timeout**: giới hạn khoảng thời gian kết nối hoặc tác vụ không có hoạt động theo định nghĩa của ứng dụng/pool/server.

Chúng không thay thế lẫn nhau. Connect timeout không giới hạn thời gian đọc response; read timeout không giới hạn tổng thời gian tải một file; idle timeout của connection pool không phải TCP keepalive. Một dịch vụ cần deadline tổng cho request và timeout riêng cho từng dependency, đồng thời có chính sách đóng/release resource khi hết hạn.

## 1. Các giai đoạn trong vòng đời một kết nối

Một request TCP/TLS/HTTP điển hình có thể gồm:

1. Resolve hostname thành địa chỉ IP.
2. Chờ connection pool cấp một connection có thể dùng.
3. Thiết lập TCP connection.
4. Thực hiện TLS handshake nếu dùng HTTPS.
5. Gửi request hoặc protocol frame.
6. Chờ byte đầu tiên của response.
7. Đọc response body; có thể có nhiều lần read.
8. Đóng hoặc trả connection về pool.
9. Nếu connection được giữ lại, nó có thể ở trạng thái idle trước khi được tái sử dụng hoặc eviction.

```mermaid
flowchart TD
    A[Request bắt đầu] --> B[DNS resolution]
    B --> C[Acquire connection từ pool]
    C --> D[TCP connect]
    D --> E[TLS handshake nếu có]
    E --> F[Send request]
    F --> G[Wait/read response]
    G --> H[Consume body]
    H --> I{Connection reusable?}
    I -->|Có| J[Return to pool]
    I -->|Không| K[Close connection]
    J --> L[Idle trong pool]
    L --> M[Reuse hoặc idle eviction]
```

Mỗi bước cần timeout phù hợp. Deadline tổng phải bao trùm cả thời gian chờ pool, DNS, TCP, TLS, gửi/đọc và xử lý cần thiết; nếu chỉ đặt timeout cho TCP connect thì request vẫn có thể treo ở một bước khác.

## 2. Connect timeout

### 2.1. Connect timeout giới hạn điều gì?

Connect timeout là thời gian tối đa cho thao tác thiết lập kết nối tới endpoint. Với TCP, client gửi yêu cầu kết nối và chờ quá trình kết nối hoàn tất hoặc thất bại. Lỗi có thể do host không reachable, port không lắng nghe, firewall drop packet hoặc mạng bị mất gói.

Connect timeout không phải timeout cho toàn bộ request. Sau khi TCP connection thành công, client vẫn có thể bị treo ở TLS handshake, gửi request, chờ response hoặc đọc body nếu các giai đoạn đó không có timeout riêng.

### 2.2. Đặt connect timeout với java.net.Socket

`Socket.connect(SocketAddress endpoint, int timeout)` nhận timeout theo millisecond:

```java
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;

String fetch(String host, int port) throws Exception {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 1_500);
        socket.setSoTimeout(3_000);

        InputStream input = socket.getInputStream();
        byte[] buffer = new byte[8 * 1024];
        int count = input.read(buffer);
        if (count < 0) {
            return "EOF";
        }
        return new String(buffer, 0, count, java.nio.charset.StandardCharsets.UTF_8);
    }
}
```

Trong ví dụ, TCP connect có giới hạn 1,5 giây; mỗi thao tác read có giới hạn chờ 3 giây. Đây là hai giới hạn độc lập. `Socket.connect(..., 0)` có nghĩa không đặt timeout cho connect. Tránh dùng zero nếu ứng dụng cần thời gian phản hồi hữu hạn.

Đoạn code chỉ đọc phần dữ liệu đầu tiên mà socket trả về; nó minh họa cách đặt connect/read timeout, không phải parser hoàn chỉnh cho một response. Protocol thực tế cần framing/EOF delimiter hoặc content length và vòng lặp đọc đúng toàn bộ message.

Nếu connect timeout hết hạn, API thường ném `SocketTimeoutException`; lỗi kết nối khác có thể là `ConnectException`, `NoRouteToHostException` hoặc `SocketException` tùy nguyên nhân và hệ điều hành.

### 2.3. DNS không nhất thiết nằm trong connect timeout

Khi tạo `new InetSocketAddress(host, port)`, việc phân giải hostname có thể diễn ra trước khi gọi `Socket.connect()`. Thời gian DNS vì vậy không nhất thiết được tính trong timeout truyền vào `connect()`.

Nếu DNS resolver chậm, request có thể vượt deadline dù TCP connect timeout ngắn. Cần đo DNS riêng, dùng resolver/client có timeout phù hợp hoặc giới hạn deadline tổng ở tầng gọi. Với nhiều địa chỉ IP, client có thể thử nhiều endpoint theo chiến lược riêng; tổng thời gian cũng có thể lớn hơn một lần connect timeout.

### 2.4. TLS handshake là một giai đoạn khác

TCP connect thành công chưa có nghĩa HTTPS sẵn sàng. TLS handshake còn trao đổi certificate, key material và protocol negotiation. Nếu handshake bị chậm, connect timeout TCP không tự giới hạn giai đoạn đó.

Với `SSLSocket`, có thể cấu hình socket read timeout trước khi gọi `startHandshake()` để giới hạn một số thao tác đọc blocking trong handshake; hành vi cụ thể cần xác nhận theo provider/JDK. HTTP client cấp cao có thể quản lý TLS handshake nội bộ và cung cấp request/connect timeout theo contract riêng.

Đừng coi một giá trị `connectTimeout` trong mọi thư viện là timeout cho cả DNS + TCP + TLS. Đọc contract của client đang dùng và kiểm thử trên đúng JDK/provider.

## 3. Read timeout

### 3.1. Read timeout giới hạn một lần chờ đọc

Read timeout giới hạn thời gian một thao tác đọc blocking chờ dữ liệu. Với `java.net.Socket`, gọi `setSoTimeout(milliseconds)` để đặt timeout cho `InputStream.read()`.

```java
socket.setSoTimeout(2_000);
int count = socket.getInputStream().read(buffer);
```

Nếu không có dữ liệu trong khoảng chờ cho phép, thao tác read ném `SocketTimeoutException`. Giá trị `0` nghĩa là vô hạn. Timeout này không tự đóng socket; ứng dụng có thể quyết định retry read, gửi protocol ping hoặc đóng connection tùy state của protocol.

### 3.2. Read timeout không phải tổng thời gian đọc response

Giả sử read timeout là 2 giây và server gửi một phần dữ liệu mỗi 1,5 giây. Mỗi lần read có thể nhận dữ liệu trước khi timeout, sau đó lần read tiếp theo lại bắt đầu một khoảng chờ mới. Toàn bộ response có thể kéo dài rất lâu dù không có lần read nào vượt 2 giây.

Do đó, cần phân biệt:

- **Per-read timeout**: giới hạn một lần chờ dữ liệu.
- **Response/body deadline**: giới hạn tổng thời gian nhận toàn bộ response.
- **Idle timeout**: giới hạn khoảng thời gian không có tiến triển/hoạt động theo định nghĩa cụ thể.

Với file download hoặc protocol nhiều frame, nên có deadline tổng hoặc idle deadline được cập nhật theo tiến triển, không chỉ đặt `SO_TIMEOUT` cố định.

### 3.3. Đọc đủ một frame với deadline tổng

Nếu protocol cần đúng `length` byte, một lần `read()` không bảo đảm trả đủ số byte đó. Có thể lặp và đặt timeout cho mỗi lần read bằng thời gian còn lại của deadline:

```java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

static byte[] readExactly(
        Socket socket,
        int length,
        long timeout,
        TimeUnit unit) throws IOException {

    if (length < 0 || timeout <= 0) {
        throw new IllegalArgumentException("Invalid length or timeout");
    }

    long deadline = System.nanoTime() + unit.toNanos(timeout);
    byte[] result = new byte[length];
    InputStream input = socket.getInputStream();
    int offset = 0;

    while (offset < length) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new SocketTimeoutException("Frame deadline exceeded");
        }

        long millis = Math.max(1,
                TimeUnit.NANOSECONDS.toMillis(remaining));
        int readTimeout = (int) Math.min(Integer.MAX_VALUE, millis);
        socket.setSoTimeout(readTimeout);

        int count = input.read(result, offset, length - offset);
        if (count < 0) {
            throw new EOFException("Connection closed before frame completed");
        }
        offset += count;
    }

    return result;
}
```

Deadline dùng `System.nanoTime()` để đo thời gian trôi qua, tránh phụ thuộc đồng hồ hệ thống. `SO_TIMEOUT` có đơn vị millisecond nên thời gian còn lại được làm tròn tối thiểu lên khoảng 1 ms; thời gian thực tế có thể lệch nhẹ do scheduler/OS. Trong production, cần kiểm tra timeout range và overflow khi chuyển `Duration` thành nanoseconds.

Ví dụ này giới hạn tổng thời gian đọc frame, kể cả khi peer gửi từng phần nhỏ. Với protocol có nhiều frame, có thể đặt deadline riêng cho mỗi frame và deadline tổng cho toàn request.

### 3.4. Read timeout không giới hạn write

`Socket.setSoTimeout()` chỉ áp dụng cho thao tác read blocking. Nó không đặt write timeout cho `OutputStream.write()`. Nếu peer không đọc dữ liệu, TCP send buffer có thể đầy và write có thể block theo hành vi OS/API.

Muốn giới hạn write, dùng client/channel có write timeout hoặc API non-blocking với `Selector` và deadline. Không giả định read timeout tự bảo vệ cả hai chiều truyền dữ liệu.

`SO_TIMEOUT` gắn với blocking read qua socket stream; không nên giả định nó tạo timeout cho `SocketChannel.read()` trong mọi chế độ. Với NIO non-blocking, dùng `Selector` và tự tính deadline; với asynchronous channel/client, dùng timeout/cancellation contract của API đó.

## 4. Idle timeout

Idle timeout là khoảng thời gian kết nối hoặc tác vụ không có hoạt động theo một định nghĩa được chọn. Có nhiều loại idle timeout khác nhau; cần ghi rõ đang nói về idle của request, socket, pool hay server.

### 4.1. Application-level idle timeout

Ứng dụng có thể coi connection là idle nếu không nhận/gửi byte hoặc không có tiến triển trong một khoảng thời gian. Ví dụ, một protocol streaming cần nhận ít nhất một heartbeat hoặc data frame mỗi 30 giây.

Application-level idle timeout thường được thực hiện bằng cách lưu thời điểm hoạt động gần nhất và tính thời gian còn lại trước mỗi lần chờ. Nếu quá hạn, ứng dụng hủy task và đóng resource đúng ownership.

Với socket read, `SO_TIMEOUT` cố định có thể giúp phát hiện một lần read chờ quá lâu. Nhưng nếu muốn idle tính từ lần nhận byte gần nhất, cần cập nhật last-activity khi có tiến triển và đặt timeout theo phần thời gian còn lại. Nếu ứng dụng xử lý dữ liệu trong 10 giây trước khi gọi read tiếp theo, việc đặt lại `SO_TIMEOUT=30s` ngay trước lần read sẽ không phản ánh 10 giây đã trôi qua.

Ví dụ vòng lặp sau đặt `SO_TIMEOUT` theo thời gian còn lại kể từ lần nhận dữ liệu gần nhất. Thời gian xử lý chunk cũng nằm trong khoảng idle vì `lastProgress` chỉ được cập nhật khi read có dữ liệu:

```java
import java.io.InputStream;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

long idleNanos = TimeUnit.SECONDS.toNanos(30);
long lastProgress = System.nanoTime();
byte[] buffer = new byte[8 * 1024];
InputStream input = socket.getInputStream();

while (true) {
    long remaining = idleNanos - (System.nanoTime() - lastProgress);
    if (remaining <= 0) {
        throw new SocketTimeoutException("No read progress within idle limit");
    }

    long millis = Math.max(1, TimeUnit.NANOSECONDS.toMillis(remaining));
    socket.setSoTimeout((int) Math.min(Integer.MAX_VALUE, millis));

    int count = input.read(buffer);
    if (count < 0) {
        break; // Peer đóng luồng bình thường.
    }
    if (count > 0) {
        lastProgress = System.nanoTime();
        processChunk(buffer, count);
    }
}
```

Đây là idle deadline theo tiến triển đọc mà ứng dụng quan sát được, không phải timestamp chính xác lúc byte tới card mạng. Nếu cần đo idle hai chiều, cập nhật hoạt động khi cả read và write thành công; `SO_TIMEOUT` chỉ giúp chặn read, còn write vẫn cần cơ chế riêng.

### 4.2. Idle timeout của connection pool

Connection pool giữ các connection đã mở để tái sử dụng. Một connection idle là connection đang nằm trong pool và không được borrower sử dụng.

Pool có thể:

- Đóng connection nếu idle lâu hơn `idleTimeout`.
- Giữ tối thiểu một số connection idle (`minimumIdle`).
- Kiểm tra connection trước khi cấp hoặc chạy keepalive/validation.
- Đóng connection khi đạt `maxLifetime`.

Idle eviction giúp giải phóng socket/FD và tránh giữ connection không cần thiết. Đây là chính sách của pool, không phải read timeout của socket. Các tên cấu hình và semantics phụ thuộc thư viện pool.

### 4.3. Server-side idle timeout

Server, reverse proxy, load balancer hoặc API gateway có thể đóng connection nếu không có request/byte trong thời gian cấu hình. Client cần xử lý connection đã bị peer đóng hoặc reset khi tái sử dụng.

Idle timeout ở server/proxy và pool client phải phối hợp. Nếu pool giữ connection lâu hơn server cho phép, client có thể lấy phải stale connection. Có thể đặt client max idle thấp hơn giới hạn server/proxy một khoảng an toàn, bật validation/keepalive phù hợp và xử lý lỗi kết nối cũ bằng retry có điều kiện.

### 4.4. TCP keepalive không phải application idle timeout

TCP keepalive là cơ chế ở tầng TCP để kiểm tra peer còn phản hồi sau thời gian connection không có traffic. Nó thường dùng probe sau một khoảng idle dài và có thể cần nhiều lần retry. Thời gian phụ thuộc OS socket options và cấu hình hệ thống.

TCP keepalive:

- Có thể phát hiện một số peer chết hoặc đường mạng bị đứt khi connection im lặng.
- Không đảm bảo phát hiện nhanh trong vài giây nếu cấu hình mặc định dài.
- Không kiểm tra ứng dụng remote còn xử lý request hay không.
- Không thay thế request timeout, read timeout hoặc heartbeat ở tầng ứng dụng.

HTTP keep-alive lại nói về việc giữ connection để tái sử dụng cho nhiều request. Đây là khái niệm khác TCP keepalive. Đừng dùng cùng một từ “keepalive” mà không chỉ rõ tầng protocol.

## 5. So sánh các timeout

| Timeout | Bắt đầu tính từ | Kết thúc khi | Thường cấu hình ở |
|---|---|---|---|
| DNS timeout | Bắt đầu resolve hostname | Có địa chỉ hoặc resolve lỗi | Resolver/runtime/client |
| Pool acquisition timeout | Request xin connection | Có connection hoặc hết thời gian | Connection pool |
| Connect timeout | Bắt đầu kết nối endpoint | TCP connect thành công hoặc lỗi | Socket/HTTP client |
| TLS handshake timeout | Bắt đầu TLS handshake | Handshake hoàn tất hoặc lỗi | TLS/socket/client |
| Read timeout | Một thao tác read bắt đầu chờ | Có dữ liệu hoặc timeout | Socket/client/driver |
| Write timeout | Một thao tác ghi bắt đầu chờ | Ghi được hoặc timeout | Client/channel cụ thể |
| Request/response timeout | Request bắt đầu theo contract client | Request/response hoàn tất hoặc timeout | HTTP/RPC client |
| Idle timeout | Lần hoạt động gần nhất hoặc lúc connection vào pool | Có hoạt động lại hoặc bị đóng/evict | Application/pool/server |
| Max lifetime | Connection được tạo | Đến tuổi tối đa | Connection pool |
| Overall deadline | Request/task bắt đầu | Toàn bộ công việc hoàn tất | Application/request context |

Không phải client nào cũng cung cấp một option riêng cho mọi hàng. Nếu thiếu timeout ở một tầng, cần chọn API khác, đặt deadline bao ngoài hoặc thay đổi cách thực hiện I/O.

## 6. Thiết kế timeout tổng và truyền deadline

### 6.1. Timeout riêng không tự cộng thành deadline tổng

Giả sử connect timeout 2 giây, read timeout 3 giây và request thực hiện 10 lần read. Request có thể kéo dài lâu hơn 3 giây vì mỗi read có thể nhận một phần dữ liệu trước timeout. DNS, pool acquisition và TLS handshake còn có thể cộng thêm thời gian.

Deadline tổng giới hạn thời gian toàn request. Trước mỗi bước, tính thời gian còn lại và truyền phần còn lại cho dependency. Khi deadline hết, không bắt đầu thao tác mới; hủy thao tác đang chờ theo API và cleanup resource.

### 6.2. Tính thời gian còn lại bằng monotonic clock

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    static Deadline after(Duration duration) {
        if (duration.isNegative() || duration.isZero()) {
            throw new IllegalArgumentException("duration must be positive");
        }
        return new Deadline(System.nanoTime() + duration.toNanos());
    }

    Duration remaining() throws TimeoutException {
        long nanos = deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new TimeoutException("Overall deadline exceeded");
        }
        return Duration.ofNanos(nanos);
    }
}
```

Đây là ví dụ đơn giản cho deadline ngắn hơn giới hạn overflow của phép cộng nanoseconds. Với thời hạn cực dài hoặc API dùng duration khác, cần kiểm tra overflow và clamp giá trị theo giới hạn API.

### 6.3. Ví dụ phân bổ budget

Một request có deadline 5 giây có thể phân bổ:

| Giai đoạn | Budget tối đa ban đầu |
|---|---:|
| DNS | 300 ms |
| Pool acquire | 400 ms |
| TCP connect | 800 ms |
| TLS handshake | 700 ms |
| Request/response và body | Phần thời gian còn lại |

Các giá trị này chỉ là ví dụ. Không cộng cứng timeout ở từng bước rồi quên overhead xử lý. Mỗi bước phải dùng `min(configuredTimeout, remainingDeadline)`; nếu phần còn lại không đủ thì dừng sớm.

## 7. Cấu hình timeout trong Java API

### 7.1. java.net.Socket

| API | Chức năng |
|---|---|
| `socket.connect(endpoint, timeout)` | Connect timeout tính bằng millisecond; `0` là vô hạn |
| `socket.setSoTimeout(timeout)` | Timeout cho blocking read; `0` là vô hạn |
| `socket.setKeepAlive(true)` | Bật TCP keepalive; thời gian probe do OS/configuration chi phối |
| `socket.setTcpNoDelay(true)` | Tắt Nagle; không phải timeout |
| `socket.close()` | Đóng socket và giải phóng tài nguyên |

Java `Socket` API không cung cấp một `setWriteTimeout()` portable tương tự `setSoTimeout()`. Với write deadline, cân nhắc NIO non-blocking, async client hoặc thư viện có write timeout rõ.

### 7.2. java.net.http.HttpClient

Với JDK `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`connectTimeout` áp dụng khi client cần thiết lập connection mới. `HttpRequest.timeout` giới hạn thời gian request theo contract của JDK client. Nếu connection được tái sử dụng, connect timeout có thể không được dùng cho request đó. Kiểm tra JDK đang triển khai và phân biệt request timeout với timeout của xử lý body tùy BodyHandler.

Với `sendAsync()`, caller có thể dùng `orTimeout()` hoặc scheduler/deadline để giới hạn chờ future, nhưng timeout ở future không nhất thiết dừng mọi hoạt động network ngay lập tức. Dùng cancellation API của client và đóng response body/resource theo ownership.

### 7.3. JDBC và connection pool

Trong JDBC, các timeout khác nhau phục vụ các giai đoạn khác nhau:

- Pool acquisition timeout: chờ connection từ pool.
- `Connection.setNetworkTimeout(executor, milliseconds)`: giới hạn thời gian chờ phản hồi từ database/network theo contract JDBC/driver.
- `Statement.setQueryTimeout(seconds)`: giới hạn thời gian thực thi query theo driver/database support.
- Login timeout: giới hạn quá trình thiết lập kết nối theo DriverManager/DataSource implementation.

Pool như HikariCP còn có các cấu hình `connectionTimeout`, `idleTimeout`, `maxLifetime` và `keepaliveTime`. Đây là cấu hình pool, không đồng nghĩa với JDBC query timeout hoặc TCP keepalive. Giá trị và điều kiện áp dụng cần đọc theo phiên bản pool đang dùng.

### 7.4. Không gom tất cả timeout vào một tên chung

Khi cấu hình, dùng tên metric và log cụ thể: `pool_acquire_timeout`, `tcp_connect_timeout`, `tls_handshake_timeout`, `socket_read_timeout`, `http_request_deadline`, `db_query_timeout`, `pool_idle_eviction`. Điều này giúp phân biệt lỗi network, quá tải pool và server xử lý chậm.

## 8. Idle timeout trong connection pool

### 8.1. Idle eviction và max lifetime

Connection pool thường giữ một số connection nhàn rỗi để giảm chi phí connect/TLS/authentication. Nhưng connection idle quá lâu có thể bị server, proxy hoặc NAT đóng. Pool cần chính sách:

- Idle timeout để loại connection không được dùng trong một khoảng thời gian.
- Max lifetime để giới hạn tuổi tổng của connection.
- Keepalive/validation để phát hiện hoặc duy trì connection theo contract.
- Minimum idle để cân bằng latency tạo connection và tài nguyên socket.

Idle timeout không nên đặt dài hơn nhiều so với giới hạn idle của server/proxy nếu pool cần tái sử dụng connection. Một số pool có thể chỉ áp dụng idle eviction khi số connection vượt `minimumIdle`; cần đọc đúng semantics thay vì giả định mọi idle connection đều bị đóng ngay.

### 8.2. Stale connection và retry

Connection đã bị server đóng khi nằm idle có thể chỉ lộ ra khi client gửi request tiếp theo. Cần:

- Cấu hình idle/max lifetime phù hợp với server/proxy.
- Dùng validation/keepalive theo khuyến nghị của pool/driver.
- Xử lý lỗi connection stale và loại connection hỏng khỏi pool.
- Retry chỉ khi operation có thể retry an toàn hoặc có idempotency key.
- Không retry vô hạn hoặc retry ngay lập tức khi downstream đang lỗi.

Không dùng ping query cho mọi lần mượn connection nếu pool/driver đã có validation phù hợp; việc kiểm tra quá thường xuyên có thể tạo thêm tải database.

## 9. Keepalive, heartbeat và idle timeout ở tầng ứng dụng

### 9.1. TCP keepalive

`SO_KEEPALIVE` bật probe ở tầng TCP. Java có thể bật bằng `Socket.setKeepAlive(true)`. Thời gian idle trước probe, khoảng cách giữa probe và số lần retry thường do hệ điều hành cấu hình; Java Socket API portable không cung cấp đầy đủ mọi tham số thời gian này.

Keepalive giúp phát hiện một số kết nối chết âm thầm, nhưng có thể mất nhiều phút theo cấu hình mặc định. Nó không phải SLA cho phát hiện lỗi nhanh.

### 9.2. Application heartbeat

Với WebSocket, streaming RPC hoặc protocol riêng, ứng dụng có thể gửi ping/heartbeat định kỳ và yêu cầu pong/ack trong một timeout. Heartbeat kiểm tra cả đường truyền và khả năng xử lý ở tầng protocol tốt hơn TCP keepalive, nhưng vẫn cần timeout và giới hạn retry.

Heartbeat cũng tạo traffic và có thể làm connection không bao giờ idle theo nghĩa của pool. Chỉ bật khi protocol/infra cần; cấu hình interval thấp hơn idle timeout của proxy/server một khoảng hợp lý và tính đến số lượng connection đồng thời.

### 9.3. HTTP keep-alive

HTTP/1.1 persistent connection cho phép nhiều request dùng lại một TCP connection. HTTP/2 có thể multiplex nhiều stream trên một connection; một stream idle không nhất thiết có nghĩa connection idle. HTTP keep-alive là tái sử dụng connection, không phải TCP keepalive probe.

Pool/client phải hiểu protocol đang dùng. Với HTTP/2, đóng toàn connection có thể ảnh hưởng nhiều request/stream; cancellation nên nhắm đúng stream/request nếu API hỗ trợ.

## 10. Timeout, retry và circuit breaker

Timeout giúp caller không chờ mãi, nhưng retry thiếu kiểm soát có thể khuếch đại sự cố. Khi downstream chậm:

1. Request chờ lâu hơn và giữ worker/connection/buffer.
2. Timeout làm caller retry.
3. Retry tạo thêm request mới trong khi request cũ có thể vẫn chạy ở server.
4. Downstream nhận tải lớn hơn và càng chậm.

Chính sách cần có:

- Deadline tổng cho request.
- Retry budget hữu hạn.
- Exponential backoff và jitter.
- Idempotency key cho thao tác có side effect.
- Circuit breaker hoặc load shedding khi dependency liên tục lỗi.
- Bulkhead/concurrency limit theo dependency.
- Cancellation/close để giải phóng resource phía client khi không còn cần kết quả.

Không retry mọi `SocketTimeoutException` giống nhau. Read timeout sau khi gửi một request có side effect có thể xảy ra khi server đã xử lý nhưng response bị mất; retry mù có thể thực hiện nghiệp vụ hai lần.

## 11. Chẩn đoán timeout bằng metric và log

### 11.1. Metric cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| DNS latency/failure | Resolver chậm hoặc không phân giải được hostname |
| Pool acquisition latency/timeout | Hết connection hoặc pool quá nhỏ |
| TCP connect latency/timeout | Mạng, route, firewall hoặc server listen backlog |
| TLS handshake latency/failure | TLS negotiation, certificate hoặc crypto overhead |
| Time to first byte | Thời gian từ gửi request đến byte response đầu tiên |
| Read gap/inter-byte delay | Khoảng cách giữa các lần nhận dữ liệu |
| Total response duration | Tổng thời gian nhận response/body |
| Pool idle count/eviction | Connection nhàn rỗi và số bị đóng do idle/max lifetime |
| Connection age | Phát hiện connection quá cũ hoặc stale |
| Reset/refused/closed count | Phân biệt reset, port không listen và peer đóng |
| Retry/circuit breaker count | Phát hiện retry storm hoặc downstream unhealthy |

### 11.2. Phân loại lỗi

| Dấu hiệu | Có thể là | Kiểm tra tiếp |
|---|---|---|
| Connect timeout | TCP handshake không hoàn tất đúng hạn | DNS, route, firewall, server accept/backlog, packet loss |
| Connection refused | Host reachable nhưng port từ chối/kết thúc kết nối | Service listener, port, deployment health |
| Read timeout | Không có dữ liệu trong thời gian read chờ | Server processing, query, network, response streaming |
| EOF/reset | Peer đóng hoặc reset connection | Server restart, proxy timeout, protocol mismatch |
| Pool acquire timeout | Không lấy được connection từ pool | Active/idle/pending, leak, query chậm, pool size |
| TLS handshake timeout | TLS negotiation bị chậm hoặc peer không phản hồi | Certificate, protocol, crypto, proxy |
| Idle eviction | Pool chủ động đóng connection nhàn rỗi | Pool idle policy và server idle limit |

Không kết luận “network chậm” chỉ từ read timeout. Read timeout có thể do server xử lý chậm, lock contention, database query, thread pool cạn hoặc queue backlog ở phía server.

### 11.3. Log timeout có ngữ cảnh

Ghi nhận host/port hoặc service ID, phase, configured timeout, elapsed time, remaining deadline, connection reused/new, request ID và exception class. Không log credential, token, payload nhạy cảm hoặc toàn bộ response body.

## 12. Ví dụ thiết kế budget cho một request

Một request có deadline tổng 4 giây và gọi một HTTP service. Sau khi xác thực đầu vào, ứng dụng còn 3,8 giây. Pool acquisition có budget 300 ms; connect tối đa 800 ms; TLS tối đa 700 ms; phần còn lại dành cho response/body và cleanup.

Nếu pool acquisition đã mất 250 ms, phần thời gian còn lại phải được tính lại trước khi connect. Nếu TCP connect và TLS đã tiêu thụ gần hết deadline, không nên bắt đầu một body read mới với timeout mặc định 3 giây. Client phải dùng phần deadline còn lại hoặc từ chối sớm.

Khi response body được stream, cần giới hạn cả:

- Tổng bytes được nhận.
- Thời gian không có byte mới (idle/inter-byte timeout).
- Tổng thời gian download.
- Số download đồng thời.
- Thời gian giữ file descriptor, socket và buffer.

Một peer gửi 1 byte mỗi 2 giây có thể không bao giờ vượt read timeout 3 giây nhưng vẫn giữ connection hàng giờ. Deadline tổng và idle policy giải quyết hai vấn đề khác nhau.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đặt connect timeout | Read/TLS/request vẫn có thể chờ vô hạn | Timeout theo từng phase và deadline tổng |
| Nghĩ connect timeout bao gồm DNS | DNS chậm vượt deadline | Đo/giới hạn DNS riêng và deadline ngoài |
| Nghĩ TCP connect thành công nghĩa TLS xong | Handshake vẫn có thể treo | Timeout TLS/request theo client contract |
| Dùng SO_TIMEOUT như tổng response timeout | Peer gửi dữ liệu lẻ tẻ kéo dài vô hạn | Deadline tổng và idle progress timeout |
| Nghĩ SO_TIMEOUT giới hạn write | Write có thể block khi send buffer đầy | API write timeout hoặc non-blocking I/O |
| Đặt timeout bằng 0 | Vô hiệu hóa giới hạn trong Java Socket API | Dùng timeout hữu hạn có chủ đích |
| Nhầm TCP keepalive với HTTP keep-alive | Cấu hình sai tầng | Ghi rõ TCP probe hay HTTP connection reuse |
| Nhầm pool idleTimeout với socket read timeout | Connection idle trong pool không bị quản lý đúng | Cấu hình pool eviction/max lifetime |
| Pool giữ connection lâu hơn proxy | Tái sử dụng stale connection | Phối hợp idle/max lifetime và validation |
| Retry vô hạn sau read timeout | Retry storm và duplicate side effect | Retry budget, backoff, idempotency |
| Chỉ timeout caller, không cancel task | Task nền tiếp tục giữ socket/worker | Hủy request và đóng resource task-owned |
| Dùng wall clock để tính deadline | Clock adjustment làm sai elapsed time | `System.nanoTime()` |

## 14. Checklist cấu hình timeout cho socket và network connection

Trước khi triển khai, hãy xác nhận:

1. DNS resolution có được tính vào deadline tổng không?
2. Pool acquisition có timeout hữu hạn không?
3. TCP connect timeout có phù hợp với mạng và service không?
4. TLS handshake có được giới hạn theo contract của client không?
5. Read timeout có hữu hạn và hiểu đúng là per-read không?
6. Write timeout có được xử lý riêng nếu workload có thể block khi gửi không?
7. Có deadline tổng cho request/response body không?
8. Idle timeout đang áp dụng cho active request, pooled connection hay server connection?
9. TCP keepalive, application heartbeat và HTTP keep-alive có được phân biệt không?
10. Pool idle timeout/max lifetime có phối hợp với server/proxy/NAT không?
11. Khi timeout, task có cancel và close đúng resource ownership không?
12. Retry có budget, backoff, jitter và idempotency phù hợp không?
13. Có metric theo từng phase và log remaining deadline không?
14. Đã test DNS chậm, connect drop, TLS chậm, response chậm, byte nhỏ giọt, peer reset và pool exhaustion chưa?

## Kết luận

Connect timeout giới hạn thời gian thiết lập kết nối; read timeout giới hạn một lần read blocking; idle timeout giới hạn khoảng thời gian không có hoạt động theo chính sách của ứng dụng, pool hoặc server. TCP keepalive là probe ở tầng TCP, còn HTTP keep-alive là cơ chế tái sử dụng connection. Chúng có mục đích và vòng đời khác nhau.

Hãy cấu hình timeout cho DNS, pool acquisition, TCP, TLS, read/write và request theo API thực tế; truyền deadline tổng bằng monotonic clock; giới hạn cả inter-byte idle lẫn tổng thời gian xử lý; và khi timeout phải cancel/close đúng resource owner. Kết hợp metric theo từng phase, retry budget và pool idle policy để tránh task chờ vô hạn, stale connection và retry storm.
