# Ghi chậm, Channel không writable và dữ liệu chờ tăng

Khi ứng dụng Netty tạo dữ liệu nhanh hơn tốc độ mạng hoặc phía nhận có thể tiếp nhận, các lệnh ghi sẽ tích tụ trong hàng đợi outbound. Bộ nhớ của tiến trình tăng dần, độ trễ gửi tăng và `Channel.isWritable()` có thể chuyển sang `false`. Đây là tín hiệu cho biết đường ghi đang chịu áp lực. Ứng dụng cần phản ứng bằng backpressure: làm chậm hoặc tạm dừng nguồn dữ liệu, giới hạn lượng dữ liệu đang chờ và tiếp tục khi kênh có khả năng ghi trở lại.

Tình huống này thường xuất hiện ở TCP proxy, server gửi dữ liệu streaming, WebSocket, gateway chuyển tiếp dữ liệu giữa hai kết nối hoặc client gửi nhiều tác vụ đồng thời. Nếu chỉ kiểm tra `isWritable()` để ghi log mà vẫn tiếp tục tạo và ghi dữ liệu, hàng đợi có thể tăng đến khi gây áp lực bộ nhớ hoặc làm ảnh hưởng các kết nối khác.

## 1. Hiểu đường ghi outbound và trạng thái writable

Một lệnh ghi đi qua outbound handler trong pipeline, được Netty đưa vào `ChannelOutboundBuffer`, sau đó transport cố gắng chuyển dữ liệu xuống socket. Với TCP, socket và hệ điều hành tiếp tục xử lý dữ liệu trước khi phía bên kia nhận được.

```mermaid
flowchart LR
    P[Ứng dụng tạo dữ liệu] --> H[Outbound handlers]
    H --> B[ChannelOutboundBuffer]
    B --> T[Transport và socket]
    T --> R[Peer nhận dữ liệu]
    R -. đọc chậm hoặc ngừng đọc .-> T
```

`write(msg)` chuyển thông điệp vào pipeline và có thể đưa nó vào hàng đợi outbound. `flush()` yêu cầu Netty bắt đầu chuyển các thông điệp đã ghi xuống transport. `writeAndFlush(msg)` thực hiện cả hai thao tác. Vì vậy, gọi `write()` liên tục mà không flush đúng lúc cũng có thể làm dữ liệu chưa được gửi tích tụ trong outbound buffer.

`Channel.isWritable()` cho biết Netty hiện xem kênh có khả năng tiếp nhận thêm dữ liệu outbound mà chưa vượt ngưỡng cảnh báo hay không. Trạng thái này chủ yếu dựa trên lượng dữ liệu đang chờ trong outbound buffer và các cờ writable do ứng dụng thiết lập. Nó không phải là phép đo trực tiếp xem ứng dụng ở đầu bên kia đã đọc dữ liệu hay chưa.

Netty dùng hai ngưỡng trong `WriteBufferWaterMark`:

- **High watermark**: khi lượng dữ liệu outbound đang chờ vượt ngưỡng cao, kênh chuyển sang không writable.
- **Low watermark**: khi hàng đợi giảm xuống dưới ngưỡng thấp, kênh có thể chuyển lại thành writable.

Hai ngưỡng tạo ra khoảng trễ (hysteresis), giúp trạng thái không liên tục đổi qua lại khi lượng dữ liệu dao động quanh một giá trị. Low watermark phải nhỏ hơn high watermark.

Ví dụ, với low watermark 32 KiB và high watermark 128 KiB, kênh sẽ báo không writable khi lượng dữ liệu chờ vượt 128 KiB. Sau khi dữ liệu được chuyển đi và hàng đợi giảm xuống dưới 32 KiB, kênh mới báo writable trở lại. Các giá trị này chỉ minh họa; hãy đọc cấu hình thực tế của ứng dụng và phiên bản Netty đang chạy.

Một số API hữu ích khi quan sát trạng thái:

```java
Channel channel = ctx.channel();

boolean writable = channel.isWritable();
long bytesUntilUnwritable = channel.bytesBeforeUnwritable();
long bytesUntilWritable = channel.bytesBeforeWritable();
```

`bytesBeforeUnwritable()` cho biết còn khoảng bao nhiêu byte ước lượng trước khi kênh chạm ngưỡng không writable. `bytesBeforeWritable()` cho biết lượng dữ liệu cần giảm thêm để kênh có thể writable trở lại. Đây là số liệu phục vụ điều khiển và quan sát, không phải cam kết về dung lượng socket còn trống. Kích thước pending được Netty ước lượng qua `MessageSizeEstimator`, nên có thể khác kích thước thực trên dây mạng.

**Không writable không đồng nghĩa với đã đóng kết nối.** Một channel vẫn có thể `isActive()` trong khi `isWritable()` là `false`. Khi chẩn đoán, cần kiểm tra riêng `isOpen()`, `isActive()`, trạng thái writable và kết quả của các `ChannelFuture` ghi dữ liệu.

## 2. Vì sao ghi chậm và hàng đợi tăng?

Nguyên nhân chung là tốc độ tạo dữ liệu lớn hơn tốc độ dữ liệu được chuyển khỏi hàng đợi. Một số tình huống thường gặp:

1. **Peer đọc chậm hoặc ngừng đọc.** Với TCP, receive window ở phía nhận có thể thu hẹp khi ứng dụng nhận không tiêu thụ dữ liệu. Dữ liệu gửi đi bị giữ lại lâu hơn và áp lực dần phản ánh vào hàng đợi outbound của Netty.
2. **Mạng bị nghẽn hoặc chất lượng kết nối kém.** Độ trễ cao, mất gói và truyền lại làm giảm tốc độ chuyển dữ liệu. Khi đó, producer trong ứng dụng vẫn có thể tiếp tục tạo thông điệp với tốc độ cũ.
3. **Producer không có cơ chế backpressure.** Một vòng lặp, scheduler hoặc callback tiếp tục gọi `writeAndFlush()` dù channel đã không writable. Netty vẫn phải quản lý các lệnh ghi được gửi vào pipeline; trạng thái `false` tự nó không chặn ứng dụng gọi thêm lệnh ghi.
4. **Ứng dụng giữ thêm một hàng đợi riêng.** Ví dụ, một danh sách `ByteBuf`, queue các sự kiện hoặc các tác vụ chờ gửi tăng mà không có giới hạn byte và số phần tử.
5. **EventLoop bị chặn hoặc quá tải.** Một handler thực hiện I/O đồng bộ, chờ `Future.sync()`, `await()`, `sleep()` hoặc tính toán nặng có thể khiến EventLoop không kịp xử lý cả đọc lẫn ghi. Khi flush bị trì hoãn, dữ liệu outbound cũng có thể tích tụ.
6. **Ghi các thông điệp quá lớn hoặc flush không hợp lý.** Một lần ghi lớn có thể vượt high watermark ngay lập tức. Ngược lại, ghi nhiều thông điệp nhưng trì hoãn flush quá lâu khiến chúng nằm trong buffer lâu hơn dự kiến.
7. **Các bước xử lý làm giảm throughput.** Mã hóa TLS, nén, mã hóa ứng dụng hoặc các outbound handler tốn CPU có thể làm tốc độ xử lý thấp hơn tốc độ producer.
8. **Quản lý `ByteBuf` sai.** Giữ tham chiếu sau khi không còn cần thiết, retain mà không release hoặc giữ thông điệp trong queue quá lâu có thể làm bộ nhớ tăng. Trường hợp này có thể cùng xuất hiện với backpressure nhưng cần kiểm tra ownership riêng.

Với UDP, cần phân biệt rõ hơn: UDP không có cơ chế điều khiển luồng đầu cuối như TCP và không đảm bảo giao nhận. `isWritable()` vẫn hữu ích để quan sát hàng đợi ghi cục bộ của Netty, nhưng không cho biết receiver đang có khả năng nhận hay không. Ứng dụng UDP cần tự đặt giới hạn tốc độ, chính sách bỏ gói và cơ chế phản hồi ở tầng ứng dụng nếu yêu cầu nghiệp vụ cần chúng.

## 3. Quy trình chẩn đoán

### Bước 1: Xác định đúng channel và chiều dữ liệu

Ghi lại channel nào đang không writable, dữ liệu được tạo ở đâu và channel đó gửi đến peer nào. Trong proxy hai chiều, mỗi channel có hàng đợi outbound riêng. Nếu channel B gửi chậm, nguồn dữ liệu cần tạm dừng thường là luồng đọc từ channel A đang được chuyển tiếp sang B.

Đừng chỉ ghi log một thông báo chung như “network slow”. Hãy gắn thông tin với connection ID hoặc định danh phiên phù hợp, hướng truyền, loại thông điệp và thời điểm chuyển trạng thái. Tránh ghi payload nhạy cảm vào log.

### Bước 2: Đo trạng thái writable và lượng dữ liệu ứng dụng đang chờ

Theo dõi tối thiểu các số liệu sau:

| Số liệu | Điều cần tìm |
|---|---|
| Số channel đang không writable | Sự cố ảnh hưởng một peer hay nhiều kết nối |
| Thời gian liên tục ở trạng thái không writable | Một đợt nghẽn ngắn hay tình trạng kéo dài |
| `bytesBeforeUnwritable()` và `bytesBeforeWritable()` | Kênh đang gần ngưỡng nào |
| Số byte và số thông điệp trong queue của ứng dụng | Dữ liệu đang chờ ở tầng Netty hay tầng ứng dụng |
| Tốc độ tạo và tốc độ hoàn tất ghi | Producer có vượt throughput của consumer không |
| Tỷ lệ ghi thất bại và nguyên nhân của `ChannelFuture` | Kết nối đóng, lỗi transport hay lỗi pipeline |

Không nên dùng địa chỉ IP, connection ID hoặc user ID có cardinality cao làm nhãn metric vô hạn. Có thể ghi chi tiết theo từng kết nối trong log có kiểm soát, còn metric tổng hợp nên dùng nhóm dịch vụ, loại kết nối hoặc bucket phù hợp.

### Bước 3: Theo dõi sự kiện đổi trạng thái và kết quả ghi

`channelWritabilityChanged()` được gọi khi trạng thái writable của channel thay đổi. Ghi nhận cả hai chiều chuyển trạng thái để biết kênh hồi phục hay liên tục bị nghẽn. Với các lệnh ghi, gắn listener vào `ChannelFuture` để ghi nhận lỗi và độ trễ hoàn tất ở phía local transport.

```java
channel.writeAndFlush(message).addListener(future -> {
    if (!future.isSuccess()) {
        logger.warn("Ghi dữ liệu thất bại trên channel {}",
                channel.id(), future.cause());
    }
});
```

`ChannelFuture` hoàn tất không có nghĩa là ứng dụng ở peer đã đọc hoặc xử lý thông điệp. Với TCP, nó phản ánh tiến trình ghi ở phía local transport; xác nhận nghiệp vụ đầu cuối cần giao thức ACK hoặc phản hồi ở tầng ứng dụng.

### Bước 4: Kiểm tra EventLoop

Nếu nhiều channel dùng chung EventLoop cùng chậm, hãy kiểm tra handler chạy lâu, I/O đồng bộ, lock contention, GC pause và tác vụ CPU nặng. Có thể đo độ trễ xử lý tác vụ EventLoop và đối chiếu với thời điểm channel chuyển sang không writable.

Không gọi `sync()`, `await()` hoặc chờ một thao tác mạng hoàn tất ngay trên EventLoop đang xử lý channel đó. Dùng listener bất đồng bộ. Nếu cần xử lý CPU nặng, chuyển phần việc đó sang executor có giới hạn phù hợp, sau đó gửi kết quả về EventLoop để thao tác với channel theo đúng thứ tự.

### Bước 5: Phân biệt nghẽn mạng với queue hoặc lỗi quản lý bộ nhớ

- Nếu channel không writable trong lúc peer đọc chậm, đồng thời write completion chậm, hãy kiểm tra trạng thái TCP, tốc độ nhận ở peer và chất lượng mạng.
- Nếu channel writable trở lại nhưng queue của ứng dụng vẫn tăng, vấn đề nằm ở logic producer hoặc cơ chế xả queue.
- Nếu queue đã giảm mà heap vẫn tăng, kiểm tra các tham chiếu `ByteBuf`, queue phụ, cache và các đối tượng bị giữ lại.
- Nếu channel mất active hoặc write future thất bại, xử lý vòng đời kết nối và lỗi transport trước khi tiếp tục gửi.
- Nếu nhiều channel trên cùng EventLoop cùng bị ảnh hưởng, ưu tiên kiểm tra tải EventLoop và các handler dùng chung.

Có thể tái hiện bằng một peer đọc chậm có kiểm soát hoặc giới hạn băng thông trong môi trường thử nghiệm. So sánh tốc độ producer, tốc độ ghi hoàn tất, thời gian không writable và lượng dữ liệu chờ trước, trong và sau khi gây nghẽn.

## 4. Phản ứng bằng backpressure

Backpressure cần truyền tín hiệu ngược từ nơi đang bị nghẽn về nơi tạo dữ liệu. Khi channel đích không writable, producer nên tạm dừng hoặc giảm tốc độ. Khi channel writable trở lại, producer tiếp tục. Việc này ngăn hàng đợi tăng không giới hạn.

### Dùng `channelWritabilityChanged()` để tạm dừng nguồn đọc

Trong TCP proxy, có thể tạm dừng auto-read của channel nguồn khi channel đích không writable. Đặt handler dưới đây vào pipeline của channel đích. `upstream` là channel nhận dữ liệu đầu vào sẽ được chuyển tiếp sang channel đích đó.

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;

final class PauseUpstreamOnBackpressure extends ChannelDuplexHandler {
    private final Channel upstream;

    PauseUpstreamOnBackpressure(Channel upstream) {
        this.upstream = upstream;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        updateUpstreamRead(ctx.channel().isWritable());
        super.channelActive(ctx);
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        updateUpstreamRead(ctx.channel().isWritable());
        ctx.fireChannelWritabilityChanged();
    }

    private void updateUpstreamRead(boolean downstreamWritable) {
        upstream.eventLoop().execute(() -> {
            if (upstream.isActive()) {
                upstream.config().setAutoRead(downstreamWritable);
            }
        });
    }
}
```

Khi channel đích không writable, handler đặt `autoRead=false` trên channel nguồn để giảm lượng dữ liệu mới đi vào proxy. Khi channel đích writable trở lại, handler bật đọc tự động. Việc cập nhật được đưa về EventLoop của channel nguồn, vì hai channel có thể thuộc hai EventLoop khác nhau. Handler vẫn gọi `ctx.fireChannelWritabilityChanged()` để các handler phía sau trong pipeline tiếp tục nhận sự kiện.

Đây là ví dụ tối giản cho một luồng proxy. Trong ứng dụng thực tế, cần phối hợp trạng thái với vòng đời của cả hai channel và các lý do tạm dừng khác. Nếu một thành phần khác cũng chủ động đặt `autoRead=false`, handler này không nên tự bật lại đọc khi thành phần kia vẫn cần tạm dừng. Hãy dùng một bộ điều phối trạng thái đọc chung hoặc cơ chế đếm các lý do pause/resume. Khi một channel đóng, cần giải phóng queue còn giữ ở tầng ứng dụng và áp dụng chính sách đóng hoặc hủy luồng còn lại.

`autoRead=false` ngăn việc đọc tự động tiếp tục tạo thêm dữ liệu mới. Nó không thu hồi thông điệp đã được đọc và chuyển vào pipeline, không hủy các lệnh `read()` được gọi thủ công và không tự xóa queue của ứng dụng. Vì vậy, vẫn phải giới hạn lượng dữ liệu đang bay và dữ liệu đã được nhận trước khi tín hiệu pause có hiệu lực.

Nếu nguồn dữ liệu không phải một channel Netty, hãy gọi API pause/resume của producer, giảm demand của publisher hoặc điều chỉnh tốc độ lấy dữ liệu. Mục tiêu là dừng việc tạo thêm dữ liệu tại nguồn càng sớm càng tốt.

### Giới hạn queue ở tầng ứng dụng

Không phải producer nào cũng có thể tạm dừng. Khi đó, ứng dụng cần queue có giới hạn rõ ràng theo cả số thông điệp lẫn tổng số byte. Chỉ giới hạn số phần tử là chưa đủ nếu một phần tử có thể rất lớn.

Một chính sách queue cần xác định:

- Ngưỡng bắt đầu pause và ngưỡng resume để tránh bật tắt liên tục.
- Dung lượng tối đa theo byte và số thông điệp cho mỗi kết nối.
- Ngân sách tổng cho toàn dịch vụ, vì nhiều queue nhỏ vẫn có thể cộng thành lượng bộ nhớ lớn.
- Hành vi khi đầy: từ chối yêu cầu mới, bỏ thông điệp cũ hoặc mới nếu nghiệp vụ cho phép, gộp các cập nhật trạng thái, lưu bền vững hoặc ngắt kết nối client gửi quá nhanh.
- Cách giải phóng mọi thông điệp còn nằm trong queue khi gửi thất bại hoặc kết nối đóng.

Chính sách bỏ dữ liệu phải phù hợp với ngữ nghĩa. Với telemetry có thể chỉ cần giữ mẫu mới nhất; với lệnh giao dịch hoặc sự kiện cần bảo toàn, bỏ dữ liệu có thể không chấp nhận được và cần từ chối hoặc lưu bền vững. Không để queue tự tăng mà không có ngưỡng và hành vi khi đầy.

## 5. Cấu hình watermark và flush

Có thể cấu hình watermark riêng cho các channel được tạo từ bootstrap. Ví dụ với server, dùng `childOption()` để áp dụng cho các kết nối client được accept:

```java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.bootstrap.ServerBootstrap;

WriteBufferWaterMark waterMark =
        new WriteBufferWaterMark(32 * 1024, 128 * 1024);

ServerBootstrap bootstrap = new ServerBootstrap()
        .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK, waterMark);
```

Với client bootstrap, cấu hình option trên `Bootstrap` tương ứng. Chọn low nhỏ hơn high và dựa trên kích thước thông điệp, số kết nối đồng thời, ngân sách bộ nhớ và độ trễ chấp nhận được.

Watermark là ngưỡng phát tín hiệu, không phải giới hạn cứng của bộ nhớ. Một thông điệp lớn có thể khiến lượng pending vượt high watermark. Nếu producer vẫn tiếp tục ghi sau khi nhận tín hiệu không writable, hàng đợi vẫn có thể tăng xa hơn ngưỡng đó. Tăng high watermark chỉ trì hoãn thời điểm phát tín hiệu và cho phép giữ nhiều dữ liệu hơn trong bộ nhớ; nó không làm peer đọc nhanh hơn.

Flush cũng cần được cân bằng. Flush sau từng thông điệp có thể tăng chi phí gọi hệ thống và giảm hiệu quả batching. Nhưng gom quá nhiều thông điệp rồi mới flush làm tăng độ trễ và lượng dữ liệu nằm trong outbound buffer. Nếu batching, hãy đặt giới hạn theo byte, số thông điệp hoặc thời gian, đồng thời vẫn phản ứng với `isWritable()`.

## 6. Quản lý `ByteBuf` và `ChannelFuture` khi bị nghẽn

Backpressure thường khiến thông điệp sống lâu hơn trong bộ nhớ, vì vậy ownership của `ByteBuf` cần rõ ràng:

- Khi `ByteBuf` còn nằm trong queue do ứng dụng quản lý và chưa chuyển vào pipeline, ứng dụng chịu trách nhiệm release khi loại bỏ hoặc hủy queue.
- Khi đã chuyển thông điệp vào outbound pipeline bằng `write()` hoặc `writeAndFlush()`, quyền quản lý thông điệp được chuyển cho pipeline Netty. Không tiếp tục sử dụng hoặc release cùng tham chiếu như thể ứng dụng vẫn sở hữu nó.
- Nếu cần chia sẻ buffer cho nhiều nơi, phải quản lý `retain()` và `release()` tương ứng cho từng quyền sở hữu.
- Khi channel đóng hoặc queue bị hủy, release các buffer vẫn thuộc queue ứng dụng. Không release hai lần một buffer đã được chuyển cho Netty.

Gắn listener vào `ChannelFuture` để xử lý thành công hoặc thất bại theo cách bất đồng bộ. Tránh gọi `sync()` hoặc `await()` trên EventLoop. Listener cũng không nên thực hiện tác vụ nặng khiến EventLoop bị chặn.

Khi điều tra memory leak, có thể bật chế độ phát hiện leak của Netty ở môi trường thử nghiệm hoặc trong một khoảng thời gian có kiểm soát. Kết hợp kết quả đó với số byte trong queue ứng dụng và heap dump để tìm nơi giữ tham chiếu. Leak detector giúp phát hiện một số trường hợp dùng sai reference count, nhưng không thay thế việc thiết kế ownership và giới hạn queue đúng cách.

## 7. Kiểm thử trạng thái writable bằng `EmbeddedChannel`

`EmbeddedChannel` cho phép kiểm tra logic outbound mà không cần mở socket thật. Có thể đặt watermark nhỏ, ghi một buffer lớn hơn high watermark nhưng chưa flush, rồi xác nhận channel chuyển sang không writable. Sau khi flush, buffer rời outbound queue và channel có thể writable trở lại.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ReferenceCountUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WritabilityTest {
    @Test
    void pendingWriteCrossingHighWaterMarkMakesChannelUnwritable() {
        EmbeddedChannel channel = new EmbeddedChannel();
        channel.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(4, 8));

        ByteBuf payload = Unpooled.buffer(9).writeZero(9);
        channel.pipeline().write(payload);

        assertFalse(channel.isWritable());

        channel.flushOutbound();
        assertTrue(channel.isWritable());

        Object written = channel.readOutbound();
        ReferenceCountUtil.release(written);
        channel.finishAndReleaseAll();
    }
}
```

Test này xác minh tín hiệu watermark và hành vi flush trong pipeline. Nó không mô phỏng độ trễ mạng, TCP receive window hay một peer thật đọc chậm. Để kiểm tra backpressure đầu cuối, cần thêm integration test với client/server thật: cố tình giảm tốc độ đọc ở client, gửi dữ liệu liên tục từ server và xác nhận producer được pause, queue không vượt giới hạn, rồi resume khi client đọc trở lại.

## 8. Bảng định hướng xử lý

| Quan sát | Khả năng cần kiểm tra | Hành động phù hợp |
|---|---|---|
| Một channel không writable trong thời gian ngắn rồi hồi phục | Burst dữ liệu hoặc peer tạm thời chậm | Giữ cơ chế pause/resume và theo dõi thời gian nghẽn |
| Một channel không writable kéo dài | Peer ngừng đọc, mạng nghẽn hoặc transport chậm | Giảm tốc producer, kiểm tra peer và mạng, áp dụng timeout/chính sách slow client |
| Nhiều channel trên cùng EventLoop cùng chậm | EventLoop bị block hoặc quá tải | Tìm handler chạy lâu, I/O đồng bộ và tác vụ CPU nặng |
| Channel writable nhưng queue ứng dụng tiếp tục tăng | Producer hoặc logic xả queue sai | Kiểm tra điều kiện resume, tốc độ drain và giới hạn queue |
| Heap tăng dù outbound queue đã giảm | Queue phụ hoặc `ByteBuf` còn bị giữ | Kiểm tra ownership, retain/release, cache và heap dump |
| Write future thất bại và channel inactive | Kết nối đã đóng hoặc transport gặp lỗi | Dừng producer, xử lý vòng đời kết nối và dọn queue còn thuộc ứng dụng |
| Channel luôn writable nhưng độ trễ gửi vẫn cao | Watermark chưa bị chạm, queue nằm ở tầng khác hoặc peer xử lý chậm | Đo queue ứng dụng, write completion và ACK/response tầng ứng dụng |

Khi xử lý một sự cố thực tế, hãy xác định nơi dữ liệu đang chờ, đo tốc độ vào và tốc độ ra, sau đó nối tín hiệu writable ngược về producer. Giữ giới hạn queue theo byte và có chính sách rõ ràng khi đầy. Sau khi kênh hồi phục, xác nhận queue giảm, producer tiếp tục ổn định và bộ nhớ trở về mức bình thường.
