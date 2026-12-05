# Token bucket và kiểm soát tải đột biến

## 1. Vì sao cần kiểm soát tải đột biến?

Một dịch vụ có thể xử lý ổn định 800 request mỗi giây trong thời gian dài nhưng vẫn bị quá tải khi nhận 3.000 request trong một khoảng rất ngắn. CPU, thread, connection pool, queue, buffer và bộ nhớ đều cần thời gian để phục vụ từng request. Khi nhiều request đến cùng lúc, lượng công việc chờ có thể tăng nhanh hơn khả năng xử lý.

Nếu không giới hạn tải đầu vào, hệ thống thường phản ứng theo cách bị động: queue dài ra, request giữ object và buffer lâu hơn, connection pool cạn, latency tăng, timeout xuất hiện rồi client retry. Retry có thể làm số request tăng thêm đúng lúc dịch vụ đang quá tải. Một đợt burst ngắn có thể biến thành tình trạng suy giảm kéo dài.

Token bucket là một thuật toán admission control phổ biến để giới hạn tốc độ trung bình nhưng vẫn cho phép burst có kiểm soát. Nó mô hình hóa một bucket chứa token:

- Mỗi request cần tiêu thụ một hoặc nhiều token trước khi được nhận.
- Token được bổ sung theo tốc độ cấu hình.
- Bucket có sức chứa hữu hạn nên lượng burst tức thời bị giới hạn.
- Khi không đủ token, hệ thống từ chối, trì hoãn hoặc áp dụng chính sách overload.

Token bucket giúp kiểm soát lượng công việc được đưa vào hệ thống. Nó không tự làm tăng throughput của consumer, không thay thế giới hạn concurrency và cũng không làm cho queue vô hạn trở nên an toàn. Cần kết hợp nó với capacity planning, bounded queue, timeout, backpressure và quan sát runtime.

## 2. Token bucket hoạt động như thế nào?

### 2.1. Hai tham số cốt lõi

Một token bucket có hai tham số:

| Tham số | Ký hiệu | Ý nghĩa |
|---|---|---|
| Tốc độ nạp token | r | Số token được bổ sung mỗi giây |
| Dung lượng bucket | B | Số token tối đa có thể tích lũy |

Ví dụ, một API được cấu hình nạp 100 token/giây và bucket chứa tối đa 250 token. Nếu bucket đang đầy, dịch vụ có thể nhận một burst tối đa 250 request đơn vị token ngay lập tức. Sau khi tiêu thụ hết, token quay lại với tốc độ 100 token/giây.

Nếu request cần một token, giới hạn này có thể được hiểu là 100 request/giây trong dài hạn, đồng thời cho phép tối đa 250 request được tích lũy thành burst khi trước đó có thời gian nhàn rỗi.

### 2.2. Nạp token theo thời gian

Nếu bucket đang có T token và thời gian trôi qua là Δt giây, số token mới được bổ sung là:

\[
T_{\text{new}} = \min(B,\ T + r \times \Delta t)
\]

Bucket không bao giờ vượt quá B. Khi bucket đã đầy, token mới không được tích lũy thêm. Thời gian nhàn rỗi lâu hơn không tạo ra một khoản burst vô hạn.

Khi một request có cost là c, request chỉ được chấp nhận nếu bucket có ít nhất c token:

\[
T \ge c
\]

Sau khi chấp nhận:

\[
T_{\text{after}} = T - c
\]

Nếu không đủ token, request phải chờ hoặc bị từ chối theo chính sách.

### 2.3. Giới hạn lượng request trong một khoảng thời gian

Token bucket tạo ra một giới hạn dạng:

\[
A(t,t+\Delta) \le B + r \times \Delta
\]

Trong đó A là tổng số token cost được chấp nhận trong khoảng thời gian Δ. Công thức thể hiện rằng trong bất kỳ khoảng thời gian nào, hệ thống có thể dùng lượng burst tối đa B cộng với lượng token được nạp thêm trong khoảng đó.

Đây là giới hạn theo token, không nhất thiết là số request. Nếu mỗi request có cost khác nhau, tổng cost mới là đại lượng được giới hạn.

### 2.4. Trạng thái bucket qua thời gian

Có thể hình dung trạng thái bucket như sau:

1. Khi hệ thống nhàn rỗi, token được nạp dần tới B.
2. Một burst đến làm token giảm nhanh.
3. Khi bucket cạn, request mới không thể được nhận ngay.
4. Trong lúc tải giảm, token được nạp lại.
5. Burst tiếp theo chỉ được nhận trong phạm vi số token đã tích lũy.

Token bucket cho phép burst sau thời gian nhàn rỗi mà vẫn giới hạn tốc độ dài hạn.

## 3. Phân biệt rate limit, concurrency limit và queue limit

Ba giới hạn này bảo vệ các phần khác nhau của runtime.

| Cơ chế | Giới hạn điều gì? | Bảo vệ chính |
|---|---|---|
| Rate limit | Số token cost được nhận trong một đơn vị thời gian | Tốc độ công việc mới đi vào |
| Concurrency limit | Số thao tác đang thực thi cùng lúc | CPU, connection, thread và tài nguyên đang được dùng |
| Queue limit | Số phần tử hoặc tổng byte đang chờ | Bộ nhớ và thời gian chờ |

Ví dụ, token bucket cho phép 500 request/giây nhưng mỗi request có thể mất 2 giây. Theo Little's Law, số request đang ở trong hệ thống có thể ở mức xấp xỉ throughput nhân với thời gian xử lý, tức khoảng 1.000 request đồng thời trong điều kiện ổn định. Rate limit không tự giới hạn số request in-flight.

Ngược lại, semaphore chỉ cho phép 100 request chạy cùng lúc nhưng request có thể đến nhanh hơn và tích lũy trong queue trước semaphore. Concurrency limit không tự giới hạn tốc độ nhận hoặc số byte đang chờ.

Một thiết kế bảo vệ runtime thường phối hợp:

- Rate limit để kiểm soát tốc độ nhận.
- Concurrency limit để giới hạn số thao tác đang giữ tài nguyên.
- Queue capacity và byte budget để giới hạn phần công việc đang chờ.
- Deadline để loại bỏ công việc đã hết giá trị.
- Backpressure hoặc rejection để điều tiết nguồn gửi.

Không dùng một cơ chế thay thế toàn bộ các cơ chế còn lại.

## 4. Chọn tốc độ nạp và dung lượng burst

### 4.1. Xác định tốc độ an toàn từ năng lực xử lý

Tốc độ nạp r nên dựa trên throughput mà dịch vụ có thể duy trì trong điều kiện tải đã cam kết, không dựa trên mức throughput cao nhất từng đạt trong một thử nghiệm ngắn.

Khi chọn r, cần xem:

- CPU quota và mức CPU throttling.
- Số worker và thời gian xử lý trung bình/tail.
- Connection pool và năng lực database.
- Throughput của downstream.
- Kích thước payload và chi phí decode.
- GC pressure, direct memory và buffer usage.
- Tải nền của các request khác cùng dùng tài nguyên.

Nếu service có thể xử lý 1.000 request/giây ở mức CPU đã gần 100%, đặt r = 1.000 có thể không còn headroom cho dao động và tác vụ nền. Có thể đặt rate thấp hơn để giữ khoảng dự phòng, sau đó xác minh dưới peak load.

### 4.2. Dung lượng bucket biểu diễn burst được phép

B là số token cost tối đa có thể tiêu thụ tức thời khi bucket đầy. Nếu muốn cho phép burst kéo dài khoảng Tb giây với tốc độ đầu vào cao hơn tốc độ nạp, có thể ước lượng B từ lượng công việc vượt quá tốc độ xử lý trong khoảng đó.

Ví dụ, producer có thể gửi 1.200 request/giây trong burst, còn dịch vụ muốn nhận đều 800 request/giây. Burst kéo dài 0,5 giây tạo ra phần vượt:

\[
B_{\text{needed}} = (1.200 - 800) \times 0,5 = 200
\]

Bucket capacity khoảng 200 token có thể hấp thụ phần vượt này nếu các giả định tốc độ đúng. Cần cộng hoặc trừ headroom theo queue, concurrency và latency cho phép.

### 4.3. Không chọn burst capacity chỉ để tránh mọi lần từ chối

Bucket quá lớn cho phép một đợt burst đưa nhiều công việc vào runtime hơn số worker và queue có thể xử lý. Kết quả có thể là:

- Queue tăng đột ngột.
- Request chờ lâu hơn deadline.
- Buffer và object được giữ lâu hơn.
- Connection pool bị chiếm bởi các request đã được nhận.
- Một phần lớn request cuối cùng timeout dù đã vượt qua rate limiter.

B phải phù hợp với khả năng hấp thụ tức thời của queue và concurrency limit. Nếu không có queue, burst capacity cần tương thích với số thao tác có thể bắt đầu mà không làm cạn tài nguyên. Nếu có queue, tính cả byte budget và thời gian drain.

### 4.4. Ví dụ tính toán

Một service có throughput ổn định đã xác nhận là 600 request/giây. Nhóm muốn cho phép burst thêm tối đa 300 request trong khoảng ngắn, đồng thời giới hạn tốc độ dài hạn ở 600 request/giây.

Cấu hình minh họa:

- Refill rate r = 600 token/giây.
- Bucket capacity B = 300 token.
- Mỗi request thường tiêu thụ 1 token.

Khi bucket đầy, có thể nhận 300 request ngay lập tức. Sau đó, token được nạp lại 600 token mỗi giây. Trong một giây tiếp theo, tổng lượng token cost có thể được chấp nhận tối đa theo envelope là 900 token nếu bucket bắt đầu đầy.

Nếu service không thể xử lý 300 request burst mà không vượt concurrency hoặc queue budget, phải giảm B hoặc điều tiết producer bằng queue/backpressure. Rate 600 không có nghĩa service có thể xử lý mọi burst 900 request trong một giây mà không tăng latency.

## 5. Chọn đơn vị token và cost của request

### 5.1. Một request một token

Cách đơn giản nhất là mỗi request tiêu thụ một token. Phù hợp khi request có chi phí tương đối đồng đều, chẳng hạn endpoint chỉ thực hiện một thao tác nhẹ.

Tuy nhiên, hai request có thể có chi phí rất khác nhau. Một request đọc một bản ghi và một request xuất báo cáo lớn không nên nhất thiết tiêu thụ cùng một lượng token.

### 5.2. Weighted token theo chi phí

Có thể gán cost dựa trên kích thước payload, loại endpoint hoặc công việc dự kiến:

| Loại thao tác | Cost minh họa |
|---|---:|
| Đọc metadata nhỏ | 1 token |
| Đọc danh sách 100 mục | 3 token |
| Upload payload 1 MiB | 8 token |
| Tạo báo cáo lớn | 20 token |

Cost cần được hiệu chỉnh bằng đo lường CPU, I/O, memory hoặc thời gian xử lý. Không nên dùng một công thức tùy ý nếu nó không phản ánh mức tiêu thụ tài nguyên.

Nếu cost của request lớn hơn B, request đó không bao giờ được nhận. Cần xử lý rõ: từ chối, chia nhỏ thành nhiều phần có thể kiểm soát, hoặc dùng một limiter/pool riêng cho workload lớn. Không tự động tăng B khi gặp một request bất thường.

### 5.3. Giới hạn đồng thời nhiều chiều

Một request có thể tiêu thụ nhiều loại tài nguyên. Ví dụ upload vừa dùng network bandwidth, vừa dùng direct memory và disk I/O. Có thể dùng nhiều budget độc lập:

- Request tokens/giây.
- Byte tokens/giây.
- CPU work units/giây.
- Query cost/giây.
- Per-tenant quota.

Một request chỉ được nhận khi thỏa tất cả budget bắt buộc. Việc lấy nhiều budget cần có quy tắc thống nhất và timeout để tránh giữ một loại token trong lúc chờ loại khác quá lâu. Nếu bước thứ hai thất bại, phải hoàn lại reservation của bước đầu theo đúng semantics.

Với nhiều loại cost, có thể thiết kế một admission controller trung tâm để đánh giá toàn bộ yêu cầu thay vì để từng component tự tiêu thụ token rời rạc.

## 6. Cài đặt token bucket an toàn trong Java

### 6.1. Dùng đồng hồ monotonic

Refill token dựa trên thời gian trôi qua. Dùng System.nanoTime() để đo elapsed time trong cùng JVM, không dùng System.currentTimeMillis() vì wall clock có thể bị điều chỉnh.

nanoTime() không phải timestamp lịch và không có ý nghĩa khi gửi sang process khác. Nó chỉ dùng để tính hiệu giữa hai lần đọc trong cùng tiến trình.

### 6.2. Implementation đồng bộ đơn giản

Ví dụ sau sử dụng synchronized để bảo vệ số token và thời điểm refill. Mỗi request gọi tryAcquire(cost) trước khi bắt đầu công việc tốn tài nguyên.

    final class TokenBucket {
        private final double capacity;
        private final double tokensPerNano;

        private double tokens;
        private long lastRefillNanos;

        TokenBucket(long capacity, double refillTokensPerSecond) {
            if (capacity <= 0 ||
                    capacity > (1L << 53) ||
                    !Double.isFinite(refillTokensPerSecond) ||
                    refillTokensPerSecond <= 0) {
                throw new IllegalArgumentException("invalid bucket config");
            }

            double ratePerNano =
                refillTokensPerSecond / 1_000_000_000.0;
            if (ratePerNano == 0.0) {
                throw new IllegalArgumentException("refill rate is too small");
            }

            this.capacity = capacity;
            this.tokens = capacity;
            this.tokensPerNano = ratePerNano;
            this.lastRefillNanos = System.nanoTime();
        }

        synchronized boolean tryAcquire(long cost) {
            if (cost <= 0) {
                throw new IllegalArgumentException("cost");
            }
            if (cost > capacity) {
                return false;
            }

            refill(System.nanoTime());

            if (tokens < cost) {
                return false;
            }

            tokens -= cost;
            return true;
        }

        private void refill(long nowNanos) {
            long elapsed = nowNanos - lastRefillNanos;
            if (elapsed <= 0) {
                return;
            }

            tokens = Math.min(
                capacity,
                tokens + elapsed * tokensPerNano
            );
            lastRefillNanos = nowNanos;
        }
    }

Đây là implementation minh họa cho một limiter trong một JVM. synchronized bảo đảm việc refill và trừ token là nguyên tử giữa các thread. Nếu throughput rất cao, cần đo contention trên monitor trước khi thay bằng cấu trúc phức tạp hơn.

Số token được lưu bằng double để biểu diễn refill phân số giữa các lần request. Capacity bị giới hạn ở 2^53 để mọi số nguyên token có thể biểu diễn chính xác trong double. Nếu yêu cầu accounting khác hoặc cần scale lớn hơn, dùng fixed-point integer với đơn vị nhỏ hơn hoặc thư viện limiter đã được kiểm chứng.

### 6.3. Chọn trạng thái ban đầu

Ví dụ khởi tạo bucket đầy, cho phép burst ngay khi process bắt đầu. Một số hệ thống muốn khởi động với bucket rỗng để tránh tất cả instance mới cùng nhận burst lớn sau deploy.

Hai chính sách có tác động khác nhau:

- **Start full**: phục vụ ngay nhưng rollout nhiều replica có thể tạo burst tổng lớn.
- **Start empty**: khởi động thận trọng hơn, nhưng request đầu tiên có thể bị từ chối hoặc phải chờ token.

Chọn theo yêu cầu availability và cách rollout. Nếu cần warm-up, có thể bắt đầu với capacity hoặc refill rate thấp rồi tăng dần theo lịch, nhưng phải giới hạn rõ thời gian và giá trị tối đa.

### 6.4. Tính thời gian chờ tới token tiếp theo

Nếu bucket không đủ token, có thể ước lượng thời gian tới khi đủ cost:

\[
T_{\text{wait}} =
\frac{c - T_{\text{current}}}{r}
\]

Công thức chỉ có ý nghĩa khi cost không vượt capacity và không có request khác tiêu thụ token trước đó. Giá trị trả về là gợi ý, không phải reservation. Khi hết thời gian chờ, caller phải gọi lại tryAcquire() vì thread khác có thể đã tiêu thụ token.

Trong HTTP API, thường nên trả lỗi overload có Retry-After phù hợp thay vì block thread request. Với pipeline nội bộ, có thể schedule retry sau thời gian ước lượng nhưng phải giữ queue bounded và deadline.

### 6.5. Không giữ lock trong khi thực hiện công việc

Token chỉ được tiêu thụ trong critical section ngắn. Sau khi limiter chấp nhận request, thực thi công việc bên ngoài synchronized block. Không gọi database, network, callback hoặc xử lý payload trong lúc giữ lock của bucket.

Nếu giữ lock trong suốt thời gian request, mọi producer sẽ bị tuần tự hóa và limiter trở thành điểm nghẽn.

## 7. Rate limit và backpressure khi bucket cạn

### 7.1. Các chính sách khi không đủ token

Khi tryAcquire trả false, hệ thống cần chọn hành vi rõ ràng:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Reject | Trả lỗi overload ngay | Request tương tác cần phản hồi nhanh |
| Delay/schedule | Đưa vào hàng đợi có giới hạn và chạy sau | Tác vụ nền có thể chờ |
| Block có timeout | Producer chờ token | Chỉ khi thread có thể block an toàn |
| Pause/resume | Tạm dừng nguồn gửi | Broker hoặc stream hỗ trợ demand |
| Drop/sample | Bỏ một phần dữ liệu | Telemetry hoặc dữ liệu không bắt buộc |
| Spill | Chuyển công việc sang storage có quota | Công việc cần giữ lại lâu hơn RAM |

Không có một chính sách đúng cho mọi loại dữ liệu. Lệnh nghiệp vụ không được drop nếu không có cơ chế xác nhận và khôi phục. Telemetry có thể chấp nhận sampling. Request HTTP tương tác thường nên được reject nhanh nếu không còn deadline để chờ.

### 7.2. Backpressure cần truyền về nguồn

Nếu một queue nội bộ đầy nhưng tầng nhận vẫn tiếp tục đọc socket hoặc broker, dữ liệu có thể tích tụ ở buffer khác. Backpressure chỉ có tác dụng khi tín hiệu giảm tải được truyền tới nơi tạo dữ liệu hoặc nơi có thể ngừng nhận.

Ví dụ:

- Broker: giảm prefetch, pause partition hoặc giảm số message chưa acknowledge.
- HTTP: giới hạn concurrent upload, ngừng đọc body hoặc trả 429/503 sớm.
- Reactive stream: chỉ request thêm phần tử khi downstream có demand.
- File reader: giảm tốc độ đọc hoặc tạm dừng.
- Producer không thể pause: drop/sample hoặc ghi vào durable storage có giới hạn.

Theo dõi toàn bộ chuỗi queue và buffer. Không kết luận hệ thống đã có backpressure chỉ vì một queue dùng put() hoặc offer().

### 7.3. Không block event loop

Nếu event loop bị block chờ token, nó có thể không xử lý được socket event hoặc callback cần thiết để giải phóng tài nguyên. Điều này làm latency tăng trên nhiều request không liên quan.

Với Netty, reactive runtime hoặc event-driven server, ưu tiên reject hoặc schedule non-blocking. Nếu cần chờ, chuyển sang executor phù hợp và giới hạn số tác vụ đang chờ.

Virtual thread giúp blocking dễ quản lý hơn trong một số ứng dụng, nhưng vẫn cần giới hạn số request, queue bytes, connection và deadline. Nhiều virtual thread chờ token vô thời hạn vẫn giữ request context và dữ liệu.

### 7.4. Retry-After và phản hồi overload

Khi reject, API có thể trả:

- HTTP 429 nếu client vượt quota hoặc rate limit.
- HTTP 503 nếu service tạm thời không thể nhận thêm tải.
- Header Retry-After nếu có thể ước lượng thời điểm thử lại.

Không đưa ra thời gian retry quá ngắn khiến client đồng loạt gửi lại. Nếu dùng jitter, client nên chọn thời gian chờ ngẫu nhiên trong khoảng được server hướng dẫn. Không bảo đảm request sẽ được chấp nhận đúng lúc Retry-After kết thúc vì token có thể bị request khác sử dụng.

## 8. Kết hợp token bucket với bounded queue và concurrency

### 8.1. Admission trước khi cấp phát tài nguyên lớn

Rate limit nên được kiểm tra càng sớm càng tốt, trước khi tạo buffer lớn, decode payload hoặc lấy connection nếu thao tác đó không cần thiết để xác định cost.

Một luồng thường gặp:

1. Xác thực request và kiểm tra kích thước metadata.
2. Xác định tenant, operation class và token cost.
3. Kiểm tra rate budget.
4. Kiểm tra concurrency slot.
5. Đặt chỗ trong queue/byte budget nếu cần chờ.
6. Bắt đầu xử lý và cấp phát tài nguyên.
7. Kết thúc công việc, trả concurrency slot và buffer/connection đúng vòng đời.

Nếu cost chỉ biết sau khi đọc payload, phải đọc có giới hạn theo chunk và áp dụng byte budget trong lúc đọc. Không materialize toàn bộ body rồi mới rate limit.

### 8.2. Queue không phải nơi lưu burst vô hạn

Token bucket có thể cho phép burst B. Nếu tất cả request được đưa vào queue khi consumer bận, queue phải có capacity phù hợp với B và memory budget.

Giới hạn queue theo cả:

- Số phần tử.
- Tổng byte payload/outstanding.
- Tuổi tối đa của phần tử.
- Deadline còn lại.
- Số phần tử in-flight.

Nếu queue đầy, reject hoặc truyền backpressure. Không tăng queue capacity chỉ để không nhìn thấy rate-limit rejection.

### 8.3. Concurrency limit bảo vệ tài nguyên đang hoạt động

Một semaphore có thể giới hạn số thao tác đang thực thi:

    Semaphore inFlight = new Semaphore(80);

    if (!inFlight.tryAcquire()) {
        rejectOverloaded();
        return;
    }

    try {
        processRequest();
    } finally {
        inFlight.release();
    }

Đây là ví dụ đơn giản. Trong code bất đồng bộ, chỉ release semaphore khi operation thực sự kết thúc, không phải khi caller ngừng chờ Future. Nếu task được đưa vào executor, quyền sở hữu slot phải đi theo task và cleanup phải chạy khi task hoàn tất, bị hủy hoặc bị loại khỏi queue.

Rate limit và semaphore giải quyết hai chiều khác nhau. Token bucket kiểm soát lượng công việc bắt đầu theo thời gian; semaphore kiểm soát số công việc đang giữ tài nguyên cùng lúc.

### 8.4. Deadline trước khi bắt đầu xử lý

Một task có thể đã được nhận nhưng phải chờ queue lâu. Khi worker lấy task ra, kiểm tra deadline. Nếu request đã hết hạn, bỏ qua xử lý tốn tài nguyên và giải phóng payload/lease. Không dùng token đã tiêu thụ như lý do để tiếp tục xử lý một request không còn giá trị.

Tùy chính sách, token đã dùng có thể không được hoàn lại khi request bị hủy sau admission. Hoàn token trong mọi trường hợp có thể khuyến khích client tạo rồi hủy request để né rate limit. Chọn semantics rõ ràng và nhất quán.

## 9. Giới hạn theo tenant, user và toàn hệ thống

### 9.1. Per-client limit

Một global bucket bảo vệ tổng năng lực nhưng không ngăn một tenant chiếm hết token. Có thể cấp bucket riêng theo API key, tenant, user hoặc nhóm endpoint.

Cần đặt giới hạn số bucket được tạo. Nếu tạo một object limiter cho mỗi danh tính không giới hạn rồi không thu hồi, chính bảng limiter có thể trở thành memory leak. Có thể dùng cache có eviction, quota registry hoặc limiter theo nhóm.

### 9.2. Global limit và per-tenant limit

Một request có thể cần vượt qua cả hai kiểm tra:

- Per-tenant bucket bảo vệ fairness.
- Global bucket bảo vệ capacity của service.

Nếu một limiter chấp nhận nhưng limiter còn lại từ chối, cần quyết định có hoàn lại token đã tiêu thụ hay không. Hoàn lại yêu cầu reservation có thể rollback; nếu limiter đơn giản chỉ trừ token, token đã dùng có thể bị mất. Một admission controller phối hợp nhiều bucket có thể thực hiện kiểm tra và commit nhất quán hơn.

Tránh giữ lock của một bucket trong khi chờ bucket khác hoặc gọi network. Nếu dùng distributed quota, cần thiết kế transaction/script nguyên tử hoặc chấp nhận sai số có giới hạn.

### 9.3. Fairness và starvation

Nếu tất cả tenant dùng chung một queue, tenant gửi nhiều request có thể chiếm slot và byte budget trước tenant khác. Có thể áp dụng:

- Queue riêng theo tenant hoặc lớp ưu tiên.
- Weighted fair queuing.
- Per-tenant concurrency cap.
- Per-tenant byte budget.
- Round-robin scheduling.
- Admission reserve cho traffic quan trọng.

Fairness có chi phí quản lý và có thể làm giảm utilization nếu một tenant không dùng hết quota của mình. Chọn mức cô lập phù hợp với yêu cầu dịch vụ.

### 9.4. Nhiều replica và giới hạn toàn cục

Nếu mỗi instance có bucket riêng với rate r và có N replica, tổng rate lý thuyết có thể gần N × r khi traffic phân phối đều và mọi bucket đều hoạt động. Một cấu hình 500 request/giây trên mỗi replica với 8 replica không tương đương giới hạn toàn hệ thống 500 request/giây.

Có một số cách:

1. Chia quota toàn cục cho từng replica, cập nhật khi số replica thay đổi.
2. Dùng centralized rate limiter hoặc shared atomic store.
3. Phân vùng quota theo tenant/partition.
4. Dùng gateway làm điểm admission tập trung.

Local limiter có độ trễ thấp và không phụ thuộc network, nhưng giới hạn tổng có thể thay đổi theo số replica. Centralized limiter cho quota toàn cục rõ hơn nhưng thêm network hop, điểm nghẽn và phụ thuộc availability. Chọn theo yêu cầu chính xác và khả năng chấp nhận sai số.

### 9.5. Distributed token bucket

Một distributed bucket cần cập nhật token và timestamp một cách nguyên tử để nhiều instance không cùng tiêu thụ một lượng token cũ. Có thể dùng script nguyên tử trong shared store hoặc một service limiter chuyên dụng.

Cần xác định:

- Nguồn thời gian dùng để refill.
- Cách xử lý clock skew và store failover.
- Timeout khi gọi limiter.
- Hành vi khi limiter không khả dụng: fail-open hay fail-closed.
- Cách xử lý key expiration và bucket idle.
- Quota khi scale replica hoặc thay đổi cấu hình.

Fail-open giữ availability nhưng có thể cho phép quá tải nếu limiter lỗi. Fail-closed bảo vệ quota nhưng có thể từ chối traffic hợp lệ. Quyết định phụ thuộc mức độ quan trọng của tài nguyên được bảo vệ và rủi ro nghiệp vụ.

## 10. Kiểm soát burst theo byte và chi phí tài nguyên

### 10.1. Token theo byte

Với upload hoặc streaming, mỗi request một token không đủ nếu payload có kích thước khác nhau. Có thể tiêu thụ token theo byte:

- Refill rate: số byte/giây được phép.
- Bucket capacity: số byte burst tối đa.
- Request cost: số byte thực tế hoặc byte được phép đọc tiếp.

Ví dụ, rate 20 MiB/giây và capacity 8 MiB cho phép một burst byte tối đa 8 MiB khi bucket đầy, sau đó duy trì tốc độ trung bình theo refill rate.

### 10.2. Giới hạn kích thước mỗi request

Byte bucket tổng không thay thế max item size. Một payload đơn lẻ lớn hơn bucket capacity sẽ không bao giờ được nhận nếu cần lấy token một lần. Đặt giới hạn riêng cho payload hoặc chia payload thành chunk nhỏ.

Khi đọc stream chưa biết kích thước, áp dụng byte token theo từng chunk và kiểm tra tổng byte. Không đọc toàn bộ payload vào heap rồi mới xin token.

### 10.3. Cost theo CPU hoặc loại operation

Có thể gán cost khác nhau cho thao tác có chi phí CPU/IO khác nhau. Ví dụ query đơn giản có cost thấp, báo cáo lớn có cost cao. Cost nên được hiệu chỉnh bằng profiling và throughput thực tế.

Một token không nhất thiết tương đương một mili giây CPU. Token là đơn vị admission logic. Nếu workload thay đổi, cần cập nhật cost model và kiểm chứng bằng metric CPU, latency, memory và downstream.

## 11. Điều chỉnh token bucket trong quá trình vận hành

### 11.1. Tín hiệu cho thấy rate quá cao

Rate có thể đang vượt năng lực an toàn nếu:

- CPU hoặc throttling tăng cùng lúc queue depth tăng.
- Connection pool active chạm maximum và waiters tăng.
- p95/p99 latency tăng liên tục.
- Timeout và retry tăng theo.
- Consumer không drain queue sau burst.
- Buffer/direct memory tăng theo backlog.
- Downstream báo overload hoặc tăng lỗi.

Khi đó, giảm rate hoặc burst capacity có thể bảo vệ runtime trong ngắn hạn. Nhưng cần xử lý nguyên nhân gốc như query chậm, lock contention, thiếu consumer capacity hoặc downstream bottleneck.

### 11.2. Tín hiệu cho thấy rate quá thấp

Rate có thể quá thấp nếu:

- Token thường xuyên đầy.
- CPU và connection pool còn nhiều headroom.
- Queue hầu như không có backlog.
- Latency và error rate ổn định.
- Nhiều request bị reject trong khi service còn capacity.

Không tăng rate chỉ dựa trên CPU thấp. Một dependency khác có thể là bottleneck. Xem toàn bộ chuỗi xử lý và kiểm tra capacity của database, network và downstream.

### 11.3. Thay đổi cấu hình an toàn

Khi cập nhật rate hoặc capacity:

- Xác thực giá trị dương và giới hạn tối đa.
- Không đặt burst capacity lớn hơn memory/queue budget có thể hấp thụ.
- Xác định bucket bắt đầu đầy hay giữ trạng thái hiện tại.
- Tránh cập nhật đồng thời nhiều replica gây burst tổng.
- Ghi lại phiên bản cấu hình và thời điểm thay đổi.
- Theo dõi reject, latency, saturation và queue recovery sau thay đổi.

Nếu bucket đang chứa nhiều token hơn capacity mới, clamp token về capacity mới. Nếu refill rate thay đổi, xác định thời điểm áp dụng và tránh tạo thêm token bất ngờ.

## 12. Metrics và cảnh báo

### 12.1. Metric cần theo dõi

| Metric | Ý nghĩa |
|---|---|
| rate_limit_allowed_total | Số admission được chấp nhận |
| rate_limit_rejected_total | Số request bị từ chối vì thiếu token |
| rate_limit_tokens_available | Số token hiện còn |
| rate_limit_refill_rate | Refill rate cấu hình |
| rate_limit_capacity | Bucket capacity |
| rate_limit_cost | Cost của request hoặc nhóm request |
| rate_limit_wait_seconds | Thời gian chờ token nếu có queue/schedule |
| in_flight_requests | Số thao tác đang thực thi |
| queue_items / queue_bytes | Công việc đang chờ |
| oldest_queue_age_seconds | Tuổi phần tử chờ lâu nhất |
| retry_after_seconds | Thời gian retry được đề xuất |
| downstream_latency | Latency dependency |
| cpu_throttled_seconds | Thời gian CPU bị throttling |
| connection_pool_waiters | Số request chờ connection |

Không dùng request ID hoặc API key có cardinality không giới hạn làm metric label. Có thể nhóm theo endpoint class, tenant tier hoặc limiter name; log/trace correlation dùng cho điều tra cụ thể.

### 12.2. Quan sát tỷ lệ reject trong ngữ cảnh

Tỷ lệ reject tăng không tự động có nghĩa cấu hình sai. Nó có thể cho biết limiter đang bảo vệ service khỏi một burst vượt capacity. Cần đối chiếu với:

- CPU và memory headroom.
- Queue depth và queue age.
- Concurrency và pool waiters.
- Latency SLO.
- Downstream errors.
- Số client retry sau 429/503.

Nếu reject tăng nhưng runtime còn nhiều headroom và latency ổn định, có thể rate quá thấp hoặc cost model quá nặng. Nếu reject tăng cùng saturation, limiter có thể đang hoạt động đúng.

### 12.3. Theo dõi hiệu quả sau burst

Sau khi burst kết thúc, queue và in-flight work cần trở về mức nền. Đo thời gian drain, số request hết deadline trong queue, buffer/connection hold time và tốc độ phục hồi token.

Một hệ thống có thể reject đủ request trong burst nhưng vẫn giữ nhiều task cũ trong queue. Nếu task đã hết deadline, loại bỏ và cleanup chúng thay vì để consumer xử lý công việc không còn giá trị.

## 13. Kiểm thử token bucket

### 13.1. Kiểm thử thuật toán cơ bản

Với refill rate r và capacity B, kiểm tra:

1. Bucket bắt đầu đầy hoặc rỗng đúng chính sách.
2. Request có cost hợp lệ được chấp nhận khi đủ token.
3. Request bị từ chối khi token không đủ.
4. Bucket không vượt capacity sau thời gian nhàn rỗi.
5. Token được nạp lại theo thời gian monotonic.
6. Cost lớn hơn capacity luôn bị từ chối.
7. Nhiều thread đồng thời không tiêu thụ cùng một token hai lần.

Dùng clock có thể điều khiển trong unit test để không phải sleep thật. Tách interface clock hoặc truyền thời điểm hiện tại vào logic refill giúp test deterministic.

### 13.2. Kiểm thử burst envelope

Tạo traffic theo nhiều cửa sổ thời gian và xác nhận tổng cost được chấp nhận không vượt:

\[
B + r \times \Delta
\]

Đo theo token cost, không chỉ request count nếu request có trọng số khác nhau.

Kiểm tra cả bucket đầy sau idle và bucket gần cạn sau burst trước. Xác nhận nhiều burst liên tiếp không tạo ra token vượt capacity.

### 13.3. Kiểm thử đồng thời và nhiều instance

Với local bucket, chạy nhiều thread cùng gọi tryAcquire và xác nhận không vượt capacity. Với nhiều replica, kiểm tra tổng rate thực tế có nhân theo số instance như dự kiến hay không.

Nếu dùng distributed limiter, thử network timeout, shared store failover, key expiration, clock skew và cấu hình fail-open/fail-closed. Xác nhận lỗi limiter không tạo ra trạng thái quota âm hoặc nhân đôi token.

### 13.4. Kiểm thử backpressure và cleanup

Tạo burst lớn hơn bucket capacity và làm consumer chậm. Xác nhận:

- Reject hoặc queue wait xảy ra theo chính sách.
- Queue không vượt item/byte capacity.
- Event loop không bị block.
- Request hết deadline trong queue được loại bỏ.
- Buffer, lease và semaphore được trả đúng khi task bị hủy.
- Retry không tạo burst thứ hai ngay lập tức.
- Queue drain về mức nền sau khi tải giảm.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đặt refill rate, không giới hạn capacity | Burst tích lũy không giới hạn | Dùng bucket capacity hữu hạn |
| Chọn capacity quá lớn | Queue và in-flight work tăng đột ngột | Tính theo khả năng hấp thụ và latency |
| Coi rate limit là concurrency limit | Nhiều request vẫn chạy đồng thời | Dùng semaphore hoặc worker cap |
| Coi queue là backpressure đầy đủ | Dữ liệu có thể tích lũy ở tầng trước | Truyền tín hiệu về nguồn |
| Block event loop chờ token | Starvation và latency lan rộng | Reject hoặc schedule non-blocking |
| Dùng wall clock để refill | Clock adjustment làm sai tốc độ | Dùng monotonic clock |
| Chỉ giới hạn request count | Payload lớn tiêu thụ quá nhiều byte | Token theo byte và max item size |
| Local bucket trên mỗi replica nhưng kỳ vọng global rate | Tổng quota tăng theo số replica | Chia quota hoặc dùng shared limiter |
| Không giới hạn số bucket per-tenant | Limiter registry tăng không giới hạn | Cache/eviction hoặc quota registry |
| Retry ngay sau 429 | Tạo retry storm | Retry-After, backoff và jitter |
| Không kết hợp deadline | Task chờ token quá hạn | Dùng remaining budget và queue age |
| Hoàn token mọi khi caller cancel | Có thể bị lợi dụng để né rate limit | Xác định rõ semantics admission |
| Giữ lock trong khi xử lý request | Limiter trở thành điểm nghẽn | Critical section ngắn, xử lý bên ngoài |
| Không đo queue recovery | Backlog cũ giữ tài nguyên sau burst | Đo drain time và cleanup |

## 15. Tình huống minh họa

Một API nhận yêu cầu tạo báo cáo. Trong giờ cao điểm, một nhóm client gửi hàng nghìn request gần như cùng lúc. Service có thể xử lý ổn định khoảng 300 tác vụ báo cáo mỗi giây. Mỗi tác vụ giữ một connection database trong thời gian truy vấn và tạo một số buffer để tổng hợp kết quả.

Cấu hình ban đầu không có admission control. Request được đưa vào executor queue. Khi burst đến, queue tăng nhanh, worker giữ connection lâu, pool hết connection và request timeout. Client retry làm queue tiếp tục tăng.

Nhóm đo lại năng lực service dưới tải khỏe và xác định:

- Refill rate mục tiêu: 240 token/giây.
- Bucket capacity: 60 token.
- Mỗi báo cáo thông thường: 1 token.
- Báo cáo lớn: 4 token.
- Concurrency tối đa: 40 tác vụ.
- Queue có giới hạn số phần tử và tổng byte.
- Deadline request: 2 giây.

Khi burst tới, bucket cho phép tối đa 60 token cost tức thời. Các request vượt quota nhận phản hồi overload có Retry-After. Những request được nhận tiếp tục phải lấy concurrency slot; nếu không có slot, hệ thống chỉ chờ trong bounded queue còn thời gian deadline. Request hết hạn trong queue được loại bỏ và giải phóng payload.

Nhóm theo dõi token available, reject rate, in-flight count, pool waiters, queue age và database latency. Nếu CPU và database còn headroom nhưng reject quá cao, họ đánh giá lại refill rate. Nếu queue age và pool waiters tăng, họ giảm rate hoặc sửa query trước khi tăng capacity.

Sau thử nghiệm, service giữ được latency mục tiêu trong burst đã cam kết, pool không bị giữ bởi hàng nghìn request chờ và queue drain về mức nền sau khi tải giảm. Các con số trên là cấu hình minh họa; cần hiệu chỉnh lại theo workload, số replica và memory budget thực tế.

## 16. Checklist trước khi triển khai

- [ ] Đo throughput an toàn của toàn bộ dependency chain.
- [ ] Chọn refill rate thấp hơn hoặc bằng năng lực đã xác minh, có headroom phù hợp.
- [ ] Chọn bucket capacity theo burst duration và khả năng hấp thụ queue/concurrency.
- [ ] Xác định token cost theo request, byte hoặc loại operation.
- [ ] Từ chối cost lớn hơn bucket capacity hoặc xử lý bằng pipeline riêng.
- [ ] Dùng monotonic clock để refill.
- [ ] Bảo vệ cập nhật token nguyên tử giữa nhiều thread.
- [ ] Giữ critical section ngắn, không xử lý I/O dưới lock.
- [ ] Kết hợp rate limit với concurrency limit và bounded queue.
- [ ] Giới hạn queue theo số phần tử, byte và tuổi.
- [ ] Truyền backpressure về nguồn có thể điều tiết.
- [ ] Không block event loop chờ token.
- [ ] Kiểm tra deadline trước khi chờ hoặc bắt đầu công việc.
- [ ] Xác định semantics khi caller cancel sau admission.
- [ ] Có quota per-tenant và global phù hợp.
- [ ] Tính ảnh hưởng của số replica tới tổng rate.
- [ ] Quyết định fail-open/fail-closed cho distributed limiter.
- [ ] Trả 429/503 và Retry-After phù hợp khi overload.
- [ ] Theo dõi token, reject, queue, in-flight, latency và saturation.
- [ ] Kiểm thử burst, concurrency, multi-instance, limiter failure và cleanup.

## 17. Kết luận

Token bucket giới hạn tốc độ công việc được nhận theo thời gian, đồng thời cho phép burst có giới hạn sau khoảng thời gian nhàn rỗi. Refill rate kiểm soát tốc độ dài hạn; bucket capacity kiểm soát lượng burst tức thời. Cost theo token có thể phản ánh request count, byte hoặc mức tiêu thụ tài nguyên.

Khi triển khai:

1. Đo throughput an toàn trước khi chọn refill rate.
2. Chọn bucket capacity theo burst mà queue, worker và memory budget có thể hấp thụ.
3. Dùng cost phù hợp với kích thước hoặc loại công việc.
4. Kết hợp rate limit với concurrency limit, bounded queue và deadline.
5. Truyền backpressure về nguồn thay vì để dữ liệu tích lũy ở tầng khác.
6. Xử lý local và global quota theo số replica, tenant và yêu cầu availability.
7. Theo dõi reject, queue recovery, resource usage và retry sau burst.

Token bucket là một cơ chế admission control. Nó phát huy hiệu quả khi các giới hạn phía sau cũng được thiết kế hữu hạn và mọi request được chấp nhận đều có đường kết thúc, timeout và cleanup rõ ràng.
