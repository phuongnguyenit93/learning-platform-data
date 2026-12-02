# Phát hiện rò rỉ khóa và dự báo dung lượng trong Redis

## 1. Mục tiêu bài học và vì sao chủ đề này quan trọng

Redis thường được chọn làm cache, session store, rate limiter, leaderboard và lớp dữ liệu truy cập nhanh nhờ mô hình xử lý trong RAM. Tuy nhiên, tốc độ truy cập không giúp bộ nhớ trở nên vô hạn. Một ứng dụng Java có thể đưa Redis vào trạng thái gần đầy RAM chỉ vì một dòng `SET` thiếu TTL, một Hash tích lũy field mãi không cắt tỉa, hoặc một Stream tiếp tục nhận `XADD` mà không có retention.

Một sự cố phổ biến:

- Redis ban đầu dùng 2 GiB RAM, sau ba tuần tăng lên 7 GiB.
- `DBSIZE` và `INFO keyspace` cho thấy số key tiếp tục tăng.
- Nhiều key có `TTL = -1` dù được thiết kế là cache tạm thời.
- Khi `maxmemory` bị chạm, Redis bắt đầu evict hoặc trả OOM tùy chính sách.
- Đội vận hành tưởng do JVM của service Java “rò rỉ”, nhưng nguyên nhân thật nằm ở vòng đời key và cấu trúc dữ liệu Redis.

Bài thuộc chương **Bộ nhớ và thu hồi** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Bối cảnh học gồm Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering, Java client và chẩn đoán hiệu năng.

Sau khi hoàn thành, người học có thể:

1. Phân biệt **rò rỉ logic key**, **value phình to**, **overhead nội bộ** và **RSS cao do allocator/fragmentation**.
2. Đọc `INFO keyspace`, `INFO memory`, `INFO stats`, `MEMORY STATS`, `DBSIZE` và cấu hình `maxmemory`.
3. Dùng `SCAN`, `TTL`/`PTTL`, `TYPE` và `MEMORY USAGE` để khoanh vùng namespace và key bất thường mà không quét chặn toàn bộ dữ liệu bằng `KEYS *`.
4. Phân biệt **expiration** với **eviction** và hiểu `noeviction`, `allkeys-*`, `volatile-*`.
5. Thiết kế TTL, retention và giới hạn cardinality hợp lý cho session, cache, Hash, Stream, Set, Sorted Set.
6. Xây dựng chuỗi thời gian **số key, bytes, TTL coverage, churn, evictions và RSS** theo namespace/primary.
7. Ước lượng dung lượng tăng trong tương lai từ **key arrival rate, lifetime, kích thước trung bình, mức tăng value và đỉnh tải**.
8. Dự báo thời điểm vượt ngưỡng `maxmemory`/RAM, lập kịch bản theo mùa và headroom cho COW, replication, AOF, client buffers.
9. Viết một chương trình Java/Jedis quan sát Redis và lấy mẫu key có giới hạn.
10. Lập runbook xử lý tăng trưởng bất thường mà không xóa nhầm dữ liệu hoặc phá sự ổn định production.

> **Nguyên tắc xuyên suốt:** số key tăng **không tự chứng minh** lỗi; phải so với vòng đời dữ liệu được thiết kế. Ngược lại, số key ổn định **không loại trừ** rò rỉ bộ nhớ nếu Hash/Stream/JSON value lớn dần hoặc bộ đệm tăng. Dự báo phải đo theo **từng Redis primary/shard và RAM thực của host**, không chỉ tổng dung lượng cluster.

## 2. “Rò rỉ khóa” trong Redis nghĩa là gì?

Khác với rò rỉ bộ nhớ kiểu mất tham chiếu trong ứng dụng native, **rò rỉ khóa (key leak)** ở Redis thường là **lỗi vòng đời dữ liệu ở tầng ứng dụng**:

- Một key đã hết giá trị nghiệp vụ nhưng vẫn tồn tại.
- Một namespace tạo key nhanh hơn tốc độ xóa hoặc expire một cách không có chủ đích.
- Key được ghi mới dưới tên khác trên mỗi request nhưng không có retention.
- Một key duy nhất lưu tập thành viên/entry tăng mãi dù lịch sử cũ không còn cần thiết.
- Những bản sao dữ liệu không còn người sở hữu vẫn được duy trì.

Ví dụ:

```redis
SET cache:product:1001 "{...}"
SET cache:product:1002 "{...}"
SET cache:product:1003 "{...}"
```

Nếu tất cả đều là cache phải tự hết hạn sau 1 giờ, nhưng code chỉ gọi `SET`, dữ liệu có thể ở đó vô hạn đến khi bị evict, xóa thủ công hoặc instance được thay thế.

Trong khi đó:

```redis
SET cache:product:1001 "{...}" EX 3600
```

gắn một vòng đời tối đa theo thời gian cho key.

### 2.1. Bốn loại tăng trưởng phải phân biệt

| Nhóm triệu chứng | Key count | Dung lượng mỗi key | Nguyên nhân gợi ý |
| --- | --- | --- | --- |
| **Leak số lượng key** | Tăng liên tục | Có thể nhỏ | Thiếu TTL/xóa hoặc tên key đổi không kiểm soát |
| **Phình to giá trị** | Gần như không đổi | Tăng mạnh | Hash field, Set member, Stream entry, List/Sorted Set không trim |
| **Overhead/metadata tăng** | Có thể tăng/chững | Không đủ giải thích tổng RAM | Client buffers, script/functions, dictionary, replication, AOF |
| **RSS cao / fragmentation** | Có thể giảm | Dataset đã giảm | Allocator chưa trả bộ nhớ về OS, lịch sử peak hoặc COW |

Không nên định nghĩa leak đơn giản là `used_memory_rss > used_memory`: điều đó có thể do cấu trúc bộ cấp phát RAM, không phải key không bao giờ bị xóa.

### 2.2. Không phải mọi key không TTL đều sai

Một số key chủ ý tồn tại lâu:

- Cấu hình feature flag dùng làm nguồn tra cứu.
- Trạng thái workflow được quản lý bởi vòng đời nghiệp vụ khác.
- Dữ liệu catalog chính thức của service.
- Index, counters tổng hợp hoặc Redis data structure có cơ chế cắt tỉa riêng.

**Leak được xác định bằng việc vi phạm kỳ vọng vòng đời**, không bằng quy tắc “mọi key phải có TTL”.

### 2.3. Phải viết rõ nguồn sự thật

Nếu Redis chỉ là cache của PostgreSQL, có thể áp dụng TTL và eviction. Nếu Redis là nơi duy nhất lưu một Stream nhiệm vụ hoặc token chống trùng, mất key do eviction có thể làm sai nghiệp vụ.

Ngay từ lúc điều tra, cần biết key thuộc loại:

```text
Cache có thể tái tạo?
Session có chính sách hết hạn?
Dữ liệu nghiệp vụ cần bền vững?
Log/queue cần retention và ACK?
Metadata của Redis module?
```

Cùng một thao tác `UNLINK` có thể an toàn với cache hết hạn nhưng nguy hiểm với một key giao dịch.

## 3. Mô hình vòng đời key: tạo → sử dụng → hết giá trị → giải phóng

Một key không nên chỉ có bước “create”:

```text
       Producer/service Java
                 |
             SET / HSET /
          XADD / ZADD / SADD
                 |
                 v
          Key được tạo
                 |
          Được đọc/cập nhật
                 |
        +--------+---------+
        |                  |
     TTL / EXPIRE     Business cleanup
        |                  |
        +--------+---------+
                 |
                 v
           Key bị xóa
                 |
       RAM có thể tái sử dụng
       (RSS chưa chắc giảm ngay)
```

Ở mức thiết kế, mỗi loại key cần trả lời được:

- **Ai tạo?** Service, worker, scheduled job hay consumer?
- **Được tạo khi nào và bao nhiêu lần?** Mỗi user, session, request, tenant, ngày?
- **Ai xóa/cắt tỉa?** TTL của Redis, business workflow, `UNLINK`, `XTRIM`, `ZREMRANGEBYSCORE`?
- **Bao lâu có thể sống?** Phút, giờ, 30 ngày hay vô hạn có chủ đích?
- **Giới hạn tối đa?** Số key, field, entry, member và bytes mỗi tenant?
- **Nguồn có thể phục hồi?** Có thể bỏ key này khi thiếu RAM không?
- **Chứng cứ nào chứng minh cleanup hoạt động?** TTL coverage, retention test, số key ổn định?

Nếu không có câu trả lời cho việc **khi nào dữ liệu thôi tồn tại**, rủi ro leak tăng lên khi traffic và số khách hàng lớn dần.

## 4. Nguyên nhân gây leak phổ biến trong ứng dụng Java

### 4.1. Cache key không có thời hạn

Mẫu dễ gây leak:

```java
// Anti-pattern: mỗi productId tạo một key cache không hạn.
jedis.set("cache:product:" + productId, serializedProduct);
```

Nếu sản phẩm đến rồi không bao giờ được đọc lại, key vẫn tồn tại cho đến khi bị xóa/evict. Mẫu cho cache tạm thời:

```java
// Có thời hạn nếu hợp đồng cache cho phép.
jedis.set("cache:product:" + productId, serializedProduct,
          new redis.clients.jedis.params.SetParams().ex(3600));
```

Điều kiện quan trọng: **TTL 1 giờ không phải phù hợp cho mọi loại cache**. Nó phải theo SLA, tần suất thay đổi và khả năng đọc lại từ nguồn sự thật.

### 4.2. Ghi đè key bằng SET làm mất TTL cũ

Trên Redis, một `SET` thông thường lên key có TTL sẽ **xóa TTL trước đó** nếu không đặt expire hoặc `KEEPTTL` thích hợp.

```redis
SET demo:mem:session:1 "v1" EX 1800
TTL demo:mem:session:1
SET demo:mem:session:1 "v2"
TTL demo:mem:session:1
```

Giá trị `TTL` sau `SET` thứ hai thường là `-1`: key còn tồn tại nhưng không còn thời hạn.

Để giữ TTL khi cập nhật String:

```redis
SET demo:mem:session:1 "v3" KEEPTTL
```

Hoặc đặt TTL mới có chủ đích:

```redis
SET demo:mem:session:1 "v3" EX 1800
```

**Đừng coi mọi lệnh sửa value đều xóa TTL.** Ví dụ `HSET` cập nhật field của một Hash có expire ở mức key thường **không tự xóa TTL của key**. Phải kiểm tra semantics của từng command.

### 4.3. Key name chứa timestamp/requestId không kiểm soát

```text
cache:search:<queryHash>:<currentEpochMillis>
session:login:<userId>:<newUUID>
job:status:<requestUUID>
```

Nếu mỗi request tạo **một tên key mới** mà không expire, cardinality tăng theo số request, chứ không theo số thực thể lâu dài.

Giải pháp có thể là:
- Dùng key ổn định thay vì timestamp nếu bài toán là “latest state”.
- Dùng TTL nếu dữ liệu là kết quả tạm.
- Lưu dữ liệu thành cấu trúc bounded nếu cần tập hữu hạn.
- Đưa log sự kiện sang Stream/broker có retention/cleanup rõ ràng.

### 4.4. Cấu trúc aggregate tăng không giới hạn

```redis
HSET demo:mem:profiles u1 "..."
SADD demo:mem:unique-users u1
ZADD demo:mem:rankings 123 u1
XADD demo:mem:events * type login user u1
```

Số top-level key có thể chỉ tăng 4, nhưng giá trị bên trong tăng theo số field/member/entry:

- `HLEN` đếm field của Hash.
- `SCARD` đếm member của Set.
- `ZCARD` đếm member của Sorted Set.
- `XLEN` đếm entry của Stream.
- `LLEN` đếm phần tử List.

**TTL của key không giới hạn số phần tử trước khi key hết hạn.** Với dữ liệu cần giữ một phần lịch sử, thiết kế trim/remove theo bản chất dữ liệu.

### 4.5. Job đã hoàn tất nhưng marker tồn tại mãi

Ví dụ key `job:result:<uuid>` được tạo cho mỗi lần chạy và không bao giờ xóa. Nếu mỗi ngày có 1 triệu job, kể cả mỗi key chỉ vài trăm byte, bộ nhớ sẽ tăng rất nhanh.

Đặt **retention kết quả** theo nhu cầu truy vấn; với workflow quan trọng, lưu trạng thái hoàn tất ở database bền rồi expire bản cache Redis khi hợp lệ.

### 4.6. TTL bị “làm mới vô hạn” không chủ đích

Một hệ thống sliding-session có thể gọi `EXPIRE` mỗi lần request. Nếu bot hoặc process định kỳ chạm liên tục, key có thể **không bao giờ hết hạn**.

Đây không phải thiếu TTL (`TTL` vẫn luôn dương), nên phép đo “tỷ lệ key có TTL” **không đủ** phát hiện. Có thể cần:
- Tuổi tuyệt đối tối đa (*absolute expiry*) ngoài thời gian idle.
- Trạng thái đăng xuất/thu hồi độc lập.
- Chính sách tối đa một session theo thiết bị.
- Quan sát **key age / creation cohort** ở tầng ứng dụng.

## 5. Quan sát nhanh: INFO keyspace và DBSIZE

Bắt đầu bằng các lệnh nhẹ, chỉ đọc:

```redis
INFO keyspace
DBSIZE
```

Ví dụ `INFO keyspace`:

```text
# Keyspace
db0:keys=1500000,expires=600000,avg_ttl=1220000
```

Diễn giải:
- `keys=1500000`: số key trong DB 0 theo cách Redis thống kê.
- `expires=600000`: số key có expiration metadata.
- `avg_ttl=1220000`: giá trị thống kê TTL trung bình (mili giây), không phải độ tuổi trung bình của key.
- `DBSIZE` trên kết nối tới DB đó trả số key ở DB đang được chọn.

### 5.1. Tỷ lệ TTL coverage

Một chỉ số tham khảo:

\[
TTL\_coverage = \frac{expires}{keys}
\]

Trong ví dụ:

\[
TTL\_coverage = \frac{600000}{1500000} = 40\%
\]

**Không kết luận ngay “60% key leak”.** Nhiều key có thể không cần TTL. Hãy so sánh tỷ lệ thực tế của từng **namespace** với chính sách vòng đời của namespace đó.

### 5.2. INFO keyspace không chỉ rõ prefix nào gây tăng

`INFO keyspace` tập hợp theo DB logic, không theo prefix. Nó không cho biết:
- 100.000 key nào mới xuất hiện.
- Prefix `session:*` hay `cache:*` tăng.
- Kích thước byte của từng key.
- Những field bên trong một Hash phình to.
- Tỷ lệ key có TTL riêng từng tenant.

Cần điều tra bổ sung bằng `SCAN` và lấy mẫu.

### 5.3. DBSIZE không phải số key của toàn Redis Cluster

Ở Redis Cluster, dữ liệu chia theo hash slot. `DBSIZE` hoặc `INFO keyspace` của một node chỉ phản ánh keyspace của **node đó**. Để có số liệu toàn cluster, phải thu thập **từng primary sở hữu slot** và tổng hợp có kiểm soát.

Không cộng cả primary và replica như thể đó là các key khác nhau: cùng key được nhân bản sẽ bị **đếm trùng**.

### 5.4. Snapshot và expiration không tức thời

Redis loại bỏ key hết hạn bằng cơ chế truy cập/lazy và active expiry. Một số key đã qua thời hạn có thể chưa được thu gom ngay trong bộ đếm tại một thời điểm. Một lần chụp `DBSIZE` không phải “ảnh nguyên tử” của toàn bộ key được tạo/expired trong khoảng đo.

Dùng chuỗi thời gian và phép đo trên nhiều mốc để kết luận xu hướng.

## 6. INFO memory: hiểu các lớp chiếm RAM

```redis
INFO memory
MEMORY STATS
MEMORY DOCTOR
```

Một phần output ví dụ:

```text
used_memory:4294967296
used_memory_rss:5368709120
used_memory_peak:4831838208
used_memory_dataset:3590000000
used_memory_overhead:704967296
maxmemory:6442450944
mem_not_counted_for_evict:100663296
mem_fragmentation_ratio:1.25
allocator_frag_ratio:1.08
allocator_rss_ratio:1.05
```

Các giá trị chỉ là minh họa; Redis thực tế có thể trả nhiều metric và khác theo phiên bản.

### 6.1. Các trường cốt lõi

| Trường | Diễn giải |
| --- | --- |
| `used_memory` | Số bytes Redis đã cấp phát qua allocator và đang theo dõi |
| `used_memory_dataset` | Phần bộ nhớ được tính cho dataset theo định nghĩa Redis |
| `used_memory_overhead` | Overhead quản lý dữ liệu và các cấu trúc nội bộ |
| `used_memory_rss` | RAM resident của tiến trình theo quan sát OS |
| `used_memory_peak` | Đỉnh `used_memory` từng ghi nhận |
| `maxmemory` | Ngưỡng policy eviction/OOM đang cấu hình cho Redis instance |
| `mem_not_counted_for_evict` | Bộ nhớ transient như buffer replication/AOF không tính vào so sánh eviction |
| `mem_fragmentation_ratio` | Tỷ lệ RSS so với logical allocated memory; cần thêm chỉ số khác để hiểu |
| `allocator_frag_ratio` | Mức chênh cấp phát/allocator fragmentation |
| `allocator_rss_ratio` | Quan hệ giữa allocator resident pages và allocations |

Một công thức cấu trúc trong `INFO`:

\[
used\_memory\_dataset = used\_memory - used\_memory\_overhead
\]

Đây là phép tách **theo cách Redis định nghĩa**, không có nghĩa có thể lấy đúng `used_memory_dataset` để dự đoán toàn bộ RSS sau một thao tác xóa.

### 6.2. “RSS > used_memory” có nghĩa gì?

Khi key bị xóa, Redis có thể trả allocations cho memory allocator, nhưng allocator **chưa trả trang RAM về OS**. Vì vậy:

```text
Trước khi xóa:
  used_memory = 5 GiB
  RSS         = 5.6 GiB

Sau khi xóa nhiều key:
  used_memory = 3 GiB
  RSS         = 5.3 GiB
```

Dữ liệu Redis đã giảm, nhưng RSS vẫn cao. Đây không tự là “key leak mới”. Bộ cấp phát có thể tái sử dụng những vùng RAM đã giải phóng cho các write sau.

### 6.3. Phân biệt dữ liệu với bộ đệm và overhead

Một số thành phần tiêu tốn RAM ngoài payload ứng dụng:

- Client input/output buffers.
- Replication backlog và replica buffers.
- AOF-related buffers.
- Hash tables/dictionary và metadata quản lý TTL.
- Lua scripts/functions và Redis modules.
- Rehashing overhead.
- Bộ nhớ trong quá trình reshard/migration.
- Copy-on-write pages trong thời gian BGSAVE/AOF rewrite.

**Không đưa toàn bộ RAM resident vào mẫu “average bytes per key”** rồi kết luận mỗi key nặng bằng tổng RSS chia cho số key. Tỷ số đó chứa overhead phụ thuộc topology/traffic.

### 6.4. Vì sao cần MEMORY STATS và MEMORY DOCTOR?

`MEMORY STATS` giúp xem các thành phần chi tiết của memory và fragmentation; `MEMORY DOCTOR` trả lời một số chẩn đoán heuristic. Đây là công cụ hỗ trợ, **không phải bộ xác nhận tự động rằng ứng dụng có hay không có leak**.

Một kết luận nghiêm túc cần so:
- `used_memory_dataset` với số key/size.
- `used_memory_overhead` với client/replication/AOF.
- `used_memory_rss` với peak, allocator fragmentation và RSS thực.
- Thời điểm tăng bộ nhớ với deployment, traffic, TTL/eviction policy.

## 7. TTL và PTTL: phát hiện key không có expiration

Lệnh quan sát:

```redis
TTL key
PTTL key
```

Trong Redis hiện đại:

| Kết quả | `TTL` | `PTTL` |
| --- | --- | --- |
| Key tồn tại, có expire | Thời gian còn lại, **giây** | Thời gian còn lại, **mili giây** |
| `-1` | Key tồn tại nhưng **không có expire** | Giống ý nghĩa |
| `-2` | Key **không tồn tại** | Giống ý nghĩa |

Ví dụ:

```redis
SET demo:mem:cache:1 "{\"id\":1}" EX 60
TTL demo:mem:cache:1
PTTL demo:mem:cache:1

SET demo:mem:persistent:1 "kept"
TTL demo:mem:persistent:1

TTL demo:mem:missing:1
```

Kỳ vọng: cache có TTL dương; key persistent trả `-1`; key không tồn tại trả `-2`.

### 7.1. Phân biệt -1 với -2 trong công cụ điều tra

Một script sai có thể coi mọi giá trị âm là “key không có TTL”. Nhưng `-2` là key đã biến mất, ví dụ bị expire trong lúc SCAN. Điều đó ảnh hưởng mẫu số thống kê.

Khi lấy mẫu:
- `ttl >= 0`: key có expiration tại thời điểm truy vấn.
- `ttl == -1`: key tồn tại và không có expiration.
- `ttl == -2`: key không tồn tại tại thời điểm truy vấn; đếm vào race/disappeared, không kết luận leak.

### 7.2. TTL không phải tuổi của key

Một key có `TTL=3600` có thể vừa được tạo hoặc đã tồn tại một năm nhưng luôn được renew. Redis không tự cấp **creation timestamp** nghiệp vụ cho mọi key.

Muốn phát hiện cohort sống lâu bất thường, đưa `createdAt`/`lastTouchedAt` vào metadata đáng tin hoặc phát hành metrics creation/expiration ở service.

### 7.3. Expire chính sách fixed vs sliding

**Fixed TTL**: key tự hết hạn sau thời gian cố định tính từ khi tạo/ghi.

**Sliding TTL**: hoạt động đọc/ghi nhất định chủ động làm mới thời gian hết hạn.

```text
Fixed:
  created 12:00, TTL 1h -> hết hạn khoảng 13:00

Sliding:
  created 12:00, TTL 1h
  touched 12:50 -> expire mới khoảng 13:50
  touched 13:40 -> expire mới khoảng 14:40
```

Sliding session có thể hợp lệ, nhưng nếu cần tuổi tuyệt đối tối đa, phải có **absolute deadline** độc lập để tránh giữ session vô thời hạn.

### 7.4. Một số lệnh ảnh hưởng TTL

| Thao tác | Hiệu ứng phổ biến ở mức key |
| --- | --- |
| `SET key value EX 3600` | Ghi value và đặt expire |
| `SET key value` | Ghi đè String, **xóa TTL hiện có** |
| `SET key value KEEPTTL` | Ghi và giữ TTL hiện có |
| `EXPIRE key 3600` | Thiết lập/đổi TTL nếu điều kiện đáp ứng |
| `PERSIST key` | Xóa expire, chuyển thành không TTL |
| `HSET hash f v` | Thường cập nhật field mà không tự xóa expire của **key Hash** |
| `RENAME` | TTL đi cùng key được đổi tên |
| `DEL`/`UNLINK` | Loại key, giải phóng dữ liệu theo semantics tương ứng |

Redis còn có tùy chọn `EXPIRE NX/XX/GT/LT` ở các phiên bản hỗ trợ để điều khiển việc đặt/so sánh thời hạn; không áp dụng bừa khi chưa hiểu TTL hiện tại.

### 7.5. Expiration là giới hạn theo key, không thay thế retention bên trong

Một Hash `sessions:tenant42` có TTL 1 năm vẫn có thể phình to nhanh trong 12 tháng. Nếu mỗi session nên hết hạn sau 24 giờ, gộp mọi session vào một Hash mà không cắt field có thể không phù hợp.

Redis có các tính năng expiration cho field ở những phiên bản mới, nhưng **phải kiểm tra phiên bản/API và chính sách vận hành**. Một giải pháp phổ dụng là key riêng theo session có TTL hoặc cấu trúc dữ liệu bounded và cleanup có kiểm soát.

## 8. Expiration khác eviction: đừng nhầm hai bộ đếm

**Expiration** xảy ra khi thời hạn logic của key đã hết. Redis phát hiện/xóa bằng active expiry và khi key được truy cập.

**Eviction** là việc Redis chọn loại key để giải phóng bộ nhớ khi vượt điều kiện quản lý `maxmemory` theo `maxmemory-policy`.

```text
                   Key trong Redis
                        |
                +-------+-------+
                |               |
             TTL hết       Áp lực maxmemory
                |               |
             Expire           Evict
                |               |
          expired_keys       evicted_keys
```

Hai con đường có thể cùng tồn tại và không nên dùng `evicted_keys` làm số key đã hết hạn.

### 8.1. Quan sát số liệu

```redis
INFO stats
```

Các chỉ số thường thấy:

- `expired_keys`: số key đã bị loại do expiration.
- `evicted_keys`: số key bị eviction do áp lực bộ nhớ.
- `keyspace_hits` và `keyspace_misses`: hit/miss theo định nghĩa Redis, không thay trực tiếp hit ratio sản phẩm.
- `total_error_replies` và command error metrics: hỗ trợ chẩn đoán OOM/command failures theo version.

Các bộ đếm tích lũy thường tăng theo thời gian chạy của server. Để đọc tốc độ, phải dùng **chênh lệch theo thời gian** chứ không chỉ một giá trị lớn.

### 8.2. Tốc độ theo phút

Nếu `evicted_keys` tăng từ 1.000 lên 1.600 trong 10 phút:

\[
eviction\_rate = \frac{1600-1000}{10}=60\ \text{keys/phút}
\]

Nhưng nếu số đếm bị reset do restart, phép trừ có thể âm. Hệ thống metrics cần phát hiện reset/đổi primary và dùng `rate` có ngữ nghĩa phù hợp.

### 8.3. Evictions có thể che leak

Khi `allkeys-lru` bật, số key có thể **không tăng nữa** vì Redis evict những key cũ để nhường chỗ cho key mới. Dashboard “DBSIZE ổn định” trong trường hợp này không chứng minh vòng đời key được thiết kế đúng.

Dấu hiệu cần so cùng nhau:
- Key creation rate vẫn cao.
- `evicted_keys` tăng mạnh.
- `used_memory` sát `maxmemory`.
- Hit ratio giảm.
- Latency từ cache miss tăng.
- Nhiều key không TTL trong namespace đáng lẽ tạm thời.

## 9. maxmemory và maxmemory-policy: bộ nhớ có giới hạn

Xem cấu hình hiệu lực:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET maxmemory-samples
```

`maxmemory` là ngưỡng Redis dùng để quyết định eviction/OOM theo chính sách; nó **không phải trần cứng tuyệt đối của RSS/host RAM**.

### 9.1. Các nhóm policy cơ bản

| Policy | Key có thể bị chọn | Ý nghĩa |
| --- | --- | --- |
| `noeviction` | Không chủ động evict key để nhường chỗ | Lệnh cần thêm memory có thể bị từ chối khi thiếu RAM theo policy |
| `allkeys-lru` | Mọi key đủ điều kiện | Lựa chọn gần đúng theo least recently used |
| `allkeys-lfu` | Mọi key đủ điều kiện | Lựa chọn gần đúng theo least frequently used |
| `allkeys-random` | Mọi key đủ điều kiện | Lựa chọn ngẫu nhiên |
| `volatile-lru` | Chỉ key có expiration | LRU gần đúng trên tập volatile |
| `volatile-lfu` | Chỉ key có expiration | LFU gần đúng trên tập volatile |
| `volatile-random` | Chỉ key có expiration | Ngẫu nhiên trên tập volatile |
| `volatile-ttl` | Chỉ key có expiration | Ưu tiên TTL còn lại ngắn |

Một số phiên bản Redis mới có thêm eviction policy/chức năng khác. Không tự giả định danh sách mặc định hoặc availability giữa Redis OSS/Cloud/Enterprise là giống nhau.

### 9.2. volatile-* không có key TTL thì sao?

Nếu memory đã chạm ngưỡng nhưng tập key có TTL không đủ/không có, một `volatile-*` policy có thể **không tìm được key đủ điều kiện** để evict; khi đó một số lệnh ghi cần thêm memory có thể trả OOM.

Do đó, “bật volatile-lru để bảo vệ các key không TTL” **không cứu được hệ thống nếu phần lớn memory bị chiếm bởi key không TTL đang leak**.

### 9.3. allkeys-lru không sửa code sai

Nếu application tạo 1 triệu cache key mới mỗi giờ không cần thiết, `allkeys-lru` có thể giữ RSS trong ngưỡng thông thường nhưng:
- Tăng cache churn.
- Evict dữ liệu đang có ích.
- Giảm hit ratio.
- Tăng tải backend.
- Gây latency và chi phí network.

Sửa **vòng đời dữ liệu** vẫn là ưu tiên trước khi chỉ tăng RAM hoặc đổi policy.

### 9.4. noeviction không có nghĩa mọi write đều thất bại

`noeviction` không xóa key chỉ vì cần nhường chỗ. Khi bộ nhớ bị giới hạn, những thao tác cần cấp thêm memory có thể bị từ chối, nhưng lệnh đọc hay thao tác giảm memory vẫn có thể chạy; behavior cụ thể tùy command/module và Redis version.

Không cài application assumption rằng “đã OOM thì Redis không nhận bất kỳ lệnh nào”. Cần xử lý lỗi đúng lệnh và quan sát memory pressure.

### 9.5. Không đặt maxmemory sát RAM vật lý

Nếu máy có 8 GiB RAM, đặt `maxmemory 8gb` là nguy hiểm. Redis còn cần memory cho:
- Replication/AOF buffers.
- Copy-on-write khi BGSAVE/AOF rewrite.
- Client connections.
- Allocator fragmentation và RSS overhead.
- OS, TLS, module runtime.
- Những biến động peak/rehashing.

Chọn `maxmemory` theo **usable RAM sau headroom**, không phải bằng tổng RAM host.

## 10. Dùng SCAN thay KEYS để tìm namespace bất thường

`SCAN` hỗ trợ duyệt keyspace theo cursor, không giữ khóa toàn bộ dataset như một lần quét `KEYS *` lớn.

```redis
SCAN 0 MATCH "cache:product:*" COUNT 100
```

Redis trả một cursor mới và danh sách key tìm được ở bước đó. Muốn kết thúc full iteration, tiếp tục dùng cursor trả về cho đến khi cursor mới là `0`.

### 10.1. COUNT là gợi ý, không phải LIMIT

`COUNT 100` **không bảo đảm** đúng 100 key/call. Một lần `SCAN` có thể trả:
- Ít hơn 100.
- Nhiều hơn 100.
- Không có key nào dù cursor vẫn khác 0.

Vì vậy, client không được dừng chỉ vì một batch trả danh sách rỗng.

### 10.2. MATCH không giảm tổng chi phí như index prefix

`SCAN ... MATCH "session:*"` không biến Redis keyspace thành B-tree có index riêng cho prefix. Filter có thể được áp dụng sau quá trình duyệt phần keyspace; một prefix hiếm có thể cần rất nhiều lượt SCAN để tìm đủ key.

Với hệ thống lớn, hạn chế nhịp SCAN, chọn giờ thấp tải và đo latency/CPU khi quét.

### 10.3. SCAN không phải snapshot nhất quán

Trong lúc scan, các key có thể được thêm/xóa/expire. Redis cho phép:
- Trả một key nhiều lần.
- Không trả một key thay đổi trong lúc duyệt.
- Một key biến mất trước lệnh `TTL`/`MEMORY USAGE` tiếp theo.
- Kết quả tổng hợp có sai lệch so với một mốc thời gian đơn lẻ.

Khi đếm theo prefix, phải **deduplicate hoặc công bố kết quả là ước lượng theo mẫu**; không dùng kết quả SCAN như bằng chứng kế toán chính xác đến một key trong hệ đang ghi liên tục.

### 10.4. Quét Redis Cluster theo từng primary

Một lệnh `SCAN` chạy trên **một Redis node** chỉ đi qua những key có trong database của node đó, không tự chuyển qua tất cả shard. Với Redis Cluster, cần:
1. Khám phá danh sách primary đang sở hữu slot.
2. Chạy SCAN có giới hạn trên mỗi primary.
3. Gắn số liệu với primary ID, slot ownership và timestamp.
4. Không cộng lại dữ liệu từ replica của cùng primary.
5. Xử lý topology thay đổi trong lúc scan bằng cách đánh dấu kết quả không so sánh trực tiếp hoặc chạy lại có kiểm soát.

### 10.5. Khi nào vẫn dùng KEYS?

`KEYS pattern` có thể hữu ích trên lab nhỏ hoặc trong thao tác đã được kiểm soát với số lượng key cực thấp. Không dùng `KEYS *` theo request HTTP hoặc trong giám sát lặp trên instance nhiều triệu key.

## 11. Lấy mẫu kích thước từng key với MEMORY USAGE

`MEMORY USAGE` cho biết số byte Redis ước tính/đo cho key và value, bao gồm các thành phần allocator/administrative overhead tương ứng.

```redis
TYPE demo:mem:cache:1
MEMORY USAGE demo:mem:cache:1
MEMORY USAGE demo:mem:cache:1 SAMPLES 5
MEMORY USAGE demo:mem:cache:1 SAMPLES 0
```

Với các kiểu nested/aggregate, `SAMPLES` quyết định số phần tử được lấy mẫu. Mặc định thường là 5; `SAMPLES 0` dùng tất cả nested values và có thể gây chi phí cao với một key rất lớn.

### 11.1. MEMORY USAGE khác strlen

Ví dụ:

```redis
SET demo:mem:small "x"
STRLEN demo:mem:small
MEMORY USAGE demo:mem:small
```

`STRLEN` trả 1 byte payload, nhưng `MEMORY USAGE` có thể trả vài chục bytes do metadata, key name và allocation. Những con số cụ thể thay đổi theo phiên bản Redis, allocator và cấu hình.

Do đó, nếu ứng dụng tạo **10 triệu key mỗi key chỉ 1 byte**, RAM vẫn có thể rất lớn do overhead per-key.

### 11.2. SAMPLES 0 không cần cho mọi key trong production

Khi Hash hoặc Stream rất lớn, `SAMPLES 0` có thể đi qua nhiều phần tử và gây latency đáng kể. Quy trình an toàn:
- Lấy mẫu `MEMORY USAGE key` mặc định trước.
- Với nghi ngờ key to, lấy một số key đại diện có giới hạn.
- Chỉ dùng `SAMPLES 0` trong lab hoặc sau khi đánh giá workload, kích thước và cửa sổ chạy.
- Không thực hiện hàng triệu lệnh memory usage trong một pipeline không giới hạn.

### 11.3. MEMORY USAGE không bằng toàn bộ host RSS

Cộng `MEMORY USAGE` cho các key **không phải** công thức hoàn chỉnh cho RSS. Còn có client buffer, replication, allocator fragmentation và bộ nhớ hệ điều hành. Dùng `INFO memory` để đối chiếu.

### 11.4. Kết quả nil không có nghĩa key leak đã được sửa

Nếu key đã expire giữa `SCAN` và `MEMORY USAGE`, lệnh có thể trả nil. Công cụ điều tra phải ghi nhận **disappeared** để tránh chia cho 0, thay vì coi nil=0 byte và suy kích thước trung bình thấp một cách sai lệch.

## 12. Dùng TYPE, OBJECT ENCODING và chiều dài cấu trúc

Một key rất lớn có thể là String hoặc aggregate chứa nhiều phần tử.

```redis
TYPE demo:mem:some-key
OBJECT ENCODING demo:mem:some-key
MEMORY USAGE demo:mem:some-key
```

Sau khi biết loại key, chọn lệnh đo cardinality:

| Redis data type | Lệnh kiểm tra số phần tử/độ dài |
| --- | --- |
| String | `STRLEN key` |
| Hash | `HLEN key` |
| List | `LLEN key` |
| Set | `SCARD key` |
| Sorted Set | `ZCARD key` |
| Stream | `XLEN key` |

Redis có thể tối ưu encoding của cấu trúc nhỏ bằng listpack/intset hoặc cấu trúc compact tùy phiên bản. Khi vượt ngưỡng, encoding có thể thay đổi, làm **bytes mỗi phần tử tăng không tuyến tính**.

### 12.1. Một Hash khổng lồ cũng là memory leak

```redis
HSET demo:mem:customer-index user:1 "..."
HSET demo:mem:customer-index user:2 "..."
HSET demo:mem:customer-index user:3 "..."
HLEN demo:mem:customer-index
MEMORY USAGE demo:mem:customer-index
```

Dù số key vẫn bằng 1, số field có thể tăng vô hạn. Nếu mỗi field chứa trạng thái của một session đã hết hạn nhưng không bị xóa, đây là **value-level leak**.

### 12.2. Stream không có retention mặc định theo ý muốn sản phẩm

```redis
XADD demo:mem:events * type click user u1
XLEN demo:mem:events
```

Nếu không có retention/trim, Stream có thể tăng theo số event. Một lựa chọn (chỉ khi nghiệp vụ chấp nhận mất event cũ):

```redis
XADD demo:mem:events MAXLEN ~ 100000 * type click user u1
```

`~` cho phép trim gần đúng để giảm chi phí. Phải xét pending entries, consumer group và nhu cầu replay trước khi trim; không xóa event chỉ để giảm RAM khi workflow chưa xử lý xong.

### 12.3. Sorted Set cần retention theo thời gian hoặc top-N

```redis
ZADD demo:mem:scores 12 user:1
ZADD demo:mem:scores 13 user:2
ZCARD demo:mem:scores
```

Nếu bài toán chỉ cần 1.000 người xếp hạng cao nhất, cần thiết kế giữ top-N hoặc xóa thành viên cũ theo quy tắc nghiệp vụ (ví dụ `ZREMRANGEBYRANK`, `ZREMRANGEBYSCORE`), không để ZSet lớn theo thời gian vô hạn.

### 12.4. Đừng xóa dữ liệu chỉ vì một key to

Một Hash 500 MiB có thể là index quan trọng. Trước khi trim/remove:
- Xác định owner.
- Xác định người dùng và nghiệp vụ phụ thuộc.
- Kiểm tra AOF/RDB/backup và thời gian khôi phục.
- Đặt rule giữ lại bao nhiêu phần tử.
- Chọn thao tác batch phù hợp để tránh blocking.
- Chạy test so sánh kết quả ứng dụng trước/sau cleanup.

## 13. redis-cli --bigkeys, --memkeys và --keystats

`redis-cli` có các chế độ điều tra keyspace:

```bash
redis-cli -h 127.0.0.1 -p 6379 --bigkeys
redis-cli -h 127.0.0.1 -p 6379 --memkeys
redis-cli -h 127.0.0.1 -p 6379 --keystats
```

Tính năng `--keystats` có trong những phiên bản `redis-cli` mới, không nên giả định mọi binary cũ hỗ trợ. Kiểm tra `redis-cli --help` trên công cụ đang dùng; lệnh chỉ là ví dụ quan sát, không phải lệnh bắt buộc phải chạy.

### 13.1. --bigkeys

Dò các key lớn theo kích thước logic/độ dài của từng data type, và tóm tắt phân bố theo kiểu dữ liệu. Nó giúp phát hiện:
- String dài bất thường.
- Hash có quá nhiều field.
- Set có quá nhiều thành viên.
- Stream/Sorted Set dài bất thường.

### 13.2. --memkeys

Dò kích thước bộ nhớ ước tính theo key, giúp ưu tiên các key chiếm nhiều RAM. Một key có payload ngắn vẫn có overhead lớn; so `--memkeys` với `--bigkeys` sẽ bộc lộ sự khác biệt đó.

### 13.3. --keystats

Ở phiên bản CLI hỗ trợ, cung cấp số liệu phân phối kích thước và key nổi bật, kết hợp góc nhìn số key/kích thước với memory consumption.

### 13.4. Không quét production vô hạn

Các chế độ trên dùng SCAN nhưng vẫn phát sinh **nhiều lệnh**. Với hàng chục triệu key:
- Chạy trong cửa sổ thấp tải, có thông báo vận hành.
- Dùng giới hạn tốc độ, cân nhắc tùy chọn `-i` của redis-cli.
- Dùng credential chỉ đọc phù hợp (một số lệnh cần quyền cao hơn).
- Tránh in key name có PII/token vào log công khai.
- Trên Cluster, công cụ có thể chỉ quét node được kết nối; phải xác minh phạm vi thực của phiên bản CLI.

### 13.5. Không lạm dụng MONITOR và KEYS

`MONITOR` phản ánh stream command và có thể gây overhead/tiết lộ payload nhạy cảm; `KEYS *` có thể chặn Redis trong một khoảng đáng kể nếu keyspace lớn. Để điều tra dài hạn, ưu tiên metrics ứng dụng, snapshot `INFO` và scan theo nhịp kiểm soát.

## 14. Phân loại leak theo namespace và chủ sở hữu

Một Redis dùng chung nhiều service dễ rơi vào tình huống “nobody owns this prefix”:

```text
cache:product:*
session:web:*
rate:login:*
job:result:*
stream:notification:*
analytics:visitor:*
tenant:{id}:*
```

Tạo bảng **key contract**:

| Namespace | Owner | Mục đích | TTL/retention mong đợi | Giới hạn cardinality |
| --- | --- | --- | --- | --- |
| `cache:product:*` | Catalog | Cache dữ liệu sản phẩm | 1 giờ, có invalidation | Theo số sản phẩm truy cập gần đây |
| `session:web:*` | Identity | Session đăng nhập | 30 phút idle + absolute max | Theo số session hợp lệ |
| `rate:login:*` | Auth | Rate limit tạm | Theo cửa sổ rate limit | Theo IP/user/window hợp lệ |
| `job:result:*` | Worker | Kết quả job đã hoàn tất | 24 giờ sau hoàn thành | Theo số job hoàn tất/ngày |
| `stream:notification:*` | Events | Event log | Theo retention/replay SLA | Theo bytes/entries và consumer lag |

**Các con số là ví dụ thiết kế**, không áp mặc định cho dữ liệu thực.

### 14.1. Đếm key theo prefix bằng SCAN

Với một namespace tạm nhỏ:

```redis
SCAN 0 MATCH "session:web:*" COUNT 200
```

Bộ đếm chuẩn phải lặp cursor tới 0, xử lý duplicate và churn. Nếu chỉ lấy một lần `SCAN 0`, đó là **mẫu**, không phải tổng số key của prefix.

### 14.2. Tỷ lệ không TTL theo prefix

Định nghĩa:

\[
noTTL\_rate(prefix)=
\frac{keys\_without\_expire}{existing\_keys\_sampled}
\]

Nếu 90% key `session:web:*` đáng lẽ có TTL 30 phút nhưng 40% mẫu trả `TTL=-1`, đây là tín hiệu mạnh cần điều tra.

Trong khi đó, 100% key `catalog:config:*` không TTL có thể hoàn toàn đúng thiết kế.

### 14.3. Đo theo “cohort ngày tạo”

Nếu producer gắn metadata creation timestamp (ở key riêng, value hoặc metrics):
- Key được tạo ngày D.
- Bao nhiêu phần trăm còn tồn tại sau D+1, D+7, D+30?
- Giá trị trung bình/95th percentile sau mỗi mốc?
- Có những key không bao giờ đi vào cleanup path?

Cohort giúp phát hiện leak **ngay cả khi số key đang ổn định do eviction**.

### 14.4. Chi phí bảo mật và cardinality nhãn metrics

Không đẩy key name, userId, sessionId, requestId hoặc tenantId động vào **label Prometheus** cho mọi key: làm nổ cardinality metrics. Thay vào đó, dùng prefix/owner/type/DB/shard và sampling, bảo vệ PII.

## 15. Phân biệt rò rỉ dữ liệu với fragmentation và bộ đệm

Một bảng điều tra nhanh:

| Triệu chứng | Đọc gì trước | Khả năng cao |
| --- | --- | --- |
| `db0:keys` tăng, TTL coverage thấp | `INFO keyspace` + SCAN prefix/TTL | Quên expire hoặc cleanup |
| `DBSIZE` ổn định, `used_memory_dataset` tăng | MEMORY USAGE, HLEN/XLEN/ZCARD | Aggregate/value phình to |
| `used_memory` giảm, `used_memory_rss` vẫn cao | Peak/allocator RSS/fragmentation | Allocator giữ pages/fragmentation |
| `used_memory_overhead` tăng mạnh | MEMORY STATS, client/replication buffer fields | Overhead, không nhất thiết leak key |
| `evicted_keys` tăng, keys count không đổi | `INFO stats`, maxmemory policy | Eviction che tốc độ tạo key |
| `expired_keys` thấp, số key temporary tăng | TTL coverage và producer metrics | Expiration không được đặt/refresh sai |
| COW/RSS tăng lúc BGSAVE | `INFO persistence`, RSS, fork/COW | Snapshot overhead tạm |
| Một shard đầy, shard khác nhàn | INFO từng primary, hash slot distribution | Skew/hot tenant |

### 15.1. Fragmentation có nhất thiết phải “chữa” không?

Không phải mọi tỷ lệ fragmentation cao là sự cố. Nếu Redis vừa giải phóng nhiều key sau một đỉnh sử dụng lớn, allocator có thể giữ pages để tái sử dụng. Hãy xét:
- RSS tuyệt đối còn trong host budget không?
- `allocator_frag_bytes` và `allocator_rss_bytes` lớn thế nào?
- `used_memory_peak` vừa giảm hay vẫn tăng?
- Có OOM/cgroup limit hoặc latency không?
- RAM còn đủ cho BGSAVE và failover không?

Không restart production chỉ để giảm RSS trên dashboard mà chưa có kế hoạch backup/HA.

### 15.2. Active defragmentation không thay thế việc sửa leak

Redis có tính năng **active defragmentation** ở những build/cấu hình phù hợp. Nó giúp xử lý phân mảnh allocator trong những điều kiện nhất định nhưng có CPU cost; không làm key không TTL tự biến mất và không giảm cardinality của Hash vô hạn.

Khi định dùng, đánh giá hiệu quả qua metrics và load test, không bật chỉ để làm đẹp một ratio.

## 16. Dự báo dung lượng bắt đầu từ hai câu hỏi độc lập

Có hai câu hỏi khác nhau:

1. **Bao nhiêu bytes Redis sẽ cần để lưu dataset theo vòng đời dự kiến?**
2. **Máy chủ/container cần bao nhiêu RAM thực tế để Redis hoạt động an toàn khi có replication, persistence và traffic?**

Câu (1) liên quan cardinality, TTL, size và overhead; câu (2) còn phụ thuộc RSS, fragmentation, COW, client buffers, workload và các tiến trình khác.

```text
       Traffic / unique entities / request rate
                         |
                         v
              Key creation + retention
                         |
                    Key count
                         |
           Average/percentile key memory
                         |
                    Dataset bytes
                         |
           +-------------+--------------+
           |                            |
      Redis overhead                 Growth peaks
           |                            |
           +-------------+--------------+
                         |
                   used_memory
                         |
         Fragmentation / buffers / COW
                         |
                    RSS/host RAM
                         |
                  Capacity plan
```

Đây là mô hình **ước lượng**, không phải hàm Redis có thể tự trả một con số RPO/RAM lý tưởng.

### 16.1. Các đại lượng tối thiểu

| Biến | Đơn vị | Định nghĩa |
| --- | --- | --- |
| `K(t)` | keys | Số key còn tồn tại tại thời điểm t |
| `λ(t)` | keys/giây | Tốc độ tạo key mới |
| `μ(t)` | keys/giây | Tốc độ key bị xóa/expired/evicted |
| `L` | giây | Thời gian sống trung bình có ý nghĩa của key |
| `S` | bytes/key | Kích thước key trung bình theo `MEMORY USAGE` hoặc mẫu đáng tin |
| `M_dataset(t)` | bytes | Dung lượng dataset tính từ cardinality và kích thước |
| `M_overhead(t)` | bytes | Phần quản lý/buffer được Redis đo |
| `M_used(t)` | bytes | `used_memory` trên Redis |
| `M_rss(t)` | bytes | RSS theo OS/`used_memory_rss` |
| `M_limit` | bytes | `maxmemory` hiệu lực theo từng instance |
| `H` | bytes | Headroom RAM cho peak/copy-on-write/OS và safety |

Dấu `t` biểu diễn thời điểm, không phải một lệnh Redis.

### 16.2. Mô hình tăng trưởng key thuần

Trong một khoảng đo ngắn:

\[
\Delta K \approx created\_keys - deleted\_keys - expired\_keys - evicted\_keys
\]

Đây là mô hình kế toán logic. Redis không có một counter chuẩn đơn giản báo chính xác `created_keys` theo prefix. Để đo đúng nguồn tạo, cần instrumentation ở producer hoặc suy từ số key/metrics theo nhiều mốc, lưu ý cập nhật key cũ không làm tăng cardinality.

### 16.3. Khi eviction xảy ra, mô hình nhìn số key có thể sai

Nếu Redis luôn eviction khi đụng maxmemory:

```text
Mỗi phút: tạo 5.000 key
Mỗi phút: evict khoảng 5.000 key

DBSIZE gần như không đổi.
Số key vô ích được tạo vẫn cao.
```

Dự báo chỉ dựa trên `DBSIZE` sẽ bỏ sót vấn đề cache churn và rủi ro hit ratio. Hãy thêm **creation rate từ ứng dụng** và **eviction rate từ Redis**.

## 17. Ước lượng theo “arrival rate × lifetime”

Khi key mới đến với tốc độ ổn định và có thời gian sống hữu hạn, có thể dùng ý tưởng gần với **Little's Law**:

\[
K_{\mathrm{steady}} \approx \lambda \times L
\]

trong đó:
- `λ`: số key mới **duy nhất** mỗi giây.
- `L`: thời gian trung bình một key còn nằm trong hệ.
- `K_steady`: số key tồn tại cùng lúc khi hệ ổn định.

### 17.1. Ví dụ session TTL 30 phút

Giả sử ứng dụng sinh 100 session key mới/giây; mỗi key tồn tại khoảng 1.800 giây và không renew:

\[
K \approx 100 \times 1800 = 180000\ \text{keys}
\]

Nếu mẫu `MEMORY USAGE` cho thấy trung bình 600 bytes/key:

\[
M_{\mathrm{keys}} \approx 180000 \times 600
=108000000\ \text{bytes}
\]

Tức khoảng **108 MB** theo đơn vị thập phân, chưa bao gồm mọi overhead/RSS ngoài key và chưa tính biến động traffic.

### 17.2. Nếu quên TTL?

Cùng tốc độ 100 key/giây, sau bảy ngày:

\[
K_{7d} = 100 \times 7 \times 24 \times 3600
=60480000\ \text{keys}
\]

Với 600 bytes/key:

\[
M_{7d}\approx36.288\ \text{GB}
\]

Trong khi có TTL 30 phút thì chỉ khoảng **108 MB** tại steady state. Đây là lý do một lỗi nhỏ ở vòng đời key có thể tạo khác biệt rất lớn.

### 17.3. Điều kiện cần để dùng công thức

- `λ` là tốc độ **tạo key duy nhất**, không phải tổng số lệnh `SET`.
- Lifetime phải tính cả việc renew TTL.
- Không có eviction đáng kể làm giảm key trước thời điểm expiry trong model.
- Kích thước mỗi key được lấy mẫu tương đối đại diện.
- Traffic phải ổn định đủ lâu để đạt steady state.
- Không có các nhóm khách hàng cực lớn làm độ phân bố lệch mạnh.

Nếu dữ liệu có retention nhiều lớp hoặc tốc độ thay đổi theo giờ, cần mô hình theo cohort/thời gian thay vì chỉ dùng một `λ` bình quân.

## 18. Công thức dự báo memory theo nhiều namespace

Một Redis thực tế có nhiều nhóm key:

\[
M_{\mathrm{dataset}}(t)
\approx
\sum_{i=1}^{n}
K_i(t)\times\overline{S_i}(t)
\]

Trong đó `i` là namespace/type/cohort và `S_i` là memory bytes/key được đo tương ứng.

Ví dụ:

| Namespace | Số key | Bytes/key (trung bình mẫu) | Ước lượng |
| --- | ---: | ---: | ---: |
| `cache:product:*` | 500.000 | 900 | 450 MB |
| `session:web:*` | 200.000 | 650 | 130 MB |
| `rate:login:*` | 300.000 | 110 | 33 MB |
| `job:result:*` | 100.000 | 1.500 | 150 MB |
| **Tổng ước lượng keys** | **1.100.000** | — | **763 MB** |

Cần kiểm chứng so với `used_memory_dataset`, không kỳ vọng khớp tuyệt đối vì:
- Sampling có sai số.
- Các key thay đổi trong lúc scan.
- Một số Redis overhead có thể được phân loại khác.
- Kích thước key phụ thuộc data encoding, allocator, key length, cardinality.
- Một số Redis module/index có memory không quy đổi đơn giản thành per-key của nhóm đã quét.

### 18.1. Kích thước trung bình dễ bị méo bởi key cực lớn

Giả sử:
- 999 key kích thước 100 bytes.
- 1 key kích thước 50 MB.

Median key chỉ 100 bytes, nhưng tổng RAM chủ yếu do **một key**.

Vì vậy, nên theo dõi:
- Mean bytes/key.
- Median/P50.
- P95/P99.
- Top-N keys.
- Tổng bytes theo type/prefix.
- Tổng `MEMORY USAGE` ước lượng (cùng phạm vi sampling).

Không lập dự báo chỉ từ median mà bỏ qua heavy tail.

### 18.2. Phân bố type có thể thay đổi theo sản phẩm

Một lần deploy từ `SET session:<id> JSON` sang một Hash duy nhất `HSET sessions:<id> payload` có thể làm số top-level key giảm mạnh, nhưng kích thước key Hash tăng. So sánh số key trước/sau mà không xem data type là thiếu ngữ cảnh.

## 19. Dự báo tuyến tính từ chuỗi thời gian

Nếu dữ liệu tăng gần tuyến tính trong một cửa sổ ổn định:

\[
g = \frac{M(t_2)-M(t_1)}{t_2-t_1}
\]

với `g` là số bytes tăng **trung bình trên một ngày/giờ**.

Dự báo:

\[
M(t+\Delta t)\approx M(t)+g\times\Delta t
\]

Thời gian đến ngưỡng `T`:

\[
days\_to\_limit \approx \frac{T-M(t)}{g}
\]

chỉ khi `g>0`, `M(t)<T`, và các giả định về trend còn đúng.

### 19.1. Ví dụ năng lực còn lại

Một Redis primary có:
- `maxmemory = 6 GiB`.
- `used_memory` đầu tuần = 3,6 GiB.
- `used_memory` sau 7 ngày = 4,3 GiB.
- Ngưỡng cảnh báo sớm theo policy = 80% maxmemory = 4,8 GiB.

Ước tính tốc độ tăng:

\[
g=\frac{4.3-3.6}{7}=0.1\ \text{GiB/ngày}
\]

Thời gian đến ngưỡng:

\[
days=\frac{4.8-4.3}{0.1}=5\ \text{ngày}
\]

**Kết luận mô phỏng:** nếu xu hướng không đổi và chưa bị eviction/cleanup ảnh hưởng, primary này có thể vượt ngưỡng cảnh báo 80% sau khoảng **5 ngày**.

### 19.2. Vì sao không được báo “5 ngày nữa Redis sẽ crash”?

Vì:
- `maxmemory` không phải RAM vật lý.
- Eviction có thể làm đường used_memory chững lại nhưng làm giảm hit ratio.
- Cleanup/TTL có thể giảm mức tăng.
- Traffic cuối tuần, marketing, release có thể tăng/giảm đột ngột.
- RSS và BGSAVE có thể chạm host OOM **trước** khi used_memory tới maxmemory.
- Cấu hình `noeviction` có thể trả lỗi OOM trước khi process crash.

Dự báo phải nêu rõ **ngưỡng**, **metric**, **phạm vi node**, **assumption** và **confidence**, không đưa một timestamp chính xác giả tạo.

### 19.3. Nếu tốc độ tăng bằng 0 hoặc âm

Không được chia cho 0 hoặc báo một số âm ngày. Cách diễn giải:
- `g=0`: không có xu hướng chạm ngưỡng bằng tuyến tính trong cửa sổ vừa đo.
- `g<0`: memory đang giảm; điều tra xem do TTL, eviction, cleanup hay thay đổi workload.
- Gần ngưỡng dù `g≤0`: vẫn phải đánh giá **peak và headroom**, không kết luận an toàn tuyệt đối.

## 20. Dự báo theo mùa, campaign và tăng trưởng tenant

Một cửa sổ 7 ngày tuyến tính không đủ khi hệ thống có:
- Lưu lượng khác nhau ngày thường và cuối tuần.
- Campaign hoặc flash sale gấp 10 lần traffic.
- Batch import hàng triệu product/user.
- Tenant lớn thêm dữ liệu bất thường.
- Rollout một phiên bản JSON payload dài gấp đôi.
- Tăng retention từ 7 ngày lên 30 ngày.
- Migration từ Hash compact sang encoding khác.
- Cache warming và cold start sau failover.

### 20.1. Ba kịch bản dung lượng

| Kịch bản | Assumption | Cách dùng |
| --- | --- | --- |
| **Base** | Traffic/size hiện tại, TTL vận hành đúng | Ước lượng thông thường |
| **High growth** | Arrival rate tăng 2×, retention giữ nguyên | Dự báo khi mở rộng người dùng |
| **Leak / regression** | 20% namespace temporary mất TTL hoặc size tăng đột biến | Kiểm tra cảnh báo và giới hạn |

Không lấy trung bình ba kịch bản rồi gọi đó là “dự báo an toàn”. Kế hoạch khả dụng phải xét kịch bản xấu phù hợp xác suất/impact.

### 20.2. Ước lượng theo cohort

Với `A_d` là số key tạo ngày d và `p_{d,t}` là tỷ lệ còn tồn tại ngày t:

\[
K_t \approx \sum_{d\leq t} A_d\cdot p_{d,t}
\]

Đây là phương pháp phù hợp khi:
- Key có tuổi sống khác nhau giữa các nhóm.
- Một nhóm được renew TTL thường xuyên.
- Dữ liệu dài hạn có retention 30/90 ngày.
- Chương trình tăng trưởng khách hàng không tuyến tính.

Từ log/metrics ứng dụng, lưu thống kê **đã aggregate**, tránh ghi tên từng session/user nhạy cảm vào hệ thống metrics.

### 20.3. Chọn cửa sổ đo và bất thường

Để làm forecast:
1. Thu memory mỗi 30–60 giây hoặc theo nhịp phù hợp.
2. Aggregate theo giờ/ngày.
3. Tách ngày có deploy, backup, failover, migration.
4. So các ngày cùng giờ/thứ.
5. Dùng slope từ cửa sổ 7/14/30 ngày và so với nhau.
6. Tạo cảnh báo khi slope tăng gấp nhiều lần baseline.
7. Sau phát hiện bất thường, điều tra prefix/type trước khi mở rộng RAM.

Một cách robust là dùng median tốc độ tăng theo ngày và đo độ phân tán, không để một đợt nạp cache ngắn phá toàn bộ xu hướng.

## 21. Tính headroom: maxmemory không phải trần RSS

Hai bất biến cần cân nhắc riêng:

\[
M_{\mathrm{eviction\_accounted}} < maxmemory
\]

và

\[
RSS_{\mathrm{peak}} + COW_{\mathrm{peak}}
+ RAM_{\mathrm{other}} + safety\_margin
< RAM_{\mathrm{available}}
\]

Vế thứ nhất liên quan cơ chế eviction/OOM; vế thứ hai liên quan an toàn host/container khi có background persistence và biến động hệ điều hành.

### 21.1. mem_not_counted_for_evict

Redis có `mem_not_counted_for_evict`, chủ yếu thể hiện một số bộ đệm AOF/replication **không được cộng vào phép tính eviction**.

Một cách diễn giải gần đúng:

\[
M_{\mathrm{eviction\_accounted}}
\approx used\_memory - mem\_not\_counted\_for\_evict
\]

Không phải mọi byte RSS đều được tính trong `maxmemory`, và thành phần này có thể biến động theo write/replication lag. Hãy dùng chính số liệu Redis cung cấp và đánh giá dư địa buffer.

### 21.2. Ví dụ budget RAM host

Giả sử host có 16 GiB RAM:

| Thành phần | Peak giả định |
| --- | ---: |
| Redis process RSS (đã gồm allocations và một số buffers) | 9 GiB |
| Memory tăng thêm khi BGSAVE/AOF rewrite COW | 3 GiB |
| OS, process khác và runtime host | 2 GiB |
| Safety margin | 1 GiB |
| **Tổng yêu cầu** | **15 GiB** |

Với kịch bản này, còn khoảng 1 GiB theo giả định. Nếu memory RSS peak tăng 2 GiB do traffic và COW xảy ra cùng lúc, có nguy cơ OOM.

**Không cộng trùng** replication/client buffers nếu chúng đã nằm trong Redis RSS được dùng ở bảng. COW cần được đo theo process/cgroup và hiện tượng thực tế, không lấy một tỷ lệ cố định cho mọi workload.

### 21.3. Vì sao BGSAVE/AOF rewrite quan trọng?

Redis sử dụng các cơ chế snapshot/rewrite có thể fork process và tạo **copy-on-write pages** khi parent tiếp tục ghi. Với write rate cao, thời gian snapshot lâu, data set lớn hoặc memory sát giới hạn, COW có thể là nguyên nhân vượt RAM vật lý dù `used_memory < maxmemory`.

Quan sát:

```redis
INFO persistence
INFO memory
```

Các trường như `rdb_last_cow_size`/`aof_last_cow_size` có thể hỗ trợ ước lượng theo phiên bản. Cần xem **container cgroup memory** và OS metrics, vì riêng Redis INFO có thể không phản ánh toàn bộ memory của child/host.

### 21.4. Headroom theo peak chứ không theo average

Nếu cao điểm mỗi ngày Redis dùng 9 GiB RSS nhưng đa số thời gian là 5 GiB, sizing theo 5 GiB có thể gây OOM đúng lúc traffic quan trọng nhất.

Dùng P95/P99 hoặc kịch bản peak hợp lý cho memory, đồng thời thêm safety margin và kế hoạch capacity trước khi đến điểm nguy hiểm.

## 22. Redis Cluster: dự báo theo shard, không chỉ tổng RAM

Trong Redis Cluster, mỗi primary phụ trách một tập hash slot; memory và `maxmemory` của các node có thể khác nhau. Một cluster có tổng RAM còn dư vẫn có thể có **một shard đầy trước**.

```text
Primary A: used = 7.5 GiB / maxmemory 8 GiB
Primary B: used = 3.0 GiB / maxmemory 8 GiB
Primary C: used = 2.5 GiB / maxmemory 8 GiB

Tổng đã dùng = 13 GiB trên limit tổng 24 GiB.
Nhưng Primary A đã dùng ~93,75% limit riêng.
```

Nếu chỉ tính trung bình:

\[
\frac{13}{24}\approx54.2\%
\]

bạn có thể kết luận “cluster còn dư nhiều”, trong khi A có thể sớm evict/OOM.

### 22.1. Vì sao lệch giữa shard?

- Hash tags tạo **hot slot** tập trung một tenant.
- Key size khác nhau giữa các slot.
- Một namespace tập trung vào ít primary.
- Reshard vừa chuyển lượng key không cân bằng.
- Một primary có nhiều Redis module/index overhead.
- TTL/retention khác nhau giữa nhóm dữ liệu.
- Lưu lượng làm tăng replication/AOF/client buffers trên một node.

### 22.2. Capacity model per primary

Với mỗi primary `p`, tính:

\[
utilization_p \approx
\frac{used\_memory_p -
mem\_not\_counted\_for\_evict_p}
{maxmemory_p}
\]

Đây là tỷ lệ gần với ngữ nghĩa eviction accounting, nhưng vẫn phải xem RSS và policy thật của node. Với `maxmemory=0`, tỷ lệ này **không áp dụng**; dùng RAM budget thực tế và cấu hình service.

Với toàn cluster, quan tâm:
- **Max utilization across primaries**, không chỉ average.
- Key count và bytes/shard.
- Per-primary growth slope.
- Số slot/shard và mức phân bố bytes/slot.
- Replica headroom và khả năng failover.
- Thời gian khôi phục/reshard nếu phải cân bằng lại.

### 22.3. Đừng cộng replica như shard dữ liệu mới

Replica lưu bản sao dữ liệu của primary. Với bài toán **sức chứa key duy nhất**, chỉ cộng primary. Nhưng với **ngân sách RAM hạ tầng**, phải tính RAM của cả primary và replica, nhất là khi mỗi replica đặt trên host/container riêng.

Ví dụ 3 primary, mỗi primary 6 GiB dataset, mỗi primary 1 replica:
- Keyspace logic ~18 GiB (bỏ qua overhead/variance).
- RAM cho bản sao dữ liệu có thể ~36 GiB trước khi tính overhead và headroom.
- Không dùng 36 GiB làm “sức chứa dataset độc nhất” của cluster.

### 22.4. Failover làm thay đổi công việc và memory

Khi replica được promote:
- Nó nhận role primary và write traffic.
- Buffers/persistence behavior và client count có thể thay đổi.
- Các key mới phân bố theo slot ownership.
- Một node có ít RAM hơn primary cũ có thể không đủ headroom.

Sizing phải bảo đảm **replica có thể chịu tải khi được promote**, không chỉ đủ RAM khi đang phục vụ read nhẹ.

## 23. Thiết kế cảnh báo growth và retention

Thay vì một cảnh báo chung “memory > 80%”, dùng nhiều nhóm tín hiệu:

| Nhóm alert | Metric | Điều cần hành động |
| --- | --- | --- |
| **Dataset growth** | Slope `used_memory_dataset` theo primary | Tìm namespace/type tăng |
| **Key count growth** | Slope `INFO keyspace keys` | Kiểm tra TTL/prefix |
| **TTL drift** | Tỷ lệ `TTL=-1` trong prefix temporary | Truy producer, SET overwrite |
| **Large objects** | P95/P99 `MEMORY USAGE`, `XLEN`, `HLEN` | Trim/retention đúng quy tắc |
| **Eviction pressure** | Rate `evicted_keys`, cache miss ratio | Tối ưu TTL/capacity |
| **Expiration churn** | Rate `expired_keys` | Đánh giá TTL quá ngắn/churn cao |
| **RSS risk** | RSS, COW, fragmentation, cgroup | Cấp RAM, tối ưu allocator/persistence |
| **Cluster skew** | Max per-primary utilization | Rebalance có kiểm soát |
| **Forecast** | Days to warning/limit | Lập kế hoạch capacity |
| **Read/write availability** | OOM responses, latency, error rate | Bảo vệ SLO |

### 23.1. Ví dụ chính sách cảnh báo tham khảo

- **Warning:** eviction accounting >70% maxmemory và slope dự báo còn dưới 14 ngày tới 85%.
- **Critical:** eviction accounting >85% maxmemory hoặc OOM/evictions gây giảm chất lượng rõ rệt.
- **TTL drift:** namespace `session:*` không TTL trên 5% mẫu khi contract yêu cầu mọi session có expire.
- **Aggregate growth:** `XLEN`/`HLEN` vượt giới hạn được owner đặt.
- **RSS risk:** headroom host cho COW peak xuống dưới ngân sách an toàn.

**Các ngưỡng là ví dụ để thảo luận**, không phải mặc định an toàn cho mọi Redis. Cần hiệu chỉnh bằng dữ liệu thực và SLO từng service.

### 23.2. Tách alert ứng dụng và hạ tầng

Một Redis instance 85% memory có thể bình thường khi là cache dự kiến evict; nhưng nếu đang lưu session hoặc job quan trọng, eviction có thể không chấp nhận.

Cùng một metric cần được diễn giải theo:
- `maxmemory-policy`.
- Dữ liệu là cache hay state.
- SLA miss/latency.
- Khả năng failover.
- Headroom COW và cgroup.

### 23.3. Khi metrics reset hoặc node đổi role

Sau restart/failover, bộ đếm tích lũy như `evicted_keys`/`expired_keys` có thể reset. Công cụ forecast phải:
- Theo dõi node ID, role và start time/uptime.
- Nhận diện counter reset.
- Không nối một primary cũ và primary mới thành một series thiếu nhãn.
- Tránh tính slope đột biến giả khi key được full sync/restore.

## 24. Quy trình lấy mẫu key có giới hạn

Nếu không có pipeline quản lý key metadata riêng, có thể dùng một job thăm dò định kỳ:

```text
Tần suất được chọn (ví dụ mỗi vài giờ)
              |
              v
      Discover primary nodes
              |
              v
     INFO memory/keyspace/stats
              |
              v
  SCAN prefix theo từng primary
     giới hạn pages, số keys,
          thời gian và QPS
              |
              v
       TTL + MEMORY USAGE
              |
              v
  Aggregate theo prefix/type
 (không export tên key/token)
              |
              v
     Time-series + forecast
```

### 24.1. Lấy mẫu có giới hạn khác full census

Một **full scan** muốn đi hết cursor tới 0, có thể tốn nhiều thời gian với hàng triệu key. Một **sampled scan** dừng sau N pages hoặc M keys để kiểm soát tải.

Khi báo cáo, cần ghi:
- `sampled_keys`.
- `pages_scanned`.
- `scan_completed` true/false.
- Tỷ lệ key có TTL trong sample.
- Kích thước trung bình/percentile trong sample.
- Prefix/primary/timestamp.
- Giới hạn và khoảng tin cậy nếu có mô hình thống kê.

**Không nhân tỷ lệ mẫu ra toàn cluster một cách thiếu cân nhắc**: các key trả về qua SCAN không phải thiết kế random sampling thống kê lý tưởng, đặc biệt khi chỉ quét phần đầu.

### 24.2. Dedup và expired races

Một key có thể xuất hiện nhiều lần trong SCAN. Với sample bị giới hạn, dùng Set bounded để bỏ trùng, không cần giữ hàng triệu tên key mãi trong RAM của collector.

Khi key đã expire giữa `SCAN` và `TTL`/`MEMORY USAGE`, ghi nhận disappearance thay vì phát báo lỗi giả.

### 24.3. Chọn ACL và quyền truy cập

Job cần quyền đọc `INFO`/`SCAN`/`TTL`/`MEMORY USAGE` tương ứng. Không tự cấp `+@all` hoặc dùng admin password chung; tuân thủ Redis ACL, TLS và bảo vệ credentials. Tên key có thể chứa thông tin nhạy cảm, nên chỉ xuất metrics đã aggregate.

## 25. Java/Jedis: đo memory metrics không sửa dữ liệu

Mã minh họa theo Jedis hiện đại; dùng connection tới Redis lab hoặc đúng primary được phép truy cập. Đây **không phải** Prometheus exporter hoàn chỉnh.

```java
import redis.clients.jedis.Jedis;
import java.util.HashMap;
import java.util.Map;

public final class RedisMemoryInfoProbe {
    static Map<String, String> parseInfo(String source) {
        Map<String, String> result = new HashMap<>();

        for (String line : source.split("\\r?\\n")) {
            if (line.isBlank() || line.charAt(0) == '#') {
                continue;
            }
            int separator = line.indexOf(':');
            if (separator > 0) {
                String name = line.substring(0, separator);
                String value = line.substring(separator + 1);
                result.put(name, value);
            }
        }
        return result;
    }

    static long asLong(Map<String, String> m,
                       String key, long fallback) {
        try {
            return Long.parseLong(m.get(key));
        } catch (RuntimeException error) {
            return fallback;
        }
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            Map<String, String> mem = parseInfo(jedis.info("memory"));
            Map<String, String> stats = parseInfo(jedis.info("stats"));

            long used = asLong(mem, "used_memory", -1);
            long rss = asLong(mem, "used_memory_rss", -1);
            long dataset = asLong(mem, "used_memory_dataset", -1);
            long limit = asLong(mem, "maxmemory", -1);
            long excluded = asLong(
                mem, "mem_not_counted_for_evict", 0);

            System.out.println("used_memory_bytes = " + used);
            System.out.println("rss_bytes = " + rss);
            System.out.println("dataset_bytes = " + dataset);
            System.out.println("maxmemory_bytes = " + limit);
            System.out.println("excluded_for_evict = " + excluded);
            System.out.println("evicted_keys = " +
                stats.getOrDefault("evicted_keys", "unknown"));
            System.out.println("expired_keys = " +
                stats.getOrDefault("expired_keys", "unknown"));

            if (limit > 0 && used >= 0) {
                long accounted = Math.max(0, used - excluded);
                double utilization = (double) accounted / limit;
                System.out.printf("eviction-accounted ratio=%.3f%n",
                    utilization);
            }
        }
    }
}
```

### 25.1. Những điểm phải hoàn thiện cho production

- Dùng kết nối TLS/ACL, timeout và pool đúng chuẩn tổ chức.
- Redis Cluster: probe từng primary/replica theo role, không chỉ một endpoint.
- Thu `INFO keyspace` để biết key count và `expires` của từng DB.
- Thu memory/OS/cgroup metrics để tính headroom RSS/COW.
- Gắn timestamp, node ID, role và phiên bản Redis.
- Lưu counter reset để tính eviction/expiration rates.
- Không dùng `used_memory_rss / maxmemory` như một phép “utilization” duy nhất; chúng phục vụ mục đích khác nhau.

### 25.2. Chú ý parsing INFO

`INFO memory` có những dòng chú thích bắt đầu bằng `#` và các trường được thêm/bớt giữa phiên bản. Parser phải:
- Bỏ dòng rỗng.
- Bỏ heading.
- Chấp nhận field không biết.
- Phân biệt metric thiếu với giá trị thật bằng 0.
- Không ném exception làm healthcheck down nếu một field không tồn tại ở Redis cũ.

## 26. Java/Jedis: SCAN namespace, TTL và MEMORY USAGE có giới hạn

Đoạn code sau minh họa **sample bounded**; nó không cố quét hết Redis vô điều kiện. Các class `ScanParams` và `ScanResult` theo Jedis 5.x+; xác minh API cụ thể khi áp dụng vào dependency thực tế.

```java
import java.util.HashSet;
import java.util.Set;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.ScanParams;
import redis.clients.jedis.resps.ScanResult;

public final class RedisKeyLeakSampler {
    private static final int MAX_PAGES = 50;
    private static final int MAX_KEYS = 300;

    public static void main(String[] args) throws InterruptedException {
        Set<String> seen = new HashSet<>();
        int noTtl = 0;
        int withTtl = 0;
        int disappeared = 0;
        long sumMeasuredBytes = 0;
        int measuredCount = 0;

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            ScanParams params = new ScanParams()
                .match("demo:mem:session:*")
                .count(100);

            String cursor = "0";
            int pages = 0;
            boolean complete = false;

            do {
                ScanResult<String> page = jedis.scan(cursor, params);
                pages++;
                cursor = page.getCursor();

                for (String key : page.getResult()) {
                    if (seen.size() >= MAX_KEYS) {
                        break;
                    }
                    if (!seen.add(key)) {
                        continue;
                    }

                    long ttl = jedis.pttl(key);
                    if (ttl == -2) {
                        disappeared++;
                        continue;
                    }
                    if (ttl == -1) {
                        noTtl++;
                    } else {
                        withTtl++;
                    }

                    Long memory = jedis.memoryUsage(key);
                    if (memory != null) {
                        sumMeasuredBytes += memory;
                        measuredCount++;
                    }
                }

                complete = "0".equals(cursor);
                if (!complete && pages < MAX_PAGES
                        && seen.size() < MAX_KEYS) {
                    // Throttle nhẹ để tránh chạy hết tốc độ.
                    Thread.sleep(20);
                }
            } while (!complete && pages < MAX_PAGES
                    && seen.size() < MAX_KEYS);

            System.out.println("pages=" + pages);
            System.out.println("scanned_unique=" + seen.size());
            System.out.println("complete=" + complete);
            System.out.println("with_ttl=" + withTtl);
            System.out.println("no_ttl=" + noTtl);
            System.out.println("disappeared=" + disappeared);
            System.out.println("measured=" + measuredCount);

            if (measuredCount > 0) {
                double avg = (double) sumMeasuredBytes / measuredCount;
                System.out.printf("avg_memory_usage=%.1f bytes%n", avg);
            }
        }
    }
}
```

### 26.1. Code mẫu không in tên key

Collector ghi aggregate metrics, không in tên session/user. Điều này giảm rủi ro lộ PII/token trong log. Ngay cả khi không in key, quyền Redis ACL của collector vẫn nên giới hạn theo nguyên tắc tối thiểu cần thiết.

### 26.2. Không coi sample là tổng key prefix

`MAX_KEYS=300` là **giới hạn tải và bộ nhớ của job**, không có nghĩa Redis trả ngẫu nhiên 300 key đại diện hoàn hảo. Có thể dùng kết quả để tìm tín hiệu `TTL=-1`, so trend cùng phương pháp, rồi điều tra sâu hơn trong một cửa sổ có kiểm soát.

### 26.3. Mã minh họa chỉ một standalone node

Trên Redis Cluster, `SCAN` và `MEMORY USAGE` ở code trên chỉ áp dụng kết nối cụ thể. Cần chạy sampler với **từng primary**, đồng thời xử lý topology/failover; không gọi `JedisCluster.scan()` theo giả định một cursor sẽ duyệt được toàn cluster.

### 26.4. Các race cần chấp nhận

Nếu key expire sau `PTTL` nhưng trước `MEMORY USAGE`, kết quả memory có thể null. Cần ghi `measuredCount` tách khỏi `withTtl/noTtl` để tránh tính trung bình sai hoặc chia cho 0.

### 26.5. Chi phí SCAN và MEMORY USAGE

Dù không dùng `KEYS *`, job vẫn có thể gây tải nếu hàng trăm instance chạy cùng lúc. Nên đặt **concurrency limit** cho collector, jitter lịch chạy, timeout và circuit breaker khi Redis đang quá tải.

## 27. Java: tính days-to-limit an toàn

Một phép tính có thể dùng ở dashboard:

```java
public final class RedisCapacityForecast {
    /**
     * @param currentGiB current usage measured at same node/policy
     * @param dailyGrowthGiB positive net growth from a stable window
     * @param thresholdGiB target warning threshold (not host crash)
     */
    public static double daysToThreshold(
            double currentGiB,
            double dailyGrowthGiB,
            double thresholdGiB) {

        if (!Double.isFinite(currentGiB)
                || !Double.isFinite(dailyGrowthGiB)
                || !Double.isFinite(thresholdGiB)) {
            throw new IllegalArgumentException("Invalid metric");
        }

        if (currentGiB >= thresholdGiB) {
            return 0.0;
        }

        if (dailyGrowthGiB <= 0.0) {
            return Double.POSITIVE_INFINITY;
        }

        return (thresholdGiB - currentGiB) / dailyGrowthGiB;
    }

    public static void main(String[] args) {
        // 4.3 GiB now, +0.1 GiB/day, warning at 4.8 GiB.
        System.out.println(daysToThreshold(4.3, 0.1, 4.8));
        // Approximately 5.0 days, not an exact failure deadline.
    }
}
```

### 27.1. Tránh dự báo bằng hai điểm dữ liệu nhiễu

Code trên tính đúng công thức, nhưng **đầu vào** phải được xử lý:
- Chọn time window hợp lý.
- Loại counter reset và sai lệch do failover/reshard.
- Không dùng tốc độ tăng âm trong lúc eviction để giả định an toàn.
- Tách peak/seasonality.
- Đặt upper/lower bounds và kịch bản tăng trưởng.
- Đánh giá host RAM/COW chứ không chỉ `maxmemory`.

### 27.2. Dự báo phải tạo hành động

Từ “còn 5 ngày tới ngưỡng” cần chuyển thành:
- Ai chịu trách nhiệm?
- Ưu tiên sửa leak hay thêm RAM?
- Cần nâng quota/shard, tăng số primary hay giảm retention?
- Khi nào cần quyết định trước khi ảnh hưởng SLA?
- Làm sao chứng minh thay đổi đã làm slope giảm?

Một con số forecast không kèm owner, giải pháp và mốc quyết định có ít giá trị vận hành.

## 28. Case study A — Redis session store tăng dần

Một ứng dụng quản lý đăng nhập tạo key:

```text
session:web:<uuid>
```

Yêu cầu nghiệp vụ: mỗi session hết hạn khi idle 30 phút, đồng thời tuyệt đối không giữ lâu hơn 30 ngày kể từ lúc tạo.

### 28.1. Triệu chứng

- Session mới tăng cùng số người dùng.
- `INFO keyspace` cho thấy keys tăng đều mỗi ngày.
- Một phần mẫu `session:web:*` có `PTTL=-1`.
- Những session được truy cập liên tục có TTL dương nhưng tồn tại trên 30 ngày.
- Sau deploy, `used_memory_dataset` tăng nhanh hơn traffic.

### 28.2. Hai nguyên nhân cùng tồn tại

**Nguyên nhân 1:** code `SET` cập nhật dữ liệu session nhưng quên `EX` hoặc `KEEPTTL`, làm key mất expire.

**Nguyên nhân 2:** code renew TTL vô hạn theo hoạt động, nhưng chưa thực thi absolute expiry 30 ngày.

### 28.3. Thiết kế cải tiến

1. Tạo session với TTL theo idle policy.
2. Mọi thao tác update phải có contract rõ về giữ hay đặt lại TTL.
3. Lưu `createdAt` và `absoluteExpiresAt` trong nguồn phù hợp.
4. Không kéo dài TTL vượt absolute deadline.
5. Có chỉ số số session hợp lệ/đã logout/đang chờ cleanup.
6. Kiểm thử `PTTL=-1` là lỗi trong namespace này.
7. Đặt alert cho tỷ lệ no-TTL, cohort quá 30 ngày và slope key count.
8. Khi xử lý session cũ, không xóa production hàng loạt khi chưa xác minh user impact.

### 28.4. Cách xác minh

```redis
SCAN 0 MATCH "session:web:*" COUNT 100
PTTL session:web:known-test-key
MEMORY USAGE session:web:known-test-key
```

Dùng một test key đã biết thuộc môi trường lab; không đoán UUID production hoặc in session key vào log.

## 29. Case study B — Một Stream phình to dù DBSIZE không đổi

Một service nhận log click và ghi:

```redis
XADD stream:clicks * type view product p101
```

Ban đầu `XLEN` = 10.000; sau một tháng = 20.000.000.

Trong thời gian đó:
- `DBSIZE` gần như không đổi.
- `INFO memory used_memory_dataset` tăng liên tục.
- `MEMORY USAGE stream:clicks` tăng mạnh.
- `XLEN stream:clicks` tăng theo số event.

### 29.1. Vì sao TTL trên Stream không đủ?

Nếu key Stream không expire vì ứng dụng luôn cần consumer đọc, đặt TTL 30 ngày cho **cả key** có thể xóa tất cả entry khi hết hạn, bao gồm entry mới vừa ghi. Đó không phải retention “giữ từng event 30 ngày”.

Cần chính sách phù hợp:
- `XTRIM MAXLEN` để giữ tối đa một số entry.
- `XTRIM MINID` để cắt theo Stream ID/threshold.
- `XADD ... MAXLEN ~ ...` nếu độ dài gần đúng được chấp nhận.
- Xem consumer group, pending, replay và số entry chưa xử lý.
- Lưu archive dữ liệu cần audit ở nơi bền phù hợp.

### 29.2. Không trim chỉ để memory giảm

Nếu consumer còn cần entry cũ, trim có thể khiến replay không còn dữ liệu. Redis Streams giúp lưu event nhưng retention do hệ thống tự thiết kế; phải phối hợp với processing guarantees và SLA.

## 30. Case study C — Redis memory giảm nhưng RSS không giảm

Một batch job import 10 triệu key, dùng ~8 GiB Redis `used_memory`. Sau đó xóa 6 triệu key, `used_memory` giảm còn ~4 GiB, nhưng RSS vẫn ~8 GiB.

### 30.1. Không kết luận key leak chỉ từ RSS

Giả thiết có thể là allocator chưa trả pages về OS; Redis có thể tái dùng pages. Kiểm tra:

```redis
INFO memory
MEMORY STATS
```

Quan sát:
- `used_memory` đã giảm?
- `used_memory_dataset` có giảm?
- `used_memory_peak` có cao?
- `allocator_frag_bytes`/`allocator_rss_bytes` ra sao?
- Host/container còn bao nhiêu RAM?
- COW/child process có tồn tại?
- Bộ nhớ có tiếp tục tăng sau workload bình thường không?

### 30.2. Ưu tiên giải quyết rủi ro thật

Nếu RSS 8 GiB trên host 16 GiB, không OOM, allocator tái sử dụng, có thể tiếp tục quan sát. Nếu RSS sát cgroup limit và BGSAVE thường cần COW, cần kế hoạch capacity/defragmentation/tái khởi động có HA và backup, không restart bừa rồi mất dữ liệu.

## 31. Case study D — Cluster tổng RAM dư nhưng một shard đầy

Ba primary Redis Cluster:

```text
A: 7.5 / 8 GiB   (93.75%)
B: 3.0 / 8 GiB   (37.50%)
C: 2.5 / 8 GiB   (31.25%)
```

Một tenant cực lớn tạo hàng triệu key với hash tag cố định:

```text
cache:tenant:{tenant42}:item:<id>
```

Tất cả key cùng hash tag `tenant42` sẽ cùng slot, nên có thể dồn lượng lớn dữ liệu vào một primary.

### 31.1. Tại sao tăng RAM toàn cluster chưa chắc giúp?

Nếu chỉ thêm replica cho A, số bản sao tăng nhưng **keyspace unique không được chia** sang primary khác. Nếu thêm primary mới nhưng không di chuyển slot hoặc đổi key design, tenant42 vẫn có thể tập trung ở A.

Cần:
- Phân tích bytes/slot/tenant.
- Đánh giá khả năng bỏ hash tag nếu không cần multi-key atomicity.
- Hoặc phân phối theo bucket tag phù hợp.
- Reshard/balance có kế hoạch, không xóa/đổi key tùy ý.
- Nhận diện rủi ro hot slot/hot key gây CPU/latency, không chỉ RAM.

### 31.2. Tránh đổi hash tag phá giao dịch

Những thao tác nhiều key trong Redis Cluster thường cần các key cùng slot; đổi hash tag để phân tán có thể làm xuất hiện `CROSSSLOT`. Phải đánh giá yêu cầu transaction/script và cơ chế migration dữ liệu trước khi sửa naming.

## 32. Lab CLI A — quan sát trước khi thay đổi bất cứ key nào

Trên Redis **lab**:

```redis
INFO keyspace
INFO memory
INFO stats
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
DBSIZE
```

Ghi lại:

1. `keys`, `expires`, `avg_ttl` ở DB liên quan.
2. `used_memory`, `used_memory_dataset`, `used_memory_overhead`.
3. `used_memory_rss` và `used_memory_peak`.
4. `mem_not_counted_for_evict`.
5. `maxmemory`, `maxmemory-policy`.
6. `expired_keys`, `evicted_keys`.

**Câu hỏi:** một node có `used_memory=4 GiB`, `rss=6 GiB` và `keys` đang giảm có nhất thiết rò rỉ key không? Vì sao?

## 33. Lab CLI B — dựng lỗi thiếu TTL trên key demo

Chỉ sử dụng key với prefix `demo:mem:*` ở Redis lab; không làm trên production.

```redis
SET demo:mem:session:1 "created" EX 60
TTL demo:mem:session:1

SET demo:mem:session:1 "updated"
TTL demo:mem:session:1

SET demo:mem:session:1 "fixed" EX 60
TTL demo:mem:session:1
```

### 33.1. Kỳ vọng

- Sau `SET ... EX 60`: TTL dương và giảm dần.
- Sau `SET` không option: TTL thành `-1`.
- Sau khi SET kèm EX lần nữa: TTL dương trở lại.

### 33.2. Kiểm tra giữ TTL

```redis
SET demo:mem:session:1 "keep" KEEPTTL
TTL demo:mem:session:1
```

Kỳ vọng TTL được giữ và tiếp tục giảm theo thời gian; đó là một giải pháp cho String update khi chính sách không yêu cầu reset hạn.

### 33.3. Dọn key lab

```redis
UNLINK demo:mem:session:1
```

`UNLINK` giải phóng dữ liệu theo cơ chế không chặn trong nhiều trường hợp; lệnh vẫn **xóa key**, nên chỉ dùng trên key demo đã kiểm soát.

## 34. Lab CLI C — phân biệt key count với value size

Trên Redis lab:

```redis
HSET demo:mem:hash f1 "hello"
HLEN demo:mem:hash
MEMORY USAGE demo:mem:hash

HSET demo:mem:hash f2 "hello world"
HSET demo:mem:hash f3 "a longer value"
HLEN demo:mem:hash
MEMORY USAGE demo:mem:hash

DBSIZE
```

**Kỳ vọng:** số field/bytes của Hash có thể tăng dù số top-level key chỉ là một, trừ những key demo khác.

Một lần đo `MEMORY USAGE` không luôn tăng đúng số byte payload vì encoding/allocation có thể thay đổi theo ngưỡng. Bài học là theo dõi cả **cardinality bên trong**.

Khi kết thúc:

```redis
UNLINK demo:mem:hash
```

## 35. Lab CLI D — SCAN, key type và memory sampling

Trong lab tạo một số key có prefix `demo:mem:scan:*`:

```redis
SET demo:mem:scan:a "short" EX 120
SET demo:mem:scan:b "longer payload" EX 120
HSET demo:mem:scan:c field "value"

SCAN 0 MATCH "demo:mem:scan:*" COUNT 10
TYPE demo:mem:scan:c
MEMORY USAGE demo:mem:scan:c
PTTL demo:mem:scan:c
```

`PTTL demo:mem:scan:c` được kỳ vọng trả `-1` vì Hash demo chưa đặt TTL.

Điều quan trọng:
- Cần dùng cursor trả về để đi hết iteration.
- Không giả định batch đầu có đủ cả ba key.
- Có thể thấy duplicate giữa các batch.
- Không kết luận "không có key" chỉ vì một batch rỗng khi cursor chưa bằng 0.

Dọn lab:

```redis
UNLINK demo:mem:scan:a demo:mem:scan:b demo:mem:scan:c
```

## 36. Lab tính toán capacity: tự làm trên giấy

Cho một service:
- 50 key mới/giây, mỗi key có TTL 1 giờ.
- Average `MEMORY USAGE` = 500 bytes/key.
- Host có `maxmemory=2 GiB`.
- Overhead/other keys hiện đã dùng khoảng 600 MiB trong `used_memory`.
- Traffic có thể tăng gấp 3 trong 1 giờ cao điểm.

### 36.1. Trạng thái bình thường

\[
K = 50 \times 3600 = 180000\ \text{keys}
\]

\[
M = 180000 \times 500 = 90000000\ \text{bytes}
\]

Tức khoảng **90 MB** memory key ước tính.

### 36.2. Cao điểm gấp 3 kéo dài đủ lâu

\[
K_{\mathrm{peak}} = 150 \times 3600 = 540000\ \text{keys}
\]

\[
M_{\mathrm{peak}} = 540000\times500
=270000000\ \text{bytes}
\]

Tức khoảng **270 MB** nếu arrival rate cao kéo dài đủ lâu và key có vòng đời đúng.

### 36.3. Nếu mất TTL trong ba ngày

\[
K_{3d}=50\times3\times24\times3600
=12960000\ \text{keys}
\]

\[
M_{3d}=12960000\times500
=6.48\ \text{GB}
\]

Với lỗi này, 2 GiB maxmemory có thể dẫn đến eviction/oom **trước ba ngày**, tùy policy, overhead và dữ liệu khác. Không dùng phép tính 6,48 GB để khẳng định Redis sẽ luôn đạt đúng giá trị đó dưới giới hạn đang bật.

### 36.4. Câu hỏi bổ sung

1. Nếu `allkeys-lru` bật, `DBSIZE` có còn tăng tới 12,96 triệu key không?
2. Nếu `volatile-lru` bật nhưng các key mới bị mất TTL, Redis có key đủ điều kiện để evict không?
3. Nếu cache dùng trên Redis Cluster với một hot slot, tổng 2 GiB across nodes có giúp shard nóng không?
4. Với BGSAVE, còn phải dự trù loại memory nào ngoài `used_memory`?
5. Tại sao không nên chia `RSS tổng` cho số key để suy kích thước key?

## 37. Runbook: key/memory tăng bất thường trong production

### Bước 1 — Xác định ảnh hưởng và giữ an toàn dữ liệu

- Có OOM response, latency, eviction, failover hay host OOM?
- Redis đang lưu cache hay dữ liệu không thể tái tạo?
- Có `maxmemory-policy` và headroom bao nhiêu?
- Có đang BGSAVE/AOF rewrite, full sync, reshard hay migration?
- RDB/AOF/backup có hoạt động không?
- Redis node/cluster shard nào bị ảnh hưởng?

**Không xóa key theo prefix ngay** khi chưa biết owner, TTL, nghiệp vụ phụ thuộc và khả năng phục hồi.

### Bước 2 — Thu metrics chỉ đọc

```redis
INFO memory
INFO keyspace
INFO stats
INFO persistence
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Thu dữ liệu từ **mọi primary** nếu là Cluster. Gắn timestamp, role và version.

### Bước 3 — Phân loại cơ chế tăng

- `keys↑ + used_memory_dataset↑` → điều tra key cardinality.
- `keys≈ + used_memory_dataset↑` → điều tra Hash/Stream/Set/Sorted Set/value size.
- `used_memory↓ + rss≈` → điều tra allocator/fragmentation.
- `used_memory_overhead↑` → điều tra clients/replication/AOF/modules.
- `evicted_keys↑ + cache miss↑` → điều tra key churn/hit ratio/eviction policy.
- Một shard utilization↑ nhanh → kiểm tra hash tags và skew.

### Bước 4 — Xác định namespace và owner

- Tra key contract.
- Chạy SCAN sampling giới hạn theo prefix/primary.
- Kiểm tra `TTL/PTTL` và phân bố `MEMORY USAGE`.
- Kiểm tra `HLEN/XLEN/ZCARD/LLEN` trên mẫu nghi ngờ.
- So thay đổi gần đây của Java service, schema, traffic, retention.
- Không log key có token/session/PII dưới dạng raw.

### Bước 5 — Chọn hành động giảm rủi ro

| Nguyên nhân | Ưu tiên |
| --- | --- |
| Cache không TTL | Sửa producer để tạo key có TTL; chọn cleanup có kiểm tra |
| SET overwrite xóa TTL | Dùng EX/PX/KEEPTTL theo hợp đồng |
| Aggregate tăng không bound | Thiết kế trim/retention và kiểm tra consumer |
| Hot tenant/shard | Cân bằng hash tag/slot theo kế hoạch |
| Client/AOF/replication buffers | Sửa nguồn backlog/connection/IO, không chỉ xóa key |
| Fragmentation cao | Đo allocator/host RSS, cân nhắc defrag/capacity |
| Load tăng hợp lệ | Tăng capacity/giảm cache scope/cải thiện hit ratio |
| Eviction gây giảm SLA | Đổi chiến lược cache/capacity, không mặc định kéo TTL dài hơn |

### Bước 6 — Cleanup có kiểm soát

Nếu cần loại key thật:
1. Owner chấp thuận mẫu key và phạm vi.
2. Có bản sao/khả năng khôi phục theo mức quan trọng dữ liệu.
3. Ưu tiên sửa producer trước để tránh leak tái diễn.
4. Dùng SCAN có giới hạn, batch nhỏ và hạn mức QPS.
5. Xác minh từng key thuộc tập được phép xóa.
6. Dùng `UNLINK`/`DEL` phù hợp theo kích thước key và version.
7. Theo dõi latency, hit ratio, `expired_keys`/`evicted_keys` và RSS.
8. Có cơ chế dừng/cancel và rollback nghiệp vụ khi có vấn đề.

**Không** chạy `FLUSHALL`/`FLUSHDB` hoặc pipeline `DEL` hàng triệu key trên production để sửa leak mà không có quyền/quy trình.

### Bước 7 — Xác minh sau sửa

- TTL coverage của prefix phù hợp contract.
- Key creation/expiration/churn trở lại cân bằng.
- Growth slope `used_memory_dataset` giảm hoặc vào mức dự kiến.
- `evicted_keys`/OOM rate giảm nếu eviction là vấn đề.
- P95/P99 Redis latency không xấu đi.
- Host RSS/COW headroom vẫn an toàn trong giờ cao điểm.
- Không có side effect nghiệp vụ bị bỏ mất do cleanup.

### Bước 8 — Tạo biện pháp phòng ngừa

- Thêm test TTL/retention trong service Java.
- Thêm owner/schema/TTL cho mọi namespace.
- Cảnh báo tỷ lệ key không TTL vượt contract.
- Giữ dashboard trend theo primary/shard.
- Forecast thời điểm vượt threshold theo nhiều kịch bản.
- Định kỳ audit những prefix ít người dùng nhưng memory lớn.
- Diễn tập khôi phục từ backup/đổi node/failover khi có capacity changes.

## 38. Những hiểu lầm phổ biến

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| Key count tăng tức là leak | False positive khi có thêm user hợp lệ | So với lifecycle/traffic |
| Key count ổn định nghĩa không leak | Bỏ sót Hash/Stream phình to | Theo dõi value cardinality và bytes |
| `TTL=-1` nghĩa key không tồn tại | Bỏ sót no-TTL key | `-1` tồn tại không expire, `-2` không tồn tại |
| `INFO keyspace expires/keys` cho biết chính xác phần key leak | Nhầm key vĩnh viễn hợp lệ | Đo theo prefix contract |
| `avg_ttl` là tuổi của key | Sai mô hình retention | Là thống kê thời gian còn lại |
| `SCAN COUNT 100` trả đúng 100 key | Dừng sai/làm sai thống kê | COUNT là hint, cursor mới xác định kết thúc |
| SCAN chỉ trả mỗi key một lần | Double count | Dedup trong phép đo |
| Một SCAN ở Cluster là toàn keyspace | Thiếu key ở shard khác | SCAN từng primary |
| `MEMORY USAGE` bằng chiều dài payload | Thiếu overhead | Nó tính allocations liên quan key/value |
| `MEMORY USAGE SAMPLES 0` luôn miễn phí | Tăng latency | Có thể đắt với aggregate lớn |
| `used_memory_rss > used_memory` chứng minh leak | Restart thiếu cơ sở | Kiểm tra fragmentation, peak, buffers |
| Giảm used_memory phải giảm RSS ngay | Báo false alert | Allocator có thể giữ pages |
| `maxmemory` là giới hạn RSS cứng | Host OOM khi fork/buffers | Dự trù RSS/COW/OS headroom |
| Bật allkeys-lru là hết leak | Churn và miss cao | Sửa producer/TTL/retention |
| volatile-lru evict mọi key cũ | OOM khi no-TTL chiếm RAM | Chỉ key có expire eligible |
| Eviction giống expiration | Hiểu sai nguyên nhân mất cache | Hai cơ chế khác nhau |
| Chỉ xem tổng Redis Cluster | Bỏ shard nóng | Theo primary utilization |
| Cộng cả replica thành keyspace | Dự báo đôi dữ liệu | Logic dataset tính primary, RAM hạ tầng tính replicas |
| Tăng TTL giúp tiết kiệm RAM | Có thể làm tệ hơn | TTL dài thường giữ key lâu hơn |
| TTL key là retention per-field cho Hash | Hash phình to | Cần giới hạn field/field expiry version phù hợp |
| Stream có consumer group nên tự xóa entry đã ACK | Stream cứ tăng | ACK không đồng nghĩa trim |
| Dùng `KEYS *` để điều tra nhanh | Chặn event loop | SCAN có giới hạn |
| Dùng MONITOR mọi giờ | Giảm performance, lộ payload | Metrics/sampling an toàn |
| Một forecast tuyến tính là SLA cứng | Dự báo sai khi traffic biến động | Kịch bản và confidence |
| Cleanup trước rồi mới sửa producer | Leak tái diễn | Fix lifecycle + đo kết quả |
| Dùng `FLUSHALL` để chữa sự cố | Xóa nhầm dữ liệu quan trọng | Cleanup scoped, duyệt và backup |
| Redis cache và Redis source of truth có cùng policy | Mất dữ liệu nghiệp vụ | Phân loại durability trước eviction |

## 39. Checklist production: kiểm soát leak và capacity

1. **Owner của key:** mỗi prefix có team/service chịu trách nhiệm.
2. **Mục đích key:** cache, session, queue, state hay index?
3. **Vòng đời:** TTL hoặc cleanup/retention có thể kiểm chứng.
4. **Không mặc định mọi key phải có TTL:** xác định ngoại lệ hợp lệ.
5. **Không để SET xóa TTL ngoài ý muốn.**
6. **Có absolute lifetime nếu sliding TTL không được vô hạn.**
7. **Có giới hạn cardinality cho Hash/Stream/ZSet/List/Set.**
8. **Có metrics creation rate và cleanup rate ở producer.**
9. **Thu INFO keyspace/memory/stats theo từng node.**
10. **Theo dõi cả used_memory_dataset và used_memory_overhead.**
11. **Theo dõi RSS, allocator fragmentation và peak.**
12. **Dự trù headroom cho replica/AOF/client buffers và COW.**
13. **Kiểm tra maxmemory-policy đúng với giá trị dữ liệu.**
14. **Tách evicted_keys và expired_keys.**
15. **Không lạm dụng SCAN/KEYS/MONITOR trên production.**
16. **Mọi sampler có giới hạn keys/pages/QPS/duration.**
17. **Công cụ quan sát dùng ACL read-only phù hợp.**
18. **Không xuất raw session/token key vào telemetry.**
19. **Theo dõi mean, P95/P99 và top-N key sizes.**
20. **Có forecast slope theo 7/14/30 ngày và kịch bản peak.**
21. **Có ngưỡng memory headroom theo host/container.**
22. **Với Cluster, dự báo theo primary và xét shard skew.**
23. **Replica đủ RAM khi được promote thành primary.**
24. **Có phát hiện restart/metrics counter reset.**
25. **Có test TTL/retention khi deploy producer Java.**
26. **Có load test encoding/cardinality với dữ liệu đại diện.**
27. **Không xóa dữ liệu quan trọng để chữa leak khi chưa có backup.**
28. **Có quy trình cleanup scoped, batch và dừng được.**
29. **Có kiểm chứng sau sửa bằng slope, eviction và SLO.**
30. **Có người phụ trách capacity và thời hạn ra quyết định.**

## 40. Câu hỏi tự đánh giá

1. Key leak khác memory fragmentation ở điểm nào?
2. Vì sao số key không đổi nhưng `used_memory_dataset` vẫn tăng?
3. `INFO keyspace` trả `keys`, `expires`, `avg_ttl` có ý nghĩa gì?
4. `TTL=-1` khác `TTL=-2` thế nào?
5. Vì sao `SET` thông thường có thể làm mất TTL cũ?
6. `KEEPTTL` giải quyết trường hợp nào và không giải quyết gì?
7. Một key session luôn có TTL dương có thể vẫn vi phạm absolute lifetime không?
8. Tại sao `SCAN COUNT 100` không phải giới hạn 100 key?
9. SCAN có thể trả duplicate hoặc bỏ sót key khi nào?
10. `MEMORY USAGE` có tính overhead key/value không?
11. Vì sao `SAMPLES 0` cần thận trọng với Hash/Stream lớn?
12. `HLEN`, `XLEN` và `ZCARD` giúp phát hiện vấn đề nào?
13. `evicted_keys` và `expired_keys` khác nhau thế nào?
14. Khi `allkeys-lru` khiến DBSIZE ổn định, key leak còn có thể tồn tại không?
15. Với `volatile-lru`, key không TTL có đủ điều kiện bị eviction không?
16. Vì sao maxmemory không phải trần RAM vật lý?
17. Tại sao BGSAVE có thể gây OOM dù used_memory nhỏ hơn maxmemory?
18. Nếu 100 key mới/giây có TTL 1.800 giây, steady-state cardinality là bao nhiêu?
19. Công thức ước lượng dataset theo nhiều prefix là gì?
20. Khi nào dự báo tuyến tính không còn hợp lệ?
21. Vì sao phải đo P95/P99 key size, không chỉ trung bình?
22. Một cluster tổng memory thấp nhưng một shard 95% có nguy hiểm không?
23. Có nên cộng cả replica vào key count logic của Cluster không?
24. Java scanner bounded có chứng minh tỷ lệ no-TTL chính xác cho toàn cluster không?
25. Làm thế nào đưa kết quả forecast thành hành động trước khi SLO bị ảnh hưởng?

## 41. Tài liệu tham khảo chính thức

- Redis — [INFO](https://redis.io/docs/latest/commands/info/): `memory`, `keyspace` và `stats`, cùng các trường `used_memory_dataset`, `used_memory_rss`, `expired_keys`, `evicted_keys`.
- Redis — [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/): đo allocation của key/value, `SAMPLES` cho aggregate.
- Redis — [MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/): memory breakdown và fragmentation.
- Redis — [MEMORY DOCTOR](https://redis.io/docs/latest/commands/memory-doctor/): heuristic chẩn đoán memory.
- Redis — [SCAN](https://redis.io/docs/latest/commands/scan/): duyệt keyspace incremental, COUNT/MATCH và giới hạn snapshot.
- Redis — [TTL](https://redis.io/docs/latest/commands/ttl/) và [PTTL](https://redis.io/docs/latest/commands/pttl/): expiration và giá trị `-1`/`-2`.
- Redis — [SET](https://redis.io/docs/latest/commands/set/): `EX`, `PX`, `KEEPTTL` và ảnh hưởng của overwrite.
- Redis — [EXPIRE](https://redis.io/docs/latest/commands/expire/): đặt hạn sử dụng key.
- Redis — [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): `maxmemory`, chính sách eviction, `mem_not_counted_for_evict`.
- Redis — [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/): data encodings, RSS/allocator, memory optimization.
- Redis — [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/): `--bigkeys`, `--memkeys`, `--keystats` và quan sát keyspace.
- Redis — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): `XADD`, `XTRIM`, retention và consumer group.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slot, shard distribution và replication.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF, fork, copy-on-write và bộ nhớ cần dự trù.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): kết nối và thao tác Redis từ Java.

**Kết luận:** phát hiện rò rỉ khóa trong Redis đòi hỏi so sánh **vòng đời dữ liệu được thiết kế** với số key, TTL coverage, kích thước value và tốc độ tạo/xóa theo namespace. `SCAN`, `MEMORY USAGE` và `INFO` giúp khoanh vùng nhưng không tạo snapshot nhất quán toàn cụm; RSS cao chưa chắc là leak key, và eviction có thể che cardinality tăng. Dự báo dung lượng cần mô hình hóa **arrival rate × lifetime × bytes/key**, đồng thời xét peak traffic, overhead, fragmentation, BGSAVE/AOF và skew giữa các primary. Khi phát hiện tăng trưởng bất thường, hãy sửa producer/retention, bảo vệ dữ liệu cần giữ, cleanup theo quy trình có kiểm soát, rồi xác minh slope và SLO thay vì chỉ tăng RAM hoặc xóa key hàng loạt.

