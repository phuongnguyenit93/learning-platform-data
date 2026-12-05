# Kiểm thử gộp tải và giới hạn đồng thời cho cùng khóa

> **Học phần:** DATA_CACHING · **Chương:** Kiểm thử

Giả sử trang chi tiết khóa học có một khóa cache rất nóng: `course-detail:v4:tenant=17:id=735`. Trong lúc bình thường, Caffeine L1 hoặc Redis L2 trả kết quả trong vài mili giây. Nhưng sau khi khóa hết TTL, 500 request đến gần như cùng lúc. Nếu cả 500 đều gọi PostgreSQL để dựng cùng một DTO, chỉ một lần cache miss có thể biến thành **cache stampede**, làm connection pool cạn và tăng p99 của cả ứng dụng. Ta thêm cơ chế **gộp tải trên cùng khóa (single-flight/request coalescing)** và một **giới hạn số loader đồng thời (concurrency limit/bulkhead)**. Nhưng làm sao chứng minh hai cơ chế hoạt động khi các request thực sự chạy song song?

Một unit test gọi `getCourse(735)` hai lần liên tiếp rồi assert repository chỉ được gọi một lần **không chứng minh** single-flight. Đến lần thứ hai, cache đã có value và không có cạnh tranh nào xảy ra. Ngược lại, test chạy 100 luồng cùng lúc mà không kiểm soát điểm dừng/start có thể tình cờ vượt qua hoặc thất bại tùy tốc độ máy CI.

Trong module **DATA_CACHING**, ta thiết kế cache để giảm độ trễ và tải nguồn dữ liệu, đồng thời bảo đảm tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với Caffeine, Redis và Spring Cache, rồi đo hiệu quả vận hành. Bài này tập trung vào **kiểm thử có thể tái lập của gộp tải và giới hạn đồng thời cho cùng khóa**, từ JVM local đến Redis Cluster, từ happy path đến timeout, exception, cancellation, stale fill và production-like load testing.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **cache stampede**, **single-flight**, **per-key concurrency limit**, **global bulkhead** và **distributed coordination**, không nhầm các mục tiêu đó.
2. Định nghĩa **key equivalence**: request nào được phép dùng chung một loader/result, request nào phải tách theo tenant, locale, permission, projection và version.
3. Thiết kế test **đồng thời thật sự** với `CountDownLatch`, `CyclicBarrier`, `Phaser`, `CompletableFuture` và có timeout để không treo CI.
4. Kiểm tra định lượng số lần source load, max in-flight theo key, max in-flight toàn JVM, số waiter, rejection rate và p95/p99.
5. Phân biệt kiểm thử **100 callers cùng khóa** với **100 callers nhiều khóa**, kể cả tính công bằng và head-of-line blocking.
6. Hiểu giới hạn bảo đảm của `Caffeine Cache.get(key, mappingFunction)`, async cache loader và Spring `@Cacheable(sync=true)`.
7. Kiểm tra **exception propagation, retry, cancellation, timeout, null/negative result** mà không tạo stuck in-flight entry hoặc thác retry.
8. Dàn dựng race giữa source load, invalidation, đổi generation và stale fill, kiểm tra sourceVersion/fencing.
9. Kiểm thử coordination xuyên nhiều JVM/Redis mà không suy từ local test rằng toàn cluster chỉ có một source load.
10. Xây ma trận chaos/load tests, metrics, runbook và điều kiện chấp nhận production rõ ràng.

## 2. Khái niệm và phạm vi bảo đảm

| Cơ chế | Mục tiêu | Phạm vi thông thường | **Không tự bảo đảm** |
| --- | --- | --- | --- |
| **Cache hit** | Tránh source load vì value còn hợp lệ | Cache tier | Đã từng có concurrent miss hay chưa |
| **Single-flight** | N callers cùng key chia sẻ **một phép tính đang chạy** | Một JVM / một coordinator | Chỉ một source load trên mọi JVM |
| **Per-key permit** | Mỗi key tối đa K loaders đồng thời | Theo key và coordinator | Tổng số loaders trên mọi keys |
| **Global bulkhead** | Tối đa G loaders đồng thời | Một JVM / một dependency pool | Fairness giữa các keys |
| **Rate limit** | Tối đa R starts trong cửa sổ thời gian | Theo caller/key/service | Đang có bao nhiêu tasks in-flight |
| **Distributed lease/lock** | Hạn chế nhiều JVM đồng thời tái nạp | Nhiều JVM cùng Redis/coordination | Correctness khi lease hết hạn hoặc nguồn cũ ghi muộn |
| **Version/fencing** | Không cho stale loader ghi đè bản mới | Giao thức DB/cache | Tự giảm load/stampede |
| **TTL jitter** | Trải đều thời điểm expiry | Tập keys | Coalesce 1 hot key duy nhất |

**Single-flight không phải cache.** Nó là một registry các load **đang chạy**. Sau khi load kết thúc, cơ chế phải xóa in-flight state đúng lúc; những request sau có thể cache hit hoặc phải load lại nếu không cache value.

**Single-flight không đồng nghĩa giới hạn đồng thời toàn cục.** Nếu 10.000 keys khác nhau cùng miss, một implementation bảo đảm một loader/key vẫn có thể mở **10.000 source loads**. Cần thêm global bulkhead, bounded queue hoặc load shedding để bảo vệ database.

### 2.1. Cần ghi rõ “cùng khóa”

~~~text
course-detail:v4:tenant=17:id=735:locale=vi:rev=42
course-detail:v4:tenant=18:id=735:locale=vi:rev=42
course-detail:v4:tenant=17:id=735:locale=en:rev=42
course-detail:v4:tenant=17:id=735:locale=vi:rev=43
~~~

Đây là **bốn key khác nhau** nếu tenant, locale hoặc source revision ảnh hưởng representation. Gộp chúng chỉ vì cùng `courseId=735` có thể trả nhầm dữ liệu hoặc phá consistency. Key factory của single-flight phải tương đương với key cache/source theo đúng các dimension **ảnh hưởng kết quả**.

### 2.2. Loader leader và waiters

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant SF as Single-flight(K)
    participant DB as PostgreSQL
    A->>SF: load K
    SF->>DB: 1 source load (leader)
    B->>SF: load K (join)
    C->>SF: load K (join)
    DB-->>SF: value v42
    SF-->>A: value v42
    SF-->>B: same logical value v42
    SF-->>C: same logical value v42
~~~

“Same logical value” không nhất thiết là cùng object reference: API có thể copy DTO khi trả để bảo đảm bất biến. Test nên assert **giá trị và revision**, không dựa vào `assertSame` trừ khi implementation contract bắt buộc.

### 2.3. Thuật ngữ dùng trong test

~~~text
N = số callers cùng lúc
K = cùng cache key
D = số keys khác nhau
L(K,t) = số source loader executions đang chạy cho K tại t
G(t) = tổng source loads đang chạy tại t
W(K,t) = số waiter đang đợi loader K tại t
C(K) = tổng số source loads đã bắt đầu cho K trong test window
R(K) = số callers bị từ chối/hết deadline khi chờ K
~~~

Nếu contract là local single-flight, bất biến mong muốn:

\[
\forall t,\quad L(K,t)\le 1
\]

trong **một coordinator/JVM**; và nếu N callers thực sự overlap trên một cold K, điều kiện chấp nhận thường là \(C(K)=1\). Nếu test chỉ thấy \(C(K)=1\) khi requests không overlap, đó chưa phải bằng chứng về coalescing.

Nếu contract là per-key limit P=3:

\[
\forall K,t,\quad L(K,t)\le 3.
\]

Với global bulkhead G=24:

\[
\forall t,\quad \sum_K L(K,t)\le 24.
\]

Hai giới hạn là **khác nhau** và cần test riêng.

## 3. Ba lỗi phổ biến khi kiểm thử gộp tải

### 3.1. Test tuần tự rồi tưởng có concurrency

~~~java
service.getCourse(735);
service.getCourse(735);
verify(repository, times(1)).loadCourse(735);
~~~

Nếu call thứ nhất đi DB rồi điền cache, call thứ hai hit cache. Test này kiểm tra **cache-aside hit**, không kiểm tra việc 100 callers cùng miss có dùng chung loader không.

### 3.2. Bắt đầu nhiều luồng nhưng không chắc cùng chạm loader

~~~java
for (int i = 0; i < 100; i++) {
    executor.submit(() -> service.getCourse(735));
}
~~~

Không có start barrier, loader đầu có thể hoàn thành trước khi task tiếp theo chạy; test có thể qua vì value được cache, không phải vì gộp các phép tính đang chạy. Hãy **giữ loader đầu tiên đứng lại**, cho các callers khác đến đúng cửa sổ cold miss, rồi mở khóa.

### 3.3. Dùng Thread.sleep để “đợi race”

~~~java
Thread.sleep(100);
assertEquals(1, repository.calls());
~~~

Sleep không chứng minh 100 tasks đã tới cùng một điểm. Máy CI chậm, GC pause hoặc thread pool khác cấu hình có thể khiến test nondeterministic. Cần **latch/barrier/explicit signals** để kiểm soát diễn tiến.

### 3.4. Nguyên tắc kiểm thử đồng thời

- Định nghĩa rõ **điểm đồng thời** (cùng đi qua start gate, cùng chờ source loader).
- Gắn **giới hạn thời gian** cho mỗi `await`/`get` và cleanup.
- Đo **source calls thực sự** chứ không chỉ số requests.
- Assert **maxInFlight** bằng counters thread-safe hoặc nguồn test double có chặn.
- Kiểm tra **result, version, error** của từng caller.
- Chạy test nhiều lần ở CI và có integration/load suite cho multi-instance.
- Không kết luận phân tán từ kết quả của một JVM.

## 4. Thiết kế một nguồn thử nghiệm có điểm dừng

Một fake source có latch giúp test cố tình giữ một loader ở trạng thái in-flight:

~~~java
public final class BlockingCourseSource {
    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);
    private final AtomicInteger starts = new AtomicInteger();

    public CourseView load(long courseId) {
        starts.incrementAndGet();
        entered.countDown();
        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("source gate timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("source interrupted", ex);
        }
        return new CourseView(courseId, 42L, "Redis cơ bản");
    }

    public boolean awaitEntered() throws InterruptedException {
        return entered.await(5, TimeUnit.SECONDS);
    }

    public void release() {
        release.countDown();
    }

    public int starts() {
        return starts.get();
    }
}

public record CourseView(long id, long revision, String title) {}
~~~

Imports cần có `CountDownLatch`, `TimeUnit`, `AtomicInteger`. Fake này cố tình block source; nó **không tự chứng minh mọi waiters đã đến single-flight registry**. Test chuẩn nên có thêm signal instrumentation “joined in-flight”, hoặc test leader giữ lâu cùng start barrier và kiểm tra kết quả để giảm race.

### 4.1. Vì sao dùng timeout ngay trong fake?

Nếu test assertion thất bại trước khi gọi `release()`, loader có thể chờ mãi và treo CI. Timeout 5 giây là **safety guard cho test**, không phải ngưỡng production Redis/DB. Test vẫn cần `finally` giải phóng latch và tắt executor.

### 4.2. Đếm source starts, không đếm cache misses

`starts.incrementAndGet()` đặt ở **bên trong source loader thật**. Nếu đặt tại điểm trước khi registry check key, 100 callers sẽ increment 100 lần dù chỉ một source execution. Có thể đo cả hai:

~~~text
cacheMissRequests = 100
coalescedWaiters  = 99 (nếu thực sự join)
sourceLoads       = 1
~~~

Phân biệt các counters giúp giải thích hiệu quả và phát hiện leak/cold-start bất thường.

### 4.3. Đặt test hooks ở adapter, không đặt sleep trong code production

Một interface `SourcePort` injected vào service cho phép fake có latch, còn production dùng repository. Có thể thêm listener/metrics hook cho `onLeaderStarted` và `onWaiterJoined` trong test, nhưng tránh đưa “sleep 1s” vào business code chỉ để test dễ chạy.

## 5. Caffeine Cache.get: phép thử single-flight trong một JVM

Với Caffeine synchronous `Cache.get(K, mappingFunction)`, phép tính cho cùng key được thực hiện atomically theo contract của cache; nhiều callers có thể dùng chung kết quả của computation đang diễn ra. Tuy nhiên cần xác minh **hành vi provider/version thực tế** cùng key equality và loader exceptions.

~~~java
Cache<Long, CourseView> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .recordStats()
    .build();

BlockingCourseSource source = new BlockingCourseSource();

CourseView getCourse(long courseId) {
    return cache.get(courseId, source::load);
}
~~~

Đoạn `getCourse` là pseudocode đặt trong một service/method có `cache` và `source` là fields. Nếu source trả null hoặc throw, hãy xem cache loader contract và kết quả có được lưu hay không; không mặc định null là “khóa không tồn tại”.

### 5.1. Điều cần chứng minh

1. Ban đầu key **chưa có** trong cache.
2. N callers đã bắt đầu đồng thời và loader bị giữ in-flight.
3. Số source starts trong khi leader block là **1**.
4. Sau release, tất cả callers nhận result đúng (hoặc cùng outcome lỗi theo contract).
5. Sau khi completed, request mới hit cache, source starts không tăng.
6. Một **key khác** có thể xử lý độc lập (kiểm tra head-of-line blocking).

### 5.2. Kết quả đúng không chỉ là verify(1)

Nếu các callers khác bị block mãi, test `verify(source, times(1))` vẫn qua nhưng hệ không hoạt động. Vì vậy phải **await tất cả futures**, xác minh value/revision và không có deadlock/timeout. Nếu có reject policy, kiểm tra số accepted/rejected đúng contract.

### 5.3. Một hot key không phải license để giữ cache mãi

Sau khi value xuất hiện, cần test TTL/invalidations. Single-flight không thay sourceVersion/freshness policy; nếu một loader v42 hoàn tất sau khi DB đã commit v43, nó có thể đưa kết quả cũ vào cache nếu không có generation/fencing.

## 6. Kiểm thử “cùng key” và “khác key” tách biệt

Để biết single-flight có quá thô không, test hai nhóm:

~~~text
Scenario A:
  100 callers -> K1
  expected active loaders for K1 <= 1

Scenario B:
  50 callers -> K1
  50 callers -> K2
  expected:
    K1 loader <= 1
    K2 loader <= 1
    K1/K2 có thể chạy đồng thời (nếu global budget cho phép)

Scenario C:
  100 callers -> 100 distinct keys
  single-flight per-key không đủ chống 100 source loads
  global bulkhead phải giới hạn tổng
~~~

Nếu toàn bộ `get` bị khóa bởi `synchronized` trên một service instance, Scenario A có thể qua nhưng Scenario B bị serialize không cần thiết. Một hệ vừa đúng correctness vừa cần tối ưu latency phải bảo đảm **độc lập giữa các keys** trong giới hạn nguồn.

### 6.1. Tránh test khác-key bằng các key có kết quả trùng nhau

Nếu cache key factory bỏ tenantId, hai request tenant 17 và 18 có thể coalesce, nhưng đó là **lỗi isolation**, không phải thành công. Test cần assert mọi kết quả có đúng tenant/locale/schema và representation, không chỉ “repository được gọi ít”.

### 6.2. Case equality / hashCode

Với Java key là record:

~~~java
public record CourseCacheKey(
    long tenantId,
    long courseId,
    String locale,
    long sourceRevision
) {}
~~~

Java record cung cấp `equals/hashCode` theo components. Nếu dùng object mutable làm key, thay đổi một field sau khi put có thể làm registry/map không tìm lại được entry; test phải kiểm tra key immutability và normalizing locale/identifier. Hai key “cùng nghĩa” nhưng khác representation có thể không coalesce và tạo duplicate loads.

## 7. JUnit 5: test Caffeine local cold-miss storm

Đây là ví dụ chạy **N callers qua cùng Caffeine instance**, source được giữ bằng latch. Nó kiểm tra kết quả và số source starts, không làm giả rằng đây là test phân tán.

~~~java
@Test
void manyCallersOfColdKeyCauseOneSourceLoad() throws Exception {
    int n = 16;
    ExecutorService pool = Executors.newFixedThreadPool(n);
    CountDownLatch ready = new CountDownLatch(n);
    CountDownLatch start = new CountDownLatch(1);
    BlockingCourseSource source = new BlockingCourseSource();

    Cache<Long, CourseView> cache = Caffeine.newBuilder()
        .maximumSize(100)
        .build();

    List<Future<CourseView>> results = new ArrayList<>();
    try {
        for (int i = 0; i < n; i++) {
            results.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start gate timeout");
                }
                return cache.get(735L, source::load);
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(source.awaitEntered());
        assertEquals(1, source.starts());

        source.release();

        for (Future<CourseView> result : results) {
            CourseView value = result.get(5, TimeUnit.SECONDS);
            assertEquals(735L, value.id());
            assertEquals(42L, value.revision());
        }
        assertEquals(1, source.starts());
        assertEquals(42L, cache.getIfPresent(735L).revision());
    } finally {
        source.release();
        start.countDown();
        for (Future<?> f : results) {
            f.cancel(true);
        }
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

Giả định JUnit Jupiter imports, Caffeine, Java 17+ và `BlockingCourseSource` ở phần 4. Đây là test cho **một cold key và một JVM**. Vì executor lập lịch bất đồng bộ, việc `ready.countDown()` diễn ra **trước** khi gọi `cache.get` nên một số callers có thể tới cache sau khi source đã được release. Test vẫn đo correctness/one loader theo cache semantics, nhưng để **chứng minh tất cả followers thật sự join in-flight** thì cần instrumentation tại registry hoặc test coordinator ở phần 9.

### 7.1. Các yếu tố khiến test có tính tái lập

- Pool có ít nhất N threads để `ready` không deadlock.
- Start latch khiến callers không tiến vào lookup trước khi cả N tasks đã sẵn sàng.
- Source có `entered` để biết leader **đã thực sự bắt đầu load**.
- `release` giữ loader chưa hoàn tất trong cửa sổ kiểm tra.
- `Future.get(timeout)` buộc mọi caller có outcome, không chỉ đếm source.
- `finally` giải phóng latch và dừng executor khi assertion fail.

### 7.2. Không chia sẻ static cache giữa các tests

Test có thể qua “nhờ” value từ test trước hoặc fail do trạng thái eviction còn sót. Tạo một cache instance mới cho mỗi test hoặc cô lập namespace key, kiểm tra ban đầu `getIfPresent(K)==null`. Nếu integration test dùng Redis, tạo prefix/test DB phù hợp và cleanup có scope, **không FLUSHALL** Redis dùng chung.

### 7.3. Assert before release không đồng nghĩa mọi caller đang chờ

Một `assertEquals(1, source.starts())` khi loader còn block xác nhận **chưa thấy leader thứ hai**, nhưng không xác nhận cả 15 followers đã đi tới `get`. Muốn test “N joined same flight”, instrument `onFollowerJoined` ngay sau `putIfAbsent`/registry lookup như phần tiếp theo.

## 8. Thiết kế single-flight registry tường minh

Để hiểu và kiểm thử sâu hơn, ta có thể viết một coordinator local nhỏ. Đây **không phải gợi ý viết lại Caffeine**, mà là một ví dụ về trạng thái in-flight cần được quan sát trong các hệ có loader tùy biến.

~~~java
public final class LocalSingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> flights =
        new ConcurrentHashMap<>();
    private final Consumer<K> onFollowerJoined;

    public LocalSingleFlight(Consumer<K> onFollowerJoined) {
        this.onFollowerJoined = onFollowerJoined;
    }

    public V run(K key, Callable<V> loader) throws Exception {
        CompletableFuture<V> mine = new CompletableFuture<>();
        CompletableFuture<V> existing = flights.putIfAbsent(key, mine);
        if (existing != null) {
            onFollowerJoined.accept(key);
            try {
                return existing.get();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw ex;
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause();
                if (cause instanceof Exception problem) throw problem;
                if (cause instanceof Error fatal) throw fatal;
                throw new IllegalStateException(cause);
            }
        }

        try {
            V value = loader.call();
            mine.complete(value);
            return value;
        } catch (Throwable error) {
            mine.completeExceptionally(error);
            if (error instanceof Exception problem) throw problem;
            if (error instanceof Error fatal) throw fatal;
            throw new IllegalStateException(error);
        } finally {
            flights.remove(key, mine);
        }
    }

    public int inFlightKeys() {
        return flights.size();
    }
}
~~~

Code Java 17+ giả định imports `ConcurrentHashMap`, `CompletableFuture`, `Consumer`, `Callable`, `ExecutionException`. **Đây là skeleton cho mục đích học tập**, chưa có timeout chờ followers, cancellation semantics, source bulkhead, TTL, version fencing hay self-deadlock detection. Callback `onFollowerJoined` là **test/metrics hook** và không nên chặn hoặc ném exception trong production; nếu nó throw, follower có thể thất bại ngoài ý muốn.

### 8.1. Tại sao dùng putIfAbsent thay computeIfAbsent với loader dài?

`putIfAbsent` tạo placeholder future nhanh, còn loader chạy bên ngoài map operation. Nếu thực thi một source query dài trong `ConcurrentHashMap.computeIfAbsent`, các thao tác khác có thể bị ảnh hưởng do lock trên bin/hash collisions hoặc recursive update restrictions. Single-flight registry chỉ nên điều phối ngắn, không giữ lock map trong toàn bộ DB query.

### 8.2. Vì sao remove(key, mine)?

~~~java
flights.remove(key, mine);
~~~

Xóa có điều kiện giúp không xóa một flight mới nếu state cho key đã được thay bởi owner khác. `remove(key)` vô điều kiện có thể làm mất flight của thế hệ tiếp theo trong một implementation có timeout/replacement.

### 8.3. Completed future và cache storage là hai chuyện

Skeleton trên xóa in-flight future sau khi load xong. Nếu không có **cache put** ở trước thời điểm followers/new callers cần value, một request mới đến ngay sau cleanup có thể khởi động loader thứ hai. Một service thực cần:

~~~text
Step 1: cache GET
Step 2: MISS -> enter single-flight
Step 3: leader recheck cache (optional, depending contract)
Step 4: source load + validate version
Step 5: publish/put cache đúng generation
Step 6: complete shared future
Step 7: cleanup in-flight state
~~~

Nếu hoàn tất future trước khi cache put, một “gap” tồn tại khi flight đã được dọn nhưng cache chưa có value. Cần test late-arrival boundary. Điều này cũng cho thấy **single-flight registry tự thân không bảo đảm đúng value cache**.

### 8.4. Không chia sẻ mutable result tùy tiện

N followers có thể nhận **cùng Java object reference**. Nếu DTO mutable và follower A sửa list bên trong, follower B thấy dữ liệu bị thay đổi không qua cache policy. Dùng immutable snapshot/defensive copying; test concurrency cả **result isolation** khi output có collections.

## 9. Test chính xác số followers đã join

Với `LocalSingleFlight`, dùng callback để phát signal **sau khi** follower đã tìm thấy flight tồn tại. Leader cố tình block ở fake source.

~~~java
@Test
void allFollowersJoinTheSameInFlightValue() throws Exception {
    int followers = 15;
    int callers = followers + 1;
    CountDownLatch joined = new CountDownLatch(followers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    BlockingCourseSource source = new BlockingCourseSource();
    LocalSingleFlight<Long, CourseView> sf =
        new LocalSingleFlight<>(key -> joined.countDown());

    ExecutorService pool = Executors.newFixedThreadPool(callers);
    List<Future<CourseView>> futures = new ArrayList<>();
    try {
        for (int i = 0; i < callers; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start gate timeout");
                }
                return sf.run(735L, source::load);
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(source.awaitEntered());
        assertTrue(joined.await(5, TimeUnit.SECONDS));
        assertEquals(1, source.starts());
        assertEquals(1, sf.inFlightKeys());

        source.release();
        for (Future<CourseView> f : futures) {
            assertEquals(42L, f.get(5, TimeUnit.SECONDS).revision());
        }
        assertEquals(1, source.starts());
        assertEquals(0, sf.inFlightKeys());
    } finally {
        source.release();
        start.countDown();
        for (Future<?> f : futures) f.cancel(true);
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

Ở đây **15 join events** chứng minh followers đã nhìn thấy placeholder future **trước khi leader được release**, khác với unit test gọi cache tuần tự. `inFlightKeys()==0` sau tất cả futures hoàn tất là kiểm tra cleanup. Nếu test fail ở CI do máy quá tải, không nên bỏ assertion để test “xanh”; đánh giá timeouts, thread scheduling và tài nguyên runner.

### 9.1. Đừng để callback test tạo hiệu ứng quan sát

Callback nên chỉ `countDown` hoặc tăng counter thread-safe. Nếu callback khóa chờ hoặc ghi log nặng, nó có thể thay timing và che race. Trên production, metrics hook cần nhẹ, bounded labels và không throw.

### 9.2. Không ép số followers trong mọi môi trường bằng sleep

Với Caffeine built-in, không có callback cùng semantics `onFollowerJoined` được chuẩn hóa cho mọi provider; đừng suy rằng một test hook của custom registry là native Caffeine API. Có thể test Caffeine qua source-start count và result correctness/stress, còn test “mọi follower join” ở adapter custom có instrument.

## 10. Khi nhiều khóa cùng miss: kiểm thử giới hạn tổng

Per-key single-flight đảm bảo tốt khi 100 callers **cùng K**, nhưng nếu 100 keys khác nhau đều cold, sẽ có tới 100 leaders. Cần global bulkhead có permit count:

~~~java
public final class LoaderBulkhead {
    private final Semaphore slots;

    public LoaderBulkhead(int maxInFlight) {
        this.slots = new Semaphore(maxInFlight);
    }

    public <T> T execute(Callable<T> task) throws Exception {
        if (!slots.tryAcquire()) {
            throw new LoadRejectedException("source capacity reached");
        }
        try {
            return task.call();
        } finally {
            slots.release();
        }
    }
}
~~~

`LoadRejectedException` là loại exception do ứng dụng định nghĩa. Bulkhead này **từ chối ngay** khi hết permit, không chờ queue; đó là một policy phù hợp nếu API có fallback/retry contract, nhưng không phải policy bắt buộc. Nếu muốn bounded wait, dùng `tryAcquire(timeout, unit)` theo **request remaining deadline**. Không dùng `acquire()` chờ vô hạn trong web thread pool.

### 10.1. Đặt thứ tự single-flight và bulkhead đúng

Khuyến nghị phổ biến:

~~~text
REQUESTS with same key
    -> single-flight registry
    -> leader only acquires source permit
    -> source
    -> shared result to waiters
~~~

Nếu **mỗi follower** lấy global permit trước khi join flight, 99 waiters có thể giữ hết permits dù thực tế chỉ cần 1 loader, gây self-inflicted overload. Test nên kiểm tra số permits được sử dụng bằng **số leaders**, không phải tổng số callers.

### 10.2. Fairness và starvation

Một hot K có hàng nghìn waiters không nên khiến key J hoàn toàn không có cơ hội được load nếu nguồn còn permit và không có source admission theo tenant. Với semaphore non-fair, workload cạnh tranh có thể có starvation trong một số pattern; fair semaphore/queue có tradeoff throughput. Kiểm tra **p99 theo key class** và tỷ lệ rejected giữa hot/cold groups thay vì chỉ tổng RPS.

### 10.3. Bounded queue và deadline

Nếu có queue:

~~~text
active leaders <= 24
queued leaders <= 100
wait time <= remaining request budget
on overflow: reject / eligible stale / degrade
~~~

Thêm `queue_depth`, `wait_duration`, `rejected_total` và `deadline_exceeded_total`. Không cố xếp 10.000 unique-key misses vào queue vô hạn rồi chạy những query mà client đã timeout.

## 11. Test max source concurrency theo một khóa

Đếm **in-flight** và **max observed in-flight** tại source test double:

~~~java
public final class CountingSource {
    private final AtomicInteger active = new AtomicInteger();
    private final AtomicInteger peak = new AtomicInteger();

    public CourseView load(long id, CountDownLatch release) {
        int now = active.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
        try {
            if (!release.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("source wait timed out");
            }
            return new CourseView(id, 42L, "Redis cơ bản");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("interrupted", ex);
        } finally {
            active.decrementAndGet();
        }
    }

    public int maxActive() {
        return peak.get();
    }
}
~~~

Nếu nhiều keys chạy song song, một `CountingSource` chung đo **global peak**, không đo peak riêng K. Muốn test per-key limit, dùng `ConcurrentHashMap<K, AtomicInteger>` hoặc recorder với method `onStart(K)`/`onFinish(K)`. Test phải đảm bảo decrement trong `finally` để exception không tạo gauge stuck.

### 11.1. Bất biến cần kiểm tra

~~~text
single-flight P=1:
    maxActivePerKey[K] <= 1

per-key limiter P=2:
    maxActivePerKey[K] <= 2

global bulkhead G=16:
    maxGlobalActive <= 16

independence:
    khi K1 loader blocked, K2 có thể start nếu còn permit

completion:
    mọi accepted caller hoàn thành/timeout theo contract,
    không treo vô hạn.
~~~

### 11.2. Test giới hạn không đồng nghĩa test mức sử dụng

Assert `peak <= 16` có thể qua vì executor chỉ tạo 2 threads — test không tạo áp lực đủ. Để test có ý nghĩa, dùng **nhiều unique keys**, barrier và source gate, rồi xác minh đã có **ít nhất một lần chạm giới hạn** hoặc có `rejection/queue`. Ví dụ:

~~~text
100 distinct cold keys
source permit cap = 8
executor workers = 100
start simultaneously
hold accepted source calls until 8 active
observe:
  peak == 8
  other leaders rejected/queued according to policy
release all gates
  no permit leakage
~~~

Nếu source fake không giữ calls, peak có thể chỉ là 1 dù cap=8. Do vậy **điểm dừng trong source** là yếu tố then chốt.

## 12. JUnit 5: bulkhead không vượt quá tám loaders

Ví dụ này dùng 64 keys khác nhau, một `Semaphore(8)` và source block cho tới khi test release. Nó đo cả **acceptance/rejection**, không chỉ thời gian hoàn tất:

~~~java
@Test
void globalBulkheadNeverExceedsEightSourceLoads() throws Exception {
    int callers = 64;
    int limit = 8;
    ExecutorService pool = Executors.newFixedThreadPool(callers);
    CountDownLatch ready = new CountDownLatch(callers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch entered = new CountDownLatch(limit);
    CountDownLatch release = new CountDownLatch(1);
    AtomicInteger active = new AtomicInteger();
    AtomicInteger peak = new AtomicInteger();
    Semaphore permits = new Semaphore(limit);

    List<Future<String>> futures = new ArrayList<>();
    try {
        for (int i = 0; i < callers; i++) {
            final int key = i; // 64 unique cold keys
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start timeout");
                }
                if (!permits.tryAcquire()) return "REJECTED";
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                try {
                    entered.countDown();
                    if (!release.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("source timeout");
                    }
                    return "OK-" + key;
                } finally {
                    active.decrementAndGet();
                    permits.release();
                }
            }));
        }

        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();
        assertTrue(entered.await(5, TimeUnit.SECONDS));
        assertEquals(limit, peak.get());

        release.countDown();
        long successes = 0;
        for (Future<String> f : futures) {
            if (f.get(5, TimeUnit.SECONDS).startsWith("OK-")) successes++;
        }
        assertTrue(successes >= limit);
        assertTrue(peak.get() <= limit);
        assertEquals(0, active.get());
    } finally {
        release.countDown();
        start.countDown();
        for (Future<?> f : futures) f.cancel(true);
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(5, TimeUnit.SECONDS));
    }
}
~~~

Đây là test của **non-blocking admission theo giới hạn 8**, không phải test single-flight; các keys đều khác nhau. Nếu muốn assert số rejected chính xác, cần một signal đảm bảo tất cả callers đã **thử lấy permit trước khi release**. Nếu release quá sớm, một số callers đến sau có thể lấy permit và thành công; test ở trên chỉ assert **không vượt 8 active** và ít nhất 8 đã chạy.

### 12.1. Test pressure đủ lớn

Nếu chỉ tạo 8 callers với cap=8, không kiểm thử saturation/rejection. Tạo callers lớn hơn cap nhiều lần, cho accepted loaders giữ permits, quan sát rejection theo chính sách. Nếu test dùng 64 OS threads làm CI quá nặng, chạy tải lớn trong một integration/stress suite riêng, còn unit test dùng 12–20 callers nhưng vẫn bảo đảm số lượng lớn hơn cap.

### 12.2. Test không leak permit sau exception

~~~text
Arrange: 8 permitted source loads đang in-flight.
Inject: một loader throw RuntimeException.
Assert:
  active giảm trong finally
  permit được trả lại
  request khác được nhận sau đó
  metric source_load_error tăng
~~~

Nếu quên `finally`, lỗi hiếm ban đầu có thể làm bulkhead “kẹt” vĩnh viễn sau vài ngày production.

## 13. Per-key concurrency limit lớn hơn một

Không phải hệ nào cũng cần đúng **một** leader/key. Có workload cho phép **tối đa P=2** source executions mỗi key để tránh tail latency của một loader làm tất cả waiters bị kẹt (*hedged loads*, parallel source route, adaptive concurrency). Khi đó:

~~~text
P = 1  -> single-flight nghiêm ngặt theo key
P = 2  -> cho phép tối đa hai loaders cùng key
G = 16 -> tổng số loaders mọi keys trong JVM <=16
~~~

Nếu P=2 chỉ có ý nghĩa khi có **lý do cụ thể**, vì hai loaders có thể chạy trên source snapshots khác nhau. Cần version arbitration: không cho result v42 từ loader chậm ghi đè v43 của loader nhanh.

### 13.1. Test per-key limiter

~~~text
K1: 50 callers
K2: 50 callers
per-key max loaders P=2
global max loaders G=3
source gates giữ accepted loaders

Assert xuyên suốt:
  L(K1,t) <= 2
  L(K2,t) <= 2
  L(K1,t)+L(K2,t) <= 3
  không key nào bị starve nếu policy hứa fairness
~~~

**Không** chỉ assert `L(K1)<=2` mà bỏ tổng; nếu có 100 keys, tổng loads vẫn có thể quá lớn. Trong test fairness, còn phải kiểm tra **progress**: K2 có ít nhất một load hoàn thành trong thời hạn khi K1 liên tục đến.

### 13.2. Hedge không có nghĩa trả first response bất kể version

Nếu hai loaders cùng K, một query primary v43 và một query replica v42, “first response wins” có thể trả v42 trái `requiredMinVersion=43`. Test phải kiểm tra:

~~~text
Request requires minRevision=43.
Loader A returns v42 in 10 ms.
Loader B returns v43 in 100 ms.

Expected:
  v42 must be rejected for this request;
  no cache put of v42 under revision43 namespace.
~~~

### 13.3. Per-key semaphore lifecycle

Một thiết kế `Map<K, Semaphore>` có thể rò rỉ memory khi hàng triệu unique keys xuất hiện. Nếu dùng local per-key permit map, cần cleanup sau số users/waiters về 0, tránh xóa semaphore còn có waiter rồi tạo semaphore thứ hai cho cùng K (mất giới hạn). Test churn với nhiều keys và assert registry trở về budget sau khi tất cả operations completed.

## 14. Exception propagation: một loader fail, nhiều waiters

Khi leader source ném exception, single-flight phải quyết định:

- Tất cả waiters cùng nhận **failure outcome** của flight hiện tại.
- Future được complete exceptionally để không ai chờ vô hạn.
- In-flight entry được dọn đúng cách.
- Request sau có thể **retry/load mới** theo policy (không cache exception dài tùy tiện).
- Retry phải có budget để không biến một failure thành thác 100 source loads.

### 14.1. Test leader error

~~~text
1. Cold key K.
2. Start 16 callers; leader source đứng tại latch.
3. Verify 15 joined (nếu coordinator có onFollowerJoined).
4. Release source theo đường throw SourceUnavailableException.
5. Assert mọi caller nhận exception/outcome theo contract.
6. Assert source starts = 1 cho flight đầu.
7. Assert inFlightKeys = 0 sau completion.
8. Cho request mới gọi lại K sau khi source khỏe.
9. Assert request mới có thể thực hiện một load mới, không kẹt lỗi cũ.
~~~

### 14.2. Điều gì không nên làm?

~~~java
// Anti-pattern: future lỗi nhưng không bao giờ được complete.
try {
    return loader.call();
} catch (Exception ex) {
    log.error("failed", ex);
    return fallback; // nhưng quên complete shared future
}
~~~

Leader có thể kết thúc còn followers chờ mãi. Một test `Future.get(timeout)` sẽ phát hiện kẹt. Một anti-pattern khác là **cache null như NOT_FOUND** khi thực tế source timeout; cần phân biệt confirmed absence và transient error.

### 14.3. Thất bại của một source không phải luôn cache negative

| Source outcome | Cache thế nào? | Test phải chứng minh |
| --- | --- | --- |
| FOUND(v43) | Có thể cache theo TTL/freshness | Value đúng version/scope |
| CONFIRMED_NOT_FOUND | Negative cache ngắn nếu policy cho phép | Không đồng nhất với timeout |
| TIMEOUT | Không cache “missing” | Retry có giới hạn |
| PERMISSION_DENIED | Không gộp sang user khác | Key/authorization đúng |
| SCHEMA_INVALID | Không cache payload chưa validate | Fail an toàn, báo metric |
| SOURCE_UNAVAILABLE | Có thể dùng stale LKG được phép | Hard deadline và exception propagation |

### 14.4. Khi một caller xử lý exception khác caller khác

Trong một flight chung, leader và waiters có thể có **deadline, auth context, requiredMinVersion khác nhau**; không bắt mọi caller dùng cùng fallback policy. Shared load có thể là một **source snapshot thô có thể tái sử dụng**, nhưng mỗi caller phải kiểm tra scope/version/authorization của chính mình trước khi trả kết quả. Nếu các yêu cầu không cùng semantics, chúng **không được coalesce dưới cùng key**.

## 15. Timeout: chờ flight khác với timeout của nguồn

Có ít nhất ba deadline:

~~~text
HTTP caller deadline          : request kết thúc khi nào?
waiter wait deadline          : follower chờ shared future được bao lâu?
leader source timeout         : DB/Redis upstream call được chạy bao lâu?
~~~

Một waiter đến sau có thể chỉ còn 30 ms dù leader được cho phép 200 ms. Nếu chờ quá 30 ms, API đã vi phạm SLA; nếu waiter hủy chờ, **không nhất thiết phải hủy leader** vì 99 callers khác vẫn cần kết quả.

### 15.1. Test waiter timeout mà leader vẫn chạy

~~~text
Arrange:
  leader begins K, source blocked by gate.
  follower joins K with a 30ms request deadline.
Act:
  follower stops waiting by deadline.
Assert:
  follower receives TIMEOUT/DEGRADED outcome.
  leader remains running and may finish for remaining callers.
  no second source load was started solely by follower timeout.
  when source gate releases, result can be published if still fresh.
~~~

Một custom single-flight dùng `existing.get()` không có timeout là **chưa đáp ứng** contract này; production phải dùng `get(remaining, unit)` hoặc non-blocking stage với timeout wrapper. Test **không dùng 30ms exact wall-clock scheduling** làm điều kiện duy nhất: có thể dùng fake deadline clock hoặc async test scheduler để tránh CI flaky; integration test đo giới hạn thực với tolerance.

### 15.2. Leader deadline và source cancellation

Nếu leader HTTP caller hết deadline nhưng flight còn nhiều waiters, source load có thể tiếp tục trong dedicated executor với budget; nếu source là task gắn trực tiếp vào request thread và bị cancel, mọi waiters có thể nhận lỗi. Không có đáp án chung: định nghĩa **ownership của source task**, max lifetime, cancellation/reference counting và test.

### 15.3. Không dùng timeout rồi xóa flight vô điều kiện

~~~text
T0: Leader A starts load K (slow)
T1: coordinator local timeout -> remove flight K
T2: Leader B starts load K
T3: A completes late and writes old result
T4: B completes and writes new result
~~~

Timeout có thể làm **hai loaders overlap**, bất biến “max 1 loader/key” bị phá nếu không có fencing hoặc policy cho overlap. Nếu contract cho phép replacement, test phải **xác định rõ lúc nào leader cũ bị vô hiệu quyền publish**; một timeout ở follower không được tự xem là release source permit.

### 15.4. Deadline propagation

Một request có 300ms deadline, mất 20ms auth và 10ms cache lookup thì source không nên được cấp một timeout 500ms mới. Dùng remaining deadline khi enqueue, chờ flight và gọi source. Với test, mô phỏng một deadline đã gần hết rồi assert không khởi động một query vô ích.

## 16. Cancellation: người chờ rời đi không đồng nghĩa flight kết thúc

Với `CompletableFuture`, nếu service trả **cùng future object** cho nhiều callers, một caller gọi `cancel(true)` trên shared future có thể làm **tất cả callers** thấy cancellation. Production thường cần **wrapper per-subscriber** hoặc cơ chế bảo vệ shared future:

~~~text
Leader/source task -> shared internal future
Follower A        -> derived response stage A
Follower B        -> derived response stage B
Follower C        -> derived response stage C

Cancel B -> only B's response stage should stop waiting
           shared source can continue for A/C.
~~~

### 16.1. Test cancellation isolation

~~~text
1. Launch leader and 3 followers for key K.
2. Confirm followers join.
3. Cancel follower B / trigger HTTP client disconnect.
4. Assert B is cancelled/terminated as designed.
5. Assert A/C remain waiting without exception.
6. Release source, verify A/C get correct value.
7. Source starts == 1; in-flight registry cleaned.
~~~

### 16.2. Khi không còn waiter nào

Nếu leader/callers đều hủy, ứng dụng có thể cancel source để tiết kiệm tài nguyên, **nếu nguồn hỗ trợ cancellation** và không cần cache warm. Nhưng cancel request không tự hủy query DB đã gửi; cần driver timeout, cancellation protocol và source permit release. Test phải phân biệt **cancellation requested** với **source execution actually stopped**.

### 16.3. Hủy giữa lúc publish

Nếu last waiter rời đúng lúc leader vừa nhận v43, việc cache put có tiếp tục không? Quyết định theo policy; một cache fill đúng version có thể có ích cho request sau, nhưng không nên bypass version validation. Test race để tránh completed future bị remove sai hoặc cache chứa value cũ.

## 17. AsyncCache và AsyncLoadingCache: không block event-loop

Với Caffeine async API, cache giữ `CompletableFuture<V>` hoặc async loading semantics. Điều quan trọng là cùng key cần **chia sẻ computation tương ứng**, không launch N HTTP/DB requests rồi chỉ cache một kết quả.

~~~java
AsyncLoadingCache<CourseCacheKey, CourseView> asyncCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> source.load(key), executor));

CompletableFuture<CourseView> future =
    asyncCache.get(new CourseCacheKey(17, 735, "vi", 42));
~~~

`source.load(key)` là method của source adapter cần khai báo, có timeout và typed outcome; executor nên được cấu hình/pool budget, không dùng common pool không kiểm soát cho DB blocking calls trong production. Async cache semantics và failure/cancellation handling phải được kiểm thử với đúng Caffeine version.

### 17.1. Hai loại count khác nhau

~~~text
asyncCache.get(K) calls                  = 100
shared future / in-flight computation   = 1 (mong muốn)
source.load(K) starts                   = 1
completed cache entries after load     = 1 (nếu success và valid)
~~~

Test source starts bằng `AtomicInteger` trong async loader, có gate giữ future pending. Assert futures hoàn tất đúng value và không có duplicate loads. **Không** mặc định mọi request có đúng cùng future instance nếu abstraction/provider có thể wrap stage.

### 17.2. CompletableFuture cancellation

Không khẳng định `CompletableFuture.cancel(true)` chắc chắn interrupt DB query trong executor. Với many subscribers, hủy một shared future có thể ảnh hưởng tất cả người chờ hoặc cache semantics; test cancellation isolation và document expected behavior. Nếu muốn cancel một caller độc lập, wrap response stage thay vì trả trực tiếp internal shared future có quyền complete/cancel.

### 17.3. Exceptionally completed future

Khi async loader thất bại, future phải complete exceptionally, không giữ một failed flight vô hạn. Caffeine async cache có policy xử lý failed computations, nhưng test cần xác nhận khi source phục hồi, `get(K)` có thể thử load lại theo contract. Đừng viết custom cache giữ exceptional future mãi thành persistent outage.

### 17.4. Async loader không được ngầm chạy blocking I/O trên event-loop

Với Spring WebFlux/Reactor, blocking database call trong event-loop có thể làm latency tăng trên mọi request. Chạy ở executor/scheduler phù hợp, giới hạn concurrency và test event-loop responsiveness. Một API tên `AsyncCache` **không biến** JDBC blocking call thành non-blocking.

## 18. Spring Cache @Cacheable(sync=true): phạm vi cần kiểm chứng

Spring Cache có tùy chọn:

~~~java
@Cacheable(
    cacheNames = "courseDetailsV4",
    key = "@courseKeyFactory.key(#tenantId, #courseId, #locale)",
    sync = true
)
public CourseView loadCourse(
        long tenantId, long courseId, String locale) {
    return repository.loadCourse(tenantId, courseId, locale);
}
~~~

`sync=true` là **yêu cầu/hint đối với cache provider** để đồng bộ tính toán cache miss cho cùng key. Mức bảo đảm thực phụ thuộc `Cache` implementation và version; không có nghĩa tự động lock phân tán giữa mọi Spring Boot instances. Với một Redis-backed `Cache`, cần kiểm tra provider có hỗ trợ synchronized loader thế nào; đừng suy rằng Redis tự đóng vai trò distributed single-flight chỉ từ annotation.

### 18.1. Giới hạn của @Cacheable(sync=true)

- Không hỗ trợ dùng cùng `unless` theo các ràng buộc của Spring Cache.
- Cần Spring caching được bật (ví dụ `@EnableCaching`) và gọi qua proxy/interceptor.
- Self-invocation như `this.loadCourse(...)` thường bypass caching advice.
- Với sync loading, sự kết hợp cache name/cache resolver cần được hỗ trợ; không giả định multiple cache names cho cùng lời gọi sync.
- Không cung cấp source global bulkhead, group generation fence hay security freshness tự động.

### 18.2. Integration test qua Spring context

~~~text
@SpringBootTest
@EnableCaching configured
Service bean injected from context (không new thủ công)
Cold cache name/key
16 parallel calls cùng exact key, source blocked
Verify source invocation count, results, error paths
Repeat trên provider thực được dùng ở production
~~~

Test với in-memory Caffeine và giả định tương tự RedisCacheManager **không chứng minh** cùng semantics ở Redis provider. Nếu có hai-tier composite/cache decorator custom, test adapter của chính bạn.

### 18.3. Spring proxy self-invocation test

~~~java
// Trong cùng bean:
public CourseView viaThis(long tenantId, long courseId) {
    return this.loadCourse(tenantId, courseId, "vi");
}
~~~

Nếu project dùng proxy mode phổ biến, call nội bộ có thể bỏ qua caching interceptor. Test phải kiểm tra source call count khi gọi `viaThis` để phát hiện đường bypass. Không coi kết quả tương tự một external proxied call là bảo đảm trong mọi cấu hình AOP (AspectJ weaving có semantics khác).

### 18.4. Authorization phải ở ngoài cached method

Nếu check quyền nằm bên trong `loadCourse`, cache hit có thể skip method và skip auth. Single-flight còn gộp kết quả cho nhiều callers; nếu key thiếu user/tenant/audience, có nguy cơ chia sẻ dữ liệu sai quyền. Test cross-tenant/cross-user denial và revoke cả khi cache đang hit; concurrency optimization không được phá isolation.

## 19. Redis L2 và nhiều JVM: local test chưa đủ

Giả sử 12 Spring Boot instances cùng nạp một key nóng:

~~~mermaid
flowchart LR
    A["JVM A: local leader"] --> Redis["Redis L2 MISS"]
    B["JVM B: local leader"] --> Redis
    C["JVM C: local leader"] --> Redis
    D["JVM D: local leader"] --> Redis
    Redis --> DB["PostgreSQL: 4 loads nếu không phối hợp"]
~~~

Caffeine trong từng JVM có thể gộp 100 local callers thành **một leader**, nhưng cả cụm vẫn có **tối đa 12 leaders**, mỗi instance một leader. Để giảm cross-node duplication, có thể dùng L2 shared snapshot, Redis lease/coordinator hoặc source-admission budget. Việc chọn cơ chế phụ thuộc chi phí duplicate loads, throughput, consistency và failure mode.

### 19.1. Test tối thiểu cho multi-instance

~~~text
12 independent application processes
Redis test cluster/shared Redis
DB test service có atomic source-call counter
Một cold, versioned key K chung
Barrier ngoài process đồng bộ thời điểm gửi request
Giữ source load đầu tiên in-flight đủ lâu
Thu source starts theo process và toàn DB
Assert phù hợp guarantee của hệ:
  Local-only single-flight: tổng starts có thể >1.
  Distributed coordinator: số starts đạt budget/contract.
  Source safety: total in-flight <= global cap nếu có.
~~~

**Không** gộp 12 bean trong một JVM rồi gọi đó là “12 instances”. Chúng có thể vô tình chia sẻ static registry, classloader hoặc CacheManager, tạo kết quả test ảo. Integration harness cần các **process độc lập** hoặc containers có identity/ports/cache local riêng.

### 19.2. Gộp tải phân tán không nhất thiết bắt buộc “đúng 1 DB call”

Trong môi trường crash/failover/network partition, nhiều hệ chấp nhận **at-most a small bounded number of concurrent loaders** thay vì hứa exactly-one execution. Nếu lease owner chết giữa chừng, một owner mới cần tiếp tục; nếu owner cũ chỉ bị pause, có thể hai executions overlap. Contract hợp lý thường:

~~~text
At normal operation:
  aim for 1 source loader per key across cluster.
Under lease expiry / failure:
  duplicate loads may happen.
But:
  stale writes must be fenced,
  source concurrency must remain bounded,
  request availability/timeout policy must hold.
~~~

Không dùng kết quả `sourceCalls==1` của một happy-path test để khẳng định “exactly once under all failures”.

## 20. Distributed lease trên Redis: test ownership và expiry

Một pattern thường gặp:

~~~text
Acquire:
  SET lock:{K} ownerToken NX PX leaseMs

If acquired:
  recheck cache/version
  load source (bounded timeout)
  publish valid versioned result
  release lock only if token still matches

If not acquired:
  wait/backoff for cache value or owner outcome
  respect own deadline, avoid tight polling
~~~

`ownerToken` là giá trị ngẫu nhiên đủ khó đoán dùng để phân biệt owner. Lock key trong Redis Cluster có thể dùng hash tag nếu cần atomic multi-key operation, nhưng không nên bó mọi tenants vào một hot slot.

### 20.1. Test ownership: owner cũ không xóa lock mới

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant R as Redis
    participant B as JVM B
    A->>R: Acquire lock K token=A, lease=1s
    Note over A: A bị pause > 1s
    R-->>R: TTL A expires
    B->>R: Acquire lock K token=B
    B-->>R: B owns lock
    A->>R: Release only if token=A
    R-->>A: No-op (token mismatch)
    Note over B: B still owns lock
~~~

Nếu release dùng `DEL lockK` vô điều kiện, A sẽ xóa lock của B. Test phải assert **token B vẫn còn** khi A cố release và rằng B có thể hoàn thành rồi giải phóng lock của mình.

### 20.2. Compare-and-delete nguyên tử

Một Redis script minh họa:

~~~lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
else
    return 0
end
~~~

Test phải kiểm tra cả owner-match, owner-mismatch, missing lock và retries. Không thực hiện `GET lock` rồi `DEL lock` bằng hai round trips; giữa hai lệnh, ownership có thể đổi. Redis Cluster multi-key scripts/functions phải tuân thủ quy tắc slots nếu có nhiều keys.

### 20.3. Owner token không giải quyết stale publish

Ngay cả khi A không xóa lock B, A có thể vẫn gọi DB hoặc ghi value stale:

~~~text
T0 A lease acquired, read source revision 42.
T1 A pauses, lease expires.
T2 B acquires, source now revision 43.
T3 B publishes cache revision 43.
T4 A resumes, tries to publish revision 42.
~~~

Nếu A thực hiện `SET cache K v42` sau T3, cache bị đảo ngược. Lock ownership phải được kết hợp **fencing token/epoch hoặc sourceVersion compare-and-publish** ở điểm ghi. **Không** cho phép stale write chỉ vì A từng hợp lệ ở T0.

### 20.4. Mô phỏng pause thay vì sleep may rủi

Trong test Redis thực, có thể dùng lease timeout ngắn trên test instance nhưng tránh phụ thuộc chính xác 1.000 ms bằng `Thread.sleep(1001)`. Cách ổn định:

1. A acquire, dừng ở test barrier.
2. Xác minh lock TTL hoặc dùng coordinator fake clock cho unit contract.
3. Trong integration test, **chờ có điều kiện với deadline rộng** cho lock thực sự expire; không chỉ giả định sau sleep.
4. B acquire và xác minh token B.
5. Cho A resume, release; assert B vẫn sở hữu.

Nếu Redis provider/test harness không có deterministic clock, nhận diện đây là integration test có timing tolerance và chạy riêng với retry test harness có giới hạn, không biến nó thành unit test ngẫu nhiên.

## 21. Fencing token và compare-and-publish

Một fencing token là một số **tăng đơn điệu theo quyền publish** hoặc revision có thứ tự từ nguồn authoritative. Nó khác owner token random. Random UUID tốt để **so sánh owner**, không thể dùng phép `>` để xác định owner mới hơn.

~~~text
Lease owner A: token=randomA, fence=101
Lease owner B: token=randomB, fence=102

Result from A, fence=101 -> reject if current fence>=102.
Result from B, fence=102 -> accept if sourceVersion also valid.
~~~

**Lưu ý quan trọng:** Redis `INCR` làm fence có thể hữu ích trong một triển khai có state bền vững phù hợp, nhưng Redis failover/restore/rollback có thể ảnh hưởng monotonicity theo cấu hình persistence/replication. Nếu correctness phụ thuộc thứ tự mạnh, fencing authority phải đáng tin và có recovery protocol. Không khẳng định mỗi Redis INCR là linearizable/durable xuyên mọi failover.

### 21.1. Test stale publish rejection

~~~text
Given:
  cache current sourceVersion=43, generation=8
  old loader A: sourceVersion=42, generation=7

When:
  A tries to publish after B has published v43/g8.

Then:
  Cache continues serving v43 under g8.
  Old generation g7 may remain physically until TTL,
    but new readers cannot select it.
  stale_publish_rejected_total increments.
~~~

### 21.2. Một compare-and-publish phải atomically kiểm tra điều kiện

~~~text
BAD:
  GET currentVersion -> 42
  (another writer updates to 43)
  SET value v42 under current key

GOOD concept:
  atomically verify currentGeneration/currentVersion
  before storing the candidate for the active namespace.
~~~

Có thể dùng Lua/Redis Function với keys cùng slot hoặc immutable versioned entries + authoritative pointer; mục tiêu là **không có TOCTOU gap** giữa check và publish. Redis atomicity không tạo transaction xuyên PostgreSQL; test phải có sourceVersion từ nguồn đáng tin và xử lý read replica lag.

### 21.3. Trong Redis Cluster

Nếu dùng script kiểm tra `versionKey` và `dataKey`, chúng phải nằm trên slot tương thích cho atomic multi-key operation. Hash tag giúp co-locate nhưng có thể tạo hot slot. Không đổi hash-tag scheme chỉ vì test đơn key qua khi chưa đánh giá traffic/slot skew.

## 22. Invalidation trong khi loader đang chạy

Đây là race quan trọng nhất trong cache stampede protection:

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant W as Writer
    participant Cache as Cache L1/L2
    A->>DB: Read K revision 42
    DB-->>A: v42 (A paused)
    W->>DB: COMMIT revision 43
    W->>Cache: Invalidate K / bump generation 8
    A->>Cache: PUT v42 (late)
    Note over Cache: Must reject old generation/source revision
~~~

Nếu cache chỉ dùng `DEL K` mà không có generation/sourceVersion fence, loader A có thể điền lại v42 sau DEL. `SET NX` không chặn khi key đã trống. Một test không dàn dựng **đúng thứ tự** T0–T4 sẽ khó bắt được bug.

### 22.1. Test race bằng latch

~~~text
Arrange:
  source.Read(K) sẽ trả version42 nhưng dừng trước cache put
  current generation=7

Act:
  Start reader A -> enters load K under generation7.
  Wait until source result v42 ready, A blocked before put.
  Writer updates source to v43 and commits.
  After-commit outbox consumer publishes generation8.
  New reader B gets v43 via versioned key or authoritative source.
  Release loader A to attempt its old cache put.

Assert:
  Current key/generation8 never serves v42.
  B and subsequent readers requiring minVersion43 receive >=43.
  Old loader cannot overwrite newer pointer/entry.
  There is no stuck single-flight after invalidation.
~~~

### 22.2. Test source replica lag

~~~text
T0 Primary DB commits version43.
T1 App/Redis pointer advances to generation8, minVersion43.
T2 Read replica still at version42.
T3 Loader C reads replica v42 for generation8.

Expected:
  C must not publish v42 under generation8.
  Adapter routes primary/waits for watermark or rejects.
~~~

“Read from source” không đồng nghĩa “read sufficiently fresh”. Nếu validation dựa vào `loadedAt=now` thay vì `sourceVersion`, test phải phát hiện sai lệch.

### 22.3. Test late invalidation event

~~~text
Consumer receives revision43 event, applies generation8.
Consumer then receives delayed revision42 event.

Expected:
  current generation/revision stays at least 43.
  older event does not revert pointer or republish stale K.
~~~

Outbox/event bus có thể phát lặp hoặc đảo thứ tự trong failure. Single-flight chỉ gộp loads, **không giải quyết ordering**; test both.

### 22.4. Test mutable snapshots

Nếu leader trả shared `List<Course>` và follower sửa danh sách, những caller khác có thể thấy result thay đổi trong lúc đang xử lý. Test defensive immutability/atomic swap và version consistency; không đặt shared object mutable vào Caffeine rồi cho mọi caller sửa nó.

## 23. Gộp tải theo nhóm khóa thay vì một khóa duy nhất

Một query cache có thể có:

~~~text
search:t17:category42:sort=popular:p0
search:t17:category42:sort=popular:p1
search:t17:category42:sort=recent:p0
~~~

Các keys khác nhau nhưng cùng **dependency group** category 42. Khi danh mục bị invalidate, rất nhiều keys có thể cùng miss. **Per-key single-flight** gộp từng key riêng, nhưng không chặn **group-wide storm** gồm 1.000 distinct keys.

### 23.1. Test burst theo group

~~~text
1 group = category42
1.000 unique query keys (page/sort/filter)
100.000 requests theo Zipf-like distribution
global source loader cap = 24
optional group cap = 8

Assert:
  per-key leader count <= contract
  per-group active <= 8
  global active <= 24
  hot category không starve những nhóm quan trọng khác
  no cross-tenant or cross-filter key collision
~~~

### 23.2. Một group permit khác per-key permit

~~~text
per-key cap=1, group cap=8, global cap=24
100 unique keys in same category:
  at most 1 source load per specific key
  at most 8 source loads for all keys in this category
  at most 24 source loads across every group in this JVM
~~~

Group limit cần **đặt trên leaders, không đặt trên mọi waiters**. Nếu 500 callers cùng một hot key đã được gộp thành một leader, chúng không nên chiếm 500 group permits. Đồng thời group cap không thể thay global cap: có thể có hàng nghìn groups hoạt động đồng thời.

### 23.3. Fairness giữa nhóm khóa

Giữ group A với một luồng request liên tục, sau đó gửi request tới group B; kiểm tra B vẫn có cơ hội lấy global permit khi chính sách yêu cầu. Một limiter không có hàng đợi công bằng có thể bị starvation khi A chiếm lại permit ngay lập tức. Test fairness cần dùng deadline/progress signals và workload lặp, không chỉ assert maximum concurrency.

### 23.4. Group membership thay đổi sau mutation

Khi course chuyển từ category 42 sang 99, cached search results của **cả nhóm cũ lẫn nhóm mới** có thể đổi. Test gộp tải phải dùng group generation phù hợp và chứng minh loader đọc trước mutation không điền lại result cũ. Không gộp query ở hai nhóm chỉ vì filter/sort/page trông tương tự nhau.

## 24. Negative caching và nhiều callers cùng hỏi khóa không tồn tại

Một hot key không nhất thiết có dữ liệu. Bot hoặc client lỗi có thể gửi hàng nghìn GET cho `courseId=999999`. Nếu source trả confirmed NOT_FOUND mà service **không cache negative result**, lần sau vẫn phải gọi source. Single-flight chỉ gộp những callers overlap trong một khoảng load; sau khi flight kết thúc, một burst tiếp theo có thể mở load mới.

### 24.1. Phân biệt ba kết quả

~~~text
FOUND(course v43)       -> có thể cache value theo TTL.
CONFIRMED_NOT_FOUND     -> có thể cache absent marker ngắn có giới hạn.
SOURCE_UNAVAILABLE      -> không được cache như absent marker.
~~~

Nếu cache null, hãy xác định null là **value sentinel** hay “no mapping” trong provider. Caffeine không cho phép null values theo kiểu cache loader thông thường; Spring Cache có thể dùng null adaptation theo manager/config. Một typed `Result<Found, NotFound, Error>` hoặc sentinel immutable giảm nhầm lẫn.

### 24.2. Test hot missing key

~~~text
N=100 concurrent requests K=missing-course.
source blocked, then returns CONFIRMED_NOT_FOUND.
Expected:
  overlapping callers share 1 source execution per scope;
  all return domain not-found, not source timeout;
  negative result cached only if policy allows;
  next request before short TTL does not reload;
  after CREATE course K, invalidation removes negative marker;
  next request returns FOUND v44.
~~~

### 24.3. Không cache lỗi như negative

Test nguồn trả `timeout` hoặc replica chưa thấy bản ghi mới. Không được cache “not found” dài rồi khiến người dùng không thấy một course vừa được tạo. Nếu source trả confirmed absent nhưng có replication lag, kiểm tra source watermark trước negative fill, đặc biệt khi caller yêu cầu read-your-writes.

## 25. Stale-if-error và single-flight: giảm tải không có nghĩa phát stale vô hạn

Với public catalog, có thể lưu một immutable last-known-good (LKG) cùng `loadedAt` và `hardExpiresAt`. Khi Redis timeout hoặc nguồn quá tải, một nhóm callers có thể nhận stale snapshot được phép **trong hard deadline**.

~~~text
T0 source snapshot v42 được xác minh.
T0+30s softExpire -> refresh bắt đầu.
T0+31s N=100 callers cùng key:
  1 refresh leader, 99 callers có thể nhận v42 stale hợp lệ
  hoặc chờ tùy freshness policy.
T0+120s hardExpire:
  không còn được trả v42.
~~~

### 25.1. Test stale-while-refresh

1. Fake clock ở T0+31s, snapshot v42 còn trong allowed stale window.
2. 100 callers đến, loader v43 bị chặn.
3. Assert số **refresh source starts** đúng giới hạn.
4. Những callers được phép stale nhận v42 ngay (không đợi shared future), nếu đó là contract.
5. Những callers cần minVersion43 phải chờ v43 hoặc fail theo deadline, không nhận v42.
6. Release source, assert v43 được atomically publish và không trộn payload.

### 25.2. Test hard expiry

Fake clock tới T0+120s rồi gây source timeout. Assert **không** trả v42 dù Caffeine còn giữ object vật lý. Không gia hạn freshness chỉ vì copy value từ Redis L2 sang L1 hoặc vì một caller vừa GET.

### 25.3. Auth không được gộp vào stale result

Một cached permission ALLOW v42 có thể đã bị revoke; việc 100 callers cùng hỏi không cấp quyền dùng stale ALLOW. Test authorization **ở ngoài shared cache method** và verify request có scope/permission theo bản hiện hành. Không coi hit ratio cao là lý do nới correctness contract.

## 26. Metrics: chứng minh coalescing mà không tạo cardinality vô hạn

| Metric gợi ý | Diễn giải | Nhãn phù hợp |
| --- | --- | --- |
| `cache_lookup_total` | GET attempts/HIT/MISS/ERROR/BYPASS | family, tier, outcome |
| `singleflight_leader_started_total` | Số flight leaders thực sự bắt đầu | family, group class |
| `singleflight_follower_join_total` | Số requests join flight | family, group class |
| `singleflight_flight_active` | Số flights đang chạy | family |
| `singleflight_waiter_active` | Số waiters đang chờ | family, group class |
| `singleflight_wait_duration_seconds` | Độ trễ chờ leader | family, outcome |
| `singleflight_exception_total` | Flights kết thúc lỗi | family, error class |
| `singleflight_cleanup_error_total` | Registry cleanup bất thường | family |
| `source_loader_started_total` | **Actual** DB/source executions | family, query class |
| `source_loader_duration_seconds` | Thời gian nguồn | family, outcome |
| `source_loader_inflight` | Source loads đồng thời | source class |
| `source_loader_peak_inflight` | Peak theo cửa sổ nếu đo đúng | source class |
| `loader_bulkhead_rejected_total` | Leaders bị từ chối | family, reason |
| `loader_bulkhead_wait_seconds` | Thời gian xin permit | source class |
| `loader_per_key_limit_rejected_total` | Per-key capacity rejects | group class |
| `cache_stale_publish_rejected_total` | Loader cũ bị version fence chặn | family, source role |
| `cache_invalidation_lag_seconds` | Commit → readers áp version mới | family |
| `cache_source_fallback_total` | Cache lỗi và source fallback | family, outcome |
| `http_request_duration_seconds` | p95/p99 ở endpoint | route template |
| `db_pool_wait_seconds` | Tải DB do miss/load storm | pool/source |

Tên metrics là **đề xuất**, không phải các counters mặc định tự có trong mọi version Caffeine/Spring/Redis. Phải instrument ở đúng nơi **request join flight**, **leader bắt đầu source** và **source hoàn tất**.

### 26.1. Tỷ lệ coalescing

Trong một cửa sổ đo đủ đồng nhất:

\[
\text{CoalescingRatio}
  =1-\frac{\text{source loader starts}}{\text{cache miss requests eligible for load}}.
\]

Ví dụ 1.000 miss requests cùng keys, chỉ 40 source loads:

\[
1-\frac{40}{1000}=96\%.
\]

Tỷ lệ này **không thể diễn giải độc lập** nếu misses có negative cache, source bypass, retries, rejections hoặc cache fills khác nguồn. Hãy báo riêng `eligible misses`, `follower joins`, `source starts`, `rejections` và window.

### 26.2. “Đúng một source load” khác “một query database”

Một loader có thể thực hiện **hai SQL SELECTs**, hoặc retry một query. `source_loader_started_total` đếm loader executions, còn DB query count có thể lớn hơn. Test/capacity phải quan sát cả **loader starts, DB query QPS, pool wait, query duration**; single-flight có thể gộp loader nhưng mỗi loader vẫn quá đắt.

### 26.3. Đừng đưa raw key vào metric labels

~~~text
OK:
  cache_family=courseDetailsV4
  group_class=course_detail
  result=leader|follower|rejected

NOT OK:
  cache_key=course:tenant17:studentEmail@example.invalid
  user_id=123456
  request_query=fullText...
~~~

Nếu cần điều tra một hot key cụ thể, dùng **bounded top-K samples/opaque aliases** trong hệ diagnostics có quyền, không tạo Prometheus series per key. Một alias HMAC vẫn có cardinality cao nếu tạo một label cho mỗi user.

### 26.4. Counter và gauge phải có đơn vị rõ

`singleflight_follower_join_total` đếm **số request đã join**, không phải số followers còn chờ. `singleflight_waiter_active` là gauge **đang chờ tại thời điểm đo**, phải tăng/giảm trong `try/finally`. Một timeout hoặc cancel không được để gauge dương mãi.

### 26.5. Đo latency khi gộp tải

Single-flight có thể giảm DB calls 99% nhưng khiến 99 followers phải chờ một leader chậm 2 giây. Phải đo:

~~~text
leader source duration p95/p99
follower wait duration p95/p99
HTTP endpoint p95/p99
source throughput/DB pool wait
timeout/rejection rate
~~~

Một hệ giảm source QPS nhưng tăng p99 của request nhạy cảm có thể không đạt mục tiêu. Có thể cần stale-if-error hợp lệ, hedged load có fencing hoặc deadline-aware fallback tùy business contract.

## 27. Tính tải và dung lượng qua ví dụ định lượng

Giả sử một hot key nhận **5.000 requests/s**, hết cache vào một thời điểm, source load mất 200 ms:

- Nếu 100% requests đi nguồn trong 200 ms, xấp xỉ \(5{,}000\times0.2=1{,}000\) requests đến trong cửa sổ source đang chạy.
- Nếu một local single-flight coalesce toàn bộ callers trong một JVM, có thể chỉ có **một source loader** cho key đó trong JVM, cộng nhiều waiter tasks/continuations.
- Nếu có 20 JVM độc lập, mỗi JVM có thể mở một loader; tổng **tới khoảng 20** nếu traffic đến tất cả và không có coordination L2.
- Nếu tất cả source loads mất 200 ms, tổng concurrency không chỉ do một hot key: 1.000 khóa khác nhau còn có thể mở 1.000 loaders nếu không có global cap.

Các số là mô hình lý tưởng hóa với traffic phân bố đều và nguồn bị giữ 200 ms; thực tế arrival bursts, L1 hit, Redis L2 hit, event invalidation, retry và cancellation làm kết quả khác. **Đo thật source starts và max in-flight**.

### 27.1. Little's Law để kiểm tra khả năng nguồn

\[
L=\lambda W
\]

Nếu nguồn có 500 loader starts/s và mean execution \(W=0.1\) giây, số load in-flight trung bình khoảng \(L=50\) trong trạng thái ổn định. Không coi 50 là giới hạn an toàn tự động; latency variance, DB pool contention và traffic bursts có thể làm peak lớn hơn nhiều.

### 27.2. Per-key budget và global budget

~~~text
per-key P=1
group cap B=8
global cap G=24
source connection pool = 40 connections
~~~

Chỉ 24 source loads cho cache fallback là một lựa chọn ví dụ giúp chừa pool capacity cho writes/critical operations. **Một JVM có cap24** không có nghĩa toàn 20 JVM chỉ cap24; tổng có thể lên 480. Cần tính capacity toàn hệ và scaling behavior.

### 27.3. Người chờ cũng tiêu tốn tài nguyên

Gộp 5.000 callers vào một shared future giúp giảm DB loads, nhưng nếu giữ 5.000 **platform threads** bị block `Future.get()`, HTTP thread pool và memory vẫn có thể quá tải. Với async/reactive, dùng non-blocking waiting và request deadlines. Đo `waiters_active`, queue depth, thread pool saturation và memory pressure.

### 27.4. Tại sao không chỉ tăng cache TTL?

Tăng TTL 20 giây lên 10 phút có thể giảm miss frequency nhưng làm stale course status, category membership hoặc permission. Single-flight và bulkhead giải quyết **tải khi phải reload**, còn TTL/freshness/invalidation giải quyết **khi nào được serve dữ liệu**. Hai vấn đề liên quan nhưng không thay thế.

## 28. Stress testing: workload đúng mô hình, không chỉ nhiều threads

Một load test có ý nghĩa phải mô tả **phân phối key và mutation**, không chỉ RPS tổng:

~~~text
60% requests: top 10 hot keys (Zipf-like skew)
25% requests: 1.000 warm keys
10% requests: 100.000 cold keys
 5% requests: confirmed absent keys

Events:
  periodic TTL expiry
  category publishes causing group invalidation
  Redis L2 30s partial outage
  application rolling restart
  source read replica lag
~~~

Tỷ lệ minh họa; lấy workload thực từ production aggregates đã được ẩn danh/giới hạn, không xuất raw user keys sang hệ test. Cần test cả **steady state, cold start, expiry cliff, invalidation storm, recovery**.

### 28.1. Các profile tải

| Profile | Mục tiêu | Dấu hiệu thành công |
| --- | --- | --- |
| **All same key** | Single-flight effectiveness | Source starts ~1 per active flight trong scope |
| **All distinct keys** | Global bulkhead | Source peak <= G, rejections/queue đúng |
| **Few hot + many cold** | Fairness | Cold/important keys không starve |
| **Hot key expires** | Stampede protection | Một bounded refresh, p99 trong SLO |
| **Many keys expire together** | TTL jitter/source capacity | Không tạo DB connection storm |
| **Group invalidated repeatedly** | Churn/version correctness | No stale fill, bounded loaders |
| **Redis unavailable** | L2 failover & load shedding | Source budget và auth không bị phá |
| **Source slow/timeout** | Cleanup/waiter policy | No infinite waits/permit leaks |
| **Partial JVM crash** | Distributed recovery | New owner liveness, fencing old owner |
| **Rolling deploy** | Cross-version key schema | Không chia sẻ sai DTO/revision |

### 28.2. Không test only throughput

Thu ít nhất:

~~~text
offered requests/s, admitted/s, completed/s, rejected/s
end-to-end response p50/p95/p99, timeouts
source loads/s và total DB queries/s
per-key/per-group/global max in-flight
follower wait p95/p99
Caffeine L1 hit, Redis L2 hit/error/bypass
stale read/source-version violations
Redis CPU/network và PostgreSQL pool wait
JVM heap/GC/thread pool, queue length
~~~

Nếu service tự reject 90% requests, throughput nguồn có thể trông thấp và p99 của **thành công** đẹp hơn — nhưng trải nghiệm người dùng xấu. Report **offered vs admitted vs successful** và tail latency/error rate.

### 28.3. Coordinated omission

Một load generator chỉ gửi request mới sau khi request trước hoàn tất có thể giảm gửi traffic ngay lúc server nghẽn, khiến latency quan sát đẹp giả. Với mục tiêu đánh giá stampede trong peak load, cân nhắc **open-loop offered load** hoặc workload replay, đo queueing và dropped requests, tránh coordinated omission.

### 28.4. Warm cache và cold cache phải tách

Warm-cache benchmark thường khoe hit ratio rất cao, nhưng không test cold misses. Mỗi run cần document:

~~~text
Cache initially empty/warm?
TTL distribution?
Source current revision?
Number of app instances?
Redis primaries/replicas topology?
Key popularity distribution?
Concurrent load limit configuration?
~~~

Đừng so p99 của một bản có preload với bản cold-start rồi kết luận single-flight code khác nhanh hơn.

### 28.5. Fault injection an toàn

Trong test environment có quyền, dùng test-controlled proxy/network fault hoặc fake source để gây timeout, disconnect, slow response, lease expiry và node restart. **Không** dùng `FLUSHALL` trên Redis production hoặc giết DB production để chứng minh correctness. Redis test namespace và data giả phải được cô lập.

## 29. Ma trận kiểm thử gộp tải và giới hạn đồng thời

| Ca | Dàn dựng | Assertion bắt buộc |
| --- | --- | --- |
| Cache warm, same key | 100 callers, K đã có | 100 results hợp lệ, source loads=0 |
| Cache cold, same key | 100 callers, leader blocked | Local source starts<=1 và tất cả hoàn tất |
| Follower joined | Custom hook ở registry | N−1 followers join trước release |
| Cache cold, two keys | 50 callers K1, 50 K2 | Một loader/key; K2 không bị K1 block vô lý |
| 100 unique cold keys | Start barrier | Global cap không bị vượt |
| Same key, diff tenants | t17:course735 và t18:course735 | Không share future/result sai |
| Same key, diff locales | vi và en khác result | Key semantics tách rõ |
| Same key, diff revisions | required v42 vs v43 | Không serve v42 cho v43 |
| Same key, different auth | User được/không được phép | Auth chạy ngoài cache hit/shared loader |
| Mutable key | Key object đổi field | Không dùng mutable identity/registry leak |
| Source fast | Loader hoàn tất rất nhanh | Không leak future/permit, next hit đúng |
| Source slow | Loader block lâu | Waiter có deadline, không treo |
| Source throws | Một leader, N waiters | Tất cả có error outcome, cleanup |
| Retry after exception | Source phục hồi | Flight mới được phép tạo |
| Confirmed NOT_FOUND | Hot absent K | Negative caching theo policy |
| Source TIMEOUT | N callers | Không biến timeout thành NOT_FOUND |
| Cancellation one follower | Follower B rời | A/C vẫn nhận shared load |
| Cancellation all callers | No subscribers | Cancel/retain source theo contract, permit released |
| Waiter timeout | One waiter deadline ngắn | Waiter timeout, leader tiếp tục nếu cần |
| Leader timeout | Lease/source timeout | Không giữ map/future mãi |
| Loader replacement | A expired, B bắt đầu | Old result không ghi đè |
| Per-key P=2 | 50 callers K | Max active(K)<=2 |
| Per-group B=8 | 1.000 keys same category | Max group active<=8 |
| Global G=24 | Many groups/keys | Max global active<=24 |
| Saturation fairness | Hot K1, cold K2 | K2 có progress theo policy |
| Queue overflow | Overload | Bounded queue/reject, no OOM |
| Bulkhead exception | Loader throws | Permits trả lại, gauge về 0 |
| Bulkhead cancellation | Source task cancelled | Không leak permits |
| Caffeine sync get | Caffeine actual provider | Source count, result, error semantics |
| Caffeine async get | Pending async future | Shared computation và completion |
| Async future cancelled | One subscriber cancels | Không phá mọi callers nếu contract độc lập |
| Spring sync=true | Call qua Spring proxy | Same-key coalescing ở provider |
| Spring self-invocation | this.cachedMethod() | Detect bypass caching advice |
| Spring multiple CacheManagers | Caffeine/Redis | Manager/caching path đúng |
| Redis L2 shared value | Many processes | Shared cache hit/fill hoạt động |
| Local only vs distributed | 12 JVM cold K | Không giả định sourceStarts=1 cluster |
| Distributed lease acquired | A leader, B waiter | B không mở loader ngoài contract |
| Lease expires mid-load | A paused, B acquires | Liveness và stale publish fencing |
| Old owner release | Token A khác token B | A không xóa lock của B |
| Lock server disconnect | Acquire outcome uncertain | Không publish sai owner/fence |
| Redis failover | Cluster state recovery | Revision/fence không đi lùi trái contract |
| DB read replica lag | DB primary v43, replica v42 | Không put v42 dưới revision43 |
| Invalidation after read | A read v42, writer v43 | Không stale-fill active generation |
| Event duplicated | Rev43 twice | Idempotent, không lặp fan-out vô hạn |
| Event reordered | Rev44 trước rev43 | Giữ version mới |
| Source schema error | Invalid DTO | Không cache result chưa validate |
| L1 stale allowed | Catalog trong hard age | Serve stale theo policy, refresh bounded |
| L1 stale not allowed | Permission/payment | Reject/authoritative source, không stale |
| TTL synchronized | Hàng nghìn keys expire | Source budget, miss burst trong SLO |
| Group generation churn | Many writes in group | Source cap và consistency |
| Hot key p99 | 99 waiters và 1 slow leader | p99 đo đúng, không chỉ source QPS |
| Metrics cardinality | 1 triệu unique keys | Không tạo 1 triệu time series |
| Telemetry exporter outage | Backend metrics down | Hot path không block vô hạn |
| Rolling deploy | Key schema v4/v5 | Không share DTO sai revision |

### 29.1. Tách tầng kiểm thử

| Test level | Dùng gì? | Chứng minh được | Không chứng minh |
| --- | --- | --- | --- |
| Unit contract | Fake clock, fake source, latch | State machine, cleanup, policy | Redis/network thực |
| Component | Caffeine/Cache port thật | Per-JVM behavior | Cross-JVM coordination |
| Spring integration | ApplicationContext, proxies, CacheManager | Interceptor/sync, lifecycle | Đầy đủ Redis failover |
| Redis integration | Redis test container, actual client | GET/SET/lease scripts, TTL | Production cluster topology/capacity |
| Multi-process | N app processes, shared Redis, DB counter | Distributed duplicate loads | Mọi failure mode production |
| Load/chaos | Representative traffic + fault injection | SLO, source headroom, recovery | Formal proof of linearizability |

### 29.2. Khả năng quan sát trong test

Đừng chỉ assert số source calls. Một test tốt nên ghi:

~~~text
offeredRequests = 100
acceptedRequests = 100
leaderStarts = 1
followersJoined = 99
maxSourceInFlightForK = 1
maxGlobalSourceInFlight = 1
completedSuccess = 100
completedFailure = 0
waiterLeak = 0
inFlightRegistryKeysAfter = 0
cacheEntrySourceRevision = 43
~~~

Đây là kết quả kỳ vọng cho **một test cụ thể** nếu đã thật sự ép tất cả followers cùng join; không dùng như target mặc định của mọi workload. Nếu có deadline/cancellation, tổng outcomes phải tính đủ success/error/rejection/cancelled.

### 29.3. Chỉ kiểm tra “không có nhiều source calls” chưa đủ

Một implementation trả cùng một cached value **sai tenant** cho mọi caller cũng có source starts=1. Test phải kết hợp:

- Identity isolation.
- Freshness version/generation.
- Authorization.
- Success/error outcomes.
- Throughput/p99 và load bounds.
- Registry/permit cleanup.

## 30. Tình huống thực hành: 12 JVM và một hot khóa học

Một dịch vụ `GET /api/tenants/17/courses/735` có:

- **12 JVM**, mỗi JVM một Caffeine L1 và một local single-flight registry.
- **Redis L2** shared nhưng không có distributed loading lock.
- PostgreSQL primary + replica, replica có thể lag.
- Key hiện tại là `course-detail:v4:tenant17:735:vi:rev42`.
- API nhận **6.000 GET/s** cho khóa học này vào giờ mở đăng ký.
- Caffeine L1 có TTL 30 giây; Redis L2 TTL 90 giây.
- Một source load dựng DTO mất **200 ms** khi tải cao.
- Nhiều instance có thể hết TTL gần đồng thời sau deploy.
- Team giới hạn tối đa **1 loader/key/JVM**, global source cap **16 leaders/JVM**.
- Chính sách read-your-writes yêu cầu sau publish rev43 không trả rev42 cho caller yêu cầu minVersion43.
- Sau update, writer commit DB rev43, rồi event bump generation; một loader A đã đọc v42 nhưng bị pause trước cache put.

Team hiện có một test:

~~~java
assertEquals(
    service.getCourse(735),
    service.getCourse(735));
verify(repository, times(1)).loadCourse(735);
~~~

Test này qua, nhưng khi Redis timeout team thấy database lên 9.000 queries/s và API p99 1.500 ms. Một số requests còn nhận rev42 sau publish rev43.

### 30.1. Câu hỏi

1. Tại sao test tuần tự ở trên không chứng minh single-flight?
2. Thiết kế một test 100 callers cùng K với start barrier, source gate và kết quả đúng.
3. Làm sao chứng minh **99 followers đã join in-flight** thay vì chỉ cache hit sau loader hoàn tất?
4. Nếu 12 JVM mỗi JVM coalesce cùng K thành một loader, bao nhiêu source loads có thể chạy đồng thời nếu không có distributed coordination?
5. Với 6.000 GET/s, 200ms source duration, khoảng bao nhiêu requests đến trong khi một source load còn chạy?
6. Per-key limit=1 có bảo đảm tổng source in-flight<=16 khi 1.000 unique keys cùng miss không?
7. Với cap16/JVM và 12 JVM, vì sao không thể suy global cluster cap=16?
8. Nếu leader timeout ở T0+100ms, xóa in-flight entry rồi cho loader khác chạy, rủi ro gì?
9. Nếu Redis lock A hết hạn và B có token mới, tại sao `DEL lockK` của A là lỗi?
10. Tại sao compare-and-delete owner token **chưa** bảo đảm result v42 không overwrite v43?
11. Cần test như thế nào khi database primary có v43 nhưng replica vẫn ở v42?
12. Một follower có deadline 50ms, leader source mất 200ms. Có nên hủy source cho 99 callers còn lại không?
13. Nếu value là immutable public DTO, stale-if-error có thể áp thế nào? Nếu result là quyền truy cập đã bị revoke, điều gì thay đổi?
14. Cần đo những metrics nào để chứng minh hiệu quả và phát hiện starvation/permit leak?
15. Lập một test plan đủ bao phủ Caffeine, Spring `sync=true`, Redis cross-process và failure/lease recovery.

### 30.2. Gợi ý lời giải

**1.** Lần đầu cache miss rồi fill; lần hai hit. Không có overlap hoặc waiter, nên chỉ chứng minh cache hit logic.

**2.** Tạo cold cache, 100 tasks với `ready/start` latches, fake source đứng tại `entered/release`, sau đó assert source starts<=1, tất cả futures có đúng `courseId/revision`, không deadlock và cleanup. Mọi await/get phải có timeout và release trong finally.

**3.** Thêm hook `onFollowerJoined` ở registry sau `putIfAbsent` tìm thấy existing flight. Giữ source blocked cho tới khi callback count 99; nếu chỉ dùng Caffeine native không có hook, có thể test source count/result/stress nhưng không tuyên bố đã đếm đủ 99 joiners.

**4.** Có thể tới **12 source loads**, một leader/JVM, nếu cả 12 JVM nhận cold miss cùng lúc. Các Redis L2 hits hoặc caching races có thể giảm con số; local guarantee không phải global guarantee.

**5.** \(6{,}000/s\times0.2s=1{,}200\) requests trong cửa sổ lý tưởng hóa 200ms, trước khi xét L1/L2 hits và traffic distribution.

**6.** Không. 1.000 distinct keys có thể mở 1.000 leaders nếu không áp global bulkhead. Với global cap16/JVM, chỉ <=16 active leaders/JVM, các requests khác phải chờ/bị reject theo policy.

**7.** 12 instances mỗi instance cap16 tạo tổng lý thuyết **tới 192** source loads đồng thời nếu không có coordination phân tán hoặc hạn mức tổng. HPA tăng instances có thể khiến tổng tăng nữa.

**8.** Loader A có thể vẫn đang chạy sau khi flight bị xóa; loader B mở thêm load, làm mất giới hạn per-key và có thể ghi value v43/v42 sai thứ tự. Cần source cancellation/fencing/ownership contract và test late completion.

**9.** Lease của A đã hết hạn; B sở hữu lock. `DEL` vô điều kiện của A sẽ xóa lock B; phải compare-and-delete theo ownerToken **nguyên tử**.

**10.** Lock owner token chỉ bảo vệ release. A có thể vẫn ghi value v42 dù không còn lock, đặc biệt khi bị pause. Cần sourceVersion/generation/fence tại cache publish.

**11.** Commit primary rev43, giữ replica rev42, yêu cầu loader minVersion43 rồi thử publish v42. Assert value bị reject, adapter route primary/chờ watermark hoặc trả consistency failure; không cache v42 dưới key rev43.

**12.** Không mặc định. Follower có deadline riêng; hủy follower response stage nhưng shared source có thể tiếp tục cho những người chờ khác. Test cancellation isolation và không leak permit.

**13.** Public DTO có thể stale trong soft-to-hard window khi policy cho phép, gắn sourceRevision và hardExpiresAt; quyền revoked không được trả stale ALLOW tùy tiện. Authorization phải kiểm tra ở đường luôn chạy.

**14.** Leader starts, follower joins, in-flight per key/global peaks, wait duration, source actual loads, DB pool wait, timeout/rejections/cancellations, registry size after cleanup, stale publish rejected, p95/p99 và freshness violations; phân loại key/tenant bằng bounded labels.

**15.** Unit: deterministic latches, error/timeout/cancel/fence; Component: Caffeine sync/async; Spring integration: proxy/CacheManager/sync=true; Redis integration: token CAS/TTL/lease; multi-process: 12 JVM/DB load counter; chaos/load: Redis outage, leader crash, expiry storm, source lag và recovery. Đo performance **và correctness**.

## 31. Runbook khi gộp tải không cứu được database

### 31.1. Phát hiện

1. Xác định hot route/cache family và current cache hit/miss/error, phân biệt L1/L2.
2. So leader starts/s, follower joins/s, source loads/s và in-flight/queue gauge.
3. Tìm key group có miss bursts, TTL đồng bộ, generation churn hoặc big values.
4. So PostgreSQL QPS, pool wait, query duration, CPU/IO và API p99/503.
5. Kiểm tra deployment/Redis outage/invalidation events đúng thời điểm.

### 31.2. Bảo vệ nguồn

1. Xác minh global bulkhead/rate budgets đang có hiệu lực trên **mọi instances**.
2. Không tăng retry khi Redis timeout; cân nhắc circuit breaker và bounded fallback.
3. Bật local single-flight cho hot keys đúng scope; tránh giữ permits cho followers.
4. Nếu nguồn vẫn quá tải, shed/degrade read endpoints được phép trong API contract.
5. Không phục vụ stale permission hoặc dữ liệu vượt hard freshness chỉ để giữ 200.

### 31.3. Tìm nguyên nhân

~~~text
Source starts gần bằng miss requests?
  -> single-flight không được áp / key không canonical.

Source starts ~ số JVM cho một key?
  -> local single-flight đang hoạt động, cần xét cross-JVM.

Source starts nhỏ nhưng DB QPS cao?
  -> loader chạy nhiều queries/retries hoặc workload khác.

Source active <=cap nhưng p99 cao?
  -> wait queue, slow leaders, deadline/hedging.

In-flight registry không giảm sau error?
  -> cleanup/future completion bug.

Late v42 được phục vụ sau invalidation v43?
  -> missing generation/sourceVersion fencing.
~~~

### 31.4. Khôi phục và canary

1. Chọn biện pháp có giả thuyết đo được (key normalization, per-key single-flight, global bulkhead, invalidate scope, TTL jitter, source query tuning).
2. Canary một cache family/tenant class, giữ metrics theo group và các signal freshness.
3. So source QPS, in-flight, p99, error rate, memory/GC và violations trước/sau.
4. Với Redis recovery, reconcile generation/version trước khi warm hot keys; ramp-up có kiểm soát.
5. Rollback nếu throughput cải thiện nhưng sourceVersion/authorization sai hoặc cold groups bị starvation.

### 31.5. Điều tuyệt đối không suy từ một metric

Hit ratio cao không chứng minh coalescing. Source starts=1 không chứng minh 99 waiters không treo. CPU database thấp không chứng minh không reject quá nhiều requests. Một Redis lock tồn tại không chứng minh old owner không ghi stale. **Chỉ kết hợp outcome, concurrency, thời gian, scope và version mới đủ đánh giá.**

## 32. Thiết kế bộ kiểm thử để không flaky trên CI

Concurrency tests dễ bị thiếu ổn định do scheduler, CPU quota, GC hoặc container resource limits. Mục tiêu không phải “thêm sleep đến khi xanh”, mà là **điều khiển diễn tiến kiểm thử** và phân tách unit vs integration.

### 32.1. Lập bảng các điểm đồng bộ cần có

| Tên tín hiệu | Khi nào phát | Kiểm tra gì |
| --- | --- | --- |
| `ready` | Task đã được executor schedule và sắp start | N callers có mặt |
| `start` | Test cho tất cả tasks đi tiếp | Cùng cửa sổ cạnh tranh |
| `sourceEntered` | Leader đã gọi source thật | Có cold source load |
| `followerJoined` | Follower thấy existing flight | Cùng in-flight computation |
| `sourceRelease` | Test cho source trả value/throw | Hoàn tất flight đúng thứ tự |
| `invalidationApplied` | Generation/epoch mới đã công bố | Old publisher phải bị fence |
| `sourceLoadFinished` | Loader thoát finally | Permits/counters cleanup |

Chỉ dùng đúng những hooks cần thiết; thêm quá nhiều synchronization vào production adapter có thể làm code phức tạp và ảnh hưởng performance. Nên giữ test hooks ở fake source/coordinator hoặc metrics callback không blocking.

### 32.2. Every wait has a bound

~~~java
assertTrue(ready.await(5, TimeUnit.SECONDS));
assertTrue(sourceEntered.await(5, TimeUnit.SECONDS));
assertEquals(expected, resultFuture.get(5, TimeUnit.SECONDS));
~~~

Timeout giúp CI báo lỗi thay vì treo. Nhưng 5 giây chỉ là một **guard cho môi trường kiểm thử**; nếu test load trên runner chậm, cần cấu hình timeout theo profile và ghi diagnostics trước khi chỉnh. Không viết test yêu cầu một event xuất hiện đúng ở mốc 5–10 ms do OS scheduling.

### 32.3. Cleanup và exception trong finally

~~~text
try:
    start all callers
    assert concurrent behavior
finally:
    release all source gates
    cancel pending futures
    close/shutdown executors
    await executor termination with timeout
    close Redis/test resources
~~~

Nếu test fail trước `start.countDown()` hoặc `sourceRelease.countDown()`, các tasks có thể chờ vô hạn. Dọn cả hai gates trong `finally`. Với test Redis lease, dọn **chỉ test-owned keys/namespace**, không dọn toàn server.

### 32.4. Không tái sử dụng cache của test khác

Unit test tạo `CacheManager` riêng hoặc xóa đúng key test-owned; integration test dùng unique namespace/version. Không ngầm phụ thuộc test order hoặc trạng thái của Spring application context toàn suite.

### 32.5. Stress vs deterministic tests

- **Deterministic unit tests:** test state machine, cancellation, error, fencing, cleanup.
- **Component tests:** Caffeine/async provider behavior với latch/barrier.
- **Spring integration tests:** proxy, CacheManager, `sync=true`.
- **Multi-process Redis integration:** lease, failover, source starts across instances.
- **Load/chaos tests:** offered load, p99, jitter, source capacity, partial failures.

Nếu một race chỉ lộ sau 10.000 lần lặp trong stress test, nên rút ra **một lịch trình deterministic với barriers** để thành regression test nhanh, thay vì chỉ để một flaky stress test trong CI.

### 32.6. Không dùng sleep để tạo tính đúng đắn

Trong môi trường thực, latency vẫn là biến cần test. Tuy nhiên:

~~~text
Đúng: latch/barrier quyết định “loader A đã đọc v42”, 
      sau đó writer publish v43, sau đó release A.

Kém: Thread.sleep(10) với hy vọng A đọc trước B.
~~~

Fake clock còn giúp test deadline/TTL/soft-expiry mà không cần đợi hàng phút thật. Với Redis TTL hoặc network timeouts, test integration có thể dùng thời gian thực nhưng phải có **observable conditions** và tolerance.

## 33. Checklist trước khi công bố gộp tải đã hoạt động

~~~text
SCOPE AND KEY IDENTITY
Đã phân biệt local single-flight, per-key limit, global bulkhead và distributed lease chưa?
Key có tenant, locale, projection, authorization scope và schema/revision đúng chưa?
Key factory có canonicalization để cùng semantics thực sự cùng key chưa?
Không gộp kết quả của các user/tenants khác quyền với nhau chứ?
Single-flight registry có dùng immutable keys/equals/hashCode đúng không?

BASIC CONCURRENCY TESTS
Test có cold key thực sự không, không phải cache warm từ test trước?
Có start barrier và source gate để tạo concurrent miss có thể tái lập không?
Có đo source loader starts ở đúng source boundary không?
Nếu cần chứng minh N−1 followers joined, có hook tại registry không?
Mọi futures có hoàn tất/exception với timeout và result assertions không?
Một loader failure có complete shared future exceptionally không?
In-flight registry có trở về 0 sau success, failure và cancellation không?
Có test một key và nhiều distinct keys riêng biệt không?
K1 đang block có cho K2 tiến hành nếu còn permit không?
Test có đo maxActive per key và maxActive global không?

CONCURRENCY LIMITS
Per-key limit P có không vượt trong mọi thời điểm của test không?
Group/source cap có độc lập với per-key limit không?
Source permits chỉ do leaders giữ, followers không giữ cả nguồn pool chứ?
Global cap có tính số JVM và HPA scale thay vì chỉ một instance không?
Queue có bounded size/wait time, reject/degrade phù hợp không?
Test có đủ pressure để chạm cap, không chỉ assert peak nhỏ tình cờ không?
Trong source exception/cancel, permit và gauge có được trả về không?
Hot key liên tục có làm starve keys khác trái policy không?

ERROR, TIMEOUT AND CANCELLATION
Source timeout có được phân biệt với confirmed NOT_FOUND không?
Negative cache có TTL/invalidation và không cache transient errors không?
Waiter timeout có deadline độc lập với leader không?
Cancel một follower có không vô tình cancel shared source cho mọi callers không?
Leader chết/cancel có đánh thức waiters hoặc cho takeover đúng protocol không?
Flight bị timeout/replaced có chặn old loader publish stale không?
Mọi deadline/await/gate trong test có timeout để không treo CI không?
Retry có bounded budget, không gây 100 source starts sau một lỗi không?

CAFFEINE AND SPRING CACHE
Caffeine Cache.get có được test trên provider/version đang triển khai không?
AsyncLoadingCache có test in-flight future, exceptions và cancellation không?
Blocking source call có được đặt trên executor/scheduler phù hợp không?
Spring @EnableCaching và @Cacheable(sync=true) có hoạt động qua proxy thật không?
Test có phát hiện self-invocation bypass advice không?
Có tránh kết hợp sync=true với unless không được hỗ trợ không?
Multiple CacheManagers có được chọn rõ, không hiểu nhầm CompositeCacheManager là L1/L2 không?
Single-flight/caching có được tách khỏi authorization check trên cache hit không?

REDIS AND DISTRIBUTED
Đã test multi-process thật, không chỉ nhiều beans trong một JVM chưa?
Có đo source loads toàn cluster chứ không chỉ local calls không?
Lease acquire có owner token random và TTL phù hợp chưa?
Release lock có compare-and-delete nguyên tử theo owner token không?
Old owner lease expired có không xóa lock của new owner không?
Có phân biệt owner token với monotonic fencing/source revision không?
Nếu Redis failover/restore, fence/epoch có bảo đảm không đi lùi trái policy không?
Cache publish có sourceVersion/generation validation nguyên tử không?
Read replica lag có không gây put result v42 dưới namespace v43 không?
Redis Cluster multi-key scripts có đúng slot và không tạo hot slot vô ý không?
Không dùng distributed lock như bằng chứng exactly-once trong mọi failure mode chứ?

INVALIDATION AND FRESHNESS
Đã dàn dựng loader v42 bị pause trước commit v43 rồi hoàn tất sau invalidation chưa?
Old generation không overwrite active pointer/value chứ?
Event duplicate/out-of-order có được reconcile theo revision không?
Stale-if-error chỉ áp cho family được business phê duyệt và chưa quá hard deadline chứ?
Permission/session/critical quota có không được stale ALLOW tùy tiện không?
Cache value có immutable DTO và consistent snapshot revision không?
Data source/replica route có đáp ứng minVersion/read-your-writes không?

OBSERVABILITY AND CAPACITY
Metrics leaderStarted, followerJoined, actualSourceLoads có đơn vị rõ chưa?
Có theo dõi max active per-key/per-group/global và source DB pool wait không?
Có đo follower wait duration, API p95/p99 và rejection/cancel rates không?
Raw key/PII/token có không bị đưa vào metrics labels hoặc tracing không?
Thử 1 triệu keys có làm cardinality/registry memory tăng vô hạn không?
Global source load có được kiểm soát cả khi Redis outage và rolling deploy không?
Load test có offered vs admitted vs completed, tránh coordinated omission không?
CI concurrency tests có cleanup trong finally, bounds và fake clock khi phù hợp không?
Đã so benchmark trước/sau và correctness/freshness chứ không chỉ source calls không?
Có canary, rollback, dashboard và runbook khi phát hiện hotspot chứ?
~~~

## 34. Kết luận

**Kiểm thử gộp tải và giới hạn đồng thời cho cùng khóa** không dừng ở việc kiểm tra một cache hit hay đếm một lần gọi repository sau hai request tuần tự. Một test đúng phải **tạo cạnh tranh thật**, giữ loader ở trạng thái đang chạy, xác nhận các followers cùng join flight, rồi kiểm tra **mọi kết quả, số source executions, peak concurrency, exception, timeout, cancellation và cleanup**.

Trong một JVM, Caffeine `Cache.get`, async loading hoặc Spring `@Cacheable(sync=true)` có thể giúp coalesce cùng key theo provider semantics; nhưng điều đó **không đồng nghĩa chỉ một load trên 12 JVM**. Với Redis distributed coordination, phải kiểm thử lease ownership, expire/takeover và **version/fencing** để chủ cũ không xóa lock mới hoặc ghi v42 lên v43. Khi hàng nghìn keys cùng miss, cần thêm **per-group/global bulkhead, bounded queues, deadline, source headroom và fairness** — single-flight theo từng key không thể tự bảo vệ nguồn toàn hệ.

Hãy đo **leader starts, follower joins, max in-flight per key/group/cluster, source QPS, waiter wait p99, rejected requests, stale publish và freshness violations** trên tải đại diện. Một thiết kế chỉ đạt yêu cầu khi nó vừa **giảm trùng lặp source loads**, vừa giữ đúng **scope/authorization/version và giới hạn tài nguyên**, kể cả trong lúc TTL đồng bộ, invalidation, Redis outage, source timeout hoặc rolling deployment.
