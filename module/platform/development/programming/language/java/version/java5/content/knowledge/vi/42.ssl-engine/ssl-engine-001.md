# SSLEngine và TLS độc lập cơ chế vận chuyển dữ liệu

## 1. SSLEngine giải quyết bài toán nào?

TLS bảo vệ dữ liệu trao đổi giữa hai đầu kết nối bằng mã hóa, xác thực và kiểm tra toàn vẹn. Với cách dùng socket thông thường, ứng dụng thường để JSSE quản lý phần lớn thao tác TLS thông qua SSLSocket hoặc SSLServerSocket.

`SSLEngine` cung cấp một mô hình khác: nó thực hiện các phép biến đổi TLS trên buffer do ứng dụng cung cấp, nhưng không tự mở socket, đọc mạng hoặc ghi mạng. Ứng dụng chịu trách nhiệm vận chuyển byte TLS giữa hai đầu.

Cách tiếp cận này phù hợp khi cần:

- Kết hợp TLS với SocketChannel non-blocking và Selector.
- Xây dựng event loop phục vụ nhiều kết nối.
- Tích hợp TLS vào một transport hoặc giao thức riêng.
- Kiểm soát backpressure, buffer, timeout và vòng đời kết nối.
- Tách logic mã hóa TLS khỏi cơ chế đọc/ghi mạng.

`SSLEngine` được đưa vào JSSE từ Java 5 và vẫn là API chuẩn. Điểm quan trọng là engine chỉ xử lý TLS; ứng dụng phải điều phối handshake, delegated task, buffer, I/O và đóng kết nối.

Việc API xuất hiện từ Java 5 không có nghĩa một JVM Java 5 có thể dùng các chuẩn TLS hiện đại. Protocol và tính năng khả dụng phụ thuộc phiên bản JDK/provider đang chạy; phần thực hành dưới đây hướng tới runtime Java hiện đại.

## 2. Phân biệt SSLSocket và SSLEngine

| Thành phần | Trách nhiệm |
|---|---|
| `SSLSocket` | Kết hợp socket với TLS; cung cấp stream đọc/ghi cho ứng dụng |
| `SSLServerSocket` | Tạo kết nối server dùng TLS |
| `SSLEngine` | Biến đổi dữ liệu ứng dụng thành TLS record và ngược lại, không tự làm network I/O |
| `SSLContext` | Tạo engine/socket và giữ cấu hình key/trust material |
| `SSLSession` | Thông tin phiên TLS, peer identity, protocol và cipher suite đã thương lượng |
| `SSLParameters` | Tham số giao thức, cipher, endpoint identification, SNI, ALPN và client authentication |

SSLSocket thường đơn giản hơn khi một kết nối gắn với một luồng xử lý blocking. SSLEngine phù hợp khi ứng dụng cần tự điều khiển I/O hoặc tích hợp vào event loop.

Không nên chọn SSLEngine chỉ vì muốn dùng TLS. Nếu socket blocking thông thường đáp ứng yêu cầu, SSLSocket thường ít phức tạp hơn.

## 3. TLS engine không phải network transport

SSLEngine nhận plaintext và tạo encrypted TLS records qua `wrap`. Ở chiều ngược lại, `unwrap` nhận TLS bytes và tạo plaintext.

```text
Application data
      |
      v
  SSLEngine.wrap()
      |
      v
TLS records / encrypted bytes
      |
      v
SocketChannel or custom transport
      |
      v
       Network
      |
      v
SocketChannel or custom transport
      |
      v
TLS records / encrypted bytes
      |
      v
 SSLEngine.unwrap()
      |
      v
Application data
```

Ứng dụng phải tự thực hiện socket connect/accept, đọc byte vào network buffer, ghi byte đã mã hóa ra transport, xử lý partial read/write và quản lý backpressure.

SSLEngine không tự đóng gói message của giao thức ứng dụng. Sau khi TLS giải mã, ứng dụng vẫn phải xử lý framing như length-prefix, delimiter hoặc message format của protocol.

## 4. Các buffer và hướng dữ liệu

Một kết nối SSLEngine thường cần tối thiểu bốn buffer:

| Buffer | Hướng | Nội dung |
|---|---|---|
| network input | Network → engine | TLS bytes vừa đọc từ socket |
| application input | Engine → application | Plaintext vừa giải mã |
| application output | Application → engine | Plaintext cần gửi |
| network output | Engine → Network | TLS bytes đã mã hóa cần ghi |

Các buffer này không thể hoán đổi vai trò. Ví dụ, không gửi plaintext trực tiếp vào SocketChannel sau khi đã dùng SSLEngine; dữ liệu ra mạng phải là bytes do wrap tạo ra.

Kích thước ban đầu có thể tham khảo từ `SSLSession.getPacketBufferSize()` và `getApplicationBufferSize()`. Trong quá trình handshake hoặc khi protocol thay đổi, kích thước cần thiết có thể thay đổi; ứng dụng phải xử lý BUFFER_OVERFLOW thay vì giả định một capacity cố định luôn đủ.

## 5. Tạo SSLContext

`SSLContext` chứa cấu hình cryptographic và trust/key material dùng để tạo engine. Có thể tái sử dụng context đã cấu hình cho nhiều kết nối, còn mỗi kết nối cần một SSLEngine riêng.

Ví dụ khởi tạo client context với truststore được ứng dụng quản lý:

```java
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

KeyStore trustStore = loadTrustedCertificates();

TrustManagerFactory trustManagers =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

SSLContext context = SSLContext.getInstance("TLS");
context.init(
        null,                       // Client không cần key manager nếu không dùng mTLS.
        trustManagers.getTrustManagers(),
        null);                      // SecureRandom mặc định của provider.
```

`loadTrustedCertificates()` là hàm ứng dụng tự triển khai để nạp truststore. Nếu dùng mutual TLS, client cũng cần KeyManager được khởi tạo từ keystore chứa client certificate/private key.

Không dùng TrustManager chấp nhận mọi certificate trong production. Điều đó vô hiệu hóa xác thực danh tính server và khiến mã hóa TLS không còn bảo vệ ứng dụng khỏi máy chủ giả mạo.

## 6. Tạo SSLEngine cho client

Client engine được tạo từ SSLContext và cấu hình ở client mode trước khi bắt đầu handshake:

```java
String host = "api.example.com";
int port = 443;

SSLEngine engine = context.createSSLEngine(host, port);
engine.setUseClientMode(true);
```

Thông tin host/port giúp provider xử lý session context và SNI phù hợp. Dùng hostname dịch vụ thực tế khi xác thực certificate; không thay bằng địa chỉ IP nếu certificate được cấp cho DNS name và không có IP SAN tương ứng.

Phải gọi `setUseClientMode(true)` trước `beginHandshake()`. Không thay mode trong khi handshake hoặc sau khi kết nối đã bắt đầu.

## 7. Tạo SSLEngine cho server

Server thường tạo engine không truyền peer host, sau đó chuyển sang server mode:

```java
SSLEngine engine = context.createSSLEngine();
engine.setUseClientMode(false);

// Chỉ bật nếu giao thức yêu cầu mutual TLS.
engine.setNeedClientAuth(true);
```

Server context phải được khởi tạo với KeyManager có certificate và private key phù hợp. Nếu không có key material, server thường không thể hoàn tất handshake với tư cách server.

`setNeedClientAuth(true)` yêu cầu client cung cấp certificate. Nếu chỉ muốn yêu cầu tùy chọn, có thể dùng `setWantClientAuth(true)` theo chính sách xác thực của ứng dụng.

## 8. Cấu hình protocol TLS hiện đại

API SSLEngine có thể làm việc với nhiều protocol mà provider hỗ trợ. Ứng dụng cần tránh bật các protocol cũ đã không còn an toàn.

Trong hệ thống hiện đại, thông thường ưu tiên TLS 1.3 và TLS 1.2 theo chính sách của nền tảng. TLS 1.3 được hỗ trợ từ JDK 11; TLS 1.2 được hỗ trợ trên các JDK hiện đại trước đó tùy provider. JDK/provider có thể vô hiệu hóa protocol hoặc cipher suite bằng security configuration.

Có thể xem danh sách protocol được hỗ trợ và đang bật:

```java
String[] supported = engine.getSupportedProtocols();
String[] enabled = engine.getEnabledProtocols();

for (String protocol : enabled) {
    System.out.println("Enabled: " + protocol);
}
```

Nếu cần pin protocol, chỉ chọn các protocol được provider hỗ trợ và policy triển khai cho phép. Không sao chép cipher suite từ một bài hướng dẫn cũ mà không kiểm tra cấu hình bảo mật của JDK đang chạy.

`SSLContext.getInstance("TLS")` không có nghĩa engine chỉ dùng một version TLS cụ thể; danh sách protocol thực tế phụ thuộc provider và cấu hình.

## 9. Cấu hình protocol được phép

Nếu policy của ứng dụng yêu cầu allowlist rõ ràng, có thể lọc protocol từ danh sách hỗ trợ:

```java
import java.util.ArrayList;
import java.util.List;

List<String> allowed = new ArrayList<String>();

for (String protocol : engine.getSupportedProtocols()) {
    if ("TLSv1.3".equals(protocol)
            || "TLSv1.2".equals(protocol)) {
        allowed.add(protocol);
    }
}

if (allowed.isEmpty()) {
    throw new IllegalStateException(
            "No approved TLS protocol is supported");
}

engine.setEnabledProtocols(
        allowed.toArray(new String[allowed.size()]));
```

Đoạn code chọn protocol có trong danh sách hỗ trợ và allowlist của ví dụ. Trên JDK không hỗ trợ TLS 1.3, engine vẫn có thể bật TLS 1.2 nếu provider cho phép.

Không thêm TLS 1.0, TLS 1.1 hoặc SSLv3 để "tương thích cho chạy được" nếu không có ngoại lệ đã được đánh giá rủi ro và giới hạn phạm vi. Tốt nhất là nâng cấp peer cũ thay vì hạ chuẩn bảo mật toàn hệ thống.

## 10. Xác thực hostname ở phía client

Kiểm tra certificate chain và kiểm tra hostname là hai việc liên quan nhưng khác nhau. TrustManager xác minh certificate chain theo trust policy; endpoint identification xác minh certificate thuộc đúng hostname dịch vụ.

Với kết nối HTTPS dùng SSLEngine, cấu hình endpoint identification algorithm trước handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

Đặt endpoint identification algorithm là HTTPS giúp JSSE thực hiện hostname verification theo quy tắc HTTPS khi xác thực peer. API này có từ Java 7. Không chỉ kiểm tra certificate có được CA tin cậy ký; certificate còn phải khớp hostname cần kết nối.

Không tự viết hostname verifier bằng phép so sánh chuỗi CN đơn giản. Sử dụng cơ chế chuẩn của JSSE và bảo đảm engine có peer host đúng.

## 11. SNI và tên máy chủ

Server có thể phục vụ nhiều hostname trên cùng địa chỉ IP. SNI cho phép client gửi tên server dự định kết nối trong ClientHello để server chọn certificate phù hợp.

Khi tạo engine bằng `context.createSSLEngine(host, port)`, cung cấp peer hostname thật thay vì chỉ tạo engine không có host nếu ứng dụng cần SNI và session context gắn với peer. Các API cấu hình server names trong `SSLParameters` có từ Java 8.

Từ Java 8, `SSLParameters` có API cấu hình server names tường minh. Không phải mọi provider hoặc mọi cấu hình đều dùng cùng một cách chọn SNI; kiểm tra hành vi trên runtime production.

Không gửi hostname nhạy cảm hoặc dữ liệu tùy ý vào SNI. Tên server là metadata của kết nối và có thể xuất hiện trong handshake tùy TLS version, ECH support và môi trường.

## 12. Bắt đầu TLS handshake

Sau khi cấu hình mode, protocol và endpoint policy, gọi `beginHandshake()`:

```java
engine.beginHandshake();

SSLEngineResult.HandshakeStatus status =
        engine.getHandshakeStatus();

System.out.println(status);
```

Handshake thực hiện trao đổi TLS records để thương lượng protocol/cipher, xác thực certificate và tạo khóa phiên. SSLEngine không tự gửi các records đó; ứng dụng phải gọi wrap/unwrap và vận chuyển byte giữa hai đầu.

Không gửi application data tùy tiện trước khi handshake hoàn tất, trừ khi đang triển khai một tính năng TLS có semantics riêng và provider/API hỗ trợ rõ ràng.

## 13. Các trạng thái handshake

`SSLEngineResult.HandshakeStatus` cho biết bước tiếp theo engine cần ứng dụng thực hiện:

| Trạng thái | Hành động của ứng dụng |
|---|---|
| `NEED_WRAP` | Gọi wrap để tạo TLS records gửi ra |
| `NEED_UNWRAP` | Đọc thêm network bytes nếu cần rồi gọi unwrap |
| `NEED_TASK` | Chạy delegated task do engine cung cấp |
| `FINISHED` | Handshake vừa hoàn tất; trạng thái này xuất hiện trong kết quả thao tác |
| `NOT_HANDSHAKING` | Hiện không có handshake cần xử lý; có thể xử lý application data theo trạng thái kết nối |

`FINISHED` là trạng thái đặc biệt thường quan sát qua `SSLEngineResult.getHandshakeStatus()` của thao tác wrap/unwrap làm hoàn tất handshake. `engine.getHandshakeStatus()` sau đó thường trả về NOT_HANDSHAKING.

Đừng chỉ gọi beginHandshake rồi chờ một cờ boolean tự đổi. Ứng dụng phải điều phối đúng từng trạng thái và tiếp tục xử lý các handshake/post-handshake message khi provider yêu cầu.

## 14. Ý nghĩa của wrap

`wrap` nhận plaintext từ source buffer và tạo TLS bytes vào destination buffer:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

ByteBuffer plaintext = ByteBuffer.wrap(
        "hello".getBytes(StandardCharsets.UTF_8));

ByteBuffer encrypted = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(plaintext, encrypted);

System.out.println(result.getStatus());
System.out.println("consumed=" + result.bytesConsumed());
System.out.println("produced=" + result.bytesProduced());
```

Destination buffer phải ở write mode khi truyền vào wrap. Sau khi wrap, buffer chứa encrypted bytes ở write mode; cần flip trước khi ghi ra channel.

Trong handshake, wrap có thể được gọi với buffer rỗng để tạo ClientHello, Finished hoặc TLS control records. Vì vậy wrap không chỉ dùng cho application data.

## 15. Ý nghĩa của unwrap

`unwrap` nhận TLS bytes từ source buffer và ghi plaintext vào destination buffer:

```java
ByteBuffer encryptedInput = networkInput;
ByteBuffer plaintextOutput = ByteBuffer.allocate(
        engine.getSession().getApplicationBufferSize());

encryptedInput.flip();

SSLEngineResult result =
        engine.unwrap(encryptedInput, plaintextOutput);

encryptedInput.compact();
plaintextOutput.flip();

while (plaintextOutput.hasRemaining()) {
    byte value = plaintextOutput.get();
    // Chuyển byte plaintext tới parser/giao thức ứng dụng.
}
```

Ví dụ giả định `networkInput` đang ở write mode sau khi đọc từ channel. Flip chuyển nó sang read mode cho unwrap; compact giữ lại các byte chưa được tiêu thụ và đưa buffer về write mode để tiếp tục đọc.

Không coi một lần unwrap tương ứng đúng một application message. Một lần unwrap có thể tạo một phần plaintext, nhiều phần dữ liệu hoặc chỉ xử lý TLS control record.

## 16. Quy tắc flip, compact và partial I/O

NIO ByteBuffer có hai trạng thái thường gặp:

- Write mode: ứng dụng/engine ghi dữ liệu vào buffer.
- Read mode: ứng dụng/engine đọc dữ liệu từ buffer.

Chu trình cho network input:

```text
channel.read(networkIn)       // write mode
networkIn.flip()              // read mode
engine.unwrap(networkIn, appIn)
networkIn.compact()           // write mode, giữ byte còn dư
```

Chu trình cho network output:

```text
engine.wrap(appOut, networkOut) // write mode
networkOut.flip()               // read mode
channel.write(networkOut)       // có thể ghi một phần
networkOut.compact()            // write mode, giữ byte chưa gửi
```

Nếu channel.write chỉ gửi một phần, không clear buffer và ghi đè phần còn lại. Compact giữ các byte chưa được gửi để lần ghi kế tiếp tiếp tục từ đúng vị trí.

## 17. Xử lý BUFFER_UNDERFLOW

Khi unwrap trả về `BUFFER_UNDERFLOW`, network input chưa có đủ byte để engine xử lý record tiếp theo. Giữ các byte chưa tiêu thụ, đọc thêm dữ liệu từ transport rồi gọi unwrap lại.

```java
networkInput.flip();

SSLEngineResult result =
        engine.unwrap(networkInput, applicationInput);

networkInput.compact();

if (result.getStatus()
        == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
    // Giữ bytes còn lại trong networkInput.
    // Đăng ký/đợi sự kiện đọc thêm từ transport.
}
```

Không bỏ phần byte còn dư khi gặp underflow. Nếu clear networkInput, dữ liệu TLS record đã nhận một phần sẽ bị mất và handshake/record parsing có thể thất bại.

Nếu capacity của network input nhỏ hơn packet buffer size cần thiết, có thể phải mở rộng buffer rồi thử lại. Phân biệt trường hợp thiếu dữ liệu trên mạng với trường hợp buffer capacity không đủ.

Nếu buffer đã đầy sau `compact()` mà vẫn nhận BUFFER_UNDERFLOW, không thể đọc thêm byte vào buffer đó. Hãy mở rộng capacity, giữ nguyên byte còn lại rồi tiếp tục đọc; nếu không, vòng lặp sẽ không tiến triển.

## 18. Xử lý BUFFER_OVERFLOW

`BUFFER_OVERFLOW` cho biết destination buffer không đủ chỗ cho output của thao tác. Với wrap, destination là network output; với unwrap, destination là application output.

Cần mở rộng destination buffer và retry theo đúng trạng thái buffer. Không bỏ dữ liệu đã có trong buffer và không tiếp tục thao tác khác khiến dữ liệu bị ghi đè.

Ví dụ helper mở rộng buffer đang ở write mode:

```java
static ByteBuffer growWriteBuffer(ByteBuffer current, int minimumCapacity) {
    long doubled = (long) current.capacity() * 2L;
    int newCapacity = (int) Math.min(
            Integer.MAX_VALUE - 8L,
            Math.max(doubled, (long) minimumCapacity));

    if (newCapacity < minimumCapacity
            || newCapacity <= current.capacity()) {
        throw new IllegalStateException("Buffer capacity limit reached");
    }

    ByteBuffer larger = ByteBuffer.allocate(newCapacity);
    current.flip();
    larger.put(current);
    return larger;
}
```

Đoạn helper giữ lại nội dung đã ghi và trả về buffer ở write mode. Trong ứng dụng thực tế cần giới hạn dung lượng tối đa để tránh input từ peer làm tăng bộ nhớ vô hạn.

Nếu network output còn dữ liệu chưa ghi, có thể flush phần pending trước khi retry hoặc mở rộng buffer mà vẫn giữ nguyên byte pending.

## 19. Xử lý SSLEngineResult và số byte

Mỗi lần wrap/unwrap trả về `SSLEngineResult`, cần kiểm tra:

- `getStatus()`: OK, BUFFER_UNDERFLOW, BUFFER_OVERFLOW hoặc CLOSED.
- `getHandshakeStatus()`: engine cần bước handshake nào tiếp theo.
- `bytesConsumed()`: số byte source đã được engine tiêu thụ.
- `bytesProduced()`: số byte được ghi vào destination.

Không giả định OK nghĩa là đã xử lý hết source buffer. Cũng không giả định bytesProduced lớn hơn zero; một thao tác có thể chỉ cập nhật trạng thái handshake hoặc chờ thêm dữ liệu.

Vòng lặp cần tiến triển dựa trên bytesConsumed/bytesProduced và handshake status. Nếu không có tiến triển, đừng lặp vô hạn trên cùng buffer; hãy chờ network event, delegated task hoặc điều kiện buffer phù hợp.

## 20. Delegated task và NEED_TASK

Một số thao tác TLS như xác minh certificate có thể cần công việc được engine giao cho ứng dụng. Khi handshake status là `NEED_TASK`, lấy task bằng `getDelegatedTask()` và chạy chúng:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
```

Phải hoàn tất các delegated task cần thiết trước khi tiếp tục gọi wrap/unwrap cho engine đó. Nếu không, handshake có thể không tiến triển.

Task có thể tốn CPU hoặc thực hiện thao tác provider-specific. Trong event loop, chạy trực tiếp task dài có thể chặn các kết nối khác; có thể chuyển task sang executor, nhưng phải giữ trạng thái kết nối và chỉ resume engine sau khi toàn bộ task đã hoàn thành.

Không chạy đồng thời nhiều thao tác engine trong lúc delegated task của chính engine đó chưa hoàn tất.

## 21. NEED_UNWRAP_AGAIN trên JDK hiện đại

Các JDK hiện đại có trạng thái `NEED_UNWRAP_AGAIN` trong HandshakeStatus. Trạng thái này được bổ sung sau Java 5, xuất hiện trong một số luồng TLS hiện đại, bao gồm xử lý TLS 1.3.

Khi engine trả về NEED_UNWRAP_AGAIN, ứng dụng gọi unwrap lại với source buffer rỗng và application destination phù hợp; không đợi một lần đọc network mới hoặc đăng ký OP_READ chỉ vì trạng thái này. Sau đó xử lý status và byte count của kết quả.

Không viết event loop chỉ biết NEED_WRAP/NEED_UNWRAP/NEED_TASK rồi mặc định mọi trạng thái khác là hoàn tất. Nếu triển khai trên JDK mới, phải xử lý các enum state bổ sung theo Javadoc của runtime mục tiêu.

Đây là một khác biệt phiên bản cần lưu ý khi một codebase Java 5 được chạy trên JDK hiện đại và bật TLS 1.3.

## 22. Điều phối handshake theo state machine

Một handshake loop cần làm đúng hành động engine yêu cầu và dừng chờ I/O khi cần:

```text
beginHandshake
      |
      v
inspect engine/result handshake status
      |
      +-- NEED_TASK ----------> run all delegated tasks
      |                              |
      |                              v
      |                         inspect status
      |
      +-- NEED_WRAP ----------> wrap(empty or pending data)
      |                              |
      |                              v
      |                         flush network output
      |                              |
      |                              v
      |                         inspect status
      |
      +-- NEED_UNWRAP --------> read network bytes if needed
      |                              |
      |                              v
      |                            unwrap
      |                              |
      |                              v
      |                         inspect status
      |
      +-- NEED_UNWRAP_AGAIN --> unwrap with empty source buffer
      |                         (JDK 9+)
      |
      +-- FINISHED (result) --> handshake completed
      |
      +-- NOT_HANDSHAKING ----> application phase
```

Đây là sơ đồ điều phối, không phải một vòng lặp blocking hoàn chỉnh. Trong non-blocking transport, NEED_UNWRAP khi chưa có đủ dữ liệu phải đăng ký chờ OP_READ; NEED_WRAP khi còn encrypted output phải đăng ký OP_WRITE.

`FINISHED` được lấy từ `SSLEngineResult` của thao tác vừa hoàn tất handshake; không chờ `engine.getHandshakeStatus()` trả về FINISHED.

Handshake có thể tạo dữ liệu application hoặc post-handshake message theo protocol/provider. Sau khi handshake ban đầu hoàn tất, ứng dụng vẫn phải tiếp tục xử lý trạng thái engine phát sinh trong lúc trao đổi dữ liệu.

## 23. Buffer size và giới hạn bộ nhớ

`SSLSession.getPacketBufferSize()` cung cấp kích thước packet buffer gợi ý; `getApplicationBufferSize()` cung cấp kích thước application buffer gợi ý.

Có thể khởi tạo buffer theo session:

```java
SSLSession session = engine.getSession();

ByteBuffer networkInput =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer networkOutput =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer applicationInput =
        ByteBuffer.allocate(session.getApplicationBufferSize());
```

Các giá trị này là hướng dẫn cho buffer sizing, không phải giới hạn bảo đảm rằng mọi lần wrap/unwrap luôn vừa. Sau handshake hoặc khi provider/protocol thay đổi trạng thái, hãy kiểm tra kết quả và tăng capacity khi cần.

Đặt ngưỡng tối đa cho từng buffer, tổng bộ nhớ mỗi connection và tổng số connection. Không để peer gửi dữ liệu khiến buffer tăng không giới hạn; khi vượt ngưỡng, đóng kết nối theo policy.

## 24. Gửi application data sau handshake

Sau khi handshake hoàn tất, ứng dụng đưa plaintext vào application output buffer rồi gọi wrap để mã hóa:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

ByteBuffer applicationData = ByteBuffer.wrap(
        "request".getBytes(StandardCharsets.UTF_8));

ByteBuffer networkData = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result =
        engine.wrap(applicationData, networkData);

if (result.getStatus() == SSLEngineResult.Status.OK) {
    networkData.flip();
    // Ghi networkData ra SocketChannel.
}
```

Một lần wrap có thể chỉ tiêu thụ một phần plaintext. Nếu source còn dữ liệu, tiếp tục wrap khi network output đã được flush hoặc còn đủ capacity.

Không gửi trực tiếp plaintext xuống transport. Không giả định một application write tương ứng một TLS record hoặc một lần channel.write.

## 25. Nhận application data

Khi network input có byte, unwrap để lấy plaintext:

```java
networkInput.flip();

SSLEngineResult result =
        engine.unwrap(networkInput, applicationInput);

networkInput.compact();

switch (result.getStatus()) {
    case OK:
        break;

    case BUFFER_UNDERFLOW:
        // Giữ byte còn lại, chờ đọc thêm.
        break;

    case BUFFER_OVERFLOW:
        // Tăng applicationInput capacity rồi thử lại.
        break;

    case CLOSED:
        // Inbound TLS đã đóng; xử lý đóng kết nối.
        break;
}
```

Trước khi xét status, nếu `applicationInput.position() > 0`, chuyển buffer sang read mode, chuyển phần plaintext đã tạo cho `consumePlaintext`, rồi compact để giữ byte parser chưa tiêu thụ. Khi BUFFER_OVERFLOW, mở rộng application buffer sau khi bảo toàn phần dữ liệu còn lại rồi retry. `consumePlaintext` là logic giao thức ứng dụng; parser phải giữ trạng thái framing nếu message đến từng phần.

Không dùng ranh giới TLS record làm ranh giới message nghiệp vụ. TLS bảo vệ stream byte; protocol phía trên quyết định framing.

## 26. Tích hợp với SocketChannel non-blocking

Trong non-blocking mode, `SocketChannel.read` và `write` có thể chỉ xử lý một phần dữ liệu hoặc trả về zero. Ứng dụng cần lưu trạng thái buffer và đăng ký interest operation phù hợp với Selector.

Các quy tắc thường dùng:

- Có encrypted bytes cần gửi: bật OP_WRITE.
- Cần thêm encrypted bytes để unwrap: bật OP_READ.
- Có plaintext cần wrap: chạy wrap khi engine sẵn sàng và network output có chỗ.
- Delegated task đang chạy: tạm dừng thao tác engine, tiếp tục sau khi task hoàn tất.
- Buffer output còn pending: không clear; tiếp tục ghi khi channel writable.

Không giữ OP_WRITE bật liên tục khi network output rỗng, vì channel thường luôn writable và selector có thể tạo busy loop.

SSLEngine không tự quản lý Selector key hoặc connection state. Ứng dụng cần giữ một state object riêng cho mỗi connection.

## 27. Backpressure và giới hạn hàng đợi

Nếu ứng dụng tạo plaintext nhanh hơn tốc độ mạng gửi encrypted bytes, hàng đợi sẽ tăng. Ngược lại, peer có thể gửi nhanh hơn tốc độ ứng dụng tiêu thụ plaintext.

Cần có giới hạn cho:

- Plaintext đang chờ wrap.
- TLS bytes đang chờ socket write.
- Network bytes đã đọc nhưng chưa unwrap.
- Plaintext đã giải mã nhưng chưa được ứng dụng xử lý.
- Số lượng connection và delegated task đang chạy.

Khi queue đạt ngưỡng, tạm ngừng nhận thêm application data hoặc giảm OP_READ theo thiết kế. Khi queue giảm, khôi phục đọc. Giới hạn phải tránh deadlock do ngừng đọc TLS control record cần cho tiến trình khác.

Backpressure là trách nhiệm của transport/application, không phải một tính năng tự động của SSLEngine.

## 28. Đóng TLS đúng cách với close_notify

TLS có alert đóng phiên `close_notify` để báo rằng bên gửi đã kết thúc dữ liệu một cách có trật tự. Gọi `closeOutbound()` để yêu cầu engine tạo alert này:

```java
engine.closeOutbound();

ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOutput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

while (!engine.isOutboundDone()) {
    SSLEngineResult result =
            engine.wrap(empty, networkOutput);

    networkOutput.flip();
    // Flush toàn bộ networkOutput ra transport.
    networkOutput.compact();

    if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
        // Tăng capacity rồi tiếp tục.
    }
}
```

Đây là skeleton minh họa; thao tác flush phải xử lý partial write và giữ byte chưa gửi. Không đóng socket ngay sau closeOutbound nếu close_notify vẫn còn trong network output buffer.

Với SocketChannel non-blocking, không thể giả định flush hoàn tất trong một lần gọi. Nếu còn byte pending, giữ buffer ở read mode hoặc compact theo quy ước connection state, chờ OP_WRITE rồi tiếp tục gửi; không gọi wrap tiếp theo theo cách ghi đè alert đang chờ.

Một phía có thể đóng outbound trong khi vẫn cần đọc dữ liệu từ peer. Xử lý half-close phải theo protocol ứng dụng và trạng thái inbound/outbound riêng.

## 29. Phát hiện kết nối bị cắt mà không có close_notify

Nếu transport báo EOF trước khi peer gửi TLS close_notify, gọi `closeInbound()` để engine kiểm tra trạng thái đóng. Engine có thể ném `SSLException` khi nhận EOF bất thường.

Không coi EOF TCP là tương đương TLS close_notify. EOF không có alert có thể biểu thị kết nối bị cắt giữa chừng và ứng dụng không thể biết dữ liệu cuối có bị mất hay không.

```java
try {
    engine.closeInbound();
} catch (SSLException e) {
    // Peer đóng transport mà không gửi TLS close_notify.
    // Xử lý như kết thúc TLS bất thường.
}
```

Không bỏ qua lỗi truncation nếu dữ liệu được dùng cho giao dịch, xác thực hoặc tác vụ cần tính toàn vẹn. Log trạng thái đóng và xử lý theo policy của protocol.

## 30. ALPN và lựa chọn application protocol

ALPN cho phép hai đầu TLS thương lượng protocol tầng ứng dụng, ví dụ HTTP/2 hoặc HTTP/1.1. API `SSLParameters.setApplicationProtocols` và `SSLEngine.getApplicationProtocol` được bổ sung từ Java 9.

Ví dụ phía client:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setApplicationProtocols(
        new String[] { "h2", "http/1.1" });
engine.setSSLParameters(parameters);

// Sau khi handshake hoàn tất:
String selected = engine.getApplicationProtocol();
```

Server phải cấu hình protocol được hỗ trợ và chính sách chọn protocol tương ứng. Chỉ dùng application protocol mà ứng dụng thực sự triển khai.

Nếu runtime cũ hơn Java 9, các API ALPN này không có sẵn trong JDK. Không dùng reflection hoặc giả định TLS handshake tự chọn đúng protocol tầng ứng dụng nếu không có ALPN.

## 31. Mutual TLS và client authentication

Trong mutual TLS, cả client và server đều xác thực certificate của peer. Server yêu cầu client certificate bằng `setNeedClientAuth(true)` hoặc policy phù hợp; client phải có KeyManager chứa certificate/private key.

Xác thực certificate chỉ là một phần của authorization. Sau handshake, ứng dụng vẫn phải ánh xạ identity trong certificate (subject/SAN hoặc thông tin được policy xác nhận) sang principal/role và kiểm tra quyền truy cập.

Không tự động cấp quyền cao chỉ vì certificate được ký bởi CA tin cậy. Trust chain chứng minh certificate được tin cậy theo truststore, còn quyền nghiệp vụ cần policy riêng.

## 32. SSLSession và thông tin phiên đã thương lượng

Sau handshake, có thể lấy session và ghi nhận protocol/cipher suite:

```java
SSLSession session = engine.getSession();

String protocol = session.getProtocol();
String cipherSuite = session.getCipherSuite();
String peerHost = session.getPeerHost();

System.out.println(protocol);
System.out.println(cipherSuite);
System.out.println(peerHost);
```

Trước khi handshake hoàn tất, thông tin session có thể là trạng thái ban đầu hoặc chưa phản ánh phiên đã thương lượng. Chỉ ghi nhận kết quả như protocol/cipher sau khi handshake hoàn tất.

Không log private key, secret, session ticket hoặc dữ liệu nhạy cảm. Log metadata cần thiết cho chẩn đoán nhưng tránh lưu certificate/token hoặc thông tin cá nhân không cần thiết.

## 33. Thread safety và quyền sở hữu engine

`SSLEngine` không được thiết kế để nhiều thread gọi wrap, unwrap, beginHandshake hoặc close đồng thời mà không có đồng bộ hóa. Mô hình dễ kiểm soát là một event loop hoặc một connection owner điều phối engine.

Các nguyên tắc:

- Mỗi connection có một SSLEngine riêng.
- Không dùng chung engine giữa hai connection.
- Không gọi wrap/unwrap đồng thời trên cùng engine.
- Delegated task phải hoàn thành trước khi engine tiếp tục tiến trình cần task.
- Nếu task được offload sang executor, chỉ thread owner resume engine sau khi task hoàn tất.
- Quản lý buffer và Selector state dưới cùng một connection owner hoặc lock rõ ràng.

Có thể chia sẻ cấu hình SSLContext giữa nhiều connection theo thiết kế ứng dụng, nhưng không chia sẻ SSLEngine như một singleton.

## 34. Timeout, handshake và tài nguyên

Handshake có thể bị peer trì hoãn hoặc không bao giờ hoàn tất. Ứng dụng phải đặt timeout cho:

- TCP connect trước TLS.
- TLS handshake.
- Thời gian chờ delegated task.
- Thời gian không có tiến triển khi đọc/ghi.
- Thời gian đóng TLS và chờ close_notify theo policy.

Giới hạn số handshake đồng thời và chi phí xác minh certificate để tránh một lượng lớn kết nối mới làm cạn CPU hoặc bộ nhớ.

Timeout cần được phối hợp với selector, buffer và engine lifecycle. Khi hủy connection, dừng task liên quan, đóng channel, giải phóng queue và không để callback cũ tiếp tục thao tác trên engine đã đóng.

## 35. Lỗi thường gặp và chẩn đoán

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ SSLEngine tự đọc/ghi socket | Không có dữ liệu được truyền | Tự triển khai transport I/O |
| Quên setUseClientMode/set server mode | Handshake thất bại | Chọn mode trước beginHandshake |
| Không xử lý NEED_TASK | Handshake dừng | Chạy delegated task |
| Chỉ xử lý NEED_WRAP/NEED_UNWRAP | Không tương thích một số flow JDK mới | Xử lý NEED_UNWRAP_AGAIN khi runtime hỗ trợ |
| Gọi wait/block trong event loop | Chặn các connection khác | Dùng non-blocking state machine |
| Clear buffer sau partial write | Mất encrypted bytes | Flip/write/compact và giữ pending bytes |
| Bỏ byte khi BUFFER_UNDERFLOW | TLS record bị hỏng | Compact và đọc thêm |
| Không tăng buffer khi BUFFER_OVERFLOW | Không thể tiến triển | Grow có giới hạn và retry |
| Không drain network output | Peer không nhận được handshake/data | Flush encrypted bytes |
| Không xác thực hostname | Kết nối được server giả mạo | Endpoint identification HTTPS |
| Trust-all certificate | Mất xác thực peer | Truststore và PKIX validation |
| Bật protocol/cipher cũ | Hạ mức bảo mật | Theo policy TLS hiện hành |
| Đóng TCP trước close_notify | Peer thấy truncation | Gửi và flush close_notify |
| Coi EOF TCP là TLS close_notify | Bỏ sót kết thúc bất thường | Gọi closeInbound và xử lý SSLException |
| Chia sẻ engine giữa nhiều thread | Race condition, corrupt state | Một connection owner |
| Dùng TLS record như message boundary | Parser ứng dụng sai framing | Framing ở protocol tầng trên |
| Không giới hạn buffer/queue | Cạn bộ nhớ | Backpressure và quota theo connection |

## 36. Bài thực hành

**Bối cảnh:** Xây một client Java kết nối tới server TLS bằng SocketChannel non-blocking. Client phải hỗ trợ handshake, gửi request, nhận response và đóng kết nối đúng chuẩn.

### Bài A — Khởi tạo engine

1. Tạo SSLContext với truststore được quản lý.
2. Tạo SSLEngine cho hostname và port.
3. Đặt client mode.
4. Bật endpoint identification algorithm HTTPS.
5. Chọn protocol theo allowlist của runtime.

### Bài B — Handshake state machine

1. Gọi beginHandshake.
2. Xử lý NEED_WRAP bằng wrap buffer rỗng và flush network output.
3. Xử lý NEED_UNWRAP bằng đọc network và unwrap.
4. Chạy delegated task khi NEED_TASK.
5. Xử lý NEED_UNWRAP_AGAIN trên JDK hỗ trợ.
6. Xác nhận handshake hoàn tất trước application data.

### Bài C — Buffer và partial I/O

1. Tạo network input/output và application input/output buffers.
2. Thực hiện flip/compact đúng chiều.
3. Mô phỏng partial SocketChannel.write.
4. Xử lý BUFFER_UNDERFLOW và BUFFER_OVERFLOW.
5. Giới hạn buffer capacity và hàng đợi.

### Bài D — TLS application data

1. Wrap plaintext request.
2. Ghi toàn bộ encrypted bytes ra channel.
3. Đọc response và unwrap thành plaintext.
4. Xử lý message framing riêng với TLS record.
5. Kiểm tra protocol/cipher sau handshake.

### Bài E — Đóng và xử lý lỗi

1. Gọi closeOutbound.
2. Wrap và flush close_notify.
3. Xử lý peer close_notify và EOF bất thường.
4. Thêm handshake timeout và delegated task timeout.
5. Chạy test với certificate sai hostname, certificate không tin cậy và kết nối bị cắt giữa chừng.

**Tiêu chí hoàn thành:** giải thích được ranh giới TLS/transport, điều phối đúng handshake, quản lý buffer và partial I/O, xác thực peer, xử lý close_notify và xây được state machine không block event loop.

## 37. Ghi nhớ trọng tâm

- `SSLEngine` thực hiện TLS trên buffer nhưng không tự đọc/ghi socket.
- `wrap` biến plaintext thành TLS bytes; `unwrap` biến TLS bytes thành plaintext.
- Mỗi connection cần một engine riêng và một connection owner điều phối trạng thái.
- Chọn client/server mode trước `beginHandshake()`.
- Xử lý NEED_WRAP, NEED_UNWRAP, NEED_TASK và các trạng thái hiện đại như NEED_UNWRAP_AGAIN.
- FINISHED thường được quan sát qua SSLEngineResult của thao tác hoàn tất handshake.
- Delegated task phải hoàn thành trước khi tiếp tục thao tác engine liên quan.
- Quản lý đúng flip, compact, partial read/write và pending encrypted bytes.
- BUFFER_UNDERFLOW cần thêm input; BUFFER_OVERFLOW cần destination lớn hơn.
- Dùng packet/application buffer size từ SSLSession làm gợi ý, có giới hạn bộ nhớ và backpressure.
- TLS record không phải application message boundary.
- Dùng truststore đáng tin cậy và endpoint identification để xác thực server.
- Ưu tiên TLS 1.3/1.2 theo provider và security policy; tránh protocol/cipher đã lỗi thời.
- Đóng outbound bằng close_notify và xử lý EOF thiếu close_notify như kết thúc bất thường.
- ALPN có API JDK từ Java 9; TLS 1.3 được hỗ trợ từ JDK 11.
- SSLEngine là API từ Java 5 và vẫn áp dụng cho transport non-blocking trong Java hiện đại.

Các mốc phiên bản đáng nhớ: `SSLEngine` từ Java 5; `SSLParameters` từ Java 6; endpoint identification algorithm từ Java 7; `StandardCharsets` từ Java 7; API SNI trong `SSLParameters` từ Java 8; ALPN và `NEED_UNWRAP_AGAIN` từ Java 9; TLS 1.3 từ JDK 11.

### Tài liệu tham khảo chuẩn

- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [Java SE API — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html)
- [Java SE API — SSLContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html)
- [Java SE API — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html)
- [Java SE API — SSLSession](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSession.html)
- [Java SE API — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325.html)
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html)
