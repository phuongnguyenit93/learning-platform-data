# Semaphore và admission control trước tài nguyên khan hiếm

## 1. Vì sao virtual threads vẫn cần giới hạn tài nguyên?

Virtual threads giúp ứng dụng Java xử lý nhiều tác vụ đồng thời với chi phí thread thấp hơn so với việc tạo một platform thread cho mỗi tác vụ. Khi một virtual thread chờ I/O hoặc một thao tác có thể park, JVM có thể tạm unmount nó khỏi carrier thread để carrier phục vụ tác vụ khác.

Điều đó cải thiện khả năng mở rộng của tầng chờ, nhưng không làm tăng capacity của tài nguyên phía sau. Database vẫn chỉ có số connection hữu hạn; dịch vụ HTTP vẫn có giới hạn request đồng thời; CPU vẫn có số core và quota; file descriptor, socket, buffer và native context vẫn có ngân sách cụ thể.

Nếu một ứng dụng tạo hàng chục nghìn virtual threads và tất cả cùng gọi database, hệ thống có thể tạo một lượng lớn yêu cầu đang chờ connection hoặc làm database quá tải. Chi phí tạo thread thấp không có nghĩa chi phí của công việc và trạng thái đang chờ bằng không.

Semaphore và admission control giúp kiểm soát số tác vụ được phép đi vào vùng sử dụng tài nguyên khan hiếm. Thay vì để mọi tác vụ cùng tranh connection, ứng dụng cấp một số permit hữu hạn; tác vụ chỉ được tiếp tục khi có permit.

Trong module RUNTIME_RESOURCE_MANAGEMENT, giới hạn này cần được tính cùng CPU, heap, off-heap, thread, socket, connection pool và bộ đệm. Bài này giải thích cách dùng Semaphore làm cổng admission, cách chọn số permit, xử lý chờ và từ chối, cùng cách kết hợp với virtual threads.

## 2. Admission control là gì?

Admission control là cơ chế quyết định một yêu cầu có được phép bắt đầu sử dụng tài nguyên tại thời điểm hiện tại hay không. Quyết định có thể dựa trên số slot còn trống, tải hiện tại, quota, deadline hoặc chính sách ưu tiên.

Một luồng xử lý điển hình:

    Request đến
        |
        v
    Kiểm tra deadline và chính sách tải
        |
        v
    Xin admission permit
        |
        +---- Không có permit trong thời hạn
        |          |
        |          v
        |       Từ chối / trả lỗi bận / thử lại sau
        |
        v
    Lấy tài nguyên khan hiếm
        |
        v
    Thực hiện công việc
        |
        v
    Trả tài nguyên
        |
        v
    Trả permit

Admission control nên được thực hiện trước khi lấy tài nguyên khan hiếm. Nếu ứng dụng lấy connection trước rồi mới chờ semaphore, connection đã bị giữ trong lúc chưa làm việc; mục tiêu bảo vệ pool bị mất.

### 2.1. Những loại giới hạn cần phân biệt

| Cơ chế | Giới hạn điều gì? | Ví dụ |
|---|---|---|
| Admission control | Số tác vụ được phép bắt đầu hoặc đi vào vùng xử lý | Chỉ 24 query cùng lúc |
| Concurrency limit | Số thao tác đang diễn ra đồng thời | Tối đa 12 cuộc gọi tới API đối tác |
| Rate limit | Số yêu cầu trong một đơn vị thời gian | 100 request mỗi giây |
| Bounded queue | Số công việc được phép chờ | Tối đa 200 task đang đợi |
| Backpressure | Điều chỉnh tốc độ upstream theo khả năng downstream | Producer giảm tốc khi consumer chậm |
| Circuit breaker | Tạm ngừng gọi dependency khi lỗi kéo dài | Mở mạch khi tỷ lệ lỗi vượt ngưỡng |

Semaphore chủ yếu giới hạn số permit đang được giữ, tức số thao tác đồng thời trong vùng được bảo vệ. Nó không tự giới hạn request mỗi giây. Một thao tác rất ngắn có thể lấy và trả permit hàng nghìn lần mỗi giây dù số permit chỉ là 10.

Nếu cần cả giới hạn concurrency và giới hạn tốc độ, kết hợp semaphore với rate limiter hoặc token bucket.

## 3. Semaphore hoạt động như thế nào?

Semaphore quản lý một số permit. Khi gọi acquire(), tác vụ lấy permit nếu còn; nếu không, nó chờ tới khi một tác vụ khác release(). Khi công việc hoàn tất, owner trả permit bằng release().

Ví dụ:

    Semaphore slots = new Semaphore(10);

    slots.acquire();
    try {
        callRemoteService();
    } finally {
        slots.release();
    }

Với 10 permit, tối đa 10 thao tác được phép ở trong vùng được bảo vệ cùng một thời điểm. Tác vụ thứ 11 phải chờ hoặc bị từ chối tùy cách gọi API.

### 3.1. Các API thường dùng

- acquire(): chờ tới khi lấy được permit hoặc thread bị interrupt.
- acquire(n): lấy nhiều permit cùng lúc.
- tryAcquire(): thử lấy ngay, không chờ.
- tryAcquire(timeout, unit): chờ có giới hạn thời gian.
- release(): trả một permit.
- release(n): trả nhiều permit.
- availablePermits(): đọc số permit hiện còn tại thời điểm gọi.

availablePermits() là snapshot tại một thời điểm; giá trị có thể thay đổi ngay sau khi đọc. Không dùng nó như một bước kiểm tra rồi mới quyết định gọi resource, vì giữa hai thao tác có thể có thread khác lấy permit. Hãy dùng acquire hoặc tryAcquire để thao tác lấy permit một cách nguyên tử.

### 3.2. Permit không gắn ownership với thread

Semaphore không kiểm tra thread nào đã acquire permit. Bất kỳ thread nào cũng có thể gọi release(). Điều này hữu ích khi một tác vụ được acquire ở thread này rồi hoàn tất ở thread khác, nhưng cũng khiến lỗi release thừa khó phát hiện.

Nếu release nhiều hơn số lần acquire, số permit có thể lớn hơn giới hạn ban đầu và admission control không còn tác dụng. Nếu quên release, permit bị rò rỉ và hệ thống dần từ chối mọi yêu cầu dù tài nguyên đã được trả.

Vì vậy, code phải ghi nhận rõ permit đã được lấy thành công hay chưa và chỉ release đúng một lần cho mỗi permit đã acquire.

## 4. Chọn acquire, tryAcquire hay tryAcquire có timeout

Không phải request nào cũng nên chờ vô hạn.

### 4.1. acquire(): chờ tới khi có permit

acquire() phù hợp khi chờ là một phần hợp lệ của luồng xử lý và caller có thể chờ đủ lâu. Với virtual thread, thao tác park khi chờ semaphore thường không chiếm một carrier thread trong toàn bộ thời gian chờ.

Tuy nhiên, chờ vô hạn vẫn giữ request context, stack/continuation, object và trạng thái nghiệp vụ. Nếu số request chờ tăng liên tục, heap và latency vẫn có thể tăng. Cần có giới hạn số waiter hoặc deadline ở tầng request.

### 4.2. tryAcquire(): từ chối ngay khi đã đầy

tryAcquire() phù hợp với tải mà caller có thể thử lại sau, hoặc khi không muốn tạo hàng đợi:

    if (!slots.tryAcquire()) {
        throw new ServiceBusyException();
    }

    try {
        performWork();
    } finally {
        slots.release();
    }

Từ chối sớm giúp bảo vệ dependency và giữ latency có giới hạn. API có thể trả HTTP 429 khi áp dụng quota người gọi hoặc 503 khi service tạm thời không đủ capacity; mã trả về cụ thể cần theo hợp đồng API.

### 4.3. tryAcquire(timeout): chờ có giới hạn

Một ví dụ cho database:

    private final Semaphore querySlots = new Semaphore(24, true);

    Result query(Query request) throws InterruptedException {
        if (!querySlots.tryAcquire(150, TimeUnit.MILLISECONDS)) {
            throw new ServiceBusyException();
        }

        try {
            try (Connection connection = dataSource.getConnection()) {
                return executeQuery(connection, request);
            }
        } finally {
            querySlots.release();
        }
    }

Trong ví dụ, tác vụ chờ tối đa 150 ms để có permit. Nếu không có permit, nó bị từ chối trước khi lấy connection. Connection được đóng trước khi permit được trả vì khối try-with-resources nằm bên trong vùng try được bảo vệ.

Số permit cần tương thích với số connection pool thực sự có thể cấp cho workload này. Nếu pool chỉ dành 20 connection cho query nhưng semaphore có 50 permit, 30 tác vụ có thể lấy permit rồi tiếp tục xếp hàng trong pool. Khi đó semaphore không còn kiểm soát điểm nghẽn thật sự.

### 4.4. Gắn timeout với deadline tổng

Timeout chờ permit cần nằm trong deadline tổng của request. Nếu request còn 100 ms nhưng semaphore chờ 150 ms, sau khi có permit tác vụ có thể không còn thời gian để gọi dependency.

Trước khi chờ, tính thời gian còn lại từ deadline. Dùng giá trị nhỏ hơn giữa admission wait budget và thời gian request còn lại. Sau khi có permit, truyền phần deadline còn lại xuống pool, database hoặc HTTP client.

Không đặt từng timeout độc lập mà tổng thời gian có thể vượt SLA của request.

## 5. Đặt semaphore đúng vị trí: trước tài nguyên khan hiếm

Semaphore bảo vệ một vùng code. Vị trí acquire/release quyết định tài nguyên nào thực sự được giới hạn.

### 5.1. Database connection

Nếu mục tiêu là giới hạn số query đồng thời, lấy permit trước khi gọi dataSource.getConnection(). Giữ permit trong suốt thời gian connection được mượn và trả connection trước khi release permit.

Không giữ permit lâu hơn cần thiết, ví dụ sau khi connection đã đóng mà vẫn chờ serialize response hoặc gọi HTTP service. Điều đó làm giảm capacity mà không bảo vệ thêm database.

### 5.2. HTTP dependency

Dùng semaphore riêng cho từng dependency nếu mỗi dịch vụ có capacity và SLA khác nhau:

    private final Semaphore paymentSlots = new Semaphore(20);
    private final Semaphore catalogSlots = new Semaphore(60);

    PaymentResult charge(PaymentRequest request) throws InterruptedException {
        if (!paymentSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new DependencyBusyException();
        }
        try {
            return paymentClient.charge(request);
        } finally {
            paymentSlots.release();
        }
    }

Nếu payment service chỉ chịu được 20 request đồng thời, giới hạn của catalog không nên làm giảm capacity payment và ngược lại. Đây là một dạng bulkhead: lỗi hoặc quá tải ở một dependency ít lan sang đường xử lý khác.

### 5.3. CPU-intensive hoặc native operation

CPU có số core và quota hữu hạn. Semaphore có thể giới hạn số tác vụ đồng thời đi vào đoạn tính toán nặng hoặc gọi native library có giới hạn context.

Tuy nhiên, với CPU-bound work, bounded executor thường phù hợp hơn nếu cần điều khiển cả số worker và hàng đợi. Semaphore chỉ giới hạn vùng critical; nó không tạo worker pool hay quản lý queue.

Với native library, permit có thể đại diện số native context, GPU session, encoder instance hoặc operation đồng thời. Giữ permit tới khi native operation thực sự kết thúc và mọi buffer/handle được trả.

### 5.4. Buffer pool và tài nguyên có số lượng cố định

Semaphore có thể mô hình hóa số buffer hoặc handle có thể mượn. Nhưng nếu pool đã cung cấp API acquire/release có giới hạn, không nên tạo thêm semaphore bên ngoài mà không hiểu semantics của pool. Hai hàng đợi chồng lên nhau có thể tăng latency và làm khó xác định nơi đang chờ.

Ưu tiên dùng cơ chế giới hạn sẵn có của pool; thêm semaphore khi cần một admission budget cao hơn hoặc muốn tách quota nghiệp vụ khỏi capacity kỹ thuật của pool.

## 6. Virtual threads và Semaphore

Virtual threads cho phép mô hình thread-per-task trở nên thực tế hơn cho nhiều workload I/O-bound. Thay vì tái sử dụng một pool platform thread nhỏ cho mọi request, ứng dụng có thể tạo một virtual thread cho mỗi tác vụ:

    try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
        executor.submit(() -> handleRequest(request));
    }

Executor này tạo virtual thread cho từng task được submit; nó không phải bounded thread pool. Vì vậy, việc dùng virtual thread-per-task không tự giới hạn số task được nhận.

### 6.1. Dùng semaphore để giới hạn dependency

Một mẫu phổ biến là để mỗi virtual thread xử lý một request nhưng chỉ cho một số lượng giới hạn đi vào database hoặc API:

    private final Semaphore databaseSlots = new Semaphore(30, true);

    Result loadData(Request request) throws InterruptedException {
        if (!databaseSlots.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new ServiceBusyException();
        }

        try {
            return repository.load(request.id());
        } finally {
            databaseSlots.release();
        }
    }

Các virtual thread không lấy được permit có thể park trong lúc chờ. Tuy nhiên, số waiter vẫn cần được kiểm soát. Nếu 100.000 request cùng chờ semaphore, ứng dụng vẫn phải giữ trạng thái request, deadline, context và dữ liệu liên quan cho số lượng lớn tác vụ.

Do đó, nên đặt admission gate sớm ở ingress, giới hạn thời gian chờ và từ chối hoặc backpressure khi backlog vượt ngân sách.

### 6.2. Không dùng platform thread pool chỉ để giới hạn virtual threads

Một cách thường thấy là tạo fixed thread pool nhỏ rồi submit virtual-thread task vào đó. Cách này có thể vô tình biến pool thành hàng đợi chờ platform thread và làm mất lợi ích thread-per-task.

Hãy tách hai quyết định:

- Dùng virtual thread để biểu diễn tác vụ có thể chờ.
- Dùng semaphore, bounded queue, rate limiter hoặc admission controller để giới hạn tài nguyên.

Nếu công việc CPU-bound, vẫn cần giới hạn mức song song theo CPU capacity. Virtual thread không làm một phép tính CPU chạy nhanh hơn.

### 6.3. Chờ semaphore không phải lúc nào cũng miễn phí

Virtual thread có chi phí thấp hơn platform thread, nhưng vẫn có stack/continuation, object context, deadline và dữ liệu request. Nhiều waiter có thể tạo heap pressure và GC work.

Ngoài ra, native call hoặc vùng code có thể pin virtual thread tùy API/JDK; khi pin, carrier thread có thể bị giữ trong thời gian chờ. Hãy dùng JFR và công cụ runtime của JDK mục tiêu để kiểm tra pinning thay vì giả định mọi blocking call đều unmount.

## 7. Tính số permit theo capacity thực tế

Không chọn permit bằng cảm tính hoặc chỉ dựa trên số virtual threads.

### 7.1. Bắt đầu từ capacity của dependency

Giả sử database có giới hạn tổng 120 connection cho tất cả ứng dụng. Dành 30 connection cho service khác, migration, admin và headroom. Service hiện tại có 3 replica. Một ngân sách ban đầu có thể là:

    Available for this service = 120 - 30 = 90
    Per-replica budget = 90 / 3 = 30 permits

Con số này chỉ hợp lý nếu tải được phân bổ tương đối đều và các client khác không dùng chung ngân sách theo cách khác. Nếu autoscaling tăng lên 6 replica mà mỗi replica vẫn có 30 permit, tổng concurrency có thể tăng lên 180 và vượt capacity. Phải tính theo số replica tối đa hoặc có cơ chế quota toàn cục.

### 7.2. Dùng latency và throughput để kiểm tra

Một phép ước lượng theo Little’s Law:

    Concurrent operations ≈ arrival rate × average service time

Nếu dependency nhận 200 request/giây và thời gian xử lý trung bình là 100 ms, số request đang xử lý trung bình xấp xỉ 20. Permit có thể cao hơn mức trung bình để hấp thụ biến động, nhưng cần kiểm tra p95/p99, capacity của dependency và headroom.

Không dùng công thức này như giới hạn an toàn tuyệt đối. Khi dependency tiến gần saturation, service time tăng; concurrency tăng thêm có thể làm latency và queueing tăng rất nhanh.

### 7.3. Dành headroom

Không phân bổ toàn bộ capacity cho một đường nghiệp vụ. Có thể cần giữ slot cho:

- Health check và readiness.
- Giao dịch ưu tiên cao.
- Cleanup hoặc tác vụ vận hành.
- Request phục hồi sau sự cố.
- Công việc quản trị hoặc migration.

Có thể dùng semaphore riêng cho từng workload class hoặc một admission controller có quota ưu tiên. Cần tránh để tác vụ nền chiếm hết permit khiến request tương tác không còn capacity.

### 7.4. Điều chỉnh theo autoscaling

Khi số replica thay đổi, tổng permit của hệ thống thay đổi nếu mỗi process dùng một giới hạn cục bộ cố định.

Các lựa chọn:

- Đặt permit mỗi replica theo số replica tối đa.
- Cập nhật cấu hình theo replica count và quota được phân bổ.
- Dùng distributed semaphore hoặc lease ở tầng dùng chung khi cần giới hạn toàn hệ thống.
- Chia capacity theo shard/partition để mỗi replica có quota rõ.
- Đặt giới hạn phía dependency như lớp bảo vệ cuối.

Distributed semaphore cần xử lý lease hết hạn, process chết, network partition và permit bị giữ quá lâu. Không nên tự xây cơ chế phân tán nếu database/proxy/gateway đã cung cấp quota phù hợp.

## 8. Fairness và thứ tự chờ

Semaphore có thể được tạo ở chế độ fair hoặc non-fair:

    Semaphore fairSlots = new Semaphore(20, true);
    Semaphore throughputSlots = new Semaphore(20, false);

Fair semaphore ưu tiên các thread đang chờ lâu hơn theo thứ tự hàng đợi tại điểm đồng bộ. Nó có thể giảm starvation nhưng có overhead và giảm throughput trong một số workload.

Non-fair semaphore thường có throughput tốt hơn vì thread mới có thể lấy permit ngay khi permit được trả, nhưng một số waiter có thể chờ lâu hơn trong điều kiện cạnh tranh.

Một chi tiết API quan trọng: tryAcquire() không tham số không tuân theo fairness policy và có thể lấy permit trước waiter đã xếp hàng. Nếu cần hành vi tôn trọng fairness, dùng tryAcquire(timeout, unit) hoặc acquire().

Fairness của semaphore không đồng nghĩa fairness theo user hoặc tenant. Nếu cần quota theo tenant, hãy thiết kế thêm admission policy theo tenant thay vì kỳ vọng thứ tự thread giải quyết được fairness nghiệp vụ.

## 9. Admission theo tenant, endpoint và mức ưu tiên

Một hệ thống nhiều tenant có thể bị một tenant tải cao chiếm toàn bộ permit. Một semaphore toàn cục bảo vệ dependency nhưng không đảm bảo phân phối capacity công bằng.

Có thể kết hợp:

- Global semaphore: giới hạn tổng concurrency.
- Per-tenant semaphore: giới hạn một tenant.
- Per-endpoint semaphore: cô lập các API có chi phí khác nhau.
- Priority admission: dành capacity cho request quan trọng.
- Rate limit: giới hạn tốc độ gửi request của từng tenant.

Nếu acquire nhiều semaphore cho một tác vụ, cần quy định thứ tự nhất quán và có timeout để tránh giữ permit ở tầng này trong khi chờ permit ở tầng khác quá lâu. Một admission controller tập trung có thể phù hợp hơn khi chính sách nhiều chiều phức tạp.

Không tạo một semaphore cho mỗi user không giới hạn nếu số user có thể tăng lớn; bản thân registry semaphore cũng tiêu tốn heap. Dùng cấu trúc có eviction hoặc quota theo tenant/shard.

## 10. Permit lifecycle: acquire và release chính xác

Permit cần được release ở mọi đường chạy sau khi acquire thành công, kể cả exception, timeout và cancellation.

Mẫu an toàn:

    boolean acquired = false;
    try {
        acquired = slots.tryAcquire(100, TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new ServiceBusyException();
        }

        performOperation();
    } finally {
        if (acquired) {
            slots.release();
        }
    }

Không đặt release trong nhánh success duy nhất. Nếu operation ném exception, permit vẫn phải được trả.

### 10.1. Tránh release khi chưa acquire

Nếu tryAcquire trả false mà code vẫn release trong finally, số permit sẽ tăng vượt mức ban đầu. Vì vậy, theo dõi trạng thái acquired hoặc dùng một abstraction lease để chỉ release khi đã lấy thành công.

### 10.2. Đóng resource trước khi trả permit

Nếu permit bảo vệ connection, buffer hoặc native handle, hãy trả resource về pool hoặc đóng nó trước khi release permit. Nếu release trước, tác vụ mới có thể được nhận vào trong khi resource cũ vẫn chưa thực sự được trả.

Ví dụ đúng với connection:

    if (!slots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceBusyException();
    }

    try {
        try (Connection connection = dataSource.getConnection()) {
            execute(connection);
        }
    } finally {
        slots.release();
    }

### 10.3. Permit chuyển qua thread khác

Semaphore cho phép một thread acquire và thread khác release. Điều này hữu ích với callback hoặc async operation, nhưng ownership phải được chuyển giao rõ ràng.

Nếu callback có thể không bao giờ được gọi, permit có thể bị rò rỉ. Nếu cả timeout handler và callback cùng release, permit có thể bị trả hai lần. Dùng trạng thái atomic hoặc một lease object idempotent để bảo đảm release đúng một lần.

### 10.4. Permit nhiều đơn vị

Semaphore hỗ trợ acquire(n) và release(n). Cách này hữu ích khi một operation tiêu thụ nhiều đơn vị tài nguyên, ví dụ batch lớn cần nhiều buffer slot.

Cần kiểm tra n dương, không vượt ngân sách và trả đúng số permit đã lấy. Không release theo số lượng ước tính sau khi operation kết thúc nếu số đã acquire khác đi.

## 11. Timeout, cancellation và permit leak

Admission wait và operation timeout là hai giai đoạn khác nhau:

1. Admission timeout: thời gian tối đa chờ permit.
2. Resource acquisition timeout: thời gian tối đa lấy connection/buffer/handle.
3. Operation timeout: thời gian tối đa thực hiện công việc.
4. Cleanup timeout: thời gian tối đa đóng hoặc trả resource.

Cần phân bổ các khoảng này trong một deadline tổng. Nếu mỗi giai đoạn được phép dùng timeout đầy đủ riêng, tổng latency có thể vượt SLA.

Khi caller timeout sau khi đã acquire permit, không được release permit ngay nếu operation vẫn đang sử dụng resource. Chỉ release khi operation đã dừng và resource đã được trả. Nếu native operation không thể cancel, cần tiếp tục giữ permit cho tới khi nó thực sự kết thúc hoặc isolate operation theo một cơ chế khác.

Nếu task bị cancel trước khi bắt đầu operation, release permit ngay khi xác nhận operation chưa chạy. Với async workflow, cần một owner duy nhất chịu trách nhiệm kết thúc lease.

## 12. Backpressure, queue và từ chối tải

Admission control chỉ hữu ích khi có chính sách rõ cho yêu cầu không được nhận.

### 12.1. Bounded waiting

Có thể cho phép một số lượng waiter hữu hạn hoặc một thời gian chờ tối đa. Semaphore tự nó không giới hạn số thread đang chờ acquire; với virtual threads, số waiter có thể rất lớn.

Hãy kết hợp với giới hạn request đang tồn tại, bounded ingress queue hoặc timeout. Khi backlog đầy, từ chối sớm để không giữ vô hạn request context và payload.

### 12.2. Shed load

Load shedding từ chối công việc không thể hoàn thành trong ngân sách thời gian hoặc tài nguyên hiện tại. Phản hồi cần có semantics rõ để client có thể xử lý, ví dụ 429, 503 hoặc domain-specific retryable error.

Nếu client retry ngay lập tức và đồng loạt, hệ thống có thể tạo retry storm. Trả Retry-After hoặc hướng dẫn backoff có jitter khi phù hợp.

### 12.3. Backpressure cho producer

Nếu producer nội bộ có thể điều chỉnh tốc độ, hãy giảm tốc hoặc tạm dừng phát task khi downstream hết permit. Với message broker, có thể giảm consumer concurrency, pause partition hoặc chỉ acknowledge sau khi xử lý theo semantics hệ thống.

Không nên nhận toàn bộ message vào heap rồi để mỗi message chờ semaphore. Điều đó chỉ chuyển queue từ broker vào memory của ứng dụng.

### 12.4. Retry không thay thế admission control

Retry chỉ thử lại công việc đã thất bại hoặc bị từ chối. Nếu mọi client retry không giới hạn, tải có thể tăng đúng lúc dependency yếu nhất. Retry cần số lần tối đa, backoff, jitter, deadline và retry budget.

Admission control quyết định có nhận thêm công việc hay không; retry policy quyết định khi nào thử lại một công việc đã thất bại. Hai cơ chế cần phối hợp.

## 13. Bulkhead và cô lập dependency

Bulkhead chia hệ thống thành các vùng capacity độc lập để sự cố ở một vùng không chiếm toàn bộ tài nguyên.

Ví dụ:

| Vùng | Permit | Mục đích |
|---|---:|---|
| Database read | 30 | Giới hạn truy vấn đọc |
| Database write | 12 | Dành capacity cho cập nhật |
| Payment API | 10 | Cô lập dependency thanh toán |
| Catalog API | 40 | Cho phép tải đọc lớn hơn |
| Native image processing | 4 | Giới hạn native context tốn bộ nhớ |

Các con số chỉ minh họa. Tổng permit và số replica phải được đối chiếu với capacity thật.

Không dùng một semaphore toàn cục cho tất cả dependency nếu một dịch vụ chậm có thể giữ hết permit và chặn cả công việc không liên quan. Ngược lại, quá nhiều semaphore có thể làm chính sách khó hiểu và tạo nhiều tầng chờ. Chọn ranh giới theo tài nguyên và failure domain.

## 14. Quan sát admission control

Để biết giới hạn có hoạt động tốt không, theo dõi:

- Permit được cấu hình ban đầu.
- Permit hiện khả dụng.
- Số thao tác đang giữ permit.
- Thời gian chờ admission p50/p95/p99.
- Số lần acquire timeout hoặc bị từ chối.
- Thời gian giữ permit.
- Tỷ lệ utilization theo thời gian.
- Số waiter và độ tuổi waiter nếu có thể đo.
- Dependency latency, error rate và saturation.
- Số task bị cancel khi đang chờ hoặc đang chạy.

availablePermits() là số liệu tức thời và không đủ để suy ra chính xác số waiter. Hãy instrument acquire wait, hold duration, success, rejection và timeout tại wrapper của semaphore.

### 14.1. Dấu hiệu permit quá thấp

- Tỷ lệ từ chối cao dù dependency còn capacity.
- Admission wait tăng trong khi dependency latency vẫn thấp.
- Permit gần như luôn hết nhưng throughput không cải thiện khi tăng nhẹ giới hạn.

Cần kiểm tra giới hạn có thấp hơn pool capacity hoặc quota thực tế quá nhiều không. Tăng permit từ từ và quan sát dependency.

### 14.2. Dấu hiệu permit quá cao

- Dependency latency và error rate tăng khi permit được dùng hết.
- Connection pool pending hoặc database active session sát giới hạn.
- HTTP 429/503 từ downstream tăng.
- CPU, memory hoặc native context tăng mạnh theo concurrency.
- Throughput không tăng nhưng p95/p99 latency tăng.

Giảm permit hoặc tăng capacity của dependency sau khi xác minh giới hạn thực tế. Không tăng concurrency chỉ vì virtual threads còn có thể được tạo.

### 14.3. Phân biệt admission wait với pool wait

Đo riêng thời gian chờ semaphore và thời gian chờ connection pool. Nếu admission wait cao nhưng pool wait gần bằng không, semaphore đang là cổng giới hạn. Nếu semaphore đã cấp permit mà pool wait vẫn cao, permit budget có thể lớn hơn capacity pool hoặc có client khác cùng dùng pool.

Đo riêng từng tầng giúp xác định nơi cần điều chỉnh.

## 15. Ví dụ tổng hợp: virtual threads gọi database có giới hạn

Ví dụ sau dùng virtual thread-per-task và một semaphore để giới hạn số query đồng thời:

    public final class QueryService {
        private final Semaphore querySlots = new Semaphore(24, true);
        private final DataSource dataSource;

        public QueryService(DataSource dataSource) {
            this.dataSource = dataSource;
        }

        public Result query(QueryRequest request, long remainingMillis)
                throws InterruptedException {
            long waitMillis = Math.min(100, remainingMillis);

            if (waitMillis <= 0 ||
                    !querySlots.tryAcquire(waitMillis, TimeUnit.MILLISECONDS)) {
                throw new ServiceBusyException();
            }

            try {
                try (Connection connection = dataSource.getConnection()) {
                    return executeQuery(connection, request);
                }
            } finally {
                querySlots.release();
            }
        }
    }

    try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
        for (QueryRequest request : requests) {
            executor.submit(() -> queryService.query(request, 500));
        }
    }

Ví dụ này minh họa cách giới hạn query đang chạy. Trong production, requests phải đến từ ingress hoặc queue đã có giới hạn; không tạo một danh sách vô hạn rồi submit toàn bộ. Deadline cần được truyền thực tế theo request thay vì dùng hằng số minh họa.

Nếu connection pool có capacity nhỏ hơn 24 cho workload này, giảm semaphore tương ứng hoặc điều chỉnh pool sau khi đánh giá database. Nếu nhiều replica cùng truy cập một database, tính tổng permit trên toàn bộ replica.

## 16. Những lỗi thường gặp

1. Cho rằng virtual threads làm database hoặc HTTP service có capacity vô hạn.
2. Dùng semaphore sau khi đã lấy connection hoặc buffer, khiến resource bị giữ trong lúc chờ.
3. Dùng availablePermits() để kiểm tra rồi mới acquire, tạo race.
4. Quên release khi operation ném exception.
5. Release khi chưa acquire hoặc release hai lần, làm permit vượt giới hạn.
6. Release permit trước khi connection/buffer/native handle được trả.
7. Chờ acquire vô hạn mà không có deadline hoặc giới hạn waiter.
8. Dùng semaphore như rate limiter dù nó chỉ giới hạn concurrency.
9. Đặt permit lớn hơn capacity pool hoặc dependency.
10. Đặt permit theo từng replica mà không tính tổng khi autoscaling.
11. Giữ một permit trong lúc chờ tài nguyên khác không liên quan, gây giảm capacity hoặc deadlock.
12. Dùng một semaphore toàn cục cho nhiều dependency khác nhau, khiến một vùng nghẽn ảnh hưởng toàn hệ thống.
13. Tạo semaphore cho từng user không giới hạn, làm registry tăng không kiểm soát.
14. Giả định cancel request sẽ tự dừng native operation và cho phép release ngay.
15. Nhận quá nhiều virtual-thread tasks rồi để tất cả park chờ permit, tạo backlog trong heap.
16. Không đo admission wait riêng với pool wait và dependency latency.

## 17. Quy trình thiết kế và review

Khi thêm admission control trước một tài nguyên, hãy thực hiện:

1. Xác định tài nguyên khan hiếm và owner của nó.
2. Đo capacity thực tế của dependency hoặc pool.
3. Trừ phần headroom cho workload khác và tác vụ vận hành.
4. Tính permit theo số replica tối đa hoặc quota toàn cục.
5. Đặt acquire trước khi lấy tài nguyên.
6. Chọn acquire, tryAcquire hoặc timeout theo SLA.
7. Truyền deadline còn lại xuống các tầng sau.
8. Giữ permit trong toàn bộ thời gian resource đang được sử dụng.
9. Đóng/trả resource trước khi release permit.
10. Bảo đảm release đúng một lần trên mọi đường chạy.
11. Quy định fairness, tenant quota và priority nếu cần.
12. Quy định reject, bounded queue, backpressure hoặc load shedding khi hết permit.
13. Tách semaphore theo dependency/failure domain.
14. Với virtual threads, giới hạn cả số waiter và lượng request được nhận.
15. Đo wait time, hold time, saturation, timeout và rejection.
16. Kiểm thử overload, cancellation, timeout, exception, autoscaling và dependency degradation.

Semaphore cung cấp một cơ chế đơn giản để giới hạn số công việc cùng sử dụng tài nguyên khan hiếm. Admission control quyết định yêu cầu nào được đi tiếp, chờ bao lâu và khi nào cần từ chối. Khi kết hợp đúng với virtual threads, bounded waiting, deadline và ngân sách toàn hệ thống, ứng dụng có thể phục vụ nhiều tác vụ đồng thời mà không đẩy database, HTTP dependency, CPU hoặc native resource vượt capacity.

