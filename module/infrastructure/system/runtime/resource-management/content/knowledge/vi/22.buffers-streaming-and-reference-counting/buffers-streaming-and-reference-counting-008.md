# Xử lý release trên đường lỗi, timeout và hủy subscription

Buffer có reference counting chỉ được trả về allocator hoặc giải phóng khi ownership được kết thúc đúng cách. Trong luồng xử lý bình thường, code thường gọi release() sau khi dùng xong. Nhưng hệ thống thực tế còn có exception, timeout, cancellation, executor từ chối task, subscriber dừng giữa chừng và buffer bị loại khỏi queue. Nếu chỉ cleanup ở nhánh thành công, buffer có thể bị leak. Nếu nhiều nhánh cùng release một reference, ứng dụng có thể gặp lỗi double release hoặc use-after-release.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần thiết kế ownership như một phần của luồng điều khiển: ai nhận buffer, ai chịu trách nhiệm release, ownership được chuyển lúc nào và nhánh terminal nào bảo đảm cleanup. Với Netty ByteBuf hoặc Spring DataBuffer được pool, việc release đúng lúc ảnh hưởng trực tiếp đến native memory, direct buffer pool, latency và độ ổn định của process.

## 1. Reference counting hoạt động như thế nào?

Một object reference-counted duy trì bộ đếm số ownership/reference đang còn hiệu lực. Với Netty ByteBuf, buffer thường bắt đầu với refCnt() == 1.

- retain() tăng reference count.
- release() giảm reference count.
- Khi count về 0, vùng nhớ có thể được trả về allocator hoặc giải phóng.
- Gọi release quá số reference đã retain có thể gây IllegalReferenceCountException.
- Truy cập buffer sau khi count về 0 là use-after-release.

Reference count không giống số biến Java đang trỏ tới object. Có thể còn một biến Java nhưng buffer đã release về 0; ngược lại, buffer có thể đã không còn được code nghiệp vụ dùng nhưng count vẫn lớn hơn 0 vì một nhánh quên release.

Không phải mọi buffer đều reference-counted. ByteBuffer chuẩn của JDK dựa vào reachability và cơ chế cleanup runtime; nó không có retain()/release(). Chỉ gọi retain/release khi API của loại buffer thực sự định nghĩa hợp đồng đó.

## 2. Quy tắc cốt lõi: mỗi ownership phải có một release

Hãy xem mỗi reference count như một nghĩa vụ cleanup. Khi code tạo buffer hoặc nhận ownership từ API, nó phải kết thúc nghĩa vụ đó đúng một lần bằng release hoặc chuyển ownership cho một thành phần khác.

Một bảng ownership đơn giản:

| Sự kiện | Ai đang sở hữu? | Trách nhiệm |
|---|---|---|
| Tạo buffer với refCnt 1 | Code tạo | Release khi xong hoặc chuyển ownership |
| Nhận buffer theo contract chuyển ownership | Consumer nhận | Release sau khi dùng |
| Gọi retain() để tạo thêm ownership | Bên gọi retain | Release reference vừa retain |
| Chuyển buffer cho queue/task khác | Consumer mới sau khi enqueue thành công | Consumer mới release |
| Forward message sang handler tiếp theo | Handler nhận tiếp theo | Handler nhận tiếp theo xử lý/release theo contract |

Không release chỉ vì một biến local ra khỏi scope. Không giữ buffer chỉ vì object Java vẫn còn reachable. Điều quyết định là ownership contract của API và code chuyển giao.

## 3. Thiết kế ownership trước khi viết try/finally

Với mỗi đường xử lý, trả lời bốn câu hỏi:

1. Buffer được tạo ở đâu hoặc nhận từ API nào?
2. Tại thời điểm hiện tại, component nào sở hữu reference cần release?
3. Khi enqueue hoặc gọi API bất đồng bộ, ownership được chuyển ngay hay cần retain/copy?
4. Nếu thao tác thành công, ném exception, timeout hoặc bị cancel thì ai release?

Nếu không thể chỉ ra một owner cho mỗi reference, code dễ có leak hoặc double release. Một quy ước hữu ích là mỗi hàm nhận ownership phải nói rõ trong tên/hợp đồng: hàm chỉ mượn buffer trong lúc gọi, hay nhận ownership và sẽ release khi kết thúc.

## 4. Release trong nhánh thành công và exception

Với buffer do hàm tự cấp phát và dùng đồng bộ, try/finally là cách rõ ràng:

~~~java
ByteBuf buffer = allocator.buffer();
try {
    encodeMessage(buffer);
    writeToStorage(buffer);
} finally {
    buffer.release();
}
~~~

Nếu encodeMessage() hoặc writeToStorage() ném exception, finally vẫn chạy. Cách này phù hợp khi hàm hiện tại vẫn giữ ownership trong toàn bộ thời gian sử dụng.

Không đặt release chỉ ở cuối nhánh thành công:

~~~java
ByteBuf buffer = allocator.buffer();
encodeMessage(buffer);
writeToStorage(buffer);
buffer.release(); // Không chạy nếu một bước phía trên ném exception.
~~~

Nếu ownership được chuyển cho một API khác, không áp dụng máy móc mẫu finally này. Chuyển ownership phải được xác định theo contract của API nhận buffer.

## 5. Release an toàn khi xử lý message trong Netty

Netty có các handler với chính sách ownership khác nhau. Với ChannelInboundHandlerAdapter, handler thường nhận ownership của inbound message và phải release nếu tiêu thụ nó; nếu forward qua ctx.fireChannelRead(msg), ownership được chuyển tiếp theo pipeline contract.

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    boolean forwarded = false;
    try {
        if (msg instanceof ByteBuf buffer) {
            process(buffer);
            return;
        }

        forwarded = true;
        ctx.fireChannelRead(msg);
    } finally {
        if (!forwarded) {
            ReferenceCountUtil.release(msg);
        }
    }
}
~~~

Ví dụ minh họa handler tiêu thụ ByteBuf hoặc forward loại message khác. Với code production, phải xác định rõ message đã được forward thành công hay chưa và xử lý ngoại lệ của pipeline theo contract Netty. Không release một message sau khi đã chuyển ownership cho handler tiếp theo.

## 6. SimpleChannelInboundHandler tự release message

SimpleChannelInboundHandler thường tự release inbound message sau khi channelRead0() kết thúc nếu autoRelease được bật (mặc định thường bật trong constructor phổ biến).

~~~java
final class FrameHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            ByteBuf message) {
        processSynchronously(message);
    }
}
~~~

Trong ví dụ đồng bộ, không gọi message.release() thêm lần nữa vì handler sẽ tự release sau callback.

Nếu cần giữ dữ liệu sau khi channelRead0() return, phải retain hoặc tạo retained view trước khi return, rồi release reference mới trong owner bất đồng bộ. Không lưu trực tiếp message vào field/queue rồi dùng sau callback khi auto-release vẫn bật.

## 7. Chuyển ByteBuf sang task bất đồng bộ

Khi một handler auto-release nhận message nhưng cần xử lý trên executor khác, có thể tạo retained duplicate để task mới có reference riêng:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        ByteBuf message) {

    ByteBuf retained = message.retainedDuplicate();

    try {
        worker.execute(() -> {
            try {
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        retained.release();
        throw rejected;
    }
}
~~~

retainedDuplicate() tạo view với index độc lập và tăng reference count của vùng nhớ dùng chung. Sau khi callback kết thúc, SimpleChannelInboundHandler release reference gốc; task giữ reference đã retain và phải release trong finally.

Nhánh executor từ chối task cũng phải release ngay vì task không nhận ownership. Trong thực tế cần xử lý exception đồng bộ khác từ executor theo contract của nó. Không dùng retained view sau khi task đã release.

## 8. Duplicate và slice thường không tự retain

Các phương thức duplicate(), slice() và readSlice() thường tạo view chia sẻ reference count với buffer gốc mà không tự tăng count. View không có ownership độc lập chỉ vì nó là một object Java mới.

Netty cung cấp các biến thể như retainedDuplicate(), retainedSlice() hoặc readRetainedSlice() để tạo view và tăng reference count theo contract.

| API | View chia sẻ vùng dữ liệu? | Tăng reference count? |
|---|---|---|
| duplicate() | Có | Không |
| slice() | Có | Không |
| readSlice() | Có | Không |
| retainedDuplicate() | Có | Có |
| retainedSlice() | Có | Có |
| readRetainedSlice() | Có | Có |

Nếu view được dùng đồng bộ trong lifetime của owner gốc, không cần retain riêng. Nếu view vượt qua lifetime đó hoặc được chuyển cho owner khác, phải dùng retained variant hoặc copy dữ liệu.

## 9. Release khi queue từ chối hoặc đã shutdown

Một buffer được retain trước khi enqueue phải được release nếu enqueue không thành công. Queue bounded có thể từ chối khi đầy; executor có thể reject khi shutdown.

Quy trình ownership:

1. Retain/copy buffer để chuẩn bị chuyển cho consumer.
2. Thử enqueue.
3. Nếu enqueue thành công, consumer mới sở hữu reference đó.
4. Nếu enqueue thất bại, producer vẫn chịu trách nhiệm release reference đã retain.

Đừng retain rồi giả định queue chắc chắn nhận. Cũng đừng release ngay sau enqueue thành công nếu consumer sẽ đọc buffer sau đó.

Khi shutdown queue, cần xác định queue sẽ drain hay discard. Nếu discard, code shutdown phải duyệt các phần tử còn pending và release từng buffer thuộc queue. Xóa queue mà không cleanup các phần tử reference-counted có thể làm native memory bị leak.

## 10. Release khi subscriber nhận buffer

Reactive Streams định nghĩa tín hiệu onNext, onError, onComplete và cancel, nhưng không tự quy định mọi payload đều reference-counted. Ownership của ByteBuf/DataBuffer phụ thuộc publisher và framework cụ thể.

Nếu contract chuyển ownership buffer cho subscriber, subscriber phải xử lý trong mọi đường:

~~~java
@Override
public void onNext(ByteBuf buffer) {
    try {
        consume(buffer);
    } finally {
        buffer.release();
    }
}
~~~

Nếu consume() ném exception, finally vẫn release. Nếu subscriber chuyển buffer sang task khác, nó phải retain/copy hoặc chuyển ownership rõ ràng thay vì release ngay sau khi enqueue.

Đừng thêm release chỉ dựa trên việc thấy một ByteBuf trong onNext(). Trước hết xác nhận publisher có chuyển ownership cho subscriber hay chỉ cho mượn buffer trong thời gian callback.

## 11. onError và onComplete không tự release mọi buffer đã nhận

Terminal signal kết thúc subscription, nhưng không tự động release các buffer mà ứng dụng đã giữ lại hoặc chuyển vào queue riêng.

Ví dụ, subscriber có thể nhận 10 buffer, enqueue 8 buffer cho worker và sau đó nhận onError. Subscription kết thúc nhưng 8 buffer vẫn thuộc queue/worker. Owner của từng buffer vẫn phải cleanup.

Cần có chính sách:

- Buffer đang xử lý: worker release trong finally.
- Buffer đang chờ trong queue: queue owner drain và release khi hủy.
- Buffer chưa được chuyển ownership: subscriber release.
- Buffer đã retain cho nhánh khác: nhánh đó release reference riêng.

Đếm số onNext và terminal signal không đủ để chứng minh reference count đã về 0.

## 12. Hủy subscription khác với release buffer

Subscription.cancel() yêu cầu publisher ngừng phát thêm tín hiệu cho subscriber theo Reactive Streams contract. Nó không có nghĩa mọi buffer đã phát trước đó tự động được release.

Khi cancel:

- Publisher cần ngừng gửi thêm onNext theo contract.
- Subscriber dừng nhận công việc mới.
- Buffer đang xử lý được owner hiện tại release khi công việc thực sự kết thúc.
- Buffer đang nằm trong queue phải được drain/release.
- Buffer đã chuyển cho task khác phải được task đó cleanup.
- Buffer bị operator loại bỏ cần discard hook hoặc cleanup riêng.

Cancel là tín hiệu điều khiển luồng. Release là kết thúc ownership của tài nguyên. Hai thao tác liên quan nhưng không thay thế nhau.

## 13. Timeout thường dẫn tới cancellation, nhưng không dừng mọi công việc tức thì

Trong reactive pipeline, timeout() có thể phát lỗi timeout và cancel upstream subscription. Tuy nhiên, một task đã được dispatch sang executor hoặc một native operation đang chạy có thể không dừng ngay chỉ vì subscriber phía trên đã timeout.

Ví dụ:

~~~java
source
    .timeout(Duration.ofSeconds(2))
    .doOnError(TimeoutException.class, error -> recordTimeout())
    .doFinally(signal -> recordTermination(signal));
~~~

Ví dụ chỉ minh họa timeout và quan sát terminal signal. doFinally được gọi với COMPLETE, ERROR hoặc CANCEL; nó không tự biết các buffer đang nằm trong queue riêng để release chúng.

Nếu task worker vẫn đang sử dụng buffer, không release từ timeout callback khi worker chưa dừng truy cập. Hãy gửi cancellation tới worker và để owner đang sử dụng buffer release sau khi nó kết thúc hoặc xác nhận đã dừng.

## 14. Release buffer bị operator discard trong Reactor

Một số operator có thể loại bỏ phần tử do filter, take, cancellation, prefetch hoặc thay đổi demand. Với pooled buffer, cần cấu hình cleanup cho phần tử bị discard.

Reactor hỗ trợ doOnDiscard cho các operator có hỗ trợ discard:

~~~java
Flux<ByteBuf> decoded =
        inbound
            .map(this::decode)
            .filter(this::isUseful)
            .take(100)
            .doOnDiscard(
                    ByteBuf.class,
                    buffer -> ReferenceCountUtil.release(buffer)
            );
~~~

Đặt hook ở vị trí phù hợp để các operator upstream có hỗ trợ discard nhìn thấy hook. Kiểm tra operator/version cụ thể vì không phải mọi operator hoặc mọi đường bỏ phần tử đều đi qua discard hook.

doOnDiscard không thay thế cleanup cho queue tự quản lý, field giữ buffer hoặc task đã nhận ownership. Những nơi đó vẫn cần release rõ ràng.

## 15. Spring DataBuffer và DataBufferUtils.release

Trong Spring WebFlux, DataBuffer có thể wrap pooled native buffer. Với pooled implementation, ứng dụng phải theo đúng contract release.

Spring cung cấp DataBufferUtils.release(dataBuffer) để giải phóng buffer nếu implementation cần release. Trong Reactor pipeline có thể đăng ký discard hook:

~~~java
Flux<DataBuffer> body =
        source
            .filter(this::isAccepted)
            .doOnDiscard(
                    DataBuffer.class,
                    DataBufferUtils::release
            );
~~~

Hook phù hợp cho các DataBuffer bị operator hỗ trợ discard loại bỏ. Không gọi release thủ công cho buffer đã được framework tiêu thụ và release theo contract; double release có thể gây lỗi.

Khi viết custom operator hoặc chuyển DataBuffer sang queue riêng, phải ghi rõ ownership và tự cleanup các buffer đã nhận nhưng không còn được chuyển tiếp.

## 16. Cleanup tài nguyên theo terminal signal

doFinally() hữu ích để quan sát hoặc cleanup một tài nguyên mà publisher sở hữu xuyên suốt subscription:

~~~java
source.doFinally(signalType -> {
    releaseSubscriptionScopedResource();
    recordTermination(signalType);
});
~~~

Nó chạy khi subscription hoàn tất, lỗi hoặc bị cancel. Tuy nhiên, không nên dùng một doFinally đơn lẻ để release tất cả buffer phát ra trong một Flux: có thể có nhiều buffer, một số đã chuyển cho consumer khác hoặc đang được xử lý bất đồng bộ.

Tách resource scope:

- Resource gắn với toàn subscription: cleanup ở terminal hook.
- Mỗi buffer trong onNext: cleanup theo ownership từng phần tử.
- Buffer bị discard: discard hook.
- Buffer chuyển sang task khác: task owner release.
- Queue pending khi cancel: queue owner drain và release.

## 17. Dùng usingWhen cho resource có async cleanup

Reactor usingWhen phù hợp khi publisher cần acquire một resource và cleanup bất đồng bộ trên complete, error hoặc cancel.

~~~java
Mono<Result> result = Mono.usingWhen(
        acquireLease(),
        lease -> processWithLease(lease),
        Lease::closeAsync,
        (lease, error) -> lease.closeAsync(),
        Lease::closeAsync
);
~~~

Lease là abstraction ứng dụng định nghĩa; ví dụ minh họa cùng một cleanup cho ba terminal path. Nếu cleanup cần phân biệt success/error/cancel, cung cấp các hàm tương ứng thay vì dùng chung một method.

Dùng usingWhen khi resource lifetime phải bao trùm toàn bộ publisher. Không acquire resource trước rồi tạo publisher mà không gắn cleanup vào cancellation path; subscriber có thể cancel trước khi operation hoàn tất.

## 18. Race giữa completion và cancellation

Một tình huống khó là worker hoàn tất cùng lúc subscriber timeout/cancel. Nếu cả hai nhánh đều release cùng một reference, có thể double release. Nếu cancellation release trước khi worker dừng truy cập, có thể use-after-release.

Không giải quyết race bằng cách gọi release() ở mọi callback mà không có ownership protocol. Chọn một owner chịu trách nhiệm release cuối cùng và đồng bộ việc chuyển trạng thái.

Một state model đơn giản:

| Trạng thái | Owner | Hành động |
|---|---|---|
| CREATED | Producer | Có thể release hoặc chuyển giao |
| QUEUED | Queue/consumer | Consumer nhận hoặc queue cleanup khi discard |
| RUNNING | Worker | Worker giữ buffer trong khi xử lý |
| CANCELLING | Worker/coordinator | Ngừng công việc; chưa release nếu còn truy cập |
| TERMINATED | Không còn owner | Reference tương ứng đã release |

Nếu cần chia sẻ một reference giữa nhiều nhánh thực sự chạy đồng thời, retain cho từng nhánh và mỗi nhánh release reference của mình. Tránh dùng một reference chung mà không có cơ chế xác định nhánh nào kết thúc cuối cùng.

## 19. Mẫu idempotent cleanup cho một lease

Một lease do ứng dụng quản lý có thể bảo vệ thao tác release khỏi việc gọi close lặp lại bằng trạng thái atomic:

~~~java
final class BufferLease implements AutoCloseable {
    private final AtomicReference<ByteBuf> owned;

    BufferLease(ByteBuf buffer) {
        this.owned = new AtomicReference<>(buffer);
    }

    ByteBuf buffer() {
        ByteBuf value = owned.get();
        if (value == null) {
            throw new IllegalStateException("Lease is closed");
        }
        return value;
    }

    @Override
    public void close() {
        ByteBuf value = owned.getAndSet(null);
        if (value != null) {
            value.release();
        }
    }
}
~~~

Ví dụ minh họa idempotent close cho một owner duy nhất. AtomicReference ngăn hai lần close release cùng reference. Nó không tự bảo đảm an toàn nếu một thread đang dùng buffer trong khi thread khác gọi close(); caller vẫn phải phối hợp để không release khi đang có truy cập.

Không dùng safeRelease() hoặc idempotent wrapper để che giấu ownership sai ở mọi nơi. Double release thường là lỗi cần sửa tại nơi chuyển giao.

## 20. Cancellation trước khi task bắt đầu và trong khi task chạy

Hai trường hợp cần xử lý khác nhau:

- **Task còn trong queue:** coordinator có thể loại task khỏi queue và release buffer nếu task không còn được thực thi.
- **Task đang chạy:** worker vẫn là owner; cancellation chỉ yêu cầu dừng. Worker release trong finally sau khi không còn truy cập buffer.

Nếu executor không hỗ trợ remove task hoặc không thể xác định task đã bắt đầu, cần một wrapper/state machine để chỉ một bên nhận ownership và thực hiện cleanup. Không release từ cancellation callback chỉ vì Future đã chuyển sang trạng thái cancelled; task nền có thể vẫn đang chạy tùy API và cách cancellation được triển khai.

Với interruptible task, xử lý InterruptedException, khôi phục interrupt status khi phù hợp và vẫn cleanup trong finally.

## 21. Khi enqueue thất bại, release reference vừa retain

Ví dụ chuyển buffer vào queue bounded:

~~~java
ByteBuf retained = source.retainedDuplicate();

if (!queue.offer(retained)) {
    retained.release();
    throw new RejectedExecutionException("Buffer queue is full");
}

// Queue đã nhận ownership của retained.
~~~

Sau khi offer() thành công, producer không release reference đã chuyển. Queue/consumer phải release khi xử lý xong hoặc khi queue bị drain.

Nếu queue có thể shutdown đồng thời với offer, cần đồng bộ trạng thái accepting/closing để không có buffer được enqueue sau lần drain cuối. Một queue concurrent đơn thuần không tự giải quyết lifecycle shutdown.

## 22. Dọn queue khi cancellation hoặc shutdown

Khi pipeline bị cancel, queue có thể còn nhiều buffer chưa được consumer lấy. Chủ sở hữu queue phải dừng nhận phần tử mới, sau đó drain phần tử còn lại và release từng phần tử theo ownership.

~~~java
void discardPendingBuffers(Queue<ByteBuf> queue) {
    ByteBuf buffer;
    while ((buffer = queue.poll()) != null) {
        buffer.release();
    }
}
~~~

Ví dụ chỉ đúng khi queue chứa các reference mà queue đang sở hữu độc quyền. Nếu consumer có thể đồng thời poll, ownership được chuyển cho consumer khi poll thành công và consumer phải release. Không release một phần tử sau khi consumer đã lấy nó.

Trong production, cần phối hợp shutdown với producer/consumer để không còn enqueue sau khi drain hoàn tất.

## 23. Không giữ buffer trong retry hoặc fallback ngoài lifetime

Retry/fallback có thể tạo thêm nhánh xử lý và làm ownership phức tạp:

- Nếu retry tạo request mới, buffer của attempt cũ cần release trước hoặc sau khi attempt cũ chắc chắn dừng truy cập.
- Nếu fallback dùng lại payload, cần copy hoặc retain reference riêng theo contract.
- Nếu timeout chuyển sang fallback nhưng upstream vẫn chạy, không release buffer đang được upstream sử dụng.
- Nếu cache giữ buffer, cache trở thành owner và cần eviction cleanup.

Không tái sử dụng cùng ByteBuf sau khi đã release. Nếu cần dữ liệu cho retry, giữ một representation có ownership độc lập hoặc retain đủ reference và release từng reference theo nhánh.

## 24. Exception trong cleanup và lỗi release

Cleanup có thể tự ném lỗi, ví dụ release sai reference count hoặc lease close gặp lỗi. Nếu cleanup nằm trong finally, exception từ finally có thể che exception gốc nếu không xử lý cẩn thận.

Với tài nguyên có close() ném checked exception, try-with-resources tự quản lý suppressed exception. Với ByteBuf.release() thường không khai báo checked exception, nhưng có thể ném lỗi runtime nếu ownership sai.

Khi cleanup nhiều resource, hãy bảo đảm lỗi release một resource không làm bỏ qua cleanup các resource còn lại. Có thể thu thập exception cleanup và gắn làm suppressed vào lỗi gốc, đồng thời log đủ context để điều tra.

Không bắt rồi bỏ qua mọi IllegalReferenceCountException. Nó có thể chỉ ra double release hoặc use-after-release cần sửa.

## 25. Phân biệt release, close, cancel và dispose

Các API dùng từ khác nhau:

| Thao tác | Ý nghĩa điển hình | Điều nó không bảo đảm |
|---|---|---|
| release() | Giảm reference count của buffer | Không dừng task đang dùng buffer khác |
| close() | Kết thúc lease/stream/resource theo API | Không phải lúc nào cũng giải phóng native memory ngay |
| cancel() | Yêu cầu publisher/operation dừng phát hoặc thực hiện | Không tự release mọi payload đã chuyển cho consumer |
| dispose() | Đóng tài nguyên theo abstraction/framework | Không thay thế cleanup cho object đã tách ownership |
| retain() | Tạo thêm reference ownership | Không tự tạo copy dữ liệu |

Luôn đọc contract của loại resource cụ thể. Một method close() trên pooled connection có thể trả lease về pool; release() trên ByteBuf giảm ref count; cancel() trên Subscription dừng upstream. Không coi các từ này là đồng nghĩa.

## 26. Leak detection trong Netty

Netty có ResourceLeakDetector để phát hiện một số ByteBuf không được release. Mức phát hiện có thể cấu hình theo hệ thống:

~~~text
-Dio.netty.leakDetection.level=advanced
~~~

Các mức như SIMPLE, ADVANCED và PARANOID có chi phí quan sát khác nhau. PARANOID kiểm tra dày hơn và có overhead đáng kể; phù hợp chạy trong test hoặc điều tra ngắn hạn, không nên bật rộng trên production mà chưa đánh giá tác động.

Leak detector là công cụ phát hiện, không phải cơ chế tự release. Stack trace leak thường chỉ ra nơi buffer được tạo hoặc nơi access hint được ghi nhận; dùng nó để lần theo ownership và đường terminal bị thiếu cleanup.

## 27. Test mọi terminal path

Một bài test chỉ kiểm tra nhánh thành công không đủ cho resource lifecycle. Cần kiểm tra:

| Kịch bản | Kỳ vọng |
|---|---|
| Xử lý thành công | Buffer được release đúng một lần |
| Consumer ném exception | finally vẫn release |
| Executor reject | Reference đã retain được release |
| Queue đầy | Producer release reference chưa chuyển |
| Timeout trước khi task bắt đầu | Pending buffer được drain/release |
| Cancel khi task đang chạy | Worker dừng an toàn rồi release |
| onError/onComplete | Buffer đang giữ và queue pending được cleanup |
| Operator discard | Discard hook release phần tử bị loại |
| Shutdown | Không còn producer enqueue sau drain; pending được release |
| Hai terminal callback cạnh tranh | Không double release và không use-after-release |

Với Netty, có thể kiểm tra refCnt() trong unit test cho buffer do test tạo và sở hữu. Không gọi refCnt() để thay thế ownership protocol trong code production; đây là quan sát trạng thái, không phải đồng bộ.

## 28. Metrics cho buffer lifecycle

Theo dõi cả số lượng lẫn byte:

- Buffer acquired/created.
- Buffer released.
- Outstanding reference-counted buffers hoặc lease count do ứng dụng quản lý.
- Bytes in-use và bytes pending trong queue.
- Queue depth và số phần tử bị discard.
- Executor rejection.
- Cancellation và timeout theo pipeline.
- Netty leak detector reports.
- Direct memory, pooled allocator usage và process RSS.

Một counter acquire/release chỉ hữu ích nếu mọi đường đi đều instrument nhất quán. Nếu thư viện cấp phát nội bộ mà ứng dụng không quan sát từng buffer, dùng metrics allocator/framework cùng queue depth và native memory trend.

Không tạo metric label theo buffer ID hoặc request ID vì cardinality sẽ tăng không giới hạn. Dùng tên pipeline, component, destination group hoặc loại payload có cardinality thấp.

## 29. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Release chỉ ở nhánh success | Leak khi exception/timeout | finally hoặc terminal cleanup theo owner |
| Release trong timeout callback khi worker còn chạy | Use-after-release | Worker release sau khi dừng truy cập |
| Quên release khi executor reject | Reference bị leak | Release trong nhánh reject |
| Queue bị clear khi shutdown | Buffer pending không được release | Drain và release từng phần tử |
| Dùng duplicate/slice như ownership mới | Buffer gốc có thể bị release quá sớm | retained variant hoặc copy |
| Release trong SimpleChannelInboundHandler | Double release do autoRelease | Hiểu autoRelease contract |
| Không release message trong ChannelInboundHandlerAdapter | Leak inbound message | Release sau consume hoặc forward ownership |
| Dùng doFinally để release mọi item | Bỏ sót buffer đã phát hoặc queue pending | Cleanup theo từng owner và discard hook |
| Cancel subscription nhưng bỏ buffer đã nhận | Buffer vẫn bị giữ | Consumer/queue cleanup riêng |
| Dùng safeRelease để che lỗi | Che khuất double release | Sửa ownership và release pairing |
| Dùng ByteBuf sau khi release | IllegalReferenceCountException hoặc dữ liệu sai | Không dùng sau khi ownership kết thúc |

## 30. Quy trình thiết kế release cho đường lỗi

1. **Liệt kê resource:** ByteBuf, DataBuffer, lease, queue item, stream hoặc native buffer.
2. **Xác định contract:** API nào chuyển ownership, API nào chỉ cho mượn.
3. **Vẽ owner:** producer, handler, queue, worker, subscriber hay framework.
4. **Đánh dấu transfer point:** enqueue thành công, retained view, callback hoặc outbound write.
5. **Định nghĩa terminal paths:** success, error, timeout, cancel, reject và shutdown.
6. **Gán cleanup duy nhất:** mỗi reference có đúng một owner chịu trách nhiệm release.
7. **Xử lý race:** không release khi worker vẫn truy cập; đồng bộ chuyển trạng thái.
8. **Cleanup discard:** cấu hình hook cho operator hỗ trợ và drain queue tự quản lý.
9. **Kiểm thử:** mọi nhánh terminal và race cạnh tranh.
10. **Quan sát:** ref-count errors, leak detector, outstanding bytes và native memory.

## 31. Checklist review

- [ ] Đã xác định buffer có reference counting hay dựa vào GC.
- [ ] Mỗi reference có đúng một owner chịu trách nhiệm release.
- [ ] Mọi nhánh success, exception, timeout, cancellation và rejection đều có cleanup.
- [ ] Không release buffer khi worker hoặc consumer vẫn truy cập.
- [ ] Ownership chuyển sang queue/task chỉ sau khi enqueue thành công.
- [ ] Queue pending được drain và release khi cancel/shutdown.
- [ ] Duplicate/slice được retain đúng khi vượt lifetime của owner gốc.
- [ ] Đã kiểm tra autoRelease của Netty handler.
- [ ] Đã cấu hình discard hook cho operator/framework hỗ trợ.
- [ ] Không dùng doFinally thay cho cleanup từng phần tử.
- [ ] Không nhầm cancel subscription với release payload đã nhận.
- [ ] Không dùng buffer sau release hoặc trả lease về pool.
- [ ] Race completion/cancel có một cleanup owner xác định.
- [ ] Có test cho exception, timeout, reject, cancel, discard và shutdown.
- [ ] Có leak detection và metrics phù hợp với môi trường.

Release trên đường lỗi, timeout và cancellation là một phần của ownership contract, không phải bước phụ sau khi xử lý nghiệp vụ. Với mỗi buffer, hãy xác định một owner tại mọi thời điểm, chuyển ownership rõ ràng khi enqueue hoặc dispatch, và bảo đảm owner cuối cùng release sau khi không còn truy cập. Kết hợp try/finally, discard hooks, queue draining, cancellation coordination và leak detection sẽ giúp tránh cả native memory leak lẫn lỗi double release/use-after-release.

