# MEMORY USAGE, MEMORY STATS và INFO MEMORY

Khi Redis tăng từ vài trăm MB lên nhiều GB RAM, câu hỏi “Redis đang chiếm bao nhiêu bộ nhớ?” thực ra có **ít nhất ba phạm vi**: một **key cụ thể** chiếm bao nhiêu byte, những **thành phần bên trong một Redis instance** tiêu thụ bao nhiêu, và **hệ điều hành/container** đang cấp bao nhiêu bộ nhớ vật lý cho Redis. Chỉ nhìn một con số trong dashboard thường không đủ để phân biệt dữ liệu lớn, quá nhiều key nhỏ, buffer mạng, allocator fragmentation hay copy-on-write của một lần lưu RDB/AOF.

Redis cung cấp ba công cụ chính cho bài toán này:

- `MEMORY USAGE key [SAMPLES count]`: ước lượng bộ nhớ dành cho **một key và value của nó**, gồm một phần overhead.
- `MEMORY STATS`: thống kê **cấu trúc sử dụng bộ nhớ ở phạm vi server**, từ dataset/overhead tới replication, clients và allocator.
- `INFO memory`: trả về **những trường key:value có thể đưa vào hệ thống giám sát**, chẳng hạn `used_memory`, `used_memory_rss`, `used_memory_peak`, `allocator_frag_ratio` và `mem_not_counted_for_evict`.

Bài nằm trong chương **Bộ nhớ và thu hồi** của mô-đun Redis thuộc hệ thống học hạ tầng, cơ sở dữ liệu key-value và vận hành ứng dụng Java. Trọng tâm là **đọc số liệu đúng, điều tra nguyên nhân, thiết kế thí nghiệm và áp dụng vào capacity planning**, không đơn thuần học thuộc ba cú pháp lệnh. Phần eviction, TTL, replication, persistence và Redis Cluster được đưa vào để giải thích các chỉ số bộ nhớ, không thay thế bài chuyên sâu của từng chủ đề.

> **Phạm vi phiên bản:** Các lệnh `MEMORY USAGE`, `MEMORY STATS` xuất hiện từ **Redis 4.0**. Tên/trường metric có thể thay đổi theo Redis 6/7/8 và module/allocator. Từ Redis 7.0 có thêm một số metric về Functions, replication buffers và Cluster; các bản Redis 8.10+ còn có một số thống kê compact hash templates. Không mặc định một đoạn `INFO` minh họa chứa đầy đủ trường của mọi phiên bản.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao Redis key có overhead dù value rỗng và vì sao `STRLEN` không bằng `MEMORY USAGE`.
2. Dùng `MEMORY USAGE` mặc định, `SAMPLES 0` và nhận biết **sai số lấy mẫu** trên aggregate lớn.
3. Phân biệt `MEMORY USAGE` với `TYPE`, `OBJECT ENCODING`, `TTL`, `HLEN`, `LLEN`, `SCARD` và `ZCARD`.
4. Đọc các thành phần `dataset.bytes`, `overhead.total`, `keys.count`, `keys.bytes-per-key` từ `MEMORY STATS`.
5. Diễn giải `total.allocated`, `allocator.allocated`, `allocator.active`, `allocator.resident` và các nhóm overhead.
6. Đọc `INFO memory` và hiểu **allocator memory**, **RSS**, **fragmentation**, **maxmemory** khác nhau.
7. Phân biệt `used_memory_dataset_perc` trong `INFO` với `dataset.percentage` trong `MEMORY STATS`.
8. Giải thích tại sao `mem_not_counted_for_evict` và buffers không nên bị bỏ qua khi đặt ngưỡng RAM.
9. Liên hệ `evicted_keys`, `expired_keys`, `maxmemory_policy`, AOF/replication và cgroup memory.
10. Thiết kế cách tìm key lớn bằng **`SCAN` có kiểm soát**, tránh `KEYS *` hoặc `MEMORY USAGE ... SAMPLES 0` cho mọi key ở peak traffic.
11. Viết một probe Java Jedis có kiểm tra null, byte units và phân biệt lỗi lệnh.
12. Hoàn thành một runbook đo, giả thuyết, xác minh, xử lý và theo dõi sau thay đổi.

## 2. Ba lớp quan sát bộ nhớ khác nhau

```mermaid
flowchart TD
    A["Một Redis key"] -->|"MEMORY USAGE key"| B["Bytes key + value + overhead liên quan"]
    C["Toàn Redis instance"] -->|"MEMORY STATS"| D["Dataset + keyspace overhead + clients + replication + allocator"]
    C -->|"INFO memory"| E["used_memory, RSS, peak, fragmentation, maxmemory"]
    E -->|"Đối chiếu"| F["Host / container: RSS, cgroup, page cache, COW"]
    B -.->|"Không thể cộng tùy ý"| E
```

| Câu hỏi | Lệnh đầu tiên nên dùng | Điều kết quả **không** chứng minh |
| --- | --- | --- |
| `user:42:profile` tốn bao nhiêu RAM? | `MEMORY USAGE user:42:profile` | Tổng RAM của Redis server |
| Hệ thống chứa bao nhiêu dataset/overhead? | `MEMORY STATS` | Chính xác RSS process và OS memory |
| RSS đang cao hơn allocator bao nhiêu? | `INFO memory` | Một nguyên nhân cụ thể duy nhất |
| Vì sao pod bị OOMKilled? | `INFO memory` + OS/cgroup metrics | `used_memory < maxmemory` thì không bao giờ OOM |
| Đang evict key do đầy bộ nhớ? | `INFO memory` + `INFO stats` | `evicted_keys` là số key hết TTL |
| Vì sao Redis sau `DEL` vẫn còn RSS cao? | `INFO memory` + `MEMORY STATS` | Dataset chưa được xóa |

Để chẩn đoán đúng, phải ghi cả **thời điểm đo, Redis version, node/role, workload, cấu hình maxmemory và giới hạn RAM của môi trường**. Nếu một báo cáo chỉ ghi “Redis dùng 7 GB” mà không nói đó là `used_memory` hay `used_memory_rss`, báo cáo chưa đủ cho quyết định tăng máy.

## 3. MEMORY USAGE: đo bộ nhớ key theo byte

### 3.1. Cú pháp

```redis
MEMORY USAGE key [SAMPLES count]
```

`key` là tên Redis key cần đo. Lệnh trả:

- **Integer** số byte ước lượng cần để lưu key/value và overhead liên quan nếu key tồn tại.
- **Null/nil** nếu key không tồn tại.

Ví dụ tại một Redis test:

```redis
SET demo:mem:hello "hello"
MEMORY USAGE demo:mem:hello
STRLEN demo:mem:hello
TYPE demo:mem:hello
```

Kết quả `STRLEN` là **5 byte** cho chuỗi ASCII này, còn `MEMORY USAGE` có thể là **hàng chục byte** do tên key, Redis object, SDS, allocator và metadata. Giá trị chính xác **phụ thuộc phiên bản, kiến trúc 32/64-bit, encoding, allocator và trạng thái runtime**; đừng hardcode “chắc chắn 56 byte” trong test đa môi trường.

### 3.2. Vì sao value rỗng vẫn tốn RAM?

```redis
SET demo:mem:empty ""
STRLEN demo:mem:empty
MEMORY USAGE demo:mem:empty
```

`STRLEN` trả `0`, nhưng Redis vẫn cần lưu:

- Tên key.
- Metadata trong dictionary/keyspace.
- Object/value representation.
- Bộ nhớ allocator cấp theo những kích thước nhất định.
- Một phần cấu trúc quản lý phù hợp với kiểu/encoding.

Một triệu key nhỏ không đơn giản bằng tổng số byte payload; chi phí mỗi key có thể trở thành phần lớn dataset.

### 3.3. MEMORY USAGE không phải Redis key length

So sánh:

| Lệnh | Đo cái gì? |
| --- | --- |
| `STRLEN key` | Số byte trong String value |
| `HLEN key` | Số field trong Hash |
| `LLEN key` | Số phần tử List |
| `SCARD key` | Số member trong Set |
| `ZCARD key` | Số member trong Sorted Set |
| `XLEN key` | Số entry đang có trong Stream |
| **`MEMORY USAGE key`** | Số **byte bộ nhớ** ước lượng cho key + value + overhead |

Hai Hash đều có 1.000 field nhưng kích thước field/value khác nhau hoặc internal encoding khác nhau có thể dùng RAM khác nhau rất lớn.

### 3.4. Key không tồn tại phải xử lý null

```redis
DEL demo:mem:missing
MEMORY USAGE demo:mem:missing
```

Kết quả là null/nil, **không phải 0 byte của một key đang tồn tại**. Trong Java phải kiểm tra `Long == null`; nếu unbox sang `long` mà không kiểm tra có thể gặp `NullPointerException`.

### 3.5. Không bảo đảm kết quả là size trên RDB/AOF hoặc network

`MEMORY USAGE` đo góc nhìn **RAM trong Redis**, không đo:

- Số byte file RDB nén trên disk.
- Số byte AOF hoặc log thay đổi.
- Kích thước payload trong protocol RESP.
- Kích thước Java object trong JVM.
- Tổng RSS của Redis parent và child khi `BGSAVE`.

Cùng một key có thể có dung lượng file RDB nhỏ nhưng tốn nhiều RAM, hoặc ngược lại. Không dùng `MEMORY USAGE` làm dự báo disk backup theo hệ số cố định.

## 4. SAMPLES: đánh đổi tốc độ và độ chính xác

Với aggregate/nested types như Hash, Set, List, Sorted Set, Stream, Redis có thể dùng **sampling** để ước lượng dung lượng các phần tử bên trong.

```redis
MEMORY USAGE demo:mem:hash
MEMORY USAGE demo:mem:hash SAMPLES 5
MEMORY USAGE demo:mem:hash SAMPLES 25
MEMORY USAGE demo:mem:hash SAMPLES 0
```

Theo tài liệu Redis:

- **Mặc định `SAMPLES 5`**.
- `SAMPLES 0`: kiểm tra **tất cả nested values** thay vì lấy mẫu.
- `SAMPLES N` với N dương: lấy một số phần tử để ước lượng, phù hợp khi tập dữ liệu lớn.
- Độ phức tạp được mô tả là **O(N)** với N là số sample được duyệt; dùng `0` trên aggregate rất lớn có thể tăng thời gian xử lý đáng kể.

### 4.1. Ví dụ Hash có dữ liệu không đồng đều

```redis
HSET demo:mem:profile name "An" city "Da Nang" role "student"
HSET demo:mem:profile bio "Mot chuoi mo ta dai hon"
MEMORY USAGE demo:mem:profile SAMPLES 5
MEMORY USAGE demo:mem:profile SAMPLES 0
```

Nếu có nhiều field nhỏ và một số field chứa JSON/text lớn, mẫu 5 phần tử có thể không đại diện cho toàn Hash. `SAMPLES 0` giúp kết quả tính trên toàn bộ phần tử theo cách Redis triển khai, đổi lại chi phí thời gian tăng.

### 4.2. Vì sao hai lần SAMPLES không nhất thiết giống nhau?

Sai khác có thể đến từ:

1. Mẫu phần tử được chọn khác nhau.
2. Key đang bị cập nhật/expire.
3. Encoding/layout và allocator thay đổi trong quá trình chạy.
4. Redis version hoặc build khác nhau.

Trong môi trường test, nếu muốn so sánh phiên bản thiết kế dữ liệu, giữ **dataset cố định** và đo nhiều lần; không dùng một lần `SAMPLES 5` làm bằng chứng chênh lệch 1–2% là tối ưu hóa chắc chắn.

### 4.3. SAMPLES 0 không có nghĩa “tổng RSS tuyệt đối”

Ngay cả khi lấy mẫu toàn bộ nội dung key:

- Kết quả vẫn là **ước lượng/phép tính memory usage cho key** theo triển khai Redis.
- Các vùng shared allocator, process RSS, server-wide dictionaries, buffers, fragmentation, COW không thể phân bổ hoàn hảo cho từng key bằng lệnh này.
- Không bảo đảm cộng `MEMORY USAGE key SAMPLES 0` của tất cả keys bằng `used_memory` hoặc `used_memory_rss`.

### 4.4. Mẫu cần đủ nhỏ trên production

Không gọi:

```redis
MEMORY USAGE giant:stream SAMPLES 0
```

trong request API latency-sensitive khi `giant:stream` có hàng triệu entry. Thay vào đó, dùng mặc định/giới hạn mẫu và chỉ chạy đo đầy đủ **trên môi trường test hoặc theo chiến dịch giám sát có kiểm soát**.

## 5. Kích thước của String, Hash, Set, Sorted Set, List và Stream

`MEMORY USAGE` hoạt động trên nhiều kiểu Redis, nhưng **cấu trúc nội bộ khác nhau** khiến kết quả không thể suy trực tiếp từ số phần tử.

| Redis type | Đặc điểm ảnh hưởng RAM | Lệnh đối chiếu |
| --- | --- | --- |
| String | Tên key, chuỗi SDS, encoding `int`/`embstr`/`raw` | `STRLEN`, `OBJECT ENCODING` |
| Hash | Số field, độ dài tên/value, `listpack`/`hashtable` hoặc encoding mới | `HLEN`, `OBJECT ENCODING` |
| Set | Cardinality, phần tử số nguyên, `intset`/`listpack`/`hashtable` | `SCARD`, `OBJECT ENCODING` |
| Sorted Set | Member + score, `listpack` hoặc `skiplist` và hash table | `ZCARD`, `OBJECT ENCODING` |
| List | `quicklist`, listpacks, kích thước node và phần tử | `LLEN`, `OBJECT ENCODING` |
| Stream | Radix tree/listpacks, IDs, entry fields, pending metadata (liên quan consumer groups) | `XLEN`, `XINFO STREAM` |

### 5.1. Ví dụ cùng payload, cách biểu diễn khác

```redis
SET demo:mem:string:a "red"
HSET demo:mem:hash:a color "red"
SADD demo:mem:set:a "red"
ZADD demo:mem:zset:a 1 "red"

MEMORY USAGE demo:mem:string:a
MEMORY USAGE demo:mem:hash:a
MEMORY USAGE demo:mem:set:a
MEMORY USAGE demo:mem:zset:a
```

**Không mặc định** Set/Hash/ZSet nào luôn nhỏ nhất: encoding, tên key, số lượng phần tử và độ lớn field/value quyết định kết quả thực tế. Việc có bốn key riêng còn tạo overhead cho **bốn tên key**.

### 5.2. OBJECT ENCODING giải thích bước nhảy bộ nhớ

```redis
OBJECT ENCODING demo:mem:hash:a
OBJECT ENCODING demo:mem:zset:a
```

Redis có thể dùng encoding gọn cho aggregate nhỏ, sau đó tự chuyển sang cấu trúc tổng quát khi số phần tử hoặc kích thước phần tử vượt ngưỡng. Một thay đổi nhỏ ở số lượng field có thể kéo theo **bước nhảy memory usage** không tỷ lệ thuận số byte payload vừa thêm.

Ví dụ Redis 7 dùng `listpack` cho nhiều aggregate nhỏ; Redis 6.x có thể dùng `ziplist`. Không viết code kỳ vọng tên encoding cố định qua mọi phiên bản.

### 5.3. Redis 8.10+ có shared compact hash templates

Redis hiện đại còn có các tối ưu encoding/metadata mới. Chẳng hạn tài liệu `MEMORY USAGE` ghi nhận từ **Redis 8.10**: với Hash dùng compact hash encoding, kết quả có thể tính **phần phân bổ của shared compact hash template** cho key. `MEMORY STATS` và `INFO memory` có thêm trường về template theo phiên bản.

Hệ quả: khi so memory usage giữa Redis 7.x và Redis 8.x, phần chênh lệch có thể đến từ **cách Redis biểu diễn/đo bộ nhớ**, không chỉ nội dung của application.

## 6. TTL, expiration và key growth

Key có TTL có thêm metadata expiration trong dictionary quản lý thời hạn. `MEMORY USAGE` có thể thay đổi khi thiết kế dữ liệu và tình trạng key đổi, nhưng **không nên suy rằng mỗi key TTL luôn tăng đúng một số byte cố định**.

```redis
SET demo:mem:session "abc"
MEMORY USAGE demo:mem:session
EXPIRE demo:mem:session 3600
TTL demo:mem:session
MEMORY USAGE demo:mem:session
```

Để đánh giá chi phí TTL trên hàng triệu session:

- Đo trước/sau trên một dataset đại diện.
- Xem `MEMORY STATS` để biết overhead dictionary expiry ở phạm vi database.
- Giữ nguyên Redis version/allocator và số key để so sánh.
- Phân biệt **`expired_keys`** và **`evicted_keys`**; expired theo TTL không phải eviction do `maxmemory`.

### 6.1. Hàng triệu key nhỏ

Giả sử hệ thống có 2.000.000 session keys. Nếu trung bình metadata/value mỗi key tốn khoảng 100 byte trong một mô hình thử nghiệm, dataset logic và overhead liên quan có thể chiếm khoảng 200 MB trước khi tính nhiều phần khác.

Đây là **phép nhân minh họa**, không phải định mức Redis. Cần đo thực tế: một session payload dài hơn, key name dài hoặc thay encoding có thể làm bộ nhớ tăng rất nhanh.

### 6.2. Một Hash cho nhiều field có luôn tối ưu?

Gộp nhiều field vào một Hash có thể tiết kiệm overhead của nhiều tên key. Nhưng đánh đổi:

- TTL thông thường theo **key**, không phải field trên những phiên bản cũ (một số Redis mới hỗ trợ field expiration).
- Cập nhật/đọc field khác mô hình key riêng.
- Eviction của cả Hash loại mọi field cùng lúc.
- Một Hash lớn có thể tốn thời gian đo `SAMPLES 0` và không thuận tiện cho hot-key/sharding.

**Không áp dụng quy tắc “luôn gom vào Hash” cho mọi bài toán.** Đo memory usage và yêu cầu nghiệp vụ cùng nhau.

## 7. MEMORY STATS: bản đồ phân bổ trên cả Redis instance

Cú pháp:

```redis
MEMORY STATS
```

`MEMORY STATS` trả nhóm metric và giá trị về toàn Redis server. Với **RESP2**, cấu trúc là **mảng lồng danh sách metric/value**; với **RESP3**, client có thể nhận **map**. CLI/client library có thể format khác nhau; code phải xử lý đúng kiểu trả về của thư viện đang dùng.

Lệnh có từ Redis 4.0 và tài liệu mô tả **O(1)** cho thống kê tổng thể, nhưng đọc thường xuyên với hàng trăm/thousands connections/metrics vẫn cần cân nhắc quyền, tần suất và chi phí monitoring.

### 7.1. Nhóm metrics quan trọng

| `MEMORY STATS` | Ý nghĩa ngắn | Liên hệ `INFO memory` |
| --- | --- | --- |
| `total.allocated` | Tổng byte Redis cấp qua allocator | `used_memory` |
| `peak.allocated` | Đỉnh cấp phát qua allocator | `used_memory_peak` |
| `startup.allocated` | Bộ nhớ khi Redis startup | `used_memory_startup` |
| `overhead.total` | Overhead quản trị keyspace và server | `used_memory_overhead` |
| `dataset.bytes` | `total.allocated - overhead.total` | `used_memory_dataset` |
| `dataset.percentage` | Tỷ phần dataset trong total allocated | Tương tự nhưng **khác mẫu số** so với `used_memory_dataset_perc` |
| `keys.count` | Số key của các DB trên server | Không tương đương số key ở chỉ một DB |
| `keys.bytes-per-key` | `dataset.bytes / keys.count` | Không phải memory usage trung bình chính xác của một key |
| `replication.backlog` | Overhead replication backlog | `mem_replication_backlog` |
| `clients.normal` | Bộ nhớ dùng cho normal clients | `mem_clients_normal` |
| `clients.slaves` | Bộ nhớ/overhead replica client; tên field lịch sử | `mem_clients_slaves` |
| `aof.buffer` | Buffers của AOF | `mem_aof_buffer` |
| `cluster.links` | Bộ nhớ kết nối cluster bus | `mem_cluster_links` (Redis 7+) |
| `lua.caches`, `functions.caches` | Overhead caches của Lua và Functions | Các trường memory Lua/Functions tùy version |

### 7.2. Ví dụ kết quả giản lược

**Số liệu sau là giả định để học cách tính, không phải output Redis thật:**

```text
total.allocated       = 3,221,225,472 bytes
overhead.total        =   268,435,456 bytes
dataset.bytes         = 2,952,790,016 bytes
keys.count            = 1,500,000
keys.bytes-per-key    ~= 1,968.5 bytes
```

Đối chiếu:

\[
3{,}221{,}225{,}472 - 268{,}435{,}456
= 2{,}952{,}790{,}016\text{ bytes}
\]

Tỷ phần dataset theo tổng allocated:

\[
\text{dataset.percentage}
= \frac{\text{dataset.bytes}}{\text{total.allocated}}\times100\%
\]

Không dùng phép tính trên để suy tỷ lệ RSS: tất cả biến ở đây thuộc **Redis allocated memory**, chưa tính chính xác toàn OS RSS.

### 7.3. Overhead bao gồm những gì?

`overhead.total` có thể gồm:

- Memory startup.
- Dictionary/keyspace/expiry metadata.
- Replication backlog và client buffers.
- AOF buffers.
- Cấu trúc nội bộ khác được Redis phân loại là overhead.

Nó **không có nghĩa toàn bộ chi phí “ngoài payload Redis key” được đo chính xác trong `used_memory_rss`**. Fragmentation, process code, stack, kernel page tables và COW child không thể suy trực tiếp từ `overhead.total`.

### 7.4. keys.bytes-per-key là chỉ số aggregate

Nếu server có một vài key cực lớn và nhiều key rất nhỏ, `keys.bytes-per-key` có thể cho cảm giác sai về phân bố. Muốn tìm **key nào chiếm nhiều RAM**, phải lấy mẫu theo namespace bằng `MEMORY USAGE` và chọn percentile/top-N; không lấy trung bình toàn server thay cho phân phối kích thước key.

## 8. Các dòng dbXXX và chi phí keyspace dictionaries

Khi Redis có nhiều logical databases, `MEMORY STATS` thường có các nhóm như:

```text
db.0 / db.1 / ...
  overhead.hashtable.main
  overhead.hashtable.expires
```

Cách format chính xác tùy RESP và client. Redis 7.4+ có thêm các metric về **bucket LUT** và **rehashing** của dictionary, còn Redis rất mới có thể có các trường khác.

### 8.1. Ý nghĩa hai hashtable

- `overhead.hashtable.main`: bộ nhớ cấu trúc tra cứu key trong database.
- `overhead.hashtable.expires`: bộ nhớ dictionary liên quan metadata hết hạn của những key có TTL.

Nếu một ứng dụng cache có 10 triệu key TTL ngắn, phần overhead keyspace có thể đáng kể ngay cả khi mỗi value rất nhỏ. Đây là lý do chỉ xem `MEMORY USAGE` vài key mẫu **không đủ** để mô hình hóa toàn instance.

### 8.2. Khi rehashing làm memory tăng tạm

Redis dictionary có thể cần rehash để mở rộng/thu hẹp. Trong quá trình chuyển đổi, một số bảng dữ liệu tồn tại đồng thời, tạo overhead tạm thời.

Khi quan sát đỉnh bộ nhớ, ngoài dataset growth nên xem các metric rehashing (nếu Redis version hỗ trợ), workload thêm/xóa key và việc chuyển encoding. Không kết luận mọi đỉnh vài chục MB là memory leak.

### 8.3. Logical DB khác Redis Cluster shard

Redis standalone có thể có DB index 0, 1,… trong khi Redis Cluster thường hoạt động với **database 0** và phân phối key theo hash slot. `MEMORY STATS` chỉ phản ánh **Redis process/node đang được hỏi**, không tổng hợp tự động toàn cluster.

Đừng lấy `keys.count` của một primary rồi coi đó là tổng keys trong tất cả primary của Cluster.

## 9. INFO memory: dạng key:value dễ đưa vào metrics

Lệnh:

```redis
INFO memory
```

Phản hồi là chuỗi nhiều dòng:

```text
# Memory
used_memory:2684354560
used_memory_human:2.50G
used_memory_rss:3221225472
used_memory_peak:3758096384
used_memory_overhead:201326592
used_memory_dataset:2483027968
maxmemory:4294967296
maxmemory_policy:allkeys-lru
mem_fragmentation_ratio:1.20
...
```

**Toàn bộ block trên là ví dụ giả định**, không phải output đo từ một Redis đang chạy. Một số field thay đổi/không xuất hiện theo phiên bản.

### 9.1. Cách parse

`INFO memory` có header `# Memory`, dòng trống và cặp `key:value`. Khi parse:

1. Bỏ dòng trắng/header comment bắt đầu bằng `#`.
2. Tách theo **dấu hai chấm đầu tiên**.
3. Giữ tên key gốc để mapping metric rõ ràng.
4. Dùng **giá trị byte số nguyên** cho tính toán; `used_memory_human` chỉ để đọc.
5. Không ép `maxmemory_policy` hoặc `mem_allocator` thành số.
6. Chấp nhận field không có trên Redis version cũ hoặc khi feature chưa bật.

`INFO` nói chung cho phép chọn section, giúp tránh gửi toàn bộ dữ liệu server nếu chỉ cần memory metrics.

### 9.2. Nhóm metrics cơ bản

| `INFO memory` field | Ý nghĩa | Dùng khi nào? |
| --- | --- | --- |
| `used_memory` | Bytes được Redis cấp qua allocator | Theo dõi mức dataset + server overhead |
| `used_memory_human` | Dạng dễ đọc của `used_memory` | In trong CLI, **không dùng làm số tính toán** |
| `used_memory_peak` | Đỉnh allocated bytes Redis từng ghi nhận | Phát hiện peak và phần RSS còn giữ |
| `used_memory_startup` | Bytes startup | Tách baseline runtime |
| `used_memory_overhead` | Redis classified overhead | Xem cấu trúc hệ thống tốn RAM |
| `used_memory_dataset` | Dataset allocated, tính theo overhead | Xem growth dữ liệu |
| `used_memory_rss` | Resident Set Size của Redis process theo OS | Đối chiếu với host/cgroup |
| `total_system_memory` | RAM host được Redis nhận biết | **Không phải** giới hạn memory của container |
| `maxmemory` | Limit được Redis cấu hình | Theo dõi eviction/ghi bị từ chối |
| `maxmemory_policy` | Chiến lược eviction | Chẩn đoán miss/OOM |

### 9.3. Redis không phải JVM heap

Redis là process riêng. `used_memory` không bao gồm:

- Heap Java client chạy ở process khác.
- Memory của sidecar/prometheus exporter ở process khác.
- Toàn bộ page cache, kernel memory hoặc process khác.
- Bộ nhớ bổ sung của RDB/AOF child được phản ánh đầy đủ trong cùng `used_memory` parent.

Với một dịch vụ Java kết nối Redis từ bên ngoài, phải giám sát **JVM heap và Redis memory độc lập**. Redis thiếu RAM không đồng nghĩa Java GC cao, và ngược lại.

## 10. used_memory, RSS và memory fragmentation không giống nhau

Redis sử dụng bộ cấp phát bộ nhớ (*allocator*) để quản lý các khối dữ liệu. Hệ điều hành thì quản lý **trang bộ nhớ vật lý** và process resident memory. Hai cách nhìn này tạo các lớp số liệu:

```text
used_memory / allocator_allocated
    ↓ Các allocation Redis đang sử dụng
allocator_active
    ↓ Các page allocator đang dùng, có thể có external fragmentation
allocator_resident
    ↓ Các page resident mà allocator giữ, có thể chưa trả OS
used_memory_rss
    ↓ RSS của cả Redis process, gồm thành phần ngoài allocator
```

Hình trên mô tả **quan hệ khái niệm** giữa các lớp đo, không phải bảo đảm các số luôn tăng đơn điệu trong mọi OS/version hoặc có thể cộng/trừ theo một thuật toán bất biến.

### 10.1. used_memory không phải giới hạn RAM của container

`used_memory` là số Redis đã cấp qua allocator. `used_memory_rss` là số byte resident mà hệ điều hành báo cho **process Redis**; nó có thể khác vì allocator fragmentation, memory pages chưa trả OS, code/stack/shared libraries và những khoản ngoài allocator.

Nếu `used_memory` là 4 GiB còn `used_memory_rss` là 5 GiB, **không thể kết luận ngay 1 GiB là “rác trong dữ liệu”**. Phải phân rã theo allocator metrics và xem hoạt động trước đó.

### 10.2. mem_fragmentation_ratio = RSS/allocated, không chỉ là “lãng phí”

Redis có:

```text
mem_fragmentation_ratio
mem_fragmentation_bytes
```

Thông thường:

\[
\text{mem\_fragmentation\_ratio}
\approx \frac{\text{used\_memory\_rss}}{\text{used\_memory}}
\]

Nếu RSS 6 GiB và `used_memory` 4 GiB, ratio xấp xỉ 1,5. Tuy nhiên tỷ số này còn bao gồm:

- Allocator fragmentation thật.
- RSS overhead không do allocator.
- Memory đã được giải phóng logic nhưng OS chưa thu hồi.
- Phần mã chương trình/stack/shared mappings.

**Tỷ số cao khi Redis còn rất nhỏ** có thể chủ yếu do startup/process overhead. Luôn xem **giá trị byte chênh lệch**, quy mô dataset và lịch sử peak.

### 10.3. allocated, active và resident của allocator

Các trường trong `INFO memory`:

| Trường | Cách hiểu |
| --- | --- |
| `allocator_allocated` | Các byte được allocator cấp phát; thường gần `used_memory` |
| `allocator_active` | Bộ nhớ trong active pages mà allocator dành cho allocations |
| `allocator_resident` | Bộ nhớ allocator giữ ở trạng thái resident; có thể có page đã có thể trả cho OS |
| `allocator_muzzy` | Một dạng memory allocator đã free nhưng chưa hoàn toàn trả OS; phụ thuộc allocator |
| `allocator_frag_bytes` | Xấp xỉ `allocator_active - allocator_allocated` |
| `allocator_rss_bytes` | Xấp xỉ `allocator_resident - allocator_active` |
| `rss_overhead_bytes` | Xấp xỉ `used_memory_rss - allocator_resident` |

Sự phân rã này hữu ích hơn việc chỉ lấy `RSS / used_memory`.

### 10.4. Ba tỷ số: không được trộn

| Metric | Công thức khái quát | Ý nghĩa |
| --- | --- | --- |
| `allocator_frag_ratio` | `allocator_active / allocator_allocated` | External fragmentation trong allocator |
| `allocator_rss_ratio` | `allocator_resident / allocator_active` | Page allocator còn giữ, có thể reclaim |
| `rss_overhead_ratio` | `used_memory_rss / allocator_resident` | RSS ngoài phần allocator resident |

Các metric `allocator-fragmentation.ratio`, `allocator-rss.ratio` và `rss-overhead.ratio` trong `MEMORY STATS` tương ứng nhóm này, nhưng dấu nối/chấm trong tên field **khác** tên dùng trong `INFO memory`.

### 10.5. Ví dụ phân rã 6 GiB RSS

Giả định một snapshot metrics nhất quán:

```text
used_memory            = 4.0 GiB
allocator_allocated    = 4.0 GiB
allocator_active       = 4.4 GiB
allocator_resident     = 5.3 GiB
used_memory_rss        = 6.0 GiB
```

Ước tính:

\[
\begin{aligned}
\text{allocator fragmentation bytes}&\approx 4.4-4.0=0.4\ \mathrm{GiB}\\
\text{allocator RSS bytes}&\approx 5.3-4.4=0.9\ \mathrm{GiB}\\
\text{non-allocator RSS overhead}&\approx 6.0-5.3=0.7\ \mathrm{GiB}
\end{aligned}
\]

Tổng chênh lệch RSS/used khoảng 2 GiB được phân thành **ba nhóm khác nhau**. Không dùng một hành động duy nhất như “xóa vài key” hoặc “restart ngay” để chữa cả ba.

### 10.6. RSS thấp hơn used_memory có thể báo swapping

Nếu `used_memory` cao hơn nhiều `used_memory_rss`, một phần memory mà Redis quản lý có thể không resident và đã bị swap/reclaim theo cơ chế OS. Redis memory access có thể bị độ trễ lớn khi cần đọc lại page.

Không kết luận chính xác số byte swap chỉ từ hai số trên; cần kiểm tra `vmstat`, `/proc/<pid>/smaps_rollup`, `/proc/meminfo` và metrics host/container.

## 11. used_memory_peak và hiện tượng RSS không giảm sau DEL

Ví dụ:

```redis
INFO memory
DEL demo:mem:large
INFO memory
```

Sau `DEL`:

- `used_memory` **có thể giảm** khi Redis giải phóng cấu trúc dữ liệu.
- `used_memory_rss` **có thể chưa giảm** vì allocator giữ page để tái sử dụng.
- `used_memory_peak` vẫn phản ánh peak đã ghi nhận, không tự hạ về giá trị mới.

```mermaid
flowchart LR
    A["Tạo nhiều key: allocator cấp page"] --> B["RSS và used_memory tăng"]
    B --> C["DEL/UNLINK key"]
    C --> D["used_memory giảm"]
    C --> E["Allocator giữ page có thể tái sử dụng"]
    E --> F["RSS có thể vẫn cao"]
    F --> G["Allocation mới tái dùng page"]
```

### 11.1. Dùng peak để hiểu fragmentation cao

Giả sử:

```text
used_memory_peak = 9 GiB
used_memory      = 4 GiB
used_memory_rss  = 7 GiB
```

Một giải thích hợp lý là Redis từng cấp nhiều memory rồi trả allocations về allocator, nhưng các trang vật lý chưa được trả OS. Kiểm tra `allocator_rss_bytes`, `allocator_frag_bytes` và tải thực trước khi khẳng định memory leak.

### 11.2. DEL và UNLINK có thời điểm giải phóng khác nhau

`DEL` có thể giải phóng dữ liệu đồng bộ; `UNLINK` gỡ key khỏi keyspace và có thể thực hiện phần giải phóng tốn kém **bất đồng bộ**.

Các trường hữu ích:

```text
lazyfree_pending_objects
lazyfreed_objects
```

Nếu `lazyfree_pending_objects` đang cao, có thể vẫn còn công việc giải phóng nền. Không kết luận “UNLINK không hoạt động” chỉ vì `used_memory` hoặc RSS không giảm ngay lập tức.

### 11.3. MEMORY PURGE chỉ là yêu cầu tới allocator

Redis có lệnh:

```redis
MEMORY PURGE
```

Lệnh này yêu cầu allocator cố gắng trả một số trang memory có thể reclaim về OS. Theo tài liệu Redis, chức năng thực chất được triển khai cho **jemalloc**; với allocator khác có thể là một thao tác không tác động.

**Không phải** lệnh xóa key, không bảo đảm RSS sẽ giảm, không giải quyết mọi dạng fragmentation và có thể tốn thời gian. Chỉ dùng theo runbook có quyền, sau khi đo và xem xét ảnh hưởng latency.

### 11.4. Active defragmentation khác purge

Redis có cơ chế **active defragmentation** tùy build/config, có thể làm giảm external fragmentation bằng cách di chuyển allocations trong thời gian chạy. `active_defrag_running` trong `INFO memory` giúp theo dõi hoạt động này khi hỗ trợ.

Không tự bật `activedefrag yes` trên production chỉ vì `mem_fragmentation_ratio > 1`; phải đo `allocator_frag_bytes`, CPU budget, latency và workload. Trên một số build/allocator, chức năng có thể không khả dụng.

## 12. Phân biệt hai phần trăm dataset

`MEMORY STATS` có:

```text
dataset.percentage
```

Trong khi `INFO memory` có:

```text
used_memory_dataset_perc
```

Chúng **không dùng cùng mẫu số**.

### 12.1. Tỷ lệ dataset trong MEMORY STATS

Theo Redis:

\[
\text{dataset.percentage}
=100\times\frac{\text{dataset.bytes}}{\text{total.allocated}}
\]

### 12.2. Tỷ lệ dataset trong INFO

`used_memory_dataset_perc` được tính theo phần memory **sau khi trừ startup**:

\[
\text{used\_memory\_dataset\_perc}
=100\times\frac{\text{used\_memory\_dataset}}
{\text{used\_memory}-\text{used\_memory\_startup}}
\]

Đừng coi hai metric là sai khi chúng không bằng nhau. Mẫu số của `INFO` loại bộ nhớ startup; mẫu số của `MEMORY STATS` là `total.allocated`.

### 12.3. Bài toán số cụ thể

Giả định:

```text
used_memory          = 1,000 MiB
used_memory_startup  =   100 MiB
used_memory_overhead =   300 MiB
used_memory_dataset  =   700 MiB
```

Khi đó:

\[
\text{dataset.percentage}=700/1000\times100\%=70\%
\]

\[
\text{used\_memory\_dataset\_perc}=700/(1000-100)\times100\%
\approx77.78\%
\]

**Cả hai giá trị đều hợp lệ** dưới giả định trên. Trong dashboard, hiển thị đúng tên và công thức để tránh người vận hành tưởng sự khác biệt là một cuộc tấn công hoặc lỗi Redis.

## 13. maxmemory và mem_not_counted_for_evict

`INFO memory` cung cấp:

```text
maxmemory
maxmemory_policy
mem_not_counted_for_evict
```

Khi đặt `maxmemory`, Redis cố giữ bộ nhớ tính theo quy tắc eviction quanh ngưỡng cho phép, nhưng một số **transient replica/AOF buffers** không được tính vào lượng memory để quyết định eviction, nhằm tránh vòng lặp bất lợi khi eviction làm thêm log/buffer replication.

### 13.1. Đừng dùng used_memory đơn độc để đo “dư địa eviction”

Một cách xấp xỉ phù hợp với cách Redis tài liệu mô tả:

\[
\text{memory được xét cho eviction}
\approx \text{used\_memory}-\text{mem\_not\_counted\_for\_evict}
\]

Đây là mô hình quan sát cho cấu hình thông dụng, **không phải công thức bảo đảm số byte chính xác trong mọi Redis version và subcommand**. Việc quyết định eviction còn phụ thuộc policy, loại lệnh, allocator, data changes và giới hạn vận hành.

### 13.2. Ví dụ buffer tăng trong lúc replica chậm

```text
used_memory             = 6.0 GiB
mem_not_counted_for_evict = 0.7 GiB
maxmemory               = 5.5 GiB
```

Memory tính sơ bộ cho eviction khoảng `5.3 GiB`, có thể đang dưới maxmemory mặc dù `used_memory` là 6 GiB. Nhưng **RSS/cgroup vẫn có thể gần 6 GiB hoặc cao hơn**. Không nên dùng việc Redis chưa evict để kết luận host an toàn.

### 13.3. Vì sao Redis cần headroom

Giới hạn `maxmemory` không bao gồm đầy đủ:

- Allocator RSS retention và external fragmentation.
- Một phần transient buffers.
- RDB/AOF fork child và copy-on-write.
- Kernel memory và page cache.
- Memory của process khác trên cùng host.

Khi chạy trong container, `total_system_memory` có thể phản ánh RAM của host chứ không phải **cgroup memory.max**. Mọi giới hạn hoạt động thực phải dựa vào container/host metrics.

### 13.4. Ví dụ sizing

Một pod có memory limit `8 GiB`, Redis parent RSS nền `5.5 GiB`, COW peak khi save `1.3 GiB`, buffers và overhead khác `0.6 GiB`, safety margin `0.6 GiB`:

\[
5.5+1.3+0.6+0.6=8.0\text{ GiB}
\]

Đây là ngưỡng **vừa chạm limit** theo mô hình minh họa, không có khoảng dư khi workload xấu hơn giả định. Phải xem lại dataset size, lịch save, buffers và memory limit để tránh OOMKilled.

Không áp tỷ lệ “`maxmemory = 80% RAM`” như định luật bất biến. Headroom cần được đo từ **peak RSS/COW/buffers và giới hạn thật**.

## 14. INFO stats: ghép memory với eviction và expiration

Để hiểu bộ nhớ giảm vì đâu, xem thêm:

```redis
INFO stats
INFO keyspace
CONFIG GET maxmemory-policy
```

Các trường:

| Metric | Ý nghĩa | Khi nào đáng chú ý? |
| --- | --- | --- |
| `evicted_keys` | Số key Redis loại bỏ theo cơ chế eviction | Tăng khi maxmemory policy phải lấy chỗ |
| `expired_keys` | Số key đã hết hạn bị xóa | Tăng theo TTL, không phải eviction do áp lực memory |
| `keyspace_hits` | Số lần tra key tìm thấy | Phối hợp tính hit rate |
| `keyspace_misses` | Số lần tra key không thấy | Nhiều miss có thể do cache churn |
| `dbN:keys` | Số key mỗi logical DB trong `INFO keyspace` | Phát hiện growth |
| `dbN:expires` | Số key có TTL trong DB | Theo dõi expiry density |
| `dbN:avg_ttl` | Thời gian TTL trung bình đo theo cơ chế Redis | Không phải TTL từng key |

### 14.1. Counter khác gauge

`evicted_keys` và `expired_keys` là **counter tích lũy** tính từ khi process thống kê/khởi động hoặc reset stats; muốn biết eviction rate phải tính hiệu giữa các mẫu theo thời gian, xử lý counter reset.

`used_memory` và `used_memory_rss` là **gauge** tại thời điểm đo. Không lấy `evicted_keys=1.000.000` làm nghĩa “trong giây vừa rồi đã evict một triệu key”.

### 14.2. Hit rate không thay thế memory observability

Ví dụ hit rate cao nhưng `used_memory_rss` sát cgroup limit vẫn có nguy cơ OOM khi fork. Ngược lại hit rate thấp có thể do cache TTL quá ngắn hoặc key design sai dù `used_memory` đang thấp.

Khi đặt eviction policy như `allkeys-lru`, `allkeys-lfu`, `volatile-ttl` hoặc `noeviction`, phải xem:

- Tỷ lệ miss và ảnh hưởng database nguồn.
- Dung lượng/độ lớn key.
- Số key bị evict mỗi khoảng thời gian.
- Có bao nhiêu key eligible (ví dụ chính sách `volatile-*` yêu cầu key có expire).
- Lỗi ghi khi Redis không thể giải phóng đủ memory.

### 14.3. Eviction và expiration không có cùng ý nghĩa nghiệp vụ

- **Expiration:** key đến hạn TTL và bị Redis xóa theo cơ chế hết hạn.
- **Eviction:** Redis chủ động loại key theo policy khi cần giải phóng memory.
- **Deletion:** ứng dụng gọi `DEL`/`UNLINK`, không phải một trong hai cơ chế trên.

Chỉ khi phân biệt được ba nguồn, đội vận hành mới biết cần tăng maxmemory, thay TTL hay sửa logic tạo key.

## 15. MEMORY STATS để truy nguyên buffers, replication, scripting

Một bản `MEMORY STATS` có nhiều nhóm khác ngoài dataset. Phân tích theo dấu hiệu:

| Dấu hiệu tăng | Hướng kiểm tra |
| --- | --- |
| `clients.normal` | Nhiều client, client đọc chậm, output buffers |
| `clients.slaves` / `replication.backlog` | Replica chậm, backlog và replication |
| `aof.buffer` | AOF append/rewrite, disk I/O |
| `cluster.links` | Kết nối cluster, topology/migration |
| `lua.caches` / `functions.caches` | EVAL/Functions đăng ký, cache và script management |
| `dbXXX.overhead.hashtable.expires` | Tỷ lệ nhiều key có TTL |
| `dbXXX.overhead.hashtable.main` | Số lượng key, dictionary capacity |
| `overhead.db.hashtable.rehashing` | Tạm tăng do rehashing (version hỗ trợ) |
| `hash.templates` | Shared compact hash templates (Redis mới có hỗ trợ) |

### 15.1. Clients giữ buffer lớn

Nếu một client nhận nhiều kết quả rất lớn nhưng đọc chậm, Redis có thể phải giữ nhiều dữ liệu trên output buffer.

Đối chiếu:

```redis
INFO clients
CLIENT LIST
MEMORY STATS
```

**Chú ý bảo mật:** `CLIENT LIST` có thể hiển thị địa chỉ, tên client và thông tin kết nối; cần quyền quản trị phù hợp và không phát tán log. Không tự `CLIENT KILL` trên production chỉ vì nhìn thấy buffer cao: hãy xác định client, tác động nghiệp vụ và nguyên nhân.

### 15.2. Replication backlog không đồng nghĩa memory leak

Primary giữ backlog để replica có thể partial resync. Nếu backlog lớn, đó có thể là **cấu hình chủ động để giảm full sync**, không phải lỗi. Thu nhỏ backlog để giảm RAM có thể khiến replica phải full resync thường xuyên hơn, tăng network/I/O/fork và rủi ro gián đoạn.

Đánh giá cùng:

```redis
INFO replication
INFO persistence
```

### 15.3. Script VM memory và Functions

Redis 7+ có các trường phân biệt memory của script VM và phần overhead được tính vào `used_memory`. Không mặc định mọi khoản memory Lua/Functions đều nằm trong `used_memory_dataset`; đối chiếu tài liệu đúng version khi thấy `used_memory_vm_eval`, `used_memory_vm_functions` hoặc `used_memory_scripts`.

Nếu một service load lại cùng nhiều script/function không kiểm soát, overhead có thể tăng, nhưng phải xác minh bằng metrics và số script/library trước khi ra quyết định `SCRIPT FLUSH`/`FUNCTION FLUSH` — hai lệnh này có thể ảnh hưởng nhiều ứng dụng.

## 16. Không cộng MEMORY USAGE của mọi key để tìm RSS

Một sai lầm:

```text
SumKeyUsage = Σ MEMORY USAGE(key)
Assume SumKeyUsage == INFO used_memory_rss
```

Không đúng vì:

1. `MEMORY USAGE` ước lượng/cấp phát liên quan tới key; sampling có thể không đầy đủ.
2. `MEMORY STATS` còn có overhead startup, clients, replication, AOF và keyspace dictionaries.
3. Một số thành phần shared hoặc allocator structure không thể chia đều chính xác cho từng key.
4. RSS còn bao gồm page retention, fragmentation và process resident overhead.
5. Các key có thể thay đổi/expire trong thời gian liệt kê.
6. Redis Cluster có nhiều server: `MEMORY USAGE` cần query node giữ key, còn mỗi `INFO memory` là của một node.

### 16.1. Điều gì có thể tính an toàn?

Có thể sử dụng tổng `MEMORY USAGE` trên một **tập key được lấy mẫu đại diện** để **so sánh tương đối** hai thiết kế dữ liệu trong cùng Redis version và điều kiện đo.

Ví dụ:

- Đo 10.000 key namespace `session:*` sau khi kiểm soát thay đổi.
- Tính median, P95, P99 và top-N.
- So các cohort trước/sau thay đổi schema.
- Đối chiếu tổng growth của `dataset.bytes` và `used_memory`.

Không nói “đã kiểm toán toàn bộ RAM Redis chính xác tới byte” bằng cách quét từng key, đặc biệt trên dataset đang thay đổi liên tục.

### 16.2. Chi phí đo phải thấp hơn lợi ích

Để đo key lớn trên Redis production:

- Giới hạn số key mỗi lượt.
- Lấy mẫu theo namespace; ưu tiên cohort đáng ngờ.
- Có rate limit và thời gian tối đa.
- Không lưu toàn bộ key name chứa dữ liệu cá nhân trong log.
- Phối hợp với DBA/SRE khi chạy ngoài giờ.
- Dừng khi latency/CPU vượt ngưỡng.

Chẩn đoán memory không được trở thành nguyên nhân tạo outage mới.

## 17. SCAN + MEMORY USAGE: tìm key lớn mà không dùng KEYS *

Khi muốn tìm những key làm memory tăng, không nên dùng `KEYS *` trên Redis lớn. `KEYS` quét keyspace và có thể làm block Redis main thread trong thời gian đáng kể.

`SCAN` hỗ trợ duyệt theo cursor:

```redis
SCAN 0 MATCH demo:mem:* COUNT 100
```

Redis trả:

1. Cursor **mới**.
2. Danh sách key tìm được trong lần quét.

Client tiếp tục dùng cursor mới cho tới khi cursor trả về `0`. `COUNT` chỉ là **gợi ý lượng công việc**, không bảo đảm đúng 100 key được trả.

### 17.1. Quy trình tìm key lớn an toàn

```mermaid
flowchart TD
    A["Chọn namespace và sample budget"] --> B["SCAN cursor MATCH prefix:* COUNT 100"]
    B --> C["Giới hạn key xử lý trong lượt"]
    C --> D["MEMORY USAGE key SAMPLES 5"]
    D --> E["Ghi memory bytes, TYPE, TTL, time"]
    E --> F{"Đã đủ budget hoặc cursor=0?"}
    F -- "Chưa" --> B
    F -- "Rồi" --> G["Phân tích top-N, percentile, growth"]
```

### 17.2. SCAN có thể gặp trùng/lệch trong lúc dataset thay đổi

`SCAN` không phải consistent snapshot của cả keyspace. Khi key được thêm/xóa giữa các lượt:

- Có thể thấy một key nhiều lần.
- Có thể không nhìn thấy một số thay đổi đang diễn ra.
- Một key có thể expire sau khi `SCAN` trả về nhưng trước `MEMORY USAGE`.
- Trong Cluster, cần duyệt **từng primary liên quan**, không tưởng một SCAN tới một node bao phủ mọi slot.

Vì vậy cần deduplicate theo key nếu thống kê tổng số lượng và chấp nhận kết quả có tính thời điểm. Khi kiểm tra key đã biến mất, xử lý null mà không coi đó là exception toàn đợt.

### 17.3. Không dùng SAMPLES 0 bừa bãi khi quét

Nếu muốn đo 100.000 aggregate keys, việc gọi `MEMORY USAGE key SAMPLES 0` lặp lại có thể tốn nhiều CPU. Thay bằng:

- Dùng default 5 cho vòng rộng.
- Chọn top candidates rồi đo thêm `SAMPLES 50` hoặc `0` trong môi trường test.
- Ghi cả số sample để so sánh có thể tái hiện.
- Ưu tiên pipeline có giới hạn nếu client hỗ trợ, tránh hàng trăm nghìn round-trip.

### 17.4. Data security

Tên Redis key có thể chứa ID người dùng, token hoặc dữ liệu nhạy cảm nếu hệ thống đặt key không tốt. Một scanner không nên xuất nguyên tên key và value ra log công khai. Sử dụng namespace/định danh đã băm hoặc gắn nhãn nhóm khi xây báo cáo.

## 18. Java Jedis: đo key, nhận MEMORY STATS và parse INFO

Trong hệ thống học Java, Redis client có thể đọc số liệu để hỗ trợ kiểm thử thiết kế key hoặc xuất metrics. Ví dụ sau sử dụng **Jedis 7.5.x-style API** và Redis local test; cần đối chiếu đúng bản Jedis của dự án.

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;

public final class RedisMemoryProbe {

    private static Map<String, String> parseInfo(String raw) {
        Map<String, String> output = new HashMap<>();
        for (String line : raw.split("\\r?\\n")) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            int separator = line.indexOf(':');
            if (separator <= 0) {
                continue;
            }
            output.put(
                line.substring(0, separator),
                line.substring(separator + 1)
            );
        }
        return output;
    }

    private static long requiredLong(
            Map<String, String> info, String field) {
        String value = info.get(field);
        if (value == null) {
            throw new IllegalStateException(
                "Missing Redis INFO field: " + field);
        }
        return Long.parseLong(value);
    }

    public static void main(String[] args) {
        String key = "demo:mem:java:profile";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Chi dung key test. Khong tu scan production.
            jedis.hset(key, Map.of(
                "name", "An",
                "role", "student",
                "city", "Da Nang"
            ));

            Long bytesEstimated = jedis.memoryUsage(key);
            Long bytesFullSample = jedis.memoryUsage(key, 0);

            if (bytesEstimated == null || bytesFullSample == null) {
                throw new IllegalStateException(
                    "Key vanished while measuring");
            }
            System.out.println(
                "Key estimated bytes = " + bytesEstimated);
            System.out.println(
                "Key all samples bytes = " + bytesFullSample);

            // MEMORY STATS: RESP/driver co the map nested stats.
            Map<String, Object> stats = jedis.memoryStats();
            Object totalAllocated = stats.get("total.allocated");
            Object datasetBytes = stats.get("dataset.bytes");
            System.out.println("total.allocated = " + totalAllocated);
            System.out.println("dataset.bytes = " + datasetBytes);

            String rawInfo = jedis.info("memory");
            Map<String, String> memory = parseInfo(rawInfo);

            long usedMemory = requiredLong(memory, "used_memory");
            long resident = requiredLong(memory, "used_memory_rss");
            long maxmemory = requiredLong(memory, "maxmemory");

            System.out.println("used_memory = " + usedMemory);
            System.out.println("used_memory_rss = " + resident);
            System.out.println("maxmemory = " + maxmemory);
            System.out.println(
                "maxmemory_policy = "
                + memory.getOrDefault("maxmemory_policy", "unknown"));
        }
    }
}
```

### 18.1. Những điểm cần kiểm chứng trong mã

- `memoryUsage(key)` trả `Long`, có thể là `null` nếu key biến mất.
- `memoryUsage(key, 0)` tương ứng `MEMORY USAGE key SAMPLES 0`; chỉ phù hợp với aggregate test nhỏ trong ví dụ.
- `memoryStats()` trả cấu trúc map theo Jedis version, không nên ép kiểu toàn bộ thành `Map<String, Long>` vì có nested structures, số thực và thành phần phiên bản khác nhau.
- `info("memory")` trả text dạng INFO và cần parser bỏ comments.
- Nếu thiếu field quan trọng, ví dụ **Redis quá cũ hoặc môi trường managed khác**, việc báo “missing field” tốt hơn tự điền `0`.
- Production dùng TLS/auth/ACL, connection pooling và tần suất lấy mẫu phù hợp; code minh họa localhost không xác thực chỉ dùng trong lab.

### 18.2. Không dùng INFO trong từng HTTP request

Ví dụ anti-pattern:

```java
// Anti-pattern: lay thong tin Redis server cho moi request API.
// public Response getProfile(...) {
//     String metrics = jedis.info("memory");
//     ...
// }
```

Hãy giao việc thu thập cho exporter/monitor chạy theo chu kỳ, chẳng hạn một sample trong vài chục giây tùy ngân sách. Đừng đồng thời cho hàng trăm instance Java tự query `MEMORY STATS` quá thường xuyên.

### 18.3. Phân biệt dữ liệu cần kiểm tra và secret

Ứng dụng không nên gửi toàn bộ `INFO all` vào log của người dùng; `INFO` chứa metadata hệ thống và topology ngoài memory. Nếu chỉ cần memory, hãy gọi `INFO memory` bằng tài khoản monitor có quyền thích hợp.

## 19. MEMORY DOCTOR và MEMORY MALLOC-STATS: công cụ hỗ trợ

Hai lệnh bổ trợ:

```redis
MEMORY DOCTOR
MEMORY MALLOC-STATS
```

### 19.1. MEMORY DOCTOR

`MEMORY DOCTOR` trả một **báo cáo văn bản** gợi ý những vấn đề liên quan memory mà Redis nhận biết từ số liệu hiện có. Nó hữu ích như một **đề xuất chẩn đoán ban đầu**, không phải bằng chứng root cause đầy đủ.

Ví dụ:

```redis
MEMORY DOCTOR
```

Nếu Redis mới khởi động, có ít key và chưa có lịch sử, báo cáo có thể không xác định được vấn đề đáng kể. Không kết luận toàn bộ hệ thống khỏe chỉ từ một câu trả lời của DOCTOR.

### 19.2. MEMORY MALLOC-STATS

`MEMORY MALLOC-STATS` trả thống kê sâu của allocator khi triển khai hỗ trợ. Output có thể rất dài và phụ thuộc jemalloc/allocator version.

Chỉ sử dụng trong hoạt động SRE/DBA đã có mục tiêu rõ ràng:

- Kiểm tra cấu trúc allocator, arenas, bins, extents khi cần.
- Đối chiếu với `allocator_frag_bytes` và `allocator_rss_bytes`.
- Không scrape toàn bộ output dạng text với tần suất cao.
- Không coi tên trường allocator của một Redis build là hợp đồng API ổn định trên mọi nền tảng.

### 19.3. MEMORY PURGE không phải giải pháp mặc định

Trong trường hợp allocator giữ nhiều memory mà OS chưa reclaim, người vận hành có thể cân nhắc `MEMORY PURGE`. Nhưng:

1. Lệnh không làm giảm kích thước dataset được Redis sử dụng.
2. Nó không phải garbage collector của Java hay Redis key eviction.
3. Có thể gây chi phí xử lý và không giảm được RSS mong đợi.
4. Hành vi phụ thuộc allocator/build.

Ưu tiên **đo và xác định nguyên nhân** trước khi gọi lệnh điều chỉnh memory hoặc thay đổi cấu hình.

## 20. Bộ kiểm thử có thể tái hiện trên Redis test

Các ví dụ dưới đây dành cho một Redis **cô lập**, tránh chạy trên production/shared Redis. Giá trị memory usage cụ thể phải do người học đo tại runtime; không cố ép số byte khớp bảng trong tài liệu.

### 20.1. Kịch bản A — Chi phí key rỗng

```redis
SET demo:mem:test:empty ""
STRLEN demo:mem:test:empty
MEMORY USAGE demo:mem:test:empty
```

Kỳ vọng `STRLEN=0` nhưng `MEMORY USAGE` **lớn hơn 0**.

### 20.2. Kịch bản B — Tên key dài

```redis
SET demo:mem:test:s "x"
SET demo:mem:test:some-very-long-key-name-for-size "x"
MEMORY USAGE demo:mem:test:s
MEMORY USAGE demo:mem:test:some-very-long-key-name-for-size
```

Kỳ vọng key có tên dài hơn có thể tốn nhiều RAM hơn; con số phụ thuộc allocator size classes và Redis encoding. Không bắt buộc tăng đúng từng byte tương ứng từng ký tự.

### 20.3. Kịch bản C — Hash nhiều field

```redis
HSET demo:mem:test:hash f1 "a" f2 "b" f3 "c" f4 "dddddd"
HLEN demo:mem:test:hash
OBJECT ENCODING demo:mem:test:hash
MEMORY USAGE demo:mem:test:hash
MEMORY USAGE demo:mem:test:hash SAMPLES 0
```

Kỳ vọng thấy Hash có encoding và memory usage tương ứng, không lấy `HLEN=4` làm byte size.

### 20.4. Kịch bản D — Chuyển encoding

Trên Redis test:

1. Tạo Hash nhỏ với một vài field ngắn, đo `OBJECT ENCODING` và `MEMORY USAGE`.
2. Thêm các field dần hoặc một value dài đủ để vượt ngưỡng cấu hình.
3. Đo lại encoding/memory usage.
4. Kiểm tra `CONFIG GET hash-max-listpack-*` theo version được dùng.

Kỳ vọng có thể thấy một lần chuyển encoding đi kèm memory jump. Không đổi thresholds trên production chỉ để tạo hiện tượng.

### 20.5. Kịch bản E — SAMPLES 5 so với SAMPLES 0

Tạo một aggregate đủ lớn với phần tử có kích thước khác nhau. So:

```redis
MEMORY USAGE demo:mem:test:aggregate SAMPLES 5
MEMORY USAGE demo:mem:test:aggregate SAMPLES 0
```

Kỳ vọng **có thể khác** do sampling. Nếu giống nhau, không có nghĩa sampling bị vô hiệu: có thể dữ liệu đồng đều hoặc mẫu đã đại diện tốt.

### 20.6. Kịch bản F — TTL overhead

```redis
SET demo:mem:test:ttl "x"
MEMORY USAGE demo:mem:test:ttl
EXPIRE demo:mem:test:ttl 3600
TTL demo:mem:test:ttl
MEMORY USAGE demo:mem:test:ttl
MEMORY STATS
```

Mục tiêu: so key usage và theo dõi overhead expires dictionary; không mong mỗi key TTL tăng đúng 16 byte.

### 20.7. Kịch bản G — DEL và RSS

1. Ghi `INFO memory` trước khi tạo nhiều key test.
2. Tạo dữ liệu đại diện, ghi lại `used_memory_peak` và `used_memory_rss`.
3. Xóa những key test bằng lệnh được phép.
4. Đo lại `used_memory`, `used_memory_rss`, `allocator_rss_bytes`.

Kỳ vọng `used_memory` có thể giảm trước RSS. Đừng restart server hoặc `MEMORY PURGE` chỉ để làm test nếu không có môi trường riêng.

### 20.8. Kịch bản H — INFO so với MEMORY STATS

```redis
INFO memory
MEMORY STATS
```

Kiểm tra các cặp:

```text
INFO used_memory           ≈ STATS total.allocated
INFO used_memory_peak      ≈ STATS peak.allocated
INFO used_memory_overhead  ≈ STATS overhead.total
INFO used_memory_dataset   ≈ STATS dataset.bytes
```

Khi chạy **hai lệnh tuần tự**, Redis có thể có write/expiry/allocator thay đổi giữa các thời điểm. Vì vậy kết quả không cần bằng nhau tuyệt đối đến byte trong một workload đang hoạt động.

### 20.9. Kịch bản I — Redis maxmemory và eviction

Chỉ trong Redis test, thiết lập một ngưỡng `maxmemory` nhỏ **nhưng đủ lớn để Redis hoạt động ổn định**, với một policy có thể eviction:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO stats
INFO memory
```

Sau đó chạy workload cache đã được giới hạn kích thước/rate, quan sát `evicted_keys`, `used_memory`, hit/miss và error count.

Không cung cấp một lệnh `CONFIG SET maxmemory 1mb` chung cho mọi Redis test; nếu dưới startup overhead, có thể ngay lập tức từ chối ghi và tạo kết quả gây hiểu nhầm.

### 20.10. Kịch bản J — RSS gần cgroup limit

Nếu Redis chạy trong container test, so:

```text
INFO used_memory
INFO used_memory_rss
INFO mem_not_counted_for_evict
cgroup memory.current / memory.max
```

Kỳ vọng các số **không bằng nhau tuyệt đối** do các loại memory accounting và thời điểm khác nhau. Không tạo OOM có chủ đích trong môi trường shared để “xác nhận lý thuyết”.

### 20.11. Kịch bản K — Key biến mất giữa SCAN và MEMORY USAGE

1. Dùng `SCAN` để lấy key namespace test.
2. Cho một process test xóa/expire một số key trong lúc scanner chạy.
3. Gọi `MEMORY USAGE` trên key thu được.

Kỳ vọng có **null** cho một số key không còn tồn tại; scanner xử lý gracefully và ghi số lượng missing, không crash toàn batch.

### 20.12. Phiếu ghi kết quả

| Case | Redis version | Type/encoding | Key count | used_memory trước/sau | RSS trước/sau | Kết luận |
| --- | --- | --- | ---: | --- | --- | --- |
| A: empty value | … | String | 1 | … | … | … |
| D: encoding | … | Hash | … | … | … | … |
| E: samples | … | Aggregate | … | … | … | … |
| G: DEL/RSS | … | Nhiều key | … | … | … | … |
| I: eviction | … | Cache test | … | … | … | … |

Các dấu `…` là **ô người học tự điền sau thí nghiệm**, không phải số đã được benchmark.

## 21. Runbook điều tra Redis memory tăng bất thường

Khi alert “Redis memory high” xuất hiện:

### Bước 1 — Xác định metric nào đang cao

Chạy/thu thập:

```redis
INFO memory
MEMORY STATS
INFO stats
INFO persistence
INFO clients
```

Xác định: `used_memory` cao, RSS cao, hoặc **cgroup memory.current** cao? Ba trường hợp cần hướng điều tra khác nhau.

### Bước 2 — Kiểm tra dataset growth

- `used_memory_dataset` và `dataset.bytes` tăng không?
- `keys.count` / `INFO keyspace dbN:keys` tăng không?
- Những namespace nào tạo key mới?
- Có key quá lớn hoặc TTL không được thiết lập?

Nếu dataset và keys cùng tăng: kiểm tra key lifecycle, business retention, TTL, growth do workload mới. Nếu dataset tăng nhưng key count ít thay đổi: kiểm tra **value growth hoặc encoding conversion**.

### Bước 3 — Kiểm tra overhead

- `clients.normal` tăng → xem connection count và output buffers.
- `replication.backlog`, `aof.buffer` tăng → xem replica lag/AOF rewrite.
- `dbXXX.overhead.hashtable.expires` lớn → nhiều TTL keys.
- `overhead.db.hashtable.rehashing` tăng → rehashing tạm (nếu hỗ trợ).

Không kết luận dataset bị leak khi chỉ có replication buffer tăng.

### Bước 4 — Phân biệt fragmentation và RSS retention

So:

```text
allocator_frag_bytes
allocator_rss_bytes
rss_overhead_bytes
used_memory_peak
used_memory_rss
```

Nếu `used_memory` giảm sau khi xóa keys nhưng RSS chưa giảm và `allocator_rss_bytes` cao, khả năng allocator retention đáng xem xét. Nếu `allocator_frag_bytes` cao và liên tục tăng dưới churn, có thể cần đánh giá fragmentation.

### Bước 5 — Xem maxmemory, eviction, TTL và errors

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO stats
```

Đánh giá `evicted_keys` rate, `expired_keys` rate, hit/miss, lỗi `OOM`, số key không TTL và nhu cầu giữ dữ liệu.

### Bước 6 — Kiểm tra persistence/OS/cgroup

```redis
INFO persistence
```

Kiểm tra `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, `current_cow_size`, `current_cow_peak`. Đối chiếu host/container memory, page cache, swap và OOM events.

Nếu cgroup gần limit do COW trong BGSAVE, **thay eviction policy không chắc giải quyết được**. Có thể cần thêm RAM headroom, tối ưu I/O/dataset hoặc điều chỉnh lịch lưu theo RPO.

### Bước 7 — Hành động có kiểm soát và đo lại

Mỗi thay đổi cần một giả thuyết cụ thể:

| Giả thuyết | Đề xuất kiểm chứng | Can thiệp cân nhắc |
| --- | --- | --- |
| Quá nhiều key nhỏ | `keys.count` tăng, median usage thấp, overhead cao | Gộp dữ liệu chọn lọc, giảm key name, TTL phù hợp |
| Key/aggregate lớn bất thường | Top-N `MEMORY USAGE` và encoding | Giới hạn payload, cắt log/Stream, trim hoặc phân mảnh key |
| Client buffer phình | `clients.normal` tăng, `CLIENT LIST` | Tối ưu client slow reader, giới hạn queue/buffer |
| Replica chậm | Replication lag, buffers lớn | Sửa network/replica throughput, đánh giá backlog |
| Allocator retention | `allocator_rss_bytes` cao sau peak | Theo dõi tái sử dụng; cân nhắc purge theo runbook |
| External fragmentation | `allocator_frag_bytes` cao | Benchmark active defrag/điều chỉnh workload |
| COW khi snapshot | `current_cow_peak` cao | Rút thời gian save hoặc tăng headroom |
| Eviction nhiều | `evicted_keys` rate cao, cache miss tăng | Điều chỉnh cache capacity/policy và TTL |

**Đừng vừa đổi cấu trúc key, vừa đổi eviction policy, vừa restart Redis rồi kết luận một trong ba biện pháp đã giải quyết gốc rễ.** Thay từng yếu tố có đo baseline và sau thay đổi.

## 22. Redis Cluster và replication: tính bộ nhớ theo node

Trong Cluster:

- Mỗi primary sở hữu một phần hash slots.
- Replica lưu một bản sao của dataset primary tương ứng.
- `MEMORY STATS` và `INFO memory` được trả **cho node được query**, không là số toàn cụm.
- `MEMORY USAGE key` phải gửi tới node sở hữu key (dùng client cluster-aware) hoặc chấp nhận Redis redirect.

### 22.1. Cách tính tổng bộ nhớ vật lý của topology

Giả sử ba primary và mỗi primary có một replica, mỗi node báo RSS khoảng 4 GiB. Tổng **tổng các RSS theo process** có thể khoảng 24 GiB, nhưng đó không đồng nghĩa dataset unique 24 GiB; replica tạo bản sao và các node có overhead riêng.

Để capacity plan:

1. Đếm primary + replica theo từng shard.
2. Lấy **RSS peak** và COW/buffers từng node.
3. Xem vai trò node và khả năng promote sau failover.
4. Tính failure domain, pod/host memory limits và sự dịch chuyển tải.
5. Không dự báo tổng từ một `INFO memory` của một node.

### 22.2. Replica memory khác primary

Ngay cả khi dataset đã đồng bộ, primary và replica có thể khác `used_memory_rss`, allocator state, client buffers và persistence workload. Tình trạng `used_memory` gần nhau không bảo đảm peak RSS hoặc OOM risk như nhau.

Trong rolling failover, một replica được promote có thể nhận nhiều client write hơn và buffer/allocator growth thay đổi. Các giới hạn RAM nên đủ cho **vai trò có thể chuyển đổi**, không chỉ vai trò hiện tại.

### 22.3. Monitoring theo shard và namespace

Một hệ thống tốt nên có:

- Dashboard theo **node ID, role, shard/slot group, region/AZ**.
- Tổng dataset unique theo primary; tổng RAM infrastructure theo mọi node/process.
- Key size/top-N theo namespace và từng primary, không quét từ một node duy nhất.
- Alert riêng cho instance gần cgroup limit và replica lag.

Tránh sử dụng label chứa **tên từng Redis key** trong Prometheus; số lượng key có thể hàng triệu, gây cardinality explosion.

## 23. Những ngộ nhận cần tránh

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “`MEMORY USAGE` chính là `STRLEN`” | Lệnh tính cả metadata/overhead liên quan key |
| “Key rỗng dùng 0 byte” | Tên key và cấu trúc quản lý vẫn tốn RAM |
| “`MEMORY USAGE` một key ra cùng byte trên mọi Redis version” | Phụ thuộc encoding, allocator, architecture và version |
| “`SAMPLES 0` có nghĩa không lấy mẫu gì” | Nghĩa là xét **toàn bộ nested values** |
| “`SAMPLES 0` an toàn cho mọi aggregate trên production” | Có thể rất tốn thời gian nếu key lớn |
| “Cộng `MEMORY USAGE` mọi key bằng RSS” | Còn server overhead, buffers, fragmentation, process RSS |
| “`MEMORY STATS` là thống kê của key vừa truy vấn” | Nó thống kê **toàn Redis instance** |
| “`keys.bytes-per-key` là memory usage từng key” | Là **trung bình dataset bytes/key** |
| “`dataset.percentage` luôn bằng `used_memory_dataset_perc`” | Khác mẫu số (total allocated vs net after startup) |
| “`used_memory` là RSS” | Allocator memory khác RSS do OS báo |
| “`mem_fragmentation_ratio > 1` chắc chắn memory leak” | Có thể allocator retention hoặc process overhead |
| “`allocator_frag_ratio` giống `allocator_rss_ratio`” | Một chỉ fragmentation; một chỉ resident pages retained |
| “DEL xong RSS phải giảm ngay” | Allocator có thể tái sử dụng page chưa trả OS |
| “`MEMORY PURGE` sẽ xóa các key không cần” | Purge chỉ cố reclaim allocator pages |
| “`maxmemory` là cgroup limit” | Redis policy limit khác container physical limit |
| “`mem_not_counted_for_evict` không tốn RAM thật” | Nó không tính cho eviction nhưng vẫn có thể tiêu thụ RAM |
| “`evicted_keys` là số key hết TTL” | Eviction và expiration là hai cơ chế khác nhau |
| “`SCAN COUNT 100` luôn trả 100 key” | COUNT chỉ gợi ý công việc |
| “`SCAN` cho snapshot nhất quán toàn keyspace” | Key có thể đổi/mất/trùng khi iterate |
| “`INFO memory` trên một Cluster node là tổng cả cluster” | Mỗi node trả metric của chính node đó |
| “Redis không evict thì không thể OOM” | RSS, COW, buffers và cgroup limits vẫn có thể gây OOM |

## 24. Bài tập tự kiểm tra

### Bài 1 — Key rỗng

`SET k ""`, `STRLEN k` trả `0`. `MEMORY USAGE k` có luôn trả `0`?

**Đáp án:** Không. Redis vẫn cần lưu key và metadata/allocations liên quan.

### Bài 2 — Key thiếu

`MEMORY USAGE nonexistent` trả gì?

**Đáp án:** Null/nil, không phải 0.

### Bài 3 — Default SAMPLES

Nếu không truyền `SAMPLES`, Redis dùng bao nhiêu nested samples theo tài liệu?

**Đáp án:** Mặc định `5`.

### Bài 4 — SAMPLES 0

`MEMORY USAGE big:hash SAMPLES 0` có nghĩa gì?

**Đáp án:** Xem toàn bộ nested values để tính, có thể tốn thời gian với Hash lớn.

### Bài 5 — Chênh lệch key length

Vì sao hai key có cùng value nhưng tên dài ngắn khác nhau có thể dùng RAM khác?

**Đáp án:** Tên key cũng cần bộ nhớ và allocator có size classes.

### Bài 6 — Dataset trong MEMORY STATS

`total.allocated=1200 MiB`, `overhead.total=300 MiB`. `dataset.bytes` xấp xỉ bao nhiêu?

**Đáp án:** `900 MiB`.

### Bài 7 — dataset.percentage

Với số liệu bài 6, `dataset.percentage` bao nhiêu?

**Đáp án:** `900/1200×100%=75%`.

### Bài 8 — INFO dataset percentage

`used_memory=1000 MiB`, `used_memory_startup=100 MiB`, `used_memory_dataset=700 MiB`. `used_memory_dataset_perc` xấp xỉ bao nhiêu?

**Đáp án:** `700/900×100%≈77,78%`, không phải 70%.

### Bài 9 — RSS

`used_memory=4 GiB`, `used_memory_rss=6 GiB`. Có thể tuyên bố 2 GiB là fragmentation thuần túy không?

**Đáp án:** Không. Phải xem `allocator_frag_bytes`, `allocator_rss_bytes` và `rss_overhead_bytes`.

### Bài 10 — External fragmentation

`allocator_allocated=4 GiB`, `allocator_active=4,5 GiB`. Chênh lệch gần bao nhiêu?

**Đáp án:** Khoảng `0,5 GiB` external fragmentation/active pages overhead theo mô hình.

### Bài 11 — Allocator RSS retention

`allocator_active=4 GiB`, `allocator_resident=5 GiB`. Field nào giúp nhìn chênh lệch?

**Đáp án:** `allocator_rss_bytes`, khoảng `1 GiB`.

### Bài 12 — maxmemory

Redis có `maxmemory=5 GiB`, nhưng process RSS là 6 GiB. Đây có bắt buộc là bug không?

**Đáp án:** Không. `maxmemory` khác OS RSS và không tính đầy đủ allocator/OS/COW/buffers.

### Bài 13 — Không tính eviction

`mem_not_counted_for_evict` là memory “không tồn tại thật”?

**Đáp án:** Không. Nó chủ yếu là một số transient buffers thực sự tốn RAM nhưng không tính trong ngưỡng quyết định eviction.

### Bài 14 — Expired vs evicted

Tăng `expired_keys` có chứng minh Redis evict vì vượt maxmemory không?

**Đáp án:** Không. Expiration theo TTL khác eviction do memory policy.

### Bài 15 — Sau DEL

Vì sao `used_memory` giảm còn RSS giữ nguyên?

**Đáp án:** Allocator có thể giữ page để reuse, chưa trả OS.

### Bài 16 — MEMORY PURGE

`MEMORY PURGE` có đảm bảo giảm RSS không?

**Đáp án:** Không. Phụ thuộc allocator và trạng thái pages; không xóa dataset.

### Bài 17 — SCAN

`SCAN 0 COUNT 100` có bảo đảm đúng 100 key không? Khi nào dừng?

**Đáp án:** Không; COUNT là hint. Tiếp tục với cursor trả về, dừng khi cursor trở lại `0`.

### Bài 18 — Cluster

Ứng dụng hỏi `INFO memory` trên một primary của Redis Cluster. Con số `used_memory` có tính cả hai primary khác không?

**Đáp án:** Không. Metric thuộc node được hỏi.

### Bài 19 — Java null

Jedis `memoryUsage("not-exist")` trả null. Nếu gán trực tiếp sang `long` sẽ ra sao?

**Đáp án:** Có thể `NullPointerException` do unboxing; phải kiểm tra `Long` nullable.

### Bài 20 — COW

Trong `BGSAVE`, `used_memory` gần như không đổi nhưng cgroup memory tăng 1 GiB. Có thể do đâu?

**Đáp án:** Có thể do child process, copy-on-write hoặc page cache; kiểm tra `INFO persistence current_cow_size` và host/cgroup metrics.

## 25. Checklist triển khai giám sát memory Redis

- [ ] Đã xác định Redis version, node/role, allocator, giới hạn memory của host/container.
- [ ] Giám sát `used_memory`, `used_memory_rss`, `used_memory_peak` và `maxmemory` bằng đơn vị byte.
- [ ] Giám sát cả `allocator_frag_bytes`, `allocator_rss_bytes` và `rss_overhead_bytes`, không chỉ một ratio.
- [ ] Có dashboard `MEMORY STATS total.allocated`, `overhead.total`, `dataset.bytes` và `keys.count` theo node.
- [ ] Hiểu `dataset.percentage` và `used_memory_dataset_perc` có mẫu số khác nhau.
- [ ] Theo dõi `mem_not_counted_for_evict` khi có AOF/replication hoạt động.
- [ ] Theo dõi `maxmemory_policy`, `evicted_keys`, `expired_keys`, cache hit/miss và lỗi write.
- [ ] Theo dõi `current_cow_size`, `rdb_last_cow_size`, `aof_last_cow_size` nếu bật persistence.
- [ ] Đọc OS/container/cgroup memory limits, OOM events và swap pressure độc lập.
- [ ] Khi đánh giá key size, đo bằng `MEMORY USAGE` và ghi rõ `SAMPLES` đã dùng.
- [ ] Phân biệt key không tồn tại (null) với key tồn tại dùng rất ít RAM.
- [ ] Dùng `OBJECT ENCODING` để điều tra memory jump của aggregate.
- [ ] Chỉ dùng `SAMPLES 0` trên key đã chọn, trong điều kiện đo an toàn.
- [ ] Không quét toàn keyspace bằng `KEYS *` trên production.
- [ ] Nếu dùng `SCAN`, có giới hạn tốc độ, xử lý duplicate và key expire giữa hai lệnh.
- [ ] Không xem tổng `MEMORY USAGE` từng key là RSS tuyệt đối của instance.
- [ ] Đối chiếu dữ liệu sau `DEL`/`UNLINK` với allocator retention và lazyfree.
- [ ] Không bật `MEMORY PURGE`/active defrag trên production khi chưa có benchmark/runbook.
- [ ] Không thay `maxmemory`/eviction policy chỉ để làm dashboard đẹp.
- [ ] Khi dùng Redis Cluster, thu thập metric **từng primary/replica**.
- [ ] Kiểm soát ACL để chỉ tài khoản quan sát phù hợp được gọi lệnh introspection.
- [ ] Không ghi toàn bộ key names, thông tin topology hoặc data nhạy cảm vào metric/log.
- [ ] Có thí nghiệm representative workload để so trước/sau tối ưu encoding/TTL/key design.
- [ ] Có một runbook phân biệt dataset growth, buffers, fragmentation, eviction và COW.
- [ ] Sau mọi thay đổi, đo lại memory, latency, hit rate, replication và độ ổn định ứng dụng.

**Ghi nhớ:** `MEMORY USAGE` giúp xem **một key** tốn bao nhiêu byte; `MEMORY STATS` chia nhỏ **bộ nhớ Redis server** thành dataset, overhead, buffers và allocator; `INFO memory` đưa các số đo **allocated, RSS, peak, fragmentation và maxmemory** vào giám sát. Muốn quyết định tăng RAM hay tối ưu key, cần kết hợp cả ba, hiểu sampling và encoding, phân biệt fragmentation với allocator retention, rồi đối chiếu OS/cgroup và tải thực. Không lấy một ratio hoặc một giá trị size của key để suy ra toàn bộ nguy cơ OOM của Redis.

## Tài liệu tham khảo

- [Redis — MEMORY USAGE: tham số SAMPLES, đơn vị byte và nested aggregates](https://redis.io/docs/latest/commands/memory-usage/)
- [Redis — MEMORY STATS: cấu trúc dataset, overhead, allocator và db metrics](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis — INFO: định nghĩa các trường thuộc section memory và stats](https://redis.io/docs/latest/commands/info/)
- [Redis — OBJECT ENCODING và các encoding của kiểu dữ liệu](https://redis.io/docs/latest/commands/object-encoding/)
- [Redis — MEMORY DOCTOR: hỗ trợ chẩn đoán memory](https://redis.io/docs/latest/commands/memory-doctor/)
- [Redis — MEMORY PURGE: yêu cầu allocator trả trang có thể reclaim](https://redis.io/docs/latest/commands/memory-purge/)
- [Redis — Key eviction: maxmemory, policy và các buffer không được tính](https://redis.io/docs/latest/reference/eviction/)
- [Redis — Memory optimization: encodings và fragmentation](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
- [Redis — Persistence: memory headroom và copy-on-write](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — SCAN: cursor iteration, COUNT và tính chất traversal](https://redis.io/docs/latest/commands/scan/)
- [Jedis 7.5.x — memoryUsage, memoryStats, memoryDoctor Java API](https://javadoc.io/static/redis.clients/jedis/7.5.3/redis/clients/jedis/commands/ControlCommands.html)
