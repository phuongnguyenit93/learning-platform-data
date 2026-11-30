# TTL, hết hạn và chính sách loại bỏ khi bộ nhớ đạt giới hạn

## 1. Vì sao một khóa Redis có thể biến mất dù ứng dụng không xóa?

Trong Redis, `SET` thành công không có nghĩa giá trị sẽ tồn tại mãi mãi. Một khóa có thể biến mất vì **hết hạn (expiration)**, **bị loại bỏ do áp lực bộ nhớ (eviction)**, **bị ứng dụng xóa**, **bị ghi đè/đổi tên**, hoặc **bị mất trong một sự cố nếu cấu hình lưu bền và sao chép không bảo vệ được dữ liệu**.

Giả sử dịch vụ Java lưu trạng thái vận chuyển vào Redis:

```redis
SET tracking:shipment:S-101 "IN_TRANSIT" EX 300
```

Redis trả `OK`. Năm phút sau, ứng dụng gọi `GET tracking:shipment:S-101` và nhận `nil`. Điều đó có thể hoàn toàn đúng theo hợp đồng: khóa này là **cache có TTL năm phút**, nên sau khi hết hạn ứng dụng phải đọc lại từ nguồn có thẩm quyền. Nhưng nếu một khóa khác là biên nhận giao dịch không được phép mất, việc Redis loại bỏ khóa do `maxmemory-policy allkeys-lru` là **lỗi thiết kế vòng đời**.

Bài thuộc chương **Redis lưu trữ** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, nơi thực hành thiết kế truy cập NoSQL bằng Java, so sánh MongoDB, Redis, Cassandra và Neo4j, đồng thời cân nhắc consistency, durability, index và lỗi. Trọng tâm bài này là **TTL, cơ chế hết hạn, giới hạn bộ nhớ và các chính sách eviction của Redis**. Mục tiêu là biết **dữ liệu nào được phép biến mất, tại sao biến mất, cách ứng dụng phản ứng và cách kiểm thử được hành vi ấy**.

Sau bài này, bạn có thể:

1. Cấu hình TTL theo giây/millisecond và phân biệt khóa tồn tại, không có TTL và không còn tồn tại.
2. Hiểu Redis dùng **passive/lazy expiration** và **active expiration**; không hứa xóa vật lý đúng từng millisecond.
3. Giải thích tám nhóm chính sách `maxmemory-policy` và lựa chọn cho từng workload.
4. Viết thao tác Java bằng Lettuce hoặc Spring Data Redis bảo đảm gắn TTL **cùng lần ghi** khi cần.
5. Tránh cache stampede, cache avalanche, dữ liệu stale và thao tác refresh làm mất TTL.
6. Phân biệt expiration/eviction với persistence, replication, failover và lỗi kết quả ghi chưa xác định.
7. Quan sát `expired_keys`, `evicted_keys`, memory pressure, hit/miss và kiểm thử các trường hợp biên.

## 2. Vòng đời một key: expire, evict, delete và mất dữ liệu là bốn đường khác nhau

Một cách nhìn đơn giản:

```mermaid
flowchart TD
    WRITE[Java ghi key vào Redis] --> ACTIVE[Key đang tồn tại]
    ACTIVE -->|TTL tới hạn| EXP[Expired]
    ACTIVE -->|Memory pressure và policy cho phép| EVICT[Evicted]
    ACTIVE -->|DEL/UNLINK hoặc overwrite| REMOVE[Deleted or replaced]
    ACTIVE -->|Crash/failover mất phần ghi chưa bền| LOSS[Lost after failure]
    EXP --> MISS[GET có thể trả nil]
    EVICT --> MISS
    REMOVE --> MISS
    LOSS --> MISS
    MISS --> READ[Ứng dụng quyết định đọc nguồn / báo lỗi / tái tạo]
```

Phản hồi `nil` **không mang theo nguyên nhân** khóa biến mất. Redis `GET` không trả “MISS_BECAUSE_TTL”, “MISS_BECAUSE_EVICTION” hay “MISS_BECAUSE_RESTART”. Muốn chẩn đoán cần kết hợp hợp đồng nghiệp vụ, lệnh kiểm tra, metrics, log và thông tin vận hành.

| Cơ chế | Điều kiện phát sinh | Có cần TTL không? | Có liên quan `maxmemory` không? |
| --- | --- | --- | --- |
| **Expiration** | Đã qua thời điểm hết hạn của key | Có | Có thể xảy ra dù Redis còn dư bộ nhớ |
| **Eviction** | Bộ nhớ vượt ngưỡng quản lý và policy chọn key để bỏ | Tùy policy: `volatile-*` yêu cầu key có TTL; `allkeys-*` không yêu cầu | Có |
| **Explicit deletion** | `DEL`, `UNLINK`, ghi đè, logic ứng dụng | Không | Không bắt buộc |
| **Data loss sau sự cố** | Ghi không sống sót theo AOF/RDB/replication/failure model | Không | Không nhất thiết |
| **Không tồn tại từ đầu** | Key chưa từng được tạo hoặc key name/scope không đúng | Không | Không |

Nếu người dùng đăng nhập bị mất session, nguyên nhân có thể là TTL được cố ý đặt ngắn, eviction do áp lực RAM, session lưu chưa bền trước failover hoặc ứng dụng vô tình dùng key sai. Không nên “sửa” tất cả bằng cách tăng TTL: tăng TTL còn làm **tăng tập dữ liệu còn sống và áp lực eviction**.

### 2.1. Phân loại dữ liệu trước khi cấu hình Redis

| Loại dữ liệu | Có thể tự hết hạn? | Có thể bị evict? | Cách khôi phục |
| --- | --- | --- | --- |
| Cache danh mục sản phẩm | Có, sau thời gian cache hợp lý | Có nếu dữ liệu tái tạo được | Đọc lại MongoDB hoặc nguồn có thẩm quyền |
| Cache chi tiết đơn hàng | Có, theo chính sách độ mới | Có thể, nếu API hỗ trợ miss | Đọc nguồn chính; không xem miss là “không có đơn” |
| Session đăng nhập | Có, theo chính sách phiên | Chỉ khi nghiệp vụ chấp nhận mất phiên đột ngột | Đăng nhập lại hoặc phục hồi session theo kiến trúc |
| Rate-limit counter | Có, theo cửa sổ kiểm soát | Cần cân nhắc: evict sớm có thể phá chính sách hạn mức | Thiết kế khóa/cửa sổ/độ tin cậy phù hợp |
| Idempotency receipt giao dịch | Chỉ được xóa sau cửa sổ bảo vệ retry/đối soát | **Không nên** cho eviction tùy ý nếu đây là bằng chứng duy nhất | Receipt bền tại nguồn đủ bảo đảm |
| Queue/event chưa xử lý | Có retention sau khi đáp ứng contract, không phải TTL tùy tiện | Eviction có thể làm mất công việc | Lưu event/job bền và có replay/checkpoint |
| Graph projection/cached report | Có thể theo TTL/refresh policy | Có thể nếu rebuild được | Tạo lại từ sự kiện/nguồn |

Đây là ví dụ chính sách, không phải quy tắc bắt buộc. **Một key được gọi là “cache” chỉ khi việc mất toàn bộ key thật sự không làm mất thông tin duy nhất hoặc phá bất biến.**

## 3. TTL là gì? Tương quan giữa relative TTL và absolute expiry

`TTL` (*time to live*) là khoảng sống còn lại của một key trước khi Redis coi nó là hết hạn. Redis cũng hỗ trợ chỉ định **thời điểm hết hạn tuyệt đối**.

Ví dụ Redis CLI:

```redis
SET product:42:summary '{"price":250000}' EX 120
TTL product:42:summary
PTTL product:42:summary
```

- `EX 120` gắn thời gian sống khoảng 120 giây.
- `TTL` trả số giây còn lại theo độ phân giải giây.
- `PTTL` trả số millisecond còn lại.
- Khi thời điểm hết hạn tới, key không nên được xem như còn hiệu lực ngay cả khi bộ nhớ chưa được thu hồi vật lý.

Thời gian TTL **không phải thời gian kể từ lần truy cập gần nhất**, trừ khi ứng dụng hoặc cấu hình cấp cao chủ động làm mới expiration khi truy cập.

### 3.1. Các giá trị đặc biệt của `TTL`/`PTTL`

| Kết quả | Ý nghĩa | Hướng xử lý Java |
| --- | --- | --- |
| Số không âm | Khóa tồn tại và có thời gian sống còn lại | Có thể tính/hiển thị TTL, chú ý độ phân giải |
| `-1` | Khóa **tồn tại nhưng không có expiration** | Kiểm tra xem hợp đồng có cho phép sống vô hạn không |
| `-2` | Khóa **không tồn tại** | Cache miss hoặc trạng thái khác; không tự đoán nguyên nhân |

Ví dụ:

```redis
SET demo:ttl "value" EX 30
TTL demo:ttl
PERSIST demo:ttl
TTL demo:ttl
DEL demo:ttl
TTL demo:ttl
```

Dự kiến: lệnh `TTL` đầu trả số giây còn lại; sau `PERSIST` trả `-1`; sau `DEL` trả `-2`. Con số đầu tiên không nhất thiết đúng bằng 30 vì thời gian đã trôi qua.

Một phản hồi `-2` **không chứng minh key đã từng hết hạn**: nó cũng có thể chưa từng tồn tại hoặc vừa bị xóa/evict. Nếu use case cần biết lịch sử, phải thiết kế receipt hoặc event log riêng.

### 3.2. Những lệnh liên quan tới thời điểm hết hạn

| Lệnh | Chức năng |
| --- | --- |
| `EXPIRE key seconds` | Gắn hạn tương đối theo giây |
| `PEXPIRE key milliseconds` | Gắn hạn tương đối theo millisecond |
| `EXPIREAT key unixSeconds` | Gắn mốc hết hạn tuyệt đối theo epoch seconds |
| `PEXPIREAT key unixMilliseconds` | Gắn mốc hết hạn tuyệt đối theo epoch milliseconds |
| `TTL key` / `PTTL key` | Đọc thời gian sống còn lại |
| `EXPIRETIME key` / `PEXPIRETIME key` | Đọc thời điểm hết hạn tuyệt đối trên Redis hỗ trợ lệnh (ví dụ Redis 7+) |
| `PERSIST key` | Bỏ expiration, giữ key nếu còn tồn tại |
| `SET key value EX ...` | Ghi giá trị và gắn TTL trong cùng một lệnh |
| `SET key value PX ...` | Ghi giá trị và gắn TTL millisecond trong một lệnh |
| `SET key value KEEPTTL` | Thay giá trị nhưng giữ TTL đã có |
| `GETEX key EX ...` | Đọc và đồng thời cập nhật TTL trên phiên bản Redis hỗ trợ (Redis 6.2+) |

Không giả định mọi deployment đều chạy cùng bản Redis. Khi triển khai một câu lệnh mới, phải kiểm tra phiên bản server, client, Redis Enterprise/managed service nếu dùng và chính sách ACL.

### 3.3. Đặt thời điểm tuyệt đối và đồng hồ hệ thống

Redis ghi nhận expiration theo thời gian tuyệt đối khi lưu trạng thái. Nếu đồng hồ server bị nhảy tiến mạnh hoặc hạ tầng có skew lớn, key có thể bị coi là hết hạn bất ngờ. Đồng bộ đồng hồ và theo dõi NTP là một phần vận hành quan trọng.

Với các deadline nghiệp vụ như “mã xác minh hết hiệu lực đúng 12:00 UTC”, không nên chỉ dựa vào việc key còn tồn tại làm cơ chế kiểm soát duy nhất nếu cần bằng chứng kiểm toán. Nên lưu mốc `expiresAt` ở nguồn đủ tin cậy và kiểm tra nó trong quy trình xác thực; Redis có thể làm lớp hỗ trợ truy cập nhanh. Nếu expiry liên quan tới giao dịch tiền/đơn hàng, xác định nguồn có thẩm quyền và failover behavior.

## 4. `SET` và `EXPIRE`: lưu và gắn TTL phải xét tính nguyên tử

Một implementation dễ gặp:

```redis
SET otp:user-101 "123456"
EXPIRE otp:user-101 300
```

Nếu kết nối hoặc process lỗi giữa hai lệnh, `SET` đã thành công nhưng `EXPIRE` chưa chạy. Key OTP có thể còn **không có TTL**; đó là lỗi an toàn nghiêm trọng nếu hệ thống dựa vào việc hết hạn để ngăn dùng lại mã.

Phương án khi cần ghi một giá trị kèm TTL:

```redis
SET otp:user-101 "123456" EX 300
```

Đây là **một lệnh Redis**, nên server thực thi việc ghi giá trị và gắn TTL như một thao tác nguyên tử ở phạm vi một key của lệnh tương ứng. Tương tự:

```redis
SET checkout:attempt:OP-101 "PENDING" PX 15000
```

Lệnh thứ hai đặt TTL 15.000 ms, chỉ minh họa về TTL; không nên dùng một key PENDING sống 15 giây làm receipt idempotency cuối cùng cho một giao dịch có thể retry qua nhiều ngày.

### 4.1. `SET` thông thường có thể làm mất TTL cũ

Giả sử:

```redis
SET cache:order:101 "OLD" EX 120
TTL cache:order:101
SET cache:order:101 "NEW"
TTL cache:order:101
```

Lệnh `SET` không kèm chính sách TTL thường **loại bỏ expiration cũ** vì nó thay thế giá trị của key. Sau đó `TTL` trả `-1`, và cache có thể sống mãi (trừ khi bị evict/xóa). Đây là lỗi hay gặp khi viết hàm `refreshCache` nhưng quên TTL.

Nếu cần gia hạn TTL khi refresh giá trị, ghi `SET key value EX duration`. Nếu muốn **giữ hạn cũ** dù đổi value:

```redis
SET cache:order:101 "NEW" KEEPTTL
```

Nhưng `KEEPTTL` không phải lựa chọn mặc định đúng cho mọi case. Nếu key chỉ còn 1 giây sống, bạn ghi giá trị mới rồi giữ TTL cũ thì dữ liệu mới cũng sẽ mất sau khoảng 1 giây; hãy chọn theo hợp đồng cache.

### 4.2. Những lệnh sửa giá trị không nhất thiết làm mất TTL

Các thao tác thay đổi **nội dung** của một key mà không thay thế toàn bộ key thường giữ expiration. Ví dụ:

```redis
HSET cart:101 itemCount 2
EXPIRE cart:101 1800
HSET cart:101 totalItems 3
TTL cart:101
```

Trường hợp `HSET` sửa field của hash thường không tự xóa TTL đang gắn **cho hash key**. Các lệnh như `INCR` hoặc `LPUSH` cũng có quy tắc giữ expiration khi thay đổi giá trị đang tồn tại, khác với `SET` thay thế key.

Tuy nhiên, đừng suy đoán theo tên lệnh. Khi kết hợp `RENAME`, `RESTORE`, `SET` hoặc thư viện cấp cao, cần kiểm tra contract riêng. Unit test phải xác nhận `TTL` sau thao tác sửa, nhất là khi thay đổi version hoặc refactor lớp cache.

### 4.3. Chỉ đặt TTL khi đủ điều kiện: NX, XX, GT, LT

Redis hỗ trợ các tùy chọn có điều kiện cho lệnh `EXPIRE` trên phiên bản hỗ trợ:

```redis
EXPIRE cache:order:101 300 NX
EXPIRE cache:order:101 300 XX
EXPIRE cache:order:101 600 GT
EXPIRE cache:order:101 30 LT
```

- `NX`: chỉ đặt hạn khi key chưa có expiration.
- `XX`: chỉ đặt hạn khi key đã có expiration.
- `GT`: chỉ thay hạn nếu thời điểm hết hạn mới **lớn hơn** hạn hiện tại.
- `LT`: chỉ thay hạn nếu thời điểm hết hạn mới **nhỏ hơn** hạn hiện tại.

Các tùy chọn phải được dùng theo đúng hỗ trợ phiên bản và không kết hợp tùy tiện. Với `GT/LT`, key không có expiration được xem như có hạn vô cực theo ngữ nghĩa so sánh. Nếu ứng dụng đặt “hạn tối đa không được kéo dài thêm”, `GT` là sai ý định; cần kiểm thử cả trường hợp key chưa tồn tại hoặc không có TTL.

### 4.4. `GETEX` và thời gian sống trượt

```redis
GETEX session:101 EX 1800
```

Lệnh này đọc giá trị và làm mới expiration về 30 phút kể từ thao tác, theo cú pháp Redis hỗ trợ. Phù hợp cho mô hình **sliding expiration** khi nghiệp vụ muốn phiên hoạt động kéo dài theo lần truy cập.

Nhưng:

- `GET` thường không tự gia hạn TTL.
- `GETEX` thay đổi state của key, gây ghi/replication và làm thay đổi vòng đời.
- Nếu mọi lần xem dữ liệu đều reset TTL, một key có thể tồn tại lâu hơn kỳ vọng của retention.
- Đối với session có **hạn tuyệt đối** (ví dụ tối đa 24 giờ kể từ đăng nhập), cần áp đặt thêm `absoluteExpiresAt`; sliding expiration không được vượt hạn tuyệt đối.
- Khi server thiếu bộ nhớ, TTL mới không bảo vệ key khỏi eviction dưới policy cho phép.

Không bật sliding expiration chỉ để tăng cache hit ratio khi nghiệp vụ cần dữ liệu tự hết hạn đúng khoảng thời gian cố định.

## 5. Redis hết hạn key như thế nào?

Redis có hai cơ chế bổ trợ:

1. **Passive/lazy expiration**: khi client truy cập key đã qua hạn, Redis có thể kiểm tra và xử lý key như đã hết hạn; tránh trả giá trị cũ cho request đọc.
2. **Active expiration**: Redis chủ động kiểm tra và thu hồi những key có expiration đã đến hạn ngay cả khi không ai truy cập chúng, bằng công việc nền theo cơ chế của phiên bản Redis.

Điều này có hai hệ quả:

- **Hết hạn về mặt logic** và **thu hồi bộ nhớ vật lý** không nhất thiết xảy ra chính xác cùng millisecond.
- Số lượng lớn key hết hạn cùng một thời điểm có thể tạo áp lực CPU, bộ nhớ và độ trễ trước/sau thời điểm đó.

### 5.1. “TTL = 60” không có nghĩa delete xảy ra đúng giây thứ 60

Khi mốc hết hạn đã qua, ứng dụng không nên coi key còn hợp lệ. Redis cố gắng thu hồi key chủ động hoặc khi có thao tác truy cập. Nhưng một monitor nhìn vào lượng RAM có thể chưa thấy bộ nhớ giảm ngay tức thì, do cách quét expiration và bộ cấp phát bộ nhớ.

Đừng viết integration test kiểu “ngủ chính xác 1.000 ms rồi chắc chắn metric RAM phải giảm X byte”. Hãy kiểm tra **ngữ nghĩa đọc** và dùng khoảng chờ hợp lý cho việc giải phóng bộ nhớ/metric.

Trong những phiên bản Redis phù hợp, cấu hình `active-expire-effort` ảnh hưởng mức nỗ lực của công việc hết hạn chủ động, đánh đổi CPU và tỷ lệ expired keys còn nằm trong cấu trúc. Thay đổi cấu hình này phải dựa trên số liệu và kiểm thử; không coi tăng effort là giải pháp thay cho TTL hợp lý hoặc giới hạn RAM.

### 5.2. Keyspace notifications cho `expired` không phải hàng đợi sự kiện bền

Redis có thể công bố keyspace/keyevent notifications nếu đã bật cấu hình. Tuy nhiên, những thông báo đó sử dụng cơ chế kiểu Pub/Sub theo khả năng Redis, **không phải event log bền có thể replay**.

Quan trọng:

- Thông báo `expired` xuất hiện khi Redis thực sự xử lý việc hết hạn, không bảo đảm đúng tức thì theo timestamp TTL.
- Nếu consumer không kết nối vào thời điểm phát, thông báo có thể bị mất.
- Không dùng notification làm nguồn duy nhất để kích hoạt chuyển tiền, hoàn đơn, hủy hợp đồng hoặc audit bắt buộc.
- Nếu cần workflow khi một deadline đến hạn, lưu deadline/operation tại nguồn có thẩm quyền và sử dụng scheduler/job hoặc durable queue có khả năng kiểm tra lại.

Ví dụ chức năng “tự hủy đơn chưa thanh toán sau 15 phút” không nên chỉ dựa vào việc cache `pending-order:<id>` tự hết hạn và listener bắt được notification. Phải có **quy trình có thể khôi phục**, kiểm tra trạng thái đơn khi thực thi và xử lý retry/idempotency.

### 5.3. Replication và expiration

Trong triển khai có replica, expiration phải được xem xét cùng replication. Master điều phối việc hết hạn và truyền thay đổi xóa phù hợp cho replicas; replica có thể có hành vi đọc key đã hết hạn theo đồng hồ logic ngay cả khi việc xóa vật lý/propagation đang diễn ra.

Vì thế:

- Không lấy việc key còn trong replica hoặc cache gần người dùng làm chứng cứ deadline nghiệp vụ chưa đến.
- Không giả định mọi replica thu hồi RAM cùng lúc.
- Khi failover, cần kiểm tra TTL còn lại, đồng hồ các node, độ trễ replication và dữ liệu được khôi phục.
- TTL không đảm bảo một ghi đã ACK sống sót qua failover; đó là câu hỏi khác về AOF/RDB, replication và durability.

## 6. TTL là vòng đời, không tự là bằng chứng độ mới

Một cache key tồn tại với TTL còn 200 giây **không chứng minh giá trị đang là phiên bản mới nhất**.

Timeline:

```text
t0  MongoDB authoritative order S-101 = IN_TRANSIT, version 7
t1  Redis caches version 7 with TTL = 300 seconds
t2  MongoDB updates order = DELIVERED, version 8
t3  Cache invalidation event is delayed
t4  Redis GET returns version 7, TTL remains 240 seconds
t5  Consumer invalidates/refreshes, Redis eventually returns version 8
```

Tại `t4`, key chưa hết hạn, nhưng đã **stale** so với nguồn có thẩm quyền. TTL kiểm soát tối đa khoảng thời gian một key được giữ **tính từ lần gắn TTL**, không chứng minh dữ liệu tại thời điểm cache fill đã mới nhất hoặc invalidation luôn chạy đúng.

Một cache có `EX 300` cũng không đảm bảo “dữ liệu cũ tối đa 5 phút” trong mọi hệ thống: nếu cache fill từ replica vốn đã chậm, source record có thể cũ từ trước; nếu có nhiều lần refresh sai, TTL còn kéo dài hơn. Muốn cam kết độ mới, cần phiên bản nguồn, mốc cập nhật có ngữ nghĩa rõ và chính sách đọc phù hợp.

### 6.1. TTL phù hợp với nghiệp vụ nào?

| Use case | TTL là công cụ gì? | Điều cần thêm nếu yêu cầu cao |
| --- | --- | --- |
| Danh sách gợi ý | Giới hạn thời gian giữ bản kết quả | Quy tắc refresh, version triển khai |
| Cache giá có thể thay đổi | Giảm gánh nặng đọc nguồn | Invalidation khi giá đổi; không dùng cache cũ để chốt tiền |
| Trạng thái giao hàng công khai | Chấp nhận hiển thị trễ trong phạm vi chính sách | Version/watermark và nguồn chính cho thao tác xác nhận |
| OTP | Phụ trợ thực thi hạn hiệu lực ngắn | Hạn tuyệt đối, chống dùng lại, bảo mật và nguồn xác thực |
| Session | Hạn không hoạt động hoặc hạn tuyệt đối | Quản lý refresh an toàn, quyền và chính sách đăng xuất |
| Rate limit | Xác định cửa sổ kiểm soát | Thao tác nguyên tử, eviction policy không phá hạn mức |
| Idempotency receipt | Giữ dấu vết để chặn retry lặp | Retention dài đủ, lưu bền, không eviction tùy ý |

**TTL ngắn không phải luôn là “an toàn hơn”**: nó có thể làm tăng số lần đọc nguồn và cache stampede. TTL dài không phải luôn “tiết kiệm hơn”: nó tăng tập dữ liệu còn sống và rủi ro stale. Cần cân bằng freshness, hiệu năng, RAM và tính đúng.

## 7. TTL theo loại dữ liệu Redis: thời hạn nằm ở cấp nào?

Redis hỗ trợ nhiều cấu trúc dữ liệu: String, Hash, List, Set, Sorted Set, Stream, v.v. Theo mô hình truyền thống, expiration gắn với **key chứa cấu trúc**, không tự gắn riêng cho từng phần tử của List/Set/Sorted Set.

| Cấu trúc | Ví dụ | Ý nghĩa của `EXPIRE` |
| --- | --- | --- |
| String | `order:101:summary` | Toàn bộ giá trị string hết hạn |
| Hash | `session:101` gồm nhiều field | Toàn bộ hash key hết hạn |
| List | `jobs:pending` | Cả danh sách hết hạn, không phải riêng một job |
| Set | `online:users` | Cả set hết hạn |
| Sorted Set | `leaderboard:hourly` | Cả sorted set hết hạn |
| Stream | `events:shipment:101` | Cả stream key hết hạn |
| JSON/module-specific | Tùy module Redis triển khai | Kiểm tra contract của module và key-level TTL |

Nếu một Sorted Set chứa sự kiện cần giữ **mỗi phần tử 24 giờ tính từ khi ghi**, `EXPIRE feed:key 86400` chỉ hạn định **cả key**, không tự xóa những member cũ hơn 24 giờ khi có member mới đến.

### 7.1. Retention theo từng member cần thao tác riêng

Ví dụ lưu timestamp làm score trong Sorted Set:

```redis
ZADD device:events:100 1732871700 "EVT-101"
ZADD device:events:100 1732871800 "EVT-102"
ZREMRANGEBYSCORE device:events:100 -inf 1732871750
```

Lệnh `ZREMRANGEBYSCORE` loại những member có score không vượt ngưỡng được chọn; application phải tính ngưỡng thời gian phù hợp với epoch seconds (ví dụ). Đây là **chính sách retention theo member** được ứng dụng thực thi, khác hoàn toàn `EXPIRE` cho cả key.

Với Redis Streams, xem xét `XTRIM` và retention/max length theo khả năng stream, cùng consumer groups/pending entries. Không đặt TTL ngắn lên toàn bộ stream chứa job chưa xử lý rồi kỳ vọng từng job sẽ được hoàn thành.

### 7.2. Ngoại lệ cần hiểu: hash field expiration ở Redis mới

Những phiên bản Redis mới (từ Redis 7.4 trong triển khai hỗ trợ) có các lệnh **hash field expiration** như `HEXPIRE`/`HPEXPIRE`, cho phép gắn expiration lên **field của hash**. Đây là khả năng bổ sung, **không có nghĩa List/Set/ZSet member tự động có TTL độc lập**.

Khi dùng hash field expiration, phải kiểm tra phiên bản Redis, client library và cấu trúc dữ liệu, nhất là khi ứng dụng có nhiều service chạy bản client khác nhau. Không giả định `EXPIRE hash:key` và `HEXPIRE hash:key field` là cùng một phạm vi xóa.

## 8. `maxmemory` và lý do Redis cần chính sách eviction

Khi nhiều key được giữ trong RAM, Redis cần một giới hạn bộ nhớ vận hành. `maxmemory` cấu hình ngưỡng để Redis áp dụng chính sách xử lý khi bộ nhớ vượt giới hạn; `maxmemory-policy` xác định có thể chọn key để evict hay từ chối thao tác tiêu thụ thêm RAM.

Ví dụ cấu hình:

```conf
maxmemory 512mb
maxmemory-policy allkeys-lru
```

Các giá trị chỉ để minh họa, **không phải cấu hình production mặc định**. Cần cấp bộ nhớ cho hệ điều hành, Redis overhead, buffers, replication/AOF, fragmentation, đặc tính container và tải đột biến.

Một số điểm phải phân biệt:

- `maxmemory` không đồng nghĩa với kích thước ổ đĩa lưu AOF/RDB.
- `maxmemory` không phải lời hứa RSS của process sẽ luôn thấp hơn đúng ngưỡng ấy.
- Thuật toán eviction dùng số liệu bộ nhớ của Redis theo quy tắc riêng; một số buffer/overhead có thể được tính khác với `used_memory`.
- Một lệnh lớn, replication buffer hoặc bộ cấp phát có thể làm RAM process tăng đáng kể ngoài lượng dữ liệu key thuần.
- Nếu **không có key hợp lệ để evict** trong policy hiện tại, Redis có thể từ chối lệnh tăng bộ nhớ bằng lỗi kiểu `OOM command not allowed...`.

### 8.1. Noeviction không có nghĩa “Redis không bao giờ xóa key”

Cấu hình:

```conf
maxmemory 512mb
maxmemory-policy noeviction
```

`noeviction` nghĩa là **không chủ động evict key theo cơ chế maxmemory**. Nhưng key có TTL vẫn hết hạn, ứng dụng vẫn có thể gọi `DEL`, và dữ liệu vẫn có thể bị mất do sự cố khi persistence/replication không đủ.

Khi bộ nhớ quá ngưỡng, các lệnh cần thêm RAM có thể bị lỗi. Một số lệnh chỉ đọc hoặc giải phóng bộ nhớ vẫn có thể chạy theo ngữ nghĩa của Redis. Vì thế không thể suy rằng noeviction luôn tốt: nó bảo vệ khỏi **eviction ngẫu nhiên** nhưng đổi lại là **write availability** khi RAM không đủ.

Với dữ liệu giao dịch không được phép mất, `noeviction` chỉ là **một điều kiện cần xem xét**, không thay thế AOF, replication, backup, ranh giới nguyên tử và giới hạn dung lượng.

### 8.2. Eviction không đợi mọi key hết TTL

Nếu Redis gần đầy RAM nhưng nhiều key còn TTL rất dài, policy `allkeys-lru` có thể chọn một key **chưa hết hạn** để bỏ. Đây là hành vi đúng của eviction; nó làm tăng cache misses nhưng cho phép các ghi mới tiếp tục trong giới hạn tài nguyên.

Ngược lại, một key đã hết hạn có thể còn chiếm RAM trong một khoảng do cơ chế active expiration; Redis cần tiếp tục thu hồi. **Expiration** và **eviction** là hai cơ chế phối hợp nhưng không cùng điều kiện kích hoạt.

## 9. Các chính sách `maxmemory-policy` cần biết

Redis có nhiều chính sách lựa chọn ứng viên khi vượt `maxmemory`. Tên policy phản ánh **tập key được phép chọn** và **tiêu chí chọn**:

| Policy | Tập ứng viên eviction | Cách lựa chọn/ý nghĩa |
| --- | --- | --- |
| `noeviction` | Không chọn key để evict theo maxmemory | Trả lỗi với các lệnh thêm bộ nhớ không được đáp ứng |
| `allkeys-lru` | Tất cả key | Ưu tiên key ít được dùng gần đây theo LRU **xấp xỉ** |
| `allkeys-lfu` | Tất cả key | Ưu tiên key có tần suất truy cập thấp theo LFU **xấp xỉ** |
| `allkeys-random` | Tất cả key | Chọn ngẫu nhiên, không xét mức hữu ích |
| `volatile-lru` | Chỉ key đang có expiration | Ưu tiên LRU xấp xỉ trong tập có TTL |
| `volatile-lfu` | Chỉ key đang có expiration | Ưu tiên LFU xấp xỉ trong tập có TTL |
| `volatile-random` | Chỉ key đang có expiration | Chọn ngẫu nhiên trong tập có TTL |
| `volatile-ttl` | Chỉ key đang có expiration | Ưu tiên key có thời điểm hết hạn gần hơn theo cơ chế chọn của Redis |

### 9.1. `allkeys-*` khác `volatile-*` ở tập ứng viên

Giả sử Redis có:

```text
A: cache:product:1      TTL=300s
B: cache:product:2      TTL=600s
C: idempotency:OP-101   no TTL
D: critical:counter     no TTL
```

- `allkeys-lru` hoặc `allkeys-lfu` **có thể evict cả C và D** nếu thuật toán chọn chúng, dù chúng không có TTL.
- `volatile-lru`, `volatile-lfu` hoặc `volatile-ttl` chỉ chọn những key có expiration như A/B trong ví dụ.
- Nếu không còn key nào có TTL nhưng Redis vẫn cần giải phóng bộ nhớ, nhóm `volatile-*` **không có ứng viên phù hợp** và các lệnh làm tăng bộ nhớ có thể nhận OOM như noeviction.
- `noeviction` không xóa A/B vì áp lực bộ nhớ, nhưng A/B vẫn hết hạn theo TTL.

Không nên nghĩ `volatile-lru` “luôn bảo vệ hoàn toàn key vĩnh viễn trong mọi sự cố”. Nó chỉ không chọn những key đó theo **chính sách eviction**; crash, xóa nhầm và lỗi persistence vẫn là các rủi ro khác.

### 9.2. LRU là gần đây, LFU là tần suất

- **LRU (Least Recently Used):** thường hợp lý khi những gì được truy cập gần đây dễ tiếp tục được truy cập. Một sản phẩm có “sóng” nhu cầu thay đổi theo chiến dịch có thể phù hợp với LRU.
- **LFU (Least Frequently Used):** hữu ích khi một nhóm key được truy cập rất thường xuyên và cần bảo vệ “hot keys” qua nhiều đợt dữ liệu mới. Redis dùng bộ đếm tần suất xấp xỉ và cơ chế decay; không phải một phép đếm tuyệt đối truy cập từ lúc hệ thống bắt đầu.
- **Random:** đơn giản, có thể phù hợp khi phân bố truy cập không có tính cục bộ rõ hoặc chi phí duy trì heuristic không đem lại lợi ích tương xứng.
- **TTL-based:** cân nhắc khi key gần đến hạn thường ít giá trị hơn, nhưng đây chỉ là giả định nghiệp vụ, không phải đặc tính luôn đúng.

Redis LRU/LFU dùng thuật toán lấy mẫu/xấp xỉ thay vì duy trì danh sách chính xác của toàn bộ key cho mọi truy cập. Các tham số như `maxmemory-samples` và cấu hình LFU ảnh hưởng tradeoff CPU/memory/độ chính xác; chỉ chỉnh khi đã đo trong workload thật.

### 9.3. Eviction là mất dữ liệu theo lựa chọn chính sách

Nếu Redis là cache có nguồn tái tạo được, eviction có thể là **tác dụng bình thường**: request sau đó miss và tải lại. Nếu Redis giữ một **counter giới hạn thanh toán**, evict key có thể làm quota bị đặt lại và phá chính sách. Nếu Redis giữ **operation receipt duy nhất**, eviction có thể khiến retry bị coi là thao tác mới, làm phát sinh hai tác dụng.

Không nên đưa dữ liệu có yêu cầu sống còn khác nhau vào cùng một instance Redis có chính sách allkeys eviction rồi dựa vào naming convention để bảo vệ key quan trọng. Key prefix không tạo một hàng rào miễn eviction.

## 10. Chọn policy theo đường đọc/ghi và khả năng tái tạo dữ liệu

Một bảng quyết định:

| Workload | Chính sách thường đáng thử | Lý do và điều kiện |
| --- | --- | --- |
| Redis dùng **thuần cache**, mọi key tái tạo được | `allkeys-lru` hoặc `allkeys-lfu` | Cho phép dùng gần hết RAM cho cache, evict phần ít hữu ích |
| Cache theo phiên có TTL, một số key không có TTL | Cân nhắc `volatile-lru` nhưng xem nguy cơ OOM | Key không TTL không bị eviction, nhưng có thể chiếm hết RAM |
| Cache với TTL thể hiện giá trị giảm dần | `volatile-ttl` nếu phù hợp | Chọn key gần hết hạn, không phản ánh hotness |
| Dữ liệu session mà bị xóa đột ngột là vấn đề nghiêm trọng | Đánh giá `noeviction` và capacity/HA | Hết TTL vẫn hợp lệ; OOM làm ghi session mới thất bại |
| Counter/rate limit yêu cầu không mất khi thiếu RAM | Không dựa vào eviction tự do; thường `noeviction` hoặc kho riêng | Phải chấp nhận xử lý lỗi OOM và bảo đảm durability theo yêu cầu |
| Idempotency receipt có tác dụng tiền/tồn kho | Tránh eviction; cân nhắc lưu tại nguồn có thẩm quyền ngoài cache | Marker mất có thể tạo duplicate effect |
| Queue/job chưa hoàn tất | Không đặt policy có thể bỏ job tùy ý | Cần durable queue/stream và kiểm soát retention riêng |

**Không có một policy tốt nhất cho mọi hệ thống.** Nếu đa dạng workload, nên cân nhắc **tách Redis deployment/instance theo lớp dữ liệu**: cache được phép evict, session/rate-limit có RPO riêng, và dữ liệu có thẩm quyền cần cơ chế phù hợp hơn. Redis Cluster chia dữ liệu theo hash slot/node không tự tạo vùng bảo vệ nghiệp vụ cho từng key.

### 10.1. Ví dụ sai: volatile policy nhưng mọi key cache không có TTL

```text
maxmemory = 512mb
maxmemory-policy = volatile-lru
cache:product:1  -> no TTL
cache:product:2  -> no TTL
cache:product:3  -> no TTL
```

Khi Redis đầy bộ nhớ, **không có ứng viên eviction** cho nhóm `volatile-*`. Hệ thống có thể bắt đầu trả OOM dù nghĩ mình đã bật chính sách LRU.

Nếu đúng là cache tái tạo được, `allkeys-lru` thường là một phương án đáng thử, hoặc bảo đảm mọi cache key có TTL. Không khắc phục bằng cách liên tục tăng `maxmemory` mà không xác định tại sao key có hoặc không có TTL.

### 10.2. Ví dụ sai: dùng allkeys-lru cho dữ liệu có giá trị duy nhất

```text
idempotency:payment:OP-101 -> APPLIED, no TTL
cache:popular-products     -> ...
maxmemory-policy           -> allkeys-lru
```

Tại thời điểm RAM cạn, Redis có thể evict receipt `OP-101`. Một retry từ client sau timeout không tìm thấy key và có thể tạo tác dụng thanh toán lần hai.

Vấn đề **không** nằm ở thuật toán LRU chọn “sai”; chính hệ thống đã cho phép Redis loại bỏ một key đáng ra không được mất. Phải chuyển receipt sang nơi có durability/retention phù hợp hoặc tách workload và thay chính sách; vẫn cần idempotency tại nguồn thực thi effect.

## 11. Đo dung lượng Redis: key payload chỉ là một phần bộ nhớ

Redis giữ key/value, hash tables, metadata, allocator overhead, replication/AOF buffers, client output buffers và các cấu trúc nội bộ. Số byte JSON được cache **không bằng** lượng RAM process sử dụng.

Dùng lệnh chẩn đoán:

```redis
INFO memory
INFO stats
INFO keyspace
MEMORY STATS
MEMORY USAGE cache:order:101
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Không nên chạy hàng triệu `MEMORY USAGE` hay `KEYS *` trên production để thống kê dung lượng. Nếu cần lấy mẫu keys, dùng cơ chế quét có kiểm soát như `SCAN`, và hiểu `SCAN` có thể trả lặp/không có snapshot khi keyspace thay đổi.

| Metric hoặc cấu hình | Giải thích |
| --- | --- |
| `used_memory` | Bộ nhớ Redis allocator báo dùng cho dữ liệu/cấu trúc theo cách tính của Redis |
| `used_memory_rss` | Bộ nhớ vật lý process theo hệ điều hành |
| `used_memory_peak` | Đỉnh sử dụng bộ nhớ đã quan sát |
| `mem_fragmentation_ratio` | Chỉ báo memory fragmentation/overhead, phải đọc trong ngữ cảnh |
| `maxmemory` | Ngưỡng cho cơ chế quản lý bộ nhớ |
| `maxmemory_policy` | Chính sách được áp dụng khi thiếu RAM |
| `evicted_keys` | Số keys bị loại theo eviction trong khoảng đời metric |
| `expired_keys` | Số keys được xử lý hết hạn trong khoảng đời metric |
| `keyspace_hits / keyspace_misses` | Hiệu quả truy cập cache theo định nghĩa của Redis |
| `dbN:keys,expires,avg_ttl` | Thống kê keyspace và TTL theo database khi có |

`evicted_keys` tăng là bằng chứng bộ nhớ đã gây eviction, khác với `expired_keys` tăng do TTL. Cả hai đều có thể làm tăng cache misses. Cần đo **rate** theo thời gian, không so sánh trực tiếp tổng tích lũy qua những process đã restart.

### 11.1. Vì sao RSS có thể vẫn cao sau khi nhiều key hết hạn?

Bộ cấp phát có thể giữ các vùng nhớ để sử dụng lại; fragmention, pages trong allocator và buffer có thể khiến `used_memory_rss` không giảm ngay theo `used_memory`. Điều này không nhất thiết nghĩa Redis vẫn phục vụ những key đã hết hạn.

Phải xem `used_memory`, `used_memory_rss`, fragmentation và memory pressure trên host/container cùng lúc. Không lấy mỗi RSS để kết luận TTL không hoạt động.

### 11.2. Ước lượng capacity theo tốc độ ghi và TTL

Với một cache mà mỗi key được ghi một lần và tự hết hạn, một phép ước lượng sơ bộ:

\[
\text{live keys} \approx \text{new keys per second}\times \text{TTL seconds}
\]

\[
\text{dataset bytes} \approx \text{live keys}\times \text{average bytes per key and value}
\]

Đây chỉ là **ước lượng thô**: còn phụ thuộc cập nhật lặp, phân phối TTL, kích thước giá trị, key metadata, số index/collections khác, buffers, replication, fragmentation và cache hit patterns. Nếu key được refresh TTL liên tục, công thức theo tốc độ tạo key mới có thể không còn phù hợp.

Ví dụ minh họa: nếu có 2.000 key mới mỗi giây với TTL 300 giây thì khoảng 600.000 key đồng thời chưa hết hạn trong điều kiện ổn định đơn giản. Kích thước RAM thực tế phải đo bằng Redis ở workload đại diện, không tính bằng đúng `600.000 × JSON bytes` rồi đặt `maxmemory` sát mức đó.

### 11.3. Kích thước dữ liệu và bộ nhớ đột biến

Ngoài dataset ổn định, cần dự trù:

- Truy vấn lệnh có thể tạo giá trị lớn trong RAM.
- Copy-on-write khi tạo RDB snapshot/AOF rewrite, tùy môi trường.
- Buffer replication và client chậm nhận dữ liệu.
- Thời gian active expire xử lý nhiều key hết cùng lúc.
- Số connection, Lua scripts và các thao tác phức tạp.
- Overhead container, kernel và giới hạn `memory.max` của hạ tầng.

Cần có **headroom** để Redis sống trong giới hạn host/container. `maxmemory=100% RAM` có nguy cơ khiến process bị OOM killer trước khi cơ chế eviction cứu được hệ thống trong mọi tình huống.


## 12. Java với Lettuce: gắn TTL cùng thao tác ghi

**Lettuce** là Redis client Java hỗ trợ đồng bộ và bất đồng bộ. Với dữ liệu cache, một adapter có thể dùng `SETEX` hoặc `SET key value EX` để **ghi và gắn TTL trong một lệnh**, thay vì gọi `SET` rồi `EXPIRE`.

Ví dụ dùng Lettuce synchronous API:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

final class LettuceTtlExample {
    public static void main(String[] args) {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands =
                connection.sync();

            // SETEX: ghi giá trị và TTL trong một lệnh Redis.
            String result = commands.setex(
                "cache:product:42",
                120,
                "{\"price\":250000}"
            );

            System.out.println(result);       // Thường là "OK".
            System.out.println(
                commands.ttl("cache:product:42")
            );
            System.out.println(
                commands.get("cache:product:42")
            );
        } finally {
            client.shutdown();
        }
    }
}
```

Đoạn mã chỉ mang tính minh họa trên Redis local. Trong ứng dụng web chạy lâu, nên **quản lý một RedisClient/connection phù hợp ở tầng ứng dụng**, tận dụng kết nối/pool theo nhu cầu, không tạo mới client và kết nối mỗi HTTP request.

### 12.1. Đọc TTL và diễn giải ba trạng thái

Một hàm chẩn đoán có thể phân loại rõ:

```java
enum KeyExpiryState {
    MISSING,
    NO_EXPIRATION,
    EXPIRING
}

record KeyTtl(
    KeyExpiryState state,
    long secondsRemaining
) {}

final class TtlClassifier {
    static KeyTtl classify(Long ttl) {
        if (ttl == null) {
            throw new IllegalStateException(
                "No TTL result from Redis");
        }
        if (ttl == -2L) {
            return new KeyTtl(KeyExpiryState.MISSING, -2);
        }
        if (ttl == -1L) {
            return new KeyTtl(
                KeyExpiryState.NO_EXPIRATION, -1
            );
        }
        if (ttl >= 0) {
            return new KeyTtl(KeyExpiryState.EXPIRING, ttl);
        }
        throw new IllegalStateException(
            "Unexpected Redis TTL value: " + ttl);
    }
}
```

Không diễn giải `ttl <= 0` thành “đã hết hạn”: `TTL=0` có thể nghĩa là key còn sống nhưng dưới một giây theo phép đo giây, còn `-1` là key **không có hạn**, hoàn toàn ngược ý nghĩa.

Trong logic nghiệp vụ, `MISSING` cũng không nói vì sao key mất. Nếu dùng cache, hãy đọc lại nguồn chính; nếu key là bằng chứng thanh toán/idempotency, việc thiếu key có thể phải dẫn tới nhánh **chưa thể xác minh** chứ không được coi là “thao tác chưa từng được thực hiện”.

### 12.2. Timeout của lệnh `SETEX` không chứng minh key chưa được ghi

Giả sử server xử lý `SETEX` xong, nhưng response bị mất. Lettuce có thể báo timeout ở phía Java, trong khi key và TTL thực tế đã tồn tại.

Với cache tái tạo được, ghi lại cùng value/TTL thường có thể chấp nhận theo hợp đồng độ mới. Nhưng với biến đếm, token một lần, receipt hoặc thao tác có side effect, không được retry mù chỉ từ lỗi socket. Cần idempotency và đối soát ở nguồn thích hợp.

Nếu dùng Redis Cluster, key cần được định tuyến đúng hash slot theo driver; một script thao tác nhiều key phải tuân theo ràng buộc **các key liên quan cùng slot**. Không ghép chuỗi nhiều lệnh rồi mặc định chúng trở thành một transaction nguyên tử.

## 13. Spring Data Redis: TTL trong adapter

Spring Data Redis cung cấp `StringRedisTemplate` và `RedisTemplate`, giúp tầng ứng dụng dùng API Java thay cho Redis CLI.

Ví dụ adapter đơn giản cho cache trạng thái giao hàng:

```java
import java.time.Duration;
import java.util.Optional;
import java.util.concurrent.TimeUnit;

import org.springframework.data.redis.core.StringRedisTemplate;

final class ShipmentStatusCache {
    private static final Duration CACHE_TTL =
        Duration.ofMinutes(3);

    private final StringRedisTemplate redis;

    ShipmentStatusCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    Optional<String> find(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return Optional.ofNullable(
            redis.opsForValue().get(
                key(authenticatedTenantId, shipmentId)
            )
        );
    }

    void put(
        String authenticatedTenantId,
        String shipmentId,
        String status
    ) {
        redis.opsForValue().set(
            key(authenticatedTenantId, shipmentId),
            status,
            CACHE_TTL
        );
    }

    Long ttlSeconds(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return redis.getExpire(
            key(authenticatedTenantId, shipmentId),
            TimeUnit.SECONDS
        );
    }

    Boolean invalidate(
        String authenticatedTenantId,
        String shipmentId
    ) {
        return redis.delete(
            key(authenticatedTenantId, shipmentId)
        );
    }

    private static String key(String tenantId, String id) {
        // Production: validate/encode key segments to avoid
        // collisions, delimiter ambiguity and unbounded keys.
        return "tracking:" + tenantId + ":" + id;
    }
}
```

`opsForValue().set(key, status, CACHE_TTL)` sử dụng thao tác được Spring Data Redis thực thi với expiration theo hợp đồng của client; **không tách thủ công thành hai lệnh SET rồi EXPIRE**.

Cần chú ý:

- `authenticatedTenantId` phải đến từ security context đã kiểm tra, không tin vào query parameter bất kỳ.
- `status` ở ví dụ là string; hệ thống thật có thể cần lưu cả `version`, `updatedAt` hoặc một DTO có codec ổn định.
- Key name nên không chứa PII, token nhạy cảm hoặc dữ liệu có thể tạo key dài vô hạn; giới hạn/ký hiệu/encode từng segment.
- `redis.getExpire()` có thể trả `null` hoặc ném exception tùy API/trạng thái kết nối; không đồng nhất lỗi hạ tầng với key thiếu.
- `delete` trả `false` nếu key không bị xóa trong thao tác đang xét; nó không chứng minh dữ liệu nguồn nghiệp vụ chưa tồn tại.
- TTL ba phút ở ví dụ là **giá trị minh họa**, phải xác định qua yêu cầu độ mới/khả dụng.

### 13.1. Cache-aside ở tầng ứng dụng

Tình huống cơ bản:

```java
import java.util.Optional;

interface AuthoritativeShipmentStore {
    Optional<String> readStatus(String tenantId, String id);
}

final class ShipmentTrackingService {
    private final ShipmentStatusCache cache;
    private final AuthoritativeShipmentStore source;

    ShipmentTrackingService(
        ShipmentStatusCache cache,
        AuthoritativeShipmentStore source
    ) {
        this.cache = cache;
        this.source = source;
    }

    Optional<String> trackingStatus(String tenantId, String id) {
        Optional<String> cached = cache.find(tenantId, id);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<String> actual =
            source.readStatus(tenantId, id);

        actual.ifPresent(value ->
            cache.put(tenantId, id, value));

        return actual;
    }
}
```

Đây là **cache-aside tối giản**, đúng với màn hình chấp nhận một mức eventual consistency. Nó chưa xử lý race condition giữa cache miss/DB read và cập nhật dữ liệu, không có negative caching hoặc single-flight, cũng chưa phân loại timeout/connection failure của Redis.

Không dùng đoạn code này để quyết định **hoàn tiền**, **chuyển trạng thái**, **kiểm tra số dư** nếu cache cũ không được phép ảnh hưởng hành động. Các đường đọc có yêu cầu read-your-writes hoặc kiểm tra điều kiện giao dịch phải dùng nguồn và chính sách phù hợp.

### 13.2. Dùng Spring Cache có TTL theo cache name

Khi ứng dụng sử dụng `@Cacheable`, có thể cấu hình TTL theo từng cache:

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class RedisCachePolicy {

    @Bean
    RedisCacheManager redisCacheManager(
        RedisConnectionFactory factory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

Đây là cấu hình minh họa một TTL mặc định. Trong production, cần xác định serializer cho key/value với schema version, bảo vệ dữ liệu nhạy cảm, cache prefix theo tenant và cách invalidate. Serializer mặc định của một hệ thống có thể không phù hợp với khả năng đọc qua các phiên bản hoặc yêu cầu bảo mật; không nên mặc định rằng annotation tự an toàn.

### 13.3. `@Cacheable` và TTL không biến projection thành nguồn mới nhất

Một phương thức:

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCards",
    key = "#tenantId + ':' + #productId"
)
public ProductCard loadProduct(
    String tenantId, String productId
) {
    return productSource.find(tenantId, productId);
}
```

có thể đọc từ cache trong thời hạn TTL. Nhưng:

- Khi sản phẩm đổi giá, kết quả đã cache có thể cũ cho đến khi invalidation/refresh.
- `@CacheEvict` sau lệnh update không tự giải quyết mọi race với giao dịch nguồn chưa commit hoặc các request đang đọc song song.
- TTL do cấu hình cache đặt có thể khác TTL một đoạn code `StringRedisTemplate` ghi trực tiếp vào cùng key.
- Nếu đa tenant, key phải bao gồm scope và quyền đọc; cache không phải cơ chế phân quyền.
- Khi Spring Cache được bật **time-to-idle** ở phiên bản hỗ trợ, cách đọc có thể refresh hạn qua `GETEX`; phải hiểu khác biệt so với TTL cố định.

Chỉ chọn `@Cacheable` khi method phù hợp với cache semantics và kết quả được phép stale trong khoảng/chính sách đã công bố.

## 14. Thời hạn cache cần có chiến lược refresh và invalidation

Một chính sách cache hoàn chỉnh có ít nhất bốn quyết định:

1. **Khi nào tạo key?** Cache-aside trên miss, preload hoặc write-through.
2. **Khi nào hết hạn?** TTL cố định, sliding expiration hay absolute deadline.
3. **Khi nào vô hiệu trước TTL?** Khi dữ liệu nguồn thay đổi, schema mới hoặc quyền bị thu hồi.
4. **Làm gì sau miss/error?** Đọc source, trả giá trị stale đã chứng minh đủ điều kiện, chờ có deadline, hoặc trả lỗi.

Một kiến trúc điển hình:

```mermaid
flowchart TD
    REQ[Java API tracking request] --> CACHE[(Redis cache)]
    CACHE -->|Hit| POLICY{Fresh enough for this use case?}
    POLICY -->|Yes| OUT[Return cached result]
    POLICY -->|No or unverifiable| SOURCE[(Authoritative database)]
    CACHE -->|Miss / expired / evicted| SOURCE
    SOURCE -->|Read succeeds| PUT[SET with TTL and version]
    PUT --> OUT
    SOURCE -->|Timeout/error| ERR[Controlled error or approved fallback]
    WRITE[Authoritative update] --> EVENT[Outbox / change event]
    EVENT --> INVALIDATE[Invalidate/refresh cache]
    INVALIDATE --> CACHE
```

Với một dịch vụ yêu cầu đọc trạng thái vừa thay đổi chính xác, có thể **bỏ qua cache** hoặc yêu cầu `version >= minVersion` từ nguồn đủ điều kiện. TTL **không thay** read preference/read concern/causal context của MongoDB, consistency level của Cassandra hoặc bookmarks ở Neo4j.

### 14.1. Race condition: invalidation xong mà cache lại chứa bản cũ

Xem timeline:

```text
t0  Thread A: Redis cache miss cho order 101.
t1  Thread A: đọc MongoDB -> status=IN_TRANSIT, version=7.
t2  Thread B: cập nhật MongoDB -> DELIVERED, version=8.
t3  Thread B: xóa cache order 101 (invalidation).
t4  Thread A: SET cache order 101 = IN_TRANSIT, version=7, EX 300.
t5  Thread C: đọc cache và thấy version=7 (cũ).
```

Ở `t4`, cache chứa bản cũ **sau khi đã invalidation thành công**. TTL 300 giây chỉ giới hạn thời gian tồn tại của dữ liệu cũ, không sửa được race. Đây là lỗi kinh điển khi có cache fill cạnh tranh với update.

Các hướng giảm rủi ro:

- Cache record có **version nguồn**, chỉ cho ghi nếu không thấp hơn version hiện tại theo một thao tác đồng bộ phù hợp.
- Dùng cơ chế invalidation/refresh dựa trên event có sequence và chống event cũ ghi đè.
- Với use case nhạy cảm, không lấy cache làm nguồn quyết định; đọc từ nguồn có thẩm quyền.
- Dùng thao tác cập nhật có điều kiện/atomic trên Redis nếu cache cần giữ version; phải xem xét TTL và khi key bị evict, vì mất version cũng mất hàng rào so sánh.
- Kiểm thử đúng lịch interleaving A/B và dữ liệu thay đổi nhanh, không chỉ test cache miss đơn.

Một giải pháp double-delete không có bằng chứng đồng bộ vẫn có cửa sổ race và chưa chắc đáp ứng mọi cam kết consistency.

### 14.2. Cache stampede và thundering herd

Khi một key nóng hết hạn, nhiều request đồng thời nhận miss:

```text
1000 requests --> GET hot-key --> nil
              --> 1000 queries to authoritative database
              --> database overload / timeout
```

Điều này gọi là **cache stampede**. Một TTL rất ngắn có thể làm miss thường xuyên; TTL giống nhau cho hàng trăm nghìn key có thể tạo **cache avalanche** khi chúng hết hạn đồng loạt.

Các giải pháp thường dùng:

- **TTL jitter**: phân tán thời điểm hết hạn trong phạm vi ngân sách độ mới cho phép.
- **Single-flight/request coalescing** trong một process hoặc across instances nếu có cơ chế đồng bộ đáng tin.
- **Prewarming** hoặc refresh chủ động các key nóng trước khi hết TTL.
- **Stale-while-revalidate** nếu nghiệp vụ cho phép trả dữ liệu đã cũ trong thời gian ngắn, có giới hạn cứng.
- **Negative caching** cho kết quả không tìm thấy, với TTL ngắn và invalidation khi nguồn có dữ liệu mới.
- **Rate limit/bulkhead** cho cache refill, tránh dồn tải về nguồn chính khi Redis lỗi.
- **Graceful degradation**: khi source và cache đều không đáp ứng, trả lỗi rõ ràng thay vì bịa kết quả.

### 14.3. TTL jitter không được vượt ngân sách độ mới

Nếu cache có TTL tối đa cho phép 300 giây, đừng thêm ngẫu nhiên `0..60` giây vào TTL rồi vẫn tuyên bố “không quá 5 phút”. Có thể giảm TTL ngẫu nhiên trong cửa sổ được phép:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

final class CacheTtlPolicy {
    static Duration nextTtl() {
        long maxSeconds = 300;
        long reduceBy = ThreadLocalRandom.current()
            .nextLong(0, 61);
        return Duration.ofSeconds(
            maxSeconds - reduceBy); // 240..300 seconds.
    }
}
```

Jitter **không làm dữ liệu mới hơn** nếu dữ liệu nạp vào cache vốn đã stale. Nó chỉ làm giảm xác suất nhiều key cùng hết hạn và chia tải refresh.

### 14.4. Negative caching cần giới hạn và kiểm tra quyền

Nếu người dùng truy vấn một sản phẩm không tồn tại, cache sentinel `NOT_FOUND` trong vài giây có thể giảm số lần query vô ích khi nhiều request lặp. Nhưng:

- Sản phẩm có thể được tạo ngay sau đó; cache negative phải có TTL ngắn hoặc invalidation.
- `NOT_FOUND` phải phân biệt với lỗi database timeout, lỗi quyền và lỗi mapping.
- Với môi trường đa tenant, không dùng chung negative key giữa các tenant nếu điều đó làm lộ sự tồn tại hoặc ngăn truy cập sai.
- Không cache một ngoại lệ kết nối như kết quả “không tồn tại”.

Một cache miss hoặc kết quả negative **không được dùng làm bằng chứng thao tác ghi trước đó chưa commit**.

### 14.5. Khóa làm mới cache chỉ giải quyết cạnh tranh hiệu năng

Một lock ngắn hạn thường dùng:

```redis
SET lock:cache:product:42 "random-owner-token" NX PX 3000
```

`NX` giúp chỉ một request tạo lock nếu key chưa tồn tại, `PX` giới hạn thời gian lock trong ví dụ. Khi release, phải kiểm tra owner token rồi xóa atomically (ví dụ Lua script so sánh giá trị) để không xóa lock của request khác đã nhận sau khi lock cũ hết hạn.

```lua
-- KEYS[1] = lock key, ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Cơ chế này là **tối ưu cache refill**: nếu lock hết hạn sớm, có thể có hai request cùng tải nguồn. Không dùng mẫu lock đơn giản này làm bằng chứng duy nhất cho một transaction tài chính exactly-once hoặc thao tác cần fencing trong hạ tầng phân tán.

## 15. Eviction và persistence/replication xử lý hai rủi ro khác nhau

Dữ liệu Redis có thể được bảo vệ trước restart bằng RDB hoặc AOF tùy cấu hình, và có thể được sao chép tới replica. Những cơ chế đó **không tự cấm eviction**.

| Cơ chế | Bảo vệ hoặc quản lý điều gì? | Điều nó không thay thế |
| --- | --- | --- |
| TTL | Quy định giá trị còn hợp lệ bao lâu | Độ mới so với nguồn, durability, quyền truy cập |
| Eviction policy | Quyết định key nào có thể bỏ khi thiếu RAM | Sao lưu/khôi phục, hạn nghiệp vụ |
| RDB snapshot | Khả năng tái tạo trạng thái từ snapshot theo chu kỳ | Mọi ghi mới nhất, dữ liệu bị xóa nhầm sau snapshot |
| AOF | Nhật ký ghi để tái lập state theo chế độ fsync | Bản sao ngoài failure domain, tuyệt đối không mất ghi |
| Replication | Có bản sao phục vụ HA/read trong điều kiện cho phép | Backup độc lập, ngữ nghĩa strong consistency tự động |
| Backup/restore | Phục hồi sau mất dữ liệu hoặc thao tác sai | Độ sẵn sàng tức thời, giới hạn memory trên node đang chạy |

Nếu Redis lưu cache sản phẩm tái tạo được, việc mất cache sau failover có thể chấp nhận, nhưng **cache stampede sau failover** cần được chuẩn bị. Nếu Redis lưu session hoặc receipt, phải xem xét RPO/RTO và tính bền của dữ liệu tại lúc ACK; eviction và TTL phải tuân thủ ràng buộc dữ liệu.

### 15.1. `WAIT` không đảm bảo một key không bị evict

`WAIT` hỗ trợ chờ sự xác nhận replication theo điều kiện lệnh Redis và kết nối, còn `WAITAOF` ở các phiên bản hỗ trợ có ngữ nghĩa chờ điều kiện AOF. Những cơ chế này **không cấm** `allkeys-lru` loại bỏ key khi Redis đầy.

Không lẫn **đã được replica nhận** với **được giữ lại theo vòng đời**, và cũng không tự xem replica acknowledgment là fsync trên mọi node. Một hệ thống trả ACK mạnh hơn nhưng policy vẫn cho eviction receipt quan trọng có thể làm mất khả năng retry đúng sau đó.

### 15.2. Failover khi key còn TTL

Redis thường lưu deadline expiration để khi phục hồi từ persistence hoặc replication, key vẫn bị xét theo hạn tương ứng chứ không mặc định được thêm lại toàn bộ TTL từ lúc restart.

Cần kiểm thử:

1. Ghi một key TTL 120 giây.
2. Đọc TTL trước khi tạo sự cố.
3. Đổi vai trò/restart có kiểm soát trong môi trường test.
4. Đọc key và TTL sau phục hồi.
5. Kiểm tra key không “sống lại vô hạn” hoặc bị reset TTL sai hợp đồng.
6. Với mất ghi chưa bền, ghi nhận rõ đó là rủi ro durability chứ không tự gắn nhãn “expired”.

Đồng hồ node và trạng thái replication ảnh hưởng kết quả thực tế. Không dùng một lần failover thành công để suy rằng mọi policy/bản sao giữ TTL y hệt trong mọi sự cố.

## 16. Redis Cluster, nhiều tenant và giới hạn bộ nhớ theo node

Trong Redis Cluster, dữ liệu được chia theo hash slot lên các master/node. Mỗi node quản lý bộ nhớ và eviction theo cấu hình của nó. Vì vậy:

- Một shard có hot keys/dataset lớn có thể chịu memory pressure dù tổng RAM trên cả cluster còn dư.
- Key tenant A và tenant B có thể nằm trên cùng node; `allkeys-lru` không biết tenant nào có nghiệp vụ quan trọng hơn.
- Một `maxmemory-policy` thống nhất trên toàn cluster là **mục tiêu quản trị cấu hình** cần kiểm chứng từng node, không phải cơ chế tự phân loại key theo giá trị.
- Những Lua scripts hoặc giao dịch nhiều key phải tuân thủ giới hạn hash slot.
- Rebalancing, failover và eviction nên được quan sát theo node, không chỉ trung bình toàn cluster.

Nếu cần một cache cho dữ liệu có TTL ngắn và một store cho receipt không được phép evict, dùng **deployment riêng hoặc kiến trúc lưu trữ có phân tách rõ** thường dễ bảo vệ hơn việc đặt tiền tố key khác nhau trong cùng một memory pool.

### 16.1. Không nhầm giới hạn bộ nhớ của container và `maxmemory`

Nếu container bị giới hạn bộ nhớ, hãy dành headroom cho Redis overhead, fragmentation, snapshot copy-on-write, buffers và process khác. Khi OS/container kill process do vượt RAM, chuyện đã xảy ra **ngoài** cơ chế eviction logic của Redis. `maxmemory` là công cụ quản lý dataset và memory usage theo cách tính Redis; nó không tự đảm bảo RSS dưới container limit trong mọi thời điểm.

Đồng thời, nếu Redis bật `noeviction`, ứng dụng phải có đường xử lý **OOM write failures**. Đây là một phần thiết kế availability, không nên để lỗi bị chuyển thành cache miss rồi truy vấn DB vô hạn.

## 17. Quan sát expiration và eviction trong vận hành

Nên xây dashboard theo **từng Redis instance/node, cache namespace và use case**, trong giới hạn metric có thể thu được.

Các phép đo:

| Metric hoặc tín hiệu | Câu hỏi |
| --- | --- |
| `expired_keys` / tốc độ tăng | Bao nhiêu key hết hạn hợp lệ do TTL? Có đột biến đồng thời không? |
| `evicted_keys` / tốc độ tăng | Redis có loại key vì thiếu RAM? Policy có đúng loại workload không? |
| `keyspace_hits/misses` | Tỷ lệ cache hit thay đổi thế nào trước/sau eviction? |
| `used_memory` so với `maxmemory` | Dataset đã chạm ngưỡng gây eviction/ OOM chưa? |
| `used_memory_rss` / fragmentation | Có overhead hoặc fragmentation ngoài dự kiến không? |
| `instantaneous_ops_per_sec` | Tải redis có tăng do miss/refill hoặc script không? |
| Latency `p95/p99` | Expire storm hoặc bộ nhớ gây ảnh hưởng tail latency không? |
| Lỗi OOM | Lệnh ghi bị từ chối trong `noeviction`/`volatile-*`? |
| Load/timeout nguồn có thẩm quyền | Cache miss đang khuếch đại lưu lượng nguồn chính không? |
| TTL histogram (mẫu có kiểm soát) | Có key đáng ra phải hết hạn nhưng đang `TTL=-1` không? |
| `connected_clients` / client buffers | Client chậm và output buffer có tạo pressure không? |
| Replication/persistence state | Cache miss do failover/mất dữ liệu hay eviction? |

`INFO stats` và `INFO memory` hỗ trợ quan sát nhưng số field chính xác có thể khác theo phiên bản Redis. Kiểm tra lệnh/metric theo deployment.

### 17.1. Cảnh báo đúng nguyên nhân

Một số tình huống:

- **`evicted_keys` tăng mạnh, hits giảm, DB traffic tăng:** khả năng memory pressure/eviction đang làm giảm cache effectiveness.
- **`expired_keys` tăng theo chu kỳ mỗi giờ, DB traffic cùng tăng:** có thể nhiều key được tạo cùng lúc với TTL giống nhau; đánh giá jitter/prewarm.
- **`used_memory` gần `maxmemory`, write OOM tăng, evicted_keys=0:** policy có thể noeviction hoặc volatile nhưng thiếu key có TTL.
- **`TTL=-1` cho cache keys vốn phải có 5 phút:** có thể một đường ghi `SET` đã làm mất expiration hoặc migration tạo key không TTL.
- **RSS cao nhưng used_memory giảm:** có thể liên quan fragmentation/allocator; không nhất thiết expired key vẫn đọc được.
- **Key miss tăng sau failover:** xem replica replication lag và persistence, không tự kết luận TTL quá ngắn.

Không gắn toàn bộ key name, user ID hoặc token nhạy cảm thành label metric vì cardinality cao và rủi ro lộ thông tin. Có thể log mẫu có kiểm soát để điều tra.

### 17.2. Khi nào cần điều chỉnh TTL và policy?

Thay cấu hình dựa trên kết quả có thể đo:

1. Xác định KPI: cache hit ratio, DB QPS, p95/p99, RAM, lỗi OOM và số key bị evict.
2. Đo baseline theo tải và thời điểm cao điểm.
3. Thử thay TTL/jitter hoặc policy trong môi trường đại diện.
4. So sánh không chỉ Redis latency mà cả nguồn dữ liệu chính và chất lượng dữ liệu trả về.
5. Đánh giá khả năng mất key quan trọng, sự cố failover, CPU và chi phí RAM.
6. Rollout có kiểm soát và có đường hoàn nguyên.

Không chọn `allkeys-lfu` chỉ vì nghe tối ưu hơn LRU. Redis dùng cơ chế xấp xỉ; hiệu quả phụ thuộc phân phối truy cập thực tế, kích thước item và thời điểm hotness thay đổi.

## 18. Ma trận kiểm thử TTL, eviction và các trường hợp lỗi

Bộ test phải bao gồm **ngữ nghĩa key**, **hiệu năng khi thiếu RAM**, **khả năng phục hồi** và **tính đúng nghiệp vụ**. Nên chạy với Redis disposable/test cluster thay vì thay `CONFIG SET maxmemory` trên hệ thống production.

| ID | Thí nghiệm | Điều cần xác minh |
| --- | --- | --- |
| T1 | `SET key EX 2` rồi `TTL` | Có TTL dương/không âm phù hợp, cuối cùng `GET=nil` |
| T2 | `SET key` không kèm TTL | `TTL=-1` |
| T3 | `PERSIST` trên key còn sống | Expiration bị gỡ, key vẫn có value |
| T4 | `DEL` một key | `TTL=-2`, không suy nguyên nhân từ kết quả đó |
| T5 | Ghi `SET EX` rồi thay bằng `SET` thường | TTL cũ bị mất; test phát hiện regression |
| T6 | Ghi `SET EX` rồi `SET KEEPTTL` | TTL không bị reset/loại bỏ |
| T7 | `HSET` trên hash có TTL | TTL key được giữ theo ngữ nghĩa lệnh |
| T8 | `GETEX EX` trên session | TTL được gia hạn theo sliding policy; có giới hạn tuyệt đối riêng |
| T9 | Có nhiều key hết hạn đồng thời | Read không trả key expired; đo expire storm/latency |
| T10 | `noeviction` với RAM bị giới hạn | Lệnh tăng bộ nhớ có thể báo OOM; expired keys vẫn hết hạn |
| T11 | `allkeys-lru` chịu memory pressure | `evicted_keys` tăng, có thể mất key không TTL |
| T12 | `volatile-lru` nhưng không key nào có TTL | Có thể OOM dù policy tên LRU |
| T13 | `volatile-ttl` nhiều TTL khác nhau | Quan sát ưu tiên key gần hạn; không khẳng định exact global ordering |
| T14 | `allkeys-lfu` có hot/cold keys | Đo hit ratio so LRU dưới tải lệch |
| T15 | Cache miss 500 request cùng lúc | Tải nguồn, latency và hiệu quả single-flight/jitter |
| T16 | Cache fill old version sau invalidation new version | Không cho cache cũ phá read-your-writes của use case quan trọng |
| T17 | Redis restart/failover khi key còn TTL | TTL hợp đồng vẫn hợp lý theo cơ chế lưu bền/replication |
| T18 | AOF/RDB không bảo vệ một ghi vừa ACK | Phân biệt mất dữ liệu do crash và eviction |
| T19 | Key receipt/idempotency trong workload cache | Không được evict nếu đây là bằng chứng cần giữ |
| T20 | TTL của Sorted Set chứa nhiều sự kiện | Cả key hết hạn, không tự hết hạn mỗi member |
| T21 | `ZREMRANGEBYSCORE` theo ngưỡng | Member cũ bị trim đúng, member mới còn |
| T22 | Keyspace notification `expired` đến muộn/mất | Workflow quan trọng không phụ thuộc notification duy nhất |
| T23 | Nhập payload rất lớn, client chậm | RAM overhead, buffer và giới hạn container vẫn an toàn |
| T24 | Redis Cluster phân bố skewed hot keys | Theo dõi mỗi shard thay vì nhìn tổng toàn cluster |

### 18.1. Kiểm thử expiration không phụ thuộc chính xác millisecond

Ví dụ pseudocode Java:

```java
void keyEventuallyExpires(RedisCommands<String, String> redis)
    throws InterruptedException {

    redis.setex("test:short-lived", 2, "ok");
    assert "ok".equals(redis.get("test:short-lived"));

    long deadlineNanos =
        System.nanoTime() +
        java.util.concurrent.TimeUnit.SECONDS.toNanos(6);

    while (System.nanoTime() < deadlineNanos) {
        if (redis.get("test:short-lived") == null) {
            return; // Logical expiration observed.
        }
        Thread.sleep(50);
    }
    throw new AssertionError("Expected key to expire");
}
```

Trong Java, `assert` chỉ hoạt động khi bật assertions `-ea`; với test thật dùng JUnit/AssertJ. Thời gian chờ sáu giây là minh họa để tránh flaky test dưới tải nhỏ; phải chạy trong môi trường đã được kiểm soát về đồng hồ và Redis. Không kiểm tra một mốc chính xác 2.000 ms rồi kết luận lỗi nếu scheduler/độ trễ khác.

### 18.2. Kiểm thử policy memory-pressure phải dùng Redis riêng

Một thí nghiệm eviction cần Redis dành riêng cho test, với giới hạn `maxmemory` đủ để process khởi động nhưng thấp hơn tổng dataset sẽ nạp. Kịch bản:

1. Chạy một instance Redis disposable, không có dữ liệu người dùng.
2. Thiết lập `maxmemory` và `maxmemory-policy` được chọn cho thí nghiệm.
3. Ghi trước một tập key có TTL và một tập key không TTL, với payload kiểm soát.
4. Tăng tải đến khi xảy ra eviction hoặc OOM.
5. Ghi `INFO stats`, `INFO memory`, `TTL` và kết quả `GET`.
6. So sánh `allkeys-*`, `volatile-*` và `noeviction` qua từng lần reset môi trường.
7. Đo cả kết quả nghiệp vụ khi key cần giữ bị mất; không chỉ metric Redis.

Không dùng `KEYS *` trên production để tìm key nào bị evict: bản thân key đã evict không còn trong keyspace. Có thể dùng bộ dữ liệu test có danh sách key nguồn để đối chiếu; trong production cần metrics/log/audit phù hợp nếu phải truy dấu từng key.

### 18.3. Khi gặp lỗi OOM, ứng dụng nên phản ứng thế nào?

Nếu Redis chỉ là cache, một write OOM có thể được phép **bỏ qua thao tác cache fill** nhưng vẫn trả kết quả đọc từ nguồn, với metric/cảnh báo; không để lỗi cache làm thay đổi kết quả nghiệp vụ khi có nguồn còn hoạt động.

Nếu Redis là nơi duy nhất ghi nhận một state quan trọng, **không thể coi OOM write failure là thành công**. API phải báo lỗi có căn cứ hoặc kết quả chưa xác định tùy giai đoạn gửi/nhận, bảo vệ idempotency và tránh thực hiện hiệu ứng tiếp theo dựa trên giả định ghi đã được lưu.

Nếu một command ghi MongoDB thành công nhưng bước cập nhật cache Redis bị OOM, trạng thái đúng có thể là **source committed, cache update failed**, cần invalidation/replay để hội tụ. Không rollback nghiệp vụ bằng cách tuyên bố MongoDB write thất bại chỉ vì Redis cache đầy.

## 19. Những anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `SET` rồi `EXPIRE` tách rời cho OTP/session | Lỗi giữa hai lệnh tạo key không TTL | Ghi `SET ... EX/PX` atomically |
| Update cache bằng `SET` không có TTL | Key sống vô hạn ngoài ý định | Đặt TTL mới hoặc dùng `KEEPTTL` có chủ đích |
| Coi `TTL=-1` là hết hạn | Key thực ra đang sống không có expiry | Phân loại -1/-2/giá trị không âm |
| Dựa vào keyspace expired event để chuyển tiền | Event đến muộn/mất, không có replay | Durable workflow, scheduler và trạng thái nguồn |
| Dùng Redis TTL làm bằng chứng freshness | Key vẫn còn nhưng dữ liệu có thể cũ | Version/invalidation/nguồn có thẩm quyền |
| Dùng `volatile-lru` cho cache không TTL | Không có ứng viên eviction, OOM | allkeys policy nếu được phép evict hoặc gắn TTL hợp lệ |
| Dùng `allkeys-lru` cho idempotency receipt duy nhất | Marker có thể mất trước retry | Lưu receipt bền hoặc tách workload |
| Nghĩ `noeviction` cấm mọi loại mất key | TTL/DEL/crash vẫn xảy ra | Tách expiration, durability và eviction |
| Tăng TTL để “giải quyết” mọi cache miss | Tăng stale data và áp lực RAM | Đo source QPS, freshness, capacity và policy |
| Cùng TTL cho toàn bộ key tạo theo batch | Hết hạn đồng loạt, cache avalanche | TTL jitter/prewarm trong ngân sách độ mới |
| Cache miss -> mọi request cùng đọc nguồn | Stampede làm quá tải DB | Single-flight, giới hạn đồng thời, prewarm |
| Negative-cache một DB timeout | Sai “không tồn tại”, che lỗi vận hành | Chỉ cache kết quả not-found xác định |
| Gắn TTL cho Stream chứa job đang chờ | Có thể mất cả stream trước khi job xử lý | Retention/ack/checkpoint theo workflow |
| Nghĩ Sorted Set member có TTL riêng | Member cũ còn đến khi trim toàn key | Trim theo score hoặc mô hình khác |
| Chỉ xem `used_memory` mà bỏ RSS/buffers | Container vẫn có nguy cơ OOM killer | Headroom, theo dõi RSS/replication buffers |
| Dùng một policy cho mọi tenant và loại dữ liệu | Eviction không phân biệt độ quan trọng | Tách Redis deployment và giới hạn workload |
| Trả cache miss khi Redis timeout | Che lỗi hệ thống, tạo tải nguồn đột biến | Fallback theo policy, observability và deadline |
| Retry cache/transaction không idempotent sau timeout | Có thể lặp side effect | Operation ID, đối soát và nguyên tử phù hợp |

## 20. Bài thực hành: thiết kế Redis cho hệ thống giao vận

Một ứng dụng Java dùng MongoDB làm **nguồn có thẩm quyền** lưu đơn hàng, Redis phục vụ cache, Cassandra giữ lịch sử sự kiện và Neo4j làm projection quan hệ. Có ba nhu cầu Redis khác nhau:

1. **Tracking cache**: trạng thái đơn giao cho khách; dữ liệu có thể trễ trong một ngân sách nhất định và tái tạo từ MongoDB.
2. **OTP/session**: có thời hạn hết hiệu lực rõ, không được sống vô hạn nếu lệnh gắn TTL thất bại.
3. **Idempotency receipt**: dùng để nhận biết một yêu cầu hoàn tiền đã được áp dụng; không được biến mất chỉ vì bộ nhớ cache đầy.

Môi trường có Redis Cluster, 4 master và một đợt cao điểm tạo hàng trăm nghìn key cùng lúc.

**Nhiệm vụ:**

1. Xác định Redis có phải là nguồn có thẩm quyền cho từng loại key hay không, hậu quả khi mất key và nguồn khôi phục.
2. Chọn TTL và policy cho tracking cache; giải thích vì sao `allkeys-lru` hoặc `allkeys-lfu` có thể phù hợp khi **toàn bộ key** trong instance tái tạo được.
3. Thiết kế key và ghi OTP bằng một lệnh `SET ... EX`; cần thêm hạn tuyệt đối hay không?
4. Giải thích vì sao idempotency receipt không nên được lưu chung dưới `allkeys-lru` nếu đó là bằng chứng duy nhất; đề xuất nguồn bền và retention đủ dài.
5. Viết `ShipmentStatusCache` bằng Spring Data Redis hoặc Lettuce, có `get`, `set with TTL`, `TTL` và `invalidate`.
6. Chứng minh race cache fill cũ sau invalidation; đề xuất version/nguồn đọc phù hợp cho màn hình xác nhận giao hàng.
7. Đo `expired_keys`, `evicted_keys`, cache hit/miss, used_memory/RSS, p95/p99, OOM và tải MongoDB khi cache gặp sự cố.
8. Xây test với `noeviction`, `volatile-lru`, `allkeys-lru` và `volatile-ttl` trên Redis disposable, chỉ rõ tập key nào có thể bị bỏ.
9. Giải thích vì sao `EXPIRE` trên Stream hoặc Sorted Set không phải TTL riêng cho mỗi event.
10. Đề xuất cách tránh avalanche khi hàng nghìn key có cùng hạn, mà không vượt ngân sách staleness.
11. Chạy thử failover trong môi trường kiểm soát, kiểm tra TTL còn lại và phân biệt mất ghi chưa bền với expiry.
12. Nếu Redis cache OOM nhưng MongoDB đã commit, ứng dụng sẽ báo kết quả nghiệp vụ và xử lý invalidation tiếp theo thế nào?

**Tiêu chí đánh giá:** lời giải phải tách đúng **lý do key biến mất**, **ngữ nghĩa thời gian sống**, **điều kiện memory pressure**, **rủi ro dữ liệu không thể tái tạo**, và **chiến lược xử lý lỗi**. Không có cấu hình duy nhất áp dụng cho cả cache, OTP và idempotency receipt.

## 21. Checklist trước khi triển khai TTL và eviction trong Redis

1. **Phân loại dữ liệu:** key nào có thể mất/rebuild, key nào là state duy nhất hay bằng chứng nghiệp vụ?
2. **Định nghĩa TTL chính xác:** fixed TTL, sliding, absolute deadline hay không expire? Có thời hạn tối đa không?
3. **Đặt TTL atomically:** dùng `SET EX/PX` hoặc API tương đương, không để cửa sổ SET rồi EXPIRE khi cần bảo đảm.
4. **Kiểm tra refresh:** `SET` có làm mất TTL? Có dùng `KEEPTTL` đúng ý nghĩa không?
5. **Hiểu `TTL -1/-2`:** không có expiry khác với key mất.
6. **Biết phạm vi TTL:** key-level cho String/Hash/List/Set/ZSet/Stream, ngoại lệ hash field expiry ở phiên bản hỗ trợ.
7. **Chọn policy đúng:** allkeys/volatile, LRU/LFU/random/TTL hoặc noeviction theo khả năng mất key.
8. **Không có key quan trọng bị evict:** tách instance/nguồn hoặc thay thiết kế trước khi bật allkeys.
9. **Dự trù bộ nhớ:** `maxmemory` có headroom cho allocator, buffers, snapshot và container limit.
10. **Phân biệt expiration và eviction:** metric `expired_keys` khác `evicted_keys`; theo dõi cả OOM.
11. **Không dựa vào expired notifications cho workflow bắt buộc:** có durable scheduler/event/đối soát.
12. **Cache freshness có chính sách riêng:** TTL không đủ cho read-your-writes; xem version/invalidation.
13. **Ngăn stampede/avalanche:** jitter, coalescing, prewarm, deadline và fallback có giới hạn.
14. **Có chiến lược failover và recovery:** RDB/AOF/replication không thay eviction/TTL và ngược lại.
15. **Test trên dữ liệu đại diện:** hot key, nhiều tenant, mảng/Stream, TTL đồng loạt, skew shard và lỗi mạng.
16. **Bảo mật key và metric:** không gắn PII/secret vào key prefix công khai hay label metrics, kiểm soát tenant và ACL.
17. **Ứng dụng xử lý miss và error khác nhau:** `nil` hợp lệ khác Redis timeout, OOM và lỗi parse dữ liệu.
18. **Đã xác nhận RPO/RTO nếu Redis là state quan trọng:** không dùng việc `SET OK` làm chứng cứ sống sót mọi lỗi.

**Kết luận:** TTL trả lời câu hỏi **“khóa còn hợp lệ đến khi nào?”**, còn eviction trả lời **“khi Redis thiếu RAM, khóa nào được phép bỏ?”**. Hai cơ chế độc lập với durability, replication và độ mới của nguồn nghiệp vụ. Một dịch vụ Java dùng Redis tốt sẽ **gắn TTL đúng cách, chọn `maxmemory-policy` theo khả năng mất dữ liệu, kiểm soát cache refresh, quan sát expiration/eviction và kiểm thử cả trường hợp key biến mất lẫn Redis từ chối ghi**.
