# Giới hạn kích thước từng phần tử và tổng byte trong hàng đợi

## 1. Vì sao queue cần hai giới hạn bộ nhớ?

Một hàng đợi hữu hạn thường được cấu hình bằng số phần tử tối đa. Ví dụ, ArrayBlockingQueue có capacity 500 nghĩa là queue không nhận quá 500 phần tử cùng lúc. Giới hạn này kiểm soát số entry, nhưng chưa bảo đảm lượng bộ nhớ mà queue giữ.

Nếu mỗi phần tử là một object nhỏ vài trăm byte, 500 phần tử có thể rất nhẹ. Nếu mỗi phần tử chứa payload 4 MiB, cùng queue đó có thể giữ khoảng 2 GiB payload, chưa tính object, metadata và bản sao. Vì vậy, giới hạn số phần tử không đủ để bảo vệ heap hoặc memory limit của container khi kích thước payload thay đổi.

Một queue an toàn cần kiểm soát ít nhất hai đại lượng:

1. **Kích thước tối đa của từng phần tử**: ngăn một message hoặc payload đơn lẻ chiếm quá nhiều bộ nhớ.
2. **Tổng byte được giữ trong queue hoặc pipeline**: ngăn nhiều phần tử hợp lệ cộng dồn vượt ngân sách.

Giới hạn số phần tử vẫn hữu ích vì mỗi entry có overhead riêng và vì hệ thống cần giới hạn số tác vụ đang chờ. Trong thực tế nên kết hợp cả ba giới hạn: số phần tử, kích thước tối đa mỗi phần tử và tổng byte.

Nếu chỉ giới hạn tổng byte, hàng triệu phần tử rất nhỏ vẫn có thể tạo ra lượng object và chi phí quản lý lớn. Nếu chỉ giới hạn kích thước từng phần tử, nhiều phần tử nhỏ vẫn có thể cộng dồn đến mức làm cạn bộ nhớ. Nếu chỉ giới hạn số phần tử, một phần tử rất lớn có thể chiếm phần lớn ngân sách.

Bài học này trình bày cách xác định kích thước cần đo, thiết kế byte budget an toàn khi có nhiều producer, áp dụng giới hạn trước khi cấp phát payload, xử lý phần tử có kích thước chưa biết và xác minh hệ thống dưới tải đồng thời.

## 2. Phân biệt kích thước phần tử và dung lượng queue

### 2.1. Kích thước logic của một phần tử

Một phần tử có thể là:

- Một message nhận từ broker.
- Một HTTP request body hoặc response body.
- Một bản ghi cần xử lý.
- Một chunk dữ liệu streaming.
- Một object chứa byte array, ByteBuffer hoặc ByteBuf.
- Một task có payload và metadata đi kèm.

Kích thước cần giới hạn phải phản ánh dữ liệu mà hệ thống thực sự giữ. Với payload nhị phân, có thể đo số byte. Với object phức tạp, kích thước serialized không nhất thiết bằng retained heap size. Một object có thể tham chiếu tới nhiều object khác, buffer hoặc dữ liệu dùng chung.

Vì thế, trước khi đặt giới hạn, hãy xác định rõ đơn vị:

- Số byte payload nhận từ nguồn.
- Số byte sau giải mã hoặc giải nén.
- Số byte được queue giữ.
- Số byte cấp phát thực tế trong heap/direct memory.
- Hoặc một ước lượng có hệ số overhead đã được đo.

Không trộn các đại lượng này trong cùng một metric.

### 2.2. Queue capacity theo phần tử

Nếu queue có capacity N, số entry đang chờ không vượt quá N. Ví dụ:

    BlockingQueue<Message> queue = new ArrayBlockingQueue<>(500);

Giới hạn này không biết mỗi Message chứa bao nhiêu byte. Nó chỉ giới hạn số object được đưa vào queue.

Queue capacity vẫn quan trọng vì mỗi entry có chi phí riêng: tham chiếu, node, object header, metadata, callback và trạng thái điều phối. Queue linked-list có thể giữ node liên kết riêng cho từng phần tử; queue mảng giữ một mảng tham chiếu theo capacity.

### 2.3. Giới hạn byte

Gọi:

- S_i: kích thước được tính cho phần tử thứ i, tính bằng byte.
- Q: tập phần tử đang nằm trong queue.
- B_Q: tổng byte của các phần tử đang chờ.
- B_max: ngân sách byte tối đa dành cho queue.

Tổng byte trong queue:

\[
B_Q = \sum_{i \in Q} S_i
\]

Điều kiện nhận thêm phần tử có kích thước S:

\[
S \le S_{\text{item,max}}
\]

và:

\[
B_Q + S \le B_{\max}
\]

Phép cộng trong code nên được viết theo dạng S <= Bmax - BQ sau khi xác thực các giá trị không âm, để tránh overflow khi cộng hai số nguyên lớn.

Giới hạn tổng byte và giới hạn từng phần tử giải quyết hai rủi ro khác nhau. Một phần tử phải hợp lệ trước khi được xét đưa vào queue; sau đó queue mới kiểm tra còn đủ ngân sách tổng hay không.

## 3. Chọn giới hạn phù hợp với memory budget

### 3.1. Bắt đầu từ ngân sách của tiến trình

Không dành toàn bộ heap cho queue. Ứng dụng còn cần bộ nhớ cho:

- Object đang được xử lý.
- Thread và task context.
- Cache, session và connection pool.
- Buffer producer/consumer.
- Buffer tạm khi decode, encode, nén hoặc giải nén.
- Các queue khác và framework.
- GC headroom và biến động tải.

Nếu heap tối đa của tiến trình là 2 GiB, không có nghĩa queue có thể dùng hết 2 GiB. Hãy xác định ngân sách riêng cho queue sau khi trừ phần cần thiết cho các thành phần khác và phần dự phòng.

Với direct/native buffer, cần tính cả memory limit của container. Heap có thể còn dư nhưng RSS vẫn vượt giới hạn do direct memory, thread stack, metaspace và native allocation.

### 3.2. Ước lượng payload và overhead

Với payload có kích thước gần cố định:

\[
B_{\text{payload}} \approx N \times S
\]

Trong đó N là số phần tử tối đa và S là kích thước payload tính cho mỗi phần tử.

Tổng memory thực tế có thể được ước lượng:

\[
M_{\text{queue}} \approx
B_{\text{payload}} +
M_{\text{entry}} +
M_{\text{metadata}} +
M_{\text{copies}}
\]

Nếu mỗi phần tử là một object graph, cần dùng heap profiler để đo retained size. Không nên tự giả định rằng object wrapper chỉ tốn vài chục byte rồi bỏ qua mảng byte hoặc các object được tham chiếu.

Ví dụ, queue có thể giữ 200 phần tử, mỗi payload 512 KiB. Payload chiếm khoảng 100 MiB. Nếu quá trình nhận và decode giữ thêm một bản sao cho mỗi phần tử, bộ nhớ dữ liệu có thể gần 200 MiB trước khi tính overhead.

### 3.3. Đặt giới hạn theo byte và theo số phần tử

Một cấu hình minh họa:

| Giới hạn | Giá trị ví dụ | Mục đích |
|---|---:|---|
| Số phần tử tối đa | 400 | Giới hạn số entry và tác vụ chờ |
| Kích thước mỗi phần tử | 2 MiB | Ngăn payload đơn lẻ quá lớn |
| Tổng payload byte | 128 MiB | Giới hạn dữ liệu được giữ |
| Payload lớn nhất được giải nén | 8 MiB | Bảo vệ khỏi dữ liệu nén phình lớn |

Các con số trên chỉ minh họa cách kết hợp. Cấu hình thực tế phải dựa trên memory budget, phân phối payload, throughput, thời gian xử lý và SLO.

### 3.4. Ràng buộc giữa các giới hạn

Nếu maxItemBytes lớn hơn maxQueueBytes, một phần tử hợp lệ theo giới hạn riêng vẫn không thể được đưa vào queue khi queue rỗng. Điều này có thể là chủ ý, nhưng thường là cấu hình khó hiểu.

Một cấu hình dễ vận hành thường thỏa:

\[
0 < S_{\text{item,max}} \le B_{\max}
\]

Nếu hệ thống có nhiều loại payload, có thể chia queue theo lớp kích thước hoặc nghiệp vụ để một payload lớn không chiếm hết ngân sách dành cho message nhỏ.

## 4. Chọn định nghĩa byte nhất quán

### 4.1. Byte payload không phải luôn là byte bộ nhớ

Một byte[] có payload dài 1 MiB chiếm ít nhất 1 MiB vùng dữ liệu, cộng object header và căn chỉnh. Một object message có thể giữ thêm chuỗi, map, metadata, header và các object khác.

Với ByteBuffer hoặc ByteBuf, remaining() có thể nhỏ hơn capacity của vùng nhớ nền. Một slice nhỏ có thể vẫn giữ toàn bộ buffer lớn. Nếu queue chỉ tính số byte remaining() nhưng giữ reference tới vùng nhớ gốc 16 MiB, metric sẽ đánh giá thấp memory được giữ.

Vì vậy cần chọn một trong các chính sách:

- **Payload budget**: giới hạn số byte nghiệp vụ hoặc wire payload; đơn giản, dễ giải thích.
- **Allocated capacity budget**: tính theo capacity của buffer hoặc vùng nhớ đã cấp phát; phù hợp khi muốn bảo vệ bộ nhớ allocator.
- **Estimated retained-size budget**: tính cả object graph và overhead dựa trên số đo; phù hợp với queue chứa object phức tạp.
- **Conservative budget**: dùng kích thước tối đa hoặc hệ số dự phòng để không đánh giá thấp.

Ghi rõ metric đang đo gì trong tên và tài liệu vận hành. queued_payload_bytes và queued_allocated_bytes không nên được dùng thay thế cho nhau.

### 4.2. Dữ liệu nén và dữ liệu sau giải nén

Payload nén 200 KiB có thể giải nén thành 20 MiB. Nếu giới hạn chỉ áp dụng cho byte nhận qua mạng, ứng dụng vẫn có thể bị cạn bộ nhớ khi decode.

Đặt giới hạn riêng cho:

- Byte trên wire.
- Byte sau giải nén hoặc decode.
- Số object hoặc record sinh ra từ một message.
- Thời gian CPU hoặc thời gian xử lý một phần tử nếu cần.

Khi giải nén streaming, theo dõi tổng byte đầu ra tích lũy và dừng ngay khi vượt giới hạn. Không chờ giải nén xong mới kiểm tra.

### 4.3. Nội dung có kích thước chưa biết

Content-Length hoặc kích thước do producer khai báo có thể thiếu, sai hoặc không đáng tin. Với stream không biết trước độ dài, phải đếm byte thực tế trong lúc đọc.

Nếu giới hạn là maxItemBytes, trước khi ghi thêm n byte vào bộ đệm cần kiểm tra:

\[
n \le S_{\text{item,max}} - S_{\text{read}}
\]

Cách kiểm tra này vừa tránh vượt giới hạn vừa tránh overflow. Không đọc toàn bộ stream vào byte[] rồi mới kiểm tra tổng kích thước, vì bộ nhớ đã bị tiêu thụ trước khi giới hạn có tác dụng.

Nếu payload lớn hơn giới hạn phần tử nhưng nghiệp vụ cần xử lý, hãy chia thành chunk có giới hạn hoặc stream trực tiếp sang nơi lưu trữ có giới hạn.

## 5. Kiểm tra kích thước trước khi cấp phát

### 5.1. Xác thực dữ liệu khai báo

Nếu nguồn cung cấp kích thước đáng tin cậy, kiểm tra trước khi cấp phát:

    long declaredBytes = message.contentLength();

    if (declaredBytes < 0 || declaredBytes > MAX_ITEM_BYTES) {
        throw new PayloadTooLargeException();
    }

Không cấp phát mảng hoặc buffer bằng kích thước do client gửi trước khi kiểm tra. Một giá trị cực lớn hoặc âm có thể gây lỗi cấp phát, overflow hoặc tạo áp lực bộ nhớ.

Tuy nhiên, declared length chỉ là thông tin ban đầu. Khi đọc stream, vẫn phải kiểm tra số byte thực tế vì nguồn có thể gửi nhiều hơn hoặc ít hơn giá trị khai báo.

### 5.2. Đếm byte khi đọc stream

Ví dụ đọc stream có giới hạn:

    long total = 0;
    byte[] chunk = new byte[8192];

    for (int n; (n = input.read(chunk)) != -1; ) {
        if (n > MAX_ITEM_BYTES - total) {
            throw new PayloadTooLargeException();
        }

        total += n;
        processChunk(chunk, 0, n);
    }

Ví dụ này xử lý từng chunk và không cần gom toàn bộ payload vào một mảng. processChunk phải tiêu thụ hoặc sao chép dữ liệu trước khi mảng chunk được ghi đè ở lần đọc tiếp theo. Nếu nó giữ lại dữ liệu bất đồng bộ, cần dùng buffer riêng và tính vùng nhớ đó vào budget.

Nếu cần tạo một phần tử hoàn chỉnh để đưa vào queue, hãy dùng bounded builder hoặc lưu tạm vào storage có giới hạn. Kiểm tra trước mỗi lần mở rộng buffer; tránh ByteArrayOutputStream.toByteArray() không cân nhắc vì thao tác đó tạo thêm một bản sao payload.

### 5.3. Chia payload lớn thành chunk

Khi một tài liệu lớn cần được xử lý streaming, thay vì đưa cả tài liệu vào queue:

- Chia dữ liệu thành chunk không vượt maxChunkBytes.
- Mỗi chunk có sequence number hoặc offset để consumer ghép đúng thứ tự nếu cần.
- Giới hạn tổng byte của các chunk đang chờ.
- Giới hạn số chunk đang in-flight.
- Dừng producer khi consumer không theo kịp.
- Giải phóng chunk sau khi consumer hoàn tất.

Chunking không tự động làm giảm tổng memory. Nếu producer tạo tất cả chunk trước rồi enqueue, bộ nhớ vẫn tăng. Cần tạo và chuyển từng chunk theo backpressure.

## 6. Thiết kế byte budget cho nhiều producer

### 6.1. Vì sao phép kiểm tra rồi enqueue dễ bị race?

Một cách làm sai là đọc queuedBytes, kiểm tra còn đủ chỗ rồi mới enqueue:

    if (queuedBytes + itemBytes <= MAX_QUEUE_BYTES) {
        queue.offer(item);
        queuedBytes += itemBytes;
    }

Khi có nhiều producer đồng thời, hai producer có thể cùng đọc một giá trị cũ, cùng thấy còn chỗ và cùng enqueue. Tổng byte sau đó vượt giới hạn.

Ví dụ queue còn 1 MiB trống. Producer A và B mỗi producer có payload 700 KiB. Cả hai cùng kiểm tra trước khi cập nhật, nên đều được chấp nhận và queue vượt ngân sách 400 KiB.

Việc kiểm tra và đặt trước ngân sách phải là một thao tác nguyên tử. Có thể dùng lock, semaphore theo đơn vị byte hoặc một bộ cấp phát budget có đồng bộ.

### 6.2. Byte budget với reservation token

Một thiết kế dễ kiểm soát là yêu cầu producer đặt trước byte trước khi đưa phần tử vào queue. Reservation được trả lại nếu enqueue thất bại và chỉ được giải phóng khi consumer hoàn tất xử lý.

Mô hình:

1. Producer xác thực itemBytes nằm trong giới hạn phần tử.
2. Producer xin reservation từ byte budget.
3. Nếu không đủ byte trong thời hạn cho phép, producer chờ hoặc nhận lỗi overload.
4. Producer enqueue phần tử cùng reservation.
5. Consumer lấy phần tử và xử lý.
6. Consumer đóng reservation trong finally.
7. Nếu enqueue thất bại hoặc bị interrupt, producer đóng reservation.

Giữ reservation tới khi xử lý xong làm budget giới hạn cả phần tử đang chờ lẫn phần tử đã dequeue nhưng vẫn đang được consumer giữ. Đây là cách bảo vệ tổng dữ liệu outstanding của pipeline. Nó chặt hơn giới hạn riêng queue và giúp tránh việc queue trông rỗng trong khi consumer giữ quá nhiều payload.

### 6.3. Ví dụ ByteBudget có timeout

Các import cần có trong ví dụ:

    import java.util.concurrent.TimeoutException;
    import java.util.concurrent.ArrayBlockingQueue;
    import java.util.concurrent.BlockingQueue;
    import java.util.concurrent.TimeUnit;
    import java.util.concurrent.atomic.AtomicBoolean;
    import java.util.concurrent.locks.Condition;
    import java.util.concurrent.locks.ReentrantLock;

Đoạn code sau minh họa một byte budget đồng bộ. Nó dùng long để tính byte và trả về một lease có thể đóng đúng một lần. Phần tử rỗng được chấp nhận; queue capacity theo số phần tử vẫn giới hạn overhead của chúng.

    final class ByteBudget {
        private final long capacityBytes;
        private long usedBytes;

        private final ReentrantLock lock = new ReentrantLock();
        private final Condition spaceAvailable = lock.newCondition();

        ByteBudget(long capacityBytes) {
            if (capacityBytes <= 0) {
                throw new IllegalArgumentException("capacityBytes");
            }
            this.capacityBytes = capacityBytes;
        }

        Lease reserve(long bytes, long timeoutNanos)
                throws InterruptedException, TimeoutException {

            if (bytes < 0 || bytes > capacityBytes) {
                throw new IllegalArgumentException("invalid reservation");
            }

            if (bytes == 0) {
                return new Lease(this, 0);
            }

            long remaining = timeoutNanos;
            lock.lockInterruptibly();
            try {
                while (capacityBytes - usedBytes < bytes) {
                    if (remaining <= 0) {
                        throw new TimeoutException("byte budget exhausted");
                    }
                    remaining = spaceAvailable.awaitNanos(remaining);
                }

                usedBytes += bytes;
                return new Lease(this, bytes);
            } finally {
                lock.unlock();
            }
        }

        private void release(long bytes) {
            lock.lock();
            try {
                if (bytes > usedBytes) {
                    throw new IllegalStateException("budget underflow");
                }
                usedBytes -= bytes;
                spaceAvailable.signalAll();
            } finally {
                lock.unlock();
            }
        }

        long usedBytes() {
            lock.lock();
            try {
                return usedBytes;
            } finally {
                lock.unlock();
            }
        }

        static final class Lease implements AutoCloseable {
            private final ByteBudget owner;
            private final long bytes;
            private final AtomicBoolean closed = new AtomicBoolean();

            Lease(ByteBudget owner, long bytes) {
                this.owner = owner;
                this.bytes = bytes;
            }

            @Override
            public void close() {
                if (closed.compareAndSet(false, true)) {
                    owner.release(bytes);
                }
            }
        }
    }

Các import cần có trong ví dụ:

capacityBytes - usedBytes được dùng thay cho usedBytes + bytes để tránh overflow trong phép cộng. Lock bảo đảm hai producer không thể cùng đặt trước một phần ngân sách. Lease.close() idempotent nên hai nhánh cleanup vô tình cùng gọi close cũng không trừ budget hai lần.

Đây là implementation minh họa. Trong production cần bổ sung metric cho usedBytes, thời gian chờ, timeout và số reservation; cân nhắc fairness nếu một reservation lớn có thể bị các request nhỏ liên tục vượt qua. Không giữ lock trong lúc đọc mạng, ghi file hoặc xử lý payload.

### 6.4. Enqueue và trả reservation đúng vòng đời

Ví dụ kết hợp queue theo số phần tử và byte budget:

    static final long MAX_ITEM_BYTES = 2L * 1024 * 1024;
    static final int MAX_ITEMS = 400;

    final class PayloadTooLargeException extends RuntimeException {}

    final class PendingMessage {
        final byte[] payload;
        final ByteBudget.Lease lease;

        PendingMessage(byte[] payload, ByteBudget.Lease lease) {
            this.payload = payload;
            this.lease = lease;
        }
    }

    void enqueue(
            byte[] payload,
            BlockingQueue<PendingMessage> queue,
            ByteBudget budget,
            long deadlineNanos)
            throws InterruptedException, TimeoutException {

        long itemBytes = payload.length;

        if (itemBytes > MAX_ITEM_BYTES) {
            throw new PayloadTooLargeException();
        }

        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("request deadline expired");
        }

        ByteBudget.Lease lease =
            budget.reserve(itemBytes, remaining);

        boolean transferred = false;
        try {
            remaining = deadlineNanos - System.nanoTime();

            if (remaining <= 0 ||
                    !queue.offer(
                        new PendingMessage(payload, lease),
                        remaining,
                        TimeUnit.NANOSECONDS)) {
                throw new TimeoutException("queue is full");
            }

            transferred = true;
        } finally {
            if (!transferred) {
                lease.close();
            }
        }
    }

    void consume(PendingMessage item) {
        try {
            process(item.payload);
        } finally {
            item.lease.close();
        }
    }

Queue phải có capacity hữu hạn, ví dụ:

    int MAX_ITEMS = 400;
    BlockingQueue<PendingMessage> queue =
        new ArrayBlockingQueue<>(MAX_ITEMS);

Deadline được tạo một lần ở biên request, ví dụ System.nanoTime() + TimeUnit.SECONDS.toNanos(2), rồi dùng chung cho cả bước xin byte và bước chờ slot để tổng thời gian không vượt quá ngân sách request. Byte budget giới hạn payload outstanding; queue capacity giới hạn số entry.

Ví dụ nhận byte[] đã được tạo sẵn, vì vậy kiểm tra payload.length ở đây bảo vệ queue nhưng không ngăn được allocation xảy ra trước đó. Với dữ liệu đầu vào lớn, phải kiểm tra/đặt trước budget trước khi materialize payload, hoặc đọc streaming theo chunk như phần trước.

Trong production, PendingMessage cần một hợp đồng ownership rõ ràng: sau khi offer thành công, queue/consumer sở hữu lease; nếu enqueue thất bại, producer đóng lease. Nếu queue bị drain khi shutdown mà item không được xử lý, code shutdown phải đóng lease của từng item bị loại bỏ. Ví dụ cleanup các item còn lại sau khi đã dừng producer và điều phối consumer kết thúc:

    void releaseAbandoned(BlockingQueue<PendingMessage> queue) {
        PendingMessage item;
        while ((item = queue.poll()) != null) {
            item.lease.close();
        }
    }

Không chỉ dựa vào consume() vì một item có thể chưa bao giờ tới consumer. Nếu process() chỉ submit một callback rồi trả về, lease phải được chuyển tiếp và đóng khi callback thực sự hoàn tất; không đóng ngay khi hàm consume trả về.

### 6.5. Budget cho queue hay cho toàn pipeline?

Có hai phạm vi khác nhau:

- **Queue-only budget**: reservation được trả ngay khi consumer dequeue. Nó giới hạn byte đang chờ trong queue, nhưng không tính payload consumer đang xử lý.
- **Outstanding pipeline budget**: reservation chỉ được trả khi consumer xử lý xong hoặc hủy. Nó giới hạn queue cộng với dữ liệu in-flight.

Nếu mục tiêu là bảo vệ tổng bộ nhớ, outstanding budget thường an toàn hơn. Nếu cần đo chính xác riêng queue bytes, hãy ghi một metric riêng giảm khi dequeue và giữ một budget khác cho in-flight. Không dùng metric queue-only để kết luận toàn bộ pipeline đã nằm trong memory budget.

## 7. Giới hạn phần tử khi kích thước chưa biết trước

### 7.1. Không tin tuyệt đối vào Content-Length

HTTP request có thể không có Content-Length, dùng chunked transfer hoặc gửi giá trị không phản ánh đúng số byte thực tế. Message từ broker cũng có thể có metadata kích thước không khớp với payload đã decode.

Vì vậy:

- Dùng declared length để từ chối sớm khi nó chắc chắn vượt giới hạn.
- Vẫn đếm byte thực tế trong quá trình đọc.
- Kiểm tra giới hạn trước mỗi lần append/copy.
- Đặt giới hạn riêng cho dữ liệu sau giải nén.
- Hủy hoặc từ chối stream ngay khi vượt ngưỡng.

Không cấp phát một buffer bằng kích thước khai báo chưa được xác thực.

### 7.2. Bộ đếm tích lũy an toàn

Với bộ đếm long totalBytes, kiểm tra phần dữ liệu sắp thêm bằng:

    if (nextChunkBytes > maxItemBytes - totalBytes) {
        throw new PayloadTooLargeException();
    }
    totalBytes += nextChunkBytes;

Điều kiện này giả định totalBytes đã được xác thực không âm và không vượt maxItemBytes. Nó tránh phép cộng có thể overflow. Không ép long sang int trước khi kiểm tra giới hạn của mảng hoặc ByteBuffer.

### 7.3. Chọn cách xử lý payload quá lớn

Khi phần tử vượt giới hạn, hệ thống có thể:

- Trả lỗi payload quá lớn cho caller.
- Từ chối message và đưa vào dead-letter queue nếu broker hỗ trợ.
- Chia payload thành chunk nếu nghiệp vụ cho phép.
- Stream sang file/object storage tạm có quota và thời hạn.
- Chuyển sang một pipeline riêng dành cho payload lớn với concurrency thấp hơn.

Không tự động tăng queue budget để chấp nhận một phần tử bất thường. Điều đó có thể cho phép một client hoặc một message chiếm phần lớn bộ nhớ của tiến trình.

## 8. Backpressure khi byte budget đã đầy

### 8.1. Chọn chính sách rõ ràng

Khi không đủ byte để nhận thêm phần tử, producer cần một hành vi xác định:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Block có timeout | Chờ budget được trả lại | Producer có thể chờ an toàn |
| Reject | Trả lỗi overload | Caller có thể retry hoặc xử lý lỗi |
| Drop | Bỏ phần tử mới hoặc cũ theo quy tắc | Dữ liệu có thể mất, như telemetry sampling |
| Pause/resume | Tạm dừng nguồn phát message | Broker hoặc nguồn hỗ trợ điều khiển |
| Spill | Ghi sang storage có quota | Cần giữ dữ liệu lâu hơn khả năng RAM |
| Shed load | Giảm nhận tải hoặc giảm mức xử lý | Cần bảo vệ hệ thống khi quá tải |

Chính sách phải theo semantics của dữ liệu. Không drop lệnh nghiệp vụ cần đảm bảo xử lý một lần hoặc ít nhất một lần nếu không có cơ chế khôi phục. Không block event loop hoặc thread đang giữ lock mà consumer cần.

### 8.2. Timeout chờ budget

Không nên để producer chờ byte budget vô thời hạn. Timeout cần nằm trong deadline tổng của request hoặc message. Khi hết thời gian:

- Trả lỗi overload hoặc timeout có thể quan sát được.
- Trả lại mọi reservation đã lấy.
- Không giữ payload lớn trong bộ nhớ chờ retry.
- Ghi nhận số lần budget timeout và thời gian chờ.
- Dùng retry có backoff và giới hạn số lần, nếu nghiệp vụ cho phép.

Nếu retry ngay lập tức trên cùng một queue đang đầy, hệ thống có thể tạo thêm tải đúng lúc đang quá tải.

### 8.3. High watermark và low watermark

Có thể dùng hai ngưỡng để điều khiển producer:

- Khi usedBytes vượt high watermark, tạm dừng hoặc giảm tốc producer.
- Khi usedBytes xuống dưới low watermark, cho producer tiếp tục.

Ví dụ high watermark 80% và low watermark 55% tạo khoảng trễ để tránh bật/tắt liên tục. Đây chỉ là giá trị minh họa. Ngưỡng cần tính từ tốc độ tăng byte, thời gian producer phản ứng và dung lượng còn lại trước khi chạm hard limit.

Nếu producer mất 2 giây để dừng và backlog tăng 12 MiB/giây, cần ít nhất 24 MiB headroom trong thời gian phản ứng, chưa tính biến động và buffer đang được tạo.

### 8.4. Truyền backpressure về đúng nguồn

Nếu queue đầy nhưng producer vẫn đọc nhanh dữ liệu từ socket, broker hoặc file, dữ liệu có thể chỉ chuyển sang một buffer khác ở tầng trước. Điều này không giải quyết áp lực bộ nhớ.

Hãy xác định nguồn thực sự có thể được điều tiết:

- Broker: giới hạn prefetch, pause partition hoặc giảm số message chưa acknowledge.
- HTTP: dừng đọc request body, áp dụng giới hạn concurrent upload hoặc trả lỗi sớm.
- File: giảm tốc độ đọc hoặc tạm dừng.
- Reactive stream: chỉ request thêm phần tử khi downstream có demand.
- Thiết bị không thể pause: dùng sampling, drop hoặc storage ngoài tiến trình có quota.

Theo dõi toàn bộ các queue và buffer giữa nguồn và consumer, không chỉ queue cuối.

## 9. Tính dung lượng từ tải và memory budget

### 9.1. Tính tổng byte từ concurrency

Giả sử tối đa có N phần tử đang chờ, kích thước trung bình S và giới hạn mỗi phần tử Smax. Ước lượng payload theo kích thước trung bình:

\[
B_{\text{avg}} \approx N \times S
\]

Giới hạn payload xấu nhất nếu mọi phần tử đều ở kích thước tối đa:

\[
B_{\text{worst}} = N \times S_{\text{max}}
\]

Không dùng trung bình để bảo đảm giới hạn cứng. Nếu queue có 300 phần tử và mỗi phần tử được phép tới 1 MiB, worst case là 300 MiB payload. Nếu memory budget chỉ 100 MiB, cần giảm N hoặc Smax, hoặc dùng byte budget để admission theo kích thước thực tế.

### 9.2. Ví dụ chọn giới hạn

Một dịch vụ có memory budget 160 MiB cho dữ liệu outstanding của một pipeline. Phần còn lại của tiến trình đã dành cho heap object, buffer xử lý và overhead. Thử nghiệm cho thấy payload thông thường khoảng 128 KiB, nhưng có thể tới 1 MiB.

Một cấu hình minh họa:

- maxItemBytes: 1 MiB.
- maxOutstandingBytes: 96 MiB.
- maxQueueItems: 400.
- maxInFlightItems: được giới hạn riêng theo số consumer.
- Phần 64 MiB còn lại dành cho buffer ngoài pipeline và headroom.

Nếu 400 phần tử đều 1 MiB, byte budget sẽ chỉ cho phép tối đa 96 MiB outstanding; các phần tử còn lại phải chờ hoặc bị từ chối. Queue count limit 400 vẫn có ích để giới hạn số entry và metadata.

### 9.3. Tính số phần tử có thể nhận

Với payload cùng kích thước S và byte budget B:

\[
N_{\text{byte}} = \left\lfloor \frac{B}{S} \right\rfloor
\]

Số phần tử được nhận đồng thời bị giới hạn bởi:

\[
N_{\text{allowed}} =
\min(N_{\text{queue}}, N_{\text{byte}})
\]

Với payload biến động, không có một N cố định phản ánh đúng bộ nhớ. Mỗi lần enqueue cần xin reservation theo số byte của chính phần tử đó.

### 9.4. Tính cả in-flight và bản sao

Nếu queue giữ 60 MiB payload, consumer đang xử lý 20 MiB và producer đang tạo thêm 10 MiB, pipeline đã giữ khoảng 90 MiB payload trước overhead. Nếu decode tạo một bản sao, mức giữ có thể cao hơn nữa.

Một memory budget thực tế nên tính:

\[
M_{\text{pipeline}} =
M_{\text{queued}} +
M_{\text{in-flight}} +
M_{\text{producer}} +
M_{\text{copies}} +
M_{\text{metadata}}
\]

Đây là lý do outstanding budget thường được giữ tới khi consumer hoàn tất. Chỉ giải phóng reservation tại thời điểm dequeue sẽ khiến metric queue giảm dù bộ nhớ vẫn nằm trong tay consumer.

## 10. Nhiều queue, tenant và giới hạn toàn cục

### 10.1. Giới hạn từng queue chưa bảo vệ tổng tiến trình

Một ứng dụng có nhiều queue. Nếu mỗi queue được phép giữ 128 MiB và có 10 queue, tổng ngân sách lý thuyết là 1,28 GiB. Mỗi queue riêng lẻ có vẻ an toàn nhưng tổng cộng có thể vượt heap.

Cần có:

- Budget riêng cho từng queue để cô lập workload.
- Global budget cho toàn bộ pipeline hoặc tiến trình.
- Giới hạn concurrency và số phần tử theo từng tenant hoặc loại công việc.
- Quy tắc ưu tiên để queue quan trọng không bị queue nền chiếm hết ngân sách.

Khi một phần tử cần nhiều budget cùng lúc, thứ tự lấy reservation phải thống nhất để tránh deadlock. Nếu lấy global budget rồi local budget, mọi producer phải theo thứ tự đó và phải rollback reservation đầu tiên khi lấy reservation thứ hai thất bại.

### 10.2. Chống một tenant chiếm toàn bộ byte budget

Một tenant có thể gửi nhiều payload hợp lệ nhưng lớn, khiến tenant khác không còn chỗ. Có thể đặt quota:

- Byte outstanding tối đa mỗi tenant.
- Số phần tử tối đa mỗi tenant.
- Tốc độ nhận tối đa mỗi tenant.
- Trọng số hoặc mức ưu tiên khi cấp budget.
- Giới hạn payload riêng theo loại endpoint.

Không chỉ dựa trên một global byte budget nếu nhiều khách hàng hoặc workload cần được cô lập.

### 10.3. Reservation nhiều cấp

Khi dùng cả global và per-queue budget, một trình tự có thể là:

1. Kiểm tra max item.
2. Xin reservation per-tenant.
3. Xin reservation per-queue.
4. Xin reservation global.
5. Nếu bất kỳ bước nào thất bại, đóng các reservation đã lấy theo thứ tự ngược.
6. Enqueue.
7. Consumer đóng toàn bộ reservation sau khi xử lý xong.

Trong hệ thống phức tạp, một bộ quản lý budget tập trung có thể giúp tránh lặp logic và sai thứ tự. Đảm bảo các thao tác acquire có timeout và không giữ lock của một budget trong lúc chờ budget khác.

## 11. Đo lường và cảnh báo

### 11.1. Metric cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| queue_items | Số phần tử hiện đang chờ |
| queue_capacity_items | Giới hạn số phần tử |
| queue_payload_bytes | Tổng byte payload hiện đang chờ |
| queue_allocated_bytes | Ước lượng byte bộ nhớ được giữ bởi phần tử trong queue |
| outstanding_bytes | Byte đã được nhận và chưa hoàn tất xử lý |
| in_flight_bytes | Byte đã dequeue nhưng consumer còn giữ |
| max_item_bytes_seen | Kích thước phần tử lớn nhất quan sát được |
| oversized_rejected_total | Số phần tử bị từ chối vì vượt max item |
| byte_budget_wait_seconds | Thời gian producer chờ byte budget |
| byte_budget_timeout_total | Số lần hết thời gian chờ budget |
| queue_rejected_total | Số lần queue từ chối do đầy hoặc quá hạn |
| oldest_item_age_seconds | Tuổi của phần tử cũ nhất đang chờ |
| producer_blocked_seconds | Thời gian producer bị backpressure |
| budget_used_ratio | Tỷ lệ byte budget đang sử dụng |

Không tạo metric label có request ID, tenant ID không giới hạn hoặc payload value vì cardinality có thể tăng rất lớn. Dùng label có tập giá trị giới hạn và log correlation riêng khi cần điều tra một request.

### 11.2. Cảnh báo theo xu hướng

Cảnh báo khi:

- Byte budget thường xuyên vượt high watermark.
- outstanding_bytes không giảm sau khi producer dừng.
- Queue age tăng dù queue item count chưa cao.
- Số payload bị từ chối tăng đột ngột.
- Producer chờ budget lâu hơn SLO.
- In-flight bytes tăng trong khi throughput consumer giảm.
- Một tenant chiếm tỷ lệ lớn ngân sách toàn cục.

Queue có thể chưa đầy theo số phần tử nhưng đã gần hết byte budget. Ngược lại, queue có thể gần đầy về số entry dù payload nhỏ và byte usage thấp. Theo dõi cả hai chiều.

### 11.3. Đối chiếu heap và container

So sánh queue byte metrics với heap used, direct memory và RSS. Nếu queue payload bytes ổn định nhưng heap tăng, có thể có object overhead, bản sao hoặc dữ liệu được giữ ở nơi khác. Nếu direct memory tăng, kiểm tra buffer pool và ownership. Nếu RSS tăng mà heap/direct metrics không giải thích được, mở rộng điều tra native memory và thread stack.

Metric queue là một phần của bằng chứng, không phải phép đo đầy đủ bộ nhớ tiến trình.

## 12. Kiểm thử giới hạn và race condition

### 12.1. Kiểm tra ranh giới kích thước

Cần kiểm tra các trường hợp:

- Phần tử đúng bằng maxItemBytes.
- Phần tử nhỏ hơn giới hạn một byte.
- Phần tử lớn hơn giới hạn một byte.
- Kích thước âm hoặc không hợp lệ từ metadata.
- Payload có khai báo length nhỏ hơn kích thước thực.
- Payload nén nhỏ nhưng sau giải nén vượt giới hạn.
- Tổng byte vừa đúng budget.
- Tổng byte vượt budget một byte.

Các phép thử ranh giới giúp phát hiện lỗi > so với >=, sai đơn vị KiB/MiB và lỗi làm tròn.

### 12.2. Kiểm tra nhiều producer đồng thời

Cho nhiều producer enqueue payload có kích thước khác nhau cùng lúc. Sau mỗi lần admission, xác nhận invariant:

\[
0 \le B_{\text{used}} \le B_{\max}
\]

Đồng thời xác nhận số queue item không vượt capacity và không có reservation bị mất khi producer timeout hoặc interrupt.

### 12.3. Kiểm tra cleanup

Tạo các tình huống:

- Byte budget đã được reserve nhưng queue offer timeout.
- Producer bị interrupt trong lúc chờ budget.
- Consumer ném exception khi xử lý.
- Consumer bị hủy sau khi dequeue.
- Queue shutdown khi còn phần tử chưa xử lý.
- Executor từ chối task.
- Retry hoặc redelivery tạo phần tử mới.
- Hai nhánh cleanup cùng cố đóng một lease.

Sau mỗi tình huống, xác nhận usedBytes trở về mức dự kiến và không âm. Lease idempotent giúp tránh double release, nhưng không thay thế việc xác định rõ owner.

### 12.4. Kiểm tra tải kéo dài

Chạy tải ổn định, burst, consumer chậm và downstream outage. Theo dõi:

- Peak byte usage.
- Queue depth và oldest item age.
- Số lần producer block/reject.
- Heap/direct memory/RSS.
- Thời gian drain sau burst.
- Reservation còn lại sau khi pipeline dừng.

Sau khi tải kết thúc, outstanding budget phải trở về mức nền. Nếu metric không giảm, kiểm tra task chưa kết thúc, item bị bỏ khỏi queue mà không đóng lease hoặc consumer giữ buffer quá lâu.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ giới hạn số phần tử | Payload lớn làm queue vượt memory budget | Thêm max item và byte budget |
| Chỉ giới hạn max item | Nhiều payload hợp lệ cộng dồn quá lớn | Thêm tổng byte limit |
| Chỉ giới hạn tổng byte | Quá nhiều phần tử nhỏ tạo overhead lớn | Giữ queue capacity theo item count |
| Kiểm tra byte rồi mới cập nhật bằng biến thường | Producer đồng thời vượt budget | Dùng reservation nguyên tử |
| Kiểm tra sau khi đã đọc toàn bộ payload | Bộ nhớ đã bị tiêu thụ trước khi từ chối | Đếm và kiểm tra trong lúc đọc |
| Tin tuyệt đối vào Content-Length | Nguồn gửi nhiều byte hơn khai báo | Kiểm tra byte thực tế |
| Dùng payload size thay allocated size mà không ghi rõ | Metric thấp hơn bộ nhớ thật | Định nghĩa byte semantics và đo overhead |
| Trả budget ngay khi dequeue nhưng consumer còn giữ payload | In-flight memory không được tính | Giữ outstanding lease tới khi xử lý xong |
| Quên trả reservation khi enqueue thất bại | Budget bị kẹt, producer khác không có chỗ | Dùng try/finally và lease |
| Không cleanup item khi shutdown | Reservation và buffer bị giữ | Drain queue và đóng lease |
| Dùng int cho tổng byte lớn | Overflow làm kiểm tra sai | Dùng long và kiểm tra trước phép cộng |
| Tăng budget để tránh reject | Tích lũy backlog và tăng latency | Điều chỉnh throughput/backpressure |
| Dùng một budget cho mọi tenant | Một workload chiếm hết chỗ | Thêm quota và fairness |

## 14. Tình huống minh họa

Một dịch vụ nhận message từ broker và đưa vào queue để xử lý. Queue được cấu hình tối đa 1.000 message. Phần lớn message chỉ khoảng 16 KiB, nhưng một số message có thể tới 3 MiB. Trong một đợt burst, nhiều message lớn đến liên tiếp và heap tăng nhanh dù queue chưa đạt 1.000 phần tử.

Nhóm phát triển kiểm tra và thấy queue chỉ giới hạn số message. Họ bổ sung ba giới hạn:

- Mỗi message không vượt 2 MiB.
- Tổng payload outstanding không vượt 96 MiB.
- Queue không vượt 600 entry.

Message lớn hơn 2 MiB được từ chối theo chính sách broker/dead-letter. Producer đặt trước byte budget trước khi materialize payload nếu có length đáng tin; với stream không biết trước kích thước, nó đếm byte thực tế và dừng khi vượt giới hạn. Sau khi enqueue, reservation đi cùng message. Consumer đóng reservation trong finally sau khi xử lý xong.

Trong thử nghiệm, consumer bị làm chậm để tạo backlog. Khi outstanding bytes chạm high watermark, consumer tiếp tục xử lý và producer bị pause hoặc chờ budget. Queue không vượt 96 MiB payload outstanding và số entry vẫn dưới 600. Khi consumer phục hồi, budget được trả dần và producer tiếp tục nhận message.

Nhóm cũng kiểm thử executor rejection và shutdown khi queue còn phần tử. Các item bị loại bỏ được cleanup, nên budget trở về 0 sau khi pipeline dừng. Nhờ vậy, giới hạn không chỉ đúng trong đường xử lý thành công mà còn đúng khi timeout, cancellation và lỗi xảy ra.

Các con số trong ví dụ chỉ minh họa. Giá trị production phải dựa trên payload distribution, memory limit, throughput consumer, thời gian chờ cho phép và yêu cầu không mất dữ liệu.

## 15. Checklist trước khi triển khai

- [ ] Xác định chính xác byte đang giới hạn: payload, allocated capacity hay estimated retained size.
- [ ] Đặt maxItemBytes lớn hơn 0 và không vượt maxQueueBytes.
- [ ] Giới hạn số phần tử queue độc lập với byte budget.
- [ ] Tính cả buffer producer, consumer, in-flight, bản sao và metadata.
- [ ] Kiểm tra kích thước trước khi cấp phát hoặc materialize payload.
- [ ] Đếm byte thực tế khi đọc stream, không tin tuyệt đối vào Content-Length.
- [ ] Giới hạn riêng dữ liệu sau giải nén hoặc decode.
- [ ] Dùng long và tránh overflow khi tính tổng byte.
- [ ] Dùng reservation nguyên tử cho nhiều producer.
- [ ] Trả reservation nếu enqueue thất bại, bị interrupt hoặc timeout.
- [ ] Giữ reservation tới khi consumer hoàn tất nếu mục tiêu là giới hạn toàn pipeline.
- [ ] Cleanup item bị bỏ lại khi queue shutdown.
- [ ] Chọn chính sách block, reject, drop, pause hoặc spill khi budget đầy.
- [ ] Truyền backpressure tới nguồn thực sự tạo dữ liệu.
- [ ] Cân nhắc global budget và quota theo tenant nếu có nhiều queue.
- [ ] Theo dõi queue item count, queued bytes, outstanding bytes và oldest item age.
- [ ] Kiểm thử nhiều producer, payload ở ranh giới, cancellation và shutdown.
- [ ] Xác nhận budget trở về mức nền sau khi workload kết thúc.

## 16. Kết luận

Giới hạn số phần tử không bảo đảm giới hạn bộ nhớ khi payload có kích thước biến động. Một queue cần giới hạn kích thước từng phần tử, tổng byte và số entry. Byte budget phải được đặt trước một cách nguyên tử khi có nhiều producer, và reservation phải được trả lại đúng vòng đời khi enqueue thất bại hoặc consumer hoàn tất.

Khi thiết kế:

1. Xác định rõ byte đang đo và giới hạn payload trước khi cấp phát.
2. Dùng max item size để ngăn một phần tử chiếm quá nhiều bộ nhớ.
3. Dùng tổng byte budget để ngăn nhiều phần tử cộng dồn vượt ngân sách.
4. Giữ queue capacity theo số phần tử để kiểm soát overhead entry.
5. Đếm byte thực tế khi đọc stream và kiểm soát cả dữ liệu sau giải nén.
6. Giữ reservation tới khi dữ liệu không còn được pipeline giữ nếu mục tiêu là giới hạn tổng bộ nhớ outstanding.
7. Trả reservation trong mọi nhánh lỗi, timeout, cancellation và shutdown.
8. Đo cả queued bytes, in-flight bytes, heap/direct memory và RSS dưới tải thực tế.

Hai giới hạn theo phần tử và theo tổng byte giúp hàng đợi có ngân sách bộ nhớ dự đoán được. Kết hợp với backpressure và cleanup đúng vòng đời, hệ thống có thể hấp thụ tải biến động mà không tích lũy dữ liệu vô hạn trong bộ nhớ.
