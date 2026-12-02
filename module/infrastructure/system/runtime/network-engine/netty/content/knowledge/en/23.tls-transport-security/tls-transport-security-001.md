# SslContext, SslHandler và vị trí trong Pipeline

## 1. Vì sao cần TLS trong ứng dụng Netty?

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ứng dụng được xây dựng trên các thành phần bất đồng bộ như `EventLoop`, `Channel`, `ChannelPipeline`, các bộ mã hóa/giải mã (codec), `ByteBuf` và cơ chế quản lý tài nguyên theo reference counting. Khi kết nối client/server trao đổi thông tin nhạy cảm qua TCP, bản thân TCP **không mã hóa và không xác thực danh tính** của đầu bên kia. TLS bổ sung ba thuộc tính quan trọng:

- **Bảo mật nội dung (confidentiality):** dữ liệu ứng dụng được mã hóa trong quá trình truyền.
- **Toàn vẹn dữ liệu (integrity):** TLS giúp phát hiện dữ liệu trên đường truyền bị sửa đổi trái phép.
- **Xác thực peer (authentication):** client thường xác thực server thông qua chứng chỉ và tên máy; server có thể xác thực client bằng chứng chỉ nếu triển khai **mutual TLS (mTLS)**.

Netty cung cấp `SslContext` và `SslHandler` trong gói `io.netty.handler.ssl` để tích hợp TLS vào pipeline TCP bất đồng bộ. Hai lớp này phục vụ các giao thức tầng ứng dụng như HTTPS, WSS (WebSocket Secure), HTTP/2 và giao thức TCP tự thiết kế.

> **Mục tiêu bài học:** hiểu nhiệm vụ của `SslContext`, `SslHandler`, vị trí chính xác của TLS trong `ChannelPipeline`, cách cấu hình cả server và client, cách chờ TLS handshake, nhận biết lỗi chứng chỉ và kiểm thử luồng dữ liệu đã mã hóa. Các ví dụ dùng API **Netty 4.1** và Java với `SslProvider.JDK` để có cách xử lý TLS rõ ràng, dễ đối chiếu với JSSE.

## 2. TLS nằm ở đâu trong các tầng giao thức?

Với một kết nối WSS qua TCP, các tầng được xếp theo thứ tự:

```text
Thông điệp nghiệp vụ (chat, sự kiện, dữ liệu JSON, ...)
       ↕
WebSocket frame (Text, Binary, Ping, Pong, Close)
       ↕
HTTP/1.1 upgrade (chỉ trong giai đoạn mở WebSocket)
       ↕
TLS record (mã hóa, giải mã, xác thực)
       ↕
TCP socket
```

TLS bảo vệ **các byte của giao thức tầng trên**. Do đó, `SslHandler` phải được áp dụng trước khi byte mã hóa được đưa vào bộ giải mã HTTP/WebSocket hay decoder ứng dụng.

Có hai giai đoạn cần phân biệt:

1. **TCP connected:** `Channel` đã được kết nối tới máy bên kia. Ở thời điểm này, TLS handshake **có thể chưa hoàn tất**.
2. **TLS authenticated/established:** hai bên đã thương lượng bộ tham số bảo mật và, theo cấu hình trust, xác thực chứng chỉ. Khi `SslHandler.handshakeFuture()` hoàn tất thành công, các byte ứng dụng được trao đổi qua kết nối TLS.

Đối với `wss://`, chỉ sau khi TLS handshake thành công mới thực hiện HTTP Upgrade để thành lập WebSocket. TLS handshake không phải HTTP Upgrade, và HTTP Upgrade không xác minh chứng chỉ thay cho TLS.

## 3. Ba thành phần quan trọng: SslContext, SSLEngine và SslHandler

| Thành phần | Vai trò | Phạm vi vòng đời |
|---|---|---|
| `SslContext` | Chứa chính sách TLS: chứng chỉ/khóa, trust manager, protocol, cipher, provider, ALPN và yêu cầu client certificate | Tạo ở mức server/client configuration; **tái sử dụng** cho nhiều kết nối |
| `SSLEngine` | Máy trạng thái TLS: xử lý handshake, mã hóa và giải mã TLS records | **Riêng cho từng kết nối** |
| `SslHandler` | Adapter Netty đưa `SSLEngine` vào luồng đọc/ghi bất đồng bộ; xử lý TLS handshake, unwrap/wrap `ByteBuf` và đóng TLS | **Riêng cho một `Channel`** |

Luồng tạo đối tượng thường là:

```text
SslContextBuilder
     │ build()
     ▼
  SslContext  ──────────┐  Cấu hình dùng chung
     │                  │
     ├── newHandler(alloc) ────► SslHandler A ──► Channel A
     │
     ├── newHandler(alloc) ────► SslHandler B ──► Channel B
     │
     └── newHandler(alloc) ────► SslHandler C ──► Channel C
```

`SslContext` được dùng chung theo cấu hình; **không dùng chung một `SslHandler` hay `SSLEngine` giữa nhiều Channel**. `SslHandler` chứa trạng thái phiên TLS, buffer và các tác vụ bất đồng bộ của từng kết nối. Tạo `SslHandler` mới khi khởi tạo mỗi `Channel` bằng `SslContext.newHandler(...)`.

### 3.1. SslContextBuilder là nơi khai báo chính sách TLS

`SslContextBuilder.forServer(...)` cấu hình server với chứng chỉ và private key. `SslContextBuilder.forClient()` cấu hình client với cơ chế kiểm tra chứng chỉ server. Các tùy chọn thường gặp:

- `keyManager(...)`: private key và certificate chain mà endpoint dùng để chứng minh danh tính.
- `trustManager(...)`: các CA/chứng chỉ mà endpoint tin cậy khi kiểm tra peer.
- `clientAuth(ClientAuth.REQUIRE)`: yêu cầu client đưa chứng chỉ hợp lệ, áp dụng cho server mTLS.
- `protocols(...)` và `ciphers(...)`: giới hạn phiên bản TLS và thuật toán theo chính sách bảo mật.
- `sslProvider(...)`: chọn TLS implementation, ví dụ `JDK` hoặc `OPENSSL` nếu môi trường hỗ trợ.
- `applicationProtocolConfig(...)`: thương lượng ALPN, thường dùng cho HTTP/2.

`SslContext` được dựng trước khi nhận nhiều kết nối. Các thao tác đọc file khóa, chứng chỉ và xây dựng context có thể tốn thời gian; không nên làm trong callback xử lý mỗi gói tin trên EventLoop.

### 3.2. SslHandler là gì?

`SslHandler` là handler của Netty xử lý cả hai chiều **inbound** và **outbound**:

- **Inbound:** nhận `ByteBuf` chứa **TLS ciphertext** từ socket, xử lý TLS record và cung cấp **plaintext** cho handler phía sau.
- **Outbound:** nhận **plaintext** từ codec/ứng dụng phía sau, đóng gói và mã hóa thành TLS records trước khi ghi tới socket.
- **Handshake:** điều khiển ClientHello/ServerHello, xác thực chứng chỉ, chuyển trạng thái sang kết nối bảo mật hoặc phát sự kiện thất bại.
- **Shutdown:** tham gia gửi/nhận TLS `close_notify` và đóng transport tùy theo hành vi đóng của pipeline.

TLS có thể tạo ra nhiều hoặc ít record hơn số lần `write()` ở phía ứng dụng. **Không được giả định một `ByteBuf` ghi tương ứng với một packet TCP hoặc một TLS record.**

## 4. Vị trí của SslHandler trong ChannelPipeline

### 4.1. Quy tắc cho TLS ngay từ lúc kết nối

Với một server HTTPS/WSS thông thường, đặt `SslHandler` **ở đầu pipeline xử lý byte TCP**:

```text
Inbound — byte đến từ socket:
SocketChannel
   │ TLS ciphertext
   ▼
SslHandler                 → giải mã TLS, xuất ByteBuf plaintext
   │
   ▼
HttpServerCodec            → giải mã HTTP request, mã hóa HTTP response
   │
   ▼
HttpObjectAggregator       → ghép HTTP message khi cần
   │
   ▼
WebSocketServerProtocolHandler → HTTP upgrade và WebSocket frame codec
   │
   ▼
ApplicationHandler         → xử lý Text/Binary/Ping/Pong theo trách nhiệm
```

Với outbound, đường đi từ handler ứng dụng tới socket theo **chiều ngược lại**:

```text
ApplicationHandler
   │ message / WebSocket frame
   ▼
Các encoder thích hợp trong pipeline
   │ plaintext ByteBuf
   ▼
SslHandler                 → mã hóa thành TLS ciphertext
   │
   ▼
SocketChannel              → gửi ciphertext qua TCP
```

Lưu ý: `ChannelPipeline` phân phối sự kiện inbound từ đầu đến cuối, còn tác vụ outbound thường đi từ vị trí gọi ngược về đầu pipeline. Vì vậy, `SslHandler` ở phía gần socket cần nhận **ciphertext** khi đọc và **plaintext đã được codec chuẩn bị** khi ghi. Việc gọi `ctx.writeAndFlush(...)` từ một handler nằm phía **trước** `SslHandler` có thể bỏ qua `SslHandler`; cần hiểu hướng lan truyền outbound khi viết handler tùy biến.

Một lỗi điển hình:

```java
pipeline.addLast("http", new HttpServerCodec());
pipeline.addLast("tls", sslContext.newHandler(channel.alloc()));
```

Ở cách đặt này, `HttpServerCodec` nhìn thấy TLS ciphertext ngay khi có byte đầu tiên. Kết quả có thể là `DecoderException`, lỗi nhận dạng ký tự HTTP hoặc yêu cầu bị từ chối trước khi TLS handshake hoàn tất.

Đúng cho kết nối TLS trực tiếp:

```java
pipeline.addLast("tls", sslContext.newHandler(channel.alloc()));
pipeline.addLast("http", new HttpServerCodec());
```

### 4.2. Một số ngoại lệ hợp lệ

Quy tắc "SslHandler đầu tiên" cần hiểu theo nghĩa: **đầu tiên trong các handler xử lý dữ liệu ứng dụng đã được mã hóa**. Có những tầng hỗ trợ cần đặt trước nó:

- **SNI server:** `SniHandler` có thể đứng trước để đọc ClientHello, chọn `SslContext` theo hostname và chèn/thay bằng `SslHandler` tương ứng.
- **Proxy Protocol:** nếu hạ tầng gửi header PROXY trước các TLS bytes, phải giải mã đúng header tin cậy trước khi xử lý TLS; cấu hình này cần thiết kế theo kiến trúc proxy và ranh giới tin cậy.
- **STARTTLS:** giao thức bắt đầu plaintext rồi thương lượng nâng cấp; `SslHandler` chỉ được thêm vào pipeline ở điểm chuyển trạng thái xác định. Không áp dụng lối này một cách tùy ý cho WSS/HTTPS trực tiếp.
- **TLS termination tại reverse proxy:** nếu proxy đã giải mã TLS và chuyển HTTP plaintext vào Netty, pipeline Netty không trực tiếp xử lý TLS cho hop đó. Bảo mật giữa proxy và backend vẫn phải được quyết định riêng.

## 5. Ví dụ server: HTTPS/WSS với Netty

### 5.1. Khởi tạo một SslContext cho server

Ví dụ dùng chứng chỉ PEM và khóa bí mật PEM do đơn vị vận hành cung cấp. Đường dẫn chỉ mang tính minh họa; cần quản lý private key bằng secret manager hoặc quyền truy cập file chặt chẽ.

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

public final class TlsConfiguration {
    public static SslContext createServerContext() throws Exception {
        File certChain = new File("/secure/tls/server-chain.pem");
        File privateKey = new File("/secure/tls/server-key.pem");

        return SslContextBuilder
                .forServer(certChain, privateKey)
                .sslProvider(SslProvider.JDK)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();
    }

    private TlsConfiguration() {}
}
```

**Giải thích:**

- `server-chain.pem` thường chứa leaf certificate cùng các intermediate certificate cần gửi cho peer, theo thứ tự phù hợp; root CA thường không cần gửi.
- `server-key.pem` phải tương ứng với public key trong chứng chỉ; không được đưa khóa riêng vào repository.
- `SslProvider.JDK` dùng JSSE của JVM. `SslProvider.OPENSSL` có thể có đặc tính hiệu năng và hỗ trợ ALPN khác, cần kiểm tra khả năng sẵn có và chính sách vận hành.
- `protocols("TLSv1.3", "TLSv1.2")` yêu cầu runtime hỗ trợ các phiên bản đã chọn. TLS 1.3 nên ưu tiên nếu tương thích; TLS 1.2 có thể giữ để hỗ trợ client cũ còn được phép. Không dùng SSLv3/TLS 1.0/1.1.

Nếu chưa có chứng chỉ thật cho môi trường phát triển, có thể dùng chứng chỉ do CA nội bộ/test cấp và cấu hình client tin CA tương ứng. **Không bật cơ chế bỏ qua kiểm tra chứng chỉ** chỉ để ví dụ chạy được.

### 5.2. Khởi tạo pipeline của từng Channel

Ví dụ sau giả định server đã bind TCP port thích hợp (chẳng hạn 8443). Cấu hình HTTP và WebSocket nằm sau TLS:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

final class SecureWsInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext serverTlsContext;

    SecureWsInitializer(SslContext serverTlsContext) {
        this.serverTlsContext = serverTlsContext;
    }

    @Override
    protected void initChannel(SocketChannel channel) {
        // Phải tạo SslHandler mới cho mỗi Channel.
        SslHandler ssl = serverTlsContext.newHandler(channel.alloc());
        ssl.setHandshakeTimeoutMillis(10_000);

        ChannelPipeline p = channel.pipeline();
        p.addLast("tls", ssl);
        p.addLast("tlsEvents", new TlsEventHandler());
        p.addLast("httpCodec", new HttpServerCodec());
        p.addLast("httpAggregator", new HttpObjectAggregator(65_536));
        p.addLast("wsProtocol", new WebSocketServerProtocolHandler("/ws"));
        p.addLast("app", new EchoTextHandler());
    }

    private static final class TlsEventHandler
            extends io.netty.channel.ChannelInboundHandlerAdapter {
        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof SslHandshakeCompletionEvent) {
                SslHandshakeCompletionEvent event =
                        (SslHandshakeCompletionEvent) evt;
                if (!event.isSuccess()) {
                    // Ghi log nguyên nhân ở tầng vận hành rồi đóng Channel.
                    ctx.close();
                    return;
                }
                // TLS đã thành lập; tiếp theo mới tiến hành HTTP/WS.
            }
            ctx.fireUserEventTriggered(evt);
        }
    }

    private static final class EchoTextHandler
            extends SimpleChannelInboundHandler<TextWebSocketFrame> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    TextWebSocketFrame frame) {
            ctx.writeAndFlush(new TextWebSocketFrame("Echo: " + frame.text()));
        }
    }
}
```

Cách lắp đặt này đáp ứng các yêu cầu:

1. `SslHandler` nhận TLS records ngay từ phía socket.
2. `HttpServerCodec` chỉ nhìn thấy HTTP bytes **sau khi được giải mã TLS**.
3. `WebSocketServerProtocolHandler` nhận HTTP upgrade rồi chuyển sang luồng WebSocket frame.
4. `EchoTextHandler` xử lý frame theo mô hình bất đồng bộ; mỗi `Channel` có các handler không được chia sẻ tùy tiện.
5. Timeout của TLS handshake giới hạn thời gian một kết nối chưa xác thực có thể giữ tài nguyên.

Đây là đoạn minh họa cho pipeline; thành phần `ServerBootstrap`, bind, quản lý luồng và shutdown không được viết ra để bài tập trung vào TLS.

## 6. TLS handshake: theo dõi bằng sự kiện và Future

`SslHandler` cho phép theo dõi kết quả handshake bằng hai cách chủ yếu:

**Cách 1 — `SslHandshakeCompletionEvent`**

Sự kiện được truyền qua `userEventTriggered(...)` tới handler phía sau `SslHandler`. Ví dụ `TlsEventHandler` ở mục trước xử lý thất bại, đồng thời để sự kiện thành công tiếp tục đi qua pipeline.

**Cách 2 — `SslHandler.handshakeFuture()`**

```java
SslHandler ssl = sslContext.newHandler(channel.alloc());
channel.pipeline().addFirst("tls", ssl);

ssl.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // Chỉ bắt đầu logic đòi hỏi TLS đã xác thực tại đây.
    } else {
        // Quan sát future.cause() qua logging có kiểm soát.
        channel.close();
    }
});
```

Nên dùng **một nơi thống nhất** để gắn trạng thái bảo mật vào phiên và tránh để nhiều listener cùng ghi log/đóng tài nguyên trùng nhau.

### 6.1. Channel đã active chưa có nghĩa TLS đã sẵn sàng

Một sai lầm phổ biến là xem `channelActive()` như tín hiệu TLS đã hoàn tất. `channelActive()` chỉ nói rằng kết nối transport có thể hoạt động. TLS có thể vẫn đang thực hiện:

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant S as Netty Server
    C->>S: TCP connect
    Note over C,S: Channel active
    C->>S: ClientHello
    S-->>C: ServerHello, Certificate, ...
    C->>S: Handshake messages
    Note over C,S: TLS handshake complete
    S-->>S: SslHandshakeCompletionEvent(SUCCESS)
    C->>S: HTTP GET /ws (Upgrade)
    S-->>C: HTTP 101 Switching Protocols
    C->>S: WebSocket frame (trong TLS records)
```

TLS 1.3 và TLS 1.2 có tập bản tin handshake khác nhau; sơ đồ trên cố ý khái quát. Với client có cơ chế gửi dữ liệu sớm (0-RTT), cần đánh giá riêng tính chống phát lại; không mặc nhiên xem 0-RTT là an toàn cho các thao tác thay đổi trạng thái.

### 6.2. Không chặn EventLoop để đợi Future

**Không làm:**

```java
// SAI nếu đang ở handler chạy trên EventLoop:
ssl.handshakeFuture().sync();
```

`sync()`, `await()` hoặc `Thread.sleep()` trong callback EventLoop có thể gây deadlock hoặc chặn toàn bộ kết nối dùng chung EventLoop. Dùng `addListener(...)` hoặc sự kiện `SslHandshakeCompletionEvent`. Netty tự tổ chức I/O và nhiều bước handshake theo cơ chế non-blocking; thao tác CPU/IO nặng ngoài luồng nên chạy trên executor phù hợp.

### 6.3. Giới hạn thời gian và lỗi handshake

`SslHandler.setHandshakeTimeoutMillis(...)` giới hạn thời gian chờ quá trình bắt tay. Timeout này **khác** timeout kết nối TCP, HTTP idle timeout và timeout xác thực tài khoản ứng dụng. Một kết nối có thể bắt tay TLS thành công nhưng sau đó không gửi HTTP/WebSocket request; cần chính sách idle riêng.

Lỗi thường gặp gồm `SSLHandshakeException`, thiếu CA tin cậy, chứng chỉ hết hạn, tên host không khớp, thiếu giao thức/cipher suite chung hoặc client certificate không hợp lệ. Nên log dạng lỗi có cấu trúc kèm thời điểm, endpoint và mã nguyên nhân tổng quát, tránh ghi private key, access token, toàn bộ payload giải mã hoặc stack trace vào thông điệp trả trực tiếp cho client.

## 7. Ví dụ client: xác minh server certificate và hostname

Mã hóa không có giá trị bảo vệ khỏi máy chủ giả mạo nếu client bỏ qua xác thực chứng chỉ. Một client Netty nên kiểm tra **chuỗi chứng chỉ**, **độ tin cậy CA** và **hostname**.

### 7.1. Cấu hình client với JDK TLS

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLParameters;

SslContext clientTlsContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .build(); // Dùng trust configuration mặc định của JDK.

String serverHost = "api.example.com";
int serverPort = 443;

// Sau khi Channel được tạo, trước khi gửi HTTP request:
SslHandler ssl = clientTlsContext.newHandler(
        channel.alloc(), serverHost, serverPort);

// Kích hoạt kiểm tra tên host theo quy tắc HTTPS.
SSLParameters sslParameters = ssl.engine().getSSLParameters();
sslParameters.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(sslParameters);

ssl.setHandshakeTimeoutMillis(10_000);

ChannelPipeline pipeline = channel.pipeline();
pipeline.addFirst("tls", ssl);
pipeline.addAfter("tls", "httpCodec", new HttpClientCodec());
pipeline.addAfter("httpCodec", "httpAggregator",
                  new HttpObjectAggregator(65_536));
// Tiếp theo là handler HTTP/WebSocket client và handler ứng dụng.
```

*Đoạn mã giả định biến `channel` đã được tạo và pipeline chưa chứa các handler cùng tên.* Cần cấu hình các handler WebSocket client để gửi HTTP Upgrade sau khi TLS sẵn sàng.

**Hai yếu tố khác nhau:**

- `newHandler(alloc, host, port)` gắn thông tin peer host/port cho engine; tùy implementation, thông tin này được dùng để tạo SNI.
- `setEndpointIdentificationAlgorithm("HTTPS")` yêu cầu JSSE **kiểm tra hostname** với Subject Alternative Name của chứng chỉ khi xác thực peer. Chỉ cung cấp hostname cho `newHandler(...)` không nên được coi là đã bảo đảm kiểm tra hostname trong mọi cấu hình/phiên bản Netty.

Nếu client kết nối tới IP nhưng chứng chỉ chỉ chứa DNS name, hostname verification sẽ thất bại. Hãy kết nối và xác thực bằng hostname đúng với chứng chỉ; không vô hiệu hóa bước kiểm tra.

### 7.2. Trust store tùy chỉnh

Trong mạng doanh nghiệp, server có thể dùng chứng chỉ do CA nội bộ cấp. Client có thể cấu hình trust anchor riêng:

```java
SslContext clientTlsContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .trustManager(new File("/secure/tls/internal-ca.pem"))
        .build();
```

Cách này cấu hình trust chain theo CA được chỉ định; **không tự động có nghĩa là gộp** toàn bộ CA hệ thống với CA riêng. Cần quyết định rõ endpoint nào tin CA công khai, CA nội bộ hoặc cả hai.

**Tuyệt đối không dùng `InsecureTrustManagerFactory` hoặc trust manager bỏ qua mọi certificate cho production.** Các cấu hình như vậy khiến kết nối có thể bị giả mạo dù dữ liệu vẫn được mã hóa.

## 8. Mutual TLS: xác thực cả hai phía

Với mTLS, server yêu cầu client trình chứng chỉ trong TLS handshake. Đây là hình thức xác thực ở tầng transport, khác với xác thực người dùng bằng session cookie/JWT hoặc kiểm tra quyền nghiệp vụ.

### 8.1. Server yêu cầu chứng chỉ client

```java
import io.netty.handler.ssl.ClientAuth;

SslContext serverTlsContext = SslContextBuilder
        .forServer(
            new File("/secure/tls/server-chain.pem"),
            new File("/secure/tls/server-key.pem"))
        .sslProvider(SslProvider.JDK)
        .trustManager(new File("/secure/tls/client-ca.pem"))
        .clientAuth(ClientAuth.REQUIRE)
        .build();
```

`ClientAuth.REQUIRE` yêu cầu client xuất trình chứng chỉ được trust manager chấp nhận. Nếu chưa có chứng chỉ hợp lệ, handshake sẽ không thành công. `ClientAuth.OPTIONAL` chỉ yêu cầu khi client có thể cung cấp; không phù hợp nếu nghiệp vụ bắt buộc mọi kết nối phải có client certificate.

### 8.2. Client xuất trình certificate/key riêng

```java
SslContext clientTlsContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .trustManager(new File("/secure/tls/server-ca.pem"))
        .keyManager(
            new File("/secure/tls/client-chain.pem"),
            new File("/secure/tls/client-key.pem"))
        .build();
```

Sau khi mTLS thành công, server có thể lấy thông tin peer từ TLS session và ánh xạ danh tính chứng chỉ sang principal nội bộ. Tuy nhiên, **mTLS chỉ xác minh chứng chỉ**; cấp quyền vào kênh chat, quyền truy cập dữ liệu hoặc quyền gọi API vẫn cần chính sách authorization riêng. Khi đọc `getPeerPrincipal()` trong cấu hình không bắt buộc client certificate, hãy xử lý trường hợp peer không cung cấp danh tính.

## 9. TLS, SNI và ALPN

### 9.1. SNI khi phục vụ nhiều tên miền

Một cổng IP có thể phục vụ nhiều hostname, mỗi hostname dùng certificate khác nhau. TLS ClientHello có thể mang **SNI (Server Name Indication)** để server chọn đúng chứng chỉ trước khi bắt tay hoàn tất.

Trong Netty, `SniHandler` có thể đứng trước `SslHandler` và chọn `SslContext` theo hostname. Sau khi nhận đủ ClientHello, nó tạo/đưa `SslHandler` tương ứng vào pipeline. Đây là ngoại lệ có kiểm soát đối với quy tắc TLS handler đứng gần socket nhất.

Điểm bảo mật: SNI là thông tin client cung cấp, không phải bằng chứng danh tính đã được kiểm chứng. Ở client, việc verify hostname vẫn phải được thực hiện độc lập.

### 9.2. ALPN khi hỗ trợ HTTP/2 và HTTP/1.1

**ALPN (Application-Layer Protocol Negotiation)** cho phép client/server thương lượng giao thức ứng dụng ngay trong TLS handshake, ví dụ `h2` hoặc `http/1.1`. Khi hỗ trợ cả hai, server có thể dùng `ApplicationProtocolNegotiationHandler` để lắp pipeline phù hợp sau handshake.

```text
SocketChannel
   │
   ▼
SslHandler ── ALPN ─────┬── "h2"      → HTTP/2 codec / stream handlers
                       └── "http/1.1" → HttpServerCodec / HTTP handlers
```

Không nên luôn thêm `HttpServerCodec` nếu kết quả ALPN là HTTP/2: HTTP/2 dùng framing và handler khác HTTP/1.1. ALPN chỉ chọn tên giao thức; phần codec tương ứng vẫn phải được cấu hình chính xác.

## 10. ByteBuf, backpressure và hiệu năng TLS

Mã hóa/giải mã TLS thay đổi kích thước và số lượng các `ByteBuf` đang truyền, nhưng không thay đổi quy tắc sở hữu tài nguyên của Netty.

- **ByteBuf/reference counting:** handler ứng dụng vẫn phải `release()` đúng quyền sở hữu hoặc dùng `SimpleChannelInboundHandler` để auto-release frame inbound. Không cố giải mã hoặc giải phóng lại các TLS buffer do `SslHandler` sở hữu.
- **Tái sử dụng cấu hình:** dùng chung `SslContext` theo nhóm kết nối; tạo mới `SslHandler` cho từng `Channel`. Đọc private key và tạo context liên tục trong `channelRead()` sẽ gây phí tài nguyên đáng kể.
- **Không chặn EventLoop:** tránh đợi handshake đồng bộ, tải chứng chỉ từ mạng, truy vấn hệ thống ngoài hoặc ghi audit đồng bộ trong callback TLS.
- **Backpressure:** ciphertext có thể phải chờ socket ghi; theo dõi `Channel.isWritable()`, `channelWritabilityChanged()` và số lượng message pending. `writeAndFlush()` không bảo đảm peer đã nhận byte.
- **Batching:** nhiều `write()` rồi `flush()` phù hợp hơn với một số workload, nhưng cần giới hạn buffer để không tích tụ quá mức. Chỉ flush các message sau khi bảo đảm thứ tự giao thức.
- **Key/certificate rotation:** khi thay chứng chỉ, xây dựng context mới và đưa vào initializer cho **kết nối mới**; không giả định mọi kết nối TLS đang tồn tại tự thay khóa/chứng chỉ chỉ vì đổi file trên ổ đĩa.

Nếu dùng `SslProvider.OPENSSL`, cần kiểm tra thư viện native và hành vi hỗ trợ cipher, protocol, ALPN, memory management. Không chuyển provider chỉ vì giả định mọi môi trường đều nhanh hơn hoặc tương thích hoàn toàn.

## 11. Đóng kết nối đúng thứ tự

Đối với WSS, đóng một phiên bình thường có ba lớp khác nhau:

```text
Ứng dụng ngừng phát message mới
      ↓
WebSocket Close frame ↔ Close frame
      ↓
TLS close_notify (cố gắng kết thúc TLS có kiểm soát)
      ↓
TCP FIN / đóng socket
```

- **WebSocket Close frame** báo đóng phiên WebSocket và mã lý do ở tầng ứng dụng.
- **TLS close_notify** là TLS alert báo kết thúc luồng TLS đúng cách, không chứa close code WebSocket.
- **TCP FIN/RST** kết thúc transport hoặc cắt kết nối; nếu mất TCP trước khi nhận các tín hiệu đóng, không được kết luận WebSocket closing handshake đã thành công.

`SslHandler` tham gia xử lý TLS shutdown khi pipeline đóng. Với server yêu cầu graceful shutdown, cần đợi các thông điệp ứng dụng quan trọng được xử lý, thực hiện closing handshake của giao thức bên trên (ví dụ WebSocket Close), rồi đóng `Channel` với thời hạn dự phòng. Một lệnh `channel.close()` đột ngột trước khi hoàn tất tầng ứng dụng có thể làm peer thấy đóng bất thường.

Netty có các cấu hình timeout liên quan TLS shutdown như `setCloseNotifyFlushTimeoutMillis(...)` và `setCloseNotifyReadTimeoutMillis(...)`; cần phân biệt chúng với `setHandshakeTimeoutMillis(...)`. Giá trị phù hợp tùy SLA, chất lượng mạng và yêu cầu hoàn tất close. Không thiết kế chờ vô hạn chỉ để kỳ vọng peer trả lời.

## 12. Lỗi cấu hình thường gặp và cách phân tích

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
|---|---|---|
| Server báo `NotSslRecordException` | Client gửi HTTP plaintext vào cổng TLS, hoặc plaintext handler nằm sai vị trí | Kiểm tra scheme `https/wss`, port và thứ tự pipeline |
| `SSLHandshakeException` liên quan `PKIX path building failed` | Client không tin CA hoặc thiếu intermediate certificate | Kiểm tra certificate chain và trust store |
| Hostname verification thất bại | DNS/hostname không khớp SAN của chứng chỉ | Đối chiếu URL, SNI, SAN và chính sách hostname |
| Handshake bị timeout | Peer không phản hồi, mạng lỗi, quá tải hoặc handshake không thể tiến triển | Kiểm tra `setHandshakeTimeoutMillis`, EventLoop và metrics |
| Không có protocol/cipher chung | Server/client không tương thích TLS version hoặc cipher suite | Đối chiếu policy và khả năng của JVM/provider |
| mTLS thất bại | Client không gửi certificate/key, hoặc CA server không tin | Kiểm tra `clientAuth`, client keyManager, server trustManager |
| HTTP parser nhận byte lạ | `SslHandler` ở sau HTTP decoder | Chuyển TLS handler lên trước codec plaintext |
| Request chạy khi TLS chưa xong | Nghiệp vụ dựa vào `channelActive()` | Dùng handshake event/future làm mốc sẵn sàng |
| Memory tăng mạnh khi TLS chậm | Write queue tích tụ, nhiều kết nối bắt tay đồng thời | Giới hạn kết nối, quản lý writability và handshake timeout |
| `wss` thất bại sau TLS OK | HTTP Upgrade/WebSocket route sai | Chẩn đoán lần lượt TLS rồi HTTP upgrade |

Một cách chẩn đoán hiệu quả là tách ba thời điểm: **TCP connected → TLS handshake complete → application handshake complete**. Khi kết nối WSS không hoạt động, xác định nó thất bại ở giai đoạn nào trước khi sửa pipeline hoặc certificate.

## 13. Kiểm thử đúng phần TLS và pipeline

### 13.1. Kiểm tra cấu trúc pipeline

Với `EmbeddedChannel` hoặc khi tạo pipeline trong test, xác minh TLS đứng trước các handler decode plaintext. Ví dụ kiểm tra ý tưởng:

```java
ChannelPipeline p = channel.pipeline();

int tlsIndex = p.names().indexOf("tls");
int httpIndex = p.names().indexOf("httpCodec");

assert tlsIndex >= 0;
assert httpIndex > tlsIndex;
assert p.get("tls") instanceof SslHandler;
```

Kiểm tra này chỉ xác minh cấu trúc. **Một pipeline có thứ tự đúng chưa bảo đảm chứng chỉ hợp lệ hoặc TLS handshake sẽ thành công.**

### 13.2. Kiểm thử bắt tay đầu cuối

Chạy client/server thật trên loopback, hoặc nối hai `EmbeddedChannel` với nhau bằng cách trao đổi byte ciphertext outbound/inbound theo cả hai chiều. Một `EmbeddedChannel` đơn lẻ không tự tạo peer TLS để hoàn tất handshake.

Bộ tình huống tối thiểu:

1. **Happy path:** client tin CA server, hostname khớp SAN; TLS handshake thành công rồi mới bắt đầu HTTP/WSS.
2. **CA không tin cậy:** client từ chối kết nối, không xử lý dữ liệu ứng dụng.
3. **Hostname sai:** client từ chối dù CA hợp lệ.
4. **Chứng chỉ hết hạn/chưa có hiệu lực:** handshake thất bại theo chính sách xác thực.
5. **mTLS thiếu client certificate:** server `ClientAuth.REQUIRE` từ chối.
6. **Sai thứ tự pipeline:** cấu hình HTTP parser trước `SslHandler` phải được test cấu hình phát hiện.
7. **Timeout:** peer kết nối TCP nhưng không gửi TLS ClientHello; Channel được giải phóng sau giới hạn.
8. **Close bình thường và bất thường:** phân biệt WebSocket Close, TLS shutdown và TCP disconnect.
9. **Traffic lớn/backpressure:** ghi liên tục trong khi consumer chậm, xác minh bộ nhớ và writability không tăng vô hạn.
10. **Thay certificate:** kết nối mới dùng context đã cập nhật; các kết nối đang mở được xử lý theo chính sách rollover.

Với `EmbeddedChannel`, giải phóng những đối tượng outbound được đọc ra nếu chúng là `ReferenceCounted`; chạy pending tasks/scheduled tasks khi cần. Với test TLS thực tế, quan sát cả sự kiện handshake và byte trên wire; payload ứng dụng không được xuất hiện dưới dạng plaintext trong ciphertext thu được.

### 13.3. Metrics cần thu thập

Một dashboard TLS tối thiểu nên ghi số handshake **thành công/thất bại**, nguyên nhân lỗi đã chuẩn hóa (trust, hostname, protocol, timeout), thời gian handshake, số kết nối đang bắt tay, số kết nối đạt trạng thái application-ready, số lần đóng bất thường và write queue. Tránh đưa certificate private key hoặc nội dung `ByteBuf` plaintext vào log.

## 14. Bài tập vận dụng

**Bối cảnh:** hệ thống notification chạy Netty trên `wss://notify.example.com/ws`. Server phục vụ hàng nghìn kết nối đồng thời, dùng chứng chỉ TLS do CA doanh nghiệp cấp, có nhu cầu bật mTLS cho một nhóm client quản trị và phải phục vụ TLS 1.3/TLS 1.2 theo chính sách.

Yêu cầu thiết kế:

1. Chỉ ra những đối tượng nào dùng chung giữa các kết nối, những đối tượng nào phải tạo mới cho từng `Channel`; giải thích cách đưa chúng vào `ChannelInitializer`.
2. Vẽ pipeline cho WSS server và giải thích vì sao `SslHandler` phải đứng trước `HttpServerCodec` và `WebSocketServerProtocolHandler`.
3. Thiết kế client kiểm tra CA và hostname, không dùng trust manager cho phép mọi chứng chỉ.
4. Chọn cách xử lý `SslHandshakeCompletionEvent` hoặc `handshakeFuture()` và timeout mà không chặn EventLoop.
5. Đề xuất phương án chọn certificate theo SNI nếu cùng cổng phục vụ thêm `admin.example.com`.
6. Nêu cách giải phóng `ByteBuf`, thực hiện graceful close và đo số kết nối bị ngắt trước handshake.
7. Đề xuất bộ kiểm thử chứng minh client không gửi HTTP Upgrade trước TLS handshake, không chấp nhận server certificate sai tên, và đường đi outbound luôn qua TLS.

**Tiêu chí đạt:** mô hình hóa đúng tuyến inbound/outbound, sử dụng `SslContext` tái sử dụng và `SslHandler` theo từng Channel, chờ TLS handshake không blocking, verify hostname và trust chain, phân biệt TLS với HTTP/WebSocket, có timeout để không giữ tài nguyên vô hạn.

## 15. Tổng kết

- `SslContext` chứa **chính sách và vật liệu mật mã** có thể dùng chung; `SslHandler` gắn với **mỗi Channel** và xử lý `SSLEngine` bất đồng bộ.
- Trong TLS trực tiếp, `SslHandler` ở **đầu pipeline xử lý bytes**: inbound giải mã trước codec; outbound mã hóa sau codec.
- `channelActive()` không có nghĩa TLS đã thành công; dùng `SslHandshakeCompletionEvent` hoặc `handshakeFuture()`.
- Client phải xác minh **CA và hostname**. Server chỉ có thể xác thực client certificate khi được cấu hình mTLS.
- Quản lý timeout, backpressure, `ByteBuf` và EventLoop để kết nối bảo mật vẫn vận hành ổn định dưới tải.
- WSS/HTTPS chạy *bên trên* TLS: handshake TLS, handshake giao thức ứng dụng và đóng transport là các giai đoạn độc lập có thứ tự.

### Tài liệu tham khảo

- [Netty 4.1 API — SslContext](https://netty.io/4.1/api/io/netty/handler/ssl/SslContext.html)
- [Netty 4.1 API — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html)
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html)
- [Netty 4.1 API — SslHandshakeCompletionEvent](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandshakeCompletionEvent.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 6066 — TLS Extensions (SNI)](https://www.rfc-editor.org/rfc/rfc6066.html)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301.html)
