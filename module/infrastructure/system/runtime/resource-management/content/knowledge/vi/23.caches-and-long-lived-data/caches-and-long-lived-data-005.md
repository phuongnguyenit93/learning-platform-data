# Cache stampede và giới hạn số tác vụ tải dữ liệu

Cache giúp tránh truy cập backend lặp lại, nhưng cache cũng có thể tạo ra một đợt tải đột biến khi nhiều request cùng cần một key chưa có giá trị. Tình huống này gọi là cache stampede: hàng loạt request đồng thời phát hiện cache miss hoặc entry hết hạn rồi cùng tải dữ liệu từ database, HTTP service hay nguồn dữ liệu khác.

Stampede làm mất lợi ích của cache đúng lúc backend đang chịu tải cao. Nhiều truy vấn giống nhau chiếm connection, thread, CPU, network và buffer; backend chậm hơn khiến request chờ lâu hơn, hàng đợi dài hơn và retry tiếp tục khuếch đại tải. Một key nóng có thể làm nghẽn cả service dù số key cần tải thực tế rất ít.

Giải pháp cần xử lý đồng thời hai việc:

- **Gộp công việc trùng key:** chỉ một loader thực hiện việc tải một key tại một thời điểm trong phạm vi coordination đã chọn; các request khác chờ cùng kết quả hoặc dùng dữ liệu stale nếu policy cho phép.
- **Giới hạn công việc khác key:** số key đang tải, số worker, queue, backend concurrency, pending bytes và thời gian chờ đều phải có giới hạn.

Single-flight không thay thế bounded concurrency. Nếu hàng triệu key khác nhau cùng miss, mỗi key vẫn có thể tạo một loader riêng. Ngược lại, semaphore giới hạn tổng tải nhưng không tự gộp các request cùng key. Cần kết hợp hai cơ chế, deadline, backpressure, TTL jitter, stale-while-revalidate và observability.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học giúp người học kiểm soát CPU, thread, connection pool, heap/direct buffer và queue khi cache miss hoặc refresh xảy ra đồng thời.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cache stampede và phân biệt với cache penetration/thundering herd.
- Nhận diện các nguyên nhân như TTL đồng loạt, cold start, invalidation và backend chậm.
- Gộp request cùng key bằng single-flight/request coalescing.
- Giới hạn số tác vụ tải khác key bằng semaphore và bounded executor.
- Dùng stale-while-revalidate và refresh-ahead theo yêu cầu freshness.
- Phân tán thời điểm hết hạn bằng TTL jitter.
- Phân biệt coordination trong một JVM với coordination giữa nhiều replica.
- Xử lý timeout, cancellation, rejection, loader failure và invalidation race.
- Áp dụng negative caching, retry backoff, rate limit và circuit breaker.
- Đặt giới hạn cho in-flight key, queue, backend connection và pending bytes.
- Theo dõi cache hit/miss, loader concurrency, queue depth và backend pressure.

## 1. Cache stampede là gì?

Giả sử một key nóng có TTL 60 giây và đang được 2.000 request mỗi giây truy cập. Khi entry hết hạn, nhiều request đến gần như cùng lúc đều thấy miss. Nếu mỗi request tự gọi backend, chỉ trong một khoảng rất ngắn backend có thể nhận hàng trăm hoặc hàng nghìn truy vấn giống nhau.

~~~mermaid
flowchart TD
    A["Cache entry hết hạn"] --> B["Nhiều request cùng key"]
    B --> C1["Request 1: miss"]
    B --> C2["Request 2: miss"]
    B --> C3["Request N: miss"]
    C1 --> D1["Backend load"]
    C2 --> D2["Backend load"]
    C3 --> D3["Backend load"]
    D1 --> E["Backend bị khuếch đại tải"]
    D2 --> E
    D3 --> E
~~~

Với single-flight, các request cùng key cùng tham gia một lần tải:

~~~mermaid
flowchart TD
    A["Cache entry hết hạn"] --> B["Nhiều request cùng key"]
    B --> C["Single-flight registry"]
    C --> D["Một loader cho key K"]
    D --> E["Backend"]
    E --> F["Lưu cache và hoàn tất future"]
    F --> G["Các waiter nhận cùng kết quả"]
~~~

### 1.1. Tác động tới runtime resource

Nếu 1.000 request cùng miss và mỗi request tự tải:

- 1.000 task có thể được submit vào executor.
- Thread pool có thể bão hòa và queue tăng.
- 1.000 truy vấn có thể chiếm connection pool.
- Response/body buffer và request context được giữ trong heap.
- Timeout làm request thất bại; retry tạo thêm tải.
- Backend chậm kéo dài thời gian giữ connection và thread.

Cache stampede vì vậy là vấn đề quản lý concurrency và resource budget, không chỉ là vấn đề cache hit ratio.

### 1.2. Phân biệt các hiện tượng gần nhau

| Hiện tượng | Đặc điểm | Cách xử lý chính |
|---|---|---|
| Cache stampede | Nhiều request cùng tải một key khi miss/expire | Single-flight, stale-while-revalidate |
| Cache penetration | Nhiều request hỏi key không tồn tại | Negative caching, input validation, Bloom filter khi phù hợp |
| Thundering herd | Nhiều client/task cùng thức dậy hoặc retry sau một sự kiện | Jitter, backoff, rate/concurrency limit |
| Hot key | Một key nhận tỷ lệ truy cập rất lớn | Coalescing, local replica, partitioning, stale serving |
| Cache avalanche | Nhiều key hết hạn cùng thời điểm hoặc cache layer mất đồng loạt | TTL jitter, warm-up có giới hạn, fallback và load shedding |

Các hiện tượng có thể xuất hiện cùng lúc. Ví dụ, một cache restart tạo cold miss trên nhiều key, sau đó retry đồng loạt làm thành thundering herd.

## 2. Những nguyên nhân tạo stampede

### 2.1. TTL giống nhau

Nếu nhiều entry được tạo trong cùng một batch với cùng TTL, chúng có thể hết hạn gần như đồng thời. Nếu key nóng, request cùng lúc sẽ tạo nhiều loader.

### 2.2. Cold start hoặc cache restart

Khi service deploy mới, cache local trống hoặc cache cluster restart, nhiều key phổ biến cùng miss. Warm-up không giới hạn cũng có thể tạo một đợt tải tương tự.

### 2.3. Bulk invalidation

Một thao tác xóa cache theo namespace, tenant hoặc version có thể làm nhiều key trở thành miss. Nếu invalidation xảy ra sau deploy hoặc data migration, backend có thể nhận tải tăng đột ngột.

### 2.4. Backend chậm hoặc mất kết nối

Loader chạy lâu khiến in-flight window kéo dài. Trong thời gian đó, request mới tiếp tục miss nếu không có single-flight. Nếu request timeout rồi retry ngay, tải còn tăng thêm.

### 2.5. Cache key có cardinality lớn

Nếu key chứa query parameter, user ID hoặc dữ liệu đầu vào không được chuẩn hóa, nhiều request có thể tạo key khác nhau dù dữ liệu backend tương đương. Single-flight theo key sẽ không gộp được các request đó.

Chuẩn hóa key theo semantics nghiệp vụ và giới hạn key do người dùng kiểm soát. Không gộp các request khác quyền truy cập hoặc khác tenant chỉ để tăng cache hit.

## 3. Single-flight theo key

Single-flight, còn gọi là request coalescing, lưu một promise/future cho mỗi key đang được tải. Request đầu tiên trở thành loader; các request cùng key nhận future hiện có thay vì gọi backend lần nữa.

### 3.1. Lifecycle của một key

1. Request kiểm tra cache.
2. Nếu cache hit và còn fresh, trả giá trị.
3. Nếu miss/stale cần tải, kiểm tra in-flight registry.
4. Nếu đã có future cho key, tham gia future đó.
5. Nếu chưa có, đăng ký một future mới và submit đúng một loader.
6. Loader hoàn tất, lưu cache nếu kết quả còn hợp lệ.
7. Hoàn tất future cho waiter.
8. Xóa đúng entry của future đó khỏi registry.

Việc xóa cần so sánh cả key và future. Nếu loader cũ hoàn tất sau khi entry đã được thay thế, thao tác remove(key) đơn thuần có thể xóa nhầm loader mới.

### 3.2. Ví dụ single-flight có giới hạn

Ví dụ sau dùng semaphore để giới hạn số key khác nhau đang tải hoặc chờ trong executor. Executor có bounded queue để giới hạn số task thực sự được xếp hàng; số worker giới hạn concurrency thực thi.

~~~java
final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();
    private final Semaphore loadSlots;
    private final Executor loaderExecutor;
    private final Function<K, V> loader;
    private final BiConsumer<K, V> cacheWriter;

    SingleFlight(
            int maxInFlightKeys,
            Executor loaderExecutor,
            Function<K, V> loader,
            BiConsumer<K, V> cacheWriter) {
        this.loadSlots = new Semaphore(maxInFlightKeys);
        this.loaderExecutor = loaderExecutor;
        this.loader = loader;
        this.cacheWriter = cacheWriter;
    }

    CompletionStage<V> load(K key) {
        CompletableFuture<V> current = inFlight.get(key);
        if (current != null) {
            return current.thenApply(Function.identity());
        }

        if (!loadSlots.tryAcquire()) {
            // Một loader cùng key có thể vừa được đăng ký sau lần get đầu.
            current = inFlight.get(key);
            if (current != null) {
                return current.thenApply(Function.identity());
            }
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Load capacity exhausted"));
        }

        CompletableFuture<V> candidate = new CompletableFuture<>();
        current = inFlight.putIfAbsent(key, candidate);
        if (current != null) {
            loadSlots.release();
            return current.thenApply(Function.identity());
        }

        try {
            loaderExecutor.execute(() -> {
                try {
                    V value = loader.apply(key);
                    cacheWriter.accept(key, value);
                    candidate.complete(value);
                } catch (Throwable failure) {
                    candidate.completeExceptionally(failure);
                    if (failure instanceof Error) {
                        throw (Error) failure;
                    }
                } finally {
                    inFlight.remove(key, candidate);
                    loadSlots.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, candidate);
            loadSlots.release();
            candidate.completeExceptionally(rejected);
        }

        // Mỗi caller nhận dependent stage riêng.
        // Caller cancel stage của mình không cancel future dùng chung.
        return candidate.thenApply(Function.identity());
    }
}
~~~

Đây là khung minh họa; cần bổ sung cache lookup, timeout, metrics, typed exception và policy shutdown theo ứng dụng. Function loader trong ví dụ là đồng bộ và chạy trên loaderExecutor. CompletableFuture.failedFuture() có từ Java 9; với JDK 8, thay bằng helper tạo CompletableFuture rồi gọi completeExceptionally().

Các điểm quan trọng:

- Kiểm tra inFlight trước để waiter cùng key vẫn có thể tham gia khi loadSlots đã đầy.
- Chỉ loader thắng putIfAbsent giữ một slot.
- Nếu một loader khác thắng race, caller trả slot vừa lấy và dùng future đã có.
- RejectedExecutionException phải gỡ entry và trả slot.
- remove(key, candidate) tránh xóa nhầm future mới.
- Mỗi caller nhận dependent stage; cancellation của một waiter không hủy công việc chung.
- Loader phải có timeout riêng tới backend và phải cleanup connection/body trong finally.

### 3.3. Không để caller cancel future dùng chung

Nếu trả trực tiếp cùng một CompletableFuture cho mọi waiter, một caller có thể gọi cancel() và làm future chung chuyển sang canceled, ảnh hưởng tất cả request khác.

Có thể trả CompletionStage hoặc dependent future riêng cho mỗi caller. Cancellation của waiter chỉ dừng việc caller đó chờ/nhận kết quả; không tự hủy loader chung khi các waiter khác còn cần nó.

Nếu muốn hủy loader khi không còn waiter, cần reference count waiter và state machine xử lý race giữa waiter rời đi, loader hoàn tất và waiter mới tham gia. Không hủy chỉ vì một request timeout.

### 3.4. Single-flight chỉ gộp trong phạm vi registry

ConcurrentHashMap trong ví dụ chỉ điều phối trong một JVM. Nếu service có 10 replica, mỗi replica có thể chạy một loader cho cùng key, nên backend vẫn có tối đa 10 loader.

Đây có thể là giới hạn chấp nhận được nếu backend chịu được tải đó. Nếu cần gộp giữa replica, cần distributed coordination hoặc một cache tier có atomic load primitive.

## 4. Giới hạn số tác vụ tải khác key

Single-flight giảm số loader trùng key, nhưng không hạn chế số key khác nhau. Một đợt cache cold start với 50.000 key vẫn có thể tạo 50.000 loader nếu không có admission control.

### 4.1. Bounded executor

~~~java
ThreadPoolExecutor loaderExecutor = new ThreadPoolExecutor(
        12,
        12,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Ví dụ có tối đa 12 loader chạy đồng thời và 128 task chờ trong queue. Khi đầy, submit bị reject để caller áp dụng stale response, retry sau hoặc trả lỗi overload có kiểm soát.

Không dùng queue vô hạn cho cache loader. Queue vô hạn chỉ chuyển overload thành heap retention và latency tăng dần.

### 4.2. Phân biệt ba giới hạn

| Giới hạn | Bảo vệ điều gì |
|---|---|
| Worker count | Số loader đang thực thi cùng lúc |
| Executor queue capacity | Số loader đang chờ worker |
| In-flight key slots | Số key distinct có loader đang chạy hoặc đang chờ |

Semaphore trong ví dụ single-flight giới hạn số distinct load operation đang tồn tại. Worker count và queue capacity tiếp tục kiểm soát việc thực thi. Cấu hình các giới hạn phải tương thích; không đặt in-flight slots lớn hơn nhiều so với worker + queue nếu không có lý do.

### 4.3. Giới hạn theo backend

Nếu cache loader gọi database, đặt concurrency limit theo connection pool và capacity của database. Nếu gọi HTTP service, dùng bulkhead/semaphore riêng theo dependency để một backend chậm không chiếm hết loader capacity.

Không dùng một semaphore global cho mọi backend nếu chúng có capacity và SLO khác nhau. Cũng không tạo semaphore mới cho mỗi key; giới hạn phải ở phạm vi dependency hoặc service.

### 4.4. Admission control theo tenant hoặc priority

Một tenant có thể tạo nhiều key độc nhất và chiếm hết load slots. Có thể dùng quota theo tenant, priority class hoặc rate limit để giữ capacity cho traffic quan trọng.

Không cho phép một tenant giữ toàn bộ queue bằng cách tạo key ngẫu nhiên. Giới hạn cả request rate, distinct in-flight keys và tổng bytes đang tải.

## 5. Stale-while-revalidate

Stale-while-revalidate cho phép trả dữ liệu cũ trong một khoảng grace period trong khi một loader nền tải giá trị mới. Cách này giảm latency và tránh nhiều request phải chờ cùng một refresh.

### 5.1. Fresh, stale và expired

Một cache entry có thể lưu:

- value.
- freshUntil: thời điểm hết hạn freshness.
- staleUntil: thời điểm cuối cùng được phép phục vụ stale.
- version/generation nếu cần bảo vệ invalidation.

Policy:

1. Trước freshUntil: trả giá trị fresh.
2. Từ freshUntil tới staleUntil: trả giá trị stale và kích hoạt một refresh single-flight.
3. Sau staleUntil: không trả stale; chờ load mới hoặc trả lỗi/fallback theo contract.

~~~mermaid
flowchart TD
    A["Cache lookup"] --> B{"Fresh?"}
    B -->|Có| C["Trả fresh"]
    B -->|Không| D{"Còn trong stale window?"}
    D -->|Có| E["Trả stale"]
    E --> F["Trigger một refresh"]
    D -->|Không| G["Load có giới hạn hoặc fail fast"]
    F --> H["Cập nhật cache khi load hợp lệ"]
~~~

### 5.2. Chỉ refresh một lần cho mỗi key

Nhiều request stale có thể cùng yêu cầu refresh. Đưa refresh qua cùng single-flight registry để chỉ một task chạy. Request trả stale không cần chờ refresh hoàn tất.

Nếu executor hoặc load slots đầy, giữ stale trong grace period và ghi nhận refresh rejection. Không tạo thread mới cho mỗi stale hit.

### 5.3. Stale có giới hạn nghiệp vụ

Stale-while-revalidate phù hợp với dữ liệu có thể chấp nhận độ trễ như danh mục, cấu hình ít thay đổi hoặc dữ liệu tổng hợp. Không tự động dùng cho quyền truy cập, số dư, trạng thái giao dịch, inventory cần chính xác hoặc dữ liệu có yêu cầu consistency mạnh.

Đặt max stale age rõ ràng. Khi vượt staleUntil, phải load thành công, dùng fallback đã được nghiệp vụ chấp nhận hoặc trả lỗi. Không biến stale cache thành dữ liệu vĩnh viễn.

## 6. Refresh-ahead và TTL jitter

### 6.1. Refresh-ahead

Refresh-ahead bắt đầu tải mới trước khi entry hết hạn, dựa trên thời gian còn lại, tần suất truy cập hoặc xác suất refresh. Request vẫn dùng giá trị fresh hiện tại trong lúc refresh.

Chỉ refresh key có ích hoặc được truy cập thường xuyên. Refresh toàn bộ cache theo lịch có thể tạo stampede do chính hệ thống gây ra.

### 6.2. TTL jitter

Thay vì cho mọi entry cùng TTL, thêm độ lệch ngẫu nhiên vào thời điểm hết hạn:

~~~java
long jitter = random.nextLong(maxJitterMillis);
long effectiveTtlMillis = baseTtlMillis - jitter;
~~~

Ví dụ dùng jitter âm để entry hết hạn sớm hơn TTL tối đa, không vượt freshness contract. Đảm bảo effective TTL vẫn dương. Nếu dùng jitter hai chiều, không để entry vượt hard staleness limit.

maxJitterMillis phải lớn hơn 0 và nhỏ hơn baseTtlMillis. Nếu không có jitter, dùng TTL cơ sở trực tiếp thay vì gọi random với bound bằng 0.

TTL jitter phân tán expiry giữa nhiều key. Nó không thay thế single-flight cho một key nóng và không giải quyết bulk invalidation.

### 6.3. Phân tán lịch refresh giữa replica

Nếu mọi replica khởi động cùng thời điểm và dùng cùng refresh schedule, refresh-ahead có thể tạo đợt tải đồng loạt. Thêm initial delay/jitter theo replica hoặc key và giới hạn refresh concurrency.

## 7. Distributed single-flight và lock

Local single-flight chỉ gộp request trong một process. Với nhiều replica, có thể chấp nhận một loader trên mỗi replica hoặc phối hợp qua distributed lock.

### 7.1. Distributed lock có lease

Một loader có thể acquire lock cho key, tải dữ liệu, ghi cache rồi release lock. Các replica khác chờ có giới hạn, đọc lại cache hoặc trả stale nếu policy cho phép.

Lock cần:

- Key scope đúng tenant và namespace.
- Lease duration hữu hạn.
- Acquire timeout và retry backoff có jitter.
- Owner token để chỉ owner release lock của mình.
- Xử lý crash và lease expiration.

### 7.2. Lease hết hạn không có nghĩa loader cũ đã dừng

Loader A có thể bị pause lâu hơn lease. Lock hết hạn và loader B lấy lock mới. Khi A tiếp tục, cả A và B có thể ghi cache. Nếu không có cơ chế bảo vệ, kết quả cũ của A có thể ghi đè kết quả mới của B.

Dùng fencing token hoặc generation tăng đơn điệu. Khi ghi kết quả, storage chỉ chấp nhận token mới hơn token đã ghi. Cách này ngăn holder cũ ghi đè sau khi lease hết hạn.

### 7.3. Không để waiter chờ lock vô hạn

Waiter cần deadline tổng. Trong khi chờ, có thể:

- Đọc lại cache theo khoảng ngắn có jitter.
- Trả stale trong grace window.
- Từ chối nhanh khi vượt wait budget.

Không polling distributed lock liên tục với chu kỳ rất ngắn; polling cũng tạo tải lên lock service.

### 7.4. Lock không thay thế capacity limit

Distributed lock giảm số loader cho cùng key, nhưng hàng nghìn key khác nhau vẫn có thể lock và load đồng thời. Vẫn cần global/per-backend concurrency limit và bounded queue trên mỗi replica.

## 8. Failure handling và retry

Nếu loader thất bại, cần hoàn tất future với lỗi, xóa in-flight entry và trả load slot. Nếu giữ future lỗi trong registry vô thời hạn, mọi request sau sẽ nhận cùng lỗi dù backend đã hồi phục.

### 8.1. Không retry ngay trong loader vô hạn

Retry ngay lập tức khi backend lỗi có thể tạo vòng lặp tải không giới hạn. Dùng:

- Số lần retry tối đa.
- Exponential backoff và jitter.
- Deadline tổng.
- Circuit breaker khi dependency lỗi liên tục.
- Rate limit và concurrency limit.
- Retry budget theo service/tenant.

### 8.2. Negative caching

Nếu key thực sự không tồn tại, cache kết quả not-found trong thời gian ngắn để tránh lặp query. Negative TTL thường ngắn hơn TTL của dữ liệu hợp lệ và phải cân nhắc khi resource có thể được tạo ngay sau đó.

Không cache mọi exception như not-found. Timeout, connection reset, overload và lỗi authorization có semantics khác nhau.

### 8.3. Stale-if-error

Nếu refresh thất bại và entry stale vẫn trong grace window, có thể tiếp tục phục vụ stale theo policy. Ghi metric cho stale fallback và tăng cảnh báo nếu stale age tăng.

Không kéo dài stale window vô hạn qua nhiều lần lỗi. Khi vượt max stale age, trả lỗi/fallback rõ ràng.

### 8.4. Circuit breaker

Khi backend lỗi hoặc latency vượt ngưỡng, circuit breaker có thể tạm ngăn loader mới. Trong thời gian open:

- Trả stale nếu được phép.
- Trả fallback hoặc lỗi overload.
- Không submit task vô ích vào executor.
- Chuyển sang half-open với số probe giới hạn.

Circuit breaker và single-flight bổ sung cho nhau: một kiểm soát tình trạng dependency, một gộp request theo key.

## 9. Timeout, cancellation và waiter lifecycle

Một key có thể có nhiều waiter nhưng chỉ một loader. Timeout của một waiter không nên tự động hủy loader còn phục vụ waiter khác.

### 9.1. Deadline cho waiter và loader

Phân biệt:

- Waiter deadline: caller tối đa chờ bao lâu.
- Loader deadline: backend load tối đa chạy bao lâu.
- Queue wait budget: task được phép chờ worker bao lâu.
- Stale deadline: dữ liệu cũ còn được phép phục vụ tới khi nào.

Tính remaining time từ deadline monotonic. Không cộng timeout mới ở mỗi retry làm tổng thời gian vượt SLO.

### 9.2. Cancel một waiter

Caller có thể cancel dependent stage của riêng mình. Loader chung vẫn tiếp tục cho waiter khác và có thể cập nhật cache. Nếu không còn waiter, ứng dụng có thể cân nhắc cancel loader, nhưng phải tránh race khi waiter mới tham gia và phải cleanup backend resource đúng cách.

### 9.3. Cancel loader

Khi loader timeout hoặc service shutdown, cancel request backend theo API của dependency. Cancellation là best-effort; đảm bảo connection, response body, file và buffer được cleanup trong mọi đường.

Không giải phóng load slot chỉ vì caller timeout nếu loader vẫn đang sử dụng backend resource. Slot phải gắn với lifecycle thực tế của loader.

Khi shutdown executor, các task còn nằm trong queue có thể chưa chạy nên finally trong loader chưa được thực thi. Nếu dùng shutdownNow() hoặc cơ chế tương đương trả về danh sách task chưa chạy, pool phải hoàn tất future của chúng bằng lỗi shutdown, remove đúng in-flight entry và trả load slot tương ứng. Không để queued future treo vô hạn sau khi executor đã dừng.

## 10. Invalidation race và kết quả cũ

Một loader có thể bắt đầu trước khi cache invalidation, nhưng hoàn tất sau invalidation. Nếu loader cũ ghi kết quả vào cache sau khi dữ liệu đã thay đổi, cache lại chứa giá trị stale dù invalidation đã chạy.

### 10.1. Generation/version token

Mỗi key hoặc namespace có generation. Loader chụp generation lúc bắt đầu. Khi invalidation xảy ra, tăng generation. Loader chỉ được ghi cache nếu generation hiện tại vẫn bằng generation đã chụp.

~~~java
long generation = generations.get(key);
V value = loadFromBackend(key);

if (generations.get(key) == generation) {
    cache.put(key, value);
}
~~~

Đoạn code minh họa kiểm tra version; production cần bảo đảm việc so sánh và ghi cache không có race giữa check và put. Có thể dùng compare-and-set, version-aware cache entry hoặc atomic script/transaction ở cache backend.

### 10.2. Invalidation và single-flight registry

Invalidation có thể:

- Đánh dấu generation mới để loader cũ không được publish.
- Giữ in-flight future cho waiter hiện tại nhưng không dùng kết quả đó để cập nhật cache.
- Tạo generation-specific key cho loader mới nếu cần tải ngay.

Không xóa in-flight entry một cách mù quáng rồi để loader cũ và loader mới cùng ghi cache mà không có version control.

## 11. Giới hạn bộ nhớ và key cardinality

Single-flight registry giữ key, future, callback và request context cho tới khi loader hoàn tất. Nếu loader treo hoặc có quá nhiều key distinct, registry cũng trở thành nguồn heap retention.

Đặt giới hạn cho:

- Số distinct in-flight keys.
- Số waiter trên mỗi key nếu cần bảo vệ callback/heap.
- Kích thước key và metadata.
- Tổng bytes request/response đang tải.
- Kích thước cache và entry weight.
- Queue refresh-ahead.
- Số task đang chờ backend.

Nếu key đến từ user input, chuẩn hóa, xác thực và giới hạn độ dài. Không lưu payload nhạy cảm hoặc object graph lớn trong key.

### 11.1. Cache size theo weight

Số entry không phản ánh memory usage nếu value có kích thước khác nhau. Dùng maximum weight/bytes hoặc ước lượng kích thước entry, kết hợp eviction policy và giới hạn tối đa cho một value.

### 11.2. Tránh giữ request context trong future

Callback của future có thể capture request, session hoặc object graph lớn. Chỉ capture key và state tối thiểu. Không gắn toàn bộ HTTP request context vào loader dùng chung giữa nhiều waiter.

## 12. Warm-up và bulk refresh có kiểm soát

Warm-up có thể giảm cold miss sau deploy, nhưng tải tất cả key đồng thời dễ làm backend quá tải.

Thực hiện:

- Chọn tập key có tần suất truy cập cao.
- Chạy theo batch nhỏ.
- Giới hạn concurrency và pending bytes.
- Thêm jitter giữa batch/replica.
- Dừng hoặc giảm tốc khi backend latency tăng.
- Ưu tiên traffic trực tiếp của người dùng theo policy.

Bulk refresh cần rate limit và checkpoint. Nếu một batch thất bại, không khởi động lại toàn bộ batch ngay lập tức.

## 13. Observability và cảnh báo

Theo dõi cả cache và resource để biết coalescing có thực sự giảm tải hay chỉ chuyển tải sang queue.

| Metric | Ý nghĩa |
|---|---|
| Cache hit/miss ratio | Tỷ lệ truy cập có giá trị cache |
| Fresh/stale hit | Số lần trả fresh và stale |
| Single-flight joins | Số waiter được gộp vào loader hiện có |
| Distinct in-flight keys | Số key đang tải |
| Waiters per key | Mức độ nóng và số request được gộp |
| Loader concurrency | Số loader đang thực thi |
| Loader queue depth | Số task chờ executor |
| Load-slot utilization | Mức sử dụng in-flight key capacity |
| Backend load duration | Thời gian tải dữ liệu |
| Backend calls per key | Số lần gọi backend cho cùng key |
| Load rejection count | Task bị từ chối do capacity |
| Timeout/cancellation count | Load hoặc waiter hết deadline |
| Refresh failure/stale fallback | Refresh lỗi và số lần phục vụ stale |
| TTL expiration rate | Tốc độ entry hết hạn |
| Invalidation count | Tần suất invalidation |
| Cache weight/direct/heap usage | Bộ nhớ cache và buffer liên quan |
| Backend connection usage | Connection pool bị chiếm bởi loader |

### 13.1. Dấu hiệu stampede

- Cache miss tăng đột ngột cùng backend request rate.
- Một key có nhiều backend call đồng thời.
- Backend latency tăng rồi executor queue tăng.
- Connection pool active chạm max và pending acquire tăng.
- Timeout/retry tăng sau khi một nhóm key hết hạn.

### 13.2. Dấu hiệu single-flight không hiệu quả

- Số waiter thấp dù một key có lượng request lớn.
- Backend calls per key vẫn gần bằng số request.
- Key normalization khác nhau giữa caller.
- Nhiều replica cùng load một key và backend không có global coordination.
- In-flight entry bị remove quá sớm hoặc lỗi race.

### 13.3. Dấu hiệu giới hạn quá chặt

- Load rejection tăng dù backend còn capacity.
- Queue wait chiếm phần lớn deadline.
- Stale age tăng do refresh không được cấp slot.
- Cache miss caller nhận overload thường xuyên.

Điều chỉnh dựa trên backend capacity, freshness SLO và resource budget. Không chỉ tăng semaphore/queue để làm giảm rejection mà không kiểm tra backend.

## 14. Ví dụ policy cache có stale-while-revalidate

Một cache entry có thể giữ freshUntil và staleUntil. Pseudocode:

~~~java
V get(K key) {
    CacheEntry<V> entry = cache.get(key);
    long now = System.nanoTime();

    if (entry != null && now < entry.freshUntilNanos()) {
        return entry.value();
    }

    if (entry != null && now < entry.staleUntilNanos()) {
        refreshSingleFlight(key);
        return entry.value();
    }

    return loadSingleFlight(key)
            .toCompletableFuture()
            .join();
}
~~~

Đây là pseudocode đồng bộ để thể hiện policy. Production code nên tránh join() trên event-loop hoặc request thread cần non-blocking; dùng async API hoặc bounded wait theo deadline. refreshSingleFlight phải không block caller stale path và phải đi qua load admission control.

### 14.1. Khi stale window hết hạn

Nếu entry đã quá staleUntil, caller không được tiếp tục nhận stale theo policy này. Có thể:

- Chờ single-flight load mới trong deadline.
- Trả lỗi overload nếu không có load slot.
- Dùng fallback khác được nghiệp vụ cho phép.

Không tự động chuyển sang load không giới hạn khi stale hết hạn; đây chính là thời điểm stampede dễ xuất hiện.

## 15. Kiểm thử cache stampede

Kiểm thử đồng thời phải xác nhận số backend load, không chỉ kết quả trả về.

Các tình huống:

- Hàng trăm request cùng key khi cache miss: chỉ một loader trong phạm vi JVM.
- Hàng nghìn key distinct miss: số in-flight không vượt capacity.
- Executor queue đầy: task bị reject và slot được trả.
- Loader lỗi: future hoàn tất lỗi, entry bị gỡ và lần sau có thể thử lại.
- Một waiter cancel: waiter khác vẫn nhận kết quả.
- Tất cả waiter timeout: loader theo policy tiếp tục hoặc bị cancel có cleanup.
- TTL của nhiều key giống nhau: jitter phân tán expiry.
- Stale-while-revalidate: stale được trả nhanh và chỉ một refresh chạy.
- Invalidation xảy ra khi loader đang chạy: kết quả cũ không ghi đè generation mới.
- Distributed lock lease hết hạn: holder cũ không thể publish bằng fencing token cũ.
- Backend chậm: queue, timeout và circuit breaker giữ resource trong budget.
- Service shutdown: task đang chờ, loader và executor được dừng theo deadline.

## 16. Các lỗi thường gặp

- **Chỉ dùng cache mà không coalesce miss:** nhiều request cùng gọi backend.
- **Chỉ dùng single-flight:** nhiều key distinct vẫn có thể tạo tải vô hạn.
- **Dùng executor queue vô hạn:** heap giữ task và callback khi backend chậm.
- **Trả cùng future cho mọi caller:** một caller cancel có thể ảnh hưởng waiter khác.
- **Remove theo key đơn thuần:** loader cũ có thể xóa entry của loader mới.
- **Không trả semaphore permit khi rejection:** capacity bị rò rỉ.
- **Giải phóng permit khi caller timeout:** loader vẫn chạy và giữ backend resource.
- **Dùng local lock để nghĩ đã bảo vệ toàn cluster:** mỗi replica vẫn có loader riêng.
- **Distributed lock không fencing:** holder cũ có thể ghi đè kết quả mới.
- **TTL đồng loạt:** nhiều key hết hạn cùng lúc.
- **Refresh-ahead không giới hạn:** chính refresh tạo ra stampede.
- **Stale không có max age:** dữ liệu cũ được phục vụ vô hạn.
- **Cache mọi exception:** lỗi tạm thời bị giữ như kết quả hợp lệ.
- **Retry không backoff:** backend lỗi bị khuếch đại.
- **Không version hóa invalidation:** loader cũ ghi lại dữ liệu đã bị xóa.
- **In-flight map không giới hạn:** key cardinality làm heap tăng.
- **Chỉ đo cache hit ratio:** bỏ qua queue, loader, connection và pending bytes.

## 17. Quy trình xử lý cache miss có kiểm soát

**1. Lookup cache.** Phân biệt fresh, stale trong grace window và expired.

**2. Chuẩn hóa key.** Dùng key đại diện đúng dữ liệu và tenant/security boundary.

**3. Coalesce cùng key.** Tham gia future hiện có hoặc tạo một loader duy nhất.

**4. Admit key mới.** Lấy load slot không block; nếu hết capacity, dùng stale/fallback hoặc reject.

**5. Submit bounded task.** Executor có worker và queue giới hạn; rejection phải cleanup entry và permit.

**6. Giới hạn backend.** Dùng bulkhead/rate limit riêng cho database hoặc dependency.

**7. Áp dụng deadline.** Giới hạn queue wait, backend load và waiter wait theo deadline tổng.

**8. Publish có version.** Chỉ ghi cache nếu generation vẫn hợp lệ.

**9. Cleanup.** Hoàn tất future, remove đúng entry và trả load slot sau khi loader kết thúc thật sự.

**10. Phục vụ stale có giới hạn.** Khi refresh lỗi, chỉ dùng stale trong grace window đã định.

**11. Theo dõi.** Đo in-flight keys, waiters, queue, backend calls, rejection, stale age và memory.

## 18. Checklist vận hành

- [ ] Cache miss cùng key được gộp bằng single-flight.
- [ ] Single-flight registry có giới hạn số distinct in-flight keys.
- [ ] Waiter nhận dependent future hoặc API không cho hủy future chung.
- [ ] Executor có worker count và queue capacity hữu hạn.
- [ ] Rejection cleanup in-flight entry và trả load slot.
- [ ] Load slot chỉ được trả khi loader kết thúc hoặc cleanup hoàn tất.
- [ ] Shutdown dọn cả loader đang chạy lẫn task còn chờ trong executor queue.
- [ ] Backend có concurrency limit/rate limit riêng.
- [ ] Queue wait, waiter và loader có deadline rõ ràng.
- [ ] TTL jitter phân tán expiry giữa nhiều key.
- [ ] Stale-while-revalidate có max stale age và chỉ một refresh/key.
- [ ] Refresh-ahead/warm-up có batch, concurrency và rate limit.
- [ ] Distributed coordination có lease, owner token và fencing khi cần.
- [ ] Loader cũ không thể ghi đè sau invalidation.
- [ ] Negative caching chỉ áp dụng cho kết quả not-found phù hợp.
- [ ] Retry có backoff, jitter, deadline và budget.
- [ ] Cache key được chuẩn hóa và giới hạn cardinality/size.
- [ ] Theo dõi cache, loader, executor, connection pool và memory.
- [ ] Đã kiểm thử miss đồng thời, failure, rejection, cancellation và shutdown.

Cache stampede xảy ra khi nhiều request cùng tạo công việc tải trùng lặp hoặc cùng dồn vào backend sau miss/expiry. Single-flight gộp request theo key; bounded executor, in-flight slots và backend bulkhead giới hạn các key khác nhau. TTL jitter và stale-while-revalidate giảm đồng bộ expiry, còn deadline, backoff, version token và metrics giữ cho loader không chiếm tài nguyên vô hạn hoặc ghi lại dữ liệu đã bị invalidation.
