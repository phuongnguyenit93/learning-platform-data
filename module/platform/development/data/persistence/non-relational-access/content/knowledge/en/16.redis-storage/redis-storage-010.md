# Tiêu chí bảo vệ dữ liệu khi Redis được dùng làm nguồn lưu trữ chính

## 1. Redis là cache hay nguồn dữ liệu có thẩm quyền?

Redis là hệ lưu trữ key–value trong bộ nhớ với thao tác nhanh, nhiều cấu trúc dữ liệu và hỗ trợ persistence. Trong ứng dụng Java, Redis thường nằm trước MongoDB hoặc một nguồn bền khác để giảm độ trễ. Nhưng Redis cũng có thể được chọn làm **nguồn lưu trữ chính** (*authoritative store*) của giỏ hàng, phiên đăng nhập, hạn mức, trạng thái tác vụ hoặc một tập thông tin nghiệp vụ.

Khác biệt quyết định nằm ở câu hỏi: **Nếu Redis mất toàn bộ dữ liệu ngay bây giờ, ta có thể tái tạo những key nào và bằng chứng nào được dùng để làm việc đó?**

- **Cache:** Redis giữ bản sao có thể tải lại từ MongoDB/Cassandra/nguồn khác. Mất key là cache miss, không nhất thiết mất dữ liệu nghiệp vụ.
- **Projection:** Redis giữ trạng thái được dựng từ log sự kiện bền vững. Nếu log còn đầy đủ, có thể replay và rebuild.
- **Primary store:** Redis sở hữu bản ghi chính. Nếu mất key và không có backup, ledger hay event gốc, dữ liệu có thể mất vĩnh viễn.

Ví dụ một dịch vụ Java:

```text
Client thanh toán đơn hàng O-701
Java: SET order:O-701 "PAID"
Redis primary: OK
Java: trả HTTP 200
Redis primary chết trước khi replica nhận ghi
Replica được promote, key order:O-701 vẫn là "PENDING"
```

Với cache, một giá trị cũ có thể được refresh. Với trạng thái thanh toán có thẩm quyền, đây là **vi phạm nghiêm trọng hợp đồng nghiệp vụ**.

Bài thuộc chương **Redis lưu trữ** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, nơi Java truy cập các mô hình NoSQL document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra và Neo4j. Trọng tâm hôm nay không phải cú pháp `SET/GET`, mà là **tiêu chí chứng minh Redis đủ an toàn khi không có một database khác làm nguồn sự thật**.

Sau bài này, bạn có thể xác định yêu cầu độ bền, lựa chọn persistence/replication/eviction phù hợp, lập kế hoạch sao lưu và kiểm thử lỗi, thiết kế CAS/idempotency trong Java và nhận biết tình huống Redis không đáp ứng yêu cầu.

## 2. Tiêu chí đầu tiên: viết rõ hợp đồng bảo vệ dữ liệu

Một câu như “Redis rất nhanh và có replica nên đủ an toàn” không phải tiêu chí kỹ thuật có thể kiểm thử. Với mỗi keyspace phải trả lời:

| Tiêu chí | Câu hỏi quyết định | Bằng chứng cần có |
| --- | --- | --- |
| Quyền sở hữu | Redis có phải nguồn cuối cùng? | Sơ đồ data ownership, cách rebuild |
| Độ bền | Một write đã ACK được phép mất sau lỗi nào? | RPO, crash/failover tests |
| Khả dụng | Khi primary hỏng có phục vụ tiếp được không? | RTO, failover drill |
| Nhất quán | Primary mới có thể thiếu write đã xác nhận không? | Lịch sử operation ID/version |
| Dung lượng | Key có bị evict để giải phóng memory không? | Policy, memory headroom, metrics |
| Vòng đời | Key có bị TTL hoặc tác vụ xóa ngoài ý muốn không? | Retention contract, tests |
| Đúng đắn | Hai client có thể cùng thực hiện một intent không? | CAS, idempotency, race tests |
| Phục hồi | Có backup độc lập đọc được và diễn tập restore không? | Restore log, checksum, RPO/RTO thực |
| Bảo mật | Ai có quyền đọc/ghi/xóa/restore? | TLS, ACL, network, audit |
| Vận hành | Có cảnh báo và người chịu trách nhiệm không? | SLO, runbook, pager ownership |

Một key `cache:product:*` có thể chịu eviction, còn key `ledger:payment:*` không thể chỉ dựa vào TTL hoặc backup hằng ngày nếu doanh nghiệp cấm mất một khoản thanh toán đã xác nhận.

### 2.1. Đánh giá theo loại dữ liệu thay vì theo sản phẩm

| Loại dữ liệu | Mức mất mát có thể chấp nhận | Gợi ý |
| --- | --- | --- |
| Cache sản phẩm | Cao, nếu luôn rebuild được | Redis cache hợp lý |
| Ranking tính lại được | Có thể chấp nhận trễ | Redis projection + log nguồn |
| Giỏ hàng | Phụ thuộc cam kết sản phẩm | Redis authoritative chỉ khi RPO/RTO được phê duyệt |
| Đếm lượt xem | Có thể chấp nhận sai số theo SLO | Redis có thể phù hợp |
| Token chống replay | Mất trạng thái có tác động bảo mật | Phải thiết kế fail-closed và retention |
| Số dư, thanh toán, ledger | Thường không chấp nhận mất write đã ACK | Cần cơ chế durability/transaction chứng minh được; thường cân nhắc nguồn bền khác |

**Redis không bị cấm làm nguồn chính.** Nhưng việc phê duyệt phải dựa trên rủi ro **cụ thể của từng nghiệp vụ**, không chỉ benchmark latency.

## 3. RPO, RTO và ý nghĩa thực sự của một lần ghi thành công

**RPO (Recovery Point Objective)** mô tả lượng dữ liệu có thể mất khi phục hồi, thường quy ra khoảng thời gian hoặc tập các transaction/operation đã xác nhận. **RTO (Recovery Time Objective)** là mục tiêu thời gian khôi phục khả năng phục vụ.

Ví dụ:

> “Nếu mất một Redis node, dịch vụ giỏ hàng phải phục hồi trong cửa sổ vận hành đã thống nhất, và mức mất thay đổi không vượt phạm vi được chấp nhận theo thử nghiệm.”

Đó là **mục tiêu**, chưa phải bằng chứng. Cần đo điều kiện phục hồi và các thao tác cụ thể bị mất.

### 3.1. Nhiều mức ACK cần phân biệt

```text
Java gửi SET
    |
    v
Primary xử lý trong bộ nhớ
    |
    +-- Trả OK cho client
    |
    +-- AOF ghi/đồng bộ theo cấu hình
    |
    +-- Replica nhận hoặc áp dụng thay đổi bất đồng bộ
    |
    +-- Backup độc lập được chụp ở thời điểm khác
```

Các nhánh trên là những **lớp bảo vệ khác nhau**, không phải một tiến trình tuần tự bảo đảm tất cả phải xong rồi Redis mới trả OK.

Một `SET` trả `OK` **không tự chứng minh**:

- Đã fsync xuống disk.
- Mọi replica đã nhận.
- Replica được promote sau này chắc chắn chứa key mới.
- Backup đã chứa dữ liệu.
- Dữ liệu sẽ không bị xóa bởi TTL, eviction hoặc lỗi vận hành.

### 3.2. Các loại lỗi cần tách biệt

- Redis process crash nhưng disk còn.
- Host mất điện, kernel filesystem cache chưa flush.
- Disk/volume hỏng hoặc bị xóa.
- Primary chết trước replica bắt kịp.
- Availability zone/region mất.
- Người vận hành xóa nhầm `FLUSHDB` hoặc chạy deployment sai.
- Ứng dụng ghi đè/xóa key do bug.
- Key hết TTL hoặc bị eviction.
- AOF/RDB/backup corrupt.
- Restore snapshot cũ khiến dữ liệu xóa được tái sinh.

Không có **một** cấu hình bảo vệ khỏi tất cả. Persistence, replication, backup, kiểm soát quyền và idempotency là những lớp bổ sung.

## 4. Redis persistence: ba lựa chọn căn bản

Redis chủ yếu phục vụ dữ liệu từ RAM nhưng có cơ chế lưu trạng thái ra storage.

| Cơ chế | Cách vận hành | Rủi ro khi làm nguồn |
| --- | --- | --- |
| Không persistence | Trạng thái live ở bộ nhớ/các replica | Khi không còn bản hợp lệ thì không có dữ liệu để load |
| **RDB snapshot** | Định kỳ ghi snapshot dataset | Các ghi sau snapshot gần nhất có thể mất |
| **AOF** | Ghi log thao tác thay đổi theo cơ chế Redis | Mức dữ liệu có thể mất phụ thuộc fsync, storage, crash |
| RDB + AOF | Kết hợp các cơ chế theo cấu hình | Vẫn cần backup độc lập và kiểm thử restore |

### 4.1. RDB không có nghĩa snapshot được chụp mỗi đúng N giây

Ví dụ `redis.conf` mang tính minh họa:

```conf
save 900 1
save 300 10
save 60 10000
```

Các rule trên là điều kiện trigger snapshot dựa trên số thay đổi trong cửa sổ thời gian. **Không phải** cam kết rằng snapshot luôn hoàn tất đúng deadline: lỗi fork, disk đầy hoặc I/O quá tải có thể khiến snapshot không tạo được.

Nếu **chỉ bật RDB**, một crash trước snapshot tiếp theo có thể làm mất những lần ghi mới nhất sau snapshot trước đó.

### 4.2. AOF giúp thu hẹp khoảng mất dữ liệu nhưng có đánh đổi

```conf
appendonly yes
appendfsync everysec
```

`appendfsync everysec` thường cân bằng throughput và độ bền, nhưng **không phải giới hạn mất tối đa chính xác một giây trong mọi lỗi**. Filesystem, kernel, storage controller, quá tải và cách crash đều ảnh hưởng hành vi thực tế.

```conf
appendonly yes
appendfsync always
```

`appendfsync always` tăng tần suất yêu cầu đồng bộ dữ liệu xuống storage; có thể giảm cửa sổ mất dữ liệu của một số dạng crash với chi phí latency/throughput. Nó **không bảo vệ** khỏi mất cả disk/site, bug xóa key, failover sang replica chậm, backup không hợp lệ hoặc hardware báo sai về độ bền.

`appendfsync no` để hệ điều hành quyết định flush theo chính sách của nó, nên phải đánh giá mức rủi ro rất cẩn thận trước khi dùng cho nguồn không tái tạo.

### 4.3. Độ bền phải gắn với failure model

Không viết “AOF on = dữ liệu không mất”. Hợp đồng tốt hơn:

> “Khi Redis process khởi động lại trên storage còn nguyên, chúng tôi kiểm chứng có thể phục hồi các ghi đáp ứng mức persistence/ACK đã chọn; các tình huống disk mất, replica lag và lỗi thao tác được bảo vệ bằng các lớp khác.”

Mọi phát biểu phải có **kịch bản test và bằng chứng**, không chỉ file cấu hình.

## 5. AOF rewrite, RDB fork và disk/memory headroom

AOF có thể dài hơn nhiều so với dataset hiện tại do chứa lịch sử các lần thay đổi. Redis hỗ trợ **AOF rewrite**, tạo trạng thái log được tối ưu hóa. Redis ở những phiên bản mới có thể tổ chức AOF thành **nhiều file kèm manifest**.

Hệ quả:

- Rewrite **không phải backup độc lập**.
- Khi backup một bộ AOF nhiều file, cần quy trình **snapshot nhất quán**, không copy ngẫu nhiên một file riêng.
- RDB save/AOF rewrite có thể dùng fork và copy-on-write (COW), làm tăng nhu cầu bộ nhớ tạm thời.
- AOF append/fsync/rewrite có thể gây I/O contention và tail latency.
- Disk full, permission sai hoặc storage lỗi có thể làm mất khả năng persistence trong khi Redis vẫn có một phần chức năng phục vụ.
- Phải biết cách xử lý file hỏng theo phiên bản Redis; không xóa file persistence bị lỗi rồi coi là “đã sửa”.

### 5.1. Capacity không chỉ là tổng bytes của key/value

```text
Memory cần dự trù
  = payload + key/object/hash-table overhead
  + fragmentation + client/replication buffers
  + growth headroom + fork/COW peaks

Disk cần dự trù
  = RDB/AOF files + rewrite temporary space
  + snapshots/backups + log/storage headroom
```

Không đặt `maxmemory` bằng đúng toàn bộ RAM vật lý của host rồi coi persistence không cần bộ nhớ. Redis Cluster còn có memory budget **theo từng shard**, không phải một pool không giới hạn dùng chung giữa các node.

### 5.2. Khi nào persistence lỗi trở thành sự cố nghiêm trọng?

Nếu Redis là nguồn chính, AOF write/rewrite failure, RDB save failure liên tục hoặc không còn disk headroom phải được coi là **điều kiện không đáp ứng durability contract**, không chỉ một warning ít ưu tiên.

Cần metric, alert, playbook, và quy định có được tiếp tục nhận ghi trong lúc lớp persistence suy giảm hay không.

## 6. Replication bất đồng bộ và rủi ro mất ghi sau failover

Ở những deployment Redis phổ biến, primary chấp nhận ghi rồi replica nhận cập nhật **bất đồng bộ**.

```mermaid
sequenceDiagram
    participant App as Java client
    participant P as Redis primary
    participant R as Redis replica
    App->>P: SET order:O-701 "PAID"
    P-->>App: OK
    Note over P,R: Replica chưa chắc nhận write
    P--xR: Primary lỗi
    Note over R: Replica được promote có thể thiếu PAID
```

**High availability** nghĩa là có thể tiếp tục phục vụ sau lỗi. **Durability của ghi đã ACK** nghĩa là nguồn mới giữ được các thay đổi được xác nhận. Hai mục tiêu không đồng nghĩa.

### 6.1. Sentinel và Redis Cluster không mặc nhiên là consensus transaction

- **Sentinel:** giám sát, phát hiện primary lỗi và điều phối failover trong mô hình tương ứng. Replication vẫn có thể bất đồng bộ, có cửa sổ mất dữ liệu.
- **Redis Cluster:** sharding qua hash slot và hỗ trợ failover từng shard; mỗi shard có failure domain/replica lag của nó.
- **Managed service:** có thể cung cấp lớp backup/HA tốt hơn, nhưng mức durability phụ thuộc **gói dịch vụ, phiên bản, topology và SLA cụ thể**.

Không được suy ra “có ba replica” nghĩa là mọi `SET` đã được majority commit bền vững.

### 6.2. Thử nghiệm phải dựa trên operation đã ACK

Một bài drill:

1. Ghi chuỗi operation ID và version.
2. Chỉ ghi nhận operation nào client **đã nhận ACK**.
3. Làm lỗi primary tại nhiều thời điểm khác nhau.
4. Đợi/promote replica theo cơ chế thật.
5. Đối chiếu những operation đã ACK với trạng thái Redis mới.
6. Đo mất ghi, thời gian ngừng phục vụ và số kết quả chưa xác minh.

Nếu một `PAID` đã ACK biến mất mà use case không cho phép, **deployment đó không đạt yêu cầu**, dù failover thành công trong vài giây.

## 7. `WAIT`, `WAITAOF` và replication guardrails

### 7.1. `WAIT` là chờ replica acknowledgment, không phải fsync

```redis
SET order:O-701 "PAID"
WAIT 1 1000
```

`WAIT 1 1000` chờ tối đa khoảng 1.000 ms cho ít nhất một replica xác nhận tiến độ replication của những write trước đó từ connection theo ngữ nghĩa Redis. Lệnh trả **số replica đã ACK**, không phải Boolean “dữ liệu chắc chắn tồn tại mãi”.

- Nếu kết quả thấp hơn số yêu cầu, **không** suy ra `SET` đã rollback.
- Replica nhận write không đồng nghĩa đã fsync xuống disk.
- `WAIT` không chuyển Redis thành một kho consensus/linearizable.
- Cần bảo đảm thứ tự `SET` rồi `WAIT` ở **cùng client connection context** phù hợp; không ghép ngẫu nhiên hai connection rồi suy ra cùng bảo đảm.
- Chờ thêm replica làm tăng latency.

### 7.2. `WAITAOF` khi phiên bản Redis hỗ trợ

Ở phiên bản Redis có `WAITAOF`, client có thể yêu cầu chờ điều kiện liên quan AOF fsync tại local/replicas theo tham số hỗ trợ. Đây là tín hiệu bổ sung khác `WAIT`, **không tự là backup hay transaction toàn cluster**.

Phải xác minh phiên bản, topology, chính sách AOF, cách driver/Lettuce gửi lệnh và timeout. Kết quả chờ không đạt **không chứng minh lần ghi trước chưa được áp dụng**.

### 7.3. Giới hạn ghi nếu replica không đủ khỏe

```conf
# Guardrail minh họa, KHÔNG phải synchronous replication
min-replicas-to-write 1
min-replicas-max-lag 10
```

Các tùy chọn trên có thể giới hạn ghi khi thiếu replica đủ gần theo tiêu chí quan sát của Redis. Chúng **không yêu cầu từng write phải đợi replica xác nhận trước khi primary trả ACK**. Vì vậy chỉ giúp giảm rủi ro, không tự chứng minh RPO=0.

## 8. Redis Cluster: multi-key transaction có giới hạn hash slot

Một source-of-truth có thể cần đổi order và trừ stock trong cùng ý định:

```text
order:O-701
inventory:P-101
```

Trong Redis Cluster, hai key có thể thuộc **hai hash slot khác nhau**. Lua script hoặc transaction nhiều key không có ngữ nghĩa atomic trên mọi slot chỉ vì chúng cùng nằm trong một cluster.

Hash tag có thể đặt các key cùng slot:

```text
{order:O-701}:state
{order:O-701}:operations
```

Điều này hữu ích để bảo vệ một aggregate và sổ kết quả thao tác cùng slot, nhưng cũng có chi phí:

- Một slot/shard có thể trở thành **hot spot** nếu gom quá nhiều aggregate.
- Không tự bảo vệ bất biến giữa order và product stock nếu chúng thuộc các aggregate khác nhau.
- Thay đổi mô hình key/shard sau này có thể cần migration.
- Atomicity trên một shard không loại bỏ rủi ro mất ghi khi shard primary failover.

Nếu một nghiệp vụ thật sự cần **transaction tức thời trên nhiều aggregate ở nhiều shard**, có thể cần đổi data model hoặc dùng kho với transaction phù hợp hơn.

## 9. Bảo vệ dữ liệu trước eviction khi RAM đầy

Nếu Redis là nguồn chính cho dữ liệu không thể tái tạo, `maxmemory-policy` là một quyết định có tác động trực tiếp đến việc **Redis được phép xóa key nào**.

Ví dụ:

```conf
maxmemory 8gb
maxmemory-policy noeviction
```

`noeviction` làm các lệnh cần cấp phát thêm bộ nhớ có thể **bị từ chối khi đạt giới hạn** thay vì Redis chủ động chọn key để evict theo chính sách cache.

Điều này thường phù hợp hơn `allkeys-lru` cho dữ liệu nguồn, nhưng không có nghĩa mọi ghi sẽ thành công hoặc dữ liệu an toàn trước mọi dạng lỗi.

### 9.1. Chọn policy theo khả năng chịu mất dữ liệu

| Policy | Hành vi khái quát | Phù hợp với nguồn không tái tạo? |
| --- | --- | --- |
| `noeviction` | Từ chối một số write cần memory khi thiếu chỗ | Thường là hướng an toàn hơn |
| `allkeys-lru` | Có thể evict key trong toàn bộ keyspace theo LRU xấp xỉ | Không nên chọn mặc định |
| `allkeys-lfu` | Có thể evict key theo tần suất truy cập ước lượng | Không nên chọn mặc định |
| `allkeys-random` | Có thể loại key ngẫu nhiên | Không phù hợp nếu key không được mất |
| `volatile-lru`/`volatile-ttl` | Chọn trong tập key có expiry | Vẫn có thể mất key nguồn có TTL |

Redis còn các policy khác tùy phiên bản. **Một key chưa đến TTL vẫn có thể bị eviction** nếu nằm trong tập key eligible.

### 9.2. `noeviction` không thay thế capacity planning

Khi đạt memory limit, write có thể trả OOM/capacity error. Ứng dụng phải phân biệt lỗi này với:

- `NOT_FOUND` khi đọc.
- `CONFLICT` khi CAS version không thỏa.
- Timeout/`UNKNOWN` khi không rõ write đã áp dụng.
- Thành công được ACK.

Một nguồn chính **từ chối ghi rõ ràng** thường tốt hơn âm thầm xóa dữ liệu cũ, nhưng phải thiết kế hành vi degradation, backpressure, autoscale/migration và SLO.

### 9.3. Không trộn cache và authoritative data trong một policy

Đặt `cache:product:*` và `order:*` cùng Redis instance với `allkeys-lru` nghĩa là cả hai nhóm có thể chịu eviction, dù chỉ nhóm cache tái tạo được. **Key prefix không cô lập memory policy**.

Khi yêu cầu bảo vệ khác nhau, cân nhắc Redis instance/cluster riêng, hạn mức khác hoặc thay công nghệ cho dữ liệu nguồn.

## 10. TTL, DEL và eviction là ba nguyên nhân khác nhau

Redis hỗ trợ thời gian sống của key:

```redis
SET session:S-701 "active" EX 600
TTL session:S-701
DEL session:S-701
```

Ba hành vi cần phân biệt:

1. **Expiration:** key hết hiệu lực theo TTL, Redis có active/lazy expiration.
2. **Explicit deletion:** client/operator chủ động gọi `DEL` hoặc `UNLINK`.
3. **Eviction:** Redis tự loại key để giải phóng RAM theo maxmemory policy.

Một `GET` trả nil hoặc `TTL` trả `-2` chỉ chứng minh key không tồn tại tại thời điểm đọc, **không biết nguyên nhân**.

### 10.1. `noeviction` vẫn cho key TTL hết hạn

`noeviction` không chặn expiration. Nếu một khóa nguồn được đặt TTL 24 giờ, nó vẫn có thể biến mất khi thời hạn đến, kể cả khi RAM còn rất nhiều.

Đối với order/ledger không được phép mất sau 24 giờ, **không đặt TTL chỉ để tiết kiệm RAM**. Retention phải do chính sách nghiệp vụ quyết định.

### 10.2. `SET` không giữ TTL mặc định trong mọi trường hợp

```redis
SET session:S-701 "v1" EX 600
SET session:S-701 "v2"
TTL session:S-701
```

Lệnh `SET` thay giá trị thông thường có thể **bỏ expiry hiện có**, trừ khi dùng biến thể giữ TTL phù hợp như `KEEPTTL` trong phiên bản hỗ trợ. Ngược lại, liên tục gọi `SETEX` có thể **gia hạn** phiên mặc dù business muốn một deadline tuyệt đối.

### 10.3. Hết hiệu lực logic khác xóa vật lý

Dữ liệu hết TTL có thể không còn được lookup trả về, nhưng các bản RDB/AOF/backup và downstream projection có thể còn chứa thông tin đó. Đừng dùng TTL làm bằng chứng duy nhất rằng dữ liệu cá nhân đã bị xóa triệt để trên mọi hệ.

## 11. Bất biến dữ liệu: atomic command không phải transaction nghiệp vụ

Redis có các lệnh đơn nguyên tử trong phạm vi instance xử lý, ví dụ `INCR`, `HINCRBY`. Nhưng nếu tồn kho bằng 0, `HINCRBY ... -1` vẫn có thể làm số âm nếu thiếu kiểm tra.

Anti-pattern Java:

```java
String raw = redis.get("stock:P-101");
long current = Long.parseLong(raw);
redis.set("stock:P-101", Long.toString(current - 1));
```

Hai client có thể cùng đọc 10 rồi cùng ghi 9, làm mất một lần trừ. `synchronized` trong một JVM không bảo vệ nhiều replica ứng dụng.

### 11.1. Lua kiểm tra và thay đổi trong một ranh giới atomic

```lua
-- KEYS[1] = Redis Hash inventory
-- ARGV[1] = quantity cần trừ (số nguyên dương)

local raw = redis.call('HGET', KEYS[1], 'available')
if not raw then
    return -1 -- NOT_FOUND
end

local stock = tonumber(raw)
local qty = tonumber(ARGV[1])

if not stock or not qty or qty <= 0
   or qty % 1 ~= 0 then
    return redis.error_reply('INVALID_QUANTITY')
end

if stock < qty then
    return 0  -- INSUFFICIENT
end

redis.call('HINCRBY', KEYS[1], 'available', -qty)
return 1      -- APPLIED
```

Script minh họa; production phải kiểm tra miền số nguyên và precision của Lua/Redis, tránh dùng `tonumber` cho những số vượt miền chính xác. Script chạy nguyên tử đối với command khác tại instance phù hợp, nhưng **không phải giao dịch với rollback tùy ý** nếu script đã ghi rồi gặp runtime error.

### 11.2. Lettuce gọi Lua

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

static int reserve(
    RedisCommands<String, String> redis,
    String inventoryKey,
    long quantity
) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    Long code = redis.eval(
        RESERVE_SCRIPT,
        ScriptOutputType.INTEGER,
        new String[]{inventoryKey},
        Long.toString(quantity)
    );

    if (code == null) {
        throw new IllegalStateException("Missing Redis result");
    }
    return Math.toIntExact(code);
}
```

`RESERVE_SCRIPT` là chuỗi Lua được ứng dụng định nghĩa. Cần map các mã thành `APPLIED`/`NOT_FOUND`/`INSUFFICIENT`, tách khỏi transport/OOM/timeout.

### 11.3. Script atomic không làm dữ liệu bền hơn

Ngay cả khi script trừ stock đúng một lần trên primary, replica có thể chưa nhận write, AOF có thể chưa fsync, và failover có thể hồi phục stock cũ. **Correctness trong lúc lệnh chạy** khác **durability sau lệnh**.

## 12. `WATCH/MULTI/EXEC` và phạm vi transaction

Redis hỗ trợ optimistic concurrency với `WATCH`, `MULTI`, `EXEC`:

```redis
WATCH order:O-701
HGET order:O-701 version
MULTI
HSET order:O-701 version 8 status "PAID"
EXEC
```

Đây là phác họa trình tự; application phải so sánh version với giá trị mong đợi **sau HGET và trước MULTI** rồi mới queue update.

- `WATCH` state gắn với connection; không chia một connection transaction giữa nhiều luồng để lệnh đan xen.
- `EXEC` có thể abort khi key bị thay đổi; phải kiểm tra kết quả cụ thể.
- Redis transaction queue không tự rollback mọi side effect khi một command trong queue gặp runtime error sau các command khác.
- Redis Cluster đặt giới hạn multi-key theo hash slot.
- `EXEC` timeout sau gửi vẫn có thể là **kết quả ghi chưa rõ** tại client.

`WATCH/MULTI/EXEC` hoặc Lua không bao gồm MongoDB, Cassandra hoặc Neo4j vào một transaction chung.

## 13. CAS và trường phiên bản để tránh lost update/ABA

Ví dụ Redis Hash:

```text
HGETALL order:O-701
status   -> PENDING
version  -> 7
```

Hai client cùng đọc version 7. Một client muốn `PAID`, client còn lại muốn `CANCELLED`. Dùng `HSET status` không điều kiện thì thao tác sau có thể ghi đè thao tác trước.

Một CAS trên Hash cần:

```text
Nếu current.version == expectedVersion:
    status = newStatus
    version = expectedVersion + 1
    return APPLIED
Ngược lại:
    return CONFLICT
```

### 13.1. Ví dụ script CAS

```lua
-- KEYS[1] = order hash
-- ARGV[1] = expectedVersion dạng thập phân chuẩn
-- ARGV[2] = nextVersion do Java tính và kiểm tra overflow
-- ARGV[3] = newStatus

local current = redis.call('HGET', KEYS[1], 'version')
if not current then
    return -1
end

if current ~= ARGV[1] then
    return 0
end

redis.call(
    'HSET', KEYS[1],
    'version', ARGV[2],
    'status', ARGV[3]
)
return 1
```

Sử dụng **chuỗi version chuẩn** tránh convert sang Lua number có nguy cơ mất precision khi số rất lớn. Phải thống nhất format và bảo vệ overflow/version reset.

### 13.2. ABA problem

```text
T0 status=ACTIVE, version=7
T1 status=PAUSED, version=8
T2 status=ACTIVE, version=9
T3 Client cũ chỉ so sánh status==ACTIVE -> có thể nhầm
T3 Client cũ so sánh version==7 -> CONFLICT
```

Version đơn điệu nhận ra rằng trạng thái đã đổi rồi quay về như cũ. Nhưng nếu xóa rồi tạo lại cùng key và reset version, có thể tái xuất hiện ABA theo vòng đời. Cân nhắc generation ID/tombstone nếu nghiệp vụ phân biệt hai vòng đời.

## 14. Idempotency: một ý định phải có operation ID ổn định

CAS bảo vệ trạng thái đồng thời, **không tự giải quyết** ACK bị mất sau một lần ghi thành công.

```text
Client gửi CAS expectedVersion=7
Primary áp dụng, version thành 8
ACK bị mất
Client retry CAS expectedVersion=7
Primary trả CONFLICT
```

Conflict lần hai không chứng minh lượt đầu thất bại; **lượt đầu của chính client có thể đã thành công**.

Một command nên mang:

```json
{
  "operationId": "req-701",
  "orderId": "O-701",
  "expectedVersion": 7,
  "newStatus": "PAID"
}
```

Nếu use case cần retry an toàn, lưu kết quả **theo operationId** cùng thay đổi trạng thái trong ranh giới nguyên tử mà Redis topology hỗ trợ. Một mô hình:

```text
{order:O-701}:state        -> Hash(status, version, ...)
{order:O-701}:operations   -> Map(opId -> payloadHash, outcome, version)
```

Cả hai key có cùng hash tag để nằm trên một Redis Cluster slot khi dùng multi-key script. Workflow phải:

1. Kiểm tra operation ID đã có và payload có giống intent cũ không.
2. Nếu đã xử lý, trả **kết quả cũ**, không áp dụng lại.
3. Nếu chưa, kiểm tra version/trạng thái nghiệp vụ.
4. Ghi thay đổi và kết quả trong cùng phạm vi atomic Redis.
5. Giữ operation record đủ lâu cho retry/reconciliation window.

Cần hiểu **operation ledger cũng nằm trên Redis nên chịu chung rủi ro mất dữ liệu sau failover**. Nếu không thể mất bằng chứng một giao dịch đã ACK, có thể cần ledger bền độc lập hoặc kiến trúc khác.

### 14.1. Không giữ operation IDs vô hạn mà không dự trù memory

Retention phải xét:

- Cửa sổ HTTP/gateway/broker có thể retry.
- Thời gian xử lý `UNKNOWN`/đối soát.
- Đường restore backup/replay event.
- Khả năng idempotency marker hết hạn trước khi request cũ được gửi lại.
- Chi phí RAM/AOF/backup của ledger.

TTL cho ledger là quyết định **nghiệp vụ**, không chỉ cách tiết kiệm memory.

## 15. Lỗi và timeout: không đánh đồng UNKNOWN với FAILED

```mermaid
flowchart TD
    A["Java gửi write"] --> B{"Có kết quả đáng tin?"}
    B -->|ACK áp dụng| C["APPLIED"]
    B -->|Điều kiện không thỏa| D["CONFLICT"]
    B -->|Validate/authorization| E["REJECTED"]
    B -->|Timeout sau có thể đã gửi| F["UNKNOWN"]
    F --> G["Tra operation ledger, version, nguồn chứng cứ"]
    G --> H{"Xác minh được?"}
    H -->|Có| C
    H -->|Chưa rõ| I["Giữ UNKNOWN và đối soát"]
```

Một lệnh có thể đã commit trên primary nhưng response bị mất. Khi đó:

- Không báo “chắc chắn chưa ghi”.
- Không retry `INCR`/`DECR` hoặc reserve stock mù.
- Không tạo `operationId` mới cho cùng intent.
- Không lấy `GET` trả một giá trị giống mong đợi làm bằng chứng tuyệt đối rằng **chính request của mình** đã commit.
- Dùng sổ operation và trạng thái phiên bản được bảo vệ phù hợp.

### 15.1. Java Lettuce cần có retry owner rõ

Lettuce có reconnect/command handling ở transport layer; Spring Retry, Resilience4j hoặc gateway có thể thêm retry ở ngoài. Không để các tầng lặp toàn use case không kiểm soát.

Cấu hình cần có:

- Deadline tổng.
- Connect/command timeout hợp lý.
- Số attempts/budget và backoff với jitter.
- Giới hạn lệnh in-flight/bulkhead.
- Phân biệt lỗi OOM, lỗi quyền, conflict, không tìm thấy và kết quả chưa rõ.
- Operation ID cố định qua tất cả attempts.

**Reconnect không chứng minh command trước đó chưa chạy.**

## 16. Java/Lettuce: quản lý connection, timeout và ACK

Một adapter Java nên có lifecycle rõ: khởi tạo client một lần, quản lý connection theo phạm vi ứng dụng và ngắt kết nối khi shutdown. Không tạo client Redis mới cho mọi HTTP request.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

RedisClient redisClient = RedisClient.create(redisUri);
StatefulRedisConnection<String, String> connection =
    redisClient.connect();

try {
    RedisCommands<String, String> commands = connection.sync();
    String status = commands.get("order:O-701");
    // Xử lý theo contract nghiệp vụ.
} finally {
    connection.close();
    redisClient.shutdown();
}
```

Code minh họa lifecycle; production cần quản lý RedisClient/connection như Spring beans hoặc hạ tầng tương ứng, xác thực/TLS, giới hạn connection, command timeout, pooling khi cần và tránh blocking lệnh sync trên event loop.

### 16.1. Tạo key chỉ khi chưa có: dùng `SET NX`

```java
import io.lettuce.core.SetArgs;

String result = commands.set(
    "order:O-701",
    serializedOrder,
    SetArgs.Builder.nx()
);

if ("OK".equals(result)) {
    // Key chưa tồn tại tại thời điểm SET NX.
} else {
    // Condition NX không thỏa: cần xử lý ALREADY_EXISTS.
}
```

`NX` cung cấp điều kiện atomic trên một key, tốt hơn quy trình `EXISTS` rồi `SET` riêng vì hai client có thể xen vào giữa.

Nhưng:

- Nếu key đã từng tồn tại rồi bị eviction/expiration, `NX` có thể tạo lại đối tượng sai vòng đời.
- Nếu insert thành công mà ACK mất, retry `NX` trả không áp dụng, chưa xác minh ai tạo key.
- Cần operation ID/unique business identity và retention nếu một intent không được xử lý hai lần.
- `NX` không tự bảo đảm data đã fsync hoặc replicate.

### 16.2. ACK ở một command khác rollback của toàn workflow

```text
Java:
  SET order:O-701 PAID -> OK
  SET ledger:req-701 APPLIED -> timeout
```

Đây là hai thao tác Redis riêng; không có cam kết cả hai cùng hoàn tất, trừ khi thiết kế một script/transaction đúng phạm vi atomic. Không dùng code Java tuần tự làm bằng chứng transaction. Với nhiều key trong Redis Cluster, phải xét slot và giới hạn multi-key.

### 16.3. Response khi write không được xác minh

Một API có thể sử dụng các trạng thái do domain định nghĩa:

```java
public enum StoreOutcome {
    APPLIED,
    ALREADY_APPLIED,
    CONFLICT,
    NOT_FOUND,
    REJECTED,
    UNKNOWN
}

public record StoreWriteResult(
    StoreOutcome outcome,
    String operationId,
    Long resultingVersion
) {}
```

Nếu Redis trả OOM/permission error rõ và chưa áp dụng, map thành lỗi storage phù hợp; nếu request có thể đã đến server rồi timeout, giữ `UNKNOWN`. Không gán tất cả `RedisException` thành `NOT_FOUND`.

## 17. Redis Streams và outbox: sự kiện có thể vẫn mất cùng Redis

Redis Streams hỗ trợ lưu message, consumer groups, pending entries và ACK. Khi Redis là nguồn, có thể dùng Stream để lưu intent hoặc phát sự kiện thay đổi trạng thái, nhưng **Stream là dữ liệu Redis**.

```text
State: order:O-701 -> PAID
Event stream: Product/OrderUpdated
Consumer: cập nhật MongoDB/Neo4j/Cassandra projection
```

Rủi ro:

- Event và state có thể nằm trên các key/shard khác nhau.
- Nếu một lệnh cập nhật state commit rồi `XADD` lỗi, event có thể mất.
- Nếu consumer commit projection rồi crash trước `XACK`, message có thể được giao lại.
- Khi Redis failover, cả state và stream đều phụ thuộc persistence/replication của Redis.
- Trimming/TTL sai có thể loại event trước khi mọi consumer xử lý.

### 17.1. Atomic state + event cần đúng phạm vi

Trong một instance hoặc cùng hash slot phù hợp, có thể thiết kế Lua/Function thực hiện **thay state và ghi event Redis** trong một phạm vi thực thi nguyên tử theo Redis. Tuy nhiên, rủi ro runtime error không rollback mọi lệnh đã chạy, và độ bền của cả hai vẫn theo persistence/failover.

Nếu event chính là **bằng chứng không thể mất**, cần đánh giá liệu một ledger độc lập hoặc hệ event log có durability cao hơn có nên giữ bản gốc hay không.

### 17.2. Delivery semantics

Consumer group không mặc định đảm bảo side effect **exactly once** ở MongoDB/Cassandra/Neo4j. Nên thiết kế:

1. Message có `eventId` và `aggregateVersion` ổn định.
2. Consumer áp dụng thay đổi có điều kiện/idempotency.
3. Chỉ ACK sau khi kết quả xử lý bền vững theo contract.
4. Xử lý pending/reclaim, retry, dead-letter và replay.
5. Đo backlog, lag và trạng thái nguồn so với projection.

Không mở lại retry vô hạn khi consumer lỗi, vì có thể biến outage thành retry storm.

## 18. Multi-store: không thể lấy Redis transaction bao mọi NoSQL

Một ứng dụng Java có thể dùng:

- Redis làm nguồn của inventory reservation.
- MongoDB làm nguồn của order.
- Cassandra giữ activity history.
- Neo4j giữ recommendation graph.

Giả sử:

```text
1. Redis reserve stock -> APPLIED
2. MongoDB create order -> TIMEOUT/UNKNOWN
3. Neo4j update projection -> chưa chạy
4. Cassandra append event -> chưa chạy
```

Không có một rollback nguyên tử xuyên bốn hệ chỉ vì chúng được gọi trong cùng Java method. Có hai hướng thiết kế:

**Đổi ranh giới nguồn:** nếu đặt hàng và trừ tồn kho phải atomic ngay, lưu hai bất biến trong một kho/transaction phù hợp; Redis có thể làm cache/projection để phục vụ truy vấn nhanh.

**Workflow/saga:** nếu chấp nhận trạng thái trung gian, quản lý từng bước với operation ID, compensation, retry có giới hạn, event log bền và báo trạng thái `PENDING/COMPLETED/FAILED/UNKNOWN` minh bạch.

### 18.1. Outbox thật sự ở đâu?

Nếu Redis giữ authoritative state nhưng outbox nằm ở MongoDB, ghi Redis rồi MongoDB không tự nguyên tử. Ngược lại, MongoDB transaction không bao được Redis state. Quyết định source of truth phải xác định **điểm commit** nào quyết định nghiệp vụ và **phải có bằng chứng** về ý định sự kiện sau commit.

Một thiết kế dễ vận hành hơn trong nhiều trường hợp là ghi source + outbox trong một MongoDB transaction, sau đó cập nhật Redis như projection. Nhưng điều này thay đổi vai trò của Redis; không gọi Redis primary nếu MongoDB mới là nơi có thể phục hồi trạng thái.

## 19. Backup khác replication, persistence và archive

| Thành phần | Bảo vệ chính | Không tự giải quyết |
| --- | --- | --- |
| Replica | Một số lỗi node/hạ tầng và HA | Lệnh xóa nhầm được replicate; lag |
| AOF/RDB | Một số trường hợp restart/crash khi storage còn | Mất toàn disk/site, corruption, logic sai |
| **Backup độc lập** | Phục hồi về một mốc lịch sử khi backup hợp lệ | Ghi mới sau backup, thời gian restore |
| Event/ledger bền khác failure domain | Tái tạo những intent có chứng cứ | Đồng bộ/đối soát không tự động |
| Audit log | Giải trình ai/điều gì làm thay đổi dữ liệu | Không nhất thiết có đủ payload để restore |

Ba Redis replicas **không thay thế** backup có version và có thể khôi phục sau một thao tác `FLUSHDB` bị replicate sang tất cả node.

### 19.1. Quy trình backup tối thiểu

1. Liệt kê keyspace authoritative và state đi kèm (operation ledger, schema version, tombstone).
2. Chọn snapshot/log backup theo RPO và retention; quản lý cấu trúc AOF theo phiên bản Redis.
3. Bảo đảm tệp backup nhất quán, không copy thiếu manifest/segment AOF.
4. Mã hóa backup, quản lý key/secret, hạn chế quyền tải/xóa.
5. Giữ bản độc lập khác failure domain khi phù hợp yêu cầu.
6. Lưu metadata thời điểm, checksum, Redis version, topology và quá trình tạo.
7. Thử restore vào **môi trường cô lập**.
8. Đối chiếu operation IDs, số key, version, aggregate invariants sau restore.
9. Kiểm tra thời gian restore/replay và mở traffic thử theo playbook.
10. Lập quy trình backup aging, rotation và chống xóa nhầm/ransomware theo chính sách.

### 19.2. RPO không do backup frequency một mình quyết định

Nếu backup cách nhau 15 phút, có thể mất các ghi sau backup cuối trong kịch bản mất toàn bộ nguồn online, trừ khi có log/ledger khác để replay. Backup failure, consistency point và thời gian vận chuyển bản sao còn làm RPO thực tế khác lịch biểu.

**Không tuyên bố RPO chỉ dựa vào cron expression.** Phải diễn tập với operation đã ACK.

## 20. Restore: phục hồi dịch vụ không đủ, phải phục hồi đúng dữ liệu

Một runbook khôi phục Redis nguồn chính:

```mermaid
flowchart TD
    I["Phát hiện lỗi"] --> S["Cô lập nguồn sai và ngăn ghi trùng"]
    S --> A["Đánh giá replica, disk, AOF/RDB, backup"]
    A --> C{"Còn nguồn phục hồi hợp lệ mới hơn?"}
    C -->|Có| F["Failover/restore từ bản phù hợp"]
    C -->|Không| B["Restore backup nhất quán"]
    F --> V["Đối chiếu operation ID/version/invariant"]
    B --> R["Replay ledger, event và tombstone"]
    R --> V
    V --> O["Mở lưu lượng ghi có kiểm soát"]
    O --> M["Theo dõi RPO/RTO thực và backlog"]
```

Cần xác định:

- Ai có quyền quyết định failover, chọn bản restore và mở lại writes?
- Có nguy cơ hai nguồn đều chấp nhận ghi trong split-brain window không?
- Những request nào đã ACK, request nào UNKNOWN?
- Một replica có dữ liệu mới hơn backup có đáng tin không?
- Có cần áp lại các delete/tombstone sau snapshot?
- Cách chuyển Redis client Java đến primary mới và giới hạn retry khi mất kết nối?
- Khi nào có thể thông báo hệ đã phục hồi đúng trạng thái nghiệp vụ?

### 20.1. Snapshot cũ có thể làm dữ liệu đã xóa xuất hiện lại

Một tài khoản được xóa lúc 10:00; snapshot 09:30 được restore lúc 11:00. Bản cũ có thể chứa dữ liệu đã bị xóa.

Với dữ liệu nhạy cảm, phải có sổ xóa/tombstone và chính sách replay/đối soát tương ứng. TTL hoặc `DEL` online không tự xóa tất cả bản backup; cũng không ngăn backup cũ hồi sinh dữ liệu sau restore.

### 20.2. Không kiểm thử bằng cách ghi đè production

Diễn tập restore nên chạy trên môi trường cô lập, không đánh tráo primary đang phục vụ. Ghi lại checksum, số lượng key, dữ liệu mẫu, operation IDs, version, business invariants, thời gian từng bước và khả năng đọc các file persistence.

## 21. Security: Redis nguồn chính cần bảo vệ như database nghiệp vụ

Khi Redis chứa dữ liệu không tái tạo, một tài khoản bị lộ hoặc thao tác admin sai có thể gây mất dữ liệu nghiệp vụ, không chỉ mất cache.

| Lớp bảo vệ | Biện pháp cần có |
| --- | --- |
| Mạng | Private network, firewall, segmentation, không mở Redis trực tiếp ra Internet |
| Transport | TLS giữa app/Redis và những liên kết được yêu cầu theo deployment |
| Danh tính | Redis ACL users theo ứng dụng, riêng admin/monitor/backup |
| Ủy quyền | Key patterns và command categories theo nguyên tắc least privilege |
| Secret | Secret manager, rotation, không log password/URI nhạy cảm |
| Dữ liệu | Giới hạn PII, mã hóa backup, retention và deletion workflow |
| Vận hành | Audit admin, change approval, cảnh báo lệnh nguy hiểm |
| Ứng dụng | Validate key/tenant namespace, payload/schema/version, không mass assignment |

### 21.1. Không cho business worker quyền xóa toàn Redis

Ứng dụng thường không cần các lệnh quản trị như `FLUSHALL`, `FLUSHDB`, `CONFIG` hoặc khả năng tùy ý sửa toàn bộ namespace. Dùng ACL phù hợp với phiên bản/configuration để giới hạn command và key pattern.

Một key prefix `tenant:A:*` **không tự là security boundary** nếu tất cả user đều có quyền mọi key. Phân quyền tenant phải được kiểm soát ở ứng dụng và hạ tầng tương ứng.

### 21.2. TLS và persistence của secret

Cấu hình TLS không làm dữ liệu trong RDB/AOF/backup tự được mã hóa. Phải kiểm soát riêng storage encryption, key management, file permission, backup access và thời hạn lưu.

Không đưa token, password, key dữ liệu cá nhân vào log/metrics cardinality cao khi ghi trace thất bại.

## 22. Observability: giám sát durability thay vì chỉ latency

Một Redis primary có thể trả `PING` thành công trong lúc AOF write lỗi hoặc replica lag rất xa. Healthcheck mạng **không chứng minh dữ liệu nguồn đang được bảo vệ**.

### 22.1. Các nhóm metric

| Nhóm | Tín hiệu cần quan sát | Ý nghĩa |
| --- | --- | --- |
| Persistence | RDB save status, AOF write/rewrite status, delayed fsync, disk errors | Khả năng khôi phục sau crash |
| Memory | `used_memory`, RSS, fragmentation, `maxmemory`, peak growth | Nguy cơ OOM/eviction |
| Eviction/expiration | `evicted_keys`, `expired_keys`, key TTL | Key biến mất sớm hoặc đúng policy |
| Replication | Role, link status, offset/lag, replica sync | Có nguy cơ failover sang dữ liệu cũ không |
| Availability | Connection errors, failover time, retry rate | Tác động đến ứng dụng |
| Latency | P95/P99 command, event loop, slowlog, fsync/rewrite pauses | Đạt SLO hay không |
| Correctness | Unknown writes, version gaps, duplicate operation IDs, conflicts | Bảo toàn bất biến nghiệp vụ |
| Backup | Tuổi bản gần nhất, checksum, restore drill thành công | Có thể phục hồi khi mất cluster |
| Security | ACL failures, lệnh admin, config drift | Có nguy cơ sửa/xóa trái phép |

Lệnh chẩn đoán:

```redis
INFO persistence
INFO memory
INFO replication
INFO stats
```

Tên field và khả năng giám sát có thể khác theo phiên bản Redis/managed service. Xây dashboard theo **phiên bản triển khai thực**, không chỉ copy tên metric từ bài viết.

### 22.2. Eviction ở nguồn nên được cảnh báo

Nếu cam kết dữ liệu authoritative không được mất do memory pressure, việc `evicted_keys` tăng trên instance đó có thể là tín hiệu vi phạm policy. Tuy nhiên chỉ số tổng không chứng minh key nào bị evict; cần cô lập workload để có diễn giải rõ ràng.

### 22.3. Không dùng operation ID làm metric label

Operation IDs, key IDs, user IDs có cardinality lớn. Đưa vào trace/log an toàn có retention phù hợp; metric tổng hợp dùng loại thao tác, namespace, error category, shard và retry owner.

## 23. Capacity và hành vi khi không còn chỗ ghi

Giả sử có 4 triệu bản ghi, mỗi bản ghi trung bình 1.5 KiB tổng footprint key/value/metadata theo đo đạc:

\[
4{,}000{,}000 \times 1.5\ \text{KiB} \approx 5.72\ \text{GiB}
\]

Đây chỉ là **mô hình đơn giản**, chưa bao gồm fragmentation, buffers, fork/COW peak và tăng trưởng theo thời gian. Không lấy con số này rồi đặt `maxmemory=6gb` cho máy chỉ có 6 GiB RAM.

### 23.1. Các tình huống cần mô phỏng

- Đỉnh traffic và một hot key/slot.
- Full synchronization khi một replica mới tham gia.
- RDB snapshot/AOF rewrite dưới tải ghi lớn.
- Disk I/O chậm hoặc gần đầy.
- Client giữ nhiều pipeline/queued commands.
- Sai policy khiến `noeviction` chuyển thành `allkeys-lru`.
- Ghi không thành công do OOM và retry dồn dập.

### 23.2. Backpressure còn quan trọng hơn tăng retry

Nếu Redis không còn memory, retry ngay 100 lần không tạo thêm RAM. Cần giới hạn số lệnh, thời gian chờ, trả lỗi capacity có ý nghĩa, mở rộng theo kế hoạch và không báo thành công khi write đã bị từ chối.

Một hệ không chịu nổi việc từ chối ghi nên được thiết kế có queue/ledger bền hoặc đường ghi thay thế có bảo đảm, **không chọn eviction dữ liệu nguồn để giữ response 200**.

## 24. Schema và serialization là một phần của bảo vệ dữ liệu

Redis cho phép String, Hash, List, Set, Sorted Set, Stream và nhiều kiểu thao tác. Nhưng Redis không tự biết business field `amountMinor` có đơn vị nào hoặc `version` là token concurrency.

Ví dụ lưu một aggregate:

```text
Key: {order:O-701}:state
Redis Hash:
  schemaVersion  -> 2
  version        -> 8
  status         -> PAID
  amountMinor    -> 199500
  currency       -> VND
  updatedAtMs    -> 1795944600000
```

Các quy tắc:

- `schemaVersion` dùng cho migration, **khác** version CAS của aggregate.
- `version` cần đơn điệu và không reset bừa khi xóa/tái tạo.
- `amountMinor` có currency/scale rõ; không dùng double cho số tiền tài chính nếu đòi chính xác.
- `updatedAtMs` có đơn vị rõ, nhưng không thay commit order/version.
- Key có namespace và generation ID nếu cần chống ABA khi ID được tái sử dụng.

### 24.1. Migration sau restore có thể phức tạp

Sau restore snapshot cũ, app có thể thấy schemaVersion cũ hơn code mới. Cần:

1. Đọc đúng phiên bản.
2. Chạy converter/migration có thể kiểm thử.
3. Không mặc định field thiếu là 0/null nếu sai nghiệp vụ.
4. Giữ version/operation ID để chống ghi lùi từ sự kiện cũ.
5. Kiểm tra tính tương thích Redis server, client Lettuce và backup format trước upgrade.

Không đưa data migration vào một lần restart mà không có rollback/recovery plan.

## 25. Ma trận kiểm thử bắt buộc trên topology thật

| Test | Kết quả phải ghi nhận |
| --- | --- |
| Process Redis chết ngay sau ACK | Operation ID nào còn sau restart |
| Host/power mất trước AOF fsync | RPO thực theo chính sách persistence |
| Primary chết trước replica bắt kịp | Replica mới có giữ ghi đã ACK không |
| Replica mất link khi client ghi | Guardrail và API error hoạt động thế nào |
| `WAIT` timeout hoặc trả dưới ngưỡng | App có giữ UNKNOWN/đối soát không |
| Disk đầy làm AOF write failure | Alert, hành vi ghi và runbook |
| RDB/AOF rewrite dưới tải | Memory, latency, disk headroom |
| `noeviction` + maxmemory | Write bị từ chối rõ, không báo success |
| `allkeys-lru` bật sai | Key nguồn có bị evict không |
| Key có TTL bị `SET` cập nhật | Deadline có bị xóa/reset không |
| Hai client cùng CAS | Không cùng thắng một version |
| `INCR` timeout sau commit | Không double-apply khi retry cùng intent |
| Lua script lỗi sau một phần write | Đã hiểu giới hạn rollback và code validation |
| Multi-key khác slot trong Cluster | Không giả định atomic cross-slot |
| Transaction `EXEC` mất ACK | Có cách phân loại kết quả UNKNOWN |
| Restore snapshot cũ | Replay/delete/tombstone và schema được đối soát |
| Key nguồn bị admin xóa nhầm | Có backup độc lập phục hồi được |
| Lệnh bị ACL chặn | User ứng dụng không có quyền quản trị |
| Spring/Lettuce/gateway retry cùng lúc | Số attempts có bị nhân quá budget |
| Nâng cấp Redis hoặc Java driver | Khả năng restore và compatibility không regress |

### 25.1. Test ghi đã commit nhưng response mất

```text
1. Client gửi operationId=req-701
2. Redis áp dụng thay đổi
3. Mất ACK do fault injection
4. Client nhận timeout
5. Client tra operation ledger hoặc retry với cùng ID
6. Hệ không tạo tác dụng nghiệp vụ thứ hai
```

Chỉ test `GET/SET` thành công ở môi trường bình thường không chứng minh được điều này. Nếu state/ledger cùng Redis có thể mất sau failover, test còn phải chứng minh hậu quả trong failure model đã cam kết.

### 25.2. Test phải đo RPO/RTO thật

Trong mỗi kịch bản:

- Số/tuổi operation đã ACK bị mất.
- Thời gian failover hoặc restore.
- Số request bị timeout, UNKNOWN hoặc ghi trùng.
- Mức lệch giữa primary, replica, backup và projection.
- Khả năng giữ business invariants sau phục hồi.

Một dashboard “Redis up” không thay thế kết quả đối chiếu.

## 26. Khi nào Redis phù hợp làm nguồn chính?

| Câu hỏi go/no-go | GO nếu… | Không đạt thì… |
| --- | --- | --- |
| Dữ liệu được phép mất? | Business chấp nhận RPO cụ thể | Chọn nguồn có durability mạnh hơn |
| Persistence? | AOF/RDB và storage được kiểm chứng | Chưa go-live |
| Failover? | Đã kiểm thử ACK/data loss trong failure model | Đổi topology hoặc source |
| Eviction? | Key nguồn không bị loại vì cache policy | Tách workload/đổi policy |
| Capacity? | Có headroom, backpressure và forecast | Tăng tài nguyên/đổi mô hình |
| Invariant? | Atomic command/CAS phù hợp ranh giới | Chọn transaction store |
| Retry? | Operation ID và reconciliation hoạt động | Không auto-retry mutation |
| Multi-key? | Các key atomic cùng slot hoặc có workflow | Đổi data model |
| Backup? | Backup độc lập + restore drill thành công | Không go-live |
| Security? | ACL/TLS/network/audit và secret hygiene | Chặn triển khai |
| Vận hành? | Có on-call, cảnh báo, runbook, RPO/RTO report | Chưa đủ năng lực nguồn chính |
| Compliance? | TTL/deletion/backup/restore được quản lý | Bổ sung kiểm soát |

### 26.1. Ba mức quyết định

**GO:** hợp đồng nghiệp vụ chấp nhận giới hạn Redis đã được đo, mọi control và restore được kiểm chứng.

**GO WITH GUARDRAILS:** Redis authoritative chỉ cho keyspace có tác động hạn chế, cùng backup/ledger/retention và các biện pháp giảm mất dữ liệu cụ thể.

**NO-GO:** không được mất bất kỳ giao dịch đã xác nhận nào nhưng deployment không chứng minh được; cần transaction nguyên tử nhiều shard/hệ; key nguồn bị eviction; thiếu backup/restore/incident ownership.

### 26.2. Có thể chuyển Redis từ primary thành projection

Nếu MongoDB hoặc một ledger khác có bảo đảm phù hợp làm nguồn, Redis có thể dùng cho low-latency projection/cache. Điều này đơn giản hóa rủi ro mất Redis, nhưng làm phát sinh vấn đề đồng bộ cache/event và lag cần quản lý.

Đừng vì Redis nhanh mà buộc nó sở hữu một bất biến cần durability/transaction nằm ngoài phạm vi công nghệ đã triển khai.

## 27. Đối chiếu Redis với MongoDB, Cassandra, Neo4j

| Yêu cầu | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Key/value latency thấp | Mạnh | Có thể dùng nhưng khác profile | Theo partition model | Không là mục tiêu chính |
| Document phong phú và transaction nhiều document | Cần tự mô hình hóa, giới hạn slot | Hỗ trợ theo topology | CQL/data model khác | Không chuyên document |
| Ghi phân tán dung lượng lớn | Giới hạn RAM/shard | Có sharding | Có wide-column model | Có mô hình graph |
| Traversal quan hệ sâu | Không là ưu thế lõi | Khác mô hình | Khác mô hình | Phù hợp graph |
| Durability/consistency | AOF/RDB/replication với đánh đổi | Concern/transaction theo cấu hình | Consistency levels/repair | ACID transaction/bookmarks theo cấu hình |

Không có bảng nào thay thế **tài liệu phiên bản và thử nghiệm trên topology cụ thể**. Lựa chọn kho nguồn phụ thuộc giao dịch, dữ liệu, SLA và năng lực vận hành chứ không chỉ throughput.

### 27.1. Một mô hình thay thế thường dễ kiểm toán hơn

```mermaid
flowchart LR
    API["Java service"] --> DB[("MongoDB / transactional ledger")]
    DB --> OUT["Transactional outbox"]
    OUT --> REDIS[("Redis low-latency projection")]
    OUT --> CASS[("Cassandra activity")]
    OUT --> NEO[("Neo4j graph projection")]
```

Ở mô hình này Redis có thể mất toàn bộ và được dựng lại từ nguồn, nhưng phải thiết kế outbox/replay, version/idempotency và freshness SLO. Nếu Redis tiếp tục là nguồn, hãy ghi nhận rõ nơi giữ **chứng cứ khôi phục** sau khi Redis biến mất.

## 28. Bài tập tình huống

### Bài tập A: `SET` OK nhưng mất đơn hàng sau failover

Redis primary xác nhận `order:O-701 = PAID`; replica mới sau failover vẫn là `PENDING`.

**Câu hỏi:** vì sao HA không đồng nghĩa durability? Cần thay đổi gì nếu không được mất một order đã ACK?

**Gợi ý:** async replication có thể lag. Cần RPO=0 theo phạm vi xác định và chứng minh được bằng failure tests, chọn nguồn/ledger phù hợp, idempotent reconciliation. Thêm replica đơn thuần không chứng minh safety.

### Bài tập B: bật `allkeys-lru` để tránh OOM

Một cluster chứa giỏ hàng là nguồn duy nhất và đang gần đầy RAM. Operator đề nghị `allkeys-lru`.

**Câu hỏi:** điều gì có thể xảy ra trước thời điểm TTL hết? Có giải pháp nào giữ đúng hợp đồng hơn?

**Gợi ý:** key giỏ hàng có thể bị eviction sớm; nếu không tái tạo được thì mất dữ liệu. Tách workload, `noeviction` có backpressure, capacity plan và source phù hợp hơn.

### Bài tập C: RDB + AOF có đồng nghĩa RPO 0?

Một đội bật `appendonly yes`, `appendfsync everysec` và RDB định kỳ, sau đó hứa không bao giờ mất một ACK.

**Yêu cầu:** nêu ba failure modes và bài test chứng minh.

**Gợi ý:** crash trước fsync, mất disk/site, failover sang replica chậm, operator xóa nhầm. Cần crash/failover drills và backup/restore tests, không chỉ kiểm tra config.

### Bài tập D: `WAIT 1 1000` trả 0

Client dùng cùng connection gửi `SET` rồi `WAIT`. Kết quả là 0.

**Câu hỏi:** `SET` có bị rollback không? Hợp đồng API nên nói thế nào?

**Gợi ý:** kết quả không đạt acknowledgment replica đã yêu cầu, nhưng write có thể đã áp dụng primary. Không báo chắc chắn “chưa ghi”; đối soát hoặc trả tình trạng chưa xác minh phù hợp.

### Bài tập E: retry counter sau mất ACK

Một intent tăng số lượng booking bằng `INCR` bị timeout sau khi gửi và Spring retry lần nữa.

**Câu hỏi:** vì sao có thể tăng hai lần? Thiết kế idempotency.

**Gợi ý:** dùng operation ID cố định và kết quả lưu nguyên tử với mutation (hoặc ledger bền thích hợp), tra lại trạng thái của cùng intent; không tạo ID mới cho retry.

### Bài tập F: đổi order và stock trên hai slot

Order ở `order:O-701`, inventory ở `inventory:P-101` trên hai hash slot khác nhau.

**Câu hỏi:** Lua có thể đảm bảo atomic multi-key xuyên slot không? Nếu không, làm gì?

**Gợi ý:** không mặc định; thiết kế aggregate cùng slot khi phù hợp hoặc đổi ranh giới transaction/workflow, cân nhắc hot shard và nguồn bền có transaction thực sự.

### Bài tập G: backup khiến account đã xóa xuất hiện lại

Người dùng xóa account lúc 10:00; ứng dụng restore snapshot 09:30 lúc 11:00.

**Câu hỏi:** có vi phạm retention/privacy không và cách phòng ngừa?

**Gợi ý:** backup cũ có thể hồi sinh dữ liệu; cần tombstone/deletion ledger, replay và audit across restore, không chỉ gọi `DEL` ở trạng thái online.

### Bài tập H: Redis xanh nhưng persistence đỏ

Dashboard `PING`/latency đều tốt, nhưng AOF rewrite thất bại do disk full.

**Câu hỏi:** ứng dụng có thể tiếp tục nhận ghi nguồn như không có gì xảy ra không?

**Gợi ý:** durability contract đã suy giảm. Phải có alert, policy chặn/giới hạn ghi hoặc chuyển traffic theo runbook, sửa storage rồi diễn tập kiểm chứng, không đồng nhất Redis up với an toàn dữ liệu.

## 29. Checklist phê duyệt Redis authoritative store

1. **Keyspace ownership:** khóa nào là nguồn, khóa nào chỉ cache/projection?
2. **Rebuild:** Nếu mất toàn Redis, có thể tái tạo từ đâu?
3. **RPO/RTO:** Các mục tiêu nào đã được business chấp nhận và đo trong drill?
4. **ACK:** `OK` từ lệnh nào cam kết mức persistence/replication gì?
5. **Persistence:** RDB/AOF/fsync nào đã bật, có alert lỗi và test phục hồi?
6. **Disk/memory:** Có headroom cho AOF rewrite, RDB fork, COW, buffers, growth?
7. **Replication:** Đã đo lag/offset, mất ghi sau failover và nguy cơ split-brain?
8. **Guardrails:** Có hiểu `WAIT`/`WAITAOF`/`min-replicas-to-write` đúng ngữ nghĩa?
9. **Sharding:** Multi-key script/transaction có đúng slot và data model không?
10. **Eviction:** Có chính sách ngăn key nguồn mất do memory pressure không?
11. **OOM:** Write bị từ chối có trả lỗi rõ và backpressure?
12. **TTL:** Có key nguồn hết hạn trái ý định hoặc `SET` reset TTL không?
13. **Concurrency:** Có atomic operation/CAS và version phù hợp không?
14. **Idempotency:** Timeout sau commit có operation ID và cách tra kết quả?
15. **Multi-store:** Có một điểm commit nguồn rõ và workflow/outbox khi cần?
16. **Backup:** Bản sao độc lập, checksum, encryption và restore drill có thật?
17. **Restore:** Có replay deletion/tombstone và schema migration sau snapshot cũ?
18. **Security:** ACL, TLS, segmentation, secret rotation và admin audit?
19. **Monitoring:** Persistence, eviction, lag, memory, unknown write, backup age?
20. **Capacity:** Có benchmark với persistence/replication thật và lỗi dưới tải?
21. **Test:** Có crash, failover, disk full, network timeout sau commit, cross-slot?
22. **Owner:** Có runbook, on-call, SLO và quyết định go/no-go được ghi lại?

## 30. Ghi nhớ

- **Redis làm nguồn chính khác Redis làm cache.** Khi key không thể tái tạo, durability, backup và phục hồi là một phần của hợp đồng nghiệp vụ.
- **Một ACK từ `SET` không tự chứng minh dữ liệu đã ở disk hoặc replica được promote.** Cần kiểm chứng mức acknowledgment, persistence và failover.
- **RDB, AOF, replication và backup là các lớp khác nhau.** Mỗi lớp bảo vệ những failure modes khác nhau và có giới hạn.
- **`appendfsync everysec` là đánh đổi**, không có lời hứa mất tối đa đúng một giây cho mọi tình huống; `always` cũng không loại mọi rủi ro mất dữ liệu.
- **Redis replication phổ biến là bất đồng bộ.** Sentinel/Cluster failover có thể làm mất write được primary ACK.
- **`WAIT` đo replication acknowledgment; `WAITAOF` khi hỗ trợ liên quan AOF sync**, không biến Redis thành transaction consensus hoặc thay backup.
- **`noeviction` phù hợp hơn khi key không được phép mất sớm**, nhưng sẽ có tình huống từ chối ghi/OOM; TTL và `DEL` vẫn có thể xóa key.
- **Lua, atomic command và `WATCH/MULTI/EXEC` bảo vệ thao tác trong phạm vi hỗ trợ**, không tự là transaction xuyên slot hay xuyên MongoDB/Cassandra/Neo4j.
- **Timeout có thể xảy ra sau khi write được áp dụng.** Idempotency key, operation ledger, version và đối soát cần được thiết kế trước khi retry tự động.
- **Backup phải được restore thử và có bằng chứng.** Snapshot cũ có thể làm sống lại dữ liệu đã xóa hoặc bỏ mất write đã ACK.
- **Quyết định Redis authoritative phải có go/no-go rõ**, dựa trên RPO/RTO, security, capacity, failure injection, recovery drills và tính đúng đắn nghiệp vụ, không chỉ trên độ trễ thấp.
