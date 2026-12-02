# Ghép nhiều stream trên một kết nối

> **Chương:** HTTP/2 và mở rộng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, nắm `EventLoop`, `Channel`, pipeline handler và codec trên TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.  
> **Mục tiêu:** Hiểu cách HTTP/2 **multiplex** nhiều logical streams trên **một kết nối TCP**, vì sao response có thể hoàn thành khác thứ tự request, cách các stream chia sẻ tài nguyên, và cách tổ chức Netty `Http2FrameCodec` + `Http2MultiplexHandler` để xử lý từng stream độc lập mà không nhầm lẫn với kết nối vật lý.

## 1. Vì sao HTTP/2 cần multiplexing?

Một HTTP client thường gửi nhiều yêu cầu cho cùng origin: HTML, CSS, ảnh, API hoặc nhiều tác vụ backend song song. Với HTTP/1.1, response trên cùng một kết nối phải được phát theo thứ tự request; nếu request đầu chậm, các response phía sau có thể phải chờ. Các client truyền thống vì vậy có xu hướng mở nhiều TCP connections để tăng concurrency.

HTTP/2 thay đổi cách đóng gói HTTP messages:

- Nhiều request/response **đồng thời** có thể tồn tại trên cùng một kết nối.
- Mỗi cặp trao đổi thuộc một **stream** có `stream ID`.
- Các phần của những stream khác nhau được mã hóa thành **frames** và có thể xen kẽ trên TCP byte stream.
- Receiver dùng stream ID để phân loại frame vào đúng stream, không suy từ vị trí response trong queue.
- Stream có lifecycle và flow-control window riêng nhưng cùng chia sẻ TCP connection, congestion control và một số tài nguyên HTTP/2 cấp kết nối.

Ví dụ hai yêu cầu:

~~~text
HTTP/1.1 trên cùng connection:
  Request A ───── xử lý lâu ──────> Response A
  Request B ─── xử lý nhanh ────┐
                               └─> Response B phải giữ thứ tự sau A

HTTP/2 trên cùng connection:
  Stream 1: Request A ───── xử lý lâu ─────────> Response A
  Stream 3: Request B ─ xử lý nhanh ─> Response B
                 │                           │
                 └──── cùng một TCP Channel ─┘
~~~

HTTP/2 không có nghĩa có nhiều TCP sockets; thường **một kết nối** mang nhiều stream. Mỗi stream có thể kết thúc độc lập với các stream còn lại.

### 1.1. Multiplexing giải quyết điều gì?

| Vấn đề | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Nhiều request đồng thời trên một TCP connection | Pipelining có giới hạn, response phải đúng thứ tự | Nhiều streams có ID, response được interleave |
| Request nhanh đứng sau request chậm | Có head-of-line blocking ở mức response order | Có thể gửi response nhanh trước |
| Mỗi response phải mang request ID do ứng dụng tự tạo? | HTTP/1.1 thường ghép theo thứ tự request | HTTP/2 frame mang stream ID ở tầng protocol |
| Dùng nhiều TCP connections cho cùng origin | Phổ biến để tăng concurrency | Một connection có thể phục vụ nhiều streams |
| Header compression | Không có chung một cơ chế nén header chuẩn | HPACK theo ngữ cảnh kết nối |
| Flow control theo stream | TCP flow control chủ yếu ở cấp connection | Có HTTP/2 window ở cấp stream và connection |

HTTP/2 **không** biến nghiệp vụ thành tự động parallel. Nếu business handler block EventLoop, những stream khác trên cùng EventLoop vẫn có thể bị chậm.

### 1.2. HTTP/2 không xóa TCP head-of-line blocking

Tất cả HTTP/2 frames vẫn truyền trong **một TCP byte stream có thứ tự**. Nếu một TCP segment bị mất, TCP phải khôi phục dữ liệu trước khi tiếp tục giao các bytes theo thứ tự, có thể khiến frames của **nhiều HTTP/2 streams** chậm cùng lúc.

Cần phân biệt:

- **Application/HTTP-level HOL:** HTTP/1.1 response order có thể khiến request nhanh chờ request chậm; HTTP/2 multiplex giảm ràng buộc này.
- **Transport/TCP-level HOL:** mất segment trên connection có thể làm chậm **mọi** HTTP/2 streams cùng connection; multiplexing không giải quyết.

HTTP/3 dùng QUIC với cơ chế stream và delivery khác, nhưng không phải cứ bật HTTP/2 là có được đặc tính vận chuyển của QUIC.

## 2. Ba lớp cần phân biệt: connection, stream, frame

~~~mermaid
flowchart TD
    A["Một TCP/TLS Channel"] --> B["HTTP/2 Connection"]
    B --> C["Stream 1: GET /slow"]
    B --> D["Stream 3: GET /fast"]
    B --> E["Stream 5: POST /api"]
    C --> F["HEADERS và DATA frames có streamId=1"]
    D --> G["HEADERS và DATA frames có streamId=3"]
    E --> H["HEADERS và DATA frames có streamId=5"]
    B --> I["SETTINGS / PING / GOAWAY: connection control"]
~~~

### 2.1. Connection

HTTP/2 connection là một phiên giao thức hoạt động trên một TCP connection, có thể nằm sau TLS. Nó có:

- Một parent `Channel` trong Netty;
- HTTP/2 connection preface và SETTINGS exchange;
- Stream ID space và bảng các streams đang hoạt động;
- Flow-control window cấp connection;
- HPACK encoder/decoder context;
- Các control frames như SETTINGS, PING, GOAWAY.

Một connection đóng sẽ ảnh hưởng đến **mọi** streams đang chạy trên nó.

### 2.2. Stream

Stream là một chuỗi trao đổi request/response logical trong cùng connection, có ID duy nhất trong lifetime của connection. Mỗi stream có thể có:

- Request HEADERS và DATA của riêng nó;
- Response HEADERS và DATA của riêng nó;
- State `OPEN`, `HALF_CLOSED` hoặc `CLOSED`;
- Flow-control window riêng;
- Business task, timeout và cancellation riêng;
- Dữ liệu/handler state riêng trong Netty child stream Channel.

Một stream kết thúc **không** đòi hỏi parent TCP Channel phải đóng.

### 2.3. Frame

Frame là đơn vị đóng gói ở HTTP/2 wire protocol. Frame header cơ bản dài 9 bytes, chứa độ dài payload, loại frame, flags và stream ID (31 bits hữu hiệu, bit cao dành riêng).

~~~text
+-----------------------------------------------+
| Length (24 bits)        | Type (8 bits)        |
+-----------------------------------------------+
| Flags (8 bits) | R | Stream Identifier (31b) |
+-----------------------------------------------+
| Frame payload ...                             |
+-----------------------------------------------+
~~~

Các loại frame hay gặp:

| Frame | Vai trò | Stream ID |
|---|---|---|
| HEADERS | Chứa header block (có thể tiếp tục bằng CONTINUATION) | Một stream cụ thể |
| CONTINUATION | Tiếp tục header block của HEADERS/PUSH_PROMISE | Cùng stream của header block |
| DATA | Chứa body bytes | Một stream cụ thể |
| RST_STREAM | Kết thúc/reset stream bị lỗi/hủy | Một stream cụ thể |
| WINDOW_UPDATE | Tăng flow-control credit | Stream cụ thể hoặc 0 cho connection |
| SETTINGS | Thương lượng tham số connection | 0 |
| PING | Kiểm tra liveness/RTT connection | 0 |
| GOAWAY | Thông báo ngừng nhận streams mới và drain | 0 |

**Chú ý:** Không phải mọi frame đều có stream ID khác 0. `0` dành cho các connection-level frames theo quy tắc tương ứng, **không** phải request stream hợp lệ.

## 3. Frames xen kẽ, nhưng không trộn nội dung giữa streams

Giả sử hai client requests đến server gần đồng thời:

~~~text
Stream 1:
  HEADERS(1, GET /slow, END_STREAM)
  ...
  HEADERS(1, 200)
  DATA(1, "slow-result", END_STREAM)

Stream 3:
  HEADERS(3, GET /fast, END_STREAM)
  ...
  HEADERS(3, 200)
  DATA(3, "fast-result", END_STREAM)
~~~

Wire order hoàn toàn có thể là:

~~~text
HEADERS [stream=1, request, END_STREAM]
HEADERS [stream=3, request, END_STREAM]
HEADERS [stream=3, response]
DATA    [stream=3, "fast-result", END_STREAM]
HEADERS [stream=1, response]
DATA    [stream=1, "slow-result", END_STREAM]
~~~

Receiver phân loại theo stream IDs; body của stream 3 **không bao giờ** được nối vào body của stream 1 chỉ vì frames đi trên cùng TCP socket.

### 3.1. Không dùng FIFO của request làm response correlation

Trong HTTP/1.1 client pipeline, response thường được ghép với request theo thứ tự. Với HTTP/2, response cho stream 3 có thể hoàn thành trước stream 1. Correlator của HTTP/2 stack dùng `stream ID` và lifecycle stream để định tuyến.

Ở phía API ứng dụng, client vẫn có thể sử dụng future/callback riêng cho mỗi request; `Http2StreamChannel` cho phép gắn handler riêng với stream, thay vì tự làm một queue phản hồi FIFO chung.

### 3.2. Phân biệt END_HEADERS và END_STREAM

Hai flags có ý nghĩa khác nhau:

- **END_HEADERS:** header block đã hoàn chỉnh; có thể đã trải qua HEADERS và một hoặc nhiều CONTINUATION frames.
- **END_STREAM:** sender đã kết thúc **phía gửi** của stream; có thể nằm trên HEADERS hoặc DATA frame.

Một HEADERS frame có END_HEADERS không có nghĩa toàn bộ HTTP request/response đã kết thúc. Request có body có thể tiếp tục bằng DATA rồi mới đánh END_STREAM.

**Giới hạn interleaving:** Một header block chưa hoàn tất bằng CONTINUATION không được xen tùy ý các frames khác giữa chừng. HTTP/2 multiplexing cho phép xen kẽ ở ranh giới frame hợp lệ, không cho phép bẻ gãy một chuỗi CONTINUATION theo ý muốn.

### 3.3. DATA không nhất thiết chứa toàn bộ body

~~~text
HEADERS(stream=5, POST /upload, endStream=false)
DATA(stream=5, bytes #1, endStream=false)
DATA(stream=3, response bytes #1, endStream=false)
DATA(stream=5, bytes #2, endStream=true)
DATA(stream=3, response bytes #2, endStream=true)
~~~

Một business handler cần xử lý DATA fragments cho **stream của nó** và chỉ coi request hoàn chỉnh khi nhận END_STREAM theo protocol. Không ghép body của các streams bằng một `ByteBuf` cumulation toàn connection.

## 4. Stream ID và vòng đời stream

Trong HTTP/2, stream IDs được cấp **tăng dần và không tái sử dụng** trong cùng connection:

- Stream ID là số nguyên dương 31-bit;
- ID lẻ thường thuộc streams client khởi tạo (request streams);
- ID chẵn dành cho streams do server khởi tạo theo các cơ chế giao thức như server push; tính năng push không được mặc định giả định còn được client hỗ trợ;
- Stream ID `0` không đại diện request stream;
- Khi hết không gian ID phù hợp, phải tạo connection mới thay vì reuse ID cũ.

Netty quản lý stream IDs ở protocol stack; application thường không tự chọn chúng bằng cách tạo các số ngẫu nhiên.

### 4.1. State machine đơn giản hóa

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> OPEN: HEADERS không END_STREAM
    IDLE --> HALF_CLOSED_LOCAL: Local HEADERS + END_STREAM
    IDLE --> HALF_CLOSED_REMOTE: Remote HEADERS + END_STREAM
    OPEN --> HALF_CLOSED_LOCAL: Local END_STREAM
    OPEN --> HALF_CLOSED_REMOTE: Remote END_STREAM
    HALF_CLOSED_LOCAL --> CLOSED: Remote END_STREAM
    HALF_CLOSED_REMOTE --> CLOSED: Local END_STREAM
    OPEN --> CLOSED: RST_STREAM
    HALF_CLOSED_LOCAL --> CLOSED: RST_STREAM
    HALF_CLOSED_REMOTE --> CLOSED: RST_STREAM
    CLOSED --> [*]
~~~

Đây là phiên bản học tập của state machine; HTTP/2 còn có reserved states, extension cases và quy tắc chính xác về các frames hợp lệ trong từng state.

### 4.2. Half-closed không phải TCP half-close

Khi stream nhận `END_STREAM` từ client, phía **client gửi request** đã xong, nhưng server vẫn có thể gửi response. Đó là half-closed theo **HTTP/2 stream**, không phải đóng write half của TCP socket.

Ví dụ request GET không có body:

~~~text
Client -> HEADERS(stream=1, GET /ping, END_STREAM)
Stream #1: phía client đã hoàn tất gửi request.
Server -> HEADERS(stream=1, :status=200)
Server -> DATA(stream=1, "pong", END_STREAM)
Stream #1: CLOSED
Parent TCP Channel: vẫn OPEN, stream #3 và #5 có thể tiếp tục.
~~~

### 4.3. RST_STREAM và GOAWAY khác nhau

| Tín hiệu | Phạm vi | Ý nghĩa |
|---|---|---|
| `RST_STREAM` | Một stream | Reset/cancel stream cụ thể; stream khác có thể tiếp tục |
| `GOAWAY` | Cả HTTP/2 connection | Ngừng nhận streams mới theo last-stream-ID/drain semantics |
| TCP Channel close | Toàn connection | Mọi streams còn lại mất transport |

Một lỗi business ở stream #7 không nhất thiết phải đóng cả HTTP/2 connection. Nếu có thể cô lập lỗi, trả response status phù hợp hoặc reset riêng stream. Ngược lại, protocol framing/connection state không thể phục hồi có thể cần GOAWAY/close.

## 5. HTTP messages nằm trong HEADERS và DATA

HTTP/2 vẫn truyền **HTTP semantics**: method, path, status, headers và body. Khác biệt chủ yếu là wire framing nhị phân và compression.

### 5.1. Pseudo-headers

Request HTTP/2 dùng pseudo-headers như:

~~~text
:method    = GET
:scheme    = https
:authority = example.com
:path      = /products
accept     = application/json
~~~

Response:

~~~text
:status       = 200
content-type  = application/json
content-length = 12
~~~

Pseudo-headers phải tuân thủ vị trí, độ hợp lệ và cú pháp của HTTP/2. Tên header field ở HTTP/2 dùng chữ thường; không tự gửi start line `GET /... HTTP/1.1` như HTTP/1.1 wire protocol.

### 5.2. Không gửi HTTP/1.1 connection-specific headers tùy ý

HTTP/2 **cấm** các connection-specific header fields mang ý nghĩa HTTP/1.1 như:

- `Connection`;
- `Keep-Alive`;
- `Proxy-Connection`;
- `Transfer-Encoding`;
- `Upgrade` (trong ordinary HTTP/2 messages).

Ngoại lệ của `TE` là giá trị `trailers` trong ngữ cảnh được phép. Các trường tiêu chuẩn khác phải tuân thủ quy tắc HTTP/2.

Không copy nguyên tập headers HTTP/1.1 vào HTTP/2 client hay reverse proxy. Header `Connection: keep-alive` không phải cách bật multiplexing.

### 5.3. Content-Length không kết thúc stream

HTTP/2 có thể có `content-length` nhưng **message boundary nằm ở END_STREAM**, không phải ở việc thấy N bytes rồi tự đóng stream ngay. Nếu có `content-length`, tổng số DATA payload bytes thuộc body phải nhất quán với giá trị khai báo theo HTTP semantics.

HTTP/2 không dùng `Transfer-Encoding: chunked` để đánh dấu body; DATA frames và END_STREAM làm việc này.

### 5.4. HPACK là trạng thái của connection

HTTP/2 dùng HPACK để nén header blocks, có thể tái sử dụng bảng động trong **một connection**. Nhờ đó nhiều HTTP requests trên cùng connection có thể tránh lặp lại toàn bộ header names/values.

- Compression context được quản lý theo connection, không phải một independent encoder dictionary cho từng stream;
- Header block vẫn thuộc một stream cụ thể;
- Header validation, header-list limits và dynamic table size ảnh hưởng CPU/memory;
- Dữ liệu nhạy cảm cần cân nhắc chính sách never-index/không đưa vào bảng động nếu phù hợp;
- Không gửi raw HPACK bytes vào application business handler.

`Http2FrameCodec` và các HTTP/2 codecs của Netty xử lý chi tiết framing/HPACK; business layer nên nhận headers đã decode, không viết parser HPACK từ đầu.

## 6. Ngân sách flow control: stream window và connection window

HTTP/2 có flow control cho **DATA frames** nhằm ngăn sender tiếp tục phát quá nhiều body bytes khi receiver chưa có khả năng xử lý. Hai cấp window cùng tồn tại:

~~~text
HTTP/2 parent TCP connection
  ├─ Connection receive window: ví dụ 65,535 bytes ban đầu
  ├─ Stream 1 receive window: ví dụ 65,535 bytes ban đầu
  └─ Stream 3 receive window: ví dụ 65,535 bytes ban đầu

Khi gửi DATA(stream=1, 16 KiB):
  trừ credit ở stream 1
  trừ credit ở connection
  không trừ credit của stream 3
~~~

Người gửi cần có **đủ credit ở cả stream và connection**. Nếu một stream còn window nhưng connection window hết, nó cũng không thể tiếp tục phát DATA. Khi receiver tiêu thụ dữ liệu và tăng credit bằng WINDOW_UPDATE theo policy, sender mới tiếp tục.

### 6.1. Khác biệt SETTINGS_INITIAL_WINDOW_SIZE

Giá trị ban đầu phổ biến của flow-control window theo HTTP/2 là **65.535 bytes**. `SETTINGS_INITIAL_WINDOW_SIZE` thay đổi initial window áp dụng cho **streams**, không phải một lệnh đơn giản để tăng mọi connection-level credit. Connection window có điều chỉnh riêng bằng WINDOW_UPDATE.

`SETTINGS_MAX_CONCURRENT_STREAMS` lại là **quota số stream đồng thời**, không phải số bytes hoặc số TCP connections.

### 6.2. DATA chịu flow control, HEADERS không chịu cùng cơ chế

Flow control trong HTTP/2 áp dụng cho DATA payload, không phải toàn bộ header bytes theo cùng cửa sổ đó. Vì vậy chỉ đặt DATA window không ngăn được tấn công header quá lớn hoặc quá nhiều streams.

Cần bổ sung:

- Max concurrent streams;
- Max header-list size và giới hạn header decoder;
- Request-body limits;
- CPU budget cho HPACK/header processing;
- Request deadlines và rate limits;
- Bounded business executor queue.

### 6.3. Netty có thể xếp outbound DATA chờ window

Khi flow-control window nhỏ, Netty HTTP/2 stack có thể chưa phát hết DATA ngay xuống TCP. Đừng tạo vô hạn `Http2DataFrame` hoặc một mảng `ByteBuf` lớn chỉ vì `ctx.writeAndFlush` trả về Future.

Cần quan sát:

- `streamChannel.isWritable()`;
- Parent Channel writability;
- Pending bytes/queued responses theo stream và toàn connection;
- Timeout của stream bị slow consumer;
- Bounded writes và cancellation.

Không gọi `sync()`/`await()` trong EventLoop để đợi window hoặc writable state.

### 6.4. Flow control không tương đương backpressure end-to-end

HTTP/2 stream/connection windows kiểm soát DATA gửi qua protocol; chúng không tự giới hạn:

- Kích thước object deserialize/JSON;
- Database query và worker pool;
- Cache/queue ứng dụng;
- Số requests đã nhận nhưng chưa xử lý;
- Tổng các HTTP/2 connections của server;
- Bytes TLS/native memory còn được giữ.

**Muốn tránh DoS:** kết hợp flow control với admission, max in-flight, max body, timeout và heap/direct memory budget.

## 7. Netty biểu diễn parent Channel và stream Channel như thế nào?

Netty có hai lớp xử lý nên hiểu rõ:

**Parent TCP/TLS Channel** nhận bytes từ socket và chứa HTTP/2 connection codec. Nó xử lý connection preface, SETTINGS, PING, GOAWAY và phân phối frames.

**HTTP/2 child stream Channels** do `Http2MultiplexHandler` tạo để đại diện các streams. Mỗi child stream Channel có thể có pipeline và handler state riêng, nhưng **không phải một TCP socket mới**.

~~~text
NioSocketChannel (parent, one TCP connection)
    ├── [SslHandler nếu HTTPS + ALPN h2]
    ├── Http2FrameCodec
    └── Http2MultiplexHandler
          ├── Http2StreamChannel #1
          │      └── GetOnlyStreamHandler
          ├── Http2StreamChannel #3
          │      └── GetOnlyStreamHandler
          └── Http2StreamChannel #5
                 └── GetOnlyStreamHandler
~~~

Khi một child stream đóng/reset, parent connection vẫn có thể hoạt động cho các streams khác. Ngược lại, parent Channel inactive sẽ kéo theo ảnh hưởng đến toàn bộ child streams.

### 7.1. Hai cách dùng API phổ biến

Netty cho phép làm việc với:

1. **Frame-level HTTP/2 handlers:** nhận `Http2HeadersFrame`, `Http2DataFrame` và `Http2ResetFrame`, hiểu flags và lifecycle trực tiếp.
2. **Stream-to-HTTP-object adapter:** thêm `Http2StreamFrameToHttpObjectCodec` và, nếu cần, `HttpObjectAggregator` trên child stream Channel để làm việc với `HttpRequest`/`HttpContent`/`FullHttpRequest`.

Không trộn các mô hình mà không biết handler nào biến đổi kiểu message. `SimpleChannelInboundHandler<FullHttpRequest>` sẽ không tự đọc được `Http2HeadersFrame` nếu thiếu adapter tương ứng.

### 7.2. Parent không phải nơi đặt business state cho mọi stream

Nếu chỉ có một `SimpleChannelInboundHandler<Http2Frame>` ở parent rồi dùng một biến mutable `currentRequest`, các request streams xen kẽ sẽ làm hỏng state. Đặt state theo stream hoặc dùng map keyed bởi stream ID với lifecycle và quota rõ ràng.

`Http2MultiplexHandler` giúp tách pipeline theo stream, giảm việc tự quản lý một map lớn ở ứng dụng, nhưng không miễn trách nhiệm quota toàn connection.

## 8. Cấu hình server Netty với HTTP/2 multiplexing

Ví dụ dùng Netty 4.1.x và Java 11+, chạy **h2c prior knowledge trên loopback** để tập trung vào multiplexing. Đây không phải server HTTP/1.1 thông thường: client phải gửi HTTP/2 connection preface và frames hợp lệ, không được gửi raw HTTP/1.1 GET.

Trong production HTTPS, phải thêm `SslHandler` và ALPN, chỉ cài HTTP/2 pipeline khi đã đàm phán `h2`.

~~~java
// H2MultiplexServer.java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2Settings;

public final class H2MultiplexServer {
    private static final int PORT = 8082;

    public static void main(String[] args)
            throws InterruptedException {

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        Channel listener = null;

        try {
            Http2Settings initialSettings = new Http2Settings()
                .maxConcurrentStreams(100L)
                .maxHeaderListSize(16 * 1024L)
                .initialWindowSize(65_535);

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel parent) {

                        parent.pipeline()
                            .addLast("h2FrameCodec",
                                Http2FrameCodecBuilder.forServer()
                                    .initialSettings(initialSettings)
                                    .build())
                            .addLast("h2Multiplexer",
                                new Http2MultiplexHandler(
                                    new ChannelInitializer<Channel>() {
                                        @Override
                                        protected void initChannel(
                                                Channel streamChannel) {
                                            // Một handler instance riêng
                                            // cho từng HTTP/2 stream.
                                            streamChannel.pipeline().addLast(
                                                "business",
                                                new GetOnlyStreamHandler());
                                        }
                                    }
                                ));
                    }
                });

            listener = bootstrap.bind("127.0.0.1", PORT)
                .sync().channel();

            System.out.println(
                "h2c prior-knowledge server: "
                    + listener.localAddress());

            // Main được chờ; EventLoop callbacks không sync/await.
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 8.1. Vai trò từng handler

- `Http2FrameCodecBuilder.forServer().build()`: connection-level HTTP/2 frame processing, SETTINGS và stream state theo Netty stack.
- `Http2MultiplexHandler`: đưa frames của mỗi stream tới stream Channel tương ứng.
- `GetOnlyStreamHandler`: xử lý request/response cho **một** stream theo protocol mà ứng dụng chọn.
- `NioEventLoopGroup`: thực thi I/O bất đồng bộ cho nhiều TCP connections, không phải một thread cho mỗi stream.
- `initialSettings.maxConcurrentStreams(100)`: quảng bá cấu hình nhận concurrent streams của server; application vẫn cần giới hạn quota và xử lý tải thực tế.

### 8.2. Đây không phải HTTP/1.1 keep-alive handler

Không thêm `HttpServerCodec` vào cùng pipeline sau `Http2FrameCodec` và kỳ vọng tự chuyển đổi byte stream HTTP/1.1. HTTP/2 là wire protocol khác. Muốn phục vụ cả HTTP/1.1 và HTTP/2, phải có bước negotiate/upgrade rõ ràng và cài **pipeline phù hợp** cho kết quả đó.

### 8.3. Một stream Channel không tương đương một socket mới

Khi server nhận HEADERS trên stream #1 và #3, Netty tạo/dispatch child stream Channels. Không có thêm TCP accept hay TLS handshake cho từng stream, nhưng mỗi stream vẫn có object/handler state và quota nhất định.

### 8.4. ServerBootstrap ví dụ chưa triển khai graceful GOAWAY

Mã trên chỉ minh họa bind/pipeline và shutdown cơ bản. Production nên quản lý parent connections, phát GOAWAY khi draining, chờ in-flight streams trong deadline rồi đóng parent Channels và EventLoopGroups. Không coi đóng listening Channel là đã dọn hết mọi kết nối đã accept.

## 9. Xử lý một stream HTTP/2: request và response

Handler dưới đây cố ý đơn giản: chỉ chấp nhận GET mà **request HEADERS đã mang END_STREAM** (không có body hoặc trailers). GET có body là một khả năng trong HTTP nói chung, nhưng **không được hỗ trợ bởi API mẫu**; vì vậy handler reset stream đó theo chính sách ứng dụng, không kết luận mọi GET có body đều vi phạm chuẩn.

Các paths:

- `/ping` → `200`, body `pong`;
- `/hello` → `200`, body `Xin chào HTTP/2`;
- `/empty` → `204`, response HEADERS với END_STREAM, không có DATA;
- path khác → `404`.

~~~java
// GetOnlyStreamHandler.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.nio.charset.StandardCharsets;

public final class GetOnlyStreamHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    // State riêng của một HTTP/2 stream Channel.
    private boolean seenHeaders;
    private boolean terminal;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (frame instanceof Http2HeadersFrame) {
            onHeaders(ctx, (Http2HeadersFrame) frame);
        } else if (frame instanceof Http2DataFrame) {
            // Demo chỉ chấp nhận GET request không có body.
            reset(ctx);
        } else if (frame instanceof Http2ResetFrame) {
            // Peer hủy stream; dọn async work/lease nếu có.
            terminal = true;
        }
    }

    private void onHeaders(
            ChannelHandlerContext ctx, Http2HeadersFrame frame) {

        if (terminal || seenHeaders) {
            reset(ctx);
            return;
        }
        seenHeaders = true;

        Http2Headers headers = frame.headers();
        CharSequence method = headers.method();
        CharSequence path = headers.path();

        if (method == null || path == null) {
            reset(ctx);
            return;
        }

        if (!"GET".contentEquals(method) || !frame.isEndStream()) {
            // API mẫu không hỗ trợ request body/trailers.
            reset(ctx);
            return;
        }

        String endpoint = path.toString();

        terminal = true; // Đã nhận đủ một request của stream.
        switch (endpoint) {
            case "/ping":
                respond(ctx, "200", "pong");
                break;
            case "/hello":
                respond(ctx, "200", "Xin chào HTTP/2");
                break;
            case "/empty":
                Http2Headers empty = new DefaultHttp2Headers()
                    .status("204");
                ctx.writeAndFlush(
                    new DefaultHttp2HeadersFrame(empty, true))
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                break;
            default:
                respond(ctx, "404", "not-found");
                break;
        }
    }

    private void respond(
            ChannelHandlerContext ctx, String status, String text) {

        ByteBuf body =
            Unpooled.copiedBuffer(text, StandardCharsets.UTF_8);

        Http2Headers responseHeaders = new DefaultHttp2Headers()
            .status(status)
            .add("content-type", "text/plain; charset=utf-8")
            .add("content-length",
                Integer.toString(body.readableBytes()));

        // Response HEADERS chưa END_STREAM vì còn DATA.
        ctx.write(new DefaultHttp2HeadersFrame(
            responseHeaders, false))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // DATA này kết thúc phía server của stream.
        ctx.writeAndFlush(new DefaultHttp2DataFrame(body, true))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Outbound DATA frame đã nhận ownership body.
        // Không release body sau writeAndFlush.
    }

    private void reset(ChannelHandlerContext ctx) {
        if (terminal) {
            return;
        }
        terminal = true;
        ctx.writeAndFlush(
            new DefaultHttp2ResetFrame(Http2Error.CANCEL))
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: metric/log có kiểm soát, dọn task riêng stream.
        ctx.close(); // Đóng child stream, không đóng parent TCP socket.
    }
}
~~~

### 9.1. Đường đi của request GET /ping

~~~text
Parent TCP Channel
  → Http2FrameCodec
      nhận request HEADERS có stream ID=1
  → Http2MultiplexHandler
      dispatch vào child Http2StreamChannel #1
  → GetOnlyStreamHandler
      HEADERS(method=GET,path=/ping,END_STREAM)
      → response HEADERS(:status=200, END_STREAM=false)
      → response DATA("pong", END_STREAM=true)
  → parent HTTP/2 codec ghi frames có stream ID=1 lên TCP
~~~

Một request `/hello` trên stream #3 có handler state riêng, có thể xử lý hoàn tất trước hoặc sau `/ping` mà không buộc response phải FIFO giữa hai streams.

### 9.2. Vì sao không có Connection: close?

HTTP/2 dùng `END_STREAM` để kết thúc hướng gửi của stream và dùng `GOAWAY`/đóng parent Channel cho connection lifecycle. Không dùng `Connection: close` hay `Connection: keep-alive` kiểu HTTP/1.1 trong HTTP/2 headers.

### 9.3. Vì sao response có thể có hai frames?

HEADERS chứa HTTP metadata (ví dụ status, content-type), DATA chứa body. Khi body rỗng, HEADERS có thể mang END_STREAM luôn. Khi body có dữ liệu, DATA cuối cần END_STREAM để receiver biết body hoàn tất.

### 9.4. Kiểm soát ByteBuf ownership

`Http2DataFrame` chứa `ByteBuf` có reference counting. Handler inbound dùng `SimpleChannelInboundHandler<Http2StreamFrame>`, vì vậy message thuộc kiểu được xử lý sẽ được auto-release sau callback.

Outbound `new DefaultHttp2DataFrame(body, true)` nhận buffer đã bàn giao cho write pipeline; đừng tự `body.release()` sau write. Nếu tự viết logic có nhánh lỗi giữa allocate và handoff, cần `try/finally` để cleanup buffer chưa bàn giao.

### 9.5. Demo chỉ reset một stream

Nếu stream gửi DATA dù demo chỉ hỗ trợ HEADERS+END_STREAM, handler reset stream theo policy. Stream khác vẫn có thể tiếp tục nếu parent connection không có protocol-level failure. Đây là ưu điểm quan trọng so với một handler lỗi đóng cả socket cho tất cả requests đang chạy.

## 10. HTTP/2 client: mở nhiều stream trên cùng parent Channel

Phía client cũng dùng một `NioSocketChannel` parent với HTTP/2 codec. Thay vì gửi các request dưới dạng FIFO trên parent Channel, ứng dụng mở `Http2StreamChannel` riêng cho từng request bằng `Http2StreamChannelBootstrap`.

~~~text
Bootstrap.connect() -> parent TCP Channel
    ├─ Http2FrameCodec.forClient()
    ├─ Http2MultiplexHandler
    └─ Http2StreamChannelBootstrap(parent)
           ├─ open() -> stream A -> GET /ping
           ├─ open() -> stream B -> GET /hello
           └─ open() -> stream C -> GET /empty
~~~

Các stream được **multiplex** lên cùng parent connection; `open()` không thực hiện TCP connect, TLS handshake hoặc cấp một file descriptor mới cho từng HTTP request.

### 10.1. Handler nhận response cho một client stream

Response handler sau sử dụng `SimpleChannelInboundHandler<Http2StreamFrame>`. Nó giữ nội dung của **một** stream, có byte cap 8 KiB, chỉ hoàn tất Future khi thấy END_STREAM. Để ví dụ ngắn, nó yêu cầu status 200; các status khác trở thành exceptional result. API production thường trả object có `status`, headers, body và trailers riêng.

~~~java
// H2ClientStreamReplyHandler.java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.io.ByteArrayOutputStream;
import java.nio.channels.ClosedChannelException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;

public final class H2ClientStreamReplyHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private static final int MAX_REPLY_BYTES = 8192;

    private final CompletableFuture<String> result;
    private final ByteArrayOutputStream body =
        new ByteArrayOutputStream();

    private boolean headersReceived;
    private int bytesReceived;

    public H2ClientStreamReplyHandler(
            CompletableFuture<String> result) {
        this.result = result;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (result.isDone()) {
            return;
        }

        if (frame instanceof Http2HeadersFrame) {
            Http2HeadersFrame headers =
                (Http2HeadersFrame) frame;

            if (!headersReceived) {
                headersReceived = true;

                CharSequence status = headers.headers().status();
                if (status == null || !"200".contentEquals(status)) {
                    result.completeExceptionally(
                        new IllegalStateException(
                            "Unexpected HTTP status: " + status));
                    ctx.close(); // Chỉ child stream.
                    return;
                }
            }

            // Có thể là trailers HEADERS mang END_STREAM.
            if (headers.isEndStream()) {
                finish();
            }
            return;
        }

        if (frame instanceof Http2DataFrame) {
            if (!headersReceived) {
                result.completeExceptionally(
                    new IllegalStateException("DATA before headers"));
                ctx.close();
                return;
            }

            Http2DataFrame data = (Http2DataFrame) frame;
            ByteBuf payload = data.content();
            int n = payload.readableBytes();

            if (n > MAX_REPLY_BYTES - bytesReceived) {
                result.completeExceptionally(
                    new IllegalStateException("Response too large"));
                ctx.close();
                return;
            }

            // Copy bytes vào buffer có giới hạn vì input DATA
            // sẽ được SimpleChannelInboundHandler auto-release.
            byte[] chunk = new byte[n];
            payload.getBytes(payload.readerIndex(), chunk);
            body.write(chunk, 0, chunk.length);
            bytesReceived += n;

            if (data.isEndStream()) {
                finish();
            }
            return;
        }

        if (frame instanceof Http2ResetFrame) {
            Http2ResetFrame reset = (Http2ResetFrame) frame;
            result.completeExceptionally(
                new IllegalStateException(
                    "RST_STREAM: " + reset.errorCode()));
        }
    }

    private void finish() {
        result.complete(new String(
            body.toByteArray(), StandardCharsets.UTF_8));
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        if (!result.isDone()) {
            result.completeExceptionally(
                new ClosedChannelException());
        }
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        result.completeExceptionally(cause);
        ctx.close();
    }
}
~~~

**Vì sao không complete Future tại HEADERS đầu tiên?** Status 200 chỉ là metadata của response; body có thể đến bằng nhiều DATA frames. Chỉ khi thấy END_STREAM mới biết một HTTP/2 response hoàn chỉnh. Đối với response body rỗng, HEADERS có thể đồng thời mang END_STREAM.

### 10.2. Client Bootstrap và hai GET requests song song

Ví dụ sau nói chuyện với server **h2c prior knowledge** ở mục 8, không chạy trực tiếp qua HTTPS nếu chưa cài TLS/ALPN.

~~~java
// H2MultiplexClient.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.Future;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class H2MultiplexClient {
    public static void main(String[] args) throws Exception {
        EventLoopGroup group = new NioEventLoopGroup(1);
        Channel parent = null;

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("h2frame",
                                Http2FrameCodecBuilder.forClient()
                                    .build())
                            .addLast("h2mux",
                                new Http2MultiplexHandler(
                                    new ChannelInitializer<Channel>() {
                                        @Override
                                        protected void initChannel(
                                                Channel child) {
                                            // Incoming server-initiated
                                            // streams: không dùng trong demo.
                                            child.pipeline().addLast(
                                                new ChannelInboundHandlerAdapter() {
                                                    @Override
                                                    public void channelRead(
                                                            ChannelHandlerContext ctx,
                                                            Object msg) {
                                                        ReferenceCountUtil.release(msg);
                                                        ctx.close();
                                                    }
                                                });
                                        }
                                    }
                                ));
                    }
                });

            parent = bootstrap.connect("127.0.0.1", 8082)
                .sync().channel();

            // Cùng parent TCP connection, hai stream riêng.
            CompletableFuture<String> ping =
                get(parent, "/ping");
            CompletableFuture<String> hello =
                get(parent, "/hello");

            // Đợi ở main, không được join/get trong EventLoop.
            CompletableFuture.allOf(ping, hello)
                .get(5, TimeUnit.SECONDS);

            System.out.println("ping=" + ping.getNow(null));
            System.out.println("hello=" + hello.getNow(null));
        } finally {
            if (parent != null) {
                parent.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static CompletableFuture<String> get(
            Channel parent, String path) {

        CompletableFuture<String> result =
            new CompletableFuture<>();

        Http2StreamChannelBootstrap streams =
            new Http2StreamChannelBootstrap(parent)
                .handler(new H2ClientStreamReplyHandler(result));

        Future<Http2StreamChannel> opened = streams.open();
        opened.addListener(future -> {
            if (!future.isSuccess()) {
                result.completeExceptionally(future.cause());
                return;
            }

            Http2StreamChannel stream =
                (Http2StreamChannel) future.getNow();

            Http2Headers headers = new DefaultHttp2Headers()
                .method("GET")
                .scheme("http")  // h2c prior knowledge trong ví dụ.
                .authority("127.0.0.1:8082")
                .path(path);

            stream.writeAndFlush(
                new DefaultHttp2HeadersFrame(headers, true))
                .addListener((ChannelFutureListener) write -> {
                    if (!write.isSuccess()) {
                        result.completeExceptionally(write.cause());
                    }
                });
        });

        return result;
    }
}
~~~

### 10.3. Vì sao client không cần request ID riêng trong ví dụ?

Mỗi `get(...)` mở một `Http2StreamChannel` có response handler/Future riêng. HTTP/2 codec dùng stream ID để dispatch HEADERS/DATA đúng Channel con. Tầng ứng dụng có thể thêm tracing ID hoặc idempotency key, nhưng không phải tự tạo correlation ID để phân biệt hai response frame streams trên cùng connection.

Nếu server gửi response stream #3 trước stream #1, `CompletableFuture` gắn với #3 được complete trước; Future của #1 không bị nhận nhầm bytes.

### 10.4. Stream mới không có nghĩa server luôn chấp nhận

Peer có thể giới hạn `SETTINGS_MAX_CONCURRENT_STREAMS`, server đang draining/GOAWAY hoặc connection flow-control/backpressure đang nghẽn. `open()`, write và response Futures cần có error handling, timeout và retry policy. Đừng mở hàng trăm nghìn stream Channels không giới hạn chỉ vì không tạo TCP socket mới.

Trong ví dụ, `CompletableFuture.cancel()` **không tự phát `RST_STREAM`** và không tự ngừng nhận DATA trên child stream. API production nên gắn deadline/cancellation với `Http2StreamChannel` cụ thể, điều phối close/reset về EventLoop, dọn body buffers và application work, đồng thời phân biệt client không muốn chờ nữa với server đã thực thi side effect.

### 10.5. Đừng block EventLoop qua CompletableFuture callback

`result.complete(...)` được gọi trong inbound handler trên stream EventLoop. Callback người dùng đăng ký bằng `thenApply`/`whenComplete` không async có thể chạy ngay trong thread đó.

~~~java
get(parent, "/ping").whenCompleteAsync(
    (response, failure) -> {
        // Callback ứng dụng có executor riêng, không block Netty I/O.
        handleCompletion(response, failure);
    },
    boundedApplicationExecutor
);
~~~

`handleCompletion` và `boundedApplicationExecutor` đại diện logic ứng dụng cần khai báo riêng. Executor phải có giới hạn queue và handling khi reject; không tạo một pool vô hạn thay cho việc block EventLoop.

## 11. EmbeddedChannel kiểm thử handler của một stream

`EmbeddedChannel` có thể kiểm thử inbound/outbound `Http2StreamFrame` mà không mở TCP socket thật. Khi tạo `EmbeddedChannel(new GetOnlyStreamHandler())`, ta **chỉ kiểm thử business frame handler của một stream**, không giả lập đầy đủ `Http2FrameCodec`, connection preface, HPACK hoặc Netty multiplexer.

### 11.1. Test HEADERS request thành HEADERS + DATA response

~~~java
// GetOnlyStreamHandlerTest.java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

final class GetOnlyStreamHandlerTest {
    private static Http2HeadersFrame get(String path) {
        Http2Headers request = new DefaultHttp2Headers()
            .method("GET")
            .scheme("http")
            .authority("localhost:8082")
            .path(path);
        return new DefaultHttp2HeadersFrame(request, true);
    }

    @Test
    void getPingWritesHeadersThenEndStreamData() {
        EmbeddedChannel stream =
            new EmbeddedChannel(new GetOnlyStreamHandler());

        try {
            stream.writeInbound(get("/ping"));

            Http2HeadersFrame headers = stream.readOutbound();
            Http2DataFrame data = stream.readOutbound();

            assertNotNull(headers);
            assertNotNull(data);

            try {
                assertEquals("200",
                    headers.headers().status().toString());
                assertFalse(headers.isEndStream());
                assertEquals("4",
                    headers.headers().get("content-length").toString());

                assertTrue(data.isEndStream());
                assertEquals("pong", data.content().toString(
                    StandardCharsets.UTF_8));
            } finally {
                ReferenceCountUtil.release(headers);
                ReferenceCountUtil.release(data);
            }

            assertNull(stream.readOutbound());
        } finally {
            stream.finishAndReleaseAll();
        }
    }

    @Test
    void emptyResponseCanEndOnHeaders() {
        EmbeddedChannel stream =
            new EmbeddedChannel(new GetOnlyStreamHandler());

        try {
            stream.writeInbound(get("/empty"));

            Http2HeadersFrame headers = stream.readOutbound();
            assertNotNull(headers);
            try {
                assertEquals("204",
                    headers.headers().status().toString());
                assertTrue(headers.isEndStream());
            } finally {
                ReferenceCountUtil.release(headers);
            }

            // Không có DATA frame cho response rỗng này.
            assertNull(stream.readOutbound());
        } finally {
            stream.finishAndReleaseAll();
        }
    }

    @Test
    void unsupportedBodyResetsOnlyThisStream() {
        EmbeddedChannel stream =
            new EmbeddedChannel(new GetOnlyStreamHandler());

        try {
            Http2Headers request = new DefaultHttp2Headers()
                .method("GET").scheme("http")
                .authority("localhost:8082").path("/ping");

            // Không END_STREAM: demo policy từ chối request có body.
            stream.writeInbound(
                new DefaultHttp2HeadersFrame(request, false));

            Http2ResetFrame reset = stream.readOutbound();
            assertNotNull(reset);
            try {
                assertEquals(
                    io.netty.handler.codec.http2.Http2Error.CANCEL.code(),
                    reset.errorCode());
            } finally {
                ReferenceCountUtil.release(reset);
            }
        } finally {
            stream.finishAndReleaseAll();
        }
    }
}
~~~

### 11.2. Test hai stream có state độc lập

Vì `GetOnlyStreamHandler` là per-stream handler, ta dựng hai `EmbeddedChannel` riêng:

~~~java
@Test
void handlersForDifferentStreamsDoNotShareState() {
    EmbeddedChannel slow =
        new EmbeddedChannel(new GetOnlyStreamHandler());
    EmbeddedChannel fast =
        new EmbeddedChannel(new GetOnlyStreamHandler());

    try {
        fast.writeInbound(get("/ping"));
        slow.writeInbound(get("/hello"));

        Http2HeadersFrame hFast = fast.readOutbound();
        Http2DataFrame dFast = fast.readOutbound();
        Http2HeadersFrame hSlow = slow.readOutbound();
        Http2DataFrame dSlow = slow.readOutbound();

        try {
            assertNotNull(hFast);
            assertNotNull(dFast);
            assertNotNull(hSlow);
            assertNotNull(dSlow);

            assertEquals("pong", dFast.content().toString(
                StandardCharsets.UTF_8));
            assertEquals("Xin chào HTTP/2",
                dSlow.content().toString(StandardCharsets.UTF_8));
        } finally {
            ReferenceCountUtil.release(hFast);
            ReferenceCountUtil.release(dFast);
            ReferenceCountUtil.release(hSlow);
            ReferenceCountUtil.release(dSlow);
        }
    } finally {
        slow.finishAndReleaseAll();
        fast.finishAndReleaseAll();
    }
}
~~~

Đặt method này **trong cùng class `GetOnlyStreamHandlerTest`** nếu muốn dùng helper `get(...)`. Nó xác minh handler state không bị lẫn giữa hai stream-like channels. Nó **không** chứng minh Netty multiplexes frames trên wire; phần đó cần integration test parent HTTP/2 connection thật.

### 11.3. Test response được chia thành nhiều DATA frames

~~~java
// Đặt trong H2ClientStreamReplyHandlerTest
@Test
void clientCompletesOnlyOnEndStream() {
    CompletableFuture<String> result = new CompletableFuture<>();
    EmbeddedChannel stream =
        new EmbeddedChannel(new H2ClientStreamReplyHandler(result));

    try {
        stream.writeInbound(new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers().status("200"), false));

        stream.writeInbound(new DefaultHttp2DataFrame(
            Unpooled.copiedBuffer("part-", StandardCharsets.UTF_8),
            false));

        assertFalse(result.isDone());

        stream.writeInbound(new DefaultHttp2DataFrame(
            Unpooled.copiedBuffer("two", StandardCharsets.UTF_8),
            true));

        assertEquals("part-two", result.join());
    } finally {
        stream.finishAndReleaseAll();
    }
}
~~~

Các imports cần thiết cho test bổ sung: `io.netty.buffer.Unpooled`, `io.netty.channel.embedded.EmbeddedChannel`, `io.netty.handler.codec.http2.*`, `java.util.concurrent.CompletableFuture`, `java.nio.charset.StandardCharsets` và JUnit 5. Không dùng `Thread.sleep` để chờ stream hoàn tất.

### 11.4. Test RST_STREAM chỉ thất bại stream Future

~~~java
@Test
void resetFailsOnlyItsOwnFuture() {
    CompletableFuture<String> result = new CompletableFuture<>();
    EmbeddedChannel stream =
        new EmbeddedChannel(new H2ClientStreamReplyHandler(result));

    try {
        stream.writeInbound(new DefaultHttp2ResetFrame(
            Http2Error.CANCEL));

        assertTrue(result.isCompletedExceptionally());
    } finally {
        stream.finishAndReleaseAll();
    }
}
~~~

Test này kiểm tra client handler, **không** chứng minh parent Channel còn active vì `EmbeddedChannel` không có parent HTTP/2 codec/multiplexer thật. Hãy xác minh phạm vi reset bằng integration test trên một TCP connection có nhiều streams đang mở.

### 11.5. Test body lớn bị từ chối trước cấp phát không giới hạn

~~~java
@Test
void clientRejectsBodyBeyondConfiguredLimit() {
    CompletableFuture<String> result = new CompletableFuture<>();
    EmbeddedChannel stream =
        new EmbeddedChannel(new H2ClientStreamReplyHandler(result));

    try {
        stream.writeInbound(new DefaultHttp2HeadersFrame(
            new DefaultHttp2Headers().status("200"), false));

        stream.writeInbound(new DefaultHttp2DataFrame(
            Unpooled.buffer(8193).writeZero(8193), true));

        assertTrue(result.isCompletedExceptionally());
        assertFalse(stream.isActive());
    } finally {
        stream.finishAndReleaseAll();
    }
}
~~~

Không chỉ kiểm tra `Http2DataFrame.isEndStream()`: client phải giới hạn **tổng bytes tích lũy** qua nhiều DATA frames, tránh việc mỗi frame nhỏ nhưng tổng body vô hạn.

### 11.6. Sơ đồ phạm vi kiểm thử

| Test | EmbeddedChannel child handler | Parent HTTP/2 integration |
|---|---|---|
| HEADERS/END_STREAM và DATA/END_STREAM | Có | Có |
| Body bytes/UTF-8, status và parser | Có | Có |
| Per-stream handler state | Có (mô phỏng độc lập) | Có |
| Hai streams cùng TCP socket | Không | **Bắt buộc** |
| SETTINGS và stream ID assignment | Không đầy đủ | **Bắt buộc** |
| HPACK header decoding qua wire | Không | Có |
| Flow-control window exhaustion | Không đầy đủ | **Bắt buộc** |
| RST_STREAM không đóng parent | Không đầy đủ | **Bắt buộc** |
| GOAWAY và retry semantics | Không | **Bắt buộc** |
| TLS/ALPN negotiation | Không | **Bắt buộc** |

## 12. Tạo HTTP request/response không qua raw frames

Nếu application chủ yếu muốn làm việc với `HttpRequest`/`FullHttpRequest` và `FullHttpResponse`, Netty có lớp adapter `Http2StreamFrameToHttpObjectCodec`. Đặt adapter **trong child stream pipeline**, không đặt trực tiếp như một `HttpServerCodec` trước connection multiplexer.

Ví dụ tùy chọn:

~~~java
new Http2MultiplexHandler(
    new ChannelInitializer<Channel>() {
        @Override
        protected void initChannel(Channel child) {
            child.pipeline()
                .addLast(new Http2StreamFrameToHttpObjectCodec(true))
                .addLast(new HttpObjectAggregator(64 * 1024))
                .addLast(new SimpleChannelInboundHandler<FullHttpRequest>() {
                    @Override
                    protected void channelRead0(
                            ChannelHandlerContext ctx,
                            FullHttpRequest req) {
                        // req thuộc MỘT stream Channel.
                        // Xử lý/ghi response đúng HTTP semantics.
                    }
                });
        }
    }
);
~~~

Đoạn này minh họa thứ tự handler và yêu cầu import lớp Netty tương ứng; handler business cần được hoàn thiện để tạo `FullHttpResponse`, timeout, max body và cleanup.

### 12.1. Khi nào dùng adapter?

- Chọn frame-level API nếu cần hiểu/chủ động streaming `Http2DataFrame`, END_STREAM, per-stream flow và reset.
- Chọn `Http2StreamFrameToHttpObjectCodec` khi muốn tái sử dụng handler làm việc với HTTP objects.
- Chỉ dùng `HttpObjectAggregator` khi body nhỏ và có max phù hợp; gom body lớn cho mọi stream cùng lúc có thể tốn rất nhiều heap/direct memory.

Một HTTP/2 server thường có nhiều stream in-flight, vì vậy giới hạn aggregate **per stream** chưa đủ nếu không có quota **per connection/global**.

### 12.2. HTTP/2 stream không tương đương HTTP/1.1 socket độc lập

Child stream Channels trong Netty có pipeline và write events riêng, nhưng vẫn chung parent TCP Channel. Một `Http2StreamChannel` có thể không có các socket options hoặc remoteAddress semantics giống `SocketChannel`. Đừng cấu hình `SO_KEEPALIVE` trên child stream như thể mỗi stream có TCP socket riêng.

## 13. Bảng lỗi: STREAM_ERROR khác CONNECTION_ERROR

| Tình huống | Phạm vi thường phù hợp | Hành vi |
|---|---|---|
| Request của một stream không hợp lệ về nghiệp vụ | Một stream | HTTP status 4xx/5xx và END_STREAM |
| Client hủy một request | Một stream | `RST_STREAM`/cancel stream task |
| Một stream vượt hạn body/quota | Một stream, nếu có thể cô lập | Trả lỗi/reset stream, giữ parent nếu protocol cho phép |
| HPACK/connection framing hỏng | Connection | Protocol/connection error, có thể GOAWAY/close |
| Server muốn ngừng nhận stream mới | Connection | `GOAWAY` + drain |
| TCP socket bị reset | Connection | Tất cả streams bị ảnh hưởng |
| Flow-control protocol violation ở cấp connection | Connection | Xử lý lỗi connection |
| Một request business timeout | Một stream | Timeout Future, cancel task/reset nếu phù hợp |
| Stream ID bị reuse không hợp lệ | Connection/protocol | Netty HTTP/2 stack xử lý vi phạm |

**Điểm mấu chốt:** `ctx.close()` trên child stream Channel không giống `parentChannel.close()`. Khi viết exception handler, phải phân biệt mức độ lỗi trước khi quyết định đóng.

### 13.1. Có phải RST_STREAM hủy được business side effect?

Không. Một HTTP/2 `RST_STREAM` thông báo một phía không còn muốn tiếp tục stream; nó **không** tự rollback transaction hay chặn một database operation đã commit.

Cần cancellation token/deadline và idempotency semantics ở business layer. Nếu request POST đã thực hiện side effect nhưng response stream bị reset, client không thể tự kết luận “server chưa xử lý”.

### 13.2. Tạo error response hay reset?

Nếu request đã được decode và còn có thể trả response hợp lệ, thường nên dùng HTTP status (ví dụ 400, 413, 500) rồi END_STREAM.

Nếu stream đang sai trạng thái, không thể tiếp tục parse an toàn hoặc peer chủ động cancel, `RST_STREAM` có thể phù hợp. Không biến mọi business validation failure thành protocol reset nếu API contract mong nhận HTTP error status.

## 14. GOAWAY: drain connection nhưng vẫn giữ stream đang chạy

`GOAWAY` là connection-level frame thông báo rằng một phía sẽ không xử lý thêm những streams mới vượt phạm vi đã công bố. Nó chứa **last stream ID** và error code.

~~~text
Connection đang có:
  Stream 1: finished
  Stream 3: in-flight
  Stream 5: in-flight
  Stream 7: client định mở tiếp

Server quyết định drain:
  GOAWAY(lastStreamId = 5, ...)
      ↓
  Client ngừng mở stream mới trên connection cũ
  Streams đang được phép tiếp tục drain theo protocol/policy
  Client tạo connection mới cho requests mới
~~~

### 14.1. Last stream ID không phải ACK cho mọi business operation

Một GOAWAY last-stream-ID cho biết phạm vi các stream mà peer **có thể đã xử lý**. Các streams với ID lớn hơn last-stream-ID được phát biểu là **chưa được xử lý** theo ngữ nghĩa GOAWAY của peer, nhưng client vẫn phải có retry policy, deadline và identity chính xác.

Với stream ID nhỏ hơn hoặc bằng last-stream-ID nhưng chưa có response cuối, outcome có thể **không chắc chắn** khi connection đóng. Không retry một payment/transfer không idempotent chỉ vì nhận GOAWAY.

### 14.2. Server shutdown theo HTTP/2

Quy trình hợp lý:

1. Đặt server ở chế độ draining, ngừng nhận connections mới.
2. Gửi GOAWAY trên parent connections theo HTTP/2 graceful shutdown semantics.
3. Không admit streams mới theo policy.
4. Đợi streams đang xử lý trong deadline hữu hạn, áp per-stream cancellation khi cần.
5. Đóng parent Channel sau drain hoặc khi deadline đạt.
6. Dọn child stream state, timers, `ByteBuf` và application leases.
7. Shutdown EventLoopGroups và business executors.

Netty cung cấp HTTP/2 connection handlers/APIs giúp thực hiện GOAWAY, nhưng chi tiết gửi GOAWAY và chọn last-stream-ID cần theo đúng abstraction Netty đang dùng; không dùng một `DefaultHttp2GoAwayFrame` với giá trị tùy tiện rồi tự coi đó là graceful shutdown hoàn chỉnh.

### 14.3. Connection pool phải phản ứng với GOAWAY

Khi parent connection nhận GOAWAY, client pool không được tiếp tục mở streams mới trên nó. Pool có thể giữ connection đang drain cho các streams đã được chấp nhận, rồi đóng sau khi chúng kết thúc. Requests mới phải được route sang một connection khỏe khác.

## 15. TLS, ALPN và h2c

### 15.1. HTTPS + HTTP/2 qua ALPN

Với HTTPS hiện đại, client và server dùng TLS ALPN để đàm phán protocol `h2`. Pipeline chỉ nên cài HTTP/2 codec khi negotiation thành công.

~~~text
TCP connection
  → SslHandler (TLS handshake + ALPN)
      ├── selected "h2"
      │     → Http2FrameCodec + Http2MultiplexHandler
      └── selected "http/1.1"
            → HttpServerCodec + HTTP/1.1 handlers
~~~

Netty hỗ trợ `ApplicationProtocolNegotiationHandler` và `ApplicationProtocolNames.HTTP_2`/`HTTP_1_1`. Khi chọn `h2`, cả client và server đều phải tuân thủ HTTP/2 connection preface, SETTINGS và frame semantics.

Không tạo `SslHandler` trong mỗi child `Http2StreamChannel`; TLS nằm trên **parent TCP Channel**, mã hóa chung mọi streams.

### 15.2. h2c không phải HTTPS

`h2c` là HTTP/2 không TLS, có thể được bắt đầu bằng prior knowledge hoặc bằng HTTP/1.1 Upgrade theo thiết kế triển khai. Ví dụ server và client ở mục 8/10 dùng **h2c prior knowledge trên loopback**.

Không trộn quy trình HTTP/1.1 Upgrade và h2c prior knowledge khi cấu hình `Http2FrameCodec`. Một endpoint HTTP/1.1 thuần nhận binary preface HTTP/2 sẽ không hiểu như một GET bình thường.

### 15.3. Bảo mật không được suy ra từ việc dùng HTTP/2

HTTP/2 framing/HPACK không thay TLS, authentication hay authorization. Cần xác thực client/user, giới hạn headers/body, kiểm tra origin/authority và tránh forward connection-specific headers qua gateway.

HTTP/2 có các loại DoS đặc thù như mở/hủy stream liên tục, header blocks quá lớn, flow-control abuse và stream concurrency exhaustion. Đặt quotas và giám sát cả parent lẫn child streams.

## 16. Những giới hạn cần theo dõi khi multiplexing

Một kết nối HTTP/2 có thể có 100 streams hoạt động, mỗi stream có body buffer, handler state và business request riêng. “Một socket” không có nghĩa “ít bộ nhớ”.

| Resource | Ví dụ giới hạn | Chỗ áp dụng |
|---|---|---|
| Concurrent active streams | 100 | Connection settings + admission |
| Request header list | 16 KiB | HTTP/2 decoder/SETTINGS phù hợp |
| Request body per stream | 64 KiB | Streaming parser hoặc aggregator có max |
| In-flight business tasks per connection | 100 hoặc thấp hơn | Application admission |
| Global business tasks | Theo CPU/DB pool capacity | Bounded executor/semaphore |
| Total pending body bytes per parent | Theo memory budget | Connection-level quotas |
| Outbound pending bytes | Watermarks + bounded queues | Child + parent |
| Stream timeout | Theo endpoint | Per-stream deadlines |
| Connection idle timeout | Theo workload | Parent lifecycle |
| Max connections | Theo FD/memory budget | Server admission |
| HPACK dynamic table | Theo decoder settings/budget | Connection-level header processing |

Tất cả con số chỉ minh họa, phải điều chỉnh theo RAM, CPU, request mix, TLS buffers, latency và số kết nối đồng thời.

### 16.1. Một phép tính ngân sách thô

Giả sử có 1.000 HTTP/2 connections, mỗi connection giữ 100 streams với 64 KiB body buffers:

~~~text
1,000 connections × 100 streams × 64 KiB
  = 6,400,000 KiB ≈ 6.1 GiB
~~~

Đây mới chỉ là body buffers, chưa tính metadata, HPACK, TLS, pending outbound writes và object overhead. Trong thực tế không nhất thiết mỗi stream giữ toàn bộ buffer tối đa, nhưng ví dụ cho thấy vì sao **per-stream cap không thay global cap**.

### 16.2. HEADERS flood không bị DATA flow control chặn hoàn toàn

Một peer có thể gửi nhiều streams với HEADERS phức tạp mà không gửi nhiều DATA bytes. Vì thế cần limit stream creation rate, header size, number of streams, HPACK processing và thời gian hoàn thành request.

### 16.3. Không block EventLoop khi một stream chậm

Netty có thể đặt nhiều stream callbacks trên cùng parent EventLoop. Chạy `Thread.sleep`, JDBC đồng bộ hoặc `Future.join()` trong stream handler làm các streams khác chậm dù protocol có multiplexing.

Nếu offload nghiệp vụ, dùng bounded executor, giữ deadline/cancellation per stream, và quay lại stream Channel EventLoop trước khi write response nếu cần duy trì state/order.

## 17. Quan sát và troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Stream #3 nhận body của #1 | Handler giữ state chung/route sai | Per-stream handler/ID mapping |
| Response nhanh vẫn chờ response chậm | EventLoop block, TCP loss, connection flow window hết | Phân biệt HTTP HOL và TCP HOL |
| Hàng trăm streams nhưng chỉ một phản hồi | Flow-control blocked, business queue đầy | WINDOW_UPDATE, writable state, task latency |
| Client gửi `Connection: keep-alive` rồi bị reject | HTTP/1.1 header không hợp lệ trong HTTP/2 | Không forward hop-by-hop headers |
| `DATA before HEADERS` | Parser/state machine sai | HTTP/2 stream frame validation |
| Stream reset làm mất toàn connection | Exception handler đóng parent nhầm | Phân biệt stream vs connection error |
| GOAWAY khiến retry gây duplicate side effect | Retry không idempotent | Xác định last-stream-ID, idempotency key |
| Heap/direct memory tăng theo số streams | Aggregation/queue không giới hạn | Per-stream, per-parent, global budgets |
| `IllegalReferenceCountException` | DATA frame/ByteBuf auto-release rồi vẫn dùng | Retain/copy và release đúng owner |
| Lỗi frame sau HTTP/1.1 TLS handshake | Không negotiate ALPN h2 | SslHandler + ALPN đúng |
| HTTP/2 client không kết nối h2c server | Sai prior-knowledge/upgrade protocol | So sánh wire startup mode |
| Header bị reject dù payload nhỏ | Header list size/HPACK limit | Decoder settings, header validation |
| Client open() được nhưng DATA send chậm | Peer/connection windows, writability | Flow control và outbound queue |
| Thường xuyên reconnect dù stream thành công | GOAWAY/idle policy quá chặt | Connection metrics và drain |
| Thread count tăng bất thường theo stream | Tạo pool/thread mỗi stream | Shared EventLoop + bounded executor |

### 17.1. Metrics có ích

- Active parent HTTP/2 connections;
- Active streams per connection;
- Stream opens/sec, completed/sec, resets/sec;
- Request latency p50/p95/p99 theo route;
- Stream timeouts và RST_STREAM error code;
- GOAWAY reason và drain duration;
- Connection/stream WINDOW_UPDATE, stalls;
- Pending outbound bytes và non-writable duration;
- Header decode errors và header-list limit violations;
- EventLoop task latency, business queue depth;
- TCP retransmissions/packet loss ở tầng mạng nếu điều tra transport HOL.

Không gắn raw stream ID, request ID, full path chứa identifier hoặc peer IP làm metric labels không giới hạn cardinality.

## 18. So sánh HTTP/1.1 keep-alive, HTTP/2 và HTTP/3

| Đặc điểm | HTTP/1.1 keep-alive | HTTP/2 multiplexing | HTTP/3 |
|---|---|---|---|
| Transport thường dùng | TCP (+ TLS cho HTTPS) | TCP (+ TLS/ALPN cho HTTPS) | QUIC qua UDP |
| Nhiều requests trên một connection | Có | Có | Có |
| Nhiều streams song song có ID | Không theo wire protocol | Có | Có |
| Response order trên một connection | Phải theo thứ tự requests trong pipelining | Responses thuộc streams có thể hoàn thành khác thứ tự | Streams độc lập theo QUIC |
| Framing | HTTP/1.1 text/chunked/length | Binary HTTP/2 HEADERS/DATA/END_STREAM | HTTP/3 frame protocol trên QUIC streams |
| Header compression | Không có HPACK | HPACK | QPACK |
| Stream-level flow control | Không có trong HTTP/1.1 | Có, cùng connection window | Có qua QUIC |
| Transport HOL do TCP loss | Có | Có | Không buộc mọi QUIC streams chờ cùng lost packet |
| Đóng một request | Thường liên quan response order/connection | RST_STREAM có thể chỉ ảnh hưởng một stream | Reset riêng QUIC stream |
| Connection drain | HTTP/1.1 close/idle | GOAWAY | HTTP/3 GOAWAY theo protocol |

Không suy ra mọi hệ thống nên chuyển HTTP/2 chỉ vì có multiplexing. Sự tương thích với proxy, TLS, downstream, latency và behavior tải thực tế vẫn cần đo/kiểm thử.

## 19. Bài tập thực hành

### Bài tập 1 — Interleave hai streams

Vẽ frame sequence cho request A chậm trên stream #1 và request B nhanh trên stream #3. Cho B kết thúc trước A. Giải thích vì sao bytes của hai stream không bị trộn dù cùng TCP connection.

### Bài tập 2 — Phân biệt HOL

Mô tả HTTP/1.1 pipelining HOL và TCP transport HOL. Vì sao HTTP/2 giảm dạng thứ nhất nhưng không xóa dạng thứ hai?

### Bài tập 3 — END_HEADERS vs END_STREAM

HEADERS trên stream #5 có END_HEADERS nhưng không END_STREAM. Server có được coi request đã đủ body chưa? Nếu DATA frames tiếp theo đến và frame cuối đánh END_STREAM, handler nên làm gì?

### Bài tập 4 — Parent/child Channel

Viết Netty server pipeline `Http2FrameCodecBuilder.forServer()` + `Http2MultiplexHandler`; tạo business handler riêng cho từng `Http2StreamChannel`. Giải thích vì sao một stream không tạo TCP socket.

### Bài tập 5 — Đếm Content-Length

Server trả response body `Xin chào HTTP/2` qua DATA. Tính `content-length` theo bytes UTF-8, không theo số Java UTF-16 code units. Tại sao vẫn cần END_STREAM?

### Bài tập 6 — Flow control hai cấp

Giả sử stream #1 còn 32 KiB credit nhưng connection còn 8 KiB; stream #3 còn 16 KiB. Có thể gửi 12 KiB DATA cho #1 ngay không? Phân tích WINDOW_UPDATE ở connection và stream levels.

### Bài tập 7 — RST_STREAM khác GOAWAY

Client hủy stream #5 trong lúc stream #1 đang hoạt động. So sánh `RST_STREAM`, `GOAWAY` và đóng parent Channel. Tình huống nào còn cho phép #1 hoàn tất?

### Bài tập 8 — Stream body limit

Thiết kế parser nhận 10 DATA frames, mỗi frame 8 KiB, nhưng tổng request body tối đa 64 KiB. Đặt giới hạn ở đâu? Cleanup buffers thế nào khi overflow?

### Bài tập 9 — EmbeddedChannel

Viết test HEADERS GET /ping END_STREAM → response HEADERS 200 rồi DATA `pong` có END_STREAM; test 204 không body và request có body bị reset theo policy.

### Bài tập 10 — Client mở nhiều streams

Từ một parent Channel, mở hai `Http2StreamChannel` client và gắn hai Futures. Cho response của stream thứ hai hoàn tất trước. Chứng minh Future không nhận nhầm body.

### Bài tập 11 — GOAWAY và retry

Server gửi GOAWAY last-stream-ID=5, trong khi client đã mở #1, #3, #5, #7. Phân tích stream nào có thể đã được xử lý và cách retry với/không có idempotency key.

### Bài tập 12 — TLS ALPN

Vẽ pipeline cho server hỗ trợ HTTPS HTTP/2 và HTTP/1.1. Khi ALPN chọn `h2`, cài codec nào? Tại sao không được gửi `HttpServerCodec` và `Http2FrameCodec` cùng parse một byte stream?

### Bài tập 13 — Quota toàn server

Server có 2.000 HTTP/2 connections, tối đa 100 streams mỗi connection. Đề xuất global in-flight task cap, body memory budget, header cap và timeout để tránh tổng tài nguyên tăng ngoài kiểm soát.

### Bài tập 14 — Header compression

Giải thích HPACK dynamic table theo connection và vì sao parser business không cần tự đọc bytes nén. Đề xuất kiểm soát header-list size và phương pháp bảo vệ headers nhạy cảm khi có compression.

## 20. Checklist trước khi triển khai HTTP/2 multiplexing

- [ ] Phân biệt parent TCP/TLS connection, logical stream và binary frame.
- [ ] Biết stream ID được gán/tăng và không tái sử dụng trên cùng connection.
- [ ] Không ghép responses bằng FIFO chung khi HTTP/2 streams có thể out-of-order.
- [ ] Phân biệt `END_HEADERS` và `END_STREAM`; hoàn tất body đúng lúc.
- [ ] HEADERS/DATA của từng stream được định tuyến đúng stream ID.
- [ ] Giữ state request/response riêng mỗi stream; không dùng mutable `currentRequest` toàn connection.
- [ ] Dùng `Http2FrameCodec` và `Http2MultiplexHandler` đúng parent pipeline.
- [ ] Stream handler nhận `Http2StreamFrame` hoặc có adapter `Http2StreamFrameToHttpObjectCodec` trước HTTP object handler.
- [ ] Không coi mỗi `Http2StreamChannel` là một TCP socket độc lập.
- [ ] Không gửi HTTP/1.1 hop-by-hop headers như `Connection: keep-alive` trong HTTP/2.
- [ ] Response có pseudo-header `:status` và dùng END_STREAM để kết thúc.
- [ ] Nếu gửi `content-length`, bảo đảm đúng số DATA body bytes.
- [ ] Hiểu HPACK và có header-list/dynamic-table limits.
- [ ] Hiểu DATA flow control theo stream **và** connection, WINDOW_UPDATE.
- [ ] Có `SETTINGS_MAX_CONCURRENT_STREAMS` và application admission giới hạn.
- [ ] Có max body, max header, max pending outbound bytes, timeout per stream.
- [ ] Không block EventLoop, không chờ Future bằng sync/join trong handler.
- [ ] Phân biệt `RST_STREAM` và `GOAWAY`/parent close; stream error không tự động hủy mọi stream.
- [ ] Có cancellation/idempotency semantics cho business operation.
- [ ] Connection pool ngừng mở streams mới sau GOAWAY và xử lý drain.
- [ ] HTTPS negotiate `h2` qua TLS ALPN; h2c prior knowledge phải cấu hình riêng.
- [ ] `Http2DataFrame`/`ByteBuf` được release đúng ownership, nhất là async/cancel/error.
- [ ] `EmbeddedChannel` kiểm thử stream handler, flags, body limit, RST_STREAM.
- [ ] Integration test parent connection thật với 2+ streams, HPACK, flow control, GOAWAY, TLS.
- [ ] Metrics stream latency/concurrency/resets và parent connection stalls; không label theo stream ID thô.

**Kết luận:** HTTP/2 ghép nhiều **logical streams** lên **một TCP/TLS connection** bằng các frames có stream ID. Nhờ vậy, response của stream nhanh có thể hoàn thành trước stream chậm mà không bị ghép nhầm bytes; stream độc lập về request state và lifecycle nhưng **vẫn chia sẻ** TCP transport, HPACK, connection flow-control window và memory/CPU budgets. Với Netty, `Http2FrameCodec` đảm trách cấp connection, `Http2MultiplexHandler` phân phối frames thành `Http2StreamChannel`, còn business handler xử lý từng stream và hoàn tất bằng END_STREAM. Hiểu ranh giới stream/connection, flow control, `RST_STREAM`, `GOAWAY`, ALPN và `ByteBuf` ownership là điều kiện để multiplexing tăng concurrency mà không biến một TCP connection thành điểm nghẽn hay rủi ro tài nguyên.

