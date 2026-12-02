# Http2FrameCodec và mô hình xử lý frame

## 1. Vì sao xử lý HTTP/2 khác HTTP/1.1?

Trong HTTP/1.1, một request trên TCP thường được mô tả bằng request-line, headers, body và quy tắc xác định ranh giới message. HTTP/2 lại dùng **giao thức nhị phân có frame**: một kết nối TCP/TLS có thể chở đồng thời nhiều **stream**; mỗi stream đại diện cho một luồng trao đổi HTTP độc lập ở tầng protocol.

Ví dụ một mobile app gửi đồng thời request tải cấu hình, ảnh và thông tin tài khoản qua một kết nối HTTP/2. DATA frames của các stream có thể xen kẽ nhau trên cùng TCP connection. Nếu handler chỉ nghĩ “một TCP Channel = một request” hoặc ghép mọi DATA vào một body chung, dữ liệu và phản hồi sẽ bị trộn.

Netty 4.1 cung cấp `Http2FrameCodec` để biểu diễn các frame HTTP/2 bằng những object `Http2Frame` ở pipeline. Kết hợp `Http2MultiplexHandler`, có thể đưa frame theo stream vào những **child stream Channels** riêng để business code có state độc lập hơn.

Bài học **“Http2FrameCodec và mô hình xử lý frame”**, thuộc chương **“HTTP/2 và mở rộng”** của dịch vụ **RUNTIME_NETWORK_ENGINE_NETTY**, tập trung xây dựng client/server mạng bất đồng bộ với Netty; hiểu `EventLoop`, `Channel`, pipeline handler, codec và TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh blocking EventLoop.

Sau bài này, bạn có thể:

1. Giải thích HTTP/2 connection, stream, frame và sự khác biệt với HTTP/1.1 request.
2. Nêu đúng trách nhiệm của `Http2FrameCodec` và `Http2MultiplexHandler`.
3. Phân biệt connection-level frames với stream-level frames.
4. Xử lý `Http2HeadersFrame`, `Http2DataFrame`, `Http2ResetFrame` và các sự kiện đóng stream.
5. Hiểu `END_STREAM`, `RST_STREAM`, `GOAWAY`, SETTINGS và flow-control windows.
6. Cài pipeline Netty dùng TLS ALPN và xử lý riêng từng stream.
7. Quản lý giới hạn headers/body, reference counting, slow streams và backpressure.
8. Viết kiểm thử handler bằng `EmbeddedChannel` và biết phần nào phải integration test.

## 2. Ba đơn vị phải phân biệt: connection, stream và frame

### 2.1. Connection TCP/TLS

Một `SocketChannel` TCP đại diện cho **một kết nối transport** giữa client và server. Nếu dùng HTTPS, `SslHandler` thực hiện mã hóa/giải mã TLS trên kết nối đó. HTTP/2 phía trên TLS sử dụng một connection HTTP/2, mang các stream và connection-level control frames.

Một connection HTTP/2 có bộ thông số SETTINGS, HPACK state, connection flow-control window, quy tắc stream ID và lifecycle riêng. Đóng TCP connection làm tất cả streams trên connection bị ảnh hưởng, nhưng kết thúc một stream **không** đòi đóng TCP connection.

### 2.2. Stream HTTP/2

Stream là đơn vị trao đổi có **stream identifier** trong kết nối. Mỗi stream có state, headers, DATA, trailers, flow-control state và điều kiện kết thúc riêng.

Với client-initiated streams trong HTTP/2, stream IDs thường là **số lẻ**; server-initiated streams dùng **số chẵn** theo quy tắc giao thức (server push hiện ít được dùng và cần capability/policy). Không suy rằng stream ID chỉ cần unique toàn service; nó có nghĩa **trong phạm vi một connection**.

### 2.3. Frame

Một HTTP/2 frame gồm header nhị phân 9 byte cùng payload có độ dài được chỉ ra trong frame header. Loại frame xác định ý nghĩa payload: HEADERS, DATA, SETTINGS, PING, WINDOW_UPDATE, RST_STREAM, GOAWAY, PRIORITY và các loại mở rộng được định nghĩa theo protocol.

```mermaid
flowchart TD
    A["Một TCP/TLS Channel"] --> B["HTTP/2 connection"]
    B --> C["Stream 1: request A"]
    B --> D["Stream 3: request B"]
    B --> E["Stream 5: request C"]
    C --> C1["HEADERS"]
    C --> C2["DATA"]
    C --> C3["END_STREAM"]
    D --> D1["HEADERS + END_STREAM"]
    E --> E1["HEADERS"]
    E --> E2["DATA nhiều frame"]
    E --> E3["RST_STREAM hoặc END_STREAM"]
    B --> F["SETTINGS, PING, GOAWAY, WINDOW_UPDATE"]
```

**Một frame không tương đương một HTTP request.** Một request có thể chỉ có HEADERS kết thúc stream, hoặc có HEADERS + rất nhiều DATA frames + trailers. Ngược lại, một TCP read có thể chứa một phần frame hoặc nhiều frames; `Http2FrameCodec` xử lý parsing/framing nhị phân.

### 2.4. Interleaving: dữ liệu của các stream xen kẽ

```text
Thứ tự frames trên cùng một TCP connection:

HEADERS stream=1  END_STREAM=false
HEADERS stream=3  END_STREAM=true
DATA    stream=1  "part-1"  END_STREAM=false
HEADERS stream=5  END_STREAM=false
DATA    stream=5  "part-A"  END_STREAM=false
DATA    stream=1  "part-2"  END_STREAM=true
DATA    stream=5  "part-B"  END_STREAM=true
```

Đây là ví dụ cấu trúc theo logic; wire thực tế dùng binary frame header và HPACK-encoded headers. Kết thúc stream 1 không đóng stream 5. Một client HTTP/2 còn có thể gửi stream mới trên cùng connection, trừ khi GOAWAY/draining hoặc limits ngăn việc đó.

### 2.5. HTTP/2 vẫn chạy trên TCP byte stream

HTTP/2 multiplexing loại bỏ nhu cầu ứng dụng chờ xong toàn bộ request/response A mới gửi request B trên cùng connection. Tuy nhiên, vì TCP vận chuyển bytes có thứ tự, **packet loss ở TCP vẫn có thể gây head-of-line blocking ở transport layer** cho toàn connection. Không nhầm HTTP/2 multiplexing với QUIC stream transport của HTTP/3.

## 3. Http2FrameCodec làm gì và không làm gì?

### 3.1. Trách nhiệm của codec

`Http2FrameCodec` là handler kết nối ở Netty, chuyển **bytes từ transport** thành frame objects và chuyển frame objects outbound thành bytes HTTP/2 hợp lệ. Nó tích hợp với HTTP/2 connection encoder/decoder, kiểm tra protocol framing, connection settings, stream state và flow control theo logic của Netty.

Trong pipeline ở connection level:

```text
Inbound: TCP bytes → TLS decrypt → Http2FrameCodec → Http2Frame objects
Outbound: Http2Frame objects → Http2FrameCodec → TLS encrypt → TCP bytes
```

Một số loại object có thể thấy qua frame API:

| Interface / class | Ý nghĩa |
| --- | --- |
| `Http2Frame` | Abstraction chung cho một frame/sự kiện frame. |
| `Http2StreamFrame` | Frame gắn với stream. |
| `Http2HeadersFrame` | Các HTTP headers hoặc trailers trên stream, có `isEndStream()`. |
| `Http2DataFrame` | DATA với `ByteBuf content()`, `isEndStream()` và thông tin padding. |
| `Http2ResetFrame` | RST_STREAM: huỷ hoặc báo lỗi một stream. |
| `Http2SettingsFrame` | SETTINGS trên connection. |
| `Http2PingFrame` | PING ở connection level. |
| `Http2GoAwayFrame` | GOAWAY: connection chuyển sang draining/không tạo streams mới theo chính sách. |
| `Http2WindowUpdateFrame` | Báo cập nhật flow-control window. |
| `Http2FrameStream` | Abstraction định danh/trạng thái stream để gắn frame vào stream. |

Đây là **những nhóm object có thể dùng trong frame API**, không phải cam kết rằng mọi control frame đều đi qua business handler: một số ACK và housekeeping được codec/handler nội bộ xử lý; chi tiết có thể khác theo Netty version và pipeline.

### 3.2. Những việc codec không tự giải quyết

`Http2FrameCodec` **không** tự làm:

- Application routing theo `:path` hoặc HTTP method.
- Xác thực/authorization và schema validation.
- Giới hạn *tổng* body của từng request ở business layer.
- Biến mỗi stream thành một request Java `FullHttpRequest`.
- Tự lưu tất cả DATA thành một body hoàn chỉnh.
- Retry, idempotency, circuit breaker hoặc request deadline end-to-end.
- Cách ly state theo tenant, session hoặc upload object.
- Cấp riêng một `Channel` cho từng stream nếu chưa cài multiplexer.

Nếu bạn quen `HttpServerCodec` + `HttpObjectAggregator` của HTTP/1.1, không thể chỉ đổi sang `Http2FrameCodec` rồi mong nhận `FullHttpRequest` trực tiếp. Frame API và streaming semantics là một mô hình khác.

### 3.3. Cách xây codec

```java
import io.netty.handler.codec.http2.Http2FrameCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;

Http2FrameCodec codec =
    Http2FrameCodecBuilder.forServer().build();
```

Sử dụng `forClient()` khi xây client-side codec. Server và client có vai trò khác nhau về preface, stream IDs, hướng khởi tạo stream và SETTINGS; đừng dùng sai mode.

**Lưu ý version:** các ví dụ hướng đến Netty 4.1.x. API overload/behavior cụ thể nên đối chiếu với version đã pin trong dự án, đặc biệt với codec builder, settings và multiplexing.

## 4. Tiền đề của connection: preface, SETTINGS và TLS ALPN

### 4.1. Connection preface không phải một HTTP request

HTTP/2 có bước khởi đầu (connection preface), trao đổi SETTINGS và xác định protocol state. Với cleartext prior-knowledge HTTP/2, client gửi connection preface theo wire format HTTP/2; với HTTPS, hai bên thường đàm phán HTTP/2 qua **ALPN** trong TLS handshake.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant T as TLS / ALPN
    participant S as Netty server
    C->>T: TLS ClientHello (ALPN h2)
    T->>S: TLS handshake / chọn h2
    S-->>C: Handshake completed
    C->>S: HTTP/2 preface + SETTINGS
    S->>C: SETTINGS
    S-->>C: SETTINGS ACK theo protocol
    C->>S: HEADERS stream 1
    C->>S: DATA stream 1 (nếu có)
    S-->>C: HEADERS/DATA response stream 1
```

Đây là sơ đồ khái niệm, không biểu diễn đầy đủ mọi ordering chi tiết của preface và SETTINGS ACK. Netty `Http2FrameCodec` thực hiện phần connection-level protocol mà ứng dụng không nên tự parse bằng `ByteBuf`.

### 4.2. HTTP/2 trên TLS cần ALPN đúng

ALPN phân biệt `h2` và `http/1.1`. Server không nên đưa bytes HTTP/1.1 vào `Http2FrameCodec` hoặc ngược lại. Một pipeline HTTPS có thể đặt:

```text
SslHandler
ApplicationProtocolNegotiationHandler
  ↳ nếu ALPN = h2: Http2FrameCodec + Http2MultiplexHandler
  ↳ nếu ALPN = http/1.1: HttpServerCodec + HTTP/1.1 handlers
```

Đối với TLS, `SslContext` phải được cấu hình để quảng cáo protocol ALPN phù hợp. `SslHandler` phải được tạo **riêng cho từng TCP Channel**. Chỉ có ALPN đúng chưa chứng minh authorization: certificate validation, client identity và application permissions vẫn cần chính sách riêng.

### 4.3. h2c prior knowledge và HTTP/1.1 Upgrade

Không đánh đồng các trường hợp:

| Cách kết nối | Điểm bắt đầu | Lưu ý |
| --- | --- | --- |
| HTTPS + ALPN `h2` | TLS handshake chọn h2 | Phổ biến ở client/server HTTP/2. |
| Cleartext HTTP/2 prior knowledge | Client gửi HTTP/2 preface trực tiếp | Chỉ sử dụng trên listener/cấu hình chủ động hỗ trợ h2c. |
| HTTP/1.1 Upgrade `h2c` | Bắt đầu HTTP/1.1 rồi đổi protocol | Cần upgrade pipeline và HTTP2-Settings đúng, phức tạp hơn. |

`Http2FrameCodec` **không tự nhận diện mọi kiểu HTTP/1.1 upgrade** chỉ vì được thêm vào pipeline. Nếu cần h2c upgrade, xây luồng upgrade rõ ràng bằng các handler tương ứng trong Netty, không thử parse HTTP/1.1 request bằng H2 frame decoder.

## 5. Stream identity và lifecycle

### 5.1. Stream-level và connection-level không được trộn

Một số frames gắn với **một stream**, ví dụ HEADERS và DATA; một số khác ảnh hưởng **connection**, ví dụ SETTINGS, PING hoặc GOAWAY. WINDOW_UPDATE có thể liên quan connection hoặc một stream tùy stream ID trên wire.

```mermaid
flowchart TD
    A["Frame từ Http2FrameCodec"] --> B{"Stream-level frame?"}
    B -->|Có| C["Nhận Http2FrameStream / stream ID"]
    C --> D["Route tới state của stream"]
    D --> E["HEADERS / DATA / RST_STREAM"]
    B -->|Không| F["Connection control"]
    F --> G["SETTINGS / PING / GOAWAY / flow control"]
    E --> H["Kết thúc stream, dọn state"]
    G --> I["Cập nhật connection policy"]
```

Không dùng một biến `currentRequest` ở parent Channel để giữ body: frames của stream 1 và 3 có thể xen kẽ. Nếu tự xử lý ở parent, cần một dispatcher có state **theo stream** và cleanup đầy đủ.

### 5.2. END_STREAM khác END_HEADERS

`END_HEADERS` là flag ở wire format xác định kết thúc header block (có thể có CONTINUATION frames). `END_STREAM` đánh dấu phía gửi đã hoàn tất việc gửi dữ liệu trên stream. Hai ý nghĩa khác nhau:

- HEADERS có `END_STREAM=true` có thể là request GET không có body.
- HEADERS có `END_STREAM=false` nghĩa là có thể còn DATA hoặc trailers.
- DATA có `END_STREAM=true` nghĩa là phía gửi kết thúc body trong frame đó.
- HEADERS cuối chứa trailers cũng có thể kết thúc stream.

Codec xử lý phân mảnh header block/CONTINUATION và HPACK để business code nhận `Http2HeadersFrame` ở mức logical frame. Đừng tự ghép CONTINUATION bằng string parser trong business handler.

### 5.3. Một số trạng thái stream

Theo mô hình HTTP/2, một stream có thể đi qua các trạng thái như `idle`, `open`, `half-closed (local)`, `half-closed (remote)` và `closed`. Server nhận HEADERS request rồi thấy END_STREAM từ client không có nghĩa server phải đóng ngay: server vẫn có thể gửi HEADERS/DATA response từ phía local.

RST_STREAM chấm dứt một stream theo error/cancel semantics; không đồng nghĩa toàn TCP connection bị lỗi. Connection-level protocol violations nghiêm trọng có thể dẫn tới GOAWAY hoặc đóng Channel.

### 5.4. GOAWAY và draining

GOAWAY báo rằng một đầu connection không tiếp tục nhận streams mới theo quy tắc GOAWAY, kèm **last stream ID** liên quan. Nó hỗ trợ đóng/drain connection thay vì cắt đột ngột tất cả streams.

Khi nhận hoặc gửi GOAWAY, client/server cần quản lý streams đang xử lý, streams được chấp nhận trước GOAWAY, deadline và retry safety. **Không** retry một operation có side effects chỉ vì nhận GOAWAY mà chưa xác định server đã xử lý hay chưa.

## 6. Pseudo-headers, HPACK và ngữ nghĩa HTTP

### 6.1. HTTP/2 headers không có request-line HTTP/1.1

Một request HTTP/2 dùng pseudo-headers như:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /health
accept: application/json
```

Đây là biểu diễn logic đã decode, **không phải** wire-text HTTP/2. Với response, `:status` mang status code, ví dụ `:status: 200`.

Pseudo-headers có luật riêng: phải có mặt/phù hợp theo request type, phải đứng trước regular header fields trong HTTP/2 header block. Một số request như CONNECT có quy tắc riêng. `connection` và các connection-specific headers của HTTP/1.1 không được phép dùng theo cách HTTP/1.1, còn `TE` có ràng buộc đặc biệt.

Hãy để Netty HTTP/2 decoder xác nhận protocol-level header rules, rồi ứng dụng tiếp tục kiểm tra method, authority, content type, route, authentication và business schema.

### 6.2. HPACK là nén headers theo kết nối

HTTP/2 dùng **HPACK** để biểu diễn header fields hiệu quả hơn; encoder/decoder quản lý dynamic table và state theo connection. Một header block trên wire có thể ngắn hơn nhiều so với danh sách headers sau giải nén.

Điều đó có nghĩa:

- Giới hạn *kích thước frame* không tự giới hạn danh sách headers đã decode.
- Cần ràng buộc `maxHeaderListSize` và HPACK decoder/table resource theo Netty/settings policy.
- Không dùng byte length của compressed header block làm upper bound của JSON/business memory.
- Không dùng lại HPACK decoder state của connection A cho connection B.
- Logging raw headers có thể lộ Authorization/Cookie; cần redaction.

### 6.3. Content-Length vẫn cần nhất quán nếu có

HTTP/2 xác định body qua DATA frames và END_STREAM, **không** dựa vào `Transfer-Encoding: chunked` như HTTP/1.1. Một request HTTP/2 có thể có `content-length`, nhưng nó phải nhất quán với lượng DATA payload thực sự theo protocol. Nếu ứng dụng muốn giới hạn body, phải **đếm cộng dồn decoded DATA bytes**, không chỉ tin header length.

Không dùng HTTP/1.1 `HttpObjectAggregator` như giải pháp mặc định khi pipeline đang phát `Http2HeadersFrame`/`Http2DataFrame`. Muốn chuyển đổi HTTP/2 stream sang HTTP object model, cần adapter/chuyển đổi được thiết kế đúng và giới hạn memory.

## 7. Hai kiến trúc xử lý frames trong Netty

### 7.1. Cách A: một parent handler tự route theo Http2FrameStream

Một pipeline mức connection có thể là:

```java
ChannelPipeline p = ch.pipeline();
p.addLast("h2FrameCodec",
    Http2FrameCodecBuilder.forServer().build());
p.addLast("connectionFrameHandler",
    new PerConnectionFrameDispatcher());
```

Ở mô hình này, `PerConnectionFrameDispatcher` là class do ứng dụng tự triển khai. Handler cần:

- Đọc `frame.stream()` của từng `Http2StreamFrame`.
- Tạo/xóa state map **theo stream**, không theo “request hiện tại”.
- Validate pseudo-headers và giới hạn body mỗi stream.
- Đồng bộ thứ tự HEADERS/DATA/trailers, END_STREAM và reset.
- Xử lý RST_STREAM, GOAWAY, close connection và cancel pending tasks.
- Giải phóng reference-counted DATA frames đúng ownership.
- Gửi response frame được gắn đúng stream.

`Http2FrameCodec` không tự biến code phía sau thành stream-isolated. Nếu mọi stream cùng chạy trong một handler và dùng chung một `ByteBuf` accumulation hoặc `pendingResponse` field, code sẽ sai khi frames xen kẽ.

### 7.2. Cách B: Http2MultiplexHandler tạo child Channel cho stream

```mermaid
flowchart TD
    A["TCP SocketChannel (parent)"] --> B["SslHandler / h2"]
    B --> C["Http2FrameCodec"]
    C --> D["Http2MultiplexHandler"]
    D --> S1["Http2StreamChannel 1"]
    D --> S3["Http2StreamChannel 3"]
    D --> S5["Http2StreamChannel 5"]
    S1 --> P1["Stream pipeline A"]
    S3 --> P3["Stream pipeline B"]
    S5 --> P5["Stream pipeline C"]
    P1 --> H1["Request handler A"]
    P3 --> H3["Request handler B"]
    P5 --> H5["Request handler C"]
```

Khi multiplexer được cài, nó định tuyến các `Http2StreamFrame` đến những `Http2StreamChannel` tương ứng. Mỗi child stream Channel có `ChannelPipeline` và handler state riêng; parent TCP Channel vẫn là **một connection**.

Điều này giúp một handler xử lý một stream giống một request/response flow có state độc lập, nhưng không biến HTTP/2 streams thành các TCP sockets. Các streams vẫn chia sẻ TCP connection, TLS session, connection flow-control window và tài nguyên process.

### 7.3. So sánh khi nào dùng

| Tiêu chí | Frame handler ở parent | Multiplex stream child |
| --- | --- | --- |
| Đối tượng handler nhìn thấy | Frames của nhiều streams trên parent | Frames của stream tương ứng |
| State theo stream | Tự xây map/dispatcher | Có thể giữ trong handler instance per child |
| Lifecycle cleanup | Theo stream ID/frame state map | Dựa thêm vào child stream Channel lifecycle |
| Lỗi phổ biến | Trộn DATA giữa streams | Nhầm child stream close với parent close |
| Phù hợp | Gateway, low-level frame inspection, custom scheduling | HTTP service per-request, business logic tách stream |
| Trade-off | Kiểm soát tập trung nhưng state machine phức tạp | Tạo child channel/handlers, cần limit resource theo stream |

Có thể đặt một connection-level monitoring handler giữa codec và multiplexer để đo connection frames; nếu monitor chỉ quan sát, phải chuyển tiếp message bằng `ctx.fireChannelRead(msg)` và không release object đã giao cho downstream.

## 8. Server pipeline thực tế: HTTPS + ALPN + HTTP/2 multiplex

### 8.1. TCP listener và TLS context

Server NIO dùng `ServerBootstrap` với child initializer. Một cấu trúc khởi tạo có thể là:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.ssl.SslContext;

// SslContext server được cấu hình ALPN h2 ở nơi khởi tạo bảo mật.
SslContext sslContext = createConfiguredAlpnSslContext();

EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();
try {
    ChannelFuture bound = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new H2TlsInitializer(sslContext))
        .bind(8443).sync(); // Chỉ main thread, không trong EventLoop.

    bound.channel().closeFuture().sync();
} finally {
    boss.shutdownGracefully();
    workers.shutdownGracefully();
}
```

`createConfiguredAlpnSslContext()` là hàm setup certificate/private key, trust policy, TLS protocol và ALPN do deployment cung cấp; **không phải API Netty có sẵn**. Ví dụ dùng placeholder này để tập trung vào frame/stream model, không khuyến khích tạo server TLS bằng chứng chỉ hardcoded.

### 8.2. Khởi tạo pipeline sau ALPN

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http2.*;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;

public final class H2TlsInitializer extends ChannelInitializer<SocketChannel> {
    private final SslContext sslContext;

    public H2TlsInitializer(SslContext sslContext) {
        this.sslContext = sslContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();
        p.addLast("tls", sslContext.newHandler(ch.alloc()));

        p.addLast("alpn", new ApplicationProtocolNegotiationHandler(
                ApplicationProtocolNames.HTTP_1_1) {
            @Override
            protected void configurePipeline(
                    ChannelHandlerContext ctx, String protocol) {
                if (!ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                    // Ví dụ listener này chỉ cho phép HTTP/2.
                    ctx.close();
                    return;
                }

                Http2Settings initialSettings = new Http2Settings()
                    .maxConcurrentStreams(100L)
                    .maxHeaderListSize(16 * 1024L)
                    .initialWindowSize(65_535);

                ctx.pipeline().addLast("h2-frame-codec",
                    Http2FrameCodecBuilder.forServer()
                        .initialSettings(initialSettings)
                        .build());

                ctx.pipeline().addLast("h2-multiplex",
                    new Http2MultiplexHandler(
                        new ChannelInitializer<Channel>() {
                            @Override
                            protected void initChannel(Channel streamChannel) {
                                streamChannel.pipeline().addLast(
                                    "streamHandler",
                                    new HealthStreamHandler());
                            }
                        }));
            }
        });
    }
}
```

Điểm quan trọng của initializer:

- `SslHandler` nằm trước HTTP/2 decoder để khử TLS trước khi parse H2.
- `ApplicationProtocolNegotiationHandler` chỉ thêm frame codec khi ALPN xác nhận `h2`. Ví dụ đóng connection nếu không chọn h2; service hỗ trợ HTTP/1.1 có thể thêm pipeline HTTP/1.1 riêng thay vì đóng.
- `Http2FrameCodecBuilder.forServer()` tạo connection-level codec.
- `Http2MultiplexHandler` được thêm **sau** frame codec.
- `new HealthStreamHandler()` được gọi cho mỗi stream Channel; không chia sẻ handler có mutable request state.
- `Http2Settings.maxConcurrentStreams` và `maxHeaderListSize` là các thông số HTTP/2 **được thông báo cho peer**; việc enforce resource budget, request quotas và giới hạn từng request vẫn cần policy và kiểm thử theo version Netty đang dùng.
- `initialWindowSize` là flow-control initial window ở HTTP/2, không phải max body size.
- `SslContext` có thể được chia sẻ theo contract Netty; `SslHandler` mới được tạo cho từng TCP connection.

### 8.3. Không cần h2c Upgrade cho ví dụ ALPN này

Đây là pipeline **HTTPS đã negotiated h2**. Nếu muốn chạy h2c prior knowledge hoặc HTTP/1.1 Upgrade, cần khởi tạo listener/pipeline khác với preface/upgrade handlers thích hợp. Không copy initializer ALPN này rồi bỏ `SslHandler` mà kỳ vọng mọi client h2c và HTTP/1.1 cùng hoạt động.

## 9. Ví dụ handler: HEADERS → response HEADERS + DATA

### 9.1. Một stream chỉ nhận GET /health

Ví dụ sau chỉ nhận request không có body: `GET /health` với HEADERS `endStream=true`. Mọi stream child được tạo một handler riêng. Với route khác, trả 404. Với request có body không được hỗ trợ, gửi RST_STREAM minh họa chính sách của endpoint.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.*;

import java.nio.charset.StandardCharsets;

public final class HealthStreamHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private boolean finished;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (finished) {
            return; // Không xử lý thêm business request trên stream này.
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame request = (Http2HeadersFrame) frame;
            Http2Headers headers = request.headers();

            if (!request.isEndStream()) {
                finished = true;
                ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                    Http2Error.PROTOCOL_ERROR));
                return;
            }

            String method = String.valueOf(headers.method());
            String path = String.valueOf(headers.path());
            finished = true;

            if (!"GET".equals(method) || !"/health".equals(path)) {
                Http2Headers notFound =
                    new DefaultHttp2Headers().status("404");
                ctx.writeAndFlush(
                    new DefaultHttp2HeadersFrame(notFound, true));
                return;
            }

            Http2Headers ok = new DefaultHttp2Headers()
                .status("200")
                .add("content-type", "text/plain; charset=utf-8");

            // Inbound đã END_STREAM từ client, nhưng server vẫn cần
            // gửi HEADERS rồi DATA để hoàn thành phần local.
            ctx.write(new DefaultHttp2HeadersFrame(ok, false));
            ctx.writeAndFlush(new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer("OK", StandardCharsets.UTF_8),
                true)); // DATA cuối: END_STREAM=true.
            return;
        }

        if (frame instanceof Http2DataFrame) {
            // Endpoint chỉ nhận GET không body.
            finished = true;
            ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                Http2Error.PROTOCOL_ERROR));
        }
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Policy minh họa: lỗi ở stream này -> đóng stream child,
        // không chủ động close parent TCP connection.
        ctx.close();
    }
}
```

**Vì sao ví dụ không tự gán stream vào outbound frames?** Khi handler được gắn trong một `Http2StreamChannel` do `Http2MultiplexHandler` tạo, stream-child outbound path gắn message với stream của child. Với mô hình xử lý frames **trực tiếp trên parent**, bạn phải gán đúng `Http2FrameStream` khi viết stream frames, ví dụ `new DefaultHttp2HeadersFrame(...).stream(stream)` hoặc `new DefaultHttp2DataFrame(...).stream(stream)` theo API.

**Không** reuse cùng một `HealthStreamHandler` cho mọi child stream vì field `finished` là mutable per-stream state. `Http2MultiplexHandler` tự xử lý việc route các stream frames đến child; business handler không cần một static global map của “current stream”.

### 9.2. Headers và DATA trong response

Trong ví dụ:

1. Client gửi HEADERS với `END_STREAM=true`, nghĩa là phần client của stream hoàn tất.
2. Server gửi HEADERS `:status=200` với `END_STREAM=false`, vì còn DATA.
3. Server gửi DATA chứa “OK” với `END_STREAM=true`.
4. Stream có thể kết thúc khi cả hai hướng đã hoàn tất và lifecycle được xử lý.

Nếu response **không có body**, có thể gửi HEADERS với `END_STREAM=true` và không gửi DATA. Không gửi một DATA frame không cần thiết chỉ để đóng stream.

### 9.3. Điều gì xảy ra nếu client gửi trailers?

Trong endpoint ví dụ không chấp nhận request body, HEADERS đầu không có END_STREAM bị reset, vì vậy trailers không được hỗ trợ. Với upload/streaming endpoint, phải phân biệt **initial HEADERS** và **trailing HEADERS**, validate trailers, cộng dồn DATA và hoàn tất khi thấy END_STREAM ở DATA hoặc trailing HEADERS.

Một handler chỉ đặt `responseComplete=true` khi nhận HEADERS đầu tiên sẽ làm mất body. Một handler chỉ nhận DATA có END_STREAM mà bỏ qua HEADERS trailers có END_STREAM cũng có thể treo request.

### 9.4. RST_STREAM không phải HTTP 4xx

`RST_STREAM` là frame điều khiển kết thúc stream ở tầng HTTP/2, với mã lỗi HTTP/2 như `PROTOCOL_ERROR`, `CANCEL` hoặc `REFUSED_STREAM`. Nó **không phải** HTTP response status `400` hoặc `404`. Nếu request hợp lệ nhưng route không tồn tại, thường trả HEADERS response status 404. Nếu framing/stream protocol sai, reset stream có thể phù hợp.

Client cần phân biệt “HTTP response status xấu” với “stream không tạo được response vì bị reset” khi quyết định retry.

## 10. Xử lý HEADERS, DATA và body theo từng stream

### 10.1. Handler upload có state riêng

Đối với POST, mỗi child stream handler giữ state như `requestHeadersSeen`, `receivedBytes`, `maxAllowedBytes`, deadline và application sink. Mỗi DATA frame có `ByteBuf`, phải kiểm tra giới hạn **trước khi cộng** để tránh overflow:

```java
private long receivedBytes;
private final long maxBodyBytes = 1024 * 1024;

private boolean reserveBodyBytes(int n) {
    if (n < 0 || receivedBytes > maxBodyBytes
            || n > maxBodyBytes - receivedBytes) {
        return false;
    }
    receivedBytes += n;
    return true;
}
```

Khi nhận `Http2DataFrame`:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, Http2StreamFrame frame) {
    if (frame instanceof Http2DataFrame) {
        Http2DataFrame data = (Http2DataFrame) frame;
        int n = data.content().readableBytes();

        if (!reserveBodyBytes(n)) {
            ctx.writeAndFlush(
                new DefaultHttp2ResetFrame(Http2Error.CANCEL));
            return;
        }

        // Xử lý/copy chunk ngay trong callback.
        // SimpleChannelInboundHandler mặc định auto-release DATA.
        if (data.isEndStream()) {
            finishUploadAndReply(ctx);
        }
    }
}
```

Hai snippet là **mảnh ghép của một upload handler**, không phải một class hoàn chỉnh: để triển khai thật, phải còn xử lý initial HEADERS, trailers, content-length consistency, authentication, deadlines, lỗi sink và cleanup. Các methods `reserveBodyBytes` và `finishUploadAndReply` là phần ứng dụng cần triển khai.

### 10.2. Tổng body có thể dài qua rất nhiều DATA frames

Giới hạn `maxFrameSize` tại HTTP/2 connection không phải `maxBodyBytes`. Ví dụ protocol có max DATA payload/frame 16 KiB nhưng request body 100 MiB sẽ dùng hàng nghìn frames; nếu không đếm tổng theo stream, vẫn có thể chiếm nhiều memory/cpu.

Một service có thể áp dụng:

- Max request body bytes từng stream.
- Max concurrent active streams từng connection.
- Max concurrent requests và body buffers toàn server.
- Max header list bytes, HPACK dynamic table policy.
- Request/body receive deadline và minimum rate nếu threat model cần.
- Per-tenant quotas, worker queue và disk/DB throughput control.

### 10.3. Tránh dùng mutable state chung giữa streams

```java
// SAI nếu handler instance dùng chung cho mọi stream:
private ByteBuf currentBody;
private String currentUser;
private long currentLength;

// ĐÚNG theo mô hình child stream:
new StreamUploadHandler(); // Một instance theo child stream.
// Hoặc nếu xử lý parent thì map state bằng stream identity.
```

Một stream hoàn tất không cho phép bạn xóa body hoặc promise của stream khác. Nhiều child stream Channels cùng chia sẻ EventLoop của parent, nhưng state isolation là trách nhiệm của thiết kế handlers.

### 10.4. DATA không có nghĩa luôn là payload ứng dụng hoàn chỉnh

Một DATA frame có thể là một đoạn nhỏ của JSON, protobuf message hoặc file. Không cố parse nguyên JSON tại mỗi DATA frame rồi coi frame là một record ứng dụng hoàn chỉnh trừ khi protocol ứng dụng định nghĩa rõ vậy. Với streaming parser, duy trì parser state theo stream và giới hạn số bytes, depth, fields, CPU và recursion phù hợp.

## 11. Flow control, backpressure và giới hạn tài nguyên

### 11.1. Hai cấp flow-control window

HTTP/2 DATA dùng flow control ở ít nhất hai phạm vi:

1. **Connection window:** giới hạn bytes DATA đang in-flight cho toàn HTTP/2 connection.
2. **Stream window:** giới hạn bytes DATA đang in-flight riêng cho từng stream.

Receiver thông báo có thêm quota qua `WINDOW_UPDATE`. SETTING `INITIAL_WINDOW_SIZE` điều chỉnh initial stream-level window, **không** tự giới hạn toàn body hoặc tổng application memory.

```mermaid
flowchart TD
    A["Sender muốn gửi DATA"] --> B{"Connection window còn?"}
    B -->|Không| C["Chờ WINDOW_UPDATE connection"]
    B -->|Có| D{"Stream window còn?"}
    D -->|Không| E["Chờ WINDOW_UPDATE stream"]
    D -->|Có| F["Http2FrameCodec mã hóa DATA phù hợp"]
    F --> G["TCP outbound queue"]
    G --> H["Peer nhận và tiêu thụ DATA"]
    H --> I["WINDOW_UPDATE theo flow-control policy"]
    I --> B
```

**Quan trọng:** Frame/connection flow control không thay thế việc giới hạn tasks của application. Một handler có thể nhận DATA rồi giữ tất cả `ByteBuf` trong global queue không giới hạn, làm tăng memory dù wire-level windows được cập nhật.

### 11.2. Writability của child stream và parent

`Channel.isWritable()` trên stream child/parent phản ánh trạng thái write/backpressure tương ứng theo Netty implementation, nhưng không chứng minh peer đã nhận response hoặc stream đã được xử lý xong. HTTP/2 flow-control windows và TCP outbound buffer/writability là các cơ chế liên quan nhưng khác nhau.

Không đợi bằng `Future.sync()`, `Thread.sleep()` hay vòng `while (!ch.isWritable())` trong EventLoop. Phối hợp `channelWritabilityChanged`, listener và bounded queues; khi capacity trở lại mới tiếp tục producer. Nếu dùng `AUTO_READ=false`, phải có đường bật lại đọc và test ảnh hưởng tới flow-control.

### 11.3. Tránh stream starvation

Stream A upload không ngừng có thể chiếm CPU, disk, memory và connection window, ảnh hưởng stream B dù frame-level interleaving được phép. Thiết kế per-stream quotas, deadlines và fair scheduling; theo dõi cả tài nguyên **per-connection** và **global**.

`maxConcurrentStreams` được trao đổi trong SETTINGS không phải “mỗi stream sẽ luôn nhận đủ CPU”. Một stream hoạt động lâu có thể khiến service trở nên quá tải nếu không có limits về body/duration/rate.

### 11.4. Frame và ByteBuf ownership

`Http2DataFrame` chứa `ByteBuf` và là reference-counted. Với handler:

```java
public final class DataObserver
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {
        if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            ByteBuf bytes = data.content();

            // Dùng bytes ngay trong callback.
            recordBytes(bytes.readableBytes());
        }
    }
}
```

Trong `SimpleChannelInboundHandler` mặc định, inbound frame được chấp nhận sẽ được auto-release sau callback. Nếu muốn lưu/chuyển DATA sang worker async, **copy** hoặc `retain()` trước khi callback kết thúc, rồi release mỗi reference đúng một lần khi operation hoàn tất, bị cancel, timeout hoặc Channel đóng.

Nếu dùng `ChannelInboundHandlerAdapter`, bạn phải chuyển tiếp với `ctx.fireChannelRead(frame)` hoặc consume và release message theo ownership. Không vừa forward frame vừa tự release nó (trừ khi có reference mới được retain và ownership rõ).

**Đừng tự phát WINDOW_UPDATE vô hạn để “mở van”** khi application queue đang đầy. Việc trả flow-control credit cần phù hợp cách Netty quản lý DATA consumption và event processing; chỉ custom flow controller nếu thực sự hiểu contract của codec/transport version đang dùng.

## 12. Client HTTP/2: tạo stream mới trên connection đã sẵn sàng

### 12.1. Một connection, nhiều logical operations

Client có thể duy trì một parent TCP/TLS Channel, hoàn tất ALPN, HTTP/2 preface/SETTINGS và có `Http2FrameCodec` + `Http2MultiplexHandler`. Mỗi logical operation mở một `Http2StreamChannel` mới trên **cùng parent connection**, thay vì `Bootstrap.connect()` cho mọi request.

Số lượng streams đồng thời vẫn phải tuân thủ SETTINGS của peer, flow-control windows, client-side concurrency cap và tổng memory budget. Một connection bị GOAWAY/đóng không thể tiếp tục nhận streams mới như connection healthy.

### 12.2. Http2StreamChannelBootstrap

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http2.*;

public final class H2ClientStreams {
    public static void openHealthStream(Channel connectionChannel) {
        Http2StreamChannelBootstrap bootstrap =
            new Http2StreamChannelBootstrap(connectionChannel);

        bootstrap.handler(new ChannelInitializer<Channel>() {
            @Override
            protected void initChannel(Channel streamChannel) {
                streamChannel.pipeline().addLast(
                    new ClientStreamResponseHandler());
            }
        });

        bootstrap.open().addListener(opened -> {
            if (!opened.isSuccess()) {
                reportOpenFailure(opened.cause());
                return;
            }

            Channel stream = (Channel) opened.getNow();
            Http2Headers request = new DefaultHttp2Headers()
                .method("GET")
                .scheme("https")
                .authority("api.example.test")
                .path("/health");

            stream.writeAndFlush(
                new DefaultHttp2HeadersFrame(request, true)
            ).addListener((ChannelFutureListener) written -> {
                if (!written.isSuccess()) {
                    stream.close();
                    reportWriteFailure(written.cause());
                }
            });
        });
    }

    // ClientStreamResponseHandler và các hàm report...
    // là thành phần ứng dụng, không có sẵn trong Netty.
}
```

Đây là **đoạn minh họa**, không phải client tự chạy đầy đủ. Parent cần đã negotiated h2 và cài multiplexer. Handler client phải nhận response `:status`, tổng DATA, END_STREAM/trailers; nếu stream bị reset hoặc timeout, hoàn tất promise lỗi và dọn state.

`open()` là bất đồng bộ. Không gọi `sync()` hoặc `Future.get()` bên trong EventLoop để chờ stream. Nếu server GOAWAY hoặc max concurrent streams đã đạt, thao tác có thể thất bại; application cần xử lý thay vì retry liên tục không giới hạn.

### 12.3. POST với body và trailer

GET không body có thể gửi một HEADERS frame với `END_STREAM=true`. POST có body thường gửi HEADERS `END_STREAM=false`, các DATA frames, rồi DATA cuối `END_STREAM=true` hoặc trailing HEADERS kết thúc stream.

Không gửi `END_STREAM=true` ở HEADERS đầu nếu còn dự định gửi DATA. Không dùng `Transfer-Encoding: chunked` như HTTP/1.1: ranh giới body HTTP/2 được xác định bởi frame và END_STREAM.

### 12.4. Correlation và client request deadlines

Trong stream-child model, Netty định tuyến response frames về đúng stream Channel; application vẫn phải có **một promise, deadline và cancellation policy riêng cho mỗi stream**. Nếu dùng parent-only frame handler, phải correlate theo `Http2FrameStream`/stream ID.

Retry một stream bị reset cần xét idempotency. Stream ID chỉ là routing identifier trong connection, không chứng minh backend chưa xử lý side effect.

## 13. Chuyển stream frames sang HTTP object model khi cần

### 13.1. Adapter dành cho child stream pipeline

Một số ứng dụng muốn dùng lại handler nhận `HttpRequest`/`HttpContent`/`FullHttpRequest` như HTTP/1.1. Netty cung cấp `Http2StreamFrameToHttpObjectCodec` để chuyển đổi giữa **stream frames** và HTTP objects khi đặt đúng chỗ trong child stream pipeline.

```java
// Trong ChannelInitializer của Http2MultiplexHandler:
streamChannel.pipeline()
    .addLast("h2-to-http-object",
        new Http2StreamFrameToHttpObjectCodec(true))
    .addLast("aggregator",
        new HttpObjectAggregator(64 * 1024))
    .addLast("business",
        new SmallFullRequestHandler());
```

`HttpObjectAggregator` có thể làm việc trên `HttpObject` do adapter phát ra. **Không** đặt aggregator trực tiếp sau `Http2FrameCodec` ở parent rồi nghĩ nó sẽ tự nhận `Http2DataFrame`.

### 13.2. Giới hạn khi dùng adapter

- `SmallFullRequestHandler` là class application cần cài, không phải API Netty.
- Mapping `:authority`, `:status`, trailers và headers khác HTTP/1.1 có thể cần validation riêng.
- Aggregator giữ body trong memory, nên `maxContentLength` phải kết hợp max concurrent streams và budget toàn server.
- Với upload lớn, ưu tiên xử lý từng DATA/HttpContent chunk và backpressure.
- Không phục hồi HTTP/1.1 hop-by-hop headers hoặc `Transfer-Encoding: chunked` trên wire HTTP/2 chỉ vì ứng dụng dùng API HTTP objects.
- Codec adapter không thay authentication, route validation hay consistency của `content-length`.

### 13.3. Khi nào nên dùng frame API trực tiếp?

Frame API hữu ích khi cần kiểm soát streaming, trailers, stream resets/GOAWAY, flow-control behavior và custom protocol; adapter tiện cho migration từ HTTP/1.1 hoặc service nhỏ. Chọn theo correctness, memory budget và khả năng test, không mặc định “mọi stream phải aggregate”.

## 14. Kiểm thử frame handlers bằng EmbeddedChannel

### 14.1. Phân biệt test stream-handler với test wire-codec

Ở mức stream handler, có thể dùng `EmbeddedChannel(new HealthStreamHandler())` và truyền Java `Http2HeadersFrame`/`Http2DataFrame` trực tiếp. Test kiểu này xác minh request routing, response END_STREAM, state và ownership.

Ở mức connection codec, inbound thực là **binary HTTP/2 bytes**, preface/SETTINGS và HPACK; không thể chứng minh codec hoạt động đúng bằng cách đưa một Java `Http2HeadersFrame` vào inbound của `Http2FrameCodec` rồi coi nó là wire frame. Phần đó cần codec-level harness hoặc loopback integration.

### 14.2. JUnit 5: HEADERS → HEADERS + DATA

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.*;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HealthStreamHandlerTest {
    private static Http2HeadersFrame request(String path) {
        return new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers()
                .method("GET")
                .scheme("https")
                .authority("api.example.test")
                .path(path),
            true);
    }

    @Test
    void healthRespondsWithHeadersAndFinalData() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        try {
            ch.writeInbound(request("/health"));
            Http2HeadersFrame headers = ch.readOutbound();
            Http2DataFrame data = ch.readOutbound();
            assertNotNull(headers);
            assertNotNull(data);
            try {
                assertEquals("200", headers.headers().status().toString());
                assertFalse(headers.isEndStream());
                assertEquals("OK",
                    data.content().toString(StandardCharsets.UTF_8));
                assertTrue(data.isEndStream());
            } finally {
                ReferenceCountUtil.release(headers);
                ReferenceCountUtil.release(data);
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unknownPathReturnsHeadersOnly404() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        try {
            ch.writeInbound(request("/unknown"));
            Http2HeadersFrame headers = ch.readOutbound();
            assertNotNull(headers);
            try {
                assertEquals("404", headers.headers().status().toString());
                assertTrue(headers.isEndStream());
            } finally {
                ReferenceCountUtil.release(headers);
            }
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void unsupportedRequestBodyResetsStream() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        try {
            ch.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("GET")
                    .scheme("https")
                    .authority("api.example.test")
                    .path("/health"),
                false));

            Http2ResetFrame reset = ch.readOutbound();
            assertNotNull(reset);
            try {
                assertEquals(Http2Error.PROTOCOL_ERROR.code(),
                    reset.errorCode());
            } finally {
                ReferenceCountUtil.release(reset);
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Trong test, một `EmbeddedChannel` đại diện cho handler pipeline của **một stream**, không phải một TCP socket/HTTP2 connection đã negotiated ALPN. Outbound frames lấy từ `readOutbound` cần release nếu là reference-counted.

### 14.3. JUnit 5: DATA auto-release khi handler consume

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.*;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class Http2DataOwnershipTest {
    @Test
    void consumedDataFrameIsReleased() {
        EmbeddedChannel ch = new EmbeddedChannel(new HealthStreamHandler());
        Http2DataFrame inbound = new DefaultHttp2DataFrame(
            Unpooled.wrappedBuffer(new byte[] {1, 2, 3}), true);

        try {
            // DATA xuất hiện trước HEADERS request: protocol error.
            ch.writeInbound(inbound);
            assertEquals(0, inbound.refCnt());

            Http2ResetFrame reset = ch.readOutbound();
            assertNotNull(reset);
            try {
                assertEquals(Http2Error.PROTOCOL_ERROR.code(),
                    reset.errorCode());
            } finally {
                ReferenceCountUtil.release(reset);
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`SimpleChannelInboundHandler<Http2StreamFrame>` mặc định auto-release accepted frames sau callback. Nếu chuyển `data.content()` sang worker async, phải copy hoặc retain trước khi callback kết thúc và release đúng lúc. Một `DefaultHttp2DataFrame` lấy ra từ outbound queue cũng cần release sau khi test dùng xong.

### 14.4. State isolation của hai stream

```java
EmbeddedChannel a = new EmbeddedChannel(new HealthStreamHandler());
EmbeddedChannel b = new EmbeddedChannel(new HealthStreamHandler());
try {
    assertNotSame(
        a.pipeline().get(HealthStreamHandler.class),
        b.pipeline().get(HealthStreamHandler.class));
} finally {
    a.finishAndReleaseAll();
    b.finishAndReleaseAll();
}
```

Cách kiểm thử này chứng minh handler instances riêng, **không** chứng minh `Http2MultiplexHandler` thực sự route theo stream IDs. Cần integration test với parent `Http2FrameCodec`/`Http2MultiplexHandler` để kiểm chứng routing, preface và connection-level control frames.

### 14.5. Ma trận integration test

| Kịch bản | Cần chứng minh |
| --- | --- |
| TLS ALPN `h2` | Chỉ chọn H2 decoder khi protocol phù hợp. |
| HTTP/1.1 fallback | Không đưa bytes HTTP/1.1 vào frame codec. |
| h2c prior knowledge | Xác minh preface/SETTINGS đúng mô hình cleartext. |
| Hai streams song song | DATA xen kẽ nhưng không trộn body/status. |
| Request GET không body | HEADERS END_STREAM, response đúng. |
| Upload streaming/trailers | DATA chunks + trailers, cumulative byte cap. |
| RST_STREAM một stream | Không làm mất response của stream khác. |
| GOAWAY | Draining, không gửi stream mới sai policy. |
| Headers lớn | Header-list/HPACK limits và memory cap. |
| Max concurrent streams | Admission/rejection và không leak. |
| Flow-control slow consumer | Không phát DATA vô hạn khi peer/window chậm. |
| Disconnect giữa frame | Cleanup timers, DATA buffers và promises. |
| TLS handshake thất bại | Không chạy business request trước readiness. |
## 15. Chẩn đoán lỗi theo connection, frame và stream

### 15.1. Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Server đóng ngay khi nhận bytes đầu | ALPN sai, h2/h2c mismatch, preface/SETTINGS lỗi. | Kiểm tra TLS negotiated protocol và H2 codec mode. |
| HTTP/1.1 request vào frame codec | Không phân nhánh protocol đúng. | HTTPS ALPN hoặc h2c upgrade/prior-knowledge rõ ràng. |
| Không nhận `FullHttpRequest` | `Http2FrameCodec` phát frame objects, không tự HTTP objects. | Dùng child adapter hoặc stream handler. |
| Response A sang stream B | Shared mutable state hoặc gán sai stream ở parent. | Kiểm tra child handler instances và `frame.stream()`. |
| Chỉ thấy HEADERS, không thấy body | Không xử lý DATA, END_STREAM/trailers. | Test stream state machine. |
| Client END_STREAM khiến server không phản hồi | Nhầm remote half-close với full-close. | Theo dõi lifecycle hai hướng. |
| Một stream lỗi làm tất cả requests mất | Đóng parent TCP thay vì reset stream. | Dùng stream-local error policy khi có thể. |
| DATA write chờ rất lâu | Cạn stream hoặc connection flow-control window. | Đo WINDOW_UPDATE, data consumption, writability. |
| Memory tăng theo số streams | Unbounded DATA retention, headers, pending tasks. | Body limit + stream/global quotas + reference count. |
| Headers ngắn trên wire nhưng decode lớn | HPACK/header-list expansion. | Giới hạn decoded headers và HPACK resources. |
| `IllegalReferenceCountException` | Handler giữ DATA ByteBuf sau auto-release. | Copy/retain, release đúng đường lifecycle. |
| HTTP/2 header violation | Pseudo-header sai hoặc hop-by-hop HTTP/1.1 header. | Validate protocol metadata, update library. |
| Không thể mở stream mới | GOAWAY, max concurrent streams hoặc connection close. | Kiểm tra settings và close reason. |
| EventLoop lag | Blocking business work trong stream handler. | Bounded async offload, EventLoop latency. |
| Unit test pass nhưng real client fail | Chưa test preface/SETTINGS/TLS/codec wire-level. | Loopback HTTP/2 integration. |

### 15.2. Debug theo đúng tầng

1. **TCP/TLS:** connected, handshake và ALPN `h2` thành công?
2. **HTTP/2 connection:** preface/SETTINGS đúng; codec server/client mode chính xác?
3. **Frame:** HEADERS/DATA/CONTINUATION, flags, stream ID hợp lệ?
4. **Stream lifecycle:** request END_STREAM, response END_STREAM, reset/GOAWAY?
5. **Flow control:** connection window, stream window, outbound queue, peer consumption?
6. **Application:** authentication, route, body cap, deadline, response completion?
7. **Resources:** HPACK/header decode CPU, retained ByteBuf, worker queue, EventLoop lag?

Không gọi mọi stream timeout là lỗi mạng: thiếu xử lý END_STREAM, flow-control cạn hoặc EventLoop bị block đều có thể làm stream đứng mà TCP vẫn đang mở.

## 16. Bảo mật, giới hạn tài nguyên và shutdown

### 16.1. Giới hạn ở nhiều tầng

Một HTTP/2 connection có thể bị lạm dụng bằng rất nhiều stream creations/resets, HEADERS, HPACK expansion, CONTINUATION sequences, SETTINGS/PING floods, body payloads lớn hoặc slow streams. Giới hạn nào cũng có phạm vi riêng:

| Tầng | Ví dụ limit | Điều không được nhầm |
| --- | --- | --- |
| TCP/TLS | Max connections/handshake deadline | Không giới hạn số streams đang mở. |
| Framing | Max frame size/protocol validation | Max frame không phải max body. |
| Headers | Header-list và HPACK dynamic table bounds | Compressed bytes không là decoded bytes. |
| Streams | Concurrent stream cap/admission | SETTINGS không tự bảo vệ tổng heap. |
| Flow control | Stream/connection windows | Không thay queue/memory quotas. |
| Payload | Per-stream cumulative bytes + schema | Một DATA frame nhỏ vẫn có thể thuộc body cực lớn. |
| Time | Header/body/stream deadlines | Read idle timeout khác overall deadline. |
| Executor | Bounded tasks và cancellation | Không block EventLoop. |
| Outbound | Write watermarks, queue budget | Không write vô hạn khi peer chậm. |
| Global | User/tenant/IP quotas, circuit breakers | Một connection có thể chứa nhiều operations. |

`SETTINGS_MAX_CONCURRENT_STREAMS` và `maxHeaderListSize` là protocol settings/limit có semantics phụ thuộc hướng và phiên bản; cần xác minh decoder thực thi hard caps và quota application. Nếu server đã giữ body buffers của hàng trăm streams, việc hạ SETTINGS không tự giải phóng tất cả bộ nhớ đó.

### 16.2. HPACK không cung cấp bảo mật

HPACK nén headers, **không mã hóa**. Khi cần confidentiality trên đường truyền, dùng TLS với certificate validation/trust policy phù hợp. Redact `authorization`, `cookie`, `set-cookie` và các headers chứa secrets trong log. Pseudo-header `:authority` không chứng minh người dùng/tenant identity.

### 16.3. Stream reset flood và CPU amplification

Một client có thể mở rồi reset streams liên tục; active stream count luôn thấp nhưng server vẫn tốn công decode headers, tạo child handlers, lên lịch tasks và cleanup. Vì vậy cần đo **stream creation/reset rate** ngoài concurrent streams, và có per-connection/per-origin rate controls phù hợp.

Duy trì Netty/gateway ở bản đã vá lỗi bảo mật; đừng tự thay HTTP/2 parser bằng các thao tác cắt raw ByteBuf thiếu frame validation.

### 16.4. Retry phải theo ngữ nghĩa nghiệp vụ

Một RST_STREAM/GOAWAY hoặc TCP close **không tự chứng minh** server chưa thực thi yêu cầu có side effect. Với writes/transactions, dùng idempotency key, conditional update hoặc result lookup. Với reads idempotent, retry vẫn phải trong overall deadline, backoff có jitter và rate budget.

### 16.5. Graceful shutdown

Một service HTTP/2 có thể:

1. Ngừng nhận logical operations mới hoặc chuyển sang draining.
2. Phát GOAWAY bằng cơ chế HTTP/2/Netty phù hợp với connection state.
3. Cho streams đã được chấp nhận hoàn tất trong bounded grace period.
4. Fail/cancel operations quá deadline; release buffers, promises và timers.
5. Đóng parent TCP connection và shutdown EventLoopGroup sau khi cleanup.

GOAWAY là tín hiệu protocol, **không tự drain business worker queues**. Không tự điền last-stream-ID không phản ánh stream state. Đóng child stream khác với đóng parent TCP Channel đang chở nhiều streams.

### 16.6. Metrics cần có

- HTTP/2 TCP connections, ALPN negotiation failures, connection close reasons.
- Active/new/completed streams và stream creations/resets per second.
- Request latency p50/p95/p99; resets theo error codes; GOAWAY reasons.
- DATA bytes/body size per stream; decoded header list sizes và HPACK failures.
- Flow-control stalls, WINDOW_UPDATE behavior, writable transitions.
- Queued outbound bytes, allocator heap/direct usage, RSS và cgroup memory.
- Bounded worker queue depth, cancellation/deadline counts, EventLoop lag.

Tránh metric labels theo raw user-controlled `:path`, stream IDs hoặc Authorization header, vì cardinality sẽ tăng không kiểm soát.

## 17. Bài thực hành

### 17.1. Lab A — HEADERS, DATA và END_STREAM

Gửi GET không body (HEADERS END_STREAM=true), POST có HEADERS + nhiều DATA, và request kết thúc bằng trailers HEADERS END_STREAM=true. Viết state machine chỉ hoàn tất operation khi đúng end marker, không khi thấy HEADERS đầu.

### 17.2. Lab B — hai streams đồng thời

Dùng h2-capable client gửi hai requests trên cùng TCP connection. Cho server response frames xen kẽ; xác minh không trộn body, status và pending futures. Thử parent-frame handler dùng map theo stream, rồi so sánh child stream handler qua multiplexer.

### 17.3. Lab C — body cap và flow control

Đặt limit 1 MiB mỗi stream, nhiều DATA frames 16 KiB. Cho một stream vượt cap rồi reset hoặc trả HTTP error theo policy; stream còn lại vẫn hoạt động. Đo resource quota toàn connection và EventLoop latency khi peer đọc chậm.

### 17.4. Lab D — TLS ALPN và h2c

Dựng listener TLS/ALPN h2, xác minh codec chỉ cài khi chọn h2 thành công. Tách listener h2c prior-knowledge để thấy preface khác HTTP/1.1 upgrade. Không đưa HTTP/1.1 raw bytes vào H2 decoder.

### 17.5. Lab E — reset/GOAWAY/retry

Mô phỏng RST_STREAM và GOAWAY khi request vẫn in-flight. Với read-only request, thử bounded retry; với write có side effect, yêu cầu idempotency key hoặc xác minh kết quả trước khi retry.

### 17.6. Lab F — adapter sang HTTP object

Thử `Http2StreamFrameToHttpObjectCodec` và `HttpObjectAggregator` trong child stream pipeline, rồi so sánh với `Http2StreamFrame` handler: body retention, trailers, status mapping, code complexity và time-to-first-byte.

## 18. Câu hỏi tự kiểm tra

1. HTTP/2 frame khác HTTP request/response thế nào?
2. Một HTTP/2 TCP connection chở bao nhiêu streams và phụ thuộc giới hạn nào?
3. HTTP/2 frame header trên wire dài bao nhiêu byte?
4. Vì sao một TCP read không tương đương một frame hoàn chỉnh?
5. Stream ID có phạm vi unique nào? Client-initiated streams thường mang ID lẻ hay chẵn?
6. `Http2FrameCodecBuilder.forServer()` và `forClient()` khác nhau ra sao?
7. `Http2FrameCodec` xử lý bytes/frames theo chiều inbound/outbound như thế nào?
8. Vì sao `Http2FrameCodec` không tự tạo `FullHttpRequest`?
9. `Http2MultiplexHandler` giúp business handler isolation ra sao?
10. Child stream Channel có phải một TCP socket riêng không?
11. Không dùng multiplexer thì cần map state theo đối tượng nào?
12. HEADERS/DATA và SETTINGS/GOAWAY khác nhau về phạm vi?
13. `END_STREAM` có cùng nghĩa `END_HEADERS` không?
14. HEADERS với END_STREAM=true có thể biểu diễn request nào?
15. Vì sao server còn gửi response sau khi client END_STREAM?
16. Trailers có thể kết thúc stream không?
17. RST_STREAM có nhất thiết đóng toàn connection không?
18. GOAWAY thay đổi policy mở streams mới ra sao?
19. Pseudo-headers nào thay HTTP/1.1 request-line?
20. HPACK có thể tăng chi phí CPU/memory dù wire nhỏ không?
21. `:authority` có tự bảo đảm authorization/tenant isolation không?
22. Max frame size có phải body size cap không?
23. Có `content-length` trên HTTP/2 thì cần kiểm tra gì?
24. Flow-control stream window và connection window khác nhau ra sao?
25. Vì sao không tự gửi WINDOW_UPDATE vô hạn?
26. `SslHandler` và ALPN nằm ở đâu so với frame codec?
27. HTTP/2 over TLS, h2c prior knowledge và HTTP/1.1 Upgrade khác nhau thế nào?
28. Khi nào nên dùng `Http2StreamFrameToHttpObjectCodec`?
29. `Http2DataFrame` được auto-release trong trường hợp nào?
30. Muốn xử lý DATA bất đồng bộ cần copy/retain/release thế nào?
31. Vì sao không đợi `Future.sync()` trong EventLoop?
32. Request timeout có luôn là lỗi TCP không?
33. Retry sau GOAWAY có tự an toàn với thanh toán/transaction không?
34. EmbeddedChannel test stream handler có kiểm chứng preface/SETTINGS không?
35. Vì sao giới hạn concurrent streams không đủ phòng rapid-reset flood?
36. Những metrics nào cần quan sát khi HTTP/2 bị chậm dưới tải cao?

**Kết luận:** `Http2FrameCodec` quản lý binary HTTP/2 frames ở cấp **một connection**, chuyển bytes thành `Http2Frame` và ngược lại. `Http2MultiplexHandler` tách stream-specific frames thành các `Http2StreamChannel` riêng để quản lý state/cleanup theo stream; tất cả vẫn chia sẻ TCP/TLS, connection SETTINGS và flow control. Thiết kế đúng cần hiểu HEADERS, DATA, END_STREAM, RST_STREAM, GOAWAY, pseudo-headers/HPACK, ALPN, body limits, `ByteBuf` ownership và bounded async work; kiểm thử bằng cả `EmbeddedChannel` và HTTP/2 integration tests.


