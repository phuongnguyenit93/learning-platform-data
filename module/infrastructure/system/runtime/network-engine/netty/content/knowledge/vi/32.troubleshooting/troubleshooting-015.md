# Tiến trình không dừng do tài nguyên chưa giải phóng

Trong ứng dụng Netty, việc đóng listener hoặc gọi **Channel.close()** chưa chắc đã kết thúc toàn bộ tiến trình. Một ứng dụng có thể vẫn sống vì các **EventLoopGroup**, channel con, executor, timer hoặc tác vụ nền còn hoạt động. Đồng thời, việc quên giải phóng **ByteBuf** có thể làm bộ nhớ tăng dần. Hai hiện tượng này thường xuất hiện cùng lúc nhưng có cơ chế khác nhau: thread và tài nguyên còn hoạt động thường giữ JVM sống, còn tham chiếu **ByteBuf** bị rò rỉ chủ yếu làm cạn bộ nhớ.

Bài này thuộc chương **Chẩn đoán sự cố** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Mục tiêu là lần theo vòng đời tài nguyên từ lúc khởi tạo đến khi dừng, tìm đúng thành phần còn giữ tiến trình và sửa quy trình giải phóng.

## 1. Nhận diện biểu hiện

Một số dấu hiệu thường gặp:

- Ứng dụng đã nhận lệnh dừng hoặc đã đóng server channel nhưng tiến trình Java vẫn còn.
- Cổng lắng nghe đã đóng, nhưng JVM vẫn có các thread có tên bắt đầu bằng **nioEventLoopGroup-** hoặc **epollEventLoopGroup-**, hoặc tên executor do ứng dụng tạo.
- Dịch vụ dừng không ổn định: đôi khi thoát ngay, đôi khi chờ lâu hoặc chỉ thoát sau khi hết thời gian chờ.
- Bộ nhớ direct hoặc pooled memory tăng theo thời gian; log Netty xuất hiện thông báo **LEAK: ByteBuf.release() was not called**.
- Kết nối client vẫn tồn tại sau khi server ngừng nhận kết nối mới.
- Tác vụ nền tiếp tục chạy hoặc một thread bị kẹt trong thao tác I/O, khóa hoặc xử lý nghiệp vụ.

Cần phân biệt hai nhóm triệu chứng:

| Hiện tượng | Cơ chế thường gặp | Dấu hiệu xác nhận |
|---|---|---|
| JVM không thoát | Thread không daemon, event loop, executor hoặc timer chưa dừng; channel/socket còn mở | Thread dump còn thread hoạt động; future kết thúc của group chưa hoàn tất |
| Bộ nhớ tăng hoặc direct memory cạn | **ByteBuf** còn reference count, buffer được giữ trong queue hoặc tác vụ bất đồng bộ | Leak detector báo **ByteBuf**; số buffer đang được giữ tăng |
| Dừng rất lâu | Event loop đang chạy tác vụ chặn, hàng đợi còn tác vụ hoặc quy trình shutdown chờ sai thứ tự | Thread dump cho thấy thread ở trạng thái **RUNNABLE**, **WAITING** hoặc **BLOCKED** tại một đoạn xử lý cụ thể |
| Cổng đã đóng nhưng tiến trình còn | Listener đã đóng nhưng channel con hoặc executor khác vẫn sống | Listener không còn **ACTIVE**, nhưng channel group hoặc thread pool vẫn còn thành viên |

Một **ByteBuf** bị rò rỉ không tự động chứng minh đó là lý do JVM không thoát. Hãy kiểm tra thread và vòng đời channel để tìm nguyên nhân giữ tiến trình; kiểm tra reference count và leak detector để tìm nguyên nhân giữ bộ nhớ.

## 2. Những tài nguyên cần có vòng đời rõ ràng

Netty dùng nhiều loại tài nguyên có chủ sở hữu và cách kết thúc khác nhau.

| Tài nguyên | Vai trò | Cách kết thúc hoặc bàn giao |
|---|---|---|
| Server channel | Nhận kết nối mới | Gọi **close()** để ngừng nhận kết nối |
| Client/child channel | Đại diện cho từng kết nối | Đóng từng channel hoặc đóng một **ChannelGroup** quản lý chúng |
| **EventLoopGroup** | Quản lý các event loop và thread xử lý I/O | Gọi **shutdownGracefully()** và chờ termination future hoàn tất |
| Executor do ứng dụng tạo | Chạy xử lý nghiệp vụ ngoài event loop | Ngừng nhận tác vụ mới, hoàn tất hoặc hủy tác vụ đang chờ, rồi chờ executor kết thúc |
| Timer như **HashedWheelTimer** | Chạy tác vụ theo lịch | Gọi **stop()** và xử lý các timeout còn chờ theo chính sách ứng dụng |
| **ByteBuf** | Lưu dữ liệu có reference counting | Giải phóng đúng số reference mà thành phần hiện tại sở hữu |
| Tác vụ bất đồng bộ | Có thể giữ channel, buffer hoặc đối tượng nghiệp vụ | Bảo đảm tác vụ hoàn tất, bị hủy có kiểm soát hoặc bàn giao quyền sở hữu rõ ràng |

Nên tạo các tài nguyên dùng chung ở tầng quản lý dịch vụ, chẳng hạn một **bossGroup**, một **workerGroup** và các executor cần thiết. Không tạo một **EventLoopGroup** mới cho mỗi request hoặc mỗi kết nối nếu không có lý do kiến trúc rõ ràng. Mỗi tài nguyên phải có một nơi chịu trách nhiệm đóng nó.

## 3. Các nguyên nhân thường gặp

### 3.1. Chỉ đóng channel mà quên dừng EventLoopGroup

Đóng server channel chỉ ngừng listener. Các event loop vẫn là thread thuộc group và có thể tiếp tục sống để xử lý channel khác hoặc tác vụ đã đăng ký.

Cách sửa là gọi **shutdownGracefully()** trên tất cả group mà ứng dụng đã tạo. Future trả về biểu thị quá trình dừng; nếu cần xác nhận dịch vụ đã kết thúc trước khi tiến trình thoát, hãy chờ future đó hoàn tất từ thread quản lý vòng đời.

### 3.2. Chỉ đóng server channel, bỏ sót các channel con

Server channel quản lý việc accept kết nối. Các kết nối đã được accept là những channel riêng. Khi server ngừng nhận kết nối mới, các channel con hiện hữu vẫn có thể hoạt động.

Hãy quản lý các channel con bằng **ChannelGroup** hoặc một cơ chế theo dõi tương đương. Khi dừng dịch vụ, đóng listener trước để chặn kết nối mới, sau đó đóng các channel còn lại.

### 3.3. Executor hoặc timer riêng không được dừng

Ứng dụng thường tạo thêm **ExecutorService**, scheduler hoặc **HashedWheelTimer** để chạy tác vụ nghiệp vụ, retry, timeout hay tác vụ định kỳ. Dừng Netty group không tự động dừng những tài nguyên do ứng dụng tạo.

Lập danh sách các tài nguyên được tạo trong quá trình khởi động và đưa chúng vào cùng quy trình đóng. Với executor, ngừng nhận tác vụ mới trước; sau đó chờ tác vụ đang chạy kết thúc trong thời hạn hợp lý. Nếu buộc phải hủy tác vụ, phần xử lý hủy phải giải phóng mọi tài nguyên mà tác vụ đang sở hữu. Với **HashedWheelTimer**, gọi **stop()** khi thành phần sở hữu timer kết thúc.

### 3.4. Event loop bị chặn

Một handler thực hiện truy vấn đồng bộ chậm, gọi HTTP blocking, chờ khóa hoặc chạy tính toán dài có thể chiếm event loop. Khi event loop không quay lại vòng lặp xử lý, nó không thể xử lý I/O và các bước shutdown đúng thời điểm.

Không gọi **Future.sync()**, **await()** hoặc thao tác chờ lâu trên chính event loop đang xử lý channel. Chuyển công việc blocking sang executor phù hợp; giữ phần handler trên event loop ngắn và không chặn.

### 3.5. ByteBuf không được release hoặc bị giữ qua tác vụ bất đồng bộ

**ByteBuf** dùng reference counting. Khi thành phần nhận buffer không chuyển quyền sở hữu cho nơi khác, thành phần đó phải giải phóng reference của mình. Nếu đưa buffer sang thread khác, phải giữ thêm reference trước khi handler kết thúc và giải phóng reference đó khi tác vụ hoàn tất hoặc bị từ chối.

Các lỗi thường gặp gồm:

- Nhận buffer trong **ChannelInboundHandlerAdapter** nhưng không release sau khi xử lý.
- Gọi **retain()** rồi quên **release()** trong nhánh thành công, nhánh lỗi hoặc nhánh hủy.
- Lưu buffer trong queue nhưng không giải phóng khi loại bỏ phần tử hoặc dừng executor.
- Giải phóng hai lần sau khi đã chuyển quyền sở hữu cho handler kế tiếp.
- Dùng **SimpleChannelInboundHandler** nhưng không hiểu cơ chế tự release của lớp này.

## 4. Quy trình chẩn đoán

Thực hiện theo thứ tự để xác định tài nguyên còn sống trước khi thay đổi mã.

### Bước 1: Xác nhận luồng shutdown đã được gọi

Ghi log tại các mốc: bắt đầu dừng nhận kết nối, đóng server channel, đóng channel con, dừng executor, dừng từng **EventLoopGroup** và hoàn tất shutdown. Log nên kèm tên tài nguyên và trạng thái cần thiết.

Nếu log dừng giữa chừng, tìm exception hoặc thao tác chờ tại mốc cuối cùng. Đặc biệt kiểm tra các nhánh khởi động thất bại: nếu bind hoặc khởi tạo handler lỗi sau khi group đã được tạo, phần **finally** vẫn phải đóng những tài nguyên đã tạo thành công.

### Bước 2: Lấy thread dump khi tiến trình còn sống

Với JDK có **jcmd**, chạy:

~~~shell
jcmd <pid> Thread.print
~~~

Có thể dùng **jstack** thay thế:

~~~shell
jstack <pid>
~~~

Thay giá trị PID trong lệnh bằng PID của tiến trình Java. Tìm các thread Netty có tên bắt đầu bằng **nioEventLoopGroup-** hoặc **epollEventLoopGroup-**, thread của executor riêng, scheduler hoặc timer. Đọc stack trace để biết thread đang xử lý I/O, chạy tác vụ, chờ khóa hay chờ điều kiện.

Tên thread chỉ là manh mối. Cần xem stack trace và đối chiếu với nơi tạo thread để xác định chủ sở hữu. Nếu thread đang chạy mã nghiệp vụ blocking, sửa điểm chặn đó; nếu thread ở trạng thái chờ bình thường nhưng group chưa shutdown, sửa lifecycle của group.

### Bước 3: Kiểm tra trạng thái channel và group

Ghi nhận các trạng thái:

- Server channel đã đóng chưa (**isOpen()**, **isActive()**).
- Các channel con còn mở không; số lượng channel trong **ChannelGroup** còn bao nhiêu.
- Group đã bắt đầu shutdown chưa (**isShuttingDown()**), đã shutdown chưa (**isShutdown()**) và đã terminate chưa (**isTerminated()**).
- **terminationFuture()** đã hoàn tất chưa.

Nếu listener đã đóng nhưng channel con còn mở, đóng các channel con trước khi chờ worker group kết thúc. Nếu group đang shutdown nhưng chưa terminate, xem thread dump để tìm event loop đang bị giữ.

### Bước 4: Kiểm tra executor, timer và tác vụ đang chờ

Đối chiếu tất cả executor và timer được tạo trong ứng dụng. Kiểm tra chúng có nhận thêm tác vụ sau khi bắt đầu shutdown không, có tác vụ định kỳ tự lên lịch lại không và các tác vụ đang chờ có giữ buffer hoặc channel không.

Một executor bị shutdown nhưng vẫn còn tác vụ chạy có thể làm quá trình dừng kéo dài. Thiết kế rõ chính sách cho từng loại tác vụ: hoàn tất, hủy, bỏ qua hay chuyển giao; mỗi nhánh phải giải phóng tài nguyên được sở hữu.

### Bước 5: Kiểm tra reference counting khi có dấu hiệu rò rỉ bộ nhớ

Bật leak detector của Netty trong môi trường phát triển hoặc kiểm thử bằng tham số JVM:

~~~shell
-Dio.netty.leakDetection.level=paranoid
~~~

Có thể cấu hình trong mã bằng **ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID)**. Mức **PARANOID** có chi phí đáng kể, vì vậy thường chỉ bật khi tái hiện lỗi hoặc chạy kiểm thử chuyên biệt. Với môi trường cần ít overhead hơn, chọn mức thấp hơn phù hợp.

Khi log có thông báo **LEAK: ByteBuf.release() was not called**, đọc allocation/access records để lần về nơi buffer được tạo và các điểm nó đi qua. Có thể gọi **touch("mô tả vị trí bàn giao")** trên buffer để bổ sung dấu vết cho leak detector.

Leak detector hỗ trợ tìm lỗi nhưng không thay thế việc rà soát quyền sở hữu. Cần kiểm tra cả các nhánh exception, queue bị loại bỏ và tác vụ bị hủy.

## 5. Mẫu dừng server có quản lý channel và EventLoopGroup

Ví dụ dưới đây dùng một group cho kết nối mới, một group xử lý I/O và một **ChannelGroup** để theo dõi listener cùng các kết nối con. Phần handler trong ví dụ là placeholder; ứng dụng thực tế thay bằng pipeline của mình.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelGroup;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.util.concurrent.TimeUnit;

public final class NettyServer implements AutoCloseable {
    private final EventLoopGroup bossGroup = new NioEventLoopGroup(1);
    private final EventLoopGroup workerGroup = new NioEventLoopGroup();

    private final ChannelGroup allChannels =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private Channel serverChannel;

    public void start(int port) throws InterruptedException {
        ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        allChannels.add(channel);
                        channel.pipeline().addLast(
                                new ChannelInboundHandlerAdapter()
                        );
                    }
                });

        serverChannel = bootstrap.bind(port).sync().channel();
        allChannels.add(serverChannel);
    }

    public void awaitClose() throws InterruptedException {
        if (serverChannel != null) {
            serverChannel.closeFuture().sync();
        }
    }

    @Override
    public void close() {
        // Ngừng nhận kết nối mới trước.
        if (serverChannel != null) {
            serverChannel.close().syncUninterruptibly();
        }

        // Đóng listener và tất cả channel con đã được theo dõi.
        allChannels.close().awaitUninterruptibly();

        // Dừng các event loop sau khi channel đã được đóng.
        workerGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                .syncUninterruptibly();
        bossGroup.shutdownGracefully(0, 5, TimeUnit.SECONDS)
                .syncUninterruptibly();
    }

    public static void main(String[] args) throws InterruptedException {
        NettyServer server = new NettyServer();
        try {
            server.start(8080);
            server.awaitClose();
        } finally {
            // Vẫn chạy nếu start hoặc awaitClose phát sinh lỗi.
            server.close();
        }
    }
}
~~~

Các điểm cần chú ý:

1. **serverChannel.close()** ngừng listener để không nhận thêm kết nối.
2. **ChannelGroup** đóng cả listener và các channel con đã được thêm vào group. Gọi đóng listener hai lần là an toàn trong luồng lifecycle này.
3. Chỉ sau khi đóng channel mới yêu cầu các group dừng. **shutdownGracefully()** trả về future; **syncUninterruptibly()** trong ví dụ chờ future hoàn tất trên thread quản lý ứng dụng.
4. Nếu **start()** thất bại sau khi các group được tạo, **finally** vẫn gọi **close()** để thu hồi chúng.
5. Không gọi **close()** theo cách chờ đồng bộ từ một handler đang chạy trên event loop. Hãy chuyển yêu cầu dừng sang thread quản lý lifecycle hoặc điều phối bất đồng bộ.

Các ứng dụng có nhiều loại tài nguyên hơn cần bổ sung chúng vào quy trình đóng: executor nghiệp vụ, timer, client Netty dùng outbound, resolver hoặc các dịch vụ nền khác. Đừng giả định việc dừng một **EventLoopGroup** sẽ tự dừng những thành phần không thuộc group đó.

## 6. Quản lý quyền sở hữu ByteBuf

Reference counting là hợp đồng bàn giao tài nguyên giữa các handler. Hãy xác định rõ handler nào đang sở hữu reference và thời điểm quyền sở hữu được chuyển đi.

### 6.1. Xử lý hoặc chuyển tiếp trong ChannelInboundHandlerAdapter

Nếu handler tiêu thụ message, giải phóng message trong **finally**. Nếu chuyển tiếp message, chuyển quyền sở hữu cho handler tiếp theo và không release thêm tại handler hiện tại.

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldConsume(msg)) {
        try {
            process(msg);
        } finally {
            ReferenceCountUtil.release(msg);
        }
    } else {
        // Handler tiếp theo nhận quyền sở hữu message.
        ctx.fireChannelRead(msg);
    }
}
~~~

Đoạn mã giả định **shouldConsume()** và **process()** không chuyển message đi nơi khác. Ví dụ dùng **ReferenceCountUtil** trong package **io.netty.util**. Nếu **process()** giữ message để xử lý bất đồng bộ, phải **retain()** trước khi trả khỏi handler và release reference đã giữ khi công việc kết thúc.

### 6.2. Chú ý cơ chế auto-release của SimpleChannelInboundHandler

**SimpleChannelInboundHandler** mặc định tự release message được handler chấp nhận sau khi **channelRead0()** kết thúc. Vì vậy:

- Nếu chỉ đọc và xử lý message đồng bộ trong **channelRead0()**, thường không cần release thủ công.
- Nếu chuyển tiếp message sang handler kế tiếp, cần giữ thêm reference trước khi chuyển, ví dụ **ctx.fireChannelRead(ReferenceCountUtil.retain(msg))**.
- Nếu đưa message sang executor khác, cần giữ reference cho tác vụ bất đồng bộ và giải phóng reference đó trong **finally** của tác vụ.

Không áp dụng cùng một quy tắc release cho mọi loại handler. Đọc đúng hợp đồng ownership của lớp handler đang dùng.

### 6.3. Giữ buffer khi chuyển sang executor

Ví dụ sau dành cho một handler kế thừa **SimpleChannelInboundHandler** với kiểu message là **ByteBuf**. Handler giữ một duplicate có reference riêng để executor sử dụng sau khi **channelRead0()** kết thúc. Reference được giải phóng cả khi executor từ chối tác vụ. Đoạn phương thức giả định lớp đã khai báo **businessExecutor**, phương thức **process(ByteBuf)** và import **java.util.concurrent.RejectedExecutionException**.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        ByteBuf msg
) {
    ByteBuf retained = msg.retainedDuplicate();

    try {
        businessExecutor.execute(() -> {
            try {
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException ex) {
        // Tác vụ chưa được nhận nên handler vẫn phải release reference.
        retained.release();
        throw ex;
    }
}
~~~

Ví dụ giả định executor nhận tác vụ thì sẽ thực thi tác vụ đó. Nếu ứng dụng có cơ chế hủy hoặc loại bỏ các tác vụ đã xếp hàng, cơ chế đó cũng phải giải phóng buffer mà tác vụ đang sở hữu. Khi dừng executor, cần xử lý các tác vụ bị trả về từ **shutdownNow()** hoặc các queue do ứng dụng tự quản lý.

Với outbound message, khi gọi **write()** hoặc **writeAndFlush()**, quyền sở hữu message được chuyển vào outbound pipeline. Không release cùng reference đó lần nữa sau khi đã bàn giao. Nếu cần giữ buffer để sử dụng tiếp, hãy tạo thêm reference bằng **retain()** hoặc một biến thể phù hợp và chịu trách nhiệm release reference bổ sung.

## 7. Kiểm tra thứ tự shutdown

Một quy trình dừng dịch vụ có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A["Nhận yêu cầu dừng"] --> B["Ngừng nhận kết nối mới"]
    B --> C["Đóng server channel"]
    C --> D["Đóng channel con đang hoạt động"]
    D --> E["Ngừng nhận tác vụ nghiệp vụ mới"]
    E --> F["Hoàn tất hoặc hủy tác vụ đang chờ"]
    F --> G["Dừng timer và executor riêng"]
    G --> H["shutdownGracefully các EventLoopGroup"]
    H --> I["Chờ termination future"]
    I --> J["Xác nhận tài nguyên đã kết thúc"]
~~~

Thứ tự có thể thay đổi theo kiến trúc, nhưng phải bảo đảm không còn thành phần tạo thêm công việc hoặc channel mới sau khi giai đoạn đóng tương ứng đã bắt đầu. Nếu ứng dụng cần graceful drain, hãy đặt thời hạn cho giai đoạn chờ request đang xử lý; hết thời hạn thì áp dụng chính sách đóng hoặc hủy đã định nghĩa.

## 8. Những cách xử lý dễ làm sự cố nặng hơn

- Không dùng **System.exit()** để che việc thiếu shutdown. Cách này bỏ qua việc đóng kết nối, flush dữ liệu và hoàn tất tác vụ theo đúng hợp đồng.
- Không dùng **Thread.stop()** để ép event loop kết thúc. Có thể để lại trạng thái dữ liệu không nhất quán và tài nguyên chưa giải phóng.
- Không chờ đồng bộ trên event loop. Điều đó có thể tự tạo deadlock hoặc làm các thao tác đóng không được xử lý.
- Không gọi **release()** theo cảm tính. Release quá ít gây rò rỉ; release quá nhiều có thể gây **IllegalReferenceCountException** hoặc lỗi truy cập buffer đã giải phóng.
- Không bỏ qua nhánh exception, timeout, executor từ chối tác vụ hoặc tác vụ bị hủy. Đây thường là những nhánh làm thất lạc reference.
- Không tạo tài nguyên có vòng đời dài ở một nơi nhưng không lưu lại tham chiếu để đóng khi dịch vụ dừng.

## 9. Checklist xác nhận đã xử lý

Trước khi kết luận sự cố đã được sửa, kiểm tra:

- [ ] Luồng shutdown thực sự được gọi cả khi khởi động thất bại.
- [ ] Server channel đã đóng và không nhận kết nối mới.
- [ ] Các channel con đã đóng hoặc được xử lý theo chính sách drain.
- [ ] Mọi **EventLoopGroup** do ứng dụng tạo đều đã gọi **shutdownGracefully()**.
- [ ] Termination future của từng group đã hoàn tất.
- [ ] Executor, scheduler và timer riêng đã dừng; tác vụ bị hủy không giữ lại buffer.
- [ ] Không có thao tác blocking hoặc chờ đồng bộ trên event loop.
- [ ] Các nhánh xử lý **ByteBuf** có ownership rõ ràng và release đúng số reference.
- [ ] Leak detector không còn báo leak trong kịch bản tái hiện.
- [ ] Thread dump sau shutdown không còn thread do dịch vụ sở hữu đang giữ JVM sống.

Một lần chạy thành công chưa đủ để loại trừ lỗi vòng đời. Nên lặp lại kịch bản start/stop nhiều lần, gồm cả trường hợp bind thất bại, client ngắt kết nối đột ngột, executor từ chối tác vụ và shutdown khi vẫn còn request đang xử lý.

## 10. Kết luận

Khi tiến trình Netty không dừng, hãy xác định thread hoặc tài nguyên nào còn hoạt động bằng thread dump và trạng thái channel/group. Sau đó kiểm tra thứ tự đóng listener, channel con, executor, timer và **EventLoopGroup**. Nếu bộ nhớ tăng, kiểm tra riêng ownership và reference count của **ByteBuf**. Một quy trình shutdown có chủ sở hữu rõ ràng, có thứ tự và có bước chờ termination sẽ giúp dịch vụ kết thúc ổn định, đồng thời giảm nguy cơ rò rỉ bộ nhớ và tài nguyên mạng.

