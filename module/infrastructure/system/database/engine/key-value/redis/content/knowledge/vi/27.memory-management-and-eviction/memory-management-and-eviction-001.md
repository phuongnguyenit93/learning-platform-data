# Các thành phần bộ nhớ: dữ liệu, cấu trúc và bộ đệm trong Redis

## 1. Vì sao 100 MB dữ liệu không nhất thiết chỉ tốn 100 MB RAM?

Redis phục vụ dữ liệu chủ yếu từ bộ nhớ, nhưng **kích thước giá trị mà Java gửi vào** không đồng nghĩa lượng RAM tiến trình Redis sử dụng. Ngoài bytes của String, Hash, List, Set, Sorted Set hoặc Stream, Redis cần các đối tượng nội bộ, bảng băm, metadata, TTL, buffer mạng, trạng thái replication và vùng do bộ cấp phát quản lý.

Ví dụ một hệ thống học tập lưu 1 triệu key dạng `course:42:status -> "on"`. Tổng bytes của các giá trị `"on"` chỉ khoảng 2 MB, nhưng tiến trình Redis cần nhiều hơn để giữ **tên key**, đối tượng key/value, entry của bảng từ điển, con trỏ, allocator bookkeeping và dung lượng dự phòng. Nếu còn bật replicas, Pub/Sub, Streams hoặc AOF, mỗi loại làm phát sinh chi phí riêng.

```text
                             BỘ NHỚ TIẾN TRÌNH REDIS
  +----------------------------------------------------------------+
  | Dataset: key + value + metadata + biểu diễn nội bộ             |
  |   Strings / Hashes / Lists / Sets / Sorted Sets / Streams      |
  +----------------------------------------------------------------+
  | Runtime overhead: hash tables, expires dict, client metadata  |
  +----------------------------------------------------------------+
  | Buffers: client input/output, Pub/Sub, replica, backlog, AOF   |
  +----------------------------------------------------------------+
  | Lua/Functions, module allocations, cấu trúc quản lý server    |
  +----------------------------------------------------------------+
  | Allocator: unused pages, fragmentation, resident allocations  |
  +----------------------------------------------------------------+
  | Fork/COW khi RDB/AOF rewrite; stack, mappings, OS-level RSS    |
  +----------------------------------------------------------------+

     Payload bytes != MEMORY USAGE(key) != used_memory != RSS
```

**Mục tiêu học tập:**

1. Tách phần payload, overhead cấu trúc dữ liệu, metadata key/TTL và bộ đệm kết nối.
2. Nhận biết các cách mã hóa nội bộ (*encodings*) khiến hai tập dữ liệu có cùng số phần tử nhưng tốn RAM khác nhau.
3. Hiểu sự khác biệt giữa `used_memory`, `used_memory_rss`, bộ nhớ dataset, allocator fragmentation và copy-on-write (COW).
4. Biết đo bằng `INFO memory`, `MEMORY STATS`, `MEMORY USAGE`, `OBJECT ENCODING`, `CLIENT LIST`.
5. Phân biệt maxmemory eviction với expiration và với dữ liệu bị thiếu sau failover.
6. Thiết kế key, cấu trúc dữ liệu và giới hạn buffer phù hợp với Redis/Java production.

Phạm vi của bài là một phần module `DATABASE_ENGINE_KEY_VALUE_REDIS`; ví dụ được viết bằng tiếng Việt và chỉ thao tác trên key có tiền tố `lab:` trong môi trường thử nghiệm. Các trị số/encoding phụ thuộc Redis version, build, kiến trúc 32/64-bit, allocator và kích thước dữ liệu. Không xem các ngưỡng minh họa là cam kết RAM.

## 2. Ba góc nhìn kích thước: payload, logical allocation và RSS

Một điều cần làm rõ ngay từ đầu:

| Khái niệm | Đo điều gì? | Dùng để làm gì? |
| --- | --- | --- |
| **Payload bytes** | Số byte chuỗi/field/value hoặc nội dung nghiệp vụ trước khi Redis đóng gói. | Ước lượng dung lượng dữ liệu thô; thường thấp hơn RAM thực. |
| **Per-key memory usage** | Ước lượng bytes gắn với key và value theo cách Redis tính toán. | So sánh schema và encoding cho một key. |
| **`used_memory`** | Bytes Redis đã cấp phát qua memory allocator để phục vụ dữ liệu và cấu trúc runtime theo đo lường Redis. | Theo dõi ngân sách Redis và cơ chế `maxmemory` (có ngoại lệ). |
| **`used_memory_rss`** | Resident Set Size của tiến trình, được OS ghi nhận đang ở RAM. | Theo dõi RAM thực tế ở góc nhìn hệ điều hành. |
| **`used_memory_peak`** | Giá trị `used_memory` cao nhất được Redis ghi nhận từ khi process chạy. | Phát hiện đỉnh dùng RAM, không phải hiện trạng. |
| **Allocator active/resident** | Vùng trang allocator đã kích hoạt hoặc đang resident. | Phân tích internal fragmentation và vùng RAM allocator giữ lại. |
| **Fork/COW** | Pages bị sao chép khi Redis ghi dữ liệu trong lúc child process snapshot/rewrite. | Ước lượng headroom cho RDB/AOF rewrite. |

Không suy ra ngay **memory leak** nếu `used_memory_rss > used_memory`. Allocator có thể giữ lại các pages đã được giải phóng trong logic Redis; fragmentation và đặc điểm OS cũng làm RSS cao hơn. Ngược lại, có tình huống đặc biệt RSS gần/nhỏ hơn used allocation do swapping/mapping, và phải đối chiếu OS/container metrics.

### Một phép so sánh hữu ích

```text
Payload String:      20 bytes
Key name:            30 bytes
Per-key structure:    ... bytes
Allocator overhead:   ... bytes
Other runtime:        ... bytes
RSS/OS pages:         ... bytes
```

Các dòng dấu `...` không phải con số cố định. Chúng phụ thuộc vào encoding, phiên bản Redis và nhiều yếu tố khác. Vì thế, **hãy đo trên key/schema thực tế** thay vì áp một hệ số “Redis luôn tốn 2×” cho mọi ứng dụng.

## 3. Bản đồ chi phí bộ nhớ theo lớp

Có thể chia RAM của Redis thành năm nhóm để điều tra:

1. **Dữ liệu và biểu diễn nội bộ:** tên key, value bytes, listpack/hashtable/skiplist/radix tree, metadata đối tượng.
2. **Metadata quản lý:** keyspace dictionary, cấu trúc expires, tracking nội bộ, replication state, client state.
3. **Buffer động:** input/output của các client, Pub/Sub/slow consumer, replica output/backlog, AOF buffer.
4. **Mã chạy trên server và module:** Lua/Functions, script/function libraries, module allocations/indices theo sản phẩm.
5. **Chênh lệch cấp phát và OS:** allocator fragmentation, RSS overhead, copy-on-write, bộ nhớ của các tiến trình con khi snapshot/rewrite.

**Một số nhóm chồng lấn về số liệu.** Ví dụ output buffer có thể đã được tính trong `used_memory` và được biểu diễn lại trong thống kê `MEMORY STATS`. Không cộng thủ công `used_memory + clients.normal + overhead.total` rồi gọi đó là tổng RAM: bạn sẽ **đếm trùng**.

### Những tình huống thường gặp

| Hiện tượng | Vùng nên nghi ngờ trước |
| --- | --- |
| Triệu key ngắn, value 1–3 ký tự | Overhead của key/entry/bảng băm và allocator |
| Hash có hàng nghìn field cực nhỏ | Encoding, ngưỡng chuyển đổi và field/value length |
| Pub/Sub subscriber chậm | Client output buffer và backlog chưa đọc |
| Một replica ngắt mạng liên tục | Replication buffer, backlog và resync |
| RAM RSS tăng sau xóa dữ liệu | Fragmentation, allocator pages chưa trả OS |
| RSS tăng mạnh khi `BGSAVE` | Fork/copy-on-write hoặc disk/IO làm child tồn tại lâu |
| Stream dài với nhiều pending | Stream entries và metadata consumer group/PEL |
| Bật RedisJSON/Search module | Module indexes, parser/cache và dữ liệu module |

Để chẩn đoán đúng, đo **trước và sau một thay đổi có kiểm soát** theo cùng workload.

## 4. Đối tượng key/value trong Redis: vì sao key cũng tốn RAM

Redis giữ dữ liệu trong keyspace dictionary. Một key thường cần:

- **Tên key:** dãy bytes như `app:course:42:title`, được lưu bằng biểu diễn string nội bộ.
- **Entry trong dictionary:** cấu trúc ánh xạ từ key đến value, pointer và buckets của hash table.
- **Value object hoặc biểu diễn nội bộ:** có thể là số nguyên được tối ưu, String raw, hashtable, listpack, quicklist, skiplist hoặc cấu trúc khác.
- **Thông tin gắn với key:** chẳng hạn TTL trong hệ thống expires, metadata quản lý object và allocator.
- **Dung lượng dự phòng khi dictionary lớn lên:** khi bảng được resize/rehash, có thể phát sinh thêm memory tạm thời.

**Một giá trị nhỏ không làm biến mất overhead của key.** Vì vậy 1 triệu key độc lập, mỗi key chứa một field ngắn, có thể dùng nhiều RAM hơn một số Hash tập trung, dù tổng số cặp field/value nghiệp vụ gần như giống nhau.

```text
Thiết kế A: một triệu keys
  profile:1:name -> "A"
  profile:1:city -> "H"
  profile:2:name -> "B"
  ...

Thiết kế B: một Hash theo profile
  profile:1 -> { name:"A", city:"H" }
  profile:2 -> { name:"B", city:"..." }
```

Thiết kế B có thể giảm key count và overhead, nhưng **không tự tốt hơn trong mọi trường hợp**: TTL theo field, phạm vi tải, hash slot, truy cập đồng thời và kích thước Hash cũng ảnh hưởng lựa chọn.

### TTL có thêm chi phí

Redis lưu thông tin expiration ở cấp **key**; các key có TTL thường có thêm metadata/quản lý expires so với key không TTL. Lệnh `EXPIRE` áp lên toàn key (Hash/List/Stream), không tự tạo TTL độc lập cho từng field hoặc từng entry của một List/Stream. Một số Redis versions hỗ trợ hash field expiration, nhưng đây là khả năng riêng cần kiểm tra, không suy rằng mọi Redis đều có.

```redis
SET lab:course:42 "active"
MEMORY USAGE lab:course:42
EXPIRE lab:course:42 3600
TTL lab:course:42
MEMORY USAGE lab:course:42
```

Trên dataset nhỏ, chênh lệch đo có thể bị che bởi allocator rounding và encoding, vì vậy không nên lấy **một key mẫu** rồi nhân tuyến tính để kết luận tổng overhead TTL trên toàn hệ thống.

## 5. String: nội dung giống nhau vẫn có encoding khác nhau

Redis String là kiểu linh hoạt: có thể giữ chuỗi UTF-8, binary bytes hoặc giá trị số nguyên dạng chuỗi. Redis dùng các kiểu biểu diễn nội bộ như:

| Encoding thường thấy | Ý tưởng | Khi hữu ích |
| --- | --- | --- |
| `int` | Một số giá trị nguyên được biểu diễn dưới dạng integer thay vì buffer chuỗi đầy đủ. | Counter và số nguyên phù hợp với điều kiện nội bộ. |
| `embstr` | Object và dữ liệu String ngắn nằm trong bố trí cấp phát tối ưu. | String ngắn, giảm overhead allocator. |
| `raw` | String lưu bằng buffer riêng phù hợp với nội dung lớn hơn/thay đổi. | Chuỗi dài hoặc sau một số thao tác chỉnh sửa. |

Kiểm tra trên Redis thử nghiệm:

```redis
SET lab:memory:string:int 12345
SET lab:memory:string:short hello
SET lab:memory:string:long "mot-chuoi-co-do-dai-lon-hon-nhieu-so-voi-chuoi-ngan"
OBJECT ENCODING lab:memory:string:int
OBJECT ENCODING lab:memory:string:short
OBJECT ENCODING lab:memory:string:long
MEMORY USAGE lab:memory:string:int
MEMORY USAGE lab:memory:string:short
MEMORY USAGE lab:memory:string:long
```

Không cố học thuộc một ngưỡng byte của `embstr` áp dụng cho mọi Redis version. Encoding có thể khác khi tối ưu nội bộ thay đổi. Với số nguyên, các phép `INCR`/`DECR` có thể giữ biểu diễn tối ưu nhưng cần xem trị số hợp lệ, overflow và cách Redis xử lý chuỗi không phải số.

**Kích thước RAM không tỷ lệ một-một với số ký tự tiếng Việt**: String truyền qua RESP là bytes; ký tự UTF-8 có thể dài nhiều byte. Thước đo thích hợp là **byte length**, không chỉ `String.length()` của Java (đếm UTF-16 code units).

## 6. Hash: listpack nhỏ và hashtable khi lớn lên

Redis Hash phù hợp lưu nhiều trường của một đối tượng, ví dụ:

```redis
HSET lab:memory:profile:42 name "An" city "Ha Noi" level "3"
HLEN lab:memory:profile:42
OBJECT ENCODING lab:memory:profile:42
MEMORY USAGE lab:memory:profile:42
```

Một Hash nhỏ thường có thể dùng **listpack**, đóng gói field/value gọn hơn so với hashtable cho mỗi field. Khi Hash vượt ngưỡng về **số phần tử** hoặc **độ dài field/value**, Redis có thể chuyển sang hashtable để hỗ trợ thao tác và kích thước lớn hơn.

Những tham số cấu hình có thể có ở các phiên bản phù hợp:

```redis
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
```

**Không tự đổi ngưỡng trên production** chỉ vì nhìn thấy listpack gọn: listpack lớn có thể làm một số thao tác cần quét/chỉnh sửa chi phí CPU cao hơn. Chuyển mã hóa sang hashtable làm tăng overhead nhưng thường thích hợp hơn cho số lượng field lớn hoặc dữ liệu có field/value dài.

### Bài toán 100.000 thuộc tính

Hai cách lưu:

- 100.000 String keys: `profile:42:fieldName` cho từng thuộc tính.
- Một Hash lớn: `profile:42` với 100.000 field.

Cách thứ hai **không chắc chắn tiết kiệm RAM như nhiều Hash nhỏ** vì Hash lớn có thể đã chuyển sang hashtable, đồng thời làm key rất nóng và thao tác xóa/di chuyển khó hơn. Hãy benchmark các cách chia Hash theo entity/shard và pattern truy cập thực tế.

### TTL theo profile

Nếu dùng `EXPIRE lab:memory:profile:42 3600`, TTL áp cho **toàn Hash key**. Thiết kế “gom mọi profile của cả tenant vào một Hash” làm khó chính sách TTL khác nhau giữa profile; đừng chỉ tối ưu byte mà bỏ qua vòng đời dữ liệu.

## 7. List: quicklist và listpack

Redis List trên các bản hiện đại thường dựa vào **quicklist**: danh sách liên kết của các node có chứa **listpack** đóng gói nhiều phần tử. Điều này cân bằng thao tác hai đầu và giảm overhead so với một node/element.

```redis
RPUSH lab:memory:list job-001 job-002 job-003
LLEN lab:memory:list
OBJECT ENCODING lab:memory:list
MEMORY USAGE lab:memory:list SAMPLES 0
```

**Những thành phần tạo RAM:**

- Bytes của từng phần tử trong listpack.
- Header/metadata của listpack và quicklist nodes.
- Pointer và bookkeeping của list nodes.
- Dung lượng dự phòng/allocator rounding; nén nếu có và được cấu hình.

Redis có các tham số như `list-max-listpack-size` và `list-compress-depth` trên những phiên bản phù hợp. Nén nội bộ có thể tiết kiệm RAM với các phần tử ít truy cập, nhưng tiêu tốn CPU và làm đo latency thay đổi. **Không coi compression là luôn tốt cho queue nóng**.

`LRANGE` trả rất nhiều phần tử cũng có **chi phí buffer trả lời và Java heap**, khác với RAM của List key. Một List 1 triệu job có thể ổn về RAM server ở một mốc, nhưng `LRANGE 0 -1` từ 100 clients đồng thời tạo buffer/traffic lớn; hãy phân trang/giới hạn batch khi đọc.

## 8. Set: intset, listpack và hashtable

Set lưu các phần tử duy nhất. Encoding phổ biến phụ thuộc tập dữ liệu và Redis version:

- **`intset`** khi phù hợp với các giá trị số nguyên và ngưỡng số phần tử.
- **`listpack`** cho một số tập nhỏ theo khả năng/phiên bản hỗ trợ.
- **`hashtable`** cho tập lớn hoặc có phần tử không thể biểu diễn gọn.

Thử:

```redis
SADD lab:memory:set:ints 1 2 3 4
SADD lab:memory:set:words alpha beta gamma
OBJECT ENCODING lab:memory:set:ints
OBJECT ENCODING lab:memory:set:words
MEMORY USAGE lab:memory:set:ints
MEMORY USAGE lab:memory:set:words
```

Redis có thể có các tùy chọn `set-max-intset-entries`, `set-max-listpack-entries` hoặc `set-max-listpack-value` theo phiên bản. **Kiểm tra `CONFIG GET` trên chính server** thay vì mặc định mọi setting luôn có.

### Set lớn không chỉ tốn bytes thành viên

Một Set có 1 triệu UUID dạng String có thể cần hashtable entries, buckets và allocations nội bộ. Tổng RAM không bằng `1.000.000 × 36 bytes`. Nếu set cực lớn và truy cập ở từng shard khác nhau, cân nhắc phân vùng key để cân bằng hot keys và eviction/TTL policy; nhưng phân vùng cũng làm phức tạp `SINTER`/`SUNION` và điều kiện cùng slot trong Redis Cluster.

## 9. Sorted Set: score, member và cấu trúc chỉ mục

Sorted Set giữ member duy nhất với score để xếp hạng. Với tập nhỏ, Redis có thể dùng listpack; với tập lớn, biểu diễn phổ biến có **skiplist và dictionary** để hỗ trợ lookup/member/range.

```redis
ZADD lab:memory:leaderboard 100 alice 120 bob 150 carol
ZCARD lab:memory:leaderboard
OBJECT ENCODING lab:memory:leaderboard
MEMORY USAGE lab:memory:leaderboard
```

Chi phí gồm:

1. Member bytes và score.
2. Skiplist nodes/levels hoặc encoding compact tương ứng.
3. Dictionary để tìm member.
4. Metadata của key, allocator overhead và các buffer khi trả range.

Các ngưỡng liên quan tới encoding thường gồm `zset-max-listpack-entries` và `zset-max-listpack-value` trên những Redis version hỗ trợ.

**Không dùng Sorted Set chỉ vì cần lưu một tập không thứ tự.** Nếu ứng dụng không bao giờ yêu cầu score/order/rank, Set có thể thích hợp hơn và thường tránh overhead của chỉ mục xếp hạng. Tuy nhiên cần benchmark với cấu trúc và truy vấn thực tế.

`ZRANGE ... WITHSCORES` trên một bảng xếp hạng rất dài có thể gây buffer/latency lớn; nên lấy top-N hoặc các trang kết quả có giới hạn.

## 10. Streams: entries và metadata consumer group

Redis Stream thường sử dụng **radix tree** kết hợp các **listpack** để tổ chức entry có ID theo thứ tự. Khi dùng consumer groups, Redis còn lưu metadata group, consumer và **Pending Entries List (PEL)** để quản lý message đã giao nhưng chưa được ACK.

```redis
XADD lab:memory:events * type order.created id 42
XADD lab:memory:events * type order.paid id 42
XLEN lab:memory:events
XINFO STREAM lab:memory:events
MEMORY USAGE lab:memory:events SAMPLES 0
```

Nếu tạo một group thử nghiệm:

```redis
XGROUP CREATE lab:memory:events group:demo 0
XREADGROUP GROUP group:demo worker-a COUNT 2 STREAMS lab:memory:events >
XPENDING lab:memory:events group:demo
MEMORY USAGE lab:memory:events SAMPLES 0
```

**Đo trước và sau** có thể cho thấy thêm chi phí consumer-group metadata/PEL. Nhưng nội dung memory usage thực tế tùy phiên bản và cách Redis thống kê nested allocations; không suy rằng một sample đo đơn độc có thể tách chính xác từng byte của PEL.

### Retention thay đổi cả bộ nhớ lẫn khả năng khôi phục

```redis
XTRIM lab:memory:events MAXLEN ~ 1000
```

Việc trim giảm số entry còn lưu nhưng **không đồng nghĩa** mọi consumer group đã hoàn tất. Nếu xóa entry còn pending, worker có thể mất payload để khôi phục; cần thiết kế retention theo consumer chậm nhất và chính sách xử lý pending/ACK.

**TTL của Stream key** khi dùng `EXPIRE` là TTL của **cả key**, không tự cấp TTL riêng từng message. Với Redis Streams là task queue quan trọng, bộ nhớ, retention, persistence và RPO/RTO là một bài toán thống nhất.

## 11. Overhead của nhiều key nhỏ và thiết kế namespace

Giả sử cần lưu 1 triệu trạng thái boolean:

```text
Thiết kế A: 1 triệu String keys
  feature:user:000001 -> "1"
  feature:user:000002 -> "0"
  ...

Thiết kế B: gom theo nhóm vào Hash
  feature:bucket:000 -> {000001: "1", 000002:"0", ...}

Thiết kế C: Bitmap trên String
  feature:bitmap:000 -> bit offset cho mỗi user
```

Thiết kế C có thể rất tiết kiệm với ID dày và boolean đơn giản, nhưng **không phải lúc nào cũng đúng**: ID thưa/sparse có thể đẩy bit offset lên rất xa, tạo String lớn; TTL riêng theo user khó hơn và mapping offset cần ổn định.

| Thiết kế | Tiềm năng tiết kiệm RAM | Cái giá phải trả |
| --- | --- | --- |
| Nhiều String keys | Ít phải giải mã cấu trúc | Overhead per-key lớn, nhiều TTL entries |
| Hash theo bucket/entity | Giảm số key, có encoding compact | TTL ở cấp bucket/key, key nóng, field lookup/encoding |
| Bitmap | Rất gọn với ID dày và chỉ một bit | Không hỗ trợ tùy tiện data/TTL theo từng phần tử |
| Set | Dễ tra membership | Hashtable overhead nếu tập lớn, không lưu field/value |
| Sorted Set | Hỗ trợ rank/score | Chỉ mục sắp thứ tự tốn RAM hơn trong nhiều workload |

**Đặt key ngắn nhưng vẫn rõ nghĩa.** Tên key càng dài thì RAM overhead trên số lượng lớn keys có thể đáng kể; tuy nhiên rút ngắn đến mức không thể vận hành/trace hoặc mất phân tách tenant thường phản tác dụng.

Redis Cluster có 16.384 hash slot. Gom quá nhiều key bằng một hash tag chung có thể gây **hot slot/hot shard**; tối ưu key count không được phá phân bố tải và chính sách đa key.

## 12. TTL, expiration và memory lifecycle

Đặt TTL thường làm tăng metadata theo dõi expiration nhưng giúp Redis loại dữ liệu không còn giá trị, ví dụ session hoặc cache tạm:

```redis
SET lab:memory:session:42 token-placeholder EX 120
TTL lab:memory:session:42
PTTL lab:memory:session:42
```

Redis sử dụng kết hợp **passive expiration** (phát hiện khi truy cập key đã hết hạn) và **active expiration** (chủ động quét/cấp phát công việc để xóa keys hết hạn). Vì vậy một key đã đến deadline có thể vẫn chiếm tài nguyên vật lý trong một thời gian ngắn nếu chưa được thu hồi, tùy tải và cơ chế Redis.

Khi một key được xóa/expire:

- Giá trị bị loại ở mức keyspace logic.
- Allocator có thể giữ pages ở pool để tái sử dụng; `used_memory` thường giảm nhưng `used_memory_rss` không nhất thiết giảm ngay.
- Xóa đối tượng lớn có thể gây latency nếu giải phóng đồng bộ; lệnh/cấu hình lazyfree có thể chuyển một phần công việc free sang thread nền.

### DEL và UNLINK

```redis
DEL lab:memory:string:short
UNLINK lab:memory:set:words
```

`DEL` xóa key với giải phóng bộ nhớ theo semantics của lệnh; `UNLINK` tách key khỏi keyspace ngay và cho phép thu hồi bộ nhớ thực tế **bất đồng bộ** đối với những đối tượng phù hợp. `UNLINK` thường hữu ích cho key có cấu trúc lớn, nhưng **không phải** cách xóa giúp RSS giảm tức thì.

Các tùy chọn như `lazyfree-lazy-eviction`, `lazyfree-lazy-expire` và `lazyfree-lazy-server-del` phải được xem theo Redis version/khối lượng công việc. Chúng đổi **thời điểm và luồng thực hiện free**, không làm dữ liệu nghiệp vụ tự bền hơn.

## 13. Memory allocator, internal fragmentation và RSS

Redis thường dùng một allocator như **jemalloc** ở nhiều bản phân phối, nhưng phải kiểm tra `mem_allocator` thực tế. Khi Redis cấp phát rồi giải phóng, allocator có thể giữ pages đã dùng để tái sử dụng.

```text
Redis used_memory
     |
     +-- cấp phát logic đang được Redis dùng
     |
Allocator active/resident
     |
     +-- chunks/pages hiện còn trong allocator
     +-- khoảng trống chưa thể trả OS (fragmentation)
     |
OS RSS
     |
     +-- resident pages của allocator, process mappings, stack, ...
```

Những dấu hiệu cần phân biệt:

- **`used_memory` tăng và key count tăng:** có thể do dataset tăng.
- **`used_memory` ổn định nhưng `used_memory_rss` tăng:** có thể do fragmentation, buffers/other RSS, fork/COW hoặc OS memory accounting.
- **`used_memory` giảm mạnh sau xóa nhưng RSS không giảm:** có thể allocator giữ lại pages; không kết luận Redis “không xóa key”.
- **`used_memory_peak` cao hơn hiện tại:** chỉ nói đã từng dùng nhiều bộ nhớ, không nói memory leak.

Các tỷ lệ `mem_fragmentation_ratio`, `allocator_frag_ratio`, `allocator_rss_ratio` hoặc `rss_overhead_ratio` giúp phân tích nhưng **không nên diễn giải bằng duy nhất một ngưỡng** mà bỏ qua dataset size, OS và allocator. Với Redis instance rất nhỏ, overhead nền làm tỷ lệ trông cao dù số bytes không đáng kể.

### Active defragmentation

Một số bản Redis cho phép active defragmentation (tùy allocator/build) để giảm fragmentation trong quá trình hoạt động, nhưng tiêu tốn CPU và có thể ảnh hưởng p99. Kiểm tra setting trước khi bật:

```redis
CONFIG GET activedefrag
INFO memory
```

Không cấu hình active defrag chỉ vì nhìn thấy `mem_fragmentation_ratio > 1` ở một sample; cần theo dõi xu hướng bytes, workload và OS.

## 14. Client buffers: một kết nối chậm có thể tốn nhiều RAM

Redis phải nhận lệnh từ client và giữ reply chờ gửi qua mạng. Vì vậy client connection có chi phí:

- Input/query buffer để chứa lệnh chưa được parse/đang chờ xử lý.
- Output/reply buffer để giữ dữ liệu đã trả nhưng client chưa đọc kịp.
- Metadata connection, state Pub/Sub, tracking, transaction, ACL và các thông tin khác.
- Những buffer riêng theo loại client và workload.

```text
Java A (đọc bình thường) --- GET small key ---> Redis
                                |
                                +-- small reply --> trả nhanh

Java B (network chậm) --- LRANGE 0 -1 -------> Redis
                                |
                                +-- very large output buffer
                                +-- reply chưa được Java đọc
                                +-- áp lực used_memory / disconnect limits
```

Trên Redis thử nghiệm:

```redis
CLIENT LIST
INFO clients
INFO memory
CONFIG GET client-output-buffer-limit
```

Trong `CLIENT LIST`, các trường như `qbuf` (query buffer), `obl`/`oll` (output buffer state) hoặc `omem` (output buffer memory) giúp nhận biết client nào đang tạo áp lực; tên/semantics có thể thay đổi theo version. Không hiển thị toàn bộ thông tin client trên log công cộng vì có thể chứa metadata và endpoint nhạy cảm.

### Pub/Sub và slow consumer

Pub/Sub subscriber có thể liên tục nhận message khi bị kẹt network/GC ở phía Java. Nếu gửi nhanh hơn đọc, output buffer tăng; Redis có các giới hạn khác nhau cho **normal**, **pubsub** và **replica** client types theo cấu hình/phiên bản.

```redis
CONFIG GET client-output-buffer-limit
```

Khi vượt hard/soft limit tương ứng, Redis có thể **ngắt kết nối** để bảo vệ bộ nhớ. Vì Pub/Sub không lưu lịch sử cho subscriber offline, disconnect có thể gây **mất thông báo đối với subscriber đó**. Cần cân nhắc Streams nếu message bắt buộc phải đọc lại, đồng thời vẫn giới hạn batch/bytes.

### Java cũng có bộ đệm riêng

Redis `INFO memory` **không đo heap của JVM**. Một ứng dụng gọi `MGET`/`LRANGE` trả vài trăm MB có thể khiến Redis tăng output buffer, network traffic và Java tăng allocation/GC. Thiết kế phân trang, batch, giới hạn payload, backpressure và timeout ở **cả hai phía**.

## 15. Replication backlog và buffers dành cho replica

Trong Redis replication, primary truyền thay đổi tới replicas. Bộ nhớ liên quan tới replication gồm:

1. **Replication backlog**: một buffer vòng (circular backlog) giúp replica có thể thực hiện **partial resynchronization** sau khi mất kết nối ngắn, nếu lịch sử còn nằm trong backlog.
2. **Output state/buffers của replica connection**: khi replica chậm, primary có thể cần giữ phần dữ liệu chưa truyền đi.
3. **Thông tin trạng thái kết nối, offset và replication metadata**.
4. **Chi phí full synchronization**: khi không partial resync được, cần chuẩn bị/tải snapshot và truyền dataset, có thể tăng I/O, CPU, COW, network buffers.

```text
Primary Redis
  |
  +-- replication backlog (history of recent replication stream)
  |
  +-- output tới Replica A (healthy)
  |
  +-- output tới Replica B (slow network / reconnect)
          |
          +-- buffer pressure / risk of disconnect
```

Cấu hình tham khảo (tên tùy version):

```redis
CONFIG GET repl-backlog-size
CONFIG GET client-output-buffer-limit
INFO replication
INFO memory
```

Một backlog lớn có thể giảm số lần cần full sync khi replica mất mạng ngắn, **nhưng luôn tiêu thụ ngân sách RAM**. Backlog quá nhỏ dễ khiến replica không còn điểm resume, phải full sync thường xuyên; một backlog quá lớn làm lãng phí RAM khi workload nhỏ.

Các phiên bản Redis hiện đại có thể chia sẻ/cấp phát các buffer replication theo cách tối ưu khác nhau. Không lấy “replica count × repl-backlog-size” làm phép tính tổng chính xác trong mọi phiên bản; dùng `INFO memory`/`MEMORY STATS` trên server thật.

### Một replica chậm có làm primary OOM?

Có thể gây áp lực bộ nhớ, disk/network và làm tăng số lần reconnect/resync. Redis sử dụng output buffer limits cho replica connections để hạn chế tình trạng giữ vô hạn. Việc replica bị ngắt do buffer vượt ngưỡng không có nghĩa primary mất dataset; nhưng hệ thống có thể giảm khả năng failover và tăng RPO khi replica tụt xa.

Với Redis Cluster, mỗi primary có replica/backlog riêng. Một shard nóng có thể tốn RAM replication vượt các shard khác, nên cần đo theo **từng node** thay vì chỉ xem trung bình Cluster.

## 16. AOF buffers và các khối bộ nhớ liên quan persistence

Redis có thể bật AOF để ghi log thay đổi và sử dụng RDB snapshot để khôi phục. Những cơ chế này tác động tới RAM cả khi file cuối nằm trên **đĩa**.

### AOF buffer và rewrite

```text
Write request -> Redis dataset in RAM
                     |
                     +-- AOF buffering / pending disk write
                     |
                     +-- disk file / fsync
                     |
                     +-- AOF rewrite: fork child + COW risk
```

Khi AOF được bật, Redis có các buffer để gom/chuyển write tới đường ghi AOF. Việc fsync chậm hoặc rewrite có thể tạo áp lực RAM và latency. Các metric hữu ích trong `INFO memory` và `INFO persistence` có thể bao gồm `mem_aof_buffer`, `aof_pending_bio_fsync` hoặc `aof_delayed_fsync` tùy version.

```redis
INFO memory
INFO persistence
CONFIG GET appendonly
CONFIG GET appendfsync
```

**AOF buffer không phải cùng thứ với file AOF trên disk.** Một file AOF 20 GB không có nghĩa Redis đang dùng 20 GB RAM riêng cho AOF buffer. Ngược lại, AOF file nhỏ cũng không bảo đảm không có buffer spike khi disk rất chậm.

### Những buffer không tính vào eviction threshold

Redis có thể báo:

```text
mem_not_counted_for_evict:<bytes>
```

Chỉ số này phản ánh **một phần bộ nhớ không được tính vào ngưỡng eviction khi so với maxmemory** (thường liên quan replication/AOF buffers theo triển khai/version). Lý do là tránh vòng lặp: eviction sinh thêm ghi/replication/AOF, làm buffer tăng, kéo theo eviction tiếp.

**Hệ quả vận hành:** tiến trình/container có thể cần **nhiều RAM hơn maxmemory**. Không định nghĩa `maxmemory=100% container memory limit` rồi kỳ vọng mọi buffer/allocator/COW đều vừa. Cần headroom dựa trên số liệu thực đo của workload.

## 17. Fork, copy-on-write (COW) và memory peak

Khi Redis thực hiện một số tác vụ nền như `BGSAVE` hoặc AOF rewrite, trên môi trường hỗ trợ Redis có thể tạo tiến trình con bằng `fork()`. Parent tiếp tục phục vụ request, child xử lý snapshot/rewrite.

Hệ điều hành ban đầu có thể cho parent/child **chia sẻ trang bộ nhớ**; khi parent ghi làm thay đổi một trang đang chia sẻ, cơ chế **copy-on-write** có thể tạo một bản sao trang. Vì vậy thời điểm snapshot có thể xuất hiện đỉnh tiêu thụ RAM vượt số bytes dataset.

```text
Trước BGSAVE:
  Parent page P --------> shared dataset

Sau fork:
  Parent page P -----+
                     +---- same physical page
  Child page P ------+

Parent thay đổi page P trong lúc child đang dùng:
  Parent page P' ----> new physical copy
  Child page P  -----> original snapshot page

=> Có thêm RAM tạm thời dù số key logic gần như không đổi.
```

### Các yếu tố làm COW tăng

- Workload ghi nhiều trong lúc child tồn tại.
- Dataset lớn với những cấu trúc bị sửa liên tục.
- Snapshot/rewrite chậm do disk I/O.
- Nhiều allocations/allocator pages hoặc memory layout gây copy nhiều.
- Cấu hình hạ tầng và kernel ảnh hưởng fork/page accounting.

Quan sát trên Redis được phép truy vấn:

```redis
INFO persistence
INFO memory
```

Một số trường như `current_cow_size`, `rdb_last_cow_size`, `aof_last_cow_size` hoặc thống kê tương đương có thể có tùy Redis version/edition.

**Giới hạn quan trọng:** `maxmemory` là cơ chế quản lý bộ nhớ Redis, **không phải trần RSS tuyệt đối** bao gồm mọi COW và kernel pages. OS/container memory limit thấp hơn RSS/COW peak có thể làm tiến trình bị OOM-killed ngay cả khi Redis nghĩ dataset đang nằm dưới maxmemory.

Không lên kế hoạch capacity bằng cách chỉ lấy `used_memory` ở trạng thái đứng yên; phải đo cả **đỉnh** trong snapshot/rewrite, failover và heavy writes.

## 18. Lua, Redis Functions và module index cũng dùng RAM

Redis có thể chạy script Lua hoặc Functions, và các Redis distribution có thể nạp module như RedisJSON/Search. Chúng tạo ra:

- Nguồn mã/function libraries, Lua/runtime state hoặc script cache.
- Dữ liệu và cấu trúc do module quản lý.
- Search index/inverted index/vector index nếu bật chức năng tương ứng.
- Các vùng tạm để parse, truy vấn hoặc tính toán.

```redis
INFO memory
MEMORY STATS
FUNCTION LIST
```

`FUNCTION LIST` là lệnh quản lý Functions (Redis 7+) và không phải một báo cáo memory usage chuyên biệt cho từng function. Không đếm số function rồi nhân với một “số byte/function” cố định.

Một RedisJSON document hoặc Search index có thể dùng RAM **khác nhiều** so với String chứa cùng JSON bytes, vì cấu trúc parse/chỉ mục phục vụ truy vấn. Đừng so sánh dung lượng JSON text với RAM Redis module bằng nhau.

**Lưu ý:** tính năng module, Redis Stack và các trường thống kê bộ nhớ tùy phiên bản/sản phẩm. Bài này không giả định mọi server Redis đều có RedisJSON/FT.*.

## 19. INFO memory: những trường phải biết trước tiên

Trên Redis test:

```redis
INFO memory
```

Các trường thường gặp:

| Field | Ý nghĩa thực hành |
| --- | --- |
| `used_memory` | Tổng allocation Redis đang ghi nhận. |
| `used_memory_human` | Dạng hiển thị thân thiện; không dùng để tính số bytes chính xác trong parser. |
| `used_memory_rss` | Bộ nhớ resident của process theo OS. |
| `used_memory_peak` | Đỉnh allocation đã quan sát của Redis process. |
| `used_memory_overhead` | Một phần memory overhead được Redis phân loại, không phải toàn bộ RSS overhead. |
| `used_memory_dataset` | Phần dataset được Redis thống kê sau các overhead nhất định, tùy phiên bản. |
| `mem_fragmentation_ratio` | Tỷ lệ tổng quan giữa RSS và allocated memory, không đủ để chẩn đoán độc lập. |
| `allocator_frag_ratio` | Mức fragmentation tại allocator theo metrics khả dụng. |
| `allocator_rss_ratio` | Phần resident pages allocator so với active pages. |
| `rss_overhead_ratio` | Khác biệt RSS process so với allocator resident, tùy runtime. |
| `mem_clients_normal` | Bộ nhớ phía client thông thường theo cách Redis đo. |
| `mem_clients_slaves` hoặc metric tương đương | Bộ nhớ liên quan replica clients theo phiên bản. |
| `mem_replication_backlog` | Bộ nhớ backlog replication được ghi nhận. |
| `mem_aof_buffer` | Bộ nhớ AOF buffer theo phiên bản. |
| `mem_not_counted_for_evict` | Phần không được tính vào ngưỡng eviction. |
| `maxmemory` | Giới hạn maxmemory Redis được cấu hình (bytes). |
| `maxmemory_policy` | Chính sách xử lý khi chạm ngưỡng. |
| `mem_allocator` | Loại allocator Redis đang sử dụng. |

**Không phải tất cả trường đều xuất hiện trên mọi Redis version.** Parser Java nên bỏ qua trường không được hỗ trợ, thu thập versions và tránh biến kết quả thiếu field thành `0` giả.

### Ví dụ chẩn đoán theo cặp số

```text
Case A:
  used_memory      = 2.0 GiB
  used_memory_rss  = 2.4 GiB
  => Điều tra fragmentation/allocator/OS overhead khoảng 0.4 GiB

Case B:
  used_memory      = 2.0 GiB
  used_memory_rss  = 3.8 GiB
  => Cần xem fragmentation, COW, buffers, cấp phát/OS
     và lịch sử workload, KHÔNG tự kết luận memory leak

Case C:
  used_memory      = 3.0 GiB
  maxmemory        = 3.0 GiB
  mem_not_counted_for_evict = 100 MiB
  => Đừng coi container 3.0 GiB sẽ đủ chạy
```

Các số trên là **giả định**, không phải ngưỡng tiêu chuẩn. Một GiB bằng 2^30 bytes; cần thống nhất đơn vị MB/MiB/GB/GiB khi lập capacity plan.

## 20. MEMORY STATS: bóc tách dataset, overhead và buffers

```redis
MEMORY STATS
```

Lệnh trả về cấu trúc key/value thống kê, có thể gồm các nhóm:

- `total.allocated`, `peak.allocated`, `startup.allocated`.
- `overhead.total`, `dataset.bytes`, `dataset.percentage`.
- `replication.backlog`, `clients.normal`, `clients.slaves`, `aof.buffer` hoặc tên tương ứng.
- Các thống kê per-database như key count, expires count, bytes per key.
- `allocator.allocated`, `allocator.active`, `allocator.resident` và các tỷ lệ fragmentation/RSS.

**Không suy `dataset.bytes` = tổng payload của từng String**: đây là cách Redis hạch toán “dataset sau khi trừ các phần overhead được định nghĩa”, có thể vẫn gồm metadata/cấu trúc liên quan. Dùng để theo dõi tỷ trọng theo version, không phải serialization bytes thuần.

**Không cộng trực tiếp mọi con số trong MEMORY STATS**: `total.allocated` đã bao hàm nhiều nhóm. Những cấu trúc con có thể là breakdown hoặc có overlap theo logic thống kê; tránh đếm trùng.

### MEMORY DOCTOR

```redis
MEMORY DOCTOR
```

Lệnh đưa ra gợi ý heuristics dựa trên hiện trạng memory. Hữu ích để định hướng ban đầu, nhưng **không thay thế profiling, metrics lịch sử hoặc benchmark**. Với Redis mới khởi động, dataset quá nhỏ hoặc trạng thái quá khác workload production, lời khuyên có thể không đủ căn cứ.

### MEMORY MALLOC-STATS

```redis
MEMORY MALLOC-STATS
```

Lệnh trả thông tin allocator chi tiết trên các bản/build hỗ trợ. Output có thể dài, cần quyền và chi phí quan sát; không thu thập liên tục vào HTTP request thông thường.

## 21. MEMORY USAGE và OBJECT ENCODING: đo một key đúng cách

Hai lệnh trực tiếp:

```redis
MEMORY USAGE lab:memory:profile:42
OBJECT ENCODING lab:memory:profile:42
```

`MEMORY USAGE` trả bytes mà Redis ước tính liên quan key/value và allocation nội bộ của key. Nó **không thể cộng một cách cơ học để thay thế total process memory**, vì còn allocator overhead khác, server runtime và buffer.

### SAMPLES với cấu trúc lồng nhau

```redis
MEMORY USAGE lab:memory:events SAMPLES 0
```

Với nhiều kiểu dữ liệu gồm nested structures, tham số `SAMPLES` điều khiển số phần tử được lấy mẫu khi ước lượng memory usage. Giá trị `0` yêu cầu xem toàn bộ các phần tử có liên quan, cho phép ước lượng sát hơn nhưng **có thể tốn CPU với cấu trúc cực lớn**. Chỉ dùng trên lab, hoặc chọn số mẫu hữu hạn trên production theo quy trình kiểm soát.

### Những lỗi diễn giải thường gặp

- `MEMORY USAGE missing:key` trả nil/null — không phải 0 bytes của một key đang tồn tại.
- `OBJECT ENCODING` cho biết biểu diễn nội bộ **hiện tại**, có thể thay đổi khi thêm field/member hoặc sau một số thao tác.
- Độ dài của một value String không phải `MEMORY USAGE` của key.
- Key có thể đang expire/evict/rehash khi sampling, nên hai lệnh không tạo snapshot đồng thời.
- `MEMORY USAGE` của một key không phản ánh Java heap giữ response hoặc các network buffers tích lũy.
- Không đọc/scan toàn bộ keyspace production vào giờ cao điểm để liệt kê memory usage từng key.

### Phương pháp đo có đối chứng

Trên Redis lab, cùng version/build:

1. Ghi lại `INFO memory` trước khi nạp dữ liệu.
2. Nạp cùng số lượng record theo nhiều schema/encoding.
3. Chờ giai đoạn ổn định phù hợp, đo `MEMORY STATS` và samples per key.
4. Đo p95/p99 của các lệnh nghiệp vụ, không chỉ RAM.
5. Xóa đúng key lab bằng `UNLINK` nếu phù hợp, chờ giải phóng background.
6. Đo lại `used_memory`, RSS và fragmentation; ghi chênh lệch.
7. Lặp lại đủ lần, bỏ ảnh hưởng startup/allocator warm-up khi so sánh.

## 22. Ví dụ đo bộ nhớ: String keys so với Hash

Giả sử lưu 10.000 hồ sơ, mỗi hồ sơ có 3 trường ngắn. Hai mô hình:

**A — 30.000 String keys**

```text
lab:profile:1:name -> "An"
lab:profile:1:city -> "HN"
lab:profile:1:level -> "3"
lab:profile:2:name -> "Binh"
...
```

**B — 10.000 Hash keys**

```text
lab:profile:1 -> {name:"An",city:"HN",level:"3"}
lab:profile:2 -> {...}
...
```

Lợi thế có thể có của B: giảm key names/dictionary entries và nếu Hash vẫn ở encoding compact, memory usage thấp hơn. Nhưng:

- B có TTL cho **toàn profile** thay vì TTL riêng từng field ở mô hình A.
- Hash lớn hoặc field/value dài có thể chuyển sang hashtable, làm đổi memory/CPU.
- Nếu chia profile khác nhau trên Redis Cluster, key design/slot distribution có thể thay đổi.
- 30.000 String keys có thể có pattern cache miss và concurrency khác 10.000 Hash keys.
- Khi update một field, phải kiểm tra TTL policy, read/write semantics và code Java.

**Đừng khẳng định B tiết kiệm chính xác 50% nếu chưa đo.** Hãy benchmark với cùng dataset, version và workload.

### Ước lượng đơn giản để lập ngân sách

Giả sử phép thử lab thực tế cho thấy 100.000 keys chiếm thêm 18 MiB `used_memory` so với baseline, và muốn ước lượng 1 triệu key với schema **giống hệt**:

```text
Observed allocation per key (trung bình) =
  18 MiB / 100,000 = 188.7 bytes/key (xấp xỉ)

Ước lượng tuyến tính ban đầu cho 1,000,000 key =
  180 MiB
```

Đó chỉ là **phép nội suy ban đầu**, chưa tính thay đổi bảng hash khi scale, phân phối value sizes, fragmentation, clients, replicas, AOF buffers, COW và peak memory. Phải chạy thử lớn hơn trước khi cam kết dung lượng.

## 23. maxmemory và eviction: điều gì thực sự bị giới hạn?

Redis có thể cấu hình `maxmemory`, và khi mức bộ nhớ được tính cho eviction chạm ngưỡng, Redis áp dụng `maxmemory-policy` để quyết định giữ/xóa key hoặc từ chối một số write.

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

**maxmemory không phải hard limit RSS/container.** Một số buffers (thể hiện qua `mem_not_counted_for_evict`) không được tính vào ngưỡng; allocator fragmentation, COW và overhead OS còn là các yếu tố khác.

### Một số chính sách eviction

| Chính sách | Tập key có thể bị chọn | Hành vi khái quát |
| --- | --- | --- |
| `noeviction` | Không tự evict key để nhường chỗ. | Khi hết ngân sách, các lệnh có thể làm tăng RAM có thể bị từ chối/nhận lỗi. |
| `allkeys-lru` | Mọi key có thể được chọn. | Ưu tiên loại key ít được dùng gần đây theo thuật toán LRU gần đúng. |
| `allkeys-lfu` | Mọi key có thể được chọn. | Dựa trên ước lượng tần suất truy cập theo LFU. |
| `allkeys-random` | Mọi key có thể được chọn. | Chọn key ngẫu nhiên theo cơ chế Redis. |
| `volatile-lru` | Chỉ key có TTL. | LRU gần đúng trong nhóm có expiration. |
| `volatile-lfu` | Chỉ key có TTL. | LFU gần đúng trong nhóm có expiration. |
| `volatile-random` | Chỉ key có TTL. | Chọn ngẫu nhiên trong nhóm key có TTL. |
| `volatile-ttl` | Chỉ key có TTL. | Ưu tiên key có TTL sắp đến hạn theo phương thức chọn của Redis. |

Redis dùng cơ chế chọn mẫu/ước lượng và tối ưu nội bộ; **LRU/LFU không phải lúc nào cũng là thứ tự tuyệt đối chính xác của toàn keyspace**.

### volatile không đồng nghĩa mọi key đều có thể evict

Nếu chọn `volatile-lru` nhưng **không có key đủ điều kiện (không có TTL)**, Redis có thể không tìm được key để thu hồi và từ chối thao tác cần cấp phát, giống hệ quả của noeviction đối với tình huống này. Vì vậy chính sách volatile phù hợp khi application chủ ý gắn TTL cho nhóm cache được phép loại bỏ.

### Khi nào không nên dùng allkeys-lru?

Nếu cùng Redis instance chứa **cache có thể mất** và **job queue/Streams không được mất**, `allkeys-lru` có thể evict cả queue key khi thiếu RAM. Đây là rủi ro **mất dữ liệu nghiệp vụ**, không chỉ giảm hit rate.

Một kiến trúc an toàn hơn thường tách **cache có quyền evict** và **state/job cần giữ** sang những Redis instances/cluster riêng, với maxmemory/persistence/ACL phù hợp. Nếu không tách, chính sách phải được review rất kỹ với yêu cầu RPO.

### Hiệu ứng noeviction với Java

Client gọi `SET` hoặc lệnh tăng memory có thể nhận lỗi khi Redis không có khả năng cấp phát cần thiết. Không giải quyết bằng retry vô hạn: retry storm làm tăng tải và có thể chặn phục hồi. Java cần phân loại OOM/noeviction error, alert capacity, fail-fast hoặc fallback đúng hợp đồng nghiệp vụ.

## 24. Expiration, eviction và free memory là ba sự kiện khác nhau

| Sự kiện | Kích hoạt bởi gì? | Hệ quả |
| --- | --- | --- |
| **Expiration** | TTL key đến hạn. | Key bị loại theo quy tắc expire, không phải vì maxmemory bắt buộc. |
| **Eviction** | Áp lực memory + chính sách maxmemory. | Redis chủ động chọn key đủ điều kiện để nhường chỗ. |
| **Explicit deletion** | `DEL`, `UNLINK`, thay thế key, `FLUSHDB` theo quyền. | Key bị xóa có chủ đích. |
| **Background free** | Lazyfree, release allocations sau xóa/eviction/expire. | Bộ nhớ thực tế có thể được trả về allocator sau đó. |
| **Allocator reclaim** | Allocator/OS có thể tái sử dụng hoặc trả pages. | RSS có thể giảm trễ, không bắt buộc cùng lúc key biến mất. |

Theo dõi tổng quan:

```redis
INFO stats
INFO memory
```

Những counter thường gặp gồm `expired_keys`, `evicted_keys`, và số liệu lazyfree trong các phiên bản có hỗ trợ. **Không dùng `evicted_keys` để suy số key hết hạn tự nhiên**, vì expiration/eviction là hai luồng khác nhau.

### Vấn đề lớn với cache và Redis Cluster

`maxmemory`/eviction policy áp dụng theo **Redis node/instance**, không phải một “pool RAM hợp nhất” của mọi primary. Một shard nóng có thể chạm maxmemory dù các shard khác rảnh. Key với hash tag dồn tất cả workload vào một slot có thể làm memory lẫn CPU bất cân bằng.

## 25. Java Jedis: đo một key và quan sát mức dùng RAM

Ví dụ Java dưới đây dùng Jedis và **Redis standalone lab**. Giả định version Jedis có API `memoryUsage(String)`; đối chiếu Javadoc với dependency đã khóa trong dự án.

```java
import redis.clients.jedis.Jedis;

public class RedisMemoryInspectionExample {
    public static void main(String[] args) {
        String key = "lab:memory:java:string";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.set(key, "hello-from-java");

            Long keyBytes = jedis.memoryUsage(key);
            System.out.println("MEMORY USAGE: " + keyBytes + " bytes");

            String memoryInfo = jedis.info("memory");

            memoryInfo.lines()
                    .filter(line -> line.startsWith("used_memory:")
                            || line.startsWith("used_memory_rss:")
                            || line.startsWith("mem_fragmentation_ratio:")
                            || line.startsWith("maxmemory:"))
                    .forEach(System.out::println);

            // Chỉ xóa đúng key lab do ví dụ này tạo.
            jedis.del(key);
        }
    }
}
```

**Giải thích:**

- `memoryUsage(key)` trả memory usage ước tính cho **một Redis key**, không đo Java heap.
- `INFO memory` trả text có các cặp `field:value`; Java chỉ lấy một số field, tránh log vô tội vạ tất cả thông tin server.
- `Long keyBytes` có thể null nếu key không tồn tại (trong một luồng khác vừa xóa/expire), nên production cần xử lý kết quả thiếu.
- Không gọi `MEMORY USAGE ... SAMPLES 0` cho mọi key mỗi request production.
- Redis Cluster cần **cluster-aware client** và lệnh memory/INFO có phạm vi node theo khả năng client; không dùng một Jedis standalone kết nối seed node rồi coi nó báo tổng RAM của cả Cluster.
- Với TLS/ACL, cần thiết lập client configuration phù hợp; đoạn code chỉ là minh họa trên localhost.

### Chi phí memory còn ở JVM

Các collection như `List<String>`/`Map<String,String>` trong Java, response deserialization, pool buffers và pending futures **không xuất hiện trong `used_memory` của Redis**. Nếu một request lấy 100.000 phần tử từ `LRANGE`/`ZRANGE`, phải đo **cả Redis output buffers và Java heap/GC**.

Ứng dụng cần giới hạn batch, concurrency, kiểm soát pipeline queue và backpressure để không làm tăng RAM ở cả hai phía.

## 26. Quy trình điều tra khi RAM Redis tăng bất thường

Một runbook có thể đi theo thứ tự, ưu tiên **lệnh chỉ đọc và metrics lịch sử**:

### Bước 1 — Xác định đang tăng chỉ số nào

```redis
INFO memory
INFO stats
INFO keyspace
```

Đối chiếu:

- `used_memory` và `used_memory_dataset` tăng hay chỉ `used_memory_rss` tăng?
- `used_memory_peak` có tăng theo traffic đột biến không?
- `expired_keys`/`evicted_keys` có tăng khi dùng cache không?
- Tổng key count và distribution size có đổi sau deploy không?

### Bước 2 — Tách dataset với client/replication/AOF buffers

```redis
MEMORY STATS
INFO clients
INFO replication
INFO persistence
CLIENT LIST
```

Nếu buffer tăng, tìm client chậm, Pub/Sub nhiều message, replica lag hoặc AOF fsync pressure. **Không** mặc định keyspace lớn lên chỉ vì `used_memory` tăng.

### Bước 3 — Kiểm tra encoding của đại diện key

```redis
OBJECT ENCODING lab:memory:profile:42
MEMORY USAGE lab:memory:profile:42
MEMORY USAGE lab:memory:events SAMPLES 0
```

Đừng scan toàn bộ keyspace vào giờ cao điểm. Lấy mẫu key theo loại/size/class đã biết từ metrics hoặc từ chính bài test; nếu cần `SCAN` quy mô lớn phải có rate limit và runbook.

### Bước 4 — Kiểm tra fragmentation, COW và heap/headroom

Đối chiếu Redis `used_memory_rss`, allocator stats, OS/container RSS, snapshot/rewrite timeline và COW metrics. Nếu `used_memory` vừa giảm nhưng RSS còn cao, đánh giá allocator và thời gian chờ trước khi nghi memory leak.

### Bước 5 — Phân biệt lỗi thiết kế và giới hạn vật lý

- Nhiều key quá nhỏ: cân nhắc Hash/bucketing.
- Stream/List phình: đặt retention hợp lý nhưng **không xóa job chưa xử lý**.
- Set/Sorted Set rất lớn: đánh giá indexes, cardinality, expiry và partition.
- Buffer cao: sửa client/backpressure/limits, không chỉ tăng maxmemory.
- COW cao: lên lịch/thử snapshot phù hợp và tăng headroom thực.
- Cluster mất cân bằng: kiểm tra hash tags, slot distribution, hot primary.

### Bước 6 — Đo tác động latency và tính đúng

Mọi tối ưu encoding, TTL, eviction, lazyfree hoặc compression phải đi kèm kiểm thử correctness, p95/p99, RPO/RTO. **Tiết kiệm RAM nhưng xóa nhầm job hoặc gây OOM-kill trong BGSAVE không phải cải thiện**.

## 27. Capacity planning: RAM cần lớn hơn dataset đo được

Một cách lập ngân sách thực dụng:

```text
A. Dataset + key/metadata + server overhead (used_memory)
B. Peak client buffers / slow consumers
C. Replication backlog / replica buffers / AOF buffers
D. Allocator fragmentation & OS RSS overhead
E. COW headroom khi BGSAVE/AOF rewrite
F. Container/system reserve + safety margin

Provisioned host/container memory >= peak theo các thành phần
       đã đo, không chỉ baseline used_memory.
```

**Không cộng bừa A+B+C** vì một phần B/C đã nằm trong A. Cách đúng là dùng **time series, breakdown và peak measurements**, xây capacity từ observed RSS/OS memory theo các kịch bản stress; những phần chưa có trong RSS hiện tại như COW spike cần buffer/headroom.

Ví dụ giả định: Redis dataset bình thường khoảng 3 GiB allocation, RSS 3.8 GiB; trong AOF rewrite dưới tải write tăng thành 5.2 GiB peak RSS, và còn các sidecars/OS. Container memory limit 4 GiB rõ ràng rủi ro dù `maxmemory=3 GiB`. Các số chỉ dùng để minh họa phương pháp, không phải sizing rule.

### Phân biệt độ an toàn của từng loại dữ liệu

| Loại | Khi RAM đầy nên làm gì? | Điều cần tránh |
| --- | --- | --- |
| Cache catalog tái tạo được | Policy eviction thích hợp, rate limit miss và warm-up | Cache stampede sau eviction hàng loạt |
| Session | TTL rõ, giới hạn kích thước, privacy controls | Evict tùy tiện dẫn tới logout hàng loạt nếu không được chấp nhận |
| Streams task queue | Persistence, retention/ACK và headroom riêng | allkeys eviction xóa cả queue khi pending |
| Ranking Sorted Set | Giới hạn top-N/periodic cleanup, thiết kế archive | Trả range cực lớn hoặc giữ historical mọi lúc |
| Replication/AOF buffers | Giám sát network/disk, điều chỉnh backlog/limits | Chỉ tăng maxmemory trong khi RSS đã sát OOM |

## 28. Bài thực hành có đối chứng

**Chỉ chạy trên Redis lab.** Không sửa `maxmemory`/`maxmemory-policy` trên Redis production, không tạo hàng triệu key hoặc kích hoạt COW/disk pressure trên shared cluster.

### Bài A — So sánh String và Hash

1. Ghi nhận baseline bằng `INFO memory` và `MEMORY STATS`.
2. Tạo 1.000 String keys `lab:demo:user:<id>:name` và đo memory tổng tăng.
3. Xóa key test, chờ workload ổn định.
4. Tạo 1.000 Hash keys `lab:demo:user:<id>` mỗi Hash có `name`, `city`, `level`.
5. Đo `OBJECT ENCODING` và `MEMORY USAGE` một số Hash đại diện.
6. So sánh RAM, write/read latency và TTL flexibility.

**Câu hỏi:** nếu Hash chuyển từ `listpack` sang `hashtable` khi thêm field dài, kết quả có thể khác thế nào?

### Bài B — Khác biệt payload và key memory

```redis
SET lab:demo:small 1
MEMORY USAGE lab:demo:small
OBJECT ENCODING lab:demo:small
```

Tính tỷ lệ giữa số byte của payload `"1"` và kết quả `MEMORY USAGE`; tại sao không thể lấy tỷ lệ này nhân cho mọi cấu trúc và key size?

### Bài C — TTL, DEL, UNLINK và RSS

1. Tạo một key lab và đặt TTL ngắn.
2. Kiểm tra `TTL`, `INFO stats` và `INFO memory`.
3. So sánh `used_memory` với `used_memory_rss` trước/sau expire.
4. Thử tạo/xóa key lab lớn bằng `UNLINK` và quan sát lazyfree/fragmentation.
5. Giải thích vì sao RSS có thể vẫn cao sau khi key biến mất.

### Bài D — Đo memory của Stream và consumer group

Tạo Stream lab với 1.000 entries nhỏ, đo `MEMORY USAGE ... SAMPLES 0`; tạo consumer group, đọc 200 entries bằng worker-a nhưng chưa ACK, đo lại memory và `XPENDING`. Sau đó ACK hợp lệ, đo các thay đổi.

**Câu hỏi:** vì sao `XACK` không tự làm `XLEN` giảm? Khi nào phải dùng retention/xóa entry, và vì sao không nên trim payload còn pending?

### Bài E — Chọn chính sách eviction

Cho ba ứng dụng:

1. Cache có TTL và dữ liệu dựng lại được.
2. Redis Stream lưu job chưa có nguồn replay.
3. Session với yêu cầu tránh logout ngoài kế hoạch.

Đề xuất nên đặt chung hay tách instances; với từng instance chọn chính sách `maxmemory-policy` khởi đầu và định nghĩa hành vi khi chạm ngưỡng. Giải thích vì sao `allkeys-lru` không phải giải pháp an toàn cho cả ba cùng một instance.

### Bài F — Phân tích một đợt memory spike

Cho dữ liệu **giả định**:

```text
T0: used_memory=2.1 GiB, rss=2.6 GiB
T1: used_memory=2.2 GiB, rss=4.0 GiB, BGSAVE đang chạy
T2: used_memory=2.1 GiB, rss=3.0 GiB, BGSAVE xong
Client output buffer trung bình vẫn nhỏ.
```

Hãy đưa ra giả thuyết (COW/allocator/OS), chọn metrics bổ sung cần đọc, giải thích tại sao không thể kết luận user dataset tăng 1.4 GiB và đề xuất headroom trước lần snapshot sau.

### Bài G — Redis Cluster memory imbalance

Một Cluster ba primary có used_memory lần lượt 1.8, 6.0 và 2.0 GiB. Hầu hết key nóng có hash tag `{all}`.

1. Vì sao một primary chạm maxmemory trước dù tổng RAM Cluster chưa hết?
2. Đề xuất sửa key design/sharding nhưng giữ đúng các yêu cầu multi-key cùng slot.
3. Cần đo gì trước/sau re-sharding (slot coverage, key count, p99, eviction, replica lag)?
4. Có thể chỉ tăng maxmemory một node mà coi hệ thống đã cân bằng không?

## 29. Câu hỏi tự kiểm tra

1. Payload bytes có bằng `MEMORY USAGE key` không? Vì sao?
2. `used_memory` khác `used_memory_rss` thế nào?
3. Vì sao hai key String có value giống nhau có thể dùng encoding khác?
4. Những cấu trúc nội bộ nào làm Hash nhỏ tiết kiệm RAM hơn Hash lớn?
5. Redis List thường dùng quicklist/listpack để đạt mục tiêu gì?
6. Set lưu số nguyên có thể dùng encoding nào?
7. Sorted Set có chi phí nào khác Set thông thường?
8. Stream consumer group có tạo PEL và metadata memory không?
9. TTL áp vào toàn Hash/List/Stream key hay tự áp từng phần tử?
10. Vì sao xóa key có thể không làm RSS giảm ngay?
11. `UNLINK` khác `DEL` về thời điểm giải phóng bộ nhớ như thế nào?
12. Một Pub/Sub subscriber rất chậm gây áp lực gì cho Redis?
13. Replication backlog dùng để làm gì và có chi phí bộ nhớ nào?
14. Vì sao maxmemory không phải trần RSS của container?
15. COW trong BGSAVE có thể làm memory peak tăng như thế nào?
16. `mem_not_counted_for_evict` có ý nghĩa vận hành gì?
17. Khi nào nên dùng `MEMORY USAGE ... SAMPLES 0`?
18. `MEMORY STATS dataset.bytes` có bằng tổng bytes payload không?
19. Chính sách `volatile-lru` làm gì nếu không có key nào gắn TTL?
20. Vì sao `allkeys-lru` nguy hiểm với Streams job queue?
21. Redis Cluster có một maxmemory tổng dùng chung cho mọi primary không?
22. Tại sao `INFO memory` không thể đo Java heap?
23. Một tỷ lệ fragmentation cao có luôn chứng minh memory leak không?
24. Khi cân nhắc nén/compact, cần benchmark những chỉ số nào?
25. Vì sao muốn giảm RAM không được xóa Stream entries còn pending một cách mù quáng?

## 30. Kết luận

**RAM Redis không chỉ chứa bytes của payload.** Mỗi key cần metadata, dictionary entries và biểu diễn dữ liệu nội bộ; Hash, List, Set, Sorted Set và Streams có encodings khác nhau, đổi giữa **tối ưu RAM** và **tối ưu CPU/độ phức tạp truy cập**. TTL và consumer group thêm thông tin quản lý; số lượng key nhỏ quá lớn thường làm overhead trở thành chi phí đáng kể.

Ngoài dataset, Redis còn tiêu thụ **client input/output buffers**, Pub/Sub output, replication backlog, replica buffers, AOF buffers, script/module state và các vùng cấp phát. **RSS**, fragmentation và **copy-on-write** trong RDB/AOF rewrite có thể làm RAM tiến trình/container cao hơn `used_memory` hoặc `maxmemory`.

Để vận hành chính xác, dùng `INFO memory`, `MEMORY STATS`, `MEMORY USAGE`, `OBJECT ENCODING` và metrics client/replication/persistence; đo theo key schema và workload thật. Chọn `maxmemory-policy` theo tính chất dữ liệu: cache có thể evict, nhưng Stream job/session quan trọng cần chính sách bảo vệ riêng. Kết hợp TTL, key design, bounded buffers, headroom và theo dõi p95/p99 để tối ưu **bộ nhớ, tính đúng đắn và độ sẵn sàng** cùng lúc.

### Tài liệu tham khảo

- Redis Docs — [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/): encodings, overhead và thiết kế dữ liệu.
- Redis Docs — [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): maxmemory, eviction policies và hành vi khi thiếu bộ nhớ.
- Redis command reference — [MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/), [MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/), [MEMORY DOCTOR](https://redis.io/docs/latest/commands/memory-doctor/).
- Redis command reference — [INFO](https://redis.io/docs/latest/commands/info/), [OBJECT ENCODING](https://redis.io/docs/latest/commands/object-encoding/), [CLIENT LIST](https://redis.io/docs/latest/commands/client-list/).
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- Redis Docs — [Redis data types](https://redis.io/docs/latest/develop/data-types/): Strings, Hashes, Lists, Sets, Sorted Sets, Streams.

