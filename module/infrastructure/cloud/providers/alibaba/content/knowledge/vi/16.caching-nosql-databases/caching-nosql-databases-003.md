# TTL, eviction policy và kiểm soát dung lượng cache

## 1. Bài toán: cache nhanh nhưng bộ nhớ không vô hạn

Một ứng dụng thương mại điện tử viết bằng Spring Boot chạy trên Alibaba Cloud ACK. Dữ liệu gốc như sản phẩm, đơn hàng và tồn kho được lưu tại **ApsaraDB RDS**; ứng dụng dùng **Tair (Redis OSS-compatible)** để cache danh mục và thông tin phiên, giảm latency và tải truy vấn database. Trong đợt khuyến mại, nhóm triển khai gặp ba hiện tượng:

1. Một số khóa sản phẩm **biến mất trước thời điểm TTL** đã đặt.
2. Instance báo **Out Of Memory (OOM)** hoặc lỗi ghi mặc dù dashboard toàn cluster vẫn hiển thị bộ nhớ trung bình còn chỗ.
3. Hàng nghìn cache keys hết hạn cùng một thời điểm, làm số request tới RDS tăng vọt, kéo theo CPU và latency ứng dụng.

Ba hiện tượng có nguyên nhân khác nhau: **expiration (hết hạn), eviction (loại bỏ khi thiếu bộ nhớ)** và **cache avalanche (nhiều keys miss đồng thời)**. Muốn khắc phục đúng, cần hiểu cách cache cấp phát bộ nhớ, chính sách được hỗ trợ bởi loại Tair đang chạy và hành vi của ứng dụng khi xảy ra cache miss.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu xây dựng, tích hợp và vận hành ứng dụng trên Alibaba Cloud từ RAM/VPC, ECS/ACK, OSS, RDS đến container, serverless và sự kiện, với mục tiêu bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí. Bài thuộc chương **Cache và cơ sở dữ liệu NoSQL**, tập trung vào **TTL, eviction policy và kiểm soát dung lượng cache** cho Tair (Redis OSS-compatible) và các workload Java/Spring Boot.

Sau bài học, người học có thể:

- Phân biệt **TTL của khóa**, **passive/active expiration**, **eviction theo `maxmemory-policy`** và xóa chủ động `DEL/UNLINK`.
- Dùng các lệnh `EXPIRE`, `PEXPIRE`, `EXPIREAT`, `TTL`, `PTTL`, `PERSIST`, `SET EX`, `KEEPTTL` theo đúng semantics.
- Chọn giữa **`allkeys-lru`, `allkeys-lfu`, `volatile-lru`, `volatile-lfu`, `volatile-ttl`, random** và **`noeviction`** theo kiểu dữ liệu.
- Phân biệt chính sách của Tair DRAM, persistent-memory và ESSD/SSD-based; hiểu vì sao `maxmemory` trong dịch vụ managed không giống Redis self-hosted.
- Lập **memory budget**, tính metadata overhead, đặt headroom và kiểm soát **big key/hot key/data skew** ở từng shard.
- Thiết kế **cache-aside**, TTL jitter, negative caching, chống stampede và invalidation sau ghi ở Spring Boot.
- Đọc metrics `used_memory`, `mem_fragmentation_ratio`, `evicted_keys`, `expired_keys`, `keyspace_hits/misses` và cảnh báo OOM.
- Thực hiện lab, kiểm thử memory pressure an toàn, xử lý lỗi và đánh giá trade-off chi phí.

> **Phạm vi:** Alibaba Cloud hiện gọi sản phẩm tương thích Redis OSS là **Tair (Redis OSS-compatible)**. Tên trang có thể còn ghi ApsaraDB for Redis/Redis Open-Source Edition. Hỗ trợ command, `maxmemory-policy`, TTL và quota phụ thuộc **edition, loại lưu trữ DRAM/persistent memory/disk, architecture, engine minor version và region**. Ví dụ chỉ dùng tài nguyên test; không chạy lệnh xoá/thay config trên production.

## 2. Cache đứng ở đâu trong hệ thống?

```mermaid
flowchart TB
    C["Client web/mobile"]
    APP["Spring Boot on ECS / ACK"]
    CACHE["Tair (Redis OSS-compatible)<br/>Hot values + TTL + eviction"]
    DB["ApsaraDB RDS<br/>Nguồn dữ liệu có thẩm quyền"]
    OBS["CloudMonitor / CloudDBA / App metrics"]
    C --> APP
    APP -->|"GET cached value"| CACHE
    CACHE -. "Cache miss" .-> APP
    APP -->|"SELECT từ nguồn gốc"| DB
    DB -->|"Trả dữ liệu + version"| APP
    APP -->|"SET value EX TTL"| CACHE
    CACHE -. "Metrics / alerts" .-> OBS
    APP -. "Latency / hit ratio" .-> OBS
```

Một **cache** chứa các bản sao có thể tái tạo từ nguồn có thẩm quyền (source of truth). Khi mất cache, hệ thống có thể **chậm hơn** nhưng vẫn cần có đường phục hồi/đọc DB theo giới hạn tải. Ngược lại, Redis/Tair cũng có thể được dùng làm **data store** cho counters, locks, session state hoặc queue; khi đó việc eviction tự động có thể là **mất dữ liệu nghiệp vụ**, chứ không chỉ là một cache miss.

| Vai trò của Tair/Redis | Có thể loại bỏ dữ liệu để lấy chỗ? | Thiết kế phù hợp |
|---|---|---|
Cache catalog, kết quả tìm kiếm có thể tính lại | Có, trong SLO cho phép | TTL + `allkeys-lru`/`allkeys-lfu` + cache-aside |
Cache session có TTL và cơ chế đăng nhập lại | Có điều kiện | TTL phù hợp, theo dõi eviction, session semantics rõ |
Rate-limit counters | Không được mất trước cửa sổ quy định | Đặt TTL nhưng cân nhắc `noeviction`/pool riêng; fail policy |
Distributed lock | **Không** được eviction khi lease chưa hết | Store/instance tách, cấu hình và protocol khóa đúng |
Queue/job chưa xử lý | **Không** | Dịch vụ queue phù hợp hoặc Tair thiết kế như durable store, `noeviction` |
Leaderboard có thể tái tạo | Có điều kiện | Thiết kế tái tạo, TTL, kích thước ZSET |
Thông tin đơn hàng và sổ cái tài chính | Không coi cache là source of truth | RDS/DB có giao dịch và backup; cache chỉ là bản sao |

**Điểm thiết kế quan trọng:** Nếu một instance chứa cả **keys được phép mất** và **keys không được phép mất**, chọn `allkeys-lru` có thể làm mất cả khóa quan trọng, còn chọn `noeviction` có thể làm toàn bộ cache write thất bại khi đầy. Nên tách **instance/workload hoặc namespace có ngân sách độc lập** khi yêu cầu eviction khác nhau; prefix hoặc logical database đơn thuần không tạo ranh giới RAM cứng trên cùng instance.

## 3. TTL là gì và Redis hiểu "hết hạn" như thế nào?

**TTL (Time To Live)** là thời lượng còn lại trước khi một **key** không còn được coi là hợp lệ. Đây là cơ chế **expiration theo thời gian**, khác với việc chọn khóa để loại bỏ **trước hạn** khi đạt giới hạn bộ nhớ.

```mermaid
stateDiagram-v2
    [*] --> ExistingNoTTL: SET key value
    [*] --> ExistingWithTTL: SET key value EX n
    ExistingNoTTL --> ExistingWithTTL: EXPIRE key n
    ExistingWithTTL --> ExistingNoTTL: PERSIST key
    ExistingWithTTL --> Expired: Deadline vượt qua
    ExistingWithTTL --> Evicted: Memory pressure + policy chọn key
    ExistingNoTTL --> Evicted: allkeys-* khi memory pressure
    Expired --> [*]: Passive/active cleanup
    Evicted --> [*]: Loại để giải phóng RAM
```

### 3.1. Các lệnh căn bản

```redis
# Tạo khóa với TTL 120 giây.
SET demo:catalog:sku-42 '{"id":42,"price":100}' EX 120

# Kiểm tra TTL giây và mili-giây.
TTL demo:catalog:sku-42
PTTL demo:catalog:sku-42

# Gia hạn thành 300 giây kể từ thời điểm chạy lệnh.
EXPIRE demo:catalog:sku-42 300

# Đặt thời gian sống 1500 mili-giây.
PEXPIRE demo:catalog:sku-42 1500

# Bỏ thời hạn để key tồn tại tới khi được xóa/evict.
PERSIST demo:catalog:sku-42

# Đọc key.
GET demo:catalog:sku-42
```

**Lưu ý:** khối `redis` là lệnh Redis CLI minh họa, không phải shell script chạy trực tiếp. Các key ví dụ dùng prefix `demo:` để tránh đụng dữ liệu khác.

### 3.2. Giá trị trả về của TTL

| Kết quả `TTL key` / `PTTL key` | Ý nghĩa | Cách hiểu trong code |
|---|---|---|
Số không âm | Thời gian sống còn lại, đơn vị giây/mili-giây | Key có expiration |
`-1` | Key tồn tại **nhưng không có TTL** | Có thể là leak nếu key lẽ ra phải hết hạn |
`-2` | Key không tồn tại (bao gồm đã hết hạn) | Cache miss hoặc key đã bị xóa/evict |

Với `TTL` có độ phân giải giây, có thể thấy `0` khi còn ít hơn một giây; với logic nhạy thời gian dùng `PTTL`. Đừng dùng `TTL == -2` để kết luận nguyên nhân key biến mất là eviction: **expiration, DEL, eviction, failover, flush hoặc sai key prefix** có thể cho cùng kết quả không tồn tại.

### 3.3. Hạn tương đối và hạn tuyệt đối

| Lệnh | Cách xác định deadline | Ví dụ |
|---|---|---|
`EXPIRE key 60` | 60 giây kể từ lúc thực thi | Kết quả tìm kiếm cache |
`PEXPIRE key 1500` | 1.500 ms kể từ lúc thực thi | Cache ngắn hạn cho request |
`EXPIREAT key epochSeconds` | Mốc Unix time theo giây | Token hết hạn lúc 00:00 UTC |
`PEXPIREAT key epochMilliseconds` | Mốc Unix time theo mili-giây | Window có deadline chính xác hơn |
`SET key value EX 60` | Ghi value và TTL **nguyên tử** trong một lệnh | Cache-aside đơn giản |
`SET key value PX 1500` | Ghi value và TTL tính ms | Rate-limit sliding window tùy logic |

Khi dùng `EXPIREAT`, phân biệt múi giờ hệ thống hiển thị và **Unix timestamp**. Nếu đồng hồ máy client sai, ứng dụng có thể sinh deadline ở quá khứ khiến key mất ngay; với expiration tương đối, logic ít phụ thuộc clock client hơn.

## 4. Cạm bẫy khi đặt lại giá trị và thay đổi TTL

### 4.1. `SET` thông thường có thể xóa TTL đang có

```redis
SET demo:session:abc "v1" EX 600
TTL demo:session:abc

# Ghi đè bằng SET mặc định: TTL cũ bị bỏ.
SET demo:session:abc "v2"
TTL demo:session:abc
# Kỳ vọng -1: key tồn tại vô thời hạn nếu không có eviction.
```

Đây là lỗi tạo **key leak** kinh điển khi code cập nhật giá trị session hoặc cache mà quên đặt lại TTL. Nếu engine/version hỗ trợ, `SET ... KEEPTTL` giữ expiration hiện có:

```redis
SET demo:session:abc "v3" EX 600
SET demo:session:abc "v4" KEEPTTL
TTL demo:session:abc
```

**`KEEPTTL` không có nghĩa tự gia hạn TTL.** Nó giữ deadline cũ. Với **sliding session expiration** (gia hạn sau mỗi tương tác), phải thiết kế `EXPIRE` có điều kiện hoặc thao tác nguyên tử tương đương. Không chọn refresh-on-every-read bừa bãi vì key nóng có thể tồn tại mãi và ngăn giới hạn dung lượng.

### 4.2. Hai lệnh `SET` rồi `EXPIRE` có cửa sổ lỗi

```redis
# Không lý tưởng trong trường hợp yêu cầu luôn có TTL:
SET demo:product:42 "..."
EXPIRE demo:product:42 300
```

Nếu process/network lỗi sau `SET` nhưng trước `EXPIRE`, key có thể tồn tại không TTL. Dùng **`SET key value EX seconds`** hoặc thao tác nguyên tử được phiên bản hỗ trợ. Với dữ liệu cấu trúc `HSET`/`SADD`/`ZADD`, TTL thường là ở **key chứa toàn bộ cấu trúc**, không phải từng field/member trong các bản Redis phổ biến; các tính năng field-level expiration nếu có phải kiểm riêng engine/version.

### 4.3. TTL theo điều kiện

Ở Redis phiên bản hỗ trợ, `EXPIRE` có thể có các tùy chọn:

| Tùy chọn | Điều kiện áp dụng expiration | Ví dụ sử dụng |
|---|---|---|
`NX` | Chỉ đặt nếu key chưa có thời hạn | Tránh ghi đè TTL phiên mới |
`XX` | Chỉ đặt nếu đã có thời hạn | Gia hạn các key được quản lý TTL |
`GT` | Chỉ đặt nếu deadline mới lớn hơn deadline hiện tại | Tránh rút ngắn thời hạn ngoài ý muốn |
`LT` | Chỉ đặt nếu deadline mới nhỏ hơn deadline hiện tại | Thắt hạn cho token/policy |

`GT/LT/NX/XX` của `EXPIRE` và `SET` có semantics riêng. Đừng copy lệnh từ Redis self-hosted 7.x sang Tair engine cũ mà chưa kiểm **Supported commands**. Nếu key là session token có hạn do bên thứ ba quy định, không để “gia hạn TTL trong Redis” vượt quá expiry của token gốc.

## 5. Expiration được thực hiện như thế nào?

**TTL deadline đến** không đồng nghĩa Redis/Tair phải thu hồi vật lý toàn bộ bytes **ngay tại cùng mili-giây**. Dịch vụ sử dụng:

- **Passive/lazy expiration:** khi có request đọc hoặc thao tác trên key đã quá deadline, server phát hiện và xóa key.
- **Active expiration:** background task định kỳ lấy mẫu các key có TTL, tìm key đã hết hạn và giải phóng theo scheduler.
- **Forcible eviction:** xử lý memory pressure theo `maxmemory-policy`; đây **không phải** expired-key cleanup dù đôi khi cả hai cùng làm giảm key count.

```mermaid
flowchart TB
    DEADLINE["Key quá thời điểm TTL"]
    HIT{"Có client truy cập key?"}
    LAZY["Passive expiration<br/>xóa khi truy cập"]
    ACTIVE["Active scan định kỳ<br/>xóa mẫu expired keys"]
    MEMORY["Bộ nhớ giải phóng dần"]
    DEADLINE --> HIT
    HIT -- "Có" --> LAZY --> MEMORY
    HIT -- "Không" --> ACTIVE --> MEMORY
```

Alibaba Cloud mô tả cơ chế active/passive cùng khả năng **key đã expired còn chiếm RAM một thời gian** khi chưa được background cleanup. Một đợt nhiều keys hết hạn cùng lúc có thể tăng CPU, spike latency, tạo thác cache miss và áp lực lên RDS.

### 5.1. `expired_keys` khác `evicted_keys`

| Metric Redis `INFO stats` | Ý nghĩa | Khi tăng |
|---|---|---|
`expired_keys` | Số key được dọn vì TTL hết hạn (counter tích lũy) | TTL đến và cleanup |
`evicted_keys` | Số key bị loại theo memory eviction (counter tích lũy) | Bộ nhớ đạt ngưỡng, policy phải giải phóng |
`keyspace_hits` | Những lần lookup tìm thấy key | Cache có nhiều hit |
`keyspace_misses` | Những lần lookup không tìm thấy key | Có thể do TTL, eviction hoặc chưa cache |

Để quan sát tốc độ, tính **delta theo khoảng thời gian**; một counter bằng 1.000.000 sau 30 ngày **không đủ** chứng minh hiện tại đang eviction storm. Lưu ý counter có thể reset sau restart/failover, và proxy/cluster aggregate khác per-node.

### 5.2. Có nên ép dọn expired keys ngay?

Với Tair managed, Alibaba Cloud có các lựa chọn **Purge Data** hoặc **CloudOps Orchestration Service (OOS) + FlushExpireKeys API** để quét và giải phóng những key đã hết hạn. Tuy nhiên:

- Quét rộng tiêu thụ CPU và có thể ảnh hưởng dịch vụ đang chạy.
- Chỉ xóa key **đã hết hạn**, không sửa thiết kế không đặt TTL hay key to.
- Cần quyền RAM, change window, cảnh báo và ước tính tải.
- Không dùng `FLUSHALL` hoặc `FLUSHDB` để “dọn expired keys”; chúng xóa cả dữ liệu chưa hết hạn.

Tài liệu cũng cho phép điều chỉnh `hz` để thay tần suất background tasks ở phiên bản phù hợp. **Tăng `hz` tăng CPU**, cần thử và theo dõi; không coi `hz=100` là mặc định “tối ưu nhất” cho mọi instance.

## 6. Eviction là gì và vì sao key có TTL vẫn bị xóa sớm?

Khi vùng dữ liệu tiến gần hoặc vượt giới hạn `maxmemory`, Redis/Tair phải chọn một trong hai cách:

1. **Evict** một số key theo `maxmemory-policy` để lấy chỗ cho thao tác yêu cầu bộ nhớ.
2. **Từ chối** một số thao tác ghi/tăng bộ nhớ và trả lỗi OOM nếu policy là `noeviction` hoặc không có key đủ điều kiện evict.

Eviction **không đợi TTL bằng 0**. Ví dụ key `catalog:sku-42` còn TTL 50 phút nhưng `volatile-lru` vẫn có thể loại nó ngay nếu nằm trong nhóm LRU eligible và instance chạm giới hạn.

```mermaid
flowchart TD
    WRITE["SET/HSET... cần cấp thêm RAM"]
    LIMIT{"Dự kiến vượt maxmemory?"}
    POLICY{"maxmemory-policy?"}
    CAND{"Có key eligible để evict?"}
    EVICT["Loại một số keys, thử cấp phát"]
    OOM["Write error / OOM"]
    OK["Hoàn tất thao tác"]
    WRITE --> LIMIT
    LIMIT -- "Không" --> OK
    LIMIT -- "Có" --> POLICY
    POLICY -- "noeviction" --> OOM
    POLICY -- "allkeys/volatile" --> CAND
    CAND -- "Có" --> EVICT --> OK
    CAND -- "Không" --> OOM
```

Sơ đồ rút gọn logic, không thay thế chi tiết xử lý memory của Redis/edition. Một số thao tác có thể không tăng RAM hoặc có semantics đặc biệt; thông điệp chính là **eviction và OOM là quyết định do giới hạn bộ nhớ**, không phải bằng chứng TTL đã hết.

## 7. Các eviction policies của Redis/Tair

| Policy | Tập key được cân nhắc | Tiêu chí chọn key | Phù hợp khi |
|---|---|---|---|
`noeviction` | Không loại key tự động | Ghi gây thiếu RAM bị từ chối | Redis được dùng như data store, lock/queue, không thể mất key |
`allkeys-lru` | **Tất cả** keys | Least Recently Used gần đúng | Cache chung có quyền tái tạo, workload có locality |
`allkeys-lfu` | **Tất cả** keys | Least Frequently Used gần đúng | Cache có hot set ổn định theo tần suất |
`allkeys-random` | **Tất cả** keys | Ngẫu nhiên | Keys có giá trị tương đương, đánh giá workload riêng |
`volatile-lru` | **Chỉ keys có TTL** | LRU gần đúng | Mix keys, chỉ nhóm có TTL được phép mất |
`volatile-lfu` | **Chỉ keys có TTL** | LFU gần đúng | TTL-bearing keys có access skew theo tần suất |
`volatile-random` | **Chỉ keys có TTL** | Ngẫu nhiên | Nhóm TTL-bearing keys gần tương đương |
`volatile-ttl` | **Chỉ keys có TTL** | TTL còn ngắn nhất gần đúng | Chấp nhận loại keys sắp hết hạn trước |

**Ranh giới lựa chọn:**

- `allkeys-*` có thể loại **key không TTL**. Vì vậy chỉ dùng nếu **mọi key được phép bị mất**.
- `volatile-*` **không** chọn key không TTL. Nếu phần lớn RAM nằm ở keys **không có TTL**, instance có thể **OOM** dù policy có chữ "eviction".
- `volatile-ttl` **không đợi** key hết hạn, chỉ ưu tiên key **sắp** hết hạn.
- LRU, LFU và TTL-based eviction dùng **thuật toán sampling/gần đúng**, không phải tìm khóa “tối ưu tuyệt đối” trên toàn bộ keyspace.
- Random không có nghĩa cache luôn cân bằng; traffic có skew có thể khiến hit rate giảm mạnh.

### 7.1. Default của các loại Alibaba Cloud Tair khác nhau

Theo tài liệu Alibaba Cloud cập nhật **28/03/2026**:

| Loại instance | Default eviction policy |
|---|---|
Tair **DRAM-based/memory-optimized** | `volatile-lru` |
Redis **Open-Source Edition** | `volatile-lru` |
Tair **persistent memory-optimized** | `noeviction` |
Tair **ESSD/SSD-based (disk-based)** | **Không hỗ trợ data eviction** |

Đây là **default theo loại sản phẩm**, không phải mọi instance luôn ở default: policy có thể đã được người vận hành thay đổi. Phải xem **Parameter Settings** hoặc tham số có hiệu lực của **instance thật**. Không gán `allkeys-lru` là default của Alibaba Cloud Tair chỉ vì tài liệu Redis chung thường giới thiệu nó như lựa chọn phổ biến cho cache.

### 7.2. Chọn `volatile-lru` hay `allkeys-lru`?

**`volatile-lru`** hợp khi một số khóa **bắt buộc không bị evict** và có thể tách eligible keys bằng TTL. Tuy nhiên nó dễ gặp tình huống 80% RAM là no-TTL keys khiến 20% cache có TTL bị evict liên tục, rồi OOM. Đây không phải cơ chế bảo đảm data store an toàn; cùng instance đang chịu chung memory pressure.

**`allkeys-lru`** thường hợp một **instance chỉ chứa cache có thể tái tạo**, kể cả một số key không TTL do app tạo nhầm. Nó có thể giữ hit rate tốt khi dữ liệu được truy cập theo thời gian gần đây; nhưng nếu một key quan trọng mang nghĩa “không được mất”, policy này là không an toàn.

### 7.3. LRU và LFU: recency khác frequency

Giả sử:

```text
Key A: được GET 10.000 lần trong một tuần, nhưng không trong giờ gần đây.
Key B: được GET 2 lần trong 5 phút vừa qua.

LRU: xu hướng giữ B hơn A vì truy cập gần đây.
LFU: xu hướng giữ A hơn B nếu bộ đếm tần suất còn phản ánh giá trị dài hạn.
```

Trong Redis, LFU có cơ chế **tăng/giảm ước lượng tần suất** theo thời gian/cấu hình, không phải tổng số GET vĩnh viễn. Policy tốt hơn phụ thuộc **dữ liệu tải thực**, không thể quyết định chỉ từ tên thuật toán.

## 8. Quy tắc chọn TTL và eviction cho từng loại cache

| Dữ liệu | TTL khởi đầu tham khảo | Policy/instance ứng viên | Lưu ý correctness |
|---|---|---|---|
Catalog product ít biến động | 5–30 phút + jitter | Dedicated cache + `allkeys-lru/lfu` | Invalidate khi thay giá/tồn kho nếu cần |
Danh sách trending sản phẩm | 30–120 giây + jitter | Cache hot reads, LFU nếu hot set ổn định | Chống stampede khi key phổ biến hết hạn |
Kết quả tìm kiếm | 30–300 giây | Cache có thể tái tạo | Key có query/filter/page, tránh bùng nổ cardinality |
Negative cache "product not found" | 5–30 giây | Cache dữ liệu âm riêng/prefix | Tránh giữ 404 quá lâu sau khi tạo sản phẩm |
Feature flags | TTL ngắn hoặc invalidation theo event | Read-heavy cache | Bảo đảm thay quyền/cấu hình quan trọng nhanh |
User session | Theo hạn session/token thật | Tách workload nhạy cảm | Không tự gia hạn vượt quyền/hạn xác thực |
Rate limit window | Bằng window và margin theo logic | Store riêng với policy an toàn | Eviction sớm có thể làm bypass giới hạn |
Distributed lock | Lease ngắn, có fencing khi cần | **Không** cho evict tùy ý | TTL chỉ là lease, không bảo đảm lock mạnh tuyệt đối |
Job queue chưa ack | Theo queue semantics chứ không chỉ TTL | Không dùng cache eviction như cơ chế dọn | Mất key = mất công việc |
Số dư đơn hàng | Cache chỉ là bản sao, strict reads vào DB | Primary/consistency-aware | Không dùng TTL thay transaction/authorization |

**Các TTL trong bảng là giả định cho thảo luận, không phải khuyến nghị cố định của Alibaba Cloud.** TTL tối ưu dựa trên **tần suất đổi dữ liệu, giá trị của freshness, nguồn dữ liệu, chi phí recompute và peak traffic**. Một catalog sản phẩm có giá khuyến mãi đổi liên tục có thể cần event invalidation + TTL ngắn, còn ảnh metadata ít đổi có thể dài hơn.

## 9. `maxmemory` trong Tair managed khác Redis self-hosted

Trong Redis self-hosted, người vận hành thường cấu hình `maxmemory` theo RAM của VM. Trên **Tair (Redis OSS-compatible)**, Alibaba Cloud quản lý giới hạn này theo **instance specification đã mua**; tài liệu Parameter Support nêu `maxmemory` tương ứng kích thước instance, và **không được thay đổi trực tiếp** như một tham số tự chọn. Ví dụ instance cấu hình 2 GiB có budget `maxmemory` theo thông số sản phẩm (cần xem đơn vị chính xác của instance), không có nghĩa mỗi client được dùng 2 GiB riêng.

### 9.1. Ba lớp giới hạn cần phân biệt

```mermaid
flowchart TB
    VM["Purchased Tair instance specification"]
    MAX["maxmemory của từng data node / shard"]
    USED["used_memory và overhead"]
    POLICY["maxmemory-policy"]
    SYS["RSS / allocator / OS / replication / client buffers"]
    VM --> MAX
    USED --> MAX
    MAX --> POLICY
    USED -. "Không phải toàn bộ footprint" .-> SYS
```

| Khái niệm | Đo cái gì? | Điều dễ hiểu sai |
|---|---|---|
Instance memory specification | Dung lượng gói dịch vụ được mua | Không luôn là usable value payload 100% |
`maxmemory` | Ngưỡng Redis/Tair áp chính sách memory khi allocate | Trên managed thường gắn spec, không tự set linh hoạt |
`used_memory` | Bytes allocator Redis dùng, có dataset và overhead | Không chỉ là tổng kích thước JSON trên app |
`used_memory_dataset` | Ước lượng dữ liệu, không gồm mọi overhead | Không đủ để dự báo toàn bộ RAM |
`used_memory_rss` | Resident memory từ OS | Có thể cao/thấp hơn used_memory do allocator/OS |
`mem_fragmentation_ratio` | Chỉ báo chênh lệch RSS/allocator tùy version | Ratio cao chưa chắc toàn bộ là phân mảnh có thể giải phóng |
Client/output buffers | Dữ liệu đang chờ gửi/nhận | Có thể tăng nhanh khi slow clients/large responses |
Replication/AOF overhead | Backlog, persistence, background tasks | Tăng memory pressure dù số keys ít thay đổi |

**Không suy từ** `MEMORY USAGE key` **ra** tổng `used_memory` bằng cách cộng vài keys mẫu: Redis còn metadata của keys/values, expire dictionary, allocator alignment, replica backlog, client buffers và nhiều cấu trúc khác.

### 9.2. Managed settings phải đổi qua Tair Console/API

Alibaba Cloud nêu rõ **không hỗ trợ thay tham số instance bằng lệnh Redis `CONFIG SET` trực tiếp**. Trong một số trường hợp, lệnh có thể trả `OK` để tương thích client nhưng **không làm cấu hình managed có hiệu lực**. Thay bằng:

1. Mở **Tair Console → Instances**, chọn đúng region/instance.
2. Mở **Parameter Settings**.
3. Xem `maxmemory-policy` hiện hành, supported values theo **engine version và instance type**.
4. Đổi policy được hỗ trợ; kiểm tác động/restart notes và maintenance window.
5. Kiểm tra running value, lịch sử thay đổi và metrics `evicted_keys`/OOM sau khi apply.

Một số thay đổi tham số **có thể kích hoạt restart** hoặc transient connection disconnection theo tài liệu; không sửa lúc peak mà không có rollback. Muốn tăng `maxmemory`, thường phải **nâng instance specification/scale cluster** theo sản phẩm thay vì gọi `CONFIG SET maxmemory ...`.

```text
Không dùng làm thao tác quản trị Tair managed:
  CONFIG SET maxmemory 2684354560
  CONFIG SET maxmemory-policy allkeys-lru

Thay bằng:
  Tair Console → Parameter Settings → maxmemory-policy
  Tair Console → Change Instance Configuration (nếu cần thêm RAM)
```

Trong lab self-hosted Redis riêng có thể thử `CONFIG SET` để quan sát eviction, nhưng **không áp cơ chế đó cho Tair production**. Thay policy có thể làm tập key bị loại khác hẳn; cần review loại dữ liệu trước khi chuyển từ `volatile-lru` sang `allkeys-lru`.

## 10. Tính dung lượng thực: dữ liệu, key overhead và peak

### 10.1. Formula ước lượng ban đầu

```text
Average memory per cached entry
  ≈ serialized value bytes
   + key string bytes
   + object/data structure overhead
   + expiration metadata (nếu có)
   + allocator alignment / fragmentation allowance

Estimated dataset memory
  ≈ number of live entries × average memory per entry
   + large data structures

Planned working memory
  ≈ dataset memory under peak
   + network/client buffers
   + replication/persistence/background overhead
   + operational safety headroom
```

Đây là **mô hình khái niệm**, không phải công thức hóa đơn hoặc cách Tair tính maxmemory chính xác cho mọi architecture. Thay vì chỉ lấy `count × JSON bytes`, hãy nạp **dữ liệu mẫu đúng key-length/type/TTL** vào instance test và đo `used_memory`/`MEMORY USAGE` trước-sau.

### 10.2. Ví dụ một triệu product entries

Giả định kết quả đo trong lab:

```text
Số entries:                 1.000.000
Average actual memory/entry:     1,4 KiB
Dataset working size:
  1.000.000 × 1,4 KiB / 1.048.576
  ≈ 1,335 GiB

Peak multiplier (campaign):      1,5×
Peak dataset ≈ 2,00 GiB

Overhead/buffer/operating margin (giả định): 0,35 GiB
Peak working demand ≈ 2,35 GiB

Nếu mục tiêu không vượt 75% maxmemory:
  Required maxmemory ≈ 2,35 / 0,75 = 3,13 GiB
  -> Chọn spec/shards có capacity thực >= mức này,
     đồng thời thỏa QPS, bandwidth và zone redundancy.
```

Đây là số **minh họa**, chưa phải đề xuất mua gói 4 GiB cố định. Tair có engine overhead và phần reserved tùy loại; trong cluster, `maxmemory` áp ở **mỗi shard** chứ không chỉ tổng. Nếu 90% keys rơi vào một shard, tổng capacity 4 GiB vẫn có thể OOM ở shard đầy.

### 10.3. Giá trị/serialization ảnh hưởng memory thế nào?

| Thiết kế | Hệ quả memory/CPU |
|---|---|
Một key dài chứa JSON nhiều trường không dùng | Tốn key bytes, value bytes, network và serialization |
Một triệu keys 8-byte values | Metadata/key overhead có thể chiếm tỷ trọng lớn |
Hash chứa nhiều fields nhỏ | Có thể tiết kiệm hơn mỗi field thành một key, tùy encoding/threshold |
Một Hash khổng lồ | Big key, thao tác quét/xóa, skew, latency và backup impact |
JSON nén | Tiết kiệm RAM/traffic nhưng tốn CPU và khó query từng field |
TTL trên mọi entry | Expiration dictionary overhead, nhưng giải phóng dữ liệu stale |
Version key namespace tăng mãi | Chống cache stale khi deploy nhưng tạo nhiều keys không được dọn |
Per-user/per-query keys không giới hạn | Cardinality explosion, cache penetration và runaway cost |

**Đừng tối ưu bằng cách gom mọi dữ liệu vào một Hash khổng lồ.** Giảm metadata cost có thể đổi lấy một big key làm nghẽn Redis/cluster slot. Cần đo cả memory và latency p99, CPU, backup, key expiry cost.

## 11. Kiến trúc cluster: eviction diễn ra theo shard, không theo trung bình

Tair/Redis cluster chia keys theo hash slots/data shards. Mỗi shard có **bộ nhớ/quota và trạng thái riêng**; một shard có thể đầy trước khi tổng instance hết RAM.

```mermaid
flowchart TB
    APP["Spring Boot cluster-aware client"]
    PROXY["Tair cluster proxy / slot routing"]
    S1["Shard A: 96% memory<br/>evictions/OOM"]
    S2["Shard B: 40% memory"]
    S3["Shard C: 35% memory"]
    AVG["Instance average ≈ 57%"]
    APP --> PROXY
    PROXY --> S1
    PROXY --> S2
    PROXY --> S3
    S1 -. "Mức dùng mỗi shard" .-> AVG
    S2 -.-> AVG
    S3 -.-> AVG
```

Mô hình % là số giả định; mean = (96+40+35)/3 = **57%**. Nhưng **Shard A đã có nguy cơ eviction/OOM**, và CloudMonitor có thể cảnh báo theo **`ShardingMemoryUsage`** của node A dù dashboard instance average trông bình thường.

### 11.1. Vì sao xảy ra data skew?

- **Big key** tập trung nhiều MB/GB trong một Redis key, không phân nhỏ qua hash slots.
- **Hash tags** như `{tenant-a}` trong nhiều keys khiến chúng cùng slot, có thể gom quá nhiều dữ liệu về một shard.
- Traffic tạo nhiều keys của một tenant/partition hotspot.
- Dữ liệu không được shard theo thiết kế hoặc scaling/resharding chưa hoàn tất.
- Một shard có memory overhead/connection buffer khác các shard còn lại.

### 11.2. Prefix không phân phối đều nếu dùng hash tag sai

```text
Ví dụ:
  cart:{tenant-a}:user-1
  cart:{tenant-a}:user-2
  cart:{tenant-a}:user-3

Cả ba keys có cùng hash tag {tenant-a}, có thể cùng slot.

Trong khi:
  cart:tenant-a:user-1
  cart:tenant-a:user-2
  cart:tenant-a:user-3

Khác key name, hash slots thường khác nhau,
trừ các tình huống hash collision.
```

Hash tag có ích cho **multi-key atomic operation** khi keys cần cùng slot, nhưng phải giới hạn kích thước nhóm. Không thay toàn bộ prefix chỉ để chia slot nếu application đang dùng Lua/MULTI/MGET cần same-slot; cần review command semantics và migration plan.

### 11.3. Khi nào scale up, scale out hay redesign key?

| Triệu chứng | Hướng xử lý |
|---|---|
Tất cả shards ~80% RAM, QPS tăng đều | Xem nâng spec hoặc thêm shards theo kiến trúc được hỗ trợ |
Một shard 95%, các shard khác 40% | Tìm big keys, hash tags, hot keys, phân phối slot |
CPU cao nhưng RAM thấp | Hot keys, commands expensive, networking, Lua, client churn |
RAM cao do expired keys dồn | Theo dõi expired cleanup, tránh đồng hạn TTL, có thể purge có kiểm soát |
RAM cao do no-TTL keys | Thêm expiration cho keys có vòng đời; dọn rác theo inventory |
Evicted rate cao nhưng hit ratio kém | Chỉnh TTL/key design/policy hoặc tăng capacity |
OOM với `volatile-*` và nhiều keys no-TTL | Xem eligibility, tách workload, không chỉ đổi policy vội |

## 12. Big keys và hot keys: hai loại rủi ro khác nhau

**Big key** là key có payload hoặc nhiều members, tốn memory/cpu/network. **Hot key** là key được truy cập rất thường xuyên, có thể là key nhỏ; nó làm tăng QPS và bão hòa một shard/node. Một key có thể vừa big vừa hot.

### 12.1. Nhận diện

| Dấu hiệu | Có thể là big key | Có thể là hot key |
|---|---|---|
`MEMORY USAGE` quá lớn | **Có** | Không nhất thiết |
`HLEN/SCARD/ZCARD/LLEN` rất cao | Có thể | Không nhất thiết |
Một shard memory lệch | **Có** | Có thể kéo theo buffers |
Một shard CPU/QPS lệch | Có thể | **Có** |
Network egress tăng đột biến | Khi GET large payload | Khi key được GET liên tục |
Slow commands/latency spike | HGETALL/SMEMBERS/DEL key lớn | Traffic burst/pipeline |
Eviction/expiration cycle chậm | Xóa/free large structures | Không mặc định |

Alibaba Cloud có **CloudDBA Real-time Key Statistics / Top Key Statistics** và **Offline Key Analysis** để xem keys theo size, element count và tần suất. Real-time statistics thường thu thập dựa trên **keys đang được client truy cập**, nên **keys “lạnh” lâu ngày nhưng to** có thể không có trong danh sách. Offline key analysis dựa trên snapshot/RDB, không nhất thiết realtime và không dùng cho mọi disk-based edition.

### 12.2. Lệnh kiểm tra có kiểm soát

```redis
# Chỉ trên Tair TEST và key xác định, nếu engine hỗ trợ.
TYPE demo:cart:user-1001
MEMORY USAGE demo:cart:user-1001
TTL demo:cart:user-1001
HLEN demo:cart:user-1001
LLEN demo:recent-events
ZCARD demo:leaderboard
```

**Tránh** `HGETALL`/`SMEMBERS` hoặc `LRANGE 0 -1` trên một big key production để “xem cho rõ”; các thao tác có thể đưa toàn bộ dữ liệu qua mạng và làm nghẽn server/client. Dùng bounded pagination/`HSCAN`/`SSCAN`/`ZSCAN` theo mức độ an toàn và quyền.

### 12.3. Biện pháp

- Chia Hash/ZSET/List quá lớn theo **tenant + time bucket + bounded page**.
- Không trả toàn bộ collection; giới hạn page size và kết quả search.
- Chọn compact serialization và giới hạn maximum value bytes.
- Với hot key thật, cân nhắc **application-local L1 cache** ngắn hạn, CDN hoặc client-side cache, đảm bảo invalidation/freshness.
- Bảo vệ nguồn dữ liệu với single-flight/circuit breaker khi hot key miss.
- Tránh đặt TTL giống hệt cho hàng triệu keys sinh trong cùng batch.
- Với big key xóa chủ động, `UNLINK` có thể giảm main-thread blocking nếu edition/command hỗ trợ, nhưng phải đo latency và memory release thực.

## 13. Redis INFO và cách đọc memory usage đúng

### 13.1. Các lệnh chẩn đoán nên bắt đầu

```redis
# Read-only, theo quyền và command support của instance.
INFO memory
INFO stats
INFO keyspace
INFO clients
INFO commandstats
DBSIZE
```

**`DBSIZE` trả số keys**, không phải bytes. Trên cluster, cách client/proxy xử lý `DBSIZE` có thể thay đổi; muốn nhìn rõ shard lệch phải xem dữ liệu **per data node**. `INFO` chứa thông tin vận hành, không nên expose ra public endpoint của app.

### 13.2. Những metric quan trọng

| Metric | Loại | Ý nghĩa và hành động |
|---|---|---|
`used_memory` | Gauge bytes | Bộ nhớ Redis allocator đang dùng; so với `maxmemory` |
`maxmemory` | Gauge bytes | Ngưỡng áp policy; trong Tair managed gắn spec |
`used_memory_rss` | Gauge bytes | Bộ nhớ resident; xem cùng fragmentation/OS usage |
`used_memory_dataset` | Gauge bytes | Phần dataset tương đối, không tính đủ buffers |
`used_memory_peak` | Peak bytes | Cho biết đỉnh trong thời gian process sống |
`mem_fragmentation_ratio` | Ratio | Gợi ý fragment/allocator overhead; cần thêm dữ liệu |
`evicted_keys` | Counter | Evictions tích lũy, đo `delta/s` |
`expired_keys` | Counter | Expiration removals tích lũy, đo `delta/s` |
`keyspace_hits`/`keyspace_misses` | Counters | Tính hit ratio theo cửa sổ, không dùng số tổng tích lũy trực tiếp |
`connected_clients` | Gauge | Phát hiện connection leak/churn |
`blocked_clients` | Gauge | Đợi trên commands/blocking operations |
`instantaneous_ops_per_sec` | Rate gần thời điểm | Ước lượng load ngắn hạn |
`rejected_connections` | Counter | Connection overload hoặc quota |

### 13.3. Hit ratio phải tính trên cùng khoảng thời gian

```text
Trong cửa sổ đo 5 phút:
  delta(keyspace_hits)   = 880.000
  delta(keyspace_misses) = 120.000

  Hit ratio = 880.000 / (880.000 + 120.000)
            = 0,88 = 88%
```

**Không** kết luận hit ratio 88% là tốt/xấu nếu chưa phân biệt loại key: 12% misses ở **hot catalog** có thể làm RDS quá tải, còn 50% misses ở search query đa dạng và ít tái sử dụng có thể là bình thường. App-level cache hit có thể khác `keyspace_hits/misses` do HTTP caches, local cache, Lua commands, pipelining và các operations không tính giống GET.

### 13.4. Memory fragmentation cần đọc có ngữ cảnh

Một `mem_fragmentation_ratio` cao có thể do allocator fragmentation, RSS chưa trả OS, hoặc RSS overhead, đặc biệt khi cache đã xóa nhiều keys. Nhưng **ratio đơn lẻ không đủ** kết luận phải restart instance. Trên managed service, restart ảnh hưởng HA/latency và có thể mất dữ liệu tùy persistence; ưu tiên phân tích `used_memory`, RSS, allocator stats, peak, key counts, client buffers, commands và maintenance policy trước.

## 14. Metrics và cảnh báo trên Alibaba Cloud

Alibaba Cloud CloudMonitor tích hợp các số liệu như **memory usage, hit rate, evicted keys/s, commands/s, client connections, instance status**; với cluster có **per-shard metrics** như `ShardingMemoryUsage`. CloudDBA/DAS hỗ trợ **Top Key Statistics**, offline key analysis và diagnostic tools theo edition.

| Mục tiêu giám sát | Metric / màn hình | Cảnh báo gợi ý (ví dụ, không phải SLA) |
|---|---|---|
Tránh đầy RAM | Instance MemoryUsage **và max shard memory** | 75% cảnh báo sớm, 85% cảnh báo hành động |
Eviction không mong muốn | `evicted_keys` delta / `evicted_s` | >0 liên tục khi workload không được phép evict |
Cleanup expired keys | `expired_keys` delta / `ExpireCycle` latency | Spike đồng bộ gây CPU/latency tăng |
Cache hiệu quả | `keyspace_hits/misses` theo prefix/app | Hit ratio giảm đột ngột so baseline |
OOM/write failures | Error rate "used memory > maxmemory" | Alert ngay nếu có |
Skew theo shard | `ShardingMemoryUsage`, per-node CPU/QPS | Chênh lệch kéo dài, một shard >90% |
Big/hot keys | CloudDBA Top Key / Offline Analysis | Key tăng nhanh, shard hẹp băng thông |
Network và client | Connection usage, read/write bandwidth | Tới gần quota hoặc tăng đột biến |
Latency người dùng | Spring Boot API p95/p99, Redis command p99 | SLO tăng cùng evictions/misses |
Load database sau cache miss | RDS QPS/CPU/connections | Spike theo TTL batch |
Chi phí | Tair spec, proxy, EIP, metrics/log charges | Cost vượt ngân sách sau scale |

**Các ngưỡng 75/85/90% chỉ là ví dụ**; production cần căn cứ tốc độ tăng bộ nhớ, số thời gian để scale instance, startup/cache warm, và độ quan trọng của dữ liệu. Một cache có write burst trong 10 phút có thể cần cảnh báo sớm hơn cache ổn định.

### 14.1. Alert dựa trên tốc độ lấp đầy

```text
Giả sử:
  maxmemory:              8 GiB
  used_memory hiện tại:   6 GiB
  tốc độ tăng ròng:       0,3 GiB/giờ

Dung lượng còn lại:       8 - 6 = 2 GiB
Ước lượng time-to-full:   2 / 0,3 ≈ 6,7 giờ

Nếu phải chờ duyệt/sizing/scale 8 giờ:
  Cần cảnh báo NGAY, dù used_memory chỉ 75%.
```

**Không dự báo tuyến tính khi** eviction đã bắt đầu (used_memory có thể ổn định sát trần nhưng `evicted_keys` tăng liên tục), TTL expiration giảm theo chu kỳ hoặc burst traffic biến đổi nhanh. Kết hợp **time-to-full, eviction rate, RDS fallback và per-shard occupancy**.

### 14.2. Counter tăng khi cache warming có phải sự cố?

`expired_keys` tăng theo dự kiến khi TTL đến là bình thường. `evicted_keys` tăng có thể phù hợp với cache thuần túy dùng `allkeys-lru`, nhưng nếu tăng liên tục kèm hit ratio giảm và DB QPS tăng, đó là dấu hiệu capacity/TTL/policy chưa tối ưu. Ngược lại với session store/queue, eviction kể cả một key có thể là vấn đề correctness.

## 15. Cache-aside trong Spring Boot: đọc, ghi và làm mới khóa

**Cache-aside** là mô hình phổ biến cho ứng dụng dùng RDS làm nguồn gốc và Redis/Tair làm bản sao:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Spring Boot
    participant R as Tair/Redis
    participant D as RDS
    C->>A: GET /products/42
    A->>R: GET catalog:product:42
    alt Cache hit
        R-->>A: Cached JSON
        A-->>C: 200 Product
    else Cache miss
        R-->>A: nil
        A->>D: SELECT product WHERE id=42
        D-->>A: Product + version
        A->>R: SET ... EX 300 (+ jitter)
        A-->>C: 200 Product
    end
```

**Một yêu cầu cache miss chưa hẳn là sự cố.** Cần xem số lần cache miss, thời gian tải DB, khả năng tái tạo và số request đồng thời cùng một key.

### 15.1. Spring Boot dependencies và kết nối

Ví dụ Spring Boot 3.x dùng **Spring Data Redis** và Lettuce Redis client được starter quản lý. Maven:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
</dependencies>
```

Cấu hình mẫu:

```yaml
spring:
  data:
    redis:
      host: <TAIR_PRIVATE_ENDPOINT>
      port: 6379
      username: <ACL_USER_IF_REQUIRED>
      password: <FROM_SECRET_MANAGER_AT_RUNTIME>
      timeout: 2s
      connect-timeout: 2s
```

Đây là **placeholder**, không chứa credentials thật và chưa phải production config. Trong production, lấy password từ KMS Secrets Manager/CI secret injection được duyệt, dùng **TLS nếu instance hỗ trợ và policy yêu cầu**, certificate validation, VPC/private endpoint, timeout và pool/cluster topology phù hợp. Nếu Redis client dùng Cluster API mà chỉ cấu hình single endpoint, phải xác minh endpoint proxy/cluster discovery do Alibaba hỗ trợ. Không dùng `spring.redis.*` và `spring.data.redis.*` lẫn lộn giữa các Spring Boot versions mà không xác minh.

### 15.2. Ví dụ Java cache-aside với TTL jitter

```java
// PSEUDOCODE có cú pháp gần với Spring Boot Java.
// Các class Product, ProductRepository, ObjectMapper, lock service và
// exception handling cần khai báo đầy đủ trong ứng dụng thực.
@Service
public class ProductCacheService {
    private final StringRedisTemplate redis;
    private final ProductRepository repository;
    private final ObjectMapper mapper;

    public ProductCacheService(
            StringRedisTemplate redis,
            ProductRepository repository,
            ObjectMapper mapper) {
        this.redis = redis;
        this.repository = repository;
        this.mapper = mapper;
    }

    public Product getProduct(long id) {
        String key = "catalog:product:v2:" + id;
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return mapper.readValue(cached, Product.class);
        }

        // RDS là nguồn có thẩm quyền; query cần đủ timeout.
        Product product = repository.findById(id).orElseThrow();

        // Base TTL 300s, jitter 0..59s giảm đồng hạn.
        long ttlSeconds = 300 + ThreadLocalRandom.current().nextLong(60);
        redis.opsForValue().set(
            key,
            mapper.writeValueAsString(product),
            Duration.ofSeconds(ttlSeconds));

        return product;
    }
}
```

Trong Java thực, `mapper.readValue` và `writeValueAsString` có checked exceptions; cần xử lý và validate serializable schema. Pseudocode cố ý tập trung vào cache logic, không phải code build hoàn chỉnh. **Dữ liệu nhạy cảm** cần được phân loại; không cache profile/permission của người dùng mà không có scoped keys và security review.

### 15.3. Jitter để tránh đồng loạt hết hạn

Nếu 100.000 keys đều được tạo vào 12:00 và `TTL=300`, chúng có thể cùng hết hạn lúc **12:05**:

```text
Fixed TTL:
  expire_at = created_at + 300 s

TTL with jitter:
  expire_at = created_at + 300 s + random(0..60 s)
```

Jitter giúp phân tán miss và expiration cleanup theo thời gian, **không bảo đảm** một hot key duy nhất sẽ không bị stampede. Với keys có expiry pháp lý/authorization chính xác, **không kéo dài TTL quá deadline** chỉ để phân tán; có thể thêm jitter trừ đi/within allowed freshness bounds hoặc dùng cơ chế invalidation riêng.

### 15.4. Cache-aside write path và tính đúng

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Spring Boot service
    participant DB as RDS transaction
    participant CACHE as Tair cache
    C->>S: PUT /products/42
    S->>DB: UPDATE product; COMMIT
    DB-->>S: Commit OK
    S->>CACHE: DEL catalog:product:v2:42
    CACHE-->>S: Key removed
    S-->>C: 200 updated
```

**Invalidate sau khi commit**, không xóa cache trước khi DB transaction có thể rollback. Nếu transaction rollback nhưng cache bị xóa, nhiều clients có thể gây miss không cần thiết; nghiêm trọng hơn, một request đọc/ghi cạnh tranh có thể nạp lại giá trị sai.

Tuy nhiên, **commit DB → DEL cache** cũng có failure window: DB commit thành công nhưng network tới Tair lỗi, cache cũ còn tồn tại tới TTL. Với nghiệp vụ cần correctness:

- Đọc critical từ **primary RDS**, không tin cache làm nguồn duy nhất.
- Dùng transactional outbox để phát **invalidation event sau commit** và retry idempotent.
- Gắn **entity version** vào cache value và từ chối version thấp hơn kỳ vọng.
- Dùng bounded TTL và giám sát invalidation failures.
- Không ghi thẳng cache mới **trước** khi DB commit, vì rollback có thể để cache chứa dữ liệu chưa từng được commit.

### 15.5. Race condition dù đã delete-after-commit

Một trình tự nguy hiểm:

```text
T1: request GET cache miss, bắt đầu SELECT cũ từ DB.
T2: request PUT cập nhật DB, COMMIT, DEL cache.
T3: GET ở T1 nhận kết quả SELECT cũ và SET lại cache.
T4: Cache đang chứa phiên bản cũ cho đến TTL.
```

Giải pháp cần cân nhắc **version checks, write-side invalidation + retry, read consistency và giao thức cache update**. Không khẳng định một câu `DEL sau commit` giải quyết tất cả race/caching consistency. Những tuyến giao dịch cần strong reads nên bypass cache hoặc kiểm version.

## 16. Cache avalanche, breakdown và penetration

Ba thuật ngữ thường bị dùng lẫn nhau nhưng cần xử lý khác nhau:

| Hiện tượng | Nguyên nhân | Dấu hiệu | Biện pháp |
|---|---|---|---|
**Cache avalanche** | Rất nhiều keys hết hạn/bị evict hoặc Tair outage cùng lúc | Cache miss rate + DB QPS tăng đồng loạt | TTL jitter, warm-up, circuit breaker, DB quotas |
**Cache breakdown/stampede** | **Một hot key** hết hạn, nhiều clients đồng thời tính lại | Một key gây spike query nặng | Single-flight/mutex, stale-while-revalidate, prewarm |
**Cache penetration** | Queries cho **keys không tồn tại** thường xuyên bypass cache | DB nhận lượng lớn lookup 404 | Negative caching TTL ngắn, request validation, Bloom filter khi phù hợp |

### 16.1. Vì sao TTL ngắn không tự tốt?

TTL = 1 giây trên một key 10.000 QPS tạo xác suất nhiều requests cùng miss mỗi giây. Nếu mỗi lần miss load một query RDS 200 ms, khi không có chống stampede, hàng trăm queries có thể chạy đồng thời. TTL dài hơn có thể tăng hit ratio nhưng làm stale data; cần **event invalidation** và **single-flight** để tách hai nhu cầu.

### 16.2. Single-flight trong nhiều Pods

`@Cacheable(sync=true)` của Spring Cache có thể giảm truy vấn đồng thời **trong phạm vi implementation cache/CacheManager được dùng**, nhưng không phải hợp đồng mặc định về **distributed lock giữa toàn bộ ACK Pods**. Với nhiều instances, dùng một cơ chế phối hợp được thử riêng:

```mermaid
flowchart TD
    MISS["Nhiều requests cùng miss hot key"]
    LOCK{"Có được lock refill ngắn hạn?"}
    WIN["Winner đọc RDS và SET cache"]
    WAIT["Others backoff ngắn, re-read cache"]
    RET{"Cache đã có chưa?"}
    FALL["Fallback được giới hạn / trả stale có kiểm soát"]
    MISS --> LOCK
    LOCK -- "Có" --> WIN
    LOCK -- "Không" --> WAIT --> RET
    RET -- "Có" --> WIN
    RET -- "Chưa" --> FALL
```

Một mutex ngắn hạn dựa trên `SET key token NX PX milliseconds` có thể giới hạn việc refill. Nhưng lock có **failure cases**: worker hết lease giữa xử lý, lock bị evict, clock/network delays, token cleanup race. Muốn dùng cho dữ liệu nghiêm trọng, cần protocol khóa đúng hoặc hệ thống coordination đáng tin hơn.

### 16.3. Lock release phải kiểm tra token

```lua
-- Script minh họa việc chỉ unlock khi đúng token mình sở hữu.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
```

Không dùng `DEL refill:lock` vô điều kiện: một worker chậm có thể xóa lock **đã được worker khác giành lại** sau khi lease cũ hết hạn. Trong Redis Cluster, Lua keys phải tuân thủ slot rules; kiểm phiên bản và giới hạn scripting của managed service.

### 16.4. Stale-while-revalidate

Nếu sản phẩm cho phép trả catalog cũ thêm 10–30 giây, có thể lưu **soft TTL** (thời điểm nên refresh) bên trong value và **hard TTL** (giới hạn không trả stale) ở Redis:

```json
{
  "sku": 42,
  "price": 100,
  "version": 73,
  "refreshAfterEpochMs": 1790000000000,
  "validUntilEpochMs": 1790000030000
}
```

Khi soft TTL hết nhưng hard TTL còn, app có thể trả dữ liệu cũ và refresh nền duy nhất. **Không dùng stale-while-revalidate cho hạn quyền, thanh toán, tồn kho không được phép stale**. Hard TTL phải được kiểm trong code nếu có yêu cầu nghiêm ngặt; một eviction sớm vẫn khiến key biến mất ngay.

### 16.5. Negative caching cần phân biệt "không có" với "lỗi nguồn"

Cache `NOT_FOUND` cho SKU không tồn tại trong 10 giây có thể ngăn crawler/attacker làm RDS quá tải. Nhưng **RDS timeout không được cache như một kết quả "không tìm thấy"**: có thể biến outage tạm thời thành nhiều phút 404 giả. Hạn negative cache nên ngắn, key chuẩn hóa và có size/cardinality limit để tránh tạo hàng triệu negative keys.

## 17. Cache stampede và kiểm soát tải xuống RDS

Giảm miss không chỉ bằng cache policy mà còn bằng **backpressure**:

1. Giới hạn request đồng thời có thể load DB qua semaphore/bulkhead.
2. Bounded retry và exponential backoff, không cho mọi Pod retry đồng bộ.
3. Circuit breaker riêng cho cache và RDS: khi cache lỗi, bảo vệ DB khỏi thác tải.
4. Prewarm keys hot trước flash sale nhưng không warm toàn bộ keyspace không cần.
5. Chia hot keys thành lớp L1 cache có TTL ngắn + invalidation, nếu business chấp nhận.
6. Đánh giá queue/async computation cho report nặng thay vì GET đồng bộ.

```text
Giả sử:
  Client peak:          20.000 requests/s
  Cache hit ratio:          95%
  Miss requests:         1.000/s

Khi hit ratio giảm còn 70%:
  Miss requests:         6.000/s
  Tải đến backend nguồn có thể tăng khoảng 6×,
  trước khi tính request coalescing/rate limits.
```

**Không phải 1 cache miss luôn bằng 1 RDS query:** app có thể có L1 cache, pagination, shared object refill hoặc query nhiều bảng. Phép tính trên chỉ cảnh báo rủi ro khuếch đại tải khi cache bị mất.

## 18. Thiết kế TTL và retention theo dữ liệu nghiệp vụ

### 18.1. TTL có thể trôi khỏi event source

TTL là giới hạn **tại cache**, không có tác dụng kéo dài hoặc thu hồi nguồn dữ liệu. Nếu token OAuth hết hạn lúc 09:00 nhưng Redis session đặt `EX 3600` từ 08:30, token vẫn **không hợp lệ lúc 09:00**. Không để cache TTL dài hơn **hard expiration của nguồn** đối với authentication/authorization.

### 18.2. Fixed window, sliding window và absolute deadline

| Kiểu | Cơ chế | Phù hợp |
|---|---|---|
Fixed TTL | Tính từ lúc tạo, đọc không gia hạn | Cache catalog, kết quả query |
Sliding TTL | Mỗi lần có hoạt động hợp lệ có thể gia hạn | Session idle timeout (nhưng có absolute max) |
Absolute TTL | Đến deadline cố định bất kể đọc/ghi | Token, voucher expiry, phiên giới hạn tối đa |
Soft/Hard TTL | Refresh sớm, stale tối đa có kiểm soát | Catalog ít nhạy cảm |
Version/invalidation | Cập nhật dữ liệu có event | Product price/feature flags cần cập nhật sớm |

Một session có thể có **idle TTL 15 phút** nhưng **absolute expiry 8 giờ**. Nếu chỉ refresh Redis TTL mỗi lần GET, session active có thể sống vô hạn. Ứng dụng cần lưu absolute deadline và không cho gia hạn vượt ngưỡng.

### 18.3. TTL và giao thức xóa dữ liệu

Đặt TTL cho dữ liệu nhạy cảm giúp giảm thời gian tồn tại trong cache, nhưng **không bảo đảm xóa ngay các bản sao trong backups, replicas hoặc logs**, và không thay thế chính sách retention/compliance. Nếu người dùng yêu cầu xóa dữ liệu, ứng dụng cần xóa ở source of truth, cache, các index/replicas theo thiết kế và tuân thủ luật/quy định liên quan.

### 18.4. Không lưu bí mật hoặc thông tin nhạy cảm vô thời hạn

Không cache raw passwords, permanent AccessKeys, session tokens không mã hóa hay dữ liệu thanh toán nhạy cảm chỉ vì Redis có private endpoint. Áp dụng RAM/VPC/ACL, TLS, secret rotation, encryption/storage policies và least-privilege client; không dùng `KEYS *`/`MONITOR` trên production để vô tình ghi giá trị người dùng vào logs.

## 19. Bảo mật cache Tair và phân quyền từ Alibaba Cloud

| Lớp | Kiểm soát | Liên quan memory/TTL |
|---|---|---|
Network | Private VPC endpoint, SG/whitelist, TLS nếu hỗ trợ | Tránh traffic ngoài ý muốn làm cache churn |
Identity | Tair/Redis ACL user và password qua KMS Secrets Manager | Giảm quyền thực thi `FLUSHALL`/admin |
Cloud IAM | RAM least privilege cho console/API, tách role quản trị | Không để app tự sửa `maxmemory-policy` |
Client command scope | Giới hạn commands theo ACL | App không cần chạy `CONFIG`/`FLUSHALL` |
Data classification | Không chứa dữ liệu nhạy cảm không cần | Eviction có thể không xóa mọi bản sao lưu |
Resource isolation | Cache instance riêng cho workload khác SLA | Ngăn workload ít quan trọng chiếm RAM của session/queue |
Audit | ActionTrail/config history, access logs theo tính năng | Truy vết ai đổi eviction policy/spec |
Operations | Change window và rollback | Thay policy có thể gây evictions hoặc restart |

**Redis DB index và key prefix không phải ranh giới bảo mật mạnh mặc định.** Nếu client có quyền đọc toàn bộ instance, biết prefix khác có thể đủ để xem key khác nếu ACL không giới hạn. Tách môi trường dev/test/prod, trách nhiệm chủ dữ liệu và quyền access. Các công cụ CloudDBA/Offline Key Analysis cũng cần IAM kiểm soát vì có thể lộ **tên keys** chứa định danh nhạy cảm.

## 20. Theo dõi chi phí và tối ưu quy mô cache

Tair managed có chi phí **instance specification (RAM/CPU/architecture/replicas)**, có thể thêm network, proxy, connections, monitoring/logging, backup và chi phí ứng dụng/RDS khi cache miss. Một cache rẻ nhưng hit rate thấp có thể làm tổng chi phí cao hơn vì tăng RDS scale-up và latency.

### 20.1. TCO theo workload

```text
Total monthly architecture cost (khái niệm)
  = Tair instance/replica/shards/proxy
  + Network/VPC/NAT/traffic phụ thuộc kiến trúc
  + Monitoring/logging/backup
  + RDS queries/compute phát sinh do cache miss
  + App CPU/connection usage/engineering overhead
```

Không đưa đơn giá cố định vào bài vì giá theo region/edition, gói và thời điểm. Với workload cache thuần túy, thử `allkeys-lru`/`allkeys-lfu` và nâng spec khi eviction liên tục; với workload không được mất key, bảo đảm noeviction có headroom/alert và backup/HA phù hợp thay vì chỉ tối ưu chi phí RAM.

### 20.2. Ba phương án so sánh

| Phương án | Ưu điểm | Rủi ro/chi phí ẩn |
|---|---|---|
Một instance lớn chứa mọi loại key | Dễ quản lý, có thể tối ưu cost đơn vị | TTL/policy mâu thuẫn, blast radius OOM |
Tách instance cho session/counter và pure cache | Chính sách rõ, bảo vệ correctness | Thêm instance, kết nối, giám sát |
Cluster sharding cho cache lớn | Scale data/QPS theo shard | Skew, per-shard OOM, phức tạp client và resharding |

**Phân vùng dữ liệu rõ theo domain thường đáng giá hơn giảm vài phần trăm RAM** nếu nó ngăn eviction làm mất session, lock hoặc counters quan trọng. Khi tối ưu, tính tổng chi phí downtime và customer experience, không chỉ invoice của Tair.

### 20.3. Scaling không tức thời và có rủi ro

Nâng spec, thêm shard hoặc migration có thể gây failover, connection reset, cold cache, thay endpoint và cần capacity planning. Một số kiến trúc Tair không hỗ trợ đổi loại lưu trữ tại chỗ. Đọc **Change instance configurations**, hỗ trợ version/edition, maintenance impact và rollback trước khi thay. Vì thế không để cache chỉ còn 1% RAM rồi mới mở ticket scale trong giờ cao điểm.

## 21. Quy trình thiết kế TTL và eviction policy cho production

Một thiết kế tốt bắt đầu từ **định nghĩa được điều gì có thể mất** và **phần nào có thể tái tạo**, không bắt đầu bằng chọn `allkeys-lru` chỉ vì được nhắc nhiều trong tài liệu.

### Bước 1 — Kiểm kê data classes và owner

| Thuộc tính | Câu hỏi cần trả lời | Kết quả |
|---|---|---|
Domain | Catalog/session/rate limit/job/leaderboard? | Owner nghiệp vụ và SLO |
Source of truth | Tair là cache hay là nơi lưu duy nhất? | Có được evict không |
TTL semantics | Fixed, sliding, absolute, invalidation? | TTL và phương thức refresh |
Payload size | p50/p95/p99 bytes và key count bao nhiêu? | Memory budget/large key guardrails |
Traffic | Read/write ratio, hot keys, peak QPS? | LRU/LFU/capacity |
Failure policy | Nếu Tair OOM hoặc mất một shard? | DB fallback, error handling |
Security | TTL, PII, quyền và retention? | ACL, KMS, network, audits |
Cost | Tair RAM, RDS miss load, SLA cost? | Spec và budget |

**Khuyến nghị:** tách cache có thể tái tạo khỏi dữ liệu không được mất vào **những instances có eviction policies riêng** nếu budget cho phép. Nếu không thể tách ngay, cần ghi rõ mức rủi ro mất khóa và lộ trình migration, không mặc định safe với `volatile-lru`.

### Bước 2 — Đặt TTL theo freshness budget

- Với catalog, chọn TTL từ mức biến động dữ liệu và đánh đổi RDS cost; thêm **jitter**.
- Với session, TTL phải khớp idle timeout và absolute session expiry.
- Với khóa rate-limit/lock, TTL phải theo **algorithm/lease** chứ không dùng số ngẫu nhiên cho mọi hoạt động.
- Với negative caching, đặt TTL ngắn và giới hạn cardinality.
- Với các khóa đặc biệt không TTL, yêu cầu **lý do rõ** và chủ sở hữu chịu trách nhiệm cleanup.

### Bước 3 — Chọn eviction

```mermaid
flowchart TD
    A["Đánh giá mọi key trong instance"]
    B{"Tất cả keys đều có thể tái tạo?"}
    C{"Keys chỉ được evict khi có TTL?"}
    D["Xem allkeys-lru / allkeys-lfu"]
    E["Xem volatile-lru / volatile-lfu / volatile-ttl"]
    F["Tách workload hoặc dùng noeviction có capacity guardrail"]
    G["Kiểm instance edition có hỗ trợ eviction?"]
    H["Test memory pressure, miss behavior, OOM"]
    A --> B
    B -- "Có" --> D --> G
    B -- "Không" --> C
    C -- "Có, và có đủ eligible RAM" --> E --> G
    C -- "Không" --> F --> G
    G --> H
```

Không chọn `volatile-*` chỉ vì key “quan trọng” không có TTL, nếu dung lượng nhóm quan trọng có thể tăng vô hạn. Policy đó có thể đẩy **cache có TTL vào vòng eviction liên tục**, rồi cuối cùng OOM khi eligible keys cạn.

### Bước 4 — Sizing và headroom theo shard

1. Nạp representative dataset vào **instance test đúng edition/architecture**.
2. Đo `used_memory`, per-key `MEMORY USAGE`, size histogram, command latency, client buffers và fragmentation.
3. Ước lượng peak keys/values, mức tăng ròng, cache warming, traffic khi failover.
4. Tính memory budget **per shard** nếu dùng cluster; tránh hash-tag skew.
5. Đặt cảnh báo với **thời gian đủ để scale**, không chỉ threshold % tĩnh.
6. Xác minh instance/edition hỗ trợ policy, HA, node spec và change procedure.

### Bước 5 — Canaries và rollback

- Áp cấu hình vào test/sandbox, chạy load tương tự peak.
- So sánh hit ratio, evictions/s, expired/s, OOM errors, RDS QPS, p95/p99 và CPU.
- Canaries application traffic ở mức nhỏ nếu kiến trúc cho phép; không sửa cả instance shared production chỉ để thử một tenant.
- Ghi policy ban đầu, window và người phê duyệt; biết revert **Parameter Settings** và backup/config history.
- Sau triển khai, theo dõi cả **mức dùng trung bình lẫn per-shard**, tránh kết luận sớm từ dashboard tổng.

## 22. Runbook khắc phục Tair high memory / OOM / eviction

### 22.1. Trình tự ưu tiên

1. **Phân loại lỗi:** `OOM command not allowed when used memory > maxmemory`, cache miss do expiration, quota/network timeout hay lỗi business serialization?
2. **Xác định node/shard:** xem CloudMonitor `MemoryUsage` và `ShardingMemoryUsage`, node CPU/QPS, logs/alerts; có skew không?
3. **Đo các counters theo delta:** `expired_keys`, `evicted_keys`, `keyspace_hits/misses`, connections, bandwidth.
4. **Đọc policy/spec:** xác minh `maxmemory-policy`, `maxmemory`, edition DRAM/persistent/disk và lịch sử thay đổi.
5. **Tìm nguồn tăng:** big keys, hotkeys, missing TTL, client output buffers, hash tags/data skew, batch import/serialization.
6. **Giảm áp lực tức thời:** rate limit cache fills, throttle background jobs, giảm reporting/cache warming, bật DB backpressure và giữ critical services.
7. **Điều chỉnh có kiểm soát:** xử lý key design/TTL, chọn policy phù hợp, mở rộng instance/shards, hoặc purge expired data trong maintenance window nếu thực sự cần.
8. **Kiểm chứng:** OOM/error-rate giảm; per-shard usage trở lại mức an toàn; hit ratio và RDS load hồi phục; không làm mất keys cần thiết.

```mermaid
flowchart TD
    A["OOM hoặc evictions/s tăng"]
    B{"Chỉ một shard bị đầy?"}
    C["Xem big key, hash tags, skew"]
    D{"expired_keys tăng mạnh?"}
    E["Xem TTL đồng hạn, active cleanup"]
    F{"evicted_keys tăng?"}
    G["Xem maxmemory-policy + eligible keys"]
    H["Xem no-TTL keys, buffers, memory growth"]
    I["Capacity plan / scale / sửa key design"]
    A --> B
    B -- "Có" --> C --> I
    B -- "Không" --> D
    D -- "Có" --> E --> I
    D -- "Không" --> F
    F -- "Có" --> G --> I
    F -- "Không" --> H --> I
```

### 22.2. Bảng triệu chứng, nguyên nhân và xử lý

| Triệu chứng | Nguyên nhân có thể | Điều tra / hành động |
|---|---|---|
Key mất trước TTL | Eviction do `maxmemory-policy` | `evicted_keys` delta, `maxmemory`, policy |
Key hết hạn nhưng RAM không giảm ngay | Active/passive cleanup bất đồng bộ | `expired_keys`, CPU, `hz` và thời gian cleanup |
`TTL` trả `-1` bất ngờ | `SET` ghi đè bỏ TTL, key tạo thiếu expiration | Audit write path, dùng `SET EX`/`KEEPTTL` |
`TTL` trả `-2` | Key không tồn tại; không rõ nguyên nhân | Đối chiếu expired/evicted/DEL/key prefixes |
OOM khi `volatile-lru` dù vẫn có keys | Hầu hết RAM ở no-TTL keys; eligible keys cạn | Key count TTL -1, data classes, tách workload |
OOM dù MemoryUsage trung bình thấp | **Một data shard đầy** | `ShardingMemoryUsage`, big keys/hash tags |
`noeviction` làm SET lỗi | Đạt memory limit | Sizing, giảm data, scale; không chuyển allkeys tùy tiện |
Disk-based Tair không evict | Edition không hỗ trợ eviction | Chọn sizing và retention theo sản phẩm |
Hit rate giảm và DB CPU tăng | Avalanche, stampede hoặc policy quá aggressive | Jitter, lock/coalescing, cache warming, RDS guardrail |
CPU spike đúng lúc midnight | TTL đồng hạn, active expiry, cron cache regeneration | Phân tán TTL/time buckets và rate limit cleanup |
Memory tăng dù key count gần cố định | Value size tăng, buffers, fragmentation | `INFO memory`, big keys, client/replication metrics |
`CONFIG SET` trả `OK` nhưng policy không đổi | Managed Tair bỏ qua update qua Redis command | Console Parameter Settings / API |
Delete big key gây latency | Free allocation main thread, huge data structure | `UNLINK` nếu hỗ trợ, split key, maintenance |
Một key nóng làm node CPU 100% | Hot key concentration | L1 caching, key design, workload-aware replication |
Sau scale cache vẫn miss nhiều | Cold cache, Redis client/TTL/key schema mismatch | Warm-up/canary, traffic versioning, hit metrics |
Metrics không khớp giữa alert và dashboard | Alert shard vs instance average, time aggregation | Xem nodeId, data-node metrics, cùng time window |
Cache không connect được | TLS/VPC/ACL/endpoint/quota | Client logs, SG/whitelist, DNS, auth; không disable TLS bừa |
Ứng dụng trả sai permission sau cache invalidate | Caching authorization quá lâu hoặc race | Bypass cache cho critical path, version + invalidation |

### 22.3. Khi nào cần Purge Data / FlushExpireKeys?

Chỉ khi:

- Có **lượng lớn expired keys tồn tại** khiến memory usage đáng kể.
- Đã kiểm tra rằng workload đủ CPU và có maintenance window.
- Đã duyệt tài nguyên/role, giới hạn tác động và đặt cảnh báo.
- Có phương án kiểm tra sau job và **không** coi đây là replacement cho TTL policy.

Alibaba Cloud có **Purge Data** và OOS scheduled task gọi `FlushExpireKeys`. Đừng chạy công việc quét rộng liên tục vào giờ peak, vì điều này có thể làm latency và CPU xấu đi. `FLUSHALL` **không** là lựa chọn thay thế.

## 23. Bài thực hành: đo TTL, eviction và memory growth an toàn

### 23.1. Mục tiêu

Trong một **Tair/Redis instance test cô lập**:

- Tạo keys có/không TTL và xác nhận lệnh `TTL/PTTL/PERSIST/SET EX`.
- Phân biệt đếm `expired_keys` và `evicted_keys`.
- Đo memory budget thực của 1.000–10.000 entries test.
- Thử các policy theo loại instance được hỗ trợ mà không động tới production.
- Mô phỏng cache miss/breakdown ở mức tải thấp, đo DB fallback.
- Xem CloudMonitor per-shard, CloudDBA large/hot keys, và chi phí sơ bộ.

### 23.2. Điều kiện trước khi thực hành

- Test instance **riêng**, đúng region/edition có policy/commands được hỗ trợ.
- Có RAM/ACL theo least privilege; thay Parameter Settings chỉ bằng role quản trị test.
- Có budget/alert, time window và biết thao tác release test instance.
- Không đưa dữ liệu khách hàng thật hoặc production AccessKey vào các key mẫu.
- Test eviction chỉ nếu dữ liệu trong instance **đều có thể xóa được**; tuyệt đối không giảm giới hạn hay nạp hàng triệu keys trên instance shared.

### 23.3. Lệnh quan sát TTL

```redis
# Trong redis-cli kết nối tới instance TEST:
SET demo:ttl:with-expiry "hello" EX 30
TTL demo:ttl:with-expiry
PTTL demo:ttl:with-expiry

SET demo:ttl:without-expiry "world"
TTL demo:ttl:without-expiry
# Kỳ vọng -1 cho key không TTL.

SET demo:ttl:keep "v1" EX 60
SET demo:ttl:keep "v2"
TTL demo:ttl:keep
# Quan sát TTL bị mất sau SET thường.

SET demo:ttl:keep "v3" EX 60
SET demo:ttl:keep "v4" KEEPTTL
TTL demo:ttl:keep

PERSIST demo:ttl:with-expiry
TTL demo:ttl:with-expiry

DEL demo:ttl:with-expiry demo:ttl:without-expiry demo:ttl:keep
```

Lệnh `DEL` ở cuối chỉ xóa **ba keys demo được biết trước**; không dùng wildcard hoặc xóa keys không thuộc bài lab. Nếu `KEEPTTL` không được hỗ trợ ở phiên bản test, ghi nhận hạn chế và giải thích giải pháp `SET EX` thay thế.

### 23.4. Quan sát memory trước/sau nạp dữ liệu

```redis
INFO memory
INFO stats
INFO keyspace

SET demo:big:json '{"sku":42,"name":"sample","price":100}' EX 120
MEMORY USAGE demo:big:json

TTL demo:big:json
DEL demo:big:json
```

Với nhiều keys, dùng script nạp dữ liệu test đã được review theo batch vừa phải, không để raw credentials trong command. Thay đổi `used_memory` sau 1 key có thể nhỏ hơn độ phân giải/biến động background allocator; đo **đủ số entries** và làm nhiều lần để có kết quả ổn định. Đừng lấy số bytes từ một JSON string rồi tuyên bố đó là memory thực của Redis.

### 23.5. Thử eviction đúng cách

1. Snapshot **Parameter Settings** ban đầu ở test.
2. Xác nhận instance test là DRAM/Redis Open-Source Edition và hỗ trợ `allkeys-lru`/`volatile-lru`; không áp bài test cho disk-based không hỗ trợ.
3. Thêm một nhóm keys **có TTL**, một nhóm **không TTL**, với kích thước nhỏ và tổng RAM không vượt budget test được phê duyệt.
4. Theo dõi `INFO stats` và `INFO memory` trước khi đầy; xác định current policy.
5. Nếu muốn tạo memory pressure, **chỉ** dùng instance nhỏ cô lập, đặt giới hạn số keys/bytes/timeout và chuẩn bị dừng. Không chạy `CONFIG SET maxmemory` trên Tair managed.
6. Khi policy có thể evict, quan sát `delta(evicted_keys)`; kiểm `TTL` của keys đã mất, giải thích vì sao việc đó không đồng nghĩa TTL hết hạn.
7. Đổi sang `noeviction` **trên instance test được cấp phép**, thử ghi thêm một số keys với giới hạn chặt; ghi nhận lỗi OOM khi đầy và **phân tích tại sao queue/lock cần bảo vệ khỏi silent eviction**.
8. Quay lại spec/policy ban đầu; xác minh logs và hóa đơn không còn tải bất thường.

**Không cần cố tạo OOM thật** nếu không có môi trường test độc lập; chỉ đọc metrics và tính toán tác động là một cách hoàn thành an toàn.

### 23.6. Thử jitter và stampede

Trong ứng dụng Spring Boot lab:

- Tạo 1.000 product entries có **TTL cố định 60 giây** và mô phỏng một đợt GET đồng thời vừa phải.
- Đo cache misses, RDS QPS và p95 khi nhiều keys cùng hết hạn.
- Lặp với **TTL 60–90 giây có jitter**; đo miss burst được phân tán thế nào.
- Chọn một hot key và đo số DB queries khi key miss. Bật single-flight và so số query.
- Kiểm một case **negative caching**: sản phẩm không tồn tại trả 404, nhưng RDS timeout không được cache thành 404.
- Thử cập nhật product và invalidate sau DB commit; kiểm rủi ro race condition hoặc version mismatch.

Tuyệt đối không chạy load test vào endpoint RDS/ACK/Redis production; không cố tạo 100.000 QPS nếu quota lab không hỗ trợ.

### 23.7. Mẫu bảng nộp bài

| Hạng mục | Giá trị cần báo cáo |
|---|---|
Instance type/engine/version | DRAM/persistent/disk và chính sách hỗ trợ |
TTL semantics | Kết quả `TTL` = -1/-2/positive và `KEEPTTL` |
Memory baseline | `used_memory`, `maxmemory`, RSS, dataset |
Memory sample | Key count, size distribution, per-entry overhead |
Policy before/after | `volatile-lru`/`allkeys-lru`/`noeviction` trong lab |
Eviction vs expiration | Delta `evicted_keys` / `expired_keys` |
Cluster skew | Per-shard MemoryUsage, hot/big keys |
Cache effectiveness | Hit ratio, miss QPS, RDS QPS, p95/p99 |
TTL jitter | Peak miss QPS trước/sau |
Recovery | Khi cache down, DB được bảo vệ bằng gì |
Security | ACL/private endpoint/TLS, không log secrets |
Cost | Instance memory spec, headroom, RDS savings |

## 24. Những sai lầm phổ biến

| Nhầm lẫn | Giải thích đúng |
|---|---|
“TTL đến là RAM giảm ngay lập tức.” | Expired keys có thể được dọn bởi active/passive expiration bất đồng bộ. |
“Eviction và expiration là một.” | Expiration dựa deadline; eviction dựa memory pressure và policy. |
“Key còn TTL thì không thể mất.” | Eviction có thể loại key trước khi TTL về 0. |
“`TTL -1` nghĩa key không tồn tại.” | `-1` là key **có** nhưng **không TTL**; `-2` mới là không tồn tại. |
“`SET` ghi đè sẽ giữ TTL cũ.” | SET thông thường có thể xóa TTL; dùng `SET EX` hoặc `KEEPTTL` khi phù hợp. |
“`SET` rồi `EXPIRE` chắc chắn atomic.” | Có failure window giữa hai lệnh. |
“`volatile-lru` có thể evict mọi keys.” | Chỉ keys có TTL là eligible. |
“`allkeys-lru` là policy mặc định của mọi Tair.” | DRAM/Redis Open-Source Edition mặc định `volatile-lru`; persistent memory mặc định `noeviction`. |
“Tair disk-based cũng hỗ trợ maxmemory eviction.” | Tài liệu nói eviction **không** hỗ trợ cho ESSD/SSD-based. |
“`noeviction` sẽ giải phóng RAM khi đầy.” | Nó **không evict**, các writes gây thiếu RAM bị lỗi. |
“`volatile-ttl` chỉ xóa key đã hết hạn.” | Nó chọn key có TTL còn ngắn, có thể xóa **trước** hạn. |
“LRU/LFU luôn tìm key chính xác nhất.” | Redis dùng sampling/ước lượng, không exact full-keyspace scan. |
“`CONFIG SET` trả OK nghĩa Tair managed áp cấu hình.” | Cấu hình managed dùng Console/API, lệnh có thể chỉ trả OK vì tương thích. |
“`maxmemory` chỉ cần chỉnh như self-hosted VM.” | Managed maxmemory gắn purchased spec, thay thông qua resize. |
“Tổng cluster RAM còn 40% nên không có shard OOM.” | Eviction/OOM theo từng shard, có thể skew. |
“Prefix trong Redis Cluster luôn phân phối đều.” | Hash tags có thể gom keys vào cùng slot. |
“`used_memory` bằng tổng bytes JSON của values.” | Có key overhead, expiration metadata, allocator, buffers và replication memory. |
“Hit ratio cao nghĩa không cần thêm RAM.” | Hot key/critical miss hoặc shard đầy vẫn gây sự cố. |
“`expired_keys` tăng là cache hết RAM.” | Counter tăng vì TTL cleanup, không chứng minh eviction. |
“Một lần `DBSIZE` đủ sizing memory.” | DBSIZE đếm keys, không đo bytes hoặc skew. |
“Chạy `KEYS *`/`MONITOR` production để tìm big keys.” | Có thể làm nghẽn và lộ dữ liệu; ưu tiên CloudDBA/SCAN có kiểm soát. |
“TTL cố định cho 1 triệu keys không có rủi ro.” | Có thể gây avalanche và CPU spikes đồng thời. |
“`@Cacheable(sync=true)` là distributed lock bất bại.” | Semantics phụ thuộc CacheManager; không mặc định cross-Pod coordination. |
“Đặt lock key rồi `DEL` tự do là an toàn.” | Có thể xóa lock mới của worker khác; kiểm token. |
“Delete cache trước DB commit là luôn đúng.” | Rollback/race có thể làm inconsistent cache; cân nhắc after-commit + version. |
“Cache miss luôn có thể dồn hết RDS mà không sao.” | Avalanche có thể vượt RDS quota/connection pool. |
“Rate-limit counters có thể bị evict như catalog.” | Eviction sớm có thể làm sai hạn mức; tách chính sách. |
“Dùng TTL là tuân thủ chính sách xóa PII.” | TTL không thay retention/backup/log cleanup và auth controls. |
“Scale Redis RAM giải quyết mọi hot key.” | Hot key QPS, network và per-shard CPU có thể vẫn nghẽn. |

## 25. Câu hỏi ôn tập

1. Phân biệt expiration, eviction và explicit deletion trong Redis/Tair.
2. Vì sao một key còn 30 phút TTL vẫn có thể bị loại khỏi Tair?
3. `TTL` trả `-1` và `-2` trong những tình huống nào?
4. Vì sao `SET key value EX seconds` an toàn hơn `SET` rồi `EXPIRE` ở việc đảm bảo luôn có TTL?
5. `KEEPTTL` khác `EXPIRE` gia hạn thế nào?
6. Active và passive expiration khác nhau về thời điểm dọn key?
7. Vì sao expired key đôi khi vẫn chiếm bộ nhớ cho tới lần quét tiếp?
8. `expired_keys` và `evicted_keys` phản ánh hai nguyên nhân gì?
9. So sánh `volatile-lru` và `allkeys-lru` khi có 80% RAM là keys không TTL.
10. Khi nào nên chọn `allkeys-lfu` hơn `allkeys-lru`?
11. `volatile-ttl` có đợi TTL về 0 mới xóa không? Vì sao?
12. Vì sao mặc định của Tair DRAM khác mặc định của persistent memory?
13. Tair ESSD/SSD-based có hỗ trợ eviction không và ảnh hưởng thiết kế ra sao?
14. Vì sao không dùng `CONFIG SET` để thay policy trên Tair managed?
15. Phân biệt `used_memory`, `used_memory_dataset`, `used_memory_rss` và `maxmemory`.
16. Tại sao một triệu keys nhỏ có overhead lớn hơn tổng byte payload?
17. Làm sao 1 shard 96% RAM có thể gây OOM khi instance average chỉ 57%?
18. Hash tag Redis Cluster có thể tạo skew thế nào? Khi nào việc gom slot là cần thiết?
19. Big key và hot key khác nhau về nguyên nhân và biện pháp khắc phục?
20. Hit ratio 88% có đủ kết luận cache khỏe không? Những metric nào còn thiếu?
21. Vì sao metric `ShardingMemoryUsage` quan trọng hơn instance average khi cluster bị lệch?
22. Cache avalanche, stampede và penetration khác nhau ra sao?
23. Tại sao TTL jitter không giải quyết toàn bộ stampede của một key rất nóng?
24. Negative caching cần phân biệt 404 hợp lệ với DB timeout như thế nào?
25. Vì sao single-flight lock cần random owner token và unlock có điều kiện?
26. Lý do invalidation nên xảy ra sau DB commit, và race nào vẫn còn?
27. Vì sao `@Cacheable(sync=true)` không đủ chứng minh cross-Pod distributed single-flight?
28. Có thể bảo đảm Redis cache trả read-after-write tuyệt đối chỉ bằng TTL 1 giây không?
29. Khi policy `noeviction` gây lỗi ghi, hệ thống nên xử lý ứng dụng và capacity như thế nào?
30. Hãy lập bảng điều tra OOM: INFO memory, per-shard metrics, big/hot keys, no-TTL entries, eviction counts.
31. Dựa trên dataset 1.000.000 entries với footprint 1,4 KiB/entry, hãy tính peak×1,5 và headroom 25%.
32. Nếu Redis eviction làm hit ratio giảm từ 95% xuống 70%, RDS QPS có thể tăng theo mô hình đơn giản bao nhiêu lần?
33. Vì sao các khóa session, distributed lock và rate limit không nên dùng chung policy với cache catalog?
34. Phân biệt scale-up, scale-out và sửa hash-tag/key design trong một Tair cluster lệch data.
35. Hãy xây runbook khi `evicted_keys` tăng liên tục, RDS CPU tăng và p99 API xấu đi trong khung flash sale.

## 26. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud/Tair dưới đây được đối chiếu cho bài học tại **tháng 11/2026**; trang có thể đổi tên theo sản phẩm Tair (Redis OSS-compatible), ApsaraDB for Redis và loại instance.

### Tair, TTL, expiration và eviction

- [Alibaba Cloud — Default memory eviction policies for Tair](https://www.alibabacloud.com/help/en/redis/support/how-does-apsaradb-for-redis-evict-data-by-default)
- [Alibaba Cloud — Clear expired keys in Tair](https://www.alibabacloud.com/help/en/redis/support/how-do-i-clear-expired-keys)
- [Alibaba Cloud — Periodically delete expired keys with OOS](https://www.alibabacloud.com/help/en/redis/use-cases/periodically-delete-expired-keys-of-tair-or-redis-through-oos)
- [Alibaba Cloud — Supported Redis Open-Source Edition parameters](https://www.alibabacloud.com/help/en/redis/user-guide/supported-parameters)
- [Alibaba Cloud — Tair parameter support](https://www.alibabacloud.com/help/en/redis/user-guide/parameter-support)
- [Alibaba Cloud — Set/modify instance parameters](https://www.alibabacloud.com/help/en/redis/user-guide/modify-the-values-of-parameters-for-an-instance)
- [Alibaba Cloud — Redis/Tair limits](https://www.alibabacloud.com/help/en/redis/product-overview/limits)
- [Alibaba Cloud — Key expiration and eviction policies](https://www.alibabacloud.com/help/en/redis/key-expiration-and-eviction-policies)

### Dung lượng, large/hot keys và giám sát

- [Alibaba Cloud — Troubleshoot high memory and OOM](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-the-high-memory-usage-of-an-apsaradb-for-redis-instance)
- [Alibaba Cloud — Why memory alerts differ from instance metrics](https://www.alibabacloud.com/help/en/redis/support/why-the-redis-memory-alert-is-inconsistent-with-the-monitored-memory-usage)
- [Alibaba Cloud — Identify large keys and hotkeys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys)
- [Alibaba Cloud — Top Key Statistics](https://www.alibabacloud.com/help/en/redis/user-guide/use-the-real-time-key-statistics-feature)
- [Alibaba Cloud — Offline Key Analysis](https://www.alibabacloud.com/help/en/redis/user-guide/offline-key-analysis)
- [Alibaba Cloud — Database Autonomy Service key analysis](https://www.alibabacloud.com/help/en/das/user-guide/key-analysis)
- [Alibaba Cloud — Tair observability](https://www.alibabacloud.com/help/en/redis/product-overview/observability)
- [Alibaba Cloud — Common latency events](https://www.alibabacloud.com/help/en/redis/user-guide/suggestions-for-handling-common-latency-events)
- [Alibaba Cloud — CloudMonitor 2.0 Redis metrics](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/integrate-redis)
- [Alibaba Cloud — Tair common connection and OOM errors](https://www.alibabacloud.com/help/en/redis/support/common-errors-and-troubleshooting)
- [Alibaba Cloud — View Tair configuration modification history](https://www.alibabacloud.com/help/en/redis/user-guide/view-the-parameter-modification-history)

### Redis/Java tham khảo bổ sung

- [Redis documentation — EXPIRE](https://redis.io/docs/latest/commands/expire/)
- [Redis documentation — TTL](https://redis.io/docs/latest/commands/ttl/)
- [Redis documentation — SET](https://redis.io/docs/latest/commands/set/)
- [Redis documentation — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/)
- [Redis documentation — MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/)
- [Spring Data Redis — Reference Documentation](https://docs.spring.io/spring-data/redis/reference/)
- [Spring Framework — Cache abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)

**Lưu ý khi áp dụng:** các default `volatile-lru/noeviction`, chính sách eviction, lệnh `KEEPTTL`, tham số `hz`, CloudDBA statistics, trạng thái per-shard và cách thay `maxmemory-policy` cần đối chiếu **đúng Tair edition, instance architecture và minor version**. Những số TTL, memory headroom, ngưỡng cảnh báo, giá trị JSON/Java và bài toán load ở đây là **ví dụ học tập**, không phải SLA hay đơn giá cụ thể của Alibaba Cloud.

**Kết luận:** TTL quyết định **khi nào dữ liệu không còn hợp lệ**, eviction policy quyết định **key nào có thể bị loại sớm khi thiếu bộ nhớ**, còn capacity planning và ứng dụng quyết định **mất cache có dẫn tới lỗi nghiệp vụ hay không**. Với Tair trên Alibaba Cloud, cần kết hợp **chọn đúng policy theo edition, xác định dữ liệu nào có thể mất, đặt TTL/invalidation nhất quán, kiểm memory theo từng shard, phòng avalanche/stampede, bảo vệ RDS trước cache miss và đo chi phí thực tế**. Một cache vận hành tốt không chỉ có hit ratio cao, mà còn phải an toàn khi hết RAM, khi key hết hạn đồng loạt và khi node/zone gặp sự cố.
