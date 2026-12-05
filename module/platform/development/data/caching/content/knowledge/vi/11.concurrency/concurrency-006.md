# Hủy yêu cầu, giới hạn chờ và dọn tác vụ nạp đang treo

## 1. Vấn đề: request đã hết hạn nhưng tác vụ nạp cache vẫn chạy

Khi cache miss, ứng dụng có thể phải truy vấn database, gọi HTTP API hoặc thực hiện một phép tính đắt để lấy dữ liệu. Nếu hàng trăm request cùng hỏi một khóa chưa có trong cache, việc mỗi request tự nạp sẽ tạo **cache stampede**: nhiều tác vụ trùng lặp cạnh tranh kết nối, CPU và tài nguyên nguồn.

Một kỹ thuật phổ biến là **single-flight/request coalescing**: các request cùng khóa chia sẻ một tác vụ nạp (*in-flight load*). Nhưng rồi xuất hiện câu hỏi mới: **nếu request của một người dùng bị hủy hoặc hết thời gian chờ, tác vụ nạp dùng chung có phải bị hủy theo không?**

Câu trả lời thường là **không tự động**. Một request ngừng chờ không có nghĩa truy vấn database đã dừng, và một future bị đánh dấu timeout không có nghĩa socket hoặc thread đang nạp đã được giải phóng. Nếu không quản lý vòng đời, bản đồ các tác vụ đang nạp có thể tích tụ mục bị treo, request mới chờ mãi hoặc những tác vụ cũ tiếp tục ghi dữ liệu vào cache sau khi đã hết hiệu lực.

Bài học thuộc chương **Đồng thời** của module **DATA_CACHING**, nơi chúng ta thiết kế cache để giảm độ trễ, giảm tải nguồn và kiểm soát tính đúng đắn, độ mới, dung lượng. Trọng tâm ở đây là **hủy yêu cầu đúng phạm vi, giới hạn thời gian chờ, giới hạn tài nguyên và dọn các tác vụ nạp đang treo**. Các ví dụ liên hệ Caffeine, Redis và Spring Cache.

Sau bài, bạn cần:

1. Phân biệt **timeout của request**, **timeout của công việc nạp**, **cancellation signal** và **tác vụ thực sự đã dừng**.
2. Thiết kế single-flight sao cho một waiter timeout không vô tình hủy công việc của các waiter còn lại.
3. Xóa mục `inFlight[key]` đúng lúc khi thành công, thất bại, timeout hoặc bị hủy; tránh xóa nhầm tác vụ mới.
4. Áp dụng deadline, giới hạn đồng thời, backpressure và chống kết quả cũ ghi đè sau timeout.
5. Kiểm thử các race và đo tác động đến độ trễ, tải nguồn, bộ nhớ, số task đang treo.

## 2. Những thành phần trong một lần cache miss

Giả sử ba HTTP request đồng thời cần `GET product:SKU-42`. Cache miss và tầng ứng dụng dùng chung một bản tải từ nguồn:

```mermaid
flowchart TD
    A["Request A (chờ tối đa 200 ms)"] --> F["inFlight[SKU-42]"]
    B["Request B (chờ tối đa 800 ms)"] --> F
    C["Request C (chờ tối đa 500 ms)"] --> F
    F --> L["Loader: truy vấn nguồn dữ liệu"]
    L --> DB["Database / API"]
    DB --> L
    L --> X["Hoàn thành future dùng chung"]
    X --> Y["Cập nhật cache nếu kết quả còn hợp lệ"]
    X --> Z["Dọn entry in-flight"]
```

Ta cần phân biệt:

| Thành phần | Vai trò | Vòng đời |
| --- | --- | --- |
| **Request/waiter** | Một lời gọi đang chờ dữ liệu để trả cho client | Có deadline riêng; có thể kết thúc trước loader |
| **Shared flight** | Đại diện một lần nạp dùng chung theo khóa | Có nhiều waiter cùng quan sát |
| **Loader/owner** | Công việc thực hiện truy vấn nguồn hoặc tính toán | Cần giới hạn thời gian và tài nguyên độc lập |
| **In-flight registry** | Ánh xạ khóa → flight đang hoạt động | Phải được dọn sau khi flight kết thúc hoặc không còn hợp lệ |
| **Cache entry** | Giá trị đã tải thành công và được chấp nhận | Tuân theo TTL, eviction, invalidation và version |
| **Deadline** | Mốc tuyệt đối mà một thao tác không được chờ vượt quá | Có thể áp dụng riêng cho request và loader |

Một flight có thể được **chia sẻ** nhưng các waiter **không nhất thiết có cùng ngân sách chờ**. Đó là lý do hủy một waiter và hủy flight là hai hành động khác nhau.

## 3. Dòng thời gian: một request timeout, flight vẫn hữu ích

Giả sử loader lấy dữ liệu trong 450 ms:

| Thời điểm | Sự kiện | Kết quả |
| --- | --- | --- |
| `t = 0 ms` | A bắt đầu tải `K`, mở flight `F1` | Loader chạy một lần |
| `t = 50 ms` | B yêu cầu `K`, tham gia `F1` | Không khởi động loader thứ hai |
| `t = 200 ms` | A hết thời gian chờ 200 ms | A trả lỗi timeout/fallback; **F1 chưa chắc nên hủy** |
| `t = 450 ms` | Loader hoàn thành hợp lệ | B nhận kết quả; cache có thể được cập nhật |
| `t ≥ 450 ms` | Dọn `inFlight[K]` nếu còn trỏ tới `F1` | Request mới có thể dùng cache hoặc khởi động flight mới |

Nếu A thực hiện `sharedFuture.cancel(true)` hoặc áp dụng `orTimeout` **trực tiếp lên future dùng chung**, B có thể nhận lỗi hủy/timeout dù B vẫn có đủ thời gian chờ. Đó là lỗi *cancellation propagation* do dùng sai phạm vi.

### Hai cách hủy khác nhau

**Hủy waiter** nghĩa là: request A ngừng nhận kết quả, dừng những thao tác còn thuộc riêng A và giải phóng phần trạng thái chờ của A. Flight có thể tiếp tục phục vụ B.

**Hủy loader/flight** nghĩa là: tất cả người quan sát được thông báo không còn kết quả từ flight ấy, đồng thời ứng dụng **cố gắng dừng** truy vấn nền. Có thể hợp lý nếu flight không còn hữu ích, đã vượt deadline nguồn hoặc sắp bị thay thế, nhưng cần chính sách rõ.

Ngay cả khi chỉ còn một waiter, việc hủy loader không phải lúc nào có lợi: giá trị đang tải có thể dùng cho request sau. Ngược lại, tiếp tục loader quá lâu có thể chiếm kết nối và tài nguyên. Quyết định cần dựa vào ngân sách, chi phí truy vấn và độ mới của kết quả.

## 4. Deadline của request khác timeout của nguồn

Một ứng dụng có thể có nhiều giới hạn thời gian:

| Giới hạn | Ví dụ | Điều nó thực sự kiểm soát |
| --- | --- | --- |
| **Request deadline** | HTTP request phải trả trong 300 ms | Thời gian người dùng chờ lời gọi |
| **Flight/loader deadline** | Một lần tải cache không quá 2 giây | Vòng đời logic của công việc nạp |
| **Connection timeout** | Kết nối tới nguồn trong 150 ms | Giai đoạn thiết lập kết nối |
| **Read/query timeout** | Query tới nguồn tối đa 1,5 giây | Thời gian thao tác I/O theo khả năng driver |
| **Queue wait timeout** | Chờ slot tải tối đa 50 ms | Tránh tồn hàng chờ quá lâu |
| **Lock wait/lease timeout** | Chờ khóa hoặc giữ lease có giới hạn | Tránh khóa bị giữ vô hạn; không tự dừng owner cũ |

Nên sử dụng **deadline tuyệt đối** theo thời gian monotonic cho một luồng xử lý, thay vì cộng nhiều timeout tương đối ở từng lớp mà không trừ đi thời gian đã dùng. Công thức tư duy:

```text
remaining = requestDeadline - monotonicNow()
if remaining <= 0:
    return TIMEOUT

budgetForNextStage = min(remaining, configuredStageLimit)
```

Ví dụ một request có ngân sách 300 ms, đã mất 100 ms để đi qua gateway/queue; phần còn lại để chờ flight chỉ còn tối đa 200 ms. Không nên cứ cấp **thêm** 300 ms khi tới lớp cache rồi **thêm** 300 ms ở lớp database nếu mục tiêu là một deadline đầu-cuối.

**Chỉ timeout future không chặn được truy vấn thật chạy vô hạn.** Nếu driver không hỗ trợ timeout/cancel đúng cách, thread hoặc socket có thể còn bị giữ sau khi response đã trả. Cần giới hạn ở client/driver và xác minh cơ chế dừng thực tế trong thử nghiệm.

## 5. Các trạng thái của một flight

Để dọn được tác vụ nạp, hãy định nghĩa vòng đời logic:

```mermaid
stateDiagram-v2
    [*] --> RUNNING: Khởi tạo flight
    RUNNING --> SUCCEEDED: Loader trả giá trị hợp lệ
    RUNNING --> FAILED: Loader ném lỗi
    RUNNING --> TIMED_OUT: Vượt deadline của flight
    RUNNING --> CANCELLED: Chính sách chủ động hủy flight
    SUCCEEDED --> CLEANED: Dọn registry
    FAILED --> CLEANED: Dọn registry
    TIMED_OUT --> CLEANED: Dọn registry
    CANCELLED --> CLEANED: Dọn registry
    CLEANED --> [*]
```

**Tối thiểu**, mọi nhánh kết thúc phải làm cho entry trong registry không còn chặn các lần tải tương lai. Tuy nhiên cần tách hai sự kiện:

1. **Flight không còn được phép phục vụ request/cache mới:** có thể được đánh dấu timeout hoặc hủy và gỡ khỏi registry.
2. **Công việc nền thật sự đã dừng:** thread, DB cursor, HTTP call, kết nối hoặc permit đã được giải phóng.

Nếu gỡ một flight treo ra khỏi registry nhưng tác vụ bên dưới vẫn chạy, request mới có thể tạo flight mới và hệ thống dần có **nhiều truy vấn nền bị treo cho cùng khóa**. Vì vậy, dọn registry phải đi kèm timeout I/O thực, giới hạn đồng thời và giám sát các công việc chưa thoát.

### Một flight hoàn thành muộn có được PUT cache không?

Không tự động. Nếu flight `F1` bị timeout, bị invalidation hoặc đã được thay bằng `F2`, việc `F1` hoàn thành ở phút sau có thể mang kết quả cũ. Cần một điều kiện publish:

```text
if flight is still current for key
   and sourceVersion/generation is valid:
    publish result to cache
else:
    discard late result
```

Việc kiểm tra và publish phải **đồng bộ nguyên tử theo phạm vi cần bảo vệ** nếu muốn chống cuộc đua với invalidation, vì một invalidate có thể chen vào giữa kiểm tra và PUT. Chỉ kiểm tra `inFlight[key] == F1` rồi `cache.put` ở hai thao tác độc lập chưa là hàng rào đủ mạnh.

## 6. Single-flight và thao tác dọn registry đúng cách

Một thiết kế phổ biến dùng bản đồ thread-safe:

```text
inFlight: Map<CacheKey, SharedFlight>
```

Quy tắc cơ bản:

1. Chỉ **một flight** được khởi tạo cho cùng một khóa trong phạm vi registry.
2. Các waiter đến sau nhận một **view riêng** của future dùng chung, không có quyền hủy future gốc một cách tùy tiện.
3. Khi flight hoàn thành thành công/thất bại hoặc bị đánh dấu không còn hợp lệ, gọi `remove(key, expectedFlight)` thay vì xóa mù `remove(key)`.
4. Một bộ đếm hoặc semaphore giới hạn số loader thực tế; không để registry biến thành hàng đợi vô hạn.
5. Một flight bị loại vì timeout không được tự ghi cache sau khi thế hệ khóa đã thay đổi.

### 6.1. Tại sao cần remove(key, expected)?

Giả sử:

```text
t0: inFlight[K] = F1
t1: F1 timeout, entry bị gỡ
t2: request mới tạo F2 => inFlight[K] = F2
t3: callback dọn của F1 chạy muộn
```

Nếu callback ở `t3` dùng `inFlight.remove(K)`, nó sẽ **xóa nhầm F2**. Request khác lại có thể tạo `F3`, dẫn tới các loader chạy trùng.

Ngược lại, `inFlight.remove(K, F1)` chỉ xóa nếu giá trị đang lưu vẫn chính là `F1`, nên **không xóa F2**.

### 6.2. Ví dụ Java: waiter timeout độc lập với shared future

Đoạn code sau minh họa một **registry cục bộ** trong JVM, dùng `CompletableFuture`. `repository.fetchWithSourceDeadline` là phương thức giả định đã cấu hình timeout nguồn và giới hạn kết nối; `loaderExecutor` phải là executor có sức chứa/hàng chờ được giới hạn.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

class ProductFlights {
    private final ConcurrentHashMap<String, CompletableFuture<ProductDto>> inFlight =
            new ConcurrentHashMap<>();
    private final Executor loaderExecutor;
    private final ProductRepository repository;

    ProductFlights(Executor loaderExecutor, ProductRepository repository) {
        this.loaderExecutor = loaderExecutor;
        this.repository = repository;
    }

    CompletableFuture<ProductDto> loadForRequest(String sku, long waitMillis) {
        CompletableFuture<ProductDto> shared = inFlight.computeIfAbsent(
            sku,
            key -> CompletableFuture.supplyAsync(
                () -> repository.fetchWithSourceDeadline(key),
                loaderExecutor)
        );

        // Gắn callback sau computeIfAbsent: entry đã được xuất bản vào map.
        // remove(key, shared) không xóa nhầm flight mới.
        shared.whenComplete((value, error) -> inFlight.remove(sku, shared));

        // Future phụ thuộc RIÊNG của request:
        CompletableFuture<ProductDto> requestView =
            shared.thenApply(Function.identity());

        // orTimeout làm hoàn thành requestView, KHÔNG timeout shared.
        return requestView.orTimeout(waitMillis, TimeUnit.MILLISECONDS);
    }
}
```

Đây là ví dụ về **giới hạn chờ của waiter**, chưa phải giải pháp hoàn chỉnh cho loader treo. Cần đọc đúng điều kiện:

- `thenApply` tạo future phụ thuộc mới; gọi `orTimeout` trên `requestView` không làm `orTimeout` lên `shared`. Tương tự, nếu request chủ động `cancel` `requestView`, không nên suy rằng loader nền đã bị dừng.
- `shared.whenComplete` được gắn trên mỗi lần gọi trong minh họa; callback `remove(key, shared)` là an toàn theo giá trị dự kiến, nhưng khi có rất nhiều waiter, nên tối ưu để chỉ gắn một callback cleanup cho mỗi flight.
- `computeIfAbsent` bảo đảm chỉ một mapping mới được cài cho cùng khóa trong map; bản thân callback không biến việc tải nguồn với Redis hay database thành transaction.
- Nếu `supplyAsync` bị từ chối vì executor đầy, cần xử lý lỗi/quá tải rõ ràng. Không nên thay bằng một executor có hàng chờ vô hạn.
- Nếu loader **không bao giờ hoàn thành**, `shared` và entry registry **vẫn tồn tại**. Phải có deadline riêng cho loader, cơ chế dừng I/O và giám sát.
- Đoạn mã này chỉ quản lý **một JVM** và chưa bao gồm TTL, invalidation, version hay chính sách cache kết quả. Không dùng như triển khai production nếu chưa bổ sung các phần đó.

### 6.3. Chống một cuộc đua cleanup tinh vi khác

Nếu tạo callback dọn bên trong hàm mapping của `computeIfAbsent`, một loader hoàn thành cực nhanh **trước khi mapping được đặt vào map** có thể kích hoạt cleanup khi map chưa có entry, khiến remove không có hiệu quả; entry hoàn thành rồi mới được lưu vào map và có thể nằm lại. Gắn cleanup **sau khi nhận được flight từ map**, như ví dụ trên, tránh trường hợp này. Trong triển khai tối ưu, có thể dùng cấu trúc `SharedFlight` có hook lifecycle được cài đúng thời điểm xuất bản hoặc một hàm quản lý entry nguyên tử.

## 7. Loader timeout và cleanup: phải giải quyết cả tài nguyên thực

Một loader deadline độc lập có thể được mô hình hóa như sau:

```text
startFlight(K):
    admission = acquireSlotOrRejectWithinBound()
    if admission failed:
        return OVERLOADED

    flight = registerUniqueFlight(K)
    scheduleOwnerDeadline(flight, maxLoadAge)
    runSourceRequestWithRealTimeout(flight)

onLoaderSuccess(flight, data):
    if flight still active and generationValid(flight):
        publishCacheAtomicallyWithFence(flight, data)
        finishSharedFlight(data)
    else:
        discardLateData()
    cleanupRegistryIfSameFlight()
    releaseResourceSlotWhenWorkerActuallyExits()

onLoaderFailureOrOwnerDeadline(flight, reason):
    markTerminalAndNotifyWaiters(reason)
    attemptAbortSourceOperation()
    cleanupRegistryIfSameFlight()
    // Nếu thread/I/O vẫn chạy: KHÔNG được coi nguồn lực đã rảnh.
    releaseResourceSlotWhenWorkerActuallyExits()
```

**Đây là mã giả về trạng thái**, không phải API chạy trực tiếp. Có hai điều quan trọng:

- **Tác vụ đã hết hạn logic** và **tài nguyên đã giải phóng thật** là hai trạng thái khác nhau. Khi một truy vấn không chịu hủy, giải phóng semaphore quá sớm sẽ làm số tác vụ thực tế tăng vượt giới hạn.
- Các nhánh hoàn tất, timeout, cancel và lỗi có thể chạy cạnh tranh. Dùng cờ trạng thái nguyên tử hoặc thiết kế lifecycle để **chỉ một nhánh thắng** và cleanup idempotent. Không xóa nhầm flight mới, không phát kết quả hai lần.

### Hủy tại tầng nguồn

| Loại công việc | Cần cấu hình gì? | Giới hạn thực tế |
| --- | --- | --- |
| HTTP client | Connect/read/request timeout; API hủy call nếu có | Future timeout không nhất thiết đóng kết nối |
| JDBC/database | Query timeout, statement cancellation theo driver, pool timeout | Driver và DB có thể không dừng ngay; transaction vẫn cần cleanup |
| Tính toán CPU | Kiểm tra tín hiệu hủy/interrupt ở điểm an toàn | Tác vụ không kiểm tra cờ có thể chạy tiếp |
| Công việc trên executor | Queue bound, số worker tối đa, khả năng interrupt | `Future.cancel(true)` thường chỉ **yêu cầu interrupt**, không bảo đảm dừng |
| Redis hoặc client mạng | Command timeout, giới hạn kết nối, timeout thao tác | Timeout phía client không đồng nghĩa lệnh server đã bị hủy |

Nếu loader đang giữ transaction hoặc kết nối, cần bảo đảm tài nguyên được đóng trong `finally` hoặc bằng cơ chế quản lý tài nguyên đáng tin cậy. Một future bị loại khỏi map nhưng cursor/connection vẫn sống là **rò rỉ tài nguyên**.

## 8. Chọn chính sách khi waiter cuối cùng rời đi

Có hai hướng, tùy loại dữ liệu:

| Chính sách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Tiếp tục loader dù không còn waiter** | Có thể nạp cache phục vụ request tới sau; không bỏ công việc đã gần xong | Tiếp tục dùng kết nối/CPU và có nguy cơ tải dữ liệu không còn cần |
| **Cố hủy loader khi không còn waiter** | Giảm công việc nền không cần thiết | Hủy sai khi waiter mới vừa tham gia; nguồn có thể không hỗ trợ hủy |

Nếu dùng **reference count** để biết còn bao nhiêu waiter, việc tăng/giảm số người chờ và quyết định hủy phải được đồng bộ với việc waiter mới tham gia. Một callback timeout của A không được làm mất công việc B vừa đăng ký.

Ngoài ra, "không còn waiter" **không luôn có nghĩa** "không còn nhu cầu": một cache warm-up có thể chủ động chạy loader không gắn với HTTP request. Cần đặt rõ chủ sở hữu và chính sách của từng loại flight.

## 9. Bảo vệ hệ thống khỏi chờ đợi vô hạn

### 9.1. Giới hạn đồng thời

Giả sử cache miss liên tục với nhiều khóa khác nhau. Single-flight chỉ gộp **cùng khóa**, nên vẫn có thể xuất hiện 10.000 loader cho 10.000 khóa. Cần:

- Giới hạn số loader chạy đồng thời bằng executor/semaphore.
- Giới hạn độ dài hàng đợi; đặt deadline chờ slot.
- Ưu tiên hoặc phân vùng tải theo tenant/chức năng khi có yêu cầu công bằng.
- Từ chối sớm hoặc giảm chất lượng phục vụ theo hợp đồng khi quá tải, thay vì chờ mãi.
- Kiểm soát retry/backoff để lỗi từ nguồn không nhân bản thêm lưu lượng.

**Backpressure** nghĩa là hệ thống chủ động làm chậm hoặc từ chối công việc mới khi không còn đủ tài nguyên, tránh để tình trạng quá tải lan tới database và các dịch vụ phía sau.

### 9.2. Phân biệt timeout, overload và dữ liệu không có

Không được gộp mọi kết quả thành cache miss:

| Kết quả | Ý nghĩa | Cách xử lý tham khảo |
| --- | --- | --- |
| Cache miss | Không có giá trị hợp lệ trong cache | Có thể tải nguồn nếu còn ngân sách |
| Loader trả "không tồn tại" | Nguồn xác nhận không có bản ghi | Có thể negative-cache với TTL riêng |
| Request timeout | Người gọi không thể chờ thêm | Trả timeout/fallback; flight dùng chung có thể chạy tiếp |
| Loader timeout | Nguồn không trả trong deadline của loader | Hoàn tất flight bằng lỗi, cố dừng I/O, cleanup và bảo vệ nguồn |
| Overload/rejected | Không còn slot hoặc queue cho công việc mới | Trả lỗi quá tải/circuit breaker, không tạo loader vô hạn |
| Cancelled | Yêu cầu hoặc flight bị hủy theo chính sách | Phải phân biệt hủy waiter với hủy owner |

Không nên **cache một exception timeout dưới dạng kết quả "không tồn tại"**. Điều đó có thể biến một sự cố tạm thời thành dữ liệu sai kéo dài theo TTL.

## 10. Kết quả nạp đến muộn, invalidation và tính mới

Giả sử `F1` nạp giá sản phẩm phiên bản 21, nhưng bị timeout logic; một request khác tạo `F2` và tải phiên bản 22 sau khi database cập nhật.

```mermaid
sequenceDiagram
    participant F1 as Loader F1
    participant R as Registry/Cache
    participant DB as Database
    participant F2 as Loader F2
    F1->>DB: SELECT K (lấy V21, chậm)
    Note over R: F1 vượt deadline, gỡ registry
    F2->>DB: SELECT K (lấy V22)
    DB-->>F2: V22
    F2->>R: PUT K = V22
    DB-->>F1: V21 (hoàn tất muộn)
    F1->>R: Cố PUT K = V21
    Note over R: Phải từ chối kết quả cũ của F1
```

**Chỉ gỡ `F1` khỏi registry không bảo vệ cache trước một `PUT` muộn.** Khi publish, cần đối chiếu generation/fencing token hoặc version và thực hiện điều kiện cập nhật atomically trong phạm vi tương ứng.

Một chính sách gọn:

```text
Cache entry = { value, sourceVersion, generation }

Nếu invalidate K:
    tăng generation(K) và vô hiệu hóa entry

Nếu loader muốn publish:
    chỉ ghi nếu generation đang bằng generation lúc bắt đầu
    và sourceVersion không thấp hơn watermark được chấp nhận
```

Trong cache phân tán, metadata phải được quản lý đủ bền và chia sẻ để nhiều instance cùng tuân thủ. Nếu watermark biến mất trong lúc loader cũ còn chạy, thuật toán có thể mất hàng rào bảo vệ. Việc giữ metadata theo TTL cần tính đến **thời gian nạp tối đa thực tế** và tình huống công việc không chịu hủy.

**Còn một điểm riêng:** chặn F1 PUT không nhất thiết ngăn F1 trả V21 cho request cũ đã chờ trước khi phiên bản 22 được commit. Nếu yêu cầu *read-your-writes* hoặc đọc nhất quán mạnh, cần thiết kế kiểm chứng phiên bản/đọc lại trước khi trả phản hồi phù hợp phạm vi cam kết.

## 11. Caffeine: async load và cancellation

Caffeine hỗ trợ cache cục bộ và cách nạp đồng bộ/bất đồng bộ. Với `AsyncLoadingCache`, nhiều request cùng khóa có thể chia sẻ kết quả nạp do cache quản lý, nhưng **cách request áp timeout phải không làm hỏng future dùng chung**.

Ví dụ minh họa Java:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

AsyncLoadingCache<String, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(5_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .executor(boundedExecutor)
    .buildAsync((String sku, Executor executor) ->
        CompletableFuture.supplyAsync(
            () -> repository.fetchWithSourceDeadline(sku), executor)
    );

// Future này thuộc về tải cache dùng chung cho khóa:
CompletableFuture<ProductDto> shared = cache.get("SKU-42");

// Tạo future riêng trước khi gắn timeout của request:
CompletableFuture<ProductDto> requestView =
    shared.thenApply(Function.identity());

return requestView.orTimeout(250, TimeUnit.MILLISECONDS);
```

Đoạn minh họa giả định `boundedExecutor`, `repository` và `ProductDto` đã được định nghĩa, và phần sau nằm trong một phương thức trả `CompletableFuture<ProductDto>`. Những điều cần nhớ:

- **Không áp `orTimeout` trực tiếp lên `shared`** nếu request có thể có deadline riêng; phương thức này làm future mà nó được gọi trở nên hoàn tất với lỗi timeout.
- Request timeout không tự bảo đảm loader của Caffeine đã dừng; cần deadline thực tại nguồn, executor giới hạn và giám sát.
- Một future nạp thất bại có thể được cache xử lý theo cơ chế lỗi của provider; phải kiểm tra hành vi với phiên bản Caffeine đang dùng, và không biến timeout thành giá trị thành công.
- Khi cache bị invalidation trong lúc loader đang chạy, cần kiểm thử hành vi nạp/ghi sau invalidation theo API đang dùng. Nếu yêu cầu hàng rào nhất quán giữa transaction nguồn và cache, phải thiết kế thêm version/generation.
- `expireAfterWrite` giới hạn tuổi entry sau khi được ghi, **không thay thế deadline cho một loader đang chờ**.

Với API đồng bộ `cache.get(key, mappingFunction)`, Caffeine có thể phối hợp phép tính theo khóa để giảm nạp trùng, nhưng nếu mapping function bị chặn bởi I/O không timeout, caller có thể chờ rất lâu. Khi thời gian nguồn không ổn định, cần phân biệt loader chạy nền và deadline của request, đồng thời cân nhắc chuyển sang cơ chế async với backpressure rõ ràng.

## 12. Redis: giới hạn chờ lock phân tán và xử lý lease hết hạn

Trong kiến trúc nhiều instance, single-flight trong một JVM chỉ gộp request cục bộ. Nhiều app vẫn có thể cùng cache miss và nạp nguồn. Một cách phối hợp là dùng **distributed lock** với thời hạn thuê:

```redis
# Ví dụ minh họa: token phải duy nhất cho mỗi lần sở hữu lock
SET lock:product:SKU-42 token-abc NX PX 3000
```

Nếu lệnh trả `OK`, ứng dụng nhận lock trong tối đa khoảng 3 giây theo expiry của Redis (trừ khi có cơ chế gia hạn hợp lệ). Khi không nhận được lock:

- Không được chờ vô hạn; dùng **deadline chờ lock** và backoff có jitter.
- Có thể kiểm tra lại cache sau một khoảng chờ; nếu owner khác đã nạp thành công, request chỉ cần đọc cache.
- Khi quá deadline, trả timeout/fallback phù hợp thay vì tạo luồng chờ không giới hạn.

### Thả lock phải kiểm tra token

Không dùng `DEL lockKey` mù quáng: lock của owner cũ có thể hết hạn rồi đã được owner khác chiếm lại. Thao tác unlock phải chỉ xóa lock nếu token còn trùng.

```lua
-- KEYS[1] = lock key, ARGV[1] = token của owner
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Chạy script ở phạm vi Redis phù hợp giúp kiểm tra token và xóa lock trong một thao tác. **Nhưng token dùng để unlock chưa phải hàng rào bảo vệ dữ liệu nguồn/cache.**

### Lock hết hạn không đồng nghĩa loader cũ đã dừng

```text
t0: A lấy lock với TTL 3 giây, bắt đầu truy vấn chậm
t3: Lock A hết hạn, B lấy lock mới và tải dữ liệu V22
t4: B ghi cache V22, thả lock
t5: A hoàn tất muộn với V21, cố ghi cache V21
```

Nếu không kiểm soát lần ghi của A, giá trị cũ có thể đè giá trị mới. Vì vậy:

1. Chọn thời hạn lock phù hợp với deadline loader; **không coi lock TTL là cơ chế hủy công việc**.
2. Nếu cần gia hạn lease, chỉ owner hợp lệ mới gia hạn và phải giới hạn tổng thời gian giữ.
3. Dùng **fencing token tăng đơn điệu** hoặc version từ nguồn tại điểm ghi khi cần bảo đảm thứ tự, chứ không chỉ dựa vào token ngẫu nhiên dùng để unlock.
4. Thiết kế trường hợp Redis mất kết nối, failover, timeout và lock hết hạn trong lúc owner đang chạy.

Redis không tự tạo một transaction nguyên tử giữa truy vấn database và cache. Một lock phân tán giúp giảm nạp trùng khi dùng đúng, nhưng không giải quyết mọi race với cập nhật dữ liệu nguồn.

## 13. Spring Cache: `sync = true` không phải timeout tổng quát

Ví dụ:

```java
@Cacheable(cacheNames = "productDetails", key = "#sku", sync = true)
public ProductDto getProduct(String sku) {
    return repository.fetchWithSourceDeadline(sku);
}
```

`sync = true` là một gợi ý để provider đồng bộ nhiều lượt nạp cùng khóa khi hỗ trợ. Không được suy rằng nó tự cung cấp:

- Timeout cho HTTP request hoặc truy vấn database;
- Hủy truy vấn nguồn khi client ngắt kết nối;
- Giới hạn số loader trên toàn bộ cụm ứng dụng;
- Cleanup cho mọi tác vụ I/O bị treo;
- Invalidation và fencing an toàn với transaction nguồn.

Nếu backend là Caffeine trong từng JVM, phạm vi phối hợp chỉ theo cache instance; nếu là Redis dùng chung, hành vi phụ thuộc `CacheManager`, `Cache` và implementation cụ thể. Một annotation giống nhau có thể có đặc tính concurrency khác nhau ở các môi trường.

Trong Spring WebFlux/reactive hoặc code async, cần hiểu cancellation của subscriber/request và cách nó lan tới client/driver thực tế. Một reactive timeout chỉ ngắt subscriber **không nhất thiết** dừng công việc blocking được chạy trên executor riêng nếu không được lập trình có kiểm soát.

## 14. Fallback và stale-while-revalidate khi không thể chờ

Khi request gần hết ngân sách, có thể chọn:

| Phương án | Khi phù hợp | Điều cần đề phòng |
| --- | --- | --- |
| **Trả timeout/error** | Yêu cầu độ đúng cao; không có giá trị hợp lệ | Trải nghiệm người dùng và retry ồ ạt |
| **Trả giá trị cũ có giới hạn** | Nội dung không nhạy, nghiệp vụ chấp nhận stale | Phải có *maximum staleness* và nhãn đo độ cũ |
| **Stale-while-revalidate** | Trả bản cũ ngay, nạp lại nền có kiểm soát | Loader nền vẫn phải có deadline, giới hạn đồng thời và cleanup |
| **Chờ một owner khác** | Có flight đang chạy và còn ngân sách | Đặt deadline, tránh polling liên tục |
| **Bypass cache / đọc thẳng nguồn** | Cần độ mới và còn sức chứa nguồn | Có thể tăng tải khi nhiều request cùng bypass |

Không dùng stale fallback để bỏ qua kiểm tra **quyền truy cập, tính tiền, tồn kho hoặc ràng buộc an toàn** khi nghiệp vụ đòi hỏi dữ liệu mới hoặc xác nhận tại nguồn.

Với stale-while-revalidate, request có thể được trả rất nhanh nhưng loader nền vẫn cần **deadline và điều kiện publish**. Nếu mỗi request đều cố refresh cùng khóa trong khi loader treo, cache có thể tạo một **background stampede** dù latency người dùng nhìn có vẻ tốt.

## 15. Giám sát: làm sao biết còn tác vụ bị treo?

Chỉ số cache hit/miss không đủ để chẩn đoán cơ chế hủy và cleanup. Nên đo thêm:

| Chỉ số gợi ý | Điều cần trả lời |
| --- | --- |
| `cache_load_inflight` | Có bao nhiêu flight đang nạp? Theo khóa hay toàn hệ thống? |
| `cache_load_oldest_age_ms` | Flight lâu nhất đã chạy bao lâu? |
| `cache_waiters_active` | Có bao nhiêu request còn đang chờ flight? |
| `cache_waiter_timeout_total` | Bao nhiêu waiter hết ngân sách mà flight vẫn chạy? |
| `cache_owner_timeout_total` | Bao nhiêu loader vượt deadline riêng? |
| `cache_cancel_requested_total` / `cancel_effective_total` | Đã yêu cầu hủy bao nhiêu lần và nguồn thật sự dừng được bao nhiêu? |
| `cache_late_result_discarded_total` | Bao nhiêu kết quả muộn bị từ chối publish? |
| `cache_load_queue_wait_ms` / `load_executor_rejected_total` | Có queue dài hoặc bị từ chối vì quá tải? |
| `cache_load_coalesced_total` | Bao nhiêu waiter sử dụng kết quả từ flight có sẵn? |
| `cache_source_qps` / `source_connection_usage` | Giảm stampede có thật sự giảm tải nguồn? |
| `cache_load_failure_total` / `load_duration_p95_p99` | Loader có lỗi và chậm bất thường không? |

Những tên metric là ví dụ để triển khai, **không phải tên thống kê mặc định** của Caffeine, Redis hay Spring Cache. Tránh gắn label chứa khóa người dùng hoặc toàn bộ ID đối tượng vào từng time series vì có thể gây cardinality rất cao; nên nhóm theo cache name, trạng thái hoặc loại nguồn.

### Ví dụ đánh đổi

Giả sử 1.000 request trong cùng một giây đều cần khóa K:

```text
Không single-flight:
  Lý tưởng xấu nhất có thể tạo gần 1.000 lần tải nguồn trùng

Single-flight trong cùng một instance:
  Có thể chỉ cần 1 loader hoạt động cho K
  (các request khác cùng chờ kết quả)

Nhưng nếu loader treo 30 giây:
  1.000 waiter hoặc hàng loạt request mới vẫn có thể bị kéo theo,
  trừ khi mỗi waiter có deadline và flight có vòng đời bị giới hạn.
```

Không nên chỉ báo cáo "giảm 999 lần đọc nguồn" mà bỏ qua **thời gian chờ p99**, số waiter timeout, số kết nối bị chiếm và khả năng phục hồi sau khi loader lỗi.

## 16. Kiểm thử các tình huống cạnh tranh

Trong test, dùng latch/barrier hoặc fake loader có thể chủ động chặn rồi giải phóng để tạo thứ tự xác định; tránh phụ thuộc hoàn toàn vào `Thread.sleep` ngẫu nhiên.

### 16.1. Waiter timeout không hủy owner dùng chung

```text
R1 khởi tạo flight F1 của K, deadline 100 ms.
R2 tham gia F1, deadline 600 ms.
Giữ loader chưa hoàn thành tới sau 100 ms.

Assert:
  R1 kết thúc với timeout/fallback.
  R2 vẫn chờ F1; F1 chưa bị cancel do R1 timeout.
Cho loader hoàn thành hợp lệ trước 600 ms.
  R2 nhận kết quả, chỉ một lần gọi nguồn.
  inFlight[K] được dọn.
```

### 16.2. Loader treo vượt deadline

```text
R1 tạo F1; source fake không trả.
Vượt maxLoadAge của F1.

Assert:
  F1 kết thúc logic với lỗi timeout.
  inFlight[K] không còn giữ F1 vô hạn.
  Hệ thống thử hủy nguồn hoặc ghi nhận tác vụ vẫn sống.
  Giới hạn đồng thời thực không bị vượt khi request mới đến.
```

### 16.3. Cleanup cũ không xóa flight mới

```text
F1 cho K timeout và rời registry.
R2 tạo F2 => inFlight[K] = F2.
Callback cleanup của F1 được chạy trễ.

Assert:
  inFlight[K] vẫn là F2.
  Không khởi tạo thêm F3 chỉ vì callback của F1.
```

### 16.4. Kết quả cũ không đè bản mới

```text
F1 đọc version 21 nhưng bị giữ trước publish.
Writer commit version 22 và invalidate K.
F2 nạp version 22, publish.
F1 được giải phóng và cố publish version 21.

Assert:
  Cache không lùi từ 22 về 21.
  Số lần từ chối kết quả muộn được ghi nhận.
```

### 16.5. Tải cao và lỗi nguồn

- Nhiều khóa khác nhau cùng miss: executor/queue không tăng vô hạn.
- Nguồn trả lỗi ngay: entry in-flight được dọn và lần gọi sau có thể thử lại theo chính sách.
- Redis lock hết hạn khi owner vẫn chạy: owner cũ không được xóa lock owner mới.
- Client ngắt kết nối: chỉ waiter của client được hủy trừ khi chính sách nói khác.
- App restart khi còn flight: registry trong RAM biến mất, nhưng nguồn bên ngoài/lock có thể chưa dừng ngay; phải có timeout và cơ chế phục hồi.
- Nguồn chậm hơn deadline nhiều lần: backoff/circuit breaker hạn chế retry storm.

## 17. Quy tắc chọn thiết kế

| Câu hỏi | Nếu câu trả lời là "có" | Điều nên thiết kế |
| --- | --- | --- |
| Nhiều request cùng đọc một khóa hot? | Có nguy cơ stampede | Single-flight theo khóa và admission phù hợp |
| Deadline các request khác nhau? | Một waiter có thể rời đi trước người khác | Per-waiter future/timeout độc lập |
| Nguồn có thể treo? | Future dùng chung không tự kết thúc | Source timeout thật, owner deadline, bounded executor |
| Có nhiều instance? | Local registry không đủ | Phối hợp đa instance có deadline/lease, hoặc chấp nhận nạp trùng có kiểm soát |
| Có update/invalidation khi đang load? | Kết quả cũ có thể PUT muộn | Generation/version fence và publish có điều kiện |
| Dữ liệu cũ có được trả tạm không? | Có thể giảm lỗi người dùng | Stale fallback có giới hạn độ cũ, không dùng cho dữ liệu nhạy |
| Có yêu cầu không bỏ sót tài nguyên? | Cleanup logic chưa đủ | Theo dõi thread, connection, permit và task thực tế |

## 18. Tự kiểm tra

**Câu 1.** Hai request A và B chia sẻ một future nạp dữ liệu. A timeout trước B. Vì sao không nên gọi `orTimeout` trực tiếp trên future dùng chung theo deadline của A?

**Câu 2.** Một flight bị gỡ khỏi `inFlight` vì timeout, nhưng JDBC query còn chạy. Hệ thống đã giải phóng hết tài nguyên chưa?

**Câu 3.** Tại sao callback dọn nên dùng `remove(key, expectedFlight)` thay vì `remove(key)`?

**Câu 4.** Một cache dùng `expireAfterWrite(60s)`, nhưng loader bị treo 5 phút trước khi put. TTL đã giải quyết timeout của loader chưa?

**Câu 5.** Redis lock có TTL 3 giây. Owner A bị chậm 5 giây, lock hết hạn và B có được lock mới. Vì sao việc A chạy lệnh `DEL lockKey` có thể gây lỗi, và làm thế nào để thả lock an toàn hơn?

**Câu 6.** Single-flight trong App A có ngăn App B cùng tải khóa đó không? `@Cacheable(sync=true)` có tự cung cấp deadline và cleanup cho HTTP request không?

**Câu 7.** Vì sao flight F1 đã timeout không nên mặc định được ghi cache khi nó hoàn thành muộn, đặc biệt nếu nguồn đã đổi version?

**Đáp án gợi ý:**

1. `orTimeout` làm future được gọi hoàn thành bằng timeout; nếu đó là future dùng chung thì B cũng bị ảnh hưởng. Tạo future phụ thuộc riêng cho A.
2. Chưa. Registry được dọn chỉ phản ánh trạng thái logic; query/connection vẫn chiếm tài nguyên cho tới khi kết thúc hoặc được hủy thật.
3. Callback F1 chạy muộn không được xóa F2 vừa được tạo cho cùng khóa.
4. Chưa. TTL của entry bắt đầu khi mục được lưu theo cấu hình, không đặt deadline cho tác vụ đang nạp.
5. Lock của A có thể đã thuộc B; xóa mù sẽ xóa lock hợp lệ của B. Dùng token duy nhất và thao tác so sánh token + xóa nguyên tử.
6. Không tự động. Single-flight và `sync=true` thường phụ thuộc phạm vi provider; cần deadline của nguồn/request và quản lý vòng đời riêng.
7. F1 có thể giữ version cũ và đè bản mới. Cần kiểm tra generation/version và điều kiện publish nguyên tử theo phạm vi nhất quán.

**Kết luận:** Trong **DATA_CACHING**, tối ưu cache miss bằng single-flight chỉ là bước đầu. Một cơ chế đáng tin phải có **deadline riêng cho waiter và loader**, **hủy đúng chủ sở hữu**, **giới hạn công việc đang chạy**, **dọn registry không xóa nhầm flight mới**, và **từ chối kết quả muộn không còn hợp lệ**. Như vậy hệ thống mới giảm tải nguồn mà không chuyển cache stampede thành hàng chờ vô hạn, rò rỉ tài nguyên hoặc dữ liệu cũ bị ghi ngược vào cache.
