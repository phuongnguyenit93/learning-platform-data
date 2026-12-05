# Hiện tượng nhiều yêu cầu cùng tải lại một khóa (cache stampede)

> **Học phần:** DATA_CACHING · **Chương:** Chống dồn tải

Khi một khóa cache rất “nóng” bất ngờ trở thành **cache miss**, nhiều request có thể cùng đọc nguồn dữ liệu để dựng lại **đúng một kết quả**. Mỗi request thường chỉ thấy rằng “chưa có entry” và tự bắt đầu load. Thay vì một truy vấn database để nạp cache, hệ thống có thể tạo hàng chục hoặc hàng trăm truy vấn giống nhau trong vài chục mili giây. Hiện tượng này gọi là **cache stampede**, đôi khi được mô tả bằng *thundering herd* hoặc *dogpile effect*.

Trong module **DATA_CACHING**, mục tiêu của cache là giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Một cache hoạt động tốt khi hit cao, nhưng nếu không bảo vệ đường **miss → load → cache put**, chính cache có thể làm tải nguồn tăng vọt đúng lúc traffic cao, khiến database timeout, retry nối tiếp, p99 tăng và sự cố lan rộng. Bài học này giải thích nguồn gốc cache stampede, nhận diện qua số liệu, lựa chọn chống dồn tải tại Caffeine, Redis và Spring Cache, rồi thử nghiệm các tình huống lỗi thường bị bỏ sót.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả timeline nhiều request cùng miss **một key** và phân biệt nó với lưu lượng truy cập cao thông thường.
2. Ước lượng số lượt load trùng và giải thích vì sao nguồn chậm khiến stampede càng nghiêm trọng.
3. Nhận biết các tác nhân: hết TTL, xóa cache sau update, cold start, eviction, lỗi cache và negative cache.
4. Dùng **single-flight/per-key request coalescing** trong một instance; hiểu giới hạn của cache nhiều instance.
5. Thiết kế phối hợp nạp qua Redis bằng lease/lock có timeout, token chủ sở hữu và cơ chế chống ghi đè dữ liệu mới.
6. Phân biệt TTL jitter, refresh-ahead, stale-while-revalidate (SWR), stale-if-error (SIE), prewarm và backpressure.
7. Kiểm thử cache stampede khi có concurrency, crash, invalidation, replica lag và đo hit/miss, load trùng, database QPS, p95/p99.

## 2. Cache stampede diễn ra thế nào?

Giả sử endpoint:

~~~http
GET /api/courses/735
~~~

Đây là khóa học phổ biến, mỗi giây được gọi 1.000 lần. Khi entry còn trong cache, Redis hoặc Caffeine trả kết quả mà không cần đọc lại PostgreSQL. Đúng lúc TTL hết hạn, hàng loạt request tới đồng thời:

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant R2 as Request B
    participant R3 as Request C
    participant Cache
    participant DB as Source DB
    R1->>Cache: GET course:735
    R2->>Cache: GET course:735
    R3->>Cache: GET course:735
    Cache-->>R1: MISS
    Cache-->>R2: MISS
    Cache-->>R3: MISS
    R1->>DB: SELECT course 735
    R2->>DB: SELECT course 735
    R3->>DB: SELECT course 735
    DB-->>R1: Value X
    DB-->>R2: Value X
    DB-->>R3: Value X
    R1->>Cache: SET X + TTL
    R2->>Cache: SET X + TTL
    R3->>Cache: SET X + TTL
~~~

Ba request đang làm **cùng một việc**. Một request nạp dữ liệu đã đủ phục vụ những request còn lại, nhưng chúng không biết có loader khác đang chạy.

### 2.1. Bốn thời điểm quan trọng

1. **t0 — cache hit kết thúc:** entry hết hạn, bị invalidate hoặc bị eviction.
2. **t1 — request đầu tiên miss:** một loader đọc nguồn.
3. **t2 — request khác cũng miss:** trước khi loader đầu tiên ghi entry, các request cùng tạo load trùng.
4. **t3 — một loader ghi cache:** request tới sau có thể hit; những load trùng đã bắt đầu có thể vẫn tiếp tục tới nguồn.

Vì vậy, khoảng thời gian nguy hiểm chủ yếu là từ **lần miss đầu** tới khi có **entry mới có thể đọc được**, cộng với các request đã được phép load trước đó. Nếu database bắt đầu chậm vì quá tải, khoảng này kéo dài và tạo thêm miss: một **vòng phản hồi dương**.

### 2.2. Stampede khác một cache miss bình thường ở đâu?

| Hiện tượng | Đặc điểm | Kết luận |
| --- | --- | --- |
| Cache miss thông thường | Một request không có entry, load một lần rồi put | Hành vi bình thường |
| Key rất nóng | Rất nhiều lượt GET cùng một key, đa số hit | Chưa phải stampede nếu không phát sinh tải nguồn trùng |
| **Cache stampede** | Nhiều request đồng thời miss và cùng tải lại một key | Trùng công việc, có thể đẩy source vào bão hòa |
| Expiry avalanche | Nhiều **key khác nhau** hết hạn gần đồng thời | Có thể chứa stampede trên từng key, nhưng phạm vi rộng hơn |
| Cache penetration | Request liên tục hỏi key không tồn tại | Có thể gây load nguồn lặp; nếu cùng key miss đồng thời cũng có stampede |
| Cache outage/bypass | Cache không dùng được; mọi request chuyển sang nguồn | Có thể gây hiệu ứng tương tự ở diện rộng nhưng cần chính sách lỗi riêng |

**Không phải mỗi đợt traffic tăng là cache stampede.** Cần đo **số source load trùng cho cùng key** trong một cửa sổ đồng thời, không chỉ nhìn QPS cao.

## 3. Ước lượng mức độ dồn tải

Giả sử một key nhận lưu lượng trung bình §λ = 1.000 request/giây§, và một lần load nguồn mất §T = 80 ms = 0,08 giây§. Nếu các request đến tương đối đều và mọi request trong lúc key miss đều bắt đầu đọc nguồn, số request có thể cùng rơi vào cửa sổ miss xấp xỉ:

~~~text
Duplicate-load candidates ≈ λ × T
                          ≈ 1.000 × 0,08
                          ≈ 80 requests
~~~

Đây là phép **ước lượng bậc lớn**, không phải dự báo số query chính xác. Traffic có thể bùng theo burst; một request có thể bị delay trước GET, source có queue, Redis có round trip; và một vài loader hoàn tất sớm hơn loader khác.

Nếu DB chậm từ 80 ms lên 400 ms trong thời gian bị dồn tải:

~~~text
1.000 × 0,4 ≈ 400 request
~~~

Một key có thể khiến số lượt đọc nguồn tăng gấp nhiều lần chính vì **thời gian load bị kéo dài**. Trong thực tế cần đo số lượt load được khởi động, số loader đồng thời, số query DB, connection pool wait và tail latency.

### 3.1. Tại sao p99 có thể xấu dù hit ratio rất cao?

Giả sử một key hit trong 99% thời gian. Nếu 1% request còn lại rơi vào đợt miss đồng thời và đợi DB bị quá tải, p99 của endpoint có thể chịu ảnh hưởng mạnh. Hit ratio trung bình 99% **không** chứng minh p99 an toàn. Cần theo dõi phân bố độ trễ hit, miss, refresh và các đợt expiry theo thời gian.

### 3.2. Phân biệt giảm tải và nén tải

Một cache có thể giảm DB QPS trong đa số thời điểm nhưng tạo **đỉnh cực lớn** ngay lúc key hot bị evict. Thiết kế thành công cần tối ưu đồng thời:

- **Tổng lượt đọc nguồn** giảm nhờ cache hit.
- **Đỉnh lượt đọc nguồn trong cửa sổ ngắn** nằm trong khả năng chịu tải.
- **Độ trễ tail** không tăng mất kiểm soát khi entry hết hạn.
- **Tính đúng đắn** vẫn đảm bảo khi invalidate và khi loader ghi kết quả.

## 4. Tác nhân kích hoạt stampede

### 4.1. TTL hết hạn trên một key nóng

Đây là tình huống điển hình: key hot bị Redis/Caffeine coi là expired, mọi request kế tiếp miss cho tới khi load xong. TTL dài không loại bỏ hiện tượng; nó chỉ làm mỗi đợt expiry xảy ra thưa hơn.

### 4.2. Invalidation sau ghi

Người quản trị sửa khóa học 735, DB commit, ứng dụng xóa §course:735§. Trong thời gian load lại, nhiều request cùng miss. **Invalidation là đúng về tính mới**, nhưng cần bảo vệ nguồn khỏi burst do xóa key nóng. Không nên bỏ invalidation chỉ để tránh stampede.

### 4.3. Cold start và scale-out

Ứng dụng mới triển khai hoặc instance mới được thêm chưa có Caffeine L1. Nếu Redis L2 cũng lạnh, nhiều instance bắt đầu load cùng key. Cache local chỉ gộp request trong JVM, không ngăn loader trùng giữa các instance.

### 4.4. Eviction vì dung lượng

Cache bị giới hạn bộ nhớ và evict key nóng hoặc key vừa có thời gian truy cập bất thường. Entry biến mất **trước TTL**, làm phát sinh miss. Nếu working set lớn hơn ngân sách RAM, stampede có thể xảy ra thường xuyên.

### 4.5. Cache outage và thói quen bypass

Khi Redis timeout, ứng dụng có thể bỏ qua cache và đọc DB cho mọi request để giữ availability. Nếu không giới hạn song song, một outage cache biến thành **DB overload**. Đây là một loại dồn tải liên quan nhưng phạm vi có thể gồm nhiều key, không chỉ một key.

### 4.6. Kết quả không tồn tại

Một ID thiếu được hỏi lặp lại nhưng không negative-cache, mỗi request đều miss rồi đọc DB. Nếu nhiều request cùng hỏi ID đó trước khi lần đầu kết luận NOT_FOUND, có thể xảy ra stampede **ngay cả khi có negative caching** vì sentinel chưa được nạp.

## 5. Xác định một “cùng key” chính xác

Coalescing chỉ an toàn nếu các request thực sự cần **cùng một kết quả**.

Ví dụ key:

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

Mọi yếu tố làm representation khác nhau phải được đưa vào key hoặc được xử lý trong một lớp kiểm tra riêng: tenant, locale, bộ lọc, permission scope, nhóm giá, cache schema version. Nếu dùng §course:735§ cho mọi tenant, hai request có thể được gộp dù phải nhận hai kết quả khác nhau — đây là **lỗi đúng đắn và bảo mật**, không phải tối ưu.

### 5.1. Điểm kiểm tra quyền

Request phải được authenticate/authorize theo vị trí phù hợp. Một loader trả DTO công khai được cache dùng chung không có nghĩa kết quả kiểm tra quyền của user A cũng được dùng cho user B. Không gom những operation có side effect khác nhau chỉ vì URL giống nhau.

### 5.2. Bản thân cache key phải có version contract

Nếu ứng dụng triển khai DTO mới nhưng vẫn đọc chung key bytes cũ, kết quả có thể decode sai. Dùng namespace/contract version ổn định cho representation; điều này độc lập với §sourceVersion§ của một bản ghi và generation của tập hợp cache.

## 6. Single-flight: chỉ một loader cho một key trong một instance

**Single-flight** (hay *per-key request coalescing*) có nghĩa: khi một request đã bắt đầu tải một key, các request khác cùng key **đợi/chia sẻ** kết quả của loader đó, thay vì mỗi request tự gọi nguồn.

~~~mermaid
flowchart TD
    A["Request cùng key K"] --> B{"K còn cache hit?"}
    B -->|"Có"| C["Trả value"]
    B -->|"Không"| D{"Có load K đang chạy?"}
    D -->|"Có"| E["Đợi future/load K có timeout"]
    D -->|"Không"| F["Trở thành leader của K"]
    F --> G["Đọc nguồn"]
    G --> H["Put cache nếu hợp lệ"]
    H --> I["Hoàn tất future chung"]
    E --> I
    I --> J["Trả kết quả cho các request"]
~~~

Hệ thống chỉ gộp request **trong cùng key**; key A và B vẫn có thể nạp song song. Đây là khác biệt quan trọng với dùng **một lock toàn cục** khiến mọi cache miss bị tuần tự hóa.

### 6.1. Pseudocode một bộ điều phối

~~~text
inFlight: ConcurrentMap<Key, Future<Result>>

read(request):
    authorize(request)
    key = canonicalKey(request)

    hit = cache.get(key)
    if hit is valid:
        return hit.value

    (future, isLeader) = inFlight.getOrCreate(key)
    if isLeader:
        try:
            # Recheck cache vì request khác có thể vừa fill.
            secondHit = cache.get(key)
            if secondHit is valid:
                future.complete(secondHit.value)
            else:
                value = source.load(request)
                cache.putIfStillValid(key, value)
                future.complete(value)
        catch error:
            future.completeExceptionally(error)
        finally:
            inFlight.removeIfSame(key, future)

    return future.await(withRequestDeadline)
~~~

Đây là **mã giả kiến trúc**, không phải implementation đầy đủ. §getOrCreate§ phải nguyên tử; §removeIfSame§ tránh xóa một future mới thay vì future cũ. Cần xử lý cancellation, timeout, loader chết và liệu lỗi leader có được mọi waiter nhận cùng cách hay không.

### 6.2. Single-flight không giải quyết mọi vấn đề

- Chỉ giới hạn trong **một process** trừ khi có cơ chế chia sẻ qua các instance.
- Nếu loader mất 5 giây, mọi waiter có thể vẫn chờ 5 giây; độ trễ API và timeout phải có chính sách.
- Nhiều key khác nhau vẫn có thể cùng miss, dẫn tới tải nguồn cao.
- Leader có thể lấy **snapshot cũ**, vì single-flight chỉ giảm số loader chứ không tự xác nhận freshness.
- Nếu method leader gọi nguồn lỗi, trả cùng lỗi cho các waiter thường đúng hơn là biến lỗi thành NOT_FOUND.

## 7. Caffeine: nạp nguyên tử theo key trong JVM

Caffeine cung cấp API để kết hợp lookup và load với cơ chế đồng bộ theo key trong một cache instance. Ví dụ:

~~~java
Cache<String, CoursePublicView> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofMinutes(2))
    .maximumSize(20_000)
    .build();

CoursePublicView readCourse(
        long tenantId, long courseId, String locale) {

    String key = tenantId + ":" + locale + ":" + courseId;
    return cache.get(key,
        k -> repository.loadPublicView(tenantId, courseId, locale));
}
~~~

Giả sử §repository.loadPublicView§ trả một value cho cùng key và lỗi nguồn được ném theo đúng hợp đồng. §Cache.get(key, mappingFunction)§ của Caffeine đảm bảo tính nguyên tử của việc nạp theo key trong phạm vi cache instance theo API provider; những request khác cùng key có thể chia sẻ kết quả nạp thay vì chạy nhiều mapping function đồng thời. Không nên tự viết §getIfPresent§ → §load§ → §put§ rời rạc rồi nghĩ rằng chúng tự gộp tải.

**Lưu ý:**

1. Cơ chế này chỉ có hiệu lực trong **một JVM/cache object**; tám instance vẫn có thể tạo tám loader.
2. Nếu repository có thể trả null, phải xác định hành vi của Caffeine và API: null không tự là một negative entry có TTL riêng.
3. Mapping function nên tránh hiệu ứng phụ và tránh chặn/rẽ nhánh sang cùng key một cách đệ quy gây deadlock/lỗi.
4. §expireAfterWrite§ giới hạn tuổi entry kể từ nạp/ghi; cache có thể evict sớm vì §maximumSize§.
5. Cần đo nguồn load thực tế và lỗi, không chỉ Caffeine hit rate.

### 7.1. LoadingCache

~~~java
LoadingCache<String, CoursePublicView> cache =
    Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(2))
        .maximumSize(20_000)
        .build(key -> repository.loadByCanonicalKey(key));
~~~

§LoadingCache.get(key)§ là một lựa chọn thuận tiện khi biết cách load từ key canonical. Điều kiện quan trọng vẫn là key chính xác theo tenant/quyền/locale và loader chỉ tải một representation phù hợp.

## 8. Spring Cache: @Cacheable(sync = true) có phạm vi nào?

Với Spring Cache, có thể dùng:

~~~java
@Service
public class CourseQueryService {
    private final CourseRepository repository;

    public CourseQueryService(CourseRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "coursePublicV3",
        key = "#tenantId + ':' + #locale + ':' + #courseId",
        sync = true
    )
    public CoursePublicView loadPublic(
            long tenantId, String locale, long courseId) {
        return repository.loadPublicView(tenantId, courseId, locale);
    }
}
~~~

§sync = true§ yêu cầu framework đồng bộ các lần nạp đồng thời cho cùng key **nếu cache provider hỗ trợ**. Trong Spring Cache, đây là gợi ý đồng bộ để provider áp dụng callback-load của cache abstraction; phải kiểm tra provider thực tế, method cache và version framework.

Không được suy ra:

- “§sync=true§ tạo distributed lock cho toàn bộ cluster.” **Không**: cơ chế và phạm vi do provider quyết định; đặc biệt không giả định Redis cache manager tự gộp tải xuyên instance.
- “§sync=true§ chữa lỗi dữ liệu cũ.” **Không**: loader vẫn có thể đọc replica đang lag hoặc một transaction snapshot cũ.
- “§sync=true§ làm mọi phương thức đều hỗ trợ mọi annotation combination.” Spring có các ràng buộc với tính năng sync; kiểm tra cấu hình/annotation provider tương ứng.
- “Lỗi cache tự fallback sang DB an toàn.” Chính sách §CacheErrorHandler§, provider và tải nguồn cần được thiết kế; không tự mặc định mọi lỗi được bỏ qua.

Trong cấu hình proxy thông thường, lời gọi method gắn §@Cacheable§ từ một method khác trong **cùng bean** có thể không đi qua cache interceptor (*self-invocation*). Test concurrency cần gọi qua proxy/đường API thật.

## 9. Nhiều instance: vì sao cần thêm tầng phối hợp?

Ví dụ 8 instance Spring Boot, mỗi instance có Caffeine L1 và dùng chung Redis L2:

~~~text
Request burst -> API 1 Caffeine MISS --+
              -> API 2 Caffeine MISS --+
              -> API 3 Caffeine MISS --+--> Redis MISS --> DB
              -> ...                  |
              -> API 8 Caffeine MISS --+
~~~

Nếu single-flight trong mỗi JVM, có thể giảm từ hàng trăm request đồng thời còn **tối đa khoảng tám loader** cho một key, nhưng chưa giảm về một loader duy nhất toàn hệ thống. Tám load có thể chấp nhận được nếu nguồn đủ khỏe; nếu nguồn rất đắt, hệ thống có thể cần coordination qua Redis hoặc một dịch vụ nạp chung.

### 9.1. Đừng thêm distributed lock ngay lập tức

Distributed lock làm tăng latency, số round trip và độ phức tạp failure mode. Trước khi dùng, cần đo:

- Cùng key có bao nhiêu loader trùng **xuyên instance**?
- DB có thực sự quá tải vì 8–16 load trùng hay vì 10.000 key khác nhau cùng miss?
- Single-flight cục bộ, TTL jitter, refresh có kiểm soát đã đủ chưa?
- Một chút load trùng có rẻ hơn chi phí/độ rủi ro của lock phân tán không?

Chỉ thêm distributed coordination khi có nhu cầu định lượng và cơ chế đúng đắn được kiểm chứng.

## 10. Phối hợp qua Redis: lease/lock cho loader theo key

Một cách phổ biến là dùng lock ngắn có **owner token** và **thời gian sống** để chỉ một instance được phép nạp key tại một thời điểm.

### 10.1. Ý tưởng luồng

~~~mermaid
flowchart TD
    A["Redis cache miss key K"] --> B{"SET lock(K) token NX PX lease thành công?"}
    B -->|"Có: leader"| C["Recheck cache K"]
    C --> D{"Đã có value mới?"}
    D -->|"Có"| E["Release lock nếu đúng owner"]
    D -->|"Không"| F["Load nguồn có deadline"]
    F --> G["Conditional put theo version/generation"]
    G --> E
    B -->|"Không: follower"| H["Đợi có giới hạn, jitter/backoff"]
    H --> I{"Cache đã có value hợp lệ?"}
    I -->|"Có"| J["Trả cache hit"]
    I -->|"Chưa"| K{"Còn deadline?"}
    K -->|"Có"| H
    K -->|"Không"| L["Fallback có kiểm soát hoặc trả lỗi"]
~~~

Trong Redis, một lease cơ bản được yêu cầu bằng:

~~~text
SET load-lock:course:735 <random-unique-owner-token> NX PX 3000
~~~

- §NX§ chỉ ghi nếu key lock chưa tồn tại.
- §PX 3000§ đặt thời gian sống minh họa 3.000 mili giây; giá trị thực phải chọn theo load deadline, timeout và failure model.
- Token ngẫu nhiên/độc nhất dùng để xác minh ai có quyền **giải phóng** lock.

Nếu nhận được lock: **kiểm tra lại value sau khi có lock**, vì một worker khác có thể đã fill cache giữa lúc request miss và lúc giành lock. Nếu vẫn miss, loader đọc nguồn rồi put cache theo điều kiện. Nếu không có lock: waiter đợi/backoff và thử đọc entry; không chạy query nguồn trùng vô hạn.

### 10.2. Giải phóng lock đúng owner

Không dùng §DEL lockKey§ vô điều kiện: nếu lease của A hết hạn, B đã lấy lock mới, A hoàn tất muộn và DEL sẽ **xóa lock của B**.

Một mẫu atomic check-and-delete bằng Lua:

~~~lua
-- KEYS[1]: lock key; ARGV[1]: owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Đây là minh họa để giải phóng lease khi token vẫn thuộc chủ sở hữu. Cần xét phiên bản Redis, topology/cluster và cách gọi script thực tế; code Java/Redis client phải tạo token mới cho **mỗi lần giành lock**, không tái sử dụng một token chung.

### 10.3. Lease hết hạn không ngăn loader cũ ghi

Kịch bản:

~~~text
t0: A lấy lock 3s, bắt đầu đọc DB.
t3: Lock A hết hạn do A đang chậm.
t4: B lấy lock, đọc nguồn mới version 42 và ghi cache.
t5: A hoàn tất với version 41, cố ghi đè version 42.
~~~

**Lock đã hết hạn không thu hồi được code của A đang chạy.** Owner-token chỉ bảo vệ lệnh unlock; không đủ bảo vệ thao tác cache put hoặc hiệu ứng ở DB. Cần **fencing/version check** ở điểm ghi, ví dụ:

- Value gắn §sourceVersion§ tăng đơn điệu; chỉ chấp nhận bản mới hơn ở cùng generation.
- Invalidation đổi §generation/epoch§; loader chỉ được publish khi epoch vẫn hiện hành.
- Conditional put thực hiện nguyên tử; không làm §GET version§ rồi §SET§ rời rạc.
- Với lệnh có side effect nghiệp vụ, phải dùng transaction/idempotency ở nguồn; lock cache không thay thế bảo đảm đó.

Và cần thêm một lưu ý: nếu cache key **đang trống**, việc chỉ so version với value hiện tại không biết rằng primary đã ở version cao hơn. Muốn ngăn stale refill vào key trống, loader phải chứng minh nguồn đọc đủ mới (primary, minVersion/commit watermark) hoặc dùng generation có thẩm quyền.

### 10.4. Follower chờ đến khi nào?

Không đợi lock vô hạn. Ví dụ một request còn 150 ms deadline:

1. Thử cache GET ngay sau miss hoặc sau khoảng backoff ngắn có jitter.
2. Nếu lock holder hoàn thành và entry hợp lệ xuất hiện, trả ngay.
3. Nếu deadline sắp hết, cân nhắc trả stale **chỉ nếu được phép**, hoặc trả lỗi timeout có kiểm soát.
4. Nếu lease holder chết, follower có thể thử giành lock sau expiry, vẫn cần tổng giới hạn load/concurrency.

Không tự cho mỗi follower **bypass lock và đọc DB** khi timeout nếu điều này biến cơ chế chống stampede thành đợt tải mới. Chính sách fallback phải xét SLO và sức chứa của nguồn.

## 11. Nên trả stale hay bắt request đợi?

**Single-flight** và **distributed lock** chủ yếu gộp số lần load. Chúng không đảm bảo tất cả request có latency thấp trong lúc cache miss. Để đáp ứng nhanh hơn, một số dữ liệu cho phép **stale-while-revalidate (SWR)**.

Ví dụ một entry metadata khóa học có ba deadline:

~~~text
loadedAt = 09:00:00
freshUntil = 09:01:00
swrUntil   = 09:01:30
sieUntil   = 09:03:00
~~~

| Khoảng | Chính sách minh họa |
| --- | --- |
| Trước 09:01 | Trả fresh |
| 09:01 → trước 09:01:30 | Có thể trả stale ngay; chỉ một loader refresh |
| 09:01:30 → trước 09:03 | Thử nguồn; nếu lỗi tạm thời hợp lệ, cân nhắc stale-if-error |
| Từ 09:03 | Cấm trả entry cũ; chỉ nguồn mới hoặc lỗi |

Redis/Caffeine phải **còn giữ payload** sau soft TTL nếu muốn serve stale. Nếu Redis xóa key ngay sau 60 giây, ứng dụng không có value để trả trong SWR. Nhưng giữ value 180 giây không có nghĩa được trả stale vô điều kiện 180 giây — phải kiểm tra deadline logic.

### 11.1. Stale-if-error khác SWR

- **SWR:** trả stale trong cửa sổ được định nghĩa khi đang thực hiện/khởi động refresh, không đòi nguồn đã báo lỗi.
- **SIE:** chỉ dùng stale như fallback khi nguồn có **lỗi tạm thời được phép**, và chưa vượt hard cutoff.

Không reset §loadedAt§ hoặc §sieUntil§ mỗi lần refresh lỗi; làm vậy khiến một bản cũ được gia hạn vô hạn. Không tự coi nguồn trả §404 NOT_FOUND§ hoặc từ chối quyền là lỗi hợp lệ để trả stale.

### 11.2. Những loại dữ liệu không nên serve stale

- Quyền truy cập vừa thu hồi hoặc trạng thái tài khoản bị khóa.
- Số dư/hạn mức dùng để quyết định giao dịch.
- Tồn kho ở bước chốt đơn khi có yêu cầu chính xác.
- Giá/điều kiện hợp đồng phải có hiệu lực đúng mốc thời gian.
- Kết quả nhạy cảm mà tenant/user hiện tại không còn quyền nhận.

Với các dữ liệu này, chọn bounded wait, load từ nguồn đủ mới hoặc trả lỗi rõ ràng; không lấy việc giảm p99 làm lý do vượt yêu cầu đúng đắn.

## 12. TTL jitter: giảm hết hạn đồng loạt, không chữa mọi stampede

Giả sử 20.000 key đều được nạp lúc 09:00 với TTL chính xác 60 giây. Đến 09:01, nhiều key khác nhau cùng hết hạn, khiến DB phải load lại nhiều kết quả. Nếu jitter được phép, mỗi key có thể nhận TTL khác nhau trong khoảng giới hạn.

~~~text
TTL cơ sở = 60s
TTL thực = 50s + random(0..20s)  # ví dụ 50–70s
~~~

Jitter giúp **phân tán thời điểm hết hạn giữa các key**, giảm *expiration avalanche*. Nếu **chỉ một key** nhận 1.000 request/giây và nó vừa hết TTL, mọi request tới key đó vẫn có thể miss đồng thời; jitter **không tự ngăn stampede trong một key**.

### 12.1. Không kéo dài quá freshness budget

Nếu nghiệp vụ giới hạn tuổi tối đa 60 giây, đặt TTL 50–70 giây sẽ vi phạm ở nhánh 70 giây. Trong tình huống đó phải chọn jitter **không vượt 60 giây**, ví dụ §45–60 giây§, hoặc dùng hard deadline logic riêng. Khi dữ liệu đổi và cần invalidation, jitter không được phép thay thế event/phiên bản.

### 12.2. TTL với cache nhiều tầng

Nếu Caffeine L1 có TTL 30 giây và Redis L2 có TTL 120 giây, các instance có thể miss L1 cùng thời điểm nhưng hit Redis; DB không bị dồn tải. Ngược lại, khi cả L1/L2 cold hoặc Redis key cũng hết hạn, single-flight local chỉ giảm số loader mỗi instance; cần xem Redis có value và cách refill từ nguồn.

## 13. Refresh-ahead và chủ động làm ấm key nóng

**Refresh-ahead** nạp lại trước khi entry hết fresh theo một chính sách thay vì đợi cache miss. Có thể dùng:

- Lịch refresh có giới hạn cho một tập key thực sự nóng.
- §refreshAfterWrite§ hoặc API refresh của provider phù hợp.
- Prewarm sau deployment/scale-out hoặc sau invalidation của những key rất nóng.
- Chọn key bằng tần suất truy cập thực, tránh làm nóng toàn bộ dữ liệu chưa chắc dùng.

### 13.1. Ví dụ Caffeine refreshAfterWrite

~~~java
LoadingCache<String, CoursePublicView> cache =
    Caffeine.newBuilder()
        .refreshAfterWrite(Duration.ofSeconds(45))
        .expireAfterWrite(Duration.ofMinutes(2))
        .maximumSize(20_000)
        .build(key -> repository.loadByCanonicalKey(key));
~~~

§refreshAfterWrite§ làm entry **đủ điều kiện** refresh khi được truy cập sau khoảng này theo cơ chế Caffeine, không mặc định có scheduler chạy đúng giây thứ 45 cho mọi key. Trong lúc refresh, Caffeine có hành vi tiếp tục trả value hiện hữu theo API LoadingCache; kiểm tra phiên bản/provider và chính sách lỗi thực tế. §expireAfterWrite§ và §maximumSize§ vẫn có thể khiến entry không còn, nên không coi cấu hình này là SWR/SIE có hard cutoff hoàn chỉnh.

### 13.2. Chống refresh stampede

Một job làm nóng có thể tự tạo tải nguồn lớn nếu tất cả key cùng refresh đúng phút. Phải giới hạn tốc độ và số concurrent loaders, thêm jitter cho lịch khi phù hợp, và không chạy nhiều job refresh độc lập cho cùng key trên các instance mà không có coordination khi nguồn không chịu được.

## 14. Negative caching và stampede trên key không tồn tại

Nếu 500 request cùng hỏi §course:9999§ chưa tồn tại, mọi request có thể miss rồi đọc DB. Khi nguồn đã **xác nhận** ID không tồn tại, có thể lưu sentinel với TTL ngắn:

~~~text
Key: course-public:v3:t17:id9999
Value: NOT_FOUND
TTL negative: 10 giây (ví dụ)
~~~

Những request **đến sau khi sentinel xuất hiện** có thể hit NOT_FOUND; nhưng những request cùng miss trước đó vẫn có thể tạo hàng trăm lượt đọc nguồn. Do vậy single-flight vẫn cần áp dụng cho **kết quả âm tính được xác nhận**, không chỉ kết quả dương.

### 14.1. Không được cache lỗi nguồn như 404

~~~text
Source SELECT -> 0 dòng, query đã thành công  => có thể NOT_FOUND
Source SELECT -> timeout/503/mất kết nối      => UNKNOWN/ERROR, không NOT_FOUND
Read replica chưa bắt kịp create              => 0 dòng có thể chưa đủ tin cậy
~~~

Nếu timeout bị chuyển thành null rồi negative-cache, API có thể trả 404 giả **sau khi DB phục hồi**. Nếu sản phẩm được tạo ngay sau khi sentinel ghi, cần invalidation sentinel hoặc chấp nhận TTL theo hợp đồng; nếu yêu cầu read-your-writes thì phải dùng nguồn đủ mới hoặc không negative-cache đường đọc đó.

### 14.2. Cẩn trọng với quyền

Một API có thể cố tình trả 404 thay vì 403 để không tiết lộ đối tượng. Không được chia sẻ 404 do **thiếu quyền** như sentinel “không tồn tại” dưới key chỉ có ID, vì user có quyền có thể bị trả sai. Key và negative-cache policy phải giữ đúng ranh giới tenant/quyền.

## 15. Bảo đảm tính mới khi dồn tải và invalidation xảy ra cùng lúc

Các cơ chế chống stampede giảm trùng load, nhưng **không sửa một loader đã đọc dữ liệu cũ**. Một race thường gặp:

~~~text
t0: Loader A cache miss, đọc snapshot version 41.
t1: Writer W commit version 42, evict Redis key.
t2: Loader B đọc version 42 và cache version 42.
t3: Loader A ghi version 41 vào key chung, đè version 42.
~~~

Nếu loader A giữ lock lâu rồi bị hết lease, nó vẫn có thể ghi sau B. Nếu Caffeine/Redis dùng §put§/§SET§ vô điều kiện, cache có thể **ghi lùi**.

### 15.1. Tách ba yêu cầu

| Yêu cầu | Cơ chế thường dùng | Không được nhầm với |
| --- | --- | --- |
| Giảm số loader cho cùng key | Single-flight, lease per-key | Kiểm tra dữ liệu đã mới hay chưa |
| Ngăn ghi đè từ loader cũ | Source version/epoch + conditional put nguyên tử | Chỉ kiểm tra token owner của lock |
| Không nạp snapshot cũ vào key trống | MinVersion/commit watermark/nguồn đủ mới hoặc generation đúng | Chỉ CAS so với value đang tồn tại |

Đặc biệt với đọc từ **replica bị lag**: primary đã commit v42, cache vừa evict, replica vẫn trả v41. Một loader duy nhất có thể nạp v41 với TTL mới. Không có stampede nữa nhưng **tính đúng đắn vẫn sai**. Giải pháp phải tôn trọng yêu cầu nhất quán của endpoint.

### 15.2. Group generation cho query/page

Ví dụ cache danh mục:

~~~text
category-generation:t17:c42 -> 19
category-page:v3:t17:c42:g19:p0
~~~

Khi membership đổi, writer tăng generation lên 20 sau commit. Loader bắt đầu với g19 chỉ ghi vào key g19; reader mới phải lấy g20 và không đọc g19. Tuy nhiên cần xử lý độ trễ từ commit tới bump, replica chưa catch up, và các instance giữ generation local cũ. Generation không thay thế việc lấy **kết quả đủ mới** từ nguồn.

## 16. Load shedding, circuit breaker và giới hạn tải nguồn

Ngay cả khi đã có single-flight, hàng nghìn **key khác nhau** có thể miss cùng lúc, hoặc Redis có thể hoàn toàn không dùng được. Cần bảo vệ DB bằng ngân sách tải:

| Biện pháp | Mục tiêu | Giới hạn |
| --- | --- | --- |
| **Per-key single-flight** | Giảm cùng-key load trùng | Không chặn nhiều key khác nhau |
| **Global loader semaphore/bulkhead** | Giới hạn số source reads đang chạy | Có thể làm request chờ hoặc bị từ chối |
| **Bounded queue/waiters** | Tránh giữ vô hạn request trong bộ nhớ | Cần lỗi overload phù hợp và deadline |
| **Circuit breaker** | Giảm gọi nguồn đang lỗi | Không biến nguồn lỗi thành NOT_FOUND |
| **Backoff + jitter** | Tránh retry đồng bộ | Retry vẫn phải nằm trong tổng deadline |
| **Rate limiting** | Giảm lưu lượng bị lỗi/bot gây lặp | Không nhầm người dùng hợp lệ với abuse |
| **Stale-if-error có giới hạn** | Giữ availability cho dữ liệu được phép cũ | Cấm với dữ liệu nhạy cảm, có hard cutoff |
| **Prewarm có kiểm soát** | Giảm cold miss của key nóng | Có chi phí và có thể nạp phiên bản cũ |

### 16.1. Chọn trả lỗi cũng là một chiến lược bảo vệ

Khi DB đã quá tải, nếu mọi follower không có cache đều được “thử đọc DB lần cuối”, hệ thống có thể sụp hoàn toàn. Một số request nên nhận lỗi có thể retry hoặc phản hồi quá tải theo hợp đồng thay vì tiếp tục tiêu tốn connection. Đối với API HTTP, có thể dùng §503 Service Unavailable§ và hướng dẫn retry khi phù hợp; nhưng không thể tự hứa retry sẽ thành công.

### 16.2. Đừng giữ các lock tới hết request vô điều kiện

Tài nguyên có giới hạn: thread, connection pool, Redis connections, lock keys, waiters và memory. Lease phải có TTL; waiter phải có deadline; leader phải có timeout khi đọc nguồn. Nếu source timeout và không ai xóa §inFlight§, mọi request sau có thể bị kẹt dù nguồn đã phục hồi.

## 17. Mô hình nhiều tầng: L1 Caffeine, L2 Redis, database

~~~mermaid
flowchart TD
    R["Nhiều API requests"] --> L1["Caffeine L1 từng JVM"]
    L1 -->|"Local miss"| L2["Redis L2 shared"]
    L2 -->|"Shared hit"| L1
    L2 -->|"Shared miss"| CO["Per-key coordination"]
    CO -->|"Leader load"| DB["Database/source"]
    DB --> CO
    CO -->|"Publish versioned value"| L2
~~~

**Mục tiêu:** local request được đáp ứng nhanh khi L1 hit; nếu L1 miss nhưng Redis hit, không cần DB; khi cả hai miss, phối hợp tải theo key và bảo vệ DB.

### 17.1. Những lỗi riêng của nhiều tầng

1. L1 single-flight tại mỗi instance không tự thành single-flight toàn cluster.
2. Redis L2 hết TTL cùng lúc ở nhiều instance gây shared miss.
3. Redis đã evict nhưng L1 khác vẫn giữ value cũ, cần TTL/invalidaton propagation hoặc generation.
4. Redis hit value được nạp từ replica chậm không có nghĩa value đủ mới cho request read-your-writes.
5. Copy value từ L2 sang L1 không nên **reset tuổi nguồn** một cách tùy tiện; giữ metadata §loadedAt§, §sourceVersion§ và freshness deadline khi cần.
6. Nếu Redis outage, fallback L1 stale chỉ được phép theo chính sách; nếu không có L1, phải chọn bounded source load hoặc trả lỗi.

### 17.2. Có cần lock cho cache L1 miss?

Không nhất thiết. Nếu Redis L2 vẫn có value, đơn giản đọc L2 thường rẻ hơn tạo distributed lock. **Chỉ phối hợp expensive loader khi shared cache miss** hoặc khi một phần computation/load thực sự đắt. Đặt lock vào mọi GET có thể xóa sạch lợi ích giảm latency.

## 18. Đo đúng cache stampede

Hit ratio là chưa đủ. Một dashboard tối thiểu cần phân biệt:

| Metric logic | Phân loại/đơn vị | Câu hỏi cần trả lời |
| --- | --- | --- |
| §cache_lookup_total§ | hit, miss, error theo cache name/L1/L2 | Miss xảy ra ở tầng nào? |
| §source_load_started_total§ | Count theo loại cache/loader | Có bao nhiêu lần load nguồn bắt đầu? |
| §load_coalesced_total§ | Số follower dùng kết quả leader | Single-flight có hiệu quả không? |
| §inflight_loads§ | Số loader đang chạy, theo thời gian | Có bùng số source loads? |
| §load_waiters§ | Số request đang chờ cùng key, tổng/histogram | Có bị giữ quá nhiều request? |
| §source_load_duration_seconds§ | p50/p95/p99 | Từ miss tới source result nhanh/chậm thế nào? |
| §distributed_lock_total§ | acquired, contended, expired, error | Có tranh chấp lock/lease không? |
| §stale_fill_rejected_total§ | Count | Có loader cũ cố publish sau invalidation? |
| §stale_served_total§, age histogram | fresh, SWR, SIE | Có trả cũ ngoài freshness SLO? |
| §source_error_total§ | timeout, connection, overload | Source có đang sụp vì burst? |
| DB QPS, CPU, connection wait | Lượt truy vấn/s, tài nguyên | Load trùng có được giảm thật không? |
| API p95/p99 và lỗi §5xx§ | Theo endpoint, hit/miss path | Stampede có làm trải nghiệm xấu? |
| Redis/Caffeine memory, eviction | Bytes/entry/evictions | Cache nóng có bị loại vì áp lực RAM? |

Đây là **tên metric minh họa**, áp dụng qua Micrometer, OpenTelemetry, Prometheus hoặc hệ thống hiện có. Không đưa full cache key, product ID, user ID hoặc token vào metric label có cardinality cao; thay bằng cache name, loại operation, tầng, outcome. Với hot-key debugging có thể dùng trace/log lấy mẫu và xử lý thông tin nhạy cảm theo quyền.

### 18.1. Hai chỉ số quan trọng bổ sung

**Độ khuếch đại tải nguồn trên cùng key** trong cửa sổ miss:

~~~text
load_amplification(K, window) =
    số source loads cho K / số lần refill hợp lệ kỳ vọng cho K
~~~

Nếu một key hết hạn một lần và có 80 source loads trùng, độ khuếch đại có thể xấp xỉ **80x** theo cách định nghĩa đó. Khi có nhiều thay đổi nguồn/refresh chính đáng trong cùng cửa sổ, phải điều chỉnh mẫu số, không lấy một công thức đơn giản áp cho mọi workload.

**Miss burst size**: số request cùng miss một key từ lúc entry mất đến khi refill hoàn tất. Đây là số liệu hữu ích để phân biệt stampede của một key với cache miss phân tán trên hàng nghìn key.

### 18.2. So sánh trước và sau bảo vệ

Ví dụ các mục tiêu **minh họa** khi thử endpoint 1.000 req/s với 1 key rất nóng:

| Chỉ tiêu | Không bảo vệ | Mục tiêu sau bảo vệ |
| --- | --- | --- |
| Source loads khi key hết hạn | Có thể hàng chục–hàng trăm | Gần 1 trong JVM; giới hạn rõ xuyên instance |
| Peak DB read concurrency | Tăng mạnh | Dưới ngân sách tải được cấu hình |
| p99 của endpoint | Spike theo source timeout | Không vượt SLO đã thống nhất |
| Request timeout/5xx | Có thể tăng theo load | Không tăng do đợt miss; có fallback kiểm soát |
| Dữ liệu trả về | Có nguy cơ race ghi lùi | Không vi phạm version/freshness SLO |
| Cache memory | Theo cache size/TTL | Không tăng vô hạn do in-flight waiters |

Một hệ thống giảm số source loads nhưng làm mọi request đợi 5 giây vẫn chưa đạt mục tiêu latency. Cần cân bằng **load, p95/p99, correctness và availability**.

## 19. Kịch bản kiểm thử cache stampede

Một bài test đúng cần tái tạo **request đồng thời trên cùng key**, thay vì gửi tuần tự rồi quan sát lần thứ hai là hit.

### 19.1. Test bằng barrier

~~~text
SETUP:
  cache key K = MISS
  nguồn được cấu hình delay ~200 ms
  bắt đầu 100 request đồng thời cho đúng K

ASSERT:
  - Không có 100 source loads độc lập nếu single-flight được bật.
  - Mọi request nhận value đúng phạm vi và version.
  - Nếu loader timeout, waiter không bị treo mãi.
  - Lượt gọi nguồn có giới hạn được kỳ vọng cho phạm vi triển khai.
  - Cache sau refill là value đã được xác minh hợp lệ.
~~~

Với Caffeine local trong **một instance**, có thể kỳ vọng một loader cho cùng key theo API nạp nguyên tử. Với **8 instance**, không được đặt kỳ vọng một loader toàn cluster nếu không có phối hợp phân tán và điều kiện test bảo đảm mọi request thực sự rơi vào cửa sổ miss.

### 19.2. Ma trận ca thử

| Ca | Dàn dựng | Kỳ vọng |
| --- | --- | --- |
| Hot key hết TTL | 100 request cùng miss một key | Loader trùng được gộp theo phạm vi cơ chế |
| Hai key độc lập | 50 request K1, 50 K2 | K1/K2 không bị khóa toàn cục gây chặn lẫn nhau |
| Cold start L1/L2 | Scale nhiều instance khi cache trống | Source concurrency vẫn trong ngân sách |
| Evict ngay sau commit | Writer cập nhật rồi xóa key nóng | Refill có phối hợp, không đọc sai version |
| Loader timeout | Leader nguồn timeout | Waiters nhận lỗi/đợi theo deadline, in-flight state được dọn |
| Owner lease hết hạn | A chậm hơn lease, B giành lock | A không xóa lock của B; không ghi lùi dữ liệu |
| Redis GET/SET lỗi | Cache outage | Không tạo miss storm vô hạn vào DB |
| DB bị overload | Nguồn trả 503/timeout | Circuit breaker/bulkhead hoạt động; không negative-cache lỗi |
| Negative hot key | 100 request cùng hỏi ID thiếu | Gộp source load; chỉ ghi sentinel khi nguồn xác nhận |
| Create sau NOT_FOUND | Ghi sentinel rồi tạo ID | Invalidate sentinel; request mới đạt SLO đọc sau ghi |
| Replica lag | Primary v42, replica v41 sau evict | Không publish v41 cho yêu cầu cần v42 |
| Race stale fill | R đọc v41, W commit v42/evict, R put trễ | Fencing/generation ngăn ghi lùi |
| Caffeine L1 chưa nhận event | Redis đã evict | Không phục vụ stale trái freshness SLO |
| TTL đồng loạt nhiều key | 10.000 key hết hạn cùng lúc | Jitter/refresh/throttle giảm burst toàn hệ |
| Refresh storm | Nhiều instance cùng refresh K | Số loader được giới hạn, có deadline |
| Permission khác nhau | Cùng ID, tenant hoặc quyền khác | Không gộp/cached chéo scope |
| Schema đổi | Reader mới, cache bytes cũ | Không deserialize sai contract |
| Memory pressure | Caffeine/Redis eviction sớm | Nguồn không sụp do các miss bất ngờ |

### 19.3. Thử nghiệm failure injection có kiểm soát

Trong môi trường test:

~~~text
T0: Redis MISS, DB=sourceVersion 41.
T1: Leader A bắt đầu source.load(K), dừng trước put.
T2: Writer W COMMIT sourceVersion 42, evict và bump generation.
T3: Follower/loader B có thể lấy dữ liệu v42.
T4: Thả A, để A cố publish v41.
T5: Đọc lại API với minVersion=42.
ASSERT: Không trả v41; không kẹt lock/future; load nguồn có giới hạn.
~~~

Nếu chỉ mock §cache.get§/§cache.put§, có thể không tái hiện được tính nguyên tử của Redis script/transaction, Caffeine mapping, network latency và race lease. Khi cần xác nhận bảo đảm, hãy dùng provider và database thật trong môi trường tích hợp; không cố ý làm hỏng production để kiểm thử.

## 20. Bài tập tình huống

Một nền tảng học trực tuyến có endpoint §GET /courses/735§ đang nhận 1.200 req/s trong giờ học cao điểm. Dịch vụ có 8 instance Spring Boot, Caffeine L1 trên mỗi instance, Redis L2 dùng chung và PostgreSQL read replica cho lần cache miss. Mỗi §CoursePublicView§ có TTL Redis 5 phút; thời gian đọc nguồn khoảng 120 ms khi bình thường.

Khi quản trị viên cập nhật tên khóa học, primary commit version 42 và service evict Redis. Replica có thể còn version 41 trong 2 giây. Lúc đó mọi L1 gần hết TTL, hàng trăm request cùng miss L1 và L2. Một số worker đọc v41, worker khác đọc v42. Hệ thống dự tính bật §@Cacheable(sync = true)§ và đặt Redis lock 3 giây cho key.

**Câu hỏi:**

1. Nêu chuỗi nguyên nhân khiến cùng một key gây nhiều query DB. Với §1.200 req/s§ và §120 ms§, ước lượng số request có thể rơi vào cửa sổ miss nếu không có coordination.
2. §@Cacheable(sync = true)§ có đảm bảo chỉ một loader trên cả 8 instance không? Vì sao?
3. Redis lock giúp giảm tải thế nào, và nếu owner chết hoặc lease hết hạn thì có rủi ro nào?
4. Vì sao lock và single-flight **không** tự bảo đảm cache lưu v42?
5. Đề xuất luồng đọc đủ mới sau update khi replica còn v41; nếu không muốn chuyển toàn bộ traffic sang primary, làm thế nào giới hạn fallback?
6. TTL jitter có ích cho trường hợp này hay chủ yếu cho tình huống nào khác?
7. Có nên serve stale metadata công khai? Nếu có, phải định nghĩa những deadline và chính sách invalidation nào?
8. Đề xuất ít nhất sáu metrics và năm ca kiểm thử để đo lợi ích/tính đúng đắn.

### 20.1. Gợi ý lời giải

**1.** Cache miss sau evict khiến mọi request tự truy vấn replica trước khi có value mới được SET. Ước lượng ban đầu: §1.200 × 0,12 ≈ 144 request§ cùng vào cửa sổ miss, chưa tính source slowdown, queue và burst.

**2.** Không mặc định. §sync = true§ phụ thuộc cache provider và phạm vi; single-flight qua Caffeine L1 chỉ trong từng JVM. Cần đo và thiết kế riêng nếu muốn phối hợp load xuyên cả 8 instance.

**3.** Redis lock giúp một loader giành quyền nạp shared key; follower đợi có deadline. Lease có thể hết, leader cũ vẫn chạy; dùng owner token để unlock đúng và sourceVersion/generation để chống stale put.

**4.** Vì một loader duy nhất vẫn có thể đọc replica v41 và ghi v41 với TTL mới. Để đáp ứng yêu cầu mới, cần đọc primary, chờ replica đạt minVersion/commit watermark hoặc xác minh tiến độ đáng tin cậy trước khi publish.

**5.** Sau update, với request cần v42, bỏ qua cache value v41 và chọn primary hoặc verified replica; bounded wait + giới hạn primary fallback, single-flight, source concurrency limit và error policy khi hết deadline. Với dữ liệu công khai chỉ yêu cầu eventual consistency, có thể dùng TTL/refresh theo freshness budget.

**6.** Jitter giúp nhiều key khác nhau không hết hạn đồng loạt; nó không tự gộp request của **một hot key** sau evict. Sử dụng trong giới hạn tuổi dữ liệu được phép.

**7.** Có thể cho metadata công khai nếu nghiệp vụ chấp nhận: §freshUntil§, §swrUntil§, §sieUntil§ và hard cutoff. Evict/generation khi nguồn đổi phải có ưu tiên; không dùng stale đối với quyền hoặc giá buộc cập nhật tức thời.

**8.** Đo source loads/peak concurrency, coalesced waiters, Redis lock acquisition/contention/expired, cache hit/miss L1/L2, DB QPS, p95/p99 API, sourceVersion lag, stale fill rejected, timeouts/5xx, memory. Thử hot-key burst, Redis outage, owner lease expire, replica lag, stale fill, negative key và permission isolation.

## 21. Checklist trước khi triển khai chống dồn tải

~~~text
Đơn vị cache: object, query, page, collection hay negative entry?
Hot key nào có lặp truy cập lớn và tốn source load?
Key có đủ tenant, locale, quyền, filter và schema version?
Khi miss, có bao nhiêu request đồng thời cùng load đúng key?
Nguyên nhân miss: TTL, eviction, invalidation, cold start, outage?
Single-flight cục bộ có đảm bảo atomic mapping và cleanup?
Số instance có thể cùng load key nếu chỉ dùng cơ chế local?
Có cần distributed coordination theo số liệu tải nguồn thực không?
Redis lease có TTL, owner token, unlock an toàn và deadline?
Nếu lock owner chết/hết lease, worker cũ có thể put stale không?
Có sourceVersion/generation/fencing tại điểm ghi cache không?
Nếu cache key trống, loader có xác minh nguồn đủ mới không?
Follower đợi tối đa bao lâu? Khi timeout trả lỗi/fallback thế nào?
Có giới hạn tổng concurrent source reads và backpressure?
Negative cache phân biệt confirmed not-found và source error chưa?
SWR/SIE có thực sự được nghiệp vụ cho phép và có hard cutoff?
TTL jitter có nằm trong freshness budget không?
Refresh/prewarm có bị chạy đồng loạt ở nhiều instance không?
Redis L2 và Caffeine L1 có TTL/invalidation/loadedAt thống nhất?
Source là primary hay replica có độ trễ? Read-your-writes bảo vệ ra sao?
Metrics đo in-flight loads, coalesced requests, lock, DB QPS, p95/p99?
Đã test burst cùng key, lock timeout, cache outage, retry, stale fill?
~~~

**Ghi nhớ:** **Cache stampede là nhiều request cùng cache miss và cùng tải lại một khóa trước khi entry mới có thể tái sử dụng.** Chống dồn tải cần gộp loader theo key, giới hạn concurrency và lựa chọn phối hợp xuyên instance theo đúng mức cần thiết. TTL jitter giúp dàn trải nhiều khóa, SWR có thể giảm thời gian chờ với dữ liệu được phép cũ, còn lock Redis phải có timeout và fencing. Quan trọng nhất: **giảm lượt load trùng không được đánh đổi tính mới, quyền truy cập hoặc tính đúng đắn của dữ liệu được lưu**.
