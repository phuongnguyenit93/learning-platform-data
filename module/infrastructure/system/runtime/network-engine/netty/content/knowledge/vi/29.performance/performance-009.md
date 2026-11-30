# Ảnh hưởng của TLS, compression và serialization đến hiệu năng Netty

## 1. Vì sao ba thành phần này quyết định hiệu năng?

Trong một ứng dụng client/server bất đồng bộ viết bằng Netty, đọc và ghi socket thường không phải chi phí duy nhất. Trước khi dữ liệu ứng dụng đến mạng, hệ thống có thể phải **serialization** (chuyển đối tượng thành byte), **compression** (nén), và **TLS** (mã hóa). Bên nhận thực hiện các bước tương ứng theo chiều ngược lại. Mỗi bước thay đổi đồng thời ba đại lượng: lượng CPU cần dùng, số byte truyền qua mạng và độ trễ xử lý một thông điệp.

Netty cung cấp **EventLoop**, **Channel**, **ChannelPipeline**, **ByteBuf** và các handler để ghép các bước đó vào luồng I/O. Ưu điểm của mô hình bất đồng bộ chỉ phát huy khi một handler không chiếm EventLoop quá lâu. Một bộ nén cho tỉ lệ tiết kiệm byte rất tốt vẫn có thể làm giảm throughput nếu nó tiêu tốn CPU và khiến các Channel khác phải chờ trên cùng EventLoop.

Sau bài này, người học có thể:

- Giải thích chi phí bắt tay TLS, mã hóa/giải mã TLS, nén/giải nén và serialization/deserialization.
- Sắp xếp đúng TLS, framing, compression và serialization trong pipeline inbound/outbound của Netty.
- Chọn điều kiện bật nén, giới hạn kích thước thông điệp và tránh giải nén không kiểm soát.
- Đọc được các chỉ số throughput, p95/p99 latency, CPU, bytes on wire, allocation và áp lực EventLoop để xác định nút thắt.
- Thiết kế thí nghiệm so sánh các cấu hình mà vẫn giữ đúng yêu cầu bảo mật và tính toàn vẹn dữ liệu.

## 2. Mô hình chi phí và thứ tự xử lý

Một giao thức TCP có thể truyền thông điệp theo cấu trúc sau:

~~~text
Gửi từ ứng dụng:
    Object
      -> Serialize
      -> Compress (nếu bật)
      -> Gắn frame/length
      -> TLS encrypt
      -> TCP socket

Nhận tại ứng dụng:
    TCP socket
      -> TLS decrypt
      -> Tách frame/length
      -> Decompress (nếu có)
      -> Deserialize
      -> Object
~~~

**Framing** xác định ranh giới thông điệp vì TCP là luồng byte, không bảo toàn ranh giới giữa những lần ghi. Ví dụ, bốn byte đầu có thể mã hóa độ dài của payload được truyền ngay sau đó. Nếu payload là dữ liệu đã nén, phải tính độ dài từ **payload sau nén**. Người nhận cần xác nhận frame hợp lệ trước khi tiếp tục giải nén.

Trong Netty, sự kiện **inbound** thường đi từ đầu đến cuối pipeline; các lời gọi **outbound** được truyền theo chiều ngược lại. Với handler được đặt theo thứ tự sau:

~~~text
Đầu pipeline                                            Cuối pipeline
    TLS -> FrameDecoder -> FrameEncoder -> Decompressor
        -> Compressor -> Deserializer/Serializer -> BusinessHandler
~~~

Luồng inbound đi qua TLS, FrameDecoder, Decompressor, Deserializer rồi đến ứng dụng. Luồng outbound bắt đầu từ BusinessHandler, qua Serializer, Compressor, FrameEncoder và cuối cùng đến TLS. Các handler encoder/decoder có thể là hai handler riêng, nhưng thứ tự logic phải được giữ đúng. **Không nén ciphertext sau TLS**: dữ liệu đã mã hóa thường có entropy cao nên hầu như không còn lợi ích nén.

Có thể tư duy gần đúng cho một request như sau:

\[
T_{\mathrm{request}} \approx T_{\mathrm{queue}} + T_{\mathrm{serialize}} + T_{\mathrm{compress}}
+ T_{\mathrm{encrypt}} + T_{\mathrm{network}} + T_{\mathrm{decrypt}}
+ T_{\mathrm{decompress}} + T_{\mathrm{deserialize}} + T_{\mathrm{business}}
\]

Đây là mô hình để tìm nguồn chi phí, không phải công thức dự báo chính xác: các bước có thể pipeline/chồng lấp, thời gian mạng chịu tác động của RTT, TCP, congestion và số lần flush. Khi hệ thống sát ngưỡng tải, **thời gian chờ trong hàng đợi** có thể tăng nhanh hơn thời gian xử lý từng bước, đặc biệt ở p99.

Về throughput, hãy quan sát đồng thời hai giới hạn: khả năng xử lý CPU cho mỗi thông điệp và khả năng truyền byte trên đường mạng. Giảm byte không đảm bảo tăng số request/giây nếu CPU hoặc EventLoop trở thành nút thắt mới.

## 3. TLS: bảo mật trên đường truyền có những chi phí nào?

### 3.1. Phân biệt handshake và truyền dữ liệu ổn định

**TLS handshake** thực hiện thương lượng phiên bản, bộ mã, xác thực bằng chứng chỉ và thiết lập khóa. Chi phí thường thấy là:

- Số vòng trao đổi qua mạng và thời gian xác minh chứng chỉ; tác động đáng kể ở kết nối ngắn hoặc có RTT lớn.
- Công việc mật mã khóa công khai trong quá trình thiết lập phiên; nổi bật khi số kết nối mới mỗi giây tăng mạnh.
- Tài nguyên cho trạng thái phiên, timeout và các handshake đang chờ hoàn tất.

Khi handshake xong, TLS dùng **mật mã đối xứng được xác thực** để bảo vệ dữ liệu ứng dụng. Việc encrypt/decrypt xảy ra trên từng TLS record, tiêu tốn CPU và thêm một lượng overhead vào dữ liệu truyền (header, tag xác thực và có thể có padding). Không nên gán một con số overhead cố định cho mọi cấu hình vì còn phụ thuộc phiên bản TLS và cách chia record.

Các tình huống cần phân biệt khi đo:

| Tình huống | Thành phần thường nổi bật | Chỉ số nên xem |
|---|---|---|
| Mỗi request mở một kết nối mới | Handshake, RTT, CPU thiết lập phiên | Connection/s, thời gian handshake, tỉ lệ lỗi |
| Kết nối giữ lâu, gửi nhiều request | Encrypt/decrypt, CPU trên từng byte | MiB/s, CPU, p95/p99, byte/record |
| Rất nhiều payload nhỏ | Overhead record, flush và thao tác handler | Record/request, syscall, p99 |
| Payload lớn liên tục | Băng thông, mật mã đối xứng, bộ nhớ đệm | Băng thông, CPU, direct memory |
| Kết nối chậm hoặc peer ngừng đọc | Hàng đợi outbound, bộ nhớ, backpressure | Pending outbound bytes, isWritable |

TLS 1.3 thường giúp đơn giản hóa handshake và có thể giảm số lượt trao đổi so với TLS 1.2 ở những trường hợp thích hợp. **Session resumption** có thể giảm chi phí tạo kết nối lại, nhưng hiệu quả thực tế phụ thuộc client, server, cấu hình và khả năng tái sử dụng phiên. Cơ chế 0-RTT (nếu được hỗ trợ) còn có rủi ro **replay**; không cho phép thao tác không idempotent dựa vào giả định rằng early data chỉ được xử lý một lần.

### 3.2. SslHandler và lựa chọn SSL provider

Netty dùng **SslHandler** để xử lý TLS trong pipeline. SslHandler tạo TLS record khi ghi outbound và giải mã record khi nhận inbound. Tùy môi trường và phiên bản thư viện, Netty có thể sử dụng provider JDK hoặc provider native OpenSSL/BoringSSL tương thích qua các thư viện hỗ trợ.

Không có provider nào luôn nhanh hơn trong mọi workload. Cần đo trên đúng CPU, JDK, cipher suite, kích thước record, phiên bản Netty và dependency native được triển khai. Khi dùng provider native, cần kiểm soát vòng đời dependency và khả năng triển khai nhất quán trên các máy.

Ví dụ dưới đây là **server echo tối giản có TLS và length-field framing**. Nó chỉ gửi lại byte của payload, chưa thực hiện nén hay serialization; nhờ vậy có thể dùng làm baseline để đo chi phí TLS.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.OpenSsl;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.ReferenceCountUtil;
import java.io.File;

public final class TlsFramedEchoServer {
    private static final int MAX_PAYLOAD = 1024 * 1024; // 1 MiB

    public static void main(String[] args) throws Exception {
        // Dùng certificate và private key thật được cấp phát cho môi trường.
        SslContext tlsContext = SslContextBuilder
                .forServer(new File("server.crt"), new File("server.key"))
                .sslProvider(OpenSsl.isAvailable()
                        ? SslProvider.OPENSSL : SslProvider.JDK)
                .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ChannelPipeline p = ch.pipeline();

                            SslHandler ssl = tlsContext.newHandler(ch.alloc());
                            ssl.setHandshakeTimeoutMillis(10_000);
                            p.addLast("tls", ssl);

                            p.addLast("frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            MAX_PAYLOAD + 4, 0, 4, 0, 4));
                            p.addLast("frameEncoder",
                                    new LengthFieldPrepender(4));

                            p.addLast("echo",
                                    new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf payload) {
                                    // Handler sẽ auto-release payload.
                                    // retain() chuyển quyền dùng bản tham chiếu
                                    // sang thao tác ghi outbound.
                                    ctx.writeAndFlush(payload.retain());
                                }

                                @Override
                                public void userEventTriggered(
                                        ChannelHandlerContext ctx,
                                        Object event) throws Exception {
                                    if (event instanceof
                                            SslHandshakeCompletionEvent) {
                                        SslHandshakeCompletionEvent done =
                                                (SslHandshakeCompletionEvent)
                                                        event;
                                        if (!done.isSuccess()) {
                                            ctx.close();
                                            return;
                                        }
                                    }
                                    super.userEventTriggered(ctx, event);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    ctx.close();
                                }
                            });
                        }
                    })
                    .bind(8443).sync().channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
            // Context native có thể dùng reference counting.
            ReferenceCountUtil.release(tlsContext);
        }
    }
}
~~~

Các điểm quan trọng của ví dụ:

1. **SslHandler đứng đầu pipeline**: dữ liệu vào được giải mã trước khi giải frame, dữ liệu ra được mã hóa sau khi gắn frame.
2. **LengthFieldBasedFrameDecoder** giới hạn frame gồm 4 byte độ dài và tối đa 1 MiB payload. Mốc này cần điều chỉnh theo giao thức thực tế.
3. **SslHandshakeCompletionEvent** cho phép theo dõi thành công/thất bại của handshake. Trong sản phẩm thật, nên ghi metric và phân loại nguyên nhân nhưng không log private key hoặc plaintext nhạy cảm.
4. **SimpleChannelInboundHandler** tự release thông điệp inbound sau callback. Lệnh **retain()** là cần thiết vì payload vẫn được sử dụng khi lời gọi ghi outbound hoàn thành bất đồng bộ.
5. Server phải có certificate/private key hợp lệ; phía client cần xác thực certificate và hostname. Không dùng cơ chế bỏ qua xác thực để tăng hiệu năng.

Để so sánh với cấu hình không TLS trong một môi trường thử nghiệm kiểm soát, bỏ riêng SslHandler và dùng cùng framing, payload, mức concurrency và máy chủ. Không dùng baseline plaintext làm cấu hình sản xuất khi yêu cầu bảo mật đòi TLS.

### 3.3. Tối ưu TLS đúng chỗ

- **Tái sử dụng kết nối** khi phù hợp với giao thức để phân bổ chi phí handshake lên nhiều request; đo thêm trường hợp reconnect để tránh bỏ sót tải thực.
- **Giữ phiên bản TLS và cipher suite an toàn** theo chính sách hệ thống. Không hạ cấp bảo mật chỉ để đổi lấy benchmark đẹp hơn.
- **Kiểm soát số handshake đồng thời**, handshake timeout và giới hạn kết nối để tránh tài nguyên bị chiếm vô hạn.
- **Tránh tạo quá nhiều write/flush nhỏ** nếu có thể gom dữ liệu mà vẫn đáp ứng mục tiêu latency. Gộp quá mức cũng gây chậm thông điệp nhỏ, vì vậy đo cả p99.
- **Giám sát ALPN khi dùng giao thức có negotiation**; cấu hình TLS phải phù hợp giao thức ứng dụng.
- **Đo memory và CPU** khi dùng direct ByteBuf, pooled allocator và native SSL; phát hiện leak hoặc giữ buffer quá lâu quan trọng hơn chênh lệch vi mô của một thuật toán.

## 4. Compression: giảm byte nhưng tăng xử lý

### 4.1. Lợi ích phụ thuộc dữ liệu và băng thông

Compression có ích khi phần byte tiết kiệm trên đường truyền lớn hơn chi phí encode/decode, allocation và queueing thêm vào. JSON với các khóa lặp lại hoặc nội dung văn bản dài thường dễ nén hơn dữ liệu đã nén sẵn như JPEG, ZIP hoặc payload có entropy cao. Thông điệp quá nhỏ đôi khi còn **to hơn sau nén** vì metadata và overhead của định dạng nén.

Đối với một payload, có thể tính:

\[
R_{\mathrm{compressed}} =
\frac{\mathrm{compressedBytes}}{\mathrm{originalBytes}}
\]

R càng nhỏ thì càng tiết kiệm byte; tuy nhiên cần đo **thời gian nén và giải nén**, không chỉ nhìn tỉ số. Ví dụ minh họa: payload 64 KiB sau nén còn 16 KiB giúp giảm khoảng 48 KiB cần truyền; nếu CPU dành cho codec làm chậm EventLoop hoặc mạng vốn rất nhanh, độ trễ tổng thể vẫn có thể tăng.

| Cách xử lý | Mạng hạn chế băng thông | Mạng nhanh, CPU đang bận | Payload nhỏ |
|---|---|---|---|
| Không nén | Có thể tốn nhiều byte | Ít chi phí CPU | Thường là baseline tốt |
| Nén mức nhẹ | Thường đáng thử | Có thể vẫn có lợi | Chỉ bật khi vượt ngưỡng |
| Nén mức mạnh | Giảm thêm byte nếu dữ liệu thích hợp | Dễ tăng queueing/CPU | Thường không phù hợp |

Các thuật toán như gzip/DEFLATE, LZ4 hoặc Zstandard có đánh đổi khác nhau về tốc độ, ratio, memory và mức hỗ trợ thư viện. Hãy chọn thuật toán dựa trên benchmark thực tế và khả năng tương thích hai đầu kết nối, không dựa vào một thứ hạng chung.

### 4.2. Đặt compression ở đâu trong Netty pipeline?

Compression **ở tầng ứng dụng** nên chạy sau serialization và trước TLS ở chiều gửi. Ở chiều nhận, TLS và framing chạy trước decompression; deserialization chỉ chạy sau khi payload đã được khôi phục hợp lệ.

Một giao thức đơn giản có thể định nghĩa:

~~~text
4 byte  frameLength        -- số byte tính từ version đến hết payload
1 byte  version
1 byte  flags              -- bit 0: payload đã được nén
4 byte  uncompressedLength -- độ dài dự kiến sau giải nén
N byte  payload            -- raw hoặc compressed bytes
~~~

Các bất biến phải có:

- **frameLength** nằm trong giới hạn kích thước frame được phép nhận.
- **uncompressedLength** nằm trong giới hạn kích thước plaintext ứng dụng, không phụ thuộc frameLength nhỏ đến đâu.
- Khi không nén, số byte payload phải khớp uncompressedLength.
- Khi có nén, giải nén phải bị chặn ở giới hạn byte đầu ra thực tế, kể cả khi header khai báo gian dối.
- Version, flags, codec và định dạng thông điệp phải được hai đầu kết nối thống nhất; trường hợp không hỗ trợ phải bị từ chối rõ ràng.

**Zip bomb/decompression bomb** là tình huống đầu vào rất nhỏ tạo đầu ra cực lớn hoặc yêu cầu lượng CPU bất thường. Giới hạn độ dài frame **không** bảo vệ được khỏi việc giải nén thành hàng trăm MiB. Vì vậy decoder cần áp đặt giới hạn byte đã giải nén trong quá trình streaming, không chỉ kiểm tra sau khi toàn bộ kết quả đã được cấp phát.

Ví dụ một chính sách khởi điểm, cần hiệu chỉnh theo tải thực:

~~~text
MAX_WIRE_FRAME      = 1 MiB
MAX_DECODED_MESSAGE = 4 MiB
COMPRESS_THRESHOLD  = 2 KiB

if message_size < COMPRESS_THRESHOLD:
    send_raw()
else:
    compressed = compress(message)
    if compressed_size < original_size * 0.90:
        send_compressed()
    else:
        send_raw()
~~~

Đây là **pseudocode về chính sách**. Để tránh nén thử rồi bỏ kết quả gây chi phí CPU vô ích, có thể ra quyết định theo loại dữ liệu, đặc tính payload quan sát được hoặc ngưỡng đã benchmark. Hai bên cần biểu diễn bit compression rõ ràng, và không được tự đoán định dạng bằng cách thử nhiều decoder tùy tiện.

Lưu ý về codec streaming: nếu dùng bộ nén tạo **một luồng nén liên tục trên nhiều lần write**, không thể mặc nhiên coi mỗi chunk đã nén là một thông điệp ứng dụng độc lập. Cần thiết kế framing tương ứng hoặc dùng codec nén **độc lập cho mỗi thông điệp**. Ghép sai ranh giới sẽ dẫn đến decode không hoàn chỉnh, chờ dữ liệu vô hạn hoặc phát sinh lỗi giải nén.

### 4.3. Đừng chặn EventLoop vì nén

Phần lớn handler của một Channel chạy trên EventLoop được gán cho Channel đó. Một lệnh nén/giải nén payload lớn, synchronous, thực hiện trong **channelRead** hoặc **write** có thể chặn việc phục vụ nhiều Channel khác.

Khi profiling chứng minh phần codec là tác vụ CPU nặng, cân nhắc:

- Giới hạn kích thước payload và workload trên mỗi callback.
- Dùng codec nhanh hơn hoặc cấu hình mức nén thấp hơn.
- Tách xử lý CPU nặng sang executor có số thread và queue được giới hạn, rồi trả kết quả về pipeline theo đúng thứ tự của từng Channel.
- Tính thêm chi phí chuyển thread, bộ nhớ hàng đợi và yêu cầu giữ/release ByteBuf trong quá trình xử lý bất đồng bộ.

Netty hỗ trợ gắn handler với **DefaultEventExecutorGroup** dùng chung giữa các Channel. Chuyển task ra khỏi EventLoop không khiến CPU trở nên vô hạn: nếu hàng đợi executor phát triển, p99 và memory vẫn tăng. Cần cơ chế backpressure và chính sách xử lý khi quá tải.

**An toàn dữ liệu:** nén nội dung bí mật cùng dữ liệu do attacker kiểm soát trong một ngữ cảnh có thể gây rò rỉ thông tin qua độ dài bản mã (cùng họ rủi ro CRIME/BREACH). TLS không tự xóa được kênh rò rỉ độ dài này. Không nén chung các trường nhạy cảm với đầu vào không tin cậy theo cách giúp attacker quan sát và lặp lại phép thử. TLS-level compression thường bị vô hiệu hóa; compression ứng dụng vẫn cần được thiết kế riêng về bảo mật.

## 5. Serialization: chọn cách biểu diễn và quản lý ByteBuf

### 5.1. Trade-off giữa JSON, binary schema và binary tự định nghĩa

Serialization ảnh hưởng đến **kích thước payload**, **CPU**, **số object được cấp phát**, **GC** và **độ tương thích schema**. Một payload có ít byte hơn có thể giảm chi phí compression và TLS, nhưng codec phức tạp hơn chưa chắc rút ngắn thời gian xử lý trên từng message.

| Định dạng | Điểm mạnh | Đánh đổi cần đo |
|---|---|---|
| JSON | Dễ đọc, phổ biến, dễ debug | Tên field lặp lại, parse văn bản, allocation |
| Protobuf/codec theo schema | Payload thường gọn, schema rõ, hỗ trợ tiến hóa giao thức | Phải quản lý schema, sinh mã, tương thích phiên bản |
| CBOR/MessagePack | Binary, không phải gửi toàn bộ cú pháp JSON | Hỗ trợ thư viện, allocation, quy ước schema |
| Binary tự định nghĩa | Kiểm soát chặt layout và trường byte | Dễ sai endianness, length, version, compatibility và validation |

“Binary luôn nhanh hơn JSON” là khẳng định quá rộng. Một codec JSON tối ưu với payload nhỏ có thể thắng một codec binary tạo nhiều object trung gian. Cần so sánh trên **cùng dữ liệu thực, cùng JDK, kích thước bản tin, phần trăm trường optional và tỷ lệ message nhỏ/lớn**.

Với Protobuf, hai đầu giao tiếp phải đồng ý về schema và chiến lược phát triển message. Có thể giữ một field number cho một ý nghĩa ổn định, không tái sử dụng tag đã loại bỏ, và kiểm thử cả phiên bản cũ/mới. Với binary tự định nghĩa, cần quy định rõ byte order, version, length, kiểu dữ liệu, giá trị null và chính sách xử lý field không hợp lệ.

### 5.2. ByteBuf giúp giảm copy nhưng đòi hỏi đúng vòng đời

Trong Netty, **ByteBuf** quản lý readerIndex, writerIndex và có thể dùng bộ nhớ heap/direct, pooled/unpooled. Khi đã có payload dạng ByteBuf, tránh biến đổi qua lại không cần thiết giữa ByteBuf, byte[], String và nhiều object trung gian.

Ví dụ một định dạng binary **cố định 16 byte** dành cho bản ghi đo đạc:

~~~text
8 byte timestampMillis (signed 64-bit, big-endian)
4 byte sensorId        (signed 32-bit, big-endian)
4 byte value           (signed 32-bit, big-endian)
~~~

Một phần serializer/decoder có thể viết như sau:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufAllocator;

final class SensorCodec {
    static ByteBuf encode(
            ByteBufAllocator allocator, long timestampMillis,
            int sensorId, int value) {
        ByteBuf out = allocator.buffer(16);
        out.writeLong(timestampMillis);
        out.writeInt(sensorId);
        out.writeInt(value);
        return out;
    }

    static SensorReading decode(ByteBuf frame) {
        if (frame.readableBytes() != 16) {
            throw new IllegalArgumentException("Unexpected payload length");
        }
        long timestamp = frame.readLong();
        int sensorId = frame.readInt();
        int value = frame.readInt();
        return new SensorReading(timestamp, sensorId, value);
    }

    static final class SensorReading {
        final long timestampMillis;
        final int sensorId;
        final int value;

        SensorReading(long timestampMillis, int sensorId, int value) {
            this.timestampMillis = timestampMillis;
            this.sensorId = sensorId;
            this.value = value;
        }
    }
}
~~~

Ví dụ này minh họa chi phí serialization rất nhỏ đối với schema cố định; giao thức thực cần thêm version, kiểm tra range và quy tắc tương thích. **SensorCodec.encode() trả về ByteBuf có reference count ban đầu là 1**. Bên gọi chịu trách nhiệm giao nó cho Netty outbound bằng **write/writeAndFlush** hoặc tự **release()** khi không sử dụng. Nếu lỗi xảy ra sau khi allocate và trước khi chuyển quyền sở hữu, phải giải phóng buffer đúng cách.

Khi dùng **ByteBuf.slice()**, **duplicate()**, **retainedSlice()** hoặc chuyền ByteBuf qua async executor, cần hiểu các view có thể chia sẻ vùng nhớ và reference count. Không giữ một slice vượt quá vòng đời của parent trừ khi đã giữ reference phù hợp. Tránh copy không cần thiết nhưng không đánh đổi lấy use-after-release hay leak. Quản lý pooled direct memory cũng là một phần của hiệu năng, không chỉ GC heap.

### 5.3. Serialization và compression tương tác ra sao?

- Cấu trúc JSON có field lặp lại thường nén tốt. Sau khi chuyển sang Protobuf, bản gốc đã nhỏ hơn nên **phần trăm tiết kiệm thêm từ gzip có thể giảm**.
- Một payload binary được tạo từ dữ liệu văn bản hoặc danh sách số lặp vẫn có thể nén tốt. Không kết luận “binary là không nén được”.
- Serializing thành một mảng byte lớn để nén có thể tăng peak memory; nếu giao thức cho phép, streaming hoặc phân mảnh hợp lý giúp kiểm soát footprint.
- Chuyển đổi định dạng có thể thay đổi thứ tự field, null/default, số nguyên hoặc kiểu timestamp. Cần kiểm thử tương đương dữ liệu sau vòng encode → decode, không chỉ kiểm tra tốc độ.
- Có thể tránh serialize trùng lặp với những message bất biến được gửi nhiều lần, nhưng phải xem xét tính nhất quán, ownership của ByteBuf và payload mang thông tin theo từng người dùng.

## 6. Chi phí tổ hợp và cách tìm nút thắt mới

Ba thành phần tương tác theo chiều dây chuyền:

1. **Serialization** quyết định số byte đầu vào và cấu trúc dữ liệu cho compressor.
2. **Compression** quyết định số byte plaintext TLS cần encrypt; đồng thời thêm CPU và có thể tăng allocation.
3. **TLS** quyết định cách dữ liệu đã frame hóa được bảo vệ và chia thành record gửi xuống socket.
4. **EventLoop và backpressure** quyết định bao nhiêu công việc có thể tiến hành đồng thời khi peer hoặc mạng chậm.

Ví dụ, khi đổi JSON sang Protobuf, tổng byte có thể giảm đáng kể. Nếu trước đó nén JSON rất tốt, lợi ích cộng thêm của gzip trên Protobuf có thể không đủ bù CPU. Ngược lại, khi băng thông đường truyền giới hạn, tiếp tục nén một payload Protobuf lớn vẫn có thể hợp lý. Vì vậy, phải benchmark **tổ hợp cấu hình**, không tối ưu từng bước hoàn toàn độc lập.

Bảng ma trận thí nghiệm tham khảo:

| ID | TLS | Compression | Serialization | Câu hỏi chính |
|---|---|---|---|---|
| A | Bật | Tắt | JSON | Baseline bảo mật trên đường truyền |
| B | Bật | Gzip mức nhẹ | JSON | Tiết kiệm byte có bù CPU không? |
| C | Bật | Tắt | Protobuf | Đổi schema có giảm CPU/byte không? |
| D | Bật | Gzip mức nhẹ | Protobuf | Nén thêm có còn đáng không? |
| E | Bật | Codec nén khác | Protobuf | Trade-off ratio/CPU có tốt hơn không? |
| F (lab) | Tắt | Tắt | JSON | Chỉ dùng để ước lượng overhead TLS trong lab |

Mỗi kết quả phải được gắn với kích thước bản tin, connection lifetime, CPU/JDK, provider TLS và cấu hình load. Không so sánh số request/giây giữa những lần chạy có tải, payload hoặc giới hạn phần cứng khác nhau rồi quy nguyên nhân cho codec.

## 7. Đo đạc hiệu năng có phương pháp

### 7.1. Chọn tải mô phỏng sát thực tế

Tạo nhiều phân bố payload như 128 B, 2 KiB, 64 KiB và 1 MiB; bổ sung dữ liệu gần thực tế: JSON lặp nhiều, binary khó nén, thông điệp chứa trường tùy chọn, request/response có kích thước khác nhau. Nếu hệ thống xử lý nhiều loại message, đo cả tổng thể và từng loại.

Chạy riêng:

- **Warm connections:** client tái sử dụng Channel và gửi nhiều request.
- **Cold connections:** client liên tục kết nối mới để phơi bày chi phí handshake.
- **Concurrency thấp và cao:** để phân biệt latency cơ bản với queueing khi tải gần ngưỡng.
- **Mạng có RTT/bandwidth khác nhau:** vì lợi ích nén trên LAN tốc độ cao có thể khác WAN.
- **Payload hỗn hợp:** tránh tối ưu một kích thước rồi gây suy thoái ở nhóm khác.

Giữ ổn định thời gian warm-up, thời gian đo, số client, cấu hình allocator, CPU limit, GC và network link. Dùng tốc độ gửi có kiểm soát, quan sát saturation; tránh chỉ tăng client đến khi server quá tải rồi lấy kết quả tùy ý.

### 7.2. Thu thập metric theo từng lớp

| Metric | Cách diễn giải |
|---|---|
| Throughput: req/s, msg/s, MiB/s | Hệ thống có xử lý được thêm việc thực tế không? |
| Latency p50, p95, p99 | Có xuất hiện đuôi trễ do hàng đợi, GC hay nén không? |
| CPU user/system, phân bổ CPU theo handler | CPU đang dành cho codec, TLS hay business logic? |
| Original bytes / encoded bytes / compressed bytes | Bước nào thực sự giúp giảm kích thước? |
| Bytes on wire | Kích thước thực qua mạng sau framing và TLS |
| Allocated bytes/message, GC pause, direct memory | Có tạo thêm mảng tạm, object hay giữ pooled buffer không? |
| Handshake count/s, duration, failures | Reconnect hoặc lỗi TLS có chi phối tải không? |
| Channel writability, pending outbound bytes | Peer chậm hoặc write queue đang làm tăng bộ nhớ? |
| EventLoop task lag / callback duration | Có handler chặn I/O quá lâu không? |
| Compression ratio và codec time theo kích thước | Nên bật codec cho nhóm thông điệp nào? |

Đừng nhầm kích thước ByteBuf ở **trước TLS** với **bytes on wire**. Muốn quan sát byte đã mã hóa, có thể đặt handler đếm byte ở phía socket của SslHandler hoặc dùng số liệu NIC/TCP, rồi phân biệt metric của từng tầng. Cần tính cả frame và TLS record, không chỉ payload ứng dụng.

Theo dõi thời gian encode, compress, encrypt và queueing qua instrumentation, profiler hoặc benchmark riêng cho codec. Một handler đo thời gian quá thường xuyên cũng tạo overhead; dùng lấy mẫu phù hợp và xác minh tác động của chính instrumentation.

### 7.3. Diễn giải một kết quả giả định

Giả sử sau khi bật gzip, bytes on wire giảm rõ rệt, CPU trên mỗi message tăng, throughput không đổi, còn p99 tăng mạnh khi concurrency cao. Dấu hiệu này cho thấy codec có thể đã đẩy hệ thống sang trạng thái CPU/queue-bound; cần xem CPU profile và EventLoop lag trước khi tăng mức nén thêm.

Nếu throughput tăng và p99 giảm trên đường truyền băng thông hạn chế, compression có thể thực sự giảm thời gian gửi đủ nhiều để bù chi phí xử lý. Nhưng nếu workload có dữ liệu nhạy cảm phản chiếu với dữ liệu do client kiểm soát, vẫn phải giải quyết rủi ro side channel trước khi bật nén trong sản phẩm.

Nếu latency tăng riêng trong cold connections nhưng warm connections gần như không đổi, ưu tiên điều tra TLS handshake, chứng chỉ, resumption và giới hạn accept/connections hơn là sửa serializer.

## 8. Backpressure, bộ nhớ và an toàn vận hành

Hiệu năng của hệ thống Netty chỉ ổn định khi tốc độ tạo dữ liệu được điều tiết theo khả năng xử lý và khả năng đọc của peer.

**Outbound:** một Channel có thể tích lũy nhiều ByteBuf trong hàng đợi khi phía bên kia đọc chậm. Theo dõi **Channel.isWritable()**, **channelWritabilityChanged** và **WriteBufferWaterMark**; ứng dụng nên tạm dừng, giảm hoặc giới hạn sản xuất message khi kênh không writable. Không dựa vào việc writeAndFlush trả về ngay để kết luận dữ liệu đã rời máy.

**Inbound:** kiểm soát **max frame length**, **max decoded length**, số message đồng thời, thời gian xử lý codec và giới hạn kết nối. Nếu cần offload CPU, giới hạn queue của executor và phản hồi rõ khi quá tải. Việc gửi yêu cầu vượt sức chịu đựng của decoder có thể khiến pooled buffer, heap và direct memory đều tăng.

**Reference counting:** luôn xác định ai sở hữu ByteBuf sau từng handler, đặc biệt khi xử lý bất đồng bộ hoặc dùng retain/slice. Kiểm tra leak khi profiling và khi load test; một workload nhanh trong vài phút vẫn có thể thất bại sau nhiều giờ nếu buffer bị giữ lại.

**Lỗi giao thức:** reject frame sai độ dài, compression flag không hỗ trợ, payload giải nén vượt giới hạn, dữ liệu serialization không hợp lệ và lỗi TLS handshake. Không retry vô hạn thông điệp lỗi. Log đủ thông tin để điều tra mà không ghi ra secret hoặc toàn bộ payload nhạy cảm.

## 9. Quy trình quyết định trong dự án thực tế

1. Xác định yêu cầu bảo mật và giao thức trước: TLS, certificate validation, schema/version, payload max và threat model là ràng buộc thiết kế.
2. Đo baseline **TLS bật + compression tắt + serialization hiện tại** với tải, payload, mạng và mức concurrency thực tế.
3. Tối ưu serialization nếu đang tạo quá nhiều byte hoặc allocation; kiểm tra encode/decode round-trip và version compatibility.
4. Thử compression theo **loại dữ liệu và kích thước**, bắt đầu với ngưỡng bật, kiểm tra ratio, codec time, p99 và độ an toàn khi nén dữ liệu nhạy cảm.
5. So sánh provider TLS, khả năng tái sử dụng kết nối và hành vi write/flush sau khi loại trừ nút thắt ứng dụng.
6. Chạy thử tải kéo dài với client chậm, reconnect, malformed frames, payload khó nén và trường hợp giải nén quá lớn.
7. Triển khai thay đổi theo từng bước, theo dõi CPU, p99, throughput, egress, handshake failures, writable state và direct memory để phát hiện regression.

Không nên chọn cấu hình chỉ bằng một kết quả benchmark cao nhất. Cấu hình phù hợp phải đạt yêu cầu bảo mật, độ trễ, throughput, ổn định bộ nhớ và khả năng vận hành trong trạng thái tải thật.

## 10. Bài thực hành

**Bài 1 — Đo ảnh hưởng TLS.** Dùng server echo TLS trong mục 3 và một client kiểm thử có xác thực certificate. Gửi cùng payload 2 KiB và 64 KiB trên kết nối dùng lâu; sau đó thử tạo nhiều kết nối ngắn. Ghi handshake duration, msg/s, p95/p99 và CPU. Giải thích vì sao tỷ trọng handshake khác nhau giữa hai loại tải.

**Bài 2 — Đặt ngưỡng nén.** Với dữ liệu JSON lặp, byte ngẫu nhiên và payload đã nén sẵn, đo gzip theo các cỡ 128 B, 2 KiB, 64 KiB. Ghi original bytes, compressed bytes, encode/decode time và allocated bytes/message. Chọn chính sách bật nén theo ngưỡng và loại thông điệp, rồi kiểm tra tác động đến p99 khi tăng concurrency.

**Bài 3 — Đổi định dạng.** Biểu diễn cùng bộ bản ghi bằng JSON và Protobuf hoặc binary codec cố định. So sánh kích thước byte, chi phí serialization, chi phí nén thêm và tỷ lệ allocation. Thử round-trip dữ liệu, version mismatch và input sai độ dài để bảo đảm kết quả hợp lệ.

**Bài 4 — Kiểm thử áp lực và an toàn.** Dùng client đọc chậm để quan sát outbound queue; gửi frame hợp lệ có payload nén khai báo kích thước giải nén cực lớn và frame sai độ dài. Xác nhận server từ chối dữ liệu trước khi cấp phát quá giới hạn, không rò rỉ ByteBuf, không chặn EventLoop quá lâu và vẫn phục vụ các Channel khác.

### Câu hỏi tự kiểm tra

1. Tại sao compression phải chạy **trước TLS encrypt** theo chiều gửi?
2. Vì sao nén JSON có thể đem lại lợi ích lớn nhưng nén Protobuf có thể không đáng CPU trong một số workload?
3. Tại sao chỉ kiểm tra maximum TCP frame size vẫn chưa ngăn được decompression bomb?
4. Khi p99 tăng dù bytes on wire giảm, cần đo metric nào để phân biệt nghẽn CPU, queueing và mạng?
5. Tại sao giữ đúng reference count của ByteBuf có thể quan trọng hơn một tối ưu serialization nhỏ?

**Kết luận kỹ thuật:** TLS mang lại bảo vệ đường truyền và chi phí handshake/crypto; compression đổi CPU để giảm byte; serialization quyết định cách dữ liệu được mã hóa và áp lực bộ nhớ. Trong Netty, quyết định hiệu năng phải dựa trên thứ tự pipeline đúng, EventLoop không bị chặn, backpressure hiệu quả và benchmark end-to-end với yêu cầu bảo mật được giữ nguyên.
