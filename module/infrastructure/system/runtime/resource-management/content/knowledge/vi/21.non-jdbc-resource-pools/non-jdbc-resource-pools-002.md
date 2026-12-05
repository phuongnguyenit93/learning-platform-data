# Xác định khi nào cần pooling cho tài nguyên tạo lập tốn kém

Pooling là kỹ thuật tạo trước hoặc giữ lại một số instance của tài nguyên, sau đó cho nhiều tác vụ mượn dùng và trả lại thay vì tạo mới rồi hủy sau mỗi lần sử dụng. Kỹ thuật này có thể giảm chi phí khởi tạo, handshake, cấp phát native memory hoặc thiết lập trạng thái đắt tiền. Pool cũng có thể giới hạn số tài nguyên đồng thời để bảo vệ dependency.

Tuy nhiên, không phải tài nguyên đắt tiền nào cũng nên đưa vào pool. Pool chỉ có lợi khi tài nguyên có thể tái sử dụng an toàn, chi phí tạo/hủy đáng kể so với chi phí mượn/trả và reset, đồng thời workload có đủ mức đồng thời để việc chia sẻ tạo ra lợi ích. Với object Java nhỏ, dễ cấp phát và dễ thu gom, pooling thậm chí có thể làm hiệu năng xấu hơn.

## 1. Pooling là gì?

Một pool quản lý tập hợp instance có vòng đời dài hơn một lần sử dụng. Caller mượn một instance trong thời gian cần thiết, dùng xong thì trả về pool. Pool có thể cấp instance đang idle hoặc tạo instance mới nếu còn capacity.

~~~text
                  +----------------------+
                  |      Resource pool   |
                  |                      |
                  |  idle resources      |
                  |  active leases       |
                  |  max capacity        |
                  +----------+-----------+
                             |
                       acquire / lease
                             |
              +--------------+--------------+
              |              |              |
           Caller A       Caller B       Caller C
              |              |              |
           use R1          use R2          wait
              |              |
           release         release
              +--------------+--------------+
                             |
                         return/reset
                             |
                       idle resources
~~~

Pool thường chịu trách nhiệm:
- Tạo instance theo factory.
- Theo dõi instance đang idle và đang được mượn.
- Giới hạn tổng số instance.
- Chờ hoặc từ chối khi hết capacity.
- Kiểm tra và reset instance trước khi tái sử dụng.
- Loại bỏ instance hỏng hoặc quá tuổi.
- Đóng toàn bộ instance khi owner shutdown.

Pool không tự làm cho tài nguyên rẻ hơn. Nó chuyển chi phí tạo mới thành chi phí giữ tài nguyên, kiểm tra, reset, điều phối và quản lý vòng đời.

## 2. Tiêu chí cốt lõi để quyết định pooling

Một tài nguyên đáng cân nhắc đưa vào pool khi phần lớn các điều kiện sau đúng:

1. **Chi phí tạo hoặc hủy cao:** khởi tạo mất nhiều thời gian, cần handshake, cấp phát native resource, tải cấu hình lớn hoặc thiết lập trạng thái phức tạp.
2. **Tái sử dụng an toàn:** tài nguyên có thể trở về trạng thái sạch và dùng cho caller tiếp theo mà không rò rỉ dữ liệu hay trạng thái.
3. **Nhiều lần sử dụng:** workload dùng tài nguyên lặp lại đủ thường xuyên để amortize chi phí tạo pool và reset.
4. **Có giới hạn concurrency hữu ích:** số instance đồng thời cần được giới hạn để bảo vệ DB, remote service, thiết bị hoặc memory.
5. **Vòng đời có thể quản lý:** có thể phát hiện tài nguyên hỏng, hết hạn, đóng và phục hồi sau lỗi.
6. **Lợi ích đo được:** giảm latency, CPU, handshake hoặc resource pressure trong benchmark đại diện.

Nếu tài nguyên chỉ được dùng một lần, không thể reset an toàn, hoặc việc giữ idle tốn nhiều hơn tạo mới, pooling thường không phù hợp.

### 2.1. Chi phí tạo mới phải thực sự đáng kể

Chi phí tạo mới có thể gồm:
- Mở socket và thực hiện TCP handshake.
- TLS handshake, xác thực và thương lượng protocol.
- Khởi tạo native context hoặc kết nối tới thiết bị.
- Cấp phát direct/off-heap buffer lớn.
- Tạo worker platform thread.
- Nạp metadata, model hoặc cấu trúc dữ liệu đắt tiền.
- Thiết lập session với một dịch vụ bên ngoài.

Một constructor Java chạy nhanh không có nghĩa toàn bộ resource creation rẻ. Ví dụ, tạo một HTTP client có thể khởi tạo dispatcher, TLS state và connection management; nhưng cách đúng thường là tái sử dụng client ở cấp application thay vì tạo một pool các client object.

### 2.2. Tài nguyên phải có thể reset

Caller trước có thể để lại:
- Authentication identity hoặc tenant context.
- Transaction/session state.
- Buffer position và limit.
- Compression dictionary hoặc partial frame.
- Request/response chưa hoàn tất.
- Listener/callback.
- Native allocation hoặc temporary file.
- Timeout và socket option đã thay đổi.

Nếu không thể reset hoặc xác minh trạng thái trước khi cấp lại, resource có thể làm rò rỉ dữ liệu hoặc gây lỗi chéo giữa hai caller.

### 2.3. Workload phải có mức sử dụng lặp lại

Nếu resource chỉ được mượn vài lần trong suốt vòng đời process, pool có thể giữ idle memory và file descriptor không cần thiết. Nếu workload có burst rất ngắn, lazy creation và giới hạn concurrency có thể đủ.

Đánh giá theo phân bố thực tế:
- Request rate và concurrency.
- Thời gian giữ resource.
- Tần suất tạo mới.
- Tỷ lệ reuse.
- Thời gian idle.
- Kích thước resource.
- Tỷ lệ lỗi và stale resource.

Không quyết định chỉ dựa trên peak benchmark hoặc một lần gọi đơn lẻ.

## 3. So sánh chi phí: tạo mới hay mượn từ pool?

Một mô hình đơn giản:

~~~text
cost_without_pool
    = create_cost + use_cost + destroy_cost

cost_with_pool
    = acquire_cost + validate_cost + reset_cost
      + amortized_create_cost + use_cost
~~~

Pooling có lợi khi chi phí acquire, validate, reset và phần create cost phân bổ thấp hơn chi phí tạo/hủy cho mỗi lần dùng. Đây là mô hình khái niệm; thực tế còn có contention, queue wait, idle retention, memory pressure và tail latency.

### 3.1. Ví dụ tính sơ bộ

Giả sử:
- Tạo resource mất 40 ms.
- Hủy resource mất 2 ms.
- Acquire/release từ pool mất 0,2 ms.
- Validate/reset mất 1 ms.
- Resource được reuse trung bình 20 lần trước khi bị loại bỏ.

Không dùng pool tốn khoảng 42 ms mỗi lần tạo và hủy. Dùng pool, phần create cost phân bổ khoảng 2 ms mỗi lần reuse, cộng 1,2 ms quản lý. Lợi ích sơ bộ có thể đáng kể.

Nhưng nếu resource chỉ mất 0,05 ms để tạo, trong khi acquire/reset mất 0,3 ms và pool gây contention, pooling có thể chậm hơn.

### 3.2. Tính cả chi phí giữ idle

Resource idle vẫn có thể chiếm:
- File descriptor hoặc socket.
- Native memory/direct memory.
- Remote session hoặc server-side quota.
- Platform thread.
- GPU/device context.
- Memory cho cache hoặc buffer.
- Slot trong giới hạn tài nguyên toàn hệ thống.

Pool quá lớn có thể giảm thời gian tạo mới nhưng làm tăng footprint, giữ connection stale và gây quá tải dependency. Cần tính tổng chi phí trong cả thời gian active lẫn idle.

### 3.3. Đo cả throughput và tail latency

Benchmark nên so sánh:
- p50, p95 và p99 latency.
- Throughput ở tải bình thường và burst.
- CPU và allocation rate.
- Heap, direct memory và RSS.
- Số resource active/idle.
- Acquire wait và rejection.
- Tỷ lệ tạo mới và destroy.
- Lỗi do stale resource hoặc reset.

Nếu average latency giảm nhưng p99 tăng vì caller phải chờ pool, cần xem lại max capacity, queue và admission policy.

## 4. Pool khác gì cache, singleton, factory và semaphore?

Các kỹ thuật này có mục tiêu khác nhau. Chọn sai cơ chế có thể làm tăng độ phức tạp mà không giải quyết đúng vấn đề.

| Cơ chế | Mục tiêu | Có cho caller mượn instance độc quyền? | Ví dụ |
| --- | --- | --- | --- |
| Pool | Tái sử dụng và giới hạn số resource đang được mượn | Thường có | Socket, native context, reusable buffer |
| Cache | Giữ kết quả hoặc object để tránh tính toán/tải lại | Không nhất thiết | Metadata, DNS result, parsed config |
| Singleton/shared instance | Một instance dùng chung trong scope xác định | Không; thường chia sẻ đồng thời | HttpClient, immutable codec/config |
| Factory/lazy creation | Tạo khi cần, không nhất thiết tái sử dụng | Không | Tạo parser theo request |
| Semaphore | Giới hạn số caller đồng thời vào resource | Không tự tạo hay tái sử dụng resource | Giới hạn 20 operation đến API |
| Executor/thread pool | Tái sử dụng worker và lập lịch task | Worker được pool quản lý | Platform-thread executor |

### 4.1. Khi chỉ cần semaphore

Nếu resource được tạo nhanh nhưng dependency chỉ cho phép 10 operation đồng thời, semaphore có thể đủ. Nó giới hạn concurrency mà không cần giữ trước 10 object resource.

Ví dụ, mỗi request tạo một object request nhỏ, nhưng chỉ được phép có 10 request đang gọi dịch vụ bên ngoài. Pooling object request không đem lại lợi ích; semaphore hoặc bulkhead bảo vệ quota tốt hơn.

### 4.2. Khi cần singleton hoặc shared client

Một HTTP client thường được thiết kế để tái sử dụng và phục vụ nhiều request đồng thời. Nếu thư viện hỗ trợ thread-safe shared client, tạo một instance ở application scope thường phù hợp hơn pool các client object.

Connection pool bên trong HTTP client là một lớp quản lý khác: nó tái sử dụng socket/connection. Không nhầm pool connection với pool các object client.

### 4.3. Khi cần cache

Nếu việc tạo resource thực chất là tính toán một cấu hình hoặc metadata bất biến, cache có thể phù hợp. Cache giữ giá trị có thể đọc chia sẻ; pool giữ resource mutable được mượn và trả. Cache cần eviction theo memory/TTL; pool cần lease, reset và ownership.

## 5. Những loại tài nguyên thường đáng pooling

| Tài nguyên | Khi pooling có ích | Lưu ý chính |
| --- | --- | --- |
| TCP connection | Handshake hoặc TLS setup đắt, nhiều request reuse | Idle timeout, stale validation, max lifetime, protocol semantics |
| HTTP connection/stream capacity | Client quản lý reuse và concurrency | Pool nằm trong HTTP client; xử lý body và release đúng |
| Native context | Khởi tạo native library hoặc thiết bị tốn kém | Reset state, close native handle, thread affinity |
| Direct buffer lớn | Cấp phát native memory tốn kém hoặc gây churn | Giới hạn byte, ownership và recycle an toàn |
| Compression/crypto context | Setup dictionary/key schedule đắt và API hỗ trợ reset | Không chia sẻ mutable context đồng thời |
| Platform worker thread | Tạo thread và scheduling overhead đáng kể | Bounded queue, shutdown; không áp dụng máy móc cho virtual thread |
| File handle/channel | Mở lại rất tốn kém trong workload cụ thể và có semantics an toàn | Stale file, file rotation, position và ownership |
| GPU/device context | Context creation đắt và số context có giới hạn | Thread affinity, device quota, cleanup |

Bảng là gợi ý để đánh giá, không phải khuyến nghị pool mọi loại resource trong mọi ứng dụng. Mỗi thư viện có thể đã có cơ chế reuse nội bộ.

### 5.1. TCP và HTTP connections

Kết nối vật lý có thể tốn TCP handshake, TLS handshake, authentication và server-side session. Reuse connection giúp giảm latency và CPU.

Pool cần:
- Giới hạn tổng connection và per-host/per-route.
- Giới hạn thời gian chờ acquire.
- Idle timeout và maximum lifetime.
- Validation hoặc loại bỏ connection stale theo khả năng client.
- Release sau khi response body được consume/close.
- Không cho hai request dùng chung HTTP/1.1 connection theo cách vi phạm client contract.
- Theo dõi HTTP/2 concurrent stream limit riêng với số TCP connection.

Không tự viết pool socket nếu HTTP client đã có connection manager đáng tin cậy. Client phải quản lý protocol framing, TLS state, cancellation và connection reuse đúng cách.

### 5.2. Native context và thiết bị

Một native context có thể khởi tạo runtime, allocate native memory, mở device handle hoặc nạp model. Nếu setup mất hàng trăm mili giây và context có thể reset giữa các tác vụ, pool có thể giảm latency đáng kể.

Cần xác định:
- Context có thread-affinity không?
- Có thể reset hoàn toàn sau lỗi không?
- Có state nhạy cảm cần xóa không?
- Có thể bị hỏng sau native exception không?
- Close có thể block hoặc thất bại không?
- Số context tối đa của thiết bị là bao nhiêu?

Nếu context không thể reset đáng tin cậy, tạo mới theo scope dài hơn hoặc dùng worker process chuyên biệt có thể an toàn hơn pool.

### 5.3. Direct buffer

Direct ByteBuffer có thể tránh một số lần copy giữa heap và native I/O, nhưng cấp phát và thu hồi chịu ảnh hưởng của native memory và cleaner/GC lifecycle. Pool buffer có thể hữu ích trong workload throughput cao với kích thước tương đối ổn định.

Pool buffer phải giới hạn theo byte chứ không chỉ theo số buffer. Cần đảm bảo buffer chỉ được trả về sau khi I/O hoàn tất, không còn thread giữ view/slice và position/limit được reset. Nếu tái sử dụng buffer còn dữ liệu cũ, có thể rò rỉ thông tin giữa request.

### 5.4. Compression và cryptographic contexts

Một số API cung cấp object mutable chứa state nội bộ như compressor, decompressor, cipher hoặc digest. Khởi tạo có thể có chi phí, nhưng không phải API nào cũng hỗ trợ reset hoặc reuse an toàn sau lỗi.

Không pool một object nếu:
- API không đảm bảo reset state.
- Object gắn với key/session cụ thể.
- State có thể chứa dữ liệu nhạy cảm.
- Caller có thể giữ reference sau khi trả về.
- Thao tác close làm object không thể dùng lại.

Ưu tiên API thư viện chính thức hoặc wrapper có lifecycle được kiểm chứng.

### 5.5. Platform thread và virtual thread

Platform thread có chi phí stack/native resource và scheduling; thread pool giúp tái sử dụng worker cho workload phù hợp.

Virtual thread nhẹ hơn và được thiết kế theo mô hình một virtual thread cho mỗi task. Thông thường không pool virtual thread như platform worker. Thay vào đó, giới hạn tài nguyên mà task truy cập bằng semaphore, connection pool, bounded queue hoặc admission control.

Dù dùng virtual thread, pool của connection, native context, buffer và thiết bị vẫn có thể cần vì những tài nguyên đó hữu hạn.

## 6. Khi không nên pooling

Pooling có thể gây hại trong các trường hợp sau:

### 6.1. Object rẻ và dễ cấp phát

Các object Java nhỏ, ngắn hạn thường được JVM cấp phát rất nhanh trong thread-local allocation buffer và được thu gom hiệu quả bởi generational GC. Pool chúng có thể:
- Thêm synchronization hoặc lock contention.
- Giữ object sống lâu hơn, làm tăng live set.
- Tạo chi phí reset.
- Làm giảm locality và cache behavior.
- Ngăn JIT escape analysis hoặc scalar replacement trong một số trường hợp.
- Tạo bug do object state còn sót.

Đừng tạo object pool cho mọi DTO, StringBuilder hoặc request wrapper chỉ vì muốn giảm allocation. Đo allocation rate và GC trước; tối ưu cấu trúc dữ liệu hoặc giảm allocation nếu có bằng chứng.

### 6.2. Tài nguyên không thể reset an toàn

Nếu một resource giữ transaction state, tenant identity, security principal hoặc buffer content mà không thể xóa hoàn toàn, reuse có thể gây lỗi correctness hoặc data leak.

Không dùng pool để tái sử dụng session đã xác thực cho tenant khác trừ khi thư viện có cơ chế reset và xác minh đầy đủ.

### 6.3. Tải thấp và reuse ít

Nếu tài nguyên được dùng hiếm, pool vẫn giữ instance idle, health check và eviction phải chạy, nhưng không amortize được chi phí tạo. Lazy creation hoặc shared singleton có thể đơn giản hơn.

### 6.4. Thời gian giữ resource dài và không dự đoán

Nếu caller giữ resource hàng phút hoặc có thể quên trả, pool nhanh chóng cạn. Cần xác định lease duration và ownership trước khi pooling. Với tác vụ dài, có thể tạo resource theo job lifecycle hoặc dùng quota/semaphore thay vì pool có lease ngắn.

### 6.5. Pool đã tồn tại trong thư viện

Một HTTP client, SDK hoặc native library có thể đã quản lý connection/context/buffer nội bộ. Bọc thêm một pool bên ngoài có thể tạo hai tầng queue, hai timeout và hai nguồn sự thật về capacity.

Trước khi tự tạo pool, đọc tài liệu thư viện để biết:
- Client có thread-safe không?
- Có connection reuse nội bộ không?
- Có max connection/stream setting không?
- Có lifecycle close/shutdown không?
- Có buffer/context pool nội bộ không?

## 7. Các câu hỏi quyết định trước khi triển khai

Có thể dùng bảng này trong design review:

| Câu hỏi | Nếu câu trả lời là “không” |
| --- | --- |
| Tạo mới có tốn đáng kể so với mượn/trả không? | Không cần pool vì lợi ích reuse thấp |
| Resource có thể reset và tái sử dụng an toàn không? | Không pool; tạo mới hoặc dùng owner dài hạn |
| Có đủ reuse trong workload thực tế không? | Cân nhắc lazy creation/shared instance |
| Có giới hạn concurrency hữu ích không? | Có thể chỉ cần factory/cache |
| Có thể đo và quản lý lease lifecycle không? | Chưa nên pool cho đến khi xác định ownership |
| Có thể loại bỏ resource hỏng/stale không? | Pool có nguy cơ phát lại resource lỗi |
| Thư viện đã có pool hoặc reuse nội bộ chưa? | Ưu tiên cơ chế sẵn có |
| Lợi ích đã được benchmark chưa? | Chưa kết luận pooling cải thiện hiệu năng |

Một câu trả lời “có” cho tất cả không tự động chứng minh phải pooling; nó cho thấy pool đáng được thử nghiệm và đo lường.

## 8. Thiết kế hợp đồng acquire/release

Pool cần API làm rõ ai đang sở hữu resource tại từng thời điểm. Thay vì trả raw object và yêu cầu caller nhớ gọi release, có thể trả lease AutoCloseable.

~~~java
interface Lease<T> extends AutoCloseable {
    T value();

    @Override
    void close();
}

interface ResourcePool<T> extends AutoCloseable {
    Lease<T> acquire(Duration timeout) throws InterruptedException;

    @Override
    void close();
}
~~~

Đây là interface minh họa, không phải API chuẩn của Java. Lease đại diện quyền sử dụng resource trong một khoảng thời gian. Khi caller đóng lease, pool có thể reset và trả resource về idle hoặc loại bỏ nếu resource hỏng.

Ví dụ sử dụng:

~~~java
try (Lease<NativeSession> lease =
         sessionPool.acquire(Duration.ofMillis(200))) {
    NativeSession session = lease.value();
    session.execute(command);
}
~~~

Lợi ích:
- try-with-resources bảo đảm release khi có exception.
- Ownership của lease rõ ràng.
- Pool có thể theo dõi thời gian mượn.
- close có thể idempotent để tránh release hai lần.
- Resource không bị trả về pool khi caller còn trong scope sử dụng.

### 8.1. Không để reference thoát khỏi lease

Caller không nên lưu resource vào field hoặc chuyển sang thread khác sau khi lease đóng. Nếu reference vẫn được dùng sau release, caller mới có thể nhận cùng instance trong khi caller cũ vẫn sửa nó.

Nếu cần chuyển resource sang task khác, chuyển ownership của lease và chỉ có một owner tại một thời điểm. Không chuyển raw resource mà bỏ mất lease.

### 8.2. Release trong mọi đường kết thúc

Bao gồm:
- Success.
- Exception.
- Timeout.
- Cancellation.
- Validation failure.
- Caller disconnect.
- Shutdown.

Nếu resource vẫn đang được native call hoặc I/O sử dụng sau cancellation, chưa được release lease. Cần xác nhận operation dừng trước khi trả resource.

## 9. Reset, validate và loại bỏ resource

Resource trả về pool không nhất thiết sạch hoặc còn khỏe. Pool cần lifecycle policy.

### 9.1. Reset trước khi reuse

Reset có thể gồm:
- Xóa buffer position/limit và nội dung nhạy cảm.
- Xóa session/transaction state.
- Đặt timeout/socket option về mặc định.
- Xóa listener và callback của caller trước.
- Reset compressor/decompressor theo contract.
- Đóng stream hoặc request body còn mở.
- Trả native allocation tạm.
- Xóa tenant/user context.

Không tự viết reset bằng cách gán vài field nếu thư viện yêu cầu API reset riêng. Nếu không chắc reset hoàn chỉnh, destroy resource và tạo mới.

### 9.2. Validate resource

Validation có thể kiểm tra:
- Socket còn kết nối và không stale theo protocol.
- Native handle còn hợp lệ.
- Context chưa bị close.
- Buffer capacity và ownership đúng.
- Thiết bị còn hoạt động.
- Resource chưa vượt maximum lifetime.

Validation tốn chi phí và có thể tạo network round trip. Không chạy một health check đắt trên mọi acquire nếu nó làm mất lợi ích pooling. Chọn validation theo idle duration, failure history hoặc khi trả về pool.

### 9.3. Destroy khi resource hỏng

Nếu operation gặp lỗi không thể phục hồi hoặc reset thất bại, đánh dấu resource broken và loại khỏi pool. Không trả resource hỏng về idle chỉ vì caller đã đóng lease.

Pool cần tách:
- Lỗi nghiệp vụ của request.
- Lỗi tạm thời của dependency.
- Lỗi trạng thái resource.
- Lỗi reset/validation.
- Lỗi destroy.

Chỉ resource có trạng thái hợp lệ mới được reuse.

## 10. Capacity, queue và timeout của pool

Pool có giới hạn tổng số resource. Khi tất cả đang được mượn, caller phải chờ, bị từ chối hoặc được cấp resource mới nếu còn capacity.

Các cấu hình thường gặp:

| Setting | Ý nghĩa |
| --- | --- |
| maxTotal | Tổng resource active + idle tối đa |
| minIdle | Mức idle muốn duy trì để giảm cold-start |
| maxIdle | Số resource idle tối đa |
| maxWait / acquireTimeout | Thời gian caller chờ resource |
| maxLifetime | Tuổi tối đa trước khi resource bị thay thế |
| idleTimeout | Thời gian resource idle trước khi eviction |
| validationInterval | Tần suất/điều kiện validate |
| maxBorrowedDuration | Ngưỡng cảnh báo lease giữ quá lâu |
| maxPending | Số caller tối đa được phép chờ |

Tên option phụ thuộc pool library. Không phải pool nào cũng có đầy đủ mọi setting.

### 10.1. Giới hạn waiter

Pool giới hạn resource nhưng vẫn có thể có hàng nghìn caller chờ. Waiter giữ request context, stack, payload, thread state và deadline. Cần giới hạn pending queue hoặc reject sớm.

Virtual thread làm chi phí thread thấp hơn nhưng không làm memory của waiter bằng 0. Không dùng pool wait vô hạn để che quá tải.

### 10.2. Acquisition timeout

Đặt thời gian chờ có giới hạn. Khi timeout:
- Trả lỗi overload hoặc resource unavailable.
- Ghi metric wait duration và timeout.
- Không retry ngay lập tức vô hạn.
- Giữ application deadline nhất quán.
- Không để caller giữ resource khác trong lúc chờ pool nếu có thể tránh.

### 10.3. Backpressure và rejection

Nếu pool thường xuyên ở max capacity và waiter tăng, cần giảm admission ở producer, tăng consumer capacity nếu dependency cho phép hoặc giảm thời gian giữ lease. Không chỉ tăng maxTotal vì resource phía dưới có thể không chịu được nhiều instance hơn.

## 11. Chọn pool size theo capacity thực tế

Pool size không nên lấy bằng số CPU hoặc số thread một cách máy móc. Nó phụ thuộc resource, downstream quota, thời gian giữ, memory mỗi instance và số replica.

Một số câu hỏi:
- Dependency cho phép bao nhiêu connection/session?
- Mỗi resource chiếm bao nhiêu heap/native memory?
- Có bao nhiêu request thực sự cần resource đồng thời?
- Resource có thread-affinity không?
- Có reserve cho health check/admin không?
- Có bao nhiêu replica chạy đồng thời khi autoscaling hoặc rolling deployment?

### 11.1. Ước lượng concurrency bằng Little's Law

~~~text
average resources in use
    ≈ arrival rate × average lease duration
~~~

Nếu 100 operation/giây và mỗi operation giữ resource trung bình 50 ms, concurrency trung bình xấp xỉ 5 resource. Peak và tail có thể cao hơn; cần đo phân vị và headroom.

Nếu lease duration tăng lên 500 ms do downstream chậm, concurrency trung bình có thể tăng lên khoảng 50 dù arrival rate không đổi. Pool có thể cạn vì resource bị giữ lâu, không phải vì tạo resource chậm.

### 11.2. Tính ngân sách toàn fleet

Nếu mỗi instance có pool tối đa 20 resource và service chạy 12 replica, tổng có thể đạt 240 resource. Cộng thêm deployment overlap, background worker và service khác cùng dependency.

Nếu dependency có global quota, cần chia budget theo maximum replica count hoặc dùng coordinator/limiter có local safety cap. In-memory pool chỉ giới hạn một process.

### 11.3. Không giữ pool lớn để tránh mọi lần tạo mới

minIdle cao giúp giảm cold start nhưng giữ nhiều resource không hoạt động. Với socket, native context hoặc direct buffer lớn, idle resource vẫn chiếm capacity và có thể stale.

Đặt minIdle theo mức burst cần phục vụ, không phải theo maximum size. Với workload ít dùng, lazy creation và idle eviction có thể tiết kiệm hơn.

## 12. Pooling và bảo mật

Reuse resource có thể làm state của caller trước ảnh hưởng caller sau. Đây là vấn đề bảo mật, không chỉ là bug hiệu năng.

Trước khi trả resource:
- Xóa credential/token tạm nếu API cho phép.
- Xóa tenant/user identity.
- Reset transaction/session state.
- Xóa buffer chứa dữ liệu nhạy cảm nếu cần.
- Hủy callback/listener giữ reference tới caller.
- Đảm bảo request/response cũ không còn được giữ.
- Validate resource trước khi cấp lại.

Với resource gắn identity hoặc authorization, có thể không nên reuse qua tenant hoặc security principal khác. Cân nhắc pool phân vùng theo identity hoặc tạo resource mới theo security boundary.

## 13. Pool lifecycle khi ứng dụng shutdown

Pool là owner của resource idle và thường là owner của resource được mượn theo lease contract. Khi shutdown:
1. Ngừng nhận yêu cầu acquire mới.
2. Từ chối hoặc hủy waiter theo policy.
3. Chờ lease active được trả trong thời gian hữu hạn.
4. Xử lý lease quá hạn theo policy; không đóng resource đang được dùng nếu chưa có cơ chế an toàn.
5. Đóng resource idle.
6. Đảm bảo resource trả muộn không được thêm lại vào pool đã đóng.
7. Giải phóng scheduler/maintenance executor do pool sở hữu.

Nếu caller vẫn đang dùng resource sau khi pool shutdown, cần xác định contract: pool có đợi, đóng cưỡng bức hay đánh dấu resource để destroy khi release. Không để close race khiến resource được trả vào pool đã đóng.

### 13.1. Không đóng pool do component khác sở hữu

Nếu pool được inject từ application hoặc framework, component sử dụng chỉ mượn pool. Owner cấp cao mới được shutdown. Giống executor, ownership của resource lease khác ownership của pool.

## 14. Ví dụ: quyết định cho một số tài nguyên cụ thể

### 14.1. HTTP client object

Nếu client thread-safe và được thiết kế dùng chung, tạo một client ở application scope thường phù hợp. Tái sử dụng client để dùng chung cấu hình, dispatcher và connection management.

Không tạo một pool gồm nhiều client chỉ vì việc gọi HTTP thường xuyên. Nếu cần giới hạn concurrency, dùng dispatcher limit hoặc semaphore. Nếu cần tái sử dụng TCP/TLS connection, dùng connection pool bên trong client.

### 14.2. Socket connection

Nếu protocol cho phép connection sống lâu và nhiều request tuần tự có thể reuse, connection pool có thể giảm handshake và authentication. Cần quản lý idle timeout, maximum lifetime, stale connection, protocol reset và response body completion.

Không pool connection cho protocol yêu cầu một kết nối độc lập theo phiên hoặc không có cách reset trạng thái an toàn.

### 14.3. Direct buffer

Nếu workload liên tục cấp phát buffer native lớn và có thể trả buffer sau I/O, buffer pool có thể giảm allocation churn. Pool phải có byte cap và ownership rõ; không recycle khi channel/async operation còn dùng buffer.

### 14.4. Compressor/decompressor

Nếu thư viện hỗ trợ reset chính thức và state không bị rò giữa request, pool có thể giảm setup. Nếu reset không đầy đủ hoặc object không thread-safe, tạo mới hoặc dùng một instance theo worker có thể an toàn hơn.

### 14.5. File handle

Mở file có thể tốn chi phí nhưng pooling FileChannel tùy tiện thường phức tạp: file có thể bị rotate, rename, permission đổi, offset dùng chung và handle giữ descriptor. Thường ưu tiên mở/đóng theo scope, cache metadata hoặc dùng một owner chuyên trách cho file log/segment có lifecycle rõ.

### 14.6. Thread

Pool platform thread có thể phù hợp cho tác vụ blocking hoặc CPU executor có worker count hữu hạn. Virtual thread được thiết kế theo mô hình tạo một virtual thread cho mỗi task; không pool virtual thread như worker platform thread. Dù vậy, vẫn phải giới hạn tài nguyên mà task dùng.

## 15. Benchmark trước khi quyết định

So sánh ít nhất hai phương án:
- Tạo mới và hủy sau mỗi lần dùng.
- Pool với capacity, reset và validation thực tế.

Tải benchmark cần đại diện:
- Request rate bình thường và peak.
- Resource hold time thực tế.
- Tỷ lệ lỗi và cancellation.
- Idle period dài.
- Burst sau khi pool cold.
- Dependency chậm.
- Số replica thực tế.

Đo:
- Creation/destruction count và duration.
- Acquire latency và timeout.
- Active/idle/pending.
- Reset/validation duration.
- p95/p99 end-to-end latency.
- CPU, allocation, heap, direct memory và RSS.
- Connection/session count phía dependency.
- Stale resource và reset failure.
- Throughput khi pool cạn.

Chỉ giữ pool nếu lợi ích ổn định trong workload đại diện và chi phí vận hành/lifecycle chấp nhận được.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Pool mọi object để giảm allocation | Tăng synchronization và live heap | Pool chỉ resource thực sự đắt và tái sử dụng an toàn |
| Pool resource không reset được | Rò state hoặc dữ liệu giữa caller | Reset/validate hoặc destroy |
| Tạo pool lồng lên pool thư viện | Hai queue, hai timeout, khó debug | Dùng cơ chế reuse nội bộ nếu phù hợp |
| Chỉ đặt maxTotal, không giới hạn waiter | Backlog và memory vẫn tăng | Bounded pending queue/acquire timeout |
| Pool quá lớn | Giữ nhiều FD/native memory/session | Sizing theo quota và lease duration |
| Không loại resource hỏng | Caller tiếp theo nhận resource lỗi | Mark broken và destroy |
| Release trước khi I/O kết thúc | Resource bị dùng đồng thời | Lease giữ đến khi operation hoàn tất |
| Dùng pool thay semaphore | Tạo resource không cần thiết | Semaphore nếu chỉ cần giới hạn concurrency |
| Giữ minIdle quá cao | Tốn tài nguyên khi tải thấp | Lazy creation và idle eviction |
| Không theo dõi lease duration | Pool cạn nhưng không rõ owner | Leak detection và hold-time metrics |
| Không tính tổng replica | Vượt quota toàn dependency | Fleet-wide budget |
| Đóng pool khi borrower còn dùng | Close race và lỗi request | Drain, wait và shutdown contract |

## 17. Checklist quyết định pooling

- [ ] Đã đo chi phí tạo và hủy resource.
- [ ] Đã xác nhận resource có thể reset và reuse an toàn.
- [ ] Workload có tần suất reuse đủ lớn.
- [ ] Pool giải quyết một giới hạn concurrency thực tế hoặc giảm chi phí setup đáng kể.
- [ ] Thư viện chưa có pool/reuse nội bộ phù hợp.
- [ ] Có owner duy nhất cho pool và lifecycle của resource.
- [ ] Có lease API để release trong mọi đường kết thúc.
- [ ] Có validation/reset và destroy resource hỏng.
- [ ] Có max capacity, acquire timeout và giới hạn waiter.
- [ ] Có idle timeout/max lifetime nếu resource có thể stale.
- [ ] Đã tính heap/native memory/FD và quota toàn fleet.
- [ ] Có metrics active, idle, pending, wait, lease duration và create/destroy.
- [ ] Đã benchmark so với tạo mới trong workload đại diện.
- [ ] Có shutdown/drain policy và kiểm thử cancellation.

Pooling là lựa chọn tối ưu hóa có điều kiện, không phải quy tắc áp dụng cho mọi tài nguyên. Chỉ nên dùng khi chi phí tạo mới đáng kể, resource có thể reset và tái sử dụng an toàn, workload có đủ reuse và pool giúp giới hạn một tài nguyên thực sự hữu hạn. Nếu chỉ cần chia sẻ một client thread-safe, dùng singleton; nếu chỉ cần giới hạn concurrency, dùng semaphore; nếu object rẻ và ngắn hạn, để JVM cấp phát và thu gom. Đo chi phí end-to-end, lease duration và resource footprint trước khi quyết định giữ pool trong hệ thống.
