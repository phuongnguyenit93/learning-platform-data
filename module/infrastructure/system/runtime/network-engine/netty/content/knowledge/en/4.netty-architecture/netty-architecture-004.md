# ChannelPipeline và chuỗi xử lý của từng Channel

> **Chương:** Kiến trúc Netty  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Chủ đề:** Cách tổ chức, định tuyến và kiểm soát sự kiện qua các handler thuộc một Channel.

Trong Netty, **Channel** biểu diễn một điểm I/O như kết nối TCP, socket lắng nghe hoặc kênh UDP. Mỗi Channel đi kèm một **ChannelPipeline** — chuỗi các **ChannelHandler** xử lý sự kiện đọc, ghi, trạng thái kết nối và lỗi. Pipeline cho phép tách công việc mạng thành những bước rõ ràng: phân khung thông điệp, giải mã, xác thực, xử lý nghiệp vụ, mã hóa và ghi ra mạng.

Đây là thành phần trung tâm của kiến trúc Netty. Khi xây dựng client/server mạng bất đồng bộ, người học cần kết nối kiến thức về ChannelPipeline với **EventLoop**, **ByteBuf**, **reference counting**, **backpressure**, **TLS** và kiểm thử bằng **EmbeddedChannel**. Đặc biệt, việc hiểu hướng truyền sự kiện và vị trí của từng handler giúp tránh những lỗi rất khó phát hiện như bỏ qua encoder, làm rò rỉ ByteBuf hoặc vô tình chặn EventLoop.

**Mục tiêu học tập:**

1. Giải thích vì sao mỗi Channel có pipeline riêng và handler nào có thể được chia sẻ.
2. Mô tả chính xác đường đi của sự kiện **inbound** và **outbound**.
3. Phân biệt **Channel**, **ChannelPipeline** và **ChannelHandlerContext** khi phát sự kiện/ghi dữ liệu.
4. Thiết kế pipeline TCP có framing, codec, xử lý nghiệp vụ và ghi phản hồi.
5. Xử lý vòng đời handler, ngoại lệ, ByteBuf và kiểm thử pipeline mà không cần socket thật.

## 1. Từ socket đến chuỗi xử lý

Một TCP Channel nhận được các **byte** từ socket. Những byte đó chưa nhất thiết là một thông điệp ứng dụng hoàn chỉnh: TCP có thể chia một thông điệp thành nhiều lần đọc hoặc gộp nhiều thông điệp trong một lần đọc. Thông thường ứng dụng không nên để handler nghiệp vụ tự vừa phân khung, vừa giải mã, vừa xác thực, vừa truy cập cơ sở dữ liệu.

Thay vào đó, pipeline phân chia từng trách nhiệm:

~~~text
TCP socket
  |
  v  inbound (nhận từ mạng)
[FrameDecoder] -> [StringDecoder] -> [AuditHandler] -> [BusinessHandler]
                                                           |
                                                           | tạo phản hồi
                                                           v
TCP socket <- [StringEncoder] <- [AuditHandler] <-----------+
                 outbound (gửi về mạng)
~~~

Với một kết nối chat, pipeline có thể chứa decoder khung tin, decoder JSON, handler xác thực, handler nghiệp vụ và encoder trả lời. Với kết nối nhị phân, các thành phần tương ứng có thể dùng **LengthFieldBasedFrameDecoder**, **ByteToMessageDecoder** và **MessageToByteEncoder**. Với TLS, **SslHandler** giải mã trước khi inbound đi tới codec ứng dụng và mã hóa outbound trước khi gửi ra socket.

### Pipeline riêng cho từng Channel

Netty tự gắn một **ChannelPipeline** với từng Channel. Khi server TCP chấp nhận 1.000 kết nối, thông thường tồn tại 1.000 Channel con với 1.000 pipeline tương ứng:

~~~mermaid
flowchart TB
    EL[Worker EventLoop]
    EL --> A[Channel A]
    EL --> B[Channel B]
    EL --> C[Channel C]
    A --> PA[Pipeline A: decoder / auth / logic]
    B --> PB[Pipeline B: decoder / auth / logic]
    C --> PC[Pipeline C: decoder / auth / logic]
~~~

**Một EventLoop có thể phục vụ nhiều Channel**, nhưng mỗi Channel có pipeline và trạng thái kết nối riêng. Điều này không đồng nghĩa với việc mọi đối tượng handler đều tự động có một bản sao theo Channel: **nếu lập trình viên đưa cùng một instance handler vào nhiều pipeline, instance đó sẽ được chia sẻ**. Hầu hết handler có trạng thái riêng nên được tạo mới trong **ChannelInitializer.initChannel**; handler đánh dấu **@Sharable** chỉ phù hợp nếu nó thực sự an toàn khi được dùng đồng thời bởi các Channel.

## 2. Các đối tượng giữ vai trò gì?

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Channel** | Đại diện kết nối/đầu I/O, hỗ trợ thao tác bất đồng bộ như write, flush, close | **NioSocketChannel** cho kết nối TCP |
| **ChannelPipeline** | Giữ thứ tự handler; điều phối luồng sự kiện inbound/outbound | **ch.pipeline().addLast(...)** |
| **ChannelHandler** | Thực thi một bước xử lý | Decoder, encoder, nghiệp vụ, logging |
| **ChannelHandlerContext** | Nút liên kết của **một handler trong một pipeline**; cung cấp quyền truy cập Channel, executor và các thao tác truyền sự kiện | **ctx.fireChannelRead(msg)**, **ctx.writeAndFlush(msg)** |
| **EventLoop** | Chạy các callback I/O và tác vụ đã lên lịch của Channel | Đọc socket, gọi handler, thực thi listener/timer |
| **ChannelFuture / ChannelPromise** | Biểu diễn kết quả của thao tác I/O bất đồng bộ | Future của **writeAndFlush**, promise do outbound handler chuyển tiếp |

Về mặt cấu trúc, pipeline là **chuỗi hai chiều các ChannelHandlerContext**. Mỗi context gắn một handler cùng tên/vị trí của handler đó trong pipeline, và có đường đi tới context trước/sau. Hai thành phần nội bộ quan trọng là **HeadContext** (phía transport) và **TailContext** (cuối chuỗi inbound). Bạn không cần tự tạo chúng.

Một handler có thể thực hiện nhiều nhiệm vụ liên quan nhưng nên có trách nhiệm rõ ràng. Ví dụ một **ByteToMessageDecoder** chuyên ghép và giải mã byte, còn handler nghiệp vụ chỉ nhận các đối tượng đã được giải mã.

## 3. Hai hướng sự kiện: inbound và outbound

### 3.1. Inbound: từ Head tới Tail

Sự kiện **inbound** xuất phát từ phía I/O hoặc được một handler phát tiếp, sau đó tìm **handler inbound tiếp theo về phía Tail**. Các sự kiện thường gặp:

- **channelRegistered**: Channel đã đăng ký với EventLoop.
- **channelActive**: Channel chuyển sang trạng thái active.
- **channelRead**: dữ liệu hoặc thông điệp đi vào pipeline.
- **channelReadComplete**: kết thúc một đợt phát sự kiện đọc.
- **channelWritabilityChanged**: khả năng ghi của Channel thay đổi.
- **channelInactive**: Channel không còn active.
- **userEventTriggered**: sự kiện tùy chỉnh như **IdleStateEvent**.

Với **ChannelInboundHandlerAdapter**, nếu không tiêu thụ thông điệp, handler thường chuyển tiếp:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Ghi metric hoặc kiểm tra nhanh...
    ctx.fireChannelRead(msg); // Chuyển tới inbound handler tiếp theo.
}
~~~

Khi một handler **đã xử lý trọn vẹn** thông điệp và chủ động tiêu thụ nó, không nhất thiết phải chuyển tiếp. Ví dụ **SimpleChannelInboundHandler<String>** thường dùng để nhận String rồi gửi phản hồi; thông điệp không đi tiếp nếu không gọi **fireChannelRead**.

Nếu sự kiện inbound tới cuối pipeline mà không có handler nhận, Netty có thể ghi nhận sự kiện không được xử lý; đối với **ByteBuf** hoặc đối tượng tham chiếu, cơ chế cuối pipeline cũng có thể giải phóng thông điệp bị bỏ qua. Tuy nhiên, **không được dựa vào TailContext để sửa lỗi quản lý bộ nhớ trong handler tự viết**.

### 3.2. Outbound: từ Tail về Head

Sự kiện **outbound** đi ngược lại: từ vị trí phát sự kiện qua các outbound handler **về phía Head/transport**. Các thao tác outbound gồm **bind**, **connect**, **write**, **flush**, **read** (yêu cầu đọc), **disconnect**, **close** và **deregister**.

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    // Ví dụ: đo số byte, quan sát tên loại thông điệp...
    ctx.write(msg, promise); // Tiếp tục tìm outbound handler về phía Head.
}
~~~

Outbound **write** và **flush** là hai thao tác có thể tách rời. **ctx.write(msg)** đưa dữ liệu vào đường ghi; **ctx.flush()** yêu cầu đẩy các bản ghi đã xếp hàng. **writeAndFlush** kết hợp cả hai. Không nên gọi flush sau từng thông điệp nếu giao thức/tải cho phép gom lô hợp lý, nhưng cũng không được quên flush khiến phản hồi nằm trong hàng đợi quá lâu.

### 3.3. Một pipeline vừa inbound vừa outbound

Giả sử các handler được thêm theo thứ tự:

~~~text
HEAD
  -> frameDecoder      (inbound)
  -> stringDecoder     (inbound)
  -> stringEncoder     (outbound)
  -> auditHandler      (duplex: inbound + outbound)
  -> businessHandler   (inbound)
TAIL
~~~

Khi có dữ liệu **hello\n**:

1. Head nhận byte và tìm **frameDecoder**.
2. FrameDecoder gom byte thành một khung, rồi chuyển sang **stringDecoder**.
3. StringDecoder tạo **String**. **stringEncoder** không xử lý inbound nên được bỏ qua.
4. **auditHandler.channelRead** quan sát String và phát tiếp cho **businessHandler**.
5. **businessHandler** xử lý String, sau đó gọi **ctx.writeAndFlush("echo: hello\\n")**.
6. Từ context của businessHandler, outbound tìm **auditHandler.write** rồi **stringEncoder.write**, cuối cùng đến Head để ghi ByteBuf ra socket.

~~~mermaid
sequenceDiagram
    participant Socket as TCP socket / Head
    participant Frame as FrameDecoder
    participant Decode as StringDecoder
    participant Audit as AuditHandler
    participant Logic as BusinessHandler
    participant Encode as StringEncoder
    Socket->>Frame: ByteBuf "hello\n"
    Frame->>Decode: ByteBuf "hello"
    Decode->>Audit: String "hello"
    Audit->>Logic: fireChannelRead("hello")
    Logic->>Audit: ctx.writeAndFlush("echo: hello\n")
    Audit->>Encode: ctx.write(String, promise)
    Encode->>Socket: ByteBuf outbound
~~~

**Quy tắc ghi nhớ:** inbound đi theo thứ tự **đầu → cuối**, outbound đi theo thứ tự **cuối → đầu**, nhưng **chỉ các handler có giao diện phù hợp mới nhận sự kiện**. Đây là thứ tự trên pipeline, không phải cam kết một luồng xuyên suốt nếu bạn gắn thêm executor riêng cho một số handler.

## 4. Khác biệt giữa ctx, channel và pipeline khi phát sự kiện

Một lỗi hay gặp là đặt encoder đúng trong pipeline nhưng gửi dữ liệu từ **vị trí không đi qua encoder**.

| Lệnh | Điểm bắt đầu duyệt | Hệ quả |
| --- | --- | --- |
| **ctx.fireChannelRead(msg)** | Ngay sau context hiện tại, theo hướng inbound | Chỉ handler inbound **phía sau** mới có thể nhận |
| **ctx.writeAndFlush(msg)** | Từ context hiện tại, tìm outbound handler **phía trước** | Bỏ qua outbound handler nằm sau context hiện tại |
| **ctx.channel().writeAndFlush(msg)** | Từ Tail của pipeline, tìm outbound handler ngược về Head | Có thể chạy qua mọi outbound handler liên quan |
| **ctx.pipeline().writeAndFlush(msg)** | Từ Tail, giống đường outbound của Channel | Phù hợp khi muốn bắt đầu từ toàn bộ pipeline |
| **ctx.pipeline().fireChannelRead(msg)** | Từ Head, theo hướng inbound | Dùng khi thật sự muốn phát sự kiện inbound từ đầu, ví dụ nguồn sự kiện đặc biệt/kiểm thử |

**Ví dụ lỗi:** pipeline là **Head → business → encoder → Tail**. Từ **business**, gọi **ctx.writeAndFlush(String)** sẽ đi ngược về Head và **không gặp encoder** nằm phía sau. Netty sẽ không tự biết cách ghi một String như ByteBuf ra socket. Cách sửa là đặt **encoder trước business** hoặc cân nhắc phát ghi từ **channel.writeAndFlush** khi muốn đi qua toàn pipeline. Với thiết kế thông thường, đặt encoder trước business và ghi qua ctx là rõ ràng, dễ dự đoán.

**ChannelHandlerContext** không phải là đối tượng Channel thứ hai: nó là **vị trí của handler** trong pipeline. Sự khác biệt vị trí chính là lý do những phương thức có tên giống nhau lại có đường truyền khác nhau.

## 5. Ví dụ hoàn chỉnh: server TCP echo có pipeline nhiều lớp

Ví dụ dưới đây dùng **Netty 4.1.x** trên Java. Cho bài thực hành, có thể khai báo dependency **io.netty:netty-all** thuộc nhánh 4.1.x cùng JUnit 5 cho phần kiểm thử. Trong dự án thật, chọn phiên bản được bảo trì, thống nhất dependency và cập nhật bản vá bảo mật.

Server nhận thông điệp **kết thúc bằng ký tự xuống dòng**, ghi lại sự kiện inbound/outbound, sau đó trả về **echo: ...**. Mỗi kết nối sẽ có decoder và các handler riêng.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class PipelineEchoServer {
    // Handler duplex: quan sát sự kiện nhưng không thay đổi thông điệp.
    static final class AuditHandler extends ChannelDuplexHandler {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            System.out.println("INBOUND: " + msg);
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            System.out.println("OUTBOUND: " + msg);
            ctx.write(msg, promise); // Giữ nguyên promise và quyền sở hữu msg.
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Lệnh ghi đi ngược từ context hiện tại:
            // Echo -> Audit -> StringEncoder -> Head.
            ctx.writeAndFlush("echo: " + line + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       future.cause().printStackTrace();
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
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
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("audit", new AuditHandler())
                            .addLast("echo", new EchoHandler());
                    }
                });

            // sync() ở luồng main khởi động, không phải trong callback I/O.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Echo server at 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Nếu máy có **netcat**, mở terminal khác và chạy **nc 127.0.0.1 8080**. Nhập **xin chao** rồi Enter, bạn sẽ nhận **echo: xin chao**. Log sẽ có sự kiện **INBOUND** và **OUTBOUND**. Tại thời điểm auditHandler quan sát outbound, dữ liệu vẫn là String; sau **StringEncoder**, dữ liệu đi tới transport dưới dạng ByteBuf.

### Tại sao cần từng handler?

| Handler | Kiểu nhận/xuất | Vai trò |
| --- | --- | --- |
| **LineBasedFrameDecoder(4096)** | ByteBuf → ByteBuf khung | Tránh xử lý sai ranh giới TCP; từ chối frame quá dài |
| **StringDecoder(UTF-8)** | ByteBuf khung → String | Giải mã văn bản; quản lý đầu vào ByteBuf theo cơ chế decoder |
| **StringEncoder(UTF-8)** | String → ByteBuf outbound | Mã hóa phản hồi trước khi ghi socket |
| **AuditHandler** | Quan sát Object inbound/outbound | Minh họa handler hai hướng và cách chuyển tiếp sự kiện |
| **EchoHandler** | Nhận String, ghi String | Xử lý nghiệp vụ và kết quả ghi bất đồng bộ |

Vì **LineBasedFrameDecoder** xuất một frame cho mỗi dòng, ứng dụng không phụ thuộc vào việc TCP chia/gộp packet thế nào. Bộ mã hóa không tự thêm dấu xuống dòng, nên handler nghiệp vụ chủ động thêm **"\n"** vào phản hồi.

**Hạn chế ví dụ:** **System.out.println** đồng bộ trong handler là cách quan sát đơn giản khi học; dưới tải lớn, hãy thay bằng log/metric hạn chế chi phí. Mã không tích hợp TLS, xác thực, giới hạn kết nối, read timeout hay kiểm soát tốc độ gửi. Các phần đó phải được bổ sung theo yêu cầu hệ thống.

## 6. Vòng đời của handler và sự kiện lỗi

Mỗi handler có vòng đời gắn với một **ChannelHandlerContext** trong pipeline:

| Callback hoặc thao tác | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **handlerAdded** | Handler được thêm vào pipeline | Có thể khởi tạo trạng thái gắn với context |
| **channelRegistered** | Channel đăng ký EventLoop | Thường xảy ra trước khi kết nối xử lý traffic |
| **channelActive** | Channel ở trạng thái active | Có thể bắt đầu handshake/giao thức ứng dụng |
| **channelRead** / **channelReadComplete** | Dữ liệu đến và kết thúc một đợt xử lý đọc | Không đồng nghĩa một callback là một request |
| **channelWritabilityChanged** | Tín hiệu outbound queue vượt/giảm ngưỡng | Cơ sở cho backpressure |
| **channelInactive** | Channel ngừng active | Dọn trạng thái pending request |
| **handlerRemoved** | Handler rời pipeline | Giải phóng tài nguyên do handler giữ |
| **exceptionCaught** | Nhận ngoại lệ được truyền tới vị trí handler | Cần phân loại lỗi, log, quyết định đóng/tiếp tục |

Đừng dựa vào thứ tự tuyệt đối của mọi callback khi pipeline thay đổi động hoặc tác vụ được thực thi bằng các executor khác nhau. Nhưng với pipeline cố định và các handler cùng chạy trên EventLoop của Channel, các callback được xử lý tuần tự theo thứ tự sự kiện.

### Lan truyền exception

**exceptionCaught** là callback quan sát lỗi được lan truyền qua pipeline. Một handler có thể:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Ghi metric/nhật ký và giao cho handler xử lý lỗi phía sau.
    ctx.fireExceptionCaught(cause);
}
~~~

Hoặc nếu đây là điểm quyết định kết thúc phiên, nó có thể **ctx.close()**. Đừng vừa gửi tiếp một lỗi đã xử lý hết, vừa cố xử lý lại trong nhiều handler gây log trùng và đóng Channel lặp.

**Không phải lỗi nào cũng chỉ đến qua exceptionCaught**: một lỗi khi **write** cần kiểm tra **ChannelFuture** hoặc promise; lỗi connect cần kiểm tra connect future; timeout request do ứng dụng đặt lịch có luồng xử lý riêng. **ChannelFuture.isSuccess()** của lệnh write chỉ xác nhận kết quả thao tác outbound theo Netty, không xác nhận peer đã xử lý kết quả nghiệp vụ.

## 7. Tổ chức handler an toàn: state, thread và ByteBuf

### 7.1. Trạng thái per-Channel và @Sharable

**ChannelInitializer** được dùng để lắp pipeline cho từng Channel mới. Những handler có trạng thái như bộ giải mã tích lũy byte, phiên xác thực, request pending map hoặc biến đếm riêng kết nối thường nên được tạo **mới cho từng Channel**:

~~~java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline()
        .addLast(new LineBasedFrameDecoder(4096))
        .addLast(new StringDecoder(StandardCharsets.UTF_8))
        .addLast(new BusinessSessionHandler()); // Trạng thái riêng Channel.
}
~~~

Một handler dùng chung nhiều pipeline chỉ nên được đánh dấu **@ChannelHandler.Sharable** nếu mã an toàn khi nhiều Channel gọi đồng thời. Ví dụ handler log thuần túy không giữ trạng thái thay đổi có thể chia sẻ; handler có trường **StringBuilder** hoặc **HashMap** dùng chung mà không đồng bộ sẽ dễ lỗi. Các decoder tích lũy dữ liệu như **ByteToMessageDecoder** có trạng thái nội bộ, **không được chia sẻ giữa các Channel**.

### 7.2. EventLoop là nơi điều phối, không phải nơi chờ

Mặc định callback của handler I/O chạy trên **EventLoop** được gắn với Channel. Một EventLoop có thể phục vụ nhiều kết nối nên không chạy **Thread.sleep()**, truy vấn SQL blocking, gọi HTTP đồng bộ, **Future.sync()/await()** hoặc tính toán kéo dài trong callback.

Khi xử lý nghiệp vụ có thể chặn, cân nhắc gắn **DefaultEventExecutorGroup** cho handler được offload, hoặc dùng executor có giới hạn công việc và điều phối kết quả lại. Ví dụ:

~~~java
// Tạo group ở vòng đời server và shutdown khi dừng server;
// không tạo lại một group cho từng kết nối.
// DefaultEventExecutorGroup offloadGroup = new DefaultEventExecutorGroup(8);
// ch.pipeline().addLast(offloadGroup, "blockingBusiness", handler);
~~~

Handler được gắn với EventExecutorGroup có thể chạy ngoài luồng EventLoop I/O. Do đó không được dựa vào một giả định rằng tất cả handler trong pipeline đều chạy trên đúng một luồng; việc chia sẻ dữ liệu giữa các handler, callback và executor cần có quy tắc an toàn. Offload không tự xử lý quá tải: cần giới hạn hàng đợi và quyền nhận thêm request.

### 7.3. ByteBuf có quyền sở hữu

Netty thường dùng **ByteBuf** có **reference counting**. Việc một thông điệp đi qua pipeline không tự cho phép tùy ý giữ và dùng lại buffer sau callback. Có ba trường hợp:

1. **Forward:** handler không tiêu thụ dữ liệu, gọi **ctx.fireChannelRead(msg)** và bàn giao quyền sở hữu cho handler tiếp theo; không tự release cùng tham chiếu.
2. **Consume:** handler nhận và xử lý xong ByteBuf, không forward/không ghi nó đi nơi khác, phải **ReferenceCountUtil.release(msg)** khi chịu trách nhiệm giải phóng. Với **SimpleChannelInboundHandler<ByteBuf>**, mặc định handler này tự release thông điệp sau khi **channelRead0** hoàn tất.
3. **Retain for later / outbound:** nếu dữ liệu cần sống sau khi handler tự release, tạo thêm tham chiếu hợp lệ bằng **retain()** hoặc **retainedDuplicate()** và đảm bảo nhánh nhận xử lý giải phóng tham chiếu đó.

Ví dụ echo byte thô bằng handler có auto-release:

~~~java
new SimpleChannelInboundHandler<io.netty.buffer.ByteBuf>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, io.netty.buffer.ByteBuf msg) {
        // autoRelease của handler sẽ release msg khi callback kết thúc.
        // Nhánh outbound sở hữu tham chiếu giữ thêm này.
        ctx.writeAndFlush(msg.retainedDuplicate());
    }
};
~~~

**Không** gọi **msg.release()** một lần nữa ở đây: nếu giải phóng hai lần, Netty có thể ném **IllegalReferenceCountException**. Ngược lại, nếu một handler giữ buffer không bao giờ release, bộ nhớ pooled/direct có thể rò rỉ. Với **ByteToMessageDecoder**, hãy tuân thủ quy ước API của decoder: Netty quản lý cumulation đầu vào và giải phóng những buffer mà decoder sở hữu; đừng tự release cùng buffer trái hợp đồng.

## 8. Pipeline chịu ảnh hưởng của codec, TLS và backpressure

### Codec và thứ tự handler

**Inbound decoder** phải chạy trước handler nghiệp vụ cần kiểu thông điệp đã giải mã. **Outbound encoder** phải nằm trên đường outbound tính từ điểm gọi write về Head. Đối với TCP, luôn giải quyết **framing** trước khi xử lý một thông điệp hoàn chỉnh.

Một giao thức dùng prefix độ dài 4 byte có thể dùng **LengthFieldBasedFrameDecoder** và encoder tương ứng. Nếu payload là JSON, việc parse JSON nên đặt sau framing; đừng giả định mỗi callback **channelRead** chứa đúng một JSON.

### TLS với SslHandler

Pipeline TCP dùng TLS thường có cấu trúc:

~~~text
HEAD (socket)
  -> SslHandler
  -> FrameDecoder
  -> MessageDecoder
  -> MessageEncoder
  -> BusinessHandler
TAIL

Inbound: ciphertext -> SslHandler -> plaintext -> decoder -> business
Outbound: business -> MessageEncoder -> SslHandler -> ciphertext -> socket
~~~

Trong triển khai thực tế phải đặt **MessageEncoder** phía trước business để các phản hồi được mã hóa thành byte trước khi đi đến **SslHandler**. Nhớ theo dõi **handshakeFuture**, handshake timeout, xác thực chứng chỉ và lỗi TLS. Sự kiện Channel active không nhất thiết đồng nghĩa TLS đã hoàn tất hoặc giao thức ứng dụng sẵn sàng.

### Backpressure và khả năng ghi

Nếu ứng dụng phát dữ liệu nhanh hơn mạng/client tiêu thụ, hàng đợi outbound có thể tăng, kể cả khi các phương thức write đều bất đồng bộ. Netty cung cấp **WriteBufferWaterMark**, **Channel.isWritable()** và **channelWritabilityChanged**:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    // Điều chỉnh tốc độ phát dữ liệu dựa trên writable.
    // Nếu điều chỉnh AUTO_READ, cần chính sách resume rõ ràng.
    ctx.fireChannelWritabilityChanged();
}
~~~

**isWritable() == false** báo hiệu kênh đang chịu áp lực theo cơ chế quản lý outbound buffer, không phải bằng chứng chắc chắn peer đã mất kết nối. Không tiếp tục đẩy dữ liệu không giới hạn. Ứng dụng cần giới hạn số request đang xử lý, bộ đệm/tác vụ chờ và cân nhắc điều tiết **AUTO_READ** khi phù hợp; nếu tắt đọc phải có cách bật lại, tránh kẹt pipeline.

## 9. Thay đổi pipeline trong lúc Channel đang hoạt động

Netty cho phép thêm, xóa, thay thế handler bằng **addFirst**, **addLast**, **addBefore**, **addAfter**, **remove**, **replace**. Điều này hữu ích khi chuyển từ handshake sang giao thức ứng dụng, thay codec sau khi thương lượng hoặc gắn handler theo trạng thái đăng nhập.

~~~java
ChannelPipeline p = ctx.pipeline();
p.addAfter("decode", "auth", new AuthHandler());
// Khi hoàn tất một giai đoạn giao thức:
p.remove("auth");
~~~

Đây là ví dụ minh họa API: **AuthHandler** phải là handler được triển khai phù hợp với giao thức và tên **decode** phải tồn tại. Khi thay đổi pipeline, kiểm tra vị trí outbound/inbound, thứ tự các sự kiện còn pending, vòng đời **handlerAdded/handlerRemoved** và buffer đang được handler giữ. Nếu mã bên ngoài EventLoop thay đổi pipeline, Netty có cơ chế điều phối tới executor của handler phù hợp; đừng xây dựng logic dựa trên giả định thay đổi đã có hiệu lực ngay giữa hai dòng mã từ thread bất kỳ.

**Không thay pipeline chỉ để chuyển trách nhiệm giữa các handler sau mỗi request** nếu có thể dùng điều kiện trạng thái đơn giản, vì việc thay đổi động không cần thiết khiến luồng sự kiện khó suy luận và kiểm thử.

## 10. Kiểm thử bằng EmbeddedChannel

**EmbeddedChannel** chạy pipeline trong bộ nhớ, phù hợp để kiểm tra đường dữ liệu inbound/outbound, codec, logic handler và quản lý reference count. Ví dụ JUnit 5 dưới đây sử dụng chính cách tổ chức pipeline trong server echo: một dòng có thể đến thành nhiều mảnh TCP, nhưng phản hồi chỉ được tạo khi decoder có đủ khung.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PipelineEchoTest {
    @Test
    void waitsForCompleteLineThenEncodesOutboundResponse() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(128),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String line) {
                    ctx.writeAndFlush("echo: " + line + "\n");
                }
            });

        try {
            // Phân mảnh đầu tiên chưa có dấu newline => chưa đủ frame.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertNull((Object) channel.readOutbound());

            // Handler nghiệp vụ tiêu thụ String; không để lại inbound msg.
            assertFalse(channel.writeInbound(
                Unpooled.copiedBuffer("chao\n", StandardCharsets.UTF_8)));

            ByteBuf reply = channel.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("echo: xin chao\n",
                    reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release(); // Test nhận quyền sở hữu ByteBuf outbound.
            }
            assertNull((Object) channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Phân tích:** **writeInbound** trả về false vì thông điệp inbound cuối cùng được handler nghiệp vụ tiêu thụ thay vì nằm trong hàng đợi inbound của EmbeddedChannel. Kết quả xuất hiện trong hàng đợi **outbound** dưới dạng ByteBuf do **StringEncoder** chạy trên đường về Head. Test giải phóng ByteBuf đọc ra; **finishAndReleaseAll** dọn các thông điệp/tác vụ còn lại theo cơ chế EmbeddedChannel.

Một số kiểm thử bổ sung rất hữu ích:

| Tình huống | Kiểm tra |
| --- | --- |
| Bỏ encoder hoặc đặt sai vị trí | Kiểu dữ liệu outbound không đúng hoặc write thất bại; test phải phát hiện |
| Gửi frame vượt giới hạn | Decoder từ chối frame; pipeline xử lý ngoại lệ/đóng kết nối theo chính sách |
| Handler dùng ctx.fireChannelRead | Handler inbound phía sau nhận đúng một thông điệp |
| Handler cố giữ ByteBuf sau callback | Phát hiện lỗi reference count hoặc xác minh retain/release chính xác |
| Một request bị xử lý chậm | Theo dõi EventLoop latency và backpressure trong kiểm thử tích hợp |
| TLS hoặc socket lỗi thật | Kiểm thử tích hợp ngoài EmbeddedChannel để xác minh handshake, timeout và vòng đời kết nối |

EmbeddedChannel không mô phỏng mọi đặc tính của socket thật hay lịch chạy của transport. Nó rất tốt để kiểm tra **logic pipeline**, nhưng vẫn cần integration test với TCP/UDP thật để đánh giá timeout, TLS, kernel buffer và client đọc chậm.

## 11. Những lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| Gửi String bị lỗi kiểu outbound | Encoder nằm sai hướng so với điểm gọi **ctx.write** | Kiểm tra thứ tự handler và thử đường write bằng EmbeddedChannel |
| Handler phía sau không nhận sự kiện | Handler trước không gọi **ctx.fireChannelRead** | Xác nhận đã tiêu thụ hay phải forward |
| Dữ liệu bị cắt hoặc dính nhiều bản tin | Không có frame decoder phù hợp với TCP stream | Thiết kế framing, giới hạn kích thước frame |
| **IllegalReferenceCountException** | Dùng buffer sau release hoặc release hai lần | Ghi rõ quyền sở hữu ByteBuf, kiểm tra auto-release |
| Tăng direct memory không giải thích được | Không release ByteBuf bị giữ, thiếu giới hạn hàng đợi | Kiểm tra leak detector, hàng đợi, reference count |
| Nhiều kết nối cùng bị chậm | Handler chặn EventLoop | Di chuyển tác vụ blocking và giới hạn công việc |
| Handler per-connection lẫn dữ liệu nhau | Cùng instance stateful bị chia sẻ | Tạo handler mới theo Channel hoặc thiết kế @Sharable đúng |
| Phản hồi bị chậm dù write đã gọi | Chưa flush, hàng đợi cao hoặc downstream chậm | Kiểm tra flush, isWritable, timer, outbound future |
| Ngoại lệ không được ghi nhận | Chỉ theo dõi **exceptionCaught**, bỏ qua future lỗi | Lắp listener vào connect/write future |
| TLS không giải mã đúng | SslHandler/codec đặt sai thứ tự | Kiểm tra đường inbound/outbound và handshakeFuture |

## 12. Bài tập vận dụng

1. Vẽ đường inbound/outbound cho pipeline gồm **SslHandler → LengthFieldBasedFrameDecoder → JSONDecoder → JSONEncoder → AuthHandler → BusinessHandler**. Từ **BusinessHandler**, lệnh **ctx.writeAndFlush(response)** đi qua handler nào, theo thứ tự nào?
2. Giữ nguyên tất cả handler ở câu 1 nhưng đặt **JSONEncoder** sau **BusinessHandler**. Nêu chính xác vì sao **ctx.writeAndFlush** không đi qua encoder; đề xuất hai cách sửa.
3. Tạo hai kết nối tới server echo, mỗi kết nối gửi nhiều dòng bị chia thành các phần nhỏ. Giải thích vì sao mỗi Channel có trạng thái decoder độc lập và không bị trộn byte.
4. Viết một inbound handler đếm thông điệp, chuyển tiếp bằng **fireChannelRead**. Sau đó cố tình bỏ câu lệnh chuyển tiếp và quan sát thay đổi trong **EmbeddedChannel**.
5. Viết một **ChannelDuplexHandler** thu thập số lượng sự kiện read, write, flush. So sánh số callback với số thông điệp nghiệp vụ; giải thích vì sao chúng có thể khác nhau.
6. Thêm **WriteBufferWaterMark** và một handler quan sát **channelWritabilityChanged**. Khi client đọc chậm, xác định chính sách giảm tốc độ gửi và giới hạn bộ nhớ.
7. Dùng **EmbeddedChannel** kiểm tra handler echo **ByteBuf** với **retainedDuplicate()**; chứng minh sau khi đọc và release đầu ra không còn tham chiếu bị giữ.

**Ghi nhớ:** Mỗi Channel có một pipeline riêng, còn mỗi context xác định vị trí của một handler trong pipeline. **Inbound đi về Tail, outbound đi về Head**; vì vậy thứ tự handler và điểm gọi **ctx**/**channel** quyết định dữ liệu thực sự đi qua decoder, encoder, TLS và các lớp nghiệp vụ nào. Thiết kế pipeline tốt phải đi cùng quyền sở hữu ByteBuf rõ ràng, callback nhanh, xử lý lỗi qua future và kiểm thử cả hai hướng sự kiện.
