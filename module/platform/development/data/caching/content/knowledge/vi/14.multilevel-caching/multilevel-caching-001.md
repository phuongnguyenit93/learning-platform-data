# Mô hình L1 trong tiến trình, L2 dùng chung và nguồn dữ liệu

> **Học phần:** DATA_CACHING · **Chương:** Cache nhiều tầng

Một ứng dụng có thể dùng cache cục bộ ngay trong JVM để đọc rất nhanh, đồng thời dùng Redis để nhiều instance chia sẻ dữ liệu đã nạp. Khi cả hai tầng đều không có giá trị, ứng dụng mới truy vấn database hoặc dịch vụ nguồn. Kiến trúc này thường được gọi là **cache nhiều tầng** (*multilevel caching*), trong đó **L1** là cache trong tiến trình, **L2** là cache dùng chung và **source** là nơi có thẩm quyền quyết định dữ liệu.

Đặt thêm L1 có thể giảm số lần đi qua mạng tới Redis và cải thiện độ trễ p95/p99 của các khóa nóng. Nhưng điều đó cũng tạo ra **nhiều bản sao không tự đồng bộ**: một instance Caffeine có thể còn phiên bản cũ ngay cả khi Redis đã xóa key và database đã commit bản mới. Một cache miss ở L2 còn có thể nạp dữ liệu lỗi thời từ read replica. Vì thế, mô hình này phải được thiết kế như **một hệ thống đọc-ghi và nhất quán có chủ đích**, không chỉ là ghép hai thư viện cache.

Trong module **DATA_CACHING**, chúng ta học cách giảm độ trễ và tải nguồn trong khi kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài học trình bày luồng đọc/ghi L1 → L2 → source, cache key, TTL, eviction, invalidation, chống cache stampede, mô hình nhiều instance với Caffeine và Redis, vai trò của Spring Cache, các lỗi thường gặp, đo lường và bài tập thực hành.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò, phạm vi chia sẻ và tính bền vững của **Caffeine L1**, **Redis L2** và **nguồn dữ liệu**.
2. Vẽ đúng luồng **L1 hit**, **L1 miss/L2 hit**, **L1+L2 miss**; xác định nơi đọc và nơi ghi trả về.
3. Phân biệt **TTL vật lý** với **tuổi dữ liệu tại nguồn**, từ đó đặt giới hạn độ cũ khi dữ liệu được sao chép giữa các tầng.
4. Thiết kế invalidation sau DB commit tới Redis và các L1, đồng thời nhận diện khoảng trễ, sự kiện bị bỏ lỡ và **stale fill**.
5. Ngăn cache stampede trong một JVM và giữa nhiều instance mà không làm nguồn dữ liệu bị quá tải.
6. Hiểu vì sao Spring `@Cacheable` hoặc `CompositeCacheManager` không tự tạo một pipeline L1 → L2 đầy đủ.
7. Định lượng hit ratio, số lượt đọc nguồn, độ trễ kỳ vọng, bộ nhớ và kiểm thử các failure mode quan trọng.

## 2. Cấu trúc cơ bản của ba lớp

~~~mermaid
flowchart TD
    Client["Client / HTTP request"] --> Router["Load balancer"]
    Router --> A["API instance A"]
    Router --> B["API instance B"]
    A --> L1A["Caffeine L1 của A"]
    B --> L1B["Caffeine L1 của B"]
    L1A -->|"Local miss"| L2["Redis L2 dùng chung"]
    L1B -->|"Local miss"| L2
    L2 -->|"Shared miss"| DB["Nguồn dữ liệu có thẩm quyền"]
    DB -->|"Value / version"| L2
    L2 -->|"Value"| L1A
    L2 -->|"Value"| L1B
~~~

Các mũi tên mô tả **luồng logic**. Ứng dụng có thể không ghi mọi kết quả vào cả hai tầng (ví dụ entry quá lớn không được nhận vào L1), và luồng write/invalidation cần được thiết kế riêng.

| Lớp | Vị trí | Lợi ích | Hạn chế cần nhớ |
| --- | --- | --- | --- |
| **L1 — In-process** | Heap của mỗi JVM; ví dụ Caffeine | Truy cập rất nhanh, không round trip mạng | Mỗi instance có bản sao khác nhau; mất khi restart; chiếm heap/GC |
| **L2 — Shared cache** | Redis qua mạng, dùng chung giữa các instance | Chia sẻ bản sao; giảm truy cập nguồn khi L1 miss; có thể dùng TTL và cấu trúc key thống nhất | Network latency, tài nguyên Redis, lỗi kết nối; không tự làm sạch các L1 |
| **Source** | PostgreSQL primary/replica, service hoặc read model | Nơi truy xuất/kiểm tra dữ liệu thật theo hợp đồng | Chậm và đắt hơn; có thể có replica lag hoặc lỗi tạm thời |

**Nguồn dữ liệu** không phải lúc nào cũng là “database primary đang mới nhất”. Nếu L2 miss và loader đọc từ replica, search index hoặc projection cập nhật bất đồng bộ, độ mới của **chính nguồn đọc** phải được đánh giá theo yêu cầu API.

### 2.1. L1 không phải Redis client-side cache mặc định

Ở mô hình bài học, L1 là cache **do ứng dụng quản lý**, chẳng hạn một `Cache<K,V>` của Caffeine trong JVM. Redis có cơ chế client-side caching/tracking ở một số chế độ riêng, nhưng không nên mặc định nó tự được bật hoặc tương đương Caffeine L1. Việc liên kết invalidation giữa L1 và Redis cần được cấu hình hoặc lập trình có chủ đích.

### 2.2. “Một Redis dùng chung” không đồng nghĩa “một trạng thái cache”

Giả sử API A và API B cùng chạy một bản ứng dụng:

~~~text
Redis L2 : product 735 = version 42
API A L1 : product 735 = version 42
API B L1 : product 735 = version 41
Database : product 735 = version 42
~~~

Nếu request vào API B và L1 hit, **không có lệnh Redis GET nào xảy ra**. Redis đã có v42 vẫn không thể sửa câu trả lời v41 từ L1 của B. Đây là vấn đề cốt lõi phải giải quyết ở kiến trúc nhiều tầng.

## 3. Luồng đọc chuẩn: L1 → L2 → nguồn

Mỗi lần request cần dữ liệu, ứng dụng nên có một **quy tắc thống nhất** để phân loại hit/miss và chọn tầng.

### 3.1. Trường hợp 1 — L1 hit

~~~text
Request -> validate scope/authorization -> Caffeine L1 HIT
        -> kiểm tra freshness/version cần thiết -> trả value
~~~

Ưu điểm: không cần kết nối Redis hay database, thường đạt độ trễ rất nhỏ. Nhưng L1 hit chỉ an toàn khi value đúng **tenant, locale, contract version, quyền và giới hạn độ mới**. Một value vẫn trong TTL local có thể đã sai do nguồn đổi; nếu endpoint cần nhất quán mạnh, phải có cơ chế xác nhận phù hợp thay vì mặc định tin L1.

### 3.2. Trường hợp 2 — L1 miss, L2 hit

~~~text
Request -> Caffeine MISS -> Redis HIT -> validate envelope
        -> có thể đưa vào L1 -> trả value
~~~

Việc “làm ấm” L1 từ Redis thường giúp những request tiếp theo không phải qua mạng. Tuy vậy cần giữ metadata như `loadedAt`, `sourceVersion`, `hardExpiresAt` hoặc generation, nếu hệ thống có giới hạn freshness. Không nên coi một bản L2 đã sống 119 giây là **dữ liệu mới ở tuổi 0** chỉ vì nó vừa được đưa vào L1.

### 3.3. Trường hợp 3 — L1 và L2 cùng miss

~~~text
Request -> Caffeine MISS -> Redis MISS
        -> phối hợp loader theo key
        -> đọc nguồn phù hợp consistency requirement
        -> ghi value hợp lệ vào Redis
        -> tùy chính sách, đưa vào Caffeine
        -> trả value
~~~

Đây là đường **đắt nhất** vì có thể truy vấn database, gọi dịch vụ khác hoặc tính toán projection. Khi một key nóng bị miss, nhiều instance có thể đi vào cùng nhánh này và tạo **cache stampede**.

### 3.4. Ví dụ sequence cho lần đầu đọc

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API A
    participant L1 as Caffeine A
    participant L2 as Redis
    participant DB as Source
    C->>A: GET course 735
    A->>L1: get(key)
    L1-->>A: MISS
    A->>L2: GET key
    L2-->>A: MISS
    A->>DB: Load course 735
    DB-->>A: CourseView v42
    A->>L2: Conditional SET value v42 + TTL
    A->>L1: put value v42 với deadline hợp lệ
    A-->>C: 200 CourseView v42
    C->>A: GET course 735 lần tiếp
    A->>L1: get(key)
    L1-->>A: HIT v42
    A-->>C: 200 từ L1
~~~

Trong thực tế, cần xác định hành vi khi Redis `SET` thất bại nhưng nguồn đã đọc thành công: có được trả value cho client mà không cache không? Thông thường có thể trả **kết quả nguồn hợp lệ** và ghi metric cache failure; chính sách với dữ liệu nhạy cảm hoặc phụ thuộc transaction cần được định nghĩa cụ thể.

## 4. Mã giả luồng đọc có kiểm soát

~~~text
readCourse(request, requirement):
    principal = authenticate(request)
    authorize(principal, request)
    key = canonicalKey(
        tenantId, courseId, locale, cacheContractVersion, visibilityScope)

    l1Entry = l1.getIfPresent(key)
    if usable(l1Entry, request, requirement):
        metric("l1_hit")
        return l1Entry.value

    l2Entry = l2.getBestEffort(key)
    if usable(l2Entry, request, requirement):
        metric("l2_hit")
        maybePutL1(key, l2Entry, remainingAllowedLifetime(l2Entry))
        return l2Entry.value

    metric("source_miss")
    result = coordinatedLoad(key, requirement, lambda:
        source.readMeetingRequirement(request, requirement))

    if result is SOURCE_ERROR:
        return errorByPolicy(result)

    if result is CONFIRMED_NOT_FOUND:
        maybeNegativeCacheWithSeparatePolicy(key, requirement)
        return NOT_FOUND

    envelope = wrapWithSourceVersionAndDeadlines(result)
    publishResult = publishIfVersionAndGenerationAllow(key, envelope)
    if publishResult is ACCEPTED:
        maybePutL1(key, envelope, remainingAllowedLifetime(envelope))
    else:
        # Không đưa bản bị từ chối vào L1; nếu cần, đọc lại bản mới hơn.
        invalidateL1IfOlder(key, envelope.sourceVersion)

    if not satisfiesConsistencyRequirement(result, requirement):
        return CONSISTENCY_NOT_SATISFIED
    return result.value
~~~

Đây là **mã giả thiết kế**, không phải một implementation hoàn chỉnh có thể copy vào production. Các hàm `usable`, `coordinatedLoad`, `publishIfVersionAndGenerationAllow` và `source.readMeetingRequirement` phải được triển khai với transaction, tính nguyên tử, timeout và chính sách độ mới phù hợp.

**Chi tiết dễ quên:** Sau khi loader chờ coordination, nó nên **kiểm tra cache lại** trước khi đọc nguồn; một worker khác có thể đã fill key. Đồng thời một request bị hết deadline không nên giữ chờ Redis lock hoặc Future vô hạn.

## 5. Thiết kế cache key và phạm vi chia sẻ

Một key dùng chung phải biểu diễn đúng **cùng một câu trả lời** cho những request được phép chia sẻ dữ liệu.

Ví dụ một khóa học công khai:

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

Giải thích:

- `course-public`: loại projection/value, không đồng nghĩa cache toàn bộ entity.
- `v3`: cache contract/schema version; đổi khi cấu trúc/ý nghĩa value không tương thích.
- `tenant=17`: tách phạm vi dữ liệu giữa tenant.
- `locale=vi`: tách nội dung ngôn ngữ.
- `id=735`: định danh khóa học.

Một cache cho người dùng cá nhân có thể cần thêm `userId` hoặc quyền/nhóm giá nếu representation thay đổi theo các chiều đó. **Không nên đưa trực tiếp token hoặc dữ liệu bí mật vào key**; dùng định danh/scope chuẩn hóa hoặc hash có chủ đích và vẫn kiểm tra quyền riêng biệt.

### 5.1. Hai tầng phải hiểu cùng một contract

Nếu L1 và L2 dùng cách xây key khác nhau, có thể phát sinh:

- Redis đã evict `course-public:v3:t17:vi:735` nhưng Caffeine đang lưu key `735` nên không xóa đúng.
- Key L1 không có locale nên một request tiếng Anh nhận bản tiếng Việt.
- L1 DTO v3 đọc L2 bytes v2 rồi deserialize sai.
- Một negative sentinel/`null` bị diễn giải nhầm thành cache miss.

Tốt nhất nên dùng một **hàm canonical key** và định nghĩa envelope/serializer rõ. Trong Spring Cache, key của `@Cacheable` và key dùng khi `@CacheEvict` phải khớp hoàn toàn nếu muốn xóa đúng entry.

### 5.2. Không gộp dữ liệu chưa chắc được chia sẻ

Không cache kết quả “user được phép xem course 735” dưới key chỉ có `courseId=735` rồi đưa lên Redis shared cho mọi người. Authentication/authorization phải được áp dụng theo hợp đồng ngay cả trên L1 hit. Có những quyết định bảo mật cần đọc nguồn có thẩm quyền thay vì dùng stale L1/L2.

## 6. TTL của L1, L2 và giới hạn tuổi dữ liệu

Một quy tắc khởi đầu thường gặp là **L1 TTL ngắn hơn L2 TTL**, ví dụ:

~~~text
Caffeine L1 expireAfterWrite: 15 giây
Redis L2 EX:                120 giây
Nguồn dữ liệu:              PostgreSQL
~~~

Điều này khiến L1 ngừng giữ bản sao local tương đối sớm, trong khi Redis còn khả năng trả hit cho lần miss L1 tiếp theo. Nhưng **TTL ngắn hơn không tự chứng minh L1 luôn mới hơn L2**: khi L1 nạp từ Redis, nó chỉ sao chép value mà Redis có tại thời điểm đó.

### 6.1. Bẫy reset tuổi dữ liệu khi đẩy L2 lên L1

~~~text
t0       Redis nạp snapshot v41, TTL 120s
t0+119s  API B L1 miss, lấy v41 từ Redis
t0+119s  API B put L1 với TTL mới 15s
t0+120s  Redis hết hạn
t0+130s  API B vẫn có thể hit v41 từ L1
~~~

Nếu business quy định bản sao không được phục vụ sau **120 giây tính từ lần nạp nguồn**, thiết kế trên đã vượt ngân sách. Cách phù hợp là lưu `loadedAt` hoặc `hardExpiresAt` trong envelope và tính tuổi **xuyên mọi tầng**:

~~~text
remainingLifetime = max(0, hardExpiresAt - now)
localLifetime = min(configuredL1Ttl, remainingLifetime)
~~~

Đối với Caffeine TTL cố định theo cache, có thể kiểm tra **deadline logic trên mỗi lần hit** thay vì giả định `expireAfterWrite` động theo từng entry. Nếu dùng expiration từng entry/Expiry API, phải triển khai cẩn thận và thử thời gian. Trong cả hai cách, một bản L2 stale không trở thành fresh chỉ vì vừa được copy sang L1.

### 6.2. TTL vật lý không phải invalidation

- Redis `EX` điều khiển thời điểm key hết hạn ở L2.
- Caffeine `expireAfterWrite` giới hạn tuổi kể từ lần put ở L1.
- `maximumSize` và Redis maxmemory có thể eviction sớm vì thiếu RAM.
- **Invalidation** dựa vào nguồn thay đổi, có thể phải loại key ngay trước khi hết TTL.
- **Soft TTL / SWR / SIE** là chính sách phục vụ value đã cũ có điều kiện; không tự phát sinh chỉ bằng việc đặt TTL vật lý.

Khi dữ liệu rất nhạy cảm, TTL 5 giây cũng không đủ bảo đảm không trả kết quả sai **ngay sau một mutation** nếu vẫn có cửa sổ invalidation hoặc loader cũ.

### 6.3. Có nên cho L1 TTL bằng hoặc dài hơn L2?

Vẫn có thể có use case đặc biệt, nhưng phải chỉ rõ kỳ vọng: khi L2 hết hạn hoặc bị evict, L1 có tiếp tục được phép phục vụ không? Với một chính sách “L2 là bản sao dùng chung được invalidation có thẩm quyền”, để L1 sống lâu hơn L2 mà không có generation check có thể gây khó kiểm soát độ cũ. **Quan hệ TTL không thay thế kiểm tra source version và invalidation propagation.**

## 7. Tính toán hit ratio và lợi ích của hai tầng

Gọi:

- `h1`: xác suất **L1 hit** trên toàn bộ request.
- `h2`: xác suất **L2 hit có điều kiện sau khi L1 miss**, không phải hit ratio trên tổng request.
- `R`: số request đọc/giây.

Khi đó, với giả định mọi miss đều đi lần lượt qua các tầng:

~~~text
P(L1 hit)      = h1
P(L2 hit)      = (1 - h1) * h2
P(Source read) = (1 - h1) * (1 - h2)

Source reads/s ≈ R * (1 - h1) * (1 - h2)
Redis GET/s    ≈ R * (1 - h1)
~~~

Giả sử `R = 1.000 req/s`, `h1 = 80%`, `h2 = 75%` **trên số request đã miss L1**:

~~~text
L1 hits/s   = 1.000 * 0,80                   = 800
L2 hits/s   = 1.000 * 0,20 * 0,75             = 150
Source/s    = 1.000 * 0,20 * 0,25             = 50
L2 GET/s    = 1.000 * 0,20                    = 200

Overall cache hit ratio = (800 + 150) / 1.000 = 95%
~~~

Không cộng “80% L1 hit + 75% L2 hit” thành 155%; `h2` là tỉ lệ **có điều kiện**. Phép tính chưa xét Redis outage, refresh/background reads, retries và batch/pipelining.

### 7.1. Độ trễ trung bình kỳ vọng (mô hình đơn giản)

Giả sử `tL1 = 0,2 ms`, `tL2 = 2 ms`, `tDB = 30 ms`, bỏ qua network/app overhead khác:

~~~text
E[cache-path latency]
  ≈ h1 * tL1
    + (1-h1) * [h2 * (tL1+tL2) + (1-h2) * (tL1+tL2+tDB)]

  ≈ 0,8 * 0,2
    + 0,2 * [0,75 * 2,2 + 0,25 * 32,2]
  ≈ 2,1 ms
~~~

Đây là **độ trễ kỳ vọng theo giả định**, không phải dự báo p95/p99. Trong production, đuôi phân phối, serialization, mạng, TLS, connection pool, GC và Redis/DB timeout có thể khiến p99 khác xa trung bình. Hit ratio tốt cũng không đảm bảo không có đỉnh miss khi key nóng hết hạn.

### 7.2. L1 có đáng thêm không?

Nếu Redis trong cùng cụm đã đáp ứng p99 và cost target, một L1 lớn có thể tạo thêm bộ nhớ heap, đường invalidation và chi phí triển khai hơn lợi ích nhận lại. Quyết định nên dựa trên **đo đạc**:

- L1 giảm bao nhiêu Redis GET/s và latency p95/p99?
- L1 có làm stale response tăng không?
- Heap/GC và memory của mỗi instance tăng bao nhiêu?
- Khi số instance tăng, tổng bộ nhớ L1 nhân lên thế nào?
- Có phát sinh contention/load trùng khi L1 cold hoặc L2 outage?

## 8. Đường ghi: database commit rồi xử lý các bản sao cache

Trong cache-aside, đường ghi phổ biến là **ghi nguồn trước**, sau đó invalidation các bản sao liên quan. Không nên mặc định cả DB, Redis và Caffeine tham gia một transaction atomic.

~~~mermaid
sequenceDiagram
    participant W as Command API
    participant DB as Database
    participant E as Outbox publisher / event
    participant Redis as Redis L2
    participant A as Caffeine A
    participant B as Caffeine B
    W->>DB: Transaction UPDATE course và ghi outbox intent
    DB-->>W: COMMIT thành công
    E->>DB: Đọc outbox event đã commit
    DB-->>E: CourseChanged v43
    E->>Redis: Evict key hoặc bump generation
    E->>A: Invalidate local key
    E->>B: Invalidate local key
    Note over A,B: Các bước fan-out có thể trễ hoặc lỗi
~~~

Đối với outbox, ý định event được ghi **cùng transaction DB trước khi commit**, còn publisher giao tới consumer sau commit. Các lệnh evict/bump generation và phát thông báo L1 vẫn có thể đến muộn hoặc lỗi; sơ đồ không ngụ ý có transaction nguyên tử giữa DB và cache. Nếu không dùng outbox, lệnh Redis evict thực hiện sau commit vẫn có khoảng failure giữa hai thao tác.

### 8.1. Evict trước commit có thể tạo sai lệch

~~~text
Writer bắt đầu transaction đổi v42 -> v43.
Writer evict Redis/L1 trước khi commit.
Reader cache miss, đọc database vẫn thấy v42.
Reader đưa v42 vào Redis/L1 với TTL mới.
Writer COMMIT v43.
=> Cache vẫn chứa v42.
~~~

Với cache-aside, invalidation sau commit thường hợp lý hơn; rollback không bị coi là mutation đã thành công. Nhưng **sau commit vẫn không đủ** để loại hết race.

### 8.2. Sau commit vẫn có stale fill

~~~text
Reader A                         Writer
-------------------------------- --------------------------------
Miss cả L1 và L2.
Đọc source v42, tạm dừng.
                                 COMMIT source v43.
                                 Evict Redis.
                                 Broadcast invalidate L1.
Reader A tiếp tục SET v42 vào Redis với TTL mới.
Reader B GET thấy v42.
~~~

Đây là **stale fill after invalidation**. Thêm L1 khiến bản v42 có thể còn được sao chép vào nhiều JVM. TTL dự phòng giúp giới hạn tuổi entry tại mỗi tầng, nhưng không chứng minh đáp ứng yêu cầu đọc mới ngay sau commit.

### 8.3. Invalidate những dependency nào?

Một khóa học đổi danh mục 42 → 43 và trạng thái xuất bản:

~~~text
course-public:id735              (nếu DTO chứa category/status)
category-page:c42:*              (mất một thành viên)
category-page:c43:*              (thêm một thành viên)
category-count:c42 / c43         (tổng số thay đổi)
featured-courses                 (nếu điều kiện chọn bị ảnh hưởng)
search-results:related-filters   (membership/sort thay đổi)
~~~

Chỉ evict cache object không làm query/page/collection tự cập nhật. Một query trước đó **chưa chứa** course 735 cũng có thể sai khi nó **bắt đầu** thỏa điều kiện lọc. Cần bản đồ dependency và có thể dùng group generation thay cho quét/xóa mọi key.

## 9. Đồng bộ invalidation tới mọi Caffeine L1

Redis có thể xóa key chung, nhưng **không có cơ chế mặc định** xóa Caffeine của mọi JVM. Xét timeline:

| Mốc | Redis L2 | API A L1 | API B L1 |
| --- | --- | --- | --- |
| Trước mutation | v42 | v42 | v42 |
| DB COMMIT v43 | v42 | v42 | v42 |
| Redis evict | Miss | v42 | v42 |
| API A nhận event | Miss | Miss | v42 |
| API B chưa nhận event | Miss | Miss | v42 |
| API B nhận event/TTL expire | Miss | Miss | Miss |

Nếu API B chỉ đọc L1 và không biết invalidation đang pending, nó có thể phục vụ v42 trong khoảng trễ. Vì vậy phải quyết định mức nhất quán nghiệp vụ:

- **Eventual consistency có giới hạn:** chấp nhận một khoảng trễ; TTL local là lưới an toàn, phải đo lag thực.
- **Read-your-writes:** request của client vừa ghi phải bypass entry dưới `minSourceVersion` hoặc kiểm tra version/route nguồn đủ mới.
- **Quyền truy cập hoặc quyết định cần strong consistency:** không dựa vào event bất đồng bộ/TTL L1 như bằng chứng luôn mới.

### 9.1. Pub/Sub có thể mất thông báo đối với instance offline

Một cách triển khai là phát `CourseChanged(tenant=17,id=735,version=43)` qua kênh pub/sub và mỗi JVM evict L1. Nhưng nếu instance offline, bị ngắt kết nối hoặc chưa subscribe, pub/sub dạng best-effort **không bảo đảm replay** thông báo đã bỏ lỡ.

Các biện pháp bổ sung gồm:

1. **TTL L1 ngắn, expire-after-write** làm giới hạn dự phòng cho entry hiện tại.
2. **Resync khi reconnect:** làm sạch L1 hoặc kiểm tra shared generation trước khi phục vụ tiếp.
3. **Durable event stream/outbox** khi yêu cầu phân phối tin cậy hơn; consumer cần idempotency, retry và theo dõi lag.
4. **Version/generation ở đường đọc** nếu cần biết entry thuộc thế hệ hiện hành.
5. **Theo dõi invalidation lag** từ DB commit tới khi các instance xử lý event.

Đừng coi việc “event đã được publish” đồng nghĩa “mọi L1 đã evict”.

### 9.2. Transactional outbox chỉ giải quyết một phần

Một pattern đáng tin hơn:

~~~text
BEGIN DB TRANSACTION
  UPDATE course ...
  INSERT outbox(eventId, courseId, sourceVersion, affectedGroups)
COMMIT

Outbox worker:
  publish event -> retry nếu broker lỗi

Invalidation consumer:
  delete L2 / bump generation / fan-out cho L1
  dedupe event nếu cần -> ACK
~~~

Ý định event và mutation cùng commit, giảm khả năng DB commit nhưng không còn dấu vết để phát. Tuy nhiên vẫn có **độ trễ consumer**, sự kiện lặp, Redis outage và L1 offline. Outbox không tự đảm bảo mọi GET sau commit thấy phiên bản mới. Với yêu cầu đó cần kiểm tra ở đường đọc hoặc giao thức nhất quán mạnh hơn.

## 10. Source version và generation: giảm ghi lùi giữa các tầng

### 10.1. Envelope gắn version nguồn

Ví dụ value trả từ Redis/L1:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "courseId": 735,
  "locale": "vi",
  "sourceVersion": 43,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:02:00Z",
  "value": {
    "title": "Thiết kế cache",
    "categoryId": 43,
    "status": "PUBLIC"
  }
}
~~~

`cacheContractVersion` bảo vệ schema/serializer; `sourceVersion` thể hiện phiên bản của đối tượng tại nguồn; `loadedAt` và `hardExpiresAt` hỗ trợ kiểm soát tuổi dữ liệu qua nhiều tầng.

### 10.2. Conditional put / compare-and-set

Để tránh loader v42 ghi đè cache v43, có thể yêu cầu:

~~~text
publish(entry):
    if current entry exists and incoming.sourceVersion < current.sourceVersion:
        reject stale publish
    else if entry belongs to current generation and contract/scope matches:
        accept according to duplicate/version policy
~~~

Phép kiểm tra và ghi phải **nguyên tử** ở Redis, ví dụ Lua script hoặc cơ chế CAS phù hợp. `GET version` rồi `SET` rời rạc giữa nhiều instance vẫn có race. Hai payload **khác nhau với cùng sourceVersion** cần được xem là bất thường/vi phạm hợp đồng version, không đơn giản coi là duplicate hợp lệ.

**Giới hạn quan trọng:** Nếu cache key đang trống sau evict, so với value hiện có sẽ không phát hiện rằng primary đã commit v43. Loader đọc replica v42 vẫn có thể publish v42. Do đó, CAS chưa đủ nếu thiếu **minVersion/commit watermark** hoặc nguồn đọc đủ mới.

### 10.3. Generation theo nhóm cache

Với danh mục có nhiều trang và bộ lọc:

~~~text
category-generation:t17:c42           -> 20
category-page:v4:t17:c42:g20:p0:s20   -> [course IDs...]
~~~

Khi membership thay đổi, generation của danh mục tăng lên 21. Request mới phải đọc generation 21 và dùng key `...:g21:...`; những page g20 có thể vẫn còn trong Redis tới TTL nhưng không được tham chiếu nữa. Loader cũ ghi vào g20 không đầu độc namespace g21.

Tuy nhiên, generation cần được đọc từ **điểm có thẩm quyền đủ mới**. Nếu một JVM cache generation 20 quá lâu, nó vẫn có thể dùng key cũ. Và nếu loader g21 vẫn đọc read replica chưa áp dụng thay đổi, nó có thể nạp **nội dung g20 vào key g21**. Generation và độ mới nguồn là hai vấn đề phải xử lý cùng nhau.

## 11. Cache-aside đọc từ replica có độ trễ

Một source có thể gồm PostgreSQL primary và read replica:

~~~text
Primary COMMIT course version 43.
Redis/L1 nhận lệnh invalidation.
GET miss cả hai tầng.
Loader đọc replica chưa replay, nhận version 42.
Loader SET Redis version 42 với TTL 120s, rồi đưa vào L1.
Replica bắt kịp version 43 sau 1,5 giây.
Cache vẫn có thể trả version 42 cho tới expiry/invalidation mới.
~~~

Một replication lag ngắn đã bị **khuếch đại bởi TTL**; Redis và Caffeine đều hoạt động đúng theo cấu hình lưu trữ nhưng đáp án có thể sai yêu cầu nghiệp vụ.

### 11.1. Chọn nguồn theo consistency requirement

| Yêu cầu đọc | Nguồn/chiến lược | Điều phải chứng minh |
| --- | --- | --- |
| Metadata công khai chấp nhận eventual | Có thể đọc replica khi miss | Stale budget được công bố/giám sát |
| Read-your-writes sau update | Primary hoặc replica đã bắt kịp commit watermark | Cache hit cũng phải đạt `minSourceVersion` |
| Monotonic reads theo client | Cache/replica không trả version thấp hơn đã quan sát | Giữ minVersion/session token |
| Quyền bị thu hồi cần hiệu lực tức thời | Đọc/kiểm tra quyền ở nguồn đủ nhất quán | Không dùng positive permission cache cũ để cho phép |
| Quyết định thanh toán/tồn kho | Transaction và bất biến ở nguồn có thẩm quyền | Cache chỉ hỗ trợ hiển thị, không quyết định chính thức |

Không nhầm mức cô lập giao dịch của replica với tiến độ replication: `REPEATABLE READ` trên replica không làm nó tự có version mới từ primary. Nếu dùng PostgreSQL WAL/LSN hoặc MySQL GTID để xác minh replica bắt kịp, phải dùng đúng loại commit token, đúng replica xử lý query và xử lý failover theo cơ chế tương ứng.

### 11.2. Khi source trả NOT_FOUND

0 dòng từ một replica chưa áp dụng thao tác CREATE không luôn chứng minh bản ghi không tồn tại. Negative caching cần phân biệt:

~~~text
CONFIRMED_NOT_FOUND từ nguồn đủ tin cậy -> có thể cache sentinel ngắn
Timeout / mất kết nối / 503              -> SOURCE_UNAVAILABLE, không NOT_FOUND
Replica chưa replay CREATE                -> trạng thái thiếu có thể tạm thời
403 bị ẩn thành 404 theo chính sách       -> không được cache chung như not-found
~~~

Một sentinel sai ở L2 còn có thể được sao sang L1 và làm lỗi 404 tồn tại ở nhiều instance. Khi có CREATE/RESTORE, phải invalidate negative entry hoặc dùng cơ chế đảm bảo read-after-create theo SLO.

## 12. Chống cache stampede tại cả L1 và L2

Khi Redis key nóng hết TTL hoặc bị evict, các L1 cũng có thể miss gần cùng lúc:

~~~text
API A: 100 requests -> local cache miss -> 1 local loader
API B: 100 requests -> local cache miss -> 1 local loader
API C: 100 requests -> local cache miss -> 1 local loader

=> Nếu không phối hợp thêm, vẫn có 3 loader cùng miss Redis và đọc DB.
~~~

### 12.1. Single-flight trong một JVM

Caffeine có API nguyên tử theo key như `Cache.get(key, mappingFunction)` để gộp việc nạp trong một cache instance. Dùng:

~~~java
Cache<String, CoursePublicView> l1 = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .build();

CoursePublicView value = l1.get(
    key,
    ignored -> loadFromRedisOrSource(key)
);
~~~

Đây là ví dụ ngắn về **local single-flight** với mapping function; cần tách authorization và valid freshness checking khi áp dụng thực tế. Nó không có nghĩa một Caffeine cache object của API A đồng bộ với API B. Với dữ liệu có deadline logic, một entry ở L1 cũng phải được kiểm tra `hardExpiresAt`/generation trên hit thay vì chỉ dựa vào `get`.

### 12.2. Shared miss cần chính sách riêng

Ở L2, có thể:

1. Chấp nhận một số loader trùng nếu DB đủ khả năng và tổng chi phí điều phối cao hơn lợi ích.
2. Dùng Redis lease/lock theo key khi source rất đắt.
3. Sử dụng shared in-flight coordination ở một dịch vụ hoặc pipeline refresh nếu phù hợp.
4. Dùng refresh-ahead/prewarm cho **key nóng** để tránh cold miss.
5. Dùng SWR cho dữ liệu được phép cũ, với hard cutoff rõ và không bỏ qua invalidation.

Ví dụ lease trên Redis:

~~~text
SET load-lock:course:t17:id735 <ownerToken> NX PX 3000
~~~

`NX` chỉ lấy lock khi chưa có; `PX` đặt lease 3 giây (ví dụ). Cần **owner token** để giải phóng lock an toàn bằng atomic compare-and-delete. Nếu lease hết và loader cũ còn chạy, token chỉ bảo vệ thao tác unlock; vẫn cần **version fencing** để loader cũ không ghi đè bản mới.

### 12.3. Đừng để follower chờ vô hạn

Follower nên retry GET L2 có backoff/jitter trong giới hạn deadline; nếu leader không hoàn thành, có thể thử giành lease khi hết hạn hoặc trả lỗi/fallback có kiểm soát. Không nên cho mọi follower đồng loạt đọc DB khi timeout — việc đó đưa stampede trở lại. Cũng cần một **global/bulkhead source-load limit** vì nhiều key khác nhau có thể cùng miss trong Redis outage.

## 13. Spring Cache có tự cung cấp mô hình L1 → L2 không?

**Không mặc định.** Spring Cache là abstraction cache names và những thao tác như `get`, `put`, `evict`. Một phương thức:

~~~java
@Cacheable(
    cacheNames = "coursePublicV3",
    key = "#tenantId + ':' + #locale + ':' + #courseId"
)
public CoursePublicView getCourse(
        long tenantId, String locale, long courseId) {
    return repository.loadPublicView(tenantId, courseId, locale);
}
~~~

sẽ làm việc với `Cache` được `CacheManager` cung cấp. Nếu manager trả một Caffeine Cache, nó chủ yếu thao tác với Caffeine; nếu trả Redis Cache, nó chủ yếu thao tác với Redis. **Chỉ đưa hai manager vào cùng ứng dụng không có nghĩa lần miss Caffeine tự tìm Redis rồi mới gọi repository.**

### 13.1. CompositeCacheManager không tự là two-level cache

`CompositeCacheManager` có thể tìm cache theo tên từ một danh sách manager, ưu tiên manager đầu tiên trả cache phù hợp. Điều đó khác với một `Cache` có hành vi **đọc L1 → đọc L2 → load source, điền ngược, evict cả hai**. Tưởng nhầm composite với chaining có thể khiến Redis không bao giờ được hỏi khi Caffeine miss.

Muốn có pipeline thật, cần:

- **Decorator/custom Cache** thực thi phân tầng theo một hợp đồng rõ; hoặc
- **Service quản lý cache nhiều tầng** và dùng Caffeine + Redis APIs trực tiếp; hoặc
- Một thư viện/component đã được kiểm chứng thực sự hỗ trợ multilevel read/write/invalidation.

### 13.2. Hợp đồng của custom two-level Cache

| Thao tác | Ý nghĩa tối thiểu cần định nghĩa |
| --- | --- |
| `get(key)` | Đọc L1, nếu miss đọc L2; nếu L2 hit thì populate L1 có kiểm tra freshness |
| `put(key,value)` | Ghi L2/L1 với version và deadline phù hợp; xử lý partial failure |
| `evict(key)` | Làm entry không được sử dụng tại L2 và các L1 cần thiết |
| `clear()` | Phạm vi namespace và hệ quả trên mọi instance; không dùng xóa toàn Redis vô tội vạ |
| `get(key, Callable)` | Gộp loader theo key trong phạm vi hứa; không tự có distributed lock |
| Null/negative result | Có sentinel riêng/TTL riêng; không nhầm lỗi nguồn với not-found |
| Serialize/deserialize | Contract version, schema, tính tương thích đa phiên bản |
| Timeout/error | Redis outage, source timeout, fallback, backpressure và metric rõ |

Nếu dùng `@Cacheable(sync = true)`, đó là yêu cầu đồng bộ tải lại cho cùng key **nếu provider hỗ trợ**. Không tự mặc định nó sinh distributed single-flight xuyên nhiều instance. Custom Cache phải thực hiện đúng phần đồng bộ nếu muốn bảo đảm đó.

### 13.3. Spring proxy, transaction và cache eviction

Trong cấu hình proxy thông dụng, gọi `this.getCourse(...)` trong cùng bean có thể bỏ qua `@Cacheable` (*self-invocation*). Khi viết preload job hoặc warm-up, cần kiểm tra method có đi qua proxy không, hoặc gọi service/cache API đúng thiết kế.

`@Transactional` không đưa thao tác Redis/Caffeine vào cùng DB transaction. `@CachePut` trước commit có thể làm rò value chưa commit; `@CacheEvict` trước commit có thể khiến reader nạp snapshot cũ; evict sau commit vẫn có stale-fill race. Dùng after-commit/outbox và version validation theo yêu cầu, không xem annotation là bảo đảm nhất quán end-to-end.

## 14. Nên ghi vào L2 trước hay L1 trước?

Giả sử loader vừa đọc source v43 và muốn đặt vào cả hai tầng. Không có thứ tự một chiều nào **tự tạo atomicity**:

| Thứ tự | Ưu điểm tiềm năng | Failure mode |
| --- | --- | --- |
| **L2 rồi L1** | Chia sẻ value với các instance khác trước; L1 nạp bản đã có ở L2 | L2 thành công nhưng L1 put lỗi; request vẫn có thể trả source value |
| **L1 rồi L2** | Instance hiện tại có thể hit nhanh sớm | L2 put lỗi: instance khác còn miss; nếu source chưa đủ mới có thể lan sai |
| **Chỉ L2** | Ít bản sao cần invalidation | Tăng Redis RTT cho request |
| **Chỉ L1** | Đọc local nhanh | Những instance khác lại load; không chia sẻ data |

Điểm cần thiết lập là **invariants**:

1. Không publish value chưa commit khi business không cho phép.
2. Không ghi đè sourceVersion/generation mới bằng version cũ.
3. Không trả entry vượt freshness deadline hoặc đã invalidated.
4. Partial failure không được biến cache thành nguồn sự thật duy nhất của mutation.
5. Có cách quan sát và sửa bản sao lệch giữa các tầng.

Đường đọc có thể trả **value từ source** ngay cả khi không put được cache, nếu quyền và consistency đã được xác minh. Nhưng không được lén biến lỗi source thành cache miss/NOT_FOUND.

## 15. Negative caching trong kiến trúc nhiều tầng

Negative cache có thể giảm load đối với key thực sự không tồn tại, nhưng rủi ro nhân lên nếu sentinel sai được lưu tại Redis và sao sang mọi Caffeine:

~~~text
Primary: course 9999 đã được CREATE và COMMIT.
Read replica: chưa replay, trả 0 dòng.
Redis L2: cache NOT_FOUND TTL 30s.
Caffeine L1 API A/B: copy sentinel, TTL 15s.
Client mới: GET course 9999 -> 404 ở một hoặc nhiều instance.
~~~

Một negative policy nên:

- Chỉ ghi NOT_FOUND khi nguồn đủ tin cậy xác nhận đối tượng thực sự không tồn tại.
- Tách 404 vì không có bản ghi với 404 cố tình che `403` do thiếu quyền.
- Dùng TTL negative riêng và thường ngắn hơn positive TTL theo yêu cầu nghiệp vụ.
- Invalidate negative entry sau CREATE/RESTORE thành công.
- Không reset tuổi nguồn khi chuyển sentinel L2 → L1.
- Xem xét race: một loader đọc NOT_FOUND trước CREATE nhưng put sentinel sau invalidation.

Nếu read-your-writes yêu cầu người vừa tạo thấy ngay, có thể bypass negative cache cũ hoặc yêu cầu `minVersion/commit token` đủ mới.

## 16. Sự cố từng tầng và cách ứng xử

| Sự cố | Trạng thái còn lại | Hướng xử lý |
| --- | --- | --- |
| **Caffeine L1 miss** | Redis có thể vẫn hit | Đọc L2, không nhất thiết truy vấn DB |
| **L1 eviction vì đầy heap** | Redis có thể vẫn hit | Đo memory/GC và admission, tránh reload nguồn trùng |
| **Redis timeout nhưng L1 hit hợp lệ** | L1 còn value | Có thể tiếp tục phục vụ theo policy; freshness/invalidation phải được bảo đảm |
| **Redis outage, L1 miss** | Phải chọn source hoặc lỗi | Giới hạn đồng thời/bulkhead; tránh toàn bộ traffic đổ vào DB |
| **DB timeout, L2 hit đủ mới** | Có thể không cần DB | Phục vụ cache theo consistency contract |
| **DB timeout, cache đều miss** | Không có dữ liệu | Trả lỗi đúng; không biến timeout thành NOT_FOUND |
| **Event invalidation tới trễ** | Redis/L1 có thể còn cũ | TTL dự phòng, lag metric, version/generation check |
| **Instance offline bỏ lỡ pub/sub** | L1 cũ lúc reconnect | Clear/resync generation trước khi dùng nếu SLO yêu cầu |
| **Read replica lag** | Nạp sourceVersion cũ | MinVersion/primary/verified replica |
| **Redis evict nhiều key** | Nhiều cold misses | Single-flight, throttle, prewarm đúng trọng tâm |

### 16.1. Fail-open và fail-closed phải quyết định theo dữ liệu

**Fail-open** có thể là đọc nguồn khi Redis lỗi để tiếp tục phục vụ — chấp nhận thêm tải và phải giới hạn. **Fail-closed** có thể là từ chối request khi không thể xác minh quyền/độ mới — cần thiết ở một số đường nhạy cảm. Không nên định nghĩa một quy tắc chung “Redis hỏng thì cứ trả mọi dữ liệu L1 stale” cho tất cả endpoint.

### 16.2. Tại sao cache outage có thể làm DB sụp?

Nếu L1 hit rate 80%, Redis L2 chịu 200 req/s trong ví dụ ở phần 7. Khi Redis outage và tất cả L1 miss dần, tải có thể chuyển từ khoảng 50 source reads/s lên gần **1.000 source reads/s** nếu không có giới hạn, tức khoảng 20 lần theo giả định. Cần tính capacity fallback, giới hạn source-load concurrency, timeout, circuit breaker và chính sách overload rõ ràng.

## 17. Warm-up, capacity và chiến lược chấp nhận entry vào L1

L1 nhanh nhưng memory không miễn phí. Nếu mỗi instance Caffeine giữ 20.000 entry với payload trung bình 2 KiB, dữ liệu thô:

~~~text
20.000 * 2 KiB = 40.000 KiB ≈ 39,1 MiB mỗi JVM
8 JVM -> ≈ 312,5 MiB dữ liệu thô cộng dồn
~~~

Chưa tính overhead object, metadata Caffeine, key, GC, serialization và bản sao Redis. Nếu payload quá lớn hoặc ít truy cập, đưa tất cả lên L1 có thể làm tăng GC/eviction và giảm hiệu quả của khóa nóng.

### 17.1. L1 chỉ nên nhận những giá trị đáng cache local

Có thể cân nhắc điều kiện admission:

- Value thường được đọc lặp lại trong cùng instance.
- Kích thước phù hợp ngân sách heap; không cache object cực lớn tại mọi JVM.
- Key có phạm vi bảo mật rõ và invalidation có thể quản lý.
- TTL/freshness budget đủ để lưu local một cách có ích.
- L1 có chính sách tối đa kích thước `maximumSize`, có thống kê eviction.

Caffeine có cơ chế admission/eviction tối ưu cho cache local; nhưng “lưu mọi value bằng `put`” vẫn có thể khiến working set lớn và cache nóng bị cạnh tranh RAM.

### 17.2. Warm-up Redis và Caffeine khác nhau

Nếu rollout 8 instance mới:

~~~text
Preload Redis L2:       một tập hot keys dùng chung
Warm-up Caffeine L1:    mỗi instance có tập local riêng
Nguồn dữ liệu:          chỉ nên bị truy cập trong ngân sách
~~~

Không cần 8 JVM cùng gọi database để nạp cùng 500 key nếu Redis đã có bản đủ mới. Warm-up local có thể đọc từ L2 rồi đưa vào L1; nhưng 8 instance đồng loạt prewarm vẫn tạo Redis QPS đột biến, nên cân nhắc batch, jitter và ramp traffic.

### 17.3. Preload không thay thế invalidation

Một job preload chạy trước 09:00 không bảo đảm dữ liệu mới ở 09:01 nếu source vừa thay đổi. Preload/refresh và event-driven invalidation phải được thiết kế đồng thời. Nếu job preload load từ replica chậm, nó còn có thể **ghi lùi** value đã được cập nhật bởi request khác. Version fencing vẫn cần ở bước publish.

## 18. Metrics cho kiến trúc nhiều tầng

Đừng chỉ báo cáo “cache hit = 95%”. Cần biết **hit ở tầng nào**, **source QPS còn bao nhiêu** và **bao nhiêu response đã cũ**.

| Metric logic | Phân loại / đơn vị | Dùng để |
| --- | --- | --- |
| `cache_l1_requests_total` | hit, miss, error | Đo hiệu quả Caffeine local |
| `cache_l2_requests_total` | hit, miss, timeout, error | Đo Redis sau L1 miss |
| `source_reads_total` | primary/replica, success/error | Đo tải nguồn còn lại |
| `cache_source_load_duration_seconds` | p50/p95/p99 | Phát hiện miss path chậm |
| `cache_l1_fill_total` | from_l2, from_source | L1 nạp từ đâu, có quá nhiều fill không? |
| `cache_invalidation_total` | l2, l1, retry, failed | Theo dõi các tầng đã nhận mutation |
| `invalidation_lag_seconds` | commit → tầng cache đã xử lý | SLO freshness và pub/sub delay |
| `cache_stale_response_total` | tier, age bucket, policy | Có trả stale quá giới hạn không? |
| `source_version_mismatch_total` | detected/rejected | Có ghi lùi hoặc nạp từ replica chậm không? |
| `load_coalesced_total` / `source_load_inflight` | Số lượt/đồng thời | Chống cache stampede |
| `cache_eviction_total` / memory | L1/L2, reason | Working set có quá RAM/heap không? |
| `redis_rtt_seconds` | p95/p99/timeout | L1 có giảm được chi phí mạng đáng kể? |
| `api_request_duration_seconds` | p50/p95/p99 theo endpoint | Đánh giá trải nghiệm người dùng |

Tên metric mang tính minh họa, có thể triển khai bằng Micrometer, OpenTelemetry hoặc hệ giám sát hiện có. Không đưa full cache key, user ID hay token vào metric label vì cardinality và nguy cơ lộ dữ liệu; muốn tìm hot key có thể dùng trace/log được lấy mẫu, giới hạn quyền.

### 18.1. Một bảng điều khiển nên trả lời

1. Bao nhiêu request hit L1? Bao nhiêu **L1 miss nhưng L2 hit**?
2. Redis và database giảm QPS bao nhiêu so với khi không có L1?
3. L1 hit có làm **sourceVersion lag** hoặc stale age tăng không?
4. Khi writer commit, bao lâu sau Redis và tất cả L1 đang phục vụ nhận invalidation?
5. Redis outage có gây **source-load surge**? Có bulkhead và lỗi overload đúng?
6. Heap/GC, Redis memory và eviction có tăng theo số instance?

### 18.2. SLO minh họa

Với metadata khóa học công khai, một nhóm có thể đặt **ngưỡng giả định**:

~~~text
L1 conditional hit ratio:        theo mục tiêu đo thực tế
Overall hit ratio:              >= 95% với workload đại diện
API p95:                        <= 150 ms
Commit -> L2 invalidate p99:    <= 1 giây trong điều kiện bình thường
Source read QPS:                <= 100/s ở tải mục tiêu
Stale age:                      không vượt ngân sách đã phê duyệt
Cache memory:                   dưới ngưỡng heap/Redis đặt trước
~~~

Đây là ví dụ, không phải tiêu chuẩn cố định. Nếu SLA cần đọc mới **ngay sau commit**, ngưỡng invalidation 1 giây không đủ bảo đảm; cần xác minh consistency ở request đọc, không tuyên bố strong consistency chỉ từ dashboard.

## 19. Kiểm thử hệ thống nhiều tầng

Một bài test đơn vị mock `get`/`put` chưa đủ để xác nhận đường L1/L2, invalidation hoặc race phân tán. Nên dùng tích hợp với Caffeine, Redis và database thật trong môi trường kiểm thử khi cần chứng minh những bảo đảm này.

| Ca kiểm thử | Dàn dựng | Kết quả mong đợi |
| --- | --- | --- |
| **L1 hit** | Entry có ở Caffeine | Không gọi Redis hay DB |
| **L1 miss, L2 hit** | Xóa L1, giữ Redis | Một Redis GET; trả đúng; tùy chính sách fill L1 |
| **Cả hai miss** | Xóa hai tầng, source có value | Load nguồn đúng một lần theo phạm vi coordination |
| **L2 hit gần hết TTL** | Redis entry age gần hard cutoff | L1 không kéo dài tuổi nguồn quá giới hạn |
| **L1 stale sau DB commit** | Redis đã evict, L1 instance khác còn cũ | Không vượt freshness SLO hoặc yêu cầu minVersion |
| **L1 bỏ lỡ pub/sub** | Instance offline lúc mutation | Resync/TTL local bảo vệ theo hợp đồng |
| **Stale fill sau invalidation** | Reader đọc v42, writer commit v43/evict, reader put muộn | Không ghi v42 vào namespace hiện hành trái SLO |
| **Redis GET timeout** | L1 miss, Redis outage | Bounded source load/fallback hoặc lỗi, không gây DB overload |
| **Redis SET thất bại** | DB load thành công, cache put lỗi | Response/failure đúng policy; không báo dữ liệu nguồn không tồn tại |
| **DB timeout** | Miss cả hai tầng | Trả lỗi phù hợp, không negative-cache timeout |
| **Replica lag** | Primary v43, replica v42 | Request cần v43 không nhận v42 |
| **Negative cache sau create** | Sentinel NOT_FOUND ở L2/L1 rồi CREATE commit | Không tiếp tục 404 giả vượt SLO |
| **Hai tenant cùng ID** | Request tenant A/B cùng courseId | Không dùng chéo cached value |
| **Query đổi membership** | Khóa học chuyển 42 → 43 | Page/count ở cả nhóm cũ/mới được làm mới |
| **Hot key burst** | 100 request cùng miss trên nhiều instance | Số loader/DB queries trong ngân sách |
| **Cache cold start** | Nhiều JVM khởi động cùng lúc | Không stampede, readiness và memory được đo |
| **Eviction pressure** | Working set lớn hơn L1/L2 budget | Theo dõi eviction, nguồn vẫn được bảo vệ |
| **Spring composite** | Hai cache manager cùng tên | Test chứng minh đường đọc L1→L2 thật, không chỉ chọn manager đầu |
| **Schema thay đổi** | Reader v3, Redis còn bytes v2 | Không deserialize sai hoặc trả sai representation |
| **Quyền bị thu hồi** | L1 còn positive decision cũ | Không vượt chính sách authorization |

### 19.1. Test race có điều khiển

~~~text
T0: Source course 735 = v42; Redis/L1 đều MISS.
T1: API A load source v42, tạm dừng trước L2 SET.
T2: Writer COMMIT v43 và invalidate/bump generation.
T3: API B load từ nguồn đủ mới, ghi v43 vào L2/L1.
T4: Thả API A, để A cố SET v42.
T5: GET qua API C yêu cầu minVersion=43.

ASSERT:
  - Không trả v42 cho request yêu cầu v43.
  - Conditional put/generation chặn stale fill.
  - L1 không sao chép entry quá hardExpiresAt.
  - Số loader nguồn và độ trễ nằm trong ngân sách.
~~~

Test nên điều phối bằng barrier/latch hoặc fault injection thay vì ngủ thời gian cố định. Không cần làm hỏng Redis/database production để kiểm thử; sử dụng môi trường tích hợp có thể reset dữ liệu và kiểm soát thứ tự sự kiện.

## 20. Bài tập tình huống

Một nền tảng học trực tuyến có:

- **8 instance Spring Boot**, mỗi JVM dùng Caffeine L1.
- **Redis L2 shared cache**.
- PostgreSQL primary nhận update; read replica phục vụ các cache miss.
- 1.000 GET/giây tới API khóa học trong giờ cao điểm.
- L1 TTL 20 giây, Redis TTL 120 giây.
- Hit rate L1 80%; L2 hit rate 75% **trên số L1 miss**.
- Một khóa học 735 thay đổi trạng thái `PUBLIC → PRIVATE`; primary commit v43.
- Redis nhận evict sau 200 ms, nhưng API B bỏ lỡ thông báo invalidation L1.
- Một loader trên API C đọc replica còn v42 và put vào Redis sau khi nó bị evict.

Nhóm đang cân nhắc giảm TTL L1 từ 20s xuống 5s và dùng `CompositeCacheManager` ghép Caffeine với Redis.

**Câu hỏi:**

1. Vẽ luồng L1 hit, L2 hit và source miss. Trong điều kiện bình thường, dự kiến bao nhiêu Redis GET/s và DB read/s?
2. API B có thể trả value v42 sau khi Redis đã evict không? Tại sao?
3. Vì sao giảm TTL L1 xuống 5 giây chưa đủ bảo đảm không phục vụ khóa học PRIVATE như PUBLIC?
4. `CompositeCacheManager` có tự làm L1 miss → L2 hit → fill L1 không? Nêu cách cần triển khai.
5. Nếu L1 nạp từ Redis khi Redis entry còn 1 giây, phải xử lý TTL L1 và metadata tuổi nguồn ra sao?
6. Loader từ replica v42 có thể làm hệ thống sai sau evict thế nào? Chọn cơ chế ngăn sai theo yêu cầu.
7. Những key/query/page nào khác có thể bị ảnh hưởng khi khóa học thành PRIVATE?
8. Khi Redis outage, đường đọc nên fallback ra sao để không biến 50 DB read/s thành hàng nghìn read/s?
9. Chọn ít nhất sáu metrics và năm ca kiểm thử để chứng minh latency, freshness, bảo mật và capacity.

### 20.1. Gợi ý lời giải

**1.** Redis GET/s ≈ `1.000 × 0,20 = 200`. DB read/s ≈ `1.000 × 0,20 × 0,25 = 50` trong mô hình đơn giản, chưa tính refresh/retry/errors. L1 hits ≈ 800/s, L2 hits ≈ 150/s.

**2.** Có. API B hit Caffeine L1 và không gọi Redis; xóa Redis không tự xóa L1 local. Cần invalidate fan-out/resync hoặc kiểm tra version/generation/authorization phù hợp.

**3.** TTL 5s vẫn cho phép một cửa sổ stale, và loader có thể nạp v42 lại từ replica trễ với TTL mới. Trạng thái PRIVATE/quyền truy cập cần cơ chế kiểm tra đủ mới, không chỉ TTL.

**4.** Không mặc định. Composite thường chọn `Cache` theo tên từ manager phù hợp; muốn pipeline phải có custom multilevel Cache/decorator hoặc service quản lý read-through và eviction ở cả hai tầng.

**5.** Không reset source age: truyền `loadedAt`/`hardExpiresAt`, kiểm tra deadline logic; TTL L1 hữu hiệu không vượt thời gian còn được phép sử dụng.

**6.** Sau evict, Redis key trống; loader đọc replica v42 rồi SET key TTL 120s, khiến giá trị cũ tồn tại lại. Đọc primary hoặc replica đã xác minh commit watermark/minVersion, kết hợp generation/fencing tại bước publish; CAS so với key trống là chưa đủ.

**7.** Ngoài object cache còn có các page danh mục, search result, count, top list, recommendation và các cache permission/visibility nếu phụ thuộc status PUBLIC.

**8.** L1 hit hợp lệ có thể tiếp tục phục vụ theo chính sách; L1 miss cần Redis timeout ngắn, bounded source loads/single-flight/circuit breaker, ưu tiên source đủ nhất quán, trả overload/error thay vì bypass vô hạn.

**9.** Đo L1 hit/miss, L2 hit/miss, DB QPS, p95/p99, invalidation lag, stale age/sourceVersion, coalesced loads, Redis RTT/error, L1 eviction/memory, false authorization/visibility hits. Test L1 bỏ lỡ event, stale fill, replica lag, Redis outage, L2 gần hết TTL, hot-key burst và multi-tenant isolation.

## 21. Checklist thiết kế L1–L2–source

~~~text
L1 là cache JVM riêng ở từng instance hay một loại cache khác?
L2 là Redis dùng chung; topology, timeout và memory budget ra sao?
Source nào là nguồn có thẩm quyền, source đọc có thể là replica trễ không?
Đường đọc đi đúng L1 -> L2 -> source hay chỉ chọn một CacheManager?
Key có đủ tenant, locale, permission scope, filter, schema version?
L1 hit có kiểm tra authorization/freshness theo hợp đồng không?
L1 miss/L2 hit có giữ sourceVersion, loadedAt, hardExpiresAt không?
TTL L1 có thể vượt thời hạn logic của L2/source không?
L1/L2 cùng miss có coalescing local và giới hạn loader toàn hệ không?
Redis outage có khiến mọi request đổ vào database vô hạn không?
Cache-aside writer có commit nguồn trước invalidation không?
Sự kiện có thể mất khi process crash; có outbox/retry khi cần không?
Redis DEL có được fan-out tới mọi Caffeine L1 không?
L1 offline/reconnect có resync generation hoặc clear hợp lý không?
Loader cũ có thể SET sau writer commit/evict không?
Version/epoch có bảo vệ PUT nguyên tử cả Redis và L1 không?
Key trống sau evict có thể bị nạp từ replica cũ không?
Query/page/count/collection có dependency invalidation đầy đủ không?
Negative entry có bị tạo sai từ timeout/replica lag/403 không?
Spring @Cacheable/@CacheEvict có dùng đúng canonical key không?
CompositeCacheManager có đang bị hiểu nhầm là cache phân tầng không?
Các instance có warm-up gây Redis/DB burst không?
Caffeine heap/GC và Redis memory/eviction có nằm trong budget không?
Dashboard có tách L1 hit, L2 hit, source miss và stale response không?
Đã test outage, concurrency, rollback, stale fill, multi-tenant, replica lag?
SLO được phát biểu rõ: eventual, read-your-writes hay consistency mạnh?
~~~

**Ghi nhớ:** **L1 Caffeine** giảm lượt truy cập mạng cho mỗi instance; **L2 Redis** chia sẻ bản sao giữa các instance; **source** quyết định dữ liệu đủ đúng theo hợp đồng. Đường đọc là **L1 → L2 → source**, nhưng luồng invalidation và freshness phải đi qua **mọi tầng**. Chỉ thêm một L1 không tự tăng tính nhất quán: TTL, version/generation, nguồn đọc, fan-out sự kiện và xử lý cache stampede quyết định hệ thống có thật sự nhanh **mà vẫn đủ đúng, đủ mới và không vượt ngân sách tài nguyên** hay không.
