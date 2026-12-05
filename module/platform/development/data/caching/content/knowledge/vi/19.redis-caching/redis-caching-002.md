# Lựa chọn kiểu dữ liệu Redis cho một mục cache

## 1. Chọn cấu trúc theo thao tác truy cập, không chỉ theo hình dạng dữ liệu

Trong chương **Redis cho cache** của module **DATA_CACHING**, một quyết định tưởng nhỏ có ảnh hưởng lớn đến hiệu năng và tính đúng đắn: **một mục cache nên lưu dưới Redis String, Hash, Set, Sorted Set hay kiểu dữ liệu nào khác?**

Giả sử một trang thương mại điện tử cần lưu các thông tin:

- Snapshot chi tiết sản phẩm `P123`, có phiên bản và thời hạn hợp lệ.
- Một số thuộc tính sản phẩm được đọc và cập nhật riêng rẽ.
- Tập ID sản phẩm thuộc một danh mục.
- Danh sách top 20 sản phẩm theo điểm bán chạy.
- 100 sự kiện gần nhất của một feed.
- Một luồng thông báo thay đổi để nhiều service đồng bộ cache.

Chúng đều là **dữ liệu có thể được cache**, nhưng không có lý do gì để ép toàn bộ vào một loại Redis key. Câu hỏi không đơn thuần là “object Java thì dùng Redis Hash”; quan trọng hơn là:

1. Ứng dụng thường **đọc toàn bộ value** hay **một vài trường**?
2. Có cần **kiểm tra membership**, **xếp hạng**, **cắt trang** hoặc **duy trì thứ tự** không?
3. Cần **thay snapshot nguyên khối** hay **cập nhật nhiều field độc lập**?
4. TTL, eviction và invalidation áp dụng cho **cả key**, từng member hay từng logical item?
5. Khi có cập nhật đồng thời, thao tác nào phải **nguyên tử** và revision nào được coi là mới?
6. Dung lượng, cardinality và kích thước response có nằm trong ngân sách heap/mạng của ứng dụng không?

**Mục tiêu DATA_CACHING** là thiết kế cache giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Chọn kiểu dữ liệu phù hợp giúp giảm round trip, truyền đúng phần cần thiết và tránh thao tác đọc–sửa–ghi không cần thiết; chọn sai có thể tạo hot key, đẩy dữ liệu stale, hoặc khiến cache bị evict liên tục.

Sau bài, bạn sẽ:

- Nhận diện được các kiểu Redis chính và thao tác phù hợp với từng kiểu.
- Thiết kế logical key, physical key, TTL và chiến lược invalidation có phạm vi rõ.
- Phân biệt **String chứa JSON** với **Hash chứa các field** và hiểu khi nào cần RedisJSON (một khả năng/module riêng, không phải Redis core String).
- Chọn **Set** cho membership, **Sorted Set** cho thứ tự theo score, **List** cho dãy có thứ tự đơn giản và **Stream** cho log sự kiện có consumer/cursor.
- Tránh sai lầm về atomicity, revision, memory và cache stampede khi Redis làm L2 trong hệ Spring Boot/Caffeine.
- Thực hành lệnh Redis, Spring Data Redis, benchmark và kiểm thử lỗi.

## 2. Một logical cache item có thể dùng một hoặc nhiều Redis keys

Trước khi chọn type, cần phân biệt:

- **Logical cache item:** dữ liệu ứng dụng xem như một bản sao có vòng đời và tính đúng đắn riêng, ví dụ “chi tiết sản phẩm P123 của tenant 42”.
- **Physical Redis key:** tên key cụ thể có một Redis data type, giá trị và expiration policy.
- **Field/member/element:** phần tử nằm bên trong Hash, Set, Sorted Set, List hoặc Stream.
- **Cache region/namespace:** nhóm keys có schema, TTL, ownership và invalidation policy chung.

Ví dụ logical item là sản phẩm `P123`:

~~~text
Logical item: ProductDetails(tenant=42, product=P123, locale=vi)

Lựa chọn A, một String key:
  catalog:v4:t:42:loc:vi:p:P123        -> JSON / binary snapshot

Lựa chọn B, một Hash key:
  catalog:v4:t:42:loc:vi:p:P123        -> fields revision, name, price...

Lựa chọn C, nhiều String keys:
  catalog:v4:t:42:p:P123:price        -> price snapshot
  catalog:v4:t:42:p:P123:description  -> description snapshot
~~~

Ba thiết kế không tương đương. Lựa chọn A dễ cập nhật toàn bộ snapshot. Lựa chọn B giảm truyền tải khi đọc một vài field, nhưng cập nhật một phần có thể tạo **snapshot trộn phiên bản** nếu không có giao thức đồng bộ. Lựa chọn C cho TTL và invalidation từng phần, đổi lại nhiều key, nhiều round trip và khó bảo đảm một view nhất quán khi ghép nhiều kết quả.

**Một Redis key tại một thời điểm chỉ có một kiểu dữ liệu.** Lệnh như `HGET` trên key chứa String có thể trả lỗi `WRONGTYPE`. `SET` vào key Hash hiện có sẽ **thay toàn bộ kiểu/value** chứ không “chuyển đổi JSON sang Hash” theo nghiệp vụ. Vì vậy cần quản lý schema key và migration có kiểm soát.

### 2.1. Key có scope và version

Ví dụ:

~~~text
catalog:v4:tenant:42:locale:vi:currency:VND:product:P123
category-members:v2:tenant:42:category:C17
top-selling:v3:tenant:42:region:SG:day:2026-12-05
feed:v1:tenant:42:user:U77
~~~

Prefix/type/version giúp tránh đụng schema; tenant, locale, currency và vùng là dimension chỉ thêm khi **thực sự ảnh hưởng value**. Không đưa token nhạy cảm, địa chỉ email hay payload bí mật vào key dễ bị log. Chuẩn hóa key nhất quán với business ID; tránh tự bỏ số 0 đầu nếu ID là string có ý nghĩa.

## 3. Bảng lựa chọn nhanh theo thao tác phổ biến

| Nhu cầu của một mục cache | Kiểu nên cân nhắc | Lệnh tiêu biểu | Điều phải kiểm soát |
| --- | --- | --- | --- |
| Đọc/ghi trọn snapshot như một object | **String** | `GET`, `SET ... EX`, `MGET` | Serializer, schema, TTL cả key, atomic replace |
| Đọc/cập nhật một vài thuộc tính của item | **Hash** | `HGET`, `HMGET`, `HSET`, `HGETALL` | Version consistency giữa fields, key TTL, HGETALL size |
| Kiểm tra ID có thuộc một tập không | **Set** | `SISMEMBER`, `SADD`, `SREM`, `SCARD` | Membership không có thứ tự, tập lớn và invalidation |
| Top-N theo score, thứ hạng, range thời gian | **Sorted Set** | `ZADD`, `ZRANGE`, `ZREVRANK`, `ZREM` | Score/tie-break, cardinality, pagination |
| Danh sách đầu/cuối, lưu N phần tử gần nhất | **List** | `LPUSH`, `RPUSH`, `LRANGE`, `LTRIM` | Không có lookup ngẫu nhiên theo member hiệu quả |
| Log sự kiện có ID/cursor, consumer và replay | **Stream** | `XADD`, `XREAD`, `XREADGROUP`, `XACK` | Retention, pending entries, consumer group ≠ broadcast |
| Đếm phần tử khác nhau gần đúng | **HyperLogLog** | `PFADD`, `PFCOUNT` | Ước lượng, không liệt kê members chính xác |
| Tập cờ theo chỉ số integer | **Bitmap** (trên String) | `SETBIT`, `GETBIT`, `BITCOUNT` | Index rất lớn có thể khiến value phình ra |
| Tìm phần tử gần tọa độ | **Geospatial** (trên Sorted Set) | `GEOADD`, `GEOSEARCH` | Độ chính xác, scope và index semantics |
| Truy cập/sửa đường dẫn JSON sâu | **RedisJSON nếu deployment hỗ trợ** | `JSON.GET`, `JSON.SET` | Không phải tính năng core mặc định, cần kiểm module |

Bảng trên là **điểm khởi đầu**, không thay thế benchmark. Một logical item thậm chí có thể tồn tại ở nhiều representation phục vụ các query khác nhau, nhưng phải có **source of truth, invalidation và memory budget** rõ cho từng bản sao.

### Cây quyết định

~~~mermaid
flowchart TD
    A["Cần cache loại dữ liệu nào?"] --> B{"Đọc/ghi trọn snapshot?"}
    B -->|Có| S["String + serializer + TTL"]
    B -->|Không| C{"Truy cập field độc lập?"}
    C -->|Có| H["Hash; kiểm revision/atomic update"]
    C -->|Không| D{"Kiểm membership?"}
    D -->|Có| T["Set"]
    D -->|Không| E{"Cần score và ranking?"}
    E -->|Có| Z["Sorted Set"]
    E -->|Không| F{"Chủ yếu thêm đầu/cuối, lấy N item?"}
    F -->|Có| L["List"]
    F -->|Không| G{"Cần event log/cursor/replay?"}
    G -->|Có| X["Stream"]
    G -->|Không| O["Xem lại query shape hoặc cấu trúc phụ trợ"]
~~~

Nếu vừa cần product details vừa cần ranked search, **không ép cả hai nhu cầu vào một key**: có thể dùng String cho từng product snapshot và Sorted Set cho các ID được xếp hạng, rồi batch fetch details. Cần chấp nhận hoặc xử lý việc hai representation có thể cập nhật ở những thời điểm khác nhau.

## 4. Redis String: snapshot nguyên khối, thay thế nguyên tử

**String** là lựa chọn thường đơn giản nhất cho một cache entry được đọc/ghi toàn bộ: JSON, MessagePack, Protobuf, byte array hoặc một giá trị scalar.

### 4.1. Một sản phẩm trong một key

~~~redis
SET catalog:v4:tenant:42:product:P123 "{\"revision\":21,\"priceMinor\":450000,\"currency\":\"VND\"}" EX 90
GET catalog:v4:tenant:42:product:P123
TTL catalog:v4:tenant:42:product:P123
PTTL catalog:v4:tenant:42:product:P123
~~~

`SET ... EX 90` đặt value và TTL 90 giây **trong một lệnh**. `TTL` trả thời gian còn lại theo giây; `PTTL` theo mili-giây. `GET` trả toàn bộ payload, để client deserialize theo schema.

**Chú ý:** ví dụ payload JSON là chuỗi minh họa; trong ứng dụng Java hãy dùng serializer đáng tin và truyền value dưới dạng tham số, không tự nối/lồng escape JSON vào command text. Nếu dùng binary serializer, `GET` vẫn là byte string Redis; Redis không tự hiểu field bên trong.

### 4.2. Vì sao String thường phù hợp snapshot?

- Một `GET` trả đúng một bản serialized, tránh ghép dữ liệu từ nhiều fields được cập nhật riêng lẻ.
- `SET` thay nguyên value **nguyên tử ở cấp một Redis command**.
- `EX`/`PX` bảo đảm expire đi kèm lúc ghi, không có cửa sổ “đã SET nhưng chưa kịp EXPIRE”.
- Dễ version payload, đưa `sourceRevision` và `freshUntil` vào snapshot.
- Dễ tích hợp Spring `RedisCacheManager` khi cache một value mỗi logical key theo serializer.

### 4.3. Đánh đổi của String

- Chỉ cần đổi `price` cũng thường phải serialize và ghi **toàn bộ snapshot**.
- `GET` trả cả value, kể cả request chỉ cần một field nhỏ.
- Read–modify–write ở client có thể làm **lost update**.
- Value quá lớn trở thành **big key**: tăng latency mạng, memory, GC/deserialization cost, dễ tạo hot key.
- `SET` của một snapshot cũ có thể ghi đè bản mới dù mỗi lệnh riêng lẻ nguyên tử.

Không nên lấy “GET nhanh” làm bằng chứng String luôn tốt hơn Hash; hãy đo bytes truyền, số round trip, tần suất patch và kích thước value.

### 4.4. Các biến thể quan trọng

~~~redis
SET cache:product:P123 "..." EX 60 NX
SET cache:product:P123 "..." EX 60 XX
MGET cache:product:P123 cache:product:P124
UNLINK cache:product:P123
~~~

- `NX` chỉ ghi nếu key chưa tồn tại; `XX` chỉ ghi nếu key đã tồn tại. Cả hai kiểm **sự tồn tại**, **không kiểm revision**.
- `MGET` đọc nhiều String keys trong một lệnh và giảm round trip. Lệnh được xử lý nguyên tử trên một Redis server, nhưng các keys có thể **đã được các writer cập nhật ở những source revisions khác nhau**, nên không bảo đảm cùng một database transaction snapshot; với Redis Cluster còn phải thỏa quy tắc hash slot của multi-key commands.
- `UNLINK` cho phép xóa bất đồng bộ phần giải phóng memory ở server, hữu ích với một số key lớn; nó vẫn là invalidation theo key chứ không tự xóa Caffeine L1.

**Không gọi `SET key value` không có expiry rồi `EXPIRE` ở bước sau nếu key nhất thiết phải có TTL.** Process crash giữa hai lệnh có thể để lại key không hạn, và `SET` mặc định còn thay TTL trước đó theo semantics command. Dùng `SET ... EX/PX` hoặc một giao thức nguyên tử thích hợp.

## 5. Redis Hash: field độc lập, nhưng không phải database row có transaction tự động

**Hash** ánh xạ field → value trong một Redis key. Nó phù hợp khi client thường đọc một số field, cập nhật field riêng hoặc cần chia nhỏ giá trị logic.

~~~redis
HSET catalog:v4:tenant:42:product:P123 \
    revision 21 name "Ổ SSD 1TB" priceMinor 450000 currency VND
HGET catalog:v4:tenant:42:product:P123 priceMinor
HMGET catalog:v4:tenant:42:product:P123 priceMinor currency
HGETALL catalog:v4:tenant:42:product:P123
HDEL catalog:v4:tenant:42:product:P123 priceMinor
HLEN catalog:v4:tenant:42:product:P123
~~~

Các dấu `\\` xuống dòng trong ví dụ biểu diễn lệnh dễ đọc; khi dùng `redis-cli` tương tác, có thể nhập `HSET` trên một dòng. Redis giữ field/value dưới dạng bytes/string, **không tự hiểu** số tiền, decimal hay domain revision nếu client không parse.

### 5.1. Hash phù hợp khi nào?

- Một item có nhiều field, đọc theo **tập con field** nhiều hơn đọc toàn bộ.
- Field độc lập có tần suất update khác nhau và consumer **chấp nhận consistency semantics** đã định.
- Muốn tránh parse/serialize toàn bộ object chỉ để đọc một thuộc tính.
- Giá trị đủ nhỏ để việc lưu field có lợi về memory/round trip trong deployment thực.

### 5.2. Hash không tự đặt TTL cho từng field

Trên nhiều cấu hình Redis phổ biến, `EXPIRE key 90` áp dụng cho **toàn bộ Hash key**:

~~~redis
HSET catalog:v4:tenant:42:product:P123 revision 21 priceMinor 450000
EXPIRE catalog:v4:tenant:42:product:P123 90
TTL catalog:v4:tenant:42:product:P123
~~~

`HSET` vào **một Hash key đang tồn tại** thông thường không reset TTL hiện có. Nhưng nếu key đã hết hạn/không còn, `HSET` tạo một key mới **không có expiration** cho tới khi bạn đặt TTL lại. Vì vậy cần bảo đảm thao tác tạo/refresh trọn mục luôn gắn TTL theo policy, đặc biệt khi nhiều writer/worker cùng thao tác.

**Hash-field expiration** có trong một số bản Redis mới và client hỗ trợ tương ứng; không được mặc định mọi môi trường Redis/Spring Data Redis đều hỗ trợ. Nếu cần **mỗi field có TTL riêng**, xác minh phiên bản, commands, replication/persistence và client compatibility hoặc dùng nhiều keys có TTL rõ ràng. Không diễn giải `EXPIRE hashKey` là TTL cho từng field.

### 5.3. Cạm bẫy trộn phiên bản

~~~text
DB revision 21: price=450000, currency=VND, label="SSD 1TB"
Thread A HSET price=450000 từ revision 21
Thread B HSET label="SSD 512GB" từ revision 20
Client HGETALL nhận price v21 + label v20
~~~

Mỗi `HSET` là một command nguyên tử, nhưng **hai commands cập nhật field khác nhau không phải snapshot nghiệp vụ nguyên tử**. Với product snapshot đòi đồng nhất revision, cân nhắc:

1. Dùng **String** với toàn bộ versioned value và replace một lần.
2. Dùng **Hash** nhưng cập nhật các field liên quan **trong một command hoặc script** và có revision guard.
3. Chia các field thành **logical items** độc lập nếu nghiệp vụ cho phép phiên bản khác nhau.

### 5.4. HGETALL có thể thành anti-pattern

`HGETALL` trả **mọi field và value**, chi phí tăng theo số field. Với một Hash chứa hàng trăm nghìn fields, nó có thể chiếm nhiều memory/network và chặn xử lý Redis lâu hơn một `HMGET` nhỏ. Chỉ lấy đúng field cần bằng `HGET`/`HMGET`; khi duyệt tập lớn, `HSCAN` hỗ trợ duyệt tăng dần nhưng **không phải snapshot nhất quán** giữa các thay đổi đồng thời.

### 5.5. So sánh String và Hash cho cùng một object

| Tình huống | String chứa JSON/binary | Hash |
| --- | --- | --- |
| Đọc trọn một snapshot | Thường đơn giản | `HGETALL` hoặc `HMGET` nhiều field |
| Đọc đúng 2/30 fields | Vẫn tải/parse toàn value | `HMGET` có thể giảm dữ liệu |
| Patch một field | Đọc–sửa–serialize lại, hoặc script | `HSET` trực tiếp |
| Cần mọi field cùng revision | Một `SET` whole snapshot dễ lý giải | Cần protocol cập nhật fields/phiên bản |
| TTL toàn mục | `SET ... EX` | `EXPIRE` cho key, chú ý atomicity và lúc tạo mới |
| TTL riêng từng field | Không có trong String payload tự động | Tùy Redis version; thường nên thiết kế riêng |
| Schema evolution | Serializer/versioned DTO | Field names/default/missing fields và schema version |
| Đo memory | `MEMORY USAGE` với payload thực | `MEMORY USAGE`; phụ thuộc encoding và số field |

**Không chọn Hash chỉ vì domain model có nhiều properties.** Nếu 95% lượt đọc cần cả object và update luôn theo revision trọn item, String thường ít điểm lỗi hơn. Nếu phần lớn request chỉ đọc hai field và các field độc lập, Hash có thể hiệu quả hơn.

## 6. Redis Set: membership không thứ tự

**Set** lưu các members duy nhất, không bảo đảm thứ tự. Nó phù hợp cho tập ID sản phẩm, danh sách tag, membership trong một nhóm, cache filter đơn giản hoặc tập các đối tượng đã xử lý.

~~~redis
SADD category:v2:tenant:42:C17 P123 P124 P125
SISMEMBER category:v2:tenant:42:C17 P123
SMISMEMBER category:v2:tenant:42:C17 P123 P999
SCARD category:v2:tenant:42:C17
SREM category:v2:tenant:42:C17 P125
EXPIRE category:v2:tenant:42:C17 120
~~~

`SADD` tự loại member trùng. `SISMEMBER` kiểm một ID; `SMISMEMBER` kiểm nhiều ID. `SMEMBERS` trả toàn bộ members nhưng không nên dùng mù cho tập cực lớn. `SSCAN` giúp duyệt tăng dần, vẫn cần xử lý thay đổi đồng thời.

### 6.1. Ví dụ membership và cache item

Một logical item là “tập các product IDs trong category C17”. Thay vì serialize một list JSON rồi mỗi lần chỉ hỏi “P123 có nằm trong C17?” phải tải cả list, Set cho phép truy vấn membership trực tiếp.

Nhưng cache membership **không thay thế security authorization**: nếu membership dùng cho phân quyền, stale set có thể cấp quyền sai; yêu cầu nhất quán, invalidation và source verification phải chặt hơn.

### 6.2. Hai rủi ro quan trọng

1. **Thứ tự:** Set không phù hợp để hiển thị top 10 theo rank hoặc trang 1–20 có thứ tự ổn định. Muốn order theo score, dùng Sorted Set.
2. **TTL cả tập:** `EXPIRE setKey` áp dụng cho toàn bộ key, không tự hết hạn riêng member. Nếu một member có thời hạn riêng, cần chia key, lưu deadline và kiểm tra ở application, hoặc một cấu trúc khác.

### 6.3. Set khổng lồ thành hot key

Một Set 10 triệu user IDs cho mọi tenant có thể gây memory/network pressure và tập trung traffic. Cân nhắc shard theo tenant/region, version hóa theo snapshot, giới hạn response size, đánh giá cardinality/eviction và tránh `SMEMBERS` khi chỉ cần membership.

## 7. Redis Sorted Set: ranking, top-N và range theo score

**Sorted Set (ZSet)** lưu member duy nhất kèm score, hỗ trợ xếp hạng và truy vấn theo thứ tự score. Phù hợp cho bảng xếp hạng sản phẩm, top-N đề xuất, thời gian hoạt động và các item được phân hạng.

~~~redis
ZADD top-selling:v3:tenant:42:day:2026-12-05 87 P123 65 P124 102 P125
ZRANGE top-selling:v3:tenant:42:day:2026-12-05 0 9 REV WITHSCORES
ZREVRANK top-selling:v3:tenant:42:day:2026-12-05 P123
ZSCORE top-selling:v3:tenant:42:day:2026-12-05 P123
ZREM top-selling:v3:tenant:42:day:2026-12-05 P124
EXPIRE top-selling:v3:tenant:42:day:2026-12-05 3600
~~~

`ZRANGE ... REV WITHSCORES` đọc N phần tử theo score giảm dần trên các phiên bản Redis hỗ trợ cú pháp đó. Nếu score bằng nhau, thứ tự giữa các members còn phụ thuộc quy tắc so sánh member của ZSet; **không coi insertion order là tie-breaker**.

### 7.1. Chọn Set hay ZSet?

| Câu hỏi | Set | Sorted Set |
| --- | --- | --- |
| Chỉ biết member có/không? | Đơn giản hơn | Làm được nhưng có overhead score |
| Cần top 10 theo popularity? | Không có order | Phù hợp |
| Cần xếp hạng của một member? | Không hỗ trợ rank | `ZRANK`/`ZREVRANK` |
| Cần range theo thời điểm/score? | Không | `ZRANGE ... BYSCORE` |
| Mỗi member có score thay đổi thường xuyên? | Không | `ZADD`/`ZINCRBY` |
| TTL riêng từng member? | Không tự có | Không tự có chỉ vì score là timestamp |

### 7.2. Score là số thực, không phải arbitrary decimal chính xác

Score của ZSet được biểu diễn bằng floating-point; không tùy tiện lưu số tiền chính xác tuyệt đối, timestamp nanoseconds lớn hoặc một số nguyên lớn vượt phạm vi biểu diễn chính xác. Với tiền, thường lưu **minor units** trong snapshot nguồn và dùng score chỉ khi thỏa chính sách ranking; nếu cần thứ tự theo thời gian, phải cân nhắc độ phân giải và tie-breaker.

### 7.3. Sorted Set không tự xóa member khi score đã cũ

Đưa timestamp vào score **không phải TTL per-member**. Nếu muốn cache các event trong 5 phút:

~~~redis
ZADD recent-views:v1:tenant:42:product:P123 1700000000 view-001
ZREMRANGEBYSCORE recent-views:v1:tenant:42:product:P123 -inf 1699999700
EXPIRE recent-views:v1:tenant:42:product:P123 3600
~~~

Đây là ví dụ số timestamp/threshold minh họa; ứng dụng phải tính cutoff đúng từ thời gian hiện hành và kiểm budget. `ZREMRANGEBYSCORE` chỉ xóa khi **được gọi**; Redis không tự nhìn score rồi xóa từng member. `EXPIRE` vẫn làm hết hạn **cả key**, không phải mỗi member.

### 7.4. Paging cũng cần tính tính ổn định

Trang 1 gồm top 20, trang 2 gồm rank 21–40. Khi score thay đổi giữa hai request, các item có thể di chuyển, trùng hoặc bị bỏ qua. Nếu UI đòi snapshot paging ổn định, cần version ranking, cursor/score và tie-break strategy, không coi `ZRANGE` hai lần là transaction snapshot.

## 8. Redis List: chuỗi có thứ tự, tối ưu thao tác đầu/cuối

**List** lưu các phần tử có thứ tự, cho phép thêm/xóa ở đầu hoặc cuối và đọc range theo vị trí. Ví dụ cache 100 thông báo gần nhất:

~~~redis
LPUSH recent-notices:v1:tenant:42:user:U77 notice-301
LPUSH recent-notices:v1:tenant:42:user:U77 notice-302
LTRIM recent-notices:v1:tenant:42:user:U77 0 99
LRANGE recent-notices:v1:tenant:42:user:U77 0 19
LLEN recent-notices:v1:tenant:42:user:U77
EXPIRE recent-notices:v1:tenant:42:user:U77 600
~~~

Với `LPUSH`, phần tử mới ở **đầu** nên `LTRIM ... 0 99` giữ 100 phần tử mới nhất. Nhưng `LPUSH` và `LTRIM` trong hai command riêng có một khoảng hở: process crash sau `LPUSH` hoặc concurrent writers có thể khiến List tạm vượt 100 items. Nếu invariants cần chặt, dùng transaction/script phù hợp với atomicity đã đánh giá.

### 8.1. List khác Set/Sorted Set

- List **có thể có giá trị trùng**; Set loại trùng.
- List giữ thứ tự theo thao tác push, **không xếp hạng tự động theo score**; ZSet phù hợp cho ranking.
- `LRANGE` ở vị trí xa trên List rất lớn có thể tốn công đi tới vị trí; không nên xem List là index phân trang ngẫu nhiên hiệu quả cho hàng triệu entries.
- Nếu bạn cần một **đường queue với consumer group, ACK, replay** thì Stream hoặc message broker chuyên dụng thường phù hợp hơn một List dùng như cache.

### 8.2. Một mục cache không đồng nghĩa hàng đợi công việc

Một List lưu “100 notifications gần nhất” có thể là **cache có thể dựng lại** từ DB. Một List chứa **jobs chưa xử lý** lại có trách nhiệm delivery/durability; không được tùy tiện đặt TTL/eviction như một cache bình thường rồi chấp nhận mất công việc.

## 9. Stream, HyperLogLog, Bitmap và GEO: chỉ chọn khi đúng semantics

### 9.1. Redis Stream: log sự kiện, không phải object cache mặc định

~~~redis
XADD cache-events:v1 MAXLEN ~ 10000 * type ProductChanged productId P123 revision 21
XREAD COUNT 10 STREAMS cache-events:v1 0
~~~

Stream lưu entries có ID và fields, có thể đọc theo cursor, retention và dùng consumer group:

~~~redis
XGROUP CREATE cache-events:v1 cache-workers 0 MKSTREAM
XREADGROUP GROUP cache-workers worker-A COUNT 10 STREAMS cache-events:v1 >
XACK cache-events:v1 cache-workers 1700000000000-0
~~~

ID ở `XACK` chỉ là ví dụ; production phải ACK **đúng ID trả về từ `XREADGROUP`**. Nếu nhiều worker chung **một consumer group**, entries được phân chia cho các worker trong group, **không broadcast từng event tới mọi worker**. Đó là sai lầm nghiêm trọng nếu kỳ vọng mỗi Spring Boot pod đều xóa Caffeine L1.

Stream dùng tốt cho **đường invalidation/event log có replay** khi topology và retention được thiết kế đúng, nhưng không nên chọn Stream làm representation của snapshot sản phẩm chỉ vì có TTL/consumer. Stream còn cần quản lý pending entries, consumer chết, reclaim và memory.

### 9.2. HyperLogLog: đếm gần đúng, không liệt kê users

~~~redis
PFADD unique-viewers:v1:tenant:42:day:2026-12-05 U1 U2 U2 U3
PFCOUNT unique-viewers:v1:tenant:42:day:2026-12-05
EXPIRE unique-viewers:v1:tenant:42:day:2026-12-05 172800
~~~

HyperLogLog phù hợp khi muốn ước lượng số user khác nhau với bộ nhớ nhỏ và **chấp nhận sai số**, không cần xem lại toàn bộ user IDs. Không dùng cho một câu hỏi nghiệp vụ yêu cầu membership chính xác, thu hồi quyền hoặc đếm tài chính.

### 9.3. Bitmap: cờ cho ID nguyên

~~~redis
SETBIT seen-flags:v1:tenant:42 12 1
GETBIT seen-flags:v1:tenant:42 12
BITCOUNT seen-flags:v1:tenant:42
EXPIRE seen-flags:v1:tenant:42 86400
~~~

Bitmap tận dụng String làm bitset, có thể tiết kiệm khi ID ánh xạ thành index dày đặc. Nhưng index là offset; gán một offset rất lớn có thể khiến String phải chứa một khoảng thưa lớn. Phải kiểm tra giới hạn index, mapping user→offset và chính sách xóa/độ mới.

### 9.4. GEO: truy vấn vị trí là bài toán khác

Redis geospatial sử dụng các lệnh như `GEOADD` và `GEOSEARCH` trên cấu trúc nền liên quan Sorted Set. Chọn nó nếu cần tìm địa điểm gần một tọa độ và mô hình độ chính xác/sai số đáp ứng nghiệp vụ; không dùng GEO để cache một object thường.

### 9.5. Bloom filter và JSON paths có thể cần module riêng

Bloom filter/RedisBloom và RedisJSON là các khả năng có thể xuất hiện trong **module, distribution hoặc dịch vụ managed** cụ thể; không mặc định mọi Redis core endpoint có các lệnh `BF.ADD`, `BF.EXISTS` hay `JSON.GET`. Cần xác nhận supported commands, client serializer, persistence/replication compatibility và chi phí trước khi chọn.

## 10. JSON String, Redis Hash và RedisJSON: ba lựa chọn dễ bị đánh đồng

Một JSON object là **cách biểu diễn dữ liệu**, không đồng nghĩa Redis sẽ dùng cùng một storage type. Ba phương án có semantics khác nhau:

~~~text
Redis String:
  key = product:P123
  value = '{"revision":21,"priceMinor":450000,"tags":["ssd","sale"]}'

Redis Hash:
  key = product:P123
  fields:
    revision -> "21"
    priceMinor -> "450000"
    tags -> serialized string hoặc các keys phụ

RedisJSON (nếu module hỗ trợ):
  key = product:P123
  document có cấu trúc JSON, có thể truy vấn/sửa JSON paths
~~~

### 10.1. String chứa JSON

`GET product:P123` trả toàn bộ chuỗi JSON. Client parse thành DTO; `SET ... EX` thay toàn bộ snapshot. Bạn có thể lưu arrays/objects lồng nhau tùy serializer. Nếu update một trường, ứng dụng thường đọc–sửa–ghi toàn object, hoặc phải viết một script/chiến lược riêng để đảm bảo không mất cập nhật.

### 10.2. Hash chứa các trường phẳng

`HGET product:P123 priceMinor` trả đúng field cần. Với nested structures như tags, Hash không tự cung cấp JSON path; bạn phải serialize field đó, tách ra một Set/List phụ, hoặc dùng data model khác.

Không sao chép schema JSON vào Hash với kỳ vọng **mọi thay đổi lồng nhau** đều rẻ: serialize nhiều field, đồng bộ revision và quản lý schema có thể phức tạp hơn String.

### 10.3. RedisJSON nếu được triển khai

Các câu lệnh sau chỉ có ý nghĩa khi endpoint hỗ trợ RedisJSON:

~~~redis
JSON.SET product-json:P123 $ "{\"revision\":21,\"priceMinor\":450000,\"tags\":[\"ssd\",\"sale\"]}"
JSON.GET product-json:P123 $.priceMinor
EXPIRE product-json:P123 90
~~~

Lệnh `JSON.GET` theo path có thể đọc phần document, và các lệnh JSON khác có thể sửa path trực tiếp. Nhưng:

- Đây **không phải native String hoặc Hash** và không phải tất cả Redis installation đều có.
- JSON path updates cũng cần **revision guard** khi nhiều writer cùng thay.
- Key expiration trong ví dụ vẫn là **cả Redis key**; đừng suy JSON field tự có TTL riêng.
- Serialization, numeric types, query complexity, memory overhead và phiên bản module ảnh hưởng mạnh tới kết quả.
- Không mặc định Spring `RedisCacheManager` dùng RedisJSON chỉ vì ứng dụng có `ObjectMapper`.

**Kết luận lựa chọn:** nếu đọc/ghi toàn snapshot và cần compatibility cao, String thường là đường đơn giản. Nếu thao tác field phẳng chiếm đa số, Hash có thể tốt. Nếu có cập nhật/truy vấn nested JSON nhiều và hạ tầng hỗ trợ module tương ứng, hãy **benchmark RedisJSON** thay vì chọn theo cảm giác.

## 11. Một key lớn hay nhiều key nhỏ? Chọn theo vòng đời của logical item

Với 10.000 sản phẩm, có thể:

**Phương án A — mỗi sản phẩm một String key:**

~~~text
catalog:v4:tenant:42:product:P1  -> serialized ProductSnapshot P1
catalog:v4:tenant:42:product:P2  -> serialized ProductSnapshot P2
...
~~~

**Phương án B — một Hash lớn chứa tất cả sản phẩm:**

~~~text
catalog:v4:tenant:42:all-products
    P1 -> serialized ProductSnapshot P1
    P2 -> serialized ProductSnapshot P2
    ...
~~~

**Phương án C — một Hash theo product, các field là thuộc tính:**

~~~text
catalog:v4:tenant:42:product:P1
    revision -> 21
    priceMinor -> 450000
    currency -> VND
~~~

Các lựa chọn không chỉ khác số key:

| Khía cạnh | Một key/item | Một Hash chứa nhiều items | Một Hash/item |
| --- | --- | --- | --- |
| TTL theo logical item | Dễ dùng `SET EX`/`EXPIRE` | Khó nếu member cần TTL riêng, phụ thuộc phiên bản field TTL | TTL cả item rõ, field riêng khác |
| Invalidation một item | `DEL itemKey` | `HDEL field`, nhưng key TTL vẫn chung | `DEL hashKey` hoặc thay fields |
| Eviction vì memory | Một item bị loại | Có thể loại **toàn bộ tập** nếu key bị evict | Một item bị loại |
| Hot key | Phân tán theo item | Dễ tạo một **key nóng rất lớn** | Phân tán theo item |
| Redis key overhead | Nhiều keys | Ít keys; field overhead | Một key mỗi item và field overhead |
| Load cả tập | Có thể batch `MGET` | Một `HGETALL` có thể rất nặng | Nhiều reads/multi-key |
| Sharding Redis Cluster | Có thể chia theo slot | Mọi field nằm trong một slot | Chia theo item |

### 11.1. “Ít Redis keys” không tự động nghĩa là ít memory hơn

Một Hash nhỏ có thể được Redis tối ưu cách mã hóa nội bộ tùy kích thước và cấu hình, nhưng một Hash khổng lồ gây chi phí khác: nhiều field, một hot key, TTL không độc lập và một lệnh `HGETALL` lớn. Ngược lại, mỗi logical item một key tăng key metadata, nhưng tạo ranh giới expiration, eviction và phân tán tải rõ.

Hãy đo **retained memory per logical item** và request bytes với workload thật; không chọn chỉ vì `DBSIZE` thấp hơn.

### 11.2. Một Redis key quá lớn ảnh hưởng cả cụm

Big key có thể khiến:

- `GET`, `HGETALL`, `SMEMBERS` hoặc `LRANGE 0 -1` truyền lượng dữ liệu lớn.
- Network/serializer ở Spring Boot chiếm CPU và heap.
- Xóa/sửa key lớn tạo spike latency.
- Cluster slot chứa key nóng không tự tách được chính **một key** sang nhiều shards.
- Khi memory eviction áp dụng, mất toàn bộ logical collection thay vì một phần nhỏ.

Đo bằng `MEMORY USAGE key`, sampling value size và latency ở producer/consumer. Dùng `SCAN`/`HSCAN`/`SSCAN`/`ZSCAN` khi duyệt incremental thay vì chạy `KEYS *` hoặc lấy toàn bộ collection trong đường request. Các lệnh scan không cung cấp transaction snapshot và có thể trả member lặp nếu dữ liệu thay đổi.

### 11.3. Khi một logical item nên tách nhiều keys

Tách nếu các thành phần **thật sự có vòng đời khác nhau**:

~~~text
product-description:v2:tenant:42:product:P123  -> String, TTL 1h
product-display-price:v4:tenant:42:product:P123 -> String, TTL 10s
product-availability:v3:tenant:42:product:P123  -> String, TTL 2s
~~~

Các TTL chỉ là ví dụ; phải xác định freshness budgets. Nếu response yêu cầu **ba thuộc tính tại cùng một revision**, việc đọc ba keys rời rạc có thể ghép thông tin từ các phiên bản khác nhau. Trong trường hợp ấy, cần atomic snapshot/version validation ở application hoặc quay về một representation nguyên khối.

## 12. TTL và eviction: Redis quản lý key, không tự hiểu tuổi từng thành phần

Redis cung cấp các lệnh expiration cơ bản:

~~~redis
EXPIRE catalog:v4:tenant:42:product:P123 90
PEXPIRE catalog:v4:tenant:42:product:P123 90000
TTL catalog:v4:tenant:42:product:P123
PTTL catalog:v4:tenant:42:product:P123
PERSIST catalog:v4:tenant:42:product:P123
~~~

`PERSIST` **xóa expiration của key**, nên không được gọi mù trong một cache phải luôn có TTL. Với `TTL`, kết quả `-2` biểu thị key không tồn tại, còn `-1` biểu thị key tồn tại nhưng không có TTL. Không được coi mọi số âm đều là “key vừa hết hạn” rồi tự suy nghiệp vụ.

### 12.1. TTL được tính từ đâu?

**Redis key TTL** đo thời gian key còn sống trên Redis. **Business freshness** có thể tính từ lần đọc source hay DB commit. Một String/Hash có TTL 90 giây được nạp lại từ **một snapshot đã 80 giây tuổi** vẫn có thể vi phạm hard freshness budget nếu ứng dụng đơn thuần cấp 90 giây mới.

Một versioned value có thể mang:

~~~json
{
  "sourceRevision": 21,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "data": {
    "productId": "P123",
    "priceMinor": 450000
  }
}
~~~

Khi publish Redis:

~~~text
remaining = freshUntil - trustedNow
redisTtl = min(cacheRegionConfiguredTtl, remaining)
if remaining <= 0:
    do not publish as fresh
~~~

Khi Caffeine L1 nạp từ Redis L2, cũng cần giữ mốc `freshUntil`, **không reset** theo TTL L1.

### 12.2. Eviction khi Redis thiếu memory

Redis có `maxmemory` và `maxmemory-policy`; các policy thường gặp gồm:

| Policy | Ý nghĩa khái quát | Hệ quả với cache |
| --- | --- | --- |
| `allkeys-lru` | Có thể loại keys trong toàn tập theo ước lượng recency | Thích hợp khi phần lớn dataset là cache có thể mất |
| `allkeys-lfu` | Ước lượng mức độ thường được dùng | Có thể giữ hot keys tốt trong một số workload |
| `volatile-lru` | Chỉ xét keys có TTL để loại theo recency | Keys không TTL không thuộc tập ứng viên |
| `volatile-ttl` | Ưu tiên keys có TTL ngắn hơn trong tập eligible | Không bảo đảm lựa chọn tối ưu về giá trị tái sử dụng |
| `noeviction` | Không tự loại key để nhận write mới khi chạm giới hạn | Writes có thể báo lỗi do memory, cache miss/load bị ảnh hưởng |

Chính sách phụ thuộc version và cấu hình server. Eviction thường áp dụng **cả Redis key**, không chọn một field ngẫu nhiên trong Hash hoặc một member của Set chỉ vì “ít được đọc”.

Nếu cùng Redis instance vừa chứa cache có thể mất vừa chứa session/lease/counter không thể mất, `allkeys-*` có thể evict cả các key quan trọng ấy. **Không dùng chung một eviction domain** cho dữ liệu có hậu quả mất mát khác nhau khi chưa có cách ly và đánh giá rõ.

### 12.3. TTL, eviction và invalidation không phải một sự kiện

- **Expiration:** tới deadline, Redis coi key không còn hợp lệ.
- **Eviction:** Redis loại key vì chính sách capacity.
- **Invalidation nghiệp vụ:** writer/consumer quyết định bản sao không còn đúng sau thay đổi.

Redis keyspace notification có thể phản ánh một số lệnh/expiration khi cấu hình, nhưng nó không phải domain event có revision đáng tin và subscriber offline không tự replay. Đừng dựa vào sự kiện “key expired” để suy ra dữ liệu nguồn đã thay đổi.

### 12.4. TTL jitter để tránh hết hạn đồng loạt

Nếu 10.000 keys cùng được tạo trong một lần deploy và TTL chính xác 120 giây, nhiều keys có thể hết hạn đồng thời. Với **hard freshness cap 120 giây**, có thể dùng:

~~~text
jitter = random integer trong [0, 20] giây
effectiveTTL = 120 giây - jitter    # 100..120 giây
~~~

Không cộng jitter **vượt 120 giây** nếu 120 là hard limit. TTL jitter phân tán thời gian miss; retry jitter phân tán thời gian thử lại khi nguồn lỗi. Cả hai không thay thế **single-flight/bulkhead/retry budget**.

## 13. Atomicity: một Redis command là nguyên tử, một workflow không tự nguyên tử

Redis thực hiện một lệnh như `SET`, `HSET`, `SADD`, `ZADD` tại server theo semantics nguyên tử của lệnh. Nhưng một workflow có nhiều bước:

~~~text
GET snapshot
deserialize
modify
serialize
SET snapshot
EXPIRE snapshot
~~~

không tự trở thành atomic transaction giữa các clients.

### 13.1. Read–modify–write làm mất cập nhật

~~~text
Client A: GET product v10 (price=100, label=old)
Client B: GET product v10
Client B: cập nhật label, SET v11
Client A: cập nhật price trên v10, SET v10' sau B
Kết quả: label do B vừa ghi có thể biến mất.
~~~

Chọn cách giải quyết theo nghiệp vụ:

- Nếu operation là **counter trong Redis**: `INCR`, `HINCRBY` hoặc `ZINCRBY` tránh client read–modify–write mất increment trong phạm vi key.
- Nếu operation là **thay snapshot từ DB**: dùng source revision và conditional publish phù hợp; không tăng revision cache mà coi nó là nguồn chân lý.
- Nếu cần phối hợp nhiều lệnh trên Redis: `MULTI/EXEC`, `WATCH` optimistic transaction hoặc Lua/Redis Functions trong phạm vi supported semantics.
- Nếu cần nguyên tử với **PostgreSQL commit**: Redis transaction **không thể** thay transaction nguồn; dùng DB version/outbox và state machine thích hợp.

### 13.2. Ví dụ Lua: cập nhật Hash cùng revision và TTL

Giả định `sourceRevision` là số nguyên dương trong miền Lua double có thể biểu diễn chính xác; ứng dụng đã xác minh snapshot từ DB. Script:

~~~lua
-- KEYS[1]: product hash key
-- ARGV[1]: source revision (phù hợp với tonumber)
-- ARGV[2]: priceMinor
-- ARGV[3]: currency
-- ARGV[4]: ttl seconds
local incoming = tonumber(ARGV[1])
local previousRaw = redis.call("HGET", KEYS[1], "revision")
local previous = previousRaw and tonumber(previousRaw) or nil

if previous and incoming < previous then
    return 0  -- từ chối snapshot lùi revision
end

redis.call("HSET", KEYS[1],
    "revision", ARGV[1],
    "priceMinor", ARGV[2],
    "currency", ARGV[3])
redis.call("EXPIRE", KEYS[1], tonumber(ARGV[4]))
return 1
~~~

Vì script được thực thi nguyên tử trên Redis server tương ứng, `HSET` và `EXPIRE` không bị một Redis command khác chen giữa. Nhưng phải đánh giá những hạn chế:

1. **Key trống không có previous revision:** nếu revision mới hơn đã bị `DEL`/expire/failover, một loader cũ vẫn có thể publish revision thấp vì không còn watermark; phải dùng revision tối thiểu đáng tin cậy ở nơi khác nếu contract cấm stale.
2. **Field khác không được cập nhật:** nếu Hash có thêm field `label` từ phiên bản trước, script không sửa/xóa nó; có nguy cơ trộn snapshot. Với full replace phải làm sạch fields không còn, và kết hợp revision guard trong cùng atomic unit.
3. **`tonumber` có giới hạn precision:** nếu revision là long 64-bit lớn, không dùng so sánh number kiểu này một cách mù; thiết kế lexical fixed-width, token có thứ tự hoặc so sánh có tính đúng đắn được chứng minh.
4. **Lua script không commit cùng DB:** nguồn thay đổi đồng thời vẫn có thể xảy ra read–invalidate–put; script chỉ tuần tự hóa những clients dùng cùng giao thức Redis.
5. **Failover Redis bất đồng bộ:** state cache/revision đã ACK vẫn có thể lùi nếu promotion dùng replica chưa nhận write.
6. **Cluster:** script multi-key phải tuân thủ hash slot; không tự bảo đảm transaction qua nhiều shards.

### 13.3. Optimistic update với WATCH

Một hướng khác là `WATCH key` rồi đọc dữ liệu, tính value mới và `MULTI/EXEC` ghi có điều kiện; nếu key đổi giữa lúc watch và commit, transaction có thể không được thực thi và caller phải retry **có giới hạn**. Cần hiểu connection affinity, timeouts, cluster constraints và retry storm khi hot key bị tranh chấp. Không dùng một vòng WATCH retry vô hạn cho mọi request.

### 13.4. Type safety trong migration

~~~redis
TYPE catalog:v4:tenant:42:product:P123
MEMORY USAGE catalog:v4:tenant:42:product:P123
~~~

`TYPE` giúp xác minh key đang là String/Hash/...; `MEMORY USAGE` giúp đo footprint gần đúng của một key theo Redis server. Khi migration từ String JSON sang Hash:

- Tăng schema/namespace version hoặc có protocol migration rõ.
- Đừng để service cũ `GET` vào Hash và nhận `WRONGTYPE`, hoặc service mới `HGET` vào String.
- Không trộn serializers giữa RedisCacheManager và RedisTemplate nếu physical keys trùng tên.
- Nếu triển khai song song phiên bản cũ/mới, ghi rõ quyền sở hữu key và thứ tự ngừng đọc.
- Không dùng `KEYS *` rồi `DEL` toàn cụm để “làm sạch”, vừa nguy hiểm vừa gây cold miss.

## 14. Serialization, schema và “không có dữ liệu” cũng là quyết định về kiểu

### 14.1. Cấu trúc Redis không thay domain schema

Với String snapshot, ứng dụng có thể dùng JSON, một binary format có schema hoặc serializer khác. Với Hash, mọi field name, field type và default value cũng chính là một schema. Nên version hóa:

~~~text
namespace: catalog:v4:...
payload schemaVersion: 4
sourceRevision: 21
freshUntil: absolute timestamp
~~~

**Schema version** mô tả format, không phải **source revision** của sản phẩm. Một lần deploy đổi serializer nhưng sản phẩm vẫn revision 21 thì hai số này mang nghĩa khác. Nếu nhiều bản ứng dụng cùng truy cập Redis, cần backward/forward compatibility hoặc dùng namespace mới có migration strategy.

### 14.2. JSON, binary và compression

| Phương án | Điểm mạnh | Chi phí/rủi ro |
| --- | --- | --- |
| JSON String | Dễ debug, nhiều ngôn ngữ đọc được | Payload có thể lớn, parse/serialize tốn CPU |
| Binary có schema (ví dụ Protobuf) | Gọn với một số workload, schema có contract | Khó debug tay, cần version/migration |
| Hash fields | Chỉ đọc vài field, update field không cần serialize cả object | Field values vẫn cần encode, quản lý multi-field consistency |
| JSON document trong module | JSON path read/update | Phụ thuộc module, phiên bản và memory/CPU |
| Nén String value | Tiết kiệm network/memory với payload lớn có khả năng nén | CPU nén/giải nén, tăng p99 với item nhỏ, rủi ro decompression |

Không dùng một benchmark payload 200 byte để suy kết quả cho payload 200 KiB. Đo p50/p95/p99, serialized size, memory, throughput và GC. Với dữ liệu người dùng không tin cậy, tránh serializer có khả năng tạo object tùy ý hoặc deserialization không được kiểm soát.

### 14.3. Cache “không tồn tại” cũng phải có kiểu biểu diễn

Redis `GET key` trả nil/null khi **không có String key**. Nhưng application có thể có ba trạng thái khác:

~~~text
MISS: cache chưa từng biết P404 hoặc key đã expire/evict.
NOT_FOUND: DB đã xác nhận P404 không tồn tại.
UNAVAILABLE: Redis/DB timeout, không thể kết luận P404 tồn tại hay không.
~~~

Nếu muốn negative caching:

~~~json
{"kind":"NOT_FOUND","sourceRevision":47,"freshUntil":"..."}
~~~

Lưu một **envelope/tương đương** với TTL ngắn theo chính sách, phân biệt với snapshot Found. Không ghi chuỗi rỗng rồi giả định mọi client đều hiểu đó là NotFound. **Không biến timeout hay Redis unavailable thành NOT_FOUND**, và phải invalidation negative entry khi entity được tạo.

### 14.4. Quan hệ giữa Redis data type và kiểu Java

`StringRedisTemplate` làm việc thuận tiện với key/value dạng String và hỗ trợ các operations theo data type. `RedisTemplate<K,V>` cho phép chọn key/value/hash serializers. Nhưng Java generic type **không làm Redis key tự biến thành cùng một type**; ví dụ `RedisTemplate<String,ProductSnapshot>` không tự biến value thành Hash fields của Redis.

Một DTO Java có mười field vẫn có thể được lưu thành **một Redis String** đã serialize. Ngược lại, dùng Hash cần rõ mỗi field được serialize/deserialize thế nào. Đừng lấy Java type name làm cơ sở chọn Redis type.

## 15. Thực hành Spring Data Redis: String snapshot, Hash và cấu trúc tập hợp

### 15.1. Định nghĩa domain key và snapshot

~~~java
import java.time.Instant;
import java.util.Objects;

record ProductKey(String tenantId, String productId) {
    ProductKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(productId);
        if (tenantId.isBlank() || productId.isBlank()) {
            throw new IllegalArgumentException("Invalid product key");
        }
    }
}

record ProductSnapshot(
    String productId,
    long revision,
    long priceMinor,
    String currency,
    Instant freshUntil
) {}
~~~

Domain ID phải được canonicalize và validate chặt theo business schema; ví dụ này chỉ kiểm tra trống. Nếu `productId` có thể chứa delimiter không kiểm soát, encode rõ để không ghép trùng key; nếu cache theo locale/currency thì phải đưa chúng vào `ProductKey`.

### 15.2. Adapter dùng Redis String làm snapshot cache

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.time.Duration;
import java.util.Optional;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

@Component
final class ProductStringRedisCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;
    private final Clock clock;
    private final Duration regionTtl = Duration.ofSeconds(90);

    ProductStringRedisCache(
        StringRedisTemplate redis, ObjectMapper mapper, Clock clock
    ) {
        this.redis = redis;
        this.mapper = mapper;
        this.clock = clock;
    }

    private String redisKey(ProductKey key) {
        return "catalog:v4:tenant:" + key.tenantId()
            + ":product:" + key.productId();
    }

    Optional<ProductSnapshot> get(ProductKey key) {
        String raw = redis.opsForValue().get(redisKey(key));
        if (raw == null) return Optional.empty(); // Redis MISS thực sự

        try {
            ProductSnapshot value =
                mapper.readValue(raw, ProductSnapshot.class);
            if (!clock.instant().isBefore(value.freshUntil())) {
                return Optional.empty(); // Không phục vụ expired snapshot
            }
            return Optional.of(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Invalid Redis cache schema", ex);
        }
    }

    void put(ProductKey key, ProductSnapshot value) {
        Duration remaining =
            Duration.between(clock.instant(), value.freshUntil());
        if (remaining.isZero() || remaining.isNegative()) return;

        Duration ttl = remaining.compareTo(regionTtl) < 0
            ? remaining : regionTtl;
        try {
            redis.opsForValue().set(
                redisKey(key),
                mapper.writeValueAsString(value),
                ttl
            );
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Cannot encode snapshot", ex);
        }
    }
}
~~~

**Ví dụ có giới hạn có chủ ý:**

- `StringRedisTemplate` phải được kết nối và cấu hình TLS/timeout/auth phù hợp; `Clock` bean và Jackson date/time modules phải có trong ứng dụng.
- `null` từ `opsForValue().get` trong đường đồng bộ bình thường là miss; **exception Redis timeout/connection lỗi không bị nuốt thành miss**.
- Giá trị cũ hoặc schema lỗi không được coi là NotFound. Cách phản hồi lỗi phải theo policy, có thể alert và evict có điều kiện.
- `put` bảo đảm TTL đi cùng thao tác Redis String write; nhưng **không kiểm revision so với value đang có**. Một loader cũ vẫn có thể overwrite snapshot mới hơn.
- Kiểm `freshUntil` cần tính độ lệch đồng hồ, clock trust và semantics deadline thực tế nếu dữ liệu qua nhiều hệ.

Adapter được viết để minh họa **data type và TTL** chứ chưa phải production-grade cache-aside có fencing, retries, bulkheads hoặc invalidation fanout.

### 15.3. Adapter thao tác field của Redis Hash

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

void writeProductFields(
    StringRedisTemplate redis, String key, ProductSnapshot snapshot
) {
    redis.opsForHash().putAll(key, Map.of(
        "revision", Long.toString(snapshot.revision()),
        "priceMinor", Long.toString(snapshot.priceMinor()),
        "currency", snapshot.currency()
    ));
    redis.expire(key, Duration.ofSeconds(90));
}

List<Object> getPriceAndCurrency(
    StringRedisTemplate redis, String key
) {
    return redis.opsForHash()
        .multiGet(key, List.of("priceMinor", "currency"));
}
~~~

Hai thao tác `putAll` và `expire` ở trên **không nguyên tử với nhau**. Nếu process crash ngay sau `putAll` trên key mới, key có thể tồn tại **không TTL**; với field writers đồng thời, có thể có snapshot trộn version. Đây là skeleton lựa chọn Hash, không nên bê nguyên vào cache có freshness chặt. Có thể dùng Lua/Redis Functions hoặc transaction được thiết kế đúng để ghép update + TTL và source revision, như mục 13.

`multiGet` có thể trả các phần tử `null` cho fields vắng mặt; caller phải phân biệt missing field với giá trị hợp lệ, validate schema, không ghép response business không hoàn chỉnh như một snapshot đầy đủ.

### 15.4. Set và Sorted Set trong Spring Data Redis

~~~java
// Category membership
redis.opsForSet().add("category:v2:tenant:42:C17", "P123", "P124");
Boolean member =
    redis.opsForSet().isMember("category:v2:tenant:42:C17", "P123");

// Top selling products
redis.opsForZSet().add("top:v3:tenant:42:daily", "P123", 87.0);
redis.opsForZSet().add("top:v3:tenant:42:daily", "P124", 65.0);
var topTen =
    redis.opsForZSet().reverseRange("top:v3:tenant:42:daily", 0, 9);
~~~

Các lệnh trên thể hiện API của `StringRedisTemplate`; nếu key cần TTL, hãy đặt expiry theo vòng đời collection. `Boolean member` có thể cần kiểm null theo API/context thực tế; không dùng một câu trả lời thiếu chắc chắn của cache làm quyết định authorization.

### 15.5. Spring Cache `@Cacheable` không tự dùng Hash fields

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1"
)
public ProductSnapshot get(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Khi cấu hình `RedisCacheManager`, một cache entry thường được lưu như **một value đã serialize dưới một Redis key** do cache name/key prefix tạo ra. Việc method trả một Java object **không có nghĩa mỗi property tự trở thành Hash field**. Muốn Hash/Set/ZSet, hãy dùng Redis operations adapter rõ ràng hoặc một abstraction tùy chỉnh có semantics được kiểm thử.

Không giả định `RedisCacheManager` và `CaffeineCacheManager` tự tạo hai tầng. Nếu ứng dụng có nhiều CacheManager, cấu hình/qualifier phải chọn đúng; Spring `@Cacheable(sync=true)` cũng không tự cung cấp distributed lock xuyên mọi pod.

## 16. Redis L2, Caffeine L1 và tính đúng đắn khi chọn representation

Một hệ nhiều pod thường kết hợp:

~~~mermaid
flowchart TD
    A["API request"] --> B{"Caffeine L1 có snapshot hợp lệ?"}
    B -->|Có| R["Trả L1"]
    B -->|Không| C{"Redis L2 có mục phù hợp?"}
    C -->|Có| D["Deserialize/validate revision và freshUntil"]
    D --> E["Điền L1 với TTL còn lại"]
    E --> R
    C -->|Miss| F["Source loader có coordination/bulkhead"]
    F --> G["DB/nguồn chân lý"]
    G --> H["Publish Redis có điều kiện + TTL"]
    H --> E
    C -->|Unavailable| I["Bounded fallback hoặc lỗi theo policy"]
~~~

Chọn **String cho ProductSnapshot** thường dễ triển khai đường này vì một lượt `GET` trả toàn bộ snapshot với revision/freshUntil. Chọn **Hash** nếu request thường chỉ lấy vài field, nhưng muốn trả một ProductSnapshot hợp lệ cần đọc/validate đủ các trường nhất quán. Với **Set/Sorted Set** lưu danh sách IDs, bạn còn phải lấy chi tiết từng ID từ snapshot cache khác; lúc này **danh sách IDs và product details có thể ở các revision khác nhau**.

### 16.1. Một view dùng nhiều representations

Ví dụ trang “Top 10 ổ SSD bán chạy”:

~~~text
Redis ZSet:
  top-selling:v3:tenant:42:day:2026-12-05
    P123 -> score 87
    P124 -> score 65
    ...

Redis String snapshots:
  catalog:v4:tenant:42:product:P123 -> {...revision:21...}
  catalog:v4:tenant:42:product:P124 -> {...revision:33...}
~~~

Luồng:

1. `ZRANGE ... REV` lấy top 10 IDs.
2. `MGET` các String keys lấy product snapshots nếu các keys đặt trên topology hỗ trợ, hoặc dùng pipelining thích hợp theo Redis Cluster client.
3. Với các cache misses, nạp source có **giới hạn concurrency**, không bắn một DB query cho mỗi request giống nhau.
4. Kiểm TTL/revision cho từng product, lọc ID không còn hợp lệ, xử lý số sản phẩm thay đổi giữa rank và detail reads.
5. Không giả định rank score và chi tiết sản phẩm được tính từ **cùng một transaction snapshot** nếu application chưa cung cấp version/ràng buộc ấy.

**Không đặt toàn bộ top-10 product JSON vào một Sorted Set member** chỉ để “đọc một lần” nếu product details cập nhật độc lập với thứ hạng: invalidation sẽ trở nên phức tạp, data duplication tăng và field staleness khó phát hiện.

### 16.2. Redis miss khác Redis unavailable

`GET` trả nil hoặc `HGET` thiếu field chỉ phản ánh key/field không có trên Redis đang đọc. Ngược lại, connection timeout, `READONLY` do role đổi, `MOVED/ASK` trong Redis Cluster hoặc serializer exception là **sự cố/định tuyến**, không được diễn giải tất cả là “sản phẩm không tồn tại”.

Nếu Redis lỗi và mọi pod tự fallback xuống DB, một Redis outage có thể biến thành DB outage. Cần:

- Bounded source loaders và queue size.
- Single-flight Caffeine theo key trong JVM.
- Điều phối cấp cụm khi L2 miss nếu lợi ích đủ lớn.
- Request/source deadline, retry budget, backoff+jitter.
- Circuit breaker hoặc fallback stale trong **cửa sổ được nghiệp vụ cho phép**.

### 16.3. Read–invalidate–put không phụ thuộc data type

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant D as Database
    participant W as Writer
    participant C as Redis cache
    A->>D: Read P123
    D-->>A: Snapshot revision 20
    Note over A: Tạm dừng trước khi ghi cache
    W->>D: COMMIT revision 21
    W->>C: DEL hoặc HDEL/refresh P123
    A->>C: SET/HSET revision 20 muộn
    Note over C: Bản cũ có thể xuất hiện lại
~~~

Với String, `SET` có thể replace bản mới. Với Hash, `HSET` có thể trộn field hoặc ghi revision lùi. Với Set/ZSet, một member vừa bị remove có thể được thêm lại bởi loader dùng snapshot thành viên cũ. **Atomic command không tự ngăn stale loader**, vì ứng dụng vẫn thiếu thông tin commit/revision ở đúng thời điểm publish.

Nếu yêu cầu cấm stale publish, cần metadata version/fencing đáng tin và check nguyên tử tại protected resource; sau `DEL` hoặc failover, cache key không chứa watermark nữa, nên phải có source/version state ở nơi khác nếu cần bảo đảm mạnh. Redis replication bất đồng bộ cũng có thể mất key hoặc value đã ACK khi failover, nên **không coi Redis cache là source of truth**.

### 16.4. Invalidation ở L2 không tự xóa L1

Sau DB commit:

~~~text
DB transaction: UPDATE source + INSERT outbox, COMMIT
Relay/CDC:      publish ProductChanged(revision=21)
Redis consumer: DEL L2 snapshot key / update derived Set/ZSet
Each API pod:   invalidate local Caffeine L1 or revalidate revision
~~~

Nếu dùng Redis Pub/Sub cho fast fanout, pod offline có thể bỏ lỡ event; nếu dùng Redis Streams **một consumer group chia việc**, message thường tới một member chứ **không tự broadcast tới tất cả pod**. Chọn topology, replay và freshness fallback theo mức consistency. Việc xóa một String snapshot cũng chưa chắc xóa ID tương ứng khỏi ZSet/category Set, nên dependency map của các cached representations phải rõ.

## 17. Đánh giá lựa chọn bằng đo lường chứ không bằng tên data type

### 17.1. Chi phí tương đối thường gặp

| Lệnh | Chi phí thuật toán định tính | Khi nào trở thành vấn đề |
| --- | --- | --- |
| `GET` String | Theo lượng bytes value phải trả | String quá lớn, parse/deserialize nặng |
| `HGET`, `HSET` | Thường hiệu quả cho một field, phụ thuộc encoding/hashing | Hash khổng lồ, contention hoặc field size lớn |
| `HGETALL` | Tỷ lệ với số fields và bytes trả về | Lấy mọi field dù chỉ cần 2 |
| `SISMEMBER` | Trung bình nhanh theo lookup member | Key quá nóng, memory lớn và network QPS |
| `SMEMBERS` | Theo số members/bytes trả về | Tập cực lớn, response khó kiểm soát |
| `ZADD`, `ZREM` | Thường tỷ lệ log theo số elements | Tập ranking cực lớn, write QPS cao |
| `ZRANGE` | Theo vị trí/range và số members trả về | Offset xa, lấy quá nhiều phần tử |
| `LPUSH`/`RPUSH` | Phù hợp thao tác đầu/cuối | List rất dài, nhiều producer cùng ghi |
| `LRANGE` | Theo đường đi tới vị trí và số elements trả | Paging offset sâu hoặc `0 -1` trên List lớn |
| `XADD`/`XREADGROUP` | Phụ thuộc số entries và metadata consumer | Retention/pending backlog, cleanup thiếu |

Đây là mô hình chi phí **định tính**, không phải SLA hay lời hứa big-O tuyệt đối với mọi encoding/version. Redis thường thực thi các commands nhanh trên một server, nhưng **network round trips, serialization, key size, value size, contention và cluster topology** có thể lấn át khác biệt cấu trúc dữ liệu.

### 17.2. Benchmark phải có workload thật

Cho cùng một logical product item, tạo ba phương án:

~~~text
A: String JSON, GET full snapshot.
B: Hash per product, HMGET 2 fields.
C: RedisJSON, JSON.GET một path (nếu endpoint có).
~~~

Chạy ít nhất bốn workload:

1. **95% full-object reads**, 5% writes.
2. **95% đọc hai field**, 5% field updates.
3. **50% reads, 50% updates**, nhiều writers cùng key.
4. **Long-tail key distribution**, nhiều item chỉ đọc một lần, rồi tăng hot-key skew.

Ghi nhận:

| Metric | Vì sao cần |
| --- | --- |
| Redis p50/p95/p99 và command rate | Round trip/CPU server và tail latency |
| Client end-to-end latency | Bao gồm network, JSON parse, Java allocations/GC |
| Payload bytes nhận/gửi | String full snapshot có tốn mạng hơn HMGET không? |
| `MEMORY USAGE` mẫu + `INFO memory` | Số key, field và encoding làm tăng footprint thế nào? |
| Cache hit/miss và eviction | Representation có làm working set dễ fit memory hơn? |
| Source DB QPS và load attempts | Có giảm tải nguồn hay chỉ chuyển chi phí sang Redis? |
| Error rate, timeout, reconnect | Khi Redis bận/failover, service có fallback an toàn không? |
| Revision mismatch / served stale age | Representation có làm sai consistency/freshness không? |

Không đưa toàn bộ cache key/product ID thành metric labels vì cardinality và quyền riêng tư; dùng namespace, command family, dependency, shard/zone và status. Điều tra key cụ thể bằng trace/log được lấy mẫu và bảo vệ.

### 17.3. Dung lượng thực thường khác phép nhân payload size

Giả sử 100.000 products, mỗi JSON string 1 KiB. `100.000 × 1 KiB` là **payload thô**, chưa gồm:

- Redis key/value metadata, allocator fragmentation và expiration metadata.
- String/Hash/ZSet internal representation tùy server/encoding.
- Các bản sao của cùng product trong ranking/index/danh sách khác.
- Replicas, AOF/RDB nếu được bật và memory cho rehash/replication buffers.
- Caffeine L1 trên nhiều pod, mỗi pod có heap và object graph riêng.

Đo `MEMORY USAGE` bằng sample có phân phối tương tự thực tế, kiểm `used_memory`/`maxmemory` và GC ở Java. Một Hash nhỏ có thể có encoding compact, nhưng sau khi số field/value vượt ngưỡng nó có thể chuyển encoding và footprint thay đổi; không khẳng định Hash “luôn nhỏ hơn String”.

### 17.4. Vì sao hit ratio không phải thước đo duy nhất?

Một cấu trúc có thể đạt hit ratio 99% nhưng trả category IDs hoặc ranking stale sau một cập nhật; một String snapshot có TTL quá dài có thể trả giá cũ. Mục tiêu là **độ trễ thấp + tải nguồn giảm + dữ liệu đúng scope/version/freshness + memory được giới hạn**, không phải tối đa hóa hit rate bằng mọi giá.

## 18. Bài thực hành: thiết kế Redis cache cho catalog trên tám Spring Boot pods

### 18.1. Bối cảnh

Bạn xây hệ thống DATA_CACHING với:

- 8 pod Spring Boot, mỗi pod có Caffeine L1; Redis L2 dùng chung; PostgreSQL là nguồn chân lý.
- 500.000 sản phẩm thuộc nhiều tenant và locale; 1.000 sản phẩm nóng nhận 70% request.
- Một trang sản phẩm cần **toàn bộ snapshot**; một API khác chỉ cần `priceMinor` và `currency`.
- Trang danh mục cần kiểm tra `productId` có thuộc category hay không.
- Trang “bán chạy” cần **top 20 theo score** với thứ hạng, cập nhật mỗi vài phút.
- Feed cần lưu **100 thông báo gần nhất**; một luồng khác dùng event để invalidation.
- Product description cho phép stale trong budget đã được chấp thuận; giá chốt đơn phải được xác minh từ DB transaction.
- Redis đôi lúc evict một số hot keys hoặc đổi primary; request đến liên tục khi hệ thống phục hồi.

### Nhiệm vụ 1 — chọn kiểu theo thao tác, không theo tên object

Điền thiết kế sau và giải thích:

| Logical item | Redis type đề xuất | Lệnh đọc/ghi chính | TTL/invalidation |
| --- | --- | --- | --- |
| Snapshot product đầy đủ | String hoặc Hash nếu có lập luận | `GET/SET EX` hoặc `HMGET/HSET` | Revision/freshUntil, event theo product |
| Hai field giá/tiền tệ | Hash nếu field read chiếm đa số; hoặc String nhỏ riêng | `HMGET` / `GET` | Business freshness ngắn, không trộn revision |
| IDs thuộc category | Set | `SISMEMBER`, `SADD`, `SREM` | Event khi membership đổi, TTL cả Set |
| Top 20 sản phẩm bán chạy | Sorted Set | `ZADD`, `ZRANGE REV` | Ranking revision/day, TTL key |
| 100 thông báo gần nhất | List nếu chỉ hiển thị feed | `LPUSH`, `LTRIM`, `LRANGE` | TTL + giới hạn chiều dài |
| Invalidation events cần replay | Stream hoặc broker bền | `XADD`/`XREADGROUP` | Retention + consumer lifecycle; fanout rõ |
| Số user xem unique gần đúng | HyperLogLog | `PFADD`/`PFCOUNT` | TTL theo bucket thời gian |

**Không phải mọi dòng chỉ có một đáp án:** nếu hệ có nhiệm vụ khác hoặc consistency khác, representation có thể khác; điểm cần chứng minh là **read/write pattern, cost, expiration và fault semantics**.

### Nhiệm vụ 2 — thực hành Redis commands với keys giả định

**A. String snapshot có TTL cùng lệnh**

~~~redis
SET lab:catalog:v1:P123 "{\"revision\":21,\"priceMinor\":450000}" EX 60
GET lab:catalog:v1:P123
TTL lab:catalog:v1:P123
TYPE lab:catalog:v1:P123
~~~

**B. Hash field reads**

~~~redis
HSET lab:product-hash:P123 revision 21 priceMinor 450000 currency VND
EXPIRE lab:product-hash:P123 60
HMGET lab:product-hash:P123 priceMinor currency
HGETALL lab:product-hash:P123
TTL lab:product-hash:P123
~~~

**C. Set membership**

~~~redis
SADD lab:category:C17 P123 P124 P125
SISMEMBER lab:category:C17 P123
SREM lab:category:C17 P125
SCARD lab:category:C17
~~~

**D. Ranking bằng Sorted Set**

~~~redis
ZADD lab:top-selling 87 P123 65 P124 102 P125
ZRANGE lab:top-selling 0 1 REV WITHSCORES
ZSCORE lab:top-selling P125
ZREVRANK lab:top-selling P123
~~~

**E. List bounded feed**

~~~redis
LPUSH lab:feed:U77 n301 n302 n303
LTRIM lab:feed:U77 0 1
LRANGE lab:feed:U77 0 -1
LLEN lab:feed:U77
~~~

Chỉ chạy các lệnh trên trong **Redis local/test namespace được phép**, không dùng Redis production hay truy cập dữ liệu thật. Các commands demo chưa đều đặt TTL; mục tiêu bài tập là chọn type và quan sát hành vi, sau đó **bổ sung TTL đúng cho mỗi cache key** khi hoàn thiện thiết kế. Các `lab:*` keys phải được dọn có kiểm soát trong môi trường thử.

### Nhiệm vụ 3 — phân tích consistency và memory

Giả sử database có revision 22 nhưng một loader A đã lấy revision 21 trước commit:

1. Với String `SET` vô điều kiện, điều gì xảy ra nếu A ghi sau consumer đã publish v22?
2. Với Hash, liệu `HSET priceMinor` từ v22 và `HSET currency` từ v21 có thể làm snapshot trộn revision?
3. Nếu bạn `DEL` key, Lua revision guard trong mục 13 có còn nhớ v22 không? Cần metadata nào ở nguồn đáng tin hơn?
4. Nếu category Set chứa 1.000.000 IDs, vì sao `SMEMBERS` ở request path nguy hiểm hơn `SISMEMBER`?
5. Nếu toàn bộ 500.000 sản phẩm được đặt thành **một Hash key**, eviction một key gây hậu quả gì so với 500.000 String keys?
6. Nếu Redis key TTL 120 giây còn snapshot đã 119 giây tuổi, L1 có được tự cấp 30 giây mới không?

Trả lời bằng một bảng **risk → mitigation → residual risk**, thay vì chỉ nêu tên lệnh.

### Nhiệm vụ 4 — fault injection

Tạo test với các tình huống:

~~~text
T1: Redis GET key -> nil; loader nạp DB thành công.
T2: Redis GET timeout; không biến thành NotFound hoặc mọi request fallback DB.
T3: 1000 request cùng miss P123; giới hạn số source loaders.
T4: Writer commit revision 22; loader revision 21 kết thúc muộn.
T5: Hash update chỉ priceMinor, revision mới, field khác vẫn từ bản cũ.
T6: Redis maxmemory làm evict một key lớn.
T7: Redis Cluster route một MGET/script qua nhiều hash slots.
T8: Pod A nhận invalidation, pod B offline bỏ lỡ fanout.
T9: JSON module không có; không gửi JSON.GET vào Redis core.
T10: Redis failover làm key/revision đã ACK không còn ở primary mới.
~~~

Đo **response correctness**, không chỉ Redis status codes. Kiểm các metrics: `sourceRevision`, `freshUntil`, payload bytes, Redis p95/p99, source QPS, hit/miss, heap/GC, key size, retry attempts và load concurrency.

### Nhiệm vụ 5 — benchmark String vs Hash vs JSON module

Với 100.000 products, chạy hai phân phối:

- **A:** 90% đọc full object, 10% update full snapshot.
- **B:** 90% `HMGET` hai fields, 10% cập nhật riêng price.

Đo ở cùng môi trường, cùng source/value size, cùng TTL, cùng số client/pod. Không chỉ dùng median Redis command latency; đo **end-to-end Spring API latency**, CPU/GC, serialized bytes, memory và khả năng invalidation. Nếu RedisJSON không có trong deployment, ghi “unsupported”, không tự giả lập `JSON.GET` bằng `GET` rồi gọi kết quả là benchmark cùng cấu trúc.

**Kỳ vọng lập luận:** một String đơn giản có thể thắng ở workload full snapshot; Hash có thể thắng khi thường chỉ cần một vài field; mọi lựa chọn vẫn cần TTL, version checks và capacity policy.

## 19. Checklist lựa chọn, lỗi thường gặp và câu hỏi tự kiểm tra

### 19.1. Checklist trước khi triển khai

| Mục kiểm tra | Câu hỏi |
| --- | --- |
| Logical item | Một mục cache đại diện snapshot/collection nào, do service nào sở hữu? |
| Access pattern | Read full value, field, membership, rank, feed hay event log? |
| Key scope | Tenant/locale/currency/segment/schema version có đúng và đủ? |
| Data type | Redis String, Hash, Set, ZSet, List hay Stream phản ánh semantics? |
| Serializer | Java value được encode thế nào, schema/version có tương thích? |
| TTL | Expiration cả key hay yêu cầu per-field/member? Client và Redis version có hỗ trợ? |
| Freshness | `sourceRevision` và `freshUntil` có được mang xuyên tầng? |
| Invalidation | DB commit, outbox, Redis L2 và Caffeine L1 có protocol rõ? |
| Atomicity | Một lệnh đủ chưa? Có read–modify–write/lost update/stale fill không? |
| Memory | Key count, big key, `maxmemory`, eviction domain, replicas có fit budget? |
| Cluster | Multi-key/script có cùng hash slot khi cần không? Client có xử lý routing? |
| Failure modes | Redis miss khác unavailable; failover có thể làm mất value/revision? |
| Stampede | Có single-flight, bounded loading, timeout/retry budget không? |
| Observability | Hit/miss, Redis p99, DB QPS, bytes, stale mismatch, eviction đã đo? |

### 19.2. Những nhầm lẫn cần tránh

1. **“Java object phải dùng Redis Hash.”** Không đúng; object có thể là một String serialized snapshot, Hash chỉ phù hợp khi access pattern cần fields.
2. **“HSET field mới sẽ tự đặt lại TTL theo cấu hình.”** Không đúng nếu không có explicit policy/lệnh phù hợp; Hash key mới có thể không có TTL.
3. **“Set giữ thứ tự insertion.”** Không đúng; dùng List cho thứ tự push hoặc Sorted Set cho ranking theo score.
4. **“ZSet score là thời gian hết hạn member.”** Không đúng; phải cleanup theo cutoff, hoặc có một policy khác; `EXPIRE` áp dụng cả key.
5. **“XREADGROUP gửi một event tới mọi pod trong group.”** Không đúng; consumer group có semantics chia việc.
6. **“String chứa JSON là RedisJSON.”** Không đúng; JSON path commands phụ thuộc module/khả năng được triển khai.
7. **“HGETALL luôn rẻ vì Redis ở memory.”** Không đúng với key rất lớn; còn network và deserialize cost.
8. **“Lệnh Redis nguyên tử nên DB và cache nhất quán.”** Không đúng; transaction nguồn và version/freshness vẫn cần thiết.
9. **“Evict Redis L2 thì Caffeine L1 cũng mất.”** Không tự động; mỗi JVM có cache riêng.
10. **“TTL 90s từ lúc load cache bằng tuổi nguồn 90s.”** Không đúng khi snapshot được mang qua tầng hoặc restore từ bản cũ.

### 19.3. Câu hỏi tự kiểm tra

1. Khi 95% request đọc toàn bộ ProductSnapshot, vì sao Redis String có thể phù hợp hơn Hash?
2. Khi mỗi request chỉ đọc hai field của một object có 40 fields, lợi ích và rủi ro của Hash là gì?
3. Redis key có thể vừa là String vừa là Hash không? Lệnh `HGET` vào String dẫn tới điều gì?
4. Làm sao chọn giữa Set và Sorted Set khi tính năng vừa hỏi membership vừa hiển thị top-N?
5. `LPUSH`/`LTRIM` khác `XADD`/`XREADGROUP` về mục tiêu dữ liệu và delivery ra sao?
6. Vì sao RedisJSON không thể được mặc định có trên mọi Redis endpoint?
7. Redis `EXPIRE hashKey` áp dụng cho toàn bộ Hash hay tự hết hạn từng field?
8. Vì sao cập nhật vài field liên tiếp có thể tạo snapshot trộn hai revisions?
9. Vì sao `SET ... NX` hoặc `HSET` nguyên tử không tự ngăn loader revision cũ overwrite?
10. Nếu một key đã `DEL`, Lua guard so revision cũ trong chính key có còn bảo vệ được không?
11. Tại sao không nên giữ mọi product IDs của một tenant trong một Hash key khổng lồ?
12. Redis Cluster ảnh hưởng gì tới `MGET` và scripts truy cập nhiều keys?
13. Nếu Redis L2 có snapshot đã 119 giây tuổi nhưng Caffeine L1 vừa nạp, cần tính TTL L1 theo mốc nào?
14. Vì sao Redis outage phải khác cache miss trong xử lý lỗi?
15. Metrics nào chứng minh lựa chọn data type giúp giảm bytes, latency và source QPS mà vẫn giữ revision/freshness?

**Tiêu chí hoàn thành:** bạn chọn **Redis data type theo cách truy cập và vòng đời của logical cache item**, không theo tên object Java; biết dùng String cho snapshot, Hash cho field access, Set cho membership, Sorted Set cho ranking, List cho feed đơn giản và Stream cho event log khi đúng yêu cầu. Bạn kiểm soát TTL, eviction, serialization, atomic updates, invalidation, read–invalidate–put và khả năng mất cache khi failover; tích hợp Spring Data Redis/Caffeine với timeout và source load budget. Cuối cùng, bạn **chứng minh lựa chọn bằng số liệu đo** về Redis bytes/p95/p99, memory, cache hit/miss, DB QPS và data age — để module **DATA_CACHING** đạt hiệu năng mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng.
