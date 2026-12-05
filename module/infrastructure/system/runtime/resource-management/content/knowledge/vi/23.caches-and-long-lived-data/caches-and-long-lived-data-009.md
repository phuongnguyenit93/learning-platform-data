# Tránh khóa theo key hoặc bảng theo dõi tăng không giới hạn

## Mục tiêu

Ứng dụng thường cần đồng bộ công việc theo một key: chỉ cho một thread cập nhật một tài khoản tại một thời điểm, gộp các request cùng tải một cache entry, hoặc giữ trạng thái của các tác vụ đang chạy. Một cách làm dễ nghĩ tới là tạo một lock hoặc một record theo từng key rồi lưu trong ConcurrentHashMap.

Nếu key có số lượng lớn hoặc thay đổi liên tục, map đó có thể tăng mãi. Nếu xóa lock quá sớm, hai thread có thể dùng hai lock khác nhau cho cùng key và phá vỡ mutual exclusion. Nếu không xóa, bộ nhớ tăng theo số key từng xuất hiện. Những bảng theo dõi request, tenant, session, subscription hoặc metric label cũng có thể gặp vấn đề tương tự.

Thiết kế đúng cần tách hai mục đích:

- Đồng bộ tạm thời cho công việc đang chạy.
- Lưu trạng thái lâu dài hoặc cache theo một chính sách giới hạn rõ ràng.

Sau bài học, người học có thể:

- Giải thích vì sao map lock theo key có thể tăng không giới hạn.
- Nhận diện race condition khi xóa lock entry.
- Chọn striped lock, per-key lock có reference count hoặc single-flight.
- Quản lý ownership và lifecycle của lock entry.
- Giới hạn cache/registry bằng maximum size, weight, TTL và eviction.
- Phân biệt dữ liệu authoritative với bảng trạng thái tạm thời.
- Tránh high-cardinality metrics và tracking table theo từng request.
- Thiết kế cleanup an toàn, timeout và backpressure.
- Kiểm thử concurrent access, eviction và key churn.

Các ví dụ dùng Java concurrency API. Mẫu code là khung minh họa; cần điều chỉnh exception, timeout và API theo phiên bản JDK cùng contract của ứng dụng.

## 1. Vấn đề của lock map theo key

Một cách triển khai phổ biến là lưu lock theo key:

~~~java
ConcurrentHashMap<String, ReentrantLock> locks =
    new ConcurrentHashMap<>();

ReentrantLock lock = locks.computeIfAbsent(
    accountId,
    ignored -> new ReentrantLock()
);

lock.lock();
try {
    updateAccount(accountId);
} finally {
    lock.unlock();
}
~~~

Mẫu này tạo một lock cho mỗi key đã từng xuất hiện. Nếu key là account ID có tập hữu hạn và nhỏ, map có thể ổn định. Nếu key là request ID, URL tùy biến, user input hoặc tenant có churn cao, số lock có thể tăng theo tổng số key từng gặp.

Ví dụ một service xử lý 100.000 request khác nhau mỗi giờ. Nếu mỗi request tạo một key mới và lock map không xóa entry, sau vài ngày map có thể giữ hàng triệu lock dù không còn công việc nào dùng chúng.

Một lock object nhỏ vẫn có overhead: object header, map node, key reference, bucket capacity và metadata của ReentrantLock. Tổng chi phí tăng theo số key.

## 2. Vì sao xóa lock sau unlock không an toàn?

Một cách sửa tưởng như hợp lý:

~~~java
lock.lock();
try {
    updateAccount(accountId);
} finally {
    lock.unlock();
    locks.remove(accountId);
}
~~~

Đoạn này có race condition:

1. Thread A lấy lock L1 cho key K và bắt đầu làm việc.
2. Thread B lấy cùng L1 từ map rồi chờ lock.
3. A unlock L1 và xóa K khỏi map.
4. Thread C tới, không thấy K nên tạo lock L2.
5. B tiếp tục chạy với L1 trong khi C chạy với L2.

Hai thread B và C có thể cập nhật cùng key đồng thời. Việc xóa entry không biết rằng B đã lấy reference tới lock và đang chờ.

~~~text
Map[K] = L1
    |
    +-- Thread A owns L1
    +-- Thread B waits on L1
    |
Thread A unlocks and removes K
    |
Thread C creates Map[K] = L2
    |
Thread B enters L1  ||  Thread C enters L2
    |
Mutual exclusion is broken
~~~

Không xóa lock entry chỉ dựa trên việc thread hiện tại vừa unlock. Phải biết chắc không còn thread nào đang giữ hoặc chờ entry đó.

## 3. Chọn đúng cơ chế trước khi tạo lock theo key

Không phải mọi thao tác theo key đều cần một lock object riêng.

| Nhu cầu | Cơ chế thường phù hợp |
| --- | --- |
| Cập nhật map nguyên tử trong một thao tác ngắn | ConcurrentHashMap.compute/merge |
| Chấp nhận khóa chéo giữa một số key | Striped locks |
| Cần lock riêng chính xác cho từng key | Registry có reference count/lifecycle |
| Gộp nhiều request cùng tải một kết quả | Single-flight bằng CompletableFuture |
| Giới hạn số tác vụ đang chạy | Semaphore hoặc bounded executor |
| Lưu dữ liệu lâu dài theo key | Cache có giới hạn hoặc storage có retention |
| Đồng bộ giữa nhiều JVM | Database constraint, atomic operation hoặc distributed lock có fencing |

Chọn cơ chế theo invariant cần bảo vệ. Lock chỉ giải quyết mutual exclusion trong phạm vi mà nó tồn tại; nó không tự giới hạn số key, số request hay lượng dữ liệu được giữ.

## 4. Striped lock: số lock cố định, key ánh xạ vào stripe

Striped lock dùng một tập lock có kích thước cố định. Mỗi key được ánh xạ vào một stripe bằng hash:

~~~java
public final class StripedLocks {
    private final ReentrantLock[] stripes;

    public StripedLocks(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }
        this.stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public ReentrantLock forKey(Object key) {
        Objects.requireNonNull(key, "key");
        int index = Math.floorMod(key.hashCode(), stripes.length);
        return stripes[index];
    }
}
~~~

Sử dụng:

~~~java
ReentrantLock lock = stripedLocks.forKey(accountId);
lock.lock();
try {
    updateAccount(accountId);
} finally {
    lock.unlock();
}
~~~

Số lock luôn cố định. Hai key khác nhau có thể ánh xạ vào cùng stripe và phải chờ nhau, nhưng cùng một key ổn định luôn ánh xạ vào cùng lock.

### Ưu điểm

- Bộ nhớ cho lock registry có giới hạn rõ ràng.
- Không cần xóa lock entry.
- Không có race do xóa lock trong khi thread khác đang chờ.
- Dễ kiểm soát và vận hành.

### Đánh đổi

- Hash collision tạo contention giữa các key không liên quan.
- Ít stripe hơn làm tăng false contention.
- Quá nhiều stripe vẫn tăng memory và không nhất thiết tăng throughput.
- Key phải có hashCode ổn định trong suốt thời gian dùng.

Chọn stripe count bằng benchmark và mức concurrency dự kiến. Không mặc định một stripe cho mỗi key.

## 5. Hash key phải ổn định và được chuẩn hóa

Nếu key thay đổi hashCode sau khi được sử dụng, cùng một logical key có thể ánh xạ sang stripe khác hoặc không tìm được entry trong map.

Tránh:

- Dùng object mutable làm key.
- Dùng array mà không có equals/hashCode theo nội dung.
- Để key phụ thuộc vào field thay đổi theo thời gian.
- Dùng URL chưa chuẩn hóa nếu nhiều biểu diễn tương đương có thể xuất hiện.
- Dùng chuỗi đầu vào không giới hạn độ dài.

Chuẩn hóa key tại boundary: trim hoặc canonicalize theo quy tắc nghiệp vụ, giới hạn độ dài và xác thực tập ký tự. Không gộp hai key khác nhau về mặt nghiệp vụ chỉ để giảm số entry.

## 6. Per-key lock chính xác cần quản lý số người dùng

Nếu các key khác nhau phải chạy song song và không thể chấp nhận false contention, có thể dùng registry per-key. Entry cần theo dõi số caller đã lấy reference tới lock, gồm cả caller đang giữ và đang chờ.

Quy tắc lifecycle:

1. Tăng số người dùng entry một cách nguyên tử trước khi chờ lock.
2. Lấy lock và chạy critical section.
3. Unlock sau khi hoàn tất.
4. Giảm số người dùng một cách nguyên tử.
5. Chỉ xóa entry khi số người dùng bằng 0 và entry trong map vẫn đúng object đó.

Ví dụ:

~~~java
final class LockEntry {
    final ReentrantLock lock = new ReentrantLock();
    // Chỉ đọc/ghi bên trong ConcurrentHashMap.compute(key, ...).
    int users;
}

final class KeyedLockRegistry<K> {
    private final ConcurrentHashMap<K, LockEntry> entries =
        new ConcurrentHashMap<>();

    <T> T withLock(K key, Callable<T> action) throws Exception {
        LockEntry entry = entries.compute(key, (ignored, current) -> {
            LockEntry selected =
                current == null ? new LockEntry() : current;
            selected.users++;
            return selected;
        });

        boolean acquired = false;
        try {
            entry.lock.lockInterruptibly();
            acquired = true;
            return action.call();
        } finally {
            try {
                if (acquired) {
                    entry.lock.unlock();
                }
            } finally {
                entries.compute(key, (ignored, current) -> {
                    if (current != entry) {
                        return current;
                    }
                    entry.users--;
                    return entry.users == 0 ? null : entry;
                });
            }
        }
    }
}
~~~

Đây là một mẫu tối giản để minh họa lifecycle. Trong triển khai thực tế cần xử lý key null, exception policy, cancellation, timeout và kiểm thử contention. Không đưa I/O hoặc logic nghiệp vụ vào callback compute; callback chỉ tăng/giảm reference count và chọn entry.

### Vì sao phải tăng users trước khi lock?

Một thread đang chờ lock cũng đã giữ reference tới entry. Nếu chỉ đếm thread đang sở hữu lock, thread cuối cùng unlock có thể xóa entry trong khi waiter vẫn đang đợi. Tăng users trước khi chờ giúp waiter ngăn entry bị xóa.

### Vì sao dùng remove có kiểm tra identity?

Việc xác nhận current == entry bảo đảm thao tác cleanup chỉ tác động tới đúng entry mà caller đã lấy. Nếu một entry mới đã được cài vào map, cleanup cũ không được xóa nó.

### Vì sao cleanup nằm trong finally lồng nhau?

Ngay cả khi unlock phát sinh lỗi, bước giảm users vẫn phải được thực hiện. Với lock được sử dụng đúng, unlock bởi owner thường thành công; cấu trúc finally lồng nhau bảo vệ cleanup trước ngoại lệ.

## 7. Không thực hiện công việc chậm trong ConcurrentHashMap.compute

compute và computeIfAbsent có thể thực thi mapping function trong vùng đồng bộ nội bộ của map. Callback dài có thể làm các thao tác khác bị chặn, đặc biệt khi chúng va vào cùng bin.

Không làm các việc sau bên trong callback:

- Gọi HTTP hoặc JDBC.
- Chờ Future.
- Đọc file hoặc thực hiện I/O.
- Lấy lock khác có thứ tự không rõ ràng.
- Chạy thuật toán tốn CPU.
- Gọi lại map một cách đệ quy với key có thể xung đột.

Chỉ tạo object nhỏ hoặc cập nhật trạng thái cục bộ. Tách phần khởi chạy công việc ra khỏi thao tác cài entry.

## 8. Tránh dùng String.intern() làm lock registry

Mẫu:

~~~java
synchronized (accountId.intern()) {
    updateAccount(accountId);
}
~~~

Không nên dùng intern pool như registry khóa nghiệp vụ:

- String intern có phạm vi chia sẻ rộng hơn component.
- Code khác trong cùng JVM có thể vô tình đồng bộ trên cùng chuỗi.
- Key do người dùng kiểm soát có thể làm tăng số chuỗi intern.
- Ranh giới ownership và cleanup không rõ.
- Không có quota hoặc chính sách lifecycle theo nghiệp vụ.

Dùng striped lock hoặc registry được sở hữu rõ ràng thay vì dựa vào global intern pool.

## 9. Tránh synchronized trên object key do caller cung cấp

Mẫu:

~~~java
synchronized (key) {
    update(key);
}
~~~

Chỉ đồng bộ trên identity của object, không phải equality của logical key. Hai object String khác nhau có cùng nội dung vẫn là hai monitor khác nhau. Ngược lại, code bên ngoài có thể đồng bộ trên cùng object và gây contention không dự kiến.

Dùng lock object thuộc về component hoặc striped lock. Không dùng object đầu vào của caller làm monitor chia sẻ.

## 10. Single-flight: gộp công việc trùng key đang chạy

Một trường hợp thường bị nhầm với per-key locking là cache stampede: nhiều request cùng yêu cầu một key chưa có trong cache và cùng tải dữ liệu từ upstream.

Single-flight giữ một Future cho mỗi key đang được tải. Request đầu tiên khởi chạy công việc; request tiếp theo nhận cùng kết quả đang chạy thay vì tạo thêm công việc.

Map chỉ chứa các operation đang in-flight, không phải toàn bộ key từng được truy cập.

Chỉ gộp request khi cùng key đồng nghĩa với cùng dữ liệu và cùng phạm vi quyền truy cập. Nếu kết quả phụ thuộc tenant, user, locale, credential hoặc consistency level, các yếu tố đó phải nằm trong key chuẩn hóa hoặc phải dùng luồng tải riêng. Kết quả được chia sẻ nên bất biến; nếu là object mutable, trả bản sao hoặc cung cấp API chỉ đọc để caller này không làm thay đổi dữ liệu caller khác nhận được.


~~~text
Request A for key K ----+
Request B for key K ----+----> one in-flight future ----> load K
Request C for key K ----+              |
                                       +---- shared result
~~~

## 11. Ví dụ single-flight với CompletableFuture

~~~java
final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();
    private final Executor executor;

    SingleFlight(Executor executor) {
        this.executor = executor;
    }

    CompletableFuture<V> loadOnce(
            K key,
            Function<K, V> loader) {
        CompletableFuture<V> candidate = new CompletableFuture<>();
        CompletableFuture<V> existing =
            inFlight.putIfAbsent(key, candidate);

        if (existing != null) {
            // Trả dependent stage để cancellation của caller
            // không hủy future dùng chung cho những caller khác.
            return existing.thenApply(value -> value);
        }

        try {
            executor.execute(() -> {
                try {
                    candidate.complete(loader.apply(key));
                } catch (Throwable failure) {
                    candidate.completeExceptionally(failure);
                    if (failure instanceof Error) {
                        throw (Error) failure;
                    }
                } finally {
                    inFlight.remove(key, candidate);
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, candidate);
            candidate.completeExceptionally(rejected);
        }

        return candidate.thenApply(value -> value);
    }
}
~~~

Mẫu này cần được kiểm tra với executor và loader thực tế. Nếu loader cần trả checked exception, hãy bọc hoặc định nghĩa functional interface phù hợp. Nếu kết quả được ghi vào cache, ghi cache trước khi complete future để request kế tiếp không thấy cache miss ngay sau khi in-flight kết thúc.

### Vì sao remove(key, candidate)?

Map có thể đã chứa một operation mới cho cùng key khi cleanup chạy trong các thiết kế phức tạp hơn. Xóa theo cả key và value bảo đảm cleanup chỉ xóa đúng future mà operation này đã đăng ký.

### Vì sao map không trở thành cache?

Sau khi load thành công hoặc thất bại, entry được xóa. Kết quả lâu dài phải được lưu ở cache riêng với maximum size/weight và expiration policy.

## 12. Single-flight cần timeout và giới hạn in-flight

Nếu loader bị treo, future không hoàn tất và entry vẫn ở map. Single-flight vì thế cần:

- Deadline hoặc timeout cho loader.
- Cancellation hoặc cơ chế dừng công việc phù hợp.
- Bounded executor/queue.
- Giới hạn tổng in-flight operations.
- Metric cho số operation, tuổi operation và timeout.
- Cleanup khi executor từ chối.

Một semaphore có thể giới hạn số loader mới được phép khởi chạy. Nếu không lấy được permit, từ chối hoặc chờ theo deadline. Không để số Future chờ tăng không giới hạn.

Không dùng timeout để xóa entry trong khi công việc cũ vẫn có thể chạy và thay đổi trạng thái. Nếu timeout chỉ làm caller ngừng chờ nhưng loader vẫn tiếp tục, entry và resource của loader phải còn được quản lý cho tới khi nó thực sự kết thúc.

## 13. Cancellation của một caller không nhất thiết hủy công việc dùng chung

Trong single-flight, nhiều caller cùng chờ một future. Nếu một caller hủy future gốc, tất cả caller khác có thể bị ảnh hưởng.

Có thể trả dependent future cho từng caller để cancellation của một caller không tự động hủy future nguồn. Tuy nhiên, điều đó không giải quyết mọi chính sách cancellation:

- Nếu không còn caller nào quan tâm, có thể cân nhắc hủy loader.
- Nếu loader đã tạo side effect, hủy có thể không đảo ngược side effect.
- Nếu một caller hết deadline, các caller khác có thể vẫn cần kết quả.
- Cleanup tài nguyên phải thuộc về loader, không thuộc về caller bất kỳ.

Định nghĩa rõ ai sở hữu operation dùng chung và điều kiện dừng nó.

## 14. computeIfAbsent không phải nơi để chạy tải dữ liệu chậm

Mẫu dễ gây vấn đề:

~~~java
values.computeIfAbsent(key, k -> remoteClient.fetch(k));
~~~

Mapping function thực hiện remote call trong khi map đang xử lý phép tính cho key. Một upstream chậm có thể làm thao tác cập nhật map bị giữ lâu. Exception cũng làm mapping không được lưu và request sau có thể lặp lại công việc.

Nếu cần single-flight, cài placeholder Future bằng putIfAbsent trước, rồi chạy công việc ngoài map callback. Nếu cần cache kết quả, dùng cache library có loading semantics hoặc phối hợp cache với in-flight map.

## 15. Tách lock registry, in-flight map và cache dữ liệu

Ba bảng này có lifecycle khác nhau:

| Cấu trúc | Lưu gì? | Khi nào xóa? |
| --- | --- | --- |
| Lock registry | Lock entry và số caller đang dùng/chờ | Khi không còn holder hoặc waiter |
| In-flight map | Future của operation đang chạy | Khi operation thực sự hoàn tất |
| Cache | Kết quả có thể tái sử dụng | Theo maximum size/weight, TTL và invalidation |

Không dùng một map cho cả ba mục đích. Một cache có thể evict entry trong khi lock còn waiter; một lock map có thể giữ kết quả quá lâu; một in-flight map có thể trở thành cache nếu quên remove.

## 16. Không dùng cache eviction để xóa lock đang hoạt động

Cache library thường có maximumSize hoặc expiration. Cơ chế này phù hợp với dữ liệu có thể tải lại, nhưng không tự động an toàn cho lock entry.

Nếu cache evict lock L1 trong lúc thread A đang giữ và thread B đang chờ, thread C có thể tạo L2 cho cùng key. B và C sau đó chạy song song.

Vì vậy:

- Không đặt per-key lock object trong cache có eviction tùy ý.
- Không dùng TTL để xóa lock khi chưa biết holder/waiter count.
- Dùng striped lock nếu cần bound cứng mà không cần lock riêng từng key.
- Dùng registry có reference count nếu cần per-key isolation chính xác.

TTL của lock entry không thay thế lifecycle tracking.

## 17. Cache và registry dữ liệu cần giới hạn rõ ràng

Một ConcurrentHashMap giữ strong reference tới key và value. Nếu không remove, key và toàn bộ object graph mà value tham chiếu có thể sống lâu hơn dự kiến.

Những bảng dễ tăng không giới hạn:

- Request ID đã từng xử lý.
- User ID hoặc tenant ID có trạng thái tạm.
- URL hoặc query string.
- Session/subscription đã kết thúc.
- Retry/deduplication marker.
- Future của công việc đã hoàn tất.
- Per-key counter hoặc timer.
- Error map lưu mọi exception.
- Listener registry không unregister.

Mỗi bảng phải có câu trả lời cho bốn câu hỏi:

1. Ai tạo entry?
2. Ai sở hữu và cập nhật entry?
3. Sự kiện nào kết thúc lifecycle?
4. Chính sách nào giới hạn số entry và tổng memory?

Nếu không trả lời được, bảng có nguy cơ trở thành long-lived memory leak.

## 18. Bounded cache: maximum size và maximum weight

Cache dữ liệu có thể tái tạo nên có giới hạn cứng:

- Maximum size giới hạn số entry.
- Maximum weight giới hạn tổng trọng số ước lượng.
- Expire after access loại entry không được dùng trong một khoảng thời gian.
- Expire after write giới hạn tuổi kể từ lần ghi.
- Explicit invalidation loại entry khi dữ liệu thay đổi.

Ví dụ với Caffeine:

~~~java
Cache<String, Value> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterAccess(Duration.ofMinutes(10))
    .recordStats()
    .build();
~~~

Đây là ví dụ cho cache dữ liệu có thể tải lại, không phải lock registry. Chọn maximum size dựa trên memory budget, kích thước trung bình của key/value và hit rate mục tiêu.

Nếu entry có kích thước khác nhau nhiều, maximumWeight với weigher có thể phản ánh memory budget tốt hơn maximumSize. Weight thường là ước lượng; cần tính overhead của map node, key, object graph và allocator.

## 19. TTL đơn lẻ không bảo đảm giới hạn memory

Expire after access có thể giữ entry vô thời hạn nếu nó liên tục được truy cập. Expire after write cũng có thể để lại số lượng lớn entry mới được tạo trong một burst cho tới khi hết TTL.

TTL không phải hard cap cho cardinality.

Kết hợp:

- Maximum size hoặc maximum weight.
- TTL theo semantics dữ liệu.
- Cleanup theo thời gian.
- Giới hạn tốc độ tạo key mới.
- Admission policy cho key hiếm hoặc không đáng cache.

Nếu key có thể được tạo với tốc độ cao, ngay cả TTL ngắn cũng có thể tạo peak memory lớn trước khi hết hạn.

## 20. Cleanup phải theo đúng lifecycle

Các entry có thể được dọn khi:

- Request kết thúc.
- Subscription bị cancel hoặc disconnect.
- Session hết hạn.
- In-flight operation hoàn tất.
- Lease/reference count về 0.
- Cache entry bị invalidated hoặc evicted.
- Tenant hoặc component bị đóng.

Cleanup phải idempotent nếu có thể được gọi từ nhiều đường: normal completion, timeout, cancellation, shutdown và error handling.

Với registry có resource cần close, cần xác định component nào gọi close và xử lý exception. Không chạy cleanup nặng đồng bộ bên trong callback của cache hoặc map nếu callback đó giữ lock nội bộ.

## 21. Xóa entry có kiểm tra value để tránh xóa nhầm

Khi map có thể thay entry mới cho cùng key, dùng conditional remove:

~~~java
map.remove(key, expectedValue);
~~~

Thay vì:

~~~java
map.remove(key);
~~~

Ví dụ một tác vụ cũ kết thúc muộn. Trong lúc đó, entry mới cho key đã được tạo. Xóa theo key đơn thuần có thể xóa nhầm entry mới. Xóa theo key và expected value chỉ xóa entry cũ nếu nó vẫn là mapping hiện tại.

Conditional remove hữu ích cho in-flight map, registry có generation và trạng thái retry. Nó không tự giải quyết lifecycle; vẫn cần bảo đảm entry cũ không còn owner sử dụng.

## 22. Scheduled cleanup không thay thế hard bound

Một số registry dùng scheduler quét entry hết hạn định kỳ. Cách này có thể phù hợp khi số entry có giới hạn và thời gian cleanup chấp nhận được.

Rủi ro:

- Entry đã hết hạn nhưng vẫn chiếm memory tới lần sweep tiếp theo.
- Một đợt tạo key lớn có thể tăng memory mạnh trước sweep.
- Sweep toàn map tạo CPU spike hoặc lock contention.
- Scheduler bị dừng thì entry không được dọn.
- Cleanup quá thường xuyên lại tạo overhead.

Dùng maximum size/weight làm hard bound, TTL làm chính sách freshness và scheduled cleanup như cơ chế thu gom bổ sung. Với bảng rất lớn, cân nhắc cleanup theo batch hoặc timing wheel thay vì quét toàn bộ mỗi chu kỳ.

## 23. Bảng theo dõi request không nên lưu mọi request mãi mãi

Một số ứng dụng lưu request ID để chống xử lý trùng:

~~~java
processedRequests.put(requestId, Boolean.TRUE);
~~~

Nếu không có expiration hoặc giới hạn, map tăng theo tổng số request đã xử lý.

Chọn nơi lưu theo yêu cầu:

- Idempotency key cần bảo đảm qua restart hoặc nhiều instance: lưu trong database/Redis với TTL và unique constraint phù hợp.
- Dedupe trong một khoảng ngắn và một process: bounded cache có TTL có thể đủ.
- Chống replay theo nghiệp vụ: retention phải theo security/business policy, không được xóa sớm chỉ để giảm memory.
- Metric request count: dùng counter aggregate, không lưu một entry cho từng request ID.

Không dùng một ConcurrentHashMap trong heap làm kho idempotency lâu dài nếu yêu cầu vượt qua restart hoặc nhiều JVM.

## 24. Subscription và listener registry

Registry listener thường giữ strong reference tới subscriber. Nếu subscriber disconnect nhưng không unregister, object graph của nó có thể tiếp tục được giữ trong memory.

API đăng ký nên trả về handle có thể đóng:

~~~java
interface Registration extends AutoCloseable {
    @Override
    void close();
}

Registration registration = eventBus.subscribe(handler);
try {
    runSession();
} finally {
    registration.close();
}
~~~

Handle làm rõ ownership: component đăng ký chịu trách nhiệm unregister khi lifecycle kết thúc. Nếu framework có lifecycle callback, gắn unregister vào callback đó.

Weak reference có thể giúp tránh giữ subscriber trong một số thiết kế, nhưng không thay thế explicit unregister. Weak reference làm semantics khó dự đoán và không phù hợp nếu subscription phải tồn tại cho tới khi close.

## 25. Per-key counter và bảng theo dõi tăng không giới hạn

Map đếm theo user, URL hoặc request ID có thể trở thành một bản sao của toàn bộ lịch sử traffic:

~~~java
ConcurrentHashMap<String, LongAdder> counts = new ConcurrentHashMap<>();
counts.computeIfAbsent(key, ignored -> new LongAdder()).increment();
~~~

Nếu key cardinality không giới hạn, số LongAdder và map entry cũng tăng không giới hạn.

Thay thế tùy nhu cầu:

- Counter aggregate theo loại sự kiện.
- Top-N key dùng thuật toán bounded heavy-hitter.
- Sampling một phần key.
- Cửa sổ thời gian có giới hạn.
- Bounded cache nếu cần giữ số liệu gần đây.
- Storage phân tích riêng nếu cần lịch sử dài hạn.

Không lưu toàn bộ key chỉ để tìm top key. Một cấu trúc top-N phải có giới hạn số entry và chính sách thay thế.

## 26. Metrics label có cardinality cao

Không đưa các giá trị sau vào label của metric nếu chúng có thể thay đổi gần như mỗi request:

- Request ID.
- User ID.
- Session ID.
- Email hoặc account ID.
- Full URL có query string.
- SQL parameter hoặc exception message.
- Arbitrary tenant-provided key.

Mỗi tổ hợp label có thể tạo một time series mới. Hàng triệu key có thể làm hệ thống monitoring tăng memory, storage, ingestion cost và query latency.

Dùng label có tập giá trị nhỏ:

- service
- operation
- route template
- status class
- region
- workload class
- outcome

Ví dụ thay vì label full URL /orders/12345?token=..., dùng route template /orders/{id}. Dữ liệu chi tiết cần điều tra nên nằm trong trace hoặc log có sampling và retention riêng.

## 27. Bounded top-N và sampling

Khi cần biết key nào tạo tải cao, có thể giữ top-N thay vì mọi key.

Các lựa chọn:

- Space-Saving hoặc Count-Min Sketch để ước lượng heavy hitters.
- Reservoir sampling để lấy mẫu sự kiện.
- Ring buffer với số phần tử cố định.
- Windowed aggregation theo phút hoặc giờ.
- Top-N theo route template hoặc tenant tier thay vì raw ID.

Các cấu trúc xác suất có thể trả kết quả xấp xỉ. Ghi rõ sai số và semantics; không dùng chúng cho quyết định nghiệp vụ cần chính xác tuyệt đối như authorization hoặc billing.

## 28. Lock theo key chỉ có hiệu lực trong một JVM

Striped lock hoặc per-key lock registry chỉ đồng bộ thread trong cùng process. Nếu service có nhiều replica, mỗi JVM có bộ lock riêng.

Ví dụ hai instance cùng xử lý account A:

~~~text
Instance 1: lock(A) -> L1
Instance 2: lock(A) -> L2

L1 and L2 are unrelated JVM objects.
~~~

Nếu invariant cần bảo vệ trên toàn cluster, dùng cơ chế ở nơi trạng thái được chia sẻ:

- Unique constraint hoặc optimistic version trong database.
- Atomic update/compare-and-set ở datastore.
- Idempotency key được lưu bền vững.
- Distributed lock có lease và fencing token khi thật sự cần.

Distributed lock cần xử lý lease hết hạn, client pause, network partition và owner cũ tiếp tục chạy. Fencing token hoặc version monotonic giúp resource bên dưới từ chối owner cũ sau khi lock đã được cấp cho owner mới.

Không dùng local lock rồi giả định nó bảo vệ dữ liệu qua nhiều replica.

## 29. Không giữ lock trong khi chờ I/O hoặc công việc dài

Critical section càng dài, contention càng lớn. Tránh giữ lock theo key trong khi:

- Gọi HTTP/JDBC.
- Chờ Future hoặc queue.
- Đọc file lớn.
- Thực hiện sleep/retry.
- Chờ người dùng hoặc message broker.
- Chạy công việc CPU nặng không cần bảo vệ bởi lock.

Nếu cần serialize một quy trình gồm nhiều bước, hãy xác định phần trạng thái thật sự cần bảo vệ. Có thể đọc state/version, làm I/O bên ngoài lock, rồi dùng compare-and-set hoặc optimistic check để commit.

Nếu buộc phải giữ lock trong thời gian dài, đặt timeout, đo lock wait/hold duration và có chính sách cancellation rõ ràng.

## 30. Lock ordering và deadlock

Nếu một thao tác cần lock nhiều key, các thread có thể lấy theo thứ tự khác nhau:

- Thread A lấy lock(K1), rồi chờ K2.
- Thread B lấy lock(K2), rồi chờ K1.

Để giảm deadlock:

- Chuẩn hóa thứ tự key trước khi acquire nhiều lock.
- Dùng một thứ tự tổng nhất quán, ví dụ sort theo canonical key.
- Dùng tryLock với deadline nếu phù hợp.
- Không gọi callback bên ngoài khi đang giữ nhiều lock.
- Giữ critical section ngắn.

Với striped locks, hai key có thể ánh xạ cùng stripe. Nếu lấy nhiều stripe, loại trùng và sắp theo index trước khi acquire để tránh tự khóa lặp hoặc thứ tự không nhất quán.

## 31. Timeout và interruption khi chờ lock

Không để thread chờ lock vô hạn nếu request có deadline. ReentrantLock hỗ trợ:

- lockInterruptibly() để phản ứng với interrupt.
- tryLock() để không chờ.
- tryLock(timeout, unit) để chờ trong thời hạn.

Ví dụ:

~~~java
if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    throw new TimeoutException("Timed out waiting for key lock");
}
try {
    update();
} finally {
    lock.unlock();
}
~~~

Nếu method bị interrupt, giữ semantics của interrupt. Đừng bắt InterruptedException rồi bỏ qua; thường cần propagate hoặc khôi phục interrupt flag tùy API.

Timeout lock không tự rollback side effect. Chỉ timeout trước khi vào critical section; nếu công việc đã bắt đầu thì cần cancellation/transaction policy riêng.

## 32. Giới hạn số key mới và chống key churn

Ngay cả bounded cache cũng có thể bị churn: key mới liên tục đẩy key cũ ra, làm hit rate thấp và CPU tăng.

Biện pháp:

- Xác thực key và giới hạn độ dài.
- Giới hạn số key mới mỗi tenant hoặc mỗi client.
- Áp dụng rate limit.
- Bỏ qua cache với key có khả năng chỉ dùng một lần.
- Dùng admission policy để chỉ cache key có reuse.
- Giới hạn số in-flight operation và số waiter.

Không cho user input tùy ý tạo lock, future, cache entry hoặc metric series mà không có budget.

## 33. Quan sát lock registry và tracking table

Metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| registry_entries | Số entry hiện tại |
| registry_entries_created_total | Tổng entry được tạo |
| registry_entries_removed_total | Tổng entry được xóa |
| in_flight_operations | Số operation đang chạy |
| in_flight_oldest_age_seconds | Tuổi operation lâu nhất |
| lock_wait_seconds | Thời gian chờ lock |
| lock_hold_seconds | Thời gian giữ lock |
| lock_timeouts_total | Số lần timeout khi chờ |
| cache_size / cache_weight | Quy mô cache |
| cache_evictions_total | Số entry bị evict |
| cache_hit_ratio | Tỷ lệ hit/miss |
| rejected_new_keys_total | Số key mới bị từ chối |

Không xuất raw key thành label. Đếm aggregate theo registry name, operation hoặc tenant tier. Nếu cần tìm key bất thường, dùng log/trace có sampling và giới hạn retention.

Theo dõi xu hướng entry count cùng creation/removal rate. Một registry có 100.000 entry ổn định có thể là thiết kế có cap; registry tăng liên tục và không có removal là dấu hiệu cần điều tra.

## 34. Chẩn đoán khi registry tăng không ngừng

Khi heap hoặc entry count tăng:

1. Xác định map/registry nào chiếm memory.
2. Đếm số key distinct theo thời gian.
3. Kiểm tra key source: request ID, URL, tenant, session hay business ID.
4. Kiểm tra đường kết thúc lifecycle và remove.
5. Xác định entry có giữ object graph lớn hoặc callback không.
6. Phân biệt lock entry, in-flight operation, cache value và telemetry.
7. Kiểm tra task treo, Future chưa hoàn tất hoặc subscription chưa unregister.
8. Xem TTL có refresh theo access hay không.
9. Xác nhận có maximum size/weight thực sự.
10. Áp dụng cap hoặc lifecycle cleanup rồi load test lại.

Không xóa toàn bộ registry đang hoạt động chỉ để giảm heap. Với lock map, việc đó có thể tạo hai lock cho cùng key. Với in-flight map, nó có thể cho phép tải trùng trong khi operation cũ vẫn chạy.

## 35. Kiểm thử concurrency và lifecycle

Kiểm thử nên bao gồm:

1. Nhiều thread cập nhật cùng key; xác nhận critical section không chạy đồng thời.
2. Nhiều key khác nhau; đo false contention của striped lock.
3. Thread bị interrupt khi đang chờ lock; xác nhận reference count được giảm.
4. Thread giữ lock lỗi; xác nhận unlock và cleanup chạy.
5. Thread waiter tồn tại trong khi owner unlock; xác nhận entry không bị xóa sớm.
6. Single-flight nhận nhiều request cùng key; chỉ một loader được chạy.
7. Loader lỗi hoặc timeout; future hoàn tất và entry được dọn.
8. Executor reject; placeholder không bị giữ lại.
9. Caller hủy dependent future; caller khác vẫn nhận kết quả theo policy.
10. Cache vượt maximum size; memory/cardinality được giới hạn.
11. Subscription đóng; listener được unregister.
12. Key churn cao; registry và metrics không tăng không giới hạn.
13. Nhiều JVM cùng xử lý key; xác nhận invariant được bảo vệ ở tầng shared state.

Dùng stress test và barrier để tái tạo race. Kiểm thử chỉ chạy tuần tự không thể phát hiện lỗi xóa lock khi waiter đang chờ.

## 36. Checklist tránh lock map và tracking table không giới hạn

- [ ] Đã xác định invariant thực sự cần lock theo key.
- [ ] Đã cân nhắc ConcurrentHashMap atomic operation trước khi tạo lock.
- [ ] Đã cân nhắc striped lock để có memory bound cố định.
- [ ] Nếu dùng per-key lock, entry đếm cả holder và waiter.
- [ ] Entry chỉ bị xóa khi không còn user và mapping vẫn đúng identity.
- [ ] Không xóa lock entry theo TTL hoặc cache eviction tùy ý.
- [ ] Không dùng String.intern() hoặc caller object làm global lock.
- [ ] Key immutable, canonical và có giới hạn kích thước.
- [ ] In-flight map chỉ giữ operation đang chạy và có timeout.
- [ ] Single-flight có cleanup cả success, failure và executor rejection.
- [ ] Cancellation của một caller không vô tình hủy operation dùng chung.
- [ ] Cache có maximum size/weight cùng expiration phù hợp.
- [ ] TTL không được xem là hard cap duy nhất.
- [ ] Registry listener/subscription có explicit unregister.
- [ ] Idempotency/dedupe state có retention đúng yêu cầu nghiệp vụ.
- [ ] Metrics không dùng raw request/user/session key làm label.
- [ ] Có admission control chống key churn và in-flight overload.
- [ ] Local lock không bị nhầm là distributed lock.
- [ ] Có timeout, interruption handling và lock ordering.
- [ ] Có dashboard và test cho entry count, wait, hold, eviction và leak.

Tránh lock theo key tăng không giới hạn bằng cách chọn cơ chế phù hợp với invariant: striped lock cho memory bound cố định, per-key registry có reference count khi cần isolation chính xác, và single-flight khi muốn gộp các operation trùng key. Không xóa lock chỉ sau unlock vì waiter có thể vẫn giữ lock cũ; không dùng TTL eviction cho lock đang hoạt động. Với cache và tracking table, cần maximum size/weight, expiration, cleanup và admission control. Metrics phải dùng label cardinality thấp. Cuối cùng, local lock chỉ bảo vệ trong một JVM; invariant qua nhiều instance phải được bảo vệ ở tầng shared state.
