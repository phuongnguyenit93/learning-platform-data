# Đóng Channel và giải quyết Promise đang chờ

Trong Netty, `Channel` đại diện cho một kết nối hoặc một endpoint mạng. Khi ứng dụng đóng `Channel`, các thao tác I/O đang chờ có thể kết thúc thành công, thất bại hoặc bị hủy do transport không còn hoạt động. Nếu ứng dụng chỉ gọi `close()` mà không quản lý những kết quả này, request có thể bị bỏ dở, Promise nghiệp vụ có thể chờ vô hạn và tài nguyên có thể không được giải phóng.

Bài học này giải thích vòng đời đóng `Channel`, cách Netty hoàn tất các `ChannelFuture` liên quan đến I/O, cách xử lý Promise do ứng dụng tự tạo và cách triển khai shutdown có thời hạn. Đây là một phần của vận hành và vòng đời trong module `RUNTIME_NETWORK_ENGINE_NETTY`, nơi client và server cần dừng kết nối có kiểm soát trong khi vẫn giữ EventLoop không bị chặn.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt `Channel.close()`, `Channel.closeFuture()` và các sự kiện vòng đời trong pipeline.
- Giải thích điều gì xảy ra với write đang chờ khi Channel bị đóng.
- Nhận biết Promise do Netty quản lý và Promise do ứng dụng tự quản lý.
- Hoàn tất Promise an toàn khi thao tác I/O và sự kiện đóng xảy ra đồng thời.
- Thiết kế quy trình dừng nhận việc, chờ ghi dữ liệu trong một khoảng thời gian giới hạn rồi đóng Channel.
- Tránh deadlock và tránh chặn EventLoop trong quá trình shutdown.

## 1. Đóng Channel là một chuyển đổi trạng thái bất đồng bộ

Một Channel thường đi qua các trạng thái đăng ký với EventLoop, hoạt động và ngừng hoạt động. Với kết nối TCP, Channel thường trở thành active sau khi kết nối được thiết lập hoặc sau khi server accept kết nối. Khi transport bị đóng, Channel không còn active; sau đó Channel có thể được deregister khỏi EventLoop.

Các trạng thái này có ý nghĩa khác nhau:

| Trạng thái hoặc API | Ý nghĩa |
|---|---|
| `isOpen()` | Channel chưa bị đóng ở mức transport. |
| `isActive()` | Channel đang ở trạng thái hoạt động theo định nghĩa của transport. Với TCP, điều này thường gắn với kết nối đã được thiết lập. |
| `isRegistered()` | Channel đang được đăng ký với một EventLoop. |
| `close()` | Yêu cầu Netty đóng Channel và trả về một `ChannelFuture` để theo dõi kết quả thao tác đóng. |
| `closeFuture()` | Future vòng đời chỉ hoàn tất khi Channel thực sự đã đóng; thích hợp để quan sát việc đóng từ bất kỳ nơi nào trong ứng dụng. |

Không nên dùng một lần kiểm tra `isOpen()` hoặc `isActive()` như một bảo đảm rằng thao tác tiếp theo chắc chắn thành công. Trạng thái có thể thay đổi ngay sau lần kiểm tra, đặc biệt khi nhiều thread cùng gửi dữ liệu hoặc yêu cầu đóng Channel. Kết quả cuối cùng của thao tác phải được đọc từ Future tương ứng.

Ví dụ, `close()` không có nghĩa là thread gọi phương thức đã chờ đến khi socket đóng xong:

```java
ChannelFuture closeOperation = channel.close();

closeOperation.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Channel đã đóng");
    } else {
        System.err.println("Đóng Channel thất bại: " + future.cause());
    }
});
```

Listener được gọi khi thao tác đóng hoàn tất. Cách này giữ cho thread gọi không phải chờ đồng bộ.

## 2. Phân biệt các Future và sự kiện vòng đời

Netty sử dụng Future và Promise để biểu diễn kết quả của thao tác bất đồng bộ. Future cho phép quan sát kết quả; Promise là dạng Future mà bên sở hữu có thể hoàn tất bằng `setSuccess`, `trySuccess`, `setFailure` hoặc `tryFailure`.

| Thành phần | Vai trò khi Channel đóng |
|---|---|
| `ChannelFuture` | Theo dõi một thao tác gắn với Channel, chẳng hạn `close()`, `writeAndFlush()` hoặc `connect()`. |
| `ChannelPromise` | Promise gắn với Channel, thường được pipeline và transport dùng để báo kết quả thao tác I/O. |
| `Promise<T>` | Promise tổng quát cho kết quả nghiệp vụ hoặc công việc do ứng dụng quản lý. |
| `channel.closeFuture()` | Thông báo một lần rằng Channel đã đóng, kể cả khi việc đóng bắt đầu từ một thành phần khác. |
| `channelInactive()` | Sự kiện pipeline báo Channel không còn active. |
| `channelUnregistered()` | Sự kiện pipeline báo Channel đã được deregister khỏi EventLoop. |

`closeFuture()` và Future được trả về từ `close()` có liên hệ nhưng thể hiện hai mục đích khác nhau. Future từ `close()` theo dõi yêu cầu đóng cụ thể. `closeFuture()` là tín hiệu vòng đời để các thành phần khác đăng ký quan sát việc Channel đã đóng, kể cả khi một peer, transport hoặc thành phần quản lý khác khởi tạo việc đóng.

Các handler có thể dùng `channelInactive()` để dừng hoạt động gắn với kết nối, xóa trạng thái phiên hoặc thông báo cho tầng ứng dụng. `channelUnregistered()` phản ánh việc Channel rời EventLoop. Không nên xem hai sự kiện này là hai cách gọi thay thế cho `closeFuture()`: sự kiện pipeline phù hợp với logic nằm trong pipeline, còn Future phù hợp với thành phần quản lý vòng đời ở ngoài pipeline.

## 3. Điều gì xảy ra với thao tác đang chờ?

### 3.1. Write đang chờ

Khi gọi `write()` hoặc `writeAndFlush()`, Netty trả về một `ChannelFuture`. Kết quả của Future cho biết thao tác ghi ở phía Netty đã hoàn tất hay thất bại. Dữ liệu có thể đang nằm trong outbound buffer, đang chờ transport ghi, hoặc đã được chuyển cho hệ điều hành.

Nếu Channel đóng trước khi một write hoàn tất, Netty sẽ thất bại các thao tác ghi còn đang chờ mà transport không thể tiếp tục xử lý. Nguyên nhân thường gặp là `ClosedChannelException`; tùy transport và thời điểm xảy ra lỗi, nguyên nhân cụ thể có thể khác. Vì vậy, mọi write quan trọng cần có listener xử lý cả nhánh thành công và thất bại.

```java
ChannelFuture writeFuture = channel.writeAndFlush(message);

writeFuture.addListener(future -> {
    if (future.isSuccess()) {
        System.out.println("Dữ liệu đã được ghi qua transport");
    } else {
        Throwable cause = future.cause();
        System.err.println("Không thể hoàn tất write: " + cause);
    }
});
```

Một write đã hoàn tất thành công sẽ không bị đổi ngược thành thất bại chỉ vì Channel đóng sau đó. Tuy nhiên, write thành công không chứng minh rằng ứng dụng ở đầu bên kia đã nhận, giải mã hoặc xử lý thông điệp. Với giao thức cần bảo đảm xử lý ở tầng ứng dụng, hãy dùng phản hồi hoặc acknowledgement của giao thức.

### 3.2. Những thao tác I/O khác

Các thao tác bất đồng bộ khác như connect và bind có Future riêng. Với `writeAndFlush()`, Future trả về theo dõi thao tác ghi dữ liệu qua pipeline và transport; phương thức `flush()` riêng lẻ chỉ yêu cầu đẩy dữ liệu đã ghi xuống tầng tiếp theo và không trả về Future. Khi Channel hoặc transport không còn khả năng thực hiện một thao tác I/O, Future tương ứng sẽ báo thất bại. Thành phần gọi phải xử lý kết quả thay vì giả định rằng yêu cầu đã thành công chỉ vì phương thức trả về bình thường.

### 3.3. Promise do ứng dụng tự tạo

Netty có thể hoàn tất những Promise thuộc các thao tác mà Netty quản lý. Netty không tự biết ý nghĩa của một Promise nghiệp vụ do ứng dụng tạo ra, vì vậy việc đóng Channel không tự động hoàn tất mọi Promise như vậy.

Ví dụ, một request đang chờ phản hồi có thể giữ `Promise<Response>`. Nếu Channel đóng trước khi phản hồi đến, Promise này sẽ vẫn pending trừ khi ứng dụng chủ động hoàn tất nó. Đây là nguyên nhân phổ biến khiến request chờ vô hạn hoặc giữ tham chiếu đến session đã đóng.

Có thể liên kết Promise nghiệp vụ với `closeFuture()`:

```java
import io.netty.channel.Channel;
import io.netty.util.concurrent.Promise;

import java.nio.channels.ClosedChannelException;

static Promise<String> newPendingOperation(Channel channel) {
    Promise<String> result = channel.eventLoop().newPromise();

    channel.closeFuture().addListener(ignored ->
        result.tryFailure(new ClosedChannelException())
    );

    return result;
}
```

Khi thao tác nghiệp vụ nhận được kết quả, nó gọi `result.trySuccess(value)` hoặc `result.tryFailure(cause)`. Nếu Channel đóng trước, listener sẽ thử thất bại Promise. Hai nhánh có thể chạy gần như đồng thời, vì vậy cần dùng `trySuccess` và `tryFailure` để chỉ một nhánh thắng cuộc đua hoàn tất. Nếu dùng `setSuccess` hoặc `setFailure` trong tình huống có thể hoàn tất nhiều lần, thao tác thứ hai có thể ném lỗi do Promise đã hoàn tất.

Listener đóng Channel chỉ là một đường hoàn tất. Ứng dụng vẫn cần định nghĩa rõ ai sở hữu Promise, nhánh timeout nào xử lý, nhánh phản hồi nào xử lý và tài nguyên liên quan được giải phóng ở đâu. Nếu Promise biểu diễn một thao tác có thể bị hủy, hãy xác định rõ việc đóng Channel có nghĩa là hủy thao tác hay chỉ làm thao tác không thể tiếp tục gửi/nhận dữ liệu.

## 4. Quản lý cuộc đua giữa write và close

Một lỗi phổ biến xảy ra khi thread gửi dữ liệu kiểm tra `channel.isActive()`, sau đó một thread khác đóng Channel trước khi write được thực hiện. Kiểm tra trạng thái trước đó không loại bỏ được cuộc đua này.

```java
// Kiểm tra trạng thái không tạo ra bảo đảm cho lệnh write kế tiếp.
if (channel.isActive()) {
    channel.writeAndFlush(message);
}
```

Thiết kế đáng tin cậy hơn là tuần tự hóa quyết định gửi dữ liệu và bắt đầu shutdown trên EventLoop của Channel. Ví dụ, handler có thể chuyển trạng thái từ `OPEN` sang `CLOSING` trên EventLoop; mọi lệnh gửi cũng được đưa lên cùng EventLoop và chỉ được chấp nhận khi trạng thái vẫn là `OPEN`. Nhờ vậy, thứ tự giữa việc chấp nhận write và bắt đầu đóng được xác định rõ.

Một mô hình trạng thái đơn giản:

```text
OPEN
  | bắt đầu shutdown, ngừng nhận write mới
  v
CLOSING
  | đã drain write hoặc hết thời hạn
  v
CLOSED
```

Trong trạng thái `CLOSING`, tầng gửi dữ liệu cần từ chối request mới hoặc trả lỗi rõ ràng cho caller. Nếu message đã được cấp phát và chưa chuyển quyền sở hữu cho pipeline, nhánh từ chối phải giải phóng message theo quy tắc reference counting. Khi đã gọi `write()` và chuyển message cho pipeline, phải tuân thủ quy tắc sở hữu của Netty và không tự giải phóng thêm một lần nếu pipeline đã tiếp nhận quyền sở hữu.

`closeFuture()` có thể hoàn tất trước hoặc sau khi một thành phần nghiệp vụ nhận được callback riêng của nó. Vì vậy, listener phải có tính idempotent: việc dọn session, hủy timer hoặc hoàn tất Promise không được gây lỗi nếu cùng một đường dọn dẹp được gọi từ nhiều sự kiện.

## 5. Đóng ngay và đóng có kiểm soát

Đóng ngay phù hợp khi kết nối đã lỗi, vi phạm giao thức hoặc cần ngắt khẩn cấp. Khi đó ứng dụng gọi `close()` và xử lý các Future thất bại.

Shutdown có kiểm soát phù hợp khi server cần dừng nhận request mới nhưng muốn hoàn tất những write đã được chấp nhận. Quy trình thường gồm các bước:

1. Chuyển trạng thái ứng dụng sang `CLOSING` và ngừng nhận request hoặc write mới.
2. Nếu giao thức có thông điệp kết thúc phiên, gửi thông điệp đó và theo dõi Future của write.
3. Chờ các write đang chờ hoàn tất trong một thời hạn hữu hạn.
4. Khi tất cả write hoàn tất, đóng Channel. Nếu hết thời hạn, đóng Channel để giải phóng transport và chấp nhận các thao tác còn lại thất bại.
5. Dùng `closeFuture()` hoặc Future của thao tác đóng để xác nhận vòng đời Channel đã kết thúc, sau đó mới dọn trạng thái phiên và tiếp tục shutdown tài nguyên dùng chung.

Thời hạn là cần thiết vì peer có thể ngừng đọc, mạng có thể gặp sự cố hoặc một thao tác có thể không hoàn tất trong khoảng thời gian ứng dụng chấp nhận. Chờ vô hạn khiến shutdown của một Channel có thể giữ lại thread, buffer và tài nguyên của cả dịch vụ.

## 6. Ví dụ: chờ write với deadline rồi đóng Channel

Ví dụ sau nhận một snapshot ổn định của các `ChannelFuture` write đã được chấp nhận. Trước khi gọi phương thức này, ứng dụng phải ngừng đưa write mới vào Channel. Công việc điều phối được chạy trên EventLoop để thứ tự giữa việc chờ và đóng được nhất quán.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoop;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.PromiseCombiner;

import java.util.ArrayList;
import java.util.Collection;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

static void closeAfterPendingWrites(
        Channel channel,
        Collection<ChannelFuture> pendingWrites,
        long timeout,
        TimeUnit unit) {

    EventLoop loop = channel.eventLoop();

    Runnable beginClose = () -> {
        if (!channel.isOpen()) {
            channel.close();
            return;
        }

        Promise<Void> allWrites = loop.newPromise();
        PromiseCombiner combiner = new PromiseCombiner(loop);

        // pendingWrites phải là collection ổn định trong lúc tạo snapshot.
        for (ChannelFuture write : new ArrayList<>(pendingWrites)) {
            combiner.add(write);
        }
        combiner.finish(allWrites);

        ScheduledFuture<?> deadline = loop.schedule(
            () -> channel.close(), timeout, unit);

        allWrites.addListener(done -> {
            deadline.cancel(false);

            if (!done.isSuccess()) {
                System.err.println(
                    "Có write thất bại trong lúc shutdown: " + done.cause());
            }

            // Đóng cả khi drain thành công lẫn khi có write thất bại.
            channel.close();
        });
    };

    if (loop.inEventLoop()) {
        beginClose.run();
    } else {
        loop.execute(beginClose);
    }
}
```

`PromiseCombiner` gom kết quả của các Future write vào một Promise tổng hợp. Khi tất cả Future đã hoàn tất, listener hủy deadline và đóng Channel. Nếu deadline chạy trước, Channel bị đóng ngay; các write còn pending sau đó sẽ được Netty báo kết quả thất bại nếu transport không thể tiếp tục. Listener tổng hợp vẫn có thể chạy sau đó và gọi `close()` thêm lần nữa; logic đóng cần chịu được việc gọi lặp.

Ví dụ này giả định `pendingWrites` chứa đúng các write đã được chấp nhận trước khi chuyển sang `CLOSING`, và collection không bị sửa đồng thời trong lúc tạo snapshot. Trong ứng dụng thực tế, nên duy trì danh sách write trên EventLoop hoặc tạo snapshot ngay tại nơi điều phối shutdown. Nếu producer vẫn gửi write mới sau khi snapshot được tạo, những write đó không nằm trong nhóm được drain.

Với giao thức có thông điệp kết thúc, chỉ đưa Future của thông điệp kết thúc vào quy trình drain sau khi các thông điệp trước đó đã được xếp hàng theo đúng thứ tự giao thức. Đối với giao thức cần xác nhận xử lý từ peer, hãy chờ acknowledgement nghiệp vụ với deadline riêng; Future của write chỉ phản ánh kết quả ghi ở phía local.

## 7. Theo dõi Channel đã đóng

Một thành phần quản lý session có thể đăng ký listener trên `closeFuture()` ngay khi Channel được tạo hoặc được đưa vào registry:

```java
channel.closeFuture().addListener(ignored -> {
    sessionRegistry.remove(channel.id());
    cancelSessionTimers(channel.id());
    failPendingRequests(channel.id(), new ClosedChannelException());
});
```

Đoạn mã minh họa các trách nhiệm thường gặp: bỏ session khỏi registry, hủy timer và hoàn tất request còn chờ. Các hàm nghiệp vụ cần an toàn khi được gọi nhiều lần và không được chặn EventLoop. Nếu thao tác dọn dẹp cần truy cập database hoặc dịch vụ bên ngoài, hãy chuyển phần việc có khả năng chặn sang executor phù hợp; EventLoop chỉ nên thực hiện việc điều phối nhanh.

Nếu quản lý nhiều Channel, `ChannelGroup` cung cấp cách đóng một nhóm Channel và theo dõi kết quả chung bằng `ChannelGroupFuture`. Đây là lựa chọn hữu ích cho server quản lý nhiều client, nhưng vẫn cần phối hợp với trạng thái ứng dụng để ngừng nhận request mới và hoàn tất các Promise nghiệp vụ.

## 8. Những lỗi cần tránh

| Cách làm | Vấn đề | Cách xử lý |
|---|---|---|
| Gọi `close().sync()` bên trong handler hoặc EventLoop | Thread xử lý I/O có thể tự chờ công việc cần chính EventLoop đó thực hiện, gây deadlock hoặc treo xử lý. | Dùng listener; chỉ chờ đồng bộ từ thread điều phối bên ngoài khi thật sự cần. |
| Chỉ kiểm tra `isActive()` rồi giả định write sẽ thành công | Channel có thể đóng ngay sau lần kiểm tra. | Xử lý Future của write và tuần tự hóa quyết định gửi/đóng. |
| Không hoàn tất Promise nghiệp vụ khi Channel đóng | Caller chờ vô hạn và giữ tài nguyên. | Gắn Promise với `closeFuture()`, timeout hoặc cơ chế hủy rõ ràng. |
| Xem write thành công là peer đã xử lý dữ liệu | Write Future không phải acknowledgement ở tầng ứng dụng. | Dùng phản hồi giao thức khi cần xác nhận xử lý. |
| Chờ drain không có deadline | Shutdown có thể kéo dài vô hạn. | Đặt deadline và đóng Channel khi hết thời hạn. |
| Dọn session từ nhiều listener mà không idempotent | Có thể xóa hoặc giải phóng cùng tài nguyên nhiều lần. | Dùng trạng thái vòng đời và các thao tác `try...` hoặc kiểm tra quyền sở hữu. |
| Chạy I/O blocking trong listener | EventLoop bị chiếm dụng, ảnh hưởng các Channel khác dùng cùng EventLoop. | Chuyển công việc blocking sang executor chuyên dụng. |

Không gọi `await()`, `sync()` hoặc thao tác blocking tương tự từ EventLoop. Listener của Future có thể được thực thi trên EventLoop, vì vậy nội dung listener cũng phải ngắn và không chờ một Future khác cần cùng EventLoop hoàn tất.

## 9. Kiểm thử hành vi đóng

`EmbeddedChannel` hữu ích để kiểm thử logic pipeline và vòng đời mà không cần mở socket thật. Khi kiểm thử, nên bao phủ ít nhất các trường hợp sau:

- Đóng Channel khi không có write đang chờ; xác nhận `closeFuture()` hoàn tất.
- Đóng Channel khi write chưa hoàn tất; xác nhận caller nhận được kết quả thất bại hoặc kết quả cuối cùng phù hợp với trạng thái của write.
- Tạo một Promise nghiệp vụ riêng, đóng Channel và xác nhận Promise chỉ hoàn tất khi logic của ứng dụng liên kết nó với `closeFuture()` được thực thi.
- Cho phản hồi nghiệp vụ và sự kiện đóng xảy ra gần nhau; xác nhận chỉ một kết quả thắng và callback dọn dẹp không chạy phá hủy hai lần.
- Kiểm thử deadline drain: khi Future write hoàn tất trước deadline thì timer được hủy; khi deadline đến trước thì Channel được đóng.
- Xác nhận không có listener nào gọi `sync()` hoặc thực hiện công việc blocking trên EventLoop.

Khi kiểm thử message có reference counting, cần kiểm tra `refCnt()` và bảo đảm message được giải phóng đúng một lần ở mọi nhánh, kể cả khi write bị từ chối do Channel đã đóng. Sau mỗi bài kiểm thử `EmbeddedChannel`, giải phóng các message outbound còn lại bằng cơ chế cleanup phù hợp của test để tránh làm nhiễu các bài kiểm thử khác.

## 10. Bài tập vận dụng

1. Viết một handler có trạng thái `OPEN`, `CLOSING`, `CLOSED`. Khi nhận lệnh shutdown, handler chuyển sang `CLOSING` trên EventLoop và từ chối write mới.
2. Tạo một Promise cho mỗi request đang chờ phản hồi. Khi `closeFuture()` hoàn tất, thất bại tất cả Promise còn pending bằng một nguyên nhân đóng kết nối phù hợp.
3. Theo dõi các Future từ `writeAndFlush()`. Thực hiện shutdown có deadline và ghi log riêng cho write thất bại trước deadline với write bị thất bại do Channel đóng khi hết deadline.
4. Viết kiểm thử cho cuộc đua giữa phản hồi và đóng Channel. Chứng minh Promise chỉ được hoàn tất một lần và registry không còn session sau khi Channel đóng.
5. Với một giao thức có acknowledgement, so sánh thời điểm write Future thành công với thời điểm nhận acknowledgement. Giải thích vì sao hai tín hiệu này không thể thay thế nhau.

## Kết luận

Đóng Channel ảnh hưởng đến mọi thao tác I/O còn gắn với transport, nhưng không tự giải quyết toàn bộ công việc nghiệp vụ của ứng dụng. Hãy theo dõi Future của từng thao tác, liên kết Promise tự quản lý với vòng đời Channel, tuần tự hóa việc gửi và shutdown trên EventLoop, đồng thời đặt deadline cho quy trình drain. Khi đó, ứng dụng có thể dừng kết nối rõ ràng, giải phóng request đang chờ và giữ cho EventLoop tiếp tục xử lý các Channel còn hoạt động.
