# Ngăn lỗi một pool làm cạn toàn bộ thread hoặc heap

## Vì sao một pool lỗi có thể làm sập cả ứng dụng?

Một ứng dụng thường gọi nhiều dependency: database, HTTP service, message broker, object storage và các hệ thống nội bộ. Mỗi dependency có latency, capacity và kiểu lỗi khác nhau. Khi một dependency chậm hoặc ngừng phản hồi, request có thể giữ thread, connection, buffer và object trong lúc chờ. Nếu mọi request dùng chung executor, queue hoặc ngân sách bộ nhớ, một dependency lỗi có thể chiếm tài nguyên của toàn process.

Ví dụ: service thanh toán gọi thêm service báo cáo. Service báo cáo bị treo. Nếu cả hai luồng dùng chung một executor với queue lớn, các request báo cáo tích lũy và chiếm worker. Request thanh toán khỏe cũng không còn worker để chạy. Nếu request đang chờ giữ payload lớn, heap tiếp tục tăng dù CPU có thể thấp.

Đây là hiện tượng resource exhaustion lan truyền. Cách phòng vệ là cô lập capacity, giới hạn thời gian chờ, giới hạn số công việc đang chờ và có đường suy giảm chức năng khi dependency không khỏe.

## 1. Bulkhead và các lớp cô lập

Bulkhead là cách chia tài nguyên thành các vùng capacity độc lập. Ý tưởng bắt nguồn từ vách ngăn trên tàu: một khoang bị ngập không làm mọi khoang khác mất khả năng hoạt động.

Trong ứng dụng, bulkhead có thể áp dụng ở nhiều lớp:

| Lớp | Cách cô lập | Sự cố được hạn chế |
|---|---|---|
| Thread/executor | Executor riêng cho từng dependency hoặc workload | Một dependency chậm chiếm hết worker của workload khác |
| Queue | Queue bounded và admission riêng | Backlog của một nhóm request chiếm heap |
| Concurrency | Semaphore hoặc bulkhead giới hạn in-flight call | Quá nhiều call đồng thời tới dependency |
| Connection | Connection pool riêng hoặc quota borrower | Một dependency chiếm hết connection |
| Memory/payload | Giới hạn byte, kích thước response và số request đang giữ payload | Payload lớn làm heap cạn |
| Tenant/priority | Quota và admission theo tenant hoặc lớp dịch vụ | Một tenant hoặc workload noisy neighbor |
| Process/container | Tách process hoặc container | Sự cố native memory, GC hoặc crash vượt ranh giới JVM |

Một bulkhead chỉ bảo vệ loại tài nguyên mà nó quản lý. Executor riêng không tự tạo ra heap riêng; semaphore riêng không giới hạn memory của response; connection pool riêng không bảo vệ CPU khỏi một vòng lặp tính toán vô hạn.

### 1.1. Phân biệt isolation, timeout và fault tolerance

- Isolation giới hạn phạm vi tài nguyên mà một workload có thể chiếm.
- Timeout/deadline giới hạn thời gian một request được phép chờ hoặc thực thi.
- Fault tolerance giúp phần còn lại tiếp tục hoạt động khi một dependency lỗi, thông qua fallback, retry có kiểm soát, circuit breaker hoặc load shedding.

Ba cơ chế bổ sung cho nhau. Timeout không ngăn hàng nghìn request cùng chờ; bulkhead không làm một call bị treo tự kết thúc; fallback không an toàn nếu vẫn gọi dependency lỗi ở mỗi request.

### 1.2. Xác định failure domain

Trước khi tạo pool, xác định workload nào cần tiếp tục chạy khi workload khác bị chậm. Các nhóm thường có failure domain riêng:

- Giao dịch quan trọng và tác vụ báo cáo.
- Read path và write path.
- Call tới database và call tới HTTP dependency.
- Request interactive và batch/background job.
- Tenant lớn và tenant nhỏ.
- Tác vụ có payload lớn và tác vụ nhẹ.

Không cần tạo một pool cho mọi method. Tách theo dependency hoặc workload có SLO, capacity và hành vi lỗi khác nhau. Mỗi pool bổ sung cũng tiêu thụ thread, queue metadata, scheduler và heap; số pool phải được kiểm soát.

## 2. Cô lập thread bằng executor riêng

### 2.1. Vì sao dùng chung executor nguy hiểm?

Giả sử executor có 32 worker và phục vụ cả database, HTTP và export. Nếu 32 call HTTP đều block do upstream chậm, không còn worker cho database hoặc request nhẹ. Một dependency có thể chiếm toàn bộ worker dù bản thân dependency chỉ chiếm một phần nhỏ CPU.

Tách executor theo dependency tạo giới hạn rõ:

- HTTP catalog có worker và queue riêng.
- Database có connection pool và concurrency limit riêng.
- Export/background job có capacity thấp, không tranh worker của request interactive.

Nếu HTTP catalog bão hòa, request catalog có thể timeout hoặc bị reject trong executor của nó; worker của database vẫn có thể xử lý request khác.

### 2.2. Bounded ThreadPoolExecutor

Ví dụ một executor chuyên phục vụ call tới catalog:

    ThreadPoolExecutor catalogExecutor = new ThreadPoolExecutor(
            8,
            8,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(64),
            new ThreadPoolExecutor.AbortPolicy());

Pool này có tối đa 8 worker và 64 task chờ. Khi cả worker lẫn queue đều đầy, task mới bị reject. Giá trị chỉ mang tính minh họa; cần sizing theo latency, downstream capacity và ngân sách thread của process.

Không dùng queue vô hạn. Queue vô hạn có thể che overload trong thời gian ngắn nhưng chuyển backlog thành heap growth và latency không giới hạn.

### 2.3. Chọn rejection policy có chủ đích

| Policy | Hành vi | Lưu ý |
|---|---|---|
| AbortPolicy | Ném RejectedExecutionException | Caller có thể trả overload response hoặc fallback |
| CallerRunsPolicy | Caller tự chạy task | Có thể tạo backpressure, nhưng nguy hiểm trên event-loop/request thread |
| DiscardPolicy | Bỏ task mới | Chỉ dùng khi mất task là chấp nhận được và có metric |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit task mới | Có thể bỏ công việc quan trọng hoặc làm sai thứ tự |

Với request đồng bộ, reject rõ ràng thường dễ quan sát hơn âm thầm bỏ task. Với background task có thể mất hoặc gộp, discard có thể hợp lý nếu contract cho phép. Không dùng CallerRunsPolicy trên event loop nếu task có thể block hoặc chạy lâu.

### 2.4. Tránh dùng một executor chung cho mọi fallback

Nếu call catalog timeout rồi fallback bằng cách gọi một service khác trên cùng executor đã bão hòa, fallback cũng không chạy được. Nếu fallback chạy đồng bộ trên caller, nó có thể chiếm worker của tầng gọi.

Fallback nên có capacity và timeout riêng, hoặc trả cached/default response nhanh. Không để fallback tạo thêm chuỗi call không giới hạn tới dependency khác.

### 2.5. Giới hạn tổng thread của process

Tách executor không có nghĩa mỗi executor được cấp số worker bằng số CPU. Nếu có 6 pool và mỗi pool 32 thread, process có thể có gần 200 worker, chưa tính server, scheduler, GC, driver và thread nền.

Lập ngân sách thread tổng:

    maxApplicationWorkers =
            httpWorkers + databaseWorkers + batchWorkers + otherWorkers

Đây là tổng worker pool do ứng dụng tạo. Khi tính tổng thread của process, cộng thêm web server, scheduler, runtime, GC và thread do driver/thư viện tạo. Pool cho CPU-bound task thường không cần nhiều worker hơn số CPU hữu ích; pool cho blocking I/O có thể nhiều hơn nhưng phải bị giới hạn bởi downstream capacity và memory mỗi task.

### 2.6. Không để task phụ thuộc nhau gây starvation

Một lỗi phổ biến là task chạy trong executor A submit task con vào chính executor A rồi block chờ Future.get(). Nếu tất cả worker đều làm việc này, task con không còn worker để chạy. Đây là thread-starvation deadlock.

Tránh block chờ task con trên cùng pool hữu hạn. Dùng composition bất đồng bộ, executor riêng cho stage phụ hoặc thiết kế task để worker không phải chờ công việc đang nằm sau nó trong queue.

## 3. Cô lập concurrency bằng semaphore và bulkhead

Executor giới hạn số worker, nhưng không phải lúc nào cũng là cơ chế phù hợp để bảo vệ một dependency. Semaphore có thể giới hạn số call đang chạy bất kể call được thực thi trên platform thread hay virtual thread.

### 3.1. Giới hạn in-flight calls

Ví dụ giới hạn tối đa 20 call đồng thời tới inventory:

    Semaphore inventoryPermits = new Semaphore(20);

    InventoryResult loadInventory(Deadline deadline, String sku)
            throws InterruptedException, TimeoutException {
        long remaining = deadline.remainingNanos();
        if (remaining <= 0) {
            throw new TimeoutException("Request deadline expired");
        }
        if (!inventoryPermits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
            throw new TimeoutException("Inventory bulkhead is full");
        }
        try {
            return inventoryClient.fetch(sku, deadline);
        } finally {
            inventoryPermits.release();
        }
    }

Acquire permit trước khi gọi dependency và release trong finally. Nếu acquire timeout, không gọi dependency. Ví dụ giả định client nhận deadline hoặc timeout còn lại; không được tự reset timeout bên trong client.

### 3.2. Semaphore không giới hạn số request đang chờ

Semaphore giới hạn số operation đã acquire permit, nhưng nếu hàng chục nghìn thread cùng gọi tryAcquire với timeout dài, chúng vẫn giữ request state và có thể tiêu thụ thread hoặc memory. Kết hợp semaphore với admission control và bounded queue ở tầng trước.

Nếu không có capacity để chờ, reject nhanh. Chỉ queue những công việc có thể chờ trong giới hạn đã định và vẫn còn deadline hữu ích.

### 3.3. Permit phải đại diện capacity thật

Số permit nên dựa trên giới hạn an toàn của dependency, chẳng hạn số concurrent request mà downstream chịu được hoặc phần connection pool dành cho operation. Đừng chọn permit chỉ dựa trên số thread local.

Nếu một operation dùng nhiều connection hoặc tiêu thụ memory khác nhau, một permit đơn vị có thể không phản ánh chi phí. Có thể dùng weighted semaphore hoặc nhiều budget riêng, nhưng phải định nghĩa weight và xử lý fairness.

### 3.4. Không để permit bị rò rỉ

Chỉ release khi acquire thành công. Không release hai lần trong cả timeout callback lẫn finally. Với API async, giữ lease/token cho tới khi operation thực sự hoàn tất hoặc cancellation đã dừng việc dùng resource; future timeout ở caller không chứng minh operation đã kết thúc.

### 3.5. Cô lập theo dependency và theo operation

Một dependency có thể có nhiều operation với cost khác nhau. Ví dụ read metadata nhẹ và export report nặng cùng gọi một service. Có thể dùng bulkhead riêng theo operation hoặc weighted permits, nhưng không chia quá nhỏ đến mức khó điều phối global capacity.

Khi nhiều bulkhead cùng bảo vệ một downstream, tổng permits của chúng không được vượt giới hạn mà downstream có thể chịu. Cần một shared global cap hoặc allocator nếu các bulkhead độc lập có thể cùng tăng tới mức quá tải.

## 4. Cô lập connection pool

### 4.1. Một pool dùng chung có thể trở thành điểm nghẽn

Nếu mọi repository và dependency cùng lấy connection từ một pool, một nhóm query chậm có thể giữ hết connection. Các query nhẹ sau đó phải chờ dù database có thể vẫn xử lý được chúng.

Có thể tách pool theo database, workload hoặc lớp dịch vụ khi failure domain và SLO khác nhau. Ví dụ:

- Pool giao dịch chính phục vụ read/write interactive.
- Pool báo cáo có giới hạn nhỏ và query dài.
- Pool read replica dành cho read-only workload.
- Pool tới database phụ được tách khỏi database chính.

Không tạo pool riêng cho từng request hoặc từng tenant nếu tenant count lớn. Mỗi physical connection tiêu thụ database slot, socket, memory ở cả client lẫn server. Tổng max pool size của mọi application replica phải nằm trong giới hạn database.

### 4.2. Tách pool phải có global connection budget

Giả sử database cho ứng dụng tối đa 120 connection. Nếu service có ba pool, tổng maximum size của chúng không được tự động đặt thành 120 mỗi pool. Cần phân bổ ví dụ 70 connection cho giao dịch, 20 cho báo cáo và 10 cho background, giữ 20 cho migration, admin hoặc headroom vận hành.

Với nhiều replica, tổng connection tiềm năng bằng replica count nhân với tổng maximum size của mọi pool trên một replica. Tính cả rolling deployment, autoscaling và job worker. Nếu replica tăng gấp đôi mà pool size giữ nguyên, tổng connection tiềm năng cũng tăng gấp đôi.

### 4.3. Connection timeout và usage duration

Pool acquire timeout giới hạn thời gian chờ lấy connection. Nó không giới hạn thời gian code giữ connection sau khi lấy được. Dùng try-with-resources, transaction timeout và query timeout phù hợp; không giữ connection trong lúc gọi HTTP, xử lý file hoặc chờ user input.

Đo connection usage duration theo transaction/use case. Một pool pending cao có thể do connection bị giữ lâu, query chậm, transaction mở lâu hoặc leak; tăng pool size không giải quyết được nếu database đã hết capacity.

### 4.4. Bulkhead không thay thế connection pool sizing

Semaphore và pool có thể bảo vệ cùng dependency. Nếu semaphore cho phép 100 call đồng thời nhưng pool chỉ có 20 connection, 80 call còn lại có thể chờ trong pool. Nếu pool có 100 connection nhưng downstream chỉ chịu được 20 query đồng thời, database vẫn quá tải.

Đặt giới hạn phù hợp ở các tầng và tránh xếp nhiều hàng đợi dài nối tiếp. Một request nên bị reject hoặc timeout sớm tại lớp admission khi không còn ngân sách hữu ích.

## 5. Cô lập heap và payload

### 5.1. Heap của JVM không tự chia thành partition cứng theo executor

Executor riêng chỉ chia worker và queue. Các object của mọi executor vẫn được cấp phát trên heap chung của JVM. Nếu task của dependency lỗi giữ response lớn, buffer, retry state hoặc closure, heap toàn process vẫn có thể cạn.

Vì vậy, memory isolation trong cùng JVM thường là budget logic được thực thi bằng admission, giới hạn kích thước và accounting; nó không phải một heap vật lý riêng cho mỗi pool.

### 5.2. Giới hạn số request đang giữ payload

Một queue 100 task không đảm bảo dùng ít heap nếu mỗi task giữ payload 20 MiB. Cần giới hạn đồng thời:

- Số task đang chờ.
- Kích thước payload đầu vào và response.
- Tổng byte đang được giữ bởi request in-flight.
- Số response đang buffer để serialize hoặc retry.
- Kích thước batch và số record mỗi batch.

Ví dụ giới hạn số byte payload đang xử lý:

    if (payloadBytes > maxPayloadBytes) {
        throw new PayloadTooLargeException();
    }
    if (!payloadBudget.tryReserve(payloadBytes)) {
        throw new OverloadedException("Payload memory budget exhausted");
    }
    try {
        processPayload();
    } finally {
        payloadBudget.release(payloadBytes);
    }

Đoạn mã minh họa cần một budget coordinator thread-safe. Reservation phải atomic; release chỉ thực hiện khi reserve thành công và đúng một lần. Nếu payload được chuyển sang async task, quyền sở hữu reservation phải đi theo task cho tới khi payload không còn được dùng.

### 5.3. Dùng weighted budget thay cho count-only limit

Count limit phù hợp khi mỗi request có chi phí gần nhau. Với payload khác kích thước, tính budget theo byte ước lượng:

    MemoryBudgetUsed = sum(estimatedBytes(request))

Ước lượng nên tính cả decoded object, temporary copy, serialization buffer và overhead. Một JSON 5 MiB có thể tạo object graph lớn hơn nhiều lần sau khi parse; không dùng wire size làm retained heap size chính xác.

### 5.4. Streaming và giới hạn batch

Không đọc toàn bộ file hoặc response lớn vào byte array chỉ để chuyển tiếp. Dùng streaming với buffer có kích thước giới hạn, backpressure và close đúng lifecycle. Với database, xử lý theo page/chunk có giới hạn thay vì materialize toàn bộ result set.

Streaming không tự động bảo vệ memory nếu downstream chậm và producer vẫn buffer vô hạn. Buffer phải bounded, producer phải dừng khi consumer không theo kịp.

### 5.5. Direct memory và native memory

DirectByteBuffer, TLS buffer, compression/native library và memory-mapped file có thể tiêu thụ native memory ngoài heap. Heap budget logic không nhìn thấy toàn bộ phần này. Theo dõi direct buffer pool, BufferPoolMXBean, Native Memory Tracking khi phù hợp, container RSS và cgroup memory.

Giới hạn direct memory và số buffer đang in-flight. Giải phóng hoặc trả buffer theo ownership contract; không dựa vào GC như cơ chế timing chính xác để trả native memory.

### 5.6. Queue cũng là một phần của memory budget

Queue giữ reference tới task, payload và request context. Bounded queue nên giới hạn cả số entry lẫn tổng byte ước lượng nếu task có kích thước khác nhau. Queue capacity cần tính theo arrival rate, service time và thời gian chờ tối đa chấp nhận được, không chỉ chọn một con số lớn để giảm rejection.

## 6. Circuit breaker và load shedding

### 6.1. Circuit breaker ngăn call lặp lại tới dependency lỗi

Bulkhead giới hạn số call đang chạy hoặc đang chờ. Circuit breaker quyết định có nên bắt đầu call mới tới dependency dựa trên kết quả gần đây. Hai cơ chế bổ sung cho nhau.

Circuit breaker thường có ba trạng thái:

| Trạng thái | Hành vi |
|---|---|
| Closed | Cho call đi qua và ghi nhận success/failure |
| Open | Từ chối call ngay, không chiếm worker hoặc connection để chờ dependency |
| Half-open | Cho một số probe giới hạn thử lại để đánh giá dependency đã phục hồi chưa |

Khi tỷ lệ lỗi hoặc slow call vượt ngưỡng trong cửa sổ quan sát, breaker chuyển sang open trong một khoảng thời gian. Sau đó chuyển half-open và chỉ cho số probe nhỏ đi qua. Nếu probe thành công đủ điều kiện, breaker đóng lại; nếu thất bại, breaker mở lại.

### 6.2. Chọn failure signal phù hợp

Không phải mọi exception đều chứng minh dependency lỗi. Validation error, authorization failure hoặc lỗi nghiệp vụ thường không nên làm breaker mở. Timeout, connection reset, server error và latency vượt ngưỡng có thể là signal tùy contract.

Tách lỗi do caller khỏi lỗi do dependency. Ví dụ request bị cancel trước khi call bắt đầu không nên tính như một failure của downstream. Một response 4xx nghiệp vụ có thể là kết quả hợp lệ, không phải dependency outage.

### 6.3. Half-open phải có probe limit

Nếu breaker chuyển half-open rồi cho mọi request đang đến cùng thử lại, traffic spike có thể đánh sập dependency vừa phục hồi. Giới hạn số probe đồng thời và tổng probe trong cửa sổ. Các request còn lại fail fast hoặc dùng fallback.

### 6.4. Load shedding khi capacity không còn

Load shedding chủ động từ chối một phần tải khi hệ thống gần quá tải. Có thể từ chối ở admission layer khi:

- Executor queue đầy.
- Semaphore permit không còn trong thời gian cho phép.
- Payload budget hoặc in-flight request budget cạn.
- Connection pool pending vượt ngưỡng.
- Deadline còn lại quá ngắn để hoàn tất hữu ích.
- Dependency breaker đang open.

Ưu tiên giữ capacity cho giao dịch quan trọng hoặc request có deadline/SLO cao hơn. Background export, refresh cache và batch có thể bị hoãn, giảm tốc hoặc reject trước.

### 6.5. Không biến load shedding thành retry storm

Khi nhận overload response, client không nên lập tức retry với cùng tốc độ. Trả retry-after nếu contract hỗ trợ, dùng backoff có jitter và retry budget. Với request không idempotent, cần idempotency key trước khi cho retry.

Load shedding chỉ hiệu quả khi client và upstream tôn trọng tín hiệu từ chối. Nếu mọi client retry ngay, tải chỉ chuyển thành một đợt lớn hơn.

## 7. Fallback và degraded mode

### 7.1. Fallback phải có chi phí thấp và được giới hạn

Fallback có thể trả cached value, default có ý nghĩa, dữ liệu stale được phép hoặc một response partial. Fallback không nên thực hiện một chuỗi call đồng bộ mới qua các dependency khác mà không có ngân sách riêng.

Ví dụ:

- Catalog không phản hồi: trả dữ liệu cache còn trong freshness window nếu nghiệp vụ cho phép.
- Recommendation không khả dụng: bỏ phần recommendation và vẫn trả trang sản phẩm.
- Báo cáo nền lỗi: đánh dấu job retry sau, không giữ request interactive.
- Dependency phụ lỗi: trả response partial có trạng thái degraded rõ ràng.

Không dùng stale fallback cho authorization, quyền truy cập, số dư, thanh toán hoặc trạng thái bảo mật nếu dữ liệu cũ có thể gây sai quyết định.

### 7.2. Tránh fallback amplification

Nếu dependency A lỗi và mọi request chuyển sang dependency B, B có thể trở thành điểm lỗi tiếp theo. Fallback cũng cần concurrency cap, timeout và breaker riêng. Nếu không còn capacity, trả lỗi có kiểm soát hoặc response partial thay vì cố gọi thêm dependency.

### 7.3. Cache fallback cũng cần giới hạn

Cache dùng cho degraded mode phải có max weight/entry, TTL, invalidation và tenant scope phù hợp. Một sự cố upstream có thể làm nhiều key cùng miss và kích hoạt refresh storm. Single-flight, refresh concurrency cap và stale window có thể giảm áp lực.

### 7.4. Degraded mode phải có contract

Xác định rõ trường nào có thể thiếu, dữ liệu stale tối đa bao lâu, caller nhận status nào và hệ thống có ghi nhận degradation hay không. Không trả response có vẻ thành công nếu dữ liệu quan trọng đã bị bỏ qua mà caller không thể nhận biết.

## 8. Cô lập theo tenant, priority và workload

### 8.1. Một tenant không được chiếm toàn bộ shared capacity

Trong ứng dụng multi-tenant, một tenant có thể gửi burst request, tạo key cardinality lớn hoặc gọi operation tốn nhiều memory. Dùng quota theo tenant cho in-flight calls, payload bytes, queue entries, cache weight và rate.

Quota phải lấy tenant identity từ authenticated context. Không cho caller tự chọn tenant ID tùy ý để vượt quota hoặc dùng namespace khác.

### 8.2. Kết hợp hard quota và shared headroom

Hard quota đặt mức tối đa tenant không được vượt. Shared headroom cho phép tenant mượn phần capacity chưa dùng khi hệ thống còn dư. Khi tenant khác cần capacity, admission policy có thể thu hồi shared portion bằng eviction, từ chối admission mới hoặc giảm concurrency.

Không dành toàn bộ capacity thành reservation cứng cho tenant idle. Cũng không để shared headroom làm tenant lớn chiếm hết resource; hard cap vẫn phải được áp dụng.

### 8.3. Priority phải có giới hạn và tránh starvation

Có thể ưu tiên request interactive hoặc giao dịch quan trọng khi capacity khan hiếm. Nhưng nếu mọi request được gắn high priority, cơ chế ưu tiên mất tác dụng. Priority phải do server xác định từ policy đáng tin cậy, không lấy trực tiếp từ client.

Dùng quota tối thiểu cho workload quan trọng và giới hạn tỷ lệ capacity dành cho workload ưu tiên. Theo dõi starvation của low-priority work; có thể dùng weighted fair queueing hoặc reserved slots nếu yêu cầu vận hành cần.

### 8.4. Background work không được tranh hết request capacity

Export, cache warmup, compaction, batch import và scheduled refresh nên có executor, queue, concurrency cap và payload budget riêng. Khi request interactive tăng tải, background work có thể bị giảm tốc hoặc tạm dừng.

Không dùng cùng scheduler hoặc executor cho tác vụ bảo trì chậm và timeout task quan trọng nếu một tác vụ có thể chiếm worker trong thời gian dài.

## 9. Khi nào cần tách process hoặc container?

### 9.1. In-process bulkhead có giới hạn

Executor, semaphore và logical memory budget vẫn nằm trong một JVM. Một memory leak toàn cục, native crash, stop-the-world pause kéo dài hoặc OOM kill có thể ảnh hưởng mọi bulkhead trong process.

Nếu cần bảo vệ mạnh hơn, chạy workload rủi ro cao trong process hoặc container riêng. Ví dụ document conversion, user-supplied plugin, native image processing hoặc batch có peak memory khó dự đoán.

### 9.2. Container limit không thay thế application admission

Container memory/CPU limit là lớp bảo vệ cuối. Khi chạm giới hạn, process có thể bị throttling hoặc OOM-kill; container limit không tự phân bổ công bằng heap cho từng executor.

Ứng dụng vẫn cần đặt heap dưới container memory limit để dành chỗ cho metaspace, thread stack, direct/native memory, code cache và các vùng ngoài heap. Cần đo RSS và cgroup usage, không chỉ heap used.

### 9.3. Process isolation có chi phí

Tách process tạo boundary rõ hơn nhưng tăng chi phí IPC, serialization, deployment, health check, resource overhead và vận hành. Chọn boundary theo blast radius và mức độ rủi ro, không tách process cho mọi method nhỏ.

### 9.4. Không chia sẻ một điểm nghẽn bên ngoài

Hai process riêng vẫn có thể cùng phụ thuộc một database, broker, filesystem hoặc node mạng. Isolation trong application không làm dependency bên ngoài có thêm capacity. Phải có quota và admission ở dependency, hoặc chia workload sang instance/cluster phù hợp.

## 10. Quy trình thiết kế bulkhead

### 10.1. Bắt đầu từ dependency map

Với mỗi request path, liệt kê dependency và tài nguyên bị giữ:

| Call | Tài nguyên có thể bị giữ | Failure mode |
|---|---|---|
| HTTP catalog | Worker, socket, response buffer | Slow response, connection reset |
| Database transaction | Connection, worker, transaction state | Pool exhaustion, lock wait, slow query |
| Report export | Worker, queue entry, heap/direct buffer, file descriptor | Payload lớn, disk chậm |
| Cache refresh | Loader slot, queue, heap | Miss storm, upstream outage |

Xác định call nào có thể chạy độc lập và call nào cần capacity chung. Không đặt bulkhead chỉ dựa trên tên service; cần biết nó bảo vệ resource nào.

### 10.2. Đặt ngân sách từ ngoài vào trong

Một cách tiếp cận là:

1. Xác định container CPU/memory limit và số replica dự kiến.
2. Dành headroom cho JVM, server thread, GC, native memory và vận hành.
3. Đặt global in-flight request và payload budget.
4. Phân bổ thread/queue theo workload.
5. Phân bổ connection và downstream concurrency theo giới hạn dependency.
6. Đặt deadline, pool acquire timeout, circuit breaker và retry budget.
7. Đo dưới tải và điều chỉnh bằng dữ liệu thực tế.

Không cộng từng pool độc lập rồi mới kiểm tra tổng. Mọi pool cùng nằm trong một ngân sách process và dependency.

### 10.3. Tính capacity theo throughput và thời gian phục vụ

Định luật Little cho biết số request trung bình đang ở trong hệ thống xấp xỉ throughput nhân với thời gian lưu lại:

    InFlight ~= Throughput * AverageLatency

Ví dụ downstream xử lý 100 call/giây và latency trung bình 200 ms thì khoảng 20 call đang in-flight ở trạng thái ổn định. Đây là ước lượng để bắt đầu sizing, không phải giới hạn an toàn tự động. Cần tính burst, p95/p99, thời gian timeout, retry và headroom.

Queue chỉ hấp thụ burst ngắn. Nếu arrival rate duy trì cao hơn service rate, queue sẽ đầy; tăng queue size chỉ kéo dài thời gian trước khi reject và tăng memory/latency.

### 10.4. Ví dụ phân bổ capacity

Giả sử service có 8 CPU hữu ích và 1 GiB heap budget dành cho request-side working set sau khi trừ phần runtime. Một cấu hình minh họa:

| Workload | Worker hoặc concurrency cap | Queue/budget |
|---|---:|---|
| HTTP catalog | 8 worker | 32 task chờ |
| Database interactive | 16 concurrent operation | Connection pool share 16 |
| Report export | 2 worker | 4 job chờ, payload budget 128 MiB |
| Cache refresh | 2 worker | 8 task chờ |

Các giới hạn trên không phải công thức dùng cho production. Cần cộng worker với web server/scheduler/runtime, kiểm tra tổng connection trên mọi replica và bảo đảm tổng memory reservation không vượt heap/native budget.

### 10.5. Thứ tự kiểm tra khi một bước acquire thất bại

Nếu request cần queue slot, permit và connection, định nghĩa thứ tự acquire rõ. Khi bước sau thất bại, release reservation trước đó đúng một lần. Không giữ connection khi chờ permit; không giữ permit khi ngủ backoff; không giữ lock qua network call.

Mỗi request phải có deadline tổng. Mỗi phase nhận giá trị nhỏ hơn giữa phase cap và remaining deadline. Khi breaker open hoặc budget hết, fail fast trước khi chiếm thêm worker, connection hoặc buffer.

## 11. Metrics và chẩn đoán isolation

### 11.1. Metrics theo từng bulkhead

Theo dõi riêng từng dependency và workload:

| Metric | Ý nghĩa |
|---|---|
| Active worker / max worker | Pool còn bao nhiêu worker |
| Queue depth / capacity | Backlog và mức đầy |
| Rejected task count | Admission bị từ chối |
| Queue wait duration | Task chờ worker bao lâu |
| In-flight call count | Số call đang dùng dependency |
| Permit available / wait / timeout | Mức sử dụng concurrency budget |
| Pool active / idle / pending | Trạng thái connection pool |
| Connection usage duration | Thời gian borrower giữ connection |
| Payload bytes reserved | Tổng payload budget đang được giữ |
| Heap used / old-gen occupancy | Áp lực bộ nhớ heap |
| Direct buffer / native memory / RSS | Bộ nhớ ngoài heap và container |
| Circuit breaker state / transitions | Dependency đang closed, open hay half-open |
| Fallback / degraded response count | Mức độ service đang hoạt động suy giảm |

Gắn metric với tên dependency hoặc workload ổn định. Tránh label theo request ID, URL đầy đủ, raw SQL hoặc tenant ID không giới hạn vì cardinality có thể tự tạo áp lực lên hệ thống metrics.

### 11.2. Đọc dấu hiệu theo từng tài nguyên

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Một executor queue đầy, executor khác bình thường | Dependency riêng bị chậm | Dependency latency, worker và rejection |
| Tất cả executor queue cùng tăng | Overload toàn process hoặc downstream chung | CPU, GC, request rate và shared dependency |
| Thread count tăng nhưng CPU thấp | Nhiều thread đang block | Thread dump, lock, socket và pool wait |
| Heap tăng cùng queue depth | Task giữ payload/reference | Queue size, payload bytes và retained heap |
| Heap ổn nhưng RSS tăng | Direct/native memory hoặc memory mapping | BufferPoolMXBean, NMT, cgroup |
| Pool pending cao, active chạm max | Connection bị giữ lâu hoặc database chậm | Query duration, transaction và connection leak |
| Breaker liên tục open/half-open | Dependency chập chờn hoặc ngưỡng chưa phù hợp | Error class, slow-call rate và probe result |
| Fallback tăng và dependency phụ cũng chậm | Fallback amplification | Fallback cap, timeout và dependency graph |

### 11.3. Alert theo xu hướng và SLO

Không chỉ alert khi queue đạt 100%. Theo dõi queue wait p95/p99, rejection rate, payload budget utilization, pool pending duration và deadline exhaustion. Một queue có thể gây vi phạm SLO từ lâu trước khi đạt capacity tối đa.

Alert nên phân biệt sự cố cục bộ với sự cố toàn process. Nếu một dependency có breaker open nhưng request path quan trọng vẫn đạt SLO, đó là bằng chứng isolation đang hoạt động; vẫn cần alert về dependency outage để khôi phục dịch vụ.

## 12. Kiểm thử isolation và fault tolerance

Không chỉ kiểm thử từng pool hoạt động bình thường. Cần cố ý làm một dependency chậm, treo, trả lỗi hoặc tiêu thụ payload lớn, rồi quan sát xem failure có lan sang workload khác không.

Các scenario nên có:

1. Làm HTTP dependency chậm cho tới khi executor riêng đầy; xác nhận request mới bị reject/timeout và database executor vẫn chạy.
2. Làm database pool cạn; xác nhận pool acquire timeout không giữ worker vô hạn và HTTP dependency khác vẫn hoạt động.
3. Đẩy queue tới capacity; xác nhận queue bounded, rejection count tăng và heap không tăng không giới hạn.
4. Gửi payload vượt max bytes; xác nhận bị reject trước khi parse/materialize toàn bộ payload.
5. Tạo burst payload hợp lệ; xác nhận weighted budget không bị vượt khi nhiều request reserve đồng thời.
6. Làm downstream chậm; xác nhận semaphore cap không bị vượt và permit được release sau completion/cancel.
7. Cho một task giữ worker lâu; xác nhận background pool không chiếm worker request interactive.
8. Mở circuit breaker; xác nhận call fail fast và không chiếm worker/connection.
9. Chuyển breaker sang half-open; xác nhận chỉ số probe giới hạn được phép đi qua.
10. Làm fallback dependency chậm; xác nhận fallback cap ngăn lỗi lan sang dependency phụ.
11. Tăng replica count trong load test; xác nhận tổng potential connection vẫn dưới database budget.
12. Làm native/direct memory tăng; xác nhận alert dùng RSS/buffer metrics chứ không chỉ heap.
13. Cancel request khi call đang chạy; xác nhận underlying operation dừng hoặc được đánh dấu best-effort, resource không bị release sớm.
14. Chạy workload high/low priority đồng thời; xác nhận low-priority không bị starvation ngoài policy.
15. Tạo executor task lồng nhau; xác nhận không có thread-starvation deadlock.

### 12.1. Tiêu chí pass của một bài kiểm thử bulkhead

- Pool bị gây lỗi đạt giới hạn đã cấu hình và không tăng vô hạn.
- Rejection/timeout xảy ra trong latency budget.
- Thread, permit, connection và payload reservation được trả đúng.
- Queue depth, in-flight count và memory trở về mức bình thường sau khi tải giảm.
- Workload độc lập tiếp tục đáp ứng SLO trong giới hạn đã định.
- Breaker/fallback chuyển trạng thái theo policy và không tạo retry/fallback storm.

Kiểm thử ở cả một replica và nhiều replica. Một pool có thể an toàn trong một JVM nhưng tổng connection hoặc downstream concurrency vẫn vượt budget khi autoscaling.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Mọi dependency dùng chung executor | Một dependency block chiếm hết worker | Executor riêng theo failure domain |
| Dùng queue vô hạn | Backlog giữ heap và latency tăng | Bounded queue và admission |
| Chỉ giới hạn worker, không giới hạn in-flight call | Nhiều request vẫn chờ trong queue hoặc semaphore | Kết hợp worker, queue, permit và deadline |
| Mỗi executor được cấp nhiều thread độc lập | Tổng thread vượt ngân sách process | Lập global thread budget |
| Chỉ tách executor để bảo vệ heap | Object vẫn nằm trên heap chung | Payload byte budget và memory accounting |
| Queue bounded theo count nhưng payload không giới hạn | Ít task vẫn có thể làm heap cạn | Max payload và weighted byte budget |
| Mỗi workload tạo một connection pool lớn | Tổng connection vượt database capacity | Global connection budget qua mọi replica |
| Semaphore permit cao hơn downstream capacity | Dependency vẫn bị quá tải | Sizing theo dependency và shared cap |
| Future timeout nhưng operation vẫn chạy | Permit/connection có thể bị giữ hoặc release sai | Cancellation hook và lease ownership |
| Fallback gọi thêm dependency không giới hạn | Lỗi lan sang dependency phụ | Fallback cap, timeout và breaker |
| Half-open cho mọi request probe | Dependency vừa phục hồi bị đánh sập | Giới hạn probe concurrency |
| Retry ngay sau overload | Retry storm | Backoff, jitter và retry budget |
| Chỉ đo heap, bỏ qua RSS/direct memory | Bỏ sót native memory pressure | Theo dõi heap, direct buffer, NMT và cgroup |
| Tách process nhưng dùng chung downstream quá tải | Bottleneck bên ngoài vẫn còn | Quota/admission tại dependency |
| Priority không có fairness | Workload thấp bị starvation | Reserved capacity và fair scheduling |

## 14. Checklist review production

Trước khi đưa bulkhead vào production, xác nhận:

1. Failure domain và dependency map đã được xác định chưa?
2. Mỗi dependency/workload có executor hoặc concurrency cap phù hợp chưa?
3. Queue có bounded theo count và byte ước lượng chưa?
4. Tổng thread của mọi pool có nằm trong process budget không?
5. Connection pool size đã tính trên toàn bộ replica và rolling deployment chưa?
6. Có global connection/concurrency budget cho downstream dùng chung không?
7. Payload, response, batch và direct buffer có giới hạn không?
8. Memory accounting có atomic reservation và release-once không?
9. Mỗi phase có timeout và request có deadline tổng không?
10. Circuit breaker có phân loại failure đúng và giới hạn half-open probe không?
11. Fallback có capacity, timeout và breaker riêng không?
12. Retry có backoff, jitter, idempotency và retry budget không?
13. Tenant/priority quota có ngăn noisy neighbor và tránh starvation không?
14. Có theo dõi queue, worker, permit, connection, heap, RSS và breaker state không?
15. Đã fault-injection khi một dependency chậm/hỏng và xác nhận workload độc lập vẫn chạy chưa?
16. Có xác định khi nào cần process/container isolation không?

## Kết luận

Một dependency chậm không nên được phép chiếm hết worker, queue, connection hoặc memory của toàn ứng dụng. Dùng bulkhead theo failure domain: executor và queue riêng, semaphore/concurrency cap, connection pool có global budget, payload byte budget và quota theo tenant/workload. Mọi pool phải nằm trong ngân sách tổng của process và dependency; tách pool mà không tính tổng chỉ chuyển bottleneck sang nơi khác.

Kết hợp isolation với deadline, circuit breaker, load shedding và fallback có giới hạn. Circuit breaker ngăn call mới tới dependency lỗi; half-open chỉ cho probe có kiểm soát; fallback phải có capacity riêng và không tạo amplification. Theo dõi queue, worker, permit, connection, heap, native memory và trạng thái breaker để nhận ra sự cố cục bộ trước khi nó lan rộng.

In-process bulkhead không thể bảo vệ khỏi OOM toàn JVM, native crash hoặc container kill. Với workload có rủi ro lớn, cân nhắc process/container riêng và vẫn giới hạn dependency dùng chung bên ngoài. Kiểm thử bằng cách cố ý làm một pool chậm hoặc cạn; tiêu chí thành công là pool đó bị giới hạn, resource được trả đúng và workload độc lập tiếp tục đáp ứng SLO.
