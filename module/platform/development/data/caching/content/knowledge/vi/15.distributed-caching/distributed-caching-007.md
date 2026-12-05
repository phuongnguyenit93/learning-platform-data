# Nhân bản, chuyển đổi nút và khả năng mất dữ liệu cache

## 1. Vấn đề: thêm replica không có nghĩa dữ liệu cache không thể mất

Trong chương **Cache phân tán** của module **DATA_CACHING**, Redis thường đóng vai trò cache chia sẻ cho nhiều instance Java/Spring Boot. Khi quy mô tăng, ta triển khai thêm replica, cơ chế tự chuyển đổi nút (*failover*) và đôi khi phân mảnh bằng Redis Cluster. Những tính năng này tăng khả năng tiếp tục phục vụ nhưng đặt ra một câu hỏi quan trọng:

> Khi Redis primary chết, cache sẽ mất gì, có thể trả dữ liệu cũ không, và hệ thống sẽ chịu tải ra sao khi phải nạp lại từ nguồn?

Giả sử ứng dụng có 8 pod Spring Boot, mỗi pod dùng Caffeine L1 và cùng kết nối tới Redis L2. Redis primary nhận lệnh `SET` lưu snapshot giá sản phẩm revision 21 và trả `OK`. Primary lỗi **trước khi replica nhận được lệnh**. Replica chậm hơn được chọn làm primary mới, vẫn có revision 20 hoặc không có key. Từ góc nhìn ứng dụng, một lần ghi đã thành công nhưng bản sao đó **không còn ở Redis sau failover**.

Điểm cần phân biệt:

- **Dữ liệu cache** có thể mất và thường cần được xây dựng lại từ database hoặc nguồn chân lý khác.
- **Dữ liệu nguồn** không được mất chỉ vì cache mất key. Nếu Redis đang giữ dữ liệu duy nhất chưa lưu nơi khác, hệ thống không còn là “chỉ cache” mà đã nhận trách nhiệm lưu trữ bền vững.
- **Replica** giúp khôi phục khả năng phục vụ nhưng Redis replication thông thường là **bất đồng bộ**, nên chưa bảo đảm mọi write được ACK đều còn tồn tại sau failover.
- **Failover** giúp thay primary không còn phục vụ, nhưng có thời gian phát hiện lỗi, bầu chọn/chuyển vai, cập nhật topology và client reconnect.
- **Có key** chưa chắc **đúng phiên bản**, còn **mất key** chưa chắc là lỗi tính đúng đắn: cache miss có thể phục hồi từ nguồn nếu đường tải được bảo vệ.

Trong DATA_CACHING, mục tiêu là giảm độ trễ và tải nguồn **mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Vì thế, bạn cần hiểu rõ loại dữ liệu nào **được phép mất**, khả năng phục hồi trong sự cố và giới hạn thật của mỗi cấu hình Redis, Caffeine và Spring Cache.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cơ chế **primary–replica**, replication lag, promotion và failover.
2. Phân biệt **Redis Sentinel**, **Redis Cluster**, replication và RDB/AOF persistence.
3. Mô tả các tình huống **mất bản ghi đã ACK, đọc stale từ replica, split-brain ngắn hạn và mất invalidation**.
4. Thiết kế cache-aside để nạp lại an toàn từ source of truth, tránh cache stampede sau failover.
5. Kiểm soát **version, TTL, invalidation, Caffeine L1** khi L2 thay đổi topology hoặc dữ liệu bị mất.
6. Biết giới hạn của `WAIT`, Redis lease/lock, các giả định nhất quán và phép đo vận hành.
7. Xây dựng kịch bản fault injection và runbook cho vận hành cache phân tán.

## 2. Bức tranh kiến trúc: nguồn chân lý nằm ngoài cache

Một hệ phổ biến:

~~~mermaid
flowchart TD
    U["Client / Load balancer"] --> A["Spring Boot pod A + Caffeine L1"]
    U --> B["Spring Boot pod B + Caffeine L1"]
    U --> C["Spring Boot pod C + Caffeine L1"]
    A --> P["Redis primary (L2 write)"]
    B --> P
    C --> P
    P -.->|replication bất đồng bộ| R1["Redis replica 1"]
    P -.->|replication bất đồng bộ| R2["Redis replica 2"]
    A --> D["Database: nguồn chân lý"]
    B --> D
    C --> D
~~~

Với cách thiết kế cache-aside:

~~~text
read(K):
    if L1 has valid snapshot: return L1
    if L2 has valid snapshot: populate L1; return
    snapshot = load from source of truth
    publish to L2 and L1 if revision/freshness rules permit
    return snapshot

write(K):
    commit business change in source of truth
    invalidate or update affected cache entries with proper ordering
~~~

**Database vẫn là thẩm quyền quyết định dữ liệu nghiệp vụ**. Redis chứa bản sao có thể dựng lại. Caffeine chứa bản sao gần request hơn. Nếu Redis mất toàn bộ nội dung, hệ thống có thể chậm và tốn nguồn trong lúc warmup, nhưng không được tự động trả kết quả sai hoặc làm mất giao dịch gốc.

### 2.1. Khi nào Redis không chỉ là cache?

Một số dữ liệu cần thận trọng nếu được đặt trong Redis:

| Loại dữ liệu | Có thể coi là cache có thể mất? | Hậu quả khi mất |
| --- | --- | --- |
| Snapshot catalog được dựng lại từ DB | Thường có, nếu source và loader sẵn sàng | Cold miss, tăng DB QPS, tăng p99 |
| Kết quả tìm kiếm tạm thời | Thường có | Truy vấn lại hoặc tính lại |
| Cache cấu hình đã version từ nguồn bền | Có điều kiện | Phải kiểm tra revision/freshness trước khi dùng |
| Session, refresh token, revocation state | **Không thể mặc định** | Có thể gây logout, mất trạng thái hoặc rủi ro an ninh tùy thiết kế |
| Rate-limit counter | **Không thể mặc định** | Mất counter có thể vô hiệu hạn mức hoặc xử lý sai |
| Lock/lease, job ownership | **Không thể mặc định** | Hai worker có thể cùng nghĩ mình giữ quyền |
| Số dư, đơn hàng, bản ghi tài chính | Không nên dựa Redis cache làm bản duy nhất | Mất dữ liệu nghiệp vụ, vi phạm invariant |

Nếu Redis giữ dữ liệu không thể tái tạo, yêu cầu persistence, consistency, recovery và kiểm toán **phải được thiết kế như cho một datastore**, không chỉ sao chép cấu hình cache.

## 3. Primary và replica thực sự làm gì?

Ở một deployment Redis primary–replica thông thường:

1. Client ghi vào **primary**.
2. Primary xử lý lệnh và trả kết quả theo protocol.
3. Thay đổi được truyền tới các **replica** qua luồng replication.
4. Replica áp dụng thay đổi theo tốc độ nhận và xử lý thực tế.
5. Khi primary mất khả năng phục vụ, cơ chế quản lý có thể chọn replica đủ điều kiện để **promote** thành primary.

Replication Redis chủ yếu là **bất đồng bộ**: primary không mặc định chờ tất cả replica ghi nhận một lệnh trước khi trả `OK` cho ứng dụng.

### 3.1. Timeline mất write đã được xác nhận

~~~mermaid
sequenceDiagram
    participant A as Spring Boot API
    participant P as Redis primary cũ
    participant R as Redis replica
    participant M as Sentinel/Cluster manager
    A->>P: SET product:P123 = revision 21
    P-->>A: OK
    Note over P: Chưa kịp replicate write v21
    P--xP: Crash
    M->>R: Promote thành primary mới
    A->>R: GET product:P123
    R-->>A: revision 20 hoặc nil
    Note over A: Đã SET thành công nhưng L2 không còn v21
~~~

Điều đó không đồng nghĩa database đã mất revision 21. Nếu DB đã commit revision 21, hệ thống cần **không để bản v20 trở thành bản hợp lệ mới** chỉ vì Redis failover.

### 3.2. Replication lag và khoảng cách phiên bản

**Replication lag** là độ chênh giữa trạng thái primary và replica trong lúc đồng bộ. Có thể quan sát các offset/replication metrics và tình trạng link; tuy nhiên:

- Chênh lệch offset phản ánh tiến độ stream, **không phải trực tiếp số mili-giây stale của một entity**.
- Một replica có thể trễ vì network, CPU, disk/persistence, tải quá cao hoặc reconnect/full resync.
- Ngay cả khi bình thường lag thấp, **một failure đúng thời điểm** vẫn có thể làm mất write gần nhất.
- Một replica đủ tiêu chuẩn để được promote không có nghĩa nó đã có mọi ACK của primary cũ.

Phải đo cả replication health lẫn **revision mismatches được ứng dụng quan sát**, không chỉ một metric lag duy nhất.

### 3.3. Replica phục vụ đọc và stale reads

Một số cấu hình client hoặc kiến trúc có thể gửi **read** tới replica để giảm tải primary. Đây là đánh đổi:

~~~text
DB/source revision: 21
Redis primary:      21
Redis replica:      20 (đang lag)
L1 của pod A:       20 (đã nạp từ replica)
~~~

Đọc từ replica có thể trả bản cũ ngay cả khi primary đã có bản mới. Nếu pod A nạp v20 vào Caffeine với TTL mới, stale còn có thể kéo dài sau khi replica bắt kịp. Với cache cho phép stale ngắn, điều này có thể chấp nhận theo budget; với thông tin yêu cầu revision mới nhất, cần đọc từ nguồn/primary được xác minh hoặc áp dụng cơ chế version check.

**Đọc primary cũng không tự đồng nghĩa source consistency mạnh** vì primary Redis là bản sao cache, có thể chưa nhận invalidation từ transaction nghiệp vụ.

## 4. Redis Sentinel và Redis Cluster: khác mục tiêu và phạm vi

**Sentinel** và **Redis Cluster** đều có thể tham gia quá trình failover, nhưng không nên dùng chúng như hai tên gọi thay thế nhau.

| Khả năng | Redis Sentinel với primary–replica | Redis Cluster |
| --- | --- | --- |
| Mục đích chính | Phát hiện lỗi, giám sát và failover cho nhóm primary–replica | Phân vùng key theo hash slot, định tuyến request và failover của các primary theo slot |
| Sharding key | Không tự động chia tập key thành nhiều shard | Có: tập hash slot được phân bổ cho nhiều primary |
| Replication | Replica theo dõi một primary | Mỗi primary có thể có replica riêng |
| Khi primary lỗi | Sentinel quorum/điều kiện bầu chọn tổ chức failover | Cluster bầu chọn/promote replica cho nhóm slot phù hợp |
| Client cần biết | Địa chỉ Sentinel/master name hoặc cơ chế discovery | Topology, hash slot và redirect/refresh metadata |
| Hệ quả với write chưa replicate | Có thể mất sau promotion | Có thể mất sau promotion của shard |
| Dữ liệu ở nhiều primary | Không được Sentinel tự chia | Có thể tăng throughput/capacity, nhưng thêm bài toán nhiều shard |

### 4.1. Redis Sentinel

Một nhóm Sentinel giám sát trạng thái primary/replica và phối hợp failover khi đáp ứng điều kiện quorum và bầu chọn. **Quorum để đánh giá lỗi không phải số replica ACK cần cho từng lệnh ghi**. Chúng là hai cơ chế khác nhau.

Client cần dùng khả năng Sentinel-aware discovery và reconnect tới primary mới. Hard-code địa chỉ của primary cũ khiến client tiếp tục gặp lỗi sau khi cluster đã chuyển vai. Cần kiểm tra tình huống chuyển role và lỗi kết nối trong ứng dụng, không giả định failover “không có downtime”.

### 4.2. Redis Cluster

Redis Cluster phân chia không gian key thành **16.384 hash slots**; client được hỗ trợ có thể định tuyến lệnh đúng primary và cập nhật topology khi nhận redirect.

~~~text
key A --slot 1240--> primary shard 1 (+ replica)
key B --slot 9321--> primary shard 2 (+ replica)
key C --slot 15820-> primary shard 3 (+ replica)
~~~

Khi một shard primary mất, cluster có thể promote replica và chuyển hướng client. Nhưng:

- Failover có khoảng gián đoạn/cập nhật định tuyến.
- Một shard có thể có replica trễ hơn shard khác.
- Lệnh multi-key, Lua script, transaction và lock phải tuân thủ **phạm vi hash slot**.
- Khi resharding, client cần xử lý redirect/topology thay đổi đúng hợp đồng.
- Cluster không biến thao tác trên nhiều shard thành một transaction nguyên tử toàn hệ.

### 4.3. Khi nào chọn mô hình nào?

- Sentinel phù hợp khi cần high availability cho **một tập dữ liệu không sharding ở cấp Redis**, dung lượng/throughput một primary đáp ứng.
- Cluster phù hợp khi cần **scale dữ liệu và throughput qua nhiều primary**, chấp nhận yêu cầu routing, sharding và vận hành phức tạp hơn.
- Nếu cache nhỏ, downtime ngắn và source đủ khỏe, đôi khi hệ đơn giản có kế hoạch khôi phục rõ ràng lại có **tổng chi phí vận hành thấp hơn** một topology phức tạp.

Không suy ra số node hay SLA chuẩn từ tên mô hình. Thiết kế cần dựa trên memory footprint, throughput, replication lag, recovery objectives và khả năng của client.

## 5. Failover không phải một sự kiện tức thời

Một lần failover thường gồm các pha:

~~~text
T0  Primary bắt đầu không phục vụ/không còn reachable.
T1  Các node giám sát phát hiện tình trạng bất thường.
T2  Điều kiện failover được đáp ứng và replica được chọn.
T3  Replica chuyển vai thành primary mới.
T4  Routing/topology được công bố.
T5  Client reconnect, refresh topology và bắt đầu gửi lệnh tới primary mới.
T6  Cache miss/refresh/invalidation tiếp tục trong trạng thái mới.
~~~

Trong khoảng T0–T5, ứng dụng có thể gặp connection reset, timeout, lỗi chỉ đọc khi gửi write tới replica, MOVED/ASK (Cluster) hoặc nhiều lần retry có điều kiện. **Client retry không được che mất các lỗi vận hành thực sự** và không được tạo thêm tải vượt ngân sách.

### 5.1. Bảng trạng thái theo góc nhìn ứng dụng

| Giai đoạn | GET cache | SET/DEL cache | Hệ quả |
| --- | --- | --- | --- |
| Primary khỏe | Thường thành công theo topology | Thường thành công | Đường bình thường |
| Primary lỗi, chưa promote | Timeout/lỗi/không định tuyến được | Timeout/lỗi | Phải có fallback và giới hạn concurrency |
| Đang chuyển vai | Có thể đọc replica cũ/stale theo cấu hình | Ghi có thể thất bại hoặc cần reconnect | Không giả định request trước đã hay chưa được áp dụng |
| Primary mới phục vụ | Key có thể thiếu hoặc cũ | Ghi mới tiếp tục | Cache refill/revalidation |
| Node cũ quay lại | Cần được tái hòa nhập đúng role | Không để dual-primary ngoài protocol | Theo dõi split-brain/failover recovery |

### 5.2. Client timeout: trạng thái ghi có thể không rõ

Ứng dụng gửi `SET K v21`, socket timeout trước khi nhận response. Lệnh có thể:

1. Chưa tới server.
2. Đã được xử lý nhưng ACK mất trên đường.
3. Đã được xử lý rồi bị mất khi chuyển primary.

**Không phân biệt được outcome chỉ từ timeout.** Với cache snapshot, retry ghi một value cùng revision có thể được thiết kế idempotent, nhưng vẫn phải chống stale writer khi revision mới hơn đã xuất hiện. Với transaction nghiệp vụ, cần idempotency nguồn và protocol riêng; cache retry không chứng minh DB write có được commit hay không.

### 5.3. Split-brain và vùng mạng bị cô lập

Trong một số sự cố mạng, một client có thể vẫn thấy primary cũ còn phản hồi trong khi một phần cụm đã chọn primary mới. Cơ chế quorum, role transition và cấu hình replication sẽ ảnh hưởng thời gian và khả năng nhận write, nhưng không nên cam kết “không bao giờ có hai bên xử lý writes” trên mọi điều kiện chỉ vì bật Sentinel/Cluster.

Nếu cache đang lưu **lock/lease hoặc owner state**, rủi ro còn lớn: hai worker có thể cùng được xác nhận giữ khóa ở hai giai đoạn topology. Một khóa Redis là công cụ tối ưu tải trong phạm vi bảo đảm đã hiểu; không nên dùng làm bảo vệ duy nhất cho giao dịch tài chính hoặc invariant tồn kho.

## 6. Replication khác persistence: hai chiều của khôi phục

**Replication** tạo bản sao trên node khác để hỗ trợ availability. **Persistence** lưu trạng thái ra storage nhằm hỗ trợ khôi phục sau restart/crash. Chúng giải quyết các sự cố khác nhau và không tự thay thế nhau.

| Cơ chế | Mục tiêu | Đổi lại và giới hạn |
| --- | --- | --- |
| **Replica** | Có node khác có thể phục vụ/promote | Lag, mất write chưa replicate, thêm memory và network |
| **RDB snapshot** | Lưu ảnh trạng thái theo thời điểm | Có thể mất dữ liệu thay đổi sau snapshot gần nhất |
| **AOF** | Ghi log thao tác để tái tạo trạng thái | Durability phụ thuộc fsync policy, storage và recovery; tốn I/O |
| **AOF + RDB** | Kết hợp ưu điểm recovery trong các chế độ hỗ trợ | Vẫn cần quản lý I/O, cấu hình và kiểm thử restore |
| **Backup độc lập** | Có dữ liệu phục hồi ngoài cụm online | Restore time/retention, không đồng nghĩa dữ liệu lúc nào cũng mới |

### 6.1. RDB và mất dữ liệu sau checkpoint

Nếu snapshot cuối lúc 10:00, Redis nhận các key mới trong 5 phút rồi mất toàn bộ memory trước snapshot kế tiếp, việc restore từ RDB chỉ khôi phục trạng thái tới thời điểm snapshot đã ghi. Với một **cache có thể dựng lại**, điều đó có thể chấp nhận; cần biết chi phí warmup và tải source.

### 6.2. AOF và cấu hình fsync

AOF ghi lại các thao tác để có thể tái xây dựng dataset. Các chính sách fsync có trade-off giữa latency, throughput và cửa sổ mất dữ liệu. Chẳng hạn, `appendfsync everysec` thường hướng tới cân bằng hiệu năng và durability, nhưng **không** cam kết mỗi write vừa ACK đã được lưu bền tuyệt đối vào mọi trường hợp crash.

Ngay cả khi một node dùng persistence tích cực, promotion một replica **chưa nhận write** vẫn có thể dẫn đến trạng thái Redis mới thiếu write đó. **Local disk durability ≠ replicated commit durability**.

### 6.3. Cache có nên bật persistence?

Nếu mọi entry đều tái tạo được từ database và cold start trong budget, có thể chọn Redis chủ yếu như cache ephemeral. Nhưng bỏ persistence đồng nghĩa failover/khởi động lại có thể cần nạp lại rất nhiều key; cần thử khả năng source chịu tải.

Nếu thời gian warmup quá lâu hoặc DB không đủ sức tái dựng hot set, persistence/backup/prewarm có thể tăng availability. Quyết định phải tính **RTO, dung lượng, I/O, chi phí vận hành và rủi ro dữ liệu stale khi restore**; không bật persistence chỉ vì “nhiều bản sao là tốt”.

## 7. `WAIT` có giúp tránh mất write khi failover không?

Redis có lệnh `WAIT` để client chờ một số replica xác nhận đã nhận các write trước đó trong phạm vi connection/replication của Redis. Ví dụ lệnh minh họa:

~~~redis
SET product:tenant:42:P123 "...revision21..." EX 120
WAIT 1 1000
~~~

Lệnh thứ hai yêu cầu chờ **ít nhất một replica** xác nhận write stream tới một mốc, với timeout 1.000 ms theo semantics Redis. Kết quả là **số replica đã xác nhận**, có thể thấp hơn yêu cầu khi hết timeout.

### 7.1. Điều `WAIT` có thể cải thiện

- Cho ứng dụng một tín hiệu về số replica đã nhận stream tới một mốc.
- Có thể làm giảm cửa sổ rủi ro một lệnh chưa kịp tới bất kỳ replica nào trong môi trường thích hợp.
- Có thể hữu ích với một số đường ghi cần tăng xác suất tồn tại ở bản sao mà vẫn hiểu giới hạn.

### 7.2. Điều `WAIT` không bảo đảm

- Không biến Redis replication mặc định thành một **consensus-based linearizable datastore**.
- Không mặc định chờ dữ liệu được fsync bền trên replica; ACK replication và durable persistence là hai việc khác nhau.
- Không bảo đảm replica **được chọn promote** chính là replica đã ACK write đó trong mọi tình huống.
- Không loại sự cố mất dữ liệu khi toàn cụm có vấn đề hoặc failover phức tạp.
- Không thay thế transaction DB, outbox hoặc kiểm tra revision ở tầng ứng dụng.
- Không nên giả định hai lệnh qua **hai connection khác nhau** có cùng ngữ nghĩa tracking các write trước đó.

Nếu dùng `WAIT` trong code, phải kiểm tra **số lượng replica thực nhận** và cách client quản lý connection; một lời gọi không đủ ACK không tự nên được diễn giải là “cache write thất bại hoàn toàn” vì primary có thể đã nhận.

Với cache tái tạo được, nên cân nhắc **chi phí thêm round trip và độ trễ trên mỗi write** so với lợi ích thật; không áp dụng `WAIT` cho mọi hot-key fill một cách cảm tính.

## 8. Độ mới và sự đảo ngược phiên bản sau failover

Một tình huống nguy hiểm hơn cache miss là **cache trả một revision cũ như thể mới**.

~~~text
10:00:00  Database commit P123 revision 21.
10:00:01  Redis primary SET v21, trả OK.
10:00:02  Primary chết; replica mới chỉ có v20.
10:00:03  API GET Redis mới -> v20.
10:00:03  API put v20 vào Caffeine L1 với TTL mới 30s.
10:00:33  L1 mới hết hạn; người dùng vẫn thấy v20 một khoảng.
~~~

Nếu business contract chỉ cho stale tối đa 5 giây kể từ commit, hệ thống đã vi phạm. **TTL tính từ lúc nạp bản v20 vào L1 không làm v20 trở thành dữ liệu mới**.

### 8.1. Revision và absolute freshness deadline

Một snapshot cache nên cân nhắc mang:

~~~json
{
  "tenantId": "42",
  "productId": "P123",
  "sourceRevision": 21,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "displayPriceMinor": 450000
  }
}
~~~

Khi chuyển từ Redis sang Caffeine:

~~~text
remaining = freshUntil - trustedNow
effectiveL1Ttl = min(configuredL1Ttl, remaining)
if remaining <= 0:
    treat as stale; revalidate or fail per policy
~~~

`sourceReadAt` và `freshUntil` phải được tính từ mốc tin cậy, **không reset khi đi qua tầng cache hoặc sau failover**. Nếu snapshot v20 chưa hết hard deadline nhưng nghiệp vụ đã commit v21, một bản v20 vẫn có thể **stale về phiên bản**; deadline chỉ là giới hạn tuổi, không thay thế event invalidation.

### 8.2. Revision tối thiểu và hành động khi gặp bản cũ

Nếu writer/consumer đã biết `minimumRevision[P123]=21` từ nguồn đủ tin cậy, một reader gặp v20 nên:

1. Từ chối sử dụng v20 nếu contract yêu cầu ít nhất revision 21.
2. Đọc nguồn hoặc metadata chính xác hơn để nạp v21.
3. Dùng conditional publish để không cho v20 ghi đè v21.
4. Ghi metric `cache_revision_behind_total` và truy nguyên replication/failover.

**Không lưu watermark duy nhất trong Redis cũng đang có nguy cơ rollback** nếu cần nó bảo vệ phiên bản khỏi failover: cả value và watermark có thể cùng lùi. Khi cần bảo đảm mạnh hơn, revision phải được truy hồi từ nguồn chân lý hoặc một hệ metadata có consistency model phù hợp.

### 8.3. “Có dữ liệu” không có nghĩa “được phép dùng”

Redis trả `GET` thành công chưa đủ. Application còn phải kiểm:

- Cache key đủ tenant, locale, currency, permission scope và schema version.
- Snapshot không quá `freshUntil`.
- Revision không thấp hơn revision đã biết/đòi hỏi.
- Nếu nội dung liên quan quyền hoặc chốt giá, điểm quyết định vẫn xác minh ở nguồn có bảo đảm theo nghiệp vụ.

Trong một hệ many-tier, correctness là **quy tắc toàn luồng**, không phải kết quả của một lệnh GET.

## 9. Caffeine L1 và mất tín hiệu invalidation lúc failover

Trong cụm Java, Caffeine của từng pod tiếp tục giữ snapshot khi Redis lỗi hoặc đổi primary. Điều đó vừa là cơ hội giữ latency thấp, vừa là rủi ro stale:

| Trạng thái | Lợi ích | Rủi ro |
| --- | --- | --- |
| Redis tạm unavailable, L1 có bản còn hợp lệ | Request có thể tiếp tục hit local | Không biết DB vừa cập nhật nếu event chưa tới |
| Redis mất một số key, L1 giữ hot set | Hạn chế DB spike sau promotion | Snapshot không được đồng bộ revision nếu L1 không nhận invalidation |
| Pub/Sub invalidation ngắt khi Redis failover | Không phụ thuộc round trip Redis cho L1 hit | Pod offline có thể bỏ lỡ event không replay |
| Pod mới khởi động cold L1 | Không có bản cũ từ heap | Nhiều pod có thể đồng loạt miss L2/DB |

### 9.1. Redis Pub/Sub không phải log sự kiện bền

Một `PUBLISH` tới Redis Pub/Sub gửi cho subscriber đang kết nối; một pod bị ngắt trong lúc primary đổi có thể không nhận message. Sau reconnect, Pub/Sub **không tự replay** các sự kiện cũ.

Vì vậy, với luồng invalidation L1:

- Đo reconnect/subscription health.
- Có **TTL L1 hữu hạn** hoặc shared revision check/reconciliation sau reconnect.
- Cân nhắc clear L1 khi mất tín hiệu đủ lâu, nhưng tránh làm mọi pod cold miss cùng lúc.
- Với yêu cầu mạnh hơn, dùng durable domain event/outbox cùng một cơ chế fanout/replay được thiết kế đúng.

### 9.2. Redis Streams và consumer group

Redis Streams có thể hỗ trợ log/ack/replay trong retention, nhưng một **consumer group chia việc** chỉ phân phối mỗi entry cho thành viên phụ trách, **không broadcast mỗi message tới mọi Caffeine pod**.

Muốn mỗi L1 áp dụng invalidation, phải có fanout đúng topology (ví dụ subscription/cursor độc lập theo node) hoặc **validation revision** khi đọc. Việc dùng Streams, Kafka hay broker bền không tự giải quyết bài toán “mọi JVM đã bỏ bản cũ”.

### 9.3. Không coi L2 eviction là business invalidation

Redis evict một key vì `maxmemory` hoặc TTL hết hạn không đồng nghĩa database vừa thay đổi. Nếu L1 còn snapshot hợp lệ theo freshness policy, có thể tiếp tục dùng nó. Ngược lại, sự kiện `ProductPriceChanged` sau commit cần invalidation/version ở các tầng liên quan **dù Redis L2 đang trống**.

Nhầm eviction do dung lượng với thay đổi nghiệp vụ vừa tạo miss thừa vừa có thể che giấu lỗi đồng bộ.

## 10. Tính nhất quán của lệnh ghi, xóa và refresh

### 10.1. Cache-aside sau DB commit

Một đường ghi cache-aside khi cần phát sự kiện bền:

~~~text
DB transaction:
    1. UPDATE product, revision = 21
    2. INSERT outbox ProductChanged(revision=21)
    3. COMMIT cả hai thao tác hoặc ROLLBACK cả hai

After COMMIT:
    4. Relay/CDC publish event đã commit
    5. Consumer evict hoặc cập nhật Redis L2
    6. Fanout invalidation/revision đến Caffeine L1
~~~

**Thứ tự bắt buộc:** bản ghi outbox được ghi **trước khi commit và trong cùng transaction** với cập nhật nguồn, không được insert trong một transaction riêng sau commit. Một callback `AFTER_COMMIT` đơn thuần không bảo đảm publish được nếu process chết ngay sau DB commit. Outbox/CDC giúp không bỏ lỡ **ý định phát event**, nhưng event vẫn có thể trễ/trùng; hệ thống cần idempotency và race handling.

### 10.2. Invalidation thành công nhưng loader đưa bản cũ vào lại

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache Redis/Caffeine
    participant D as Database
    participant W as Writer
    R->>C: GET K -> miss
    R->>D: Load K
    D-->>R: Snapshot revision 20
    W->>D: COMMIT revision 21
    W->>C: Invalidate K
    R->>C: PUT revision 20 (đến muộn)
    Note over C: Cache có thể lại chứa bản cũ
~~~

Đây là **read–invalidate–put race**, có thể xảy ra ngay cả **không có failover**. Nếu primary đổi giữa thao tác, tình huống còn khó truy vết hơn. Cần revision/epoch/watermark ở nơi ghi, có atomicity phù hợp, hoặc versioned key với current revision tin cậy.

**Chỉ so sánh revision với entry hiện còn trong cache chưa đủ:** sau `DEL`, expire hoặc failover mất key, không còn version cũ để so sánh; loader revision 20 có thể được nhận như value đầu tiên. Nếu contract cấm rollback, cần một nguồn revision tối thiểu **không mất cùng entry** và kiểm tra nguyên tử khi publish, hoặc xác minh nguồn tại điểm quyết định.

### 10.3. Hai writer cùng key sau failover

Writer A có snapshot v20, bị pause; writer B publish v21 lên primary mới. Khi A tiếp tục `SET v20` vô điều kiện, cache có thể trở lại v20. **Thứ tự hoàn tất network write không phải thứ tự commit DB**. Cần conditional publish theo revision từ source of truth hoặc cache-aside evict + protocol xử lý stale-fill.

Đừng dùng `SET` ACK hay Redis replica offset thay cho **revision của entity nghiệp vụ**.

## 11. Redis lock và fencing: failover có thể phá giả định “chỉ một chủ”

Redis `SET ... NX PX` có thể tạo một lease theo key trên primary hiện hành:

~~~redis
SET lock:load:v1:tenant:42:product:P123 "random-owner-token" NX PX 3000
~~~

Khi primary nhận lệnh và trả `OK`, client A tin nó được phép thực hiện công việc theo giao thức khóa. Nhưng nếu lock chưa được replicate trước khi primary chết:

~~~mermaid
sequenceDiagram
    participant A as Loader A
    participant P as Primary cũ
    participant R as Replica thành primary mới
    participant B as Loader B
    participant D as Source / Cache
    A->>P: SET lock tokenA NX PX 3000
    P-->>A: OK
    Note over P,R: tokenA chưa replicate
    P--xP: Crash
    B->>R: SET lock tokenB NX PX 3000
    R-->>B: OK
    A->>D: Tiếp tục tải và publish
    B->>D: Cũng tải và publish
~~~

Đã có **hai loader** cùng tưởng mình giữ quyền, vì trạng thái Redis đã mất khi chuyển vai. Với bài toán chống cache stampede chỉ để giảm duplicate DB calls, hậu quả có thể chấp nhận có điều kiện. Với điều khiển thiết bị, tiền hoặc tồn kho, điều này không đáp ứng yêu cầu mutual exclusion mạnh.

### 11.1. Owner token giải quyết sai sót nào?

Owner token riêng cho **mỗi lần acquire** cho phép release an toàn:

~~~lua
-- KEYS[1] = lock key; ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Script tránh chủ cũ xóa khóa của chủ mới khi lease hết rồi được cấp lại. Tuy nhiên, nó **không chặn chủ cũ ghi dữ liệu sau khi đã mất khóa**, cũng không khắc phục replication lag hoặc failover.

### 11.2. Fencing token và revision của nguồn

**Fencing token** là một số/epoch tăng theo lần cấp quyền, được **tài nguyên đích** kiểm tra để từ chối tác vụ của chủ cũ. Owner token ngẫu nhiên không có quan hệ thứ tự như vậy.

~~~text
Coordinator cấp A fence=41; A bị pause.
Sau khi A mất lease, coordinator cấp B fence=42.
B ghi vào nguồn với fence=42 -> accepted.
A quay lại với fence=41 -> rejected tại protected resource.
~~~

Điều kiện: coordinator cấp token có thứ tự đáng tin, và kiểm tra + cập nhật `lastFence` tại nơi ghi **nguyên tử**. Redis `INCR` trên một primary với replication bất đồng bộ không tự tạo fencing token mạnh qua failover nếu giá trị counter mới nhất có thể bị mất.

Nếu protected resource là database, ưu tiên dùng **DB transaction, optimistic version, atomic conditional update và idempotency** cho invariant nghiệp vụ. Redis lease khi đó là tối ưu tải thêm vào, không phải nguồn sự thật về ai được quyền commit.

## 12. Sự cố mất cache: làm sao nạp lại mà không tạo stampede?

Một Redis mới promote có thể thiếu rất nhiều key. Khi tất cả pod cùng truy cập:

~~~text
8 API pods × 500 hot keys
Redis L2 sau failover thiếu 60% hot set
→ hàng nghìn L1 misses / Redis misses
→ nếu mỗi request trực tiếp load DB: DB QPS tăng đột ngột
→ DB chậm, timeout, retry dồn thêm
~~~

Không cần số key lớn mới nguy hiểm: chỉ **một key cực nóng** bị mất cũng có thể khiến hàng nghìn request cùng tải lại.

### 12.1. Đường phục hồi có kiểm soát

~~~mermaid
flowchart TD
    R["Request GET K"] --> L{"Caffeine L1 hợp lệ?"}
    L -->|Có| H["Trả local hit"]
    L -->|Không| C{"Redis L2 có snapshot hợp lệ?"}
    C -->|Có| P["Điền L1 với TTL còn lại"]
    P --> H
    C -->|Không| S{"Được phép trở thành loader?"}
    S -->|Có| D["Double-check L2"]
    D --> W{"L2 đã có?"}
    W -->|Có| P
    W -->|Chưa| B["Gọi nguồn với timeout + bulkhead"]
    B --> V["Kiểm revision/freshness"]
    V --> Q["Put L2/L1 có điều kiện"]
    Q --> H
    S -->|Không| J["Bounded wait + jitter, recheck L2"]
    J --> N{"Đã có snapshot hợp lệ?"}
    N -->|Có| P
    N -->|Hết deadline| F["Fallback hoặc lỗi theo hợp đồng"]
    N -->|Chưa, còn budget| J
~~~

Đây là luồng khái niệm. Một cache key thất bại khi load phải có lối phục hồi khi chủ loader chết hoặc hết lease. Không để loser polling Redis vô hạn và cũng không để mọi loser bỏ qua khóa rồi gọi DB.

### 12.2. Bốn tuyến phòng vệ

1. **Caffeine local single-flight:** hợp nhất nhiều thread cùng key trong một JVM.
2. **Shared Redis L2:** khi có key, các JVM tái sử dụng cùng một snapshot.
3. **Coordination tại L2 miss:** có thể dùng per-key lease để giảm load trùng giữa JVM; lease là tối ưu hiệu năng, phải hiểu rủi ro failover.
4. **Giới hạn tải và retry:** bulkhead, max concurrent loaders, deadline, exponential backoff + jitter và retry budget để bảo vệ database.

Không dùng **một distributed lock duy nhất** cho toàn bộ catalog vì nó gây head-of-line blocking. Khóa cần theo đúng đơn vị cạnh tranh, gồm tenant/biến thể nếu dữ liệu khác nhau.

### 12.3. Retry storm sau failover

Giả sử 500 request miss nguồn và mỗi request retry ba lần bổ sung:

\[
500 \times (1+3)=2.000\ \text{source attempts tối đa}
\]

Nếu gateway, service và DB client đều retry, tổng tải còn có thể **nhân theo số attempts của từng tầng**. Retry không tạo thêm capacity. Cần chủ thể sở hữu policy retry, budget cấp dependency và giới hạn concurrency.

**Jitter chỉ phân tán thời điểm retry**, không giảm tổng attempts tối đa. Single-flight và budget mới ngăn khuếch đại thực sự.

## 13. Warmup sau failover: nạp đúng nhóm, đúng tốc độ

Nạp lại toàn bộ cache ngay sau failover có thể phản tác dụng. Hệ thống không biết những key nào vẫn được truy cập; job preload hàng triệu key có thể đẩy hot set ra vì hết memory, chiếm bandwidth Redis và làm DB quá tải.

### 13.1. Ba phương án

| Phương án | Ưu điểm | Rủi ro |
| --- | --- | --- |
| **Lazy warmup** khi request đến | Chỉ nạp key thực sự cần | Cold miss làm tăng p99, hot key có thể stampede |
| **Prewarm hot set có kiểm soát** | Giảm miss cho key dự báo được truy cập nhiều | Dự báo sai gây lãng phí; dễ tạo spike nguồn |
| **Phục hồi từ persistence** | Giảm phần dữ liệu cần tái tải | Dữ liệu khôi phục có thể cũ so với DB; vẫn phải validate TTL/revision |

Một chiến lược kết hợp: phục hồi phần được lưu, lazy load key dài đuôi, prewarm một số hot key với **concurrency budget nhỏ** và chia thời điểm theo shard.

### 13.2. Ước lượng tải warmup

Giả sử 30.000 hot entries thiếu sau failover, mỗi lần load DB mất trung bình 20 ms CPU/IO ở nguồn. Nếu job nạp 30.000 key trong 30 giây, tương đương **1.000 loads/giây** cộng request người dùng. Con số này có thể vượt capacity nguồn, dù database vẫn khỏe ở trạng thái bình thường.

Hãy tính:

~~~text
warmup_qps_budget =
  min(global_source_capacity - reserved_user_traffic,
      bulkhead_capacity / observed_load_latency)

warmup_duration ≈ missing_hot_keys / sustained_warmup_qps
~~~

Đây là xấp xỉ lập kế hoạch; độ lệch đến từ reuse, throughput không đều, CPU, connection pool, query hotspots và retry. Không nạp nhanh bằng cách bỏ qua tải live.

### 13.3. Không tự gia hạn tuổi của dữ liệu phục hồi

Nếu Redis được restore từ snapshot cũ, một entry có thể mang value revision 20 khi DB đã ở 21. Khi prewarm hoặc đưa sang Caffeine, chỉ **gắn TTL mới sau khi đã xác minh snapshot đáp ứng freshness**; không dùng thời điểm khởi động Redis để xem value đã trở thành mới.

## 14. Spring Boot: kết nối tới Redis có failover

Trong hệ Java, **Spring Data Redis** thường dùng Lettuce hoặc client được cấu hình tương thích. Client phải hiểu topology; cấu hình cho một Redis standalone hard-coded khác với Sentinel hay Cluster.

### 14.1. Ví dụ cấu hình Sentinel qua Spring Boot

~~~yaml
spring:
  data:
    redis:
      sentinel:
        master: mymaster
        nodes:
          - redis-sentinel-1:26379
          - redis-sentinel-2:26379
          - redis-sentinel-3:26379
      connect-timeout: 2s
      timeout: 2s
~~~

Đây là ví dụ cấu hình **mang tính minh họa cho các phiên bản Spring Boot có namespace `spring.data.redis` và hỗ trợ những properties tương ứng**. Kiểm tra chính xác release Spring Boot/Spring Data Redis, TLS, authentication, topology và cơ chế quản lý secret trong môi trường đang dùng. Không nhúng password vào tài liệu hoặc source control.

Với Sentinel, client cần biết **master name** và các Sentinel nodes để phát hiện primary mới. Một DNS service chỉ tới primary cũ mà không cập nhật role không giải quyết failover.

### 14.2. Ví dụ cấu hình Redis Cluster

~~~yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-shard-1:6379
          - redis-shard-2:6379
          - redis-shard-3:6379
        max-redirects: 5
      connect-timeout: 2s
      timeout: 2s
~~~

Đây cũng là ví dụ học tập. Ứng dụng cần topology-aware driver xử lý `MOVED`/`ASK` và refresh topology phù hợp. Trong Redis Cluster, lệnh multi-key/script có thể bị giới hạn bởi hash slot; không giả định một `@CacheEvict(allEntries=true)` hay thao tác bulk delete là một giao dịch nguyên tử toàn cụm.

### 14.3. Không đánh đồng timeout với cache miss

~~~java
enum CacheLookupStatus {
    HIT, MISS, UNAVAILABLE
}

record CacheLookup<T>(
    CacheLookupStatus status,
    T value
) {}

// Ý tưởng ở tầng service, không phải một API có sẵn của Spring:
CacheLookup<ProductSnapshot> lookupProduct(String key) {
    try {
        ProductSnapshot value = redisRead(key);
        return value == null
            ? new CacheLookup<>(CacheLookupStatus.MISS, null)
            : new CacheLookup<>(CacheLookupStatus.HIT, value);
    } catch (RedisConnectionFailureException ex) {
        return new CacheLookup<>(CacheLookupStatus.UNAVAILABLE, null);
    }
}
~~~

Các loại và hàm `ProductSnapshot`, `redisRead`, import `RedisConnectionFailureException` cần được khai báo theo ứng dụng. Đoạn này chỉ thể hiện **phân loại kết quả**, chưa bao hết timeout/serialization/server errors, circuit breaker hay logging.

Tại service:

- `HIT`: kiểm tra revision, TTL/freshness trước khi trả.
- `MISS`: đi qua loader coordination bình thường.
- `UNAVAILABLE`: **không** cho mọi request tự do đổ về DB; áp dụng bounded fallback, bulkhead, request deadline hoặc lỗi theo contract.

Nếu Redis không thể kết nối trong failover, cần quan sát số lần client retry đã được thư viện tự thực hiện để không cộng thêm nhiều tầng retry không kiểm soát.

### 14.4. Caffeine L1 hỗ trợ availability, không chứng minh correctness

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, VersionedSnapshot> local = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();
~~~

`ProductKey` và `VersionedSnapshot` là domain types của ứng dụng. Một L1 hit giúp tránh round trip tới Redis khi primary đổi, nhưng snapshot có thể stale nếu sự kiện invalidation bị bỏ lỡ. Value cần metadata revision/absolute deadline khi freshness policy đòi hỏi; cùng với cơ chế fanout, local watermark hoặc xác minh nguồn theo mức độ rủi ro.

`@Cacheable(sync=true)` có thể giúp phối hợp loader cùng key **khi provider hỗ trợ và trong phạm vi provider**, nhưng không tạo sẵn distributed lock/fencing hay xử lý Redis failover thay cho ứng dụng. Hai CacheManager Caffeine và Redis cũng không tự tạo L1→L2 flow hoàn chỉnh; phải thiết kế và test luồng này.

## 15. Quan sát Redis replication, failover và chất lượng cache

Các lệnh đọc/truy vấn thường hữu ích để quan sát Redis:

~~~redis
ROLE
INFO replication
INFO stats
INFO memory
INFO persistence
INFO clients
~~~

Ở môi trường Sentinel/Cluster, dùng thêm các API/lệnh theo topology được triển khai, ví dụ:

~~~redis
SENTINEL masters
SENTINEL replicas mymaster
CLUSTER INFO
CLUSTER NODES
~~~

**Không phải tất cả lệnh đều có ý nghĩa trên cùng một node**: lệnh `SENTINEL` chạy với endpoint Sentinel, `CLUSTER` áp dụng cho Redis Cluster, còn `ROLE`/`INFO` lấy trên Redis data node. Một deployment managed có thể hạn chế các lệnh quản trị. Những ví dụ trên là lệnh quan sát, không yêu cầu thay đổi cấu hình.

### 15.1. Các metric nên có

| Nhóm | Metric/tín hiệu | Câu hỏi vận hành |
| --- | --- | --- |
| Availability | Primary role, replica connected, failover count, reconnect duration | Redis có đang chuyển vai liên tục không? |
| Replication | Replication offsets/lag, link status, full vs partial sync | Replica nào trễ, resync tốn bao nhiêu tài nguyên? |
| Persistence | AOF/RDB health, last successful snapshot, fsync latency | Nếu restart, còn trạng thái nào có thể phục hồi? |
| Memory | `used_memory`, `maxmemory`, fragmentation, eviction count | Cache có đang mất key do capacity thay vì failover? |
| Cache | Redis GET hit/miss, key count, p95/p99, timeout/error rate | Sau promotion hit ratio và latency thay đổi ra sao? |
| Java/L1 | Caffeine hit/miss, estimated size, heap/GC | L1 có giảm DB load trong failover không? |
| Source | DB QPS, CPU, active connections, queue, timeout | Refill có tạo stampede quá khả năng DB không? |
| Correctness | Revision mismatch, stale serve age, rejected stale publish | Có đang trả bản cache cũ hơn source? |
| Invalidation | Outbox lag, event loss/replay, L1 subscriber reconnect | Pod nào bỏ lỡ sự kiện khi topology đổi? |
| Retry/load | Source attempts vs original operations, retry budget, bulkhead rejects | Client retry có khuếch đại sự cố không? |

Không biến `productId`, token, user ID hoặc mỗi cache key thành metric label có cardinality vô hạn. Nhóm theo cache region, shard, zone, dependency, operation, status và dùng tracing có kiểm soát để điều tra key cụ thể.

### 15.2. SLO/RTO/RPO phải xác định đúng đối tượng

- **RTO (Recovery Time Objective):** khoảng tối đa mục tiêu để service/cache phục hồi chức năng sau sự cố.
- **RPO (Recovery Point Objective):** mức mất thay đổi/dữ liệu có thể chấp nhận với đối tượng cần khôi phục.
- **Freshness SLO:** request không được phục vụ bản sao cũ quá giới hạn định nghĩa.
- **Availability/latency SLO:** tỉ lệ request thành công và p95/p99 trong các giai đoạn bình thường/failover.

Với **cache tái tạo được**, “RPO mất một phần entry cache” có thể được chấp nhận, nhưng RTO warmup và p99 có thể không chấp nhận. Với **dữ liệu nghiệp vụ giữ duy nhất ở Redis**, RPO phải nghiêm túc như một datastore; không được dùng thiết kế cache-aside để che lấp rủi ro.

## 16. Kịch bản sự cố và phương án phản ứng

| Sự cố | Triệu chứng | Cách phản ứng đúng hướng |
| --- | --- | --- |
| Primary chết, replica chưa nhận write cuối | Redis mới thiếu key hoặc có version cũ | Revalidate source, kiểm revision, refill có giới hạn |
| Replica bị lag nhưng được dùng để đọc | L1 nhận snapshot thấp hơn primary | Read policy phù hợp, revision/deadline check, tránh gia hạn TTL cũ |
| Redis failover kéo dài | GET/SET/DEL timeout, reconnect | Breaker, bounded fallback, retry budget, theo dõi RTO |
| Cả cụm Redis mất dataset | Hit ratio về gần 0, DB QPS tăng mạnh | Single-flight, bulkhead, rate-limited warmup, ưu tiên hot keys |
| AOF/RDB restore snapshot cũ | Redis trả key có revision thấp | Validate source revision và absolute freshness trước khi phục vụ |
| Pub/Sub invalidation gián đoạn | Các pod giữ L1 cũ | Reconnect policy, TTL, replay/reconciliation hoặc source check |
| Redis lock write chưa replicate | Có thể hai loader cùng được cấp lease | Chỉ dùng lock như tối ưu nếu chấp nhận; fencing/DB guard cho invariant |
| Sentinel/Cluster chuyển role liên tục | Connection churn, replication resync, p99 tăng | Đo topology/CPU/network, kiểm điều kiện failover và nguồn lỗi |
| Redis `maxmemory` quá thấp | Eviction liên tục không liên quan failover | Capacity sizing, tách workload, value weight, eviction policy |
| Thử lại tại nhiều tầng | DB attempts tăng đột biến, long tail | Một owner retry policy, jitter, deadline và shared budget |

### 16.1. Runbook ưu tiên khi Redis đang failover

1. **Xác định trạng thái nguồn chân lý:** database có khỏe và vẫn giữ revision đúng không?
2. **Xác định topology:** primary nào đang phục vụ, replica nào healthy, client còn trỏ địa chỉ cũ không?
3. **Phân loại lỗi cache:** miss bình thường, unavailable, stale revision hay corruption; không gộp thành cùng một exception.
4. **Giới hạn tải nguồn:** bật/kiểm bulkhead, retry budget, source timeout và circuit breaker; tránh cho toàn cụm fallback DB.
5. **Khôi phục luồng invalidation:** kiểm outbox, event consumer, Pub/Sub reconnect và replay/reconcile các khoảng mất.
6. **Warmup từng phần:** ưu tiên hot keys với rate limit, không full flush/refill hàng loạt.
7. **Xác minh dữ liệu:** đối chiếu sample revision, absolute deadline và API p99/DB QPS; không chỉ thấy Redis `PING` thành công là đóng sự cố.

Các bước là mẫu tư duy vận hành, không phải một tập lệnh thay đổi production. Thao tác promote/failover/flush thủ công phải đi theo runbook hạ tầng có phê duyệt và đánh giá rủi ro.

## 17. Kiểm thử lỗi theo timeline xác định

### 17.1. Test A — write được ACK nhưng replica chưa nhận

~~~text
Given:
  Database có P123 revision 21.
  Redis primary lưu revision 21, replica vẫn revision 20.
When:
  Primary chết trước khi replicate revision 21.
  Replica được promote thành primary mới.
Then:
  Redis có thể trả v20/nil tùy trạng thái.
  Reader không được suy ra v20 là mới chỉ vì GET thành công.
  Revalidation/loader phục hồi v21 theo freshness policy.
~~~

Đây là failure-mode test cần môi trường cho phép kiểm soát replication timing hoặc mô phỏng ở adapter với dữ liệu kiểm chứng; không nên kỳ vọng failover thật luôn tạo đúng thứ tự race trong mọi lượt chạy.

### 17.2. Test B — Redis unavailable trong 5 giây

~~~text
T0: Redis bắt đầu timeout.
T1: 1000 request đến trong 8 pod, cùng hot key K.
T2: Breaker/circuit policy phân loại Redis unavailable.
T3: Chỉ số source loaders tới DB bị giới hạn.
T4: Redis phục hồi, client refresh topology.

Assert:
  Không có 1000 fallback DB không giới hạn.
  Max attempts/deadline/retry budget được tôn trọng.
  API không treo vô hạn, không cache timeout thành NotFound.
~~~

### 17.3. Test C — Pub/Sub mất một sự kiện trong lúc failover

~~~text
1. Pod A/B/C warm cùng revision 20 ở Caffeine.
2. Ngắt kết nối Pub/Sub của pod C.
3. Writer commit revision 21; Redis L2 invalidated.
4. A/B nhận event; C bỏ lỡ.
5. C reconnect.
6. Assert:
   C clear/revalidate/replay hoặc ngừng dùng v20
   trong freshness contract được định nghĩa.
~~~

### 17.4. Test D — Redis restore trả bản cũ

~~~text
1. DB revision 21, Redis snapshot backup chứa revision 20.
2. Restore Redis từ backup trong môi trường thử.
3. GET P123 trả revision 20.
4. Reader xác minh revision/freshUntil.
5. Không để L1 tạo TTL mới khiến v20 vượt hard deadline.
~~~

### 17.5. Test E — lock cũ sống lại sau failover

~~~text
1. Loader A acquire Redis lock tokenA, nhận OK.
2. Primary lỗi trước replication lock.
3. Loader B acquire trên primary mới tokenB.
4. B hoàn tất snapshot revision 21.
5. A tiếp tục với revision 20.
6. Resource-level version/fencing từ chối A nếu contract cấm regression.
~~~

### 17.6. Test F — read–invalidate–put

~~~text
1. Reader A miss, load revision 20 và dừng trước put.
2. Writer commit DB revision 21, invalidates Redis/L1.
3. Thả Reader A để put v20.
4. Assert: nếu contract cấm stale-fill,
   watermark/versioned key/atomic publish ngăn v20.
~~~

Không dùng sleep ngẫu nhiên để “hy vọng” race xuất hiện. Dùng latch/barrier, fault injection hoặc mô phỏng dependency tại ranh giới I/O. Kiểm thử integration với Redis thật để đánh giá route/failover/timeouts; mock chỉ có ích cho logic đơn vị.

## 18. Bài thực hành: Redis L2 chuyển primary trong hệ Spring Boot

Giả định hệ thống:

- **8 Spring Boot pods** mỗi pod có Caffeine L1; Redis L2 dùng chung với 1 primary và 2 replicas, có cơ chế failover phù hợp.
- PostgreSQL là source of truth; dữ liệu catalog lưu theo tenant, currency và revision.
- Redis đang giữ khoảng 100.000 cache entries; Caffeine mỗi pod giữ tối đa 20.000 entries.
- 500 hot keys chiếm 70% traffic. Khi primary lỗi, khoảng 30% hot keys không còn trên primary mới.
- Caffeine TTL 15 giây; Redis TTL 120 giây; mô tả sản phẩm cho phép stale giới hạn; giá chốt đơn phải được xác minh từ nguồn.

### Nhiệm vụ 1 — mô tả điều gì được mất và điều gì không

Điền bảng:

| Dữ liệu | Source of truth | Có chấp nhận Redis loss? | Điều kiện phục hồi/độ mới |
| --- | --- | --- | --- |
| Product snapshot | PostgreSQL | Thường có | Loader có giới hạn, revision và TTL |
| Search result cache | Search index/source phù hợp | Có điều kiện | Query tái chạy, freshness budget |
| Session/token revocation | Theo kiến trúc auth của hệ thống | Không tự giả định | Security contract và durable state |
| Rate-limit counters | Tùy cơ chế quota | Không tự giả định | Không được bypass hạn mức trái chính sách |
| Order/stock/price confirmation | DB transaction | Không dùng Redis làm bản duy nhất | DB invariant và idempotency |

### Nhiệm vụ 2 — vẽ timeline failover

1. Redis primary SET revision 21 và ACK, nhưng replica chưa nhận.
2. Primary lỗi, replica revision 20 được promote.
3. API đọc L2, nhận revision 20 và dự định put vào Caffeine.
4. Invalidation event cũng có thể chưa được một pod nhận.
5. Giải thích các điểm cần revision, `freshUntil`, reconnect và source check.

### Nhiệm vụ 3 — thiết kế phục hồi không dồn tải

- Chỉ tại L2 miss mới cho phép một loader/key ở cấp cụm nếu có lợi ích.
- Caffeine gộp nạp trong JVM; loser chờ/recheck có deadline và jitter.
- Rate-limit prewarm hot set, giữ budget DB cho request live.
- Source timeout, bulkhead, circuit breaker và retry budget phải được đo.
- Không thay dữ liệu lỗi network bằng negative cache `NotFound`.

### Nhiệm vụ 4 — so sánh cấu hình

| Phương án | Điều cải thiện | Giới hạn còn lại |
| --- | --- | --- |
| Redis primary đơn, không persistence | Đơn giản, có thể nhanh | Restart/failure có thể làm mất toàn dataset |
| Primary + replica với failover | Availability và đường phục hồi role | Replication lag, ACKed write loss |
| Primary + replica + persistence | Có thêm đường restore node | Không tạo atomic commit qua replica |
| Redis Cluster đa shard + replicas | Scale data/throughput, failover theo shard | Routing, resharding, cross-slot, lag riêng từng shard |
| Durable event + revision + bounded refill | Cải thiện correctness và recovery | Tốn metadata/ops, vẫn cần bảo vệ nguồn |

### Nhiệm vụ 5 — đo hiệu quả thực

Tạo dashboard theo phút gồm:

- Failover events, thời gian reconnect/topology refresh và Redis availability.
- Replication lag/offset, AOF/RDB health, key count, eviction và Redis used memory.
- Cache L1/L2 hit/miss, source load concurrency, DB QPS, timeout và p95/p99.
- Revision mismatch, stale response age, invalidation lag/replay backlog.
- Retry attempts/original requests, rejected retry budget và bulkhead saturation.

Chạy fault injection có kiểm soát; so sánh trước/trong/sau failover với cùng workload. Tỷ lệ hit tăng hoặc Redis có `PING` thành công **không đủ** để chứng minh hệ phục hồi đúng.

### Câu hỏi tự kiểm tra

1. Tại sao Redis `SET` trả `OK` vẫn có thể biến mất sau primary failover?
2. Replication và RDB/AOF persistence khác nhau ở trách nhiệm gì?
3. Redis Sentinel có tự sharding key như Redis Cluster không?
4. Redis Cluster dùng hash slots để làm gì? Failover một shard có làm mọi key nhất quán nguyên tử không?
5. Vì sao replica read có thể khiến Caffeine giữ bản cũ lâu hơn replication lag thực tế?
6. Vì sao `WAIT` không đủ để khẳng định tất cả cache writes đã trở thành durable/linearizable?
7. Nếu Redis mất 30% hot keys, tại sao tăng số lần retry DB có thể làm sự cố nặng hơn?
8. Redis Pub/Sub có replay sự kiện invalidation khi một pod mất kết nối không?
9. Một consumer group trên stream có tự gửi mọi event tới mọi JVM không?
10. Owner token và fencing token khác nhau thế nào khi Redis lock bị mất lúc failover?
11. Tại sao dữ liệu cache mất có thể được chấp nhận, còn thông tin thu hồi quyền không thể mặc định như vậy?
12. Nếu Redis restore từ snapshot cũ, làm sao ngăn revision 20 ghi đè revision 21?
13. Vì sao TTL L1 được cấp mới từ snapshot L2 gần hết hạn có thể làm vi phạm hard freshness budget?
14. Metrics nào chứng minh source không bị quá tải khi Redis vừa chuyển vai?

**Tiêu chí hoàn thành:** bạn giải thích chính xác **nhân bản, chuyển đổi primary và các đường có thể mất dữ liệu cache**, phân biệt durability với availability, chọn mô hình Sentinel/Cluster theo nhu cầu, và thiết kế đường nạp lại từ nguồn chân lý với revision/freshness cùng giới hạn concurrency. Khi triển khai **DATA_CACHING** bằng Caffeine, Redis và Spring Cache, bạn biết cách kiểm thử failover thật, xử lý invalidation bị lỡ và đo DB QPS, p99, cache hit/miss để hệ thống có thể phục hồi mà không đổi tính đúng đắn lấy tốc độ.
