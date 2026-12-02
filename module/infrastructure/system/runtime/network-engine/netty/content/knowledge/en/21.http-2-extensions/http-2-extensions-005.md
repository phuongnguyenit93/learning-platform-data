# Chuyển đổi HTTP object với thành phần codec phù hợp

## 1. Bài toán: business handler hiểu HTTP object nhưng transport là HTTP/2

Một ứng dụng Netty đã có handler xử lý `FullHttpRequest` và tạo `FullHttpResponse`. Khi thêm HTTP/2, developer dễ nghĩ chỉ cần thay `HttpServerCodec` bằng một codec HTTP/2 rồi giữ nguyên mọi thứ. Nhưng ở HTTP/2, dữ liệu trên connection được truyền bằng **frames có stream ID**, trong khi các `HttpObject` là mô hình message quen thuộc của Netty HTTP/1.x.

Ví dụ nghiệp vụ đơn giản:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        FullHttpRequest request) {
    String path = request.uri();
    // Validate, xử lý và tạo FullHttpResponse.
}
```

Handler này **không hiểu trực tiếp** `Http2HeadersFrame`, `Http2DataFrame` hay HTTP/2 flow control. Muốn tái sử dụng nó, cần một lớp chuyển đổi phù hợp, đặt **đúng vị trí trên pipeline của từng stream**.

Bài **“Chuyển đổi HTTP object với thành phần codec phù hợp”** thuộc chương **HTTP/2 và mở rộng** của mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`. Mô-đun hướng đến xây dựng client/server mạng bất đồng bộ với Netty, EventLoop, Channel, pipeline handler và codec, transport TCP/UDP; đồng thời quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử bằng EmbeddedChannel mà không chặn EventLoop.

**Mục tiêu:** phân biệt wire frames và HTTP objects, chọn đúng codec/adapter cho HTTP/2, cấu hình multiplexed stream Channel, hiểu header/body/trailer conversion, quản lý ownership/flow control, xử lý lỗi theo stream và kiểm thử pipeline.

## 2. Hai lớp biểu diễn: HTTP/2 frame và Netty HttpObject

HTTP/2 mã hóa nhiều request/response vào một kết nối thông qua các **streams độc lập**. Frames như HEADERS và DATA có quan hệ với stream; SETTINGS, PING, GOAWAY có ý nghĩa ở connection level.

Ở Netty có hai cách nhìn:

| Cấp | Ví dụ API | Mục đích |
| --- | --- | --- |
| HTTP/2 connection/frame model | `Http2FrameCodec`, `Http2HeadersFrame`, `Http2DataFrame` | Làm việc gần với frame, stream lifecycle, HTTP/2 semantics |
| HTTP/2 stream channel | `Http2MultiplexHandler`, `Http2StreamChannel` | Tách stream thành child Channel có pipeline riêng |
| HTTP object model | `HttpRequest`, `HttpResponse`, `HttpContent`, `LastHttpContent` | Giữ handler kiểu HTTP message quen thuộc |
| HTTP object full message | `FullHttpRequest`, `FullHttpResponse` | Gom header + body của một message nhỏ |
| Bridge stream frame ↔ object | `Http2StreamFrameToHttpObjectCodec` | Chuyển đổi HEADERS/DATA thành HttpObject và ngược lại |
| Message aggregator | `HttpObjectAggregator` | Tạo FullHttpRequest/FullHttpResponse với memory limit |

Chính bridge `Http2StreamFrameToHttpObjectCodec` quyết định handler HTTP object có nhận đúng loại message hay không. `Http2FrameCodec` và `Http2MultiplexHandler` không tự biến `Http2HeadersFrame` thành `FullHttpRequest`.

### 2.1. Cùng một HTTP operation nhưng hai biểu diễn khác nhau

Ví dụ request GET không có body trên HTTP/2:

```text
HTTP/2 stream #3
HEADERS:
  :method = GET
  :scheme = https
  :authority = api.example.test
  :path = /status
  END_STREAM = true
```

Bridge có thể chuyển thành một `FullHttpRequest` tương ứng để business handler nhìn thấy:

```text
FullHttpRequest
  method() = GET
  uri() = /status
  protocolVersion() = HTTP/1.1  // API object biểu diễn, KHÔNG phải wire protocol
  content().readableBytes() = 0
```

Giá trị `HTTP/1.1` trong object ở lớp tương thích **không có nghĩa TCP connection đã đổi giao thức sang HTTP/1.1**. Transport vẫn truyền HTTP/2 frames.

### 2.2. Không lẫn “byte decoder” với “message adapter”

- HTTP/2 frame codec giải mã bytes và xử lý HTTP/2 connection state.
- Multiplexer đưa stream frames vào đúng child Channel.
- Stream-to-object bridge chuyển frame thành HttpObject.
- Aggregator (nếu có) gom thành FullHttpRequest.
- Business handler nhận object phù hợp.

Thay đổi thứ tự hoặc bỏ một mắt xích có thể dẫn đến handler không nhận được message, decoder mismatch, memory leak hoặc viết sai loại object vào child Channel.

## 3. Kiến trúc parent Channel và child stream Channels

Một TCP/TLS connection HTTP/2 có nhiều streams. Với Netty multiplexing, phần connection nằm ở **parent Channel**, phần request/response có thể xử lý ở **child Channel** theo stream.

```mermaid
flowchart TB
    T["TCP Channel / TLS + ALPN<br/>HTTP/2 connection"]
    F["Http2FrameCodec<br/>connection frames"]
    M["Http2MultiplexHandler<br/>route stream frames"]
    S1["Child stream Channel #1"]
    S2["Child stream Channel #3"]
    S3["Child stream Channel #5"]
    C1["Http2StreamFrameToHttpObjectCodec"]
    C2["Http2StreamFrameToHttpObjectCodec"]
    C3["Http2StreamFrameToHttpObjectCodec"]
    A1["HttpObjectAggregator + handler A"]
    A2["HttpObjectAggregator + handler B"]
    A3["HttpObjectAggregator + handler C"]
    T --> F --> M
    M --> S1 --> C1 --> A1
    M --> S2 --> C2 --> A2
    M --> S3 --> C3 --> A3
```

**Inbound:**

1. Parent transport nhận TLS plaintext bytes sau `SslHandler`.
2. `Http2FrameCodec` decode HTTP/2 connection.
3. `Http2MultiplexHandler` đưa stream-specific HEADERS/DATA vào child channel.
4. `Http2StreamFrameToHttpObjectCodec` biến thành request/response objects.
5. `HttpObjectAggregator` (tùy chọn) tạo full message.
6. Handler nghiệp vụ xử lý object.

**Outbound** từ handler nghiệp vụ đi ngược:

1. `FullHttpResponse`/`HttpResponse`/`HttpContent`.
2. Bridge encode thành HEADERS/DATA frames.
3. Child channel chuyển frames qua multiplexer.
4. Parent frame codec encode HTTP/2 wire format.
5. TLS mã hóa rồi socket gửi bytes.

Một child channel không phải TCP socket mới: nhiều child streams dùng chung **một** underlying connection, congestion và connection-level flow control.

## 4. Chọn codec bằng ma trận trường hợp sử dụng

| Trường hợp | Thành phần phù hợp | Không nên làm |
| --- | --- | --- |
| HTTP/1.1 đơn thuần | `HttpServerCodec` hoặc `HttpClientCodec`, aggregator nếu cần | Gắn HTTP/2 frame codec vào HTTP/1.1 bytes |
| HTTP/2, xử lý frames trực tiếp | `Http2FrameCodecBuilder` + `Http2MultiplexHandler`; handler làm việc với `Http2StreamFrame` | Mong `FullHttpRequest` tự xuất hiện |
| HTTP/2, tái sử dụng HTTP object handler | Parent frame codec + multiplex; child `Http2StreamFrameToHttpObjectCodec`; optional aggregator | Đặt bridge tùy tiện trên parent để gộp mọi stream |
| HTTP/2 client mở stream mới | `Http2StreamChannelBootstrap`, child pipeline có codec và response handler | Write `FullHttpRequest` vào parent mà không có bridge thích hợp |
| Chuyển headers thủ công ở một điểm nhỏ | `HttpConversionUtil` | Coi utility như transport/stream lifecycle codec |
| Legacy connection-level adapters | `InboundHttp2ToHttpAdapter`, `HttpToHttp2ConnectionHandler` theo kiến trúc cụ thể | Trộn nguyên xi với stream multiplexing mà không hiểu state |
| HTTP/2 có body lớn/streaming | Bridge + `HttpContent` hoặc trực tiếp HEADERS/DATA frames | Gom toàn bộ vào aggregator không giới hạn |
| gRPC / extended CONNECT / custom frames | Handler giao thức chuyên biệt hoặc frame-native | Coi mọi HTTP/2 stream là REST `FullHttpRequest` |

`Http2MultiplexCodec`/`Http2MultiplexCodecBuilder` là API cũ được đánh dấu deprecated trong các bản Netty 4.1 hiện hành; hướng thay thế là `Http2FrameCodecBuilder` kết hợp `Http2MultiplexHandler`. Kiểm tra version thực tế trước khi chọn import. Các ví dụ bài này dùng nhóm API Netty 4.1 hiện hành.

## 5. Nhiệm vụ chính xác của từng handler

### 5.1. Http2FrameCodecBuilder / Http2FrameCodec

`Http2FrameCodecBuilder.forServer().build()` hoặc `forClient().build()` tạo handler quản lý HTTP/2 frame encoding/decoding, SETTINGS, stream IDs, flow-control state và giao thức ở connection level.

Nó **không** chuyển `Http2HeadersFrame` thành `HttpRequest`; business layer sẽ nhìn thấy frame model nếu không lắp adapter.

### 5.2. Http2MultiplexHandler

Tạo và quản lý `Http2StreamChannel` cho các streams. Nó phải được dùng cùng `Http2FrameCodec`, đúng thứ tự trong parent pipeline. Từng child channel nhận stream-specific frames; server có thể nhận inbound child streams, còn client mở outbound stream qua `Http2StreamChannelBootstrap`.

Một child channel active khi đăng ký EventLoop **không có nghĩa** HTTP/2 stream đã hoạt động trên wire; stream được khởi tạo khi HEADERS thích hợp được gửi/nhận. Giới hạn `SETTINGS_MAX_CONCURRENT_STREAMS` có thể khiến open/send stream bị từ chối hoặc chờ theo cấu hình.

### 5.3. Http2StreamFrameToHttpObjectCodec

Là bridge hai chiều:

```text
INBOUND:
  Http2HeadersFrame → HttpRequest / HttpResponse / FullHttpMessage
  Http2DataFrame    → HttpContent / LastHttpContent

OUTBOUND:
  HttpRequest / HttpResponse → Http2HeadersFrame
  HttpContent              → Http2DataFrame
  LastHttpContent          → END_STREAM hoặc trailers HEADERS
  FullHttpMessage          → HEADERS + DATA/END_STREAM tùy content/trailers
```

Constructor:

```java
new Http2StreamFrameToHttpObjectCodec(true);   // phía server
new Http2StreamFrameToHttpObjectCodec(false);  // phía client
new Http2StreamFrameToHttpObjectCodec(true, true);
```

Tham số `isServer` biểu thị phía server/client để xác định request hay response; `validateHeaders` kiểm tra HTTP object headers theo cấu hình. Không đặt false chỉ để chấp nhận input sai từ peer không tin cậy.

### 5.4. HttpObjectAggregator

Aggregator gom chuỗi `HttpMessage + HttpContent + LastHttpContent` thành `FullHttpMessage`, giữ body trong bộ nhớ tới khi hoàn chỉnh. Thường chỉ nên đặt trên **child stream pipeline** sau bridge nếu business logic cần FullHttpRequest.

```java
new HttpObjectAggregator(64 * 1024);
```

Giới hạn này là một **maxContentLength** cho nội dung message được aggregator chấp nhận, không phải giới hạn tổng số streams, connections, response buffers hoặc HTTP/2 flow-control window.

## 6. Không đặt HTTP/1.1 wire codec trên HTTP/2 child stream

Một cách lắp sai:

```java
// SAI: child channel nhận Http2StreamFrame, không phải raw HTTP/1.1 bytes.
stream.pipeline().addLast(
    new HttpServerCodec(),
    new HttpObjectAggregator(64 * 1024),
    businessHandler
);
```

`HttpServerCodec` là codec cho **HTTP/1.x byte stream**, không phải `Http2StreamFrame`. Child stream channel của `Http2MultiplexHandler` không chấp nhận tùy ý `ByteBuf` ghi thẳng vào pipeline head; những outbound writes đi tới head phải là `Http2StreamFrame`.

Pipeline đúng có **bridge** chuyển `HttpObject` ↔ `Http2StreamFrame` trước khi frame đi tới head.

### 6.1. Đặt codec nhầm ở parent cũng là lỗi

Nếu lắp `Http2StreamFrameToHttpObjectCodec` trên parent rồi dùng một `HttpObjectAggregator` chung để gom dữ liệu từ mọi streams, bạn có nguy cơ làm mất per-stream isolation. Trong kiến trúc multiplex được đề xuất, mỗi child stream có decoder/aggregator state riêng.

### 6.2. Không “chuyển HTTP/2 sang HTTP/1.1” ở tầng socket

Sự chuyển đổi trong bài là **chuyển đổi mô hình đối tượng trong JVM**, không phải một proxy bắt buộc rewrite HTTP/2 thành HTTP/1.1 wire format. Trên mạng vẫn là HTTP/2 khi ALPN/h2c đã chọn HTTP/2.

## 7. HTTP/2 headers và HTTP object headers

HTTP/2 có các pseudo-headers bắt đầu bằng dấu hai chấm:

| HTTP/2 header | Ý nghĩa | Biểu diễn trong object |
| --- | --- | --- |
| `:method` | Phương thức request | `HttpRequest.method()` |
| `:scheme` | Scheme của URI | Mapping/metadata dùng khi chuyển đổi |
| `:authority` | Authority/host và port nếu cần | Tương đương thông tin authority; bridge mapping phù hợp |
| `:path` | Path/query (theo semantics request) | `HttpRequest.uri()` |
| `:status` | Status của response | `HttpResponse.status()` |

Ví dụ frame:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /products?page=2
accept: application/json
```

Business handler dạng HttpObject có thể tiếp tục xử lý `request.method()`, `request.uri()` và `request.headers()`. Nhưng không nên assume biểu diễn mọi pseudo-header được chuyển y nguyên thành một ordinary HTTP/1.1 header.

### 7.1. Những gì không được mang nguyên xi lên HTTP/2 wire

Các header hop-by-hop/connection-specific của HTTP/1.x như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade` không được gửi theo cách HTTP/1.1 vào HTTP/2. HTTP/2 dùng END_STREAM, DATA và flow control thay vì chunked transfer coding trên wire.

`TE` trong HTTP/2 có quy tắc rất hạn chế, đáng chú ý là giá trị `trailers` theo tiêu chuẩn. Không cố sao chép arbitrary HTTP/1.1 headers lên HTTP/2 frame mà bỏ qua validation.

### 7.2. Header name, authority và cookie

HTTP/2 yêu cầu field names ở wire được lowercase theo chuẩn. Mapping `Host`/`:authority` cần giữ đúng semantics của request và reverse proxy; không trộn authority do client cung cấp với route/tenant được tin cậy khi chưa validate.

Cookies, repeated headers và pseudo-header order cũng có quy tắc HTTP/2 riêng. Sử dụng codec/utility chính thức thay vì tự concat strings.

### 7.3. HttpConversionUtil

`HttpConversionUtil` cung cấp các hàm như:

```java
Http2Headers h2 = HttpConversionUtil.toHttp2Headers(
    httpRequest, true);

HttpRequest h1Like = HttpConversionUtil.toHttpRequest(
    streamId, h2Headers, true);

HttpResponse h1LikeResponse = HttpConversionUtil.toHttpResponse(
    streamId, responseHeaders, true);
```

Các API trên chuyển **mô hình header/message**, không mở connection, không mux stream, không sinh automatic flow-control updates. Dùng utility khi cần mapping thủ công, không thay thế toàn bộ stream codec.

## 8. END_STREAM, body và trailers được chuyển thế nào?

Một stream HTTP/2 không nhất thiết có DATA frame. Flag `END_STREAM` xác định chiều gửi của stream đã kết thúc.

### 8.1. Header-only request

```text
Http2HeadersFrame(END_STREAM=true)
    → FullHttpRequest, body rỗng
```

Với phía client, header-only response tương ứng có thể thành `FullHttpResponse`.

### 8.2. Request có body

```text
Http2HeadersFrame(END_STREAM=false)
    → HttpRequest

Http2DataFrame(bytes="hello", END_STREAM=false)
    → HttpContent

Http2DataFrame(bytes="world", END_STREAM=true)
    → LastHttpContent

HttpObjectAggregator
    → FullHttpRequest(content="helloworld")
```

Với stream dữ liệu lớn, bỏ aggregator và xử lý `HttpContent` từng đoạn là giải pháp tiết kiệm bộ nhớ hơn.

### 8.3. Trailing headers

HTTP/2 có thể gửi trailing HEADERS sau DATA. Bridge chuyển chúng thành `LastHttpContent.trailingHeaders()`, tùy hướng/loại message. Trailer là metadata kết thúc message, không phải request HTTP mới.

```text
HEADERS initial (END_STREAM=false)
DATA    ...     (END_STREAM=false)
HEADERS trailers (END_STREAM=true)
    → HttpRequest + HttpContent + LastHttpContent(trailingHeaders)
```

### 8.4. Informational responses

`100 Continue` hoặc các 1xx phù hợp có semantics đặc biệt: không được coi informational response như final response kết thúc request. Bridge trong các phiên bản Netty 4.1 hiện hành có xử lý special-case cho informational HEADERS. Một client handler vẫn phải phân biệt informational và final responses.

`101 Switching Protocols` của HTTP/1.1 không phải cách mở WebSocket trên HTTP/2; extended CONNECT dùng semantics riêng và phải được hỗ trợ theo protocol/implementation.

## 9. Tại sao bản chuyển đổi có thể có Transfer-Encoding: chunked?

Một chi tiết dễ gây hiểu nhầm: tài liệu `Http2StreamFrameToHttpObjectCodec` mô tả việc chuyển đổi thành HTTP object có thể thêm header `Transfer-Encoding: chunked` để phù hợp với mô hình HTTP/1.x khi nội dung trải trên nhiều frames và chưa có Content-Length.

**Header này chỉ thuộc mô hình object tương thích nội bộ**, không có nghĩa HTTP/2 wire thực sự dùng HTTP/1.1 chunked transfer encoding.

```text
HTTP/2 wire: HEADERS + DATA + END_STREAM
     ↓ adapter
Netty HttpMessage (có thể được gắn chunked trong model)
     ↓ app handler
Netty HttpContent / LastHttpContent
```

Khi chuyển ngược sang HTTP/2 HEADERS, codec cần áp dụng HTTP/2 header rules, không phát arbitrary hop-by-hop headers lên wire. Nếu bạn dùng HTTP object tự tạo để write, vẫn nên tránh đưa những header không hợp lệ vào object.

## 10. FullHttpRequest/FullHttpResponse có thích hợp cho mọi stream?

Không. Aggregation hữu ích khi JSON body nhỏ, một response cần parse cả object hoặc khi reuse legacy handler. Nhưng HTTP/2 có thể phục vụ nhiều streams đồng thời trên một connection, nên memory pressure tăng theo tổng số streams.

Ví dụ:

```text
100 streams concurrently
× 2 MiB aggregate buffer/stream
= khoảng 200 MiB body buffering
(chưa tính ByteBuf capacity, headers, queues, allocators)
```

Vì vậy:

- Đặt `HttpObjectAggregator(maxContentLength)` có giới hạn thực tế.
- Giới hạn concurrent active streams và tổng bytes đang xử lý.
- Với uploads/downloads lớn, dùng streaming `HttpContent` hoặc frame-native `Http2DataFrame`.
- Dùng bounded executors và không chặn EventLoop bằng blocking JSON, database hoặc disk I/O.
- Khi offload body khỏi handler có auto-release, copy/retain và release đúng.
- Không nhầm HTTP/2 stream count với TCP connection count.

### 10.1. Chọn stream-native cho trường hợp cần kiểm soát sâu

Nếu hệ thống cần thay đổi hành vi theo window updates, xử lý RST_STREAM/GOAWAY, custom HTTP/2 extensions, PRIORITY/PING/SETTINGS hoặc tối ưu zero-copy cụ thể, frame-native handler có thể phù hợp hơn bridge HttpObject.

### 10.2. Ghép object không làm HTTP/2 trở thành HTTP/1.1

Dù business handler nhận `FullHttpRequest`, response streams khác nhau vẫn có thể xen kẽ trên cùng HTTP/2 TCP connection. Không áp đặt FIFO global request–response như HTTP/1.1 lên HTTP/2 multiplexing.

## 11. Reference counting khi chuyển từ Http2DataFrame sang HttpContent

Một số HTTP/2 stream frames, đặc biệt `Http2DataFrame`, giữ `ByteBuf` và tham gia reference counting. Stream codec có thể `retain()` content khi tạo `HttpContent`; adapter/framework sẽ có quy tắc release input theo pipeline contract.

Điều kiện an toàn cho handler:

1. Khi `SimpleChannelInboundHandler<FullHttpRequest>` hoặc `<HttpContent>` có autoRelease mặc định, **không tự release thêm** sau callback.
2. Nếu business logic cần data sau callback, copy bytes sang object riêng hoặc gọi retain đúng trước khi bàn giao cho worker.
3. Worker nhận ownership phải release trong `finally` kể cả exception/cancel.
4. Không lưu `Http2DataFrame.content()` hoặc `FullHttpRequest.content()` tham chiếu lâu dài mà không retain/copy.
5. Khi tạo outbound `FullHttpResponse` mới và write được tiếp nhận, Netty outbound pipeline sở hữu message; không tự release lần hai khi future thất bại.
6. Dùng `ResourceLeakDetector` trong test/debug phù hợp để bắt rò rỉ; không xem GC là cơ chế release pooled direct memory.

```java
// Sai: async task truy cập request.content() sau callback auto-release.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    executor.execute(() -> parse(request.content()));
}

// Đúng về ownership: sao chép phần dữ liệu cần thiết trước khi offload.
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    byte[] copy = new byte[request.content().readableBytes()];
    request.content().getBytes(request.content().readerIndex(), copy);
    executor.execute(() -> parse(copy));
}
```

Code trên giả định executor bounded và `parse(byte[])` là logic ứng dụng. Production phải giới hạn số bytes được copy/queued để không chuyển vấn đề từ reference counting sang heap exhaustion.

## 12. Quyết định server hay client bằng isServer

Constructor `Http2StreamFrameToHttpObjectCodec(boolean isServer)` cần được cấu hình chính xác cho child stream:

| Vị trí | Giá trị | Inbound mong đợi | Outbound thường gửi |
| --- | --- | --- | --- |
| HTTP/2 server stream | `true` | `HttpRequest`/`FullHttpRequest` | `HttpResponse`/`FullHttpResponse` |
| HTTP/2 client stream | `false` | `HttpResponse`/`FullHttpResponse` | `HttpRequest`/`FullHttpRequest` |

Nếu đặt sai, decoder có thể xử lý pseudo-headers sai kỳ vọng, tạo loại object không phù hợp hoặc fail validation.

Không dùng một instance handler **nghiệp vụ có mutable state** trên nhiều child streams nếu không thiết kế @Sharable/thread safety. `Http2StreamFrameToHttpObjectCodec` trong Netty 4.1 được công bố là sharable, nhưng việc bridge có thể share không khiến `HttpObjectAggregator` hoặc application handler stateful tự sharable.

## 13. Sơ đồ thiết kế production: compatibility ở stream boundary

```mermaid
flowchart TB
    P["Parent Channel"]
    A["SslHandler / ALPN nếu HTTPS"]
    B["Http2FrameCodec"]
    C["Http2MultiplexHandler"]
    D["Child Channel / stream n"]
    E["Http2StreamFrameToHttpObjectCodec(isServer)"]
    F["HttpObjectAggregator(maxBytes), optional"]
    G["Authorization + size validation"]
    H["Business handler (HttpObject)"]
    I["Async bounded executor"]
    P --> A --> B --> C --> D --> E --> F --> G --> H
    H --> I --> H
```

Parent giữ HTTP/2 connection-level logic; child giữ request-specific state. Không chia một aggregator chung cho mọi streams. Nếu business handler chuyên xử lý `Http2HeadersFrame` và `Http2DataFrame`, có thể bỏ bridge/aggregator và xử lý stream frames trực tiếp.

**Điểm chọn codec:** chuyển đổi object ở biên *từng stream*, không nhầm với TLS decode, HTTP/2 connection frame codec hoặc HTTP/1.1 byte codec.

## 14. Cấu hình parent HTTP/2 server và child stream codec

Đây là cấu hình mẫu khi **HTTP/2 đã được chọn** sau ALPN (HTTPS) hoặc cơ chế h2c đã được xử lý đúng ở tầng bootstrap. Code chỉ lắp HTTP/2 pipeline; nó không tự thực hiện TLS negotiation.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

public final class Http2ObjectServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_REQUEST_BYTES = 64 * 1024;

    @Override
    protected void initChannel(SocketChannel connection) {
        connection.pipeline().addLast(
            // Parent: HTTP/2 connection-level codec.
            Http2FrameCodecBuilder.forServer().build(),

            // Parent: mỗi inbound HTTP/2 stream là một child Channel.
            new Http2MultiplexHandler(
                new ChannelInitializer<Channel>() {
                    @Override
                    protected void initChannel(Channel stream) {
                        stream.pipeline().addLast(
                            // Child: HTTP/2 stream frames -> HTTP objects.
                            new Http2StreamFrameToHttpObjectCodec(true),
                            new HttpObjectAggregator(MAX_REQUEST_BYTES),
                            new SmallHttp2GetHandler()
                        );
                    }
                }
            )
        );
    }
}
```

Sơ đồ pipeline:

```text
Parent TCP Channel
  [TLS/ALPN nếu HTTPS]
  [Http2FrameCodec]
  [Http2MultiplexHandler]
          |
          +-- child stream #1:
          |     [Http2StreamFrameToHttpObjectCodec(true)]
          |     [HttpObjectAggregator(65536)]
          |     [SmallHttp2GetHandler]
          |
          +-- child stream #3:
          |     [codec(true)] -> [aggregator] -> [handler]
          |
          +-- child stream #5:
                [codec(true)] -> [aggregator] -> [handler]
```

**Lưu ý:** không thêm `HttpServerCodec` vào parent đang nói HTTP/2, và không thêm `HttpServerCodec` vào child stream. Nó thuộc HTTP/1.x byte-framing pipeline.

### 14.1. Vì sao cần child Channel riêng?

HTTP/2 cho phép stream #1 đang upload DATA, stream #3 trả response và stream #5 mới nhận HEADERS trên cùng TCP connection. Nếu một `HttpObjectAggregator` nhận tất cả stream frames mà không phân biệt stream, body của nhiều request có thể bị trộn.

Per-stream child pipeline tạo vùng trạng thái cô lập: mỗi aggregator chỉ gom message của stream đó. Nhưng child Channel **không** có TCP congestion control, socket hoặc network độc lập.

### 14.2. Khi không cần aggregator

Nếu handler muốn streaming, thay:

```java
stream.pipeline().addLast(
    new Http2StreamFrameToHttpObjectCodec(true),
    new StreamingHttpObjectHandler()
);
```

Streaming handler nhận `HttpRequest`, tiếp theo là các `HttpContent` và `LastHttpContent`. Nó phải quản lý request state và payload lifetime trong **chính stream Channel**, không assume mỗi callback chứa full body.

## 15. Business handler dùng FullHttpRequest trên HTTP/2

Mục tiêu của bridge là handler nghiệp vụ vẫn gần với cách xử lý HTTP/1.x ở tầng object. Ví dụ sau hỗ trợ GET không có body:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;

import java.nio.charset.StandardCharsets;

public final class SmallHttp2GetHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            FullHttpRequest request) {

        final HttpResponseStatus status;
        final String text;

        if (!request.decoderResult().isSuccess()) {
            status = HttpResponseStatus.BAD_REQUEST;
            text = "Malformed request";
        } else if (!request.method().equals(HttpMethod.GET)
                || request.content().isReadable()) {
            status = HttpResponseStatus.METHOD_NOT_ALLOWED;
            text = "Demo supports GET without body";
        } else if ("/health".equals(request.uri())) {
            status = HttpResponseStatus.OK;
            text = "healthy";
        } else {
            status = HttpResponseStatus.NOT_FOUND;
            text = "Not found";
        }

        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

        // HTTP/1.1 ở đây là version của HttpObject, không phải wire protocol.
        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1,
            status,
            Unpooled.wrappedBuffer(bytes));

        response.headers().set(
            HttpHeaderNames.CONTENT_TYPE,
            "text/plain; charset=utf-8");
        HttpUtil.setContentLength(response, bytes.length);

        ctx.writeAndFlush(response)
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Không đóng parent Channel. Bridge sẽ encode HTTP/2 response.
    }
}
```

**Điểm cần hiểu:**

- `request.uri()` và `request.method()` đến từ conversion của HTTP/2 pseudo-headers.
- `FullHttpRequest` được auto-release sau callback, vì đây là `SimpleChannelInboundHandler` mặc định.
- Response body được tạo bằng `ByteBuf` và chuyển ownership cho outbound pipeline khi write được chấp nhận.
- Việc response là `FullHttpResponse(HttpVersion.HTTP_1_1,...)` **không** có nghĩa gửi HTTP/1.1 start-line lên socket. Bridge tạo HEADERS/DATA HTTP/2.
- `CLOSE_ON_FAILURE` đóng **child stream Channel** khi write fail; nó không được sử dụng như chính sách đóng toàn TCP connection trong mọi trường hợp.
- Không gọi `ctx.channel().parent().close()` sau mỗi response: HTTP/2 cần giữ parent cho các streams khác.

### 15.1. Response 204 hoặc HEAD không có body

Một production handler phải đảm bảo body semantics phù hợp với status/method: 204/304 và phản hồi của HEAD không được phát body như response 200 thông thường. Không chỉ đổi status mà vẫn gửi arbitrary ByteBuf rồi kỳ vọng bridge sửa nghiệp vụ giúp.

### 15.2. Ứng dụng bất đồng bộ

Nếu handler cần database hoặc CPU nặng, copy phần request cần thiết (URI, headers hợp lệ, payload) trước khi callback auto-release, offload sang bounded executor, rồi schedule response writing về EventLoop của **stream Channel**.

```java
// Minh họa kiểu triển khai, không phải class đầy đủ:
final Channel stream = ctx.channel();
final String path = request.uri();

backend.fetch(path).whenComplete((value, error) -> {
    stream.eventLoop().execute(() -> {
        if (!stream.isActive()) return;
        // Xây FullHttpResponse với dữ liệu đã copy/immutable.
        // stream.writeAndFlush(response);
    });
});
```

Không giữ reference tới `FullHttpRequest`/`ByteBuf` sau khi callback trả về nếu chưa retain/copy. Không block EventLoop bằng `Future.get()`, `sync()` hay database sync call.

## 16. Client HTTP/2: parent cho connection, child cho mỗi outbound request

Client cũng cần parent HTTP/2 frame codec và multiplexer:

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;

public final class Http2ClientConnectionSetup {

    public static void configure(Channel connection) {
        connection.pipeline().addLast(
            Http2FrameCodecBuilder.forClient().build(),
            new Http2MultiplexHandler(
                new ChannelInboundHandlerAdapter()
            )
        );
    }

    private Http2ClientConnectionSetup() {}
}
```

Trong ví dụ này, handler cho các streams do peer tạo chỉ là placeholder. Production phải xử lý hoặc từ chối peer-initiated streams/events đúng HTTP/2 semantics và tránh leak; ví dụ không triển khai server push.

**Không** gọi `writeAndFlush(FullHttpRequest)` trực tiếp vào parent Channel sau khi gắn `Http2FrameCodec`, trừ khi pipeline có conversion layer chuyên biệt được thiết kế rõ. Với kiến trúc multiplex, tạo **child stream channel** cho từng request.

### 16.1. Http2StreamChannelBootstrap mở stream outbound

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelInitializer;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

public final class Http2ObjectClientCalls {

    public static void getHealth(Channel parent) {

        Http2StreamChannelBootstrap bootstrap =
            new Http2StreamChannelBootstrap(parent)
                .handler(new ChannelInitializer<Channel>() {
                    @Override
                    protected void initChannel(Channel stream) {
                        stream.pipeline().addLast(
                            new Http2StreamFrameToHttpObjectCodec(false),
                            new HttpObjectAggregator(64 * 1024),
                            new ClientFullResponseHandler()
                        );
                    }
                });

        bootstrap.open().addListener(open -> {
            if (!open.isSuccess()) {
                System.err.println("Cannot open HTTP/2 stream: "
                    + open.cause());
                return;
            }

            Http2StreamChannel stream = open.getNow();

            FullHttpRequest req = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET,
                "/health");

            req.headers().set(
                HttpHeaderNames.HOST,
                "api.example.test");

            stream.writeAndFlush(req)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        });
    }

    private Http2ObjectClientCalls() {}
}
```

`bootstrap.open()` trả `Future<Http2StreamChannel>` bất đồng bộ. Child Channel sẽ có stream-to-object bridge để encode request thành HEADERS (và DATA nếu có body). Code giả định parent đã thiết lập đúng HTTP/2 sau ALPN/h2c và còn active.

Với HTTPS, cần cấu hình TLS SNI/hostname verification chính xác và scheme/authority phù hợp. `Host` trong HTTP object có thể được bridge dùng khi chuyển sang `:authority`; không tự gắn pseudo-headers vào ordinary HTTP/1.x headers theo cảm tính.

### 16.2. Handler nhận FullHttpResponse của một stream

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpStatusClass;

import java.nio.charset.StandardCharsets;

public final class ClientFullResponseHandler
        extends SimpleChannelInboundHandler<FullHttpResponse> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            FullHttpResponse response) {

        int status = response.status().code();
        if (response.status().codeClass() ==
                HttpStatusClass.INFORMATIONAL) {
            // Không coi 1xx là final response.
            return;
        }

        String body = response.content()
            .toString(StandardCharsets.UTF_8);

        System.out.println("HTTP/2 status=" + status
            + ", body=" + body);

        // Nếu caller cần kết quả, copy dữ liệu rồi complete Promise
        // của riêng stream này, không dùng FIFO global HTTP/1.1.
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Stream failed: " + cause);
        ctx.close();
    }
}
```

Ví dụ in response để minh họa. Production cần promise hoàn tất đúng một lần, timeout/cancellation per stream, kiểm tra body size/UTF-8, RST_STREAM và GOAWAY events, không chỉ log rồi quên request.

### 16.3. Không dùng FIFO toàn connection để ghép response

HTTP/2 có stream IDs, streams khác nhau có thể hoàn tất out-of-order. Child Channel giúp ứng dụng ghép response với request bằng **context của stream**, không dùng HTTP/1.1 FIFO trên parent Channel.

## 17. Khi cần xử lý frames trực tiếp, bỏ bridge

Đôi khi business handler không cần HTTP object model. Ví dụ một service streaming muốn nhìn HEADERS và DATA riêng:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;

public final class StreamFrameHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Http2StreamFrame frame) {

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headers = (Http2HeadersFrame) frame;
            // headers.headers(), headers.isEndStream()
        } else if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            // data.content() chỉ dùng trong callback,
            // hoặc retain/copy trước khi xử lý async.
        }
    }
}
```

Với cách này, **không lắp `Http2StreamFrameToHttpObjectCodec`**, bởi bạn muốn stream frames đi thẳng đến handler. Handler phải quan tâm END_STREAM, trailers, flow control, reset, message size và ByteBuf ownership.

Một `Http2DataFrame` mang reference-counted ByteBuf; khi handler dùng `SimpleChannelInboundHandler` autoRelease, không release trùng. Nếu forward downstream, retain đúng khi cần.

### 17.1. Frame nào không chuyển thành HTTP object thông thường?

`Http2StreamFrameToHttpObjectCodec` chủ yếu chuyển `Http2HeadersFrame` và `Http2DataFrame`. Không coi:

- `RST_STREAM`
- `GOAWAY`
- `SETTINGS`
- `PING`
- `WINDOW_UPDATE`
- Extension/unknown frame

là những `FullHttpRequest`/`FullHttpResponse`. Các frame/events còn lại cần được xử lý tại layer HTTP/2 connection/stream thích hợp.

## 18. Legacy adapters: vì sao không trộn tùy tiện?

Netty còn có API theo lối chuyển đổi ở connection level:

- `InboundHttp2ToHttpAdapter`: chuyển dữ liệu inbound HTTP/2 header/body thành HTTP/1.x-like objects theo connection state.
- `HttpToHttp2ConnectionHandler`: encode HTTP object writes thành HTTP/2 wire frames ở kiến trúc khác.
- `InboundHttpToHttp2Adapter`: dùng trong một số luồng chuyển HTTP/1.x objects sang HTTP/2 frame listener.
- Các builder tương ứng như `InboundHttp2ToHttpAdapterBuilder` hoặc `HttpToHttp2ConnectionHandlerBuilder`.

Đây **không phải** các mảnh thay thế 1:1 cho `Http2StreamFrameToHttpObjectCodec` đặt sau `Http2MultiplexHandler`.

| Điểm khác | Stream-to-object bridge | Legacy adapters/connection handler |
| --- | --- | --- |
| Vị trí điển hình | Child stream pipeline | Connection-level handler/decoder |
| Isolation | Mỗi stream có Channel/pipeline riêng | Có thể quản lý nhiều streams bằng state riêng của adapter |
| Input/output | `Http2StreamFrame` ↔ `HttpObject` | Http2Connection decoder/encoder và adapter theo contract |
| Migration | Tái sử dụng HTTP object handler trên child stream | Tích hợp handler kiến trúc cũ |
| Rủi ro | Sai isServer, thiếu stream isolation, aggregation OOM | Stream ID mapping, adapter buffers và lifecycle phức tạp |

Nếu project đã dùng legacy adapter và hoạt động ổn định, có thể tiếp tục theo version hỗ trợ, nhưng khi thay đổi kiến trúc nên chọn **một** mô hình rõ ràng. Không vô tình lắp cả hai pipeline conversion tạo double-aggregation, sai ownership hoặc duplicate messages.

## 19. TLS ALPN, h2 và h2c: codec không tự đàm phán protocol

Trước khi nhận HTTP/2 bytes, client và server phải thống nhất protocol:

- **HTTPS + ALPN:** TLS negotiation chọn `h2` hoặc `http/1.1`.
- **h2c prior knowledge:** phía hai đầu thỏa thuận trước dùng HTTP/2 cleartext.
- **h2c Upgrade:** bắt đầu bằng HTTP/1.1 Upgrade flow rồi chuyển protocol theo chuẩn.

Thêm `Http2FrameCodec` không tự động thực hiện ALPN hay h2c Upgrade.

### 19.1. Chọn pipeline theo ALPN

```text
TLS handshake
  → negotiated application protocol = h2
       → Http2FrameCodec
       → Http2MultiplexHandler
       → child Http2StreamFrameToHttpObjectCodec

  → negotiated application protocol = http/1.1
       → HttpServerCodec / HttpClientCodec
       → HttpObjectAggregator (optional)
       → HTTP/1.1 business handler
```

Trong Netty, `ApplicationProtocolNegotiationHandler` thường được dùng để chọn pipeline sau handshake. Server TLS context cần advertise ALPN protocols phù hợp; client cần cấu hình SNI và hostname verification.

### 19.2. HTTP/1.1 fallback không dùng HTTP/2 child codec

Nhánh HTTP/1.1 có codec riêng. Không gửi HTTP/2 connection preface cho HTTP/1.1 server và không decode HTTP/2 frames bằng HttpServerCodec.

### 19.3. Phân biệt transport failure, TLS failure và stream failure

Một HTTP/2 stream bị reset không nhất thiết làm TCP connection chết; trái lại TLS handshake failure làm cả connection không usable. Logging và retry policies phải phân biệt các phạm vi này.

## 20. Flow control và backpressure trong HTTP/2

HTTP/2 có flow-control windows ở **stream level** và **connection level** cho DATA frames. Chuyển frame thành HTTP object **không loại bỏ** các giới hạn này.

Những yếu tố cần hiểu:

1. Receiver chỉ có thể cho phép peer gửi DATA trong window đã công bố.
2. Sender cần chờ window/peer consumption trước khi gửi lượng DATA vượt khả năng nhận.
3. Các stream chia sẻ connection-level window và network transport.
4. `Http2MultiplexHandler` cung cấp writability signal của child stream, nhưng javadoc lưu ý child có thể **không biết đầy đủ trạng thái connection-level flow-control window**.
5. Nếu producer bỏ qua writability, data có thể bị buffer trong parent và gây memory pressure.
6. Với `HttpObjectAggregator`, một handler không nhận FullHttpMessage cho tới khi body đầy đủ; việc giữ object lớn có thể làm tăng memory và ảnh hưởng inbound consumption.

### 20.1. Child writability không phải remote application ACK

`channel.isWritable()` phản ánh khả năng ghi cục bộ/flow-control view của Channel, **không** có nghĩa remote application đã parse/commit HTTP request.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx)
        throws Exception {
    if (ctx.channel().isWritable()) {
        resumeProducer(ctx.channel());
    } else {
        pauseProducer(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducer` và `pauseProducer` là logic app. Với nhiều streams, cần quota aggregate per parent connection để không cho một stream chiếm hết outbound buffers.

### 20.2. Đừng tự gửi WINDOW_UPDATE bừa bãi

Nếu dùng frame codec/multiplexer, Netty cung cấp flow-control machinery theo API đang dùng. Khi xử lý frames trực tiếp ở connection-level, có thể phải quản lý phần consumption/WINDOW_UPDATE theo contract codec. **Không** thêm manual WINDOW_UPDATE task vào mọi business handler chỉ vì đã nhận `HttpContent`: có thể làm sai accounting hoặc phá backpressure.

### 20.3. Giới hạn memory nhiều tầng

- Max concurrent HTTP/2 streams theo policy và SETTINGS.
- Max body bytes mỗi stream, không chỉ mỗi connection.
- Max aggregate bodies đang buffer.
- Max pending outbound bytes.
- Bounded task queue/worker concurrency.
- Timeout/idle/per-stream deadline.
- Giới hạn headers/pseudo-header validation và compression resource use.

HTTP/2 multiplexing giúp cải thiện concurrency, nhưng **không tự bảo đảm memory bounded**.

## 21. Stream lifecycle, RST_STREAM và GOAWAY

Một HTTP/2 stream có hai chiều gửi/nhận; `END_STREAM` đóng một chiều. Khi cả hai chiều đã kết thúc hoặc stream bị reset, stream có thể đóng hoàn toàn theo HTTP/2 state machine.

Cần phân biệt:

- `Http2HeadersFrame(..., END_STREAM=true)`: kết thúc phần gửi message theo hướng đó.
- `Http2DataFrame(..., END_STREAM=true)`: kết thúc sau body.
- `RST_STREAM`: chấm dứt stream, có thể có lỗi.
- `GOAWAY`: tín hiệu connection shutdown, kiểm soát stream IDs có thể được xử lý/retry.
- Parent Channel inactive: mọi active child streams trên connection này bị ảnh hưởng.

### 21.1. Bridge không biến RST_STREAM thành FullHttpResponse status 500

RST_STREAM không phải một HTTP final response. Client phải fail promise của stream đó bằng lỗi transport/protocol phù hợp. Không synthesize response 500 rồi mặc định ứng dụng remote đã trả 500.

### 21.2. GOAWAY ảnh hưởng retry

Một connection nhận GOAWAY cần tránh tạo streams mới vượt phạm vi cho phép và đánh giá retry theo last processed stream semantics, application idempotency và overall deadlines. Không retry POST/side-effect chỉ vì thấy GOAWAY mà thiếu idempotency contract.

### 21.3. Stream timeout khác connection timeout

Một stream chậm có thể hết deadline nhưng connection vẫn chứa nhiều streams khỏe. Hủy stream phù hợp bằng reset/close stream theo policy, **không** đóng TCP parent ngay khi một child stream timeout, trừ khi connection thật sự không còn khỏe hoặc protocol error phạm vi connection.

## 22. Conversion compatibility không đồng nghĩa hỗ trợ mọi HTTP/2 extension

HTTP/2 có nhiều trường hợp đặc biệt:

- Request/response trailers.
- Informational headers.
- Extended CONNECT theo RFC 8441, bao gồm `:protocol` trong các trường hợp phù hợp.
- WebSocket over HTTP/2 cần hỗ trợ extended CONNECT, không giả lập HTTP/1.1 Upgrade.
- Server push (PUSH_PROMISE) và chính sách hỗ trợ/không hỗ trợ.
- GOAWAY, RST_STREAM và các frame không chuyển thành object thông thường.
- Header compression HPACK, custom/unknown extension frames.

Một bridge HttpObject giúp reuse handler phổ thông, **không** bảo đảm toàn bộ features/protocol extensions đều có biểu diễn 1:1.

### 22.1. Extended CONNECT

Với extended CONNECT, pseudo-header `:protocol` tạo semantics khác CONNECT tunnel thông thường. Một số phiên bản `HttpConversionUtil` hỗ trợ extension headers để giữ lại thông tin liên quan trong HttpObject, nhưng ứng dụng vẫn phải **phân biệt** handshake, authentication và chuyển ownership stream sang protocol chuyên biệt. Không suy ra WebSocket thành công từ một `HttpRequest.method() == CONNECT` đơn thuần.

### 22.2. HPACK và logging

HPACK nén HTTP/2 header blocks, nhưng business handler thấy đã decode headers. Ghi log quá mức vào toàn bộ headers có thể để lộ authorization, cookies, tokens. Không đổ raw HTTP/2 compressed frames vào logs thông thường; dùng logging có masking.

### 22.3. “H2 support” không đồng nghĩa gRPC support

gRPC dùng HTTP/2 nhưng thêm semantics cho method, content-type, message framing, compression, trailers/status và deadlines. Một `Http2StreamFrameToHttpObjectCodec` cộng `HttpObjectAggregator` không tự biến business handler REST thành gRPC server.
## 23. EmbeddedChannel test: HEADERS END_STREAM thành FullHttpRequest

Có thể kiểm thử bridge độc lập với TCP/TLS. `EmbeddedChannel` giúp kiểm tra chuyển đổi các objects trong pipeline, nhưng không tạo HTTP/2 connection thực hoặc kiểm tra toàn bộ HPACK/flow control.

### 23.1. Test request không có body

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class Http2ObjectBridgeTest {

    @Test
    void endStreamHeadersBecomeFullHttpRequest() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new Http2StreamFrameToHttpObjectCodec(true));

        Http2Headers headers = new DefaultHttp2Headers()
            .method("GET")
            .scheme("https")
            .authority("api.example.test")
            .path("/health");

        try {
            assertTrue(ch.writeInbound(
                new DefaultHttp2HeadersFrame(headers, true)));

            FullHttpRequest request = ch.readInbound();
            assertNotNull(request);

            try {
                assertEquals(HttpMethod.GET, request.method());
                assertEquals("/health", request.uri());
                assertEquals(0, request.content().readableBytes());
            } finally {
                request.release();
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này chỉ dùng bridge, không có `Http2FrameCodec` parent. Một `DefaultHttp2HeadersFrame` không gắn stream ID thật vẫn đủ cho unit test conversion của object theo cách hiện tại; integration test phải kiểm tra stream lifecycle thực.

### 23.2. Trường hợp chỉ có HEADERS khác với stream body

`END_STREAM=true` trên initial HEADERS có nghĩa không còn body/trailers ở chiều đó. Bridge có thể tạo full object ngay. Còn `END_STREAM=false` có nghĩa message chưa kết thúc; chờ DATA hoặc trailing HEADERS sau.

## 24. EmbeddedChannel test: DATA và LastHttpContent

### 24.1. Không dùng aggregator: thấy các HTTP objects theo từng phần

Bổ sung method dưới vào class test:

```java
@Test
void headersAndDataBecomeHttpObjectSequence() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new Http2StreamFrameToHttpObjectCodec(true));

    Http2Headers headers = new DefaultHttp2Headers()
        .method("POST")
        .scheme("https")
        .authority("api.example.test")
        .path("/echo");

    try {
        assertTrue(ch.writeInbound(
            new DefaultHttp2HeadersFrame(headers, false)));

        io.netty.handler.codec.http.HttpRequest req = ch.readInbound();
        assertNotNull(req);
        assertEquals(HttpMethod.POST, req.method());
        assertEquals("/echo", req.uri());

        assertTrue(ch.writeInbound(
            new io.netty.handler.codec.http2.DefaultHttp2DataFrame(
                io.netty.buffer.Unpooled.copiedBuffer(
                    "hello", java.nio.charset.StandardCharsets.UTF_8),
                true)));

        io.netty.handler.codec.http.LastHttpContent last =
            ch.readInbound();
        assertNotNull(last);

        try {
            assertEquals("hello",
                last.content().toString(
                    java.nio.charset.StandardCharsets.UTF_8));
        } finally {
            last.release();
        }

        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

`HttpRequest` ở đây không phải full message, nên không release nó như ByteBuf nếu nó không ReferenceCounted. `LastHttpContent` giữ ByteBuf và cần release bởi test sau khi dùng.

### 24.2. Có HttpObjectAggregator: gom thành FullHttpRequest

```java
@Test
void aggregatorCombinesHeadersAndData() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new Http2StreamFrameToHttpObjectCodec(true),
        new io.netty.handler.codec.http.HttpObjectAggregator(8 * 1024));

    Http2Headers headers = new DefaultHttp2Headers()
        .method("POST")
        .scheme("https")
        .authority("api.example.test")
        .path("/echo");

    try {
        assertFalse(ch.writeInbound(
            new DefaultHttp2HeadersFrame(headers, false)));

        assertTrue(ch.writeInbound(
            new io.netty.handler.codec.http2.DefaultHttp2DataFrame(
                io.netty.buffer.Unpooled.copiedBuffer(
                    "hello", java.nio.charset.StandardCharsets.UTF_8),
                true)));

        FullHttpRequest request = ch.readInbound();
        assertNotNull(request);
        try {
            assertEquals("hello",
                request.content().toString(
                    java.nio.charset.StandardCharsets.UTF_8));
        } finally {
            request.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Khi dùng aggregator, chỉ sau khi thấy end-of-message, inbound queue mới có `FullHttpRequest`. Với message trên 8 KiB, aggregator sẽ xử lý theo chính sách oversized content của Netty; production phải có error-handling tương thích với HTTP/2 stream.

### 24.3. Trailing HEADERS thành trailingHeaders()

Một bài test bổ sung cần gửi:

```text
Initial HEADERS :method=POST ... END_STREAM=false
DATA "payload" END_STREAM=false
Trailers HEADERS x-checksum=abc END_STREAM=true
```

Sau bridge, `LastHttpContent.trailingHeaders()` cần chứa header hợp lệ đã được chuyển đổi. Nếu dùng aggregator, xác minh `FullHttpRequest.trailingHeaders()` thay vì chỉ kiểm tra body. Không ghép trailing HEADERS thành một `HttpRequest` mới.

## 25. EmbeddedChannel test: FullHttpResponse outbound thành HEADERS/DATA

Server business handler thường viết `FullHttpResponse`. Kiểm thử rằng bridge tạo frames thay vì ghi raw HTTP/1.1 bytes:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;

import org.junit.jupiter.api.Test;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class Http2OutboundBridgeTest {

    @Test
    void fullResponseBecomesHeadersAndData() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new Http2StreamFrameToHttpObjectCodec(true));

        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1,
            HttpResponseStatus.OK,
            Unpooled.copiedBuffer("OK", StandardCharsets.UTF_8));

        HttpUtil.setContentLength(response, 2);

        try {
            assertTrue(ch.writeOutbound(response));

            Http2HeadersFrame headers = ch.readOutbound();
            Http2DataFrame data = ch.readOutbound();

            assertNotNull(headers);
            assertNotNull(data);

            try {
                assertEquals("200", headers.headers().status().toString());
                assertFalse(headers.isEndStream());
                assertEquals("OK", data.content().toString(
                    StandardCharsets.UTF_8));
                assertTrue(data.isEndStream());
            } finally {
                // HEADERS frame không giữ ByteBuf ở ví dụ này;
                // DATA frame phải release.
                data.release();
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Trong unit test bridge, frames không nhất thiết đã có stream ID như trong HTTP/2 connection thật. Mục tiêu là xác minh quy tắc chuyển đổi đối tượng; `Http2FrameCodec`/multiplexer sẽ chịu trách nhiệm wire encoding và stream state trong integration test.

### 25.1. Empty FullHttpResponse có thể chỉ cần HEADERS

Khi body rỗng và không có trailing headers, bridge có thể tạo một HEADERS frame với `END_STREAM=true`, không cần DATA frame rỗng. Test không được hardcode rằng mọi FullHttpResponse đều tạo đúng hai frames.

### 25.2. Không giữ FullHttpResponse sau write

Trong `writeOutbound(response)`, ownership của response đi vào codec. Unit test không gọi thêm `response.release()` khi codec đã xử lý và giải phóng. Nhưng test phải release mọi `Http2DataFrame` lấy khỏi outbound queue.

## 26. Kiểm thử multiplex thực cần parent + nhiều streams

Test độc lập bridge không mô phỏng toàn bộ HTTP/2. Một integration test đáng tin cậy cần:

1. Thiết lập parent HTTP/2 connection qua loopback (h2c prior knowledge trong lab hoặc TLS ALPN).
2. Cài `Http2FrameCodecBuilder.forServer()/forClient()` trên hai phía.
3. Cài `Http2MultiplexHandler` tạo child channels.
4. Client dùng `Http2StreamChannelBootstrap` mở ít nhất hai streams.
5. Gửi GET /slow và /fast, cho backend xử lý khác thứ tự.
6. Xác minh response của /fast có thể hoàn tất trước /slow **trên stream riêng**.
7. Đảm bảo body/trailer của hai streams không trộn.
8. Một stream bị reset hoặc timeout không mặc định làm parent TCP Channel đóng.
9. GOAWAY/connection close làm outstanding requests nhận failure và cleanup.
10. Leak detector/metrics không cho thấy ByteBuf retained sau close.
11. Test max concurrent streams và backpressure.
12. Khi HTTPS, test ALPN `h2`, SNI/certificate verification và fallback nếu client/server hỗ trợ.

### 26.1. Tránh khẳng định HTTP/2 bảo đảm mọi request hoàn tất out-of-order

HTTP/2 **cho phép** các streams độc lập, không áp đặt HTTP/1.1 final-response FIFO toàn connection. Nó không hứa /fast luôn xong trước /slow: network congestion, connection flow control, EventLoop lag hoặc backend có thể khiến cả hai chậm.

### 26.2. Phân biệt Netty EmbeddedChannel và socket network test

- `EmbeddedChannel(bridge, aggregator)` test object transformation.
- `EmbeddedChannel(frame codec, multiplex...)` có thể test nhiều phần protocol nếu cấu hình đúng, nhưng khó mô phỏng đầy đủ network.
- Socket loopback integration test là nơi xác minh HPACK, stream IDs, SETTINGS, multiplex, connection/stream lifecycle.
- Fault injection/test network để xác minh latency/loss/GOAWAY/RST_STREAM/flow-control behavior dưới tải.

## 27. Failure handling: decoder errors, stream errors và connection errors

| Failure | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Bad pseudo-headers | Decoder/protocol error ở headers | Reject/reset stream hoặc connection theo HTTP/2 error scope |
| HTTP object quá lớn | Aggregator báo oversized content | Fail/reject stream, giới hạn memory |
| Invalid UTF-8/application schema | Business validation | HTTP error response hợp lệ trong stream |
| RST_STREAM | Stream bị reset | Fail promise của stream, cleanup |
| GOAWAY | Connection đang đóng | Ngừng tạo stream mới, đánh giá retry |
| Parent Channel inactive | TCP/TLS connection đóng | Fail outstanding streams/requests |
| Outbound write failure | Future failure | Release đúng ownership, fail request/stream |
| Timeout nghiệp vụ | Không nhận final response đúng hạn | Cancel/reset stream theo policy, không đóng parent mặc định |
| EventLoop blocked | Timer/IO trễ bất thường | Offload blocking work, đo event loop lag |

### 27.1. Phạm vi lỗi quyết định phạm vi đóng

HTTP/2 phân biệt lỗi stream và lỗi connection. Một malformed stream có thể cần RST_STREAM; một lỗi connection-level có thể làm cả session không còn hợp lệ. Không biến mọi exception ở child handler thành `ctx.channel().parent().close()`.

### 27.2. Đừng coi RST_STREAM như HTTP 500

Không có final HTTP response đồng nghĩa ứng dụng không có status để đọc. RST_STREAM là protocol signal; client phải ánh xạ nó sang exception/trạng thái kết nối riêng, không bịa status 500 như thể server đã trả.

### 27.3. Stream cancellation và idempotency

Caller hủy request không bảo đảm server chưa nhận hoặc chưa commit. Nếu request có side effect, retry phải dựa trên idempotency contract/overall deadline; RST_STREAM không phải rollback giao dịch.

## 28. Observability: đo đúng connection, stream và conversion

Đề xuất metrics:

| Metric | Mục đích |
| --- | --- |
| http2_active_connections | Số parent TCP/TLS sessions |
| http2_active_streams | Số streams đang hoạt động |
| http2_stream_open_failures_total | Không mở được stream mới |
| http2_stream_resets_total | RST_STREAM theo reason |
| http2_goaway_total | Connection shutdown signals |
| http2_headers_validation_failures_total | Pseudo-headers hoặc regular headers sai |
| http2_object_aggregation_reject_total | Body vượt limit |
| http2_request_body_bytes | Body-size distribution |
| http2_outbound_pending_bytes | Outbound buffering |
| http2_stream_response_duration_seconds | Latency per stream |
| http2_connection_flow_stalls_total | Connection-level flow control nghẽn, nếu đo được |
| http2_conversion_errors_total | Failures trong bridge/encoding |
| event_loop_lag_seconds | Timer/callback bị trễ |

### 28.1. Log có phân biệt stream và connection IDs

Lý tưởng log gồm connection instance ID, stream ID (khi đã được cấp), request/trace ID, path template, phase, error kind và duration. Không dùng raw URI chứa query/token hay user ID làm metric label; tránh cardinality lớn và rò rỉ thông tin.

### 28.2. Thông tin “stream channel active” chưa đủ

Theo javadoc, child Channel active không đồng nghĩa outbound HTTP/2 stream đã được mở thành công trên wire. Nên theo dõi kết quả ghi HEADERS và stream state, không chỉ count `channelActive()`.

### 28.3. Flow-control stall không phải backend latency

Phân biệt thời gian backend xử lý nhanh nhưng response bytes đang chờ window/writability với thời gian business logic thực sự xử lý. Cần metric cho server handler duration, bytes pending và per-stream write completion.

## 29. Các anti-pattern thường gặp

**Lỗi 1 — Đặt HttpServerCodec trên HTTP/2 stream channel.** Nó decode HTTP/1.x byte stream, không decode Http2StreamFrame.

**Lỗi 2 — Chỉ dùng Http2FrameCodec rồi đợi FullHttpRequest xuất hiện.** Frame codec không chuyển HttpObject.

**Lỗi 3 — Lắp một HttpObjectAggregator chung cho mọi streams.** Có thể làm sai stream isolation.

**Lỗi 4 — Đảo `isServer`.** Bridge phân loại incoming headers thành sai message type.

**Lỗi 5 — Dùng HTTP/1.1 FIFO global cho HTTP/2 responses.** HTTP/2 stream IDs cho phép concurrent independent streams.

**Lỗi 6 — Gửi FullHttpRequest vào parent frame codec không có bridge.** Parent mong HTTP/2 frame model.

**Lỗi 7 — Coi HttpVersion.HTTP_1_1 trong object là wire protocol.** Đây chỉ là compatibility representation.

**Lỗi 8 — Phát `Transfer-Encoding: chunked` trên HTTP/2 wire.** HTTP/2 dùng DATA + END_STREAM, không HTTP/1.1 chunked coding.

**Lỗi 9 — Chuyển `Connection: keep-alive`/`Upgrade` headers trực tiếp sang HTTP/2.** Đây là các hop-by-hop headers bị cấm hoặc semantics khác.

**Lỗi 10 — Nhầm `END_STREAM` với parent Channel close.** Stream và connection có lifecycle riêng.

**Lỗi 11 — Coi RST_STREAM là HTTP 500.** Reset là protocol signal, không phải final response.

**Lỗi 12 — Tưởng một child stream có TCP socket riêng.** Mọi streams chia sẻ parent connection.

**Lỗi 13 — Dùng aggregator cho mọi upload/download vô giới hạn.** OOM khi nhiều concurrent streams.

**Lỗi 14 — Bỏ qua ByteBuf auto-release.** Dẫn tới use-after-release hoặc double release khi offload.

**Lỗi 15 — Coi isWritable true là remote ACK.** Local writability không xác nhận xử lý nghiệp vụ.

**Lỗi 16 — Tự gửi WINDOW_UPDATE theo cảm tính.** Có thể sai flow-control accounting.

**Lỗi 17 — Đóng parent khi một stream timeout.** Phá hủy tất cả request khác còn khỏe.

**Lỗi 18 — Block EventLoop bằng Future.get()/sync()/sleep.** Làm nghẽn nhiều streams.

**Lỗi 19 — Gắn bridge bên cạnh legacy adapter mà không rõ ownership.** Có thể double decode và duplicate release.

**Lỗi 20 — Tưởng bridge tự hỗ trợ gRPC, extended CONNECT và WebSocket.** Những giao thức này cần semantics và handlers chuyên biệt.

**Lỗi 21 — Không test trailers/1xx/empty body.** Dễ mất end-of-message và leak stream state.

**Lỗi 22 — Test chỉ EmbeddedChannel rồi khẳng định HTTP/2/TLS production chạy đúng.** Cần socket/ALPN/multiplex integration.

## 30. Checklist chọn và lắp codec cho HTTP/2

1. Connection đã thương lượng h2 qua ALPN hoặc h2c đúng cách chưa?
2. Parent pipeline có `Http2FrameCodec` đúng server/client mode chưa?
3. `Http2MultiplexHandler` có được đặt sau frame codec không?
4. Child stream có bridge `Http2StreamFrameToHttpObjectCodec` nếu business handler dùng HttpObject không?
5. `isServer` được đặt đúng true/false chưa?
6. Có tránh HttpServerCodec/HttpClientCodec của HTTP/1.x trong stream pipeline không?
7. Aggregator có nằm sau bridge và trong **mỗi** child stream không?
8. `maxContentLength` và tổng stream/concurrent memory quotas đủ chặt chưa?
9. Nếu body lớn, đã chọn streaming thay cho FullHttpRequest/FullHttpResponse chưa?
10. HEADERS/DATA/END_STREAM/trailers có được chuyển đúng không?
11. Có kiểm tra 1xx informational và các status/method bodyless không?
12. Header mapping có loại bỏ connection-specific fields và tôn trọng :authority/:scheme không?
13. TLS SNI/certificate validation và ALPN fallback được kiểm tra chưa?
14. RST_STREAM, GOAWAY, SETTINGS/events có handler theo đúng layer chưa?
15. Khi stream reset, promise/timer/retained buffers có cleanup không?
16. Khi parent đóng, outstanding streams được fail và cleanup đúng không?
17. Flow-control windows, child writability, parent outbound quotas có được theo dõi không?
18. Có tránh blocking EventLoop và worker queue không giới hạn không?
19. Có xem xét extended CONNECT/custom frames/gRPC nếu service yêu cầu không?
20. Có test EmbeddedChannel conversion và socket integration multiplex thực không?
21. Có phân biệt HTTP/1.1 model objects với HTTP/2 wire format trong logs/metric không?
22. Có kiểm tra Netty artifact/version/API và deprecated components không?

## 31. Câu hỏi tự kiểm tra

1. Vì sao Http2FrameCodec không tự sinh FullHttpRequest?
2. Http2MultiplexHandler tạo ra cấu trúc nào cho từng HTTP/2 stream?
3. Vì sao không đặt HttpServerCodec vào child stream pipeline?
4. Http2StreamFrameToHttpObjectCodec chuyển hai chiều giữa các kiểu object nào?
5. `isServer=true` khác `false` như thế nào?
6. HEADERS END_STREAM=true tạo loại HttpObject nào?
7. HEADERS END_STREAM=false và DATA END_STREAM=true tạo chuỗi HttpObject nào?
8. LastHttpContent.trailingHeaders() nhận dữ liệu từ frame nào?
9. Khi nào nên đặt HttpObjectAggregator sau bridge?
10. Vì sao aggregation nhiều streams có thể gây OOM?
11. HttpVersion.HTTP_1_1 trong FullHttpResponse có nghĩa socket đang chạy HTTP/1.1 không?
12. Transfer-Encoding: chunked trong HttpObject model khác HTTP/2 wire semantics như thế nào?
13. HttpConversionUtil dùng làm gì; vì sao không thay thế frame codec?
14. HTTP/1.1 Host mapping với HTTP/2 :authority cần chú ý điểm gì?
15. Vì sao HTTP/2 hop-by-hop headers không được mang trực tiếp?
16. FullHttpRequest được auto-release sau channelRead0; muốn offload thì làm sao?
17. Child Channel active có đồng nghĩa stream đã mở trên wire không?
18. HTTP/2 stream reset có phải HTTP 500 không?
19. GOAWAY nên ảnh hưởng tạo stream mới và retry thế nào?
20. Flow control có ở stream và connection; vì sao child isWritable chưa đủ?
21. Khi nào chọn frame-native handler thay vì HttpObject bridge?
22. Extended CONNECT/ WebSocket over h2 có thể xem như GET bình thường không?
23. Vì sao dùng EmbeddedChannel với bridge chưa đủ test ALPN/HPACK?
24. Một business handler dùng FullHttpRequest trên h2 có còn HTTP/1.1 response FIFO global không?
25. Kể các điểm cần giới hạn khi nhận uploads qua hàng trăm HTTP/2 streams.

## 32. Bài tập thực hành

**Bài A — HEADERS-only:** dùng EmbeddedChannel với `Http2StreamFrameToHttpObjectCodec(true)`. Gửi HEADERS có END_STREAM=true, kiểm tra FullHttpRequest GET /health, body rỗng và reference count được dọn đúng.

**Bài B — Streaming:** gửi HEADERS false, DATA false, DATA true. Kiểm tra chuỗi HttpRequest, HttpContent, LastHttpContent khi không có aggregator; sau đó thêm aggregator và so sánh FullHttpRequest.

**Bài C — Trailers:** gửi HEADERS initial, DATA và trailing HEADERS END_STREAM. Kiểm tra trailer được giữ, không bị hiểu là request mới.

**Bài D — Outbound conversion:** ghi FullHttpResponse 200 OK body 2 B vào codec server. Kiểm tra HEADERS :status=200, DATA "OK", END_STREAM; release DATA frame sau test.

**Bài E — Multi-stream:** dựng server/client loopback HTTP/2, mở hai Http2StreamChannels bằng bootstrap. Hoàn tất /fast trước /slow, kiểm tra responses không bị trộn và đúng child promise.

**Bài F — Lifecycle:** reset một child stream khi stream khác hoạt động; xác minh child promise thất bại nhưng parent/stream còn lại tiếp tục theo policy. Tiếp tục kiểm tra GOAWAY và connection close.

**Bài G — Flow control:** streaming response lớn trên một stream và response nhỏ trên stream khác. Thử client đọc chậm, đo writability, outbound queue, event-loop lag và áp đặt quotas.

**Bài H — ALPN/fallback:** cấu hình TLS ALPN h2/http/1.1. Kiểm tra h2 có frame codec + multiplex + object bridge, còn http/1.1 đi qua HttpServerCodec; không bao giờ trộn.

**Bài I — Migration:** lấy một handler FullHttpRequest cũ, thêm bridge và aggregator trên HTTP/2 child stream. Ghi rõ giới hạn body, auth, ownership, timeout, header conversion và loại request cần frame-native.

## 33. Tài liệu tham khảo

Các API trong ví dụ dựa trên **Netty 4.1**, không suy ra chữ ký giống hệt ở Netty 5 hoặc mọi bản phát hành. Đối chiếu dependency/version thực tế của dự án khi triển khai.

- [Netty 4.1 — Http2StreamFrameToHttpObjectCodec](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html): bridge giữa HTTP/2 stream frames và HttpObject.
- [Netty 4.1 — Http2MultiplexHandler](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html): child stream channels, lifecycle và writability.
- [Netty 4.1 — Http2FrameCodecBuilder](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html): cấu hình frame codec server/client.
- [Netty 4.1 — Http2StreamChannelBootstrap](https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html): tạo outbound child stream.
- [Netty 4.1 — HttpConversionUtil](https://netty.io/4.1/api/io/netty/handler/codec/http2/HttpConversionUtil.html): utility chuyển HTTP/2 headers sang HTTP objects và ngược lại.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): wire protocol, pseudo-headers, frames và stream state.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441): extended CONNECT và WebSocket over HTTP/2.

## 34. Ghi nhớ

**Muốn dùng Netty HttpObject handler trên HTTP/2, phải chuyển đổi tại đúng biên của từng stream.** Với kiến trúc multiplex phổ biến, parent Channel dùng `Http2FrameCodecBuilder.forServer()/forClient()` và `Http2MultiplexHandler`; child stream Channel lắp `Http2StreamFrameToHttpObjectCodec(isServer)`, sau đó có thể thêm `HttpObjectAggregator` cho messages nhỏ và handler nghiệp vụ. HEADERS/DATA/END_STREAM/trailers được chuyển thành HttpRequest/HttpResponse/HttpContent/LastHttpContent và ngược lại, nhưng object `HttpVersion.HTTP_1_1` không thay HTTP/2 wire protocol thành HTTP/1.1. Không trộn `HttpServerCodec` vào child stream, không dùng FIFO HTTP/1.1 cho multiplexed responses, không bỏ qua header validation, reference counting, stream reset/GOAWAY và connection/stream flow control. Khi dữ liệu lớn hoặc dùng HTTP/2 extensions chuyên biệt, cân nhắc frame-native handler; luôn kiểm thử conversion bằng EmbeddedChannel và kiểm thử thật parent/child stream qua HTTP/2/TLS.
