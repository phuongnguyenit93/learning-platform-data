# Giới hạn trách nhiệm của SSLEngine so với quản lý kết nối

## 1. SSLEngine làm gì và không làm gì?

`javax.net.ssl.SSLEngine` là bộ xử lý TLS ở mức byte. Nó thực hiện các thao tác giao thức như handshake, mã hóa plaintext thành TLS record, giải mã TLS record, kiểm tra trạng thái phiên và tạo alert khi đóng. Ứng dụng đưa byte vào engine qua `wrap()` và `unwrap()`, rồi đọc kết quả qua `SSLEngineResult`.

`SSLEngine` không phải socket và không tự thiết lập kết nối mạng. Nó không gọi DNS, không mở TCP connection, không accept kết nối, không đọc hoặc ghi `SocketChannel`, không đăng ký `Selector`, không quản lý timeout, connection pool hay retry. Các trách nhiệm đó thuộc transport và connection manager của ứng dụng.

`SSLEngine` được giới thiệu trong JSSE từ Java 5 và vẫn là API chuẩn trong JDK hiện đại. Nó phù hợp với ứng dụng cần tách TLS khỏi I/O, đặc biệt là server/client non-blocking dùng NIO. Phần TLS vẫn do JSSE xử lý; ứng dụng chịu trách nhiệm vận chuyển byte và điều phối lifecycle.

Trong module `JAVA_VERSION_JAVA5`, bài học tập trung vào ranh giới giữa TLS engine và quản lý kết nối. Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của SSLEngine, SSLContext, transport và connection manager.
2. Hiểu vì sao engine không tự tạo hoặc quản lý TCP connection.
3. Thiết kế một đối tượng connection giữ engine, buffer và trạng thái I/O.
4. Điều phối handshake, delegated task và application data.
5. Quản lý partial read/write, backpressure, timeout và hủy kết nối.
6. Đóng TLS sạch bằng close_notify trước khi đóng transport.
7. Tách xác thực chứng thư, hostname verification và authorization.
8. Tổ chức thread ownership, connection pool, metrics và kiểm thử.

## 2. Ranh giới giữa các thành phần

Một hệ thống dùng SSLEngine thường có các lớp trách nhiệm sau:

| Thành phần | Trách nhiệm |
| --- | --- |
| `SSLContext` | Cấu hình TLS provider, KeyManager, TrustManager và tạo engine |
| `SSLEngine` | TLS handshake, record protection, wrap/unwrap, session và alert |
| Transport | DNS, TCP connect/accept, socket/channel, read/write và EOF |
| Connection manager | Lifecycle, timeout, concurrency, retry, pool và đóng tài nguyên |
| Event loop / executor | Điều phối readiness I/O và chạy delegated task |
| Application protocol | HTTP, protocol riêng, framing, message parsing và business logic |

Có thể hình dung luồng dữ liệu như sau:

```mermaid
flowchart LR
    A["Application protocol"] --> B["Plaintext buffers"]
    B --> C["SSLEngine"]
    C --> D["TLS network buffers"]
    D --> E["Transport: SocketChannel"]
    E <-->|"TCP bytes"| F["Peer transport"]
    F --> G["Peer SSLEngine"]
    G --> H["Peer application buffers"]
    H --> I["Peer application protocol"]
    J["Connection manager"] -.-> C
    J -.-> E
    K["Event loop / executor"] -.-> J
```

Engine chỉ biết các buffer được truyền vào và trạng thái TLS của chính nó. Nó không biết buffer đó đến từ TCP, file, memory transport hay một kênh tùy chỉnh. Tương tự, transport chỉ chuyển byte; nó không nên tự diễn giải TLS record hoặc tự mã hóa dữ liệu.

Tách trách nhiệm giúp kiểm thử từng lớp và thay đổi transport mà không viết lại logic TLS.

## 3. Vì sao SSLEngine không thay thế Socket hoặc SocketChannel?

`SSLEngine` là một API xử lý dữ liệu, không phải API I/O. Khi gọi `wrap()`, engine tạo byte TLS trong buffer đích; các byte đó vẫn nằm trong bộ nhớ cho đến khi ứng dụng ghi chúng qua transport. Khi gọi `unwrap()`, engine chỉ giải mã những byte đã được ứng dụng đọc vào buffer nguồn.

Ví dụ:

```java
SSLEngineResult result = engine.wrap(plainOut, tlsOut);

// SSLEngine chỉ tạo TLS bytes trong tlsOut.
// Ứng dụng vẫn phải flip và ghi chúng qua SocketChannel.
tlsOut.flip();
while (tlsOut.hasRemaining()) {
    int written = socketChannel.write(tlsOut);
    if (written == 0) {
        // Giữ buffer và chờ channel sẵn sàng ghi tiếp.
        break;
    }
}
```

Tương tự, nhận dữ liệu:

```java
int read = socketChannel.read(tlsIn);

if (read > 0) {
    tlsIn.flip();
    SSLEngineResult result = engine.unwrap(tlsIn, plainIn);
    tlsIn.compact();
}
```

Không có lời gọi socket bên trong hai ví dụ wrap/unwrap. Nếu ứng dụng không đọc byte từ mạng, engine không thể nhận handshake message từ peer. Nếu ứng dụng không ghi byte TLS do engine tạo ra, peer sẽ không nhận được dữ liệu đó.

Có thể dùng engine với transport blocking hoặc non-blocking. NIO non-blocking là tình huống phổ biến vì ứng dụng tự điều phối nhiều kết nối trên một số ít thread, nhưng chính engine không bắt buộc transport phải dùng Selector.

## 4. Transport chịu trách nhiệm thiết lập kết nối

Với client, transport thường thực hiện các bước:

1. Resolve hostname theo chính sách DNS của ứng dụng.
2. Mở SocketChannel hoặc socket.
3. Kết nối tới địa chỉ và cổng đích.
4. Hoàn tất TCP connect, kể cả trạng thái connect pending của non-blocking channel.
5. Tạo SSLEngine với thông tin peer thích hợp.
6. Bắt đầu TLS handshake và vận chuyển byte hai chiều.

Ví dụ tạo TCP channel non-blocking:

```java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

boolean connected = channel.connect(
        new InetSocketAddress(host, port));

if (!connected) {
    // Đăng ký OP_CONNECT và gọi finishConnect()
    // khi Selector báo channel có thể hoàn tất connect.
}
```

`SSLEngine` không gọi `connect()` hoặc `finishConnect()`. Connection manager theo dõi trạng thái TCP và chỉ khởi động TLS theo trình tự phù hợp sau khi transport đã kết nối.

Với server, một ServerSocketChannel hoặc server socket accept TCP connection trước. Sau đó ứng dụng tạo một SSLEngine riêng cho connection được accept và đặt engine ở server mode trước khi handshake.

Không dùng một engine chung cho nhiều TCP connection. TLS record sequence, handshake state, session và buffer thuộc về từng kết nối logic.

## 5. SSLContext cung cấp cấu hình TLS, không quản lý connection

`SSLContext` là nguồn cấu hình và factory tạo engine. Nó được khởi tạo với KeyManager, TrustManager và SecureRandom phù hợp với vai trò ứng dụng.

Ví dụ khởi tạo engine phía client:

```java
SSLContext context = createTrustedClientContext();

SSLEngine engine =
        context.createSSLEngine("api.example.com", 443);

engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
parameters.setEndpointIdentificationAlgorithm("HTTPS");

engine.setSSLParameters(parameters);
engine.beginHandshake();
```

Đây là cấu hình minh họa cho JDK hiện đại. Cần xác minh protocol được provider hỗ trợ và chọn chính sách TLS phù hợp với môi trường triển khai. `createSSLEngine(host, port)` cung cấp thông tin peer cho engine; chỉ truyền hostname không đồng nghĩa ứng dụng đã mở TCP connection hoặc tự hoàn tất hostname verification.

Một `SSLContext` đã cấu hình có thể tạo nhiều engine. Thông thường ứng dụng khởi tạo context theo cấu hình tin cậy rồi tái sử dụng context; mỗi connection vẫn có engine riêng. Context không thay thế connection pool, socket hoặc timeout manager.

## 6. Connection manager cần giữ trạng thái nào?

Một đối tượng connection thường là nơi kết hợp engine với transport và buffer:

```java
final class TlsConnection {
    final SocketChannel channel;
    final SSLEngine engine;

    ByteBuffer networkIn;
    ByteBuffer networkOut;
    ByteBuffer applicationIn;
    ByteBuffer applicationOut;

    SelectionKey selectionKey;

    boolean tcpConnected;
    boolean handshakeComplete;
    boolean closeRequested;
    boolean failed;

    long connectDeadlineNanos;
    long handshakeDeadlineNanos;
    long idleDeadlineNanos;

    TlsConnection(SocketChannel channel, SSLEngine engine) {
        this.channel = channel;
        this.engine = engine;
    }
}
```

Đây là phác thảo về quyền sở hữu, không phải implementation hoàn chỉnh. Trong thực tế, connection còn cần queue giới hạn cho application data, trạng thái delegated task, thông tin peer, metrics và nguyên nhân đóng.

Connection manager duy trì lifecycle ở mức ứng dụng, ví dụ:

```mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> TLS_HANDSHAKING: TCP connected
    TLS_HANDSHAKING --> OPEN: TLS handshake complete
    OPEN --> CLOSING: close requested
    TLS_HANDSHAKING --> FAILED: handshake error / timeout
    OPEN --> FAILED: I/O or TLS error
    CLOSING --> CLOSED: close_notify flushed / transport closed
    FAILED --> CLOSED: cleanup
    CLOSED --> [*]
```

Trạng thái này không trùng hoàn toàn với `SSLEngineResult.HandshakeStatus`. Engine mô tả bước TLS tiếp theo; connection manager mô tả toàn bộ vòng đời TCP, TLS và application protocol.

## 7. Buffer là tài nguyên do ứng dụng sở hữu

SSLEngine không tự cấp phát và quản lý toàn bộ vòng đời buffer của transport. Ứng dụng cần giữ riêng các vùng dữ liệu:

| Buffer | Chứa gì | Ai quản lý |
| --- | --- | --- |
| Application input | Plaintext vừa unwrap để chuyển cho protocol | Connection/application layer |
| Application output | Plaintext chờ wrap | Application layer/connection queue |
| Network input | TLS bytes vừa đọc từ channel | Transport/connection |
| Network output | TLS bytes đã wrap, đang chờ ghi | Connection/transport |

Dung lượng ban đầu có thể lấy từ `SSLSession.getPacketBufferSize()` và `getApplicationBufferSize()`. Đây là gợi ý cấp phát, không phải thay thế cơ chế xử lý overflow hoặc ngân sách bộ nhớ toàn hệ thống.

Ứng dụng phải quản lý mode của ByteBuffer:

- Sau khi đọc hoặc ghi dữ liệu vào buffer ở write mode, gọi `flip()` trước khi đọc.
- Sau khi engine tiêu thụ một phần dữ liệu nguồn, dùng `compact()` để giữ phần còn lại.
- Chỉ `clear()` khi mọi byte cũ đã được xử lý hoặc gửi xong.
- Không tái sử dụng buffer khi connection khác hoặc task khác vẫn đang sở hữu nó.

Một connection manager có thể dùng pool buffer, nhưng phải bảo đảm buffer được trả về pool sau khi connection đóng hoàn toàn và không còn I/O hoặc delegated task tham chiếu tới nó.

## 8. Transport quản lý partial read và partial write

TCP là luồng byte, không bảo đảm một lần read trả về một TLS record hoàn chỉnh hoặc một lần write gửi hết dữ liệu. SocketChannel non-blocking có thể trả về 0 khi hiện tại không tiến triển được, hoặc đọc/ghi ít byte hơn yêu cầu.

Transport phải:

- Giữ lại network output còn chưa gửi.
- Chỉ đăng ký `OP_WRITE` khi thực sự có byte chờ ghi.
- Tiếp tục ghi khi Selector báo channel writable.
- Đọc byte mới vào phần trống của network input buffer.
- Giữ byte chưa được unwrap sau `BUFFER_UNDERFLOW`.
- Không bỏ dữ liệu chỉ vì một lần I/O xử lý được một phần.

Ví dụ, sau wrap, network output ở read mode. Nếu channel ghi chưa hết, connection phải giữ buffer đó và chờ writable event. Không gọi wrap tiếp lên cùng vùng buffer đang chứa byte TLS chưa gửi, vì thao tác mới có thể ghi đè dữ liệu cũ.

Không đăng ký OP_WRITE liên tục khi không có dữ liệu chờ. Socket thường writable phần lớn thời gian; đăng ký không cần thiết có thể khiến Selector đánh thức liên tục và tạo busy loop.

## 9. SSLEngine điều phối handshake, ứng dụng điều phối tiến trình

Engine báo `HandshakeStatus` để ứng dụng biết bước TLS tiếp theo. Connection/event loop phải thực hiện đúng hành động và chuyển byte qua transport:

| HandshakeStatus | Phần việc của engine | Phần việc của ứng dụng |
| --- | --- | --- |
| `NEED_WRAP` | Có TLS bytes cần tạo | Gọi wrap và gửi network output |
| `NEED_UNWRAP` | Cần nhận TLS bytes từ peer | Đọc channel rồi gọi unwrap |
| `NEED_TASK` | Có delegated task | Lấy Runnable, chạy bằng executor phù hợp và resume connection |
| `NEED_UNWRAP_AGAIN` | Cần unwrap tiếp với dữ liệu/trạng thái đã có | Gọi unwrap lại, không chờ read mới |
| `FINISHED` | Handshake vừa hoàn tất trong result | Cập nhật trạng thái connection và mở application protocol |
| `NOT_HANDSHAKING` | Hiện không yêu cầu bước handshake | Tiếp tục theo dõi engine và xử lý application data |

`FINISHED` xuất hiện trong kết quả của thao tác hoàn tất handshake; nó không phải trạng thái lâu dài trả về từ `engine.getHandshakeStatus()`. `NEED_UNWRAP_AGAIN` có từ JDK 9; code nhắm runtime cũ hơn cần lưu ý không thể tham chiếu enum constant này khi biên dịch.

Engine không tự chạy event loop và không tự chờ network. Nếu trạng thái là NEED_UNWRAP mà chưa có byte, ứng dụng nên chờ read readiness thay vì gọi lặp liên tục. Nếu là NEED_TASK, connection manager phải chờ task hoàn tất trước khi tiếp tục thao tác engine.

## 10. Delegated task thuộc engine nhưng executor thuộc ứng dụng

Một số công việc handshake, chẳng hạn kiểm tra certificate chain, được engine giao cho ứng dụng dưới dạng `Runnable`:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    taskExecutor.execute(task);
}
```

`SSLEngine` cung cấp task; nó không sở hữu thread pool của ứng dụng và không quyết định chính sách hàng đợi. Connection manager phải quản lý executor, giới hạn số task, xử lý từ chối task và đánh thức event loop khi task xong.

Không tiếp tục gọi wrap/unwrap trên cùng engine trong khi delegated task của engine đó chưa hoàn tất. Thiết kế phổ biến là một connection owner tuần tự hóa mọi thao tác engine; delegated task chạy ở executor, sau đó báo kết quả về owner.

Executor cần có bounded queue và concurrency limit. Một đợt nhiều handshake đồng thời có thể khiến xác minh chứng thư tiêu thụ CPU đáng kể. Không dùng một hàng đợi vô hạn hoặc để task TLS chiếm hết worker dành cho công việc nghiệp vụ.

## 11. Timeout và cancellation không thuộc SSLEngine

`SSLEngine` không có API cấu hình connect timeout, handshake deadline, idle timeout hoặc write timeout cho TCP connection. Nó cũng không tự lên lịch hủy kết nối.

Connection manager nên định nghĩa các deadline độc lập:

| Deadline | Bắt đầu từ | Mục đích |
| --- | --- | --- |
| Connect timeout | Bắt đầu TCP connect | Tránh giữ connection ở trạng thái kết nối quá lâu |
| Handshake timeout | TCP connected / bắt đầu handshake | Chặn peer im lặng hoặc handshake kéo dài |
| Read/idle timeout | Lần nhận dữ liệu hợp lệ gần nhất | Thu hồi connection không hoạt động theo chính sách |
| Write-stall timeout | Có byte chờ gửi nhưng không tiến triển | Tránh giữ buffer và connection vô hạn |
| Application deadline | Bắt đầu request hoặc operation | Giới hạn tổng thời gian nghiệp vụ |

Timer hoặc scheduler ở tầng ứng dụng kiểm tra deadline và yêu cầu connection đóng khi hết hạn. Trong NIO, có thể dùng deadline monotonic từ `System.nanoTime()` kết hợp với vòng lặp Selector; không dựa vào thời gian lịch có thể bị chỉnh lùi/tiến.

`Future.cancel(true)` hoặc interrupt không bảo đảm mọi provider dừng ngay thao tác TLS đang chạy. Với workload không tin cậy cần hard timeout, có thể phải cô lập xử lý ở worker process/container và dùng giới hạn tài nguyên của hệ điều hành.

Khi hủy graceful, connection manager có thể bắt đầu TLS close_notify. Khi cần abort khẩn cấp do lỗi hoặc deadline, đóng transport và giải phóng tài nguyên theo chính sách; ghi nhận rằng peer có thể quan sát kết nối bị cắt bất thường.

## 12. Backpressure và giới hạn tài nguyên

Engine không quyết định ứng dụng nên nhận thêm bao nhiêu request hoặc giữ bao nhiêu plaintext trong queue. Nếu producer gửi dữ liệu nhanh hơn transport có thể ghi, application output và network output có thể tăng không giới hạn.

Connection manager cần:

- Bounded queue cho plaintext gửi đi.
- Giới hạn số byte TLS chờ ghi.
- Giới hạn số byte plaintext chờ xử lý.
- Tạm dừng đọc socket khi downstream chưa tiêu thụ dữ liệu.
- Giới hạn số connection và handshake đồng thời.
- Áp dụng quota buffer theo connection và toàn process.
- Từ chối hoặc back-pressure khi queue đầy thay vì tiếp tục cấp phát.

Nếu application input buffer đầy, không tiếp tục unwrap dữ liệu mới vào cùng buffer. Có thể giao plaintext cho application protocol, compact phần còn lại hoặc tạm ngừng đọc cho đến khi có dung lượng.

Nếu network output còn byte chưa gửi, không tạo thêm TLS output vô hạn. Hãy giữ dữ liệu theo thứ tự và chỉ tiếp tục wrap khi có dung lượng cũng như state engine cho phép.

Backpressure là hợp đồng giữa application, TLS và transport. SSLEngine báo BUFFER_OVERFLOW khi buffer đích không đủ; nó không quyết định chính sách từ chối request hay giới hạn tổng bộ nhớ.

## 13. Đóng TLS và đóng TCP là hai việc riêng

Đóng socket không đồng nghĩa đã đóng TLS sạch. TLS sử dụng alert `close_notify` để báo peer rằng phía gửi kết thúc dữ liệu có chủ đích.

Quy trình graceful close thường là:

1. Application protocol ngừng nhận message mới và hoàn tất hoặc hủy request đang chạy theo chính sách.
2. Connection manager gọi `engine.closeOutbound()`.
3. Tiếp tục wrap khi cần để tạo close_notify.
4. Gửi hết network output chứa alert.
5. Tiếp tục đọc và xử lý dữ liệu/close alert từ peer theo chính sách.
6. Khi hai chiều TLS đã hoàn tất hoặc deadline hết, đóng channel/socket và giải phóng buffer.

`SSLEngine` không tự flush alert ra mạng và không tự đóng SocketChannel. Transport chịu trách nhiệm ghi byte cuối cùng và đóng file descriptor.

Nếu TCP EOF xuất hiện mà không có close_notify hợp lệ từ peer, cần phân biệt truncation/abrupt close với TLS close sạch. Không tự coi mọi EOF là một thông điệp kết thúc TLS bình thường, đặc biệt khi ứng dụng nhận dữ liệu mà tính toàn vẹn của toàn message quan trọng.

## 14. Xác thực peer không phải trách nhiệm của connection pool

JSSE xử lý xác thực certificate theo TrustManager được cấu hình trong SSLContext. Tuy nhiên, ứng dụng vẫn phải chọn trust policy đúng và kiểm tra danh tính endpoint theo yêu cầu giao thức.

Với HTTPS client, cấu hình endpoint identification trước handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

`createSSLEngine(host, port)` truyền thông tin peer cho engine nhưng không thay thế việc cấu hình hostname verification. Không dùng TrustManager chấp nhận mọi certificate để né lỗi cấu hình. Không tắt kiểm tra hostname chỉ để kết nối thành công.

Connection manager quản lý identity metadata của peer, deadline và kết quả handshake; application authorization vẫn quyết định người dùng hoặc service được phép làm gì sau khi kết nối TLS được thiết lập.

TLS bảo vệ kênh và xác thực peer theo cấu hình. Nó không tự xác thực người dùng ở tầng nghiệp vụ, không cấp quyền truy cập tài nguyên và không thay thế authorization.

## 15. Quản lý TLS protocol, ALPN và application protocol

Engine có thể thương lượng protocol TLS và, trên JDK hỗ trợ, application protocol qua ALPN. Tuy nhiên, việc xử lý message HTTP/1.1, HTTP/2 hoặc protocol riêng thuộc tầng application protocol.

Với JDK hiện đại, cấu hình TLS protocol theo chính sách triển khai:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
engine.setSSLParameters(parameters);
```

Không giả định mọi provider hỗ trợ cùng một protocol/cipher suite. Kiểm tra khả năng hỗ trợ và chính sách runtime. Không bật SSLv3, TLS 1.0 hoặc TLS 1.1 cho hệ thống mới.

ALPN chỉ thương lượng tên application protocol; nó không tạo HTTP/2 stream, không parse frame và không multiplex request. Application protocol handler hoặc thư viện tương ứng đảm nhận các công việc đó. API ALPN cho SSLEngine được bổ sung trong JDK 9; nếu target runtime thấp hơn, không tham chiếu các method mới này.

## 16. Connection pool và TLS session resumption

Một connection pool giữ các kết nối đã thiết lập để tái sử dụng TCP/TLS connection thay vì tạo mới cho mỗi operation. Pool thuộc tầng client/connection manager, không thuộc SSLEngine.

Mỗi kết nối trong pool vẫn có một engine và buffer state riêng. Pool phải kiểm tra connection còn mở, không ở trạng thái closing/failed, không vượt idle lifetime và phù hợp peer/protocol/security policy trước khi cấp lại.

TLS session resumption là cơ chế TLS giúp giảm chi phí handshake khi tạo connection mới trong các điều kiện phù hợp. Nó không đồng nghĩa tái sử dụng cùng SSLEngine hoặc cùng TCP socket. Session cache và hành vi resumption phụ thuộc SSLContext, provider, TLS version và chính sách server.

Không giữ connection vô hạn chỉ để tránh handshake. Cần giới hạn pool size, idle timeout, maximum lifetime, số connection trên mỗi peer và chính sách thu hồi khi certificate/trust configuration thay đổi.

## 17. Thread ownership và concurrency

Một SSLEngine giữ trạng thái giao thức có thứ tự, gồm sequence number, handshake, record và session. Không gọi wrap/unwrap hoặc thay đổi engine đồng thời từ nhiều thread.

Thiết kế đơn giản là mỗi connection có một owner:

- Event loop hoặc connection worker sở hữu engine và buffer.
- Thread ứng dụng gửi plaintext qua bounded queue.
- Owner gọi wrap và unwrap tuần tự.
- Delegated task chạy trong executor riêng; owner chờ task hoàn tất rồi tiếp tục engine.
- Khi task hoàn tất, callback chỉ đánh thức hoặc gửi event về owner, không tự ý gọi engine từ thread task.

Có thể dùng nhiều connection trên một event loop; mỗi connection vẫn có engine riêng. Không chia sẻ engine giữa các kết nối hoặc cho nhiều thread cùng điều khiển một engine.

Các callback application không nên giữ lock của connection trong thời gian dài hoặc gọi ngược vào engine từ thread không sở hữu. Đặt ranh giới ownership rõ ràng giúp tránh deadlock, race và hỏng trạng thái TLS.

## 18. Metrics, logging và quan sát vận hành

SSLEngine cung cấp trạng thái và thông tin session; connection manager phải tổng hợp chúng thành metric vận hành.

Một số metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| TCP connect duration | Thời gian thiết lập transport |
| TLS handshake duration | Thời gian hoàn tất handshake |
| Handshake failure count | Lỗi trust, protocol, timeout hoặc peer |
| Active/open connections | Số connection theo trạng thái |
| Pending network bytes | Áp lực write/backpressure |
| Pending application bytes | Áp lực ở protocol layer |
| Delegated task queue depth | Áp lực xử lý handshake |
| Close reason | Graceful close, timeout, truncation hoặc lỗi |
| Negotiated protocol/cipher | Kiểm tra policy TLS thực tế |

Log nên ghi connection ID, peer đã được chuẩn hóa, role client/server, trạng thái TLS, negotiated protocol/cipher sau handshake, thời gian và mã lỗi. Không log plaintext nhạy cảm, private key, session secret hoặc toàn bộ TLS payload.

Không biến thông báo lỗi của peer thành log không giới hạn. Giới hạn độ dài message, loại bỏ control characters nếu cần và dùng correlation ID để liên kết sự kiện của connection.

## 19. Ví dụ luồng trách nhiệm của một client

Ví dụ sau là pseudocode điều phối, không phải một TLS client hoàn chỉnh. Nó cho thấy lớp nào thực hiện từng công việc:

```java
// 1. Transport: tạo và kết nối TCP.
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);
boolean connected = channel.connect(
        new InetSocketAddress(host, port));

// 2. TLS configuration: context tạo engine, connection giữ engine.
SSLEngine engine = sslContext.createSSLEngine(host, port);
engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);

// 3. Connection coordinator: tạo buffer và khởi động handshake.
TlsConnection connection =
        new TlsConnection(channel, engine);

connection.allocateBuffers();
engine.beginHandshake();

// 4. Event loop: điều phối connect/read/write/handshake.
selector.register(channel, connected
        ? SelectionKey.OP_READ
        : SelectionKey.OP_CONNECT);

// 5. Khi connect hoàn tất, event loop gọi finishConnect(),
//    sau đó driveHandshake(connection).
//
// 6. driveHandshake đọc engine.getHandshakeStatus():
//    NEED_WRAP -> wrap và flush network output
//    NEED_UNWRAP -> chờ/read channel rồi unwrap
//    NEED_TASK -> submit delegated task và resume owner
//    FINISHED -> đánh dấu TLS ready
//
// 7. Application protocol chỉ gửi/nhận plaintext
//    thông qua queue của connection.
```

Ví dụ phân chia trách nhiệm:

- Transport mở channel và hoàn tất TCP connect.
- SSLContext tạo engine với peer metadata.
- Connection coordinator sở hữu engine, buffer và state.
- Event loop xử lý Selector readiness.
- Executor chạy delegated task.
- Application protocol xử lý plaintext sau khi TLS sẵn sàng.

Trong code thật, phải quản lý partial I/O, buffer mode, deadline, cancellation, backpressure và close_notify. Không copy pseudocode như một implementation production hoàn chỉnh.

## 20. Kiểm thử ranh giới trách nhiệm

Kiểm thử cần xác nhận engine và connection manager không lẫn trách nhiệm:

| Trường hợp | Thành phần cần xác minh |
| --- | --- |
| DNS lỗi hoặc TCP connect timeout | Transport/connection manager |
| TCP connected nhưng peer không gửi handshake | Handshake deadline của connection manager |
| Engine trả NEED_WRAP | Coordinator gọi wrap và transport gửi output |
| Engine trả NEED_UNWRAP | Transport đọc byte, coordinator gọi unwrap |
| Engine trả NEED_TASK | Executor chạy task, owner resume |
| Channel write một phần | Transport giữ network output còn lại |
| Channel read chia nhỏ TLS record | Transport giữ byte và coordinator xử lý underflow |
| Application queue đầy | Backpressure của connection/application layer |
| Certificate hoặc hostname không hợp lệ | Trust/endpoint identification policy |
| Peer không gửi close_notify | Connection manager nhận diện abrupt close/truncation |
| Delegated task executor đầy | Chính sách queue/reject/close ở tầng ứng dụng |
| Một connection đóng | Chỉ giải phóng engine/buffer của connection đó |

Dùng client/server SSLEngine trong memory transport để kiểm tra TLS state machine. Dùng SocketChannel hoặc transport test double để mô phỏng partial read/write, connect pending, EOF và timeout.

Test phải xác minh không có byte TLS bị mất khi buffer còn dữ liệu, không có engine dùng đồng thời và không có queue tăng vô hạn. Kiểm tra hostname verification với certificate test đúng/sai hostname; không dùng trust-all trong test rồi tái sử dụng cấu hình đó cho production.

## 21. Lỗi thường gặp và cách khắc phục

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Nghĩ SSLEngine tự mở TCP | Engine không có trách nhiệm transport | Dùng Socket/SocketChannel hoặc transport khác |
| Nghĩ wrap tự gửi byte ra mạng | wrap chỉ ghi vào ByteBuffer | Transport phải flush network output |
| Nghĩ unwrap tự đọc socket | unwrap chỉ tiêu thụ source buffer | Transport đọc trước rồi cung cấp byte |
| Dùng một engine cho nhiều connection | TLS state và sequence number thuộc từng kết nối | Tạo engine riêng cho mỗi connection |
| Dùng engine đồng thời từ nhiều thread | Trạng thái engine không thread-safe | Một owner tuần tự hóa thao tác |
| Để engine quản lý timeout | API không có connection deadline | Connection manager quản lý timer |
| Chỉ quan tâm HandshakeStatus | Bỏ qua connect, queue, partial I/O và close | Kết hợp engine state với connection lifecycle |
| Bỏ qua delegated task | Handshake có thể dừng hoặc thất bại | Executor chạy task và báo owner |
| Đăng ký OP_WRITE luôn luôn | Selector có thể busy-spin | Chỉ bật khi network output còn byte |
| Queue không giới hạn | Cạn heap khi peer đọc chậm | Bounded queue và backpressure |
| Đóng TCP trước close_notify | Peer có thể thấy TLS bị truncate | Flush alert trước khi đóng transport |
| Nghĩ hostname được xác minh chỉ vì truyền host vào createSSLEngine | Peer metadata không thay endpoint identification | Cấu hình HTTPS endpoint identification |
| Nghĩ ALPN xử lý HTTP/2 | ALPN chỉ thương lượng protocol name | Dùng application protocol implementation |
| Nhầm session resumption với connection pooling | Hai cơ chế có lifecycle khác nhau | Quản lý pool và session policy riêng |
| Dùng TLS cũ để tương thích tùy tiện | Làm yếu bảo mật kết nối | Theo chính sách TLS hiện hành và provider đã xác minh |

## 22. Checklist thiết kế connection manager dùng SSLEngine

1. TCP connect/accept có do transport quản lý không?
2. Mỗi TCP connection có một SSLEngine riêng không?
3. SSLContext có được cấu hình KeyManager/TrustManager tin cậy và tái sử dụng hợp lý không?
4. Client/server mode có được đặt trước handshake không?
5. Hostname verification có được bật cho HTTPS client không?
6. Connection object có sở hữu rõ ràng engine, buffer, queue và SelectionKey không?
7. Event loop có điều phối Selector readiness và partial I/O không?
8. Buffer có được flip/compact/clear đúng mode và giữ dữ liệu chưa xử lý không?
9. HandshakeStatus có được xử lý cùng delegated task không?
10. Delegated task executor có bounded queue và concurrency limit không?
11. Engine có một owner tuần tự hóa mọi thao tác không?
12. Connect, handshake, idle và write-stall timeout có được quản lý ở tầng ứng dụng không?
13. Application/network queue có giới hạn và backpressure không?
14. TLS output có được flush trước khi đóng transport không?
15. EOF không có close_notify có được phân biệt với graceful close không?
16. TLS protocol, certificate trust và endpoint identification có theo policy hiện hành không?
17. ALPN/application protocol có được xử lý ở đúng tầng không?
18. Pool size, idle lifetime, session resumption và cleanup có chính sách riêng không?
19. Metrics/log có đủ chẩn đoán nhưng không làm lộ dữ liệu nhạy cảm không?
20. Test có mô phỏng partial I/O, timeout, task, trust failure, close và queue saturation không?

## 23. Tài liệu tham khảo

- [Java SE 26 API — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): vai trò engine, wrap/unwrap, handshake và delegated task.
- [Java SE 26 API — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): cấu hình JSSE và tạo engine.
- [Java SE 26 API — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): protocol, endpoint identification và application protocol.
- [Java SE 26 API — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html): TCP channel, connect, read và write.
- [Java SE 26 API — Selector](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html): multiplexing readiness cho non-blocking channel.
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): kiến trúc JSSE, TLS, certificate và cấu hình bảo mật.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): record protocol, handshake, alert và close_notify.

**Ghi nhớ:** SSLEngine xử lý giao thức TLS trên các buffer. Transport thiết lập TCP và chuyển byte; connection manager sở hữu lifecycle, timeout, queue, backpressure, thread ownership và đóng socket. SSLContext cung cấp cấu hình tin cậy để tạo engine; application protocol xử lý plaintext sau handshake. Giữ ranh giới này rõ ràng để hệ thống non-blocking có thể vận hành ổn định và kiểm thử được.
