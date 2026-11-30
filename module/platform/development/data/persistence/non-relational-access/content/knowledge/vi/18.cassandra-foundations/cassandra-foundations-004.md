# Nhân bản và lựa chọn mức nhất quán cho đọc hoặc ghi

## 1. Vì sao Cassandra phải nhân bản dữ liệu?

Giả sử dịch vụ Java ghi một sự kiện đơn hàng vào Cassandra để tra cứu theo khách. Nếu dữ liệu chỉ nằm trên một máy chủ, khi máy đó ngừng hoạt động, ứng dụng không đọc được dữ liệu và có thể mất dữ liệu nếu ổ đĩa hỏng. Với Cassandra, dữ liệu của một partition được **nhân bản lên nhiều node** tùy cấu hình keyspace. Ứng dụng còn có thể yêu cầu bao nhiêu replica phải xác nhận thao tác đọc hoặc ghi trước khi coordinator trả kết quả.

Điều quan trọng là tách hai quyết định:

1. **Replication factor (RF):** mỗi partition có bao nhiêu bản sao theo chính sách phân bố trong cluster/datacenter?
2. **Consistency level (CL):** trong một thao tác cụ thể, cần bao nhiêu replica đáp ứng điều kiện để thao tác được coi là thành công?

Chúng **không phải cùng một tham số**. RF=3 không có nghĩa mỗi lệnh ghi luôn đợi ba replica; ghi ở `ONE` khác ghi ở `LOCAL_QUORUM` hoặc `ALL`. Tương tự, cấu hình RF=3 không biến mọi kết quả đọc thành trạng thái mới nhất nếu ứng dụng đọc ở `ONE`.

Trong chương **Cassandra căn bản** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, mục tiêu là xây dựng khả năng ứng dụng Java truy cập mô hình NoSQL document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j; đánh giá driver, mô hình đọc/ghi, index, nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này tập trung vào Cassandra và các quyết định liên quan tới replica, mức nhất quán, latency và khả dụng.

Sau bài học, bạn có thể:

- Mô tả vai trò của **partition key, token, replica, coordinator, datacenter và rack**.
- Cấu hình nhân bản keyspace bằng `NetworkTopologyStrategy` và giải thích RF của từng datacenter.
- Phân biệt `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM`, `EACH_QUORUM`, `ALL`, `ANY` cùng `SERIAL/LOCAL_SERIAL`.
- Tính quorum và giải thích điều kiện giao nhau `R + W > RF`, **kể cả những giới hạn của công thức**.
- Chọn read/write consistency cho API tương tác, analytics projection, truy cập đa datacenter và conditional write.
- Sử dụng Cassandra Java Driver 4.x với prepared statements, cấu hình CL theo yêu cầu và xử lý timeout/unknown outcome.
- Thiết kế kiểm thử mất node, chậm replica, sửa chữa dữ liệu (repair), sự kiện đến muộn và đánh đổi hiệu năng.

> **Nguyên tắc:** Replication quyết định **nơi dữ liệu có thể tồn tại**; consistency level quyết định **điều kiện xác nhận của từng thao tác**. Chúng tạo ra một phổ đánh đổi, không phải công tắc bật/tắt “strong consistency”.

## 2. Cassandra không vận hành như một primary–replica database truyền thống

### 2.1. Partition key và replica placement

Trong Cassandra, dữ liệu được phân phối theo **partition key**. Partition key được hash thành token theo partitioner của cluster; chiến lược replication cùng thông tin topology chọn các node chịu trách nhiệm chứa bản sao của partition đó.

Ví dụ bảng truy vấn sự kiện theo khách và ngày:

~~~sql
CREATE TABLE order_events_by_day (
    tenant_id uuid,
    customer_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

Partition key là `(tenant_id, customer_id, bucket_day)`. Những sự kiện của cùng một khách trong cùng bucket ngày thuộc một **partition logic**; `event_time` và `event_id` là clustering columns quyết định sắp xếp trong partition.

**Lưu ý:** Ví dụ chỉ nói về mô hình phân bố/đọc. Nếu một khách tạo quá nhiều sự kiện mỗi ngày, bucket ngày vẫn có thể quá lớn; có thể cần bucket giờ hoặc thêm shard có kiểm soát. RF không chữa được thiết kế partition quá lớn.

### 2.2. Coordinator và replicas

Bất kỳ node phù hợp nào được client kết nối có thể đóng vai trò **coordinator** cho một request. Coordinator xác định những replica cần liên hệ dựa trên partition key, replication strategy và CL, rồi điều phối đọc/ghi. Node coordinator **không mặc định là primary sở hữu dữ liệu duy nhất**.

~~~mermaid
flowchart LR
    J["Java service\nCassandra Driver"]
    C["Node coordinator"]
    R1["Replica A"]
    R2["Replica B"]
    R3["Replica C"]
    J -->|"SELECT / INSERT"| C
    C -->|"Read/write"| R1
    C -->|"Read/write"| R2
    C -->|"Read/write"| R3
    R1 -.->|"ACK / response"| C
    R2 -.->|"ACK / response"| C
    R3 -.->|"ACK / response"| C
    C -->|"Đủ CL → phản hồi"| J
~~~

Sơ đồ minh họa RF=3 **trong một datacenter**, không có nghĩa mọi thao tác luôn đợi cả ba. Nếu `LOCAL_QUORUM` với RF=3 ở datacenter địa phương, chỉ cần **2 replica đủ điều kiện** phản hồi thành công; replica còn lại có thể chưa nhận hoặc chưa hoàn tất khi client nhận kết quả.

### 2.3. Datacenter, rack và miền lỗi

Trong Cassandra, **datacenter (DC)** là nhóm node được cấu hình cho mục tiêu topology; **rack** được dùng để phân tán bản sao theo miền lỗi. Rack trong cấu hình có thể đại diện cho nhóm máy chung nguồn điện, availability zone hoặc failure domain khác, tùy thiết kế.

~~~mermaid
flowchart TB
    K["Keyspace commerce\nNetworkTopologyStrategy\nDC1 RF=3, DC2 RF=3"]
    subgraph D1["DC1 — vị trí A"]
      A1["Rack 1 / replica A1"]
      A2["Rack 2 / replica A2"]
      A3["Rack 3 / replica A3"]
    end
    subgraph D2["DC2 — vị trí B"]
      B1["Rack 1 / replica B1"]
      B2["Rack 2 / replica B2"]
      B3["Rack 3 / replica B3"]
    end
    K --> A1
    K --> A2
    K --> A3
    K --> B1
    K --> B2
    K --> B3
~~~

Với ví dụ mỗi DC có RF=3, một partition có **3 bản sao ở DC1 và 3 ở DC2** nếu cluster được cấu hình và bố trí phù hợp. Số lượng rack/node thực tế phải đủ để hiện thực chiến lược placement mong muốn. Gắn mọi replica vào cùng một failure domain làm giảm lợi ích nhân bản.

Không tự đồng nhất “DC” của Cassandra với quốc gia hay “rack” với một tủ máy vật lý: đây là **nhãn topology** do cluster quản lý và phải phản ánh miền lỗi thực tế.

## 3. Replication factor được khai báo ở keyspace

### 3.1. Ví dụ một datacenter

~~~sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
~~~

**Giải thích:**

- `commerce` là keyspace chứa các bảng nghiệp vụ.
- `NetworkTopologyStrategy` đặt số bản sao cho từng datacenter, phù hợp khi hiểu topology/rack.
- `'dc1': 3` nghĩa là RF=3 **trong datacenter có tên chính xác là `dc1`**. Giá trị này không phải ba bản sao cho mỗi table row riêng lẻ theo một cơ chế thủ công; nó áp dụng với chiến lược replication của keyspace cho các partition.
- `durable_writes = true` dùng cơ chế commit log để hỗ trợ độ bền của thao tác ghi theo cấu hình; **không** thay thế backup, sửa chữa replica hoặc hiểu đúng CL.

Tên `dc1` chỉ là ví dụ; deployment thực tế phải khớp **tên datacenter mà Cassandra topology cung cấp**. Không copy cấu hình này nếu cluster thật chỉ có `datacenter1` hoặc một tên khác.

### 3.2. Ví dụ hai datacenter

~~~sql
CREATE KEYSPACE commerce_geo
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
}
AND durable_writes = true;
~~~

Ở đây:

- **Local RF của DC1 = 3**, local RF của DC2 = 3.
- **Tổng RF của keyspace = 6** trên các datacenter được khai báo.
- `LOCAL_QUORUM` tại DC1 tính trên 3 bản sao **trong DC1**, không phải 6.
- `QUORUM` theo nghĩa toàn keyspace tính trên **tổng RF 6**, do đó quorum là 4.
- `EACH_QUORUM` cho ghi yêu cầu quorum ở **mỗi DC** (2 từ DC1 **và** 2 từ DC2 trong ví dụ).

Khi scale nhiều DC, replication khác nhau giữa DC có thể hợp lệ: ví dụ DC1 RF=3 và DC2 RF=2. Không giả định mọi DC cùng RF chỉ vì cấu hình mẫu.

### 3.3. Xác minh keyspace và topology trong môi trường vận hành

Ví dụ đọc metadata CQL:

~~~sql
SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'commerce_geo';
~~~

Đối với vị trí replica và tình trạng node, đội vận hành sử dụng công cụ topology/status phù hợp với phiên bản và quyền vận hành, đồng thời đối chiếu metadata cluster. Không tự dựa vào một câu `SELECT` ở client để khẳng định tất cả replica đã khỏe hoặc phân tán đúng rack.

### 3.4. Thay RF không tự nhân bản xong tức thì

Nếu tăng RF từ 2 lên 3, cấu hình keyspace thay đổi nhưng quá trình dữ liệu được đưa tới replica mới cần thao tác vận hành phù hợp như repair/streaming và đối soát theo phiên bản/chiến lược Cassandra. Không giả định mọi replica mới **ngay lập tức** chứa đủ toàn bộ lịch sử chỉ vì câu `ALTER KEYSPACE` thành công.

Giảm RF cũng là thay đổi ảnh hưởng dữ liệu, dung lượng, consistency, khả dụng và rollback. Cần có kế hoạch dung lượng, kiểm tra placement, repair, backup, monitoring và giai đoạn chuyển tiếp.

**Không dùng `SimpleStrategy` theo thói quen cho production nhiều datacenter**: khi yêu cầu phân tán theo DC/rack, cần chiến lược ý thức được topology và cấu hình đã được kiểm chứng.

## 4. Consistency level: coordinator cần bao nhiêu phản hồi?

Consistency level là **điều kiện xác nhận** đặt trên mỗi thao tác (hoặc mặc định theo session/profile). Các mức thông dụng trong Cassandra:

| CL | Với một partition có RF thích hợp | Thường dùng cho | Rủi ro/giới hạn |
|---|---|---|---|
| `ONE` | Một replica đủ điều kiện | Đọc/ghi ưu tiên latency và khả dụng | Đọc có thể gặp replica chưa cập nhật |
| `LOCAL_ONE` | Một replica ở DC địa phương | Đọc nhanh, có thể chấp nhận stale | Không đảm bảo quan sát ghi vừa xác nhận ở DC khác |
| `TWO` | Hai replica đủ điều kiện | Chỉ khi RF/topology và SLA phù hợp | Số cố định, không tự thích nghi khi RF đổi |
| `THREE` | Ba replica đủ điều kiện | Trường hợp đặc biệt, cấu hình phù hợp | Khó dùng làm default lâu dài khi RF thay đổi |
| `QUORUM` | Đa số replica của **tổng RF** | Read/write cần giao nhau trong phạm vi toàn keyspace | Multi-DC có thể tăng latency hoặc phụ thuộc DC khác |
| `LOCAL_QUORUM` | Đa số replica trong **DC của coordinator** | Mẫu phổ biến cho API tập trung mỗi vùng/DC | Quorum của hai DC riêng biệt có thể **không giao nhau** |
| `EACH_QUORUM` | Với **ghi**, quorum tại **mỗi DC** được cấu hình | Ghi cần xác nhận rộng theo từng DC | Chậm/ít sẵn sàng hơn; không phải CL đọc thông thường |
| `ALL` | Tất cả replica cần thiết | Trường hợp cần ngưỡng xác nhận cao nhất | Một replica không phản hồi có thể khiến request thất bại |
| `ANY` | Với **ghi**, có thể được chấp nhận qua cơ chế hint khi replica đích không đáp ứng | Chấp nhận rủi ro mất/tạm không đọc được dữ liệu trong một số hệ thống | Không dùng cho read; phản hồi không đồng nghĩa replica đã nhận |
| `SERIAL` | Giao thức serial consistency cho **LWT** toàn phạm vi phù hợp | Conditional write có điều kiện | Không phải phép thay thế `QUORUM` cho mọi read/write |
| `LOCAL_SERIAL` | Giao thức serial LWT giới hạn phạm vi DC địa phương | Conditional operations với phạm vi nhất quán địa phương | Không hứa uniqueness toàn cục đa DC nếu không có giao thức chung |

Các mô tả trong bảng giả định **full replicas** thông thường và phiên bản Cassandra hỗ trợ mức nhất quán tương ứng. Một số tính năng hiện đại và topology đặc biệt có thêm quy tắc; cần kiểm tra trên deployment thực tế.

### 4.1. `ONE` và `LOCAL_ONE`

Với RF=3 ở một DC:

~~~text
Ghi ở ONE:
  Replica A: ACK
  Replica B: chưa nhận / đang chậm
  Replica C: chưa nhận / đang chậm
  Coordinator có thể xác nhận khi A đáp ứng điều kiện.

Đọc ở ONE:
  Nếu request đọc từ B trước khi B cập nhật,
  có thể nhận phiên bản cũ.
~~~

`LOCAL_ONE` chỉ rõ replica được dùng để đáp ứng CL phải thuộc DC địa phương. Với đa DC, đây là cách giảm số lần đọc qua đường WAN, nhưng đổi lại có thể thấy dữ liệu trễ từ replica địa phương, nhất là khi ghi được chấp nhận tại DC khác.

Không kết luận “ONE không bền” trong mọi trường hợp: bản ghi trên một replica có thể đã vào commit log theo cấu hình và tiếp tục được nhân bản. Vấn đề là **mức xác nhận chỉ cần một replica**, nên độ chịu lỗi và tính mới khi đọc thấp hơn các mức yêu cầu nhiều phản hồi.

### 4.2. `QUORUM` và `LOCAL_QUORUM`

Với tổng RF=3, quorum là:

\[
Q = \left\lfloor \frac{RF}{2} \right\rfloor + 1
  = \left\lfloor \frac{3}{2} \right\rfloor + 1 = 2.
\]

Ghi ở `LOCAL_QUORUM` trong DC có RF=3 cần hai replica ở DC đó xác nhận. Đọc ở `LOCAL_QUORUM` cũng yêu cầu quorum tại DC đó đáp ứng theo quy trình đọc và đối chiếu dữ liệu Cassandra.

Với tổng RF=6 trên hai DC, `QUORUM` toàn cục là 4, còn `LOCAL_QUORUM` trong DC RF=3 vẫn là 2. **Cùng chữ “QUORUM” không có nghĩa chờ cùng số replica hoặc cùng đường mạng trong hai cấu hình**.

### 4.3. `ALL` không đồng nghĩa một transaction tuyến tính hóa

`ALL` yêu cầu tất cả replica cần thiết phản hồi cho thao tác được xem là thành công. Điều đó tăng ngưỡng xác nhận nhưng khiến hệ rất nhạy với một replica chậm hoặc không sẵn sàng.

`ALL` **không tự giải quyết** các ghi đồng thời, conflict dựa trên timestamp, tác dụng phụ xuyên partition, idempotency, hoặc giao dịch với MongoDB/Redis/Neo4j. Đừng coi `ALL` là “serializable transaction” chỉ vì nó chờ mọi replica.

### 4.4. `ANY` và hinted handoff: trường hợp ngoại lệ cần hiểu

Với write CL `ANY`, Cassandra có thể chấp nhận ghi thông qua **hint** nếu chưa replica mục tiêu nào phản hồi, miễn coordinator/cơ chế liên quan thực sự chấp nhận và giữ được thông tin theo cấu hình. Điều này có thể tăng khả năng chấp nhận một số ghi khi replica tạm không sẵn sàng.

Nhưng:

- `ANY` **không phải mức nhất quán đọc**.
- Một ghi `ANY` có thể được xác nhận **khi chưa có replica đích nào lưu bản ghi** theo đường ghi thông thường; đọc ngay có thể chưa thấy nó.
- Hint có thời gian và giới hạn vận hành; mất coordinator, lỗi đĩa hoặc mất hint có thể làm dữ liệu chưa chuyển đi bị mất.
- `ANY` không phải câu trả lời an toàn cho mọi ghi tiền, tồn kho hoặc định danh quan trọng.

Với ứng dụng bình thường, nên cân nhắc `LOCAL_ONE` hoặc `LOCAL_QUORUM` hơn là dùng `ANY` chỉ để tăng tỉ lệ ACK mà không có chính sách RPO phù hợp.

## 5. Đọc và ghi đi qua những bước nào?

### 5.1. Đường ghi: commit log, memtable, replica ACK

Một đường ghi thông thường có thể diễn giải khái quát:

~~~mermaid
sequenceDiagram
    participant A as Java Driver
    participant C as Coordinator
    participant R1 as Replica 1
    participant R2 as Replica 2
    participant R3 as Replica 3
    A->>C: INSERT at LOCAL_QUORUM
    par Gửi tới replicas
        C->>R1: Mutation
        C->>R2: Mutation
        C->>R3: Mutation
    end
    R1->>R1: Commit log / memtable
    R2->>R2: Commit log / memtable
    R1-->>C: ACK
    R2-->>C: ACK
    C-->>A: Success (2/3 đạt CL)
    Note over R3: Replica 3 có thể chậm hoặc mất kết nối
~~~

Mỗi replica thực hiện đường ghi theo cơ chế lưu trữ của Cassandra (ví dụ commit log và memtable trước khi flush sang SSTable; hành vi độ bền phụ thuộc cấu hình). Coordinator trả thành công khi **đủ phản hồi theo CL**, không nhất thiết khi mọi replica đã hoàn tất.

**Phân biệt ba ý:**

1. **Write acknowledged:** số replica đáp ứng CL đã xác nhận.
2. **Persisted/durable:** mức bảo toàn khi sự cố còn phụ thuộc commit log, sync policy, thiết bị lưu trữ, replication và backup.
3. **Converged:** mọi replica cuối cùng có cùng dữ liệu sau replication/repair và xử lý conflict theo quy tắc Cassandra.

Ba ý không đồng nghĩa. RF=3 + CL=ONE không chứng minh cả ba đã đồng bộ ngay tại thời điểm HTTP trả 201.

### 5.2. Đường đọc: liên hệ replica và hòa giải dữ liệu

Ở read path, coordinator chọn replica đủ điều kiện theo CL và topology, trao đổi dữ liệu/digest và có thể đối chiếu những phiên bản nhận được. Mức `QUORUM` giúp tăng khả năng quan sát ghi đã hoàn tất theo quorum phù hợp.

Nếu hai replica có giá trị khác nhau, Cassandra dùng metadata như timestamp/tombstone để xác định kết quả theo semantics của nó; một số tình huống kích hoạt cơ chế read repair tùy phiên bản/cấu hình.

**Quan trọng:** đọc tại một CL cao **không** tự động buộc tất cả replica được sửa hoàn toàn sau mỗi query. Các cơ chế **read repair, anti-entropy repair, hinted handoff** có mục đích và giới hạn khác nhau; không thay thế việc chạy repair theo kế hoạch vận hành.

### 5.3. Tại sao một lần đọc có thể trả dữ liệu cũ?

~~~text
RF=3, W=ONE, R=ONE

Replica A: Order(status=PAID, timestamp=108)  <- nhận write
Replica B: Order(status=PENDING, timestamp=101)
Replica C: Order(status=PENDING, timestamp=101)

Read ONE tới B -> trả PENDING.
Read ONE tới A -> trả PAID.
~~~

Hai kết quả có thể xuất hiện gần nhau mà không phải “driver Java tự phát sinh lỗi”. Đó là đánh đổi cho việc chỉ cần một replica đáp ứng mỗi thao tác. Muốn giảm trường hợp này, chọn CL, kiến trúc DC và đường đọc phù hợp **với cả mức nhất quán của ghi**, không chỉ tăng CL cho SELECT một cách rời rạc.

## 6. Công thức quorum và điều kiện giao nhau

### 6.1. Quorum của RF=3, RF=5 và RF=6

Với số full replicas `N` trong **cùng một tập replica có thể được chọn**, quorum đa số:

\[
Q(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1.
\]

| RF | `Q(RF)` | Số replica có thể không đáp ứng mà quorum vẫn còn (trong phạm vi tập ấy) |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 6 | 4 | 2 |

**RF=2 không chịu mất một replica khi đọc/ghi `QUORUM`**, vì quorum của 2 là 2. Tăng RF mà không tính lại CL có thể làm ứng dụng chịu tải/độ trễ khác trước.

### 6.2. Điều kiện `R + W > RF`

Nếu cùng một partition có **N replica thuộc cùng phạm vi**; một write được xác nhận bởi ít nhất `W` replica, và một read đối chiếu ít nhất `R` replica:

\[
R + W > N
\]

thì hai tập replica xác nhận **bắt buộc giao nhau ít nhất một node**.

Ví dụ RF=3:

| Write `W` | Read `R` | `R+W` | Giao nhau bắt buộc? | Kỳ vọng thực tế |
|---:|---:|---:|---|---|
| 1 | 1 | 2 | Không | Có thể đọc stale |
| 1 | 2 | 3 | Không | Vẫn có thể không thấy ghi vào replica duy nhất |
| 2 | 1 | 3 | Không | Read ONE có thể chọn replica còn trễ |
| 2 | 2 | 4 | Có | Có nền tảng quorum intersection cho ghi đã hoàn tất |
| 3 | 1 | 4 | Có | Mọi read từ replica đã hoàn tất ghi đều có cơ hội thấy write ấy |

Trong hệ RF=5, có thể dùng `W=3, R=3` để có giao nhau (3+3=6>5), hoặc `W=1, R=5` nếu chấp nhận đọc rất khó sẵn sàng. Đây là **phép tính tập hợp**, chưa phải bảo đảm toàn bộ consistency semantics.

### 6.3. Khi nào công thức không được áp dụng máy móc?

Những điều kiện thường bị bỏ quên:

1. **Cùng tập replica:** nếu ghi `LOCAL_QUORUM` ở DC1 và đọc `LOCAL_QUORUM` ở DC2, hai quorum có thể thuộc **hai tập replica rời nhau**. Công thức “2+2>3” áp dụng **riêng từng DC**, không áp dụng xuyên DC.
2. **Write đã hoàn tất:** một write timeout có thể chỉ tới một phần replica; không được tính nó như `W=2` đã xác nhận.
3. **Không có ghi cạnh tranh/timestamp bất thường:** Cassandra giải quyết nhiều xung đột bằng timestamp và tombstones; việc có giao nhau **không tự tạo thứ tự tuyến tính toàn cục** cho các mutation đồng thời.
4. **Repair, lỗi và topology:** replica bị mất lâu, thay node, thay RF, chưa chạy repair hoặc dữ liệu đã bị xóa theo TTL có thể ảnh hưởng quan sát/phục hồi.
5. **Phạm vi consistency:** conditional writes/LWT có giao thức riêng; CL đọc/ghi thông thường không thay thế giao thức compare-and-set.

Do đó phát biểu đúng là: **quorum overlap cung cấp một điều kiện quan trọng để đọc có thể quan sát các ghi đã được quorum chấp nhận trong phạm vi phù hợp**, chứ không thể kết luận “RF3 + QUORUM = serializable database cho mọi workload”.

### 6.4. Read-your-writes, monotonic reads không tự xuất hiện trong mọi luồng

Nếu client ghi tại `LOCAL_QUORUM` ở DC1, sau đó đọc `LOCAL_QUORUM` cũng tại DC1 và không có mutation cạnh tranh với timestamp bất thường, hai quorum địa phương giao nhau. Đây là một cách thiết kế hỗ trợ yêu cầu **đọc thấy lần ghi của mình**.

Nhưng nếu request thứ hai được định tuyến sang DC2, dữ liệu có thể chưa replicate sang đó; `LOCAL_QUORUM` tại DC2 không đảm bảo quan sát ghi ở DC1 ngay. Nếu client chuyển giữa DC hoặc cần “đọc không lùi”, hãy cân nhắc định tuyến theo phiên, mốc version/sequence tại nguồn hoặc một read barrier đã được kiểm chứng.

**Consistency level không phải session token:** cùng tên CL cho hai request không chứng minh chúng nhìn thấy cùng phiên bản trong mọi kịch bản lỗi.

## 7. Một hay nhiều datacenter: chọn locality có chủ đích

### 7.1. Một DC, RF=3

Giả sử toàn bộ Java API và Cassandra đều nằm trong DC1:

- Dữ liệu tạm như telemetry/dashboard cho phép trễ: có thể cân nhắc `LOCAL_ONE` cho đọc, `LOCAL_ONE` hoặc `LOCAL_QUORUM` cho ghi tùy RPO/SLA.
- Đường ghi cần ràng buộc quan sát tốt hơn: thường cân nhắc `LOCAL_QUORUM` cho ghi và đọc cùng DC.
- Các thao tác hiếm cần tất cả replicas: `ALL` tăng ngưỡng xác nhận nhưng giảm khả dụng; không nên đặt mặc định “cho chắc”.

Việc chọn còn phụ thuộc số node, rack, tốc độ mạng, kích thước partition, workload và yêu cầu read-your-writes thực tế.

### 7.2. Hai DC, RF3 mỗi DC

~~~text
DC1: A1 A2 A3  (RF=3)
DC2: B1 B2 B3  (RF=3)

LOCAL_QUORUM ở DC1 -> cần 2 trong {A1,A2,A3}
LOCAL_QUORUM ở DC2 -> cần 2 trong {B1,B2,B3}
QUORUM toàn cục     -> cần 4 trong tổng 6
EACH_QUORUM (write) -> cần 2 ở DC1 và 2 ở DC2
ALL                  -> cần tất cả 6
~~~

So sánh:

| Nhu cầu | CL có thể cân nhắc | Tác động |
|---|---|---|
| API chủ yếu phục vụ người dùng DC1, ghi/đọc trong DC1 | `LOCAL_QUORUM` | Không cần chờ quorum DC2 để thành công; bản DC2 có thể trễ |
| API phục vụ cả hai DC với yêu cầu xác nhận vượt ranh giới DC | `QUORUM` toàn cục hoặc chính sách khác đủ mạnh | Có thể cần đường WAN; latency và khả dụng phụ thuộc topology |
| Ghi phải được quorum chấp nhận ở **mỗi DC** trước ACK | `EACH_QUORUM` cho ghi | Chặt hơn về xác nhận đa DC nhưng nhạy với sự cố một DC |
| Đọc ưu tiên latency tại DC2 dù có khả năng stale | `LOCAL_ONE` | Rẻ hơn, nhưng không đáp ứng RYW xuyên DC mặc định |
| Tất cả replica phải ACK thao tác | `ALL` | Một replica lỗi có thể làm thao tác thất bại |

**Quan trọng:** `QUORUM` toàn cục chỉ bảo đảm **số replica tổng** đáp ứng, không nhất thiết một quorum trong **mỗi DC**. `EACH_QUORUM` được dùng cho ghi khi cần ngưỡng trên từng DC. Cần tách hai lựa chọn này thay vì hiểu là từ đồng nghĩa.

### 7.3. Driver local datacenter và đường mạng

Trong ứng dụng Java, cấu hình local datacenter cho driver để việc chọn coordinator/host và ưu tiên locality phù hợp deployment. `LOCAL_QUORUM` được tính theo **DC của coordinator xử lý request**, do đó cấu hình topology và kết nối không thể bị xem nhẹ.

Ví dụ khởi tạo (các contact point, authentication, TLS và config cụ thể do deployment cung cấp):

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraBootstrap {
    public static CqlSession openDc1Session() {
        // Giả định application config đã cung cấp contact points,
        // credentials, TLS và keyspace nếu cần.
        return CqlSession.builder()
                .withLocalDatacenter("dc1")
                .build();
    }
}
~~~

**Không** tạo session mới cho từng HTTP request: `CqlSession` quản lý kết nối, metadata và load balancing, nên thường được chia sẻ theo lifecycle ứng dụng và đóng khi shutdown. Kết nối sai DC hoặc cấu hình local DC không khớp topology có thể gây lỗi, tăng WAN latency hoặc dùng host không mong muốn.

## 8. Mức nhất quán và các chỉ tiêu khác nhau

### 8.1. Consistency, durability và availability là ba trục

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Consistency của thao tác** | Khi client được ACK, có bao nhiêu replica đáp ứng? Đọc từ đâu? | `LOCAL_ONE` so với `LOCAL_QUORUM` |
| **Durability** | Nếu mất điện/crash sau ACK, có thể mất bao nhiêu dữ liệu? | Commit log, sync, replica, backup, RPO |
| **Availability** | Khi mất node/DC, request có còn đáp ứng được CL trong deadline? | RF3 + quorum chịu một replica không đáp ứng trong DC |
| **Latency** | Chờ quorum và network mất bao lâu? | LOCAL vs cross-DC quorum, replica chậm |
| **Convergence/repair** | Replica còn lệch nhau được xử lý thế nào? | Repair, hints, read repair theo phiên bản |

Tăng consistency level có thể giảm xác suất quan sát stale trong nhiều mẫu workload, nhưng cũng có thể tăng latency và làm request không đạt CL khi đủ replica chưa phản hồi. Tăng RF cũng tăng chi phí lưu và network.

### 8.2. RF3 + LOCAL_QUORUM khi mất node

Với DC1 có RF=3 và node A2 down:

~~~text
Replica A1: online
Replica A2: down
Replica A3: online

LOCAL_QUORUM = 2
Nếu A1 và A3 đáp ứng -> read/write có thể thành công.
Nếu thêm A3 down -> chỉ còn A1 -> không đủ quorum.
~~~

“Có hai replica đang online” là điều kiện về **số lượng**; request thực tế còn có thể timeout vì latency, overload, partition network, lỗi đĩa hoặc node không đáp ứng đúng hạn. Ngược lại, CL `LOCAL_ONE` có thể tiếp tục thành công với một replica trong DC, nhưng phải chấp nhận bảo đảm thấp hơn.

### 8.3. RF1 và RF2 cũng là những lựa chọn có hệ quả

- **RF=1:** `LOCAL_QUORUM` là 1; không thể chịu mất node sở hữu partition mà vẫn đọc/ghi bình thường. Tăng CL không tạo bản sao còn thiếu.
- **RF=2:** quorum là 2; một replica ngừng hoạt động sẽ làm thao tác quorum không đạt yêu cầu.
- **RF=3:** quorum là 2; thường là lựa chọn cân bằng cơ bản trong một DC khi topology và dung lượng cho phép.

Không nên chọn RF chỉ để có điểm số “nhất quán” đẹp trên giấy. RF ảnh hưởng dung lượng (xấp xỉ nhiều bản sao cho mỗi dữ liệu), traffic replication, repair, recovery, số rack và vận hành cluster.

## 9. Mức nhất quán khác giao dịch và xử lý ghi đồng thời

### 9.1. Cassandra dùng timestamp để hòa giải nhiều xung đột

Trong nhiều thao tác ghi thông thường, Cassandra dùng timestamp và quy tắc giải quyết xung đột (thường mô tả là **last-write-wins theo timestamp**, cùng quy tắc đối với tombstone và các tie-breaker).

~~~text
Writer A ghi status=PAID      với timestamp=100
Writer B ghi status=CANCELLED với timestamp=101

Sau khi replica hội tụ, mutation timestamp=101 thường thắng
theo semantics lưu trữ, không phải vì request B đến coordinator trước.
~~~

Nếu đồng hồ client/server lệch hoặc ứng dụng cấp timestamp thủ công, mutation “cũ về mặt nghiệp vụ” nhưng có timestamp cao có thể đè giá trị mới. Đọc/ghi `QUORUM` không tự hiểu logic trạng thái `PENDING → PAID → SHIPPED` hay ngăn một transition sai.

**Một yêu cầu được xác nhận ở QUORUM không phải transaction serializable qua nhiều partition.** Với bất biến quan trọng, phải dùng mô hình và primitive phù hợp, ví dụ conditional write/LWT trên khóa thiết kế đúng hoặc nguồn có thẩm quyền khác.

### 9.2. LWT: `IF NOT EXISTS` khác với ghi bình thường

Đối với một định danh chỉ được claim một lần, Cassandra hỗ trợ **lightweight transaction (LWT)** dựa trên giao thức đồng thuận cho conditional update trong phạm vi áp dụng.

~~~sql
CREATE TABLE username_claims (
    tenant_id uuid,
    username_canonical text,
    user_id uuid,
    request_id uuid,
    PRIMARY KEY ((tenant_id, username_canonical))
);

INSERT INTO username_claims (
    tenant_id, username_canonical, user_id, request_id
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

Một contender nhận `[applied]=true`, contender cạnh tranh có thể nhận `false` hoặc lỗi/timeout cần reconcile. Chỉ **đọc kiểm tra “chưa có” rồi INSERT** không đủ bảo vệ uniqueness.

### 9.3. Hai loại consistency trong một LWT

Một conditional write liên quan hai cấu hình:

1. **Regular consistency level**, ví dụ `LOCAL_QUORUM`, cho phần ghi/đọc thông thường liên quan đến thao tác.
2. **Serial consistency level**, ví dụ `SERIAL` hoặc `LOCAL_SERIAL`, cho pha đồng thuận/serial của LWT.

`SERIAL` và `LOCAL_SERIAL` không phải cách “nâng mọi lệnh INSERT/SELECT lên serializable” nếu không dùng conditional operations phù hợp. Trong multi-DC, `LOCAL_SERIAL` giới hạn phạm vi đồng thuận địa phương theo semantics được triển khai; **không mặc định bảo đảm uniqueness toàn cục tức thời** khi hai DC ghi độc lập vào cùng khóa.

Khi ràng buộc phải toàn cục, chọn một phạm vi phân xử chung và cấu hình LWT/topology được kiểm chứng, hoặc giải pháp cấp phát khóa/ownership khác. Không chỉ bật `LOCAL_QUORUM` trên hai vùng rồi khẳng định “mỗi tên chỉ có một owner trên toàn thế giới”.

### 9.4. LWT không tự tạo transaction nhiều partition

Claim `username_claims` thành công không tự đảm bảo bản ghi `users_by_id` ở partition khác cũng được commit như một transaction ACID thống nhất. Nếu tạo claim rồi worker crash trước khi tạo profile, cần tiến trình phục hồi/idempotency/compensation và đối soát phù hợp.

**Đừng xóa claim vô điều kiện khi timeout:** có thể request khác đã tiếp tục và sử dụng claim đó. Nếu giải phóng, phải bảo vệ theo owner/version/điều kiện thích hợp.

## 10. Java Driver 4.x: đặt consistency level cho từng thao tác

Trong ứng dụng Java, việc chọn CL không nhất thiết phải bị đóng cứng cho toàn bộ service. Đọc trang lịch sử, ghi event và thao tác claim có yêu cầu khác nhau. Driver cung cấp các cấu hình mặc định theo execution profile và khả năng override trên statement.

### 10.1. Chuẩn bị bảng và truy vấn theo partition

Giả sử ứng dụng đã tạo bảng `commerce.order_events_by_day` như mục 2 và chọn `NetworkTopologyStrategy` với RF=3 trong DC địa phương. Event được nhận diện bằng một primary key ổn định:

~~~text
Partition: (tenant_id, customer_id, bucket_day)
Clustering: (event_time, event_id)
~~~

`event_id` giúp phân biệt hai event cùng timestamp và hỗ trợ nhận diện event khi retry. Nó **không tự biến mọi request thành idempotent** nếu cùng sự kiện có thể tạo một `event_id` mới mỗi lần gửi lại. Producer phải bảo toàn event ID qua retry.

### 10.2. Repository đọc/ghi với CL tường minh

Ví dụ **Java 17 + Apache Cassandra Java Driver 4.x**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public final class CassandraEventRepository {
    public record Event(
            UUID tenantId,
            UUID customerId,
            LocalDate bucketDay,
            Instant eventTime,
            UUID eventId,
            String eventType,
            String payload
    ) {}

    public record EventRow(
            Instant eventTime,
            UUID eventId,
            String eventType,
            String payload
    ) {}

    private final CqlSession session;
    private final PreparedStatement write;
    private final PreparedStatement read;

    public CassandraEventRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.write = session.prepare(
                "INSERT INTO commerce.order_events_by_day " +
                "(tenant_id, customer_id, bucket_day, " +
                "event_time, event_id, event_type, payload) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?)");

        this.read = session.prepare(
                "SELECT event_time, event_id, event_type, payload " +
                "FROM commerce.order_events_by_day " +
                "WHERE tenant_id = ? AND customer_id = ? " +
                "AND bucket_day = ? " +
                "AND event_time >= ? AND event_time < ? " +
                "LIMIT 50");
    }

    public void appendAtLocalQuorum(Event event) {
        Objects.requireNonNull(event);
        // tenantId đã được xác thực/ủy quyền ở tầng service.
        var statement = write.bind(
                event.tenantId(),
                event.customerId(),
                event.bucketDay(),
                event.eventTime(),
                event.eventId(),
                event.eventType(),
                event.payload()
        ).setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }

    public List<EventRow> readOneDay(
            UUID authenticatedTenantId,
            UUID customerId,
            Instant fromInclusive,
            Instant toExclusive,
            boolean needQuorumRead
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(fromInclusive);
        Objects.requireNonNull(toExclusive);

        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("invalid time range");
        }
        LocalDate firstDay = fromInclusive.atZone(ZoneOffset.UTC)
                .toLocalDate();
        LocalDate lastDay = toExclusive.minusNanos(1)
                .atZone(ZoneOffset.UTC).toLocalDate();
        if (!firstDay.equals(lastDay)) {
            throw new IllegalArgumentException(
                    "one query must fit one UTC bucket day");
        }

        var cl = needQuorumRead
                ? DefaultConsistencyLevel.LOCAL_QUORUM
                : DefaultConsistencyLevel.LOCAL_ONE;

        var statement = read.bind(
                authenticatedTenantId,
                customerId,
                firstDay,
                fromInclusive,
                toExclusive
        ).setConsistencyLevel(cl)
         .setPageSize(50);

        ResultSet result = session.execute(statement);
        List<EventRow> rows = new ArrayList<>();
        for (Row row : result) {
            rows.add(new EventRow(
                    row.getInstant("event_time"),
                    row.getUuid("event_id"),
                    row.getString("event_type"),
                    row.getString("payload")));
        }
        return rows;
    }
}
~~~

Những quyết định quan trọng:

- `CqlSession` được **dùng chung** theo lifecycle của ứng dụng; các prepared statements được tạo một lần và tái sử dụng, không chuẩn bị lặp cho mỗi request.
- `appendAtLocalQuorum` chọn `LOCAL_QUORUM` vì ví dụ yêu cầu ghi được xác nhận bởi quorum của DC địa phương. Nó không cam kết đồng bộ tức thời sang mọi DC khác.
- `readOneDay` minh họa một endpoint có thể chọn `LOCAL_ONE` khi cho phép eventual consistency hoặc `LOCAL_QUORUM` khi cần mức xác nhận mạnh hơn trong DC. Không để client tự tăng/hạ CL tùy ý nếu ảnh hưởng bảo mật, SLA hoặc nghiệp vụ.
- `bucketDay` được tính theo UTC từ event time. Reader chỉ truy vấn một bucket để tránh cross-partition scan ngoài dự tính; đọc nhiều ngày cần chia bucket và merge kết quả có phân trang.
- `LIMIT 50` chặn số hàng trả trên một truy vấn, nhưng không giới hạn dung lượng của một giá trị `payload` quá lớn hoặc số partition của một API tổng. Thêm giới hạn kích thước payload, query window, deadline và memory budget.
- Bài chỉ dùng các thao tác **ghi/đọc thông thường**, không gắn `SERIAL` cho lệnh `INSERT` không điều kiện.

**Về tính chính xác của dữ liệu:** Nếu đây là bảng event dựa trên outbox MongoDB, Cassandra là projection có thể tái tạo; service nên định nghĩa checkpoint/lag và cách đọc dữ liệu mới chưa tới. Nếu Cassandra là nguồn gốc của event, yêu cầu durability, repair, backup và failure handling phải chặt hơn. CL không tự xác định vai trò của kho dữ liệu.

### 10.3. Cấu hình mặc định và execution profiles

Đối với hệ có nhiều đường đọc/ghi, có thể:

- Dùng profile đọc dashboard với `LOCAL_ONE` và deadline thấp.
- Dùng profile ghi event và đọc tương tác với `LOCAL_QUORUM`.
- Dùng profile cho LWT có regular CL và serial CL được kiểm soát.
- Cho phép override trên từng statement khi business contract yêu cầu rõ.

Không gán toàn ứng dụng một CL mạnh nhất “cho an toàn” nếu nó khiến các truy vấn báo cáo không cần thiết chờ quorum. Ngược lại, không giảm toàn bộ về `ONE` chỉ vì benchmark nhanh hơn mà bỏ qua read-your-writes hoặc chống mất dữ liệu.

Trong code thực, driver còn có request timeout, retry policy, load balancing, speculative execution và cấu hình kết nối. Những tùy chọn này phải tương thích với **idempotency của từng thao tác**, không thể xem CL là tham số duy nhất của chất lượng dịch vụ.

### 10.4. Conditional write Java với hai CL

Đối với bảng `username_claims` đã tạo ở mục 9:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.util.UUID;

public final class CassandraUsernameClaim {
    private final CqlSession session;
    private final PreparedStatement claim;

    public CassandraUsernameClaim(CqlSession session) {
        this.session = session;
        this.claim = session.prepare(
                "INSERT INTO commerce.username_claims " +
                "(tenant_id, username_canonical, user_id, request_id) " +
                "VALUES (?, ?, ?, ?) IF NOT EXISTS");
    }

    public boolean tryClaim(
            UUID tenantId,
            String canonicalUsername,
            UUID userId,
            UUID requestId
    ) {
        var stmt = claim.bind(
                tenantId, canonicalUsername, userId, requestId)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        return session.execute(stmt).wasApplied();
    }
}
~~~

Đây là ví dụ **phân xử trong phạm vi LOCAL_SERIAL**. Không dùng nó như lời bảo đảm duy nhất toàn cầu khi client từ hai DC độc lập cùng claim một username; hãy xem yêu cầu global scope và giao thức `SERIAL`/topology thích hợp.

`wasApplied()=false` không tự nói đó là một **replay** của cùng request hay một contender khác. Cần truy vấn owner hiện tại theo khóa có thẩm quyền, đối chiếu request ID/fingerprint và phân loại business conflict. Nếu `execute` timeout, chưa chắc biết claim có được áp dụng không; không biến exception thành `false`.

## 11. Timeout và ghi chưa rõ kết quả

### 11.1. Một ghi có thể thành công nhưng client không nhận ACK

~~~mermaid
sequenceDiagram
    participant A as Java API
    participant C as Coordinator
    participant R1 as Replica A
    participant R2 as Replica B
    participant R3 as Replica C
    A->>C: INSERT CL=LOCAL_QUORUM
    C->>R1: Mutation
    C->>R2: Mutation
    R1-->>C: ACK
    R2-->>C: ACK
    Note over C: Quorum đã đủ
    C--xA: Phản hồi bị mất / client timeout
    A->>A: Outcome UNKNOWN
    Note over A,R3: Retry phải dựa trên khóa/idempotency đã thiết kế
~~~

Tương tự, khi coordinator gửi mutation nhưng không thu đủ ACK trước deadline, một số replica có thể đã ghi thành công. `WriteTimeout` không có nghĩa “không có replica nào nhận dữ liệu”. Đừng trả “ghi chắc chắn thất bại và chưa có hiệu ứng” chỉ vì client gặp timeout.

### 11.2. Các lỗi thường gặp

| Loại lỗi | Tình huống khái quát | Hướng xử lý |
|---|---|---|
| `UnavailableException` | Không đủ replica đang được xem là sẵn sàng để đáp ứng CL trước khi thực hiện yêu cầu theo đường thông thường | Giảm tải, kiểm tra node/topology/CL; báo unavailable, không âm thầm hạ consistency cho nghiệp vụ quan trọng |
| `ReadTimeoutException` | Không có đủ response hợp lệ trong thời gian cho phép | Có thể retry read có giới hạn nếu caller còn deadline, kiểm tra lag và sức khỏe replica |
| `WriteTimeoutException` | Không đủ ACK đúng hạn | **Unknown write outcome**; đối soát theo event/request ID trước khi phát hiệu ứng mới |
| `ReadFailureException` | Replica báo lỗi xử lý read | Điều tra vận hành, phân loại retry theo policy |
| `WriteFailureException` | Replica báo lỗi trong write | Không đoán tất cả mutation đã rollback; kiểm tra kết quả và retry an toàn |
| `NoNodeAvailableException` hoặc lỗi kết nối tương ứng | Driver không chọn được host thích hợp/không kết nối được | Circuit breaker, failover theo thiết kế, không coi là “không có dữ liệu” |

Tên lớp lỗi cụ thể phụ thuộc driver/phiên bản. Tập trung vào **ý nghĩa lỗi**, đặc biệt khác nhau giữa “không có row” và “không xác minh được row vì cluster không sẵn sàng”.

### 11.3. Retry an toàn yêu cầu idempotency

Với một event có primary key xác định bởi `tenantId, customerId, bucketDay, eventTime, eventId` và payload cố định, insert lại cùng key có thể là một thao tác idempotent theo hợp đồng được thiết kế. Nhưng vẫn phải xét mutation timestamp, TTL, ghi cạnh tranh và mọi side effect ngoài Cassandra.

Những thao tác **không** được retry mù quáng:

- Counter update như `UPDATE ... SET count = count + 1` trên Cassandra counter.
- Tạo ID ngẫu nhiên mới cho mỗi lần retry, khiến một event trở thành nhiều row.
- LWT `IF NOT EXISTS` khi chưa tra lại owner để hiểu false/timeout.
- Gửi email hoặc thanh toán bên ngoài trong callback/retry loop.
- Ghi có TTL mà retry làm thay đổi thời điểm hết hạn nếu hợp đồng cần giữ expiry tuyệt đối.

Khi sử dụng retry policy của Java Driver, chỉ đánh dấu `idempotent` cho những statement **thật sự** an toàn khi phát lại theo ngữ nghĩa nghiệp vụ. Không đặt `setIdempotent(true)` đại trà để lấy speculative execution hoặc retry nhanh hơn.

### 11.4. “Hạ consistency để cứu request” có thể đổi hợp đồng

Giả sử API thanh toán đã công bố đọc/ghi `LOCAL_QUORUM` để bảo đảm một mức quan sát nhất định. Khi một replica lỗi, service tự chuyển sang `LOCAL_ONE` mà không báo caller. Điều đó có thể khiến những request sau nhìn thấy phiên bản cũ.

Thay đổi CL lúc lỗi phải là **quyết định nghiệp vụ có chủ đích** (ví dụ dashboard cho phép stale). Với state tài chính, quyền truy cập hoặc đơn hàng cần xác nhận, thường tốt hơn là trả lỗi tạm thời/đánh dấu `PENDING` cho đến khi đối soát, thay vì lặng lẽ giảm mức nhất quán.

## 12. Hinted handoff, read repair và anti-entropy repair

### 12.1. Hinted handoff là cơ chế hỗ trợ truyền mutation bị lỡ

Nếu một replica tạm không nhận mutation, Cassandra có thể lưu **hint** để phát lại sau khi replica đó trở về, theo chính sách/configuration.

~~~text
t0: RF=3, replica A và B ghi, C tạm down.
t1: Write LOCAL_QUORUM có thể ACK với A+B.
t2: C hoạt động trở lại; hints có thể giúp chuyển dữ liệu bị lỡ.
~~~

Nhưng:

- Hints có giới hạn thời gian, dung lượng và điều kiện phát lại.
- Replica có thể down quá lâu hoặc dữ liệu/hints bị mất.
- Hints không giải quyết mọi divergence phát sinh từ thay đổi topology, TTL, deletion hoặc sự cố khác.
- **Hinted handoff không thay thế repair** và càng không thay thế backup.

### 12.2. Read repair xử lý divergence được quan sát trên read path

Trong một số tình huống, Cassandra phát hiện replica không đồng nhất khi đọc và thực hiện cơ chế repair theo read path, tùy phiên bản/cấu hình/bảng. Ví dụ Cassandra 4.x có các chế độ liên quan read repair, nhưng không nên mặc định mọi bản sao mọi partition được quét/sửa sau mỗi `SELECT`.

Nếu ứng dụng chỉ đọc một số partition nóng, phần lớn partition khác có thể không bao giờ được chạm tới bằng read repair. Muốn đảm bảo khả năng hội tụ trên toàn bộ phạm vi dữ liệu, phải có kế hoạch **anti-entropy repair**.

### 12.3. Anti-entropy repair là phần của vận hành

Repair chủ động so sánh/sửa dữ liệu giữa replica trong các phạm vi token/keyspace/table phù hợp, giúp xử lý divergence mà hints/read không tự hoàn tất.

Trong vận hành cần:

1. Lên lịch và giám sát repair phù hợp với kích thước dữ liệu, topology và yêu cầu sản phẩm.
2. Điều chỉnh tải repair để không làm p95/p99 read/write vượt SLA.
3. Kiểm tra node vừa thay/thêm, tăng RF, thay topology hoặc vừa hồi phục sau thời gian dài.
4. Theo dõi thất bại, tiến độ, dữ liệu lệch và tài nguyên I/O/network.
5. Phối hợp với chính sách xóa/tombstones/`gc_grace_seconds` để tránh nguy cơ dữ liệu bị hồi sinh khi replica còn bản cũ.

Repair **không phải backup**. Nếu cả ba replica đã xóa cùng một row do thao tác nhầm, repair không giúp dựng lại row đã bị xóa có chủ đích. Cần backup/PITR tương ứng theo khả năng triển khai.

### 12.4. Tombstones và nguy cơ dữ liệu hồi sinh

Delete/TTL trong Cassandra thường liên quan **tombstones** để các replica biết một dữ liệu đã bị xóa. Nếu tombstone được dọn quá sớm trong khi một replica down lâu vẫn giữ bản cũ, bản cũ có thể được truyền lại và trở thành dữ liệu “hồi sinh” trong một số điều kiện.

`gc_grace_seconds` và repair policy cần được xem cùng nhau. Không giảm grace period về 0 chỉ để giảm dung lượng tombstone khi chưa hiểu topology, repair và nguồn sự kiện. CL cao của một số request **không tự loại bỏ** rủi ro do vận hành tombstone/repair sai.

## 13. Quy trình chọn mức nhất quán theo yêu cầu nghiệp vụ

Thay vì hỏi “CL nào mạnh nhất?”, hãy trả lời bốn nhóm câu hỏi:

1. **Dữ liệu này là nguồn gốc hay projection?** Nếu Cassandra chỉ lưu projection sự kiện từ MongoDB, có thể chấp nhận lag và rebuild. Nếu Cassandra là nguồn gốc duy nhất, RPO/backup phải rõ ràng.
2. **Độ mới cần đến đâu?** Dashboard cho phép trễ vài giây khác với API phải đọc thấy trạng thái vừa commit.
3. **Phạm vi DC nào?** Toàn bộ request nằm trong một DC hay client có thể chuyển vùng ngay sau ghi?
4. **Mức downtime có thể chấp nhận?** Khi mất một node/một DC, trả tạm unavailable hay phục vụ bản cũ có thông báo?

### 13.1. Ma trận lựa chọn khởi đầu

| Workload | Đề xuất **để đánh giá thử**, không phải quy tắc bất biến | Điều cần kiểm chứng |
|---|---|---|
| Telemetry/dashboard trễ được | Write `LOCAL_ONE` hoặc `LOCAL_QUORUM`; read `LOCAL_ONE` | Loss window, late writes, repair/lag, bucket và TTL |
| Event lookup nguồn tại một DC | Write `LOCAL_QUORUM`; read `LOCAL_QUORUM` | RYW trong DC, latency p99, node failure |
| Projection dẫn xuất từ outbox | Write `LOCAL_QUORUM` hoặc mức theo SLA; read `LOCAL_ONE` nếu chấp nhận stale | Checkpoint, rebuild, idempotency, stale indicator |
| Ghi cần xác nhận quorum từng DC | `EACH_QUORUM` cho write | WAN latency và tình huống mất một DC |
| Đọc tại nhiều DC ngay sau ghi | Thiết kế quorum/phạm vi chung hoặc read barrier/session routing | Ghi DC1 có được nhìn thấy từ DC2 trước ACK hay không |
| Unique claim conditional write | LWT `IF NOT EXISTS` với serial/regular CL phù hợp | Global/local serial scope, timeout, duplicate/owner |
| Workload thanh toán cần invariant nhiều entity | Không quyết định chỉ bằng CL Cassandra | Cần transaction/idempotency/authority được thiết kế độc lập |

Từ “đề xuất” trong bảng nghĩa là **điểm bắt đầu benchmark và kiểm chứng yêu cầu**, không phải CL mặc định đúng cho mọi cluster. RF, số DC, latency mạng, repair và nhịp ghi phải được xác định trước khi chốt.

### 13.2. Chọn read CL và write CL cùng nhau

Sai lầm phổ biến là service ghi `ONE` vì nhanh, rồi một endpoint được đổi lên `QUORUM` và kỳ vọng “tự động thấy mọi ghi thành công ngay”.

Với RF3, `W=1` và `R=2` cho tổng 3, **không bắt buộc giao nhau**. Nếu ghi chưa replicate đủ, read quorum có thể vẫn không thấy ghi ấy. Phải thiết kế cả cặp W/R và phạm vi đọc/ghi tương ứng.

### 13.3. Tách đường đọc theo contract

Một service có thể cung cấp:

~~~text
GET /events/recent        -> cho phép eventual consistency, LOCAL_ONE
GET /events/confirmed     -> yêu cầu mức đọc cao hơn, LOCAL_QUORUM
GET /events/after-write   -> LOCAL_QUORUM cùng DC + checkpoint/version
GET /events/cross-region  -> cần thiết kế đường dữ liệu toàn vùng riêng
~~~

Không nên expose `consistencyLevel=ANY|ONE|ALL` tự do cho người dùng mà không có kiểm soát; nó ảnh hưởng chi phí, độ mới và availability. Nếu cần endpoint “fresh”, hợp đồng phải mô tả điều kiện đảm bảo và lỗi khi không thể đáp ứng.

## 14. Đo hiệu năng và quan sát mức nhất quán

### 14.1. Những số liệu cần có

| Nhóm metric | Câu hỏi |
|---|---|
| Read/write latency p50/p95/p99 theo CL | `LOCAL_QUORUM` có vượt latency SLA khi replica chậm? |
| Read/write timeout/failure/unavailable theo CL | Có đang thiếu replica hoặc quá tải coordinator? |
| Node và DC health, tình trạng rack | Các miền lỗi có còn đủ replica để đạt quorum? |
| Pending hints, hint delivery/drop | Replica nào bỏ lỡ writes và có được bắt kịp? |
| Repair success/failure, repair backlog | Dữ liệu có hội tụ theo chính sách vận hành? |
| Commit log/disk space, GC, compaction | Thành công về CL có đang bị I/O bottleneck? |
| Tombstone warnings, partition size | TTL/delete và thiết kế partition có gây đọc chậm? |
| Driver in-flight requests, pool saturation, retries | Latency phía ứng dụng xuất phát từ network/queue hay server? |
| Cross-DC traffic/replication delay | Thời gian nhìn thấy ghi ở vùng khác có đáp ứng SLA? |
| Unknown write outcomes và reconciliations | Retry có tạo hai event hoặc bỏ sót event không? |

Không dùng token, raw primary key hoặc ID khách hàng làm metric labels có cardinality vô hạn. Ghi trace/correlation ID đã xử lý, tên loại operation và CL là đủ cho nhiều phân tích hiệu năng.

### 14.2. Benchmark cùng workload, cùng topology

Một thử nghiệm công bằng giữa `LOCAL_ONE` và `LOCAL_QUORUM` nên:

1. Giữ ổn định dataset, RF, index/table schema, kích thước partition, client concurrency và tải nền.
2. Đo cả **latency** và **tỉ lệ kết quả stale/độ mới mong đợi**, không chỉ throughput.
3. Thử khi tất cả node khỏe và khi một replica bị chậm/mất.
4. Xét traffic đồng thời với compaction, repair và large partition.
5. Thử đường mạng thật khi multi-DC; latency WAN giả lập trong unit test thường không đủ.

Không dùng 10 rows trên một Cassandra node RF1 để kết luận sự khác biệt CL cho cluster production RF3 đa rack.

## 15. Kiểm thử tính nhất quán và sự cố

### 15.1. Ma trận kiểm thử

| Kịch bản | Thiết lập | Kết quả cần xác minh |
|---|---|---|
| RF3/ONE | Ghi ở ONE, đọc ONE từ replica khác trước khi hội tụ | Có thể quan sát stale theo mô hình; app không hứa RYW vô điều kiện |
| RF3/LOCAL_QUORUM | Ghi+đọc quorum cùng DC, không có write đồng thời | Ghi đã ACK được quan sát theo phạm vi kỳ vọng; test trên cluster thật |
| Mất một replica | DC RF3, một replica không đáp ứng | `LOCAL_QUORUM` còn có thể thành công với hai replica khỏe |
| Mất hai replica | DC RF3, chỉ còn một replica | `LOCAL_QUORUM` không đủ replica; app trả lỗi đúng, không hạ CL ngầm |
| RF2/QUORUM | RF2, một replica down | Không đạt quorum; hiểu rằng quorum là 2 |
| Hai DC local quorum | Write ở DC1, ngay lập tức read DC2 | Có thể chưa đọc thấy; không áp công thức quorum riêng DC cho toàn vùng |
| EACH_QUORUM write | DC1 và DC2 RF3, một DC bị gián đoạn | Không đủ quorum trong DC bị lỗi, write có thể thất bại |
| QUORUM toàn cục | Hai DC RF3, yêu cầu 4 ACK | Đo latency xuyên DC và phản hồi khi DC khác chậm |
| Timeout sau ghi | Chặn response sau khi quorum đã ghi | Client ghi nhận UNKNOWN, dùng eventId/requestId để đối soát |
| Retry cùng event ID | Gửi lại insert cùng primary key/payload | Không tạo hai event logic hoặc hai side effects |
| LWT hai contender | Cùng claim một `(tenantId, username)` | Không hai owner cùng thắng trong phạm vi serial consensus phù hợp |
| Ghi đồng thời khác timestamp | Hai writer ghi cùng cell | Kết quả theo timestamp semantics; không phụ thuộc thứ tự HTTP |
| Replica down lâu | Tắt replica quá cửa sổ hint rồi bật lại | Repair theo quy trình mới giúp hội tụ, không trông đợi hints mãi mãi |
| TTL/delete/tombstone | Xóa khi replica không sẵn sàng lâu | Không có dữ liệu hồi sinh theo chính sách repair/grace đã kiểm chứng |
| Thay RF/topology | Tăng RF hoặc thêm rack/node | Dữ liệu mới được đồng bộ đầy đủ sau các bước vận hành, không chỉ đổi metadata |

### 15.2. Integration test thay vì mock driver

Unit test có thể xác minh Java code đặt `LOCAL_QUORUM` hoặc `LOCAL_ONE` đúng vào statement, validation bucket và quyết định retry. Nhưng **mock `CqlSession` không chứng minh quorum thật** hoặc khả năng chịu lỗi.

Để kiểm thử replication:

- Dùng cluster Cassandra thử có đủ node/rack/DC mô phỏng đúng topology và RF.
- Chủ động gây chậm/mất một hoặc nhiều replica rồi đo response và số ACK thực tế qua công cụ phù hợp.
- Thực hiện ghi, đọc ở nhiều CL và nhiều DC, theo dõi dữ liệu trên các replica sau khi khôi phục.
- Kiểm tra failover, timeout client, retry của prepared statements và consistency của kết quả.
- Tách test đúng dữ liệu/consistency khỏi test hiệu năng; một cluster giả lập ít tài nguyên không thay thế benchmark production.

**Không chạy thử gây lỗi node, thay RF hay repair nặng trên production chỉ để chứng minh ví dụ trong bài.** Các thao tác này thuộc môi trường thử và kế hoạch vận hành được phê duyệt.

## 16. Bài tập tình huống có đáp án định hướng

### Bài tập 1 — Tính quorum của RF=5

Một datacenter có RF=5. Đọc và ghi `LOCAL_QUORUM` cần bao nhiêu replica phản hồi? Nếu mất hai replica thì còn khả dụng không?

**Đáp án định hướng:** `floor(5/2)+1=3`. Khi còn ba replica khỏe, quorum **có thể** đạt nếu chúng trả lời trong deadline. Mất thêm một replica thì chỉ còn hai, không đạt CL quorum.

### Bài tập 2 — Vì sao W=1, R=2 không đủ với RF3?

Ứng dụng ghi `ONE` rồi lập tức đọc `QUORUM` và kỳ vọng chắc chắn thấy ghi. Hãy tìm hai tập replica không giao nhau.

**Đáp án định hướng:** Write có thể chỉ được A xác nhận; read từ B và C nên `W+R=1+2=3` không lớn hơn RF=3. Không có giao nhau bắt buộc. Muốn yêu cầu đó cần thiết kế W/R và phạm vi rõ hơn, thường xem xét quorum cho cả ghi và đọc.

### Bài tập 3 — LOCAL_QUORUM xuyên hai datacenter

DC1 và DC2 đều có RF3. API ghi `LOCAL_QUORUM` ở DC1, rồi người dùng ngay lập tức truy cập app tại DC2 và đọc `LOCAL_QUORUM`. Có chắc thấy giá trị mới không?

**Đáp án định hướng:** Không. DC1 quorum và DC2 quorum là hai tập riêng; replication có thể trễ. Cần routing theo phiên, mốc version, global quorum strategy hoặc cơ chế đồng bộ phù hợp với SLA.

### Bài tập 4 — Write timeout và retry

Java gửi event `E-19` ở `LOCAL_QUORUM` nhưng gặp timeout. API tạo `eventId` mới rồi gửi lại. Có thể sai ở đâu?

**Đáp án định hướng:** Request đầu có thể đã được một hoặc đủ replica ghi, nhưng ACK bị mất. ID mới tạo row thứ hai. Giữ event ID/request ID ổn định, dùng ledger/reconciliation/idempotency và phân biệt unknown outcome với thất bại chắc chắn.

### Bài tập 5 — Vì sao `ALL` không đủ bảo vệ chuyển trạng thái?

Hai worker cùng ghi `status=PAID` và `status=CANCELLED` lên một đơn, mỗi lệnh `ALL`, timestamp khác nhau. `ALL` có ngăn transition sai không?

**Đáp án định hướng:** Không. `ALL` tăng ngưỡng replica ACK, không áp quy tắc business transition hoặc thứ tự giao dịch. Cassandra có semantics timestamp; nếu cần kiểm tra state/version trước update, cần LWT hoặc mô hình coordinator/authority khác phù hợp.

### Bài tập 6 — Hinted handoff có thay repair không?

Replica C ngừng hoạt động quá lâu, hints hết hạn; C trở lại. Liệu chỉ chờ một lần đọc `ONE` có đảm bảo toàn bộ dữ liệu trên C được phục hồi không?

**Đáp án định hướng:** Không. Hints và read repair có giới hạn; cần anti-entropy repair theo kế hoạch, kiểm soát tombstones/`gc_grace_seconds` và kiểm tra dữ liệu thực.

### Bài tập 7 — RF=2 và khả năng chịu lỗi

Một đội chọn RF2 vì “quorum 2 nghĩa là cần hai node, nhanh hơn RF3”. Khi mất một node, ứng dụng còn bao nhiêu khả năng đạt `QUORUM`?

**Đáp án định hướng:** RF2 quorum là 2, nên mất một node thì không đủ quorum. RF3 quorum=2 thường chịu một replica down trong phạm vi DC nếu các node còn lại khỏe; cần đánh giá dung lượng và failure domains.

### Bài tập 8 — LWT có giải quyết mọi invariant không?

Service tạo claim username bằng `IF NOT EXISTS` rồi ghi profile vào partition khác. Claim thành công nhưng process crash trước khi ghi profile. Có thể nói đã có transaction nguyên tử hai bảng không?

**Đáp án định hướng:** Không. LWT bảo vệ conditional write trong phạm vi hỗ trợ; hai partition không tự cùng commit. Cần saga/recovery/idempotency và quy trình đối soát claim mồ côi.

### Bài tập 9 — Chọn CL cho API có hai SLA

Màn hình dashboard cho phép dữ liệu trễ 10 giây, còn endpoint vừa gửi event cần đọc thấy chính event ấy trong DC1. Bạn có đặt cùng `LOCAL_ONE` cho mọi request không?

**Đáp án định hướng:** Không nhất thiết. Dashboard có thể cân nhắc `LOCAL_ONE` nếu chấp nhận stale và có quy trình cập nhật. Endpoint cần RYW có thể cần `LOCAL_QUORUM` cho read/write cùng DC với mốc event/version, không có bất thường cạnh tranh. Đo SLA/latency và xác minh thực nghiệm.

## 17. Checklist áp dụng khi thiết kế Java/Cassandra

1. **Partition key:** dữ liệu được phân bố dựa trên khóa nào? Mọi contender cùng một logical record có truy cập cùng partition/key không?
2. **RF:** mỗi DC có bao nhiêu full replicas và có đủ rack/failure domains để phân tán thật không?
3. **Strategy:** keyspace dùng `NetworkTopologyStrategy` phù hợp tên DC và topology chưa?
4. **CL cho ghi:** yêu cầu một replica, quorum tại DC, toàn cluster hay quorum mỗi DC? Hợp đồng RPO có chấp nhận kết quả đó không?
5. **CL cho đọc:** read CL có được chọn cùng write CL và cùng phạm vi DC chưa? Có hứa RYW/monotonic reads không?
6. **Quorum math:** đã tính `R+W>RF` cho **đúng tập replica** chưa; có nhớ nó không bảo đảm linearizability với ghi cạnh tranh/timestamp không?
7. **Multi-DC:** nếu người dùng chuyển vùng sau ghi, có session routing, version barrier hoặc ngưỡng xác nhận xuyên DC được kiểm chứng chưa?
8. **LWT:** với unique claim/CAS, có dùng `IF NOT EXISTS` hoặc điều kiện phù hợp, chọn regular + serial consistency và xử lý `wasApplied=false`/timeout đúng chưa?
9. **Retry:** sự kiện có event/request ID ổn định không? Counter/TTL/external side effects có bị áp dụng lặp sau timeout không?
10. **Durability:** `durable_writes`, commit log, replication, backup, restore và RPO/RTO được hiểu khác CL chưa?
11. **Repair:** hinted handoff, read repair, anti-entropy repair, topology change và tombstone grace có kế hoạch vận hành không?
12. **Performance:** đã đo p95/p99 theo CL, load khi mất replica, cross-DC WAN, compaction/repair và timeout chưa?
13. **Authorization:** tenant/record scope ở API và CQL đã được kiểm soát? Consistency không thay thế phân quyền.
14. **Monitoring:** biết khi nào node không đủ quorum, hints backlog, repair fail, data divergence hoặc unknown write outcome không?

**Kết luận:** Cassandra phân phối dữ liệu theo partition và nhân bản dựa trên replication factor của keyspace, còn **consistency level là mức xác nhận của mỗi thao tác đọc/ghi**. Với RF3 trong một DC, `LOCAL_QUORUM` thường cần hai replica; với hai DC RF3 mỗi nơi, `QUORUM` toàn cục cần bốn replica, còn `LOCAL_QUORUM` chỉ cần hai replica tại DC của coordinator. Công thức `R+W>RF` giúp giải thích giao nhau nhưng không tự tạo transaction tuyến tính hóa, chống ghi đồng thời hoặc bảo đảm read-your-writes xuyên DC. Ứng dụng Java cần chọn CL theo đúng nghiệp vụ, cấu hình driver/topology, giữ idempotency khi timeout và có repair/backup/kiểm thử lỗi — khi ấy mới biến replication thành một thiết kế nhất quán có thể vận hành.
