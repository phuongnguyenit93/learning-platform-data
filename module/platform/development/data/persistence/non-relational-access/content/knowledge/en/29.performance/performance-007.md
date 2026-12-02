# Phát hiện khóa nóng, phân vùng quá lớn và truy vấn phân tán

## 1. Mục tiêu và bối cảnh

Một hệ thống Java có thể mở rộng thêm node MongoDB, Redis, Cassandra hoặc Neo4j nhưng độ trễ vẫn tăng mạnh vào giờ cao điểm. Nguyên nhân không nhất thiết là thiếu tài nguyên toàn cụm: đôi khi một khóa nhận phần lớn lưu lượng, một phân vùng ngày càng lớn, hoặc một truy vấn phải thu thập dữ liệu ở nhiều nơi trước khi trả kết quả.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta xem xét cách Java dùng driver để đọc/ghi các mô hình document, key-value, wide-column và graph; ở đây trọng tâm là **phát hiện bằng số liệu và kế hoạch truy vấn** ba kiểu vấn đề hiệu năng:

- **Khóa nóng (hot key):** một khóa/đối tượng logic nhận quá nhiều yêu cầu trong một khoảng thời gian so với phần còn lại hoặc so với khả năng phục vụ của nơi chứa nó.
- **Phân vùng quá lớn (oversized/large partition):** một đơn vị lưu trữ hoặc đơn vị truy xuất chứa quá nhiều dữ liệu, khiến đọc, ghi, compaction, truyền tải hay khôi phục trở nên tốn kém. “Quá lớn” phụ thuộc mô hình lưu trữ và workload.
- **Truy vấn phân tán / fan-out:** một yêu cầu phải truy cập nhiều shard, node, partition hoặc nhánh quan hệ rồi tổng hợp kết quả. Mức độ và vị trí thực hiện khác nhau giữa từng hệ cơ sở dữ liệu.

Đây là ba hiện tượng **có thể cùng xuất hiện**, nhưng không đồng nghĩa. Một khóa nhỏ có thể nóng do số request rất cao; một partition khổng lồ có thể ít truy cập; một truy vấn phân tán có thể chậm dù mỗi shard không bị nóng. Trước khi tối ưu, phải xác định đúng loại chi phí và điểm nghẽn.

### Tình huống dẫn nhập

Service đặt hàng có bốn kho dữ liệu:

- **Redis:** cache danh sách khuyến mại và đếm số lần sử dụng mã.
- **MongoDB:** lưu đơn hàng, phân shard theo khóa nghiệp vụ.
- **Cassandra:** lưu lịch sử sự kiện trạng thái đơn hàng theo tenant và thời gian.
- **Neo4j:** tìm quan hệ giữa khách hàng, sản phẩm, nhóm người dùng.

Trong đợt sale, endpoint `GET /campaigns/current` tăng từ 10 ms lên 400 ms p99, một node Redis đạt CPU cao trong khi các node khác nhàn rỗi. Đồng thời, báo cáo đơn hàng chạy lâu vì đọc nhiều shard; truy vấn timeline của một tenant lớn gây cảnh báo partition size trên Cassandra. Đây là ba sự cố cần các cách chẩn đoán và khắc phục khác nhau.

## 2. Phân biệt đơn vị dữ liệu trong từng kho NoSQL

| Hệ thống | Đơn vị có thể bị “nóng” | Đơn vị có thể quá lớn | Kiểu fan-out thường gặp |
| --- | --- | --- | --- |
| **Redis / Redis Cluster** | Một key, hash slot, node chủ của slot; thao tác trên một big key | Giá trị string, hash/list/set/zset hoặc cấu trúc key rất lớn | Client đọc nhiều key trên nhiều slot/node; nhiều round-trip |
| **MongoDB sharded cluster** | Document cập nhật liên tục, vùng shard-key, chunk/shard | Document gần giới hạn kích thước BSON, tập dữ liệu tập trung ở một shard hoặc chunk khó chia; khái niệm partition không hoàn toàn giống Cassandra | `mongos` gửi truy vấn đến nhiều shard, rồi merge/sort/limit |
| **Cassandra** | Partition key/token range và các node giữ replica | Partition chứa quá nhiều hàng, tombstone hoặc dữ liệu, gây scan/compaction nặng | Đọc nhiều partition hoặc nhiều replica; fan-out do ứng dụng/coordinator và consistency level |
| **Neo4j** | Node có bậc quan hệ rất cao, tập node khởi đầu hoặc truy vấn lặp nặng | Một node/quan hệ hoặc các tập quan hệ quá lớn với workload traversal; không có khái niệm partition kiểu Cassandra trong Cypher thông thường | Mở rộng nhiều đường graph, join, sort; query qua nhiều graph/remote nếu kiến trúc hỗ trợ |

**Lưu ý về thuật ngữ:** “partition” không có nghĩa giống nhau trong Redis Cluster (hash slot), Cassandra (partition key) và MongoDB (chunk/shard). Với Neo4j, việc duyệt nhiều nhánh quan hệ trong một truy vấn là **fan-out tính toán**, không nhất thiết là một truy vấn qua nhiều máy. Không suy luận có network scatter-gather chỉ vì cụm Neo4j có nhiều thành viên.

## 3. Nhận biết dấu hiệu qua số liệu trước khi tối ưu

### 3.1. Đo những gì?

Chỉ nhìn CPU trung bình toàn cụm dễ bỏ sót lệch tải. Cần đo **theo endpoint, loại truy vấn và node/shard**:

| Nhóm số liệu | Chỉ báo thực tế | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Độ trễ | p50, p95, p99, timeout, queue wait | Đuôi độ trễ tăng từ lúc nào, ở đường gọi nào? |
| Tải và phân bố | Requests/s, operations/s, bytes/s, top key hoặc top partition ước lượng, max/avg per node | Một phần nhỏ khóa hoặc node có nhận phần lớn tải không? |
| Tài nguyên | CPU, memory, disk I/O, network, connection pool, thread/queue | Node bị nóng đang nghẽn CPU, đĩa, mạng hay giới hạn kết nối? |
| Dung lượng và cấu trúc | Key size, document size, partition size, số row/tombstone, số quan hệ | Một thực thể có quá nhiều dữ liệu/quan hệ cần duyệt không? |
| Chi phí truy vấn | Documents examined/returned, keys scanned, partitions touched, shard count, plan operators | Truy vấn đọc bao nhiêu dữ liệu để trả một trang kết quả? |
| Tương tranh | Số ghi đồng thời vào một đối tượng, retry, contention, lock hoặc CAS conflicts | Độ trễ do cạnh tranh cập nhật lên cùng khóa không? |

Các tỉ lệ hữu ích:

```text
hot_key_share = operations_on_key / total_operations
node_skew    = max(node_ops_per_sec) / average(node_ops_per_sec)
read_amplification = records_or_rows_examined / records_returned
fanout       = số shard / partition / remote call chạm tới trên một request
```

Ví dụ: cụm 8 node xử lý tổng 12.000 operations/s. Nếu phân bố đều sẽ khoảng 1.500 operations/s mỗi node. Nhưng một khóa nhận 8.000 operations/s và được định tuyến tới một node, tải node đó ít nhất khoảng 5,3 lần mức trung bình; thêm node đơn thuần không tự chia được khóa ấy. Các tỉ lệ này là **tín hiệu điều tra**, không phải ngưỡng lỗi phổ quát; cần xét năng lực thực tế của từng node và thời gian quan sát.

### 3.2. Quan sát theo thời gian và theo nhóm truy cập

Một dashboard hiệu năng nên cho phép đối chiếu:

1. **Đúng thời điểm:** ghi lại lúc bắt đầu tăng p99, deploy, thay đổi traffic, failover, đợt import hoặc campaign.
2. **Đúng thao tác:** phân biệt GET và SET, read và write, query theo khóa và scan, giao dịch và batch.
3. **Đúng thành phần:** nhìn per-node/per-shard/per-partition thay vì chỉ trung bình cụm.
4. **Đúng đặc tính truy vấn:** nhóm theo tên operation/query shape đã chuẩn hóa, không gắn ID người dùng hay key đầy đủ làm label.
5. **Đúng tác động:** so sánh throughput, p95/p99, error rate, CPU và fan-out trước/sau thay đổi.

Đếm top key cần chiến lược đo có chi phí chấp nhận được: sampling, telemetry từ ứng dụng, thống kê LFU, tracing theo tỷ lệ. **Không** lưu từng raw key, tenant ID hoặc order ID thành label metric có cardinality không giới hạn; nguy cơ nổ dung lượng hệ thống quan sát và lộ dữ liệu. Nếu cần xác định khóa cụ thể, ghi mẫu truy cập có bảo vệ và thời hạn lưu ngắn.

## 4. Khóa nóng: biểu hiện, nguyên nhân và cách phân biệt

Một khóa có thể nóng do **đọc**, **ghi** hoặc thao tác tổng hợp:

- **Đọc nóng:** `campaign:current` bị gọi trên mỗi request; cache miss hàng loạt khiến nhiều backend cùng truy vấn bản gốc.
- **Ghi nóng:** `inventory:sku-123` hoặc bộ đếm `global:request-count` bị tăng trên mọi giao dịch, dồn tải vào một node/đối tượng.
- **Hot slot/range:** nhiều khóa khác nhau cùng hash slot Redis hoặc cùng vùng shard key MongoDB; một node nóng dù không có một key vượt trội.
- **Hot tenant:** tenant có nhiều bản ghi và traffic hơn các tenant khác; phân shard chỉ theo tenant có thể dồn tất cả hoạt động của tenant lớn về một nơi.
- **Phân phối thời gian lệch:** thiết kế khóa theo timestamp tăng dần khiến ghi mới tập trung ở vùng dữ liệu cuối, gây hotspot dù tổng số khóa cao.

Các dấu hiệu điển hình là p99 tăng nhanh khi throughput tăng, một node có CPU/network cao hơn hẳn phần còn lại, queue/latency tập trung vào một số operation và dữ liệu trả về ít nhưng chi phí xử lý lớn.

### 4.1. Chọn biện pháp theo loại nóng

| Hiện tượng | Hướng xử lý | Đánh đổi phải tính |
| --- | --- | --- |
| Một key **đọc nóng**, ít thay đổi | Cache cục bộ có TTL ngắn, request coalescing/singleflight, TTL lệch ngẫu nhiên, prewarm | Dữ liệu có thể cũ; phải có quy tắc invalidate; tăng bộ nhớ ở ứng dụng |
| Một key **ghi nóng** | Phân tán counter/bucket rồi tổng hợp, gom ghi/batch, debounce cập nhật | Có thể cần eventual consistency, đọc nhiều bucket, tăng độ phức tạp |
| Hot tenant trên shard key đơn chiều | Phân tán theo khóa phụ có cardinality cao, tách workload tenant lớn, bucket phù hợp | Truy vấn tổng hợp tenant có thể phải fan-out |
| Một tập key cùng slot/node | Phân bố lại keyspace/slot hoặc shard key; tránh hash tag không cần thiết | Rebalancing tốn network và có ảnh hưởng vận hành |
| Cache stampede | Per-key lock/singleflight, stale-while-revalidate khi cho phép, TTL jitter | Phải kiểm soát thời gian giữ khóa và tính mới dữ liệu |

**Không shard tùy tiện một object cần tính nguyên tử mạnh.** Với đếm tồn kho, số dư, quota hoặc idempotency key, tách thành nhiều khóa có thể phá tính nhất quán. Cần xác định bất biến nghiệp vụ và cơ chế đối soát trước khi chọn giải pháp sharded counter.

## 5. Phân vùng quá lớn: không chỉ là thiếu dung lượng

Partition lớn thường do thiết kế khóa gom quá nhiều bản ghi hoặc retention không có giới hạn:

- Partition Cassandra theo `tenant_id` nhưng không có bucket thời gian; mọi sự kiện của tenant trong nhiều năm nằm chung partition.
- Một document MongoDB tích lũy array lịch sử không giới hạn, tăng chi phí đọc/sửa và có thể tiến tới giới hạn BSON document.
- Redis lưu toàn bộ hoạt động của tenant trong một hash/list không giới hạn; một lệnh truy cập rất nhiều phần tử hoặc xóa key lớn có thể gây đột biến.
- Graph có một node “hub” nối với hàng triệu quan hệ; phép mở rộng từ node đó tạo tập trung gian khổng lồ.

Phân vùng lớn có thể gây hiệu ứng khác nhau: đọc một tập rất lớn, cấp phát bộ nhớ, GC, compaction, tombstone scan, network transfer hoặc khó chia tải. Nên phân biệt **kích thước vật lý**, **số hàng/phần tử**, **độ rộng một lần đọc** và **tần suất truy cập**. Một partition lớn nhưng chỉ đọc slice nhỏ có thể còn đáp ứng SLA, trong khi partition nhỏ nhưng bị cập nhật hàng chục nghìn lần/s vẫn nóng.

### 5.1. Thiết kế lại bằng bucketing có kiểm soát

Thay vì lưu toàn bộ sự kiện theo một tenant:

```text
Partition key cũ:
  tenant_id

Partition key mới (ví dụ):
  (tenant_id, day_bucket, bucket_id)
```

`day_bucket` giới hạn thời gian dữ liệu trong một partition; `bucket_id` phân chia tiếp khi một tenant vẫn có quá nhiều sự kiện trong ngày. Ví dụ chọn `bucket_id = hash(event_id) mod 8` để phân bố ghi; số bucket phải được đánh giá từ lưu lượng thực tế, vì truy vấn timeline phải đọc tối đa 8 partition mỗi ngày rồi merge.

Bài toán thiết kế gồm hai hướng ngược nhau:

- **Partition nhỏ hơn:** cải thiện khả năng phân tán lưu/ghi, giảm kích thước một partition và một số thao tác bảo trì.
- **Số partition cần đọc nhiều hơn:** tăng fan-out, số round-trip, logic merge/sort, tác động consistency và độ trễ.

Hãy đặt ngân sách **số partition tối đa mỗi request**, giới hạn khoảng thời gian, pagination và retention, rồi chọn kích thước bucket có thể kiểm thử bằng dữ liệu phân phối tương tự production. Không có một ngưỡng “partition chuẩn” áp dụng cho mọi NoSQL.

## 6. Truy vấn phân tán và fan-out: vì sao ít kết quả vẫn chậm?

Một truy vấn trả 20 bản ghi có thể chạm tới hàng nghìn bản ghi hoặc nhiều node:

```mermaid
flowchart LR
    A[Java API: lấy 20 đơn mới nhất] --> B[Coordinator / router]
    B --> C[Shard hoặc partition 1]
    B --> D[Shard hoặc partition 2]
    B --> E[Shard hoặc partition 3]
    C --> F[Merge + sort + limit]
    D --> F
    E --> F
    F --> G[20 kết quả trả về]
```

Trong MongoDB sharded cluster, `mongos` có thể gửi truy vấn tới nhiều shard nếu điều kiện lọc không đủ để định tuyến đích; sau đó kết hợp kết quả. Với Redis Cluster, multi-key operation có ràng buộc hash slot và client có thể phải fan-out các request độc lập qua nhiều node. Với Cassandra, truy vấn qua nhiều partition phải được lên kế hoạch theo data model và coordinator/driver; không thể giả định cơ sở dữ liệu hỗ trợ scan phân tán hiệu quả cho mọi điều kiện. Với Neo4j, duyệt graph nhiều nhánh, join và sort có thể tạo fan-out tính toán rất lớn **ngay trên một server**; truy vấn qua nhiều graph/remote chỉ tồn tại khi kiến trúc và tính năng có cấu hình tương ứng.

Độ trễ fan-out có thể bị chi phối bởi nơi chậm nhất, bên cạnh network, merge và queue:

```text
approximate_request_latency
  ≈ routing_overhead
  + max(latency_of_parallel_subrequests)
  + merge_or_sort_cost
  + response_transfer
```

Đây là mô hình định tính cho fan-out **song song**; nếu giới hạn đồng thời hoặc đọc tuần tự theo trang, tổng thời gian có thể cao hơn. Không cộng cơ học mọi độ trễ node khi request thực sự chạy song song.

### 6.1. Phân biệt targeted query với scatter-gather

- **Targeted:** đủ thông tin khóa phân vùng/shard để tìm một hoặc vài nơi liên quan.
- **Scatter-gather:** thiếu điều kiện định tuyến hoặc cần dữ liệu từ nhiều nơi; phải quét/ghép nhiều kết quả.
- **Fan-out có chủ đích:** hệ thống thật sự cần báo cáo toàn tenant/vùng/thời gian; biện pháp đúng thường là batch, materialized view, offline job hoặc API phân trang, không thể “ép” thành một shard nếu dữ liệu cần có ở mọi shard.

Cần nhìn **execution plan thực tế**, số nơi truy cập, số bản ghi đọc và thời gian từng giai đoạn, thay vì đoán theo câu query hoặc tổng số node trong cụm.

## 7. MongoDB: phát hiện shard hotspot và scatter-gather

### 7.1. Dấu hiệu và số liệu nên kiểm tra

Trên MongoDB sharded cluster, các dấu hiệu đáng xem gồm:

- Throughput/read/write và CPU/I/O phân bố không đều giữa các shard.
- Một vùng giá trị shard key nhận phần lớn ghi mới hoặc truy vấn.
- `explain("executionStats")` cho thấy `totalDocsExamined` lớn hơn nhiều `nReturned`, hoặc phải truy vấn nhiều shard và có bước merge/sort.
- Truy vấn phổ biến thiếu shard key (hoặc không đủ trường để định tuyến chọn lọc).
- Chunk/balancer/resharding và phân bố dung lượng không cân; một vùng khóa chứa nhiều dữ liệu hoặc workload cao dù dung lượng tương đối cân bằng.

Ví dụ một API truy vấn đơn hàng mới nhất của tenant:

```javascript
db.orders.find({
  tenantId: "tenant-A",
  status: "PENDING"
})
.sort({ createdAt: -1, _id: -1 })
.limit(50)
.explain("executionStats")
```

Quan sát `winningPlan`, các thông tin về shard (nếu chạy qua `mongos`), `totalKeysExamined`, `totalDocsExamined`, `nReturned` và thời gian thực thi. Kết quả phụ thuộc phiên bản MongoDB và topology; truy vấn explain chỉ đo một lần thực thi và có thể khác dưới tải đồng thời.

### 7.2. Tối ưu truy vấn và shard key

Một chỉ mục phù hợp **với mẫu lọc/sort này** có thể là:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
```

Đây là ví dụ để thử bằng explain và tải thực tế, không phải chỉ mục bắt buộc cho mọi collection. Chỉ mục tăng chi phí ghi và dung lượng. Việc thêm index giúp giảm số bản ghi phải quét, **nhưng không tự đảm bảo chỉ truy cập một shard**; định tuyến vẫn do shard key và điều kiện query quyết định.

Khi lựa chọn shard key, cần xem:

1. **Độ phân tán giá trị và tần suất:** shard key có đủ độ đa dạng để phân bố dữ liệu và tải? Một tenant lớn chiếm phần lớn traffic có gây hotspot không?
2. **Dạng truy vấn:** các query latency-sensitive có truyền đủ phần shard key để router nhắm mục tiêu?
3. **Ghi tuần tự:** khóa tăng dần có tạo vùng ghi tập trung? Nếu dùng hashed shard key để phân bố equality lookup, query theo range có thể kém thuận lợi.
4. **Khả năng thay đổi:** thay shard key/resharding có chi phí vận hành và phụ thuộc phiên bản; đo trên workload trước khi chuyển.
5. **Kích thước và phân phối dữ liệu:** phân biệt shard chứa nhiều byte với shard xử lý nhiều operation/s; balancer cân bằng dữ liệu không bảo đảm cân bằng tải ứng dụng.

Giả sử `tenantId` là shard key duy nhất, một tenant cực lớn không thể phân bố **một giá trị tenantId** bằng cách chỉ hash lại giá trị ấy. Cần xem khóa kết hợp hoặc chiến lược chia dữ liệu nghiệp vụ phù hợp, đồng thời dự trù truy vấn tổng hợp tenant sẽ chạm nhiều nơi.

### 7.3. Tránh phân trang bằng offset lớn

```javascript
// Tránh dùng như chiến lược mặc định cho trang rất sâu:
db.orders.find({ tenantId: "tenant-A" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(200000)
  .limit(20)
```

`skip` có thể khiến server đọc/bỏ qua nhiều bản ghi. Với danh sách sắp theo cặp `(createdAt, _id)`, hãy cân nhắc **keyset pagination** bằng cursor của trang trước, điều kiện seek phù hợp và chỉ mục hỗ trợ. Khi cần kết quả nhất quán dưới ghi đồng thời, thiết kế thêm snapshot/cursor semantics phù hợp nghiệp vụ. Pagination không thay thế shard key hay authorization theo tenant.

## 8. Redis: tìm hot key, big key và hot slot

### 8.1. Quan sát Redis đúng cách

Bắt đầu bằng so sánh **per-node** trong Redis Cluster: CPU, lệnh/s, network, latency, eviction, memory, connected clients và queue phía Java client. Dữ liệu hỗ trợ chẩn đoán có thể bao gồm:

```bash
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli SLOWLOG GET 20
redis-cli LATENCY DOCTOR
```

Trên Redis Cluster, các lệnh quan sát phù hợp thường phải chạy trên từng node cần điều tra; gọi một node không đại diện toàn cụm. `SLOWLOG` ghi thời gian Redis thực thi lệnh, **không tính toàn bộ network và queue client**; một API chậm vẫn có thể có slowlog rỗng do network, connection pool hoặc quá nhiều round-trip.

Để khảo sát big key có thể dùng công cụ quét có kiểm soát:

```bash
redis-cli --bigkeys
```

`--bigkeys` đi qua keyspace và có thể gây thêm tải; chạy giới hạn trong thời gian phù hợp, tránh quét đồng loạt giờ cao điểm. Lệnh `MEMORY USAGE key` giúp ước tính bộ nhớ một key cụ thể, nhưng số byte không phản ánh đầy đủ chi phí của mọi operation.

Một số bản Redis CLI hỗ trợ `--hotkeys` để quan sát key nóng dựa trên thống kê LFU; tính khả dụng và ý nghĩa phụ thuộc phiên bản cùng chính sách eviction LFU đang cấu hình. Nếu không đủ điều kiện, dùng telemetry từ ứng dụng hoặc lấy mẫu truy cập thay vì giả định CLI luôn trả danh sách hot key chính xác.

**Không dùng `MONITOR` kéo dài trên Redis production** chỉ để tìm hot key; lệnh này có thể làm tăng chi phí và phơi bày nội dung lệnh/giá trị nhạy cảm.

### 8.2. Hash slot và hash tag trong Redis Cluster

Redis Cluster chia keyspace theo hash slot và ánh xạ các slot tới node. Với cùng hash tag, các khóa được cố ý đưa vào cùng slot:

```text
cart:{user-42}:items
cart:{user-42}:total

campaign:{global}:view-1
campaign:{global}:view-2
```

Đưa các key liên quan vào cùng slot có thể phục vụ thao tác nhiều khóa yêu cầu cùng slot. Nhưng dùng hash tag `{global}` trên quá nhiều key đọc/ghi có thể tập trung tải về một slot/node. Ngược lại, `MGET` trên những khóa **khác slot** trong Redis Cluster thường bị từ chối với lỗi `CROSSSLOT`; client cần thiết kế multi-key access tương thích slot hoặc thực hiện các lệnh độc lập và tổng hợp kết quả.

Nếu một key đọc nóng nhưng dữ liệu ít đổi, cân nhắc cache in-process có TTL ngắn và cơ chế vô hiệu hóa phù hợp. Nếu một key ghi nóng, sharded counter có thể phân phối các `INCR` trên nhiều key nhưng tổng hợp kết quả tốn nhiều đọc và có độ trễ cập nhật; với dữ liệu tài chính/tồn kho cần cơ chế bảo đảm nhất quán.

### 8.3. Big key khác hot key

Một Redis hash có vài triệu field có thể **lớn** nhưng không bị truy cập nhiều. Một string 1 KB được GET 100.000 lần/s có thể **nóng**. Đừng xóa hoặc chia key chỉ vì lớn nếu truy vấn đang xử lý từng phần hiệu quả; ngược lại đừng kết luận không có vấn đề vì `MEMORY USAGE` của hot key nhỏ.

Nếu phải xóa big key, đánh giá `UNLINK` (giải phóng bộ nhớ bất đồng bộ) so với `DEL` theo phiên bản và workload. Với các loại collection lớn, ưu tiên truy cập từng phần (ví dụ `HSCAN`, `SSCAN`, `ZSCAN` khi phù hợp) và giới hạn số phần tử; các lệnh scan cũng có chi phí và không tự tạo snapshot nhất quán.

## 9. Cassandra: phát hiện large partition, hot partition và fan-out

### 9.1. Vì sao Cassandra nhạy với partition key?

Cassandra xác định nơi lưu dữ liệu qua **partition key** và token; các hàng trong cùng partition được tổ chức theo clustering columns. Nếu dùng:

```sql
CREATE TABLE events_by_tenant (
    tenant_id text,
    occurred_at timestamp,
    event_id timeuuid,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

thì toàn bộ sự kiện của một tenant có thể tích lũy vào **một partition logic** qua nhiều năm. Với tenant lớn, partition có thể nặng khi đọc, repair, compaction và xử lý tombstone; một tenant truy cập dày đặc cũng khiến replica của partition đó bị nóng.

Tìm dấu hiệu bằng metrics read/write latency per table/node, request timeout, pending compaction, tombstone scan, phân phối token và công cụ quản trị phù hợp phiên bản. Trong nhiều triển khai, các lệnh như `nodetool tablestats` và `nodetool tablehistograms` cung cấp thống kê hữu ích. Cần dùng công cụ/phiên bản của cụm thực tế để xác nhận kích thước và các partition lớn; thống kê table không nhất thiết chỉ ra ngay key cụ thể.

### 9.2. Bucketing theo thời gian và số bucket

Một schema có thể chia dữ liệu theo ngày, thêm bucket cho tenant rất lớn:

```sql
CREATE TABLE events_by_tenant_bucket (
    tenant_id text,
    day_bucket date,
    bucket_id tinyint,
    occurred_at timestamp,
    event_id timeuuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, day_bucket, bucket_id),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Quy tắc phía Java:

```java
LocalDate day = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();

// Hàm bucket cố định, ổn định giữa các producer/version.
int bucket = Math.floorMod(eventId.hashCode(), bucketCount);

// Ghi vào partition (tenantId, day, bucket).
// Kết quả đọc timeline một ngày có thể cần đọc nhiều bucket
// song song có giới hạn rồi merge theo occurredAt/eventId.
```

Các giả định cần nêu rõ:

- `bucketCount` có thể là 1 với tenant thường và lớn hơn cho tenant có tải cao; nếu thay đổi giữa các thời kỳ, lưu mapping/version để biết nơi đọc dữ liệu cũ. Tránh thay quy tắc băm tùy tiện.
- `eventId.hashCode()` chỉ minh họa chọn bucket; khi vận hành nhiều ngôn ngữ và service phải định nghĩa hàm hash tương thích, có phân bố tốt và ổn định theo hợp đồng dữ liệu.
- Đọc timeline toàn ngày có thể phải fan-out tới `bucketCount` partition, merge và phân trang với cursor tương ứng. Đặt giới hạn đồng thời và giới hạn khoảng thời gian.
- Tránh `ALLOW FILTERING` như biện pháp thường trực cho truy vấn latency-sensitive không phù hợp partition key; hãy thiết kế bảng theo truy vấn hoặc materialized read model phù hợp.
- TTL và xóa dữ liệu có thể tạo tombstone; kết hợp retention, compaction strategy và khối lượng đọc thực tế trong thử nghiệm.

### 9.3. Coordinator và replica

Một truy vấn Cassandra được gửi tới coordinator, rồi tùy consistency level nó làm việc với các replica chứa partition liên quan. **Token-aware routing** của driver giúp client chọn coordinator phù hợp khi biết partition key; nó không giải quyết partition quá lớn hoặc hot partition về bản chất.

Multi-partition read và các truy vấn tổng hợp qua nhiều partition có thể tạo fan-out ở coordinator hoặc trong ứng dụng. Không dùng `SELECT *` trên tập rộng và kỳ vọng cluster tự động tổng hợp nhanh; cần đo số partition chạm tới, lượng dữ liệu mỗi partition và số request từ client.

## 10. Neo4j: fan-out duyệt graph và node có bậc quan hệ cao

### 10.1. Một truy vấn có thể nở tập trung gian

Ví dụ lấy đơn hàng của người dùng thông qua quan hệ:

```cypher
PROFILE
MATCH (t:Tenant {id: $tenantId})<-[:BELONGS_TO]-(u:User)-[:CREATED]->(o:Order)
WHERE o.createdAt >= $from
RETURN o.id AS id, o.createdAt AS createdAt
ORDER BY createdAt DESC
LIMIT 50;
```

Nếu `Tenant` nối với hàng triệu `User` và mỗi user có nhiều `Order`, bước expand và sort có thể xử lý một tập trung gian rất lớn trước khi trả 50 hàng. `LIMIT 50` **không bảo đảm** toàn bộ truy vấn chỉ chạm 50 quan hệ, đặc biệt khi cần sort hoặc filter sau traversal.

Đánh giá trong `PROFILE` / `EXPLAIN`: số hàng tại từng operator, `DbHits`, index seek/scan, số lần expand, sort, eager/materialization và memory. `PROFILE` **thực thi truy vấn**, nên phải thận trọng với query ghi hoặc query chi phí cao.

### 10.2. Đổi điểm bắt đầu truy vấn

Nếu nghiệp vụ chỉ cần đơn hàng của một tenant theo thời gian, có thể cân nhắc model và chỉ mục cho phép bắt đầu từ `Order`:

```cypher
CREATE RANGE INDEX order_tenant_created IF NOT EXISTS
FOR (o:Order) ON (o.tenantId, o.createdAt);
```

```cypher
PROFILE
MATCH (o:Order {tenantId: $tenantId})
WHERE o.createdAt >= $from
RETURN o.id AS id, o.createdAt AS createdAt
ORDER BY createdAt DESC
LIMIT 50;
```

Truy vấn thứ hai có thể giúp tránh quét quan hệ từ hub nếu model lưu thuộc tính tenant trực tiếp trên order và index phù hợp. **Không mặc định** index sẽ được dùng tối ưu trong mọi phiên bản; kiểm tra plan/`DbHits` dưới dữ liệu và tham số thực tế. Các ràng buộc phân quyền theo tenant, quyền nhìn đơn hàng và tính nhất quán giữa property và graph relationship vẫn phải được giải quyết trong service/định dạng dữ liệu.

Với traversal theo độ sâu, giới hạn chiều dài và tập quan hệ phù hợp:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS*1..3]->(v:User)
RETURN DISTINCT v.id AS id
LIMIT 100;
```

Giới hạn độ sâu 3 giảm không gian tìm kiếm so với đường đi vô hạn nhưng có thể vẫn tạo nhiều path với node bậc lớn. `LIMIT` sau traversal không thay thế giới hạn fan-out và tối ưu hóa điểm khởi đầu; đo plan thực tế.

## 11. Đo độ trễ từ ứng dụng Java thay vì chỉ nhìn database

Driver có connection pool, retry, backpressure, timeout, batch và queue; vì thế **database execution time** khác **end-to-end API latency**. Để phân biệt, theo dõi cả chiều ứng dụng:

- Thời gian chờ lấy connection, số connection đang dùng, queue và timeout.
- Số request/round-trip mỗi logical operation; cảnh báo N+1 truy vấn và quá nhiều lần fan-out từ service.
- Thời gian parse/serialize payload, chuyển `Document`/`Row`/`Record` sang DTO, và thời gian merge/sort kết quả.
- Số retry, backoff và tỉ lệ lỗi theo loại thao tác; retry tăng cao có thể khuếch đại hot partition.
- Phân loại latency cho read, write, batch, cache hit/miss và query shape.

Ví dụ Micrometer ghi thời gian của một operation. Chỉ gắn nhãn **cardinality thấp** như loại kho và loại truy vấn:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class ObservedOrderQuery {
    private final MeterRegistry registry;
    private final OrderRepository orders;

    public ObservedOrderQuery(MeterRegistry registry, OrderRepository orders) {
        this.registry = registry;
        this.orders = orders;
    }

    public List<OrderView> listForTenant(String trustedTenantId) {
        Timer.Sample sample = Timer.start(registry);
        try {
            // Repository phải lọc theo tenant và giới hạn trang dữ liệu.
            return orders.findRecentForTenant(trustedTenantId, 50);
        } finally {
            sample.stop(Timer.builder("nosql.operation.duration")
                .tag("store", "mongodb")
                .tag("operation", "orders.list_recent")
                .register(registry));
        }
    }
}
```

`OrderRepository`, `OrderView` và method `findRecentForTenant` trong ví dụ là hợp đồng ứng dụng cần triển khai theo model đang dùng; mã minh họa cách đo, không phải repository copy-paste hoàn chỉnh. Không dùng `trustedTenantId`, `orderId`, nguyên văn query hay raw cache key làm metric tag.

Thời gian trong Timer đo thao tác phía client; nếu cần tách queue/transport/DB, phối hợp metrics driver và tracing sampling. Không bật log payload hoặc command đầy đủ ở mức production theo mặc định vì chi phí và dữ liệu nhạy cảm.

### 11.1. Đặt ngân sách fan-out cho endpoint

Giả sử endpoint cần hiển thị timeline 7 ngày ở Cassandra, schema có 8 bucket/ngày. Một yêu cầu có thể tạo `7 × 8 = 56` partition read. Nếu có 100 request đồng thời và tất cả phát 56 lệnh ngay lập tức, tải đột biến có thể rất lớn.

Giải pháp thực tế:

1. Chỉ truy vấn khoảng thời gian/ngữ cảnh người dùng thực sự cần.
2. Đặt giới hạn số partition, limit trên từng partition và tổng số kết quả.
3. Dùng concurrency bound cho fan-out; timeout và cancellation có kiểm soát.
4. Merge theo sort key toàn cục và dùng cursor rõ ràng để phân trang.
5. Khi nhu cầu lặp lại, cân nhắc mô hình đọc được tiền tổng hợp thay vì tạo lại fan-out mỗi request.

Cẩn thận: chỉ giới hạn đồng thời có thể giảm tải database nhưng làm tăng latency/queue ở ứng dụng. Cần đo p99, throughput và error rate cùng nhau.

## 12. Quy trình điều tra một sự cố hiệu năng

### Bước 1 — Chốt triệu chứng và phạm vi

Viết vấn đề thành câu kiểm chứng được, ví dụ: “Từ 14:05 đến 14:30, p99 `GET /orders/recent` vượt 800 ms, throughput 2.000 rps, lỗi timeout 2%, chỉ tập trung ở tenant A.”

Lấy baseline trước khi thay cấu hình: latency distribution, request rate, tài nguyên node, query shape, cache hit rate và traffic theo tenant/operation đã nhóm.

### Bước 2 — Xác định dạng bất thường

| Quan sát | Giả thuyết ưu tiên | Kiểm chứng tiếp |
| --- | --- | --- |
| Một Redis node nóng, một logical key chiếm đa số GET/INCR | Hot key hoặc hot slot | Sample top keys/slot, commandstats, LFU hoặc telemetry service |
| Một Cassandra table có đọc chậm, partition size/tombstone cao | Large partition/tombstone scan | Partition distribution, schema, tracing, read path và TTL |
| MongoDB query trả 50 rows nhưng `docsExamined` rất lớn, chạm nhiều shard | Thiếu index hoặc scatter-gather | `explain` tại `mongos`, shard key và filter |
| Neo4j query có nhiều `Expand`/`DbHits`, sort lớn | Graph fan-out/hub node | `PROFILE`, độ bậc quan hệ và điểm bắt đầu |
| DB latency ổn nhưng app p99 cao | Pool, queue, network, GC hoặc retry | Client pool metrics, trace, RTT, GC, timeout/retries |

### Bước 3 — Tái hiện với mẫu dữ liệu đúng phân bố

Dữ liệu test phải có **skew tương tự production**, ví dụ một tenant chiếm 50% traffic, một số key rất nóng, phân bố thời gian nhiều năm và graph có hub bậc cao. Tạo dữ liệu random đều có thể che toàn bộ nguyên nhân.

Dùng replay được kiểm soát hoặc load test trong môi trường cô lập; tránh làm tăng tải production khi sự cố đang xảy ra. Cần phân biệt tăng tổng request với tăng số request vào **cùng** key.

### Bước 4 — Thử từng thay đổi, kiểm tra chi phí chuyển chỗ

- Nếu thêm index: đo read amplification giảm bao nhiêu, chi phí write và bộ nhớ tăng bao nhiêu.
- Nếu đổi shard/partition key: đo độ lệch tải giảm và fan-out đọc tăng bao nhiêu.
- Nếu cache local: đo hit ratio và tính mới dữ liệu, không làm tăng rủi ro trả dữ liệu cũ ngoài chính sách.
- Nếu thêm bucket: đo partition size tối đa và số partition mỗi request.
- Nếu precompute read model: đo độ trễ đồng bộ, tính nhất quán và tài nguyên cập nhật.

Chỉ kết luận tối ưu thành công khi **SLO người dùng và tải hệ thống cùng cải thiện**, không chỉ một đồ thị CPU đẹp hơn.

## 13. So sánh trước và sau bằng một bảng đo

Ví dụ kết quả thử nghiệm **minh họa** sau khi sửa truy vấn MongoDB và đưa một phần đọc lặp lại vào cache. Các con số không phải benchmark của MongoDB/Redis:

| Chỉ số | Trước | Sau | Diễn giải |
| --- | ---: | ---: | --- |
| API p95 | 180 ms | 75 ms | Độ trễ phần lớn request giảm. |
| API p99 | 920 ms | 210 ms | Giảm đuôi độ trễ. |
| MongoDB documents examined / returned | 120.000 / 50 | 120 / 50 | Ít bản ghi bị quét hơn. |
| Shard chạm tới / request | 6 | 1 | Truy vấn định tuyến chọn lọc hơn. |
| Max/avg ops giữa các node | 3,8 | 1,5 | Phân bố tải tốt hơn. |
| Lỗi timeout | 1,8% | 0,2% | Cần tiếp tục quan sát ở peak dài hơn. |

Một trường hợp khác có thể giảm `max/avg` nhưng tăng p99 vì phải merge 16 bucket. Vì vậy, không dùng một chỉ số để khẳng định hiệu năng tốt lên. Khi so sánh, giữ ổn định request mix, concurrency, dữ liệu, warm-up, mức cache và thời gian chạy.

## 14. Những cách sửa có thể khiến hệ thống tệ hơn

1. **Thêm node nhưng giữ một khóa nóng:** nhiều node không tự chia một object Redis hoặc một partition Cassandra có key cố định.
2. **Thêm bucket vô hạn:** ghi có thể đều hơn nhưng đọc phải fan-out nhiều nơi và merge phức tạp.
3. **Đặt mọi key Redis vào một hash tag:** tiện multi-key operation nhưng dồn tải lên một slot.
4. **Thêm index cho mọi biến thể lọc MongoDB:** tăng chi phí ghi, dung lượng index và thời gian bảo trì; index không sửa shard key sai.
5. **Phân trang chỉ dựa trên offset sâu:** database vẫn phải đọc/bỏ qua phần lớn dữ liệu dù API chỉ trả vài chục hàng.
6. **Bật tracing/slow query logging toàn bộ dữ liệu quá lâu:** công cụ quan sát có thể tăng tải hoặc ghi thông tin nhạy cảm.
7. **Retry ồ ạt khi node đã nghẽn:** request retry khuếch đại hotspot; cần timeout/backoff/jitter, giới hạn concurrency và phân loại lỗi có thể retry.
8. **Bỏ qua consistency khi cache hoặc precompute:** tốc độ có thể tăng nhưng dữ liệu không còn đạt yêu cầu nghiệp vụ.
9. **Gom mọi dữ liệu vào một document hoặc một graph hub:** tạo điểm tập trung CPU/bộ nhớ và giới hạn khả năng chia tải.
10. **Đánh giá bằng tải đều:** không phát hiện được vấn đề của tenant hoặc key đặc biệt lớn trong production.

## 15. Bài tập thực hành

**Bối cảnh:** hệ thống Java ghi sự kiện đơn hàng ở Cassandra, lưu đơn ở MongoDB sharded cluster, cache mã ưu đãi trong Redis Cluster và tìm liên hệ khách hàng ở Neo4j. Một tenant tạo 45% đơn mới, key `campaign:current` được đọc với tần suất cao và endpoint timeline chậm khi mở nhiều ngày.

Hãy triển khai một báo cáo chẩn đoán ngắn, có bằng chứng:

1. Lập dashboard với p50/p95/p99, throughput, error rate, CPU/node, hot-key share hoặc thống kê tương ứng, partition size và số nơi mỗi request chạm tới. Giải thích tại sao nhìn trung bình toàn cụm chưa đủ.
2. Trên Redis, phân biệt hot key với big key; mô tả cách lấy mẫu an toàn và chiến lược giảm tải đọc. Nêu ảnh hưởng của hash tag tới hash slot.
3. Trên MongoDB, dùng `explain("executionStats")` đánh giá query danh sách đơn theo tenant; chỉ ra chỉ mục có thể hỗ trợ và cách kiểm tra query target một hay nhiều shard.
4. Trên Cassandra, đề xuất partition key theo `tenant + day + bucket`, chọn số bucket dựa trên số liệu và tính ngân sách fan-out cho timeline 7 ngày.
5. Trên Neo4j, chạy `PROFILE` trên truy vấn qua hub và truy vấn bắt đầu từ node có index; so sánh rows/`DbHits` và xác định chỗ mở rộng quá nhiều quan hệ.
6. Tạo kịch bản tải có một hot tenant/hot key và một kịch bản tải phân bố đều; ghi lại p95/p99, max/avg node load, timeout và read amplification trước/sau khi thử thay đổi.

**Tiêu chí đạt:** xác định đúng khóa nóng, phân vùng lớn và fan-out bằng số liệu; phân biệt rõ cách Redis, MongoDB, Cassandra và Neo4j xử lý đơn vị dữ liệu; đề xuất biện pháp phù hợp với từng nguyên nhân và ghi nhận đánh đổi giữa phân bố ghi, chi phí đọc, độ trễ, chi phí vận hành và tính nhất quán.
