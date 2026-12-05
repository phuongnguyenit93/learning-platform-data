# Reference counting và retain-release trong thư viện như Netty

Netty quản lý nhiều buffer bằng reference counting để giải phóng bộ nhớ một cách xác định khi ứng dụng không còn sử dụng. Một đối tượng ByteBuf thường bắt đầu với reference count bằng 1. Mỗi lần một owner cần giữ tài nguyên lâu hơn hoặc chuyển thêm quyền sử dụng cho một owner khác, reference count phải được tăng bằng retain; mỗi owner phải giảm đúng một reference bằng release khi hoàn tất.

Quy tắc quan trọng nhất là ownership: tại mọi thời điểm phải biết ai đang chịu trách nhiệm release buffer. Khi chuyển buffer qua pipeline, queue hoặc asynchronous task, quyền sở hữu cần được chuyển giao rõ ràng. Nếu release quá sớm, code khác có thể truy cập bộ nhớ đã được giải phóng; nếu quên release, direct memory hoặc pooled buffer có thể bị giữ lại lâu dài.

## 1. Vì sao Netty dùng reference counting?

Java garbage collector quản lý vòng đời object Java, nhưng không trực tiếp biết thời điểm ứng dụng đã ngừng sử dụng native memory mà một object đang đại diện. Netty ByteBuf có thể dùng heap memory hoặc direct memory. Direct buffer thường liên quan đến native memory và có thể được tái sử dụng bởi allocator.

Reference counting cho phép giải phóng logical resource ngay khi số owner còn lại bằng 0, thay vì chờ GC xác định object wrapper không còn reachable.

### 1.1. GC và reference count là hai cơ chế khác nhau

| Cơ chế | Theo dõi điều gì | Khi nào tài nguyên được giải phóng |
| --- | --- | --- |
| Java GC | Object Java còn reachable hay không | Khi collector thu gom object không còn reachable |
| Netty reference count | Số quyền sở hữu đang hoạt động của resource | Khi release làm reference count về 0 |
| Pooled allocator | Vùng memory được allocator quản lý và tái sử dụng | Khi buffer được release, vùng memory có thể quay về pool |
 
Một ByteBuf có thể vẫn còn Java reference nhưng đã có reference count bằng 0. Khi đó object wrapper còn tồn tại nhưng nội dung không còn hợp lệ để truy cập. Ngược lại, nếu ứng dụng quên release, GC có thể thu gom wrapper muộn hơn và leak detector mới phát hiện sau đó; điều này không thay thế việc release đúng.

### 1.2. Reference counting không đồng nghĩa với pooling

Reference counting xác định khi nào một resource không còn owner. Pooling là chiến lược giữ lại vùng memory hoặc instance để tái sử dụng. Netty có thể kết hợp cả hai: release làm buffer hết reference, sau đó allocator pooled có thể tái sử dụng vùng memory thay vì trả ngay về hệ điều hành.

Dù dùng PooledByteBufAllocator hay UnpooledByteBufAllocator, ứng dụng vẫn phải release mọi buffer mà mình sở hữu theo contract.

## 2. Mô hình refCnt, retain và release

Với một ByteBuf mới được cấp phát, reference count thường bắt đầu bằng 1.

~~~java
ByteBuf buffer = ctx.alloc().buffer();
System.out.println(buffer.refCnt()); // 1
~~~

Các thao tác chính:

- refCnt(): đọc số reference hiện tại.
- retain(): tăng reference count và trả về cùng object.
- retain(increment): tăng theo số lượng chỉ định.
- release(): giảm một reference; trả về true nếu reference count về 0 và resource được giải phóng.
- release(decrement): giảm theo số lượng chỉ định.
- touch(hint): thêm thông tin gợi ý cho leak detector; không thay đổi reference count.

Ví dụ:

~~~java
ByteBuf buffer = ctx.alloc().buffer();
buffer.writeBytes(payload);

buffer.retain();       // refCnt: 2
buffer.release();      // refCnt: 1
buffer.release();      // refCnt: 0, resource được giải phóng
~~~

Mỗi lần retain phải có một release tương ứng. Không được release nhiều hơn số reference đã sở hữu. Gọi release khi count đã bằng 0 hoặc truy cập buffer sau khi giải phóng có thể gây IllegalReferenceCountException.

### 2.1. Reference count là số owner, không phải số biến Java

Hai biến Java cùng trỏ đến một ByteBuf không tự động tạo ra hai reference:

~~~java
ByteBuf first = ctx.alloc().buffer();
ByteBuf second = first;

System.out.println(first.refCnt()); // vẫn là 1
~~~

first và second là hai alias của cùng object. Nếu một biến release mà biến kia vẫn dùng, biến còn lại có thể truy cập buffer đã hết reference. Tạo thêm biến không đồng nghĩa retain thêm quyền sở hữu.

### 2.2. Mỗi owner release đúng một lần

Một cách suy nghĩ hữu ích:
- Buffer mới tạo có một owner.
- Khi owner chuyển hẳn buffer cho component khác, owner cũ không release nữa; component nhận chịu trách nhiệm release.
- Khi owner cũ vẫn cần dùng sau khi chuyển cho owner mới, phải retain thêm một reference.
- Mỗi owner release đúng một reference khi hoàn tất.

Không dùng refCnt để thay thế ownership contract. Kiểu kiểm tra “nếu refCnt lớn hơn 0 thì release” có thể che giấu lỗi double-release hoặc race condition.

## 3. Ownership khi tạo và dùng ByteBuf

Code tự cấp phát buffer thường sở hữu reference ban đầu và phải release nếu không chuyển quyền sở hữu cho nơi khác.

~~~java
ByteBuf buffer = ctx.alloc().buffer();
try {
    buffer.writeBytes(payload);
    process(buffer);
} finally {
    buffer.release();
}
~~~

Mẫu này phù hợp khi process sử dụng buffer đồng bộ và không giữ nó sau khi return.

### 3.1. ByteBuf không phải AutoCloseable

ByteBuf không triển khai AutoCloseable theo cách có thể dùng trực tiếp với try-with-resources. Dùng try-finally hoặc một abstraction lease riêng để bảo đảm release trên cả đường success và exception.

~~~java
ByteBuf buffer = allocator.buffer();
try {
    encode(buffer);
    sendOrProcess(buffer);
} finally {
    ReferenceCountUtil.release(buffer);
}
~~~

Đoạn code chỉ đúng nếu sendOrProcess không nhận ownership và không giữ buffer sau khi trả về. Nếu method chuyển buffer sang pipeline hoặc task bất đồng bộ, cần xác định rõ nơi nào chịu trách nhiệm release.

### 3.2. Dùng safeRelease trong cleanup

ReferenceCountUtil.release(obj) release object nếu object hỗ trợ reference counting. ReferenceCountUtil.safeRelease(obj) thực hiện cleanup an toàn hơn trong một số nhánh xử lý lỗi, không để lỗi release che lấp lỗi gốc.

safeRelease không phải cách thay thế ownership rõ ràng. Dùng nó trong cleanup khi cần tránh exception phụ, nhưng vẫn phải bảo đảm mỗi reference chỉ được release một lần.

## 4. Chuyển ownership qua Netty pipeline

Netty pipeline truyền message qua nhiều handler. Khi handler chuyển message sang handler tiếp theo, cần hiểu handler hiện tại có tự động release message hay không.

Hai kiểu handler thường gặp có semantics khác nhau:
- ChannelInboundHandlerAdapter không tự động release message inbound.
- SimpleChannelInboundHandler thường tự động release message được chấp nhận sau khi callback channelRead0 kết thúc, nếu autoRelease bật (mặc định thường bật).

### 4.1. ChannelInboundHandlerAdapter

Với ChannelInboundHandlerAdapter, handler nhận ownership của message và phải quyết định:
- Xử lý rồi release.
- Chuyển message cho handler tiếp theo và chuyển ownership.
- Giữ message để xử lý bất đồng bộ, trong trường hợp đó cần giữ reference hợp lệ và release sau khi hoàn tất.

Ví dụ chuyển thẳng sang handler kế tiếp:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
}
~~~

Trong trường hợp này, quyền sở hữu được chuyển cho pipeline phía sau. Handler hiện tại không release thêm sau khi đã chuyển.

Nếu handler tiêu thụ message mà không chuyển tiếp:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        process(msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Nếu message không reference-counted, ReferenceCountUtil.release sẽ không làm giảm reference count của nó.

### 4.2. SimpleChannelInboundHandler tự động release

SimpleChannelInboundHandler có thể tự động release message sau khi channelRead0 hoàn tất. Điều này thuận tiện khi handler chỉ xử lý message trong callback đồng bộ.

Hành vi này phụ thuộc cấu hình autoRelease của handler. Nếu tạo handler với autoRelease=false, ứng dụng phải tự quản lý reference inbound và release hoặc chuyển ownership theo đúng contract.

~~~java
final class InspectHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        inspect(message);
    }
}
~~~

Sau khi channelRead0 kết thúc, framework release message theo autoRelease contract. Không gọi release thêm nếu handler không retain một reference riêng.

### 4.3. Forward từ SimpleChannelInboundHandler

Nếu cần chuyển message cho handler tiếp theo, phải retain trước khi forward vì SimpleChannelInboundHandler sẽ release reference mà nó nhận sau callback:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf message) {
    ctx.fireChannelRead(message.retain());
}
~~~

retain tạo thêm một reference cho message được chuyển tiếp. Khi callback kết thúc, auto-release giảm reference ban đầu; handler phía sau chịu trách nhiệm release reference đã nhận.

Không retain nếu không chuyển thêm ownership. Retain không cần thiết sẽ tạo reference thừa và có thể gây leak.

### 4.4. MessageToMessageDecoder

MessageToMessageDecoder quản lý việc release inbound message sau khi decode. Các object được thêm vào output list được chuyển tiếp trong pipeline theo contract của decoder.

Nếu decoder tạo ByteBuf output mới, không release output ngay sau khi add vào output list; quyền sở hữu output đã được giao cho decoder/pipeline. Input message được framework xử lý theo auto-release contract.

Đọc tài liệu đúng base class trước khi thêm release thủ công; release thêm lần nữa có thể gây double-release.

## 5. Retain khi chuyển sang asynchronous task

Một callback Netty thường kết thúc nhanh, trong khi worker task có thể chạy sau đó. Nếu handler tự động release message khi callback kết thúc, worker không thể dùng buffer nếu không retain trước khi submit.

~~~java
final class AsyncHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final Executor worker;

    AsyncHandler(Executor worker) {
        this.worker = worker;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        ByteBuf retained = message.retain();

        try {
            worker.execute(() -> {
                try {
                    process(retained);
                } catch (Exception failure) {
                    recordFailure(failure);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            retained.release();
            throw rejected;
        }
    }
}
~~~

Ở đây:
1. Handler nhận một reference do pipeline sở hữu.
2. retain tạo thêm reference cho worker.
3. Khi channelRead0 kết thúc, SimpleChannelInboundHandler release reference ban đầu.
4. Worker xử lý xong thì release reference riêng.
5. Nếu executor từ chối task, handler release ngay reference vừa retain.

Nếu bỏ bước retain, worker có thể chạy trên buffer đã được release. Nếu quên release trong worker, buffer có thể bị giữ đến khi leak detector phát hiện.

### 5.1. Release sau khi công việc bất đồng bộ thực sự hoàn tất

Không release ngay sau khi submit nếu task chưa đọc xong buffer. Reference phải tồn tại cho đến khi operation cuối cùng không còn sử dụng vùng memory.

Nếu worker khởi chạy một future hoặc callback khác, ownership phải tiếp tục được giữ đến completion của operation đó. Không dựa vào thời điểm method submit return.

### 5.2. Executor rejection là một đường cleanup

Bounded executor có thể từ chối task khi queue đầy hoặc đã shutdown. Nếu code retain trước rồi submit, phải release reference khi submit thất bại.

Không chỉ xử lý exception bên trong Runnable; Runnable có thể chưa bao giờ được chạy nếu bị reject. Đây là một nguyên nhân leak phổ biến ở ranh giới giữa Netty event loop và worker pool.

### 5.3. Cancellation cũng cần ownership rõ

Nếu task bị cancel trước khi bắt đầu, cleanup vẫn phải release reference mà task được giao. Nếu task đang chạy và vẫn dùng buffer, không release từ thread điều khiển cancellation cho đến khi operation thực sự dừng.

Có thể dùng một wrapper task có trạng thái để bảo đảm cleanup chỉ xảy ra một lần giữa các nhánh run, reject và cancel. Thiết kế đó cần đồng bộ trạng thái; không gọi release ở nhiều callback mà không có cơ chế idempotent.

Khi shutdown executor, các task đang nằm trong queue có thể chưa chạy. Nếu queue giữ ByteBuf đã retain, owner shutdown phải duyệt các task bị loại khỏi queue và release reference của chúng. Chỉ chờ worker đang chạy kết thúc là chưa đủ để cleanup những task chưa được thực thi.

## 6. Fan-out: một message được nhiều consumer sử dụng

Một message có thể được chuyển đến nhiều worker hoặc nhiều nhánh xử lý. Mỗi owner độc lập cần một reference riêng.

Ví dụ tạo hai retained view:

~~~java
ByteBuf forAudit = message.retainedDuplicate();
ByteBuf forBusiness = message.retainedDuplicate();

submitAudit(forAudit);
submitBusiness(forBusiness);
~~~

Mỗi nhánh phải release view của mình sau khi xử lý. Nếu một nhánh bị reject, nhánh đó phải release ngay. Nếu một nhánh giữ buffer lâu hơn, reference của nhánh kia không được release thay cho nó.

retainedDuplicate tạo view với index riêng và tăng reference count dùng chung. Nội dung bộ nhớ vẫn được chia sẻ; đây không phải bản sao dữ liệu độc lập.

### 6.1. Copy khi cần dữ liệu độc lập

Nếu hai consumer cần sửa nội dung độc lập, dùng copy thay vì duplicate:

~~~java
ByteBuf independent = message.copy();
~~~

copy cấp phát buffer mới và sao chép byte. Buffer mới có reference count riêng ban đầu. Caller sở hữu và phải release nó.

Chọn giữa retainedDuplicate và copy theo semantics:
- retainedDuplicate: chia sẻ nội dung, tiết kiệm copy, phải tránh sửa đồng thời.
- copy: nội dung độc lập, tốn allocation và copy CPU nhưng tách ownership dữ liệu.

## 7. Derived ByteBuf: slice, duplicate và retained variants

Một số API trả về view trên cùng vùng memory. Không phải view nào cũng tăng reference count.

| API | Chia sẻ vùng byte? | Tăng reference count? | Khi nào dùng |
| --- | --- | --- | --- |
| slice() | Có | Không | View ngắn hạn trong cùng ownership |
| duplicate() | Có | Không | View có index riêng nhưng cùng lifetime |
| retainedSlice() | Có | Có | Chuyển view cho owner khác |
| retainedDuplicate() | Có | Có | Chuyển duplicate cho owner khác |
| readSlice(length) | Có | Không | Đọc một phần trong cùng lifetime |
| readRetainedSlice(length) | Có | Có | Trả view cho owner khác |
| copy() | Không, tạo vùng byte mới | Buffer mới có count riêng | Cần dữ liệu độc lập |

### 7.1. slice không giữ resource sống lâu hơn

~~~java
ByteBuf slice = parent.slice(index, length);
~~~

slice chia sẻ reference count với parent. Nếu parent bị release về 0, slice cũng không còn hợp lệ, dù biến slice vẫn tồn tại.

Nếu slice được lưu lại sau khi owner parent có thể release, dùng retainedSlice hoặc retain reference phù hợp.

### 7.2. retainedSlice

~~~java
ByteBuf part = parent.retainedSlice(index, length);
try {
    processPart(part);
} finally {
    part.release();
}
~~~

retainedSlice tăng reference count để view có thể sống độc lập về ownership với reference parent của caller. Dù vậy, nó vẫn chia sẻ byte content với parent; không được giả định dữ liệu đã được copy.

### 7.3. readSlice và readRetainedSlice

readSlice(length) di chuyển readerIndex của buffer gốc và trả view không retain. readRetainedSlice(length) thực hiện tương tự nhưng giữ thêm reference.

Nếu parser trả slice cho tầng xử lý khác sau khi input buffer được compact hoặc release, readRetainedSlice thường phù hợp hơn. Nếu chỉ xử lý đồng bộ ngay trong scope hiện tại, readSlice có thể đủ.

### 7.4. duplicate và retainedDuplicate

duplicate tạo view có readerIndex/writerIndex riêng nhưng chia sẻ nội dung và reference count. retainedDuplicate thêm một reference để view có thể được owner khác giữ.

Không dùng duplicate như cách tạo bản sao an toàn cho mutation. Hai view vẫn nhìn cùng vùng byte; thay đổi nội dung qua một view có thể xuất hiện ở view còn lại.

## 8. ByteBufHolder và các message wrapper

Một số loại message trong Netty chứa ByteBuf bên trong và triển khai ByteBufHolder, ví dụ FullHttpRequest, FullHttpResponse và các WebSocket frame.

Reference count của holder gắn với content. Khi release holder, content cũng được release theo contract của holder. Khi chuyển holder qua pipeline, quản lý ownership của holder như một reference-counted message.

~~~java
FullHttpResponse response = new DefaultFullHttpResponse(
        HttpVersion.HTTP_1_1,
        HttpResponseStatus.OK,
        content);
~~~

Khi tạo holder, xác định ai sở hữu content và holder. Không release content riêng rồi lại release holder nếu hai reference đó không được retain độc lập. Tránh double-release cùng một underlying buffer.

### 8.1. Giữ content sau khi holder bị release

Nếu cần giữ content sau khi holder được release, retain content hoặc tạo retained view trước khi release holder. Đảm bảo mỗi reference mới có một owner và một release tương ứng.

Không lấy content ra rồi giả định holder release không ảnh hưởng đến nó; holder và content thường chia sẻ reference-count lifecycle.

## 9. Outbound pipeline và chuyển ownership khi write

Khi gửi một reference-counted message qua outbound pipeline, ứng dụng chuyển ownership cho Netty pipeline:

~~~java
ByteBuf response = ctx.alloc().buffer();
response.writeBytes(payload);
ctx.writeAndFlush(response);
~~~

Sau khi chuyển message cho outbound pipeline, không release cùng reference thêm lần nữa. Netty quản lý message trong outbound buffer và giải phóng theo lifecycle gửi hoặc lỗi của pipeline.

Nếu ứng dụng vẫn cần dùng buffer sau khi gửi, retain thêm một reference trước khi chuyển giao và release reference riêng sau khi dùng xong.

### 9.1. Khi encode gặp exception trước handoff

Nếu tạo buffer nhưng chưa chuyển vào pipeline và encode thất bại, code vẫn là owner và phải release:

~~~java
ByteBuf response = ctx.alloc().buffer();
try {
    encode(response);
} catch (RuntimeException | Error failure) {
    response.release();
    throw failure;
}

ctx.writeAndFlush(response); // ownership chuyển cho outbound pipeline
~~~

Trong production, có thể dùng cấu trúc helper để bảo đảm cleanup nếu thao tác chuẩn bị message thất bại. Điểm quan trọng là chỉ release reference còn thuộc owner hiện tại.

### 9.2. Promise/future không tự tạo thêm reference

Nhận ChannelFuture hoặc thêm listener không tự động retain message. Nếu listener cần truy cập buffer sau khi outbound pipeline đã xử lý xong, phải xác định message còn sống hay tạo một retained reference riêng trước khi handoff.

Thông thường nên ghi nhận metadata nhỏ hoặc copy phần cần thiết thay vì giữ toàn bộ payload chỉ để logging callback.

## 10. CompositeByteBuf và ownership của component

CompositeByteBuf ghép nhiều ByteBuf thành một logical buffer mà không nhất thiết copy toàn bộ dữ liệu. Khi thêm component, cần tuân theo ownership contract của API: component được chuyển cho composite quản lý và sẽ được release khi composite được release.

~~~java
CompositeByteBuf composite = allocator.compositeBuffer();
composite.addComponent(true, header);
composite.addComponent(true, payload);
sendOrProcess(composite); // ownership chuyển sang nơi nhận
~~~

Ví dụ minh họa đường thành công. Sau khi add component thành công, composite chịu trách nhiệm quản lý component. Không release header hoặc payload thêm lần nữa theo reference đã chuyển. Nếu một lần add thất bại, release composite để giải phóng các component đã thêm thành công và release riêng những component chưa chuyển ownership. Chỉ chuyển composite sang pipeline sau khi tất cả component đã được thêm thành công.

Nếu composite được chuyển sang pipeline, ownership của composite tiếp tục được chuyển; không release reference đó sau handoff.

## 11. Pooled allocator và native memory

Netty có thể cấp ByteBuf từ PooledByteBufAllocator hoặc UnpooledByteBufAllocator. Pooled allocator quản lý các vùng memory theo arena/chunk và tái sử dụng chúng để giảm chi phí cấp phát. Release về 0 trả buffer về allocator; vùng memory có thể vẫn được allocator giữ để tái sử dụng thay vì lập tức trả về hệ điều hành.

### 11.1. Release không nhất thiết làm RSS giảm ngay

Sau khi release buffer pooled:
- ByteBuf không còn hợp lệ cho caller.
- Allocator có thể tái sử dụng vùng memory.
- Direct memory reserved hoặc RSS có thể chưa giảm ngay.
- Pool/arena có thể giữ memory để đáp ứng workload tiếp theo.

Do đó, quan sát RSS hoặc direct memory không giảm ngay sau release không tự chứng minh leak. Cần xem active allocations, allocator metrics, leak reports và xu hướng theo tải.

### 11.2. Pooling không miễn trừ release

Một buffer pooled chưa release vẫn chiếm một phần allocator capacity và không thể được cấp lại cho mục đích khác. Nếu nhiều owner giữ buffer quá lâu, pool có thể tăng pressure hoặc phải cấp thêm chunk.

Không giữ buffer trong cache ứng dụng vô hạn chỉ vì allocator đã pooled. Pool của allocator và cache của ứng dụng là hai lớp khác nhau.

### 11.3. Heap buffer và direct buffer

Heap buffer dùng vùng nhớ heap; direct buffer dùng native memory theo cách triển khai của JVM/Netty. Cả hai vẫn tuân theo reference count khi được Netty quản lý.

Direct memory có thể không xuất hiện đầy đủ trong heap dump. Khi điều tra, kết hợp:
- Netty allocator metrics.
- JVM direct buffer pool metrics.
- Process RSS/container memory.
- Resource leak detector.
- Số lượng buffer active và kích thước capacity.

## 12. Thread safety: reference count an toàn không làm nội dung buffer an toàn

Reference count của Netty được thiết kế để cập nhật an toàn trong các tình huống được hỗ trợ, nhưng điều đó không biến ByteBuf thành cấu trúc dữ liệu thread-safe.

Cần phân biệt:
- Atomic retain/release quản lý lifetime.
- readerIndex/writerIndex là trạng thái mutable.
- Byte content có thể bị sửa.
- Derived views có thể chia sẻ cùng vùng memory.

Không cho nhiều thread cùng đọc/ghi và thay đổi index của một ByteBuf nếu không có synchronization/ownership contract. Cách đơn giản là chuyển một owner duy nhất cho mỗi buffer hoặc tạo copy khi cần xử lý độc lập.

### 12.1. Handoff giữa event loop và worker

Khi chuyển buffer từ Netty event loop sang worker:
1. Retain trước khi đưa vào queue.
2. Queue phải bounded.
3. Worker nhận ownership của reference.
4. Worker release trong finally.
5. Nếu enqueue bị reject/cancel trước khi chạy, release reference đã retain.
6. Không để event loop tiếp tục mutate buffer sau handoff nếu worker đang đọc.

Không thực hiện xử lý CPU/blocking lâu trên event loop chỉ để tránh retain. Event loop cần được giải phóng nhanh; ownership rõ ràng giúp chuyển việc an toàn.

### 12.2. Không giữ view sau khi parent đã được recycle

Một slice hoặc duplicate không retain vẫn phụ thuộc lifetime của parent. Nếu parent release về 0, allocator có thể tái sử dụng vùng memory cho buffer khác. View cũ có thể đọc dữ liệu không liên quan hoặc ném IllegalReferenceCountException.

Khi một view vượt khỏi scope đồng bộ của parent, dùng retained view hoặc copy.

## 13. Leak, double-release và use-after-release

Ba lỗi lifecycle phổ biến:

| Lỗi | Nguyên nhân | Triệu chứng |
| --- | --- | --- |
| Leak | Một reference không được release | Direct memory/allocator usage tăng, leak detector báo |
| Double-release | Một owner release cùng reference nhiều lần | IllegalReferenceCountException hoặc lỗi ở nơi khác |
| Use-after-release | Truy cập buffer sau khi reference count về 0 | IllegalReferenceCountException hoặc hành vi không hợp lệ |

### 13.1. Các đường gây leak thường gặp

- Exception xảy ra trước finally cleanup.
- Task bị executor reject sau khi retain.
- Future bị cancel nhưng reference không được release.
- Handler chuyển message mà quên retain trong auto-release handler.
- Handler retain để debug nhưng không release.
- Slice được giữ lại sau khi parent release mà không dùng retainedSlice.
- Consumer bỏ message mà không release.
- Outbound message bị tạo nhưng không được handoff hoặc cleanup.
- Shutdown bỏ lại queue chứa ByteBuf.
- Fan-out có một nhánh không hoàn tất cleanup.

### 13.2. Các đường gây double-release

- SimpleChannelInboundHandler tự release nhưng code vẫn release thủ công.
- MessageToMessageDecoder release input tự động và code release thêm.
- Chuyển ownership sang pipeline rồi caller vẫn release cùng reference.
- Hai callback cùng nghĩ mình là owner duy nhất.
- Cleanup trong catch và finally cùng release một reference.
- Release parent rồi release slice không retained như thể có hai reference độc lập.

Mỗi reference cần có một owner và một điểm release rõ ràng. Đặt tên biến hoặc wrapper theo ownership, ví dụ ownedBuffer, retainedForWorker hoặc outboundMessage, giúp review dễ hơn.

## 14. ResourceLeakDetector

Netty cung cấp ResourceLeakDetector để phát hiện một số resource reference-counted bị garbage collected mà không được release đúng cách. Leak detection có nhiều mức:

| Level | Mục tiêu | Chi phí tương đối |
| --- | --- | --- |
| DISABLED | Tắt leak detection | Thấp nhất |
| SIMPLE | Phát hiện theo sampling | Thấp |
| ADVANCED | Thu thập thêm access records | Cao hơn |
| PARANOID | Theo dõi mọi allocation được giám sát | Cao nhất |

Mức chính xác và chi phí phụ thuộc phiên bản Netty và workload. PARANOID có thể làm tăng overhead đáng kể, nên phù hợp hơn cho test hoặc điều tra có kiểm soát.

### 14.1. Bật leak detection trong test

Có thể cấu hình qua system property trước khi Netty khởi tạo thành phần liên quan:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

Hoặc cấu hình bằng API:

~~~java
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
~~~

Không nên bật PARANOID trên toàn production kéo dài nếu chưa đánh giá overhead. Có thể bật trong integration test hoặc một môi trường tái hiện lỗi.

### 14.2. Dùng touch để thêm ngữ cảnh

~~~java
buffer.touch("after decode, before async dispatch");
~~~

touch không retain và không release. Nó cung cấp hint cho leak detector để báo cáo có thêm thông tin về nơi buffer được sử dụng. Hiệu quả phụ thuộc leak detection level và phiên bản.

### 14.3. Leak detector không thay thế review ownership

Leak detector có thể chỉ báo khi object được GC và không bảo đảm bắt được mọi lỗi ngay lập tức. Nó không phải cơ chế cleanup. Một buffer có thể bị giữ reference mãi nên chưa được GC và chưa có leak report, dù ứng dụng đã quên release.

Cần review các đường success, exception, reject, cancel, timeout, channel close và shutdown.

## 15. Ví dụ: chuyển ByteBuf sang worker có bounded queue

Một handler thực tế cần giới hạn worker queue và giữ ownership cho đến khi xử lý xong.

~~~java
final class DecodeHandler extends SimpleChannelInboundHandler<ByteBuf> {
    private final ThreadPoolExecutor workers;

    DecodeHandler(ThreadPoolExecutor workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf message) {
        ByteBuf retained = message.retain();

        try {
            workers.execute(() -> {
                try {
                    decodeAndPersist(retained);
                } catch (Exception failure) {
                    recordFailure(failure);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            retained.release();
            recordRejected(rejected);
        }
    }
}
~~~

Trong ví dụ:
- SimpleChannelInboundHandler tự release reference inbound sau callback.
- retain tạo reference cho worker.
- Worker release dù decode thành công hay ném exception.
- Rejection release ngay vì task sẽ không chạy.
- Queue của ThreadPoolExecutor cần bounded để số buffer đang được giữ không tăng vô hạn.

Nếu worker chuyển buffer sang một async API khác, reference phải được giữ đến khi async operation kết thúc. Không release trong finally của worker nếu callback bên ngoài vẫn dùng buffer.

## 16. Ví dụ: tạo outbound ByteBuf và chuyển ownership

~~~java
void writeResponse(ChannelHandlerContext ctx, byte[] payload) {
    ByteBuf response = ctx.alloc().buffer(payload.length);

    try {
        response.writeBytes(payload);
    } catch (RuntimeException | Error failure) {
        response.release();
        throw failure;
    }

    ctx.writeAndFlush(response);
}
~~~

Trước khi gọi writeAndFlush, code sở hữu buffer. Nếu encode thất bại, code release. Khi chuyển vào outbound pipeline, ownership được chuyển cho Netty; caller không release cùng reference thêm lần nữa.

Nếu một listener cần dữ liệu sau khi write hoàn tất, hãy giữ một reference riêng hoặc copy metadata cần thiết. Không giả định ChannelFuture tự retain một reference cho callback.

## 17. Test ownership và lifecycle

Test nên kiểm tra cả success và các đường lỗi:

- Buffer mới có reference count như mong đợi.
- Mỗi retain có release tương ứng.
- Handler auto-release không bị release lần hai.
- Forward qua SimpleChannelInboundHandler có retain đúng.
- Task được accept release khi hoàn tất.
- Executor reject release reference đã retain.
- Cancellation không release trong khi task vẫn dùng buffer.
- Derived view không sống quá parent nếu không retain.
- Outbound handoff không bị caller release thêm.
- Composite buffer release component đúng ownership.
- Shutdown giải phóng queue pending và resource còn sở hữu.

Ví dụ kiểm tra cơ bản:

~~~java
@Test
void retainedViewKeepsBufferAliveUntilBothOwnersRelease() {
    ByteBuf parent = Unpooled.buffer();
    parent.writeByte(42);

    ByteBuf view = parent.retainedSlice(0, 1);
    assertEquals(2, parent.refCnt());

    parent.release();
    assertEquals(1, view.refCnt());
    assertEquals(42, view.readByte());

    view.release();
    assertEquals(0, parent.refCnt());
}
~~~

Test minh họa retainedSlice tạo thêm một reference dùng chung. Trong suite thực tế, thêm test exception/rejection/cancellation và dùng leak detector ở mức phù hợp.

## 18. Metrics và chẩn đoán

Theo dõi:
- Số buffer allocate và release theo loại.
- Heap/direct memory và allocator metrics.
- Số ByteBuf đang được giữ trong worker queue.
- Tổng byte pending theo connection/channel.
- Thời gian từ allocate đến release.
- Số leak report.
- Số IllegalReferenceCountException.
- Số task reject/cancel có buffer ownership.
- Số buffer được giữ qua shutdown.
- Pool arena/chunk usage nếu allocator cung cấp metrics.

Không chỉ nhìn heap usage. Direct memory và pooled allocator usage có thể tăng trong khi heap tương đối ổn định. Kết hợp Netty metrics, JVM BufferPoolMXBean, process RSS và container memory limit.

Khi có leak report:
1. Ghi lại allocation site và access hints.
2. Xác định owner ban đầu.
3. Theo dõi mọi handoff qua pipeline/queue/future.
4. Kiểm tra exception, rejection, cancellation và shutdown branch.
5. Đếm retain/release theo từng owner.
6. Viết regression test cho đường gây leak.
7. Chạy test với leak detection level cao trong môi trường kiểm soát.

## 19. Checklist ownership

- [ ] Mỗi ByteBuf có owner rõ ràng tại mọi thời điểm.
- [ ] Buffer mới cấp phát được release nếu không chuyển ownership.
- [ ] Mỗi retain có đúng một release tương ứng.
- [ ] Không nhầm alias Java với reference count mới.
- [ ] Hiểu handler có auto-release hay không.
- [ ] Retain trước khi chuyển message từ auto-release handler sang owner khác.
- [ ] Không release sau khi đã chuyển ownership cho outbound pipeline.
- [ ] Dùng retainedSlice/retainedDuplicate khi view vượt lifetime của parent.
- [ ] Dùng copy khi cần vùng byte độc lập.
- [ ] Task async release trong mọi đường success/failure.
- [ ] Executor rejection và cancellation có cleanup.
- [ ] Không release khi operation vẫn đang sử dụng buffer.
- [ ] Không truy cập buffer sau khi release về 0.
- [ ] Không dùng chung ByteBuf mutable giữa thread mà không có ownership/synchronization.
- [ ] CompositeByteBuf và ByteBufHolder được release theo contract.
- [ ] Leak detector được bật trong test phù hợp.
- [ ] Theo dõi direct memory, allocator usage và queue-held bytes.
- [ ] Shutdown drain hoặc release các buffer còn trong queue.

Reference counting trong Netty là một hợp đồng ownership có thể kiểm tra được: mỗi owner giữ một reference và release đúng một lần khi hoàn tất. retain không copy dữ liệu; các derived view thường chia sẻ vùng memory và lifetime; handler auto-release, asynchronous task và outbound pipeline có quy tắc chuyển giao riêng. Khi ownership được ghi rõ ở từng ranh giới, buffer được giữ đến đúng thời điểm và mọi nhánh lỗi đều cleanup, ứng dụng tránh được leak direct memory, double-release và truy cập buffer đã bị giải phóng.
