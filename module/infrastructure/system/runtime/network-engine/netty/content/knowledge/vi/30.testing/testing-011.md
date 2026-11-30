# Kiểm thử TLS, HTTP/2 và WebSocket theo giao thức mục tiêu

Một ứng dụng Netty có thể khởi động thành công, nhận được kết nối TCP và vẫn xử lý sai giao thức ở những thời điểm khó phát hiện: TLS không xác thực đúng máy chủ, ALPN chọn nhầm giao thức, HTTP/2 ghép nhầm dữ liệu giữa các stream hoặc WebSocket chấp nhận một handshake không hợp lệ. Vì vậy, kiểm thử mạng cần xác nhận hành vi ở từng lớp mà ứng dụng cam kết hỗ trợ.

Bài học này trình bày cách xây dựng bộ kiểm thử cho TLS, HTTP/2 và WebSocket trong Netty. Trọng tâm là chọn đúng loại kiểm thử, tạo kết nối cục bộ có thể lặp lại, xác minh cả đường đi thành công lẫn lỗi giao thức, và quản lý tài nguyên bất đồng bộ an toàn.

## 1. Xác định lớp cần kiểm thử

Một kết nối bảo mật có thể đi qua các lớp sau:

1. TCP tạo kết nối giữa client và server.
2. TLS xác thực danh tính đối tác, thương lượng phiên bản và bộ mã hóa.
3. ALPN chọn giao thức ứng dụng chạy trên TLS, chẳng hạn HTTP/2 (**h2**) hoặc HTTP/1.1 (**http/1.1**).
4. Giao thức ứng dụng xử lý HTTP/2 connection và stream, hoặc HTTP/1.1 Upgrade để thiết lập WebSocket.
5. Handler của ứng dụng xử lý request, frame, dữ liệu, lỗi và đóng kết nối.

Mỗi lớp có hợp đồng riêng. Một bài kiểm thử chỉ xác nhận client kết nối được tới cổng server không chứng minh rằng chứng chỉ TLS hợp lệ, HTTP/2 đã được thương lượng hay WebSocket đã hoàn tất handshake.

### 1.1 Ba cấp độ kiểm thử

| Cấp độ | Công cụ và phạm vi | Phù hợp để xác minh |
|---|---|---|
| Unit test handler | **EmbeddedChannel**, frame hoặc message giả lập | Quy tắc xử lý message, validate header, chuyển trạng thái, phản hồi lỗi và giải phóng message |
| Integration test cục bộ | **ServerBootstrap**, **Bootstrap**, NIO loopback và cổng động | TCP, TLS handshake, ALPN, HTTP/2 stream, WebSocket Upgrade, timeout và đóng kết nối |
| Interoperability test | Client/server độc lập hoặc môi trường tương thích | Khả năng tương tác với thư viện, proxy, load balancer và cấu hình TLS thực tế |

EmbeddedChannel rất hữu ích vì không cần mở socket và có thể kiểm tra handler theo cách xác định. Tuy nhiên, nó không thay thế một kết nối TLS thật: handshake TLS, xác thực chứng chỉ, hostname verification và ALPN phụ thuộc vào SSLEngine, provider mật mã và hai đầu kết nối. Những hành vi đó cần integration test qua loopback.

Một chiến lược thực tế là kiểm tra logic handler bằng EmbeddedChannel, sau đó dùng một server Netty cục bộ để kiểm tra giao thức hoàn chỉnh. Các bài kiểm thử interoperability có thể chạy ở một nhóm riêng vì thường tốn thời gian và phụ thuộc môi trường hơn.

## 2. Chuẩn bị fixture và môi trường kiểm thử

### 2.1 Dùng cổng động và địa chỉ loopback

Không cố định một cổng TCP cho từng test. Bind server vào cổng 0, sau đó lấy cổng hệ điều hành cấp từ serverChannel.localAddress(). Client kết nối tới 127.0.0.1 hoặc localhost theo đúng SAN của chứng chỉ kiểm thử.

Ví dụ khởi tạo server:

~~~java
ServerBootstrap serverBootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(serverChannelInitializer);

Channel serverChannel = serverBootstrap
    .bind(new InetSocketAddress("127.0.0.1", 0))
    .sync()
    .channel();

int port = ((InetSocketAddress) serverChannel.localAddress()).getPort();
~~~

Đoạn mã trên chỉ minh họa cách lấy cổng động; bossGroup, workerGroup và serverChannelInitializer được tạo theo fixture của test. Cổng động giảm xung đột khi chạy test song song và tránh phụ thuộc trạng thái máy phát triển.

### 2.2 Chuẩn bị chứng chỉ dành riêng cho test

Tạo một CA kiểm thử và chứng chỉ máy chủ được CA đó ký. Chứng chỉ máy chủ nên có Subject Alternative Name (SAN) phù hợp với tên mà client dùng để kết nối, ví dụ DNS:localhost và, nếu cần, IP:127.0.0.1. Lưu CA, certificate chain và private key trong src/test/resources hoặc tạo chúng trong fixture.

Không dùng một trust manager chấp nhận mọi chứng chỉ để kiểm thử TLS thành công. Cách đó loại bỏ chính bước xác minh mà bài test cần bảo vệ. Có thể dùng chứng chỉ tự ký trong một số test, nhưng client phải tin cậy đúng chứng chỉ hoặc CA kiểm thử đó.

Giữ private key kiểm thử trong phạm vi test, không dùng chứng chỉ hay khóa triển khai thật. Nếu kiểm thử mutual TLS (mTLS), tạo thêm chứng chỉ client và cấu hình server yêu cầu xác thực client.

### 2.3 Chọn provider và cấu hình nhất quán

TLS và ALPN phụ thuộc vào phiên bản Netty, JDK và SSL provider. Dùng một tổ hợp đã được dự án hỗ trợ, sau đó chạy integration test trên chính tổ hợp đó trong CI. Nếu dùng JDK provider, bảo đảm JDK có hỗ trợ ALPN; nếu dùng native provider, bảo đảm thư viện native tương ứng có mặt trong môi trường test.

Không nên đặt một kết quả cố định cho mọi provider nếu dự án chủ động hỗ trợ nhiều provider. Thay vào đó, kiểm thử tập phiên bản TLS và giao thức ứng dụng mà cấu hình của từng môi trường cho phép.

## 3. Kiểm thử TLS và ALPN

TLS cần được kiểm thử như một cuộc thương lượng giữa hai đầu kết nối. Các assertion quan trọng gồm:

- Handshake hoàn tất trong thời hạn quy định.
- Client tin cậy chuỗi chứng chỉ của server.
- Hostname mà client kết nối khớp với SAN của chứng chỉ.
- Phiên bản TLS và cipher suite nằm trong chính sách được cho phép.
- Nếu dùng ALPN, giao thức được chọn đúng với khả năng của client và server.
- Khi chứng chỉ không đáng tin cậy, hostname không khớp hoặc không có giao thức ALPN phù hợp, kết nối thất bại theo chính sách.

### 3.1 Tạo SslContext cho server và client

Ví dụ dưới đây dùng chứng chỉ server, private key và CA kiểm thử đã được chuẩn bị trước:

~~~java
ApplicationProtocolConfig alpn = new ApplicationProtocolConfig(
    ApplicationProtocolConfig.Protocol.ALPN,
    ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
    ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
    ApplicationProtocolNames.HTTP_2,
    ApplicationProtocolNames.HTTP_1_1
);

SslContext serverTls = SslContextBuilder
    .forServer(serverCertificateFile, serverPrivateKeyFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .applicationProtocolConfig(alpn)
    .build();

SslContext clientTls = SslContextBuilder
    .forClient()
    .trustManager(testCaCertificateFile)
    .protocols("TLSv1.3", "TLSv1.2")
    .applicationProtocolConfig(alpn)
    .build();
~~~

ApplicationProtocolConfig khai báo các giao thức mà hai đầu có thể thương lượng. Danh sách ở ví dụ cho phép HTTP/2 và HTTP/1.1; server thực tế cần chọn pipeline tương ứng sau khi ALPN hoàn tất. Nếu một endpoint chỉ hỗ trợ một giao thức, cấu hình test phải phản ánh đúng hợp đồng đó.

Khi tạo SslHandler phía client, truyền hostname và cổng đích. Bật endpoint identification để kiểm tra hostname:

~~~java
SslHandler sslHandler = clientTls.newHandler(
    channel.alloc(),
    "localhost",
    port
);

SSLParameters parameters = sslHandler.engine().getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
sslHandler.engine().setSSLParameters(parameters);

channel.pipeline().addLast(sslHandler);
~~~

Việc truyền hostname vào newHandler cung cấp thông tin peer cho engine. Thiết lập endpoint identification với thuật toán HTTPS yêu cầu engine xác minh tên máy chủ theo quy tắc chứng chỉ TLS dành cho HTTPS. Chứng chỉ kiểm thử vì thế phải có SAN khớp hostname.

### 3.2 Xác minh handshake và thông tin phiên

Trong integration test, sau khi client kết nối, lấy SslHandler từ pipeline và đợi handshake ở test thread:

~~~java
SslHandler ssl = clientChannel.pipeline().get(SslHandler.class);

assertNotNull(ssl);
assertTrue(ssl.handshakeFuture().await(5, TimeUnit.SECONDS));
assertTrue(ssl.handshakeFuture().isSuccess());

SSLSession session = ssl.engine().getSession();
assertTrue(
    "TLSv1.3".equals(session.getProtocol())
        || "TLSv1.2".equals(session.getProtocol())
);
assertNotNull(session.getCipherSuite());
assertEquals(
    ApplicationProtocolNames.HTTP_2,
    ssl.applicationProtocol()
);
~~~

Các assertion trên minh họa một endpoint mong đợi HTTP/2. Nếu test nhắm tới WebSocket qua HTTP/1.1 Upgrade, assertion ALPN phải là ApplicationProtocolNames.HTTP_1_1. Nếu endpoint không dùng ALPN, bỏ assertion ALPN và xác minh đúng cơ chế chọn giao thức mà ứng dụng triển khai.

await ở đây chạy trên test thread. Không gọi await, sync hoặc thao tác chờ tương tự bên trong một handler đang chạy trên EventLoop; việc đó có thể chặn EventLoop và làm chính handshake bị đình trệ.

### 3.3 Kiểm thử các trường hợp TLS thất bại

Một bộ test TLS tốt có cả ca thành công và ca bị từ chối:

| Tình huống | Cách thiết lập | Kết quả cần xác minh |
|---|---|---|
| CA không được tin cậy | Client dùng CA khác để xác minh server | Handshake thất bại và channel không được đưa vào trạng thái phục vụ |
| Hostname không khớp | Kết nối bằng hostname không có trong SAN | Endpoint identification từ chối chứng chỉ |
| Chứng chỉ hết hạn hoặc chưa có hiệu lực | Dùng fixture chứng chỉ có thời hạn phù hợp với test | Handshake thất bại vì kiểm tra thời hạn |
| Phiên bản TLS không giao nhau | Client và server chỉ cho phép các phiên bản khác nhau | Không thiết lập được phiên TLS |
| ALPN không có giao thức chung | Hai đầu công bố tập giao thức không giao nhau | Ứng dụng xử lý đúng trạng thái không thương lượng được giao thức |
| Client certificate bị thiếu trong mTLS | Server yêu cầu client certificate | Server từ chối client không có chứng chỉ hợp lệ |

Không khẳng định mọi trường hợp ALPN không có giao thức chung đều làm TLS handshake thất bại. Tùy cấu hình provider và chính sách fallback, TLS có thể hoàn tất nhưng không có application protocol được chọn. Điều cần kiểm tra là ứng dụng không khởi tạo nhầm HTTP/2 hoặc HTTP/1.1 khi giao thức bắt buộc chưa được thương lượng.

Với test âm, xác minh cả nguyên nhân lỗi ở mức phù hợp và trạng thái cuối của channel. Một exception xuất hiện trong log chưa đủ chứng minh ứng dụng đã đóng kết nối hoặc từ chối request đúng cách.

## 4. Kiểm thử HTTP/2

HTTP/2 là giao thức nhị phân có connection và nhiều stream độc lập. Kiểm thử cần xác minh cả phần thiết lập connection lẫn vòng đời từng stream.

### 4.1 Kiểm tra ALPN và pipeline HTTP/2

Khi chạy HTTP/2 qua TLS, client và server thường thương lượng h2 bằng ALPN. Sau khi TLS hoàn tất, pipeline cần cài đặt codec và handler phù hợp. Một cấu trúc phổ biến là:

~~~java
pipeline.addLast(Http2FrameCodecBuilder.forServer().build());
pipeline.addLast(new Http2MultiplexHandler(
    new ChannelInitializer<Channel>() {
        @Override
        protected void initChannel(Channel streamChannel) {
            streamChannel.pipeline().addLast(streamHandler);
        }
    }
));
~~~

Đây là phần pipeline được cài sau khi negotiation handler xác nhận giao thức là HTTP/2. Trong server TLS có nhiều giao thức, ApplicationProtocolNegotiationHandler thường được đặt sau SslHandler; configurePipeline kiểm tra protocol đã thương lượng rồi mới thêm codec HTTP/2 hoặc HTTP/1.1 tương ứng. Nếu endpoint chỉ cho phép HTTP/2, protocol khác phải bị từ chối rõ ràng.

Đối với test không cần TLS, có thể dùng HTTP/2 cleartext với cấu hình prior knowledge nếu đó là chế độ mà hệ thống hỗ trợ. Nếu hệ thống dùng HTTP/1.1 Upgrade lên HTTP/2 (h2c), cần test riêng đường nâng cấp đó. Không dùng test h2c để kết luận rằng TLS và ALPN hoạt động đúng.

### 4.2 Kiểm tra header và data frame

Mỗi stream có các frame riêng. Một request thường bắt đầu bằng HEADERS, có thể tiếp tục bằng một hoặc nhiều DATA, rồi kết thúc bằng cờ END_STREAM. Test cần kiểm tra:

- Pseudo-header bắt buộc như :method, :scheme, :authority và :path phù hợp với loại request.
- Header thông thường được parse, chuẩn hóa và validate theo chính sách của ứng dụng.
- END_HEADERS và END_STREAM được diễn giải đúng.
- Payload được ghép đúng thứ tự khi có nhiều DATA frame.
- Stream không nhận thêm dữ liệu sau khi đã kết thúc.
- Dữ liệu của hai stream không bị trộn lẫn.

Có thể kiểm thử logic xử lý header bằng EmbeddedChannel mà không cần mở socket:

~~~java
final class HeaderCapture
        extends SimpleChannelInboundHandler<Http2HeadersFrame> {

    final List<String> requests = new ArrayList<>();

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Http2HeadersFrame frame) {
        String method = String.valueOf(frame.headers().method());
        String path = String.valueOf(frame.headers().path());
        requests.add(method + " " + path);
    }
}

HeaderCapture capture = new HeaderCapture();
EmbeddedChannel embedded = new EmbeddedChannel(capture);

DefaultHttp2Headers headers = new DefaultHttp2Headers();
headers.method("GET");
headers.scheme("https");
headers.authority("localhost");
headers.path("/health");

embedded.writeInbound(new DefaultHttp2HeadersFrame(headers, true));

assertEquals("GET /health", capture.requests.get(0));
embedded.finishAndReleaseAll();
~~~

Test này xác minh handler nhận và đọc Http2HeadersFrame đúng cách. Nó không kiểm tra HTTP/2 connection preface, SETTINGS, HPACK, flow control hay TLS; các phần đó cần codec và integration test tương ứng.

### 4.3 Kiểm tra nhiều stream trên cùng connection

Dùng Http2MultiplexHandler để tách mỗi stream thành một child channel. Phía client có thể mở stream bằng Http2StreamChannelBootstrap sau khi parent channel đã có Http2FrameCodec và Http2MultiplexHandler:

~~~java
Http2StreamChannel stream = new Http2StreamChannelBootstrap(connection)
    .handler(new ChannelInitializer<Http2StreamChannel>() {
        @Override
        protected void initChannel(Http2StreamChannel streamChannel) {
            streamChannel.pipeline().addLast(responseHandler);
        }
    })
    .open()
    .sync()
    .getNow();

Http2Headers requestHeaders = new DefaultHttp2Headers()
    .method("GET")
    .scheme("https")
    .authority("localhost")
    .path("/health");

stream.writeAndFlush(
    new DefaultHttp2HeadersFrame(requestHeaders, true)
).sync();
~~~

Đây là phần gửi request trên một stream đã mở; connection là parent channel đã hoàn tất TLS/ALPN và cài đặt codec/multiplex handler. Trong test thực tế, responseHandler cần thu thập header và data frame, đồng thời báo kết quả cho test thread bằng Promise, CompletableFuture hoặc CountDownLatch.

Tạo ít nhất hai stream trên cùng parent connection và kiểm tra các tình huống sau:

1. Hai request đồng thời nhận đúng response tương ứng với từng stream.
2. Một stream bị reset không làm stream còn lại bị đóng.
3. Một stream kết thúc bằng END_STREAM không kết thúc parent connection.
4. Stream ID được quản lý đúng chiều và không bị tái sử dụng trái quy tắc.
5. Giới hạn số stream đồng thời được tôn trọng khi server gửi SETTINGS.

Đây là nhóm test quan trọng để phát hiện lỗi dùng chung mutable state giữa các stream. Trạng thái request, buffer tích lũy và timeout cần gắn với stream hoặc request tương ứng, không đặt trong một biến dùng chung không có đồng bộ.

### 4.4 Kiểm tra flow control và backpressure

HTTP/2 có flow control ở cả cấp connection và stream. Một peer không được gửi DATA vượt quá receive window hiện tại. Test nên mô phỏng consumer đọc chậm và xác minh:

- Ứng dụng không tích lũy vô hạn DATA frame trong bộ nhớ.
- Window update được phát ra theo tiến độ tiêu thụ dữ liệu.
- Một stream bị nghẽn không làm ứng dụng xử lý sai dữ liệu của stream khác.
- Khi ghi dữ liệu, ứng dụng theo dõi write promise và trạng thái writability thay vì giả định mọi lần ghi đã được gửi ngay.
- Khi hủy stream, buffer đang chờ được giải phóng và không tiếp tục tạo dữ liệu không cần thiết.

Có thể kiểm tra handler quản lý hàng đợi bằng EmbeddedChannel và buffer giả lập. Tuy nhiên, để xác minh tương tác thực giữa HTTP/2 flow control, SETTINGS và WINDOW_UPDATE, cần integration test với hai đầu HTTP/2 thật.

### 4.5 Kiểm tra lỗi stream và vòng đời connection

Bao gồm các trường hợp:

- Header sai định dạng hoặc vi phạm giới hạn kích thước.
- DATA frame vượt giới hạn payload mà ứng dụng cho phép.
- Stream bị reset bằng RST_STREAM.
- Server gửi GOAWAY khi bắt đầu shutdown.
- Client mở stream mới sau khi server đã thông báo ngừng nhận stream mới.
- Connection đóng khi còn stream đang hoạt động.
- Timeout hoặc lỗi handler ở một stream không làm rò rỉ child channel.

Kiểm tra riêng hành vi retry. Một request chỉ nên được retry khi semantics của request và trạng thái xử lý cho phép; không tự động retry mọi request sau GOAWAY hoặc lỗi kết nối, vì server có thể đã xử lý request trước khi connection bị ngắt.

## 5. Kiểm thử WebSocket

WebSocket bắt đầu bằng một handshake HTTP rồi chuyển sang trao đổi frame hai chiều. Test cần tách hai giai đoạn này để xác định lỗi nằm ở HTTP Upgrade hay ở xử lý frame.

### 5.1 Thiết lập pipeline server và client

Phía server thường dùng HttpServerCodec, HttpObjectAggregator và WebSocketServerProtocolHandler:

~~~java
pipeline.addLast(new HttpServerCodec());
pipeline.addLast(new HttpObjectAggregator(64 * 1024));
pipeline.addLast(new WebSocketServerProtocolHandler(
    "/ws",
    "chat.v1",
    true,
    64 * 1024
));
pipeline.addLast(new WebSocketFrameAggregator(64 * 1024));
pipeline.addLast(webSocketFrameHandler);
~~~

Ở đây /ws là endpoint, chat.v1 là subprotocol mà server chấp nhận và giới hạn frame được cấu hình theo chính sách của ứng dụng. Không nên đặt giới hạn quá lớn chỉ để test payload lớn; giới hạn phải phản ánh tài nguyên mà server sẵn sàng cấp cho một kết nối.

Phía client dùng handshaker và WebSocketClientProtocolHandler sau HTTP codec:

~~~java
URI uri = URI.create("ws://127.0.0.1:" + port + "/ws");

WebSocketClientHandshaker handshaker =
    WebSocketClientHandshakerFactory.newHandshaker(
        uri,
        WebSocketVersion.V13,
        "chat.v1",
        true,
        new DefaultHttpHeaders()
    );

pipeline.addLast(new HttpClientCodec());
pipeline.addLast(new HttpObjectAggregator(64 * 1024));
pipeline.addLast(new WebSocketClientProtocolHandler(handshaker));
pipeline.addLast(new WebSocketFrameAggregator(64 * 1024));
pipeline.addLast(webSocketFrameHandler);
~~~

Với endpoint bảo mật, dùng wss://, cài SslHandler trước HTTP codec và kiểm thử TLS/ALPN riêng. WebSocket truyền thống dùng HTTP/1.1 Upgrade nên test này cần xác nhận ALPN chọn http/1.1 nếu kết nối đi qua TLS.

### 5.2 Xác minh HTTP Upgrade và subprotocol

Một handshake hợp lệ cần xác minh:

- Request đến đúng path WebSocket.
- Server trả về trạng thái 101 Switching Protocols.
- Các header Upgrade và Connection phù hợp.
- Giá trị Sec-WebSocket-Accept được tính và kiểm tra đúng bởi client handshaker.
- Phiên bản WebSocket được hỗ trợ.
- Subprotocol được chọn nằm trong danh sách client đề nghị.
- Sau handshake, pipeline chuyển sang xử lý WebSocket frame và không tiếp tục diễn giải frame như HTTP message thông thường.

Kiểm thử handshake thất bại với path không hợp lệ, phiên bản không hỗ trợ, header thiếu hoặc sai, và subprotocol không tương thích. Xác minh client không đánh dấu kết nối là WebSocket đã sẵn sàng khi server chưa hoàn tất handshake.

### 5.3 Kiểm tra frame và message

WebSocket chia dữ liệu thành frame. Một message có thể nằm trong một frame hoặc nhiều frame phân mảnh. Các ca kiểm thử nên bao gồm:

| Loại frame hoặc tình huống | Hành vi cần xác minh |
|---|---|
| Text frame | Nội dung UTF-8 được giải mã đúng; dữ liệu tiếng Việt không bị hỏng |
| Binary frame | Byte được giữ nguyên, không bị chuyển đổi qua charset |
| Fragmented message | Frame đầu và continuation được ghép đúng thứ tự; message hoàn tất đúng lúc |
| Ping/Pong | Peer phản hồi Pong đúng payload theo giao thức |
| Close frame | Mã đóng và lý do đóng được xử lý; hai đầu hoàn tất quá trình đóng |
| Frame quá lớn | Kết nối hoặc message bị từ chối theo giới hạn đã cấu hình |
| Frame sai định dạng | Decoder từ chối dữ liệu không hợp lệ và giải phóng tài nguyên |
| Nhiều message liên tiếp | Không trộn payload hoặc trạng thái giữa các message |

Ví dụ kiểm thử một handler xử lý text frame bằng EmbeddedChannel:

~~~java
final class EchoTextHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            WebSocketFrame frame) {
        if (frame instanceof TextWebSocketFrame) {
            String text = ((TextWebSocketFrame) frame).text();
            ctx.writeAndFlush(new TextWebSocketFrame(text));
        }
    }
}

EmbeddedChannel embedded = new EmbeddedChannel(new EchoTextHandler());
embedded.writeInbound(new TextWebSocketFrame("Xin chào Netty"));

TextWebSocketFrame response = embedded.readOutbound();
assertEquals("Xin chào Netty", response.text());
ReferenceCountUtil.release(response);
embedded.finishAndReleaseAll();
~~~

Handler dùng SimpleChannelInboundHandler nên message inbound được tự giải phóng sau channelRead0. Frame outbound được lấy ra khỏi EmbeddedChannel cần được test giải phóng sau khi assertion hoàn tất. Trong ứng dụng thật, quyền sở hữu ByteBuf và frame phải tuân theo quy tắc reference counting của Netty.

EmbeddedChannel ở ví dụ chỉ kiểm tra logic echo. Để kiểm tra masking, decoder, fragmentation, handshake và Ping/Pong trên wire, dùng client và server WebSocket thật kết nối qua loopback.

### 5.4 Phân biệt WebSocket qua HTTP/1.1 và HTTP/2

WebSocket truyền thống dùng HTTP/1.1 Upgrade. WebSocket qua HTTP/2 dùng cơ chế Extended CONNECT theo RFC 8441, với pseudo-header :protocol và việc thương lượng khả năng tương ứng qua SETTINGS. Đây là hai đường thiết lập khác nhau.

Nếu hệ thống chỉ hỗ trợ WebSocket qua HTTP/1.1, hãy xác nhận ALPN chọn http/1.1 và kiểm thử Upgrade theo pipeline WebSocket tương ứng. Nếu hệ thống tuyên bố hỗ trợ WebSocket qua HTTP/2, hãy bổ sung test riêng cho Extended CONNECT, SETTINGS enable connect protocol, stream lifecycle và frame mapping của implementation đang dùng. Không suy ra rằng WebSocketServerProtocolHandler cho HTTP/1.1 Upgrade tự động hỗ trợ Extended CONNECT.

## 6. Tổ chức integration test có thể lặp lại

### 6.1 Chờ bằng sự kiện, không dùng sleep

Không dùng Thread.sleep để đoán thời điểm handshake hoặc response hoàn tất. Dùng Netty Future, Promise, CompletableFuture hoặc CountDownLatch có timeout:

~~~java
assertTrue(responseLatch.await(5, TimeUnit.SECONDS));
assertEquals(expectedBody, actualBody.get());
~~~

Mỗi test cần có timeout hữu hạn. Khi timeout, ghi nhận trạng thái channel, exception gần nhất và bước giao thức chưa hoàn tất để việc chẩn đoán có ích.

### 6.2 Không chặn EventLoop

Các thao tác sync, await, get hoặc chờ latch thuộc về test thread. Handler chạy trên EventLoop nên chỉ thực hiện công việc ngắn, không chờ I/O đồng bộ và không chờ một callback khác trên cùng EventLoop. Nếu handler cần xử lý công việc tốn thời gian, chuyển sang executor phù hợp rồi quay lại EventLoop để cập nhật pipeline khi cần.

### 6.3 Đóng channel và EventLoopGroup

Mỗi test phải đóng client channel, server channel và các EventLoopGroup mà test tạo ra. Dùng try/finally để cleanup vẫn chạy khi assertion thất bại:

~~~java
try {
    // Mở kết nối, chờ handshake và thực hiện assertion.
} finally {
    if (clientChannel != null) {
        clientChannel.close().syncUninterruptibly();
    }
    if (serverChannel != null) {
        serverChannel.close().syncUninterruptibly();
    }
    clientGroup.shutdownGracefully().syncUninterruptibly();
    workerGroup.shutdownGracefully().syncUninterruptibly();
    bossGroup.shutdownGracefully().syncUninterruptibly();
}
~~~

Đoạn cleanup phải chạy trên test thread, không chạy từ handler trên EventLoop. Nếu một group được chia sẻ giữa nhiều test, chỉ component sở hữu group mới được shutdown group đó.

Ngoài channel, kiểm tra mọi buffer, frame, timer, scheduled task và listener mà test tự tạo. Với message reference-counted, xác định rõ bên nào retain và bên nào release. Có thể dùng leak detector ở mức phù hợp trong CI hoặc một nhóm test chuyên phát hiện rò rỉ; không dựa vào việc GC chạy để chứng minh buffer đã được giải phóng.

### 6.4 Giữ test độc lập

- Dùng cổng động và fixture riêng cho từng test.
- Không phụ thuộc thứ tự chạy test hoặc dữ liệu còn sót từ test trước.
- Không chia sẻ mutable state giữa các connection nếu không có cơ chế đồng bộ rõ ràng.
- Đặt timeout cho connect, handshake, response và close.
- Khi test chạy song song, không chia sẻ cùng một server channel hoặc chứng chỉ tạm có thể bị test khác xóa.
- Dùng cùng cấu hình TLS và giao thức với môi trường triển khai, trừ những khác biệt được khai báo rõ trong test.

## 7. Ma trận kiểm thử đề xuất

Ma trận dưới đây có thể dùng làm điểm khởi đầu cho một module Netty cung cấp TLS, HTTP/2 và WebSocket:

| Nhóm | Ca kiểm thử tiêu biểu | Mức kiểm thử |
|---|---|---|
| TLS | Handshake thành công, phiên bản TLS, cipher, chứng chỉ và hostname | Loopback integration |
| TLS âm | CA sai, hostname sai, chứng chỉ hết hạn, mTLS thiếu client cert | Loopback integration |
| ALPN | Chọn h2, chọn http/1.1, không có giao thức chung | Loopback integration |
| HTTP/2 | Header, DATA, END_STREAM, nhiều stream đồng thời | EmbeddedChannel và loopback |
| HTTP/2 flow control | Consumer chậm, WINDOW_UPDATE, giới hạn hàng đợi | Loopback integration |
| HTTP/2 lifecycle | RST_STREAM, GOAWAY, connection close, retry policy | Loopback integration |
| WebSocket handshake | HTTP 101, path, version, subprotocol và handshake lỗi | Loopback integration |
| WebSocket frame | Text, binary, fragmentation, Ping/Pong, Close | EmbeddedChannel và loopback |
| WebSocket giới hạn | Frame quá lớn, frame lỗi, message liên tiếp | EmbeddedChannel và loopback |
| Vận hành | Timeout, đóng channel, EventLoop shutdown, reference counting | Cả unit và integration |

Không nhất thiết mọi thay đổi đều phải chạy toàn bộ ma trận interoperability. Unit test handler có thể chạy nhanh ở mỗi lần build; integration test TLS/HTTP2/WebSocket nên chạy trong CI; interoperability và kiểm thử tải có thể chạy theo lịch hoặc trước các mốc phát hành phù hợp.

## 8. Lỗi kiểm thử thường gặp

**Chỉ kiểm tra TCP connect.** Kết nối socket thành công chưa chứng minh TLS hoặc giao thức ứng dụng đã sẵn sàng. Hãy đợi handshake và xác minh protocol đã chọn.

**Dùng trust-all trong test thành công.** Cấu hình đó khiến test không phát hiện CA hoặc chứng chỉ server sai. Dùng CA kiểm thử được tin cậy rõ ràng và bổ sung test âm.

**Bỏ qua hostname verification.** Một chứng chỉ có chuỗi tin cậy hợp lệ vẫn có thể được cấp cho hostname khác. Kiểm tra SAN với hostname client thực sự sử dụng.

**Dùng EmbeddedChannel để kết luận ALPN hoạt động.** EmbeddedChannel không tạo một cuộc TLS negotiation giữa hai peer. Dùng loopback socket để kiểm tra TLS và ALPN.

**Kiểm tra HTTP/2 như HTTP/1.1.** HTTP/2 dùng frame nhị phân, pseudo-header và nhiều stream trên một connection. Không gửi raw HTTP/1.1 request rồi coi đó là test HTTP/2.

**Gộp trạng thái của nhiều stream.** Một connection có thể mang nhiều request cùng lúc. Trạng thái và buffer cần được quản lý theo stream để tránh response sai hoặc rò rỉ dữ liệu.

**Chỉ test WebSocket frame mà bỏ qua Upgrade.** Handler có thể xử lý frame đúng nhưng handshake vẫn sai path, sai subprotocol hoặc sai header. Kiểm tra cả giai đoạn HTTP Upgrade.

**Coi WebSocket HTTP/1.1 và WebSocket HTTP/2 là một.** Extended CONNECT có quy tắc thương lượng và vòng đời stream riêng. Chỉ kiểm thử RFC 8441 khi sản phẩm thực sự hỗ trợ đường đó.

**Chờ bằng sleep hoặc chặn EventLoop.** Các test như vậy dễ chập chờn và có thể tự tạo deadlock. Chờ future hoặc latch trên test thread với timeout.

**Bỏ quên reference counting và cleanup.** Một test có thể pass assertion nhưng để lại channel, EventLoop hoặc ByteBuf. Luôn đóng tài nguyên và giải phóng message mà test sở hữu.

## 9. Bài tập thực hành

1. Tạo server TLS loopback dùng CA kiểm thử. Viết một test handshake thành công và một test từ chối chứng chỉ không được tin cậy.
2. Bật ALPN cho h2 và http/1.1. Xác minh client HTTP/2 nhận h2, client WebSocket truyền thống nhận http/1.1, và trường hợp không có protocol chung không khởi tạo nhầm pipeline.
3. Cài Http2FrameCodec cùng Http2MultiplexHandler. Mở hai stream đồng thời, gửi hai request khác nhau và chứng minh response không bị trộn.
4. Tạo test HTTP/2 với consumer đọc chậm. Quan sát flow control, hàng đợi outbound và cách ứng dụng phản ứng khi stream bị reset.
5. Dựng WebSocket server tại /ws. Kiểm thử handshake thành công, sai path, subprotocol không phù hợp, text frame, fragmented message và close handshake.
6. Bổ sung timeout và cleanup cho toàn bộ integration test. Chạy test lặp lại và chạy song song để phát hiện phụ thuộc cổng hoặc trạng thái dùng chung.

Sau khi hoàn thành, có thể giải thích rõ mỗi assertion bảo vệ hợp đồng nào: TLS bảo vệ danh tính và phiên mã hóa, ALPN chọn giao thức ứng dụng, HTTP/2 bảo vệ cách multiplex stream và flow control, còn WebSocket bảo vệ handshake cùng vòng đời message hai chiều. Bộ test tốt phải kiểm tra cả trường hợp hợp lệ, trường hợp bị từ chối và quá trình đóng tài nguyên sau mỗi tình huống.
