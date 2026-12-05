# Kết hợp single-flight với giới hạn số tác vụ tải nguồn

## 1. Vì sao một cơ chế chống dồn tải vẫn chưa đủ?

Khi cache miss, ứng dụng phải đọc dữ liệu từ database, gọi API bên ngoài hoặc thực hiện phép tính tốn tài nguyên. Nếu nhiều request đồng thời cần cùng một khóa chưa có trong cache, chúng có thể cùng lao đến nguồn dữ liệu. Đây là một dạng **cache stampede** (*thundering herd*) làm tăng độ trễ, cạn kết nối và khiến lỗi lan rộng.

**Single-flight** (*request coalescing*) giảm nạp trùng cho **cùng một khóa**: các request chia sẻ một công việc nạp đang chạy. Tuy nhiên, khi hàng nghìn **khóa khác nhau** đồng thời miss, vẫn có thể tồn tại hàng nghìn công việc nạp riêng biệt. Vì thế, single-flight nên đi cùng **giới hạn số tác vụ tải nguồn đồng thời** (*bounded concurrent loading*) và cơ chế chấp nhận/từ chối yêu cầu khi quá tải.

Bài này thuộc chương **Chống dồn tải** của module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Trọng tâm là phối hợp **gộp yêu cầu**, **giới hạn concurrency**, **deadline**, **backpressure** và **phục hồi an toàn**. Các ví dụ sử dụng Caffeine, Redis và Spring Cache.

Sau bài học, bạn cần:

1. Phân biệt mục tiêu của single-flight với semaphore, executor có giới hạn và rate limiting.
2. Thiết kế luồng cache miss có khả năng gộp request cùng khóa **trước** khi chiếm slot tải nguồn.
3. Xử lý chính xác waiter timeout, loader timeout, lỗi nạp và dọn trạng thái `inFlight`.
4. Nhận ra giới hạn cục bộ theo JVM khác với giới hạn tổng trên nhiều replica; hiểu vai trò và giới hạn của distributed lock.
5. Đo hiệu quả bằng tải thực đến nguồn, độ trễ đuôi, số loader đang hoạt động, tỷ lệ coalescing và số request bị từ chối.

## 2. Hai chiều bảo vệ: cùng khóa và khác khóa

Giả sử API nhận 1.000 request gần như cùng lúc.

**Tình huống A:** 800 request hỏi `product:SKU-42`, 200 request còn lại hỏi 200 khóa khác.

- Nếu mỗi request tự tải khi miss, có thể phát sinh tới 1.000 lần truy vấn nguồn.
- Nếu single-flight hoạt động trên một registry và toàn bộ 800 request cùng tham gia một flight cho `SKU-42`, nhóm này chỉ cần **một** loader. Nhưng 200 khóa khác vẫn có thể tạo **200 loader**.
- Nếu bổ sung giới hạn **20 loader đang thực thi**, tại một thời điểm chỉ tối đa 20 loader thuộc phạm vi giới hạn được phép gọi nguồn. Các request còn lại phải chờ một hàng đợi có giới hạn, dùng fallback hoặc bị từ chối theo chính sách.

**Tình huống B:** 1.000 request hỏi 1.000 khóa khác nhau.

Single-flight **không có yêu cầu trùng để gộp**, nên không làm giảm đáng kể số tác vụ. Bộ giới hạn đồng thời mới là tuyến bảo vệ chính trước nguy cơ mở quá nhiều kết nối nguồn.

**Tình huống C:** 1.000 request cùng hỏi `SKU-42` trong khi chỉ có 20 slot.

Nếu gộp đúng, **một flight chiếm một slot tải**, không phải 1.000 waiter chiếm 1.000 slot. Nếu chương trình bắt mỗi waiter xin slot trước khi kiểm tra `inFlight`, nó có thể từ chối 980 request dù chúng thực ra chỉ cần chờ một loader.

| Cơ chế | Giới hạn trực tiếp cái gì? | Không tự giải quyết |
| --- | --- | --- |
| **Single-flight** | Số công việc nạp **trùng cùng khóa** trong một phạm vi | Nhiều khóa khác nhau cùng miss |
| **Semaphore / max in-flight loads** | Số loader thực thi đồng thời | Tần suất yêu cầu theo thời gian hoặc tính đúng của dữ liệu |
| **Bounded executor / queue** | Số worker và lượng công việc đang xếp hàng | Gộp các yêu cầu cùng khóa nếu không có registry |
| **Rate limiting** | Số lượt được bắt đầu trong một khoảng thời gian | Số thao tác đồng thời nếu thời gian chạy biến động |
| **Circuit breaker** | Hạn chế gọi một nguồn đang lỗi | Vòng đời flight và TTL cache |
| **TTL / refresh / invalidation** | Tuổi và tính hợp lệ của giá trị cache | Thời gian chạy của loader, tổng số tải nguồn |

Hai câu hỏi vận hành cần trả lời độc lập: **"Bao nhiêu request được gộp?"** và **"Bao nhiêu công việc thật đang đè lên database/API?"**

## 3. Mô hình kiến trúc kết hợp

Một luồng tham khảo:

```mermaid
flowchart TD
    A["Request cần dữ liệu K"] --> B{"Cache hit hợp lệ?"}
    B -->|Có| H["Trả cache hit"]
    B -->|Không| C{"inFlight đã có K?"}
    C -->|Có| W["Tham gia future đang tải; chờ theo deadline riêng"]
    C -->|Không| D["Đăng ký owner duy nhất cho K"]
    D --> E{"Có slot loader và queue hợp lệ?"}
    E -->|Không| O["Hoàn tất flight bằng overload/fallback"]
    E -->|Có| F["Thực hiện tải nguồn có timeout"]
    F --> G{"Kết quả còn hợp lệ và được phép publish?"}
    G -->|Có| P["Lưu cache có kiểm soát; hoàn tất flight"]
    G -->|Không| Q["Bỏ kết quả cũ hoặc trả lỗi phù hợp"]
    O --> X["Dọn entry inFlight nếu vẫn là owner"]
    P --> X
    Q --> X
    W --> R["Trả kết quả hoặc timeout riêng"]
    X --> R
```

Sơ đồ thể hiện **các bước logic**, không quy định một thứ tự khóa duy nhất cho mọi implementation. Mỗi thao tác tải sẽ gắn với một khóa chuẩn hóa, một định danh flight và ngân sách thời gian. Cần bảo vệ điểm chuyển tiếp **kiểm tra chưa có flight → đăng ký owner** để hai request không cùng trở thành owner.

### 3.1. Phân biệt owner, flight và waiter

- **Owner:** bên khởi tạo loader cho một khóa và chịu trách nhiệm giải phóng tài nguyên.
- **Flight:** đối tượng biểu diễn kết quả của lần tải, thường là một `Future`/`CompletableFuture`.
- **Waiter:** request đang chờ flight. Mỗi waiter có deadline riêng và có thể rời đi trước khi loader kết thúc.
- **Registry:** bản đồ `inFlight[cacheKey] → flight`, tồn tại trong phạm vi một instance hoặc một coordinator.

Trong cache cục bộ, registry thường là một `ConcurrentHashMap`. Trong nhiều ứng dụng chạy trên nhiều máy, các registry riêng biệt **không biết nhau** trừ khi có cơ chế phối hợp bên ngoài.

### 3.2. Khóa gộp phải biểu diễn đúng dữ liệu

Không nên gộp mọi request theo mỗi `productId` nếu kết quả còn phụ thuộc:

- Tenant, quyền truy cập, loại tài khoản hoặc vùng địa lý;
- Ngôn ngữ, đơn vị tiền tệ, filter, page size;
- Phiên bản schema, generation hay snapshot;
- Quy tắc hiển thị khác nhau theo người dùng.

Ví dụ `product:SKU-42:locale=vi-VN:tenant=A` và `product:SKU-42:locale=en-US:tenant=B` không nhất thiết là cùng nội dung. **Single-flight dùng cùng tiêu chuẩn phân biệt khóa với cache thật**; khóa sai có thể làm rò rỉ hoặc trả nhầm dữ liệu, không chỉ là lỗi hiệu năng.

## 4. Admission: gộp trước, xin slot sau

Một thuật toán khái niệm:

```text
get(K, requestDeadline):
    if cache contains a valid entry:
        return HIT

    if inFlight contains a valid flight for K:
        return awaitWithOwnDeadline(existingFlight, requestDeadline)

    candidate = newFlight(K)
    winner = putIfAbsent(inFlight, K, candidate)
    if winner exists:
        return awaitWithOwnDeadline(winner, requestDeadline)

    // Chỉ owner mới đi qua chính sách admission
    if cannotAcquireLoaderCapacityWithinBound():
        finish(candidate, OVERLOADED)
        remove(inFlight, K, candidate)
        return OVERLOADED

    launchBoundedSourceLoad(candidate)
    onCompletionOrDeadline(candidate):
        if successful and version/generation permits:
            publishCacheResultWithRequiredAtomicity()
        completeSharedFlightOnce()
        remove(inFlight, K, candidate)
        releaseLoaderCapacityOnlyWhenWorkActuallyExits()

    return awaitWithOwnDeadline(candidate, requestDeadline)
```

Điểm quan trọng:

1. **Kiểm tra cache trước:** request hit không chiếm slot tải nguồn.
2. **Gộp theo khóa:** các waiter của cùng flight không phải xin slot riêng.
3. **Đăng ký owner nguyên tử:** chỉ một candidate được cài vào registry.
4. **Admission có giới hạn:** nếu đầy, chủ động trả overload hoặc xếp hàng hữu hạn; tránh tích lũy số thread không giới hạn.
5. **Cleanup so sánh định danh flight:** callback cũ không xóa nhầm flight mới.
6. **Nguồn thực phải có timeout:** flight timeout logic không đồng nghĩa truy vấn bên dưới đã dừng.
7. **Publish phải xét tính đúng:** loader hoàn thành muộn sau invalidation không được ghi đè bản mới.

Đây là mã giả về thiết kế, không phải cú pháp API chạy trực tiếp. Khi triển khai thật, thời điểm đăng ký callback, cấp permit, hoàn tất future và xóa registry cần được đồng bộ để tránh race.

## 5. Ví dụ số: vì sao giới hạn số loader có tác dụng?

Giả sử nguồn dữ liệu xử lý trung bình **100 ms cho một lần tải**, ta dành tối đa **20 loader chạy đồng thời** cho lớp cache.

```text
Giới hạn loader đồng thời: C = 20
Thời gian nguồn trung bình: L = 0,1 s

Ước lượng công suất lý tưởng theo Little's law:
  throughput ≈ C / L = 20 / 0,1 = 200 lần tải/giây
```

Đây **chỉ là ước lượng** ở trạng thái ổn định, khi nguồn không tăng thời gian phục vụ do quá tải và không tính queue wait/retry. Nếu thời gian tải tăng lên 500 ms dưới áp lực, công suất xấp xỉ chỉ còn `20 / 0,5 = 40` lượt tải/giây. Nếu có 1.000 khóa mới miss mỗi giây mà không có hit hay yêu cầu gộp, hệ thống **không thể** giải quyết hết chỉ bằng cách để tất cả chờ trong RAM. Nó cần từ chối bớt, áp dụng backpressure, giảm nhu cầu hoặc mở rộng nguồn theo công suất thực.

Lưu ý giới hạn **20 loader**, không phải giới hạn **20 HTTP request**. Một flight có thể phục vụ hàng trăm waiter, nên số request đang chờ có thể lớn hơn 20 rất nhiều. Phải có giới hạn và deadline cho waiter/hàng đợi riêng.

### Concurrency limit khác rate limit

Giới hạn đồng thời kiểm soát số tác vụ **đang chạy ngay lúc này**. Rate limit kiểm soát số lượt **được khởi chạy theo thời gian**. Nếu loader nhanh, 20 slot vẫn có thể khởi động hàng nghìn lượt/giây; nếu nguồn có quota `100 request/s`, cần **rate limiter** bổ sung. Ngược lại, một rate limiter cho phép `100 request/s` không ngăn 100 request chạy 30 giây và tích lũy hàng nghìn tác vụ đang hoạt động. Nhiều hệ thống cần **cả hai**.

## 6. Java: single-flight cục bộ với semaphore giới hạn nguồn

Đoạn Java dưới đây minh họa cơ chế điều phối **trong một JVM**. Nó trả một future riêng cho từng waiter; các request cùng khóa chia sẻ future tải nguồn gốc. Chỉ owner của khóa mới cố chiếm permit.

```java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

final class BoundedSingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();
    private final Semaphore sourceSlots;
    private final Executor boundedExecutor;
    private final Function<K, V> sourceLoader;

    BoundedSingleFlight(int maxConcurrentLoads,
                        Executor boundedExecutor,
                        Function<K, V> sourceLoader) {
        this.sourceSlots = new Semaphore(maxConcurrentLoads);
        this.boundedExecutor = boundedExecutor;
        this.sourceLoader = sourceLoader;
    }

    CompletableFuture<V> load(K key, Duration waiterTimeout) {
        CompletableFuture<V> shared = inFlight.get(key);

        if (shared == null) {
            CompletableFuture<V> candidate = new CompletableFuture<>();
            CompletableFuture<V> existing = inFlight.putIfAbsent(key, candidate);

            if (existing != null) {
                shared = existing;
            } else {
                shared = candidate; // Chỉ nhánh này được làm owner.

                // Cài callback SAU khi candidate đã xuất hiện trong map.
                candidate.whenComplete((v, error) ->
                    inFlight.remove(key, candidate));

                if (!sourceSlots.tryAcquire()) {
                    candidate.completeExceptionally(
                        new RejectedExecutionException("Source load capacity full"));
                } else {
                    try {
                        boundedExecutor.execute(() -> {
                            try {
                                V loaded = sourceLoader.apply(key);
                                candidate.complete(loaded);
                            } catch (Throwable failure) {
                                candidate.completeExceptionally(failure);
                            } finally {
                                // Chỉ owner thực sự chạy mới trả permit.
                                sourceSlots.release();
                            }
                        });
                    } catch (RuntimeException submitFailure) {
                        // Chưa có loader chạy: trả permit và báo lỗi flight.
                        sourceSlots.release();
                        candidate.completeExceptionally(submitFailure);
                    }
                }
            }
        }

        // Tạo future riêng: timeout của waiter không hủy shared.
        CompletableFuture<V> waiterView =
            shared.thenApply(Function.identity());
        return waiterView.orTimeout(
            waiterTimeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

**Ý nghĩa của ví dụ:**

- `putIfAbsent` tạo một owner theo khóa trong phạm vi map, không để mọi request cùng xin permit.
- `tryAcquire` là admission **không chờ**: khi hết slot, flight trả overload; các request muốn chờ slot phải dùng một hàng đợi hoặc `tryAcquire(timeout)` với **giới hạn rõ ràng**.
- `whenComplete` dọn `inFlight` ở cả trường hợp tải thành công, thất bại và bị từ chối. `remove(key, candidate)` chỉ xóa nếu entry chưa bị thay bằng flight mới.
- `thenApply` tạo future riêng cho waiter. Gắn `orTimeout` lên `waiterView` không thay đổi future `shared`, nên waiter hết deadline không phá công việc của những người khác.
- Permit được trả trong `finally` của loader đang thực thi; không trả chỉ vì một waiter timeout.

**Các phần cố ý chưa có trong ví dụ:**

1. `sourceLoader.apply` cần timeout thực tại database/HTTP driver. Nếu nó treo mãi, permit vẫn bị giữ và `shared` không kết thúc; cần chính sách owner deadline/abort có kiểm soát.
2. Executor **phải được cấu hình hữu hạn** về worker và queue. Một executor hàng đợi vô hạn vẫn có thể giữ các tác vụ đã được đăng ký, dù semaphore chặn số owner được nhận.
3. Ví dụ chưa đọc/ghi cache. Trong cache-aside, hãy kiểm tra cache trước khi gọi `load` và chỉ publish kết quả khi version/generation còn hợp lệ. Đồng bộ hóa thao tác publish với invalidation theo yêu cầu.
4. Không có retry/backoff, cancellation của loader, eviction metadata hoặc hạn mức tenant. Phải thiết kế thêm theo nhu cầu.
5. Một map local **không** gộp tải xuyên nhiều JVM. Số permit ở đây chỉ áp dụng trong JVM chứa nó.
6. Với `waiterTimeout` bằng 0 hoặc âm, cần chuẩn hóa/kiểm tra theo hợp đồng API; với timeout cực lớn cần tránh tràn số khi chuyển đơn vị.

Ví dụ tập trung vào **tách hai chiều kiểm soát**. Không xem đây là implementation production hoàn chỉnh nếu chưa kiểm thử và bổ sung deadline, cache validity, resource cleanup và giám sát.

### Một lỗi cleanup tinh vi: flight hoàn thành trước khi được đăng ký

Đừng bắt đầu loader ngay trong hàm tạo `computeIfAbsent` rồi gắn cleanup mà giả định mục đã có trong map. Nếu loader hoàn thành cực nhanh **trước lúc ánh xạ được đưa vào map**, callback cleanup có thể chạy khi chưa có entry, rồi bản đồ giữ lại một completed future. Ví dụ trên dùng `putIfAbsent` trước khi gắn callback và bắt đầu loader, nên tránh đường race ấy.

Ngoài ra, không dùng `inFlight.remove(key)` trong callback cũ. Nếu flight F1 bị timeout, F2 mới đã thay thế F1, callback muộn của F1 không được xóa F2.

## 7. Bounded executor và hàng đợi: không để overload biến thành chờ vô hạn

Một `ThreadPoolExecutor` có số worker cố định nhưng queue không giới hạn vẫn có thể giữ hàng chục nghìn công việc:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor loaderExecutor = new ThreadPoolExecutor(
    20, 20,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(40),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Trong cấu hình minh họa, tối đa 20 worker chạy và queue có sức chứa 40 tác vụ chờ của executor. `AbortPolicy` từ chối khi không thể nhận thêm. Nhưng **không nên mặc định** cho rằng cùng số `20` ở semaphore và executor luôn tạo hàng đợi hữu ích: nếu owner giữ permit **trước** khi submit, tối đa 20 owner có permit, nên queue 40 có thể không được dùng trong luồng này. Đó là một thiết kế có chủ ý nếu chọn **reject sớm**, nhưng không phải thiết kế có hàng đợi chờ slot.

Nếu muốn queue load hữu hạn, có thể dùng một **scheduler/admission queue riêng**:

```text
maxRunningLoads = 20
maxQueuedDistinctFlights = 40

onNewFlight:
    if running < 20:
        start loader
    else if queued < 40 and request has remaining budget:
        enqueue flight (chưa mở kết nối nguồn)
    else:
        reject/serve acceptable stale fallback

when loader exits:
    release running slot
    promote next valid queued flight
```

Queue riêng cần dọn flight timeout/cancel, tránh giữ công việc không còn waiter và không chạy flight đã bị invalidation hoặc thay thế. Đồng thời, **queue wait là một phần của deadline tổng**: request đã chờ 250 ms trong hàng đợi không nên tiếp tục nhận thêm toàn bộ ngân sách 300 ms ở bước gọi nguồn.

### Chọn kích thước queue

| Queue quá dài | Queue quá ngắn |
| --- | --- |
| Tăng memory, độ trễ và số request đã hết deadline trước khi bắt đầu | Có thể từ chối nhiều request trong lúc nguồn chỉ bận tạm thời |
| Giấu tình trạng thiếu công suất thực | Buộc client/backoff hoặc fallback sớm hơn |
| Dễ tạo retry burst khi nhiều waiter cùng timeout | Cần chính sách ưu tiên và trải nghiệm overload rõ ràng |

Không có kích thước chuẩn. Hãy chọn theo **ngân sách độ trễ**, thời gian tải p95/p99, khả năng nguồn xử lý và tải đỉnh, rồi thử nghiệm.

## 8. Deadline, hủy yêu cầu và vòng đời flight

Mỗi waiter có deadline riêng:

```text
remainingWait = requestDeadline - monotonicNow()
if remainingWait <= 0:
    return TIMEOUT
await ownViewOfSharedFlight for min(remainingWait, waitStageLimit)
```

Một waiter hết thời gian chờ **không nên** gọi `cancel()` lên future nguồn dùng chung nếu còn request khác đang chờ. Tác vụ tải nguồn phải có **owner deadline** và timeout tại client/driver riêng; việc một `CompletableFuture` hoàn tất bằng lỗi timeout không bảo đảm thread/socket/JDBC query đã dừng.

### Những trạng thái cần dọn

```mermaid
stateDiagram-v2
    [*] --> REGISTERED: Owner đăng ký flight
    REGISTERED --> QUEUED: Chờ slot có giới hạn
    REGISTERED --> RUNNING: Có slot
    QUEUED --> RUNNING: Đến lượt và còn hợp lệ
    QUEUED --> REJECTED: Quá deadline hoặc quá tải
    RUNNING --> SUCCEEDED: Nguồn trả giá trị hợp lệ
    RUNNING --> FAILED: Nguồn lỗi
    RUNNING --> TIMED_OUT: Vượt owner deadline
    RUNNING --> CANCELLED: Chủ động hủy owner
    SUCCEEDED --> CLEANED: Dọn registry
    FAILED --> CLEANED: Dọn registry
    REJECTED --> CLEANED: Dọn registry
    TIMED_OUT --> CLEANED: Dọn registry
    CANCELLED --> CLEANED: Dọn registry
    CLEANED --> [*]
```

Một flight có thể được đánh dấu `TIMED_OUT` và bị gỡ khỏi registry, trong khi tác vụ nguồn **vẫn đang chạy thật**. Nếu hệ thống trả permit ngay lúc timeout logic rồi mở loader mới, số kết nối thực đang dùng có thể vượt giới hạn. Chỉ trả permit khi worker đã thoát/nguồn được xác nhận giải phóng; đồng thời cân nhắc giới hạn riêng cho kết nối ở pool nguồn.

### Nếu waiter cuối cùng rời đi?

Có thể **tiếp tục loader** để làm ấm cache cho request sau, hoặc **cố hủy** khi không còn ai cần. Cả hai đều có đánh đổi. Nếu dùng reference count, việc waiter mới tham gia và waiter cũ rời đi phải được điều phối để không hủy nhầm flight vừa có người chờ mới.

Không cache kết quả `TIMEOUT`, `REJECTED` hay `CANCELLED` dưới dạng "đối tượng không tồn tại". **Negative caching** chỉ phù hợp khi nguồn thực sự xác nhận không có dữ liệu, với chính sách TTL riêng.

## 9. Late completion và rủi ro ghi đè dữ liệu mới

Giả sử flight `F1` tải sản phẩm version 21 nhưng bị chậm; Writer cập nhật nguồn thành version 22 và invalidate cache. Flight `F2` mới tải bản 22, sau đó F1 mới hoàn thành:

```mermaid
sequenceDiagram
    participant F1 as Loader F1
    participant DB as Database
    participant W as Writer
    participant C as Cache/Registry
    participant F2 as Loader F2
    F1->>DB: SELECT K (bản V21, chậm)
    DB-->>F1: V21
    Note over F1: Tạm dừng trước publish
    W->>DB: COMMIT V22
    W->>C: INVALIDATE K, tăng generation
    F2->>DB: SELECT K
    DB-->>F2: V22
    F2->>C: PUT K = V22
    F1->>C: PUT K = V21 đến muộn
    Note over C: Phải từ chối V21 hoặc bảo đảm không lùi version
```

**Single-flight chỉ gộp một số loader; giới hạn đồng thời chỉ chặn quá nhiều loader chạy cùng lúc. Không cơ chế nào tự bảo đảm phiên bản dữ liệu đúng.**

Khi kết quả đến muộn, nên kiểm tra:

1. Flight còn là owner hợp lệ của khóa/generation này không?
2. Kết quả có version nguồn đáp ứng watermark tối thiểu không?
3. Cache đã chứa version mới hơn chưa?
4. Thao tác kiểm tra và ghi có **nguyên tử với invalidation** trong phạm vi cần bảo vệ không?

Một thiết kế có thể dùng `generation(K)` tăng sau invalidation hoặc version monotonic từ database. Nếu kiểm tra ở một lệnh rồi ghi cache ở lệnh khác, invalidation có thể chen vào giữa (*time-of-check to time-of-use*). Khi cần mạnh, phải dùng đồng bộ/compare-and-set nguyên tử cùng phạm vi.

TTL không giải quyết hoàn toàn stale fill: một giá trị cũ đến muộn có thể bắt đầu TTL mới ngay sau khi đã invalidate. Nếu sử dụng stale fallback, phải có **giới hạn tuổi dữ liệu** tương thích nghiệp vụ và tuyệt đối không bỏ qua quyền truy cập/tính tiền chỉ để giữ hit rate.

## 10. Caffeine: coalescing theo khóa và giới hạn tải ngoài cache

Caffeine là cache trong JVM. `LoadingCache` hoặc `AsyncLoadingCache` có cơ chế nạp theo khóa, nhưng giới hạn toàn bộ số công việc gọi nguồn vẫn cần xem xét.

Ví dụ minh họa với một executor hữu hạn:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor sourcePool = new ThreadPoolExecutor(
    12, 12, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(24),
    new ThreadPoolExecutor.AbortPolicy()
);

AsyncLoadingCache<String, ProductDto> productCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .buildAsync((String sku, java.util.concurrent.Executor ignored) ->
            CompletableFuture.supplyAsync(
                () -> repository.fetchProductWithQueryTimeout(sku),
                sourcePool)
        );

CompletableFuture<ProductDto> shared = productCache.get("SKU-42");
```

Các kiểu `ProductDto`, `repository` và `fetchProductWithQueryTimeout` được giả định là thành phần của ứng dụng; đoạn mã cần đặt trong lớp/phương thức thích hợp và xử lý đóng pool khi shutdown.

- Caffeine có thể phối hợp việc nạp cho **cùng khóa trong cùng cache instance**; `sourcePool` giới hạn số tác vụ thực sự chạy và queue chờ của loader Java.
- Đây là **một lựa chọn dùng bounded executor**, không phải lời khẳng định các yêu cầu được nhận vào cache đều chờ an toàn. Khi pool từ chối, cần xử lý kết quả lỗi/thử lại phù hợp và kiểm tra cách phiên bản Caffeine đang dùng phản ánh lỗi của loader.
- Nên đặt timeout cho truy vấn database/HTTP bên trong loader. `expireAfterWrite` hoặc `refreshAfterWrite` điều khiển vòng đời mục đã nạp/refresh, không giới hạn thời gian I/O theo mặc định.
- Không áp timeout/hủy theo deadline một waiter lên **future chung** do cache trả ra nếu còn waiter khác. Tạo future phụ thuộc riêng cho từng request và kiểm tra hành vi với API đang dùng.
- Nếu dùng `refreshAfterWrite`, refresh có thể tạo tải nguồn nền. Phải tính cả tải refresh trong hạn mức; không mặc định chỉ cache miss mới gọi database.

Caffeine không đồng bộ các loader giữa nhiều replica. Nếu 8 pod cùng có một Caffeine cache, mỗi pod có thể tạo flight riêng cho `SKU-42`.

## 11. Spring Cache: `@Cacheable(sync = true)` chỉ giải quyết một phần

```java
@Cacheable(cacheNames = "products", key = "#sku", sync = true)
public ProductDto findProduct(String sku) {
    return repository.fetchProductWithQueryTimeout(sku);
}
```

`sync = true` là yêu cầu/gợi ý để provider đồng bộ nhiều lần tải **cùng khóa** khi hỗ trợ. Nó **không** phải:

- Một semaphore giới hạn tất cả khóa đang miss;
- Rate limiter cho database hoặc HTTP downstream;
- Timeout mặc định cho tác vụ nguồn;
- Khóa phân tán trên mọi JVM;
- Cơ chế đảm bảo nhất quán với commit/invalidation;
- Cơ chế xử lý queue/backpressure tổng quát.

Nếu backend là Caffeine trong JVM, phải thiết kế giới hạn thực thi trong service/repository hoặc executor nguồn. Nếu backend là Redis dùng chung, các instance vẫn có thể cùng miss Redis và cùng gọi phương thức Spring; `sync = true` không nên được mặc định là một single-flight phân tán trên cả cụm. Hãy kiểm tra hợp đồng `CacheManager` và provider trong cấu hình thực tế.

**Vị trí đặt bộ giới hạn:** nếu các lời gọi nguồn không chỉ đến từ cache miss mà còn từ các API khác, một semaphore trong **adapter truy cập nguồn** có thể bảo vệ tài nguyên tốt hơn một semaphore chỉ gắn ở đường `@Cacheable`. Nhưng cần tránh khóa nhiều lần theo cấu trúc gọi lồng nhau và tránh giữ permit qua những đoạn không thật sự dùng nguồn.

## 12. Redis: điều phối nhiều instance không chỉ là khóa phân tán

Khi nhiều ứng dụng cùng dùng Redis L2, single-flight cục bộ không gộp các lần miss giữa các pod. Một phương án là dùng **distributed lock** theo khóa:

```redis
# Ví dụ minh họa: owner tạo token duy nhất cho mỗi lần lock
SET lock:product:SKU-42 unique-token-123 NX PX 3000
```

Nếu nhận `OK`, instance giữ lock tạm thời và có thể trở thành loader. Instance khác nên kiểm tra cache lại, chờ có giới hạn và backoff có jitter; không poll Redis với tần suất không giới hạn.

Thả lock cần kiểm tra token và xóa **nguyên tử**:

```lua
-- KEYS[1] = lock key; ARGV[1] = token của owner
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

**Đặc biệt lưu ý:**

1. Lock theo khóa giúp giảm nạp trùng `K` giữa các instance, **không giới hạn** tổng số loader cho `K1..K10000`. Cần thêm hạn mức nguồn ở phạm vi mong muốn.
2. Lock TTL hết hạn không có nghĩa công việc của owner cũ đã dừng. Owner cũ có thể hoàn thành muộn và ghi đè dữ liệu mới sau khi owner khác đã nhận lock.
3. Token ngẫu nhiên để unlock **không phải fencing token tăng đơn điệu**. Khi tính đúng đắn đòi hỏi, dùng version/fence tại điểm ghi.
4. Độ tin cậy của phối hợp tùy cách Redis được triển khai, failover, network partition và chính sách nhận lỗi; không suy rằng lệnh khóa một mình đem lại bảo đảm nhất quán mạnh với database.
5. Chờ lock và tải dữ liệu đều cần deadline. Khi lock owner lỗi, một request khác có thể được phép thử lại sau khi lease hết hạn, nhưng phải tuân thủ giới hạn tải.

### Hạn mức toàn cụm khác hạn mức trên từng pod

Nếu có 8 pod và mỗi pod cho tối đa 20 loader, giới hạn tổng theo cấu hình cục bộ có thể lên tới **160 công việc nguồn** cùng chạy, chưa kể các nguồn tải khác. Nếu database chỉ chịu được 60 truy vấn đồng thời, cần **đặt hạn mức toàn cụm** hoặc chia ngân sách giữa các pod và các dịch vụ.

Một cách đơn giản khi quy mô pod ổn định là phân bổ quota cục bộ bảo thủ. Với auto-scaling hoặc nhiều service cùng dùng nguồn, cân nhắc một cơ chế giới hạn phân tán có lease, deadline, phục hồi worker chết và thống kê số slot; đây là một bài toán khó hơn distributed lock theo khóa. **Không giải quyết quota toàn cụm bằng một biến đếm Redis với `INCR` rồi bỏ qua việc release khi owner crash.** Cần định nghĩa thời hạn sở hữu, identity, cleanup, sai lệch sau failover và tác động khi Redis không truy cập được.

## 13. Xếp ưu tiên và công bằng khi nhiều khóa cùng miss

Một bộ giới hạn chung có thể làm một tenant hoặc một nhóm khóa "nóng" chiếm hết slot. Khi thiết kế capacity:

- Phân lớp workload theo ưu tiên nghiệp vụ, ví dụ truy vấn giao dịch quan trọng và truy vấn báo cáo có thể có ngân sách khác nhau.
- Đặt hạn mức theo tenant/endpoint khi cần tránh một khách hàng chiếm hết công suất.
- Cân nhắc queue có fairness, nhưng tránh làm chậm tất cả chỉ vì một nhóm có nhiều tác vụ chậm.
- Với khóa có nhiều waiter, có thể ưu tiên flight đó nếu việc phục vụ một flight giải phóng nhiều request; cần tránh bỏ đói khóa ít phổ biến.
- Giới hạn **tổng** và **từng nhóm** phải nhất quán để không cộng dồn quá khả năng thực của nguồn.

Đừng gộp các khóa có giá trị khác nhau chỉ để tăng coalescing. Tính đúng đắn của key và ranh giới tenant luôn đi trước mục tiêu giảm số loader.

## 14. Quá tải thì làm gì thay vì mở thêm loader?

| Lựa chọn | Khi nào phù hợp | Điều kiện an toàn |
| --- | --- | --- |
| **Join flight hiện có** | Cùng khóa và flight còn hợp lệ | Waiter có deadline riêng, không làm hỏng owner |
| **Chờ queue hữu hạn** | Còn ngân sách thời gian và nguồn sẽ sớm rảnh | Queue giới hạn kích thước + thời gian |
| **Trả stale có giới hạn** | Nghiệp vụ cho phép độ cũ nhất định | Biết tuổi dữ liệu, không bỏ qua quyền/tính tiền |
| **Trả lỗi overload/timeout** | Không đủ slot hoặc hết deadline | Client dùng retry backoff + jitter, không retry tức thì hàng loạt |
| **Dùng fallback suy giảm chức năng** | Có thể trả dữ liệu tối giản hoặc kết quả mặc định | Fallback không tạo thông tin sai ảnh hưởng giao dịch |
| **Pre-warm có quota** | Dự đoán khóa hot sau deploy/invalidation | Phải chia sẻ ngân sách với traffic trực tiếp |
| **Circuit breaker** | Nguồn chậm/lỗi lặp lại | Half-open/probe có giới hạn, không tràn tải khi phục hồi |

Tránh **bypass cache ồ ạt** khi thiếu slot: nếu mỗi request bị từ chối lại gọi thẳng database, bộ giới hạn ở đường cache bị vô hiệu hóa về mặt tải. Mọi đường tải cùng một nguồn nên đi qua chính sách capacity phù hợp.

TTL jitter, proactive refresh hoặc stale-while-revalidate có thể giảm xác suất nhiều khóa hết hạn cùng lúc, nhưng refresh nền cũng cần **được tính vào ngân sách loader**; nếu không, việc ẩn độ trễ khỏi người dùng có thể chuyển vấn đề sang một đợt tải nguồn nền.

## 15. Đo lường và chọn hạn mức bằng dữ liệu

Chỉ số cần phân biệt **request**, **flight**, **loader thật** và **lần gọi nguồn**:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `cache_hit_rate` / `miss_rate` | Số yêu cầu trả từ cache và số yêu cầu cần nạp |
| `singleflight_join_total` | Số waiter tham gia flight đã tồn tại |
| `singleflight_owner_total` | Số flight mới được tạo theo khóa |
| `source_load_started_total` | Số công việc thật gọi database/API |
| `source_load_inflight` / `max_observed` | Số loader đồng thời và đỉnh tải |
| `source_load_queue_depth` / `queue_wait_ms` | Mức chờ và áp lực queue |
| `loader_admission_rejected_total` | Số loader bị từ chối khi hết capacity |
| `waiter_timeout_total` / `loader_timeout_total` | Phân biệt người gọi hết hạn với nguồn hết hạn |
| `loader_late_result_discarded_total` | Số kết quả đến muộn bị từ chối |
| `db_connections_active` / `source_qps` | Nguồn thật chịu bao nhiêu tải |
| p50/p95/p99 của `source_load_duration` và `api_latency` | Hiệu quả dưới tải đỉnh, không chỉ trung bình |
| `cache_stale_read_total` / `version_regression_total` | Dữ liệu có bị cũ hoặc bị ghi lùi version không? |

Các tên metric chỉ là **gợi ý đặt tên**, không phải thuộc tính có sẵn của Caffeine/Redis/Spring Cache. Tránh đưa từng `cacheKey` vào label metric: cardinality lớn gây tải cho hệ thống quan sát.

### Tính tỷ lệ coalescing cho đúng

Ví dụ trong một khoảng đo:

```text
cache misses             = 10.000 request
single-flight new owners = 2.000 flight
single-flight joins      = 8.000 waiter
actual source calls      = 1.700 (một số flight bị từ chối hoặc timeout trước khi chạy)

Chỉ số tham khảo:
  joins_per_new_flight = 8.000 / 2.000 = 4
  source_calls_per_miss = 1.700 / 10.000 = 0,17
```

Đây là **số liệu giả định**; không phải benchmark. Đừng gọi `83%` là "tỷ lệ tiết kiệm thành công" chỉ từ chênh lệch số miss và lượt gọi nguồn: một số request có thể **bị từ chối** thay vì được phục vụ. Muốn đánh giá chính xác, cần đo cùng lúc **số request thành công, timeout, fallback, độ trễ, mức độ mới của giá trị** và tải nguồn.

### Điều chỉnh limit theo thử nghiệm tải

1. Chạy thử khi cache ấm với tỷ lệ hit gần vận hành bình thường.
2. Chạy cold-cache với nhiều request cùng một khóa hot: xác minh chỉ một owner và nhiều waiter được phục vụ.
3. Chạy cold-cache với nhiều khóa độc lập: xác minh `source_load_inflight` không vượt ngưỡng.
4. Tăng số instance: kiểm tra quota toàn cụm thực tế, không chỉ từng JVM.
5. Làm nguồn chậm dần: kiểm tra queue wait, timeout, fallback, connection pool và công suất.
6. Kiểm tra nguồn hồi phục sau lỗi: bảo đảm không có retry herd.
7. Chọn hạn mức dựa trên **p95/p99 latency**, sử dụng kết nối, lỗi và throughput nguồn, không chỉ CPU trung bình.

## 16. Kiểm thử đồng thời có thể tái tạo

Nên dùng latch/barrier hoặc fake loader điều khiển được thời điểm hoàn tất; không chỉ dựa vào `Thread.sleep`. Các trường hợp:

### 16.1. Cùng khóa: chỉ một loader

```text
Khởi tạo 100 request đồng thời cho K.
Giữ loader K chưa trả bằng latch.

Assert:
  số owner cho K = 1;
  số lần tải nguồn cho K = 1;
  99 request còn lại join cùng flight;
  số permit đã chiếm = 1.

Thả latch.
Assert mọi waiter còn deadline nhận cùng kết quả hợp lệ.
```

### 16.2. Khác khóa: không vượt giới hạn

```text
Đặt maxConcurrentLoads = 5.
Tạo đồng thời 100 request cho 100 khóa khác nhau.
Mỗi loader đang chạy phải chờ latch.

Assert:
  tối đa 5 loader thực sự chạy tại một thời điểm;
  các request còn lại bị reject hoặc vào bounded queue đúng chính sách;
  không có 100 kết nối nguồn được mở.
```

### 16.3. Waiter timeout không hủy flight dùng chung

```text
A và B cùng chờ flight F1.
A timeout ở 100 ms; B có deadline 1 giây.
Loader hoàn thành tại 300 ms.

Assert:
  A trả timeout;
  B vẫn nhận kết quả;
  F1 không bị hủy chỉ vì A hết thời gian chờ;
  permit được trả khi loader kết thúc.
```

### 16.4. Owner thất bại hoặc bị treo

```text
Loader K lỗi ngay, sau đó một loader khác cho K được tạo.
Loader K2 bị chặn quá deadline nguồn.

Assert:
  inFlight[K] của lượt lỗi không bị giữ mãi;
  flight K2 kết thúc logic đúng trạng thái timeout;
  cố dừng I/O thực và không giải phóng permit trước khi worker thoát;
  hệ thống không phát sinh số loader thực vượt limit khi retry.
```

### 16.5. Cleanup đến muộn không xóa flight mới

```text
F1 cho K kết thúc logic, registry bỏ F1.
Request mới tạo F2 cho K.
Callback cleanup của F1 chạy trễ.

Assert:
  inFlight[K] vẫn là F2;
  không tạo thêm F3 vì F1 xóa nhầm F2.
```

### 16.6. Invalidation khi loader đang chạy

```text
F1 đọc V21 nhưng dừng trước lúc put cache.
Writer commit V22 và invalidate K.
F2 nạp V22 và publish.
F1 tiếp tục hoàn thành muộn.

Assert:
  cache không lùi từ V22 về V21;
  version/generation đã ngăn stale fill;
  số late-result discarded được ghi nhận.
```

### 16.7. Tải nhiều replica và Redis lock

- Mỗi pod có registry riêng: kiểm tra đã dùng cơ chế điều phối đa instance hay chấp nhận nạp trùng.
- Lock Redis hết hạn: owner cũ không được xóa lock owner mới, cũng không được publish dữ liệu cũ nếu yêu cầu version bảo vệ.
- Cụm tăng từ 4 lên 8 pod: tổng loader không bất ngờ vượt ngân sách toàn cụm.
- Redis hoặc database lỗi: các flight đang chờ phải có deadline và đường cleanup; không giữ kết nối/lock vô hạn.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Chỉ triển khai single-flight | Vẫn có hàng nghìn loader vì hàng nghìn khóa độc lập | Bổ sung limit đồng thời và queue bounded |
| Xin semaphore trước khi kiểm tra flight | Cùng một khóa chiếm nhiều permit, làm từ chối waiter vô ích | Gộp theo khóa trước, chỉ owner xin slot |
| Đặt queue vô hạn | Dồn backlog, request hết deadline nhưng loader vẫn chờ | Queue hữu hạn, backpressure và hủy công việc chờ hết hạn |
| Gắn timeout request lên shared future | Một waiter timeout làm lỗi tất cả waiter khác | Tạo future riêng cho waiter |
| Thả permit ngay khi future timeout | Loader nguồn còn chạy, vượt hạn mức thực | Trả permit khi worker/I/O thoát thật |
| Callback dọn dùng `remove(key)` | Flight cũ xóa nhầm flight mới | Dùng `remove(key, expectedFlight)` |
| Dùng TTL cache làm timeout loader | Nguồn treo dù mục chưa được nạp | Timeout tại I/O/driver và owner deadline |
| Chỉ giới hạn theo pod | Scale-out làm tổng tải DB vượt ngân sách | Lập quota/limit toàn cụm hoặc phân bổ theo pod |
| Dùng lock Redis nhưng không fencing | Owner cũ hết lease vẫn có thể ghi đè dữ liệu mới | Version/fence tại điểm publish |
| Cache lỗi timeout như "not found" | Một lỗi nguồn tạm thời trở thành dữ liệu sai | Negative cache chỉ cho xác nhận không tồn tại |
| Đẩy refresh nền ngoài hạn mức | Background stampede khi nhiều mục refresh | Đếm refresh vào cùng ngân sách nguồn |
| Chỉ nhìn hit rate | Bỏ sót timeout, overload và p99 xấu | Đo requester, flight, loader và tải nguồn riêng |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Một nghìn request đồng thời đọc cùng một khóa. Nếu single-flight chỉ tạo một loader, semaphore có nên bị chiếm một nghìn permit không? Vì sao?

**Câu 2.** Một nghìn request đồng thời đọc một nghìn khóa khác nhau. Single-flight có ngăn 1.000 loader được tạo không? Cơ chế nào còn thiếu?

**Câu 3.** Một request A timeout khi cùng chờ flight với request B. Vì sao hủy shared future là sai? Cần quản lý deadline như thế nào?

**Câu 4.** Một loader đã bị timeout logic và gỡ khỏi registry, nhưng truy vấn JDBC vẫn chạy. Nếu trả semaphore permit ngay, điều gì có thể xảy ra?

**Câu 5.** Có 8 pod, mỗi pod cho phép tối đa 20 loader. Có thể có bao nhiêu loader từ nhóm pod này chạy đồng thời? Nếu DB chỉ chịu được 60, cần làm gì?

**Câu 6.** Một distributed lock Redis chỉ cho một owner giữ lock một thời điểm. Vì sao vẫn có thể có hai loader trùng khi lock hết hạn? Làm thế nào ngăn owner cũ ghi đè dữ liệu?

**Câu 7.** Vì sao `@Cacheable(sync=true)` không được xem là một bộ giới hạn tổng số query DB?

**Câu 8.** Tại sao một pipeline có 10.000 miss và chỉ 1.700 source call chưa đủ để tuyên bố mọi request đã được phục vụ thành công?

**Đáp án gợi ý:**

1. **Không.** Một flight được gộp dùng một loader; waiter chỉ chờ kết quả chung.
2. **Không.** Các khóa độc lập vẫn có loader riêng; cần concurrency limit, bounded executor/queue và chính sách overload.
3. Hủy future chung có thể làm B thất bại dù còn deadline. Mỗi waiter dùng future/timeout riêng, owner có deadline khác.
4. Hệ thống mở thêm loader dù kết nối cũ chưa đóng, dẫn đến vượt giới hạn tài nguyên thật.
5. Tối đa **160** theo cấu hình cục bộ (giả sử tất cả pod hoạt động và limit tương đương). Cần quota cụm hoặc phân bổ cục bộ bảo thủ để không quá khả năng DB.
6. Owner A có thể còn chạy khi lease hết hạn và B đã nhận lock mới; dùng token kiểm tra unlock, và version/fencing để chặn ghi muộn.
7. Annotation chỉ yêu cầu đồng bộ nạp cùng khóa khi provider hỗ trợ; nó không giới hạn tổng số khóa độc lập hay nguồn ở mọi pod.
8. Một phần miss có thể bị từ chối, timeout hoặc fallback; phải đo tỷ lệ thành công, lỗi, độ trễ và độ mới.

**Kết luận:** Single-flight và giới hạn số tác vụ tải nguồn giải quyết **hai chiều khác nhau** của cache stampede: một chiều giảm **tải trùng theo khóa**, chiều còn lại bảo vệ **sức chứa thực của database/API**. Kết hợp đúng đòi hỏi gộp trước khi xin slot, queue hữu hạn, deadline riêng cho waiter và loader, cleanup không xóa nhầm flight mới, và kiểm soát phiên bản khi publish kết quả muộn. Nhờ vậy, **DATA_CACHING** giảm tải nguồn mà không đánh đổi sự ổn định, độ mới và tính đúng đắn của hệ thống.
