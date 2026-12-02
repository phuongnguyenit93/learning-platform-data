# Giới hạn bộ nhớ theo tải đồng thời thay vì chỉ theo từng kết nối

> **Chương:** Cấp phát bộ nhớ  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Thiết kế ngân sách bộ nhớ cho **toàn tiến trình** khi nhiều Channel hoạt động cùng lúc, kết hợp giới hạn mỗi kết nối với admission control, backpressure và quản lý tài nguyên bất đồng bộ.

Một server Netty có thể hoạt động ổn khi kiểm thử một client, nhưng hết bộ nhớ khi số kết nối và số request đồng thời tăng. Nguyên nhân là giới hạn kiểu **“mỗi request tối đa 64 KiB”** hoặc **“mỗi kết nối giữ tối đa 256 KiB”** chỉ bảo vệ **một đơn vị**, không giới hạn **tổng lượng dữ liệu đang sống**. Nếu có 20.000 kết nối, mỗi kết nối giữ 64 KiB thì riêng phần đó đã xấp xỉ **1,22 GiB**, chưa tính Channel, pipeline, bộ nhớ pooled, TLS, hàng đợi task và outbound buffer.

Bài học này thuộc **RUNTIME_NETWORK_ENGINE_NETTY**: xây dựng client/server mạng bất đồng bộ với EventLoop, Channel, pipeline handler, codec và TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Vấn đề cốt lõi không phải chỉ chọn heap/direct allocator, mà là **mọi bytes được giữ trong bao lâu, có bao nhiêu chủ thể cùng giữ chúng, và điều gì xảy ra khi hệ thống đầy**.

**Sau bài học, bạn có thể:**

1. Ước lượng memory footprint từ số kết nối, số request in-flight, payload, queue và thời gian xử lý.
2. Phân biệt **frame-size limit, per-Channel limit và global memory budget**; hiểu vì sao cả ba đều cần.
3. Áp dụng **reservation/lease có release đúng một lần** khi nhận request và bàn giao sang worker/outbound pipeline.
4. Thiết kế chính sách khi hết ngân sách: từ chối, giảm tốc, pause read, timeout hoặc đóng Channel.
5. Tìm vùng bộ nhớ không được tính trong ứng dụng: decoder cumulation, TLS, allocator pool, native transport và queue riêng.
6. Kiểm thử concurrency, backpressure, memory leak và điều kiện shutdown với Netty/EmbeddedChannel.

## 1. Bộ nhớ của server Netty không chỉ là một ByteBuf cho một request

Trong một hệ thống bất đồng bộ, cùng lúc có thể tồn tại nhiều nhóm tài nguyên:

| Thành phần | Ví dụ giữ bộ nhớ | Yếu tố làm tăng |
| --- | --- | --- |
| **Channel và ChannelPipeline** | Channel state, handler instances, attributes, pending events | Số kết nối đang mở |
| **Socket / kernel TCP buffer** | Send/receive buffer, network backlog | Số socket và trạng thái mạng |
| **Decoder cumulation** | ByteBuf chứa mảnh frame chưa đủ | Số kết nối đọc dở dang, client gửi chậm |
| **Payload đang xử lý** | ByteBuf, byte[], DTO, String | Số request in-flight × kích thước |
| **Queue executor** | Runnable giữ request/ByteBuf/closure | Tốc độ nhận vượt tốc độ xử lý |
| **Outbound buffer** | ByteBuf chưa ghi xong tới peer | Peer đọc chậm, tốc độ tạo response |
| **TLS** | Handshake state, encrypted/plaintext buffers | Số phiên TLS và trạng thái handshake |
| **Allocator pooled** | Arena, chunk/page, thread cache, vùng direct còn giữ để tái sử dụng | Kiểu allocator, số thread, tải cao nhất |
| **Native/runtime overhead** | Thread stack, JNI/native allocation, JVM metaspace và GC | Cấu hình tiến trình và tài nguyên phụ trợ |

Do đó không nên lấy **heap used** làm toàn bộ memory footprint. Một ứng dụng có thể còn heap trống nhưng bị giới hạn bởi **direct/native memory**, giới hạn cgroup/container hoặc tài nguyên socket. Ngược lại, tăng giới hạn direct memory không giải quyết được một hàng đợi Runnable/byte[] trên Java heap không giới hạn.

**Giới hạn frame** như **LengthFieldBasedFrameDecoder(maxFrameLength, ...)** chỉ khống chế kích thước **một frame**. Nó không chặn hàng chục nghìn Channel, mỗi Channel tích lũy một frame gần mức tối đa.

## 2. Tư duy toán học: tổng theo số lượng đồng thời

Một cách ước lượng sơ bộ ở thời điểm t:

\[
M_{\text{total}}(t)
\approx M_{\text{base}} + M_{\text{channels}}(t)
+ M_{\text{inbound}}(t) + M_{\text{processing}}(t)
+ M_{\text{outbound}}(t) + M_{\text{other}}(t)
\]

Trong đó:

- **M_base** gồm runtime/JVM và các pool đã khởi tạo.
- **M_channels** tăng chủ yếu theo số kết nối.
- **M_inbound** gồm dữ liệu đọc được nhưng chưa tạo xong frame, buffer trong decoder và các message đã giải mã nhưng chưa được nhận xử lý.
- **M_processing** gồm dữ liệu trong worker queue, task đang chạy, payload copy/retained và metadata đi kèm.
- **M_outbound** gồm dữ liệu đã tạo nhưng chưa được peer tiêu thụ đủ nhanh.
- **M_other** gồm TLS/native resources, bộ nhớ cached/pool và các thành phần ứng dụng khác.

Ở cấp request, nếu có **C** kết nối, mỗi kết nối tối đa **R** request đồng thời và mỗi request có footprint **S**, thì phần dữ liệu in-flight có thể lên đến:

\[
M_{\text{inflight}} \le C \times R \times S
\]

Đây là **giới hạn theo mô hình**, không phải giới hạn RSS vật lý: nếu các biến C/R không thực sự bị giới hạn hoặc S chưa tính đủ các bản copy và đối tượng phụ, số ước lượng chưa có hiệu lực.

### Ví dụ 1: con số nhỏ nhân với concurrency lớn

| Thông số | Giá trị |
| --- | ---: |
| Số Channel đồng thời | 20.000 |
| Payload retained mỗi Channel | 64 KiB |
| Tổng payload tối thiểu | 20.000 × 64 KiB = **1.250 MiB ≈ 1,22 GiB** |
| Decoder/TLS/queue/outbound/kernel | **Chưa tính** |

Ngay cả khi mỗi Channel tuân thủ giới hạn 64 KiB, tổng bộ nhớ vẫn có thể vượt ngân sách máy chủ.

### Ví dụ 2: kết nối không tăng nhưng queue tăng

Giả sử có **1.000 Channel**, mỗi Channel có thể giữ **8 request đang chờ worker**, mỗi payload 32 KiB. Phần payload riêng hàng đợi đã có thể đạt:

\[
1000 \times 8 \times 32\ \mathrm{KiB} = 250\ \mathrm{MiB}.
\]

Nếu mỗi request còn có bản copy heap và ByteBuf outbound đồng thời, footprint tức thời có thể lớn hơn đáng kể. **Thread pool chỉ có bốn worker không có nghĩa chỉ bốn request đang chiếm RAM**: hàng trăm hoặc hàng nghìn Runnable trong queue vẫn đang giữ dữ liệu.

### Ví dụ 3: Little's Law để nhìn tải đang sống

Theo quan hệ gần đúng của Little's Law trong trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó **L** là số công việc đồng thời đang tồn tại, **λ** là số request đến mỗi giây được hệ thống chấp nhận và **W** là thời gian trung bình mỗi request tồn tại trong hệ thống.

Nếu xử lý **2.000 request/s** và mỗi request ở lại trung bình **0,25 s**, số in-flight trung bình vào khoảng **500**. Nếu do downstream chậm, W tăng lên **2 s** trong khi đầu vào chưa được điều tiết, in-flight trung bình có thể tăng lên khoảng **4.000**. Đó là lý do **timeout, concurrency limit và tốc độ đọc** ảnh hưởng trực tiếp đến memory.

**Giả định:** Công thức mang tính định hướng cho hệ thống gần trạng thái ổn định; burst và phân phối tail latency có thể làm peak lớn hơn trung bình. Hãy thiết kế theo **peak hợp lý và headroom**, không chỉ theo W trung bình.

## 3. Ba lớp giới hạn phải bổ sung cho nhau

### Lớp A — giới hạn một message/frame

- Giới hạn độ dài frame trong decoder.
- Validate length prefix, tránh số âm, overflow, frame vượt ngưỡng.
- Giới hạn độ lớn String/JSON/DTO sau giải mã; kích thước sau giải nén có thể lớn hơn dữ liệu nén.
- Chặn payload bất thường **trước** khi tạo thêm nhiều bản copy hoặc đối tượng.

Ví dụ với length field dài 4 byte, không dấu theo quy ước ứng dụng:

~~~java
// Frame gồm [4 byte length][N byte payload].
// Netty LengthFieldBasedFrameDecoder, Netty 4.1.x.
int maxBodyBytes = 64 * 1024;
pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    maxBodyBytes + 4, 0, 4, 0, 4));
~~~

Điều này giới hạn kích thước một frame hoàn chỉnh, **không** giới hạn số Channel đang tích lũy frame dở dang.

### Lớp B — giới hạn mỗi Channel

- Tối đa N request in-flight trên một Channel.
- Tối đa X bytes pending cho một Channel.
- Đóng hoặc tạm dừng đọc đối với client gửi quá chậm.
- Giới hạn kết nối mới và số Channel active; các kênh TLS có chi phí nền khác TCP thuần.

Per-Channel limit ngăn một client chiếm hết phần dữ liệu ứng dụng, nhưng nếu chỉ có giới hạn này, nhiều Channel vẫn cộng dồn thành quá tải.

### Lớp C — ngân sách toàn tiến trình / toàn service

- Một đồng hồ chung (global counter/semaphore theo byte) cho tất cả Channel cùng sử dụng.
- Mỗi lần nhận thêm công việc phải **reserve trước khi copy, retain hoặc enqueue**.
- Nếu hết quota, không tạo thêm tác vụ không kiểm soát: từ chối/đóng Channel hoặc điều tiết inbound.
- Trả lại reservation **đúng một lần**, sau thời điểm dữ liệu đã không còn bị giữ bởi đường xử lý đó.

~~~mermaid
flowchart TD
    A["Nhiều Channel gửi request"] --> B{"Đủ frame và hợp lệ?"}
    B -- "Không" --> X["Từ chối / đóng theo protocol"]
    B -- "Có" --> C{"Per-Channel budget còn?"}
    C -- "Không" --> P["Backpressure / từ chối"]
    C -- "Có" --> D{"Global byte budget còn?"}
    D -- "Không" --> P
    D -- "Có" --> E["Acquire lease"]
    E --> F["Copy/retain + enqueue công việc"]
    F --> G["Xử lý rồi gửi response"]
    G --> H["Write Future hoàn tất / Channel đóng"]
    H --> I["Release lease đúng một lần"]
~~~

**Tại sao cần cả per-Channel và global?** Chỉ global limit có thể để một client chiếm hầu hết quota. Chỉ per-Channel limit có thể bị vượt tổng khi số client tăng. Kết hợp cả hai tạo sự công bằng tương đối và giới hạn tổng phần dữ liệu được quản lý.

## 4. Ngân sách theo byte khác giới hạn số task

**Queue 100 Runnable** không đồng nghĩa 100 đơn vị bộ nhớ. Một task có thể giữ 1 KiB, task khác giữ 1 MiB, hoặc một Runnable giữ nhiều ByteBuf/DTO/bản copy. Chỉ đếm số task có thể che khuất mức bộ nhớ thực tế.

| Loại limit | Đơn vị | Bảo vệ |
| --- | --- | --- |
| **maxFrameLength** | Byte trong một frame | Không nhận message đơn lẻ quá lớn |
| **maxConnections** | Channel/socket | Giới hạn overhead nền trên kết nối |
| **maxInflightRequests/channel** | Request | Giới hạn công việc đồng thời mỗi client |
| **maxPendingTasks** | Runnable | Không tích lũy vô hạn task trong executor |
| **globalInflightBytes** | Byte ước lượng | Giới hạn tổng dữ liệu sống do ứng dụng kiểm soát |
| **write buffer watermarks** | Byte pending outbound của Channel | Tín hiệu netty Channel.isWritable |
| **timeouts / deadlines** | Thời gian | Buộc công việc treo kết thúc và trả quota |

**Một hệ thống ổn định thường cần nhiều limit cùng lúc.** Queue có độ dài giới hạn giúp bảo vệ overhead theo số task; byte budget bảo vệ payload; deadline ngăn một task giữ reservation mãi. Còn giới hạn kết nối/TLS/decoder xử lý các vùng bộ nhớ nằm ngoài nhóm task đã được admission.

### Dành headroom trước khi chấp nhận tải

Nếu container có giới hạn RAM **1 GiB**, không nên cấp đủ cả 1 GiB cho payload Netty. Cần trừ JVM heap, metaspace, stack, direct allocator pool, TLS, native/kernel, monitoring và biên an toàn trước khi chọn quota ứng dụng.

Một sơ đồ ngân sách minh họa (các con số chỉ là giả định, **không** phải cấu hình mặc định):

~~~text
Giới hạn bộ nhớ của workload:             1024 MiB
- Heap + metadata/runtime + thread stack:  400 MiB
- Native/direct pooled/TLS/các đệm khác:   320 MiB
- Headroom burst/GC/fragmentation:         144 MiB
----------------------------------------------------
Ngân sách dữ liệu app in-flight:           160 MiB
~~~

Đây là **phép phân bổ thiết kế**. Trong thực tế, các hạng mục có thể chồng lấp về mặt metric (ví dụ heap chứa byte[] của in-flight) nên **không cộng cùng một byte hai lần** khi lập dashboard RSS. Điều cần làm là xác định phần ngân sách dành cho app và những phần còn lại được quan sát riêng; không tuyên bố đây là một công thức RSS chính xác.

## 5. Định nghĩa “bytes phải giữ” theo toàn bộ vòng đời yêu cầu

Một request không chỉ chiếm bộ nhớ khi vừa được decoder trả về. Nó có thể lần lượt hoặc đồng thời trải qua:

~~~text
Socket/decoder ByteBuf
         |
         +--> byte[] copy để gửi vào worker queue
                    |
                    +--> task đang chạy/DTO/tạm cấp phát
                              |
                              +--> outbound response
                                         |
                                         +--> ByteBuf đến khi write hoàn tất
~~~

Nếu muốn admission dựa trên bộ nhớ, cần ước lượng **peak occupancy** của một request thay vì chỉ tính **readableBytes()** ở một thời điểm.

Ví dụ payload 64 KiB:
- **64 KiB** inbound frame đang sống ở callback.
- **64 KiB** bản copy heap còn sống trong task.
- **64 KiB** dữ liệu outbound có thể tạm được tạo.
- **Đối tượng phụ** như Runnable, promise, map entry, metadata và overhead allocator.

Một cách thiết kế thận trọng cho ví dụ học tập là **reserve 3 × payloadBytes + 1 KiB** mỗi request, giữ lease từ lúc admission tới khi write Future hoàn tất hoặc đường lỗi được dọn. Đây là **ước lượng bảo thủ cho phạm vi được mô tả**, không phải số byte RAM thực tế của mọi Netty/TLS/allocator. Nếu codec nén/giải nén, TLS, object graph hay batching có thể làm peak cao hơn, phải tăng hệ số/đo riêng hoặc áp dụng limit bổ sung.

Không release lease khi **worker chỉ vừa dequeue** nếu dữ liệu của task vẫn được giữ ở outbound buffer. Ngược lại, cũng không giữ quota vĩnh viễn chỉ vì ChannelFuture không có timeout/cleanup khi Channel đóng.

### Bàn giao ownership và trả quota là hai việc liên quan nhưng không đồng nhất

- **Reference counting** trả quyền dùng ByteBuf và giải phóng backing memory khi reference cuối kết thúc.
- **Byte budget** trả **quyền chiếm một phần quota ứng dụng** khi phần công việc tương ứng không còn giữ dữ liệu đã tính.
- Một **byte[]** không có refCnt nhưng vẫn chiếm heap; do đó vẫn cần quota dù không có lệnh release().
- Một **retainedSlice** chỉ dài 1 KiB vẫn có thể giữ một backing chunk/buffer lớn; nếu cần snapshot nhỏ sống lâu, **copy()** có thể giảm retention thực tế.

Hãy coi reservation như một **lease phải đóng** theo mọi đường thành công, thất bại, timeout, shutdown và từ chối tải.

## 6. Một ByteBudget toàn cục và Lease trả quota đúng một lần

**Mẫu admission control**: mỗi request hợp lệ muốn được gửi vào worker phải lấy được một **Lease**. Lease đại diện cho số byte ước lượng mà request có thể giữ tới khi kết thúc. Nếu chưa lấy được lease, **không copy payload**, không retain thêm ByteBuf, không enqueue. Khi hoàn tất hoặc thất bại, owner đóng lease đúng một lần.

Để dùng giữa nhiều EventLoop, bộ đếm toàn cục phải thread-safe. **AtomicLong + compareAndSet** cho phép nhiều luồng đặt reservation mà không làm vượt trần; một phép kiểm tra **globalUsed.get() + charge <= limit** riêng rẽ trước **addAndGet** là sai vì có race.

~~~text
GlobalBudget = 32 MiB
  |
  +-- Channel A: in-flight leases
  +-- Channel B: in-flight leases
  +-- Channel C: in-flight leases
  +-- ...
  |
  +-- totalReserved <= 32 MiB

Mỗi Channel còn có channelReserved <= 512 KiB
~~~

### Vì sao không dùng check-then-increment thông thường?

Giả sử còn 1 MiB quota, hai EventLoop đồng thời nhận request cần 768 KiB:

~~~text
Thread A đọc còn 1 MiB -> "đủ"
Thread B đọc còn 1 MiB -> "đủ"
Thread A +768 KiB
Thread B +768 KiB
Tổng tăng 1,5 MiB > quota còn lại 1 MiB
~~~

**Compare-and-set** đặt kiểm tra và cập nhật trong một vòng lặp cạnh tranh, nên chỉ một request lấy được phần quota nếu request còn lại làm vượt trần.

### Thuật toán ByteBudget

Đoạn dưới là phần đầu của class Java đầy đủ trong mục 7. Các nguyên tắc quan trọng:

~~~java
static boolean tryCharge(AtomicLong used, long limit, long charge) {
    if (charge < 0 || charge > limit) return false;

    while (true) {
        long current = used.get();
        // Tránh cả overflow khi tính current + charge.
        if (current > limit - charge) return false;
        if (used.compareAndSet(current, current + charge)) {
            return true;
        }
    }
}
~~~

Mỗi request thử reserve **perChannel** trước rồi **global**:

- Nếu perChannel thất bại: từ chối, không tăng counter nào.
- Nếu perChannel thành công nhưng global thất bại: **hoàn lại perChannel** ngay, không tạo lease.
- Nếu cả hai thành công: tạo lease chứa **charge** và hai counter.
- **Lease.close()** dùng **AtomicBoolean.compareAndSet(false, true)** để mọi nhánh callback đều có thể cố cleanup mà chỉ một nhánh trừ counter thật sự.

**Không giảm counter ở channelInactive một cách mù quáng.** Khi Channel đóng, task đã được worker chấp nhận có thể vẫn đang giữ **byte[]** hoặc retained ByteBuf. Nếu đặt local/global count về 0 ngay khi socket đóng, hệ thống có thể nhận thêm request mới trong khi bộ nhớ request cũ chưa được trả. **Lease thuộc request**, được release khi đường xử lý request kết thúc; Channel đóng chỉ khởi phát hủy/cleanup những request liên quan.

## 7. Ví dụ Java Netty TCP: ngân sách byte toàn service + worker queue hữu hạn

Server dưới đây dùng Netty **4.1.x**, giao thức **TCP frame có length prefix 4 byte** và phản hồi echo. Nó áp dụng đồng thời:

- **MAX_BODY = 64 KiB** cho mỗi frame.
- **PER_CHANNEL_BUDGET = 512 KiB** ước lượng in-flight của mỗi Channel.
- **GLOBAL_BUDGET = 32 MiB** ước lượng in-flight cho tất cả Channel.
- **ThreadPoolExecutor: 4 worker + queue tối đa 128 task**, từ chối khi đầy.
- **Lease bao phủ từ lúc copy input tới khi write Future kết thúc**.
- **SimpleChannelInboundHandler<ByteBuf> autoRelease frame inbound**, trong khi byte[] copy sống theo task và outbound.

Đây là ví dụ minh họa **giới hạn phần payload/task mà ứng dụng chủ động admission**, **không** phải cam kết tổng RSS hay direct memory không thể vượt 32 MiB. Decoder cumulation, socket/TLS, pool và các tài nguyên khác phải được bảo vệ riêng, sẽ phân tích ở mục 8–11.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.bytes.ByteArrayEncoder;
import io.netty.util.concurrent.GlobalEventExecutor;

import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class GlobalByteBudgetEchoServer {
    static final int MAX_BODY = 64 * 1024;
    static final long GLOBAL_MAX = 32L * 1024 * 1024;
    static final long CHANNEL_MAX = 512L * 1024;

    // Chỉ bảo vệ phần dữ liệu app theo mô hình của ví dụ.
    static final class ByteBudget {
        private final long globalLimit;
        private final long channelLimit;
        private final AtomicLong globalUsed = new AtomicLong();

        ByteBudget(long globalLimit, long channelLimit) {
            if (globalLimit <= 0 || channelLimit <= 0) {
                throw new IllegalArgumentException("Budget phải dương");
            }
            this.globalLimit = globalLimit;
            this.channelLimit = channelLimit;
        }

        static boolean tryCharge(
                AtomicLong used, long limit, long charge) {
            if (charge < 0 || charge > limit) return false;

            for (;;) {
                long current = used.get();
                if (current > limit - charge) return false;
                if (used.compareAndSet(current, current + charge)) {
                    return true;
                }
            }
        }

        Lease reserve(AtomicLong channelUsed, int payloadSize) {
            if (payloadSize < 0 || payloadSize > MAX_BODY) {
                return null;
            }

            // Inbound + heap copy + outbound peak + overhead nhỏ.
            // CHỈ là ước lượng cho mô hình dữ liệu này.
            long charge = 3L * payloadSize + 1024L;

            if (!tryCharge(channelUsed, channelLimit, charge)) {
                return null;
            }
            if (!tryCharge(globalUsed, globalLimit, charge)) {
                channelUsed.addAndGet(-charge);
                return null;
            }
            return new Lease(globalUsed, channelUsed, charge);
        }

        long usedBytes() {
            return globalUsed.get();
        }
    }

    static final class Lease implements AutoCloseable {
        private final AtomicLong globalUsed;
        private final AtomicLong channelUsed;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        Lease(AtomicLong globalUsed,
              AtomicLong channelUsed, long bytes) {
            this.globalUsed = globalUsed;
            this.channelUsed = channelUsed;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                channelUsed.addAndGet(-bytes);
                globalUsed.addAndGet(-bytes);
            }
        }
    }

    static final class EchoTask implements Runnable {
        private final Channel channel;
        private final byte[] payload;
        private final Lease lease;
        private final AtomicLong checksumMetric;

        EchoTask(Channel channel, byte[] payload, Lease lease,
                 AtomicLong checksumMetric) {
            this.channel = channel;
            this.payload = payload;
            this.lease = lease;
            this.checksumMetric = checksumMetric;
        }

        // Dùng khi executor shutdownNow trả về task CHƯA bắt đầu.
        void cancelBeforeRun() {
            lease.close();
        }

        @Override
        public void run() {
            try {
                // Ví dụ thao tác CPU; worker không động tới ByteBuf
                // đang do Netty EventLoop quản lý.
                long checksum = 0;
                for (byte value : payload) {
                    checksum += value & 0xff;
                }
                checksumMetric.addAndGet(checksum);

                // Trả đường ghi về EventLoop gắn với Channel.
                channel.eventLoop().execute(() -> {
                    if (!channel.isActive()) {
                        lease.close();
                        return;
                    }
                    try {
                        // ByteArrayEncoder ở phía trước handler biến
                        // byte[] thành ByteBuf, rồi prepender gắn length.
                        channel.writeAndFlush(payload)
                               .addListener((ChannelFutureListener) future -> {
                                   lease.close();
                                   if (!future.isSuccess()) {
                                       future.channel().close();
                                   }
                               });
                    } catch (RuntimeException | Error failure) {
                        lease.close();
                        channel.close();
                        throw failure;
                    }
                });
            } catch (RuntimeException | Error failure) {
                // Bao cả trường hợp EventLoop từ chối task
                // khi tiến trình đang shutdown.
                lease.close();
                channel.close();
                throw failure;
            }
        }
    }

    static final class AdmissionHandler
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final ByteBudget budget;
        private final ThreadPoolExecutor workers;
        private final AtomicLong checksumMetric;
        private final AtomicLong channelUsed = new AtomicLong();

        AdmissionHandler(ByteBudget budget, ThreadPoolExecutor workers,
                         AtomicLong checksumMetric) {
            this.budget = budget;
            this.workers = workers;
            this.checksumMetric = checksumMetric;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ByteBuf frame) {
            int length = frame.readableBytes();
            Lease lease = budget.reserve(channelUsed, length);

            if (lease == null) {
                // Policy minh họa: từ chối bằng cách đóng Channel.
                // Bản thân inbound frame vẫn được autoRelease.
                ctx.close();
                return;
            }

            final byte[] copy;
            try {
                copy = new byte[length];
                frame.getBytes(frame.readerIndex(), copy);
            } catch (RuntimeException | Error failure) {
                lease.close();
                throw failure;
            }

            EchoTask task = new EchoTask(
                ctx.channel(), copy, lease, checksumMetric);
            try {
                workers.execute(task);
                // Task đã nhận ownership của lease.
            } catch (RejectedExecutionException rejected) {
                // Queue đầy hoặc executor đang shutdown.
                // Task chưa chạy nên caller vẫn phải trả quota.
                task.cancelBeforeRun();
                ctx.close();
            }

            // SimpleChannelInboundHandler sẽ autoRelease frame inbound.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Inbound error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ByteBudget budget = new ByteBudget(GLOBAL_MAX, CHANNEL_MAX);
        AtomicLong checksumMetric = new AtomicLong();

        ThreadPoolExecutor workers = new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(128),
            new ThreadPoolExecutor.AbortPolicy());

        EventLoopGroup boss = null;
        EventLoopGroup io = null;
        Channel listening = null;
        ChannelGroup children =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

        try {
            boss = new NioEventLoopGroup(1);
            io = new NioEventLoopGroup();

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        children.add(child);
                        child.pipeline()
                            .addLast("frame", new LengthFieldBasedFrameDecoder(
                                MAX_BODY + 4, 0, 4, 0, 4))
                            .addLast("prefix", new LengthFieldPrepender(4))
                            .addLast("encode", new ByteArrayEncoder())
                            .addLast("admission", new AdmissionHandler(
                                budget, workers, checksumMetric));
                    }
                });

            ChannelFuture bind =
                bootstrap.bind("127.0.0.1", 9000);
            listening = bind.channel();
            bind.sync(); // Chỉ chờ trên main, không trong EventLoop.

            System.out.println("Listening on 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            // Ngừng nhận thêm kết nối và đóng các Channel con.
            if (listening != null) {
                listening.close().syncUninterruptibly();
            }
            children.close().awaitUninterruptibly(5, TimeUnit.SECONDS);

            // Dừng nhận task mới; các task đang chạy vẫn phải
            // trả lease khi xong hoặc khi nhận kết quả Channel đóng.
            workers.shutdown();
            try {
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    cancelQueued(workers.shutdownNow());
                    workers.awaitTermination(5, TimeUnit.SECONDS);
                }
            } catch (InterruptedException interrupted) {
                cancelQueued(workers.shutdownNow());
                Thread.currentThread().interrupt();
            }

            if (io != null) {
                io.shutdownGracefully().syncUninterruptibly();
            }
            if (boss != null) {
                boss.shutdownGracefully().syncUninterruptibly();
            }

            System.out.println(
                "Estimated in-flight bytes remaining="
                    + budget.usedBytes());
        }
    }

    private static void cancelQueued(List<Runnable> abandoned) {
        for (Runnable runnable : abandoned) {
            if (runnable instanceof EchoTask) {
                ((EchoTask) runnable).cancelBeforeRun();
            }
        }
    }
}
~~~

### Đường dữ liệu chính của ví dụ

~~~mermaid
sequenceDiagram
    participant C as TCP Client
    participant IO as Netty EventLoop
    participant B as Global ByteBudget
    participant W as Bounded Worker Pool
    C->>IO: [length][payload]
    IO->>IO: FrameDecoder đủ một frame?
    IO->>B: reserve(3 × size + overhead)
    alt Không còn quota
        B-->>IO: reject
        IO-->>C: close Channel
    else Có quota
        B-->>IO: Lease
        IO->>W: byte[] copy + EchoTask(Lease)
        Note over IO: ByteBuf frame được autoRelease
        W->>W: xử lý/đo checksum
        W->>IO: schedule response
        IO-->>C: LengthFieldPrepender + ByteArrayEncoder
        IO->>B: release Lease khi Future hoàn tất
    end
~~~

### Vì sao ví dụ này khống chế được tổng request đã admission?

- **Không được vào worker nếu chưa có cả global lease và local lease.**
- **ByteBudget.tryCharge** sử dụng CAS, không cho nhiều EventLoop cùng vượt giới hạn bằng một race.
- Queue worker tối đa **128 task**, không âm thầm tích lũy Runnable vô hạn.
- **ByteBuf inbound** được SimpleChannelInboundHandler tự release, còn payload **byte[]** được giữ trong Runnable rồi outbound operation.
- **Lease.close** có guard idempotent, tránh trừ counter hai lần khi có failure/race.
- Task bị executor từ chối được trả lease ngay. Task chưa chạy bị shutdownNow bỏ khỏi queue cũng có đường trả lease.
- Với task đang chạy, lease còn được giữ cho tới khi kết quả write hoàn tất, hoặc đường close/rejection đã được xử lý.

**Giới hạn quan trọng của demo:** Phần byte budget là **ước lượng dữ liệu của những frame đã được admission**. Nó không đo/chặn riêng phần ByteBuf đang tích lũy trong decoder **trước** khi tạo frame; không bảo đảm mọi outbound ByteBuf/pool được giải phóng tại đúng thời điểm counter giảm; và không cấp quota cho overhead của mỗi socket, TLS, socket buffers hay thread stack. Việc copy ra **byte[]** cũng có chi phí Java heap thực tế riêng; hệ số 3× là minh họa và cần hiệu chỉnh từ profiling. Đây là một lớp bảo vệ trong thiết kế tổng thể, **không phải giới hạn RSS cứng**.

### Đừng áp dụng shutdown mẫu mà quên giám sát pending leases

Trong vận hành thật, cần quan sát bộ đếm lease còn sống sau khi đóng kết nối. Nếu task không thể hoàn tất (ví dụ worker bị treo hoặc executor ngừng quá sớm), trạng thái còn lease phải hiện trong metrics/log. Với quy trình shutdown có deadline, có thể cần lifecycle manager theo dõi/cancel tất cả task đã nhận, không chỉ những task còn nằm trong queue. Ví dụ dùng **AtomicBoolean** đảm bảo một task bị hoàn tất/hủy cạnh tranh không trả lease hai lần, nhưng **không** tự làm task đang chạy dừng hoặc loại bỏ tham chiếu byte[].

Tạo **một queue nhỏ** không đủ để chặn CPU overload hoặc bùng nổ số kết nối: kết hợp thêm limit request rate, connection count và quy tắc đóng/khôi phục khi hết budget.

## 8. Vùng nguy hiểm: frame chưa hoàn chỉnh không đi qua AdmissionHandler

Trong ví dụ, **ByteBudget.reserve(...)** được gọi **sau LengthFieldBasedFrameDecoder**, tức là khi decoder đã có đủ byte để phát một frame. Nhưng trước thời điểm đó, **ByteToMessageDecoder** có thể giữ một **cumulation ByteBuf** cho kết nối.

Giả sử attacker mở **10.000 kết nối** rồi gửi mỗi kết nối 60 KiB của một frame 64 KiB, nhưng không gửi đủ byte cuối:

~~~text
Kết nối #1      [length 65536][60 KiB đã gửi][đợi phần còn lại]
Kết nối #2      [length 65536][60 KiB đã gửi][đợi phần còn lại]
...
Kết nối #10000  [length 65536][60 KiB đã gửi][đợi phần còn lại]

AdmissionHandler: chưa thấy một frame hoàn chỉnh nào
GlobalByteBudget: có thể vẫn báo used = 0
Decoder cumulation: xấp xỉ 600.000 KiB ~= 586 MiB payload
Chưa tính capacity làm tròn, pooled allocator và các bộ nhớ khác.
~~~

Một **maxFrameLength** đúng sẽ chặn **một frame quá lớn**, nhưng không chặn **nhiều frame gần giới hạn đang dở dang**. Đó là lý do global admission đặt sau decoder chỉ bảo vệ được **nhóm request đã vượt qua decoder**, không bảo vệ được toàn bộ inbound memory.

### Các biện pháp phòng thủ bổ sung

1. **Giới hạn số kết nối/handshake đồng thời** theo cả toàn server và theo IP/nguồn nếu mô hình đe dọa yêu cầu.
2. **Đặt max frame nhỏ nhất đáp ứng use case**; không chọn 16 MiB chỉ vì có vài request hiếm lớn nếu có thể stream/chunk chúng.
3. **Deadline cho một frame dở dang:** từ khi nhận header/byte đầu tiên, bắt buộc frame hoàn tất trong thời hạn. Đây là *absolute frame deadline*, khác idle timeout.
4. **Giới hạn tốc độ đọc tối thiểu** cho những kết nối đã bắt đầu frame; ngăn kiểu mỗi vài giây gửi một byte để giữ buffer sống.
5. **Quota cho bytes trước khi decoder trả frame:** dùng một lớp ingress accounting được thiết kế ở nơi nắm các byte/chunk đó, hoặc lựa chọn parser streaming có backpressure và quota rõ ràng.
6. **Đóng kết nối vi phạm và release cumulation** qua vòng đời Channel; không giữ ByteBuf ở pending map sau khi socket đã đóng.

**ReadTimeoutHandler** có thể đóng Channel nếu **không có hoạt động đọc** trong một khoảng thời gian. Nhưng nó **không** phải giải pháp đầy đủ cho client cứ đều đặn gửi một byte trước khi timeout: kết nối đó vẫn có hoạt động đọc. Với một chính sách “frame phải hoàn tất trong 5 giây kể từ byte đầu”, cần timer/deadline riêng hoặc decoder có quản lý tiến độ đúng vòng đời.

### Quyết định cho payload rất lớn

Khi một protocol cho phép upload hàng trăm MiB, không nên gom toàn bộ vào một ByteBuf và đợi “frame hoàn chỉnh” rồi mới reserve. Nên xem xét **streaming từng chunk**, kiểm tra kích thước/tốc độ/định danh ở các bước sớm và ghi hoặc xử lý ngay khi có thể, với byte budget cho mỗi chunk và số chunk in-flight.

## 9. Backpressure: giảm tốc trước khi hết RAM

Nếu tốc độ nhận dữ liệu cao hơn tốc độ xử lý hoặc tốc độ gửi ra mạng, hàng đợi sẽ tăng. **Giới hạn bộ nhớ** phải đi kèm một chính sách **backpressure**, không chỉ là chờ đến khi JVM ném OutOfMemoryError.

Một chuỗi nhân-quả:

~~~mermaid
flowchart LR
    A["Client gửi nhanh"] --> B["Decoder phát frame"]
    B --> C["Worker xử lý chậm"]
    C --> D["Pending tasks tăng"]
    D --> E["In-flight bytes tăng"]
    E --> F{"Chạm budget?"}
    F -- "Có" --> G["Pause read / reject / close"]
    F -- "Không" --> H["Chờ và giải phóng khi xong"]
    H --> B
~~~

### Inbound: AUTO_READ và chính sách nhận thêm dữ liệu

Netty có thể dùng **channel.config().setAutoRead(false)** để tạm ngừng tự động yêu cầu đọc mới từ Channel. Đây là một công cụ để tạo backpressure tại inbound, nhưng phải dùng **có phối hợp**:

- Dừng read trên một Channel không làm các request **đã được decoder/handler nhận** biến mất; chúng vẫn chiếm budget.
- Nếu đặt **AUTO_READ=false**, ứng dụng phải có **tín hiệu và lộ trình bật lại** khi quota/worker sẵn sàng. Nếu chỉ tắt và không bật lại, Channel có thể ngừng tiến triển vô thời hạn.
- Tạm dừng đọc **không xóa dữ liệu đang chờ trong kernel TCP receive buffer** và có thể làm TCP flow control giảm tốc phía gửi dần theo thời gian.
- Khi toàn server hết quota, việc “đợi global budget giảm rồi tự bật lại từng Channel” cần thiết kế notifier/fairness; **một lệnh bật/tắt dựa trên biến global không đủ** nếu có nhiều EventLoop.
- Đặt timeout để tránh một kết nối giữ trạng thái paused vô hạn; quy tắc cụ thể phụ thuộc ứng dụng.

Ví dụ phác thảo quản lý một Channel có tín hiệu resume từ quota manager:

~~~java
// Giả sử chạy trên ctx.executor() của handler sở hữu read state.
void pauseIngress(ChannelHandlerContext ctx) {
    ctx.channel().config().setAutoRead(false);
}

void resumeIngress(ChannelHandlerContext ctx) {
    if (ctx.channel().isActive() && mayAcceptMore()) {
        ctx.channel().config().setAutoRead(true);
    }
}
~~~

**mayAcceptMore()** là chính sách kết hợp per-channel/global budget, số task và trạng thái shutdown; đây chỉ là hai phương thức minh họa. Trong thiết kế hoàn chỉnh, phải serial hóa cập nhật read state theo executor phù hợp và tránh race giữa **Channel đóng, resume signal và config**.

### Outbound: isWritable không đo queue của bạn

**Channel.isWritable()** phản ánh thông tin khả năng ghi dựa trên cấu hình và các chỉ báo của Channel, thường gắn với **ChannelOutboundBuffer** cùng ngưỡng **WriteBufferWaterMark**. Nó **không** phản ánh đầy đủ byte[] nằm trong worker queue, cache ứng dụng hoặc memory TLS nằm ngoài vùng được tính.

~~~java
// Trong ChannelInitializer hoặc bootstrap child option:
child.config().setWriteBufferWaterMark(
    new WriteBufferWaterMark(64 * 1024, 128 * 1024));
~~~

Đoạn ngắn cần import **io.netty.channel.WriteBufferWaterMark**; dùng giá trị minh họa **low=64 KiB, high=128 KiB**, không phải cấu hình mặc định bắt buộc.

Có thể theo dõi:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        // Tạm dừng/giam tốc nguồn tạo phản hồi outbound.
    } else {
        // Cân nhắc nối lại theo policy nếu các quota khác cũng còn.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Không nên gọi **writeAndFlush** vô hạn chỉ vì callback trả về ngay. Nếu peer không đọc, Netty có thể tích lũy outbound message và giữ nhiều ByteBuf. **Write Future** và **user-defined byte budget** cần được quan sát cùng nhau; release lease theo đúng điểm dữ liệu không còn được app/outbound giữ.

### Chọn cách xử lý khi quota đầy

| Chiến lược | Khi phù hợp | Điều phải chú ý |
| --- | --- | --- |
| **Từ chối có phản hồi** | Protocol cho phép overload/status rõ ràng và vẫn còn chỗ gửi lỗi | Bản thân phản hồi cũng tốn byte và write buffer |
| **Đóng Channel** | Client vượt giới hạn, protocol đơn giản, nghi ngờ abuse | Có thể làm mất request hợp lệ; cần metric và retry policy |
| **Pause AUTO_READ** | TCP stream dài hạn và có cơ chế resume tin cậy | Không pause vĩnh viễn; quản lý nhiều Channel công bằng |
| **Giới hạn in-flight per-Channel** | Tránh một client thống trị quota | Nhiều client vẫn cần global quota |
| **Giảm accept/connections** | Lượng Channel nền quá lớn | Số connection open và backlog cần giám sát |
| **429/503 hoặc equivalent** | Protocol tầng ứng dụng hỗ trợ mã overload | Thông báo chính xác, idempotency/retry/backoff |
| **Drop có chủ đích** | Một số telemetry/UDP workload cho phép mất gói | Không báo success giả cho nghiệp vụ bắt buộc delivery |

Một chính sách tốt cần xác định rõ **retry**, **idempotency**, **fairness** và **giới hạn thời gian chờ**, không tự động cho mọi request bị từ chối vào một queue thay thế không giới hạn.

## 10. Pooled allocator và direct memory: allocated khác live payload

Netty thường sử dụng **PooledByteBufAllocator** để giảm số lần cấp phát và giải phóng native/heap buffer. Pool có thể giữ **arena/chunk/cache** để tái sử dụng ngay cả sau khi các ByteBuf ứng dụng đã release.

Điều đó dẫn đến ba con số khác nhau:

1. **Live request bytes** theo lease của ứng dụng: phần dữ liệu mà ứng dụng chủ động quyết định giữ.
2. **Allocator memory**: vùng bộ nhớ allocator đã cấp phát/quản lý và có thể còn để tái sử dụng, không nhất thiết bằng live request bytes.
3. **RSS/container memory**: phần bộ nhớ vật lý tiến trình/workload đang sử dụng theo OS và container accounting; gồm JVM/runtime, direct, native và nhiều thành phần khác.

~~~text
Application leases -----+
                        | Một phần workload làm phát sinh
                        v
                Pooled ByteBuf allocation
                        |
                +-------+-------+
                |       |       |
              Live    Pool     Thread cache
             buffers retained  /arena/chunks
                        |
                        v
                 Process/container memory
~~~

**Release ByteBuf** làm reference count giảm và cho phép bộ nhớ trở lại pool, nhưng **không bảo đảm RSS giảm ngay lập tức**. Ngược lại, metric allocator tăng không chứng minh mọi byte đều “đang leak”: pool có thể giữ vùng đã được tái sử dụng sau một giai đoạn tải cao.

### Các metric cần xem cùng nhau

| Metric | Nói được điều gì? | Không nói được điều gì? |
| --- | --- | --- |
| **globalReservedBytes** của ứng dụng | Quota đang bị giữ bởi các request đã admission | Bytes decoder chưa phát frame, TLS, kernel |
| **perChannelReservedBytes** | Mức giữ dữ liệu đã admission của một Channel | Tổng bộ nhớ per-Channel thực tế |
| **workers.getQueue().size()** | Số task chờ worker | Tổng kích thước byte của task |
| **workers.getActiveCount()** | Số worker đang chạy | Bộ nhớ giữ bởi queued tasks |
| **PooledByteBufAllocatorMetric.usedDirectMemory()** | Ước lượng vùng direct do pooled allocator theo dõi | RSS toàn tiến trình hoặc live request data |
| **PooledByteBufAllocatorMetric.usedHeapMemory()** | Ước lượng vùng heap do pooled allocator theo dõi | Tổng heap used và mọi byte[] app |
| **JVM heap usage** | Bộ nhớ JVM heap đang sử dụng | Native/direct và kernel socket |
| **Process RSS / container working set** | Bộ nhớ thực tế ở cấp tiến trình/workload | Owner cụ thể của mỗi buffer |

Ví dụ đọc metric với allocator cụ thể trong Netty 4.1.x:

~~~java
import io.netty.buffer.PooledByteBufAllocator;
import io.netty.buffer.PooledByteBufAllocatorMetric;

PooledByteBufAllocatorMetric metric =
    PooledByteBufAllocator.DEFAULT.metric();

long estimatedDirect = metric.usedDirectMemory();
long estimatedHeap = metric.usedHeapMemory();

System.out.println("allocator usedDirectMemory=" + estimatedDirect);
System.out.println("allocator usedHeapMemory=" + estimatedHeap);
~~~

Nếu ứng dụng đang cấu hình allocator riêng cho Bootstrap/Channel hoặc dùng allocator khác, phải quan sát **đúng instance allocator thực sự phục vụ workload**. Metric này là **ước lượng của allocator**, không bảo đảm đếm chính xác mọi native byte hoặc mọi request; tránh đối chiếu trực tiếp với RSS rồi kết luận có leak chỉ từ một ảnh chụp.

### Những nguồn giữ bộ nhớ dễ bị bỏ quên

- **Pooled direct buffer** chưa được trả pool vì **ByteBuf.release()** bị thiếu.
- **Retained slice** nhỏ giữ nguyên backing storage lớn của cumulation.
- **String/byte[]** đã copy lên heap và đang nằm trong worker queue.
- **ByteBufHolder/DatagramPacket** bị giữ sau khi handler return mà không retain/release đúng.
- **Channel attribute** chứa payload lớn mà không được dọn khi Channel đóng.
- **TLS/application compression** tạo nhiều buffer cùng tồn tại ở hai bên bước biến đổi.
- **Direct buffer thread-local cache** của nhiều EventLoop/worker theo cấu hình allocator.

Số “connections active” có thể giảm mà RSS vẫn cao do pool caching, pending task cũ, GC chưa xảy ra hoặc leak. Chỉ có **đồ thị theo thời gian và điều tra ownership** mới phân biệt được các nguyên nhân này.

## 11. TLS, giải nén và codec có thể làm tăng peak footprint

Với TLS, đường dữ liệu có thể tồn tại đồng thời:

~~~text
TCP socket encrypted bytes
    -> SslHandler / TLS decode buffers
    -> plaintext ByteBuf
    -> frame decoder cumulation
    -> application DTO / byte[] copy
    -> outbound app message
    -> TLS encrypt buffers
    -> TCP send buffers
~~~

Nếu bạn chỉ tính **plaintext payload** trong lease, ngân sách đó **không đại diện** cho mọi buffer encrypted/handshake/native và outbound. Với hàng nghìn TLS connections, việc tăng số phiên đồng thời có thể làm tăng bộ nhớ nền đáng kể, kể cả khi request payload nhỏ.

**Giao thức nén** là trường hợp đặc biệt: 1 KiB dữ liệu nén có thể bung thành hàng MiB sau giải nén. Giới hạn chỉ trên kích thước frame **trước** giải nén không bảo vệ được bước sau. Hãy đặt **maximum decompressed bytes**, tỷ lệ nở phù hợp use case, quota tổng, và giới hạn CPU/thời gian xử lý cho đường codec.

**Protocol header** cũng có giới hạn riêng (số header, tổng bytes, độ sâu/nesting JSON...). Khi làm HTTP hoặc RPC, nên tính **decoded object graph** thay vì chỉ đếm số byte wire. Một chuỗi 10 KiB UTF-8 có thể tạo nhiều đối tượng hoặc String/char buffer trên heap khi parse.

### Có nên chọn heap thay cho direct để tránh OOM?

Không có câu trả lời duy nhất. **Direct ByteBuf** thường phù hợp I/O/native và giảm một số chi phí copy trong những trường hợp nhất định, nhưng vẫn chịu giới hạn direct/native memory. **Heap ByteBuf/byte[]** dùng JVM heap, dễ bị áp lực GC khi queue lớn. Chuyển tất cả dữ liệu sang heap **không sửa được bài toán concurrency không giới hạn**; chỉ chuyển áp lực sang nhóm bộ nhớ khác.

Chọn allocator theo benchmark, workload và container; đặt giới hạn riêng và metric cho từng vùng. Dù chọn heap/direct, vẫn cần **admission control, framing, timeout, backpressure và release đúng owner**.

## 12. Cân bằng throughput, latency và bộ nhớ khi lập capacity plan

Ngân sách thấp hơn thường làm tăng số request bị tạm dừng/từ chối; ngân sách cao hơn giúp chịu burst nhưng cũng tăng memory footprint khi downstream chậm. Thiết kế cần đạt mục tiêu ứng dụng, không đơn giản “đặt quota càng lớn càng tốt”.

Giả sử có workload:
- Request size chuẩn 16 KiB, p99 64 KiB.
- Service xử lý 3.000 request/s ở mức tải mục tiêu.
- Thời gian từ lúc admission tới lúc write hoàn tất, trung bình 100 ms, nhưng có thể tăng khi peer đọc chậm.
- Ngân sách app in-flight định mức 96 MiB, quy tắc ước lượng 3 × payload + 1 KiB.

Tại mức trung bình, số request đang sống từ Little's Law xấp xỉ **300**, phần ước lượng khoảng **300 × (3 × 16 KiB + 1 KiB) = 14.700 KiB ≈ 14,36 MiB**. Tuy nhiên, nếu tail latency tăng, các request gần 64 KiB xuất hiện đồng thời hoặc có burst, số byte có thể lớn hơn nhiều. Đây là lý do thiết kế cần **percentile distribution, burst factor và đo tại thời điểm peak**, không chỉ nhân giá trị trung bình.

### Ba bài toán cần giải cùng lúc

**Bài toán tài nguyên:** Quota payload phải để lại headroom cho Channel/TLS/allocator/runtime; concurrency và frame limit phải nhất quán.

**Bài toán latency:** Nếu vừa hết global budget là đưa request vào hàng đợi khác, số request chờ sẽ tăng và deadline có thể hết hàng loạt. Từ chối sớm có kiểm soát thường tốt hơn cho hệ thống đang cạn tài nguyên.

**Bài toán công bằng:** Một client giữ nhiều connection không nên chiếm trọn quota. Bổ sung limit per-Channel, per-client/per-tenant theo danh tính đã xác thực, nếu hệ thống đa thuê có yêu cầu.

Không có một hệ số 3× hay mức 32 MiB tối ưu chung cho mọi ứng dụng. Hãy lấy **profile thực tế**, đặc biệt khi có TLS, JSON/HTTP, compression, large response hoặc response streaming, để điều chỉnh charge và global budget.

## 13. Kiểm thử bộ đếm và admission với JUnit 5 / EmbeddedChannel

Một ngân sách byte có tính cạnh tranh cần được kiểm thử **ở lớp logic** trước khi chạy load test. Các test quan trọng là:

- Reservation thành công và bị từ chối đúng lúc đủ/thiếu quota.
- Hai tầng local/global không bị mất cân bằng nếu tầng global từ chối.
- **Lease.close()** gọi hai lần không làm counter âm.
- Một inbound frame bị từ chối không còn giữ ByteBuf sau callback.
- Frame chưa hoàn chỉnh có thể chưa chiếm budget ở handler sau decoder: cần biện pháp bảo vệ riêng.

Các test dưới đây dùng **JUnit Jupiter 5** và cùng **GlobalByteBudgetEchoServer** ở mục 7. Đặt trong cùng package để truy cập các class nested package-private.

### Test 1 — Global quota, rollback và cleanup idempotent

~~~java
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;

class ByteBudgetTest {

    @Test
    void globalQuotaRejectsSecondLeaseAndRollsBackLocalCounter() {
        GlobalByteBudgetEchoServer.ByteBudget budget =
            new GlobalByteBudgetEchoServer.ByteBudget(3000, 2500);

        AtomicLong channelA = new AtomicLong();
        AtomicLong channelB = new AtomicLong();

        // Charge cho 200 byte = 3 * 200 + 1024 = 1624.
        GlobalByteBudgetEchoServer.Lease first =
            budget.reserve(channelA, 200);
        assertNotNull(first);
        assertEquals(1624L, budget.usedBytes());
        assertEquals(1624L, channelA.get());

        // Global chỉ còn 1376, nên request thứ hai bị từ chối,
        // dù local của B đủ 2500 byte.
        GlobalByteBudgetEchoServer.Lease rejected =
            budget.reserve(channelB, 200);
        assertNull(rejected);
        assertEquals(0L, channelB.get()); // Đã rollback local.
        assertEquals(1624L, budget.usedBytes());

        first.close();
        first.close(); // Không trừ lần thứ hai.
        assertEquals(0L, channelA.get());
        assertEquals(0L, budget.usedBytes());

        // Sau khi trả quota, một request mới có thể được nhận.
        GlobalByteBudgetEchoServer.Lease next =
            budget.reserve(channelB, 200);
        assertNotNull(next);
        next.close();
        assertEquals(0L, budget.usedBytes());
    }

    @Test
    void perChannelQuotaPreventsOneClientFromMonopolizingBudget() {
        GlobalByteBudgetEchoServer.ByteBudget budget =
            new GlobalByteBudgetEchoServer.ByteBudget(10_000, 2000);

        AtomicLong busyChannel = new AtomicLong();
        AtomicLong otherChannel = new AtomicLong();

        GlobalByteBudgetEchoServer.Lease busy =
            budget.reserve(busyChannel, 200);
        assertNotNull(busy);
        assertNull(budget.reserve(busyChannel, 200));

        // Một Channel khác vẫn được nhận vì còn global quota.
        GlobalByteBudgetEchoServer.Lease other =
            budget.reserve(otherChannel, 200);
        assertNotNull(other);

        busy.close();
        other.close();
        assertEquals(0L, budget.usedBytes());
        assertEquals(0L, busyChannel.get());
        assertEquals(0L, otherChannel.get());
    }
}
~~~

**Vì sao đây là test hữu ích?** Nếu code chỉ kiểm tra global limit rồi cộng thiếu đồng bộ, một số thread cạnh tranh có thể vượt ngân sách. Nếu code thử tăng local rồi thất bại ở global mà không rollback, một Channel sẽ bị “mất quota” dù chưa có request nào được nhận. Test close lặp giúp phát hiện lỗi double release ở lớp reservation.

### Test 2 — EmbeddedChannel từ chối frame mà không giữ quota

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import static org.junit.jupiter.api.Assertions.*;

class AdmissionHandlerTest {

    @Test
    void rejectedFrameIsAutoReleasedWithoutRetainingLease() {
        // Hệ số của ví dụ: 3*4+1024 = 1036 > budget 1024.
        GlobalByteBudgetEchoServer.ByteBudget budget =
            new GlobalByteBudgetEchoServer.ByteBudget(1024, 1024);

        ThreadPoolExecutor workers = new ThreadPoolExecutor(
            1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            new ThreadPoolExecutor.AbortPolicy());

        EmbeddedChannel channel = new EmbeddedChannel(
            new GlobalByteBudgetEchoServer.AdmissionHandler(
                budget, workers, new AtomicLong()));

        ByteBuf frame = Unpooled.wrappedBuffer(
            new byte[] {1, 2, 3, 4});

        try {
            assertFalse(channel.writeInbound(frame));
            channel.runPendingTasks();

            assertEquals(0L, budget.usedBytes());
            assertEquals(0, frame.refCnt());
            assertFalse(channel.isActive());
        } finally {
            channel.finishAndReleaseAll();
            workers.shutdownNow();
        }
    }
}
~~~

**Ý nghĩa:** ByteBuf inbound do SimpleChannelInboundHandler xử lý sẽ được autoRelease dù handler đóng Channel khi không lấy được quota. Không có worker task nào được nhận nên bộ đếm global vẫn bằng 0.

### Test 3 — Phát hiện khoảng trống trước frame decoder

~~~java
// Đoạn test bổ sung, có các import Netty/JUnit tương ứng.
GlobalByteBudgetEchoServer.ByteBudget budget =
    new GlobalByteBudgetEchoServer.ByteBudget(1024, 1024);

EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(
        GlobalByteBudgetEchoServer.MAX_BODY + 4, 0, 4, 0, 4),
    new GlobalByteBudgetEchoServer.AdmissionHandler(
        budget, workers, new AtomicLong())
);

try {
    ByteBuf partial = Unpooled.buffer(8);
    partial.writeInt(8); // Header yêu cầu payload 8 byte.
    partial.writeBytes(new byte[] {1, 2, 3, 4}); // Mới có 4.
    assertFalse(channel.writeInbound(partial));
    assertEquals(0L, budget.usedBytes());
    // Không có frame hoàn chỉnh -> AdmissionHandler chưa chạy.
    // Nhưng ByteToMessageDecoder có thể còn giữ cumulation.
} finally {
    channel.finishAndReleaseAll();
}
~~~

Đoạn này là **trích đoạn test**, với **workers** là executor đã tạo trong fixture và được shutdown sau test. Nó không chứng minh có bao nhiêu byte được allocator giữ, nhưng làm rõ rằng **0 bytes admitted không đồng nghĩa 0 bytes đang được decoder giữ**.

### Kiểm thử concurrency bằng nhiều EventLoop

Một test bổ sung nên cho nhiều thread cùng chạy **budget.reserve** trên một quota rất nhỏ, dùng **CountDownLatch** để bắt đầu đồng thời và giữ các lease thành công cho tới khi mọi thread đã thử admission. Assert:

- **budget.usedBytes() <= GLOBAL_LIMIT** tại mọi mốc quan sát.
- Không Channel nào vượt **CHANNEL_LIMIT**.
- Tổng charge các lease thành công đúng bằng bộ đếm.
- Sau khi đóng mọi lease, các counter trở về 0.

Nếu đóng lease ngay trong từng thread trước khi các thread khác thử reserve, kết quả chỉ kiểm tra khả năng tái sử dụng quota, không còn mô phỏng cùng lúc nhiều request đang giữ bộ nhớ. Cần giữ các lease sống đủ lâu để làm rõ race.

## 14. Ma trận integration/load test cho bộ nhớ theo concurrency

EmbeddedChannel là công cụ tốt để kiểm tra handler, ByteBuf ownership và policy. Nhưng nó không mô phỏng đầy đủ socket TCP, backlog kernel, native transport, direct pool, TLS và contention của hệ thống thực. Cần test có **nhiều Channel cùng lúc**, không chỉ một Channel gửi rất nhiều request.

| Tình huống | Cách tạo tải | Quan sát cần có |
| --- | --- | --- |
| Ít Channel, request nhỏ | 1–10 client, frame dưới ngưỡng | Baseline latency, metrics, no leak |
| Nhiều Channel, mỗi Channel 1 request | Tăng số kết nối từ thấp tới cao | Tổng byte/global admissions, RSS, socket cost |
| Một Channel flood request | Một client pipeline nhiều frame | Per-channel reject/pause hoạt động |
| Nhiều Channel đồng thời flood | 100–1.000 Channel gửi burst | Global budget không vượt, worker queue giới hạn |
| Client gửi frame gần max | Frame gần 64 KiB từ nhiều kết nối | Memory charge gần 3× + overhead theo mô hình |
| Client gửi frame dở dang | Nhiều socket gửi header + payload thiếu | Decoder cumulation và giới hạn connection/deadline |
| Worker chậm | Cố ý thêm delay trong worker **chỉ ở môi trường test** | Queue đầy, rejection, lease release đúng |
| Peer đọc response rất chậm | Client không đọc hoặc giới hạn tốc độ read | ChannelOutboundBuffer, isWritable, memory pressure |
| Client đóng giữa chừng | Ngắt TCP khi task đang queued/đang chạy | Lease được hoàn trả sau cleanup, không sử dụng ByteBuf đã release |
| Shutdown giữa burst | Đóng listening/child Channels và dừng worker | Task bị trả lại/cancel đúng, không còn leak pending |
| TLS handshake dồn dập | Nhiều client bắt tay đồng thời | TLS/native memory, handshake deadline |
| Payload nén nở mạnh | Gửi dữ liệu hợp lệ có tỷ lệ giải nén lớn | Limit decompressed bytes, tránh OOM |
| Direct pooled allocator | Tạo tải rồi giảm tới gần 0 | Phân biệt pool reuse với live lease/leak |
| Cgroup limit thấp | Chạy dưới bộ nhớ container được giới hạn | Thấy overload policy trước khi OOM killer can thiệp |

### Những metric nên ghi theo thời gian

- **Active Channel count**, kết nối mới/giây, số Channel bị đóng vì quá tải.
- **Admitted/rejected requests** và nguyên nhân: per-channel bytes, global bytes, queue full, bad frame, timeout.
- **Global used/reserved bytes**, tổng per-channel counters, max/percentile in-flight bytes.
- **Worker queue depth**, active workers, thời gian chờ queue và thời gian xử lý p50/p95/p99.
- **Channel outbound pending bytes**, writability transitions, write Future latency/failure.
- **JVM heap, direct allocator used memory, process RSS, cgroup memory**, GC pressure và số thread.
- **Decoder incomplete-frame count/age**, thời gian handshake TLS, slow clients đang paused.
- **ByteBuf leak warnings** trong test được cấu hình phù hợp.

Đừng chỉ báo “memory ổn” khi **budget.usedBytes()** vẫn dưới trần. Cần xem **RSS/direct allocator tăng hay không**, các Channel chưa giải phóng, và phần request chưa được budget tính như cumulation.

### Kiểm thử giới hạn có nghĩa gì?

Một bài test thành công không phải là “không bị OOM trong 30 giây”. Kết quả đáng tin cậy nên chỉ ra:
1. Số request/bytes đang sống ở từng lớp có giới hạn, hoặc có deadline dọn.
2. Khi chạm quota, hệ thống giảm/từ chối tải bằng hành vi có thể quan sát.
3. Sau khi client ngắt và worker drain/cancel, các lease và tài nguyên owner cụ thể được release.
4. Bộ nhớ process/allocator ổn định ở mức phù hợp với pool và workload thay vì tăng không kiểm soát qua nhiều chu kỳ tải.
5. Không có data race khi phát tín hiệu resume, hoàn tất Future hay shutdown.

## 15. Những sai lầm thường gặp

| Cách làm tưởng an toàn | Tại sao chưa đủ hoặc sai? | Hướng khắc phục |
| --- | --- | --- |
| Giới hạn mỗi request 64 KiB | Hàng nghìn request đồng thời vẫn cộng thành GiB | Global in-flight byte budget |
| Giới hạn mỗi Channel 256 KiB | Nhiều Channel vẫn vượt tổng RAM | Per-channel **và** global budget |
| Chỉ giới hạn số worker | Queue vẫn giữ payload | Bounded queue + byte-weighted admission |
| Chỉ giới hạn số Runnable | Task có kích thước không đều | Ước lượng bytes per-task |
| Chỉ dựa vào frame decoder maxFrameLength | Frame dở dang vẫn giữ cumulation | Connection limit + frame deadline/ingress quota |
| Chỉ dựa vào Channel.isWritable() | Không đo application queue và decoder | Kết hợp app quota và outbound metrics |
| Reserve sau khi copy payload | Đã cấp phát quá nhiều trước khi biết hết quota | Reserve **trước** copy/retain/queue |
| Trừ quota ngay khi dequeue task | Task/outbound còn giữ dữ liệu | Lease kết thúc sau khi dữ liệu được trả thực sự |
| Trừ toàn bộ quota khi Channel đóng | Worker chưa xử lý xong vẫn giữ memory | Cleanup theo owner của mỗi request |
| Không rollback local quota khi global reject | “Mất quota” vô hình theo Channel | Reserve hai tầng và rollback khi thất bại |
| Không dùng CAS/atomic admission | Hai EventLoop cùng thấy chỗ trống | Atomic compare-and-set hoặc đồng bộ tương đương |
| Dùng byte[] rồi tưởng không phải quản lý memory | Byte[] vẫn chiếm heap dù không có refCnt | Charge + deadline + bounded tasks |
| Retained slice nhỏ nghĩa là 1 KiB RAM | Có thể giữ backing buffer lớn | Copy data nhỏ sống lâu |
| Release ByteBuf rồi đòi RSS giảm ngay | Pooled allocator có thể giữ vùng để tái sử dụng | Đọc allocator/RSS theo thời gian |
| Queue đầy thì chuyển sang queue khác vô hạn | Chỉ dời điểm OOM | Reject/backpressure minh bạch |
| AUTO_READ=false mà không có resume | Channel treo vô hạn | Resume signal + timeout + state machine |
| Chờ Future.sync() trong EventLoop | Chặn luồng phục vụ nhiều Channel | Listener/async, chỉ chờ ở main/lifecycle thread |
| Bỏ qua đường shutdownNow | Queued task không chạy, lease không release | Thu hồi abandoned tasks đúng owner |
| Chỉ đo heap used | Direct/TLS/native/socket chưa được quan sát | Heap + direct + RSS/cgroup metrics |
| Giới hạn compressed bytes | Decompressed payload có thể nở khổng lồ | Đặt giới hạn riêng cho output sau giải nén |
| Tin write success = peer đã xử lý | Chỉ biết trạng thái write theo Netty | ACK/correlation ID ở ứng dụng nếu cần |
| Test một connection | Không tạo peak concurrency giữa Channel | Load test nhiều connection và nhiều in-flight |

## 16. Checklist thiết kế trước khi triển khai production

Một thiết kế memory admission trong Netty nên có tài liệu ngắn gọn về **đơn vị tính, owner, luồng callback và lúc giải phóng quota**. Có thể dùng checklist sau khi review code:

1. **Trần bộ nhớ tiến trình:** Biết giới hạn container/host và dự trù heap, direct/native, socket/TLS, thread stacks, pool, GC và biên an toàn.
2. **Đơn vị giới hạn:** Phân biệt frame-size, per-channel bytes, global bytes, queue length, max connections và request deadline. Không dùng một con số thay cho tất cả.
3. **Điểm reserve:** Admission thực hiện **trước** thao tác có thể giữ payload dài hạn như copy, retain, enqueue.
4. **Chi phí thực tế:** Charge có tính các bản copy tạm, response, decoder, JSON/DTO và per-task overhead hay không? Phần nào đang theo dõi ở quota khác?
5. **Race condition:** Nhiều EventLoop có thể reserve song song mà không vượt budget? Không dùng check-then-add thiếu atomicity.
6. **Rollback:** Per-channel reservation đã lấy được nhưng global thất bại có được trả lại ngay không?
7. **Lease owner:** Khi một task chuyển từ EventLoop sang worker rồi outbound, ai chịu trách nhiệm release ở mỗi bước?
8. **Từ chối task:** Executor queue đầy, shutdown hoặc error trước handoff phải release cả payload còn sở hữu và lease.
9. **Channel đóng:** Pending request/worker/timer chưa chạy xong có đường cleanup riêng, không chỉ reset counter.
10. **Backpressure:** Có chính sách reject/pause/resume rõ ràng khi quota đầy không? Thông báo resume có chạy sau khi budget được trả không?
11. **Frame dở dang:** Có max connections, frame deadline, slow-reader/slow-sender policy để bảo vệ cumulation chưa admission không?
12. **Outbound:** Có giới hạn dữ liệu chờ peer đọc, theo dõi Channel.isWritable và write futures không?
13. **Codec/TLS:** Có giới hạn bytes sau giải nén, số handshake đồng thời và peak buffers ở các tầng mã hóa/giải mã không?
14. **Observability:** Có metric global/local quota, worker queue, direct allocator, RSS, heap, rejection, pending frame và leak detection không?
15. **Kiểm thử:** Có unit test concurrency, EmbeddedChannel, integration socket thật, slow peer, shutdown giữa tải và load test nhiều Channel không?

### Ví dụ tính nhanh cho cấu hình trong mục 7

Với payload cực đại **64 KiB**, phí admission ước lượng bằng:

\[
3 \times 65\,536 + 1\,024 = 197\,632\ \mathrm{bytes}.
\]

Nếu **GLOBAL_MAX = 32 MiB = 33.554.432 byte**, giả sử mọi request đều ở mức payload tối đa, bộ đếm global về lý thuyết không thể giữ hơn **169 lease** cùng lúc ở charge trên. **PER_CHANNEL_MAX = 512 KiB** chỉ đủ giữ **hai** request kích thước tối đa trên một Channel theo mô hình này. Tuy nhiên, worker pool còn có **4 worker và 128 vị trí queue**; ở thời điểm nhất định, số task đang chờ/chạy có thể bị giới hạn bởi lớp queue trước, trong khi những response đã được gửi vào outbound còn có thể giữ lease.

**Đây không phải giới hạn 169 TCP connection và càng không phải giới hạn RSS 32 MiB.** Một kết nối có thể không có frame hoàn chỉnh nhưng vẫn tiêu thụ decoder/TLS/socket memory; các lease khác nhau có kích thước khác nhau; bộ đếm còn cho phép nhiều request nhỏ hơn. Những khoản đó phải có thêm quota và monitoring phù hợp.

## 17. Câu hỏi tự đánh giá và bài thực hành

1. Vì sao **maxFrameLength = 64 KiB** không chứng minh tổng direct memory của 10.000 Channel nhỏ hơn 64 KiB?
2. Một server có 5.000 Channel, mỗi Channel giữ tối đa 128 KiB. Tính mức payload tối đa do nhóm Channel đó có thể giữ trước khi tính overhead khác.
3. Một **ThreadPoolExecutor** có 4 worker nhưng queue chứa 200 Runnable, mỗi task giữ ByteBuf 128 KiB. Vì sao chỉ đếm số worker cho ra ước lượng RAM sai?
4. Nếu Little's Law cho thấy request latency tăng gấp bốn trong khi throughput giữ nguyên, số request in-flight trung bình có thể thay đổi như thế nào?
5. Phân biệt **global byte budget**, **per-channel byte budget**, **maxFrameLength** và **Channel.isWritable()**.
6. Thiết kế hàm **tryCharge** thread-safe có khả năng chống overflow. Tại sao chỉ dùng **used.get()** trước **used.addAndGet()** chưa đủ?
7. Nếu đã tăng localUsed rồi không lấy được global quota, điều gì xảy ra nếu quên rollback localUsed?
8. Một Channel bị đóng trong khi worker đang giữ byte[] của ba request. Có nên đặt ngay globalUsed về 0 không? Ai thực sự trả quota?
9. Giải thích vì sao byte[] copy lên heap cũng cần một lease dù không dùng refCnt.
10. Nêu một cách tránh **slowloris-like incomplete-frame memory pressure** mà giới hạn sau decoder không xử lý được.
11. Khi đặt **AUTO_READ=false**, điều kiện nào buộc hệ thống cần một đường resume rõ ràng? Có cần giám sát timeout không?
12. Vì sao **WriteBufferWaterMark** không đo được bộ nhớ giữ bởi worker queue và decoder cumulation?
13. Với **retainedSlice(1024)** tạo từ parent buffer 16 MiB, tại sao giữ một slice nhỏ có thể gây retention lớn? Khi nào dùng copy?
14. Thiết kế ba bài test: queue worker đầy, client đọc phản hồi rất chậm và server shutdown khi có request pending. Trong từng test cần assert bộ đếm nào được trả về?
15. Với TLS và dữ liệu nén, tại sao charge bằng kích thước frame trên wire chưa đủ? Cần giới hạn bổ sung ở đâu?
16. Nêu cách phân biệt **pooled allocator giữ memory để tái sử dụng** với **ReferenceCounted ByteBuf thực sự bị leak** khi RSS không giảm ngay sau tải.
17. Nếu một service dùng global budget 64 MiB cho nhiều tenant, bạn sẽ bổ sung fairness và giới hạn theo tenant như thế nào?
18. Chỉnh sửa ví dụ server để ghi metric **request admitted/rejected** theo nguyên nhân, nhưng không thêm thao tác logging blocking vào mỗi callback EventLoop.
19. Viết một test concurrency dùng 100 thread cùng cố reserve trên quota chỉ đủ 10 lease; giữ các lease thành công trước khi kiểm tra tổng reserved và đóng tất cả.
20. Tính lại charge cho hệ thống mà mỗi request tạo thêm JSON DTO lớn, response nén và TLS encryption. Bạn sẽ hiệu chỉnh từ kết quả profiling thay vì chọn hệ số cố định bằng cách nào?

## 18. Tài liệu tham khảo và tổng kết

- [Netty 4.1 — ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html): capacity, reference counting, slice/copy và vùng dữ liệu được quản lý.
- [Netty 4.1 — PooledByteBufAllocatorMetric](https://netty.io/4.1/api/io/netty/buffer/PooledByteBufAllocatorMetric.html): metric heap/direct memory của pooled allocator.
- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): framing, maxFrameLength và length field.
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): giới hạn low/high watermarks cho outbound writability.
- [Netty 4.1 — ChannelConfig](https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html): AUTO_READ và các tùy chọn Channel.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release và phát hiện leak.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử pipeline mà không mở socket thật.

Các đoạn mã dùng API Netty **4.1.x** và mang mục đích học thuật. Khi đưa vào hệ thống, cần xác minh phiên bản dependency, đo workload và kiểm thử định lượng trước khi chốt hệ số ước lượng, giới hạn global, timeout và chính sách overload. Bài này chưa thay thế bước kiểm tra Content QA chuyên môn.

**Ghi nhớ:** **Giới hạn một frame hoặc một kết nối không giới hạn tổng bộ nhớ khi tải đồng thời tăng.** Hãy bảo vệ server bằng **nhiều lớp**: frame max, connection/decoder deadline, per-channel quota, **global byte-weighted admission**, bounded queue, outbound backpressure và timeout. Reserve trước khi giữ/copy dữ liệu; release lease **đúng một lần khi owner cuối không còn giữ dữ liệu**, kể cả lỗi, cancel và shutdown. Quan sát **heap, direct allocator, TLS/native và RSS** để hiểu phạm vi ngoài byte budget của ứng dụng. Chỉ khi giới hạn **số lượng đồng thời**, **kích thước dữ liệu** và **thời gian tồn tại** cùng được kiểm soát, hệ thống Netty mới có cơ hội duy trì bộ nhớ ổn định dưới tải thực tế.
