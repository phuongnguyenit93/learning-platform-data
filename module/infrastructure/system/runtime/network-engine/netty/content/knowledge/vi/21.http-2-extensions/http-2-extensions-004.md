# Http2MultiplexHandler và Pipeline cho từng stream

> **Chương:** HTTP/2 và mở rộng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty; hiểu EventLoop, Channel, pipeline handler, codec, TCP/UDP, quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

HTTP/1.1 thường khiến người mới hình dung một TCP connection tương ứng với một chuỗi request/response tuần tự. HTTP/2 thay đổi cách tổ chức đó: **nhiều HTTP/2 stream độc lập về mặt logic có thể đồng thời tồn tại trên cùng một TCP connection**. HEADERS, DATA và các control frame từ những stream khác nhau có thể đan xen trên wire, trong khi ứng dụng vẫn cần giữ trạng thái request, timeout, response và cleanup riêng cho từng stream.

Trong Netty, cặp `Http2FrameCodec` và `Http2MultiplexHandler` đưa sự phức tạp của multiplexing xuống tầng framework. `Http2FrameCodec` xử lý protocol ở cấp kết nối, còn `Http2MultiplexHandler` tạo `Http2StreamChannel` với **ChannelPipeline riêng** cho từng stream. Mô hình này cho phép sử dụng lại cách viết `ChannelHandler`, `ChannelFuture` và kiểm thử pipeline, nhưng tuyệt đối không được nhầm một child stream Channel với một TCP socket độc lập.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt TCP/parent Channel, HTTP/2 connection, HTTP/2 stream và child `Http2StreamChannel`.
2. Giải thích vai trò và thứ tự của `SslHandler`, ALPN, `Http2FrameCodec`, `Http2MultiplexHandler` và stream handlers.
3. Cài `ChannelInitializer` để mỗi inbound stream nhận một pipeline và state riêng.
4. Đọc/ghi `Http2HeadersFrame`, `Http2DataFrame`; kết thúc hai chiều bằng `END_STREAM`.
5. Quản lý reference counting của DATA frame và tránh ghi `ByteBuf` trần ở đầu stream pipeline.
6. Tạo outbound stream qua `Http2StreamChannelBootstrap` và biết khi nào stream ID được cấp.
7. Phân biệt lỗi stream (RST_STREAM) với lỗi connection (GOAWAY/đóng TCP).
8. Hiểu flow control cấp stream/cấp connection, writability, `AUTO_READ` và backpressure.
9. Chuyển đổi frame-level codec sang HTTP object handler khi cần.
10. Kiểm thử state isolation của stream bằng `EmbeddedChannel`, rồi kiểm thử multiplex thật qua TLS/ALPN hoặc h2c.

## 2. Hai lớp multiplexing: kết nối TCP và các HTTP/2 stream

Một HTTP/2 connection chạy trên một socket TCP, nhưng một connection chứa nhiều stream. Mỗi stream có ID, trạng thái, cửa sổ flow control và vòng đời riêng. Không phải mỗi stream đều dùng một socket hoặc một thread mới.

~~~mermaid
flowchart TB
    CLIENT["HTTP/2 client"] <--> TCP["TCP socket / parent Channel"]
    TCP <--> TLS["SslHandler / ALPN, nếu HTTPS"]
    TLS <--> CODEC["Http2FrameCodec<br/>parse / encode connection frames"]
    CODEC <--> MUX["Http2MultiplexHandler<br/>route theo stream"]
    MUX --> S1["Http2StreamChannel #1<br/>pipeline và state #1"]
    MUX --> S3["Http2StreamChannel #3<br/>pipeline và state #3"]
    MUX --> S5["Http2StreamChannel #5<br/>pipeline và state #5"]
    S1 --> H1["StreamHandler instance 1"]
    S3 --> H3["StreamHandler instance 3"]
    S5 --> H5["StreamHandler instance 5"]
~~~

**Chú ý sơ đồ:** HTTP/2 framing, HPACK header compression, connection SETTINGS và PING ở lớp connection; HEADERS/DATA của một request cụ thể được chuyển tới stream Channel tương ứng.

| Đơn vị | Phạm vi | Đại diện Netty | Khi đóng |
| --- | --- | --- | --- |
| TCP connection | Một kết nối mạng, có socket/transport I/O | Parent `SocketChannel`, ví dụ `NioSocketChannel` | Mọi stream bên trong đều bị ảnh hưởng. |
| HTTP/2 connection | Protocol HTTP/2, SETTINGS, GOAWAY, HPACK, connection window | `Http2FrameCodec` trên parent | Các stream mới không còn tạo được khi connection dừng; stream đang chạy cần drain/cancel. |
| HTTP/2 stream | Một trao đổi HTTP request/response, có stream ID | `Http2StreamChannel` | Không nhất thiết đóng TCP connection hoặc stream khác. |
| Stream pipeline | Decoder, auth, business, response của stream đó | `child.pipeline()` | Dọn state gắn với request/stream đó. |

Một stream có thể đồng thời có inbound DATA và outbound DATA; `END_STREAM` ở một chiều không mặc nhiên đồng nghĩa TCP đã đóng. Netty quản lý lifecycle của child Channel theo trạng thái HTTP/2 stream.

### Số stream không bằng số thread

Nếu một TCP connection chứa 100 stream, Netty có thể tạo 100 child Channel logic, **không tạo 100 socket TCP hoặc 100 EventLoop thread**. Child Channel hoạt động trong hệ thống EventLoop của parent; không gọi blocking I/O/JDBC hoặc `Future.sync()` trong stream handler chỉ vì nó là "child Channel".

## 3. Tầng nào đặt handler nào?

Một server HTTPS/h2 thường có hai pipeline:

~~~text
PARENT TCP ChannelPipeline
  HEAD
   ├─ SslHandler                           (TLS)
   ├─ ApplicationProtocolNegotiationHandler (ALPN: h2)
   ├─ Http2FrameCodec                      (frames + SETTINGS/HPACK/flow)
   ├─ Http2MultiplexHandler                (tạo/routing child Channel)
   └─ ConnectionObserver                   (optional, log/metrics)
  TAIL

MỖI HTTP/2 STREAM ChannelPipeline
  HEAD
   ├─ [Http2StreamFrameToHttpObjectCodec]  (optional)
   ├─ [validator / auth / deadline]        (mới cho từng stream)
   ├─ StreamRequestHandler                 (mới cho từng stream)
   └─ [stream-specific error handler]
  TAIL
~~~

Không đưa `Http2FrameCodec` vào **mỗi stream**: frame codec là của cả kết nối. Không đưa business handler có mutable request state lên parent với giả định "một Channel = một request", vì HTTP/2 có nhiều request xen kẽ.

Trong code, thứ tự tối thiểu ở parent (sau TLS/ALPN nếu có):

~~~java
pipeline.addLast("h2-frame",
    Http2FrameCodecBuilder.forServer().build());
pipeline.addLast("h2-multiplex",
    new Http2MultiplexHandler(new PerStreamInitializer()));
~~~

`Http2MultiplexHandler` **phải đi cùng** `Http2FrameCodec`. Với Netty 4.2, tổ hợp này là cách được khuyến nghị thay cho `Http2MultiplexCodecBuilder`/`Http2MultiplexCodec` đã deprecated (xem Javadoc chính thức cuối bài).

### Không nhầm h2c với HTTPS + ALPN

Ba cơ chế có thể dẫn tới HTTP/2:

| Cách thương lượng | Transport ban đầu | Điểm cần cấu hình |
| --- | --- | --- |
| HTTPS + ALPN | TCP → TLS | `SslHandler`, ALPN chọn `h2`, rồi mới cài HTTP/2 handlers. |
| h2c prior knowledge | TCP plaintext | Peer gửi HTTP/2 connection preface trực tiếp; cả hai phía phải biết trước. |
| h2c HTTP/1.1 Upgrade | TCP plaintext, bắt đầu HTTP/1.1 | `HttpServerCodec`, upgrade handler và chuyển pipeline đúng thời điểm. |

Ví dụ chính trong bài dùng **HTTPS + ALPN**. Không thể cài thẳng `Http2FrameCodec` vào cổng HTTPS rồi kỳ vọng nó tự làm TLS, cũng không thể gửi HTTP/1.1 request vào listener chỉ hiểu HTTP/2 preface.

## 4. Http2FrameCodec chịu trách nhiệm điều gì?

`Http2FrameCodec` chuyển bytes HTTP/2 trên parent thành các `Http2Frame` object và ngược lại; nó phối hợp xử lý connection preface, SETTINGS, HPACK, flow control và protocol errors theo cấu hình.

Ví dụ xây frame codec phía server:

~~~java
Http2Settings settings = new Http2Settings()
    .maxConcurrentStreams(100L)
    .maxHeaderListSize(16 * 1024L);

Http2FrameCodec codec = Http2FrameCodecBuilder.forServer()
    .initialSettings(settings)
    .build();
~~~

`SETTINGS_MAX_CONCURRENT_STREAMS` là giới hạn concurrency **được thông báo cho peer** ở connection, không phải hard quota tổng requests của toàn server. Ứng dụng vẫn cần admission control, giới hạn CPU, hàng đợi worker, memory và số connection. `maxHeaderListSize` giới hạn list header theo semantics HTTP/2 và implementation; không thay thế giới hạn body, request duration hoặc số lượng stream trên toàn dịch vụ.

Nếu phía client, chọn `Http2FrameCodecBuilder.forClient()`. Không dùng server-mode builder cho client vì vai trò endpoint ảnh hưởng stream ID và các quy tắc protocol.

## 5. Http2MultiplexHandler tạo child Channel thế nào?

Khi một HEADERS frame mở inbound stream hợp lệ, Netty tạo `Http2StreamChannel` và gắn `inboundStreamHandler` được cung cấp trong constructor. Thông thường đó là `ChannelInitializer<Channel>`: mỗi lần tạo child, initializer cài các handler riêng cho stream.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
// Gắn vào parent Channel sau Http2FrameCodec:
parent.pipeline().addLast("h2-multiplex",
    new Http2MultiplexHandler(new ChannelInitializer<Channel>() {
        @Override
        protected void initChannel(Channel child) {
            child.pipeline().addLast("request", new StreamRequestHandler());
        }
    }));
~~~

`StreamRequestHandler` là lớp business ở phần sau. `new StreamRequestHandler()` phải chạy theo từng stream nếu handler có mutable state (request headers, bytes received, cancel flag). Không dùng cùng một handler instance mutable để phục vụ tất cả stream rồi gắn `@Sharable` một cách tùy tiện. Phần 8 đưa ra một `PerStreamInitializer` có tên để tái sử dụng trong server hoàn chỉnh.

**Lưu ý:** Một child Channel có thể được đánh dấu active sau khi đăng ký với EventLoop, trước khi HTTP/2 stream tương ứng thật sự active trên wire. Với outbound stream, chỉ sau khi HEADERS được gửi thành công hoặc nhận về thì stream mới có thể coi là đã mở hợp lệ. Không suy ra "stream đã được peer chấp nhận" chỉ từ `child.isActive()`.

### Stream ID

Stream ID duy nhất **bên trong một HTTP/2 connection**, không duy nhất toàn dịch vụ. Server nhận request client-initiated thường có stream ID lẻ; phía server tạo stream theo quy tắc ID của HTTP/2. Đọc ID để log/correlation:

~~~java
Http2StreamChannel stream = (Http2StreamChannel) ctx.channel();
int streamId = stream.stream().id();
Channel parent = stream.parent();
~~~

ID của outbound stream có thể chưa được cấp trước HEADERS đầu tiên. Dùng `Http2CodecUtil.isStreamIdValid(id)` nếu cần xác định đã được cấp ID; không đoán ID từ `Channel.id()` vì đây là ID Channel của Netty, không phải HTTP/2 stream ID.

## 6. Những frame nào đi vào pipeline của stream?

Stream handler thường làm việc với `Http2StreamFrame`:

| Frame/event | Phạm vi | Cách xử lý thường gặp |
| --- | --- | --- |
| `Http2HeadersFrame` | Stream | Đọc pseudo-headers `:method`, `:path`, `:authority`; xem `isEndStream()`. |
| `Http2DataFrame` | Stream | Xử lý payload `ByteBuf`, giới hạn bytes, xem `isEndStream()`. |
| HEADERS cuối (trailers) | Stream | Không coi là request mới; validate trailer và END_STREAM. |
| `Http2ResetFrame` / reset event | Stream | Hủy request, cleanup state; đóng child khi cần. |
| `Http2GoAwayFrame` | Connection, cũng có thể thông báo tới child | Không mở thêm stream theo chính sách drain; xử lý những stream bị từ chối. |
| `Http2SettingsFrame` | Connection | Quan sát/control ở parent, không phải payload của một request. |
| `Http2PingFrame` | Connection | Connection liveness; không gán cho stream cụ thể. |
| `Http2WindowUpdateFrame` | Flow control | Không lẫn với business payload. |

`Http2HeadersFrame.headers()` trả về bộ header đã được giải nén và kết hợp (CONTINUATION được codec xử lý). Handler business không tự nối HPACK bytes hoặc phân tích raw HTTP/2 frame header.

### END_STREAM không phải đóng TCP

Ví dụ request GET không có body có thể là một HEADERS frame với `END_STREAM=true`:

~~~text
Stream 1: HEADERS  :method=GET :path=/health  END_STREAM
Stream 3: HEADERS  :method=GET :path=/items   END_STREAM

Stream 3: HEADERS  :status=200
Stream 1: HEADERS  :status=200
Stream 1: DATA     "OK"                      END_STREAM
Stream 3: DATA     "[...]"                   END_STREAM
~~~

Hai response có thể trả về theo thứ tự khác nhau mà vẫn đúng, vì các stream tách biệt. `END_STREAM` chỉ báo kết thúc **một chiều** của stream, không đóng parent TCP socket hoặc chặn stream khác hoạt động.

## 7. Viết stream handler: mỗi stream giữ state riêng

Ví dụ sau xử lý request đơn giản `GET /health`. Nó chỉ phản hồi khi đã thấy kết thúc request (HEADERS/DATA có `END_STREAM`), giới hạn body theo từng stream và gửi response bằng HEADERS + DATA. Mỗi instance tồn tại trên **một** `Http2StreamChannel` nên các field `method`, `path` và `bodyBytes` không bị trộn giữa những stream đồng thời.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamFrame;
import java.nio.charset.StandardCharsets;

final class StreamRequestHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {
    private static final int MAX_BODY_BYTES = 32 * 1024;

    private boolean receivedHeaders;
    private boolean responded;
    private int bodyBytes;
    private String method;
    private String path;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
        if (responded) {
            return;
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headersFrame = (Http2HeadersFrame) frame;
            if (!receivedHeaders) {
                receivedHeaders = true;
                Http2Headers headers = headersFrame.headers();
                CharSequence rawMethod = headers.method();
                CharSequence rawPath = headers.path();
                method = rawMethod == null ? "" : rawMethod.toString();
                path = rawPath == null ? "" : rawPath.toString();
            } else if (!headersFrame.isEndStream()) {
                // Trailing headers của demo chỉ được chấp nhận ở cuối request.
                ctx.close();
                return;
            }

            if (headersFrame.isEndStream()) {
                respond(ctx);
            }
            return;
        }

        if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            if (!receivedHeaders) {
                ctx.close(); // DATA không được đi trước HEADERS của request.
                return;
            }
            int size = data.content().readableBytes();
            if (size > MAX_BODY_BYTES - bodyBytes) {
                // Giới hạn per-stream; dừng/reset stream, không đóng parent.
                ctx.close();
                return;
            }
            bodyBytes += size; // Demo không giữ payload.
            if (data.isEndStream()) {
                respond(ctx);
            }
            return;
        }

        if (frame instanceof Http2ResetFrame) {
            ctx.close(); // Client đã reset stream này.
        }
    }

    private void respond(ChannelHandlerContext ctx) {
        if (responded) {
            return;
        }
        responded = true;

        boolean ok = "GET".equals(method) && "/health".equals(path);
        String status = ok ? "200" : "404";
        String body = ok ? "ok\n" : "not found\n";
        int id = ctx.channel() instanceof Http2StreamChannel
            ? ((Http2StreamChannel) ctx.channel()).stream().id()
            : -1; // EmbeddedChannel trong test không có HTTP/2 stream ID.

        Http2Headers headers = new DefaultHttp2Headers().status(status);
        headers.set("content-type", "text/plain; charset=utf-8");
        headers.set("x-demo-stream", Integer.toString(id));

        // HEADERS chưa kết thúc chiều gửi; DATA cuối sẽ kết thúc response.
        ctx.write(new DefaultHttp2HeadersFrame(headers, false));
        ByteBuf content = ctx.alloc().buffer(body.length());
        try {
            content.writeCharSequence(body, StandardCharsets.UTF_8);
        } catch (RuntimeException | Error error) {
            content.release(); // Lỗi ở bước prepare trước khi handoff.
            ctx.close();
            throw error;
        }
        ctx.writeAndFlush(new DefaultHttp2DataFrame(content, true))
           .addListener(future -> {
               if (!future.isSuccess()) {
                   ctx.close();
               }
               // Không release content: DATA đã handoff cho outbound.
           });
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof Http2ResetFrame) {
            ctx.close();
            return;
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Phân loại/ghi metric lỗi của stream này; không đóng parent tùy tiện.
        ctx.close();
    }
}
~~~

**Mục đích của demo:** minh họa stream isolation, HEADERS/DATA và `END_STREAM`. Nó không triển khai đầy đủ routing, request validation, gRPC, upload streaming hoặc HTTP cache. Response có header `x-demo-stream` để tiện quan sát hai stream nhận ID khác nhau; production nên cân nhắc có công khai stream ID cho client hay không.

### Trách nhiệm với inbound DATA

`SimpleChannelInboundHandler<Http2StreamFrame>` mặc định gọi auto-release sau `channelRead0`. `Http2DataFrame` là một `ByteBufHolder` reference-counted; handler **không** gọi thêm `data.release()` trong callback và **không** giữ `data.content()` để đọc sau callback. Nếu cần chuyển payload sang worker async, copy hoặc `retain()` trước, rồi bảo đảm release reference thêm trên mọi nhánh kết thúc/cancel.

### Trạng thái header và trailer

HEADERS đầu chứa pseudo-headers của request. HEADERS phía cuối có thể chứa **trailers** và mang `END_STREAM=true`; không tạo request mới khi gặp trailers. Trong demo, trailers hợp lệ chỉ được coi là kết thúc input. Protocol thực còn cần validate các trailer được phép và tính nhất quán của `content-length`, `:authority`, `:scheme`, `:method` và `:path` theo RFC 9113.

## 8. Pipeline cho từng stream bằng ChannelInitializer

Một initializer thường không chỉ gắn business handler; nó còn có thể cài auth, tracing, deadline và HTTP object adapter dành riêng cho một request.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;

final class PerStreamInitializer extends ChannelInitializer<Channel> {
    @Override
    protected void initChannel(Channel streamChannel) {
        streamChannel.pipeline()
            // Các handler có state nên tạo mới cho từng stream.
            // .addLast("auth", new StreamAuthHandler())
            // .addLast("deadline", new StreamDeadlineHandler())
            .addLast("business", new StreamRequestHandler());
    }
}
~~~

Các handler được comment chỉ là vị trí mở rộng, không phải class có sẵn. Chúng phải giới hạn thời gian/CPU và không chặn EventLoop. Nếu cần truy cập trạng thái chung của nhiều stream (ví dụ rate limit theo tài khoản hoặc connection), dùng service thread-safe hoặc attribute của **parent** có đồng bộ phù hợp; không nhét mọi state vào static mutable field của một stream handler.

| Handler | Nên nằm ở đâu? | Lý do |
| --- | --- | --- |
| `SslHandler` | Parent | TLS được thiết lập một lần cho TCP connection, không cho mỗi stream. |
| `Http2FrameCodec` | Parent | Framing/SETTINGS/HPACK/connection flow control. |
| `Http2MultiplexHandler` | Parent | Tạo/định tuyến child Channels. |
| Tracing connection, SETTINGS observer | Parent | Thuộc tính và sự kiện cấp connection. |
| Validation request, auth, timeout của request | Stream | Mỗi request có metadata, deadline và result riêng. |
| `Http2StreamFrameToHttpObjectCodec` | Stream, nếu muốn API `HttpObject` | Biến stream frame thành các HTTP object thông dụng. |
| Body limit, routing, gRPC stream handling | Stream | Không được trộn payload giữa các stream. |

**Không dùng raw `ByteBuf` làm outbound cuối của stream pipeline.** Theo Javadoc `Http2MultiplexHandler`, những write tới head của child pipeline phải là `Http2StreamFrame`. Có thể đưa `ByteBuf` cho một encoder **nằm trong child pipeline** nếu encoder chuyển nó thành `Http2DataFrame` trước khi chạm head; nếu không, write sẽ thất bại.

## 9. Chương trình server HTTPS/HTTP2 tối thiểu với ALPN

Đoạn sau tập trung vào cấu hình parent và child pipeline dùng **Netty 4.2 NIO + Java 17**. Để demo cục bộ, dùng `SelfSignedCertificate`; tuyệt đối không dùng chứng chỉ tự ký không được kiểm tra thay cho hệ thống trust/certificate management của production.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2Settings;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.util.SelfSignedCertificate;

public final class H2DemoServer {
    static SslContext newTlsContext(SelfSignedCertificate cert)
            throws Exception {
        return SslContextBuilder
            .forServer(cert.certificate(), cert.privateKey())
            .applicationProtocolConfig(new ApplicationProtocolConfig(
                ApplicationProtocolConfig.Protocol.ALPN,
                ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
                ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
                ApplicationProtocolNames.HTTP_2))
            .build();
    }

    static ChannelInitializer<SocketChannel> connectionInitializer(
            SslContext tls) {
        return new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ch.pipeline().addLast("tls", tls.newHandler(ch.alloc()));
                ch.pipeline().addLast("alpn",
                    new ApplicationProtocolNegotiationHandler(
                            ApplicationProtocolNames.HTTP_1_1) {
                        @Override
                        protected void configurePipeline(
                                ChannelHandlerContext ctx, String protocol) {
                            if (!ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                                // Demo này không cung cấp fallback HTTP/1.1.
                                ctx.close();
                                return;
                            }

                            Http2Settings limits = new Http2Settings()
                                .maxConcurrentStreams(100L)
                                .maxHeaderListSize(16 * 1024L);

                            ctx.pipeline()
                                .addLast("h2-frame",
                                    Http2FrameCodecBuilder.forServer()
                                        .initialSettings(limits)
                                        .build())
                                .addLast("h2-streams",
                                    new Http2MultiplexHandler(
                                        new PerStreamInitializer()));
                        }
                    });
            }
        };
    }

    public static void main(String[] args) throws Exception {
        SelfSignedCertificate cert = new SelfSignedCertificate("localhost");
        EventLoopGroup boss = new MultiThreadIoEventLoopGroup(
            1, NioIoHandler.newFactory());
        EventLoopGroup workers = new MultiThreadIoEventLoopGroup(
            NioIoHandler.newFactory());

        try {
            SslContext tls = newTlsContext(cert);
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childHandler(connectionInitializer(tls));

            Channel listener = server.bind("127.0.0.1", 8443)
                .syncUninterruptibly().channel();
            Runtime.getRuntime().addShutdownHook(
                new Thread(() -> listener.close().syncUninterruptibly()));
            System.out.println("Demo HTTPS/h2 listening on 127.0.0.1:8443");
            listener.closeFuture().syncUninterruptibly();
        } finally {
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
            cert.delete();
        }
    }
}
~~~

Đặt `H2DemoServer`, `PerStreamInitializer` và `StreamRequestHandler` trong cùng package. Tất cả dependencies Netty phải đồng phiên bản 4.2 tương thích với JDK/runtime đã chọn.

**Điểm cần hiểu:**

1. Parent TCP Channel nhận `SslHandler` một lần, thực hiện TLS/ALPN, rồi cài `Http2FrameCodec` và `Http2MultiplexHandler`.
2. Khi có stream inbound mới, `PerStreamInitializer` cài `new StreamRequestHandler()` cho child Channel đó; không lặp TLS/HPACK decoder cho mỗi stream.
3. `maxConcurrentStreams(100L)` được trao đổi qua SETTINGS, không thay thế connection-level và application-level admission control.
4. `server.bind()` và `closeFuture().syncUninterruptibly()` chỉ được chờ ở main/lifecycle thread, không trong EventLoop callback.
5. Demo bind loopback và dùng chứng chỉ tự ký cho môi trường thử nghiệm. Production cần chứng chỉ tin cậy, cấu hình TLS, giám sát ALPN, bảo vệ DoS và graceful GOAWAY/drain.

### Chạy thử

Sau khi biên dịch với Netty 4.2 và chạy server, có thể dùng:

~~~bash
# Chỉ dùng -k để kiểm tra chứng chỉ tự ký của demo cục bộ.
curl --http2 -k -i https://localhost:8443/health
curl --http2 -k -i https://localhost:8443/missing
~~~

Kết quả mong đợi: endpoint `/health` trả HTTP/2 200 và thân `ok`; endpoint khác trả 404. Client phải hỗ trợ HTTP/2 qua ALPN (có build curl/libcurl không hỗ trợ HTTP/2 thì lệnh này không hoạt động); kiểm tra negotiated protocol bằng output verbose khi cần. Không dùng `-k` đối với server production.

## 10. Một TCP connection, nhiều stream: request/response đan xen

Giả sử client gửi ba request trên cùng TLS connection:

~~~text
Parent TCP Channel P
  H2 stream #1: GET /slow     HEADERS END_STREAM
  H2 stream #3: GET /health   HEADERS END_STREAM
  H2 stream #5: GET /items    HEADERS END_STREAM

Mỗi child có handler state riêng:
  channel stream#1 -> handler#1: gọi dịch vụ chậm
  channel stream#3 -> handler#3: phản hồi nhanh
  channel stream#5 -> handler#5: query

Thứ tự phản hồi có thể là:
  #3 HEADERS + DATA END_STREAM
  #5 HEADERS + DATA END_STREAM
  #1 HEADERS + DATA END_STREAM
~~~

Multiplexing **không** có nghĩa callback business ở một connection được chạy trên ba thread song song. Nếu cả ba child được phục vụ bởi một EventLoop, một handler block sẽ làm các stream khác trên connection bị chậm dù protocol cho phép interleaving.

### Tại sao request state phải per stream?

Nếu lưu `currentPath`, `currentBody`, `requestId` và `startNanos` vào một handler duy nhất của parent, HEADERS stream#3 có thể ghi đè dữ liệu HEADERS stream#1 trước khi DATA stream#1 đến. Ngay cả khi code không có data race ở mức thread, vẫn có **logical race giữa các stream**.

Giải pháp là tạo một `StreamRequestHandler` cho mỗi stream, hoặc lập bản đồ state theo stream ID với lifecycle và giới hạn rõ ràng. Pipeline per-stream thường dễ đọc, dễ test và tự dọn state hơn so với map lớn trên connection.

## 11. Client: tạo outbound stream bằng Http2StreamChannelBootstrap

Ở client HTTP/2, parent Channel dùng `Http2FrameCodecBuilder.forClient()` và một `Http2MultiplexHandler`. Khi muốn phát request mới trên connection đã thương lượng HTTP/2, tạo stream **bất đồng bộ** qua `Http2StreamChannelBootstrap`.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.util.concurrent.Future;

// parent: kết nối TCP/TLS đã ALPN=h2 và cài FrameCodec + MultiplexHandler.
Http2StreamChannelBootstrap streams =
    new Http2StreamChannelBootstrap(parent)
        .handler(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel streamChannel) {
                streamChannel.pipeline()
                    .addLast(new ClientStreamResponseHandler());
            }
        });

Future<Http2StreamChannel> opening = streams.open();
opening.addListener(done -> {
    if (!done.isSuccess()) {
        System.err.println("Cannot open stream: " + done.cause());
        return;
    }
    Http2StreamChannel child = opening.getNow();
    Http2Headers headers = new DefaultHttp2Headers()
        .method("GET")
        .scheme("https")
        .authority("localhost")
        .path("/health");

    // HEADERS mang END_STREAM=true vì GET không có request body.
    child.writeAndFlush(new DefaultHttp2HeadersFrame(headers, true))
        .addListener(write -> {
            if (!write.isSuccess()) {
                child.close();
            }
        });
});
~~~

`ClientStreamResponseHandler` là response handler ở phần sau. Snippet giả định `parent` đã kết nối và đã cài H2 handlers; không gọi `open()` khi TCP/TLS vẫn chưa sẵn sàng cho h2. `open()` trả `Future<Http2StreamChannel>`, **không** phải `ChannelFuture` của bind/connect; không được block EventLoop bằng `sync()` để chờ.

### Handler đọc response ở client

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;
import java.nio.charset.StandardCharsets;

final class ClientStreamResponseHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headers = (Http2HeadersFrame) frame;
            System.out.println("Response status: " + headers.headers().status());
            // HEADERS có thể là END_STREAM nếu response không có body.
        } else if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            String part = data.content().toString(StandardCharsets.UTF_8);
            System.out.println("DATA: " + part);
            // Base class auto-release frame sau callback.
        }
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close(); // Chỉ stream này; connection được quản lý riêng.
    }
}
~~~

Đây là handler chỉ để minh họa; production không nên in từng DATA chunk trên EventLoop hoặc giả định một DATA frame là một text chunk UTF-8 hợp lệ. Để decode text UTF-8 khi ký tự có thể bị chia giữa nhiều DATA frames, cần decoder streaming đúng charset hoặc tích lũy có giới hạn rồi decode sau.

### Một request = một outbound child Channel

Mỗi lần gọi `streams.open()` tạo một stream Channel mới, sau đó gửi HEADERS mở stream. Nếu application muốn 10 request concurrent trên **một connection**, gọi open/gửi 10 bộ HEADERS và xử lý Future của từng stream; không tạo 10 TCP connections chỉ để tránh viết stream handler.

Không tự gán stream ID khi sử dụng `Http2StreamChannel`: Netty gắn stream với frame khi write ở child pipeline. Nếu dùng trực tiếp `Http2FrameCodec` không qua multiplex, việc quản lý `Http2FrameStream` và ID theo API cấp connection là một mô hình khác.

## 12. Từ Http2StreamFrame sang HttpObject

Không phải ứng dụng nào cũng muốn xử lý thô `Http2HeadersFrame`/`Http2DataFrame`. Có thể gắn `Http2StreamFrameToHttpObjectCodec` vào **child stream pipeline**, biến stream frames thành các HTTP object thông thường.

~~~java
final class HttpObjectStreamInitializer extends ChannelInitializer<Channel> {
    @Override
    protected void initChannel(Channel child) {
        child.pipeline()
            .addLast("http2-to-http",
                new Http2StreamFrameToHttpObjectCodec(true))
            .addLast("aggregator",
                new HttpObjectAggregator(64 * 1024))
            .addLast("handler",
                new FullRequestHandler());
    }
}
~~~

`FullRequestHandler` là handler nghiệp vụ xử lý `FullHttpRequest` (phải tự triển khai). `HttpObjectAggregator` có thể gom body đầy đủ theo giới hạn, thuận tiện cho request nhỏ nhưng **không phù hợp với upload/streaming lớn**. Với dữ liệu lớn, xử lý các `HttpContent`/DATA chunks tuần tự và đặt giới hạn tổng bytes, timeout, queue để tránh memory exhaustion.

Các import thường dùng: `ChannelInitializer`, `Channel`, `Http2StreamFrameToHttpObjectCodec`, `HttpObjectAggregator` và handler `FullHttpRequest` của ứng dụng. Đừng thêm `HttpServerCodec` kiểu HTTP/1 vào **cùng child stream pipeline** như thể nó còn đọc raw HTTP/1 bytes.

### Khi nào nên dùng adapter?

| Cách viết | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Native `Http2StreamFrame` | Thấy rõ HEADERS, DATA, END_STREAM; dễ quản lý flow control và streaming. | Business code phải hiểu stream frame semantics. |
| `Http2StreamFrameToHttpObjectCodec` | Tái sử dụng handler viết theo `HttpObject`. | Cần hiểu conversion và khác biệt HTTP/1 vs HTTP/2. |
| Adapter + `HttpObjectAggregator` | Business nhận `FullHttpRequest` dễ dùng. | Memory per stream tăng; không thích hợp body lớn. |
| Custom framing/codec ứng dụng | Có thể tối ưu giao thức cụ thể (ví dụ gRPC). | Cần kiểm tra sâu semantics và giới hạn tài nguyên. |

## 13. END_STREAM, trailers và lifecycle hai chiều

HTTP/2 stream có hai nửa truyền dữ liệu:

~~~text
Client -> Server:
  HEADERS (END_STREAM=false)
  DATA
  DATA    (END_STREAM=true)   <-- client hoàn tất request

Server -> Client:
  HEADERS (END_STREAM=false)
  DATA
  DATA    (END_STREAM=true)   <-- server hoàn tất response
~~~

Nếu request chỉ có headers (ví dụ GET không body), HEADERS đầu có thể mang `END_STREAM=true`. Nếu response không có body, server có thể dùng:

~~~java
Http2Headers ok = new DefaultHttp2Headers().status("204");
ctx.writeAndFlush(new DefaultHttp2HeadersFrame(ok, true));
~~~

`END_STREAM` trên HEADERS cuối còn có thể dùng cho trailer fields; trailers không chứa các request pseudo-headers mới. Trong stream handler, lưu `receivedHeaders`, phân biệt HEADERS đầu và trailer, và không khởi tạo request mới khi nhận trailer.

**Đừng gọi `ctx.close()` ngay sau khi write HEADERS đầu tiên** nếu còn DATA/trailers phải gửi. Đóng child channel trước khi protocol kết thúc có thể dẫn tới RST_STREAM thay vì complete response. Nếu cần cleanup ở cuối, gắn `ChannelFutureListener` để theo dõi write cuối, rồi dựa vào lifecycle stream và trạng thái application.

## 14. Reference counting của Http2DataFrame

`Http2DataFrame` implement `ByteBufHolder` và `ReferenceCounted`, vì nó chứa `ByteBuf` payload. Multiplexing không xóa ownership contract.

| Trường hợp | Hành động đúng |
| --- | --- |
| `SimpleChannelInboundHandler<Http2StreamFrame>` auto-release input | Chỉ đọc data trong callback; không release thêm. |
| `ChannelInboundHandlerAdapter` tiêu thụ DATA, không forward | Gọi `ReferenceCountUtil.release(frame)` sau xử lý. |
| Handler forward `ctx.fireChannelRead(frame)` | Đã bàn giao reference; không release lại ở upstream. |
| Offload DATA sang worker async | `retain()` hoặc copy trước callback kết thúc; release reference bổ sung trong mọi nhánh. |
| Tạo `new DefaultHttp2DataFrame(buf, true)` rồi write | Sau handoff, outbound pipeline quản lý reference. |
| Queue application giữ DATA frame chưa write | Application phải release khi cancel/timeout/stream close. |
| Stream bị RST khi write đang pending | Kiểm tra write Future; không double-release frame đã handoff. |

### Sai lầm thường gặp

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
    if (frame instanceof Http2DataFrame) {
        Http2DataFrame data = (Http2DataFrame) frame;
        processLater(data.content()); // SAI: auto-release sau callback!
    }
}
~~~

Một cách an toàn khi business cần payload rời EventLoop là copy bytes có giới hạn:

~~~java
@Override
protected void channelRead0(ChannelHandlerContext ctx, Http2StreamFrame frame) {
    if (frame instanceof Http2DataFrame) {
        Http2DataFrame data = (Http2DataFrame) frame;
        if (data.content().readableBytes() > 8192) {
            ctx.close(); // Ví dụ giới hạn chunk, không phải giới hạn body tổng.
            return;
        }
        byte[] immutableBytes = new byte[data.content().readableBytes()];
        data.content().getBytes(data.content().readerIndex(), immutableBytes);
        submitBoundedWorker(immutableBytes);
    }
}
~~~

`submitBoundedWorker` là API ứng dụng, phải có bounded queue và rejection/cancel policy. Một chunk nhỏ không có nghĩa toàn body nhỏ; dùng thêm bộ đếm tổng bytes **trên từng stream**. Việc copy sang heap cũng tiêu thụ memory, nên cần giới hạn kích thước và số task đồng thời.

### Tại sao không release cả DATA và content?

`Http2DataFrame.release()` quản lý reference của content holder. Nếu gọi cả `data.release()` lẫn `data.content().release()` cho cùng một ownership, có thể double-release. Tương tự, nếu đã chuyển frame outbound cho Netty, không release trong write Future listener.

## 15. Flow control: stream window và connection window

HTTP/2 có flow control của DATA ở cả **stream** và **connection**. Mỗi stream có window riêng; parent connection cũng có tổng window. HEADERS, SETTINGS, PING và nhiều control frames không chịu DATA flow control giống DATA payload.

~~~text
Ứng dụng tạo DATA cho stream #1 ──┐
                                 ├─> HTTP/2 scheduler/flow control
Ứng dụng tạo DATA cho stream #3 ──┘        |
                                    stream window #1/#3
                                    connection window
                                          |
                                        TCP send
~~~

Javadoc `Http2MultiplexHandler` lưu ý `child.isWritable()` phản ánh trạng thái writable của stream theo flow-control window của nó, **không hiểu đầy đủ connection-level window**. Nếu ứng dụng bỏ qua writability và gửi lượng DATA lớn liên tục, các write có thể bị dồn về parent.

### Backpressure đúng nghĩa

1. Giới hạn DATA chunk size, ví dụ mỗi chunk vài KiB hoặc theo schema/cấu hình.
2. Khi `child.isWritable()==false`, tạm dừng producer hoặc queue bounded của stream.
3. Trong `channelWritabilityChanged()`, chỉ tiếp tục một lượng vừa phải.
4. Quản lý tổng outbound pending bytes và worker queue trên toàn parent/service.
5. Không blocking EventLoop khi đợi HTTP/2 window tăng; dùng callback.

Ví dụ handler phát từng chunk không giới hạn khi Channel unwritable là một memory bug, dù stream khác vẫn có thể hoạt động. Cũng đừng coi `isWritable()==true` là bảo đảm mọi write sẽ thành công, vì connection có thể đóng hoặc peer gửi GOAWAY/RST.

### Inbound flow control và AUTO_STREAM_FLOW_CONTROL

Netty 4.2 có `Http2StreamChannelOption.AUTO_STREAM_FLOW_CONTROL`: khi bật, framework tự sinh `Http2WindowUpdateFrame` theo semantics của option khi frame được chuyển tới pipeline. Nếu tắt, ứng dụng phải tự quản lý WINDOW_UPDATE phù hợp theo số bytes đã tiêu thụ, tránh deadlock hoặc peer gửi vô hạn.

**Quan trọng:** auto window update khi giao frame tới pipeline **không tương đương** xác nhận xử lý nghiệp vụ ở worker đã xong. Một handler đưa DATA vào queue async không giới hạn vẫn có thể OOM. Muốn true backpressure, phải giới hạn queue và có chính sách read/window rõ ràng; không tự ý tắt auto flow control nếu chưa hiểu consumption accounting.

## 16. RST_STREAM: lỗi chỉ ảnh hưởng một stream

Nếu một request vượt giới hạn body hoặc không còn cần thiết, server có thể đóng child `Http2StreamChannel`. Netty sẽ gửi `RST_STREAM` với mã `CANCEL` khi cần để kết thúc stream đó. Việc đóng **child** không mặc nhiên đóng parent TCP connection; các stream khác có thể tiếp tục.

~~~text
Connection P (vẫn mở)
   Stream #1  -> RST_STREAM(CANCEL) -> closed
   Stream #3  -> HEADERS/DATA ...    -> still active
   Stream #5  -> HEADERS/DATA ...    -> still active
~~~

Trong `StreamRequestHandler` phía trên, `ctx.close()` ở nhánh vượt `MAX_BODY_BYTES` chỉ đóng child Channel. Nếu muốn reset với HTTP/2 error code cụ thể, xem `Http2FrameStreamException` hoặc gửi `Http2ResetFrame` thích hợp theo API; không dùng `GOAWAY` để báo một lỗi request thông thường.

### Kiểm soát lỗi theo đúng phạm vi

| Sự kiện | Phạm vi mong muốn | Hành động |
| --- | --- | --- |
| Request invalid, body quá dài | Một stream | Trả status thích hợp khi còn khả thi hoặc RST_STREAM; dọn state stream. |
| Client hủy request | Một stream | Nhận reset, hủy worker/timer của request đó. |
| Write Future một stream fail | Thường stream | Phân loại failure, dọn state, không đóng parent nếu không cần. |
| Connection protocol error / TLS failure | Parent connection | Đóng connection theo policy; mọi child bị ảnh hưởng. |
| Server shutdown/drain | Connection | GOAWAY khi phù hợp, chờ stream còn active đến deadline rồi đóng parent. |

Netty có thể thông báo `Http2ResetFrame` hoặc `Http2GoAwayFrame` tới child pipeline qua user event. **Không giả định mọi reset đều đi qua `channelRead0()`:** cần xử lý cả lifecycle và user events nếu giữ worker/timer gắn với stream.

### Cleanup theo stream

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cancelStreamWork();
    releaseUnsentStreamBuffers();
    ctx.fireChannelInactive();
}

@Override
public void handlerRemoved(ChannelHandlerContext ctx) {
    cancelStreamWork();
    releaseUnsentStreamBuffers();
}
~~~

`cancelStreamWork()` và `releaseUnsentStreamBuffers()` là logic ứng dụng, phải **idempotent**. Chỉ release những buffer ứng dụng còn sở hữu; DATA frames đã `writeAndFlush()` thì để Netty quản lý. Một stream bị reset không được làm rò rỉ queue của nó hay hủy nhầm công việc stream khác.

## 17. GOAWAY và quản lý vòng đời connection

`GOAWAY` là sự kiện cấp connection cho biết endpoint đang dừng nhận stream mới hoặc gặp lỗi. Nó gắn `lastStreamId` để peer xác định những stream nào có thể đã được xử lý và cần retry; phải tuân thủ quy tắc retry/idempotency của HTTP application.

~~~mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as Netty Server / Parent Channel
    participant A as Stream #1
    participant B as Stream #3
    C->>S: HEADERS stream #1
    C->>S: HEADERS stream #3
    S->>C: GOAWAY(lastStreamId = ...)
    Note over S: Không nhận stream mới theo policy
    S->>A: Drain response đã bắt đầu
    S->>B: Drain hoặc cancel theo deadline
    S->>C: Đóng TCP sau khi drain/timeout
~~~

Khi nhận GOAWAY ở client:

1. Không phát outbound stream mới trên parent connection đang draining.
2. Đánh dấu những request cần retry theo stream ID và trạng thái xử lý thực tế.
3. Chỉ retry tự động khi request **an toàn/idempotent theo thiết kế**, hoặc có idempotency key.
4. Theo dõi những stream đang active cho đến khi hoàn tất, timeout hoặc bị reset.
5. Mở HTTP/2 connection mới nếu cần phục vụ request tiếp.

Trong server, đóng parent socket ngay khi muốn ngừng nhận stream mới có thể hủy các response đang chạy. Graceful shutdown cần thực thi chính sách GOAWAY và deadline, sau đó mới close parent. `Http2FrameCodecBuilder.gracefulShutdownTimeoutMillis(...)` là một trong các API để xem xét, nhưng không thay thế việc dừng nhận request mới và chờ công việc business/worker kết thúc.

## 18. Stream lifecycle và channelInactive

Vòng đời thường gặp của một stream inbound:

~~~text
HEADERS mở stream
  -> tạo Http2StreamChannel + per-stream pipeline
  -> channelActive (trên child)
  -> HEADERS / DATA / trailers
  -> END_STREAM phía client
  -> server gửi HEADERS / DATA / END_STREAM
  -> child channelInactive / handlerRemoved
  -> cleanup state/request/workers
~~~

Thứ tự callback thực tế có thể khác theo timing, reset, lỗi, half-closed state và queue inbound đang chờ đọc. `channelInactive()` là tín hiệu cleanup lifecycle của child, nhưng không phải "ACK người dùng đã nhận response".

### Các nguyên tắc đóng/mở

- **Đóng child Channel:** ảnh hưởng một stream, có thể gửi RST_STREAM khi cần.
- **Đóng parent TCP Channel:** ảnh hưởng toàn bộ stream trên connection; tránh làm vậy cho lỗi validation của một request.
- **Mỗi stream có deadline:** deadline request không được tự động timeout connection khác.
- **Worker async:** khi stream đóng, hủy worker nếu có thể; kết quả muộn không được write lên child đã inactive.
- **Không giữ child Channel mãi:** xóa registry, timer, references và metrics khi lifecycle kết thúc.
- **Không block EventLoop:** ngay cả khi mỗi stream có pipeline riêng, các stream cùng parent vẫn chia sẻ tài nguyên xử lý.

HTTP/2 stream ID không được tái sử dụng tùy tiện trên cùng connection. Khi server muốn gửi request outbound mới, dùng `Http2StreamChannelBootstrap` thay vì tự "reuse" một child Channel đã đóng.

## 19. Giới hạn tài nguyên cho nhiều stream đồng thời

Một connection có thể chứa nhiều stream; tấn công DoS hoặc client tải lớn có thể khiến server dùng quá nhiều RAM/CPU dù chỉ có một socket.

| Ngân sách/giới hạn | Vì sao cần? | Vị trí áp dụng |
| --- | --- | --- |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Hạn chế số active stream mà peer được thông báo. | FrameCodec SETTINGS cấp connection. |
| Header list size / HPACK limits | Ngăn header quá lớn và tốn tài nguyên giải nén. | HTTP/2 codec/validation ở connection. |
| Body bytes trên từng stream | Ngăn upload/request body vô hạn. | Per-stream handler/decoder. |
| Deadline request/stream | Ngăn stream treo mãi. | Timer per-stream. |
| Outbound queue per stream | Ngăn peer đọc chậm làm tích lũy DATA. | Stream producer/backpressure. |
| Total outstanding bytes per connection | Nhiều stream nhỏ cộng dồn vẫn lớn. | Parent/service quota. |
| Tổng active connections | Mỗi connection có TLS/HPACK/flow-control state. | Server admission control. |
| Worker queue / concurrency | Bảo vệ CPU/JDBC/external dependencies. | Bounded executor/service semaphore. |

### Một mô hình memory đơn giản

~~~text
Memory sử dụng bởi HTTP/2 service
  ≈ số connections × fixed connection state (TLS, HPACK, ... )
  + tổng state của tất cả active streams
  + tổng DATA/queue đang chờ
  + decoder cumulation / native buffers / worker payload
~~~

Đây là **mô hình sizing**, không phải công thức chuẩn Netty. Mỗi stream nhỏ vẫn có handler, state, timer và queue; 1.000 stream chờ dữ liệu có thể tiêu thụ đáng kể bộ nhớ dù số socket TCP thấp.

### Header validation và bảo mật

HTTP/2 dùng pseudo-headers như `:method`, `:path`, `:scheme`, `:authority`. Đừng tin rằng mọi frame đến business đều có đầy đủ giá trị hợp lệ nếu đã thay đổi validation settings. Validate method/path, routing, header size, trailer policy và user permissions. Tránh header injection, path normalization bất nhất giữa gateway/backend, request smuggling do downgrade/upstream conversion, và HTTP/2 flood qua HEADERS/CONTINUATION/RST/PING.

Không chia sẻ authentication context mutable giữa những stream của các user khác nhau chỉ vì chúng dùng chung connection (đặc biệt với proxy/multi-tenant deployments). Scope của security principal và authorization phải phù hợp protocol và kiến trúc trust của hệ thống.

## 20. Khi nào dùng multiplex handler, khi nào không?

| Nhu cầu | Hướng tiếp cận |
| --- | --- |
| HTTP/2 server xử lý nhiều request trên một TLS connection | `Http2FrameCodec` + `Http2MultiplexHandler` + per-stream handler. |
| HTTP/2 client gửi nhiều request đồng thời | Client FrameCodec/Mux + `Http2StreamChannelBootstrap` cho mỗi request. |
| Chuyển HTTP/2 thành `HttpObject` cho business handler cũ | `Http2StreamFrameToHttpObjectCodec` trên child, thêm aggregation nếu body nhỏ và bounded. |
| HTTP/1.1 keep-alive thuần túy | `HttpServerCodec`/HTTP/1 pipeline; không cần H2 multiplex. |
| gRPC trên HTTP/2 | Dùng stack gRPC/HTTP2 codec tương thích; quản lý stream/frame và deadlines đúng protocol gRPC. |
| UDP datagram | Datagram transport; không dùng H2 stream multiplex để xử lý datagram. |
| HTTP/3 | Dùng QUIC/HTTP3 stack tương ứng; không nhầm H2 over TCP với H3 over QUIC. |

`Http2MultiplexCodec`/`Http2MultiplexCodecBuilder` đã deprecated trong Netty 4.2. Việc trộn API cũ với tổ hợp FrameCodec + MultiplexHandler dễ gây hiểu nhầm về handler ownership và pipeline; khi viết mới nên ưu tiên API được tài liệu phiên bản đang dùng khuyến nghị.

## 21. EmbeddedChannel: kiểm thử logic tách biệt của các stream

`EmbeddedChannel` rất hữu ích để kiểm tra từng stream handler khi nhận HEADERS/DATA mà không cần mở TCP socket. Tuy nhiên, `EmbeddedChannel` thông thường **không phải** một `Http2StreamChannel` thực sự. `StreamRequestHandler` ở phần 7 đã dùng `instanceof Http2StreamChannel`: trong test cô lập handler, ID được thay bằng `-1`; trên child stream thật, handler đọc ID từ `stream().id()`.

### Test hai stream độc lập

Test dưới đây tạo hai `EmbeddedChannel` chứa **hai instance** handler khác nhau. Stream A gửi HEADERS nhưng chưa END_STREAM, trong khi stream B hoàn tất trước:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;

public final class StreamPipelineIsolationTest {
    private static DefaultHttp2HeadersFrame request(
            String path, boolean endStream) {
        return new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers()
                .method("GET")
                .scheme("https")
                .authority("localhost")
                .path(path),
            endStream
        );
    }

    static void assertResponse(
            EmbeddedChannel ch, String status, String expectedBody) {
        Object h = ch.readOutbound();
        Object d = ch.readOutbound();
        try {
            if (!(h instanceof Http2HeadersFrame)) {
                throw new AssertionError("Thiếu outbound HEADERS");
            }
            if (!(d instanceof Http2DataFrame)) {
                throw new AssertionError("Thiếu outbound DATA");
            }
            Http2HeadersFrame headers = (Http2HeadersFrame) h;
            Http2DataFrame data = (Http2DataFrame) d;
            if (!status.contentEquals(headers.headers().status())) {
                throw new AssertionError("HTTP status không đúng");
            }
            if (!data.isEndStream()) {
                throw new AssertionError("DATA cuối phải END_STREAM");
            }
            String actual = data.content().toString(StandardCharsets.UTF_8);
            if (!expectedBody.equals(actual)) {
                throw new AssertionError("Body không đúng: " + actual);
            }
        } finally {
            ReferenceCountUtil.release(h);
            ReferenceCountUtil.release(d);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel streamA =
            new EmbeddedChannel(new StreamRequestHandler());
        EmbeddedChannel streamB =
            new EmbeddedChannel(new StreamRequestHandler());
        try {
            // A còn chờ END_STREAM của request.
            streamA.writeInbound(request("/health", false));
            if (streamA.readOutbound() != null) {
                throw new AssertionError("A không được trả quá sớm");
            }

            // B kết thúc trước, trả 404 ngay.
            streamB.writeInbound(request("/missing", true));
            assertResponse(streamB, "404", "not found\n");

            // A chỉ hoàn tất khi DATA END_STREAM xuất hiện.
            streamA.writeInbound(new DefaultHttp2DataFrame(true));
            assertResponse(streamA, "200", "ok\n");
        } finally {
            streamA.finishAndReleaseAll();
            streamB.finishAndReleaseAll();
        }
        System.out.println("Stream state isolation: PASS");
    }
}
~~~

**Kiểm thử xác nhận:** state của handler A không bị HEADERS của B ghi đè; A chưa có END_STREAM thì không phản hồi; B có thể hoàn tất trước A; outbound DATA frame được release sau khi test lấy ownership ra khỏi outbound queue.

**Kiểm thử không xác nhận:** TLS/ALPN, HTTP/2 preface, HPACK, MAX_CONCURRENT_STREAMS, interleaving trên wire, RST_STREAM thật hoặc flow control cấp connection. Những phần đó cần integration test với parent `Http2FrameCodec` và `Http2MultiplexHandler` thực.

## 22. Integration test: hai stream trên cùng kết nối

Một integration test đáng tin cậy cần tạo **một** HTTP/2 parent TCP/TLS connection, sau đó mở nhiều outbound stream. Dùng `Http2StreamChannelBootstrap` để tạo hai child channel và gửi hai request:

~~~text
Parent Channel P (TLS/ALPN=h2)
  StreamChannel A -- HEADERS GET /health END_STREAM -->
  StreamChannel B -- HEADERS GET /missing END_STREAM -->

Server:
  PerStreamInitializer -> handler A -> 200
  PerStreamInitializer -> handler B -> 404

Khẳng định:
  stream A.parent() == stream B.parent() == P
  stream A.stream().id() != stream B.stream().id()
  response A và response B không bị trộn
  mỗi stream có closeFuture/lifecycle riêng
~~~

### Danh sách điều cần kiểm tra

1. TLS handshake hoàn tất, ALPN negotiated `h2` chứ không phải `http/1.1`.
2. Parent có `Http2FrameCodec` và `Http2MultiplexHandler` đúng thứ tự.
3. Tạo ít nhất hai outbound stream và gửi HEADERS đầu tiên trên từng child.
4. Quan sát stream IDs được cấp hợp lệ và không trùng trong cùng connection.
5. Cho một stream xử lý chậm (ví dụ có simulated delay bất đồng bộ), stream khác vẫn hoàn thành trước.
6. Reset stream chậm; xác nhận request/worker của stream nhanh không bị hủy theo.
7. Đóng parent; xác nhận các child Channel còn lại nhận lifecycle close và cleanup.
8. Thử SETTINGS_MAX_CONCURRENT_STREAMS nhỏ để xác nhận behavior admission/queue hoặc failure theo cấu hình.
9. Thử DATA lớn/peer đọc chậm để quan sát connection/stream flow-control và bounded queues.
10. Dùng deadline cho integration test, không để test treo vô hạn nếu peer không gửi END_STREAM.

Lưu ý: một số công cụ HTTP client mở thêm TCP connection khi chạy nhiều request. Không kết luận multiplex thành công chỉ vì hai request song song đều trả 200. Cần xác minh **cùng parent Channel** và **khác stream ID**.

## 23. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| Client nhận protocol error ngay đầu kết nối | Không thương lượng ALPN/h2, gửi HTTP/1.1 vào cổng h2 hoặc thiếu preface. | Kiểm tra TLS, ALPN, h2c và handler order. |
| Stream handler không nhận request | Thiếu `Http2FrameCodec`, thiếu `Http2MultiplexHandler` hoặc sai thứ tự. | Cài codec rồi multiplex trên parent. |
| Request của stream A bị trộn với stream B | Business handler giữ mutable request state trên parent/shared handler. | Tạo state handler mới theo stream. |
| `ByteBuf` ghi trực tiếp qua child bị từ chối | Child head cần `Http2StreamFrame`. | Bọc `DefaultHttp2DataFrame` hoặc cài outbound encoder phù hợp. |
| `IllegalReferenceCountException` | DATA đã auto-release rồi vẫn được dùng, hoặc double-release. | Copy/retain đúng thời điểm; release đúng owner. |
| Stream bị close sau write HEADERS | Đóng child sớm khi còn DATA hoặc protocol yêu cầu reset. | Gửi HEADERS/DATA/END_STREAM và theo dõi Future cuối. |
| `child.isActive()==true` nhưng HEADERS outbound fail | Child đã đăng ký EventLoop nhưng stream chưa mở thành công trên wire. | Kiểm tra write Future HEADERS và stream ID. |
| Stream lớn làm connection chậm/OOM | Bỏ qua stream writability và connection flow-control. | Chunk nhỏ, bounded queue, hạn mức tổng connection. |
| `maxConcurrentStreams` không giải quyết hết DoS | SETTINGS không giới hạn tổng connection, total bytes, CPU/worker queue. | Kết hợp admission, per-stream body limit và timeout. |
| `GOAWAY` được coi như lỗi request cá biệt | GOAWAY là connection-level signal. | Ngừng stream mới trên connection, drain/retry đúng policy. |
| Reset một request làm mọi request mất | Đóng parent Channel thay vì child stream. | Phân loại stream lỗi vs connection lỗi. |
| Đọc UTF-8 DATA ra ký tự lỗi | Text decode từng DATA chunk độc lập trong khi ký tự bị chia. | Dùng streaming UTF-8 decoder hoặc bounded aggregation. |
| `HttpObjectAggregator` làm tăng RAM đột biến | Mỗi stream giữ toàn body trước khi xử lý. | Giảm size limit hoặc dùng streaming handler. |
| Client xử lý response trước khi body kết thúc | Không kiểm tra `isEndStream()`. | Theo dõi HEADERS, DATA và END_STREAM/trailers. |
| Tắt auto flow control khiến stream đứng yên | Không gửi WINDOW_UPDATE đúng consumption. | Chỉ tắt khi có kế hoạch flow control và tests. |
| Request hết hạn nhưng worker vẫn chạy | Không hủy tác vụ trên child close/reset. | Deadline, cancellation token và cleanup trong channelInactive. |
| Không thấy event của connection trong child | SETTINGS/PING là connection scoped, không phải request data. | Đặt observer trên parent đúng vị trí. |
| Dùng `Http2MultiplexCodecBuilder` trong code mới | API cũ đã deprecated. | Ưu tiên FrameCodecBuilder + MultiplexHandler. |

## 24. Bài tập thực hành

1. **Vẽ pipeline:** mô tả parent Channel gồm TLS/ALPN, FrameCodec, MultiplexHandler; vẽ ba child pipeline cho ba stream trên cùng TCP connection.
2. **Stream state:** tạo một handler mới cho từng stream, thêm `requestId` và `startNanos`; kiểm tra HEADERS/DATA xen kẽ không trộn dữ liệu.
3. **GET không body:** gửi HEADERS `END_STREAM=true`, trả HEADERS + DATA `END_STREAM=true` và giải thích kết thúc hai chiều.
4. **POST streaming:** tích lũy body bytes trên từng stream với giới hạn 64 KiB; phản hồi khi DATA cuối mang END_STREAM.
5. **Trailers:** gửi HEADERS đầu, DATA và HEADERS cuối `END_STREAM=true`; bảo đảm không khởi tạo request thứ hai.
6. **HTTP object adapter:** thêm `Http2StreamFrameToHttpObjectCodec(true)` và xử lý `FullHttpRequest` sau aggregator bounded.
7. **Flow control:** tạo producer gửi DATA nhiều chunk; tạm dừng khi `isWritable()==false` và tiếp tục khi writable.
8. **Reset isolation:** reset stream A trong khi B đang chạy; xác nhận B tiếp tục và state/worker A được dọn.
9. **GOAWAY:** mô phỏng server drain; không mở stream mới, xử lý request đang chạy tới deadline.
10. **Client bootstrap:** mở 5 outbound stream qua một `Http2StreamChannelBootstrap` trên cùng parent; quan sát stream IDs sau HEADERS.
11. **Reference counting:** đọc `Http2DataFrame` bằng `SimpleChannelInboundHandler` và handler adapter; so sánh trách nhiệm release.
12. **TLS:** kiểm tra ALPN h2, thử một client chỉ hỗ trợ HTTP/1.1 và xác nhận server demo từ chối thay vì parse sai.
13. **Memory quota:** đặt đồng thời per-stream body cap, max streams, worker queue limit và total connection pending bytes.
14. **EmbeddedChannel:** chạy `StreamPipelineIsolationTest`, mở rộng thêm case DATA vượt giới hạn và cleanup.

## 25. Câu hỏi tự đánh giá

1. **Một HTTP/2 connection có thể có bao nhiêu TCP socket?** Trong ví dụ h2 over TCP này, một connection gắn với một TCP socket nhưng chứa nhiều stream logic.
2. **Http2FrameCodec đặt ở đâu?** Parent TCP ChannelPipeline.
3. **Http2MultiplexHandler có vai trò gì?** Tạo/routing một child `Http2StreamChannel` cho mỗi HTTP/2 stream.
4. **Mỗi stream cần TLS handler riêng không?** Không; TLS hoạt động ở cấp parent TCP connection.
5. **Vì sao cần handler mới per stream?** Để state request/body/deadline không bị trộn giữa các stream.
6. **`Http2StreamChannel.isActive()` có chứng minh HEADERS outbound đã được peer chấp nhận chưa?** Không.
7. **Outbound child pipeline được viết gì?** `Http2StreamFrame`, ví dụ `DefaultHttp2HeadersFrame` và `DefaultHttp2DataFrame`.
8. **`END_STREAM` có đóng TCP socket không?** Không; nó đóng một chiều của một stream.
9. **Client tạo outbound stream bằng API nào?** `Http2StreamChannelBootstrap.open()` trên parent h2 connection.
10. **`Http2DataFrame` cần release không?** Có ownership reference-counted; ai consume phải release, trừ khi handler auto-release đã đảm nhiệm.
11. **RST_STREAM khác GOAWAY thế nào?** RST_STREAM tác động stream; GOAWAY báo trạng thái kết thúc/drain ở cấp connection.
12. **`isWritable()` của child nhìn thấy toàn bộ connection window không?** Không; cần thêm hạn mức parent và tổng queue.
13. **`AUTO_STREAM_FLOW_CONTROL` tắt có an toàn mặc định không?** Không; application phải quản lý WINDOW_UPDATE đúng.
14. **Khi nào dùng adapter `Http2StreamFrameToHttpObjectCodec`?** Khi muốn dùng handlers nhận `HttpObject` trên child stream.
15. **Tại sao body aggregator không tốt cho upload lớn?** Nó giữ toàn body trong memory cho tới giới hạn/hoàn tất.
16. **`SETTINGS_MAX_CONCURRENT_STREAMS` thay thế toàn bộ rate limiting không?** Không; chỉ là một điều kiện ở cấp HTTP/2 connection.
17. **Kiểm thử hai EmbeddedChannel có chứng minh multiplex qua wire không?** Không; cần integration test parent codec/mux với hai child streams.
18. **Khi một child stream timeout có nên đóng parent không?** Thường không; đóng/reset child theo policy, trừ lỗi connection-level thực sự.

**Tiêu chí hoàn thành:** Bạn vẽ và cài được parent H2 pipeline với `Http2FrameCodec + Http2MultiplexHandler`, tạo `ChannelInitializer`/handler riêng cho từng stream, gửi/nhận HEADERS/DATA/END_STREAM đúng ownership, hiểu RST_STREAM/GOAWAY và flow control, và kiểm thử được stream isolation trên cùng connection.

## 26. Tài liệu tham khảo chính thức

- [Netty 4.2 — `Http2MultiplexHandler`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html): child stream channels, reference counting, stream writability, reset events.
- [Netty 4.2 — `Http2FrameCodec`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2FrameCodec.html) và [`Http2FrameCodecBuilder`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html): connection frame codec và builder server/client.
- [Netty 4.2 — `Http2StreamChannel`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamChannel.html): Channel logic của một HTTP/2 stream.
- [Netty 4.2 — `Http2StreamChannelBootstrap`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html): tạo outbound stream và Future.
- [Netty 4.2 — `Http2StreamFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamFrame.html), [`Http2HeadersFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2HeadersFrame.html), [`Http2DataFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2DataFrame.html): HEADERS, DATA, END_STREAM và ownership.
- [Netty 4.2 — `DefaultHttp2HeadersFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/DefaultHttp2HeadersFrame.html) và [`DefaultHttp2DataFrame`](https://netty.io/4.2/api/io/netty/handler/codec/http2/DefaultHttp2DataFrame.html): tạo outbound stream frames.
- [Netty 4.2 — `Http2StreamFrameToHttpObjectCodec`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html): adapter cho `HttpObject`.
- [Netty 4.2 — `Http2Settings`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2Settings.html), [`Http2StreamChannelOption`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2StreamChannelOption.html): SETTINGS và stream flow control.
- [Netty 4.2 — `Http2FrameStreamException`](https://netty.io/4.2/api/io/netty/handler/codec/http2/Http2FrameStreamException.html): lỗi có phạm vi stream và reset semantics.
- [Netty 4.2 — `ApplicationProtocolNegotiationHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html) và [`SslContextBuilder`](https://netty.io/4.2/api/io/netty/handler/ssl/SslContextBuilder.html): TLS/ALPN.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): unit test pipeline, không thay thế test HTTP/2 wire-level.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): stream lifecycle, frames, flow control, settings và error handling.

> **Ghi nhớ:** `Http2FrameCodec` xử lý một HTTP/2 **connection**; `Http2MultiplexHandler` tách các `Http2StreamChannel`, mỗi channel có **pipeline và state riêng**. HEADERS/DATA/END_STREAM là câu chuyện của từng stream; SETTINGS/GOAWAY và flow control connection cần quản lý ở parent. Không block EventLoop, không bỏ qua backpressure và không double-release DATA frames.
