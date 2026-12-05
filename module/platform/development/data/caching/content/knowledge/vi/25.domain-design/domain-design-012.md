# Chọn cache cục bộ, Redis, HTTP hoặc kết hợp theo tình huống

## Mục tiêu học tập

Trong chương **Thiết kế nghiệp vụ** của module **DATA_CACHING**, bài này đặt các công nghệ cache vào đúng vị trí của quyết định nghiệp vụ: **khi nào dùng cache cục bộ trong JVM như Caffeine, khi nào dùng Redis chia sẻ, khi nào tận dụng HTTP cache ở browser/CDN, và khi nào cần phối hợp nhiều tầng?**

Module DATA_CACHING hướng tới giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới, dung lượng và khả năng vận hành**. Vì vậy chọn cache không thể chỉ dựa trên câu “Caffeine nhanh nhất”, “Redis dùng chung được” hay “CDN gần người dùng nhất”. Mỗi tầng có phạm vi nhìn thấy dữ liệu, khóa, TTL, cơ chế invalidation và rủi ro bảo mật khác nhau; một cấu hình có thể tối ưu tốc độ nhưng làm lộ dữ liệu giữa người dùng hoặc kéo dài tuổi của snapshot cũ quá mức cho phép.

Sau bài học, bạn có thể:

- Phân biệt **browser/private HTTP cache**, **CDN/shared HTTP cache**, **Caffeine/JVM local cache**, **Redis shared cache** và nguồn dữ liệu có thẩm quyền.
- Đánh giá tình huống theo **độ nhạy dữ liệu, phạm vi chia sẻ, ngân sách stale, hit/reuse, kích thước value, số instance, latency và availability SLO**.
- Chọn **không cache**, cache cục bộ, Redis, HTTP hoặc phối hợp theo một **decision framework có thứ tự ưu tiên**.
- Thiết kế cache key theo tenant, user visibility, locale, currency, query/filter, data version và schema; tránh cross-tenant leakage.
- Hiểu **HTTP Cache-Control** như `private`, `public`, `no-cache`, `no-store`, `max-age`, `s-maxage`, `ETag` và `Vary` không đồng nghĩa với TTL/invalidation của Caffeine hoặc Redis.
- Thiết kế đọc **L1 Caffeine → L2 Redis → database/API**, nhưng biết vì sao `CompositeCacheManager` không tự triển khai giao thức đa tầng.
- Giới hạn **độ cũ tích lũy**, xử lý after-commit invalidation, outbox, sourceVersion, stale refill và ghi đè ngoài thứ tự.
- Chống cache stampede theo key và giới hạn tổng concurrency/QPS tới nguồn khi một hoặc nhiều tầng cache bị lỗi.
- Lập **bảng lựa chọn theo tình huống**, giả thuyết chi phí, kế hoạch benchmark, kiểm thử lỗi và giám sát.
- Viết ví dụ Spring Boot/Java cho Caffeine, Redis, HTTP headers và cache adapter, phân biệt code có thể chạy với pseudocode kiến trúc.

## 1. Bắt đầu bằng hợp đồng nghiệp vụ, không bắt đầu bằng sản phẩm cache

Giả sử ba API cùng chạy trong một ứng dụng Spring Boot:

```http
GET /assets/app.7a31.js

GET /tenants/t1/catalog/products/SKU-123

POST /tenants/t1/orders/ORD-456/confirm
```

Ba API này có mục tiêu rất khác:

- Tài nguyên JS có **URL chứa hash**: nội dung bất biến ở URL đó, phục vụ cho nhiều người; cache browser/CDN thường phù hợp.
- Product catalog: nhiều người đọc một snapshot, nguồn thay đổi theo giá/stock và tenant; có thể dùng CDN, Redis và Caffeine **nếu phân biệt public/tenant/scope**.
- Xác nhận đơn hàng: phải thực thi domain validation, kiểm tra giá/tồn kho theo yêu cầu nghiệp vụ và ghi transaction; **không dùng cache HIT để thay một quyết định giao dịch có thẩm quyền**.

Câu hỏi trước khi cấu hình:

> **Phần công việc nào có thể được bỏ qua an toàn nếu một key đã có snapshot được phép tái sử dụng?**

Câu hỏi tiếp theo:

> **Snapshot đó có thể được chia sẻ cho ai, được phép cũ bao lâu, và ai chịu trách nhiệm vô hiệu hóa khi nguồn thay đổi?**

Nếu không có câu trả lời rõ, hãy tối ưu SQL/query, giảm payload hoặc giải quyết N+1 trước khi thêm storage cache mới.

### 1.1. Năm thuộc tính của một đối tượng cache

Một entry nên có hợp đồng khái niệm:

```text
Identity:         key logic và phạm vi tenant/visibility
Value:            immutable representation/read model
Authority:        database, service hoặc index chịu trách nhiệm đúng
Freshness:        sourceVersion, generatedAt, validUntil, TTL
Invalidation:     sự kiện nào, owner nào, phạm vi fan-out nào
```

Nếu key là SKU nhưng value là giá đã cá nhân hóa theo user, identity chưa đầy đủ. Nếu value có TTL 5 phút nhưng nghiệp vụ yêu cầu phản ánh thu hồi quyền trong 1 giây, freshness contract không phù hợp, bất kể provider nào.

## 2. Bản đồ các tầng cache và phạm vi chia sẻ

```mermaid
flowchart LR
    A[Browser riêng của client] --> B[CDN / HTTP shared cache]
    B --> C[Spring API / authorization]
    C --> D[Caffeine L1 Pod A]
    C --> E[Caffeine L1 Pod B]
    D --> F[(Redis L2 dùng chung)]
    E --> F
    F --> G[(Database / search / origin API)]
```

Sơ đồ chỉ thể hiện **các tầng có thể có**; một request chỉ tới một pod, không phải đồng thời đi qua cả Pod A lẫn Pod B. Ngoài ra, một số API có thể không dùng CDN, không dùng Redis hoặc bỏ qua Caffeine.

| Tầng | Phạm vi chia sẻ | Mục tiêu thường gặp | Thời điểm mất dữ liệu | Rủi ro chính |
| --- | --- | --- | --- | --- |
| Browser/private HTTP cache | Browser/profile cụ thể | Giảm network, tải trang nhanh | Evict, browser clear, expiry | Dữ liệu riêng lưu trên thiết bị, logout/permission |
| CDN/shared HTTP cache | Nhiều client tại edge PoPs | Giảm RTT tới origin, traffic internet | TTL, purge, edge eviction | Lộ user data, `Vary`/key sai, purge lag |
| Caffeine L1 | **Một JVM/pod** | Lookup rất nhanh, tránh Redis/network | Process restart, eviction, expiry | Heap/GC, pod khác stale |
| Redis L2 | Nhiều pods/services | Dùng chung hot data, giảm DB/API calls | TTL, eviction, failover | Network, memory, stale/refill, failure |
| Database/search index | Nguồn có thẩm quyền hoặc read model nguồn | Correctness và query | Theo retention/transaction | Query latency, contention, index lag |

**Khác biệt quyết định:** Caffeine là local storage trong RAM của mỗi JVM, Redis là một backend cache truy cập qua mạng, còn HTTP caching là hợp đồng giữa client/proxy và HTTP representation. **Một header HTTP không tự thay đổi entry Redis/Caffeine**, và một lệnh Redis `DEL` không tự purge CDN/browser.

### 2.1. Ai trả lời trước?

Đối với resource có cả ba tầng:

```text
Browser HIT còn fresh:
    không gửi HTTP request đi xa hơn

Browser MISS:
    CDN HIT còn fresh:
        không gọi Spring API

CDN MISS:
    Spring auth / policy
       -> Caffeine HIT:
            không gọi Redis/DB
       -> Caffeine MISS, Redis HIT:
            không gọi DB
       -> Redis MISS:
            đọc nguồn
```

Nhưng để cache HIT thực sự hợp lệ, **mỗi tầng** phải có key, identity, quyền truy cập và freshness đúng theo vị trí của nó.

## 3. Ma trận so sánh ba công nghệ theo quyết định

| Tiêu chí | Caffeine local | Redis shared | HTTP browser/CDN |
| --- | --- | --- | --- |
| Nằm ở đâu | Heap JVM | Redis process/cluster | Browser/edge proxy |
| Lợi thế chính | Rất thấp độ trễ lookup, không network | Tái sử dụng cross-pod, giảm gọi nguồn | Bỏ qua cả network/app và giảm bandwidth |
| Data identity | Java key/object | Serialized key/value | URL + request variants theo HTTP/cache policy |
| Phạm vi invalidation | Một cache object/JVM | Key/namespace Redis | Browser không chủ động purge như CDN; CDN có API/tag/URL purge tùy provider |
| TTL | Caffeine `Expiry`/write/access TTL | `EXPIRE`/`SET ... EX/PX` | `Cache-Control`, `Expires`, `Age` và revalidation |
| Capacity | `maximumSize`/`maximumWeight`, heap | `maxmemory`, memory/eviction policy | Quota/eviction của browser/CDN |
| Dữ liệu user-specific | Chỉ khi scope/key chuẩn và không skip auth | Có thể, nhưng shared backend đòi isolation mạnh | Browser `private`; CDN `public` chỉ với payload shareable |
| Serialization | Local object, có thể tránh codec | Bắt buộc encoding/schema | HTTP representation bytes |
| Khả năng sống qua restart pod | Không | Có thể, tùy Redis topology/persistence/failover | Không phụ thuộc pod; tùy client/edge |
| Failure mode | Eviction, OOM/GC, process restart | Timeout, network partition, eviction, failover | CDN bypass/outage, stale serving, cache key confusion |
| Transaction với DB | Không atomic | Không atomic | Không atomic |
| Mức độ phức tạp | Nhỏ cho single-instance | Trung bình, vận hành Redis/invalidations | Header, security, variants, CDN purge |
| Phù hợp nhất | Hot reusable reads trong JVM | Hot data được nhiều pods chia sẻ | Tài nguyên/representation công khai, hợp đồng HTTP rõ |

### 3.1. “Nhanh nhất” phải tính đủ đường đi

- L1 HIT thường nhanh hơn Redis GET vì không network.
- CDN HIT có thể nhanh hơn request đi đến origin dù Redis L1 cực nhanh.
- Caffeine HIT với value lớn/mutable có thể làm heap/GC tăng p99.
- Redis HIT chịu serialization/network; có thể tốn hơn một query SQL đã tối ưu chỉ vài milliseconds trong cùng vùng.
- CDN HIT sai key/permission có thể là **sự cố bảo mật**, dù latency tuyệt vời.

Đánh giá đúng là **latency p95/p99 và correctness toàn request**, không benchmark `Map.get` so với Redis `GET` rồi áp kết luận cho mọi ứng dụng.

## 4. Khung quyết định theo thứ tự ưu tiên

Một trình tự có tính thực dụng:

1. **Correctness/security:** có được cache giá trị đó không, ai được nhìn thấy, có bước bắt buộc chạy mỗi request không?
2. **Freshness:** dữ liệu được phép cũ bao lâu; có hard source deadline hay read-after-write requirement không?
3. **Scope:** một JVM, nhiều pods, nhiều services, nhiều browser hay người dùng toàn internet?
4. **Access pattern:** một số hot keys lặp lại hay nhiều one-off queries; read/write ratio?
5. **Nguồn bị tải vì gì:** query chậm, network RTT, aggregation, N+1, CPU, connection limit?
6. **Kích thước và chi phí:** số keys, value bytes, serialization, RAM, Redis/network, CDN transfer?
7. **Invalidation:** key đơn lẻ, dependent lists/search, query generation, event durability?
8. **Failure mode:** khi Redis/CDN/L1 unavailable, nguồn có chịu nổi miss traffic?
9. **Observability:** metrics/trace đủ để kiểm chứng lợi ích?
10. **Rollout/rollback:** có thể tắt cache, đổi TTL, version key mà không làm hỏng nghiệp vụ?

Nếu bước 1/2 không đạt, **không đi thẳng đến bước chọn provider**.

### 4.1. Decision tree

```mermaid
flowchart TD
    A[Dữ liệu hoặc phép tính muốn tăng tốc] --> B{Có side effect hoặc yêu cầu kiểm tra nguồn mỗi lần?}
    B -->|Có| C[Không cache quyết định đó; tách read model nếu được]
    B -->|Không| D{HTTP representation public và shareable?}
    D -->|Có| E[Thử browser/CDN với Cache-Control và Vary đúng]
    D -->|Không| F{Đọc lặp cùng key trong một JVM?}
    F -->|Có| G[Thử Caffeine local]
    F -->|Không| H{Nhiều JVM dùng chung hot keys?}
    H -->|Có| I[Thử Redis shared]
    H -->|Không| J[Tối ưu query/source; có thể không cache]
    E --> K{Origin vẫn bị gọi nhiều và value backend reusable?}
    G --> K
    I --> K
    K -->|Có| L[Cân nhắc kết hợp các tầng có protocol]
    K -->|Không| M[Giữ phương án đơn giản nhất đáp ứng SLA]
```

Đây là **khung thảo luận**, không phải thuật toán áp cứng. Ví dụ một endpoint public có rate-limited origin vẫn có thể cần Redis phía sau CDN; một tenant-private API nhiều pods có thể dùng Redis nhưng không cho CDN lưu.

## 5. Chọn Caffeine cục bộ khi nào?

Caffeine phù hợp khi:

- Mỗi pod xử lý nhiều requests lặp lại các key nóng.
- Giá trị là snapshot/read DTO nhỏ đến vừa, dễ tính hash/equality và không cần serialize qua mạng.
- Chấp nhận cache local mỗi pod khác nhau trong TTL/invalidation window.
- Có **JVM heap budget** và giới hạn số entry/weight.
- Redis round-trip là chi phí đáng kể trên hot path.
- Dữ liệu thay đổi không quá thường hoặc có cơ chế invalidate L1.
- Muốn dùng Spring `@Cacheable` qua `CaffeineCacheManager` cho read đơn giản.

### 5.1. Ví dụ: cấu hình ngôn ngữ/nhãn ít biến động

Một service có 6 pods, mỗi pod đọc cùng 2.000 key locale/config, giá trị trung bình vài KiB và thay đổi vài lần/ngày. Caffeine có thể giảm Redis/API reads rất tốt. Nếu config phải áp ngay sau publish, cần event version/invalidation tới mọi pod; TTL một mình có thể không đủ.

### 5.2. Ví dụ Caffeine native

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ConfigKey, ConfigSnapshot> localConfig =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats()
                .build();

ConfigSnapshot snapshot = localConfig.get(
        key,
        k -> configSource.loadAuthoritative(k));
```

`ConfigKey`, `ConfigSnapshot` và `configSource` là các kiểu/biến ứng dụng minh họa.

- `Cache.get(key, loader)` có thể gộp tính toán cùng key trong **một Caffeine cache instance**.
- `expireAfterWrite` tính tuổi từ lần ghi, không tự biết config nguồn có publish mới.
- `maximumSize` giới hạn số entry theo policy, **không giới hạn byte heap tuyệt đối**.
- Các giá trị nên immutable; mutable object dùng chung reference trong JVM dễ gây data race.
- Loader cần deadline và error handling; không gọi nguồn vô thời hạn.

### 5.3. Khi không nên dùng chỉ Caffeine

- Nhiều pods cần cùng một shared snapshot và không chấp nhận lệch vài chục giây.
- Cache warmup đắt hoặc startup/autoscale liên tục làm origin quá tải.
- Working set lớn gấp nhiều lần heap budget mỗi JVM.
- Nguồn cần coordination/lease/fencing cross-pod.
- Dữ liệu cần sống qua process restart (lưu ý persistence của cache không phải yêu cầu mặc định).
- Cross-service reuse có lợi lớn và serialization/Redis đủ rẻ.

**Caffeine không có replication giữa các JVM theo mặc định.** Hai cache cùng tên ở Pod A và Pod B vẫn là hai objects khác nhau.

## 6. Lợi ích và chi phí của Caffeine khi chạy nhiều pod

Giả sử:

```text
12 pods
mỗi pod giữ 30.000 entry
trung bình 2 KiB payload/entry
```

Payload mỗi pod xấp xỉ:

```text
30.000 × 2 KiB = 60.000 KiB ≈ 58,6 MiB
```

Payload của 12 pods xấp xỉ:

```text
12 × 58,6 MiB ≈ 703,2 MiB
```

Đây là **tính toán minh họa**, chưa kể Java object headers, maps, key objects, metadata, string deduplication, heap fragmentation và GC headroom. Nếu actual object graph gấp 3 lần payload estimate, con số RAM khác rất nhiều.

### 6.1. Cân nhắc autoscaling

Khi tăng pod từ 12 lên 36:

- Tổng dung lượng L1 có thể tăng theo số pod.
- Pod mới có cache lạnh, tạo MISS tới Redis/DB.
- Cùng hot set được nạp lặp trên nhiều JVM.
- Per-pod hit rate có thể giảm trong lúc warmup.
- Redis shared L2 có thể hấp thụ nhiều load, nhưng phải có capacity.

Cần đo **fleet hit rate theo tổng hits/lookups**, không lấy trung bình các phần trăm hit rate của từng pod khi traffic không đều.

### 6.2. Giới hạn theo trọng số

Nếu entry sizes thay đổi mạnh, cân nhắc `maximumWeight` và `weigher` thay vì chỉ `maximumSize`. Nhưng weigher chỉ là **ước lượng weight do bạn khai báo**, không tự đo retained heap. Nếu value mutable sau put, weight có thể không được cập nhật đúng.

Caffeine eviction cũng không phải một chính sách FIFO thuần; không viết test giả định entry đầu tiên được thêm chắc chắn bị đẩy ra đầu tiên.

## 7. Chọn Redis shared khi nào?

Redis phù hợp khi:

- Nhiều JVM/services cùng đọc hot data và muốn dùng **một shared cache**.
- Working set lớn hoặc duplicate L1 quá tốn RAM.
- Cần cache identity/read models theo namespace chung.
- Cần TTL/eviction/atomic operations ở backend dùng chung.
- Muốn giảm calls tới database/API có latency cao hoặc rate limit.
- Cần phối hợp invalidation giữa các pods hoặc đóng vai trò L2 cho Caffeine.

### 7.1. Ví dụ: product detail của 20 pods

```text
20 pod cùng đọc product t1/SKU-123.
Nếu không L2:
  mỗi pod có thể MISS riêng tới database.

Nếu có Redis L2:
  local L1 MISS -> Redis HIT -> không cần database.
```

Redis có thể là tầng chia sẻ hiệu quả cho cold pods, nhưng:

- Redis GET có network/serialization cost.
- Redis vẫn có MISS và failure.
- Một Pod A cập nhật Redis **không tự evict** Caffeine Pod B.
- Redis có `maxmemory` và eviction/failover; không coi cache PUT là durable transaction với database.

### 7.2. Key và serialization

```text
catalog:prod:product:detail:k3:tenant-t1:SKU-123
```

Giải thích:

- `catalog:prod`: ứng dụng/môi trường.
- `product:detail`: domain và projection.
- `k3`: phiên bản key schema.
- `tenant-t1:SKU-123`: logical identity.

Giá trị nên chứa DTO immutable và metadata:

```json
{
  "schemaVersion": 3,
  "tenantId": "t1",
  "sku": "SKU-123",
  "sourceVersion": 42,
  "validUntil": "2026-12-05T03:05:00Z",
  "payload": {
    "title": "Bàn phím cơ",
    "priceMinor": 1090000,
    "currency": "VND"
  }
}
```

`validUntil` cần được diễn giải bằng clock/độ tin cậy thời gian và business SLA của nguồn, không chỉ tin timestamp tùy ý từ client.

### 7.3. Redis là cache chứ không mặc nhiên nguồn truth

Nếu dữ liệu có thể mất khi Redis eviction/outage, backend phải **khôi phục được từ nguồn**. Những thứ như balance, quota với giao dịch tài chính hoặc quyết định phân quyền có tính nhất quán mạnh không nên mặc định chuyển Redis cache thành authority mà không có thiết kế transaction riêng.

Nếu Redis **thật sự là state store** của hệ thống, đó là bài toán durability/consistency khác; không còn chỉ là “thêm cache để tăng tốc”.

## 8. Redis có những failure mode không giống Caffeine

Một Redis outage có thể gây:

- TCP timeout/connect storm.
- Mọi request HIT trước đó chuyển thành origin load.
- Nhiều pod retry đồng thời làm nguồn quá tải.
- Dữ liệu cache bị evict theo `maxmemory-policy`.
- Failover/replication lag, key control/version bị mất hoặc lệch.
- Serialization/schema mismatch khi rolling deployment.
- High-cardinality query keys làm memory eviction của hot identity entries.

### 8.1. Phân biệt MISS với ERROR

```text
HIT:
    key có value hợp lệ

MISS:
    key không tồn tại/hết hạn

STALE:
    key có value nhưng không đạt sourceVersion/deadline

ERROR:
    Redis timeout, network fail, corrupt payload, decode error
```

Không biến Redis timeout thành `NOT_FOUND` hoặc cache một empty list như kết quả truy vấn hợp lệ. Khi fail open, phải có **origin limiter**, timeout, circuit breaker và metrics; tránh để outage Redis khuếch đại số request lên database.

### 8.2. Không xử lý mọi lỗi cache bằng cùng một chính sách

- Catalog public có thể fallback nguồn nếu budget cho phép.
- Data thật sự nhạy cảm có thể fail closed nếu không kiểm tra được source/permission.
- Query kết quả lớn có thể trả lỗi thay vì tạo 10.000 đồng thời source loads.
- Stale fallback chỉ hợp lệ nếu **freshness SLA cho phép** và tuyệt đối không bỏ qua authorization.

### 8.3. Phân tách cache data và control state

Query generation, source watermark hoặc fencing counter có thể quyết định **key nào được xem là mới nhất**. Nếu Redis eviction làm mất control state và counter quay về 0, các keys cũ có thể được dùng lại.

Control state cần **durable/monotonic recovery** hoặc xử lý “unknown ⇒ bypass/rebuild”, không nên coi như một entry cache bình thường có thể mất mà không ảnh hưởng correctness.

## 9. Chọn browser/CDN HTTP caching khi nào?

HTTP caching hữu ích khi representation được phục vụ nhiều lần qua HTTP và có quy tắc chia sẻ rõ. Hai nhóm phổ biến:

**Tài nguyên công khai/bất biến:**

- JS/CSS/ảnh có filename chứa content hash.
- Public docs, tài liệu tĩnh.
- Product images với URL versioned.

**Representation public, có thể cũ một khoảng:**

- Danh mục public, bài viết công khai.
- Public API cho cùng query/locale.
- Tài nguyên lớn có `ETag` và validator rẻ.

### 9.1. Cache-Control quyết định storage và reuse

| Header | Ý nghĩa cốt lõi |
| --- | --- |
| `Cache-Control: public, max-age=300` | Cho phép shared caching khi điều kiện khác hợp lệ; fresh trong khoảng tương ứng |
| `Cache-Control: private, max-age=30` | Browser/private cache có thể lưu; shared cache không được lưu |
| `Cache-Control: no-cache` | Có thể lưu nhưng **phải revalidate trước khi reuse** |
| `Cache-Control: no-store` | HTTP caches không được lưu response/request liên quan theo semantics |
| `Cache-Control: public, max-age=60, s-maxage=600` | Browser và shared cache có thể có freshness lifetime khác nhau |
| `ETag`/`Last-Modified` | Validators hỗ trợ conditional GET/304, không tự đảm bảo origin query rẻ |
| `Vary: Accept-Language` | Cache phải phân biệt representation theo header đó |

**Đặc biệt:** `no-cache` không phải “không được lưu” — muốn cấm lưu dùng `no-store`. `private` không đồng nghĩa dữ liệu được mã hóa hoặc không giữ trên thiết bị; `public` không phải quyền truy cập công khai về nghiệp vụ.

### 9.2. HTTP cache của private response

Một API `GET /me/profile` có thể cho browser lưu riêng nếu policy cho phép và stale window ngắn; dùng `private`. Nếu trả token, financial detail hoặc dữ liệu nhạy cảm cần tránh lưu trên thiết bị, chọn `no-store` theo policy.

**Không bật shared CDN cache cho user-specific response chỉ vì tỷ lệ hit dự kiến cao.** Authentication/authorization phải được tôn trọng kể cả khi shared cache HIT, và CDN key/`Vary` phải bao đủ mọi biến ảnh hưởng response. Nếu không chứng minh được isolation, không dùng `public`.

### 9.3. HTTP cache không giống API method cache

`@Cacheable` với Redis/Caffeine không tự gửi `Cache-Control` cho client, và `Cache-Control: no-store` không tự xóa entry server-side.

Nếu muốn HTTP và server cache phối hợp, phải thiết kế hai policy rõ:

- HTTP response headers/ETag/CDN rules.
- Server-side key/TTL/invalidation/version.

Không coi hai cấu hình là một hệ thống tự đồng bộ.

## 10. HTTP revalidation: giảm bytes không nhất thiết giảm database calls

Ví dụ:

```http
HTTP/1.1 200 OK
Cache-Control: public, no-cache
ETag: "catalog-v42"

{"category":"keyboards","revision":42}
```

Lần sau browser/CDN có thể gửi:

```http
GET /catalog/keyboards HTTP/1.1
If-None-Match: "catalog-v42"
```

Nếu representation không đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v42"
```

`304` không mang representation body. Cache có thể tái sử dụng stored body sau khi validation thành công.

**Nhưng request vẫn có thể tới origin**. Nếu Spring phải query DB 200 ms và dựng toàn bộ JSON để tính ETag, 304 chủ yếu giảm network bytes, không nhất thiết giảm origin CPU/DB QPS.

### 10.1. Khi HTTP cache thắng Redis ở phạm vi khác

Với asset `app.7a31.js`, nếu browser HIT thì không phát request xuống CDN/Spring — Redis server-side không giúp được phần network này. Nếu CDN HIT thì request không tới Spring, nên các metrics Caffeine/Redis có thể giảm volume dù hit rate theo request tới app vẫn cao.

### 10.2. Các vấn đề riêng của CDN

- Cache key theo path/query/headers/cookies.
- `Vary` và locale/content encoding.
- `Authorization`/`Set-Cookie` và CDN bypass/override.
- Purge API/tag-based invalidation.
- Stale-while-revalidate/stale-if-error nếu policy cho phép.
- Different PoPs, edge replication và delay.
- 401/403/404/redirect responses cũng cần policy đúng.
- Header cuối trên wire có thể bị security filter hoặc proxy sửa.

**Đừng đo CDN bằng một unit test controller rồi kết luận edge an toàn.** Kiểm tra qua route thật trên staging và hai tài khoản test khác nhau khi có authentication.

## 11. Phân loại tình huống nghiệp vụ trước khi phối hợp tầng

Một số tình huống minh họa:

| Tình huống | Phương án nên thử | Điều kiện quyết định |
| --- | --- | --- |
| JS/CSS có hash trong URL | Browser + CDN, TTL dài | Asset bất biến tại URL |
| Ảnh sản phẩm public versioned | CDN/browser | Purge hoặc URL mới khi ảnh đổi |
| Public catalog API, QPS cao | CDN + Redis hoặc Caffeine khi cần | Same representation, TTL/key/ETag rõ |
| Product detail theo tenant, nhiều pods | Redis L2, có thể Caffeine L1 | Scope tenant đúng, invalidation cross-pod |
| Config/feature dictionary theo app, thay đổi hiếm | Caffeine local | Có version/invalidation khi publish |
| Danh sách search filters tùy ý, rất ít repeat | Tối ưu query/index trước | Cache query cardinality quá cao |
| Top-N phổ biến, aggregate đắt | Redis shared hoặc pre-aggregation | Reuse cao, freshness cho phép |
| Profile riêng một người | HTTP `private` hoặc `no-store`; server cache scoped nếu cần | Không public CDN, auth mỗi request |
| OTP/token/refresh secret | HTTP `no-store`; tránh cache read model nhạy cảm không cần thiết | Không lưu bí mật ở HTTP |
| Giá/tồn kho trên trang catalog | TTL ngắn + invalidate, có thể nhiều tầng | Cho phép stale theo browse SLA |
| Giá/tồn kho tại checkout | Read authoritative/transaction; không trust browse cache | Quyết định ghi phải đúng |
| Quyết định permission thu hồi tức thì | Authoritative check hoặc giao thức revocation mạnh | Không skip auth trên cache HIT |
| Rate limit counter đồng thời toàn fleet | Atomic shared state/Redis algorithm chuyên biệt | Không nhầm với ordinary stale data cache |
| Báo cáo chạy định kỳ, read nhiều | Materialized view + cache nếu cần | Generation, data epoch, serving contract |

Các phương án trên là **ứng viên** để đo, không phải “mặc định áp dụng” mà không xem hệ thống thực.

## 12. Khi nào chỉ một tầng là đủ?

### 12.1. Chỉ Caffeine

Phù hợp khi một service với dữ liệu nhỏ, hot keys lặp mạnh trong từng pod, chấp nhận mất cache khi restart, không cần chia sẻ cross-pod ngay.

Ưu điểm: dễ cài đặt, không thêm dependency network. Rủi ro: stale giữa pods và RAM nhân theo số pod.

### 12.2. Chỉ Redis

Phù hợp khi nhiều pods cùng chia sẻ hot set và L1 local thêm ít lợi ích hoặc quá tốn heap. Ví dụ cache DTO 10.000 products được truy cập trên 20 pods, Redis RTT nhỏ so với DB query.

Ưu điểm: một shared copy, dễ thống nhất invalidation ở backend. Rủi ro: Redis thành dependency nóng và single point of load/failure nếu không có thiết kế resilience.

### 12.3. Chỉ HTTP

Phù hợp cho static files/public content mà CDN/browser HIT đã loại bỏ gần hết request về origin. Không cần đưa mọi static asset vào Redis/Caffeine nữa.

Rủi ro: phiên bản URL, HTML entry point, purge, security/`Vary` sai.

### 12.4. Không cache

Phù hợp khi:

- Query đã tối ưu và rẻ.
- Key một lần dùng, hit gần 0.
- Payload nhạy cảm/khó chia sẻ.
- Freshness yêu cầu mạnh hơn hệ thống invalidation có thể chứng minh.
- Cache complexity > lợi ích.

**Không cache cũng là một quyết định thiết kế hợp lệ.**

## 13. Khi nào phối hợp nhiều tầng?

Phối hợp hợp lý khi **mỗi tầng giải quyết một chi phí khác nhau**:

```text
Browser/edge:
  tránh request tới vùng origin

Caffeine L1:
  tránh network tới Redis cho hot per-pod reads

Redis L2:
  tránh gọi database cho shared hot set/cold pods

Optimized database query:
  đảm bảo cache MISS vẫn đủ nhanh và đúng
```

Một đường đọc đa tầng:

```mermaid
flowchart TD
    A[HTTP request] --> B{Browser/CDN fresh HIT?}
    B -->|Có| Z[Phục vụ representation theo cache policy]
    B -->|Không| C[Spring authorization / request rules]
    C --> D{Caffeine L1 hợp lệ?}
    D -->|Có| R[Immutable snapshot]
    D -->|Không| E{Redis L2 hợp lệ?}
    E -->|Có| F[Populate L1 với remaining TTL]
    F --> R
    E -->|Không| G[Single-flight + global origin limiter]
    G --> H[(Authoritative source)]
    H --> I[Validate version/deadline/identity]
    I --> J[Conditional publish L2, sau đó L1]
    J --> R
    R --> K[Per-request mapping + HTTP headers]
    K --> Z
```

Sơ đồ là **mô hình mục tiêu**. Có cache hay không không được thay thế các kiểm tra bảo mật bắt buộc.

### 13.1. Không chọn đa tầng chỉ để “cho đủ công nghệ”

Một cấu hình ba tầng có thể khiến:

- Hard freshness khó kiểm soát.
- Invalidation fan-out nhiều nơi.
- L1 stale che L2 đã mới.
- TTL source bị kéo dài khi copy qua tầng khác.
- Sự cố Redis khiến toàn bộ pods đổ tải vào DB.
- Stats phân mảnh, khó biết tầng nào có giá trị.

Nếu HTTP CDN đã đạt 98% hit và backend QPS nhỏ, thêm Redis L2/Caffeine L1 có thể không đáng chi phí và complexity.

## 14. Chú ý CompositeCacheManager không tự là multi-level cache

Spring có `CompositeCacheManager`, nhưng chức năng cơ bản của nó là **tìm một Spring Cache theo tên từ các CacheManagers**, không tự động:

```text
cache.get(key):
  try L1
  if MISS try L2
  if MISS load origin
  put L2 + L1
  return value
```

Nếu manager đầu tự tạo mọi cache names động, composite có thể luôn chọn manager đầu và Redis manager sau không được dùng cho cùng cache name.

Để làm L1→L2 đúng nghĩa, cần:

- Cache adapter implement `get`/`put`/`evict`/`clear` cùng hợp đồng; hoặc
- Một domain read service sở hữu cache-aside protocol; hoặc
- Một multi-tier provider đã được thử/đánh giá đúng semantics.

Phải định nghĩa rõ **read order**, TTL, key encoding, negative caching, consistency, fallback, metrics, invalidation propagation và behavior khi Redis unavailable. Ghép hai annotation trên cùng method không tự tạo được giao thức này.

## 15. Chọn key theo danh tính và phạm vi, không theo provider

Một cache entry phải trả lời cùng logical identity dù lưu ở Caffeine, Redis hay HTTP (nếu representation thật sự shareable).

### 15.1. Identity key

```text
productDetail:
  tenantId + sku + projectionVersion

  nếu product view phụ thuộc locale/currency:
  tenantId + sku + locale + currency + visibilityScope
```

### 15.2. Query result key

```text
productSearch:
  tenantId
  + canonical filters
  + sort fields/directions
  + page/size/cursor
  + locale/currency/visibility scope
  + querySchemaVersion
  + indexRevision/generation
```

### 15.3. HTTP cache key

```text
HTTP representation:
  method + URL + selected request headers
  + Vary matching + CDN-specific cache key policy
```

Một URL có thể trả HTML tiếng Việt và tiếng Anh theo `Accept-Language`; nếu cache không xét `Vary: Accept-Language` hoặc URL version, user có thể nhận sai ngôn ngữ.

### 15.4. Nguyên tắc canonical key

- Không dùng raw access token/email làm key.
- Không lấy user ID thừa nếu value thực sự public theo tenant; nhưng không bỏ authorization.
- Chuẩn hóa bộ lọc kiểu tập không thứ tự, giữ nguyên thứ tự sort priorities.
- Phân biệt absent/default/null khi semantics khác.
- Không nối delimiter tự do tạo collision.
- Dùng schema version để rollout/rollback serializer.
- Tách environment và tenant namespace.
- Dùng cùng key contract cho read/write/invalidate.

**Cache key đúng là yêu cầu bảo mật**, không chỉ yêu cầu hit rate.

## 16. TTL và hard freshness khi phối hợp nhiều tầng

Một sai lầm tinh vi:

```text
T0:    Database trả Product v41, validUntil=T0+120s.
T+70:  Redis L2 vẫn giữ v41.
T+80:  Caffeine Pod B đọc Redis v41 và ghi L1 với TTL=120s.
T+120: Theo nguồn, v41 hết hạn.
T+200: L1 vẫn có thể trả v41 nếu không kiểm tra deadline.
```

**TTL của tầng nhận không được cấp lại toàn bộ như dữ liệu mới.**

### 16.1. Quy tắc remaining TTL

```text
remaining = max(0, sourceValidUntil - now)

redisTtl = min(redisConfiguredMaxTtl, remaining)

l1Ttl = min(l1ConfiguredMaxTtl, remaining)
```

Trong ứng dụng, cần xử lý:

- Đơn vị/clock rõ ràng; không trừ `System.nanoTime()` với Unix epoch.
- Clock skew giữa services/Redis/edge.
- Validation metadata khi read, không chỉ khi write.
- `sourceVersion` và `validUntil` phù hợp dữ liệu thật.
- Không populate entry đã quá hạn.
- Source có thể đổi trước deadline → phải có invalidation nếu freshness SLA cần.

### 16.2. TTL tổng không chỉ là min TTL

Nếu Redis giữ data gần hết TTL rồi L1 được cấp TTL mới, tổng tuổi source có thể vượt policy. Tương tự CDN lấy từ server cache cũ rồi đặt `s-maxage` dài cho response có thể kéo dài stale tới người dùng.

Vì thế toàn hệ thống cần **source freshness budget** và remaining lifetime/ETag/purge strategy, không chỉ chọn `L1 TTL=60s, L2 TTL=120s, CDN=300s` theo trực giác.

### 16.3. ExpireAfterAccess rủi ro cho dữ liệu nóng

`expireAfterAccess` có thể kéo dài thời gian một hot key nằm trong cache khi có truy cập liên tục. Với giá/permission cần hard freshness, không nên dùng access TTL làm bảo đảm duy nhất; kết hợp source deadline/invalidation hoặc write TTL phù hợp.

## 17. Chọn invalidation theo chủ thể thay đổi dữ liệu

Một luồng ghi có thể ảnh hưởng:

```text
ProductDetail[tenant+SKU]
CategoryList[tenant+category+page]
SearchResult[tenant+filters+sort+page]
Ranking[tenant+category]
CDN [/catalog/products/SKU]
Caffeine L1 từng pod
Redis L2
```

`@CacheEvict` trên một bean chạy ở Pod A chỉ tác động tới CacheManager được chọn, **không tự purge tất cả các tầng trên**.

### 17.1. Ghi sau commit

Với source DB:

```text
1. Authorize write và validate nghiệp vụ.
2. Trong DB transaction:
       update Product v42
       insert outbox ProductChanged(v42)
       COMMIT
3. Dispatcher/consumer:
       invalidate Redis detail/query
       propagate invalidation tới Caffeine pods
       purge CDN keys/tags nếu response public phụ thuộc
4. Readers:
       check sourceVersion/generation/deadline
```

Outbox và consumer retry/idempotency là lựa chọn khi cần tránh mất event qua process crash. Một `@TransactionalEventListener(AFTER_COMMIT)` trong một process không tự durable như transactional outbox.

### 17.2. Không coi DB + cache là một transaction

`@Transactional` cùng `@CachePut` **không mặc định tạo atomic transaction giữa database và Caffeine/Redis**.

Các failure windows:

- Cache PUT trước commit rồi DB rollback.
- DB commit rồi process crash trước cache evict.
- DB commit rồi Redis SET timeout.
- Pod A evict L1 nhưng Pod B còn snapshot cũ.
- CDN purge diễn ra chậm tại một số PoPs.
- Loader cũ hoàn tất muộn và đưa value cũ trở lại cache.

`TransactionAwareCacheManagerProxy` có thể hoãn một số operations tới after-commit khi transaction synchronization phù hợp, nhưng vẫn có crash/failure window và không tự lan các thao tác tới toàn hệ thống.

## 18. SourceVersion, generation và stale refill

Một race thường xảy ra:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Database
    participant B as Writer B
    participant C as Shared cache
    A->>DB: Read v41
    DB-->>A: Snapshot v41
    Note over A: A xử lý chậm
    B->>DB: Commit Product v42
    B->>C: Invalidate/put v42
    A->>C: Đến muộn, put v41
    Note over C: Nếu unconditional put, cache có thể trở lại v41
```

`@CachePut`, Redis `SET` hoặc Caffeine `put` thông thường không tự ngăn **version regression**.

### 18.1. Phương án khi monotonic version là yêu cầu

- Với Caffeine, dùng atomic compute trên entry và so `sourceVersion` thích hợp.
- Với Redis, dùng script/conditional write có kiểm tra version, metadata và TTL nguyên tử trong phạm vi Redis key/slot liên quan.
- Với cache key versioned/generation, loader chỉ publish vào generation đã đọc; reader generation mới không dùng key cũ.
- Khi cache entry bị xóa/evict, không thể dựa hoàn toàn vào version nằm **chỉ trong entry đã mất**; cần watermark/tombstone/generation đáng tin nếu cần chặn stale resurrection.
- Với yêu cầu consistency mạnh, có thể buộc critical read đi nguồn/transaction barrier thay vì tin cache.

### 18.2. Query cache còn khó hơn entity cache

Một query page không chỉ có values của các Product. Nó còn có **membership, ordering, totalCount, facets**. Product v42 mới nhất không có nghĩa page IDs r18 còn đúng nếu giá/category làm item ra khỏi filter.

Có thể dùng query group generation/index revision hoặc TTL ngắn với SLA eventual consistency. Đừng chỉ evict detail rồi nghĩ các query results đã mới.

### 18.3. Idempotent invalidation

Event có thể giao lại nhiều lần hoặc ngoài thứ tự. Consumer cần:

- Kiểm tra event ID/sourceVersion/monotonic revision.
- Không giảm watermark khi nhận sự kiện cũ.
- Tránh tăng query generation liên tục vì duplicate event không cần thiết.
- Theo dõi retry, lag, dead letters, reconciliation.
- Không coi một pub/sub event không durable là bảo đảm phát tới tất cả pod nếu hệ thống có thể disconnect.

## 19. Cache stampede và nguồn khi miss đồng loạt

Một hot key vừa expire:

```text
Pod A: 100 requests miss
Pod B: 100 requests miss
Pod C: 100 requests miss
Redis: key cũng vừa expire
=> nguồn có thể nhận rất nhiều loads trùng.
```

### 19.1. Một JVM

Caffeine `Cache.get(key, mappingFunction)` và Spring `@Cacheable(sync=true)` (với provider hỗ trợ) có thể gộp lời nạp cùng key trong **một cache object/JVM**.

### 19.2. Nhiều JVM

Để giảm duplicate loads cross-pod, có thể dùng:

- Per-key distributed coordination/lease có timeout và fencing khi cần.
- Double-check Redis sau khi giành quyền load.
- Leader load, followers wait bounded hoặc fallback theo freshness.
- Ttl jitter/refresh-ahead trong ngân sách source deadline.
- Redis L2 shared để giảm nguồn khi Pod mới L1 cold.

**Cẩn thận:** Distributed lock/lease không đảm bảo nguồn mới nhất nếu stale loader giữ lock hết hạn rồi vẫn publish muộn. Với correctness cao cần version/fencing.

### 19.3. Nhiều key khác nhau

Per-key single-flight không giảm 10.000 source queries cho 10.000 key khác nhau. Phải có:

- Global concurrency limiter tới nguồn.
- Per-tenant fairness/rate limits.
- Timeout/deadline, bounded queue, rejection/backpressure.
- Circuit breaker khi nguồn bị lỗi.
- Query admission: không cache arbitrary one-off filters.
- Optimized SQL/index để MISS path đủ nhanh.

**Mục tiêu resilience:** khi cache unavailable, hệ thống phải degrade có kiểm soát, không khiến database hoặc API nguồn sập theo.

## 20. Negative cache và lỗi nguồn: chọn chính sách theo nghiệp vụ

Một lookup có thể có:

```text
FOUND -> value
NOT_FOUND -> nguồn xác nhận không tồn tại
FORBIDDEN -> caller không có quyền
TIMEOUT -> nguồn không xác nhận được
STALE -> có snapshot nhưng đã vượt deadline
```

Không gom các trường hợp này thành `null`.

### 20.1. NOT_FOUND có thể cache khi nào?

Một product chưa tồn tại có thể bị request lặp hàng nghìn lần. Negative caching giúp giảm tải nguồn nếu:

- Phạm vi tenant/SKU rõ.
- Nguồn xác nhận NOT_FOUND.
- TTL ngắn hơn FOUND khi sản phẩm có thể được tạo sớm.
- CREATE/RESTORE gửi invalidation cho negative key.
- Permission denied không bị ghi thành NOT_FOUND chung cho mọi user ngoài chủ đích nghiệp vụ.

### 20.2. Chọn tầng cho negative cache

- Caffeine local: đơn giản và rẻ nếu cùng pod lặp invalid IDs.
- Redis: hữu ích nếu nhiều pods gặp cùng invalid IDs.
- HTTP 404: có thể cache theo quy tắc HTTP khi response phù hợp; cần TTL/permission/CREATE invalidation.
- Với lỗi timeout/503: không tạo negative marker mặc định; chọn error/fallback theo SLA.

### 20.3. Security khi cache error

Nếu authorization service không khả dụng, đừng vì thấy data cache HIT mà bỏ qua kiểm tra quyền. Critical use case nên fail safe hoặc áp một authorization caching protocol có TTL/revocation riêng được phê duyệt.

## 21. Cấu hình Spring Boot dùng Caffeine cục bộ

Ví dụ Gradle (Spring Boot dependency management đã được thiết lập):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.ben-manes.caffeine:caffeine")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

Bật caching:

```java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {
}
```

Một cấu hình qua Spring Boot properties:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - publicProductDetail
      - localeDictionary
    caffeine:
      spec: maximumSize=20000,expireAfterWrite=2m,recordStats
```

**Điều kiện:** các cấu hình trên dựa vào Spring Boot auto-configuration khi phù hợp. Nếu ứng dụng đã tự khai báo bean `CacheManager`, Boot có thể không tạo manager mới theo properties như kỳ vọng.

### 21.1. CaffeineCacheManager Java config

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;

@Bean
CacheManager localCacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager(
                    "publicProductDetail", "localeDictionary");

    manager.setAllowNullValues(false);
    manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats());

    return manager;
}
```

Đây là **một policy chung** cho hai cache names. Nếu mỗi cache cần TTL/size khác, dùng `registerCustomCache` khi phiên bản Spring hỗ trợ, hoặc tạo cache managers/adapters tương ứng.

### 21.2. Không cache void hoặc object không phù hợp

`@CachePut` dùng **method result** để put. Nếu method update trả `boolean`/`void` nhưng cache detail kỳ vọng `ProductView`, dễ ghi sai value type. Nếu không có authoritative snapshot sau update, thường dùng `@CacheEvict` và reload; với consistency mạnh cần after-commit/version protocol.

## 22. Spring RedisCacheManager: shared cache với TTL rõ

Ví dụ cấu hình khái niệm với Spring Data Redis:

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.cache.CacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Bean
CacheManager sharedRedisCacheManager(
        RedisConnectionFactory factory) {

    RedisCacheConfiguration base =
            RedisCacheConfiguration.defaultCacheConfig()
                    .disableCachingNullValues()
                    .entryTtl(Duration.ofMinutes(3));

    RedisCacheConfiguration catalog =
            base.entryTtl(Duration.ofSeconds(30));

    return RedisCacheManager.builder(factory)
            .cacheDefaults(base)
            .withInitialCacheConfigurations(
                    Map.of("publicCatalogList", catalog))
            .build();
}
```

Ví dụ giả định Spring Data Redis dependency, connection factory, codecs/serializers và key-prefix policy đã được cấu hình phù hợp. `RedisCacheConfiguration.defaultCacheConfig()` có những mặc định serializer/key prefix tùy phiên bản; trước production phải **chỉ định/kiểm thử serialization, TTL và namespace** theo hệ thống.

### 22.1. Phân biệt nhiều CacheManager trong Spring

Nếu cùng ứng dụng có `localCacheManager` và `sharedRedisCacheManager`, việc chọn manager cho một annotation phải rõ.

```java
@Cacheable(
    cacheManager = "localCacheManager",
    cacheNames = "localeDictionary",
    key = "#p0"
)
public DictionaryView getDictionary(String locale) {
    return source.loadDictionary(locale);
}

@Cacheable(
    cacheManager = "sharedRedisCacheManager",
    cacheNames = "publicCatalogList",
    key = "#p0"
)
public CatalogListView getCatalog(String category) {
    return source.loadPublicCatalog(category);
}
```

Hai methods dùng **hai cache managers độc lập cho hai loại dữ liệu**, không có nghĩa một method tự tra L1 rồi L2.

Khi nhiều managers tồn tại, nếu annotation không chỉ định manager, cần cấu hình default selection (`@Primary`, `CachingConfigurer` hoặc cache resolver) phù hợp; đừng để chọn nhầm Redis/cục bộ dẫn tới stale/key mismatch.

### 22.2. Redis TTL không đủ nếu snapshot cũ được ghi lại

Nếu `getCatalog` đọc một source replica đã lag, Redis có thể cache value cũ với TTL mới. Cần sourceVersion/hard deadline, không trông chờ `entryTtl` một mình chứng minh freshness.

## 23. Spring MVC HTTP Cache-Control cho các đường public/private

Ví dụ endpoint public:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PublicCatalogController {
    private final PublicCatalogService service;

    public PublicCatalogController(PublicCatalogService service) {
        this.service = service;
    }

    @GetMapping("/public/catalog")
    public ResponseEntity<CatalogView> getCatalog() {
        CatalogView view = service.publicCatalog();

        return ResponseEntity.ok()
                .cacheControl(
                        CacheControl.maxAge(
                                Duration.ofSeconds(60))
                                .cachePublic())
                .body(view);
    }
}
```

`PublicCatalogService` và `CatalogView` là application types. Response có ý định tương đương:

```http
Cache-Control: max-age=60, public
```

Chỉ dùng khi representation **thật sự giống nhau cho các callers được phép dùng chung cached response**. Nếu phụ thuộc locale/currency, cần `Vary` hoặc URL/query-based key chuẩn; nếu phụ thuộc user/permission, phải thiết kế security trước.

### 23.1. Endpoint nhạy cảm

```java
@GetMapping("/me/billing")
public ResponseEntity<BillingView> getBilling(
        java.security.Principal principal) {

    BillingView view = billingService.loadFor(
            principal.getName());

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(view);
}
```

`no-store` yêu cầu HTTP caches không lưu response; **không tự xóa Caffeine/Redis** nếu tầng ứng dụng đã lưu dữ liệu. Controller vẫn cần authorization thật.

### 23.2. ETag cho public representation

```http
Cache-Control: public, no-cache
ETag: "catalog-index-r42"
```

Browser/CDN có thể lưu body nhưng phải validate khi reuse. Nếu unchanged, origin có thể trả `304 Not Modified`. Cần bảo đảm ETag phản ánh **đúng representation**, gồm locale/price/index revision khi ảnh hưởng body.

Đừng dùng shallow ETag rồi cho rằng tự động tránh truy vấn DB: server có thể vẫn phải build body trước khi hash.

## 24. Cache adapter đa tầng: mô hình implement rõ ràng

Một interface tại query boundary:

```java
public interface ProductSnapshotQuery {
    ProductSnapshot get(String tenantId, String sku);
}
```

Trong đó:

```java
public record ProductSnapshot(
        String tenantId,
        String sku,
        String title,
        long priceMinor,
        long sourceVersion,
        long validUntilEpochMillis
) {}
```

Với nhiều tầng, dùng adapter rõ:

```text
get(tenantId, sku):
    key = canonicalProductKey(tenantId, sku)

    l1 = caffeine.getIfPresent(key)
    if freshAndAuthorizedForScope(l1, key):
        metric("L1_HIT")
        return l1.snapshot

    l2 = redis.get(key)
    if freshAndValid(l2, key):
        metric("L2_HIT")
        cacheL1(key, l2, remainingSourceTTL(l2))
        return l2.snapshot

    metric("ORIGIN_LOAD")
    return singleFlightWithOriginBudget(key, () -> {
        result = source.readAuthoritative(key)
        validateIdentityVersionAndDeadline(result)
        publishL2Conditionally(key, result)
        publishL1Conditionally(key, result)
        return result.snapshot
    })
```

**Đây là pseudocode**, không phải API Spring/Caffeine/Redis có sẵn các method như `freshAndAuthorizedForScope`. Nó chỉ mô tả **hợp đồng ứng dụng phải tự triển khai và kiểm thử**.

### 24.1. Vì sao phải kiểm tra identity của value?

Nếu serializer, query key hoặc tenant scope bị sai, Redis có thể trả một payload có tenant khác. Adapter nên kiểm tra consistency:

```text
requested.tenantId == value.tenantId
requested.sku      == value.sku
value.schemaVersion supported
value.validUntil   >= now
value.sourceVersion acceptable
```

Không được coi cache HIT là bằng chứng data hợp lệ. Với đường private, authorization nên chạy ở use case trước cached read; value/key vẫn cần đúng scope.

### 24.2. Khi một tầng lỗi

- Caffeine MISS bình thường → thử Redis.
- Redis MISS bình thường → thử nguồn.
- Redis ERROR → ghi telemetry/circuit breaker, fallback nguồn **có hạn mức** hoặc fail theo SLA.
- L1 value STALE → reject, không trả vì cache vẫn còn bytes.
- Decoder mismatch → reject + metric, có thể evict/invalidate sai schema.
- Source TIMEOUT → không cache thành NOT_FOUND.
- Source load v41 hoàn tất muộn sau v42 → conditional publish hoặc namespace generation, tránh stale overwrite.

### 24.3. Điều phối ở service, không tại controller

Một controller chỉ nên gọi application/query use case; tránh viết `redis.get`, `caffeine.get`, TTL và purge trực tiếp ở từng endpoint. Điều phối thuộc **cache adapter/query boundary**, còn write/invalidation thuộc **domain event/command owner**.

## 25. Authorization và side effect: cache HIT có thể bỏ qua phương thức

Một nguy cơ từ Spring Cache:

```java
@Cacheable(cacheNames = "profile", key = "#p0")
public ProfileView getProfile(String userId, Principal caller) {
    authorization.assertCanRead(caller, userId);
    auditRequiredRead(caller, userId);
    return repository.findProfile(userId);
}
```

Nếu hit theo `userId`, Spring có thể **không thực thi body**, gồm cả authorization/audit. Với key chưa có tenant/visibility đầy đủ, đây có thể là lỗ hổng.

### 25.1. Ranh giới an toàn hơn

```text
ProfileQueryUseCase.getProfile(caller, userId):
    authorization.assertCanRead(...)   // mỗi request
    auditRequiredRead(...)             // mỗi request
    return cachedSnapshotReader.read(userId) // có thể hit/skip source
```

Tách `cachedSnapshotReader` thành Spring bean riêng giúp lời gọi qua proxy rõ ràng, tránh `this.cachedMethod()` self-invocation.

Nếu snapshot user-personalized hoặc scope thay đổi theo permission, cần key và invalidation theo đúng scope; không chỉ tách bước auth rồi bỏ qua khác biệt value.

### 25.2. Cache public không miễn kiểm tra quyền nếu API yêu cầu auth

Một API có payload “giống nhau cho mọi user” nhưng bắt buộc quota/entitlement mỗi request vẫn cần thực hiện những kiểm tra đó ở nơi **không bị CDN HIT bỏ qua**, ví dụ edge authorization hoặc thiết kế response không dùng shared cache tại vị trí trước auth.

**HTTP public caching là quyết định phân phối, không phải cấp quyền đọc.**

## 26. Đánh giá chi phí: hit rate phải gắn với chi phí nguồn

Một cache có hit rate 70% chưa chắc tốt hơn query tối ưu, và cache 20% hit có thể đáng giá nếu mỗi MISS tránh một báo cáo tốn nhiều giây.

Mô hình đơn giản:

```text
Tmean = h × Thit + (1 - h) × Tmiss

OriginCallsPerSecond ≈ QPS × (1 - h)
```

Giả định một request MISS gọi nguồn một lần; nếu có L1/L2, retries, origin loader gộp hoặc prefetch, cần mô hình riêng.

### 26.1. Ví dụ cache tăng mean latency nếu HIT thấp

```text
QPS: 1000
Original optimized query: 8 ms
Redis HIT path: 2 ms
Redis MISS+source+put path: 13 ms
Measured hit rate: 15%
```

```text
Tmean_cache = 0,15 × 2 + 0,85 × 13
            = 0,3 + 11,05
            = 11,35 ms
```

Không cache: khoảng 8 ms theo giả định. Cache tăng latency trung bình, tăng Redis memory/network và vẫn phải xử lý invalidation. Đó là dấu hiệu **nên tối ưu query/không cache** thay vì cố tăng dung lượng.

### 26.2. Ví dụ cache thắng rõ khi hot key lặp

```text
QPS: 20.000
Origin query: 40 ms
Caffeine HIT: 0,2 ms
Redis HIT: 2 ms
Overall source miss: 2%
```

Nếu source miss chỉ 2%:

```text
Origin QPS ≈ 20.000 × 0,02 = 400
```

Tiết kiệm lý thuyết khoảng 19.600 source calls/s, chưa trừ prefetch/retries. Đây là workload đáng thử cache **nếu value shareable, freshness đúng và memory có ngân sách**.

### 26.3. Tính cả write amplification và memory

| Tài nguyên | Caffeine | Redis | CDN/HTTP |
| --- | --- | --- | --- |
| Memory | Mỗi pod | Shared Redis memory | Edge/browser theo provider |
| CPU | Hash, eviction, object graph, GC | Redis commands, codecs | Compression, edge rules |
| Network | Không trên local HIT | App↔Redis | Client↔edge/origin |
| Update | Evict/put từng JVM | Put/evict shared | Purge/generation/versioned URL |
| Cold-start | Pod mới L1 lạnh | Redis L2 có thể warm | Edge/browser misses |
| Telemetry | Per-pod stats | Redis/cache outcomes | HIT/MISS/BYPASS/Age/304 |
| Consistency cost | Multi-pod events | Race/TTL/version | Cache key/security/edge purge |

**Chi phí cần so bằng workload thực**, không lấy một benchmark một key làm đại diện toàn hệ thống.

## 27. Ước lượng dung lượng và kế hoạch eviction

Trước khi cache:

```text
EntryCount
AverageBytes / P95Bytes
KeyOverhead
ObjectGraphOverhead
HotSetSize
Retention/TTL
NumberOfPods
PeakWriteRate
```

### 27.1. Caffeine heap

`maximumSize` kiểm soát **số entry**, không bảo đảm RAM cố định. Với value sizes chênh lớn, thử `maximumWeight`/`weigher` và heap profiling.

Nếu pod có `-Xmx=1GiB`, không được dành toàn 1GiB cho cache: còn request allocations, HTTP buffers, ORM/JSON objects, JIT/native memory và GC headroom.

### 27.2. Redis memory

Redis có memory overhead của key/values/data structures/allocator và replication/persistence cần ngân sách; cấu hình `maxmemory`/eviction policy phải phù hợp loại data.

Nếu cache data có thể bị evict, application phải recover an toàn. Nếu Redis giữ generation/fencing state quan trọng, eviction state đó **không được làm quay về phiên bản cũ**.

### 27.3. CDN/browser size

HTTP caches có quota và eviction theo provider, không coi `max-age=86400` là bảo đảm bytes sẽ tồn tại đủ một ngày. Freshness là **thời gian được phép dùng lại**, không phải cam kết dữ liệu luôn được giữ trong cache.

## 28. Quan sát đúng từng tầng: metrics và SLO

Để biết một quyết định có hiệu quả, đo riêng:

| Nhóm | Metric gợi ý | Điều cần chứng minh |
| --- | --- | --- |
| HTTP CDN | HIT/MISS/BYPASS, `Age`, 304, bytes served | Có tránh request origin/giảm bandwidth không? |
| Caffeine L1 | hits/misses, evictions, estimatedSize, load time | Hot set có giảm Redis GET và chi phí memory? |
| Redis L2 | GET/SET latency, hit/miss/error, used memory, evictions | Có giảm DB calls, có timeout/eviction không? |
| Origin | QPS, query p95/p99, CPU/IO, connection wait | Nguồn có thật sự giảm tải không? |
| Application | API p50/p95/p99, errors, fallback | Người dùng thấy nhanh hơn và dịch vụ ổn định? |
| Correctness | stale served, version regression, invalidation lag | Có vượt freshness SLO không? |
| Security | cross-tenant/auth leak tests, DENY behavior | Có trả sai scope khi HIT không? |
| Capacity | heap/RSS/GC pause, Redis memory, CDN origin cost | Chi phí vận hành có hợp lý không? |

### 28.1. Không gộp các hit rate không cùng mẫu số

Ví dụ:

```text
L1 requests:       10.000
L1 hits:            8.000
L1 misses:          2.000

L2 requests:        2.000
L2 hits:            1.500
L2 misses:            500
```

Tỷ lệ:

```text
L1 hit rate = 8.000 / 10.000 = 80%

L2 conditional hit rate = 1.500 / 2.000 = 75%

Overall source-avoided ratio
  = (8.000 + 1.500) / 10.000
  = 95% (theo giả định mỗi L2 miss gọi origin một lần)
```

**Không cộng 80% + 75% = 155%.** L2 chỉ nhận traffic đã MISS L1. CDN/browser có thể đã loại requests trước khi đến app; phải xác định mẫu số đo ở tầng nào.

### 28.2. Fleet hit rate phải tính theo counts

Nếu Pod A có 100% HIT trên 9.000 requests, Pod B có 10% HIT trên 1.000 requests:

```text
Fleet hits = 9.000 + 100 = 9.100
Fleet requests = 10.000
Fleet hit rate = 91%
```

Không lấy trung bình (100% + 10%)/2 = 55%.

### 28.3. Không để metric cardinality tăng vô hạn

Dùng labels như `cache_name`, `tier`, `outcome`, `service`, `environment`; không gắn raw product IDs, query digest, email, user token hoặc hàng triệu tenants vào metric label.

## 29. Kiểm thử và fault injection trước khi đưa đa tầng vào production

| Kịch bản | Tiêu chí PASS |
| --- | --- |
| Caffeine đọc cùng key hai lần | HIT tránh gọi Redis/nguồn lần sau |
| Redis shared giữa hai pods | Pod B có thể dùng L2 sau L1 MISS |
| Một Pod evict L1 | Pod khác không bị giả định evict tự động |
| Tenant t1/t2 cùng SKU | Không trả chéo |
| Locale/currency khác | Representation/key đúng |
| HTTP public asset hashed | Browser/CDN HIT hợp lệ |
| HTTP private profile | CDN không lưu user-specific response |
| HTTP no-store billing | Header cuối đúng, không lưu theo HTTP cache semantics |
| `ETag`/304 revalidation | Không trả body 304, validator đúng variant |
| Authorization DENY trên hot key | Không trả cached private data |
| DB rollback | Không có snapshot chưa commit được xem hợp lệ |
| DB commit, Redis PUT fail | Fallback/retry/reconciliation phù hợp |
| Event invalidate duplicate | Idempotent, không làm revision lùi |
| Event chậm hoặc mất | TTL/hard deadline/reconciliation đảm bảo SLA |
| Loader v41 hoàn thành sau v42 | Không ghi lùi nếu invariant yêu cầu |
| CDN purge trễ | Đo stale window và có chiến lược phù hợp |
| L2 value sắp hết hạn chuyển sang L1 | Remaining TTL không reset source age |
| Redis connection timeout | ERROR riêng MISS, origin limiter hoạt động |
| 10.000 distinct key misses | Không vượt nguồn QPS/concurrency budget |
| Cùng hot key stampede | Single-flight hoạt động trong phạm vi hỗ trợ |
| Redis restart/eviction | Không reset query generation nguy hiểm |
| Caffeine cold start | Heap/DB/Redis load trong budget |
| Query cache list sau UPDATE | Membership/order/count mới đúng |
| Serializer rolling deploy | Old/new pods decode đúng hoặc fail-safe |
| Metric hits sau CDN | Không nhầm denominator ở app với client volume |

### 29.1. Test có Spring proxy

Một `@Cacheable` annotation có thể không chạy nếu:

- Chưa bật `@EnableCaching`.
- Bean được tạo bằng `new` ngoài Spring context.
- Method được gọi nội bộ qua `this.method()` trong proxy mode.
- Method không thể intercept theo proxy setup.
- Nhiều `CacheManager` bị chọn sai.

Test lấy bean từ Spring `ApplicationContext`, verify repository invocation count và cache name/key. Một unit test chỉ gọi method body không chứng minh cache interceptor hoạt động.

### 29.2. Test phân tán thật

Single JVM MockMvc/Mockito test không chứng minh:

- Pod A update Redis → Pod B L1 invalidate.
- CDN key/`Vary` đúng trên edge.
- Redis failover behavior.
- Stale loader ngoài thứ tự.
- Cold start autoscaling.

Cần staging integration test có ít nhất hai instances, Redis test topology và edge route tương đương policy thật, dùng tài khoản/dữ liệu test không nhạy cảm.

## 30. Kế hoạch rollout và giảm rủi ro

Một kế hoạch thường có:

1. **Baseline:** đo origin QPS, app p95/p99, memory, DB load và correctness failures.
2. **Chọn keyspace nhỏ:** ví dụ product detail public hoặc config dictionary.
3. **Định nghĩa TTL và source deadline:** có tài liệu ai chịu invalidation.
4. **Bật metrics:** phân biệt HIT/MISS/STALE/ERROR từng tầng.
5. **Canary 1–5% traffic/pods:** so với baseline theo cùng workload.
6. **Thử failure:** Redis timeout, pod restart, invalidation lag, source update.
7. **Đánh giá security:** cross-tenant, private data, authorization on cache HIT.
8. **Tăng dần tỷ lệ:** quan sát heap/GC, Redis network, edge HIT và source QPS.
9. **Có feature flag/bypass:** khi stale hoặc outages xảy ra có đường đọc nguồn an toàn.
10. **Rollback không làm data authority sai:** tắt cache chỉ thay performance, business vẫn đúng.

Không chuyển một lúc key schema, serializer, CDN `public` policy và Redis TTL cho toàn bộ hệ thống mà thiếu canary. Khi có lỗi, phân biệt cấu hình cache nào gây sai và giữ rollback path riêng từng tầng.

### 30.1. Những guardrails tốt

- Bounded max entries/weight và max payload size.
- Origin QPS/concurrency limiter.
- TTL theo source freshness, không chỉ theo put time.
- Version/generation metadata và conditional publish khi cần.
- Cache errors không bị nuốt im lặng.
- Alert stale served và security violation.
- Dedicated cache names per data class.
- Documented purge runbook cho CDN và Redis/L1.
- Business transaction không phụ thuộc cache là nguồn sự thật.

## 31. Những sai lầm lựa chọn thường gặp

| Sai lầm | Hậu quả | Sửa theo hướng nào |
| --- | --- | --- |
| “Caffeine nhanh nên đủ cho 20 pods” | Pod B còn bản cũ | Redis shared hoặc distributed invalidation/version |
| “Redis shared nên luôn nhanh hơn DB” | Query tối ưu rẻ hơn GET+decode; thêm network | Benchmark request thật |
| “Thêm CDN public cho mọi GET” | Có thể leak profile/token | Public only khi shareable/security đúng |
| “Private=no-store” | Browser vẫn được phép lưu private data | Dùng `no-store` khi cấm HTTP storage |
| “No-cache cấm lưu” | Dữ liệu vẫn có thể nằm trên disk | Phân biệt revalidate vs storage |
| “HTTP no-store xóa Redis” | Redis vẫn chứa value | Server cache lifecycle riêng |
| “CompositeCacheManager là L1/L2” | Không có per-key fallback/hydration | Cache adapter đa tầng |
| “Cache hit luôn đúng” | TTL còn nhưng source đã đổi | SourceVersion/deadline/invalidation |
| “L1 TTL nhỏ hơn L2 đủ an toàn” | L1 copy từ L2 cũ và kéo dài source age | Remaining hard TTL |
| “@Transactional + @CachePut nguyên tử” | DB/cache lệch khi rollback/failure | After-commit/outbox/repair |
| “Evict tại Pod A đồng bộ mọi pod” | L1 còn stale | Event/version/generation |
| “@Cacheable bọc cả authorization” | HIT skip kiểm tra quyền | Auth ngoài cached method |
| “Key chỉ có SKU” | Cross-tenant/scope leak | Canonical scoped key |
| “Cache mọi search query” | Cardinality lớn, ít hit, memory churn | Query/index optimization + selective admission |
| “TTL càng dài càng tốt” | Freshness/privacy failures | Budget theo nguồn và SLA |
| “Caffeine maximumSize là giới hạn byte” | OOM/GC | Weigher/heap profiling |
| “Redis timeout là MISS” | Retry storm, che lỗi | Phân loại ERROR và limiters |
| “Single-flight giải quyết mọi overload” | Nhiều distinct keys vẫn tải lớn | Global origin limiter |
| “Purge CDN là xóa browser cache” | Browser vẫn giữ fresh object | Versioned URL/revalidation strategy |
| “Global hit rate đủ chứng minh” | Không thấy tầng nào tốn/giúp | Per-tier metrics và correctness |
| “Chỉ cần cache, không cần index tốt” | Cold MISS làm DB đột biến | Tối ưu query miss path |
| “Không có lỗi 500 tức cache an toàn” | Stale/data leak có thể trả 200 | Semantic correctness/security tests |

## 32. Checklist quyết định theo tình huống

Trước khi bật cache, điền các câu trả lời:

1. **Value là gì?** Read DTO, HTTP representation, query page hay decision có side effect?
2. **Nguồn có thẩm quyền là đâu?** DB, event-sourced view, external API hay search index?
3. **Ai được xem?** Anonymous, tenant, role, cá nhân; authorization có được skip không?
4. **Key bao gồm đủ identity?** Tenant, locale, currency, visibility, filter/sort/page, schema?
5. **Reuse thực tế?** Hot keys hay one-off high-cardinality?
6. **Freshness SLA?** 0 giây, 5 giây, 30 giây, 5 phút? Hard deadline?
7. **Có event invalidation không?** Event có durable, idempotent, old/new state?
8. **SourceVersion/generation có cần không?** Race có chấp nhận được không?
9. **Số pods/services?** Local vs shared có ảnh hưởng memory/consistency?
10. **HTTP có phù hợp không?** Public/shareable? `Cache-Control`/`Vary`/ETag/security đúng?
11. **Server cache có phù hợp không?** Caffeine/Redis/per-result TTL/codec?
12. **Mỗi tầng có giải quyết thêm chi phí đáng kể?** Đừng thêm tầng thừa.
13. **Capacity?** Heap, Redis memory, payload bytes, CDN costs?
14. **Failure?** Redis unavailable, CDN stale, DB slow, pod restart?
15. **Origin protection?** Concurrency budget, per-key coalescing, rate limits?
16. **Observability?** L1/L2/CDN HIT/MISS/ERROR/STALE, origin QPS, p95/p99?
17. **Security tests?** Cross-account/tenant/revocation/logout?
18. **Rollout/rollback?** Can disable cache without breaking business correctness?

Một hệ thống chỉ nên thêm tầng cache khi có câu trả lời đủ tốt cho **cả hiệu năng và tính đúng đắn**.

## 33. Bài tập tình huống tổng hợp

Một công ty có **16 pods Spring Boot**, PostgreSQL là nguồn dữ liệu, Redis cluster hiện đang lưu một số lookup, Caffeine đã được thêm vào một service. API public đi qua CDN; các API có login cũng đi qua gateway.

Các yêu cầu:

```text
A. JS/CSS được build với content hash, cập nhật mỗi deploy.
B. Public catalog có 20.000 QPS, đổi giá vài phút một lần.
C. Product detail theo tenant, 16 pods đều đọc hot SKU.
D. /me/billing trả dữ liệu thanh toán riêng tư.
E. /me/profile có data ít nhạy, có thể cũ 30s nếu policy cho phép.
F. /checkout/confirm phải kiểm tra giá/tồn kho và ghi order.
G. Search nhiều filter/cursor, 90% key chỉ được đọc một lần.
H. Config dictionary 2.000 keys, cập nhật mỗi ngày.
I. Report top-sellers aggregate tốn 800ms, nhiều người đọc cùng result.
J. Quota counter dùng cho cả 16 pods và cần cập nhật đồng thời.
```

Hiện trạng lỗi:

- Pod A update giá và Redis v42, nhưng Pod B trả Caffeine v41.
- CDN lưu profile do origin trả `public, max-age=600`.
- Một kết quả search r18 được hydrate bằng identity snapshot v43 làm filter/sort sai.
- Redis timeout dẫn tới 16 pods cùng gọi DB trong một thời điểm.
- Một loader v41 hoàn tất sau khi v42 đã được publish.
- Tăng `maximumSize` khiến heap/GC p99 xấu đi.
- Chỉ số tổng “cache hit rate 91%” không nói rõ CDN, L1 hay L2.

### 33.1. Câu hỏi

1. Với A, nên chọn loại HTTP cache nào? Vì sao URL có hash giúp TTL dài?
2. Với B, chọn CDN, Redis, Caffeine hay kết hợp? Những điều kiện correctness nào phải có?
3. Với C, vì sao chỉ dùng Caffeine local có thể không đủ?
4. Với D, nên gửi HTTP `Cache-Control` gì? Vì sao `private` có thể chưa đủ?
5. Với E, khi nào `private, max-age=30` phù hợp, và phải kiểm tra logout/permission gì?
6. Với F, cache HIT có được thay việc check authoritative state và commit transaction không?
7. Với G, vì sao cache toàn search result không kinh tế? Nên thử gì trước?
8. Với H, Caffeine có lợi điểm nào so với Redis cho per-pod hot config?
9. Với I, nên cân nhắc pre-aggregation/materialized view hay Redis cache? Đo gì?
10. Với J, tại sao ordinary `@Cacheable` không phải công cụ đúng cho quota counter có atomic update?
11. Vì sao Redis v42 không tự làm Pod B Caffeine v41 biến mất?
12. Nếu L2 snapshot chỉ còn 20 giây hard TTL, L1 có thể cấp TTL mới 2 phút không?
13. Khi một product rời filter, vì sao chỉ update identity cache không sửa query page?
14. Trong race v41/v42, cần version/fencing/conditional publication như thế nào?
15. `CompositeCacheManager` có tự tạo L1→L2→DB flow không?
16. Khi Redis timeout, phân biệt MISS/ERROR và bảo vệ origin bằng gì?
17. `@Cacheable(sync=true)` giúp tới mức nào trong 16 pods?
18. Vì sao header `Cache-Control: no-store` không xóa Redis/Caffeine?
19. Tại sao `@Cacheable` bao cả quyền xem profile có thể gây leak?
20. Với 16 pods, nếu mỗi L1 giữ 50 MiB payload, toàn fleet giữ bao nhiêu payload trước overhead?
21. Nếu L1 hit=80% và L2 hit=75% **trên L1 misses**, overall source-avoided ratio là bao nhiêu?
22. Nêu ít nhất 10 metrics bảo đảm hiệu năng và correctness trên các tầng.
23. Đề xuất sáu integration/fault tests trọng yếu.
24. Trình bày rollout plan an toàn khi thêm CDN caching và Redis L2 cho B.
25. Một SQL query tối ưu đã 3ms nhưng Redis GET+decode 5ms, bạn sẽ đánh giá lựa chọn thế nào?
26. Trong tình huống source yêu cầu linearizable read khi xác nhận giao dịch, tầng cache nào có thể được xem là authority nếu không có giao thức đặc biệt?

### 33.2. Gợi ý đối chiếu

1. Browser/CDN public với TTL dài, `immutable` khi URL gắn content hash và bytes không đổi; HTML entry point cần policy riêng.
2. Có thể CDN + Redis L2 và Caffeine L1 nếu thật sự giảm thêm load; cần key/ETag/Vary, tenant scope, TTL/hard deadline, invalidation sau commit và stale tests.
3. Mỗi pod có map riêng, không cross-pod propagation; Redis shared/event/version nếu SLA yêu cầu.
4. `Cache-Control: no-store` để không lưu trong HTTP caches; vẫn cần auth và kiểm soát server storage.
5. Chỉ khi browser storage và stale ≤30s được phép, CDN bị `private` cấm, cần logout/revocation/cross-account tests; data nhạy chuyển `no-store`.
6. Không. Command phải chạy, kiểm tra source và transaction; browse cache không phải authority.
7. One-off 90% nên hit thấp, write/cache overhead lớn; tối ưu SQL/index, pagination/canonical key và selective hot queries.
8. Lookup không network, đơn giản, rất nhanh; nhưng cần giới hạn heap và invalidation tới pods khi dictionary đổi.
9. Cân nhắc pre-aggregation có version rồi Redis cache hot report; đo QPS, CPU, freshness, change cost và p99.
10. Counter cần atomic shared update/consistency algorithm; @Cacheable có thể skip updates và không đảm bảo correctness.
11. Caffeine Pod B có local entry, không tự biết Redis đổi; cần L1 event/version/TTL.
12. Không. Dùng remaining hard TTL ≤20 giây hoặc check deadline trên read.
13. Query membership/order/count/facets có revision riêng, không được sửa chỉ bằng entity freshness.
14. Conditional put theo sourceVersion/generation; không để loader v41 ghi đè v42, kể cả khi entry bị evict phải có watermark khi cần.
15. Không. Composite chọn CacheManager theo cache name, không tự per-key multi-tier read-through.
16. ERROR khác MISS; circuit breaker, retries có hạn, concurrency/rate limits và degrade theo SLA.
17. Hỗ trợ gộp same-key loading trong một JVM/provider phù hợp, không gộp 16 pods hay nhiều distinct keys.
18. HTTP cache rules không thao tác trực tiếp server-side cache backend.
19. Cache HIT có thể bỏ qua body method gồm auth; tách use case auth luôn chạy khỏi cached reader, key có scope.
20. `16 × 50 MiB = 800 MiB` payload trên fleet, chưa kể JVM object metadata/GC.
21. `0,8 + (1-0,8)×0,75 = 0,95`, tức 95% tránh origin theo mô hình đơn giản.
22. CDN hit/miss/bypass/304/bytes; L1 hit/miss/evictions; L2 hit/miss/errors/p99; origin QPS/latency; API p95/p99; heap/GC; stale/version regressions; invalidation lag; auth leak tests; key cardinality.
23. Cross-tenant isolation; authorization DENY trên hot cache; L2 TTL sang L1; multi-pod invalidation; Redis timeout/origin limit; stale loader race; CDN public/private headers.
24. Chọn public path thật sự shareable, key/Vary/security review, baseline, canary, purge runbook, sourceVersion/TTL, metrics và fault tests, rollout tăng dần.
25. Redis có thể chậm hơn source đã tối ưu, cần benchmark toàn request và origin capacity; có thể bỏ Redis cho query đó hoặc chỉ dùng Caffeine hot.
26. Không tầng cache thông thường nào tự là authority cho linearizable read; cần đọc transaction/source hoặc protocol đáp ứng consistency.

## Ghi nhớ

**Chọn cache đúng là chọn phạm vi chia sẻ và hợp đồng dữ liệu, không chọn công nghệ theo cảm tính.** **Caffeine** phù hợp hot local reads trong JVM với heap/GC được kiểm soát; **Redis** phù hợp hot data dùng chung giữa nhiều pods/services nhưng thêm network, memory, failure và invalidation; **HTTP browser/CDN** phù hợp representation công khai hoặc private browser caching được policy cho phép, có `Cache-Control`/`ETag`/`Vary` đúng. **Kết hợp nhiều tầng** chỉ đáng khi mỗi tầng giảm được một chi phí riêng và có protocol key, TTL, version, invalidation và fallback rõ. Không dùng `CompositeCacheManager` như một L1→L2 engine mặc định, không cấp full TTL cho snapshot đã cũ khi chuyển tầng, không coi Redis PUT hoặc `@CachePut` là transaction với DB, không để cache HIT bỏ qua authorization/side effects bắt buộc. Đánh giá lựa chọn bằng **correctness/privacy trước**, rồi tới **origin QPS, latency p95/p99, memory/GC, hit/miss từng tầng, invalidation lag và tổng chi phí vận hành**. Một phương án đơn giản, đo được và đáp ứng SLA thường tốt hơn một sơ đồ cache nhiều lớp nhưng khó chứng minh đúng.
