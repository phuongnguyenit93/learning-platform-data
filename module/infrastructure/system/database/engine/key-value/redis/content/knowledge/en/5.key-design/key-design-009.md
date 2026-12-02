# Khóa quá lớn, khóa truy cập dày đặc và nguy cơ tập trung tải trong Redis

## 1. Vấn đề bắt đầu từ thiết kế khóa

Redis là hệ thống dữ liệu khóa–giá trị có nhiều kiểu dữ liệu: String, Hash, Set, Sorted Set, List và Streams. Một key có thể lưu một String vài byte, một Hash gồm hàng triệu field hoặc một Sorted Set lớn phục vụ bảng xếp hạng. Ở chiều ngược lại, một key chỉ lưu vài byte vẫn có thể phải xử lý hàng chục nghìn yêu cầu mỗi giây.

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, thiết kế key cần phục vụ cả cache, TTL, persistence, replication, clustering và client Java. Khi lượng dữ liệu hoặc lưu lượng tăng, một lựa chọn key thiếu cân nhắc có thể khiến server bị chiếm CPU, tăng độ trễ đuôi (*tail latency*), lãng phí bộ nhớ, tắc mạng, kéo dài thời gian khôi phục hoặc đẩy toàn bộ tải lên một Redis primary.

**Ba vấn đề cần phân biệt:**

| Khái niệm | Bản chất | Ví dụ | Rủi ro chính |
|---|---|---|---|
| **Big key** | Một key chứa giá trị rất lớn, nhiều phần tử hoặc có footprint bộ nhớ lớn | `HSET tenant:42:users ...` tạo Hash có hàng triệu field | Lệnh xử lý toàn bộ dữ liệu chậm, trả response lớn, xóa/di chuyển tốn tài nguyên |
| **Hot key** | Một key được truy cập quá thường xuyên so với năng lực xử lý của node | `GET price:flash-sale:42` nhận phần lớn yêu cầu của chiến dịch | Tải CPU/mạng, hàng đợi lệnh, thời gian phản hồi tăng |
| **Hot shard / hot node** | Một primary gánh phần lớn dữ liệu hoặc lượng lệnh trong hệ thống nhiều shard | Nhiều key có cùng hash tag `{tenant42}` nên rơi vào một slot | Tăng node khác không giải quyết được nút nghẽn bị tập trung tải |

Ba hiện tượng có thể xảy ra độc lập hoặc đồng thời. Một key lớn chưa chắc nhiều truy cập; một hot key chưa chắc lớn; một hot shard có thể gồm hàng nghìn key nhỏ nhưng cùng chịu tải. **Big key đồng thời hot** thường nguy hiểm hơn vì mỗi yêu cầu đắt, lại xảy ra liên tục.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định big key, hot key và hot shard bằng tín hiệu ứng dụng lẫn Redis.
2. Hiểu ảnh hưởng tới command latency, RAM, network, AOF/RDB, replication và Cluster.
3. Dùng `MEMORY USAGE`, `SCAN`, `SLOWLOG` và thống kê theo shard một cách an toàn.
4. Chọn thiết kế lại cấu trúc dữ liệu, partition key, cache cục bộ, giới hạn phản hồi và tránh cache stampede.
5. Phân tích đánh đổi về tính nguyên tử, truy vấn, TTL, khả năng tổng hợp và độ nhất quán khi chia key.

## 2. Thế nào là một big key?

Một key được gọi là *big key* khi **kích thước hoặc số lượng phần tử** của nó đủ lớn để tạo vấn đề cho mức tải, phần cứng và kiểu thao tác đang dùng. Redis không có một ngưỡng chung áp dụng được cho mọi hệ thống: cùng 2 MiB dữ liệu có thể chấp nhận được với tác vụ nền ít truy cập, nhưng không phù hợp nếu mỗi request HTTP đều `GET` rồi truyền qua mạng.

Big key có ít nhất hai góc nhìn:

- **Dung lượng bộ nhớ:** bao gồm dữ liệu, metadata và overhead của cấu trúc nội bộ. `MEMORY USAGE key` hỗ trợ ước lượng; với cấu trúc lồng nhau, tùy chọn `SAMPLES` ảnh hưởng độ chính xác và chi phí đo.
- **Số phần tử hoặc kích thước phản hồi:** một Hash chứa nhiều field, Sorted Set có nhiều member, Stream dài hoặc List khổng lồ làm các lệnh duyệt toàn bộ phát sinh CPU/response lớn, kể cả từng phần tử rất nhỏ.

| Kiểu dữ liệu | Đo kích thước logic | Thao tác dễ phát sinh công việc lớn |
|---|---|---|
| String | `STRLEN key` (số byte) | `GET` trả toàn giá trị, ghi đè String lớn |
| Hash | `HLEN key` (số field) | `HGETALL`, `HKEYS`, `HVALS` |
| Set | `SCARD key` (số member) | `SMEMBERS` và các phép toán trên tập lớn |
| Sorted Set | `ZCARD key` (số member) | `ZRANGE` không giới hạn, `ZRANGE ... WITHSCORES` trên tập lớn, phép hợp tập |
| List | `LLEN key` (số phần tử) | `LRANGE key 0 -1`, thao tác phải duyệt nhiều phần tử |
| Stream | `XLEN key` (số entry) | Đọc phạm vi rộng, lưu Stream không có chính sách trim |

Các số đo logic không thay thế số byte thật trong RAM. Hai Hash cùng 100.000 field có thể dùng dung lượng khác nhau đáng kể do độ dài tên field, độ dài value, cách mã hóa nội bộ và overhead. Tương tự, *String key ngắn* không mặc nhiên tiết kiệm bộ nhớ nếu cần tạo hàng triệu key riêng rẽ.

### 2.1. Vì sao lệnh trên big key gây chậm?

Redis thực thi phần lớn lệnh dữ liệu của một primary theo thứ tự trên đường xử lý chính. Lệnh xử lý hàng triệu phần tử hoặc chuẩn bị phản hồi lớn có thể làm các lệnh khác phải chờ. Bảng dưới đây chỉ nêu xu hướng; độ phức tạp chính xác phụ thuộc từng lệnh và phiên bản:

| Lệnh | Hành vi chính | Rủi ro |
|---|---|---|
| `GET big:string` | Trả toàn bộ String | Phản hồi lớn, copy/serialize, tắc mạng và bộ đệm client |
| `HGETALL huge:hash` | Trả tất cả field và value | CPU và kích thước response tỷ lệ số field; tăng tail latency |
| `SMEMBERS huge:set` | Trả toàn bộ member | Dùng nhiều RAM cho response, kéo dài thời gian phục vụ |
| `LRANGE huge:list 0 -1` | Đọc danh sách toàn bộ | Response lớn và ứng dụng nhận nhiều dữ liệu không cần thiết |
| `ZRANGE huge:zset 0 -1` | Đọc nhiều phần tử theo thứ tự | Chi phí tăng theo số member được trả về |
| `DEL huge:key` | Xóa key và có thể giải phóng cấu trúc lớn trên luồng lệnh | Có thể gây spike latency |
| `UNLINK huge:key` | Gỡ key khỏi keyspace rồi giải phóng bộ nhớ theo cơ chế bất đồng bộ khi phù hợp | Thường giảm thời gian chặn, nhưng vẫn có tải giải phóng nền |

`HSCAN`, `SSCAN`, `ZSCAN` và `SCAN` giúp chia công việc quét thành nhiều lượt gọi nhỏ hơn, **không biến key lớn thành nhỏ**. Phương pháp này hữu ích để không trả toàn bộ dữ liệu trong một response và tránh dồn công việc vào một lệnh duy nhất. Nếu một key đang chứa một khối dữ liệu quá lớn, vẫn cần thay đổi cách chia key hoặc chính sách giữ dữ liệu.

### 2.2. Hậu quả không dừng ở latency

Big key có thể gây tác động dây chuyền:

- **Memory pressure:** key lớn chiếm tỷ lệ đáng kể RAM. Nếu eviction bật, một nhóm key hot có thể bị đẩy khỏi cache vì các key lớn ít giá trị, hoặc toàn bộ workload chịu áp lực bộ nhớ.
- **Persistence:** snapshot RDB và AOF rewrite cần xử lý trạng thái dữ liệu. Trong quá trình fork và copy-on-write, ghi lên nhiều trang bộ nhớ có thể làm tăng peak memory; hiệu ứng phụ thuộc cấu hình và khối lượng ghi.
- **Replication/failover:** đồng bộ toàn phần hoặc các lần ghi lớn có thể làm tăng lưu lượng, thời gian khởi tạo replica và độ trễ; một lần failover trên bộ dữ liệu lớn cũng cần cân nhắc RTO.
- **Xóa, hết hạn, migration:** giải phóng hoặc truyền dữ liệu lớn giữa các node có thể gây spike, nhất là khi key thường xuyên cập nhật.
- **Application heap:** một phản hồi `HGETALL` rất lớn có thể tạo nhiều object Java, tăng garbage collection và gây OOM ở ứng dụng trước cả khi Redis hết RAM.

## 3. Hot key: rất ít dữ liệu nhưng quá nhiều yêu cầu

Một key được gọi là *hot* vì lượng truy cập hoặc chi phí thao tác vào key vượt khả năng phân bổ tải mong muốn. Một String 20 byte được `GET` liên tục vẫn có thể là hot key, dù không có vấn đề dung lượng.

Ví dụ giá sản phẩm đang flash sale:

```text
                    40.000 request/giây
App instance A ───┐
App instance B ───┤
App instance C ───┼─── Redis primary ── GET product:42:price
App instance D ───┘

Giá trị ở Redis: "99000" (rất nhỏ)
Nhưng mọi yêu cầu đều tranh cùng tài nguyên của một primary.
```

**Hotness không chỉ là QPS.** Cùng 10.000 lệnh/giây, `GET` một String nhỏ có chi phí khác với `HGETALL` một Hash lớn. Nên quan sát đồng thời: request rate theo key/key group, loại lệnh, payload trung bình, CPU, network throughput, độ trễ p95/p99 và vị trí của key trong Cluster.

Một ước lượng giúp hình dung sức ép mạng: **50.000 lượt GET/giây × 3 KiB mỗi phản hồi ≈ 146,5 MiB/giây dữ liệu payload**, chưa tính chi phí giao thức, TCP và các truy cập khác. Khi các request ấy cùng đi vào một primary, tăng số Java thread chỉ tạo thêm cạnh tranh tài nguyên.

### 3.1. Hot read và hot write có giải pháp khác nhau

| Dạng tải | Ví dụ | Hướng xử lý thường dùng |
|---|---|---|
| **Hot read** | Đọc cấu hình, giá, feature flag, số liệu dashboard | Cache tại process, request coalescing, TTL phù hợp, replica đọc nếu chấp nhận dữ liệu trễ |
| **Hot write** | `INCR page:view:today`, cập nhật một leaderboard chung | Phân vùng bộ đếm/tập dữ liệu, gom cập nhật nếu nghiệp vụ cho phép, thiết kế phân phối qua nhiều primary |
| **Hot mixed read/write** | Số dư/stock được đọc và thay đổi liên tục | Phân tích yêu cầu nhất quán trước; cân nhắc thay đổi miền dữ liệu, hàng đợi hoặc authoritative store |
| **Big + hot** | Một Hash lớn bị `HGETALL` mỗi request | Trước tiên giới hạn response và chia model; sau đó giảm request rate |

**Không có ngưỡng QPS tuyệt đối** cho hot key. Cùng key và cấu hình, ngưỡng thay đổi theo CPU, network, I/O, persistence, độ phức tạp lệnh và các workload khác của node. Chỉ số phù hợp là **tải thực đo so với SLO và khả năng đáp ứng**.

### 3.2. Hot key và cache stampede là hai khái niệm liên quan

Cache stampede (*thundering herd*) xảy ra khi nhiều request cùng gặp cache miss, ví dụ TTL hết hạn tại cùng thời điểm, rồi đồng loạt truy vấn database và ghi lại cùng key:

```text
TTL của key hot vừa hết
             |
  1.000 request cùng GET -> nil
             |
  1.000 request cùng gọi database
             |
  Database và Redis chịu cú tăng tải đột ngột
```

Hot key là **đặc tính truy cập thường xuyên**. Stampede là **mẫu bùng nổ tải do nhiều request cùng tái tạo dữ liệu**, có thể xuất hiện với hot key hoặc một tập key cùng hết TTL. Không nên gọi mọi trường hợp hot key là cache stampede.

## 4. Hot shard và tập trung tải trong Redis Cluster

Redis Cluster phân phối key qua **16.384 hash slot**, các slot được gán cho các primary. Theo mặc định, slot được tính từ hash của key; khi key có hash tag dạng `{...}` hợp lệ, Redis sử dụng phần nằm trong cặp ngoặc nhọn đó để tính slot.

Ví dụ:

```text
order:{tenant-42}:1 ─┐
order:{tenant-42}:2 ─┼── cùng hash tag -> cùng slot -> cùng primary
cart:{tenant-42}:8  ─┘

order:{tenant-43}:1 ───── hash tag khác -> có thể sang slot / primary khác
```

Hash tag có ích khi cần nhiều key **cùng slot** để dùng transaction, Lua script hoặc lệnh multi-key trong Cluster. Tuy nhiên, nếu toàn bộ dữ liệu của một tenant lớn đều mang `{tenant-42}` thì việc mở rộng số node không thể tự phân tán key của tenant ấy: một slot chỉ thuộc về một primary tại một thời điểm.

### 4.1. Những kiểu thiết kế gây tập trung tải

- **Hash tag quá rộng:** mọi key của toàn hệ thống gắn `{global}` hoặc mọi key của khách hàng lớn gắn `{tenantId}`.
- **Khóa tổng hợp toàn cục:** `stats:all:views`, `leaderboard:global`, `cart:all-users` là điểm cập nhật chung.
- **Phân mảnh theo thuộc tính lệch:** chia theo country hoặc tenant khi một nhóm chiếm phần lớn lượt truy cập.
- **Dữ liệu và lưu lượng không đồng đều:** số slot mỗi primary gần bằng nhau nhưng một primary chứa phần lớn key hot hoặc key nặng.
- **Một cluster có một primary duy nhất bị đọc/ghi chủ đạo:** thêm replica có thể hỗ trợ một phần *read traffic* nhưng không phân tán mọi thao tác ghi.

### 4.2. Kiểm tra hash slot

Trong Redis Cluster, có thể thử:

```bash
redis-cli -c CLUSTER KEYSLOT 'order:{tenant-42}:1'
redis-cli -c CLUSTER KEYSLOT 'order:{tenant-42}:2'
redis-cli -c CLUSTER KEYSLOT 'order:{tenant-43}:1'
```

Hai lệnh đầu có cùng kết quả slot, lệnh thứ ba có thể khác. Cần xem thêm slot đó đang thuộc primary nào và lượng tải thực tế trên primary, không kết luận mức cân bằng chỉ dựa vào số slot. `CLUSTER KEYSLOT` là lệnh dành cho node Cluster; server standalone không cần/không hỗ trợ cùng cơ chế phân slot.

**Điểm phải chấp nhận khi phân tán key:** những thao tác nhiều key nằm ở **khác hash slot** có thể không thực thi được bằng một lệnh multi-key hay transaction trên Redis Cluster. Một số thư viện Java cung cấp cơ chế phân tách lệnh hoặc tổng hợp kết quả, nhưng không biến nhiều primary thành một giao dịch nguyên tử. Thiết kế chia tải phải tính đến phạm vi nhất quán.

## 5. Phát hiện big key và hot key theo quy trình

Không có một chỉ số duy nhất chẩn đoán được mọi trường hợp. Kết hợp dấu hiệu ứng dụng, phân tích Redis và phân bố tải trên các primary.

### 5.1. Bắt đầu từ triệu chứng

| Triệu chứng | Nhóm nguyên nhân đáng nghi | Cần thu thập |
|---|---|---|
| p99 Redis tăng đột ngột nhưng QPS không tăng nhiều | Lệnh trên big key, lệnh chặn event loop, băng thông bị bão hòa | SLOWLOG, kích thước response, CPU, latency |
| RAM tăng nhanh theo một loại dữ liệu | Big key tăng số phần tử hoặc quá nhiều key | `INFO memory`, `MEMORY USAGE`, `SCAN`, kích thước kiểu dữ liệu |
| Một primary CPU cao, các primary khác nhàn | Hot shard, hot key, phân bố slot không đều | CPU/QPS/bytes per primary, routing, hash tag |
| Database tăng tải sau mỗi đợt hết TTL | Cache stampede hoặc nhiều key hết hạn cùng lúc | Cache hit/miss theo thời gian, TTL pattern, DB QPS |
| Client Java timeout hoặc GC tăng | Response lớn, memory pressure, queueing, backpressure | Heap/GC, payload size, Lettuce/Jedis metrics, server metrics |
| Replica lag hoặc backup lâu | Ghi nhiều, dataset lớn, giant key, persistence pressure | replication offset/lag, AOF/RDB status, memory COW |

Phải phân biệt **nguyên nhân** và **hậu quả**. Timeout Redis có thể do mạng, connection pool, client thread bị nghẽn hoặc primary phải chạy lệnh dài; chỉ tăng timeout sẽ che giấu vấn đề.

### 5.2. Các lệnh quan sát từ Redis

Những ví dụ sau chỉ đọc trạng thái:

```bash
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO cpu
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
redis-cli TYPE app:tenant:42:orders
redis-cli MEMORY USAGE app:tenant:42:orders
redis-cli HLEN app:tenant:42:orders
```

- `INFO memory` cung cấp tổng quan memory và fragmentation; `INFO stats` cho biết số lệnh, cache hit/miss, eviction và các chỉ số tổng hợp tùy phiên bản.
- `INFO cpu` và `INFO commandstats` phản ánh tải CPU/lệnh ở **cấp server hoặc loại lệnh**, không chỉ ra ngay key nào hot.
- `SLOWLOG` lưu lệnh có thời gian thực thi vượt ngưỡng cấu hình, không gồm toàn bộ thời gian client chờ, truyền mạng hay queueing. Hot key sử dụng lệnh `GET` rất nhanh có thể **không xuất hiện** trong SLOWLOG.
- `LATENCY DOCTOR` có ích khi đã bật theo dõi latency bằng cấu hình phù hợp; absence of data không tự chứng minh server không có spike.
- `MEMORY USAGE` ước lượng bộ nhớ của một key; với Hash/Set/Sorted Set có thể chọn tham số `SAMPLES` để thay đổi độ chính xác. Đừng chạy đo sâu hàng loạt key lớn giữa giờ cao điểm.

**Đo số phần tử đúng theo kiểu dữ liệu:**

```bash
redis-cli TYPE app:big:hash
redis-cli HLEN app:big:hash
redis-cli SCARD app:big:set
redis-cli ZCARD app:big:zset
redis-cli LLEN app:big:list
redis-cli XLEN app:big:stream
redis-cli STRLEN app:big:string
```

Các ví dụ trên giả định những key mẫu có đúng kiểu. Gọi `HLEN` trên List/Set có thể trả `WRONGTYPE`; trong công cụ rà soát, đọc `TYPE` trước rồi chọn lệnh thích hợp. Trường hợp key hết TTL giữa `TYPE` và lệnh sau cũng cần được xử lý.

### 5.3. Quét tìm key lớn

```bash
redis-cli --bigkeys
```

`redis-cli --bigkeys` quét keyspace và báo các key nổi bật theo kích thước logic từng kiểu (cách đánh giá cụ thể tùy phiên bản công cụ). Lệnh hữu ích để **khám phá ứng viên**, nhưng chưa thay thế cho đo memory footprint và loại lệnh thực tế. Quá trình quét vẫn tiêu thụ tài nguyên; nên chạy có kiểm soát trong khung ít tải, đặc biệt với kho dữ liệu lớn.

Có thể quét theo prefix:

```bash
redis-cli SCAN 0 MATCH 'app:tenant:*:orders' COUNT 100
```

`SCAN` trả **cursor mới và một batch key**. Phải lặp với cursor mà Redis trả cho tới khi cursor bằng `0`, không giả định một lượt quét trả toàn bộ key. `COUNT` là gợi ý, số key mỗi lần có thể khác; giữa các vòng quét key có thể thêm/xóa và một key có thể xuất hiện lặp. Công cụ kiểm kê phải chấp nhận sự thay đổi đó.

**Redis Cluster:** mỗi primary có keyspace riêng. Chạy thống kê và các lệnh quét trên từng primary liên quan; một lần `SCAN` ở một node hoặc một lần `--bigkeys` không mặc nhiên bao phủ toàn cluster.

### 5.4. Tìm hot key

Redis có thể cung cấp tín hiệu về mức sử dụng key khi cấu hình chính sách **LFU**. Với server và công cụ hỗ trợ:

```bash
redis-cli OBJECT FREQ app:config:global
redis-cli --hotkeys
```

`OBJECT FREQ` và chế độ `--hotkeys` phụ thuộc cấu hình LFU phù hợp (ví dụ chính sách eviction `allkeys-lfu` hoặc `volatile-lfu`) và dùng bộ đếm tần suất **xấp xỉ**, có thời gian suy giảm. Chúng không phải số QPS chính xác theo key; cũng không nên đổi chính sách eviction trên production chỉ để bật một công cụ đo.

Khi không có LFU, có thể dựa vào:

- Metrics ở tầng Java/API: top endpoint, top key group/prefix và volume theo trường nhận diện **đã ẩn hoặc hash** để tránh phát tán dữ liệu nhạy cảm.
- APM/tracing và Redis command timing theo phương pháp lấy mẫu; gắn thẻ *loại key* thay vì ghi toàn bộ key chứa ID cá nhân.
- Tốc độ lệnh, CPU, network, latency **theo primary** và so sánh trước/sau chiến dịch hoặc thay đổi cấu hình.
- Một bản sao dữ liệu/test tái tạo tải, profiler phù hợp; dùng kiểm thử trong môi trường cô lập để xác nhận giả thuyết.

Không dùng `MONITOR` liên tục trên Redis production bận rộn để “xem key nào hot”: nó có thể tạo lượng output rất lớn, tăng tải và làm lộ dữ liệu trong câu lệnh. Nếu bắt buộc điều tra bằng MONITOR, cần giới hạn thời gian, truy cập và lưu trữ dữ liệu quan sát.

## 6. Thiết kế lại big key: giảm đơn vị dữ liệu phải xử lý

Thay đổi thiết kế cần bắt đầu từ **pattern đọc/ghi** và tính nhất quán mong muốn. Không phải cứ một Hash lớn là phải biến toàn bộ field thành key riêng: cách đó có thể tăng đáng kể overhead bộ nhớ và số lệnh.

### 6.1. Chia Hash rất lớn thành các bucket có kích thước có kiểm soát

**Thiết kế ban đầu:**

```text
user:all-profile                (1 Hash)
  field user:1 -> ...
  field user:2 -> ...
  ...
  field user:2_000_000 -> ...
```

**Thiết kế bucket:**

```text
user:profiles:bucket:00         (Hash)
user:profiles:bucket:01         (Hash)
...
user:profiles:bucket:63         (Hash)

bucket = stableHash(userId) modulo 64
field = userId
value = dữ liệu profile đã được serialize
```

Ưu điểm: hạn chế kích thước từng Hash; có thể phân tán trên nhiều slot/primary khi không ép tất cả bucket vào cùng hash tag. Ứng dụng tính bucket bằng hàm băm **ổn định giữa mọi instance**, không dựa vào random hoặc cấu hình Java thay đổi giữa các lần chạy.

Đánh đổi:

- Đọc một user vẫn hiệu quả nếu biết trực tiếp bucket, nhưng thao tác “lấy mọi user” phải duyệt nhiều key.
- Di chuyển từ 64 sang 128 bucket thay đổi ánh xạ, cần kế hoạch migration/versioned key scheme.
- TTL của Hash áp dụng ở mức key (các khả năng TTL theo field phụ thuộc phiên bản và lệnh hỗ trợ); vòng đời dữ liệu không nên bị suy ra tự động.
- Một thao tác nguyên tử trên một Hash không tự động giữ nguyên tính nguyên tử khi chuyển sang nhiều Hash ở nhiều slot.

Với dữ liệu có các trường thường dùng chung, có thể giữ một Hash nhỏ **theo entity** (ví dụ `user:42:profile`) thay vì Hash toàn hệ thống, hoặc tách các field lớn sang key riêng để chỉ đọc khi cần.

### 6.2. Tránh đọc trọn dữ liệu khi chỉ cần một phần

| Thiết kế dễ gây vấn đề | Phương án theo nhu cầu |
|---|---|
| `HGETALL user:42:profile` mọi request dù chỉ cần tên | `HGET`/`HMGET` các field cần thiết |
| `SMEMBERS group:42:members` lấy hàng triệu ID | `SSCAN` và giới hạn batch, hoặc thay đổi mô hình phân trang |
| `ZRANGE ranking:global 0 -1` | `ZRANGE ranking:global 0 99` cho top 100; đọc các cửa sổ hữu hạn |
| `LRANGE queue:all 0 -1` | Thiết kế consumer lấy phần tử dần; dùng Streams nếu cần consumer group và ACK |
| `GET serialized:tenant:42` trả blob hàng MB | Chia theo entity/khối dữ liệu, hoặc chọn hệ lưu trữ thích hợp cho blob lớn |
| Stream tăng vô hạn | Chính sách retention/trim, phân vùng theo stream và lưu trữ dài hạn khi cần |

Chú ý: `HSCAN`/`SSCAN`/`ZSCAN` là thao tác duyệt từng đợt, **không đảm bảo snapshot nhất quán** khi dữ liệu đồng thời thay đổi; có thể xuất hiện phần tử lặp. Pagination bằng offset trên một danh sách đang thay đổi cũng cần quy tắc ổn định nếu API yêu cầu không bỏ sót/trùng.

### 6.3. Giới hạn tăng trưởng và retention

Với Stream dùng như hàng đợi sự kiện:

```redis
XADD events:orders MAXLEN ~ 100000 * type created order_id 42
XLEN events:orders
```

`MAXLEN ~` dùng trimming gần đúng để giảm chi phí so với ràng buộc độ dài tuyệt đối. Đây chỉ là ví dụ **chính sách giới hạn chiều dài**, không bảo đảm dữ liệu đã được consumer xử lý và không tự động giải quyết pending entries, replay, audit hay yêu cầu lưu trữ lâu dài. Với dữ liệu giao dịch, retention phải phù hợp nhu cầu nghiệp vụ và cơ chế xử lý lại.

Với cache String lớn, đặt TTL hợp lý, giới hạn kích thước payload và không cache một object “mọi bản ghi” rồi sửa một trường phải ghi đè toàn bộ blob. Các giá trị rất lớn, truy cập tuần tự hoặc cần lưu bền chính có thể thích hợp hơn ở object storage/database; Redis giữ metadata, index nhỏ hoặc cache phần thường dùng.

### 6.4. Xóa big key an toàn

```redis
UNLINK cache:huge:result
```

`UNLINK` có thể giảm thời gian chặn khi giải phóng cấu trúc lớn nhờ giải phóng bộ nhớ ở nền. Tuy nhiên, nó **không trả lại ngay mọi byte RAM** và không khắc phục nguyên nhân key tiếp tục phình ra. Cần kiểm tra memory sau một khoảng thời gian và bảo đảm không có client vẫn tạo lại key với thiết kế cũ. Nếu key liên quan đến dữ liệu nghiệp vụ quan trọng, phải có chính sách backup, retention và migration trước khi xóa.

## 7. Giảm hot read mà vẫn kiểm soát tính mới của dữ liệu

### 7.1. Thêm cache L1 trong tiến trình Java

Với dữ liệu đọc rất thường xuyên nhưng cập nhật ít, một cache kích thước giới hạn trong mỗi instance Java có thể giảm truy cập Redis:

```mermaid
flowchart LR
    R["HTTP request"] --> L1{"Java local cache có dữ liệu?"}
    L1 -- Có --> APP["Trả từ RAM của ứng dụng"]
    L1 -- Không --> REDIS["GET Redis"]
    REDIS --> SET["Lưu L1 với TTL ngắn/giới hạn bộ nhớ"]
    SET --> APP
```

Ví dụ: cấu hình tính phí vận chuyển chỉ thay đổi vài lần một ngày, nhiều nghìn request mỗi giây. Cache L1 vài giây hoặc vài chục giây có thể cắt phần lớn tải Redis, nhưng cần xác định độ trễ cập nhật chấp nhận được.

**Các ràng buộc phải nêu rõ:**

- Mỗi instance Java có bản sao riêng; sửa key tại Redis **không tự xóa** các bản sao ở mọi process.
- TTL ngắn làm dữ liệu eventually consistent; TTL dài hơn giảm tải nhưng tăng nguy cơ stale data.
- Cần chặn số lượng entry/bộ nhớ L1, tránh tự tạo một big cache trong Java heap.
- Nếu cần cập nhật nhanh, có thể thêm thông báo invalidation bằng Pub/Sub, versioned keys hoặc client-side caching phù hợp; vẫn cần xử lý kết nối lại và trường hợp bỏ lỡ thông báo.
- Không chọn cache L1 có TTL dài cho dữ liệu như số dư, quyền truy cập, stock hoặc thông tin có yêu cầu nhất quán mạnh nếu thiết kế chưa giải quyết được tính mới.

### 7.2. Đọc từ replica khi nghiệp vụ chấp nhận độ trễ

Trong kiến trúc primary/replica, có thể định tuyến một phần **read-only traffic** sang replica để giảm CPU/network của primary. Giải pháp chỉ phù hợp nếu ứng dụng chấp nhận replica có thể **chưa thấy lần ghi gần nhất** do replication bất đồng bộ. Hot write lên một key vẫn phải qua primary sở hữu key.

Đọc từ replica còn cần cân nhắc failover, replica lag, phân bố kết nối và cơ chế xác nhận dữ liệu. Không dùng “có nhiều replica” làm bằng chứng rằng throughput ghi vào một key đã tăng.

### 7.3. Hạn chế cache stampede

Với key cache có lượt truy cập cao, nên kết hợp một số kỹ thuật:

1. **TTL jitter có giới hạn:** phân tán thời điểm hết hạn của **nhiều key** được tạo cùng lúc. Không áp dụng tùy tiện cho key có deadline nghiệp vụ cứng.
2. **Request coalescing/single flight:** cùng một process Java, nhiều request cùng miss chỉ tạo một tác vụ tải lại; các request còn lại dùng chung kết quả.
3. **Stale-while-revalidate:** phục vụ bản cũ có kiểm soát trong khi một worker cập nhật nếu nghiệp vụ cho phép; cần định nghĩa thời gian stale tối đa.
4. **Distributed lock/lease nếu thật sự cần:** `SET lock:key token NX PX milliseconds` giúp chọn một bên tải lại. Phải dùng token và thao tác unlock có kiểm tra, tính đến lease hết hạn, process chết và retry. Lock Redis dạng lease **không thay thế** cơ chế bảo đảm tính đúng của cập nhật tài chính hoặc hệ thống yêu cầu đồng thuận.
5. **Admission control và giới hạn tải backend:** rate limit, backoff, queue hoặc fallback để cache miss không phá hỏng database.

Ví dụ với Lettuce, thêm một khoảng TTL biến thiên nhỏ khi cache dữ liệu có thể tái tạo:

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.concurrent.ThreadLocalRandom;

static void cacheWithJitter(
        RedisCommands<String, String> redis,
        String key,
        String payload) {
    long baseTtlSeconds = 3600L; // TTL nền 1 giờ
    long extraSeconds = ThreadLocalRandom.current().nextLong(0, 301);
    redis.setex(key, baseTtlSeconds + extraSeconds, payload);
}
```

Đoạn mã áp dụng khi có nhiều key cache tương tự, có thể chấp nhận TTL từ 60 đến 65 phút và `payload` là String hợp lệ. Nó **không tự ngăn** stampede nếu mọi request cùng miss trên **một hot key duy nhất**; trường hợp đó cần single flight/refresh trước hạn hoặc điều tiết truy cập.

## 8. Xử lý hot write và tổng hợp theo bucket

### 8.1. Vấn đề của bộ đếm toàn cục

```redis
INCR metric:page:homepage:views:2026-11-29
```

`INCR` là thao tác nguyên tử trên một primary; nhiều client cùng gọi không gây lost update trong điều kiện server thực thi bình thường. Nhưng hàng trăm nghìn lệnh `INCR` vẫn phải được xử lý tại primary sở hữu key đó. Một lệnh nguyên tử **không đồng nghĩa được tự động phân tán CPU qua nhiều primary**.

### 8.2. Chia bộ đếm thành nhiều bucket

Ví dụ 16 bucket:

```text
metric:page:homepage:views:2026-11-29:00 ->  350
metric:page:homepage:views:2026-11-29:01 ->  421
...
metric:page:homepage:views:2026-11-29:15 ->  385

Tổng lượt xem = SUM(16 bucket)
```

Các ứng dụng chọn bucket bằng một hàm băm ổn định từ request ID/user ID hoặc một phương pháp phân bổ thích hợp. **Tránh hash tag cố định** cho tất cả bucket nếu mục tiêu là phân tán trên nhiều primary của Redis Cluster.

Với mỗi lượt xem, client cập nhật đúng một key bucket:

```java
import io.lettuce.core.api.sync.RedisCommands;

static void countView(
        RedisCommands<String, String> redis,
        String stableRequestId,
        String day) {
    int bucket = Math.floorMod(stableRequestId.hashCode(), 16);
    String key = String.format(
            "metric:page:homepage:views:%s:%02d", day, bucket);
    redis.incr(key);
}
```

Đoạn ví dụ minh họa **phân bucket**, không đảm bảo đếm chính xác khi request được xử lý lại: cùng một request ID được retry vẫn có thể gọi `INCR` nhiều lần. Nếu cần đếm **mỗi sự kiện đúng một lần**, phải bổ sung idempotency/deduplication, xác định nơi lưu trạng thái và đánh giá failure mode.

**Đánh đổi khi phân tán ghi:**

- Việc đọc tổng cần lấy nhiều key và cộng; số liệu có thể **không phải snapshot tức thời** khi các bucket vẫn đang thay đổi.
- `MGET` đa key trên Cluster chịu ràng buộc cùng slot nếu gửi trực tiếp tới server; khi bucket ở nhiều slot, ứng dụng phải đọc riêng theo node hoặc dùng client hỗ trợ scatter/gather, rồi tự tổng hợp. Việc tổng hợp đó không phải giao dịch nguyên tử toàn cluster.
- Bucket quá ít vẫn hot; bucket quá nhiều làm tăng key count, bộ nhớ, mạng và chi phí truy vấn tổng.
- Mỗi bucket cần lifecycle/TTL phù hợp. Ghi `INCR` không tự tạo TTL; phải thiết kế đặt expiry an toàn, tránh thao tác nhiều bước gây race condition.
- Những bất biến mạnh như tồn kho không âm hoặc số dư kế toán **không thể** chỉ đổi sang bucket mà vẫn bảo đảm đúng.

### 8.3. Với dữ liệu cần thứ tự hoặc giao dịch chính xác

Nếu nghiệp vụ đòi hỏi một thứ tự cập nhật chặt chẽ cho một entity (ví dụ trừ stock không âm), hãy cân nhắc:

- Giữ đơn vị nhất quán theo entity trên một shard và **đánh giá throughput tối đa có thể chấp nhận**.
- Phân chia domain/ownership thật sự, ví dụ tồn kho theo kho hàng thay vì một số dư toàn cục, nếu mô hình nghiệp vụ cho phép.
- Đưa yêu cầu ghi vào Streams/queue và phân vùng consumer theo entity ID để tuần tự hóa xử lý tại tầng ứng dụng. Phải thiết kế ACK, retry, idempotency, pending entries và bảo đảm persistence phù hợp; queue không tự tạo “exactly once”.
- Coi hệ thống giao dịch chính là nguồn dữ liệu đáng tin cậy khi cần ACID hoặc phối hợp đa hệ thống; Redis có thể giữ cache/index/derived counters.

**Không** phân tán số dư tài khoản thành nhiều key rồi đọc tổng để quyết định chi tiêu, trừ khi có một giao thức nhất quán riêng đủ mạnh. Tăng throughput không được đánh đổi bằng lost update hoặc vi phạm bất biến.

## 9. Thiết kế hash tag để phân tán tải mà vẫn hỗ trợ multi-key

Thiết kế key cần đặt song song hai yêu cầu: **nhiều key liên quan có cần atomically thao tác cùng nhau không?** và **chúng có cần phân tán qua nhiều primary không?**

| Kiểu key | Ưu điểm | Rủi ro |
|---|---|---|
| `cart:{user:42}`, `coupon:{user:42}` | Hai key cùng slot; thuận tiện thao tác multi-key trên một user | Nếu một user quá hot, slot đó chịu tải cao |
| `cart:{tenant:acme}:user:42`, `cart:{tenant:acme}:user:43` | Tất cả key tenant cùng slot | Tenant lớn có thể trở thành hot shard rất nặng |
| `cart:{user:42}:items`, `cart:{user:43}:items` | Phân tán theo user; tương tác mỗi user vẫn dễ gom trong một slot | Truy vấn multi-user vượt slot phải xử lý khác |
| `metric:views:bucket:00` đến `...:63` không có hash tag chung | Có cơ hội phân tán các key qua nhiều slot | Tổng hợp và thao tác đa bucket không nguyên tử |

Lưu ý, key không có hash tag cũng có thể **tình cờ** cùng slot; key có hash tag khác nhau cũng có thể hash trùng slot. Tính phân tán thực tế phải được đo bằng `CLUSTER KEYSLOT` và topology, không suy ra chỉ từ tên.

### 9.1. Đừng vội đặt mọi key cùng một hash tag

Một anti-pattern phổ biến là đặt `{global}` vào tất cả key để tránh lỗi `CROSSSLOT` khi gọi lệnh multi-key. Điều này vô tình biến Redis Cluster thành một điểm xử lý tập trung đối với hầu hết dữ liệu của ứng dụng. Thay vì vậy:

1. Xác định **ranh giới transaction thật sự**: một user, một order, một warehouse hay một bucket.
2. Chỉ dùng hash tag cho nhóm key bắt buộc đồng vị trí.
3. Với truy vấn tổng hợp xuyên nhóm, thiết kế bước fan-out/aggregate có kiểm soát, vật hóa chỉ số hoặc dùng công cụ lưu trữ phù hợp.
4. Kiểm thử chênh lệch tải giữa primary với dữ liệu thật, đặc biệt tenant lớn và mùa cao điểm.

Redis Cluster chia **hash slot**, không trực tiếp chia đều số yêu cầu từng key. Chuyển các slot khác tới node mới sẽ không giải quyết triệt để một key duy nhất chiếm phần lớn tải; để xử lý hot key đó phải thay đổi cách ứng dụng truy cập hoặc chia dữ liệu.

## 10. Chi phí và rủi ro khi sửa thiết kế key

Đổi từ một key sang nhiều key là thay đổi **hợp đồng dữ liệu**. Cần quản lý migration và consistency một cách có chủ đích:

| Rủi ro | Câu hỏi phải trả lời | Cách giảm thiểu |
|---|---|---|
| **Mất tính nguyên tử** | Bất biến trước đây nằm trong một key nay nằm ở đâu? | Định nghĩa lại đơn vị nguyên tử; không giả định transaction xuyên slot |
| **Đọc kép/ghi kép** | Trong lúc migration, version cũ và mới có thể lệch? | Versioned namespace, kiểm tra reconciliation, cutover theo giai đoạn |
| **Thay đổi hàm hash** | Thêm số bucket làm key cũ nằm ở đâu? | Gắn version bucket, có bản đồ chuyển đổi thay vì đổi modulus đột ngột |
| **TTL bị lệch** | Có bucket hết hạn sớm trong lúc tổng hợp? | Quy định retention thống nhất, monitor số key thiếu |
| **Bộ nhớ tăng** | Nhiều key nhỏ gây overhead metadata? | Đo `MEMORY USAGE` và total memory trước/sau |
| **Tăng fan-out** | Một request cần chạm bao nhiêu shard? | Giới hạn số bucket, cache kết quả tổng hợp, batch hợp lý |
| **Tái thử lệnh** | Client timeout sau ghi có thể gửi lại? | Idempotency và chiến lược retry theo từng command |
| **Khó rollback** | Mô hình cũ còn nhận ghi trong thời gian chuyển đổi? | Có quy trình chuẩn hóa dữ liệu và kiểm tra trước khi tắt ghi cũ |

### 10.1. Quy trình chuyển một big Hash sang nhiều bucket

Ví dụ đang có `user:all-profile` rất lớn và muốn chuyển sang `user:profiles:v2:bucket:NN`:

1. Đo kích thước và cách sử dụng hiện tại: `HLEN`, `MEMORY USAGE`, tỷ lệ `HGET`/`HGETALL`, latency và memory headroom.
2. Chọn số bucket dựa trên phân bố thực tế, cách truy cập và ranh giới nguyên tử. Thêm prefix `v2` để tránh nhầm schema.
3. Viết công cụ chuyển dữ liệu theo batch bằng `HSCAN`; kiểm soát tốc độ để không ảnh hưởng production. Kết quả quét có thể trùng, dữ liệu có thể thay đổi trong lúc quét.
4. Nếu hệ thống còn ghi vào v1, phải có chiến lược đồng bộ thay đổi (ví dụ dual-write có xử lý lỗi, change stream/event log hoặc thời gian dừng ghi kiểm soát). Chỉ quét một lần không đảm bảo bản sao v2 đầy đủ khi v1 tiếp tục thay đổi.
5. Chạy kiểm tra dữ liệu, đối chiếu số field và giá trị theo mẫu/tập đầy đủ phù hợp; thử đường đọc v2, kiểm tra tải mỗi primary.
6. Cutover bằng feature flag hoặc định tuyến có kiểm soát; quan sát cache hit, lỗi, timeout, dữ liệu lệch.
7. Chỉ khi xác nhận v2 ổn định và có phương án khôi phục, mới dọn dữ liệu cũ. Dùng `UNLINK` phù hợp cho key lớn và kiểm tra memory sau xử lý.

Trong Java, phải bảo đảm mọi service và batch job dùng **cùng hàm ánh xạ bucket**. Một ứng dụng ghi bucket bằng `hashCode() % 64` còn ứng dụng khác đọc bằng một thuật toán khác sẽ biến dữ liệu thành “mất key”, dù Redis vẫn lưu đúng.

## 11. Một ca điều tra mẫu: sự kiện giảm giá làm p99 tăng

**Tình huống:** Redis Cluster ba primary phục vụ một nền tảng mua sắm. Khi flash sale bắt đầu, p99 request Java tăng từ 25 ms lên hơn 400 ms. Tổng memory cluster vẫn dưới ngưỡng cảnh báo; một primary CPU cao gần bão hòa, hai primary khác còn nhàn.

**Tín hiệu sơ bộ:**

- Nhóm request `GET campaign:2026:11:29:price` tăng mạnh; mỗi giá trị chỉ vài chục byte.
- Toàn bộ key của chiến dịch dùng hash tag `{campaign:2026-11-29}`, nên cùng rơi vào một slot.
- Khi TTL của key giá hết hạn, hàng trăm ứng dụng cùng lấy dữ liệu từ database để nạp lại.
- `SLOWLOG` không có một lệnh lớn bất thường vì mỗi `GET` riêng lẻ rất nhanh.

**Phân tích:** đây chủ yếu là **hot read + hot shard**, đồng thời có **stampede lúc hết TTL**, chứ không phải big key. Tăng timeout có thể giảm một số lỗi nhưng không loại bỏ nguyên nhân.

**Hướng cải thiện:**

1. Thêm cache L1 TTL ngắn cho giá nếu chấp nhận trễ cập nhật; cơ chế invalidation khi giá thay đổi.
2. Với cache miss, dùng single flight để tránh nhiều luồng trong cùng instance cùng tải từ database.
3. Tránh dùng một hash tag chung cho mọi key chiến dịch nếu không cần multi-key atomicity; giữ hash tag theo đối tượng thực sự cần giao dịch.
4. Nếu vẫn cần đọc trực tiếp Redis ở QPS cao, đánh giá các replica cho luồng đọc được phép trễ, kèm đo replication lag.
5. Đặt SLO và quan sát: QPS Redis per primary, p95/p99, cache hit của L1, số lần database reload, CPU/network và lỗi từ client Java.

**Kiểm chứng:** chạy workload mô phỏng trong môi trường kiểm thử, so sánh số request tới Redis, phân bố CPU/slot, database QPS và p99 trước/sau. Không dùng việc “một lần benchmark tăng throughput” thay cho khả năng hoạt động đúng khi cập nhật giá và failover.

## 12. Thực hành trong Redis lab

Chỉ thực hiện các lệnh tạo dữ liệu dưới đây ở môi trường học tập. Các key sử dụng prefix `lab:key-design:` và có thể xóa sau khi hoàn thành.

### Bài 1 — Nhận diện một Hash lớn dần

```bash
redis-cli HSET lab:key-design:users user:1 Alice user:2 Bob
redis-cli HLEN lab:key-design:users
redis-cli MEMORY USAGE lab:key-design:users
redis-cli HGET lab:key-design:users user:1
redis-cli HSCAN lab:key-design:users 0 COUNT 10
```

Hãy bổ sung thêm dữ liệu giả lập theo từng batch có giới hạn, quan sát `HLEN`, `MEMORY USAGE` và độ dài phản hồi của `HGETALL` trong lab. Giải thích vì sao việc tăng từ 2 lên 20.000 field có thể thay đổi đáng kể tác động của `HGETALL` trong khi `HGET` chỉ lấy một field.

### Bài 2 — Một key nhỏ vẫn có thể hot

```bash
redis-cli SET lab:key-design:promo:price 99000
redis-cli STRLEN lab:key-design:promo:price
redis-cli MEMORY USAGE lab:key-design:promo:price
```

Thiết kế một workload giả lập trong môi trường cô lập với nhiều client cùng `GET` key trên. Theo dõi CPU và p95/p99 thay vì chỉ nhìn `STRLEN`. Mô tả cách cache L1 làm giảm số request thực sự tới Redis; thảo luận ảnh hưởng nếu giá thay đổi trong thời gian cache L1 còn sống.

### Bài 3 — Thử hash slot

Trong Redis Cluster lab:

```bash
redis-cli -c CLUSTER KEYSLOT 'cart:{tenant42}:user:1'
redis-cli -c CLUSTER KEYSLOT 'cart:{tenant42}:user:2'
redis-cli -c CLUSTER KEYSLOT 'cart:{user:1}:items'
redis-cli -c CLUSTER KEYSLOT 'cart:{user:2}:items'
```

Hai key đầu có cùng slot. Với hai key sau, slot thường khác nhau (không bảo đảm không va chạm về mặt hash). Hãy giải thích vì sao hash tag toàn tenant thuận tiện cho một số multi-key command nhưng có thể tạo hot shard khi tenant rất lớn.

### Bài 4 — Thiết kế phân mảnh bộ đếm

Tạo 8 key bộ đếm theo bucket; cho các Java thread tăng vào những bucket xác định và kiểm tra giá trị tổng bằng cách cộng các lần đọc. Sau đó:

- Mô tả điểm khác nhau giữa **mỗi `INCR` nguyên tử** và **tổng nhiều bucket nhất quán tức thời**.
- Cho biết cần lưu trạng thái gì nếu API retry một request và không được phép đếm hai lần.
- Đề xuất cách chuyển từ 8 sang 16 bucket mà vẫn đọc được dữ liệu lịch sử.
- Phân tích tại sao nhiều key bucket có thể làm memory overhead tăng.

## 13. Câu hỏi tự kiểm tra

1. Một String 10 byte nhận 100.000 lượt `GET`/giây là big key hay hot key? Vì sao?
2. Một Hash có 1 triệu field nhưng mỗi phút chỉ `HGET` một field có rủi ro gì? Rủi ro nào khác khi gọi `HGETALL`?
3. Tại sao `HLEN` không đủ để đo chính xác bộ nhớ Hash?
4. Vì sao `SLOWLOG` có thể không tìm được hot key bị đọc rất thường xuyên?
5. `redis-cli --bigkeys` và `--hotkeys` khác nhau ở mục đích và điều kiện sử dụng ra sao?
6. Tại sao `SCAN` giúp chia nhỏ công việc nhưng không làm một Hash lớn trở thành nhiều key nhỏ?
7. Hash tag `{tenant42}` ảnh hưởng tới phân phối tải Redis Cluster như thế nào?
8. Vì sao thêm Redis replica có thể tăng read capacity nhưng không tự tăng write capacity của một hot counter?
9. Chia một counter thành 32 bucket làm mất những tính chất nào của việc đọc/ghi một key duy nhất?
10. Nên xử lý ra sao nếu cache miss hàng loạt xuất hiện đúng lúc một hot key hết hạn?
11. Vì sao dùng `UNLINK` không thể xem là biện pháp duy nhất xử lý big key?
12. Khi thay đổi số bucket, tại sao cần versioned naming và kế hoạch migration?

## 14. Tổng kết nguyên tắc thiết kế

| Khi phát hiện | Ưu tiên kiểm tra | Hướng giải quyết |
|---|---|---|
| **Key lớn** | Loại dữ liệu, số phần tử, `MEMORY USAGE`, truy vấn toàn bộ | Giới hạn response, chia theo entity/bucket, retention, `UNLINK` khi dọn dẹp |
| **Key bị đọc dày đặc** | Read QPS, payload, p99, cache hit, dữ liệu có cần mới tức thời không? | Cache L1, request coalescing, replica đọc phù hợp, điều chỉnh TTL/invalidation |
| **Key bị ghi dày đặc** | Write QPS, bất biến nghiệp vụ, độ chính xác, khả năng retry | Partition theo domain/bucket, idempotency, queue/stream xử lý phù hợp |
| **Một primary nóng** | CPU/network/QPS theo primary, hash tags, slot mapping | Thiết kế lại hash tag/partition, rebalance slot khi thích hợp |
| **Miss bùng nổ** | TTL đồng loạt, số luồng reload, tải database | Jitter, single flight, stale-while-revalidate, giới hạn tải |

Điểm mấu chốt: thiết kế key tốt không chỉ giúp đọc ghi đúng và có tên rõ ràng. Nó phải giới hạn được **chi phí của một thao tác**, **khối lượng dữ liệu trong một key** và **mức tải mà một shard phải chịu**. Luôn dựa vào pattern truy cập, số đo thực tế và ranh giới nguyên tử để quyết định chia khóa; giải pháp giảm tải chỉ thật sự có ích khi giữ được tính đúng của nghiệp vụ.
