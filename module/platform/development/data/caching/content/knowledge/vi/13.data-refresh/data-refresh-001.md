# Phân biệt refresh, reload, preload và warm-up

> **Học phần:** DATA_CACHING · **Chương:** Làm mới dữ liệu

Một hệ thống cache muốn vừa nhanh vừa đủ mới phải trả lời hai câu hỏi khác nhau: **khi nào cần lấy dữ liệu mới từ nguồn?** và **làm thế nào giữ cache sẵn sàng trước khi request cần dữ liệu đó?** Trong các cuộc thảo luận kỹ thuật, bốn từ **refresh**, **reload**, **preload** và **warm-up** thường bị dùng thay thế cho nhau. Thực tế, chúng mô tả **những mục đích hoặc bước khác nhau** trong vòng đời cache. Nhầm lẫn có thể khiến nhóm triển khai một job làm nóng toàn bộ dữ liệu nhưng tưởng rằng đã có chính sách làm mới, hoặc dùng một thao tác xóa rồi nạp lại đồng bộ mà tưởng là refresh không gián đoạn.

Trong module **DATA_CACHING**, mục tiêu là thiết kế cache để giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Bài này phân biệt các thuật ngữ, xây dựng các luồng đọc/ghi, phân tích TTL, eviction, invalidation, cache stampede, cache phân tán và mô tả cách áp dụng với **Caffeine, Redis và Spring Cache**. Sau cùng, chúng ta thiết kế bài thử và metrics để kiểm chứng hiệu quả.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **refresh**, **reload**, **preload** và **warm-up**, kể cả khi các từ này được một thư viện dùng theo nghĩa riêng.
2. Xác định trigger, thời điểm chạy, mục đích và rủi ro của từng cách.
3. Phân biệt **cache miss → load**, **force reload**, **refresh dữ liệu hiện hữu** và **preload trước traffic**.
4. Thiết kế soft TTL/hard TTL, stale-while-revalidate (SWR), stale-if-error (SIE) và xử lý lỗi refresh mà không gia hạn dữ liệu cũ vô hạn.
5. Áp dụng Caffeine `LoadingCache`, Spring Cache `@Cacheable`/`@CachePut`/`@CacheEvict` và Redis với giới hạn đúng của từng công cụ.
6. Bảo vệ nguồn khỏi stampede và cache khỏi kết quả mới đến muộn, replica lag hay sai quyền.
7. Đo warm-up readiness, refresh success, hit ratio, độ cũ dữ liệu, tải nguồn và độ trễ p95/p99.

## 2. Bảng so sánh bốn khái niệm

| Khái niệm | Câu hỏi chính | Trigger thường gặp | Giá trị cũ khi thực hiện | Mục tiêu chính |
| --- | --- | --- | --- | --- |
| **Refresh** | “Làm mới entry đang có như thế nào?” | Đến tuổi làm mới, sự kiện, lịch hoặc yêu cầu thủ công | Có thể giữ để phục vụ trong lúc refresh nếu hợp đồng cho phép | Tăng độ mới mà giảm gián đoạn/miss |
| **Reload** | “Lấy lại giá trị từ nguồn ngay bây giờ?” | Cache miss, buộc tải lại, refresh callback hoặc sửa lỗi | Có thể không có entry, hoặc cố bỏ qua entry cũ | Tạo một bản dữ liệu mới từ nguồn |
| **Preload** | “Nạp những key nào **trước khi** người dùng truy cập?” | Khởi động, trước chiến dịch, sau deploy, job dự đoán | Thường chưa có entry hoặc muốn chuẩn bị thế hệ mới | Giảm cold misses của tập key đã chọn |
| **Warm-up** | “Làm thế nào đạt trạng thái cache đủ nóng để phục vụ?” | Khởi động, rollout, autoscale, phục hồi outage | Có thể kết hợp load/refresh/preload và traffic tự nhiên | Đạt mục tiêu hit rate, latency, readiness |

**Điểm cần nhớ:** Bốn từ không phải bốn API loại trừ nhau. Một **refresh** có thể gọi một hàm tên `reload` để lấy dữ liệu mới; một chương trình **preload** sẽ thực hiện nhiều lượt load; toàn bộ chương trình đó có thể thuộc một kế hoạch **warm-up**. Hãy mô tả hành vi, không chỉ đặt tên method.

### 2.1. Phân biệt theo chủ thể tác động

~~~text
                 VÒNG ĐỜI CACHE

  Cold / chưa có value ---- preload/load ----> Entry đã có
         |                                       |
         |    Request cache miss -> reload/load  |
         |                                       v
         |                                Entry đủ mới
         |                                       |
         |                          Đến ngưỡng refresh
         |                                       v
         |                           Refresh nguồn -> entry mới
         |                                       |
         +--------- TTL expire / eviction <------+

  Warm-up = cả quá trình đưa tập key + hạ tầng tới mức sẵn sàng,
            có thể đi qua một hoặc nhiều nhánh phía trên.
~~~

Ở đây, “reload” được dùng theo nghĩa rộng là **đọc lại nguồn để dựng value**. Một số thư viện đặt tên callback `load` cho lần đầu, `reload` cho lần làm mới value đang có; vì thế **ngữ nghĩa API của provider phải được kiểm tra riêng**.

## 3. Reload: lần lấy dữ liệu mới từ nguồn

Trong cách nói chung, **reload** là thao tác đọc lại hoặc tái tính toán dữ liệu, thường để thay thế giá trị cũ hoặc lấp chỗ trống do cache miss. Reload có thể được khởi động bởi người dùng, refresh scheduler hoặc chính cache provider. Điểm cốt lõi là **tác vụ truy cập nguồn**, không phải chính sách giữ entry cũ.

### 3.1. Reload trên cache miss

Ví dụ cache-aside với khóa `course-public:v3:t17:id735:vi`:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API
    participant Cache
    participant Source as Database/source
    C->>API: GET /courses/735
    API->>Cache: GET canonical key
    Cache-->>API: MISS
    API->>Source: Load course 735
    Source-->>API: Value version 42
    API->>Cache: SET value v42 + TTL
    API-->>C: Trả v42
~~~

Đây là **reload/load đồng bộ do miss**: client thường chờ nguồn phản hồi. Nếu 100 request cùng miss một key, cả 100 có thể bắt đầu reload trùng nếu không có single-flight.

### 3.2. Force reload dù cache đang hit

Một lệnh quản trị có thể yêu cầu:

~~~text
reloadNow(course:735):
  bypass cached value
  read authoritative source
  publish verified result if not superseded
~~~

Force reload thường được dùng sau sửa dữ liệu, trong debugging hoặc khôi phục sự cố. Không đồng nghĩa phải `DEL` trước khi load; có thể giữ value cũ nhưng **bỏ qua nó cho request cần mạnh**, rồi chỉ thay value sau khi đọc nguồn thành công. Thiết kế cần nói rõ request khác có được tiếp tục đọc value cũ trong thời gian đó hay không.

### 3.3. Reload và cache invalidate

**Invalidate** là làm bản sao cũ không còn được sử dụng; **reload** là xây dựng bản sao mới từ nguồn. Đây là hai hành động khác nhau:

~~~text
DB commit version 43
-> invalidate key cũ
-> lần GET tiếp theo miss và reload
~~~

Hoặc:

~~~text
DB commit version 43
-> fetch authoritative v43
-> conditional replace cache v42 bằng v43
~~~

Cách thứ hai có thể tránh khoảng trống nhưng phải chống race. Không có một thứ tự duy nhất phù hợp mọi hệ thống; điểm quyết định là value được publish sau cùng phải đúng version/generation và không có uncommitted data.

## 4. Refresh: làm mới entry mà không nhất thiết xóa nó ngay

**Refresh** diễn tả chính sách đưa value cũ tới trạng thái mới hơn. Trong nhiều cache loader, refresh có thể chạy **bất đồng bộ**; request đọc trong lúc refresh có thể nhận value cũ, **nếu** hợp đồng độ mới cho phép.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API
    participant Cache
    participant Source
    C->>API: GET course:735
    API->>Cache: GET key đã tới ngưỡng refresh
    Cache-->>API: Existing value v42
    API->>API: Chỉ một loader refresh theo key
    API-->>C: Trả v42 nếu được phép stale
    API->>Source: Tải version mới
    Source-->>API: v43
    API->>Cache: Conditional replace v42 -> v43
~~~

Khác với reload sau miss, entry **có thể tiếp tục tồn tại trong lúc refresh**. Nhưng điều này không phải đặc điểm bảo đảm của mọi hệ thống được gọi là refresh: có sản phẩm triển khai refresh đồng bộ hoặc xóa entry trước khi nạp. Vì vậy luôn phải xác định hành vi cụ thể của provider.

### 4.1. Refresh theo tuổi khác expire

| Mốc | Ý nghĩa | Request có thể gặp |
| --- | --- | --- |
| Fresh threshold | Giá trị còn đủ mới, không cần refresh | Cache hit nhanh |
| Refresh eligibility | Giá trị đủ tuổi để cố làm mới | Hit cũ có điều kiện, refresh bắt đầu |
| Expiration / hard TTL | Cache provider không còn cho dùng entry hoặc business cấm quá tuổi | Miss, load lại hoặc trả lỗi |

Giả sử một entry nạp lúc 09:00, được phép refresh sau 60 giây và hard expire sau 180 giây:

~~~text
09:00                  09:01                         09:03
  |----------------------|-----------------------------|
       Đang fresh        Đủ điều kiện refresh          Hard cutoff
                         (có thể phục vụ cũ)           không dùng cũ
~~~

Trong Caffeine, `refreshAfterWrite` và `expireAfterWrite` là hai chính sách khác nhau. Refresh sau một mốc không đồng nghĩa value lập tức bị expired; hết hạn không đảm bảo trước đó đã có refresh thành công.

### 4.2. Refresh thành công và refresh thất bại

Nếu refresh thành công, hệ thống có thể ghi version mới và đặt mốc freshness mới theo lần nạp/xác minh thành công. Nếu refresh lỗi:

- Không tự biến lỗi nguồn thành `NOT_FOUND`.
- Có thể tiếp tục dùng entry cũ **chỉ trong tuổi được phép**.
- Phải ghi metric và giới hạn retry/backoff; không mở một refresh mới cho mỗi request.
- Không “reset TTL” cho entry cũ chỉ vì không đọc được nguồn.
- Nếu quá hard cutoff, bắt buộc load nguồn đủ mới hoặc trả lỗi phù hợp, không giữ stale vô hạn.

### 4.3. Refresh theo sự kiện khác refresh theo thời gian

Một update ở DB có thể phát `CourseChanged(version=43)` và yêu cầu refresh ngay mà không chờ tới ngưỡng thời gian. Khi đó:

~~~text
DB COMMIT v43
-> event-driven refresh(key, requiredVersion=43)
-> fetch từ nguồn đủ mới
-> publish cache v43 nếu generation/version hợp lệ
~~~

Nếu loader refresh đọc từ replica chưa replay v43, nó có thể lấy v42 và vô tình “refresh” bằng **dữ liệu cũ**. Phải xác minh minVersion/commit progress hoặc dùng primary khi yêu cầu đọc sau ghi.

## 5. Preload: đưa những key đã biết vào cache trước khi cần

**Preload** (*pre-populate*) là chủ động nạp một tập khóa khi chưa có request thật hoặc trước thời điểm dự kiến traffic tăng. Mục tiêu là tránh cold misses ở thời điểm nhạy cảm.

Ví dụ trước buổi học trực tuyến có 10.000 người truy cập, hệ thống biết khóa học 735 là phổ biến. Một job chạy trước giờ học:

~~~text
selectedKeys = hottestCourses(next30Minutes)
for each key in selectedKeys:
    loadFromAuthoritativeSource(key)
    putIfVersionValid(key, value, ttl)
~~~

Preload **không nhất thiết nạp mọi key**; tập key nên dựa trên traffic/độ quan trọng và ngân sách RAM/QPS.

### 5.1. Những tình huống phù hợp

- Trước campaign, giờ cao điểm, thi trực tuyến hoặc trận đấu được dự báo đông người xem.
- Khi triển khai release mới có namespace cache/serializer mới.
- Sau khi Redis bị restart/mất dữ liệu hoặc cluster vừa chuyển vùng.
- Khi scale-out tạo các JVM Caffeine L1 lạnh, cần nạp một số key lõi.
- Sau khi source có batch cập nhật lớn và cần chuẩn bị projection mới.

### 5.2. Preload không đảm bảo dữ liệu luôn mới

Nếu preload lúc 08:30 nhưng 08:59 nguồn đổi, tới 09:00 dữ liệu có thể đã cũ. Preload chỉ quyết định **nạp lúc nào trước request**; vẫn cần TTL, refresh, invalidation và đúng nguồn đọc. Một job preload chạy **sau mutation nhưng đọc replica bị chậm** còn có thể tạo entry cũ với TTL mới.

### 5.3. Rủi ro preload quá rộng

Ví dụ dữ liệu thô của 100.000 entry, mỗi entry 2 KiB:

~~~text
100.000 * 2 KiB = 200.000 KiB
                  ≈ 195,3 MiB dữ liệu value thô
~~~

Con số chưa gồm key, metadata, serializer, allocator, replication, fragmentation và chi phí JVM. Nếu thực tế chỉ 5% key được dùng, preload toàn bộ làm tăng DB reads, chiếm RAM và có thể đẩy **key nóng** ra khỏi cache vì eviction. Cần đo *preload usefulness* và hạn chế tần suất/độ song song.

## 6. Warm-up: quá trình đạt trạng thái cache sẵn sàng

**Warm-up** không phải một thao tác GET/SET đơn lẻ. Đó là quá trình đưa **một tập cache hoặc toàn dịch vụ** từ trạng thái lạnh đến ngưỡng sẵn sàng phục vụ traffic.

Warm-up có thể gồm:

1. **Chọn tập key quan trọng** qua log truy cập/tần suất thống kê.
2. **Preload** một số key từ nguồn đủ mới.
3. **Refresh** entry quá hạn trong lúc làm nóng.
4. **Nạp qua traffic canary hoặc lưu lượng giả lập có kiểm soát**.
5. **Giới hạn nguồn** bằng batch, rate limit, concurrency.
6. **Đo readiness**: hit ratio của tập key quan trọng, p95/p99, source QPS, lỗi, memory.

### 6.1. Preload là kỹ thuật, warm-up là mục tiêu vận hành

Ví dụ:

~~~text
Preload job:
  "Đã nạp 500 key khóa học."

Warm-up acceptance:
  "Trong traffic đại diện, 95% request danh mục được phục vụ
   trong ngân sách latency và không vượt DB QPS, không có stale
   trái chính sách, với working set nằm trong giới hạn memory."
~~~

Một preload job “thành công” không chứng minh warm-up đạt, vì có thể nạp **sai key**, version cũ, hoặc entry bị eviction ngay trước khi traffic đến.

### 6.2. Warm-up trước khi đưa instance vào nhận traffic

Một kế hoạch rollout:

~~~mermaid
flowchart TD
    A["Instance mới sẵn sàng kỹ thuật"] --> B["Health check dependency"]
    B --> C["Preload một tập hot keys có giới hạn"]
    C --> D["Canary traffic / synthetic reads"]
    D --> E{"Đạt readiness SLO?"}
    E -->|"Có"| F["Tăng traffic từ từ"]
    E -->|"Không"| G["Giảm tải, tiếp tục warm-up có deadline"]
    G --> D
    F --> H["Theo dõi hit/miss, QPS, p99, memory"]
~~~

Không nên block vô hạn toàn bộ deployment vì một key không nạp được. Cần deadline và mức readiness theo mức độ quan trọng của key, có chính sách fail-open/fail-closed phù hợp nghiệp vụ; không cho traffic quan trọng chạy trên cache “nóng giả” từ nguồn không đủ mới.

### 6.3. Warm-up cache local so với shared cache

- **Redis L2 shared:** preload một tập key chung có thể giúp nhiều instance cùng hưởng lợi.
- **Caffeine L1 local:** JVM mới vẫn lạnh dù Redis có key; warm-up có thể đọc qua Redis để làm nóng những key cần thiết tại từng instance.
- **Preload một lần trên API 1** không làm Caffeine L1 trên API 2 tự có dữ liệu.
- Một đợt scale-out 20 instance cùng warm-up có thể **tạo stampede vào Redis hoặc DB** nếu không có điều phối.

## 7. Cùng một tình huống, bốn cách dùng thuật ngữ

Giả sử `GET /api/courses/735` được gọi nhiều lần trong một lớp học.

| Thời điểm/tình trạng | Hành vi | Thuật ngữ nên dùng |
| --- | --- | --- |
| Trước 09:00, lớp chưa bắt đầu | Job nạp sẵn course 735 | **Preload** |
| 08:55–09:00, chuẩn bị Redis và các JVM | Làm nóng tập key, đo readiness, đưa instance vào traffic | **Warm-up** |
| 09:01, entry đã đủ tuổi cập nhật nhưng còn được phục vụ | Một loader đọc lại nguồn, thay value khi thành công | **Refresh** |
| 09:02, entry bị evict; request miss và phải đọc nguồn | Nạp lại value vào cache | **Reload/load** |
| 09:03, admin yêu cầu buộc lấy phiên bản hiện hành | Bypass cache rồi đọc primary | **Force reload** |

**Refresh có thể thực hiện reload ở bên trong.** Khi một phương thức tên `reload` của thư viện được gọi trong cơ chế refresh, nhiệm vụ thực tế của method là load value mới, còn chiến lược phục vụ request trong lúc chờ do cơ chế refresh quyết định.

## 8. Sơ đồ quyết định dùng cách nào

~~~mermaid
flowchart TD
    A["Có request đọc?"] -->|"Có"| B{"Cache entry hợp lệ?"}
    B -->|"Không có"| C["Load/reload với single-flight"]
    B -->|"Có, còn fresh"| D["Trả cache hit"]
    B -->|"Có, gần hết fresh"| E{"Nghiệp vụ cho phép stale?"}
    E -->|"Có"| F["Refresh có điều phối + hard cutoff"]
    E -->|"Không"| G["Đọc/xác minh nguồn đủ mới"]
    A -->|"Chưa, sắp có traffic"| H["Chọn hot keys"]
    H --> I["Preload có rate limit"]
    I --> J["Đo warm-up readiness"]
    J --> K{"Hit/latency/memory đạt?"}
    K -->|"Có"| L["Rollout traffic"]
    K -->|"Không"| M["Điều chỉnh tập key hoặc nguồn load"]
~~~

Đây là sơ đồ gợi ý; không phải mọi ứng dụng cần cả bốn thao tác. Với các bảng nhỏ bất biến, preload một lần và TTL dài có thể đủ. Với quyền truy cập cần quyết định tức thì, tránh trả stale và có thể cần đọc nguồn tin cậy thay vì refresh bất đồng bộ.

## 9. Caffeine: phân biệt load, refresh và expire

Caffeine hỗ trợ cache local trong JVM và có các cơ chế loader để tránh nhiều request cùng nạp một key trong phạm vi cache instance.

### 9.1. LoadingCache cho lần load đầu và refresh

Ví dụ Java:

~~~java
LoadingCache<String, CoursePublicView> localCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofSeconds(60))
        .expireAfterWrite(Duration.ofMinutes(3))
        .build(key -> repository.loadByCanonicalKey(key));

// Lần đầu thiếu key: load một giá trị.
CoursePublicView first = localCache.get("t17:vi:course735");

// Request sau: có thể đọc entry đang có;
// khi đủ điều kiện refresh, provider kích hoạt refresh tương ứng.
CoursePublicView next = localCache.get("t17:vi:course735");
~~~

**Giải thích chính xác:**

- `LoadingCache.get(key)` load khi absent, với chính sách đồng bộ nạp theo key trong phạm vi cache instance.
- `refreshAfterWrite(60s)` khiến entry **đủ điều kiện refresh khi được truy cập** sau khoảng đó; không tự đảm bảo timer quét và làm mới mọi key ở đúng giây thứ 60.
- Trong lúc refresh bất đồng bộ, value hiện có có thể tiếp tục được phục vụ theo hành vi `LoadingCache`; phải kiểm tra phiên bản Caffeine và quy tắc loader lỗi.
- `expireAfterWrite(3m)` là chính sách hết hạn riêng. Có thể bị eviction sớm bởi `maximumSize`.
- Loader là truy cập nguồn **thực tế**. Nếu nó đọc replica trễ hoặc sai scope, refresh vẫn có thể đưa dữ liệu cũ vào cache.

### 9.2. Custom reload callback khi cần oldValue

Một số API `CacheLoader`/provider dùng thuật ngữ `load(key)` cho miss và `reload(key, oldValue)` cho lần refresh entry đang có. Ví dụ minh họa ý tưởng callback:

~~~java
CacheLoader<String, CoursePublicView> loader = new CacheLoader<>() {
    @Override
    public CoursePublicView load(String key) {
        return repository.loadByCanonicalKey(key);
    }

    @Override
    public CoursePublicView reload(
            String key, CoursePublicView oldValue) {
        // Có thể dùng oldValue để tải delta / conditional fetch
        // nếu nguồn và hợp đồng thật sự hỗ trợ.
        return repository.loadByCanonicalKey(key);
    }
};
~~~

Ví dụ chỉ nhằm chỉ ra **tên callback**; kiểu trả về và overload của `reload` có thể khác theo Caffeine/Guava và phiên bản. Đừng sao chép API của thư viện này sang thư viện khác mà không kiểm tra chữ ký thực tế. Nếu áp dụng incremental refresh, phải xác minh delta đủ và oldValue thuộc đúng sourceVersion.

### 9.3. Caffeine refresh không phải distributed refresh

Với 8 JVM, mỗi JVM có `LoadingCache` riêng, 8 request có thể khiến 8 lần refresh cùng key. Nếu nguồn rất đắt, cần cân nhắc phối hợp qua Redis, dùng shared L2, hoặc chấp nhận mức load trùng nếu đo thấy an toàn. Không đánh đổi độ trễ và độ ổn định của hệ bằng distributed lock khi chưa có nhu cầu định lượng.

### 9.4. Không dùng expireAfterAccess như bảo đảm max age

`expireAfterAccess` gia hạn thời gian sống khi entry được truy cập. Một key rất nóng có thể không hết hạn theo cơ chế đó dù dữ liệu nguồn đã đổi. Muốn giới hạn tuổi từ lần load/write, dùng `expireAfterWrite` hoặc deadline logic. Nếu hệ thống có SWR/SIE, một lớp policy riêng phải kiểm soát soft/hard TTL, không trông cậy vào refresh/expire provider để tự suy luận đúng mọi nghiệp vụ.

## 10. Spring Cache: annotation tương ứng thao tác nào?

Spring Cache là abstraction cho cache; các annotation mô tả **khi nào đọc/ghi/xóa cache** chứ không tự thiết lập một pipeline refresh bất đồng bộ có queue, deadline hay distributed lock.

| Annotation / cơ chế | Hành vi chính | Điều không tự làm |
| --- | --- | --- |
| `@Cacheable` | Cache hit thì trả, miss thì gọi method rồi cache result | Không tự chạy refresh theo lịch hoặc đảm bảo nguồn đủ mới |
| `@Cacheable(sync = true)` | Yêu cầu provider gộp load cùng key nếu hỗ trợ | Không tự tạo distributed single-flight hoặc hard stale policy |
| `@CachePut` | Gọi method và đưa kết quả của method vào cache | Không tự chứng minh method đã reload từ nguồn đáng tin |
| `@CacheEvict` | Loại entry phù hợp | Không tự gọi reload hoặc evict toàn bộ dependency |
| `CacheManager` / cache provider config | Điều khiển cache names, TTL/size/serializer theo provider | Không tự biết invalidation nghiệp vụ hoặc sourceVersion |

### 10.1. Cache-aside với @Cacheable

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
    public CoursePublicView getPublic(
            long tenantId, String locale, long courseId) {
        return repository.loadPublicView(tenantId, courseId, locale);
    }
}
~~~

Đoạn này minh họa **nạp khi miss**. `sync=true` phụ thuộc provider hỗ trợ đồng bộ callback và chỉ trong phạm vi được triển khai. Redis shared cache không mặc định có distributed lock chỉ vì method dùng `sync=true`.

### 10.2. @CachePut không phải một nút “reload”

~~~java
@CachePut(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public CoursePublicView updateCacheFromSource(
        long tenantId, String locale, long courseId) {
    return authoritativeRepository.loadPublicView(
        tenantId, courseId, locale);
}
~~~

Method này **có thể dùng làm một bước refill** khi nó thật sự gọi nguồn đủ mới và kết quả được cache interceptor ghi đúng key. Nhưng `@CachePut` chỉ bảo đảm gọi method và ghi return value theo semantics Spring Cache; nếu method trả bản cũ từ replica, cache sẽ được cập nhật bằng bản cũ. Nếu dùng transaction ghi DB, thời điểm publish cache so với commit/rollback phải được thiết kế; hai annotation không tạo atomic transaction với Redis.

### 10.3. @CacheEvict và reload-on-next-access

~~~java
@CacheEvict(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public void evictCourse(long tenantId, String locale, long courseId) {
    // Ví dụ: service chỉ yêu cầu loại cache cụ thể.
}
~~~

Evict xong, lần GET kế tiếp có thể miss rồi gọi loader. Đó là **reload do miss**, không phải proactive refresh. Nếu dữ liệu có các biến thể locale/filter hoặc cache query/page phụ thuộc, phải xử lý đủ các key; evict một key không tự động xóa mọi projection liên quan.

### 10.4. Proxy và transaction boundaries

- Trong cấu hình Spring proxy thông dụng, lời gọi `this.getPublic(...)` trong cùng bean có thể bỏ qua `@Cacheable`. Một job preload/warm-up phải gọi qua proxy hoặc dùng cache API trực tiếp đã thiết kế đúng.
- `@Transactional` không đồng nghĩa `@CachePut`/`@CacheEvict` atomic cùng DB.
- Evict trước commit có thể tạo một cửa sổ reader nạp dữ liệu trước commit. Evict sau commit vẫn có thể gặp **stale fill** nếu loader cũ hoàn tất muộn.
- Với yêu cầu phân phối event bền vững sau commit, cân nhắc **transactional outbox** hoặc cơ chế tương đương; in-process event có rủi ro crash.
- `@Transactional(readOnly=true)` không tự định tuyến tới replica nếu chưa cấu hình; ngược lại routing sang replica chậm có thể khiến refresh không mới.

## 11. Redis: TTL và dữ liệu shared, không tự có bộ điều phối refresh

Redis có thể lưu value cho nhiều instance:

~~~text
SET course-public:v3:t17:vi:id735 "<serialized-value>" EX 180
GET course-public:v3:t17:vi:id735
TTL course-public:v3:t17:vi:id735
~~~

`EX 180` là TTL vật lý minh họa 180 giây; payload thực tế phải được serialize theo hợp đồng. Redis **không tự động** gọi repository để refresh khi hết hạn; khi key biến mất, ứng dụng chịu trách nhiệm reload và đặt lại TTL.

### 11.1. Preload với Redis

Một job có thể nạp tập hot keys và `SET` chúng với TTL phù hợp. Trước khi publish, phải:

1. Xác minh key bao gồm tenant/locale/permissions/schema phù hợp.
2. Đọc từ nguồn đủ mới cho chính sách của endpoint.
3. Kiểm tra sourceVersion hoặc generation nếu có writer đồng thời.
4. Thực hiện **conditional put** để không ghi lùi value đã mới hơn.
5. Giới hạn batch, rate và concurrent loads.

Nếu job preload dùng `SET` vô điều kiện, một job chậm có thể ghi v41 **sau** khi worker đọc request đã publish v42.

### 11.2. Soft TTL/hard TTL với Redis

Nếu cần SWR hoặc SIE, ứng dụng có thể lưu envelope:

~~~json
{
  "loadedAt": "2026-01-12T09:00:00Z",
  "sourceVersion": 42,
  "freshUntil": "2026-01-12T09:01:00Z",
  "swrUntil": "2026-01-12T09:01:30Z",
  "sieUntil": "2026-01-12T09:03:00Z",
  "value": {
    "courseId": 735,
    "title": "Thiết kế cache"
  }
}
~~~

Để còn phục vụ value ở SWR/SIE window, Redis phải **giữ bytes đủ lâu**; TTL vật lý không được ngắn hơn giai đoạn muốn giữ value. Tuy nhiên việc key còn tồn tại không có nghĩa được trả stale ở mọi thời điểm. Ứng dụng phải kiểm tra deadline logic, trạng thái invalidation và quyền. Nếu source timeout trong SIE, tuyệt đối không reset `loadedAt`/`sieUntil` để gia hạn value cũ vô hạn.

### 11.3. Redis lock cho refresh và giới hạn của nó

Với nhiều JVM, có thể dùng lease theo key:

~~~text
SET refresh-lock:course:t17:id735 <owner-token> NX PX 3000
~~~

- `NX` chỉ lấy lock nếu chưa tồn tại.
- `PX 3000` là lease minh họa 3 giây; không phải thời hạn chuẩn cho mọi nguồn.
- `owner-token` là token độc nhất để xác định ai có quyền giải phóng lock.
- Worker nắm lock cần **recheck cache** sau khi giành được lock và chỉ load nếu vẫn cần.
- Follower chờ có deadline/backoff; không giữ vô hạn thread hay kết nối.

Giải phóng lock bằng **so sánh owner token rồi xóa nguyên tử**, không `DEL` vô điều kiện. Nhưng dù lock được giải phóng đúng, worker cũ đã hết lease vẫn có thể ghi giá trị đến muộn; cần **fencing/sourceVersion/generation** tại điểm publish.

Không cần lock phân tán cho mọi GET: thường chỉ cân nhắc khi **shared cache miss/refresh** và nguồn quá đắt để chấp nhận vài loader trùng.

## 12. Vòng đời phối hợp refresh, reload, preload và warm-up

Một thiết kế chung cho cache-aside dùng các trạng thái:

~~~text
ABSENT / EVICTED
   |  (reload on miss, preload trước traffic)
   v
FRESH
   |  (đến refresh threshold)
   v
REFRESH_ELIGIBLE
   |  (một loader refresh)
   +----------------------> FRESH (source xác minh version mới)
   |                                  |
   +-- source error ------------------+--> OLD_VALUE_ALLOWED (nếu policy)
   |
   +-- hard cutoff / invalidation --------> ABSENT_OR_UNUSABLE
~~~

**Warm-up** bao trùm việc chọn và nạp nhiều key cùng đo kết quả. Nó không là một state của **một** entry vì có thể chỉ một số key quan trọng đạt mục tiêu, còn nhiều key khác vẫn cold.

### 12.1. Một policy đọc minh họa

~~~text
read(request, consistencyRequirement):
    authorize(request)
    key = canonicalKey(request)
    e = cache.getBestEffort(key)

    if e exists and schemaAndScopeMatch(e)
        and notInvalidated(e)
        and satisfiesMinVersion(e, consistencyRequirement):

        if now < e.freshUntil:
            return e.value

        if now < e.swrUntil and policy.allowsStale(request):
            scheduleAtMostOneRefreshPerKey(key, e.sourceVersion)
            return e.value

    # Chỉ load đồng bộ khi cần; gộp các request cùng key.
    try:
        loaded = singleFlight(key, lambda:
            loadFromSourceMeetingRequirement(request))
        if loaded is CONFIRMED_NOT_FOUND:
            handleNegativeCacheWithSeparatePolicy(key)
            return NOT_FOUND
        publishIfNotSuperseded(key, loaded)
        return loaded.value

    catch TransientSourceError error:
        if e exists and now < e.sieUntil
            and policy.allowsStaleIfError(request, error)
            and stillNotInvalidated(e)
            and satisfiesMinVersion(e, consistencyRequirement):
            return e.value
        throw error
~~~

Đây là **pseudocode**, không phải code production. Các thao tác `publishIfNotSuperseded`, `stillNotInvalidated`, `singleFlight` và kiểm tra minVersion cần có bảo đảm đồng thời và nguồn thẩm quyền phù hợp. Không triển khai kiểu `GET version` rồi `SET` không bảo vệ trong Redis khi có nhiều loader.

### 12.2. Chọn đồng bộ hay bất đồng bộ

| Hoàn cảnh | Hướng xử lý hợp lý | Điều đánh đổi |
| --- | --- | --- |
| Miss không có value và cần kết quả ngay | Đồng bộ reload, chờ có deadline | Tăng p95/p99 khi source chậm |
| Entry còn trong SWR | Background refresh, trả stale nếu được phép | Có cửa sổ dữ liệu cũ |
| Entry vừa bị invalidation quan trọng | Không trả stale đã biết sai; load nguồn đủ mới | Có thể tăng latency |
| Trước đợt traffic dự kiến | Preload batch có giới hạn | Chiếm RAM và nguồn trước traffic |
| Instance mới hoặc Redis mới khởi động | Warm-up có readiness goal | Chậm ramp traffic, cần capacity planning |
| Nguồn lỗi trong SIE window | Fallback stale có giới hạn | Availability tốt hơn nhưng freshness giảm |
| Nguồn lỗi sau hard cutoff | Trả lỗi/giảm tải theo hợp đồng | Không che lỗi bằng dữ liệu cũ |

## 13. Invalidation, refresh và race condition

Việc làm mới không chỉ quan tâm độ trễ: hai loader có thể trả về **hai version** khác nhau.

### 13.1. Refresh cũ hoàn thành sau writer

~~~text
T0: Cache chứa v41, refresh A bắt đầu nạp v41 từ replica.
T1: Writer COMMIT v42 tại primary.
T2: Invalidation xóa v41 khỏi Redis.
T3: Reload B đọc v42 từ primary và ghi cache v42.
T4: Refresh A hoàn tất muộn và ghi v41 vào cùng key.
T5: Request mới hit v41 với TTL mới nếu không có fencing.
~~~

**Cách giảm rủi ro:**

- Source version/epoch tăng đơn điệu, kiểm tra điều kiện tại bước ghi cache.
- Key có generation mới sau mutation; loader cũ chỉ ghi key generation cũ.
- Sau commit, refresh cần đọc nguồn ít nhất ở minVersion/commit progress mới.
- Bảo vệ cả **key trống** sau evict: CAS so với value hiện có không tự biết minimum version nguồn nếu chưa có entry.
- Với quyết định nhạy cảm, có thể bỏ cache hoặc xác minh nguồn tại đường đọc.

### 13.2. Invalidation không nhất thiết yêu cầu eager reload

Khi write làm cache sai, **evict** rồi chờ lần đọc tiếp theo load lại là một chính sách hợp lệ nếu key không nóng. Eager reload ngay mọi key bị invalidation có thể tạo write amplification và làm DB quá tải khi batch update. Preload/refresh chỉ nên chạy chủ động ở tập key có nhu cầu đo được.

### 13.3. Query/page/collection cũng phải làm mới

Một khóa học chuyển từ danh mục 42 sang 43:

~~~text
course-view:735                    (nếu DTO chứa category)
category-page:c42:*                (mất một thành viên)
category-page:c43:*                (thêm một thành viên)
course-count:category42/43         (số lượng đổi)
search-results:<related filters>   (membership/sort đổi)
featured-courses                  (nếu có dependency)
~~~

Chỉ refresh object `course-view:735` không làm các page/count tự đúng. Một query trước đây **không chứa** course 735 cũng có thể bị sai khi 735 bắt đầu thỏa filter. Dùng dependency mapping, generation theo nhóm hoặc chính sách TTL phù hợp với yêu cầu freshness của từng loại value.

## 14. Refresh và nguồn đọc là replica bị trễ

Một thiết kế phổ biến: write chạy ở primary, GET miss/refresh chạy ở read replica. Nếu replica chưa replay mutation, việc “refresh” có thể thực chất là **nạp lại dữ liệu cũ**.

~~~text
09:00:00.000  Primary có v42.
09:00:00.100  Primary COMMIT v43.
09:00:00.120  Redis bị invalidate.
09:00:00.150  Refresh/reload đọc replica vẫn đang ở v42.
09:00:00.160  Redis SET v42 với TTL 300s.
09:00:01.500  Replica mới bắt kịp v43.
~~~

Kết quả: replication lag chỉ khoảng 1,4 giây nhưng cache có thể giữ v42 nhiều phút. Tránh lỗi bằng:

1. **Read primary** cho refresh đòi read-after-write.
2. **MinVersion/commit watermark**: chỉ tin replica nếu chứng minh đã replay tới mốc yêu cầu.
3. Nếu chưa bắt kịp, bounded wait rồi primary fallback hoặc lỗi có kiểm soát.
4. **Không publish result cũ** vào cache key/generation dành cho version mới.
5. Với metadata công khai chỉ đòi eventual consistency, định nghĩa ngân sách độ cũ và quan sát, không hứa ngay lập tức mới.

Một preload job chạy từ replica cũng phải kiểm tra điều tương tự. **Nạp trước không đồng nghĩa nạp đúng version.**

## 15. Negative caching khi reload và refresh

Nếu `GET /courses/9999` trả không có bản ghi từ nguồn đáng tin, có thể tạo sentinel `NOT_FOUND` với TTL ngắn để tránh cùng một key luôn miss:

~~~text
Key: course-not-found:v1:t17:id9999
Value: CONFIRMED_NOT_FOUND
TTL: 10 giây (ví dụ)
~~~

Tuy nhiên:

- Timeout/503/mất kết nối là **UNKNOWN/ERROR**, không phải NOT_FOUND.
- Read replica chưa replay một create có thể trả 0 dòng; không negative-cache như bằng chứng tuyệt đối nếu client yêu cầu read-your-writes.
- Sentinel có thể thành sai khi object được tạo sau đó; invalidate khi create/restore hoặc dùng TTL âm tính đủ ngắn theo hợp đồng.
- Nếu một nguồn 403 bị ánh xạ thành 404 để giấu tồn tại, không được chia sẻ 404 đó như “không tồn tại” cho các user/tenant khác.
- Refresh lỗi của sentinel không phải lý do để gia hạn sentinel vô hạn.

Single-flight cũng có lợi cho **cùng key không tồn tại**, vì nhiều request tới trước khi sentinel được ghi vẫn có thể đồng loạt query DB.

## 16. Chống cache stampede khi nạp và làm mới

Một key nóng nhận `1.000 request/s`; một lần DB load mất `80 ms`. Nếu key vừa expire và mọi request tự load, ước lượng bậc lớn:

~~~text
1.000 req/s * 0,08s = ~80 request
~~~

Có thể có hàng chục lượt source load cùng key trước khi entry mới xuất hiện. Nếu DB chậm lên 400ms vì quá tải, số request rơi vào cửa sổ miss có thể tăng tới khoảng 400 theo cùng ước lượng. Không coi các con số này là dự báo chính xác — traffic burst, queue và timeout còn ảnh hưởng.

### 16.1. Bộ công cụ chống dồn tải

| Cách | Tác động chính | Giới hạn |
| --- | --- | --- |
| Single-flight per-key | Một loader/nhóm waiter cho key trong một instance | Không gộp các JVM khác |
| Caffeine atomic loading | Giảm load trùng cùng key tại cache local | Không tự điều phối Redis cluster |
| Spring `sync=true` nếu provider hỗ trợ | Yêu cầu đồng bộ callback nạp | Không mặc định distributed lock |
| Redis lease + owner token | Điều phối một loader shared key | Cần timeout, safe unlock, version fencing |
| SWR | Trả stale được phép trong lúc refresh | Không dùng cho quyền/số dư cần đúng tức thời |
| TTL jitter | Dàn trải hết hạn nhiều key | Không tự xử lý một hot key sau evict |
| Preload/prewarm hot keys | Giảm cold misses của tập key dự đoán | Tốn memory/source load; có thể bị stale trước traffic |
| Global bulkhead/load rate limit | Bảo vệ DB khi nhiều key khác nhau miss | Một phần request phải chờ hoặc bị từ chối |

### 16.2. Warm-up cũng có thể tự tạo stampede

Giả sử deployment đưa 20 JVM vào chạy, mỗi JVM preload cùng 500 key, L2 Redis vừa mất dữ liệu:

~~~text
20 instances * 500 keys = 10.000 lượt load tiềm năng
~~~

Chưa chắc mọi lượt load vào DB vì có coalescing và cache fills, nhưng đây là một **nguy cơ**. Cần coordination, preload ở L2 trước, giới hạn QPS/concurrency, chia tải theo batch, jitter và ramp traffic. Warm-up tốt phải giảm cold misses **mà không gây cold-start overload**.

## 17. Vận hành khi nguồn hoặc cache lỗi

| Sự cố | Điều có thể xảy ra | Hành vi cần thiết |
| --- | --- | --- |
| Source timeout khi reload | Request chờ lâu hoặc thất bại | Deadline, retry có giới hạn, không cache lỗi thành not-found |
| Source timeout khi refresh | Value cũ vẫn nằm trong cache | Giữ cũ chỉ trong chính sách stale/hard cutoff; ghi metric |
| Redis outage | L1 miss có thể đổ trực tiếp vào DB | Bulkhead/circuit breaker và fallback đúng nghiệp vụ |
| Caffeine eviction sớm | Key nóng mất dù chưa đến TTL | Phối hợp load, đo memory/admission/evictions |
| Job preload lỗi nửa chừng | Một phần key cold | Báo kết quả từng key/batch, readiness không chỉ “job chạy xong” |
| Job preload chạy chồng | Nhiều batch nạp cùng key | Job lease/idempotency, coalescing và capacity limit |
| Loader cũ tới muộn | Có thể ghi lùi sourceVersion | Conditional put/generation |
| Invalidation bị trễ | Entry mới đã sai nhưng vẫn hit | TTL safety net, event lag metric, path cần consistency mạnh |
| Replica lag | Reload/refresh trả value trước commit mới | MinVersion, primary/verified replica, không publish stale |
| Deadline warm-up không đạt | Instance có thể vẫn cold | Ramp chậm hoặc không đưa vào tuyến traffic nhạy cảm |

**Không nên phản ứng với lỗi refresh bằng vòng retry không giới hạn.** Retry storm có thể duy trì outage và làm source không thể phục hồi. Với các source đắt, cân nhắc circuit breaker, exponential backoff có jitter, giới hạn concurrency và DLQ/job reconciliation khi có tác vụ nền.

## 18. Chọn chiến lược theo dữ liệu và SLA

| Nhóm dữ liệu | Cách nạp phù hợp | Refresh/TTL | Giải pháp khi thiếu |
| --- | --- | --- | --- |
| Metadata công khai thay đổi ít | Cache-aside; preload hot keys trước giờ cao điểm | Refresh theo truy cập, SWR ngắn nếu được phép | Reload có single-flight |
| Danh sách top khóa học | Preload/refresh theo batch có version | Group generation, hard cutoff | Có thể trả stale theo ngân sách được duyệt |
| Query phân trang nhiều filter | Load theo nhu cầu; preload chỉ top queries | TTL ngắn hoặc invalidation theo dependency | Không cố preload mọi biến thể |
| Thông tin cá nhân theo user | Load theo nhu cầu, key đầy đủ scope | TTL và invalidation theo quyền | Không warm-up hàng loạt dữ liệu nhạy cảm |
| Quyền truy cập/khóa tài khoản | Nguồn có thẩm quyền cho quyết định | Không serve stale nếu cần hiệu lực ngay | Fail closed/đường kiểm tra nhất quán theo chính sách |
| Tồn kho khi checkout | Đọc/kiểm tra ở transaction nguồn | Cache chỉ hỗ trợ hiển thị gần đúng nếu được phép | Không quyết định bán bằng cache stale |
| Asset immutable theo content hash | Preload CDN/cạnh khi hữu ích | TTL dài có versioned URL | Cache miss nạp lại asset |

Các lựa chọn phụ thuộc yêu cầu sản phẩm và failure model. “Warm-up cho nhanh” không hợp lý nếu nó làm cache chứa dữ liệu sai tenant hoặc đọc từ nguồn chưa xác minh.

## 19. Metrics phân biệt từng mục tiêu

Nếu chỉ theo dõi hit ratio, không biết preload có hữu ích không, refresh có chạy lỗi không hoặc warm-up có tạo đỉnh tải source hay không.

| Metric logic | Mục đích | Cách đọc |
| --- | --- | --- |
| `cache_lookup_total`: fresh_hit, stale_hit, miss, error | Phân biệt dữ liệu phục vụ | Hit cao nhưng stale cao có thể không đạt |
| `reload_total`: started/success/failure | Lượt nạp từ nguồn khi miss/buộc reload | Tăng đột biến khi TTL/evict |
| `refresh_total`: started/success/failure/skipped | Hiệu quả làm mới background | Refresh error không được bị giấu |
| `refresh_duration_seconds` p95/p99 | Thời gian làm mới value | Loader chậm làm stale window tăng |
| `preload_attempt_total` / `preload_success_total` | Job đã cố nạp và nạp thành công bao nhiêu key | Thành công kỹ thuật không đồng nghĩa key hữu ích |
| `preload_useful_hit_ratio` | Tỉ lệ key preload thực sự được truy cập trong cửa sổ mục tiêu | Thấp nghĩa là preload lãng phí |
| `warmup_ready_ratio` | Phần tập hot keys đủ sẵn sàng | Có đạt ngưỡng trước rollout? |
| `warmup_duration_seconds` | Thời gian tới readiness | Dễ so sau các deployment |
| `source_load_inflight` / `coalesced_total` | Số loader và waiter gộp theo key | Kiểm soát stampede |
| `stale_fill_rejected_total` | Số loader bị chặn vì version/generation cũ | Race có đang xảy ra? |
| `stale_age_seconds` và `source_version_lag` | Độ mới của dữ liệu đã trả | Có vượt budget freshness? |
| Redis/Caffeine memory, eviction, entries | Chi phí lưu trữ | Preload có gây eviction key nóng? |
| DB QPS, CPU, pool wait | Nguồn có thực sự giảm tải? | Warm-up không được đẩy nguồn vào overload |
| API latency p50/p95/p99, lỗi | Trải nghiệm người dùng | Nhanh nhưng sai dữ liệu không đạt |

Tên metric chỉ mang tính minh họa. Không gắn event ID, user ID, full cache key hay token vào metric label vì cardinality cao và nguy cơ lộ dữ liệu. Nếu cần tìm một hot key, dùng tracing/log lấy mẫu có kiểm soát truy cập.

### 19.1. Ví dụ tiêu chí readiness

Một nhóm có thể đặt ngưỡng **minh họa** trước khi tăng traffic:

~~~text
Hot key coverage:  95% tập khóa quan trọng đã có value đủ mới
Preload source QPS: không quá 200/s
Cache memory:     không quá 75% ngân sách ở giai đoạn warm-up
API p95:          <= 180 ms trên canary traffic đại diện
Freshness:        không nhận entry dưới minVersion được yêu cầu
~~~

Các con số cần chọn dựa trên benchmark và SLO nghiệp vụ, không phải giá trị mặc định. Nếu preload đủ 95% key nhưng 5% còn lại chiếm 80% traffic, hệ thống vẫn không sẵn sàng. Nên đo **weighted coverage theo tần suất truy cập/độ quan trọng**, không chỉ đếm key.

### 19.2. So sánh bốn nhóm hiệu quả

- **Reload:** đo latency mỗi lần load, số load trùng, error rate.
- **Refresh:** đo age trước/sau, tỉ lệ thành công, số stale served, tác động DB QPS.
- **Preload:** đo số key đã nạp, tỉ lệ được dùng, chi phí memory và tải nguồn trước traffic.
- **Warm-up:** đo readiness, p95/p99 khi traffic tăng, tốc độ hội tụ hit ratio, thời gian hoàn tất và tính đúng đắn.

## 20. Ma trận kiểm thử bắt buộc

| Ca thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Reload khi miss | Cache absent, source thành công | Một value đúng được publish, request nhận đúng |
| Concurrent miss hot key | 100 GET cùng key | Số source loads được gộp theo phạm vi thiết kế |
| Refresh eligible | Entry quá 60s nhưng chưa expired | Refresh bắt đầu theo cơ chế, không sai hard TTL |
| Refresh thất bại | Source timeout trong cửa sổ stale hợp lệ | Không reset loadedAt, metric lỗi, fallback đúng |
| Refresh vượt hard cutoff | Source tiếp tục lỗi khi entry quá tuổi | Không trả stale vô hạn |
| Force reload | Cache còn hit v41, nguồn v42 | Đọc nguồn được xác minh, không dùng v41 cho yêu cầu bắt buộc mới |
| Refresh cũ hoàn tất muộn | Loader A v41, writer commit v42, loader B publish v42 | A không ghi đè v42 |
| Preload trước traffic | Tập 100 hot keys, 80 được nạp | Readiness ghi rõ 80/100, không tự báo hoàn tất |
| Preload không ai dùng | Tập key ít truy cập, RAM hạn chế | Theo dõi usefulness và eviction, điều chỉnh chọn key |
| Warm-up 8 instance | Tất cả JVM mới cold, Redis shared nóng | Không nhầm L2 readiness với L1 readiness |
| Warm-up đồng loạt | 20 instance cùng preload 500 key | Nguồn không vượt limit và không tạo miss storm |
| Redis outage | L1 miss và Redis unavailable | Có backpressure/deadline, không vô hạn bypass DB |
| Negative hot key | ID thiếu, request đồng thời | Gộp load, chỉ cache not-found khi nguồn xác nhận |
| Create sau negative cache | ID vừa được tạo sau sentinel | Invalidation và read-your-writes theo hợp đồng |
| Replica lag | Primary v42, replica v41 khi reload | Không publish v41 cho request cần v42 |
| Invalidation sau commit | Writer cập nhật object và page phụ thuộc | Các cache liên quan được làm mới/evict theo SLO |
| Cache multi-tenant | Hai tenant cùng ID | Không gộp loader hay trả value chéo scope |
| Spring self-invocation | Job gọi phương thức cache nội bộ cùng bean | Test phát hiện interceptor không chạy khi cấu hình proxy |
| Deployment DTO mới | Cache còn bytes schema cũ | Reader không deserialize sai contract |
| Memory pressure | Preload quá nhiều key | Eviction được đo; không tự đẩy hot keys ra ngoài |

### 20.1. Bài test race có barrier

~~~text
T0: DB primary = course v41; Redis MISS.
T1: Refresh loader A đọc v41; tạm dừng ngay trước cache SET.
T2: Writer commit course v42; invalidate và nâng generation.
T3: Loader B đọc nguồn đủ mới, publish v42.
T4: Cho loader A tiếp tục, cố publish v41.
T5: GET yêu cầu minVersion=42 từ một instance khác.

ASSERT:
  - Trả v42 hoặc lỗi phù hợp, tuyệt đối không trả v41.
  - A không được ghi đè entry mới/generation hiện hành.
  - Không có future/lock bị giữ mãi.
  - Số source loads, p99 và error rate nằm trong mục tiêu.
~~~

Thử với database/Redis/Caffeine thật ở môi trường tích hợp khi cần xác minh atomic compare-and-set, proxy Spring và propagation. Mock đơn giản không thể hiện đầy đủ race của network, nguồn và cache provider.

## 21. Bài tập tình huống

Một nền tảng học trực tuyến có:

- 8 instance Spring Boot, mỗi instance có Caffeine L1.
- Redis L2 dùng chung, PostgreSQL primary + một read replica.
- 20.000 khóa học nhưng 300 khóa học tạo ra 80% traffic.
- TTL L1 = 30 giây, TTL L2 = 180 giây.
- Thời gian nguồn đọc bình thường = 120 ms.
- Lúc 08:59 chuẩn bị đón 6.000 người dùng vào lớp lúc 09:00.

Nhóm dự tính triển khai:

1. Cron job nạp **toàn bộ 20.000 key** lúc 08:59.
2. Spring `@Cacheable(sync=true)` cho `GET /courses/{id}`.
3. Caffeine `refreshAfterWrite(60s)` kết hợp `expireAfterWrite(180s)`.
4. Khi admin sửa khóa học, Redis `DEL` key và mọi GET miss đọc read replica; đôi khi replica chậm 2 giây.
5. Service báo “warm-up completed” ngay khi cron job kết thúc, không kiểm tra cache hit hay memory.

**Câu hỏi:**

1. Những bước nào là preload, refresh, reload và warm-up? “Cron hoàn tất” có tương đương “warm-up đạt” không?
2. Vì sao preload cả 20.000 key có thể làm kết quả xấu hơn preload 300 hot keys?
3. `@Cacheable(sync=true)` có bảo đảm một source load duy nhất trên cả 8 JVM không?
4. Khi L1 mới lạnh nhưng Redis L2 đã nóng, cần preload trực tiếp DB cho từng instance không?
5. Nếu Caffeine đã đủ điều kiện refresh nhưng không có request vào key, có bảo đảm refresh chạy ngay không?
6. Một reload sau Redis `DEL` có thể ghi lại version cũ vì nguyên nhân gì?
7. Thiết kế kế hoạch warm-up có rate limit, readiness và nguyên tắc rollback/ramp traffic.
8. Chọn ít nhất sáu metrics và năm ca kiểm thử để chứng minh latency, DB load, freshness và memory.

### 21.1. Gợi ý lời giải

**1.** Cron chủ động nạp trước là preload; Caffeine làm mới value đã có theo ngưỡng là refresh; cache miss/force read nguồn là reload; warm-up là **toàn quá trình** chuẩn bị tập key và đo readiness. Cron chạy xong không chứng minh hệ thống sẵn sàng.

**2.** 300 key tạo 80% traffic; nạp 20.000 key vừa tốn nguồn, vừa chiếm memory và có thể evict key nóng. Chọn top hot keys rồi đo tỉ lệ được truy cập và QPS.

**3.** Không mặc định. `sync=true` phụ thuộc provider; Caffeine L1 chỉ gộp trong mỗi instance, Redis L2 không tự được bảo vệ bằng một distributed lock trên toàn hệ thống.

**4.** Không nhất thiết. Có thể nạp L1 qua Redis shared hit, không làm 8 JVM cùng truy vấn DB. Chỉ prewarm local những key thật sự cần và giới hạn tổng tải.

**5.** Không. `refreshAfterWrite` thường chỉ khiến entry đủ điều kiện refresh khi được truy cập/cơ chế refresh liên quan, không mặc định scheduler làm mới đúng mốc.

**6.** Read replica chưa replay mutation; cache miss có thể tải snapshot cũ với TTL mới. Cần primary/verified replica, minVersion/commit watermark, conditional put/generation theo consistency SLO.

**7.** Preload trước traffic những hot keys từ nguồn đủ mới, dùng rate limit/batch, kiểm tra weighted hit coverage và memory, canary traffic rồi ramp từng bước. Nếu không đạt readiness, giữ lưu lượng ở mức an toàn thay vì thả đồng loạt.

**8.** Đo preload useful-hit ratio, warm-up readiness/duration, refresh success/failure, source load concurrency, Redis/Caffeine hit/miss, DB QPS, p95/p99, cache memory/eviction, stale age/sourceVersion và stale fill rejected. Test cold start nhiều instance, refresh lỗi/hard cutoff, replica lag, stale fill, negative key và memory pressure.

## 22. Checklist thiết kế làm mới cache

~~~text
Từ đang dùng là refresh, reload, preload hay warm-up?
Thao tác là callback load hay chính sách phục vụ request?
Cache key đã đầy đủ tenant, locale, quyền, filter, schema version?
Value được nạp từ nguồn nào: primary, replica, index hay projection?
Nguồn có đáp ứng minVersion/commit progress của request không?
Refresh trigger theo access, timer, event hay thao tác thủ công?
Khi refresh đang chạy, có được trả entry cũ không và tới khi nào?
Hard cutoff, SIE, SWR có được định nghĩa theo loadedAt thực không?
Refresh thất bại có bị reset tuổi value vô hạn không?
Reload trên cache miss có single-flight/bulkhead/deadline không?
Preload tập key nào, từ thống kê nào, trước traffic bao lâu?
Preload có ưu tiên hot keys và hạn chế batch/source QPS không?
Warm-up readiness dựa trên key count hay weighted hit/latency?
Nhiều JVM warm-up có bị stampede vào Redis/DB không?
Redis L2 và Caffeine L1 có cùng giới hạn nguồn/độ mới không?
Spring @Cacheable/@CachePut/@CacheEvict có chạy qua proxy đúng không?
Cache provider có hỗ trợ sync=true/refresh và giới hạn gì?
After-commit invalidation có bị bỏ sót khi process crash không?
Loader cũ có thể SET value trước mutation sau khi writer đã evict không?
SourceVersion/generation/conditional put có ngăn ghi lùi và key trống?
Negative cache có phân biệt confirmed not-found với source error?
TTL, eviction và memory có khiến key nóng liên tục bị mất không?
Metrics có phân biệt preload success và preload usefulness không?
Đã thử refresh timeout, Redis outage, concurrency, replica lag, rollout?
Đã đo p95/p99, DB QPS, freshness SLO, capacity trước và sau thay đổi?
~~~

**Ghi nhớ:** **Reload** là công việc lấy lại value từ nguồn; **refresh** là cách làm mới entry đang có, có thể giữ bản cũ trong giới hạn; **preload** là chủ động nạp key trước nhu cầu; **warm-up** là quá trình chuẩn bị cache đến mức sẵn sàng phục vụ, có thể dùng cả ba thao tác kia. Thiết kế tốt không chỉ chọn thuật ngữ mà phải nêu rõ trigger, điểm publish, TTL/hard cutoff, quyền, đồng thời, nguồn đọc, tính nhất quán và ngân sách tải. Chỉ khi đo cả **độ mới, độ trễ, số lượt đọc nguồn và bộ nhớ**, việc làm mới cache mới thực sự phục vụ mục tiêu DATA_CACHING.
