# So sánh consistency, latency và khả năng mở rộng của NoSQL

Trong hệ thống thương mại điện tử, màn hình danh sách sản phẩm có thể hiển thị giá được cache cách đây vài giây mà vẫn chấp nhận được. Nhưng một thao tác **trừ tồn kho**, **ghi nhận thanh toán** hoặc **xác nhận trạng thái đơn hàng** không thể dựa vào một bản sao dữ liệu cũ nếu điều đó dẫn tới bán vượt số lượng hay thu tiền hai lần. Cùng một ứng dụng có thể cần **đọc cực nhanh**, **độ nhất quán cao** và **khả năng xử lý hàng triệu request**, nhưng ba yêu cầu này thường tạo ra các đánh đổi về độ trễ, khả dụng, chi phí và mức độ phức tạp.

**NoSQL** không phải một cơ sở dữ liệu hay một mức consistency duy nhất. Trên **Alibaba Cloud**, các dịch vụ như **Tair (Redis OSS-compatible)**, **Tablestore**, **ApsaraDB for MongoDB**, **Lindorm** và các công cụ tìm kiếm/index có kiến trúc và hợp đồng đọc/ghi khác nhau. Thậm chí **trong cùng một dịch vụ**, read từ primary, secondary, index bất đồng bộ hay replica khác region có thể đưa ra kết quả khác nhau ngay sau khi ghi thành công.

Bài thuộc chương **Cache và cơ sở dữ liệu NoSQL** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn thiết kế và vận hành ứng dụng Alibaba Cloud từ RAM, VPC, ECS, OSS, cơ sở dữ liệu đến ACK, serverless và sự kiện, với yêu cầu an toàn, có khả năng mở rộng, được giám sát và kiểm soát chi phí. Ví dụ xuyên suốt là **product catalog**, **inventory reservation**, **cart/session**, **order status**, **search index** và **multi-region user profile**.

> **Mốc tài liệu: 29/11/2026.** Cách đặt tên sản phẩm, edition, mode đọc/ghi, quota và cơ chế replica có thể đổi. Các ví dụ độ trễ là **giá trị giả lập để giảng dạy**, không phải benchmark cam kết của Alibaba Cloud. Một tính năng chỉ được gọi là “strong” ở đúng **phạm vi được tài liệu bảo đảm**: object/row, primary, secondary index, transaction, shard hoặc cross-region replication. Không suy diễn guarantee cấp hệ thống từ một tính năng đơn lẻ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **linearizability**, **read-your-writes**, **monotonic reads**, **causal consistency**, **eventual consistency**, **bounded staleness**, **transaction isolation** và **durability**.
2. Giải thích chính xác **CAP** khi có network partition và ý nghĩa **PACELC** về độ trễ/consistency ở trạng thái bình thường.
3. Đọc p50/p95/p99 latency, phân tích **network + queueing + data access + replication/index visibility**, tránh chỉ đo trung bình.
4. So sánh consistency path của **Tair Redis primary/replica**, **MongoDB read/write concern**, **Tablestore local/global index**, **Lindorm cross-zone** và **Tablestore Global Table**.
5. Thiết kế primary key, shard/partition key, routing, tránh **hot keys**, **hot partitions**, **large keys** và fan-out queries.
6. Chọn giải pháp **cache-aside**, TTL/invalidation, read-after-write routing, optimistic concurrency, idempotency và outbox/CDC.
7. Tính khả năng chịu tải bằng **RPS, concurrency, miss rate, shard utilization, replication lag** và p99.
8. Lập load/consistency test phân biệt **freshness**, **correctness**, **availability** và **recovery**.
9. So sánh TCO: instance/shard capacity, read/write units, storage/index, cross-region replication, monitoring và chi phí vận hành.
10. Đề xuất kiến trúc NoSQL/RDS hợp lý cho từng nghiệp vụ mà **không làm mất tính đúng đắn của dữ liệu cốt lõi**.

## 2. Consistency, latency và scalability là ba trục khác nhau

| Trục | Câu hỏi kỹ thuật | Ví dụ |
|---|---|---|
| **Consistency** | Một read sau một write nhìn thấy phiên bản nào? | User vừa đổi email, read từ replica có còn email cũ? |
| **Latency** | Từ khi client gửi request đến khi nhận response mất bao lâu? | p99 GET cart phải dưới 80 ms |
| **Scalability** | Tải/dung lượng tăng 10 lần có cần đổi kiến trúc không? | 50.000 RPS, 4 TiB data, 5.000 writes/s |
| **Availability** | Khi node/zone/region lỗi, request còn thành công không? | Primary failover, temporary 5xx |
| **Durability** | Dữ liệu đã ACK có được lưu phục hồi sau crash không? | Async replica chưa nhận write trước failover |
| **Isolation/atomicity** | Transaction đồng thời tác động nhau thế nào? | Hai checkout cùng decrement inventory |
| **Freshness** | Kết quả cách bản ghi mới nhất bao lâu? | Search catalog chậm index 2 giây |
| **Cost** | Mức độ nhất quán và RPS được mua bằng những tài nguyên nào? | Read replicas, shards, cross-region traffic |

Không có quy tắc chung “strong consistency luôn chậm” hoặc “eventual luôn nhanh” ở mọi workload: truy cập một primary cùng VPC đôi khi vừa nhanh vừa bảo đảm read-after-write, trong khi query eventual phải fan-out nhiều shards vẫn có thể chậm. Phải đo **đúng đường dữ liệu và điều kiện lỗi**.

### Các tầng tạo ra kết quả cũ

~~~mermaid
flowchart LR
  U["Client"] --> C["Application cache / Tair"]
  C --> P["Primary data model"]
  P -. "Async replication" .-> R["Read replica / remote region"]
  P -. "Async indexing" .-> I["Search / global secondary index"]
  U -. "Read path" .-> R
  U -. "Search path" .-> I
~~~

Độ mới của kết quả phụ thuộc vị trí query:

- **Cache** có thể giữ bản cũ đến TTL hoặc invalidation.
- **Read replica** có thể nhận dữ liệu muộn nếu replication async.
- **Secondary/search index** có thể cập nhật muộn dù base table đã ghi xong.
- **Cross-region replica** chịu thêm replication delay và giải quyết xung đột.
- **Ứng dụng** có thể dùng state cũ trong process hoặc response cache ngay cả khi database chính đã mới.

**Tìm ra đường đọc** là bước đầu tiên khi phân tích một bug dữ liệu “lúc đúng, lúc sai”.

## 3. Từ strong tới eventual: định nghĩa đúng phạm vi

### 3.1. Linearizability — nhất quán theo thời gian thực

Một object/record là **linearizable** nếu mỗi operation có thể được xem như xảy ra tại một thời điểm giữa request và response, và thứ tự các operation **không được trái với thứ tự thời gian thực**.

Ví dụ: write `x=20` đã **thành công và trả ACK** ở T1; client B **bắt đầu read sau T1** thì read phải thấy `20` hoặc một giá trị mới hơn do write khác, không thể hợp lệ trả `x=10` chỉ vì đọc replica cũ.

**Lưu ý phạm vi:** linearizable read/write của **một key** không đồng nghĩa có **multi-key serializable transactions**. Nghiệp vụ chuyển tiền giữa hai tài khoản cần atomicity và isolation ở phạm vi cả transaction; không thể tự suy từ GET/SET của từng key.

### 3.2. Strong consistency trong tài liệu sản phẩm

Từ “strong” có thể chỉ:

- Read-after-write ngay trên **một primary partition**.
- Đồng bộ **base table với local secondary index**.
- Consensus replication trên một table/partition.
- Read concern `linearizable` trên MongoDB primary với điều kiện phù hợp.

Không mặc định mọi kiểu query, index, read preference và region đều có cùng bảo đảm. Cần yêu cầu tài liệu trả lời: **strong với cái gì, khi đọc ở đâu, sau loại write ACK nào, trong failover ra sao?**

### 3.3. Eventual consistency

Sau một write, các bản sao có thể tạm thời khác nhau. Nếu không còn write mới và hệ thống tiếp tục đồng bộ thành công, chúng **cuối cùng hội tụ**. Eventual consistency **không cam kết một khoảng staleness tối đa** nếu không có SLA phụ thêm.

~~~mermaid
sequenceDiagram
  participant Client
  participant Primary
  participant Replica
  Client->>Primary: SET profile.email = new@example.test
  Primary-->>Client: OK
  Client->>Replica: GET profile.email
  Replica-->>Client: old@example.test (replication lag)
  Primary-->>Replica: Async replication
  Client->>Replica: GET profile.email
  Replica-->>Client: new@example.test
~~~

**Eventual không có nghĩa dữ liệu phải sai trong X mili giây**; ở trạng thái bình thường thường có thể rất nhanh. Nó cũng không có nghĩa khi mạng partition lâu thì vẫn hội tụ ngay.

### 3.4. Các bảo đảm hướng client

| Mô hình | Ý nghĩa | Trường hợp |
|---|---|---|
| **Read-your-writes** | Client đã ghi thì các read tiếp theo của chính client phải thấy bản ghi mới hoặc mới hơn | Sau khi đổi địa chỉ giao hàng |
| **Monotonic reads** | Một client đã thấy version 8 thì không quay về version 7 | App đọc từ nhiều replicas |
| **Monotonic writes** | Các writes của một client được áp đúng thứ tự | Cập nhật trạng thái tuần tự |
| **Causal consistency** | Quan hệ nhân–quả (A dẫn đến B) được bảo toàn | Bình luận phải thấy bài viết gốc |
| **Bounded staleness** | Cho phép cũ nhưng có giới hạn độ trễ/phiên bản được xác định | Dashboard chấp nhận trễ tối đa 5 giây |
| **Eventual consistency** | Cuối cùng hội tụ nếu điều kiện phù hợp | Search index, multi-region replica |
| **Linearizable** | Tuân theo thứ tự thời gian thực cho phạm vi được bảo đảm | Inventory read-modify-write đúng đắn |

Một hệ **eventually consistent** có thể triển khai riêng read-your-writes nhờ **session token, version fencing hoặc pin đọc primary**. Nhưng đó là **một giao thức ứng dụng**, không phải tự động xuất hiện ở mọi cache/replica.

### 3.5. Consistency không phải durability hoặc transaction isolation

**Write ACK** có thể chỉ nghĩa primary đã nhận write, không nghĩa mọi replica đã persist. **ReadConcern majority** trong MongoDB không đồng nghĩa linearizable cho mọi read; **WriteConcern majority** tăng bảo đảm replication trước ACK nhưng không tự giải quyết multi-document atomicity hay tính đúng của một business invariant.

Phân biệt:

- **Durability:** dữ liệu không mất sau sự cố thuộc phạm vi guarantee.
- **Atomicity:** các thay đổi trong transaction thành công cùng nhau hoặc không.
- **Isolation:** transaction đồng thời quan sát nhau ở mức nào.
- **Consistency (distributed):** các client/replica quan sát write theo thứ tự và độ mới nào.

Không dùng từ “ACID” hoặc “CAP” thay cho mô tả thật của API/transaction.

## 4. CAP và PACELC: hiểu trade-off, không chọn “2 trong 3”

### 4.1. CAP khi xảy ra network partition

Trong điều kiện **network partition**, một hệ phân tán không thể vừa bảo đảm mọi request được phục vụ thành công (**availability theo định nghĩa CAP**) vừa bảo đảm read/write linearizability (**consistency theo CAP**):

- **Chọn tính đúng đắn của dữ liệu:** một số request bị từ chối/chờ khi không có quorum hoặc primary.
- **Chọn tiếp tục phục vụ tại hai phía:** có thể trả dữ liệu cũ hoặc nhận writes phải giải quyết conflict về sau.

**Partition tolerance không phải checkbox tùy ý bỏ đi** trên hệ trải qua nhiều node/zone: mạng có thể phân mảnh. CAP **không phải câu “hệ DB chọn bất kỳ hai C/A/P”** trong mọi trạng thái.

### 4.2. PACELC nói về thời gian bình thường

PACELC đặt thêm câu hỏi: khi **không** có partition (Else), hệ có ưu tiên **Latency (L)** hay **Consistency (C)**? Ví dụ read từ secondary gần client có thể giảm đường truyền nhưng stale; đọc primary/quorum có thể thêm network round trips và quorum wait.

Tuy nhiên **không gán nhãn CP/AP/PACELC tuyệt đối** cho từng Alibaba Cloud product: read preference, read/write concern, region, replication và transaction có thể thay đổi hành vi. Phân tích ở **operation path** thay vì logo dịch vụ.

### 4.3. Failover là thời điểm phải kiểm tra

Một write ACK trước khi replica nhận có thể bị mất khi primary chết nếu cơ chế replication không đủ bảo đảm. Trái lại, một hệ đợi quorum có thể không nhận write khi không có đa số. Thiết kế cần biết:

1. Write ACK được trả sau **bao nhiêu replica**, có persist disk/WAL không?
2. Trong failover, client có thể đọc **stale state** không?
3. Có thể xảy ra **write rollback** sau election không?
4. SDK/client retry gây **duplicate writes** không?
5. Rejoin sau partition xử lý **conflict** theo quy tắc nào?

## 5. Latency: đo p50/p95/p99, đừng chỉ đọc average

### 5.1. Thời gian response gồm nhiều tầng

\[
L_{\mathrm{end-to-end}} =
L_{\mathrm{network}}+
L_{\mathrm{queue}}+
L_{\mathrm{processing}}+
L_{\mathrm{replication/quorum}}+
L_{\mathrm{serialization}}+
L_{\mathrm{client}}
\]

Đây là mô hình cộng gần đúng, từng thành phần có thể chồng lên nhau tùy implementation. Với NoSQL:

- **Network RTT:** cross-zone/region, TLS, proxy, NAT, hop.
- **Server queue:** QPS quá cao, single hot shard, request fan-out.
- **Processing:** query scan, index lookup, large document/key, serialization.
- **Consistency path:** primary routing, synchronous index/quorum, read concern.
- **Client:** pool quá nhỏ/lớn, JVM GC, retries và DNS.
- **Storage:** disk IOPS, write amplification, compaction và cache misses.

### 5.2. Định nghĩa percentile

| Metric | Diễn giải |
|---|---|
| **p50** | 50% operations được hoàn thành không chậm hơn ngưỡng này |
| **p95** | 95% hoàn thành ở hoặc dưới ngưỡng; 5% chậm hơn |
| **p99** | 99% hoàn thành ở hoặc dưới ngưỡng; 1% chậm hơn |
| **p99.9** | 99,9% hoàn thành không chậm hơn ngưỡng |

**Số giả lập:** trong 100.000 GET catalog, p50=3 ms, p95=14 ms, p99=85 ms. Trung bình có thể chỉ 6 ms nhưng **1.000 requests** thuộc 1% chậm nhất có thể trải qua độ trễ **từ khoảng 85 ms trở lên**. Với checkout nhiều bước, các phần đuôi này có thể ảnh hưởng trực tiếp SLO.

### 5.3. Tail amplification trong request fan-out

Nếu API gọi **10 shard/services độc lập** và mỗi thành phần có xác suất 1% vượt ngưỡng p99 của chính nó, thì xác suất có **ít nhất một** thành phần vượt ngưỡng khoảng:

\[
P(\text{at least one slow})=1-0.99^{10}\approx 9.56\%
\]

Đây là phép minh họa **với giả định độc lập và cùng threshold**, không phải công thức chính xác p99 của request khi các latency cộng/đồng thời khác nhau. Kết luận thực tế: **fan-out nhiều shard có thể tăng tail latency mạnh** ngay cả khi mỗi shard tương đối nhanh.

### 5.4. Queueing và saturation

Với arrival rate `λ` và average service time `W`:

\[
C \approx \lambda W
\]

Ở workload ổn định, 8.000 requests/s × 0,004 s = **32 concurrent requests** trung bình. Nhưng nếu một shard nóng xử lý 90% load, toàn hệ có thể rảnh 50% CPU mà shard đó vẫn nghẽn.

**CPU thấp toàn cluster không chứng minh không có bottleneck.** Đo **per-shard QPS, per-node CPU, p99, connection count, memory, compaction, partition splits và queue depth**.

## 6. Khả năng mở rộng: scale up, scale out và partition key

### 6.1. Scale-up

Tăng CPU/RAM/disk/bandwidth của **một node/instance**. Dễ triển khai, có thể cải thiện hot set và single-key throughput nhưng có giới hạn cấu hình. Một **single shard** không biến thành phân tán chỉ vì tăng memory.

### 6.2. Scale-out

Thêm shard/partition/nodes để chia dữ liệu và load. Tăng storage/QPS tổng **nếu khóa được phân bổ đều** và request có thể route đến shard tương ứng. Có chi phí:

- Rebalance/migration; tăng latency trong quá trình di chuyển.
- Thêm network/proxy/metadata requests.
- Cross-shard query/transaction và fan-out.
- Phân phối keys không đều; hot shard vẫn chậm.
- Replication hoặc index fan-out cũng tốn tài nguyên.

### 6.3. Đặt partition/shard key đúng

| Key | Kết quả thường gặp | Đánh giá |
|---|---|---|
| `created_at` tăng tuyến tính | Writes mới vào cùng range/shard | Dễ tạo **write hotspot** |
| `tenant_id` khi có “siêu tenant” | Một tenant chiếm phần lớn load | Dữ liệu lệch |
| `hash(user_id)` với cardinality cao | Phân tán đồng đều point reads/writes | Không thuận cho range query theo thời gian |
| `tenant_id + bucket/hash` | Giảm hot tenant nếu query design theo bucket | Tăng fan-out khi tổng hợp |
| `order_id` ngẫu nhiên/ULID đã kiểm tra phân bố | Tốt cho lookup theo ID | Truy vấn theo user cần index khác |
| `product_id` cho inventory của flash sale | Một key cực nóng, khó scale ngang | Cần serialization/partitioned reservations ở tầng nghiệp vụ |

**Hashing không xóa được hot key**: hàng triệu request cho **cùng một key** vẫn đi vào cùng shard. Phải xử lý ở kiến trúc cache, aggregation, admission control hoặc phân rã logic dữ liệu nếu an toàn.

### 6.4. Read replicas khác shards

- **Shard:** chia **tập dữ liệu** và phân bổ workload; mở rộng dung lượng và số keys có thể xử lý.
- **Read replica:** chứa bản sao dữ liệu, phục vụ read khi kiến trúc cho phép; không tăng write capacity của primary.
- **HA standby replica:** chỉ dùng failover, **không nhất thiết phục vụ reads**.

Không gộp ba khái niệm này rồi tuyên bố “thêm 3 replicas = ghi nhanh gấp 4”.

## 7. Tair (Redis OSS-compatible): cache nhanh và giới hạn consistency

### 7.1. Các kiến trúc Tair

Theo tài liệu Tair năm 2026, dịch vụ có **standard**, **cluster** và **read/write splitting** tùy edition/mode:

| Kiến trúc | Đường dữ liệu | Mục tiêu | Rủi ro cần quản trị |
|---|---|---|---|
| **Standard master-replica** | Primary nhận đọc/ghi; HA replica standby | Cache/session thông dụng, failover | Single-shard limit, async replica lag |
| **Cluster** | Keys phân bổ vào nhiều shards, mỗi shard có master/replica | Mở rộng capacity và aggregate QPS | Hot keys, multi-key cross-slot, rebalance |
| **Read/write splitting** | Primary nhận writes, các read replicas có thể phục vụ reads | Read-heavy workload | Stale replica reads, routing/proxy, lag |
| **Proxy mode** | Client qua proxy route đến shard | Dễ cấu hình client, tính năng proxy | Thêm hop/overhead, proxy capacity |
| **Direct connection** | Client cluster-aware đi tới shards | Ít proxy hops | Client phải xử lý topology/MOVED/ASK |

**Điểm khác biệt thực tế:** trong standard HA hoặc cluster HA mặc định, **replica chỉ để failover**, không tự phục vụ read. Chỉ khi **read/write splitting** được bật và edition/mode hỗ trợ, các read replicas mới tham gia phục vụ read. Đây không phải suy đoán từ tên “replica”.

### 7.2. Tair replication mặc định bất đồng bộ

Tài liệu Alibaba Cloud **30/03/2026** nêu primary **ACK write trước**, sau đó replicate tới secondary **asynchronously**. Secondary có thể chậm hơn và trở thành eventually consistent. Khi failover trước khi replication hoàn thành, các write đã ACK trên primary **có thể không có trên replica mới** tùy độ trễ/trạng thái.

~~~mermaid
sequenceDiagram
  participant App
  participant Primary as Tair primary
  participant Replica as Tair replica
  App->>Primary: SET cart:u1 = version8
  Primary-->>App: OK
  Note over Primary,Replica: Async replication chưa hoàn tất
  App->>Replica: GET cart:u1 (khi read splitting bật)
  Replica-->>App: version7 (stale)
  Primary-->>Replica: Replicate version8
  App->>Replica: GET cart:u1
  Replica-->>App: version8
~~~

Không dùng Tair HA replica **như thể đồng bộ quorum commit** để đảm bảo correctness của **số dư tiền hoặc tồn kho**. Nếu cần quyết định thương mại không được sai, đặt **nguồn dữ liệu authoritative** tại hệ có transaction/conditional write phù hợp, ví dụ RDS/Tablestore theo phạm vi bảo đảm, và dùng Tair làm cache/hot read layer.

### 7.3. Vấn đề hot keys và big keys

- **Hot key:** sản phẩm flash sale có cùng key `stock:sku-999` bị hàng chục nghìn clients GET/DECR.
- **Big key:** một key là hash/list chứa hàng triệu fields/items, dễ gây **blocking, serialization, network saturation hoặc eviction**.
- **Cache breakdown:** key nóng hết TTL, request cùng lúc miss và đánh vào RDS.
- **Cache penetration:** liên tục query keys không tồn tại.
- **Cache avalanche:** nhiều keys cùng hết TTL hoặc instance fail làm miss hàng loạt.

Điều trị: key design, TTL jitter, request coalescing/single-flight, local tiny cache, prewarming, negative caching hợp lý, circuit breakers, rate limiting và distributed admission control. **Không tăng shard số lượng một cách mù quáng** nếu chỉ có một key chịu toàn bộ load.

### 7.4. Tair không phải transaction DB thay thế mặc định

Redis có các primitive atomic theo **một node/shard** như `INCR`, `SET NX` và Lua script theo điều kiện của Redis Cluster. Nhưng:

1. Atomic trong memory trên một primary không tự đồng nghĩa **durable across failover**.
2. Lua/multi-key operations có ràng buộc **same hash slot** trong cluster.
3. Distributed lock dựa Redis có thể hết TTL trong khi worker cũ vẫn chạy; cần **fencing token** nếu tác động tới hệ thống cần correctness.
4. Không coi TTL là business retention guarantee.
5. Chi phí memory/replicas và eviction behavior cần được giám sát.

### 7.5. Lệnh quan sát Tair/Redis an toàn

~~~bash
# Chỉ dùng endpoint LAB/private; LAB_REDIS_HOST phải được cấu hình trước.
# Ví dụ dùng REDISCLI_AUTH được nạp an toàn từ secret provider khi cần auth.
# Không đưa password vào command line hoặc tài liệu công khai.
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls PING
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls INFO replication
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls INFO stats
redis-cli -h "$LAB_REDIS_HOST" -p "${LAB_REDIS_PORT:-6379}" --tls INFO memory

# INFO cho thấy counters, role, replication; không phải test chaos.
# Chỉ chạy khi mode TLS/ACL thực tế cho phép. Không chạy FLUSHALL/KEYS *.
~~~

Thực tế Tair/Redis endpoint, TLS, auth, lệnh INFO được phép và CLI version phụ thuộc sản phẩm; trong **production chỉ chạy read-only qua Console** nếu policy vận hành không cho truy cập CLI.

## 8. ApsaraDB for MongoDB: consistency là lựa chọn của từng operation

MongoDB replica set có **primary**, **secondaries**, **write concern**, **read concern**, **read preference** và **sessions**. Những khái niệm này liên quan nhưng không đồng nhất.

### 8.1. Read preference

| Mode | Đường đọc | Đánh đổi |
|---|---|---|
| `primary` | Primary (mặc định) | Dữ liệu mới hơn, primary chịu read load |
| `primaryPreferred` | Primary, fallback secondary | Khi failover có thể đọc bản cũ |
| `secondary` | Chỉ secondaries | Scale reads, có thể stale và fail khi không có secondary |
| `secondaryPreferred` | Secondary, fallback primary | Đọc nhanh/gần hơn nhưng stale |
| `nearest` | Node có network latency thấp | Độ trễ thấp hơn, không mặc định dữ liệu mới nhất |

**Read preference** chọn nơi đọc; **read concern** định nghĩa yêu cầu consistency/durability visibility. Chỉ thay read preference sang primary **không đủ** để chứng minh linearizable reads với mọi mức concern và failover.

### 8.2. Read concern

| Read concern | Ý nghĩa cần ghi nhớ |
|---|---|
| `local` | Thấy dữ liệu local node; có thể đọc dữ liệu về sau bị rollback |
| `available` | Ưu tiên availability trong vài topology, có thể đọc orphaned data |
| `majority` | Chỉ dữ liệu được majority xác nhận; tăng bảo đảm chống rollback nhưng không đồng nghĩa linearizable |
| `linearizable` | Strongest real-time read trên **primary**, có yêu cầu/quorum check và thêm latency |
| `snapshot` | Snapshot nhất quán theo thời điểm trong transaction/khả năng được hỗ trợ |

Alibaba Cloud khuyến nghị kết hợp **linearizable với `maxTimeMS`** phù hợp để tránh read treo khi mất quorum.

### 8.3. Write concern

| Write concern | ACK khi nào? | Đánh đổi |
|---|---|---|
| `w:1` | Primary ACK sau write theo semantics | Thấp latency, nguy cơ rollback nếu primary failover |
| `w:"majority"` | Đợi majority acknowledgments | Giảm nguy cơ mất ACKed write, latency cao hơn |
| `j:true` | Journal acknowledgement theo điều kiện | Tăng durability, có overhead |
| `wtimeoutMS` | Hạn thời gian chờ mức ACK mong muốn | Timeout **không có nghĩa write chắc chắn thất bại** |

Ví dụ Java driver/CLI cần pin readConcern/readPreference/writeConcern theo nghiệp vụ; **không áp cùng một mức cho toàn bộ collection** nếu hệ thống có cả logging và thanh toán.

### 8.4. Kết hợp để có read-your-writes

Với một request cần thấy dữ liệu vừa ghi:

1. Ghi vào primary theo **writeConcern đã chọn**.
2. Dùng **causally consistent session** hoặc đọc **primary** trong điều kiện được hướng dẫn.
3. Chọn **readConcern majority** khi sử dụng causal session và majority write để bảo vệ causal guarantees theo tài liệu.
4. Khi cần real-time strict read trên primary dùng **linearizable readConcern** với deadline hợp lý.
5. Không đọc `secondaryPreferred` rồi khi thấy email cũ lại coi MongoDB đã mất write.

### 8.5. Ví dụ MongoDB query chỉ đọc

~~~javascript
// Chạy trên database LAB, chỉ đọc. Tránh in credential/PII.
db.runCommand({ hello: 1 });
db.orders.find({ customerId: "demo-u1" }).limit(5);

// Mô tả query sau khi client cấu hình readPreference/Concern.
// Không dùng rs.reconfig(), stepDown() hoặc drop() trong bài.
~~~

### 8.6. Sharded cluster

ApsaraDB for MongoDB **sharded cluster** gồm **mongos routers**, **config servers** và **shards** (mỗi shard thường là replica set). Thêm shards mở rộng storage và aggregate throughput, còn `mongos` route request theo shard key.

| Shard key | Ưu | Nhược |
|---|---|---|
| **Range** | Range queries trên key hiệu quả | Hotspot nếu key monotonic |
| **Hashed** | Phân phối writes đều hơn | Range queries có thể fan-out |
| **Compound** | Thích hợp nhiều chiều query và phân bố | Thiết kế/index phức tạp |

Thiết kế sai shard key có thể khiến scatter-gather, chunk migrations và tail latency tăng. **Sharding không tự cho distributed transaction miễn phí**; transaction cross-shard cần engine support và overhead tương ứng.

## 9. Tablestore: cùng một bảng, consistency tùy read path

**Tablestore** là NoSQL managed trên Alibaba Cloud cho **wide table, time-series và large-scale metadata**. Với data table và secondary/search indexes:

| Đường truy vấn | Đồng bộ | Consistency trong tài liệu | Dùng cho |
|---|---|---|---|
| **Data table primary-key lookup** | Đọc trực tiếp row theo primary key | Xem guarantee của operation/table mode, tránh hiểu nhầm index | Tra cứu ID/metadata |
| **Local secondary index (LSI)** | Cập nhật **đồng bộ** với data table | **Strong consistency** | Query theo thuộc tính với cùng partition key đầu |
| **Global secondary index (GSI)** | Đồng bộ **bất đồng bộ** | **Eventual consistency** | Query linh hoạt theo key khác, scale index |
| **Search index** | Indexing bất đồng bộ | **Eventual consistency**, visibility có độ trễ | Full-text, geo, aggregation, filter phức tạp |
| **Global Table cross-region** | Async replication | **Eventual consistency** và LWW conflicts | Low-latency multi-region reads/writes |

### 9.1. Local và global secondary index

Theo tài liệu Tablestore 2026:

- **LSI:** cột primary key đầu của index **bắt buộc trùng cột primary key đầu của data table**. Ghi table và index đồng bộ nên read index có strong consistency theo phạm vi này.
- **GSI:** cột primary key đầu của index có thể là key khác, nhưng index cập nhật bất đồng bộ. Sau khi write data table, query GSI **có thể chưa thấy bản mới**.
- **Search index:** hỗ trợ full-text, geo, aggregations và query tùy ý nhưng **eventual**, không dùng như nơi xác nhận một transaction vừa ghi.
- Index phụ gây **storage/write amplification** và chi phí truy vấn; local strong thường có các ràng buộc partition key.

~~~mermaid
flowchart LR
  W["PUT order row"] --> BASE["Tablestore data table"]
  BASE -->|"Synchronous"| LSI["Local secondary index: strong"]
  BASE -. "Asynchronous" .-> GSI["Global secondary index: eventual"]
  BASE -. "Index refresh" .-> SEARCH["Search index: eventual"]
  R["Query vừa ghi"] --> BASE
  R --> LSI
  R -. "Có thể chưa thấy" .-> GSI
~~~

### 9.2. Ví dụ thiết kế order index

Base table: primary key `tenant_id, order_id`. Query toàn bộ orders của một tenant theo `created_at` có thể dùng **LSI** nếu cột đầu giữ `tenant_id` theo điều kiện. Query toàn region theo `status` hoặc email người mua có thể cần **GSI/search index** và chấp nhận freshness lag hoặc có cơ chế truy vấn base.

**Không yêu cầu GSI phản ánh write ngay sau ACK** khi nghiệp vụ cần nhất quán tức thì. Sau khi tạo order, API trả **order ID** và màn hình detail có thể truy vấn trực tiếp **base table theo key**, không chuyển qua một search index chưa cập nhật.

### 9.3. Consistency của SQL mapping

Tablestore hỗ trợ SQL mapping với thuộc tính consistency. Khi đặt `strong` theo tài liệu 2026, SQL engine **không chọn search indexes** vì search indexes chỉ eventual. Điều này có thể làm query thay đường thực thi, tăng latency hoặc mất khả năng dùng kế hoạch query mong muốn.

**Đặt strong không phải bật tính năng miễn phí trên mọi query.** Cần xét **index availability, query shape và cost**.

## 10. Lindorm: thiết kế table theo strong hoặc eventual

**Lindorm** là managed multi-model NoSQL phù hợp **wide tables, time-series, search và large-scale data**. Trong triển khai Lindorm wide table **multi-zone**, tài liệu 2026 phân biệt:

- **Strong consistency:** reads/writes đi qua **primary partition**; replicas đồng bộ theo consensus. Có read-after-write theo phạm vi cam kết; failover primary có thời gian promotion.
- **Eventual consistency:** reads/writes có thể đi trên primary/secondary partitions; đồng bộ giữa zones bất đồng bộ, dữ liệu có thể chưa cập nhật ngay. Cho phép dùng zone gần hơn để giảm latency, tăng availability.
- Cấu hình consistency nằm ở **table attributes**, phải xác minh engine/version/multi-zone mode.

Theo tài liệu, **new tables mặc định eventual** trong kịch bản cross-zone được mô tả, nhưng đừng suy ra mọi Lindorm single-zone/table/secondary index đều eventual. Một số kiểu secondary index, operations `Increment`/`CheckAndPut` hoặc index mutation **đòi strong mode**.

### 10.1. Minh họa đường đọc

~~~mermaid
flowchart TD
  CL["App in Zone B"] --> RULE{"Table consistency?"}
  RULE -->|"Strong"| PRI["Route tới primary partition Zone A"]
  RULE -->|"Eventual"| LOC["Read nearest local partition Zone B"]
  PRI --> ACK["Read latest committed theo guarantee"]
  LOC --> STALE["Có thể tạm stale do async replication"]
  PRI -. "Consensus sync" .-> LOC
~~~

### 10.2. Đổi consistency cần precheck

Lindorm SQL có table attribute như `CONSISTENCY` hoặc `CONSISTENCY_TYPE` tùy engine/API. Trước khi đổi:

1. Xác minh đúng **LindormTable version/SQL dialect** và mode multi-zone.
2. Inventory secondary indexes, constraints, data mutation features.
3. Đọc **supported transitions**; sau khi tạo index một số chuyển đổi không được hỗ trợ (ví dụ từ strong trở lại eventual).
4. Đánh giá latency do route primary/quorum, p99 và availability khi zone lỗi.
5. Test trên staging; không chạy ALTER TABLE trên production chỉ để đổi consistency cho lab.

Đọc `strong`/`eventual` trong một tài liệu Lindorm **không được gán trực tiếp** thành yêu cầu consistency của MongoDB readConcern hoặc Tair read replicas; đó là các giao thức và phạm vi khác nhau.

## 11. Multi-region: gần client hơn nhưng phải giải quyết xung đột

**Tablestore Global Table** theo hướng dẫn **09/10/2026** cho phép replicate data tables giữa các regions được hỗ trợ. Các regional replicas dùng **asynchronous replication** và **eventual consistency**. Chế độ:

| Chế độ | Ghi ở đâu? | Trường hợp |
|---|---|---|
| **Active-passive** | Một primary region; secondary read-only trừ khi switchover | DR và mở rộng đọc |
| **Active-active** | Nhiều regions có thể ghi | Geo-local writes, nhưng cần conflict policy |

Tài liệu mô tả concurrent writes được giải quyết bằng **Last Write Wins (LWW)** theo version/timestamp semantics của hệ thống; một write có thể ghi đè write khác. **LWW không phải merge nghiệp vụ** và không tự bảo toàn một số dư tiền, stock counter hay ràng buộc giữa nhiều rows.

~~~mermaid
sequenceDiagram
  participant A as Region A
  participant B as Region B
  participant R as Global Table replicator
  A->>A: Write profile.v = 10
  B->>B: Write profile.v = 11 concurrently
  A->>R: Async replicate 10
  B->>R: Async replicate 11
  R-->>A: Conflict resolution LWW
  R-->>B: Conflict resolution LWW
  Note over A,B: Hội tụ, nhưng một update có thể mất
~~~

### 11.1. Thiết kế tránh lost updates

- **Single writer per business entity** (user/tenant/order) nếu dữ liệu cần correctness.
- Nếu multi-writer thật sự cần, dùng **merge rules/CRDT/operation logs** khi tính năng/nghiệp vụ hỗ trợ.
- **Version/ETag/optimistic concurrency** để phát hiện conflict; không cho “last writer” xóa nhầm update cũ.
- Đánh dấu dữ liệu có khả năng stale trên UI.
- Thiết lập **RPO/RTO và replication lag alerts**; không nói “Global Table luôn đồng bộ dưới X ms” khi tài liệu không cam kết.
- Kiểm tra **regional availability, residency**: Global Table chỉ hỗ trợ các regions được nêu, không tự có cross-country replication.

### 11.2. Đường read theo địa lý

Gửi request sang region gần client có thể giảm **network RTT**, nhưng tăng **staleness** nếu region đó là replica chưa được đồng bộ. Với checkout, route tới **authoritative writer** hoặc cần một cơ chế reconciliation được thiết kế thật. Với trang hồ sơ người dùng hoặc catalog, một vài giây stale có thể chấp nhận nếu UI và nghiệp vụ rõ ràng.

## 12. Search/index là một read model, không phải source of truth

Một **search index** hỗ trợ full-text và filter phức tạp thường được xây từ dữ liệu gốc qua pipeline async. Vì thế:

- PUT object/row success **không bảo đảm search query thấy ngay**.
- Search có thể thiếu một tài liệu vừa tạo, còn hiển thị tài liệu vừa bị xóa hoặc trả một phiên bản chưa cập nhật.
- Khi người dùng click kết quả, read detail từ **data source chính** nếu correctness/security phụ thuộc trạng thái mới nhất.
- Không lấy **search result count** làm số liệu kế toán/checkout chính thức.
- Cần quyền kiểm tra **data source** mỗi lần đọc dữ liệu nhạy cảm; một search index stale có thể giữ document đã thay quyền nếu chưa sync.

**Materialized view/search index khác transactional record.** Tách **command model** (authoritative writes) và **query model** (fast eventual reads) bằng event/outbox/CDC có monitoring.

## 13. Bảng so sánh sản phẩm theo *đường đọc/ghi*

| Alibaba Cloud product/path | Consistency quan trọng | Latency mục tiêu | Scale chủ yếu | Hạn chế cần nhớ |
|---|---|---|---|---|
| **Tair standard primary** | Primary read/write, replica HA async | In-memory low latency, đo theo node | Scale-up, đổi sang cluster khi cần | Single shard, hotkey và failover |
| **Tair read replicas** | Eventual so với master | Read scale, có thể giảm primary pressure | Thêm read replicas | Replication lag, stale reads |
| **Tair cluster** | Primary per shard, async HA | Aggregate high QPS nếu keys đều | Thêm shards | Cross-slot, proxy/direct routing, hot shards |
| **MongoDB primary + majority** | Điều chỉnh read/write concerns; có linearizable read trên primary | Tùy quorum và query | Replica set + indexes | Majority không tự là linearizable |
| **MongoDB secondary read** | Có thể stale | Read distribution/proximity | Read replicas | Ordering, replication lag |
| **MongoDB sharded** | Theo operation + concerns từng shard | Query targeted nhanh hơn scatter-gather | Thêm shards/mongos | Key design và cross-shard cost |
| **Tablestore local index** | **Strong** và sync index | Low-latency indexed key reads | Partitions/capacity | First PK field theo base partition |
| **Tablestore global index** | **Eventual**, async index | Query theo dimension khác | Index storage/partitions | Visibility lag |
| **Tablestore search index** | **Eventual** | Full-text/geo/aggregation | Index shards/capacity | Chậm cập nhật hơn base |
| **Tablestore Global Table** | **Eventual cross-region**, LWW | Geo-local reads/writes | Region replicas | Lost update risk, region restrictions |
| **Lindorm strong table** | Primary route + consensus | Read-after-write theo mode | Partitions/compute nodes | Primary path, failover transition |
| **Lindorm eventual table** | Near replica, async cross-zone | Có thể giảm RTT | Cross-zone reads/writes | Staleness và index/mutation limitations |

Đây là **bảng hướng dẫn**, không phải benchmark hay hợp đồng SLA của từng edition. Những dịch vụ ở tầng khác như **RDS MySQL/PolarDB** vẫn là ứng viên cho **transactional source of truth** khi yêu cầu unique/foreign-key/serializable semantics vượt quá primitive của NoSQL được chọn.

## 14. Case study: product catalog nhanh, inventory phải đúng

Một hệ bán hàng có hai nhu cầu tưởng như giống nhau:

1. Trang catalog hiển thị **giá tham khảo, ảnh và mô tả** với 25.000 GET/s vào giờ cao điểm.
2. Luồng thanh toán phải kiểm tra và **giữ một đơn vị tồn kho** khi flash sale, có thể 5.000 thao tác checkout/s cho một SKU.

Hai đường có hợp đồng correctness khác nhau:

| Tác vụ | Mức stale chấp nhận | Nguồn đọc/ghi đề xuất |
|---|---|---|
| **Catalog list** | Vài giây nếu được công bố | Tair cache, search index, query model |
| **Product detail** | Ngắn, có version/TTL | Cache-aside; RDS/Tablestore detail khi cần |
| **Inventory reservation** | **Không chấp nhận oversell** | Transaction/conditional write trên authoritative store |
| **Order confirmation** | Read-your-writes của order vừa tạo | Read primary hoặc authoritative row theo key |
| **Product search** | Index delay trong giới hạn SLO | Search index eventual, detail validation |
| **User session** | Mất session có thể chấp nhận theo policy | Tair với expiry/backup phù hợp |
| **Financial balance** | Không chấp nhận stale để quyết định charge | Ledger/transaction DB, không dùng cache làm sổ cái |

**Kiến trúc tách Command–Query (CQRS) nhẹ:**

~~~mermaid
flowchart LR
  SHOP["User web / mobile"] --> API["ECS/SAE/ACK API"]
  API -->|"Fast GET catalog"| TAIR["Tair cached products"]
  API -->|"Stock reservation / orders"| RDS["RDS/PolarDB authoritative"]
  API -->|"Read order detail"| BASE["Tablestore base row, hoặc RDS"]
  RDS -. "Outbox / CDC" .-> EV["EventBridge / Message Queue"]
  EV --> UP["Cache invalidation/update projection"]
  UP --> TAIR
  EV --> IDX["Tablestore search index / search service"]
  SHOP -->|"Search/list"| IDX
  RDS --> PAY["Payment/outbox reconciler"]
~~~

**Quyết định quan trọng:** product list có thể stale; **inventory reservation và thanh toán** phải được thực hiện trên nguồn có atomicity/conditional consistency phù hợp. Cache/search chỉ hỗ trợ đọc nhanh, không có quyền xác nhận “còn hàng” cuối cùng.

### 14.1. Ví dụ SQL authoritative để tránh oversell

Trên **RDS MySQL** (hoặc hệ RDBMS transaction phù hợp), trong giao dịch có kiểm soát:

~~~sql
-- Chỉ dùng trong môi trường test được phép ghi.
-- Kiểm tra affected_rows; nếu 0 thì hết hàng hoặc SKU không tồn tại.
UPDATE inventory
SET available = available - 1
WHERE sku_id = 'sku-lab-001'
  AND available >= 1;
~~~

Một câu UPDATE có điều kiện thực hiện atomic trong transaction của RDBMS, giúp ngăn hai checkout cùng trừ tồn kho âm. Nhưng **đặt hàng hoàn chỉnh** còn cần idempotency theo `order_id`, unique constraints và commit/payment reconciliation. Không copy lệnh này lên production khi chưa đánh giá lock contention/timeout và luồng thanh toán.

### 14.2. MongoDB atomic update theo một document

MongoDB có atomicity cho thao tác trên **một document** theo model được hỗ trợ. Ví dụ **mã tham khảo, không thực thi trên production**:

~~~javascript
// Dữ liệu LAB, cần shard key/unique semantics phù hợp.
const reservation = db.inventory.findOneAndUpdate(
  { sku: "sku-lab-001", available: { $gte: 1 } },
  { $inc: { available: -1 } },
  {
    returnDocument: "after",
    writeConcern: { w: "majority", wtimeout: 5000 }
  }
);
// Nếu không match document, xử lý OutOfStock.
// Logic idempotency/order fulfillment phải ở tầng nghiệp vụ.
~~~

**Chú ý:** các tùy chọn driver/shell, transaction, sharding và write concern phải được kiểm tra theo **MongoDB version/client cụ thể**. Với một request sau timeout, **không thể suy ra operation chưa commit**; cần query bằng idempotency key trước khi retry.

## 15. Cache-aside: nhanh nhưng consistency không tự được bảo đảm

### 15.1. Đường đọc thông dụng

~~~mermaid
sequenceDiagram
  participant App
  participant Cache as Tair
  participant DB as RDS authoritative
  App->>Cache: GET catalog:sku123
  alt Hit
    Cache-->>App: JSON value + version
  else Miss
    Cache-->>App: nil
    App->>DB: SELECT product WHERE id=sku123
    DB-->>App: row (version=8)
    App->>Cache: SETEX catalog:sku123 TTL 60 value-v8
  end
  App-->>App: Return catalog
~~~

**Hit rate**:

\[
H=\frac{\text{cache hits}}{\text{cache hits}+\text{cache misses}}
\]

Nếu mỗi cache miss gây một DB read, số DB reads gần bằng:

\[
Q_{\mathrm{DB,read}} \approx Q_{\mathrm{reads}}\times(1-H)
\]

Ví dụ **20.000 reads/s**:

| Hit rate | Cache miss/s | DB reads/s ước lượng |
|---|---:|---:|
| 90% | 2.000 | 2.000 |
| 95% | 1.000 | 1.000 |
| 99% | 200 | 200 |

**Tăng hit rate từ 95% lên 99% giảm 80% backend reads** trong mô hình miss-one-read này, nhưng không nên tăng TTL tùy tiện cho dữ liệu yêu cầu freshness nghiêm ngặt.

### 15.2. Ghi DB trước, invalidation sau

Mẫu thường gặp:

1. App cập nhật **RDS** trong transaction.
2. DB commit.
3. App **DEL cache key** hoặc phát **invalidation event**.
4. Read tiếp theo **cache miss** và fetch DB mới.

**Quan trọng:** nếu bước 3 lỗi, dữ liệu cache có thể stale đến TTL. Nếu yêu cầu bảo đảm phát event sau commit, dùng **transactional outbox** hoặc CDC với retry và monitoring; không giả định hai API DB commit và cache DEL là một transaction phân tán.

### 15.3. Race condition của cache-aside

Hai request có thể giao nhau:

~~~mermaid
sequenceDiagram
  participant Reader
  participant DB
  participant Writer
  participant Tair
  Reader->>Tair: GET product (miss)
  Reader->>DB: SELECT version 7
  DB-->>Reader: v7
  Writer->>DB: UPDATE product version 8; COMMIT
  Writer->>Tair: DEL product
  Reader->>Tair: SETEX product = v7
  Note over Tair: Cache lại giữ version cũ dù DB đã v8
~~~

**Xóa cache sau commit chưa loại hết race này.** Các kỹ thuật giảm rủi ro:

- Short TTL + jitter, cho phép một khoảng stale theo SLA.
- **Versioned cache keys** như `catalog:sku123:v8` và con trỏ version từ nguồn authoritative.
- Atomic conditional update/CAS nếu hệ thống và data model hỗ trợ.
- Delayed re-invalidation **chỉ là mitigation**, không phải bảo đảm tuyệt đối.
- Đưa read-after-write tới **source of truth** thay vì dựa cache.
- Invalidation event có **monotonic version** để consumer cũ không ghi đè projection mới.

### 15.4. Cache stampede và negative caching

Nếu hot key hết TTL khi 2.000 requests/s đang tới, tất cả có thể gọi DB. Cách giảm:

- **Single-flight/request coalescing:** chỉ một worker load nguồn cho cùng key trong thời gian ngắn.
- **Soft TTL + stale-while-revalidate:** phục vụ stale có giới hạn trong khi refresh.
- **TTL jitter:** giảm avalanche do cùng thời điểm hết hạn.
- **Negative caching:** cache kết quả “không tìm thấy” thời gian ngắn để chặn penetration.
- **Rate limit/queue:** tránh nguồn bị quá tải.
- **Hot-key prewarm:** cập nhật dữ liệu phổ biến trước chiến dịch.

Không negative-cache quá lâu những dữ liệu vừa được tạo; user tạo sản phẩm mới có thể không tìm thấy trong thời gian đó.

## 16. Read-your-writes trong kiến trúc có cache/index/replica

Một yêu cầu UI phổ biến: user đổi địa chỉ giao hàng xong phải thấy giá trị mới trên trang ngay.

**Lựa chọn A — Read primary:** sau write trả authoritative ID/version; các read trong phiên hiện tại đi primary/base row. Đơn giản nhưng tăng tải primary.

**Lựa chọn B — Session version token:** API trả `version=42`; read từ replica/index chỉ được trả nếu `observedVersion >= 42`, nếu không retry trên primary hoặc chờ có deadline.

**Lựa chọn C — Optimistic UI:** hiện giá trị user vừa submit, có chỉ báo “đang đồng bộ”; khi backend xác nhận, reconcile. Chỉ phù hợp với dữ liệu có thể chờ, không dùng để xác nhận thanh toán.

**Lựa chọn D — Causally consistent session:** trong MongoDB, dùng session và read/write concerns đúng hợp đồng để đảm bảo causal order.

~~~text
POST /profiles/u7
  Request:  { "displayName": "Minh", "expectedVersion": 41 }
  Response: { "version": 42, "status": "accepted" }

GET /profiles/u7
  Header: X-Min-Data-Version: 42

  If read replica reports version < 42:
    - retry authoritative read; OR
    - bounded wait then return explicit "not yet synchronized";
    - NEVER silently claim version 41 is current if contract forbids it.
~~~

Đây là giao thức **ví dụ do ứng dụng định nghĩa**, không phải built-in HTTP API của Tair/Tablestore. Để cung cấp version monotonic thật sự, cần **version generation** atomic tại nguồn, không dùng timestamp do client tự gửi có thể đảo thứ tự.

## 17. Hot partition, hot key và fan-out: vì sao thêm shard chưa chắc nhanh

### 17.1. Ví dụ skew dữ liệu

Một MongoDB sharded cluster có **8 shards**, tổng 40.000 writes/s. Nếu keys được phân bố đều, mỗi shard khoảng 5.000 writes/s. Nhưng nếu 70% traffic tập trung vào một `tenant_id` và shard key là `tenant_id`, shard của “siêu tenant” gánh **28.000 writes/s** còn bảy shards khác chia 12.000 writes/s.

**Số shard tăng lên 16 vẫn không làm một tenant key tự tản ra** nếu key routing giữ tenant đó ở một shard. Cần xem lại **shard key cardinality, hash buckets, subpartitioning, data placement** và yêu cầu transaction.

### 17.2. Thiết kế hot SKU

Với SKU flash sale, 10.000 checkout/s cùng một key tồn kho cần concurrency control. Có thể:

- **Serialize reservations qua queue** theo SKU và commit từng reservation.
- **Partition allocation** (pre-allocate quota theo region/worker) với tổng cấp phát không vượt inventory authoritative, có reconciliation khi quota chưa dùng.
- **Rate limit trước checkout** và trả trạng thái “đang xếp hàng”.
- **Atomic decrement/conditional update** tại data store authoritative khi thông lượng phù hợp.
- Không dùng **blind cache decrement** và đồng bộ DB async nếu overselling bị cấm.

### 17.3. Fan-out query và index cost

Một query MongoDB có shard key đầy đủ thường được route chính xác; thiếu shard key có thể thành **scatter-gather**. Một search query Tablestore có thể đi qua nhiều index shards. Mỗi query fan-out tạo:

- Tổng số I/O lớn hơn.
- Aggregate p99 chịu shard chậm nhất.
- CPU/merge cost ở router/proxy.
- Không chắc dữ liệu cùng snapshot nếu read operations không có transaction semantics hỗ trợ.

Thiết kế query patterns trước khi chọn shard key và secondary indexes, đừng tạo index mới mỗi khi query chậm mà không tính **write/index amplification**.

## 18. Tính toán capacity, replication lag và chi phí

### 18.1. Sizing workload ở cấp logic

Giả định:

- 30.000 catalog reads/s ở peak.
- Cache hit ratio 96%.
- 3.000 inventory writes/s.
- Một backend primary read trung bình 3 ms, write 5 ms.
- Mỗi write cập nhật một GSI/search projection bất đồng bộ.

Suy ra:

\[
Q_{\mathrm{DB,reads}}=30000(1-0.96)=1200\ \mathrm{reads/s}
\]

\[
Q_{\mathrm{DB,writes}}=3000\ \mathrm{writes/s}
\]

Tổng backend operations **ít nhất khoảng 4.200/s** trong mô hình đơn giản, chưa tính retries, indexes, replication, dashboards, DB writes của checkout và miss nhiều hàng. **Index/write amplification** có thể làm số physical operations cao hơn đáng kể.

Nếu một partition chịu 60% writes, nó gánh 1.800 writes/s, dù trung bình trên 8 partitions chỉ 375 writes/s. Cần benchmark **max per-partition QPS** và distribution, không lấy aggregate total chia bình quân để phê duyệt.

### 18.2. Chỉ số replication lag có hai mặt

- **Time lag:** bao nhiêu milliseconds/seconds giữa last committed source update và replica apply.
- **Operation lag:** replica còn bao nhiêu log entries/bytes chưa replay.

Một hệ có lag **200 ms** ở low traffic có thể chỉ 20 changes, nhưng ở 50.000 writes/s là khoảng **10.000 writes** chưa thấy tại replica nếu tốc độ và metric đo đúng. Ngược lại, operation lag nhỏ nhưng clock skew/measurement khác nhau vẫn cần kiểm chứng.

### 18.3. Bounded staleness SLO

Một SLA ứng dụng có thể quy định:

- 99,9% catalog cache reads không quá **5 giây stale**.
- 99,99% order detail reads sau write phải thấy **new version**.
- Inventory reservation **không bán vượt** trong mọi thử nghiệm concurrency đã được duyệt.
- Multi-region profile hiển thị “syncing” nếu replica lag vượt **2 giây**.
- p99 latency GET catalog dưới **100 ms** trong cùng region.

Để kiểm tra, lưu **write commit timestamp/version tại nguồn** và đo bản version trả về. Không lấy timestamp client không đồng bộ làm bằng chứng tuyệt đối về stale duration.

### 18.4. Lựa chọn mạnh hơn có chi phí gì?

| Trade-off | Tác động có thể có |
|---|---|
| Đọc primary thay replica | Primary CPU/QPS tăng, traffic xa region tăng |
| Majority/quorum writes | Thêm ACK waits, giảm throughput khi thiếu quorum |
| Strong local index | Ghi phải duy trì index sync; ràng buộc partition key |
| Eventual GSI/search | Read/query flexibility nhưng có index lag và storage phí |
| Cross-region active-active | Local write latency thấp hơn, conflict/data reconciliation phức tạp |
| More Tair replicas | Read scale khi mode hỗ trợ, tăng memory/instance phí |
| More MongoDB shards | Mở rộng data/QPS, thêm router/config/replica costs |
| More Lindorm partitions | Parallelism cao hơn, compaction/rebalance và storage overhead |

**Không có công thức một chiều “consistency cao = đắt hơn” cho mọi lần gọi.** Chi phí đúng là **end-to-end TCO** đạt được yêu cầu correctness và latency cho workload cụ thể.

## 19. Kiểm thử consistency: phải ghi hành vi, không đoán từ docs

### 19.1. Kịch bản đọc sau ghi

Dùng **lab instance/data namespace**, không thử phá production. Protocol:

1. Client A ghi key `demo:consistency:u42`, lưu version và timestamp server nếu có.
2. Chờ write ACK, ghi request ID/response metadata.
3. Client B đọc **primary path**, **secondary path**, **index path** và **remote region** theo từng khả năng.
4. Ghi observed version, source type, read start/end time và retry count.
5. Lặp nhiều lần với nhiều concurrency/keys, có thể trước/đang/ sau rebuild index.
6. Phân tích tỷ lệ stale và latency p50/p95/p99 theo **từng đường đọc**.

**Không trộn đọc primary và read replica vào một histogram** rồi kết luận sản phẩm “trung bình consistent”.

### 19.2. Ví dụ dữ liệu giả lập

~~~json
{
  "testId": "consistency-lab-2026-11",
  "key": "demo:consistency:u42",
  "committedVersion": 42,
  "readObservations": [
    {"path": "primary", "version": 42, "latencyMs": 4},
    {"path": "read-replica", "version": 41, "latencyMs": 3},
    {"path": "global-index", "version": 41, "latencyMs": 8},
    {"path": "read-replica", "version": 42, "latencyMs": 4}
  ]
}
~~~

Đây **không phải output chính thức của một Alibaba Cloud API**, chỉ là schema để người học phân tích. Read-replica stale đầu tiên không có nghĩa source write mất; global-index stale là khả năng khi replication/indexing async.

### 19.3. Tính staleness ratio

\[
S=\frac{\text{reads trả version thấp hơn version đã commit cần quan sát}}
{\text{tổng reads yêu cầu version đó}}
\]

Ví dụ 150 stale reads trên 10.000 eligible reads thì **1,5%**. Metric này cần tách **đường đọc, điều kiện request, deadline và version source**. Một historical query có chủ đích trả version cũ không được đếm là stale error.

### 19.4. Failover test có phê duyệt riêng

Tình huống nên tabletop trước:

- Tair primary nhận SET ACK nhưng replica chưa nhận; xảy ra failover.
- MongoDB primary mất quorum; readConcern majority/linearizable chịu ảnh hưởng.
- Lindorm strong mode mất primary zone; promotion tạm dừng một số requests.
- Tablestore Global Table active-active hai region cùng cập nhật một row.
- Search index bị chậm; new product không xuất hiện dù data table đã commit.

**Không chạy `FAILOVER`, `CLUSTER FAILOVER`, `rs.stepDown()`, chia network hoặc xóa replica trên shared production**. Khi muốn test chaos thật phải có lab cô lập, backup, quota/budget, giấy phép vận hành và kế hoạch restore.

## 20. Benchmarks: kết quả phải theo workload, dữ liệu và topology

### 20.1. Ma trận benchmark

| Chiều | Các trường hợp cần đo |
|---|---|
| Client location | Same VPC/zone, cross-zone, cross-region |
| Path | Primary, read replica, LSI, GSI, search index |
| Operation | Point GET, SET/PUT, conditional update, range query, scan |
| Data | Small 1 KiB, medium 16 KiB, large 128 KiB, hot vs cold |
| Key distribution | Uniform, Zipf/hotspot, increasing timestamp, one hot tenant |
| Load | 10%, 50%, 80%, 95%, 110% estimated capacity |
| Consistency | Default vs majority/strong/linearizable where supported |
| Failure | Node failover, network delay/partition (lab only) |
| Index | No index, LSI/GSI, search index, rebuild/refresh |
| Metrics | p50/p95/p99, error/retry, throughput, lag, CPU/IO, CU/cost |

### 20.2. RPS và data size không nói hết hiệu năng

Một MongoDB indexed point read và một query aggregation phân tán dù cùng 1 KiB output có CPU/IO chi phí khác rất nhiều. Một Tair `GET` 1 KiB khác `HGETALL` 10 MB. Tablestore GetRow khác search query trên hàng tỷ rows. Cần ghi **payload size, selectivity, index shape, key distribution và concurrency**.

### 20.3. Test theo từng bước

1. **Warm-up** và kiểm tra count/integrity của dataset.
2. **Baseline** ở throughput thấp để xác định latency/network không tải.
3. **Ramp** tăng concurrency, ghi throughput/error/p99.
4. **Sustained soak** để thấy memory/compaction/GC/eviction.
5. **Hotspot phase** tạo key distribution lệch; xem shard max CPU.
6. **Consistency phase** ghi version và đối chiếu read paths.
7. **Recovery phase** trên lab cho phép, ghi RPO/RTO/lag.
8. **Cost audit** theo meter/resource; phân tích scaling efficiency.

Không trộn result benchmark của **different region, instance class hoặc khác query** mà không chuẩn hóa.

## 21. Giám sát Alibaba Cloud: nhìn cả freshness và latency

| Sản phẩm | Metrics/observability cần quan tâm |
|---|---|
| **Tair** | QPS, hit/miss, eviction, expired keys, memory, CPU per shard, network bandwidth, slow commands, hot/large keys, replication lag nếu mode hỗ trợ |
| **ApsaraDB for MongoDB** | Read/write ops, replication lag, elections, connections, cache, storage IOPS, slow queries, CPU per shard/mongos |
| **Tablestore** | Read/write operations, capacity/throughput, per-table errors, throttling, hot partitions, index sync behavior và storage/index fees |
| **Lindorm** | QPS/RT per region server, compaction, WAL, cross-zone replica status/consistency mode, hot partitions |
| **Application** | p95/p99, 429/5xx, stale version ratio, cache hit, retry amplification, request tracing |
| **Infrastructure** | VPC RTT, packet drops, NAT/proxy queues, EBS/ESSD latency, region reachability |
| **Cost** | Instance/shards/read replicas, storage/index, cross-zone/region transfer, backup, SLS/ARMS |

Kết nối **CloudMonitor**, sản phẩm Console, **Simple Log Service (SLS)** và **Application Real-Time Monitoring Service (ARMS)** theo điều kiện edition. Khi index lag vượt threshold, alert phải phân biệt **write chính đã commit** hay **projection chưa cập nhật**; tránh auto-retry writes làm nhân đôi nghiệp vụ.

### 21.1. Alert gợi ý

- Cache hit ratio xuống dưới baseline cùng giờ, trong khi DB CPU tăng.
- Tair hot keys/evictions tăng; một shard đạt saturation trước phần còn lại.
- Mongo replication lag hoặc election events bất thường.
- Tablestore GSI/search results trễ hơn freshness SLO.
- Lindorm strong table read p99 tăng trong zone failover.
- Application stale ratio > budget; p99/5xx tăng dù DB aggregate CPU còn thấp.
- Cross-region Global Table conflict/resolution tăng hoặc replication RPO vượt ngưỡng dự tính.
- Chi phí shard/index/storage tăng mà throughput gần như không đổi.

Mức cảnh báo phải dựa vào **baseline và SLO của dự án**, không tuyên bố mọi ứng dụng đều cần p99 <10 ms hoặc max staleness <100 ms.

## 22. Phân quyền, bảo mật và backup không nằm ngoài consistency

**NoSQL consistency không bảo đảm quyền truy cập.** Nếu index chứa dữ liệu đã xóa quyền truy cập nhưng chưa đồng bộ, một client có quyền query index cũ có thể thấy thông tin không còn nên được trả. Do đó:

- Đặt **VPC/private endpoints** và security group phù hợp, hạn chế public Internet.
- Dùng **RAM roles/STS**, database ACL/credentials và TLS; không hardcode AccessKey.
- Tách quyền quản trị instance, xem metrics, đọc data và thay scale config.
- Với Tair, quản lý Redis ACL/auth và không công khai key/commands nhạy cảm.
- Với MongoDB, phân quyền per DB/collection, TLS, backup encryption.
- Với Tablestore/Lindorm, kiểm tra policy theo table/index/instance, vùng dữ liệu và data retention.
- Với index eventual, thực hiện **authorization ở authoritative source** tại thời điểm đọc dữ liệu nhạy cảm.
- Bật ActionTrail/CloudMonitor/SLS trong phạm vi API/data events sản phẩm hỗ trợ; không mặc định mọi GetRow/Redis GET đã audit.
- Kiểm tra backup/PITR, restore drill và RPO/RTO; replica HA **không thay thế backup**.

### 22.1. Replication không bảo vệ khỏi ghi sai

Nếu ứng dụng ghi xóa nhầm một profile, replica thường sẽ đồng bộ **sự thay đổi sai đó**. Nếu multiple region chọn LWW, một cập nhật hợp lệ có thể bị conflict resolution ghi đè. Cần **backup, audit, version history/immutable event log** theo yêu cầu nghiệp vụ.

### 22.2. Dữ liệu nhạy cảm trong cache

TTL xóa key không phải **bằng chứng xóa dữ liệu vĩnh viễn** khỏi backups, logs, replicas, snapshots hay client caches. Với PII cần phối hợp **data retention policy**, xóa khỏi downstream materialized views và kiểm tra lifecycle. Không lưu **password hoặc payment card data** vào Tair dưới dạng plain text chỉ vì memory có TTL.

## 23. Mô hình chi phí và tổng sở hữu (TCO)

### 23.1. Thành phần riêng từng dịch vụ

| Dịch vụ | Hạng mục có thể tính phí |
|---|---|
| **Tair** | Instance type/memory/capacity, shards, HA/read replicas, throughput/bandwidth, backup, cross-region migration |
| **MongoDB** | Replica set/sharded instances, mongos/shards/config nodes, storage/IOPS, backups, network |
| **Tablestore** | Data storage, read/write usage hoặc reserved capacity theo loại instance, indexes, requests, Global Table replication và traffic |
| **Lindorm** | Compute/storage groups, table/index, multi-zone replicas, backup, query resource groups theo edition |
| **Search** | Index/shard storage, indexing, queries, replicas và data pipelines |
| **Shared** | VPC routing, cross-region traffic, CloudMonitor/SLS/ARMS, KMS, backup/DR và ops |

Không đưa ra một đơn giá USD/1 triệu operations cho mọi NoSQL vì billing phụ thuộc **edition, resource class, region, storage mode và thời điểm**. Chỉ định giá khi đã chọn một SKU cụ thể từ bảng giá chính thức.

### 23.2. Phương trình so sánh

\[
TCO =
C_{\mathrm{compute/shards}}
+C_{\mathrm{memory/storage}}
+C_{\mathrm{reads/writes}}
+C_{\mathrm{indexes}}
+C_{\mathrm{replication/network}}
+C_{\mathrm{backup}}
+C_{\mathrm{observability}}
+C_{\mathrm{operations}}
\]

Ngoài tổng bill, báo cáo phải thể hiện **độ mới dữ liệu, p99 latency và correctness constraints**, vì lựa chọn rẻ hơn nhưng gây oversell hoặc lộ dữ liệu sẽ có **chi phí rủi ro không chấp nhận được**.

### 23.3. Tối ưu mà không làm yếu correctness

- Cache/catalog với TTL và versioning phù hợp để giảm read units.
- Chỉ tạo index thực sự cần cho query/feature, xem cost write amplification.
- Dùng shard key cân bằng để tránh buộc scale-up một shard nóng.
- Sử dụng read replicas cho **read-heavy** nếu nghiệp vụ cho phép stale.
- Chọn **strong** chỉ cho operations yêu cầu đúng tức thời, nhưng không chuyển sang eventual với money/stock chỉ vì p99.
- Thực hiện batch/aggregation ngoài đường synchronous API khi có thể.
- Kiểm tra cross-region traffic và RPO trước thêm replica.
- Đặt budget alerts/tags: `owner`, `environment`, `cost-center`, `data-classification`.

## 24. Lab 1 — Chọn consistency theo yêu cầu nghiệp vụ

**Mục tiêu:** từ sáu use cases, chọn đường đọc/ghi mà không phải tạo database thật.

| Use case | Freshness cho phép | Correctness invariant |
|---|---|---|
| Catalog listing | 5 giây | Không được lộ sản phẩm đã bị cấm |
| Shopping cart | 1 giây, read-your-writes | Không làm mất thay đổi gần nhất của user |
| Inventory reserve | Không stale để quyết định | Không tồn kho âm |
| Search product | 10 giây, có chỉ báo đồng bộ | Index không là nguồn giá cuối |
| Session token revocation | Gần tức thời theo security SLO | Token đã revoke không được cấp quyền lại |
| Global profile preferences | Một vài giây | Tránh lost concurrent updates |

### Phần A — Điền bảng quyết định

| Use case | Store/path | Consistency mode | Latency target | Fallback |
|---|---|---|---|---|
| Catalog | Tair + source DB | TTL/invalidation | … | Read source khi cache miss/stale |
| Cart | Tair hoặc DB theo durability cần | Session version/read-your-writes | … | Read authoritative |
| Stock | RDS/Tablestore conditional/transaction | Strong ở phạm vi mutation | … | Queue/serialized reservation |
| Search | Tablestore search index | Eventual | … | Detail fetch từ base |
| Token revoke | Auth source + cache invalidation | Strict theo policy | … | Deny hoặc authoritative check |
| Profile global | Tablestore Global Table | Eventual cross-region/LWW hoặc single-writer | … | Version conflict resolution |

Giải thích vì sao **không đặt tất cả vào Tair read/write splitting** chỉ vì GET trung bình vài ms.

### Phần B — Bài toán latency

Giả định có 10 microservice calls độc lập, mỗi call có xác suất 1% vượt threshold. Tính xác suất một trong mười calls bị chậm:

\[
1 - 0.99^{10} \approx 0.0956 \approx 9.56\%
\]

Giải thích giả định độc lập và cách fan-out ảnh hưởng p99 của request tổng.

### Phần C — Cache miss

Với 20.000 catalog reads/s và hit rate 95%, có khoảng **1.000 backend reads/s**. Nếu hit rate giảm còn 80% thì **4.000 reads/s** — tăng **4 lần**. Thảo luận DB connection pool, retries và circuit breaker khi cache outage.

## 25. Lab 2 — Thiết kế thử nghiệm consistency và scale (tabletop)

Giả sử công ty có hệ thống test và kết quả đo mô phỏng:

~~~json
{
  "scenario": "read-after-write-vs-search-index",
  "namespace": "training-only",
  "writeVersion": 105,
  "reads": [
    {"source": "base-row", "version": 105, "latencyMs": 6},
    {"source": "local-secondary-index", "version": 105, "latencyMs": 7},
    {"source": "global-secondary-index", "version": 104, "latencyMs": 5},
    {"source": "search-index", "version": 103, "latencyMs": 21},
    {"source": "global-secondary-index", "version": 105, "latencyMs": 9}
  ]
}
~~~

Đây là **dữ liệu học tập tự tạo**, không phải output Alibaba Cloud API. Trả lời:

1. Bản nào đáp ứng read-your-writes ngay sau write version 105?
2. Trường nào eventual consistency cho phép tạm thời trả version 104/103?
3. Global index có p50 thấp hơn base row ở một thời điểm có nghĩa global index luôn nhanh hơn không?
4. Vì sao cần biết “read bắt đầu sau write ACK” mới kết luận một **linearizability violation**?
5. Nếu index chưa có 105 sau 5 giây, ứng dụng nên chờ, đọc base hay hiển thị “đang cập nhật”?
6. Vì sao không dùng index query để xác nhận khách đã được thanh toán?

### Phần B — Tabletop partition/failover

Đặt ba tình huống:

- **Tair:** Primary ACK write `cart=v20` nhưng replica chưa apply, xảy ra failover.
- **MongoDB:** WriteConcern `majority`, readConcern `linearizable`, mất quorum.
- **Tablestore Global Table:** Region A và B cùng update `profile.city`, dùng LWW.

Với mỗi tình huống, ghi **trả lời của app**, mức mất dữ liệu chấp nhận, retry/idempotency và công cụ recovery. Không thực thi chaos test trên production.

### Phần C — Bộ test chỉ đọc khi có lab được cấp

- Xác nhận **account, region, endpoint, edition** và đúng VPC.
- Từ Console xem Tair architecture: standard/cluster/read splitting.
- Từ Console MongoDB xem replica set/shards và read/write concerns của **client configuration** (không chỉ server).
- Từ Tablestore Console xem local/global/search indexes và loại đồng bộ.
- Từ Lindorm xem table consistency **nếu role có quyền đọc**.
- Từ CloudMonitor kiểm tra per-shard QPS, p95/p99 nếu sản phẩm có metric tương ứng.
- Từ Billing đọc resource/shard/storage/index/network usage và ngày đơn giá.

**Không chạy lệnh cấu hình cluster, ALTER TABLE, xóa key hoặc failover** trong lab read-only.

### Mẫu bàn giao

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: So sánh consistency, latency và khả năng mở rộng của NoSQL
Business workload / owner / region:
Correctness invariants:
Freshness SLO per read path:
Authoritative source of truth:
NoSQL products / editions / topology:
Primary / replicas / index / cross-region:
ReadConcern / WriteConcern / consistency attributes:
p50 / p95 / p99 and traffic profile:
Read-your-writes strategy:
Partition key / hot-key analysis:
Cache hit ratio and DB fallback capacity:
Replication/index lag metrics:
Failover RPO/RTO and backup restore plan:
Data protection / access policy / audit:
Cost: instances, shards, index, replication, logs:
Test evidence and limitations:
Decision and rejected alternatives:
Go/No-Go reviewers:
~~~

## 26. Troubleshooting theo triệu chứng

| Triệu chứng | Nghi vấn | Cách kiểm tra an toàn |
|---|---|---|
| GET Tair trả giá cũ sau write | Read splitting replica lag hoặc app cache | Xác định read route, replica lag, TTL và response version |
| Tair standard replica không nhận read | Đúng HA standby behavior | Kiểm tra kiến trúc; read replicas chỉ khi mode hỗ trợ |
| Một shard Tair CPU 100% | Hot/large keys hoặc commands tốn CPU | Console hotkey/bigkey analysis, per-shard metrics |
| Tair GET nhanh nhưng API p99 cao | Network, RDS fallback, JVM GC, retry | End-to-end tracing, cache miss và request fan-out |
| MongoDB read thấy rollback | ReadConcern `local`, writeConcern thấp, election | Read/write concerns, primary election timeline |
| MongoDB query mới bị scatter-gather | Thiếu shard key trong predicate | Query plan, routing, index và shard distribution |
| Tablestore base row mới nhưng GSI chưa có | Async index propagation | Đọc base row, xem index lag, xử lý freshness SLO |
| Tablestore query strong chậm | SQL engine không chọn eventual search index | Index plan, key pattern, latency per route |
| Lindorm eventual đọc khác giữa zones | Async cross-zone replication | Consistency attribute, lag và zone routing |
| Lindorm strong tạm lỗi khi zone failover | Primary promotion/quorum transition | Instance status, zone health và error budget |
| Global Table hai bản ghi xung đột | Concurrent writes, LWW | Conflict chronology, version, business reconciliation |
| Search kết quả đã hết quyền | Index stale/security design | Recheck quyền từ source, invalidate/search sync |
| RDS tăng QPS khi cache outage | Stampede/avalanche | Tair hit rate, DB capacity, single-flight |
| Chi phí tăng sau scale | Thêm read replicas/shards/index/region | Billing, tags, actual provisioned capacity |
| TTL hết nhưng data vẫn còn backup | Lifecycle vs backup retention | Data deletion policy, snapshots và logs |
| Retry tạo order hai lần | Thiếu idempotency | Business key, unique constraints, outbox |

### Trình tự điều tra nhanh

1. Xác định **client nào**, **endpoint/region nào**, **key nào**, **read/write path nào**.
2. Lấy **version/write ACK timestamp**, observed read version và request IDs.
3. Kiểm tra **replication/index lag** và đường routing trước khi kết luận write mất.
4. Kiểm tra **cache TTL/invalidation**, application retries và connection pool.
5. Với latency: xem **p99 per shard**, hot keys, query plans, network RTT và downstream.
6. Với availability: xem **elections/quorum/failover**, quota, 429 và client backoff.
7. Với data correctness: so **source of truth**, transaction/idempotency logs; **không tự replay writes**.
8. Chỉ sau khi khoanh vùng mới đề xuất scale/reindex/repair với change ticket.

## 27. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “NoSQL luôn eventual.” | Tùy product và read/write/index path; có strong/linearizable options. |
| “CAP là chọn 2 trong 3 bất kể mạng có lỗi hay không.” | CAP nói về trade-off trong network partition; PACELC xét latency khi bình thường. |
| “Strong consistency = transaction ACID mọi bảng.” | Strong per-key/read path không tự tạo cross-key serializable transactions. |
| “MongoDB majority read là linearizable.” | `majority` khác `linearizable`; còn phụ thuộc primary/read path. |
| “MongoDB secondaryPreferred luôn đọc dữ liệu mới nhất.” | Replica có thể stale. |
| “Tair replica HA tự động cân bằng GET.” | Standby replica không phục vụ read trừ khi read/write splitting enabled. |
| “Redis SET OK nghĩa dữ liệu đã bền trên mọi replica.” | Tair mặc định async replication. |
| “Thêm Redis shards giúp một hot key nhanh gấp N lần.” | Một key thường vẫn ở một shard. |
| “Tablestore local và global index có consistency giống nhau.” | Local sync/strong, global async/eventual. |
| “Index vừa tạo phải thấy ngay dòng vừa ghi.” | Search/GSI có visibility delay. |
| “Tablestore Global Table là multi-region serializable.” | Cross-region eventual và LWW conflicts. |
| “Lindorm strong và eventual chỉ khác tên.” | Read/write routing, failover và latency trade-off khác. |
| “Scale-out luôn giảm p99.” | Fan-out/rebalance/hotspot có thể tăng p99. |
| “Dùng cache có TTL thì freshness luôn bằng TTL.” | Race, delayed invalidation và stale-while-revalidate có thể khác. |
| “Một cache hit 99% đảm bảo backend không bao giờ quá tải.” | Key expiration thỏa điều kiện stampede vẫn gây đỉnh tải. |
| “Read replica là backup.” | Replicas đồng bộ cả xóa nhầm; cần backup/restore riêng. |
| “Write timeout chắc chắn chưa được commit.” | ACK bị mất hoặc timeout có thể xảy ra sau commit; phải idempotent. |
| “LWW luôn hợp nhất được hai update hợp lệ.” | LWW có thể bỏ mất một update. |
| “Average latency thấp chứng minh checkout đáp ứng p99.” | Phải đo tail, retries và end-to-end paths. |
| “Thêm read replicas không tăng bill đáng kể.” | Replicas, memory/storage/traffic và logs tạo chi phí mới. |

## 28. Câu hỏi tự đánh giá

1. Linearizability cho một key khác gì serializable multi-key transaction?
2. Eventual consistency có cam kết độ stale tối đa không?
3. Trong CAP, vì sao network partition làm hệ phải chọn giữa linearizable consistency và toàn bộ requests vẫn sẵn sàng?
4. PACELC bổ sung điều gì khi không có partition?
5. Read-your-writes và monotonic reads bảo vệ trải nghiệm user thế nào?
6. Nếu write ACK trước khi Tair replica apply, failover có nguy cơ gì?
7. Tair HA standby khác read replica trong read/write splitting ra sao?
8. Khi nào Tair cluster cần proxy mode và khi nào direct connection?
9. Vì sao một key flash sale quá nóng không được giải quyết chỉ bằng thêm shards?
10. MongoDB `readPreference: secondary` ảnh hưởng staleness như thế nào?
11. MongoDB `writeConcern: majority` giúp gì? Nó có tự tạo linearizable reads không?
12. MongoDB `readConcern: linearizable` được dùng ở đâu và có chi phí latency gì?
13. LSI và GSI của Tablestore khác nhau về synchronization và primary-key constraint ra sao?
14. Vì sao một Tablestore search index không được dùng để xác nhận payment vừa commit?
15. Lindorm strong vs eventual khác nhau trong cross-zone read routing và failover?
16. Tablestore Global Table active-active giải quyết concurrent writes bằng gì, và nguy cơ lost updates?
17. Nếu 20.000 reads/s với cache hit 95%, backend nhận khoảng bao nhiêu reads/s?
18. Nếu hit ratio giảm 95%→80%, backend load tăng bao nhiêu lần?
19. Nếu 10 calls độc lập có 1% rủi ro chậm, vì sao request tổng có tail risk khoảng 9,56%?
20. Thế nào là hot partition? Shard key monotonic có rủi ro gì?
21. Trong cache-aside, vì sao DEL cache sau DB commit vẫn có thể xảy ra stale race?
22. Làm cách nào đảm bảo user thấy version mới sau khi cập nhật profile?
23. Vì sao latency từ app tới endpoint không thể suy ra chỉ từ p99 đo tại DB server?
24. Vì sao read replica không thay thế backup?
25. Nếu application nhạy cảm với stale permission, đâu là nơi phải xác nhận authorization?
26. Vì sao price/KPI của multi-region eventual cần xem cả RPO và conflict reconciliation?
27. Một Tair key hết hạn gây stampede vào RDS; ba cách giảm tải là gì?
28. Làm sao đo và báo cáo **stale read ratio** theo từng read path?
29. Nêu sáu thành phần phải tính vào TCO NoSQL, ngoài CPU instance.
30. Một phương án chỉ ghi “MongoDB p50 thấp nên nên chọn” có đủ dữ liệu quyết định chưa? Vì sao?

## 29. Tài liệu Alibaba Cloud chính thức

Các liên kết sau được đối chiếu đến **cuối tháng 11/2026**. Bảng trong bài dựa vào **đúng sản phẩm và read path**; phải xác nhận version, edition, cluster mode và region của môi trường trước khi dùng để quyết định production.

1. [Tair — Why replica data is not strongly consistent](https://www.alibabacloud.com/help/en/redis/support/do-a-replica-node-and-the-corresponding-master-node-receive-data-and-perform-updates-simultaneously): async primary→replica replication, 30/03/2026.
2. [Tair — Standard master-replica instances](https://www.alibabacloud.com/help/en/redis/product-overview/standard-master-replica-instances): HA standby không tự phục vụ read.
3. [Tair — Cluster architecture](https://www.alibabacloud.com/help/en/redis/product-overview/cluster-master-replica-instances): shards, proxy/direct mode và read/write splitting.
4. [Tair — Read/write splitting instances](https://www.alibabacloud.com/help/en/redis/product-overview/read-or-write-splitting-instances-1): phân phối read replicas và giới hạn.
5. [Tair — Node management](https://www.alibabacloud.com/help/en/redis/user-guide/node-management): thêm read replicas, thay đổi architecture và rủi ro connection.
6. [Tair — Detect hot and large keys](https://www.alibabacloud.com/help/en/redis/user-guide/identify-and-handle-large-keys-and-hotkeys): hotkey, bigkey và cache breakdown.
7. [ApsaraDB for MongoDB — Transactions and read/write concern](https://www.alibabacloud.com/help/en/mongodb/use-cases/transactions-and-read-write-concern): readConcern, majority/linearizable và writeConcern.
8. [MongoDB — How replica sets work](https://www.alibabacloud.com/help/en/mongodb/use-cases/how-a-replica-set-in-mongodb-works): primary/secondary/read preferences.
9. [MongoDB — Sharded cluster architecture](https://www.alibabacloud.com/help/en/mongodb/product-overview/sharded-cluster-instances): mongos/shards/config servers.
10. [MongoDB — Shard key best practices](https://www.alibabacloud.com/help/en/mongodb/use-cases/configure-sharding-to-maximize-the-performance-of-shards): range/hashed/compound keys.
11. [Tablestore — Secondary index overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/overview-of-secondary-index/): LSI synchronous strong vs GSI async eventual.
12. [Tablestore — Index selection best practices](https://www.alibabacloud.com/help/en/tablestore/use-cases/index-selection-best-practices): search index eventual, query patterns.
13. [Tablestore — Global Table](https://www.alibabacloud.com/help/en/tablestore/table-store-service/global-table): multi-region eventual replication và LWW; 09/10/2026.
14. [Tablestore — Global Table limits](https://www.alibabacloud.com/help/en/tablestore/product-overview/global-table-limits): regions, row mode, index replication limitations.
15. [Tablestore — Read data](https://www.alibabacloud.com/help/en/tablestore/table-store-service/read-data): GetRow/BatchGetRow/GetRange và primary key.
16. [Tablestore — SQL mapping DDL](https://www.alibabacloud.com/help/en/tablestore/table-store-service/ddl-statements): consistency strong/eventual trên query mapping.
17. [Lindorm — Cross-zone deployment](https://www.alibabacloud.com/help/en/lindorm/user-guide/cross-zone-deployment): strong vs eventual route, failover behavior.
18. [Lindorm — Table change management](https://www.alibabacloud.com/help/en/lindorm/user-guide/table-change-management): consistency attributes và phiên bản.
19. [Lindorm — SQL DDL consistency](https://www.alibabacloud.com/help/en/lindorm/user-guide/ddl): CONSISTENCY_TYPE và mutability.
20. [Lindorm — Secondary indexes](https://www.alibabacloud.com/help/en/lindorm/user-guide/high-performance-native-secondary-indexes): index cost/visibility và strong consistency.
21. [Tair — Troubleshoot hot/large keys](https://www.alibabacloud.com/help/en/redis/user-guide/troubleshoot-high-traffic-usage-on-an-apsaradb-for-redis-instance): per-key traffic/capacity analysis.
22. [ApsaraDB for MongoDB — Connection read preferences](https://www.alibabacloud.com/help/en/mongodb/user-guide/connect-to-a-sharded-cluster-instance): read routing.
23. [Tablestore — Overview of Tablestore](https://www.alibabacloud.com/help/en/aibaba-cloud-storage-services/latest/tablestore): wide table, metadata và scale.

**Kết luận:** “NoSQL mạnh về tốc độ và scale” chỉ đúng khi nói rõ **đường đọc/ghi nào, consistency contract gì và dữ liệu phân bố ra sao**. Với Alibaba Cloud, Tair phù hợp hot cache nhưng replica có thể stale; MongoDB có read/write concern và sharding tùy chọn; Tablestore có **LSI strong, GSI/search eventual**; Lindorm cho phép chọn strong/eventual theo table/mode; multi-region replication thêm latency–freshness–conflict trade-off. Thiết kế tốt đặt **transactional correctness của money/stock/order ở nguồn được kiểm soát**, dùng cache/index cho các truy vấn chấp nhận stale, đo **p99, hot partitions, lag, RPO/RTO và TCO**, và thử failover trong lab trước khi quyết định.
