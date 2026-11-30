# TLS ALPN và cơ chế thiết lập HTTP/2 được hỗ trợ trong Netty

Một server TCP có thể hỗ trợ cả **HTTP/1.1** và **HTTP/2** trên cùng một cổng HTTPS. Tuy nhiên, hai giao thức này không dùng chung bộ giải mã: HTTP/1.1 bắt đầu bằng request line và headers dạng văn bản, còn HTTP/2 dùng **connection preface, binary frames, SETTINGS, streams và flow control**. Nếu server chọn sai codec, dữ liệu đầu tiên sau TLS có thể bị hiểu sai hoàn toàn. Vì vậy, việc quyết định **cài pipeline nào sau khi TLS handshake hoàn tất** là một phần thiết yếu của HTTP/2.

**ALPN (Application-Layer Protocol Negotiation)** là TLS extension cho phép client quảng bá các application protocols nó hỗ trợ, chẳng hạn `h2` và `http/1.1`, để hai phía thống nhất giao thức sử dụng trên kết nối TLS. Trong Netty, `SslHandler` xử lý TLS; `ApplicationProtocolNegotiationHandler` hỗ trợ chọn pipeline sau handshake dựa vào kết quả ALPN. Nếu thương lượng được `h2`, ứng dụng cấu hình HTTP/2 codec và xử lý stream; nếu `http/1.1`, ứng dụng cấu hình HTTP/1.1 codec. Chính sách khi không có ALPN hoặc khi peer không hỗ trợ HTTP/2 phải được thiết kế rõ: **cho phép fallback** hay **bắt buộc HTTP/2**.

Bài thuộc chương **HTTP/2 và mở rộng** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; quản lý `ByteBuf`/reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop. Trọng tâm bài này là **TLS ALPN và cơ chế thiết lập HTTP/2 được hỗ trợ**, từ mô hình thương lượng tới pipeline, kiểm thử và vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ALPN chọn application protocol trong **TLS handshake**, không phải HTTP header sau khi đã gửi request.
2. Phân biệt các token `h2`, `http/1.1` và `h2c`; biết khi nào mỗi cơ chế thích hợp.
3. Mô tả đường đi TCP connect → TLS handshake/ALPN → chọn HTTP codec → HTTP/2 preface/SETTINGS → streams.
4. Cấu hình `SslContextBuilder.applicationProtocolConfig(...)` ở client và server bằng Netty 4.x.
5. Dùng `SslHandler` và `ApplicationProtocolNegotiationHandler` để lựa chọn giữa HTTP/2 và HTTP/1.1.
6. Phân biệt `Http2FrameCodec`, `Http2MultiplexHandler`, `Http2StreamChannel` và `Http2StreamFrameToHttpObjectCodec`.
7. Xử lý HTTP/2 request theo từng stream mà không nhầm stream Channel với TCP Channel.
8. Hiểu vai trò của pseudo-headers, HTTP/2 frames, SETTINGS và HTTP/2 connection preface.
9. Thiết kế fallback `http/1.1` có kiểm soát hoặc chính sách **h2-only**.
10. Biết vì sao TLS certificate/hostname validation, phiên bản TLS, cipher suites và ALPN không thể xem độc lập.
11. Phân biệt TLS+ALPN với HTTP/2 cleartext prior knowledge và các đường upgrade lịch sử.
12. Phân tích các lỗi: không có ALPN, negotiation mismatch, TLS handshake failure, codec sai, HTTP/2 flow-control stall, stream resets.
13. Kiểm thử router chọn protocol, HTTP handler được dùng lại trên stream và TLS ALPN bằng integration tests thực.
14. Tránh chặn EventLoop hoặc giữ `ByteBuf` ngoài vòng đời handler/stream.

**Kiến thức nền:** Java 11+, HTTP/1.1, TLS, `ServerBootstrap`, `ChannelPipeline`, `ChannelFuture` và Netty 4.1. Các đoạn Java minh họa kiến trúc trên Netty 4.x; các tên class và behavior cần kiểm chứng với dependency version khi bước Content QA/build được thực hiện.

## 2. Vì sao HTTP/2 cần cơ chế chọn protocol?

Một cổng HTTPS có thể nhận request từ hai loại client:

~~~text
Client cũ                  HTTPS port :8443                 Server
   |                              |                             |
   +-- TLS + ALPN http/1.1 ------>|----> HttpServerCodec ------>|
   |                              |                             |
Client hỗ trợ HTTP/2            |                             |
   +-- TLS + ALPN h2 ----------->|----> Http2FrameCodec ------>|
                                      + Http2MultiplexHandler
~~~

**Không thể** đưa byte stream của HTTP/2 trực tiếp vào `HttpServerCodec` và kỳ vọng nó đọc được HTTP/2 frames. Ngược lại, HTTP/1.1 request line `GET /... HTTP/1.1` không phải HTTP/2 connection preface. Việc chọn codec phải diễn ra **trước khi decode application bytes**.

### 2.1. HTTP/1.1 và HTTP/2 có wire format khác nhau

| Thuộc tính | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Request/response wire format | Start line + headers dạng văn bản + body framing | Binary frames có cấu trúc |
| Đa luồng request trên một TCP connection | Pipelining có giới hạn và thứ tự response | Multiplexing nhiều streams |
| Metadata | HTTP/1.1 headers | HTTP/2 header blocks với pseudo-headers và HPACK |
| Flow control | Dựa nhiều vào TCP và app policy | HTTP/2 có flow control theo stream và connection |
| Header `Connection` | Có nghĩa theo HTTP/1.1 | Connection-specific headers không được gửi theo HTTP/2 |
| Body framing | `Content-Length`/chunked transfer coding | DATA frames, END_STREAM; không dùng HTTP/1.1 chunked transfer coding |
| Codec Netty cơ bản | `HttpServerCodec`/`HttpClientCodec` | `Http2FrameCodec` và stream handlers |

ALPN chỉ **chọn protocol**. Nó không tự cấu hình tất cả handlers HTTP/2, không làm HTTP/2 requests tự trở thành `FullHttpRequest`, và không xác nhận backend nghiệp vụ đang khỏe.

## 3. ALPN là gì và diễn ra lúc nào?

ALPN được định nghĩa tại **RFC 7301**. Client gửi danh sách các **application protocol identifiers** hỗ trợ trong TLS handshake. Server chọn một protocol được phép theo chính sách chung, và kết quả được truyền theo cơ chế TLS tương ứng.

~~~mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as HTTPS Server
    C->>S: TCP connect
    C->>S: TLS ClientHello + ALPN [h2, http/1.1]
    S-->>C: TLS handshake + selected ALPN h2
    Note over C,S: Chứng chỉ / trust / hostname được kiểm tra
    Note over C,S: TLS handshake thành công
    C->>S: HTTP/2 client connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS
    C->>S: HEADERS(:method=GET,:path=/health) stream 1
    S-->>C: HEADERS(:status=200), DATA, END_STREAM
~~~

Chi tiết ALPN extension được trao đổi khác nhau giữa TLS 1.2 và TLS 1.3, nhưng ở tầng Netty bạn thường **quan sát kết quả sau TLS handshake** qua `SslHandler.applicationProtocol()` hoặc handler chuyên dụng.

### 3.1. ALPN identifiers thường gặp

| Identifier | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `h2` | HTTP/2 trên TLS | Protocol identifier dùng trong ALPN |
| `http/1.1` | HTTP/1.1 trên TLS | Có thể làm fallback |
| `h2c` | HTTP/2 cleartext | **Không** phải token dùng để thay `h2` trong TLS ALPN |
| `h3` | HTTP/3 | Chạy trên QUIC, không cùng luồng TLS-over-TCP của bài |

**Không tự gửi HTTP request với `Upgrade: h2c` trên một TLS connection mà cho rằng nó tương đương ALPN.** `h2` được chọn ở TLS handshake; `h2c` thuộc triển khai HTTP/2 không có TLS, và những đường nâng cấp HTTP/1.1 lịch sử phải được xét riêng.

### 3.2. Ai chọn protocol?

Client quảng bá một danh sách. Server lựa chọn dựa trên **giao thức hai phía cùng hỗ trợ** và policy. Nếu client chỉ hỗ trợ `http/1.1`, server có thể chọn HTTP/1.1 nếu được phép; nếu client quảng bá `h2` và `http/1.1`, server có thể chọn `h2` nếu server/policy hỗ trợ.

**Thứ tự client quảng bá không có nghĩa server luôn phải chọn phần tử đầu tiên.** Việc lựa chọn còn tùy implementation/policy, và kết quả mới là nguồn sự thật để cấu hình pipeline.

### 3.3. Không có protocol chung thì sao?

Một kết nối có thể thất bại trong TLS handshake hoặc hoàn tất mà không có ALPN được chọn, tùy peers và TLS policy. Ứng dụng cần quyết định:

- **Dual-protocol endpoint:** có thể fallback HTTP/1.1 nếu được phép và không xảy ra lỗi TLS security.
- **H2-only endpoint:** không chấp nhận thiếu `h2`; đóng connection và ghi rõ nguyên nhân.
- **Unsupported selection:** không cố parse một protocol khác; đóng connection và phân loại lỗi.

Không tạo một fallback plaintext khi TLS đã thất bại; đó là downgrade bảo mật không được phép.

## 4. Phân biệt bốn giai đoạn ready

~~~mermaid
stateDiagram-v2
    [*] --> TCP_CONNECTING
    TCP_CONNECTING --> TLS_HANDSHAKING: transport connected
    TCP_CONNECTING --> FAILED: connect error
    TLS_HANDSHAKING --> PROTOCOL_SELECTED: TLS and ALPN success
    TLS_HANDSHAKING --> FAILED: certificate/cipher/handshake error
    PROTOCOL_SELECTED --> H2_INITIALIZING: selected h2
    PROTOCOL_SELECTED --> H1_READY: selected http/1.1
    H2_INITIALIZING --> H2_READY: HTTP/2 preface/SETTINGS handled
    H2_INITIALIZING --> FAILED: protocol error
    H1_READY --> CLOSED: connection close
    H2_READY --> CLOSED: GOAWAY / transport close
    FAILED --> CLOSED: cleanup
~~~

Các tín hiệu không đồng nghĩa:

| Sự kiện | Đã biết | Chưa thể khẳng định |
| --- | --- | --- |
| `connectFuture.isSuccess()` | TCP connection thành công | TLS hoặc HTTP/2 ready |
| `channelActive` | Transport Channel active | Handshake hoàn tất |
| `SslHandler.handshakeFuture().isSuccess()` | TLS handshake thành công | HTTP/2 settings/streams đã được xử lý |
| `SslHandler.applicationProtocol()` = `h2` | Đã thương lượng HTTP/2 qua ALPN | Server business có thể trả mọi request |
| HTTP/2 initial SETTINGS đã xử lý | Có HTTP/2 connection state | Một stream cụ thể đã authorized và có capacity |
| HEADERS/response hoàn tất | Một request stream đã có response | Request khác chắc chắn thành công |

**Không nhầm `Channel.isActive()` với `HTTP/2 đã sẵn sàng`.** Một request chỉ nên được tạo khi pipeline đúng codec đã được cài và protocol-level state cho phép.

## 5. HTTP/2 connection preface và SETTINGS

Sau khi `h2` được ALPN chọn trên TLS, client bắt đầu HTTP/2 framing. HTTP/2 có **client connection preface** gồm chuỗi mở đầu đặc biệt và một SETTINGS frame; server gửi SETTINGS frame theo cơ chế preface của server.

~~~text
Client connection preface (ASCII):
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n

Then:
SETTINGS frame

Server's initial HTTP/2 frame:
SETTINGS
~~~

Trong Netty, `Http2FrameCodec` xử lý HTTP/2 connection-level framing/preface/settings. **Không viết chuỗi preface bằng tay** khi đã dùng codec phù hợp; làm vậy có thể tạo preface lặp hoặc làm hỏng framing.

### 5.1. Các frame cần nhận biết

| Frame | Vai trò chính |
| --- | --- |
| `SETTINGS` | Thương lượng HTTP/2 connection parameters |
| `HEADERS` | Request/response headers cho một stream |
| `DATA` | Body bytes của một stream |
| `WINDOW_UPDATE` | Cập nhật flow-control window |
| `RST_STREAM` | Hủy/lỗi của một stream |
| `PING` | Frame cấp connection để kiểm tra round trip |
| `GOAWAY` | Thông báo ngừng nhận stream mới/đóng connection theo policy |
| `CONTINUATION` | Tiếp tục header block khi cần |
| `PRIORITY` | Thông tin ưu tiên theo protocol/phiên bản, không thay thế resource limits |

Các frame liên quan khác không nhất thiết xuất hiện trong ví dụ. Điều quan trọng là **HEADERS/DATA có stream ID**, còn SETTINGS và một số frame là **connection-level**.

### 5.2. Pseudo-headers khác request line của HTTP/1.1

Một HTTP/2 GET request có thể biểu diễn bằng:

~~~text
:method: GET
:scheme: https
:authority: localhost:8443
:path: /health
accept: text/plain
~~~

Không có request line `GET /health HTTP/1.1` trên wire HTTP/2. HTTP/2 response có `:status: 200` thay vì HTTP/1.1 status line.

Header field names của HTTP/2 dùng lowercase; `Connection`, `Keep-Alive`, `Transfer-Encoding: chunked` là những ví dụ không được mang trực tiếp sang HTTP/2 như HTTP/1.1. Trường `te` chỉ có ngoại lệ hẹp với giá trị `trailers` theo HTTP/2 rules.

## 6. Netty HTTP/2: TCP Channel và stream Channels

Trong Netty, thường có hai tầng Channel:

- **Parent TCP Channel:** một kết nối TLS/HTTP/2, có `SslHandler`, `Http2FrameCodec` và `Http2MultiplexHandler`.
- **Child Http2StreamChannel:** một HTTP/2 stream riêng, được Netty quản lý và có pipeline riêng để xử lý request/response của stream đó.

~~~mermaid
flowchart TD
    Socket["TCP Channel / TLS SslHandler"] --> H2Codec["Http2FrameCodec"]
    H2Codec --> Mux["Http2MultiplexHandler"]
    Mux --> S1["Http2StreamChannel #1"]
    Mux --> S3["Http2StreamChannel #3"]
    Mux --> S5["Http2StreamChannel #5"]
    S1 --> Handler1["Stream pipeline / business handler"]
    S3 --> Handler3["Stream pipeline / business handler"]
    S5 --> Handler5["Stream pipeline / business handler"]
~~~

**Đừng gọi `close()` trên parent TCP Channel khi chỉ muốn đóng một request stream.** Stream có thể kết thúc hoặc bị reset riêng, trong khi những stream khác vẫn hoạt động. Ngược lại, parent Channel đóng sẽ ảnh hưởng mọi stream.

### 6.1. Những Netty types thường dùng

| Type | Vai trò |
| --- | --- |
| `SslContext`/`SslHandler` | TLS handshake, ALPN và mã hóa/giải mã TLS |
| `ApplicationProtocolNegotiationHandler` | Chọn pipeline theo negotiated protocol |
| `HttpServerCodec` | HTTP/1.1 server decode/encode |
| `Http2FrameCodec` | HTTP/2 frames và connection state |
| `Http2MultiplexHandler` | Multiplex frames thành stream Channels |
| `Http2StreamChannelBootstrap` | Tạo stream chủ động ở phía client |
| `Http2StreamFrameToHttpObjectCodec` | Chuyển HTTP/2 per-stream frames sang dạng HTTP objects tương tự HTTP/1.1 |
| `HttpObjectAggregator` | Gom body thành FullHttpRequest/Response **nếu được đặt trong stream pipeline** |
| `Http2Settings` | Các cấu hình cấp connection được thương lượng qua SETTINGS |
| `Http2Headers`/`Http2HeadersFrame` | Metadata HTTP/2, có pseudo-headers |
| `Http2DataFrame` | Body bytes của stream |

### 6.2. Http2StreamFrameToHttpObjectCodec là bridge, không phải HTTP/1.1 trên wire

`Http2StreamFrameToHttpObjectCodec(true)` có thể chuyển đổi các frame HTTP/2 của **một stream** thành các `HttpRequest`/`HttpContent` tương ứng để tái sử dụng handler có kiểu HTTP objects.

~~~text
HTTP/2 wire frames
    |
    +-- Http2FrameCodec
    |
    +-- Http2MultiplexHandler
             |
             +-- stream Channel
                      |
                      +-- Http2StreamFrameToHttpObjectCodec(true)
                      +-- HttpObjectAggregator(8 KiB)
                      +-- SimpleChannelInboundHandler<FullHttpRequest>
~~~

HTTP/2 **vẫn là HTTP/2** ở parent Channel. Cầu nối chỉ tạo object model thuận tiện cho handler của từng stream. `HttpServerCodec` **không** được chèn vào mỗi HTTP/2 stream như một bộ parser HTTP/1.1 raw bytes.

### 6.3. Giới hạn khi dùng FullHttpRequest trên stream

Gom body có thể đơn giản hóa API, nhưng mỗi HTTP/2 connection có thể mang nhiều streams đồng thời. Nếu từng stream aggregate một body 8 MiB mà không giới hạn concurrency, RAM có thể tăng rất lớn. Production cần quota tổng concurrent streams, body bytes per stream và aggregate pending bytes, không chỉ một `maxContentLength`.

## 7. Cấu hình SslContextBuilder và ALPN

Netty 4.x dùng `ApplicationProtocolConfig` để mô tả chính sách negotiation.

### 7.1. Tạo ALPN config cho dual protocol

~~~java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;

static ApplicationProtocolConfig alpnConfig() {
    return new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1
    );
}
~~~

Ở đây:

- `Protocol.ALPN`: dùng TLS ALPN.
- `NO_ADVERTISE`: mô tả hành vi khi selector không tìm được protocol phù hợp theo chính sách API.
- `ACCEPT`: cấu hình hành vi của listener ở tầng TLS khi protocol không khớp; **không** thay bước kiểm tra allow-list trong application handler.
- Danh sách `HTTP_2` và `HTTP_1_1`: các protocol ứng dụng mà endpoint có thể hỗ trợ.
- Thứ tự có thể ảnh hưởng lựa chọn theo implementation/provider; kết quả thương lượng phải được xác minh ở runtime.

**Không dùng `SelectedListenerFailureBehavior.ACCEPT` làm lý do chấp nhận bất kỳ protocol lạ nào.** `ApplicationProtocolNegotiationHandler` trong ví dụ vẫn xử lý explicit `h2`/`http/1.1` và đóng khi ngoài policy.

### 7.2. TLS context phía server

~~~java
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import java.io.File;

File certChainPem = new File(args[0]);
File privateKeyPem = new File(args[1]);

SslContext sslContext = SslContextBuilder
    .forServer(certChainPem, privateKeyPem)
    .applicationProtocolConfig(alpnConfig())
    .build();
~~~

Đây là TLS server **thật** chứ không phải plain TCP. Production phải dùng certificate/key hợp lệ, bảo vệ private key, hỗ trợ certificate rotation, cấu hình TLS versions/cipher suites hợp policy và chọn TLS provider có ALPN support.

Không ghi private key, password hoặc certificate secrets vào log. Không hardcode PEM key trong bài hoặc repository.

### 7.3. SslHandler phải đứng trước application protocol handler

~~~java
@Override
protected void initChannel(SocketChannel channel) {
    channel.pipeline()
        .addLast("tls", sslContext.newHandler(channel.alloc()))
        .addLast("alpn",
            new HttpProtocolNegotiationHandler(false));
}
~~~

`newHandler(channel.alloc())` tạo `SslHandler` cho kết nối riêng. Không tái sử dụng một `SslHandler` trên nhiều Channels; TLS engine/state gắn với một connection.

### 7.4. TLS handshake fail thì sao?

Handshake có thể thất bại do trust/certificate, protocol version, cipher, key exchange, handshake timeout hoặc peer ngắt kết nối. Khi đó không có pipeline HTTP hợp lệ để xử lý request. Ghi metric phù hợp, dọn connection và **không fallback sang plaintext HTTP**.

## 8. Chọn pipeline với ApplicationProtocolNegotiationHandler

`ApplicationProtocolNegotiationHandler` được thiết kế để ứng dụng cài các handlers tùy protocol được TLS/ALPN lựa chọn. Một implementation có thể cấu hình:

- `h2` → `Http2FrameCodecBuilder.forServer().build()` + `Http2MultiplexHandler`;
- `http/1.1` → `HttpServerCodec` + `HttpObjectAggregator` + application handler;
- protocol không được hỗ trợ → close;
- nếu policy bắt buộc h2 → không chấp nhận HTTP/1.1 dù TLS có thể negotiate nó.

### 8.1. Protocol choice helper tách riêng để test

~~~java
import io.netty.handler.ssl.ApplicationProtocolNames;

enum ProtocolChoice {
    HTTP2, HTTP1
}

static ProtocolChoice chooseProtocol(
        String negotiated, boolean requireHttp2) {

    if (ApplicationProtocolNames.HTTP_2.equals(negotiated)) {
        return ProtocolChoice.HTTP2;
    }

    if (!requireHttp2 &&
            ApplicationProtocolNames.HTTP_1_1.equals(negotiated)) {
        return ProtocolChoice.HTTP1;
    }

    throw new IllegalArgumentException(
        "Unsupported or forbidden ALPN protocol");
}
~~~

Trong ví dụ, khi `ApplicationProtocolNegotiationHandler` dùng fallback `http/1.1` cho trường hợp không có ALPN, `configurePipeline` vẫn biết được nó đang chọn fallback. Nếu môi trường yêu cầu phân biệt *HTTP/1.1 được ALPN chọn thực sự* với *HTTP/1.1 được fallback do thiếu ALPN*, hãy kiểm tra thêm `SslHandler.applicationProtocol()` và ghi metric/chính sách riêng.

### 8.2. Khi nào dùng h2-only?

- gRPC over HTTP/2 hoặc một API yêu cầu HTTP/2.
- Service mesh/cluster contract đã xác định peer phải hỗ trợ h2.
- Môi trường triển khai có gate phiên bản client và interoperability tests.

Khi ấy, client/server không nên âm thầm chuyển sang HTTP/1.1 nếu điều đó sẽ làm sai semantics. **Cấu hình ALPN và application-level policy đều phải nhất quán.**

## 9. Server Netty đầy đủ: HTTPS với ALPN h2 hoặc http/1.1

Ví dụ sau dùng **một HTTPS listener**. Server quyết định pipeline sau TLS handshake; cả hai đường cuối cùng dùng một handler đơn giản trả nội dung `hello h2` hoặc `hello http/1.1` cho `GET /hello`. HTTP/2 dùng bridge sang `FullHttpRequest` để minh họa khả năng dùng chung business logic.

### 9.1. AlpnHttpServer.java

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.*;
import io.netty.handler.codec.http2.*;
import io.netty.handler.ssl.*;

import java.io.File;
import java.nio.charset.StandardCharsets;

public final class AlpnHttpServer {

    private static final int MAX_BODY_BYTES = 8192;

    static ApplicationProtocolConfig alpnConfig() {
        return new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1);
    }

    enum ProtocolChoice {
        HTTP2, HTTP1
    }

    static ProtocolChoice chooseProtocol(
            String negotiated, boolean requireHttp2) {
        if (ApplicationProtocolNames.HTTP_2.equals(negotiated)) {
            return ProtocolChoice.HTTP2;
        }
        if (!requireHttp2 &&
                ApplicationProtocolNames.HTTP_1_1.equals(negotiated)) {
            return ProtocolChoice.HTTP1;
        }
        throw new IllegalArgumentException(
            "Unsupported or forbidden ALPN protocol");
    }

    static final class HttpProtocolNegotiationHandler
            extends ApplicationProtocolNegotiationHandler {

        private final boolean requireHttp2;

        HttpProtocolNegotiationHandler(boolean requireHttp2) {
            // Fallback nếu TLS handshake hoàn tất mà thiếu ALPN.
            // Với h2-only policy, helper dưới đây sẽ từ chối.
            super(ApplicationProtocolNames.HTTP_1_1);
            this.requireHttp2 = requireHttp2;
        }

        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx,
                String protocol) throws Exception {

            // Không tin một protocol lạ hoặc không cho phép.
            ProtocolChoice choice =
                chooseProtocol(protocol, requireHttp2);

            if (choice == ProtocolChoice.HTTP2) {
                configureHttp2(ctx);
            } else {
                configureHttp1(ctx);
            }
        }

        private void configureHttp2(ChannelHandlerContext ctx) {
            ctx.pipeline().addLast(
                "h2-frame",
                Http2FrameCodecBuilder.forServer().build());

            ctx.pipeline().addLast(
                "h2-multiplex",
                new Http2MultiplexHandler(
                    new ChannelInitializer<Channel>() {
                        @Override
                        protected void initChannel(Channel stream) {
                            // Đây là pipeline của MỘT stream.
                            stream.pipeline()
                                .addLast("h2-to-http",
                                    new Http2StreamFrameToHttpObjectCodec(
                                        true))
                                .addLast("aggregate",
                                    new HttpObjectAggregator(
                                        MAX_BODY_BYTES))
                                .addLast("app",
                                    new HelloHandler(true));
                        }
                    }));
        }

        private void configureHttp1(ChannelHandlerContext ctx) {
            ctx.pipeline()
                .addLast("http1-codec",
                    new HttpServerCodec(
                        4096, 8192, 8192))
                .addLast("http1-aggregate",
                    new HttpObjectAggregator(MAX_BODY_BYTES))
                .addLast("http1-app",
                    new HelloHandler(false));
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Có thể phân loại TLS/ALPN/HTTP errors,
            // không log credentials hoặc raw payload.
            ctx.close();
        }
    }

    static final class HelloHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {

        private final boolean http2;

        HelloHandler(boolean http2) {
            this.http2 = http2;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx,
                FullHttpRequest req) {

            HttpResponseStatus status;
            String text;

            if (!req.decoderResult().isSuccess()) {
                status = HttpResponseStatus.BAD_REQUEST;
                text = "bad request\n";
            } else if (HttpMethod.GET.equals(req.method())
                    && "/hello".equals(req.uri())) {
                status = HttpResponseStatus.OK;
                text = http2
                    ? "hello h2\n" : "hello http/1.1\n";
            } else {
                status = HttpResponseStatus.NOT_FOUND;
                text = "not found\n";
            }

            ByteBuf body = Unpooled.copiedBuffer(
                text, StandardCharsets.UTF_8);

            // Stream bridge biến response object sang
            // HTTP/2 HEADERS/DATA nếu http2=true.
            FullHttpResponse res =
                new DefaultFullHttpResponse(
                    HttpVersion.HTTP_1_1, status, body);

            res.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "text/plain; charset=utf-8");

            HttpUtil.setContentLength(
                res, body.readableBytes());

            boolean keepAlive = true;
            if (!http2) {
                keepAlive = HttpUtil.isKeepAlive(req);
                HttpUtil.setKeepAlive(res, keepAlive);
            }
            // Không thêm Connection header cho HTTP/2.

            ChannelFuture write = ctx.writeAndFlush(res);
            write.addListener(
                ChannelFutureListener.CLOSE_ON_FAILURE);

            if (!http2 && !keepAlive) {
                write.addListener(ChannelFutureListener.CLOSE);
            }
            // HTTP/2 đóng/kết thúc ở cấp stream qua END_STREAM,
            // không đóng parent TCP Channel cho mỗi request.
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Với HTTP/2: ctx là stream child Channel,
            // đóng stream không nhất thiết đóng cả TCP connection.
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println(
                "Usage: java AlpnHttpServer cert.pem key.pem");
            return;
        }

        SslContext serverTls = SslContextBuilder
            .forServer(
                new File(args[0]),
                new File(args[1]))
            .applicationProtocolConfig(alpnConfig())
            .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("tls",
                                serverTls.newHandler(ch.alloc()))
                            .addLast("alpn",
                                new HttpProtocolNegotiationHandler(
                                    false)); // allow HTTP/1.1 fallback
                    }
                });

            Channel listener = bootstrap
                .bind("127.0.0.1", 8443)
                .sync() // Main thread, không phải EventLoop.
                .channel();

            System.out.println(
                "ALPN HTTPS on https://127.0.0.1:8443");

            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 9.2. Cách đọc code

**Khi một TCP connection được accept:**

1. Tạo một `SslHandler` riêng từ `SslContext` của server.
2. Thêm `ApplicationProtocolNegotiationHandler` phía sau TLS.
3. TLS handshake chạy bất đồng bộ trên EventLoop.
4. Handler negotiation nhận kết quả ALPN rồi cài **một** pipeline tương ứng.
5. Với `h2`, HTTP/2 frame codec/multiplexer xử lý connection và tạo stream child Channels.
6. Với `http/1.1`, HTTP server codec và aggregator xử lý request theo HTTP/1.1.
7. Business handler trả full response, nhưng đường outbound đi qua codec của giao thức **đã được chọn**, không phải cùng một wire encoder.

### 9.3. Tránh đặt cả hai parser cùng lúc

Sai:

~~~java
// Sai: hai decoder khác wire format cùng parse một luồng.
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(Http2FrameCodecBuilder.forServer().build());
~~~

ALPN handler phải **chỉ chọn một giao thức** cho connection. Nếu thiết kế h2c cleartext có thể hỗ trợ HTTP/1.1 upgrade, nó cần handler chuyển trạng thái riêng và không đơn giản là đặt hai parser cạnh nhau như trên.

### 9.4. Vì sao HelloHandler dùng HTTP/1.1 object model cho HTTP/2?

`Http2StreamFrameToHttpObjectCodec(true)` tạo các HTTP objects để business handler nhận được `FullHttpRequest` và tạo `FullHttpResponse` sau khi aggregate. Những object chứa `HttpVersion.HTTP_1_1` ở lớp tương thích **không có nghĩa dữ liệu trên TLS wire đã đổi sang HTTP/1.1**. Stream codec chịu trách nhiệm chuyển metadata/body thành HTTP/2 HEADERS/DATA.

Không mang các headers connection-specific hoặc `Transfer-Encoding: chunked` của HTTP/1.1 qua bridge. Với giao thức HTTP/2 tối ưu, có thể xử lý `Http2HeadersFrame` và `Http2DataFrame` trực tiếp thay vì bridge.

### 9.5. Lưu ý về lỗi và kích thước body

`HttpObjectAggregator(MAX_BODY_BYTES)` chạy **mỗi stream**, bảo vệ kích thước full body trên một stream. Nó không tự giới hạn tổng số active streams, số requests, tổng RAM và độ trễ business. HTTP/2 endpoint chịu tải cao cần limits tại cả connection và stream levels.

### 9.6. Chứng chỉ mẫu và tên máy chủ

Server bind `127.0.0.1` chỉ quyết định địa chỉ socket. TLS client phải xác minh hostname/IP theo **SAN của chứng chỉ**. Nếu chứng chỉ chỉ có DNS SAN `localhost`, client nên dùng `https://localhost:8443` và endpoint identification với hostname `localhost`, dù server vẫn bind loopback. Không tắt hostname verification khi URL hoặc certificate không khớp.

## 10. TLS client: ALPN, trust và hostname verification

HTTP/2 client cũng phải cấu hình ALPN. Việc client quảng bá `h2` không đủ: cần chứng thực peer và chờ kết quả handshake.

### 10.1. Cấu hình SslContext ở client

~~~java
import io.netty.handler.ssl.*;
import java.net.InetSocketAddress;
import javax.net.ssl.SSLParameters;

SslContext clientTls = SslContextBuilder.forClient()
    .applicationProtocolConfig(
        new ApplicationProtocolConfig(
            ApplicationProtocolConfig.Protocol.ALPN,
            ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
            ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
            ApplicationProtocolNames.HTTP_2,
            ApplicationProtocolNames.HTTP_1_1))
    .build();

// Bên trong ChannelInitializer<SocketChannel>:
String serverHost = "localhost";
int serverPort = 8443;

SslHandler ssl = clientTls.newHandler(
    ch.alloc(), serverHost, serverPort);

SSLParameters parameters =
    ssl.engine().getSSLParameters();

parameters.setEndpointIdentificationAlgorithm("HTTPS");
ssl.engine().setSSLParameters(parameters);

ch.pipeline().addLast("tls", ssl);
~~~

**Giải thích:**

- `SslContextBuilder.forClient()` tạo client TLS context.
- Trust manager theo runtime/trust store phù hợp phải xác minh chain; có thể cấu hình trust roots riêng khi sử dụng CA nội bộ.
- `newHandler(..., serverHost, serverPort)` cung cấp peer host/port cho engine; các vấn đề SNI/certificate name phải được kiểm chứng theo provider.
- `setEndpointIdentificationAlgorithm("HTTPS")` yêu cầu đối chiếu danh tính endpoint theo quy tắc phù hợp.
- Không dùng `InsecureTrustManagerFactory` hoặc trust-all để bỏ qua lỗi certificate trong production.
- Với self-signed cert trong test, cấu hình certificate **test** vào client trust store thay vì bỏ xác minh.

### 10.2. Theo dõi handshakeFuture

~~~java
SslHandler ssl =
    ctx.pipeline().get(SslHandler.class);

ssl.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        // TLS trust/cert/version/cipher/handshake failure.
        ctx.close();
        return;
    }

    String protocol = ssl.applicationProtocol();

    if (!ApplicationProtocolNames.HTTP_2.equals(protocol)
            && !ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
        // Không có protocol phù hợp theo policy client.
        ctx.close();
        return;
    }

    // Lựa chọn HTTP codec phải được thực hiện
    // một lần theo kết quả ALPN, không gửi HTTP/1.1
    // bytes khi protocol đã chọn là h2.
});
~~~

Đây là đoạn minh họa theo dõi handshake, không phải client đầy đủ: production phải cài codec và xử lý request qua handler phù hợp. Với `ApplicationProtocolNegotiationHandler`, việc chuyển pipeline có thể được làm trong `configurePipeline` và không cần cả hai nơi cùng cài codec.

### 10.3. Khi client yêu cầu h2-only

~~~java
String negotiated = ssl.applicationProtocol();

if (!ApplicationProtocolNames.HTTP_2.equals(negotiated)) {
    // Không gửi request bằng HTTP/1.1 để "thử xem".
    failCaller(new IllegalStateException(
        "HTTP/2 required but ALPN did not select h2"));
    ctx.close();
}
~~~

`failCaller(...)` là hàm của ứng dụng để hoàn tất promise/future lỗi. Không nên tự động retry plaintext nếu TLS negotiation hoặc identity verification thất bại.

## 11. HTTP/2 client gửi request qua stream

Nếu Netty client đã negotiate `h2` và cài:

~~~java
pipeline.addLast(
    "h2-frame",
    Http2FrameCodecBuilder.forClient().build());

pipeline.addLast(
    "h2-multiplex",
    new Http2MultiplexHandler(
        new ChannelInboundHandlerAdapter()));
~~~

thì một HTTP/2 request mới thường được gửi qua một `Http2StreamChannel`, không phải ghi một `FullHttpRequest` như raw TCP message vào parent Channel.

### 11.1. Tạo outbound stream với Http2StreamChannelBootstrap

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http2.*;
import io.netty.util.concurrent.Future;

// parent là TCP/TLS Channel đã thương lượng h2 và
// đã cài Http2FrameCodec + Http2MultiplexHandler.
Http2StreamChannelBootstrap streams =
    new Http2StreamChannelBootstrap(parent)
        .handler(new SimpleChannelInboundHandler<Http2StreamFrame>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx,
                    Http2StreamFrame frame) {
                // HEADERS/DATA của stream response.
                // Content frame là ref-counted; handler auto-release.
            }

            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable error) {
                ctx.close();
            }
        });

Future<Http2StreamChannel> opening = streams.open();

opening.addListener(future -> {
    if (!future.isSuccess()) {
        // Hoàn tất caller promise với nguyên nhân lỗi.
        return;
    }

    Http2StreamChannel stream =
        (Http2StreamChannel) future.getNow();

    Http2Headers headers = new DefaultHttp2Headers()
        .method("GET")
        .scheme("https")
        .authority("localhost:8443")
        .path("/hello");

    stream.writeAndFlush(
        new DefaultHttp2HeadersFrame(headers, true))
        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
});
~~~

`DefaultHttp2HeadersFrame(headers, true)` đánh dấu `END_STREAM` ở HEADERS khi GET không có body. Nếu có body, gửi HEADERS chưa end-stream rồi DATA frame(s), đánh dấu end-stream ở frame cuối.

### 11.2. Hãy phân biệt dòng đời parent và stream

- `parent.close()` ngắt connection HTTP/2 và mọi streams liên quan.
- `stream.close()` tác động tới stream đó.
- Một HTTP/2 request có deadline/response future riêng.
- `GOAWAY` cho biết policy ngừng nhận stream mới hoặc shutdown; không chứng minh mọi stream trước đó đã hoàn tất.
- `RST_STREAM` thường biểu thị stream bị reset/hủy; phải fail promise và release pending buffers của stream.
- Stream IDs là một phần protocol, không phải user ID/credential.

### 11.3. Không dùng .sync() trong callback EventLoop

`streams.open()` trả future bất đồng bộ. Không gọi `opening.sync()` trong `channelActive` hay handler vì EventLoop cần chạy để tạo stream. Dùng listener; khi cần chờ ở main/test thread riêng, có thể `await` với deadline, không block EventLoop.

## 12. ALPN chọn gì và fallback được phép đến đâu?

### 12.1. Bảng các trường hợp

| Client quảng bá | Server hỗ trợ/policy | Kết quả hợp lệ |
| --- | --- | --- |
| `[h2, http/1.1]` | `h2` và `http/1.1` | Chọn h2 hoặc http/1.1 theo policy, cài đúng codec |
| `[http/1.1]` | Có HTTP/1.1 fallback | Chọn http/1.1 |
| `[h2]` | H2-only | Chọn h2 nếu TLS/provider hỗ trợ |
| `[http/1.1]` | H2-only | Không cho gửi HTTP/1.1 request |
| Không có ALPN | Dual-protocol server có fallback | Có thể dùng HTTP/1.1 theo policy rõ ràng |
| Không có ALPN | H2-only | Từ chối/đóng; không suy luận h2 |
| ALPN chọn protocol lạ | Router chỉ hỗ trợ h2/h1 | Từ chối/đóng |
| TLS handshake thất bại | Bất kỳ | Không dùng HTTP parser, không fallback plaintext |

### 12.2. Fallback HTTP/1.1 cần thiết khi nào?

Nhiều HTTPS services phục vụ cả browser/client cũ và client mới. Nếu API endpoint tương thích được cả hai wire protocols, fallback `http/1.1` có thể hợp lý. Nhưng ứng dụng vẫn phải xét các semantics:

- gRPC cần HTTP/2 cho protocol thông thường.
- HTTP/2 multiplexing không tồn tại trên HTTP/1.1 fallback.
- Concurrency/connection pooling khác nhau.
- Connection-specific headers HTTP/1.1 khác HTTP/2.
- Timeouts, flow control và request sequencing khác nhau.

Không chỉ vì ALPN chọn HTTP/1.1 mà tiếp tục dùng một protocol handler được viết độc quyền cho HTTP/2 frames.

### 12.3. Thế nào là downgrade attack?

Một attacker không thể được phép ép client h2-only âm thầm chuyển thành plaintext hoặc một giao thức không đáp ứng policy bảo mật. ALPN được mang trong TLS handshake, nhưng application vẫn cần kiểm tra protocol được chọn, identity/trust và **mức bảo mật tối thiểu**. Với môi trường yêu cầu h2, không tin client chỉ vì nó kết nối tới đúng port 8443.

## 13. h2c: HTTP/2 không dùng TLS

**ALPN dùng trong TLS**, nên không được áp dụng trực tiếp cho một kết nối TCP cleartext. HTTP/2 cleartext thường được nhắc bằng token `h2c`, nhưng cần phân biệt hai cách khởi tạo được hỗ trợ ở các ngữ cảnh khác nhau:

### 13.1. Prior knowledge

Client và server **đã biết trước** đầu bên kia dùng HTTP/2 cleartext (qua cấu hình hoặc thỏa thuận ngoài kết nối). Client gửi HTTP/2 connection preface ngay trên TCP không TLS; server cần pipeline HTTP/2 ngay từ đầu.

~~~text
Client connects to cleartext TCP port
    |
    v
Client sends HTTP/2 preface
    |
    v
Server Http2FrameCodec
    |
    v
HTTP/2 SETTINGS and streams
~~~

Không dùng `SslHandler` hoặc `ApplicationProtocolNegotiationHandler` ở cổng cleartext đó. Vì không có TLS, traffic không được bảo vệ khỏi nghe lén/sửa đổi chỉ vì là HTTP/2.

### 13.2. Legacy HTTP/1.1 Upgrade: h2c

Các triển khai/đặc tả cũ mô tả đường upgrade từ HTTP/1.1 sang HTTP/2 cleartext bằng `Upgrade: h2c` và `HTTP2-Settings`. Netty có các handler hỗ trợ đường này trong những cấu hình phù hợp, chẳng hạn `CleartextHttp2ServerUpgradeHandler` kết hợp HTTP/1.1 codec/upgrade handler.

Tuy nhiên, **RFC 9113 không định nghĩa một cơ chế chung để thương lượng HTTP/2 cho URI `http://`**, và đường upgrade trong RFC 7540 là bối cảnh lịch sử/interop. Vì vậy không mặc định mọi client/server hiện đại hoặc intermediary đều hỗ trợ h2c upgrade. Nếu cần, tài liệu hóa rõ deployment profile, Netty version và kiểm thử interoperability; nếu không, ưu tiên HTTPS+ALPN hoặc h2c prior knowledge trong mạng tin cậy có kiểm soát.

### 13.3. So sánh các đường thiết lập

| Phương án | TLS? | Cách chọn giao thức | Trường hợp dùng |
| --- | --- | --- | --- |
| HTTPS + ALPN `h2` | Có | TLS handshake | HTTP/2 qua HTTPS, phổ biến |
| HTTPS + ALPN `http/1.1` | Có | TLS handshake | HTTP/1.1 fallback |
| h2c prior knowledge | Không | Cấu hình ngoài kết nối | Internal cleartext h2 đã biết trước |
| Legacy HTTP/1.1 Upgrade h2c | Không | Upgrade sequence trong HTTP/1.1 | Tương thích với triển khai cụ thể |
| HTTPS H2-only | Có | ALPN `h2` bắt buộc | API chỉ hỗ trợ HTTP/2 |

**Không lẫn h2c với h3.** HTTP/3 dùng QUIC và TLS handshake tích hợp trong QUIC, có đặc tả/transport khác; Netty HTTP/2 TCP pipeline không giải mã QUIC packets.

## 14. TLS provider, phiên bản TLS và cipher suites

Netty có thể sử dụng các TLS providers như JDK SSL engine hoặc OpenSSL-compatible provider tùy môi trường/dependencies. ALPN cần được provider/runtime hỗ trợ; khả năng và defaults có thể khác nhau theo phiên bản JDK/Netty.

### 14.1. Kiểm tra khả năng trước khi triển khai

- Phiên bản Java có ALPN support phù hợp (Java 11+ là lựa chọn thuận tiện cho demo).
- Netty 4.x dependency có các HTTP/2 classes và TLS provider liên quan.
- TLS context server và client đều quảng bá protocols hợp lệ.
- Certificate, chain và private key được đọc đúng.
- Trust manager/hostname verification được bật ở client.
- TLS 1.2+ được cấu hình theo HTTP/2 security requirements; ưu tiên TLS 1.3 khi phù hợp.
- Với TLS 1.2, tránh cipher suites bị HTTP/2 đặc tả hạn chế/cấm.
- Reverse proxy/LB có thể terminate TLS và thực hiện ALPN ở **hop khác**: xác minh endpoint thật sự được negotiate.

### 14.2. Không chỉ bật h2 trong danh sách ALPN là đã tương thích

Nếu server quảng bá h2 nhưng vẫn cho TLS config không đáp ứng HTTP/2 security constraints hoặc không có HTTP/2 codec, client có thể handshake thành công nhưng gửi request bị lỗi `PROTOCOL_ERROR`/`INADEQUATE_SECURITY`. Phải kiểm thử giao thức **sau handshake**.

### 14.3. Certificate validation vs HTTP/2 readiness

~~~text
TCP connected
  != TLS authenticated
  != ALPN selected h2
  != HTTP/2 SETTINGS processed
  != application request authorized
  != backend request succeeded
~~~

Các bước này có observability và timeout riêng. Không dùng `Channel.isActive()` hoặc handshake success như bằng chứng duy nhất cho business health.

## 15. HTTP/2 flow control và backpressure

HTTP/2 có cơ chế **flow control cấp stream và cấp connection**. Một stream có thể chưa thể gửi DATA do hết window dù parent TCP Channel còn active; các streams khác có thể tiếp tục hoặc cũng bị ảnh hưởng nếu connection window hết.

~~~mermaid
flowchart LR
    Producer["Business producer"] --> Bounded["Bounded stream queue"]
    Bounded --> Window{"Stream & connection<br/>flow-control windows"}
    Window -->|"Có credit"| Frames["DATA frames"]
    Window -->|"Không"| Pause["Pause / wait for WINDOW_UPDATE"]
    Frames --> TCP["TLS / TCP buffers"]
~~~

### 15.1. Hai loại backpressure

| Tầng | Dấu hiệu | Điều cần làm |
| --- | --- | --- |
| HTTP/2 stream window | Không đủ credit gửi DATA trên stream | Đợi cập nhật window, hạn chế queue |
| HTTP/2 connection window | Tổng credit của connection bị giới hạn | Chia sẻ công bằng giữa streams |
| Netty/TCP outbound buffering | `Channel.isWritable()`/watermarks | Throttle producer, bounded pending bytes |
| Business executor | Queue/task saturation | Reject/defer có giới hạn |
| Client chậm nhận | Response deadline/bytes backlog | Cancel stream/timeout theo policy |

Không giả định `isWritable()==true` nghĩa là peer đã nhận DATA hoặc có vô hạn HTTP/2 flow-control credit. HTTP/2 codec xử lý các frame/window theo protocol, nhưng **app vẫn phải đặt giới hạn memory và số work in-flight**.

### 15.2. Không block EventLoop chờ WINDOW_UPDATE

Sai:

~~~java
while (!stream.isWritable()) {
    Thread.sleep(10); // SAI nếu chạy trên EventLoop.
}
~~~

Dùng async listeners, `channelWritabilityChanged`, bounded queues và thư viện APIs phù hợp với HTTP/2. Một request stream chậm không được làm nghẽn toàn bộ worker EventLoop bằng synchronous wait.

### 15.3. Multiplexing không xóa giới hạn TCP

Nhiều streams chung một TCP connection vẫn chia sẻ TCP congestion control, mất gói và socket buffers. HTTP/2 multiplexing giảm một số vấn đề HTTP/1.1 pipelining nhưng không làm biến mất TCP-level head-of-line blocking khi packet loss xảy ra. Nếu yêu cầu transport khác, cần phân biệt HTTP/3/QUIC thay vì coi HTTP/2 là QUIC.

## 16. GOAWAY, RST_STREAM và graceful shutdown

HTTP/2 cho phép server thông báo dừng nhận streams mới qua `GOAWAY` và dùng `RST_STREAM` cho stream cụ thể. Điều này khác việc đóng toàn bộ TCP Channel ngay khi một request hoàn tất.

### 16.1. Khi shutdown server

Một trình tự ở mức ý tưởng:

~~~text
Set draining flag
  |
  +-- Stop accepting new TCP connections
  |
  +-- Send HTTP/2 GOAWAY as appropriate
  |      (last processed stream ID / policy)
  |
  +-- Allow accepted streams to finish within deadline
  |
  +-- Reject new streams according to protocol state
  |
  +-- Close connection after drain or force at deadline
  |
  +-- Release per-stream tasks/ByteBuf/resources
~~~

**Không chỉ gửi GOAWAY rồi giả định mọi response đã được client nhận.** Cần giữ chính sách xử lý stream IDs, write futures, deadline và idempotency.

### 16.2. Một stream bị lỗi không nhất thiết phải đóng connection

- Invalid request frame/stream policy có thể dẫn đến stream reset.
- Connection-level HTTP/2 framing violations có thể cần đóng toàn bộ connection.
- Ứng dụng phải phân biệt lỗi stream với lỗi connection trong metrics và error handling.
- Không gửi response HTTP/1.1 dạng raw bytes vào một HTTP/2 stream đã bị reset.

## 17. Kích thước message và reference counting

HTTP/2 có nhiều streams nhưng dữ liệu vẫn đi qua `ByteBuf`/`ByteBufHolder` reference-counted của Netty. Ví dụ handler dùng `SimpleChannelInboundHandler<FullHttpRequest>` trên **stream pipeline** có auto-release request sau `channelRead0`.

### 17.1. Khi dùng FullHttpRequest trên stream

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    int payloadSize = request.content().readableBytes();

    // Đọc đồng bộ trong callback thì hợp lệ.
    // Không giữ request.content() sau callback
    // nếu chưa copy/retain đúng ownership.
}
~~~

Nếu phải gửi body đến worker pool:

~~~java
ByteBuf bodyCopy =
    request.content().retainedDuplicate();

try {
    boundedExecutor.execute(() -> {
        try {
            // Xử lý bodyCopy; task sở hữu reference này.
            process(bodyCopy);
        } finally {
            bodyCopy.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    bodyCopy.release();
    throw rejected;
}
~~~

`process` và `boundedExecutor` là các thành phần nghiệp vụ giả định; pattern cần mở rộng cleanup cho cancel trước khi Runnable chạy, timeout, stream reset và connection shutdown.

### 17.2. Http2DataFrame trực tiếp

Nếu handler nhận `Http2DataFrame` và đọc `frame.content()`, cần tôn trọng reference counting. Đặt `SimpleChannelInboundHandler<Http2StreamFrame>` với auto-release hoặc tự release đúng contract. **Không giữ một ByteBuf sau callback chỉ vì parent TCP Channel vẫn mở**; stream có thể reset/close độc lập.

### 17.3. Aggregation trên nhiều streams

Giả sử 100 streams song song trên một connection, mỗi stream gom body 1 MiB: chỉ phần body đã có thể chiếm khoảng 100 MiB chưa kể overhead. Vì vậy cần giới hạn:
- Body max per stream.
- Max concurrent streams và active requests.
- Tổng memory/in-flight bytes per connection.
- Deadline cho headers/body/response.
- Backpressure theo stream và connection.
- Resource cleanup khi reset/GOAWAY/timeout.

## 18. Kiểm thử ProtocolChoice bằng JUnit 5

Tách protocol decision thành một hàm thuần giúp kiểm tra fallback/h2-only mà không phải dựng TLS handshake ở mọi test.

### 18.1. Selection table tests

~~~java
import io.netty.handler.ssl.ApplicationProtocolNames;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AlpnProtocolChoiceTest {

    @Test
    void selectsH2WhenNegotiated() {
        assertEquals(
            AlpnHttpServer.ProtocolChoice.HTTP2,
            AlpnHttpServer.chooseProtocol(
                ApplicationProtocolNames.HTTP_2, false));
    }

    @Test
    void allowsHttp11WhenFallbackIsConfigured() {
        assertEquals(
            AlpnHttpServer.ProtocolChoice.HTTP1,
            AlpnHttpServer.chooseProtocol(
                ApplicationProtocolNames.HTTP_1_1, false));
    }

    @Test
    void rejectsHttp11ForH2OnlyEndpoint() {
        assertThrows(IllegalArgumentException.class, () ->
            AlpnHttpServer.chooseProtocol(
                ApplicationProtocolNames.HTTP_1_1, true));
    }

    @Test
    void rejectsUnknownProtocol() {
        assertThrows(IllegalArgumentException.class, () ->
            AlpnHttpServer.chooseProtocol(
                "unsupported-protocol", false));
    }

    @Test
    void rejectsMissingProtocolInStrictSelector() {
        assertThrows(IllegalArgumentException.class, () ->
            AlpnHttpServer.chooseProtocol(null, false));
    }
}
~~~

Test này xác minh **chính sách của application** chứ chưa xác minh provider đã thương lượng ALPN đúng trên wire. Trong production, với fallback được định nghĩa rõ, `ApplicationProtocolNegotiationHandler` có thể truyền vào `http/1.1` khi TLS không chọn ALPN, và helper chọn HTTP1 theo policy; nếu yêu cầu phân biệt hai trường hợp, phải đọc `SslHandler.applicationProtocol()`.

## 19. Kiểm thử handler trên stream và HTTP/1.1 bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra phần xử lý HTTP object *sau bước negotiation*. Với HTTP/2 stream đã qua bridge, handler nhận `FullHttpRequest` giống trong demo; do đó có thể test business handler mà không dựng TLS và HTTP/2 frame decoder.

### 19.1. JUnit test cho handler dùng lại

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AlpnHttpHandlerTest {

    private static FullHttpRequest getHello() {
        FullHttpRequest req = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1,
            HttpMethod.GET,
            "/hello");

        HttpUtil.setContentLength(req, 0);
        return req;
    }

    @Test
    void http11HandlerCreatesPlaintextBodyAndLength() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new AlpnHttpServer.HelloHandler(false));

        try {
            assertFalse(ch.writeInbound(getHello()));

            FullHttpResponse res = ch.readOutbound();
            assertNotNull(res);

            try {
                assertEquals(HttpResponseStatus.OK, res.status());
                assertEquals("hello http/1.1\n",
                    res.content().toString(
                        StandardCharsets.UTF_8));

                assertEquals(
                    res.content().readableBytes(),
                    HttpUtil.getContentLength(res));
            } finally {
                res.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void http2StreamHandlerDoesNotAddConnectionHeader() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new AlpnHttpServer.HelloHandler(true));

        try {
            assertFalse(ch.writeInbound(getHello()));

            FullHttpResponse res = ch.readOutbound();
            assertNotNull(res);

            try {
                assertEquals(HttpResponseStatus.OK, res.status());

                assertEquals("hello h2\n",
                    res.content().toString(
                        StandardCharsets.UTF_8));

                assertFalse(
                    res.headers().contains(
                        HttpHeaderNames.CONNECTION));
            } finally {
                res.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unknownPathHasNotFoundStatus() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new AlpnHttpServer.HelloHandler(true));

        try {
            FullHttpRequest req =
                new DefaultFullHttpRequest(
                    HttpVersion.HTTP_1_1,
                    HttpMethod.GET,
                    "/missing");

            HttpUtil.setContentLength(req, 0);
            assertFalse(ch.writeInbound(req));

            FullHttpResponse res = ch.readOutbound();
            assertNotNull(res);

            try {
                assertEquals(
                    HttpResponseStatus.NOT_FOUND,
                    res.status());
            } finally {
                res.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 19.2. EmbeddedChannel kiểm chứng được điều gì?

- Router quyết định h2/h1 theo protocol name.
- H2-only policy từ chối HTTP/1.1.
- Handler tạo response hợp lệ ở object model.
- FullHttpRequest inbound được auto-release, FullHttpResponse outbound do test sở hữu.
- H2 handler không thêm `Connection` header.
- Business handler không cần mở socket để unit-test logic đơn giản.

### 19.3. Những điều EmbeddedChannel object-level chưa chứng minh

- ClientHello ALPN extension có quảng bá đúng.
- Server thực sự chọn `h2` hoặc `http/1.1`.
- Client xác minh certificate và hostname.
- HTTP/2 connection preface/SETTINGS có framing đúng.
- `Http2FrameCodec` và `Http2MultiplexHandler` xử lý nhiều streams song song.
- WINDOW_UPDATE, GOAWAY, RST_STREAM và flow-control dưới tải.
- TLS implementation có cipher/version phù hợp RFC HTTP/2.
- HTTP/1.1 fallback được codec encode/decode đúng trên socket thật.

Những khía cạnh đó cần integration test với TLS client/server thực và bộ test HTTP/2 framing.

## 20. Kiểm thử tích hợp HTTPS + ALPN

Một integration test tốt cần **hai endpoint thật hoặc hai EmbeddedChannels có bơm TLS bytes qua lại**, với certificate test hợp lệ được trust ở client. Không thay thế certificate validation bằng trust-all.

### 20.1. Test matrix

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Client quảng bá `h2, http/1.1` | Server chọn h2 khi policy hỗ trợ/ưu tiên |
| Client chỉ quảng bá `http/1.1` | Server fallback HTTP/1.1 nếu cho phép |
| Client chỉ quảng bá `h2` | Server chọn h2 hoặc fail handshake theo cấu hình |
| H2-only policy, client HTTP/1.1 | Kết nối không được phục vụ như HTTP/1.1 |
| Không có ALPN, dual endpoint | HTTP/1.1 fallback chỉ khi policy cho phép |
| SNI/hostname không khớp cert | TLS identity verification fail |
| Client không tin CA của server | Handshake fail, không có HTTP request |
| Certificate hết hạn | Client reject |
| TLS provider thiếu ALPN | Test fail sớm/log rõ, không parse sai |
| ALPN h2 + GET /hello | HTTP/2 stream nhận đúng status/body |
| ALPN http/1.1 + GET /hello | HTTP/1.1 response đúng |
| Hai HTTP/2 streams song song | Request/response độc lập |
| Stream bị reset | Chỉ stream đó fail nếu lỗi stream-level |
| GOAWAY trong drain | Không mở stream mới trái policy |
| Outbound window về 0 | Không spin/block EventLoop |
| Oversized per-stream body | Reject theo limit, không giữ memory mãi |

### 20.2. Dùng client kiểm tra protocol thực tế

Nếu có công cụ `curl` build hỗ trợ HTTP/2 và hệ thống có cert hợp lệ:

~~~bash
# Xem TLS ALPN negotiation; certificate vẫn phải được trust.
curl --http2 -v https://localhost:8443/hello

# Ép client HTTP/1.1 để kiểm tra đường fallback.
curl --http1.1 -v https://localhost:8443/hello
~~~

Với certificate test self-signed, cấu hình CA test bằng `--cacert test-ca.pem` thay vì `-k`. Các lệnh trên chỉ là ví dụ thực hành; bài STEP 4 không chạy lệnh hoặc kiểm thử tích hợp. Công cụ `curl --http2` có thể kết thúc bằng HTTP/1.1 nếu server/client không negotiate h2, do đó **phải quan sát ALPN và version trong output**, không coi việc command exit code 0 là bằng chứng HTTP/2.

### 20.3. Nếu muốn h2-only ở client

Client phải kiểm tra negotiated application protocol, rồi fail nếu không phải `h2`. Đừng viết test chỉ assert status 200: server có thể trả 200 qua HTTP/1.1 fallback mà mục tiêu bài muốn xác nhận HTTP/2.

## 21. Troubleshooting những lỗi ALPN/HTTP2 thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xác minh |
| --- | --- | --- |
| TLS thành công nhưng chỉ HTTP/1.1 | Không advertise h2, không hỗ trợ h2, policy server chọn h1 | Log negotiated ALPN/SSL provider/config |
| TLS handshake fail | Certificate/trust/hostname/cipher/version | Log error category, kiểm tra SAN/chain |
| `applicationProtocol()==null` | Peer/provider không negotiate ALPN | Phân biệt fallback/h2-only |
| Client gửi HTTP/2 preface nhưng server parse HTTP/1.1 | Sai pipeline sau ALPN | Chỉ cài HTTP2 codec khi `h2` |
| Server gửi HTTP/1.1 bytes lên h2 stream | Trộn parent/stream codecs | Dùng Http2FrameCodec + stream bridge đúng vị trí |
| H2 client báo PROTOCOL_ERROR | Invalid frames/pseudo-headers/connection headers | Validate HTTP/2 wire and header semantics |
| Chỉ GET đầu tiên thành công | Nhầm TCP Channel với stream Channel hoặc close parent | Per-stream lifecycle |
| h2 stream bị reset khi response còn đang viết | Close/timeout sai, ownership sai | Check write future, END_STREAM/RST_STREAM |
| Nhiều streams làm RAM tăng | Aggregation/concurrency thiếu quota | Per-stream + connection limits |
| DATA viết mãi không hoàn tất | Flow-control windows hoặc peer đọc chậm | WINDOW_UPDATE, pending bytes, app backlog |
| HTTP2 được ALPN chọn nhưng client không gửi request | Chưa cài client codec/bootstrap stream | Check pipeline ready và stream opening |
| Bảo mật thất bại nhưng client dùng HTTP | Fallback plaintext sai policy | Không downgrade TLS on failure |
| HTTP/2 cleartext không chạy ALPN | ALPN thuộc TLS | Dùng h2c prior knowledge/interop profile |
| Legacy Upgrade h2c bị gateway từ chối | Gateway không hỗ trợ upgrade | Dùng HTTPS+ALPN hoặc prior knowledge |
| H2-only chạy ra HTTP/1.1 200 | Kiểm tra `requireHttp2` chưa enforce | Unit test protocol choice và integration |
| Không phân biệt HTTP2 vs HTTP3 | Dùng nhầm QUIC transport | HTTP/3 cần QUIC stack |
| EventLoop lag khi TLS/handler nặng | Blocking work trên EventLoop | Offload có giới hạn, profile lag |
| Client thấy 200 nhưng negotiated h1 | Test chỉ assert application body | Verify TLS ALPN và negotiated version |

## 22. Bảo mật và giới hạn thiết kế

### 22.1. ALPN không phải authentication

ALPN thông báo **application protocol** được dùng, không xác thực user. TLS server certificate validation xác thực danh tính endpoint theo policy; client credentials/user authentication là bước khác.

### 22.2. HTTP/2 không miễn nhiễm DoS

Multiplexing nhiều streams trên cùng connection có thể làm CPU/memory tăng nhanh qua HEADERS, DATA, concurrent streams, HPACK state và request processing. Hạn chế header sizes, active streams, body bytes, worker tasks, outbound buffers và deadlines. Không dùng một connection limit làm giới hạn duy nhất.

### 22.3. TLS termination thay đổi nơi diễn ra ALPN

Nếu load balancer nhận HTTPS và forwarding cleartext HTTP/1.1/HTTP/2 tới Netty server, **ALPN xảy ra ở LB**, không xảy ra ở Netty backend trừ khi backend có TLS riêng. Kiểm tra từng hop và contract của reverse proxy; không suy luận backend HTTP/2 chỉ vì browser hiển thị HTTP/2 ở edge.

### 22.4. Không ghi nội dung nhạy cảm

Ghi metrics protocol ALPN được chọn, TLS versions/cipher errors, HTTP2 frame errors, stream count và latency, nhưng không log Authorization headers, cookies, request bodies hoặc private keys. Đối với TLS error logs, tránh ghi dữ liệu chứng chỉ không cần thiết hoặc stack traces liên tục gây tốn EventLoop.

## 23. Bài tập thực hành

**Bài A — sơ đồ handshake.** Vẽ TCP connect, ClientHello ALPN, TLS handshake, pipeline selection, HTTP/2 connection preface, SETTINGS, HEADERS và DATA. Giải thích tại sao `channelActive` không phải HTTP2-ready.

**Bài B — h2-only.** Đổi `requireHttp2` thành true. Viết tests trường hợp ALPN chọn `http/1.1`, `h2`, null và unsupported protocol. Client nên nhìn thấy lỗi gì?

**Bài C — HTTP/1.1 fallback.** Chạy HTTPS server có cả HTTP2/HTTP1.1, dùng một HTTP/1.1-only client. Kiểm chứng server cài `HttpServerCodec` và không gửi HTTP2 preface vào client đó.

**Bài D — certificate.** Tạo CA/test server certificate có SAN `localhost`, cấu hình trust store client và hostname verification. Kiểm tra fail khi client yêu cầu hostname không khớp.

**Bài E — HTTP2 stream.** Tạo hai HTTP2 streams trên cùng TLS connection, mỗi stream GET endpoint khác nhau. Giải thích vì sao đóng stream 1 không nên tự đóng stream 3.

**Bài F — per-stream handler.** Dùng `Http2StreamFrameToHttpObjectCodec(true)` và `HttpObjectAggregator` để tái sử dụng FullHttpRequest handler. Assert response không chứa `Connection` header.

**Bài G — flow control.** Giảm initial stream window, gửi response lớn. Thiết kế bounded writer không block EventLoop, quan sát WINDOW_UPDATE và timeout.

**Bài H — GOAWAY.** Mô tả kế hoạch graceful shutdown với nhiều streams in-flight. Khi nào dừng accept TCP, gửi GOAWAY, xử lý deadline và đóng parent Channel?

**Bài I — h2c.** So sánh HTTPS+ALPN, prior knowledge h2c và legacy Upgrade h2c. Nêu interoperability constraints và rủi ro bảo mật khi không có TLS.

**Bài J — test matrix.** Tạo integration tests cho h2-only, h1 fallback, missing ALPN, cert mismatch, unknown protocol, multiple streams và reset.

**Bài K — mixed edge/backends.** Browser→LB dùng HTTP/2, LB→Netty dùng HTTP/1.1. Giải thích vì sao backend `SslHandler.applicationProtocol()` có thể không có `h2`, và làm sao quan sát đúng từng hop.

**Bài L — resource management.** Một stream giữ retained ByteBuf trong executor rồi bị RST_STREAM. Đề xuất cách cancel/release đầy đủ, tránh leak và double release.

## 24. Checklist review TLS ALPN và HTTP/2 setup

- [ ] Phân biệt TCP connect, TLS handshake, ALPN selection và application ready.
- [ ] Client quảng bá `h2`, `http/1.1` theo policy.
- [ ] Server chọn application protocol được hỗ trợ; không parse sai wire format.
- [ ] TLS certificate/trust chain và hostname được xác minh.
- [ ] TLS 1.2+/cipher suites/provider đáp ứng HTTP/2 security requirements.
- [ ] Không fallback plaintext khi TLS handshake thất bại.
- [ ] `SslHandler` đứng trước `ApplicationProtocolNegotiationHandler`.
- [ ] `configurePipeline` chỉ cài codec phù hợp protocol đã chọn.
- [ ] `h2` dùng `Http2FrameCodec` và `Http2MultiplexHandler`.
- [ ] HTTP/1.1 fallback dùng `HttpServerCodec`/`HttpClientCodec` theo phía.
- [ ] H2-only policy từ chối `http/1.1`/missing protocol.
- [ ] Không trộn `h2`, `h2c` và `h3`.
- [ ] HTTP/2 preface/SETTINGS do frame codec xử lý, không tự gửi lặp.
- [ ] Stream child Channel khác parent TCP Channel.
- [ ] HTTP/2 pseudo-headers và connection-specific header constraints được tôn trọng.
- [ ] HTTP/2 per-stream body limits và concurrent-stream quotas có policy.
- [ ] Có timeout cho connect, TLS, HTTP2 readiness và business response.
- [ ] Flow control cấp stream/connection được hiểu, producer có backpressure.
- [ ] Không block EventLoop bằng `sync/get/sleep` trong callback.
- [ ] Outbound write futures và ByteBuf ownership có cleanup đúng.
- [ ] GOAWAY, RST_STREAM, stream close và parent close được phân biệt.
- [ ] TLS termination/proxy hops được ghi nhận để diễn giải ALPN.
- [ ] Unit tests cho selection/fallback/h2-only và handler logic.
- [ ] Integration tests xác minh ALPN thực, certificate, HTTP2 frames, multiplexing.
- [ ] Không coi `200 OK` từ h1 fallback là test HTTP2 thành công.
- [ ] Observability có ALPN outcome, TLS errors, stream resets, flow-control stalls.
- [ ] H2c prior knowledge/legacy upgrade chỉ dùng khi deployment profile hỗ trợ.

## 25. Tài liệu tham khảo

- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301) — thiết kế ALPN.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — HTTP/2 framing, connection preface, HTTP/2 over TLS và cleartext considerations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, headers, status semantics.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake và security properties.
- [RFC 7540 — HTTP/2 (obsoleted)](https://www.rfc-editor.org/rfc/rfc7540) — lịch sử của HTTP/2 và h2c Upgrade; dùng để hiểu interop cũ, không thay thế RFC 9113.
- [Netty SslContextBuilder](https://netty.io/4.1/api/io/netty/handler/ssl/SslContextBuilder.html) — cấu hình TLS server/client context.
- [Netty SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html) — TLS handshake future và ALPN result.
- [Netty ApplicationProtocolConfig](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolConfig.html) — ALPN policy.
- [Netty ApplicationProtocolNames](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNames.html) — `h2` và `http/1.1` constants.
- [Netty ApplicationProtocolNegotiationHandler](https://netty.io/4.1/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html) — configurePipeline sau TLS.
- [Netty Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html) — tạo frame codec client/server.
- [Netty Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html) — tạo/multiplex child streams.
- [Netty Http2StreamChannelBootstrap](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html) — mở outbound streams.
- [Netty Http2StreamFrameToHttpObjectCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html) — bridge per-stream frames/HTTP objects.
- [Netty Http2Settings](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2Settings.html) — HTTP/2 SETTINGS.
- [Netty CleartextHttp2ServerUpgradeHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/CleartextHttp2ServerUpgradeHandler.html) — triển khai cleartext prior-knowledge/legacy upgrade.
- [Netty HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html) — HTTP/1.1 codec.
- [Netty HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html) — bounded full-message aggregation.
- [Netty EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — unit testing pipeline.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ByteBuf retain/release và ownership.

**Kết luận:** TLS **ALPN** chọn `h2` hoặc `http/1.1` trong handshake, còn Netty dùng `SslHandler` và `ApplicationProtocolNegotiationHandler` để cài đúng pipeline sau kết quả đó. HTTP/2 cần `Http2FrameCodec`, multiplexed streams, preface/SETTINGS và HTTP/2 framing; HTTP/1.1 fallback cần codec riêng. Ở stream pipeline, `Http2StreamFrameToHttpObjectCodec` có thể giúp tái sử dụng full-message business handler nhưng không biến HTTP/2 wire thành HTTP/1.1. Phải phân biệt HTTPS+ALPN với h2c prior knowledge/legacy upgrade, xác minh certificate/hostname, đặt protocol policy và quản lý flow-control, ByteBuf, stream lifetime, deadline cùng integration tests. Đây là tài liệu STEP 4; Content QA chuyên môn và build/integration tests sẽ được thực hiện ở bước tiếp theo.
