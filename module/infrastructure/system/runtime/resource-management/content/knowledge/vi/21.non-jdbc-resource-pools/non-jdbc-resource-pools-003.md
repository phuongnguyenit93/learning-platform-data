# Ownership khi borrow-return và quy tắc không dùng sau khi trả

## 1. Vì sao pool cần quy tắc ownership rõ ràng?

Pool tái sử dụng tài nguyên đắt hoặc có giới hạn thay vì tạo mới cho mỗi operation. Tài nguyên có thể là direct buffer, byte array lớn, bộ giải mã nén, TLS engine, file/channel, native handle, HTTP connection hoặc object giữ trạng thái phức tạp. Caller mượn một tài nguyên từ pool, sử dụng trong một khoảng thời gian, rồi trả lại để caller khác có thể dùng.

Khi trả tài nguyên, quyền sử dụng của caller hiện tại kết thúc. Pool có thể reset tài nguyên, kiểm tra tính hợp lệ và cấp chính instance đó cho caller khác ngay sau đó. Nếu caller cũ tiếp tục dùng reference đã giữ, hai caller có thể cùng sửa một tài nguyên. Dữ liệu có thể bị ghi đè, buffer có thể bị đọc sai, protocol state có thể hỏng hoặc native resource có thể bị giải phóng trong lúc vẫn đang được sử dụng.

Trong module RUNTIME_RESOURCE_MANAGEMENT, pool ngoài JDBC giúp kiểm soát buffer, socket, thread, file, native memory và các tài nguyên runtime khác. Bài này tập trung vào ownership khi borrow-return và quy tắc không dùng sau khi trả: phân biệt tài nguyên vật lý, reference và lease; xác định owner trong suốt vòng đời mượn; ngăn use-after-return và double-return; reset, validate hoặc invalidate tài nguyên; chuyển ownership qua thread/callback bất đồng bộ; xử lý cancellation, executor rejection và shutdown; thiết kế API lease có cleanup xác định; kiểm thử race, stale reference, leak và tài nguyên hỏng.

Quy tắc cốt lõi: mỗi lần borrow tạo một quyền sử dụng có thời hạn; caller chỉ được dùng tài nguyên trong thời hạn đó và phải kết thúc mọi thao tác trước khi return.

## 2. Resource, reference và lease là ba khái niệm khác nhau

- Resource: đối tượng hoặc tài nguyên thực tế được tái sử dụng, ví dụ ByteBuffer, socket, channel hoặc native context.
- Reference: biến hoặc object reference mà code đang giữ tới resource.
- Lease: quyền sử dụng resource trong một khoảng thời gian, bắt đầu khi borrow thành công và kết thúc khi return/invalidate hoàn tất theo contract.

Một reference Java có thể vẫn tồn tại sau khi lease kết thúc. Garbage collector không tự thu hồi reference đó chỉ vì pool đã nhận lại resource. Đây là nguồn gốc của use-after-return: biến vẫn hợp lệ về mặt Java, nhưng quyền sử dụng mà nó đại diện đã hết.

Ví dụ:

    ByteBuffer buffer = pool.borrow();
    fill(buffer);
    pool.release(buffer);

    // Sai: biến buffer vẫn tồn tại nhưng lease đã kết thúc.
    buffer.put((byte) 1);

Lệnh put() có thể vẫn chạy bình thường nếu pool chưa tái sử dụng buffer. Điều đó không làm hành vi trở nên hợp lệ. Lỗi có thể chỉ xuất hiện khi caller khác đã nhận cùng buffer và dữ liệu của họ bị thay đổi.

### 2.1. Pool sở hữu resource nhàn rỗi; borrower sở hữu lease

Khi resource nằm trong pool, pool chịu trách nhiệm lưu trữ, reset, kiểm tra và đóng/hủy nó khi cần. Sau borrow thành công, borrower có quyền sử dụng độc quyền theo contract. Khi return, ownership của lease kết thúc và resource trở lại pool.

Borrower không trở thành chủ sở hữu vĩnh viễn của resource. Borrower không được giữ reference để dùng sau khi return, tự ý đưa resource vào pool lần nữa hoặc đóng physical resource nếu API quy định close chỉ trả lease.

### 2.2. Close có thể có nghĩa là return

Một số pool bọc resource bằng proxy/lease mà close() trả resource về pool thay vì đóng socket hoặc buffer vật lý. Với API khác, close() có thể đóng hẳn resource. Luôn đọc contract cụ thể.

Không suy luận ý nghĩa close() chỉ từ tên method. Ghi rõ API đang dùng có return, invalidate hay destroy resource.

## 3. Mô hình trạng thái của một lease

Một mô hình đơn giản:

    AVAILABLE
        |
        | borrow thành công
        v
    BORROWED
        |
        | caller kết thúc sử dụng
        v
    RETURNING
        |
        +---- reset + validate thành công ----> AVAILABLE
        |
        +---- reset/validate thất bại --------> DESTROYED

Một resource có thể được loại khỏi pool thay vì quay lại AVAILABLE nếu socket bị đóng hoặc protocol state không còn đồng bộ; buffer/native memory bị hỏng; cleanup/reset thất bại; validation phát hiện resource không còn hoạt động; resource vượt tuổi thọ hoặc chính sách eviction.

RETURNING là giai đoạn quan trọng. Trong giai đoạn này caller cũ không còn được dùng resource; pool đang reset hoặc kiểm tra trước khi cấp cho borrower tiếp theo.

### 3.1. Borrow thất bại không tạo lease

Nếu pool hết resource và borrow timeout hoặc bị interrupt, caller chưa nhận ownership. Không được return một resource mà mình chưa borrow thành công.

Nếu API tạo một reservation/permit riêng trước khi resource sẵn sàng, reservation đó cũng cần một lifecycle độc lập để cleanup khi borrow thất bại.

### 3.2. Return phải kết thúc quyền sử dụng trước khi resource được tái cấp

Trước khi resource trở lại AVAILABLE:
- Không còn operation nào đang đọc/ghi resource.
- Callback hoặc task đã hoàn tất.
- Buffer view/slice không còn được consumer sử dụng.
- State được reset theo contract.
- Resource được validate hoặc loại bỏ nếu không an toàn.

Nếu pool cấp lại resource trước khi operation cũ dừng, lỗi không còn chỉ là stale reference mà là hai borrower cùng sở hữu một tài nguyên.

## 4. Quy tắc ownership khi borrow-return

Một hợp đồng borrow-return nên trả lời rõ:

1. Ai được gọi borrow?
2. Borrower có quyền sử dụng độc quyền hay được chia sẻ?
3. Resource có thread-safe không?
4. Ai có trách nhiệm return?
5. Return có reset state không?
6. Khi nào phải invalidate/destroy thay vì return?
7. Ownership có được chuyển sang callback hoặc task khác không?
8. Điều gì xảy ra khi timeout, cancellation hoặc executor rejection?
9. Return có idempotent không?
10. Có được dùng reference sau return không? Câu trả lời thông thường phải là không.

Nếu nhiều component cùng giữ reference, chỉ một component nên là owner của lease. Các component còn lại nhận dữ liệu đã copy hoặc một quyền mượn phụ được quản lý bằng reference counting/lease riêng.

### 4.1. Không return từ một tầng trong khi tầng khác còn sử dụng

Ví dụ service mượn ByteBuffer, truyền buffer cho parser bất đồng bộ, rồi return ngay khi method submit callback kết thúc. Parser vẫn đang đọc buffer sau khi pool đã cấp nó cho request khác.

Chỉ return sau khi parser báo completion hoặc cancellation thực sự kết thúc. Thời điểm method trả về không nhất thiết là thời điểm operation sử dụng resource kết thúc.

### 4.2. Không giữ resource ngoài scope của lease

Không lưu pooled resource vào static field hoặc singleton cache, ThreadLocal mà không có cleanup gắn với task, collection dùng chung sau khi return, callback được giữ lâu hơn lease hoặc object được trả về caller mà không chuyển giao ownership rõ ràng.

Nếu cần dữ liệu sau khi lease kết thúc, copy phần dữ liệu cần giữ sang object do caller sở hữu.

## 5. Use-after-return nguy hiểm như thế nào?

Pool có thể trả cùng instance cho borrower khác ngay sau khi return. Vì reference cũ không bị JVM tự vô hiệu hóa, code cũ có thể tiếp tục đọc/ghi mà không nhận exception.

Các hậu quả thường gặp:
- Data corruption: caller cũ ghi đè dữ liệu caller mới vừa ghi.
- Information disclosure: buffer cũ chứa dữ liệu nhạy cảm của borrower trước và không được xóa trước khi tái sử dụng.
- Protocol corruption: TLS engine, compressor hoặc parser tiếp tục ở state của session trước.
- Use-after-free: native memory hoặc reference-counted buffer đã được giải phóng.
- Intermittent failure: lỗi chỉ xuất hiện khi pool tái sử dụng nhanh, nên khó tái hiện bằng test đơn luồng.
- Cross-request contamination: dữ liệu của request này xuất hiện trong response của request khác.

### 5.1. Vì sao lỗi có thể không xuất hiện ngay?

Sau return, resource có thể vẫn nằm idle trong pool. Reference cũ tiếp tục hoạt động tình cờ cho tới khi borrower mới nhận nó. Vì vậy test chạy tuần tự có thể pass; lỗi chỉ xuất hiện dưới concurrency hoặc khi pool nhỏ khiến reuse diễn ra thường xuyên.

Hãy kiểm thử bằng pool có capacity nhỏ, nhiều borrower đồng thời và một resource identity được tái sử dụng có chủ đích.

## 6. Double-return và release sai owner

Double-return xảy ra khi cùng một lease được trả hai lần hoặc hai component cùng nghĩ mình là owner.

Ví dụ:

    Buffer buffer = pool.borrow();
    try {
        process(buffer);
    } finally {
        pool.release(buffer);
    }

    // Một callback khác cũng gọi release(buffer).
    pool.release(buffer);

Tùy implementation, double-return có thể thêm cùng instance vào idle queue hai lần, khiến hai borrower sau cùng nhận cùng object, làm hỏng counter active/idle, gây release reference count vượt mức, ném exception hoặc làm pool mất đồng bộ.

Không phải pool nào cũng phát hiện double-return. Không dựa vào pool để tự sửa lỗi ownership.

### 6.1. Một lease, một lần kết thúc

Gắn thao tác return với lease object thay vì truyền raw resource cho nhiều component. Lease có thể dùng AtomicBoolean hoặc state machine để bảo đảm close/return chỉ xảy ra một lần.

Idempotent close là lớp bảo vệ bổ sung, không thay thế ownership rõ ràng. Nếu hai lease độc lập được tạo cho cùng một lần borrow, mỗi lease có cờ riêng và vẫn có thể double-return. Chỉ tạo đúng một lease cho mỗi lần borrow.

## 7. Dùng lease và try-with-resources

Với resource có thể trả về pool, một wrapper AutoCloseable giúp scope sử dụng rõ ràng:

    try (BufferLease lease = bufferPool.borrow()) {
        ByteBuffer buffer = lease.buffer();
        fillAndWrite(buffer);
    }

Khi block kết thúc, close() trả resource về pool. Nếu fillAndWrite() ném exception, try-with-resources vẫn gọi close().

Một lease đơn giản có thể có dạng:

    final class BufferLease implements AutoCloseable {
        private final BufferPool pool;
        private final ByteBuffer buffer;
        private final AtomicBoolean closed = new AtomicBoolean();

        BufferLease(BufferPool pool, ByteBuffer buffer) {
            this.pool = pool;
            this.buffer = buffer;
        }

        ByteBuffer buffer() {
            if (closed.get()) {
                throw new IllegalStateException("Lease already closed");
            }
            return buffer;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) {
                pool.release(buffer);
            }
        }
    }

Đây là mẫu minh họa. BufferPool và chính sách xử lý lỗi return cần được định nghĩa theo implementation thực tế.

### 7.1. Giới hạn của wrapper khi trả raw reference

Sau khi gọi lease.buffer(), caller đã nhận raw ByteBuffer. Nếu caller lưu biến đó rồi dùng sau lease.close(), wrapper không thể chặn các lời gọi put()/get() trực tiếp trên ByteBuffer.

Vì vậy, kiểm tra closed trong getter chỉ chặn việc lấy reference mới; nó không thu hồi reference đã cấp trước đó.

Để giảm rủi ro:
- Giữ raw reference trong scope nhỏ nhất.
- Không trả ByteBuffer ra ngoài callback sở hữu lease.
- Dùng API dạng withBuffer(consumer) nếu có thể kiểm soát scope.
- Dùng generation token hoặc debug wrapper để phát hiện stale use trong test.
- Copy dữ liệu nếu cần chuyển qua ranh giới ownership.
- Không cho callback lưu reference sau khi callback kết thúc.

### 7.2. Return failure phải có policy

Nếu reset hoặc release ném lỗi, không âm thầm đưa resource không xác định trạng thái trở lại pool. Pool nên invalidate/destroy resource đó hoặc đánh dấu lỗi để xử lý theo contract.

Nếu close() của lease có thể ném exception, giữ lỗi cleanup và không che mất exception từ body. try-with-resources sẽ giữ exception body làm primary và close failure thành suppressed exception.

## 8. Reset và validate trước khi tái sử dụng

Resource trả về pool thường chứa state của borrower trước. Pool cần reset đủ để borrower tiếp theo nhận trạng thái sạch theo contract.

Ví dụ:
- ByteBuffer: position, limit, mark và byte content nếu cần xóa dữ liệu nhạy cảm.
- Compressor/decompressor: reset dictionary, checksum và state stream.
- TLS engine: chỉ tái sử dụng khi protocol/API hỗ trợ reset an toàn; không giả định có thể dùng lại session engine tùy tiện.
- Socket: đóng hoặc reset protocol state theo đúng API; không đưa socket lỗi về pool.
- File/channel: đảm bảo offset, mode và state phù hợp hoặc tạo resource mới.
- Object pool: xóa request context, listener, callback và dữ liệu tenant trước.

### 8.1. Reset không giống validate

Reset đưa resource về trạng thái ban đầu. Validate xác minh resource còn đủ điều kiện sử dụng. Một socket có thể được reset ở tầng wrapper nhưng peer đã đóng; một native handle có thể tồn tại nhưng operation kế tiếp sẽ thất bại.

Tùy chi phí, pool có thể validate lúc borrow, lúc return hoặc theo chu kỳ. Validation quá nặng làm tăng latency; validation quá yếu có thể trả resource hỏng cho caller.

### 8.2. Không đưa resource hỏng trở lại idle pool

Nếu I/O thất bại giữa chừng, protocol state không còn đồng bộ hoặc native operation trả lỗi không thể phục hồi, invalidate/destroy resource thay vì return bình thường.

Ví dụ với socket:
- EOF hoặc peer reset không đồng nghĩa socket còn tái sử dụng được.
- Timeout giữa một frame có thể để protocol stream ở trạng thái không xác định.
- TLS alert hoặc handshake failure có thể yêu cầu đóng connection.
- Connection bị server idle-timeout có thể stale dù pool vẫn nghĩ nó đang mở.

Pool cần có API hoặc policy phân biệt return khỏe mạnh và invalidate.

## 9. Buffer pool: position, limit và nội dung dữ liệu

ByteBuffer có state gồm position, limit, capacity và mark. Khi borrower nhận buffer, cần biết contract pool trả buffer ở trạng thái nào.

Một chu trình thường gặp:

    buffer.clear();
    readInto(buffer);
    buffer.flip();
    consume(buffer);

clear() đặt position về 0 và limit về capacity; nó không xóa byte cũ. flip() chuyển từ chế độ ghi sang chế độ đọc bằng cách đặt limit bằng position hiện tại và position về 0.

Nếu pool không reset state, borrower mới có thể đọc thiếu dữ liệu hoặc ghi ở offset bất ngờ. Nếu pool chỉ clear() mà không xóa nội dung, dữ liệu cũ vẫn có thể được đọc nếu code sử dụng sai limit hoặc truyền vùng memory quá rộng.

### 9.1. Dữ liệu nhạy cảm cần được xóa

Nếu buffer từng chứa token, credential, dữ liệu cá nhân hoặc payload nhạy cảm, reset position/limit không đủ. Cần zero vùng memory trước khi trả pool theo threat model và yêu cầu bảo mật.

Với direct buffer, việc xóa cần được thực hiện qua view còn hợp lệ trước khi return. Không dùng buffer sau khi pool đã nhận lại.

### 9.2. Slice và duplicate vẫn chia sẻ memory

ByteBuffer.slice() và duplicate() tạo view có state position/limit riêng nhưng chia sẻ nội dung bộ nhớ với buffer gốc. Return buffer gốc không tự vô hiệu hóa các view đã tạo.

Không để slice/duplicate thoát khỏi lease. Nếu consumer cần giữ dữ liệu lâu hơn, copy sang buffer riêng do consumer sở hữu.

## 10. Reference-counted buffer và Netty

Một số thư viện dùng reference counting để quản lý buffer/native memory. Với Netty ByteBuf, release() giảm reference count; khi count về 0, buffer được giải phóng hoặc trả về allocator/pool theo implementation. retain() tăng reference count khi cần chuyển quyền giữ buffer sang một consumer khác.

Quy tắc:
- Mỗi retain bổ sung phải có release tương ứng.
- Không release khi callback khác vẫn đang đọc.
- Không truy cập ByteBuf sau khi reference count về 0.
- Không release cùng một ownership reference hai lần.
- Khi chuyển buffer qua async pipeline, xác định component nào chịu trách nhiệm release.

Ví dụ khái quát:

    ByteBuf message = acquireMessage();
    try {
        downstream.write(message);
    } catch (RuntimeException | Error failure) {
        ReferenceCountUtil.release(message);
        throw failure;
    }

Ví dụ này chỉ phù hợp khi downstream contract chưa nhận ownership nếu write thất bại. Nhiều API có quy tắc transfer/release riêng; đọc contract cụ thể để tránh release cả khi downstream đã nhận quyền sở hữu.

Reference counting không giống pool lease hoàn toàn, nhưng cùng một nguyên tắc: quyền sử dụng phải kết thúc rõ ràng và không được truy cập sau khi release cuối cùng.

## 11. Chuyển ownership qua thread và callback bất đồng bộ

Khi truyền resource sang thread khác, ownership cần được chuyển giao tường minh. Thread tạo lease không được return ngay sau khi submit nếu task còn dùng resource.

Ví dụ với executor dùng AbortPolicy:

    BufferLease lease = bufferPool.borrow();

    try {
        executor.execute(() -> {
            try (lease) {
                processAsync(lease.buffer());
            }
        });
    } catch (RejectedExecutionException rejected) {
        lease.close();
        throw rejected;
    }

Sau khi execute nhận task, task sở hữu lease và đóng khi hoàn tất. Nếu executor từ chối đồng bộ, caller vẫn sở hữu lease và phải đóng.

Ví dụ giả định rejection handler ném RejectedExecutionException và không chạy task. Nếu dùng CallerRunsPolicy hoặc handler tùy chỉnh, semantics submit khác đi; cần thiết kế ownership theo đúng handler đó.

### 11.1. Không dùng cờ transfer đơn giản nếu task có thể chạy ngay

Một lỗi tinh vi là caller đặt transferred = true sau khi submit. Executor có thể chạy task ngay trước khi submit trả về; task đóng lease xong, rồi caller vẫn đi qua finally và đóng lần nữa vì cờ chưa được đặt.

Lease idempotent giúp ngăn double-return trong trường hợp này, nhưng ownership nên được chuyển trước khi task có thể chạy hoặc được quản lý bằng một task wrapper/state machine rõ ràng.

### 11.2. Cancellation trước khi task bắt đầu

Nếu lease được cấp trước submit, task có thể bị hủy khỏi queue và không chạy vào try/finally bên trong run(). Khi đó lease không được tự động đóng.

Task wrapper cần phân biệt:
- NEW: chưa bắt đầu, wrapper/caller còn có thể cleanup.
- RUNNING: task đã nhận ownership và tự cleanup trong finally.
- FINISHED: task đã kết thúc và lease đã đóng.
- CANCELLED_BEFORE_START: task bị loại khỏi queue trước khi chạy; cleanup lease ngay.

Cancellation khi RUNNING chỉ gửi tín hiệu dừng. Không đóng lease từ cancel handler nếu task vẫn đang sử dụng resource.

### 11.3. Timeout của caller không phải completion của operation

Caller có thể timeout trong khi callback hoặc native I/O vẫn đang chạy. Không return buffer/socket chỉ vì Future của caller đã bị cancel hoặc hết deadline.

Chờ completion/cancellation acknowledgement của operation thật, sau đó đóng lease đúng một lần. Nếu API không có acknowledgement, phải thiết kế adapter sở hữu resource và có timeout/reaper an toàn.

## 12. Thread safety và chia sẻ resource

Nhiều pool cấp một resource cho đúng một borrower tại một thời điểm. Resource có thể không thread-safe dù pool itself thread-safe.

Không suy ra rằng pool thread-safe đồng nghĩa resource lấy ra cũng thread-safe. Pool chỉ bảo vệ cấu trúc quản lý idle/active object; caller vẫn phải tuân thủ contract của resource.

Nếu cần nhiều consumer cùng dùng một resource:
- Dùng một owner điều phối và serialize access.
- Hoặc dùng reference counting/lease phụ có semantics rõ.
- Hoặc copy dữ liệu sang resource riêng.
- Chỉ chia sẻ nếu loại resource và API cam kết thread-safe.

### 12.1. Không trả resource khi một thread khác còn chạy

Một thread có thể đã đưa buffer vào queue cho worker khác. Nếu thread đầu return buffer trước khi worker đọc xong, pool có thể cấp buffer cho request khác.

Hãy return sau khi mọi consumer hoàn tất. Dùng Future completion, latch, structured concurrency hoặc reference count để xác định điểm kết thúc.

### 12.2. ThreadLocal cache cũng có ownership

Một số allocator giữ cache theo thread để giảm contention. Cache theo thread không có nghĩa resource có thể sống mãi hoặc được truy cập từ thread khác. Khi worker pool tái sử dụng thread, dữ liệu/context của task cũ cần được reset; khi thread kết thúc, cache phải có cơ chế cleanup phù hợp.

Không giữ pooled resource trong ThreadLocal qua nhiều task nếu lease chỉ có hiệu lực trong một task.

## 13. Pool exhaustion, wait và backpressure

Pool có capacity hữu hạn. Khi mọi resource đang được borrow, caller có thể chờ tới timeout, thử borrow không chờ và nhận kết quả thất bại, bị từ chối sớm hoặc dùng resource fallback nếu policy cho phép.

Chờ vô hạn có thể làm thread hoặc virtual thread giữ request context, queue và memory lâu dài. Pool timeout nên phù hợp với request deadline và dependency budget.

### 13.1. Không tăng pool size trước khi tìm leak

Nếu resource không được return, tăng max pool chỉ trì hoãn exhaustion và làm tổng memory/FD/socket usage tăng. Đo active, idle, pending, borrow duration và số lease quá hạn trước khi thay đổi capacity.

### 13.2. Giới hạn waiter và producer

Một pool có 100 resource nhưng 100.000 caller chờ borrow vẫn có thể giữ lượng lớn thread/task và heap. Cần bounded request queue hoặc admission control phía trước pool.

Khi pool bão hòa:
- Từ chối sớm hoặc backpressure producer.
- Đặt timeout chờ borrow.
- Giảm concurrency của operation sử dụng resource.
- Không retry borrow ngay lập tức trong vòng lặp nóng.
- Ghi metric và trả lỗi có thể quan sát được.

## 14. Deadlock khi borrow nhiều resource

Một operation có thể cần hai resource từ cùng pool hoặc từ nhiều pool. Nếu operation A giữ resource 1 và chờ resource 2, operation B giữ resource 2 và chờ resource 1, cả hai có thể deadlock.

Các nguyên tắc:
1. Xác định thứ tự borrow nhất quán giữa các flow.
2. Nếu cần nhiều resource cùng pool, dùng API borrow nhiều resource nguyên tử nếu có.
3. Đặt timeout/deadline cho borrow.
4. Nếu borrow bước sau thất bại, return resource đã lấy trước đó.
5. Không gọi dependency hoặc chờ callback khi đang giữ resource không cần thiết.

Ví dụ rollback khi borrow thứ hai thất bại:

    Resource first = poolA.borrow();
    try {
        Resource second = poolB.borrow();
        try {
            useBoth(first, second);
        } finally {
            poolB.release(second);
        }
    } finally {
        poolA.release(first);
    }

try/finally bảo đảm resource đầu tiên được trả nếu borrow poolB ném exception. Trong code thực tế, dùng lease AutoCloseable để giảm lỗi thứ tự và double-return.

## 15. Invalidate thay vì return khi resource không còn an toàn

Không phải mọi đường kết thúc đều return resource bình thường. Có những tình huống cần loại bỏ:
- Socket đã reset, timeout hoặc protocol frame bị đọc dở.
- Buffer/native memory bị lỗi hoặc metadata không nhất quán.
- Compressor/decompressor báo corruption.
- File/channel bị đóng từ bên ngoài.
- TLS engine gặp trạng thái lỗi không thể reset.
- Reset/validation thất bại.
- Resource vượt max lifetime hoặc bị thu hồi bởi hệ điều hành.

Tách hai thao tác:
- Return: kết thúc lease và đưa resource khỏe mạnh về pool sau reset/validation.
- Invalidate/destroy: kết thúc lease và đóng/hủy resource, không cấp lại.

Nếu invalidate thất bại, ghi nhận lỗi và bảo đảm resource không bị đưa lại vào idle queue. Có thể cần quarantine để tránh tái sử dụng một object ở trạng thái không xác định.

## 16. Metrics và chẩn đoán ownership lỗi

Các metric hữu ích:
- Borrow success, borrow timeout và borrow rejection.
- Active, idle, pending và max pool size.
- Borrow wait time p50/p95/p99.
- Lease hold duration p50/p95/p99.
- Return, invalidate và destroy count.
- Return/reset/validation failure.
- Lease quá hạn hoặc chưa đóng.
- Double-close/double-return attempt.
- Resource identity đang active trong debug mode.
- Số resource được cấp lại sau reset.
- Pool exhaustion và thời gian chờ lâu nhất.

Nếu active count không giảm sau khi workload kết thúc, nghi lease leak. Nếu idle count lớn hơn max hoặc cùng resource identity xuất hiện trong nhiều lease active, nghi double-return hoặc pool corruption.

### 16.1. Debug lease có định danh

Trong môi trường test/staging, mỗi lease có thể ghi:
- Lease ID.
- Resource ID.
- Thời điểm borrow.
- Thread/trace đã borrow.
- Thời điểm return.
- Stack trace borrow khi bật debug sampling.

Không đưa user data, payload hoặc secret vào metric label. Stack trace và resource ID chi tiết nên có sampling để tránh overhead và cardinality cao.

### 16.2. Phân biệt leak với long hold hợp lệ

Một lease có thể được giữ lâu nhưng cuối cùng vẫn return. Đó là long hold, không nhất thiết là leak. Cần đo duration và biết owner/operation đang chờ gì.

Nếu resource bị giữ khi task đang chờ HTTP hoặc người dùng, hãy xem có thể chuyển bước đó ra ngoài lease scope không.

## 17. Kiểm thử borrow-return và use-after-return

Unit test nên xác minh contract ở từng đường:

| Tình huống | Kết quả mong đợi |
|---|---|
| Borrow và return bình thường | Active giảm, resource trở về idle |
| Exception trong khi dùng | finally/close vẫn return đúng một lần |
| Borrow timeout | Không return resource chưa nhận |
| Double close cùng lease | Chỉ một lần return nếu lease hỗ trợ idempotent close |
| Double return raw resource | Bị phát hiện hoặc test xác nhận pool từ chối |
| Use-after-return | Debug wrapper/test lease phát hiện stale access |
| Reset thất bại | Resource bị invalidate/destroy |
| Validation thất bại | Resource không được cấp lại |
| Executor reject | Caller cleanup lease và resource |
| Cancel trước khi task chạy | Task wrapper trả lease |
| Cancel khi task đang chạy | Task tự cleanup sau khi dừng |
| Callback completion | Lease chỉ đóng sau completion |
| Hai borrower đồng thời | Không cùng nhận một resource identity |
| Pool exhaustion | Timeout/reject theo policy, không chờ vô hạn |

### 17.1. Test identity để bắt double-return

Dùng pool rất nhỏ, có thể chỉ một resource. Hai borrower đồng thời ghi lại identity của resource. Không được có hai lease active cùng trỏ tới một identity nếu pool contract là exclusive borrow.

Sau khi trả resource, borrower cũ cố truy cập qua lease wrapper và xác nhận nhận IllegalStateException. Nếu test chỉ giữ raw ByteBuffer thì wrapper không thể chặn reference cũ; cần debug proxy hoặc instrumentation tại điểm sử dụng.

### 17.2. Test stale reference bằng generation token

Trong debug pool, mỗi lần borrow tăng generation của resource. Lease giữ generation tại thời điểm borrow. Mỗi operation qua wrapper kiểm tra generation hiện tại còn khớp và lease chưa đóng.

Khi return rồi borrow lại, generation thay đổi. Lease cũ sẽ bị phát hiện là stale. Đây là kỹ thuật kiểm thử/diagnostic; không thể gắn generation vào mọi raw Java object mà không có wrapper hoặc kiểm soát API.

### 17.3. Stress test race

Chạy nhiều thread/virtual thread cùng borrow, dùng, return, cancel và invalidate. Sau khi tất cả task kết thúc:
- Active lease phải bằng 0.
- Idle count không vượt max.
- Không có resource identity trùng giữa các lease active.
- Borrow count phải cân bằng với return + invalidate theo contract.
- Không có buffer bị ghi bởi hai borrower cùng lúc.
- Không có lease còn mở sau shutdown.

Dùng latch/barrier để tạo race có thể lặp lại; không dựa vào sleep để đoán thứ tự thread.

## 18. Những lỗi thường gặp

1. Giữ raw reference rồi tiếp tục dùng sau return.
2. Nghĩ biến Java hết hiệu lực khi pool nhận resource lại.
3. Return buffer trong khi callback hoặc worker vẫn đang dùng.
4. Hai component cùng nghĩ mình sở hữu một lease.
5. Double-return resource trực tiếp.
6. Chỉ reset position/limit mà quên dữ liệu cũ trong buffer.
7. Đưa socket hoặc channel lỗi trở lại pool.
8. Nghĩ pool thread-safe đồng nghĩa resource được borrow cũng thread-safe.
9. Dùng lease wrapper nhưng vẫn để raw reference thoát khỏi scope.
10. Chuyển lease sang executor nhưng không cleanup khi reject.
11. Cancel task trước khi chạy và trông chờ finally bên trong run().
12. Return từ cancel handler trong khi task vẫn đang chạy.
13. Gọi close() nhiều lần từ timeout và completion callback.
14. Giữ pooled resource trong ThreadLocal qua nhiều task.
15. Tăng pool size để che borrow leak.
16. Chờ borrow vô hạn hoặc giữ nhiều resource trong khi chờ pool khác.
17. Không invalidate resource sau reset/validation failure.
18. Chỉ đo active count mà không đo hold duration và borrow wait.

## 19. Checklist thiết kế và review

Trước khi đưa pool ngoài JDBC vào production, hãy xác nhận:
- Mỗi lần borrow có đúng một lease và một owner.
- Contract nói rõ exclusive/shared access và thread-safety.
- Caller không dùng resource sau return/invalidate.
- Raw reference không thoát khỏi lease scope nếu có thể tránh.
- Return diễn ra sau khi mọi operation/callback đã kết thúc.
- Double-return được ngăn bằng ownership và lease state.
- Reset và validation được thực hiện theo loại resource.
- Resource hỏng được invalidate/destroy, không quay lại idle pool.
- Buffer state và sensitive bytes được xử lý đúng.
- Reference-counted resource có retain/release cân bằng.
- Async handoff có owner rõ và xử lý reject/cancel-before-start.
- Cancellation khi đang chạy chỉ cleanup sau khi operation dừng.
- Borrow timeout và waiter/concurrency có giới hạn.
- Multi-pool borrow có thứ tự nhất quán và rollback khi thất bại.
- Có metric borrow wait, hold time, active/idle, return/invalidate và lỗi cleanup.
- Có test success, exception, double-return, use-after-return, reset failure và race.
- Shutdown đóng resource đang active theo deadline và không để lease mồ côi.

Ownership khi borrow-return là hợp đồng về thời gian sử dụng, không chỉ là lời gọi release(). Khi borrow thành công, một caller nhận quyền dùng resource; khi return, quyền đó kết thúc và pool có thể cấp lại cùng instance ngay lập tức. Hãy gắn resource với lease có owner duy nhất, đóng lease trên mọi đường kết thúc, reset/validate trước khi tái sử dụng và invalidate khi trạng thái không còn an toàn. Quy tắc không dùng sau khi trả bảo vệ dữ liệu, memory, socket và toàn bộ caller dùng chung pool.

