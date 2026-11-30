# shutdownGracefully, quiet period và timeout

Khi một ứng dụng Netty dừng, việc ngừng nhận kết nối mới chỉ là bước đầu. Các request đang xử lý cần có thời gian hoàn tất, những Channel đang mở cần được đóng, và các EventLoop phải kết thúc mà không để sót thread nền. Nếu đóng EventLoop quá sớm, ứng dụng có thể bỏ dở công việc hoặc không gửi được phản hồi cuối cùng. Nếu chờ vô hạn, tiến trình có thể không thoát khi triển khai phiên bản mới hoặc khi hệ thống cần khôi phục sau sự cố.

Netty cung cấp `EventLoopGroup.shutdownGracefully()` để điều phối việc dừng executor. Hai tham số `quietPeriod` và `timeout` quyết định khoảng thời gian chờ khi không còn task mới và giới hạn tối đa cho quá trình dừng. Hiểu đúng hai mốc này giúp thiết kế shutdown phù hợp với thời gian drain của ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích trạng thái và kết quả mà `shutdownGracefully()` quản lý.
- Phân biệt `quietPeriod` với `timeout` và thời gian drain request ở tầng ứng dụng.
- Chọn thứ tự dừng nhận traffic, đóng Channel và dừng các EventLoopGroup.
- Chờ Future hoàn tất từ một thread điều phối mà không chặn EventLoop.
- Nhận biết các nguyên nhân khiến shutdown kéo dài, timeout hoặc để sót tài nguyên.

## Vì sao cần dừng Netty có kiểm soát?

Một server thường có ít nhất hai nhóm EventLoop: nhóm boss nhận kết nối mới và nhóm worker xử lý I/O cho các Channel đã được đăng ký. Client Netty cũng có thể sở hữu một EventLoopGroup riêng. Ngoài các nhóm này, ứng dụng có thể có timer, tác vụ định kỳ, hàng đợi công việc và các kết nối đang phục vụ request.

Khi chỉ gọi `System.exit()` hoặc kết thúc luồng chính, các thành phần trên có thể chưa được giải phóng theo đúng thứ tự. Một số tình huống thường gặp:

- Server đã ngừng nhận kết nối nhưng request đang chạy bị cắt giữa chừng.
- EventLoop bị dừng khi ứng dụng vẫn còn cần ghi response hoặc đóng giao thức ở tầng ứng dụng.
- Task được gửi liên tục vào EventLoop làm quá trình chờ yên lặng kéo dài.
- Tiến trình giữ các thread I/O sau khi đã đóng listener, khiến quá trình deploy bị treo.
- Ứng dụng gọi shutdown nhưng không chờ Future, nên log báo dừng trong khi EventLoop vẫn đang kết thúc.

Shutdown cần phối hợp hai phạm vi. Tầng ứng dụng quyết định khi nào ngừng nhận công việc và khi nào request được xem là đã drain. Tầng Netty kết thúc các executor sau khi các Channel và task liên quan đã được xử lý theo chính sách của ứng dụng.

## `shutdownGracefully()` thực hiện điều gì?

`EventLoopGroup` kế thừa API executor của Netty. Khi gọi:

```java
Future<?> termination = eventLoopGroup.shutdownGracefully();
```

Netty yêu cầu các EventLoop trong group đi vào quá trình shutdown có kiểm soát và trả về một `io.netty.util.concurrent.Future<?>`. Future này hoàn tất khi group đã kết thúc và các Channel thuộc group đã được đóng. Lời gọi trả về ngay; nó không có nghĩa toàn bộ EventLoop và Channel đã dừng tại thời điểm phương thức trả về.

Bạn có thể cấu hình hai mốc thời gian:

```java
Future<?> termination = eventLoopGroup.shutdownGracefully(
    2,                  // quietPeriod
    15,                 // timeout
    TimeUnit.SECONDS
);
```

Ở Netty 4.x, overload không tham số sử dụng mặc định `quietPeriod` 2 giây và `timeout` 15 giây. Khi vận hành production, nên truyền giá trị tường minh để người đọc thấy chính sách dừng của dịch vụ và để cấu hình phù hợp với thời gian drain thực tế.

Sau khi shutdown được yêu cầu, group ở trạng thái đang dừng. Trong giai đoạn này, Netty cho phép các task tiếp tục được gửi trong quiet period; mỗi task mới có thể làm mốc yên lặng bắt đầu lại. Khi đã không có task mới trong suốt quiet period, executor có thể kết thúc. `timeout` giới hạn tổng thời gian chờ kể từ lúc bắt đầu shutdown; khi đạt giới hạn này, Netty tiến hành kết thúc dù quiet period chưa đủ.

Các trạng thái thường dùng để quan sát vòng đời gồm:

| Trạng thái / API | Ý nghĩa vận hành |
| --- | --- |
| `isShuttingDown()` | Quá trình shutdown đã được yêu cầu và đang diễn ra. |
| `isShutdown()` | Executor đã chuyển sang trạng thái shutdown theo hợp đồng executor. |
| `isTerminated()` | Executor đã kết thúc hoàn toàn. |
| `terminationFuture()` | Future theo dõi việc kết thúc của executor hoặc group. |

Tên trạng thái giúp phân biệt “đã yêu cầu dừng” với “đã kết thúc”. Khi cần xác nhận ứng dụng đã giải phóng EventLoop, hãy chờ Future hoặc kiểm tra trạng thái kết thúc; chỉ kiểm tra `isShuttingDown()` là chưa đủ.

## Phân biệt quiet period, timeout và drain request

Ba khái niệm này thường bị nhầm lẫn, nhưng chúng giải quyết các vấn đề khác nhau.

### Quiet period

`quietPeriod` là khoảng thời gian liên tục không có task mới được gửi vào executor trước khi Netty kết thúc nó. Trong khoảng chờ này, EventLoop vẫn có thể thực thi task đã được xếp hàng và task mới vẫn có thể được chấp nhận. Khi có task mới, mốc yên lặng được tính lại.

Ví dụ, quiet period là 2 giây:

1. Ứng dụng gọi `shutdownGracefully()` tại giây 0.
2. Có task được gửi vào EventLoop tại giây 1, nên thời gian yên lặng được tính lại từ task đó.
3. Nếu sau đó không có task mới, EventLoop có thể kết thúc sau khi đủ 2 giây yên lặng.

Quiet period hữu ích khi hệ thống còn một số task cuối cùng cần được xử lý sau khi shutdown bắt đầu. Tuy nhiên, nó không phải cơ chế drain request ở tầng nghiệp vụ. Một request có thể đang chờ dịch vụ bên ngoài, đang giữ trạng thái trong ứng dụng hoặc cần hoàn thành một giao thức nhiều bước. Ứng dụng phải theo dõi những công việc đó bằng cơ chế riêng.

### Timeout

`timeout` là giới hạn tối đa cho quá trình shutdown của executor, tính từ khi bắt đầu yêu cầu dừng. Nó bảo đảm EventLoop không chờ vô hạn chỉ vì task mới tiếp tục xuất hiện. Khi đạt timeout, Netty kết thúc executor dù quiet period chưa hoàn thành.

Vì timeout là giới hạn cưỡng bức, task chưa được xử lý có thể không còn cơ hội chạy. Do đó, timeout không nên được xem là khoảng thời gian mặc định để xử lý hết mọi request. Hãy hoàn thành bước drain ở tầng ứng dụng trước khi yêu cầu EventLoop shutdown, và đặt timeout đủ rộng cho phần công việc cuối cùng của executor.

Nên cấu hình `timeout` lớn hơn hoặc bằng `quietPeriod`. Nếu quiet period lớn hơn thời gian tối đa mà hệ thống cho phép dừng, hai mục tiêu đang mâu thuẫn; hãy điều chỉnh chính sách trước khi đưa vào production.

### Drain request ở tầng ứng dụng

Drain là quá trình ngừng nhận công việc mới và chờ công việc đang thực hiện hoàn tất hoặc chạm đến deadline do ứng dụng đặt ra. Đây là trách nhiệm của server, framework HTTP/RPC hoặc lớp điều phối request.

Một quy trình drain thường gồm:

1. Đánh dấu instance không còn sẵn sàng nhận traffic mới, chẳng hạn cập nhật readiness trong hệ thống điều phối.
2. Ngừng nhận kết nối mới bằng cách đóng listening Channel hoặc ngừng accept theo chính sách của server.
3. Chờ số request đang xử lý giảm về 0 trong một khoảng thời gian hữu hạn.
4. Với giao thức có cơ chế đóng mềm, gửi tín hiệu phù hợp, chẳng hạn thông báo ngừng phục vụ hoặc hoàn tất close handshake.
5. Đóng các Channel còn lại khi hết thời gian drain.
6. Sau đó mới yêu cầu các EventLoopGroup shutdown.

Quiet period không thay thế các bước trên. Nó chỉ quan sát hoạt động task của executor, không biết một request có hoàn tất về mặt nghiệp vụ hay chưa.

## Chọn giá trị thời gian

Giá trị phù hợp phụ thuộc vào SLA, giao thức và thời gian triển khai cho phép. Hãy xác định deadline từ ngoài vào trong:

| Mốc | Câu hỏi cần trả lời |
| --- | --- |
| Deadline dừng instance | Hệ thống điều phối cho instance bao lâu trước khi buộc kết thúc tiến trình? |
| Drain deadline | Request đang chạy được phép hoàn tất trong bao lâu sau khi ngừng nhận traffic? |
| Channel close | Giao thức cần bao lâu để hoàn thành close handshake hoặc gửi dữ liệu cuối? |
| EventLoop timeout | Sau khi Channel đã được xử lý, executor cần tối đa bao lâu để chạy nốt task và kết thúc? |
| Quiet period | Cần bao lâu không có task mới để xác nhận EventLoop đã yên lặng? |

Các khoảng thời gian bên trong phải nằm trong deadline dừng instance, đồng thời chừa một phần dự phòng cho log, giải phóng tài nguyên và sai số lập lịch. Không cộng các timeout một cách máy móc nếu nhiều bước chạy song song; hãy tính theo luồng thực thi thực tế.

Ví dụ, một dịch vụ có deadline dừng 30 giây có thể dành tối đa 15 giây để drain request, vài giây để đóng Channel và tối đa 10 giây cho EventLoop kết thúc, đồng thời giữ lại một khoảng dự phòng. Đây chỉ là ví dụ phân bổ; hãy đo thời gian thực tế của dịch vụ trước khi chọn cấu hình.

Một số nguyên tắc thực tế:

- Dùng quiet period ngắn, có giới hạn, nếu ứng dụng đã ngừng các nguồn tạo task mới trước khi shutdown.
- Dùng timeout đủ để xử lý các task cuối cùng, nhưng không vượt deadline của nền tảng triển khai.
- Với chương trình CLI hoặc tác vụ ngắn không có request đang phục vụ, có thể chọn quiet period bằng 0 để dừng nhanh.
- Với server có heartbeat, timer hoặc tác vụ định kỳ, hãy hủy các nguồn tạo task đó trước; nếu không, chúng có thể liên tục làm mới quiet period.
- Đo shutdown duration và số lần timeout trong môi trường thật để điều chỉnh cấu hình dựa trên dữ liệu.

## Thứ tự đóng tài nguyên

Với một server Netty, trình tự tổng quát nên như sau:

```mermaid
flowchart TD
    A[Nhận tín hiệu dừng] --> B[Đánh dấu instance không sẵn sàng]
    B --> C[Ngừng nhận kết nối mới]
    C --> D[Drain request đang chạy]
    D --> E[Đóng các Channel còn lại]
    E --> F[Yêu cầu boss và worker shutdownGracefully]
    F --> G[Chờ termination Future]
    G --> H[Giải phóng tài nguyên ứng dụng và kết thúc]
```

Đóng listener trước giúp server ngừng nhận kết nối mới. Các kết nối đã được accept có thể tiếp tục được drain theo chính sách ứng dụng. Sau thời gian drain, đóng những Channel còn lại để giải phóng socket và tài nguyên liên quan. Cuối cùng, dừng các EventLoopGroup sở hữu chúng.

Khi EventLoopGroup kết thúc, Netty đóng các Channel thuộc group và Future của group chỉ hoàn tất sau khi quá trình đó hoàn thành. Tuy vậy, việc đóng tự động ở giai đoạn cuối không thay thế quy trình drain hoặc close handshake của ứng dụng. Hãy chủ động đóng listening Channel để ngừng accept, chờ request đang chạy, rồi đóng các kết nối còn lại theo chính sách giao thức trước khi dừng EventLoopGroup. Nếu ứng dụng dùng `ChannelGroup`, cần đăng ký các Channel được quản lý vào group và gọi `close()` khi muốn kiểm soát thời điểm đóng cũng như chờ kết quả từng Channel.

## Ví dụ triển khai

Ví dụ sau minh họa một lớp quản lý vòng đời server. `activeChannels` chứa các kết nối đang phục vụ; listening Channel được giữ riêng. Phương thức `drainInFlightRequests` đại diện cho bộ đếm request đang chạy của ứng dụng và phải có deadline hữu hạn.

```java
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.group.ChannelGroup;
import io.netty.util.concurrent.Future;

import java.util.concurrent.TimeUnit;

public final class NettyServerLifecycle {
    private final Channel listeningChannel;
    private final ChannelGroup activeChannels;
    private final EventLoopGroup bossGroup;
    private final EventLoopGroup workerGroup;

    public NettyServerLifecycle(
            Channel listeningChannel,
            ChannelGroup activeChannels,
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup) {
        this.listeningChannel = listeningChannel;
        this.activeChannels = activeChannels;
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
    }

    // Gọi từ thread điều phối vòng đời, không gọi từ EventLoop.
    public void shutdown() throws InterruptedException {
        markInstanceNotReady();

        // Ngừng accept kết nối mới.
        listeningChannel.close().sync();

        // Chờ request đang chạy theo deadline của ứng dụng.
        drainInFlightRequests(15, TimeUnit.SECONDS);

        // Đóng các kết nối còn lại trước khi dừng executor.
        activeChannels.close().sync();

        // Khởi động shutdown cho cả hai group trước khi chờ.
        Future<?> bossTermination = bossGroup.shutdownGracefully(
            0, 5, TimeUnit.SECONDS);
        Future<?> workerTermination = workerGroup.shutdownGracefully(
            2, 15, TimeUnit.SECONDS);

        // Chờ hoàn tất từ thread điều phối.
        boolean bossDone = bossTermination.await(20, TimeUnit.SECONDS);
        boolean workerDone = workerTermination.await(20, TimeUnit.SECONDS);

        if (!bossDone || !workerDone) {
            throw new IllegalStateException(
                "Timed out while waiting for Netty EventLoopGroup termination");
        }

        // sync() truyền lỗi hoàn tất nếu Future thất bại.
        bossTermination.sync();
        workerTermination.sync();
    }

    private void markInstanceNotReady() {
        // Cập nhật readiness hoặc ngừng nhận traffic ở tầng ứng dụng.
    }

    private void drainInFlightRequests(long timeout, TimeUnit unit) {
        // Chờ bộ đếm request đang chạy về 0 đến khi hết timeout.
    }
}
```

Các phương thức `markInstanceNotReady()` và `drainInFlightRequests()` là điểm tích hợp với ứng dụng, không phải API có sẵn của Netty. Trong triển khai thật, cần xác định rõ kết quả khi drain hết hạn: ghi nhận số request còn lại, trả lỗi phù hợp, đóng Channel và tiếp tục shutdown theo deadline.

Ví dụ khởi động shutdown cho cả boss và worker trước khi chờ giúp hai quá trình diễn ra đồng thời. `await()` trả về `false` nếu hết thời gian chờ mà Future chưa hoàn tất; trường hợp đó cần được ghi nhận là shutdown chưa xác nhận thành công. Sau khi Future hoàn tất, `sync()` giúp truyền lỗi nếu Future kết thúc thất bại.

Đoạn code minh họa luồng chính. Ở production, cần bảo đảm các Future đều được theo dõi ngay cả khi một bước chờ bị interrupt hoặc phát sinh lỗi. Nếu bắt `InterruptedException`, hãy hoàn tất phần cleanup bắt buộc theo chính sách của dịch vụ, khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()` trước khi trả quyền điều khiển cho tầng gọi. Không nuốt interrupt và cũng không báo shutdown thành công khi chưa xác nhận các group đã kết thúc.

## Chờ Future đúng cách

Các thao tác Netty thường bất đồng bộ. `Channel.close()` trả về `ChannelFuture`; `shutdownGracefully()` trả về Future theo dõi việc kết thúc executor. Gọi phương thức chỉ khởi tạo thao tác. Muốn biết thao tác đã xong, cần lắng nghe Future hoặc chờ nó.

Có ba cách thường dùng:

| Cách | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| `future.addListener(...)` | Ứng dụng muốn tiếp tục bất đồng bộ và ghép các bước bằng callback. | Callback cần ngắn gọn; tránh chạy công việc blocking trên EventLoop. |
| `future.await(timeout, unit)` | Thread điều phối cần chờ có giới hạn và tự xử lý trường hợp hết hạn. | Kết quả boolean cho biết Future đã hoàn tất trong thời gian chờ hay chưa. |
| `future.sync()` | Thread điều phối cần chờ và muốn lỗi của Future được truyền ra. | Có thể ném `InterruptedException`; không gọi từ EventLoop đang xử lý I/O. |

Không gọi `sync()`, `await()` hoặc thao tác blocking tương tự bên trong `ChannelHandler`, callback chạy trên EventLoop hay task của EventLoop. EventLoop cần tiếp tục xử lý I/O và task khác; chặn chính thread đó có thể làm kết nối đứng, gây deadlock hoặc làm shutdown không thể tiến triển. Hãy chuyển việc điều phối shutdown sang thread quản lý vòng đời của ứng dụng.

Nếu ứng dụng chọn `syncUninterruptibly()` hoặc `awaitUninterruptibly()`, cần hiểu rằng thread điều phối sẽ tiếp tục chờ dù nhận interrupt. Chỉ dùng khi chính sách dừng yêu cầu hoàn tất cleanup trước khi trả quyền điều khiển; tránh biến một bước chờ không giới hạn thành nguyên nhân làm tiến trình treo.

## Những nguyên nhân thường làm shutdown chậm

**Task tiếp tục được gửi vào EventLoop.** Timer, heartbeat, retry hoặc callback từ thành phần khác vẫn hoạt động. Hãy dừng producer và hủy scheduled task trước khi gọi shutdown.

**Ứng dụng chưa drain xong.** Quiet period không biết request nào đang chờ database, HTTP client hoặc hệ thống khác. Hãy có bộ đếm request, deadline và chính sách xử lý request còn tồn tại khi hết hạn.

**Channel chưa được đóng.** Listener và kết nối đang hoạt động có thể giữ socket hoặc tạo thêm sự kiện I/O. Hãy quản lý danh sách Channel và đóng chúng trước khi dừng group.

**Blocking call chạy trên EventLoop.** Một handler chờ Future hoặc chờ dịch vụ ngoài có thể chiếm thread I/O. Chuyển công việc blocking sang executor phù hợp và giữ EventLoop dành cho tác vụ mạng ngắn.

**Không chờ termination Future.** Ứng dụng ghi log “stopped” ngay sau `shutdownGracefully()` rồi kết thúc luồng chính. Hãy chỉ ghi nhận dừng hoàn tất sau khi Future kết thúc hoặc ghi rõ trạng thái timeout.

**Timeout quá ngắn hoặc quá dài.** Timeout quá ngắn có thể bỏ lại task cuối; timeout quá dài làm triển khai chậm và che giấu nguồn tạo task liên tục. Đo thời gian thực tế và đối chiếu với deadline của nền tảng.

## Quan sát và kiểm thử

Một quy trình shutdown tốt cần có bằng chứng vận hành. Nên ghi nhận:

- Thời điểm nhận tín hiệu dừng và thời điểm bắt đầu từng giai đoạn.
- Số request đang chạy khi bắt đầu drain, số request hoàn tất và số request còn lại khi hết hạn.
- Số Channel đang mở trước và sau bước đóng kết nối.
- Thời gian từ lúc gọi `shutdownGracefully()` đến khi termination Future hoàn tất.
- Group nào timeout, số lần timeout và nguyên nhân đã biết như task định kỳ còn hoạt động.
- Trạng thái kết thúc của boss và worker group.

Không ghi payload, token hoặc dữ liệu nhạy cảm của request vào log shutdown. Chỉ cần số liệu tổng hợp và mã tương quan đủ để điều tra.

Có thể kiểm thử riêng việc kết thúc EventLoopGroup bằng một group nhỏ:

```java
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.util.concurrent.Future;

import java.util.concurrent.TimeUnit;

EventLoopGroup group = new NioEventLoopGroup(1);
Future<?> termination = group.shutdownGracefully(
    0, 2, TimeUnit.SECONDS);

boolean terminated = termination.await(3, TimeUnit.SECONDS);
if (!terminated || !group.isTerminated()) {
    throw new AssertionError("EventLoopGroup did not terminate in time");
}
```

Trong kiểm thử tích hợp server, hãy bổ sung tình huống có kết nối đang mở, request đang chạy, task định kỳ và tín hiệu dừng đến trong lúc tải. Xác minh server ngừng accept, request được drain theo deadline, Channel được đóng và tất cả group kết thúc. Một bài kiểm thử chỉ gọi `shutdownGracefully()` trên group rỗng chưa đủ để xác nhận toàn bộ vòng đời ứng dụng.

Đoạn kiểm thử trên dùng `NioEventLoopGroup` theo API thường gặp ở Netty 4.1. Với Netty 4.2, các group gắn trực tiếp với transport như `NioEventLoopGroup` đã được deprecated; có thể tạo group bằng `MultiThreadIoEventLoopGroup` cùng `NioIoHandler.newFactory()`. Cơ chế `shutdownGracefully()` và Future theo dõi kết thúc vẫn là phần cần kiểm tra.

## Lỗi thiết kế cần tránh

| Cách làm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Gọi shutdown group trước khi đóng Channel | Kết nối có thể chưa được đóng theo chính sách ứng dụng. | Đóng listener và Channel đang quản lý trước. |
| Xem quiet period là thời gian drain request | Request nghiệp vụ có thể vẫn chưa hoàn tất khi EventLoop dừng. | Theo dõi request bằng cơ chế drain của ứng dụng. |
| Để timer tiếp tục tạo task | Quiet period liên tục bị làm mới cho đến timeout. | Hủy timer và dừng producer trước shutdown. |
| Chặn EventLoop bằng `sync()` | I/O và task trên thread đó không thể tiến triển. | Chờ Future trên thread điều phối. |
| Không kiểm tra Future | Không biết executor đã kết thúc hay chưa. | Chờ Future, xử lý timeout và lỗi rõ ràng. |
| Coi timeout là thành công | Task có thể bị bỏ lại khi hết thời gian tối đa. | Ghi nhận timeout là kết quả cần điều tra hoặc kích hoạt chính sách cưỡng bức của ứng dụng. |

## Tóm tắt

`shutdownGracefully()` yêu cầu EventLoopGroup kết thúc có kiểm soát và trả về Future để theo dõi kết quả. `quietPeriod` quy định khoảng yên lặng không có task mới; `timeout` đặt giới hạn tối đa cho việc chờ đó. Cả hai thuộc vòng đời executor, trong khi drain request thuộc trách nhiệm của tầng ứng dụng.

Một server Netty nên ngừng nhận traffic mới, drain request đang chạy, đóng các Channel còn lại, yêu cầu các EventLoopGroup shutdown, rồi chờ termination Future từ thread điều phối. Khi ghi nhận kết quả, hãy phân biệt rõ đã yêu cầu dừng, đã kết thúc và đã hết timeout để quá trình triển khai, khôi phục và vận hành có thể dự đoán được.
