# Chọn chính sách theo tỷ lệ truy cập và yêu cầu dữ liệu trong Redis

## 1. Vấn đề: cache được phép mất và dữ liệu nghiệp vụ không được phép mất

Redis lưu phần lớn các cấu trúc String, Hash, Set, Sorted Set và Streams trong RAM. Khi dữ liệu tăng gần giới hạn `maxmemory`, Redis có thể thu hồi key (*eviction*) để nhường bộ nhớ hoặc từ chối một số thao tác tăng bộ nhớ, tùy `maxmemory-policy`.

Trong một hệ thống học trực tuyến, các key có yêu cầu rất khác nhau:

| Dữ liệu | Key minh họa | Tính chất truy cập | Mất do eviction có được không? |
|---|---|---|---|
| Cache nội dung bài học | `cache:lesson:101` | Đọc nhiều, có database nguồn | Thường được nếu có fallback |
| Cache trang tìm kiếm | `cache:search:{qhash}` | Nhiều query chỉ đọc một lần | Được, cần TTL |
| Danh sách bài học phổ biến | `cache:popular:week42` | Truy cập lặp lại, nhóm hot | Được nhưng miss có thể đắt |
| Phiên đăng nhập | `session:user:42` | Có TTL nhưng quan trọng | Có thể **không** được mất sớm |
| Tiến độ học | `progress:course:42` | Thay đổi quan trọng | Không nếu Redis là nguồn duy nhất |
| Redis Stream công việc | `stream:certificate-events` | Mỗi event có thể phải xử lý | Không nếu chưa có nguồn phục hồi |
| Lock/lease | `lock:issue:certificate:42` | TTL, yêu cầu đồng thời | Không được mất tùy tiện |
| Bảng xếp hạng có nguồn dữ liệu | `rank:weekly:42` | Đọc/ghi nhiều, có thể tái tính | Tùy chi phí phục hồi |

Nếu dùng `allkeys-lru` cho mọi key, **state quan trọng cũng có thể bị evict**. Nếu dùng `volatile-lru`, Redis chỉ thu hồi key **được gắn expire**, nhưng session hay lock có TTL cũng nằm trong nhóm đó. Không có policy đơn lẻ nào tự hiểu một key có giá trị nghiệp vụ cao hơn key khác.

Bài thuộc chương **Bộ nhớ và thu hồi**, dịch vụ `DATABASE_ENGINE_KEY_VALUE_REDIS`: học cách quản lý Redis qua kiểu dữ liệu, TTL, persistence, replication, clustering, Java client và hiệu năng. Chủ đề trực tiếp là **chọn chính sách dựa trên tỷ lệ truy cập và yêu cầu dữ liệu**, không chỉ thuộc tên các policy.

### Kết quả mong đợi

Sau bài học, bạn có thể:

1. Phân biệt **eviction**, **expiration**, invalidation và overwrite.
2. Hiểu 8 policy phổ biến: `noeviction`; nhóm `allkeys-*`; nhóm `volatile-*`.
3. Chọn giữa LRU, LFU, random và TTL theo temporal locality, access skew, thời gian sống và chi phí cache miss.
4. Tính hit/miss ratio và diễn giải các chỉ số `keyspace_hits`, `keyspace_misses`, `evicted_keys`.
5. Xác định khi nào cần **tách cache khỏi session, counter, Stream** thay vì đổi policy.
6. Phân biệt `maxmemory` với RSS và bộ nhớ thực của container/host.
7. Đánh giá tác động tới p95/p99 latency, database backend, replication và AOF/RDB.
8. Thiết kế benchmark workload có hot keys, one-hit queries, burst, session churn và mixed key sizes.
9. Áp dụng chính sách theo **mỗi node Redis Cluster**, nhận diện slot/node hotspot.
10. Viết kế hoạch điều chỉnh policy có rollback và bài test Java/Jedis.

## 2. Eviction khác expiration, overwrite và invalidation

| Cơ chế | Nguyên nhân key biến mất/đổi giá trị | Do maxmemory-policy quyết định? |
|---|---|---|
| Eviction | Redis loại key khi cần giải phóng bộ nhớ | **Có** |
| Expiration | TTL hoặc thời điểm EXPIREAT đã qua | Không trực tiếp |
| Delete/invalidation | Ứng dụng gọi `DEL`/`UNLINK` hoặc thay thế cache | Không |
| Overwrite | `SET` hoặc lệnh tương ứng thay dữ liệu | Không phải eviction |
| Restart/restore cũ | Persistence/failover chỉ giữ state tới một mốc | Không thể quy mọi key miss thành eviction |

### 2.1. TTL không phải thời gian lưu giữ tối thiểu

~~~redis
SET cache:lesson:101 "cached" EX 3600
TTL cache:lesson:101
~~~

TTL một giờ nghĩa là key sẽ hết hạn theo thời điểm được Redis quản lý, **không bảo đảm tồn tại đủ một giờ**. Với eviction policy có thể chọn key đó, Redis có thể thu hồi nó sớm hơn rất nhiều nếu thiếu RAM.

Điều này đặc biệt quan trọng đối với session, lock có TTL và idempotency key. Nếu business contract yêu cầu “key tồn tại cho tới hết TTL trừ khi chủ động xóa”, đừng đặt nó trong cache instance dễ evict.

### 2.2. noeviction vẫn cho key hết hạn

`noeviction` chỉ từ chối chọn key theo sức ép bộ nhớ. Key có TTL vẫn hết hạn bình thường. Do đó `noeviction` không biến mọi key thành vĩnh viễn, cũng không tự bảo đảm thao tác ghi mới có chỗ.

### 2.3. Eviction được phản ánh trong trạng thái dữ liệu

Key bị evict thực sự không còn trong dataset của node. Khi replication/AOF được bật, các thay đổi tương ứng cũng được xử lý theo cơ chế Redis; **không có quyền kỳ vọng key evicted sẽ tự xuất hiện lại từ RDB/AOF** sau restart.

Nếu cache có nguồn sự thật ở database, việc miss có thể tải lại. Nếu Stream là nguồn duy nhất của công việc, eviction có thể gây mất event nghiêm trọng.

## 3. maxmemory không phải hard cap của RAM

### 3.1. Hai tham số trọng tâm

Ví dụ cấu hình:

~~~text
maxmemory 2gb
maxmemory-policy allkeys-lfu
~~~

- `maxmemory`: ngưỡng Redis dùng cho việc xét giới hạn bộ nhớ/eviction.
- `maxmemory-policy`: cách chọn key được loại hoặc cơ chế từ chối một số thao tác ghi.

Đọc cấu hình và thống kê trên Redis được phép:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

Đây là lệnh **đọc**. Không dùng `CONFIG SET` trên production chỉ để xem policy nào tốt hơn; một thay đổi policy có thể ảnh hưởng cả key không TTL và gây mất dữ liệu.

### 3.2. RSS có thể vượt maxmemory

Các thành phần bộ nhớ khái niệm:

~~~text
Container/host memory
  ├── Redis dataset và allocator metadata
  ├── Client input/output buffers
  ├── Replication, AOF và các buffer liên quan
  ├── Fragmentation và allocator overhead
  ├── Copy-on-write khi BGSAVE/BGREWRITEAOF
  └── Các phần khác của Redis process, OS
~~~

Những chỉ số cần phân biệt:

| Chỉ số trong INFO memory | Diễn giải | Không nên hiểu là |
|---|---|---|
| `used_memory` | Bộ nhớ allocator Redis báo | Tổng resident RAM |
| `used_memory_rss` | RSS theo hệ điều hành | Chỉ dung lượng key data |
| `used_memory_dataset` | Ước lượng dataset | Tất cả bộ nhớ Redis |
| `used_memory_peak` | Đỉnh allocator memory từng ghi nhận | Mức tối đa tương lai |
| `mem_fragmentation_ratio` | Thông tin tương quan fragmentation/RSS | Chẩn đoán nguyên nhân duy nhất |
| `mem_not_counted_for_evict` | Bộ nhớ được loại khỏi ngân sách eviction theo cơ chế Redis | Bộ nhớ OS không cần cấp |
| `maxmemory` | Giới hạn cấu hình | Hard cap của process RSS |

`maxmemory` bằng đúng container memory limit có thể khiến container bị OOM killer do buffers, fragmentation, fork/COW, tải tăng và các thành phần không nằm trong phép tính eviction.

### 3.3. Chừa headroom dựa trên đo đạc

Một mô hình hoạch định:

\[
M_{\text{host}} \ge M_{\text{dataset/evict budget}} + M_{\text{buffers}} + M_{\text{fragmentation}} + M_{\text{COW}} + M_{\text{other}}.
\]

Đây là cách **dự trù**, không phải công thức nội bộ chính xác của Redis. Dùng `used_memory_rss`, trạng thái persistence, số client, peak workload và hạn mức container để xác định headroom, không chọn ngưỡng theo phần trăm cố định cho mọi hệ thống.

### 3.4. Cluster: bộ nhớ được quản lý theo node

Redis Cluster phân bố hash slots giữa các primary. `maxmemory`, eviction rate và memory usage là vấn đề của **từng node**, không phải một giới hạn RAM chia chung toàn cluster.

Một hash tag lớn tập trung key vào một slot có thể làm primary sở hữu slot đó thiếu RAM trong khi các primary khác còn trống. Cần kiểm tra phân bố key/slot, hot shards, dùng đúng client topology-aware và cân bằng lại theo quy trình nếu cần.

## 4. So sánh các chính sách Redis phổ biến

| Chính sách | Những key có thể bị evict | Tiêu chí chọn | Mục đích thường gặp |
|---|---|---|---|
| `noeviction` | Không chủ động chọn key | Từ chối write cần thêm bộ nhớ khi không đủ | State không chấp nhận mất do eviction |
| `allkeys-lru` | Tất cả key | Ít truy cập gần đây, **xấp xỉ** | Cache có temporal locality |
| `allkeys-lfu` | Tất cả key | Tần suất ước lượng, có decay | Cache có hot set ổn định |
| `allkeys-random` | Tất cả key | Chọn ngẫu nhiên | Key tương đương, access gần uniform |
| `volatile-lru` | **Chỉ key có expire/TTL** | Recency xấp xỉ | Cache TTL, một số key không TTL được giữ |
| `volatile-lfu` | Chỉ key có expire/TTL | Frequency xấp xỉ | Cache TTL có hot keys |
| `volatile-random` | Chỉ key có expire/TTL | Ngẫu nhiên | Tập TTL có giá trị tương đương |
| `volatile-ttl` | Chỉ key có expire/TTL | Ưu tiên TTL còn lại ngắn | Muốn bỏ các key sắp hết hạn |

Các chính sách và option có thể thay đổi giữa Redis version/distribution; kiểm tra `CONFIG GET maxmemory-policy` và tài liệu build đang sử dụng. Bảng này mô tả các policy nền tảng phổ biến, không tuyên bố mọi version mới nhất chỉ có đúng 8 policy.

### 4.1. allkeys không hiểu prefix hay mức độ quan trọng

Với `allkeys-lru`, cả `cache:lesson:101` và `progress:course:42` đều có thể là ứng viên, kể cả khi progress không có TTL. Redis không tự nhận diện prefix `progress:` để bảo vệ.

Nếu cùng instance chứa data phải giữ và cache có thể xóa, giải pháp thường là **tách workload** sang Redis deployment/instance phù hợp, không phải hy vọng policy allkeys chỉ chọn cache.

### 4.2. volatile dựa vào expire metadata, không dựa vào tên

~~~redis
SET cache:lesson:101 abc EX 600
SET cache:lesson:102 xyz
SET session:user:42 token EX 1800
~~~

Với nhóm `volatile-*`, key bài học 101 và **session:user:42** đủ điều kiện, còn bài học 102 không có expire thì không. Vì vậy `volatile-lru` **không phải** “chỉ xóa những key tên cache”.

Nếu không còn key đủ điều kiện, volatile policy có thể hoạt động tương tự `noeviction` khi áp lực RAM tăng, khiến các lệnh cần thêm bộ nhớ bị từ chối.

### 4.3. noeviction ưu tiên giữ dữ liệu nhưng có thể gây lỗi ghi

Khi vượt ngưỡng bộ nhớ và không có eviction, Redis có thể trả:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Không phải mọi lệnh đều nhất thiết thất bại như nhau; phụ thuộc command/version/khả năng tăng bộ nhớ. Nhưng client Java phải xử lý OOM và degraded state, không mặc định Redis vẫn nhận write vô hạn.

### 4.4. TTL ngắn không tự bảo đảm volatile-ttl là tối ưu

`volatile-ttl` ưu tiên những key có TTL còn lại ngắn, **không** chọn theo tần suất hoặc miss cost. Một key được truy cập 10.000 lần nhưng gần hết hạn có thể bị evict trước key ít được truy cập với TTL dài hơn. Chỉ chọn policy này nếu semantics của hạn hết hạn là tín hiệu tốt để quyết định giữ key.

## 5. LRU: ưu tiên key mới được truy cập

### 5.1. Temporal locality

Nếu người học vừa mở một bài và có xu hướng truy cập lại tài liệu vài lần trong cùng buổi, key vừa dùng thường có xác suất được dùng lại cao. Đó là **temporal locality**, phù hợp với LRU (*Least Recently Used*).

~~~text
t1: lesson:A
t2: lesson:B
t3: lesson:C
t4: lesson:A
t5: lesson:D

Trực giác LRU: lesson:B có thể đáng bị thu hồi hơn lesson:A.
~~~

### 5.2. Redis LRU là xấp xỉ, không đảm bảo thứ tự tuyệt đối

Redis sử dụng metadata/sampling để lựa chọn ứng viên, tránh chi phí duy trì một danh sách LRU chính xác cho mọi key. Do đó một key được truy cập gần đây vẫn **có thể bị evict** trong một lần quyết định cụ thể.

Tham số `maxmemory-samples` có thể thay đổi chất lượng xấp xỉ và chi phí CPU trong những version phù hợp. Không chỉnh trực tiếp production mà chưa benchmark.

### 5.3. Workload thường hợp với LRU

- Cache nội dung khóa học, trang chi tiết hoặc metadata được truy cập lặp trong một phiên ngắn.
- Hot set thay đổi nhanh theo ngày/giờ học, mức gần đây là tín hiệu tốt.
- Dữ liệu có nguồn database và cache miss chấp nhận được.
- Truy cập có locality nhưng không quá skew theo tần suất dài hạn.

### 5.4. Workload có thể khiến LRU kém

Một **scan một lần** qua rất nhiều key có thể đẩy hot keys ra ngoài dù chúng còn được đọc lặp lại sau đó. Nếu xuất hiện nhiều query độc nhất chỉ được đọc một lần, LRU có thể dành RAM cho dữ liệu ngắn hạn thay vì nhóm hot.

Nếu cache hit ratio chỉ tăng nhưng p99 hay DB traffic vẫn xấu, cần kiểm tra **miss cost và key size**, không chỉ nhìn sự đúng/sai của chiến lược gần đây.

## 6. LFU: ưu tiên key được truy cập thường xuyên

### 6.1. Frequency khác recency

LFU (*Least Frequently Used*) hướng đến việc giữ key có tần suất sử dụng cao. Một key phổ biến được đọc thường xuyên có thể đáng giữ hơn key chỉ được truy cập một lần rất gần đây.

~~~text
lesson:popular:1 -> được truy cập 10.000 lần trong một giờ
lesson:rare:9    -> mới được truy cập 1 lần
~~~

LFU có thể bảo vệ nhóm hot khỏi một đợt truy cập đơn lẻ tốt hơn LRU trong một số workload.

### 6.2. Redis LFU cũng chỉ là xấp xỉ

Redis lưu metadata tần suất xấp xỉ, có cơ chế tăng theo xác suất/logarithmic counter và giảm ảnh hưởng của lịch sử theo thời gian (*decay*) trong các phiên bản hỗ trợ. Counter này **không phải số lượt truy cập chính xác**.

Các tham số liên quan thường gặp:

~~~redis
CONFIG GET lfu-log-factor
CONFIG GET lfu-decay-time
CONFIG GET maxmemory-samples
~~~

Ý nghĩa:

- `lfu-log-factor` ảnh hưởng cách counter tăng và phân biệt hot keys.
- `lfu-decay-time` ảnh hưởng tốc độ giảm độ nóng theo thời gian.
- `maxmemory-samples` liên quan quá trình chọn ứng viên eviction.

Không suy diễn “counter 200 = key đã được đọc 200 lần” hoặc dùng một bộ tham số cho mọi traffic.

### 6.3. Khi LFU phù hợp

- Truy cập theo phân bố lệch mạnh: một số bài học có tỷ lệ request rất cao.
- Có nhiều key chỉ truy cập một lần từ search/crawler.
- Nhóm hot tương đối ổn định theo giờ hoặc ngày.
- Cache miss của nhóm hot gây tốn DB/network.

### 6.4. Khi cần cân nhắc LRU thay cho LFU

- Popularity đổi nhanh sau sự kiện mới, hot keys thay liên tục.
- Đọc tuần tự nhiều item mới hơn là truy cập lặp lại.
- Object sizes và miss costs quá khác nhau so với lựa chọn chỉ dựa frequency.
- LFU decay được tune chưa phù hợp với thời gian sống thực của nhu cầu.

Cần so sánh `allkeys-lru` và `allkeys-lfu` bằng **trace thực có các giai đoạn chuyển hot set**. Hit ratio cao không có nghĩa chi phí tổng thấp nếu vài cache misses rất đắt.


## 7. Random và volatile-ttl: chính sách có phạm vi sử dụng riêng

### 7.1. Chọn ngẫu nhiên trong tập key đủ điều kiện

`allkeys-random` chọn một key ngẫu nhiên từ toàn bộ keyspace, còn `volatile-random` chỉ chọn trong những key có expire/TTL.

Điểm mạnh:

- Đơn giản và không phụ thuộc khả năng ước lượng recency/frequency.
- Nếu mọi key được truy cập gần đồng đều và miss cost tương tự, thuật toán thông minh hơn có thể không cải thiện nhiều.
- Hữu ích làm baseline trong benchmark để thấy LRU/LFU thực sự đem lại bao nhiêu lợi ích.

Điểm yếu:

- Key hot vẫn có thể bị chọn như key hầu như chưa được truy cập.
- Không bảo vệ cache có nhiều key rất đắt để tái tạo.
- `volatile-random` vẫn có vấn đề eligible subset quá nhỏ khi nhiều key không có TTL.

Một access pattern có hot keys thường không phù hợp random nếu mục tiêu là giảm backend traffic.

### 7.2. volatile-ttl: key sắp hết hạn được ưu tiên

`volatile-ttl` có xu hướng ưu tiên key có **TTL còn lại ngắn hơn** trong nhóm key đã có expire.

| Key | TTL còn lại | Truy cập trong 10 phút |
|---|---:|---:|
| `cache:lesson:A` | 15 giây | 5.000 lần |
| `cache:lesson:B` | 2 giờ | 2 lần |
| `cache:lesson:C` | Không expire | Không được đọc |

Theo mục tiêu volatile-ttl, A có thể bị chọn trước B dù A rất hot. C không đủ điều kiện vì không có expire.

Policy này phù hợp khi thời gian còn sống phản ánh **giá trị còn lại** của cache. Nó không phù hợp nếu key gần hết hạn vẫn có chi phí miss lớn hoặc TTL mang ý nghĩa giữ session/lock đến một mốc chính xác.

### 7.3. Bảng gợi ý candidate

| Dấu hiệu workload | Thử nghiệm chính sách | Lý do |
|---|---|---|
| Tập key hot đổi nhanh; nhiều truy cập lại trong một phiên | `allkeys-lru` | Recency có giá trị |
| Ít key được đọc liên tục, nhiều key chỉ đọc một lần | `allkeys-lfu` | Frequency giúp tránh scan pollution |
| Key tương đương, gần uniform | `allkeys-random` | So sánh baseline |
| TTL sắp hết có ít giá trị còn lại | `volatile-ttl` | Hạn dùng là tín hiệu phù hợp |
| Mọi key đều là cache tái dựng được | Nhóm `allkeys-*` | Không phụ thuộc tất cả key đều có TTL |
| Muốn ưu tiên giữ key không có expire | Nhóm `volatile-*` | Phải kiểm tra TTL coverage |
| Dữ liệu không được mất vì memory pressure | `noeviction` trên deployment riêng | Bảo vệ khỏi eviction, đổi lại có OOM write error |

Bảng là **candidate để benchmark**, không phải lời khẳng định luôn có một policy tối ưu cho mọi trường hợp.

## 8. Phân loại dữ liệu theo điều kiện được phép mất

### 8.1. Nhóm A: cache hoàn toàn có thể tái dựng

Ví dụ cache bài học, metadata API, danh sách tìm kiếm với nguồn PostgreSQL.

- Key bị evict không làm dữ liệu nguồn mất.
- Ứng dụng phải xử lý cache miss với fallback.
- Có thể benchmark `allkeys-lru` và `allkeys-lfu` trên Redis cache chuyên dụng.
- Cần kiểm soát backend overload khi hit ratio giảm.

### 8.2. Nhóm B: dữ liệu có TTL nhưng không được mất sớm

Ví dụ session, one-time token, idempotency record hoặc lock có contract mạnh.

- TTL **không phải** cam kết key sẽ tồn tại đủ lâu nếu nó eligible cho eviction.
- `volatile-lru` có thể evict session vì session có TTL.
- Nếu không chấp nhận mất sớm, tách workload và xem xét `noeviction`, capacity planning, replication/persistence và một nguồn có thẩm quyền phù hợp.
- Với security-critical token/lock, còn phải đánh giá ảnh hưởng mất key đến authorization và concurrent execution.

### 8.3. Nhóm C: trạng thái nghiệp vụ khó phục hồi

Ví dụ Redis Stream chứa công việc chưa xử lý, counter chưa ghi database, inventory, progress quan trọng.

- Không sử dụng `allkeys-*` để “làm chỗ trống” cho chúng.
- Kiểm soát dung lượng qua retention/trim có thiết kế, backup và scaling.
- `noeviction` có thể bảo vệ khỏi eviction nhưng write mới vẫn có thể fail; cần backpressure, queue và alert.
- Persistence/replication không thay thế idempotency hay transaction xuyên nguồn dữ liệu ngoài.

### 8.4. Nhóm D: cache được phép xóa nhưng xây lại rất tốn kém

Ví dụ báo cáo tổng hợp nặng, dữ liệu gợi ý có cost tính toán lớn.

- Tính đúng cho phép eviction, nhưng cache miss hàng loạt có thể làm quá tải database.
- Theo dõi **chi phí miss**, kích thước key, hit ratio theo lớp.
- Xem xét tách cache quan trọng, prewarming, request coalescing và admissions ở ứng dụng.
- LRU/LFU không mặc định đánh giá “chi phí tải lại trên mỗi byte”.

### 8.5. Không nên trộn cache với state không được mất trong cùng miền eviction

~~~text
Redis cache chuyên dụng:
  maxmemory-policy allkeys-lfu
  cache:lesson:*
  cache:search:*
  cache:recommendation:*

Redis state chuyên dụng:
  maxmemory-policy noeviction
  session:*
  idempotency:*
  stream:certificate-events
  progress:*
~~~

Sơ đồ là gợi ý phân chia **instance/deployment**. Hệ thống thực có thể cần session store, database hoặc broker chuyên biệt. Điểm mấu chốt là policy được áp dụng ở cấp Redis server, không theo prefix key.

Nếu state không TTL chiếm 75% RAM, cache TTL chiếm 25%, `volatile-lru` chỉ có thể chọn key trong nhóm 25% đó. Khi nhóm đủ điều kiện gần hết, Redis có thể báo OOM; đổi sang `allkeys-lru` sẽ làm state critical rủi ro mất. **Cả hai không giải quyết được kiến trúc trộn dữ liệu**.

## 9. Hit ratio: đo trên cửa sổ, theo từng loại cache

### 9.1. Định nghĩa cơ bản

\[
H = \frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}, \qquad
R_{\text{miss}} = 1-H.
\]

Ví dụ một cửa sổ 10 phút:

~~~text
Hits   = 90.000
Misses = 10.000
Requests xét hit/miss = 100.000
Hit ratio = 90%
Miss ratio = 10%
~~~

Redis cung cấp các counter qua:

~~~redis
INFO stats
~~~

Trong đó thường có `keyspace_hits`, `keyspace_misses`, `evicted_keys` và `expired_keys`. Các counter là **tích lũy** theo quá trình Redis ghi nhận, nên để đo một cửa sổ thời gian cần lấy **delta**.

### 9.2. Ví dụ tính delta trong 5 phút

| Counter | Thời điểm t0 | Thời điểm t1 | Delta |
|---|---:|---:|---:|
| `keyspace_hits` | 1.000.000 | 1.180.000 | 180.000 |
| `keyspace_misses` | 200.000 | 220.000 | 20.000 |
| `evicted_keys` | 8.000 | 12.000 | 4.000 |

Hit ratio:

\[
H_{5m}=\frac{180000}{180000+20000}=90\%.
\]

Eviction rate:

\[
E_{5m}=\frac{4000}{300}\approx13.3\ \text{keys/s}.
\]

Nếu Redis restart khiến counter reset, phải xử lý time series/reset đúng cách; không tính delta âm thành tỷ lệ hit kỳ lạ.

### 9.3. INFO stats không phải “cache hit hữu ích” của ứng dụng

Các counter Redis không luôn tương đương cache hit ratio của mỗi API:

- Một số request bypass cache hoàn toàn.
- Redis còn phục vụ session/counter; các lookup này có thể trộn với cache.
- Cache hit trả payload stale hoặc schema lỗi, app vẫn phải tải lại.
- Các command khác nhau có semantics lookup khác nhau.
- Cluster có shard rất hot và shard ít traffic, trung bình tổng có thể che nghẽn cục bộ.

Nên đo riêng `cache_lookup_total{result=hit/miss,domain=lesson}` và latency backend, số lần fallbacks, errors/staleness bằng instrumentation Java.

### 9.4. Miss cost quan trọng hơn hit ratio đơn độc

| Cache | Chi phí một miss (giả định) | 10.000 miss cần lượng xử lý |
|---|---:|---:|
| Metadata bài học | 2 ms | Tổng 20 giây công việc DB |
| Báo cáo tổng hợp | 200 ms | Tổng 2.000 giây công việc DB |

Đây là **tổng lượng công việc cộng dồn**, không phải độ trễ một request. Hai cache cùng hit ratio 90% vẫn có nguy cơ backend overload khác nhau đáng kể.

Khi chọn policy, theo dõi thêm:

- p50/p95/p99 response latency.
- DB QPS, CPU, connection pool saturation.
- Bytes phục vụ từ cache và kích thước payload.
- Eviction rate, expired rate và warm-up time.
- Tỷ lệ 5xx/timeout do cache stampede.
- Dữ liệu business được phép mất hay không.

### 9.5. Byte hit ratio và weighted hit

Nếu cache chứa object kích thước khác nhau, hit ratio theo số request chưa phản ánh lượng traffic tiết kiệm. Có thể đo thêm byte hit ratio hoặc chi phí miss có trọng số ở application:

\[
H_{\text{bytes}} =
\frac{\text{bytes do cache phục vụ}}{\text{bytes của toàn bộ dữ liệu được yêu cầu}}.
\]

Định nghĩa mẫu số phải nhất quán với cách ứng dụng đo payload. Không coi Redis đã tính sẵn chỉ số này theo namespace cache nếu chưa có instrumentation.


## 10. Quy trình chọn policy theo mẫu truy cập và yêu cầu dữ liệu

### 10.1. Mười câu hỏi trước khi bật eviction

1. **Mất key có phá invariant nghiệp vụ không?** Nếu có, không dùng allkeys/volatile trên cùng instance chỉ vì hit ratio.
2. **Có nguồn dựng lại không?** Nếu không, cache eviction có thể là mất dữ liệu thực.
3. **TTL là giới hạn tồn tại tối đa hay ràng buộc key không được mất sớm?** Redis chỉ bảo đảm cơ chế expire theo nghĩa thứ nhất, không hứa giữ key đến hết TTL.
4. **Truy cập có temporal locality cao không?** Nếu có, benchmark LRU.
5. **Một số ít key chiếm phần lớn request không?** Nếu có, benchmark LFU.
6. **Hot set thay nhanh đến đâu?** Nếu thay rất nhanh, LRU có thể thích nghi tốt hơn một LFU chưa tune decay.
7. **Chi phí cache miss và kích thước key có khác nhau không?** Nếu có, đo cost/byte, xem xét chia cache.
8. **Tập key có TTL chiếm bao nhiêu bộ nhớ?** Volatile policy có thể không còn key eligible.
9. **OOM write errors có được ứng dụng xử lý không?** Noeviction cần backpressure/capacity và cảnh báo.
10. **Cluster có shard/hot slot riêng không?** Chính sách hoạt động theo node, không có pool RAM toàn cục.

Nếu thiếu số liệu cho các câu hỏi, ưu tiên **inventory và load test** trước khi chỉnh production.

### 10.2. Ma trận quyết định cho Redis workload điển hình

| Loại tải | Mất key do eviction | Mẫu truy cập | Ứng viên thử nghiệm | Rủi ro cần kiểm soát |
|---|---|---|---|---|
| Cache nội dung bài học | Được | Recency rõ, hot set thay theo giờ | `allkeys-lru` | DB burst khi miss |
| Cache bài học hot ổn định | Được | Zipf/skew cao, one-hit traffic nhiều | `allkeys-lfu` | Decay không kịp biến động |
| Cache query uniform | Được | Gần ngẫu nhiên, key giá trị tương đương | `allkeys-random` | Có thể evict hot key bất ngờ |
| Cache có expire, key không TTL muốn giữ | Chỉ một phần được | TTL subset đủ lớn | `volatile-lru` hoặc `volatile-lfu` | Key quan trọng có TTL cũng bị chọn |
| Cache TTL gần hết ít giá trị | Được | Thời gian còn sống là tín hiệu tốt | `volatile-ttl` | Hot key hết hạn sớm |
| Session đăng nhập | Tùy hợp đồng; thường không | TTL, nhiều session ít được đọc | Không eviction trên store riêng | Evict trước TTL gây logout |
| Rate limit, quota | Không được reset tùy tiện | Counter hot, TTL | Store/thiết kế riêng | Eviction có thể bypass giới hạn |
| Idempotency key | Không được mất trong retention | Ghi rồi ít đọc | `noeviction` / durable design | Eviction tạo duplicate |
| Redis Stream công việc | Không được mất event | Append/consume | `noeviction` trên store thích hợp | Write OOM cần backpressure |
| Leaderboard tái tính được | Có thể nhưng rebuild đắt | Hot keys và cập nhật nhiều | So `allkeys-lru`/`lfu` | Chi phí rebuild, stale |
| Redis vừa cache vừa state critical | Không thống nhất | Mixed | **Tách instance/deployment** | Không policy đơn lẻ nào bảo vệ theo prefix |

### 10.3. Ba tình huống lựa chọn

**Tình huống A — Ứng dụng học bài:** 95% key là cache, nguồn PostgreSQL có thể tái dựng; người học đọc lặp lại trong phiên 10–30 phút. Bắt đầu thử `allkeys-lru`, so với `allkeys-lfu` khi có nhiều bài hot ổn định. Đo hit ratio theo lesson, DB QPS và p99.

**Tình huống B — Cache tìm kiếm:** 80% request tập trung vào một số query phổ biến, còn lại là nhiều query mới chỉ đọc một lần. Thử `allkeys-lfu` và cơ chế **chặn đưa quá nhiều one-hit query vào cache** ở application. Lưu ý Redis LFU không phải admission policy hoàn chỉnh theo chi phí backend.

**Tình huống C — Redis giữ sessions và Stream:** không chấp nhận mất key sớm. Không dùng `allkeys-lru` chỉ để tăng hit ratio. Tách cache ra deployment khác; state có `noeviction`, capacity alarms, persistence, replication và backup phù hợp. Nếu không thể tách, phải chấp nhận một tradeoff rõ ràng về độ an toàn dữ liệu hoặc tính sẵn sàng, không che nó bằng tên policy.

## 11. Kích thước key: lựa chọn theo số lần truy cập chưa đủ

### 11.1. Một số key lớn có thể chiếm phần lớn RAM

Giả sử có:

~~~text
10.000 key nhỏ, payload 1 KiB/key
50 key lớn, payload 1 MiB/key
~~~

Dù chỉ có 50 key lớn, chúng có tổng payload lớn hơn nhiều nhóm key nhỏ. Redis còn dùng memory overhead cho key name, metadata, encoding, hash tables, allocator và các cấu trúc dữ liệu phức tạp.

LRU/LFU chủ yếu dựa tín hiệu truy cập; **không trực tiếp tối ưu chi phí miss trên mỗi MiB** theo mục tiêu sản phẩm. Nếu giữ một key lớn ít giá trị buộc evict rất nhiều key nhỏ, hit ratio tổng có thể giảm.

### 11.2. Quan sát memory usage của một key

Chỉ trên môi trường được phép và chọn key mẫu:

~~~redis
MEMORY USAGE cache:lesson:101
TYPE cache:lesson:101
TTL cache:lesson:101
~~~

`MEMORY USAGE` cung cấp ước lượng bộ nhớ cho key/value theo cách Redis đo. Không chạy millions of `MEMORY USAGE`/`TYPE` toàn keyspace production chỉ để tạo báo cáo; scanning nhiều key có thể gây load đáng kể. Dùng sampling hoặc telemetry theo namespace.

### 11.3. Một mô hình đánh giá theo chi phí

Với nhóm key i:

\[
C_i \approx P(\text{miss}_i)\times \text{cost of rebuilding}_i.
\]

Đây là công cụ phân tích ở lớp ứng dụng, **không phải điểm số trực tiếp Redis đưa vào allkeys-lfu/lru**. Cần cân nhắc thêm size, freshness, TTL và backend capacity. Đối với cache rất đắt, có thể tách Redis instance hoặc dùng cơ chế giữ nóng theo business thay vì để nó cạnh tranh ngẫu nhiên với bulk results.

### 11.4. Hot key và hot slot trong Cluster

Tên key như `cache:{giantTenant}:*` có thể gom quá nhiều dữ liệu vào cùng một slot. Một shard có thể evict liên tục trong khi các shard khác dư RAM.

Không cố giải quyết mọi hotspot bằng cách đổi policy. Xem xét hash tag theo aggregate thật sự cần multi-key atomicity, phân bố tải, memory per primary, topology và chiến lược thêm shard/cân bằng slot. Không phá ràng buộc transaction cùng slot một cách tùy tiện.

## 12. TTL và eviction phải được thiết kế cùng nhau

### 12.1. TTL tối đa khác cam kết giữ key

~~~redis
SET cache:lesson:101 "payload-v1" EX 300
GET cache:lesson:101
TTL cache:lesson:101
~~~

Key có thể mất vì **TTL hết hạn** hoặc vì **eviction trước TTL**. Cả hai đều phải đi qua cache-miss fallback. Đừng dùng TTL để cam kết người dùng sẽ giữ session, khóa hay idempotency record đủ lâu nếu policy còn cho phép evict nó.

### 12.2. Volatile policy phụ thuộc kỷ luật gắn TTL

So sánh:

~~~redis
SET cache:lesson:102 "payload" EX 300
SET cache:lesson:103 "payload"
~~~

Với `volatile-lfu`, key 102 eligible còn key 103 **không**. Nếu code tạo cache quên `EX`, nhiều key không TTL có thể chiếm hết bộ nhớ mà policy volatile không chọn được, gây lỗi ghi.

### 12.3. SET có thể xóa TTL cũ

Redis `SET key value` thông thường thay value và **bỏ thời gian hết hạn** đang có nếu không dùng tùy chọn giữ TTL thích hợp.

~~~redis
SET lab:cache:item "one" EX 300
TTL lab:cache:item
SET lab:cache:item "two"
TTL lab:cache:item
~~~

Sau lần `SET` thứ hai, `TTL` có thể trả `-1`: key không còn expiration. Nếu dùng volatile policy, nó vừa thoát khỏi tập eligible.

Ở Redis hỗ trợ `SET ... KEEPTTL`, ứng dụng có thể giữ TTL theo contract. Nhưng phải phân biệt trường hợp **muốn gia hạn TTL** với **giữ thời điểm hết hạn hiện tại**; chúng không tương đương.

### 12.4. TTL quá đồng đều gây stampede

Nếu hàng chục nghìn key cùng được tạo với TTL 5 phút, chúng có thể hết hạn gần nhau, tạo nhiều cache misses đồng thời và làm nghẽn database. Eviction hàng loạt trên nhóm hot cũng có thể gây thundering herd.

Biện pháp ở ứng dụng:

- TTL jitter có kiểm soát và phù hợp freshness SLA.
- Single-flight/request coalescing theo cache key.
- Cache warming cho các dữ liệu hot.
- Rate limiting và circuit breaker của backend.
- Soft TTL / stale-while-revalidate **chỉ khi dữ liệu được phép stale**.
- Đo số query DB, p99 và số lần backend tải lại cùng key.

Không dùng stale data cho authorization, tồn kho/tiền tệ hoặc quy trình có yêu cầu tính mới mạnh nếu chưa có cơ chế correctness riêng.

### 12.5. expired_keys khác evicted_keys

`INFO stats` có thể hiển thị:

- `expired_keys`: key bị xóa bởi expiration.
- `evicted_keys`: key bị thu hồi do sức ép memory theo policy.

Một `GET` trả nil **không** chứng minh đó là eviction. Cần xem delta của counters, TTL policy, log ứng dụng và sự kiện deployment/restore.

## 13. Quan sát bộ nhớ và chi phí thực thi

### 13.1. Bảng metric theo mục tiêu

| Nhóm metric | Lệnh hoặc nguồn | Dùng để |
|---|---|---|
| Cấu hình | `CONFIG GET maxmemory` | Xác minh ngân sách |
| Chính sách | `CONFIG GET maxmemory-policy` | Xác minh policy |
| Bộ nhớ allocator | `INFO memory` / `used_memory` | Theo dõi tăng data |
| RSS / fragmentation | `used_memory_rss`, `mem_fragmentation_ratio` | Chừa headroom |
| Dataset/overhead | `used_memory_dataset` | Ước lượng tính chất memory |
| Memory không tính eviction | `mem_not_counted_for_evict` | Hiểu buffer và ngân sách |
| Lookup | `keyspace_hits`, `keyspace_misses` | Tính hit ratio theo delta |
| Eviction | `evicted_keys` | Xác định pressure |
| Expiration | `expired_keys` | TTL churn |
| Tỷ lệ lỗi ghi | Application error metrics | Nhận diện noeviction/OOM |
| Latency | `SLOWLOG`, `LATENCY`, app p99 | Phân biệt server và client |
| Backend load | DB QPS/CPU/pool wait | Chi phí cache miss |
| Cluster per-node | `INFO memory` từng primary | Phát hiện hot shard |

### 13.2. Không đọc một metric để kết luận policy sai

**Evicted_keys tăng** có thể là điều bình thường của một cache được thiết kế để vận hành sát ngân sách RAM. Điều đáng quan tâm là nó khiến hit ratio giảm, backend overload, latency tăng hoặc làm rơi dữ liệu quan trọng hay không.

**Evicted_keys bằng 0** không tự chứng minh cấu hình tốt: có thể RAM đang dư, `noeviction` gây OOM errors, hoặc policy volatile không tìm được key eligible.

**Hit ratio 99%** không chứng minh mọi thứ ổn: có thể 1% miss rất đắt, key session bị mất sớm hoặc một shard hot đang gây p99 cao.

### 13.3. RSS cao sau khi key đã xóa

Redis allocator/OS có thể không trả ngay mọi trang đã cấp phát về hệ điều hành sau eviction hoặc expiration. Do đó `used_memory` giảm nhưng `used_memory_rss` chưa giảm tương ứng là tình huống có thể gặp.

Không tự dùng `MEMORY PURGE`, restart hoặc thay allocator settings trên production mà chưa phân tích tác động; cần theo dõi fragmentation/allocator, workload và peak memory.

### 13.4. Chi phí của BGSAVE/BGREWRITEAOF

Khi Redis fork để thực hiện một số tác vụ persistence như `BGSAVE` hay AOF rewrite, copy-on-write có thể làm tăng RSS nếu dữ liệu thay đổi mạnh. Một cache đang write churn cao có thể vượt container memory dù `used_memory` gần `maxmemory` hợp lệ.

Vì vậy policy selection phải kết hợp **persistence và memory headroom**, không chỉ policy logic.


## 14. Thiết kế thử nghiệm công bằng giữa các policy

### 14.1. Đừng benchmark một policy trên production rồi đoán policy còn lại

Muốn so sánh `allkeys-lru` với `allkeys-lfu`, cần giữ các biến quan trọng **giống nhau**:

- Cùng Redis version và cấu hình phần cứng/container.
- Cùng `maxmemory`, số lượng connections và mức tải nền.
- Cùng tập key, phân phối kích thước object và TTL.
- Cùng trace request/ghi; cùng thời gian warm-up.
- Cùng giới hạn CPU/RAM và điều kiện AOF/RDB nếu được bật.
- Quan sát hit ratio, p95/p99, backend requests, eviction rate và OOM errors.
- Lặp nhiều lần để tránh kết luận từ một lần ngắn mang tính ngẫu nhiên.

Đánh giá giai đoạn **steady state** và giai đoạn **workload shift** riêng. Policy tốt ở trạng thái ổn định có thể tệ khi có một đợt truy cập query ngẫu nhiên hoặc hot set đổi nhanh.

### 14.2. Tạo workload gần thực tế

Bốn profile hữu ích:

| Profile | Truy cập giả định | Để kiểm tra |
|---|---|---|
| Uniform | Gần như mọi key có xác suất ngang nhau | Random so với LRU/LFU |
| Temporal locality | Người dùng truy cập lại những key vừa mở | LRU |
| Heavy-tail/Zipf | 10–20% key nhận phần lớn request | LFU |
| Hot-set shift | Mỗi vài phút tập key hot thay đổi | Tốc độ thích nghi LRU/LFU decay |
| One-hit scan | Rất nhiều key được đọc đúng một lần | Chống cache pollution |
| Mixed-size | Một số key rất lớn, còn lại nhỏ | Memory efficiency |
| Expiration burst | Nhiều key TTL hết cùng lúc | Stampede/DB capacity |

Các tỷ lệ trong bảng là **ví dụ kịch bản**, không phải quy luật Redis. Tốt nhất lấy trace đã được ẩn danh từ ứng dụng thực, sau đó tái phát trong lab bằng dữ liệu mô phỏng không nhạy cảm.

### 14.3. Kế hoạch đo theo 5 pha

1. **Baseline:** khởi tạo một Redis lab riêng với policy thử nghiệm, data set và ngân sách RAM đã xác định.
2. **Warm-up:** phát traffic để cache đạt trạng thái đủ trưởng thành; loại thời gian khởi động khỏi metric steady state.
3. **Steady state:** chạy workload chính, thu hits/misses, evictions, RSS và độ trễ.
4. **Stress/shift:** thêm one-hit queries, đổi hot set, chạy burst TTL expiration để quan sát thay đổi.
5. **Recovery:** đánh giá thời gian hit ratio/phản hồi hồi phục, DB backend và error rate sau burst.

Không thay đổi policy ở giữa một lượt rồi so sánh kết quả như hai hệ thống độc lập: cache metadata và tập key còn tồn tại có thể làm sai so sánh. Nên tái tạo môi trường kiểm thử giống nhau cho mỗi lượt.

### 14.4. Ngân sách memory cho lab

Trên Redis **lab chuyên dụng** (không chứa dữ liệu của người dùng), có thể đặt giới hạn nhỏ để quan sát eviction:

~~~redis
CONFIG SET maxmemory 64mb
CONFIG SET maxmemory-policy allkeys-lru
CONFIG GET maxmemory-policy
INFO memory
INFO stats
~~~

Sau khi hoàn thành một bài test, tái tạo lại lab hoặc khôi phục cấu hình test đã ghi nhận, rồi thử policy khác. Không chuyển các lệnh `CONFIG SET` này sang Redis production; `64mb` chỉ là ví dụ lab.

Ở nhiều workload, nếu chưa nạp dữ liệu đủ để chạm ngưỡng, `evicted_keys` sẽ không tăng. Điều đó **không phải kết luận policy tốt hơn**, mà chỉ cho thấy chưa có áp lực bộ nhớ.

### 14.5. Bảng kết quả đánh giá giả định

| Policy | Hit ratio | p99 app | Evictions/s | DB QPS | Ghi chú |
|---|---:|---:|---:|---:|---|
| allkeys-lru | 91% | 120 ms | 40 | 900 | Hot set đổi nhanh |
| allkeys-lfu | 94% | 180 ms | 35 | 600 | Một số miss chi phí cao |
| allkeys-random | 80% | 240 ms | 45 | 1.800 | Không giữ hot keys tốt |

**Tất cả số liệu là minh họa giả định**, không phải benchmark Redis thật. Ở ví dụ này LFU có hit ratio cao nhưng p99 **tệ hơn LRU**; cần tìm nguyên nhân, ví dụ LFU giữ key nhỏ hot nhưng evict object đắt. Không tự chọn LFU chỉ vì 94% lớn hơn 91%.

### 14.6. Thử nghiệm có thể thất bại dù hit ratio tăng

Một policy khiến cache hits tăng nhưng gây:

- Redis CPU cao hơn, dẫn tới queueing latency;
- RSS chạm container limit vì memory overhead;
- Backend tải lại dữ liệu hiếm rất đắt;
- Session bị evict sớm;
- Một primary shard quá tải;
- Redis Streams/locks mất dữ liệu;

thì policy đó **không đạt yêu cầu tổng thể**. “Tối ưu” phải được đánh giá bằng mục tiêu kinh doanh và vận hành cụ thể.

## 15. Java/Jedis: thiết kế cache miss và bảo vệ backend

### 15.1. Mẫu cache-aside cơ bản

Redis đóng vai trò cache, database là nguồn sự thật:

~~~mermaid
flowchart TD
    A["API GET lesson"] --> B["Redis GET cache key"]
    B --> C{"Có payload hợp lệ?"}
    C -- "Có" --> D["Trả response từ cache"]
    C -- "Không" --> E["Đọc database nguồn"]
    E --> F{"Có dữ liệu?"}
    F -- "Không" --> G["Trả not found theo policy"]
    F -- "Có" --> H["SET cache với TTL"]
    H --> I["Trả response từ database"]
~~~

Điều này đảm bảo eviction không làm mất data source. Nhưng nếu Redis lỗi OOM/timeout, ứng dụng phải chọn rõ fallback hay fail, và ngăn database bị quá tải.

### 15.2. Ví dụ Jedis minh họa

Ví dụ một service đọc bài học, với fallback từ nguồn dữ liệu giả định. API cụ thể có thể thay đổi theo Jedis version, nhưng luồng cache-aside không phụ thuộc vào thư viện:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

public final class LessonCache {
    private static final int TTL_SECONDS = 300;

    private final Jedis jedis;

    public LessonCache(Jedis jedis) {
        this.jedis = jedis;
    }

    public String getLesson(String lessonId) {
        // lessonId phải là ID nội bộ đã validate.
        String key = "cache:lesson:" + lessonId;

        String cached = jedis.get(key);
        if (cached != null && isValidPayload(cached)) {
            return cached;
        }

        String fromDb = loadLessonFromAuthoritativeDatabase(lessonId);
        if (fromDb == null) {
            return null;
        }

        // Ở production cần bao lỗi Redis và chính sách fallback rõ.
        jedis.set(key, fromDb, SetParams.setParams().ex(TTL_SECONDS));
        return fromDb;
    }

    private boolean isValidPayload(String payload) {
        return payload != null && !payload.isEmpty();
    }

    private String loadLessonFromAuthoritativeDatabase(String lessonId) {
        // Chỉ minh họa: tích hợp repository/service thực tế ở đây.
        return "{lessonId:" + lessonId + "}";
    }
}
~~~

**Giới hạn của ví dụ:**

- `Jedis` connection không nên được chia sẻ đồng thời giữa nhiều thread. Production nên dùng pool/client thread-safe phù hợp.
- `loadLessonFromAuthoritativeDatabase` chỉ là placeholder minh họa, **không phải truy vấn database thật**.
- Bắt exception và điều phối timeout/fallback tùy SLA; không chặn API vô thời hạn.
- `isValidPayload` trong ví dụ quá đơn giản; production cần schema version và dữ liệu hợp lệ.
- Để tránh stampede, nên dùng per-key single-flight hoặc stale-while-revalidate nếu nghiệp vụ cho phép.
- Không cache negative result vô hạn; nếu dùng negative caching cần TTL riêng để tránh dữ liệu sai kéo dài.
- `SetParams` overload cần đối chiếu Jedis version của dự án.

### 15.3. Xử lý lỗi OOM theo dữ liệu

Với cache có nguồn sự thật, nếu `SET` cache bị từ chối do noeviction/OOM:

- Phải phân biệt **đọc database thành công** với **ghi cache thất bại**.
- Có thể vẫn trả dữ liệu đúng từ DB nếu product SLO cho phép.
- Ghi metric cache write failure để SRE biết cache đang mất chức năng.
- Giới hạn request đến database để tránh stampede.

Với thao tác nghiệp vụ quan trọng, ví dụ cập nhật tiến độ học chỉ có ở Redis:

- Không được trả “lưu thành công” nếu Redis write thất bại.
- Có thể phải trả lỗi rõ hoặc lưu vào transactional source khác theo thiết kế.
- Không đổi policy sang allkeys để ép ghi mà làm mất data khác.

### 15.4. Tránh retry mù đối với write

Nếu Java gửi `INCR` rồi mất reply, client không chắc server đã thực hiện chưa. Retrying không có idempotency có thể tăng lần hai.

Eviction gây key miss **không phải** cơ chế xác nhận request ID đã xử lý. Khi cần exactly-once ở nghiệp vụ, giữ idempotency record trong nguồn durable/không bị eviction sớm và có hợp đồng retention rõ ràng.

### 15.5. Nên instrument những chỉ số nào?

Một API cache-aside nên thu:

~~~text
cache_read_total{domain="lesson",outcome="hit"}
cache_read_total{domain="lesson",outcome="miss"}
cache_write_total{domain="lesson",outcome="success"}
cache_write_total{domain="lesson",outcome="failure"}
cache_load_seconds{domain="lesson"}
cache_payload_bytes{domain="lesson"}
backend_query_total{domain="lesson"}
backend_query_errors_total{domain="lesson"}
~~~

Các tên metric là đề xuất, không phải những trường Redis/Jedis tự cung cấp. Không đưa user ID/lesson payload vào metric labels với cardinality quá lớn.

## 16. Redis Cluster và replication: eviction không chia chung toàn hệ thống

### 16.1. Mỗi primary có ngưỡng và hotspot riêng

Giả sử:

~~~text
Primary A: 1.9 / 2.0 GiB, evictions tăng
Primary B: 0.7 / 2.0 GiB, evictions 0
Primary C: 1.1 / 2.0 GiB, evictions 0
~~~

Các con số là ví dụ; không có chuyện Redis tự mượn RAM trống của B/C cho A. Ở một Cluster, cần xem memory/eviction theo **từng primary**, phân bố slot, hot keys và chi phí rebalancing.

### 16.2. Replica không phải vùng bảo vệ dữ liệu bị evict

Primary thu hồi một key nghĩa là key đó bị loại khỏi dataset logic theo cơ chế Redis. Replica sao chép thay đổi từ primary theo replication; không nên kỳ vọng replica sẽ giữ một bản “backup” của key vừa bị eviction trên primary.

Replication thường bất đồng bộ, nên trong cửa sổ failover còn có nguy cơ mất write gần nhất. RDB/AOF và backup không biến allkeys eviction thành một cơ chế lưu trữ dữ liệu nguyên vẹn.

### 16.3. Chọn policy trên các node cần nhất quán với mục đích vận hành

Trong Cluster, khi slot được chuyển từ A sang B, những key đó chịu pressure và policy của node đích. Nếu A dùng policy cache-only, B lại `noeviction` và gần đầy, lệnh ghi có thể gặp OOM sau reshard dù trước đó hoạt động bình thường.

Bảo đảm cấu hình policy/memory budget phù hợp trên những node cùng đảm nhận một miền dữ liệu và kiểm thử trước thay đổi topology. Không kết luận chỉ bằng việc `CLUSTER INFO` báo cluster_state:ok.

### 16.4. Dữ liệu có TTL trong Cluster

Một key cache có thể hết TTL hoặc bị evict trước khi hoàn tất migration/resharding. Nếu ứng dụng thấy `GET` trả nil sau `MOVED`/`ASK`, không vội quy là Redis di chuyển dữ liệu sai; cần kiểm tra TTL, eviction metric tại node đích và trạng thái owner slot.

### 16.5. Khi nào thêm RAM, thêm shard hoặc đổi key design?

| Triệu chứng | Cần xem xét |
|---|---|
| Mọi primary đều áp sát memory budget | Tăng RAM hoặc capacity, điều chỉnh retention |
| Một primary hot, các node khác dư | Hot slot, key placement, rebalancing |
| Một key đơn lẻ rất lớn | Data modeling, chunking/splitting hợp lý |
| Eviction nhiều nhưng hit ratio tốt, backend ổn | Có thể là cache vận hành đúng trong budget |
| OOM nhiều ở noeviction node | Thêm capacity, giảm data có kiểm soát, backpressure |
| Session/stream bị evict | Sai failure domain/policy; tách critical state |
| RSS vượt limit dù used_memory dưới maxmemory | Buffers, fragmentation, persistence COW, headroom |

Đổi từ `allkeys-lru` sang `allkeys-lfu` **không** giải quyết được mọi vấn đề capacity, nhất là keyspace quá lớn hoặc phân bố slot không đều.

## 17. Runbook khi xảy ra OOM hoặc eviction storm

### 17.1. Những gì phải xác minh trước khi can thiệp

1. **Sự cố thuộc Redis node nào?** Trong Cluster, tìm đúng primary/shard.
2. **Có thực sự bị eviction không?** Xem delta `evicted_keys`, `expired_keys` và lỗi OOM ở app.
3. **Policy hiện tại là gì?** `CONFIG GET maxmemory-policy`; đối chiếu từ configuration management.
4. **Key nào eligible?** Dùng inventory TTL coverage và lớp dữ liệu, tránh full scan gây tải.
5. **Dataset có critical state không?** Không đổi sang allkeys trước khi xác nhận.
6. **RSS/container còn headroom không?** Kiểm tra `used_memory_rss`, buffers, fork.
7. **Tỷ lệ cache misses và backend tải thế nào?** Xem DB QPS, p99, errors.
8. **Có spike TTL expiration/warm-up không?** Phân biệt expired và evicted.
9. **Có sự kiện reshard/failover/deploy không?** Một slot vừa chuyển có thể làm node đích đầy.
10. **Có đường rollback không?** Backup config, test plan và tiêu chí dừng.

### 17.2. Các can thiệp đúng lớp vấn đề

| Nguyên nhân | Hướng xử lý phù hợp | Không nên làm |
|---|---|---|
| Cache-only, policy kém hit ratio | Benchmark policy khác, tune TTL/samples | Chỉnh trực tiếp trên production không đo |
| Cache miss gây DB overload | Single-flight, rate limit, warming | Tăng retry vô hạn |
| Volatile policy hết key eligible | Fix TTL coverage, tách instance/cache | Chỉ tăng `maxmemory-samples` |
| State critical đang bị evict | Cô lập state, thiết kế lại store, restore/reconcile nếu cần | Dùng LRU/LFU rồi hy vọng giữ key |
| OOM trên noeviction | Scale capacity, backpressure, controlled retention | Chuyển sang allkeys để xóa state |
| RSS quá cao | Xem buffers, fragmentation, COW, host limit | Đặt maxmemory bằng hard memory limit |
| Một shard nóng | Phân tích key/slot, reshard theo runbook | Tăng RAM ở các shard không bị áp lực |
| Event stream lớn dần | Retention/trimming có xác nhận nghiệp vụ | Cho eviction xóa stream tùy tiện |

### 17.3. Các bước rollout một policy mới

**Chuẩn bị:** inventory key classes, quyền dữ liệu, phân loại critical state, yêu cầu TTL và RPO. Đo baseline một cửa sổ đủ dài.

**Lab:** tái hiện dữ liệu/trace đã ẩn danh, benchmark nhiều policy với maxmemory và workload như nhau; đo hit ratio, miss cost, p99, DB QPS và pressure.

**Canary:** nếu kiến trúc hỗ trợ, thử trên một cache instance có thể tái dựng/traffic nhỏ. Không đưa state không thể mất vào canary eviction.

**Theo dõi:** giám sát metrics trước/sau và ngưỡng dừng: OOM tăng, session miss bất thường, DB quá tải, p99 xấu, dữ liệu sai.

**Rollback:** đưa policy/config và traffic về kế hoạch trước, đồng thời đánh giá những key đã bị evict. **Rollback cấu hình không tự khôi phục những key đã bị xóa**; cần fallback/rebuild từ source và đối soát.

### 17.4. Không dùng CONFIG SET như một công cụ chữa cháy thiếu kế hoạch

`CONFIG SET maxmemory-policy allkeys-lru` có thể khiến Redis bắt đầu evict key thuộc mọi namespace ngay khi cần memory. Nó không chỉ ảnh hưởng request mới mà cả dataset đang tồn tại trong node. Một thao tác tức thời có thể tạo mất dữ liệu không thể khôi phục từ Redis.

Nếu có state critical, **không được** đổi policy sang allkeys chỉ để loại bỏ lỗi OOM mà chưa có quyết định dữ liệu và recovery plan.


## 18. Bài thực hành: chọn policy có bằng chứng

**Phạm vi:** tất cả thao tác thay đổi cấu hình phải chạy trên Redis **lab/staging dành riêng**. Không thực hiện `CONFIG SET maxmemory`, thay policy, `FLUSHALL` hoặc tạo eviction storm trên instance đang phục vụ người dùng. Mọi đường dẫn dữ liệu/TTL/key đều minh họa; với dữ liệu quan trọng phải có bản sao và môi trường thử nghiệm độc lập.

### Bài 1 — Phân loại lớp dữ liệu

Cho 8 nhóm key: cache lesson, cache search, session, one-time token, rate limit, leaderboard, Stream job và progress counter.

**Yêu cầu:** đánh dấu key nào có thể evict sớm; key nào có nguồn tái dựng; key nào cần giữ đến hết TTL; key nào cần durable state. Chọn một hoặc hai Redis deployment phù hợp, giải thích tại sao không chọn một policy toàn cục theo prefix.

### Bài 2 — So sánh expiration với eviction

Trên Redis lab:

~~~redis
SET lab:temp:1 value EX 3
TTL lab:temp:1
~~~

Sau thời gian chờ phù hợp, kiểm tra `GET`/`TTL`. Đọc `INFO stats` trước và sau để quan sát expiration; sau đó trong test khác, tạo đủ pressure với cache data để đo eviction.

**Yêu cầu:** phân biệt `expired_keys` và `evicted_keys`; giải thích vì sao key có TTL có thể bị evict trước thời điểm expire.

### Bài 3 — TTL coverage và volatile policy

~~~redis
SET lab:cache:with-ttl a EX 600
SET lab:cache:no-ttl b
SET lab:session:u42 active EX 1800
TTL lab:cache:with-ttl
TTL lab:cache:no-ttl
TTL lab:session:u42
~~~

**Yêu cầu:** xác định key nào đủ điều kiện với `volatile-lru`/`volatile-lfu`/`volatile-ttl`. Vì sao session có TTL **không được bảo vệ** chỉ nhờ prefix `session:`?

### Bài 4 — SET và KEEPTTL

~~~redis
SET lab:cache:keep one EX 300
TTL lab:cache:keep
SET lab:cache:keep two
TTL lab:cache:keep
~~~

**Yêu cầu:** giải thích vì sao lệnh SET thứ hai có thể xóa TTL. Thiết kế lại thao tác cập nhật với `SET ... KEEPTTL` nếu Redis version hỗ trợ hoặc dùng option expire phù hợp với contract.

### Bài 5 — Tính hit ratio theo delta

Cho số liệu:

~~~text
t0: hits=500.000, misses=100.000, evicted=2.000
t1: hits=680.000, misses=120.000, evicted=6.500
Cửa sổ đo: 10 phút
~~~

**Yêu cầu:** tính hit ratio cửa sổ, miss ratio và evictions/s; phân biệt với hit ratio tích lũy từ thời điểm Redis khởi động. Tính lại nếu `keyspace_hits` bị reset do Redis restart và nêu cách nhận biết.

### Bài 6 — Temporal locality và LRU

Tạo một trace truy cập trong lab với nhóm `lesson:A–D`: người học đọc lại A/B nhiều lần trong một session, sau đó lặp dữ liệu mới.

**Yêu cầu:** dự đoán khi nào `allkeys-lru` hữu ích; chạy thử dưới memory pressure, quan sát `evicted_keys` và hit ratio. Vì sao không thể đoán chính xác key bị evict mỗi lần do approximate LRU?

### Bài 7 — LFU và one-hit scan

Tạo trace có 100 key hot lặp lại nhiều lần, cộng 10.000 key random được dùng một lần. So sánh `allkeys-lru` và `allkeys-lfu` trên Redis lab với memory/cấu hình tương đương.

**Yêu cầu:** đo hit ratio sau warm-up, khi scan diễn ra và khi scan kết thúc. Giải thích LFU decay và tại sao không xem LFU counter là số lần truy cập thực.

### Bài 8 — Hot set dịch chuyển nhanh

Trong pha 1, key nhóm A được truy cập lặp lại; pha 2 nhóm B thay thành nhóm hot, A không được đọc nữa.

**Yêu cầu:** so sánh tốc độ thích nghi của LRU với LFU trên các cấu hình decay khác nhau. Policy nào phục hồi hit ratio nhanh hơn trong trace của bạn? Không trả lời dựa vào một tên thuật toán mà không đo.

### Bài 9 — Random và volatile-ttl

Giả sử ba key có TTL còn lại 10 giây, 30 phút và không TTL; key 10 giây là key hot nhất.

**Yêu cầu:** so sánh tập key eligible và thứ tự lựa chọn có thể xảy ra ở `volatile-ttl`, `volatile-random` và `allkeys-random`. Vì sao volatile-ttl không trực tiếp tối ưu hit ratio?

### Bài 10 — noeviction và OOM

Trên Redis lab riêng đã cấu hình ngân sách nhỏ và `noeviction`, ghi data cache với payload test cho tới khi vượt ngưỡng. Quan sát response và log client.

**Yêu cầu:** phân biệt OOM write error với mất dữ liệu do eviction; thiết kế phản ứng của Java API khi database source có dữ liệu nhưng Redis cache write thất bại. Vì sao `noeviction` không đồng nghĩa Redis luôn ghi thành công?

### Bài 11 — Memory overhead và RSS

Đọc:

~~~redis
INFO memory
CONFIG GET maxmemory
INFO stats
~~~

**Yêu cầu:** phân biệt `used_memory`, `used_memory_rss`, `mem_fragmentation_ratio` và `mem_not_counted_for_evict`. Vẽ ngân sách memory của container, giải thích vì sao không nên đặt `maxmemory` đúng bằng host limit.

### Bài 12 — Bài toán key lớn

Có 10.000 key nhỏ 1 KiB và 50 key lớn 1 MiB. Hệ thống có một số key lớn chỉ được đọc một lần nhưng dữ liệu nhỏ được đọc lặp lại.

**Yêu cầu:** giải thích tại sao hit ratio theo request và chi phí RAM không luôn tương quan. Đề xuất cách đo `MEMORY USAGE` theo mẫu, điều chỉnh admission hoặc tách cache.

### Bài 13 — Cluster nóng một shard

Một Redis Cluster có ba primary, memory usage lần lượt 95%, 35% và 45% ngân sách; primary A evict liên tục, primary B/C không evict.

**Yêu cầu:** đo `INFO memory` từng node, xem phân bố slot/key, giải thích vì sao đổi `maxmemory-policy` trên toàn cluster có thể không giải quyết hotspot. Đề xuất phương án cân bằng/thiết kế lại hash tag.

### Bài 14 — Session và idempotency

Một service lưu session có TTL 30 phút và idempotency record TTL 24 giờ chung với cache TTL. Product yêu cầu không logout ngẫu nhiên và không xử lý trùng payment.

**Yêu cầu:** tại sao `volatile-lru` vẫn nguy hiểm? Hãy thiết kế failure-domain separation, noeviction/retention và nguồn giao dịch có thẩm quyền. Phân biệt hậu quả cache miss với idempotency record miss.

### Bài 15 — Benchmark có chi phí miss

Cho 2 workload đều hit ratio 90%: cache A có miss latency 2 ms, cache B có miss latency 200 ms.

**Yêu cầu:** so sánh backend cost, p99 và nguồn dữ liệu có thể quá tải. Xây báo cáo kết quả policy có hit ratio, eviction/s, p95/p99, DB QPS, error rate và memory headroom.

### Bài 16 — Diễn tập rollback policy

Trong Redis lab chỉ có cache, thử thay policy sau khi thu baseline; ghi lại config, state, các key bị evict và metric backend.

**Yêu cầu:** khi quay lại policy cũ, key đã bị evict có tự phục hồi không? Cần rebuild/warm cache và quan sát những gì trước khi tuyên bố rollback thành công?

## 19. Câu hỏi tự kiểm tra

1. Eviction khác expiration như thế nào?
2. Key có TTL 30 phút có bắt buộc tồn tại đủ 30 phút không nếu policy cho phép evict?
3. `noeviction` ngăn điều gì và không ngăn điều gì?
4. Những policy nào xét mọi key? Những policy nào chỉ xét key có expire?
5. Tại sao prefix `cache:` không khiến key tự đủ điều kiện volatile eviction?
6. `allkeys-lru` và `allkeys-lfu` khác nhau ở ý tưởng recency/frequency?
7. Vì sao không thể dự đoán chính xác key bị evict qua một phép LRU Redis?
8. LFU counter của Redis có phải số lượt truy cập chính xác không?
9. Những tham số LFU nào liên quan đến tăng/decay tần suất?
10. Truy cập kiểu Zipf và one-hit scan thường gợi ý candidate nào?
11. Hot set thay đổi theo phút có thể khiến LFU bất lợi khi nào?
12. `allkeys-random` thích hợp trong những trường hợp truy cập nào?
13. `volatile-ttl` tối ưu tiêu chí nào? Có trực tiếp tối đa hit ratio không?
14. Nếu Redis không có key có expire, `volatile-lru` có thể bị gì khi hết RAM?
15. Vì sao session có TTL vẫn dễ bị evict khi dùng volatile policy?
16. Có nên dùng `allkeys-lru` cho Redis Streams chứa công việc chưa xử lý không?
17. Rate-limit key bị evict sớm có thể tạo rủi ro bảo mật/logic gì?
18. Redis `SET key value` có thể làm thay đổi expire cũ như thế nào?
19. Công thức hit ratio là gì? Vì sao phải tính theo delta?
20. `keyspace_hits` và `keyspace_misses` có thể khác cache hit ratio nghiệp vụ ra sao?
21. `expired_keys` và `evicted_keys` phân biệt những nguyên nhân nào?
22. Eviction rate cao có luôn là lỗi của Redis cache không?
23. Evicted_keys không tăng có chứng minh không có OOM/write failures không?
24. Vì sao một cache hit ratio cao hơn có thể có p99 và DB cost tệ hơn?
25. Kích thước key và overhead ảnh hưởng chọn policy thế nào?
26. `used_memory` có bằng `used_memory_rss` không?
27. `maxmemory` có phải hard limit RSS/container không?
28. Vì sao cần headroom cho replication/AOF buffers và fork COW?
29. Mỗi Redis Cluster primary có eviction budget riêng hay cluster tự chia toàn RAM?
30. Một hot hash tag có thể làm một shard thiếu RAM dù các shard khác dư như thế nào?
31. Redis replica có phải backup cho key đã bị evict trên primary không?
32. Java cache-aside nên làm gì nếu Redis GET miss nhưng database vẫn khỏe?
33. Java nên làm gì khi write progress quan trọng gặp OOM?
34. Tại sao retry INCR sau timeout có thể không an toàn?
35. Kết luận benchmark policy nên dựa vào những metric nào ngoài hit ratio?
36. Khi thay policy production, vì sao rollback config không tự phục hồi key đã bị evict?
37. Dấu hiệu nào yêu cầu tách cache và dữ liệu critical thành hai deployment?
38. TTL jitter và request coalescing giúp giảm loại thảm họa nào khi misses tăng?
39. Khi nào nên chọn `noeviction` nhưng vẫn phải đầu tư backpressure và capacity alert?
40. Hãy nêu một quy trình bốn bước để đánh giá policy mới trước khi rollout.

## 20. Tổng kết và checklist lựa chọn

| Câu hỏi thực tế | Hướng quyết định |
|---|---|
| Tất cả key đều là cache có nguồn tái dựng? | Benchmark `allkeys-lru`/`allkeys-lfu` |
| Hot set ổn định, phân phối rất lệch? | Thử `allkeys-lfu`, kiểm tra decay |
| Người dùng thường truy cập lại dữ liệu vừa mở? | Thử `allkeys-lru` |
| Access gần uniform, key giá trị tương đương? | Random có thể là baseline |
| Có đủ key TTL được phép thu hồi? | Nhóm volatile chỉ khi hiểu eligible set |
| TTL còn lại phản ánh giá trị cache? | Cân nhắc `volatile-ttl` |
| Session, lock, quota, idempotency không được mất sớm? | Tách khỏi cache eviction domain |
| Stream hoặc state khó tái dựng? | Store noeviction/durable + capacity/backpressure |
| Một shard tăng memory rất nhanh? | Kiểm tra slot/key placement trước |
| Hit ratio tăng nhưng p99 xấu? | Đo miss cost, DB saturation, key sizes |
| RSS gần container limit? | Chừa headroom và phân tích buffers/fragmentation/COW |
| Noeviction gặp OOM? | Không tự chuyển sang allkeys để xóa state |
| Volatile policy không có key đủ điều kiện? | Kiểm tra TTL coverage và kiến trúc tách dữ liệu |
| Đang thay policy? | Có baseline, lab, canary, rollback và data recovery |

### Checklist vận hành cho Redis cache

- [ ] Đã xác định Redis cache **không giữ dữ liệu nguồn duy nhất**.
- [ ] Có nguồn đọc lại khi key bị evict/expire.
- [ ] Chọn LRU/LFU theo trace và benchmark, không dựa tên policy.
- [ ] Có báo cáo hit ratio theo cửa sổ và từng lớp cache.
- [ ] Đo p95/p99, DB QPS, backend errors và chi phí miss.
- [ ] TTL được đặt/giữ đúng khi `SET` cập nhật dữ liệu.
- [ ] Tập volatile eligible được kiểm tra; không kỳ vọng prefix bảo vệ key.
- [ ] `maxmemory` thấp hơn ngân sách RAM thực tế sau khi chừa headroom.
- [ ] Đo `used_memory`, RSS, fragmentation, eviction và expiration.
- [ ] Các shard trong Cluster được theo dõi độc lập.
- [ ] Session, rate limit, idempotency, Stream được xử lý theo yêu cầu dữ liệu riêng.
- [ ] Có kế hoạch xử lý OOM và backpressure trên client Java.
- [ ] Có phép thử hot set dịch chuyển, one-hit scan và TTL burst.
- [ ] Có rollback và cơ chế tái tạo cache nếu key đã bị xóa.
- [ ] Không dùng eviction như phương án phục hồi dữ liệu từ backup.

**Ghi nhớ:** chọn `maxmemory-policy` là lựa chọn **về rủi ro dữ liệu và tính kinh tế của truy cập**, không chỉ về thuật toán. `allkeys-lru` phù hợp nhiều cache có temporal locality; `allkeys-lfu` đáng thử khi tần suất truy cập lệch mạnh và có hot keys; các policy `volatile-*` chỉ chọn key có expire chứ không biết key nào là session quan trọng; `noeviction` giữ key khỏi eviction nhưng có thể từ chối write khi hết ngân sách bộ nhớ. Để chọn đúng, hãy **phân loại dữ liệu → đo trace/hit ratio và miss cost → benchmark trên memory budget thật → kiểm chứng SLO và khả năng khôi phục**. Khi dữ liệu critical và cache có yêu cầu trái ngược, tách deployment thường an toàn hơn cố tìm một policy chung. Eviction, expiration, RSS, Redis Cluster hotspots và persistence phải được quan sát như những vấn đề có liên quan nhưng không đồng nhất.
