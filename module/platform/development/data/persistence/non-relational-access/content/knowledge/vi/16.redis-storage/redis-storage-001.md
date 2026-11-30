# Redis dưới vai trò kho dữ liệu và ranh giới với chức năng bộ nhớ đệm

## 1. Đặt vấn đề: Redis có phải chỉ là cache?

Redis thường được giới thiệu như một hệ thống key–value tốc độ cao, chủ yếu lưu dữ liệu trong bộ nhớ. Vì vậy, nhiều người mặc định Redis **chỉ là bộ nhớ đệm**. Kết luận đó không đầy đủ: Redis còn cung cấp các cấu trúc dữ liệu, phép cập nhật nguyên tử, TTL, persistence, replication, Streams và cơ chế mở rộng theo cluster. Redis có thể là **nơi giữ trạng thái chính** của một số nghiệp vụ nếu hợp đồng về mất dữ liệu, độ bền, tính nhất quán và khả năng khôi phục cho phép.

Điểm cần phân biệt không phải “dữ liệu nằm trong RAM hay trên đĩa”, mà là **ai được quyền quyết định giá trị đúng** và **điều gì xảy ra khi Redis không còn dữ liệu**.

Hãy xét hai tính năng của một ứng dụng Java bán hàng:

- **Cache chi tiết đơn hàng:** MongoDB lưu đơn `O-108` có trạng thái `PAID`. Redis giữ bản sao JSON để tăng tốc `GET /orders/O-108`. Nếu Redis mất key, ứng dụng có thể đọc lại MongoDB.
- **Trạng thái người dùng đang trực tuyến:** Redis lưu heartbeat có TTL. Nếu quá hạn và không có heartbeat mới, sản phẩm có thể coi người dùng *không có tín hiệu hoạt động gần đây*. Không nhất thiết có một bản ghi MongoDB chứa trạng thái online giống hệt.

Trong ví dụ thứ nhất, Redis là **cache dẫn xuất**, không phải nguồn dữ liệu có thẩm quyền. Trong ví dụ thứ hai, Redis có thể là **nguồn trạng thái online tạm thời**, với điều kiện sản phẩm chấp nhận sự không chắc chắn khi heartbeat bị mất, mạng lỗi hoặc failover.

Đây là bài thuộc chương **Redis lưu trữ** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát ứng dụng Java truy cập các mô hình NoSQL document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, gồm lựa chọn driver, đọc/ghi, index, nhất quán, giao dịch, mở rộng và lỗi. Bài này giúp bạn:

1. Phân biệt Redis là **source of truth**, **cache**, **projection**, hay **lớp điều phối tạm thời**.
2. Thiết kế hợp đồng về TTL, eviction, persistence, replication, failover và mức mất dữ liệu có thể chấp nhận.
3. Dùng đúng Redis String, Hash, Set, Sorted Set, List, Stream theo access pattern thay vì ép mọi dữ liệu vào một chuỗi JSON.
4. Thực hành Java với Jedis: lưu trạng thái có TTL, đọc cache-aside từ MongoDB và xử lý lỗi cache.
5. Hiểu tính nguyên tử của lệnh đơn, `MULTI/EXEC`, Lua script và giới hạn khi thao tác liên quan nhiều kho dữ liệu.
6. Kiểm thử các trường hợp cache mất, dữ liệu nguồn thay đổi, Redis failover, hết TTL và bộ nhớ đầy.

> **Nguyên tắc nền tảng:** Nếu Redis biến mất, câu hỏi đầu tiên không phải “khôi phục Redis nhanh thế nào?” mà là **“nghiệp vụ nào mất sự thật và nghiệp vụ nào chỉ chậm đi vì phải dựng lại bản sao?”**

## 2. Redis là gì trong mô hình truy cập dữ liệu?

Redis là một hệ lưu trữ dạng **key–value có kiểu dữ liệu phong phú**, thực thi các lệnh trên server và có các lựa chọn persistence/replication. Một key trong Redis có thể mang giá trị String, Hash, List, Set, Sorted Set hoặc cấu trúc khác; Redis không phải một database document BSON như MongoDB.

~~~mermaid
flowchart TD
    API["Ứng dụng Java"]
    R["Redis\nkey → value có kiểu"]
    M["MongoDB\nnguồn document"]
    C["Cassandra\nwide-column projection"]
    G["Neo4j\ngraph projection"]
    API -->|"GET/SET/HGET/ZADD/..."| R
    API -->|"Document read/write"| M
    API -->|"CQL query"| C
    API -->|"Cypher query"| G
    M -.->|"Có thể sinh cache / events"| R
~~~

Redis giải quyết nhiều bài toán khác nhau:

| Trường hợp | Redis giữ loại dữ liệu nào? | Vai trò phù hợp | Cần hỏi thêm |
|---|---|---|---|
| Cache đơn hàng | Bản sao trạng thái từ MongoDB | Cache dẫn xuất | TTL, invalidation, stale read, tái tạo |
| Online presence | Heartbeat có thời hạn | Trạng thái tạm thời có thể có thẩm quyền | Khi mất key/mạng có coi là offline chắc chắn không? |
| Rate limiter | Bộ đếm theo cửa sổ thời gian | Trạng thái điều phối tạm thời | Fail-open/fail-closed, mất counter có rủi ro gì? |
| Bảng xếp hạng ngày | Sorted Set điểm hiện hành | Store chính hoặc projection, tùy nguồn điểm | Điểm có thể tái tính từ event không? |
| Giỏ hàng đang chỉnh sửa | Hash/JSON/String theo phiên | Có thể là nguồn chính **nếu chấp nhận hợp đồng độ bền** | Mất dữ liệu hoặc ghi trễ ảnh hưởng doanh thu thế nào? |
| Trạng thái thanh toán | Bản sao để hiển thị | Thường **không** nên là trọng tài duy nhất | Ai xác nhận tiền đã chuyển? Cần ledger/giao dịch nào? |
| Phát thông điệp | Pub/Sub hoặc Streams | Fan-out tạm thời hoặc log có retention | Có cần lưu, ack, replay, dedup, bảo toàn sau failover? |

Chính **hợp đồng nghiệp vụ**, không phải tên hệ thống Redis, quyết định vai trò của key.

## 3. Ranh giới của ba khái niệm: authoritative, cache, projection

### 3.1. Kho dữ liệu có thẩm quyền (authoritative store)

Một kho **có thẩm quyền** khi ứng dụng xem trạng thái trong kho đó là cơ sở quyết định hợp lệ cho nghiệp vụ. Ví dụ, nếu bộ đếm quota của một endpoint chỉ được lưu trong Redis và không thể tái dựng chính xác từ dữ liệu khác, Redis đang là nguồn của quota đó, dù quota có TTL ngắn.

Khi Redis là authoritative, cần có câu trả lời cho:

- Sau phản hồi ghi thành công, có thể mất bao nhiêu thay đổi khi node crash hoặc failover?
- Lỗi Redis có khiến nghiệp vụ phải ngừng hoặc chuyển sang một cơ chế an toàn khác?
- Bản sao và persistence có đáp ứng RPO/RTO không?
- Có backup, phục hồi, kiểm tra tính toàn vẹn và thao tác đối soát không?
- Nếu key bị xóa, expire hoặc evict thì đó là **hành vi nghiệp vụ hợp lệ** hay **mất dữ liệu ngoài ý muốn**?

Một key authoritative có thời hạn hợp lệ vẫn có thể hết TTL theo thiết kế. “Có thẩm quyền” **không có nghĩa phải tồn tại vĩnh viễn**; nó có nghĩa trạng thái và cách hết hạn được xem là sự thật của một chức năng cụ thể.

### 3.2. Cache dẫn xuất

Một cache chứa dữ liệu có thể **tái tạo từ nguồn khác có thẩm quyền**. Ví dụ Redis key `order-summary:v2:TENANT-A:O-108` có thể được tạo lại bằng truy vấn `commerce.orders` trong MongoDB.

Với cache:

- **Cache miss** là tình huống bình thường, không phải dữ liệu nghiệp vụ biến mất.
- Xóa hoặc evict cache có thể được chấp nhận, miễn hệ thống vẫn lấy lại đúng dữ liệu từ nguồn.
- Cache có thể bị trễ; phải định nghĩa khi nào dữ liệu cũ được chấp nhận.
- Lỗi cache không nên được xử lý như bằng chứng nguồn dữ liệu không tồn tại.
- Tính đúng đắn của dữ liệu vẫn được quyết định bởi MongoDB hoặc kho nguồn khác, không bởi bản sao Redis.

### 3.3. Projection hoặc materialized view

Projection là một dạng dữ liệu dẫn xuất **được tổ chức cho một kiểu truy vấn cụ thể**. Ví dụ tổng số đơn từng khách, điểm xếp hạng theo ngày hoặc danh sách đơn gần đây. Redis có thể là nơi chứa projection bằng Sorted Set/Hash. Nếu projection được tạo từ sự kiện MongoDB, yêu cầu vận hành thường bao gồm checkpoint, idempotency, lag và khả năng rebuild.

**Cache và projection không hoàn toàn đồng nghĩa:** cache thường giữ kết quả đọc có thể hết hạn linh hoạt; projection có thể là một cấu trúc truy vấn được duy trì chủ động bởi event consumer. Cả hai đều có thể không phải nguồn có thẩm quyền.

### 3.4. Bảng quyết định nhanh

| Câu hỏi | Nếu trả lời “có” | Hướng thiết kế |
|---|---|---|
| Mất toàn bộ key Redis vẫn dựng lại được từ MongoDB/Cassandra/Neo4j hoặc event log? | Có | Redis nhiều khả năng là cache/projection |
| Redis là bản duy nhất ghi nhận quyết định nghiệp vụ? | Có | Đối xử như authoritative store; thiết kế durability/backup/failure |
| Dữ liệu có giá trị chỉ vài giây/phút, mất dữ liệu có thể chấp nhận? | Có | Redis authoritative tạm thời có thể phù hợp |
| Mất một ghi thành công có gây trừ tiền hai lần, mất đơn hoặc cấp quyền sai? | Có | Không chỉ dựa vào Redis mặc định; yêu cầu thiết kế bảo đảm mạnh hơn |
| Có cần truy vấn lịch sử chính xác sau nhiều tháng? | Có | Không dựa vào key TTL ngắn; thiết kế history/archive riêng |
| Có thể làm việc khi Redis tạm thời không sẵn sàng? | Có | Định nghĩa fallback, tải lên nguồn và điều kiện stale |

## 4. Cách Redis lưu dữ liệu: cấu trúc quyết định access pattern

Redis không bắt buộc bạn lưu mọi thứ thành JSON String. Các kiểu dữ liệu mang theo thao tác có thể thực hiện ngay trên server.

| Kiểu | Lệnh đại diện | Trường hợp phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| **String** | `GET`, `SET`, `INCR` | JSON cache, token tham chiếu, bộ đếm | String lớn, sai kiểu, bộ đếm không idempotent |
| **Hash** | `HGET`, `HSET`, `HGETALL` | Thuộc tính nhỏ của giỏ hàng/trạng thái | Hash không giới hạn, cập nhật rời rạc |
| **Set** | `SADD`, `SISMEMBER`, `SREM` | Membership, tập ID không thứ tự | Tập quá lớn, chi phí quét |
| **Sorted Set** | `ZADD`, `ZINCRBY`, `ZRANGE` | Leaderboard, ranking theo score | Score kiểu số thực, thứ tự hòa, tăng trùng |
| **List** | `LPUSH`, `LPOP`, `LRANGE` | Hàng đợi/list đơn giản | Không tự có ack/replay bền vững |
| **Stream** | `XADD`, `XREADGROUP`, `XACK` | Dòng sự kiện, consumer groups | Cần retention, pending recovery, dedup, persistence |
| **Bitmap/HyperLogLog và cấu trúc chuyên biệt** | Tùy kiểu | Tracking tập hợp, ước lượng | Độ chính xác và giới hạn bộ nhớ khác nhau |

### 4.1. String: cache hoặc trạng thái số

~~~redis
SET order-summary:v2:TENANT-A:O-108 "{\"status\":\"PAID\",\"version\":8}" EX 300
GET order-summary:v2:TENANT-A:O-108
TTL order-summary:v2:TENANT-A:O-108
~~~

`EX 300` đặt TTL cho **toàn key** là 300 giây. Nó không ghi lại phiên bản cũ của document. Khi dữ liệu gốc được cập nhật, cache phải được invalidated hoặc điều chỉnh theo cơ chế nhất quán đã chọn.

Ví dụ counter:

~~~redis
INCR rate:v1:TENANT-A:U-19:20261129
EXPIRE rate:v1:TENANT-A:U-19:20261129 86400
~~~

Hai lệnh riêng không phải một đơn vị atomic chung: nếu tiến trình chết sau `INCR` nhưng trước `EXPIRE`, key có thể không có TTL mong muốn. Khi invariant yêu cầu “tăng và thiết lập expiry” cùng lúc, dùng transaction/Lua script phù hợp. Hơn nữa, một retry `INCR` có thể tăng hai lần; phải xác định đó là hai lượt thử hợp lệ hay một request bị phát lại.

### 4.2. Hash: lưu thuộc tính có thể chỉnh sửa độc lập

~~~redis
HSET cart:v1:TENANT-A:U-19 BOOK-01 2 PEN-02 1
HGET cart:v1:TENANT-A:U-19 BOOK-01
HGETALL cart:v1:TENANT-A:U-19
EXPIRE cart:v1:TENANT-A:U-19 604800
~~~

Hash tiện để cập nhật một mặt hàng mà không ghi lại toàn JSON. Nhưng `HGETALL` trên hash cực lớn có thể trả rất nhiều dữ liệu; giới hạn số mặt hàng, dung lượng và kiểu số ở service. TTL của key áp dụng cho **cả hash**. Nếu nghiệp vụ cần TTL từng mặt hàng, phải chọn mô hình khác hoặc tính năng chuyên biệt được kiểm chứng theo phiên bản Redis sử dụng.

### 4.3. Sorted Set: ranking theo score

~~~redis
ZADD leaderboard:2026-11 10 user:19 20 user:21
ZINCRBY leaderboard:2026-11 5 user:19
ZREVRANGE leaderboard:2026-11 0 9 WITHSCORES
~~~

Redis duy trì thứ tự theo score cho Sorted Set. Đây là một ví dụ Redis có giá trị vượt khỏi cache truyền thống: nó thực hiện phép tính ranking ngay trong mô hình dữ liệu. Tuy nhiên, `ZINCRBY` không idempotent: consumer nhận trùng một sự kiện “thêm 5 điểm” có thể cộng hai lần. Nếu điểm có giá trị nghiệp vụ quan trọng, cần event ID/dedup hoặc projection có thể rebuild từ nguồn.

### 4.4. Streams không giống Pub/Sub

**Pub/Sub** phân phối tin tới subscriber đang kết nối; nó không phải hàng đợi bền vững để subscriber ngoại tuyến quay lại đọc mọi message bị bỏ lỡ.

**Redis Streams** lưu entry theo stream key, hỗ trợ đọc lại từ ID và consumer group/pending entries theo cơ chế của Redis. Ví dụ:

~~~redis
XADD audit:short-lived * type LOGIN userId U-19
XGROUP CREATE audit:short-lived login-consumers 0 MKSTREAM
XREADGROUP GROUP login-consumers worker-1 COUNT 10 STREAMS audit:short-lived >
~~~

Đây là lệnh minh họa; `XGROUP CREATE` chỉ cần chạy một lần cho một group, cần xử lý group đã tồn tại. Consumer phải xử lý retry/pending entries, `XACK` sau khi thực hiện hiệu ứng cần thiết và dedup theo event ID. Nếu stream bị `XTRIM` hoặc key bị expire, dữ liệu đã xóa không thể tự replay. Streams vẫn chịu mô hình persistence, replication và failover đã cấu hình của Redis.

## 5. TTL, expiration và eviction: cùng là mất key nhưng lý do khác nhau

### 5.1. TTL là phần của hợp đồng vòng đời

Redis hỗ trợ hết hạn key thông qua `EXPIRE`/`PEXPIRE` hoặc các tùy chọn expiry khi ghi. Xem:

~~~redis
SET session:v1:U-19:SID-81 active EX 1800
TTL session:v1:U-19:SID-81
PTTL session:v1:U-19:SID-81
EXISTS session:v1:U-19:SID-81
~~~

Kết quả thông dụng của `TTL`:

| Giá trị | Ý nghĩa |
|---|---|
| Số nguyên không âm | Số giây còn lại theo cách đo của lệnh |
| `-1` | Key tồn tại nhưng không có TTL |
| `-2` | Key không tồn tại |

Với `PTTL`, đơn vị là mili giây. Không xem `TTL=-2` là bằng chứng “người dùng đã tự đăng xuất”; key có thể hết hạn hợp lệ, bị xóa, evict, không được replication sang node đang đọc hoặc Redis đang có lỗi/sự cố. Cần hợp đồng trạng thái có ý nghĩa, ví dụ **active within last N seconds** thay vì “chắc chắn đang online”.

### 5.2. Các lệnh có thể thay đổi TTL

Một số lưu ý:

- `SET key value` thông thường **thay thế giá trị và xóa TTL hiện tại** nếu không yêu cầu giữ TTL/đặt expiry mới. Dùng tùy chọn phù hợp nếu cần.
- `INCR`/`HSET` cập nhật nội dung của key đã tồn tại thường **không đặt lại TTL** của key; nếu key chưa tồn tại, cũng không tự thêm expiry theo mong muốn.
- `PERSIST key` loại bỏ thời gian hết hạn.
- TTL của một Hash/List/Sorted Set cơ bản gắn với **key**, không mặc định là TTL riêng của từng phần tử.

Test thời hạn phải xét chính xác cách key được tạo, làm mới và ghi đè. Với session/heartbeat, nên chốt quy tắc **sliding expiration** hay **absolute expiration**. Cố ý giữ “hết hạn tối đa vào 18:00” khác với mỗi request gia hạn thêm 30 phút.

### 5.3. Eviction không phải expiration

**Expiration** xảy ra vì key đạt thời điểm hết hạn được cấu hình. **Eviction** xảy ra khi chính sách `maxmemory-policy` và áp lực bộ nhớ cho phép Redis loại key để giải phóng RAM.

| Chính sách (ví dụ) | Ý tưởng | Hệ quả |
|---|---|---|
| `noeviction` | Không chủ động evict theo bộ nhớ khi đạt giới hạn | Các lệnh ghi có thể bị từ chối vì bộ nhớ; không có nghĩa lưu trữ là vô hạn |
| `allkeys-lru` | Có thể evict các key theo xấp xỉ LRU trên toàn keyspace | Key không TTL vẫn có thể mất do eviction |
| `allkeys-lfu` | Có thể evict các key dựa trên tần suất truy cập xấp xỉ | Cần hiểu workload nóng/lạnh |
| `volatile-lru` | Chọn trong các key có expiry | Key không TTL ít bị eviction theo policy này, nhưng write có thể thất bại |
| `volatile-ttl` | Ưu tiên key có thời hạn còn ngắn hơn trong tập có expiry | Không đảm bảo loại đúng từng key theo business priority |

Các chính sách cụ thể phụ thuộc phiên bản/cấu hình Redis. **Nếu Redis lưu một sự thật nghiệp vụ không được phép biến mất, không chọn chính sách có thể evict key đó** rồi xem cache miss như kết quả hợp lệ. Tách workload cache và authoritative ra instance/cluster hoặc ít nhất namespace/quota và chiến lược vận hành riêng; một `maxmemory-policy` áp dụng theo phạm vi instance, không phải chính sách bảo vệ riêng từng prefix theo mặc định.

## 6. Persistence: Redis có thể ghi đĩa, nhưng “OK” không mặc nhiên bằng durable commit

### 6.1. RDB snapshot

Redis có thể ghi **RDB snapshot** để lưu trạng thái tại một thời điểm và phục hồi khi khởi động. Nếu chỉ dựa trên snapshot, những thay đổi sau snapshot cuối có thể chưa được ghi vào file bền vững khi Redis crash.

RDB thường phù hợp cho snapshot, backup và phục hồi tương đối nhanh theo kích thước dữ liệu, nhưng mức mất dữ liệu tiềm năng cần xét lịch lưu snapshot, cơ chế copy, lỗi I/O và tính hợp lệ của bản backup. Không suy ra RPO từ việc “đã bật RDB” mà không kiểm thử.

### 6.2. AOF append-only file

Redis hỗ trợ **AOF** để ghi các thao tác thay đổi trạng thái ra log bền vững theo chính sách đồng bộ đĩa. Những cấu hình thường được nhắc đến:

| `appendfsync` | Ý tưởng | Đánh đổi cần hiểu |
|---|---|---|
| `always` | Yêu cầu fsync theo chính sách gần với mỗi lệnh ghi | Giảm một số cửa sổ mất dữ liệu nhưng tăng chi phí I/O/latency |
| `everysec` | Thường fsync theo chu kỳ khoảng một giây | Có thể mất phần thay đổi gần nhất khi crash; không phải SLA mất chính xác một giây trong mọi lỗi |
| `no` | Để hệ điều hành quyết định khi nào đồng bộ | Cửa sổ mất dữ liệu khó dự đoán hơn |

AOF rewrite giúp tổ chức lại log/persistence theo cơ chế Redis; nó không thay thế việc kiểm tra backup và khả năng restore. Cả RDB lẫn AOF đều cần quản lý dung lượng đĩa, quyền file, mã hóa/backup phù hợp và kiểm tra lỗi.

### 6.3. Replication và failover

Redis primary có thể gửi thay đổi tới replica **bất đồng bộ**. Khi primary trả lời `OK`, replica có thể chưa nhận lệnh cuối. Nếu primary thất bại rồi failover sang replica chưa bắt kịp, một ghi đã được client nhìn nhận thành công **có thể không còn** trên primary mới.

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant P as Redis primary
    participant R as Redis replica
    A->>P: SET cart:U-19 ...
    P-->>A: OK
    Note over P,R: Replica chưa nhận ghi cuối
    P-xR: Primary lỗi trước replication hoàn tất
    Note over R: Replica được promote
    A->>R: GET cart:U-19
    R-->>A: nil hoặc bản cũ
~~~

Lệnh `WAIT` có thể chờ một số replica xác nhận đã nhận các ghi trước đó, giúp cải thiện một số tình huống mất dữ liệu. Tuy nhiên, **`WAIT` không biến Redis thành một hệ commit đồng thuận có bảo đảm linearizability/độ bền tuyệt đối qua mọi failover**. Cần kiểm tra cả chính sách persistence, topology, Redis Sentinel/Cluster, tình huống partition và yêu cầu RPO của sản phẩm.

### 6.4. RPO/RTO và kế hoạch khôi phục

Nếu Redis có thẩm quyền, đặt rõ:

- **RPO:** mức mất dữ liệu tối đa có thể chấp nhận trong sự cố.
- **RTO:** thời gian mục tiêu đưa dịch vụ trở lại.
- **Backup/restore:** tập dữ liệu nào được backup, lịch kiểm tra restore và khả năng giải mã.
- **Degraded mode:** từ chối ghi, chuyển sang chế độ read-only, hay tiếp tục với rủi ro được công bố.
- **Đối soát:** sau failover/recovery, có cần tái tính state từ event khác hoặc xác minh bằng transaction log ngoài Redis không?

Một feature leaderboard giải trí có thể chấp nhận rebuild vài phút điểm từ event gốc. Một ledger thanh toán không nên chấp nhận mất một giao dịch chỉ vì Redis hoạt động nhanh.

## 7. Redis là nguồn chính: ví dụ trạng thái online tạm thời

### 7.1. Định nghĩa hợp đồng thay vì hứa quá mức

Giả sử sản phẩm hiển thị một dấu chấm “hoạt động gần đây”. Ứng dụng nhận heartbeat định kỳ, lưu key có TTL 60 giây. Có thể dùng Redis như nguồn hiện hành cho **tín hiệu presence**, với các giả định:

1. Trạng thái được định nghĩa là **đã nhận heartbeat trong cửa sổ 60 giây**, không phải “thiết bị chắc chắn đang kết nối”.
2. Không có heartbeat vì kết nối mạng lỗi có thể khiến người dùng đang hoạt động bị đánh dấu không hoạt động; UI chấp nhận sai lệch tạm thời.
3. Mất Redis có thể làm mất presence trong thời gian ngắn; client sẽ gửi heartbeat lại.
4. Không dùng presence này làm bằng chứng bảo mật, xử lý thanh toán hoặc xác nhận user đã đăng xuất.

Lệnh:

~~~redis
SET presence:v1:TENANT-A:U-19 active EX 60
GET presence:v1:TENANT-A:U-19
TTL presence:v1:TENANT-A:U-19
~~~

Một lệnh `SET ... EX` đặt giá trị và expiry cùng thao tác. Nếu nhiều session của một người dùng cần độc lập, cần mô hình **key theo session** hoặc một aggregate với xử lý heartbeat/expiry riêng; một key chung đơn giản không phân biệt device.

### 7.2. Java Jedis: heartbeat có TTL

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.params.SetParams;

import java.util.Objects;
import java.util.regex.Pattern;

public final class PresenceStore {
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private final JedisPool pool;

    public PresenceStore(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public boolean heartbeat(String tenantId, String userId) {
        if (tenantId == null || userId == null
                || !ID.matcher(tenantId).matches()
                || !ID.matcher(userId).matches()) {
            throw new IllegalArgumentException("invalid identity scope");
        }
        String key = "presence:v1:" + tenantId + ":" + userId;
        try (Jedis redis = pool.getResource()) {
            return "OK".equals(redis.set(
                    key, "active",
                    SetParams.setParams().ex(60)));
        }
    }

    public boolean hasRecentHeartbeat(
            String tenantId, String userId
    ) {
        if (tenantId == null || userId == null
                || !ID.matcher(tenantId).matches()
                || !ID.matcher(userId).matches()) {
            throw new IllegalArgumentException("invalid identity scope");
        }
        String key = "presence:v1:" + tenantId + ":" + userId;
        try (Jedis redis = pool.getResource()) {
            return redis.exists(key);
        }
    }
}
~~~

**Phạm vi của ví dụ:** `tenantId`, `userId` dùng để đặt tên key nhưng **vẫn phải được xác thực/ủy quyền trước khi gọi method**; regex chỉ kiểm tra cú pháp, không cấp quyền. `JedisPool` được tạo một lần và quản lý lifecycle ở ứng dụng; `Jedis` lấy từ pool phải được đóng/trả về pool sau mỗi thao tác. Với Redis Cluster, dùng driver/topology tương ứng, không giả định `JedisPool` đơn node tự định tuyến tất cả shard.

Hàm `hasRecentHeartbeat` trả `false` khi key không còn; **nếu Redis không truy cập được, driver ném lỗi** và API phải phân biệt `UNKNOWN`/unavailable với `OFFLINE` theo hợp đồng. Không nuốt lỗi Redis rồi công bố chắc chắn người dùng đã offline.

### 7.3. Khi nào Redis không nên là nguồn duy nhất?

Ví dụ giỏ hàng quan trọng có thể cần khôi phục các thay đổi đã xác nhận sau sự cố. Nếu chỉ lưu Redis và không có backup/persistence phù hợp, mất primary/eviction/hết TTL có thể làm mất giỏ. Phải quyết định rõ **khả năng mất giỏ có được chấp nhận**. Nếu không, có thể dùng MongoDB làm nguồn, Redis làm cache, hoặc thiết kế Redis authoritative với vận hành và bảo đảm được kiểm chứng chặt hơn. Không có một câu trả lời đúng cho mọi giỏ hàng.

## 8. Redis là cache của MongoDB: cache-aside

### 8.1. Luồng cache-aside

MongoDB lưu document đơn hàng gốc. Redis chỉ giữ bản tóm tắt để tăng tốc đọc.

~~~mermaid
flowchart TD
    A["GET /orders/O-108"]
    B["Redis GET order-summary:v2:tenant:order"]
    C{"Cache hit và hợp lệ?"}
    D["Trả dữ liệu cache"]
    E["MongoDB findById với tenant scope"]
    F{"Có dữ liệu nguồn?"}
    G["Encode bản tóm tắt + SET EX"]
    H["Trả dữ liệu nguồn"]
    I["Trả not found theo quyền/hợp đồng"]
    A --> B --> C
    C -->|"Có"| D
    C -->|"Không"| E --> F
    F -->|"Có"| G --> H
    F -->|"Không"| I
~~~

**Read path:** đọc cache trước; cache miss thì đọc MongoDB, trả kết quả và điền lại cache.

**Write path:** cập nhật/commit nguồn MongoDB trước, sau đó invalidate hoặc publish sự kiện cập nhật cache theo chính sách. Cache không được tự “thắng” MongoDB nếu hai nơi bất đồng.

### 8.2. Java minh họa cache-aside có fallback

Giả sử có hai interface do ứng dụng sở hữu:

~~~java
import java.util.Optional;

record OrderSummary(
        String orderId,
        String status,
        long version
) {}

interface OrderSource {
    Optional<OrderSummary> read(
            String authenticatedTenantId, String orderId);
}

interface OrderSummaryCodec {
    String encode(OrderSummary value);
    OrderSummary decode(String serialized);
}
~~~

Repository/cache service:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.exceptions.JedisException;

import java.util.Objects;
import java.util.Optional;

public final class CachedOrderReader {
    private final JedisPool pool;
    private final OrderSource source;
    private final OrderSummaryCodec codec;

    public CachedOrderReader(
            JedisPool pool,
            OrderSource source,
            OrderSummaryCodec codec
    ) {
        this.pool = Objects.requireNonNull(pool);
        this.source = Objects.requireNonNull(source);
        this.codec = Objects.requireNonNull(codec);
    }

    public Optional<OrderSummary> read(
            String authenticatedTenantId, String orderId
    ) {
        // Caller đã validate ID và kiểm tra quyền; key namespace
        // phải không cho delimiter/độ dài ngoài hợp đồng.
        String key = "order-summary:v2:"
                + authenticatedTenantId + ":" + orderId;

        try (Jedis redis = pool.getResource()) {
            String cached = redis.get(key);
            if (cached != null) {
                try {
                    return Optional.of(codec.decode(cached));
                } catch (RuntimeException malformedCache) {
                    // Bản cache sai schema không được thành source of truth.
                    redis.del(key);
                }
            }
        } catch (JedisException unavailableCache) {
            // Metric/tracing tại đây: lỗi cache không làm sai dữ liệu nguồn.
        }

        Optional<OrderSummary> fresh = source.read(
                authenticatedTenantId, orderId);
        fresh.ifPresent(value -> {
            try (Jedis redis = pool.getResource()) {
                redis.setex(key, 60, codec.encode(value));
            } catch (JedisException unavailableCache) {
                // Cache best-effort; không biến ghi cache hỏng
                // thành thất bại của lượt đọc MongoDB đã thành công.
            }
        });
        return fresh;
    }
}
~~~

Đây là ví dụ **best-effort cache-aside**, không phải đoạn triển khai production hoàn chỉnh: phải dùng DTO/codec an toàn, xác thực tenant, kiểm soát số byte, tracing, timeout, circuit breaker, negative cache policy và xử lý đọc cache sai version. Nếu `codec.decode` lỗi, thao tác `DEL` có thể cũng lỗi nhưng vẫn được bắt ở nhánh Redis. Lỗi từ MongoDB **không được nuốt** rồi trả `Optional.empty()` vì “không thể đọc nguồn” khác với “nguồn không có đơn”.

**Đặc biệt:** ví dụ này có thể trả **stale cache** khi Redis chứa bản cũ. Nếu endpoint hứa read-your-writes/monotonic reads, cần thêm `minimumVersion` hoặc read barrier phù hợp, không chỉ TTL 60 giây.

### 8.3. Cache-aside, write-through, write-behind

| Mô hình | Cách hoạt động | Ưu điểm | Điểm nguy hiểm |
|---|---|---|---|
| **Cache-aside** | App đọc Redis; miss đọc nguồn và điền cache; write ghi nguồn rồi invalidate | Đơn giản, cache độc lập | Stale fill race, stampede, invalidate thất bại |
| **Read-through** | Lớp cache/library chịu trách nhiệm đọc nguồn khi miss | Logic gọi nguồn tập trung | Cần hiểu đường read và error semantics của lớp cache |
| **Write-through** | Write đi qua một lớp bảo đảm ghi nguồn rồi duy trì cache theo hợp đồng | Cache thường gần nguồn hơn | Không có distributed atomic commit tự nhiên giữa Redis và MongoDB |
| **Write-behind/write-back** | Chấp nhận ghi vào cache/hàng đợi trước, đồng bộ nguồn sau | Độ trễ ghi thấp, có thể gom batch | Mất dữ liệu giữa ack và flush, khó đối soát; Redis tạm là nơi có thẩm quyền |

Tên pattern không thay thế thiết kế commit. Nếu API báo `201 Created` sau khi **chỉ ghi Redis** rồi hẹn ghi MongoDB sau, trong cửa sổ chưa flush Redis đang mang dữ liệu có thẩm quyền. Vì vậy phải thiết kế RPO, retry, durable log/outbox và recovery tương ứng; không được gọi nó là “cache thuần” rồi bỏ qua mất dữ liệu.

## 9. Cache invalidation khó hơn `DEL key`

### 9.1. Race khi điền lại bản cũ

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant M as MongoDB
    participant W as Writer B
    participant R as Redis
    A->>R: GET order (miss)
    A->>M: Read order version=7
    W->>M: Commit order version=8
    W->>R: DEL order cache
    A->>R: SET order version=7 EX 60
    Note over R: Cache chứa lại bản cũ sau invalidation
~~~

Chỉ dùng `DEL` sau mỗi ghi không ngăn được một loader đọc cũ điền lại cache **sau** invalidation. Cách xử lý tùy lời hứa nhất quán:

1. **Chấp nhận stale có giới hạn:** TTL ngắn + metric, nếu endpoint cho phép eventual consistency.
2. **Read barrier sau ghi:** API trả version mới; khi đọc, so version cache với mốc phiên, không trả bản thấp hơn.
3. **Version-aware cache fill:** chỉ ghi cache nếu version mới không nhỏ hơn version đã lưu, với CAS/Lua phù hợp.
4. **Invalidation có trình tự:** sử dụng event/outbox và chiến lược quản lý phiên bản/epoch; vẫn phải giải quyết cạnh tranh giữa refill và invalidate.
5. **Bypass cache cho thao tác quan trọng:** sau khi thanh toán, đọc trực tiếp nguồn cho trạng thái phải chính xác.

### 9.2. Lua script chặn ghi đè phiên bản cũ khi key còn tồn tại

~~~lua
-- KEYS[1] = cache key đã validate
-- ARGV[1] = newVersion (số nguyên tăng đơn điệu theo entity)
-- ARGV[2] = serialized payload đã được encode và giới hạn byte
-- ARGV[3] = TTL giây > 0
local version = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not version or version < 0 or version % 1 ~= 0
   or not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("invalid version/ttl")
end

local oldVersion = tonumber(redis.call("HGET", KEYS[1], "version"))
if oldVersion and oldVersion > version then
    return 0  -- không cho bản cũ thay bản mới đang có trong cache
end

redis.call("HSET", KEYS[1],
    "version", tostring(version),
    "payload", ARGV[2])
redis.call("EXPIRE", KEYS[1], ttl)
return 1
~~~

Script trên giả định key dùng Redis Hash, không phải String JSON của ví dụ `CachedOrderReader`. Các chiến lược là **lựa chọn thay thế**, không thể trộn cùng key namespace với hai Redis types khác nhau; phải thiết kế cache schema/reader tương ứng và đổi version key khi migrate.

**Giới hạn quan trọng:** nếu key đã bị `DEL` hoặc evict/expire, bản ghi `version=7` tới muộn vẫn có thể được cache điền lại vì không còn mốc `version=8` để so. Muốn bảo đảm read-your-writes nghiêm ngặt vẫn cần mốc đã xác nhận ở session/nguồn hoặc một fencing/version record được duy trì với hợp đồng thích hợp. Lua script trên chỉ chặn **hồi quy tại một key đang mang version mới**; nó không khiến Redis và MongoDB commit chung.

## 10. Tính nguyên tử và giao dịch trong Redis

### 10.1. Một lệnh đơn và chuỗi lệnh không giống nhau

`INCR counter`, `SADD key member` hay `SET key value NX EX ...` được thực hiện nguyên tử trong phạm vi thao tác của Redis server xử lý key. Nhưng:

~~~text
GET available
if available >= quantity:
    DECRBY available quantity
~~~

là **hai bước ở client**; giữa `GET` và `DECRBY`, worker khác có thể thay đổi giá trị.

Với mô hình điều kiện “kiểm tra rồi cập nhật”, cần một primitive nguyên tử như Lua script hoặc giao thức `WATCH` + `MULTI/EXEC` có retry phù hợp. Không nên gọi nhiều lệnh độc lập là một transaction.

### 10.2. `MULTI/EXEC`, `WATCH` và Lua

| Cơ chế | Hỗ trợ gì? | Điều cần nhớ |
|---|---|---|
| `MULTI/EXEC` | Queue các lệnh rồi thực thi tuần tự như một nhóm không bị lệnh client khác xen vào | **Không** giống giao dịch SQL có rollback mọi thay đổi trước đó khi một lệnh runtime lỗi |
| `WATCH` + `MULTI/EXEC` | Optimistic concurrency: hủy transaction nếu watched key thay đổi trước khi commit | Retry có giới hạn, xử lý contention, bảo đảm đúng key và scope |
| Lua script / Redis Functions | Logic nhiều bước chạy nguyên tử đối với lệnh xen kẽ trên server phù hợp | Script không được quá nặng; lỗi runtime sau khi đã ghi có thể không rollback các ghi đã thực hiện |
| `SET ... NX` | Chỉ ghi khi key chưa có | Lease/TTL/failover là vấn đề riêng; không commit ngoài Redis |

Trong Redis Cluster, thao tác nhiều key qua transaction/script thường phải cùng hash slot. Ví dụ hash tag:

~~~redis
SET cart:{TENANT-A:U-19}:state active
SET cart:{TENANT-A:U-19}:version 8
~~~

Hai key dùng phần trong `{...}` để cùng hash slot, nhưng nếu một người dùng rất nóng thì tập trung tải vào slot đó. Không nhầm Redis Cluster với transaction phân tán qua mọi shard.

### 10.3. Retry, idempotency và nguồn có thẩm quyền

Nếu client gọi `INCR` rồi bị timeout, Redis có thể đã tăng thành công nhưng phản hồi bị mất. Gọi lại `INCR` có thể tăng thêm lần hai. Với counter quan trọng, cần request/event ID ổn định và cách lưu dấu đã xử lý **nguyên tử trong cùng phạm vi với hiệu ứng** nếu Redis là nguồn.

Nếu Redis chỉ giữ cache, lời gọi `SET`/`DEL` có thể được retry theo chiến lược thích hợp miễn không tạo hiệu ứng nghiệp vụ khác. Nhưng retry cập nhật MongoDB, gửi thanh toán hoặc publish message cần hợp đồng idempotency riêng. **Một khóa Redis `SET NX` không đủ** để bảo vệ thao tác trong MongoDB nếu worker chết giữa việc đặt cờ và commit MongoDB.

## 11. Redis làm rate limiter: dữ liệu tạm có hậu quả nghiệp vụ

Một API giới hạn tối đa 100 request trong một cửa sổ. Redis có thể giữ bộ đếm được phép mất khi hết cửa sổ; tuy vậy nếu Redis lỗi, ứng dụng vẫn phải quyết định:

- **Fail-open:** tiếp tục cho qua khi Redis không sẵn sàng, giữ khả dụng nhưng có thể vượt quota.
- **Fail-closed:** từ chối/chặn một số request khi không đánh giá được quota, tăng bảo vệ nhưng ảnh hưởng người dùng hợp lệ.
- **Fallback riêng:** dùng giới hạn cục bộ có kiểm soát hoặc hệ hỗ trợ khác, với semantics được định nghĩa rõ.

Một script đơn giản để kiểm tra và tăng **trong một key**:

~~~lua
-- KEYS[1]: quota key của cửa sổ đã tính ở server
-- ARGV[1]: limit nguyên dương
-- ARGV[2]: TTL nguyên dương (giây)
local limit = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not limit or limit < 1 or limit % 1 ~= 0
   or not ttl or ttl < 1 or ttl % 1 ~= 0 then
    return redis.error_reply("invalid quota policy")
end

local count = tonumber(redis.call("GET", KEYS[1]) or "0")
if not count then
    return redis.error_reply("invalid counter state")
end
if count >= limit then
    return {0, count}  -- bị từ chối, không tăng
end

local nextCount = redis.call("INCR", KEYS[1])
if nextCount == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return {1, nextCount}
~~~

**Đây là limiter theo “TTL kể từ request đầu của key”**, không tự tương đương fixed window căn đúng mốc đồng hồ. Với fixed window theo phút, application cần tính bucket/time boundary và TTL còn lại tương ứng. Nếu key bị tạo sẵn không TTL, script trên cũng không tự bổ sung TTL khi `count` đã dương; cần kiểm soát trạng thái/cấu hình và kiểm thử dữ liệu tồn tại bất thường. Script không chặn **cùng một request bị gửi lại** khỏi bị đếm hai lần; muốn dedup phải tích hợp request ID theo một mô hình nguyên tử riêng.

Hãy chọn mô hình quota và chính sách fail-open/closed dựa trên nguy cơ nghiệp vụ; đừng vô tình dùng Redis replication mặc định như bằng chứng một giới hạn pháp lý/tài chính không bao giờ bị vượt.

## 12. Dung lượng bộ nhớ, chính sách key và bảo vệ vận hành

### 12.1. “Nhỏ trong JSON” không đồng nghĩa nhỏ trong RAM Redis

Redis giữ metadata cho key, cấu trúc dữ liệu và allocator overhead. Một triệu key mỗi key mang vài chục byte value có thể chiếm **nhiều hơn nhiều** tổng số byte payload do per-key overhead và cấu trúc nội bộ.

Khi ước lượng capacity, cần tính:

~~~text
RAM ≈ tổng payload + overhead key/encoding
    + buffers/replication/client
    + fragmentation và khoảng dự phòng
~~~

Đây là công thức khái niệm, **không phải phép dự đoán chính xác**. Benchmark trên cấu hình Redis/dataset/kiểu value và phân bố key thực tế. Chú ý cả bộ nhớ tạm dùng khi fork/persistence và backlog/buffer ở các tình huống tải cao.

### 12.2. Đặt tên key có phạm vi và version

Ví dụ:

~~~text
order-summary:v2:TENANT-A:O-108
presence:v1:TENANT-A:U-19
rate:v1:TENANT-A:U-19:20261129T10
leaderboard:v1:TENANT-A:2026-11
idem:v1:TENANT-A:reserve-stock:request-K1
~~~

Key name nên phản ánh domain, version serialization, tenant và định danh. **Không** nhúng access token, mật khẩu, PII nhạy cảm hoặc JSON payload thô vào key vì tên key có thể xuất hiện trong monitoring/log. Giới hạn độ dài/chars và xác thực tenant. Khi migrate schema, thay key version hoặc có chiến lược đọc tương thích/expire cũ.

### 12.3. Tránh quét toàn keyspace

~~~redis
KEYS order-summary:*
~~~

`KEYS` có thể gây tải/độ trễ nghiêm trọng trên keyspace lớn, nên tránh dùng để phục vụ endpoint production. `SCAN` duyệt incremental hữu ích cho công việc vận hành/cleanup có kiểm soát, nhưng không cho một ảnh chụp nhất quán; có thể trả phần tử lặp, cần xử lý và tiếp tục đến cursor kết thúc. Với Redis Cluster, quét phải xem xét từng shard/node thích hợp theo client/topology.

Không dựa vào “liệt kê mọi key theo prefix” làm đường truy vấn nghiệp vụ chính của một hệ có triệu key. Thiết kế Set/Sorted Set/index phụ phù hợp hoặc dùng kho truy vấn khác, và quản lý nhất quán của index đó.

## 13. Khi kết hợp Redis với MongoDB, Cassandra và Neo4j

Một kiến trúc minh họa:

~~~mermaid
flowchart LR
    API["Java API"]
    M["MongoDB\norders nguồn gốc"]
    R["Redis\norder cache + ephemeral quota"]
    O["Outbox / event stream"]
    C["Cassandra\norders_by_customer"]
    N["Neo4j\ncustomer-product graph"]
    API -->|"Ghi đơn"| M
    API -->|"Đọc cache"| R
    M --> O
    O -->|"Consumer idempotent"| C
    O -->|"Consumer idempotent"| N
    M -.->|"Invalidate / refresh"| R
~~~

Vai trò từng hệ có thể được quy định:

| Bất biến/quyết định | Nơi có thẩm quyền trong ví dụ | Redis giữ gì? |
|---|---|---|
| Đơn hàng `O-108` đã được thanh toán? | MongoDB/orders hoặc hệ thanh toán/ledger đã xác định | Bản tóm tắt có thể trễ, không phải trọng tài |
| Trạng thái người dùng có heartbeat gần đây? | Redis presence theo định nghĩa nghiệp vụ | Key TTL, authoritative tạm thời |
| Danh sách đơn của khách trong tháng | MongoDB nguồn + Cassandra projection | Có thể cache trang truy vấn, nếu chấp nhận stale |
| Quan hệ khách–sản phẩm | Event nguồn + Neo4j projection | Có thể giữ counter/lookup tạm; không tạo ra sự thật graph |
| Một request đã giữ hàng lần nào? | Idempotency ledger cùng đơn vị commit với tồn kho | Redis chỉ có thể chặn tranh chấp tạm; không thay ledger |

Không có transaction tự động bao trùm MongoDB + Redis + Cassandra + Neo4j. Với dữ liệu dẫn xuất, dùng event/outbox, consumer idempotent, checkpoint/reconciliation và read barrier khi API cần bảo đảm đọc thấy ghi. Với kho authoritative nằm ở Redis, xác định rõ không thể suy ra durability của Redis từ MongoDB transaction.

### 13.1. Cache miss không phải bằng chứng dữ liệu bị xóa

Khi `GET order-summary` trả `nil`:

1. Có thể chưa từng cache.
2. Key đã hết TTL hoặc bị evict.
3. Bản cache đã bị invalidated sau ghi.
4. Redis hiện đang không đủ trạng thái sau failover.
5. Tài nguyên ở MongoDB có thể vẫn tồn tại.

Vì vậy, **không** trả `404 Order not found` chỉ vì Redis miss; phải tra nguồn có thẩm quyền theo quyền truy cập của người gọi. Nếu cache negative result (không tồn tại), cần TTL ngắn, phiên bản hóa và chính sách tránh che tài nguyên vừa được tạo.

### 13.2. Cache stampede và hotspot

Nếu 10.000 request cùng cache miss một đơn phổ biến, tất cả có thể đánh MongoDB cùng lúc. Các chiến lược gồm TTL jitter, bounded request coalescing/single-flight, prewarm, stale-while-revalidate khi được phép, và giới hạn đồng thời đối với source.

Đừng dùng một distributed lock Redis rồi mặc định tuyệt đối an toàn: lock có thể hết hạn khi worker chậm, làm nhiều loader cùng chạy. Đối với **cache refill**, trùng lặp tải thường là vấn đề hiệu năng; đối với **thao tác trừ tồn kho**, không thể dùng cùng một giải pháp lock đơn giản để bảo đảm tính đúng.

## 14. Lỗi thường gặp và cách phân loại

| Tình huống | Nếu Redis là cache | Nếu Redis là authoritative |
|---|---|---|
| Redis timeout khi GET | Đọc nguồn nếu còn ngân sách deadline, metric cache failure | Kết quả trạng thái có thể **UNKNOWN**; không đoán không tồn tại |
| Redis timeout sau SET/INCR | Refill cache có thể retry an toàn theo version; `INCR` phải xét semantics | Ghi có thể đã áp dụng; tra request ID hoặc đối soát, không tăng mù |
| Key hết TTL | Cache miss và refill | Chỉ hợp lệ nếu expiry là business rule |
| Eviction do maxmemory | Giảm cache hit, tăng tải nguồn | Có thể là mất dữ liệu ngoài ý muốn, phải phòng ngừa |
| Failover mất ghi gần nhất | Cache rebuild từ nguồn | Vi phạm RPO nếu không được phép; cần recovery/compensation |
| Value sai schema | Invalidate rồi load source | Không tự xóa sự thật; cần migration/incident |
| Lệnh `WRONGTYPE` | Namespace key/schema trộn lẫn, sửa và rebuild | Lỗi data model cần xử lý bảo toàn |
| Connection pool cạn | Bypass/fail nhanh theo SLA, giảm tải | Có thể phải từ chối thao tác bảo vệ tính đúng |
| Cache chứa bản cũ | Version/read barrier hoặc stale theo policy | Nếu là nguồn, cần điều tra vì sao có writer cạnh tranh |
| Ghi MongoDB xong nhưng `DEL` Redis thất bại | Retry invalidation, event/outbox, read barrier | Không tự có giải pháp bằng Redis transaction |

Ứng dụng phải phân biệt:

- **Cache miss:** key không tồn tại, một kết quả bình thường.
- **Backend unavailable:** không thể xác nhận key có/không.
- **Corrupted/unsupported value:** dữ liệu có tồn tại nhưng không đọc được theo schema.
- **Stale data:** có value nhưng không đáp ứng version/độ mới yêu cầu.
- **Unknown write outcome:** không rõ một lệnh thay đổi trạng thái đã được áp dụng chưa.

Không gom mọi tình huống thành `null` rồi để nghiệp vụ “đoán” tiếp.

## 15. Kiểm thử ranh giới giữa cache và nguồn dữ liệu

### 15.1. Ma trận test

| Kịch bản | Kết quả đúng cần kiểm tra |
|---|---|
| Cache miss, MongoDB có đơn | API trả đơn từ MongoDB; Redis được refill best-effort |
| Cache miss, MongoDB không có đơn | Trả not found phù hợp quyền; không bịa dữ liệu |
| Redis không kết nối được, MongoDB khỏe | Endpoint cache-aside có thể fallback theo deadline |
| MongoDB không kết nối được, Redis miss | Trả lỗi nguồn, **không** trả not found |
| Redis lưu JSON sai schema | Invalidate/sửa cache, không làm biến dạng document nguồn |
| MongoDB version 8, Redis version 7 | Endpoint cần RYW không được trả version 7 |
| Loader đọc version 7, writer commit 8 + invalidate | Không hứa chính xác nếu chỉ có `DEL`; kiểm thử read barrier/version |
| Redis key expire giữa hai request | Hệ giữ đúng vai trò: cache refill hoặc presence hết hạn theo policy |
| Maxmemory eviction | Cache có thể bị evict; authoritative không âm thầm mất key |
| AOF/RDB + crash | Kiểm chứng RPO/RTO trên cấu hình Redis thật, không suy đoán |
| Failover khi ghi vừa ACK | Đối chiếu write outcome và dữ liệu mất có trong ngưỡng cho phép không |
| `INCR` timeout, client retry | Không đếm hai lần nếu hợp đồng idempotent; hoặc chấp nhận rõ mỗi attempt là một lượt |
| Client gửi key thuộc tenant khác | Authorization chặn, namespace không tạo quyền |
| Redis Cluster script nhiều key | Key cùng slot hoặc có thiết kế điều phối phù hợp |
| Stream consumer crash trước ACK | Event được xử lý lại an toàn với idempotency |

### 15.2. Test logic TTL mà không phải ngủ thật lâu

Logic tính cửa sổ và expiry do ứng dụng sở hữu nên tách đồng hồ bằng Java `Clock`, ví dụ:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant expiresAt(Duration ttl) {
        if (ttl == null || ttl.isNegative() || ttl.isZero()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        return Instant.now(clock).plus(ttl);
    }
}
~~~

Trong unit test, dùng `Clock.fixed(...)` để xác minh thời điểm hết hạn. **Đồng hồ Java không điều khiển trực tiếp expiration trên Redis**, do đó TTL/eviction/replication vẫn cần integration test với Redis thật hoặc môi trường kiểm thử chuyên dụng. Không bắt unit test ngủ 60 giây để kiểm tra tính toán thời gian.

### 15.3. Chỉ số vận hành

Theo dõi ít nhất:

- Cache hit/miss, negative hit, stale hit, số lần fallback nguồn.
- Redis memory used, fragmentation, evicted keys, expired keys và rejected writes theo memory policy.
- Latency p50/p95/p99 của Redis commands, connection pool wait, timeout, số reconnect và lỗi `WRONGTYPE`.
- Replication lag, lỗi persistence/fsync, trạng thái AOF rewrite/RDB save và kết quả test restore.
- Tải MongoDB sau cache miss/stampede, thời gian refill, cache invalidation lag.
- Số event Stream pending/reclaimed, duplicate delivery, checkpoint lag.
- Với authoritative state: số lần mất write sau failover, RPO/RTO thực đo và số lần reconcile.

Không lưu raw key chứa PII hoặc token vào metric labels cardinality cao; chỉ ghi nhóm workload, kiểu command, tenant scope được ẩn danh theo policy và correlation ID phù hợp.

## 16. Bài tập tình huống và đáp án định hướng

### Bài tập 1 — Redis mất cache đơn hàng

MongoDB giữ `O-108=PAID`, Redis giữ `order-summary:O-108` với TTL 60 giây. Redis restart và key mất. Có phải đơn hàng đã bị xóa không?

**Đáp án:** Không. Redis đang là cache; đơn hàng có thẩm quyền còn ở MongoDB. API đọc nguồn sau cache miss, rồi có thể refill Redis. Nếu MongoDB cũng không khả dụng, trả lỗi không xác định/không sẵn sàng theo hợp đồng, không khẳng định `404` chỉ vì cache miss.

### Bài tập 2 — Leaderboard giữ duy nhất ở Redis

Ứng dụng chỉ ghi điểm `ZINCRBY` vào Redis. Sau failover, 5 lần ghi gần nhất bị mất. Có thể nói “Redis chỉ là cache, nên không sao” không?

**Đáp án:** Không. Nếu không có nguồn event/score khác để tái tạo, Redis chính là authoritative store của điểm. Mất dữ liệu phải được đánh giá theo hợp đồng và RPO; nếu không chấp nhận, cần event nguồn/ledger hoặc cấu hình/kiến trúc khác.

### Bài tập 3 — `maxmemory-policy=allkeys-lru`

Một instance vừa chứa cache sản phẩm, vừa lưu session dùng để xác nhận quyền tạm thời. Khi đầy RAM, Redis evict session key. Hệ thống có thể xem `nil` là bằng chứng người dùng đã chủ động đăng xuất không?

**Đáp án:** Không. Key có thể mất do eviction. Cần tách workload và chọn chính sách memory phù hợp; trong hệ xác thực, thiết kế cách kiểm tra/token/session và fail policy theo yêu cầu bảo mật, không đánh đồng eviction với hành vi người dùng.

### Bài tập 4 — `INCR` và `EXPIRE`

Một worker gọi `INCR quota:K` rồi crash trước `EXPIRE quota:K 60`. Điều gì có thể xảy ra?

**Đáp án:** Key có thể tồn tại không TTL và giữ counter lâu hơn dự định. Dùng Lua script hoặc primitive nguyên tử phù hợp để đảm bảo tăng kèm expiry theo mô hình cửa sổ, có xử lý trạng thái bất thường và retry idempotent nếu cần.

### Bài tập 5 — Cache invalidation race

Reader A đọc MongoDB version 7, Writer B commit version 8 và `DEL` cache, sau đó A `SET` cache version 7. TTL=30 giây có bảo đảm người dùng B luôn nhìn thấy version 8 không?

**Đáp án:** Không. TTL chỉ giới hạn thời gian bản cũ có thể tồn tại theo policy, không ngăn race. Cần version/read barrier hoặc route đọc nguồn cho trường hợp RYW; Lua conditional cache fill đơn lẻ cũng không giải quyết khi key đã bị xóa và mất version.

### Bài tập 6 — Pub/Sub có thay Streams không?

Consumer nhận thông báo “đã thanh toán”, đang offline trong 10 phút. Nếu producer dùng Redis Pub/Sub, consumer quay lại có tự đọc đủ tất cả message cũ không?

**Đáp án:** Không. Pub/Sub không phải log có khả năng replay cho subscriber offline. Redis Streams hỗ trợ lưu và consumer group, nhưng phải thiết kế retention, pending processing, ack, dedup và durability; đối với giao dịch quan trọng nên cân nhắc transactional outbox và nguồn dữ liệu có thẩm quyền.

### Bài tập 7 — Retry `SET NX` rồi gọi MongoDB

Ứng dụng dùng `SET idem:K PROCESSING NX EX 30`, sau đó trừ hàng trong MongoDB. MongoDB đã commit, nhưng worker chết trước khi đổi Redis thành `DONE`. TTL hết, request retry. Có thể trừ lại không?

**Đáp án:** Có nếu Redis chỉ là dấu tạm và tầng MongoDB không có ledger/constraint idempotency. Cần lưu dấu request và hiệu ứng trong cùng ranh giới commit ở nguồn gốc hoặc có quy trình reconciliation không áp dụng lại.

### Bài tập 8 — Cache có phù hợp với mọi dữ liệu?

Một màn hình thống kê cho phép dữ liệu trễ 60 giây; một màn hình thanh toán phải đọc thấy trạng thái vừa commit. Có nên dùng cùng chính sách cache TTL 60 giây và coi response đều đúng?

**Đáp án:** Không. Dashboard có thể chấp nhận eventual consistency/stale theo policy; màn hình thanh toán cần đường đọc có thẩm quyền hoặc barrier/version để đáp ứng RYW và tránh trả trạng thái sai.

## 17. Checklist trước khi chọn Redis làm nơi lưu dữ liệu

1. **Vai trò:** key này là sự thật, cache dẫn xuất, projection hay trạng thái tạm? Ai quyết định khi hai kho khác nhau?
2. **Mất key:** Redis bị flush/evict/expire/restart thì nghiệp vụ phục hồi từ đâu? Có cho phép mất dữ liệu không?
3. **TTL:** đó là thời hạn nghiệp vụ hay chỉ freshness cache? `SET`/`INCR`/`HSET` có bảo toàn TTL như dự kiến không?
4. **Memory:** instance có policy `noeviction` hay `allkeys-*` phù hợp? Có tách authoritative khỏi cache dễ evict không?
5. **Durability:** RDB/AOF, fsync, replication, failover, backup và test restore đáp ứng RPO/RTO gì?
6. **Consistency:** primary/replica read, stale cache, read-your-writes, cache invalidation và version có được định nghĩa rõ?
7. **Atomicity:** thao tác cần nhiều lệnh đã dùng Lua/`MULTI/EXEC`/CAS đúng phạm vi chưa? Có hiểu lỗi và retry/timeout không?
8. **Cross-store:** Redis và MongoDB/Cassandra/Neo4j có transaction chung không? Nếu không, reconciliation/outbox ở đâu?
9. **Data model:** chọn String/Hash/Set/Sorted Set/Stream theo truy vấn; giới hạn kích thước và cardinality của key/value?
10. **Key design:** prefix, version, tenant scope, hash slot và kiểm tra định dạng có an toàn không?
11. **Đường lỗi:** cache miss khác unavailable, malformed value, stale và unknown write outcome chưa?
12. **Vận hành:** có theo dõi hit/miss, eviction, latency, persistence, failover, memory, source fallback và test khôi phục thật không?

**Kết luận:** Redis có thể là **kho dữ liệu có thẩm quyền** cho một số trạng thái tạm, counter, ranking hoặc dữ liệu có hợp đồng độ bền phù hợp; đồng thời nó là một **cache rất hiệu quả** cho MongoDB, Cassandra hoặc Neo4j. Ranh giới nằm ở **khả năng tái dựng dữ liệu, ai có quyền quyết định trạng thái đúng và hậu quả của mất ghi/key**. TTL, eviction, persistence, replication, Lua và driver Jedis đều là công cụ; không công cụ nào tự biến cache thành một nguồn dữ liệu an toàn cho mọi nghiệp vụ. Thiết kế tốt nhất là xác định vai trò từng key trước, sau đó mới chọn cấu trúc dữ liệu, chính sách bộ nhớ, độ bền, giao thức đọc/ghi và cách phục hồi.
