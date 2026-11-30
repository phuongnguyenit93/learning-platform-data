# Channel không nhận dữ liệu do autoRead, Pipeline hoặc decoder

Trong Netty, một kết nối đã mở chưa có nghĩa là ứng dụng đã nhận được dữ liệu. Dữ liệu đi qua nhiều chặng: transport đưa byte vào Channel, cơ chế đọc của Channel lấy byte từ socket, các inbound handler chuyển tiếp sự kiện trong Pipeline, decoder ghép và giải mã khung dữ liệu, rồi handler nghiệp vụ mới xử lý message. Sự cố ở bất kỳ chặng nào cũng có thể tạo cảm giác rằng Channel “không nhận dữ liệu”.

Khi điều tra, hãy xác định **byte đã vào Channel chưa**, **decoder đã tạo message chưa** và **handler nghiệp vụ có nhận đúng kiểu message không**. Ba câu hỏi này giúp khoanh vùng nhanh hơn việc chỉ thêm log ở handler cuối.

Bài học thuộc chương **Chẩn đoán sự cố** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module này hướng dẫn xây dựng client/server mạng bất đồng bộ với Netty, làm việc với EventLoop, Channel, Pipeline, codec và TCP/UDP; đồng thời rèn cách quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel mà không chặn EventLoop.

## 1. Phân biệt ba trạng thái thường bị nhầm lẫn

Một Channel có thể đang hoạt động nhưng chưa nhận byte nào. Sự kiện `channelActive` chỉ cho biết kết nối đã được thiết lập và Channel đã hoạt động; nó không chứng minh peer đã gửi dữ liệu. Tương tự, việc handler cuối không được gọi không chứng minh socket không có dữ liệu: decoder có thể đang chờ phần còn lại của một frame.

Hãy phân biệt ba trạng thái:

1. **Không có byte đi vào Pipeline:** kiểm tra kết nối, peer, cấu hình đọc và đúng Channel đang quan sát.
2. **Có ByteBuf nhưng không có message đã giải mã:** kiểm tra framing, decoder, kích thước frame và thứ tự handler.
3. **Có message nhưng handler nghiệp vụ không chạy:** kiểm tra kiểu message, vị trí handler, cách chuyển tiếp sự kiện và việc handler có được gắn vào đúng Channel con hay không.

Với TCP, đây là điểm đặc biệt quan trọng. TCP cung cấp một luồng byte có thứ tự, không bảo đảm một lần ghi tương ứng với một lần đọc. Một message có thể đến thành nhiều lần đọc, hoặc nhiều message có thể nằm trong cùng một lần đọc. Ranh giới message phải được xác định bởi giao thức ứng dụng và decoder.

## 2. Kiểm tra autoRead và yêu cầu đọc thủ công

Netty thường bật `ChannelOption.AUTO_READ` theo mặc định. Khi `autoRead` bật, Channel tự yêu cầu các lần đọc tiếp theo và inbound data được đưa vào Pipeline khi transport có dữ liệu.

Nếu ứng dụng đặt `AUTO_READ=false`, Netty không tự tiếp tục yêu cầu đọc. Ứng dụng phải chủ động gọi `read()` khi muốn nhận thêm dữ liệu. Đây là cơ chế thường dùng để tạo backpressure: tạm dừng đọc khi hàng đợi xử lý đã đầy, sau đó yêu cầu đọc lại khi có dung lượng.

Ví dụ cấu hình server tắt tự động đọc cho các kết nối client:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.AUTO_READ, false)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast("application", new InboundHandler());
        }
    });
~~~

Với cấu hình này, nếu handler không gọi `ctx.read()` hoặc ứng dụng không bật lại `autoRead`, Channel có thể không tiếp tục lấy dữ liệu từ socket. Cần kiểm tra cấu hình trên **Channel kết nối của client**, không chỉ Channel lắng nghe của server. `childOption` áp dụng cho các Channel được tạo khi server chấp nhận kết nối; `option` áp dụng cho Channel server đang lắng nghe.

Có thể ghi nhận trạng thái thực tế ngay trên Channel bị lỗi:

~~~java
ChannelConfig config = channel.config();

logger.info(
    "channelId={} active={} registered={} autoRead={} pipeline={}",
    channel.id(),
    channel.isActive(),
    channel.isRegistered(),
    config.isAutoRead(),
    channel.pipeline().names()
);
~~~

Nếu `autoRead=false`, hãy tìm nơi cấu hình và nơi phát lệnh đọc. Đừng chỉ nhìn cấu hình Bootstrap: mã ứng dụng có thể gọi `channel.config().setAutoRead(false)` sau khi kết nối đã hoạt động.

### Đọc thủ công có kiểm soát

Khi dùng manual read, ứng dụng cần yêu cầu lần đọc đầu tiên và quyết định khi nào yêu cầu lần tiếp theo. Ví dụ sau minh họa cấu trúc cơ bản; `hasCapacity()` là điều kiện do ứng dụng định nghĩa dựa trên dung lượng hàng đợi hoặc khả năng xử lý hiện tại.

~~~java
final class ManualReadHandler extends SimpleChannelInboundHandler<String> {

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        // Bắt đầu yêu cầu dữ liệu sau khi Channel hoạt động.
        ctx.read();
        ctx.fireChannelActive();
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String message) {
        // Xử lý nhanh hoặc chuyển message sang hàng đợi có giới hạn.
        enqueue(message);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        // Chỉ đọc tiếp khi ứng dụng còn khả năng nhận thêm dữ liệu.
        if (hasCapacity()) {
            ctx.read();
        }
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        logger.error("Inbound pipeline failed", cause);
        ctx.close();
    }
}
~~~

Trong thực tế, hãy đặt giới hạn cho hàng đợi và xác định rõ thời điểm dung lượng được giải phóng. Nếu xử lý message bất đồng bộ, không nên gọi `read()` liên tục chỉ vì callback nhận dữ liệu đã kết thúc; hãy đọc tiếp khi tác vụ phía sau thực sự có chỗ chứa. Nếu chuyển xử lý nặng sang executor khác, phải quản lý giới hạn hàng đợi và quyền sở hữu dữ liệu trước khi trả quyền điều khiển cho EventLoop.

Khi chuyển từ manual read về tự động đọc, có thể bật lại bằng `channel.config().setAutoRead(true)`. Tránh trộn nhiều cơ chế đọc mà không có quy tắc rõ ràng, vì việc vừa bật `autoRead` vừa gọi `read()` ở nhiều nơi làm luồng điều tiết khó dự đoán. Một lần đọc đang chờ có thể vẫn hoàn tất sau khi ứng dụng thay đổi cấu hình; `autoRead=false` điều khiển việc tự yêu cầu các lần đọc tiếp theo, không phải lệnh xóa dữ liệu đã đến.

## 3. Xác minh Pipeline và thứ tự inbound handler

Inbound event đi qua Pipeline theo thứ tự handler được thêm vào, từ đầu Pipeline về phía cuối. Vì vậy decoder phải nằm trước handler nghiệp vụ cần nhận kiểu dữ liệu mà decoder tạo ra.

Ví dụ giao thức văn bản kết thúc mỗi dòng bằng ký tự xuống dòng có thể dùng `LineBasedFrameDecoder` và `StringDecoder`:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast("lineFrame", new LineBasedFrameDecoder(8192))
        .addLast("utf8", new StringDecoder(CharsetUtil.UTF_8))
        .addLast("application", new SimpleChannelInboundHandler<String>() {
            @Override
            protected void channelRead0(
                    ChannelHandlerContext ctx, String line) {
                handleCommand(line);
            }
        });
}
~~~

Luồng inbound trong ví dụ là:

1. `LineBasedFrameDecoder` ghép byte và chờ dấu phân cách dòng để tạo frame.
2. `StringDecoder` chuyển ByteBuf của frame thành String UTF-8.
3. `SimpleChannelInboundHandler<String>` nhận String và gọi `channelRead0`.

Nếu peer chỉ gửi `PING` mà không gửi dấu kết thúc dòng, `LineBasedFrameDecoder` có thể tiếp tục giữ dữ liệu chờ phần còn lại. Handler String sẽ chưa được gọi dù byte đã vào Channel. Khi thử nghiệm, hãy gửi đúng định dạng giao thức, ví dụ `PING\n`, và xác nhận charset giữa hai phía thống nhất.

Với server, cũng cần kiểm tra handler được đăng ký ở đúng cấp. `ServerBootstrap.handler(...)` cấu hình Pipeline của Channel lắng nghe; `ServerBootstrap.childHandler(...)` cấu hình Pipeline của từng Channel client được chấp nhận. Đặt decoder hoặc handler nghiệp vụ ở Channel lắng nghe trong khi chờ dữ liệu từ socket client là một lỗi cấu hình phổ biến.

### Handler có thể chặn việc chuyển tiếp sự kiện

Một inbound handler trung gian kế thừa `ChannelInboundHandlerAdapter` phải gọi `ctx.fireChannelRead(msg)` nếu muốn chuyển message cho handler kế tiếp. Nếu handler chỉ ghi log rồi kết thúc phương thức, sự kiện sẽ dừng tại đó.

Ngược lại, `SimpleChannelInboundHandler<T>` thường tiêu thụ message khi kiểu dữ liệu khớp với `T`; phương thức `channelRead0` là điểm xử lý message đó. Nếu kiểu không khớp, message được chuyển tiếp. Vì thế, một handler khai báo `SimpleChannelInboundHandler<MyMessage>` sẽ không gọi `channelRead0` khi Pipeline vẫn đang đưa vào một `ByteBuf` chưa được decoder chuyển thành `MyMessage`.

Một probe để quan sát dữ liệu thô nên chuyển tiếp message nguyên vẹn:

~~~java
ch.pipeline().addFirst("rawProbe", new ChannelInboundHandlerAdapter() {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf buf = (ByteBuf) msg;
            logger.debug("raw inbound bytes={}", buf.readableBytes());
        }
        ctx.fireChannelRead(msg);
    }
});
~~~

Đặt probe trước decoder để biết byte đã đến đầu Pipeline hay chưa. Probe không được tự giải phóng ByteBuf, thay đổi reader index hoặc giữ tham chiếu qua thời điểm handler kết thúc nếu không có chiến lược retain/release rõ ràng. Nếu cần đọc nội dung để chẩn đoán, ưu tiên thao tác không làm thay đổi reader index; cũng không ghi payload nhạy cảm vào log.

## 4. Kiểm tra decoder và ranh giới frame

Decoder thường là nguyên nhân khi probe đã thấy ByteBuf nhưng handler nghiệp vụ không nhận message. Decoder phải hiểu chính xác định dạng mà peer gửi: dấu phân cách, độ dài header, độ dài payload, byte order, charset và giới hạn kích thước.

Với decoder dựa trên `ByteToMessageDecoder`, Netty có thể tích lũy byte qua nhiều lần đọc. Nếu chưa đủ một frame, decoder cần chờ thêm dữ liệu. Trong trường hợp đó, không có message nào được phát xuống handler phía sau. Đây là hành vi bình thường khi frame chưa hoàn chỉnh, không nhất thiết là lỗi đọc socket.

Các lỗi framing thường gặp gồm:

- **Thiếu delimiter:** decoder theo dòng chờ `\n` hoặc `\r\n`, trong khi peer không gửi dấu kết thúc.
- **Sai cách tính chiều dài:** length field biểu diễn độ dài payload nhưng decoder lại hiểu là tổng frame, hoặc ngược lại.
- **Sai offset hoặc độ dài header:** cấu hình `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment` hay `initialBytesToStrip` không khớp giao thức.
- **Giới hạn frame quá nhỏ:** frame hợp lệ bị từ chối khi vượt `maxFrameLength`.
- **Sai charset hoặc byte order:** dữ liệu có thể được đọc nhưng giải mã thành nội dung sai hoặc phát sinh exception.
- **Decoder không phát output:** logic `decode(...)` không thêm message vào danh sách output khi đã có đủ dữ liệu.

Khi viết decoder tùy chỉnh, chỉ tiêu thụ byte khi đã xác nhận có đủ một frame. Nếu dữ liệu chưa đầy đủ, giữ nguyên reader index để lần đọc sau có thể tiếp tục giải mã. Tránh vòng lặp decode không tiến triển: mỗi vòng phải tiêu thụ byte hoặc phát output, nếu không decoder có thể lặp vô ích hoặc bị Netty phát hiện lỗi.

Ví dụ, nếu giao thức dùng header độ dài 4 byte ở đầu frame và giá trị length chỉ biểu diễn số byte payload, cấu hình thường có dạng:

~~~java
new LengthFieldBasedFrameDecoder(
    1 << 20, // maxFrameLength
    0,       // lengthFieldOffset
    4,       // lengthFieldLength
    0,       // lengthAdjustment
    4        // initialBytesToStrip
);
~~~

Cấu hình trên giả định length field là số byte payload theo đúng quy ước của giao thức. Nếu length field biểu diễn tổng chiều dài frame bao gồm cả header, cần điều chỉnh `lengthAdjustment` cho phù hợp. Không sao chép cấu hình decoder từ một giao thức khác mà chưa kiểm tra công thức chiều dài.

Nếu Pipeline dùng TLS, `SslHandler` phải đứng trước decoder giao thức ở chiều inbound để dữ liệu được giải mã TLS trước khi decoder ứng dụng phân tích frame. Nếu probe được đặt trước `SslHandler`, dữ liệu quan sát được có thể là ciphertext; không thể dùng nó để kết luận frame ứng dụng sai định dạng.

Một decoder kiểu `ByteToMessageDecoder` có trạng thái tích lũy riêng và không nên được đánh dấu `@Sharable` hoặc dùng chung cho nhiều Channel. Mỗi Channel cần instance decoder riêng, trừ khi loại handler cụ thể được tài liệu Netty xác nhận là có thể chia sẻ an toàn.

## 5. Theo dõi exception và EventLoop

Decoder có thể ném `DecoderException` hoặc exception khác khi nhận frame sai định dạng. Hãy kiểm tra log tại `exceptionCaught` và giữ lại nguyên nhân gốc. Một handler bắt exception rồi bỏ qua có thể khiến kết nối tiếp tục ở trạng thái không còn đồng bộ với giao thức; chính sách tiếp tục, gửi lỗi hay đóng Channel phải dựa trên khả năng phục hồi của giao thức.

Các callback inbound chạy trên EventLoop gắn với Channel. Nếu handler thực hiện truy vấn đồng bộ chậm, chờ khóa, đọc file hoặc xử lý CPU kéo dài, EventLoop có thể không kịp xử lý các lần đọc tiếp theo. Khi đó dữ liệu có thể vẫn ở socket hoặc bị trì hoãn trước khi handler được gọi, tạo biểu hiện giống như mất dữ liệu.

Giữ callback trên EventLoop ngắn gọn. Chuyển công việc chặn hoặc tốn CPU sang executor phù hợp, giới hạn hàng đợi và bảo đảm thứ tự xử lý nếu giao thức yêu cầu. Khi chuyển ByteBuf sang luồng khác, phải xác định rõ ai sở hữu reference và ai chịu trách nhiệm release; không giữ ByteBuf sau callback nếu chưa retain đúng cách. Với `SimpleChannelInboundHandler`, message được tự động release sau `channelRead0` khi được chấp nhận, nên việc đưa ByteBuf sang tác vụ bất đồng bộ cần xử lý ownership đặc biệt cẩn thận.

## 6. Quy trình chẩn đoán theo từng điểm quan sát

Thực hiện các bước sau trên đúng Channel đang gặp sự cố:

1. **Xác nhận Channel:** ghi `channel.id()`, `isActive()`, `isRegistered()` và tên các handler trong `channel.pipeline().names()`. Với server, xác nhận đang kiểm tra Channel client được tạo từ `childHandler`.
2. **Kiểm tra chế độ đọc:** ghi `channel.config().isAutoRead()`. Nếu là `false`, tìm nơi gọi `read()` tiếp theo và xác nhận lệnh đọc đầu tiên đã được phát sau khi Channel active.
3. **Đặt probe trước decoder:** nếu không thấy ByteBuf, điều tra peer, kết nối, Channel được chọn và cơ chế đọc. Nếu thấy ByteBuf, chuyển sang kiểm tra framing.
4. **Kiểm tra decoder:** đối chiếu byte nhận được với đặc tả giao thức; kiểm tra delimiter, length field, giới hạn frame và charset. Xác định decoder đang chờ thêm byte hay đã ném exception.
5. **Kiểm tra handler sau decoder:** xác nhận decoder phát đúng kiểu dữ liệu mà handler nhận, đúng thứ tự Pipeline và không có handler trung gian nuốt sự kiện.
6. **Kiểm tra tải EventLoop:** xem thời gian xử lý callback, hàng đợi và các thao tác chặn. Nếu callback bị chặn, sửa điểm nghẽn trước khi kết luận transport mất dữ liệu.

Bảng sau giúp chọn điểm cần kiểm tra từ triệu chứng quan sát được:

| Triệu chứng | Nguyên nhân có khả năng | Cách xác minh |
|---|---|---|
| Channel active nhưng không thấy ByteBuf | Peer chưa gửi, đang kiểm tra sai Channel, hoặc `autoRead=false` mà chưa gọi `read()` | Kiểm tra peer, Channel ID, `isAutoRead()` và probe đầu Pipeline |
| Probe thấy ByteBuf nhưng handler cuối im lặng | Frame chưa đủ, thiếu delimiter hoặc sai cấu hình decoder | Ghi số byte, kiểm tra reader index và đối chiếu định dạng frame |
| Decoder phát message nhưng handler không chạy | Handler sai kiểu, sai thứ tự hoặc không nằm trên child Channel | Ghi kiểu message sau decoder và danh sách Pipeline |
| Có `DecoderException` | Frame sai định dạng, chiều dài không hợp lệ hoặc decoder tùy chỉnh có lỗi | Đọc stack trace và so sánh byte với đặc tả giao thức |
| Dữ liệu đến chậm, lúc có lúc không | EventLoop bị chặn hoặc backpressure giữ việc đọc | Đo thời gian callback, hàng đợi và thời điểm gọi `read()` |
| Chỉ lỗi khi chạy server nhiều kết nối | Dùng chung decoder có trạng thái hoặc cài handler nhầm ở server Channel | Kiểm tra vòng đời handler và cấu hình `childHandler` |

Không nên kết luận từ một log duy nhất ở handler nghiệp vụ. Hãy đặt các điểm quan sát theo thứ tự: trước decoder, sau decoder và tại handler cuối. Khi biết điểm đầu tiên không còn thấy sự kiện, phạm vi cần điều tra đã thu hẹp rõ ràng.

## 7. Ví dụ phân tích một lỗi thực tế

Giả sử client kết nối thành công đến server. Log cho thấy `channelActive` đã chạy, nhưng `SimpleChannelInboundHandler<String>.channelRead0()` không xuất hiện. Server dùng Pipeline:

~~~java
ch.pipeline()
    .addLast("line", new LineBasedFrameDecoder(4096))
    .addLast("string", new StringDecoder(CharsetUtil.UTF_8))
    .addLast("command", new CommandHandler());
~~~

Probe được đặt trước `line` và ghi nhận 4 byte. Client gửi đúng bốn byte ASCII `PING`, không có byte newline. Từ bằng chứng này có thể kết luận:

- Kết nối đã hoạt động.
- Byte đã được đọc và đi vào Pipeline.
- `LineBasedFrameDecoder` chưa nhận được dấu phân cách nên chưa phát frame.
- `StringDecoder` và `CommandHandler` chưa có message để xử lý.

Nếu giao thức quy định mỗi lệnh phải kết thúc bằng newline, sửa client để gửi `PING\n`. Nếu giao thức không dùng delimiter, thay decoder bằng decoder theo chiều dài hoặc một decoder phù hợp với framing thực tế. Không nên sửa handler cuối để xử lý ByteBuf trong khi hợp đồng của Pipeline quy định handler đó nhận String.

Một tình huống khác: probe không ghi nhận ByteBuf, đồng thời `channel.config().isAutoRead()` trả về `false`. Khi tìm cấu hình, thấy server đã đặt `childOption(ChannelOption.AUTO_READ, false)` để kiểm soát backpressure, nhưng handler không phát lệnh `ctx.read()` đầu tiên. Khi bổ sung lần đọc đầu và chỉ yêu cầu lần tiếp theo nếu hàng đợi còn dung lượng, dữ liệu bắt đầu đi vào Pipeline theo đúng nhịp điều tiết.

Hai tình huống có biểu hiện giống nhau ở handler cuối nhưng nằm ở hai chặng khác nhau. Probe byte thô và kiểm tra cấu hình đọc giúp phân biệt chúng.

## 8. Kiểm thử tái hiện bằng EmbeddedChannel

Có thể kiểm tra decoder độc lập với socket bằng `EmbeddedChannel`. Cách này hữu ích để xác nhận framing và kiểu message đầu ra trước khi điều tra kết nối thật.

Ví dụ với giao thức theo dòng:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LineBasedFrameDecoder(128),
    new StringDecoder(CharsetUtil.UTF_8)
);

channel.writeInbound(Unpooled.copiedBuffer("PING", CharsetUtil.UTF_8));

// Chưa có newline nên decoder chưa phát một String hoàn chỉnh.
Object first = channel.readInbound();
assert first == null;

channel.writeInbound(Unpooled.copiedBuffer("\n", CharsetUtil.UTF_8));

String decoded = channel.readInbound();
assert "PING".equals(decoded);

channel.finishAndReleaseAll();
~~~

Bài kiểm thử mô phỏng hai lần ghi: lần đầu chỉ có payload, lần sau mới có delimiter. Nó xác nhận decoder có thể tích lũy byte và chỉ phát message khi frame hoàn chỉnh. Khi kiểm thử decoder tùy chỉnh, nên bổ sung trường hợp frame bị chia ở từng vị trí header/payload, nhiều frame trong một lần ghi, frame vượt giới hạn và dữ liệu sai định dạng.

EmbeddedChannel không kiểm chứng được peer thật có gửi byte hay Channel socket có được yêu cầu đọc hay không. Hãy dùng nó để cô lập lỗi codec; dùng log trên Channel thật để xác minh transport, `autoRead`, Pipeline và EventLoop.

## 9. Những điểm cần ghi nhận sau khi sửa

Một bản sửa tốt cần chỉ ra được điểm đầu tiên làm dữ liệu dừng lại và cung cấp bằng chứng tương ứng. Khi hoàn tất điều tra, ghi lại:

- Channel ID và trạng thái hoạt động tại thời điểm lỗi.
- Giá trị `autoRead`, nơi cấu hình nó và nơi phát lệnh đọc tiếp theo.
- Danh sách handler cùng thứ tự inbound.
- Số byte quan sát được trước decoder và kiểu message sau decoder.
- Đặc tả framing liên quan, bao gồm delimiter hoặc công thức length field.
- Exception, thời gian xử lý EventLoop và giới hạn hàng đợi nếu có backpressure.

Sau khi sửa, xác nhận handler nhận đúng message, không có lỗi decoder mới, luồng đọc tiếp tục đúng theo giới hạn backpressure và ByteBuf được release đúng vòng đời. Với TCP, kiểm tra cả trường hợp một frame bị chia thành nhiều lần đọc và nhiều frame đến trong một lần đọc. Với UDP, kiểm tra đúng kiểu inbound `DatagramPacket` và decoder tương ứng; không áp dụng giả định về luồng byte liên tục của TCP cho từng datagram.

Khi các điểm quan sát đều khớp với giao thức, Channel đã nhận dữ liệu và handler xử lý đúng message, sự cố có thể được xem là đã khoanh vùng và khắc phục ở tầng tương ứng.

