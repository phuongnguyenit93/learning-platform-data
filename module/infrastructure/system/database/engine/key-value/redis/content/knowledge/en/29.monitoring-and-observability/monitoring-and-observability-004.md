# Hit rate, miss rate, expired keys và evicted keys trong Redis

Một nền tảng học trực tuyến dùng Redis để cache thông tin khóa học, đếm lượt truy cập, lưu session có TTL và xử lý dữ liệu tốc độ cao. Khi API chậm hoặc cơ sở dữ liệu phía sau tăng tải, người vận hành thường hỏi: **Redis đang cache hiệu quả không? Key mất vì hết hạn bình thường hay vì thiếu RAM? Có bao nhiêu cache miss thực sự xảy ra trong năm phút vừa qua?** Những câu hỏi này không thể trả lời chính xác bằng cách nhìn mỗi số key hiện tại hoặc một chỉ số `used_memory`.

Redis cung cấp bốn counter rất quan trọng qua `INFO stats`: **`keyspace_hits`, `keyspace_misses`, `expired_keys` và `evicted_keys`**. Hai counter đầu giúp quan sát số lần Redis tìm thấy/không tìm thấy key trong các đường tra cứu mà server thống kê; hai counter sau nói về **nguyên nhân loại bỏ key**: hết thời hạn TTL hoặc bị thu hồi để đáp ứng quản lý bộ nhớ. Khi đọc đúng, chúng giúp phát hiện cache miss storm, TTL thiết kế chưa phù hợp, lỗi cache-aside hoặc áp lực `maxmemory`.

Đây là bài thuộc chương **Quan sát vận hành** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên hệ với String, Hash, Set, Sorted Set, Streams, TTL, thiết kế cache, replication, Redis Cluster và Java client. Bài hướng dẫn cách đo, tính rate theo cửa sổ, đặt cảnh báo, phân biệt thống kê Redis với tỷ lệ cache hit thật của ứng dụng, và diễn tập bằng Docker trong môi trường cô lập.

**Điểm cốt lõi:** một counter tích lũy **không phải** tỷ lệ trong giây hiện tại; `expired_keys` **không phải** `evicted_keys`; và Redis `keyspace_hits` **không đồng nghĩa** tỷ lệ request HTTP được phục vụ hoàn toàn từ cache.

## 1. Bốn counter trả lời bốn câu hỏi khác nhau

Lệnh đầu tiên để đọc:

```redis
INFO stats
```

Trong output có thể thấy các dòng như sau:

```text
# Stats
keyspace_hits:120000
keyspace_misses:30000
expired_keys:1500
evicted_keys:140
```

Đây là **số liệu giả định** để giải thích, không phải kết quả đo trên instance thực.

| Counter | Bản chất | Trả lời câu hỏi | Không thể tự kết luận |
| --- | --- | --- | --- |
| `keyspace_hits` | Bộ đếm tích lũy những lần tra cứu key được server ghi nhận là tìm thấy | Các đường lookup được tính đã tìm thấy key bao nhiêu lần? | Bao nhiêu HTTP request được cache phục vụ |
| `keyspace_misses` | Bộ đếm tích lũy những lần tra cứu key được ghi nhận là không tìm thấy | Lookup nào bị thiếu key, dữ liệu đã hết hạn hoặc chưa được đưa vào cache? | Có bao nhiêu truy vấn SQL thật |
| `expired_keys` | Tổng key Redis đã loại bỏ do cơ chế hết hạn | Có bao nhiêu key bị xóa vì TTL từ lúc khởi động/đặt lại thống kê? | Bao nhiêu key đang có TTL hoặc sẽ hết hạn |
| `evicted_keys` | Tổng key bị chính sách quản lý bộ nhớ của Redis thu hồi | Có xảy ra eviction khi áp lực bộ nhớ không? | Bao nhiêu key đã hết TTL, bao nhiêu byte RAM được giải phóng |

**Một điểm quan trọng:** các counter thường **tích lũy từ khi Redis process khởi động hoặc thống kê được reset**. Giá trị `keyspace_hits:120000` không có nghĩa Redis đang đạt **120.000 hit/giây**. Muốn biết tốc độ và hit rate gần đây phải **lấy chênh lệch giữa hai mốc thời gian**.

## 2. Hit và miss của Redis không giống cache hit ở ứng dụng

Giả sử:

```redis
SET edu:course:42:title "Redis Fundamentals"
GET edu:course:42:title
GET edu:course:404:title
```

`GET` đầu thường trả giá trị; `GET` thứ hai trả `nil` vì key không tồn tại. Những tra cứu như vậy tác động đến số hit/miss mà Redis thống kê. Tuy nhiên **không phải mọi Redis command tương ứng đúng một lookup**:

- Một `MGET` có thể tra cứu nhiều key trong cùng một lệnh.
- `EXISTS` với nhiều key, Lua/Functions hoặc các cấu trúc dữ liệu khác có những đường truy cập riêng.
- Một HTTP request có thể gọi nhiều Redis command, hoặc không gọi Redis lần nào vì L1 cache của Java đã phục vụ.
- Một lần key lookup thành công không đảm bảo dữ liệu có **phiên bản mới nhất** hoặc đúng semantics nghiệp vụ.
- Lookup không tìm thấy key có thể là **hành vi dự kiến**, ví dụ tìm ID chưa từng tồn tại, không nhất thiết là sự cố.

### Hai sơ đồ cache khác nhau

```mermaid
flowchart TD
    A["HTTP request"] --> B{"L1 cache trong JVM?"}
    B -->|"HIT"| C["Trả response"]
    B -->|"MISS"| D{"Redis GET"}
    D -->|"HIT"| E["Đưa vào L1, trả response"]
    D -->|"MISS"| F["Database / source of truth"]
    F --> G["Populate Redis và L1 theo policy"]
    G --> C
    E --> C
```

Redis **không thấy những request dừng ở L1**. Vì vậy:

| Thước đo | Nguồn | Mẫu số thích hợp |
| --- | --- | --- |
| **Redis keyspace hit rate** | `INFO stats` | Số keyspace hit + miss được Redis ghi nhận |
| **L1 cache hit rate** | Caffeine/Java client | Số lookup L1 |
| **L2 Redis cache hit rate từ ứng dụng** | Instrument ở cache-aside layer | Số request đã tới tầng Redis theo logic cache |
| **End-to-end cache effectiveness** | App metrics và database metrics | Tổng request có thể cache / số lần phải xuống nguồn |

Tuyệt đối không kết luận “HTTP cache hit rate 95%” chỉ vì Redis báo keyspace hit rate 95%.

## 3. Tính hit rate và miss rate bằng chênh lệch counter

Trong một khoảng quan sát mà Redis chưa restart hoặc reset thống kê:

\[
\Delta H = H_{t_1}-H_{t_0},\qquad
\Delta M = M_{t_1}-M_{t_0}
\]

\[
\mathrm{HitRate} = \frac{\Delta H}{\Delta H+\Delta M}\times100\%,\qquad
\mathrm{MissRate} = \frac{\Delta M}{\Delta H+\Delta M}\times100\%.
\]

Khi `\Delta H+\Delta M=0`, **không có lookup nào được tính trong cửa sổ**: hit rate phải được đánh dấu **N/A/undefined**, không phải tự ép bằng 0% hay 100%.

### Ví dụ tính trong cửa sổ 60 giây

| Counter | Lúc 10:00 | Lúc 10:01 | Chênh lệch |
| --- | ---: | ---: | ---: |
| `keyspace_hits` | 120.000 | 123.600 | **3.600** |
| `keyspace_misses` | 30.000 | 30.400 | **400** |
| `expired_keys` | 1.500 | 1.550 | **50** |
| `evicted_keys` | 140 | 158 | **18** |

Tính:

\[
\mathrm{HitRate}=\frac{3600}{3600+400}=90\%,\qquad
\mathrm{MissRate}=10\%.
\]

Tốc độ:

\[
\begin{aligned}
\mathrm{Hit/s} &= 3600/60=60\\
\mathrm{Miss/s} &= 400/60\approx6{,}67\\
\mathrm{Expired/s} &= 50/60\approx0{,}83\\
\mathrm{Evicted/s} &= 18/60=0{,}30.
\end{aligned}
\]

**Cách đọc đúng:** 90% là **tỷ lệ hit trong 60 giây ấy**, không phải số liệu suốt đời Redis, và không tự nói 10% miss gây đúng 400 lần SQL query.

### Chênh lệch trước/sau deploy hữu ích hơn số tích lũy

```text
Trước deploy: hit rate 96%, miss/s 8, DB qps ổn định
Sau deploy : hit rate 71%, miss/s 150, DB qps tăng
```

Chênh lệch này gợi ý cache key format, TTL, warm-up, phân phối workload hoặc invalidation đã thay đổi. Nhưng để xác định nguyên nhân, cần xem **API nào, node nào, key pattern nào**, không kết luận mọi miss đều do lỗi cache.

## 4. Tại sao không dùng trực tiếp tỷ số counter tích lũy?

Nếu Redis đã hoạt động 30 ngày, tổng hits và misses có thể chứa quá nhiều lịch sử. Thay đổi đột ngột trong 5 phút sẽ bị làm mờ:

```text
30 ngày đầu: hits 9.900.000, misses 100.000 -> 99% lifetime
5 phút sau: hits 100, misses 900             -> 10% gần đây
```

Khi ghép tổng cả đời, tỷ lệ vẫn gần 99%, che mất việc **cache gần như không còn hữu ích trong 5 phút vừa qua**. Vì vậy dashboard nên vẽ:

- Hit/s và miss/s theo cửa sổ 1–5 phút.
- Hit rate/miss rate theo cửa sổ 5–15 phút.
- Tỷ lệ request từ Java phải xuống database.
- Phân đoạn theo shard, service, môi trường và thời gian deploy.

### Counter reset/restart

Redis restart, failover, `CONFIG RESETSTAT` hoặc thay đổi node mà exporter đang scrape có thể khiến counter **giảm**. Khi đó phép trừ đơn giản tạo chênh lệch âm, vốn không mang nghĩa “miss âm”.

**Nguyên tắc:** nhận diện reset và bắt đầu cửa sổ mới; trong hệ thống Prometheus, hàm kiểu `rate()` cho counter xử lý những lần reset được quan sát theo nguyên tắc của Prometheus. Đừng áp dụng `max(t1-t0, 0)` trên mọi dữ liệu rồi khẳng định đã đo chính xác qua restart: nó có thể che phần hoạt động trước/sau reset.

Một nhãn node hay pod **không đủ** nếu IP/endpoint được tái sử dụng cho tiến trình mới. Gắn thêm thông tin process uptime, role và identity khi có thể.

## 5. expired_keys: key bị xóa vì hết thời hạn

Redis hỗ trợ TTL trên key:

```redis
SET lab:obs:otp:123 "temporary" EX 30
TTL lab:obs:otp:123
PTTL lab:obs:otp:123
```

Sau thời điểm hết hạn, key không còn hợp lệ. Redis có thể loại bỏ key theo **lazy expiration** khi truy cập hoặc bằng **active expiration** trong những chu kỳ kiểm tra. `expired_keys` tăng khi server thực hiện xóa key do cơ chế hết hạn, **không nhất thiết ngay đúng thời điểm đồng hồ vừa chạm TTL 0**.

| Lệnh/trường | Ý nghĩa |
| --- | --- |
| `EXPIRE key seconds` | Đặt thời hạn tương đối theo giây |
| `PEXPIRE key ms` | Đặt thời hạn theo mili giây |
| `SET key value EX seconds` | Tạo/ghi key kèm TTL |
| `TTL key` | TTL còn lại theo giây |
| `PTTL key` | TTL còn lại theo mili giây |
| `PERSIST key` | Xóa thời hạn của key đang có |
| `INFO keyspace` | Số key và số key có expiry theo database |
| `INFO stats` `expired_keys` | Tổng số key thực sự bị expire/loại bỏ qua cơ chế hết hạn |

### TTL có ba trường hợp đặc biệt

```redis
TTL lab:obs:otp:123
```

- Trả `-2`: key không tồn tại (có thể chưa từng có hoặc đã biến mất).
- Trả `-1`: key có tồn tại nhưng **không có expiration**.
- Trả số không âm: thời gian còn lại theo giây (có độ làm tròn/độ hạt của phép đo).

**Không suy từ `expired_keys` rằng có từng ấy key được cấu hình TTL hôm nay.** Đây là số lần loại bỏ do hết hạn được đếm từ trước, còn `INFO keyspace` cho biết trạng thái key tại thời điểm đo.

## 6. Lazy expiration và active expiration

Redis không cần lập một timer hệ điều hành độc lập cho mọi key có TTL. Nó phối hợp hai đường chính:

**Lazy expiration:** khi một lệnh truy cập key đã quá hạn, Redis kiểm tra thời hạn và loại bỏ key thay vì trả dữ liệu cũ như còn hợp lệ.

**Active expiration:** Redis định kỳ lấy mẫu/duyệt tập key có expiry và loại bỏ những key đã hết hạn kể cả khi chúng không được truy cập ngay.

```mermaid
flowchart TD
    A["Key có TTL"] --> B{"Đã tới deadline?"}
    B -->|"Chưa"| C["Vẫn có hiệu lực"]
    B -->|"Rồi"| D{"Có request đọc key?"}
    D -->|"Có"| E["Lazy expire, key không còn hợp lệ"]
    D -->|"Không"| F["Active expire phát hiện trong chu kỳ"]
    E --> G["Đếm expired_keys khi loại bỏ"]
    F --> G
```

### Điều gì khiến counter tăng chậm?

- Chưa có key nào thực sự đến hạn.
- Key đã bị `DEL`, `UNLINK` hoặc overwrite làm bỏ TTL trước deadline.
- Active expiration chưa xử lý hết những key đã đến hạn.
- Redis vừa restart và thống kê được bắt đầu lại.
- Bạn đang đọc counter trên **node khác** với node chứa key.

**Lưu ý đối với replication:** cơ chế hết hạn trên primary và replica có vai trò riêng để bảo toàn tính nhất quán của replication; không nên cộng `expired_keys` từ primary và replica rồi gọi là số key nghiệp vụ duy nhất đã hết hạn trên toàn hệ thống.

### Số key có expiry chưa phải expired_keys

```redis
INFO keyspace
```

Ví dụ:

```text
# Keyspace
db0:keys=100000,expires=75000,avg_ttl=420000
```

`keys` là số key hiện có trong database tương ứng, `expires` là số key hiện có gắn thời hạn, `avg_ttl` là thông tin TTL trung bình theo cách Redis thống kê (thường biểu diễn bằng mili giây), **không** phải số key sẽ expire trong một giây. Output có thể khác theo Redis version và dataset.

## 7. Evicted keys: key bị thu hồi vì áp lực bộ nhớ

**Eviction** xảy ra khi Redis cần quản lý memory theo `maxmemory` và `maxmemory-policy`, có thể loại bỏ một số key **trước khi TTL của chúng kết thúc**, hoặc cả những key không có TTL nếu chính sách cho phép.

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
```

Một số chính sách:

| Chính sách | Key ứng viên | Ngữ nghĩa |
| --- | --- | --- |
| `noeviction` | Không tự chọn key để evict | Những lệnh ghi cần thêm memory có thể báo OOM |
| `allkeys-lru` | Mọi key | Ước lượng least recently used |
| `allkeys-lfu` | Mọi key | Ước lượng least frequently used |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên |
| `volatile-lru` | Chỉ key có TTL | Ưu tiên LRU trong tập TTL |
| `volatile-lfu` | Chỉ key có TTL | Ưu tiên LFU trong tập TTL |
| `volatile-ttl` | Chỉ key có TTL | Ưu tiên key có thời hạn gần nhất |
| `volatile-random` | Chỉ key có TTL | Chọn ngẫu nhiên trong tập TTL |

`evicted_keys` cho biết **số key đã bị loại theo cơ chế eviction**; nó **không** cho biết số byte giải phóng, cũng không phải count những key bị xóa bằng `DEL`.

### Nguy cơ nghiệp vụ của eviction

Nếu Redis chỉ lưu cache có thể tái tạo từ PostgreSQL, mất key do eviction gây cache miss và thêm tải nguồn phía sau. Nhưng nếu Redis đang lưu **session quan trọng, lock, quyền truy cập, counter nghiệp vụ hoặc Stream event chưa xử lý**, tự động thu hồi có thể làm mất trạng thái hoặc vi phạm hợp đồng ứng dụng.

**Đừng chuyển `maxmemory-policy` sang `allkeys-lru` trên production chỉ để tránh lỗi OOM** khi Redis đang chứa dữ liệu không được phép mất. Khi những lớp dữ liệu có yêu cầu khác nhau, nên cân nhắc **tách instance/cache cluster và stateful Redis**.

## 8. Expired, evicted, deleted và overwritten khác nhau

| Tình huống | Có thể tăng `expired_keys`? | Có thể tăng `evicted_keys`? | Ví dụ |
| --- | --- | --- | --- |
| Key quá hạn và Redis loại bỏ theo expiration | **Có** | Không theo lý do eviction | `SET k v EX 1` rồi hết hạn |
| Redis thu hồi key vì maxmemory policy | Không theo lý do hết TTL | **Có** | `allkeys-lru` khi vượt budget |
| Ứng dụng `DEL k` | Không phải expiration | Không phải eviction | Xóa chủ động |
| Ứng dụng `UNLINK k` | Không phải expiration | Không phải eviction | Xóa bất đồng bộ bộ nhớ |
| `SET k newValue` thay thế giá trị | Không tự xem là expire | Không tự xem là evict | Overwrite và có thể đổi TTL |
| Lệnh `PERSIST k` bỏ TTL | Không | Không | Key vẫn tồn tại |
| `FLUSHDB`/`FLUSHALL` | Xóa key trực tiếp, không phải cơ chế expire/evict | Không theo nghĩa eviction | Hành động quản trị nguy hiểm |

**Một key có thể bị evict trước khi TTL hết hạn**. Khi đó không được đếm thêm một lần “expired” tương lai chỉ vì nó từng có TTL. Tương tự, một cache key được xóa bởi luồng invalidation của ứng dụng không phải bằng chứng Redis thiếu RAM.

### Eviction khác với eviction của client

Ở một số phiên bản Redis mới có thể thấy metric liên quan **client eviction** khi giới hạn bộ nhớ client; đó là một cơ chế khác với **key eviction**. Khi xây dashboard, phân biệt tên trường và version, không gộp số client bị ngắt vào `evicted_keys`.

## 9. Hai counter tăng cùng lúc có phải cùng nguyên nhân?

Một instance có TTL ngắn và `maxmemory` chặt có thể có **cả `expired_keys` và `evicted_keys` tăng**:

```text
09:00  Cache keys được nạp, TTL 10 phút
09:05  Đột biến truy cập + nhiều key mới -> maxmemory pressure
09:06  Một phần key bị evict trước khi hết TTL
09:10  Các key còn lại tới deadline, bị expire
```

Đây là **hai nhóm key/hai nguyên nhân loại bỏ**, không phải Redis “xóa một key hai lần vì vừa expire vừa evict”. Phải phân tách nguyên nhân bằng chính sách TTL, lượng key mới, `used_memory`, `maxmemory` và diễn biến lưu lượng.

### Ma trận diễn giải

| Hit rate | Expired/s | Evicted/s | Giả thuyết ban đầu |
| --- | --- | --- | --- |
| Cao | Bình thường | Gần 0 | Cache có thể hoạt động tốt; vẫn kiểm tra độ mới dữ liệu |
| Giảm | Tăng mạnh | Gần 0 | TTL quá ngắn, nhiều key hết hạn cùng lúc, workload thay đổi |
| Giảm | Thấp | Tăng mạnh | Memory pressure, policy eviction, keyspace churn |
| Giảm | Thấp | Gần 0 | Cold start, sai key, request ID không tồn tại, invalidation, noeviction/OOM |
| Cao | Tăng mạnh | Tăng mạnh | Cache vẫn nhiều hit nhưng churn cao; cần đo downstream và RAM |
| Cao | Gần 0 | Gần 0 | Có thể cache ổn định **hoặc** TTL bị bỏ quên trên dữ liệu cần expire |

Đây chỉ là **hướng điều tra**, không phải quy tắc tự động xác định nguyên nhân từ bốn số. Hai tỷ lệ giống nhau có thể thuộc hai workload hoàn toàn khác.

## 10. Hit rate cao nhưng hiệu năng vẫn có thể tệ

Giả sử hit rate Redis đạt 99% nhưng một API vẫn mất 300 ms:

```text
Request GET -> Redis HIT
                 |
                 +--> Value JSON 10 MiB
                 +--> Network transfer lớn
                 +--> Java deserialization / GC
                 +--> Response HTTP lớn
```

Hoặc:

```text
Redis hit rate = 99%
100.000 Redis lookups/s
=> khoảng 1.000 misses/s
=> nếu mỗi miss tạo SQL query đắt, PostgreSQL vẫn có thể quá tải.
```

**Một tỷ lệ đẹp không cho biết tuyệt đối số miss.** Luôn đo đồng thời:

- `keyspace_hits/s` và `keyspace_misses/s` tuyệt đối.
- Latency p50/p95/p99 và timeouts của Redis/client.
- Bytes in/out, kích thước payload, command mix (`INFO commandstats`).
- Java pool wait, L1 cache hit/miss, deserialization.
- Database QPS, CPU, số truy vấn nặng, concurrency.
- Eviction/expiration rates, tình trạng keyspace và memory.

Nếu Redis cache trả dữ liệu cũ, hit rate càng cao **càng có thể che lỗi consistency**. Cache effectiveness luôn phải đi cùng **freshness và correctness**, không tối ưu số hit một cách tách biệt.

## 11. Hit rate thấp chưa chắc là lỗi

Có những workload mà miss là bình thường:

- API tra cứu mã khóa học không tồn tại, thường trả 404.
- Hệ thống ingest sự kiện mới, mỗi event ID được kiểm tra lần đầu.
- Cache vừa startup, chưa warm-up.
- Key đặt TTL rất ngắn vì dữ liệu nhạy cảm với freshness.
- Workload chủ yếu là ghi `SET`/`XADD`, không có nhiều key lookup thuộc tập mà Redis thống kê.
- Một số request bị chặn từ cache L1 nên chỉ những trường hợp khó mới tới Redis L2.

Ví dụ L1 có hit rate 95% nhưng Redis L2 chỉ phục vụ 5% tổng request, trong đó nhiều key chưa có. **Redis keyspace hit rate thấp không tự chứng minh caching end-to-end thất bại**.

### Cách đánh giá đúng

Đặt chỉ tiêu theo **loại dữ liệu và API**:

| Nhóm | Hit/miss có nghĩa gì? | Điều cần so với số liệu |
| --- | --- | --- |
| Catalog cache dài hạn | Kỳ vọng nhiều hit sau warm-up | DB fallback, TTL, version |
| Session store | Miss có thể báo session hết hạn/chưa có | Tỷ lệ logout, auth errors, SLA |
| Negative lookup | Miss trên Redis có thể được cải thiện bằng cache “không có” | Abuse prevention, TTL ngắn, correctness |
| Counter write-heavy | Hit/miss có thể không đại diện throughput chính | INCR QPS, p99, replication |
| Queue/Stream | Hit rate không phải SLI chính | Stream lag, PEL, throughput, failures |

Không áp một ngưỡng 95% cho mọi Redis instance nếu chúng đang phục vụ những trách nhiệm khác nhau.

## 12. Cache-aside: nối Redis misses với database load

Một chiến lược cache-aside thường có luồng:

```mermaid
flowchart TD
    A["Java GET cache key"] --> B{"Redis có key?"}
    B -->|"HIT"| C["Deserialize / trả kết quả"]
    B -->|"MISS"| D["Đọc PostgreSQL"]
    D --> E{"Có dữ liệu?"}
    E -->|"Có"| F["SET EX cache key, trả dữ liệu"]
    E -->|"Không"| G["404 / negative cache có kiểm soát"]
```

Một Redis keyspace miss có thể **không** sinh một SQL query vì:

1. Java gộp request theo single-flight.
2. Backend có tầng cache khác hoặc request bị chặn trước khi gọi DB.
3. Một miss dẫn tới nhiều SQL query, không phải một.
4. Negative cache lưu trạng thái “không có” được xử lý riêng.
5. HTTP request gọi nhiều key, có hit và miss lẫn nhau.

**Instrument ở tầng cache-aside** là cách xác định “Redis miss dẫn đến DB load bao nhiêu”. Dashboard chỉ có bốn Redis counter không thể suy ra chính xác tỷ lệ SQL fallback.

### Cache stampede

Khi một key cực nóng hết TTL, hàng nghìn Java request có thể đồng thời miss:

```text
TTL key hot hết hạn
    -> nhiều request Redis MISS cùng lúc
    -> nhiều request đọc cùng một hàng PostgreSQL
    -> pool DB cạn / latency tăng
```

Giảm nguy cơ bằng:

- **Single-flight/request coalescing** trong cùng JVM hoặc cơ chế phối hợp thích hợp.
- **TTL jitter** để những key độc lập không cùng hết hạn tại một thời điểm.
- **Pre-warm** những key cực nóng với rate limit.
- **Stale-while-revalidate** khi nghiệp vụ cho phép trả dữ liệu cũ ngắn hạn.
- **Negative caching** với TTL ngắn cho key không tồn tại, thận trọng với quyền truy cập và thay đổi nguồn dữ liệu.
- Backpressure/circuit breaker khi DB đang quá tải.

**Không kéo TTL dài vô hạn chỉ để tăng hit rate** nếu dữ liệu phải được cập nhật kịp thời.

## 13. TTL jitter: tăng hit rate không phải mục tiêu duy nhất

Giả sử 50.000 key được populate trong cùng một batch, mỗi key có TTL đúng 600 giây. Sau 10 phút, nhiều key hết hạn đồng loạt, dẫn tới miss spike.

Có thể đặt TTL có jitter:

```text
TTL nominal = 600 s
TTL thực tế = 540..660 s, chọn theo key/bản triển khai phù hợp
```

Nếu nghiệp vụ quy định TTL **tối đa 600 giây**, không được tăng lên 660 giây; phải dùng một khoảng không vượt giới hạn (ví dụ 540..600 giây). Jitter chỉ hợp lệ khi không vi phạm **freshness/SLA/security**.

```java
import java.util.concurrent.ThreadLocalRandom;

public class CacheTtlPolicy {
    // TTL thực tế nằm trong [540, 600] giây.
    public static long ttlSeconds() {
        return ThreadLocalRandom.current().nextLong(540, 601);
    }
}
```

Ví dụ Java trên chỉ sinh TTL, **không áp dụng cho session/token nhạy cảm khi thời hạn nghiệp vụ cố định**, và không thay thế invalidation. Trước khi triển khai, xác minh tầng cache/driver thực sự ghi key kèm TTL mong muốn.

## 14. Eviction rate và bộ nhớ: tại sao cần nhìn nhiều số hơn?

`evicted_keys/s` tăng là tín hiệu quan trọng nhưng không đủ để kết luận vấn đề:

```redis
INFO memory
INFO stats
INFO keyspace
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Một số trường liên quan:

| Trường | Câu hỏi |
| --- | --- |
| `used_memory` | Redis allocator đang quản lý bao nhiêu byte? |
| `used_memory_rss` | RSS resident của process gần mức nào? |
| `maxmemory` | Ngưỡng điều khiển eviction hiện là gì? |
| `maxmemory_policy` | Những key nào có thể bị thu hồi? |
| `mem_not_counted_for_evict` | Những phần buffer nào được loại khỏi phép tính eviction? |
| `evicted_keys` | Key eviction tích lũy bao nhiêu? |
| `evicted_clients` (nếu có) | Cơ chế thu hồi client/buffer khác key eviction ra sao? |
| `expired_keys` | Expiration có chiếm phần lớn churn không? |
| `INFO keyspace` | Có bao nhiêu key hiện tại, bao nhiêu key có TTL? |

**`maxmemory` không phải mức trần RSS tuyệt đối**. Redis còn có buffers, allocator fragmentation, replication, AOF/RDB fork copy-on-write (COW) và memory của container/OS. Một Redis có ít eviction vẫn có thể bị OOMKilled nếu budget host/cgroup không đủ.

### Trường hợp noeviction

Khi `maxmemory-policy noeviction` và bộ nhớ chịu quản lý vượt ngưỡng, `evicted_keys` thường không tăng vì Redis **không chọn key để evict**. Thay vào đó, những lệnh cần cấp phát thêm bộ nhớ có thể trả lỗi OOM. Vì thế:

> `evicted_keys/s = 0` không đủ để khẳng định “Redis không bị áp lực RAM”.

Cần đồng thời theo dõi **write errors, application exceptions, memory headroom, replication buffers, cgroup usage và latency**.

## 15. Theo dõi expired_keys để chẩn đoán TTL và tăng trưởng

Nếu `expired_keys/s` tăng mạnh, có thể xảy ra:

1. Một batch key có TTL gần giống nhau vừa hết hạn.
2. Lượng key tạo mới có TTL tăng theo traffic.
3. TTL được cấu hình ngắn hơn dự kiến sau deploy.
4. Redis đang xử lý các key đã đến deadline trong active expiration cycle.
5. Một ứng dụng đổi prefix/format key và khiến nhiều key cũ hết hạn tự nhiên.

Không phải trường hợp nào cũng xấu. Một hệ thống cache dùng TTL chủ động có thể tạo **rất nhiều `expired_keys` mỗi ngày** và vẫn hoạt động tốt. Vấn đề là **mức miss tăng, database load, CPU cho expiration và yêu cầu freshness**.

Một số phiên bản Redis cung cấp thêm trường như `expired_stale_perc`, `expired_time_cap_reached_count` hoặc `expire_cycle_cpu_milliseconds`. Chúng hữu ích để nghiên cứu active expire effort khi có hiện tượng nhiều key hết hạn; **không mặc định mọi trường có trên mọi phiên bản**, và không thay đổi `active-expire-effort` trên production chỉ từ một cảnh báo đơn lẻ.

### Một cách kiểm tra vòng đời cache key

```redis
SET lab:obs:course:42 "Redis" EX 120
TTL lab:obs:course:42
PERSIST lab:obs:course:42
TTL lab:obs:course:42
EXPIRE lab:obs:course:42 60
TTL lab:obs:course:42
```

Nếu `PERSIST` thành công, key tồn tại nhưng không còn TTL, lúc đó `TTL` trả `-1`. Sau `EXPIRE`, TTL trở lại dương nếu key còn tồn tại. **Đừng áp dụng PERSIST cho cache/session production khi không có chủ đích**, vì làm key tồn tại lâu hơn thiết kế.

## 16. Đo định kỳ: bản đồ nguồn số liệu và nhãn

Một hệ thống quan sát vận hành nên lấy:

| Nguồn | Các số liệu | Nhãn cần giữ |
| --- | --- | --- |
| `INFO stats` | hits, misses, expired, evicted, ops/s | Environment, node, role, thời điểm |
| `INFO memory` | used_memory, RSS, maxmemory, buffers | Node/shard, host/container |
| `INFO keyspace` | keys, expires, avg_ttl từng DB | DB, node |
| `INFO replication` | Primary/replica, offset, link | Role, primary, shard |
| Java cache layer | L1 hits/misses, L2 lookup, DB fallback | Service, API, cache name |
| Java Redis client | RTT, timeout, pool wait, retry | Command, endpoint, outcome |
| PostgreSQL/nguồn | Query rate, p99, connection usage | Service, DB, query family |

**Không lưu nhãn mỗi Redis key dưới dạng time series thông thường.** Hàng triệu user/key sẽ làm metric cardinality tăng quá lớn, ảnh hưởng chính hệ thống giám sát. Theo dõi **key template**, cache name hoặc tenant cohort, rồi dùng sampling có kiểm soát khi điều tra hot key cụ thể.

### Scrape interval và cửa sổ tính tỷ lệ

Ví dụ scrape mỗi **15 giây** và tính tỷ lệ trong cửa sổ **5 phút**. Một cửa sổ quá ngắn sẽ dao động mạnh khi lưu lượng thấp; quá dài che spike. Chọn theo traffic và SLO, không mặc định “5 phút luôn tốt nhất”.

Nếu `INFO` từ một node bị lỗi thu thập, giá trị phải là **missing/unknown**, không phải tự đưa hits/misses/expired/evicted về 0.

## 17. Prometheus/Grafana: công thức trước, tên metric sau

Những Redis exporter khác nhau có thể đặt tên metric khác nhau. Ví dụ **chỉ là tên minh họa**:

```text
redis_keyspace_hits_total
redis_keyspace_misses_total
redis_expired_keys_total
redis_evicted_keys_total
```

Đừng copy nguyên dashboard/PromQL nếu exporter thực tế xuất tên khác, thêm prefix khác hoặc đo từ replica thay vì primary. Cần xem đúng tên và labels do exporter đang sử dụng.

### Minh họa biểu thức PromQL

Giả sử các tên trên có thật trong môi trường đang triển khai:

```promql
sum(rate(redis_keyspace_hits_total{role="primary"}[5m]))
```

```promql
sum(rate(redis_keyspace_misses_total{role="primary"}[5m]))
```

Hit rate trong 5 phút có thể viết:

```promql
sum(rate(redis_keyspace_hits_total{role="primary"}[5m]))
/
(
  sum(rate(redis_keyspace_hits_total{role="primary"}[5m]))
  +
  sum(rate(redis_keyspace_misses_total{role="primary"}[5m]))
)
```

Nếu mẫu số không có lookup, kết quả có thể không được định nghĩa; dashboard nên hiển thị **N/A** thay vì lặng lẽ cho 100%. Với hệ thống multi-shard, giữ những nhãn shard/cluster cần thiết, **không gộp staging với production**.

Tốc độ expiration/eviction:

```promql
sum(rate(redis_expired_keys_total{role="primary"}[5m]))
```

```promql
sum(rate(redis_evicted_keys_total{role="primary"}[5m]))
```

**Vì sao dùng rate?** Counter tăng dần theo thời gian, đôi khi reset khi restart. `rate` tính tốc độ trung bình trong cửa sổ, xử lý reset được Prometheus nhìn thấy theo semantics của nó. Nếu bạn tự xây collector chỉ có hai điểm mà ở giữa đã restart nhiều lần, không đủ bằng chứng để dựng lại mọi event bị reset.

### Tổng hợp đúng khi nhiều node

Để lấy hit rate của **toàn bộ lưu lượng lookup đã đến các primary**, dùng **tổng hit rates dạng tốc độ** chia **tổng hits + misses dạng tốc độ** (weighted ratio). **Không** lấy trung bình số học các tỷ lệ phần trăm của từng primary nếu QPS rất khác nhau.

## 18. Redis Cluster và replica: tránh đếm trùng, nhầm node

Trong Redis Cluster, 16.384 hash slot được phân trên nhiều primary. Mỗi primary có counters `INFO stats` của node mình. Client có thể đọc từ replica nếu cấu hình phù hợp, khiến phân phối lookup/metrics khác khi chỉ xem primary.

```mermaid
flowchart LR
    C["Java Cluster client"] --> P1["Primary A: INFO stats"]
    C --> P2["Primary B: INFO stats"]
    C --> P3["Primary C: INFO stats"]
    P1 --> R1["Replica A"]
    P2 --> R2["Replica B"]
    P3 --> R3["Replica C"]
    C -.->|"Nếu cho phép đọc replica"| R2
```

Các sai lầm phổ biến:

- Chỉ lấy `INFO stats` của entry node rồi gọi là “Redis Cluster hit rate”.
- Cộng counter của primary và replica mà **không** xác định loại traffic được ghi nhận và mục tiêu phép đo.
- Lấy trung bình `(hit rate A + B + C)/3` dù primary A xử lý 100.000 lookups/s, B/C chỉ 100/s.
- Không gắn role trong metrics; sau failover, số liệu node mới bị nhập chung timeline cũ.
- Gắn nhãn bằng hostname cố định mà không theo dõi process restart hoặc slot ownership.

### Ví dụ weighted hit rate

| Primary | Hits/5 phút | Misses/5 phút | Hit rate riêng |
| --- | ---: | ---: | ---: |
| A | 90.000 | 10.000 | 90% |
| B | 9.900 | 100 | 99% |
| C | 100 | 0 | 100% |

Trung bình thô ba tỷ lệ ≈ **96,33%**, nhưng tổng:

\[
\mathrm{HitRate}_{cluster}
=\frac{90000+9900+100}{90000+10000+9900+100+100}
=\frac{100000}{110100}
\approx90{,}83\%.
\]

Trong ví dụ, node A có trọng số lớn nhất vì nhiều lookup; để biết Redis đang phục vụ gì trên replica, cần định nghĩa lại phạm vi tính và đưa các metrics tương ứng vào đúng nhóm.

### Replication không đồng nghĩa hai bộ counter thống kê giống nhau

Replica nhận thay đổi dữ liệu từ primary, nhưng `keyspace_hits`/`keyspace_misses` là chỉ số các đường tra cứu **của tiến trình Redis được đo**, không phải một cặp counter nghiệp vụ tự đồng bộ theo replication. Không yêu cầu số hits của primary và replica bằng nhau.

## 19. Java Jedis: lấy hai snapshot, tính delta và xử lý reset

Ví dụ Java dưới đây đọc `INFO stats` từ **một Redis endpoint cụ thể** và tính tỷ lệ theo hai mốc. Dùng Java 17+ và Jedis có API `info("stats")` tương ứng:

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;

public class RedisKeyspaceWindow {
    record Snapshot(long hits, long misses, long expired, long evicted) {}

    static Map<String, Long> parseInfo(String raw) {
        Map<String, Long> result = new HashMap<>();
        for (String line : raw.split("\\r?\\n")) {
            if (line.isBlank() || line.startsWith("#")) {
                continue;
            }
            int split = line.indexOf(':');
            if (split <= 0) continue;
            String key = line.substring(0, split);
            String value = line.substring(split + 1).trim();
            try {
                result.put(key, Long.parseLong(value));
            } catch (NumberFormatException ignored) {
                // Những field khác dạng số không được dùng trong bài.
            }
        }
        return result;
    }

    static Snapshot snapshot(Jedis jedis) {
        Map<String, Long> metrics = parseInfo(jedis.info("stats"));
        // Không tự gán missing field = 0 vì dễ làm sai delta.
        return new Snapshot(
            required(metrics, "keyspace_hits"),
            required(metrics, "keyspace_misses"),
            required(metrics, "expired_keys"),
            required(metrics, "evicted_keys"));
    }

    static long required(Map<String, Long> metrics, String key) {
        Long value = metrics.get(key);
        if (value == null) throw new IllegalStateException("Missing INFO: " + key);
        return value;
    }

    static void printWindow(Snapshot before, Snapshot after, double seconds) {
        long h = after.hits() - before.hits();
        long m = after.misses() - before.misses();
        long e = after.expired() - before.expired();
        long v = after.evicted() - before.evicted();

        if (h < 0 || m < 0 || e < 0 || v < 0) {
            System.out.println("Counter reset / node changed: window invalid");
            return;
        }
        long lookups = h + m;
        if (lookups == 0) {
            System.out.println("Hit rate: N/A (no observed lookup)");
        } else {
            System.out.printf("Hit rate: %.2f%%, miss rate: %.2f%%%n",
                100.0 * h / lookups, 100.0 * m / lookups);
        }
        System.out.printf("Miss/s: %.2f, expired/s: %.2f, evicted/s: %.2f%n",
            m / seconds, e / seconds, v / seconds);
    }

    public static void main(String[] args) throws InterruptedException {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            Snapshot before = snapshot(jedis);
            long start = System.nanoTime();
            Thread.sleep(5_000); // Đo cửa sổ ngắn để minh họa.
            Snapshot after = snapshot(jedis);
            double seconds = (System.nanoTime() - start) / 1_000_000_000.0;
            printWindow(before, after, seconds);
        }
    }
}
```

**Giới hạn của code mẫu:** đây là bài minh họa đọc **cùng một connection/node** trong khoảng 5 giây. Nó không xử lý mọi trường hợp node restart rồi tăng counter vượt mốc cũ giữa hai lần lấy mẫu; production nên dùng collector time-series có process identity, uptime và xử lý reset. Cấu hình auth, TLS, pool, timeout, Redis Cluster và thay đổi API Jedis phải phù hợp môi trường.

Không chạy `Thread.sleep` trên một thread request HTTP; ví dụ chỉ dành cho chương trình giám sát độc lập. Không đưa key/giá trị nhạy cảm vào metric/log.

## 20. Cảnh báo: dùng xu hướng và tác động, không ngưỡng phần trăm đơn độc

Một dashboard tốt nên có ít nhất bốn chuỗi thời gian và những thước đo đi kèm:

| Panel | Tín hiệu chính | Tại sao hữu ích |
| --- | --- | --- |
| Redis hit/miss rate | Hit%, miss%, hit/s, miss/s | Thấy thay đổi tỷ lệ và lượng truy vấn |
| TTL lifecycle | Expired/s, keys with expires, avg_ttl | Chẩn đoán TTL wave hoặc churn |
| Memory/eviction | Evicted/s, used_memory, maxmemory, RSS | Phân biệt thiếu RAM với TTL |
| App/downstream | Cache L1, DB fallback/s, p99, SQL QPS | Thấy tác động đến người dùng và nguồn dữ liệu |

Một số **điều kiện cảnh báo tham khảo**, phải hiệu chỉnh theo SLA:

- **Warning:** miss rate tăng liên tục so với baseline của cùng API/giờ, đồng thời miss/s cao.
- **Warning:** expired/s tăng đột ngột ngay trước spike DB reads; kiểm tra batch TTL.
- **Warning/Critical:** evicted/s tăng cùng cache misses, DB CPU và memory gần budget.
- **Critical:** Redis trả OOM/write failures dù evicted/s = 0, đặc biệt khi `noeviction`.
- **Critical:** p99 ứng dụng vượt SLO sau deploy, dù hit rate vẫn cao.
- **Warning:** collector không thu được số liệu, role/instance thay đổi nhưng dashboard đang gộp nhầm.

**Không dùng “hit rate dưới 90%” làm cảnh báo chung cho mọi cache**. Một Redis session store có logic miss bình thường khác hoàn toàn cache catalog; một workload vừa cold start cần warm-up trước khi so với steady-state.

### Tỷ lệ và lượng tuyệt đối nên đi đôi

```text
Hệ A: hit rate 50%, lookup tổng 2/s   -> miss 1/s
Hệ B: hit rate 99%, lookup tổng 1M/s  -> miss 10.000/s
```

Hệ B có hit rate cao hơn nhưng có thể tạo tải database nguy hiểm hơn nếu mỗi miss phải xuống DB. Tính cả cache fallback, coalescing và cost mỗi miss.

## 21. Runbook: điều tra hit rate giảm hoặc eviction tăng

Thứ tự điều tra ít rủi ro:

1. **Xác định phạm vi:** node/shard, service, thời gian, deploy, lượng traffic và thay đổi DNS/routing.
2. **Đọc counter:** `INFO stats` hai mốc, tính delta/rate, kiểm tra process reset.
3. **Đọc keyspace/TTL:** `INFO keyspace`, `TTL` key mẫu, xác định TTL có đúng cấu hình không.
4. **Kiểm tra memory:** `INFO memory`, `maxmemory-policy`, cgroup/RSS, replica buffers và fork/COW.
5. **Kiểm tra đường cache:** thay đổi key format, invalidation, source-of-truth, cache fill, negative caching.
6. **Phân tích workload:** hit/miss theo API/tenant, hot key, burst, request concurrency.
7. **So sánh backend:** DB QPS, p95/p99, connection pool, timeout và retry.
8. **Thay một yếu tố có kiểm soát:** TTL jitter, single-flight, cache prewarm, giảm payload hoặc tăng dung lượng đúng mức.
9. **Đo lại và xác minh:** hit/miss, expired/evicted, memory, p99 và correctness/freshness.

Các lệnh kiểm tra không làm thay đổi dữ liệu:

```redis
INFO stats
INFO keyspace
INFO memory
INFO replication
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
TTL lab:obs:course:42
```

**Không chạy `FLUSHALL`, thay eviction policy, tăng `maxmemory` vượt giới hạn container hoặc đổi TTL hàng loạt để “xử lý khẩn”** mà không có đánh giá dữ liệu và quyền thao tác. Những cách đó có thể biến một cache miss spike thành mất state hoặc OOM toàn hệ thống.

## 22. Lab Docker: quan sát hit/miss, expiration và eviction

Lab dùng **một container Redis riêng**, không publish port, tắt persistence chỉ trong lab. Các lệnh sau là hướng dẫn để tự chạy trong Docker với đủ tài nguyên, **không phải kết quả Redis đã được thực thi khi soạn bài**.

### Bước A — Khởi tạo instance có giới hạn bộ nhớ

Trong shell POSIX/Bash:

```bash
docker pull redis:7.4
docker run --name redis-observability-lab --rm -d \
  --memory 384m redis:7.4 redis-server \
  --maxmemory 16mb --maxmemory-policy allkeys-lru \
  --appendonly no --save ""

docker exec redis-observability-lab redis-cli PING
docker exec redis-observability-lab redis-cli CONFIG GET maxmemory
docker exec redis-observability-lab redis-cli CONFIG GET maxmemory-policy
```

`--memory 384m` giới hạn bộ nhớ container, `--maxmemory 16mb` đặt ngưỡng thấp hơn để quan sát eviction mà vẫn có headroom. **Đây chỉ là cấu hình demo**; Redis production cần memory sizing, auth/TLS và persistence phù hợp.

### Bước B — Đo hit và miss đơn giản

```bash
docker exec redis-observability-lab redis-cli INFO stats
docker exec redis-observability-lab redis-cli SET lab:obs:known "Redis"
docker exec redis-observability-lab redis-cli GET lab:obs:known
docker exec redis-observability-lab redis-cli GET lab:obs:missing
docker exec redis-observability-lab redis-cli GET lab:obs:known
docker exec redis-observability-lab redis-cli INFO stats
```

Kỳ vọng `GET lab:obs:known` trả `"Redis"` và `GET lab:obs:missing` trả `nil`. So sánh **delta keyspace_hits/misses** giữa hai lần `INFO stats`; trong lab chỉ có các lệnh mẫu, kết quả thường phản ánh hit/miss tương ứng, nhưng không gán cố định giá trị counter gốc vì chúng phụ thuộc vòng đời server.

### Bước C — Quan sát expired_keys qua TTL

```bash
docker exec redis-observability-lab redis-cli SET lab:obs:short "ttl" EX 2
docker exec redis-observability-lab redis-cli TTL lab:obs:short
sleep 3
docker exec redis-observability-lab redis-cli GET lab:obs:short
docker exec redis-observability-lab redis-cli TTL lab:obs:short
docker exec redis-observability-lab redis-cli INFO stats
```

Kỳ vọng sau khi hết hạn, `GET` trả `nil` và `TTL` trả `-2`. `expired_keys` có thể tăng vì active/lazy expiration. **Không suy rằng counter nhất định tăng đúng tại giây thứ hai**; thời điểm loại bỏ chịu ảnh hưởng chu kỳ expire và hoạt động của instance.

### Bước D — Cố ý tạo eviction có giới hạn, chỉ trong lab

Trong container lab, hạ `maxmemory` từ 16 MiB xuống **4 MiB**:

```bash
docker exec redis-observability-lab redis-cli CONFIG SET maxmemory 4mb
docker exec redis-observability-lab redis-cli INFO memory
docker exec redis-observability-lab redis-cli INFO stats
```

Chạy benchmark **có tổng số request hữu hạn** và payload 2 KiB:

```bash
docker exec redis-observability-lab redis-benchmark \
  -h 127.0.0.1 -p 6379 -t set \
  -n 10000 -r 20000 -d 2048 -c 2 -q
```

`redis-benchmark` dùng key riêng của công cụ (không chỉ namespace `lab:obs:`), nên **chỉ chạy trong container Redis lab tách biệt**. Nó có thể làm các key lab trước bị evict vì `allkeys-lru`; đây là tác động cố ý. **Không chạy bài benchmark này trên Redis shared/production**.

Sau đó:

```bash
docker exec redis-observability-lab redis-cli INFO stats
docker exec redis-observability-lab redis-cli INFO memory
docker exec redis-observability-lab redis-cli INFO keyspace
docker stats --no-stream redis-observability-lab
```

Vì số key ngẫu nhiên và overhead thực phụ thuộc môi trường, không cam kết `evicted_keys` bằng một số tuyệt đối. Khi dataset vượt `maxmemory` và Redis thực hiện eviction, counter có thể tăng. Nếu không tăng, kiểm tra key thực sự còn bao nhiêu, memory và policy trước khi thay tải; **không tạo vòng benchmark vô hạn**.

### Bước E — So sánh expiration với eviction

Quan sát lại:

```bash
docker exec redis-observability-lab redis-cli INFO stats
docker exec redis-observability-lab redis-cli CONFIG GET maxmemory-policy
docker exec redis-observability-lab redis-cli INFO keyspace
```

Ghi kết quả vào bảng:

| Mốc | Hits | Misses | Expired | Evicted | Ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline | Theo output | Theo output | Theo output | Theo output | Trước khi tạo key |
| Sau GET | Theo output | Theo output | Theo output | Theo output | Hit/miss mẫu |
| Sau TTL | Theo output | Theo output | Theo output | Theo output | Key hết hạn |
| Sau benchmark | Theo output | Theo output | Theo output | Theo output | Eviction do memory |

**Không dùng số trong ví dụ tính toán ở mục 3 làm kết quả thực của lab.** Bảng cần được điền từ chính output tại môi trường học.

### Bước F — Dọn lab an toàn

```bash
docker stop redis-observability-lab
```

Container dùng `--rm`, không gắn volume và không publish port; dừng container sẽ bỏ dữ liệu lab. **Chỉ dừng đúng container đã tạo**, không dùng `FLUSHALL`/`FLUSHDB` hay xóa instance dữ liệu khác.

## 23. Các tình huống phân tích dữ liệu thật

### Tình huống A — Hit rate giảm sau khi đổi key prefix

Trước deploy Java đọc `edu:v1:course:42`, sau deploy chuyển thành `edu:v2:course:42`; dữ liệu cũ vẫn nằm trong Redis và chưa hết TTL.

**Triệu chứng:** `keyspace_misses/s` tăng, `expired_keys/s` chưa tăng tương ứng, memory vẫn cao. **Giả thuyết:** cache key format đổi dẫn tới cold cache, không phải TTL hết hạn. Cách xử lý: backfill/warm-up có giới hạn, migration version và đo DB fallback.

### Tình huống B — Expired spike trùng đợt mở lớp

Một batch warm-up 100.000 key được ghi cùng giờ với TTL cố định 10 phút. Khi hết hạn, expired/s và miss/s tăng, nhiều request cùng đổ xuống database.

**Hướng xử lý:** xác minh TTL policy, dùng jitter không vi phạm freshness, single-flight/prewarm và giới hạn tải DB. Đừng tăng TTL vượt SLA chỉ vì muốn tăng hit rate.

### Tình huống C — Evicted spike, nhưng không có expired spike

Tải truy cập tăng, key mới được thêm liên tục, `used_memory` sát `maxmemory` với policy `allkeys-lru`. `evicted_keys` tăng mạnh và database load tăng.

**Hướng xử lý:** đo memory và key churn, xem capacity, giảm payload, phân loại key có thể mất, tăng headroom hợp lý; không áp chính sách cache eviction lên Streams/lock có trạng thái thiết yếu.

### Tình huống D — evicted_keys vẫn bằng 0 nhưng API ghi lỗi

Redis đang dùng `noeviction` và gần `maxmemory`. Java ghi session mới bị OOM; `evicted_keys` không tăng.

**Hướng xử lý:** điều tra write error, `maxmemory`, RAM/cgroup và nguồn tăng dataset; xử lý áp lực, quota/rate limit và yêu cầu dữ liệu. `evicted_keys=0` không có nghĩa mọi thứ khỏe.

### Tình huống E — Redis hit rate thấp nhưng API nhanh

Java Caffeine L1 hit rate đạt 98%, chỉ những request chưa cache mới tới Redis. Redis `keyspace_hit_rate` thấp, database QPS vẫn thấp và HTTP p99 đạt mục tiêu.

**Hướng xử lý:** coi Redis L2 metrics theo đúng mẫu số; dùng end-to-end cache effectiveness, không đánh giá thất bại dựa vào tỷ lệ L2 đơn lẻ.

### Tình huống F — Cluster hit rate có vẻ tốt nhưng một shard quá tải

Primary A phục vụ gần hết traffic, hit rate 85%; B/C ít request nhưng đạt 99%. Một dashboard lấy trung bình số học của ba tỷ lệ hiển thị gần 94% và che được lệch tải.

**Hướng xử lý:** tổng hợp **weighted theo số lookup** và xem per-primary QPS, p99, hot slot/key. Thêm primary không tự giải quyết một key nóng; cần cache/repartition phù hợp.

## 24. Troubleshooting và cách xác minh

| Quan sát | Giả thuyết | Kiểm tra tiếp |
| --- | --- | --- |
| Hit rate giảm, miss/s tăng | TTL đổi, key format đổi, cold start | Deploy, `TTL`, app key builder |
| Expired/s tăng | Batch TTL, active expire, nhiều key ngắn hạn | `INFO keyspace`, TTL sample |
| Evicted/s tăng | Memory pressure và eviction policy | `INFO memory`, `maxmemory-policy` |
| Evicted/s bằng 0, write OOM | `noeviction` hoặc không có candidate `volatile-*` | Config, Java exceptions, RAM |
| Expired/s bằng 0 dù có key TTL | Chưa tới deadline, chưa loại key, reset | TTL, counter lifecycle, node |
| High hit rate nhưng DB QPS vẫn cao | Nhiều miss tuyệt đối, nhiều cache keys/request | App fallback/s, total lookups |
| High hit rate nhưng dữ liệu cũ | TTL/invalidation sai | Version, L1 stale, time-to-refresh |
| Low Redis hit rate nhưng p99 vẫn tốt | L1 phục vụ đa số hoặc cache optional | App L1 metrics, DB QPS |
| Counter giảm đột ngột | Restart/RESETSTAT, failover, endpoint mới | Uptime, process ID, role |
| Tổng % trên Cluster bất thường | Average percentages thay vì weighted | Tổng hits/misses theo shard |
| Replica và primary counters khác nhau | Traffic lookup khác, role/failover | Node/source labels, read routing |
| Memory RSS cao nhưng eviction thấp | Buffers/COW/fragmentation hoặc noeviction | `INFO memory`, container memory |
| Miss tăng khi batch key hết TTL | Cache stampede | Single-flight, TTL jitter, DB pool |
| Exporter không trả expired metric | Tên metric/schema hoặc scrape lỗi | Exporter version, Redis `INFO stats` |
| Tỷ lệ ra 0/0 | Cửa sổ không có Redis keyspace lookups | Hiển thị N/A, kiểm tra traffic |

## 25. Checklist triển khai dashboard và cảnh báo

1. Đọc bốn counter từ `INFO stats`: `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys`.
2. Dùng **delta/rate trong cửa sổ**, không nhầm counter tích lũy với tốc độ.
3. Nếu không có lookup trong cửa sổ, hiển thị **hit rate = N/A**, không ép 100%.
4. Theo dõi **miss/s tuyệt đối** bên cạnh miss rate.
5. Phân biệt cache metrics của Java L1, Redis L2 và source-of-truth fallback.
6. Xem expiration cùng `TTL`, `INFO keyspace` và vòng đời cache key.
7. Xem eviction cùng `maxmemory`, `maxmemory-policy`, `used_memory`, RSS và errors.
8. Phân biệt `DEL`/`UNLINK`/overwrite với expire/evict.
9. Không áp dụng eviction lên dữ liệu thiết yếu mà chưa hiểu hậu quả mất key.
10. Xây alert theo **xu hướng + tác động tới p99/DB**, không chỉ threshold hit rate chung.
11. Khi sử dụng Redis Cluster, lấy dữ liệu theo **từng primary** và tính tỷ lệ tổng **có trọng số**.
12. Gắn node, role, shard, environment, process uptime; phát hiện restart/reset/failover.
13. Không bỏ qua replica reads nếu ứng dụng cố ý đọc replica; định nghĩa phạm vi tỷ lệ rõ ràng.
14. Tránh metric label theo từng key/user; sử dụng mẫu key/API/tenant cohort.
15. Kiểm thử load, TTL wave, eviction và OOM **trong lab riêng**, không tạo lỗi trên production.
16. Đo trước/sau thay đổi TTL/cache/prewarm với cùng workload và xác minh freshness.
17. Không coi một dashboard “màu xanh” là bằng chứng dữ liệu an toàn; RPO/RTO, backup và replication phải được giám sát riêng.

## 26. Câu hỏi tự kiểm tra

1. `keyspace_hits` và `keyspace_misses` đo điều gì? Chúng có tương đương số HTTP request không?
2. Vì sao không được lấy `keyspace_hits / (hits + misses)` suốt đời để phát hiện sự cố trong 5 phút gần đây?
3. Từ 3.600 hit và 400 miss trong 60 giây, tính hit rate, miss rate và miss/s.
4. Khi cả hit và miss delta đều bằng 0, nên hiển thị hit rate bao nhiêu?
5. Nếu hits counter giảm sau khi failover, điều gì có thể đã xảy ra?
6. `expired_keys` tăng khi đặt TTL hay khi key bị Redis loại do hết hạn?
7. Lazy expiration và active expiration khác nhau như thế nào?
8. `TTL` trả `-1` và `-2` có nghĩa gì?
9. `INFO keyspace` `expires` khác `expired_keys` trong `INFO stats` ở đâu?
10. Khi key có TTL bị evict trước deadline, có được tính hai lần vào expired và evicted không?
11. `DEL`, `UNLINK` và `FLUSHDB` có làm tăng `evicted_keys` như cache pressure không?
12. Khi dùng `noeviction`, vì sao Redis vẫn có thể trả OOM dù evicted/s = 0?
13. Vì sao `maxmemory` không được xem là trần tuyệt đối của RSS/container?
14. Tại sao hit rate 99% vẫn có thể khiến database quá tải?
15. Khi Java có L1 cache, vì sao Redis L2 hit rate thấp có thể là bình thường?
16. TTL jitter giúp giảm cache stampede trong hoàn cảnh nào và cần tránh vi phạm điều gì?
17. Negative caching có lợi/hại ra sao với API tra cứu khóa học không tồn tại?
18. Redis Cluster có nên lấy trung bình các tỷ lệ hit của từng primary để ra hit rate toàn cluster không?
19. Với A 90k hit/10k miss, B 9,9k hit/100 miss, C 100 hit/0 miss, hit rate toàn cluster xấp xỉ bao nhiêu?
20. Vì sao không nên cộng nguyên các counter của primary và replica rồi gọi đó là “số key nghiệp vụ đã hết hạn”?
21. Phải đặt những nhãn nào để tránh nhầm counter khi Sentinel/Cluster failover?
22. Prometheus `rate` giúp xử lý sự kiện reset counter thế nào, và đâu là giới hạn nếu thiếu số liệu trong khoảng restart?
23. Nếu expired/s tăng nhưng database không tăng tải và p99 vẫn tốt, có nhất thiết là sự cố không?
24. Nếu evicted/s tăng nhưng hit rate vẫn cao, cần kiểm tra thêm những tín hiệu nào?
25. Một chương trình Java tính hit rate cần xử lý field missing, zero denominator và thay đổi node ra sao?
26. Hãy đề xuất bốn panel dashboard và ba alert kết hợp hit/miss, TTL, eviction và chất lượng API.

**Ghi nhớ:** bốn counter của Redis có ý nghĩa khác nhau: **`keyspace_hits`/`keyspace_misses`** mô tả kết quả tra cứu key được Redis thống kê; **`expired_keys`** đếm key bị loại bởi TTL; **`evicted_keys`** đếm key bị thu hồi do chính sách bộ nhớ. Để có hit rate và miss rate có ích, phải lấy **chênh lệch trong cửa sổ**, xử lý restart/reset và không chia cho 0. Khi tối ưu cache, đo cả **miss/s, DB fallback, Java L1, p99, freshness, `maxmemory` và RSS**. Trong Redis Cluster, quan sát từng node và tổng hợp **theo số lookup**, không trung bình tỷ lệ mù quáng. Dashboard tốt không chỉ nói Redis có bao nhiêu hit, mà giúp giải thích **vì sao request chậm, key biến mất và hệ thống còn chịu tải được hay không**.

### Tài liệu tham khảo chính thức

- [INFO — mục stats, keyspace, memory và replication](https://redis.io/docs/latest/commands/info/).
- [Redis key eviction — maxmemory và các eviction policy](https://redis.io/docs/latest/develop/reference/eviction/).
- [EXPIRE — TTL và vòng đời key](https://redis.io/docs/latest/commands/expire/).
- [TTL — giá trị TTL, -1 và -2](https://redis.io/docs/latest/commands/ttl/).
- [Redis keyspace notifications — các loại sự kiện expired/evicted](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).
- [Redis latency optimization — điều tra latency, memory pressure](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).
- [Redis replication — cách Redis xử lý key expiration trên replica](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [Redis Cluster specification — hash slot và shard](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
