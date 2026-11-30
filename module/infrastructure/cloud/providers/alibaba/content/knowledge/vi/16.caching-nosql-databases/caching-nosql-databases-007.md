# ApsaraDB for MongoDB và lựa chọn replica set hoặc sharding trên Alibaba Cloud

## 1. Bối cảnh, mục tiêu và phạm vi

Trong chương **Cache và cơ sở dữ liệu NoSQL** của module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng Spring Boot có thể chạy trên ECS hoặc ACK, lưu hình ảnh trong OSS và dùng cơ sở dữ liệu để quản lý đơn hàng, hồ sơ hoặc sự kiện. MongoDB phù hợp với nhiều loại dữ liệu dạng document, nhưng **chọn mô hình triển khai** có ảnh hưởng trực tiếp tới tốc độ đọc/ghi, tính nhất quán, khả năng phục hồi, cấu trúc truy vấn và chi phí.

**ApsaraDB for MongoDB** là dịch vụ MongoDB được quản lý trên Alibaba Cloud, cung cấp các lựa chọn như **standalone, replica set và sharded cluster** theo phiên bản/SKU/region. Bài này giải quyết câu hỏi: **khi nào dùng replica set, khi nào phải chuyển sang sharding?**

Sau khi học, bạn có thể:

1. Mô tả primary, secondary, hidden và read-only nodes của **ApsaraDB replica set**.
2. Giải thích failover, election, oplog, replication lag, read preference, read concern và write concern.
3. Hiểu **mongos**, **shards** (mỗi shard là một replica set), **ConfigServer replica set**, chunks và balancer.
4. Chọn shard key dựa trên cardinality, write distribution, query targeting, uniqueness và hotspot.
5. So sánh range/hashed/compound sharding, targeted query và scatter-gather.
6. Thiết kế kết nối URI có HA qua VPC cho ứng dụng Spring Boot chạy trên ACK/ECS.
7. Phân biệt yêu cầu atomicity một document, transaction đa document và distributed transaction qua shards.
8. Dự toán chi phí, capacity, monitoring, backup/restore, security và migration từ replica set sang sharded cluster.
9. Xử lý lỗi failover, read stale, lỗi sharding và balancer imbalance.
10. Hoàn thành bài thực hành khảo sát workload, tạo index/shard, so sánh truy vấn và lập kế hoạch mở rộng.

**Các giới hạn cần nhớ:** Tài liệu ApsaraDB cập nhật năm 2026 có thông tin về MongoDB 8.0 và nhiều phiên bản cũ hơn. Không phải mọi tính năng, số lượng shard/mongos, topology, storage class, thao tác reshard hay API đều giống nhau ở mọi phiên bản và region. Các cấu hình trong bài chỉ là **ví dụ sandbox**, không chứa endpoint hoặc credential thật.

## 2. MongoDB có vai trò gì trong kiến trúc Alibaba Cloud?

MongoDB là database document: một record thường biểu diễn bằng BSON với các trường lồng nhau, mảng và schema linh hoạt hơn relational row. Trong ứng dụng thương mại điện tử, MongoDB có thể lưu catalog sản phẩm nhiều thuộc tính, hồ sơ cá nhân hóa hoặc sự kiện nghiệp vụ; trong khi:

- **ApsaraDB RDS / PolarDB / OceanBase** thường phù hợp nếu tính quan hệ, join và transaction theo mô hình SQL là trọng tâm.
- **Tair (Redis-compatible)** chủ yếu phục vụ cache tốc độ thấp độ trễ, session, counters hoặc các cấu trúc key-value; **không mặc định thay MongoDB làm source of truth**.
- **OSS** lưu object/file lớn như ảnh/video; database giữ metadata, URL/key và trạng thái.
- **Table Store/Lindorm** phù hợp những NoSQL access patterns và dữ liệu quy mô khác, tùy yêu cầu.
- **ACK/ECS/Function Compute** là nơi chạy ứng dụng, không thay thế database.

~~~mermaid
flowchart TD
    CLIENT["Web / mobile"] --> API["Spring Boot API trên ACK / ECS"]
    API --> CACHE["Tair / cache cho hot reads"]
    API --> MDB["ApsaraDB for MongoDB - source of truth theo use case"]
    API --> OSS["OSS: ảnh và file lớn"]
    MDB --> AUDIT["Backup / monitoring / audit"]
~~~

### 2.1. Flexible schema không có nghĩa không có schema

Nếu mỗi document có kiểu dữ liệu khác nhau không kiểm soát, ứng dụng vẫn gặp lỗi khi đọc, lập index và migration. Nên dùng:
- JSON Schema validation theo khả năng MongoDB/version.
- Application DTO và compatibility policy.
- Indexes phù hợp read patterns.
- Khóa nghiệp vụ ổn định và idempotency.
- Schema version trong document khi cần.

Đừng dùng MongoDB chỉ để tránh thiết kế dữ liệu. Việc tổ chức documents, indexes và query predicates mới quyết định tốc độ truy cập và khả năng shard.

### 2.2. NoSQL không đồng nghĩa eventual consistency bắt buộc

MongoDB có cơ chế **read concern, write concern, read preference** và transaction để điều khiển tính nhất quán/độ bền. Một replica set có thể đọc từ primary với consistency phù hợp; đọc secondary có thể chậm hơn do replication lag. Trong sharded cluster, mỗi shard vẫn có replication và distributed transactions có điều kiện riêng.

## 3. Ba lựa chọn triển khai ApsaraDB for MongoDB

| Mô hình | Thành phần | Tính phù hợp | Điểm hạn chế |
| --- | --- | --- | --- |
| **Standalone** | Một node độc lập | Học tập, development, test không trọng yếu | Không có automatic failover kiểu replica set |
| **Replica set** | Một primary, secondaries, hidden node; có thể thêm read-only nodes theo SKU | Production cần HA, write volume trong khả năng một primary, tăng đọc | Writes vẫn chủ yếu vào một primary |
| **Sharded cluster** | Nhiều mongos, nhiều shard replica sets, ConfigServer replica set | Dataset và write throughput cần phân tán trên nhiều shards | Shard key/index/migration/transaction phức tạp hơn, footprint chi phí lớn hơn |

Theo trang **Product Overview** của Alibaba Cloud (cập nhật 2026), ApsaraDB replica set có primary, một số secondaries, hidden node và tùy chọn read-only; sharded cluster có ba loại thành phần **mongos, shard, ConfigServer**. Cấu hình node count, read-only node và topology thực tế phải lấy từ Console của edition đang mua.

### 3.1. Đừng chọn standalone cho production quan trọng

Standalone chỉ có một node phục vụ read/write. Nếu node lỗi, không có quorum election của replica set để tự bầu primary thay thế. Với ứng dụng cần SLA, ưu tiên đánh giá replica set hoặc sharding.

### 3.2. Replica set là lựa chọn khởi điểm hợp lý cho nhiều hệ thống

Nếu dữ liệu và write TPS vẫn nằm trong khả năng một primary, replica set thường **đơn giản hơn sharded cluster**, có HA/failover và có thể offload một phần read traffic sang secondary/read-only nodes.

### 3.3. Chỉ chọn sharded cluster khi có nhu cầu scale-out thực

Sharding hữu ích khi:
- Dataset/storage hoặc index working set vượt giới hạn hợp lý một replica set.
- Write throughput trên một primary trở thành bottleneck sau khi đã tối ưu.
- Cần phân tán traffic/dữ liệu theo nhiều shards.
- Query shapes có thể hướng truy vấn tới shard cụ thể hoặc phần nhỏ tập shards.
- Tổ chức đủ khả năng vận hành balancer, index/unique constraints, migrations và cost.

Sharding **không tự sửa** query thiếu index, schema sai hay hot document được cập nhật liên tục.

## 4. Replica set: primary, secondary, hidden và read-only

Mô hình logic:

~~~mermaid
flowchart TD
    APP["MongoDB driver dùng replica set URI"] --> P["Primary - nhận writes"]
    APP -. "Read preference cho phép" .-> S["Secondary - replicates oplog"]
    APP -. "Read-only use case" .-> R["Read-only node tùy cấu hình"]
    P -->|"Oplog replication"| S
    P -->|"Oplog replication"| H["Hidden node - standby"]
    P -->|"Replication theo cấu hình"| R
    S -. "Election khi primary lỗi" .-> P
~~~

### 4.1. Primary

- Có **một primary** tại một thời điểm khi replica set hoạt động bình thường.
- Xử lý writes; read mặc định thường hướng primary.
- Ghi các thao tác và trạng thái cần replication vào **oplog**.
- Có thể bị thay khi failover/election; **địa chỉ primary vật lý không cố định**.

### 4.2. Secondary

- Áp dụng oplog để đồng bộ dữ liệu.
- Có thể được bầu thành primary nếu đủ điều kiện và quorum.
- Có thể phục vụ reads theo **read preference**; dữ liệu có thể trễ.
- Cần đo replication lag và load nếu dùng read splitting.

### 4.3. Hidden node của **ApsaraDB managed replica set**

Tài liệu ApsaraDB 2026 nêu hidden node là standby:
- Nhận replication.
- **Tham gia election** theo cơ chế ApsaraDB.
- **Không được bầu thành primary** theo mô tả SKU.
- Có thể thay vai trò secondary/read-only bị lỗi theo cơ chế vận hành của dịch vụ.
- Không phải node nên đưa trực tiếp vào URI để phục vụ read traffic ứng dụng.

Cần phân biệt mô tả sản phẩm managed này với mọi biến thể **MongoDB self-managed hidden member** trên Internet. Đừng suy từ tài liệu upstream rồi sửa vai trò hidden node trên managed cluster.

### 4.4. Read-only node tùy chọn

Node read-only phục vụ mở rộng đọc, thường có endpoint riêng:
- Không được bầu primary.
- Không chịu writes trực tiếp từ ứng dụng như primary.
- Có replication lag cần theo dõi.
- Việc thêm read-only node có thể phát sinh phí riêng.
- Không nên dùng để đọc balance/stock ngay sau write nếu nghiệp vụ cần strict read-after-write mà chưa thiết kế consistency thích hợp.

### 4.5. Oplog

**Oplog** ghi những thay đổi phục vụ replication. Nếu secondary mất kết nối quá lâu và dữ liệu cần đồng bộ đã vượt phạm vi oplog còn giữ, nó có thể cần phục hồi đồng bộ tốn kém. Dung lượng/retention của oplog, backup/catch-up và thao tác chỉnh tham số phải theo tài liệu và khả năng quản trị của ApsaraDB.

## 5. Replica set election, majority và giới hạn HA

Giả sử một replica set có ba voting members. Majoritary election cần quorum:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Với **N=3** voting members:

\[
Q=2
\]

Điều này cho thấy tại sao mạng tách rời khiến một minority không thể tùy tiện bầu primary và tiếp tục ghi an toàn.

**Không lấy N=3 như số mặc định của tất cả replica set ApsaraDB.** Một SKU có secondary/hidden/read-only roles khác nhau và số voting members/election configuration phải xác minh theo instance thực tế.

### 5.1. Khi primary gặp lỗi

~~~mermaid
sequenceDiagram
    participant APP as Ứng dụng
    participant DRV as MongoDB driver
    participant OLD as Primary cũ
    participant SEC as Secondary được bầu
    APP->>DRV: insertOne/updateOne
    DRV->>OLD: Gửi write
    OLD--xDRV: Mất kết nối / stepdown
    SEC->>SEC: Election nếu đủ điều kiện
    DRV->>SEC: Server discovery / topology refresh
    DRV-->>APP: Retry write an toàn hoặc lỗi tạm thời
~~~

Driver có server discovery/topology monitoring, nhưng **automatic failover không bảo đảm zero errors**. ApsaraDB docs mô tả gián đoạn kết nối ngắn khi role switch; ứng dụng phải có timeout/reconnect/retry hợp lệ và bảo vệ operation không idempotent.

### 5.2. Majority write concern và rủi ro rollback

- **w:1:** primary acknowledged; một write mới chưa kịp replicate có thể bị rollback khi failover.
- **w:"majority":** yêu cầu phần lớn voting data-bearing members theo semantics MongoDB xác nhận; tăng durability nhưng có thêm chi phí RTT/IO.
- **journal** và writeConcern configuration cần đúng phiên bản/engine. Không tự kết luận w:majority đảm bảo mọi kiểu thảm họa hoặc thay thế backup.

Một write concern timeout **không khẳng định write không xảy ra**: nó có thể đã được áp dụng nhưng chưa đạt acknowledgement. Ứng dụng nên dùng unique business key và kiểm tra trạng thái khi retry.

### 5.3. Multi-zone deployment

Triển khai replicas across availability zones giảm rủi ro một máy/zone lỗi. Nhưng nếu **hai voting nodes cùng một zone**, mất zone đó có thể làm thiếu quorum hoặc gây tình huống phục hồi không như kỳ vọng. Do đó:
- Kiểm tra bố trí nodes trong region/AZ thật.
- Chọn topology multi-zone phù hợp availability mục tiêu.
- Đo failover theo vị trí primary và vùng lỗi.
- Kiểm tra read/write concern ở cả chế độ bình thường và khi hỏng zone.
- Có backup/DR khác region nếu yêu cầu.

**Replication không thay backup.** DELETE nhầm, lỗi code hoặc phá hoại logic có thể được replicate tới mọi members.

## 6. Read preference: đọc từ node nào?

MongoDB driver thường hỗ trợ các chế độ:

| readPreference | Hành vi khái quát | Dùng khi |
| --- | --- | --- |
| **primary** | Chỉ đọc primary | Cần dữ liệu gần nhất, mặc định an toàn cho nghiệp vụ giao dịch |
| **primaryPreferred** | Ưu tiên primary, fallback secondary khi cần | Chấp nhận trade-off stale khi failover |
| **secondary** | Chỉ đọc secondary được phép | Report/read-only, chấp nhận lag |
| **secondaryPreferred** | Ưu tiên secondary, fallback primary | Offload đọc nhưng có thể quay lại primary |
| **nearest** | Chọn node thích hợp theo độ trễ mạng | Cần hiểu consistency và topology |

ApsaraDB cũng có thể có **readPreferenceTags**, ví dụ hướng đọc tới read-only nodes hoặc secondaries theo SKU và storage mode. Tên role tags/semantics phải lấy từ docs của loại instance, không tự đoán nhãn.

### 6.1. Read preference không phải read concern

- **readPreference:** node/replica nào được ưu tiên đọc.
- **readConcern:** mức bảo đảm consistency/isolation cho dữ liệu được đọc.
- **writeConcern:** điều kiện acknowledgement của writes.

Ví dụ, đọc từ secondary với read concern majority **không đồng nghĩa luôn đọc được write mới nhất**: secondary vẫn có replication lag. Với API cập nhật trạng thái rồi đọc lại ngay, có thể cần primary read và causal consistency/session phù hợp.

### 6.2. Trade-off read splitting

Một ứng dụng có:
- 70% GET product metadata.
- 20% GET order status ngay sau update.
- 10% writes.

Có thể để product/catalog reads chấp nhận stale đi read-only nodes, nhưng trạng thái đơn hàng cần read-your-own-writes. Không nên đặt readPreference secondaryPreferred cho **mọi** collection/operation mà chưa phân loại nghiệp vụ.

### 6.3. Mẫu URI replica set đúng cách

~~~text
mongodb://<user>:<password>@node-a.example.internal:3717,node-b.example.internal:3717,node-c.example.internal:3717/shop?replicaSet=<real-replset-name>&authSource=admin&readPreference=primary&w=majority
~~~

Đây chỉ là **mẫu cú pháp**; địa chỉ host, port 3717, replicaSet ID, database, TLS và authSource phải dùng thông tin chính xác **Database Connections** của ApsaraDB Console. Trong production, **đừng gắn cố định một endpoint primary**. ApsaraDB khuyến nghị **ConnectionStringURI** để driver phát hiện role sau failover.

Không đưa username/password thật trong URI đã commit vào source code hoặc gửi ra logs.

## 7. Read concern và write concern: ví dụ kiểm soát consistency

### 7.1. Ba trường hợp

| Nhu cầu | Lựa chọn thường cân nhắc | Cảnh báo |
| --- | --- | --- |
| Catalog cache-like đọc nhanh | secondaryPreferred + mức read concern phù hợp | Có thể stale sau cập nhật |
| Order state quan trọng | primary + majority hoặc transaction/session semantics | Cần thử under failover và timeout |
| Financial transaction | Transaction + majority writeConcern + schema invariant/idempotency | MongoDB không thay toàn bộ domain correctness |

Một số mức read concern thường thấy:
- **local**: dữ liệu node local, có thể bao gồm write chưa được majority committed.
- **majority**: trả dữ liệu đã đạt majority commit theo semantics MongoDB.
- **snapshot**: nhất quán theo snapshot, đặc biệt trong transactions.
- **linearizable**: có thể có điều kiện/hạn chế và chi phí cao, phù hợp trường hợp yêu cầu mạnh.
- **available**: có semantics đặc biệt trong sharded reads; không dùng mặc định cho nghiệp vụ cần tính nhất quán cao.

Cụ thể chức năng/giới hạn thay đổi theo version; xem tài liệu ApsaraDB “Transactions and Read/Write Concern”.

### 7.2. Ví dụ mongosh single-document write

~~~javascript
// DEMO trên database sandbox, không chạy vào production.
use shop_lab

db.products.updateOne(
  { _id: "sku-1001" },
  { $set: { name: "Áo khoác", updatedAt: new Date() } },
  { upsert: true, writeConcern: { w: "majority", wtimeout: 5000 } }
);

db.products.findOne({ _id: "sku-1001" });
~~~

Lưu ý: tùy bản mongosh/MongoDB driver, **cú pháp per-command writeConcern cho updateOne** và API options được hỗ trợ theo version; ví dụ mô tả ý đồ majority acknowledgement. Khi dùng chính sách toàn ứng dụng, cấu hình ở **MongoClient/database/collection withWriteConcern** có thể dễ quản lý hơn.

### 7.3. Một document atomic, nhiều documents cần transaction

MongoDB bảo đảm thao tác cập nhật một document là atomic; nhưng đổi hai documents ở hai collections không mặc nhiên all-or-nothing. Nếu nghiệp vụ cần cả hai thành công, dùng transaction được version/cluster hỗ trợ hoặc thiết kế idempotency/outbox/saga khi có external side effects.

## 8. Khi nào replica set bắt đầu không đủ?

Dấu hiệu **có dữ liệu đo**:
- Primary CPU/IO gần bão hòa khi write TPS tăng, đã tối ưu indexes/doc size.
- Dataset + indexes/working set không còn phù hợp node/scale-up budget.
- Oplog replication lag và disk IOPS tăng trong peak.
- Thêm secondary/read-only chỉ giảm đọc nhưng write bottleneck vẫn nằm ở primary.
- Một collection rất lớn cần phân tán storage và write throughput giữa nhiều nodes.
- Scale-up tới instance specification lớn không còn kinh tế/available.

Không chuyển chỉ vì “dữ liệu 500 GB” mà chưa xem query/index/working set; một replica set được cấp đủ resources có thể xử lý hàng TB tùy workload/SKU, trong khi sharding sai shard key có thể tệ hơn.

### 8.1. Giải pháp trước khi sharding

1. Xác định top slow queries, index misses, collection scans và projection thừa.
2. Giảm kích thước documents, bớt nested arrays tăng vô hạn.
3. Thiết kế index có chọn lọc; cân nhắc covered queries.
4. Tránh update hot document một lần cho mỗi sự kiện.
5. Bật cache tại tầng ứng dụng/Tair cho những reads phù hợp.
6. Thêm read-only nodes/read splitting nếu read-heavy.
7. Điều chỉnh connection pool, backpressure, batch writes.
8. Scale-up primary spec/storage nếu là lựa chọn khả thi.
9. Tách historical/archive/analytics không cần nằm trên hot replica set.
10. Mô phỏng một peak với cùng consistency yêu cầu.

**Sharding nên là kết luận từ workload assessment, không phải phản xạ đầu tiên.**

## 9. Sharded cluster: mongos, shards và ConfigServer

~~~mermaid
flowchart TD
    API["Ứng dụng Spring Boot trên ACK/ECS"] --> M1["mongos A - router"]
    API --> M2["mongos B - router"]
    M1 --> CS["ConfigServer replica set - metadata"]
    M2 --> CS
    M1 --> SH1["Shard 1 - replica set (primary/secondary/hidden)"]
    M1 --> SH2["Shard 2 - replica set"]
    M1 --> SH3["Shard 3 - replica set"]
    M2 --> SH1
    M2 --> SH2
    M2 --> SH3
~~~

### 9.1. mongos

- Là **query router**, không phải nơi lưu user documents như shard data nodes.
- Nhận client requests, phân tích shard key/query và route đến shards liên quan.
- Có thể gom kết quả từ nhiều shards đối với scatter-gather.
- Có thể scale mongos khi router throughput/connection count cao.
- **Một mongos node tự nó không có replica-set election**: muốn HA cần nhiều mongos endpoints và connection URI/SRV tương ứng.

ApsaraDB docs nhấn mạnh nếu mongos đơn lẻ lỗi, những client trỏ duy nhất mongos đó có thể ngừng phục vụ cho tới khi node trở lại. Production nên dùng **multi-mongos ConnectionStringURI/SRV** khi được hỗ trợ.

### 9.2. Shards

Mỗi shard lưu **một phần** user data, thường triển khai thành một **replica set** với HA. Khi thêm shard:
- Tổng resources/storage và write capacity tiềm năng tăng.
- Dữ liệu của **collections đã được sharding** có thể được phân phối lại.
- Unsharded collection không tự được chia chỉ vì có thêm shard.
- Balancer/resharding data movement có thể tốn network và I/O đáng kể.

### 9.3. ConfigServer replica set (CSRS)

- Lưu **metadata phân phối shards/chunks/collections**.
- Giúp mongos biết shard nào giữ key range nào.
- Trong ApsaraDB sharded cluster docs, ConfigServer được triển khai **ba node dạng replica set**.
- Là thành phần critical control plane; không dùng làm application database.
- Không đưa ứng dụng trực tiếp vào ConfigServer để đọc/ghi collection nghiệp vụ.

### 9.4. Footprint và giới hạn

Tài liệu ApsaraDB tháng 9/2026 nêu **mongos và shard nodes có giới hạn mặc định tối đa theo instance**, nhưng số được phép thực tế phụ thuộc version, edition/SKU, region và quota. Không lấy giới hạn tối đa từ docs như một sizing recommendation hoặc một guarantee mua được tại mọi region.

Cấu hình sharded cluster cần ngân sách cho **mongos + từng shard replica set + ConfigServer**, và có thể thêm read-only nodes tính phí riêng; không so giá “hai shards” bằng đúng hai máy đơn lẻ.

## 10. Sharding không tự xảy ra ở mọi collection

Một ngộ nhận phổ biến:

> “Mua sharded cluster có ba shards thì mọi collection tự phân bố đều trên ba shards.”

**Sai.** Theo tài liệu Alibaba Cloud, nếu chưa cấu hình sharding cho collection, dữ liệu có thể ở **một shard** trong khi shards khác còn nhàn rỗi. Phải:
1. Xác định collection phù hợp.
2. Chọn shard key và index.
3. Shard collection đúng phiên bản.
4. Để balancer/chunk migration phân phối dữ liệu.
5. Đo distribution thực tế thay vì chỉ xem tổng instance storage.

### 10.1. Chunks và chunk migration

**Chunk** là nhóm tài liệu theo khoảng shard key, dùng làm đơn vị quản lý phân phối/migration theo phiên bản MongoDB. Mongos dùng metadata để định tuyến. Balancer có thể chuyển chunks hoặc ranges giữa shards để giảm skew.

**Không tự giả định** balancer luôn phân phối chính xác 50/50 số documents: số lượng bytes, document sizes, jumbo chunks, zones và chính sách balancing ảnh hưởng kết quả.

### 10.2. Balancer có chi phí

Khi bật sharding trên collection có dữ liệu:
- Build/index scan có thể tốn I/O.
- Initial distribution/chunk migrations tăng network và disk load.
- Tăng write latency khi cluster còn đang điều chỉnh placement.
- Có thể cần chạy vào **off-peak window** theo hướng dẫn Alibaba Cloud.
- Có thể có migration lag và yêu cầu headroom ở shard đích.

Không tắt balancer mãi mãi để tránh I/O; cần lịch balancer window hoặc hoạt động chủ đích và theo dõi skew.

## 11. Shard key: quyết định khó thay đổi nhất

**Shard key** quyết định tài liệu đi vào shard nào. Một key tốt phải phù hợp cả **phân phối dữ liệu** lẫn **truy vấn nghiệp vụ**.

Các tiêu chí:
- **Cardinality cao:** nhiều giá trị khác nhau.
- **Frequency/skew thấp:** không có một key value khổng lồ hoặc một tenant chiếm phần lớn traffic.
- **Phân phối writes:** tránh hotspot do key đơn điệu tăng.
- **Query targeting:** predicates thường chứa shard key hoặc shard key prefix khi phù hợp.
- **Uniqueness:** đáp ứng các ràng buộc unique index trong sharded collections.
- **Tính ổn định:** tránh thường xuyên đổi key hoặc tổ chức phụ thuộc không hỗ trợ.
- **Khả năng tăng trưởng:** shards mới có thể nhận chunks mới hoặc migration an toàn.
- **Rủi ro security/tenant isolation:** key có thể liên quan business identity.

### 11.1. Ví dụ shard key tốt và kém

| Shard key | Vấn đề tiềm tàng |
| --- | --- |
| **status** có 3 giá trị | Cardinality thấp, rất lệch |
| **createdAt** range tăng dần | Phần cuối nhận hầu hết writes, hot shard |
| **tenantId** khi có một tenant chiếm 80% traffic | Hot tenant không được chia ra |
| **random orderId hashed** | Phân phối reads/writes tốt theo orderId, nhưng query theo tenantId có thể scatter |
| **tenantId + orderId** compound | Hữu ích khi query có tenant context, nhưng cần đánh giá placement/hashed/range |
| **email** | Cardinality cao nhưng update/PII/unique và access pattern cần cân nhắc |

### 11.2. Không chỉ nhìn số documents

Nếu 100 shards có số documents tương đương nhưng một hot shard nhận 70% writes, hệ thống vẫn chậm. Nên đo:
- Documents/bytes per shard.
- Inserts/updates/deletes per shard.
- Query p95/p99 theo shard, mongos và application route.
- Hot document/key frequency.
- Chunk/range size skew.
- Balancer migration rate.
- Index storage and I/O distribution.

## 12. Range, hashed và compound sharding

| Thuộc tính | Range sharding | Hashed sharding | Compound sharding |
| --- | --- | --- | --- |
| Cách chia | Theo khoảng giá trị key | Hash key rồi chia không gian hash | Kết hợp nhiều trường và thứ tự |
| Point lookup theo key | Có thể target | Có thể target | Phụ thuộc đủ prefix/equality |
| Range query theo key | Thuận lợi nếu key và index phù hợp | Range nguyên giá trị có thể scatter | Phụ thuộc thứ tự thành phần |
| Key đơn điệu tăng | Dễ hot cuối range | Giúp dàn writes nếu cardinality cao | Cần thiết kế prefix/suffix |
| Global uniqueness | Có ràng buộc unique/shard key | Hashed unique index có giới hạn | Cần kiểm tra MongoDB version |
| Đổi key về sau | Phải đánh giá resharding | Có thể tốn toàn bộ data move | Càng nhiều ràng buộc/schema |

### 12.1. Range theo thời gian

~~~javascript
// Minh họa cho collection event log có truy vấn theo time-window.
// Không tự chạy lên collection đang nhận production traffic.
sh.shardCollection("lab.events", { createdAt: 1 });
~~~

Với createdAt tăng liên tục, inserts có thể dồn vào chunk/shard đang giữ khoảng timestamp mới nhất. Range sharding chỉ hợp lý khi workload cần range query và có cơ chế phân phối/zone/chunk phù hợp.

### 12.2. Hashed theo orderId

~~~javascript
// Ví dụ mongosh chạy qua mongos trên sharded cluster sandbox.
// Chỉ chạy sau khi đã provision database, index và quyền hợp lệ.
sh.shardCollection("lab.orders", { orderId: "hashed" });
~~~

Hashed sharding có thể phân phối writes khi orderId có cardinality cao. Nhưng query **find({tenantId: ...})** thiếu orderId có thể scatter tới nhiều shards; việc chỉ hash orderId không giải quyết yêu cầu tìm toàn bộ đơn của một merchant.

### 12.3. Compound key

Ví dụ có thể đánh giá **{ tenantId: 1, orderId: "hashed" }** trên các version cho phép compound hashed shard key. Thứ tự thành phần rất quan trọng:
- Query theo tenantId có thể giới hạn subset key ranges nhưng không nhất thiết về **một** shard.
- Query theo cả tenantId/orderId thường dễ targeted hơn.
- Nếu tenantId có một hot tenant, phần hashed suffix có thể giúp chia data trong tenant đó khi version/placement hỗ trợ.
- Global uniqueness, unique indexes và resharding cần kiểm tra thiết kế.

Không khuyên đổi shard key để chữa một query chậm trước khi đo index/plan, bởi resharding có thể yêu cầu storage headroom và nhiều giờ data migration.

### 12.4. Shard key còn thay được không?

Theo tài liệu Alibaba Cloud:
- Trước MongoDB 4.4 có hạn chế lớn về thay shard key.
- Từ MongoDB 4.4 có cơ chế **refineCollectionShardKey** (thêm suffix).
- Từ MongoDB 5.0 có **reshardCollection** để thay key theo điều kiện tương thích.

**Có tính năng không đồng nghĩa luôn được bật trên mọi ApsaraDB managed SKU.** Cần kiểm tra version, storage, cluster state, permissions, thời gian bảo trì và khả năng rollback. Thiết kế shard key đúng ngay từ đầu vẫn giảm rủi ro.

## 13. Targeted query và scatter-gather

Một sharded cluster có thể xử lý nhiều request song song, nhưng **mongos phải biết shard nào chứa dữ liệu**. Nếu query có shard key đầy đủ, mongos thường route tới một shard hoặc nhóm nhỏ shards. Nếu query thiếu shard key, mongos có thể phải gửi request tới **toàn bộ shards** rồi hợp nhất kết quả.

Giả sử collection **orders** được phân vùng bằng shard key **{ orderId: "hashed" }**:

~~~javascript
// Các truy vấn minh họa; không cần quyền quản trị cluster.
db.orders.findOne({ orderId: "ORD-1001" });

// Thiếu orderId -> có thể scatter tới tất cả shards.
db.orders.find({ tenantId: "shop-A" }).limit(20);

// Aggregation toàn collection có thể chạy phân tán.
db.orders.aggregate([
  { $match: { status: "PAID" } },
  { $group: { _id: "$currency", total: { $sum: "$amountMinor" } } }
]);
~~~

Index **tenantId** trên mỗi shard có thể làm tìm kiếm cục bộ nhanh hơn, nhưng **không tự làm mongos biết một tenant nằm tại shard nào**. Đây là hai câu hỏi khác nhau: *query có dùng index không* và *query được gửi đến bao nhiêu shards*.

### 13.1. Lượng fan-out

Một mô hình minh họa: có 8 shards và mỗi request targeted có một nhóm công việc chính tại 1 shard, trong khi scatter có thể phát sinh request tới 8 shards:

\[
FanOut_{\text{targeted}}\approx1,\qquad FanOut_{\text{scatter}}\approx8
\]

Điều đó không khẳng định scatter có latency lớn gấp tám vì execution có thể song song, nhưng CPU/RPC/index scan tổng có thể tăng đáng kể.

### 13.2. Đo bằng explain

~~~javascript
// Trên collection sandbox đã shard, có quyền xem execution plan.
db.orders.find({ orderId: "ORD-1001" }).explain("executionStats");
db.orders.find({ tenantId: "shop-A" }).explain("executionStats");
~~~

So sánh winning plan, shards involved, documents examined, keys examined, execution time. Output trên **mongos** khác output trên một **mongod replica set** và phụ thuộc phiên bản MongoDB.

### 13.3. Bảng workload định hướng lựa chọn shard key

| Truy vấn | Tần suất giả định | Muốn đạt gì? |
| --- | ---: | --- |
| GET orderId cụ thể | Rất cao | Targeted lookup |
| UPDATE orderId cụ thể | Cao | Targeted write với idempotency |
| GET tất cả đơn một shop | Cao | Tenant-scoped query; cân nhắc compound key/read model |
| Report toàn hệ thống | Thấp hơn, nhưng nặng | Cân nhắc phân tích riêng, không gây nghẽn OLTP |
| GET theo email | Trung bình | Secondary index và trade-off scatter |
| UPDATE counter hot | Rất cao | Redesign document; thêm shards không đủ |

## 14. Unique index, _id và idempotency trên sharded collections

### 14.1. Vì sao uniqueness phức tạp hơn?

Trong một replica set, một unique index được primary quản lý trên toàn collection. Trong sharded cluster, documents nằm trên nhiều shards. **MongoDB có quy tắc chặt chẽ để đảm bảo unique index trên dữ liệu phân tán**:

- Unique index trên sharded collection thường yêu cầu **shard key làm prefix của unique index**, tùy dạng key/index và phiên bản.
- **Hashed indexes không phải unique hashed indexes**; không chọn hashed key rồi giả định nó bảo đảm global business uniqueness.
- Nếu **_id không phải shard key**, phải xem quy tắc về tính duy nhất của _id toàn cluster; không tự suy từ replica set.
- Shard key, unique index và migration cần thiết kế cùng nhau.

### 14.2. Ví dụ uniqueness theo tenant

Giả sử mỗi shop có orderNo riêng:

~~~json
{
  "tenantId": "shop-A",
  "orderNo": "SO-0009",
  "customerId": "customer-17",
  "status": "CREATED"
}
~~~

Nghiệp vụ yêu cầu **(tenantId, orderNo)** là duy nhất, nhưng **orderNo** có thể trùng ở hai shops khác nhau. Muốn DB enforce constraint trên sharded cluster, cần chọn shard key/index hỗ trợ chính xác quy tắc đó. Nếu shard theo hashed **orderId**, unique index trên **(tenantId, orderNo)** có thể không được chấp nhận theo phạm vi mong muốn.

### 14.3. Đừng kiểm tra trước rồi insert như khóa chống trùng

~~~text
Worker A: findOne(orderNo) -> not found
Worker B: findOne(orderNo) -> not found
Worker A: insert(order)
Worker B: insert(order)
~~~

Hai kết quả not-found không tạo ràng buộc duy nhất. Cần DB unique constraint phù hợp hoặc một cơ chế idempotency có transaction/authority nhất quán.

## 15. Atomicity và distributed transactions

MongoDB bảo đảm một thao tác cập nhật **một document** là atomic. Khi nghiệp vụ cần đổi nhiều documents/collections theo một đơn vị ACID, dùng **multi-document transactions** trên version hỗ trợ.

| Trường hợp | Replica set | Sharded cluster |
| --- | --- | --- |
| Atomic update một document | Có | Có |
| Transaction nhiều documents | Hỗ trợ trên các version tương ứng | Hỗ trợ theo version và điều kiện |
| Transaction đi qua nhiều shards | Không áp dụng | Có distributed coordination, overhead |
| Failover giữa transaction | Có thể abort/retry | Có thể abort/retry trên nhiều shards |
| Gọi API thanh toán ngoài DB | Không thuộc DB transaction | Cũng không thuộc DB transaction |

### 15.1. Thiết kế document để hạn chế distributed transactions

Giỏ hàng nhỏ có thể nằm trong một document:

~~~javascript
{
  _id: "cart-1001",
  customerId: "customer-17",
  items: [
    { skuId: "sku-11", qty: 2 },
    { skuId: "sku-24", qty: 1 }
  ],
  updatedAt: ISODate("2026-11-29T00:00:00Z")
}
~~~

Một update một document có thể đơn giản hơn cập nhật nhiều collections. Tuy nhiên **đừng để mảng tăng vô hạn** hoặc trộn toàn bộ history vào một document: MongoDB có giới hạn BSON size, vấn đề hot document và write amplification.

### 15.2. Ví dụ transaction mongosh

~~~javascript
// Chỉ dùng trên instance sandbox hỗ trợ transactions.
// Các collections phải tồn tại và account có quyền.
const session = db.getMongo().startSession({ readPreference: { mode: "primary" } });
const lab = session.getDatabase("lab");

try {
  session.startTransaction({
    readConcern: { level: "snapshot" },
    writeConcern: { w: "majority" }
  });
  lab.orders.insertOne({ _id: "order-demo-1", status: "CREATED" });
  lab.order_events.insertOne({ _id: "event-demo-1", orderId: "order-demo-1" });
  session.commitTransaction();
} catch (error) {
  try { session.abortTransaction(); } catch (_) {}
  throw error;
} finally {
  session.endSession();
}
~~~

Đây là **ví dụ cơ chế**, không phải production retry loop. Với Java/Node.js/Python, ưu tiên API transaction callback/withTransaction được driver hỗ trợ; xử lý **TransientTransactionError**, **UnknownTransactionCommitResult**, timeout và retry idempotent. Một commit timeout không khẳng định commit thất bại.

### 15.3. Tránh các transaction quá dài

Transaction đi qua nhiều shards có thể phát sinh lock waits, overhead hai pha, cache pressure và RPC. Không giữ transaction mở trong lúc chờ API thanh toán hoặc streaming dữ liệu lớn. Nếu nghiệp vụ gồm database + OSS + payment gateway, cần **outbox/saga/compensating actions**, không thể dựa vào một MongoDB transaction để hoàn tác mọi side effect.

## 16. Kết nối sharded cluster: ứng dụng dùng mongos URI

Ứng dụng bình thường phải dùng **mongos endpoints**, không kết nối trực tiếp một shard data node hoặc ConfigServer. Mongos thực hiện routing và che metadata phân phối dữ liệu.

### 16.1. Multi-mongos ConnectionStringURI

~~~text
mongodb://<app-user>:<password-from-secret>@mongos-a.example.internal:3717,mongos-b.example.internal:3717/lab?authSource=admin&readPreference=primary&w=majority
~~~

Đây chỉ là **mẫu cú pháp**; hostname, port, authentication database và TLS flags phải lấy từ Console → Database Connections. Kết nối **một mongos** có thể tạo single point of failure ở tầng router dù shards khỏe.

### 16.2. ConnectionStringURI SRV

ApsaraDB sharded cluster có thể cung cấp **mongodb+srv://** để driver khám phá mongos qua DNS SRV. Các lưu ý:
- Có thể phải **Apply for Private SRV Endpoint** trước khi Console cấp địa chỉ.
- Hỗ trợ SRV có điều kiện theo storage type và MongoDB driver version.
- DNS TXT có thể cung cấp authSource hoặc options.
- Trong tài liệu Alibaba Cloud tháng 7/2026, **private SRV trong VPC** có giới hạn số mongos liên kết cho load-balancing; kiểm tra khi có nhiều routers.
- Không được tự giả định địa chỉ SRV public/private có cùng mạng và chứng chỉ.
- Kiểm tra kết nối từ **ECS/ACK node/pod path** thực, không chỉ laptop.

### 16.3. Mongos không phải HTTP API

MongoDB dùng wire protocol trên TCP, có thể bọc TLS. **curl HTTPS vào endpoint** không chứng minh đọc/ghi MongoDB được. Hãy dùng mongosh/driver, DNS/TCP diagnostics và các metrics được phép.

### 16.4. VPC và chính sách mạng

1. Xác định region, VPC/vSwitch ứng dụng và database.
2. Dùng **private database endpoint** khi phù hợp.
3. Cấu hình allowlist/IP whitelist và Security Group đúng nguồn.
4. Kiểm tra route, DNS, NACL và port thật; không mở 0.0.0.0/0 cho MongoDB production.
5. Bật TLS/CA validation khi được hỗ trợ.
6. Tách quyền RAM thao tác tài nguyên ApsaraDB khỏi **MongoDB database user** có quyền query.
7. Phân phối URI và password qua Secret Manager/Kubernetes Secret; không commit vào Git.
8. Bật audit và theo dõi authentication failures/unauthorized attempts.

**Có đường VPC không tự cấp quyền đọc database. Có database credential không tự mở route.**

## 17. Spring Boot và MongoDB Java Driver

Ứng dụng Spring Boot thường dùng **Spring Data MongoDB**, MongoClient và repository/aggregation.

### 17.1. Cấp connection URI mà không ghi plaintext

Ví dụ một fragment trong Deployment Kubernetes, dùng Spring Boot 3.x:

~~~yaml
env:
  - name: SPRING_DATA_MONGODB_URI
    valueFrom:
      secretKeyRef:
        name: mongodb-connection
        key: uri
~~~

Secret phải tồn tại trong **cùng Kubernetes namespace** và do quy trình bảo mật tạo. URI nên chứa ConnectionStringURI chính thức hoặc SRV endpoint, credentials, TLS và timeouts theo cấu hình được kiểm chứng. Không log URI nguyên vẹn vì có thể chứa password.

### 17.2. Repository mẫu

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.repository.MongoRepository;
import java.util.Optional;

@Document(collection = "orders")
class OrderDocument {
    @Id
    public String id;
    public String tenantId;
    public String orderId;
    public String status;
}

interface OrderRepository extends MongoRepository<OrderDocument, String> {
    Optional<OrderDocument> findByTenantIdAndOrderId(String tenantId, String orderId);
}
~~~

Repository method **không tự chọn shard key**; shard targeting phụ thuộc field được filter có khớp shard key trong DB hay không.

### 17.3. Transaction manager khi cần

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.MongoDatabaseFactory;
import org.springframework.data.mongodb.MongoTransactionManager;

@Configuration
class MongoTxConfiguration {
    @Bean
    MongoTransactionManager mongoTransactionManager(MongoDatabaseFactory factory) {
        return new MongoTransactionManager(factory);
    }
}
~~~

Với configuration đầy đủ, các service có thể dùng **@Transactional** theo Spring Data version. Không dùng transaction cho mọi point lookup không cần thiết. Cần xử lý transaction retry và không giữ transaction khi chờ outbound HTTP.

### 17.4. MongoClient và pool sizing

**MongoClient nên là một đối tượng quản lý kết nối được tái sử dụng** qua vòng đời ứng dụng, không tạo mới cho mỗi HTTP request. MongoDB driver có pooling, server discovery, monitoring và retry logic.

Nếu 25 Pods, pool cho mỗi MongoClient có maximum 40 connections **cho mỗi server phù hợp**, số kết nối tổng thực tế phụ thuộc topology, read preference, number of mongos và những background monitoring connections. Không suy tổng kết nối DB chỉ là 25×40 trong mọi cluster.

Theo dõi pool checkout wait, connection creation, mongos CPU, shard connections và error rate; tránh cấu hình pool khổng lồ che một query/index bottleneck.

## 18. Data modeling theo access pattern

### 18.1. Product catalog nhiều thuộc tính

~~~json
{
  "_id": "sku-9001",
  "categoryId": "coat",
  "attributes": { "color": "blue", "size": "M", "waterproof": true },
  "priceMinor": 329000,
  "currency": "VND",
  "imageKey": "products/sku-9001/main.webp"
}
~~~

MongoDB phù hợp khi document có thuộc tính linh hoạt. File ảnh thực nên ở **OSS**. Những API tìm kiếm cần xây index theo filter/sort và đánh giá full-text/search capabilities riêng, không chỉ chọn shard key.

### 18.2. Event log theo thời gian

Nếu event.createdAt luôn tăng, range sharding trên timestamp dễ nóng ở vùng mới nhất. Hashed key có thể dàn writes nhưng query “24 giờ gần nhất” có thể scatter. Cân nhắc retention/TTL, archival OSS và hệ thống analytics chuyên dụng.

### 18.3. SaaS theo merchant/tenant

Một shard key **merchantId** có thể bị skew nếu một merchant tạo phần lớn traffic. Cần cân nhắc compound key, sự phân phối trong tenant, rate limiting hoặc cô lập tenant lớn. **Shard key không phải authorization**; API vẫn phải xác thực và lọc tenantId để tránh lộ dữ liệu xuyên khách hàng.

## 19. Mở rộng đúng thành phần đang nghẽn

| Triệu chứng | Kiểm tra | Hành động tiềm năng |
| --- | --- | --- |
| Replica set primary write CPU cao | Query indexes, doc size, disk, writeConcern | Optimize rồi scale-up hoặc xem sharding |
| Replica set đọc quá tải | Read lag, read preference, read-only node | Read splitting có consistency policy |
| Mongos CPU/connections cao | Router throughput, driver pools | Thêm/distribute mongos |
| Một shard nóng | Shard key/skew/hot document | Redesign key/query/reshard khi hỗ trợ |
| Tất cả shards nóng | Workload, total TPS, index overhead | Add shards và rebalance |
| ConfigServer áp lực | Metadata activity, CS storage/CPU | Thay CS specs nếu managed SKU cho phép |
| Disk tăng | Documents, indexes, oplog, fragmentation | Nâng disk, archive, TTL |
| Query nhiều shards | Explain/targeting | Đổi access pattern/index/shard key |
| Balancer quá tải giờ cao điểm | Chunk migrations, write latency | Active window/off-peak |
| Mongos lỗi đơn lẻ | Ứng dụng chỉ kết nối một router | Multi-mongos URI/SRV |

Thêm mongos không làm tăng write capacity ở shards; thêm shards không chữa được hot document hoặc câu query thiếu index.

## 20. Ma trận chọn replica set hay sharding

| Tiêu chí | Replica set | Sharded cluster |
| --- | --- | --- |
| HA production | Có với election và topology phù hợp | Có tại mỗi shard/CS và multi-mongos khi cấu hình đúng |
| Write scalability | Primary đơn, chủ yếu scale-up | Scale-out theo shard key |
| Read scaling | Secondaries/read-only | Có thể từ nhiều shard primaries và read-only tùy SKU |
| Storage scale-out | Giới hạn instance/scale-up | Dữ liệu sharded phân phối trên nhiều shards |
| Consistency | Read/write concern, transactions | Tương tự, thêm distributed transaction semantics |
| Query logic | Đơn giản hơn | Targeted vs scatter, cross-shard joins/aggs |
| Index uniqueness | Dễ quản lý hơn | Ràng buộc theo shard key/index |
| Network/operations | Ít thành phần hơn | mongos, CSRS, balancer, shards |
| Cost tối thiểu | Thường thấp hơn | Nhiều thành phần và replicas |
| Tình huống | Dữ liệu/tải vừa, read-heavy | Dataset/write throughput lớn và key phân phối tốt |

### 20.1. Quy trình ra quyết định

~~~mermaid
flowchart TD
    A["Ứng dụng cần MongoDB managed"] --> B{"Có yêu cầu HA production?"}
    B -->|Không| C["Standalone chỉ cho sandbox khi phù hợp"]
    B -->|Có| D["Đo QPS/TPS, size/index, p99 và skew"]
    D --> E{"Một primary còn đáp ứng sau tối ưu/scale-up?"}
    E -->|Có| F["Replica set"]
    F --> G{"Read bottleneck?"}
    G -->|Có| H["Read-only nodes / read splitting"]
    G -->|Không| I["Giữ replica set và monitor"]
    E -->|Không| J{"Có shard key tốt và migration plan?"}
    J -->|Không| K["Thiết kế lại access pattern và key"]
    J -->|Có| L["Sharded cluster sandbox benchmark"]
    L --> M{"SLO, balance, cost, consistency đạt?"}
    M -->|Có| N["Rollout sharding có kiểm soát"]
    M -->|Không| K
~~~

## 21. Chuyển từ replica set sang sharded cluster

Không mặc định có một nút **Convert** giữ nguyên mọi constraints và rollback tức thì. Có thể dùng **Data Transmission Service (DTS)** hoặc luồng migration/synchronization được hỗ trợ theo version và topology.

~~~mermaid
flowchart TD
    SRC["Replica set nguồn"] --> ASSESS["Assess indexes, schema, shard key và oplog window"]
    ASSESS --> DEST["Provision sharded target với mongos/VPC"]
    DEST --> PREP["Tạo collection/index, shard key và data distribution"]
    PREP --> FULL["DTS full copy"]
    FULL --> CDC["Incremental data sync"]
    CDC --> VERIFY["Counts, sample hashes, transaction invariants, p95"]
    VERIFY --> GATE{"Cutover gate đạt?"}
    GATE -->|Không| FIX["Sửa và tiếp tục sync"]
    GATE -->|Có| QUIESCE["Kiểm soát source writes và sync lag"]
    QUIESCE --> SWITCH["Cập nhật app URI sang mongos HA"]
    SWITCH --> OBS["Observe, rollback/reconcile khi cần"]
~~~

### 21.1. Những điều cần đánh giá trước migration

- MongoDB engine versions source/target và driver compatibility.
- Shard key và index constraints cho từng collection.
- Unique indexes, _id và business idempotency.
- Source oplog window có đủ cho full+CDC không?
- Network access, VPC/region và permissions cho DTS.
- Collections đặc biệt như capped/time-series có được hỗ trợ không?
- Change streams, transactions, schema validators, indexes, TTL.
- Dữ liệu chứa field names/ký tự/encoding đặc biệt.
- DTS có giữ transaction boundaries không? Một số chế độ migration có thể chuyển transaction thành từng statements.
- Quota/chi phí khi chạy song song source+target.

### 21.2. Cutover và rollback

1. Full copy baseline và incremental sync.
2. Theo dõi CDC lag và data validation liên tục.
3. Tạm dừng hoặc kiểm soát writes trong cửa sổ cutover.
4. Chờ lag giảm theo mục tiêu và xác nhận checkpoints.
5. Switch app URI theo rollout, kiểm thử đọc/ghi/latency.
6. Giữ source ở trạng thái phù hợp cho kế hoạch rollback.
7. Nếu target đã nhận writes, **không đơn giản quay URI về source** mà không reverse sync/reconcile.

Trong tài liệu DTS cập nhật 2026, có những hạn chế với MongoDB source/destination, unique indexes, capped/time-series và transaction replication. Luôn đọc đúng trang **Precautions and limits** của cặp nguồn/đích trước khi làm.

## 22. Backup, PITR và DR

### 22.1. Replication không phải backup

Vì secondary/shard replicas đồng bộ thay đổi, một lệnh xóa sai hoặc ghi dữ liệu hỏng cũng có thể được nhân bản. Cần backup và restore độc lập:
- Automatic backups theo retention.
- Manual backups trước migration khi phù hợp.
- PITR nếu edition/version hỗ trợ.
- Backup restore vào instance **riêng** để đối chiếu.
- DR liên vùng nếu cần theo RPO/RTO và data residency.

Sharded backup phải có cơ chế giữ **consistency across shards** theo sản phẩm. Không coi các snapshot chụp độc lập lúc ngẫu nhiên là một bản backup giao dịch nhất quán.

### 22.2. RPO, RTO và restore drill

| Khái niệm | Ý nghĩa | Phương pháp xác minh |
| --- | --- | --- |
| RPO | Dữ liệu mất tối đa khi restore | Thử PITR/backup chain |
| RTO | Thời gian khôi phục tới trạng thái phục vụ | Restore + VPC/URI cutover + app smoke |
| Retention | Thời hạn giữ backup/oplog | Thử restore ngày cũ |
| Failover | Primary election trong replica set/shard | Controlled node-role switch |
| DR | Mất cả AZ/region | Test secondary site/failback |

Chỉ thử trên sandbox hoặc qua quy trình provider được cấp phép. Không xóa database production để chứng minh backup.

## 23. Bảo mật: RAM, database users, VPC và mã hóa

ApsaraDB for MongoDB là **managed database**, nhưng bảo mật vẫn là trách nhiệm chung giữa nhà cung cấp và đội ứng dụng. Một instance được phép truy cập từ ECS không có nghĩa mọi Pod trên ACK đều được xem mọi collection.

### 23.1. Phân biệt RAM và MongoDB users

| Danh tính | Quản lý bởi | Công việc |
| --- | --- | --- |
| Alibaba Cloud RAM principal | RAM | Tạo/sửa/xóa instance, backup, whitelist, billing |
| MongoDB database user | MongoDB auth | Read/write collection, create index, aggregate theo DB role |
| ACK Pod service account | Kubernetes | Workload identity/RBAC khi gọi Kubernetes API hoặc cloud theo tích hợp |
| Kubernetes Secret/Secret Manager | Cơ chế secret delivery | Phân phối URI và credentials tới Pod được phép |
| CI/CD migration account | MongoDB + RAM/DTS tùy workflow | Chạy migration/index và xác minh dữ liệu |

**RAM quyền quản lý instance không tự thay MongoDB authentication**. Ngược lại, MongoDB root user không cần có RAM quyền quản lý VPC/backup. Không dùng DB root cho mọi microservice.

### 23.2. Network isolation

- Mặc định ưu tiên private **VPC endpoint**; public endpoint chỉ khi thực sự cần và đã review rủi ro.
- IP whitelist không nên mở rộng tùy tiện; với ACK cần hiểu IP nguồn thật theo CNI/network mode.
- Cấu hình Security Group/NACL/routes để workload kết nối được TCP tới đúng host/port.
- Tách production/staging account/VPC/credentials khi phù hợp.
- Khi dùng PrivateLink/CEN/cross-region connectivity, xác minh loại endpoint ApsaraDB hỗ trợ thay vì suy luận rằng peering tự làm mọi host có thể truy cập.

### 23.3. Encryption

Tài liệu Security White Paper của ApsaraDB liệt kê **TLS in transit** và **TDE/encryption at rest** theo điều kiện hỗ trợ. Cần:
1. Kiểm tra TLS đã bật và driver xác minh chứng chỉ/hostname.
2. Quản trị certificate rotation và secrets riêng.
3. Xác minh hỗ trợ TDE/encryption, key management, backup encryption theo SKU/region.
4. Không đưa credentials vào image, application.yaml công khai hoặc startup logs.
5. Thiết kế quota/least privilege cho account migration, app và observer.

Không tắt TLS certificate verification chỉ vì DNS/CA chưa được cấu hình đúng.

### 23.4. Secret rotation và failover

Khi rotate MongoDB password:
- Có kế hoạch cập nhật Secret/credential provider.
- Xác minh Pod mới nhận URI/token mới.
- Kiểm tra database role cho principal mới trước khi revoke cũ.
- Rollout application nếu driver đang giữ credential cũ.
- Theo dõi auth failure, reconnect và retry.
- Không reset database root password và restart hàng loạt không kiểm soát.

## 24. Dự toán capacity và chi phí

### 24.1. Replica set không phải một node billable

Một replica set chứa nhiều thành phần nhằm HA. Giá phụ thuộc instance type, number of nodes, storage class/capacity và billing method. Sharded cluster có thêm **nhiều mongos, nhiều shard replica sets và ConfigServer**. Trang “Billable items” năm 2026 phân biệt thành phần tính phí theo kiến trúc.

Một mô hình sơ bộ, không phải báo giá:

\[
C_{\text{replica}}\approx C_{\text{instance/spec}}+
C_{\text{storage}}+C_{\text{backup}}+C_{\text{network}}+C_{\text{monitoring}}
\]

\[
C_{\text{sharded}}\approx
\sum_i C_{\text{shard}_i}+
\sum_j C_{\text{mongos}_j}+
C_{\text{configserver}}+
C_{\text{backup}}+C_{\text{network}}+C_{\text{ops}}
\]

**Giá và cách tính ConfigServer, hidden/read-only replicas, backup, chuyển vùng và bandwidth phải theo trang sản phẩm hiện hành.** Không nhân giá một mongod với số logical shards rồi gọi là tổng chi phí.

### 24.2. Capacity cần xét full data footprint

Giả sử logical data + indexes của workload là 1 TiB và topology có **3 data-bearing copies** cho phần dữ liệu đó. Một ước lượng thô:

\[
RawReplicatedBytes\approx1\ \text{TiB}\times3=3\ \text{TiB}
\]

**Đây không phải yêu cầu storage thực hay phí billable**; WiredTiger compression, oplog, indexes, checkpoints, temporary files, fragmentation, reserve headroom và SKU có thể thay đổi nhiều. Sharding phân chia logical data giữa shards nhưng mỗi shard vẫn giữ replicas phục vụ HA.

### 24.3. Shard count không quyết định throughput tuyến tính

Giả sử workload có 30.000 writes/s; một khảo sát sơ bộ chỉ để đặt giả thuyết:

\[
WritesPerShard_{\text{ideal}}=\frac{30.000}{6}=5.000\ \text{writes/s}
\]

Đây là kết quả **nếu writes được phân phối đều**. Trong thực tế, hot tenant, global indexes, transaction fan-out, mongos/CS bottleneck, replica lag và storage IOPS có thể khiến mức thực thấp hơn nhiều.

**Không chọn sáu shards chỉ bằng phép chia này**; benchmark real queries/data distribution/consistency mới quyết định sizing.

### 24.4. Headroom khi lỗi node và migration

Hệ thống cần capacity cho:
- Node failover và secondary catch-up.
- Peak đồng thời với backup/index builds.
- Balancer/chunk migrations khi thêm shard.
- CDC migration double-run.
- Cluster upgrade/maintenance.
- MongoClient connection surge khi ACK autoscale.
- Unexpected document/index growth.

Một cluster chạy toàn bộ shards ở 95% CPU có thể không còn nguồn lực để chịu failover hoặc data movement, dù “mở rộng theo chiều ngang” trên lý thuyết.

### 24.5. Khi nào replica set có lợi về tổng chi phí?

Nếu one-primary write throughput đã đủ, replica set có thể tránh chi phí mongos, ConfigServer, nhiều shard replicas, migration/resharding và đội ngũ vận hành phức tạp. Sharded cluster có thể kinh tế hơn khi workload lớn đến mức scale-up replica set hoặc app-level sharding đắt và khó quản trị. Cần so **cost per successful business operation với SLO tương đương**, không so tiền thuê một instance trong hai kiến trúc khác chất lượng.

## 25. Giám sát, SLO và giải thích số liệu

### 25.1. Dashboard ứng dụng

- HTTP QPS/RPS, p50/p95/p99 và error rate.
- MongoClient connection pool checkout wait và socket timeouts.
- MongoDB read/write latencies, retryable writes và transactions.
- Query fingerprint, examined-to-returned ratio, number of target shards.
- Business invariants: đơn hàng không trùng, inventory không âm, data freshness đúng.
- Timeout sau failover, số request bị retry và duplicate side effects.

### 25.2. Dashboard replica set

- Primary/secondary CPU, memory, IOPS và disk.
- Network ingress/egress.
- **Replication lag**, oplog window và node state.
- Connections, open cursors, slow operations.
- Election/stepdown/failover events.
- Read-only node saturation và stale-read incidents.
- Backup success/failure, retention và restore readiness.

### 25.3. Dashboard sharded cluster

| Thành phần | Cần xem |
| --- | --- |
| **Mongos** | CPU, connections, request routing, timeouts, version/metadata refresh |
| **Shard primary** | Write QPS, CPU, disk, lock waits, slow queries |
| **Shard secondary** | Replication lag, read QPS, resource pressure |
| **ConfigServer** | Resource health, config metadata stability và capacity |
| **Balancer** | Chunk migrations, failed rounds, backlog và data skew |
| **Toàn cluster** | Uneven bytes/docs/writes per shard, scatter-gather, p99 |
| **Backup/DTS** | Task state, lag, backup jobs, archive retention |

Trong ApsaraDB Console, **Node Monitoring** có thể chọn các node roles cụ thể; biểu đồ trung bình toàn nhóm có thể che một hot shard. Tài liệu năm 2026 có khác biệt metrics theo storage type/version; nếu chart báo 0, chưa chắc metric thực bằng 0. Đối chiếu khả năng sản phẩm và external observability.

### 25.4. Chỉ số data skew

Giả sử sáu shards có dung lượng documents:
- 500 GB, 500 GB, 500 GB, 500 GB, 500 GB, 1.500 GB.

Tổng 4.000 GB, trung bình khoảng 667 GB nhưng một shard gấp ba shard khác. Một phép đo đơn giản:

\[
SkewRatio=\frac{\max(ShardBytes)}{\operatorname{mean}(ShardBytes)}
=\frac{1.500}{4.000/6}=2,25
\]

Chỉ số này minh họa mất cân bằng **storage**, không cho thấy write-hotness. Cần đồng thời đo write TPS, CPU, query targeting và hot documents.

### 25.5. Log an toàn

Không log connection URI chứa password, toàn bộ document có PII, tokens hoặc credentials. Nên log:
- Correlation ID.
- Query pattern/fingerprint.
- Collection name, index/plan metadata đã được cho phép.
- Read preference/concern khi điều tra consistency.
- Server error code và timeout reason.
- Request duration, resolved target type, retry count.

## 26. Troubleshooting replica set và sharded cluster

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Writes fail sau election | Client gắn vào old primary, connection string sai | Multi-host replica set URI và topology discovery |
| NotPrimary/NotWritablePrimary | Node role đã đổi | Driver failover/reconnect, retryable writes |
| Dữ liệu đọc mới ghi chưa thấy | Đang đọc secondary với replication lag | readPreference, readConcern, causal session |
| Majority write timeout | Thiếu acknowledgement/quorum hoặc lag | Member state, network, disk, writeConcern |
| Write đã xảy ra dù client timeout | Acknowledgement bị mất | Business idempotency key, readback |
| Mongos single endpoint timeout | Router lỗi | Multi-mongos URI/SRV |
| Collection không phân phối đều | Chưa sh.shardCollection hoặc balancer chưa chuyển | sh.status, distribution, balancer |
| MongoDB query rất chậm ở sharded cluster | Scatter-gather, thiếu index, shard key sai | mongos explain, nShards, keys/docs examined |
| Một shard đầy, shard khác trống | Skew/hot key/chunk hoặc zone policy | Balancer state, shard-key distribution |
| Unique index bị từ chối | Shard key không phù hợp uniqueness | Key/index prefix và MongoDB version |
| Query timeout khi balancing | Data migration tốn I/O | Migration window, shard metrics |
| TooManyConnections | MongoClient pool/ACK autoscale quá lớn | Pools, mongos, per-server connections |
| SSLHandshakeFailure | CA/hostname/driver TLS sai | Cert validation, endpoint, clock |
| AuthenticationFailed | Sai database user, authSource, Secret cũ | URI credentials, user roles |
| No route/timeout | VPC/SG/allowlist/DNS không đúng | Source IP thực, VPC, TCP port |
| DTS lag cao | Source write rate, oplog, target capacity | DTS task, oplog window, target disk |
| Restore fail | Backup chain/log/edition/quota | Backup/PITR docs và restore job |
| High storage | Indexes, oplog, TTL, fragmentation | Per-node disk breakdown |
| Duplicate events/orders | Retry không idempotent | DB constraints, request keys, outbox |
| Fast in dev but slow in prod | Dữ liệu skew/working set khác | Realistic load test và explain |

### 26.1. Luồng điều tra

~~~mermaid
flowchart TD
    A["Ứng dụng lỗi hoặc chậm"] --> B{"Có connectivity/auth lỗi?"}
    B -->|Có| C["VPC/URI/Secret/TLS/allowlist"]
    B -->|Không| D{"Node role hoặc mongos lỗi?"}
    D -->|Có| E["Replica election, topology discovery, multi-mongos"]
    D -->|Không| F{"Một shard hot hoặc query scatter?"}
    F -->|Có| G["Shard key, index, explain, balancer"]
    F -->|Không| H["Transaction conflicts, disk/CPU, pool, CDC"]
    C --> I["Verify SLO và business invariants"]
    E --> I
    G --> I
    H --> I
~~~

**Sửa đúng lớp lỗi.** Đừng cấp root DB hoặc mở public CIDR chỉ vì application timeout; đừng thêm mongos khi nguyên nhân là một hot document.

## 27. Bài thực hành A: replica set, read preference và HA

**Điều kiện:** ApsaraDB replica set sandbox có tên/region/VPC đã xác minh, tài khoản MongoDB giới hạn quyền và công cụ mongosh hoặc ứng dụng demo. Không thao tác node production hoặc làm lộ URI/password.

### 27.1. Chuẩn bị

1. Tạo replica set ở sandbox hoặc dùng instance test được cấp phép.
2. Lấy **ConnectionStringURI** chứa members và replicaSet ID thật.
3. Kiểm tra VPC, Security Group/whitelist, TLS.
4. Tạo DB user chỉ có quyền cần cho collection **lab.products**.
5. Ghi thông số instance version, storage, AZ và billable components.
6. Tạo dataset test nhỏ, không dùng dữ liệu khách hàng.

### 27.2. Thực hiện

~~~javascript
use lab

db.products.insertOne({
  _id: "sku-lab-1",
  name: "Example jacket",
  priceMinor: 250000,
  updatedAt: new Date()
});

db.products.createIndex({ name: 1 });
db.products.findOne({ _id: "sku-lab-1" });
db.products.find({ name: "Example jacket" }).explain("executionStats");
~~~

Các lệnh này là **mongosh syntax**, giả định database user có quyền insert/index phù hợp trong sandbox. Test readPreference/writeConcern có thể cấu hình trên driver, session hoặc collection theo tài liệu phiên bản.

Tiếp theo:
1. Test đọc với **primary**.
2. Test **secondaryPreferred** nếu có read nodes hợp lệ, ghi lag và SLO.
3. Dùng writeConcern majority trên operation test.
4. Quan sát monitor roles/replication lag.
5. Nếu provider hỗ trợ **manual role switch** trong sandbox, thực hiện theo quy trình được duyệt và đo thời gian driver reconnect.
6. Xác minh không có duplicate writes khi retry cùng business key.

### 27.3. Kết quả

| Test | Read preference | Write concern | p95 latency | Failover/retry | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| Point read | primary | — | ... | ... | ... |
| Read secondary | secondaryPreferred | — | ... | ... | ... |
| Insert | primary | majority | ... | ... | ... |
| Role switch | primary | majority | ... | ... | ... |

Không tự điền số liệu. Nếu provider không cho phép manual switch, mô phỏng trạng thái driver và ghi rõ không thực hiện failover thật.

## 28. Bài thực hành B: sharding, shard key và explain

**Điều kiện:** Một **sharded cluster sandbox**, ít nhất hai shards theo SKU/Console, mongos URI được cấp, quyền quản trị test collection. Chỉ dùng dữ liệu thử.

### 28.1. Chọn key

Giả sử các request thường xuyên nhất là tìm/cập nhật đơn theo **orderId**. Chọn **hashed orderId** cho thí nghiệm phân phối, đồng thời ghi nhận các truy vấn theo tenantId có thể scatter.

### 28.2. Các bước

1. Connect bằng **mongos** URI, không direct shard endpoint.
2. Tạo DB **lab** và collection **orders** khi được phép.
3. Tạo hashed index trên orderId.
4. Shard collection theo version/command hỗ trợ.
5. Insert một lượng test có kiểm soát và nhiều orderId khác nhau.
6. Chờ balancer hoạt động theo giới hạn sandbox.
7. Dùng sh.status() và dữ liệu phân phối/shard metrics.
8. Chạy explain cho point lookup theo orderId và query chỉ theo tenantId.
9. So sánh số shards targeted, latency và documents examined.
10. Lập phương án thay key nếu tenantId queries thực tế quan trọng hơn.

~~~javascript
// Mongosh trong sharded cluster sandbox.
// Từ MongoDB 6.0, sh.enableSharding thường không còn bắt buộc.
// Với bản cũ hơn, tham khảo docs đúng version trước khi bật.

use lab
db.createCollection("orders");
db.orders.createIndex({ orderId: "hashed" });
sh.shardCollection("lab.orders", { orderId: "hashed" });

// Chỉ tạo 20 records nhỏ; test hiệu năng thực cần dữ liệu đại diện.
for (let i = 1; i <= 20; i++) {
  db.orders.insertOne({
    orderId: "ORDER-" + i,
    tenantId: i % 4,
    status: "CREATED",
    amountMinor: i * 1000
  });
}

sh.status();
db.orders.find({ orderId: "ORDER-1" }).explain("executionStats");
db.orders.find({ tenantId: 1 }).explain("executionStats");
~~~

**Lưu ý:** Với chỉ 20 documents, chưa chắc balancer chia dữ liệu lên nhiều shards; bài kiểm thử lệnh/plan nhỏ khác với benchmark phân phối thật. Một số command/permission và auto-split behavior khác theo MongoDB version, nên cần kiểm chứng trên instance. Không chạy loop hàng triệu documents trong production để ép balancer.

### 28.3. Bảng báo cáo

| Test | Key trong predicate | Targeted shards | Documents examined | p95 |
| --- | --- | --- | --- | --- |
| Point by orderId | orderId | ... | ... | ... |
| Lookup by tenantId | tenantId | ... | ... | ... |
| Aggregation toàn cluster | Không | ... | ... | ... |

### 28.4. Bài tập lựa chọn key

Cho ba workload:
- **A:** 95% GET theo orderId.
- **B:** 80% GET tất cả orders của một merchant.
- **C:** 90% append events theo createdAt.

Hãy đề xuất hashed/range/compound key và nêu **ít nhất hai trade-offs** của mỗi phương án. Không có một key tốt tuyệt đối cho cả ba.

## 29. Bài thực hành C: lập kế hoạch migration và restore

### 29.1. Replica set → sharded target

1. Đọc version của source/target và danh mục DTS supported topologies.
2. Kiểm kê collections, indexes, TTL, data size và oplog window.
3. Chọn shard key cho từng collection cần shard.
4. Provision target sandbox với mongos/ConfigServer/shards.
5. Tạo indexes/collections và bật sharding phù hợp.
6. Full data migration test.
7. Bật incremental sync khi được DTS hỗ trợ.
8. Tạo writes mới tại nguồn; đo lag.
9. Đối chiếu counts, hashes và business invariants.
10. Tạm kiểm soát writes, cutover ứng dụng test sang mongos URI.
11. Thử rollback có kế hoạch nếu đã có target writes.
12. Dọn resource theo chính sách, không xóa nguồn thật.

### 29.2. Restore drill

- Tạo backup của collection/instance test theo khả năng sản phẩm.
- Chọn PITR/backup point hợp lệ.
- Restore sang instance sandbox riêng.
- Kiểm tra indexes, user roles, collection counts, sample docs và sharding metadata.
- Cho ứng dụng test kết nối qua VPC mới.
- Ghi RPO/RTO thực đo, chi phí và vấn đề gặp phải.

## 30. Case study: nền tảng thương mại điện tử

### 30.1. Workload giả định

Một nền tảng bán hàng có:
- 2.000 merchants, trong đó 10 merchants rất lớn.
- Product catalog đa thuộc tính, 1 triệu SKU, ảnh ở OSS.
- 20.000 GET/s mùa sale và 3.000 writes/s.
- 90% GET product by skuId, 5% filter by merchant, 5% analytics.
- API Spring Boot trên ACK, MongoDB qua VPC.
- Yêu cầu p95 GET dưới 100 ms theo SLO nội bộ; đây **không phải cam kết MongoDB**.

### 30.2. Pha 1: replica set

Bắt đầu bằng replica set multi-zone có đủ capacity, read-only node nếu cần; cache hot catalog trên Tair và indexes cho skuId, category, merchant. Tách ảnh ra OSS. Theo dõi primary write CPU, secondary lag và p99.

**Không sharding ngay** nếu bottleneck đọc có thể giải quyết bằng cache/index/read nodes.

### 30.3. Pha 2: sharding khi ghi và dữ liệu vượt ngưỡng

Nếu write volume/dataset đã vượt capacity hợp lý:
- Đo distribution merchant/skuId.
- Thử shard key **skuId hashed** vì point GET/UPDATE nhiều theo skuId.
- Queries theo merchantId có thể scatter; cân nhắc read model/index khác.
- Theo dõi mongos latency, shards QPS và balancer.
- Test read/write concerns, migration/uniqueness và failover.
- Giữ rollback plan và CDC validation.

### 30.4. Failure scenarios

| Sự cố | Phản ứng đúng |
| --- | --- |
| Primary role switch | Driver topology discovery và retry có giới hạn |
| Mongos A lỗi | Multi-mongos URI/SRV chuyển router |
| Merchant VIP tạo hot traffic | Rate limit, rethink key/tenant isolation |
| Shard 2 đầy disk | Scale storage, investigate skew/balancer |
| Database password bị lộ | Revoke/rotate và audit, không chỉ đổi URI |
| DELETE nhầm collection | Restore từ backup/PITR, không chờ replication |
| DTS lag trong cutover | Chưa mở writes target, đợi/điều tra |
| Query theo merchantId trở nên chậm | Explain scatter-gather, read model/key changes |

## 31. Checklist production và ngộ nhận cần tránh

### 31.1. Checklist

- [ ] Đã phân loại workload có phù hợp MongoDB document model, không chỉ vì không muốn SQL.
- [ ] Đã đo database size, indexes, active working set, read/write TPS, p95/p99.
- [ ] Đã tối ưu queries/indexes/caching trước khi chọn sharding.
- [ ] Production không dùng standalone khi cần HA cao.
- [ ] Replica set dùng ConnectionStringURI multi-node, không pin một primary endpoint.
- [ ] Đã chọn readPreference/readConcern/writeConcern theo nghiệp vụ, không đặt secondary cho mọi reads.
- [ ] Đã đo replication lag và trạng thái primary election.
- [ ] Với sharded cluster, ứng dụng dùng multi-mongos URI hoặc SRV phù hợp.
- [ ] Không truy cập trực tiếp shard/ConfigServer cho regular application CRUD.
- [ ] Đã cấu hình sharding riêng cho collections cần phân bố dữ liệu.
- [ ] Shard key được review theo cardinality, skew, targeted queries và tăng trưởng.
- [ ] Đã xét unique constraints và _id semantics sau khi shard.
- [ ] Đã EXPLAIN targeted/scatter queries và đo cost thực.
- [ ] Có balancer window, plan pre-splitting/reshard theo docs khi cần.
- [ ] Có thiết kế chống hot document và các tenant VIP.
- [ ] Transactions ngắn, bounded; xử lý UnknownCommitResult và retry idempotent.
- [ ] Data model và schema validation hỗ trợ upgrade/rollback.
- [ ] Tất cả connections dùng VPC/private endpoints, allowlist và TLS phù hợp.
- [ ] DB users ít quyền, không dùng root cho mọi ứng dụng.
- [ ] Credentials phân phối qua secret manager/Kubernetes Secret, không log URL.
- [ ] Có dashboards riêng mongos, shard, CS, balancer và per-node metrics.
- [ ] Có alarms CPU/disk/connections/lag/slow queries/backup failure.
- [ ] Backup/restore/PITR và DR được test theo RPO/RTO.
- [ ] Nếu migration, đã kiểm tra DTS compatibility, CDC lag và data integrity.
- [ ] Cutover/rollback không giả định đổi URI là đủ sau target writes.
- [ ] Đã dự toán shard/mongos/ConfigServer, read-only nodes, backup, network và vận hành.
- [ ] Có owner/runbook, kế hoạch nâng version, quy trình kiểm thử failover an toàn.

### 31.2. Các ngộ nhận phổ biến

| Ngộ nhận | Điều đúng cần nhớ |
| --- | --- |
| “Replica set có nhiều nodes thì writes tự chia đều” | Chỉ một primary nhận writes bình thường |
| “Secondary luôn trả dữ liệu mới nhất” | Có replication lag; consistency tùy readConcern/session |
| “Hidden node luôn có thể thành primary” | Trong SKU ApsaraDB docs, hidden không được bầu primary |
| “w:majority loại bỏ mọi mất dữ liệu” | Bảo vệ theo semantics và topology; backup/DR vẫn cần |
| “Mua 4 shards thì 4 shards tự có dữ liệu đều” | Phải shard collection và có shard key/balancer phù hợp |
| “Hashed key luôn tốt nhất” | Point writes tốt hơn, range/tenant queries có thể scatter |
| “Thêm shards chữa hot document” | Một document vẫn là điểm tranh chấp |
| “Unique index ở sharded cluster giống replica set” | Ràng buộc shard key/index phải review |
| “mongos là data store” | Mongos route; shard lưu data; CS lưu metadata |
| “Một mongos là đủ HA” | Phải cấu hình multi-mongos URI/SRV |
| “Thêm mongos tăng write capacity mỗi shard” | Chỉ giúp router throughput; shard vẫn có giới hạn |
| “Replica set tự thay backup” | Dữ liệu sai cũng replicate |
| “VPC connectivity đồng nghĩa đã có DB auth” | Network và auth là hai lớp khác nhau |
| “Schema-less nghĩa không cần validation” | Cần contract, index, versioning |
| “DTS luôn bảo toàn transaction boundaries” | Xem giới hạn chính xác của task type |
| “Rollback sau cutover chỉ cần đổi URI” | Target writes cần reverse sync/reconciliation |

## 32. Tài liệu chính thức cần đối chiếu

Tất cả tính năng phải được kiểm tra lại theo phiên bản MongoDB/SKU, region và ngày triển khai. Các nguồn chính thức dưới đây đã được tham khảo cho bài:

1. [Replica set instances — ApsaraDB for MongoDB](https://www.alibabacloud.com/help/en/mongodb/product-overview/replica-set-instances) — vai trò primary, secondary, hidden, read-only, HA.
2. [Sharded cluster instances](https://www.alibabacloud.com/help/en/mongodb/product-overview/sharded-cluster-instances) — mongos, shard replica sets, ConfigServer và quy mô thành phần.
3. [Functions and features](https://www.alibabacloud.com/help/en/mongodb/product-overview/functions-and-features) — các kiến trúc và tính năng managed service.
4. [Configure sharding to maximize performance](https://www.alibabacloud.com/help/en/mongodb/use-cases/configure-sharding-to-maximize-the-performance-of-shards) — shard key, hashed/range, sh.shardCollection và balancer.
5. [How a replica set works](https://www.alibabacloud.com/help/en/mongodb/use-cases/how-a-replica-set-in-mongodb-works) — election, read preference và write concern.
6. [Connect to replica set for read/write splitting and HA](https://www.alibabacloud.com/help/en/mongodb/use-cases/connect-to-a-replica-set-instance-and-implement-read-or-write-splitting-and-high-availability) — ConnectionStringURI và roles.
7. [Connect to sharded cluster](https://www.alibabacloud.com/help/en/mongodb/user-guide/connect-to-a-sharded-cluster-instance) — multi-mongos URI/SRV, private endpoints và giới hạn.
8. [Use a connection string URI with sharded cluster](https://www.alibabacloud.com/help/en/mongodb/use-cases/use-a-connection-string-uri-to-connect-to-a-sharded-cluster-instance) — mongos HA và load balancing.
9. [Transactions and Read/Write Concern](https://www.alibabacloud.com/help/en/mongodb/use-cases/transactions-and-read-write-concern) — atomicity, distributed transaction, consistency.
10. [Backup and Restore Overview](https://www.alibabacloud.com/help/en/mongodb/user-guide/data-backup-and-restoration/) — backup/PITR theo topology.
11. [Configure automatic backups](https://www.alibabacloud.com/help/en/mongodb/user-guide/configure-automatic-backup-for-an-instance) — backup schedule/log retention/limits.
12. [Node Monitoring](https://www.alibabacloud.com/help/en/mongodb/user-guide/basic-monitoring) — metrics theo role/node.
13. [Billable items](https://www.alibabacloud.com/help/en/mongodb/product-overview/billable-items) — thành phần tính phí theo architecture.
14. [ApsaraDB security white paper](https://www.alibabacloud.com/help/en/mongodb/support/security-white-paper) — auth, VPC, TLS/TDE, backup.
15. [DTS MongoDB migration considerations](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mongodb-database) — cặp migration và giới hạn dữ liệu.
16. [Migration between ApsaraDB MongoDB instances](https://www.alibabacloud.com/help/en/mongodb/user-guide/migrate-data-from-an-apsaradb-for-mongodb-instance-to-another-apsaradb-for-mongodb-instance) — full/incremental migration.

**Ghi chú về tài liệu phiên bản:** Các trang Help Center có thể mô tả hành vi MongoDB 4.2, 4.4, 5.0, 6.0 hoặc 8.0 đồng thời. Ví dụ **sh.enableSharding không còn bắt buộc từ MongoDB 6.0** theo hướng dẫn ApsaraDB; **refineCollectionShardKey/reshardCollection** cũng phụ thuộc phiên bản và hỗ trợ managed service. Khi thực hành, luôn kiểm tra version trước khi dùng lệnh quản trị.

**Kết luận:** **Replica set** là lựa chọn hợp lý khi cần HA, tăng đọc và năng lực ghi một primary vẫn đủ sau tối ưu; **sharded cluster** thích hợp khi dữ liệu và writes cần phân tán thật sự, đồng thời đội ngũ đủ khả năng chọn shard key, quản lý mongos/ConfigServer/balancer, index constraints và migrations. Không có lựa chọn tốt chỉ dựa trên kích thước dữ liệu hoặc số nodes: quyết định đúng phải xuất phát từ **query patterns, tính nhất quán, SLO, phân phối tải, RPO/RTO, an toàn và tổng chi phí** trong kiến trúc Alibaba Cloud.
