# Giảm phạm vi khóa và tránh khóa chéo nhiều khóa dữ liệu

## Mục tiêu học tập

Trong chương **Đồng thời** của module **DATA_CACHING**, bài học này tập trung vào hai kỹ thuật có liên hệ chặt chẽ: **thu hẹp phạm vi và thời gian giữ khóa** (*minimize lock scope*) và **tránh giữ nhiều khóa dữ liệu theo những thứ tự có thể gây deadlock** (*cross-key locking*).

Sau bài học, bạn có thể:

- Phân biệt **phạm vi khóa** (một key, nhóm key, một aggregate, toàn cache) với **thời gian giữ khóa** (thời gian của vùng tới hạn).
- Giải thích vì sao giữ khóa trong lúc gọi database, Redis, HTTP API hoặc chờ `Future` có thể làm tăng độ trễ, hàng đợi và giảm throughput.
- Xác định khi nào cần **một thao tác nguyên tử**, khi nào cần **single-flight cho một key**, khi nào cần **snapshot của nhiều key** và khi nào phải chuyển invariant về nguồn dữ liệu có thẩm quyền.
- Phát hiện chu trình khóa giữa nhiều luồng; áp dụng **thứ tự khóa toàn cục nhất quán**, `tryLock` có timeout hoặc thiết kế loại bỏ nhu cầu giữ nhiều khóa.
- Sử dụng `ConcurrentHashMap`, **Caffeine**, **Redis** và **Spring Cache** mà không đánh đồng tính thread-safe của một lệnh với transaction nhiều khóa hoặc nhất quán đa instance.
- Thiết kế giải pháp phòng ngừa **stale refill**, race giữa invalidation và nạp lại, lock lease hết hạn, cũng như bảo vệ bằng version/generation/fencing.
- Kiểm thử và đo lường bằng lock wait p95/p99, thời gian giữ khóa, số request nạp trùng, tải nguồn, độ cũ và chi phí bộ nhớ.

## 1. Tình huống: vì sao khóa có thể biến cache thành nút nghẽn?

Giả sử dịch vụ catalog có hai key độc lập:

```text
catalog:prod:product:v2:tenant-42:sku-A
catalog:prod:product:v2:tenant-42:sku-B
```

Khi cả hai cùng cache miss, request A và B có thể tải dữ liệu từ nguồn song song nếu database đủ năng lực. Nhưng một triển khai dùng mutex chung:

```java
synchronized (cacheMutex) {
    Product product = repository.load(tenantId, sku);
    cache.put(cacheKey, product);
}
```

sẽ khiến B phải chờ toàn bộ lần tải A dù chúng không dùng chung bản ghi. Nếu tải A mất 200 ms, B có thể chịu thêm khoảng 200 ms chỉ để được vào vùng khóa, chưa tính thời gian nạp B. Khi nguồn chậm, thời gian chờ có thể tăng theo số request tới các key khác nhau.

Ngược lại, nếu giữ **hai mutex** cho hai key có liên quan theo những thứ tự khác nhau, các luồng có thể chờ nhau mãi:

```text
Luồng 1: giữ lock(A) -> chờ lock(B)
Luồng 2: giữ lock(B) -> chờ lock(A)
```

**Mục tiêu thiết kế:** chỉ khóa đúng dữ liệu cần bảo vệ và chỉ trong khoảng thời gian cần thiết; khi phải khóa nhiều dữ liệu, phải có một giao thức nhất quán cho mọi đường cập nhật.

## 2. Bốn lớp bảo đảm không được đánh đồng

| Cơ chế | Bảo vệ điều gì? | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Mutex trong JVM** | Các thread cùng dùng mutex không vào vùng tới hạn đồng thời | JVM khác, database transaction, phiên bản nguồn |
| **Single-flight theo cache key** | Nhiều miss cùng key dùng chung một lần nạp đang chạy | Nguồn không thay đổi trong lúc nạp; không có stale write |
| **Thao tác nguyên tử của cache provider** | Một phép cập nhật trong phạm vi provider hỗ trợ | Snapshot nhất quán của nhiều cache key hoặc hệ thống nguồn |
| **Transaction/kiểm tra version tại nguồn** | Invariant nghiệp vụ theo mức isolation và giao thức nguồn | Các bản sao L1/L2 tự được xóa hoặc nạp lại |

Vì vậy, câu “dùng khóa nên cache luôn đúng” là **không đủ**. Cần ghi rõ: khóa nào, bảo vệ dữ liệu nào, những code path nào tham gia, trên bao nhiêu instance, và điều kiện nào xác nhận giá trị còn hợp lệ để ghi.

### 2.1. Phạm vi và thời lượng là hai biến độc lập

- **Phạm vi hẹp, giữ lâu:** một hot key có thể làm hàng nghìn request cùng key chờ, nhưng key khác vẫn chạy.
- **Phạm vi rộng, giữ ngắn:** một mutex cho cả cache có thể tạm chấp nhận được khi chỉ hoán đổi một tham chiếu trong bộ nhớ.
- **Phạm vi rộng, giữ lâu:** tình huống dễ gây bottleneck nhất, đặc biệt khi có I/O.
- **Phạm vi hẹp, giữ ngắn:** thường là mục tiêu tốt cho thao tác cập nhật metadata/cache theo key, nhưng không tự giải quyết invariant nhiều key.

## 3. Xác định chính xác vùng tới hạn

**Vùng tới hạn** (*critical section*) là đoạn code mà sự xen kẽ từ một luồng khác có thể phá một invariant đang được bảo vệ. Trước khi thêm mutex, hãy hỏi:

1. Điều kiện nào **phải được đọc và thay đổi như một thao tác logic**?
2. Trạng thái đó nằm trong **một key**, nhiều key hay ở database?
3. Những writer nào có thể thay đổi cùng trạng thái?
4. Nếu bỏ khóa, interleaving nào thực sự tạo sai lệch?
5. Nếu có lỗi hoặc timeout giữa chừng, trạng thái nào đã được công bố?

Ví dụ, `cache.put(key, value)` trên một cache provider thread-safe thường đã bảo vệ tính nguyên vẹn của **một thao tác put**. Không cần bọc tất cả các lệnh put độc lập bằng một global mutex chỉ vì nhiều thread cùng dùng cache.

Nhưng chuỗi:

```text
if cache[key] is absent:
    loadFromDatabase()
    cache[key] = result
```

không trở thành nguyên tử chỉ vì từng `get`/`put` riêng lẻ là thread-safe. Nếu muốn tránh duplicate load, dùng loader/single-flight theo key hoặc một cơ chế điều phối thích hợp.

### 3.1. Chỉ giữ khóa cho thay đổi trạng thái chung

Một cách phân tách công việc:

| Công việc | Thường có cần giữ mutex bảo vệ metadata cache? | Lý do |
| --- | --- | --- |
| Chuẩn hóa key từ input | Không | Có thể tính ngoài vùng khóa |
| Kiểm tra quyền/validation đầu vào | Thường không | Không nên khóa cache vì request chưa hợp lệ |
| Gọi database hoặc HTTP API | Nên tránh khi có thể | I/O không đoán trước thời gian |
| Serialize JSON hoặc tính dữ liệu lớn | Nên làm ngoài | Chiếm CPU nhưng không cần sửa trạng thái chung |
| Đổi pointer/version đã xác nhận | Có thể cần thao tác nguyên tử ngắn | Có điều kiện cạnh tranh |
| Cập nhật cấu trúc index trong bộ nhớ | Có nếu nhiều trường phải nhất quán | Chỉ giữ khóa trong đoạn sửa cấu trúc |
| Gọi callback có thể thực thi tùy ý | Nên tránh | Callback có thể lấy lock khác, block hoặc gây reentrancy |
| Ghi log đồng bộ / gửi metric qua mạng | Không | Có thể kéo dài thời gian giữ khóa |

**Ngoại lệ cần nói rõ:** đôi khi không thể bỏ thao tác nạp khỏi vùng điều phối nếu cần bảo đảm chỉ một loader đang chạy. Khi đó có thể giữ *quyền sở hữu tác vụ đang chạy* qua một future/in-flight marker, **không nhất thiết giữ một mutex truyền thống trong suốt I/O**.

## 4. Ví dụ: chuyển thao tác chậm ra ngoài mutex

### 4.1. Cách làm dễ nghẽn

```java
synchronized (globalCacheLock) {
    var cached = cache.getIfPresent(key);
    if (cached != null) {
        return cached;
    }

    var loaded = repository.find(key); // I/O trong global lock
    cache.put(key, loaded);
    return loaded;
}
```

Nếu repo mất 500 ms, mọi miss khác cần mutex đó đều bị chặn. Đổi `globalCacheLock` thành một per-key lock giúp giảm cạnh tranh giữa key, nhưng vẫn giữ các waiter của **cùng key** trong thời gian I/O.

### 4.2. Chỉ dùng mutex để chỉ định leader, các waiter chờ future

Ví dụ mã giả về *single-flight*:

```text
lookup(key):
    cached = cache.get(key)
    if cached valid:
        return cached

    lock(registryMutex)
    try:
        nếu đã có inFlight[key]:
            future = inFlight[key]       // follower
            leader = false
        ngược lại:
            future = new Future()
            inFlight[key] = future       // leader
            leader = true
    finally:
        unlock(registryMutex)

    if not leader:
        return await(future, deadline)   // không giữ registryMutex

    try:
        cached = cache.get(key)          // kiểm tra lại sau khi thành leader
        if cached valid:
            result = cached
        else:
            result = loadFromSource(key) // không giữ registryMutex
            publishToCacheIfCurrent(result)

        complete(future, result)
        return result
    catch error:
        completeExceptionally(future, error)
        raise error
    finally:
        removeInFlightIfSame(key, future)
```

**Điểm quan trọng:** mutex chung chỉ bảo vệ việc đọc/ghi **registry của những tác vụ đang chạy**, không bọc cả lần gọi nguồn. Các key khác nhau có thể cùng có leader và nạp song song.

Tuy vậy, ví dụ chưa tự động giải quyết version của dữ liệu, invalidation hoặc khả năng một leader bị treo mãi. Cần timeout, cleanup, giới hạn số in-flight key/waiter và quy tắc bảo vệ stale refill.

### 4.3. Chờ future cũng có chi phí

Không giữ mutex trong lúc `await` là tốt, nhưng một hot key vẫn có thể khiến **10.000 request chờ cùng future**, chiếm socket, stack/fiber hoặc heap. Cần áp dụng:

- Deadline theo request; hủy/chấm dứt waiter khi quá hạn.
- Giới hạn số waiter đang chờ một key hoặc toàn endpoint.
- Circuit breaker/rate limiting/backpressure cho nguồn.
- Fallback hoặc *stale-while-revalidate* **chỉ khi** domain cho phép.
- Xử lý leader exception để không giữ future vĩnh viễn.

Single-flight giảm **số lượt nạp trùng**, không làm biến mất chi phí duy trì các request đang chờ.

## 5. Khóa một key hay nhiều key: chọn theo invariant

Giả sử cache chứa:

```text
cart:42:items
cart:42:discount
cart:42:total
```

Đường cập nhật muốn đồng thời sửa `items` và `total`. Nếu mỗi key có mutex riêng, một request đọc có thể lấy `items` cũ và `total` mới. Nếu cố lấy cả hai lock, cần chọn **thứ tự khóa** để không deadlock.

Nhưng trước hết hãy đánh giá lại **ranh giới dữ liệu**:

- Nếu ba trường luôn được đọc và cập nhật như một aggregate, cache một `CartSnapshot` có `version` trong **một key** thường đơn giản hơn.
- Nếu các phần phải nằm riêng vì kích thước hoặc mô hình đọc, có thể dùng **snapshotId** chung và publish con trỏ sau khi mọi fragment đã sẵn sàng.
- Nếu cần transaction nguồn cho số tiền cuối, **để database/hệ thống thanh toán kiểm tra invariant** thay vì dựa vào mutex local.
- Nếu nhất quán có giới hạn được chấp nhận, có thể invalidation theo nhóm và TTL phù hợp, với metric độ cũ.

**Không bắt đầu bằng việc lấy đồng thời ba mutex** trước khi biết liệu thiết kế key có thể làm nhu cầu đó biến mất.

## 6. Deadlock vì khóa chéo: điều kiện và timeline

Một deadlock cổ điển cần các điều kiện như: tài nguyên không chia sẻ được tại một thời điểm, giữ khóa trong lúc chờ khóa khác, không có cơ chế thu hồi tự động an toàn và tồn tại **vòng chờ**.

Ví dụ:

```text
Thread A                              Thread B
--------                              --------
lock(user:42)                         lock(cart:42)
đọc/chuẩn bị cập nhật                đọc/chuẩn bị cập nhật
lock(cart:42)      <-- chờ          lock(user:42)      <-- chờ

A giữ user:42, cần cart:42
B giữ cart:42, cần user:42
=> Vòng chờ A -> B -> A
```

### 6.1. Deadlock không chỉ đến từ hai câu lệnh lock tường minh

- Một callback của cache có thể lấy một lock khác.
- Một service gọi vòng trở lại service trước đó và cố lấy lock theo thứ tự ngược.
- Một thread giữ khóa JVM rồi mở transaction DB; thread khác giữ lock row DB rồi gọi vào code cần khóa JVM.
- Một job flush/refresh giữ lock nhóm rồi lấy lock từng entry; API update giữ lock entry rồi yêu cầu lock nhóm.
- Một lock phân tán hết hạn nhưng worker cũ vẫn chạy có thể tạo tranh chấp và ghi lùi, dù không còn deadlock truyền thống.

Muốn tìm deadlock, phải xem **đồ thị thứ tự lock của tất cả code path có liên quan**, không chỉ một phương thức.

## 7. Cách 1: thiết lập thứ tự khóa toàn cục

Nếu bắt buộc giữ nhiều lock đồng thời trong cùng tiến trình, một biện pháp cơ bản là:

1. Chuyển mọi resource cần khóa về **định danh ổn định, chuẩn hóa**.
2. **Loại bỏ key trùng**.
3. Sắp xếp chúng theo **một thứ tự chung**, ví dụ từ điển trên canonical key.
4. Lấy khóa lần lượt từ nhỏ đến lớn.
5. Thực thi vùng tới hạn thật ngắn.
6. Giải phóng khóa theo thứ tự **ngược lại**, kể cả khi có exception.

Ví dụ:

```text
Resource IDs cần bảo vệ: cart:42, user:42
Canonical order:          cart:42 < user:42

Mọi thread đều lock(cart:42) rồi mới lock(user:42).
Không thread nào được dùng thứ tự ngược lại.
```

Với mọi resource thuộc **cùng hệ thứ tự** và không phát sinh tài nguyên bất ngờ sau khi bắt đầu khóa, quy tắc này loại bỏ một nguyên nhân tạo vòng chờ.

**Điều kiện quan trọng:** mọi đường code phải tuân thủ cùng thứ tự; nếu một đường còn lấy khóa ngược, deadlock vẫn có thể xảy ra. Thứ tự trên lock của cache cũng **không tự sắp thứ tự row locks của database**, vì database có một cơ chế độc lập.

### 7.1. Vì sao phải loại bỏ key trùng?

Giả sử danh sách key là:

```text
[product:A, cart:42, product:A]
```

Nếu lock không hỗ trợ reentrancy, cố lấy cùng lock của `product:A` hai lần có thể làm một thread tự chờ chính nó. Ngay cả với `ReentrantLock`, việc lấy lặp tăng độ đếm giữ khóa và làm release phức tạp. Tốt hơn là **deduplicate trước khi lock**.

### 7.2. Key phải tách đúng phạm vi

Nếu tenant A và B cùng có `cart:42`, một khóa chỉ dùng `cart:42` có thể làm hai tenant không liên quan chờ nhau. Hãy phân biệt app/environment/domain/tenant/resource khi chúng ảnh hưởng đơn vị dữ liệu:

```text
orders:prod:cart:v1:tenant-A:cart-42
orders:prod:cart:v1:tenant-B:cart-42
```

Không dùng raw user input dài vô hạn hoặc token bí mật làm lock key. Cache key và lock identity nên xuất phát từ **cùng một hàm canonicalization** có kiểm soát.

## 8. Cách 2: khóa theo stripe để giới hạn số mutex

Một registry “một mutex cho một key đã từng thấy” dễ tăng bộ nhớ. **Striped locking** tạo trước một số mutex cố định; mỗi key được ánh xạ tới một stripe bằng hash.

```text
stripeIndex = floorMod(hash(canonicalKey), stripeCount)
```

Ưu điểm:

- Giới hạn số đối tượng khóa, tránh registry tăng theo cardinality của key.
- Dễ sắp thứ tự **theo chỉ số stripe** khi cần lấy nhiều stripe.
- Không phải quản lý việc xóa lock đang có waiter.

Đánh đổi: hai key khác nhau có thể băm vào cùng stripe và **chặn nhau không cần thiết**. Đó là *false contention*, không phải per-key lock thuần túy.

### 8.1. Java minh họa thứ tự khóa stripe ổn định

```java
import java.util.Collection;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;

public final class OrderedStripedLocks {
    private final ReentrantLock[] stripes;

    public OrderedStripedLocks(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be > 0");
        }
        stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    private int indexFor(String key) {
        return Math.floorMod(key.hashCode(), stripes.length);
    }

    public <T> T withLocks(
            Collection<String> canonicalKeys,
            Supplier<T> shortCriticalSection) {

        int[] ids = canonicalKeys.stream()
                .mapToInt(this::indexFor)
                .distinct()
                .sorted()
                .toArray();

        int acquired = 0;
        try {
            for (int id : ids) {
                stripes[id].lock();
                acquired++;
            }
            return shortCriticalSection.get();
        } finally {
            for (int i = acquired - 1; i >= 0; i--) {
                stripes[ids[i]].unlock();
            }
        }
    }
}
```

Ý nghĩa:

- `distinct()` bỏ các stripe trùng khi nhiều key băm vào cùng lock.
- `sorted()` đảm bảo mọi thread lấy lock theo **thứ tự chỉ số giống nhau**.
- `finally` giải phóng những lock đã lấy theo thứ tự ngược, kể cả khi callback ném lỗi.
- `shortCriticalSection` chỉ nên thực hiện công việc **trong bộ nhớ thật ngắn**, không gọi database/API hay chờ future.
- Mọi đường code lấy nhiều stripe phải tuân thủ thứ tự này, không tự lấy một stripe rồi gọi `withLocks` cần stripe nhỏ hơn.

**Đây là code minh họa**, không phải transaction đa JVM. Các key khác nhau có thể va chạm stripe, và callback có thể phá quy tắc nếu nó tự lấy mutex khác. Trong production còn cần chính sách timeout, giám sát contention và xác minh invariant cần khóa thực sự được bảo vệ.

### 8.2. Vì sao không xóa lock khỏi map khi vừa unlock?

Một race thường gặp khi dùng `Map<Key, Lock>`:

```text
T1 Thread A vẫn giữ lock L1 cho key K
T2 Registry xóa K -> L1 quá sớm
T3 Thread B tạo lock mới L2 cho cùng K
T4 A và B đều tưởng đã khóa độc quyền K
```

Kể cả khi A vừa unlock, có thể vẫn có waiter đã giữ tham chiếu đến L1. Nếu B dùng L2, giao thức khóa bị chia đôi. Muốn quản lý lock động cần lifetime/reference counting và cleanup an toàn; một giải pháp single-flight có sẵn hoặc fixed stripes thường đơn giản hơn.

## 9. Cách 3: timeout, thử lại và tránh giữ khóa khi không cần

Khi không thể cam kết mọi đường code có thứ tự khóa cố định hoặc có tải phức tạp, có thể dùng `tryLock` với timeout:

```java
if (lock.tryLock(timeout, TimeUnit.MILLISECONDS)) {
    try {
        // Cập nhật trạng thái trong bộ nhớ thật ngắn.
    } finally {
        lock.unlock();
    }
} else {
    // Trả trạng thái bận, retry có backoff hoặc xử lý fallback.
}
```

Tuy nhiên, cần phân biệt:

- **Timeout không chứng minh đã tránh mọi deadlock.** Nó làm các thread không chờ vô hạn nếu code biết giải phóng phần đã giữ và xử lý lỗi.
- Với nhiều lock, khi lấy lock thứ hai thất bại, phải **giải phóng lock thứ nhất**; không giữ lock A trong lúc retry vô hạn lock B.
- Retry với cùng chuỗi khóa nhưng không jitter/backoff có thể tạo **livelock**: các thread liên tục tranh nhau và cùng bỏ cuộc.
- Một số API `tryLock` trả false; interrupt có thể ném `InterruptedException`. Phải truyền/khôi phục tín hiệu interrupt theo hợp đồng ứng dụng.
- Có thể cần giới hạn tổng deadline của toàn request, không cộng vô hạn timeout cho mỗi mutex.

### 9.1. Hai giai đoạn: chuẩn bị ngoài khóa, công bố trong khóa

Nếu cần cập nhật một cấu trúc cache phức tạp:

```text
Giai đoạn 1 (không giữ mutex)
    đọc dữ liệu nguồn
    kiểm tra định dạng
    tính toán snapshot
    serialize value

Giai đoạn 2 (vùng tới hạn ngắn)
    kiểm tra precondition/version còn đúng
    hoán đổi pointer hoặc ghi value nguyên tử
    cập nhật metadata tương ứng
```

**Bẫy TOCTOU** (*time of check to time of use*): dữ liệu có thể đổi giữa hai giai đoạn. Vì vậy cần kiểm tra lại **precondition/version tại thời điểm công bố**; không chỉ tin vào lần kiểm tra trước khi gọi nguồn.

## 10. Khóa và single-flight khi nạp cache: không giữ mutex để chờ I/O

Đối với cache-aside, mục tiêu thường là gộp các request cùng key khi miss, không phải khóa mọi request đọc cache.

Một luồng tốt:

```mermaid
flowchart TD
    A[Tra cache] --> B{Hit còn hợp lệ?}
    B -->|Có| C[Trả kết quả]
    B -->|Không| D[Đăng ký hoặc tìm in-flight theo key]
    D --> E{Đã có leader?}
    E -->|Có| F[Chờ future có deadline, không giữ registry lock]
    E -->|Không| G[Trở thành leader]
    G --> H[Kiểm tra lại cache]
    H --> I{Đã có value?}
    I -->|Có| J[Hoàn tất future với value]
    I -->|Không| K[Đọc nguồn bên ngoài mutex]
    K --> L[Ghi cache nếu version/generation còn hợp lệ]
    L --> J
    F --> M[Nhận kết quả hoặc xử lý timeout]
    J --> N[Dọn in-flight entry an toàn]
```

### 10.1. Double-check sau khi trở thành leader

Khi A thấy cache miss, một loader khác có thể vừa hoàn tất nạp trước lúc A đăng ký làm leader. A nên tra cache lại trước khi gọi nguồn để tránh một lần DB I/O không cần thiết.

### 10.2. Không coi một future đang chạy là một lock dữ liệu vĩnh viễn

Khi leader hoàn tất hoặc thất bại, entry `inFlight[key]` phải được dọn **đúng đối tượng future đã đăng ký**, tránh một leader cũ vô tình xóa mapping của leader mới. Với cấu trúc như `ConcurrentHashMap`, dùng `remove(key, future)` giúp xóa có điều kiện.

Nếu future bị lỗi, các waiter phải được thông báo lỗi hoặc fallback, không chờ vô hạn. Nếu loader trả NOT_FOUND, cache chỉ nên giữ marker âm nếu nghiệp vụ cho phép; không tự lưu exception như dữ liệu FOUND.

### 10.3. Single-flight cũng có phạm vi

- Trong một cache object/JVM, request cùng key có thể chia sẻ loader.
- Trên nhiều instance, mỗi instance có thể vẫn phát sinh một phép tải cùng key.
- Redis L2 dùng chung có thể giảm số miss tới nguồn, nhưng không mặc định cung cấp **distributed single-flight** nếu mọi client đều kiểm tra Redis trước khi một writer kịp ghi.
- Distributed lock/lease có thêm network latency, failure mode và cần fencing để xử lý owner cũ.

Mục tiêu là **đủ điều phối** so với chi phí nguồn và SLA, không phải tuyệt đối không bao giờ có hai loader trong mọi tình huống.

## 11. Caffeine và Spring Cache: tận dụng phạm vi atomic sẵn có

### 11.1. Caffeine `Cache.get(key, loader)`

Caffeine cung cấp thao tác `get(key, mappingFunction)` để tính giá trị cho một key khi miss, có ngữ nghĩa nguyên tử trong phạm vi cache object:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
                .build();

ProductSnapshot value = cache.get(
        canonicalCacheKey,
        key -> repository.loadConsistentSnapshot(key));
```

Điều này thường tránh phải tự quản lý map mutex theo key cho một phép nạp đơn giản. Tuy nhiên:

- Một mapping function chậm có thể khiến request cùng key chờ; không gọi nạp đệ quy lại **cùng cache** trong callback.
- Cache object khác hay JVM khác **không** tham gia cùng việc điều phối.
- Nếu mapping function trả `null`, Caffeine không cache null; muốn negative caching cần value/marker không null.
- Cache hit sau đó không chứng minh version từ nguồn vẫn mới.
- Khả năng nạp được đồng bộ không tự bảo vệ race với invalidation hoặc các writer độc lập.

### 11.2. Spring Cache `sync = true`

```java
@Cacheable(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductSnapshot find(String tenantId, String sku) {
    return repository.loadConsistentSnapshot(tenantId, sku);
}
```

`sync = true` yêu cầu provider phối hợp các phép tải đồng thời cho cùng entry nếu cache hỗ trợ. **Không coi đó là mutex toàn cluster** hay bảo đảm transaction đa key. Cần xác minh hành vi trong `CacheManager` thực tế (Caffeine/Redis hoặc provider khác), phiên bản Spring và đường gọi qua proxy.

Tùy chọn này còn có các ràng buộc về tổ hợp annotation (ví dụ số cache được dùng, `unless`), nên không thể thay thế tùy ý một handler tổng hợp cần nhiều key.

### 11.3. Spring `@CacheEvict` không tự “lấy cùng khóa”

```java
@CacheEvict(
    cacheNames = "product-snapshot",
    key = "#tenantId + ':' + #sku"
)
public void evict(String tenantId, String sku) {}
```

Annotation giúp thao tác xóa cache. Nó **không tự bảo đảm** loader và invalidation sử dụng một critical section chung, hoặc rằng xóa diễn ra sau database commit trong mọi đường cập nhật.

Với proxy-based interception, self-invocation (`this.find(...)`) có thể bỏ qua caching; cũng cần kiểm tra khi thiết kế các code path.

## 12. Tránh khóa chéo bằng aggregate snapshot

Nếu một response cần nhiều phần phải đến từ cùng phiên bản, **thay cấu trúc dữ liệu** thường dễ hơn khóa nhiều key.

Ví dụ giỏ hàng:

```text
Thay vì:
cart:42:items    -> S10
cart:42:discount -> S10
cart:42:total    -> S10

Có thể dùng:
cart:42:snapshot -> {version:10, items:[...], discount:..., total:...}
```

Một lần `put` nguyên value vào cùng key tránh người đọc nhìn thấy **một nửa của chính thao tác cập nhật cache**. Nhưng value tổng hợp **phải được tạo từ snapshot nguồn nhất quán**; ghép ba nguồn rời rạc trước đó rồi cache thành một JSON không tự làm dữ liệu đúng.

Nếu aggregate quá lớn, có thể dùng các fragment bất biến gắn `snapshotId` và một **active pointer**:

```text
cart:{tenant-42:cart-42}:items:s11
cart:{tenant-42:cart-42}:discount:s11
cart:{tenant-42:cart-42}:total:s11
cart:{tenant-42:cart-42}:active -> 11
```

Publisher ghi tất cả fragment `s11` thành công rồi **publish con trỏ mới với điều kiện version**. Reader chọn một snapshot và chỉ ghép các fragment **cùng snapshotId**. Nếu một fragment bị eviction, reader phải retry/đọc nguồn chứ không lấp bằng fragment của snapshot khác.

Phương án này giảm nhu cầu giữ nhiều lock trong đường đọc, nhưng phải quản lý version, pointer không đi lùi, TTL của fragment cũ và dung lượng snapshot.

## 13. Redis: nguyên tử thao tác không đồng nghĩa mutex toàn hệ thống

Redis cung cấp các thao tác nguyên tử ở phạm vi hỗ trợ, ví dụ:

- `SET key value`: ghi một value nguyên tử.
- `HSET`: cập nhật một hash theo ngữ nghĩa lệnh, trong phạm vi một key.
- `MGET`: đọc nhiều key trong một lệnh, với điều kiện topo/key phù hợp.
- `MULTI/EXEC` hoặc Lua: phối hợp nhiều thao tác theo giới hạn Redis và Redis Cluster.

**Không mặc định** một Redis command khóa toàn bộ hệ thống phân tán hoặc biến database và Redis thành một transaction duy nhất.

### 13.1. Redis Cluster: nhiều key phải xét hash slot

Redis Cluster chỉ hỗ trợ một số thao tác nhiều key nếu các key thuộc **cùng hash slot**. Ví dụ hash tag:

```text
cache:{tenant-42:cart-42}:items
cache:{tenant-42:cart-42}:discount
cache:{tenant-42:cart-42}:total
```

Phần trong dấu `{...}` có tác dụng định tuyến các key cùng slot. Tuy nhiên:

- Đặt mọi key của ứng dụng vào **một hash tag toàn cục** có thể tạo hot slot, mất khả năng phân tải.
- Dù cùng slot, thao tác cache nguyên tử không đồng nghĩa đọc/ghi nguồn cùng một transaction.
- Một tập key nằm ở nhiều slot không thể được bảo vệ bằng một Lua multi-key chung thông thường; phải đổi ranh giới aggregate, chọn giao thức khác hoặc chấp nhận eventual consistency theo chính sách.

### 13.2. Vì sao hai lần GET vẫn có thể thấy hai thế hệ?

```text
GET cache:{cart-42}:items
GET cache:{cart-42}:total
```

Nếu writer cập nhật hai key giữa hai lần GET, reader có thể lấy items cũ và total mới. Ngay cả khi writer dùng một transaction Redis để thay đổi các key cùng slot, **hai GET riêng có thể nằm hai phía của transaction**. Cần thiết kế cả đường đọc (một snapshot value, versioned fragments, hoặc một lệnh đọc nguyên tử phù hợp), không chỉ đường ghi.

## 14. Redis distributed lease không thay việc kiểm tra phiên bản

Đôi khi một hệ thống có nhiều pod dùng Redis để cấp **lease theo key**:

```text
SET lock:product:tenant-42:SKU-123 <owner-token> NX PX 5000
```

Lệnh thành công chỉ chứng minh đã tạo lease tại thời điểm đó. Sau 5 giây, lease có thể hết hạn ngay cả khi worker cũ chưa hoàn tất.

Ví dụ:

```text
T1 A lấy lease, đọc Product v41, bị dừng lâu
T2 Lease hết hạn; B lấy lease mới
T3 B đọc v42 và ghi cache v42
T4 A tỉnh lại, cố ghi cache v41
```

**Nếu chỉ dựa vào lease**, A có thể ghi đè v42 bằng v41. Cần:

- `owner-token` riêng để **giải phóng đúng lease**, không `DEL` lock của B.
- `fencing token`/`sourceVersion` tăng theo đúng aggregate và được **điểm nhận ghi kiểm tra**, ngăn writer cũ công bố bản thấp hơn.
- Hoặc generation/snapshot khi cache entry bị xóa, để reader không dùng lại kết quả nạp trễ.

### 14.1. Lua so token khi giải phóng lease

```lua
-- KEYS[1]: tên lock
-- ARGV[1]: token của owner đang yêu cầu unlock
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Đây là thao tác compare-and-delete nguyên tử trên key Redis trong phạm vi hỗ trợ. Nó **ngăn xóa nhầm lock của owner khác**, nhưng không ngăn chính owner cũ thực hiện I/O sau khi lease hết hạn. Không đồng nhất **token định danh owner** với **fencing sequence** có tính thứ tự.

### 14.2. Lua so version khi công bố một cache value

Mã minh họa sử dụng một hash chứa `sourceVersion` và payload:

```lua
-- KEYS[1]: cache hash cho một aggregate
-- ARGV[1]: sourceVersion tăng đơn điệu, biểu diễn số nguyên
-- ARGV[2]: serialized payload
-- ARGV[3]: TTL mili giây > 0

local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not incoming or not ttl or ttl <= 0 then
    return redis.error_reply("invalid arguments")
end

local old = redis.call("HGET", KEYS[1], "sourceVersion")
if old and tonumber(old) > incoming then
    return 0 -- Từ chối ghi lùi khi cache còn version mới hơn
end

redis.call("HSET", KEYS[1],
    "sourceVersion", ARGV[1],
    "payload", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttl)
return 1
```

Khi nhiều writer dùng **cùng script trên một key Redis**, phép kiểm tra và ghi là nguyên tử trong phạm vi Redis hỗ trợ. **Giới hạn then chốt:** nếu entry bị xóa hoặc eviction, thông tin `old sourceVersion` cũng biến mất. Một request cũ vẫn có thể ghi lại v41 vào key đang trống sau khi dữ liệu nguồn đã ở v42.

Vì vậy, script này **không thay hoàn toàn** generation/tombstone/fencing state bền vững hoặc kiểm chứng nguồn khi có delete/evict. Nếu số version quá lớn để biểu diễn số nguyên an toàn bằng Lua number, cần quy ước so sánh khác phù hợp; không mặc định mọi ID version đều dùng được với `tonumber`. Dữ liệu đến từ nhiều nguồn độc lập cũng không có thứ tự version chung.

### 14.3. Tránh khóa phân tán nhiều key cùng lúc

Một worker cố lấy Redis lease của A rồi B, trong khi worker khác lấy B rồi A, vẫn có thể bị **vòng chờ**; lease chỉ giới hạn thời gian chờ và có thêm nguy cơ owner cũ tiếp tục chạy sau khi hết hạn.

Ưu tiên:

- Gom các khóa cần đồng nhất thành một **aggregate** hoặc partition chung khi khả thi.
- Dùng một cơ chế version/conditional commit tại nguồn thay vì nhiều lock phân tán.
- Nếu bắt buộc nhiều lease, dùng thứ tự nhận khóa ổn định, deadline chung và giải phóng từng lease có kiểm tra token.
- Không mở transaction nguồn rồi chờ nhiều lease lâu; tránh chu trình giữa database row locks và Redis locks.
- Có telemetry, retry có backoff và chính sách khi Redis không khả dụng.

**Distributed lock là phương tiện điều phối**, không phải bảo đảm nhất quán tuyệt đối khi có clock skew, failover, partition hoặc lease expiry.

## 15. Giao thức cập nhật cache không đi lùi sau khi bỏ khóa

Khi đưa I/O ra ngoài vùng khóa để giảm contention, cần bảo vệ trường hợp **kết quả cũ hoàn tất sau kết quả mới**:

```text
T1 Loader A đăng ký nạp key K từ nguồn v41
T2 Nguồn commit v42
T3 Consumer invalidation key K
T4 Loader B nạp v42, công bố bản mới
T5 Loader A hoàn tất chậm, cố công bố v41
```

Một cách là lưu metadata **generation** cho key hoặc nhóm:

```text
T1 A đọc generation=7; sẽ chỉ ghi key K:g7
T2 Nguồn commit và invalidation tăng generation lên 8
T3 B đọc generation=8 và ghi K:g8
T4 A có thể ghi K:g7, nhưng reader g8 không dùng entry đó
```

Điều kiện:

- Reader **phải thấy generation mới** theo SLA; L1 cache generation quá lâu có thể làm reader tiếp tục dùng g7.
- Generation không được reset tùy tiện rồi trùng với key cũ.
- Key của generation cũ phải có TTL/cleanup để không tiêu tốn RAM vô hạn.
- Nguồn/search index phải thực sự cập nhật; generation mới nạp từ index cũ vẫn có thể cho kết quả cũ.
- Event lặp không nên tăng generation vô ích; cần xử lý idempotent theo `eventId/group`.

**Nếu nghiệp vụ đòi nhất quán mạnh**, đừng dựa riêng vào cache và generation: điều kiện ghi/đọc quyết định phải được kiểm tra tại nguồn có thẩm quyền.

## 16. Các lỗi thiết kế thường gặp

| Sai lầm | Tác động | Cách sửa |
| --- | --- | --- |
| Global mutex bọc mọi lần gọi database | Miss của key độc lập bị tuần tự hóa | Per-key single-flight, giảm vùng tới hạn |
| Một lock map không bao giờ dọn | Bộ nhớ tăng theo số key đã từng truy cập | Loader của provider, fixed stripes hoặc lifecycle có kiểm soát |
| Xóa lock registry khi vừa unlock | Có thể tạo hai lock cho cùng key | Dùng future compare-remove/stripes/refcount đúng |
| Giữ lock A rồi gọi callback lấy B | Deadlock nếu đường khác giữ B rồi lấy A | Xếp thứ tự toàn cục; tránh callback tùy ý dưới lock |
| Lấy lock theo thứ tự input request | Input A,B và B,A gây vòng chờ | Canonicalize, distinct, sort trước khi lock |
| Giữ một lock rồi retry lấy lock khác mãi | Deadlock/livelock và tăng latency | Deadline tổng, giải phóng tất cả lock đã lấy, backoff |
| Đưa I/O ra ngoài lock nhưng không so version | Loader cũ ghi đè bản mới | Conditional publish, generation/fencing |
| Dùng local lock để bảo vệ nhiều pod | Vẫn có duplicate load/cạnh tranh cross-node | Shared coordination nếu cần, hoặc chấp nhận số load trùng có giới hạn |
| Coi Redis lease là khóa vĩnh viễn | Owner cũ tiếp tục ghi sau lease expiry | Token unlock, fencing/sourceVersion |
| Giữ Redis hash version cùng entry có TTL | Eviction làm mất dấu version mới nhất | Metadata control bền vững/generation hoặc xác minh nguồn |
| Gộp key của nhiều tenant vào một mutex | False contention hoặc sai phạm vi | Canonical lock key đúng scope |
| Khóa hai cache key để đảm bảo giao dịch DB | Sai ranh giới nhất quán | Transaction nguồn, aggregate snapshot |
| Mọi waiter chờ leader vô hạn | Tăng socket/heap, treo request | Timeout, quota, backpressure |
| Lạm dụng `@Cacheable(sync=true)` như cluster lock | Sai giả định | Kiểm chứng provider và multi-instance |

## 17. Đo chi phí chờ khóa và lợi ích giảm tải nguồn

**Mục tiêu vận hành** của bài là giữ hiệu năng **mà vẫn kiểm soát correctness, freshness và capacity**.

| Metric | Điều cần biết |
| --- | --- |
| `cache_loads_started` theo domain | Bao nhiêu phép nạp nguồn thực sự bắt đầu? |
| `duplicate_loads_per_key` | Có nạp cùng key nhiều lần trong một cửa sổ miss? |
| `single_flight_waiters` | Bao nhiêu request được gộp và đang chờ? |
| `lock_wait_ms` p50/p95/p99 | Request mất bao lâu chỉ để lấy khóa? |
| `lock_hold_ms` p50/p95/p99 | Critical section dài bao nhiêu; có I/O trong đó không? |
| `lock_timeout_total` | Có request bị từ chối/hết hạn vì contention? |
| `striped_lock_collision` | Có bao nhiêu key không liên quan va cùng stripe? |
| `cache_hit_ratio` / `eviction` | Miss do TTL, eviction hay invalidation? |
| `origin_qps` và pool saturation | Đã giảm tải nguồn hay chỉ di chuyển nghẽn? |
| `request_latency_ms` p95/p99 | UX sau tối ưu khóa có thật sự tốt hơn? |
| `stale_refill_total` / version regressions | Đưa I/O khỏi lock có gây ghi lùi không? |
| `inflight_registry_size` / heap bytes | Có rò future/lock hoặc memory quá mức không? |
| `l1_l2_invalidation_lag` | Nhiều instance có còn đọc key cũ? |

Đừng dùng từng `cacheKey` hoặc `userId` làm nhãn time-series vì số tổ hợp rất lớn. Có thể lấy mẫu log/trace với key đã làm sạch, còn metrics tổng hợp theo application, environment, domain và trạng thái.

### 17.1. Mô hình tính tải đơn giản

Giả sử 50 key khác nhau cùng cache miss, mỗi lần nạp nguồn mất trung bình 40 ms:

```text
A. Global lock bao quanh DB load:
   thời gian tuần tự lý tưởng để hoàn tất 50 load ≈ 50 × 40 ms = 2.000 ms

B. Per-key lock, nguồn đáp ứng đủ 50 load đồng thời:
   thời gian hoàn tất lý tưởng có thể gần ≈ 40 ms
```

Đây là **giả định lý tưởng**, không phải benchmark. Database có thể chỉ có 10 connection, mạng giới hạn và CPU/heap cũng có thể nghẽn. Khi tối ưu nên giới hạn concurrency tới nguồn và đo cả p95/p99, không cứ cho mở vô hạn thread.

### 17.2. Ba workload phải thử

1. **Một key cực nóng:** nhiều request cùng key vừa TTL hết; xem duplicate loads và waiter.
2. **Nhiều key độc lập:** nhiều request tới key khác nhau, kiểm tra global/stripe contention.
3. **Cập nhật đồng thời:** loader chậm, invalidation, DELETE/RESTORE, read-after-write; kiểm tra stale refill và phiên bản.

Chạy với cache lạnh và cache đã ấm, giữ ngân sách RAM, TTL, nguồn và loại request tương đương trước khi so sánh.

## 18. Ma trận kiểm thử đồng thời và lỗi

| Tình huống | Điều kiện PASS |
| --- | --- |
| Hai request miss cùng key trong một JVM | Loader theo key được gộp theo giao thức dự kiến |
| Hai request miss hai key độc lập | Không xếp hàng dưới một global lock không cần thiết |
| 100 key khác nhau cùng hash stripe | Không sai dữ liệu; đo false contention để điều chỉnh |
| Danh sách khóa có key trùng | Không tự deadlock vì lấy cùng non-reentrant lock hai lần |
| Hai thread yêu cầu khóa A,B và B,A | Cả hai lấy theo thứ tự canonical, không tạo vòng chờ |
| Exception ở giữa vùng tới hạn | Mọi lock đã lấy được release qua `finally` |
| `tryLock` timeout ở khóa thứ hai | Khóa thứ nhất được giải phóng; không retry vô hạn |
| Loader timeout/throw | Future hoàn tất lỗi, registry được cleanup, waiter không treo |
| Leader được hủy khi nhiều waiter còn chờ | Chính sách cancellation rõ, không giữ trạng thái treo |
| Cache eviction trong khi nạp | Không dùng dữ liệu cũ sai; tải lại có giới hạn |
| Invalidation sau DB commit nhưng trước cache.put | Kết quả cũ không được reader generation mới dùng |
| Redis lease hết hạn, owner cũ vẫn chạy | Owner cũ không xóa lease mới hoặc ghi lùi dữ liệu |
| Redis Cluster có key khác hash slot | Không giả định Lua/MULTI đa khóa nguyên tử |
| L1 Caffeine ở nhiều pod | Biết giới hạn local lock; không suy là cluster lock |
| Spring `@Cacheable(sync=true)` | Kiểm chứng provider thật sự gộp loader trong phạm vi được cam kết |
| DB trở nên rất chậm | Timeout/backpressure làm hệ thống giảm tải, không kẹt mãi |
| Key không tồn tại, nhiều request lặp | Marker âm có TTL nếu hợp lệ; không cache timeout như NOT_FOUND |

### 18.1. Thử lỗi theo lịch trình

Để kiểm chứng race có thật, có thể chèn latch/barrier vào bài test:

```text
1. Loader A bắt đầu đọc source version 41.
2. Tạm dừng A ngay trước cache.put.
3. Transaction B cập nhật source lên 42 và gửi invalidation.
4. Loader B nạp version 42 rồi ghi cache.
5. Cho A tiếp tục.
6. Kiểm tra cache/read path không quay về version 41.
```

Test này đặc biệt quan trọng khi **đưa I/O ra khỏi mutex**. Việc giảm lock hold time không được đánh đổi bằng hành vi ghi lùi mà trước đây tình cờ bị một global lock che khuất.

## 19. Bài tập tình huống

Dịch vụ giỏ hàng có ba key trong Redis và bản sao Caffeine L1 tại mỗi pod:

```text
cart:42:items
cart:42:discount
cart:42:total
```

Có 4 pod, mỗi pod 20 thread. Request cập nhật giỏ cần thay đổi items và total; request đọc cần hiển thị một tổ hợp hợp lệ. Đường cập nhật hiện tại dùng `Map<String, ReentrantLock>` nhưng lấy lock theo **thứ tự key xuất hiện trong request**. Một luồng nhập `items,total`, luồng khác nhập `total,items`; cả hai còn gọi database trước khi release lock.

**Câu hỏi:**

1. Vì sao hai request trên có thể deadlock? Vẽ quan hệ chờ.
2. Lỗi gì xảy ra khi giữ mutex qua lần gọi database mất 500 ms?
3. Đặt một quy tắc **canonical lock order** để loại vòng chờ do hai resource.
4. Vì sao nên loại trùng các lock identity trước khi lấy khóa?
5. Nếu dùng 64 stripe, hai key khác nhau cùng stripe sẽ ảnh hưởng gì? Điều đó có làm chúng thành một aggregate thật sự không?
6. Nếu không muốn giữ nhiều khóa, kiến trúc cache nào phù hợp khi cả items/discount/total luôn được đọc cùng nhau?
7. Nếu đưa việc tải dữ liệu ra ngoài mutex, tại sao phải kiểm tra lại phiên bản khi công bố giá trị?
8. Local lock trong pod A có bảo vệ cache cập nhật trong pod B không?
9. Vì sao Redis lease hết hạn có thể khiến hai worker cùng tiếp tục công việc, và cần gì để ngăn ghi lùi?
10. Nếu một script Redis so version chỉ đọc version nằm **trong cache entry**, rủi ro gì khi entry đó bị eviction?
11. Spring `@Cacheable(sync = true)` có tạo giao dịch nguyên tử giữa ba key và database không?
12. Chọn ít nhất năm metric để xác nhận giải pháp mới giảm contention mà không gây sai dữ liệu.

**Gợi ý đối chiếu:**

- A giữ `items` rồi chờ `total`, B giữ `total` rồi chờ `items`; tạo vòng chờ A → B → A.
- I/O lâu khi đang khóa khiến waiter của những key liên quan bị chặn, tăng lock wait và p95/p99.
- Sắp xếp hai canonical keys theo cùng thứ tự trên **mọi đường code**, rồi release theo thứ tự ngược.
- Loại trùng tránh tự lấy cùng non-reentrant lock lần hai và giảm lỗi đếm unlock.
- Hai key va stripe **chờ nhau không cần thiết**, nhưng vẫn là hai dữ liệu logic độc lập; stripe chỉ là chi tiết điều phối.
- Có thể dùng **một CartSnapshot/version** trong một key nếu nguồn tạo được snapshot nhất quán; hoặc fragment versioned + active pointer khi buộc tách.
- Có nguy cơ loader phiên bản 41 ghi sau loader phiên bản 42; cần conditional publish, sourceVersion, generation hoặc fencing phù hợp.
- Không; mutex JVM chỉ bảo vệ các thread cùng dùng nó trong một pod.
- Lease có TTL, worker cũ có thể bị dừng lâu và tiếp tục sau khi lease của worker mới đã được cấp. Cần owner-token cho unlock và **fencing/conditional write** để từ chối kết quả cũ.
- Eviction xóa dấu version đang so, nên request cũ có thể ghi vào key trống; cần generation/tombstone/metadata bền vững hoặc kiểm chứng nguồn.
- Không; annotation chỉ hỗ trợ caching/loading trong phạm vi provider, không biến Redis/DB thành transaction chung.
- Đo `lock_wait_ms`, `lock_hold_ms`, duplicate loads, in-flight waiters, origin QPS, request p99, stale refill, snapshot mismatch, registry size và eviction.

## Ghi nhớ

**Giảm phạm vi khóa** nghĩa là giữ mutex cho đúng trạng thái cần bảo vệ và trong khoảng ngắn nhất có thể; không giữ khóa chung trong lúc chờ I/O nếu có thể tách **đăng ký tác vụ**, **tải dữ liệu** và **công bố có điều kiện**. Khi buộc khóa nhiều key, cần một **thứ tự khóa toàn cục**, loại trùng khóa và release an toàn; `tryLock` với deadline giúp tránh chờ vô hạn nhưng không tự thay thế thiết kế đúng. Khi các key thực sự tạo thành một invariant, một aggregate snapshot hoặc các fragment có `snapshotId` thường an toàn hơn cố khóa chéo nhiều cache. Caffeine, Redis và Spring Cache hỗ trợ atomic operations và loader synchronization trong những phạm vi riêng; chúng **không tự tạo transaction đa instance, đa key và đa nguồn**. Mọi tối ưu lock phải đi cùng version/fencing, invalidation, TTL, quản lý bộ nhớ và kiểm thử stale refill. Thành công phải thể hiện đồng thời ở **contention, duplicate load, p95/p99, tải nguồn và tính đúng đắn của dữ liệu**.
