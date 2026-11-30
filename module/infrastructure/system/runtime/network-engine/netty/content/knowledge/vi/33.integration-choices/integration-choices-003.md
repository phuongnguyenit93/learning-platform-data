# Reactive Streams khác sự kiện I/O và writability của Channel

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ta xây dựng client/server mạng bất đồng bộ bằng Netty, làm việc với EventLoop, Channel, pipeline, codec và các transport TCP/UDP. Khi đưa một luồng dữ liệu reactive vào Channel, ba khái niệm rất dễ bị nhập làm một: **sự kiện I/O**, **trạng thái writable của Channel** và **nhu cầu dữ liệu của Reactive Streams**.

Chúng liên quan với nhau nhưng trả lời ba câu hỏi khác nhau:

- Sự kiện I/O cho biết điều gì vừa xảy ra trong vòng đời hoặc quá trình đọc/ghi của Channel.
- Writability cho biết bộ đệm outbound cục bộ của Channel còn đủ khả năng nhận thêm dữ liệu hay đang chịu áp lực.
- Reactive Streams demand cho biết Subscriber đã yêu cầu Publisher phát ra bao nhiêu phần tử.

Muốn hệ thống không tích lũy hàng đợi vô hạn, ứng dụng phải nối các tín hiệu này thành một cơ chế backpressure có giới hạn. Netty không tự biến một sự kiện I/O thành Reactive Streams demand; một adapter phải chủ động dịch giữa hai mô hình.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt event do Netty phát ra, trạng thái writable của Channel và demand trong Reactive Streams.
2. Giải thích vì sao channelRead, channelReadComplete và channelWritabilityChanged không tương đương với onNext, onComplete hoặc request(n).
3. Thiết kế vòng điều khiển outbound để chỉ yêu cầu thêm dữ liệu khi Channel có thể nhận và lần ghi trước đã hoàn tất.
4. Thiết kế inbound adapter có giới hạn, hiểu đúng vai trò của AUTO_READ và Channel.read().
5. Giữ đúng thread của EventLoop, quản lý ByteBuf và xử lý lỗi, hủy subscription, đóng Channel.
6. Chọn giữa pipeline Netty thuần, adapter Reactive Streams và framework reactive xây trên Netty.

## 2. Ba cơ chế ở ba tầng khác nhau

| Cơ chế | Ai phát tín hiệu? | Tín hiệu nói điều gì? | Đơn vị chính | Không đảm bảo điều gì? |
|---|---|---|---|---|
| Sự kiện I/O của Netty | Transport, Channel và pipeline | Một lần đọc, một message đến, Channel active/inactive, lỗi hoặc trạng thái thay đổi | Sự kiện, message hoặc chu kỳ đọc | Không biểu thị Subscriber còn bao nhiêu demand |
| Channel writability | Channel outbound buffer | Channel có thể tiếp nhận thêm dữ liệu outbound mà chưa vượt ngưỡng áp lực hay không | Trạng thái writable; áp lực thường được đo bằng byte đang chờ | Không xác nhận peer đã đọc hoặc xử lý dữ liệu |
| Reactive Streams demand | Subscriber thông qua Subscription | Subscriber cho phép Publisher phát thêm tối đa bao nhiêu phần tử | Số phần tử | Không tự biết outbound buffer của Netty đang đầy hay rỗng |

Có thể hình dung luồng outbound như sau:

~~~mermaid
flowchart LR
    P["Publisher"] -->|"request(n) / onNext"| B["Adapter"]
    B -->|"write / flush"| O["Channel outbound buffer"]
    O --> S["Socket và transport"]
    O -->|"pending bytes"| W["Channel.isWritable"]
    W -->|"writabilityChanged"| B
    S --> R["Peer"]
~~~

Adapter là điểm nối hai mô hình. Khi Channel trở nên không writable, adapter tạm dừng yêu cầu phần tử mới từ Publisher. Khi Channel writable trở lại và lần ghi trước đã được xử lý, adapter tiếp tục yêu cầu dữ liệu.

Ở chiều inbound, hướng dữ liệu đảo ngược: Netty nhận dữ liệu và phát sự kiện qua pipeline; adapter chuyển dữ liệu thành phần tử cho Subscriber. Nếu Subscriber chưa có demand, adapter cần dừng đọc hoặc giữ dữ liệu trong một hàng đợi có giới hạn.

## 3. Sự kiện I/O trong Netty

Netty dùng EventLoop để xử lý I/O và các callback liên quan đến Channel. Một EventLoop thường phục vụ nhiều Channel. Với transport dựa trên selector, EventLoop theo dõi các sự kiện sẵn sàng của socket rồi điều phối chúng qua ChannelPipeline.

Các callback inbound thường gặp:

| Callback | Ý nghĩa |
|---|---|
| channelRegistered / channelUnregistered | Channel được đăng ký hoặc hủy đăng ký với EventLoop |
| channelActive / channelInactive | Kết nối hoặc Channel đi vào/trở khỏi trạng thái active |
| channelRead | Pipeline nhận được một message inbound |
| channelReadComplete | Một chu kỳ đọc hiện tại đã hoàn tất |
| userEventTriggered | Pipeline nhận một user event, chẳng hạn sự kiện idle |
| exceptionCaught | Pipeline nhận lỗi |
| channelWritabilityChanged | Trạng thái writable của Channel thay đổi |

Các callback này mô tả hoạt động của Channel. Chúng không phải giao thức demand của ứng dụng.

Ví dụ, một lần đọc socket có thể tạo ra nhiều lần channelRead. Một lần channelRead có thể mang một ByteBuf chứa nhiều frame, một phần frame hoặc dữ liệu chưa đủ để giải mã thành message. Decoder có thể giữ phần dữ liệu chưa hoàn chỉnh và tiếp tục khi có byte mới. Vì vậy:

- channelRead không có nghĩa là Publisher đã phát đúng một phần tử.
- channelReadComplete không có nghĩa là luồng dữ liệu của ứng dụng đã hoàn tất.
- channelInactive không tương đương với onComplete; kết nối có thể bị đóng do lỗi hoặc bị hủy.
- channelWritabilityChanged là thông báo trạng thái Channel, không phải tín hiệu xác nhận nghiệp vụ.

Đối với TCP, socket cung cấp một luồng byte. Ranh giới message phải do giao thức ứng dụng xác định, thường bằng length field, delimiter hoặc codec riêng. Không được suy ra ranh giới message từ ranh giới một lần đọc.

## 4. Channel writability và outbound buffer

Khi ứng dụng gọi write hoặc writeAndFlush, message đi qua các outbound handler rồi được đưa vào cơ chế ghi của transport. Nếu tốc độ ứng dụng tạo dữ liệu lớn hơn tốc độ transport có thể gửi, các message chưa ghi xong sẽ tích lũy trong outbound buffer.

Netty cung cấp hai API thường dùng:

- Channel.isWritable(): cho biết Channel hiện có writable hay không.
- channelWritabilityChanged(...): callback được gọi khi trạng thái writable thay đổi.

Trạng thái này thường được điều khiển bằng WriteBufferWaterMark, gồm ngưỡng thấp và ngưỡng cao. Khi số byte outbound đang chờ vượt ngưỡng cao, Channel chuyển sang không writable. Khi số byte chờ giảm xuống dưới ngưỡng thấp, Channel có thể trở lại writable. Hai ngưỡng tạo ra hysteresis, tránh trạng thái liên tục bật/tắt quanh một ngưỡng duy nhất.

Ví dụ cấu hình cho các Channel con của ServerBootstrap:

~~~java
ServerBootstrap server = new ServerBootstrap()
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(64 * 1024, 128 * 1024)
    );
~~~

Giá trị trên chỉ là ví dụ. Hãy chọn ngưỡng theo kích thước message, số kết nối đồng thời, ngân sách bộ nhớ và tốc độ xử lý thực tế. Client Bootstrap có thể cấu hình option tương ứng trên Channel client.

Một số điểm quan trọng:

1. isWritable() là tín hiệu áp lực cục bộ. Nó không phải lệnh cấm ghi. Ứng dụng vẫn có thể gọi write khi Channel không writable; việc đó có thể làm hàng đợi tiếp tục tăng.
2. channelWritabilityChanged chỉ báo khi trạng thái chuyển đổi. Nó không được gọi cho từng byte hoặc từng message.
3. Channel writable không có nghĩa peer đang sẵn sàng xử lý nghiệp vụ. Nó chỉ cho biết trạng thái buffer outbound cục bộ theo chính sách writability của Channel.
4. Channel không writable không có nghĩa kết nối đã hỏng. Đây thường là tình trạng tạm thời khi đầu nhận hoặc đường truyền chậm.
5. WriteBufferWaterMark là ngưỡng điều tiết, không phải giới hạn cứng tuyệt đối cho toàn bộ bộ nhớ ứng dụng. Một message lớn đang được ghi vẫn có thể làm lượng byte chờ vượt ngưỡng.

Có thể kiểm tra trạng thái hiện tại trước khi yêu cầu thêm dữ liệu, nhưng chỉ kiểm tra một lần lúc bắt đầu là chưa đủ. Ứng dụng phải phản ứng với cả sự kiện Channel trở lại writable.

## 5. Reactive Streams demand

Reactive Streams là một giao thức điều phối luồng bất đồng bộ giữa Publisher và Subscriber. Các interface cốt lõi gồm:

- Publisher phát dữ liệu cho Subscriber.
- Subscriber nhận onSubscribe, onNext, onError và onComplete.
- Subscription cho phép Subscriber gọi request(n) để yêu cầu thêm phần tử hoặc cancel() để hủy.
- Processor vừa là Subscriber vừa là Publisher.

Khi Subscriber gọi request(n), nó cấp thêm demand cho Publisher. Publisher không được phát nhiều onNext hơn tổng demand còn lại. Nhiều lần request có thể cộng dồn. request(n) yêu cầu tối đa n phần tử; nó không bắt buộc Publisher phải phát ngay lập tức.

Các tín hiệu kết thúc có ý nghĩa riêng:

- onComplete báo Publisher đã kết thúc bình thường.
- onError báo luồng kết thúc do lỗi.
- cancel yêu cầu Publisher ngừng phát thêm dữ liệu; việc ngừng có thể cần thời gian để lan truyền qua các tầng adapter.

Demand của Reactive Streams thường được đếm bằng **số phần tử**. Channel writability lại chịu ảnh hưởng bởi **số byte** đang chờ. Nếu một phần tử có thể lớn từ vài byte đến hàng chục megabyte, request(1) chỉ giới hạn số phần tử đang chờ; nó chưa đủ để giới hạn bộ nhớ. Adapter cần thêm giới hạn kích thước từng phần tử và ngân sách byte.

Các thư viện như Project Reactor và RxJava cung cấp API xây trên Reactive Streams. Khi dùng RxJava, cần chọn kiểu có backpressure như Flowable cho luồng cần demand; Observable không có cùng giao thức backpressure.

## 6. Vì sao ba tín hiệu không thể thay thế nhau?

Xét một Publisher tạo bản ghi theo thời gian thực và gửi từng bản ghi qua Netty TCP Channel. Peer bắt đầu đọc chậm.

1. Publisher tiếp tục phát dữ liệu nếu Subscriber đã yêu cầu quá nhiều phần tử hoặc đã yêu cầu không giới hạn.
2. Netty nhận các lệnh ghi và đưa dữ liệu vào outbound buffer.
3. Transport gửi chậm hơn tốc độ ứng dụng tạo dữ liệu, khiến số byte đang chờ tăng.
4. Khi vượt ngưỡng cao, Channel chuyển sang không writable và phát channelWritabilityChanged.
5. Nếu adapter không chuyển tín hiệu này thành việc dừng request(n), Publisher vẫn tiếp tục phát.
6. Các phần tử tiếp tục tích lũy trong adapter hoặc outbound buffer, làm tăng độ trễ và mức dùng bộ nhớ.

Ở đây Netty đã thông báo áp lực, nhưng Reactive Streams không tự biết điều đó. Ngược lại, Subscriber có thể có demand bằng 0 trong khi Channel vẫn writable. Hai trạng thái độc lập.

Một adapter đúng phải phối hợp cả hai điều kiện: chỉ yêu cầu thêm phần tử khi Subscriber còn cần dữ liệu, Channel đang writable và adapter không có phần tử hoặc lần ghi nào đang chờ vượt quá giới hạn đã chọn.

## 7. Điều tiết outbound: nối demand với writability

Một chiến lược dễ kiểm soát là chỉ yêu cầu một phần tử tại một thời điểm:

1. Đợi Channel active và Publisher gửi onSubscribe.
2. Nếu Channel writable, chưa có request đang chờ và không có lần ghi nào đang chạy, gọi request(1).
3. Khi nhận onNext, chuyển callback về EventLoop, mã hóa phần tử và ghi ra Channel.
4. Khi ChannelFuture của lần ghi thành công, kiểm tra lại writability rồi mới request(1) tiếp.
5. Nếu Channel trở nên không writable, dừng yêu cầu phần tử mới.
6. Khi channelWritabilityChanged báo Channel writable trở lại, tiếp tục vòng điều khiển.
7. Nếu ghi lỗi hoặc Channel đóng, hủy Subscription và giải phóng tài nguyên đang sở hữu.

Sơ đồ trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> Requested: writable và request(1)
    Requested --> Writing: nhận onNext
    Writing --> Waiting: write thành công, Channel writable
    Writing --> Paused: write xong, Channel không writable
    Paused --> Waiting: Channel writable trở lại
    Requested --> Stopped: lỗi hoặc Channel đóng
    Writing --> Stopped: write lỗi hoặc Channel đóng
    Waiting --> Stopped: onError / onComplete / cancel
    Paused --> Stopped: onError / onComplete / cancel
~~~

Ví dụ sau minh họa một writer cho chuỗi String. Mỗi instance được gắn với một Channel riêng. Để giữ trạng thái nhất quán, mọi thay đổi trạng thái của adapter được đưa về EventLoop của Channel.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.CharsetUtil;
import org.reactivestreams.Subscriber;
import org.reactivestreams.Subscription;

final class DemandDrivenWriter
        extends ChannelInboundHandlerAdapter
        implements Subscriber<String> {

    private ChannelHandlerContext ctx;
    private Subscription upstream;
    private boolean requestOutstanding;
    private boolean writeInFlight;
    private boolean terminated;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        this.ctx = ctx;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        requestIfReady();
        ctx.fireChannelActive();
    }

    @Override
    public void onSubscribe(Subscription subscription) {
        dispatch(() -> {
            if (terminated || upstream != null) {
                subscription.cancel();
                return;
            }
            upstream = subscription;
            requestIfReady();
        });
    }

    @Override
    public void onNext(String value) {
        dispatch(() -> {
            if (terminated) {
                return;
            }
            if (!requestOutstanding || writeInFlight) {
                fail(new IllegalStateException("Publisher emitted beyond demand"));
                return;
            }

            requestOutstanding = false;
            writeInFlight = true;

            ByteBuf encoded =
                Unpooled.copiedBuffer(value, CharsetUtil.UTF_8);

            ctx.writeAndFlush(encoded).addListener(future -> {
                writeInFlight = false;

                if (!future.isSuccess()) {
                    fail(future.cause());
                    return;
                }

                requestIfReady();
            });
        });
    }

    @Override
    public void onError(Throwable error) {
        dispatch(() -> fail(error));
    }

    @Override
    public void onComplete() {
        dispatch(() -> terminated = true);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        requestIfReady();
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        terminated = true;
        if (upstream != null) {
            upstream.cancel();
        }
        ctx.fireChannelInactive();
    }

    private void requestIfReady() {
        if (!terminated
                && upstream != null
                && !requestOutstanding
                && !writeInFlight
                && ctx.channel().isActive()
                && ctx.channel().isWritable()) {

            requestOutstanding = true;
            upstream.request(1);
        }
    }

    private void dispatch(Runnable task) {
        ChannelHandlerContext current = ctx;
        if (current == null) {
            throw new IllegalStateException(
                "Add the handler to the pipeline before subscribing"
            );
        }
        current.executor().execute(task);
    }

    private void fail(Throwable cause) {
        if (terminated) {
            return;
        }
        terminated = true;
        if (upstream != null) {
            upstream.cancel();
        }
        ctx.fireExceptionCaught(cause);
    }
}
~~~

Cách sử dụng về mặt thứ tự:

~~~java
DemandDrivenWriter writer = new DemandDrivenWriter();

channel.eventLoop().execute(() -> {
    channel.pipeline().addLast(writer);
    publisher.subscribe(writer);
});
~~~

Đoạn khởi tạo giả định Channel đã được đăng ký với EventLoop. Thực hiện cả hai bước trên EventLoop để handlerAdded thiết lập ChannelHandlerContext trước khi Publisher gọi onSubscribe. Không dùng chung instance có state này cho nhiều Channel.

Ví dụ tập trung vào vòng demand và writability; khi đưa vào sản phẩm, cần bổ sung chính sách thông báo hoàn tất cho tầng gọi, timeout, giới hạn kích thước phần tử, xử lý handler bị gỡ khỏi pipeline và quy tắc đóng Channel của ứng dụng. onComplete trong ví dụ đánh dấu nguồn đã kết thúc, không tự đóng Channel vì Channel có thể còn phục vụ chiều giao tiếp khác.

Biến requestOutstanding ngăn adapter phát thêm request khi Publisher chưa trả phần tử đã yêu cầu. Biến writeInFlight giữ tối đa một lần ghi đang chờ. Khi Channel không writable, requestIfReady không yêu cầu thêm phần tử. Một onNext đã được yêu cầu trước thời điểm trạng thái chuyển sang không writable vẫn có thể đến; adapter chỉ nhận tối đa phần tử đó rồi dừng. Vì vậy phải giới hạn cả kích thước một phần tử.

ChannelFuture báo kết quả thao tác ghi của Netty ở phía local. Future thành công không chứng minh ứng dụng peer đã đọc, xác thực hoặc commit dữ liệu. Nếu cần xác nhận nghiệp vụ, giao thức ứng dụng phải có response hoặc acknowledgement riêng.

## 8. Điều tiết inbound: demand và đọc socket

Ở chiều inbound, Subscriber có thể chỉ muốn nhận thêm dữ liệu khi đã xử lý xong phần tử trước. Netty mặc định có thể tự đọc theo cấu hình AUTO_READ. Khi cần điều khiển nhịp đọc thủ công, ứng dụng có thể tắt auto-read và gọi read theo demand:

~~~java
channel.config().setAutoRead(false);

// Gọi trên EventLoop khi adapter có nhu cầu đọc thêm.
ctx.read();
~~~

Tuy nhiên, một lần gọi Channel.read() không tương ứng với một phần tử Reactive Streams. Một chu kỳ đọc có thể tạo ra nhiều channelRead; decoder cũng có thể tách một ByteBuf thành nhiều frame. Adapter inbound cần quản lý demand và hàng đợi riêng.

Một cách tổ chức thường dùng:

1. Khi Subscriber gọi request(n), tăng bộ đếm demand theo quy tắc Reactive Streams.
2. Nếu còn demand và chưa có read operation đang chờ, phát một yêu cầu đọc.
3. Khi channelRead nhận được message đã giải mã, chỉ phát tối đa số phần tử còn demand.
4. Nếu một chu kỳ đọc tạo ra nhiều message hơn demand, giữ phần dư trong hàng đợi có giới hạn hoặc thiết kế decoder/adapter để dừng giải mã đúng điểm.
5. Khi Subscriber xử lý xong và phát thêm demand, tiếp tục đọc.
6. Khi Channel inactive hoặc Subscription bị cancel, dừng đọc và giải phóng mọi message đang được adapter sở hữu.

Pseudo-code cho bộ điều phối đọc:

~~~java
// Pseudo-code: các biến được thay đổi trên EventLoop.
long demand;
boolean readRequested;

void requestMore(long n) {
    demand = addCap(demand, n);
    requestReadIfNeeded();
}

void requestReadIfNeeded() {
    if (demand > 0 && !readRequested && channel.isActive()) {
        readRequested = true;
        ctx.read();
    }
}

void onDecodedMessage(Object message) {
    if (demand > 0) {
        demand--;
        emitToSubscriber(message);
    } else {
        enqueueWithinByteAndItemLimits(message);
    }
}

void onReadCycleComplete() {
    readRequested = false;
    requestReadIfNeeded();
}
~~~

Đây là mô hình điều khiển, không phải adapter hoàn chỉnh. Cần bổ sung xử lý hàng đợi, lỗi, cancel, tràn demand và giải phóng message. Đặc biệt, không được tạo hàng đợi vô hạn để giữ các message đã đọc vượt demand.

Với TCP, nếu ứng dụng dừng đọc đủ lâu, receive buffer của hệ điều hành có thể đầy và cửa sổ TCP có thể làm chậm peer gửi. Đây là phản ứng ở tầng transport, không phải Reactive Streams demand. Với UDP, không có cơ chế flow control đầu-cuối tương đương TCP; nếu ứng dụng không đọc kịp, datagram có thể bị rơi ở tầng socket hoặc mạng. Adapter UDP cần chính sách pacing, giới hạn hàng đợi và drop/reject phù hợp.

## 9. Giới hạn theo byte, không chỉ theo số phần tử

request(1) là cách đơn giản để giới hạn số phần tử đang được xử lý, nhưng chưa chắc giới hạn được bộ nhớ. Ví dụ:

- Phần tử A có kích thước 200 byte.
- Phần tử B có kích thước 8 MB.
- Cả hai đều tiêu thụ một đơn vị demand.

Nếu kích thước phần tử biến thiên, adapter cần thêm một hoặc nhiều biện pháp:

- Giới hạn kích thước tối đa của một message/frame trước khi cấp phát bộ đệm lớn.
- Theo dõi số byte đang chờ trong hàng đợi của adapter.
- Chỉ cấp demand khi còn ngân sách byte.
- Dùng batch có giới hạn tổng byte thay vì chỉ giới hạn số item.
- Từ chối, tạm dừng hoặc drop dữ liệu theo chính sách rõ ràng khi vượt giới hạn.
- Tách hàng đợi theo từng kết nối để một peer chậm không chiếm hết bộ nhớ của các peer khác.

Ngưỡng WriteBufferWaterMark chỉ điều khiển outbound buffer của Channel. Nó không tự giới hạn queue trong Publisher, queue của adapter, executor hoặc các buffer do codec/TLS quản lý. Muốn có giới hạn bộ nhớ đầu-cuối, phải cộng ngân sách của tất cả các tầng.

## 10. EventLoop và thread của Publisher

Netty yêu cầu thao tác với Channel và state của pipeline tuân theo mô hình thread của EventLoop. Trong khi đó, Reactive Streams Publisher có thể gọi onNext trên thread của scheduler, thread của I/O client khác hoặc thread của chính bên phát dữ liệu.

Vì vậy adapter cần đưa các thao tác thay đổi state của Channel về đúng EventLoop. Ví dụ trong bài dùng ctx.executor().execute(...) để tuần tự hóa callback trước khi cập nhật requestOutstanding, writeInFlight hoặc gọi writeAndFlush.

Không nên:

- Chặn EventLoop bằng I/O đồng bộ, sleep hoặc chờ Future bằng sync()/await().
- Chạy phép tính CPU nặng trong channelRead hoặc channelWritabilityChanged.
- Giữ lock lâu trong callback I/O.
- Giả định mọi onNext luôn được gọi trên EventLoop của Channel.
- Tạo một executor không giới hạn để chuyển callback; executor đó chỉ chuyển điểm nghẽn sang một hàng đợi khác.

Nếu cần xử lý blocking I/O hoặc CPU nặng, dùng executor chuyên biệt có giới hạn concurrency và queue. Sau khi xử lý xong, gửi kết quả về EventLoop để ghi Channel. Luôn giữ thứ tự message nếu giao thức yêu cầu thứ tự.

## 11. Vị trí adapter trong ChannelPipeline

Pipeline có hướng đi khác nhau cho inbound và outbound:

- Inbound đi từ đầu pipeline về phía cuối.
- Outbound đi ngược từ handler gọi write về phía đầu pipeline.

Điều này ảnh hưởng trực tiếp đến adapter. Nếu adapter gọi ctx.writeAndFlush(), message đi qua các outbound handler nằm trước adapter trong pipeline. Nếu muốn message được mã hóa hoặc TLS hóa, phải đặt adapter ở vị trí để outbound event đi qua các encoder và SslHandler cần thiết.

Ví dụ pipeline thường có dạng:

~~~text
HEAD
  -> SslHandler
  -> FrameDecoder
  -> MessageDecoder
  -> MessageEncoder
  -> BusinessHandler / ReactiveAdapter
TAIL
~~~

Đây chỉ là sơ đồ minh họa. Với outbound, thứ tự thực tế được duyệt ngược từ nơi gọi write. Hãy kiểm tra hướng đi của từng handler thay vì suy luận từ thứ tự inbound. Khi adapter tự tạo ByteBuf đã encode sẵn, không cần MessageEncoder tương ứng cho message đó; nhưng TLS vẫn phải nằm trên đường outbound.

## 12. ByteBuf và quyền sở hữu dữ liệu

Netty dùng reference counting để quản lý nhiều ByteBuf. Reactive Streams không quy định quyền sở hữu hay thời điểm release của ByteBuf. Khi nối hai hệ thống, ứng dụng phải xác định rõ ai sở hữu từng buffer.

Trong ví dụ outbound, adapter nhận String bất biến rồi tạo ByteBuf mới bằng Unpooled.copiedBuffer. Khi gọi ctx.writeAndFlush(encoded), quyền sở hữu message được chuyển cho pipeline outbound của Netty. Không release thêm lần nữa sau khi đã chuyển quyền sở hữu.

Nếu Publisher phát trực tiếp ByteBuf, cần có hợp đồng rõ ràng:

- Nếu Publisher chuyển quyền sở hữu cho Subscriber, Subscriber phải chuyển tiếp hoặc release đúng một lần.
- Nếu Subscriber cần giữ ByteBuf sau khi callback onNext kết thúc, phải retain theo đúng quy tắc reference counting.
- Nếu callback onNext chỉ xếp công việc lên EventLoop rồi trả về, buffer phải còn hợp lệ trong thời gian chờ task. Có thể cần retain trước khi trả về và release nếu task không chuyển được buffer vào pipeline.
- Sau khi write thành công theo đường ownership của Netty, không tự release lần nữa.
- Khi cancel, lỗi, Channel đóng hoặc queue bị loại bỏ, phải release mọi ByteBuf mà adapter vẫn đang sở hữu.

Một lỗi ownership có thể tạo leak hoặc use-after-release. Dùng ResourceLeakDetector trong môi trường kiểm thử và kiểm tra refCnt ở các nhánh thành công, thất bại và hủy.

## 13. TLS, TCP và UDP làm thay đổi điều gì?

**TCP:** TCP cung cấp byte stream có thứ tự và flow control ở tầng transport. Channel writability vẫn là tín hiệu áp lực outbound cục bộ của Netty. Khi peer đọc chậm, áp lực có thể lan ngược qua socket send buffer về outbound buffer, nhưng isWritable không phải thông báo trực tiếp về trạng thái ứng dụng peer.

**UDP:** Mỗi lần ghi thường tương ứng với một datagram. UDP không có cơ chế điều tiết đầu-cuối và đảm bảo giao nhận như TCP. isWritable vẫn hữu ích để theo dõi khả năng ghi cục bộ, nhưng không thể ngăn peer hoặc mạng làm mất datagram. Cần giới hạn kích thước datagram, tốc độ gửi và chính sách drop.

**TLS:** SslHandler có thể tạo thêm record và duy trì buffer nội bộ trong quá trình mã hóa/giải mã. Writability của Channel vẫn phản ánh trạng thái ghi cục bộ theo pipeline và transport; nó không phải xác nhận TLS record đã được peer xử lý. Hãy đặt giới hạn cho plaintext, ciphertext và hàng đợi ứng dụng, đồng thời kiểm thử cả handshake, close_notify và lỗi TLS.

**HTTP/2 hoặc giao thức có multiplexing:** Flow control có thể tồn tại ở nhiều cấp như connection và stream. Không nên dùng một cờ Channel writable để thay thế window của từng stream. Adapter cần phối hợp tín hiệu ở đúng tầng giao thức.

## 14. Chọn cách tích hợp nào?

| Cách tích hợp | Phù hợp khi | Trách nhiệm backpressure |
|---|---|---|
| Netty handler thuần | Giao thức đơn giản, cần kiểm soát pipeline và transport trực tiếp | Ứng dụng tự phối hợp AUTO_READ, Channel.read(), isWritable và hàng đợi |
| Reactive Streams adapter ở biên pipeline | Ứng dụng đã có Publisher/Subscriber nhưng cần dùng Netty Channel trực tiếp | Adapter dịch demand sang nhịp đọc/ghi và áp giới hạn item/byte |
| Reactor Netty | Ứng dụng muốn API Mono/Flux và mô hình reactive được tích hợp sẵn với Netty | Framework điều phối phần lớn tương tác; ứng dụng vẫn phải giới hạn buffer, concurrency và xử lý cancel |
| Mô hình kết hợp | Cần Netty codec/TLS tùy chỉnh nhưng nghiệp vụ dùng reactive pipeline | Giữ pipeline ở tầng transport, chuyển sang reactive tại ranh giới message đã được giải mã |

Chọn Netty handler thuần khi event-driven flow đã đủ rõ và không cần một abstraction reactive xuyên suốt. Chọn adapter khi dữ liệu nghiệp vụ vốn đã là Publisher và muốn giữ giao thức demand/cancel. Chọn Reactor Netty khi API reactive là mô hình chính của ứng dụng và transport được framework hỗ trợ.

Dù chọn cách nào, vẫn cần trả lời được: hàng đợi nằm ở đâu, giới hạn theo item hay byte, khi nào dừng đọc/ghi, khi nào tiếp tục, ai sở hữu ByteBuf và điều gì xảy ra khi Channel đóng.

## 15. Kiểm thử bằng EmbeddedChannel

EmbeddedChannel cho phép kiểm thử handler và pipeline mà không cần mở socket thật. Nó phù hợp để xác minh logic điều phối demand và trạng thái của handler.

Các trường hợp nên kiểm thử:

1. Khi Channel active và writable, adapter yêu cầu phần tử đầu tiên.
2. Khi đã có request đang chờ, adapter không phát thêm request.
3. Sau onNext, adapter ghi đúng dữ liệu đã encode.
4. Khi write future thành công và Channel writable, adapter mới yêu cầu phần tử tiếp theo.
5. Khi Channel không writable, adapter dừng yêu cầu dữ liệu mới.
6. Khi Channel chuyển lại writable, adapter tiếp tục demand.
7. Khi write lỗi, adapter cancel upstream và phát lỗi.
8. Khi Channel inactive, adapter cancel upstream và không phát thêm request.
9. Khi Publisher vi phạm demand, adapter xử lý lỗi theo chính sách.
10. Khi ByteBuf bị loại bỏ do cancel hoặc lỗi, refCnt được giải phóng đúng.

Có thể cấu hình WriteBufferWaterMark thấp trong test để dễ tạo chuyển trạng thái writable. Cần điều khiển thời điểm write/flush và chạy pending tasks phù hợp với EmbeddedChannel. Luôn gọi finishAndReleaseAll() trong teardown để giải phóng message còn nằm trong channel.

EmbeddedChannel không mô phỏng đầy đủ socket send buffer, TCP window, scheduler của hệ điều hành, độ trễ mạng hoặc TLS handshake thực. Dùng thêm integration test qua loopback TCP/UDP và TLS khi cần xác minh hành vi transport. Với kiểm thử tải, quan sát cả số byte pending và mức dùng bộ nhớ, không chỉ số lần channelWritabilityChanged.

## 16. Quan sát backpressure trong vận hành

Để tìm ra tầng gây nghẽn, nên đo các chỉ số sau:

- Số Channel hiện writable và không writable.
- Thời gian một Channel liên tục ở trạng thái không writable.
- Số lần chuyển writable/unwritable trên mỗi Channel.
- Số byte outbound đang chờ và kích thước message lớn nhất.
- Số item và số byte đang chờ trong adapter.
- Demand hiện tại hoặc số request đang outstanding.
- Thời gian từ onNext đến khi ChannelFuture hoàn tất.
- Số lần write thất bại, cancel, timeout và Channel đóng.
- Số message inbound bị giữ, từ chối hoặc drop do hết ngân sách.

Không nên chỉ ghi log mỗi lần trạng thái đổi trên tất cả Channel trong tải lớn. Dùng metric có cardinality được kiểm soát, log có lấy mẫu và gắn correlation ID khi điều tra một kết nối cụ thể.

Nếu Channel thường xuyên không writable, hãy kiểm tra tốc độ đọc của peer, băng thông, kích thước message, tần suất flush và chi phí xử lý outbound. Nếu Channel writable nhưng queue của adapter vẫn tăng, vấn đề nằm trước Channel hoặc adapter chưa chuyển demand đúng cách.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi request(Long.MAX_VALUE) rồi chỉ kiểm tra isWritable ở đầu luồng | Publisher có thể phát nhanh và lấp đầy queue trước khi Channel báo áp lực | Request theo batch nhỏ hoặc từng phần tử; dừng request khi không writable |
| Cho rằng isWritable=false sẽ tự chặn write | Outbound buffer vẫn có thể tăng | Chủ động dừng upstream và giới hạn queue |
| Coi channelWritabilityChanged là ACK từ peer | Ứng dụng xác nhận dữ liệu quá sớm | Dùng response/ACK ở tầng giao thức khi cần xác nhận |
| Coi một Channel.read() là một message | Sai khi một chu kỳ đọc trả nhiều message hoặc một phần frame | Dựa trên decoder và bộ đếm demand, không dựa trên số lần read |
| Chỉ giới hạn số item | Một item rất lớn vẫn có thể tiêu thụ nhiều bộ nhớ | Giới hạn cả kích thước item và tổng byte |
| Gọi writeAndFlush từ thread bất kỳ và sửa state không đồng bộ | Race condition, sai thứ tự hoặc vi phạm mô hình EventLoop | Đưa state và thao tác Channel về EventLoop |
| Chặn EventLoop để đợi write hoàn tất | Các Channel khác trên EventLoop bị trì hoãn | Dùng ChannelFuture listener |
| Quên cancel khi Channel đóng | Publisher tiếp tục tạo dữ liệu cho kết nối đã mất | Hủy Subscription trong channelInactive và các nhánh lỗi |
| Không xác định ownership của ByteBuf | Leak hoặc double release | Viết rõ hợp đồng retain/transfer/release cho từng nhánh |

## 18. Quy trình thiết kế adapter

Trước khi triển khai, hãy xác định:

1. **Ranh giới phần tử:** Một phần tử reactive là frame, command, record hay ByteBuf? Decoder nào tạo ra ranh giới đó?
2. **Chiều dữ liệu:** Adapter nhận Publisher để ghi outbound hay biến inbound message thành Publisher?
3. **Ngân sách:** Giới hạn item, byte, số write đang chạy và tổng queue của mỗi Channel là bao nhiêu?
4. **Tín hiệu tạm dừng:** Outbound dựa trên isWritable; inbound dựa trên demand và chính sách AUTO_READ/Channel.read().
5. **Tín hiệu tiếp tục:** Outbound tiếp tục khi Channel writable và write trước đã hoàn tất; inbound tiếp tục khi demand còn và queue còn chỗ.
6. **Thread:** State nào chỉ được thay đổi trên EventLoop? Callback từ Publisher được chuyển về EventLoop bằng cách nào?
7. **Ownership:** Ai retain, release và chuyển quyền sở hữu ByteBuf?
8. **Kết thúc:** onComplete, onError, cancel và channelInactive được ánh xạ với nhau ra sao?
9. **Xác nhận:** Ứng dụng cần biết local write hoàn tất hay cần ACK từ peer?
10. **Kiểm thử:** Có test chuyển writable/unwritable, demand, cancel, lỗi và giải phóng buffer không?

Viết các giới hạn này thành invariant của adapter. Ví dụ: mỗi Channel chỉ có tối đa một request outstanding, tối đa một write đang chờ và tối đa 256 KiB dữ liệu trong queue ứng dụng. Các con số cần được hiệu chỉnh bằng tải thực tế, nhưng invariant phải có thể kiểm tra được.

## 19. Bài tập tự đánh giá

**Bài 1.** Publisher đã nhận request(100), nhưng Channel vừa chuyển sang không writable. Adapter có thể ngăn 100 phần tử đó được phát ra ngay lập tức không?

Gợi ý: request đã cấp demand cho Publisher. Tín hiệu writability mới không tự thu hồi demand đã cấp. Hãy giảm batch size, giới hạn queue và thiết kế điểm dừng cho các request tiếp theo.

**Bài 2.** channelReadComplete được gọi. Có thể gọi onComplete cho Publisher inbound không?

Không. channelReadComplete chỉ kết thúc một chu kỳ đọc. Publisher chỉ complete khi nguồn dữ liệu hoặc chính sách adapter xác định luồng đã kết thúc bình thường.

**Bài 3.** Channel.isWritable() trả về true. Có thể kết luận peer đã xử lý xong message trước không?

Không. Đây là trạng thái buffer outbound local. Muốn biết peer đã xử lý, cần ACK hoặc response ở tầng giao thức.

**Bài 4.** Publisher phát ByteBuf và adapter chuyển task sang EventLoop. Vì sao cần nghĩ đến retain/release?

Vì callback onNext có thể kết thúc trước khi task chạy. Nếu bên phát release buffer sau callback, task sẽ giữ một tham chiếu không còn hợp lệ. Adapter phải có hợp đồng ownership và giữ tham chiếu đúng cách.

**Bài 5.** Một lần ctx.read() tạo ra năm frame, trong khi downstream chỉ còn demand hai. Adapter cần làm gì?

Chỉ phát hai frame theo demand; phần còn lại phải được giữ trong hàng đợi có giới hạn hoặc tránh giải mã/đọc quá mức bằng thiết kế phù hợp. Không được phát vượt demand hoặc để queue tăng vô hạn.

## 20. Kết luận

Sự kiện I/O, Channel writability và Reactive Streams demand là ba cơ chế độc lập. EventLoop và ChannelPipeline mô tả cách Netty xử lý I/O; isWritable và channelWritabilityChanged mô tả áp lực của outbound buffer cục bộ; request(n) và Subscription mô tả lượng dữ liệu Subscriber cho phép Publisher phát.

Một tích hợp đúng phải chuyển tín hiệu giữa các tầng bằng adapter có state rõ ràng, chạy đúng EventLoop, giới hạn cả số phần tử lẫn số byte, quản lý ByteBuf chính xác và xử lý đầy đủ lỗi/hủy/đóng Channel. Khi đó backpressure mới đi xuyên từ tầng ứng dụng đến transport thay vì dừng lại ở một cờ writable hoặc một hàng đợi không giới hạn.

