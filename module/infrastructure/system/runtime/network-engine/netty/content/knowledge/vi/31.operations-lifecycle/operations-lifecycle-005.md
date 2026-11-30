# Drain dữ liệu outbound với thời hạn hữu hạn

## Mục tiêu

Khi một dịch vụ Netty dừng, khởi động lại hoặc thay thế một kết nối, các thông điệp đã được chấp nhận có thể vẫn nằm trong hàng đợi của ứng dụng hoặc trong outbound buffer của Channel. Đóng Channel ngay lập tức có thể làm mất những thông điệp đó. Chờ vô hạn để mọi ghi hoàn tất lại khiến tiến trình shutdown có thể bị treo bởi một peer chậm, một kết nối lỗi hoặc một producer vẫn tiếp tục gửi dữ liệu.

Drain outbound là quy trình ngừng nhận thêm công việc, hoàn tất có kiểm soát những ghi đã được chấp nhận, rồi đóng kết nối. Quy trình phải có deadline hữu hạn. Khi hết thời gian, hệ thống đóng các kết nối còn lại, ghi nhận phần công việc chưa hoàn tất và tiếp tục shutdown.

Sau bài học này, bạn có thể:

- Phân biệt hàng đợi outbound của ứng dụng, outbound buffer của Netty và dữ liệu đã được transport xử lý.
- Thiết kế trạng thái drain để chặn ghi mới và theo dõi các ghi đang chờ.
- Dùng ChannelFuture, flush và EventLoop để đóng Channel sau khi các ghi đã hoàn tất.
- Áp dụng một deadline chung cho nhiều Channel và xử lý các trường hợp timeout hoặc write failure.
- Giải thích giới hạn của write future với TCP, UDP và TLS.

## Drain thực sự bảo đảm điều gì?

Một đường gửi dữ liệu thường có nhiều tầng:

1. Producer tạo thông điệp và có thể đặt nó vào hàng đợi của ứng dụng.
2. Ứng dụng gọi write hoặc writeAndFlush. Netty đưa thông điệp qua outbound pipeline và có thể giữ dữ liệu trong outbound buffer.
3. Khi flush được gọi, Netty yêu cầu transport thực hiện các thao tác ghi đang chờ.
4. Transport và hệ điều hành xử lý dữ liệu theo cơ chế của giao thức.

Drain phải kiểm soát ít nhất hai nơi mà ứng dụng có thể quan sát được: hàng đợi do ứng dụng quản lý và các ChannelFuture trả về từ thao tác ghi vào Netty. Netty không cung cấp một API công khai, ổn định để ứng dụng dựa vào đó kiểm tra toàn bộ nội dung nội bộ của ChannelOutboundBuffer. Vì vậy, hãy theo dõi các thao tác ghi ngay tại nơi gọi write.

Một write future thành công có nghĩa là thao tác ghi đã hoàn tất theo hợp đồng của transport và pipeline Netty. Với TCP, điều đó thường cho biết dữ liệu đã được chuyển xuống transport hoặc hệ điều hành chấp nhận ghi; nó không chứng minh ứng dụng ở máy bên kia đã đọc hay xử lý thông điệp. TCP ACK cũng chỉ xác nhận ở tầng TCP. Nếu nghiệp vụ cần xác nhận xử lý, giao thức ứng dụng phải có ACK riêng, thường gắn với message ID hoặc sequence number.

Với UDP, write thành công không bảo đảm datagram đến được đích. UDP không có cơ chế xác nhận giao nhận mặc định. Bởi vậy, cần mô tả chính xác mục tiêu drain: hoàn tất các thao tác ghi cục bộ theo hợp đồng Netty, hay chờ xác nhận nghiệp vụ từ peer. Hai mục tiêu này có thời gian và cơ chế khác nhau.

## Trạng thái và thứ tự shutdown

Một Channel hoặc một kết nối nên có trạng thái vòng đời rõ ràng. Một mô hình tối thiểu gồm:

| Trạng thái | Ý nghĩa | Hành vi ghi |
|---|---|---|
| ACTIVE | Kết nối nhận và gửi công việc bình thường | Chấp nhận ghi mới |
| DRAINING | Đang kết thúc công việc đã nhận | Từ chối hoặc chuyển hướng ghi mới |
| CLOSING | Đã hết thời gian hoặc đã drain xong, đang đóng Channel | Không chấp nhận ghi |
| CLOSED | Channel đã đóng | Không chấp nhận ghi |

Việc chuyển ACTIVE sang DRAINING phải có một điểm đồng bộ rõ ràng. Nếu một thread khác vẫn có thể thêm thông điệp vào hàng đợi sau khi drain đã chụp danh sách các ghi đang chờ, drain có thể báo hoàn tất trong khi dữ liệu mới vẫn còn. Có thể đặt cổng ghi ở tầng nghiệp vụ, hoặc đưa mọi quyết định nhận ghi về cùng EventLoop của Channel. Trong cả hai trường hợp, phải bảo đảm không có producer nào vượt qua cổng sau thời điểm bắt đầu drain.

Với một server, trình tự thường là:

1. Đánh dấu instance không còn sẵn sàng nhận lưu lượng mới và chờ bộ cân bằng tải ngừng định tuyến tới instance đó nếu hệ thống có bước này.
2. Đóng ServerChannel để ngừng accept kết nối mới. Việc này không tự đóng các child Channel đã được accept.
3. Chặn yêu cầu nghiệp vụ mới trên các kết nối hiện có; hoàn tất hoặc hủy có kiểm soát các request đang xử lý theo deadline của chúng.
4. Dừng producer outbound, đẩy các thông điệp còn nằm trong hàng đợi ứng dụng vào Channel nếu chúng vẫn được phép gửi, rồi flush.
5. Chờ các write future đã được theo dõi hoàn tất. Đóng Channel khi hoàn tất hoặc khi deadline hết hạn.
6. Sau khi các Channel đã đóng hoặc đã bị buộc đóng, mới shutdown EventLoopGroup và giải phóng tài nguyên liên quan.

Thứ tự này ngăn việc đóng listener bị nhầm là đã đóng tất cả kết nối. Nó cũng tách việc ngừng nhận lưu lượng khỏi việc hoàn tất dữ liệu outbound.

## Deadline hữu hạn

Dùng một deadline chung cho toàn bộ quy trình shutdown. Khi bắt đầu drain, lấy mốc bằng System.nanoTime(), sau đó tính thời gian còn lại cho từng giai đoạn:

~~~java
long startedAt = System.nanoTime();
long budgetNanos = timeout.toNanos();

long remainingNanos = budgetNanos - (System.nanoTime() - startedAt);
if (remainingNanos <= 0) {
    // Đã hết ngân sách thời gian.
}
~~~

System.nanoTime() là đồng hồ đơn điệu, phù hợp để đo khoảng thời gian. Không dùng currentTimeMillis() để tính timeout vì đồng hồ hệ thống có thể được điều chỉnh. Ví dụ trên giả định timeout là một Duration hữu hạn, hợp lệ và đủ nhỏ để chuyển sang nanosecond.

Không cấp một timeout đầy đủ mới cho từng giai đoạn. Nếu shutdown có ngân sách 30 giây, việc dành 30 giây cho từng bước có thể khiến tổng thời gian vượt xa giới hạn dự kiến. Mỗi bước phải nhận phần thời gian còn lại từ deadline chung.

Có thể đặt một timeout riêng cho từng Channel để giới hạn thời gian chờ ghi, nhưng timeout đó phải bị chặn bởi deadline chung của tiến trình. Khi deadline chung hết hạn, đóng mọi Channel còn lại thay vì chờ từng timeout riêng tiếp tục chạy.

## Theo dõi write future và flush

Một mẫu triển khai dễ kiểm soát là ghi nhận ChannelFuture của mọi thao tác write, ngừng producer, chụp danh sách future cuối cùng, gọi flush và kết hợp các future thành một kết quả drain. Ví dụ dưới đây minh họa phần chờ các ghi đã được chuyển vào pipeline Netty:

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoop;
import io.netty.util.concurrent.PromiseCombiner;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static ChannelFuture drainAndClose(
        Channel channel,
        List<ChannelFuture> outstandingWrites,
        Duration timeout) {

    EventLoop loop = channel.eventLoop();
    ChannelPromise result = channel.newPromise();

    Runnable beginDrain = () -> {
        if (!channel.isOpen()) {
            result.trySuccess();
            return;
        }

        long timeoutNanos = timeout.toNanos();
        if (timeoutNanos <= 0) {
            closeAndComplete(channel, result,
                    new TimeoutException("Outbound drain deadline expired"));
            return;
        }

        ScheduledFuture<?> deadlineTask = loop.schedule(() -> {
            closeAndComplete(channel, result,
                    new TimeoutException("Outbound drain timed out"));
        }, timeoutNanos, TimeUnit.NANOSECONDS);

        PromiseCombiner combiner = new PromiseCombiner(loop);
        for (ChannelFuture write : outstandingWrites) {
            combiner.add(write);
        }

        ChannelPromise writesDone = channel.newPromise();
        combiner.finish(writesDone);

        // Đẩy các write đang chờ trong outbound pipeline xuống transport.
        channel.flush();

        writesDone.addListener(done -> {
            deadlineTask.cancel(false);
            // Đóng cả khi ghi lỗi; kết quả chỉ hoàn tất sau khi close xong.
            closeAndComplete(channel, result,
                    done.isSuccess() ? null : done.cause());
        });
    };

    if (loop.inEventLoop()) {
        beginDrain.run();
    } else {
        try {
            loop.execute(beginDrain);
        } catch (RejectedExecutionException rejected) {
            closeAndComplete(channel, result, rejected);
        }
    }

    return result;
}

private static void closeAndComplete(
        Channel channel,
        ChannelPromise result,
        Throwable drainFailure) {

    channel.close().addListener(close -> {
        if (drainFailure != null) {
            if (!close.isSuccess() && close.cause() != null
                    && close.cause() != drainFailure) {
                drainFailure.addSuppressed(close.cause());
            }
            result.tryFailure(drainFailure);
        } else if (close.isSuccess()) {
            result.trySuccess();
        } else {
            result.tryFailure(close.cause());
        }
    });
}
~~~

Đây là phần chờ và đóng một Channel, không phải toàn bộ coordinator shutdown của server. Trước khi gọi hàm, ứng dụng phải hoàn tất các việc sau:

- Chuyển trạng thái sang DRAINING và chặn producer mới.
- Xử lý hàng đợi outbound do ứng dụng quản lý: gửi các thông điệp còn hợp lệ bằng write, đồng thời lưu mọi ChannelFuture được trả về.
- Kết hợp danh sách đó với các future của những write đã được gửi trước đó nhưng chưa hoàn tất.
- Bảo đảm danh sách outstandingWrites là snapshot cuối cùng và không còn thread nào bổ sung write sau snapshot.

PromiseCombiner hoàn tất promise tổng hợp khi các future thành phần hoàn tất; nếu một thao tác ghi thất bại, lỗi được truyền qua promise tổng hợp. Deadline được lên lịch trên EventLoop để việc đóng Channel diễn ra trong đúng luồng xử lý của Channel. Kết quả trả về cho caller cho biết drain hoàn tất hay thất bại.

Trong code thực tế, cần kiểm tra timeout đầu vào, xử lý trường hợp EventLoop đã ngừng nhận task và bảo đảm caller quan sát result. Nếu deadline đã kích hoạt trước khi các write hoàn tất, callback timeout đóng Channel. Callback hoàn tất write có thể chạy sau đó; việc dùng trySuccess và tryFailure giúp kết quả chỉ được quyết định một lần. Đóng Channel nhiều lần là thao tác có thể xử lý theo tính idempotent của lifecycle, nhưng vẫn nên ghi nhận rõ nguyên nhân đóng.

Hàm minh họa bắt đầu đếm timeout khi beginDrain chạy. Nếu ứng dụng còn mất thời gian xử lý hàng đợi trước đó, hãy bắt đầu deadline chung từ lúc chuyển sang DRAINING và truyền phần thời gian còn lại vào từng bước.

## Quản lý nhiều Channel

Server thường có một ServerChannel và nhiều child Channel. Nên duy trì tập hợp child Channel đang hoạt động, ví dụ bằng ChannelGroup hoặc registry do ứng dụng quản lý. ChannelGroup thuận tiện cho việc duyệt, broadcast hoặc đóng nhiều Channel; future trả về từ thao tác close của group cho biết việc đóng các Channel đã hoàn tất.

Tuy nhiên, gọi close trên ChannelGroup không tự tạo ra quy trình drain outbound. Trước khi đóng group, mỗi child Channel vẫn cần ngừng nhận ghi mới, flush và chờ các write đã theo dõi. Một coordinator có thể:

- Giữ một deadline chung cho server.
- Gửi lệnh drain đến từng child Channel trên EventLoop tương ứng.
- Thu thập kết quả drain của từng Channel.
- Đóng ngay các Channel còn lại khi deadline chung hết hạn.
- Chỉ shutdown EventLoopGroup sau khi đã xử lý xong các Channel và ghi nhận kết quả.

Không nên chờ tuần tự từng Channel với timeout đầy đủ. Nếu có hàng trăm kết nối, cách đó có thể làm thời gian shutdown tăng theo số lượng kết nối. Hãy khởi động drain song song theo EventLoop của từng Channel và chờ các kết quả dưới cùng một deadline.

Nếu một Channel bị kẹt, deadline chung cho phép các Channel khác hoàn tất mà không bị giữ lại vô hạn. Kết quả tổng hợp nên phân biệt số Channel drain thành công, số Channel timeout và số Channel có write failure.

## Backpressure trong lúc drain

Channel.isWritable() phản ánh trạng thái writable dựa trên các ngưỡng WriteBufferWaterMark. Khi lượng dữ liệu outbound vượt high watermark, Channel có thể trở thành unwritable; khi giảm xuống dưới low watermark, trạng thái có thể trở lại writable và Netty phát sự kiện channelWritabilityChanged.

Đây là tín hiệu để producer điều tiết tốc độ gửi. Nó không phải tín hiệu drain đã hoàn tất. Một Channel đang writable vẫn có thể có dữ liệu đang chờ; một Channel unwritable có thể trở lại writable sau khi transport xử lý bớt dữ liệu.

Trong DRAINING, producer nên dừng tạo thêm công việc. Nếu vẫn còn hàng đợi nghiệp vụ, cần quyết định rõ thông điệp nào được gửi trong ngân sách còn lại, thông điệp nào được chuyển sang nơi lưu bền vững và thông điệp nào bị loại bỏ. Đừng tiếp tục retry vô hạn trên một Channel đã unwritable hoặc đang đóng.

Khi loại bỏ một thông điệp chưa được chuyển vào pipeline, ứng dụng vẫn sở hữu thông điệp đó. Nếu thông điệp dùng reference counting, phải giải phóng đúng một lần, chẳng hạn qua ReferenceCountUtil.release(message). Sau khi đã chuyển thông điệp vào outbound pipeline, tuân theo quy tắc ownership của Netty và handler trong pipeline; không tự ý release thêm một lần nếu quyền sở hữu đã được chuyển giao.

## TCP, UDP và TLS

**TCP:** write future hoàn tất không đồng nghĩa peer đã xử lý dữ liệu. Nếu cần bảo đảm nghiệp vụ, gửi message ID và chờ ACK ở tầng ứng dụng. ACK cần có deadline riêng và phải tính vào ngân sách shutdown. Với một peer mất kết nối, các write chưa hoàn tất có thể thất bại; ứng dụng cần quyết định có ghi lại thông điệp vào hàng đợi bền vững hay báo thất bại cho caller.

**UDP:** không có khái niệm chờ peer nhận datagram thông qua write future. Drain chỉ có thể giới hạn và hoàn tất các thao tác gửi cục bộ mà Netty hỗ trợ. Nếu nghiệp vụ cần xác nhận, phải thiết kế ACK, retry có giới hạn và chống xử lý trùng ở tầng ứng dụng.

**TLS:** nếu Channel dùng SslHandler, thứ tự đóng cần tính đến dữ liệu mã hóa đang chờ và TLS close_notify. Hãy để outbound pipeline xử lý việc đóng TLS theo API của phiên bản Netty đang dùng, cấu hình timeout đóng TLS phù hợp và dành phần ngân sách còn lại cho bước này. Đóng transport ngay khi chưa hoàn tất bước TLS cần thiết có thể làm phiên kết thúc không sạch. Dù TLS close_notify hoàn tất, điều đó vẫn không chứng minh ứng dụng peer đã xử lý mọi thông điệp nghiệp vụ.

## Liên hệ với shutdownGracefully

Sau khi ngừng nhận kết nối, hoàn tất hoặc buộc đóng các child Channel và xử lý các ghi outbound, ứng dụng mới nên gọi EventLoopGroup.shutdownGracefully(quietPeriod, timeout, unit). Phương thức này điều phối việc dừng các EventLoop, có quiet period và timeout tối đa theo cấu hình.

shutdownGracefully là bước kết thúc vòng đời EventLoopGroup; nó không thay thế việc quản lý hàng đợi nghiệp vụ, theo dõi write future hoặc chờ ACK ở tầng ứng dụng. Nếu gọi quá sớm, ứng dụng có thể không còn EventLoop phù hợp để chạy các bước drain đang chờ. Nếu gọi quá muộn hoặc để một handler chặn EventLoop, timeout được lên lịch trên EventLoop cũng có thể bị thực thi trễ.

## Kiểm thử các nhánh quan trọng

Dùng EmbeddedChannel để kiểm tra logic handler và trạng thái Channel trong các tình huống có thể tái lập. Có thể tách phần coordinator khỏi đồng hồ thật để kiểm soát deadline trong unit test.

| Tình huống | Điều cần xác minh |
|---|---|
| Không còn write đang chờ | Drain hoàn tất và Channel được đóng |
| Có nhiều write | Chỉ đóng sau khi các write được theo dõi hoàn tất |
| Một write thất bại | Kết quả drain báo lỗi và Channel được đóng |
| Write không hoàn tất trước deadline | Kết quả timeout, Channel được đóng |
| Producer ghi sau khi chuyển sang DRAINING | Ghi mới bị từ chối hoặc được xử lý theo chính sách đã định |
| Một child Channel chậm | Deadline chung vẫn kết thúc shutdown của server |
| Thông điệp bị loại khỏi hàng đợi ứng dụng | Tài nguyên reference-counted được giải phóng đúng một lần |

Ngoài kiểm thử đơn vị, nên có kiểm thử tích hợp với peer chủ động đọc chậm, peer ngắt kết nối giữa lúc ghi và peer không gửi ACK nghiệp vụ. Các tình huống này giúp phân biệt write completion ở tầng transport với xác nhận xử lý ở tầng ứng dụng.

## Quan sát trong môi trường vận hành

Một quy trình drain cần để lại đủ dữ liệu để giải thích vì sao shutdown hoàn tất hoặc bị buộc kết thúc. Những chỉ số hữu ích gồm:

- Thời gian từ lúc bắt đầu DRAINING đến khi hoàn tất.
- Số Channel đang hoạt động tại thời điểm bắt đầu drain và số Channel còn lại khi deadline hết hạn.
- Số write đang chờ, số byte trong hàng đợi ứng dụng và số write thất bại.
- Số thông điệp bị loại bỏ hoặc chuyển sang hàng đợi bền vững.
- Số Channel đóng do hoàn tất, do write failure và do timeout.
- Số request đang xử lý khi instance ngừng nhận lưu lượng mới.

Log nên ghi channel ID, trạng thái, số lượng pending và nguyên nhân kết thúc. Tránh ghi payload nhạy cảm của thông điệp. Khi timeout xảy ra, hãy ghi rõ đó là timeout của thao tác ghi cục bộ hay timeout chờ ACK nghiệp vụ.

## Các lỗi thiết kế thường gặp

- **Đóng Channel ngay sau write:** write mới được đưa vào pipeline chưa chắc đã hoàn tất; hãy theo dõi future và flush.
- **Chỉ gọi flush rồi coi như xong:** flush khởi động việc ghi dữ liệu đang chờ, không chứng minh các thao tác ghi đã hoàn tất.
- **Dựa vào isWritable để xác nhận buffer rỗng:** writability phục vụ backpressure theo watermark, không phải trạng thái drain.
- **Chờ mọi write vô thời hạn:** một peer chậm có thể giữ tiến trình shutdown mãi mãi; luôn có deadline.
- **Cấp timeout mới cho từng Channel:** tổng thời gian shutdown có thể tăng theo số lượng kết nối; dùng deadline chung.
- **Gọi shutdownGracefully quá sớm:** EventLoopGroup có thể dừng trước khi coordinator hoàn tất drain.
- **Coi write future thành công là ACK nghiệp vụ:** điều đó tạo ra cam kết giao nhận mạnh hơn những gì Netty và TCP cung cấp.

## Bài tập thực hành

Một server Netty có 200 child Channel. Khi triển khai phiên bản mới, server cần ngừng nhận kết nối mới, cho các request đang xử lý hoàn tất và gửi hết các thông điệp outbound đã được chấp nhận trong tối đa 20 giây.

Hãy thiết kế coordinator shutdown đáp ứng các yêu cầu sau:

1. Chuyển instance sang trạng thái không sẵn sàng và đóng ServerChannel.
2. Chặn producer tạo thông điệp outbound mới trên các child Channel.
3. Theo dõi các ChannelFuture của mọi write đã được chấp nhận và gọi flush.
4. Chờ các Channel drain song song dưới một deadline 20 giây dùng đồng hồ đơn điệu.
5. Khi deadline hết hạn, đóng các Channel còn lại và ghi số write chưa hoàn tất.
6. Chỉ sau đó gọi shutdownGracefully cho EventLoopGroup.
7. Viết kiểm thử cho trường hợp tất cả write thành công, một write thất bại và một Channel không hoàn tất trước deadline.

Khi đánh giá thiết kế, hãy trả lời thêm: hệ thống cần write completion ở tầng TCP hay cần ACK nghiệp vụ từ peer? Câu trả lời quyết định liệu theo dõi ChannelFuture đã đủ hay phải dành thêm ngân sách cho giao thức xác nhận của ứng dụng.

