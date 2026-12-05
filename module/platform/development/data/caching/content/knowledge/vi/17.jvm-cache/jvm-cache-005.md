# Tham chiếu mạnh, yếu và mềm trong quản lý cache

> **Học phần:** DATA_CACHING · **Chương:** Cache trong JVM

Khi một ứng dụng Java dùng cache trong tiến trình, mọi entry đều sống trong một **đồ thị tham chiếu object** do JVM quản lý. Nếu một cache giữ object bằng **tham chiếu mạnh** (*strong reference*), bộ gom rác (GC) không được thu hồi object đó chỉ vì ứng dụng đã ngừng dùng nó ở nơi khác. Nếu cache giữ bằng **tham chiếu yếu** (*weak reference*) hoặc **tham chiếu mềm** (*soft reference*), entry có thể biến mất khi GC chạy — dù TTL chưa hết và ứng dụng chưa gọi `invalidate()`.

Ba loại tham chiếu vì thế ảnh hưởng trực tiếp tới **hit ratio, dung lượng heap, độ trễ GC, cache miss và tải nguồn dữ liệu**. Chúng không phải ba mức TTL và cũng không tạo ba bảo đảm “được giữ bao lâu”. Dùng sai tham chiếu yếu cho key được tạo mới mỗi request có thể khiến cache hầu như không hit; dùng tham chiếu mềm để thay cho giới hạn bộ nhớ có thể làm dữ liệu bị thu hồi hàng loạt khi thiếu heap và kích hoạt **cache stampede** vào database.

Trong module **DATA_CACHING**, mục tiêu là học thiết kế cache để giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài này tập trung vào strong, weak và soft reference trong Java; minh họa `WeakHashMap`, `ReferenceQueue`, Caffeine `weakKeys()`/`weakValues()`/`softValues()`, sau đó liên hệ TTL, eviction, Redis L2, Spring Cache, đo GC và kiểm thử thực hành.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **strongly reachable**, **weakly reachable** và **softly reachable** dưới góc nhìn reachability của JVM.
2. Giải thích tại sao cache giữ tham chiếu mạnh có thể chiếm heap rất lâu, và tại sao weak/soft không có bảo đảm thời gian sống.
3. Dùng `WeakReference`, `SoftReference` và `ReferenceQueue` đúng ngữ nghĩa; không nhầm `System.gc()` với cơ chế kiểm thử có kết quả chắc chắn.
4. Nhận biết bẫy của `WeakHashMap`: value giữ key, key tạm thời, `equals()`/`hashCode()` và thread safety.
5. So sánh mặc định **strong keys/values** của Caffeine với `weakKeys()`, `weakValues()`, `softValues()`; giải thích hệ quả **identity equality**.
6. Chọn giới hạn kích thước, TTL, refresh và eviction theo policy thay vì giao hoàn toàn việc quản lý cache cho GC.
7. Đo hit/miss, entry bị GC thu hồi, heap/GC pause, allocation, DB QPS và p95/p99 khi cache chạy trong JVM.
8. Kiểm thử multi-instance L1 Caffeine + Redis L2, invalidation, cache stampede và các trường hợp thiếu quyền hoặc nguồn lỗi.

## 2. Nền tảng: JVM thu hồi object theo khả năng truy cập

GC chủ yếu quyết định object nào còn **reachable** từ một tập gốc (*GC roots*) như các stack frame đang hoạt động, static fields và những gốc do JVM xác định. Nó không chỉ hỏi “object này được tạo bao lâu rồi?” hoặc “object này có TTL không?”.

~~~mermaid
flowchart TD
    R["GC roots"] -->|"strong"| Cache["Cache object"]
    Cache -->|"strong"| A["Key / value A"]
    Cache -.->|"weak"| B["Key / value B"]
    Cache -.->|"soft"| C["Key / value C"]
    Other["Một đường strong khác"] -->|"strong"| B
    Other -->|"strong"| C
~~~

Trong sơ đồ, B và C còn một đường tham chiếu mạnh độc lập nên **không thể suy rằng chúng sẽ bị dọn** chỉ vì cache có weak/soft reference tới chúng. Reachability được đánh giá trên **toàn bộ đồ thị object**, không riêng trường tham chiếu trong map.

### 2.1. Strongly reachable

Một object còn strongly reachable khi có một đường tham chiếu mạnh hợp lệ từ GC roots dẫn tới nó. Nếu cache giữ strong key/value, object có thể tiếp tục sống ngay cả khi request đã kết thúc.

### 2.2. Softly reachable

Theo mô hình reachability của Java, một object *softly reachable* khi **không còn strongly reachable** nhưng vẫn có thể được đi tới thông qua một soft reference. GC có quyền thu hồi đối tượng này theo chính sách và áp lực bộ nhớ. Không có cam kết rằng nó sẽ sống thêm một khoảng thời gian cụ thể.

### 2.3. Weakly reachable

Một object *weakly reachable* khi không còn đường strong hay soft tới nó nhưng vẫn được trỏ tới bằng weak reference. Khi GC xử lý object thuộc trạng thái đó, weak reference có thể được **clear** và object có thể được thu hồi. Không cần chờ heap “gần đầy” theo kiểu thường được liên tưởng với soft reference.

### 2.4. Không dùng thuật ngữ reachability thay cho quyền sử dụng

“GC còn giữ object” không đồng nghĩa “cache value còn đúng”. Một DTO đã bị thu hồi từ cache có thể nạp lại dễ dàng, nhưng một DTO còn trong heap vẫn có thể **stale**, sai tenant hoặc chứa quyền vừa bị thu hồi. Chính sách dữ liệu và chính sách memory là **hai lớp độc lập**.

## 3. Strong reference: mặc định phù hợp với cache có giới hạn

Ví dụ một map thông thường:

~~~java
Map<String, CourseView> cache = new ConcurrentHashMap<>();

cache.put("course:v3:t17:735:vi", courseView);
~~~

`ConcurrentHashMap` giữ **strong references** tới key và value. Sau khi phương thức ghi kết thúc, nếu map còn reachable và entry chưa bị xóa, key/value vẫn được cache giữ mạnh.

### 3.1. Ưu điểm

- Entry không tự biến mất chỉ vì GC đang dọn heap.
- Hành vi hit/miss dễ dự đoán hơn; số entry bị loại phụ thuộc các thao tác và policy của cache.
- Key so theo `equals()`/`hashCode()` thông thường, phù hợp key giá trị được tạo lại mỗi request.
- Hợp lý cho DTO bất biến, hot key, lookup ổn định và cache-aside có TTL/invalidation.

### 3.2. Điểm yếu nếu thiếu giới hạn

~~~text
Cache giữ 2.000.000 DTO
Mỗi DTO + object graph giữ lại trung bình 1 KiB
=> Khoảng 1,9 GiB dữ liệu thô được giữ reachable
~~~

Đây chỉ là ví dụ gần đúng; thực tế còn key, bucket, map nodes, headers, alignment, các object con và overhead GC. Với map chỉ có `put` mà không có giới hạn, lượng giữ lại có thể tiếp tục tăng đến khi heap thiếu chỗ.

**Giải pháp thông dụng không phải đổi tất cả entry sang soft reference.** Với cache nghiệp vụ có key ổn định, thường nên dùng **strong references + giới hạn kích thước/trọng lượng + TTL + invalidation**, ví dụ Caffeine `maximumSize` và `expireAfterWrite`.

## 4. WeakReference: object có thể biến mất sau GC

`java.lang.ref.WeakReference<T>` không giữ mạnh referent. Nếu không còn đường strong/soft tới referent, GC có thể clear weak reference trong một chu kỳ thích hợp.

~~~java
CourseView course = repository.loadCourse(735L);
WeakReference<CourseView> weak = new WeakReference<>(course);

// Trong khi biến course còn là tham chiếu mạnh,
// weak.get() có thể trả về cùng object.
CourseView first = weak.get();

course = null;
first = null;

// Không được giả định object được thu hồi ở ngay thời điểm này.
// GC có thể chưa chạy hoặc vẫn có tham chiếu mạnh khác.
CourseView later = weak.get(); // có thể là object hoặc null
~~~

### 4.1. Khi nào weak reference hữu ích?

- Giữ liên kết tới **object đã có vòng đời do nơi khác quản lý**, không muốn cache trở thành lý do duy nhất giữ object sống.
- Metadata gắn với một instance/type/class mà khi instance đó không còn ở đâu khác, metadata có thể được bỏ.
- Một số bảng canonicalization hoặc association map trong phạm vi kiểm soát được identity/GC.
- Cache tạm cho object còn được nơi khác sở hữu mạnh, **nếu chấp nhận miss bất kỳ khi nào không còn owner**.

Không nên hiểu “weak reference tiết kiệm RAM” là “mọi value cache nghiệp vụ nên dùng weakValues”. Nếu tất cả request đều chỉ giữ DTO trong stack trong vài mili giây, một weak-value cache có thể mất gần hết value trong lần GC tiếp theo.

### 4.2. Kiểm tra `get()` đúng cách

~~~java
WeakReference<CourseView> ref = weakCache.get(key);
CourseView value = (ref == null) ? null : ref.get();

if (value == null) {
    // Có thể chưa từng cache, hoặc referent đã bị GC clear.
    value = loadWithCoordination(key);
}
return value;
~~~

Sau khi `ref.get()` trả một object vào biến local còn được sử dụng, biến `value` là strong reference trong thời gian nó còn live theo ngữ nghĩa chương trình. Nhưng **đọc ref hai lần** có thể cho kết quả khác nhau nếu giữa hai lần không giữ strong reference. Vì thế lấy ra **một lần** rồi sử dụng biến local, không viết `if (ref.get()!=null) use(ref.get())` để phụ thuộc hai lần kiểm tra.

### 4.3. System.gc() không phải phép xác nhận chắc chắn

`System.gc()` chỉ **đề nghị** GC; JVM có thể bỏ qua, trì hoãn hoặc thực hiện theo cơ chế khác. Một test “gọi `System.gc()` rồi assert `weak.get()==null`” không phải test ổn định trên mọi JVM/GC. Khi cần chứng minh một cache có khả năng dọn entry, nên phối hợp kiểm tra logic cấu trúc và một bài tích hợp với GC/memory pressure có timeout và tiêu chí không phụ thuộc vào một lần GC nhất định.

## 5. SoftReference: không phải chính sách TTL hay giới hạn heap chắc chắn

`java.lang.ref.SoftReference<T>` cho phép referent tiếp tục tồn tại khi chỉ còn được giữ mềm, và GC có thể clear nó theo quyết định quản lý bộ nhớ.

~~~java
CourseView loaded = repository.loadCourse(735L);
SoftReference<CourseView> soft = new SoftReference<>(loaded);

loaded = null;

CourseView current = soft.get();
if (current == null) {
    // Referent không còn, phải nạp lại theo cache miss policy.
}
~~~

### 5.1. “Mềm” không nghĩa “giữ đến khi thiếu đúng 10% RAM”

Không có hợp đồng Java chuẩn buộc GC:

- Giữ soft entry tối thiểu 5 phút.
- Chỉ clear khi heap vượt 90%.
- Thu hồi đúng một tỉ lệ entry dưới tải.
- Dọn từ ít được sử dụng nhất theo LRU.
- Ngăn mọi `OutOfMemoryError` khi cache dùng nhiều RAM.

Chi tiết thu hồi soft references phụ thuộc implementation và cấu hình JVM/collector, thời điểm GC, áp lực bộ nhớ và các tham chiếu khác. Đừng viết SLO kiểu “soft cache sẽ tự dọn đúng khi heap còn 5%” — không có bảo đảm đó.

### 5.2. Vì sao soft-value cache thường khó dự đoán?

Giả sử API có 8 JVM, mỗi JVM giữ 50.000 value thông qua soft references. Khi JVM chịu memory pressure và GC clear nhiều value, hàng loạt request kế tiếp trở thành **cache misses**:

~~~text
Memory pressure
   -> GC clear nhiều SoftReference
   -> cache hit ratio giảm đột ngột
   -> hàng nghìn request phải load từ Redis/DB
   -> CPU/network/DB QPS tăng
   -> thời gian phản hồi xấu hơn đúng lúc hệ đang căng
~~~

Soft references có thể hữu ích trong một số trường hợp chuyên biệt, nhưng **không nên coi chúng là giải pháp thay thế cho bounded eviction** khi cần SLO latency và tải nguồn ổn định.

### 5.3. Soft reference cũng không bảo vệ freshness

Một value sourceVersion 41 có thể được giữ mềm dù primary đã commit 42; GC không biết phiên bản nào đúng. Muốn đảm bảo dữ liệu mới, vẫn cần TTL/invalidation/commit watermark/version check và chính sách read-your-writes.

## 6. Bảng so sánh strong, weak, soft

| Thuộc tính | Strong reference | Weak reference | Soft reference |
| --- | --- | --- | --- |
| Giữ referent sống khi chỉ cache còn giữ? | **Có** | **Không**, có thể bị thu hồi khi GC xử lý weakly reachable | **Có thể** tạm giữ, nhưng GC có thể clear |
| Khi nào bị dọn? | Khi mất strong reachability từ cache và các nơi khác | Theo GC khi không còn strong/soft reachability | Theo quyết định GC, thường liên quan áp lực bộ nhớ |
| TTL/thời gian sống cam kết? | Không, trừ policy bổ sung | **Không** | **Không** |
| Hit ratio dễ dự đoán? | Tương đối, khi có size/TTL policy | Không nếu không có owner mạnh | Không ổn định dưới GC/memory pressure |
| Phù hợp key theo giá trị (`String`/record tạo mới)? | Thường có | Phải hiểu weak-key identity/retention | Không giải quyết key identity |
| Có thay `maximumSize`/TTL? | Không | Không | Không |
| GC tác động rõ lên cache? | Qua áp lực heap, không clear entry còn strong | Có thể clear referent và gây miss | Có thể clear hàng loạt và gây miss |
| Ứng dụng điển hình | L1 Caffeine bounded DTO cache | Association theo vòng đời owner | Trường hợp đặc biệt chấp nhận thu hồi không đoán trước |

**Lưu ý:** GC roots/đường reachable khác vẫn có thể giữ referent được trỏ tới bằng weak/soft reference. Bảng mô tả trường hợp **chỉ còn loại tham chiếu đó** từ cache.

## 7. WeakHashMap: weak key, strong value

`WeakHashMap<K,V>` là map với **weak references tới key**. Nó không mặc định giữ value bằng weak reference. Một entry có thể bị loại sau khi key không còn strong reachability ở nơi khác; chính sách đó khác TTL.

~~~java
Map<LookupKey, CourseView> weakKeyMap = new WeakHashMap<>();

LookupKey key = new LookupKey(17L, 735L, "vi");
weakKeyMap.put(key, repository.loadCourse(735L));

// Khi key còn được giữ mạnh, lookup có thể hoạt động:
CourseView value = weakKeyMap.get(
    new LookupKey(17L, 735L, "vi"));

key = null;
// Khi không còn strong references tới key gốc và GC xử lý,
// entry có thể bị loại; không có mốc thời gian chắc chắn.
~~~

Giả sử `LookupKey` là record hoặc class hiện thực `equals()`/`hashCode()` đúng theo nội dung. `WeakHashMap` dùng ngữ nghĩa equality của key khi tra cứu trong lúc entry còn tồn tại; việc tra bằng **object khác nhưng equals** có thể thành công. Đó là điểm **khác** Caffeine `weakKeys()`, sẽ xét ở phần sau.

### 7.1. Bẫy số một: value giữ mạnh key

Nếu value có trường tham chiếu ngược tới key:

~~~java
final class CachedComputation {
    private final LookupKey originalKey;
    private final byte[] payload;

    CachedComputation(LookupKey key, byte[] payload) {
        this.originalKey = key;
        this.payload = payload;
    }
}

WeakHashMap<LookupKey, CachedComputation> map =
    new WeakHashMap<>();

LookupKey key = new LookupKey(17L, 735L, "vi");
map.put(key, new CachedComputation(key, new byte[1024]));
key = null;
~~~

Đồ thị mạnh lúc đó:

~~~text
GC root -> WeakHashMap -> STRONG VALUE -> originalKey
                          ^                    |
                          |____ strong ________|
WeakHashMap --weak key--------------------------> originalKey
~~~

Vì map giữ value mạnh và value giữ lại key mạnh, **key vẫn strongly reachable**. Weak key trong map không tự giúp entry biến mất. Đây là một lỗi retention phổ biến, đặc biệt với value/closure/listener có tham chiếu ngược hoặc giữ object chủ sở hữu.

### 7.2. Bẫy số hai: key được tạo tạm cho mỗi request

Trong ví dụ đầu, `LookupKey` gốc có thể không còn ai giữ sau khi method kết thúc. Entry có thể bị GC thu hồi dù cache vừa put và TTL nghiệp vụ chưa hết. Với cache key giá trị như `tenant:id:locale`, strong keys + TTL/size policy thường dễ kiểm soát hơn.

### 7.3. Bẫy số ba: đồng thời

`WeakHashMap` **không thread-safe**. Trong service nhiều request, không chia sẻ map này giữa các thread nếu chưa có đồng bộ thích hợp. `Collections.synchronizedMap` có thể dùng cho thao tác riêng lẻ, nhưng vòng lặp/iterator vẫn đòi quản lý lock theo tài liệu; với cache production nên ưu tiên thư viện concurrent cache chuyên dụng.

### 7.4. Tránh nhầm entry biến mất với bug dữ liệu

Vì GC có thể dọn weak key sau lần truy cập, `size()` và `get()` có thể phản ánh số entry thay đổi dù ứng dụng không gọi `remove()`. Một `get()==null` có thể nghĩa key không có, value đã không còn, hoặc map đã expunge entry; không thể coi đó là bằng chứng đối tượng **không tồn tại trong database**.

## 8. ReferenceQueue: nhận biết referent đã được clear

`ReferenceQueue<T>` cho phép code xử lý các reference được JVM đưa vào hàng đợi theo quá trình xử lý GC. Nó hữu ích khi cache tự viết cần dọn **entry metadata** sau khi referent không còn.

Ví dụ minh họa dùng weak values và xóa đúng mapping của reference đã chết:

~~~java
import java.lang.ref.Reference;
import java.lang.ref.ReferenceQueue;
import java.lang.ref.WeakReference;
import java.util.concurrent.ConcurrentHashMap;

final class WeakValueStore {
    private final ReferenceQueue<CourseView> queue = new ReferenceQueue<>();
    private final ConcurrentHashMap<String, ValueRef> values =
        new ConcurrentHashMap<>();

    private static final class ValueRef
            extends WeakReference<CourseView> {
        final String key;

        ValueRef(
                String key, CourseView value,
                ReferenceQueue<CourseView> queue) {
            super(value, queue);
            this.key = key;
        }
    }

    void put(String key, CourseView value) {
        drainQueue();
        values.put(key, new ValueRef(key, value, queue));
    }

    CourseView get(String key) {
        drainQueue();
        ValueRef ref = values.get(key);
        return ref == null ? null : ref.get();
    }

    void drainQueue() {
        Reference<? extends CourseView> polled;
        while ((polled = queue.poll()) != null) {
            if (polled instanceof ValueRef dead) {
                values.remove(dead.key, dead);
            }
        }
    }
}
~~~

Đoạn code minh họa trên giả định Java hỗ trợ pattern matching cho `instanceof` (Java 16+ theo phiên bản ngôn ngữ phù hợp) và đã có kiểu `CourseView`. Đây **không phải cache production-ready**: nó chưa có max size, TTL, single-flight, source reload, metric và lỗi. Nó chỉ giải thích **ReferenceQueue + cleanup**.

### 8.1. Vì sao `remove(key, deadRef)` quan trọng?

Giả sử value A của key K đã được clear; trước lúc cleanup chạy, request khác put value B mới cho K. Nếu cleanup gọi `remove(K)` vô điều kiện, nó sẽ **xóa cả B mới**. `remove(K, deadRef)` chỉ xóa entry khi map vẫn giữ **chính reference cũ** tương ứng.

### 8.2. Enqueue không phải lịch TTL

GC và queue processing **không cung cấp thời điểm hết hạn chính xác**. Không thiết kế SLA “entry sẽ được dọn sau 60 giây nhờ ReferenceQueue”. Nếu cần TTL hoặc theo dõi memory, dùng expiration/maintenance có policy rõ.

## 9. Caffeine mặc định: strong keys và strong values

Caffeine là một lựa chọn phổ biến cho **L1 cache trong JVM**. Cấu hình khởi đầu cho DTO nghiệp vụ thường là:

~~~java
Cache<String, CourseView> courseCache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
~~~

Khi không bật weak/soft reference, Caffeine mặc định giữ key/value theo **strong references**; eviction/expiration/explicit invalidation kiểm soát tuổi và working set.

### 9.1. Tại sao strong + bounded thường dễ vận hành?

1. Key `String` được tạo lại theo cùng nội dung vẫn có thể hit theo `equals()`/`hashCode()`.
2. Mức tối đa dự kiến có thể đặt bằng `maximumSize` hoặc `maximumWeight` cùng `weigher` phù hợp.
3. TTL theo lần ghi/truy cập có ngữ nghĩa rõ hơn “GC khi nào muốn”.
4. Có thể đo hit/miss, load success/failure, eviction và kết hợp với GC/memory metrics.
5. Mutation/invalidation có đường kiểm soát tường minh, không trông chờ GC phát hiện nguồn vừa đổi.

**Giới hạn:** `maximumSize` là chính sách eviction của cache, không phải hard bound chính xác từng thời điểm cho số object/bytes giữ trong heap dưới mọi concurrency. `maximumWeight` phụ thuộc hàm `weigher` do ứng dụng định nghĩa, không tự đo deep heap size. Cần giám sát heap thực tế và kích thước payload.

### 9.2. Không tự cache object mutable chia sẻ

Nếu `CourseView` là object mutable, một request có thể thay đổi nó ngay trong cache, làm request khác thấy trạng thái chưa được xác minh. Nên cache **immutable DTO** hoặc snapshot có contract rõ; cập nhật source qua transaction rồi invalidate/refresh thay vì mutate object cache tùy tiện.

## 10. Caffeine weakKeys(): không chỉ thay đổi khi GC

~~~java
Cache<LookupKey, CourseView> cache = Caffeine.newBuilder()
    .weakKeys()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .build();
~~~

Khi bật `weakKeys()`, Caffeine giữ keys bằng weak references và **so sánh keys theo identity (`==`)**, khác với ngữ nghĩa `equals()` thông thường. Đây là khác biệt dễ làm cache nghiệp vụ bị miss.

### 10.1. Hai key cùng nội dung chưa chắc hit

~~~java
record LookupKey(long tenantId, long courseId, String locale) {}

LookupKey a = new LookupKey(17, 735, "vi");
LookupKey b = new LookupKey(17, 735, "vi");

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false

cache.put(a, repository.loadCourse(735L));

// Với weakKeys(), getIfPresent(b) không tương đương a:
CourseView fromB = cache.getIfPresent(b); // thường là null
CourseView fromA = cache.getIfPresent(a); // có thể hit
~~~

Trong một cache default strong keys, hai key kiểu record `a`/`b` có cùng nội dung có thể dùng chung entry. Với `weakKeys()`, chúng là **hai object identity khác nhau**. Dù a vẫn còn strong reachable, lookup bằng b cũng có thể miss.

### 10.2. Khi weakKeys hợp lý

Một use case là metadata gắn với **chính object identity** của key, ví dụ `Class<?>`, descriptor hoặc handle có vòng đời được nơi khác sở hữu. Khi owner không còn dùng key object, cache không muốn là lý do duy nhất giữ key/class loader sống.

Tuy nhiên, `Class<?>` hoặc classloader có thể bị giữ mạnh ở nơi khác, nên weakKeys không tự chứng minh class unloading sẽ xảy ra. Value cũng không được vô tình giữ mạnh key/classloader ngược trở lại.

### 10.3. Khi weakKeys không hợp lý

- REST endpoint tạo `new LookupKey(...)` trên từng GET.
- Key dạng `String.format(...)` hoặc nối chuỗi mới từng request.
- Business lookup dựa trên `equals/hashCode` của record.
- Nhu cầu TTL/read-your-writes yêu cầu entry tồn tại trong một khoảng nhất định.

Trong các trường hợp đó, **strong keys với size+TTL** thường hợp lý hơn. Không dùng `String.intern()` chỉ để “chữa” identity misses mà không đánh giá tác động retention, phạm vi và lượng key.

## 11. Caffeine weakValues() và softValues()

### 11.1. Weak values

~~~java
Cache<String, CourseView> weakValueCache = Caffeine.newBuilder()
    .weakValues()
    .maximumSize(10_000)
    .build();
~~~

Giá trị được cache giữ yếu; nếu không có strong references khác tới `CourseView`, GC có thể clear nó. Caffeine áp dụng **identity equality** cho values khi dùng `weakValues()`, khác với so sánh nội dung của value theo `equals()`. Điều này có thể ảnh hưởng những thao tác `asMap`/conditional removal hay so sánh value; không được suy từ hành vi strong-value map.

Với DTO ngắn hạn được tạo ra chỉ để cache, weakValues có thể làm hit ratio giảm mạnh sau GC. Nếu một source/service khác đang giữ value mạnh, cache có thể tiếp tục hit nhưng thời gian sống phụ thuộc vào **owner bên ngoài**.

### 11.2. Soft values

~~~java
Cache<String, CourseView> softValueCache = Caffeine.newBuilder()
    .softValues()
    .maximumSize(10_000)
    .build();
~~~

`softValues()` dùng soft references cho values; việc thu hồi phụ thuộc GC và áp lực heap. Caffeine cũng sử dụng ngữ nghĩa identity cho value khi chọn cách tham chiếu này. Đây **không phải cơ chế bảo đảm một lượng RAM cụ thể**, không thay thế việc đặt `maximumSize`, TTL hay cơ chế chống cache stampede.

### 11.3. Đặt cả giới hạn và reference policy khi cần

Weak/soft references là **cách giữ object**, còn `maximumSize`/`expireAfterWrite` là **chính sách loại entry**. Có thể kết hợp trong những trường hợp phù hợp, nhưng một số entry vẫn có thể biến mất **trước** thời hạn policy do GC; vì vậy không hứa “TTL 2 phút nghĩa là weak entry luôn sống đủ 2 phút”.

### 11.4. Không gán mặc định một lựa chọn cho mọi cache

| Trường hợp | Gợi ý bắt đầu | Vì sao |
| --- | --- | --- |
| DTO cache-aside theo String/record key | Strong key/value + size/TTL | Hit ổn định, key theo giá trị |
| Metadata gắn với object identity sống ở nơi khác | `weakKeys()` khi đã kiểm tra key/value graph | Không giữ object chủ sở hữu chỉ vì cache |
| Value là object có owner mạnh ở nơi khác và không muốn cache kéo dài vòng đời | `weakValues()` nếu miss tự nhiên được chấp nhận | GC có thể thu hồi khi owner nhả |
| Value lớn, muốn tự thích ứng áp lực heap | Trước hết bounded strong cache và benchmark | Soft reference không cho SLA ổn định |
| Cần eviction theo số bytes gần đúng | `maximumWeight` + `weigher` và đo heap | Trọng lượng được định nghĩa rõ hơn GC heuristic |
| Dữ liệu phải nhất quán ngay (quyền, thanh toán) | Đường nguồn/validation đủ mạnh, có thể không L1 | Reference type không sửa stale |

## 12. Mối quan hệ giữa TTL, eviction và GC

Ba yếu tố này có thể làm entry biến mất vì **ba lý do khác nhau**:

~~~mermaid
flowchart TD
    A["Cache entry hiện có"] --> B{"Entry còn trong policy?"}
    B -->|"TTL hết / evict / invalidate"| C["Miss / reload"]
    B -->|"Policy vẫn cho phép"| D{"Referent còn reachable?"}
    D -->|"Strong cache giữ value"| E["Value có thể hit"]
    D -->|"Weak/soft đã bị GC clear"| C
    D -->|"Weak/soft chưa bị clear"| E
~~~

### 12.1. TTL không dọn toàn bộ object graph ngay lập tức

Một entry expired theo TTL **không được phép dùng** theo cache API, nhưng việc dọn map node/object có thể diễn ra theo maintenance hoặc hoạt động khác. Caffeine có cơ chế bảo trì nội bộ; `cleanUp()` hữu ích trong vài tình huống kiểm tra, nhưng không được suy rằng heap sẽ giảm ngay tức khắc sau khi gọi.

### 12.2. GC không biết invalidation nghiệp vụ

Writer vừa cập nhật khóa học v42 → v43 ở database. Một strong-value Caffeine L1 có thể giữ v42 tới TTL hoặc invalidation; soft/weak reference cũng **không chắc bị clear đúng lúc commit**. Để giữ độ mới, cần after-commit invalidation, generation/sourceVersion hoặc kiểm tra nguồn theo yêu cầu của API.

### 12.3. Expire-after-access có thể giữ hot value quá lâu

Một key cực nóng liên tục được truy cập có thể không hết hạn theo `expireAfterAccess` trong thời gian dài. Nếu dữ liệu nguồn thay đổi mà invalidation bị mất, entry vẫn stale. Khi yêu cầu một giới hạn tuổi từ lần nạp, dùng `expireAfterWrite` hoặc deadline logic; không xem “được truy cập thường xuyên” là “đủ mới”.

### 12.4. Soft reference không ngăn hết OutOfMemoryError

Ngay cả khi GC có thể clear soft entries, ứng dụng vẫn có thể hết bộ nhớ do object đang strongly reachable, array lớn, direct memory, native allocations hoặc memory fragmentation. Cấu hình `softValues()` không là phương án thay thế cho **heap sizing, bounded cache và đo memory toàn tiến trình**.

## 13. Chọn dung lượng theo bytes thay vì chỉ đếm entry

`maximumSize(20_000)` giới hạn số entry theo policy, không nói cache giữ bao nhiêu bytes. Nếu value lớn không đều:

~~~text
19.000 key x 500 bytes      ≈ 9,1 MiB dữ liệu thô
 1.000 key x 200 KiB        ≈ 195,3 MiB dữ liệu thô
=> 20.000 key nhưng phần lớn bytes thuộc 1.000 key lớn.
~~~

Một cache trong JVM nên cân nhắc:

1. Dùng **maximumWeight + weigher** dựa trên byte estimate hoặc cost hợp lý.
2. Đo object graph/heap thật bằng profiler khi cần; payload bytes sau serialize **không bằng** deep heap size của DTO.
3. Hạn chế cache object quá lớn hoặc giữ compressed bytes nếu đo thấy phù hợp.
4. Không dùng key/value giữ reference tới request context, connection, thread hay object chứa dữ liệu rộng hơn dự kiến.
5. Theo dõi GC pause, allocation rate, RSS/heap và hit rate **cùng lúc**.

### 13.1. Ví dụ maximumWeight với trọng số ước tính

~~~java
record WeightedCourseView(CourseView data, int estimatedBytes) {}

Cache<String, WeightedCourseView> cache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, WeightedCourseView value) ->
        Math.max(1, value.estimatedBytes()))
    .recordStats()
    .build();
~~~

Con số 64 MiB là **ngân sách trọng lượng ứng dụng ước tính**, không phải cam kết heap không thể vượt 64 MiB. Trọng số được gán khi entry được nạp/cập nhật theo policy; nếu `CourseView` mutable và tăng kích thước bên trong mà không thay entry, `weigher` không tự biết số bytes đã đổi. Hãy ưu tiên DTO bất biến và kiểm tra chênh lệch giữa estimated weight với heap thực.

## 14. Caffeine L1 + Redis L2: GC chỉ tác động local

~~~mermaid
flowchart LR
    A["API instance A"] --> L1A["Caffeine L1 A"]
    B["API instance B"] --> L1B["Caffeine L1 B"]
    L1A -->|"Miss"| Redis["Redis L2 shared"]
    L1B -->|"Miss"| Redis
    Redis -->|"Miss"| DB["DB / nguồn"]
~~~

Nếu GC ở API A clear nhiều weak/soft entries:

- API A có thể tăng **L1 misses** và gọi Redis nhiều hơn.
- API B có GC khác và hit ratio khác; không có “một GC chung”.
- Redis L2 có thể vẫn hit, giúp tránh tăng DB QPS nếu value còn đúng.
- Nếu Redis cũng cold/outage hoặc invalidated, nhiều JVM có thể cùng đọc database và gây stampede.

**Redis không chịu quy tắc Java weak/soft references** của Caffeine: Redis quản lý key/value theo bộ nhớ, TTL, eviction và topology của chính Redis. GC Java của một JVM không làm một Redis key tự bị xóa.

### 14.1. Reset tuổi nguồn khi nạp L2 → L1

~~~text
T0: Redis nạp v42, hardExpiresAt=T0+120s.
T0+115s: API A L1 miss, Redis hit v42.
T0+115s: API A put L1, expireAfterWrite=30s.
T0+130s: L1 vẫn có thể trả v42 nếu không check deadline.
~~~

Nếu dữ liệu chỉ được phép phục vụ tới `T0+120s`, copy sang L1 không được biến value thành “mới thêm 30 giây”. Lưu `loadedAt`/`hardExpiresAt` hoặc deadline phù hợp trong envelope và kiểm tra trên hit. Strong/weak/soft references không giải quyết lỗi freshness này.

### 14.2. Invalidation tới các L1 khác nhau

Redis `DEL key` không tự `invalidate(key)` trên mọi Caffeine L1. Có thể fan-out event, TTL L1 ngắn, generation check hoặc resync khi reconnect tùy consistency SLO. Pub/sub best-effort có thể bị bỏ lỡ khi instance offline; với trường hợp cần bền vững hơn cân nhắc outbox/stream và reconciliation.

### 14.3. Không cache quyết định quyền chỉ dựa vào weak/soft

Nếu quyền của user bị thu hồi ở nguồn mà API B vẫn có value L1 trả “ALLOWED”, GC không có nghĩa vụ thu hồi nó ngay. Với quyết định bảo mật yêu cầu hiệu lực tức thời, phải dùng điểm kiểm tra có mức nhất quán phù hợp hoặc cơ chế version/epoch rõ ràng, không phụ thuộc loại tham chiếu của cache.

## 15. GC-induced misses có thể dẫn tới cache stampede

Một key `course:735` có 1.000 request/s, source load mất 100 ms. Nếu value L1 bị clear khi GC và nhiều request đồng thời thấy miss:

~~~text
1.000 requests/s * 0,100 s = khoảng 100 request
~~~

Nếu không có cơ chế gộp load, có thể phát sinh nhiều lượt truy vấn nguồn cho **một key** trước khi entry được nạp lại. Đây là phép ước lượng thô theo lưu lượng trung bình, chưa xét burst, mạng, queue hay số instance.

### 15.1. Caffeine local atomic loader

~~~java
Cache<String, CourseView> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

CourseView result = cache.get(
    "course-public:v3:t17:735:vi",
    key -> repository.loadCourse(735L));
~~~

`cache.get(key, mappingFunction)` có semantics nạp nguyên tử theo key của Caffeine trong **cache instance đó**, giúp tránh nhiều mapping functions cùng key chạy đồng thời. Nếu value bị GC clear khi dùng weak/soft value, một loader tiếp theo sẽ cần chạy; single-flight giúp giảm burst local, nhưng nhiều JVM vẫn có thể mỗi JVM một loader.

### 15.2. Spring Cache sync=true không tự là distributed lock

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #courseId + ':' + #locale",
    sync = true
)
public CourseView getCourse(long tenantId, long courseId, String locale) {
    return repository.loadCourse(courseId);
}
~~~

`sync=true` đề nghị cache provider đồng bộ việc nạp cùng key khi hỗ trợ; phạm vi đồng bộ do provider quyết định. Nó **không mặc định tạo một Redis distributed lease** và cũng không sửa sự cố stale/replica lag. Với cấu hình Spring proxy thông thường, self-invocation trong cùng bean có thể không qua cache interceptor.

### 15.3. Chọn chính sách fallback an toàn

Khi Redis lỗi cùng lúc nhiều L1 entry mất vì GC, nếu tất cả miss đều truy vấn DB, nguồn có thể bị quá tải. Cần rate limit, source-load concurrency/bulkhead, timeout, circuit breaker và fallback theo yêu cầu của từng API. Stale-while-revalidate chỉ được dùng với dữ liệu được phép cũ; không trả stale cho quyền truy cập cần cập nhật tức thời.

## 16. Các nguồn giữ strong reference ngoài ý muốn

Đổi cache sang weak key/value **không giải quyết** các trường hợp object vẫn bị giữ mạnh ở nơi khác:

| Nguồn giữ object | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| Static field/singleton | Static map/list không bao giờ clear | Heap dump, retained path từ GC roots |
| Listener/callback | Event bus giữ listener, listener giữ DTO/classloader | Lifecycle registration/unregistration |
| ThreadLocal | Thread trong pool giữ context sau request | Clear trong `finally`, kiểm tra retained graph |
| Executor task/future | Task chưa hoàn tất giữ closure/DTO | Queue size, task completion/cancellation |
| Value tham chiếu ngược key | `WeakHashMap` value có trường `originalKey` | Retained path qua value |
| ClassLoader/plugin | Static cache giữ `Class<?>`/metadata | Class unloading/JFR/heap dump |
| Large collection/object graph | Cache value giữ cả entity graph | Deep object size, thiết kế DTO riêng |

**Cách debug hữu ích:** tìm **retained paths to GC roots** trong heap dump, không chỉ nhìn tổng số object của class. Một cache value có thể chỉ vài byte payload nhưng giữ cả graph lớn qua các trường liên kết.

### 16.1. Cache không giữ request-scoped state

Không cache controller request, `HttpServletRequest`, `SecurityContext`, transaction handle, socket hoặc kết nối DB như value dùng chung. Những object này có vòng đời và quyền sở hữu riêng, dễ gây leak, race hoặc rò thông tin người dùng.

## 17. Đo lường hit, heap và GC cùng lúc

Một dashboard chỉ có hit ratio là chưa đủ. Nếu đổi từ strong sang softValues khiến heap giảm 15% nhưng DB QPS tăng 4 lần, đó không đương nhiên là tối ưu.

| Metric logic | Câu hỏi | Lưu ý |
| --- | --- | --- |
| `cache_l1_hit_total` / `cache_l1_miss_total` | Độ hiệu quả L1 thay đổi ra sao? | Phân biệt cache name và instance |
| `cache_eviction_total` | Entry bị loại vì policy nào? | Phân biệt eviction theo size/TTL với GC-collected khi provider có hỗ trợ |
| `cache_estimated_size` | Số entry ước lượng | Không đồng nghĩa exact heap bytes |
| `jvm_memory_used_bytes` | Heap còn dùng bao nhiêu? | Quan sát committed/max và vùng heap theo collector |
| `jvm_gc_pause_seconds` | p95/p99 GC pause có ảnh hưởng request? | Tùy collector và loại pause |
| `jvm_gc_overhead` | CPU/time spent in GC | Cần xem cùng allocation và live-set |
| `allocation_bytes_per_request` | L1 miss/decode có tạo nhiều object? | Đo bằng profiler/JFR khi cần |
| `source_load_started_total` | Bao nhiêu lượt đọc Redis/DB được kích hoạt? | Miss storm sau GC là dấu hiệu |
| `redis_get_total` / `redis_rtt_seconds` | L1 miss đẩy thêm bao nhiêu traffic sang L2? | L1 weak/soft không đồng nghĩa DB miss |
| `source_db_reads_total` | Có tăng tải nguồn sau memory pressure? | Phân biệt L2 hit và miss |
| `cache_stale_served_total` | Có phục vụ dữ liệu cũ ngoài SLO? | Reference type không tự sửa stale |
| `api_request_duration_seconds` | p50/p95/p99 có được cải thiện? | Quan sát lúc GC xảy ra |

Tên metric minh họa; Micrometer/Caffeine stats, JVM JFR, GC logs và hệ quan sát có thể dùng để thu thập. Không đưa full cache key, user ID hay token làm metric label có cardinality cao; có thể dùng trace/log lấy mẫu và ẩn dữ liệu nhạy cảm.

### 17.1. Phân biệt nguyên nhân miss

Không phải mọi provider đều cung cấp sẵn label “miss vì GC clear weak value” cho từng lookup. Có thể dùng removal listener/cause và instrumentation tùy API, kết hợp timeline GC và sampling. Không tự kết luận **mỗi miss xuất hiện ngay sau GC là do weak/soft reference**: TTL, eviction, invalidation và cache cold start cũng tạo miss.

### 17.2. Đo heap chứ không chỉ serialized bytes

Một `CourseView` có JSON 2 KiB có thể giữ nhiều String/List/Map và số byte heap khác. Heap live-set, retained size, allocation rate, GC pause và các vùng off-heap cần được xem đúng theo đường sử dụng. Redis RAM cũng độc lập với heap của JVM.

### 17.3. So sánh theo cùng workload

Để so strong vs weak/soft một cách có ích, giữ nguyên:

- Java/GC/JVM flags, heap size, CPU và deployment topology.
- Kích thước value, entropy, số key, phân bố hot/cold và request rate.
- Caffeine size/TTL và serializer nếu có.
- Redis hit ratio, source read latency và lịch invalidation.
- Khoảng thời gian warm-up, concurrency và số lần lặp.

Đo cả **steady state** và tình huống memory pressure; báo p95/p99, hit ratio và DB QPS thay vì chỉ memory sau một lần chạy.

## 18. Kiểm thử đúng với GC và concurrent requests

### 18.1. Một số assertion có thể kiểm thử quyết định

Các trường hợp sau **không cần ép GC**:

1. Với strong-key Caffeine, hai `LookupKey` có `equals()==true` đều đọc cùng entry.
2. Với `weakKeys()`, hai key khác object identity có thể miss dù `equals()==true`.
3. Khi key có owner strong, weak-key entry vẫn có thể hit theo identity của object đó.
4. Với `maximumSize`/TTL, kiểm tra policy theo provider và clock/test facilities thích hợp.
5. Với nguồn trả lỗi, cache không biến timeout thành `NOT_FOUND`.
6. Với nhiều request cùng key, loader được gộp theo phạm vi cache instance.

### 18.2. Những assertion không nên đóng khung thời gian cố định

~~~java
WeakReference<Object> ref = new WeakReference<>(new Object());
System.gc();
assert ref.get() == null; // KHÔNG là test portable/đáng tin
~~~

GC có thể không chạy đúng lúc, object có thể được giữ tạm theo tối ưu compiler/runtime, collector khác nhau có hành vi khác nhau. Nếu cần một **integration test** chứng minh entry có thể được dọn:

- Tạo referent trong phạm vi riêng, tránh biến strong sống lâu.
- Theo dõi `ReferenceQueue` hoặc hành vi provider theo **eventual observation**.
- Dùng timeout và giới hạn memory pressure trong môi trường thử nghiệm, không khẳng định chắc một lần `System.gc()` đủ.
- Ghi rõ test có thể phụ thuộc collector/environment; không coi đó là unit test quyết định.
- Dùng heap dump/JFR để xác minh retained references nếu điều nghi ngờ là **leak**, thay vì yêu cầu GC dọn ngay.

### 18.3. Ma trận ca thử

| Ca | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Strong map giữ value | Strong cache key/value, không invalidate | Value vẫn được cache giữ khi chỉ entry còn tham chiếu mạnh |
| Weak reference không có owner | Chỉ còn `WeakReference` tới referent | Có thể được GC clear; không giả định mốc thời gian |
| Soft reference dưới pressure | Memory pressure có kiểm soát | Có thể mất entry; đánh giá ảnh hưởng hit ratio |
| WeakHashMap value giữ key | Value tham chiếu ngược original key | Bẫy retention được nhận diện |
| WeakHashMap key không ai giữ | Key tạm qua method | Entry có thể mất trước TTL mong muốn |
| Caffeine weakKeys identity | Hai records equals nhưng không `==` | Lookup bằng key khác không hit |
| Caffeine weakValues | Value không còn strong owner | Entry có thể miss sau GC |
| Caffeine strong + max size | Thêm nhiều key hơn ngân sách | Eviction có kiểm soát, theo policy |
| ReferenceQueue race | Old weak ref cleared, key đã put new value | Cleanup không xóa mapping mới |
| GC pause/cpu pressure | Vary heap/collector được kiểm soát | Quan sát p99, GC time và throughput |
| Multi-JVM L1 | Một JVM GC, JVM khác không | Không có “GC chung”; Redis còn có thể hit |
| Redis outage sau GC misses | L1 miss hàng loạt, L2 lỗi | Bulkhead/timeout bảo vệ DB |
| Hot key miss đồng thời | 100 request cùng key | Load coalescing ở phạm vi mong đợi |
| DB commit/invalidation | Cache đang giữ v41, nguồn v42 | Reference type không làm stale thành đúng |
| Negative cache | Source timeout hoặc replica lag | Không trả false NOT_FOUND theo policy |
| Tenant isolation | Hai tenant cùng ID | Không chia sẻ cached value sai scope |
| JVM restart | Caffeine mất hoàn toàn | Cold-start/warm-up được xử lý |
| Mutable value | Một request mutate DTO trong L1 | Test phát hiện state leakage; chuyển sang immutable |
| Classloader lifecycle | Plugin/module unload sau khi nhả owner | Không có static/value chain giữ classloader ngoài ý muốn |

### 18.4. Test stress có barrier

~~~text
T0: Caffeine L1 không có key K, Redis L2 có sourceVersion=42.
T1: 100 request đồng thời đọc K ở một JVM.
T2: Ghi nhận số L1 loads, Redis GET và DB SELECT thực.
T3: Mô phỏng L1 entry không còn usable (GC-clear có kiểm soát hoặc invalidate).
T4: Phát 100 request cùng key lần nữa.
T5: Redis outage trong một vòng thử riêng.

ASSERT:
  - Trong phạm vi single-flight local, không có 100 source loaders độc lập.
  - Redis hit không bị biến thành DB miss vô cớ.
  - Khi Redis lỗi, DB concurrency bị giới hạn, không timeout dây chuyền.
  - Không trả value dưới minSourceVersion hoặc sai tenant.
  - p95/p99, heap/GC và DB QPS nằm trong mục tiêu đo được.
~~~

Không đánh đồng `invalidate` (deterministic test trigger) với việc chứng minh GC tự clear weak/soft references. Dùng hai nhóm test riêng: **concurrency correctness** và **GC/reachability observation**.

## 19. Bài tập tình huống: chọn loại tham chiếu cho L1 cache

Một nền tảng học trực tuyến dùng:

- 8 instance Spring Boot, mỗi instance có Caffeine L1.
- Redis L2 chung và PostgreSQL làm nguồn.
- 1.500 GET/giây cho metadata khóa học; L1 hit 85% khi dùng strong values.
- Cache L1 chứa 30.000 entry, mỗi DTO giữ trung bình 2 KiB payload thô (không gồm overhead).
- JVM heap tối đa 1 GiB; lúc giờ cao điểm, GC pause p99 tăng và hit ratio thỉnh thoảng giảm.
- `LookupKey(tenantId, courseId, locale)` là một record được tạo **mới cho mỗi request**.
- Nhóm đề xuất đổi Caffeine sang `weakKeys().softValues()` để “GC tự quản lý”.
- Một số quyền học viên bị thu hồi cần có hiệu lực ngay; read replica có thể trễ 2 giây.

**Câu hỏi:**

1. Tại sao `weakKeys()` gây rủi ro hit ratio với record key mới từng request dù `equals()` đúng?
2. `softValues()` có bảo đảm giữ entry 30 giây hoặc heap không bao giờ OOME không?
3. Tính dung lượng value thô gần đúng của 30.000 entry × 2 KiB; vì sao đó không phải kích thước heap cuối cùng?
4. Nên bắt đầu bằng chính sách cache nào nếu muốn giới hạn heap mà vẫn giữ hit ổn định?
5. Khi GC clear soft values hàng loạt, Redis L2 và database có thể bị ảnh hưởng thế nào?
6. Nếu API vừa invalidate Redis nhưng một L1 vẫn giữ positive permission v41, GC có tự giải quyết bảo mật không?
7. Khi Caffeine đang cache theo key và value tham chiếu ngược key, `WeakHashMap` có thu hồi key như kỳ vọng không?
8. Chọn ít nhất sáu metric và năm ca kiểm thử để quyết định strong/weak/soft theo dữ liệu.

### 19.1. Gợi ý lời giải

**1.** Caffeine `weakKeys()` dùng **object identity (`==`)**. Hai record `LookupKey` có cùng nội dung nhưng là hai object khác nhau, nên không hit theo `equals()` thông thường. Chỉ cần GC dọn key gốc, entry còn có thể biến mất hoàn toàn.

**2.** Không. Soft reference có thể bị clear theo GC/memory policy, không có minimum lifetime; nó không thay thế giới hạn heap, cũng không loại trừ mọi nguyên nhân OOME.

**3.** `30.000 × 2 KiB = 60.000 KiB ≈ 58,6 MiB` dữ liệu thô. Số này chưa gồm object header, String, collection, key, map nodes, metadata và các referent khác; cần đo retained heap size.

**4.** Thử **strong key/value + maximumSize hoặc maximumWeight + expireAfterWrite + recordStats**, dùng immutable DTO, profiling và điều chỉnh admission. Nếu value size phân bố lệch, cân nhắc weight theo size estimate.

**5.** Khi L1 mất value, Redis GET/s tăng. Nếu Redis có entry đúng, DB có thể chưa tăng; nếu Redis miss/outage, DB QPS tăng và có nguy cơ stampede. Dùng single-flight, capacity limit và timeout.

**6.** Không. GC không biết mutation/quyền. Phải dùng kiểm tra quyền đủ mới, invalidation fan-out hoặc version/epoch theo hợp đồng, không chờ weak/soft clear.

**7.** Không nếu value giữ strong reference tới key; map giữ value mạnh rồi value giữ key làm key tiếp tục strongly reachable.

**8.** Đo L1 hit/miss, eviction, heap live-set, GC pause/time, allocation, Redis GET/RTT, source QPS, DB pool wait, API p95/p99, stale-permission incidents. Test equality-vs-identity, value→key retention, GC observation, hot-key miss, Redis outage, multi-instance invalidation và minSourceVersion.

## 20. Checklist thiết kế cache trong JVM

~~~text
Object còn strong reachable từ đâu? Có dùng heap dump/retained path chưa?
Cache dùng strong key/value hay đã bật weakKeys/weakValues/softValues?
Business key so theo equals/hashCode hay theo object identity?
Mỗi request có tạo mới String/record key không?
WeakHashMap value có giữ strong reference ngược tới key không?
ReferenceQueue cleanup có tránh xóa entry mới khi old ref bị clear không?
Đã tách GC reachability khỏi TTL/eviction/invalidation nghiệp vụ chưa?
MaximumSize/maximumWeight và Expiry đã được đặt theo workload chưa?
Weigher là size estimate hay thực sự đo object graph?
Cache value có immutable và không giữ request/transaction context không?
GC pause, allocation, live-set và hit ratio có đo cùng thời điểm không?
Có dùng System.gc() làm giả định test tất định không?
Khi L1 miss hàng loạt, Redis L2 có chịu được tải không?
Nếu Redis lỗi, DB có bulkhead/single-flight/timeout không?
L1 copy từ L2 có preserve loadedAt/hardExpiresAt không?
L1 có nhận invalidate từ writer/Redis và resync sau offline không?
Source là primary hay read replica trễ; minVersion được bảo đảm không?
Negative cache có phân biệt confirmed not-found với timeout không?
Key có tenant/locale/visibility/contract version đúng không?
Spring @Cacheable(sync=true) có thật sự qua proxy/provider hỗ trợ không?
Stale value chứa quyền truy cập có bị dùng để allow sai không?
JVM restart/scale-out có kịch bản warm-up và cold misses không?
Metric có tách L1/L2 hit/miss, GC, memory, eviction và source load không?
Đã thử identity keys, GC pressure, stampede, outage và stale fill chưa?
Kết quả tối ưu có cải thiện p95/p99 và giảm nguồn, không chỉ giảm heap?
~~~

**Ghi nhớ:** **Strong reference** giữ cache entry reachable cho tới khi policy loại bỏ hoặc đường giữ mạnh biến mất; **weak reference** cho phép GC thu hồi referent khi không còn strong/soft owner; **soft reference** có thể giữ thêm trong một số điều kiện nhưng không có bảo đảm thời gian sống hay dung lượng. Đối với cache nghiệp vụ trong JVM, hãy bắt đầu từ **strong keys/values với maximumSize/maximumWeight, TTL, invalidation và đo GC**; chỉ dùng weak/soft khi vòng đời object thực sự đòi hỏi. Dù chọn loại tham chiếu nào, cache vẫn phải giữ **key đúng phạm vi, dữ liệu đủ mới, tải nguồn trong ngân sách và hành vi nhất quán khi nhiều instance cùng hoạt động**.
