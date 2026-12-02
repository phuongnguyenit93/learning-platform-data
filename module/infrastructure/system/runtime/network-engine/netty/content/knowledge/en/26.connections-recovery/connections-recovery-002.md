# ReadTimeoutHandler, WriteTimeoutHandler và phạm vi thời hạn

## 1. Vì sao một hệ thống Netty cần nhiều loại timeout?

Một client kết nối TCP tới server Netty, gửi yêu cầu và chờ kết quả. Sự cố có thể xuất hiện ở những thời điểm rất khác nhau: TCP chưa kết nối được, TLS chưa bắt tay xong, đầu bên kia ngừng gửi dữ liệu, yêu cầu mắc kẹt trong hàng đợi nghiệp vụ, hoặc dữ liệu phản hồi chưa được ghi ra khỏi pipeline. Dùng một giá trị “timeout 10 giây” cho tất cả các tình huống sẽ dễ đóng nhầm kết nối hợp lệ và không phát hiện được những yêu cầu đã chờ quá lâu.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client/server bất đồng bộ dựa trên `EventLoop`, `Channel` và pipeline handler. Netty cung cấp `ReadTimeoutHandler`, `WriteTimeoutHandler` và `IdleStateHandler` để theo dõi một số loại thời gian ở mức kênh. Ứng dụng vẫn phải tự thiết kế **deadline đầu-cuối** cho từng yêu cầu, giới hạn tải và phục hồi kết nối khi cần.

Xét ví dụ một client gọi API qua một kết nối TCP đã được thiết lập:

1. Client gửi `GET /orders/42`; server nhận đủ yêu cầu trong 20 ms.
2. Worker của server chờ queue 800 ms rồi truy vấn cơ sở dữ liệu 3 giây.
3. Server ghi phản hồi thành công vào kênh trong 5 ms, nhưng client đã đặt deadline 2 giây.
4. Kết quả phản hồi “ghi thành công” ở server **không có nghĩa** yêu cầu được hoàn tất đúng hạn ở phía client.

Để hiểu và giải quyết đúng, cần phân biệt **thời điểm bắt đầu tính**, **sự kiện nào làm đồng hồ được đặt lại**, **phạm vi được bảo vệ**, **hành động khi quá giờ** và **ngân sách thời gian còn lại**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích điều kiện kích hoạt `ReadTimeoutHandler` và `WriteTimeoutHandler`, khác nhau giữa write timeout và writer-idle.
- Đặt timeout vào vị trí phù hợp trong pipeline TCP/HTTP/TLS mà không nhầm thời gian kết nối với thời gian xử lý yêu cầu.
- Thiết kế deadline đầu-cuối, chuyển ngân sách thời gian qua queue, worker, downstream và retry.
- Xử lý exception, đóng kết nối, giải phóng `ByteBuf`/promise và tránh chặn `EventLoop`.
- Kiểm thử tình huống không có dữ liệu, ghi bị treo, client chậm, multiplexing và phục hồi kết nối.

## 2. Bảng phân biệt các loại thời hạn

| Cơ chế | Phạm vi theo dõi | Bắt đầu / đặt lại khi nào? | Khi hết hạn | Không bảo đảm điều gì? |
| --- | --- | --- | --- | --- |
| `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Một nỗ lực thiết lập TCP ở client | Khi `Bootstrap.connect(...)` bắt đầu nỗ lực kết nối | Kết nối thất bại; tương lai kết nối báo lỗi | Không giới hạn TLS, đọc dữ liệu, thời gian xử lý request |
| `SslHandler` handshake timeout | Một phiên bắt tay TLS | Khi quá trình handshake bắt đầu | Handshake thất bại; kênh thường được đóng | Không đo thời gian xử lý ứng dụng sau handshake |
| `ReadTimeoutHandler` | **Mức Channel**: không có inbound read event đi qua handler trong một khoảng | Đo khoảng không đọc từ lúc handler hoạt động và từ hoạt động đọc gần nhất | Phát `ReadTimeoutException` và mặc định đóng kênh | Không giới hạn thời gian xử lý của request khi kênh vẫn nhận dữ liệu |
| `WriteTimeoutHandler` | **Từng thao tác write** đang chờ hoàn tất | Bắt đầu khi một `write(...)` đi qua handler; theo dõi `ChannelPromise` tương ứng | Phát `WriteTimeoutException` và mặc định đóng kênh | Không đo khoảng im lặng khi **không có write**; không chứng minh peer đã nhận dữ liệu |
| `IdleStateHandler` | Không có inbound, outbound, hoặc cả hai tùy cấu hình | Bộ đếm idle được reset theo sự kiện đọc/ghi mà handler quan sát | Phát `IdleStateEvent` để ứng dụng tự quyết định | Mặc định không đóng kênh; không phải deadline cho một request |
| Deadline ứng dụng | Một yêu cầu, một thao tác nghiệp vụ hoặc một luồng công việc | Bắt đầu tại thời điểm nhận trách nhiệm xử lý; tính từ hạn chót cố định | Ứng dụng tự trả timeout, hủy/từ chối, giải phóng tài nguyên | Không thay thế phát hiện mất kết nối hoặc giới hạn hàng đợi |

**Hai điểm quan trọng:** `ReadTimeoutHandler` đo **khoảng không có dữ liệu đến tại vị trí của nó trong pipeline**, còn `WriteTimeoutHandler` đo **thời gian một write chưa hoàn tất**. Không handler nào tự động đặt deadline cho toàn bộ việc “nhận request → chờ queue → xử lý → nhận phản hồi”.

### 2.1. Minh họa thời gian

```text
T0       T1              T2                  T3              T4
|--------|---------------|-------------------|---------------|
connect  request đủ      vào worker         có kết quả      gửi đáp ứng
         [queue wait]    [business / DB]                      [write]
         <---------------- request deadline ----------------->

ReadTimeoutHandler: đo im lặng của inbound events trên Channel.
WriteTimeoutHandler: đo từng write promise còn chờ tại T4 trở đi.
Request deadline: tính từ T1 (hoặc thời điểm gateway nhận request) đến hoàn tất;
                  không reset chỉ vì vừa nhận thêm byte, vừa retry hay vừa ghi.
```

Với protocol cho phép nhiều request dùng chung một kênh, T1/T2/T3/T4 xảy ra **đồng thời cho nhiều request**. Không được dùng một bộ đếm read-idle của Channel để suy ra deadline riêng của từng request.

## 3. ReadTimeoutHandler: không có hoạt động đọc trong một khoảng

`ReadTimeoutHandler` thuộc `io.netty.handler.timeout`, kế thừa hành vi theo dõi reader idle từ `IdleStateHandler`. Khi không có inbound read event đi qua handler trong khoảng cấu hình, nó phát `ReadTimeoutException` qua pipeline và theo hành vi mặc định **đóng Channel**. Ngữ nghĩa là **inbound inactivity**, không phải “toàn bộ yêu cầu đọc quá chậm”.

Đặt `ReadTimeoutHandler(15, TimeUnit.SECONDS)` nghĩa là khi kênh không có hoạt động đọc mà handler nhận diện trong khoảng 15 giây thì kênh bị coi là đọc quá hạn. Timer chạy theo cơ chế scheduler của Netty; thời điểm kích hoạt có thể trễ một chút vì lập lịch và tải `EventLoop`, không phải cam kết thời gian thực tuyệt đối.

### 3.1. Vị trí trong pipeline quyết định thế nào là “đã đọc”

Pipeline Netty xử lý inbound theo thứ tự từ đầu đến cuối. Vì handler chỉ thấy sự kiện **đi tới chính nó**, vị trí đặt có ý nghĩa:

```text
TCP inbound ByteBuf
       |
       v
[LineBasedFrameDecoder] -- chỉ chuyển frame hoàn chỉnh
       |
       v
[ReadTimeoutHandler]   -- đếm hoạt động đọc của frame hoàn chỉnh
       |
       v
[StringDecoder] -> [BusinessHandler]
```

Nếu đặt `ReadTimeoutHandler` **trước** frame decoder, các mảnh byte nhận đều đặn có thể giữ kết nối “còn hoạt động”, dù client chưa gửi đủ một frame. Đặt **sau** frame decoder giúp đo khoảng cách giữa các frame hoàn chỉnh đi qua, hạn chế kiểu gửi nhỏ giọt không hoàn tất frame. Dù vậy vẫn cần giới hạn kích thước frame, thời gian xây dựng header/body và tốc độ đọc tối thiểu theo giao thức; một handler không thể thay thế toàn bộ cơ chế chống slow client.

Nếu có `SslHandler`, các sự kiện handshake TLS và dữ liệu ứng dụng cũng có phạm vi khác nhau. Ví dụ một read timeout đặt sau bộ giải mã ứng dụng có thể kích hoạt dù TLS đang hoạt động nhưng chưa có request hợp lệ. Hãy giới hạn **thời gian handshake TLS** bằng chính cấu hình `SslHandler`; chỉ đo sự im lặng của ứng dụng ở giai đoạn thích hợp.

### 3.2. Các tình huống dễ hiểu sai

- **Ứng dụng gửi push một chiều:** server thường xuyên ghi sự kiện cho client nhưng client không bao giờ gửi request. Read timeout vẫn có thể đóng kết nối hợp lệ; nên dùng protocol ping/pong, heartbeat hoặc idle policy có tính đến chiều dữ liệu.
- **Request đã nhận xong, worker chạy 30 giây:** nếu không còn inbound event, read timeout 10 giây có thể đóng kết nối dù worker vẫn đang tính toán. Deadline nghiệp vụ và trạng thái request phải điều phối cách này.
- **HTTP keep-alive:** thời gian không có request giữa hai lần sử dụng một connection không đồng nghĩa với request đang treo. Chính sách giữ kết nối nhàn rỗi phải tách khỏi deadline khi đang phục vụ request.
- **HTTP/2/WebSocket:** một frame/ping trên kênh có thể reset trạng thái read-idle dù một stream/request khác đã quá hạn; cần timeout ở mức stream/request riêng.
- **TCP bị mất đường truyền:** khi không có dữ liệu, read timeout/heartbeat giúp phát hiện tình trạng im lặng theo chính sách; không chứng minh ngay lập tức đầu bên kia đã chết.

### 3.3. Khi nào nên dùng IdleStateHandler thay thế?

`ReadTimeoutHandler` phù hợp nếu chính sách đơn giản là: “sau N giây không có dữ liệu cần thiết thì đóng channel”. Nếu cần thực hiện nhiều bước như **gửi ping sau 20 giây reader-idle, đợi pong thêm 5 giây rồi mới đóng**, `IdleStateHandler` và một handler theo dõi heartbeat thường rõ ràng hơn. `IdleStateHandler` phát `IdleStateEvent`, còn ứng dụng chịu trách nhiệm viết ping, quản lý số lần bỏ lỡ và đóng kênh nếu cần.

Không nên gửi ping vô hạn khi không có pong: heartbeat cũng tiêu thụ write buffer và băng thông. Giới hạn số heartbeat đang chờ và tổng thời gian chờ phản hồi.

## 4. WriteTimeoutHandler: một write chưa hoàn tất đúng hạn

`WriteTimeoutHandler` là outbound handler; với từng thao tác `write(...)` đi qua nó, Netty theo dõi `ChannelPromise` tương ứng. Nếu write chưa hoàn tất sau khoảng cấu hình, nó phát `WriteTimeoutException` và theo mặc định đóng `Channel`. Nếu promise đã hoàn tất, bộ hẹn giờ của write được hủy.

Ví dụ: server gọi `ctx.writeAndFlush(response)` nhưng socket outbound chậm, pending writes không thoát được. `WriteTimeoutHandler(3, TimeUnit.SECONDS)` có thể phát hiện một write bị treo quá 3 giây.

**Write thành công ở Netty không có nghĩa client ứng dụng đã đọc hoặc xử lý phản hồi.** Kết quả thành công của `ChannelFuture`/`ChannelPromise` là cam kết ở lớp ghi của pipeline/transport; TCP/TLS, buffer hệ điều hành và peer còn các bước khác. Muốn biết phía bên kia đã xử lý xong phải có application acknowledgement phù hợp.

### 4.1. Phân biệt writer idle với write timeout

| Tình huống | `WriteTimeoutHandler` | `IdleStateHandler` với writer idle |
| --- | --- | --- |
| 30 giây không gọi write | Không có write đang chờ để áp dụng timeout | Có thể phát `WRITER_IDLE` |
| Một write bị pending quá 5 giây | Có thể phát `WriteTimeoutException` nếu giới hạn là 5 giây | Chỉ đánh giá hoạt động ghi/idle, không thay thế deadline của promise |
| Gọi write rất thường xuyên nhưng client đọc chậm | Theo dõi các promise đang pending | Các sự kiện write có thể tiếp tục làm mới mốc writer idle |
| Cần chủ động gửi heartbeat theo chu kỳ | Không đúng nhiệm vụ | Thích hợp nếu phối hợp với logic ứng dụng |

### 4.2. Quan hệ với write buffer và backpressure

`Channel.isWritable()` phản ánh áp lực gửi theo write buffer watermark và một số giới hạn writability khác. Khi outbound quá nhiều, Netty có thể chuyển trạng thái sang không writable. `WriteTimeoutHandler` **không thay thế** các biện pháp:

1. Dừng sinh/chuyển thêm phản hồi khi `isWritable() == false`; tiếp tục khi `channelWritabilityChanged` và nguồn còn nhu cầu.
2. Giới hạn số request/response đang xử lý, kích thước phản hồi, write backlog và thời gian client đọc chậm.
3. Dùng `ChannelFutureListener` để xử lý thành công/thất bại từng write; quản lý `ByteBuf` theo reference counting khi chuyển ownership.
4. Đặt thời gian write timeout phù hợp với kích thước payload, bandwidth và lưu lượng thật; timeout quá nhỏ làm ngắt nhầm client kết nối chậm hợp lệ.

Không “sửa” vấn đề client chậm bằng cách tiếp tục gọi `writeAndFlush` vô hạn. Khi write buffer tăng mãi, hết bộ nhớ có thể xảy ra trước khi timeout hữu ích.

## 5. Ví dụ Java/Netty 4.x: server trả lời theo dòng

Ví dụ dưới dùng TCP dạng text: mỗi request kết thúc bằng ký tự xuống dòng, phản hồi `PONG` hoặc `OK`. Pipeline đặt `ReadTimeoutHandler` **sau frame decoder** để coi một dòng hoàn chỉnh là hoạt động đọc. `WriteTimeoutHandler` đặt trên đường outbound để theo dõi promise của các phản hồi. Hai handler đều có mặc định đóng kết nối khi timeout.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.ReadTimeoutException;
import io.netty.handler.timeout.ReadTimeoutHandler;
import io.netty.handler.timeout.WriteTimeoutException;
import io.netty.handler.timeout.WriteTimeoutHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class TimeoutLineServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup io = new NioEventLoopGroup();
        try {
            Channel server = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ChannelPipeline p = ch.pipeline();

                        p.addLast("frame", new LineBasedFrameDecoder(4096));
                        p.addLast("readTimeout",
                            new ReadTimeoutHandler(20, TimeUnit.SECONDS));
                        p.addLast("decoder",
                            new StringDecoder(StandardCharsets.UTF_8));
                        p.addLast("encoder",
                            new StringEncoder(StandardCharsets.UTF_8));
                        p.addLast("writeTimeout",
                            new WriteTimeoutHandler(4, TimeUnit.SECONDS));
                        p.addLast("business", new CommandHandler());
                    }
                })
                .bind(8080).sync().channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            io.shutdownGracefully().sync();
        }
    }

    private static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Ví dụ rất nhẹ; tác vụ nặng phải chuyển sang executor hữu hạn.
            String reply = "PING".equalsIgnoreCase(line.trim())
                ? "PONG\n" : "OK\n";

            ctx.writeAndFlush(reply)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            if (cause instanceof ReadTimeoutException) {
                System.err.println("No complete inbound line before read timeout");
            } else if (cause instanceof WriteTimeoutException) {
                System.err.println("A pending write exceeded write timeout");
            } else {
                System.err.println("Channel error: " + cause);
            }
            // Read/WriteTimeoutHandler đã có chính sách đóng mặc định;
            // đóng thêm tại đây là idempotent trong ví dụ này.
            ctx.close();
        }
    }
}
```

Một số điểm cần hiểu rõ:

- Luồng đọc đi từ `frame → readTimeout → decoder → business`. Tại điểm đặt này, byte đến nhưng chưa tạo được dòng hoàn chỉnh **không** làm reset đồng hồ quan sát của `readTimeout`.
- Luồng outbound từ `business` đi ngược qua `writeTimeout → encoder → head`. Timer của write áp dụng cho promise của phản hồi được ghi.
- Đoạn `channelRead0` chỉ xử lý rất nhẹ, không `Thread.sleep`, không gọi đồng bộ DB/HTTP, không `sync()/await()` trên `EventLoop`.
- `SimpleChannelInboundHandler<String>` không giữ `ByteBuf`; các `ByteBuf` do decoder nhận có vòng đời riêng. Nếu chuyển `ByteBuf` sang executor bất đồng bộ, phải chuyển quyền sở hữu đúng cách bằng `retain()`/copy và `release()` tại đường hoàn tất/hủy.
- Ví dụ không có TLS, xác thực, request deadline riêng, quota hay reconnect; đó là các trách nhiệm bổ sung của hệ thống thực tế.

**Kỳ vọng khi thử thủ công:** một client kết nối nhưng không gửi dòng hoàn chỉnh sẽ bị đóng sau khoảng 20 giây, kể từ mốc đọc gần nhất mà `ReadTimeoutHandler` nhận được. Một client liên tục gửi `PING\n` sẽ nhận `PONG\n`; việc ghi phản hồi bình thường không tự làm đồng hồ read timeout được reset.

### 5.1. Lựa chọn vị trí theo giao thức

- **HTTP/1.1:** nếu đo thời gian giữa các phần của request, cần hiểu sự kiện do `HttpServerCodec`/`HttpObjectAggregator` phát ra. Đặt sau aggregator chỉ thấy `FullHttpRequest`, có thể dùng để đòi hỏi request đầy đủ trước khi hết hạn; giới hạn header/body riêng vẫn cần thiết.
- **HTTP/2:** mỗi kết nối có nhiều stream. Read timeout của channel không thể phân biệt stream A đã treo 20 giây với stream B vẫn đang hoạt động; deadline phải nằm tại request/stream. Chú ý flow control của HTTP/2 khi xử lý write timeout.
- **WebSocket:** kết nối có thể sống rất lâu dù không có tin nhắn nghiệp vụ. Dùng ping/pong và idle policy theo đặc tính ứng dụng; phân biệt heartbeat với deadline của từng lệnh qua WebSocket.
- **TLS:** đặt `SslHandler` trong pipeline đúng thứ tự; handshake timeout thuộc `SslHandler`. Tránh để read timeout ở lớp ứng dụng đóng kênh trong giai đoạn bắt tay có thời gian dài hơn chính sách.

## 6. Phạm vi deadline: kết nối, request và từng thao tác

Một **timeout** thường được diễn đạt là “nếu thao tác X mất hơn N giây thì báo lỗi”. **Deadline** là một thời điểm chót cố định cho toàn bộ công việc. Mỗi bước con phải sử dụng **phần thời gian còn lại**, không được tự bắt đầu lại một đồng hồ N giây ở mỗi bước.

Ví dụ ngân sách tổng cho request là 2.000 ms:

```text
Request accepted ────────────────────────────────────────────────── Deadline
      0 ms            250 ms       750 ms        1.600 ms         2.000 ms
       |--- queue ------|--- service ---|------ downstream ------|--- write ---|
       |<---------------------- tổng <= 2.000 ms ------------------------------>|
```

Giả sử queue đã chờ 600 ms, handler không thể cấp **thêm** 2.000 ms cho DB và 2.000 ms cho ghi phản hồi mà vẫn hứa deadline 2.000 ms. Giới hạn của downstream phải là `min(configuredDownstreamTimeout, remainingBudget)`. Nếu `remainingBudget <= 0` thì dừng trước khi thực hiện việc tốn tài nguyên.

### 6.1. Tính thời hạn bằng đồng hồ đơn điệu

Trong một tiến trình JVM, dùng `System.nanoTime()` để đo thời lượng, vì đồng hồ này phục vụ phép đo elapsed time và không bị ảnh hưởng bởi thay đổi giờ hệ thống như đồng hồ wall-clock. Code sau là một đối tượng ngân sách đơn giản:

```java
import java.util.concurrent.TimeUnit;

final class RequestDeadline {
    private final long deadlineNanos;

    private RequestDeadline(long timeoutNanos) {
        this.deadlineNanos = System.nanoTime() + timeoutNanos;
    }

    static RequestDeadline after(long timeout, TimeUnit unit) {
        if (timeout <= 0) {
            throw new IllegalArgumentException("timeout must be > 0");
        }
        return new RequestDeadline(unit.toNanos(timeout));
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }

    long capTo(long localLimit, TimeUnit unit) {
        return Math.min(unit.toNanos(localLimit), remainingNanos());
    }
}
```

Đây là mẫu dành cho các timeout có thời lượng thực tế, không gần giới hạn `long` (ví dụ millisecond/second, không phải hàng trăm năm). Không gửi giá trị `System.nanoTime()` của máy A lên máy B: các process/máy có mốc thời gian khác nhau. Khi truyền deadline qua mạng, có thể gửi **thời lượng còn lại** (đã trừ thời gian tại gateway), hoặc deadline thời gian thực kèm chính sách xử lý lệch đồng hồ và trễ truyền.

### 6.2. Vòng đời một request bất đồng bộ

Mỗi request cần một trạng thái hoàn tất duy nhất để cạnh tranh giữa success, timeout, cancel và channel close được giải quyết đúng một lần:

```text
onRequest(req):
    validate(req)
    deadline = nowMonotonic() + requestBudget
    if noCapacityOrDeadlineExpired:
        reject(req); return

    acquire bounded permit
    schedule deadline callback on EventLoop
    dispatch async work with remaining budget (no blocking EventLoop)

    onSuccess(result):
        if completeExactlyOnce():
            cancel deadline callback
            if channel/stream still valid and remaining budget > 0:
                write response; handle ChannelFuture
            else:
                discard late result
            release permits/resources

    onTimeout / onCancellation / onChannelClose:
        if completeExactlyOnce():
            prevent stale response
            cancel/abort work if supported
            release permits/resources
            return protocol error only if safe and channel still writable
```

Trong Java, `AtomicBoolean.compareAndSet(false, true)` hoặc một trạng thái yêu cầu được điều phối trên chính `EventLoop` giúp bảo đảm không có hai callback cùng phát phản hồi hoặc giải phóng permit hai lần. Một timeout callback chạy trên EventLoop cần xử lý thật ngắn; việc hủy downstream có thể bất đồng bộ và chưa chắc lập tức ngừng công việc đang chạy. Khi dùng `ScheduledFuture`, hủy lịch đã tạo khi request hoàn tất; xóa request khỏi bảng theo dõi để tránh giữ bộ nhớ cho đến hạn chót.

**Phân biệt ba thời điểm hoàn tất:** (1) nghiệp vụ tạo ra kết quả, (2) pipeline hoàn tất write promise, (3) peer xác nhận đã xử lý. Tùy giao thức và SLO, deadline có thể kết thúc tại một trong ba mốc; phải định nghĩa rõ trong contract và metric.

## 7. Tương tác với phục hồi kết nối và retry

Read/write timeout thường kéo theo đóng channel, nhưng **không tự tạo kết nối mới**. Client cần quan sát kết quả connect, `exceptionCaught` và `closeFuture()`; sau đó chọn retry/reconnect theo chính sách ứng dụng.

Một quy trình client an toàn có thể là:

1. Bắt đầu một **overall deadline** cho yêu cầu trước nỗ lực connect đầu tiên.
2. Mỗi lần connect có `CONNECT_TIMEOUT_MILLIS` riêng; TLS có handshake timeout riêng; tổng thời gian các bước đều bị chặn bởi ngân sách còn lại.
3. Nếu kết nối lỗi, quyết định retry theo loại lỗi và tính idempotent của thao tác. Với lệnh có thể đã được server thực thi nhưng phản hồi bị mất, không gửi lại mù quáng: dùng `request-id` và cơ chế idempotency/deduplication phía server.
4. Reconnect bằng exponential backoff có jitter và giới hạn số lần; thực hiện bằng scheduler không chặn, không `Thread.sleep` trên `EventLoop`.
5. Reuse được channel mới không có nghĩa **reset** overall deadline của yêu cầu cũ. Nếu hạn còn 80 ms, chỉ cân nhắc retry khi có đủ thời gian để thực sự có ích.
6. Hủy timeout/watchdog gắn với channel cũ và loại callback trễ khỏi request mới bằng request-id/generation id; tránh double-complete và ghi nhầm kênh.

Các ví dụ cấu hình riêng cho client và TLS:

```java
// Cấu hình khi Bootstrap client được tạo:
bootstrap.option(io.netty.channel.ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000);

// Khi thêm TLS vào pipeline:
io.netty.handler.ssl.SslHandler ssl =
    sslContext.newHandler(channel.alloc());
ssl.setHandshakeTimeout(2, java.util.concurrent.TimeUnit.SECONDS);
channel.pipeline().addFirst("ssl", ssl);

// Các giới hạn trên là cục bộ từng giai đoạn.
// Request deadline phải được quản lý riêng và giới hạn thời gian còn lại.
```

Cấu hình ví dụ giả định có sẵn `bootstrap`, `sslContext`, `channel`, không phải chương trình độc lập. Nếu ứng dụng yêu cầu deadline 1,5 giây thì timeout handshake 2 giây không được phép kéo cả yêu cầu vượt 1,5 giây; cần tính ngân sách còn lại và hủy/đóng khi overall deadline đến hạn.

### 7.1. Những trường hợp đặc biệt

| Tình huống | Điều cần làm |
| --- | --- |
| HTTP client chờ response header | Dùng deadline riêng cho request hoặc header; inbound từ request khác không được kéo dài deadline đó |
| Long polling / streaming có chủ đích chờ lâu | Cho phép read inactivity của ứng dụng theo giao thức; vẫn có deadline/heartbeat phù hợp |
| Nhiều HTTP/2 stream dùng chung một channel | Đếm deadline riêng theo stream; chỉ đóng cả connection khi có lỗi ở mức connection |
| Hệ thống dùng TLS | Tách thời hạn handshake, chờ read ứng dụng, write promise và đóng TLS; xử lý `SslHandshakeTimeoutException` |
| Server đợi ACK nghiệp vụ | Thêm deadline riêng cho ACK; write promise thành công không thay ACK |
| Client dừng đọc | Kết hợp `WriteTimeoutHandler` với write buffer watermark, giới hạn công việc đang chờ và chính sách slow consumer |
| Peer gửi từng byte để kéo dài kết nối | Giới hạn kích thước, tốc độ tối thiểu và thời gian hoàn thành frame/header; đừng chỉ đo từng mảnh bytes |
| Server mất CPU vì chặn EventLoop | Chuyển xử lý nặng sang executor hữu hạn; timeout scheduling cũng có thể trễ khi EventLoop bị chặn |

## 8. Xử lý timeout đúng với backpressure và tài nguyên

Khi timeout xảy ra, chỉ gọi `ctx.close()` chưa đủ cho hệ thống có worker, `ByteBuf`, queue và downstream đang chạy. Những đối tượng này có thể sống lâu hơn channel và tiếp tục tiêu thụ tài nguyên.

- **Giải phóng capacity:** request đã nhận phải trả lại permit hoặc giảm `inFlight` đúng một lần, kể cả khi timeout, hủy, đóng channel hoặc write thất bại.
- **Giải phóng dữ liệu:** khi di chuyển `ByteBuf` sang tác vụ bất đồng bộ phải cân nhắc `retain()`/copy; mọi đường kết thúc đều `release()` đúng ownership. Netty tự giải phóng buffer ở một số handler, không nên release lặp.
- **Không hủy nhầm tác vụ:** chỉ hủy một request nếu giao thức và nghiệp vụ cho phép. Khi server đã chấp nhận cam kết xử lý bền vững, client timeout không đồng nghĩa giao dịch chưa hoàn thành.
- **Không ghi phản hồi muộn:** khi request đã timeout hoặc channel bị đóng, callback hoàn tất muộn phải bị bỏ qua; không trả success của yêu cầu cũ vào kênh vừa được tái sử dụng.
- **Không làm nghẽn EventLoop:** cả callback timeout, handler exception và logic reconnect đều phải không chặn; tránh đợi `Future.sync()` hoặc thực hiện I/O đồng bộ trên EventLoop.
- **Không spam log/exception:** timeout dự kiến dưới tải cao nên có metric có nhãn loại timeout, trạng thái kênh, giai đoạn và số lượng, thay vì log stack trace mỗi lần.

Gắn deadline với admission control: nếu request chỉ còn 50 ms trong khi queue chờ trung bình 300 ms, nên từ chối hoặc cho phép fail-fast ngay. Tiếp tục xếp hàng sẽ làm tăng tải và dẫn tới hàng loạt timeout muộn.

## 9. Đo lường và kiểm thử

Để đánh giá chính sách timeout, dùng ít nhất các metric sau:

| Nhóm metric | Ý nghĩa |
| --- | --- |
| `connect_timeout_total`, `tls_handshake_timeout_total` | Lỗi ở giai đoạn kết nối/bắt tay |
| `read_timeout_total`, `write_timeout_total` | Phân loại im lặng inbound và pending write |
| `request_deadline_exceeded_total`, `request_cancelled_total` | Yêu cầu hết thời gian tổng hoặc bị hủy |
| `request_elapsed_ms` (p50/p95/p99), `remaining_budget_ms` | Thời lượng thực và ngân sách còn lại tại các giai đoạn |
| `queue_wait_ms`, `downstream_wait_ms`, `write_pending_ms` | Vị trí tiêu tốn phần lớn deadline |
| `inflight`, `writable_channels`, `write_buffer_bytes` | Tải nội bộ và áp lực outbound |
| `late_result_discarded_total`, `retry_attempts_total` | Callback muộn và hoạt động phục hồi |

Gắn nhãn `operation`/`stage`/`timeout_reason` ở mức cardinality kiểm soát được, tránh gắn request-id làm label metrics.

### 9.1. Ma trận kiểm thử

| Kịch bản | Kết quả cần xác nhận |
| --- | --- |
| Channel không gửi inbound event trong hơn read timeout | Một `ReadTimeoutException` được quan sát; channel đóng theo policy |
| Client gửi các byte nhưng chưa hoàn thành frame | Read timeout **sau bộ giải mã frame** vẫn có thể kích hoạt; kích thước frame được giới hạn |
| Client gửi request đều đặn | Không kích hoạt read timeout miễn inbound event phù hợp liên tục đến đúng handler |
| Có write bị treo quá hạn | `WriteTimeoutException` xuất hiện; promise không được hiểu là remote ACK |
| 30 giây không hề gọi `write` | `WriteTimeoutHandler` không thay writer-idle; kiểm thử riêng `IdleStateHandler` |
| Nghiệp vụ chạy lâu nhưng channel vẫn đọc từ stream khác | Deadline từng request hết hạn đúng, không đợi read-idle cả channel |
| Worker hoàn thành sau deadline | Callback muộn không gửi response; permit và buffer được giải phóng |
| Timeout đồng thời với thành công hoặc channel close | Một kết quả cuối cùng, một lần release; không có double write/double free |
| Client reconnect sau read/write timeout | Có backoff + jitter; overall deadline của yêu cầu cũ không bị reset |
| Downstream chậm, event loop vẫn rảnh | `inFlight`/request deadline phát hiện quá hạn; read/write timeout không bị dùng thay thế |

Dùng `EmbeddedChannel` để kiểm tra pipeline, sự kiện inbound/outbound, exception và lifecycle; dùng scheduler/đồng hồ giả hoặc chức năng chạy scheduled tasks được hỗ trợ bởi phiên bản Netty đang dùng để kiểm tra các đường thời gian một cách có kiểm soát. Với write timeout gắn với trạng thái socket, cần thêm **integration test trên kết nối thật**, tạo client đọc chậm và dữ liệu đủ lớn để hình thành pending write thực sự. Đừng khẳng định đã kiểm thử write timeout chỉ vì đã gọi `writeAndFlush` một lần.

Khi load test, quan sát p99 và số request hoàn tất trong deadline, số kết nối bị đóng ngoài ý muốn, direct memory và write backlog. Tăng traffic, tạo downstream lag và tạm ngừng đọc từ client để xác nhận cả deadline và backpressure đều bảo vệ dịch vụ.

## 10. Sai lầm phổ biến và cách điều chỉnh

1. **Gọi `ReadTimeoutHandler(5)` là “request timeout 5 giây”.** Đây là timeout đọc ở mức channel, dễ bỏ sót request treo hoặc ngắt nhầm kết nối không nhận inbound.
2. **Dùng `WriteTimeoutHandler` để phát heartbeat khi không gửi gì.** Nó theo dõi write pending; muốn theo dõi writer idle hãy dùng `IdleStateHandler`.
3. **Đặt read timeout trước decoder rồi quên client gửi nhỏ giọt.** Byte đến đều nhưng request không hoàn chỉnh vẫn có thể duy trì kênh.
4. **Cấp lại 2 giây mỗi khi retry/downstream.** Tổng thời gian vượt deadline; truyền ngân sách còn lại qua mọi nỗ lực.
5. **Giữ nguyên worker và buffer sau khi timeout.** Channel đóng không tự hủy mọi tác vụ ứng dụng; cần lifecycle cleanup tường minh.
6. **Đồng nhất `ChannelFuture` write success với peer đã xử lý.** TCP/TLS/ứng dụng có các mức xác nhận khác nhau.
7. **Dùng `Thread.sleep` trong `EventLoop` để đợi reconnect.** Gây chậm mọi channel trên cùng EventLoop, khiến timer bị kích hoạt muộn.
8. **Áp một read timeout ngắn lên WebSocket/HTTP2 streaming.** Các giao thức sống lâu và multiplex cần heartbeat hoặc deadline của từng request/stream.

## 11. Bài tập thực hành

Một server Netty có kết nối TLS, cho phép nhiều yêu cầu trên cùng connection và gọi một downstream mất từ 100 ms đến 5 giây. SLO yêu cầu tương tác là 1,2 giây; client có thể giữ kết nối nhàn rỗi 60 giây và một số client đọc phản hồi rất chậm.

Hãy thiết kế pipeline, timeout kết nối/TLS, idle policy và request deadline. Giải thích điều gì xảy ra nếu:

1. Một kết nối vừa gửi heartbeat nhưng request số 17 đã chạy quá 1,2 giây.
2. Worker hoàn thành ở 1,25 giây và cố write vào channel cũ đã đóng.
3. Một write promise chờ 4 giây trong khi các request khác vẫn được nhận.
4. Client retry request quan trọng sau khi nhận timeout nhưng không biết server đã thực thi lệnh hay chưa.

Một thiết kế phù hợp dùng **deadline 1,2 giây theo từng request**, kết hợp budget còn lại cho queue/downstream, **idle policy 60 giây theo loại kết nối** và heartbeat khi cần; TLS handshake có timeout riêng; write timeout bảo vệ write pending nhưng không thay backpressure. Khi deadline đến hạn, request hoàn tất đúng một lần, kết quả muộn bị loại, tài nguyên được giải phóng và retry chỉ được thực hiện khi thao tác có idempotency/deduplication phù hợp.
