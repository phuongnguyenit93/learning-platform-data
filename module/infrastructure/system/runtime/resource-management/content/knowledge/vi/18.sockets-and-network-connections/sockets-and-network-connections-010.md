# Giới hạn số byte đang chờ gửi cho client chậm

Một server có thể tạo response nhanh hơn tốc độ client nhận dữ liệu. Client ở mạng di động yếu, ứng dụng phía client ngừng đọc socket, kết nối bị nghẽn hoặc client cố tình đọc rất chậm đều khiến thao tác gửi bị chậm lại. TCP sẽ điều tiết luồng dữ liệu, nhưng phần response mà ứng dụng đã tạo vẫn có thể nằm trong queue outbound của server.

Nếu queue chỉ giới hạn số message hoặc không có giới hạn, một client chậm có thể giữ hàng trăm megabyte payload, ByteBuffer, object graph và request context trong heap. Nhiều client chậm cùng lúc sẽ làm heap tăng, GC nhiều hơn, file descriptor và socket tồn tại lâu, đồng thời chiếm executor hoặc event loop. Đây là vấn đề quản lý tài nguyên runtime, không chỉ là vấn đề network throughput.

Giải pháp là giới hạn **số byte đang chờ gửi**, theo từng kết nối và trên toàn server; dùng high/low watermark để điều tiết producer; xử lý partial write; đặt deadline và chính sách cho client không tiến triển; và giải phóng buffer/queue đúng lúc khi kết nối đóng. Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**, tập trung vào CPU, heap/off-heap, thread, file, socket, connection pool và buffer.

## 1. Vì sao client chậm làm server giữ nhiều tài nguyên?

TCP cung cấp luồng byte có thứ tự và có cơ chế flow control/congestion control. Khi client đọc chậm hoặc cửa sổ nhận của client giảm, server không thể đẩy dữ liệu đi với tốc độ như trước. Kernel có thể giữ một phần dữ liệu trong send buffer; phần còn lại vẫn nằm trong buffer của ứng dụng.

Với non-blocking I/O, một lần ghi có thể:

- Ghi hết buffer.
- Chỉ ghi một phần buffer.
- Ghi 0 byte vì socket hiện chưa thể nhận thêm dữ liệu.

Phần byte chưa được ghi phải được giữ lại để gửi sau. Nếu ứng dụng tiếp tục tạo response và enqueue mà không giới hạn, pending queue tăng liên tục.

### 1.1. Hai lớp buffer khác nhau

| Lớp | Nội dung | Ai quản lý |
|---|---|---|
| Application outbound queue | ByteBuffer, payload, frame và message chưa được socket chấp nhận | Ứng dụng/framework |
| Kernel socket send buffer | Byte đã được hệ điều hành nhận từ ứng dụng nhưng chưa được truyền/acknowledge hoàn tất | Kernel/network stack |

Giới hạn queue của ứng dụng không tự giới hạn kernel send buffer. Ngược lại, tăng socket send buffer cũng không giải quyết queue ứng dụng không giới hạn.

Với `SocketChannel.write()`, số byte được trả về là số byte đã được channel chấp nhận. Điều đó không chứng minh client application đã đọc hoặc xử lý byte đó; dữ liệu vẫn có thể đang ở kernel/network path. Ứng dụng có thể giảm phần pending của queue riêng khi write thành công, nhưng cần theo dõi socket/kernel metrics riêng nếu muốn hiểu toàn bộ đường truyền.

### 1.2. Tác động lên heap và off-heap

Một message đang chờ gửi có thể giữ:

- Payload dạng byte array hoặc String đã encode.
- ByteBuffer heap hoặc direct.
- Frame header, compression state và TLS record buffer.
- Object tham chiếu tới request, user/session và tracing context.
- Callback, promise hoặc completion handle.

Vì vậy, chỉ đếm số message không đủ. Một queue có 100 message 1 KiB rất khác queue có 100 message 10 MiB. Cần đo byte pending và có thể thêm giới hạn số item để kiểm soát overhead của nhiều buffer nhỏ.

## 2. Đếm byte thay vì chỉ đếm message

Định nghĩa pending bytes của một kết nối là tổng số byte payload đã được ứng dụng tạo và giữ để gửi nhưng chưa được socket chấp nhận hoặc chưa bị loại bỏ theo chính sách.

\[
\text{pendingBytes}
=
\sum_{\text{buffer trong queue}}\text{remainingBytes(buffer)}
\]

Khi enqueue:

\[
\text{pendingBytes}_{new}
\;=\;
\text{pendingBytes}_{old}
+
\text{bytesEnqueued}
\]

Khi socket write thành công:

\[
\text{pendingBytes}_{new}
\;=\;
\text{pendingBytes}_{old}
-
\text{bytesWritten}
\]

Khi đóng kết nối và loại bỏ queue:

\[
\text{pendingBytes}_{new}=0
\]

Phải trả lại đúng lượng byte đã reserve cho global budget và giải phóng buffer reference. Nếu release hai lần, bộ đếm global có thể âm hoặc cho phép vượt giới hạn; nếu quên release, server sẽ từ chối nhầm các kết nối mới dù queue đã trống.

### 2.1. Có ít nhất ba loại giới hạn

| Giới hạn | Mục đích |
|---|---|
| Per-connection pending bytes | Một client không giữ quá nhiều bộ nhớ |
| Global pending bytes | Tổng queue outbound của server nằm trong heap/off-heap budget |
| Pending item/buffer count | Ngăn hàng triệu buffer rất nhỏ tạo overhead object lớn |

Có thể bổ sung quota theo tenant, user, route hoặc loại response. Một tenant mở nhiều kết nối không nên nhân ngân sách per-connection lên vô hạn.

### 2.2. Tính budget từ memory budget

Không lấy toàn bộ heap làm outbound budget. Dành phần lớn heap cho request đang xử lý, cache, framework, GC headroom và các object khác. Outbound queue chỉ nhận một phần được xác định bằng load test.

Ví dụ, nếu service dành 256 MiB cho pending outbound payload, giới hạn toàn tiến trình có thể đặt thấp hơn mức đó để còn chỗ cho ByteBuffer/object overhead và các biến động. Giới hạn mỗi connection cần đủ nhỏ để một vài client chậm không chiếm hết global budget.

Số byte payload không bằng chính xác retained heap. Một ByteBuffer có object overhead, backing array có alignment/metadata; TLS hoặc framework có thể giữ bản sao encoded/unencrypted. Nếu cần hard memory bound, đo retained memory và direct memory trong workload thực, sau đó đặt budget an toàn thấp hơn.

## 3. Chọn chính sách khi queue chạm ngưỡng

Không nên chờ đến khi queue đạt hard cap mới hành động. Dùng hai watermark:

- **High watermark:** ngừng hoặc giảm tạo thêm output cho kết nối.
- **Low watermark:** cho producer tiếp tục khi pending bytes giảm đủ thấp.

Ví dụ, high watermark 4 MiB và low watermark 2 MiB cho một kết nối. Khi queue vượt 4 MiB, server đánh dấu kết nối không writable và tạm dừng producer. Khi queue giảm xuống dưới 2 MiB, server bật producer lại. Khoảng cách giữa hai ngưỡng tránh trạng thái bật/tắt liên tục khi pending bytes dao động quanh một mốc.

Các con số chỉ minh họa; phải đo theo payload, heap budget, số kết nối đồng thời và tốc độ mạng.

### 3.1. Backpressure về phía producer

Khi client chậm, server cần truyền tín hiệu ngược lên nơi tạo dữ liệu:

- Tạm dừng đọc/consume nguồn dữ liệu nếu protocol và framework hỗ trợ.
- Yêu cầu upstream publisher giảm tốc hoặc tạm dừng subscription.
- Chỉ tạo chunk tiếp theo khi queue có capacity.
- Không serialize toàn bộ response lớn trước khi kiểm tra budget.
- Đặt deadline cho producer đang chờ writable.

Nếu producer không thể pause, cần từ chối hoặc hủy công việc. Chỉ đặt queue cap mà vẫn tạo payload lớn trước khi enqueue sẽ không bảo vệ được heap.

### 3.2. Chính sách khi đạt hard limit

Khi pending bytes chạm hard cap, chọn theo semantics của protocol và nghiệp vụ:

| Loại dữ liệu | Chính sách có thể phù hợp |
|---|---|
| Response HTTP thông thường | Hủy response/đóng connection nếu không thể hoàn tất trong deadline |
| Stream telemetry có thể bỏ mẫu | Drop/coalesce dữ liệu cũ hoặc mới theo quy tắc được định nghĩa |
| Snapshot trạng thái | Chỉ giữ snapshot mới nhất thay vì xếp mọi snapshot |
| File download | Pause nguồn đọc, tiếp tục theo chunk; nếu hết deadline thì đóng và cho phép client resume |
| Message cần đảm bảo giao nhận | Dừng producer, ghi durable queue hoặc báo lỗi; không âm thầm drop |
| WebSocket event không quan trọng | Drop/coalesce event theo loại và sequence nếu protocol cho phép |

Không xóa ngẫu nhiên byte khỏi một TCP stream. TCP là luồng byte có thứ tự; bỏ một phần frame có thể làm client không thể parse phần còn lại. Drop chỉ an toàn khi tầng ứng dụng định nghĩa message boundary, sequence và semantics cho việc mất message.

## 4. High/low watermark và hard cap

Một cấu hình thường có:

- Low watermark: resume producer.
- High watermark: pause producer.
- Hard per-connection cap: từ chối thêm dữ liệu hoặc đóng kết nối theo policy.
- Hard global cap: ngăn tổng pending bytes vượt ngân sách server.
- Item cap: giới hạn số buffer/message.

High watermark nên thấp hơn hard cap để có khoảng thời gian cho producer dừng. Hard cap là lớp bảo vệ cuối cùng khi producer không hợp tác hoặc có race.

Ví dụ:

| Mức | Pending bytes mỗi connection | Hành động |
|---|---:|---|
| Bình thường | Dưới 2 MiB | Tiếp tục gửi/nhận output |
| Low watermark | 2 MiB | Nếu đang paused và đã xuống tới đây, resume producer |
| High watermark | 4 MiB | Pause producer, không tạo chunk mới |
| Hard cap | 8 MiB | Reject output mới hoặc đóng connection theo policy |

Không đặt low watermark bằng high watermark. Hysteresis giảm thrashing và dao động liên tục giữa writable/non-writable.

## 5. Non-blocking write và partial write

Với NIO non-blocking, socket write không nhất thiết tiêu thụ hết buffer. Ứng dụng cần giữ phần còn lại và đăng ký nhận sự kiện writable để thử lại.

Ví dụ sau minh họa queue theo byte cho một connection. Mọi phương thức của `OutboundQueue` phải được gọi trên cùng event-loop thread của connection; global budget là bộ đếm thread-safe dùng chung toàn server.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SocketChannel;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.atomic.AtomicLong;

final class ByteBudget {
    private final long limit;
    private final AtomicLong used = new AtomicLong();

    ByteBudget(long limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        this.limit = limit;
    }

    boolean tryReserve(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be >= 0");
        }
        while (true) {
            long current = used.get();
            if (bytes > limit - current) {
                return false;
            }
            if (used.compareAndSet(current, current + bytes)) {
                return true;
            }
        }
    }

    void release(long bytes) {
        if (bytes < 0) {
            throw new IllegalArgumentException("bytes must be >= 0");
        }
        if (bytes == 0) {
            return;
        }
        while (true) {
            long current = used.get();
            if (bytes > current) {
                throw new IllegalStateException("Global byte budget bị release quá mức");
            }
            if (used.compareAndSet(current, current - bytes)) {
                return;
            }
        }
    }

    long usedBytes() {
        return used.get();
    }
}

final class OutboundQueue {
    private final Deque<ByteBuffer> buffers = new ArrayDeque<>();
    private final long perConnectionLimit;
    private final int maxBuffers;
    private final ByteBudget globalBudget;
    private long pendingBytes;

    OutboundQueue(long perConnectionLimit,
                  int maxBuffers,
                  ByteBudget globalBudget) {
        if (perConnectionLimit < 0 || maxBuffers < 0) {
            throw new IllegalArgumentException("Queue limits must be >= 0");
        }
        this.perConnectionLimit = perConnectionLimit;
        this.maxBuffers = maxBuffers;
        this.globalBudget = globalBudget;
    }

    // Chỉ gọi trên event loop của connection.
    boolean tryEnqueue(ByteBuffer source) {
        int bytes = source.remaining();
        if (bytes == 0) {
            return true;
        }
        if (buffers.size() >= maxBuffers ||
                bytes > perConnectionLimit - pendingBytes) {
            return false;
        }
        if (!globalBudget.tryReserve(bytes)) {
            return false;
        }

        try {
            // Queue sở hữu bản copy; caller có thể tái sử dụng buffer gốc sau khi return.
            ByteBuffer owned = ByteBuffer.allocate(bytes);
            owned.put(source.duplicate());
            owned.flip();
            buffers.addLast(owned);
            pendingBytes += bytes;
            return true;
        } catch (RuntimeException | Error failure) {
            globalBudget.release(bytes);
            throw failure;
        }
    }

    // SocketChannel phải ở non-blocking mode; gọi khi channel writable.
    long flush(SocketChannel channel) throws IOException {
        long writtenTotal = 0;
        while (!buffers.isEmpty()) {
            ByteBuffer head = buffers.peekFirst();
            int written = channel.write(head);
            if (written > 0) {
                pendingBytes -= written;
                globalBudget.release(written);
                writtenTotal += written;
            }
            if (head.hasRemaining()) {
                break; // Partial write hoặc socket hiện chưa nhận thêm được.
            }
            buffers.removeFirst();
        }
        return writtenTotal;
    }

    long pendingBytes() {
        return pendingBytes;
    }

    // Chỉ gọi sau khi connection đã ngừng ghi và queue không còn được sử dụng.
    void discardAfterClose() {
        long discarded = pendingBytes;
        buffers.clear();
        pendingBytes = 0;
        globalBudget.release(discarded);
    }
}
~~~

Ví dụ chỉ minh họa byte budget và queue per connection; production cần thêm low/high watermark, max frame size, deadline, metric và xử lý đóng channel. `tryEnqueue` copy payload để queue sở hữu bộ nhớ; caller không được sửa source trong lúc copy. Trong ví dụ này, source đã được tạo trước khi gọi `tryEnqueue`, nên budget chỉ kiểm soát bản copy thuộc outbound queue; payload nguồn vẫn tiêu thụ memory riêng. Nếu cần hard-bound cả producer memory, reserve dung lượng trước khi serialize hoặc tạo dữ liệu theo chunk có giới hạn rồi enqueue từng chunk. Có thể chuyển ownership buffer để tránh copy, nhưng producer phải ngừng sử dụng buffer sau khi chuyển. Các thao tác queue và `pendingBytes` phải được serialize trên event loop; không gọi trực tiếp từ nhiều thread.

Khi `flush` ghi được một phần, queue giữ phần còn lại trong buffer đầu tiên. Event loop tiếp tục quan tâm `OP_WRITE`; khi queue trống, bỏ `OP_WRITE` để selector không liên tục đánh thức vì socket thường writable. Khi connection đóng, dừng mọi lần flush trước khi gọi `discardAfterClose`, nếu không byte budget có thể bị release trong lúc một write khác vẫn chạy.

### 5.1. Chỉ giảm pending khi byte được chấp nhận

Không giảm pending bytes khi bắt đầu gọi write. Chỉ giảm theo số byte trả về dương. Nếu write trả 0, giữ nguyên phần còn lại và đợi sự kiện writable tiếp theo.

Nếu write ném IOException hoặc connection bị đóng, đóng/ngừng connection, fail các promise/message còn lại, rồi gọi cleanup queue trên event loop để release đúng số byte pending. Không giữ buffer sau khi connection đã kết thúc.

### 5.2. Copy hay transfer ownership?

Copy payload giúp queue có ownership độc lập, nhưng làm tăng allocation và memory bandwidth. Có thể chuyển ownership của buffer từ producer sang queue để tránh copy, với điều kiện producer cam kết không đọc/sửa/release buffer nữa.

Với direct buffer pool hoặc reference-counted buffer, phải giữ reference tới khi mọi write hoàn tất hoặc connection đóng. Không release buffer ngay sau khi enqueue nếu queue còn sử dụng nó.

## 6. Quản lý global byte budget

Giới hạn per-connection không đủ nếu có hàng nghìn connection. Ví dụ 10.000 connection, mỗi connection được phép 4 MiB, tạo ra theoretical allowance khoảng 40 GiB. Dù từng connection nằm trong giới hạn, tổng server vẫn có thể cạn heap.

Global budget phải được reserve trước khi enqueue và release khi:

- Byte được socket write chấp nhận.
- Message bị drop/reject trước khi gửi.
- Connection đóng và queue bị discard.
- Producer thất bại trước khi ownership được chuyển cho queue.

Nếu reserve global thất bại, producer cần nhận backpressure/rejection. Không được bypass global budget chỉ vì per-connection queue còn chỗ.

### 6.1. Chia budget theo tenant hoặc traffic class

Global budget có thể bị một tenant hoặc một nhóm kết nối chiếm hết. Có thể phân chia:

- Per-connection cap.
- Per-tenant cap.
- Per-route hoặc traffic-class cap.
- Global process cap.

Không nhất thiết phải reserve tất cả lớp bằng nhiều bộ đếm độc lập nếu việc rollback phức tạp. Có thể dùng một admission controller quản lý reservation theo hierarchy và release đúng một lần.

### 6.2. Tránh race khi enqueue và close

Enqueue, flush và close phải tuân theo cùng một lifecycle. Nếu close đồng thời với enqueue, có thể xảy ra:

- Byte budget đã reserve nhưng buffer không được thêm vào queue.
- Queue bị clear rồi producer lại thêm buffer vào connection đã đóng.
- Budget được release hai lần.
- Callback ghi tiếp sau khi socket close.

Giải pháp phổ biến là serialize các thao tác connection trên event loop. Thread khác gửi command tới event loop; command cần được admission-control trước khi được xếp vào queue của event loop để tránh biến command queue thành một queue unbounded khác.

Nếu dùng nhiều thread trực tiếp, cần state machine/lock hoặc atomic reservation bao trùm enqueue và close; không chỉ bảo vệ mỗi counter.

## 7. Backpressure trong framework và protocol

Nhiều framework cung cấp cơ chế báo channel có writable hay không:

- Netty có write buffer watermark và `Channel.isWritable()`.
- Reactive Streams có demand/request để subscriber chỉ phát số phần tử đã được yêu cầu.
- HTTP/2 có flow control theo stream và connection.
- WebSocket framework có outbound buffer và giới hạn message/connection tùy implementation.

Hãy dùng cơ chế backpressure của framework thay vì tự tạo queue thứ hai không giới hạn. Dù framework có watermark, vẫn cần xác minh nó tính byte ở lớp nào, có tính TLS/compression buffer không và hard limit toàn server được đặt ở đâu.

### 7.1. HTTP/2 có hai tầng flow control

HTTP/2 có flow-control window ở cấp stream và connection. Một stream chậm có thể bị giới hạn window riêng; tổng connection window cũng giới hạn byte đang được gửi trên connection. Tuy nhiên, ứng dụng vẫn có thể tạo payload và queue trước khi giao cho HTTP/2 stack.

Vì vậy, flow control của protocol không thay thế application admission control. Với nhiều stream trên một connection, cần giới hạn pending bytes theo stream và theo connection để một stream không chiếm hết memory của connection.

### 7.2. TLS và compression làm thay đổi memory footprint

Payload logic, encoded frame và encrypted record có thể cùng tồn tại trong memory ở một thời điểm. Compression có thể làm output nhỏ hơn hoặc lớn hơn tùy dữ liệu; TLS thêm framing và buffer riêng.

Đo budget tại lớp nơi buffer thực sự được giữ. Nếu framework quản lý TLS buffer, theo dõi cả application pending bytes lẫn framework/direct memory. Không cộng cùng một vùng buffer hai lần trong dashboard, nhưng cũng không bỏ sót bản sao do encode/compress.

## 8. Xử lý client chậm hoặc không còn đọc

Không phải mọi queue lớn đều là client lỗi. Một file download lớn có thể hợp lệ nếu có throughput ổn định. Nên nhận diện slow consumer qua nhiều tín hiệu:

- Pending bytes tăng liên tục.
- Write progress thấp hoặc không có trong một khoảng thời gian.
- Tuổi của buffer/message lâu nhất tăng.
- Queue wait và response duration vượt SLA.
- TCP ACK progress chậm, receive window thu hẹp hoặc retransmission tăng theo quan sát hệ thống.
- Connection giữ nhiều memory hơn budget được cấp.

TCP ACK chỉ phản ánh tiến triển ở tầng TCP; nó không chứng minh ứng dụng client đã đọc hoặc xử lý dữ liệu. Nếu nghiệp vụ cần xác nhận client đã tiêu thụ message, phải có acknowledgment ở tầng ứng dụng. Chỉ dựa vào pending bytes có thể đóng nhầm client đang tải file lớn nhưng đều đặn. Kết hợp queue size với tốc độ tiến triển và deadline.

### 8.1. Deadline và idle write timeout

Đặt:

- Deadline tổng cho response/stream.
- Write-progress timeout: không có byte nào được gửi trong thời gian quy định.
- Maximum pending age: message không được giữ quá lâu.
- Maximum connection lifetime hoặc idle timeout theo protocol.

Khi hết hạn, dừng producer, fail response/stream và đóng connection nếu không còn cách tiếp tục an toàn. Với request/response có thể retry, trả mã lỗi phù hợp trước khi headers/body đã commit; sau khi đã gửi một phần response, không thể thay response đó bằng một status mới trên cùng HTTP response.

### 8.2. Slow client policy

Chính sách có thể gồm:

1. Pause producer tại high watermark.
2. Chờ đến low watermark trong một deadline.
3. Nếu không tiến triển, từ chối thêm message hoặc hủy stream.
4. Nếu connection tiếp tục giữ quá nhiều tài nguyên, đóng connection.
5. Release queue bytes, buffer và callback/promise sau khi socket dừng sử dụng.

Với stream lâu dài, có thể gửi heartbeat nhỏ nếu protocol cho phép, nhưng heartbeat không chứng minh client đang tiêu thụ payload. Theo dõi write progress của dữ liệu thực.

## 9. Công bằng giữa các client

Một client chậm không nên chiếm toàn bộ global budget và làm client khác bị từ chối. Dùng per-connection cap kết hợp global budget; có thể thêm quota theo tenant và scheduler công bằng.

Các chiến lược:

- Round-robin giữa connection có dữ liệu chờ.
- Weighted fair queue theo tenant/traffic class.
- Giới hạn số byte flush mỗi connection trong một vòng event loop.
- Ưu tiên response nhỏ/interactive so với bulk transfer nếu SLA yêu cầu.
- Giới hạn số stream đồng thời trên một client.

Không để một connection có queue lớn giữ event loop quá lâu bằng cách flush vô hạn trong một lượt. Đặt write quantum, ví dụ tối đa một số byte hoặc thời gian CPU mỗi lượt, rồi quay lại các connection khác.

## 10. Blocking I/O và virtual thread

Virtual thread có thể làm mô hình một task/connection dễ mở rộng hơn khi task chờ I/O, nhưng không loại bỏ outbound memory budget. Một virtual thread bị block khi ghi cho client chậm vẫn có thể giữ:

- Request state và object graph.
- Payload đang gửi.
- Buffer và resource lease.
- Authentication/tracing context.
- Connection/session state.

Tạo một virtual thread cho mỗi response không thay thế giới hạn số byte pending. Nếu client không đọc, task vẫn có thể tồn tại lâu và giữ heap. Dùng timeout, admission control và giới hạn buffer như với non-blocking I/O.

Với blocking socket API, timeout đọc như `SO_TIMEOUT` không phải write timeout tổng quát. Không giả định đặt read timeout sẽ giới hạn thời gian `OutputStream.write()`. Nếu cần kiểm soát write progress chặt, cân nhắc NIO non-blocking hoặc API/framework có write timeout/backpressure semantics rõ.

## 11. Đóng kết nối và thu hồi queue

Khi đóng connection:

1. Chuyển connection state sang closing để từ chối enqueue mới.
2. Ngừng producer và callback có thể tạo thêm output.
3. Ngừng đăng ký/đọc sự kiện writable.
4. Đóng channel/socket theo policy.
5. Xóa queue pending sau khi không còn write đang chạy.
6. Release global/per-tenant byte reservations và buffer references đúng một lần.
7. Fail completion promise của message chưa gửi.
8. Ghi metric bytes discarded và lý do close.

Không clear queue trước khi ngăn producer enqueue mới. Nếu producer và event loop không cùng thread, cần serialize state transition và cleanup để tránh leak reservation hoặc use-after-release.

Với buffer reference-counted, release từng reference đúng ownership contract. Nếu một payload được chia sẻ giữa nhiều connection, mỗi connection giữ một reference và chỉ trả reference của nó; không giải phóng vùng nhớ chung khi connection đầu tiên đóng.

## 12. Observability: biết queue tăng vì đâu

Theo dõi tối thiểu:

| Nhóm | Metric |
|---|---|
| Per connection | Pending bytes, queued buffers/items, oldest item age |
| Global | Total pending bytes, budget utilization, rejected enqueue |
| Progress | Bytes written/sec, last successful write time, zero/partial write count |
| Backpressure | High-watermark transitions, paused duration, resume count |
| Slow client | Connections vượt write-progress timeout, connections bị đóng |
| Memory | Heap/direct memory, outbound buffer bytes, allocation rate |
| Socket | Open sockets/FD, send queue/kernel metrics nếu OS cung cấp |
| Framework | Writable channels, pending promises, TLS/compression buffer |
| Outcome | Bytes discarded, failed response, client disconnect reason |

Đặt alert theo tỷ lệ global budget và xu hướng, ví dụ pending bytes tăng liên tục trong nhiều cửa sổ hoặc nhiều connection vượt write-progress timeout. Không tạo metric label theo IP/connection ID vì cardinality sẽ tăng không giới hạn; dùng log/trace có sampling cho từng connection.

### 12.1. Chẩn đoán bằng hệ điều hành

Trên Linux, có thể kiểm tra socket và queue bằng công cụ như:

~~~bash
ss -tin
ss -m
cat /proc/net/sockstat
~~~

Các lệnh này cung cấp thông tin TCP state, retransmission, send/receive queue hoặc socket memory tùy kernel và quyền. Diễn giải chúng cùng application pending bytes; kernel send queue khác queue của framework.

Trên Windows, dùng TCP connection counters, Performance Monitor và công cụ network diagnostics của nền tảng để xem connection count, send queue/throughput và retransmission. Luôn ghép với metric ứng dụng vì OS không biết message nào đang nằm trong queue Java.

## 13. Quy trình xử lý outbound queue tăng cao

1. Xác định global pending bytes, số connection vượt high watermark và queue age.
2. Phân loại workload: download, event stream, response API, WebSocket hay HTTP/2.
3. Kiểm tra write progress, partial/zero writes và socket/kernel send queue.
4. Xác định producer nào tiếp tục tạo output khi consumer chậm.
5. Tạm pause hoặc giảm tốc producer.
6. Kiểm tra per-connection, tenant và global byte budget có được áp dụng ở mọi đường enqueue không.
7. Đóng hoặc hủy connection không tiến triển theo deadline.
8. Xác minh queue clear/release không race với writer hoặc producer.
9. Kiểm tra heap/direct memory và số buffer còn được giữ.
10. Tăng tải trở lại từng bước và xác minh low watermark resume hoạt động.

Không chỉ tăng socket send buffer, heap hoặc queue cap để che vấn đề. Nếu tốc độ producer lâu dài cao hơn tốc độ client, queue sẽ tiếp tục tăng cho tới khi chạm một giới hạn nào đó.

## 14. Load test client chậm

Một bài test hữu ích cần mô phỏng client đọc chậm, dừng đọc tạm thời và đóng kết nối giữa chừng.

Quy trình:

1. Tạo nhiều client với tốc độ đọc khác nhau: bình thường, chậm, pause/resume và không đọc.
2. Gửi response có kích thước nhỏ, trung bình và lớn.
3. Tăng số connection và tốc độ producer theo từng nấc.
4. Đo pending bytes mỗi connection và toàn server.
5. Xác nhận high watermark pause producer và low watermark resume đúng.
6. Chạm per-connection cap và global cap; kiểm tra reject policy.
7. Ngắt client khi queue đang có dữ liệu; xác minh buffer và reservation được release.
8. Kiểm tra một client chậm không làm client nhanh bị starvation.
9. Theo dõi heap, direct memory, GC, socket/FD và event-loop latency.
10. Xác nhận pending bytes trở về baseline sau khi client đóng hoặc hoàn tất.

Test cả payload lớn và nhiều message nhỏ. Byte cap bảo vệ payload memory; item cap bảo vệ object overhead. Nếu dùng TLS/compression, chạy test với đúng cấu hình production để đo thêm buffer.

## 15. Những sai lầm thường gặp

1. **Chỉ giới hạn số message:** message size khác nhau rất lớn.
2. **Chỉ giới hạn per connection:** tổng số connection làm global memory vượt ngân sách.
3. **Không có item cap:** hàng triệu buffer nhỏ vẫn tiêu thụ nhiều object overhead.
4. **Giảm pending khi enqueue hoặc bắt đầu write:** chỉ giảm khi byte đã được socket chấp nhận hoặc queue bị loại bỏ.
5. **Giả định một write gửi hết buffer:** non-blocking write có thể partial hoặc trả 0.
6. **Không xử lý queue khi connection close:** global reservation và direct buffer bị leak.
7. **Tạo payload lớn trước admission check:** heap đã bị tiêu thụ trước khi queue từ chối.
8. **Chỉ tăng SO_SNDBUF:** không giới hạn application queue.
9. **Để producer tiếp tục chạy ở high watermark:** queue vẫn tăng dù có watermark.
10. **Dùng một global cap không có per-client fairness:** một client có thể chiếm hết budget.
11. **Đóng client chỉ dựa trên queue size:** có thể đóng nhầm download đang tiến triển.
12. **Dùng SO_TIMEOUT như write timeout:** read timeout không phải write deadline tổng quát.
13. **Drop byte tùy ý trong TCP stream:** làm hỏng framing và protocol.
14. **Tin virtual thread giải quyết slow consumer:** task vẫn giữ payload, buffer và request state.
15. **Không đo direct/framework/TLS buffer:** heap metric đơn lẻ không thể hiện toàn bộ memory footprint.

## 16. Checklist giới hạn outbound bytes

- Đã đo pending bytes theo connection và global process.
- Đã đặt per-connection, per-tenant, global byte budget và item cap.
- Admission check diễn ra trước khi tạo/serialize payload lớn.
- Có high/low watermark và producer backpressure.
- Partial write và zero-byte write được xử lý đúng.
- Pending bytes chỉ giảm theo số byte thực sự được socket chấp nhận hoặc bị discard.
- Có deadline/write-progress timeout cho slow client.
- Hard cap có policy rõ: pause, reject, drop/coalesce theo semantics hoặc close.
- Không drop tùy ý byte của một TCP stream.
- Queue, buffer và global reservation được cleanup đúng một lần khi close.
- Enqueue/flush/close được serialize hoặc có state machine an toàn.
- Có fairness để một client không chiếm toàn bộ budget.
- Theo dõi heap, direct memory, TLS/framework buffer và socket metrics.
- Load test có client chậm, client không đọc và disconnect giữa chừng.
- Xác minh pending bytes trở về baseline sau completion/close.

Giới hạn số byte đang chờ gửi biến tốc độ client thành một ngân sách có thể kiểm soát. Khi mỗi connection có cap riêng, toàn server có global budget, producer dừng ở high watermark, partial write được accounting chính xác và client không tiến triển bị xử lý theo deadline, một kết nối chậm sẽ không thể giữ vô hạn heap, buffer và tài nguyên socket của cả ứng dụng.
