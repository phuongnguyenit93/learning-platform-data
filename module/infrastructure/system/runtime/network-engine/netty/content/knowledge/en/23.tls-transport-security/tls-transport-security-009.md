# ALPN và lựa chọn giao thức ứng dụng

## 1. Bối cảnh và mục tiêu học tập

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta xây dựng client/server bất đồng bộ bằng Netty, tổ chức `EventLoop`, `Channel` và `ChannelPipeline`, triển khai codec TCP/UDP, quản lý `ByteBuf` và reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel`, đồng thời tránh chặn EventLoop. Khi một cổng TLS cần hỗ trợ **nhiều giao thức ứng dụng** như HTTP/2 và HTTP/1.1, server phải xác định sẽ dùng bộ codec nào **trước khi diễn giải các byte ứng dụng**.

Đó là nhiệm vụ của **ALPN (Application-Layer Protocol Negotiation)**, một TLS extension tiêu chuẩn hóa tại RFC 7301. Thay vì thử đoán giao thức từ nội dung byte hoặc luôn cấu hình một bộ codec duy nhất, client thông báo danh sách giao thức có thể dùng và server chọn một giao thức tương thích trong quá trình TLS handshake.

Sau bài học, người học có thể:

1. Giải thích ALPN thương lượng gì, hoạt động ở thời điểm nào và khác gì với phiên bản TLS.
2. Cấu hình `SslContextBuilder` với `ApplicationProtocolConfig`, hiểu ý nghĩa của danh sách `h2` và `http/1.1`.
3. Dùng `SslHandler` và `ApplicationProtocolNegotiationHandler` để cài **đúng pipeline** sau TLS handshake.
4. Phân biệt codec HTTP/1.1 với codec HTTP/2 và stream multiplexing.
5. Xử lý kết quả không có ALPN, giao thức lạ, TLS handshake lỗi và chính sách chỉ cho phép HTTP/2.
6. Kiểm thử lựa chọn giao thức, an toàn chứng chỉ, thứ tự dữ liệu và hiệu năng khi vận hành.

## 2. ALPN là gì, thương lượng ở tầng nào?

ALPN là một **TLS extension**, dùng để chọn *giao thức ứng dụng chạy bên trong kết nối TLS*. Ví dụ, cả hai phía cùng hỗ trợ HTTP/2 và HTTP/1.1:

- Client gửi danh sách các mã giao thức nó hỗ trợ, chẳng hạn `["h2", "http/1.1"]`.
- Server đối chiếu với danh sách giao thức đã cấu hình và chọn **một** giao thức được cả hai phía hỗ trợ, chẳng hạn `"h2"`.
- Sau khi TLS handshake thành công, **cả client và server** cần sử dụng handler phù hợp với kết quả được thương lượng.
- Một kết nối TLS đã chọn `"h2"` sẽ truyền HTTP/2 frames; kết nối chọn `"http/1.1"` sẽ truyền HTTP/1.1 messages.

ALPN **không** chọn phiên bản TLS (`TLSv1.3` hay `TLSv1.2`), không chọn cipher suite, không phát hành chứng chỉ và không tự cấu hình codec HTTP. Những công việc đó thuộc các bước/chính sách khác trong TLS và Netty.

### 2.1. Mã giao thức là chuỗi định danh chính xác

| ALPN protocol ID | Nghĩa | Hệ quả với Netty |
|---|---|---|
| `h2` | HTTP/2 qua TLS | Thêm HTTP/2 connection/frame codec, xử lý nhiều stream |
| `http/1.1` | HTTP/1.1 qua TLS | Thêm `HttpServerCodec` / `HttpClientCodec` và HTTP handler |
| `h3` | HTTP/3 qua QUIC | **Không phải** HTTP/3 chạy bên trong TCP/TLS với `SslHandler` |
| `h2c` | HTTP/2 không dùng TLS qua TCP | **Không phải ALPN ID cho HTTP/2 qua TLS** |

Tên `h2` và `http/1.1` phân biệt chữ hoa/chữ thường; không thay thế bằng `"HTTP2"`, `"HTTP/2"` hoặc tên tự đặt. Những giao thức ứng dụng khác có thể đăng ký protocol ID riêng, nhưng hai tên trên là trường hợp thực hành Netty phổ biến.

**Lưu ý:** `h3` cũng sử dụng ALPN, nhưng HTTP/3 được triển khai trên QUIC với mô hình transport/TLS riêng. Không thể thêm `"h3"` vào danh sách của `SslContext` TCP rồi kỳ vọng `Http2FrameCodec` hoặc `HttpServerCodec` xử lý được HTTP/3.

### 2.2. ALPN diễn ra lúc nào trong TLS handshake?

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty Server
    C->>S: TCP connect
    Note over C,S: Socket/Channel active; TLS chưa xong
    C->>S: ClientHello + ALPN ["h2", "http/1.1"]
    Note over S: Chọn h2 nếu cả hai hỗ trợ
    S-->>C: TLS handshake messages + lựa chọn h2
    Note over C,S: Chứng chỉ được kiểm tra và TLS handshake thành công
    Note over C: Cài HTTP/2 client pipeline
    Note over S: Cài HTTP/2 server pipeline
    C->>S: HTTP/2 connection preface / SETTINGS (qua TLS)
    S-->>C: HTTP/2 SETTINGS / response (qua TLS)
```

Ở TLS 1.2, kết quả ALPN được server truyền trong thông điệp ServerHello; ở TLS 1.3, lựa chọn nằm trong thông điệp EncryptedExtensions. Sơ đồ gộp những bước TLS khác để tập trung vào ALPN. Danh sách client đưa ra là tập các lựa chọn; server quyết định giao thức cuối cùng từ phần giao nhau theo chính sách của nó, không có quy tắc bắt buộc luôn lấy phần tử đầu tiên của client.

Sau TLS handshake, ALPN chỉ có **một giá trị cho toàn bộ kết nối TLS**. HTTP/2 có thể mang nhiều *stream* độc lập trên một kết nối, nhưng tất cả stream đó vẫn dùng giao thức ứng dụng đã chọn là `h2`. Không thương lượng lại ALPN cho từng HTTP request hoặc từng stream.

## 3. Vì sao phải chọn pipeline sau handshake?

Trong Netty, handler đọc dữ liệu inbound theo thứ tự từ đầu pipeline; outbound đi về phía đầu pipeline từ vị trí gọi ghi. TLS cần được xử lý **trước** bộ giải mã byte ứng dụng.

Nếu chưa biết ALPN đã chọn gì, ứng dụng không thể đặt cả `HttpServerCodec` và `Http2FrameCodec` theo chuỗi nối tiếp để cùng xử lý một kết nối: hai giao thức có định dạng wire không tương thích.

```text
TLS ciphertext từ TCP
        |
        v
   +-----------+
   | SslHandler|   giải mã TLS records
   +-----------+
        |
        v
   ApplicationProtocolNegotiationHandler
        |
        +--- ALPN "h2" ------> Http2FrameCodec
        |                           |
        |                           v
        |                    Http2MultiplexHandler
        |                           |
        |                           v
        |                    Per-stream handlers
        |
        +--- ALPN "http/1.1" -> HttpServerCodec
                                    |
                                    v
                              HttpObjectAggregator
                                    |
                                    v
                              HTTP/1.1 handlers
```

Với inbound, `SslHandler` phải đứng trước phần decoder plaintext. Với outbound, bytes do encoder ứng dụng tạo ra phải đi qua `SslHandler` để được mã hóa. Nếu handler tự gọi `ctx.write(...)` ở **phía trước** `SslHandler` và vô tình bỏ qua nó, ứng dụng có nguy cơ ghi dữ liệu sai đường đi; cần nắm rõ hướng lan truyền của outbound event.

Cần phân biệt hai ranh giới:

- **TLS handshake hoàn tất:** `SslHandler` đã xử lý TLS handshake; Netty biết kết quả ALPN (nếu có).
- **Application pipeline sẵn sàng:** logic thương lượng đã lắp codec tương ứng với giao thức đã chọn và handler ứng dụng có thể xử lý dữ liệu.

`channelActive()` chỉ báo kết nối transport hoạt động; nó **không đồng nghĩa** với hai mốc trên.

## 4. Các thành phần Netty liên quan tới ALPN

| Thành phần | Trách nhiệm |
|---|---|
| `SslContextBuilder` | Khởi tạo cấu hình TLS và truyền `ApplicationProtocolConfig` cho context |
| `ApplicationProtocolConfig` | Khai báo cơ chế ALPN, hành vi khi không chọn được giao thức, danh sách protocol ID |
| `ApplicationProtocolNames` | Cung cấp tên hằng như `HTTP_2` = `"h2"`, `HTTP_1_1` = `"http/1.1"` |
| `SslContext` | Chứa cấu hình TLS dùng chung cho nhiều kết nối |
| `SslHandler` | Thực hiện TLS handshake, mã hóa/giải mã cho **mỗi Channel** |
| `ApplicationProtocolNegotiationHandler` | Đợi kết quả TLS handshake rồi gọi `configurePipeline(ctx, protocol)` |
| `HttpServerCodec` / `HttpClientCodec` | Đọc/ghi HTTP/1.1 |
| `Http2FrameCodec` | Xử lý framing, trạng thái kết nối HTTP/2 |
| `Http2MultiplexHandler` | Cung cấp các child channel tương ứng với từng HTTP/2 stream |
| `Http2StreamFrameToHttpObjectCodec` | Tùy chọn adapter ánh xạ HTTP/2 stream frame thành HTTP object Netty |

`ApplicationProtocolNegotiationHandler` không tự hiểu nội dung nghiệp vụ, không có HTTP router và không tự thêm mọi handler cần thiết. Ứng dụng **phải viết** phương thức `configurePipeline(...)` để cài đúng bộ codec và handler phía sau TLS.

Một `SslContext` nên được tạo và tái sử dụng theo cấu hình server/client; một `SslHandler` cần được tạo mới **cho từng Channel**. Chia sẻ `SslHandler` giữa nhiều kết nối sẽ làm lẫn TLS state và vi phạm vòng đời handler.

## 5. Cấu hình SslContext có ALPN

Ví dụ dùng Netty 4.1, Java và TLS provider JDK. Trong môi trường thực tế, server phải có certificate chain và private key hợp lệ, client phải kiểm tra chuỗi tin cậy và hostname.

### 5.1. Khai báo ALPN protocol list

```java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;

ApplicationProtocolConfig alpnConfig = new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1
);
```

Ý nghĩa:

- `Protocol.ALPN`: dùng TLS extension ALPN.
- `NO_ADVERTISE`: hành vi chọn giao thức phía server khi không tìm thấy giá trị phù hợp; không quảng bá một giá trị giả như thể đã được hai bên thống nhất.
- `ACCEPT`: hành vi ở phía nhận kết quả được chọn khi phát hiện giao thức không mong đợi. Đây là một phần **chính sách xử lý thương lượng của TLS provider**, không có nghĩa handler ứng dụng được phép xử lý mọi protocol ID.
- `HTTP_2` và `HTTP_1_1`: danh sách giao thức **được hỗ trợ thực sự**. Phải có pipeline tương ứng với mỗi tên công bố.

Hai enum hành vi tồn tại vì Netty hỗ trợ nhiều TLS provider khác nhau, với khả năng xử lý ALPN khác nhau. `NO_ADVERTISE`/`ACCEPT` là cấu hình thường thấy trong các ví dụ hỗ trợ HTTP/2 của Netty; ứng dụng có chính sách nghiêm ngặt cần **kiểm chứng hành vi provider và trường hợp không có giao thức chung**, thay vì coi các enum này là chứng minh HTTP/2 chắc chắn được chọn.

### 5.2. Dựng context server

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

import java.io.File;

// Sử dụng lại alpnConfig đã xây dựng ở mục 5.1.

SslContext serverSslContext = SslContextBuilder
        .forServer(
                new File("/secure/tls/server-chain.pem"),
                new File("/secure/tls/server-key.pem"))
        .sslProvider(SslProvider.JDK)
        .protocols("TLSv1.3", "TLSv1.2")
        .applicationProtocolConfig(alpnConfig)
        .build();
```

`serverSslContext` nên được tạo tại bước khởi động dịch vụ và tái sử dụng cho các `Channel`. Khóa riêng phải được bảo vệ, không commit vào repository.

**Điều kiện tương thích:** ALPN phải được TLS provider và phiên bản runtime hỗ trợ. Với JDK provider, nên dùng một JDK hiện đại có JSSE ALPN; với native provider, phải kiểm tra hỗ trợ ALPN của bản OpenSSL/BoringSSL và thư viện native đang dùng. Chỉ có tên giao thức trong `ApplicationProtocolConfig` không có nghĩa môi trường đã sẵn sàng chạy HTTP/2.

HTTP/2 qua TLS còn có những yêu cầu về TLS protocol version/cipher suites và các quy tắc khác của HTTP/2. Thương lượng được `h2` là **điều kiện chọn protocol**, chưa đủ để chứng minh toàn bộ cấu hình HTTP/2 đạt yêu cầu.

### 5.3. Dựng context client

```java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslProvider;

SslContext clientSslContext = SslContextBuilder.forClient()
        .sslProvider(SslProvider.JDK)
        .applicationProtocolConfig(alpnConfig)
        .build();
```

Context client ở ví dụ dùng cấu hình trust mặc định của JDK. Trong hệ thống sử dụng CA nội bộ, cần chỉ định trust manager thích hợp và vẫn kiểm tra hostname. Mỗi Channel client tạo một `SslHandler` với hostname/port thực của peer, để có ngữ cảnh kiểm tra tên và SNI:

```java
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;

String host = "api.example.com";
int port = 443;

SslHandler ssl = clientSslContext.newHandler(
        channel.alloc(), host, port);

SSLParameters params = ssl.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(params);

ssl.setHandshakeTimeoutMillis(10_000);
channel.pipeline().addFirst("tls", ssl);
```

Ví dụ giả định `channel` đã tồn tại. Truyền `host`/`port` giúp engine có ngữ cảnh peer và có thể phát SNI; bật `HTTPS` endpoint identification là bước riêng để yêu cầu kiểm tra hostname với chứng chỉ server khi sử dụng JSSE. Không thay thế các bước này bằng trust manager chấp nhận mọi certificate.

## 6. Server: lắp pipeline theo giao thức được ALPN chọn

Đây là ví dụ server minh họa rõ cơ chế lựa chọn: nếu thương lượng `h2`, xây dựng HTTP/2 connection và stream pipeline; nếu thương lượng `http/1.1` hoặc chính sách cho phép fallback về HTTP/1.1, tạo HTTP/1.1 pipeline. Ví dụ có handler phản hồi đơn giản để dễ thấy đường đi.

### 6.1. Initializer và protocol switch

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

public final class AlpnServerInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext serverContext;

    public AlpnServerInitializer(SslContext serverContext) {
        this.serverContext = serverContext;
    }

    @Override
    protected void initChannel(SocketChannel channel) {
        ChannelPipeline pipeline = channel.pipeline();

        SslHandler tls = serverContext.newHandler(channel.alloc());
        tls.setHandshakeTimeoutMillis(10_000);
        pipeline.addLast("tls", tls);

        // Handler này đợi TLS handshake kết thúc, rồi lắp HTTP codec.
        pipeline.addLast("alpnSwitch",
                new ApplicationProtocolNegotiationHandler(
                        ApplicationProtocolNames.HTTP_1_1) {
                    @Override
                    protected void configurePipeline(
                            ChannelHandlerContext ctx, String protocol) {
                        ChannelPipeline p = ctx.pipeline();

                        if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                            installHttp2(p);
                            return;
                        }
                        if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                            installHttp1(p);
                            return;
                        }

                        throw new IllegalStateException(
                                "Unsupported ALPN protocol: " + protocol);
                    }
                });
    }

    private static void installHttp1(ChannelPipeline p) {
        p.addLast("http1Codec", new HttpServerCodec());
        p.addLast("http1Aggregator", new HttpObjectAggregator(65_536));
        p.addLast("http1App", new SimpleOkHandler());
    }

    private static void installHttp2(ChannelPipeline p) {
        p.addLast("http2FrameCodec",
                Http2FrameCodecBuilder.forServer().build());

        p.addLast("http2Multiplexer", new Http2MultiplexHandler(
                new ChannelInitializer<Http2StreamChannel>() {
                    @Override
                    protected void initChannel(Http2StreamChannel stream) {
                        ChannelPipeline sp = stream.pipeline();
                        sp.addLast("http2ToHttp",
                                new Http2StreamFrameToHttpObjectCodec(true));
                        sp.addLast("aggregator",
                                new HttpObjectAggregator(65_536));
                        sp.addLast("streamApp", new SimpleOkHandler());
                    }
                }));
    }
}
```

Ở nhánh HTTP/2:

- `Http2FrameCodecBuilder.forServer().build()` xử lý framing HTTP/2 ở mức connection.
- `Http2MultiplexHandler` đưa từng HTTP/2 stream lên một `Http2StreamChannel` để ứng dụng xử lý độc lập, trong khi vẫn chia sẻ kết nối TCP/TLS bên dưới.
- `Http2StreamFrameToHttpObjectCodec(true)` là adapter cho ví dụ đơn giản: chuyển request/response stream thành các HTTP object để tái sử dụng handler. Hệ thống hiệu năng cao có thể xử lý HTTP/2 frames trực tiếp mà không aggregate toàn bộ message.
- `HttpObjectAggregator(65_536)` đặt giới hạn gom body/HTTP object; đây là lựa chọn minh họa, phải điều chỉnh theo loại request và ngân sách bộ nhớ.

Ở nhánh HTTP/1.1:

- `HttpServerCodec` chịu trách nhiệm decode/encode HTTP/1.1.
- `HttpObjectAggregator` ghép request nếu ứng dụng muốn nhận `FullHttpRequest`.
- `SimpleOkHandler` xử lý `FullHttpRequest` và phản hồi.

### 6.2. Handler ứng dụng đơn giản

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpVersion;

import java.nio.charset.StandardCharsets;

final class SimpleOkHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {
        ByteBuf body = Unpooled.copiedBuffer(
                "ALPN-selected pipeline is ready", StandardCharsets.UTF_8);

        FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1, HttpResponseStatus.OK, body);

        response.headers().set(
                HttpHeaderNames.CONTENT_TYPE, "text/plain; charset=utf-8");
        response.headers().setInt(
                HttpHeaderNames.CONTENT_LENGTH, body.readableBytes());

        // Response đi qua HTTP/1.1 encoder hoặc HTTP/2 stream adapter,
        // rồi SslHandler mã hóa thành TLS records.
        ctx.writeAndFlush(response);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Production: log lỗi đã chuẩn hóa, giới hạn thông tin nhạy cảm.
        ctx.close();
    }
}
```

Mã này minh họa **sự chuyển đổi protocol và luồng dữ liệu**. Khi đưa vào production cần bổ sung quản lý HTTP/1.1 connection persistence, xác thực, xử lý body lớn/streaming, HTTP/2 flow control, lỗi và graceful shutdown. Đặc biệt, **không thêm các header chỉ dành cho HTTP/1.1 như `Connection: close` vào HTTP/2 response**, vì HTTP/2 cấm connection-specific headers.

### 6.3. Vì sao chỉ cấu hình codec sau ALPN?

Tại thời điểm `initChannel(...)`, ứng dụng đã biết TLS context nhưng **chưa biết kết quả thương lượng**. `ApplicationProtocolNegotiationHandler` đợi TLS handshake thành công rồi gọi `configurePipeline(...)` với giao thức đã chọn hoặc giá trị fallback khi không có giá trị ALPN và cấu hình cho phép.

Handler lựa chọn giao thức tự quản lý vòng đời chuyển đổi trong pipeline. Không cần tự đọc byte TLS hay tự chặn/đợi đồng bộ. Cài codec mới từ callback này là cách an toàn về thứ tự vì nó chạy trong luồng sự kiện của Channel.

## 7. Client: chọn đúng codec đối xứng với server

Client cũng phải lắp pipeline ứng với ALPN của **cùng kết nối**:

| Kết quả ALPN | Netty client cần |
|---|---|
| `h2` | `Http2FrameCodecBuilder.forClient()`, `Http2MultiplexHandler`, tạo stream qua API HTTP/2 phù hợp |
| `http/1.1` | `HttpClientCodec`, các HTTP response handler và logic gửi request HTTP/1.1 |
| Giá trị không có | Chính sách riêng: chỉ fallback nếu endpoint cho phép và client thực sự hỗ trợ giao thức fallback |
| Giá trị lạ | Từ chối/đóng kết nối và ghi metric lỗi negotiation |

Ví dụ phần lựa chọn client:

```java
pipeline.addLast("tls", sslHandler);
pipeline.addLast("alpnSwitch",
        new ApplicationProtocolNegotiationHandler(
                ApplicationProtocolNames.HTTP_1_1) {
            @Override
            protected void configurePipeline(
                    ChannelHandlerContext ctx, String protocol) {
                if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                    ctx.pipeline().addLast(
                            "h2", Http2FrameCodecBuilder.forClient().build());
                    // Cài HTTP/2 multiplexer và stream handlers ở đây.
                    // Không gửi HTTP/1.1 request trên kết nối này.
                } else if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                    ctx.pipeline().addLast("http1", new HttpClientCodec());
                    // Cài HTTP/1.1 response handler ở đây.
                } else {
                    throw new IllegalStateException(
                            "Unknown protocol: " + protocol);
                }
            }
        });
```

Mã trên là **khung minh họa** cho lựa chọn client, chưa phải HTTP/2 client hoàn chỉnh. Để dùng HTTP/2, cần lắp stream multiplexer và bộ xử lý stream cùng cơ chế tạo outbound stream phù hợp. Không gọi `writeAndFlush(FullHttpRequest)` như HTTP/1.1 trên parent channel HTTP/2 chưa chuẩn bị stream codec.

Đối với tác vụ cần HTTP/2 bắt buộc (chẳng hạn client chỉ triển khai gRPC trên HTTP/2), việc nhận `http/1.1` không phải thành công. Client cần xác thực kết quả ALPN đúng `h2` và từ chối/đóng kết nối nếu không đạt yêu cầu. Đặt fallback `http/1.1` chỉ phù hợp khi client **thực sự** có khả năng và được phép dùng giao thức đó.

## 8. Fallback và lỗi thương lượng: các trường hợp cần phân biệt

Một câu hỏi vận hành quan trọng là: **Nếu ALPN không trả về giao thức thì làm gì?** Câu trả lời phụ thuộc policy và cách TLS provider xử lý kết quả không có giao thức chung.

| Tình huống | Diễn giải | Hướng xử lý |
|---|---|---|
| Client quảng bá `h2` và `http/1.1`; server chọn `h2` | Có giao thức chung; HTTP/2 được chọn | Cài HTTP/2 pipeline ở cả hai phía |
| Client chỉ hỗ trợ `http/1.1`; server hỗ trợ cả hai | Có giao thức chung là `http/1.1` | Cài HTTP/1.1 pipeline |
| Client cũ **không gửi ALPN**, server vẫn cho phép HTTP/1.1 | Có thể kết thúc TLS mà không có kết quả ALPN | Chỉ fallback HTTP/1.1 khi đó là chính sách có chủ đích |
| Client chỉ quảng bá `h2`, server chỉ hỗ trợ `http/1.1` | Không có giao thức ALPN chung | Kiểm thử hành vi provider; nên từ chối khi policy yêu cầu match rõ |
| Client đề xuất protocol ID không được server hỗ trợ | Không biết phải dùng codec nào | Không diễn giải dữ liệu bằng decoder tùy tiện; từ chối/đóng theo chính sách |
| TLS handshake hoặc kiểm tra chứng chỉ thất bại | Chưa đạt kênh tin cậy | Không cài/sử dụng pipeline ứng dụng |
| Provider không hỗ trợ ALPN | Cấu hình không thể thực hiện đúng ý định | Sửa runtime/provider; không giả vờ đã chọn HTTP/2 |

### 8.1. Fallback không có nghĩa "bất cứ khi nào lỗi thì chạy HTTP/1.1"

Trong ví dụ Netty:

```java
new ApplicationProtocolNegotiationHandler(
        ApplicationProtocolNames.HTTP_1_1) { /* ... */ }
```

`HTTP_1_1` trong constructor là **fallback protocol** khi sau TLS handshake không có giao thức ứng dụng được thương lượng và Netty vẫn tiếp tục. Nó **không** được xem là "bằng chứng client đồng ý HTTP/1.1" trong mọi trường hợp.

Đặc biệt, nếu peer gửi ALPN chỉ gồm các tên server không hỗ trợ, hành vi không có protocol có thể xuất hiện theo cách cấu hình/provider cho phép. Nếu hệ thống bắt buộc phải có giao thức chung, nên đặt chính sách TLS phù hợp, cân nhắc chặn kết nối không thương lượng được và kiểm thử với cả client cũ không gửi ALPN lẫn client gửi danh sách hoàn toàn không tương thích.

**Gợi ý thiết kế:**

- Endpoint dùng được cả HTTP/2 lẫn HTTP/1.1: có thể cho phép fallback HTTP/1.1 với client cũ, sau khi đã kiểm thử hành vi thực tế.
- Endpoint **chỉ dùng HTTP/2**: khi kết quả khác `h2` hoặc rỗng thì từ chối, không tự chuyển sang HTTP/1.1.
- Client ứng dụng chỉ hiểu một giao thức: quảng bá đúng tập giao thức hỗ trợ và xác thực protocol thực tế đã chọn trước khi gửi request.

### 8.2. Tránh bỏ qua lỗi TLS handshake

Nếu `SslHandshakeCompletionEvent` báo lỗi, kết nối không đạt trạng thái an toàn để xử lý HTTP. Không dùng nhánh fallback HTTP/1.1 để cố cứu một handshake TLS thất bại. Hai lỗi cần theo dõi riêng:

- **TLS failure:** chứng chỉ, phiên bản/cipher, timeout, giao tiếp SSL.
- **ALPN/application mismatch:** không có lựa chọn hợp lệ hoặc codec không tương ứng với giao thức đã chọn.

## 9. Quan sát kết quả ALPN và chờ đúng thời điểm

Có thể kiểm tra trạng thái qua `SslHandler.handshakeFuture()` và theo dõi `SslHandshakeCompletionEvent`. `ApplicationProtocolNegotiationHandler` giúp tự động chờ trước khi cấu hình pipeline.

Ví dụ handler ghi nhận kết quả:

```java
SslHandler tls = serverContext.newHandler(channel.alloc());

tls.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        // metrics: tls_handshake_failed; lưu nguyên nhân có chọn lọc.
        channel.close();
        return;
    }

    String selected = tls.applicationProtocol(); // Có thể null nếu không có ALPN.
    // metrics: tls_alpn_selected{protocol="h2"/"http/1.1"/"none"}
});
```

Listener không được gọi `future.sync()` hoặc `future.await()` ngay trên EventLoop. Các phương thức đợi đồng bộ có thể chặn thread xử lý I/O và làm hàng loạt Channel không tiến triển.

Hơn nữa, kết quả **handshakeFuture thành công** chưa nói rằng HTTP/2 preface/SETTINGS hoặc HTTP/1.1 request đã hợp lệ. Theo dõi lần lượt:

```text
TCP connected
    ↓
TLS handshake success
    ↓
ALPN protocol selected (hoặc fallback được policy cho phép)
    ↓
Application pipeline installed
    ↓
HTTP/2 preface + SETTINGS hoặc HTTP/1.1 request hợp lệ
    ↓
Ứng dụng sẵn sàng xử lý nghiệp vụ
```

Nên có các metric tách biệt, thay vì gộp "kết nối TCP mở" vào "HTTP/2 ready".

## 10. ALPN, SNI, HTTP/2 prior knowledge và WebSocket

### 10.1. SNI khác với ALPN

Cả SNI lẫn ALPN đều có thể xuất hiện trong TLS ClientHello, nhưng mục tiêu khác nhau:

- **SNI (Server Name Indication):** client báo hostname muốn kết nối, giúp server chọn certificate/`SslContext` thích hợp.
- **ALPN:** client báo giao thức ứng dụng hỗ trợ, giúp server chọn `h2` hoặc `http/1.1`.

Trong Netty, `SniHandler` có thể đứng trước `SslHandler` để chọn TLS context theo hostname, sau đó `ApplicationProtocolNegotiationHandler` lắp codec theo ALPN. SNI không phải chứng nhận danh tính client; hostname verification vẫn phải được client thực hiện đối với chứng chỉ server.

Ví dụ một server dùng một IP/cổng cho `public.example.com` và `admin.example.com`: SNI chọn chứng chỉ/domain tương ứng; ALPN vẫn có thể chọn HTTP/2 hoặc HTTP/1.1 **độc lập** theo chính sách của từng context.

### 10.2. ALPN khác HTTP/2 cleartext upgrade

HTTP/2 có đường chạy cleartext trên TCP (`h2c`) bằng cơ chế riêng như HTTP/1.1 Upgrade hoặc prior knowledge. Trong các trường hợp đó **không có TLS handshake để dùng ALPN**. Không áp dụng `ApplicationProtocolNegotiationHandler` như cách tự động phân biệt HTTP/2 cleartext với HTTP/1.1 khi không có `SslHandler`.

### 10.3. WSS và HTTP/2

WebSocket thường được khởi tạo bằng **HTTP/1.1 Upgrade** trên kết nối TLS đã chọn `http/1.1`. Nếu ALPN chọn `h2`, không thể gửi nguyên request `Connection: Upgrade` như HTTP/1.1 để mở WebSocket.

RFC 8441 định nghĩa **Extended CONNECT** cho WebSocket qua HTTP/2, với yêu cầu và capability negotiation riêng. Hỗ trợ WebSocket over HTTP/2 cần codec và logic đúng cơ chế đó; `WebSocketServerProtocolHandler` được thiết kế chủ yếu cho HTTP/1.1 Upgrade không tự biến HTTP/2 thành WebSocket.

Vì thế, chỉ quảng bá `h2` ở endpoint WSS khi ứng dụng thực sự triển khai đường WebSocket tương ứng hoặc có chiến lược route phù hợp. Một endpoint đơn giản dùng `WebSocketServerProtocolHandler` với HTTP/1.1 nên chọn `http/1.1` thay vì giả định ALPN là phương tiện nâng cấp WebSocket lên HTTP/2.

### 10.4. gRPC và HTTP/2

gRPC thường dùng HTTP/2. Nếu client/server gRPC yêu cầu `h2`, cần kiểm tra kết quả ALPN chính xác và đảm bảo HTTP/2 SETTINGS, stream, flow control đều hoạt động. Việc TLS handshake thành công rồi fallback HTTP/1.1 có thể khiến lỗi xuất hiện ở tầng gRPC sau đó; tốt hơn là phát hiện protocol mismatch ngay khi thương lượng xong.

## 11. Bảo mật và vận hành khi chọn protocol

### 11.1. ALPN không thay thế xác thực TLS

ALPN là phần của TLS handshake; nó chỉ thương lượng tên giao thức ứng dụng. Endpoint vẫn phải:

- Xác minh certificate chain, thời hạn chứng chỉ, trust anchor và hostname phù hợp.
- Sử dụng TLS version và cipher suites được chính sách cho phép.
- Bảo vệ private key của server/client, quản lý rotation và rollback.
- Giới hạn thời gian handshake và số lượng kết nối chưa hoàn tất.
- Phân quyền truy cập HTTP endpoint sau khi đã xác minh kết nối.

Không dùng `InsecureTrustManagerFactory` hoặc bỏ hostname verification chỉ để "sửa" lỗi ALPN. Đó là hai nhóm lỗi khác nhau và cần điều tra riêng.

### 11.2. HTTP/2 mang backpressure nhiều tầng

Khi ALPN chọn `h2`, một TCP/TLS Channel có thể chứa nhiều HTTP/2 streams. Backpressure tồn tại ở nhiều cấp:

- Tình trạng `Channel.isWritable()` và outbound write queue của kết nối TCP.
- HTTP/2 **flow control** ở cấp connection và stream.
- Hạn mức đồng thời cho active streams, kích thước header và frame.
- Bộ đệm plaintext/ciphertext khi `SslHandler` wrap/unwrap dữ liệu TLS.

Thiết kế phải giới hạn số stream, kích thước request, bộ đệm và công việc bất đồng bộ để một client nhiều stream không gây cạn bộ nhớ. Không chạy tác vụ blocking trong callback EventLoop chỉ vì HTTP/2 có nhiều stream.

### 11.3. Cấu hình ALPN theo từng môi trường

| Môi trường/endpoint | Danh sách ALPN phù hợp | Lưu ý |
|---|---|---|
| API hỗ trợ HTTP/2 và HTTP/1.1 | `h2`, `http/1.1` | Có codec và kiểm thử đầy đủ cho cả hai nhánh |
| Dịch vụ nội bộ chỉ HTTP/2 | `h2` | Kiểm tra/fail nếu không thương lượng được `h2` |
| Legacy HTTPS HTTP/1.1 | `http/1.1`, hoặc không bật ALPN nếu policy cho phép | Không quảng bá `h2` nếu không có pipeline HTTP/2 |
| WSS truyền thống qua HTTP/1.1 | `http/1.1` | HTTP/2 WebSocket cần Extended CONNECT |
| Server sau reverse proxy TLS termination | Theo giao thức hop **proxy → server** | ALPN ở client → proxy không tự truyền sang backend |

Nếu reverse proxy kết thúc TLS, Netty có thể thấy HTTP plaintext hoặc một TLS connection khác do proxy tạo. Đó là **hai kết nối** với hai khả năng chọn giao thức độc lập. Một client đã chọn `h2` đến proxy không có nghĩa backend Netty cũng đang chạy `h2`.

### 11.4. Các metric hữu ích

Nên đo: số handshake TLS thành công/thất bại, tỉ lệ lựa chọn `h2`/`http/1.1`/không có ALPN, số lần không tương thích giao thức, thời gian TLS handshake, số HTTP/2 stream đang mở, lỗi protocol/preface, lượng dữ liệu chờ ghi và tỷ lệ đóng kết nối bất thường. Không log private key, session secret hoặc payload nhạy cảm để chẩn đoán.

## 12. Kiểm thử ALPN trong Netty

`EmbeddedChannel` rất phù hợp kiểm thử **logic gắn handler, lựa chọn nhánh codec và luồng HTTP frame**, nhưng một `EmbeddedChannel` đơn lẻ không mô phỏng toàn bộ TLS handshake hai phía. Muốn xác minh ALPN trên wire, cần hai endpoint TLS trao đổi ciphertext hoặc kiểm thử tích hợp client/server thực trên loopback.

### 12.1. Ma trận kiểm thử bắt buộc

| Ca kiểm thử | Client quảng bá | Server hỗ trợ | Kết quả mong đợi |
|---|---|---|---|
| 1 | `h2`, `http/1.1` | Cả hai | Có thể chọn `h2` theo chính sách server, cài HTTP/2 pipeline |
| 2 | Chỉ `http/1.1` | Cả hai | Chọn `http/1.1`, cài HTTP/1.1 pipeline |
| 3 | Chỉ `h2` | Chỉ `h2` | Chọn `h2`, client/server cài HTTP/2 codec |
| 4 | Không gửi ALPN | Server hỗ trợ HTTP/1.1 legacy | Fallback chỉ khi chính sách cho phép, rồi kiểm tra HTTP request |
| 5 | Chỉ một ID không tương thích | Không có ID chung | Thất bại hoặc không chọn ALPN theo provider; không âm thầm xử lý sai codec |
| 6 | `h2`, `http/1.1` | Chỉ HTTP/2 nghiêm ngặt | Nếu không chọn `h2` thì đóng kết nối |
| 7 | Giao thức có thể chọn nhưng certificate sai | Có protocol chung | Handshake TLS thất bại; không xử lý HTTP |
| 8 | Có `h2`, nhưng HTTP/2 preface lỗi | Có `h2` | TLS OK; HTTP/2 codec phát lỗi giao thức đúng tầng |
| 9 | Có `h2`, nhiều stream đồng thời | Có `h2` | Các stream được route độc lập, giới hạn/flow control hoạt động |
| 10 | HTTP/1.1 trên endpoint chỉ h2 | Chỉ h2 | Từ chối protocol mismatch; không dùng sai codec |

Khi kiểm thử cả hai trường hợp ở ca 1, không mặc định thứ tự quảng bá luôn quyết định kết quả; thiết kế phép thử theo **policy chọn protocol** cụ thể của server/provider.

### 12.2. Dùng công cụ ngoài để xác minh handshake

Giả sử server lắng nghe ở `api.example.com:8443` với CA nội bộ `ca.pem`, có thể kiểm tra ALPN và hostname bằng OpenSSL:

```bash
openssl s_client \
  -connect api.example.com:8443 \
  -servername api.example.com \
  -alpn h2,http/1.1 \
  -verify_hostname api.example.com \
  -CAfile ca.pem
```

Quan sát dòng tương tự `ALPN protocol: h2` cùng kết quả xác thực chứng chỉ. Nếu client chỉ cho phép HTTP/1.1, thử lại với `-alpn http/1.1` để kiểm tra đường fallback/codec HTTP/1.1.

Với `curl` hỗ trợ HTTP/2:

```bash
curl --http2 --cacert ca.pem --verbose https://api.example.com:8443/
curl --http1.1 --cacert ca.pem --verbose https://api.example.com:8443/
```

`curl --http2` thường *đề xuất* HTTP/2 qua ALPN nhưng có thể chấp nhận HTTP/1.1 nếu server chọn vậy; cần đọc log kết quả thương lượng. Nếu muốn khẳng định endpoint chỉ chạy HTTP/2, ngoài lệnh phía client phải kiểm tra kết quả ALPN và response protocol thực tế.

### 12.3. Kiểm tra code trong Netty

Một số assertion hữu ích:

- Trước handshake, pipeline chỉ có TLS và handler lựa chọn (cùng các handler hỗ trợ an toàn khác).
- Sau kết quả `h2`, pipeline có `Http2FrameCodec` và `Http2MultiplexHandler`, **không** có `HttpServerCodec`.
- Sau `http/1.1`, pipeline có `HttpServerCodec`, **không** có HTTP/2 frame codec.
- Giao thức lạ phải đi vào nhánh từ chối.
- Ứng dụng không gọi `sync()` / `await()` trong EventLoop khi chờ TLS.
- Kiểm tra ownership `ByteBuf`/frame khi đọc outbound trong test; release đúng sau kiểm tra.
- Thử client có CA không tin cậy hoặc hostname sai; TLS thất bại dù ALPN có tập chung.

Trong bài test tự xây dựng với hai `EmbeddedChannel`, phải chuyển **TLS ciphertext outbound** của mỗi phía sang **inbound** phía kia, chạy pending tasks có liên quan và giải phóng các `ReferenceCounted` sau khi đã chuyển quyền sở hữu/không cần nữa. Chỉ bơm byte HTTP plaintext vào `SslHandler` không phải kiểm thử ALPN hợp lệ.

## 13. Sai lầm thường gặp

| Sai lầm | Tác động | Cách khắc phục |
|---|---|---|
| Cài sẵn HTTP/1.1 decoder trước khi biết ALPN | HTTP/2 preface bị đọc như HTTP/1.1, phát lỗi parser | Đợi `configurePipeline(...)` rồi thêm codec |
| Chọn `h2` nhưng dùng `HttpServerCodec` | Không hiểu HTTP/2 binary framing | Dùng HTTP/2 frame codec/multiplexer |
| Quảng bá `h2` nhưng không triển khai HTTP/2 | Client gửi frame mà server không hiểu | Chỉ quảng bá protocol có thể phục vụ thật |
| Xem `channelActive()` là TLS ready | Gửi request quá sớm, quản lý state sai | Dùng handshake event/future và negotiation handler |
| Cho phép mọi chứng chỉ để khắc phục lỗi handshake | Mất xác thực peer | Sửa trust/hostname riêng; giữ TLS verification |
| Nhầm `http/1.1` fallback là luôn hợp lệ | Client chỉ hỗ trợ h2 bị đẩy vào giao thức sai | Đặt policy rõ, xác minh negotiated protocol |
| Dùng HTTP/1.1 WebSocket upgrade sau khi chọn `h2` | Vi phạm HTTP/2 protocol | Dùng HTTP/1.1 hoặc triển khai Extended CONNECT đúng |
| Chạy chờ blocking trong EventLoop | Nhiều kết nối bị nghẽn | Dùng listener/callback bất đồng bộ |
| HTTP/2 nhiều stream nhưng không giới hạn queue | Nguy cơ tăng heap/direct memory | Cấu hình flow control, giới hạn stream và backpressure |
| Nhầm ALPN ở proxy với ALPN ở backend | Pipeline backend sai giao thức | Xác định riêng từng hop mạng |

## 14. Bài tập thực hành

**Tình huống:** một API gateway Netty phục vụ `https://gateway.example.com` qua một cổng TLS. Trình duyệt hiện đại muốn HTTP/2; một số client cũ chỉ hỗ trợ HTTP/1.1. Hệ thống còn có endpoint WebSocket `/ws` hiện dùng `WebSocketServerProtocolHandler` với HTTP/1.1 Upgrade. Giao thức gRPC nội bộ phải chạy HTTP/2. Gateway cần bảo vệ chứng chỉ, không block EventLoop và không rò rỉ `ByteBuf`.

Hãy thiết kế:

1. TLS `SslContext` quảng bá `h2` và `http/1.1`, kèm chính sách chứng chỉ/trust và timeout.
2. Pipeline chung bắt đầu bằng `SslHandler`; dùng `ApplicationProtocolNegotiationHandler` để cấu hình HTTP/2 hoặc HTTP/1.1.
3. HTTP/2 branch dùng `Http2FrameCodec` và `Http2MultiplexHandler` với handler theo từng stream.
4. HTTP/1.1 branch xử lý endpoint `/ws` bằng HTTP Upgrade; giải thích vì sao endpoint này chưa thể chạy nguyên cách cũ trên `h2`.
5. Chính sách riêng cho gRPC: đòi `h2`; nếu không chọn được thì đóng hoặc trả lỗi kết nối phù hợp, không sử dụng HTTP/1.1 thay thế.
6. Các trường hợp ALPN rỗng, client chỉ gửi protocol lạ, lỗi certificate và lỗi HTTP/2 preface được phân loại đúng.
7. Bộ test thực tế gồm client HTTP/2, HTTP/1.1, client cũ không ALPN và client certificate không hợp lệ.

**Tiêu chí đạt:** không có handler HTTP/1.1 xử lý `h2` bytes; mọi request đều đi qua TLS verification; không dùng fallback thiếu kiểm soát; xử lý đúng HTTP/2 streams; không chặn EventLoop; và có kiểm thử kết quả ALPN thực từ handshake.

## 15. Ghi nhớ

- **ALPN** là thương lượng một giao thức ứng dụng trong TLS handshake, thường gặp nhất là `h2` và `http/1.1`.
- **`SslHandler` đứng trước codec ứng dụng** trên đường inbound; `ApplicationProtocolNegotiationHandler` thêm codec sau khi biết kết quả TLS/ALPN.
- **`h2` và `http/1.1` cần pipeline khác nhau**; HTTP/2 còn cần quản lý frame, stream và flow control.
- **Fallback là một chính sách có điều kiện**. Không có ALPN không có nghĩa mọi client đều đồng ý dùng HTTP/1.1.
- ALPN khác SNI, khác xác minh chứng chỉ và khác HTTP/2 cleartext `h2c`.
- Dùng `handshakeFuture()` hoặc sự kiện TLS bất đồng bộ; test handshake thực tế và quản lý `ByteBuf`/backpressure theo yêu cầu sản xuất.

### Tài liệu tham khảo

- [RFC 7301 — Transport Layer Security (TLS) Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301.html)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html)
- [Netty 4.1 — ApplicationProtocolConfig](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolConfig.html)
- [Netty 4.1 — ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html)
- [Netty 4.1 — Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html)
- [Netty 4.1 — Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html)
