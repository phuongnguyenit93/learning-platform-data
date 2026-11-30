# Chi phí ghi do chỉ mục, nhân bản và cơ chế bảo đảm độ bền

## 1. Một lệnh ghi NoSQL thực sự phải làm những gì?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách truy cập mô hình document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời lựa chọn chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Chương **Hiệu năng** đặt một câu hỏi quan trọng: **vì sao cùng một payload và cùng số lệnh ghi nhưng độ trễ, throughput, dung lượng đĩa và khả năng chịu lỗi lại khác xa nhau?**

Một phương thức Java có vẻ đơn giản:

~~~java
repository.save(order);
~~~

Phía dưới, engine có thể phải:

1. Kiểm tra quyền và điều kiện ghi.
2. Xác định document/row/key/node hoặc partition đích.
3. Ghi thay đổi vào cấu trúc dữ liệu chính.
4. Cập nhật một hay nhiều chỉ mục.
5. Ghi write-ahead log, journal, commit log hoặc transaction log.
6. Tạo/đồng bộ bản sao theo topology và consistency/write concern.
7. Chờ xác nhận từ ổ đĩa, replica hoặc consensus protocol tùy chính sách.
8. Phát change events, duy trì cache/projection hoặc materialized views.
9. Làm công việc nền về sau như compaction, segment merge, checkpoint, garbage collection và snapshot.

Không phải mọi backend thực hiện đủ chín bước, không phải mọi bước xảy ra đồng bộ trước ACK, và tên gọi/đường đi thay đổi theo engine. Do đó không thể coi <code>save()</code> trả về thành công là “tất cả dữ liệu đã bền trên mọi bản sao và đã xuất hiện trong mọi truy vấn”.

### 1.1. Mục tiêu bài học

Sau bài, người học có thể:

- Phân biệt **write latency**, **write throughput**, **write amplification**, **storage amplification** và **replication lag**.
- Xác định chi phí thêm một index, một replica hoặc một mức durability mạnh hơn.
- So sánh write paths đặc trưng của MongoDB, Cassandra, Redis, Neo4j, DynamoDB và các kho chuyên dụng.
- Tách commit/acknowledgment, visibility, durability, replication và failover behavior.
- Giải thích vì sao batch size, concurrency, payload size, partition/index design ảnh hưởng p95/p99.
- Chọn write concern/consistency theo **RPO, RTO và bất biến nghiệp vụ**, không chỉ vì benchmark ghi nhanh.
- Dựng benchmark A/B công bằng, đo tác động từng thay đổi có baseline và kiểm soát điều kiện.
- Thiết kế Java application biết xử lý timeout sau commit, retry idempotent và các lỗi ghi một phần.
- Phát hiện tác dụng phụ: index hot spots, secondary-index lag, compaction debt, disk saturation và backpressure.
- Lập capacity budget, checklist vận hành và bài kiểm thử có thể tái lập.

### 1.2. Ví dụ xuyên suốt

Một Order Service ghi đơn hàng:

~~~json
{
  "tenantId": "tenant-a",
  "orderId": "order-7001",
  "customerId": "customer-42",
  "createdAt": "2026-11-29T08:00:00Z",
  "status": "NEW",
  "totalCents": 125000,
  "version": 1
}
~~~

Ứng dụng cần: tra theo <code>tenantId + orderId</code>, liệt kê theo khách và thời gian, xử lý cập nhật trạng thái, và chống duplicate <code>orderId</code>. Nếu thêm nhiều indexes để mọi truy vấn đều nhanh, một lệnh insert/update có thể phải duy trì nhiều cấu trúc phụ. Nếu yêu cầu xác nhận bền ở đa số replica, ACK latency có thể tăng nhưng rủi ro mất dữ liệu do lỗi một node giảm theo semantics được cấu hình. Không có một lựa chọn tối ưu cho mọi loại đơn hàng và mọi khối lượng tải.

## 2. Năm khái niệm không được trộn lẫn

| Khái niệm | Câu hỏi | Đơn vị/quan sát |
|---|---|---|
| Write latency | Một thao tác mất bao lâu từ caller đến kết quả? | p50/p95/p99 milliseconds |
| Write throughput | Có thể hoàn tất bao nhiêu thao tác mỗi giây? | logical writes/s, operations/s |
| Write amplification | Một đơn vị dữ liệu logic làm phát sinh bao nhiêu I/O/bytes được ghi? | physical bytes / logical bytes |
| Storage amplification | Để giữ một đơn vị dữ liệu logic cần bao nhiêu storage? | total stored bytes / logical live bytes |
| Replication lag | Bản sao theo sau nguồn bao lâu/bao nhiêu operations? | time lag, queued bytes/ops |

**Write amplification** thường gồm log, index writes, compaction/rewrites và replica writes theo cách đo đã chọn. Cần ghi rõ **tầng đo**: bytes ghi của một node, của cả cluster, logical stored bytes hay network bytes. Nếu chọn mẫu số không nhất quán sẽ so sánh sai giữa engines.

### 2.1. Một mô hình chi phí định tính

Với một logical mutation, tổng chi phí cluster có thể biểu diễn khái niệm:

\[
C_{\mathrm{write}} \approx C_{\mathrm{validation}} + C_{\mathrm{base}} +
C_{\mathrm{indexes}} + C_{\mathrm{log}} + C_{\mathrm{replication}} +
C_{\mathrm{coordination}} + C_{\mathrm{background}}
\]

Các hạng mục **có thể chồng lấn ở implementation**: cập nhật index cũng có thể được log/replicate, background compaction có thể rewrite chính các index/data. Đây là mô hình để đặt câu hỏi, **không** phải công thức cộng bytes chính xác của một engine.

Một mô hình accounting khác tách lớp dễ hơn:

~~~text
Logical mutation payload
  -> local foreground CPU + memory + bytes
  -> local durable logging/checkpoint path
  -> replication/network + remote replicas doing their own writes
  -> deferred compaction/merge/reindex work
~~~

Không nhân toàn bộ mọi thành phần với replication factor một cách máy móc: protocol, quorum/leader, chỉ mục phụ, materialized views và storage engine của các replicas có thể khác nhau.

### 2.2. Ví dụ nhân chi phí nhưng không coi là benchmark

Giả sử một record 2 KiB, ba indexes và replication factor 3. Không thể suy “2 KiB × (1+3) × 3 = 24 KiB physical writes” vì:

- Index entry không nhất thiết có kích thước 2 KiB.
- WAL/journal có encoding khác record.
- Update có thể sửa nhiều hoặc ít index keys.
- Compression, page cache và compaction tạo write amplification khác.
- Một replica có thể ghi lại dữ liệu bằng cách riêng.
- Commit logs có thể group/batch fsync.
- Index của một engine có thể asynchronous/deferred.
- Replicas hoặc secondary indexes có thể do service tính phí với quy tắc riêng.

**Bài học:** dùng công thức để xác định biến cần đo, không bịa hệ số vật lý từ số indexes và replicas.

## 3. Đường đi của một write theo thời gian

Một timeline khái niệm cho hệ leader/primary và followers:

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant P as Primary/Leader
    participant L as Local storage/log
    participant R1 as Replica 1
    participant R2 as Replica 2
    J->>P: write(order-7001)
    P->>L: append log / update state
    P->>R1: replicate
    P->>R2: replicate
    R1-->>P: replica acknowledgment
    L-->>P: local persistence signal
    P-->>J: ACK at configured threshold
    Note over P,R2: Remaining replication/index visibility may continue
~~~

Sơ đồ là mô hình trừu tượng, **không phải mô tả bắt buộc cho Cassandra, Redis hay Neo4j**. Cassandra là hệ leaderless cho dữ liệu thường (coordinator gửi tới replicas), MongoDB replica set có primary, Neo4j cluster/consensus có mô hình riêng, Redis replication thường bất đồng bộ, còn DynamoDB là dịch vụ quản lý với guarantees do API cung cấp.

### 3.1. Ba thời điểm dễ nhầm

- <code>t_sent</code>: Java đã gửi lệnh.
- <code>t_ack</code>: backend đáp ứng điều kiện acknowledgment đang cấu hình và trả response.
- <code>t_visible_elsewhere</code>: một replica/index/search projection khác đã cho kết quả tương ứng.

Thông thường **không** thể suy <code>t_ack == t_visible_elsewhere</code>. Durable log sync cũng có thể có thời điểm riêng. Khi read API sử dụng replica lagged hay index eventual, caller có thể thấy dữ liệu cũ dù write đã ACK thành công.

### 3.2. Timeout sau khi gửi không đồng nghĩa rollback

~~~text
Java sends write
  -> DB commits (hoặc một phần replicas áp)
  -> ACK lost on network
  -> Java receives timeout
~~~

Application **không biết chắc** commit đã diễn ra hay chưa. Retry bằng ID mới có thể tạo duplicate Order; retry counter increment có thể cộng hai lần. Cần stable idempotency key, conditional write hoặc readback theo consistency phù hợp. Đây là một trade-off correctness độc lập với mục tiêu throughput.

## 4. Chi phí chỉ mục: một lần cập nhật dữ liệu có thể là nhiều cập nhật cấu trúc

Một index giúp đọc nhanh nhưng thường làm ghi tốn thêm CPU, storage I/O, bộ nhớ và đôi khi coordination. Mỗi insert/delete của record có thể làm thay đổi nhiều index entries; update chỉ tác động đến index chứa những field/key liên quan, nhưng cũng có thể ảnh hưởng identity/location hoặc engine-specific structures.

~~~text
Order insert
   |
   +-> primary key / document identity
   +-> index (tenantId, customerId, createdAt)
   +-> index (tenantId, status, createdAt)
   +-> unique index (tenantId, orderId)
   +-> transaction log / durable log
~~~

Index duy nhất còn yêu cầu kiểm tra/ràng buộc uniqueness ở mức engine, có thể tạo contention/hot key nếu nhiều writers cùng giá trị hoặc cùng vùng index.

### 4.1. Primary key và secondary index

- **Primary key/index:** thường thiết yếu để định danh/truy cập record; chi phí không dễ xóa nếu vẫn cần correctness.
- **Secondary index:** tăng access paths nhưng có chi phí duy trì khi ghi.
- **Unique index/constraint:** giúp bảo vệ invariant; loại bỏ để tăng write TPS có thể làm mất correctness.
- **Composite index:** giúp một nhóm query filters/sort nếu đúng thứ tự key, nhưng update field liên quan tăng maintenance.
- **TTL/expiration index:** có background expiration/deletion cost; không chỉ thêm một index entry miễn phí.
- **Multikey/array index:** một document/row có thể tạo nhiều index entries theo cardinality của array.
- **Text/full-text/inverted index:** cần tokenization/analysis và segment/index maintenance khác B-tree truyền thống.

### 4.2. Chỉ mục có “giá” theo workload, không chỉ số lượng

Một index trên field hiếm đổi có thể ít tốn chi phí update hơn index trên <code>status</code> đổi liên tục. Một unique index hỗ trợ idempotency có thể đáng giá hơn nhiều so với throughput đạt được nếu xóa nó. Cần đặt câu hỏi:

1. Query nào cần index này và tần suất/p99 ra sao?
2. Có index nào trùng leading fields hoặc ít được dùng không?
3. Field nào thay đổi trong mỗi write?
4. Một record có bao nhiêu index entries? Có array fan-out không?
5. Index có hot spot vì key tăng tuần tự hoặc distribution lệch không?
6. Index chiếm bao nhiêu RAM/disk?
7. Phải chấp nhận bao nhiêu write overhead để giữ correctness?
8. Nếu bỏ index thì read amplification/scan và storage costs tăng bao nhiêu?

### 4.3. Chi phí tạo index khi dữ liệu đã lớn

Bên cạnh **steady-state index maintenance**, lúc build/rebuild một index mới có thể có:

- Full scan hoặc index build work.
- CPU để tính keys, sắp xếp/merge.
- Temporary storage/memory.
- Tăng I/O cạnh tranh với online writes.
- Các giai đoạn blocking/locking/visibility thay đổi theo engine/version.
- Backfill và replication lag nếu rollout không có kế hoạch.

Không lấy throughput ổn định trước index build để suy cluster đủ capacity trong giờ rebuild. Hãy quan sát index build progress, latency, disk headroom và failover risk.

## 5. B-tree, LSM, inverted index và graph index có đường ghi khác nhau

### 5.1. B-tree/B+tree và biến thể

Một index kiểu cây thường cần duy trì cấu trúc có thứ tự. Update có thể dẫn đến page modification, write-ahead logging, page split và cache churn tùy storage engine. **Ngẫu nhiên hay tăng tuần tự** của key ảnh hưởng locality và contention, nhưng không có kết luận chung “UUID nhanh hơn sequence” cho mọi backend.

### 5.2. LSM-tree

Nhiều hệ wide-column/LSM nhận writes vào memtable và log, sau đó flush SSTables và compact các files nền. Lợi thế là ghi tuần tự/amortized có thể rất nhanh; đổi lại:

- Compaction rewrite dữ liệu theo thời gian.
- Tombstones/deletions cần xử lý qua compaction.
- Read amplification có thể tăng nếu quá nhiều SSTables.
- Disk space tạm và I/O background cần headroom.
- Ghi nhanh trong vài phút chưa chứng minh bền vững khi compaction debt tích lũy.

### 5.3. Inverted/search index

Search indexing có thể phân tích text, ghi segment và merge segments. Một refresh giúp query thấy document sớm hơn nhưng có thể tăng overhead nếu làm quá dày; translog/durable commit semantics khác refresh/flush. Không dùng “search visible” thay thế “durable write” khi đo.

### 5.4. Graph index và constraints

Neo4j indexes/constraints giúp tìm node khởi đầu và đảm bảo uniqueness, nhưng việc tạo/xóa node, label hoặc thuộc tính có chỉ mục có thể tăng write work; quan hệ graph còn có chi phí duy trì adjacency/record structures. Không mặc định một Cypher MERGE sẽ nhanh nếu không có index/constraint phù hợp hoặc nếu match fan-out lớn.

### 5.5. Đo chi phí chuyển dịch

Khi giảm số indexes, có thể tăng query latency và phải bù bằng cache/materialized view. Nếu materialized view được cập nhật đồng bộ hoặc async, công việc ghi có thể chỉ **chuyển sang nơi khác** chứ không biến mất. Đánh giá tổng chi phí read+write+storage+operability trên hệ thống, không chỉ một nút.

## 6. Nhân bản: tăng độ sẵn sàng nhưng tạo network, CPU và I/O bổ sung

Replication giúp giảm rủi ro khi một node lỗi và phục vụ một số read patterns, nhưng cũng:

- Gửi log/data qua network.
- Tạo remote writes, indexing, fsync/compaction ở replicas.
- Tiêu thụ thêm storage và backup capacity.
- Cần quản lý lag, catching-up và membership changes.
- Có thể tăng latency ACK nếu client chờ nhiều replica hoặc quorum.
- Có thể tăng contention và write throughput bottleneck tại coordinator/leader.
- Tạo giai đoạn recovery/repair/rebalance nặng khi replica bị hỏng hoặc cluster scale.

### 6.1. Replication factor là hệ số **logical copies**, không phải phép tính ACK latency

Với RF=3, có ba bản sao dữ liệu theo topology, nhưng không thể suy mỗi lệnh ghi chậm gấp ba. Replicas có thể làm việc song song, mạng/cache/write batching khác nhau, và ACK policy không nhất thiết đợi cả ba. Ngược lại, throughput bền vững có thể giảm đáng kể nếu network/disk/CPU thiếu headroom.

### 6.2. RF và consistency level là hai nút chỉnh riêng

RF nói dữ liệu nên có bao nhiêu bản sao; consistency/write concern nói cần **bao nhiêu và loại acknowledgment nào** trước khi trả thành công. Một hệ có RF=3 nhưng ACK theo một replica và một hệ ACK theo majority có failure semantics rất khác.

### 6.3. Lag và recovery backlog

Một replica chậm có thể đang tích lũy apply backlog. Nếu chỉ benchmark primary throughput và không đo lag, hệ có thể trông nhanh cho đến khi failover buộc sử dụng replica cũ. Capacity planning cần test steady state, catch-up và khi node bị cô lập rồi trở lại.

### 6.4. Multi-region replication

Khoảng cách giữa regions, network RTT, egress cost, conflict resolution và consistency thường làm trade-off mạnh hơn. Đồng bộ xuyên vùng theo quorum/consensus có thể tăng write latency đáng kể; bất đồng bộ giúp ACK nhanh hơn nhưng cần RPO và conflict/reconciliation policy rõ. Không có “replication miễn phí” chỉ vì cloud service cung cấp managed replication.

## 7. Độ bền dữ liệu: write-ahead log, journal, snapshot và ACK

**Durability** là cam kết về việc dữ liệu đã được ghi sẽ còn sau một phạm vi lỗi đã định. Câu hỏi phải kèm failure model: process restart, node crash, mất điện một node, mất ổ đĩa, mất cả availability zone hay thảm họa toàn region?

### 7.1. Log và flush

Nhiều engines ghi log trước hoặc cùng việc cập nhật state. Việc lệnh ghi xuất hiện trong memory buffer/page cache **khác** việc bytes đã được sync tới storage với bảo đảm mong muốn. <code>fsync</code>/group commit, ổ đĩa có cache được bảo vệ, file system và engine settings ảnh hưởng độ bền sau power loss.

Không suy “fsync=true là bất khả mất dữ liệu” vì còn lỗi hardware, multi-node quorum, bugs, sai cấu hình, accidental deletion và disaster recovery.

### 7.2. Group commit

Thay vì fsync riêng mỗi mutation, một engine có thể gộp nhiều log entries và sync thành nhóm. Group commit tiết kiệm chi phí flush, nhưng làm latency chịu ảnh hưởng arrival rate và scheduling. Benchmark với batch lớn có thể cho throughput cao nhưng p99 cho single-item write vẫn không đạt SLO.

### 7.3. Snapshot khác log replay

- **Snapshot/checkpoint:** chụp trạng thái tại một mốc, khôi phục nhanh hơn hoặc phục vụ backup.
- **Append-only/transaction log:** ghi thay đổi và có thể replay.
- **Replication:** bản sao chạy song song; có thể nhân bản cả lỗi/xóa nhầm.
- **Backup/PITR:** cung cấp bản hồi phục độc lập theo retention và policy.

Replica **không thay thế backup**. Delete nhầm có thể được replicate rất nhanh; chỉ backup/snapshot với kiểm thử restore mới đáp ứng nhiều recovery scenarios.

### 7.4. RPO và RTO

- **RPO (Recovery Point Objective):** khối lượng dữ liệu tối đa chấp nhận mất, thường biểu diễn bằng thời gian hoặc số operations.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về trạng thái chấp nhận được.

Một hệ chấp nhận mất vài giây cache có thể chọn chính sách khác hệ xử lý tiền/đơn hàng cần postcondition bền. RPO=0 trong một failure model cụ thể phải được giải thích bằng thiết kế và kiểm thử; không quảng cáo “RPO 0” cho mọi loại thảm họa chỉ vì dùng majority/quorum.

### 7.5. Độ bền không đồng nghĩa nhìn thấy tức thời

Một write có thể đã được journaled/replicated nhưng đọc qua index, cache, follower hoặc projection khác vẫn trả dữ liệu cũ. Vì thế cần phân biệt:

~~~text
ACKNOWLEDGED
DURABLE under declared failure model
REPLICATED to a declared threshold
VISIBLE through a declared read path
BACKED UP / RECOVERABLE from independent copy
~~~

Mỗi trạng thái có phép đo và bằng chứng khác nhau.

## 8. Ma trận acknowledgment, durability và khả năng mất dữ liệu

Một API hoặc driver có thể trả “thành công” theo nhiều ngưỡng. Bảng dưới chỉ nêu **nguyên tắc**, không thay tài liệu bảo đảm cụ thể của một backend/version.

| Chính sách ghi khái niệm | Chờ gì trước ACK? | Thường lợi về | Rủi ro phải xét |
|---|---|---|---|
| Local memory accepted | Một node nhận vào memory | Latency thấp | Mất khi process/node crash |
| Local log accepted | Một node nhận/ghi log, chưa chắc sync theo yêu cầu | Throughput | Power-loss window |
| Local durable | Durable sync theo policy ở một node | Độ bền một node | Node/disk loss, failover rollback |
| One replica acknowledged | Một replica đáp ứng operation | Latency, availability | Bản sao khác chưa bắt kịp |
| Majority/quorum acknowledged | Đạt threshold replica/consensus | Rủi ro failover thấp hơn trong failure model | Thêm coordination/latency, replica lag |
| All replicas acknowledged | Đợi mọi replica được yêu cầu | Giảm lag theo threshold đó | Slowest replica ảnh hưởng p99/availability |
| Multi-region synchronous | Chờ nhiều vùng | RPO trong phạm vi thiết kế | Wide-area RTT, failures/partitions |
| Asynchronous replica propagation | ACK trước khi mọi replica nhận | Write latency | Cross-region or follower data lag |

Đừng suy một write ACK từ majority **luôn** an toàn trước mọi thảm họa: nó còn phụ thuộc durable logging của replicas, loại sự cố, topology, failover và cấu hình. Ngược lại, không thể đánh giá quorums “quá chậm” nếu business không chấp nhận mất đơn hàng.

### 8.1. Tình huống ACK mất trên đường về

~~~mermaid
sequenceDiagram
    participant App as Java client
    participant Db as Database
    App->>Db: Write Order(order-7001)
    Db->>Db: Commit at configured level
    Db--xApp: ACK lost
    App->>App: Deadline exceeded
    App->>Db: Verify by stable business ID
    Db-->>App: Expected ID/version present
    App->>App: Resolve as already applied
~~~

Nếu lệnh là <code>INCR</code> hoặc update tăng số dư không có operation ID, đọc lại giá trị tổng không chứng minh chính lần ghi nào đã áp dụng. Cần mô hình idempotent command/event log hoặc conditional write. Một phản hồi lỗi do timeout không biến remote mutation thành rollback.

### 8.2. Những câu hỏi cần ghi trong SLO

- ACK cam kết mức write concern/consistency nào?
- Replicas được đếm đã sync durable log chưa?
- Sau primary failover, những writes nào có thể bị rollback?
- Read-after-write qua endpoint nào cần thấy dữ liệu?
- Thời gian chậm nhất cho 99,9% writes có bao gồm quorum?
- Nếu một AZ/region down, hệ ưu tiên availability hay ngừng nhận writes?
- Backup và restore có bảo đảm RPO/RTO nào đã được diễn tập?
- Unknown outcomes và retry có được xử lý idempotently không?

## 9. Không thể tối ưu chỉ một số đo “writes per second”

Giả sử một benchmark chạy 60 giây báo:

~~~text
Config A (weaker acknowledgment):
  18.000 writes/s
  p99 latency = 45 ms
  replica lag = 90 seconds

Config B (stronger acknowledgment):
  11.000 writes/s
  p99 latency = 95 ms
  replica lag = < 2 seconds during this run
~~~

Đây là **các số liệu giả định** để luyện đọc kết quả, không phải benchmark của MongoDB hay Cassandra. Config A nhanh hơn ở client nhưng có thể để lại backlog và rủi ro khi failover; config B có thể phù hợp hơn với Order Service có RPO nghiêm ngặt.

Cần đo ở **cùng workload, topology, hardware, data volume, active indexes, record sizes, rate limit và consistency requirements**. Nếu thay index count và write concern cùng lúc, không biết yếu tố nào gây biến động.

### 9.1. Throughput đã ACK không đồng nghĩa throughput đã ổn định

Một LSM engine có thể nhận writes nhanh nhờ memtable trong thời gian ngắn rồi giảm tốc khi compaction debt tăng. Một async replica có thể chấp nhận leader writes nhanh nhưng backlog tiếp tục lớn. Muốn gọi throughput **sustained**, phải quan sát đủ lâu đến khi flush/compaction/replica lag và memory đạt trạng thái tương đối ổn định.

### 9.2. Đơn vị đo phải đúng

- **Logical orders/s**: số orders mới đạt postcondition, distinct IDs.
- **DB operations/s**: số insert/update/delete commands, có thể nhiều cho một order.
- **Attempt/s**: gồm retries.
- **Document/row mutation/s**: có thể nhiều rows trên một order.
- **MB/s network hoặc physical disk**: đo hạ tầng, không tự quy ra records/s.
- **Acknowledged/s vs durably confirmed/s**: không đánh đồng khi có bất đồng bộ.

Đếm retries như đơn hàng mới có thể khiến throughput trông tăng trong khi service đang mất hiệu quả.

### 9.3. Latency budget gồm nhiều tầng

~~~text
end-to-end write latency =
  queue/admission wait
  + serialization
  + network/client pool acquisition
  + server-side processing
  + log/replication/ack waiting as configured
  + response decoding/handling
~~~

Đây là decomposition để quan sát; nhiều thành phần có thể overlap nên **không** luôn cộng các histogram p99 đơn lẻ thành p99 end-to-end. Đo trực tiếp p99 request latency rồi dùng tracing để chẩn đoán.

## 10. MongoDB: chỉ mục, journal/oplog, replication và write concern

MongoDB có document indexes, storage engine write paths và replica set. Một write có thể:

- Tìm document/collection/shard cần cập nhật.
- Áp thay đổi document và duy trì indexes liên quan.
- Ghi các log/journal structures phục vụ recovery.
- Đưa entry vào replication mechanism/oplog theo replica set behavior.
- Chờ write concern được yêu cầu.
- Phát change stream event và tạo thêm downstream work nếu ứng dụng có consumers.

Chi phí của secondary indexes tăng đặc biệt khi insert document hoặc update làm thay đổi indexed fields. Unique indexes bảo đảm invariant cần thiết nhưng có thể tăng contention trên keys nóng.

### 10.1. Write concern w:1, majority và journaling

| Cấu hình khái niệm | Điều xác nhận | Điều không nên suy |
|---|---|---|
| <code>w:1</code> | Primary xác nhận write theo cấu hình | Đã replicate majority hoặc bền qua failover |
| <code>w:"majority"</code> | Write đạt majority acknowledgment theo replica set semantics | Mọi secondary đã cập nhật, mọi read path ngay lập tức thấy |
| <code>j:true</code> | Có yêu cầu journal acknowledgment theo semantics/config của deployment | Đã có backup, an toàn mọi disaster |
| <code>wtimeout</code> | Giới hạn thời gian chờ write concern | Operation đã rollback nếu timeout |

Tương tác giữa majority acknowledgment và journaling còn phụ thuộc cấu hình server/version, ví dụ behavior của <code>writeConcernMajorityJournalDefault</code>. Khi cần durability rõ ràng, kiểm tra server settings và ứng dụng thực sự gửi write concern nào; không áp một diễn giải cho mọi MongoDB deployment.

### 10.2. MongoDB Java Driver: chỉ rõ contract cần thiết

Ví dụ với Java Sync Driver API tương thích:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> orders =
    database.getCollection("orders");

MongoCollection<Document> durableOrders =
    orders.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true));

Document order = new Document("_id", "tenant-a:order-7001")
    .append("tenantId", "tenant-a")
    .append("customerId", "customer-42")
    .append("status", "NEW")
    .append("version", 1);

durableOrders.insertOne(order);
~~~

Đây là minh họa để **nêu rõ ý định ghi cần majority + journal acknowledgment**; API không tự đảm bảo business logic đúng hoặc failover không mất dữ liệu trong mọi failure model. Phải đo latency theo topology và kiểm tra server đáp ứng write concern đã chọn. Không dùng <code>WriteConcern.UNACKNOWLEDGED</code> để tối ưu Orders cần chứng minh postcondition thành công.

### 10.3. Một index được thêm sẽ ảnh hưởng những operations nào?

Giả sử collection Order có:

~~~text
Index PK: _id
Index A: (tenantId, customerId, createdAt)
Index B: (tenantId, status, createdAt)
Index C: unique (tenantId, orderId)
~~~

- **Insert:** thường tạo entries ở các indexes có liên quan.
- **Update status:** index B có thể cần update vì indexed key đổi; A/C có thể không đổi nếu indexed fields giữ nguyên.
- **Update description không indexed:** không nhất thiết phải sửa mọi secondary index entry nhưng document/storage/log work vẫn có.
- **Delete:** loại document và index entries liên quan.
- **Insert cùng unique business key:** cần kiểm tra uniqueness; duplicate retry có thể là already-applied hoặc conflict, phải readback payload/version.

Chi phí thực phụ thuộc WiredTiger layout, compression, hot pages, shard topology, index selectivity và phiên bản. Không xây cost model “mỗi index luôn thêm 1 network request”.

### 10.4. Compound index vừa tăng giá ghi vừa giảm giá đọc

Một compound index đúng có thể loại full collection scan ở API quan trọng. Bỏ index có thể làm p99 đọc tệ hơn rất nhiều, từ đó tăng tải toàn cluster. Tối ưu toàn hệ cần đo weighted read/write mix và business SLO, không cố đạt insert TPS cao nhất.

### 10.5. TTL và partial indexes

- **TTL indexes:** có background expiration/deletions; chi phí storage/CPU và các deletes cũng có thể replicate. TTL không là đồng hồ xóa chính xác tới mili giây.
- **Partial indexes:** chỉ index documents thỏa filter; có thể giảm index entry count nếu access pattern phù hợp, nhưng semantics query/uniqueness phải được kiểm chứng.
- **Multikey indexes:** arrays có thể tạo nhiều entries nên cardinality tăng.
- **Hidden indexes / rollout techniques:** có thể giúp đánh giá khả năng bỏ index ở versions hỗ trợ, nhưng không tự loại chi phí maintain của một index còn tồn tại.

### 10.6. Replica set, sharding và throughput

Một MongoDB replica set có primary cho writes thông thường; thêm secondaries không tự nhân write throughput của primary. Sharding có thể phân bố writes nếu shard key phù hợp, nhưng còn router, metadata, migration, hot shard và replication của mỗi shard. Một shard key tăng tuần tự có thể gây tập trung load; phải kiểm tra phân phối write theo shard, không chỉ mong “nhiều shards = nhiều TPS”.

### 10.7. Bulk writes và nhóm ACK

~~~java
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import java.util.List;

List<WriteModel<Document>> batch = List.of(
    new InsertOneModel<>(doc1),
    new InsertOneModel<>(doc2)
);

var result = durableOrders.bulkWrite(
    batch, new BulkWriteOptions().ordered(false));
~~~

Các biến <code>doc1</code> và <code>doc2</code> là documents đã được chuẩn bị. Batching có thể giảm overhead nhưng **không xóa chi phí cập nhật indexes/replicas/journal**, và bulkWrite mặc định không đồng nghĩa một transaction all-or-nothing. Với ordered/unordered partial errors hoặc lost ACK, phải phân loại kết quả từng logical record.

## 11. MongoDB: phương pháp thử tác động của indexes và write concern

Thiết kế một ma trận thí nghiệm nhỏ:

| Thí nghiệm | Indexes phụ | Write concern | Dữ liệu |
|---|---|---|---|
| M1 | 0 | w:1 | cùng 1 triệu Orders |
| M2 | 2 | w:1 | cùng dataset/key distribution |
| M3 | 4 | w:1 | cùng dataset/key distribution |
| M4 | 4 | majority | cùng dataset/key distribution |
| M5 | 4 | majority + j:true | cùng dataset/key distribution |

Không chuyển từ M3 sang M4 rồi kết luận “thêm index gây p99 gấp đôi”; lúc đó yếu tố đổi là write concern. Mỗi case có warmup, reset/snapshot phù hợp và lặp lại để tránh run order bias.

### 11.1. Chỉ số cần đo

- Client acknowledged writes/s, success/error/unknown outcome.
- p50, p95, p99 và timeout rate.
- Server slow operations, index size, cache pressure.
- Disk write bytes/s, IOPS, queue depth và journal pressure.
- Oplog rate và secondary replication lag.
- Number of open connections, pool acquisition wait.
- CPU system/user, memory và GC phía Java.
- Retry rate, duplicate-key outcomes và version conflicts.
- Recovery behavior sau controlled primary failover.

### 11.2. Rủi ro benchmarking với kết quả chỉ ACK

Nếu chọn <code>w:1</code> và driver trả nhanh, đó là throughput ACK ở mức policy đó. Không so trực tiếp với <code>majority+j:true</code> rồi tuyên bố cấu hình sau “kém hiệu quả” khi hai cấu hình bảo vệ dữ liệu ở mức khác nhau. Phải đặt **RPO và chi phí rủi ro mất dữ liệu** bên cạnh throughput.

### 11.3. Kiểm tra recovery có kế hoạch

Chỉ chạy failure injection trên test/staging cluster được cô lập. Tạo các writes với stable IDs, đếm những IDs được ACK theo từng concern, rồi thử node restart/failover có kiểm soát. Reconcile IDs/version sau recovery. Test một failure scenario không chứng minh mọi thảm họa; ghi rõ scope và environment.

## 12. Cassandra: commit log + memtable nhanh trước, compaction trả chi phí sau

Cassandra dùng mô hình wide-column phân tán, thường nhận một mutation tại coordinator, chuyển tới replicas chịu trách nhiệm theo partition key. Tại replica, write path điển hình gồm **commit log** và **memtable**; về sau memtable được flush thành immutable SSTables và compaction hợp nhất/rewrite chúng.

~~~mermaid
flowchart LR
    J["Java CqlSession"] --> C["Coordinator"]
    C --> R1["Replica A"]
    C --> R2["Replica B"]
    C --> R3["Replica C"]
    R1 --> L["Commit log"]
    R1 --> M["Memtable"]
    M --> S["SSTable flush"]
    S --> P["Compaction / tombstone cleanup"]
~~~

Sơ đồ chỉ phóng to đường write ở Replica A; các replicas khác cũng có processing/storage riêng. Chính sách sync của commit log, replication, SSTable và compaction phụ thuộc cấu hình/version. Đừng xem ACK coordinator là bằng chứng mọi bytes đã được fsync trên mọi node.

### 12.1. Vì sao write latency có thể tốt?

Append/seq-style log và memtable cho phép nhiều writes được nhận nhanh, tránh cập nhật ngẫu nhiên vào nhiều pages như một số cấu trúc khác. Nhưng disk/CPU chưa được miễn phí: flush, compaction, index builds, repair và replication vẫn cần tài nguyên.

### 12.2. Compaction debt và write amplification

Nếu ingest rate liên tục lớn hơn khả năng compaction:

- SSTables tích lũy.
- Read amplification/tombstone scanning có thể tăng.
- Disk usage và temporary compaction space tăng.
- Latency và throughput cuối cùng có thể sụt.
- Khi disk gần đầy, recovery/rebalance cũng nguy hiểm hơn.

Benchmark 5 phút bỏ qua hậu quả này có thể gây kết luận sai. Đo compaction backlog/throughput, SSTable count, disk utilization, write timeouts và p99 trong run đủ dài.

### 12.3. Secondary index, SAI và materialized views

Cassandra có các lựa chọn indexing phụ tùy phiên bản/distribution, như Storage-Attached Indexing (SAI) ở những bản hỗ trợ và những dạng index khác. Chúng có chi phí indexing, RAM/disk và query behavior riêng. Không nói “Cassandra secondary index luôn tệ” hay “SAI miễn phí ghi”; chọn theo data model, partition distribution và workload.

**Materialized view** tự động duy trì một cách truy cập khác nhưng kéo theo write/consistency constraints theo engine/version. Khi một service tự duy trì thêm bảng <code>orders_by_customer</code>, việc đó cũng nhân logical mutations và đòi idempotency/reconciliation giữa tables.

### 12.4. Partition key quyết định phân bổ tải

Một tenantId làm partition key duy nhất cho hàng trăm triệu Orders có thể tạo partition/hotspot. Hãy xét bucketing theo time/customer, clustering keys và query access patterns. Tăng replication factor không tự làm writes trên một hot partition trở nên được phân bố đều.

## 13. Cassandra: RF, consistency level, LWT và batch

Với RF=3 trong một datacenter, consistency level <code>ONE</code> yêu cầu một replica acknowledgment theo semantics; <code>LOCAL_QUORUM</code> yêu cầu quorum ở datacenter local, thường là hai khi local RF=3. <code>ALL</code> yêu cầu nhiều hơn, có thể làm write latency/availability nhạy với replica chậm.

### 13.1. Java driver 4.x đặt consistency

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "INSERT INTO orders_by_customer " +
        "(tenant_id, customer_bucket, order_id, total_cents) " +
        "VALUES (?, ?, ?, ?)")
    .addPositionalValues(
        tenantId, customerBucket, orderId, totalCents)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

cqlSession.execute(statement);
~~~

Đây là CQL minh họa; bảng và partition/clustering key phải tồn tại trong schema. <code>LOCAL_QUORUM</code> ảnh hưởng số acknowledgments cần đợi, nhưng không tạo transaction nhiều partitions và không tự đảm bảo fsync trên từng replica trước ACK nếu commit log sync policy không như giả định.

### 13.2. Write latency không chỉ do CL

Độ trễ còn phụ thuộc coordinator routing, network, replica load, commit log sync, memtable flush pressure, compaction, tombstones, batching và GC. Một replica nghẽn có thể làm p99 tăng đáng kể nếu consistency level chờ nó hoặc phần lớn replicas.

### 13.3. LWT/Paxos có thêm coordination

Cassandra Lightweight Transactions (ví dụ <code>IF NOT EXISTS</code> hoặc conditional update theo bản CQL hỗ trợ) cần coordination/consensus lớn hơn simple insert. Chúng hữu ích cho uniqueness/compare-and-set nhưng có chi phí throughput/latency; không tắt LWT để đạt benchmark nhanh nếu business cần chống duplicate orders. Một số phiên bản dùng protocol/optimization khác, không áp số round trips cố định cho mọi cluster.

### 13.4. CQL BATCH không phải bulk throughput accelerator

~~~cql
BEGIN BATCH
  INSERT INTO orders_by_customer (...) VALUES (...);
  INSERT INTO orders_by_status (...) VALUES (...);
APPLY BATCH;
~~~

Đây là **sơ đồ CQL**, dấu ba chấm không phải câu lệnh chạy trực tiếp. Logged batch có batch-log coordination và semantics của Cassandra, không tương đương một SQL transaction có isolation rộng. Batching hàng nghìn unrelated partitions để giảm RPC có thể làm coordinator quá tải; thường nên dùng asynchronous bounded writes với data model đúng thay vì một batch khổng lồ.

### 13.5. Tombstones và TTL là chi phí ghi bị trì hoãn

Cassandra delete/TTL tạo tombstones cần được giữ/xử lý theo quy tắc consistency và compaction, không tự biến khỏi disk ngay khi caller nhận ACK. Một workload update/delete thường xuyên có thể trả giá lớn ở đọc và compaction sau đó. Đừng đo mỗi insert throughput mà không tính lifecycle xóa.

### 13.6. Hinted handoff, repair và replication

Khi replica chưa nhận write, cơ chế hinted handoff, repair và streaming giúp khôi phục tùy policy/retention, nhưng không thay consistency level và không đảm bảo mọi write có thể được khôi phục bất kể node down bao lâu. Đo pending hints, repair health và consistency anomalies khi thử failure scenarios.

## 14. Redis: memory writes, AOF, RDB, replication và chi phí fsync

Redis nổi tiếng vì tốc độ thao tác trên memory. Tuy nhiên một write <code>SET</code> hoặc <code>INCR</code> phải được đánh giá theo **persistence configuration** và replication topology, không chỉ nhìn throughput lệnh trong memory.

### 14.1. RDB snapshots

RDB tạo ảnh chụp dữ liệu tại một thời điểm. Nếu Redis process hoặc host mất trước snapshot tiếp theo, các writes sau mốc snapshot có thể không được khôi phục từ RDB. Fork/COW memory, disk I/O và lịch snapshot có chi phí vận hành; tần suất snapshots cao tăng công việc ghi nền.

### 14.2. AOF: append-only file

AOF ghi lại các operations để khôi phục. Các chế độ <code>appendfsync</code> thường được phân biệt như:

| Policy khái niệm | Trade-off chính |
|---|---|
| <code>always</code> | Fsync thường xuyên hơn, overhead/latency cao hơn; durability tốt hơn trong scope |
| <code>everysec</code> | Cân bằng giữa throughput và khả năng mất dữ liệu gần thời điểm crash |
| <code>no</code> | Phụ thuộc nhiều hơn vào OS flush, ít control hơn về crash window |

Chi tiết và khả năng hỗ trợ các chế độ phụ thuộc Redis version/storage. Không suy <code>everysec</code> bảo đảm mất tối đa chính xác một giây trong mọi sự cố; scheduling và storage behavior có thể thay đổi.

### 14.3. AOF rewrite

Khi AOF dài, Redis có thể rewrite để giảm file size. Quá trình này tiêu thụ CPU, I/O và có thể tăng bộ nhớ cần thiết do fork/COW. Benchmark nhanh khi AOF rỗng chưa phản ánh sustained throughput lúc rewrite và RDB snapshot cùng diễn ra.

### 14.4. Replication thường bất đồng bộ

Redis primary có thể ACK một write trước khi replica nhận và lưu bền nó. Trong failover, có thể có dữ liệu mới nhất chưa đến replica được promoted. Dùng Redis làm cache có thể chấp nhận mất dữ liệu cache; nếu Redis là source-of-truth, cần persistence/replication/recovery policy phù hợp và cân nhắc các bảo đảm mong muốn.

### 14.5. Redis Cluster và hot keys

Thêm replicas không tự tăng write throughput trên một primary shard. Cluster sharding có thể phân bố keys, nhưng hot key/slot và fan-out clients vẫn ảnh hưởng p99. Một pipeline lớn có thể làm một connection/server xử lý burst và làm tăng queueing thay vì luôn tăng throughput hiệu quả.

## 15. Redis WAIT/WAITAOF và vì sao không tự tạo giao dịch đa bản sao

Redis có các lệnh liên quan acknowledgment của replicas/durability ở các phiên bản hỗ trợ, nhưng phải hiểu phạm vi.

### 15.1. WAIT

Ví dụ:

~~~text
SET order:7001 payload
WAIT 2 1000
~~~

<code>WAIT 2 1000</code> yêu cầu chờ số replica xác nhận đã nhận/xử lý các writes trước đó trên **connection tương ứng** theo semantics Redis, với timeout tính bằng milliseconds. Kết quả là **số replicas đã đáp ứng**, có thể nhỏ hơn số yêu cầu. Không giả định <code>WAIT</code> trả thành công về số replicas tức là mọi replicas đã fsync AOF, và không biến Redis thành một hệ consistency/quorum transaction đầy đủ.

### 15.2. WAITAOF ở phiên bản hỗ trợ

Một số Redis versions hỗ trợ <code>WAITAOF</code> để chờ mức fsync/AOF trên local/replicas theo tham số và configuration. Không suy lệnh luôn hiện diện ở mọi deployment hoặc thay backup/cluster consistency. Nếu dùng, phải kiểm tra syntax/semantics/version và xác thực số acknowledgments đã đạt; không chỉ gọi rồi bỏ qua returned result.

### 15.3. Java thao tác với Redis cần hiểu connection scope

Nếu dùng Lettuce hoặc Spring Data Redis, write và WAIT có thể được gửi qua nhiều connections vì pooling/async scheduling nếu không kiểm soát. Khi dựa vào WAIT semantics của các writes trước đó **trên cùng connection**, phải thiết kế transaction/connection scope đúng theo driver API. Không đưa WAIT như một lời gọi repository độc lập rồi mặc định nó đợi đúng writes mà request trước phát qua connection khác.

### 15.4. Write correctness và retries

<code>SET</code> cùng stable key/value thường dễ làm idempotent hơn <code>INCR</code>. Nếu INCR đã thực thi nhưng response timeout, retry có thể tăng hai lần. Cần operation-id dedupe/Lua script được thiết kế đúng hoặc authoritative event log. Replication acknowledgment không giải quyết bài toán duplicate effects.

### 15.5. Không đánh tráo cache SLA và transaction SLA

Redis cache mất một số key khi failover có thể chỉ làm tăng cache misses; dữ liệu authoritative ở MongoDB/Cassandra vẫn khôi phục được. Nếu lưu session/token/rate-limit counters mang ý nghĩa nghiệp vụ nghiêm ngặt, phải phân tích rủi ro khi mất hoặc replicate trễ. Đừng chọn persistence policy theo tốc độ cache benchmark rồi áp nguyên cho business ledger.

## 16. Neo4j: transaction log, chỉ mục, constraints và cluster coordination

Neo4j lưu nodes, relationships, properties và các cấu trúc hỗ trợ graph. Một Cypher write có thể vừa sửa dữ liệu, duy trì các chỉ mục/constraints, ghi transaction log, vừa chịu coordination trong cluster. Không thể đo giá ghi chỉ bằng số nodesCreated.

### 16.1. MERGE, unique constraint và correctness

~~~cypher
MERGE (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
ON CREATE SET
  o.status = 'NEW',
  o.totalCents = $totalCents
RETURN o.orderId AS orderId;
~~~

Mẫu này cần unique constraint phù hợp để bảo vệ business identity dưới concurrent writers. Ví dụ cho Neo4j version/edition hỗ trợ:

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Constraint làm tăng chi phí kiểm tra/duy trì index nhưng có giá trị correctness. Không bỏ nó chỉ để tăng TPS nếu không có giải pháp thay thế đảm bảo unique Order.

### 16.2. Những hạng mục có thể chi phối write cost

- Tìm node/relationship trước khi cập nhật; một MATCH có fan-out lớn có thể đắt hơn chính mutation.
- Ghi node, relationship, property records và index entries.
- Kiểm tra uniqueness, locking/transaction conflicts.
- Transaction log, commit, checkpoint/storage I/O.
- Cluster leader/replication/consensus theo topology và phiên bản.
- Background index creation/rebuild khi thay schema.
- Client retry khi transaction transient error.

### 16.3. Java Driver: managed transaction boundary

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.Map;

void saveOrder(Driver driver, String tenantId, String orderId) {
    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run(
                "MERGE (o:Order {tenantId:$tenant, orderId:$id}) " +
                "ON CREATE SET o.status = 'NEW'",
                Map.of("tenant", tenantId, "id", orderId)
            ).consume();
            return null;
        });
    }
}
~~~

<code>executeWrite</code> là API Neo4j Java Driver ở những phiên bản phù hợp (thường 5.x). Một managed transaction callback có thể được retry, nên không đặt email/Redis INCR hoặc external payment call không idempotent trong callback rồi tin Neo4j rollback các side effects ngoài DB.

### 16.4. Group writes trong transaction có trade-off

Một transaction chứa nhiều operations có thể amortize overhead nhưng cũng giữ locks, memory và transaction log lâu hơn. <code>UNWIND</code> có thể giảm request overhead khi ghi nhiều records, nhưng không loại chi phí indexes. Nếu dùng transactional subqueries chia batches, mỗi subtransaction commit riêng; không đánh đồng ACK của một subtransaction với hoàn thành toàn job.

### 16.5. Causal consistency, bookmarks và replica costs

Neo4j clustered deployments có topology/consensus semantics riêng theo phiên bản. Bookmarks giúp phối hợp causal reads/writes giữa sessions nơi driver hỗ trợ; chúng không làm transaction log bền hơn hoặc tạo backup tự động. Đo commit latency, lock waits, replication/cluster health và query plan khi benchmark.

## 17. DynamoDB: write capacity ở bảng và chỉ mục phụ

DynamoDB là dịch vụ managed key-value/document. Java không trực tiếp điều khiển WAL hay fsync từng node; hiệu năng ghi cần đánh giá từ API semantics, item size, table/index capacity, hot partitions, transactional writes, global replication và service limits.

### 17.1. Item size và capacity units

Với standard write ở provisioned-capacity model, DynamoDB thường làm tròn kích thước item lên từng 1 KiB khi tính Write Capacity Units (WCU). Ví dụ **minh họa** một item được tính là 2,3 KiB cần 3 WCU của base table cho thao tác ghi chuẩn theo quy tắc này. On-demand/transactional writes có đơn vị/cách tính riêng; kiểm tra cấu hình và bảng giá của dịch vụ.

### 17.2. GSI tạo thêm write work

Global Secondary Index (GSI) lưu projected attributes và có write capacity/throttling riêng. Thêm GSI có thể làm mỗi insert/update phát sinh index changes và tiêu thụ capacity riêng, còn GSI throughput thấp có thể ảnh hưởng base table writes. Không chỉ xem base-table WriteThrottleEvents khi benchmark; theo dõi GSI metrics và key distribution.

### 17.3. LSI không phải “GSI miễn phí”

Local Secondary Index (LSI) dùng cùng partition key scope với base table nhưng có constraints/capacity/storage khác GSI. LSI và GSI có cách đọc/duy trì khác; cả hai không miễn phí khi ghi. Chọn dựa vào access pattern, size/consistency needs và limitations đã xác minh.

### 17.4. Phép tính capacity để luyện tư duy

Giả sử một item base-table được tính 2,3 KiB, với hai GSI cùng nhận entry kích thước tính phí 0,4 KiB khi insert:

~~~text
Base table: ceil(2.3 KiB / 1 KiB) = 3 units
GSI-1:      ceil(0.4 KiB / 1 KiB) = 1 unit
GSI-2:      ceil(0.4 KiB / 1 KiB) = 1 unit

Gánh nặng minh họa:
  3 units ở base table
  + 1 unit tại GSI-1
  + 1 unit tại GSI-2
~~~

Không tự coi đây là một bucket billable 5 WCU chung: base và indexes có consumption/budget riêng, billed item size còn phụ thuộc key/projection/metadata và thao tác; transactional writes/global tables có cost khác.

### 17.5. Projection và read–write trade-off

GSI <code>KEYS_ONLY</code> hoặc <code>INCLUDE</code> có thể nhỏ hơn <code>ALL</code>, giúp giảm storage/index write cost, nhưng read API có thể cần fetch base item hoặc thiết kế query khác. Tối ưu index projection phải xét tổng request throughput, latency và chi phí đọc thêm, không chỉ insert TPS.

### 17.6. Condition và transaction costs

<code>PutItem</code> có <code>ConditionExpression</code> giúp chống overwrite business key; <code>TransactWriteItems</code> có overhead/capacity khác standard write. Không thay conditional write bằng unconditional BatchWriteItem chỉ để tăng throughput nếu app cần insert-only/idempotency.

### 17.7. Multi-region Global Tables

Writes giữa regions và conflict resolution có semantics tùy loại Global Tables/phiên bản/cấu hình. Một ACK ở region A không mặc định đồng nghĩa tất cả regions đã nhận durable synchronous copy; phải kiểm tra propagation lag, concurrent-write conflict behavior và RPO/RTO theo failure model.

## 18. DynamoDB Java SDK v2: giữ correctness khi tối ưu

Một conditional <code>PutItem</code> với stable composite key:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

void insertOrder(
        DynamoDbClient client,
        String tenantId,
        String orderId,
        long totalCents) {

    Map<String, AttributeValue> item = Map.of(
        "PK", AttributeValue.builder()
            .s("TENANT#" + tenantId).build(),
        "SK", AttributeValue.builder()
            .s("ORDER#" + orderId).build(),
        "totalCents", AttributeValue.builder()
            .n(Long.toString(totalCents)).build()
    );

    PutItemRequest req = PutItemRequest.builder()
        .tableName("Orders")
        .item(item)
        .conditionExpression("attribute_not_exists(PK)")
        .build();

    client.putItem(req);
}
~~~

Ví dụ giả định bảng có primary key <code>(PK, SK)</code>. Khi condition failure, cần readback/version check để phân biệt retry đã ghi từ trước với conflict payload khác. Không tự retry bằng orderId mới.

### 18.1. BatchWriteItem và TransactWriteItems khác nhau

- **BatchWriteItem:** gom Put/Delete theo giới hạn dịch vụ, trả <code>UnprocessedItems</code>; không hỗ trợ condition bên trong từng Put như PutItem.
- **TransactWriteItems:** hỗ trợ transaction/conditions trong scope API với cost/limits riêng.

Một batch response có một số operations chưa được xử lý không có nghĩa tất cả failed. Retry đúng tập unprocessed với bounded backoff; khi toàn call timeout sau send mà không có response, phải xử lý UNKNOWN đúng phạm vi đã submit.

### 18.2. Hot partition, on-demand và retries

On-demand giúp giảm nhu cầu tự provision nhưng không tạo throughput vô hạn; partition hotspots, scaling behavior và service quotas vẫn có. Tăng concurrency hoặc retries khi bị throttling có thể khiến p99/chi phí tệ hơn. Đo consumed write capacity, throttling, attempt count, per-tenant fairness và partition-key distribution.

## 19. Elasticsearch/OpenSearch: translog, refresh và segment merge

Search engine indexing có thêm các lớp công việc: phân tích text, tạo inverted index, ghi translog, phục vụ replica shards, làm refresh và merge segments.

### 19.1. Refresh khác durability

- **Refresh:** làm document mới nhìn thấy qua search query theo engine semantics.
- **Translog:** hỗ trợ recovery/durability theo cấu hình và policy.
- **Flush/merge:** quản lý on-disk segments và chi phí background.
- **Replica acknowledgment:** liên quan shard routing/replication settings.

Một <code>refresh=wait_for</code> trên phiên bản hỗ trợ thường đợi search visibility; nó **không** là lệnh bảo đảm mọi replica/fsync/backup hoàn tất. Ép refresh cho từng record có thể làm sinh nhiều small segments, giảm sustained indexing throughput.

### 19.2. Mapping, analyzers và nested fields

Một logical document có thể sinh nhiều token/posting entries. Index nhiều analyzed fields, nested objects hoặc dynamic mappings thiếu kiểm soát làm write/storage amplification tăng. Giữ chỉ những access paths thực sự cần thiết và xác minh query latency sau mọi thay đổi mapping.

### 19.3. Bulk endpoint có lỗi từng item

Bulk API có thể trả HTTP-level success kèm item-level errors. Parse kết quả từng operation, phân loại permanent mapping errors với transient throttling, giữ stable document ID. Timeout sau commit tạo unknown outcome; response size/indexing throughput không thay correctness proof.

### 19.4. Replica và shard counts

Tăng replica shards có thể tăng storage/replication cost; tăng số primary shards có thể giúp phân tải một workload nhưng cũng tăng resource overhead và merge/metadata pressure. Không hạ replicas xuống 0 để thắng benchmark rồi coi đó là kiến trúc production nếu availability contract yêu cầu bản sao.

## 20. ClickHouse và time-series: merge/retention là chi phí trả sau

### 20.1. MergeTree inserts và parts

ClickHouse MergeTree tạo data parts cho inserts và hợp nhất bằng background merges. Nhiều inserts cực nhỏ tạo nhiều parts và overhead; batch hợp lý có thể tăng throughput, nhưng quá lớn lại gây memory/burst/timeout. Theo dõi active parts, pending merges, disk space và sustainable ingest chứ không chỉ ACK trong 60 giây.

### 20.2. Materialized views

Một insert vào base table có thể kích hoạt materialized view transformations và writes thêm vào target tables. Việc bỏ materialized view giảm ingest cost nhưng có thể khiến analytics queries phải scan/aggregate nhiều dữ liệu hơn. Tổng cost được chuyển giữa write/read phases.

### 20.3. Async insert acknowledgment

Async inserts có buffer/flush và những settings điều khiển khi trả ACK (ví dụ behavior liên quan <code>wait_for_async_insert</code> tại versions hỗ trợ). Không đồng nhất “accepted vào buffer” với “đã flush theo durability policy”. Cần xác minh backend version/settings và kế hoạch retry/readback khi response mất.

### 20.4. InfluxDB point collision

Một số time-series engines dùng identity gồm measurement, tag set và timestamp. Hai business events khác nhau cùng point identity có thể merge/overwrite fields thay vì lưu hai logical events độc lập, tùy version/engine. Đừng lấy số writes accepted làm count business events nếu không thiết kế schema/event identity phù hợp.

### 20.5. TTL, downsampling và retention

TTL/downsampling/rollup/compaction tạo background work và đôi khi xóa dữ liệu. Benchmark mới chạy 10 phút không phản ánh performance khi retention purge sau nhiều ngày. Nên đo storage growth, merges/compaction và data correctness qua retention windows.

## 21. Đa kho: replica của một engine khác projection sang kho khác

Một Order Service có thể dùng MongoDB làm nguồn authoritative, Redis cho cache, Cassandra cho timeline và Neo4j cho quan hệ khách hàng–đơn hàng:

~~~mermaid
flowchart TD
    A["Java Order API"] --> B["MongoDB authoritative Order"]
    B --> O["Durable outbox"]
    O --> P["Bounded projector workers"]
    P --> R["Redis cache"]
    P --> C["Cassandra timeline"]
    P --> N["Neo4j graph"]
    P --> S["Search/analytics"]
~~~

Mỗi projection là **một logical write khác**, ngoài bản sao của chính MongoDB. Không thể đếm “MongoDB RF=3 + Redis + Cassandra + Neo4j = 6 bản sao an toàn như nhau”: chúng có schema, retention, consistency và khả năng rebuild khác nhau.

### 21.1. Synchronous fan-out

Nếu HTTP request phải chờ MongoDB, Cassandra và Neo4j cùng ghi, latency phụ thuộc store chậm hoặc policy tổng hợp lỗi; partial success/unknown outcomes phức tạp hơn. Java gọi ba services trong một method không tạo ACID transaction chung.

### 21.2. Durable outbox và async projectors

Nếu Order mutation và outbox event commit nguyên tử trong authoritative store nơi hỗ trợ, API có thể ACK rồi projectors ghi read models idempotently qua durable backlog. Lợi ích: tách p99 HTTP khỏi downstream, có replay. Trade-off: eventual consistency, projection lag, retry/dedupe và retention.

### 21.3. Đếm đúng số business records

~~~text
Logical Order Created:
  authoritative MongoDB mutation
  outbox event
  Redis cache update
  Cassandra timeline record
  Neo4j relationship
  search index document
~~~

Đó là nhiều logical mutations cho **một Order**. Nếu projector retry năm lần, attempts tăng nhưng số Orders vẫn một. Báo cáo throughput phải tách logical new orders/s khỏi driver attempts/s và physical disk bytes.

### 21.4. Chống retry amplification

Một client retry, API retry, SDK retry và projector retry có thể nhân attempts qua nhiều tầng. Dùng global attempt budget, end-to-end deadline, jitter, stable business IDs, conditional writes và readback khi ACK mất. Không bao giờ dùng retry vô hạn cho non-idempotent increment.

## 22. Batching, concurrency và backpressure

Batching giảm overhead per request nhưng không xóa chi phí index/replication/log của từng mutation. Tăng concurrency có thể giấu RTT nhưng khi backend bão hòa sẽ tăng queueing, p99 và timeout.

### 22.1. Một policy workload minh họa

~~~text
maxBatchItems = 200
maxBatchBytes = 1 MiB
maxConcurrentBatches = 8
maxAttemptsPerRecord = 3
maxQueuedRecords = 5000
operationDeadline = 3s
~~~

Các con số chỉ phục vụ bài tập; từng backend có hạn mức riêng. Một item có thể 100 bytes hay 1 MiB, vì vậy byte cap cần đi cùng item count.

### 22.2. Little's Law

Trong hệ ổn định:

\[
L = \lambda \times W
\]

Nếu throughput bền vững 2.000 logical writes/s và write latency trung bình 0,05 s, hệ có khoảng 100 writes in-flight trung bình. Cấp 20.000 in-flight không làm server mạnh hơn, có thể chỉ làm queue lớn.

### 22.3. Quá nhiều items/batch

- Chờ gom batch tăng latency đầu-cuối.
- Timeout khiến nhiều records UNKNOWN.
- Java giữ payloads/results trong heap.
- Large transactions tạo locks/memory/log pressure.
- Partial result mapping phức tạp.
- Một batch có thể vượt API max request size.
- Một hot shard nhận burst đột biến.

### 22.4. Batch quá nhỏ

- Tăng network round trips/TLS/protocol overhead.
- Có thể làm ClickHouse/search sinh nhiều small parts/segments.
- Không tận dụng batch/group commit.
- Throughput thấp khi RTT cao.

### 22.5. Concurrency khác connection count

Reactor <code>flatMap(...,concurrency=8)</code> chỉ giới hạn inner publishers trong operator đó; không tự giới hạn 20 HTTP pods toàn ứng dụng và không bằng số TCP connections. Cần per-backend/global bulkheads, bounded queues, per-tenant fairness và driver pool metrics.

### 22.6. Chọn batch size bằng đường cong thực nghiệm

Thử batch sizes 1, 20, 100, 500 trong giới hạn backend; giữ payloads, index set, write concern và key distribution không đổi. Vẽ throughput, p99, memory, unknown/partial-error rate, replica lag và compaction debt. Chọn điểm hiệu quả **bền vững và đúng dữ liệu**, không chỉ đỉnh TPS 60 giây.

## 23. Java instrumentation: đo ACK nhưng không đồng nhất với commit

Một Java wrapper đo elapsed duration:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class TimedWrite {
    public static <T> T run(
            String operation,
            Supplier<T> action,
            WriteMetrics metrics) {

        long start = System.nanoTime();
        try {
            T result = action.get();
            metrics.record(
                operation, "ACK",
                TimeUnit.NANOSECONDS.toMicros(
                    System.nanoTime() - start));
            return result;
        } catch (RuntimeException error) {
            metrics.record(
                operation, "ERROR_OR_UNKNOWN",
                TimeUnit.NANOSECONDS.toMicros(
                    System.nanoTime() - start));
            throw error;
        }
    }
}
~~~

<code>WriteMetrics</code> là interface application tự định nghĩa. Hàm đo thời gian từ caller đến response/exception, không tự xác nhận writes đã được commit bền. Khi timeout sau send, trạng thái cần được readback theo consistency và business operation ID.

### 23.1. p99 không thể cộng cơ học

<code>System.nanoTime()</code> dùng để đo elapsed duration một JVM, không phải timestamp giữa nodes. P99 của pool wait + p99 của network + p99 của DB không bằng p99 của tổng nói chung; dùng end-to-end histogram và tracing có timestamps/intervals hợp lệ.

### 23.2. Một bộ metric cần có

| Tầng | Metric | Mục đích |
|---|---|---|
| API | Logical writes/s, timeouts, p95/p99 | Caller SLO |
| Java driver | Retry, pending requests, pool wait | Client overhead |
| Index | Size, build/maintenance activity | Secondary paths |
| Durability | Journal/commitlog/fsync latencies | Local persistence |
| Replication | Replica ACK wait, lag, apply backlog | Cluster safety |
| Storage | Disk write bytes, IOPS, disk queue | Sustainable throughput |
| LSM/search | Compaction/merge backlog | Background debt |
| Service quotas | Capacity consumed, throttling | Managed cloud limits |
| Correctness | Distinct IDs, UNKNOWN, duplicates | Logical success |
| Projection | Outbox lag, DLQ, version mismatch | Cross-store convergence |

Không phải backend nào cũng có đủ metric; ghi rõ đơn vị, nơi đo và sampling. Đừng dùng <code>orderId</code>, raw access tokens hoặc ID mỗi lần retry làm metric label không giới hạn.

### 23.3. JMH không thay database load test

JMH phù hợp kiểm tra serialization, BSON mapping, key encoding trong JVM, nhưng không thay thử nghiệm multi-node với fsync, replication, network, compaction và failures. Không suy write TPS thực từ benchmark Map.put memory.

## 24. Thiết kế benchmark để tìm nguyên nhân, không chỉ số đẹp

### 24.1. Câu hỏi độc lập

Ví dụ:

- Thêm hai secondary indexes làm insert p99 tăng bao nhiêu?
- Đổi MongoDB <code>w:1</code> sang majority ảnh hưởng latency và failover correctness ra sao?
- Cassandra ONE vs LOCAL_QUORUM khác throughput/p99 thế nào ở cùng RF?
- Redis AOF always/everysec khác crash window và disk I/O ra sao?
- DynamoDB có GSI ALL projection tiêu tốn write capacity thế nào?
- Neo4j uniqueness constraint tăng write cost và ngăn duplicates thế nào?

Chỉ thay **một biến** ở một lần thí nghiệm, trừ khi chủ đích kiểm tra tương tác.

### 24.2. Cấu hình workload minh họa

~~~yaml
dataset:
  logicalRecords: 1000000
  avgPayloadBytes: 2048
  maxPayloadBytes: 32768
  keyDistribution: "uniform or skewed; separate cases"
operations:
  insertRatio: 0.50
  updateRatio: 0.40
  deleteRatio: 0.10
  updatedIndexedFieldsRatio: 0.25
load:
  mode: "open-loop target arrival rate"
  targetWritesPerSecond: 3000
  durationMinutes: 60
  concurrencyLimit: 128
  batchSize: 100
  retries: "bounded and reported"
~~~

Đây là mẫu mô tả thí nghiệm, không gắn với một benchmark tool cụ thể. Một run chỉ insert vào bảng rỗng sẽ khác nhiều với workload có 40% updates và indexes lớn.

### 24.3. Open-loop và closed-loop

- **Closed-loop:** worker phát request mới khi request trước xong. Khi backend chậm, arrivals tự giảm; cần chú ý *coordinated omission* làm latency distribution trông đẹp hơn tải thực.
- **Open-loop:** phát theo target arrival rate độc lập completion; phát hiện queue growth/overload rõ hơn nhưng phải kiểm soát queue capacity và ghi late-start requests.

Nêu rõ loại load generator, pacing, số clients/pods, latency measurement và cách tính timeouts. Không loại các timeouts khỏi báo cáo p99.

### 24.4. Warmup, steady state và recovery

1. Chuẩn bị dataset/indexes như nhau; đợi index builds xong.
2. Đợi replicas, commit logs/compaction và storage về baseline phù hợp.
3. Warmup pool, JIT, cache theo quy trình thống nhất.
4. Chạy đủ lâu để thấy background work (flush/merge/rewrite).
5. Ghi throughput/latency/lag/disk theo từng phút.
6. Thử lỗi node có kiểm soát chỉ ở staging cô lập khi đánh giá durability.
7. Reconcile stable business IDs/versions.
8. Reset dataset hoặc khôi phục snapshots cho thí nghiệm kế tiếp.
9. Lặp lại nhiều lần, tránh bias do thứ tự chạy.
10. Lưu versions, hardware, topology, write concern và policy.

### 24.5. Đo cả read/write mix

Một index làm giảm writes/s nhưng giúp read p99 giảm mạnh có thể là lựa chọn tốt. Nên chạy **write-only isolation** để thấy chi phí và **mixed workload** để đánh giá giá trị toàn hệ. Không bỏ index quan trọng chỉ dựa trên một benchmark insert-only.

### 24.6. Mẫu kết quả tối thiểu

| Nhóm | Nội dung |
|---|---|
| Test identity | Config checksum, test ID |
| Engine | Version, topology, driver |
| Workload | Distribution, item sizes, update fields |
| Contract | Consistency/write concern, RPO target |
| Throughput | Distinct logical writes/s |
| Latency | p50/p95/p99, errors/timeouts |
| Retry/correctness | Attempts, unknown, conflicts, missing IDs |
| Resource cost | CPU, heap, disk I/O, network |
| Background | Compaction/merge/replication backlog |
| Recovery | Results after controlled failover |
| Financial | Storage, capacity units, egress |
| Repeatability | Run count, variance, known limitations |

## 25. Write amplification và bài toán capacity sizing

Một định nghĩa rõ mẫu số giúp tránh so sánh sai:

\[
WA_{\mathrm{local}} =
\frac{\text{physical bytes written on a node over a measured interval}}
{\text{logical mutation payload bytes attributed to that node}}
\]

Ở cấp cluster:

\[
WA_{\mathrm{cluster}} =
\frac{\text{sum of physical storage bytes written on relevant nodes}}
{\text{logical payload bytes for distinct business writes}}
\]

Hai hệ số không trực tiếp thay thế nhau: cluster WA gồm các replica writes, local WA không. Logging, compaction, snapshot/index build có thể phát sinh sau interval của writes; chỉ dùng hệ số đo đủ dài hoặc mô tả rõ deferred work.

### 25.1. Ví dụ lượng bytes theo số đo giả định

Giả sử 5.000 **distinct logical inserts/s**, mỗi normalized payload 2 KiB, và trên cluster đã đo được write amplification trung bình **6 lần** ở steady state:

~~~text
Logical writes:
  5.000 × 2 KiB/s = 10.000 KiB/s
  ≈ 9,77 MiB/s

Cluster physical write I/O:
  9,77 MiB/s × 6 ≈ 58,6 MiB/s
~~~

Hệ số 6 là **giả định kết quả đo**, không suy tự động từ số replicas và indexes. 58,6 MiB/s là tổng cluster trong mô hình, không phải nghĩa vụ của một disk: phải phân phối theo nodes/shards/hot partitions, cộng peak, headroom và I/O reads/network riêng.

### 25.2. Peak và backlog recovery

Một chương trình có average 2.000 writes/s nhưng flash sale 8.000 writes/s trong 10 phút có thể đẩy log và replica apply backlog lên cao. Sau flash sale, cluster vẫn phải xử lý deferred compaction/replication work, làm chậm traffic tiếp theo. Capacity sizing cần:

- Peak write bytes/s và thời lượng burst.
- Backlog growth rate dưới peak.
- Catch-up/drain rate sau burst.
- I/O headroom khi một replica/node down.
- Khả năng hoạt động trong thời gian index build/rebalance.
- Disk temporary space cho compaction/merge.

### 25.3. Storage amplification gồm những gì?

Logical live data 100 GiB có thể cần storage thêm cho:

- Bản sao trong cùng region và multi-region.
- Secondary/search/graph indexes, materialized views.
- WAL/journal/commitlog/oplog/translog.
- Stale versions, tombstones, merge temporary data.
- Backups, snapshots, PITR retention.
- Backfill, restore, resharding/rebalance artifacts.
- Durable outbox, CDC logs và DLQ retention.

Không cộng trùng các khoản vendor đã bao gồm hoặc double-count compressed vs uncompressed bytes. Dùng observed capacity allocation, ghi rõ “logical live bytes” và từng loại billable storage.

### 25.4. Network replication cũng tiêu tốn tiền

Cross-region writes có network egress cost hoặc replicated-write charges tùy managed service; nó không nằm trong local disk WA. Một lựa chọn giảm write latency bằng async replication có thể đổi lại RPO/visibility lag lớn hơn, không nhất thiết giảm tổng chi phí.

### 25.5. Quyết định theo giá trị dữ liệu

Order/payment ledger có thể cần durability mạnh dù p99 tăng; cache có thể rebuild có thể chọn persistence yếu hơn. Không ép cả hệ dùng một mức write concern: đánh giá theo **record class, acceptable loss, authoritative status và downstream rebuildability**.

## 26. Anti-pattern khi tối ưu tốc độ ghi

| Anti-pattern | Rủi ro | Thay thế |
|---|---|---|
| Bỏ unique index để tăng TPS | Duplicate Order ID | Giữ constraint/conditional write |
| Tắt journal/log mà không xét RPO | Crash gây mất ACKed writes | Policy có failure model |
| Đếm HTTP 200 như mọi bulk item thành công | Bỏ per-item errors | Result reconciliation |
| Đếm attempts như orders mới | Retry làm số TPS giả | Distinct logical identity |
| Retry INCR sau timeout | Counter cộng đôi | Idempotent event/operation ID |
| Thêm mọi secondary index “cho chắc” | Disk/CPU/write latency tăng | Index theo actual queries |
| Bỏ index bừa bãi vì insert chậm | Read scans/p99 tăng | Mixed-workload A/B |
| RF=3 rồi gọi w:1 là majority | Không đủ ACK/failover proof | Write concern rõ |
| Majority ACK = có backup | Delete nhầm vẫn replicate | Backup/PITR + restore test |
| Write ACK = search index visible | Eventual lag | Read/refresh contract |
| Tăng concurrency khi throttling | Queue/retry storm | Admission/backoff |
| Cassandra BATCH nhiều partitions để tăng TPS | Coordinator overload | Bounded async CQL writes |
| Bỏ qua compaction vì benchmark ngắn | Throughput sụt sau warmup | Long steady-state run |
| Redis WAIT = AOF fsync | Crash window còn | Persistence policy phù hợp |
| MongoDB wtimeout nghĩa rollback | Double insert khi retry | UNKNOWN/readback |
| Không tính GSI write capacity | DynamoDB throttle | Per-index usage |
| Neo4j MERGE không constraint | Duplicate graph nodes | Unique business identity |
| Neo4j MATCH trước ghi quét graph | p99 lớn | Index và query plan |
| Ép search refresh mỗi record | Segment overhead | Batch/refresh policy |
| ClickHouse async ACK = durable flush | Mất hiểu biết về pending buffer | Verify settings/flush |
| Chỉ ghi benchmark success records | Che UNKNOWN/conflicts | All-outcome accounting |
| Warm cache 60 giây rồi công bố TPS | Không thấy background debt | Cold + sustained trials |
| Failure injection trên prod không phép | Outage/data loss | Isolated staging |
| Giảm durability nhưng không có approval | Vi phạm business SLA | Risk/change review |
| Gộp replica và projection | Hiểu sai recovery | Per-store consistency |
| Retry SDK và app không giới hạn tổng | Amplification | End-to-end retry budget |
| Bỏ qua billable index storage | Cloud cost tăng | Cost-per-logical-write |

### 26.1. Review một đề xuất tăng writes/s

1. Đang tăng **logical successful writes** hay attempts/s?
2. RPO/failover/correctness contract có thay đổi?
3. Replica lag và compaction debt có ổn định sau vài giờ?
4. Read p99 bị ảnh hưởng bởi việc bỏ index ra sao?
5. UNKNOWN/timeout/rejected count có tăng?
6. Cost per logical business record thay đổi thế nào?
7. Nếu một node/AZ mất, hệ đáp ứng những SLO nào?
8. Có rollback plan và phép đối soát dữ liệu sau rollout chưa?

## 27. Từ triệu chứng đến nguyên nhân gốc

| Triệu chứng | Giả thuyết | Cần quan sát |
|---|---|---|
| Insert p99 tăng sau thêm index | Index maintenance/contention | CPU/cache, index size, query plan |
| Update status chậm, insert không đổi | Indexed status key churn | Indexed fields changed |
| w:1 nhanh nhưng majority chậm | Replica ACK/network lag | Replication lag, RTT, concern |
| Cassandra đầu nhanh rồi tụt | Compaction/flush debt | SSTables, pending compactions |
| Redis p99 tăng theo chu kỳ | AOF rewrite/RDB snapshot/COW | Persistence and memory metrics |
| Neo4j write chậm khi graph lớn | MATCH fan-out/locks | PROFILE, db hits, constraint conflicts |
| DynamoDB base writes throttle | GSI/hot partition | GSI capacity/partition skew |
| Search bulk HTTP 200 nhưng thiếu docs | Per-item errors, refresh lag | Per-item result, visibility |
| ClickHouse many small parts | Tiny insert batches | Part count, merge backlog |
| Failover mất recent writes | Weak ACK/async replication | Concern vs recovered IDs |
| Write ACK nhanh, read stale | Secondary/index lag | Read path, consistency |
| More concurrency → more 5xx | Saturation/retries | In-flight, queue, throttle |
| Disk đầy dù live dataset nhỏ | Replica/index/log/compaction | Component disk accounting |
| Order duplicated sau timeout | Retry without stable key | Idempotency/operation history |
| Cloud bill tăng sau GSI | Secondary-index writes/storage | Per-index cost allocation |

### 27.1. Không đoán bottleneck qua một metric

Một p99 spike có thể đến từ JVM GC, connection pool wait, disk fsync, replica lag hoặc hot partition. Dùng request tracing + driver + DB metrics, so baseline và workload hiện tại trước khi tắt replication/index.

### 27.2. Regression guard khi thay đổi

Một rollout giảm write concern/bớt index cần guardrails cho write p99, read p99, timeout/unknown rate, replication lag, disk pressure và recovery behavior. Nếu vi phạm business invariants hoặc RPO, phải rollback/correct ngay cả khi throughput đã tăng.

## 28. Ma trận lựa chọn dựa trên yêu cầu nghiệp vụ

| Workload | Ưu tiên | Quyết định thường cần cân nhắc |
|---|---|---|
| Authoritative Order ledger | Không mất/nhân logical order | Unique identity, write concern/quorum, idempotency, backup |
| Cache sản phẩm có thể rebuild | Latency, throughput, độ sẵn sàng | Redis memory/eviction/persistence tùy SLA |
| Cassandra event timeline | Write throughput và query theo partition | Partition key, CL, compaction/retention |
| Neo4j recommendation graph | Quan hệ đúng và traversals nhanh | Constraints/index, transaction scope |
| DynamoDB customer state | Managed capacity, availability, key distribution | GSI/LSI, conditional writes, capacity mode |
| Search logs/analytics | Ingest lớn, có thể late visibility | Batching, refresh, shards/replicas |
| Financial counter | Exactly-once logical effect | Conditional transaction/event ledger; không retry mù |
| Multi-region audit | Recovery và integrity | Region replication, backups, conflict policy, reconciliation |

### 28.1. Thay đổi mức bảo đảm phải đi qua chủ sở hữu nghiệp vụ

Hạ <code>majority</code> xuống <code>w:1</code>, bật async ACK hoặc giảm replicas có thể làm benchmark đẹp hơn, nhưng không được coi là “tuning thuần hiệu năng” nếu nó đổi failure model và RPO. Cần có người chịu trách nhiệm dữ liệu phê duyệt, rollback plan và test recovery.

### 28.2. Đọc và ghi tối ưu cùng nhau

Một index hoặc read model có thể tốn nhiều writes nhưng tiết kiệm cực nhiều read scans, hỗ trợ query p99 hoặc bảo vệ constraint. Quyết định nên dùng tổng cost/SLO của whole system và tỷ lệ read:write đại diện, không chỉ đo insert-only microbenchmark.

### 28.3. Chọn giải pháp ít phức tạp nhất thỏa contract

Không bắt buộc dùng nhiều hệ nếu một database và một read cache đã đáp ứng. Mỗi replica, index, materialized view và projector mới đều tạo write overhead, failure modes và trách nhiệm đối soát riêng. Thêm thành phần khi nó giải quyết access pattern, isolation hoặc recovery requirement có bằng chứng.

## 29. Case study: Order Service muốn tăng write TPS mà không được mất đơn hàng

Một nền tảng Java/Spring Boot sử dụng MongoDB replica set làm nguồn dữ liệu authoritative, Redis làm cache, Cassandra làm timeline. Giờ cao điểm có 3.000 Orders/s; business cần uniqueness theo <code>(tenantId,orderId)</code>, giới hạn p99 và RPO nghiêm ngặt sau primary failure. Một đề xuất tối ưu là “tắt journal, giảm write concern thành w:1 và xóa secondary indexes”. Cần đánh giá cả read/write, durability và correctness.

### 29.1. Workload thật

~~~text
MongoDB Orders:
  _id = canonical tenantId + orderId
  tenantId, orderId, customerId, createdAt
  status, totalCents, version

Q1: lookup order theo stable key
Q2: recent orders theo customer + createdAt
Q3: pending orders theo status + createdAt

C1: insert-only Order
C2: update status if expected version matches
~~~

Chỉ mục:

~~~text
I0: _id primary
I1: (tenantId, customerId, createdAt)
I2: (tenantId, status, createdAt)
I3: unique (tenantId, orderId), nếu primary key encoding
    chưa bảo vệ đầy đủ cùng invariant
~~~

Nếu <code>_id</code> đã là canonical unique identity chính xác, I3 có thể dư thừa; phải chứng minh bằng schema và concurrency tests trước khi bỏ. Không loại index Q2/Q3 chỉ dựa trên insert TPS vì chúng có thể tránh read scans tốn kém.

### 29.2. Pipeline ghi và outbox

~~~mermaid
flowchart TD
    A["Java Order API"] --> B["MongoDB Order + outbox transaction"]
    B --> C["Order ACK per write concern"]
    B --> D["Durable outbox delivery"]
    D --> E["Cassandra timeline idempotent projection"]
    D --> F["Redis cache refresh"]
~~~

Nếu muốn Order và outbox atomic, chúng phải được ghi trong cùng transaction được MongoDB hỗ trợ và commit theo contract tương ứng. Hai repository methods trong một Java service không tự tạo transaction.

### 29.3. Thí nghiệm từng biến

| Run | Secondary indexes | Write policy | Batch | Mục tiêu |
|---|---:|---|---:|---|
| A | 2 | w:1 | 1 | Baseline |
| B | 2 | majority+j:true | 1 | Isolate durability cost |
| C | 3 | majority+j:true | 1 | Isolate extra-index cost |
| D | 3 | majority+j:true | 100 | Isolate batching |
| E | 3 | majority+j:true | 100 | Controlled failover/recovery |

Giữ cùng record size/distribution, cluster topology, hardware, driver version, read traffic và operation mix. Run E có fault khác run D nên không dùng chênh lệch TPS D/E để định lượng riêng chi phí index.

### 29.4. Bảng kết quả **hoàn toàn giả định** để luyện phân tích

| Run | ACKed writes/s | p99 ACK | Replica lag cuối run | Ghi chú |
|---|---:|---:|---|---|
| A | 15.500 | 25 ms | 45 s | ACK nhanh, RPO chưa thỏa |
| B | 11.800 | 58 ms | 2 s | Stronger ACK |
| C | 9.900 | 72 ms | 2 s | Extra index maintenance |
| D | 12.600 | 67 ms | 2 s | Batch giúp amortize |
| E | 9.100 | 140 ms | Lag được xử lý sau recovery | Fault scenario |

Không trình bày các số này như benchmark thực của MongoDB. Cấu hình A có TPS cao nhất nhưng có thể không phù hợp dữ liệu authoritative. Cấu hình D có thể cân bằng hơn nếu mixed read/write SLO, memory, durability, latency và retry correctness đều đạt.

### 29.5. ACK bị mất và retry an toàn

~~~text
Order order-7001
  -> DB commit
  -> ACK lost
  -> Java timeout
  -> readback stable (tenantId,orderId,version,payloadHash)
  -> matching record found
  -> mark satisfied, không tạo random Order ID khác
~~~

Nếu readback chưa có consistency đáng tin hoặc index propagation lag, không tự kết luận “chưa ghi”. Giữ UNKNOWN và dùng bounded/idempotent reconciliation.

### 29.6. Đối soát 10.000 Orders sau sự cố

Giả sử test manifest có 10.000 distinct IDs:

~~~text
Initial:
  confirmed satisfied: 9.850
  business conflict: 50
  unknown outcomes: 100
  total: 10.000
~~~

Readback xác nhận 70 UNKNOWN đã có Order đúng; 30 còn lại được retry an toàn cùng stable key và xác nhận:

~~~text
Final:
  confirmed satisfied: 9.850 + 70 + 30 = 9.950
  conflicts: 50
  unresolved: 0
  total: 10.000
~~~

Đây là dữ liệu **giả lập cho phương pháp đối soát**; thực tế có thể còn UNKNOWN/CONFLICT không giải quyết được và phải báo cáo riêng. Không dùng số requests success để thay so identity/version.

### 29.7. Kết luận case study

Chọn chính sách đảm bảo đáp ứng RPO/RTO và query p99; giữ uniqueness/idempotency; đo throughput **bền vững** kể cả replica lag, index maintenance và background work; có phương án failover/restore; theo dõi unknown outcomes; chỉ rollout khi có guardrails và owner phê duyệt. Tăng 20% ACK TPS nhưng mất một số Orders đã hứa nhận có thể là một regression nghiêm trọng, không phải một tối ưu.

## 30. Bài thực hành: benchmark index, replica và durability có đối soát dữ liệu

**Mục tiêu:** trên một môi trường test, chứng minh tác động của ít nhất một secondary index và một policy acknowledgment lên throughput, p99, resource cost và khả năng phục hồi. Có thể chọn MongoDB làm backend chính; backend phụ là một trong Cassandra, Redis, Neo4j, DynamoDB hoặc một kho chuyên dụng.

### Phần A — Chuẩn bị manifest và dữ liệu thử nghiệm

Tạo 100.000–1.000.000 records giả với stable business IDs và payload sizes khác nhau. Ví dụ:

~~~json
{
  "tenantId": "tenant-a",
  "orderId": "order-000100",
  "customerId": "customer-42",
  "createdAt": "2026-11-29T08:00:00Z",
  "status": "NEW",
  "totalCents": 125000,
  "version": 1
}
~~~

Một workload mẫu:

~~~text
10% nhỏ, 80% trung bình, 10% lớn

60% inserts
30% updates (bao gồm update indexed fields)
10% deletes hoặc TTL-like lifecycle

Key distributions:
  uniform
  heavily skewed (hot tenant/key)
~~~

Tỷ lệ chỉ là gợi ý lab, không phải khuyến nghị sản xuất. Không copy dữ liệu nhạy cảm thực vào benchmark.

### Phần B — MongoDB index matrix

1. Tạo collection với primary identity/unique constraint bắt buộc.
2. Chạy baseline insert/update trên schema chỉ có các indexes thiết yếu.
3. Thêm một compound index theo Q2 (customer history).
4. Chạy lại cùng workload, so p99 và index/disk size.
5. Thêm một index theo Q3 (status queue).
6. So write p99 và read p99 Q2/Q3 ở mixed workload.
7. Thử update indexed status vs update non-indexed field.
8. Đo replica oplog/lag, disk I/O và cache.
9. Reconcile count và payload hash cho stable Order IDs.
10. Viết đề xuất giữ/xóa index dựa trên read/write trade-off.

### Phần C — Durability matrix có cùng workload

Trên test replica set, kiểm tra:

~~~text
Case 1: w:1
Case 2: majority
Case 3: majority + j:true
~~~

Ghi lại actual MongoDB server settings: nếu majority write concern đã bao gồm journal acknowledgement theo cấu hình, Case 2 và 3 có thể gần như cùng behavior; không công bố sự khác biệt chắc chắn khi chưa xác minh. Đo p95/p99, throughput, write concern timeouts, disk sync, replication lag và recovery sau controlled failover.

### Phần D — Chọn thêm một backend

| Backend | Biến kiểm soát | Quan sát cần có |
|---|---|---|
| Cassandra | CL ONE/LOCAL_QUORUM, RF giữ nguyên | ACK, replica health, compaction |
| Redis | AOF everysec/always và snapshot | fsync, p99, crash recovery |
| Neo4j | Unique constraint, batch size | Query plan, write latency, conflicts |
| DynamoDB | Base table vs thêm GSI projection | Capacity consumed, throttle, cost |
| Search | Refresh/replica/bulk policy | Visibility, per-item errors, segments |
| ClickHouse | Row-by-row vs batched inserts | Parts/merges, sustainable throughput |
| Time-series | Distinct vs colliding point identities | Logical event count after ingest |

Không so “MongoDB 10.000 writes/s vs DynamoDB 20.000 writes/s” khi payload, key distribution, indexes và durability/consistency contracts không tương đương.

### Phần E — Java load generator cần có

- Deterministic input seed và source manifest.
- Stable <code>operationId</code>/<code>businessKey</code>, <code>payloadHash</code>.
- Bounded item count/bytes per batch.
- Bounded in-flight requests và total queue.
- Open-loop hoặc closed-loop mode được ghi rõ.
- Write concern/consistency level do cấu hình, không hardcode yếu nhất.
- Latency histograms có tính cả timeouts theo protocol.
- Separate counters: intended, attempted, acknowledged, conflict, rejected, unknown, reconciled.
- Bounded retry/backoff/jitter.
- Readback/verification theo key và domain version sau mỗi run.
- Report config hash, backend/driver version, duration và fault events.

### Phần F — Fault injection

| Tình huống | Kết quả bắt buộc |
|---|---|
| ACK bị mất sau commit | UNKNOWN được phát hiện, không double insert |
| Secondary/replica chậm | Majority latency/lag có số liệu |
| One Cassandra node unavailable | CL/failure semantics được giải thích |
| Redis power-loss-like restart trên test | RDB/AOF recovery quan sát, không suy đoán |
| GSI throttle DynamoDB | Retry đúng error, không storm |
| Neo4j uniqueness conflict | Không âm thầm bỏ invariant |
| Compaction backlog | Sustained throughput được đo đủ dài |
| Search bulk partial failures | Có per-item status, không bỏ record |
| ClickHouse async flush delay | ACK và visibility được tách riêng |
| Index build dưới tải | Có headroom/rollback |
| Disk sát ngưỡng đầy ở môi trường cô lập | Có cảnh báo/admission, dừng test an toàn |

Không gây lỗi trên production khi chưa được phép. Ghi rõ **failure model được thử**, không suy test một node crash chứng minh safety với multi-region disaster.

### Phần G — Bài toán tính toán

Một hệ nhận 5.000 Orders/s, payload trung bình 2 KiB và measured **cluster WA=6** trong interval đủ dài.

1. Tính logical ingest MiB/s.
2. Tính physical storage writes MiB/s toàn cluster.
3. Vì sao không thể quy thẳng tổng bytes/s đó cho mỗi node?
4. Nếu peak tăng bốn lần trong 10 phút, còn các chỉ số nào phải đo ngoài disk throughput?
5. Nếu thêm hai GSIs, vì sao không thể lấy số bytes nhân thêm đúng ba lần để dự đoán?
6. Khi xóa secondary index làm read p99 tăng, kết quả write benchmark có đủ quyết định không?
7. Nếu w:1 ACK nhanh hơn majority nhưng failover làm mất một số acknowledged orders, run nào phù hợp business RPO chặt hơn?
8. Vì sao một request timeout không được tự tính là permanently rejected?

Đáp án cho hai bước tính số:

~~~text
Logical throughput:
  5.000 × 2 KiB = 10.000 KiB/s ≈ 9,77 MiB/s

Cluster physical writes:
  9,77 × 6 ≈ 58,6 MiB/s
~~~

Những câu còn lại yêu cầu giải thích topology, backlog/recovery, index entry sizes và correctness chứ không chỉ số học.

### Phần H — Nghiệm thu

| Hạng mục | Bằng chứng |
|---|---|
| Test reproducibility | Manifest, seed, config hashes |
| Write amplification | Local/cluster scope và measured bytes |
| Index costs | A/B metrics, query plan/read impact |
| Replication | RF, lag, replica ACK thresholds |
| Durability | Journal/commitlog/ACK semantics có ghi rõ |
| Throughput | Distinct successful business writes/s |
| Latency | p50/p95/p99 và timeouts |
| Background work | Compaction/merge/rewrite/recovery metrics |
| Correctness | Expected IDs vs actual IDs/version/hash |
| Retry | Idempotent unknown resolution |
| Cost | Storage, network, capacity units |
| Failure model | Controlled fault và recovery evidence |
| Decision | RPO/RTO/SLO fit, trade-off/rollback plan |

**Tiêu chí đạt:** có ít nhất một kết luận được chứng minh bằng A/B data, không làm sai số lượng business records, có explanation cho cost của index và durability threshold, và đưa ra recommendation phù hợp yêu cầu dữ liệu thay vì chỉ ghi TPS cao nhất.

## 31. Câu hỏi tự đánh giá

1. Vì sao một <code>save()</code> Java có thể sinh nhiều disk writes?
2. Write latency khác write throughput thế nào?
3. Write amplification đo ở một node khác ở toàn cluster ra sao?
4. Storage amplification khác write amplification thế nào?
5. Vì sao không thể nhân số indexes × RF để ra physical bytes chính xác?
6. Một insert document có thể cập nhật bao nhiêu index entries?
7. Một update field không indexed có nhất thiết update mọi index không?
8. Unique index có vai trò correctness nào ngoài hiệu năng đọc?
9. Multikey/array index có thể tăng write amplification thế nào?
10. TTL deletion có tạo background work không?
11. B-tree và LSM khác write path theo nguyên tắc nào?
12. Vì sao LSM ghi nhanh ban đầu nhưng chậm khi compaction backlog?
13. Tombstones ảnh hưởng đọc/ghi và retention thế nào?
14. Replication factor có cùng nghĩa write concern không?
15. Thêm replica có tự tăng leader write throughput không?
16. Replica lag ảnh hưởng failover/RPO thế nào?
17. ACK <code>w:1</code> và ACK majority của MongoDB khác nhau ra sao?
18. MongoDB <code>j:true</code> yêu cầu gì?
19. <code>wtimeout</code> có chứng minh operation đã rollback không?
20. Vì sao majority ACK không thay thế backup?
21. Một write ACK có bảo đảm secondary read luôn thấy ngay không?
22. MongoDB journal và oplog có cùng vai trò không?
23. Khi một compound index được thêm, inserts và updates status thay đổi thế nào?
24. Vì sao MongoDB sharding có thể gặp hot shard?
25. Cassandra commit log, memtable và SSTables thuộc các giai đoạn nào?
26. Cassandra LOCAL_QUORUM với local RF=3 thường cần bao nhiêu ACK?
27. Consistency level có tự bảo đảm fsync trên mọi replica không?
28. LWT có chi phí coordination gì để đổi lấy invariant?
29. Vì sao Cassandra BATCH không phải giải pháp bulk throughput mọi partition?
30. Redis RDB snapshot khác AOF về loss window như thế nào?
31. Redis AOF <code>everysec</code> có bảo đảm chính xác mất tối đa một giây trong mọi sự cố không?
32. Redis AOF rewrite có những chi phí nền nào?
33. Redis WAIT có nghĩa các replicas đã fsync chưa?
34. Khi dùng WAIT, vì sao connection scope của Redis client quan trọng?
35. Neo4j MERGE cần uniqueness constraint để giải quyết vấn đề gì?
36. Neo4j transaction có rollback side effect bên Redis không?
37. DynamoDB GSI projection làm write capacity và storage thay đổi thế nào?
38. Vì sao DynamoDB Query/access patterns ảnh hưởng số GSIs nên tạo?
39. BatchWriteItem có tương đương TransactWriteItems không?
40. DynamoDB on-demand có loại bỏ throttling/hot partition không?
41. Search refresh khác translog durability thế nào?
42. Vì sao bulk indexing HTTP 200 vẫn cần kiểm tra individual outcomes?
43. ClickHouse MergeTree many small inserts gây chi phí gì?
44. Async insert ACK có luôn nghĩa dữ liệu đã durable trên disk không?
45. TSDB point collision có thể làm count logical events sai thế nào?
46. Vì sao benchmark 60 giây chưa phản ánh sustained throughput?
47. Closed-loop load generator có thể che queueing latency ra sao?
48. Nếu một request timeout sau commit, Java nên dùng identity/postcondition nào để reconcile?
49. Khi làm capacity sizing, vì sao phải tính cả compaction/replication backlog sau burst?
50. Để quyết định giảm index hoặc thay write concern, cần bằng chứng nào về **write throughput, read latency, RPO/RTO và dữ liệu thực sự được giữ lại**?

**Kết luận:** Một lệnh ghi NoSQL có thể kéo theo cập nhật nhiều chỉ mục, logging/journaling, replication, quorum coordination và công việc nền như compaction/segment merge. Chi phí này không thể suy chính xác chỉ từ số bản sao hay số indexes; phải đo cùng data model, workload và failure policy. MongoDB, Redis, Cassandra, Neo4j, DynamoDB và các kho search/time-series có những đường đi và cam kết ACK/durability khác nhau. Tối ưu đúng không phải luôn chọn cấu hình ACK nhanh nhất, mà là tìm **throughput bền vững với p99, chi phí và mức bảo đảm mất dữ liệu phù hợp nghiệp vụ**, đồng thời giữ idempotency, per-record reconciliation, backup/restore và kiểm thử failover có thể kiểm chứng.
