# Khởi tạo từ SSLContext và vai trò client, server

## 1. SSLContext và SSLEngine phối hợp như thế nào?

TLS bảo vệ dữ liệu truyền giữa hai đầu kết nối bằng mã hóa, kiểm tra tính toàn vẹn và xác thực danh tính theo chứng thư. Trong Java, `SSLContext` là điểm khởi tạo cấu hình TLS và vật liệu mật mã; từ context đó, ứng dụng tạo một `SSLEngine` cho từng kết nối.

`SSLEngine` triển khai trạng thái giao thức TLS độc lập với socket. Ứng dụng điều khiển việc đọc/ghi mạng, còn engine mã hóa dữ liệu ứng dụng thành TLS record và giải mã TLS record thành dữ liệu ứng dụng. Cách tổ chức này phù hợp với server dùng NIO, event loop hoặc transport không đồng bộ.

`SSLContext` và `SSLEngine` được đưa vào Java 5 và vẫn là API chuẩn trong Java hiện đại. Các thành phần chính:

- `SSLContext` chứa cấu hình protocol/provider và các manager dùng cho xác thực, khóa.
- `KeyManager` cung cấp khóa riêng và chứng thư cục bộ khi peer yêu cầu xác thực.
- `TrustManager` quyết định chứng thư peer có được tin cậy hay không.
- `SSLEngine.setUseClientMode()` xác định engine bắt tay với vai trò client hay server.
- `beginHandshake()` khởi động quá trình thương lượng TLS.
- `wrap()` biến dữ liệu ứng dụng thành TLS record; `unwrap()` giải mã TLS record thành dữ liệu ứng dụng.

## 2. Vòng đời từ SSLContext đến một kết nối TLS

Quy trình tổng quát:

1. Nạp key store hoặc trust store theo chính sách triển khai.
2. Tạo `KeyManagerFactory` và/hoặc `TrustManagerFactory`.
3. Khởi tạo `SSLContext` bằng các manager phù hợp.
4. Tạo một `SSLEngine` riêng cho kết nối.
5. Chọn client mode hoặc server mode trước handshake.
6. Cấu hình xác thực peer và các tham số TLS cần thiết.
7. Bắt đầu handshake, xử lý wrap/unwrap và delegated task.
8. Khi handshake hoàn tất, trao đổi dữ liệu ứng dụng qua engine.
9. Đóng TLS có trật tự để gửi close_notify.

```text
KeyStore / TrustStore
        |
        v
KeyManagerFactory / TrustManagerFactory
        |
        v
     SSLContext
        |
        +-----------------------+
        |                       |
        v                       v
 createSSLEngine()       createSSLEngine(host, port)
        |                       |
        v                       v
  Server SSLEngine        Client SSLEngine
  clientMode=false        clientMode=true
        |                       |
        +-----------+-----------+
                    |
                    v
             beginHandshake()
                    |
                    v
        NEED_WRAP / NEED_UNWRAP / NEED_TASK
                    |
                    v
             TLS established
                    |
                    v
             wrap / unwrap
```

`SSLContext` có thể được tái sử dụng để tạo nhiều engine. Mỗi engine đại diện cho một phiên kết nối cụ thể; không dùng một `SSLEngine` cho nhiều kết nối độc lập.

## 3. Khởi tạo SSLContext

`SSLContext.getInstance("TLS")` yêu cầu provider cung cấp context cho họ giao thức TLS. Chuỗi `"TLS"` không có nghĩa ứng dụng chỉ dùng một phiên bản TLS cụ thể; các phiên bản và cipher suite được hỗ trợ còn phụ thuộc JDK, provider, cấu hình bảo mật và peer.

```java
import javax.net.ssl.SSLContext;
import java.security.SecureRandom;

SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, new SecureRandom());
```

Ba tham số của `init()`:

| Tham số | Vai trò |
| --- | --- |
| `KeyManager[]` | Chứng thư và private key cục bộ, nếu peer yêu cầu |
| `TrustManager[]` | Xác minh chứng thư của peer |
| `SecureRandom` | Nguồn ngẫu nhiên mật mã cho hoạt động TLS |

Nếu một mảng manager là `null`, provider có thể dùng cơ chế mặc định của nó. Trong ứng dụng cần hành vi xác thực rõ ràng, nên khởi tạo manager tường minh theo trust store/key store được quản trị.

Không tạo `TrustManager` chấp nhận mọi chứng thư. Cấu hình trust-all làm mất xác thực peer và khiến kết nối dễ bị giả mạo dù dữ liệu vẫn được mã hóa.

## 4. KeyManagerFactory và chứng thư phía server

Server TLS thông thường cần chứng thư cùng private key để chứng minh danh tính. Các thông tin này thường được lưu trong key store được bảo vệ bằng mật khẩu và quyền truy cập phù hợp.

Ví dụ khởi tạo key manager từ PKCS12:

```java
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;

KeyStore keyStore = KeyStore.getInstance("PKCS12");
keyStore.load(keyStoreInputStream, keyStorePassword);

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(keyStore, privateKeyPassword);

KeyManager[] keyManagers = kmf.getKeyManagers();
```

`keyStoreInputStream` là stream đã mở tới file key store được triển khai quản lý. Đóng stream trong `finally` sau khi nạp xong. Không ghi mật khẩu thật vào source code, command line hoặc log; lấy secret từ secret manager hoặc cơ chế cấp phát an toàn của môi trường.

Tạo context cho server:

```java
SSLContext serverContext = SSLContext.getInstance("TLS");
serverContext.init(
        keyManagers,
        null,
        new SecureRandom());
```

Trong ví dụ, TrustManager chưa được chỉ định vì server chưa yêu cầu xác thực client bằng chứng thư. Nếu triển khai mutual TLS (mTLS), server cần TrustManager để xác minh chứng thư client và cần cấu hình engine yêu cầu client authentication.

## 5. TrustManagerFactory và xác minh peer

Trust manager kiểm tra chuỗi chứng thư của peer theo trust anchor được cấu hình. Client thông thường phải xác minh chứng thư server; server chỉ cần xác minh chứng thư client nếu giao thức ứng dụng yêu cầu mTLS.

Dùng trust store mặc định của runtime:

```java
import java.security.KeyStore;
import javax.net.ssl.TrustManagerFactory;

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init((KeyStore) null);

TrustManager[] trustManagers = tmf.getTrustManagers();
```

`init((KeyStore) null)` yêu cầu provider dùng trust store mặc định theo cấu hình runtime. Nếu ứng dụng dùng trust store riêng, nạp `KeyStore` tương ứng và truyền nó vào `init()`.

Tạo context cho client:

```java
SSLContext clientContext = SSLContext.getInstance("TLS");
clientContext.init(
        null,
        trustManagers,
        new SecureRandom());
```

Nếu client cần gửi chứng thư của chính nó trong mTLS, truyền thêm `KeyManager[]` vào tham số đầu tiên. Trust manager và key manager có nhiệm vụ khác nhau: một bên xác minh peer, bên còn lại cung cấp danh tính cục bộ.

### 5.1. Xác minh chuỗi chứng thư và xác minh hostname

Xác minh chuỗi chứng thư trả lời câu hỏi: chứng thư có được ký bởi CA hoặc trust anchor được tin cậy, còn hiệu lực và thỏa chính sách hay không?

Xác minh hostname trả lời câu hỏi khác: chứng thư hợp lệ đó có được cấp cho đúng tên máy chủ mà client định kết nối hay không?

Hai bước này không thể thay thế nhau. Một chứng thư hợp lệ cho host A không chứng minh danh tính của host B.

Trên JDK hiện đại, client dùng `SSLParameters` có thể đặt endpoint identification algorithm trước handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

`SSLParameters` được bổ sung từ Java 6; phương thức `setEndpointIdentificationAlgorithm()` có từ Java 7. Giá trị `"HTTPS"` áp dụng quy tắc xác minh endpoint theo HTTPS. Với giao thức ứng dụng khác, dùng chính sách định danh phù hợp với giao thức đó. Đây là cấu hình hiện đại, không phải API có sẵn trong Java 5.

Không tắt xác minh hostname chỉ để khắc phục lỗi chứng thư. Hãy sửa SAN/hostname, trust chain hoặc cấu hình endpoint đúng.

## 6. Tạo SSLEngine cho vai trò client

Client thường biết host và port đích. Dùng overload có peer host/port để cung cấp thông tin peer cho engine:

```java
String host = "api.example.net";
int port = 443;

SSLEngine engine = clientContext.createSSLEngine(host, port);
engine.setUseClientMode(true);
```

Client mode khiến engine khởi tạo handshake theo vai trò client. Phải gọi `setUseClientMode(true)` trước `beginHandshake()` hoặc trước khi engine bắt đầu handshake ngầm qua wrap/unwrap.

Sau đó, cấu hình xác minh hostname và các SSLParameters khác trước khi bắt đầu handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);

engine.beginHandshake();
```

Peer host/port giúp engine biết thông tin peer trong quá trình TLS. Việc truyền host không nên được hiểu là thay thế xác minh hostname; ứng dụng cần bật endpoint identification hoặc thực hiện kiểm tra định danh theo giao thức của mình.

## 7. Tạo SSLEngine cho vai trò server

Server thường tạo engine không cần peer host/port:

```java
SSLEngine engine = serverContext.createSSLEngine();
engine.setUseClientMode(false);
```

Server mode khiến engine chờ ClientHello và thương lượng với vai trò server. Server context phải có key manager cung cấp chứng thư/private key phù hợp với cấu hình TLS và yêu cầu của client.

Không dùng client context thiếu private key để tạo server engine rồi mong server tự có chứng thư. Việc khởi tạo context cần phản ánh đúng vai trò và vật liệu mật mã của endpoint.

## 8. Mutual TLS và yêu cầu client certificate

Trong mTLS, cả client lẫn server đều xác thực bằng chứng thư. Server yêu cầu client gửi chứng thư; client cần có key manager chứa danh tính phù hợp; server cần trust manager tin cậy CA cấp chứng thư client.

Trên server engine:

```java
SSLEngine engine = serverContext.createSSLEngine();
engine.setUseClientMode(false);
engine.setNeedClientAuth(true);
```

`setNeedClientAuth(true)` yêu cầu client cung cấp chứng thư. Nếu client không gửi chứng thư phù hợp hoặc chứng thư không được trust manager chấp nhận, handshake sẽ thất bại.

Trên client, context phải có key manager nếu client cần trình chứng thư:

```java
SSLContext mutualTlsClientContext =
        SSLContext.getInstance("TLS");
mutualTlsClientContext.init(
        clientKeyManagers,
        trustManagers,
        new SecureRandom());

SSLEngine clientEngine =
        mutualTlsClientContext.createSSLEngine(host, port);
clientEngine.setUseClientMode(true);
```

Chỉ bật mTLS khi hệ thống có quy trình cấp phát, luân chuyển và thu hồi chứng thư client. Không dùng chứng thư chung cho nhiều người dùng hoặc dịch vụ nếu chính sách yêu cầu định danh riêng.

## 9. Chọn protocol và cipher suite theo chính sách hiện hành

TLS protocol và cipher suite được thương lượng giữa hai đầu. JDK/provider có tập hỗ trợ và mặc định thay đổi theo phiên bản, bản cập nhật bảo mật và chính sách hệ thống.

Kiểm tra cấu hình engine:

```java
System.out.println(
        Arrays.toString(engine.getSupportedProtocols()));
System.out.println(
        Arrays.toString(engine.getEnabledProtocols()));
System.out.println(
        Arrays.toString(engine.getEnabledCipherSuites()));
```

Nguyên tắc:

- Dùng JDK còn được hỗ trợ và cập nhật bản vá bảo mật.
- Ưu tiên TLS 1.3 và TLS 1.2 khi chúng được runtime/provider hỗ trợ và chính sách hệ thống cho phép.
- Không bật SSLv3, TLS 1.0 hoặc TLS 1.1 cho hệ thống mới.
- Không ép cipher suite yếu hoặc thuật toán đã bị loại khỏi chính sách bảo mật.
- Ưu tiên mặc định an toàn của JDK hiện đại; chỉ override khi có yêu cầu tương thích được đánh giá và thời hạn loại bỏ rõ ràng.

`SSLContext.getInstance("TLS")` không đảm bảo cùng một tập protocol trên mọi JDK. Đừng dựa vào tên context để suy ra phiên bản TLS thực tế; kiểm tra enabled protocols và chính sách triển khai.

TLS 1.3 không có trên Java 5 runtime. Các khái niệm `SSLContext` và `SSLEngine` bắt đầu từ Java 5, nhưng triển khai bảo mật hiện nay phải chạy trên JDK hiện đại có hỗ trợ giao thức và bản vá phù hợp. Không triển khai mới trên Java 5 runtime đã hết vòng đời hỗ trợ.

## 10. Handshake và trạng thái của SSLEngine

Sau khi cấu hình vai trò, gọi:

```java
engine.beginHandshake();
```

Engine có thể yêu cầu ứng dụng thực hiện một trong các hành động:

| HandshakeStatus | Ý nghĩa | Việc ứng dụng cần làm |
| --- | --- | --- |
| `NEED_WRAP` | Cần tạo TLS record gửi cho peer | Gọi `wrap()` và gửi bytes ra transport |
| `NEED_UNWRAP` | Cần nhận thêm TLS record từ peer | Đọc bytes vào network buffer rồi gọi `unwrap()` |
| `NEED_UNWRAP_AGAIN` | JDK có thể xử lý thêm dữ liệu đã có trong engine mà chưa cần đọc network bytes mới | Gọi `unwrap()` lại với dữ liệu/buffer hiện có theo trạng thái engine |
| `NEED_TASK` | Có delegated task cần chạy | Lấy task bằng `getDelegatedTask()` và thực thi |
| `FINISHED` | Handshake vừa hoàn tất trong kết quả thao tác | Chuyển sang trao đổi dữ liệu ứng dụng |
| `NOT_HANDSHAKING` | Không có handshake đang chờ | Có thể xử lý dữ liệu ứng dụng hoặc bắt đầu handshake khi phù hợp |

`FINISHED` thường xuất hiện trong `SSLEngineResult` của lần wrap/unwrap hoàn tất handshake. Khi gọi `engine.getHandshakeStatus()` sau đó, engine thường trả `NOT_HANDSHAKING`.

`NEED_UNWRAP_AGAIN` được bổ sung từ Java 9. Khi gặp trạng thái này, event loop không nên chờ socket readable một cách máy móc; engine đang yêu cầu tiếp tục unwrap dữ liệu đã có trong nội bộ/buffer hiện tại. Với code phải tương thích Java 5, trạng thái này không tồn tại; với JDK hiện đại, phải xử lý trạng thái mà runtime có thể trả về.

Handshake có thể cần nhiều vòng wrap/unwrap. Không giả định một lần gọi `beginHandshake()` là đủ để kết nối sẵn sàng.

## 11. wrap() và unwrap()

Hai phương thức cốt lõi:

- `wrap(src, dst)` đọc dữ liệu plaintext từ source buffer, mã hóa và ghi TLS record vào destination network buffer.
- `unwrap(src, dst)` đọc TLS record từ source network buffer, giải mã và ghi plaintext vào destination application buffer.

```text
Ứng dụng gửi dữ liệu
      |
      v
 applicationOut (plaintext)
      |
      v
  SSLEngine.wrap()
      |
      v
 networkOut (TLS records)
      |
      v
 SocketChannel / transport

SocketChannel / transport
      |
      v
 networkIn (TLS records)
      |
      v
 SSLEngine.unwrap()
      |
      v
 applicationIn (plaintext)
      |
      v
 Ứng dụng nhận dữ liệu
```

`SSLEngine` không tự đọc hoặc ghi socket. Ứng dụng phải quản lý transport, buffer, partial read/write và backpressure.

## 12. Phân biệt SSLEngineResult.Status với HandshakeStatus

Mỗi lần gọi `wrap()` hoặc `unwrap()` trả về `SSLEngineResult`. Kết quả có hai loại trạng thái khác nhau:

| Nhóm trạng thái | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Result status | `OK` | Thao tác hoàn tất theo điều kiện hiện tại |
| Result status | `BUFFER_OVERFLOW` | Destination buffer không đủ chỗ |
| Result status | `BUFFER_UNDERFLOW` | Source buffer chưa có đủ bytes cho TLS record |
| Result status | `CLOSED` | Engine đã đóng hướng tương ứng |
| Handshake status | `NEED_WRAP` | Cần tạo thêm TLS record |
| Handshake status | `NEED_UNWRAP` | Cần nhận thêm TLS record |
| Handshake status | `NEED_UNWRAP_AGAIN` | Cần gọi unwrap tiếp mà không chờ network read mới |
| Handshake status | `NEED_TASK` | Cần chạy delegated task |
| Handshake status | `FINISHED` | Handshake hoàn tất trong thao tác này |
| Handshake status | `NOT_HANDSHAKING` | Không có handshake đang chờ |

Không nhầm `OK` với `FINISHED`: `OK` nói về kết quả thao tác buffer; `FINISHED` nói về trạng thái handshake.

## 13. Delegated task

Khi handshake cần một tác vụ phụ, engine trả về `NEED_TASK`. Ứng dụng lấy task:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
```

Các task có thể thực hiện công việc như kiểm tra chứng thư hoặc xử lý mật mã phụ thuộc provider. Phải chạy xong các task cần thiết trước khi tiếp tục handshake.

Trong server NIO có nhiều kết nối, không nên chạy một tác vụ chậm trên event-loop nếu điều đó chặn các kết nối khác. Có thể chuyển task sang executor phù hợp, nhưng phải bảo đảm engine không tiếp tục wrap/unwrap trước khi các task của nó hoàn tất.

Không tự tạo task thay cho engine và không bỏ qua `NEED_TASK`. Nếu không thực hiện delegated task, handshake có thể không tiến triển.

## 14. Quản lý ByteBuffer

`SSLEngine` yêu cầu ứng dụng quản lý buffer. Cần hiểu rõ hai chế độ:

- Write mode: buffer có vùng trống để ghi bytes mới.
- Read mode: buffer đã flip, có dữ liệu sẵn để đọc.

### 14.1. Network input

Sau khi transport đọc bytes vào `networkIn`, buffer ở write mode. Trước khi gọi `unwrap()`, phải `flip()`. Sau khi unwrap, gọi `compact()` để giữ lại bytes chưa xử lý và tạo chỗ cho lần đọc tiếp:

```java
networkIn.flip();
SSLEngineResult result =
        engine.unwrap(networkIn, applicationIn);
networkIn.compact();
```

Nếu nhận `BUFFER_UNDERFLOW`, record có thể chưa đầy đủ. Giữ bytes còn lại trong buffer, đọc thêm từ transport rồi thử lại.

### 14.2. Network output

Trước khi wrap, destination buffer phải có chỗ trống. Sau khi wrap, flip buffer để transport đọc:

```java
networkOut.clear();
SSLEngineResult result =
        engine.wrap(applicationOut, networkOut);
networkOut.flip();

while (networkOut.hasRemaining()) {
    channel.write(networkOut);
}
```

Với non-blocking channel, `write()` có thể ghi một phần hoặc trả về 0. Không được clear buffer và ghi dữ liệu mới khi TLS bytes cũ vẫn còn chưa gửi; phải giữ phần còn lại để tiếp tục ở lần writable tiếp theo.

### 14.3. Buffer overflow

`BUFFER_OVERFLOW` có nghĩa destination buffer không đủ chỗ cho output của thao tác. Có thể cấp buffer lớn hơn dựa trên kích thước gợi ý của session:

```java
int packetSize = engine.getSession().getPacketBufferSize();
int applicationSize =
        engine.getSession().getApplicationBufferSize();
```

Đây là kích thước gợi ý ban đầu, không phải cam kết rằng mọi lần wrap/unwrap sẽ luôn vừa. Khi tăng buffer, giữ lại dữ liệu chưa gửi/chưa xử lý.

## 15. Ví dụ cấu hình engine client và server

Ví dụ dưới đây thể hiện thứ tự cấu hình. Việc nạp key store và trust store được thực hiện ở bước khởi tạo context trước đó:

```java
// Client
SSLEngine clientEngine =
        clientContext.createSSLEngine("api.example.net", 443);
clientEngine.setUseClientMode(true);

SSLParameters clientParameters =
        clientEngine.getSSLParameters();
clientParameters.setEndpointIdentificationAlgorithm("HTTPS");
clientEngine.setSSLParameters(clientParameters);

clientEngine.beginHandshake();

// Server
SSLEngine serverEngine = serverContext.createSSLEngine();
serverEngine.setUseClientMode(false);

// Bật nếu hệ thống yêu cầu mutual TLS.
serverEngine.setNeedClientAuth(true);

serverEngine.beginHandshake();
```

Trong ví dụ server, `setNeedClientAuth(true)` chỉ phù hợp nếu server context đã được cấu hình TrustManager và client có certificate/key manager phù hợp. Nếu không dùng mTLS, bỏ thiết lập này.

Client và server phải trao đổi TLS record qua một transport thực tế. Hai đoạn code trên không tự tạo socket, không gửi ClientHello và không làm handshake hoàn tất.

## 16. Đóng kết nối TLS đúng cách

TLS có thông điệp đóng phiên `close_notify`. Khi ứng dụng muốn kết thúc gửi dữ liệu:

```java
engine.closeOutbound();
```

Sau đó tiếp tục gọi `wrap()` với buffer ứng dụng rỗng để tạo TLS close_notify, gửi hết bytes còn lại ra transport. Khi nhận dữ liệu đóng từ peer, `unwrap()` có thể trả trạng thái `CLOSED`.

Nếu transport đóng đột ngột mà không nhận được close_notify, dữ liệu cuối luồng có thể bị cắt cụt. Không coi việc socket EOF là một phiên TLS kết thúc sạch sẽ trong mọi trường hợp. Cần phân biệt đóng có xác nhận TLS với kết nối bị ngắt bất thường.

## 17. Thread-safety và quyền sở hữu engine

`SSLEngine` không được thiết kế để nhiều thread đồng thời gọi wrap, unwrap hoặc thay đổi trạng thái handshake trên cùng một instance. Cách tổ chức phổ biến:

- Mỗi kết nối có một `SSLEngine` riêng.
- Một event-loop hoặc một owner thread tuần tự hóa các thao tác trên engine.
- Nếu delegated task chạy ở executor, đồng bộ điểm hoàn tất trước khi engine tiếp tục xử lý.
- Không chia sẻ network buffer đang được wrap/unwrap giữa các kết nối.
- `SSLContext` có thể được dùng làm cấu hình chung để tạo engine; engine vẫn phải được cô lập theo kết nối.

Không tạo engine dùng chung như một singleton cho toàn bộ server. Trạng thái handshake, session và buffer là trạng thái riêng của từng kết nối.

## 18. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng server context cho client hoặc ngược lại mà thiếu manager phù hợp | Context không có trust/key material cần thiết | Khởi tạo manager theo vai trò và chính sách xác thực |
| Quên `setUseClientMode()` | Engine chạy sai vai trò mặc định hoặc theo cấu hình không mong muốn | Chọn mode rõ ràng trước handshake |
| Đổi mode sau khi handshake đã bắt đầu | Engine đã chuyển trạng thái giao thức | Tạo engine mới và cấu hình trước `beginHandshake()` |
| Nghĩ `createSSLEngine(host, port)` tự xác minh hostname | Peer metadata không thay thế endpoint identification | Cấu hình xác minh hostname theo giao thức |
| Dùng TrustManager chấp nhận mọi chứng thư | Bỏ qua xác thực peer | Dùng trust store và certificate validation đúng |
| Bật mTLS nhưng client không có key manager | Client không thể cung cấp chứng thư | Cấp client certificate và cấu hình KeyManagerFactory |
| Nghĩ SSLEngine tự đọc/ghi socket | Engine chỉ xử lý TLS records và buffer | Tự tích hợp với SocketChannel hoặc transport |
| Bỏ qua `NEED_TASK` | Handshake không hoàn thành | Chạy delegated task rồi tiếp tục |
| Nhầm `BUFFER_UNDERFLOW` với lỗi chứng thư | Network record có thể chưa được đọc đủ | Giữ bytes và đọc thêm |
| Gọi `clear()` khi output chưa gửi hết | Làm mất TLS bytes còn tồn đọng | Giữ phần chưa ghi và tiếp tục khi transport writable |
| Dùng một engine cho nhiều kết nối | Trộn trạng thái handshake/session | Tạo một engine cho mỗi kết nối |
| Bật protocol/cipher cũ để tương thích vô thời hạn | Làm giảm mức bảo vệ | Ưu tiên TLS 1.3/1.2 và có kế hoạch loại bỏ tương thích cũ |
| Coi EOF transport là close_notify | Có thể bỏ qua truncation | Kiểm tra trạng thái đóng TLS và xử lý ngắt bất thường |

## 19. Bài tập tự kiểm tra

1. Giải thích vai trò của SSLContext và SSLEngine.
2. Nêu sự khác nhau giữa KeyManager và TrustManager.
3. Vì sao server TLS thường cần key store còn client cần trust store?
4. Viết đoạn tạo SSLContext với TrustManagerFactory dùng trust store mặc định.
5. Tạo SSLEngine client với host và port, sau đó chọn client mode.
6. Tạo SSLEngine server và giải thích vì sao cần key manager.
7. Mutual TLS yêu cầu cấu hình gì ở server và client?
8. Vì sao xác minh certificate chain chưa đủ để xác minh hostname?
9. Giải thích sự khác nhau giữa wrap() và unwrap().
10. Nêu các HandshakeStatus và hành động tương ứng.
11. Phân biệt SSLEngineResult.Status với HandshakeStatus.
12. Vì sao phải chạy delegated task khi engine trả NEED_TASK?
13. Giải thích cách dùng flip() và compact() cho network input buffer.
14. Điều gì xảy ra nếu non-blocking write chỉ gửi được một phần TLS record?
15. Vì sao không nên chia sẻ một SSLEngine giữa nhiều thread hoặc nhiều kết nối?
16. Vì sao không nên triển khai mới trên Java 5 runtime dù SSLEngine được giới thiệu từ Java 5?

## 20. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `SSLContext` để quản lý cấu hình TLS và tạo engine; dùng một `SSLEngine` cho mỗi kết nối.
- Cấu hình KeyManager/TrustManager từ key store và trust store được quản trị; không dùng trust-all.
- Chọn client/server mode trước khi bắt đầu handshake.
- Với client, xác minh cả certificate chain và hostname theo giao thức.
- Bật mTLS chỉ khi có quy trình quản trị chứng thư hai phía.
- Dùng JDK/provider còn được hỗ trợ, ưu tiên TLS 1.3/1.2 và mặc định bảo mật hiện hành.
- Xử lý đầy đủ NEED_WRAP, NEED_UNWRAP, NEED_TASK và các trạng thái kết quả buffer.
- Xử lý NEED_UNWRAP_AGAIN trên JDK 9+ bằng cách tiếp tục unwrap theo trạng thái engine, không chờ dữ liệu mạng mới.
- Tự quản lý network transport, partial I/O, buffer mode và backpressure.
- Tuần tự hóa thao tác trên mỗi engine; không chia sẻ engine giữa các kết nối.
- Đóng TLS có trật tự và phân biệt close_notify với transport bị ngắt bất thường.
- Xem Java 5 là mốc API ra đời; triển khai thực tế hiện nay phải dùng JDK hiện đại có hỗ trợ TLS an toàn.

## Tài liệu tham khảo

- [Java SE 25 API – SSLContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html) — khởi tạo context và tạo engine.
- [Java SE 25 API – SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html) — client/server mode, handshake, wrap, unwrap và đóng engine.
- [Java SE 25 API – SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html) — trạng thái thao tác và trạng thái handshake.
- [Java SE 25 API – SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html) — endpoint identification và tham số TLS.
- [Java SE 25 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html) — kiến trúc JSSE, TLS và quản lý chứng thư.
- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html) — handshake, record protocol và đóng phiên TLS.
