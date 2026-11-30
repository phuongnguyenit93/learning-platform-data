# Cache-aside và xử lý cache penetration, breakdown, avalanche trên Alibaba Cloud

> **Chương:** Cache và cơ sở dữ liệu NoSQL
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh học tập:** Tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Người học thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Một nền tảng học trực tuyến có API Spring Boot chạy trên **Alibaba Cloud ECS/ACK**, lưu thông tin khóa học và đăng ký học trong **ApsaraDB RDS**, tài liệu media trong **Object Storage Service (OSS)**. Trong mùa đăng ký, trang giới thiệu một khóa học có hàng chục nghìn lượt xem/phút, nhưng dữ liệu tiêu đề, giảng viên và giá hiếm khi thay đổi. Để giảm độ trễ và tải lên RDS, nhóm thêm **Tair (Redis OSS-compatible)** làm lớp cache.

Khi số lượng người dùng tăng, ba kiểu sự cố xuất hiện:

- **Cache penetration (xuyên thủng cache):** nhiều request hỏi những ID **không tồn tại**, cache không có giá trị và database bị truy vấn lặp lại.
- **Cache breakdown (đánh thủng hot key):** một key **rất nóng** hết hạn hoặc bị xóa; cùng lúc vô số request cùng đọc database để dựng lại.
- **Cache avalanche (tuyết lở cache):** **nhiều key** hết hạn cùng thời điểm hoặc toàn cache không khả dụng; lượng miss dồn thành sóng xuống database.

Cả ba có chung hậu quả là **cache miss → database overload**, nhưng **nguồn gốc, phạm vi và phương án đối phó khác nhau**. Một hệ thống tốt không chỉ có Redis/Tair và TTL; nó phải quản lý **consistency, concurrency, limits, fallback, quan sát và phục hồi**.

**Phạm vi:** Cache-aside (lazy loading) cho dữ liệu đọc nhiều trong ứng dụng Spring Boot + RDS/Tair; có minh họa Lua/Java/Redis CLI, bảo mật, benchmark, runbook và bài tập. Không dùng cache làm nguồn duy nhất cho payment, inventory, access control hoặc các giao dịch đòi hỏi tính đúng đắn tuyệt đối. Các giá trị TTL, QPS, số Pod, địa chỉ, tên bucket đều là **giả định phục vụ học tập**, không phải thông số SLA hoặc giá chính thức.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Vẽ luồng **cache-aside GET/SET/DELETE**, nêu vai trò RDS là **source of truth**, Tair là **derived state** có thể xây dựng lại.
2. Thiết kế key có namespace/tenant/schema version, value serialization, TTL, null sentinel và chính sách invalidation.
3. Giải thích bằng timeline vì sao **update database rồi xóa cache** thường được dùng và tại sao vẫn có thể xảy ra race condition.
4. Phân biệt penetration, breakdown, avalanche theo **cache hit/miss, số key, loại traffic, triệu chứng DB**.
5. Chống penetration bằng **input validation, authorization, short-lived negative caching, Bloom filter**, cùng rate limiting.
6. Chống breakdown bằng **per-key singleflight/mutex, double-check, soft/logical TTL, background refresh** và hotkey mitigation.
7. Chống avalanche bằng **TTL jitter, staggered prewarming, retry budgets, rate limits, circuit breaker, bulkhead, HA và degradation**.
8. Biết giới hạn TairBloom theo edition; không giả định Bloom là chức năng của mọi Redis OSS-compatible instance.
9. Dùng Spring Boot/Redis client theo mẫu tránh AccessKey/password hardcode và đảm bảo bounded timeout.
10. Đo **cache hit ratio, negative hit, DB miss amplification, hotkey QPS, eviction rate, p95/p99, memory** và diễn tập an toàn.
11. Thiết kế test concurrency và failure injection cho ba kiểu sự cố mà không tác động production.

## 2. Dữ liệu nào nên cache và không nên cache?

### 2.1. Phân loại theo độ mới chấp nhận được

| Dữ liệu | Tần suất đọc/ghi | Độ cũ chấp nhận | Đề xuất ban đầu |
|---|---|---|---|
| Mô tả khóa học đã công khai | Đọc rất nhiều, ít sửa | Vài chục giây đến phút theo SLA | Cache-aside TTL + invalidate khi publish |
| Danh mục khóa học, tag tìm kiếm | Đọc nhiều, thay đổi định kỳ | Vài phút | Cache-aside với versioned keys hoặc prewarm |
| Thông tin số chỗ còn lại | Đọc nhiều và cập nhật liên tục | Độ chính xác khi **ghi** là bắt buộc | RDS transaction/atomic inventory source; cache chỉ để hiển thị |
| Trạng thái thanh toán | Tính đúng đắn giao dịch cao | Không chấp nhận trạng thái sai khi xác nhận | Query nguồn giao dịch, cache nếu có phải phục vụ view không quyết định |
| Quyền truy cập khóa học | Gắn tenant/người dùng, dễ thay đổi | Nhạy cảm bảo mật | Kiểm quyền authoritative trước khi phát nội dung; tránh shared cache key lỗi scope |
| Chỉ mục gợi ý khóa học | Đọc rất nhiều, tính được lại | Có thể chậm cập nhật | Cache + async rebuild |
| File video/ảnh | Media binary lớn | Tùy nội dung | OSS + CDN, **không** nhét binary lớn vào Tair mặc định |
| Database sequence/idempotency record | Ghi quyết định transaction | Không được mất/ghi đè | DB/transactional storage, không dùng TTL cache làm nguồn duy nhất |

**Cache tối ưu hiệu năng, không thay transaction.** Ví dụ từ Redis có giá trị `remainingSeats=1` không cho phép hai request đồng thời cùng bán suất cuối; khi ghi, phải có constraint/locking/transaction phù hợp ở dữ liệu nguồn.

### 2.2. Xác định SLO trước khi chọn TTL

Ví dụ mục tiêu của `GET /courses/{id}` trong môi trường lab:

| Chỉ số | Mục tiêu minh họa | Cách đo |
|---|---:|---|
| API p95 | Dưới 120 ms | APM/metrics endpoint |
| Cache hit ratio ổn định | Trên 90% | Hits / (hits + misses), tách negative hits |
| DB queries trên mỗi cache miss hợp lệ | Gần 1 ở tải bình thường | Counter trên repository/query |
| Max staleness public course metadata | 60 giây | Bài test publish/update |
| DB connection saturation | Không vượt ngưỡng an toàn | Hikari active/pending + RDS metrics |
| Timeout ngân sách Redis | Nhỏ hơn phần latency budget | Redis client metric |
| Tỷ lệ request bị degrade | Có ghi nhận/giới hạn | 429/503/circuit breaker counters |

Các số chỉ dùng để luyện; API thanh toán và trang giới thiệu có SLA khác nhau. Tránh việc “cache hit ratio 99%” nhưng 1% miss lại tạo hàng chục nghìn query database trong cùng một giây.

## 3. Tair trên Alibaba Cloud nằm ở đâu?

**Tair (Redis OSS-compatible)** là dịch vụ managed tương thích Redis protocol do Alibaba Cloud cung cấp, bao gồm **Redis Open-Source Edition** và một số lựa chọn **Tair (Enterprise Edition)**. Tùy nhu cầu có thể dùng:

- **Standard/master-replica:** cache đơn giản, HA cho một shard.
- **Cluster:** nhiều shards khi data/QPS vượt một shard, có proxy mode hoặc direct mode.
- **Read/write splitting:** có read replicas theo edition/kiến trúc phù hợp khi đọc rất nhiều.
- **Tair DRAM-based:** các cấu trúc mở rộng như **TairBloom** trên phiên bản được hỗ trợ.
- **Tair Proxy query cache:** một lớp cache kết quả truy vấn hotkey trong proxy theo edition, chỉ dùng khi có yêu cầu và chấp nhận thời gian stale.

Đây là **các lựa chọn tùy cấu hình**, không phải tính năng chắc chắn có trong mọi instance. Kiểm **Region, engine version, architecture, proxy mode, memory tier, quota** và công cụ quản trị trước khi thiết kế.

### 3.1. Sơ đồ luồng trong hệ thống Alibaba Cloud

```mermaid
flowchart LR
    Client["Browser / Mobile"] --> ALB["ALB / API Gateway"]
    ALB --> API["Spring Boot Pods trên ACK\nhoặc ECS"]
    API --> Cache{"Tair / Redis GET\ncache key"}
    Cache -->|"hit"| API
    Cache -->|"miss"| DB[("ApsaraDB RDS\nsource of truth")]
    DB --> API
    API -->|"SETEX / EX (TTL)"| Cache
    API -->|"update & after-commit DEL"| Cache
    API --> OSS["OSS/CDN cho file media"]
    Metrics["CloudMonitor / Tair diagnostics\nSLS / APM"] -.-> Cache
    Metrics -.-> DB
```

- **Tair nằm trong cùng VPC/Region** với app khi có thể, truy cập qua VPC endpoint và allowlist; không đặt Redis public làm giải pháp mặc định.
- RDS là **nguồn dữ liệu bền vững**. Dữ liệu cache có thể hết hạn, bị evict hoặc mất do failover.
- Tair không trực tiếp biết RDS đã đổi row nào; ứng dụng, outbox/CDC hoặc event-driven invalidation phải phụ trách.
- Một cache key sai có thể tiết lộ dữ liệu của tenant khác dù Redis đang ở private VPC; vẫn cần application authorization.

## 4. Cache-aside: ứng dụng đọc cache trước, tự nạp khi miss

### 4.1. Read path chuẩn

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Boot API
    participant C as Tair/Redis
    participant D as RDS
    U->>A: GET /courses/42
    A->>C: GET course:v2:tenant1:42
    alt Cache hit (value hợp lệ)
      C-->>A: JSON metadata
      A-->>U: HTTP 200
    else Cache miss
      C-->>A: nil
      A->>D: SELECT ... WHERE tenant_id=? AND id=?
      D-->>A: Course row
      A->>C: SET key value EX baseTTL+jitter
      A-->>U: HTTP 200
    end
```

Ý nghĩa:

1. Đầu tiên **xác thực/ủy quyền nghiệp vụ và kiểm dữ liệu đầu vào**, rồi mới tra key thuộc tenant.
2. Cache hit hợp lệ: deserialize schema đã kiểm, trả dữ liệu theo chính sách.
3. Cache miss: query database, nạp kết quả vào Tair và trả response.
4. Không có row: **không để mỗi lần miss đều query DB**; dùng negative caching hoặc Bloom khi phù hợp.
5. Tair lỗi: không vô hạn chuyển mọi request sang DB; cần timeout, rate limiter và circuit breaker/fallback.

### 4.2. Write path chuẩn: database trước, cache invalidation sau

```mermaid
sequenceDiagram
    participant U as Admin
    participant A as Spring Boot
    participant D as RDS
    participant C as Tair
    U->>A: PATCH /courses/42
    A->>D: BEGIN; UPDATE row; COMMIT
    D-->>A: COMMIT success
    A->>C: DEL course:v2:tenant1:42
    C-->>A: invalidated
    A-->>U: Operation complete
    Note over A,C: Sau DEL, request đọc tiếp theo tự nạp từ DB
```

**Thứ tự:** cập nhật DB trước, chỉ invalidation sau khi **commit thành công**. Nếu xóa cache rồi cập nhật DB, request khác có thể miss, đọc bản cũ và ghi lại bản cũ ngay trước COMMIT, khiến dữ liệu stale kéo dài tới TTL.

**Không cập nhật cache trước rồi ghi DB như hai thao tác độc lập:** nếu DB rollback nhưng cache đã chứa giá trị mới, người đọc sẽ thấy giá trị chưa tồn tại trong dữ liệu nguồn.

### 4.3. Phân biệt read-through, write-through và write-behind

| Pattern | Ai đọc/ghi DB khi cache miss/write? | Rủi ro/ưu điểm |
|---|---|---|
| **Cache-aside (lazy loading)** | **Ứng dụng** quản lý GET DB, SET cache, DEL sau write | Kiểm soát rõ, phổ biến với Spring Boot + Redis |
| Read-through | Cache/provider tự fetch DB | Đơn giản ở app nếu provider hỗ trợ, cần integration riêng |
| Write-through | Write đi qua cache và DB đồng bộ theo thiết kế | Cần giải quyết lỗi hai phía, độ trễ write |
| Write-behind/write-back | Cache nhận write rồi flush xuống DB sau | Rủi ro mất dữ liệu nếu cache chết trước khi flush; không phù hợp giao dịch tài chính nếu thiếu bảo đảm |

**Tair/Redis bình thường không tự biết cách `SELECT` RDS khi GET miss.** Gọi một hệ thống có hai tầng Redis/RDS là “read-through” chỉ vì đặt Redis phía trước là không chính xác.

## 5. Thiết kế key, value và TTL trước khi tối ưu tải

### 5.1. Key phải chứa phạm vi dữ liệu

Mẫu:

```text
<app>:<environment>:<schema-version>:<entity>:<tenant-id>:<entity-id>
```

Ví dụ:

```text
lms:prod:v2:course:t-13:42
lms:prod:v2:course:t-13:404
lms:prod:v2:course:t-28:42
lms:prod:v2:category:t-13:math
```

**Không dùng key `course:42`** nếu course IDs chỉ duy nhất bên trong tenant hoặc response có dữ liệu theo quyền user. Các key cho nội dung cá nhân hóa cần bao gồm **đúng phân vùng identity/permission/locale** hoặc không được cache shared.

Key phải được chuẩn hóa và giới hạn độ dài để kẻ xấu không đưa tham số tùy ý rất dài vào Redis, gây tiêu tốn memory/bandwidth. Không nhét access token, password, email, PII hoặc toàn câu query có secrets vào key; log/metrics thường ghi key name.

### 5.2. Value nên có metadata rõ ràng

Một payload JSON cache cho khóa học:

```json
{
  "schemaVersion": 2,
  "entityId": 42,
  "tenantId": "t-13",
  "title": "Spring Boot cơ bản",
  "priceDisplay": "199000",
  "rowVersion": 17,
  "cachedAt": "2026-11-29T03:00:00Z"
}
```

- **rowVersion** hỗ trợ phát hiện dữ liệu cache cũ nếu có cơ chế cập nhật theo version.
- **cachedAt** hữu ích cho quan sát staleness và logic soft TTL, nhưng không nên thay Redis TTL dùng để giải phóng bộ nhớ.
- Giá trong JSON là thông tin hiển thị; **thanh toán phải kiểm giá authoritative tại transaction**, không tin cache.
- Serialization phải có version/type validation. Không deserialize Java native objects từ dữ liệu Redis không tin cậy.
- Chỉ cache trường thực sự cần, hạn chế PII và giảm bigkey.

### 5.3. TTL vật lý và “logical TTL” khác nhau

- **Physical TTL:** Redis sẽ trả nil sau khi key hết hạn; có thể bị evict **trước TTL** do memory policy, failover hoặc delete thủ công.
- **Logical/soft TTL:** value có `refreshAfter`, ứng dụng có thể tạm trả bản stale theo chính sách và refresh ngầm; **physical TTL vẫn cần giới hạn an toàn** để tránh giữ dữ liệu mãi.
- **Hard expiry:** sau mốc tối đa, không được phục vụ stale nữa; đặc biệt với dữ liệu nhạy cảm hoặc được thu hồi.
- **Null TTL:** thời gian cache kết quả không tồn tại nên ngắn hơn positive TTL để giảm thời gian che lấp record vừa được tạo.

Ví dụ ban đầu:

| Đối tượng | TTL vật lý minh họa | Biện pháp bổ sung |
|---|---:|---|
| Course metadata public | 5–10 phút + jitter | Invalidate theo sự kiện publish/update |
| Category list | 10–30 phút + jitter | Batch prewarm |
| Null (ID không tồn tại) | 30–90 giây + jitter | Rate limiting và invalidate khi tạo ID |
| Hot course page | 2–5 phút + singleflight, hoặc soft TTL | Hotkey tracking, async refresh |
| Payment state | Không dùng TTL cache làm bằng chứng trả tiền | DB authoritative |
| Access rights | Không cache chung nếu không phân quyền rõ | Check auth + cache key theo subject/policy version |

**Đơn vị TTL luôn phải rõ:** `EX 600` là **giây**, `PX 600` là **mili-giây**. Lẫn đơn vị có thể khiến key hết hạn sau 0,6 giây thay vì 10 phút.

### 5.4. TTL jitter để tránh đồng loạt hết hạn

Không gán `600 giây` cho mọi key vừa warm vào 08:00. Chọn:

```text
effectiveTTL = baseTTL + UniformRandom(0, jitterRange)

Ví dụ: baseTTL = 600 s
        jitterRange = 180 s
        effectiveTTL ∈ [600, 780] s
```

Trong code, random phải chọn **theo từng key hoặc lần write**, không dùng cùng một seed/offset cố định cho toàn batch. Nếu SLA yêu cầu **hard max staleness 600 giây**, hãy chọn jitter **trừ hoặc trong ngân sách** (ví dụ base 540 + jitter [0,60]), hoặc dựa vào invalidation; không tăng vượt tối đa rồi gọi là đúng SLA.

**Jitter làm phẳng thời điểm expiry**, nhưng không bảo vệ khi cả instance Tair lỗi hoặc bộ nhớ bị evict hàng loạt.

## 6. Consistency: những race condition có thể làm cache sai dù code đúng thứ tự

### 6.1. Race giữa request đọc và invalidation

Một timeline quan trọng:

```text
T1: Reader A GET cache miss
T2: Reader A bắt đầu SELECT DB, đọc row version=17 (chưa hoàn tất)
T3: Writer B UPDATE row version=18; COMMIT
T4: Writer B DEL cache (key vẫn trống)
T5: Reader A SET cache với version=17; TTL 600 giây
T6: Reader C GET cache → version 17 (stale), dù DB đã ở version 18
```

Vì vậy **DB commit rồi DEL** giảm rủi ro nhưng **không bảo đảm strong consistency** nếu concurrent read fill có thể đến sau. Độ cũ có thể kéo tới physical TTL trong tình huống xấu.

### 6.2. Lựa chọn cải thiện theo yêu cầu consistency

| Giải pháp | Điều kiện dùng | Giới hạn |
|---|---|---|
| TTL ngắn + invalidate after commit | Metadata ít thay đổi, cho phép stale nhỏ | Race vẫn có, chi phí miss cao hơn |
| Outbox/CDC từ DB để invalidate | Nhiều writers/services, cần replay event | Event delay/duplicate/out-of-order phải xử lý |
| Key gắn **version** hoặc epoch | Có rowVersion và nguồn authoritative để chọn version | Cần cách biết version mới, thêm lookup/coordination |
| CAS/version-aware cache update | Có field version và atomic compare | Cần Lua/CAS phù hợp, kiến trúc key rõ |
| Per-key lock cho cache fill | Hot key cùng lúc miss | Lock không hoàn toàn loại race write/read nếu writer không tham gia protocol |
| Cache bypass cho critical read | Thanh toán, inventory, quyền vừa thu hồi | Tải DB cao hơn, nhưng đúng dữ liệu |
| Delayed double-delete | Một lớp giảm cửa sổ race trong một số hệ thống | **Không bảo đảm đúng** với mọi latency/retry; không coi là giải pháp consistency tuyệt đối |

### 6.3. Khi DEL sau commit thất bại

Tình huống:

1. `UPDATE RDS` đã COMMIT.
2. Tair timeout, `DEL` không hoàn tất hoặc không biết đã thành công.
3. Ứng dụng trả API 200 và cache vẫn có bản cũ.
4. Cho tới TTL hoặc retry invalidation, những request sau đọc stale.

Lựa chọn:

- Với metadata chấp nhận eventual consistency: **retry có giới hạn**, ghi metric, để TTL làm upper bound, tạo incident nếu lỗi kéo dài.
- Với yêu cầu nghiêm: **transactional outbox** lưu event invalidation ngay trong giao dịch DB; consumer xử lý idempotent, replay khi Tair phục hồi; vẫn cần design đảm bảo thứ tự và stale limit.
- Với dữ liệu không thể dùng bản cũ: **bypass cache** hoặc version check với DB authoritative.

Không thể rollback một COMMIT database chỉ bằng việc gọi `DEL` thất bại, trừ khi có workflow giao dịch/bù trừ được thiết kế riêng.

## 7. Ba lỗi kinh điển: định nghĩa chính xác và chỉ dấu

| Khía cạnh | **Penetration** | **Breakdown** | **Avalanche** |
|---|---|---|---|
| Key bị ảnh hưởng | Rất nhiều key **không tồn tại** | Một/vài **hot key** | **Rất nhiều key** |
| Trigger | ID ngẫu nhiên, bot, truy cập tài nguyên đã xóa | Hot key hết hạn/evict/invalidate | TTL đồng bộ, cache outage, mass eviction |
| Cache pattern | Negative lookups lặp, cache không giữ null | Miss spike trên cùng key | Miss spike trên nhiều keys |
| DB pattern | Nhiều SELECT không có row | Nhiều SELECT trùng cùng row | Nhiều SELECT trên nhiều rows |
| Giải pháp chính | Validate, negative cache, Bloom, rate limit | Per-key singleflight/lock, soft TTL, prewarm | TTL jitter, isolation/rate-limit, HA, shed load, warm-up |
| Giới hạn nguy hiểm | Null cũ che mất record mới | Hot key thành điểm nghẽn do một lock sai | Toàn DB/connection pool quá tải |
| Metric phân biệt | Not-found DB ratio, unique invalid IDs | QPS/key, concurrent loader count | Cache miss đa key, eviction, Redis unavailability |

**Ví dụ:**

- 50.000 người hỏi `/courses/99999999` không có record: **penetration**.
- 50.000 người hỏi `/courses/42` đúng lúc key 42 hết hạn: **breakdown**.
- 100.000 cache keys cùng được set TTL 10 phút lúc preload, 10 phút sau đồng loạt hết hạn: **avalanche**.
- Cả Tair instance không truy cập được, mọi request chuyển sang DB: **avalanche do hạ tầng**, dù không có TTL expire.

## 8. Cache penetration: chặn request cho dữ liệu không tồn tại

### 8.1. Tại sao query không tồn tại vẫn đắt?

Read path ngây thơ:

```text
GET /courses/99999999
→ Redis GET course:99999999 → nil
→ SELECT * FROM courses WHERE id=99999999 → no row
→ HTTP 404
→ Không SET cache
→ Request kế tiếp lặp lại toàn bộ
```

Nếu có 20.000 QPS với ID không tồn tại, **20.000 DB SELECT/giây** có thể xuất hiện dù mỗi SQL riêng lẻ rất nhanh. Với các unique IDs ngẫu nhiên, mỗi request còn tạo nhiều cache misses và scan/fallback.

### 8.2. Lớp 1 — validate input và authorization

- Giới hạn định dạng và length của ID (UUID hợp lệ, số nguyên dương trong phạm vi, ký tự cho phép).
- Kiểm tenant scope/ownership theo business rules, **không** để cache quyết định quyền truy cập.
- Áp quota theo user/IP/API key/tenant và chống bot ở API Gateway/WAF.
- Giới hạn số IDs có thể tra trong một batch; chống query list cực dài.
- Không biến response 403 do không có quyền thành cached `NOT_FOUND` chia sẻ với người có quyền.
- Nếu endpoint dùng ID có thể đoán, response nội dung/latency không nên vô tình tiết lộ sự tồn tại của tài nguyên nhạy cảm.

Validation **không** phân biệt được tất cả IDs hợp lệ về cú pháp nhưng chưa có record; vẫn cần chiến lược negative lookup.

### 8.3. Lớp 2 — negative caching với short TTL

Khi DB trả không có record, viết **null sentinel**:

```text
GET course:t-13:99999    → nil
SELECT DB                → no row
SET course:t-13:99999 "__NIL__" EX 45
HTTP 404

GET lại trong 45 giây → "__NIL__" → HTTP 404, không query DB
```

**Không dùng giá trị `null` của Java làm “cache đã biết không tồn tại”** khi API cache trả `null` cũng để biểu thị key miss. Cần một sentinel phân biệt và schema/key version.

Khi một course vừa được tạo với ID đã từng bị cache âm, **invalidation sentinel** hoặc cập nhật key đúng sau commit. Nếu không, user có thể nhìn thấy 404 thêm tới 45 giây. Không dùng negative caching dài cho ID thường được cấp phát ngay trong workflow.

**Kết quả 401/403/500/network error không phải “row không tồn tại”**; không ghi negative cache từ các loại lỗi này. Với dữ liệu cá nhân, cân nhắc 404 masking theo authorization policy nhưng tách khỏi null caching toàn tenant.

### 8.4. Lớp 3 — Bloom filter khi tập IDs hợp lệ lớn

Bloom filter trả:

- **Definitively absent:** bit test không đủ → theo dữ liệu được nạp, ID không thuộc tập.
- **Possibly present:** bit test đủ → ID *có thể* tồn tại; tiếp tục cache-aside/DB.
- False positives có thể xảy ra; Bloom **không tự chứng minh một ID hiện đang tồn tại**.

Có thể đặt Bloom trước DB:

```mermaid
flowchart TD
    Req["GET course ID"] --> Validate{"Input + auth OK?"}
    Validate -->|"No"| Reject["400/401/403/429"]
    Validate -->|"Yes"| Cache["Redis GET course key"]
    Cache -->|"Hit: JSON / NIL"| Reply["Trả dữ liệu / 404"]
    Cache -->|"Miss"| Bloom{"Bloom definitely absent?"}
    Bloom -->|"Yes"| NotFound["Trả 404 theo policy\nkhông query DB"]
    Bloom -->|"No / possibly present"| DB["Query RDS"]
    DB --> Fill["SET JSON hoặc NIL + TTL"]
    Fill --> Reply
```

**Rủi ro cực lớn nếu Bloom chưa đồng bộ:** về mặt lý thuyết Bloom không có false negative cho *các phần tử đã add*, nhưng record mới trong RDS **chưa được add** sẽ bị Bloom báo “absent” và ứng dụng có thể trả 404 sai. Khi có luồng tạo record:

1. Thiết kế **DB commit → cập nhật Bloom/invalidate** hoặc outbox event với thứ tự kiểm soát.
2. Nếu trạng thái Bloom chưa được đảm bảo fully built/consistent, **không cho phép “absent” chặn DB** đối với key mới/chưa đồng bộ.
3. Có thể dùng time-window/generation/rebuild phù hợp; lưu ý Bloom chuẩn **không xóa từng phần tử**.
4. Bloom service error phải **degrade hợp lý**, không mặc định tất cả request biến thành “not found”.
5. Đo false positives từ DB no-row sau khi Bloom báo possibly present.

### 8.5. TairBloom không có trên mọi instance

Theo tài liệu Alibaba Cloud 2026, **Bloom module được hỗ trợ trên Tair (Enterprise Edition) DRAM-based instances**. Không assume một Redis Open-Source Edition hoặc persistent-memory/ESSD instance có sẵn lệnh `BF.*`. Trước khi triển khai:

- Kiểm edition/Region/engine và **TairBloom command support**.
- Đo memory, item count và false-positive-rate; Scalable Bloom Filter có thể auto-scale, làm key lớn.
- Nếu không có module, chọn negative caching, application-side Bloom được quản lý hoặc data structure tự xây đúng kỹ thuật; đánh giá chi phí vận hành và cập nhật.
- Không dựa vào Bloom như tường lửa, nguồn phân quyền hay chân lý nghiệp vụ.

## 9. Cache breakdown: hot key hết hạn và thundering herd

Giả sử khóa học “Đợt tuyển sinh 2027” có 10.000 request/giây, DB query mất 15 ms, Redis key tự hết hạn. Trong 15 ms đầu có thể có khoảng **150 request cùng miss** (đơn giản hóa, chưa tính concurrency và queue), cùng đi xuống RDS nếu không phối hợp. Với query nặng hoặc p99 cao, đợt truy cập đồng thời sẽ lớn hơn.

**Breakdown cần kiểm soát đồng thời trên *cùng key*.** Chỉ tăng Redis CPU/instance size không giải quyết việc database nhận nhiều query trùng nhau.

### 9.1. Per-key singleflight: một loader, nhiều waiters

**Singleflight** nghĩa là các request đồng thời cho cùng key dùng chung **một tác vụ đọc DB đang chạy**; waiter nhận kết quả hoặc chờ có giới hạn.

- Một JVM: dùng `ConcurrentHashMap<Key, CompletableFuture<...>>` hoặc Caffeine async loader; tránh memory leak/poisoned future.
- Nhiều Pod/ECS: local singleflight **không** phối hợp giữa instances; có thể thêm distributed lock per key hoặc điều tiết DB concurrency toàn hệ thống.
- Nếu acquire lock không thành công: bounded retry + jitter đọc lại Redis, hoặc trả stale có điều kiện/503 khi quá budget.
- **Không spin lock vô hạn và không gửi mọi waiter đi query DB** khi loader đang chậm.

### 9.2. Redis mutex đúng cơ chế

Lệnh lấy lock một key:

```redis
SET lock:lms:prod:course:t-13:42 <RANDOM_REQUEST_TOKEN> NX PX 3000
```

- `NX`: chỉ tạo lock nếu chưa tồn tại.
- `PX 3000`: lease 3.000 ms, không phải thời gian sống vĩnh viễn.
- Token ngẫu nhiên riêng cho mỗi holder, không lấy userId làm token.
- Chỉ holder thực hiện DB load, rồi cache fill; waiter đọc lại cache sau delay ngắn có jitter.
- **Lease phải phù hợp worst-case DB query + xử lý và có cách xử lý timeout**. Lease hết hạn trong khi holder vẫn chạy có thể khiến hai loaders cùng tồn tại; khóa này không tự đảm bảo exactly-once hay database mutation isolation.
- Để unlock, **so token trước khi DEL** bằng Lua, không gọi `DEL lockKey` mù quáng.

### 9.3. Soft TTL / logical expiration

Nếu một hot course có thể stale tối đa 30 giây:

- Lưu value kèm `refreshAfter` (thời gian mềm) và `hardExpireAt`.
- Khi còn tươi: đọc ngay.
- Khi đã qua soft TTL nhưng chưa hard expiry: trả stale nếu policy cho phép; chỉ **một worker** refresh nền.
- Nếu quá hard expiry: không phục vụ stale; dùng mutex, limited DB load hoặc từ chối có kiểm soát.
- Physical TTL đặt lớn hơn hard logical TTL đủ cho grace, **không phải “TTL vô hạn”**.
- Khi admin **unpublish/revoke** course, cập nhật policy phải có cơ chế invalidate/version để không phục vụ stale cho dữ liệu không còn được phép.

**Stale-while-revalidate không thích hợp cho số dư, payment status hay quyền vừa bị thu hồi** nếu stale là lỗi nghiệp vụ/bảo mật.

### 9.4. Một khóa cực nóng vẫn có thể nghẽn Redis

Thundering herd DB và **hotkey CPU/network concentration trên Redis** là hai hiện tượng gần nhau nhưng khác lớp:

- Khi key còn sống: 100.000 GET/giây cho cùng Redis shard có thể tạo skew, khiến các key khác cùng shard chậm.
- Khi key hết hạn: DB bị herd nếu không có per-key coordination.

Giảm cả hai bằng local L1 cache ngắn hạn, read replicas/proxy hotkey cache nếu sản phẩm hỗ trợ, micro-sharding cho dữ liệu đọc thuần, hoặc CDN nếu là content thích hợp. Mỗi tầng cache mới tạo thêm **consistency và invalidation paths**, phải đo trước khi bật.

## 10. Cache avalanche: nhiều key cùng mất hoặc toàn cache không phục vụ được

### 10.1. Hai nguồn gốc lớn

**Avalanche do TTL đồng bộ:** hệ thống preload 200.000 course keys lúc 07:00 với TTL 3.600 giây. Khoảng 08:00, số key hết hạn đồng loạt; nhiều request miss khiến RDS bị dồn tải.

**Avalanche do cache outage:** lỗi VPC/endpoint, Tair instance unavailable, cluster failover, memory eviction tăng đột ngột hoặc client pool timeout. Mọi request coi cache miss rồi cùng query RDS. Không có jitter nào ngăn được sự cố toàn dịch vụ.

### 10.2. Bảo vệ nhiều tầng

| Tầng | Biện pháp | Tác dụng/giới hạn |
|---|---|---|
| TTL strategy | Jitter, staggered prewarm | Giảm đồng loạt expiry, **không** chống total outage |
| Cache capacity | Right-size memory, eviction monitoring, hotkey/largekey cleanup | Giảm mass eviction/OOM |
| Cache HA | Master-replica/multi-AZ, cluster architecture nếu cần | Giảm single point of failure, vẫn có failover window |
| Application | Timeouts, circuit breaker, bulkhead, bounded retries | Tránh dồn hàng vô hạn và retry storms |
| Database | DB connection pool cap, rate limit, shed load | Giữ DB phục vụ ưu tiên cao |
| Business fallback | Degrade noncritical endpoints, stale L1 an toàn | Cần policy freshness và security |
| Warm-up | Batch prewarm giới hạn QPS sau phục hồi | Tránh “đập” RDS ngay lúc cache lên lại |
| Observability | Hit/miss, Redis errors, DB connections, p99 | Phát hiện sớm trước khi đạt ngưỡng sập |

**Không triển khai fallback “Redis lỗi ⇒ mọi request tự chuyển DB không giới hạn”.** Cách này thường khiến cache outage biến thành database outage. Cần xác định ngân sách miss (ví dụ tối đa 150 DB loader requests/giây trên một service, giá trị lab) và trả `429/503` hoặc stale response cho phần còn lại nếu business cho phép.

### 10.3. Circuit breaker và bulkhead là hai công cụ khác nhau

- **Circuit breaker:** khi Redis liên tục lỗi, tạm ngừng thử Redis để tránh timeout nhiều lần; khi half-open chỉ một số probe thử lại. Nhưng khi circuit mở, không được để DB bị flood.
- **Bulkhead/semaphore:** giới hạn **số cache-miss loaders đồng thời** hoặc DB queries cho endpoint không quan trọng. Bảo vệ resources cho traffic quan trọng.
- **Rate limiter:** giới hạn request đầu vào theo user/tenant/key/API, hữu ích với penetration và avalanche.
- **Timeout:** giúp ngắt các Redis/DB calls quá lâu; phải nhỏ hơn request SLA.
- **Retry:** ít lần, exponential backoff + jitter, có deadline; retry cùng nhịp từ hàng nghìn Pod có thể tạo **retry storm**.
- **Load shedding:** từ chối sớm có kiểm soát khi không có đủ capacity. Tốt hơn để toàn bộ service timeout kéo dài.

## 11. Bảng chiến lược kết hợp theo tính quan trọng dữ liệu

| Nhóm dữ liệu | Penetration | Breakdown | Avalanche | Consistency |
|---|---|---|---|---|
| Public course metadata | Negative cache 45 s + validation | Singleflight; soft TTL ≤30 s nếu cho phép | TTL jitter, prewarm, rate limit | Invalidate sau publish |
| Danh mục phổ biến | Bloom nếu build/sync đúng; negative cache | Hotkey L1/refresh nền | Batch preload stagger | Versioned category snapshot |
| Course progress của user | Auth + scoped key, negative cache cẩn trọng | Per-user key hiếm hot; lock nếu cần | Fail closed/degrade, không lộ user khác | Read authoritative khi cập nhật quan trọng |
| Enrollment capacity | Validate, rate limit | Cache chỉ gợi ý hiển thị | Không cho DB quá tải, queue | DB transaction quyết định cuối |
| Payment confirmation | Không cache 404 toàn cục | Không stale | Bảo vệ DB, bảo toàn giao dịch | Transaction authoritative |
| OSS/CDN video metadata | Key version/tenant, negative cache hợp lý | CDN/Tair hotkey mitigation | Prewarm theo mùa | Đúng object version và access policy |

**Không có một TTL hay một distributed lock phù hợp cho mọi loại dữ liệu.** Chọn theo SLO truy cập, giới hạn staleness và chi phí chấp nhận được.
## 12. Chọn Tair instance và cấu hình phù hợp workload

### 12.1. Không mặc định một Redis instance giải quyết mọi tải

Tair có nhiều dạng deployment, mỗi loại đánh đổi chi phí, availability và command support:

| Thiết kế | Khi nào chọn | Giới hạn đáng chú ý |
|---|---|---|
| Standard/master-replica | Cache API nhỏ/trung bình; muốn HA đơn giản | Một shard, có trần memory/throughput |
| Cluster, proxy mode | Keyspace lớn, nhiều shards, client cần endpoint đơn giản | Proxy overhead, hotkeys vẫn có thể skew một shard |
| Cluster, direct mode | Client hỗ trợ Redis Cluster, muốn routing trực tiếp | Phải xử lý MOVED/ASK, hash slots, failover |
| Read/write splitting | Workload đọc rất nặng, edition hỗ trợ | Replica có thể lag, kiểm consistent reads |
| Tair Enterprise DRAM | Nhu cầu cao, TairBloom/advanced structures được hỗ trợ | Giá, edition-specific modules/limits |
| Persistent-memory / ESSD tiers | Khác biệt nhu cầu memory/durability/cost | Command/eviction/latency support khác; kiểm trước |

**HA không đồng nghĩa không gián đoạn:** một master-replica switchover có thể reset connections, mất một lượng writes chưa đồng bộ hoặc làm key biến mất. Cache-aside phải phục hồi được từ RDS, nhưng có **rate limiting và warmup** để DB không sập theo.

### 12.2. Tair Proxy query cache cho hotkeys

Tài liệu Tair 09/2026 cho biết **Proxy query cache** có thể cache kết quả request hotkey tại proxy, được bật qua `query_cache_enabled` trên các kiến trúc/edition phù hợp (Tair Enterprise memory-optimized hoặc persistent-memory-optimized, proxy mode/read-write splitting). Nó khác cache-aside ở app:

- Proxy trả kết quả Redis command nhanh mà không gọi data shard.
- Giá trị trong proxy **có thể stale trong thời gian cache**, thay đổi ở backend không đồng bộ trực tiếp tới proxy cache.
- Tùy cấu hình, cache time ngắn (thường milliseconds đến tối đa 60 giây theo parameter) và overhead riêng.
- Không giả định chức năng này trên **mọi Redis Open-Source Edition** hay **direct-cluster**.
- Với API cần kiểm quyền/giá hiện hành, phải thử freshness trước khi bật.

**Proxy cache không ngăn DB penetration** nếu key thực sự không có trong Redis và app vẫn liên tục truy vấn DB. Nó chủ yếu giảm Redis hotkey pressure sau khi Redis đã có dữ liệu.

### 12.3. Eviction khác expiration

- **Expiration:** key được đặt EX/PX và trở nên hết hạn theo clock; Redis loại bỏ khi truy cập hoặc background cleanup.
- **Eviction:** instance thiếu memory sẽ loại key theo `maxmemory-policy`, **ngay cả khi TTL chưa tới** (tùy policy).
- **Noeviction:** khi đầy có thể từ chối writes; app vẫn đọc được một phần dữ liệu, nhưng cache fill thất bại.
- Tair Redis OSS-compatible **không dùng cùng default eviction policy cho tất cả series**. Theo tài liệu 2026, Redis OSS/DRAM thường `volatile-lru`, persistent-memory có thể `noeviction`, ESSD không hỗ trợ eviction như in-memory.
- Nếu key không có TTL và policy chỉ `volatile-*`, có thể không có ứng viên eviction phù hợp, dẫn đến write failures.

**Khi thấy miss tăng, đo cả `expired_keys` và `evicted_keys`**. Nếu eviction tăng nhanh nhưng TTL phân tán đúng, nguyên nhân không phải chỉ là “cache avalanche do cùng TTL”.

### 12.4. Redis Cluster key-slot khi dùng Lua và multi-key

Với native Redis Cluster, multi-key atomic command và Lua scripts cần keys nằm **cùng hash slot**. Có thể dùng hash tag:

```text
cache:{course:t-13:42}:payload
lock:{course:t-13:42}:rebuild
meta:{course:t-13:42}:version
```

Các phần trong `{...}` giống nhau nên nhóm keys cùng slot. Tuy nhiên dồn **nhiều entity khác nhau vào một hash tag cố định** sẽ tạo hot shard; chỉ group khi thật sự cần atomic multi-key behavior.

Tair proxy mode có hỗ trợ cross-slot command theo quy tắc riêng, nhưng **không suy đoán các thao tác multi-key đều atomic** và không áp một script Redis Cluster chưa kiểm command/slot. Lock Lua mẫu trong bài chỉ xử lý **một lock key**, nên không có vấn đề cross-slot.

## 13. Kết nối an toàn từ ACK/ECS đến Tair

### 13.1. Cấu hình VPC/private endpoint

1. Tạo **Tair (Redis OSS-compatible) lab instance** trong Region phù hợp, VPC có thể kết nối từ ECS/ACK.
2. Chọn edition/architecture có HA phù hợp; ghi engine version, instance type, shard count và billing.
3. Lấy **private endpoint và port** từ console, không tự đoán host Redis theo tên instance.
4. Cấu hình **Tair IP whitelist** chỉ chứa source IP/CIDR của app. Với ACK dùng Terway/CNI, phải xác định egress source IP thực hoặc security group association theo setup.
5. Tạo Redis account/password riêng cho app, không dùng credential của operator; nếu edition/Redis ACL hỗ trợ, giới hạn commands/keys theo app.
6. **Bật TLS** khi instance/architecture hỗ trợ và cấu hình client verify certificate/CA theo endpoint. Không dùng `sslVerify=false` lâu dài.
7. Dùng Client connection pooling và timeout, kiểm node failover behavior, TLS handshake overhead.
8. Không mở public endpoint hoặc whitelist `0.0.0.0/0` để xử lý lỗi connection ban đầu.

Alibaba Cloud tài liệu 07/2026 xác nhận TLS không hỗ trợ cùng điều kiện trên mọi instance type; phải đọc prerequisites trước khi bật. Thao tác bật TLS có thể làm endpoint/port và cách kết nối thay đổi. Trước thay đổi production cần kế hoạch client cutover.

### 13.2. Hai lớp quyền không được nhầm

- **RAM:** ai được tạo/sửa Tair instance, whitelist, parameters, resize/backup/diagnostics.
- **Redis account/ACL/password:** app có được gọi `GET/SET/DEL/EVAL` vào keyspace phù hợp?
- **VPC/SG/allowlist:** process có kết nối được endpoint?
- **Application auth:** user nào được nhìn course cụ thể; một Redis key hit không chứng minh quyền nghiệp vụ.
- **RDS account:** quyền SQL của app; Redis permissions không cấp quyền database.

Đối với app chỉ cần cache data, không cấp RAM `AliyunKvstoreFullAccess`. Nếu Pod cần gọi Alibaba Cloud APIs để lấy secrets/metadata, dùng RAM role/RRSA tạm; **kết nối Redis protocol** vẫn cần Redis credential riêng theo cơ chế sản phẩm.

### 13.3. Dữ liệu trong cache vẫn cần bảo vệ

- Không cache raw password, access token, secret, payment card number hoặc full PII nếu không thực sự cần thiết.
- Hạn chế key tags/logging làm lộ tenant IDs hoặc object keys nhạy cảm.
- Không cho user định nghĩa tên Redis command/key tùy ý.
- Không sử dụng `KEYS *`, `FLUSHALL`, `FLUSHDB` trên shared/production; ảnh hưởng mọi tenants và có thể gây avalanche tức thì.
- Dùng `SCAN` với giới hạn và đọc quyền phù hợp nếu cần khám phá keys.
- Bảo vệ backup, audit logs, SLS retention và truy cập operator theo least privilege.

## 14. Cấu hình Spring Boot: Redis client, timeout, metrics

### 14.1. Các thành phần

Ứng dụng Spring Boot có thể dùng:

- `spring-boot-starter-data-redis` (Lettuce mặc định trong nhiều phiên bản) hoặc Jedis driver tương thích.
- `StringRedisTemplate`/`RedisTemplate` cho cache-aside tự quản lý.
- Micrometer/Actuator để đo cache hit/miss, latency, DB loader count.
- HikariCP/RDS driver và repository có query theo tenant.
- Resilience4j hoặc limiter/bulkhead do platform chọn.
- Nếu dùng `@Cacheable`, phải kiểm serializer, null-value behavior, TTL, eviction, key generation và invalidation; **annotation không tự giải quyết breakdown/avalanche**.

### 14.2. application.yaml minh họa

**Ví dụ Spring Boot 3.x**, property binding phải đối chiếu version đang sử dụng:

```yaml
spring:
  application:
    name: course-api
  data:
    redis:
      host: ${REDIS_VPC_HOST}
      port: ${REDIS_PORT:6379}
      password: ${REDIS_PASSWORD}
      timeout: 250ms
      connect-timeout: 250ms
      ssl:
        enabled: true
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: course-api

app:
  cache:
    course-base-ttl: 600s
    course-jitter-max: 180s
    negative-base-ttl: 45s
    miss-loader-max-concurrency: 12
```

Các giá trị kết nối trong ví dụ sử dụng **Spring environment placeholders** (như ở `spring.data.redis.host` và `spring.datasource.password`) để lấy từ môi trường lúc chạy, không chứa mật khẩu literal. Không đặt password/credential vào file và commit Git. Trong môi trường cần TLS xác minh CA hoặc đặc thù client, phải cấu hình truststore/SSL context phù hợp với certificate Tair; chỉ bật `ssl.enabled` chưa luôn đủ để verify CA theo chuẩn tổ chức.

**Không chọn 250 ms/12 threads như khuyến nghị phổ quát.** Đo p95 Redis RTT, số Redis clients/nodes, SLA API, RDS connection pool và rollback plan. Khi cache chậm, timeout quá dài cộng retry có thể chiếm hết servlet threads.

### 14.3. Tránh tạo connection mới trên mỗi request

Tạo Redis client singleton/pooled theo cấu hình Spring Boot, không chạy `new RedisClient`/`connect()` ở mỗi GET. Với Tair failover:

- Client phải reconnect và có backoff, không loop nóng khi endpoint lỗi.
- Connection pool max/idle/timeout có giới hạn; các Pod nhân bản làm tăng tổng connections.
- Với cluster direct mode, client cần hỗ trợ Redis Cluster slot routing và topology refresh; với proxy mode, kết nối endpoint proxy được công bố.
- Health/readiness probe không nhất thiết phải đánh NotReady **mọi Pod** chỉ vì Redis tạm lỗi; nếu app có bounded degraded mode, cân nhắc health phản ánh năng lực thật để tránh domino restarts.

## 15. Mẫu Java cache-aside có negative caching và jitter

Đây là **mã minh họa khả thi theo Spring Data Redis**, tập trung đường read. Các interface/DTO được lược giản; code cần đặt trong dự án Spring Boot có imports, DI, repository và xử lý business authorization đúng.

```java
// CourseCacheService.java — ví dụ đọc; không phải hệ thống production hoàn chỉnh.
@Service
public class CourseCacheService {

    private static final String NULL_SENTINEL = "__COURSE_NOT_FOUND__";
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final CourseRepository courses;
    private final CourseAuthorization authorization;

    public CourseCacheService(
            StringRedisTemplate redis,
            ObjectMapper mapper,
            CourseRepository courses,
            CourseAuthorization authorization) {
        this.redis = redis;
        this.mapper = mapper;
        this.courses = courses;
        this.authorization = authorization;
    }

    public Optional<CourseView> find(String tenantId, long id, Caller caller) {
        if (id <= 0 || id > 9_000_000_000_000L) {
            throw new IllegalArgumentException("Invalid course id");
        }
        // Quyền thuộc application, KHÔNG lấy cache hit thay kiểm quyền.
        authorization.assertCanReadCourse(caller, tenantId, id);

        String key = "lms:prod:v2:course:" + tenantId + ":" + id;
        String cached = null;
        try {
            cached = redis.opsForValue().get(key);
        } catch (RuntimeException cacheUnavailable) {
            // Record metric; chuyển xuống DB chỉ qua limiter/bulkhead bên ngoài.
            // Không log nội dung token/user/secret.
        }

        if (NULL_SENTINEL.equals(cached)) {
            return Optional.empty();
        }
        if (cached != null) {
            try {
                CourseView view = mapper.readValue(cached, CourseView.class);
                if (view.id() == id && view.tenantId().equals(tenantId)) {
                    return Optional.of(view);
                }
            } catch (Exception invalidPayload) {
                // Bỏ qua payload hỏng; có thể schedule key invalidation async.
            }
        }

        // Ở production, bao nhánh này trong per-key singleflight/bulkhead.
        Optional<CourseView> fromDb = courses.findPublicByTenantAndId(tenantId, id);
        long ttlSeconds = fromDb.isPresent()
                ? 600 + ThreadLocalRandom.current().nextLong(0, 181)
                : 45 + ThreadLocalRandom.current().nextLong(0, 16);

        String toStore;
        try {
            toStore = fromDb.isPresent()
                    ? mapper.writeValueAsString(fromDb.get())
                    : NULL_SENTINEL;
        } catch (JsonProcessingException serializationProblem) {
            // Không cache nếu serialize lỗi, vẫn trả dữ liệu DB.
            return fromDb;
        }
        try {
            redis.opsForValue().set(
                    key, toStore, Duration.ofSeconds(ttlSeconds));
        } catch (RuntimeException cacheWriteFailed) {
            // Cache best effort. Log metric và giới hạn DB fallback ở lớp ngoài.
        }
        return fromDb;
    }
}
```

**Giới hạn có chủ đích của đoạn code:** chưa triển khai singleflight, Redis outage bulkhead, read/write race prevention, retries và outbox. Chỉ dùng để hiểu **cache-aside + null sentinel + TTL jitter + tenant/authorization**. Không copy chạy trong production và kỳ vọng đã chống cache breakdown/avalanche. Các types `CourseView`, `CourseRepository`, `Caller` và `CourseAuthorization` là interfaces/domain model do người học phải tự xây.

### 15.1. Không cho negative cache che lỗi vận hành

- Database timeout/500 không phải `Optional.empty()`; phải phân biệt exception với no-row.
- Khi kiểm user chưa có quyền, trả 403/404 theo policy **trước khi cache read**; không ghi result unauthorized thành sentinel chia sẻ.
- Khi create entity dưới một ID từng negative cached, trigger invalidation.
- Không giữ toàn bộ response với authentication header hoặc token trong Redis.
- Thêm metric `cache.lookup.hit`, `cache.lookup.negative_hit`, `cache.lookup.miss`, `cache.db_load`, `cache.redis_error`.

### 15.2. Thêm concurrency guard vào read loader

Thay nhánh query DB ở trên bằng một **singleflight/miss-loader** có giới hạn:

```text
read(key):
  validate + authorize
  v = redis.GET(key)
  if v is positive/negative hit: return v

  if !bulkhead.tryAcquireWithin(deadline):
      return stale_if_business_allows_else_429_or_503

  if localSingleflight.existingFuture(key):
      return awaitFutureWithin(deadline)

  if redis.SET(lockKey, randomToken, NX, PX, lease):
      try:
          v2 = redis.GET(key)  // double-check sau khi giành lock
          if hit: return v2
          dbValue = database.get(key)
          redis.SET(cacheKey, dbValue_or_nil, EX, jitteredTTL)
          return dbValue
      finally:
          releaseLockIfOwner(token)
  else:
      wait small jitter, retry redis GET limited times
      if still unavailable: degrade within policy, NOT unlimited DB fallback
```

Đây là **thuật toán mô tả**, không phải code Java/Redis Lua copy chạy. Kết hợp local singleflight và distributed lock có thể cần thiết khi mỗi Pod đều được 10.000 request/giây nhưng cần lưu ý mọi waiter vẫn chiếm memory/socket/thread nếu thiết kế synchronous blocking; queue bounds và deadline rất quan trọng.

## 16. Release distributed lock an toàn bằng Lua

Không giải phóng lock bằng `DEL lockKey` nếu không kiểm ownership. Ví dụ:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = random token mà holder đã ghi trong SET NX PX
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

Vì script chạy atomically trên **một Redis key** theo khả năng EVAL được hỗ trợ, holder cũ không vô tình xóa lock của holder mới sau khi lease của chính mình hết hạn.

Một ví dụ kịch bản:

```text
T1: Pod A SET lock token=A NX PX 3000 → OK
T2: Pod A query RDS chậm 4 giây
T3: Lease A hết hạn sau 3 giây
T4: Pod B SET lock token=B NX PX 3000 → OK
T5: Pod A gọi Lua GET==A? Không, là B → không xóa
T6: Pod B tiếp tục giữ lock hợp lệ
```

**Nhưng:** ở T5, Pod A có thể **vẫn SET stale cache value** nếu không có version check và writer chạy đồng thời. Safe unlock không bảo đảm read consistency. Với cần strong ordering, dùng version fencing/CAS hoặc bypass cache; không lấy Redis mutex đơn giản làm distributed transaction lock cho RDS data.

### 16.1. Không lạm dụng lock time và retry

- Lease quá ngắn tạo nhiều loader cùng tồn tại; lease quá dài làm các waiter chờ lâu khi holder crash.
- Không tăng thời gian lease vô hạn. Có thể dùng renew nhưng phải thiết kế owner/deadline và shutdown.
- Không dùng global lock cho toàn ứng dụng; sẽ tuần tự hóa mọi cache misses và có thể gây meltdown.
- Waiters cần deadline độc lập, bounded queue và fallback theo business.
- Với Redis Cluster, scripts/key slots phải tương thích architecture; kiểm tài liệu Tair command support.
- Không coi lock là cách chữa DB outage: nếu DB down, lock holder vẫn không nạp được gì, các waiter cần trả lỗi có kiểm soát.

## 17. Write path Spring Boot: invalidation đúng thời điểm

### 17.1. Transactional update và after-commit callback

Trong Spring, một lựa chọn đơn giản cho ứng dụng single writer:

```java
// Mã minh họa (domain event + listener).
public record CourseChanged(String tenantId, long courseId, long rowVersion) {}

@Service
public class CourseCommandService {
    private final CourseRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void publishCourse(String tenantId, long id, CourseUpdate request) {
        CourseEntity row = repository.findForUpdate(tenantId, id)
                .orElseThrow();
        row.applyValidatedUpdate(request); // Update trong DB transaction.
        repository.save(row);
        publisher.publishEvent(
                new CourseChanged(tenantId, id, row.getVersion()));
    }
}

@Component
public class CourseInvalidationListener {
    private final StringRedisTemplate redis;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onCourseChanged(CourseChanged event) {
        String key = "lms:prod:v2:course:"
                + event.tenantId() + ":" + event.courseId();
        try {
            redis.delete(key);
        } catch (RuntimeException redisFailure) {
            // Record failure metric & alert; cần outbox/retry bền vững cho
            // dữ liệu không cho phép stale lâu.
        }
    }
}
```

Đoạn code là skeleton, cần constructor/DI/imports và logic event error policy trước khi build. `@TransactionalEventListener(AFTER_COMMIT)` ngăn delete trước khi DB commit nhưng **không durable**: process có thể crash sau COMMIT và trước listener, hoặc Redis DEL fail rồi không replay. Với production cần guarantee cao, dùng **transactional outbox** hoặc CDC + idempotent consumer.

### 17.2. Event đến sai thứ tự cũng làm cache stale

Nếu hai transaction A/B sửa cùng course, event version 19 có thể đến trước event version 18 qua queue; nếu consumer cũ rebuild cache sau consumer mới, cache quay về trạng thái cũ. Cần:

- **Idempotency** theo event ID.
- **Ordering** theo entity key/partition khi cần.
- **Version aware compare-and-set**; không ghi payload version thấp hơn giá trị đang có.
- Giới hạn freshness; có retry/backoff và dead-letter queue có giám sát.
- **Bảo vệ chống mất event** nếu queue down/producer crash.
- Tách thao tác **invalidate** (thường idempotent) khỏi **rebuild** (cần version check nếu multi-writers).

### 17.3. TTL không thay thế invalidation

Một TTL 10 phút chỉ là thời điểm cache **tự biến mất muộn nhất** trong trường hợp không bị evict; khi DB update, user có thể nhìn bản cũ suốt 10 phút nếu không invalidate. Với quyền đã thu hồi hoặc content unpublish, thiết kế phải ưu tiên data correctness/security hơn việc tối ưu hit rate.

## 18. Bloom filter thực hành trên Tair Enterprise DRAM

**Chỉ thực hiện nếu instance Tair lab có hỗ trợ TairBloom**. Lệnh minh họa, kết nối bằng client đã cấu hình private endpoint, auth và TLS.

```redis
BF.RESERVE bloom:lms:course:t-13:v1 0.01 100000

BF.ADD bloom:lms:course:t-13:v1 42
BF.ADD bloom:lms:course:t-13:v1 43

BF.EXISTS bloom:lms:course:t-13:v1 42
BF.EXISTS bloom:lms:course:t-13:v1 999999

BF.INFO bloom:lms:course:t-13:v1
```

Kết quả thường mong đợi:

- `BF.EXISTS ... 42` → 1 (**có thể tồn tại**, vì đã add).
- `BF.EXISTS ... 999999` → 0 (**không có trong tập đã add**) ở lab chưa thêm item đó, trừ khi false positive làm trả 1.
- Nếu response là 1 cho một ID chưa thêm, đó là **false positive**, không phải dữ liệu chắc chắn tồn tại.
- `BF.INFO` cho thấy cấu hình layer/capacity/entries để dự báo autoscale.
- Không gọi `BF.RESERVE` lại trên key đã tồn tại nếu lệnh không cho phép; dùng key version mới khi rebuild.

**Không được dựa vào Bloom negative để trả 404 cho đối tượng vừa CREATE nếu pipeline chưa thêm ID mới**. Với dữ liệu mutation mạnh, có thể chuyển sang negative caching và kiểm DB, hoặc dùng Bloom filter theo snapshot generation và cơ chế fallback cho ID mới.

TairBloom hoạt động theo scalable Bloom filter; nếu tạo bằng `BF.ADD` trước khi `BF.RESERVE`, capacity mặc định có thể thấp và dẫn tới nhiều layer/chi phí bộ nhớ. Với tập lớn, reserve capacity dự kiến trước. TairBloom **không xóa item đơn lẻ**; phải dùng versioning/rebuild/rotation theo thiết kế.

## 19. Đo số liệu: khi nào xem cache là hoạt động đúng?

### 19.1. Metric ứng dụng quan trọng

| Metric | Định nghĩa | Phát hiện |
|---|---|---|
| `cache_get_total{result=hit}` | Positive cache hit | Hit ratio |
| `cache_get_total{result=negative_hit}` | Null sentinel hit | Penetration bị hấp thụ |
| `cache_get_total{result=miss}` | Cache miss có query DB/fallback | Breakdown/avalanche |
| `cache_load_inflight` | Số loaders DB đang chạy | Herd hoặc lock contention |
| `cache_load_suppressed_total` | Request bị limiter/singleflight chặn | Bảo vệ DB đang hoạt động |
| `cache_refresh_duration` | Thời gian refresh cache | Readiness/soft TTL budget |
| `cache_redis_errors_total` | Timeout/connect/auth/TLS/command errors | Redis outage/switchover |
| `cache_stale_served_total` | Lượt phục vụ dữ liệu stale có chủ đích | Rủi ro consistency |
| `cache_invalidation_failed_total` | DEL sau COMMIT/outbox consumer fail | Stale window |
| `cache_bloom_negative_total` | Bloom reject không query DB | Penetration defense |
| `cache_bloom_false_positive_total` | Bloom maybe-present, DB no-row | FPR thực tế |
| `db_query_total{source=cache_miss}` | SQL từ cache miss | DB amplification |
| `db_pool_pending_threads` | Hikari waiters | DB pool exhaustion |
| `api_response_total{status}` | 2xx/4xx/5xx/429 | Degradation và user impact |

**Không gắn `tenantId` hoặc `courseId` lên mọi time-series label**: cardinality lớn có thể làm monitoring/SLS đắt và chậm. Với hotkey diagnosis, dùng sampling/công cụ chuyên biệt Tair thay vì tạo millions of Prometheus series.

### 19.2. Metric Tair/RDS/ACK

- Tair instance CPU, memory utilization, fragmentation, bandwidth, connections, QPS theo read/write.
- `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`, slowlog.
- Per-shard load, hotkey/largekey analysis, proxy stats nếu edition hỗ trợ.
- RDS CPU/IOPS, active connections, slow SQL, lock wait, read latency.
- ACK/ECS Pod CPU, memory, restarts, autoscaler/node capacity và network latency.
- API Gateway/WAF rate limits, ALB 5xx, p95/p99 ứng dụng.
- Chi phí CloudMonitor/SLS, RDS, Tair memory/shards, ECS/autoscaler.

Theo tài liệu Tair 04/2026, **Real-time Key Statistics** và slow/audit logs được cung cấp tùy edition; không mặc định mọi kiến trúc có đủ dashboard để truy vấn từng hotkey.

### 19.3. So sánh tỷ lệ hit cẩn thận

Công thức:

```text
positiveHitRatio = positiveHits / (positiveHits + negativeHits + misses)
overallCacheHitRatio = (positiveHits + negativeHits) / allCacheLookups

DB amplification =
    number of DB load queries / number of distinct legitimate cache misses
```

Ví dụ 90 positive hits, 5 negative hits, 5 misses trong 100 lookups:

- Positive hit rate = 90%.
- Overall hit rate = 95%.
- Nếu trong 5 misses có 100 requests đồng thời, hệ thống có thể chạy 100 queries thay vì 5 do breakdown.

**Hit ratio cao không chứng minh database được bảo vệ trong peak.** Cần xem concurrency, per-key loader count và DB connections tại thời điểm miss spike.

## 20. Tính toán capacity và chi phí cache ở mức thiết kế

### 20.1. Ước lượng memory cơ sở

Giả sử muốn cache 200.000 course metadata objects, trung bình payload 1 KiB:

```text
Payload = 200,000 * 1 KiB ≈ 195.3 MiB

Thêm key names, Redis object overhead, allocator fragmentation,
connection buffers, replica overhead và headroom.

=> Không chọn instance 200 MiB rồi kỳ vọng đủ 195 MiB payload.
```

Kích thước thật phụ thuộc serializer, key length, Redis data type, Tair edition, cluster/proxy, replicas và overhead. Đo `MEMORY USAGE` trên key mẫu trong môi trường lab nếu command được hỗ trợ và so với tổng `used_memory`/`maxmemory`.

### 20.2. Mô hình chi phí

```text
Monthly cache-related cost =
    Tair instance (memory/edition/architecture/replicas/shards)
  + monitoring, audit log retention, snapshots/backup
  + app-side local cache memory and CPU
  + network between app, Tair and RDS
  + RDS queries avoided (benefit)
  + DB queries from misses/rebuild/outages (risk)
  + cross-region replication/HA when required
  + operational effort, incident recovery
```

**Bài toán TCO:** Tair đắt hơn nhưng làm giảm RDS capacity và p95 latency có thể tổng thể có lợi; Tair rẻ nhưng quá ít memory dẫn tới evictions, DB overload và downtime có thể có TCO cao hơn. Không dùng đơn giá tưởng tượng; lấy giá thực theo Region/edition trong Alibaba Cloud Billing/Pricing.

### 20.3. Một phép tính avalanche đơn giản

Nếu bình thường 10.000 request/s với cache hit ratio 95%, DB chịu khoảng 500 queries/s (giả sử mỗi miss thành đúng 1 SELECT).

Khi 80% keys cùng expired và hit ratio tụt còn 20%, DB có thể phải chịu **8.000 queries/s**, tăng **16 lần** so với bình thường. Nếu DB được sizing cho 1.000 queries/s, không có circuit/bulkhead/TTL jitter, service có thể sập.

Sau khi thêm jitter và limiter, chỉ một phần misses được chuyển DB trong mỗi cửa sổ. Phần còn lại phải **stale hợp lệ, queued async, 429/503** theo policy; không có kỹ thuật nào vừa đảm bảo dữ liệu luôn mới, vừa trả tất cả 10.000 requests/s khi DB chỉ đáp ứng được 1.000 queries/s.

## 21. Checklist kiến trúc trước khi triển khai production

1. **Source of truth xác định rõ:** RDS hoặc một nơi khác, không lấy Redis cache làm giao dịch authoritative.
2. **Cache key có tenant/version/locale:** không cross-tenant leak hoặc collision.
3. **Chính sách TTL có budget:** positive TTL, negative TTL, jitter và max staleness nhất quán.
4. **Read cache-aside có null sentinel:** không query DB vô hạn cho ID absent lặp.
5. **Bloom chỉ khi đáng giá:** edition TairBloom phù hợp, sync/rebuild đúng và không dùng như auth.
6. **Hotkey strategy:** singleflight/per-key mutex, double-check, bounded waits, no blind unlock.
7. **Write invalidation:** DB commit trước, DEL sau; có outbox/replay nếu không chấp nhận mất event.
8. **Consistency contract:** stale mức nào được phép, hard expiry, trường hợp bypass cache.
9. **Circuit + bulkhead:** cache outage không tạo flood xuống RDS.
10. **Tair HA:** chọn đúng topology/Region, thử failover/reconnect và quota, không coi zero downtime là chắc chắn.
11. **Network/TLS/ACL:** VPC endpoint, allowlist, Redis credentials riêng, secrets và RAM tối thiểu.
12. **Observability:** metrics hits/misses/negative/hotkey/evictions/latency/cost, alert có owner.
13. **Deploy/canary:** feature flag bật từng lớp (negative cache → singleflight → Bloom nếu có), rollback config.
14. **Warmup:** giới hạn prewarm QPS, tránh thundering herd do chính job tạo.
15. **Runbook:** DBA, cache operator, app owner và incident escalation rõ ràng.
## 22. Lab A — Cache-aside, negative caching và TTL jitter

**Mục tiêu:** dựng một demo đọc course từ RDS/Tair, xác nhận Redis cache làm giảm query DB, negative cache hạn chế penetration và TTL jitter phân tán thời điểm hết hạn.

### 22.1. Điều kiện an toàn

- Một **Tair (Redis OSS-compatible) lab** trong VPC, dùng endpoint private, whitelist chính xác, account riêng, TLS nếu edition hỗ trợ.
- Một **RDS MySQL/PostgreSQL lab** có bảng `courses` giả và account `SELECT` tối thiểu.
- Một Spring Boot app lab trên ECS/ACK cùng VPC, không chứa dữ liệu học viên thật.
- CI/terminal được ủy quyền, cấu hình Redis credential bằng secret store; không đặt password trong command line history.
- Tài nguyên có tag/owner và giới hạn ngân sách; kế hoạch dọn RDS/Tair/ACK và logs sau lab.
- Cho phép ghi những key dưới prefix `lms:lab:*` **trên instance dành riêng cho lab**. Không chạy `FLUSHALL` hoặc `FLUSHDB`.

### 22.2. Tạo dữ liệu và ghi baseline

Trên RDS bằng tài khoản migration/DBA **riêng của lab**:

```sql
CREATE TABLE IF NOT EXISTS courses (
    id BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    title VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id)
);

INSERT INTO courses (id, tenant_id, title, version)
VALUES
(42, 't-13', 'Spring Boot căn bản', 1),
(43, 't-13', 'Docker và Kubernetes', 1);
```

Đây là SQL MySQL-family mang tính minh họa. Trong PostgreSQL cần điều chỉnh một số cú pháp nếu dùng loại dữ liệu hoặc UPSERT khác. Bảng đơn giản phục vụ demo; production cần unique constraint phù hợp, transaction và security columns.

Trước khi bật cache, gọi API lab `GET /courses/42` 100 lần với tải thấp và ghi:

- Tổng số SQL SELECT trong repository.
- API p50/p95/p99.
- Redis hit/miss (ban đầu tất cả requests có thể bỏ qua Redis).
- CPU/connection pool của RDS.
- Kết quả response và quyền truy cập.

### 22.3. Khởi động cache với key TTL có jitter

Lệnh Redis sau là **minh họa khi đang ở kết nối CLI authenticated của lab**, không gửi passwords qua lệnh:

```redis
SET lms:lab:v2:course:t-13:42 "{\"id\":42,\"title\":\"Spring Boot căn bản\"}" EX 600
GET lms:lab:v2:course:t-13:42
TTL lms:lab:v2:course:t-13:42

SET lms:lab:v2:course:t-13:99999 "__COURSE_NOT_FOUND__" EX 45
GET lms:lab:v2:course:t-13:99999
TTL lms:lab:v2:course:t-13:99999
```

Trong ứng dụng Spring Boot, TTL jitter được tính ở từng lần cache fill. Đừng cố chọn cùng TTL 600 cho toàn bộ keys lab khi bài tập đang kiểm tác dụng jitter.

### 22.4. Các phép thử cơ bản

1. Xóa **chỉ key lab của course 42** bằng `DEL lms:lab:v2:course:t-13:42`.
2. Gọi GET lần đầu: Redis miss, RDS query 1 lần, Redis có JSON sau fill.
3. Gọi 100 GET tiếp: phần lớn là cache hits, DB query count gần như không tăng.
4. Gọi GET ID `99999` lần đầu: DB trả no-row, cache lưu sentinel.
5. Gọi lại ID `99999` 100 lần trong TTL 45 giây: DB no-row query không tăng.
6. Thử cùng course ID nhưng khác tenant; phải sinh **key khác và quyền truy cập được kiểm**.
7. Cập nhật course 42 qua API write dùng DB commit → cache DEL; GET sau update đọc version mới.
8. Tạo một course từng negative cached; sau commit xóa sentinel, GET phải trả record mới.
9. Quan sát TTL có phân phối khác nhau khi nạp nhiều keys; không chỉ nhìn một key.
10. Ghi tỷ lệ hit và không-log thông tin nhạy cảm vào báo cáo.

**Điều phải giải thích:** cache hit/negative-hit là **một dạng tránh query DB**, nhưng null caching không chống được request vào hàng trăm nghìn IDs khác nhau chưa từng được hỏi. Khi đó cần rate limiting và có thể Bloom filter nếu tập IDs đã được quản lý đúng.

### 22.5. Bộ lệnh quan sát Redis an toàn

```redis
INFO stats
INFO keyspace
INFO memory
SLOWLOG GET 10
SCAN 0 MATCH lms:lab:v2:course:* COUNT 100
```

`SCAN` là cursor-based: kết quả 1 batch không chứng minh đã đọc đủ mọi key; để duyệt đầy đủ phải lặp cursor đến 0. Chỉ dùng prefix lab, tránh enumerating huge keyspace trên shared instance. Một số lệnh cần permission/command support theo Tair edition.

**Không benchmark bằng `KEYS *`, `FLUSHALL`, `CONFIG SET` hoặc `DEBUG`.** Các lệnh đó có thể gây ảnh hưởng diện rộng và không cần thiết cho bài.

## 23. Lab B — Mô phỏng breakdown và avalanche có kiểm soát

**Mục tiêu:** đo sự khác biệt giữa 100 requests trùng **một key** và 100 requests tới **nhiều key** cùng miss, sau đó chứng minh per-key coordination, TTL jitter và bulkhead làm giảm áp lực RDS.

**Chỉ thực hiện trên cluster/DB lab độc lập**, dữ liệu giả, giới hạn cứng số request/concurrency/QPS và có người giám sát; không gây tải cao tới instance shared/production.

### 23.1. Mô phỏng breakdown

1. Nạp `courses/42` vào cache, đảm bảo baseline hit.
2. Tạo endpoint/flag lab cho phép điều chỉnh cache TTL ngắn và repository query delay giả, **không sleep trong database thật bằng SQL nặng**.
3. Chọn tối đa 20 concurrent virtual users, gửi cùng khóa `42` khi key vừa expire.
4. Đo `dbQueryCount`, `cacheMissConcurrent` và p95 latency ở bản code **chưa có singleflight**.
5. Bật local singleflight per-key rồi chạy cùng kịch bản; đo số DB loads giảm.
6. Nếu app có nhiều Pods, kiểm local singleflight không đủ để phối hợp giữa Pods; bật Redis mutex trên **cùng key** hoặc worker refresh theo thiết kế.
7. Thử request timeout/holder crash giả trong lab và kiểm Redis lock có TTL; waiter không giữ tài nguyên vô hạn.
8. Kiểm Lua unlock với token sai trả 0 và không xóa lock của holder khác.
9. Cập nhật DB khi loader đang chạy; quan sát race stale value, giải thích vì sao lock chưa bảo đảm consistency tuyệt đối.
10. Thu hồi feature flags/short TTL sau lab và xác minh traffic bình thường.

Kết quả dự kiến (không phải kết quả đo thật):

| Trạng thái | Requests cùng key | Số DB loads kỳ vọng |
|---|---:|---|
| Không phối hợp | 20 | Có thể tiến gần 20 trong một khoảng ngắn |
| Per-key local singleflight trong một JVM | 20 | Gần 1 nếu cùng process và cùng cửa sổ |
| Nhiều Pods, chỉ có local singleflight | 20 | Có thể 1 mỗi Pod, không phải toàn cluster |
| Distributed per-key mutex đúng | 20 | Gần 1 trong điều kiện lease/timeout hoạt động tốt |
| DB down, mutex có hoạt động | 20 | Không thể có dữ liệu mới; phải degrade có giới hạn |

Không báo “exactly one DB query” như cam kết: failover, lock TTL hết, retry và timeouts có thể tạo hơn một loader.

### 23.2. Mô phỏng avalanche do TTL đồng bộ

1. Chuẩn bị tối đa **100 keys lab** với dữ liệu nhỏ, không ảnh hưởng instance khác.
2. Với chế độ A, nạp toàn bộ gần như đồng thời cùng TTL 60 giây.
3. Trong cửa sổ dự kiến expiration, gửi tải nhẹ, **bounded** trên tập keys này và đo cache miss/DB QPS theo giây.
4. Với chế độ B, nạp keys TTL `60 + Uniform(0..60)` giây hoặc theo lịch so le.
5. Giữ cùng mẫu request và tổng số keys để so phân phối miss.
6. Đo peak DB QPS, p95 API, số expired keys; kết luận jitter có giảm peak không.
7. Bật limiter/bulkhead trên DB loader, quan sát khả năng từ chối/serve stale phù hợp SLO.
8. Sau đó mô phỏng **cache unavailable** qua test double/feature flag trong app lab; không tắt Tair production hoặc xóa toàn bộ cache.
9. Xác minh khi Redis down, API không gửi quá số DB loader tối đa đã cấu hình.
10. Khôi phục Redis mock và prewarm **theo batch có rate limit**, tránh tạo một avalanche mới.

**Sai lầm cần tránh:** dùng 100.000 concurrent requests để “thử cho thật” khi không có capacity plan hoặc ngân sách. Bài học là đo sự khác nhau **theo cùng tải giới hạn**, không làm suy giảm tài nguyên bên ngoài lab.

### 23.3. Mô phỏng penetration

- Với **cùng ID không tồn tại**, so DB SELECT count khi tắt/bật negative cache.
- Với **nhiều IDs không tồn tại khác nhau**, thấy negative cache chỉ giúp sau khi ID đã được hỏi; bật request/tenant quota.
- Nếu có Tair Enterprise DRAM và Bloom đã build/sync, kiểm `BF.EXISTS` cho ID đã add và ID chưa add.
- Tạo course mới sau khi Bloom snapshot được dựng, mô tả failure mode nếu Bloom chưa cập nhật và ứng dụng tin “absent” quá sớm.
- Kiểm API vẫn không tiết lộ dữ liệu tenant khác khi cache key được đoán.

## 24. Runbook khi cache gặp sự cố

### 24.1. Mốc 0–5 phút: bảo vệ database và tính đúng đắn

1. **Xác định tác động:** tỷ lệ 5xx, p95 API, Redis timeout, DB connections/CPU, số endpoints bị ảnh hưởng.
2. **Phân loại:** penetration (nhiều ID absent), breakdown (một hot key), avalanche (nhiều key miss/cache outage).
3. **Giới hạn áp lực DB:** bật bulkhead/rate limit/feature degradation đã được chuẩn bị, ưu tiên transaction critical.
4. **Chặn retry storm:** giảm số retries và chặn automatic unlimited fallback, không tăng timeout vô hạn.
5. **Giữ business correctness:** không trả stale cho payment/access revocation; có thể tạm từ chối chức năng không critical.
6. **Không chạy FLUSHALL để “làm sạch Redis”** — hành động này có thể biến sự cố nhỏ thành avalanche toàn diện.
7. **Ghi thời gian và release changes:** application deployments, TTL config change, Tair failover, RDS change hoặc background prewarm.

### 24.2. Mốc 5–30 phút: sửa đúng nguyên nhân

**Nếu penetration:**

- Xem pattern invalid IDs, WAF/bot/rate limits, null sentinel hit, Bloom sync status.
- Kiểm không cache DB timeout/permission denial thành null.
- Điều chỉnh negative TTL/lượt request mà không làm lộ tài nguyên nhạy cảm.

**Nếu breakdown:**

- Dùng Tair hotkey analytics/metrics xác định key bị dồn QPS.
- Bật per-key singleflight/mutex hoặc soft TTL đã được test; kiểm khóa có safe unlock.
- Tìm nguyên nhân key bị expire/invalidate quá sớm: deploy, write burst, eviction, manual deletes.
- Kiểm database query plan và row lock của hot course.

**Nếu avalanche:**

- Kiểm Tair availability, error rate, `expired_keys` và `evicted_keys`, instance memory/capacity và endpoint.
- Nếu nhiều TTL giống nhau, thay bằng jitter và preload so le.
- Nếu Redis outage, làm theo recovery Tair/Alibaba, cho client reconnect có backoff.
- Warm cache **có giới hạn** sau khi hệ thống phục hồi; đo DB headroom liên tục.
- Cân nhắc Tair HA/cluster capacity thay vì chỉ tăng RDS read pool.

### 24.3. Sau phục hồi

- Xác minh p95/p99, hit ratio, DB connections và query correctness trở về baseline.
- Kiểm request nào đã bị degrade/stale và có cần thông báo hoặc reconciliation không.
- Ghi timeline SLO/RTO, nguyên nhân, action đã thực hiện và các lỗi monitor/alert.
- Đặt guardrails ở CI/CD: TTL jitter unit tests, invalidation contract tests, outage fault injection.
- Đánh giá Tair network, vendor support, backup/log retention và chi phí tăng đột biến.
- Review thay đổi event/outbox nếu lỗi chính là stale sau write, **không** chỉ tăng TTL.

## 25. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm và xử lý |
|---|---|---|
| Redis hit cao nhưng DB CPU đột ngột tăng | Hotkey breakdown rất ngắn hoặc source workload khác | Xem per-key miss/DB QPS theo giây, không chỉ 5 phút aggregate |
| Hàng nghìn 404 và DB SELECT no-row | Penetration | Negative cache, validation, rate limit, Bloom sync |
| Một course key hết hạn gây DB spike | Breakdown | Singleflight, mutex, prewarm, query profiling |
| Nhiều course keys cùng hết hạn mỗi giờ | TTL đồng bộ | TTL jitter, staged warmup |
| RDS CPU tăng khi Tair vừa failover | Avalanche hạ tầng | Bounded DB fallback, circuit, Tair HA/reconnect |
| Cache miss liên tục dù TTL dài | Memory eviction, delete sự kiện hoặc key mismatch | `expired_keys`/`evicted_keys`/key schema |
| User vừa cập nhật vẫn thấy giá cũ | Write/read race, invalidation fail, soft TTL | After-commit DEL, version/CDC, freshness policy |
| Người không có quyền vẫn lấy course qua cache | Cache key thiếu tenant/auth scope | Auth trước cache, phân vùng key, invalidate dữ liệu nhạy cảm |
| Course vừa được tạo nhưng trả 404 | Negative sentinel hoặc Bloom chưa cập nhật | Invalidate on create, chỉnh Bloom sync policy |
| Lua unlock của Pod A xóa lock Pod B | Unlock bằng DEL mù quáng | Lua compare token rồi DEL |
| 20 Pods vẫn query DB 20 lần | Chỉ có local singleflight | Distributed per-key guard hoặc throttling |
| Redis lock hết hạn trước DB load | Lease ngắn hơn p99 query | Điều chỉnh lease, version-aware writes, bound timeout |
| Redis báo OOM/SET rejected | Memory limit/eviction policy/noeviction | Metric memory, sizing/TTL, kiểm policy edition |
| Redis CPU cao, shards không đều | Hotkey/largekey/slot skew | Tair Real-time Key Statistics, shard metrics, key redesign |
| Redis client không kết nối được | VPC/whitelist/TLS/password/endpoint | Kiểm Region/CNI source IP, CA, endpoint, account |
| `MOVED`/`CROSSSLOT` | Client/cluster mode hoặc hash slots | Redis Cluster-aware client, key-tag đúng |
| Cache có dữ liệu JSON không deserialize được | Schema version/serializer đổi | Versioned key, safe fallback, không deserialize unsafe |
| Bloom commands báo unknown command | Không phải Tair Enterprise DRAM hỗ trợ | Kiểm edition, dùng negative cache/alternative |
| Bloom false positive nhiều | Capacity quá thấp/fill ratio cao | `BF.INFO`, reserve/rebuild/split đúng |
| Tair Proxy query cache trả stale | Proxy cache TTL và update không đồng bộ | Giảm/bỏ feature, kiểm consistency SLA |
| Nhiều connection và p99 Redis tăng | Mỗi request mở connection, pool chưa giới hạn | Spring singleton/Lettuce pool config, network |
| Tair `noeviction` mà SET fail | Hết memory | Increase capacity/TTL, không ép write |
| Mất object video sau khi cache invalidated | Nhầm data source | Cache không lưu media; kiểm OSS/version/CDN |
| Metrics giá SLS tăng nhanh | Log high cardinality, audit retention dài | Sampling, tag cardinality, retention, budget |
| Cache outage biến thành 100% HTTP 503 | Degradation policy quá chặt hoặc thiếu L1 safe | Kiểm yêu cầu business, ưu tiên critical paths, capacity |

**Chẩn đoán ở đúng lớp:** Redis unavailable không đồng nghĩa RDS dữ liệu mất; RDS load cao không đồng nghĩa tất cả Redis cache miss; ứng dụng trả stale không đồng nghĩa Redis trả sai — có thể do race/invalidation business.

## 26. Ma trận kiểm thử kỹ thuật và an toàn

| Test | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | GET course hợp lệ, cache trống | DB đọc 1 lần, SET có TTL |
| T2 | GET lại cùng course trong TTL | Cache hit, không query DB |
| T3 | GET ID không tồn tại lần đầu | DB trả no-row, SET null sentinel ngắn hạn |
| T4 | GET ID không tồn tại lặp nhiều lần | Negative hit, DB query count không tăng |
| T5 | GET 10.000 IDs không tồn tại khác nhau (mô phỏng nhỏ) | Negative cache không đủ; limiter/Bloom cần được đánh giá |
| T6 | DB timeout, nhưng app coi là không có course | **Fail**: không ghi null sentinel trên lỗi DB |
| T7 | Create course từng negative cached | Sentinel được invalidate sau commit |
| T8 | Update course thành công | Cache DEL sau COMMIT, GET tiếp theo thấy version mới |
| T9 | Update DB rollback | Không invalidation event after-commit |
| T10 | DEL cache sau COMMIT thất bại | Có metric, retry/outbox hoặc TTL bound theo policy |
| T11 | Reader stale SELECT trước writer COMMIT rồi SET sau DEL | Có race; cần version/consistency mitigation |
| T12 | Tenant A ID 42 và tenant B ID 42 | Hai keys khác nhau, không lộ dữ liệu |
| T13 | User thiếu quyền GET nhưng cache tồn tại | Auth deny trước khi dùng cached payload |
| T14 | TTL 600 giây cho mọi key warm cùng lúc | Miss spike tại thời điểm expiry |
| T15 | TTL 600 + random 0..180 giây | Miss phân tán hơn qua thời gian |
| T16 | Một hot key bị expire với 20 clients | Singleflight/mutex giảm số DB loads |
| T17 | Nhiều Pods chỉ dùng local mutex | Vẫn có ít nhất một loader mỗi Pod |
| T18 | Redis distributed lock với token sai | Lua không xóa lock của holder khác |
| T19 | Lease lock hết trước query xong | Hai loaders có thể đồng thời; safe unlock chưa đủ consistency |
| T20 | DB down trong breakdown | Waiters hết deadline, trả degraded/503 có kiểm soát |
| T21 | Tair unavailable, tất cả requests bypass DB vô hạn | **Fail**: cần bulkhead/circuit/rate-limit |
| T22 | Tair unavailable, limiter 12 concurrent DB loaders | DB concurrency không vượt cấu hình trong service |
| T23 | Tair master failover lab | Redis client reconnect/backoff, không làm RDS flood |
| T24 | Cache memory đầy, eviction tăng | Quan sát evictions và DB misses tăng |
| T25 | Proxy hotkey cache bật | Kiểm edition và staleness khi backend update |
| T26 | TairBloom BF.EXISTS cho ID đã add | Possibly present; vẫn kiểm DB khi cache miss |
| T27 | TairBloom BF.EXISTS cho ID chưa add | Có thể absent; kiểm liệu Bloom đã sync/rebuild đầy đủ |
| T28 | Create new ID nhưng Bloom chưa cập nhật | Không chặn DB sai nếu sync chưa bảo đảm |
| T29 | Redis OSS instance không có BF commands | Fallback hợp lệ, không giả định module |
| T30 | RDS SELECT timeout | Không giả thành 404 hoặc cache negative |
| T31 | Redis key schema đổi từ v1 sang v2 | Không deserialize nhầm; kế hoạch migration/TTL old keys |
| T32 | Bulkhead full nhưng business cần payment confirmation | Route authoritative với capacity/resilience riêng |
| T33 | Local L1 cache trả stale sau unpublish | Có invalidation/hard-expiry/revocation policy |
| T34 | Redis cache connection không TLS/CA verify theo policy | **Fail** security check trước production |
| T35 | Tair allowlist `0.0.0.0/0` | **Fail** security review |
| T36 | Test tải tạo nhiều keys và quên cleanup | Có chi phí/memory leak; phải cleanup resources lab |
| T37 | Monitoring tag `courseId` trên từng time series | High cardinality; thiết kế lại labels/sampling |
| T38 | Prewarm 100.000 keys khi DB đang yếu | Phải throttle/stagger, không tạo avalanche mới |
| T39 | Cache hit ratio 95% nhưng hotkey miss spike | Phân tích per-second DB amplification, không dựa 5-minute mean |
| T40 | Action cần exactly-once DB write dùng Redis mutex duy nhất | **Fail**: dùng transaction/idempotency/atomic DB operations |

**Các kịch bản mất kết nối, fault injection hoặc QPS spike chỉ chạy trong lab/simulator có giới hạn,** không tắt mạng hay flood bất kỳ dịch vụ Alibaba Cloud production/shared nào.

## 27. Bài tập tổng hợp cho nền tảng học trực tuyến

**Tình huống:** một nền tảng có 500.000 khóa học, 30 Pod Spring Boot chạy trên ACK, backend là RDS MySQL HA. API metadata khóa học ghi 90% read, 10% write; trong ngày khai giảng có một khóa học đạt 15.000 QPS. Cache Tair hiện dùng TTL 600 giây như nhau cho mọi key; gần như toàn bộ course keys được prewarm lúc 08:00. Một bot quét các ID không tồn tại, khiến số lượng DB SELECT tăng. Đội sản phẩm yêu cầu thông tin tên khóa học có thể stale tối đa 30 giây sau publish, còn danh sách học viên đã mua khóa học phải được kiểm quyền chính xác.

### 27.1. Đầu ra cần nộp

1. Vẽ sơ đồ cache-aside GET/DB/SET và write DB COMMIT/DEL, phân biệt RDS source of truth với Tair derived cache.
2. Phân loại ba triệu chứng: invalid IDs, hotkey 15.000 QPS vừa expire, prewarm 500.000 keys cùng TTL.
3. Chọn cache keys có tenant/version, không lộ dữ liệu cá nhân; mô tả serializer và cache schema migration.
4. Chọn TTL có jitter nhưng vẫn đáp ứng **max staleness 30 giây sau publish**, giải thích vì sao cần invalidation.
5. Thiết kế negative caching 30–60 giây và chính sách chặn bot/rate limit.
6. Nếu dùng Bloom, xác định bản Tair hỗ trợ và quy trình thêm IDs mới, rebuild/generation, kiểm false positives.
7. Dùng per-key singleflight và distributed lock chỉ nơi cần; viết cơ chế safe unlock và deadline cho waiters.
8. Chỉ ra race read/write khi reader SET cache version cũ sau writer DEL, đề xuất version/outbox/CDC/hard TTL.
9. Thiết kế circuit/bulkhead để khi Tair outage, RDS không phải nhận toàn bộ 15.000 QPS ngay tức thì.
10. So sánh hai cách: Tair Proxy hotkey query cache và local L1 cache ngắn hạn, ghi rủi ro stale.
11. Vẽ runbook breakdown/avalanche, phân vai app owner/DBA/platform và các ngưỡng cảnh báo.
12. Chạy lab theo tải giới hạn, ghi cache hit/miss, DB query count, p95, RDS CPU và Redis evictions.
13. Tính TCO với phí Tair memory/shards/HA, logging, RDS queries, node pool và chi phí vận hành.
14. Đề xuất rollback config nếu negative cache/Bloom/singleflight gây lỗi freshness.
15. Đảm bảo nội dung thanh toán/quyền vừa thu hồi **không sử dụng stale dữ liệu không hợp lệ**.

### 27.2. Mẫu biên bản

```text
Environment: ACK + Tair (Redis OSS-compatible) + RDS [LAB]
Owner / date:
Business data class and staleness SLO:
Cache key template:
Positive TTL / jitter:
Negative TTL / invalidation on create:
Bloom supported? edition/version:
Hotkey strategy (local / distributed):
Lock lease / wait deadline / double-check:
Write path (DB commit / invalidate / outbox):
Circuit / bulkhead / retry budget:
Concurrent readers and peak planned QPS:
Cache positive/negative hit rates:
DB queries per distinct cache miss:
Redis expired_keys / evicted_keys:
DB p95 / SQL count / connection pool:
Tair topology / cost estimate:
Failure injection scope (LAB ONLY):
Result vs SLO:
Open risks / next actions:
```

### 27.3. Câu hỏi tự kiểm tra

1. **Cache-aside khác read-through ở đâu?** Ứng dụng tự query DB và nạp cache khi miss.
2. **Redis/Tair có tự biết DB row vừa sửa không?** Không; phải invalidate hoặc đồng bộ.
3. **Penetration là một hot key hết hạn?** Không; penetration chủ yếu là request vào key không tồn tại.
4. **Breakdown khác avalanche ở đâu?** Breakdown tập trung ở một/vài hotkeys; avalanche ảnh hưởng nhiều keys hoặc cache hỏng diện rộng.
5. **Cách nhanh nhất chặn query lặp cho ID absent?** Short negative cache/sentinel cùng input validation.
6. **Negative cache có nguy cơ gì khi record mới được tạo?** 404 stale đến hết TTL nếu không invalidate.
7. **Bloom filter có thể false positive không?** Có; “possibly present” không chứng minh row tồn tại.
8. **Bloom có false negative với item đã add thành công không?** Về lý thuyết không; nhưng app có thể chặn sai row **chưa được add** do dữ liệu/sync lệch.
9. **Mọi Tair Redis OSS-compatible đều có TairBloom không?** Không; tài liệu quy định Tair Enterprise DRAM.
10. **Distributed mutex SET NX PX ngăn mọi race với DB không?** Không; lease expiry và cache fill stale vẫn cần xử lý.
11. **Vì sao phải kiểm token trước khi DEL lock?** Tránh holder cũ xóa khóa của holder mới.
12. **TTL jitter chữa được toàn Tair outage không?** Không; cần HA, backpressure, circuit/bulkhead.
13. **Read-only Redis replica có chắc không lag không?** Không; consistency phải được kiểm theo topology.
14. **Thứ tự write cache-aside phổ biến?** DB commit trước, invalidate cache sau.
15. **Vì sao after-commit listener chưa durable?** Process crash hoặc Redis DEL fail có thể làm mất invalidation.
16. **Delayed double delete có chứng minh strong consistency không?** Không, chỉ giảm một số race windows.
17. **Có thể dùng payment state cache để quyết định trừ tiền?** Không; phải kiểm authoritative transaction.
18. **Lỗi Redis có nên chuyển mọi traffic sang RDS vô hạn?** Không, sẽ gây cascade failure.
19. **Hit ratio 99% có nghĩa không có breakdown?** Không; hotkey miss spike vẫn có thể overload DB.
20. **Tại sao phân biệt expired_keys và evicted_keys?** Một thứ là TTL, thứ kia thường do memory policy.
21. **Cache key thiếu tenant ID có nguy hiểm không?** Có thể lộ dữ liệu cross-tenant.
22. **Khi nào không nên dùng stale-while-revalidate?** Dữ liệu quyền/trạng thái giao dịch cần đúng ngay hoặc vừa thu hồi.
23. **Tair Proxy query cache có luôn nhất quán ngay khi key đổi không?** Không; có cửa sổ stale theo proxy cache TTL.
24. **Khi đang Tair failover, application có cần reconnect không?** Có; client/backoff cần được thử.
25. **Điều kiện hoàn thành lab là gì?** Có ALLOW/DENY/failure evidence, metrics trước/sau và không ảnh hưởng production.

## 28. Tài liệu tham khảo chính thức và đối chiếu

Các nguồn dưới đây là tài liệu Alibaba Cloud Tair/Redis OSS-compatible cập nhật trong năm **2026**. Trước khi áp vào production, kiểm tài liệu đúng **edition, architecture, engine version, Region** và đặc tính Spring Boot/Redis client thực tế:

1. [Tair (Redis OSS-compatible) — Features](https://www.alibabacloud.com/help/en/redis/product-overview/product-function-node-kvstore-1): kiến trúc standard, cluster, read/write splitting, security/observability.
2. [Tair — Instance specifications overview](https://www.alibabacloud.com/help/en/redis/product-overview/overview-4): loại instance/series và giới hạn reference.
3. [Tair — Standard master-replica](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances): HA/failover và tính năng single shard.
4. [Tair — Cluster architecture](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances): proxy/direct mode và sharding.
5. [Tair — Tair Proxy features (09/2026)](https://www.alibabacloud.com/help/en/redis/product-overview/features-of-proxy-nodes): query cache hotkeys, điều kiện edition/architecture và eventual stale.
6. [Tair — Detect large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys): skew, DB breakdown và key diagnostics.
7. [Tair — Observability (04/2026)](https://www.alibabacloud.com/help/en/redis/product-overview/observability): QPS, CPU, memory, hotkey/largekey analytics, slowlog và audit.
8. [Tair — TairBloom commands (08/2026)](https://www.alibabacloud.com/help/en/redis/developer-reference/tairbloom-command): BF.RESERVE, BF.ADD, BF.EXISTS, Bloom scaling/memory.
9. [Tair — Bloom filter instance support](https://www.alibabacloud.com/help/en/redis/support/does-apsaradb-for-redis-support-bloom-filters): chỉ Tair Enterprise DRAM theo tài liệu hỗ trợ.
10. [Tair — Key eviction policy](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default): volatile-lru/noeviction và series differences.
11. [Tair — Expiration and expired-key cleanup](https://www.alibabacloud.com/help/en/redis/support/how-do-i-clear-expired-keys): passive/active expiry, monitoring và cache TTL.
12. [Tair — Connection preparation](https://www.alibabacloud.com/help/en/redis/user-guide/connection-preparation): VPC, endpoint và IP allowlist.
13. [Tair — Configure IP whitelists (08/2026)](https://www.alibabacloud.com/help/en/redis/user-guide/configure-whitelists): giới hạn nguồn IP và security groups.
14. [Tair — TLS connections (07/2026)](https://www.alibabacloud.com/help/en/redis/user-guide/use-a-client-to-connect-to-an-apsaradb-for-redis-instance-that-has-ssl-encryption-enabled): certificate/CA, instance prerequisites và clients.
15. [Tair — Enable TLS encryption](https://www.alibabacloud.com/help/en/redis/user-guide/enable-tls-encryption): limitations theo edition/architecture và migration impacts.
16. [Tair — Development and O&M standards](https://www.alibabacloud.com/help/en/redis/use-cases/development-and-o-and-m-standards-for-apsaradb-for-redis): key design, cache vs in-memory DB, hotkeys và operations.
17. [Tair — Change instance configurations](https://www.alibabacloud.com/help/en/redis/user-guide/change-the-configurations-of-an-instance): resize/switchover và connection interruption.
18. [Spring Data Redis reference](https://docs.spring.io/spring-data/redis/reference/): RedisTemplate, serialization, RedisCache abstraction và client integration.
19. [Redis official — SET command](https://redis.io/docs/latest/commands/set/): `NX`, `EX`, `PX` và lock lease semantics.
20. [Redis official — EXPIRE](https://redis.io/docs/latest/commands/expire/): TTL và thời gian sống vật lý của key.
21. [Redis official — EVAL](https://redis.io/docs/latest/commands/eval/): Lua atomic script và key-access rules.
22. [Alibaba Cloud RDS — Overview](https://www.alibabacloud.com/help/en/rds/product-overview/what-is-apsaradb-rds-what-is-apsaradb-rds): database managed làm dữ liệu nguồn.
23. [Alibaba Cloud — Pricing](https://www.alibabacloud.com/pricing): lấy giá thật theo Region/SKU/edition trước khi quyết định.

**Ghi nhớ:** cache-aside là mô hình **ứng dụng đọc cache trước, miss thì đọc dữ liệu nguồn và nạp lại, write thì commit DB rồi invalidate**. **Penetration** cần kiểm ID không tồn tại, **breakdown** cần điều phối các miss trên hotkey, **avalanche** cần phân tán TTL và bảo vệ toàn tầng dữ liệu khi cache gặp sự cố. Tối ưu hit ratio chỉ có ý nghĩa khi **dữ liệu đúng theo SLO, database không bị quá tải và hệ thống vẫn có đường phục hồi an toàn**.
