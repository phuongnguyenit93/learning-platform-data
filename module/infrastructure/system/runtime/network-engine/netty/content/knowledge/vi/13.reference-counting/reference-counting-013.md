# Leak detector, touch và truy tìm nơi thất thoát tham chiếu

Trong Netty, `ByteBuf` thường sử dụng **reference counting** để quản lý vùng nhớ. Mỗi khi một thành phần sở hữu thêm một tham chiếu, vòng đời của nó phải được bảo đảm bằng một lệnh `release()` tương ứng. Nếu một nhánh lỗi, timeout, task bất đồng bộ hoặc handler tự viết đánh mất quyền sở hữu mà không giải phóng, vùng nhớ có thể không được tái sử dụng đúng lúc. Khi sự cố chỉ xuất hiện ở tải cao hoặc sau nhiều giờ chạy, việc tìm đúng nhánh thất thoát khó hơn nhiều so với việc nhìn thấy bộ nhớ tăng.

Netty cung cấp **ResourceLeakDetector** để hỗ trợ phát hiện tài nguyên reference-counted bị bỏ quên và phương thức **`touch()`** để ghi thêm dấu mốc vào lịch sử truy cập của tài nguyên đang được theo dõi. Hai công cụ này giúp điều tra, nhưng **không thay thế thiết kế ownership đúng**. Đặc biệt, gọi `touch()` không giữ buffer sống lâu hơn, không tự gọi `release()` và không bảo đảm mọi leak đều xuất hiện ngay lập tức trong log.

Bài thuộc chương **Quản lý tham chiếu** của module `RUNTIME_NETWORK_ENGINE_NETTY`, nơi người học xây dựng client/server mạng bất đồng bộ với `EventLoop`, `Channel`, pipeline, codec TCP/UDP, ByteBuf, TLS, backpressure và kiểm thử `EmbeddedChannel`. Trọng tâm là phương pháp **phát hiện, đọc dấu vết, khoanh vùng và sửa thất thoát tham chiếu**, đồng thời tránh chặn event loop khi chẩn đoán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa `refCnt()`, `retain()`, `release()` và mô hình **chuyển quyền sở hữu** giữa các handler.
2. Phân biệt **memory leak**, **double-release** và **use-after-release**; hiểu vì sao không phải lỗi nào cũng xuất hiện dưới cùng một cảnh báo.
3. Biết cách cấu hình các mức `ResourceLeakDetector.Level`: `DISABLED`, `SIMPLE`, `ADVANCED` và `PARANOID`.
4. Hiểu cơ chế **sampling**, tác động hiệu năng và lý do leak report có thể xuất hiện chậm hoặc không có.
5. Dùng `ByteBuf.touch()`, `ByteBuf.touch(hint)` và `ReferenceCountUtil.touch(msg, hint)` để đánh dấu các ranh giới ownership có ý nghĩa.
6. Đọc cảnh báo leak theo hướng **tìm lần chuyển ownership bị bỏ quên**, thay vì mặc định stack trace cuối cùng chính là dòng gây leak.
7. Sửa các lỗi thực tế trong `ChannelInboundHandlerAdapter`, `SimpleChannelInboundHandler`, `ChannelDuplexHandler`, task bất đồng bộ, `retainedSlice` và queue.
8. Viết test `EmbeddedChannel` kiểm tra `refCnt` và quyền sở hữu một cách xác định, không phụ thuộc vào thời điểm GC.
9. Triển khai chẩn đoán với overhead và dữ liệu ghi log được kiểm soát.

**Tiền đề:** `ByteBuf`, `ChannelPipeline`, `ChannelHandlerContext`, `EventLoop`, thao tác inbound/outbound và các kiểu handler Netty 4.x. Những đoạn Java sử dụng Netty 4.x và JUnit 5.

## 2. Reference counting giải quyết vấn đề gì?

Với `ByteBuf`, vòng đời bộ nhớ có thể được quản lý bởi một bộ đếm tham chiếu:

~~~text
Allocate ByteBuf
      |
      v
  refCnt = 1   (owner ban đầu)
      |
      +---- retain() ----> refCnt = 2   (owner bổ sung)
      |                         |
      |                    release()
      |                         v
      |                     refCnt = 1
      |
      +---- release() -----------------> refCnt = 0
                                        memory có thể được thu hồi/tái sử dụng
~~~

- `refCnt()`: số tham chiếu hiện còn theo hợp đồng của đối tượng reference-counted.
- `retain()`: tăng bộ đếm để tạo thêm quyền sở hữu có thể sống lâu hơn một callback.
- `release()`: giảm bộ đếm; khi về 0, bộ đệm không còn được truy cập hợp lệ và memory có thể được allocator thu hồi/tái sử dụng.
- `touch()`: dấu vết để hỗ trợ chẩn đoán; **không tăng hay giảm `refCnt`**.

Với một `ByteBuf` thông thường mới tạo từ allocator, `refCnt` ban đầu là 1. Tuy nhiên đừng dùng con số đó để suy ra rằng “mỗi biến Java là một reference count”: tạo biến thứ hai trỏ đến cùng một object **không** tự gọi `retain()`.

~~~java
ByteBuf a = Unpooled.buffer(16);
ByteBuf b = a;       // Chỉ thêm biến Java, KHÔNG tăng refCnt.

assert a.refCnt() == 1;
assert b.refCnt() == 1;

a.release();         // refCnt trở về 0.
// Không truy cập b như một ByteBuf còn hợp lệ.
~~~

### 2.1. Phân biệt ba tình trạng lỗi

| Tình trạng | Điều đã xảy ra | Dấu hiệu thường gặp |
| --- | --- | --- |
| **Leak / thiếu release** | Quyền sở hữu bị bỏ quên, `refCnt` vẫn dương khi tài nguyên đáng ra đã kết thúc vòng đời | Bộ nhớ tăng; có thể có cảnh báo ResourceLeakDetector khi đối tượng được GC và được detector kiểm tra |
| **Double-release** | Một tham chiếu bị `release()` nhiều hơn quyền sở hữu thực sự | `IllegalReferenceCountException` hoặc lỗi tương tự |
| **Use-after-release** | Code tiếp tục đọc/ghi buffer sau khi `refCnt` đã về 0 | `IllegalReferenceCountException`, dữ liệu không còn hợp lệ |
| **Giữ tham chiếu quá lâu** | Buffer vẫn còn owner hợp lệ nhưng queue/task không hoàn tất | Bộ nhớ bị giữ; chưa chắc leak detector báo vì object vẫn còn reachable |

**Quan trọng:** Leak detector hỗ trợ một lớp lỗi liên quan đến các resource được theo dõi. Nó không phải công cụ tìm mọi dạng memory retention. Nếu một task còn giữ `ByteBuf` mãi trong queue, object vẫn còn reachable và **chưa chắc tạo leak report**, dù hành vi làm RAM/direct memory tăng không kiểm soát.

## 3. Ownership quan trọng hơn tên phương thức

Trước khi bật detector, cần biết **ai có trách nhiệm giải phóng** trong từng bước xử lý.

~~~mermaid
flowchart LR
    Transport["Netty transport<br/>ByteBuf inbound"] --> A["Audit handler"]
    A -->|"fireChannelRead(msg)<br/>bàn giao"| Decoder["Frame decoder"]
    Decoder -->|"frame / POJO"| Business["Business handler"]
    Business -->|"writeAndFlush(reply)<br/>bàn giao"| Outbound["Outbound pipeline"]
    Outbound --> Socket["Socket / transport"]
~~~

Một số quy tắc cốt lõi:

| Tình huống | Người chịu trách nhiệm |
| --- | --- |
| Handler chỉ quan sát rồi `ctx.fireChannelRead(msg)` | **Handler sau** nhận quyền sở hữu; handler trước không release lại |
| Handler nhận `ByteBuf` và tiêu thụ mà không forward | Chính handler đó phải release trong đường thành công/lỗi |
| `SimpleChannelInboundHandler<ByteBuf>` xử lý message | Mặc định tự giải phóng input sau `channelRead0` |
| `SimpleChannelInboundHandler<ByteBuf>` echo lại chính input | Phải tạo ownership outbound, thường bằng `msg.retain()` |
| `ChannelDuplexHandler.write` chỉ pass-through | Gọi `ctx.write(msg, promise)`, không release cùng ownership đã giao |
| Duplex handler từ chối một write | Release message mà nó đang giữ và hoàn tất/fail promise |
| Một task async giữ buffer sau callback | Task phải có ownership riêng (`retain`, retained view hoặc copy) và đường cleanup |
| `retainedSlice`/`retainedDuplicate` | Có thêm reference cần release đúng một lần theo ownership mới |
| `slice`/`duplicate` thông thường | View chia sẻ memory nhưng không tự có thêm quyền sở hữu giữ memory sống |
| Test lấy `ByteBuf` từ `EmbeddedChannel.readOutbound()` | **Test** là owner và phải release buffer đó |

**Không thể sửa leak chỉ bằng cách thêm `release()` vào mọi `finally`.** Nếu đã forward message sang handler sau hoặc đưa message vào outbound pipeline thì owner đã thay đổi. Release thêm ở chỗ cũ có thể chuyển leak thành double-release hoặc use-after-release.

### 3.1. Ví dụ một ownership có chủ đích

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.nio.charset.StandardCharsets;

public final class RefCntWalkthrough {
    public static void main(String[] args) {
        ByteBuf source = Unpooled.copiedBuffer(
            "HELLO", StandardCharsets.US_ASCII);

        ByteBuf view = source.retainedSlice(1, 3); // "ELL"
        try {
            System.out.println(source.refCnt()); // 2
            source.touch("source handed to retained view");

            source.release(); // Owner của source nhả một reference.
            System.out.println(view.refCnt());   // 1
            System.out.println(
                view.toString(StandardCharsets.US_ASCII)); // ELL
        } finally {
            view.release(); // Owner của retained view nhả phần của mình.
        }
    }
}
~~~

`source` và `view` chia sẻ storage và reference count theo cơ chế derived buffer của Netty. `touch` ở đây chỉ ghi dấu vết khi leak tracking có hiệu lực; nó không thay đổi các giá trị `refCnt` đã minh họa.

## 4. Netty ResourceLeakDetector làm gì?

`ResourceLeakDetector` của Netty theo dõi một tập resource reference-counted (đặc biệt là các `ByteBuf` do allocator hỗ trợ leak detection). Khi một resource đang được theo dõi bị bỏ quên, **không được release về 0** trước khi collector thu hồi đối tượng liên quan, detector có thể phát cảnh báo.

Đường đi khái niệm:

~~~mermaid
flowchart TD
    Alloc["Allocator tạo resource"] --> Level{"Leak detection level?"}
    Level -->|"DISABLED"| NoTrack["Không theo dõi"]
    Level -->|"SIMPLE / ADVANCED"| Sample["Theo dõi theo sampling"]
    Level -->|"PARANOID"| All["Theo dõi mọi resource đủ điều kiện"]
    Sample --> Life["Resource được sử dụng"]
    All --> Life
    Life --> Released{"Ownership đã release đủ?"}
    Released -->|"Có"| Close["Không báo leak cho resource đã đóng đúng"]
    Released -->|"Không, object được GC<br/>và detector xử lý"| Leak["Có thể xuất cảnh báo leak"]
    Released -->|"Vẫn còn reachable"| Pending["Chưa thể kết luận từ leak detector"]
~~~

**Các giới hạn bắt buộc nhớ:**

- Detector hoạt động dựa vào cơ chế theo dõi, sampling và garbage collection. **Không bảo đảm** cảnh báo được phát ngay tại dòng code làm mất ownership.
- Nếu chỉ một phần allocation được lấy mẫu, một leak đơn lẻ có thể không bị bắt ở mức `SIMPLE`/`ADVANCED`.
- Nếu resource vẫn còn được một queue, map, closure hoặc task giữ, nó có thể chưa được garbage-collected; detector không có lý do để báo đúng lúc bạn mong đợi.
- Việc cảnh báo xuất hiện tại lần cấp phát sau hoặc muộn hơn không có nghĩa allocation mới đó gây leak.
- Không phải mọi implementation/resource hoặc mọi đường thao tác đều tạo trace chi tiết như nhau, nhất là khi mức tracking thấp.

Đây là công cụ chẩn đoán **bổ trợ**, không phải cơ chế thay cho `retain/release`.

## 5. Bốn cấp độ leak detection

Netty 4.x cung cấp enum `ResourceLeakDetector.Level` với bốn mức thường gặp:

| Level | Cơ chế | Điểm mạnh | Chi phí/ràng buộc |
| --- | --- | --- | --- |
| `DISABLED` | Tắt theo dõi | Giảm overhead của detector | Có thể bỏ lỡ leak |
| `SIMPLE` | Theo dõi theo sampling, ít chi tiết | Phù hợp để bật với overhead thấp hơn | Khó xác định nhánh ownership từ stack record |
| `ADVANCED` | Sampling kèm lịch sử truy cập chi tiết hơn | Có thêm stack trace, `touch(hint)` và các record để truy nguyên | Tốn CPU/memory hơn SIMPLE |
| `PARANOID` | Theo dõi mọi allocation đủ điều kiện, cùng thông tin chi tiết | Có ích khi tái hiện leak hiếm trong test/staging | Overhead lớn, thường không phù hợp bật lâu dài trên tải production |

**Không ghi cứng tỷ lệ lấy mẫu** vào logic vận hành nếu chưa đối chiếu phiên bản Netty đang dùng. Tỷ lệ, số lượng record lưu giữ và chi tiết cảnh báo có thể thay đổi theo Netty version, cấu hình và implementation.

### 5.1. Cấu hình bằng JVM property

Đặt trước khi ứng dụng khởi tạo allocator/Netty resources:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Ví dụ dùng trong JVM chạy service:

~~~text
java -Dio.netty.leakDetection.level=advanced -jar app.jar
~~~

Các giá trị thường dùng là `disabled`, `simple`, `advanced`, `paranoid`. Cần xác nhận cách cấu hình được hỗ trợ trong **phiên bản Netty thực tế của dự án**.

### 5.2. Cấu hình qua API (khi có quyền kiểm soát startup)

~~~java
import io.netty.util.ResourceLeakDetector;

public final class LeakDetectionSetup {
    public static void configureBeforeNettyAllocations() {
        ResourceLeakDetector.setLevel(
            ResourceLeakDetector.Level.ADVANCED);

        System.out.println(
            "Leak detector level: " + ResourceLeakDetector.getLevel());
    }
}
~~~

`setLevel` là **cấu hình toàn cục của tiến trình/JVM**, không phải chế độ riêng cho một Channel hay một test. Vì vậy:

- Ưu tiên đặt trong startup, **trước khi các ByteBuf cần theo dõi được cấp phát**.
- Không thay đổi level liên tục giữa các request hoặc giữa các test đang chạy song song.
- Với production, chọn mức có chi phí chấp nhận được; tăng `ADVANCED`/`PARANOID` có kiểm soát để điều tra rồi hạ lại theo quy trình.
- Không xem việc thay level sau allocation là hành động hồi tố: resource cũ có thể không sở hữu tracker tương ứng.

**Khuyến nghị vận hành:** Bắt đầu với mức thấp có khả năng phát hiện, tăng `ADVANCED` trong staging hoặc một phần tải để lấy dấu vết, chỉ dùng `PARANOID` khi cần tái hiện có giới hạn và có giám sát overhead.

## 6. Đọc cảnh báo leak để tìm đúng nhánh lỗi

Một cảnh báo có thể chứa thông điệp đại ý:

~~~text
LEAK: ByteBuf.release() was not called before it's garbage-collected.
Recent access records:
  #...: touch(hint = "after-frame-decode")
  #...: ...
Created at:
  ...
~~~

Đây chỉ là **hình thức log minh họa**, không phải một output đã chạy, và Netty có thể dùng bố cục khác theo version/level/logger. Một số mức theo dõi không có `Recent access records`.

### 6.1. Đọc từng loại thông tin

| Thành phần log | Câu hỏi cần hỏi |
| --- | --- |
| Loại tài nguyên, ví dụ `ByteBuf` | Đây là bộ đệm inbound, outbound, frame view hay container? |
| `Created at` / allocation stack | Ai tạo resource hoặc tạo thêm owner? |
| `Recent access records` | Buffer đã đi qua những điểm nào của pipeline/task? |
| `touch(hint)` | Mốc ownership gần nhất mà ứng dụng tự ghi là gì? |
| Các thông báo `release()/retain()` nếu có | Có mất cân bằng số owner hoặc nhánh lỗi chưa giải phóng không? |
| Channel/request correlation metadata | Những kết nối, yêu cầu hoặc thế hệ giao thức nào liên quan? |

**Quan trọng:** Stack trace “truy cập cuối cùng” **không nhất thiết là vị trí gây leak**. Nơi gây leak có thể là **nhánh không bao giờ chạy** `release()`: exception bị nuốt, timeout thiếu cleanup, task bị hủy hoặc một queue bị bỏ rơi.

### 6.2. Phân tích một chuỗi dấu vết

~~~text
allocation / frame created
    |
touch("stage=receive")
    |
touch("stage=validated")
    |
touch("stage=queued")
    |
  [Không còn dấu vết "stage=dequeued" hoặc "stage=released"]
~~~

Đây là **manh mối**: buffer có thể đã bị giữ trong queue rồi mất owner, hoặc task xử lý queue không chạy/không giải phóng. Nhưng log không chứng minh ngay rằng queue chính là thủ phạm. Bạn cần đối chiếu counter enqueue/dequeue, nhánh timeout/cancel, việc retain trước enqueue và finally release khi task kết thúc.

## 7. touch() có tác dụng gì và không có tác dụng gì?

Netty `ByteBuf` là một `ReferenceCounted` object, hỗ trợ:

~~~java
ByteBuf touched1 = buf.touch();
ByteBuf touched2 = buf.touch("stage=after-validation");
~~~

Hai lời gọi trên **không**:

- tăng hoặc giảm `refCnt`;
- tạo một owner mới;
- giải phóng memory;
- bảo đảm resource đang được theo dõi;
- đảm bảo cảnh báo xuất hiện ngay lập tức.

Chúng chỉ cho leak-tracking mechanism **cơ hội ghi thêm dấu mốc truy cập**, hữu ích nhất khi theo dõi chi tiết có bật.

### 7.1. ReferenceCountUtil.touch hỗ trợ message tổng quát

Nếu handler có thể nhận `ByteBuf`, `DatagramPacket` hoặc một `ReferenceCounted` object khác, dùng `ReferenceCountUtil.touch(msg, hint)`:

~~~java
import io.netty.util.ReferenceCountUtil;

ReferenceCountUtil.touch(msg, "stage=business-input");
~~~

`ReferenceCountUtil.touch` kiểm tra loại resource phù hợp và không yêu cầu bạn ép mọi message về `ByteBuf`. Điều này hữu ích khi pipeline còn truyền `String` hoặc POJO thông thường không reference-counted.

**Đừng đưa dữ liệu nhạy cảm vào hint.** Không ghi token, mật khẩu, payload, email người dùng hay raw authorization headers. Leak detector có thể giữ hint/stack record và xuất chúng ra log. Chỉ nên dùng các mốc ngắn như `stage=decoded`, `handler=auth`, ID không nhạy cảm hoặc mã correlation được phép ghi log.

### 7.2. Đặt touch tại ranh giới ownership

| Ranh giới | Hint gợi ý | Điều cần đo/kiểm tra kèm |
| --- | --- | --- |
| Vừa tạo ByteBuf | `stage=allocated` | Source allocator, refCnt ban đầu |
| Sau khi nhận từ upstream | `stage=inbound-received` | Kiểu message, Channel ID |
| Sau validation, trước forward | `stage=inbound-forward` | Handler sau có tiêu thụ/release? |
| Trước khi `retain` và enqueue | `stage=queue-enqueue` | Số reference được tạo, queue size |
| Khi task bắt đầu | `stage=queue-dequeue` | Task có chạy và có đường finally? |
| Trước outbound write | `stage=outbound-submit` | Có forward promise và ownership? |
| Trước release ở nhánh cleanup | `stage=cleanup-release` | Có đủ một release cho owner tương ứng? |

**Chọn ít mốc nhưng có ý nghĩa**, thay vì gọi `touch` trong mọi vòng lặp byte-level. Sampling và overhead của stack record phải được cân nhắc, nhất là dưới tải cao.

## 8. Instrument pipeline bằng handler ghi dấu vết

Handler dưới đây ghi dấu cho những message reference-counted khi chúng đi qua ranh giới inbound/outbound. Nó **không giữ buffer**, không đọc payload và không thay đổi readerIndex.

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class OwnershipTouchHandler extends ChannelDuplexHandler {

    private static String hint(
            ChannelHandlerContext ctx, String stage) {
        return "stage=" + stage
            + ", channel=" + ctx.channel().id().asShortText();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ReferenceCountUtil.touch(
            msg, hint(ctx, "inbound-forward"));

        // Bàn giao ownership cho handler phía TAIL.
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {
        ReferenceCountUtil.touch(
            msg, hint(ctx, "outbound-forward"));

        // Bàn giao message và GIỮ nguyên ChannelPromise.
        ctx.write(msg, promise);
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        ctx.flush();
    }
}
~~~

Khi dùng với TCP line protocol:

~~~java
ch.pipeline()
    .addLast("touchWire", new OwnershipTouchHandler())
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new BusinessHandler());
~~~

`BusinessHandler` là lớp do ứng dụng triển khai. `OwnershipTouchHandler` đứng gần HEAD:

- Ở chiều inbound, nó thường nhìn thấy `ByteBuf` trước decoder.
- Ở chiều outbound từ business, nó thường thấy `ByteBuf` sau `StringEncoder`, vì outbound đi ngược từ business về HEAD.
- Nếu có `SslHandler`, đặt trước hay sau TLS quyết định touch áp lên ciphertext hay plaintext buffer và có thể thay đổi chuỗi resource được quan sát.

**Cần phân biệt:** Encoder tạo một ByteBuf outbound **mới**, không nhất thiết là buffer inbound ban đầu. Một hint của inbound buffer không tự động đi theo một Java `String` rồi xuất hiện trong outbound ByteBuf. Mỗi resource reference-counted có vòng đời riêng; muốn nối một request qua các tài nguyên, dùng correlation ID ở cấp ứng dụng **bên cạnh** touch hints.

### 8.1. Vì sao không log từng buffer một cách đồng bộ?

Log tất cả message/stack trên worker EventLoop có thể tăng độ trễ của **nhiều Channel cùng worker**. Trong quá trình điều tra, ưu tiên trace có sampling, ID tối giản, metrics theo loại lỗi/handler và một khoảng thời gian thu thập có giới hạn. **Đừng biến việc tìm leak thành nguyên nhân gây EventLoop starvation.**

## 9. Những kiểu leak hay gặp và cách sửa

### 9.1. Handler nhận ByteBuf rồi quên release

**Sai:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isInvalid(msg)) {
        // Sai: msg bị tiêu thụ, không chuyển tiếp, không release.
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

**Đúng khi chủ động loại message:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (isInvalid(msg)) {
        ReferenceCountUtil.touch(msg, "stage=invalid-discard");
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
~~~

`isInvalid` là hàm do ứng dụng định nghĩa, phải tránh thay đổi không chủ ý các chỉ số của ByteBuf. Nếu `isInvalid` tự nó có thể ném exception, cần thiết kế đường cleanup cho trường hợp đó. Một cách thực tế là tách validate và xử lý lỗi sao cho **mọi nhánh dừng propagation đều release message đang giữ**, nhưng không release sau khi đã chuyển ownership.

### 9.2. Forward rồi release trùng

**Sai:**

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // SAI: đã bàn giao ownership.
}
~~~

Khi handler phía sau tiêu thụ hoặc Netty decoder release buffer, lệnh thứ hai có thể gây double-release hoặc use-after-release. Điều này **không phải loại lỗi leak detector được thiết kế để phát hiện trực tiếp**; thường phải đọc `IllegalReferenceCountException` và kiểm tra ownership.

### 9.3. SimpleChannelInboundHandler và echo ByteBuf

`SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release message sau `channelRead0`. Khi gửi lại chính buffer inbound, phải tạo một reference cho outbound.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class SafeByteBufEcho
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        msg.touch("stage=echo-before-retain");

        // Tạo quyền sở hữu cho outbound pipeline.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

Sau khi callback kết thúc, input owner của `SimpleChannelInboundHandler` được auto-release; reference giữ thêm thuộc quyền sở hữu outbound. Không có `retain()`, buffer có thể bị giải phóng trước khi transport hoàn tất.

**Lưu ý:** `SimpleChannelInboundHandler` có thể cấu hình autoRelease khác mặc định. Hãy xem constructor/hợp đồng của handler thực tế; đừng luôn giả định mọi `ChannelInboundHandlerAdapter` tự release (nó không làm vậy).

### 9.4. Duplex handler bỏ rơi một outbound write

**Sai:**

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    if (reject(msg)) {
        return; // Sai: message bị giữ, promise treo.
    }
    ctx.write(msg, promise);
}
~~~

**Đúng:**

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    if (reject(msg)) {
        ReferenceCountUtil.touch(msg, "stage=outbound-rejected");
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IllegalArgumentException(
            "Outbound message rejected"));
        return;
    }
    ctx.write(msg, promise);
}
~~~

`reject` là chính sách ứng dụng. Nếu bạn tự chặn một outbound message, không thể chỉ `return`: phải **giải phóng dữ liệu đang sở hữu và hoàn tất promise thất bại**. Một `ChannelFuture` ghi thành công cũng **không phải ACK nghiệp vụ của đối tác**; đừng giữ buffer vô hạn để chờ điều đó.

### 9.5. retainedSlice/retainedDuplicate bị bỏ quên

~~~java
ByteBuf parent = Unpooled.copiedBuffer(
    "ABCDEFG", StandardCharsets.US_ASCII);

ByteBuf child = parent.retainedSlice(2, 3); // CDE
try {
    // Xử lý child; nó đã có thêm reference riêng.
    child.touch("stage=child-owned");
    System.out.println(child.toString(StandardCharsets.US_ASCII));
} finally {
    child.release(); // Giải phóng ownership của retained child.
    parent.release(); // Giải phóng ownership ban đầu của parent.
}
~~~

`slice`/`duplicate` thường không tăng `refCnt`; `retainedSlice`/`retainedDuplicate` tạo reference bổ sung. Nếu mất dấu owner của retained view, parent có thể được giữ sống và không quay về pool đúng lúc.

**Không dùng thứ tự release trong ví dụ như luật chung:** Nếu parent đã chuyển ownership cho một handler khác, chính handler đó phải release; nhánh hiện tại chỉ release **những reference thực sự do nó sở hữu**.

## 10. Task bất đồng bộ: nơi leak thường ẩn lâu

Một handler có thể gửi message sang executor để xử lý blocking. Đây là đường có rủi ro vì callback Netty kết thúc trước khi task chạy, task có thể bị hủy, queue bị từ chối hoặc Channel đóng.

### 10.1. Mẫu dễ kiểm soát: copy một payload có giới hạn

Với frame nhỏ và giới hạn kích thước rõ ràng, **copy sang byte[]** thường dễ quản lý hơn retained ByteBuf:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.Executor;

final class SnapshotThenOffload
        extends SimpleChannelInboundHandler<ByteBuf> {

    private static final int MAX_REQUEST_BYTES = 64 * 1024;
    private final Executor workPool;

    SnapshotThenOffload(Executor workPool) {
        this.workPool = workPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        int size = msg.readableBytes();
        if (size > MAX_REQUEST_BYTES) {
            ctx.close();
            return; // SimpleChannelInboundHandler auto-release input.
        }

        byte[] snapshot = new byte[size];
        msg.getBytes(msg.readerIndex(), snapshot); // Không tiến index.

        workPool.execute(() -> {
            // performWork là logic ứng dụng, có thể blocking,
            // KHÔNG chạy trên EventLoop.
            String result = performWork(snapshot);

            ctx.executor().execute(() -> {
                if (ctx.channel().isActive()) {
                    // Pipeline cần StringEncoder ở phía HEAD.
                    ctx.writeAndFlush(result);
                }
            });
        });
    }
}
~~~

`performWork` là phương thức do ứng dụng triển khai. Code trên là khung minh họa ownership, **chưa phải mẫu production hoàn chỉnh**: phải bắt `RejectedExecutionException`, xử lý exception/cancellation/timeout, giới hạn queue và in-flight tasks, kiểm soát response ordering và Channel close. Nhưng **byte[] snapshot không phụ thuộc refCnt của ByteBuf inbound**, nên callback có thể auto-release input an toàn.

### 10.2. Nếu cần zero-copy: retained view phải có cleanup

Một pattern khi offload buffer reference-counted:

~~~java
ByteBuf retained = msg.retainedDuplicate();
retained.touch("stage=offload-submit");

try {
    executor.execute(() -> {
        try {
            retained.touch("stage=offload-start");
            processRetainedBuffer(retained); // Hàm ứng dụng.
        } finally {
            retained.touch("stage=offload-release");
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    // Task không được chấp nhận, ta vẫn giữ ownership.
    retained.release();
    throw rejected;
}
~~~

Đoạn này giả định `msg` đang được handler auto-release hoặc owner inbound sẽ release reference của mình đúng lúc; `retainedDuplicate` tạo ownership riêng cho task. **Vẫn còn tình huống đặc biệt:** task đã được queue chấp nhận nhưng **bị hủy trước khi chạy**, ví dụ shutdown executor trả về các Runnable chưa được thực thi. Khi đó `finally` trong task **không chạy** và reference có thể leak. Production cần task wrapper có cleanup trên cancellation, drain queue khi shutdown, deadline và cơ chế bảo đảm release đúng một lần.

Không giữ một `ByteBuf` trong closure bất đồng bộ rồi dùng nó sau khi callback của `SimpleChannelInboundHandler` auto-release, trừ khi đã copy hoặc retain đúng.

### 10.3. Sơ đồ các đường phải cleanup

~~~mermaid
flowchart TD
    In["Nhận ByteBuf"] --> Retain["Tạo ownership cho task"]
    Retain --> Submit{"Submit executor"}
    Submit -->|"Rejected"| R1["Release ngay"]
    Submit -->|"Accepted"| Queue["Trong bounded queue"]
    Queue --> Run{"Task chạy?"}
    Run -->|"Có"| Work["try processing"]
    Work --> Finally["finally: release"]
    Run -->|"Không: cancel/shutdown"| Cleanup["Cancellation/queue cleanup: release"]
    R1 --> End["refCnt cân bằng"]
    Finally --> End
    Cleanup --> End
~~~

**Điểm kiểm toán:** Đếm số lần tạo owner, số task được nhận/từ chối/hủy/hoàn thành và số đường release. Không cố “chữa leak” bằng `System.gc()` hay ngủ đợi leak detector: điều đó che lấp vấn đề ownership và có thể làm service chậm thêm.

## 11. Leak trong decoder, message-to-message và composite buffers

### 11.1. ByteToMessageDecoder và cumulation

`ByteToMessageDecoder` quản lý buffer tích lũy các mảnh TCP chưa đủ frame. Người viết decoder cần làm theo hợp đồng của `decode(ctx, in, out)`:

- Nếu chưa đủ header/payload: **return**, không giữ raw `in` vào field khác và không chặn EventLoop.
- Nếu tạo một output reference-counted từ vùng input, phải bảo đảm **ownership của output**. Ví dụ `readRetainedSlice(n)` phù hợp khi output sống độc lập sau callback.
- Không tùy tiện `release(in)`; `ByteToMessageDecoder` quản lý cumulation theo vòng đời riêng.
- Khi Channel đóng hoặc decoder bị remove, phải hiểu xử lý dữ liệu còn dở và callback cleanup; không tự suy ra nó luôn hủy hoặc phát tất cả partial frames.

~~~java
// Bên trong ByteToMessageDecoder.decode(...) sau khi đã
// xác định có đủ n byte cho một frame:
ByteBuf frame = in.readRetainedSlice(n);
frame.touch("stage=decoder-output");
out.add(frame); // Bàn giao ownership của frame cho downstream.
~~~

Nếu thay bằng `readSlice(n)` nhưng downstream giữ view sau khi cumulation bị release, có thể gây use-after-release. Nếu dùng `copy(n)` thì tăng chi phí bộ nhớ/CPU nhưng có storage riêng. **Không dùng code này nếu `n` chưa được validate** và có giới hạn, vì client có thể gửi prefix độ dài khổng lồ.

### 11.2. MessageToMessageDecoder / Encoder

Các lớp `MessageToMessageDecoder` và `MessageToMessageEncoder` có hợp đồng quản lý message đầu vào, bao gồm auto-release ở những đường xử lý tương ứng. Nếu một decoder/encoder chuyển tiếp **cùng reference-counted object** thay vì object mới, cần làm rõ việc `retain()` để output có ownership hợp lệ sau khi input được release.

Ví dụ minh họa khi muốn pass-through chính ByteBuf qua một `MessageToMessageDecoder<ByteBuf>`:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    out.add(msg.retain());
}
~~~

Dùng `retain()` vì lớp codec có thể giải phóng input sau callback. Nếu tạo một POJO mới không reference-counted, không cần retain chính buffer input khi chỉ sao chép thông tin cần thiết vào POJO.

### 11.3. CompositeByteBuf và thành phần con

`CompositeByteBuf` có thể gom nhiều `ByteBuf` thành một vùng dữ liệu logic. Khi thêm components, phải đọc kỹ hợp đồng API được dùng: một số thao tác **chuyển ownership của component** vào composite. Nếu sau khi bàn giao bạn vẫn release component như thể đang sở hữu nó, có thể gây double-release. Nếu composite bị bỏ quên, các component còn được nó giữ cũng không được trả lại đúng lúc.

Khi debug composite leak, kiểm tra cả **nơi tạo composite**, **nơi chuyển ownership các components** và **nơi release composite**; không chỉ tìm lệnh release trên buffer con.

## 12. Leak detector và EmbeddedChannel: kiểm thử đúng loại

`EmbeddedChannel` rất hữu ích để kiểm thử pipeline, nhưng **không nên assert rằng leak detector sẽ in log sau một lần `writeInbound` rồi gọi GC**. Cơ chế leak tracking có sampling và GC không quyết định được thời điểm. Thay vào đó, unit test nên assert **refCnt, inbound/outbound ownership và cleanup** một cách trực tiếp.

### 12.1. JUnit 5: kiểm tra retain, release và touch

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReferenceOwnershipTest {

    @Test
    void touchDoesNotChangeReferenceCount() {
        ByteBuf buffer = Unpooled.buffer(8);
        try {
            assertEquals(1, buffer.refCnt());

            buffer.touch("stage=created");
            ReferenceCountUtil.touch(buffer, "stage=validated");

            assertEquals(1, buffer.refCnt());
        } finally {
            buffer.release();
        }
        assertEquals(0, buffer.refCnt());
    }

    @Test
    void inboundAutoReleaseConsumesOneOwnership() {
        final int[] bytesSeen = {0};
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    bytesSeen[0] += msg.readableBytes();
                }
            });

        ByteBuf input = Unpooled.wrappedBuffer(new byte[]{1, 2, 3});
        try {
            assertFalse(ch.writeInbound(input));
            assertEquals(3, bytesSeen[0]);
            assertEquals(0, input.refCnt());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void retainedEchoTransfersOwnershipToOutbound() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.writeAndFlush(msg.retain());
                }
            });

        ByteBuf input = Unpooled.wrappedBuffer(new byte[]{7, 8});
        try {
            assertFalse(ch.writeInbound(input));
            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals(2, response.readableBytes());
                assertEquals(1, response.refCnt());
            } finally {
                response.release(); // Test nhận ownership outbound.
            }
            assertEquals(0, input.refCnt());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void retainedSliceHasAnOwnerAfterParentRelease() {
        ByteBuf parent = Unpooled.wrappedBuffer(
            new byte[]{10, 20, 30, 40});
        ByteBuf view = parent.retainedSlice(1, 2);

        try {
            assertEquals(2, parent.refCnt());
            parent.release();
            assertEquals(1, view.refCnt());
            assertEquals(20, view.readUnsignedByte());
            assertEquals(30, view.readUnsignedByte());
        } finally {
            view.release();
        }
        assertEquals(0, parent.refCnt());
    }
}
~~~

**Diễn giải:**

- `touch()` không làm `refCnt` thay đổi.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định giải phóng input sau `channelRead0`; test thấy `refCnt==0` nếu không retain/forward.
- Echo bằng `msg.retain()` tạo ownership cho outbound. Sau khi handler auto-release input, test lấy ByteBuf qua `readOutbound()` và phải release nó.
- `retainedSlice` chia sẻ memory nhưng đã giữ thêm reference, nên view tiếp tục hợp lệ sau khi owner của parent release một lần.
- `finishAndReleaseAll()` giải phóng message còn trong queue; nó không thay thế release những buffer đã lấy ra khỏi queue.

### 12.2. Test từ chối outbound không để promise treo

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RejectedWriteOwnershipTest {
    @Test
    void rejectingWriteFailsPromiseAndReleasesMessage() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new ChannelDuplexHandler() {
                @Override
                public void write(
                        ChannelHandlerContext ctx,
                        Object msg, ChannelPromise promise) {
                    ReferenceCountUtil.release(msg);
                    promise.tryFailure(
                        new IllegalArgumentException("Rejected by policy"));
                }
            });

        ByteBuf buffer = Unpooled.buffer(4).writeInt(42);
        try {
            ChannelFuture result = ch.writeAndFlush(buffer);
            assertTrue(result.isDone());
            assertFalse(result.isSuccess());
            assertEquals(0, buffer.refCnt());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Test này chứng minh được **đường cleanup khi reject**, không cần tạo leak có chủ đích rồi đợi log. Khi handler tự từ chối write, nó phải fail promise và release message đang giữ; còn khi forward write, chỉ gọi `ctx.write(msg,promise)` và **không release thêm**.

### 12.3. Thứ EmbeddedChannel không chứng minh

| Có thể kiểm thử xác định | Cần phương pháp khác |
| --- | --- |
| `refCnt` trước/sau retain/release | Leak report có được in ngay khi GC hay không |
| Handler forward hay consume message | Tỷ lệ sampling thực tế trong hệ thống production |
| ByteBuf outbound có được test release | Tổng direct memory dưới tải nhiều giờ |
| Exception/reject/cancel có đường cleanup | Các race giữa network I/O, nhiều executor và socket thật |
| Frame decoder giữ/chuyển ownership đúng | TLS handshake, throughput, latency của EventLoop trên transport thực |

Nếu cần kiểm chứng leak detector thực sự ghi trace, có thể dựng một **bài test tích hợp cô lập** với mức `ADVANCED` hoặc `PARANOID` và logger được cấu hình để thu cảnh báo. Không dùng một unit test CI dựa vào `System.gc()` và khoảng ngủ cố định để phán xét “không có leak”.

## 13. Quy trình truy tìm leak trong một ứng dụng Netty

Khi phát hiện bộ nhớ tăng hoặc cảnh báo leak, đi theo quy trình có thứ tự:

### Bước 1 — Xác định hiện tượng

Phân biệt **direct memory tăng do allocator pool giữ vùng nhớ để tái sử dụng**, **queue giữ object hợp lệ quá lâu**, và **reference-counted resource bị bỏ quên**. Một số liệu RAM tăng **không tự chứng minh leak**. Thu thập metrics của pooled/direct allocation, queue size, Channel count, request in-flight và cảnh báo leak.

### Bước 2 — Xác định môi trường và level

Ghi lại phiên bản Netty, JVM options, mức `ResourceLeakDetector.getLevel()`, transport, TLS, quy mô tải và khoảng thời gian sự cố. Nếu chỉ thấy warning ở `SIMPLE`, cân nhắc tái hiện tại staging với `ADVANCED` hoặc `PARANOID` trong phạm vi đủ nhỏ.

### Bước 3 — Đọc hint và trace

Tìm các mốc ownership quan trọng: **allocation**, **forward**, **enqueue**, **dequeue**, **outbound submit**, **cleanup**. Không lộ nội dung request nhạy cảm trong hint/log; correlation ID có thể dùng dạng ngắn đã được phê duyệt.

### Bước 4 — Lập bảng quyền sở hữu theo từng nhánh

| Nhánh | Owner được tạo | Owner được kết thúc thế nào? |
| --- | --- | --- |
| Request hợp lệ | Inbound ownership | Forward sang decoder/business hoặc release khi tiêu thụ |
| Validation lỗi | Inbound ownership | Release rồi báo lỗi/đóng |
| Handler ném exception | Ownership hiện tại | Cleanup trong nhánh exception |
| Enqueue task async | `retain`/retained view hoặc copy | Release khi task hoàn tất |
| Executor reject | Owner chưa được giao | Release ngay |
| Task bị cancel trước khi chạy | Owner nằm trong queue | Cancellation handler release |
| Timeout | Owner của request/task | Cancel/cleanup và release |
| Channel đóng | Các task/queue liên quan | Dọn theo ownership, không chỉ close Channel |
| Outbound write bị reject | Outbound ownership | Release và fail promise |
| Test đọc outbound | Test ownership | `release()` sau assertion |

### Bước 5 — Tạo reproduction nhỏ

Đưa một pipeline tối giản vào `EmbeddedChannel`, lặp các nhánh:

- Frame hợp lệ.
- Frame sai, exception giữa decode.
- Client đóng khi frame chưa đủ.
- Executor reject/task cancel.
- Channel đã đóng khi async reply về.
- Outbound write bị từ chối.
- `retainedSlice` được tạo rồi một owner không release.

Đầu tiên assert `refCnt` một cách xác định. Chỉ sau đó mới dùng leak detector ở mức cao để bổ sung thông tin chẩn đoán nếu cần.

### Bước 6 — Sửa nguồn gốc, không sửa triệu chứng

Nếu queue không có đường cancel, bổ sung cleanup cho task pending. Nếu handler chặn write nhưng không release/fail promise, sửa cả hai. Nếu `SimpleChannelInboundHandler` đã auto-release nhưng business tiếp tục giữ ByteBuf, dùng copy hoặc retain đúng ownership. Tránh thêm `release` ngẫu nhiên ở nhiều handler.

### Bước 7 — Chạy hồi quy và quan sát lại

Kiểm tra cả đường thành công/lỗi/timeout/shutdown. Quan sát direct memory và số lượng active Channels dưới workload phù hợp; xác nhận metrics ổn định theo mô hình pool, không đòi “bộ nhớ luôn về 0”. Việc không thấy thêm leak warning không phải bằng chứng tuyệt đối rằng không còn leak, đặc biệt khi level chỉ lấy mẫu.

## 14. Quan sát production mà không làm hệ thống chậm hơn

Một chiến lược thực tế nên cân bằng giữa khả năng truy vết và overhead:

| Môi trường | Phương án thường phù hợp |
| --- | --- |
| Local development | `ADVANCED`; `PARANOID` khi cần tái hiện có giới hạn |
| CI unit tests | Chủ yếu assert `refCnt` và cleanup xác định; có thể chạy riêng bộ test leak detector |
| Staging/soak tests | `ADVANCED`/`PARANOID` có kiểm soát tải, giữ log/metrics đủ quan sát |
| Production bình thường | Mức thấp có overhead phù hợp với hệ thống, theo phiên bản Netty |
| Incident production | Tăng mức theo phạm vi/cửa sổ điều tra đã cân nhắc CPU/memory/logging |

Những việc cần tránh:

- Bật `PARANOID` trên tất cả instance ở tải lớn mà không đo overhead.
- Ghi hint chứa payload/token/PII hoặc tham chiếu tới object lớn, làm tăng memory retention do chính hint.
- Dùng log đồng bộ trong `channelRead` hoặc `decode` cho mỗi byte.
- Bật/tắt `ResourceLeakDetector.setLevel` liên tục ở các thread khác nhau.
- Gọi `System.gc()`/`Thread.sleep()` trong production để “thúc” cảnh báo.
- Coi release một lần trong `channelInactive` là đủ cho mọi task async đang tồn tại: task có thể giữ thêm retained reference riêng.

Khi tăng mức detector cho một incident, cần có **mốc kết thúc thu thập**, chính sách lưu log và kiểm tra lại hệ thống sau khi trả cấu hình về mức vận hành bình thường.

## 15. TLS, UDP và codec có thể làm đường ownership phức tạp hơn

### 15.1. TLS

`SslHandler` có thể nhận ciphertext ByteBuf và phát plaintext ByteBuf khác, đồng thời tạo ra outbound ciphertext khi mã hóa. Vì vậy trace ở trước/sau TLS có thể liên quan **nhiều resource** và loại ByteBuf khác nhau.

~~~text
Inbound:
transport ByteBuf ciphertext
    -> SslHandler
    -> plaintext ByteBuf
    -> frame decoder
    -> request object

Outbound:
reply object
    -> message encoder
    -> plaintext ByteBuf
    -> SslHandler
    -> ciphertext ByteBuf
    -> transport
~~~

Đừng suy luận “ByteBuf inbound không còn trong business handler thì chắc bị leak”: codec và TLS có thể tiêu thụ input hợp lệ rồi tạo output khác. Phải theo dõi ownership theo **từng resource**, không chỉ theo request ID.

### 15.2. UDP DatagramPacket

Với UDP, inbound thường là `DatagramPacket`, một reference-counted holder chứa `ByteBuf` payload và metadata sender/recipient. `ReferenceCountUtil.touch(packet,hint)` hữu ích cho việc đánh dấu ownership của **toàn message holder**. Nếu dùng `SimpleChannelInboundHandler<DatagramPacket>`, mặc định packet được auto-release sau callback; muốn gửi lại hoặc giữ `content()` sau callback phải thiết kế retain/copy đúng.

Đừng chỉ kiểm tra `msg instanceof ByteBuf` trong một handler chung rồi bỏ quên quyền sở hữu của `DatagramPacket`. UDP giữ ranh giới datagram, nhưng vẫn có thể xảy ra leak do queue/task/encoder tùy chỉnh.

## 16. Bài tập thực hành và câu hỏi tự đánh giá

**Bài A — Sơ đồ ownership.** Một `ByteBuf` có `refCnt=1` được đưa vào handler A, A gọi `ctx.fireChannelRead(msg)`, handler B tiêu thụ rồi release. Lập bảng owner ở mỗi bước. Nếu A release ngay sau forward thì lỗi gì có thể xảy ra?

**Bài B — touch có làm retain không?** Tạo `Unpooled.buffer(8)`, gọi `touch()`, `touch("stage=validated")` và `ReferenceCountUtil.touch(...)`. Assert `refCnt` vẫn bằng 1. Sau đó gọi `release()` và assert bằng 0.

**Bài C — đọc leak report.** Một cảnh báo có hint cuối `stage=queue-enqueue` nhưng không thấy `stage=queue-dequeue`. Liệt kê ít nhất ba giả thuyết khả dĩ, các metrics cần kiểm chứng và một test có thể bác bỏ từng giả thuyết.

**Bài D — outbound reject.** Viết `ChannelDuplexHandler.write` chỉ chấp nhận ByteBuf có payload ngắn. Với message bị từ chối, release và fail `ChannelPromise`. Dùng `EmbeddedChannel` xác minh future thất bại, `refCnt=0` và outbound queue rỗng.

**Bài E — retained view.** Tạo parent ByteBuf, lấy `retainedSlice`, release parent và tiếp tục đọc view. Sau đó release view. Vì sao `slice` thường không thể thay `retainedSlice` khi view sống lâu hơn parent?

**Bài F — task bị hủy.** Một handler `retain` trước khi submit executor; executor chấp nhận task nhưng shutdown trước khi task chạy. Thiết kế task wrapper/cancellation hook bảo đảm release đúng một lần cho cả hoàn tất, reject, cancel và shutdown.

**Bài G — decoder.** Trong `ByteToMessageDecoder`, bạn muốn phát một ByteBuf frame zero-copy sang handler sau. So sánh `readSlice(n)` và `readRetainedSlice(n)`; chỉ ra owner sau `out.add(frame)` và các test cần có.

**Bài H — staging incident.** Leak chỉ xuất hiện ở khoảng 0,1% request. Xây kế hoạch tăng leak detection ở một số instance staging, chọn hint có tính an toàn thông tin, đo overhead và viết điều kiện kết thúc điều tra.

Câu hỏi tự đánh giá:

1. Vì sao leak detector có thể không báo mặc dù queue đang giữ rất nhiều ByteBuf?
2. `ADVANCED` khác `SIMPLE` ở loại thông tin và overhead thế nào?
3. `PARANOID` có phải luôn nên bật trong production không?
4. `touch()` có tăng `refCnt` hay release buffer không?
5. Tại sao stack trace cuối trong leak report không nhất thiết là dòng gây leak?
6. `SimpleChannelInboundHandler<ByteBuf>` auto-release ảnh hưởng gì đến việc echo?
7. Khi một outbound handler từ chối write, cần xử lý gì ngoài release message?
8. Unit test `EmbeddedChannel` nên assert gì để không phụ thuộc GC?
9. Nếu một task đã enqueue nhưng bị cancel trước khi chạy, `finally` trong Runnable có chạy không?
10. Vì sao TLS và codec có thể tạo ra nhiều ByteBuf cho một request?

## 17. Checklist review code quản lý tham chiếu

- [ ] Mỗi `retain`/retained view có owner rõ và release đúng một lần.
- [ ] Handler chỉ quan sát rồi forward **không release cùng ownership** đã bàn giao.
- [ ] Handler tiêu thụ ByteBuf/DatagramPacket có cleanup ở success/error/timeout.
- [ ] `SimpleChannelInboundHandler` và `MessageToMessageDecoder/Encoder` được dùng đúng auto-release contract.
- [ ] `ByteToMessageDecoder` không tự release cumulation buffer.
- [ ] Output derived ByteBuf còn sống đúng lifetime; dùng `readRetainedSlice` khi cần.
- [ ] Duplex handler khi reject outbound phải release message và fail promise.
- [ ] Async executor có bounded queue và cleanup khi reject/cancel/shutdown.
- [ ] Close Channel có đường hủy/dọn in-flight requests theo ownership riêng.
- [ ] `touch(hint)` dùng tại các ranh giới hữu ích, không chứa dữ liệu nhạy cảm.
- [ ] Leak detection level được đặt từ startup và có giám sát overhead.
- [ ] Không phụ thuộc GC/sleep để viết unit test chống leak.
- [ ] Có `EmbeddedChannel` test cho refCnt trước/sau, inbound auto-release, outbound echo và retainedSlice.
- [ ] Có test khi exception, partial frame, client disconnect, task timeout và shutdown.
- [ ] Không nhầm bộ nhớ được pool giữ hợp lệ với một leak đã được chứng minh.
- [ ] Không chặn EventLoop bằng logging/sleep/wait khi điều tra.

## 18. Tài liệu tham khảo

- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — reference counting, retain, release, ownership và leak detection.
- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — `refCnt`, `retain`, `release`, `touch`, `retainedSlice`.
- [Netty ReferenceCounted API](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html) — hợp đồng vòng đời tài nguyên.
- [Netty ReferenceCountUtil API](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html) — `touch(Object,hint)` và `release(Object)`.
- [Netty ResourceLeakDetector API](https://netty.io/4.1/api/io/netty/util/ResourceLeakDetector.html) — detector, levels và API cấu hình.
- [Netty ResourceLeakDetector.Level API](https://netty.io/4.1/api/io/netty/util/ResourceLeakDetector.Level.html) — `DISABLED`, `SIMPLE`, `ADVANCED`, `PARANOID`.
- [Netty SimpleChannelInboundHandler API](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html) — auto-release semantics.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation và output ownership.
- [Netty ChannelDuplexHandler API](https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html) — outbound write/promise/flush.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử handler và ownership.

**Kết luận:** Để xử lý thất thoát tham chiếu trong Netty, trước tiên cần xác định **ai sở hữu từng `ByteBuf` và khi nào ownership được chuyển hoặc kết thúc**. `ResourceLeakDetector` giúp tìm tài nguyên không được release; `touch(hint)` tạo mốc truy vết ở ranh giới pipeline/queue/task; `EmbeddedChannel` giúp kiểm chứng các nhánh cleanup một cách xác định. Kết hợp ba công cụ này với chính sách bounded queue, timeout, xử lý cancellation và quan sát production có giới hạn overhead sẽ đáng tin cậy hơn việc chỉ dựa vào một stack trace leak. Các ví dụ là minh họa theo API Netty 4.x; chưa thay thế Content QA chuyên môn hoặc kiểm thử tích hợp thực tế.
