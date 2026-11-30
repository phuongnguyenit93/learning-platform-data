# Batch trong Cassandra và lý do không mặc nhiên là cơ chế tăng tốc ghi hàng loạt

## 1. Vấn đề: gom 1.000 câu lệnh thành một batch có nhanh hơn không?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học truy cập các mô hình NoSQL gồm MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Với Cassandra, tư duy thiết kế phải bắt đầu từ **partition key, đường đi của mutation, consistency level và phân bố tải**. Tên lệnh `BATCH` dễ khiến người mới liên tưởng tới JDBC batch hoặc một cơ chế bulk insert có khả năng tăng tốc khi gộp nhiều câu lệnh. Đó là cách hiểu **không đúng một cách tổng quát** với Cassandra.

Giả sử một dịch vụ Java cần ghi 1.000 sự kiện, mỗi sự kiện thuộc một khách hàng khác nhau:

```text
INSERT event WHERE tenant_id='t-1' AND customer_id='c-1'
INSERT event WHERE tenant_id='t-1' AND customer_id='c-2'
...
INSERT event WHERE tenant_id='t-1' AND customer_id='c-1000'
```

Nếu 1.000 câu lệnh được gộp thành một `BEGIN BATCH ... APPLY BATCH`, Cassandra **không tự biến chúng thành một phép ghi phân tán nhanh hơn**. Mỗi partition vẫn cần gửi mutation đến các replica chịu trách nhiệm. Thậm chí một batch lớn trải hàng trăm partition có thể tạo thêm batchlog, áp lực coordinator, hàng đợi, thời gian chờ và vấn đề phục hồi.

Ngược lại, hai hoặc ba thay đổi thuộc **cùng một partition** và cần được xem như một nhóm mutation có thể là trường hợp phù hợp để dùng batch. Cần xác định **mục tiêu của batch** trước khi chọn API Java.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `LOGGED`, `UNLOGGED` và `COUNTER` batch trong CQL.
2. Giải thích **batchlog** và giới hạn giữa **atomicity**, **isolation**, **durability** và **performance**.
3. Xác định partition dựa vào `PRIMARY KEY`, thay vì nhầm partition với bảng, tenant hay tên query.
4. Chọn giữa **batch cùng partition**, **nhiều câu lệnh ghi độc lập bất đồng bộ**, hoặc **thiết kế lại mô hình dữ liệu**.
5. Viết Java dùng DataStax/Apache Cassandra Java Driver 4.x với `PreparedStatement`, `BatchStatement` và `executeAsync` có giới hạn concurrency.
6. Xử lý timeout, retry, idempotency, consistency level và các test cạnh tranh/hiệu năng.
7. Nhận biết trường hợp không nên dùng Cassandra batch để thay transaction đa kho hay ràng buộc ACID kiểu quan hệ.

## 2. Nhắc lại: Cassandra lưu theo partition, không theo một bảng “được cập nhật đồng thời”

Cassandra phân phối dữ liệu dựa trên **partition key**. Trong CQL, `PRIMARY KEY` xác định partition key và các clustering columns. Các hàng có **cùng giá trị partition key trong cùng một bảng** thuộc một logical partition; nhiều partition có thể nằm trên những token ranges/replica khác nhau.

Ví dụ:

```sql
CREATE TABLE order_items_by_order (
    tenant_id text,
    order_id uuid,
    line_no int,
    sku text,
    quantity int,
    unit_price_minor bigint,
    PRIMARY KEY ((tenant_id, order_id), line_no)
) WITH CLUSTERING ORDER BY (line_no ASC);
```

Ở đây:

- `(tenant_id, order_id)` là **composite partition key**.
- `line_no` là **clustering column**.
- Mọi line item của cùng `(tenant_id, order_id)` trong bảng này thuộc một partition.
- Hai `order_id` khác nhau thuộc hai partition khác nhau (trừ khả năng trùng token, chúng vẫn là hai logical partitions).

Đối chiếu:

```sql
CREATE TABLE audit_events_by_customer (
    tenant_id text,
    customer_id text,
    event_id timeuuid,
    payload text,
    PRIMARY KEY ((tenant_id, customer_id), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Hai `customer_id` khác nhau trong cùng tenant là **hai logical partitions**. Đừng nói “đều thuộc tenant t-1, nên một batch là single-partition”.

### 2.1. Partition, replica và coordinator

Khi Java Driver gửi một write:

1. Driver chọn một coordinator thích hợp dựa vào metadata, policy và topology.
2. Coordinator tiếp nhận mutation và phối hợp ghi tới replica sở hữu partition theo replication strategy.
3. Replica ghi theo cơ chế nội bộ, bao gồm commit log/memtable và chính sách đồng bộ tương ứng.
4. Coordinator xác nhận khi điều kiện **consistency level** và trạng thái xử lý phù hợp được đáp ứng.

Một batch trải nhiều partition có thể liên quan nhiều tập replica. **Một request gửi từ Java** không có nghĩa **một thao tác vật lý lên một ổ hay một replica**.

```mermaid
flowchart LR
    A[Java CQL Driver] --> B[Coordinator]
    B --> C[Partition A: replica set A]
    B --> D[Partition B: replica set B]
    B --> E[Partition C: replica set C]
```

### 2.2. Partition size cũng là một giới hạn thiết kế

Gom mọi event của một tenant vào **một partition** để có thể dùng single-partition batch không phải giải pháp chung. Partition quá lớn, nhiều hàng hoặc bị ghi với tốc độ cao có thể gây hotspot, đọc/compaction khó khăn và latency không ổn định. Cassandra thường phù hợp với **partition có giới hạn tăng trưởng theo access pattern**, ví dụ bucket theo thời gian hoặc từng aggregate.

Vì vậy có hai câu hỏi độc lập:

- **Nhiều mutation có thật sự cần cùng partition để bảo vệ một bất biến không?**
- **Partition được chọn có thể chịu tải và vòng đời dữ liệu thực tế không?**

## 3. Ba loại CQL batch cần phân biệt

### 3.1. LOGGED batch

```sql
BEGIN LOGGED BATCH
    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES ('t-1', 11111111-1111-1111-1111-111111111111, 1, 'p-42', 2, 125000);

    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES ('t-1', 11111111-1111-1111-1111-111111111111, 2, 'p-51', 1, 99000);
APPLY BATCH;
```

**LOGGED** là loại batch mặc định khi chỉ ghi `BEGIN BATCH` theo ngữ nghĩa CQL thông thường. Với logged batch liên quan nhiều partition, Cassandra sử dụng **batchlog** để hỗ trợ bảo đảm eventual atomicity của nhóm mutation theo mô hình lỗi được hỗ trợ. Đây **không phải redo log nghiệp vụ để lưu tất cả sự kiện mãi mãi**.

Một số tối ưu của Cassandra có thể bỏ qua việc ghi batchlog không cần thiết cho batch đơn partition vì phạm vi partition đã có đặc tính atomic của nó. Không nên tự kết luận rằng mọi `BEGIN LOGGED BATCH` đều tạo cùng chi phí batchlog trong mọi trường hợp/phiên bản.

### 3.2. UNLOGGED batch

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES ('t-1', 11111111-1111-1111-1111-111111111111, 3, 'p-68', 1, 78000);

    UPDATE order_items_by_order
    SET quantity = 4
    WHERE tenant_id = 't-1'
      AND order_id = 11111111-1111-1111-1111-111111111111
      AND line_no = 1;
APPLY BATCH;
```

**UNLOGGED** tránh batchlog riêng cho batch. Vì vậy, với **multi-partition unlogged batch**, nếu gặp lỗi có thể chỉ một phần mutation được áp dụng. Với các mutation thuộc **một partition** theo semantics Cassandra được hỗ trợ, có những bảo đảm atomic ở phạm vi partition mà ứng dụng có thể khai thác. Không mở rộng bảo đảm đó sang nhiều partition hoặc coi nó như một transaction ACID phân tán có rollback.

**UNLOGGED không có nghĩa “không ghi commit log” của replica.** Batchlog (metadata hỗ trợ atomicity cho logged batch) và commit log của mỗi replica là **hai cơ chế khác nhau**. Dùng `UNLOGGED` không tắt đường bảo vệ ghi thông thường của Cassandra.

### 3.3. COUNTER batch

Các cột `counter` có cơ chế cập nhật riêng và có loại batch riêng:

```sql
CREATE TABLE views_by_article (
    tenant_id text,
    article_id text,
    view_count counter,
    PRIMARY KEY ((tenant_id), article_id)
);

BEGIN COUNTER BATCH
    UPDATE views_by_article
    SET view_count = view_count + 1
    WHERE tenant_id = 't-1' AND article_id = 'a-42';

    UPDATE views_by_article
    SET view_count = view_count + 1
    WHERE tenant_id = 't-1' AND article_id = 'a-51';
APPLY BATCH;
```

Counter mutation **không idempotent**: nếu kết quả timeout chưa rõ và client gửi lại, bộ đếm có thể tăng hai lần. Counter batch không được dùng để trộn tùy ý counter statements với non-counter statements. Cần kiểm tra giới hạn, contention và semantics counter theo phiên bản đang chạy; nó không phải một phép `UPDATE ... SET x = x + 1` ACID tổng quát.

### 3.4. Bảng so sánh nhanh

| Tiêu chí | LOGGED | UNLOGGED | COUNTER |
|---|---|---|---|
| Mục tiêu chính | Bảo đảm nhóm mutation được phối hợp theo batchlog khi cần | Gom mutation không cần batchlog | Nhóm cập nhật counter |
| Batchlog cho multi-partition | Có theo cơ chế logged batch | Không | Cơ chế dành riêng counter, không xem là logged batch thường |
| Với nhiều partition gặp lỗi | Có cơ chế replay để eventual atomicity theo điều kiện phù hợp | Có thể chỉ áp dụng một phần | Không dùng để tuyên bố exactly-once |
| Có isolation xuyên partition? | **Không** | **Không** | **Không** |
| Giảm latency/nhanh hơn lệnh riêng? | **Không mặc định**; có thể chậm hơn | **Không mặc định** | **Không mặc định** |
| Dùng cho counters? | Không trộn counter thường với non-counter | Không dùng thay counter batch | Có |
| Rủi ro cần kiểm tra | Batchlog overhead, batch lớn, timeout | Partial application, coordinator hotspot | Retry nhân delta, semantics counter |

## 4. Atomicity không giống isolation hoặc ACID transaction

Đây là điều dễ nhầm nhất khi đọc từ “atomic” trong tài liệu Cassandra.

### 4.1. Eventual atomicity của logged batch

Khi một logged batch chứa nhiều mutation, batchlog giúp Cassandra **tiếp tục phát những mutation còn thiếu** khi một số node/coordinator gặp sự cố, trong phạm vi các điều kiện phục hồi được hỗ trợ. Mục tiêu là cuối cùng các mutation của batch được áp dụng nhất quán theo cơ chế batch.

Nhưng điều đó **không có nghĩa mọi reader đồng thời chỉ thấy toàn bộ trạng thái trước hoặc toàn bộ trạng thái sau trên các partition khác nhau**. Mỗi mutation có thể được áp dụng tới các replica/partition ở những thời điểm khác nhau.

Ví dụ:

```text
T1  LOGGED BATCH gồm write A vào partition P1 và write B vào P2.
T2  Coordinator/replicas bắt đầu xử lý batch.
T3  Một reader đọc P1 và nhìn thấy A.
T4  Reader khác đọc P2 nhưng chưa quan sát được B.
T5  Các write còn thiếu được hoàn tất/replayed theo cơ chế hỗ trợ.
```

Đây là minh họa **không có isolation xuyên partition**, không khẳng định mọi execution đều theo đúng timeline này. Khi kết hợp với read/write consistency level, repair và lỗi mạng, trạng thái quan sát được còn phụ thuộc các thành phần đó.

### 4.2. Single-partition batching có phạm vi hẹp hơn

Khi nhiều mutation nằm trong cùng một partition, Cassandra có những bảo đảm atomicity/isolation ở **phạm vi partition** cho batch được hỗ trợ. Đây là một lý do hợp lệ để gom các line item của cùng Order vào một partition và cập nhật chúng theo một batch ngắn.

Tuy nhiên:

- Không gộp mutation của **hai bảng khác nhau** thành “một partition” chỉ vì chúng dùng cùng giá trị `tenant_id` hoặc `order_id`.
- Không xem “single partition atomicity” là serializable transaction với constraint xuyên nhiều aggregate.
- Không suy diễn một batch gồm nhiều dòng luôn cung cấp snapshot isolation cho mọi query/paging/replica đọc song song.
- Nếu có yêu cầu kiểm tra điều kiện cạnh tranh như “chỉ tạo nếu chưa có”, cần xem xét **LWT/conditional update** và giới hạn của nó, không chỉ dùng batch.

### 4.3. BATCH không bảo đảm rollback như cơ sở dữ liệu quan hệ

Một transaction trong RDBMS thường được người học gắn với các khái niệm BEGIN/COMMIT/ROLLBACK, isolation level và constraint. Cassandra `BEGIN BATCH ... APPLY BATCH` **không cung cấp cùng một tập semantics**. Đặc biệt:

- Không có cơ chế application-side `ROLLBACK BATCH` cho mọi mutation đã nhìn thấy trên các partition.
- Logged batch không cho phép code Java “quay ngược một phần giao dịch” theo ý muốn sau khi phát hiện lỗi business ở bước sau.
- Không tạo isolation xuyên partition và không thực hiện một điều kiện nghiệp vụ tùy ý trên các partition xa nhau như một serializable transaction.
- Không mở transaction sang Redis cache, MongoDB document hoặc Neo4j graph.

**Hãy xác định chính xác bất biến cần bảo vệ**, thay vì dùng từ “atomic” như lời hứa chung cho mọi trường hợp.

## 5. Batchlog là gì và vì sao tạo thêm chi phí?

Để hiểu vì sao batch không phải mặc định nhanh hơn, cần quan sát đường đi của một **logged batch trải nhiều partition**.

```mermaid
flowchart TD
    A[Java gửi LOGGED BATCH] --> B[Coordinator nhận nhóm mutation]
    B --> C[Phối hợp lưu batchlog tại các node phù hợp]
    C --> D[Chuyển mutation P1 tới replica của P1]
    C --> E[Chuyển mutation P2 tới replica của P2]
    C --> F[Chuyển mutation P3 tới replica của P3]
    D --> G[Theo dõi trạng thái hoàn tất]
    E --> G
    F --> G
    G --> H[Dọn batchlog khi đủ điều kiện]
    C -. coordinator gặp sự cố .-> I[Batchlog replay các mutation cần tiếp tục]
```

Sơ đồ khái niệm không mô tả chính xác từng RPC hoặc thời điểm ACK của mọi phiên bản Cassandra. **Batchlog** là cơ chế để Cassandra có thể phục hồi/phát lại phần mutation của logged batch theo quy tắc vận hành; nó **khác**:

- **Commit log:** log tại replica phục vụ bảo vệ những write trước khi memtable được flush thành SSTable.
- **Hints/hinted handoff:** cơ chế hỗ trợ chuyển write cho replica tạm thời không sẵn sàng theo điều kiện được hỗ trợ.
- **CDC/outbox:** cách hệ thống phát thay đổi cho consumer nghiệp vụ.
- **Backup/PITR:** cơ chế độc lập để khôi phục sau mất dữ liệu hay xóa nhầm.

### 5.1. Thêm batchlog không tự giảm số mutation

Một batch gồm 200 partition vẫn cần làm việc với 200 logical partitions và các replica của chúng. Logged batch thậm chí có thêm công việc:

1. Phân tích/đóng gói danh sách statement thành batch.
2. Phối hợp ghi batchlog khi batch trải nhiều partition.
3. Phân phối các mutation đến replica phù hợp.
4. Theo dõi hoàn tất và dọn batchlog.
5. Trong trường hợp lỗi, xử lý replay/timeout và các tác động phụ.

Đây là **chi phí để đổi lấy semantics của batch**, không phải cơ chế “buffer 200 INSERT rồi gửi một lần cho một ổ đĩa”.

### 5.2. Tính bền vững còn phụ thuộc consistency level

Số replica cần ACK một write được chi phối bởi **consistency level** được cấu hình, ví dụ `ONE`, `LOCAL_QUORUM` hoặc `QUORUM` khi phù hợp topology. Batchlog không tự thay yêu cầu replica acknowledgement, và việc batch được coordinator tiếp nhận không có nghĩa mọi replica đã có cùng dữ liệu tức thì.

Khi gặp timeout, cần phân biệt:

- **Client không nhận phản hồi**: có thể mutation đã được áp dụng một phần, hoàn toàn hoặc còn đang được phát lại.
- **Server báo lỗi không thỏa consistency level**: không thể suy ra mọi replica đều không nhận mutation.
- **Logged batch cần replay**: có thể còn các thay đổi tiếp tục xuất hiện sau khi client đã ghi nhận lỗi.
- **UNLOGGED multi-partition batch**: không có batchlog để phục hồi phần thiếu theo semantics logged batch.

Vì vậy sau một batch timeout, **không được tự gọi lại toàn bộ batch với các mutation không idempotent** rồi coi đó là cách bảo đảm hoàn tất.

## 6. Vì sao batching nhiều partition có thể chậm hơn?

Một số nhà phát triển đến Cassandra từ JDBC và quen với:

```java
// Ví dụ về quan niệm JDBC, KHÔNG phải API cho Cassandra:
preparedStatement.addBatch();
preparedStatement.executeBatch();
```

Trong RDBMS, server có thể gom các insert vào một transaction hoặc tối ưu network/SQL execution theo cơ chế riêng. **Cassandra là hệ phân tán theo partition**: một batch không biến hàng nghìn partition thành một đơn vị dữ liệu vật lý được ghi cùng lúc trên một node.

### 6.1. Những nguồn chi phí chính

| Nguồn chi phí | Batch nhiều partition | Những write độc lập có kiểm soát |
|---|---|---|
| Coordinator | Một coordinator có thể phải điều phối rất nhiều mutation | Token-aware driver có thể phân tải qua coordinator phù hợp |
| Batchlog | LOGGED batch có thể tạo thêm công việc ghi và dọn batchlog | Không cần batchlog cho các write riêng |
| Đường mạng | Một request ban đầu nhưng vẫn có nhiều fan-out RPC | Nhiều request, có thể pipeline/concurrent qua nhiều connection |
| Độ trễ hoàn tất | Batch có thể bị kéo bởi partition/replica chậm | Có thể quan sát/retry từng write riêng |
| Backpressure | Một batch lớn tạo tải đột ngột tại coordinator | Có thể giới hạn số operation đồng thời |
| Lỗi | Timeout khó xác định từng mutation đã được áp dụng hay chưa | Có thể gắn operation ID/đếm lỗi cho từng write |
| Memory | Batch lớn tiêu tốn memory cho nội dung và trạng thái xử lý | Window nhỏ, streaming có giới hạn |

**Gửi ít round-trip từ Java không đồng nghĩa tăng throughput toàn cluster.** Độ trễ một request có thể thấp ở mạng đơn giản, nhưng CPU, network fan-out, batchlog và độ lệch tải khiến throughput/độ trễ p99 xấu đi khi số partition tăng.

### 6.2. Trường hợp nào batch có thể hữu ích?

- **Nhóm mutation cần atomicity theo semantics Cassandra** và có số lượng nhỏ, rõ giới hạn.
- **Nhiều statement trong cùng một partition**, khi business operation muốn ghi đồng bộ nhiều hàng thuộc một aggregate.
- **Một số use case cần tính tiện lợi của grouped mutation** và đã kiểm chứng tradeoff trên cluster thật.

Không nên chọn batch chỉ vì:

- Có 100.000 rows cần import.
- Thấy `BATCH` trùng tên với JDBC batch.
- Muốn “giảm số request tới Cassandra”, nhưng mỗi hàng thuộc partition khác nhau.
- Muốn một transaction xuyên nhiều partition có isolation mạnh.
- Đang thiếu thiết kế queue/concurrency/rate limit tại Java client.

### 6.3. “BATCH càng lớn càng nhanh” là một anti-pattern

Giả sử có 100.000 event cần nhập. Nếu mỗi event thuộc một customer partition khác nhau, tạo một logged batch chứa tất cả event có thể:

- Đẩy dữ liệu rất lớn vào một request và coordinator.
- Gây cảnh báo hoặc từ chối vì kích thước batch vượt các ngưỡng cấu hình.
- Làm một partition/replica chậm kéo theo toàn bộ request.
- Tăng retry cost; khi lỗi, không biết phần nào của yêu cầu dài đã được áp dụng.
- Gây spike batchlog/commit log/memtable hoặc áp lực GC/network.

Cassandra có các ngưỡng cảnh báo và từ chối batch theo kích thước, ví dụ họ cấu hình `batch_size_warn_threshold_in_kb` và `batch_size_fail_threshold_in_kb` trên những phiên bản áp dụng. **Không nên hardcode một “giới hạn 5 KB/50 KB” như chuẩn của mọi deployment**; thông số, hành vi và phiên bản cần xác minh trên cluster thực.

## 7. Quy tắc chọn giải pháp theo partition và bất biến

Một decision table ngắn:

| Nhu cầu | Lựa chọn ưu tiên để đánh giá | Vì sao? |
|---|---|---|
| Ghi ba line item của **cùng Order partition** | Batch ngắn cùng partition hoặc thiết kế mutation phù hợp | Một logical aggregate, phạm vi thao tác gọn |
| Ghi 10.000 event của **10.000 customer partitions** | Prepared statements + async writes có concurrency giới hạn | Phân tải tới nhiều replica, tránh batchlog/coordinator hotspot |
| Muốn hai partition cuối cùng đều được áp dụng sau lỗi tạm thời | LOGGED batch nhỏ nếu semantics đủ và phù hợp | Batchlog hỗ trợ eventual atomicity nhưng không isolation |
| Muốn mọi reader thấy hai partition đổi trạng thái đúng cùng một thời điểm | **Không giải được chỉ bằng Cassandra batch** | Không có cross-partition isolation |
| Ghi lượt xem dạng counter | Counter update/counter batch khi hợp lý | Non-idempotent; không dùng logged/regular batch tùy tiện |
| Cần “chỉ trừ tồn kho nếu còn” | Conditional update/LWT hoặc source phù hợp, không chỉ BATCH | Bất biến phụ thuộc kiểm tra cạnh tranh |
| Ghi sự kiện và cập nhật Redis, MongoDB, Neo4j | Command/outbox/workflow + idempotent consumers | Cassandra batch không mở transaction đa kho |
| Muốn nhập dữ liệu lớn theo file | Bulk loading/data pipeline theo công cụ/version phù hợp | Cần partitioning, streaming, pacing và giám sát |

### 7.1. Hãy nhóm theo **partition key**, không nhóm theo tên bảng

Sai:

```text
1000 INSERT cùng bảng audit_events_by_customer
-> “Cùng bảng nên một batch sẽ nhanh.”
```

Đúng:

```text
Phân tích PRIMARY KEY ((tenant_id, customer_id), event_id).
Nếu customer_id khác nhau -> khác logical partition.
Ghi độc lập có giới hạn concurrency thường phù hợp hơn
khi không cần eventual atomicity của cả 1000 events.
```

Tất cả rows cùng keyspace hay cùng datacenter **không làm chúng thành một partition**. Hai bảng có cùng partition key columns và cùng values vẫn là **hai logical partitions khác nhau**, do đó không mặc nhiên hưởng semantics single-partition batch.

### 7.2. Mô hình dữ liệu cần bám vào truy vấn

Nếu ứng dụng thường đọc tất cả line item theo một order, partition `(tenant_id, order_id)` có lý do rõ ràng. Nếu ứng dụng truy vấn event theo customer và time bucket, partition có thể là `(tenant_id, customer_id, day_bucket)` để tránh partition tăng không giới hạn.

Đừng thay partition key chỉ để “đưa tất cả writes vào một batch”; nó còn quyết định load balance, kích thước partition, cách query, clustering và retention/TTL. Một thay đổi partition key thường là **thay đổi schema và migration dữ liệu**, không phải một option Java.

## 8. Các ví dụ CQL: đúng phạm vi và phản ví dụ

### 8.1. Batch nhỏ cùng một partition

Với bảng `order_items_by_order` đã tạo ở phần 2:

```sql
BEGIN UNLOGGED BATCH
    INSERT INTO order_items_by_order
      (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES
      ('t-1', 11111111-1111-1111-1111-111111111111, 1, 'p-42', 2, 125000);

    INSERT INTO order_items_by_order
      (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES
      ('t-1', 11111111-1111-1111-1111-111111111111, 2, 'p-51', 1, 99000);
APPLY BATCH;
```

Cả hai hàng có partition key `('t-1', 11111111-...)`. Đây là một trường hợp có thể cân nhắc batch khi tạo nhiều line item cùng một order, sau khi kiểm tra kích thước partition và semantics bản Cassandra được dùng.

**Không kết luận từ ví dụ rằng câu lệnh này tự tạo được một Order header ở bảng khác hay đã xử lý thanh toán.** Nó chỉ tác động tới partition của bảng line items.

### 8.2. Anti-pattern: một logged batch lớn nhiều partition

```sql
-- PHẢN MẪU: không dùng LOGGED BATCH chỉ để bulk load
-- hàng nghìn khách hàng không liên quan.
BEGIN LOGGED BATCH
    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-1', now(), 'event-A');

    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-2', now(), 'event-B');

    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-3', now(), 'event-C');
APPLY BATCH;
```

Ví dụ có ba customer để dễ đọc, nhưng điều cần tránh là **mở rộng mẫu này lên hàng trăm/hàng nghìn customer chỉ để “gộp write”**. Nếu sự kiện độc lập, các prepared INSERT riêng với concurrency được giới hạn thường dễ phân phối và quan sát hơn.

### 8.3. Không dùng UNLOGGED multi-partition để tự hứa all-or-nothing

```sql
-- KHÔNG dùng ví dụ này nếu cần cả hai partition
-- được bảo đảm khôi phục như một nhóm khi có lỗi.
BEGIN UNLOGGED BATCH
    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-1', now(), 'x');

    INSERT INTO audit_events_by_customer
      (tenant_id, customer_id, event_id, payload)
    VALUES ('t-1', 'c-2', now(), 'y');
APPLY BATCH;
```

Khi gặp lỗi sau khi mutation của một partition được gửi nhưng trước khi mutation còn lại hoàn thành, **không có batchlog riêng** để bảo vệ eventual atomicity như logged batch. Nếu chấp nhận cập nhật một phần vì đó là những event độc lập, cũng không cần phải gộp chúng thành unlogged batch lớn.

### 8.4. Multi-table batch không tạo một partition chung

Giả sử có:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    customer_id text,
    state text,
    PRIMARY KEY ((tenant_id, order_id))
);

CREATE TABLE order_state_by_customer (
    tenant_id text,
    customer_id text,
    order_id uuid,
    state text,
    PRIMARY KEY ((tenant_id, customer_id), order_id)
);
```

Một batch ghi vào hai bảng trên là **nhóm mutation tới hai logical partitions ở hai bảng**. Nó có thể được dùng để duy trì hai denormalized views với eventual atomicity theo logged batch, nhưng **không tạo serializable transaction**, không chống mọi stale read và không thay outbox/reconciliation.

Cần đặc biệt thận trọng khi state thay đổi liên tục: một batch cũ tới muộn có thể đưa một materialized/read view về giá trị cũ nếu không có thiết kế timestamp/version/ordering thích hợp.

## 9. Java Driver 4.x: tạo batch nhỏ có chủ đích

Ví dụ dùng API Java Driver 4.x theo namespace `com.datastax.oss.driver.api.core` và Java 17+. Tên thư viện có thể xuất hiện dưới phân phối DataStax/Apache Cassandra Java Driver tùy phiên bản; cần đối chiếu đúng dependency trong dự án.

Một `CqlSession` thường được quản lý như **thành phần dùng lâu dài** của ứng dụng (hoặc do framework cấp), không tạo một session mới cho mỗi row hay mỗi HTTP request. Driver duy trì connection pool, metadata về token/replica và cơ chế định tuyến phù hợp với topology.

### 9.1. Chuẩn bị statement trước, bind theo từng giá trị

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement insertItem = session.prepare("""
    INSERT INTO order_items_by_order
        (tenant_id, order_id, line_no, sku, quantity, unit_price_minor)
    VALUES (?, ?, ?, ?, ?, ?)
    """);
```

Ở ví dụ, `session` là một `CqlSession` đã kết nối, keyspace phù hợp đã được chọn và bảng được tạo trước. Prepared statement nên được cache/reuse theo cách driver/framework hỗ trợ; **không gọi `prepare` trong vòng lặp 100.000 rows** chỉ để sau đó batch.

### 9.2. Một UNLOGGED batch ngắn cùng partition

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.List;
import java.util.UUID;

record NewOrderLine(
    int lineNo, String sku, int quantity, long unitPriceMinor
) {}

final class OrderItemBatchWriter {
    private final CqlSession session;
    private final PreparedStatement insertItem;

    OrderItemBatchWriter(CqlSession session) {
        this.session = session;
        this.insertItem = session.prepare("""
            INSERT INTO order_items_by_order
                (tenant_id, order_id, line_no,
                 sku, quantity, unit_price_minor)
            VALUES (?, ?, ?, ?, ?, ?)
            """);
    }

    void writeOrderItems(
            String tenantId, UUID orderId, List<NewOrderLine> lines) {
        if (lines.isEmpty() || lines.size() > 50) {
            throw new IllegalArgumentException(
                "Order must contain 1..50 lines");
        }

        var builder = BatchStatement.builder(DefaultBatchType.UNLOGGED)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        for (NewOrderLine line : lines) {
            if (line.lineNo() < 1 || line.quantity() < 1) {
                throw new IllegalArgumentException("Invalid order line");
            }
            BoundStatement write = insertItem.bind(
                tenantId,
                orderId,
                line.lineNo(),
                line.sku(),
                line.quantity(),
                line.unitPriceMinor());
            builder.addStatement(write);
        }

        BatchStatement batch = builder.build();
        session.execute(batch);
    }
}
```

Điểm đáng chú ý:

- **Tất cả line item dùng đúng `(tenantId, orderId)`** nên thuộc một logical partition trong cùng bảng.
- `DefaultBatchType.UNLOGGED` là lựa chọn có chủ đích khi dùng semantics single-partition; không chọn vì cho rằng nó luôn nhanh hơn.
- `LOCAL_QUORUM` chỉ phù hợp khi replication strategy/datacenter và yêu cầu business cho phép; không phải default universal.
- Giới hạn 50 dòng là **quy tắc của ví dụ**, không phải giới hạn Cassandra chuẩn. Cần đo **bytes của batch**, số field, contention và kích thước partition thực tế.
- Trước khi ghi, ứng dụng cần kiểm tra authorization theo tenant, uniqueness của `lineNo` trong command, currency/price rule và các bất biến nghiệp vụ khác.
- Code không tự chống duplicate HTTP operation khi client timeout: insert cùng primary key có thể giữ trạng thái cuối giống nhau nhưng một số side effects hoặc timestamp/version vẫn có thể bị ảnh hưởng.

**Không thay `UNLOGGED` bằng `LOGGED` chỉ để “an toàn hơn” mà không hiểu phạm vi mutation.** Cả hai phải được đánh giá trong bối cảnh partition key, lỗi và yêu cầu nghiệp vụ.

### 9.3. Logged batch cho một nhóm mutation nhiều partition nhỏ

Nếu ứng dụng có một yêu cầu cụ thể cần nhóm hai mutation xuyên partition với eventual atomicity nhưng **không cần isolation mạnh**, có thể cân nhắc:

```java
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;

BatchStatement batch = BatchStatement
    .builder(DefaultBatchType.LOGGED)
    .addStatement(insertA)
    .addStatement(insertB)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

session.execute(batch);
```

`insertA`, `insertB` ở đây là những `BoundStatement` đã được tạo với key đúng, trong phạm vi CQL cho phép. **Ví dụ chỉ minh họa API**, không có nghĩa hai biến nên được tạo tùy ý rồi chạy mà không xét tác động đa partition.

Không dùng logged batch như một **thói quen cho mọi luồng**. Khi một batch liên quan cả nghìn partition, batchlog giúp gì cho yêu cầu nghiệp vụ đó? Nếu không có câu trả lời rõ, thường nên ghi độc lập có kiểm soát.

### 9.4. Batch statement không phải transaction context của Java

Batch trong Driver là **một CQL statement** gồm nhiều bound/simple statements. Nó khác với `ClientSession`/transaction của MongoDB hoặc JDBC connection transaction:

- Không mở một session transaction để Java thực hiện lệnh A, đọc kết quả, rồi thực hiện lệnh B có điều kiện và `commit/rollback` như RDBMS.
- Không chứa tùy ý logic Java phải chạy “giữa hai mutation”.
- Không tạo transaction xuyên hai Cassandra clusters hay Redis/MongoDB/Neo4j.
- Không mặc định giải quyết concurrency business conflict hay duplicate event.

Các biểu thức điều kiện trong CQL phải tuân thủ khả năng conditional update/LWT của Cassandra, không tự được hiểu là một phần mềm khóa serializable xuyên mọi partition.

## 10. Java: ghi nhiều partition bằng async writes có giới hạn

Khi các sự kiện **độc lập**, không cần atomicity trong cùng một nhóm, một mô hình thường phù hợp hơn logged batch lớn là:

1. Chuẩn bị statement một lần.
2. Bind từng event theo partition key.
3. Gửi nhiều request bất đồng bộ với mức concurrency **có giới hạn**.
4. Quan sát kết quả từng write.
5. Chỉ retry theo loại lỗi và tính idempotent của mutation.

### 10.1. Ví dụ với window nhỏ

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.UUID;

record AuditEvent(
    String tenantId,
    String customerId,
    UUID eventId,
    String payload
) {}

final class AsyncAuditWriter {
    private final CqlSession session;
    private final PreparedStatement insertEvent;

    AsyncAuditWriter(CqlSession session) {
        this.session = session;
        this.insertEvent = session.prepare("""
            INSERT INTO audit_events_by_customer
                (tenant_id, customer_id, event_id, payload)
            VALUES (?, ?, ?, ?)
            """);
    }

    void writeAll(List<AuditEvent> events) {
        final int concurrency = 32; // Ví dụ; phải benchmark.

        for (int offset = 0; offset < events.size(); offset += concurrency) {
            int end = Math.min(offset + concurrency, events.size());
            List<CompletableFuture<AsyncResultSet>> pending =
                new ArrayList<>();

            for (int i = offset; i < end; i++) {
                AuditEvent e = events.get(i);
                BoundStatement bound = insertEvent.bind(
                        e.tenantId(), e.customerId(),
                        e.eventId(), e.payload())
                    .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);

                CompletionStage<AsyncResultSet> submitted =
                    session.executeAsync(bound);
                pending.add(submitted.toCompletableFuture());
            }

            CompletableFuture.allOf(
                pending.toArray(CompletableFuture[]::new)
            ).join();
        }
    }
}
```

Mã trên được viết cho Java 17+, minh họa **bounded in-flight operations** theo window. Nó có các giới hạn cần hiểu:

- Mỗi window gửi tối đa 32 request rồi **đợi cả window hoàn tất** mới gửi tiếp; đây không phải scheduler tối ưu throughput. Một writer production có thể dùng semaphore/queue reactive để nạp liên tục khi có slot trống.
- `join()` có thể ném `CompletionException`. Code production cần thu thập lỗi từng event, ghi trạng thái xử lý và quyết định retry theo **event ID** thay vì chỉ log cả batch/window thất bại.
- Không được đóng `CqlSession` trước khi các async requests hoàn tất; session do application quản lý lâu dài.
- Kích thước concurrency 32 không phải “đúng cho mọi cluster”; phải đo độ trễ, in-flight requests, giới hạn driver pool và write latency theo topology.
- Dữ liệu lớn cần **stream/chunk** thay vì tải hàng triệu `AuditEvent` vào RAM bằng một List.
- `eventId` phải được tạo và giữ ổn định **trước các retry**. Ở bảng minh họa, `event_id` là `timeuuid`, nên event ID được tạo thực tế phải là TimeUUID hợp lệ; tạo UUID ngẫu nhiên version 4 rồi bind vào cột `timeuuid` sẽ lỗi.

### 10.2. Tạo TimeUUID đúng loại

Với partition có `event_id timeuuid`, cần sinh ID có semantics phù hợp. DataStax/Apache Cassandra Driver có các tiện ích hoặc cơ chế truyền ID được hỗ trợ theo phiên bản; ví dụ sử dụng UUID version 1 được tạo bởi một generator phù hợp.

**Không mặc định `UUID.randomUUID()` là TimeUUID**: Java method này tạo UUID version 4, khác CQL `timeuuid`. Khi mục tiêu không cần thứ tự thời gian dựa trên UUID, cân nhắc cột `uuid` và một cột timestamp/clustering riêng thay vì tự tạo TimeUUID không chuẩn.

Trong học liệu, có thể để Cassandra tạo `now()` trong một statement riêng, nhưng **tránh dùng `now()` để sinh một event ID mới mỗi lần client retry** nếu yêu cầu dedup/idempotency. Với event cần chống trùng, sinh một ID ổn định ở tầng ứng dụng/nguồn có thẩm quyền rồi dùng nhất quán trong lần thực thi lại.

### 10.3. Vì sao async tốt hơn logged batch lớn cho independent writes?

Async requests cho driver có cơ hội:

- Phân phối các thao tác tới những coordinator phù hợp với partition/token metadata.
- Giữ pipeline bận mà không dồn toàn bộ logic vào một coordinator.
- Quan sát một event nào thất bại và retry event đó theo identity ổn định.
- Thực hiện **backpressure** và điều chỉnh concurrency nếu latency/error rate tăng.
- Tránh batchlog của logged batch không cần eventual atomicity.

Nhưng async **không tự nhanh hơn trong mọi trường hợp**. Nếu gửi không giới hạn, nó có thể gây queue saturation, OOM, overload replicas và timeout hàng loạt. Mục tiêu là **throughput bền vững với tail latency và error rate phù hợp**, không phải số futures lớn nhất.

## 11. Không trộn batch với API async một cách khó kiểm soát

Bạn vẫn có thể gửi **một batch nhỏ** bằng `session.executeAsync(batch)` khi mục tiêu là semantics của batch và muốn tránh block thread Java. Tuy nhiên:

- Bất đồng bộ ở Java **không biến** batch thành nhiều independent operations có kết quả từng mutation.
- Một logged batch multi-partition vẫn mang overhead batchlog và coordinator.
- Hàng nghìn batch chạy đồng thời có thể cùng làm quá tải cluster như hàng nghìn INSERT riêng.
- Timeout của async batch vẫn có vấn đề unknown outcome và retry semantics.

Chọn trước **ranh giới dữ liệu và semantics**, sau đó mới chọn sync/async API.

## 12. Conditional writes và LWT: batch không thay thế kiểm tra cạnh tranh

Một yêu cầu nghiệp vụ thường gặp: “Nếu đơn hàng chưa tồn tại thì tạo; đồng thời gán một trạng thái ban đầu.” Dùng một logged batch chứa các `INSERT` thông thường **không tự đảm bảo điều kiện “chưa tồn tại”**.

### 12.1. Một conditional insert đơn giản

```sql
INSERT INTO orders_by_id
    (tenant_id, order_id, customer_id, state)
VALUES (
    't-1',
    22222222-2222-2222-2222-222222222222,
    'c-42',
    'CREATED'
)
IF NOT EXISTS;
```

`IF NOT EXISTS` là **lightweight transaction (LWT)** theo cơ chế conditional update/CAS được Cassandra hỗ trợ. Kết quả có dấu hiệu `[applied]` để caller phân biệt lần ghi nào thắng. LWT **có chi phí điều phối** và không được dùng như một tùy chọn “để nhanh hơn”.

Trong Java:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

final class ConditionalOrderWriter {
    private final CqlSession session;
    private final PreparedStatement createOnce;

    ConditionalOrderWriter(CqlSession session) {
        this.session = session;
        this.createOnce = session.prepare("""
            INSERT INTO orders_by_id
                (tenant_id, order_id, customer_id, state)
            VALUES (?, ?, ?, ?) IF NOT EXISTS
            """);
    }

    boolean create(
            String tenantId, UUID orderId, String customerId) {
        ResultSet result = session.execute(createOnce.bind(
            tenantId, orderId, customerId, "CREATED"));
        Row first = result.one();
        if (first == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return first.getBoolean("[applied]");
    }
}
```

Nếu `false`, caller phải đọc/đối chiếu bản ghi đã tồn tại: đó có thể là **request lặp** hoặc **xung đột nghiệp vụ khác**. Nếu gặp timeout, không thể tự khẳng định conditional insert chưa áp dụng.

### 12.2. Conditional BATCH có giới hạn, không phải CAS toàn cluster

Một số phiên bản Cassandra cho phép **conditional batch** trong những điều kiện bị giới hạn, thường cần các điều kiện và mutation thuộc phạm vi partition cho phép. Không được suy rằng chỉ cần thêm `IF NOT EXISTS` vào bất kỳ `BEGIN BATCH` chứa nhiều bảng/partition thì có một transaction serializable toàn cluster.

Cần kiểm tra đúng phiên bản server/driver đối với:

- Những CQL statements nào có thể dùng điều kiện.
- Các điều kiện/row nào phải thuộc cùng partition.
- Có thể kết hợp conditional/unconditional mutations ra sao.
- Kết quả `[applied]` được diễn giải thế nào.
- Serial consistency và normal consistency level được chọn thế nào.

Nếu bất biến nằm **trên nhiều partition** và cần cách ly mạnh, xem xét thiết kế aggregate/partition key khác hoặc để một datastore có transaction phù hợp làm nguồn có thẩm quyền.

### 12.3. Cùng bảng nhưng khác partition không có ràng buộc duy nhất toàn cục

Ví dụ một email chỉ được cấp cho một tài khoản trên toàn tenant. Bảng `users_by_id` phân partition theo user ID **không tự đảm bảo uniqueness của email**. Một batch cập nhật user A và một index lookup tự tạo ở partition email không trở thành một unique constraint tổng quát nếu các bước cạnh tranh/đọc/timeout chưa được giải quyết đúng.

Giải pháp có thể là partition ownership theo email với LWT trong phạm vi phù hợp, một workflow cấp phát có idempotency hoặc một nguồn dữ liệu khác có unique constraint theo nghiệp vụ. Chọn theo throughput, mức nhất quán và khả năng vận hành.

## 13. Timestamp, TTL, tombstone và thứ tự mutation trong batch

Cassandra giải quyết xung đột giá trị bằng timestamp của cell và những quy tắc hòa giải riêng, không đơn giản là “lệnh nằm dưới trong batch thì luôn thắng”.

### 13.1. Đừng dựa vào thứ tự câu lệnh trong batch như thứ tự SQL

Ví dụ nguy hiểm:

```sql
BEGIN UNLOGGED BATCH
    UPDATE order_items_by_order
    SET quantity = 2
    WHERE tenant_id = 't-1'
      AND order_id = 11111111-1111-1111-1111-111111111111
      AND line_no = 1;

    UPDATE order_items_by_order
    SET quantity = 3
    WHERE tenant_id = 't-1'
      AND order_id = 11111111-1111-1111-1111-111111111111
      AND line_no = 1;
APPLY BATCH;
```

Đừng viết bài toán nghiệp vụ dựa vào giả định “dòng UPDATE thứ hai chắc chắn được áp dụng sau và quyết định giá trị cuối”. Cassandra sử dụng **cell timestamp**, logic hòa giải và semantics batch/statement của phiên bản đang chạy. Với cùng cell, nhiều write cạnh tranh/equal timestamp có thể cho kết quả khó dự đoán nếu không quản lý phiên bản.

**Quy tắc:** Tránh ghi cùng một cell nhiều lần với giá trị khác nhau trong một batch. Tính toán giá trị cuối ở Java trước, rồi phát **một mutation nhất quán** theo khóa và timestamp đã chọn.

### 13.2. Client-side timestamp không tự tạo thứ tự business đáng tin cậy

Lệnh CQL có thể có `USING TIMESTAMP` trong những phạm vi được hỗ trợ. Timestamp Cassandra phục vụ conflict resolution ở mức cell; nó không tự đồng nghĩa với:

- Transaction commit time của cả batch.
- Event sequence tăng tuần tự theo nghiệp vụ.
- Một clock toàn cluster không bao giờ lệch.
- Khả năng rollback lại toàn bộ batch.

Nếu nhiều Java instances dùng wall-clock cục bộ để gán timestamp, **clock skew** có thể khiến write cũ nhìn như mới. Với event-driven projection, cân nhắc sequence/revision có chủ sở hữu và kiểm tra trước khi áp dụng, thay vì coi timestamp mặc định là version nhất quán xuyên hệ.

### 13.3. TTL trong batch

Cassandra hỗ trợ TTL cho một số ghi qua cú pháp CQL phù hợp:

```sql
INSERT INTO audit_events_by_customer
    (tenant_id, customer_id, event_id, payload)
VALUES (?, ?, ?, ?)
USING TTL 604800;
```

`604800` giây là **7 ngày**, chỉ để minh họa retention event. Khi các statement có TTL khác nhau, chúng có thể hết hạn vào các thời điểm khác nhau dù được gửi chung batch. Batch **không tạo một “TTL chung” hoặc một lifecycle chung** cho mọi partition.

TTL và delete tạo những dấu mốc xóa/tombstone theo cơ chế Cassandra. Cần xem xét:

- Dữ liệu cũ có thể xuất hiện trở lại nếu recovery/repair/tombstone retention được xử lý sai.
- Replaying một write sau timeout với TTL tính từ thời điểm mới có thể **gia hạn hạn dùng ngoài ý muốn**.
- Một batchlog không phải nơi lưu vĩnh viễn để “lấy lại toàn bộ sự kiện đã hết TTL”.
- Compaction và tombstone pressure có thể ảnh hưởng performance khi nhập số lượng lớn dữ liệu TTL ngắn.

### 13.4. Idempotency của mutation cần được chứng minh

| Mutation | Có thể retry an toàn khi outcome không rõ? | Lưu ý |
|---|---|---|
| `INSERT` cùng primary key, cùng field/value ổn định | Thường hội tụ về một giá trị cuối | Timestamp, TTL, index/projection và side effect cần đánh giá |
| `UPDATE col = fixedValue` theo key ổn định | Có thể idempotent ở trạng thái cuối nếu không có writer cạnh tranh | Write cũ tới muộn có thể ghi đè bản mới theo timestamp |
| `DELETE` cùng key | Thường cùng mục tiêu xóa | Tombstone/ordering và lifecycle vẫn cần xem xét |
| Counter `SET count = count + 1` | **Không** | Retry có thể tăng hai lần |
| Mutation tạo ID mới bằng `now()` trên mỗi retry | **Không** | Hai attempt có thể tạo hai hàng/event khác nhau |
| Ghi và phát email/thanh toán ở ngoài Cassandra | **Không được coi là idempotent chỉ vì INSERT idempotent** | Phải có operation ID cho side effect ngoài |

Driver có tùy chọn đánh dấu statement là **idempotent** để hỗ trợ quyết định retry/speculative execution theo policy. Cờ này **không biến một mutation không idempotent thành idempotent**. Đánh dấu sai một COUNTER update là idempotent có thể gây sai lệch khi retry.

## 14. Timeout, batch failure và trạng thái “chưa biết”

Ứng dụng Java có thể gặp:

- Timeout ở phía client trong khi coordinator vẫn đang thực hiện mutation.
- Cassandra write timeout khi số replica ACK chưa đạt consistency level.
- Batchlog đã ghi nhưng một số mutation chưa hoàn tất; có thể được tiếp tục phát lại.
- Network partition hoặc coordinator crash trong quá trình xử lý.
- Lỗi invalid CQL, schema, quyền hoặc vượt ngưỡng batch size.

Không được biến mọi lỗi thành cùng một phản hồi “không ghi gì”.

### 14.1. Timeline của LOGGED multi-partition batch

```text
T1  Java gửi LOGGED batch với mutation A(P1), B(P2).
T2  Cassandra ghi nhận batchlog theo cơ chế được hỗ trợ.
T3  A được áp dụng, B chưa hoàn tất.
T4  Java timeout, không nhận được kết luận cuối.
T5  Cơ chế replay tiếp tục B khi đủ điều kiện.
T6  Java retry cả batch với ID/giá trị mới -> có thể tạo duplicate.
```

Hành vi tại T6 đặc biệt nguy hiểm nếu mỗi attempt tạo `event_id = now()` hoặc counter delta. **Batchlog giúp mục tiêu cuối cùng áp dụng nhóm mutation; nó không tự deduplicate một request nghiệp vụ mới có ID khác**.

### 14.2. Chính sách retry theo loại lỗi

| Lỗi/tín hiệu | Cần hiểu | Cách xử lý |
|---|---|---|
| Sai CQL/type/schema | Lỗi cấu hình hoặc dữ liệu | Sửa câu lệnh, không retry vô hạn |
| Lỗi permission | Thiếu quyền đọc/ghi | Sửa ACL, không retry mù |
| Batch too large/warning | Batch vượt quy mô phù hợp | Giảm phạm vi/partition count; không tăng threshold tùy tiện |
| Write timeout | Outcome có thể chưa rõ | Tra operation ID/đối chiếu, retry chỉ khi idempotent |
| Write failure/unavailable | Không đủ replica/đường ghi để đáp ứng điều kiện | Phân loại lỗi hạ tầng, đo và cân nhắc retry giới hạn |
| LWT `[applied] = false` | Điều kiện không thắng | Đọc lại dữ liệu và so sánh ý định |
| Counter update timeout | Có thể đã tăng | Không retry mù; thiết kế sự kiện/ledger riêng nếu cần chính xác |
| Driver overloaded/too many in-flight | Client/cluster quá tải | Backpressure, giảm concurrency, đo bottleneck |
| Connection reset | Có thể mutation đã được server xử lý | Idempotency và reconciliation trước khi phát thao tác mới |

Với một batch gồm nhiều mutation, **không tự biết từng mutation nào đã hoàn tất chỉ từ HTTP timeout**. Nếu business cần biết chính xác, mỗi logical command phải có **identity bền vững** và khả năng query trạng thái/soát lại.

### 14.3. Batch không thay idempotency key

Một request tạo đơn có operation ID `R42`. Nếu cùng ý định bị gửi lại, cần:

1. Gắn `R42` với một business record/command và payload fingerprint.
2. Dùng key ổn định cho từng mutation/row; không sinh TimeUUID mới trong retry.
3. Không lặp side effect như gửi email, cộng counter hoặc thu tiền nếu đã xử lý.
4. Khi outcome chưa rõ, đọc trạng thái đủ nhất quán từ nguồn có thẩm quyền.
5. Giữ idempotency receipt hoặc durable operation ledger lâu đủ theo hợp đồng retry.

Nếu `R42` chỉ được ghi trong Redis cache nhưng business state nằm trong Cassandra, mất receipt Redis sau failover có thể cho phép thao tác lặp. Phải đánh giá độ bền và atomic boundary đúng kho.

### 14.4. Tránh bẫy “retry toàn batch vì một row lỗi”

Một importer gửi 500 event độc lập trong một batch và thấy timeout. Nếu gửi lại toàn bộ bằng event IDs mới, có thể tạo 500 event thứ hai. Gửi lại với event IDs ổn định sẽ tốt hơn nhưng còn phải xác định timestamp/TTL/counter semantics và trạng thái thực tế.

Với independent writes, việc dùng **từng operation có ID** và kết quả riêng ngay từ đầu đơn giản hóa recovery. Đây cũng là một lý do thực tế không lạm dụng multi-partition BATCH.

## 15. Đo hiệu năng đúng cách: batch size, partitions và concurrency

Đừng dựa vào một benchmark chỉ đo “bao lâu để Java gửi xong 1.000 lệnh”. Với Cassandra, số request client chỉ là một phần của chi phí; phải đo **server work** và mức ổn định dưới tải.

### 15.1. Ba thiết kế cần so sánh

Giả sử cần ghi 100.000 event vào bảng `audit_events_by_customer`:

| Phương án | Mô tả | Điều cần kiểm chứng |
|---|---|---|
| **A — Một logged batch rất lớn** | Gộp nhiều event khác customer vào một `LOGGED BATCH` | Batchlog overhead, warning/failure, coordinator hot, p99, timeout |
| **B — Các unlogged batch nhiều partition** | Gộp event thành từng nhóm 20–50 partition | Có thực sự giảm round trip đủ bù fan-out? Partial failure và throughput? |
| **C — Prepared INSERT độc lập, async có giới hạn** | Gửi theo concurrency 16/32/64, mỗi event giữ ID ổn định | Token-aware distribution, backpressure, throughput và lỗi từng write |

Các con số 20–50 và 16/32/64 chỉ là **điểm thử**, không phải cấu hình đúng cho mọi cluster. Với workload chứa nhiều event của **cùng partition**, nên có thêm phương án **D — batch nhỏ cùng partition**, để tránh kết luận rằng batch luôn không hữu ích.

### 15.2. Chạy benchmark có kiểm soát

Một quy trình:

1. **Cố định dataset:** cùng payload, số partition, số rows per partition và tỷ lệ hot partitions.
2. **Cố định topology:** replication factor, datacenter, node size, disk, network, compaction strategy và consistency level.
3. **Warm up:** tránh chỉ đo lần kết nối/prepare đầu tiên.
4. **Tăng tải dần:** thử nhiều concurrency mức thấp đến cao, giữ mỗi pha đủ để quan sát ổn định.
5. **Đo client:** throughput (rows/s), p50/p95/p99 per logical event, tỷ lệ timeout/failure/retry, in-flight requests.
6. **Đo server:** CPU, heap/GC, disk I/O, commit log, pending compactions, dropped mutations/messages, write latency và trạng thái batchlog.
7. **Thử lỗi:** một replica chậm/unavailable, coordinator restart, network timeout, và quan sát retry behavior.
8. **So trạng thái cuối:** số event/key thực tế, duplicate logical events, TTL và dữ liệu bị bỏ sót; throughput cao nhưng sai dữ liệu không được xem là thành công.

### 15.3. Cảnh báo Cassandra về batch size

Cassandra có các kiểm soát/cảnh báo batch size và sự kiện batch không đúng phạm vi, thường bao gồm họ cấu hình như:

```text
batch_size_warn_threshold_in_kb
batch_size_fail_threshold_in_kb
```

Ở môi trường được cấp quyền, có thể dùng công cụ quan sát log/metrics để nhận diện thông báo về **logged batch trải quá nhiều partitions**, batch quá lớn hoặc thời gian coordinator xử lý bất thường. Tên/khả năng config và behavior có thể khác theo phiên bản/dịch vụ quản lý, nên tra hướng dẫn của deployment trước khi thay đổi.

**Không chỉ tăng ngưỡng warning/failure để “hết báo lỗi”.** Cảnh báo có thể phản ánh design problem. Hãy xem số partition mỗi batch, loại statement, lượng bytes, coordinator load và liệu có bắt buộc eventual atomicity hay không.

### 15.4. Đừng tối ưu sai thước đo

Ví dụ phương án A giảm số HTTP/driver method calls từ 1.000 xuống một lần. Nhưng nếu một request có latency 5 giây và ảnh hưởng 1.000 partition, còn phương án C có 1.000 request 10–30 ms xử lý song song theo concurrency 32, không thể so sánh chỉ **5 giây vs 30 ms**. Cần đo:

- **Tổng số event ghi thành công mỗi giây**, không chỉ số batch request/s.
- **Latency theo logical event**, không chỉ latency của một batch.
- **Tác động lên các workload khác**: read p99 và compaction khi import chạy.
- **Tính đúng sau lỗi và retry**, không chỉ tốc độ trường hợp lý tưởng.

Một thiết kế tối ưu tốt cần giữ hiệu năng **ổn định khi dữ liệu lệch và lỗi xuất hiện**, không chỉ đạt peak throughput khi cluster rảnh.

## 16. Những ranh giới cần nhớ khi kết hợp Cassandra với MongoDB, Redis và Neo4j

Trong một kiến trúc Java dùng nhiều kho, một business command có thể:

1. Tạo order ở **MongoDB**.
2. Ghi event audit ở **Cassandra**.
3. Invalidate cache ở **Redis**.
4. Dựng quan hệ customer–order ở **Neo4j**.

Không thể làm bốn bước này thành một transaction ACID chỉ bằng `BEGIN LOGGED BATCH` của Cassandra. Batch chỉ có semantics được định nghĩa **bên trong Cassandra cluster**.

```mermaid
flowchart LR
    A[HTTP Order command] --> B[MongoDB source of truth]
    B --> C[Transactional Outbox]
    C --> D[Event relay / broker]
    D --> E[Cassandra audit consumer]
    D --> F[Redis invalidation consumer]
    D --> G[Neo4j graph projection]
```

### 16.1. Outbox và consumer có operation ID

Một cách thường dùng:

- MongoDB transaction ghi order + outbox event có event ID ổn định.
- Relay gửi event; sau lỗi có thể **gửi lặp**.
- Consumer Cassandra dùng event ID ổn định trong primary key để giảm nguy cơ tạo nhiều rows khi retry.
- Consumer Redis cập nhật/invalidate cache theo revision, không để event cũ ghi đè giá trị mới.
- Consumer Neo4j có constraint/logic `MERGE`/last-applied revision phù hợp để không nhân đôi quan hệ.

Lưu ý: một Cassandra `INSERT` có cùng key nhiều lần có thể hội tụ về cùng row, nhưng **không chứng minh mọi side effect khác đã đúng một lần**. Nếu consumer còn gửi email hay cập nhật counter, các tác dụng đó cần idempotency riêng.

### 16.2. Nếu Cassandra là nguồn có thẩm quyền thì sao?

Ví dụ một nền tảng telemetry coi Cassandra là nguồn lưu event chính:

- Event identity và event retention phải được quy định trước.
- Các bảng read model khác có thể được dựng từ stream/log nguồn hoặc dữ liệu export, nếu cơ chế đó tồn tại và lưu đủ lâu.
- Cần chiến lược backup/snapshot/restore phù hợp với RPO/RTO, không dùng batchlog như một “event history”.
- Khi restore Cassandra về mốc cũ nhưng Redis/Neo4j projection có phiên bản mới hơn, phải **reconciliation** thay vì tin projection là dữ liệu chuẩn.

**Nguồn có thẩm quyền do thiết kế nghiệp vụ quyết định**, không chỉ do loại database. Redis có thể là cache hoặc nguồn trạng thái tạm; MongoDB có thể chứa order; Cassandra có thể chứa event/telemetry; Neo4j có thể là graph source hoặc read model.

### 16.3. Nếu thật sự cần atomicity xuyên nhiều partition có isolation?

Hãy phân biệt hai nhu cầu:

1. **Cuối cùng cả hai mutation phải được áp dụng** khi có lỗi tạm thời: logged batch nhỏ có thể phù hợp nếu những giới hạn của Cassandra đáp ứng.
2. **Không reader nào được thấy trạng thái nửa chừng, cần điều kiện/cross-aggregate invariant mạnh**: Cassandra multi-partition batch **không đủ**.

Với nhu cầu thứ hai, các phương án có thể là:

- Thiết kế aggregate/partition để ràng buộc nằm trong một phạm vi phù hợp với Cassandra.
- Giữ bất biến tại một dịch vụ/nguồn transaction phù hợp, ví dụ MongoDB multi-document transaction khi topology hỗ trợ.
- Dùng command state machine/saga với trạng thái `PENDING/COMMITTED/COMPENSATED` và chấp nhận quan sát tiến trình trung gian rõ ràng.
- Cân nhắc hệ lưu trữ có transaction/isolation phù hợp hơn nếu bất biến đó là trung tâm sản phẩm.

Không “giải quyết” bằng cách gộp tất cả rows vào một partition nóng hoặc bằng cách bỏ qua lỗi đọc thiếu dữ liệu.

## 17. Quy trình vận hành khi thấy logged batch lớn hoặc ghi chậm

Một sự cố điển hình: sau khi tăng tốc importer, cluster bắt đầu tăng p99, xuất hiện batch warning và retry storm.

### 17.1. Kiểm tra từng lớp

**Bước 1 — Xác định câu lệnh.** Là `BEGIN LOGGED BATCH` hay `UNLOGGED`? Có trộn nhiều partition/customer không? Batch bao nhiêu bytes và rows? Có counter/CAS/TTL không?

**Bước 2 — Truy nguyên partition key.** Xem `PRIMARY KEY` của bảng liên quan từ **schema được phép đọc qua công cụ quản trị**, tránh suy partition từ tên entity Java. Trong bài học, partition key đã được mô tả ở section 2.

**Bước 3 — Đối chiếu yêu cầu nghiệp vụ.** Có thật sự cần eventual atomicity của tất cả writes không? Nếu mỗi event độc lập, chuyển sang prepared async writes có concurrency giới hạn.

**Bước 4 — Quan sát server.** Batchlog, request latency, read/write timeout, CPU, disk I/O, pending compaction và phân bố tải trên các coordinator/replicas.

**Bước 5 — Điều chỉnh producer.** Giảm batch size, loại bỏ logged multi-partition batch khi không cần, thêm backpressure hoặc chia theo partition. Không đồng thời tăng concurrency không kiểm soát.

**Bước 6 — Kiểm tra lỗi và dedup.** Event ID cố định, write count đúng, các request timeout không bị tạo lại ID hoặc gửi counter delta hai lần.

**Bước 7 — Đánh giá RPO/RTO.** Nếu importer rất quan trọng, phải biết dữ liệu chưa ghi sẽ được replay từ nguồn nào và nếu mất node/replica thì khôi phục đến mốc nào. Batchlog không thay backup.

### 17.2. Metrics và log nên thu thập

| Quan sát | Câu hỏi cần trả lời |
|---|---|
| Requests/s, logical rows/s | Gộp batch có thật tăng throughput ứng dụng không? |
| p95/p99 write latency | Những event chậm nhất có tăng mạnh không? |
| Batch size và partition count | Batch có bị biến thành hàng trăm partition không? |
| Batchlog pending/replay metrics | Logged batch có tạo áp lực/đang có phần cần replay không? |
| Coordinator CPU/GC và network | Một coordinator có bị quá tải do batch lớn không? |
| Replica commit log/memtable/compaction | Storage path có bị dồn đột ngột không? |
| Driver in-flight requests và pool pressure | Client đang làm quá nhiều thao tác đồng thời không? |
| Write timeouts/unavailable/error category | Do CL, overload, network hay dữ liệu lỗi? |
| Retry count/duplicate event rate | Có biến timeout thành nhiều thao tác nghiệp vụ không? |
| Hot partition distribution | Dữ liệu có bị dồn vào một số partition không? |

Trong môi trường được cấp quyền, có thể xem driver metrics và các công cụ Cassandra monitoring/tracing phù hợp phiên bản. **Tracing một số query đại diện** có thể giúp xác định fan-out và thời gian xử lý nhưng không nên bật tracing tràn lan trên production vì có chi phí. Mọi metrics/log phải tránh in payload có PII, credential hoặc full CQL bind values nhạy cảm.

### 17.3. Cấu hình retry và backpressure ở đâu?

Trong Java driver, có chính sách timeout, retry, idempotency và request throttling/limiting tùy phiên bản. Ở tầng service cũng cần giới hạn các importer jobs và kích thước work queue:

```text
input events
    -> queue có giới hạn
    -> validate + prepare/bind
    -> N writes in-flight (bounded)
    -> classify success/unknown/failure
    -> checkpoint nguồn / retry queue có ID ổn định
```

Một lô nhập thành công phải được xác định bằng **các write đã được xác nhận theo hợp đồng**, không phải “đã đưa futures vào executor”. Không checkpoint nguồn như đã hoàn tất trước khi xử lý xong outcome hoặc cơ chế retry bền vững.

Nếu throughput tăng khiến Cassandra ngập, cách thường cần làm là giảm tốc độ producer hoặc tăng năng lực cluster sau khi đo bottleneck — không tự chuyển toàn bộ independent writes sang LOGGED BATCH lớn.

## 18. Kiểm thử đúng ngữ nghĩa, không chỉ kiểm tra câu lệnh chạy được

Một bài test gửi `BEGIN BATCH` và nhận không có exception **chưa chứng minh** lệnh dùng đúng mục tiêu. Nên thử ít nhất ba nhóm: **single-partition correctness**, **multi-partition failure semantics** và **throughput dưới tải thật**.

### 18.1. Ma trận test chức năng và lỗi

| Ca kiểm thử | Thiết lập | Điều phải xác minh |
|---|---|---|
| Hai dòng cùng partition | UNLOGGED batch nhỏ ở `order_items_by_order` | Các dòng mong muốn được ghi theo semantics single-partition |
| Hai dòng khác partition | UNLOGGED batch | Không giả định replay/atomicity khi một phần thất bại |
| Hai dòng khác partition | LOGGED batch nhỏ | Hiểu eventual atomicity, không hứa isolation trong các lượt đọc đồng thời |
| 1.000 partitions độc lập | LOGGED batch lớn | Quan sát batch warning, coordinator load và timeout; không dùng làm mô hình production mặc định |
| Một counter update bị timeout rồi retry | COUNTER update/batch | Kiểm chứng nguy cơ tăng hai lần |
| Truyền UUID version 4 vào `timeuuid` | Prepared insert | Lỗi type được phân loại; không dùng UUID v4 làm TimeUUID |
| Gửi event với ID ổn định hai lần | Insert cùng primary key | Kiểm tra kết quả cuối, TTL/timestamp và logic dedup nghiệp vụ |
| Cùng cell được update hai lần trong batch | Tạo dữ liệu test | Không phụ thuộc câu lệnh cuối thắng; sửa thiết kế |
| Concurrent LWT `IF NOT EXISTS` | Hai request cùng key | Chỉ một request có kết quả `[applied] = true` |
| Batch có TTL khác nhau | Nhiều statement TTL | Các giá trị hết hạn theo từng TTL, không theo một TTL của batch |
| Coordinator crash giữa multi-partition logged batch | Fault injection test | Quan sát khôi phục/replay trong điều kiện hỗ trợ, không hứa đọc nhất quán giữa partition |
| Network timeout sau khi gửi batch | Proxy mạng | Client không kết luận “chưa ghi”; retry giữ event identity |
| Async importer đạt giới hạn in-flight | Cường độ ghi cao | Producer giảm tốc/queue lại; không OOM hoặc tạo retry storm |
| Dữ liệu lệch vào một customer partition | Workload có hot partition | Latency/CPU được đo, không che bởi average |
| Ghi nhiều bảng với cùng key values | Hai tables | Không suy ra single-partition semantics chỉ từ giá trị khóa giống nhau |

### 18.2. Test so sánh cùng một workload

Cho 10.000 event, 10.000 `customer_id` khác nhau:

```text
Test A:
  100 LOGGED batches, mỗi batch 100 customer partitions.

Test B:
  100 UNLOGGED batches, mỗi batch 100 customer partitions.

Test C:
  10.000 INSERT độc lập, concurrency tối đa 32.

Test D:
  10.000 INSERT độc lập, concurrency tối đa 64.
```

Đo số logical events **được ghi thành công** trên mỗi giây, latency p95/p99, batch warnings, error rate và tải coordinator. Với event độc lập, thường kỳ vọng phương án C/D là **ứng viên cần so sánh nghiêm túc**, không mặc định A/B nhanh hơn chỉ vì ít request cấp Java hơn.

Thử thêm workload có 10.000 events thuộc **100 partitions, mỗi partition 100 events**. Khi đó phương án batch nhóm **theo từng partition** có thể có đặc điểm khác đáng kể. Kết luận phải gắn với **cardinality của partition key**, không chỉ tổng số rows.

### 18.3. Kiểm tra logic async không bỏ sót lỗi

Với mã `AsyncAuditWriter` ở mục 10, `CompletableFuture.allOf(...).join()` ném lỗi nếu một hoặc nhiều request thất bại. Nhưng nếu chỉ log lỗi đầu rồi bỏ qua toàn window, service chưa biết event nào cần retry.

Một thiết kế production nên:

1. Duy trì `eventId` ổn định kèm từng future.
2. Khi future hoàn tất, ghi nhận outcome của đúng event đó.
3. Phân loại lỗi: input/schema/permanent, transient, outcome unknown.
4. Đưa các event chưa chắc chắn vào hàng chờ retry/đối chiếu được lưu bền vững.
5. Đảm bảo checkpoint của source không vượt quá những event chưa được xác nhận hoặc chưa có cơ chế phục hồi.

**Không nhầm** “future completed exceptionally” với “mutation chắc chắn chưa xuất hiện trong Cassandra”. Cùng nguyên tắc timeout đã nêu vẫn áp dụng.

### 18.4. Integration test đòi hỏi cluster phù hợp

Một Cassandra chạy một node có thể hữu ích cho schema/unit-level integration, nhưng không đủ mô phỏng:

- Replica/consistency-level behavior khi một node mất.
- Coordinator crash rồi batchlog replay.
- Khác biệt về phân phối hot partition và nhiều replica.
- Network partition, replication lag và read consistency thực tế.

Để kiểm thử những thuộc tính đó, cần môi trường Cassandra test nhiều node, keyspace replication phù hợp và quyền thực hiện fault injection an toàn. **Không thực hiện stop node/kill process/chaos test trên production** nếu chưa có quy trình, cửa sổ vận hành và phương án bảo vệ dữ liệu.

## 19. Những sai lầm thường gặp

| Nhận định sai | Vì sao sai? | Sửa thế nào? |
|---|---|---|
| “Cassandra BATCH giống JDBC batch để tăng tốc bulk insert” | BATCH trước hết mang semantics nhóm mutation; multi-partition có fan-out và batchlog | Dùng prepared async writes có backpressure khi event độc lập |
| “Một LOGGED BATCH lớn rẻ hơn hàng nghìn INSERT” | Một coordinator có thể phải điều phối nhiều replica và batchlog | Benchmark rows/s, p99, errors và server load |
| “UNLOGGED nghĩa là không ghi log xuống đĩa” | Chỉ không dùng batchlog riêng, không tắt commit log thông thường | Phân biệt batchlog và replica commit log |
| “LOGGED bảo đảm không reader nào thấy ghi một nửa” | Atomicity của multi-partition batch **không là isolation** | Thiết kế read model/workflow nếu cần trạng thái chung |
| “Cùng tenant thì cùng partition” | Partition được quyết định bởi mọi thành phần của partition key trong **cùng bảng** | Đọc `PRIMARY KEY` và xác định tuple chính xác |
| “Hai bảng cùng partition key có thể coi là một partition” | Logical partition thuộc phạm vi bảng | Phân biệt multi-table mutation với single-partition mutation |
| “Batch không thành công nghĩa là không write nào xảy ra” | Timeout/coordinator lỗi có thể để lại mutation đã áp dụng hoặc đang được replay | Stable IDs, kiểm tra outcome, retry an toàn |
| “Gửi lại counter batch không sao vì batch atomic” | Counter delta không idempotent | Không retry mù, thiết kế ledger/event dedup nếu cần |
| “Mỗi statement trong batch được commit theo thứ tự từ trên xuống” | Cassandra có timestamp conflict resolution và scheduling riêng | Không cập nhật cùng cell bằng nhiều giá trị trong một batch |
| “Đặt IF NOT EXISTS vào mọi batch sẽ thành ACID” | Conditional batch/LWT bị giới hạn partition và type của statement | Thiết kế điều kiện theo nguồn có thẩm quyền |
| “Tất cả event chung một partition sẽ làm batch nhanh” | Partition có thể rất lớn/hot, hại reads và compaction | Chia partition có giới hạn theo access pattern |
| “Tăng batch size warn threshold là xử lý xong” | Che warning thay vì sửa coordinator/partition design | Giảm batch hoặc chuyển async độc lập |
| “Async writes tự tăng hiệu năng vô hạn” | Concurrency không giới hạn gây overload, timeout và OOM | Bounded concurrency, adaptive throttling |
| “CqlSession mới cho mỗi row giúp phân tán tải” | Tạo connection/metadata nhiều lần rất tốn | Reuse một CqlSession được quản lý lifecycle |
| “UUID.randomUUID() dùng được cho mọi cột timeuuid” | UUID v4 khác UUID time-based phù hợp kiểu timeuuid | Chọn đúng ID type hoặc schema `uuid` |
| “Batchlog là bản backup/PITR” | Batchlog là cơ chế recovery mutation tạm thời | Thiết kế snapshot/backup và restore riêng |
| “BATCH bao trùm Redis, MongoDB, Neo4j” | Cassandra BATCH chỉ thuộc Cassandra | Outbox/saga/idempotent consumers hoặc datastore phù hợp |

## 20. Bài tập thực hành

### Bài tập 1 — Phân loại partition từ PRIMARY KEY

Cho bảng:

```sql
CREATE TABLE messages_by_room (
    tenant_id text,
    room_id text,
    day_bucket date,
    message_id timeuuid,
    sender_id text,
    body text,
    PRIMARY KEY (
        (tenant_id, room_id, day_bucket),
        message_id
    )
) WITH CLUSTERING ORDER BY (message_id DESC);
```

Hãy trả lời:

1. Hai tin nhắn cùng tenant/room nhưng **khác ngày** có cùng partition không?
2. Ba tin nhắn cùng tenant/room/ngày với message_id khác nhau có cùng partition không?
3. Nếu cần ghi cùng lúc 5 tin nhắn trong một room/day, khi nào batch nhỏ cùng partition có ích?
4. Nếu cần import 10.000 messages từ 10.000 room/day partitions, vì sao LOGGED BATCH lớn có thể gây vấn đề?
5. Nếu room có hàng triệu messages mỗi ngày, việc nhóm theo day_bucket đã đủ tránh hot partition chưa? Cần đo những gì?

### Bài tập 2 — Đối chiếu LOGGED, UNLOGGED và COUNTER

Một service có:

```text
A. Ghi 3 line item vào order_items_by_order, cùng order_id.
B. Ghi 3 event vào 3 customer_id khác nhau, độc lập.
C. Cần ghi hai denormalized views ở hai partitions, chấp nhận
   eventual atomicity nhưng không yêu cầu isolation đồng thời.
D. Tăng 2 article counters; lệnh có thể bị timeout.
```

Với mỗi trường hợp, hãy:

1. Chọn một trong: single-partition batch, independent async writes, small logged batch hoặc counter operation/batch.
2. Giải thích chi phí và mức atomicity/isolation thực sự.
3. Xác định hành vi khi Java nhận timeout.
4. Thiết kế operation ID hoặc cơ chế đối chiếu nếu có nguy cơ ghi lặp.
5. Nêu một metrics để kiểm chứng lựa chọn.

### Bài tập 3 — Java Driver: batch cùng partition

Từ bảng `order_items_by_order` ở mục 2:

1. Khởi tạo/reuse `CqlSession` theo lifecycle ứng dụng.
2. Prepare một `INSERT` có 6 placeholder.
3. Bind 3 rows có **cùng tenant_id/order_id** và line_no khác nhau.
4. Tạo `BatchStatement` kiểu `UNLOGGED` với consistency level phù hợp môi trường.
5. Kiểm thử các hàng được ghi, kiểm soát số line items và kích thước batch.
6. Mở rộng thêm một statement có `order_id` khác; giải thích vì sao batch đã chuyển thành multi-partition.

### Bài tập 4 — Java Driver: async importer

Hãy thiết kế importer có 100.000 events:

- Mỗi event có event ID ổn định, partition key, payload và source offset.
- Mức concurrency ban đầu là 16 và có thể điều chỉnh.
- Không vượt giới hạn in-flight requests, không nạp toàn bộ dataset vào RAM.
- Có retry queue bền vững hoặc cơ chế phát lại nguồn.

Nêu giả mã cho:

1. Chuẩn bị statement.
2. Bind event và gửi `executeAsync`.
3. Thu thập kết quả theo event ID.
4. Backpressure khi pending requests quá nhiều.
5. Retry an toàn khi network timeout.
6. Chỉ checkpoint source khi đã xử lý đủ các sự kiện theo hợp đồng.

### Bài tập 5 — LOGGED batch dưới lỗi coordinator

Một logged batch ghi A vào partition P1 và B vào P2. Tại thời điểm client timeout, A đã nhìn thấy ở một replica; B chưa được reader quan sát.

1. Có được kết luận B chắc chắn chưa được xử lý không?
2. Logged batch hỗ trợ mục tiêu nào khi một phần mutation chưa hoàn tất?
3. Vì sao client không thể coi A/B là transaction có snapshot isolation xuyên partition?
4. Nếu mỗi retry sinh ID mới cho B, có nguy cơ gì?
5. Thiết kế một bài test với fault injection và các assertions về trạng thái cuối, tránh hứa quá mức khi lỗi thiết bị vĩnh viễn.

### Bài tập 6 — Chọn công cụ theo hệ thống

Một hệ thống thương mại điện tử:

```text
MongoDB: Order chính và outbox
Redis: Cache tồn kho hiển thị
Cassandra: Audit events
Neo4j: Graph khách hàng - đơn hàng
```

Hãy:

1. Chỉ ra vì sao một `BEGIN LOGGED BATCH` trong Cassandra không bao trùm ba kho kia.
2. Thiết kế hướng phát outbox events từ nguồn có thẩm quyền.
3. Đảm bảo Cassandra consumer chống tạo trùng event khi broker redeliver.
4. Đảm bảo Redis/Neo4j projection không bị event cũ ghi đè phiên bản mới.
5. Giải thích cách phục hồi khi MongoDB đã commit nhưng Redis, Cassandra và Neo4j tạm thời bị lỗi.

### Câu hỏi tự kiểm tra

1. Cassandra partition key được xác định từ `PRIMARY KEY` như thế nào?
2. Tại sao một batch 1.000 câu lệnh có thể tạo tải lớn hơn 1.000 independent writes async?
3. `LOGGED` batch dùng batchlog để phục vụ mục tiêu gì?
4. Batchlog và replica commit log khác nhau ở đâu?
5. `UNLOGGED` có làm tắt commit log không?
6. Lợi ích và rủi ro của single-partition batch là gì?
7. Tại sao LOGGED multi-partition batch không cung cấp isolation giữa các partition?
8. Khi nào cần LWT thay vì batch thường?
9. Vì sao counter update không idempotent sau timeout?
10. Timestamp của Cassandra có bảo đảm statement cuối trong batch sẽ thắng không?
11. Vì sao các hàng ở hai bảng khác nhau không mặc nhiên là một partition chỉ vì cùng khóa?
12. Điều gì xảy ra nếu dùng UUID version 4 cho cột CQL `timeuuid`?
13. Backpressure và bounded concurrency giúp gì cho async importer?
14. Một `CompletionFuture` lỗi có chứng minh rằng row chưa được ghi không?
15. TTL và retry có thể tương tác thế nào khi command được gửi lại muộn?
16. Khi nào một logged batch nhỏ xuyên partition có ý nghĩa, và cần lưu ý gì về đọc đồng thời?
17. Vì sao tăng kích thước batch không phải lời giải mặc định cho warning hoặc write timeout?
18. Batch Cassandra có thể rollback lệnh đã gửi đến MongoDB, Redis hoặc Neo4j không?

**Ghi nhớ:** CQL `BATCH` của Cassandra **không mặc nhiên là một cơ chế bulk-insert tăng tốc**. `LOGGED` batch dùng batchlog hỗ trợ **eventual atomicity** của nhóm mutation theo semantics được hỗ trợ, nhưng **không tạo isolation xuyên partition**. `UNLOGGED` tránh batchlog và phù hợp hơn trong một số **single-partition** cases; dùng nó cho nhiều partition không đem lại bảo đảm của logged batch. `COUNTER` batch có semantics riêng, đặc biệt nguy hiểm khi retry sau timeout. Với nhiều event độc lập ở nhiều partition, ưu tiên so sánh **prepared INSERT + async writes có backpressure** thay vì dồn vào một coordinator. Luôn bắt đầu từ partition key và bất biến nghiệp vụ, giữ event ID ổn định, kiểm thử lỗi thật, đo throughput theo **logical rows**, và nhớ Cassandra batch không phải transaction ACID hay transaction xuyên MongoDB, Redis, Cassandra và Neo4j.
