# TLS client, TLS server và tiến trình handshake

> **Chương:** TLS và bảo mật đường truyền · **Module:** `RUNTIME_NETWORK_ENGINE_NETTY`. Bài học đặt TLS trong hệ thống client/server Netty bất đồng bộ, gắn với `Channel`, `EventLoop`, codec, `ByteBuf`/reference counting, backpressure và kiểm thử kết nối.


## 1. TLS bảo vệ kết nối Netty như thế nào?

Netty thường được dùng để xây dựng TCP client/server bất đồng bộ. TCP đảm bảo luồng byte được truyền có thứ tự nhưng **không tự mã hóa, xác thực danh tính đầu bên kia hoặc ngăn sửa đổi dữ liệu trên đường truyền**. Transport Layer Security (TLS) bổ sung các thuộc tính đó cho một kết nối TCP. Với Netty, thành phần trung tâm là `SslHandler`: handler này thực hiện TLS handshake, giải mã các TLS record nhận vào và mã hóa dữ liệu ghi ra, trong khi phần còn lại của pipeline có thể xử lý thông điệp ứng dụng như bình thường.

Một kết nối TLS hoạt động đúng cần đáp ứng ba yêu cầu riêng biệt:

1. **Xác thực đầu bên kia:** client xác minh chứng chỉ server và kiểm tra tên máy chủ; trong mutual TLS (mTLS), server còn xác minh chứng chỉ client.
2. **Thỏa thuận khóa phiên:** hai phía trao đổi thông tin để tạo khóa bí mật dùng cho kết nối mà không gửi trực tiếp khóa đó qua mạng.
3. **Bảo vệ dữ liệu ứng dụng:** sau handshake, TLS record sử dụng mật mã đối xứng có kiểm tra tính toàn vẹn (thường là AEAD) để chống đọc trộm và sửa đổi dữ liệu.

TLS **không** thay thế phân quyền người dùng, xác thực ở tầng ứng dụng, kiểm soát nội dung thông điệp hay bảo vệ dữ liệu sau khi đã được ứng dụng giải mã. Chứng chỉ server hợp lệ chứng minh peer đang dùng khóa riêng tương ứng với tên được xác minh, nhưng không có nghĩa mọi request của peer đều được phép thực hiện.

### Mục tiêu học tập

Sau bài này, người học có thể giải thích vai trò TLS client/TLS server, mô tả handshake TLS 1.3 theo đúng thứ tự thông điệp, cấu hình `SslContext` và `SslHandler` ở hai phía trong Netty, phân biệt trust store với key material, xác minh hostname, nhận biết lỗi handshake và thiết kế bước kiểm thử TLS có chứng cứ.

## 2. Vai trò TLS client và TLS server

Hai vai trò TLS được quyết định bởi **bên khởi tạo handshake và cách mỗi phía được cấu hình**, không nhất thiết trùng với vai trò gửi/nhận dữ liệu ở tầng ứng dụng. Trong mô hình TCP truyền thống, bên kết nối ra thường là TLS client và bên `bind` cổng thường là TLS server.

| Thành phần | TLS client | TLS server |
| --- | --- | --- |
| Bắt đầu trao đổi | Gửi `ClientHello` | Nhận `ClientHello`, trả `ServerHello` |
| Chứng chỉ thường phải trình bày | Không cần trong TLS một chiều | Chứng chỉ server cùng khóa riêng tương ứng |
| Đối tượng cần xác minh | Chuỗi chứng chỉ và tên của server | Chứng chỉ client nếu bật mTLS |
| Dữ liệu tin cậy | CA/trust store dùng để xác minh server | CA/trust store để xác minh client nếu bật mTLS |
| Netty API thường dùng | `SslContextBuilder.forClient()` | `SslContextBuilder.forServer(cert, key)` |
| Engine mode | `SSLEngine` ở client mode | `SSLEngine` ở server mode |

Phân biệt bốn khái niệm thường dễ nhầm:

- **Certificate (chứng chỉ):** chứa public key, danh tính (ví dụ DNS trong SAN), thời hạn và chữ ký của tổ chức phát hành.
- **Private key (khóa riêng):** bí mật chỉ chủ thể chứng chỉ được giữ; server cần khóa riêng để chứng minh quyền sở hữu chứng chỉ, không gửi khóa riêng trong handshake.
- **Trust store / trust manager:** các mốc tin cậy và quy tắc dùng để quyết định **có tin chứng chỉ do peer đưa ra hay không**. Trust store không đồng nghĩa với kho khóa riêng của chính mình.
- **Key material / key manager:** chứng chỉ và khóa riêng **của chính phía đó** được cung cấp khi phía ấy phải chứng minh danh tính.

Ở chế độ TLS một chiều phổ biến trên Internet, client kiểm tra server; server không nhận được danh tính client từ TLS. Ở mTLS, cả hai phía đều phải có chứng chỉ/khóa riêng phù hợp và một danh sách CA tin cậy để xác minh phía đối diện.

## 3. Handshake TLS 1.3: từ ClientHello tới khóa phiên

Ví dụ dưới đây giả định kết nối TCP đã được thiết lập và server dùng xác thực bằng chứng chỉ (trường hợp phổ biến). Nội dung trong dấu ngoặc nhọn được bảo vệ bởi khóa handshake sau bước `ServerHello`.

```mermaid
sequenceDiagram
    participant C as TLS client (Netty)
    participant S as TLS server (Netty)
    C->>S: ClientHello (versions, cipher suites, key_share, SNI, ALPN)
    S->>C: ServerHello (version, cipher suite, key_share)
    Note over C,S: Hai phía tính khóa handshake từ key agreement
    S->>C: {EncryptedExtensions}
    S->>C: {Certificate}
    S->>C: {CertificateVerify}
    S->>C: {Finished}
    Note over C: Kiểm tra chuỗi chứng chỉ, hostname, chữ ký và Finished
    C->>S: {Finished}
    Note over C,S: Hai phía có khóa bảo vệ dữ liệu ứng dụng
    C->>S: Application Data (TLS records)
    S->>C: Application Data (TLS records)
    Note over C,S: Khi đóng kết nối bình thường: close_notify
```

**Diễn giải từng pha:**

1. **`ClientHello`:** client đề xuất phiên bản TLS, danh sách cipher suite, tham số key agreement (`key_share`) và có thể gửi `server_name` (SNI) để chọn đúng virtual host, `application_layer_protocol_negotiation` (ALPN) để thương lượng giao thức như HTTP/2.
2. **`ServerHello`:** server chọn các tham số tương thích và gửi phần đóng góp key agreement của mình. Với trao đổi khóa tạm thời kiểu (EC)DHE, hai bên có thể suy ra secret chung; bản thân secret này không đi qua mạng.
3. **`EncryptedExtensions` và chứng chỉ:** server cung cấp phần mở rộng đã thương lượng, chuỗi chứng chỉ và `CertificateVerify` để chứng minh quyền kiểm soát private key. Server kết thúc lượt của mình bằng `Finished`, xác nhận tính toàn vẹn transcript handshake.
4. **Client xác minh:** client kiểm tra đường dẫn tin cậy tới CA, thời hạn và điều kiện sử dụng chứng chỉ, **tên DNS/IP đang kết nối** trong Subject Alternative Name (SAN), chữ ký và `Finished`. Kết nối phải thất bại nếu xác minh bắt buộc không đạt.
5. **Client gửi `Finished`:** chứng minh cả hai phía thống nhất transcript và các secret tương ứng. Sau đó trao đổi application data qua TLS record đã được bảo vệ; TLS 1.3 còn hỗ trợ cập nhật khóa trong phiên.

Sơ đồ trên là đường đi điển hình cho **full handshake TLS 1.3**. Handshake TLS 1.2 có các thông điệp và cách chuyển sang khóa phiên khác (ví dụ `ServerKeyExchange`, `ChangeCipherSpec` ở một số cipher suite), nên không áp dụng nguyên xi sơ đồ TLS 1.3 cho TLS 1.2. Phiên được nối lại (session resumption) cũng có đường đi rút gọn. TLS 1.3 có cơ chế 0-RTT trong một số cấu hình, nhưng dữ liệu 0-RTT có nguy cơ bị phát lại (replay); đừng giả định request 0-RTT phù hợp cho thao tác làm thay đổi trạng thái.

### Khi nào ứng dụng được gửi dữ liệu?

**TCP `connect()` thành công không đồng nghĩa TLS handshake thành công.** Trong Netty, `Channel` có thể `active` khi TLS còn đang thương lượng. Đối với dữ liệu cần gửi sau khi đã xác thực peer, gắn listener vào `SslHandler.handshakeFuture()` và chỉ kích hoạt luồng nghiệp vụ khi future thành công. `SslHandler` tự quản lý các thao tác mạng bất đồng bộ liên quan đến handshake; không chặn `EventLoop` bằng các lệnh đợi đồng bộ trong handler.

## 4. TLS nằm ở đâu trong Netty pipeline?

```text
TCP socket / NioSocketChannel
      | inbound: ciphertext
      v
SslHandler             <- TLS handshake, record framing, decrypt/encrypt
      | inbound: plaintext
      v
LineBasedFrameDecoder  <- tách thông điệp theo dấu xuống dòng (chỉ là ví dụ)
      v
StringDecoder          <- byte -> String
      v
BusinessHandler        <- xử lý dữ liệu ứng dụng

Outbound đi theo chiều ngược lại:
BusinessHandler -> StringEncoder -> SslHandler -> TCP socket
```

`SslHandler` thường được đặt **đầu pipeline** để các handler phía sau chỉ thấy plaintext đã qua TLS. Dữ liệu inbound chuyển từ socket tới application handler theo thứ tự thêm vào pipeline; dữ liệu outbound đi ngược chiều. Nếu gắn `SslHandler` sau một decoder vốn mong chờ bản tin plaintext, decoder có thể đọc các byte TLS bị mã hóa như dữ liệu ứng dụng và gây lỗi giao thức.

**Ranh giới TLS record khác ranh giới message ứng dụng.** Một record có thể chứa một phần hoặc nhiều thông điệp tầng trên; Netty vẫn cần decoder phân khung (line-based, length field hoặc HTTP) sau khi giải mã và không được suy số lần `channelRead` thành số request.

Mỗi kết nối (`Channel`) phải có `SslHandler`/`SSLEngine` **riêng**. Ngược lại, `SslContext` chứa cấu hình TLS có thể được tái sử dụng cho nhiều kết nối. Netty có thể chạy qua JDK TLS provider hoặc OpenSSL/tcnative nếu cấu hình và môi trường hỗ trợ; khả năng cipher, TLS 1.3, ALPN và chứng chỉ cần được kiểm tra theo provider thực tế.

**Trường hợp STARTTLS** bắt đầu bằng plaintext rồi chủ động nâng cấp sang TLS; cần state machine và điểm chuyển trạng thái chặt chẽ để không lộ dữ liệu. Bài này sử dụng TLS ngay sau TCP connect, vì vậy đặt `SslHandler` từ đầu kết nối.

## 5. Ví dụ chạy được: Netty TLS echo server/client

Ví dụ dùng Netty 4.1.x và JDK hỗ trợ TLS 1.3 (như JDK 17). Hai chương trình trao đổi **một dòng text** qua TCP có TLS. Chúng không triển khai HTTP; `LineBasedFrameDecoder` và `StringDecoder` chỉ minh họa rằng handler ứng dụng nhận plaintext sau khi giải mã.

### 5.1. Chuẩn bị chứng chỉ thử nghiệm

Tạo thư mục `certs`. Dùng OpenSSL tạo một CA cục bộ và cấp chứng chỉ cho `localhost`. Trong file `certs/server.ext`, ghi:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1
```

Sau đó chạy lần lượt (mỗi lệnh được viết trên **một dòng** để dễ dùng trong nhiều shell):

```shell
openssl req -x509 -newkey rsa:3072 -sha256 -nodes -days 7 -keyout certs/ca.key -out certs/ca.pem -subj "/CN=Netty Local Demo CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"
openssl req -newkey rsa:3072 -nodes -keyout certs/server.key -out certs/server.csr -subj "/CN=localhost"
openssl x509 -req -in certs/server.csr -CA certs/ca.pem -CAkey certs/ca.key -CAcreateserial -days 7 -sha256 -out certs/server.pem -extfile certs/server.ext
```

Kết quả chính gồm `server.pem` (chứng chỉ được CA ký), `server.key` (private key của server), `ca.pem` (CA mà client tin cậy). `ca.key` là **private key của CA**, phải được giữ riêng, không phân phối cho client hoặc đóng gói trong sản phẩm. Các khóa không mật khẩu ở ví dụ chỉ phù hợp cho môi trường học tập; hệ thống thật cần bảo vệ khóa bằng cơ chế quản lý bí mật thích hợp, quản lý thời hạn và quy trình xoay vòng chứng chỉ.

Có thể xác minh chứng chỉ trước khi lập trình:

```shell
openssl verify -CAfile certs/ca.pem certs/server.pem
openssl x509 -in certs/server.pem -noout -text
```

Trong phần xuất chứng chỉ, kiểm tra `Subject Alternative Name` có `DNS:localhost`. Giá trị `CN=localhost` **không thay thế** SAN trong xác minh hostname hiện đại.

### 5.2. TLS server với `SslContextBuilder.forServer()`

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import java.io.File;
import java.nio.charset.StandardCharsets;

public final class TlsLineServer {
    public static void main(String[] args) throws Exception {
        SslContext sslContext = SslContextBuilder
                .forServer(new File("certs/server.pem"), new File("certs/server.key"))
                .sslProvider(SslProvider.JDK)
                .protocols("TLSv1.3", "TLSv1.2")
                .build();

        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.SO_KEEPALIVE, true)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            SslHandler tls = sslContext.newHandler(ch.alloc());
                            tls.setHandshakeTimeoutMillis(10_000);
                            ch.pipeline().addLast("tls", tls);

                            tls.handshakeFuture().addListener(f -> {
                                if (f.isSuccess()) {
                                    System.out.println("Server TLS ready: "
                                            + tls.engine().getSession().getProtocol()
                                            + ", " + tls.engine().getSession().getCipherSuite());
                                } else {
                                    System.err.println("Server handshake failed: " + f.cause());
                                    ch.close();
                                }
                            });

                            ch.pipeline().addLast("frame", new LineBasedFrameDecoder(8192));
                            ch.pipeline().addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("app", new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush("ACK: " + line + "\n");
                                }

                                @Override
                                public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                        }
                    });

            Channel server = bootstrap.bind(8443).sync().channel();
            System.out.println("TLS server listening on :8443");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Chú ý: server cung cấp **chứng chỉ và private key**, nhưng không có `trustManager(...)` vì ví dụ chưa yêu cầu chứng chỉ của client. Server tạo một `SslHandler` mới trong `initChannel()` cho từng kết nối, đặt timeout cho handshake, đồng thời chỉ ghi trạng thái TLS thành công sau khi `handshakeFuture()` hoàn tất.

### 5.3. TLS client: kiểm tra CA **và** hostname

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import java.io.File;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.SSLParameters;

public final class TlsLineClient {
    private static final String HOST = "localhost";
    private static final int PORT = 8443;

    public static void main(String[] args) throws Exception {
        SslContext sslContext = SslContextBuilder.forClient()
                .sslProvider(SslProvider.JDK)
                .trustManager(new File("certs/ca.pem"))
                .protocols("TLSv1.3", "TLSv1.2")
                .build();

        NioEventLoopGroup group = new NioEventLoopGroup(1);
        try {
            Bootstrap bootstrap = new Bootstrap()
                    .group(group)
                    .channel(NioSocketChannel.class)
                    .handler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            // peerHost phục vụ SNI và việc kiểm tra tên peer.
                            SslHandler tls = sslContext.newHandler(ch.alloc(), HOST, PORT);
                            // Với JDK SSLEngine, bật endpoint identification rõ ràng.
                            SSLParameters params = tls.engine().getSSLParameters();
                            params.setEndpointIdentificationAlgorithm("HTTPS");
                            tls.engine().setSSLParameters(params);
                            tls.setHandshakeTimeoutMillis(10_000);
                            ch.pipeline().addLast("tls", tls);

                            tls.handshakeFuture().addListener(f -> {
                                if (f.isSuccess()) {
                                    System.out.println("Client TLS ready: "
                                            + tls.engine().getSession().getProtocol()
                                            + ", " + tls.engine().getSession().getCipherSuite());
                                    ch.writeAndFlush("hello TLS\n");
                                } else {
                                    System.err.println("Client handshake failed: " + f.cause());
                                    ch.close();
                                }
                            });

                            ch.pipeline().addLast("frame", new LineBasedFrameDecoder(8192));
                            ch.pipeline().addLast("decode", new StringDecoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("encode", new StringEncoder(StandardCharsets.UTF_8));
                            ch.pipeline().addLast("app", new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(ChannelHandlerContext ctx, String line) {
                                    System.out.println("Response: " + line);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            });
                        }
                    });

            Channel channel = bootstrap.connect(HOST, PORT).sync().channel();
            channel.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

Client sử dụng `ca.pem` để xác minh chuỗi chứng chỉ. Riêng bước **hostname verification** được bật qua `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` trên **JDK SSLEngine**; gọi `getSSLParameters()` rồi sửa một đối tượng mà không gọi `setSSLParameters(...)` sẽ không áp dụng cấu hình. Kết nối thành công dự kiến in ra phiên bản TLS, cipher suite và `Response: ACK: hello TLS`.

Với ứng dụng gọi dịch vụ công khai, thông thường nên sử dụng bộ CA tin cậy của môi trường/JDK đã được tổ chức quản lý thay vì một CA demo. Nếu dùng CA riêng, cần phân phối đúng trust anchor và chính sách thay đổi chứng chỉ. Không dùng `InsecureTrustManagerFactory`, trust-all callback hoặc bỏ hostname verification để “sửa” lỗi chứng chỉ khi triển khai thật.

### 5.4. Đọc luồng xử lý của ví dụ

1. TCP client gọi `connect`; `Channel` được khởi tạo và thêm `SslHandler` trước codec ứng dụng.
2. Hai `SslHandler` thực hiện handshake bất đồng bộ; server gửi chứng chỉ; client xác minh CA và SAN `localhost`.
3. Listener của `handshakeFuture()` phía client chỉ gửi `hello TLS\n` sau khi TLS hoàn tất.
4. `SslHandler` server giải mã record; `LineBasedFrameDecoder` tách dòng, `StringDecoder` tạo chuỗi `hello TLS`.
5. Server viết `ACK: hello TLS\n`; `StringEncoder` tạo byte, `SslHandler` mã hóa thành record trước khi gửi.
6. Client đọc kết quả và đóng `Channel`; quá trình đóng TLS bình thường có trao đổi cảnh báo `close_notify` khi thích hợp.

Đoạn code dùng `.sync()` trong **`main`**, ngoài `EventLoop`, để đợi bind/connect/close phục vụ ứng dụng thử nghiệm. Trong các callback như `channelRead0`, `initChannel` hay listener của `handshakeFuture`, tuyệt đối không gọi `.sync()`/`.await()` trên future của chính channel hoặc thực hiện I/O đĩa/blocking kéo dài, vì điều đó có thể kẹt `EventLoop`.

## 6. Xác thực server, mTLS và phân quyền

### 6.1. Kiểm tra chứng chỉ server phải gồm những gì?

| Hạng mục | Ví dụ kiểm tra | Nếu thiếu/sai |
| --- | --- | --- |
| Chuỗi tin cậy | Chứng chỉ được CA tin cậy ký và đường dẫn hợp lệ | Có thể tin nhầm server giả mạo |
| Thời hạn | `notBefore`, `notAfter` | Chấp nhận chứng chỉ chưa có hiệu lực/hết hạn |
| Tên máy chủ | SAN chứa DNS/IP peer thực sự muốn kết nối | Chứng chỉ đúng CA nhưng cấp cho máy chủ khác |
| Mục đích sử dụng | EKU/KeyUsage phù hợp với xác thực server | Chứng chỉ có mục đích không thích hợp |
| Thuật toán/chính sách | Phiên bản TLS và thuật toán được tổ chức cho phép | Dùng thuật toán yếu hoặc cấu hình không tương thích |
| Thu hồi (nếu có yêu cầu) | OCSP/CRL hoặc cơ chế của hạ tầng | Trạng thái chứng chỉ thu hồi có thể không được phát hiện |

Việc xác thực thu hồi phụ thuộc vào provider, trust manager và cấu hình của môi trường; không được mặc định rằng mọi JDK/Netty client đều tự bật kiểm tra thu hồi chứng chỉ. Khi hệ thống có yêu cầu cụ thể, phải kiểm chứng chính sách và tình huống chứng chỉ bị thu hồi bằng thử nghiệm.

SNI cũng thường bị hiểu nhầm với hostname verification: **SNI là thông tin client gửi để server chọn chứng chỉ** cho tên miền được yêu cầu; **hostname verification là phép kiểm tra ở client** xem chứng chỉ được nhận có đúng tên mong đợi hay không. Gửi SNI không tự động khiến client xác minh hostname.

### 6.2. Khi nào cần mutual TLS?

Với mTLS, server yêu cầu client xuất trình chứng chỉ và xác minh chữ ký/chains của client. Đây là mô hình phù hợp với một số đường kết nối service-to-service, agent nội bộ hay kết nối từ thiết bị đã được cấp danh tính. Ví dụ thay đổi cấu hình (giả sử đã phát hành riêng `client.pem` và `client.key` với mục đích client authentication):

```java
// Server: xác thực chứng chỉ client bằng CA đã được chỉ định.
SslContext serverTls = SslContextBuilder.forServer(serverCert, serverPrivateKey)
        .trustManager(trustedClientCa)
        .clientAuth(io.netty.handler.ssl.ClientAuth.REQUIRE)
        .build();

// Client: ngoài xác minh server, trình bày danh tính TLS của chính mình.
SslContext clientTls = SslContextBuilder.forClient()
        .trustManager(trustedServerCa)
        .keyManager(clientCert, clientPrivateKey)
        .build();
```

Trong snippet, các biến `serverCert`, `serverPrivateKey`, `trustedClientCa`, `trustedServerCa`, `clientCert`, `clientPrivateKey` là các đối tượng `File` được cấp từ hệ thống quản lý chứng chỉ của ứng dụng. Client **vẫn phải bật kiểm tra hostname server** như phần 5.3; `trustManager(...)` riêng không thay cho thao tác đó.

Với TLS 1.3, server gửi thêm `CertificateRequest` nếu cần client xác thực bằng chứng chỉ; client phản hồi bằng chứng chỉ và bằng chứng sở hữu khóa riêng. Nếu client thiếu chứng chỉ phù hợp hoặc chứng chỉ không được server tin cậy, handshake bị từ chối. Sau khi mTLS thành công, ứng dụng còn phải **ánh xạ danh tính trong chứng chỉ thành principal/role/quyền hạn** theo chính sách; mTLS không tự động phân quyền đọc, ghi hay quản trị.

## 7. Quan sát và kiểm thử handshake

Trong môi trường demo, sau khi khởi động server, có thể kết nối từ client Java ở trên hoặc dùng OpenSSL để kiểm tra peer:

```shell
openssl s_client -connect localhost:8443 -servername localhost -CAfile certs/ca.pem -verify_hostname localhost -tls1_3
```

Kết quả mong đợi: xác minh chứng chỉ thành công, thương lượng phiên bản TLS/cipher suite hợp lệ. Gõ `hello` rồi Enter để quan sát phản hồi `ACK: hello`. Nếu môi trường không hỗ trợ TLS 1.3, thử cấu hình TLS 1.2 ở cả hai đầu và bỏ cờ `-tls1_3` hoặc chọn `-tls1_2`; không ép máy khách dùng phiên bản mà JDK/provider không hỗ trợ.

Một số ca kiểm thử giúp phân biệt TCP lỗi với lỗi TLS:

| Ca thử | Cách tạo | Điều cần thấy |
| --- | --- | --- |
| Thành công | CA đúng, SAN khớp `localhost` | Handshake future thành công; nhận `ACK` |
| CA không tin cậy | Client dùng một CA khác | Lỗi chứng chỉ/trust path, không gửi dữ liệu ứng dụng |
| Sai hostname | Kết nối bằng một hostname không nằm trong SAN của chứng chỉ | Hostname verification thất bại |
| Không tương thích TLS/cipher | Hai phía không có phiên bản/cipher phù hợp | Handshake thất bại có nguyên nhân cụ thể |
| Client gửi plaintext | Gửi TCP text thẳng vào cổng TLS | TLS decoder báo dữ liệu không hợp lệ/đóng kết nối |
| Timeout | Peer không phản hồi handshake | `handshakeFuture` thất bại khi vượt timeout đã đặt |
| Thiếu chứng chỉ client | Server bật `ClientAuth.REQUIRE` nhưng client không có chứng chỉ | Handshake mTLS bị từ chối |

Tại log ứng dụng, nên ghi **kết quả handshake, phiên bản TLS, cipher suite, loại lỗi, địa chỉ peer, thời gian thực hiện** với mức độ chi tiết phù hợp. Tránh log private key, nội dung secret, session ticket hay dữ liệu nhạy cảm của người dùng. Với ứng dụng HTTP/2 hoặc nhiều giao thức trên một cổng, ghi thêm ALPN đã thương lượng; ALPN chỉ chọn giao thức, còn ứng dụng Netty phải tự lắp pipeline tương ứng với kết quả đó.

Có thể xử lý trạng thái handshake qua `SslHandler.handshakeFuture()` như ví dụ, hoặc thông qua sự kiện `SslHandshakeCompletionEvent` trong `userEventTriggered(...)` của handler phía sau. Nếu dùng sự kiện, phân biệt `event.isSuccess()` với sự kiện thất bại và tránh kích hoạt nghiệp vụ hai lần khi đồng thời có listener và event.

## 8. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý đúng |
| --- | --- | --- |
| `PKIX path building failed` / `unknown_ca` | Thiếu CA tin cậy, chain bị thiếu hoặc sai issuer | Kiểm tra chain server và trust store của client |
| `No subject alternative DNS name matching ...` | Tên dùng để kết nối khác SAN | Cấp lại chứng chỉ đúng SAN và bật endpoint identification |
| `no shared cipher`, `protocol_version` | Không có bộ giao thức/thuật toán chung | Kiểm tra JDK, provider và chính sách TLS hai đầu |
| `NotSslRecordException` | Client dùng plaintext/HTTP trên cổng TLS hoặc cấu hình pipeline sai | Tách đúng cổng/giao thức; đặt `SslHandler` trước codec |
| `handshake timed out` | Peer chậm, treo, bị chặn mạng hoặc TLS deadlock | Kiểm tra kết nối, EventLoop, timeout và dấu vết handshake |
| `bad_certificate`, `certificate_required` | Client certificate không hợp lệ/thiếu khi bật mTLS | Kiểm tra client key material, trust CA, EKU và yêu cầu client auth |
| TCP `active` nhưng ứng dụng không có response | Gửi dữ liệu sai thời điểm, decoder không đủ frame hoặc handler lỗi | Kiểm tra `handshakeFuture`, framing và luồng inbound/outbound |

Không nên khắc phục lỗi xác thực bằng cách tắt kiểm tra chứng chỉ hoặc bỏ hostname verification. Đó là thay đổi trực tiếp các bảo đảm mà TLS được dùng để cung cấp.

### Những lưu ý khi vận hành

- **Handshake có chi phí CPU và tài nguyên**: nhiều kết nối ngắn hoặc lượng bắt tay bất thường có thể gây áp lực; dùng timeout, giới hạn kết nối, theo dõi số handshake thất bại và khả năng tải của `EventLoop`.
- **Không chặn `EventLoop`**: xác minh chính sách có I/O bên ngoài, truy vấn cấp quyền hoặc tác vụ nặng phải chạy theo cơ chế bất đồng bộ/chuyển sang executor phù hợp; phản hồi sau khi có kết quả.
- **Không dùng chung `SslHandler` giữa các channel**: giữ `SslContext` tái sử dụng, tạo `SSLEngine`/`SslHandler` theo kết nối, quản lý shutdown và giải phóng tài nguyên đúng vòng đời.
- **Theo dõi phiên bản và provider**: môi trường JDK/OpenSSL khác nhau có thể hỗ trợ TLS, ALPN, cipher suite khác nhau; đo kiểm đúng bản chạy thực tế.
- **Quản lý chứng chỉ và secret**: xoay vòng trước hạn, giữ private key an toàn, đồng bộ chain cho server và CA/trust store cho client. Bật mTLS chỉ khi quy trình cấp và thu hồi danh tính client đã rõ.
- **Đóng phiên đúng cách**: TLS sử dụng `close_notify` để báo kết thúc dữ liệu theo giao thức; phân biệt đóng sạch với TCP reset hoặc mất kết nối đột ngột khi phân tích sự cố. Không suy ra chắc chắn dữ liệu ứng dụng cuối cùng đã được xử lý chỉ từ sự kiện đóng TCP/TLS.
- **Backpressure vẫn cần thiết**: TLS bảo vệ nội dung, không tự giải quyết queue outbound lớn, tốc độ consumer chậm, giới hạn kích thước frame hay cơ chế chống nghẽn của ứng dụng.

## 9. Mở rộng thực tế: kết nối dài, timeout và ALPN

**Một handshake có thể bảo vệ nhiều thông điệp.** Sau khi TLS được xác thực, một Channel có thể tiếp tục gửi `request-1`, `request-2`, ... trong cùng phiên thay vì bắt tay trước từng message. `SslHandler` xử lý TLS record, còn codec ứng dụng phải xử lý ranh giới thông điệp, kể cả khi TCP chia nhỏ hoặc gộp byte. TLS tự thân không cung cấp request ID hay multiplexing: HTTP/2 hoặc giao thức ứng dụng mới đảm nhiệm phần đó.

**Phân biệt các hạn chót:** `ChannelOption.CONNECT_TIMEOUT_MILLIS` giới hạn TCP connect; `SslHandler.setHandshakeTimeoutMillis(...)` giới hạn handshake; deadline request/response giới hạn nghiệp vụ; read idle, write timeout và shutdown timeout cần chính sách riêng. Chỉ thêm handshake timeout chưa bảo đảm request không treo. Với callback kiểu `CompletableFuture`, tránh gọi trực tiếp tác vụ blocking từ callback chạy trên EventLoop; dùng executor phù hợp khi phải thực hiện tác vụ nặng.

**TLS bảo vệ nhiều giao thức ứng dụng.** Với HTTPS, phía sau `SslHandler` là HTTP codec; WSS cần HTTP Upgrade trước WebSocket frame codec; HTTP/2 cần pipeline xử lý HTTP/2 frames/streams. Khi nhiều giao thức chia sẻ một cổng, client và server có thể dùng **ALPN** để chọn `h2` hoặc `http/1.1` trong quá trình TLS:

```java
// Snippet cấu hình server, với serverCert/serverKey là File hợp lệ.
ApplicationProtocolConfig alpn = new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1);

SslContext context = SslContextBuilder.forServer(serverCert, serverKey)
        .applicationProtocolConfig(alpn)
        .build();
// Sau SslHandler, dùng ApplicationProtocolNegotiationHandler
// để lắp Http2FrameCodec hoặc HttpServerCodec theo giao thức chọn.
```

Đoạn trên là **minh họa cấu hình**, không phải server HTTP hoàn chỉnh; cần import các lớp từ `io.netty.handler.ssl`, kiểm tra ALPN provider hỗ trợ và cài HTTP handlers phù hợp. ALPN không thay thế xác minh chứng chỉ, danh tính người dùng hay phân quyền. Echo client/server ở mục 5 không cần ALPN vì hai phía đã thống nhất một ứng dụng line-based duy nhất.

Với mTLS và reverse proxy, chỉ tin danh tính chứng chỉ client khi được chuyển qua kênh bảo vệ từ proxy đã xác thực và header danh tính được lọc chặt chẽ. `ClientAuth.OPTIONAL` **không** bảo đảm mọi peer đã trình chứng chỉ; endpoint yêu cầu mTLS phải dùng chính sách bắt buộc và xác minh/ủy quyền rõ ràng.

## 10. Bài tập củng cố

1. **Vẽ lại handshake:** mô tả tối thiểu `ClientHello`, `ServerHello`, xác minh chứng chỉ server, hai thông điệp `Finished` và thời điểm gửi application data trong TLS 1.3. Giải thích vì sao `connectFuture` chưa đủ để xác nhận kênh bảo mật đã sẵn sàng.
2. **Kiểm thử hostname:** đổi `HOST` phía client sang tên không có trong SAN, nhưng vẫn kết nối được tới cùng IP (ví dụ điều chỉnh DNS/hosts trong môi trường thử). Quan sát và giải thích lỗi khi `endpointIdentificationAlgorithm("HTTPS")` đang bật.
3. **Bật mTLS:** cấp chứng chỉ client với EKU `clientAuth`, chỉnh server dùng `ClientAuth.REQUIRE`, kiểm tra trường hợp không có và có chứng chỉ client. Ghi rõ quá trình ánh xạ danh tính chứng chỉ sang quyền ứng dụng.
4. **Đo lường:** ghi duration handshake, TLS version, cipher suite cho nhiều kết nối đồng thời. Kiểm tra ứng dụng có còn phản hồi tốt khi nhiều handshake diễn ra và khi gửi nhiều thông điệp lớn hay không.

**Điểm kiểm tra cuối bài:** một kết nối Netty được xem là sẵn sàng cho nghiệp vụ bảo mật khi `SslHandler` báo handshake thành công **và** chính sách tin cậy/danh tính yêu cầu đã được áp dụng. Pipeline cần mã hóa đúng vị trí; TLS client phải xác minh tên server, còn server chỉ xác minh danh tính client khi đã bật và cấu hình mTLS phù hợp.
