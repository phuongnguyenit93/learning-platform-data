# ChannelFuture, ChannelPromise và kết quả bất đồng bộ

## 1. Vấn đề: gọi một thao tác mạng không có nghĩa thao tác đã hoàn tất

Giả sử một TCP client dùng Netty để kết nối server rồi gửi thông điệp:

~~~java
ChannelFuture connected = bootstrap.connect("127.0.0.1", 9000);
~~~

Khi lời gọi **connect(...)** trả về, kết nối có thể **vẫn đang được thiết lập**. Nếu gọi **channel.writeAndFlush(...)** để gửi dữ liệu, kết quả trả về cũng là một **ChannelFuture**: Netty có thể cần chờ EventLoop, pipeline và socket xử lý thao tác ghi.

Điều này đặt ra ba câu hỏi:

1. Làm sao biết thao tác **đã hoàn tất**, **thành công** hay **thất bại**?
2. Làm sao xử lý kết quả mà **không chặn EventLoop** đang phục vụ nhiều Channel?
3. Khi tự xây một outbound handler, ai có quyền **đánh dấu thành công/thất bại** cho thao tác ghi?

Netty giải quyết bằng hai khái niệm liên quan:

- **ChannelFuture**: đối tượng **quan sát kết quả** của một thao tác bất đồng bộ gắn với Channel.
- **ChannelPromise**: một ChannelFuture có thêm khả năng **hoàn tất kết quả**; thành phần thực hiện thao tác có thể báo success/failure thông qua promise.

Trong chương **Kiến trúc Netty** của module **RUNTIME_NETWORK_ENGINE_NETTY**, hai đối tượng này kết nối những thành phần đã học như **EventLoop**, **Channel**, **ChannelPipeline**, handler, codec và transport TCP/UDP. Hiểu chúng cũng giúp quản lý **ByteBuf**, backpressure, TLS, kiểm thử **EmbeddedChannel** và tránh các thao tác blocking trong EventLoop.

### Mục tiêu học tập

Kết thúc bài học, bạn có thể:

1. Phân biệt **ChannelFuture**, **ChannelPromise** và future ở tầng nghiệp vụ.
2. Dùng **addListener**, **isSuccess**, **cause** để xử lý thành công/thất bại mà không cần chặn luồng.
3. Phân biệt **sync()**, **await()** và listener; biết khi nào **không được chờ blocking**.
4. Triển khai outbound handler sử dụng đúng **ChannelPromise**, tránh hoàn tất hai lần hoặc làm mất tín hiệu lỗi.
5. Kiểm thử success/failure của thao tác ghi bằng **EmbeddedChannel** và hiểu giới hạn của “write thành công”.

## 2. Future và Promise trong kiến trúc Netty

Trong API Netty 4.1.x, kiểu kết quả bất đồng bộ dựa trên các interface **io.netty.util.concurrent.Future** và **Promise**, mở rộng khả năng so với **java.util.concurrent.Future** bằng listener.

~~~text
java.util.concurrent.Future<V>
             |
             v
io.netty.util.concurrent.Future<V>
             |                ^
             |                |
             |         Promise<V> (cho phép hoàn tất)
             |                ^
             v                |
ChannelFuture  <--------- ChannelPromise
 (Future<Void>)          (Future<Void> + Promise<Void>)
~~~

Sơ đồ mang tính khái niệm: **ChannelFuture** mở rộng Future cho thao tác trên Channel, còn **ChannelPromise** đồng thời là **ChannelFuture** và **Promise<Void>**. Giá trị kết quả thành công của một ChannelFuture thông thường là **Void**; nó cho biết trạng thái thành công, không trả về số byte đã được peer nhận.

| Đặc điểm | ChannelFuture | ChannelPromise |
| --- | --- | --- |
| Mục đích chính | Quan sát thao tác đang chạy và kết quả | Quan sát **và** cho phép bên thực thi hoàn tất kết quả |
| Có **channel()** | Có | Có |
| Có **addListener(...)** | Có | Có |
| Có **isDone/isSuccess/cause** | Có | Có |
| Có **setSuccess()/setFailure(...)** | Không qua interface này | Có |
| Thường xuất hiện ở đâu | Kết quả **bind/connect/write/close** trả cho caller | Tham số **write(ctx, msg, promise)** trong outbound pipeline, hoặc do người viết thao tác bất đồng bộ tạo |
| Ai chịu trách nhiệm completion? | Thành phần nội bộ thực hiện thao tác, không phải người quan sát | Thành phần **sở hữu** thao tác và promise |

Một cách hiểu thực tế:

~~~text
Người gọi: "Hãy ghi message này" ----------> Netty outbound pipeline / transport
       |                                           |
       | nhận ChannelFuture                        | hoàn tất thao tác
       |                                           v
       +-------- đọc trạng thái <------------- ChannelPromise
                      hoặc listener            success / failure
~~~

**Promise không phải biến trạng thái để bất kỳ handler nào tự ý đặt thành success.** Nó là quyền và trách nhiệm của thành phần đang thực sự hoàn tất thao tác. Nếu một handler chỉ chuyển lời gọi ghi sang handler kế tiếp, nó cần **chuyển tiếp promise**, để tầng sau hoàn tất khi thích hợp.

## 3. Các trạng thái của ChannelFuture

Một thao tác bất đồng bộ thường bắt đầu ở trạng thái **chưa hoàn tất (pending)**, sau đó chuyển sang **một trong các trạng thái kết thúc**:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: thao tác được yêu cầu
    Pending --> Success: hoàn tất thành công
    Pending --> Failure: hoàn tất với Throwable
    Pending --> Cancelled: hủy được chấp nhận
    Success --> [*]
    Failure --> [*]
    Cancelled --> [*]
~~~

Các thao tác quan sát:

| Phương thức | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| **isDone()** | Thao tác đã đi tới một trạng thái kết thúc | Bao gồm success, failure hoặc cancel |
| **isSuccess()** | Kết thúc thành công | Chỉ trả về true sau khi hoàn tất thành công |
| **cause()** | Nguyên nhân lỗi nếu không thành công vì exception | Không đọc cause như thể luôn khác null |
| **isCancelled()** | Kết thúc do hủy | Không phải mọi Future/thao tác đều hủy được |
| **channel()** | Channel liên quan đến thao tác | Kể cả future báo lỗi, có thể dùng để xác định Channel cần xử lý |
| **addListener(...)** | Đăng ký callback khi future kết thúc | Phù hợp để xử lý mà không chặn EventLoop |

Ví dụ đọc trạng thái một future **sau khi chắc chắn nó đã hoàn tất**:

~~~java
if (future.isSuccess()) {
    System.out.println("Thao tác Netty thành công");
} else if (future.isCancelled()) {
    System.out.println("Thao tác bị hủy");
} else {
    System.err.println("Thất bại: " + future.cause());
}
~~~

Không suy luận rằng **!isSuccess()** luôn có nghĩa **thất bại**: một future **đang pending** cũng trả về false. Khi kiểm tra theo kiểu polling, cần xét **isDone()** trước; trong thực tế listener thường rõ ràng hơn.

### Listener đăng ký trước hoặc sau completion

Nếu đăng ký **addListener** khi future đang pending, listener được thông báo khi hoàn tất. Nếu đăng ký sau khi future đã kết thúc, Netty vẫn sắp xếp để listener được gọi. Không nên viết logic phụ thuộc vào giả định callback chắc chắn chạy **ngay lập tức** trong stack của lời gọi addListener.

## 4. Đọc kết quả bất đồng bộ bằng ChannelFutureListener

Đây là mẫu thông dụng nhất cho thao tác mạng trong Netty:

~~~java
ChannelFuture writeFuture = channel.writeAndFlush(message);

writeFuture.addListener((io.netty.channel.ChannelFutureListener) completed -> {
    if (completed.isSuccess()) {
        System.out.println("Ghi ra transport Netty thành công");
    } else {
        Throwable cause = completed.cause();
        System.err.println("Ghi thất bại: " + cause);
        completed.channel().close();
    }
});
~~~

**ChannelFutureListener** nhận một ChannelFuture trong callback **operationComplete(...)**. Không phải liên tục gọi **isDone()** trong vòng **while**, không cần tự tạo thread chỉ để chờ ghi xong.

Một số lựa chọn listener tích hợp sẵn:

- **ChannelFutureListener.CLOSE**: đóng Channel khi thao tác kết thúc, bất kể success hay failure.
- **ChannelFutureListener.CLOSE_ON_FAILURE**: đóng Channel khi thao tác không thành công.
- **ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE**: chuyển lỗi ghi thành sự kiện ngoại lệ trong pipeline khi ghi thất bại.

Các listener dựng sẵn là công cụ thuận tiện; phải chọn theo **chính sách lỗi của giao thức**. Không phải mọi lần ghi thất bại đều cần đóng toàn bộ kết nối, và đôi khi chỉ log lỗi là chưa đủ.

### Listener chạy ở đâu?

Listener của ChannelFuture được Netty gọi thông qua **executor gắn với promise/future**, thông thường là **EventLoop của Channel**. Do đó callback phải **nhanh**, tránh truy vấn database đồng bộ, gọi HTTP blocking, ngủ chờ hoặc tính toán CPU kéo dài. Việc completion có thể xảy ra ở những thời điểm khác nhau; không dựa vào thứ tự thực thi ngầm giữa listener và các thao tác khác nếu không có ràng buộc rõ ràng.

Nếu cần xử lý nghiệp vụ dài sau kết quả ghi, hãy chuyển phần việc đó sang executor thích hợp có **giới hạn thread và queue**. Khi quay lại truy cập trạng thái Channel hoặc handler, dùng cơ chế điều phối an toàn của Netty nếu cần, chẳng hạn **channel.eventLoop().execute(...)**. Không coi listener là nơi chạy tác vụ blocking miễn phí.

## 5. sync(), await() và vì sao không chặn EventLoop

Netty cho phép chờ completion theo cách blocking. Cần phân biệt ba mẫu:

| Cách dùng | Cơ chế | Xử lý lỗi | Phù hợp |
| --- | --- | --- | --- |
| **addListener(...)** | Callback khi future kết thúc, không chặn caller | Kiểm tra **isSuccess()/cause()** | Handler và luồng xử lý bất đồng bộ |
| **sync()** | Chặn caller đến khi hoàn tất | Thất bại được ném lại dưới dạng exception thích hợp | Khởi động/dừng ở **main thread**, công cụ CLI, một số test |
| **await()** | Chặn caller đến khi hoàn tất | **Không tự ném lại** nguyên nhân thất bại của thao tác; phải kiểm tra | Khi có lý do chờ nhưng muốn tự xử lý trạng thái |

Ví dụ dùng **sync()** khi khởi động TCP server ở main thread:

~~~java
ChannelFuture bindFuture = serverBootstrap.bind(9000);
bindFuture.sync(); // main thread chờ bind hoàn tất; lỗi bind được báo.
Channel serverChannel = bindFuture.channel();

// main thread tiếp tục chờ server đóng:
serverChannel.closeFuture().sync();
~~~

Ví dụ dùng **await()** trên một luồng được phép blocking:

~~~java
ChannelFuture future = bootstrap.connect("127.0.0.1", 9000);
future.await();
if (!future.isSuccess()) {
    throw new IllegalStateException("Không kết nối được", future.cause());
}
~~~

**Tuyệt đối không gọi sync(), await(), get() hoặc các lời gọi chờ blocking tương tự bên trong EventLoop khi đang chờ một future của chính EventLoop đó.** Điều này dễ tạo deadlock: EventLoop đang bị chặn nên không thể xử lý sự kiện cần thiết để future hoàn tất. Netty có thể phát hiện một số kiểu chờ nguy hiểm và ném **BlockingOperationException**, nhưng không thể thay thế trách nhiệm thiết kế không chặn.

~~~java
// SAI: callback đang chạy trên EventLoop.
@Override
public void channelRead(
        io.netty.channel.ChannelHandlerContext ctx, Object msg) {
    ctx.writeAndFlush(msg).syncUninterruptibly(); // Có thể deadlock/lỗi.
}
~~~

Mẫu đúng là đăng ký listener và trả quyền điều khiển cho EventLoop:

~~~java
// Minh họa khi msg đã được chuyển quyền sở hữu cho thao tác ghi.
@Override
public void channelRead(
        io.netty.channel.ChannelHandlerContext ctx, Object msg) {
    ctx.writeAndFlush(msg)
       .addListener(io.netty.channel.ChannelFutureListener.CLOSE_ON_FAILURE);
}
~~~

**Lưu ý về ByteBuf:** Mẫu chuyển tiếp trên phù hợp khi handler **chuyển quyền sở hữu** message sang outbound pipeline; không được tiếp tục dùng hoặc release message ngay sau khi chuyển nếu không có reference count riêng. Nếu handler đầu vào tự release, cần **retain/copy** đúng chỗ. Trong thực hành hãy ưu tiên handler có hợp đồng ownership rõ ràng.

### await(timeout) khác timeout nghiệp vụ

**future.await(timeoutMillis)** trả về trạng thái **đã hoàn tất trong thời gian chờ hay chưa**; nếu hết thời gian, future có thể **vẫn đang chạy**. Timeout của lời gọi chờ **không tự hủy** thao tác hay hoàn tất promise.

~~~java
boolean finished = future.await(2_000); // Chỉ trên thread được phép block.
if (!finished) {
    // Thao tác vẫn có thể hoàn tất sau thời điểm này.
    System.err.println("Chờ quá 2 giây");
} else if (!future.isSuccess()) {
    System.err.println("Lỗi: " + future.cause());
}
~~~

Trong code bất đồng bộ, nên dùng timer của **EventLoop** hoặc timeout handler phù hợp và định nghĩa rõ hành động khi deadline hết hạn. Một **ChannelFuture.cancel(...)** không bảo đảm có thể hủy mọi thao tác mạng, càng không thể rút lại dữ liệu mà peer đã nhận hoặc công việc nghiệp vụ đã thực thi.

## 6. Những thao tác Netty nào trả về ChannelFuture?

| Thao tác | Future phản ánh điều gì? | Điều future **không** bảo đảm |
| --- | --- | --- |
| **bootstrap.connect(...)** | Kết quả thiết lập kết nối ở mức transport | Peer đã xác thực danh tính, logic ứng dụng đã sẵn sàng |
| **serverBootstrap.bind(...)** | Kết quả bind địa chỉ/cổng | Ứng dụng có thể xử lý mọi request hoặc vượt mọi giới hạn tải |
| **channel.write(msg)** | Kết quả thao tác ghi đã được xếp và khi pipeline/transport hoàn tất | Đã flush ngay; remote app đã nhận |
| **channel.writeAndFlush(msg)** | Kết quả ghi/flush qua pipeline và transport | Có ACK nghiệp vụ hoặc dữ liệu đã được ứng dụng remote xử lý |
| **channel.close()** | Kết quả yêu cầu đóng Channel | Peer đã hoàn tất giao dịch nghiệp vụ trước khi đóng |
| **channel.closeFuture()** | Tín hiệu Channel **đã đóng** | Một kết quả ghi cụ thể trước đó có thành công hay không |

### write(...) và flush() là hai thao tác liên quan nhưng khác nhau

Netty cho phép gom nhiều lần ghi trước khi flush:

~~~java
ChannelFuture first = channel.write(firstMessage);
ChannelFuture second = channel.write(secondMessage);
channel.flush();

first.addListener((io.netty.channel.ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("first write failed: " + f.cause());
    }
});
second.addListener((io.netty.channel.ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        System.err.println("second write failed: " + f.cause());
    }
});
~~~

**channel.write(...)** có thể trả về một future đang pending và thông điệp còn trong hàng đợi outbound cho tới khi được flush. **channel.flush()** không trả về ChannelFuture của riêng nó; cần quan sát **future của từng lần write**. Một lời gọi ghi có thể lỗi sớm, nên không được khẳng định rằng mọi future đều chờ đến flush mới hoàn tất.

**ctx.writeAndFlush(...)** bắt đầu hành trình outbound **từ vị trí ChannelHandlerContext hiện tại**; **channel.writeAndFlush(...)** đi từ đuôi pipeline. Khác biệt này ảnh hưởng những outbound handler nào nhìn thấy message và do đó handler nào sẽ tiếp nhận **ChannelPromise**.

## 7. Thành công ở tầng nào? Phân biệt write, TLS và ACK ứng dụng

Khi **ChannelFuture của writeAndFlush thành công**, ta biết thao tác **ghi theo ngữ nghĩa Netty/transport** đã được hoàn tất thành công. Với TCP, kết quả thường tương ứng việc dữ liệu đã được chuyển khỏi hàng đợi ghi của Netty tới hệ thống I/O cục bộ. Nó **không chứng minh**:

- Máy nhận vẫn đang chạy và đã đọc payload.
- Decoder của máy nhận đã phân tích thành một frame hoàn chỉnh.
- Ứng dụng phía nhận đã lưu vào database hoặc xử lý nghiệp vụ.
- Đầu nhận đã phản hồi một ACK nghiệp vụ.

~~~mermaid
sequenceDiagram
    participant A as Client Netty
    participant O as Local transport
    participant B as Server Netty
    participant D as Business service
    A->>O: writeAndFlush(request)
    O-->>A: ChannelFuture write success
    Note over A: Chỉ là local I/O completion
    O->>B: bytes qua mạng (có thể trễ/lỗi)
    B->>D: decode và xử lý request
    D-->>B: kết quả nghiệp vụ
    B-->>A: response / application ACK
    Note over A: ACK là một thông điệp khác cần parse và correlate
~~~

**Đối với UDP**, kết quả ghi thành công càng không có nghĩa datagram chắc chắn đến nơi: UDP không cung cấp ACK và retransmission như TCP.

**Đối với TLS**, Netty sử dụng **SslHandler** với các future riêng cho quá trình bắt tay TLS (**handshakeFuture()**). Thành công của **TCP connectFuture** không đồng nghĩa **TLS handshake đã thành công**. Tương tự, một future ghi thành công không thay thế kiểm tra certificate hoặc xác nhận nghiệp vụ. Mỗi tầng có một sự kiện kết thúc riêng.

Ví dụ ứng dụng thanh toán cần biết “giao dịch đã ghi nhận” phải chờ response/ACK ứng dụng mang **request ID hoặc transaction ID** và xử lý idempotency; không thể lấy **ChannelFuture.isSuccess()** làm bằng chứng đã chuyển tiền.

## 8. ChannelPromise: ai đặt kết quả và đặt lúc nào?

Một **ChannelPromise** có thể được tạo qua **channel.newPromise()**. Nó dùng khi một thao tác cần một đối tượng completion do người triển khai kiểm soát. Hai nhóm phương thức chính:

~~~java
ChannelPromise promise = channel.newPromise();

// Bên thực thi thao tác, trên nhánh thành công:
promise.setSuccess();
// Hoặc nếu cần tránh exception khi promise đã hoàn tất:
boolean markedSuccess = promise.trySuccess();

// Trên nhánh lỗi (chỉ một nhánh được kết thúc promise):
// promise.setFailure(cause);
// boolean markedFailure = promise.tryFailure(cause);
~~~

Ví dụ trên **chỉ minh họa API**, không phải chương trình chạy các dòng success rồi failure liên tiếp. Trong hoạt động thật, **chỉ một kết quả cuối cùng** được phép thắng. **setSuccess/setFailure** có thể ném exception nếu promise đã hoàn tất; **trySuccess/tryFailure** trả về **false** khi không thể hoàn tất nó nữa.

### Lý do ChannelPromise xuất hiện trong outbound handler

Khi một outbound handler nhận yêu cầu ghi, Netty gọi:

~~~java
void write(
    ChannelHandlerContext ctx,
    Object msg,
    ChannelPromise promise
) throws Exception;
~~~

Handler có ba cách xử lý chính:

1. **Chuyển tiếp ghi:** gọi **ctx.write(msg, promise)**, để các handler phía sau và transport chịu trách nhiệm hoàn tất **promise gốc**.
2. **Từ chối trước khi ghi:** giải phóng ownership của **msg** nếu cần, rồi gọi **promise.tryFailure(cause)**.
3. **Tự thực hiện thao tác bất đồng bộ thay thế:** chỉ hoàn tất promise khi thao tác thật hoàn thành; bảo đảm mọi nhánh thành công, lỗi, hủy đều được xử lý và không làm mất/nhân đôi ownership.

**Không làm như sau:**

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);
    promise.setSuccess(); // SAI: transport có thể chưa ghi xong.
}
~~~

Sau khi **ctx.write(msg, promise)**, promise đã được chuyển cho tầng tiếp theo. Đánh dấu success ngay tại đây có thể tạo **thành công giả** và che khuất lỗi ghi xảy ra sau đó.

### Promise của caller khác future trả về như thế nào?

Khi ứng dụng chỉ gọi **channel.writeAndFlush(message)**, Netty tự cấp phát/quản lý completion và trả về ChannelFuture. Ứng dụng có thể chủ động tạo promise:

~~~java
ChannelPromise supplied = channel.newPromise();
channel.writeAndFlush(message, supplied);

supplied.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("Ghi thất bại: " + done.cause());
    }
});
~~~

Ở đây caller **tạo promise**, nhưng **không được tự setSuccess ngay sau writeAndFlush**: quyền hoàn tất thuộc về pipeline/transport thực hiện ghi. Lý do thường gặp để cung cấp promise thủ công là muốn kết hợp với logic của một handler/framework, không phải để ép operation “thành công”.

## 9. Ví dụ hoàn chỉnh: ghi phản hồi và giữ đúng ChannelPromise

Ví dụ sau là TCP line server dùng Netty 4.1.x. Một dòng UTF-8 kết thúc bằng newline tạo thành một request. Server phản hồi **ACK:** cộng nội dung dòng. Một outbound handler tên **MaxUtf8Reply** kiểm tra kích thước phản hồi; nếu lớn quá, nó **chủ động thất bại promise** để business handler nhận lỗi qua ChannelFutureListener.

Thêm dependency Netty 4.1.x phù hợp với dự án Java (ví dụ artifact **io.netty:netty-all** trong bài thực hành nhỏ) và đặt code vào **PromiseDemoServer.java**:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;

public final class PromiseDemoServer {
    static final int MAX_INBOUND_LINE = 256;
    static final int MAX_OUTBOUND_BYTES = 128;

    static final class MaxUtf8Reply extends ChannelOutboundHandlerAdapter {
        private final int limit;

        MaxUtf8Reply(int limit) {
            this.limit = limit;
        }

        @Override
        public void write(ChannelHandlerContext ctx,
                          Object msg,
                          ChannelPromise promise) {
            if (msg instanceof String) {
                int bytes = ((String) msg)
                    .getBytes(StandardCharsets.UTF_8).length;
                if (bytes > limit) {
                    // Handler nuốt message nên phải xử lý ownership.
                    // release(String) không làm gì; hữu ích khi generic.
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(new IllegalArgumentException(
                        "Outbound payload vượt giới hạn " + limit + " bytes"));
                    return;
                }
            }

            // Không tự gọi setSuccess(): tầng phía trước/transport
            // sẽ hoàn tất đúng promise sau khi thực hiện ghi.
            ctx.write(msg, promise);
        }
    }

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            ChannelFuture sent =
                ctx.writeAndFlush("ACK:" + request + "\n");

            sent.addListener((ChannelFutureListener) done -> {
                if (!done.isSuccess()) {
                    System.err.println(
                        "Không gửi được ACK: " + done.cause());
                    done.channel().close();
                }
            });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("line",
                                new LineBasedFrameDecoder(MAX_INBOUND_LINE))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Đặt guard gần ReplyHandler hơn encoder:
                            // outbound đi từ ReplyHandler -> guard -> encoder.
                            .addLast("guard",
                                new MaxUtf8Reply(MAX_OUTBOUND_BYTES))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            // Chỉ bind loopback để dễ thực hành.
            ChannelFuture bound = server.bind("127.0.0.1", 9000);
            bound.sync(); // Main thread được phép chờ kết quả bind.

            Channel listening = bound.channel();
            System.out.println("Listening: 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### Theo dõi đường đi của một lần ghi

Giả sử client gửi **ping\n**:

~~~text
TCP bytes
   |
   v
LineBasedFrameDecoder
   |
StringDecoder -> "ping"
   |
ReplyHandler: ctx.writeAndFlush("ACK:ping\n")
   |
   | ChannelFuture được trả lại cho ReplyHandler
   v
MaxUtf8Reply: kiểm tra 9 byte, chuyển ctx.write(msg, promise)
   |
StringEncoder: String -> ByteBuf UTF-8
   |
Transport: thực hiện ghi
   |
   +-- SUCCESS -----------> Promise success -> listener được gọi
   |
   +-- FAILURE -----------> Promise failure -> listener log và close
~~~

Nếu outbound String có kích thước vượt **128 byte**, **MaxUtf8Reply** chặn ngay trước encoder, gọi **tryFailure** và không chuyển xuống transport. Listener gắn với ChannelFuture ở **ReplyHandler** nhận được lỗi do **promise dùng xuyên suốt** qua outbound pipeline.

Điểm quan trọng về **thứ tự handler**: một lệnh **ctx.writeAndFlush(...)** phát từ ReplyHandler sẽ đi về phía đầu pipeline. Vì vậy guard được đặt **sau StringEncoder trong danh sách addLast** để nó nhận **String trước khi StringEncoder chuyển thành ByteBuf**. Đặt sai thứ tự có thể khiến guard chỉ nhìn thấy ByteBuf hoặc không chạy.

Server phục vụ ví dụ giao thức và promise; chưa cung cấp TLS, xác thực, rate limiting, idle timeout hay chính sách triển khai Internet công khai.

## 10. Kiểm thử success/failure bằng EmbeddedChannel

**EmbeddedChannel** thực thi pipeline trong bộ nhớ và giúp kiểm tra **promise được hoàn tất đúng** mà không bind socket thật. Test JUnit 5 dưới đây giả sử **PromiseDemoServer** và lớp test cùng package:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class PromiseDemoServerTest {
    @Test
    void writableMessageCompletesAndEncodes() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new PromiseDemoServer.MaxUtf8Reply(8)
        );
        ByteBuf output = null;

        try {
            ChannelPromise promise = channel.newPromise();
            channel.writeAndFlush("OK\n", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertTrue(promise.isSuccess());
            assertNull(promise.cause());

            output = channel.readOutbound();
            assertNotNull(output);
            assertEquals("OK\n",
                output.toString(StandardCharsets.UTF_8));
        } finally {
            if (output != null) {
                output.release();
            }
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedMessageFailsOriginalPromise() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new PromiseDemoServer.MaxUtf8Reply(8)
        );

        try {
            ChannelPromise promise = channel.newPromise();
            channel.writeAndFlush("123456789", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
            assertTrue(promise.cause() instanceof IllegalArgumentException);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Giải thích test:**

- Ở trường hợp hợp lệ, outbound guard chuyển tiếp **promise gốc**, encoder tạo ByteBuf và EmbeddedChannel ghi outbound. Test đọc ByteBuf và **release()** nó sau khi kiểm tra.
- Ở trường hợp quá kích thước, guard tự quyết định từ chối, trả lại thông tin lỗi trên **promise gốc**; không có ByteBuf outbound.
- **runPendingTasks()** giúp xử lý các tác vụ đã được xếp lịch trong EmbeddedChannel khi cần.
- Hai test tập trung vào **logic của pipeline**, không chứng minh thành công gửi dữ liệu thật qua TCP. Cần thêm test socket tích hợp, timeout, client chậm và đường đóng kết nối nếu đưa server vào vận hành.

### Tại sao test cần quan tâm ownership?

Khi **channel.writeAndFlush(ByteBuf)** nhận ownership của một ByteBuf outbound, ứng dụng không được tự gọi **release()** ngay sau lời gọi chỉ vì future chưa hoàn tất. Netty/pipeline có trách nhiệm giải phóng message phù hợp sau khi ghi hoặc thất bại. Khi test gọi **readOutbound()** của EmbeddedChannel, **test nhận ownership của ByteBuf trả về** và phải release nó.

Trong handler **nuốt một message** (không chuyển tiếp), handler phải release đối tượng có reference counting nếu nó sở hữu message đó, rồi báo failure hoặc success cho promise phù hợp. Nếu chỉ nhận **String**, việc release không có tác dụng, nhưng nguyên tắc ownership vẫn cần được ghi rõ để khi thay bằng **ByteBuf** không gây rò rỉ direct memory.

## 11. Phối hợp nhiều thao tác và quản lý vòng đời

### 11.1. Connect trước rồi mới write

Một lỗi phổ biến là lấy Channel của connectFuture rồi gửi ngay khi future còn pending. Cách rõ ràng là chuyển bước sau vào listener của kết nối:

~~~java
// Giả định bootstrap đã cấu hình group, Channel class và pipeline.
ChannelFuture connecting = bootstrap.connect("127.0.0.1", 9000);

connecting.addListener((io.netty.channel.ChannelFutureListener) connected -> {
    if (!connected.isSuccess()) {
        System.err.println("Connect failed: " + connected.cause());
        return;
    }

    io.netty.channel.Channel channel = connected.channel();
    ChannelFuture sent = channel.writeAndFlush(
        io.netty.buffer.Unpooled.copiedBuffer(
            "PING\n", java.nio.charset.StandardCharsets.UTF_8));

    sent.addListener((io.netty.channel.ChannelFutureListener) done -> {
        if (!done.isSuccess()) {
            System.err.println("Write failed: " + done.cause());
            done.channel().close();
        }
    });
});
~~~

Đoạn này minh họa **thứ tự phụ thuộc**; nó chưa bao gồm lifecycle của Bootstrap/EventLoopGroup và codec của client. Không shutdown EventLoopGroup ngay sau khi đăng ký listener nếu còn cần kết nối hoạt động.

### 11.2. Nhiều future không tạo thành một giao dịch nguyên tử

Giả sử ứng dụng phải ghi hai message **A** và **B**. Hai thao tác write có hai kết quả riêng; thành công của A không đồng nghĩa B chắc chắn thành công, và việc B thất bại không tự “thu hồi” A khỏi peer. Với một protocol cần atomicity hoặc xác nhận giao dịch, phải thiết kế **transaction ID, ACK, retry và idempotency** ở tầng ứng dụng.

**ChannelFuture** là cơ chế **hoàn tất thao tác I/O**, không phải trình quản lý giao dịch phân tán.

### 11.3. Từ Netty Future sang CompletableFuture

Khi cần tương tác với thư viện dùng **CompletableFuture**, có thể viết adapter theo kết quả:

~~~java
java.util.concurrent.CompletableFuture<Void> completion =
    new java.util.concurrent.CompletableFuture<>();

ChannelFuture write = channel.writeAndFlush(message);
write.addListener((io.netty.channel.ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        completion.complete(null);
    } else if (done.isCancelled()) {
        completion.cancel(false);
    } else {
        completion.completeExceptionally(done.cause());
    }
});
~~~

Adapter này chỉ chuyển **kết quả quan sát**. Hủy **CompletableFuture** không mặc nhiên hủy thao tác Netty, và completion thành công vẫn chỉ là **thành công ở tầng ghi**. Nếu chain **thenApply/whenComplete** sau đó làm việc nặng, cần chọn executor và tránh đưa blocking work vào EventLoop một cách vô ý.

### 11.4. Giới hạn thời gian và hủy

Thao tác bất đồng bộ cũng có thể kéo dài quá mức mong muốn. Khi cần deadline, phải xác định chính xác **đang timeout thao tác nào**:

- **Connect timeout:** giới hạn thời gian thiết lập kết nối, thường cấu hình bằng **ChannelOption.CONNECT_TIMEOUT_MILLIS** cho client.
- **Write timeout:** giới hạn một thao tác ghi bị treo, có thể dùng **WriteTimeoutHandler** theo ngữ cảnh pipeline.
- **Read/idle timeout:** hạn chế kết nối không hoạt động với **ReadTimeoutHandler/IdleStateHandler** khi thích hợp.
- **Application request timeout:** chờ **phản hồi nghiệp vụ** có request ID; cần tự hoàn tất promise/future nghiệp vụ tương ứng khi response đến hoặc hết hạn.
- **TLS handshake timeout:** theo dõi riêng **SslHandler.handshakeFuture()** và cấu hình timeout TLS.

Một timeout ở tầng ghi không có nghĩa chắc chắn peer chưa nhận gì. Khi có retry, cần làm rõ idempotency và trạng thái không chắc chắn của thao tác trước đó.

## 12. Kết hợp Future/Promise với backpressure

Viết bất đồng bộ giúp **không chặn EventLoop**, nhưng không tự ngăn ứng dụng sinh dữ liệu nhanh hơn socket có thể gửi.

~~~mermaid
flowchart TD
    A["Ứng dụng tạo message"] --> B{"channel.isWritable()?"}
    B -->|Có| C["write / flush"]
    C --> D["ChannelFuture pending"]
    D --> E{"Hoàn tất?"}
    E -->|Success| F["Cập nhật metric local write"]
    E -->|Failure| G["Log / policy retry / đóng"]
    B -->|Không| H["Giảm nguồn phát / đợi có giới hạn / từ chối"]
    H --> I["channelWritabilityChanged: đánh giá lại"]
~~~

**Channel.isWritable()** và **WriteBufferWaterMark** báo trạng thái hàng đợi ghi của Channel theo ngưỡng đã cấu hình. Chúng **không bảo đảm** lời gọi write tiếp theo sẽ luôn thành công, cũng không phải ACK từ peer.

Những nguyên tắc quan trọng:

1. **Không tạo vô hạn ChannelFuture rồi giữ tất cả trong một List.** Mỗi message và callback giữ tài nguyên; outstanding work không giới hạn có thể làm tăng heap/direct memory.
2. **Giới hạn số lượng message/byte đang chờ.** Kết hợp watermark với giới hạn ở tầng ứng dụng và cơ chế điều tiết nguồn phát.
3. **Quan sát failure thực sự.** Gắn listener hoặc cung cấp chính sách xử lý lỗi; đừng chỉ gọi writeAndFlush rồi bỏ qua kết quả đối với thao tác quan trọng.
4. **Đừng block để chờ writable.** Dùng sự kiện **channelWritabilityChanged** hoặc cơ chế queue có giới hạn, tránh **while (!channel.isWritable())** chiếm EventLoop.
5. **Release ByteBuf đúng hợp đồng ownership.** Nơi tạo message chỉ được giữ tham chiếu thêm nếu đã **retain()** phù hợp; đừng vừa giao message cho pipeline vừa release sớm.

Khi có nhiều Channel trên cùng EventLoop, một listener hoặc handler blocking có thể ảnh hưởng **mọi Channel** do EventLoop ấy phục vụ. Vì vậy thực hành Future/Promise đúng không chỉ là viết listener; nó còn là **giữ callback ngắn và đảm bảo backpressure**.

## 13. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| EventLoop đứng hoặc xuất hiện **BlockingOperationException** | Gọi **sync/await/get** trong callback | Dùng **addListener**, offload blocking work |
| Future **isSuccess() == false** nhưng **cause() == null** | Future vẫn pending | Kiểm tra **isDone()**, đợi listener |
| Listener ghi báo success nhưng client không trả lời | Write success chỉ xác nhận local I/O | Cần response/ACK ứng dụng, timeout và correlation |
| Handler ghi nhưng future không hoàn tất | Handler nuốt msg mà không hoàn tất promise, hoặc write chưa flush | Chuyển tiếp **ctx.write(msg, promise)**; flush và xử lý mọi nhánh |
| Thất bại bất ngờ hoặc **IllegalStateException** khi set result | Promise bị hoàn tất hai lần | Xác định đúng owner; dùng **trySuccess/tryFailure** khi phù hợp |
| Direct memory tăng cao khi nhiều write pending | Backpressure kém, giữ ByteBuf sai ownership | Giới hạn queue, kiểm tra watermark, retain/release đúng |
| Promise thành công trước khi transport ghi | Handler gọi **setSuccess** ngay sau **ctx.write** | Bỏ setSuccess sớm, chuyển tiếp promise cho transport |
| Connect future thành công nhưng TLS lỗi | TCP và TLS có hai giai đoạn khác nhau | Theo dõi **SslHandler.handshakeFuture()** riêng |

### Phân biệt Future với Promise nghiệp vụ

Ứng dụng có thể tự duy trì **Promise<Response>** (hoặc **CompletableFuture<Response>**) cho một request cần response từ peer. Promise đó được hoàn tất khi **decoder nhận response đúng correlation ID**, không phải khi writeFuture thành công. Nếu bên nhận trả về lỗi nghiệp vụ, promise ứng dụng có thể hoàn tất thất bại dù writeFuture đã thành công.

Một ứng dụng có thể có đồng thời:

~~~text
connectFuture   -> TCP connection established
tlsFuture       -> TLS handshake complete
writeFuture     -> local transport write complete
responseFuture  -> received and validated application response
businessFuture  -> local business transaction complete
~~~

Các future có **chủ sở hữu, thời hạn, kết quả và chính sách lỗi khác nhau**. Việc phân biệt ranh giới này là cơ sở xây dựng protocol đáng tin cậy.

## 14. Bài tập thực hành

### Bài tập A — Quan sát pending, success và failure

Sử dụng **EmbeddedChannel** từ mục 10. Tạo **ChannelPromise** trước khi gọi **writeAndFlush**, ghi lại **isDone/isSuccess** trước và sau thao tác. Kiểm tra:

- Message **"OK\n"** tạo outbound ByteBuf và promise success.
- Message **"123456789"** vượt giới hạn 8 byte, không tạo outbound ByteBuf và promise failure.
- Bổ sung **addListener** trước thao tác và sau khi thao tác đã hoàn tất; xác nhận cả hai đều nhận kết quả cuối cùng mà không cần busy-wait.

### Bài tập B — Sửa handler bị sai

Một outbound handler làm như sau:

~~~java
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);
    promise.trySuccess();
}
~~~

Giải thích vì sao logic này nguy hiểm dù **trySuccess()** không ném exception khi promise đã xong. Sửa bằng cách **chuyển tiếp nguyên promise** mà không tự đánh dấu completion, và thêm test cho tình huống decoder/encoder hoặc transport trả lỗi.

### Bài tập C — Phân biệt local write với ACK

Thiết kế một request dạng **requestId + payload**. Client ghi request, theo dõi **writeFuture**; server xử lý và trả response có **requestId** tương ứng. Vẽ trình tự khi **writeFuture success nhưng response mất**, đề xuất timeout/retry và chính sách idempotency.

### Bài tập D — Chống quá tải

Giả sử server tạo 50.000 response mỗi giây nhưng một số client chỉ đọc 100 response mỗi giây. Thiết kế giới hạn tổng số byte đang chờ theo Channel; sử dụng **isWritable**, **WriteBufferWaterMark**, **channelWritabilityChanged** và cơ chế drop/reject phù hợp. Không dùng sync/await để “chờ cho đủ chỗ” trong EventLoop.

### Câu hỏi tự đánh giá

1. **ChannelPromise** khác **ChannelFuture** ở khả năng nào? Bên nào nên gọi **setFailure**?
2. Khi nào **isDone() == true** nhưng **isSuccess() == false**?
3. Vì sao **!isSuccess()** không tự chứng minh một thao tác đã thất bại?
4. **sync()** khác **await()** về cách xử lý nguyên nhân lỗi như thế nào?
5. Khi một outbound handler gọi **ctx.write(msg, promise)**, tại sao không được gọi tiếp **promise.setSuccess()** ngay lập tức?
6. **ChannelFuture** của write thành công có chứng minh ứng dụng phía kia đã xử lý dữ liệu không? Vì sao?
7. Trong pipeline có cả StringEncoder và guard kiểm tra String, cần đặt chúng theo thứ tự nào để guard nhận String khi ghi từ business handler?
8. Khi chuyển ByteBuf sang thao tác ghi bất đồng bộ, nguyên tắc ownership và reference counting là gì?
9. **TLS handshake future**, **write future** và **response future** có thể có ba kết quả khác nhau không?
10. Vì sao phải kết hợp **ChannelFuture listener** với **backpressure** khi tải lớn?

**Tiêu chí hoàn thành:** Người học xử lý được kết quả của thao tác Netty bằng listener mà không chặn EventLoop, truyền và hoàn tất **ChannelPromise** đúng quyền sở hữu trong outbound pipeline, kiểm thử hai nhánh thành công/thất bại bằng **EmbeddedChannel**, và phân biệt rõ **hoàn tất ghi cục bộ** với **xác nhận nghiệp vụ của peer**.

### Tài liệu tra cứu

- **Netty 4.1 API:** **ChannelFuture**, **ChannelFutureListener**, **ChannelPromise**, **Channel**, **ChannelHandlerContext**.
- **Netty 4.1 API:** **ChannelOutboundHandlerAdapter**, **DefaultChannelPromise**, **EmbeddedChannel**, **ReferenceCountUtil**.
- **Netty 4.1 API:** **WriteBufferWaterMark**, **SslHandler**, **WriteTimeoutHandler**.
