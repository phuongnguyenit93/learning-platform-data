# Ownership của buffer khi đi qua pipeline bất đồng bộ

Trong một pipeline bất đồng bộ, producer có thể tạo dữ liệu xong và trả về trước khi consumer thực sự đọc hoặc gửi dữ liệu đó. Nếu producer tái sử dụng buffer ngay sau khi enqueue, consumer có thể đọc phải nội dung mới đã ghi đè lên dữ liệu cũ. Nếu producer giải phóng buffer trước completion callback, consumer có thể truy cập vùng nhớ đã được trả về pool. Ngược lại, nếu mỗi stage giữ buffer nhưng không có quy tắc release rõ ràng, bộ nhớ heap/direct tăng dần và pool cạn dù công việc đã hoàn tất.

Vấn đề cốt lõi là **ownership**: ai chịu trách nhiệm giữ buffer hợp lệ, ai được phép sửa nội dung, và thời điểm nào quyền sở hữu được chuyển giao hoặc kết thúc. Với pipeline có nhiều stage, callback, retry, fan-out và cancellation, cần một hợp đồng ownership rõ ở từng ranh giới bất đồng bộ.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm ở đây là quản lý lifetime của buffer qua pipeline, tránh use-after-release, double release, mutation race và memory leak.

## 1. Vì sao ownership quan trọng trong pipeline async?

Một pipeline thường có các bước:

~~~text
Producer -> Encode -> Queue -> Worker -> Network/File I/O -> Completion
~~~

Các bước này có thể chạy trên những thread khác nhau và không kết thúc cùng lúc. Producer có thể enqueue một buffer rồi tiếp tục xử lý request khác; worker chỉ đọc buffer sau đó; network write có thể hoàn tất ở callback sau khi method gửi đã return.

Nếu không xác định ownership, bốn lỗi phổ biến xuất hiện:

- **Use-after-release:** consumer đọc buffer sau khi owner đã trả buffer về pool hoặc release reference cuối cùng.
- **Mutation race:** producer ghi đè hoặc thay đổi vùng nhớ trong lúc consumer đang đọc.
- **Double release:** hai stage cùng nghĩ mình là owner cuối và giải phóng một resource hai lần.
- **Leak:** một stage giữ reference/lease sau khi công việc kết thúc, khiến buffer không được trả về pool.

Với direct buffer hoặc buffer pool, lỗi ownership có thể làm tăng native memory mà heap dump không thể hiện đầy đủ. Với heap buffer, leak có thể giữ object graph lớn và làm tăng GC pressure.

## 2. Phân biệt buffer, view và vùng nhớ backing

Trong Java NIO, `ByteBuffer` có position, limit, capacity và mark. Các thuộc tính này điều khiển cách đọc/ghi của một view, nhưng không phải lúc nào cũng đại diện cho vùng nhớ độc lập.

| API | Vùng nhớ | Trạng thái position/limit |
|---|---|---|
| `duplicate()` | Chia sẻ nội dung backing buffer | Position/limit độc lập |
| `slice()` | Chia sẻ vùng nội dung còn lại | View mới bắt đầu tại position hiện tại |
| `asReadOnlyBuffer()` | Chia sẻ nội dung, view chỉ đọc | Position/limit độc lập |
| `ByteBuffer.allocate()` | Vùng nhớ heap mới | Buffer mới |
| `ByteBuffer.allocateDirect()` | Vùng nhớ direct mới | Buffer mới |
| `ByteBuffer.wrap(array)` | Dùng chung mảng được truyền vào | Buffer view trên mảng đó |

`duplicate()` và `slice()` không copy byte. Thay đổi nội dung qua view này có thể được nhìn thấy qua view khác. `asReadOnlyBuffer()` ngăn ghi qua chính view đó, nhưng code khác vẫn có thể sửa backing storage qua một view có quyền ghi.

Do đó, không được xem duplicate/slice là bản sao độc lập để chuyển sang thread khác nếu producer vẫn có thể sửa nội dung. Muốn snapshot độc lập, phải copy vào vùng nhớ mới hoặc chuyển ownership backing storage theo một contract rõ ràng.

### 2.1. Position/limit không phải ownership

Hai view có thể có position khác nhau nhưng vẫn cùng trỏ tới một vùng nhớ. Một thread gọi `clear()`, `flip()` hoặc `compact()` trên view của nó không nhất thiết thay đổi position của view khác; tuy nhiên, nếu hai view cùng truy cập nội dung, mutation vẫn có thể race.

`ByteBuffer` không được thiết kế để nhiều thread cùng sửa state hoặc content mà không có đồng bộ. Tạo `duplicate()` giúp tách position/limit, không tự làm nội dung thread-safe.

### 2.2. Pool buffer có lease riêng

Nếu buffer đến từ pool, việc trả buffer thường là kết thúc lease. Một `slice()` còn sống vẫn có thể tham chiếu backing storage của buffer gốc. Nếu pool tái sử dụng backing storage trong khi slice còn được consumer dùng, dữ liệu sẽ bị ghi đè.

Vì vậy, lease của vùng nhớ gốc phải sống ít nhất bằng lifetime dài nhất của mọi view đang sử dụng nó. Nếu nhiều consumer cùng giữ view, cần reference counting hoặc một cơ chế join/completion để biết lúc nào tất cả đã xong.

## 3. Ownership, borrowing và sharing

Có ba cách truyền buffer qua một ranh giới:

| Cách | Ý nghĩa | Trách nhiệm |
|---|---|---|
| Transfer ownership | Stage hiện tại chuyển quyền sở hữu cho stage tiếp theo | Sender ngừng dùng; receiver chịu trách nhiệm release |
| Borrow | Stage khác chỉ mượn đọc/ghi trong một scope xác định | Borrower không được giữ buffer sau khi scope kết thúc |
| Shared ownership | Nhiều stage cùng giữ quyền sử dụng | Mỗi owner có reference/lease riêng và phải release đúng một lần |

Transfer thường đơn giản nhất cho pipeline tuyến tính. Borrow phù hợp với lời gọi đồng bộ. Shared ownership cần reference count, lease token hoặc cơ chế quản lý lifetime tương đương.

Quy tắc nên được ghi ngay trong API:

1. Hàm nhận buffer có lấy ownership không?
2. Nếu lấy ownership, caller có được tiếp tục dùng buffer không?
3. Nếu chỉ borrow, lifetime tối đa của lời gọi là bao lâu?
4. Nếu chia sẻ, mỗi consumer nhận reference bằng cách nào?
5. Ai release khi enqueue thất bại, task bị reject hoặc operation bị cancel?
6. Ai release khi callback không được gọi do shutdown hoặc lỗi framework?

Không để câu trả lời phụ thuộc vào suy đoán của người gọi.

Ownership transfer cũng cần **safe publication**. Dùng queue thread-safe, `Executor`, completion stage hoặc cơ chế đồng bộ có memory-visibility contract để các thao tác ghi buffer trước khi submit được consumer nhìn thấy. Một queue tự viết không đồng bộ có thể chuyển reference nhưng không bảo đảm visibility. Sau khi handoff, producer vẫn phải ngừng mutation trừ khi contract cho phép chia sẻ mutable state có đồng bộ.

## 4. Transfer ownership qua queue bất đồng bộ

Với queue bất đồng bộ, enqueue thành công thường là điểm chuyển quyền sở hữu:

~~~text
Before enqueue:
Producer owns buffer

Enqueue accepted:
Producer transfers ownership to queue

Worker dequeues:
Queue transfers ownership to worker

Worker completes:
Worker releases buffer or transfers to next stage
~~~

Nếu enqueue bị từ chối, ownership vẫn thuộc producer; producer phải release hoặc retry theo policy. Không được vừa trả buffer về pool vừa để queue giữ buffer đó.

Một API có thể thể hiện rõ contract:

~~~java
// Nếu trả true, queue nhận ownership và sẽ release khi xử lý xong.
// Nếu trả false, caller vẫn sở hữu buffer.
boolean offerOwned(BufferLease lease);
~~~

Tên API và tài liệu phải làm rõ hành vi khi ném exception. Nếu queue nhận ownership trước khi ném exception, caller không được release lần nữa. Một contract dễ kiểm soát là chỉ chuyển ownership khi method trả thành công; khi reject/throw trước acceptance, ownership vẫn ở caller.

### 4.1. Ví dụ với queue bounded

~~~java
boolean submit(BufferLease lease) {
    if (!queue.offer(lease)) {
        return false; // Caller vẫn sở hữu lease.
    }
    return true; // Queue đã nhận ownership.
}

void workerLoop() {
    BufferLease lease = queue.take();
    try {
        process(lease.buffer());
    } finally {
        lease.close(); // Worker release sau khi xử lý.
    }
}
~~~

Đây là pseudocode dùng `BufferLease` để biểu diễn ownership; `BufferLease` cần được triển khai theo pool/reference-count contract của ứng dụng. Trong production, xử lý thêm interruption, queue shutdown, task exception và drain queue để mọi lease đã accepted đều có đường cleanup.

## 5. JDK ByteBuffer không có reference counting tích hợp

`ByteBuffer` không cung cấp `retain()`/`release()` như một số thư viện networking. Với heap buffer, GC thu hồi object khi không còn reference. Với direct buffer, thời điểm giải phóng native memory không được điều khiển bằng `ByteBuffer.close()` vì API chuẩn không có close như vậy; việc thu hồi phụ thuộc implementation/JVM và Cleaner/GC.

Nếu dùng pool direct buffer, pool thường cấp một wrapper/lease riêng. Caller phải trả lease theo API pool, không tự suy luận từ việc object ByteBuffer đã ra khỏi scope.

Một pattern đơn giản là chuyển ownership:

~~~java
BufferLease lease = bufferPool.acquire();
try {
    fill(lease.buffer());
    if (queue.offer(lease)) {
        // Queue sở hữu lease từ đây.
        lease = null;
    }
} finally {
    if (lease != null) {
        lease.close();
    }
}
~~~

Ví dụ giả định `queue.offer()` chỉ nhận ownership khi trả `true` và không giữ lease nếu trả `false` hoặc ném exception. Nếu API queue có contract khác, phải điều chỉnh cleanup tương ứng. Đặt biến lease thành `null` chỉ để biểu diễn ownership đã chuyển; không phải kỹ thuật quản lý memory tự thân.

## 6. Reference counting hoạt động như thế nào?

Reference counting theo dõi số owner còn quyền sử dụng một vùng nhớ. Khi tạo resource, ref count thường bắt đầu ở 1. Mỗi lần chia sẻ thêm một owner, tăng count trước khi handoff. Mỗi owner release đúng một lần khi hoàn tất. Khi count về 0, backing storage có thể được giải phóng hoặc trả về allocator.

Ví dụ:

~~~text
Allocate buffer: refCnt = 1 (Producer)
        |
        | retain for Worker A
        v
refCnt = 2
        |
        | retain for Worker B
        v
refCnt = 3
        |
        +---- Producer release ----> refCnt = 2
        |
        +---- Worker A release ----> refCnt = 1
        |
        +---- Worker B release ----> refCnt = 0
                                      |
                                      v
                               Storage reclaimable
~~~

Các invariant quan trọng:

- Không handoff cho owner mới trước khi retain/reserve reference cho owner đó.
- Mỗi retain phải có đúng một release tương ứng.
- Không release cùng một lease hai lần.
- Không đọc/ghi sau khi owner đã release reference của mình.
- Không dùng `refCnt()` như khóa đồng bộ hoặc check-then-release giữa nhiều thread.

Ref count có thể là atomic trong thư viện, nhưng điều đó không làm nội dung buffer thread-safe. Nó chỉ quản lý lifetime của storage; đồng bộ truy cập byte vẫn là trách nhiệm của ứng dụng.

## 7. Netty ByteBuf: retain, release và derived view

Netty `ByteBuf` có reference counting. Các API như `retain()` tăng reference count; `release()` giảm count. Khi count về 0, buffer được trả về allocator/pool hoặc giải phóng theo implementation.

Các view như `slice()` và `duplicate()` chia sẻ vùng nhớ và reference count. Các biến thể retained như `retainedSlice()` và `retainedDuplicate()` tạo view đồng thời tăng reference count để view có thể sống độc lập qua một ranh giới ownership mới.

Không giả định mọi API tạo view đều tự retain. Đọc contract của method cụ thể:

| API | Tác dụng lifetime |
|---|---|
| `slice()` / `duplicate()` | Tạo derived view nhưng không tự thêm ownership reference |
| `retainedSlice()` / `retainedDuplicate()` | Tạo derived view và tăng reference count |
| `retain()` | Tăng reference count cho một owner mới |
| `release()` | Trả reference của owner hiện tại |
| `touch(hint)` | Có thể gắn hint hỗ trợ leak detection; không thay đổi ownership |

### 7.1. Chuyển ByteBuf sang worker bất đồng bộ

Trong ví dụ này, handler kế thừa `SimpleChannelInboundHandler<ByteBuf>`, loại handler mặc định release inbound message sau khi `channelRead0` kết thúc. Worker cần giữ dữ liệu sau khi handler return, nên tạo một retained view trước khi submit:

~~~java
final class DecodeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor worker;

    DecodeHandler(Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ByteBuf workerView = msg.retainedDuplicate();

        try {
            worker.execute(() -> {
                try {
                    decodeAndStore(workerView);
                } finally {
                    workerView.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Task chưa được nhận: handler trả reference vừa retain.
            workerView.release();
            throw rejected;
        }
    }
}
~~~

`retainedDuplicate()` tạo view có index độc lập và tăng reference count trên storage dùng chung. Khi `channelRead0` kết thúc, `SimpleChannelInboundHandler` release reference inbound ban đầu; worker view vẫn hợp lệ vì đã giữ reference riêng. Khi worker hoàn tất, `finally` release reference của worker.

Ví dụ giả định executor tuân theo contract chuẩn: nếu `execute()` ném `RejectedExecutionException`, task chưa được nhận/chạy. Với executor tùy biến có hành vi khác, cần contract handoff rõ. Nếu task được nhận rồi, worker là owner và phải release kể cả khi decode ném exception.

### 7.2. Nếu handler không auto-release

Với `ChannelInboundHandlerAdapter`, handler tự chịu trách nhiệm release hoặc forward inbound message theo Netty ownership rules. Không sao chép ví dụ `SimpleChannelInboundHandler` sang adapter mà quên release reference inbound ban đầu.

Luôn xác định framework nào đang sở hữu message tại mỗi callback. Một handler có thể:

- Forward message sang handler tiếp theo và chuyển ownership.
- Consume message rồi release.
- Retain một reference cho công việc async, sau đó release reference nhận ban đầu theo contract handler.

Không vừa forward ownership vừa release như thể message đã được consume.

## 8. Fan-out: một buffer, nhiều consumer

Fan-out xảy ra khi một payload được gửi tới nhiều nhánh: ghi log, parse, compress, persist hoặc gửi tới nhiều subscriber. Mỗi nhánh phải có một quyền sử dụng riêng.

Với reference-counted buffer:

1. Tạo retained view/reference cho từng nhánh trước khi submit.
2. Chuyển mỗi reference cho đúng nhánh.
3. Mỗi nhánh release trong `finally` khi hoàn tất.
4. Nếu một nhánh bị reject, release reference dành riêng cho nhánh đó.
5. Producer release reference ban đầu sau khi đã hoàn tất handoff.

~~~java
ByteBuf logView = source.retainedDuplicate();
ByteBuf parseView = source.retainedDuplicate();

submitOwned(logQueue, logView);       // Queue nhận ownership nếu accepted.
submitOwned(parseQueue, parseView);   // Queue thứ hai nhận ownership.

source.release(); // Producer trả reference ban đầu sau khi handoff.
~~~

`submitOwned` ở ví dụ là helper cần định nghĩa contract: nếu queue reject trước khi nhận ownership, helper phải release view hoặc trả quyền lại caller; không được bỏ reference. Nếu lệnh submit đầu tiên thành công nhưng lệnh thứ hai thất bại, nhánh đầu vẫn sở hữu reference của nó; nhánh hai phải cleanup độc lập.

Nếu nhiều nhánh cần sửa nội dung, retained view không tạo bản copy. Các nhánh sẽ nhìn thấy mutation của nhau. Khi cần isolation, copy dữ liệu cho nhánh cần sửa hoặc dùng immutable payload.

## 9. Async network/file write: giữ buffer đến completion

Một method gửi dữ liệu có thể return trước khi I/O hoàn tất. Buffer phải còn hợp lệ và không bị tái sử dụng trong suốt operation.

### 9.1. Non-blocking SocketChannel

Với `SocketChannel` ở non-blocking mode, lời gọi `write(buffer)` là một lần ghi đồng bộ vào channel nhưng có thể chỉ ghi một phần hoặc trả 0. Khi method return, buffer vẫn thuộc caller; caller giữ phần `remaining()` và đăng ký `OP_WRITE` để tiếp tục gửi sau.

Không release buffer chỉ vì lần gọi `write()` đầu tiên đã return. Chỉ release khi buffer đã được tiêu thụ hết hoặc connection bị đóng và phần còn lại bị discard.

### 9.2. AsynchronousSocketChannel và AsynchronousFileChannel

Với API async nhận `ByteBuffer` và completion handler/future, buffer được sử dụng bởi operation đang chạy. Không mutate, clear, compact, tái sử dụng hoặc trả buffer về pool cho tới khi operation hoàn tất theo contract API.

Nếu write chỉ hoàn tất một phần, phần còn lại vẫn cần được gửi tiếp. Cần serialize các write trên cùng channel theo contract của API; không khởi chạy nhiều write cùng lúc lên cùng buffer.

Pseudo-flow:

~~~text
Acquire buffer lease
      |
Fill and flip
      |
Start async write
      |
      +---- success, bytes remain ----> schedule next write
      |
      +---- success, no bytes remain -> release lease
      |
      +---- failure/cancel -----------> wait until operation is quiescent,
                                       then release/cleanup once
~~~

Với asynchronous operation, callback completion là ranh giới quan trọng. Nếu API có thể callback cả success lẫn failure, dùng một state/owner duy nhất để đảm bảo cleanup đúng một lần. Nếu timeout chỉ báo caller ngừng chờ nhưng underlying I/O vẫn chạy, chưa được recycle buffer.

## 10. Cancellation và timeout không tự kết thúc ownership

Cancel một `Future` hoặc timeout một request không nhất thiết dừng operation đang sử dụng buffer. Operation có thể:

- Đã vào native I/O và chỉ kết thúc khi OS trả về.
- Đang chạy callback trên executor.
- Đang ở queue và chưa được worker nhận.
- Đã bị cancel nhưng callback cleanup chưa chạy.
- Không hỗ trợ interruption/cancellation thực sự.

Do đó, ownership phải gắn với trạng thái operation thực tế, không chỉ trạng thái Future.

Một quy trình an toàn:

1. Đánh dấu task không nhận thêm dữ liệu.
2. Yêu cầu cancellation qua API hỗ trợ.
3. Nếu task chưa được nhận, queue owner lấy task ra và cleanup.
4. Nếu task đang chạy, chờ worker/I/O kết thúc hoặc xác nhận abort.
5. Chỉ sau khi không còn consumer truy cập buffer mới release lease/reference.
6. Ghi nhận cleanup pending nếu operation không thể dừng trong deadline.

Không để request timeout release buffer trong khi worker vẫn đọc. Đây là use-after-release dù caller đã nhận lỗi timeout.

## 11. Retry: giữ hay chuyển ownership?

Retry thường cần giữ payload để thử lại, nhưng không nên tạo thêm một reference vô hạn cho mỗi lần retry.

Chọn một trong hai mô hình:

- **Một owner giữ payload:** retry scheduler giữ lease cho tới khi success, permanent failure hoặc retry budget hết.
- **Mỗi attempt nhận lease riêng:** scheduler retain/clone reference trước mỗi attempt và release sau khi attempt kết thúc.

Khi attempt thất bại, phải biết buffer còn nguyên và có thể replay không. Nếu operation đã mutate position/content hoặc đã gửi một phần stream, retry toàn bộ payload có thể sai. Dùng immutable source, duplicate view với position riêng hoặc tạo lại chunk từ nguồn.

Đặt giới hạn retry count, deadline và số byte payload đang giữ cho retry queue. Không giữ payload lớn vô thời hạn khi backend lỗi; chuyển sang durable storage hoặc fail theo policy nếu nghiệp vụ cho phép.

## 12. Streaming và chunk ownership

Với file lớn hoặc response stream, không materialize toàn bộ nội dung thành một buffer. Dùng chunk có kích thước giới hạn:

~~~text
Read source chunk
      |
Acquire bounded buffer
      |
Fill chunk
      |
Transfer lease to async consumer
      |
Wait for completion / backpressure
      |
Reuse buffer after release
      |
Read next chunk
~~~

Chỉ đọc chunk tiếp theo khi pipeline còn capacity. Nếu producer đọc nhanh hơn consumer, queue chunk sẽ tăng và giữ nhiều buffer. Backpressure phải đi ngược tới nguồn đọc: pause file/network read, giảm demand hoặc reject sớm.

Giới hạn cả:

- Số buffer đang in-flight.
- Tổng byte đang in-flight.
- Kích thước tối đa mỗi chunk.
- Số task đang chờ callback.
- Thời gian buffer được giữ.

Giới hạn số buffer mà không giới hạn byte có thể vẫn giữ quá nhiều memory nếu chunk size lớn. Ngược lại, byte budget mà không có item cap có thể bị hàng nghìn buffer nhỏ tạo object overhead.

## 13. Bounded queue và memory budget

Mỗi buffer đang chờ giữ một phần heap/off-heap. Tính tổng pending bytes:

\[
\text{inFlightBytes}
=
\sum_{\text{owned buffers}}\text{capacity hoặc retained bytes}
\]

Chọn `capacity` hay `remaining` tùy vùng nhớ thực sự bị giữ. Với pooled buffer, một slice nhỏ có thể giữ cả backing allocation lớn; khi đó tính theo retained allocation size thay vì chỉ số byte logic của slice. Nếu nhiều view cùng tham chiếu một backing allocation, tính vùng nhớ vật lý đó một lần trong memory budget, dù mỗi view vẫn có lease/reference lifetime riêng.

Admission control nên reserve byte budget trước khi cấp phát buffer lớn hoặc trước khi đọc chunk vào bộ nhớ. Nếu chỉ kiểm tra sau khi producer đã materialize payload, heap đã bị tiêu thụ trước khi queue từ chối.

Khi budget hết:

- Pause producer.
- Chờ consumer release buffer.
- Reject task mới với lỗi quá tải có thể retry.
- Drop/coalesce dữ liệu chỉ khi semantics cho phép.
- Không cấp phát thêm buffer để chứa các buffer đang chờ.

Queue cần bounded theo cả số item và byte. Đặt deadline cho thời gian chờ admission để task không giữ request context vô thời hạn.

## 14. Buffer pooling và reset state

Khi trả buffer về pool, cần xác nhận:

- Không còn consumer nào giữ view/reference.
- Không còn async I/O đang đọc/ghi buffer.
- Buffer không còn gắn với callback hoặc queue.
- Position/limit được reset theo contract của pool.
- Nội dung nhạy cảm được xóa nếu yêu cầu bảo mật.
- Direct/reference-counted memory được release đúng API.

Không reset `position`, `limit` hoặc ghi đè nội dung trong lúc consumer khác vẫn dùng. Reset state không giải quyết lifetime; phải xác nhận ownership đã kết thúc trước.

Với pooled ByteBuffer, buffer trả về có thể được cấp ngay cho request khác. Một stale reference từ task cũ khi đó sẽ đọc dữ liệu của request mới, gây lỗi khó tái hiện và có thể làm lộ dữ liệu giữa tenant.

## 15. Exception, rejection và shutdown

Mọi đường kết thúc phải có cleanup:

| Tình huống | Owner chịu trách nhiệm |
|---|---|
| Enqueue thành công | Queue/worker nhận ownership theo contract |
| Enqueue bị reject | Producer giữ ownership và release hoặc retry |
| Worker xử lý thành công | Worker release hoặc transfer tiếp |
| Worker ném exception | Worker release trong `finally` |
| Executor reject task | Submitter release reference đã reserve cho task |
| Async I/O success | Completion handler release sau khi hết dữ liệu |
| Async I/O failure | Operation owner cleanup sau khi I/O ngừng dùng buffer |
| Cancellation khi task còn trong queue | Queue/cancellation coordinator lấy task và cleanup |
| Shutdown | Coordinator drain queue, chờ operation đang chạy và release resource |

Khi shutdown, không chỉ gọi `queue.clear()` nếu queue đang sở hữu buffer. Phải lấy từng item ra và release lease/reference. Nếu worker đang xử lý, chờ nó hoàn tất hoặc abort theo contract rồi mới cleanup.

Tránh cleanup cả ở cancellation handler và completion callback mà không có guard. Dùng ownership state hoặc atomic terminal transition để chỉ một nhánh được quyền release.

## 16. Metrics và chẩn đoán buffer leak

Theo dõi:

| Nhóm | Metric |
|---|---|
| Capacity | Pooled buffers total/idle/in-use |
| Memory | Heap, direct memory, pooled allocator bytes |
| Pipeline | In-flight buffers, in-flight bytes, queue depth |
| Lifetime | Buffer hold duration p50/p95/p99, oldest outstanding lease |
| Reference count | Retain/release imbalance hoặc leak detector reports nếu framework hỗ trợ |
| Throughput | Bytes produced/consumed per second |
| Backpressure | Producer pause duration, rejected enqueue, admission wait |
| Async I/O | Pending writes, completion latency, cancelled operations |
| Cleanup | Release count, double-release errors, shutdown leftovers |

Nếu heap ổn định nhưng direct memory tăng, kiểm tra direct buffer pool, Netty allocator và các lease chưa release. Nếu số buffer in-use tăng cùng queue depth, tìm consumer chậm hoặc callback không hoàn tất. Nếu buffer count ổn định nhưng memory tăng, xem retained allocation size và các view giữ backing storage lớn.

Trong Netty, bật leak detection ở mức phù hợp môi trường để phát hiện buffer không release. Leak detector có overhead và sampling tùy mức; không thay thế ownership contract hoặc metrics production.

## 17. Test ownership qua mọi đường kết thúc

Test không chỉ đường thành công. Với mỗi stage, kiểm tra:

1. Enqueue thành công và worker release đúng một lần.
2. Queue đầy và producer vẫn giữ quyền cleanup.
3. Executor reject ngay sau khi retain.
4. Worker ném exception.
5. Fan-out có một nhánh thành công, một nhánh reject.
6. Async write hoàn tất một phần rồi tiếp tục.
7. Async write lỗi hoặc channel đóng.
8. Timeout xảy ra nhưng I/O vẫn còn chạy.
9. Cancellation trước khi worker nhận task.
10. Cancellation khi worker đang đọc buffer.
11. Shutdown khi queue còn item và khi I/O đang pending.
12. Buffer được trả về pool rồi cấp cho consumer khác; không còn stale reference.

Có thể dùng poison pattern hoặc dữ liệu sequence number trong test để phát hiện mutation/reuse sớm. Với reference-counted buffer, xác minh count cuối cùng về 0 và không có `IllegalReferenceCountException`; không dựa vào việc chỉ nhìn `refCnt()` trong một thời điểm để chứng minh thread safety.

## 18. Những sai lầm thường gặp

1. **Enqueue xong tái sử dụng buffer ngay:** consumer async có thể đọc dữ liệu đã bị ghi đè.
2. **Xem `duplicate()`/`slice()` là deep copy:** các view vẫn chia sẻ backing storage.
3. **Nghĩ read-only view làm dữ liệu immutable:** view khác vẫn có thể mutate vùng nhớ chung.
4. **Release ngay khi Future cancel:** underlying operation có thể vẫn đang dùng buffer.
5. **Retain sau khi đã submit:** worker có thể chạy và release trước khi retain xảy ra.
6. **Quên release khi executor reject:** reference được retain nhưng task không bao giờ chạy.
7. **Release trong cả callback và cancellation path:** double release.
8. **Dùng ref count như thread synchronization:** reference count không bảo vệ nội dung.
9. **Không cleanup queue khi shutdown:** buffer vẫn bị giữ dù worker đã dừng.
10. **Chỉ giới hạn số item:** tổng byte có thể vượt memory budget.
11. **Chỉ giới hạn byte logic:** slice nhỏ có thể giữ backing allocation lớn.
12. **Copy payload ở mọi stage:** allocation và memory bandwidth tăng không cần thiết.
13. **Chia sẻ mutable buffer giữa fan-out branches:** mutation race và dữ liệu không nhất quán.
14. **Trả pooled buffer khi view còn sống:** request khác có thể ghi đè vùng nhớ consumer cũ đang đọc.
15. **Không đo hold duration:** khó tìm stage giữ buffer lâu bất thường.

## 19. Checklist ownership cho pipeline bất đồng bộ

- Mỗi buffer/lease có owner rõ tại từng thời điểm.
- API ghi rõ transfer, borrow hay shared ownership.
- Enqueue chỉ chuyển ownership khi acceptance được xác nhận.
- Queue reject và executor reject có đường cleanup rõ.
- ByteBuffer view được hiểu đúng là chia sẻ backing storage.
- Không mutate/recycle buffer khi async consumer còn sử dụng.
- Reference-counted buffer retain trước handoff và release đúng một lần.
- Mỗi nhánh fan-out có reference/lease riêng.
- Async I/O giữ buffer tới completion, kể cả partial write.
- Timeout/cancel không được xem là operation termination nếu I/O vẫn chạy.
- Retry có ownership và byte budget rõ.
- Queue bounded theo cả item count và bytes.
- Producer có backpressure trước khi cấp phát payload lớn.
- Shutdown drain queue và xử lý operation pending trước cleanup.
- Metrics theo dõi in-flight bytes, hold duration, direct memory và release failures.
- Test bao gồm success, exception, rejection, cancellation, fan-out và shutdown.

Ownership rõ ràng biến buffer thành một tài nguyên có lifetime kiểm soát được qua pipeline bất đồng bộ. Khi mỗi lần handoff xác định owner mới, mỗi reference có đúng một release, producer tôn trọng backpressure và buffer chỉ được tái sử dụng sau completion thực sự, ứng dụng tránh được use-after-release, mutation race, double release và rò rỉ heap/off-heap memory.
