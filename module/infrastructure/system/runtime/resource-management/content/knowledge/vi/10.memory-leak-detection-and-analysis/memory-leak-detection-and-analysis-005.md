# Phân tích rò rỉ từ cache, map và hàng đợi không giới hạn

Cache, map và queue thường được dùng để tăng tốc xử lý hoặc tách rời các thành phần. Chúng cũng là những nơi dễ giữ object sống lâu hơn dự kiến. Một cache không có eviction có thể tích lũy dữ liệu theo số người dùng hoặc số key khác nhau. Một map tĩnh có thể giữ toàn bộ request context, listener hoặc kết quả đã lỗi thời. Một hàng đợi không giới hạn có thể tiếp tục nhận task khi consumer đã bão hòa, khiến payload và object graph nằm trong heap ngày càng lâu.

Những hiện tượng này có thể gây `OutOfMemoryError`, GC chạy dày, latency tăng và container bị OOM-kill. Không phải mọi object còn sống lâu đều là leak: cache có thể giữ dữ liệu có chủ đích, queue có thể đang hấp thụ một spike ngắn. Cần xác định ai đang giữ object, vì sao còn giữ, trong bao lâu và có giới hạn nào bảo vệ bộ nhớ hay không.

## 1. Nhận diện retention và memory leak

Trong Java, GC chỉ thu hồi object khi object không còn reachable từ GC roots. Nếu một cache, map hoặc queue vẫn giữ reference đến object, object đó không đủ điều kiện thu hồi dù code nghiệp vụ không còn cần dùng.

```text
GC Root
   |
   v
Static Cache / Registry / Queue
   |
   +--> Entry / Task
           |
           +--> Key / Payload / RequestContext
                         |
                         +--> List / Map / byte[] / String / Domain objects
```

Một collection có thể chỉ có vài nghìn entry nhưng mỗi entry giữ một object graph lớn. Vì vậy, số entry không đại diện đầy đủ cho dung lượng heap bị giữ.

### 1.1. Phân biệt các hiện tượng

| Hiện tượng | Dấu hiệu | Cách hiểu |
| --- | --- | --- |
| Memory leak | Object không còn cần thiết nhưng vẫn reachable và retained heap tăng theo thời gian | Vòng đời hoặc cleanup không đúng |
| Cache growth có chủ đích | Cache tăng theo dữ liệu truy cập nhưng có budget/eviction rõ ràng | Cần xác nhận kích thước nằm trong ngân sách |
| Backlog tạm thời | Queue tăng trong spike rồi giảm khi consumer bắt kịp | Có thể là hành vi bình thường nếu latency và memory còn trong giới hạn |
| Capacity shortage | Dữ liệu hợp lệ cần giữ lớn hơn budget hiện có | Cần tăng capacity có căn cứ hoặc giảm demand |
| Allocation churn | Object được tạo nhiều nhưng nhanh chóng trở nên unreachable | GC/CPU tốn công dù retained heap có thể ổn định |

Không kết luận leak chỉ từ một ảnh chụp heap hoặc việc RSS chưa giảm. Hãy so sánh live set sau GC, retained size, tốc độ tăng theo thời gian và hành vi sau khi tải dừng.

### 1.2. Ba câu hỏi khi điều tra

1. **Object nào đang được giữ?** Xác định class, số lượng, shallow size và retained size.
2. **Ai đang giữ object?** Lần theo dominator tree và đường tham chiếu về GC roots.
3. **Vì sao vẫn cần giữ?** Kiểm tra cache policy, map ownership, queue backlog, listener, ThreadLocal và lifecycle.

Nếu chưa trả lời được câu hỏi thứ hai, việc tăng heap hoặc gọi `System.gc()` thường chỉ trì hoãn triệu chứng.

## 2. Rò rỉ từ cache không có giới hạn

Cache giữ kết quả để tránh tính toán hoặc truy cập dữ liệu lặp lại. Nhưng nếu mọi key mới đều được thêm và không có chính sách loại bỏ, dung lượng cache sẽ tăng theo cardinality của dữ liệu đầu vào.

Ví dụ đơn giản:

```java
public final class UserProfileCache {
    private static final Map<String, UserProfile> CACHE = new ConcurrentHashMap<>();

    public static UserProfile get(String userId) {
        return CACHE.computeIfAbsent(userId, UserService::loadProfile);
    }
}
```

`ConcurrentHashMap` bảo vệ thao tác đồng thời, nhưng không giới hạn số entry. Nếu hệ thống có hàng triệu userId hoặc key có thể được tạo từ input tùy ý, cache có thể tiếp tục tăng cho đến khi heap chịu áp lực. Thread-safe không có nghĩa là memory-safe.

### 2.1. Key cardinality và dữ liệu do người dùng kiểm soát

Cache thường được thiết kế với giả định key có tập giá trị nhỏ. Giả định đó có thể sai khi key chứa:

- User ID, tenant ID hoặc session ID có số lượng lớn.
- URL đầy đủ gồm query string hoặc tham số ngẫu nhiên.
- Nội dung tìm kiếm hoặc filter do người dùng nhập.
- Token, timestamp hoặc request ID gần như luôn duy nhất.
- Kết hợp nhiều trường tạo ra key có cardinality cao.

Nếu mỗi request tạo một key mới, cache hit rate có thể rất thấp trong khi memory vẫn tăng. Trước khi cache, cần đánh giá cardinality, khả năng tái sử dụng và kích thước value. Không nên đưa dữ liệu nhạy cảm hoặc token bí mật vào key cache nếu không cần thiết.

### 2.2. Value có thể giữ object graph lớn

Value trong cache có thể giữ nhiều object gián tiếp: danh sách kết quả, byte array, ảnh, response đã deserialize, entity graph hoặc request context. Một entry không chỉ chiếm dung lượng của key và value object gốc.

```text
Cache Map
  |
  +--> Entry
         |
         +--> Key: tenant + query
         |
         +--> Value: SearchResult
                    |
                    +--> List<ResultItem>
                    |       +--> metadata
                    |       +--> payload byte[]
                    +--> debug/request context
```

Một cache giữ `SearchResult` có thể vô tình giữ request headers, authentication context hoặc dữ liệu payload lớn nếu value tham chiếu đến những object đó. Khi thiết kế cache, chỉ lưu dữ liệu cần tái sử dụng; tránh giữ toàn bộ object graph của request.

### 2.3. TTL không thay thế giới hạn dung lượng

TTL (time to live) giới hạn thời gian một entry được xem là còn hiệu lực. Tuy nhiên, TTL không phải lúc nào cũng đồng nghĩa entry được xóa ngay khi hết hạn. Một số cache chỉ dọn entry hết hạn khi có truy cập, khi maintenance chạy hoặc khi một chu kỳ cleanup diễn ra.

Nếu lượng key mới đến nhanh hơn quá trình dọn, nhiều entry hết hạn vẫn có thể tồn tại tạm thời trong cấu trúc nội bộ. Vì vậy, TTL nên đi cùng maximum size hoặc maximum weight và cơ chế maintenance phù hợp.

TTL cũng cần được chọn theo semantics dữ liệu. TTL quá dài làm tăng retention; TTL quá ngắn làm giảm hit rate và tăng tải lên database hoặc service nguồn.

### 2.4. Giới hạn theo số entry có thể chưa đủ

Giới hạn `maximumSize` kiểm soát số entry, nhưng mỗi value có thể có kích thước rất khác nhau. Một cache 10.000 entry với value nhỏ khác xa cache 10.000 entry chứa payload vài megabyte mỗi entry.

Khi kích thước value biến động, cân nhắc giới hạn theo weight hoặc byte ước lượng. Weight estimator cần tính những phần chính của object graph và được hiệu chỉnh bằng heap profiling. Không cần chính xác đến từng byte, nhưng phải đủ bảo thủ để ngân sách không bị vượt.

### 2.5. Cache dữ liệu lỗi và negative caching

Một số hệ thống cache cả kết quả không tìm thấy hoặc lỗi tạm thời để giảm tải nguồn. Nếu cache lỗi không có TTL ngắn hoặc policy riêng, một lỗi nhất thời có thể bị giữ lâu và làm hành vi phục vụ sai kéo dài.

Negative cache cần phân biệt loại kết quả, thời hạn và khả năng retry. Không lưu exception object có stack trace lớn hoặc toàn bộ request context trong cache nếu chỉ cần một mã lỗi nhỏ.

## 3. Thiết kế cache có ngân sách

Cache an toàn cần có giới hạn rõ ràng và metric để xác nhận giới hạn đó có phù hợp. Một policy phổ biến kết hợp maximum size/weight, expiry và eviction.

### 3.1. Các chính sách thường dùng

| Chính sách | Ý nghĩa | Điểm cần cân nhắc |
| --- | --- | --- |
| Maximum size | Giới hạn số entry | Không phản ánh chênh lệch kích thước value |
| Maximum weight | Giới hạn tổng trọng số ước lượng | Cần weight estimator hợp lý |
| TTL / expire-after-write | Entry hết hạn sau thời gian từ lúc ghi | Dữ liệu cập nhật thường xuyên vẫn có thể hết hạn |
| Expire-after-access | Entry hết hạn sau thời gian không được truy cập | Key nóng có thể sống rất lâu; vẫn cần max size |
| LRU | Loại entry ít được truy cập gần đây | Có thể không tối ưu với scan workload |
| LFU | Ưu tiên giữ entry có tần suất truy cập cao | Cần cân nhắc chi phí metadata và thay đổi pattern |
| Refresh | Làm mới entry trước hoặc sau khi hết hạn | Cần giới hạn refresh concurrency và xử lý lỗi |

Không có policy tốt nhất cho mọi cache. Chọn dựa trên pattern truy cập, chi phí tái tạo, yêu cầu freshness và ngân sách bộ nhớ.

### 3.2. Ví dụ cache giới hạn số entry

Với cache nhỏ, đơn giản, có thể minh họa LRU bằng `LinkedHashMap`:

```java
final class BoundedLruCache<K, V> {
    private static final int MAX_ENTRIES = 1_000;

    private final Map<K, V> entries = Collections.synchronizedMap(
            new LinkedHashMap<>(128, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                    return size() > MAX_ENTRIES;
                }
            });

    V get(K key) {
        return entries.get(key);
    }

    void put(K key, V value) {
        entries.put(key, value);
    }
}
```

Ví dụ này minh họa giới hạn entry và thứ tự truy cập, không phải cache production đầy đủ. `Collections.synchronizedMap` đồng bộ từng thao tác; khi duyệt map, caller phải đồng bộ trên map theo hợp đồng của wrapper. Cách này không cung cấp TTL, weight limit, statistics hoặc cơ chế tải value đồng thời hiệu quả.

Với ứng dụng production, nên cân nhắc thư viện cache đã được kiểm chứng, cấu hình maximum size/weight, expiry, eviction và statistics. Dù dùng thư viện nào, vẫn cần hiểu value được giữ bao lâu và hành vi khi cache đầy.

### 3.3. Cache value có tài nguyên cần đóng

Nếu value là file handle, socket, native buffer hoặc object `AutoCloseable`, eviction không chỉ là bỏ entry khỏi map. Owner cache phải xác định ai đóng value khi entry bị loại, khi cache clear và khi cache shutdown.

Không đóng value trong lúc borrower vẫn đang sử dụng. Có thể cần lease/reference count hoặc thiết kế cache chỉ lưu dữ liệu bất biến có thể tái tạo. Tránh cache resource có vòng đời phức tạp nếu lợi ích không đủ lớn.

### 3.4. Tránh cache giữ chính cache hoặc owner không cần thiết

Một value có thể tham chiếu ngược đến cache, service hoặc class loader. Khi đó, dù key bị loại, các reference vòng hoặc registry khác vẫn có thể giữ object graph. Heap dump cần lần theo GC roots để xác định đường giữ thực tế, không chỉ nhìn cache entry count.

## 4. Rò rỉ từ map và registry

Map là cấu trúc lưu trữ, không phải chính sách vòng đời. `HashMap`, `ConcurrentHashMap` hay `Collections.synchronizedMap` đều giữ key và value cho đến khi entry bị remove/clear hoặc map không còn reachable. Đổi sang map thread-safe không tự giải quyết retention.

### 4.1. Static map và singleton registry

Map tĩnh thường được giữ sống trong suốt vòng đời class loader hoặc ứng dụng:

```java
public final class RequestRegistry {
    private static final Map<String, RequestContext> ACTIVE = new ConcurrentHashMap<>();

    public static void register(String id, RequestContext context) {
        ACTIVE.put(id, context);
    }
}
```

Nếu không có thao tác unregister ở mọi đường hoàn tất, map sẽ giữ `RequestContext` và object graph của nó. Các request thành công, lỗi, timeout và cancellation đều cần đi qua cleanup tương ứng.

Một mẫu an toàn hơn là đăng ký và gỡ trong cùng lifecycle:

```java
ACTIVE.put(id, context);
try {
    process(context);
} finally {
    ACTIVE.remove(id);
}
```

Đây chỉ là mẫu cho công việc đồng bộ. Với task bất đồng bộ, chỉ remove khi task thực sự hoàn tất hoặc đã dừng truy cập context; không remove sớm rồi để task tiếp tục dùng dữ liệu không còn được quản lý.

### 4.2. Map lồng nhau và collection bên trong value

Một map có thể giữ collection tăng dần:

```java
Map<String, List<Event>> eventsByTenant = new ConcurrentHashMap<>();

void record(String tenantId, Event event) {
    eventsByTenant.computeIfAbsent(
            tenantId, ignored -> new ArrayList<>()).add(event);
}
```

Ngay cả khi số tenant ổn định, danh sách event trong từng value vẫn có thể tăng vô hạn. Cần quyết định dữ liệu nào cần giữ, số lượng tối đa, retention period và cơ chế archive/flush/remove.

Nếu chỉ cần tổng hợp số liệu, lưu counter hoặc aggregate thay vì giữ toàn bộ event object. Nếu cần lịch sử, chuyển dữ liệu sang storage bền vững có retention policy thay vì giữ tất cả trong heap.

### 4.3. Key có cardinality cao hoặc không được chuẩn hóa

Map có thể phình to do key khác nhau chỉ bởi chữ hoa/thường, khoảng trắng, thứ tự tham số hoặc giá trị ngẫu nhiên. Cần chuẩn hóa key theo semantics nghiệp vụ trước khi lưu. Không loại bỏ phần key có ý nghĩa chỉ để giảm số lượng; chuẩn hóa phải giữ tính đúng đắn.

Các key đến từ input bên ngoài nên được kiểm tra kích thước và định dạng. Tránh dùng nguyên văn payload lớn làm key vì map sẽ giữ chuỗi hoặc byte array đó sống lâu.

### 4.4. Listener, callback và subscription registry

Registry listener thường giữ reference đến listener; listener lại có thể giữ controller, UI/session, service hoặc class loader. Nếu subscriber kết thúc nhưng không unregister, cả graph có thể bị giữ lại.

Hợp đồng đăng ký nên trả về một handle có thể đóng:

```java
try (Subscription subscription = eventBus.subscribe(listener)) {
    runSession();
}
```

Khi scope kết thúc, subscription loại listener khỏi registry. Nếu subscription sống lâu hơn session, cần có owner riêng và thời điểm đóng rõ. Weak listener có thể phù hợp một số trường hợp, nhưng không thay thế hợp đồng unregister khi hệ thống cần bảo đảm listener còn sống trong lúc đăng ký.

### 4.5. WeakHashMap không phải giải pháp tự động

`WeakHashMap` dùng weak reference cho key để entry có thể bị loại khi key không còn được giữ mạnh ở nơi khác. Nhưng value vẫn được giữ mạnh. Nếu value tham chiếu ngược đến key, key vẫn reachable qua đường `map -> value -> key`, nên entry không biến mất như mong đợi.

Weak key cũng có thể bị thu hồi bất kỳ lúc nào sau khi không còn strong reference; điều này không phù hợp nếu ứng dụng cần bảo đảm entry tồn tại đến một thời điểm nghiệp vụ cụ thể. Hãy dùng weak map cho metadata gắn với lifetime object khi semantics phù hợp, không dùng để thay maximum size hoặc TTL của cache.

## 5. Rò rỉ từ hàng đợi không giới hạn

Queue không giới hạn cho phép producer tiếp tục thêm task ngay cả khi consumer không xử lý kịp. Khi tốc độ đến trung bình cao hơn tốc độ hoàn tất, backlog tăng. Mỗi phần tử queue giữ task, payload, closure, context và các object được tham chiếu từ chúng.

```text
Producer rate > Consumer rate
          |
          v
     Unbounded Queue
     [task][task][task][task][task] ---> Consumer
          |
          +--> payload, request context, byte[], String, result graph
          |
          +--> heap retained tăng theo backlog
```

Queue có thể không làm tăng số object được tạo trên mỗi giây, nhưng nó kéo dài thời gian sống của task và payload. Khi backlog đủ lớn, heap bị lấp bởi công việc chưa được xử lý.

### 5.1. Hàng đợi mặc định không giới hạn

Một số API tạo executor dùng queue không giới hạn. Ví dụ `Executors.newFixedThreadPool(n)` dùng số worker cố định cùng hàng đợi không giới hạn. Nếu task đến nhanh hơn tốc độ xử lý, số task chờ có thể tăng không giới hạn.

`LinkedBlockingQueue` khi tạo bằng constructor mặc định có capacity tối đa rất lớn (`Integer.MAX_VALUE`), nên về mặt vận hành thường được xem như unbounded queue. Queue có thể cạn heap trước khi chạm giới hạn capacity lý thuyết.

### 5.2. Task giữ payload lớn

Một task có thể giữ dữ liệu thông qua lambda hoặc anonymous class:

```java
byte[] payload = loadLargePayload();
executor.execute(() -> process(payload));
```

Nếu task nằm trong queue lâu, `payload` vẫn reachable qua closure. Nếu mỗi task giữ request context, parsed JSON hoặc danh sách kết quả, tổng retained heap có thể tăng rất nhanh.

Hãy cân nhắc đưa payload lớn sang storage tạm/durable queue và chỉ truyền reference nhỏ hoặc identifier; tuy nhiên, storage ngoài heap cũng cần budget, TTL và cleanup. Không chuyển vấn đề từ heap sang disk mà bỏ qua vòng đời dữ liệu.

### 5.3. Backlog có thể tạo vòng lặp quá tải

Khi queue dài, task cũ hết deadline nhưng vẫn được xử lý. Chúng có thể gọi downstream, timeout rồi retry, làm tải tăng thêm. Consumer càng chậm thì queue càng dài; retry càng nhiều thì thời gian xử lý hữu ích càng giảm.

Task hết hạn nên được bỏ qua hoặc hủy theo semantics phù hợp. Retry cần giới hạn số lần, backoff và jitter. Không retry một công việc đã hết deadline hoặc không còn giá trị với caller.

## 6. Định lượng queue growth và thời gian chờ

Định luật Little liên hệ số công việc trung bình trong hệ thống, tốc độ đến và thời gian ở trong hệ thống:

\[
L = \lambda \times W
\]

Trong đó:

- `L`: số công việc trung bình trong hệ thống.
- `λ`: tốc độ đến trung bình (task/giây).
- `W`: thời gian trung bình một task ở trong hệ thống (giây).

Ví dụ, nếu hệ thống nhận 200 task/giây và mỗi task mất trung bình 0,5 giây từ lúc đến đến lúc hoàn tất, số task trung bình trong hệ thống là khoảng 100. Nếu thời gian chờ tăng lên 5 giây trong khi tốc độ đến giữ nguyên, số task trung bình có thể tăng lên khoảng 1.000.

Định luật Little mô tả hệ thống ổn định với các giả định phù hợp; khi arrival rate liên tục cao hơn service rate, queue không có trạng thái ổn định và backlog tiếp tục tăng. Đây là tín hiệu cần backpressure hoặc giảm tải, không phải chỉ tăng dung lượng queue.

### 6.1. Ước lượng memory của queue

Một mô hình gần đúng:

\[
M_{queue} \approx N_{queued} \times M_{retained/task}
\]

`M_retained/task` cần tính cả task object, closure, payload và object graph chỉ được giữ qua task. Nếu task giữ chung một payload được chia sẻ, không cộng lặp object đó như thể mỗi task có bản sao độc lập. Heap dump giúp xác định retained graph thực tế.

Giới hạn queue theo số phần tử có thể chưa đủ nếu payload size thay đổi lớn. Với task có payload lớn, cần giới hạn theo tổng byte hoặc dùng semaphore/budget cho lượng dữ liệu đang được giữ.

## 7. Bounded queue và backpressure

Bounded queue đặt giới hạn số phần tử có thể chờ. Khi đầy, producer phải chờ, từ chối, chạy task tại thread gọi hoặc áp dụng chính sách khác. Đây là điểm kiểm soát để backlog không tăng vô hạn.

### 7.1. Ví dụ executor có queue hữu hạn

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

Ví dụ có 4 worker cơ bản, tối đa 8 worker và queue tối đa 200 task. Khi queue đầy và executor đã đạt maximum pool size, `AbortPolicy` ném `RejectedExecutionException`. Tầng gọi cần xử lý rejection bằng phản hồi quá tải, retry có giới hạn hoặc đưa việc vào durable queue có budget riêng.

Không sao chép các con số này làm cấu hình mặc định. Chọn worker count theo loại workload và CPU khả dụng; chọn queue capacity theo memory/task, thời gian chờ cho phép và burst dự kiến.

### 7.2. Các rejection policy

| Policy | Hành vi | Rủi ro/cách dùng |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Caller phải xử lý rõ; phù hợp khi cần báo quá tải |
| `CallerRunsPolicy` | Thread gọi thực hiện task | Tạo backpressure tự nhiên nhưng có thể làm chậm request thread hoặc event loop |
| `DiscardPolicy` | Bỏ task mới | Chỉ phù hợp với công việc có thể mất và đã có metric/cảnh báo |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit task mới | Có thể loại bỏ công việc quan trọng; cần semantics rõ |

Không chọn discard policy nếu task có side effect hoặc nghĩa vụ nghiệp vụ phải thực hiện. Với event quan trọng, dùng durable queue hoặc cơ chế xác nhận/acknowledgement phù hợp.

### 7.3. Backpressure ở tầng API

Khi queue gần đầy, service có thể:

- Giảm tốc độ nhận request.
- Từ chối sớm với mã quá tải phù hợp.
- Giới hạn concurrency theo tenant hoặc loại công việc.
- Tạm ngừng producer hoặc giảm batch size.
- Đưa task vào durable queue có quota và retention policy.
- Hạ cấp công việc tùy chọn để bảo vệ tác vụ ưu tiên.

Backpressure giúp tốc độ đến phù hợp với năng lực tiêu thụ. Tăng queue capacity chỉ trì hoãn thời điểm đầy nếu tốc độ đến dài hạn vẫn lớn hơn tốc độ xử lý.

## 8. Quản lý vòng đời task trong queue

Queue không chỉ cần giới hạn số lượng mà còn cần quản lý tuổi và trạng thái task.

### 8.1. Deadline và timeout

Mỗi task nên có deadline hoặc thời gian sống tối đa phù hợp với mục tiêu nghiệp vụ. Consumer cần kiểm tra task còn hiệu lực trước khi bắt đầu công việc tốn kém. Với task đã hết hạn, có thể loại bỏ hoặc đánh dấu timeout theo semantics.

Không dùng timeout để âm thầm bỏ một task cần bảo đảm thực thi. Cần ghi nhận trạng thái cuối, giải phóng payload/resource và cho caller biết kết quả phù hợp.

### 8.2. Cancellation và loại task khỏi queue

Hủy một `Future` không phải lúc nào cũng xóa task tương ứng khỏi queue ngay lập tức. Với `ThreadPoolExecutor`, có thể cần `remove()` hoặc `purge()` trong các trường hợp phù hợp, nhưng phải xem xét chi phí và race với task đang chạy.

Nếu task đã được lấy khỏi queue và đang thực thi, cancellation cần được truyền đến thao tác I/O hoặc công việc con. Resource chỉ được giải phóng khi không còn code sử dụng nó.

### 8.3. Retry không giới hạn

Retry queue có thể trở thành nguồn retention riêng. Một task lỗi được đưa lại queue vô hạn có thể giữ payload, exception và context lâu dài. Đặt maximum attempts, backoff, jitter, deadline và dead-letter policy. Nếu lỗi là vĩnh viễn (ví dụ dữ liệu không hợp lệ), retry chỉ làm queue lớn hơn.

### 8.4. Drain queue khi shutdown

Khi ứng dụng dừng, cần quyết định task đang chờ được hoàn tất, lưu bền vững hay loại bỏ. Không để queue giữ object sau khi executor và component đã dừng mà không có owner chịu trách nhiệm.

Shutdown nên ngừng nhận task mới, drain trong thời hạn cho phép, hủy hoặc chuyển task còn lại theo policy, rồi giải phóng payload và resource liên quan.

## 9. Map, cache và queue có thể kết hợp tạo leak

Một request có thể đi qua nhiều cấu trúc giữ dữ liệu:

```text
Request
  |
  +--> Cache key/value
  |
  +--> Registry map (requestId -> context)
  |
  +--> Work queue (task captures context)
  |
  +--> Retry queue (failure captures payload/exception)
```

Ngay cả khi registry đã remove requestId, task trong queue hoặc cache vẫn có thể giữ context. Ngược lại, task hoàn tất nhưng map không remove entry cũng có thể giữ dữ liệu. Phải lần theo toàn bộ object graph và owner, không chỉ sửa một collection nhìn thấy đầu tiên.

### 9.1. Ví dụ chuỗi retention

Một API nhận request, lưu context vào map, đưa task vào queue. Task gọi DB, nếu lỗi thì được thêm vào retry queue. Khi task thành công, code remove context khỏi map nhưng retry entry cũ vẫn giữ task và payload. Dữ liệu không thể được GC thu hồi cho đến khi retry entry bị xử lý hoặc loại bỏ.

Hãy xác định trạng thái task và điểm chuyển owner giữa queue, worker, retry store và registry. Mỗi lần chuyển phải có quy tắc xóa khỏi cấu trúc cũ và giải phóng dữ liệu không còn cần thiết.

### 9.2. Không lưu cả request trong cache

Cache chỉ nên lưu kết quả cần tái sử dụng. Tránh cache object service/request có tham chiếu đến toàn bộ context, security principal, servlet request, response buffer hoặc session. Chuyển thành DTO nhỏ, immutable và có kích thước dễ ước lượng.

## 10. Phát hiện leak bằng metrics

Metrics cho biết collection nào đang tăng và tăng trong điều kiện nào. Không có một metric đơn lẻ đủ để kết luận leak.

| Thành phần | Metrics nên theo dõi | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Cache | Entry count, estimated weight, hit/miss, eviction, load latency, expiry | Entry/weight tăng liên tục, eviction không xảy ra hoặc hit rate thấp |
| Map/registry | Size, insert/remove rate, tuổi entry, số entry theo trạng thái | Số entry hoàn tất nhưng không được remove |
| Queue | Depth, oldest task age, enqueue/dequeue rate, rejected count | Depth và oldest age tăng liên tục |
| Executor | Active threads, pool size, completed tasks, queue size, task duration | Worker bão hòa và completed rate thấp hơn submit rate |
| Heap | Used after GC, live set, allocation rate, GC CPU/pause | Live set tăng qua nhiều chu kỳ hoặc churn cao |
| Latency | p50/p95/p99, timeout, error, rejection | Tail latency tăng cùng backlog hoặc pool wait |
| Container | RSS, working set, memory limit, OOM events | RSS tăng dù heap used ổn định |

Theo dõi cả số lượng lẫn tuổi. Queue depth 500 có thể bình thường nếu task được xử lý nhanh; queue depth 100 với task cũ 10 phút có thể là dấu hiệu nghiêm trọng hơn.

### 10.1. Alert theo xu hướng

Alert hữu ích có thể dựa trên:

- Cache weight gần maximum trong thời gian kéo dài.
- Map registry có entry quá tuổi so với SLA.
- Queue oldest age vượt deadline.
- Enqueue rate liên tục cao hơn completion rate.
- Heap live set sau GC tăng qua nhiều cửa sổ.
- RSS tiến gần memory limit trong khi native/heap budget không giải thích được.

Ngưỡng nên được hiệu chỉnh theo tải bình thường và SLO. Tránh alert chỉ vì queue có phần tử hoặc cache đạt một tỷ lệ cao trong một mẫu đơn lẻ.

## 11. Phân tích heap dump và tìm GC roots

Khi metrics cho thấy retention bất thường, heap dump giúp xác định object nào còn sống và collection nào giữ chúng.

### 11.1. Histogram

Histogram cho biết số instance và shallow heap theo class. Một số class thường đáng chú ý:

- `java.util.HashMap$Node` hoặc node của collection tương ứng.
- `java.util.concurrent.ConcurrentHashMap$Node`.
- `java.util.ArrayList` và `java.lang.Object[]`.
- Task, Future, Runnable hoặc lambda-generated class.
- `byte[]`, `char[]`, `String` và domain object.

Histogram giúp tìm loại object tăng số lượng, nhưng không cho biết đầy đủ ai đang giữ chúng.

### 11.2. Dominator Tree và retained size

Dominator Tree tìm object chi phối object graph. Một static map có thể là dominator của hàng triệu entry và payload. Retained size giúp ước lượng lượng heap có thể thu hồi nếu object dominator không còn được giữ.

Trong Eclipse MAT, kiểm tra:

1. Histogram để tìm class có số lượng hoặc shallow heap lớn.
2. Dominator Tree để tìm collection giữ retained heap cao.
3. Paths to GC Roots để xác định static field, thread, queue hoặc owner giữ collection.
4. Group by class/package để phân biệt payload và cấu trúc collection.
5. So sánh hai heap dump ở các thời điểm khác nhau để thấy object graph nào tăng.

### 11.3. JFR để tìm nơi tạo object

Heap dump cho thấy object còn sống tại thời điểm chụp. JFR allocation events giúp tìm call site tạo object và tốc độ allocation. Kết hợp hai nguồn để trả lời cả “object nào còn sống” và “code nào tạo ra chúng”.

Nếu queue giữ task, JFR có thể cho thấy task/payload được tạo ở endpoint nào. Nếu cache phình do key cardinality cao, trace key construction và cache load path. Nếu map giữ listener, tìm nơi đăng ký và nơi đáng lẽ phải unregister.

## 12. Quy trình điều tra có thể lặp lại

Một quy trình thực tế:

1. **Ghi nhận baseline:** heap live set, cache size/weight, map size, queue depth, oldest task age, RSS và throughput.
2. **Tạo tải đại diện:** giữ tốc độ đến, payload, key cardinality và dependency latency ổn định.
3. **Quan sát xu hướng:** collection nào tăng, tăng theo request count hay theo thời gian, có giảm sau khi tải dừng không.
4. **Chụp heap dump:** lấy tại thời điểm bất thường và khi đã drain/ổn định nếu có thể.
5. **Tìm dominator:** xác định cache/map/queue hoặc root giữ retained heap lớn.
6. **Lần theo owner:** tìm code thêm entry/task và code phải remove/evict/complete.
7. **Tái hiện nhánh lỗi:** success, exception, timeout, cancellation, retry và shutdown.
8. **Sửa policy:** giới hạn size/weight, TTL, queue capacity, deadline hoặc cleanup.
9. **Đo lại:** so sánh live set, retained size, queue age, eviction, throughput và p95/p99.
10. **Theo dõi soak test:** xác nhận số lượng và memory ổn định qua nhiều chu kỳ tải.

Không chụp heap dump quá thường xuyên trong production nếu chưa đánh giá tác động. Heap dump có thể gây pause, I/O lớn, cần dung lượng đĩa và chứa dữ liệu nhạy cảm. Hãy bảo vệ file dump như dữ liệu production.

## 13. Ví dụ điều tra cache tăng không ngừng

Giả sử sau mỗi đợt tải, heap used sau GC không trở về mức nền. Dashboard cho thấy cache entry count tăng theo số request, trong khi hit rate thấp. Heap dump chỉ ra `ConcurrentHashMap` là dominator của nhiều `String` key và `Profile` value.

Các bước kiểm tra:

1. Xác định key có chứa request ID hoặc tham số ngẫu nhiên không.
2. Kiểm tra cache có maximum size/weight và TTL không.
3. Xác định value có giữ session hoặc request context không.
4. Đo số key duy nhất, hit/miss và estimated weight.
5. Kiểm tra cache có cần thiết cho pattern truy cập này không.

Hướng sửa có thể là chuẩn hóa key, loại trường biến thiên không cần thiết, lưu DTO nhỏ, đặt maximum weight và TTL phù hợp hoặc bỏ cache nếu dữ liệu gần như không được tái sử dụng. Sau sửa, chạy soak test và xác nhận entry count/retained heap đạt plateau.

## 14. Ví dụ điều tra queue backlog

Giả sử executor có 8 worker nhưng queue tăng từ vài trăm lên hàng chục nghìn task. Heap dump cho thấy mỗi task giữ một payload JSON và request context. p99 latency tăng, task cũ hết deadline nhưng vẫn tiếp tục chạy.

Điều tra:

1. So sánh enqueue rate và completion rate.
2. Xem worker có bão hòa CPU, block I/O hay chờ lock không.
3. Đo task duration và oldest task age.
4. Tính retained bytes trung bình trên mỗi task.
5. Kiểm tra downstream có bị giới hạn connection hoặc latency không.
6. Kiểm tra retry có tạo thêm task nhanh hơn consumer xử lý không.

Hướng sửa thường gồm bounded queue, admission control, deadline, retry có giới hạn và giảm payload được capture. Nếu cần lưu backlog dài hạn, chuyển sang durable queue có retention và quota; không giữ mọi task trong heap.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| `ConcurrentHashMap` không thể leak | Nó an toàn đồng thời nhưng vẫn giữ entry vô hạn nếu không remove/evict |
| TTL bảo đảm entry biến mất đúng thời điểm | Cleanup có thể lười hoặc chạy định kỳ; cần hiểu semantics và thêm size/weight limit |
| Cache hit rate cao luôn tốt | Cache có thể giữ quá nhiều dữ liệu hoặc value quá lớn |
| Map size ổn định nghĩa là heap ổn định | Value graph hoặc collection bên trong map vẫn có thể tăng |
| Queue lớn chỉ làm request chờ lâu hơn | Queue giữ task, payload và object graph trong heap |
| Tăng số worker luôn giải quyết queue | Downstream hoặc CPU có thể đã bão hòa; worker thêm có thể tăng contention |
| Gọi `System.gc()` sẽ xóa cache cũ | Reference còn trong cache/map/queue khiến object vẫn reachable |
| WeakHashMap tự giải quyết mọi cache leak | Value có thể tham chiếu ngược key; weak semantics không thay budget |
| Queue depth thấp luôn tốt | Cần xem oldest task age, throughput và khả năng chịu spike |

## 16. Nguyên tắc thực hành

- Mọi cache phải có chính sách giới hạn size hoặc weight, expiry và eviction phù hợp.
- Đánh giá cardinality và kích thước object graph trước khi cache key/value.
- Không cache request/session/context hoặc resource có vòng đời phức tạp nếu không có ownership rõ.
- Mọi map/registry cần có thao tác remove/unregister và được gọi ở success, failure, timeout, cancellation.
- Giới hạn collection bên trong map; số key ổn định không bảo đảm value không tăng.
- Dùng bounded queue cho task trong heap và chọn capacity theo memory/task cùng deadline.
- Theo dõi enqueue/dequeue rate, queue depth, oldest age và rejected count.
- Đặt backpressure, deadline và retry limit; tránh backlog và retry vô hạn.
- Phân biệt cache retention hợp lệ, backlog tạm thời, allocation churn và leak thực sự.
- Dùng heap dump, MAT dominator tree/GC roots và JFR allocation để tìm nơi giữ và nơi tạo object.
- Đo lại bằng soak test sau sửa để xác nhận live set và collection size đạt trạng thái ổn định.

Cache, map và queue chỉ an toàn khi vòng đời dữ liệu được quản lý cùng với cấu trúc lưu trữ. Cache cần budget và eviction; map/registry cần remove đúng mọi đường kết thúc; queue cần capacity, deadline và backpressure. Khi theo dõi số lượng, tuổi dữ liệu, retained heap và tốc độ thêm/xóa, rồi lần theo GC roots đến owner giữ object, có thể phân biệt leak với retention có chủ đích và sửa đúng nguồn gây tăng heap.
