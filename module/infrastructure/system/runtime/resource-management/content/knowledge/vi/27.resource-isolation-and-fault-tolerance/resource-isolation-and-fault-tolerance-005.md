# Circuit breaker và giới hạn tài nguyên khi downstream lỗi

## 1. Vì sao downstream lỗi có thể làm sập cả caller?

Một service hiếm khi hoạt động độc lập. Request có thể đi qua API gateway, service nghiệp vụ, database, cache, message broker và nhiều HTTP dependency. Khi một downstream chậm hoặc mất kết nối, caller thường tiếp tục giữ request, thread, socket, buffer và connection trong lúc chờ. Nếu caller tiếp tục nhận traffic mới, số operation đang chờ tăng lên dù downstream không còn khả năng hoàn tất.

Một chuỗi lỗi thường diễn ra như sau:

1. Downstream tăng latency hoặc trả lỗi.
2. Caller giữ worker và connection lâu hơn bình thường.
3. Queue và số request in-flight tăng.
4. Connection pool cạn, thread chờ hoặc event loop bị block.
5. Request mới timeout ở nhiều tầng.
6. Client/gateway retry làm lượng request tăng thêm.
7. Các service khác dùng chung tài nguyên cũng bị ảnh hưởng.

Circuit breaker giúp ngừng gọi một dependency đang có dấu hiệu không khỏe trong một khoảng thời gian, để caller fail fast hoặc dùng fallback. Tuy nhiên, circuit breaker chỉ là một phần của bảo vệ tài nguyên. Cần kết hợp timeout, deadline, bulkhead, bounded queue, retry budget, admission control và fallback có giới hạn.

Trong module RUNTIME_RESOURCE_MANAGEMENT, mục tiêu là giới hạn số thread, connection, socket, buffer và request có thể bị giữ khi downstream lỗi, đồng thời giữ khả năng phục hồi khi dependency khỏe lại.

## 2. Circuit breaker là gì?

Circuit breaker là cơ chế theo dõi kết quả các lần gọi dependency và chuyển trạng thái khi tỷ lệ lỗi hoặc slow call vượt ngưỡng. Khi breaker mở, các request mới bị từ chối ngay mà không gọi downstream.

Mô hình thường có ba trạng thái:

- CLOSED: cho phép request đi qua và ghi nhận kết quả.
- OPEN: chặn request mới, fail fast hoặc chuyển sang fallback.
- HALF_OPEN: cho phép một số probe có giới hạn để kiểm tra dependency đã phục hồi chưa.

Circuit breaker không sửa dependency, không đảm bảo request thành công và không tự giải phóng mọi resource đang bị giữ. Nó giảm lượng lời gọi mới vào dependency đang lỗi, giúp dependency có thời gian phục hồi và ngăn caller tiếp tục tích lũy công việc không thể hoàn tất.

## 3. State machine CLOSED, OPEN và HALF_OPEN

    CLOSED
       |
       | failure rate hoặc slow-call rate vượt ngưỡng
       v
    OPEN
       |
       | wait duration kết thúc
       v
    HALF_OPEN
       |
       +---- probe thành công đủ điều kiện ----> CLOSED
       |
       +---- probe thất bại/slow -------------> OPEN

### 3.1. CLOSED

Ở CLOSED, request được phép gọi downstream. Breaker ghi nhận các outcome trong sliding window. Khi số lần gọi đủ điều kiện và tỷ lệ lỗi/slow call vượt threshold, breaker chuyển OPEN.

### 3.2. OPEN

Ở OPEN, breaker từ chối lời gọi mới ngay lập tức. Tùy API, caller nhận exception như CallNotPermittedException hoặc kết quả trạng thái tương đương.

Một lời gọi bị chặn bởi breaker không phải là một lần downstream thất bại; downstream thậm chí chưa được gọi. Không tính breaker rejection như thể server tiếp tục trả lỗi, nếu không metric sẽ khó phân biệt nguồn lỗi.

### 3.3. HALF_OPEN

Sau thời gian chờ, breaker cho phép một số lượng probe giới hạn. Probe là request thật hoặc health operation được chọn để kiểm tra dependency. Không cho toàn bộ traffic quay lại cùng lúc.

Nếu đủ probe thành công và latency đạt tiêu chí, breaker đóng lại. Nếu probe thất bại hoặc quá chậm theo policy, breaker mở lại và bắt đầu một khoảng chờ mới.

Số probe, điều kiện đóng và cách xử lý probe đang chạy phụ thuộc thư viện. Phải cấu hình và quan sát đúng semantics của implementation.

## 4. Failure rate và slow-call rate

Breaker thường dùng một hoặc cả hai tín hiệu:

- Failure rate: tỷ lệ call được phân loại là thất bại.
- Slow-call rate: tỷ lệ call vượt ngưỡng thời gian được xem là quá chậm.

Ví dụ cửa sổ có 100 call, 55 call thất bại và threshold failure rate là 50%; breaker có thể mở khi đủ điều kiện đánh giá. Nếu 70 call hoàn tất nhưng mất hơn 2 giây và slow-call threshold là 2 giây, slow-call rate cũng có thể kích hoạt breaker.

Các con số chỉ minh họa. Chọn threshold theo SLO, latency baseline, request volume và hậu quả khi chặn dependency.

### 4.1. Minimum number of calls

Không nên mở breaker chỉ vì một lỗi đơn lẻ trong cửa sổ có rất ít request, trừ khi dependency có lỗi nghiêm trọng được phát hiện riêng. Minimum number of calls giúp tỷ lệ có ý nghĩa hơn.

Ngược lại, nếu traffic thấp, đợi đủ nhiều call có thể khiến breaker phản ứng quá chậm. Cần kết hợp timeout, health signal và policy phù hợp với loại dependency.

### 4.2. Count-based và time-based sliding window

Count-based window giữ kết quả của N call gần nhất. Time-based window tổng hợp kết quả trong một khoảng thời gian. Mỗi loại có trade-off:
- Count-based ổn định theo số mẫu nhưng khoảng thời gian bao phủ thay đổi theo traffic.
- Time-based phản ánh một khoảng thời gian cố định nhưng số mẫu có thể ít khi traffic thấp.

Không so sánh failure rate giữa các breaker nếu cửa sổ và minimum-call khác nhau mà không xét semantics.

### 4.3. Phân loại lỗi đúng

Không phải mọi exception đều là lỗi của downstream:
- Connection refused, timeout và HTTP 5xx thường có thể được tính là failure.
- Validation error hoặc lỗi nghiệp vụ 4xx thường không phản ánh sức khỏe hạ tầng.
- Authentication/configuration error có thể cần alert riêng thay vì mở breaker như lỗi transient.
- Caller cancellation có thể không nên tính là downstream failure.
- Circuit-open rejection không được tính như call đã gửi.

Cấu hình exception predicate quá rộng có thể mở breaker vì lỗi đầu vào của caller. Quá hẹp có thể bỏ sót lỗi thực tế.

## 5. Breaker nên có scope nào?

Không nên tạo một breaker toàn cục cho mọi dependency. Nếu payment provider lỗi, breaker đó không nên chặn cache hoặc service tìm kiếm.

Scope thường gồm:
- Một downstream service hoặc endpoint.
- Một operation class như read/write nếu latency và failure mode khác nhau.
- Một region/cluster nếu dependency có nhiều failure domain.
- Một pool hoặc route cụ thể nếu chúng có capacity độc lập.

Không tạo breaker riêng cho từng user/request ID vì số lượng instance có thể tăng không giới hạn và mỗi breaker không đủ mẫu thống kê.

### 5.1. Tách read và write khi semantics khác nhau

Read request có thể dùng stale cache fallback; write request có thể không được phép fallback vì cần commit nghiệp vụ. Dùng chung một breaker có thể khiến lỗi read chặn write hoặc ngược lại.

Tách khi hai operation có timeout, failure classification, fallback và SLO khác nhau. Không tách quá nhỏ đến mức mỗi breaker chỉ có vài call.

### 5.2. Multi-instance và probe tổng

Breaker thường giữ state cục bộ trong mỗi process. Với 20 replica, mỗi replica có thể cho phép 3 probe khi HALF_OPEN, tạo tổng cộng 60 probe vào dependency.

Nếu downstream chỉ chịu được vài probe toàn hệ thống, cần thêm global rate limit, shared admission control hoặc jitter để phân tán thời điểm thử lại. Distributed breaker state có thể giảm probe tổng nhưng tạo thêm dependency và consistency complexity; không mặc định rằng state phải được chia sẻ.

## 6. OPEN duration và phục hồi có kiểm soát

Khi breaker mở, nó cần một khoảng thời gian chờ trước khi thử lại. Khoảng này phải đủ để dependency phục hồi nhưng không dài đến mức request bị từ chối lâu hơn mức nghiệp vụ chấp nhận.

Nếu mọi replica cùng mở và cùng chuyển HALF_OPEN đúng một thời điểm, chúng có thể tạo probe burst. Có thể thêm jitter hoặc phân tán thời gian probe giữa instance.

Không reset breaker liên tục bằng thao tác thủ công khi dependency vẫn đang lỗi. Việc ép đóng breaker có thể đẩy toàn bộ traffic trở lại downstream và làm sự cố nặng hơn.

### 6.1. HALF_OPEN không phải health check vô hạn

Probe nên có:
- Số lượng concurrency nhỏ.
- Timeout ngắn nhưng đủ thực tế.
- Payload/operation an toàn.
- Không tạo side effect không thể đảo ngược.
- Giới hạn tần suất.
- Điều kiện success rõ.

Nếu chỉ gọi một endpoint health rẻ trong khi query thật vẫn timeout, probe có thể đóng breaker quá sớm. Probe nên đại diện cho dependency path quan trọng nhưng không tạo tải lớn.

### 6.2. Chống flapping

Nếu dependency liên tục khỏe/yếu quanh threshold, breaker có thể chuyển OPEN/CLOSED liên tục. Điều này gọi là flapping.

Có thể giảm bằng:
- Minimum call count.
- Sliding window hợp lý.
- Wait duration đủ dài.
- Probe success threshold.
- Jitter và cooldown.
- Hysteresis giữa điều kiện mở và đóng.
- Phân loại lỗi/slow call chính xác.

Theo dõi số lần state transition và thời gian ở mỗi state.

## 7. Circuit breaker không thay timeout

Timeout giới hạn thời gian một operation được phép chờ. Circuit breaker quyết định có cho phép bắt đầu lời gọi mới hay không dựa trên lịch sử.

Một call có thể đang chạy khi breaker chuyển OPEN. Breaker thường không tự hủy các call in-flight đã được cho phép trước đó. Timeout và cancellation vẫn phải quản lý những call đó.

Cấu hình timeout cần xét:
- Connection acquisition timeout.
- DNS/connect timeout.
- TLS handshake timeout.
- Request/write timeout.
- Response/read timeout.
- Database query/statement timeout.
- End-to-end deadline.

Nếu timeout quá dài, breaker có thể cần rất lâu mới thấy kết quả để mở. Nếu timeout quá ngắn, request khỏe nhưng chậm có thể bị coi là lỗi.

### 7.1. Truyền deadline qua các tầng

Caller nên truyền deadline hoặc remaining budget tới downstream. Mỗi tầng dành một phần budget cho xử lý nội bộ và cleanup; không cấp timeout mới dài hơn deadline của request cha.

Ví dụ request có 2 giây còn lại thì không nên bắt đầu downstream call với timeout 5 giây. Timeout phải ngắn hơn hoặc bằng thời gian còn lại, trừ phần cleanup được dự trù riêng.

### 7.2. Timeout phải giải phóng resource

Khi call timeout:
- Hủy request nếu client hỗ trợ.
- Đóng response body/stream.
- Trả connection về pool hoặc invalidate nếu protocol state không an toàn.
- Return buffer lease sau khi I/O thực sự dừng.
- Trả semaphore permit.
- Không giữ thread để chờ một kết quả không còn hữu ích.

Future timeout không nhất thiết dừng socket I/O hoặc remote operation. Cần cấu hình timeout ở client/driver thực tế và xác nhận cancellation semantics.

## 8. Bulkhead: cô lập concurrency và tài nguyên

Bulkhead giới hạn mức tài nguyên một dependency hoặc nhóm operation có thể chiếm. Ý tưởng giống các khoang kín trên tàu: một dependency lỗi không được lấy hết worker, connection hoặc queue của phần còn lại.

Các dạng thường gặp:
- Semaphore bulkhead: giới hạn số call đồng thời.
- Thread-pool bulkhead: dùng worker pool riêng và queue bounded.
- Connection pool riêng hoặc per-route connection limit.
- Per-dependency queue và admission limit.
- Per-tenant concurrency quota.

Circuit breaker chặn call khi dependency có lịch sử lỗi; bulkhead giới hạn số call ngay cả khi breaker đang CLOSED.

### 8.1. Semaphore bulkhead

Một semaphore cho phép tối đa N call đồng thời. Nếu không lấy được permit ngay hoặc trong thời gian rất ngắn, caller bị từ chối hoặc nhận overload response.

    if (!permits.tryAcquire()) {
        return overloaded();
    }

    try {
        return downstream.call();
    } finally {
        permits.release();
    }

Đây là ví dụ đồng bộ. Nếu call bất đồng bộ, không release permit ngay khi method trả Future; chỉ release khi operation thực sự hoàn tất/cancel và không còn dùng resource.

Không gọi acquire() blocking trên event loop. Dùng tryAcquire hoặc admission API non-blocking.

### 8.2. Thread-pool bulkhead

Một pool riêng giúp dependency chậm chỉ chiếm worker của chính nó. Queue phải bounded; nếu unbounded, bulkhead vẫn có thể giữ vô hạn task và heap.

Ví dụ Java với ThreadPoolExecutor và ArrayBlockingQueue:

    ThreadPoolExecutor paymentExecutor = new ThreadPoolExecutor(
        12, 12, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
    );

Khi 12 worker đang bận và 100 task đã chờ, task tiếp theo bị reject để caller áp dụng overload policy. Không chọn queue capacity chỉ theo số lượng; tính cả retained bytes và deadline của task.

Đặt:
- Worker count.
- Queue capacity.
- Queue wait timeout.
- Rejection policy.
- Maximum task retained bytes.
- Shutdown behavior.

Không dùng CallerRunsPolicy từ event loop vì task có thể chạy blocking ngay trên thread điều phối.

### 8.3. Connection pool là bulkhead ở tầng socket

Giới hạn max connection theo dependency hoặc route giúp một remote service không tiêu thụ toàn bộ socket/FD. Cần giới hạn pending acquire và connection acquisition timeout.

Nếu HTTP client dùng chung pool cho nhiều host, một host chậm có thể chiếm connection hoặc pending queue và ảnh hưởng host khác. Cân nhắc per-route cap hoặc client/pool tách biệt theo failure domain.

## 9. Phối hợp breaker, bulkhead và timeout

Một call được bảo vệ thường có luồng:

1. Kiểm tra request deadline và admission policy.
2. Kiểm tra circuit breaker có cho phép call không.
3. Lấy bulkhead permit trong giới hạn không blocking.
4. Lấy connection từ pool trong acquisition timeout.
5. Thực hiện call với timeout còn lại.
6. Phân loại kết quả cho breaker.
7. Trả/đóng resource và release permit khi operation kết thúc.

Thứ tự decorator trong thư viện có thể thay đổi semantics, nhất là khi có retry. Cần quyết định rõ breaker đo từng attempt hay toàn bộ logical operation.

### 9.1. Breaker trước hay sau retry?

Nếu retry nằm bên trong breaker, một logical call có thể tạo nhiều attempt nhưng breaker chỉ thấy outcome cuối cùng tùy cách compose. Nếu breaker nằm bên trong retry, mỗi attempt có thể được ghi nhận riêng và breaker có thể mở giữa chuỗi retry.

Không có thứ tự đúng cho mọi hệ thống. Chọn theo câu hỏi muốn đo:
- Dependency đang thất bại ở từng attempt?
- Hay logical operation cuối cùng có thành công sau retry?
- Retry có tiếp tục khi breaker đã mở không?
- Circuit-open rejection có bị retry vô ích không?

Thông thường không retry lỗi CircuitOpen/CallNotPermitted. Nếu breaker mở, fail fast hoặc fallback thay vì chờ rồi thử lại liên tục.

### 9.2. Bulkhead permit qua retry

Có thể giữ một permit cho toàn bộ logical operation hoặc acquire/release cho từng attempt. Giữ permit trong cả backoff làm giảm capacity dù không có call đang chạy; release giữa các attempt thường tận dụng tài nguyên tốt hơn, nhưng cần đảm bảo attempt tiếp theo vẫn qua admission control.

Không giữ connection hoặc buffer trong thời gian backoff.

## 10. Retry budget và chống retry storm

Retry làm tăng số request vào dependency. Khi dependency đã quá tải, retry có thể khiến failure rate tăng thêm và kéo dài sự cố.

Một retry policy cần:
- Chỉ retry lỗi transient.
- Operation idempotent hoặc có idempotency key ổn định.
- Maximum attempts.
- Tổng retry time budget.
- Exponential backoff và jitter.
- Per-dependency retry budget.
- Global retry budget theo service.
- Tôn trọng Retry-After nếu phù hợp.
- Không retry CircuitOpen rejection.
- Không retry lỗi validation/permanent.

Ví dụ:

    delay = min(baseDelay * 2^attempt, maxDelay)
    delay = applyJitter(delay)

Đây là pseudo-code; giới hạn attempt trước khi tính lũy thừa để tránh overflow. Mỗi retry phải dùng cùng logical operation identity nếu side effect có thể lặp.

### 10.1. Retry amplification

Nếu client thử 3 lần, gateway thử 3 lần và service thử downstream 3 lần, một request gốc có thể tạo tới 27 attempt ở tầng cuối. Quy định tầng nào sở hữu retry cho từng dependency và truyền retry budget còn lại qua các tầng.

### 10.2. Không giữ resource trong backoff

Giữa hai attempt, đóng response, trả connection, release semaphore và buffer lease. Delayed retry chỉ nên giữ metadata nhỏ như operation ID, attempt number và next-attempt time.

Không giữ thread bằng sleep trong backoff; dùng scheduler bounded hoặc queue durable theo semantics.

## 11. Fallback và degraded mode

Khi breaker OPEN, caller có thể trả fallback nếu nghiệp vụ cho phép. Fallback phải có giới hạn và semantics rõ.

Ví dụ:
- Trả cache gần nhất trong freshness window được phép.
- Ẩn một widget phụ hoặc recommendation không thiết yếu.
- Trả response degraded với trường dữ liệu optional bị thiếu.
- Đưa công việc vào durable queue để xử lý sau nếu request contract cho phép asynchronous completion.
- Dùng dữ liệu cấu hình mặc định đã được phê duyệt.

Không dùng fallback để giả vờ một giao dịch bắt buộc đã thành công. Payment, inventory reservation hoặc authorization không thể trả default success khi dependency chưa xác nhận.

### 11.1. Fallback cũng có thể quá tải

Nếu tất cả request cùng breaker OPEN đều đọc cache, cache/database có thể trở thành bottleneck mới. Fallback cần:
- Cache riêng hoặc capacity đủ.
- Timeout riêng.
- Bounded concurrency.
- Stale data policy.
- Rate limit.
- Fallback failure path đơn giản.

Không gọi một dependency khác có cùng failure domain chỉ để tạo fallback.

### 11.2. Stale cache có điều kiện

Stale-while-revalidate có thể phù hợp cho catalog hoặc nội dung ít thay đổi. Không phù hợp cho quyền truy cập, số dư, trạng thái giao dịch hoặc dữ liệu mà stale value có thể gây thiệt hại.

Đặt max stale age rõ ràng và ghi nhận response được phục vụ ở chế độ stale.

## 12. Khi nào nên fail fast?

Fail fast phù hợp khi:
- Dependency breaker đang OPEN.
- Request deadline không còn đủ cho một attempt hữu ích.
- Bulkhead hết permit.
- Connection pool không còn capacity trong acquisition timeout.
- Queue vượt giới hạn.
- Caller đã hủy operation.
- Dependency đang bị circuit/maintenance theo policy.

Fail fast giúp giải phóng thread và tránh giữ request vô ích. Response nên thể hiện overload/unavailable đúng contract, có Retry-After nếu có thể ước lượng an toàn.

Không fail fast chỉ dựa trên một lỗi validation của request; lỗi đó không phải tình trạng sức khỏe dependency.

## 13. Cô lập theo dependency và tenant

Một service có thể gọi nhiều downstream với đặc tính khác nhau. Nên có budget riêng cho:
- Database primary.
- Search cluster.
- Payment provider.
- Email provider.
- Object storage.
- Internal HTTP service.
- Cache cluster.

Nếu payment provider chậm, không để nó chiếm worker và connection cần cho search. Nếu một tenant tạo traffic lớn, quota tenant giúp tenant đó không chiếm toàn bộ concurrency.

### 13.1. Tránh tạo bulkhead theo key không giới hạn

Tạo một semaphore/pool cho từng user ID hoặc request ID có thể làm metadata và object count tăng không giới hạn. Dùng nhóm tenant, class hoặc dependency có cardinality kiểm soát; lưu quota trong cấu trúc bounded hoặc hệ thống quản lý tập trung.

### 13.2. Fairness và reserved capacity

Có thể dành một phần worker/connection cho traffic quan trọng hoặc control plane. Dùng weighted fair queue hoặc quota để background task không chiếm hết capacity của request tương tác.

Không dành quá nhiều capacity dự phòng khiến tài nguyên nhàn rỗi trong khi workload bình thường cần nó. Đo utilization và starvation thực tế.

## 14. Resource limit cho downstream call

Giới hạn không chỉ là số thread. Một call có thể giữ nhiều loại resource:

| Resource | Giới hạn cần cân nhắc | Khi cạn |
|---|---|---|
| Worker thread | Max active per dependency | Reject/offload/backpressure |
| Executor queue | Max task count/bytes | Reject hoặc pause producer |
| HTTP connection | Max per host/route | Acquire timeout, fail fast |
| Pending connection acquire | Max waiters | Reject |
| Database connection | Pool size và acquisition timeout | Timeout, shed load |
| Socket/file descriptor | Process/container limit | Reject và điều tra leak |
| Buffer/off-heap | Byte budget | Reject, reuse hoặc spill |
| In-flight request | Global/per-tenant cap | 429/503 hoặc pause reads |
| Retry attempt | Attempt/time budget | Stop retry, reconcile |
| Fallback cache | Size/stale-age/concurrency | Degraded response hoặc reject |

Tính tổng theo replica. Nếu mỗi replica có pool 100 connection và triển khai 20 replica, downstream có thể nhận tới 2.000 connection. Pool size phải được budget ở cấp toàn hệ thống, không chỉ theo một process.

## 15. Tính concurrency theo latency và capacity

Little's Law cho hệ thống ổn định:

    L = lambda × W

L là số operation trung bình đang in-flight, lambda là throughput và W là thời gian trung bình operation nằm trong hệ thống.

Nếu một dependency xử lý 200 request/giây với latency trung bình 0,25 giây, số call in-flight trung bình xấp xỉ 50. Đây là baseline, không phải max safe concurrency.

Khi latency tăng lên 5 giây mà arrival vẫn 200/giây, in-flight có thể tăng tới khoảng 1.000 nếu không có giới hạn. Vì vậy, timeout và concurrency cap cần ngăn request tích tụ khi downstream chậm.

### 15.1. Không scale theo in-flight một cách mù quáng

Nếu downstream đang bão hòa, tăng worker hoặc connection để xử lý thêm call có thể làm queue nội bộ, lock contention và database load tăng. Chỉ scale khi dependency còn capacity; nếu không, giảm admission và bảo vệ caller.

### 15.2. Queue wait cũng tiêu thụ deadline

Một request chờ 2 giây trong executor rồi mới gọi downstream có thể đã hết deadline. Kiểm tra remaining deadline trước khi bắt đầu; bỏ công việc đã hết hạn thay vì gửi request không còn giá trị.

## 16. Circuit breaker trong hệ thống nhiều replica

Breaker cục bộ có ưu điểm đơn giản và không cần network coordination. Nhưng mỗi replica có sliding window và state riêng:
- Một replica ít traffic có thể chưa đủ minimum calls để mở.
- Replica khác có thể mở sớm do nhận traffic xấu.
- HALF_OPEN probe tổng bằng số replica nhân probe per instance.
- Rolling deployment có thể tạo nhiều breaker mới cùng CLOSED.

Nếu cần phối hợp toàn fleet, dùng rate limit hoặc admission control chung ở tầng gateway/dependency thay vì mặc định đồng bộ mọi state breaker. Shared state có thể trở thành dependency mới và cần xử lý partition/consistency.

Có thể thêm jitter vào open duration hoặc probe schedule để tránh mọi replica thử lại đồng thời.

## 17. Cấu hình và tuning thực tế

Không có một bộ threshold phù hợp mọi downstream. Quy trình tuning:

1. Đo baseline latency p50/p95/p99 khi dependency khỏe.
2. Xác định timeout theo request deadline và SLO.
3. Xác định slow-call threshold cao hơn baseline nhưng thấp hơn mức gây giữ resource quá lâu.
4. Chọn sliding window và minimum call phù hợp traffic.
5. Đặt failure/slow-call threshold theo mức chịu lỗi.
6. Đặt OPEN wait duration và HALF_OPEN probe count.
7. Giới hạn bulkhead concurrency theo downstream capacity.
8. Giới hạn queue và pending acquire.
9. Đặt retry budget, backoff và idempotency.
10. Chọn fallback/degraded response theo nghiệp vụ.
11. Kiểm thử bằng latency injection, error injection và load.
12. Điều chỉnh dựa trên metric và incident thực tế.

Ví dụ cấu hình minh họa:

| Setting | Ví dụ | Ý nghĩa |
|---|---:|---|
| Sliding window | 50 calls | Cửa sổ đánh giá |
| Minimum calls | 20 | Đủ mẫu trước khi tính threshold |
| Failure threshold | 50% | Tỷ lệ lỗi kích hoạt |
| Slow-call threshold | 1.5 s | Ngưỡng một call bị coi là chậm |
| Slow-call rate | 60% | Tỷ lệ call chậm kích hoạt |
| Open wait | 10 s | Chờ trước HALF_OPEN |
| HALF_OPEN permits | 3 | Số probe đồng thời/tối đa theo thư viện |
| Bulkhead permits | 40 | Concurrent call limit |
| Acquire timeout | 50 ms | Thời gian chờ permit/connection |
| Retry attempts | 2 | Số lần thử bổ sung |

Các giá trị chỉ là ví dụ để minh họa mối quan hệ giữa cấu hình; cần benchmark và load test trước khi dùng.

## 18. Metrics và observability

Theo dõi circuit breaker:
- State hiện tại: CLOSED/OPEN/HALF_OPEN.
- State transition count và timestamp.
- Failure rate và slow-call rate.
- Number of calls permitted, rejected và not permitted.
- HALF_OPEN probe success/failure.
- Thời gian ở OPEN.
- Call duration p50/p95/p99.

Theo dõi bulkhead và resource:
- Active permits và available permits.
- Rejected acquisition.
- Executor active/queue/rejection.
- Connection pool active/idle/pending.
- Connection acquisition latency.
- In-flight request và timeout.
- Heap/RSS/direct memory.
- Thread count, CPU throttling và GC pause.

Theo dõi fallback/retry:
- Fallback invocation/success/failure.
- Stale response count và stale age.
- Retry attempts theo dependency/error class.
- Retry budget exhaustion.
- Circuit-open fast-fail count.
- End-to-end latency và request outcome.

Không dùng raw user ID, request ID hoặc dynamic URL làm metric label vì cardinality có thể tăng vô hạn. Dùng dependency name, operation class, region và outcome có cardinality kiểm soát.

## 19. Chẩn đoán sự cố theo tổ hợp tín hiệu

| Quan sát | Khả năng | Hướng kiểm tra |
|---|---|---|
| Breaker OPEN, failure rate cao | Downstream đang lỗi | DNS, network, server errors, dependency health |
| Breaker CLOSED nhưng latency cao | Chưa đủ mẫu hoặc threshold chưa phù hợp | Slow-call window, timeout, minimum calls |
| Breaker OPEN liên tục rồi HALF_OPEN fail | Dependency chưa phục hồi | Probe latency, capacity và recovery time |
| Breaker HALF_OPEN đóng rồi mở lại | Flapping hoặc probe quá lạc quan | Probe representativeness, threshold, jitter |
| Bulkhead hết permit, breaker CLOSED | Downstream chậm hoặc concurrency cap quá thấp | Service time, capacity, pool wait |
| Executor queue tăng, worker active cao | Worker/dependency bottleneck | Thread dump, downstream latency |
| Connection pending tăng, active chạm max | Connection pool bão hòa | Per-route limits, leak, acquisition timeout |
| Retry tăng cùng failure rate | Retry storm | Retry ownership, budget, backoff |
| Fallback tăng, cache latency cũng tăng | Fallback thành bottleneck | Cache capacity, stale policy, separate bulkhead |
| Event loop lag tăng | Blocking hoặc queue handoff sai | Callback duration, thread dump, CallerRuns |
| Chỉ một tenant làm cạn permit | Tenant noisy neighbor | Per-tenant quota và fairness |

Không chỉ nhìn breaker state để kết luận dependency khỏe hay hỏng. Kết hợp latency, throughput, error class, pool saturation và downstream telemetry.

## 20. Những lỗi thường gặp

1. Coi circuit breaker là thay thế cho timeout.
2. Chỉ theo dõi exception mà bỏ qua slow call.
3. Mở breaker vì validation/4xx của caller.
4. Dùng một breaker toàn cục cho mọi dependency.
5. Tạo breaker riêng cho mỗi request/user.
6. Cho toàn bộ replica probe đồng thời khi HALF_OPEN.
7. Dùng health endpoint quá nhẹ để kết luận mọi operation đã khỏe.
8. Không giới hạn HALF_OPEN probe.
9. Dùng unbounded executor queue phía sau breaker.
10. Giữ bulkhead permit hoặc connection trong thời gian retry backoff.
11. Retry lỗi CircuitOpen/CallNotPermitted.
12. Retry non-idempotent operation với key mới.
13. Dùng CallerRunsPolicy trên event loop.
14. Để fallback gọi lại cùng dependency đang lỗi.
15. Trả default success cho giao dịch chưa được xác nhận.
16. Scale worker/connection khi downstream đã bão hòa.
17. Chỉ budget pool theo replica mà quên tổng số replica.
18. Không phân biệt breaker rejection với downstream failure.
19. Ép breaker CLOSED trong incident mà không kiểm tra capacity.
20. Không kiểm thử HALF_OPEN, cancellation và recovery burst.

## 21. Kiểm thử fault tolerance và resource isolation

Các test nên bao gồm:
- Downstream trả 5xx theo tỷ lệ tăng dần để xác nhận breaker mở đúng threshold.
- Downstream chậm nhưng không trả lỗi để kiểm tra slow-call rate.
- Connection refused, DNS failure, TLS failure và timeout.
- Lỗi validation/4xx không làm breaker mở sai.
- OPEN chặn call mới mà không tạo thêm socket/connection.
- HALF_OPEN chỉ cho số probe đã cấu hình.
- Probe fail làm breaker mở lại; probe success đủ điều kiện đóng breaker.
- Nhiều replica chuyển HALF_OPEN không tạo probe burst vượt budget.
- Bulkhead hết permit và request bị từ chối nhanh.
- Executor queue đầy không block event loop.
- Connection pool cạn và acquisition timeout hoạt động.
- Retry budget dừng đúng lúc và không retry breaker rejection.
- Cancellation trả resource sau khi operation thực sự dừng.
- Fallback cache quá tải vẫn bị giới hạn.
- Downstream phục hồi từ từ và không bị thundering herd.
- Tổng connection của nhiều replica không vượt budget downstream.

Dùng fault injection, controllable clock và test server để tạo lỗi có thể lặp lại. Đo cả request outcome lẫn tài nguyên: active thread, queue depth, connection count, pending acquire, memory và recovery time.

## 22. Quy trình xử lý khi downstream lỗi

Khi một dependency bắt đầu chậm hoặc lỗi:

1. Xác định dependency/operation nào bị ảnh hưởng.
2. Kiểm tra timeout, failure rate và slow-call rate.
3. Xem breaker đang CLOSED, OPEN hay HALF_OPEN.
4. Kiểm tra active call, in-flight request và bulkhead permits.
5. Kiểm tra connection pool active/idle/pending và acquire latency.
6. Dừng retry không cần thiết; áp dụng retry budget và idempotency.
7. Bật degraded mode/fallback nếu nghiệp vụ cho phép.
8. Giảm admission hoặc trả overload response khi capacity cạn.
9. Không tăng worker/connection nếu downstream đang bão hòa.
10. Khi dependency phục hồi, để HALF_OPEN probe có giới hạn xác nhận.
11. Theo dõi state transition, latency và resource utilization trước khi tăng traffic.
12. Sau incident, điều chỉnh threshold, timeout, pool size và alert theo dữ liệu.

Không ép breaker đóng chỉ để giảm số request bị reject. Trước khi khôi phục traffic, xác nhận dependency còn đủ capacity và caller đã giải phóng backlog cũ.

## 23. Checklist thiết kế

Trước khi đưa circuit breaker và bulkhead vào production, hãy xác nhận:

- Breaker có scope theo dependency/operation phù hợp.
- Failure predicate phân biệt lỗi downstream với lỗi caller.
- Có failure rate và slow-call rate nếu cần.
- Sliding window và minimum calls phù hợp traffic.
- OPEN duration và HALF_OPEN probe count có giới hạn.
- Probe đại diện cho đường xử lý thật nhưng không tạo side effect nguy hiểm.
- Timeout và deadline được truyền qua các tầng.
- Timeout thực sự hủy/đóng operation và cleanup resource.
- Bulkhead giới hạn concurrency theo dependency.
- Executor queue, pending acquire và connection pool đều bounded.
- Retry có idempotency, deadline, backoff, jitter và budget.
- Circuit-open rejection không bị retry.
- Fallback có capacity, freshness và failure policy riêng.
- Tenant fairness và global capacity được tính theo tổng replica.
- Metrics có state, failure/slow rate, rejection, permits, pool wait và fallback.
- Có test fault injection, half-open, recovery burst, queue saturation và resource cleanup.

Circuit breaker giúp caller ngừng tạo thêm lời gọi khi downstream đang lỗi; bulkhead giới hạn số tài nguyên một dependency có thể chiếm; timeout và deadline kết thúc những lần chờ không còn hữu ích; retry budget kiểm soát số attempt; fallback giữ trải nghiệm ở mức nghiệp vụ cho phép. Kết hợp các cơ chế này với queue bounded, connection limit và observability sẽ ngăn lỗi ở một dependency lan thành cạn thread, socket, memory và connection pool trên toàn hệ thống.

