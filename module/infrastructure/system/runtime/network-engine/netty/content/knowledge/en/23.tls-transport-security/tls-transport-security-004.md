# Xác minh hostname ở phía client

> **Chương:** TLS và bảo mật đường truyền  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Buộc TLS client của Netty xác minh **tên máy chủ dự kiến** khớp với danh tính trong chứng chỉ của server, thay vì chỉ chấp nhận một chuỗi chứng chỉ được CA tin cậy.

Khi một Netty client kết nối đến server qua TLS, việc mã hóa đường truyền chưa đủ để bảo đảm client đang nói chuyện với **đúng server**. Một server khác có thể trình bày chứng chỉ hợp lệ được cấp cho tên miền của chính nó. Nếu client chỉ xác minh chữ ký/chains mà bỏ qua hostname, nó vẫn có thể hoàn tất TLS với **sai đích**, dù dữ liệu trên đường truyền đã được mã hóa.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, bài này tập trung vào SslHandler/SSLEngine trong một client bất đồng bộ, gắn với ChannelInitializer, EventLoop, pipeline, Future, cấu hình truststore, ByteBuf, TLS và kiểm thử. Mục tiêu là triển khai và chứng minh được **server identity verification** trước khi gửi thông tin ứng dụng, không chặn EventLoop và không dùng lối tắt tin mọi chứng chỉ.

**Kết quả học tập:**

1. Phân biệt **TLS encryption**, **certificate path validation** và **hostname verification**.
2. Hiểu vai trò của **subjectAltName (SAN)**, DNS name, IP address, wildcard và SNI.
3. Thiết lập **HTTPS endpoint identification** trên SSLEngine trước khi TLS handshake bắt đầu.
4. Tạo SslHandler với **peerHost/peerPort** chính xác và cấu hình Netty pipeline đúng thứ tự.
5. Xử lý **handshakeFuture** khi thành công hoặc hostname mismatch, không gửi secret trước khi handshake thành công.
6. Tránh các lỗi khi kết nối bằng IP nhưng cần xác minh DNS name, dùng trust manager tùy biến hoặc chạy qua proxy.
7. Thiết kế kiểm thử chứng chỉ đúng tên/sai tên/không được tin cậy, SAN DNS/IP và provider khác nhau.
8. Có checklist cấu hình, metrics, cleanup và phản ứng an toàn khi xác minh hostname thất bại.

## 1. Xác minh TLS server gồm ba câu hỏi khác nhau

Một client an toàn phải trả lời được:

| Câu hỏi | Thành phần chính | Nếu thiếu |
| --- | --- | --- |
| Kết nối có dùng TLS và cipher suite phù hợp? | TLS protocol/SSLEngine | Dữ liệu có thể bị đọc/sửa trên đường truyền |
| Chứng chỉ server có đáng tin và còn hợp lệ? | TrustManager, PKIX path validation | Có thể tin chứng chỉ tự ký/CA không đáng tin |
| Chứng chỉ ấy có thuộc **đúng server cần gọi**? | **Hostname / endpoint identification** | Có thể kết nối mã hóa tới server sai danh tính |

**Cả ba điều kiện đều cần thiết.** “Handshake thành công” chỉ là bằng chứng đúng danh tính **nếu** engine đã được cấu hình để kiểm tra endpoint identity và trust manager hoạt động đúng.

Giả sử client muốn gọi **api.example.com**:

~~~text
Client dự kiến: api.example.com
          |
          v
  TCP connection đến một IP do DNS/router/proxy chọn
          |
          v
TLS server gửi certificate chain
          |
          +--> Chain trusted? ---------- No --> Fail
          |
          +--> Certificate name matches api.example.com?
                         |                      |
                         No                    Yes
                         |                      |
                         v                      v
                        Fail             TLS established
                                         → ứng dụng mới gửi request
~~~

Nếu server trình bày chứng chỉ hợp lệ cho **other.example.com**, chữ ký chứng chỉ có thể vẫn đúng nhưng client **phải từ chối** vì không có tên dự kiến. Một chứng chỉ hợp lệ cho một website khác **không chứng minh** server là api.example.com.

### Hostname verification không phải DNS verification

DNS resolution biến tên thành địa chỉ IP. TLS hostname verification đối chiếu **tên mà ứng dụng dự định kết nối** với tên trong certificate. Kết quả DNS có thể thay đổi theo round-robin, load balancer, proxy, private networking hoặc attack; do đó không lấy reverse DNS của địa chỉ IP làm tên duy nhất để tin.

**Danh tính kỳ vọng phải đến từ cấu hình dịch vụ hoặc URL đích đã được xác thực**, không lấy từ một HTTP response, tên CN vừa thấy trong certificate, địa chỉ trả về qua reverse DNS hoặc dữ liệu do peer tự gửi.

## 2. SAN là nơi mô tả tên máy chủ trong chứng chỉ

Chứng chỉ X.509 dùng extension **subjectAltName (SAN)** để khai báo danh tính endpoint. Thường gặp:

- **dNSName**: tên DNS, ví dụ api.example.com.
- **iPAddress**: địa chỉ IP, ví dụ 203.0.113.10 hoặc địa chỉ IPv6.
- **OtherName**: các định danh chuyên biệt theo ứng dụng, **không** mặc định là hostname thông thường.

Ví dụ chứng chỉ:

~~~text
Subject: CN=api.example.com
Subject Alternative Name:
    DNS:api.example.com
    DNS:edge.api.example.com
    IP Address:203.0.113.10
~~~

Nếu client kết nối theo **api.example.com**, kiểm tra danh tính DNS tương ứng. Nếu client cố ý xác minh địa chỉ **203.0.113.10** như một IP literal, cần **SAN kiểu iPAddress** tương ứng. Không coi DNS SAN có chữ số giống IP là thay thế cho iPAddress SAN.

### CN có còn quan trọng không?

Một số implementation cũ có thể fallback sang Common Name khi chứng chỉ không có DNS SAN. **Không dựa vào CN fallback** khi cấp chứng chỉ mới. Đối với hệ thống triển khai hiện đại, nên yêu cầu SAN phù hợp, vì các stack TLS/hostname verifier có thể từ chối CN-only certificate hoặc xử lý khác nhau.

**Đừng tự viết hàm kiểm tra CN** rồi bỏ qua SAN. Endpoint identification của TLS provider đã xử lý nhiều quy tắc khó, và tự parse string thường dẫn đến lỗi wildcard, encoding hoặc loại SAN.

### Một chứng chỉ có nhiều tên

Load balancer có thể phục vụ nhiều host bằng một chứng chỉ gồm nhiều SAN, hoặc chọn chứng chỉ theo SNI. Chứng chỉ chỉ cần có **một** danh tính hợp lệ khớp với tên client kỳ vọng theo thuật toán verifier; không cần Subject CN trùng một cách máy móc nếu SAN phù hợp.

## 3. Quy tắc so khớp DNS name, wildcard và IP literal

Các kiểm tra hostname không chỉ là phép so sánh string đơn giản.

| Tên client dự kiến | SAN ví dụ | Kỳ vọng |
| --- | --- | --- |
| api.example.com | DNS:api.example.com | Chấp nhận nếu chain tin cậy |
| API.EXAMPLE.COM | DNS:api.example.com | Thường khớp, DNS không phân biệt hoa/thường |
| api.example.com | DNS:other.example.com | Từ chối |
| a.example.com | DNS:*.example.com | Có thể khớp theo policy verifier |
| a.b.example.com | DNS:*.example.com | Không được dùng wildcard một nhãn để phủ nhiều nhãn |
| example.com | DNS:*.example.com | Không khớp bare/apex domain |
| 203.0.113.10 | IP:203.0.113.10 | Chấp nhận nếu chain tin cậy |
| 203.0.113.10 | DNS:203.0.113.10 | Không thay thế IP SAN |
| 203.0.113.10 | IP:203.0.113.11 | Từ chối |
| localhost | DNS:localhost | Chấp nhận trong test nếu chain tin cậy |
| localhost | DNS:api.example.com | Từ chối |

**Wildcard** có những hạn chế theo RFC và triển khai provider; thường chỉ được xem xét ở nhãn trái nhất và không vượt quá một nhãn DNS. Không viết code tin bất cứ chuỗi nào “endsWith(.example.com)”: cách ấy có thể làm khớp sai, ví dụ với multiple labels hoặc suffix giả.

### Internationalized Domain Names (IDN)

Nếu người dùng nhập Unicode hostname, cần canonicalize theo quy tắc IDNA phù hợp để TLS engine và certificate cùng so sánh **A-label (Punycode)**. Không tự lower-case Unicode tùy ý rồi coi là thuật toán IDNA. Khi chuẩn hóa, phải phân biệt validation của URL, DNS lookup và certificate matching; hostname kỳ vọng không được bị thay bằng tên do peer cung cấp.

### Port không phải SAN identity

Chứng chỉ TLS thông thường xác minh DNS/IP hostname, **không** chứng minh riêng một TCP port. Cùng hostname có thể có nhiều dịch vụ ở các port khác nhau; ứng dụng vẫn cần xác thực giao thức, route, authority và permission tương ứng sau TLS.

## 4. SNI và hostname verification là hai việc khác nhau

**Server Name Indication (SNI)** là thông tin client có thể gửi trong TLS ClientHello để server biết **tên DNS client muốn sử dụng**, từ đó lựa chọn virtual host/chứng chỉ thích hợp.

**Hostname verification** là kiểm tra tại client sau khi nhận chứng chỉ server, bảo đảm chứng chỉ khớp với **tên mong đợi**.

~~~mermaid
sequenceDiagram
    participant C as Netty TLS Client
    participant S as TLS Server / LB
    C->>S: ClientHello + SNI=api.example.com
    S->>S: Chọn certificate cho api.example.com
    S-->>C: Certificate + handshake messages
    C->>C: Validate trust chain và DNS SAN cho api.example.com
    alt Certificate hợp lệ và tên khớp
        C-->>S: Hoàn thành handshake
        C->>S: Application data (HTTP/Netty protocol)
    else Certificate không được tin hoặc tên không khớp
        C--xS: Fail handshake, close; không gửi secret
    end
~~~

| SNI | Hostname verification |
| --- | --- |
| Client thông báo tên mong muốn tới server | Client xác thực tên trong chứng chỉ server |
| Hỗ trợ virtual hosting, chọn certificate | Bảo vệ client khỏi server sai danh tính |
| Không phải bằng chứng server hợp lệ | Gắn trust chain với expected hostname |
| Có thể không được gửi khi connect bằng IP literal | Vẫn phải kiểm tra danh tính IP hoặc DNS được kỳ vọng |
| Không thay thế trust manager | Không thay thế TLS encryption |

**Chỉ gửi SNI không hề đủ**. Server có thể bỏ qua SNI, trả chứng chỉ sai hoặc dùng chứng chỉ không được tin cậy. Client vẫn phải kiểm tra chuỗi chứng chỉ **và** tên endpoint.

## 5. Mặc định SSLEngine có chắc kiểm tra hostname không?

Với **JSSE SSLEngine** của Java, không nên giả định việc tạo engine và bắt tay TLS sẽ tự động bật hostname verification cho một client tùy ý. Một SSLEngine có thể xác minh chain bằng TrustManager nhưng **không gắn tên DNS/IP kỳ vọng** vào thuật toán kiểm tra endpoint nếu chưa được cấu hình.

Trong Netty, SslHandler quản lý handshake bất đồng bộ, nhưng **SslHandler không thay ứng dụng quyết định tên máy chủ mục tiêu**. Cấu hình an toàn cần bao gồm:

1. Trust manager đáng tin cậy (thường là default JVM truststore hoặc CA riêng đã được kiểm soát).
2. Client engine có **peerHost** đúng tên kỳ vọng và peerPort tương ứng.
3. Endpoint identification algorithm phù hợp, ví dụ **HTTPS**, bật **trước handshake**.
4. SNI DNS name đúng nếu dùng virtual hosting.
5. Hành vi fail-closed khi handshake/trust/name verification thất bại.

### JSSE SSLParameters và thuật toán HTTPS

~~~java
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

SSLEngine engine = sslHandler.engine();
SSLParameters params = engine.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(params);
~~~

**"HTTPS" ở đây là tên thuật toán endpoint identification do JSSE cung cấp**, không có nghĩa client bắt buộc phải gửi HTTP/1.1 data. Với một giao thức TCP tùy biến qua TLS mà cần nhận diện server theo DNS/IP name, có thể dùng thuật toán xác minh tên phù hợp, nhưng phải xác nhận contract với TLS provider và yêu cầu ứng dụng.

Đặt tham số **trước khi engine bắt đầu handshake**. Đừng gọi setEndpointIdentificationAlgorithm sau khi handshake đã thành công rồi tuyên bố kết nối hiện tại đã được xác minh.

### Khi chạy với Netty OpenSSL provider

Netty hỗ trợ nhiều SSL provider (JDK, OpenSSL qua netty-tcnative tùy môi trường). Cách thiết lập và hỗ trợ endpoint identification/SNI có thể khác theo provider/phiên bản. Ví dụ đầu tiên trong bài **chỉ định SslProvider.JDK** để hành vi của JSSE SSLParameters rõ ràng. Khi chuyển OpenSSL provider, phải xác minh khả năng cấu hình hostname verification và chạy test certificate mismatch thực tế, không mặc định rằng mọi provider đều có cùng hành vi.

## 6. Cấu hình Netty client xác minh hostname đúng cách

Ví dụ sau dùng **Netty 4.1.x + JDK SSL provider** để truy cập một endpoint HTTPS giả định. Trong triển khai thực tế, thay **api.example.com** bằng DNS name của dịch vụ có chứng chỉ hợp lệ. Code không tự tin mọi certificate; mặc định dùng trust material của JVM.

### Client SslHandler có peerHost và endpoint identification

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.*;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SNIHostName;
import java.util.Collections;

public final class VerifiedHostnameHttpClient {
    private static final String EXPECTED_HOST = "api.example.com";
    private static final int PORT = 443;

    private static SslHandler createVerifiedHandler(
            SocketChannel channel, SslContext sslContext) {

        // Truyền DNS name ứng dụng MONG ĐỢI, không truyền IP đã resolve.
        SslHandler tls = sslContext.newHandler(
            channel.alloc(), EXPECTED_HOST, PORT);

        SSLEngine engine = tls.engine();
        SSLParameters parameters = engine.getSSLParameters();

        // Gắn hostname validation vào TLS handshake của JSSE.
        parameters.setEndpointIdentificationAlgorithm("HTTPS");

        // DNS virtual hosting: SNI cũng dùng cùng expected hostname.
        parameters.setServerNames(Collections.singletonList(
            new SNIHostName(EXPECTED_HOST)));

        // Cài các tham số TRƯỚC khi thêm SslHandler vào pipeline.
        engine.setSSLParameters(parameters);
        return tls;
    }

    public static void main(String[] args) throws Exception {
        SslContext sslContext = SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .build();  // TrustManager mặc định của JVM.
        EventLoopGroup io = new NioEventLoopGroup();

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(io)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        SslHandler tls =
                            createVerifiedHandler(channel, sslContext);

                        channel.pipeline()
                            .addLast("tls", tls)
                            .addLast("http", new HttpClientCodec())
                            .addLast("httpAggregator",
                                new HttpObjectAggregator(1024 * 1024))
                            .addLast("response",
                                new SimpleChannelInboundHandler<FullHttpResponse>() {
                                    @Override
                                    protected void channelRead0(
                                            ChannelHandlerContext ctx,
                                            FullHttpResponse response) {

                                        System.out.println(
                                            "HTTP status: " + response.status());
                                        ctx.close();
                                    }

                                    @Override
                                    public void exceptionCaught(
                                            ChannelHandlerContext ctx,
                                            Throwable cause) {
                                        System.err.println(
                                            "HTTP client error: "
                                            + cause.getClass().getSimpleName());
                                        ctx.close();
                                    }
                                });

                        // Không gửi secret/request trước khi TLS handshake OK.
                        tls.handshakeFuture().addListener(future -> {
                            if (!future.isSuccess()) {
                                Throwable cause = future.cause();
                                System.err.println(
                                    "TLS handshake or hostname check failed: "
                                    + (cause == null ? "unknown"
                                        : cause.getClass().getSimpleName()));
                                channel.close();
                                return;
                            }
                            if (!channel.isActive()) {
                                return;
                            }

                            FullHttpRequest request = new DefaultFullHttpRequest(
                                HttpVersion.HTTP_1_1,
                                HttpMethod.GET, "/");
                            request.headers().set(
                                HttpHeaderNames.HOST, EXPECTED_HOST);
                            request.headers().set(
                                HttpHeaderNames.CONNECTION,
                                HttpHeaderValues.CLOSE);
                            HttpUtil.setContentLength(request, 0);

                            channel.writeAndFlush(request)
                                .addListener(
                                    ChannelFutureListener.CLOSE_ON_FAILURE);
                        });
                    }
                });

            // Chỉ chờ ở thread khởi động, không làm trong EventLoop callback.
            Channel channel =
                bootstrap.connect(EXPECTED_HOST, PORT).sync().channel();
            channel.closeFuture().sync();
        } finally {
            io.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

**Những điểm bảo mật thiết yếu trong code:**

- **SslContextBuilder.forClient().build()** dùng trust material mặc định của JVM trong ví dụ, không dùng InsecureTrustManagerFactory.
- **sslContext.newHandler(alloc, EXPECTED_HOST, PORT)** giữ thông tin peer host/port cho engine; không bỏ tham số host khi tạo handler.
- **setEndpointIdentificationAlgorithm("HTTPS")** yêu cầu endpoint identity validation trong JSSE handshake.
- **SNIHostName(EXPECTED_HOST)** giúp virtual-hosting server chọn chứng chỉ phù hợp; SNI và hostname check dùng cùng tên do client dự kiến.
- Tham số được set **trước khi handler bắt đầu handshake**.
- HTTP request chỉ được write sau khi **handshakeFuture thành công**.
- Handshake failure dẫn tới **close**, không có fallback HTTP plaintext hay bypass verification.
- HTTP Host header nhất quán với expected TLS host; ứng dụng có thể cần authority logic khác khi dùng proxy, nhưng phải chủ động định nghĩa.

Trong một ứng dụng phức tạp, tránh tạo một SslContext mới cho mỗi kết nối. **SslContext thường được chia sẻ** theo nhóm cấu hình/trust policy; **SslHandler và SSLEngine phải tạo riêng cho mỗi Channel**. Khi reload CA/certificate policy, tạo context cấu hình mới và quản lý vòng đời rõ ràng, không sửa engine của kết nối đã bắt tay.

### Tại sao dùng SSLParameters thay vì tự kiểm tra certificate sau handshake?

Vì engine có thể thực hiện validation đồng bộ với quá trình TLS authentication: nếu tên không hợp lệ, handshake bị đánh dấu thất bại và application data bị chặn. Một hàm tự xem Subject/CN sau khi handshake thành công dễ bỏ qua SAN, wildcard, IP literal và rủi ro đã gửi dữ liệu trước khi kiểm tra.

**Không dùng** cách này để xác minh hostname:

~~~java
// SAI: handshakeFuture thành công KHÔNG tự chứng minh hostname
// nếu engine không bật endpoint identification.
tls.handshakeFuture().addListener(f -> {
    if (f.isSuccess()) {
        sendPasswordImmediately();
    }
});
~~~

Ở ví dụ sai, sendPasswordImmediately() đại diện cho lỗi logic: gửi secret khi chưa có bằng chứng engine đã được cấu hình verify identity.

## 7. Thứ tự ChannelPipeline và thời điểm kiểm tra

TLS giải mã các encrypted TLS records thành bytes plaintext để những handler inbound phía sau xử lý. Với Netty client, **SslHandler thường phải đứng trước HTTP codec hoặc custom protocol decoder**:

~~~text
TCP socket (ciphertext)
    |
    v
SslHandler
    |      TLS handshake + certificate chain + hostname check
    v
HttpClientCodec / FrameDecoder / ApplicationProtocolCodec
    |
    v
Application handler
~~~

Khi ghi outbound, sự kiện đi theo chiều ngược lại: application bytes → protocol encoder → SslHandler → encrypted TLS records → socket.

### Trình tự vận hành an toàn

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Ch as Netty Channel
    participant TLS as SslHandler
    participant S as Server
    App->>Ch: connect(expected DNS host)
    Ch->>TLS: newHandler(alloc, expectedHost, port)
    App->>TLS: SSLParameters endpointIdentification="HTTPS"
    Ch->>S: TCP connection established
    TLS->>S: TLS ClientHello (+ SNI nếu DNS)
    S-->>TLS: Server certificate + handshake
    TLS->>TLS: PKIX trust chain và endpoint identity
    alt Verification success
        TLS-->>App: handshakeFuture success
        App->>S: App data qua TLS
    else Trust/name verification failure
        TLS-->>App: handshakeFuture failure
        App->>Ch: Close Channel; fail pending work
    end
~~~

Các bước được triển khai bất đồng bộ trên EventLoop. Không cần và không nên gọi **handshakeFuture.sync()** trong ChannelInitializer, channelActive, channelRead hoặc future listener, vì chính EventLoop đó cần tiến triển handshake.

### Có cần thêm handshakeTimeout?

Có. Một peer có thể nhận TCP connection nhưng không bao giờ hoàn thành TLS handshake. Netty SslHandler hỗ trợ **setHandshakeTimeoutMillis(...)**, đặt timeout thích hợp dựa trên latency/SLAs của môi trường:

~~~java
SslHandler tls = sslContext.newHandler(
    channel.alloc(), expectedHost, 443);

tls.setHandshakeTimeoutMillis(10_000);

// SSLParameters HTTPS endpoint identification phải đặt trước handshake.
SSLParameters parameters = tls.engine().getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
tls.engine().setSSLParameters(parameters);

channel.pipeline().addFirst("tls", tls);
~~~

Timeout chỉ giới hạn **thời gian handshake**, không sửa được hostname mismatch và không thay thế read timeout/application deadline. Không vô hiệu handshake timeout để “chữa” lỗi chứng chỉ.

## 8. TCP connect bằng IP nhưng danh tính TLS là DNS host

Một hệ thống có thể chủ động kết nối tới địa chỉ IP cụ thể vì service discovery, private networking hoặc proxy routing, trong khi chứng chỉ server mang DNS SAN cho **api.example.com**.

Hai khái niệm cần tách biệt:

- **Transport address:** socket IP + port được chọn để kết nối.
- **TLS peer identity:** tên DNS/IP mà certificate phải chứng minh.

Ví dụ TCP socket kết nối tới IP **203.0.113.10**, nhưng identity yêu cầu vẫn là **api.example.com**:

~~~java
final String expectedHost = "api.example.com";
final int port = 443;
final java.net.InetSocketAddress socketAddress =
    new java.net.InetSocketAddress("203.0.113.10", port);

// Tạo SslHandler bằng DNS name MONG ĐỢI, không phải socket IP.
SslHandler tls = sslContext.newHandler(
    channel.alloc(), expectedHost, port);

SSLParameters params = tls.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
params.setServerNames(java.util.Collections.singletonList(
    new javax.net.ssl.SNIHostName(expectedHost)));
tls.engine().setSSLParameters(params);

// Bootstrap.connect(socketAddress) quyết định IP transport.
// Hostname verification vẫn kiểm api.example.com.
~~~

Đây là **đoạn minh họa trong ChannelInitializer**; **channel** và **sslContext** do cấu hình client cung cấp. IP 203.0.113.10 là địa chỉ tài liệu, không phải endpoint để chạy test thực tế.

**Đừng lấy IP đã resolve làm peerHost** nếu certificate chỉ chứa DNS SAN cho api.example.com, vì verifier sẽ so khớp IP và báo không trùng. Ngược lại, cũng không xác minh api.example.com nếu cấu hình thực sự định gọi một dịch vụ được nhận diện bằng IP khác và không có ràng buộc DNS.

### Khi expected identity thực sự là IP literal

Nếu người dùng truy cập HTTPS URL bằng IP literal và muốn xác thực **IP đó**, certificate cần iPAddress SAN phù hợp. Với đường IP literal:

~~~java
String expectedIp = "192.0.2.10";
SslHandler tls = sslContext.newHandler(
    channel.alloc(), expectedIp, 443);

SSLParameters params = tls.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
// Không ép SNIHostName với chuỗi IP literal.
tls.engine().setSSLParameters(params);
~~~

Không gọi **new SNIHostName(expectedIp)** cho IP literal. SNI HostName extension định danh DNS host; nhiều TLS stack cố ý không gửi SNI khi đích là địa chỉ IP. Điều đó **không** có nghĩa bỏ hostname/IP verification: engine vẫn cần kiểm certificate theo IP SAN.

## 9. Truststore và hostname verification phải cùng tồn tại

Một cấu hình Netty client có thể cần trust CA nội bộ thay vì chỉ dùng public CAs. Khi đó hãy nạp đúng CA/truststore hoặc cert được pin theo policy, nhưng vẫn bật endpoint identification.

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;
import java.io.File;

SslContext clientTls = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .trustManager(new File("config/trust/internal-ca.pem"))
    .build();

// Sau đó tạo handler có peerHost, bật HTTPS endpoint identification
// như mục 6 trước khi handshake.
~~~

**File CA là ví dụ minh họa**; một hệ thống thực tế cần kiểm tra quyền file, rotation, chain đầy đủ và chính sách trust anchors. Nếu cấu hình trustManager trỏ tới một tập CA riêng, đừng mặc định nó tự động hợp nhất mọi CA hệ thống; việc hợp nhất trust policy phải được thiết kế chủ động.

### Sai lầm: trust một certificate nhưng bỏ qua identity

Giả sử trong test, client đã được cấu hình tin chứng chỉ của **service-a.example.test**. Nếu kết nối nhầm sang service-b.example.test và cả hai có certificates được tin, không có hostname verification thì client vẫn có thể chấp nhận sai đích.

Ngay cả khi pin chính xác leaf certificate, **hostname verification vẫn là hợp đồng nhận diện dịch vụ theo DNS/IP** nếu ứng dụng muốn ràng buộc danh tính đó. Chứng chỉ/khóa có thể được dùng lại qua nhiều host; pinning và hostname verification giải quyết các rủi ro không hoàn toàn giống nhau.

### Sai lầm nghiêm trọng: InsecureTrustManagerFactory

~~~java
// KHÔNG dùng trong production:
SslContext unsafe = SslContextBuilder.forClient()
    .trustManager(
        io.netty.handler.ssl.util.InsecureTrustManagerFactory.INSTANCE)
    .build();
~~~

Trust manager này **chấp nhận chứng chỉ không được tin cậy**. Ngay cả khi endpoint identification được bật trong một provider, vô hiệu hóa chain validation sẽ làm suy giảm một trong các bảo đảm trọng yếu của TLS. Không dùng để “sửa” lỗi self-signed, CA thiếu hoặc cert mismatch. Cách đúng là cấp chứng chỉ có SAN phù hợp và cấu hình trust anchors chính xác.

## 10. Kiểm thử hostname mismatch phải tách khỏi lỗi trust chain

Một test chứng chỉ không được tin cậy **không đủ** để chứng minh hostname verification hoạt động. Nếu client từ chối ngay tại bước PKIX, việc tắt hostname check cũng có thể vẫn khiến test thất bại. Test đúng cần **chứng chỉ được client tin cậy**, nhưng DNS/IP name **không khớp tên client dự kiến**.

| Trường hợp | Trust chain | Hostname | Kết quả bắt buộc |
| --- | --- | --- | --- |
| Cert đúng SAN và được tin cậy | PASS | PASS | Handshake thành công |
| Cert được tin, nhưng DNS name sai | PASS | FAIL | Handshake thất bại |
| Cert không được tin, dù SAN đúng | FAIL | PASS | Handshake thất bại |
| Cert hết hạn, dù tên đúng | FAIL | PASS | Handshake thất bại |
| DNS SAN đúng nhưng connect qua IP và **verify IP** | PASS | FAIL nếu thiếu iPAddress SAN | Handshake thất bại |
| DNS SAN đúng, TCP connect qua IP nhưng **verify DNS** | PASS | PASS | Có thể thành công, nếu server phục vụ đúng cert |
| Server bỏ qua SNI nhưng trả cert cho host khác | PASS hoặc FAIL | FAIL | Không được bypass |
| Engine có peerHost nhưng không bật endpoint check | Có thể PASS | **Không được đảm bảo** | Cấu hình test phải phát hiện lỗ hổng |

### Golden rule của negative test

**Dùng cùng một chứng chỉ hợp lệ được client trust**, rồi thay đổi duy nhất **expectedHost**. Nếu hostname verification thật sự bật, đúng host handshake success và sai host handshake fail.

Lý tưởng dùng certificate fixture với **SAN DNS:service.example.test**, không chỉ CN. Khi dùng self-signed certificate trong test, có thể đưa certificate đó vào trust manager kiểm thử như một trust anchor. Việc này **không phải** dùng trust-all: client chỉ tin đúng material test cụ thể.

## 11. Chuẩn bị fixture có DNS SAN để kiểm thử

Có thể tạo key/cert tạm thời với OpenSSL trong **thư mục build/test tạm**, không đưa private key của môi trường thật vào bài kiểm thử. Ví dụ chạy từ thư mục test fixture đã tạo:

~~~bash
openssl req -x509 -newkey rsa:2048 -sha256 \
  -nodes \
  -keyout service-key.pem \
  -out service-cert.pem \
  -days 30 \
  -subj "/CN=service.example.test" \
  -addext "subjectAltName=DNS:service.example.test"
~~~

Sau khi tạo, kiểm tra SAN:

~~~bash
openssl x509 -in service-cert.pem -noout -text
~~~

Trong certificate output phải thấy **X509v3 Subject Alternative Name** gồm **DNS:service.example.test**. Cần lưu ý:
- Lệnh sử dụng OpenSSL tương đối mới có hỗ trợ **-addext**.
- Dấu backslash nối dòng là cú pháp shell Unix; khi dùng PowerShell có thể viết trên một dòng hoặc dùng dấu nối dòng phù hợp.
- Private key chỉ dùng trong test; không commit vào source repository, không phân phối và không sử dụng cho production.
- Cert chỉ có hiệu lực 30 ngày; CI cần tái tạo fixture định kỳ hoặc tạo certificate động cho mỗi test.
- Trường hợp test TLS 1.3, key/cipher/protocol được chọn phải phù hợp Java và Netty đang chạy.

Với phép thử IP SAN, tạo một fixture **khác** có SAN kiểu IP (ví dụ IP:192.0.2.10). Không mô phỏng IP SAN bằng DNS:192.0.2.10.

## 12. JUnit 5: TLS handshake trên Netty LocalChannel

Ví dụ dưới đây sử dụng **LocalServerChannel/LocalChannel** để truyền TLS records giữa client và server trong cùng process, không cần bind TCP port thật. Trọng tâm là xác minh **SSLEngine và SslHandler thực sự thực hiện handshake**, thay vì chỉ assert một field cấu hình.

Giả sử có hai test fixture trong thư mục test tạm **build/test-tls/**:
- **service-cert.pem**: chứng chỉ self-signed có SAN DNS:service.example.test.
- **service-key.pem**: private key tương ứng.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.DefaultEventLoopGroup;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.local.LocalAddress;
import io.netty.channel.local.LocalChannel;
import io.netty.channel.local.LocalServerChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import org.junit.jupiter.api.Test;

import javax.net.ssl.SSLParameters;
import javax.net.ssl.SNIHostName;
import java.io.File;
import java.util.Collections;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class NettyHostnameVerificationTest {
    private static final String CORRECT_HOST = "service.example.test";

    private static final File CERT =
        new File("build/test-tls/service-cert.pem");
    private static final File KEY =
        new File("build/test-tls/service-key.pem");

    private static SslContext serverContext() throws Exception {
        return SslContextBuilder.forServer(CERT, KEY)
            .sslProvider(SslProvider.JDK)
            .build();
    }

    private static SslContext trustedClientContext() throws Exception {
        // Chỉ tin test certificate/anchor đã kiểm soát, KHÔNG trust-all.
        return SslContextBuilder.forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(CERT)
            .build();
    }

    private static boolean doHandshake(
            String expectedHost,
            SslContext serverTls,
            SslContext clientTls) throws Exception {

        EventLoopGroup loops = new DefaultEventLoopGroup(2);
        Channel serverChannel = null;
        Channel clientChannel = null;
        AtomicReference<SslHandler> clientHandler = new AtomicReference<>();

        try {
            LocalAddress address =
                new LocalAddress("tls-test-" + UUID.randomUUID());

            serverChannel = new ServerBootstrap()
                .group(loops)
                .channel(LocalServerChannel.class)
                .childHandler(new ChannelInitializer<LocalChannel>() {
                    @Override
                    protected void initChannel(LocalChannel channel) {
                        channel.pipeline().addLast(
                            "tls", serverTls.newHandler(channel.alloc()));
                    }
                })
                .bind(address).sync().channel();

            clientChannel = new Bootstrap()
                .group(loops)
                .channel(LocalChannel.class)
                .handler(new ChannelInitializer<LocalChannel>() {
                    @Override
                    protected void initChannel(LocalChannel channel) {
                        SslHandler tls = clientTls.newHandler(
                            channel.alloc(), expectedHost, 443);

                        SSLParameters parameters =
                            tls.engine().getSSLParameters();
                        parameters.setEndpointIdentificationAlgorithm("HTTPS");
                        // Test IP literal không gửi SNIHostName(IP).
                        if (!"192.0.2.10".equals(expectedHost)) {
                            parameters.setServerNames(
                                Collections.singletonList(
                                    new SNIHostName(expectedHost)));
                        }
                        tls.engine().setSSLParameters(parameters);

                        clientHandler.set(tls);
                        channel.pipeline().addLast("tls", tls);
                    }
                })
                .connect(address).sync().channel();

            SslHandler tls = clientHandler.get();
            assertNotNull(tls);
            assertTrue(
                tls.handshakeFuture().await(10, TimeUnit.SECONDS),
                "TLS handshake must finish within test deadline");

            return tls.handshakeFuture().isSuccess();
        } finally {
            if (clientChannel != null) {
                clientChannel.close().syncUninterruptibly();
            }
            if (serverChannel != null) {
                serverChannel.close().syncUninterruptibly();
            }
            loops.shutdownGracefully().syncUninterruptibly();
        }
    }

    @Test
    void trustedCertWithMatchingDnsSanSucceeds() throws Exception {
        assertTrue(doHandshake(
            CORRECT_HOST, serverContext(), trustedClientContext()));
    }

    @Test
    void trustedCertWithWrongDnsNameFails() throws Exception {
        assertFalse(doHandshake(
            "wrong.example.test",
            serverContext(),
            trustedClientContext()));
    }

    @Test
    void dnsOnlyCertDoesNotAuthorizeIpLiteralName() throws Exception {
        assertFalse(doHandshake(
            "192.0.2.10",
            serverContext(),
            trustedClientContext()));
    }
}
~~~

**Lưu ý thử nghiệm:** Hai test dùng expected DNS name khác nhau đặt SNI tương ứng. Server demo sử dụng một certificate cố định dù client gửi SNI nào, nên failure của test sai hostname đến từ **client endpoint verification**. Để kiểm thử routing SNI của virtual-hosting server, cần cấu hình server có nhiều cert và xác minh lựa chọn certificate riêng.

Trong ví dụ **doHandshake**, trường hợp IP literal không gắn SNIHostName(IP) vì đây là DNS extension, không phải IP SAN. Điều kiện so sánh literal **192.0.2.10** chỉ phục vụ test case; production cần một cơ chế phân loại DNS/IP được kiểm chứng và xử lý cả IPv4 lẫn IPv6.

### Vì sao test positive có thể sai khi certificate chỉ chứa CN?

Bởi provider hoặc cấu hình có thể từ chối certificate thiếu DNS SAN. Trong test dùng **fixture SAN rõ ràng**. Không giải quyết test fail bằng cách tắt endpoint identification hay dùng trust-all; cần sửa fixture/trust policy.

### Không gọi await trong EventLoop

Phương thức **handshakeFuture().await(...)** ở đây chạy trong **thread JUnit test**, không phải callback EventLoop. Trong ứng dụng thật, dùng listener/callback bất đồng bộ như mục 6. Chặn EventLoop để chờ handshake sẽ gây deadlock hoặc tăng tail latency nghiêm trọng.

## 13. Những cấu hình có vẻ đúng nhưng chưa bảo vệ danh tính

### Sai lầm A: tạo handler không truyền peerHost

~~~java
// Thiếu expected peer host/port:
SslHandler handler = sslContext.newHandler(channel.alloc());

// Sau đó chỉ dựa vào handshakeFuture success.
~~~

Nếu không gắn thông tin hostname kỳ vọng vào engine và không cấu hình endpoint identification phù hợp, client có thể kiểm tra chain nhưng **không có căn cứ kiểm tra danh tính server theo hostname**. Một số provider có thể báo lỗi khi thiếu peerHost; không dựa vào hành vi tình cờ của một implementation làm chính sách bảo mật.

**Đúng:** truyền tên endpoint kỳ vọng vào overload nhận **peerHost, peerPort**, bật endpoint identification trước handshake và test mismatch.

### Sai lầm B: chỉ gửi SNI

~~~java
SSLParameters params = engine.getSSLParameters();
params.setServerNames(Collections.singletonList(
    new SNIHostName("api.example.com")));
engine.setSSLParameters(params);
// Thiếu setEndpointIdentificationAlgorithm("HTTPS").
~~~

SNI giúp server chọn certificate; không buộc client kiểm tra nó. Một server có thể trả certificate cho tên khác; nếu chain được tin và không có hostname verification, handshake vẫn có thể thành công.

### Sai lầm C: hostname từ certificate hoặc HTTP Host do peer đưa ra

~~~text
Không làm:
  receivedCert.getSubjectCN() -> expectedHost
  serverResponse.header("Host") -> expectedHost
  reverseDns(serverIp) -> expectedHost

Cần làm:
  configuredServiceAuthority -> expectedHost
  trusted URL authority       -> expectedHost
  authenticated service discovery -> expectedHost
~~~

Nếu client lấy tên kỳ vọng từ certificate đang được kiểm tra, phép so khớp tự chứng minh chính nó và trở nên vô nghĩa. Tên kỳ vọng phải có nguồn độc lập.

### Sai lầm D: tắt hostname verification khi dùng internal CA

TLS nội bộ thường vẫn cần:
- CA nội bộ được quản trị.
- SAN DNS đúng service name.
- Client bật endpoint identification.
- Kiểm thử rotation, SAN, expiry và certificate chain.
- Chính sách rõ cho service discovery/sidecar/proxy.

Không phải vì kết nối chạy trong private network mà việc nhận diện sai server trở nên an toàn.

### Sai lầm E: bỏ qua handshake failure rồi retry theo đường không an toàn

~~~text
TLS failure: No subject alternative DNS name matching api.example.com
    |
    +-- SAI: retry với trust-all
    +-- SAI: retry khi endpoint identification bị tắt
    +-- SAI: fallback từ TLS sang plaintext
    |
    +-- ĐÚNG: fail request, close Channel,
              ghi metric/diagnostics an toàn và sửa cert/config
~~~

Retry trên một endpoint **khác** vẫn phải bảo toàn expected service identity. Nếu DNS trả nhiều IP, mọi TLS connection tới các IP đó đều phải trình bày chứng chỉ hợp lệ cho hostname kỳ vọng.

## 14. Phân biệt lỗi handshake, hostname, trust và TLS protocol

Một lỗi kết nối TLS có nhiều nguyên nhân. Không phải trường hợp nào có **SSLHandshakeException** cũng là hostname mismatch.

| Dấu hiệu | Nguyên nhân có thể | Bước chẩn đoán |
| --- | --- | --- |
| Handshake future failure, certificate path error | CA không được tin cậy, chain thiếu, cert hết hạn | Kiểm tra truststore, chain và validity |
| Handshake future failure, name mismatch | SAN thiếu hoặc khác expectedHost | Kiểm tra expectedHost, SAN DNS/IP và SNI |
| TLS alert handshake_failure | Không tìm được cipher/protocol phù hợp hoặc server policy | Kiểm tra TLS versions/ciphers/client auth |
| No valid SNI virtual host | Server chọn cert sai hoặc route SNI sai | So sánh SNI, DNS routing và LB config |
| Handshake timeout | Server chậm, firewall, packet loss, DoS | Kiểm tra network, latency, timeout/connection limits |
| Client không tin chứng chỉ mới sau rotation | CA/chain chưa được rollout | Đồng bộ trust anchors và certificate rotation |
| Chỉ fail khi connect qua IP | PeerHost bị đổi sang IP hoặc thiếu IP SAN | Tách TCP address và TLS expected identity |
| Fail khi đổi JDK/OpenSSL provider | Khác policy SAN/IDN/wildcard/config | Chạy test matrix theo provider/version |

**Cách lấy lỗi:** Dùng **SslHandler.handshakeFuture().cause()**, và nếu cần duyệt chuỗi cause để phân loại rộng **SSLHandshakeException**, **CertificateException**, hostname mismatch do verifier hoặc timeout. Thông điệp lỗi cụ thể phụ thuộc JVM, TLS provider và phiên bản; không parse một chuỗi duy nhất làm logic security.

~~~java
tls.handshakeFuture().addListener(future -> {
    if (future.isSuccess()) {
        // Tại đây engine đã được cấu hình verify hostname trước handshake.
        onTlsReady(channel);
        return;
    }

    Throwable cause = future.cause();
    String kind =
        cause == null ? "unknown" : cause.getClass().getSimpleName();

    // Không log raw secrets, truststore passwords, request bodies...
    logger.warn("TLS handshake rejected: peer={}, type={}",
        expectedHost, kind);

    failPendingRequests(cause);
    channel.close();
});
~~~

**onTlsReady**, **failPendingRequests** và **logger** là thành phần ứng dụng trong đoạn pseudocode handler, không phải API có sẵn của Netty. **Không log khóa bí mật hoặc nội dung chứng chỉ/private key** để debug. Trong hệ thống nhiều request đang pending, thao tác fail phải idempotent; không giữ Channel/Promise reference sau khi đóng.

### TLS failure không phải HTTP 400/500

TLS handshake xảy ra **trước HTTP application data**. Nếu hostname validation fail, không cố gửi HTTP request rồi chờ HTTP response. Client nên trả một lỗi **TLS identity verification** cho caller, kèm mã phân loại an toàn, chứ không diễn giải thành HTTP status do server trả về.

## 15. Session resumption và connection reuse

Khi kết nối được tái sử dụng qua pooling hoặc TLS session resumption, client vẫn phải ràng buộc session với đúng **peer identity** và trust policy.

### Connection pooling

Một Channel đã xác minh **api.example.com** không tự động được coi là Channel hợp lệ cho **other.example.com**. Với HTTP/1.1, connection pool thường được phân vùng theo scheme/host/port và chính sách trust/authentication. Nếu một proxy hoặc client dùng connection coalescing, cần có điều kiện rõ ràng để xác minh certificate bao phủ mọi authority có liên quan.

Không chuyển một request có Host/authority khác lên connection đã xác minh cho hostname cũ mà không hiểu protocol semantics và security boundary.

### TLS session resumption

TLS có thể tái sử dụng state từ handshake trước, nhưng **session cache không cho phép client bỏ qua ràng buộc endpoint identity**. Sử dụng peerHost đúng và cùng cấu hình trust/verification cho các kết nối, để provider xử lý resumption nhất quán với chính sách TLS.

Khi thay certificate hoặc trust anchors:
- Tính toán ảnh hưởng của active connections đang mở.
- Xác định thời điểm các kết nối mới dùng context mới.
- Kiểm thử hostname mismatch với **full handshake và resumed session** nếu provider hỗ trợ.
- Không giả định thay đổi truststore sẽ lập tức re-validate mọi connection đã thiết lập.

### Certificate rotation

Một cert mới phải bao phủ **cùng expectedHost** hoặc một tên mới được client cấu hình hợp lệ. Nếu service chuyển sang tên miền khác, thay đổi cả certificate SAN, SNI/authority, DNS/service discovery và policy, không dùng hostname verifier bypass trong giai đoạn chuyển đổi.

## 16. Proxy, load balancer và service mesh

TLS có thể kết thúc ở nhiều điểm, mỗi điểm có một mục tiêu xác minh riêng.

### HTTPS qua HTTP CONNECT proxy

~~~text
Client                  HTTP proxy                 Origin server
  |-- TCP connect ---------->|                           |
  |-- CONNECT api:443 ------>|                           |
  |<--- 200 Tunnel ----------|                           |
  |======== TLS through proxy ==========================>|
  | SNI=api.example.com / verify cert for api.example.com|
  |================ encrypted application data =========>|
~~~

Sau khi CONNECT tunnel được thiết lập, TLS client cần xác minh **origin server name**, không phải tên DNS hoặc IP của proxy. Nếu tự kết nối proxy bằng TLS (HTTPS proxy), đó là **một TLS layer riêng** cần xác minh **proxy identity**, rồi mới thiết lập tunnel và **origin TLS** bên trong.

Đừng đưa **proxy hostname** vào peerHost của origin SslHandler chỉ vì TCP socket đang trỏ tới proxy.

### Load balancer TLS termination

Khi TLS được terminate ở LB, client xác minh **certificate của LB cho public service name**. Phần kết nối LB → backend có thể cần TLS và một identity policy khác, độc lập với client. Một kết nối client → LB được xác minh không tự chứng minh backend riêng lẻ có identity đúng.

### Service mesh hoặc sidecar

Nếu sidecar xử lý TLS thay ứng dụng, điều cần kiểm tra là **điểm cuối nào thực hiện identity verification** và identity gì được xác minh (DNS SAN, URI SAN, SPIFFE ID...). Không mặc định SSLParameters HTTPS thích hợp cho một mesh dùng URI identity. Mỗi lớp phải tuân theo protocol identity specification của chính nó.

## 17. Mọi request phải đi qua cấu hình TLS đã xác minh

Một ứng dụng có thể có nhiều code path: HTTP request bình thường, WebSocket Upgrade, TCP custom protocol, kết nối database, gRPC, health check hoặc long-lived push. Nếu mỗi path tạo SslHandler theo một cách khác, rất dễ có đường bị tắt hostname verification.

### Factory chung cho kết nối theo DNS name

~~~java
import io.netty.buffer.ByteBufAllocator;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SNIHostName;
import java.util.Collections;

final class VerifiedTlsHandlers {
    private VerifiedTlsHandlers() {
    }

    static SslHandler forDns(
            SslContext context,
            ByteBufAllocator allocator,
            String expectedDnsHost,
            int port) {

        if (expectedDnsHost == null ||
                expectedDnsHost.isEmpty() ||
                port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid TLS target");
        }

        // expectedDnsHost phải đã được chuẩn hóa và kiểm tra là DNS name
        // bởi service config/URL parser có policy rõ ràng.
        SslHandler handler =
            context.newHandler(allocator, expectedDnsHost, port);

        SSLParameters parameters =
            handler.engine().getSSLParameters();
        parameters.setEndpointIdentificationAlgorithm("HTTPS");
        parameters.setServerNames(
            Collections.singletonList(new SNIHostName(expectedDnsHost)));
        handler.engine().setSSLParameters(parameters);

        return handler;
    }
}
~~~

**Đây là factory dành cho DNS name**, không nhận IP literal hoặc URI đầy đủ. URL parser ứng dụng phải tách scheme/host/port, validate domain, xử lý IDNA/A-label, ngăn user-controlled hostname tùy tiện trong các tác vụ SSRF-sensitive và giữ expected authority đáng tin. Đừng truyền nguyên "https://api.example.com/path" làm peerHost.

### Kiểm tra bất biến trước khi gắn vào pipeline

~~~java
SslHandler tls = VerifiedTlsHandlers.forDns(
    sslContext, channel.alloc(), "api.example.com", 443);

if (!"HTTPS".equals(
        tls.engine().getSSLParameters()
            .getEndpointIdentificationAlgorithm())) {
    throw new IllegalStateException("Hostname verification not configured");
}

channel.pipeline().addFirst("tls", tls);
~~~

Assertion trên giúp bắt lỗi cấu hình, nhưng **không thay thế handshake mismatch test**: nó chỉ xác nhận một tham số đã được set, chưa chứng minh provider thực sự validate SAN trong mọi tình huống.

## 18. HTTP, WebSocket, gRPC và custom TCP: cùng một nguyên tắc

Hostname verification là nhiệm vụ của **TLS client endpoint**, không gắn riêng với một loại application codec. Dù sau handshake bạn dùng HTTP/1.1, HTTP/2, WebSocket hay giao thức nhị phân riêng, **danh tính peer vẫn phải được xác minh trước khi gửi application data nhạy cảm**.

| Giao thức phía trên TLS | Điểm xác minh hostname |
| --- | --- |
| HTTPS/HTTP/1.1 | SslHandler đứng trước HttpClientCodec |
| HTTP/2 qua TLS | SslHandler xác minh hostname; ALPN chọn HTTP/2 sau/đồng thời handshake |
| WebSocket bảo mật (wss://) | TLS xác minh hostname trước khi gửi HTTP Upgrade |
| Custom TCP protocol | SslHandler trước frame decoder/encoder và application handler |
| gRPC trên Netty | TLS transport phải xác minh authority đích theo policy gRPC/client |
| Database driver qua Netty | TLS endpoint verification theo service name do cấu hình xác định |

### Ví dụ wss://

Giả sử client muốn kết nối **wss://chat.example.com/ws**:
1. URL được parse thành scheme=wss, DNS host=chat.example.com, port mặc định=443.
2. Tạo SslHandler với **peerHost=chat.example.com**.
3. Bật **HTTPS endpoint identification** và SNI=chat.example.com trước handshake.
4. Sau khi TLS thành công, gửi HTTP Upgrade qua TLS.
5. Chỉ sau 101 Switching Protocols mới gửi WebSocket Text/Binary frames.

**WebSocket handshake thành công không tự chứng minh hostname đã được kiểm tra** nếu TLS client được tạo sai. HTTP response 101 chỉ chứng minh đã chuyển giao thức với peer đang giao tiếp, không thay cho server identity validation.

### ALPN không phải hostname verification

**Application-Layer Protocol Negotiation (ALPN)** cho client/server thống nhất giao thức như h2 hoặc http/1.1 trong TLS. ALPN không xác minh DNS SAN và không thể thay thế TrustManager/HTTPS endpoint identification. Một client có thể chọn đúng ALPN h2 với một server **sai hostname** nếu không bật endpoint check.

## 19. IPv6, IDN, trailing dot và chuẩn hóa hostname

Tên được chuyển vào peerHost cần là **identity đã được chuẩn hóa và kiểm tra**, không chỉ một chuỗi tự do. Những edge cases cần test:

| Input trong URL/config | Identity cần xử lý |
| --- | --- |
| api.example.com | DNS name nguyên vẹn |
| API.EXAMPLE.COM | DNS case normalization theo verifier |
| api.example.com. | DNS trailing dot: policy nhất quán, test provider |
| Unicode IDN | Chuyển sang A-label theo IDNA được chấp nhận |
| 192.0.2.10 | IP literal; certificate cần IP SAN |
| [2001:db8::10] | IPv6 URL literal; engine dùng IP literal không kèm dấu ngoặc URL |
| https://api.example.com:443/path | Parse URL lấy **host**, không truyền nguyên URL cho peerHost |
| user-controlled host | Chỉ cho phép theo chính sách outbound/SSRF, không tin tùy ý |

Đặc biệt với **IPv6**:
- Dấu **[ ]** là cú pháp dùng trong URL authority để phân biệt dấu hai chấm của IP với port.
- Không đưa nguyên chuỗi URL authority có dấu ngoặc hoặc port vào TLS peerHost nếu API yêu cầu hostname/IP.
- iPAddress SAN của IPv6 phải khớp địa chỉ IP theo cách verifier/PKIX triển khai; không lấy DNS SAN với chuỗi biểu diễn IPv6 làm thay thế.
- Không tạo SNIHostName từ IPv6 literal.

Đừng tự normalize bằng một regex ngắn hoặc một chuỗi các replace() không được kiểm thử. Tên quốc tế hóa và wildcard có quy tắc security tinh tế; sử dụng parser và hostname verifier đáng tin cậy, viết test cho canonicalization.

### Hostname lấy từ người dùng và SSRF

Nếu client cho phép người dùng nhập URL đích:
- Validate scheme bắt buộc TLS khi nghiệp vụ yêu cầu.
- Có allowlist host/domain/port hoặc quy tắc egress đáng tin.
- Kiểm tra cả kết quả DNS/IP route và kết nối cuối, tránh DNS rebinding/redirect sang internal network nếu đó là ranh giới an toàn.
- Sau redirect, expectedHost phải được xác định lại từ **đích redirect đã được chấp nhận**, không dùng cert Subject tự chọn.
- Không tắt TLS verification để xử lý host động.
- Tách **authorization để gọi một host** khỏi **xác minh TLS identity của host đó**; hai vấn đề bổ sung cho nhau.

## 20. Mutual TLS (mTLS) không bỏ qua hostname phía client

Trong mTLS, **hai phía đều dùng chứng chỉ**. Nhưng hai bước xác minh vẫn độc lập:

~~~text
Server certificate
    -> Client kiểm tra trust chain
    -> Client kiểm tra DNS/IP SAN của server theo expectedHost

Client certificate
    -> Server kiểm tra trust chain và identity/policy của client
    -> Server quyết định quyền truy cập client
~~~

Một Netty client có thể cấu hình thêm **keyManager(clientCert, clientKey)** để cung cấp chứng chỉ client nếu server yêu cầu:

~~~java
SslContext context = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .keyManager(clientCertificateFile, clientPrivateKeyFile)
    .trustManager(approvedServerCaFile)
    .build();

// Vẫn cần peerHost + HTTPS endpoint identification
// khi tạo SslHandler để xác minh SERVER.
~~~

Các biến File trong đoạn code là cấu hình của ứng dụng, không phải tên API mặc định. Không dùng client certificate làm bằng chứng rằng server identity đúng. Ngay cả khi server chấp nhận mTLS client certificate, client vẫn có thể kết nối nhầm server nếu bỏ hostname verification.

Với hệ thống dùng URI SAN/SPIFFE thay vì DNS/IP, cần thiết kế identity verifier phù hợp với chuẩn của mesh; **thuật toán HTTPS hostname check không tự xác minh URI SAN theo SPIFFE policy**.

## 21. Test matrix cần chạy trước khi release

Một bộ test có giá trị phải chứa **positive case, trust failure và identity failure độc lập**.

| ID | Test | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Chain trusted + DNS SAN đúng | Thành công |
| T02 | Chain trusted + DNS SAN sai | **Hostname verification fail** |
| T03 | DNS SAN đúng + CA không được tin | Chain validation fail |
| T04 | Cert hết hạn nhưng DNS SAN đúng | Fail |
| T05 | Cert còn hạn nhưng not-yet-valid | Fail |
| T06 | DNS-only cert, expected IP literal | Fail nếu không có iPAddress SAN |
| T07 | IP SAN đúng, expected IP literal | Thành công nếu chain được tin |
| T08 | DNS SAN đúng, connect tới IP khác do routing | Chỉ success nếu server tại IP đó đưa đúng cert cho DNS |
| T09 | Wildcard đúng một nhãn | Theo verifier/provider policy |
| T10 | Wildcard cố phủ hai nhãn hoặc apex | Fail |
| T11 | SNI trùng expectedHost, server trả cert sai | Fail |
| T12 | Trust-all bị cấu hình nhầm | Static/security test phải bắt; không deploy |
| T13 | Chỉ cấu hình SNI, thiếu endpoint identification | Test policy phải fail |
| T14 | Không truyền peerHost vào SSL handler | Test policy phải fail |
| T15 | Handshake timeout/peer không trả TLS records | Future failure; Channel close; cleanup |
| T16 | Connect TCP thành công, TLS tên sai | Không gửi application request |
| T17 | Nhiều Channel đồng thời | Không chia sẻ SSLEngine/SslHandler giữa Channels |
| T18 | Đổi từ JDK sang OpenSSL provider | Có lại T01–T16 trên đúng provider/version |
| T19 | Certificate rotation | Kết nối mới dùng trust config hợp lệ, tên vẫn đúng |
| T20 | Redirect hoặc proxy CONNECT | Xác minh đúng origin hostname theo mỗi hop |

### Có thể thêm test bất biến của engine

~~~java
SslHandler tls = VerifiedTlsHandlers.forDns(
    context, allocator, "service.example.test", 443);

assertEquals("service.example.test", tls.engine().getPeerHost());
assertEquals("HTTPS",
    tls.engine().getSSLParameters()
        .getEndpointIdentificationAlgorithm());
~~~

Đây là test cấu hình hữu ích nhưng chỉ đóng vai trò **defense in depth**. Nó không thể thay thế test TLS handshake T01/T02 với certificate được tin cậy và tên sai/đúng.

### Không kiểm tra hostname bằng điều kiện isSuccess đơn thuần

Một test có dạng “SslHandler.handshakeFuture thành công với chứng chỉ được tin” có thể pass dù endpoint identification bị tắt. Hãy kiểm tra trường hợp cert **được trust nhưng tên sai** và assertion bắt buộc fail. Đây là regression test quan trọng nhất của bài.

## 22. Runbook khi hostname verification thất bại

Khi production TLS client báo sai tên máy chủ, không phản ứng bằng cách tắt kiểm tra. Hãy điều tra có thứ tự:

1. **Xác định expectedHost** mà client truyền vào SslContext.newHandler. Đó có phải DNS service name theo cấu hình không?
2. **Xác định transport target:** DNS/IP nào được chọn, có proxy CONNECT, sidecar hoặc load balancer ở giữa không?
3. **Xác nhận SNI:** client có gửi đúng DNS name khi server dùng virtual hosting không?
4. **Kiểm tra certificate chain server đang phục vụ** ở endpoint và thời điểm lỗi; một LB instance có thể còn cert cũ.
5. **Xem SAN DNS/IP:** tên dự kiến xuất hiện trong certificate và đúng type SAN không?
6. **Kiểm tra truststore:** chain có dẫn tới trust anchor cho phép không, chứng chỉ còn hạn không?
7. **Kiểm tra SSLParameters trước handshake:** endpoint identification có được bật không?
8. **Kiểm tra provider:** JDK hay OpenSSL, Netty/JDK version nào, T01/T02 có PASS không?
9. **Xác minh deploy:** server/proxy có trả certificates khác nhau tùy SNI, port, IP hoặc thời điểm không?
10. **Sửa cert/config/route**, test lại cả trường hợp đúng tên lẫn sai tên; không bypass.

### Kiểm tra endpoint bằng OpenSSL từ terminal

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error
~~~

Tùy shell, cần viết một dòng hoặc dùng cú pháp nối dòng tương ứng. Lệnh trên kết nối TLS, gửi SNI, yêu cầu OpenSSL kiểm tra hostname và trả lỗi khi certificate verification thất bại.

**Đây chỉ là công cụ chẩn đoán**. Truststore, chain handling và provider của OpenSSL CLI có thể khác JVM. OpenSSL thành công không chứng minh SSLEngine trong ứng dụng **đã bật endpoint verification**. Nếu OpenSSL fail nhưng Netty success, cần xem cả trust policy và khả năng hostname verification bị tắt.

### Xem SAN trên certificate file

~~~bash
openssl x509 -in server-cert.pem -noout -text
~~~

Quan sát **X509v3 Subject Alternative Name** và so với expected DNS/IP identity, không chỉ Subject CN. Với SNI, một endpoint có thể trả nhiều certificates tùy DNS name của ClientHello.

### JSSE debug trong môi trường kiểm soát

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djava.security.debug=certpath
~~~

Debug TLS có thể tạo nhiều log và tiết lộ metadata nhạy cảm về peer/certificates. Chỉ bật có kiểm soát, giới hạn thời gian và bảo vệ nơi lưu log. Không dùng chế độ này làm log mặc định cho hàng nghìn Channel.

## 23. Monitoring, cảnh báo và recovery policy

| Metric / trường log | Ý nghĩa |
| --- | --- |
| **tls_handshake_success_total** | Số kết nối TLS thành công |
| **tls_handshake_failure_total** | Handshake thất bại, phân loại nguyên nhân |
| **tls_identity_mismatch_total** | DNS/IP SAN mismatch đã xác định |
| **tls_untrusted_certificate_total** | Chain không tin cậy |
| **tls_handshake_timeout_total** | Handshake vượt deadline |
| **tls_peer_host** | Tên expectedHost chuẩn hóa (chú ý cardinality) |
| **tls_provider** | JDK hoặc OpenSSL |
| **tls_protocol_version** | TLSv1.2/TLSv1.3 theo policy |
| **tls_handshake_duration_ms** | Độ trễ handshake |
| **tls_client_pending_requests** | Request/Promise đang đợi TLS/app ready |
| **tls_connection_close_reason** | Cleanup bình thường, identity fail, timeout... |

Không đưa host do người dùng tùy ý nhập trực tiếp vào nhãn metric có cardinality vô hạn. Dùng service ID/route đã định nghĩa hoặc log có giới hạn cho peer name. Không ghi private key, password truststore hoặc payload ứng dụng.

### Phản ứng khi lỗi xác minh

~~~text
hostname mismatch / untrusted chain
        |
        v
mark handshake failure
        |
        +--> Fail pending application requests
        +--> Release queued ByteBuf / reservations
        +--> Cancel timers, close Channel
        +--> Increment appropriate metrics
        +--> Alert certificate/config owner nếu vượt ngưỡng
        |
        X KHÔNG tự retry bằng trust-all hoặc plaintext
~~~

Nếu retry do lỗi mạng tạm thời, mỗi attempt phải **giữ nguyên yêu cầu security**: expectedHost, endpoint verification, trust policy và TLS versions. Thay IP backend có thể hợp lệ khi chứng chỉ vẫn khớp DNS service; thay expectedHost sang tên bất kỳ để qua kiểm tra là sai.

### Số kết nối đồng thời

Handshake có thể tốn CPU, memory và native/OpenSSL resources. Giới hạn connection attempts, pending handshake count, handshake timeout, bounded queues. Đừng chạy synchronous certificate parsing/truststore reload trên EventLoop cho từng connection.

## 24. Các trường hợp đặc biệt không được bỏ sót

### Certificate đã được pin nhưng tên sai

Certificate được pin có thể dùng lại cho nhiều dịch vụ khác nhau. Nếu policy cần endpoint identity cụ thể, hãy kiểm tra SAN/hostname **bên cạnh** pinning. Certificate/public-key pinning không tự thay thế hostname-based service authorization.

### Chứng chỉ wildcard

Dựa vào hostname verifier của TLS provider để quyết định matching; không tự dùng String.endsWith(). Test apex domain, multi-level subdomain và những tên trông gần giống.

### Tên riêng trong Kubernetes

Client có thể gọi service bằng FQDN như **orders.ns.svc.cluster.local**, tên ngắn **orders** hoặc tên do service discovery rewrite. Certificate phải có SAN tương ứng với **tên client thực sự xác minh**, không chỉ pod hostname. Chỉ định service identity nhất quán giữa DNS, cert issuance và client config.

### SNI không được gửi vì target là IP

Virtual-hosting server có thể trả default certificate khi ClientHello không có SNI. Nếu expected identity là IP, cert cần IP SAN phù hợp; nếu expected identity là DNS dù TCP connect theo IP, tạo client SslHandler bằng tên DNS đó. Không ép SNIHostName(IP).

### Cert đúng SAN nhưng sai CA

Hostname match không chứng minh CA đáng tin. Client vẫn phải validate chain, validity, usage và trust policy. Không dùng hostname verifier viết tay để bỏ qua xác minh certificate chain.

### Cert đúng CA nhưng sai SAN

Đây là negative test cốt lõi. Nếu client chấp nhận, điều tra endpoint identification đã bật chưa, peerHost có đúng không và provider có áp dụng thuật toán đó không.

### Revocation và certificate policy

Hostname verification **không** tự chứng minh chứng chỉ chưa bị thu hồi. Với hệ thống yêu cầu assurance cao, thiết kế thêm revocation policy (OCSP/CRL), trust anchor management, key usage/EKU và certificate rotation theo tổ chức. Không đồng nhất SAN check với toàn bộ X.509 validation.

## 25. Checklist trước khi đưa Netty TLS client vào production

1. Có **expected hostname/IP identity** từ cấu hình/URL đáng tin và được kiểm soát không?
2. SslContext dùng TrustManager hợp lệ, không dùng InsecureTrustManagerFactory không?
3. Có truyền **peerHost + peerPort** khi tạo client SslHandler không?
4. Có bật **SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")** hoặc cơ chế provider tương đương không?
5. Tham số này được set **trước handshake** chứ?
6. Với DNS virtual hosting, SNI dùng cùng expected DNS host không?
7. Với IP literal, có kiểm **iPAddress SAN** và không ép SNIHostName(IP) không?
8. Có tránh lấy expectedHost từ certificate hoặc response do server cung cấp không?
9. SslHandler đứng đúng vị trí trước application decoder không?
10. Application chỉ gửi request/secret sau handshakeFuture success với identity check đã bật không?
11. Có fail-closed khi hostname mismatch, trust failure hoặc handshake timeout không?
12. Không có fallback plaintext/trust-all/tắt hostname check khi retry không?
13. Có phân biệt TCP address và TLS identity khi connect theo IP hoặc proxy không?
14. Có test **trusted cert + wrong SAN** và **trusted cert + matching SAN** không?
15. Có test **untrusted CA + right SAN** để phân biệt path validation không?
16. Có test DNS wildcard, IDN, IPv4, IPv6 và SAN type khi ứng dụng hỗ trợ các dạng này không?
17. Có kiểm tra JDK/OpenSSL provider theo đúng Netty/JDK version sẽ deploy không?
18. Có xác định truststore/cert rotation và session resumption policy không?
19. Connection pool có phân vùng authority/trust policy, tránh reuse sang hostname khác không?
20. Có hủy pending Future/ByteBuf và đóng Channel khi handshake thất bại không?
21. Có handshake timeout, connection attempt quota và metrics theo loại lỗi không?
22. Nếu dùng mTLS, client có vẫn xác minh server identity độc lập với client certificate không?
23. Nếu dùng CONNECT proxy hoặc TLS sidecar, đã định nghĩa đúng identity cho mỗi TLS hop chưa?
24. Có thử nghiệm qua load balancer, SNI, TLS rotation và retry/failover thực tế không?
25. Khi thất bại, runbook hướng tới sửa certificate/route/trust policy thay vì tắt verification không?

## 26. Bài tập và câu hỏi tự đánh giá

1. Vì sao một TLS handshake thành công với certificate do public CA ký chưa đủ chứng minh server là **api.example.com**?
2. Cert có SAN **DNS:service-a.example.test**. Client gọi **service-b.example.test** và đã tin CA đó. Kết quả hostname verification phải là gì?
3. Phân biệt **TrustManager** và **endpoint identification** của SSLParameters.
4. SNI cho server biết điều gì? Vì sao nó không thay thế hostname verification?
5. TCP client connect tới IP 203.0.113.10 nhưng certificate chứa DNS:api.example.com. Hãy mô tả giá trị đúng cho transport target, peerHost, SNI và Host header.
6. Nếu URL target là IP literal, certificate chỉ có DNS SAN ghi chuỗi giống IP, điều đó có đủ không?
7. Vì sao không dùng CN làm nguồn expectedHost?
8. Với client dùng **SslContextBuilder.forClient()**, làm sao chứng minh mismatch hostname thật sự bị từ chối thay vì chỉ kiểm tra truststore?
9. Vì sao **newHandler(alloc)** có thể thiếu thông tin quan trọng so với **newHandler(alloc, peerHost, port)**?
10. Nêu thời điểm chính xác cần gọi **setEndpointIdentificationAlgorithm("HTTPS")**.
11. Vì sao gọi **handshakeFuture.sync()** trong channelActive có thể làm EventLoop bị kẹt?
12. Nếu SNI gửi đúng nhưng server trả default cert cho host khác, client phải làm gì?
13. Có thể giữ nguyên hostname verification khi service discovery trả IP khác mỗi lần không?
14. Vì sao DNS round-robin hoặc proxy không biện minh cho kiểm tra tên theo IP vật lý?
15. Khi dùng mTLS, client có thể bỏ qua xác minh server vì server đã yêu cầu client certificate không?
16. Làm sao tạo test chứng chỉ đúng SAN, sai SAN nhưng **cùng chain trust**?
17. Nếu client đổi từ SslProvider.JDK sang OpenSSL, regression tests cần chạy lại những case nào?
18. HTTP CONNECT proxy và HTTPS proxy khác nhau thế nào về TLS peer identity?
19. Nếu pool đã verify api.example.com, có thể gửi request đến other.example.com trên Channel đó mà không kiểm tra gì thêm không?
20. Khi hostname validation fail, nên log gì, ghi metric gì và cleanup gì?
21. Nếu ứng dụng retry mismatch bằng InsecureTrustManagerFactory, bảo đảm bảo mật nào bị phá?
22. Nếu certificate đã được pin nhưng không có SAN cho service mong muốn, client cần làm gì?
23. Nếu truststore reload sau khi Channel đã tạo, các Channel cũ có tự kiểm tra lại certificate không?
24. Hostname verification có thay thế revocation checking hoặc authorization không?
25. Hãy lập ma trận thử nghiệm: success, wrong SAN, untrusted CA, IP SAN, wildcard, wrong SNI cert, timeout, rotation.

### Đáp án định hướng

- **Câu 1–3:** TLS có thể mã hóa và tin một CA nhưng vẫn nhầm server; endpoint identification là kiểm tra identity riêng.
- **Câu 4–7:** SNI là tín hiệu lựa chọn virtual host; SAN DNS/IP mới là dữ liệu danh tính được verifier kiểm tra.
- **Câu 8–12:** Cần positive và negative handshake tests; cấu hình peerHost và HTTPS algorithm trước handshake.
- **Câu 13–19:** Transport route, pooling, proxy và mTLS không được làm thay đổi identity cần xác minh một cách ngầm định.
- **Câu 20–25:** Phải fail closed, quản lý pending resources và chạy các test theo provider/version; không dùng trust-all làm đường thoát.

## 27. Tài liệu tham khảo và tổng kết

- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): nhận diện dịch vụ, DNS reference identity, chứng chỉ và name matching.
- [RFC 5280 — Internet X.509 PKI Certificate Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate path, SAN và X.509 validation.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066): Server Name Indication (SNI).
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshake và authentication.
- [Oracle JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): SSLEngine, TrustManager và endpoint identification.
- [Java 17 — SSLParameters](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLParameters.html): setEndpointIdentificationAlgorithm và setServerNames.
- [Java 17 — SNIHostName](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SNIHostName.html): DNS hostname cho SNI.
- [Netty 4.1 — SslContext](https://netty.io/4.1/api/io/netty/handler/ssl/SslContext.html): tạo SslHandler có peerHost/peerPort.
- [Netty 4.1 — SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html): cấu hình client trust manager và SSL provider.
- [Netty 4.1 — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html): TLS handshakeFuture, timeout và ChannelPipeline.
- [Netty 4.1 — LocalChannel](https://netty.io/4.1/api/io/netty/channel/local/LocalChannel.html): local transport phục vụ integration test trong cùng JVM.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership và release ByteBuf khi xử lý bất đồng bộ.

**Giới hạn ví dụ:** Các đoạn code dùng API Netty **4.1.x**, JDK SSLEngine, Java 8+ và JUnit Jupiter. Certificate fixture có SAN cần được tạo phù hợp, test có timeout để không treo. Chưa chạy Gradle hoặc thực thi tests trong bước viết Markdown này; khi áp dụng phải kiểm tra đúng phiên bản Netty/JDK/provider, kết nối đến service thật và chạy vòng kiểm thử/Content QA chuyên môn riêng.

**Ghi nhớ:** Xác minh hostname là bước **gắn certificate được tin cậy với tên dịch vụ client thực sự muốn kết nối**. Không đánh đồng mã hóa TLS, PKIX trust chain, SNI và hostname verification. Trong Netty, hãy tạo **SslHandler với peerHost/peerPort chính xác**, cấu hình **SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")** trước handshake khi dùng JSSE, gửi SNI DNS thích hợp và chỉ phát application data sau **handshakeFuture success**. Khi sai tên hoặc trust failure, **fail closed**: hủy pending requests, release resources và đóng Channel. Negative test quan trọng nhất là **chứng chỉ đã được trust nhưng DNS/IP name không khớp vẫn phải bị từ chối**.
