# ChannelPromise và quyền hoàn tất kết quả

> **Chương:** Future và Promise  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Hiểu bên nào được phép hoàn tất ChannelPromise, cách truyền promise qua các outbound handler và ngăn mất tín hiệu hoàn tất khi ghi dữ liệu bất đồng bộ.

Trong Netty, việc gọi **Channel.writeAndFlush(message)** không buộc luồng hiện tại chờ đến lúc thao tác ghi hoàn thành. Lệnh gọi trả ngay một **ChannelFuture** để người gọi theo dõi kết quả. Ở phía triển khai thao tác, Netty dùng **ChannelPromise** để ghi nhận **thành công, thất bại hoặc hủy** của chính thao tác đó.

Điểm khó không phải chỉ biết gọi **setSuccess()** hay **setFailure()**, mà là **xác định ai sở hữu quyền hoàn tất**. Một outbound handler chỉ quan sát hoặc chuyển đổi thông điệp phải truyền đúng promise xuống handler phía trước. Nếu handler từ chối thông điệp, nó phải kết thúc promise bằng kết quả phù hợp. Nếu một thao tác tách thành nhiều lệnh ghi, promise của người gọi phải đại diện cho kết quả tổng hợp, không được báo thành công ngay sau khi xếp hàng.

Bài học thuộc **RUNTIME_NETWORK_ENGINE_NETTY**, phục vụ phát triển client/server mạng bất đồng bộ với **EventLoop**, **ChannelPipeline**, handler, codec và TCP/UDP. Các nguyên tắc về Future/Promise có liên hệ trực tiếp với quản lý **ByteBuf/reference counting**, **backpressure**, **TLS**, kiểm thử **EmbeddedChannel** và tránh chặn EventLoop.

**Sau bài này, người học cần:**

1. Phân biệt **ChannelFuture**, **ChannelPromise**, **Promise<Void>** và **ChannelFutureListener**.
2. Giải thích ý nghĩa của **isDone**, **isSuccess**, **cause** và **isCancelled**.
3. Xác định **owner của completion** ở từng tầng: caller, outbound handler, transport.
4. Chuyển tiếp **cùng ChannelPromise** khi không thay đổi hợp đồng write.
5. Hoàn tất promise khi từ chối/tiêu thụ thông điệp, xử lý đúng **ByteBuf ownership**.
6. Tổng hợp nhiều lần ghi mà không hoàn tất promise gốc quá sớm.
7. Kiểm thử các đường thành công/thất bại/cancellation bằng **EmbeddedChannel**.

## 1. Tại sao I/O bất đồng bộ cần hai phía của kết quả?

Một lệnh ghi TCP có thể chưa hoàn thành khi phương thức **write** trả về. Dữ liệu có thể phải chờ EventLoop, đi qua nhiều encoder, xếp vào outbound buffer, rồi được transport ghi dần.

~~~mermaid
sequenceDiagram
    participant Caller as Caller / application
    participant Pipeline as Outbound pipeline
    participant Transport as Netty transport
    Caller->>Pipeline: writeAndFlush(message)
    Pipeline-->>Caller: ChannelFuture
    Pipeline->>Transport: write(message, promise)
    Note over Transport: Bất đồng bộ: queue, write, flush
    Transport-->>Pipeline: Hoàn tất promise thành công/thất bại
    Pipeline-->>Caller: Future listener nhận kết quả
~~~

Hai đối tượng thể hiện **hai quyền tương ứng**:

- **ChannelFuture:** phía theo dõi có thể xem trạng thái, đăng ký listener, hoặc chờ nếu đang ở luồng được phép chờ. Nó **không** cung cấp API cho ứng dụng tự tùy tiện sửa kết quả của thao tác I/O.
- **ChannelPromise:** một Future **có khả năng hoàn tất**, được truyền cho tầng đang thực hiện thao tác hoặc tầng có trách nhiệm quyết định kết quả. Nó bổ sung những phương thức như **setSuccess**, **trySuccess**, **setFailure**, **tryFailure**.

Một ChannelPromise cũng **là một ChannelFuture**, nên có thể đăng ký listener và hỏi trạng thái trên chính promise. Điểm thiết kế là **chia quyền quan sát và quyền thay đổi trạng thái**, không phải hai tiến trình khác nhau.

## 2. ChannelFuture, ChannelPromise và Promise<Void>

Các API chính trong Netty 4.1.x:

| API | Vai trò | Ví dụ |
| --- | --- | --- |
| **io.netty.channel.ChannelFuture** | Future gắn với một thao tác của Channel; quan sát trạng thái hoàn tất | Future từ **bind**, **connect**, **writeAndFlush**, **close** |
| **io.netty.channel.ChannelPromise** | ChannelFuture có quyền điều khiển trạng thái hoàn tất; đồng thời là **Promise<Void>** | Promise được truyền vào **ChannelOutboundHandler.write** |
| **io.netty.util.concurrent.Promise<V>** | Promise tổng quát có kiểu kết quả **V** | **DefaultPromise<Result>** cho một tác vụ bất đồng bộ ngoài Channel |
| **ChannelFutureListener** | Callback được gọi khi ChannelFuture hoàn tất | Ghi metric, xử lý write failure, đóng Channel |
| **ChannelProgressivePromise** | Promise phục vụ tác vụ có tín hiệu tiến độ, khi API hỗ trợ | Theo dõi tiến độ của một số thao tác dài |

**ChannelPromise biểu diễn kết quả kiểu Void**: một thao tác write có thể thành công/thất bại, nhưng bản thân nó không trả về phản hồi nghiệp vụ của peer. Với một request ứng dụng muốn nhận dữ liệu phản hồi, bạn cần cơ chế bổ sung như map **requestId → Promise<Response>** hoặc **CompletableFuture<Response>** gắn với handler inbound.

### Trạng thái kết quả

~~~text
             PENDING
            /   |    \
           v    v     v
        SUCCESS FAILURE CANCELLED
          (kết quả đã chốt, không thể hoàn tất lần hai)
~~~

| Kiểm tra | Ý nghĩa |
| --- | --- |
| **future.isDone()** | Đã hoàn tất theo một trong các nhánh terminal; không đồng nghĩa thành công |
| **future.isSuccess()** | Đã hoàn tất thành công |
| **future.cause()** | Nguyên nhân khi thao tác thất bại; cần xét trạng thái trước khi đọc |
| **future.isCancelled()** | Future đã chuyển trạng thái hủy |
| **future.isCancellable()** | Tại thời điểm kiểm tra còn có thể hủy không |
| **future.await(...)** | Đợi Future hoàn tất, có thể chặn luồng |
| **future.sync()** | Đợi và ném lại lỗi thao tác nếu thất bại; cũng có thể chặn |

Ví dụ quan sát kết quả không chặn:

~~~java
ChannelFuture future = channel.writeAndFlush("HELLO\n");

future.addListener((ChannelFutureListener) completed -> {
    if (completed.isSuccess()) {
        System.out.println("Netty hoàn tất thao tác ghi");
    } else if (completed.isCancelled()) {
        System.err.println("Future đã bị hủy");
    } else {
        System.err.println("Write failed: " + completed.cause());
    }
});
~~~

Một Future đã **isDone() == true** có thể đang ở nhánh failure hoặc cancelled. Đừng viết logic kiểu **if (future.isDone()) { success(); }**.

### Netty Promise khác java.util.concurrent.CompletableFuture thế nào?

**ChannelFuture/ChannelPromise** gắn với Channel và hệ executor của Netty, thường được dùng trong **ChannelPipeline**. **CompletableFuture<T>** thuộc Java standard library, tiện cho chuỗi tác vụ và kết quả nghiệp vụ có kiểu T. Chúng không hoán đổi trực tiếp mà không cần chuyển trạng thái và quy tắc executor. Một callback **CompletableFuture.whenComplete** có thể chạy trên thread của bên hoàn tất; nếu nó sửa trạng thái chỉ thuộc EventLoop, phải điều phối về executor phù hợp.

## 3. Quyền hoàn tất kết quả: ai được gọi setSuccess/setFailure?

**Quy tắc cốt lõi:** Trong một nhánh xử lý, phải xác định **một đường hoàn tất có thẩm quyền**. Các tầng khác có thể **quan sát** hoặc **chuyển giao** promise, nhưng không được tự báo thành công trước khi tầng thực sự chịu trách nhiệm đã xử lý kết quả.

Một ví dụ write thông thường:

~~~text
Application (quan sát ChannelFuture)
        |
        | channel.writeAndFlush(msg)
        v
OutboundHandler A (quan sát/log)
        |
        | ctx.write(msg, samePromise)
        v
Encoder B (chuyển đổi msg)
        |
        | ctx.write(encoded, samePromise)
        v
Head / transport (thực hiện ghi)
        |
        +-- hoàn tất promise sau khi ghi thành công/thất bại
~~~

| Chủ thể | Trách nhiệm | Có nên tự hoàn tất promise? |
| --- | --- | --- |
| **Caller ứng dụng** | Gửi thông điệp, lắng nghe future, xử lý kết quả | **Không** nếu Netty đang thực hiện lệnh ghi |
| **Handler chỉ logging/metric** | Quan sát và forward | **Không**; chuyển cùng promise |
| **Encoder chuyển một message thành một outbound message** | Chuyển đổi, forward, giải phóng input theo hợp đồng codec | Thường **không** tự báo success; để downstream hoàn tất |
| **Handler từ chối request trước khi ghi** | Ngăn lệnh đi tiếp, giải phóng message còn sở hữu | **Có:** hoàn tất failure phù hợp |
| **Handler chủ động tiêu thụ/drop theo hợp đồng** | Quyết định kết thúc operation tại đây | **Có:** success hoặc failure tùy hợp đồng, không để pending |
| **Handler chia một message thành nhiều write** | Tạo nhiều child futures và tổng hợp kết quả | **Có quyền hoàn tất aggregate**, nhưng chỉ sau khi có kết quả cần thiết |
| **Transport/handler cuối thực hiện I/O** | Ghi tới outbound buffer/OS theo contract | Là nơi thường hoàn tất promise của write thông thường |

**Không có “mặc định sẽ hoàn tất hộ” nếu handler nuốt lệnh write.** Một handler override **write(...)** nhưng không forward và cũng không hoàn tất promise sẽ khiến Future của caller treo, kéo theo callback không chạy, timeout giả và tài nguyên pending không được dọn.

### Đừng báo success ngay khi vừa enqueue

~~~java
// SAI: callback ghi vẫn chưa đi qua transport, nhưng báo thành công sớm.
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    promise.setSuccess();         // Báo success quá sớm.
    ctx.write(msg, promise);      // Downstream sẽ không thể hoàn tất lần nữa.
}
~~~

Mã sai có thể làm caller cho rằng write thành công ngay cả khi encoder/transport sau đó thất bại. Lần hoàn tất thứ hai có thể ném lỗi hoặc bị từ chối, và cả quy tắc xử lý lỗi bị phá vỡ.

**Mã đúng cho một handler chuyển tiếp:**

~~~java
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise promise) {
    ctx.write(msg, promise);      // Không hoàn tất ở tầng không sở hữu kết quả.
}
~~~

### Đừng tạo promise mới rồi bỏ quên promise gốc

~~~java
// SAI: tạo future khác nhưng caller vẫn đang chờ originalPromise.
@Override
public void write(ChannelHandlerContext ctx, Object msg,
                  ChannelPromise originalPromise) {
    ctx.write(msg, ctx.newPromise()); // originalPromise vẫn pending.
}
~~~

Nếu cần dùng child promise vì một thao tác phức tạp, bạn phải **liên kết kết quả child về originalPromise** theo chính sách tổng hợp (xem mục 8). Với một lệnh ghi chuyển tiếp bình thường, dùng **cùng promise nhận được** là đơn giản và chính xác nhất.

## 4. setSuccess/trySuccess và setFailure/tryFailure

ChannelPromise có các phương thức hoàn tất được sử dụng theo mục đích khác nhau:

| Phương thức | Nếu promise chưa hoàn tất | Nếu promise đã hoàn tất |
| --- | --- | --- |
| **promise.setSuccess()** | Ghi nhận success, kích hoạt listener | Ném **IllegalStateException** |
| **promise.trySuccess()** | Ghi nhận success, trả **true** | Trả **false**, không ghi đè |
| **promise.setFailure(cause)** | Ghi nhận failure, kích hoạt listener | Ném **IllegalStateException** |
| **promise.tryFailure(cause)** | Ghi nhận failure, trả **true** | Trả **false**, không ghi đè |

Các biến thể có tham số Void hoặc kiểu generic có tồn tại trong Promise API. Với **ChannelPromise**, thường dùng **setSuccess()/trySuccess()** không tham số khi hợp đồng yêu cầu kết quả Void.

~~~java
ChannelPromise promise = channel.newPromise();

boolean first = promise.tryFailure(
    new IllegalStateException("validation failed"));
boolean second = promise.trySuccess();

System.out.println(first);  // true
System.out.println(second); // false: failure đã được chốt.
~~~

Đây là ví dụ minh họa **Promise chưa được đưa vào một lệnh write**. Nó chỉ kiểm tra cơ chế hoàn tất; không được dùng cách này để đổi kết quả của một Future thực sự đang do transport sở hữu.

### Tại sao dùng tryFailure trong callback cạnh tranh?

Một request có thể có nhiều nhánh hoàn tất:
- Kết quả I/O trả về thành công.
- Timeout của ứng dụng xảy ra trước.
- Channel đóng.
- Người dùng hủy request.

Các nhánh này có thể gần như đồng thời. Dùng **trySuccess/tryFailure** cho một Promise do **ứng dụng thực sự sở hữu** cho phép nhánh đầu tiên chốt trạng thái; nhánh còn lại thấy **false** và không báo lỗi do hoàn tất hai lần. **Nhưng điều này không tự hủy các tác vụ I/O còn chạy**: ứng dụng vẫn phải dọn pending map, timer và tài nguyên do từng nhánh giữ.

**Phân biệt:** Promise là một **cổng trạng thái một lần** (*single terminal transition*), không phải phép transaction hoặc cơ chế đồng bộ toàn bộ nghiệp vụ. Kết quả được chốt một lần không có nghĩa chỉ một callback/tác vụ được phép hoạt động ở phần còn lại của chương trình.

## 5. Chuyển tiếp ChannelPromise đúng cách trong ChannelPipeline

Giả sử pipeline có thứ tự từ Head tới Tail:

~~~text
HEAD / transport
    -> StringEncoder          (outbound, String -> ByteBuf)
    -> WriteMetricsHandler    (outbound, đo thời gian/lỗi)
    -> LimitOutboundHandler   (outbound, từ chối message quá lớn)
    -> BusinessHandler        (inbound, gọi ctx.writeAndFlush)
TAIL
~~~

Khi **BusinessHandler** gọi **ctx.writeAndFlush(String)**, outbound đi ngược qua LimitOutboundHandler, WriteMetricsHandler, StringEncoder rồi đến transport. Tại mỗi tầng, **ChannelPromise là của cùng một thao tác logic**.

### Handler chỉ quan sát: giữ nguyên promise

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class WriteMetricsHandler extends ChannelDuplexHandler {
    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        long startNanos = System.nanoTime();

        // Chỉ đăng ký quan sát; không tự hoàn tất promise.
        // Void promise không hỗ trợ listener theo cách thông thường.
        if (!promise.isVoid()) {
            promise.addListener((ChannelFutureListener) future -> {
                long elapsedNanos = System.nanoTime() - startNanos;
                if (future.isSuccess()) {
                    System.out.println("Write complete in ns=" + elapsedNanos);
                } else {
                    System.err.println("Write failed in ns=" + elapsedNanos
                        + ", cause=" + future.cause());
                }
            });
        }

        // Chuyển đúng msg + đúng promise về outbound handler phía Head.
        ctx.write(msg, promise);
    }
}
~~~

**Chú ý:**
- **ctx.write(msg, promise)** chuyển thao tác tới outbound handler trước context hiện tại.
- **ctx.channel().write(msg)** bắt đầu lại từ Tail, có thể đi qua chính handler này một lần nữa và gây vòng lặp/ghi trùng.
- **ChannelPromise.addListener** không thay đổi quyền sở hữu completion; đây là cách quan sát trạng thái.
- **write(...)** và **flush(...)** là hai thao tác khác nhau. Trong handler override **write**, thông thường chỉ forward write. **flush** do outbound pipeline tiếp tục truyền khi caller gọi writeAndFlush.

Một lỗi dễ mắc là dùng **promise.setSuccess()** để biểu thị “metric đã được ghi”. Điều đó làm Future của **lệnh network write** hoàn tất trước, đánh tráo ý nghĩa của promise. Metric có thành công hay không là trách nhiệm khác, không được chiếm completion của network write.

### Handler biến đổi một message thành một message

Khi encoder nhận một String và tạo ByteBuf tương ứng, nguyên tắc vẫn là **chuyển cùng promise** về phía transport; không cần tự tạo một Promise độc lập nếu thao tác outbound không đổi về số lượng/ý nghĩa kết quả.

~~~java
// Ví dụ handler có trách nhiệm biến đổi String thành một ByteBuf.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    if (!(msg instanceof String)) {
        ctx.write(msg, promise);
        return;
    }

    // Trường hợp đầy đủ cần áp dụng quy tắc exception và ownership
    // của buffer theo từng bước, giống cách encoder chuẩn Netty làm.
    ByteBuf encoded = io.netty.buffer.Unpooled.copiedBuffer(
        (String) msg, java.nio.charset.StandardCharsets.UTF_8);

    ctx.write(encoded, promise); // Outbound nhận quyền sở hữu encoded.
}
~~~

Đoạn này minh họa đường chuyển một thông điệp; để triển khai encoder sản xuất, ưu tiên **MessageToByteEncoder/MessageToMessageEncoder** và giới hạn kích thước dữ liệu. Nếu có exception sau khi allocate nhưng trước khi bàn giao ByteBuf, phải release buffer còn thuộc handler; khi đã bàn giao thành công, không tự release cùng reference.

### Từ chối message: không forward, nhưng phải hoàn tất promise

Nếu validator của một outbound handler phát hiện thông điệp không hợp lệ, nó **sở hữu nhánh kết thúc operation tại đây**. Cần có hai hành động:

1. **Release** thông điệp nếu đây là đối tượng reference-counted mà handler đã nhận và quyết định không chuyển tiếp.
2. **Hoàn tất Promise bằng failure**, báo chính xác rằng write này không được chấp nhận.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class LimitOutboundHandler extends ChannelOutboundHandlerAdapter {
    private final int maxChars;

    LimitOutboundHandler(int maxChars) {
        this.maxChars = maxChars;
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        if (msg instanceof String
                && ((String) msg).length() > maxChars) {
            ReferenceCountUtil.release(msg); // String không cần release.
            promise.tryFailure(new IllegalArgumentException(
                "Outbound message vượt maxChars=" + maxChars));
            return; // Không chuyển đến encoder/transport.
        }
        ctx.write(msg, promise);
    }
}
~~~

Với đoạn này, **String** không dùng reference counting nên release là no-op. Dù vậy, gọi **ReferenceCountUtil.release(msg)** minh họa một quy tắc bắt buộc nếu validator sau này từ chối ByteBuf hoặc một đối tượng **ReferenceCounted**.

**Thận trọng về định nghĩa giới hạn:** **String.length()** đếm đơn vị UTF-16, không phải byte UTF-8 được gửi trên mạng. Nếu chính sách là “tối đa N byte”, phải tính độ dài **sau encoding** hoặc thiết kế giới hạn tại bước codec theo byte. Nếu validator từ chối dữ liệu vì một luật nghiệp vụ, phải trả nguyên nhân phù hợp và không làm mất promise của caller.

### Không được “drop âm thầm”

~~~java
// SAI: vừa làm rò rỉ ByteBuf nếu msg reference-counted,
// vừa khiến ChannelFuture của caller có thể không bao giờ kết thúc.
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    if (shouldDrop(msg)) {
        return;
    }
    ctx.write(msg, promise);
}
~~~

Nếu yêu cầu nghiệp vụ thật sự cho phép “drop và coi như đã xử lý”, handler phải **release thông điệp** còn sở hữu và **hoàn tất success theo hợp đồng đã công bố**. Nhưng **không nên báo success cho một message mà caller kỳ vọng đã được ghi xuống socket**. Khi drop đồng nghĩa từ chối, dùng **failure**.

## 6. Quyền sở hữu ChannelPromise gắn với quyền sở hữu message

Trong outbound handler, Netty trao cho bạn đồng thời:
- **msg:** đối tượng cần ghi; có thể là String, ByteBuf, DatagramPacket hoặc một message do ứng dụng định nghĩa.
- **promise:** trạng thái kết quả mà caller đang theo dõi.

Khi bạn **forward** bằng **ctx.write(msg, promise)**, bạn thường **bàn giao cả quyền xử lý message lẫn quyền hoàn tất thao tác** cho các tầng phía trước. Khi bạn **giữ lại để thực hiện bất đồng bộ**, bạn phải giữ message còn hợp lệ và có cách hoàn tất promise ở tất cả đường: thành công, thất bại, timeout, Channel đóng, executor bị từ chối.

| Nhánh xử lý | Message ownership | Promise ownership |
| --- | --- | --- |
| Forward bình thường | Chuyển giao cho downstream | Downstream/transport hoàn tất |
| Chặn vì validation fail | Handler release nếu cần | Handler **tryFailure** |
| Chủ động tiêu thụ theo contract | Handler release hoặc giữ để xử lý hợp lệ | Handler hoàn tất theo kết quả xử lý thực |
| Gửi tới worker khác | Giữ/copy/retain đúng contract | Worker hoặc coordinator trả kết quả về đúng owner để hoàn tất |
| Tách thành nhiều write | Mỗi child write sở hữu một message thích hợp | Promise gốc hoàn tất dựa trên aggregate |
| Channel đóng giữa lúc pending | Cần release các message vẫn còn thuộc handler | Hoàn tất failure/cancel theo chính sách và cleanup pending |

### ByteBuf không được release hai lần

Một ByteBuf có **reference counting**. Nếu handler chỉ chuyển tiếp:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    ctx.write(msg, promise);
    // Không gọi ReferenceCountUtil.release(msg) ở đây:
    // ownership đã được chuyển vào outbound pipeline.
}
~~~

Nếu handler từ chối ByteBuf:

~~~java
@Override
public void write(ChannelHandlerContext ctx,
                  Object msg, ChannelPromise promise) {
    if (isInvalid(msg)) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(
            new IllegalArgumentException("Payload không hợp lệ"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

**isInvalid** ở đây là hàm validation ứng dụng cung cấp. Việc chuyển giao hoặc release phải được xác định đúng thời điểm; không dùng cùng buffer sau khi đã bàn giao outbound. Khi write Future báo failure, không tự giải phóng lại buffer đã thuộc trách nhiệm transport, trừ khi một API của bạn minh định vẫn giữ ownership.

### Đừng tự giữ msg vô hạn sau khi write bị trì hoãn

Ví dụ một handler đợi mở kết nối TLS hoặc đợi quyền ghi mới forward dữ liệu. Nếu nó xếp hàng **ByteBuf + ChannelPromise**, handler phải:

- Giới hạn kích thước và số phần tử của hàng đợi.
- Nếu Channel đóng, chuyển sang failure/hủy và release mọi ByteBuf còn thuộc hàng đợi.
- Không forward message đã release.
- Đảm bảo khi **handlerRemoved** hoặc **channelInactive** xảy ra, các Promise bị giữ không treo.
- Không nhầm kết quả **SSL handshake** với kết quả **write**. Handshake thành công chỉ là điều kiện bắt đầu gửi, không chứng minh message đã được ghi xong.

**Backpressure** không tự được giải quyết chỉ nhờ có ChannelPromise: người dùng phải theo dõi **Channel.isWritable()**, **channelWritabilityChanged** và **WriteBufferWaterMark**, giới hạn in-flight work và dừng nguồn sinh thêm data khi cần.

## 7. Các lớp kết quả khác nhau: enqueue, write và xác nhận nghiệp vụ

Một nguyên nhân phổ biến của bug là dùng một promise để biểu diễn **nhiều sự kiện có nghĩa khác nhau**.

~~~text
Application gửi request
    |
    +-- [A] Request được ứng dụng chấp nhận/xếp hàng
    |
    +-- [B] Netty hoàn tất write/flush theo contract transport
    |
    +-- [C] Peer đã nhận và đọc dữ liệu
    |
    +-- [D] Peer xử lý/commit nghiệp vụ
    |
    +-- [E] Peer gửi response/ACK, client decode xong
~~~

**ChannelPromise của thao tác write** liên quan tới **[B]**, không tự xác nhận [C], [D] hay [E]. TCP ACK, khi có, cũng không đồng nghĩa application đã commit dữ liệu. Cả khi Netty write thành công, một sự cố mạng ngay sau đó có thể khiến trạng thái tác dụng phụ ở peer **chưa xác định** với client.

Ví dụ client đặt đơn hàng:

~~~text
writeFuture SUCCESS
  ≠ Đơn hàng đã tạo
  ≠ Server chắc chắn chưa/đã commit
  ≠ Client sẽ nhận được response

requestResponseFuture SUCCESS
  = Ứng dụng nhận và xử lý một response phù hợp requestId
  (nhưng mức xác thực/ngữ nghĩa nghiệp vụ còn phụ thuộc protocol)
~~~

Thiết kế an toàn nên có:
- **writeFuture** để theo dõi thao tác outbound.
- **requestId / correlationId** để ghép response.
- **idempotency key** cho thao tác có tác dụng phụ cần chống thực hiện lặp.
- **request timeout** và cơ chế đối soát khi outcome không xác định.
- **Promise<Response>** hoặc CompletableFuture<Response> riêng cho kết quả nghiệp vụ.

**Không “nâng cấp” write promise thành lời xác nhận nghiệp vụ** bằng cách gọi setSuccess từ handler nghiệp vụ sau khi vừa enqueue. Đó là đổi nghĩa kết quả khiến caller dễ xử lý sai.

## 8. Một message tách thành nhiều write: PromiseCombiner

Một outbound handler có thể chuyển một message thành **nhiều write**. Ví dụ một payload lớn được tách thành hai đoạn byte liên tiếp trước khi tới transport. Khi đó:

- **Không được dùng một ChannelPromise chưa hoàn tất cho cả hai lần ctx.write**, vì hai thao tác có thể hoàn tất riêng và tranh chấp cùng kết quả.
- **Không được báo originalPromise success sau write thứ nhất**, bởi đoạn thứ hai có thể thất bại.
- Phải tạo **child Future/Promise** cho từng write rồi hoàn tất **originalPromise** khi đã biết kết quả tổng hợp.

Netty cung cấp **io.netty.util.concurrent.PromiseCombiner** để tổng hợp các Future thành một Promise, tùy phiên bản API phù hợp.

~~~java
// Minh họa nội bộ một ChannelOutboundHandler.write(...):
// first, second là hai ByteBuf hợp lệ, do handler vừa tạo và sở hữu.
// originalPromise là ChannelPromise nhận từ upstream.
PromiseCombiner combiner = new PromiseCombiner(ctx.executor());

combiner.add(ctx.write(first));
combiner.add(ctx.write(second));

// Phải gọi finish sau khi đã add toàn bộ child futures.
// PromiseCombiner hoàn tất originalPromise dựa vào các child futures.
combiner.finish(originalPromise);
~~~

**Chú ý:** Đoạn này nằm trong method **write(ctx, msg, originalPromise)**, không phải chương trình chạy độc lập. Cần import **io.netty.util.concurrent.PromiseCombiner**, đảm bảo tạo/gửi hai ByteBuf hợp lệ và xử lý exception khi cấp phát/chuyển giao. **PromiseCombiner** có ràng buộc sử dụng trên executor; thực hiện thao tác add/finish từ executor mà combiner yêu cầu, thường là **ctx.executor()** khi handler được gọi trên đó.

Nếu một child write đã thành công nhưng child còn lại thất bại, aggregate Future thường kết thúc thất bại **khi đã theo dõi xong các child theo hợp đồng của combiner**. Điều này **không bảo đảm peer chưa nhận phần đã ghi**. Giao thức cần framing/sequence và cơ chế xử lý partial transmission nếu sự toàn vẹn thông điệp quan trọng.

### Phân biệt hai cách tách dữ liệu

**Chia một logical message thành nhiều ByteBuf outbound:** dùng các child write và một aggregate Promise nếu muốn một kết quả duy nhất cho caller.

**Đặt nhiều message độc lập vào outbound buffer:** mỗi message có **ChannelFuture riêng**, có thể gọi write nhiều lần rồi flush một lần để gom đợt ghi. Không dùng một Promise cho các message nghiệp vụ độc lập nếu caller cần kết quả riêng từng message.

~~~java
// Hai thao tác độc lập, đều được quan sát bằng Future riêng.
ChannelFuture first = channel.write("A\n");
ChannelFuture second = channel.write("B\n");
channel.flush();

first.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) System.err.println("A failed: " + f.cause());
});
second.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) System.err.println("B failed: " + f.cause());
});
~~~

Hai write được phát theo thứ tự lời gọi từ **cùng một thread theo thiết kế này**. Nếu nhiều producer thread cùng gửi, thứ tự thực tế của queue phụ thuộc cạnh tranh; ứng dụng có yêu cầu thứ tự nghiệp vụ cần thêm cơ chế điều phối rõ ràng.

## 9. Cancellation và voidPromise: các trường hợp phải tránh nhầm

### Hủy Future không có nghĩa thu hồi được byte đã gửi

**ChannelPromise** có trạng thái cancelled. Hủy Future có thể được Netty quan sát để không tiếp tục một thao tác chưa thực hiện, nhưng **không đảm bảo dữ liệu đã được xếp/ghi vào transport hoặc đã tới peer được thu hồi**.

Trong một ứng dụng có request deadline:
- Deadline hết có thể hoàn tất **Promise<Response>** của request bằng timeout.
- Nếu write chưa bắt đầu và có cơ chế loại bỏ an toàn, ứng dụng có thể thử hủy operation.
- Nếu byte đã được gửi, trạng thái nghiệp vụ có thể là UNKNOWN; cần đối soát, không suy luận “cancel thành công đồng nghĩa server không xử lý”.
- Nếu một thread khác đã hoàn tất Promise trước, **tryFailure** hoặc **cancel** có thể không thay đổi được kết quả nữa.

**Không tái sử dụng một ChannelPromise đã cancelled/failed cho một write mới.** Mỗi thao tác cần Future/Promise riêng và ownership riêng.

### voidPromise là gì?

Netty có **ctx.voidPromise()** hoặc **channel.voidPromise()** dùng khi bên gọi **có chủ đích không theo dõi kết quả qua Future**. Void promise không cung cấp cơ chế kết quả thông thường để đăng ký listener/chờ completion như ChannelPromise bình thường.

~~~java
// Dùng có chủ đích trong đường fire-and-forget đã được thiết kế phù hợp.
ctx.writeAndFlush(message, ctx.voidPromise());
~~~

**Không dùng voidPromise** nếu:
- Cần biết write thành công hay thất bại.
- Cần hoàn tất một request Future của caller.
- Cần phát hiện lỗi chính xác để đóng Channel, retry hoặc giải phóng pending state.
- Có promise upstream đang chờ mà handler phải chuyển tiếp.

Void promise có đường báo lỗi riêng tùy cách Netty xử lý, nhưng **không phải vật thay thế cho một Future có listener và cause đáng tin cậy**. Mặc định nên dùng Future/Promise thông thường; chỉ cân nhắc voidPromise sau khi hiểu rõ việc đánh đổi khả năng quan sát lỗi.

Một outbound handler định quan sát promise bằng **addListener** phải kiểm tra **promise.isVoid()** trước; không cố đăng ký listener vào void promise. Ngoài ra, khi dùng **PromiseCombiner**, hãy tổng hợp vào một **promise thông thường có thể hoàn tất**, không dùng void promise làm kết quả aggregate.

## 10. Ví dụ Java Netty: quan sát và từ chối outbound an toàn

Ví dụ TCP echo server dưới đây dùng **Netty 4.1.x** và giao thức dòng UTF-8. Mỗi phản hồi đi qua hai outbound handler:

1. **LimitOutboundHandler** kiểm tra kích thước String trước khi gửi; nếu không phù hợp, release message nếu cần và gọi **promise.tryFailure**.
2. **WriteMetricsHandler** gắn listener vào **cùng promise** để ghi lại kết quả; nó không tự hoàn tất promise.
3. **StringEncoder** biến String thành ByteBuf; transport quyết định kết quả write bình thường.

### Mã server có thể chạy

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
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

public final class ChannelPromiseEchoServer {
    static final class WriteMetricsHandler
            extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            long startedAt = System.nanoTime();

            // Listener chỉ quan sát, không can thiệp completion.
            if (!promise.isVoid()) {
                promise.addListener((ChannelFutureListener) future -> {
                    long elapsed = System.nanoTime() - startedAt;
                    if (future.isSuccess()) {
                        System.out.println("write OK, elapsedNs=" + elapsed);
                    } else {
                        System.err.println("write FAILED: " + future.cause());
                    }
                });
            }

            ctx.write(msg, promise); // Cùng promise về Head.
        }
    }

    static final class LimitOutboundHandler
            extends ChannelOutboundHandlerAdapter {
        private final int maxChars;

        LimitOutboundHandler(int maxChars) {
            this.maxChars = maxChars;
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            if (msg instanceof String
                    && ((String) msg).length() > maxChars) {
                ReferenceCountUtil.release(msg);
                promise.tryFailure(new IllegalArgumentException(
                    "Response dài hơn " + maxChars + " ký tự"));
                return;
            }
            ctx.write(msg, promise);
        }
    }

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            ctx.writeAndFlush("echo: " + request + "\n")
               .addListener((ChannelFutureListener) future -> {
                   if (!future.isSuccess()) {
                       System.err.println(
                           "Response write failed: " + future.cause());
                       // Tùy policy, có thể đóng Channel.
                       future.channel().close();
                   }
               });
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Inbound error: " + cause);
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
                            .addLast("frame",
                                new LineBasedFrameDecoder(2048))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("metrics", new WriteMetricsHandler())
                            .addLast("limit", new LimitOutboundHandler(128))
                            .addLast("echo", new EchoHandler());
                    }
                });

            // sync() chỉ nằm trên thread main khởi động.
            Channel server = bootstrap.bind("127.0.0.1", 8080)
                                      .sync().channel();
            System.out.println("Echo server on 127.0.0.1:8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

Với bài thực hành, dùng các module Netty cùng phiên bản nhánh **4.1.x** hoặc dependency **io.netty:netty-all** thuộc phiên bản 4.1.x còn được bảo trì. Mở terminal khác và chạy **nc 127.0.0.1 8080** (nếu có netcat), nhập **xin chao** rồi Enter. Kết quả bình thường: **echo: xin chao**.

Nếu gửi một dòng khiến response dài hơn 128 ký tự, **LimitOutboundHandler** từ chối write. **EchoHandler** quan sát future failure và đóng kết nối theo policy của ví dụ. Vì LimitOutboundHandler đứng **sau** WriteMetricsHandler theo thứ tự inbound của pipeline, outbound từ EchoHandler sẽ đi qua **limit trước metrics**; request bị từ chối ở limit nên **WriteMetricsHandler không nhìn thấy write này**. EchoHandler vẫn thấy failure nhờ Future của chính lệnh ghi.

**Một chi tiết quan trọng:** Việc một handler metrics không thấy thao tác không có nghĩa Future của caller bị thất lạc. Promise đã được **LimitOutboundHandler** hoàn tất failure, nên caller/listener vẫn có kết quả.

### Phân tích đường outbound

~~~text
HEAD (socket)
   -> StringEncoder
   -> WriteMetricsHandler
   -> LimitOutboundHandler
   -> EchoHandler
TAIL

EchoHandler.ctx.writeAndFlush(String)
   |
   v
LimitOutboundHandler.write
   |-- too long -> release msg -> promise.tryFailure(error) -> STOP
   |
   +-- valid -> ctx.write(msg, samePromise)
                  |
                  v
             WriteMetricsHandler.write
                  |-- promise.addListener(...)
                  +-- ctx.write(msg, samePromise)
                          |
                          v
                    StringEncoder -> ByteBuf -> transport
                                               |
                                               +-- complete promise
~~~

Không tạo promise mới, không dùng **setSuccess** ở metrics hay limit khi đã forward. Pipeline tự chuyển completion của cùng ChannelPromise tới các listener đã đăng ký.

## 11. Kiểm thử ChannelPromise bằng EmbeddedChannel

**EmbeddedChannel** cho phép quan sát outbound, Future completion và kiểu dữ liệu sau encoder trong bộ nhớ. Phần dưới sử dụng **JUnit 5**, cùng **LimitOutboundHandler** ở mục 10. Đặt test trong cùng package với class server hoặc thay visibility cho phù hợp.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class ChannelPromiseTest {
    @Test
    void successfulWriteCompletesPromiseAndEncodesByteBuf() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelPromiseEchoServer.LimitOutboundHandler(8)
        );

        try {
            ChannelPromise promise = channel.newPromise();

            // Outbound từ Tail qua LimitOutboundHandler rồi StringEncoder.
            channel.writeAndFlush("OK\n", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertTrue(promise.isSuccess());
            assertNull(promise.cause());

            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);
            try {
                assertEquals("OK\n",
                    encoded.toString(StandardCharsets.UTF_8));
            } finally {
                // Test lấy quyền sở hữu ByteBuf và phải release.
                encoded.release();
            }
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void validationFailureCompletesPromiseWithoutOutboundLeak() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ChannelPromiseEchoServer.LimitOutboundHandler(8)
        );

        try {
            ChannelPromise promise = channel.newPromise();
            channel.writeAndFlush("TOO-LONG\n", promise);
            channel.runPendingTasks();

            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
            assertFalse(promise.isCancelled());
            assertInstanceOf(IllegalArgumentException.class,
                promise.cause());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void promiseOnlyAcceptsOneTerminalOutcome() {
        EmbeddedChannel channel = new EmbeddedChannel();
        try {
            ChannelPromise promise = channel.newPromise();
            assertTrue(promise.tryFailure(
                new IllegalStateException("first")));
            assertFalse(promise.trySuccess());
            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Ý nghĩa:**
- Write hợp lệ: Future thành công, output là **ByteBuf** đã qua StringEncoder và test release nó.
- Write bị chặn: **LimitOutboundHandler** không forward nhưng vẫn hoàn tất Future failure; không có outbound ByteBuf nào bị bỏ quên trong hàng đợi.
- Promise thử hoàn tất hai lần: nhánh đầu tiên thắng, nhánh thứ hai trả false mà không ghi đè.
- **EmbeddedChannel** xác minh logic pipeline, không mô phỏng đầy đủ socket TCP thật, backpressure của kernel hoặc thời điểm dữ liệu tới peer.

**Tương thích JUnit:** **assertInstanceOf** là API có trên các phiên bản JUnit Jupiter hiện đại; nếu môi trường test dùng JUnit cũ, thay bằng **assertTrue(promise.cause() instanceof IllegalArgumentException)**.

### Test riêng cho handler làm mất Promise

Trong một test chẩn đoán, có thể tạo **ChannelOutboundHandlerAdapter** cố tình consume message nhưng không hoàn tất Promise. Sau khi gọi write, **isDone()** vẫn false dù caller mong đợi kết quả. Test này chứng minh handler bị lỗi về **completion ownership**; không nên đưa kiểu handler đó vào sản phẩm.

Đối với message **ByteBuf**, ngay cả test lỗi có chủ đích cũng cần release đối tượng nếu nó đã bị handler consume, tránh biến một bài kiểm tra promise treo thành bài kiểm tra có memory leak ngoài ý muốn.

## 12. Một request có hai Future: write và response

Khi client giao tiếp bất đồng bộ, một **ChannelFuture** để biết kết quả write và một **Promise<Response>** để biết phản hồi từ server có thể cùng tồn tại. Đây là cách tách trách nhiệm kết quả đúng tầng.

~~~mermaid
sequenceDiagram
    participant Client as Client app
    participant Channel as Netty Channel
    participant Server as Remote server
    Client->>Channel: writeAndFlush(request)
    Channel-->>Client: ChannelFuture
    Note over Client: Theo dõi write failure
    Channel->>Server: bytes của request
    Server-->>Channel: response có correlationId
    Channel-->>Client: inbound handler hoàn tất Promise<Response>
~~~

Ví dụ phác thảo Netty Promise cho kết quả nghiệp vụ:

~~~java
// Trong handler client, giả định mọi truy cập pending map đều chạy
// trên executor của handler. requestId là ID duy nhất theo phiên.
Promise<String> responsePromise = ctx.executor().newPromise();
pending.put(requestId, responsePromise);

ScheduledFuture<?> timeout = ctx.executor().schedule(() -> {
    Promise<String> waiting = pending.remove(requestId);
    if (waiting != null) {
        waiting.tryFailure(new TimeoutException(
            "Không nhận response trước deadline"));
    }
}, 3, TimeUnit.SECONDS);

// Timer hủy khi responsePromise hoàn tất theo bất kỳ nhánh nào.
responsePromise.addListener(done -> timeout.cancel(false));

ChannelFuture writeFuture =
    ctx.writeAndFlush(encodeRequest(requestId, payload));
writeFuture.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        Promise<String> waiting = pending.remove(requestId);
        if (waiting != null) {
            waiting.tryFailure(f.cause());
        }
    }
});

// Ở callback inbound khi đã decode response và xác thực requestId:
// Promise<String> waiting = pending.remove(responseId);
// if (waiting != null) waiting.trySuccess(responseBody);
~~~

**Đây là phác thảo ở cấp handler, không phải chương trình hoàn chỉnh.** Các tên **pending**, **requestId**, **payload**, **encodeRequest**, **responseId** và **responseBody** do ứng dụng cung cấp. Nếu response được nhận từ handler có executor khác, phải điều phối thao tác trên **pending map** về đúng executor. Nếu **ctx.writeAndFlush** có thể ném exception đồng bộ trước khi trả Future, nhánh cleanup tương ứng cũng cần hoàn tất Promise<Response> và xóa pending.

**Quan trọng:** Khi write thất bại hoặc timeout, không tự kết luận server chưa nhận/thực hiện request. Ví dụ với giao dịch tạo đơn hàng, có thể dùng **idempotency key** để an toàn khi retry và **API tra cứu trạng thái** để đối soát kết quả chưa xác định.

**Đặt timeout ở tầng nào?** Write timeout xử lý thời gian đường outbound không đạt yêu cầu; **request deadline** đo thời gian chờ response nghiệp vụ. Hai bộ đo khác nhau, không nên thay thế lẫn nhau.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| ChannelFuture mãi ở pending | Outbound handler nuốt write không forward/không complete | Ghi rõ nhánh forward hoặc nhánh success/failure |
| Caller thấy success quá sớm | Handler gọi setSuccess trước khi transport xử lý | Không tự complete khi chỉ forward; chuyển cùng promise |
| IllegalStateException khi setSuccess | Promise đã hoàn tất ở nhánh khác | Kiểm tra ownership; dùng trySuccess/tryFailure khi có race hợp lệ |
| Future ban đầu treo dù downstream viết xong | Handler tạo ctx.newPromise nhưng bỏ quên promise gốc | Forward cùng promise, hoặc bridge/aggregate child futures |
| Write hai mảnh nhưng caller nhận success sau mảnh đầu | Cùng promise bị dùng sai hoặc tự success sớm | Tạo child futures, PromiseCombiner aggregate |
| ByteBuf bị double-release | Forward rồi vẫn release hoặc release lại khi listener báo lỗi | Xác định thời điểm chuyển giao ownership |
| Direct memory tăng khi validator reject | Handler không forward nhưng quên release ReferenceCounted msg | ReferenceCountUtil.release khi consume/drop |
| Ghi không phát tới encoder | Encoder nằm sau vị trí ctx.write hoặc gọi từ điểm sai | Vẽ pipeline outbound về Head, chỉnh thứ tự handler |
| Handler viết ctx.channel().write trong chính write override | Đường đi bắt đầu lại từ Tail, có nguy cơ vòng lặp | Dùng ctx.write(msg, promise) để tiến về Head |
| Lỗi write không có trong exceptionCaught | Chỉ theo dõi exception pipeline | Quan sát riêng write Future |
| isDone() bị hiểu là success | Nhầm trạng thái terminal với thành công | Kiểm tra isSuccess/cause/isCancelled |
| Hủy future rồi tưởng dữ liệu chưa được gửi | Cancellation không hoàn tác TCP đã gửi | Sử dụng ACK, idempotency và reconciliation |
| voidPromise làm mất khả năng chẩn đoán | Dùng fire-and-forget ở đường quan trọng | Dùng ChannelFuture/ChannelPromise có listener |
| Nhiều producer cùng viết gây sai thứ tự | Race giữa external threads | Serialize phát lệnh hoặc dùng sequence ID |
| Handler chặn EventLoop trong listener | Gọi sync/get, DB hoặc log blocking nặng | Offload có giới hạn và không chặn executor I/O |
| Channel đóng nhưng pending app Promise không hoàn tất | Không dọn map/timer ở channelInactive | tryFailure/cleanup toàn bộ pending request theo contract |

## 14. Checklist thiết kế và bài tập thực hành

**Checklist khi triển khai ChannelOutboundHandler:**

1. Handler có **chuyển tiếp** message hay **kết thúc operation** tại đây? Hai đường này có được phân định rõ không?
2. Nếu chuyển tiếp, có dùng **ctx.write(msg, originalPromise)** thay vì tạo promise mới hoặc dùng Channel.write từ Tail không?
3. Nếu từ chối/drop, có **release message** còn do handler sở hữu và **complete promise** với kết quả đúng không?
4. Có tình huống **completion hai lần** do timeout/close/response hoặc callback đến muộn không? Khi nào dùng trySuccess/tryFailure?
5. Nếu chuyển một message thành nhiều write, originalPromise có phản ánh **toàn bộ** các child write không?
6. Có dùng **write Future** làm bằng chứng server đã commit nghiệp vụ một cách sai lầm không?
7. **ByteBuf ownership** có rõ khi chuyển qua worker, encoder, TLS và transport không?
8. Future listener có chạy nhanh, không blocking và không giả định caller thread cố định không?
9. Có giới hạn queue, pending messages, timeout và backpressure không?
10. Có test thành công, validation failure, Channel đóng và request timeout không?

**Bài tập:**

1. So sánh **ChannelFuture** với **ChannelPromise**. Tại sao caller thường chỉ cần khả năng quan sát?
2. Một outbound handler chỉ log, sau đó gọi **promise.setSuccess()** và **ctx.write(msg,promise)**. Hãy xác định hai lỗi logic.
3. Một handler tạo **ctx.newPromise()** để chuyển tiếp nhưng không giữ originalPromise. Caller sẽ quan sát điều gì? Sửa thế nào?
4. Viết handler từ chối ByteBuf lớn hơn 4096 byte, bảo đảm release đúng một lần và completion bằng failure.
5. Thêm **WriteMetricsHandler** vào bài test EmbeddedChannel. Quan sát số callback metric và đường failure.
6. Tạo hai child write từ một String, dùng **PromiseCombiner** để hoàn tất originalPromise. Thử mô phỏng một child write thất bại.
7. Giải thích vì sao Future ghi thành công không chứng minh request “tạo đơn hàng” đã commit.
8. So sánh **ChannelPromise.setFailure** và **tryFailure** khi timeout và Channel đóng xảy ra gần nhau.
9. Khi một producer ngoài EventLoop gọi **channel.writeAndFlush**, ai quyết định thread listener? Vì sao không được gọi blocking **sync()** trong listener?
10. Thiết kế bản đồ **requestId → Promise<Response>** với deadline, channelInactive cleanup, idempotency key và chống dùng lại requestId.
11. Một client chạy TLS bắt tay thất bại. Phân biệt failure của handshake Future, write Future và response Future.
12. Viết test EmbeddedChannel phát hiện outbound handler quên forward promise, sau đó sửa để mọi nhánh hoàn tất.

**Ghi nhớ:** **ChannelFuture là quyền quan sát; ChannelPromise là quyền hoàn tất kết quả**. Mỗi outbound operation cần một đường completion đáng tin cậy. Handler chỉ forward phải chuyển **cùng promise**, handler từ chối phải release message và báo failure, còn handler chia nhỏ write phải tổng hợp các child futures trước khi hoàn tất promise gốc. **Promise hoàn tất không có nghĩa peer đã thực hiện nghiệp vụ**: luôn phân biệt write result với response result, giữ EventLoop không bị chặn và kiểm thử các đường lỗi để không làm treo Future hoặc rò rỉ ByteBuf.
