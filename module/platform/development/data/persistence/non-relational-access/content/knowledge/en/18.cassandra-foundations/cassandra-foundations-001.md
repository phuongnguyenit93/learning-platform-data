# Keyspace, bảng và cách tổ chức dữ liệu theo phân vùng

## 1. Cassandra không phải cơ sở dữ liệu quan hệ “đổi tên bảng”

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java thực hành các cách truy cập NoSQL qua MongoDB (document), Redis (key-value), **Apache Cassandra (wide-column)** và Neo4j (graph). Chương **Cassandra căn bản** bắt đầu từ ba câu hỏi cốt lõi:

1. **Keyspace** là gì, kiểm soát replication ra sao?
2. **Table** được định nghĩa bằng CQL như thế nào, có gì khác bảng quan hệ?
3. **Partition key** và **clustering columns** làm dữ liệu được phân bố và sắp xếp ra sao, từ đó chi phối khả năng truy vấn?

Một yêu cầu phổ biến là “hiển thị 30 hoạt động mới nhất của một khách hàng”. Nếu viết CQL tùy ý rồi bổ sung index sau, ứng dụng có thể vô tình phải quét nhiều partition hoặc bị Cassandra từ chối truy vấn. Với Cassandra, thường phải **thiết kế bảng theo access pattern trước**, chủ động chọn partition key, clustering key, bucket và replication.

### Mục tiêu học tập

Kết thúc bài, người học có thể:

- Giải thích keyspace, replication strategy, replication factor, datacenter và failure domain.
- Viết <code>CREATE KEYSPACE</code>, <code>CREATE TABLE</code>, giải thích mọi thành phần của <code>PRIMARY KEY</code>.
- Phân biệt **partition key**, **composite partition key**, **clustering columns**, **primary key** và **regular/static columns**.
- Dự đoán một partition chứa những row nào, thứ tự clustering và đường đọc/ghi có hiệu quả hay không.
- Hiểu ánh xạ partition key tới token, replica và trách nhiệm của coordinator.
- Thiết kế bảng cho truy vấn theo tenant/customer/thời gian và chọn chiến lược bucket để tránh partition quá lớn hoặc quá nóng.
- Dùng Java <code>CqlSession</code> và <code>PreparedStatement</code> để ghi/đọc theo partition.
- Phân biệt consistency level với replication factor, local durability và backup.
- Nhận diện <code>ALLOW FILTERING</code>, unbounded partition, unbounded range, tombstone và lạm dụng batch là anti-pattern.
- Xây dựng kiểm thử dữ liệu, tính đúng đắn theo thứ tự và hành vi khi phân vùng dữ liệu.

## 2. Một ví dụ nghiệp vụ xuyên suốt

Giả sử hệ thống ghi nhận hoạt động đặt hàng:

~~~text
tenant-a / cust-01:
  2026-11-29T08:00Z  ORDER_CREATED   ord-101
  2026-11-29T08:05Z  PAYMENT_OK      ord-101
  2026-11-29T08:30Z  ORDER_CREATED   ord-102

tenant-a / cust-02:
  2026-11-29T08:15Z  ORDER_CREATED   ord-201

tenant-b / cust-01:
  2026-11-29T08:20Z  ORDER_CREATED   ord-901
~~~

Các nhu cầu đọc:

- Xem 30 sự kiện gần đây của **một khách trong một tenant**.
- Phân trang sự kiện từ cũ đến mới hoặc mới đến cũ.
- Xem hoạt động của khách trong một tháng cụ thể.
- Tìm một sự kiện theo <code>event_id</code> nếu biết những thông tin định tuyến.
- Thống kê tổng số đơn theo ngày; đây có thể là **read model khác**, không tự ép vào bảng danh sách.

Cassandra phù hợp với việc biết trước **query shape**, đọc một tập partition có giới hạn và tận dụng thứ tự clustering. Cassandra không có join tổng quát hoặc arbitrary ad-hoc filtering giống database quan hệ theo cách ứng dụng thường kỳ vọng.

### 2.1. Điểm khác trong mô hình dữ liệu

| Khía cạnh | SQL quan hệ thường thấy | Cassandra |
|---|---|---|
| Điểm bắt đầu thiết kế | Normalize entities và relationships, tối ưu bằng index/query plan | Access pattern, partition key, clustering order, query-specific tables |
| Khóa chính | Định danh duy nhất hàng, thường không quyết định node vật lý | **Định danh row và quyết định phân vùng/sắp xếp dữ liệu** |
| Join | Có thể dùng SQL join khi phù hợp | Thường denormalize/thiết kế bảng khác cho đường đọc |
| Query theo mọi field | Có optimizer/index đa dạng tùy RDBMS | Có ràng buộc theo partition/clustering; index phụ có điều kiện sử dụng |
| Transaction nhiều row | Nhiều RDBMS cung cấp ACID transaction rộng | Không giả định CQL batch là ACID transaction đa partition |
| Mở rộng | Tùy kiến trúc engine | Cassandra thiết kế theo kiến trúc phân tán với replica/partition và scale-out |

Đừng suy rằng Cassandra “không có index” hoặc “không có transaction nào”: nó có secondary indexing, Storage-Attached Indexing tùy phiên bản, lightweight transactions (LWT) và batch; nhưng **những công cụ ấy có giới hạn riêng**, không làm kiến trúc dữ liệu trở thành RDBMS truyền thống.

## 3. Những thuật ngữ nền tảng cần phân biệt

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Cluster** | Nhóm node Cassandra cộng tác phục vụ dữ liệu |
| **Node** | Một instance Cassandra lưu trữ hoặc phục vụ dữ liệu theo topology |
| **Datacenter (DC)** | Đơn vị topology Cassandra để đặt replica và chọn consistency scope; không nhất thiết đồng nghĩa một cloud region trong mọi deployment |
| **Rack** | Nhóm node cùng failure domain theo cấu hình snitch; ảnh hưởng placement |
| **Keyspace** | Namespace cho bảng và lựa chọn replication |
| **Table** | Schema với các cột và primary key, lưu row thuộc nhiều partition |
| **Partition** | Nhóm row có cùng partition-key value; đơn vị quan trọng trong phân bố và đường đọc |
| **Partition key** | Một hoặc nhiều cột được hash thành token để xác định placement |
| **Clustering column** | Cột xác định thứ tự và identity row bên trong một partition |
| **Primary key** | Tập cột partition key + clustering columns |
| **Replica** | Node giữ bản sao của một partition theo replication strategy |
| **Coordinator** | Node nhận request, định tuyến/điều phối tới replica |
| **Token** | Giá trị tính từ partition key bằng partitioner, dùng để tổ chức token ranges |
| **SSTable** | Dữ liệu bất biến trên disk, do flush/compaction tạo và quản lý |
| **Memtable/commit log** | Thành phần trong đường ghi giúp đệm dữ liệu/phục hồi theo cấu hình |

Cassandra **không** phân tán từng row ngẫu nhiên theo <code>event_id</code> nếu partition key là <code>(tenant_id, customer_id, bucket)</code>. Các row có cùng partition-key tuple sẽ có cùng token và được lưu cùng logical partition trên những replica của partition đó.

## 4. Từ Java application đến Cassandra cluster

~~~mermaid
flowchart TD
    A["Java service / CqlSession"] --> B["Coordinator node"]
    B --> T["Token của partition key"]
    T --> R1["Replica node A"]
    T --> R2["Replica node B"]
    T --> R3["Replica node C"]
    R1 --> P1["Partition cùng key"]
    R2 --> P2["Partition cùng key"]
    R3 --> P3["Partition cùng key"]
~~~

Sơ đồ mô tả replication factor ba tại một datacenter minh họa, không khẳng định coordinator luôn là một trong các replica hoặc thuật toán placement giống nhau cho mọi cấu hình cluster.

Một request qua Java driver thường gồm:

1. Driver chọn coordinator phù hợp với topology và routing policy; nếu prepared statement có routing key, driver có thể tối ưu bằng token-aware routing.
2. Coordinator xác định replicas chịu trách nhiệm đối với token/keyspace.
3. Request được phối hợp tới replicas theo consistency level.
4. Kết quả hoặc lỗi được trả cho Java.

**Cùng partition key** cho phép truy cập dữ liệu cùng một logical partition, nhưng không có nghĩa Cassandra có một file duy nhất cho partition hoặc tất cả row luôn nằm liền nhau trên mọi lớp storage. Memtables, SSTables và compaction quản lý dữ liệu vật lý. Đối với người thiết kế, điểm quan trọng là **định tuyến và locality theo khóa**.

## 5. Keyspace: namespace và replication policy

Keyspace là nơi chứa các bảng Cassandra và định nghĩa **replication strategy/replication factor**. Nếu giống tư duy relational database, keyspace có thể trông như “database namespace”, nhưng một khác biệt lớn là replication policy nằm ở keyspace.

Ví dụ môi trường phát triển có một DC:

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_app
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;
~~~

Giải thích:

- <code>activity_app</code> là tên keyspace.
- <code>NetworkTopologyStrategy</code> là chiến lược replication dành cho topology phân datacenter.
- <code>'dc1': 3</code> yêu cầu **replication factor 3 trong datacenter có tên dc1**, cần ít nhất số node/failure-domain thích hợp để đạt thiết kế đặt replica thực tế.
- <code>durable_writes = true</code> yêu cầu sử dụng commit log cho ghi theo cơ chế Cassandra phù hợp; **không** tự đồng nghĩa mỗi ACK đã fsync ngay lập tức.

Tên DC trong CQL phải đúng với topology thực tế do Cassandra driver/snitch nhận biết. Đừng copy <code>dc1</code> sang production nếu cluster dùng tên <code>dc-vietnam-1</code> hoặc các tên khác.

### 5.1. Chọn keyspace theo boundary nào?

Ví dụ hệ thống có thể dùng:

~~~text
activity_app
  ├── activities_by_customer_month
  ├── activities_by_order
  └── activity_counts_by_day

catalog_app
  ├── products_by_category
  └── products_by_sku
~~~

Không phải cứ mỗi Java class, mỗi tenant hay mỗi endpoint là cần một keyspace. Keyspace là boundary về namespace/replication và chính sách vận hành. Nếu tạo hàng nghìn keyspace/table tùy tiện theo tenant, schema metadata, migrations và quản trị có thể trở thành vấn đề.

Trong multi-tenant system, nhiều tenant thường chia sẻ schema với <code>tenant_id</code> nằm trong partition key hoặc primary key theo chiến lược isolation cụ thể. Nếu cần isolation pháp lý/khả năng mở rộng riêng, có thể cân nhắc mô hình khác; không có một quy tắc chung cho mọi sản phẩm.

### 5.2. Replication factor không phải consistency level

<code>RF=3</code> có nghĩa Cassandra bố trí ba bản sao logic của partition trong DC tương ứng, **không có nghĩa mỗi write tự đợi cả ba bản sao ACK**.

Consistency level được chọn ở request, ví dụ <code>ONE</code>, <code>LOCAL_QUORUM</code> hoặc <code>ALL</code> theo phạm vi và use case. RF là **khả năng phân bố bản sao**, CL là **điều kiện hoàn thành thao tác đọc/ghi**. Cả hai còn phải xem placement, failure model, storage sync và repair.

### 5.3. Multi-datacenter keyspace

~~~sql
CREATE KEYSPACE IF NOT EXISTS activity_global
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_east': 3,
    'dc_west': 3
};
~~~

Đây là ví dụ có hai DC, mỗi DC RF=3. <code>LOCAL_QUORUM</code> ở <code>dc_east</code> không tự chứng minh write đã được fsync ở <code>dc_west</code>. Cross-DC replication và sự chậm trễ truyền mạng cần được theo dõi/kiểm chứng theo topology và consistency policy.

Khi thay đổi RF/DC hoặc cluster topology, cần plan cho bootstrap/repair/streaming và kiểm chứng placement. **Sửa schema keyspace không tức thì tạo đủ dữ liệu replica** trên những node mới cho mọi bản ghi lịch sử nếu chưa thực hiện các bước vận hành cần thiết.

### 5.4. Vì sao không mặc định dùng SimpleStrategy?

<code>SimpleStrategy</code> có thể xuất hiện trong tài liệu/dev một DC nhưng thường không được khuyến nghị cho production với topology rack/DC cần placement có nhận biết failure domain. <code>NetworkTopologyStrategy</code> là nền tảng thực tế hơn khi thiết kế nhiều DC/rack, song vẫn cần cấu hình snitch và node placement phù hợp.

## 6. Bảng CQL: PRIMARY KEY có cấu trúc

Giả sử muốn danh sách hoạt động theo <code>tenant + customer + tháng</code>, mới nhất trước. Một schema:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.activities_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_yyyymm int,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    order_id text,
    payload_json text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_yyyymm),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

Cần đọc khóa:

~~~text
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymm),  <-- COMPOSITE PARTITION KEY
    occurred_at,                              <-- CLUSTERING COLUMN 1
    event_id                                   <-- CLUSTERING COLUMN 2
)
~~~

- Tập ba cột trong ngoặc kép <code>((...))</code> bên trong PRIMARY KEY xác định **một partition key có nhiều thành phần**.
- <code>occurred_at</code> và <code>event_id</code> là clustering columns, xác định row identity/thứ tự **trong một partition**.
- Các cột <code>event_type</code>, <code>order_id</code>, <code>payload_json</code> là regular columns.
- Hai row trùng **toàn bộ primary key** đại diện cùng logical row; một lệnh INSERT khác không tạo một row mới riêng biệt với cùng key, mà ghi/upsert các giá trị theo semantics Cassandra (timestamp/conflict/TTL).

### 6.1. Nhìn bảng theo partition

Với hai khách thuộc cùng tenant:

~~~text
Partition: (tenant-a, cust-01, 202611)
  (2026-11-29 08:30:00, event-03) ORDER_CREATED
  (2026-11-29 08:05:00, event-02) PAYMENT_OK
  (2026-11-29 08:00:00, event-01) ORDER_CREATED

Partition: (tenant-a, cust-02, 202611)
  (2026-11-29 08:15:00, event-04) ORDER_CREATED

Partition: (tenant-b, cust-01, 202611)
  (2026-11-29 08:20:00, event-05) ORDER_CREATED
~~~

Các hàng của cùng partition được sắp theo clustering order đã định nghĩa, hữu ích cho query lấy sự kiện mới nhất mà không cần sort toàn collection. Trong thực tế, cách duyệt/ghi và storage tables phức tạp hơn sơ đồ logic này, nhưng truy vấn phải tuân theo ràng buộc primary key của CQL.

### 6.2. Hai cặp ngoặc: một nguồn nhầm lẫn

So sánh:

~~~sql
-- Partition key là user_id; timestamp là clustering column.
PRIMARY KEY (user_id, occurred_at)

-- Partition key là (tenant_id, user_id) ghép;
-- occurred_at là clustering column.
PRIMARY KEY ((tenant_id, user_id), occurred_at)
~~~

Nếu viết:

~~~sql
PRIMARY KEY (tenant_id, user_id, occurred_at)
~~~

thì partition key là **tenant_id một mình**, còn <code>user_id</code> là clustering column. Điều đó có thể tạo partition cực lớn/hot nếu một tenant có hàng triệu user/events. Thiếu dấu ngoặc ở vị trí partition key **thay đổi hoàn toàn cách phân bố dữ liệu**.

### 6.3. Partition key một cột, partition key ghép, clustering column

| Schema | Partition key | Clustering | Rủi ro hoặc tính chất |
|---|---|---|---|
| <code>PRIMARY KEY (event_id)</code> | event_id | Không có | Lookup ID tốt; không phục vụ list theo khách/time |
| <code>PRIMARY KEY (customer_id, occurred_at)</code> | customer_id | occurred_at | Một khách rất hoạt động có thể tạo partition lớn không giới hạn |
| <code>PRIMARY KEY ((tenant_id,customer_id), occurred_at)</code> | tenant+customer | occurred_at | Phân biệt tenant nhưng vẫn không có time bucket |
| <code>PRIMARY KEY ((tenant_id,customer_id,bucket), occurred_at,event_id)</code> | tenant+customer+bucket | occurred_at,event_id | Giới hạn tăng trưởng partition theo bucket, cần truy vấn nhiều bucket khi xem dài hạn |
| <code>PRIMARY KEY (tenant_id, customer_id, occurred_at)</code> | tenant_id | customer_id,occurred_at | Mọi khách cùng tenant vào một partition: dễ hotspot |

## 7. Dữ liệu phân bố theo partition key và token

Cassandra thường dùng partitioner như <code>Murmur3Partitioner</code> để hash **toàn bộ giá trị partition key** thành token. Token quyết định vị trí logic trên token ring/ranges và các node replica chịu trách nhiệm lưu trữ.

~~~mermaid
flowchart LR
    A["tenant-a, cust-01, 202611"] --> B["Encode partition key"]
    B --> C["Hash / token"]
    C --> D["Replica placement"]
    D --> E["Node B / rack 1"]
    D --> F["Node D / rack 2"]
    D --> G["Node F / rack 3"]
~~~

Đây là sơ đồ minh họa, không phải token cụ thể. Cassandra không hash từng clustering key để phân bố row của cùng partition ra các node khác nhau: **partition key quyết định routing**, clustering keys quyết định row identity/order trong partition.

### 7.1. Vì sao composite key tốt cho multi-tenant?

Nếu <code>tenant_id</code> nằm trong composite partition key cùng <code>customer_id</code> và bucket, hai tenant có cùng chuỗi customer ID sẽ có partition key khác, nên không va chạm logical partition.

Nhưng đây không phải cơ chế phân quyền: CQL user có quyền SELECT toàn bảng vẫn có thể đọc dữ liệu tenant khác nếu ứng dụng cho phép; **tenant_id trong khóa không tự tạo authorization**. Phải áp dụng tenant scope ở application và quyền database.

### 7.2. Phân bố đều token không đồng nghĩa phân bố đều tải

Partitioner có thể phân tán nhiều partition keys tương đối đều, nhưng một vài partition key nhận hàng trăm nghìn request mỗi giây vẫn tạo hotspot trên các replica của chúng. Hash tốt không tự chia **một partition nóng** thành nhiều partition khác. Cần data model theo workload, bucketing/sharding phù hợp khi thật sự cần.

### 7.3. Virtual nodes và topology

Cassandra có thể dùng virtual nodes (vnodes) để phân chia token ranges giữa các node. Số token/placement, bootstrap/decommission, repair và streaming phụ thuộc phiên bản/cấu hình cluster. Người viết Java thường không chỉ định “dữ liệu đặt ở node số 3”, mà chọn **partition key** và để replication/topology xử lý placement.

## 8. Clustering columns: thứ tự và ranh giới truy vấn trong partition

Với bảng:

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymm),
    occurred_at,
    event_id
)
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)
~~~

Cassandra có thể trả sự kiện mới nhất trong **một partition** theo thứ tự clustering đã lưu. Query:

~~~sql
SELECT occurred_at, event_id, event_type, order_id
FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'cust-01'
  AND bucket_yyyymm = 202611
LIMIT 30;
~~~

Đây là đường truy cập đúng hướng vì **đủ các thành phần partition key**, và giới hạn số row trả.

Nếu muốn đọc sau một mốc thời gian trong partition:

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'cust-01'
  AND bucket_yyyymm = 202611
  AND occurred_at >= '2026-11-20T00:00:00Z'
LIMIT 30;
~~~

CQL hỗ trợ các điều kiện clustering theo quy tắc khóa/thứ tự, thường yêu cầu các clustering columns đứng trước được ràng buộc phù hợp trước khi áp range trên column sau. **Không** suy có thể đặt range tùy ý trên mọi clustering column rồi Cassandra sẽ tự dùng index.

### 8.1. Một cột clustering thứ hai làm gì?

Nếu hai event cùng <code>occurred_at</code>, <code>event_id</code> phân biệt row và cung cấp tie-breaker. Nếu bỏ event_id khỏi primary key, hai event xảy ra cùng thời điểm trên cùng partition có thể ghi lên **cùng logical row**, làm mất khả năng lưu cả hai như các sự kiện độc lập.

Điều này quan trọng với BSON/Java timestamps có độ chính xác mili giây: nhiều sự kiện có thể cùng timestamp. Có thể dùng UUID ổn định (ví dụ ID sự kiện), hoặc <code>timeuuid</code> khi yêu cầu và cơ chế sinh ID phù hợp. Không mặc định mọi UUID có thứ tự thời gian; UUID ngẫu nhiên không mã hóa chronological ordering.

### 8.2. Clustering order được chọn khi tạo bảng

~~~sql
WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

Hướng clustering order ảnh hưởng truy vấn hiệu quả nhất. CQL cho phép một số đảo chiều ORDER BY phù hợp với schema, nhưng không cung cấp arbitrary sort không giới hạn giống query engine quan hệ. Nếu cần một thứ tự hoàn toàn khác theo status hoặc event_type, có thể cần **bảng truy vấn riêng**, không chỉ thêm <code>ORDER BY status</code> rồi mong Cassandra đáp ứng.

### 8.3. Range trong partition khác range trên toàn cluster

Filter <code>occurred_at >= T</code> có ích sau khi đã định vị một partition. Nhưng yêu cầu “mọi event của mọi user từ thời điểm T” là đường đọc khác: không có partition key, nên có thể đòi scan/phân tán rộng. Cassandra thường cần bảng chuyên biệt (ví dụ timeline theo shard/bucket, summary table hoặc pipeline analytics riêng) cho use case đó.

## 9. Tạo bảng theo truy vấn, không chỉ theo entity

Một bảng Cassandra thường được thiết kế để phục vụ một nhóm truy vấn. Ví dụ:

| Truy vấn | Table gợi ý | Partition key | Clustering |
|---|---|---|---|
| Hoạt động theo khách và tháng | activities_by_customer_month | (tenant, customer, month) | occurred_at DESC, event_id DESC |
| Hoạt động theo order | activities_by_order | (tenant, order_id) hoặc thêm bucket nếu cần | occurred_at DESC, event_id DESC |
| Thống kê đơn/ngày | daily_order_counts | (tenant, day, shard/segment nếu cần) | loại counter/read model tùy giải pháp |
| Đọc một event theo ID | events_by_id | event_id (có thể gồm tenant) | Không hoặc cột khóa liên quan |

Dữ liệu về cùng một sự kiện có thể được ghi ở **nhiều bảng denormalized** để đáp ứng nhiều đường đọc. Điều này tăng write amplification và đặt ra yêu cầu về **consistency giữa các bảng**. Cassandra không tự cung cấp một global transaction giống SQL cho những bản sao nghiệp vụ được ứng dụng duy trì.

### 9.1. Vì sao không làm một bảng chung cho mọi query?

Nếu định nghĩa:

~~~sql
CREATE TABLE generic_events (
    event_id uuid PRIMARY KEY,
    tenant_id text,
    customer_id text,
    occurred_at timestamp,
    event_type text
);
~~~

bảng này phù hợp tra theo <code>event_id</code>. Query “30 event mới nhất của khách” thiếu partition key event_id, nên không tự trở thành hiệu quả. Thêm quá nhiều secondary indexes cũng không nhất thiết giải quyết các pattern sort/range trong khối lượng lớn.

### 9.2. Read model là sự lựa chọn có trách nhiệm

Khi nhân sự kiện sang <code>activities_by_order</code> và <code>activities_by_customer_month</code>, cần định nghĩa:

- Source of truth là đâu?
- Ai ghi các bảng và theo thứ tự nào?
- Nếu ghi bảng A thành công, bảng B lỗi thì replay/repair ra sao?
- Event ID có ổn định để ghi lại idempotent không?
- TTL/retention mỗi bảng có giống nhau không?
- Khi schema thay đổi, migration/rebuild theo phiên bản nào?

Nếu MongoDB lưu Order + outbox là nguồn, Cassandra có thể là **projection** được dựng lại từ event stream. Nhưng điều đó chỉ đúng nếu source events/retention và replay path được chứng minh đầy đủ.

## 10. Partition sizing: rộng bao nhiêu thì quá rộng?

Một partition gồm tất cả row có cùng partition key. Nếu chọn partition key quá rộng, row tích lũy không giới hạn, dẫn tới partition lớn và thường đi kèm:

- Đọc/compaction/repair xử lý nhiều dữ liệu hơn.
- Hot partition khi nhiều writer/reader cùng chạm một key.
- Tombstone scan/GC pressure khi có TTL hoặc DELETE nhiều.
- Độ trễ không ổn định khi phân trang trong một partition cực lớn.
- Hạn chế khả năng phân tải của một partition trên nhiều replica.

Không có một “kích thước partition tốt nhất” áp dụng cho mọi deployment. Những hướng dẫn vận hành thường khuyên tránh partition lớn tới hàng trăm MiB hoặc lớn hơn, nhưng **mục tiêu thực tế phải đo** theo row size, số row, tombstone density, workload, bản Cassandra và cấu hình storage.

### 10.1. Bài tính minh họa

Giả sử một khách có 300.000 sự kiện/ngày, mỗi event tương đương 1 KiB dữ liệu logical.

\[
300\,000 \times 1\text{ KiB} \approx 293\text{ MiB/ngày}
\]

Nếu partition key chỉ là <code>(tenant_id, customer_id)</code>, dữ liệu sẽ tích lũy qua nhiều ngày. Nếu bucket theo tháng, một tháng hoạt động cao có thể lên gần 9 GiB logical data trước khi tính layout/index/overhead; vẫn rất lớn.

Bucket theo ngày giảm tốc độ tăng của **một** partition, nhưng ví dụ khách siêu hoạt động 293 MiB/ngày có thể vẫn quá lớn. Cần tiếp tục chia thành giờ hoặc thêm shard có kiểm soát tùy workload.

Đây chỉ là ước lượng dung lượng logic. Không nhân trực tiếp với RF để suy partition size tại một replica; RF ảnh hưởng tổng storage trên cluster, còn compression, SSTable format và overhead có thể làm số đo vật lý khác.

### 10.2. Bucket theo thời gian

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymm),
    occurred_at,
    event_id
)
~~~

Ưu điểm:

- Partition không tăng vô hạn nếu mỗi khoảng thời gian có lượng dữ liệu hữu hạn.
- Dễ triển khai retention theo bucket/TTL policy.
- Query trong một tháng chỉ định một partition.

Đổi lại, muốn lấy 30 event mới nhất **xuyên ba tháng**, Java cần truy vấn nhiều partition/tháng theo thứ tự có kiểm soát, nối/trộn kết quả dựa trên timestamp và event ID. Không viết CQL lọc bằng mỗi <code>tenant_id</code> và mong server tự quét các tháng.

### 10.3. Bucket quá nhỏ cũng có chi phí

Nếu bucket theo từng phút cho mọi khách ít hoạt động, hệ thống sẽ có rất nhiều partition nhỏ và query lịch sử phải mở nhiều partition. Bucket cần cân bằng:

- Tốc độ ghi của một entity.
- Tỷ lệ đọc mới nhất so với đọc lịch sử.
- Retention.
- Số partition mỗi request được phép truy vấn.
- Mức concurrency/hotspot.
- Chi phí compaction/repair và số partition nhỏ.

### 10.4. Thêm shard vào partition key khi cần

Một mô hình cho khách siêu nóng:

~~~sql
PRIMARY KEY (
    (tenant_id, customer_id, bucket_yyyymmdd, shard_id),
    occurred_at,
    event_id
)
~~~

<code>shard_id</code> có thể được tính ổn định từ event ID hoặc quy tắc phân tải. Nhưng query danh sách tất cả event của một khách/ngày sẽ cần fan-out tới các shard và merge-sort, làm tăng network/CPU/complexity.

**Không thêm shard để “mở rộng” mà không thiết kế đường đọc.** Mục tiêu là giảm hotspot và giới hạn partition size trong một giới hạn fan-out chấp nhận được. Với logic không cho phép bỏ sót event, phải biết chính xác tập shard cần quét.

## 11. Primary key quyết định tính đúng đắn và idempotency

Trong Cassandra, <code>INSERT</code> thường mang ngữ nghĩa upsert theo khóa: cùng primary-key tuple không tạo hai row độc lập. Đây là điểm quan trọng khi một event consumer xử lý lại.

Ví dụ:

~~~sql
INSERT INTO activity_app.activities_by_customer_month (
    tenant_id,
    customer_id,
    bucket_yyyymm,
    occurred_at,
    event_id,
    event_type,
    order_id
) VALUES (
    'tenant-a',
    'cust-01',
    202611,
    '2026-11-29T08:30:00Z',
    7b69022e-8f5b-4b64-b4e6-19248df672c9,
    'ORDER_CREATED',
    'ord-102'
);
~~~

Nếu retry **cùng key và cùng payload** với ngữ nghĩa/liveness phù hợp, row cuối có thể vẫn giống nhau. Nhưng không được tự khẳng định mọi retry Cassandra idempotent: write timestamps, TTL, increments (counter), list operations và side effects có thể thay đổi kết quả.

### 11.1. Trùng event ID nhưng khác partition key

Nếu consumer nhận cùng một event nhưng mỗi lần tính <code>bucket</code> bằng thời gian xử lý thay vì thời gian sự kiện, hai lần replay có thể ghi vào **hai partition khác nhau**. Khi đó việc <code>event_id</code> nằm trong clustering key chưa đủ để tránh duplicate trên toàn hệ.

Đúng hơn:

~~~text
partition bucket = bucketFrom(event.occurredAt)
event_id = stable ID của sự kiện gốc
tenant/customer = từ nguồn dữ liệu đã xác thực
~~~

Nếu dữ liệu nguồn cho phép sửa <code>occurredAt</code> hoặc customer, cần quy tắc migration/rewrite để giữ tính nhất quán giữa read models.

### 11.2. Đồng thời trên một row

Hai writer ghi cùng primary key với payload khác nhau dẫn đến reconciliation theo timestamp/conflict rules của Cassandra, không tự là optimistic locking. Nếu cần conditional uniqueness/state transition trên một row/partition thích hợp, đánh giá **lightweight transactions** như <code>IF NOT EXISTS</code>/<code>IF</code> và chi phí Paxos/CAS, thay vì dùng phép đọc trước rồi insert không điều kiện.

### 11.3. Không nhầm PRIMARY KEY với UNIQUE ở mọi bảng

<code>PRIMARY KEY (event_id)</code> bảo vệ identity trong **bảng đó** theo semantics Cassandra. Nó không tạo ràng buộc duy nhất event ID trên những bảng projection khác; Cassandra cũng không có cơ chế foreign key giữa các bảng như RDBMS. Các invariant xuyên bảng phải được thiết kế ở tầng ownership/workflow phù hợp.

## 12. CQL truy vấn đúng partition key

Với bảng <code>activities_by_customer_month</code>, một query hiệu quả thường cung cấp đầy đủ partition key:

~~~sql
SELECT occurred_at, event_id, event_type, order_id
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
LIMIT ?;
~~~

Để lấy một event cụ thể trong partition, tiếp tục ràng buộc clustering keys:

~~~sql
SELECT event_type, order_id, payload_json
FROM activity_app.activities_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_yyyymm = ?
  AND occurred_at = ?
  AND event_id = ?;
~~~

Phải dùng đúng datatype trong prepared statement: bucket là <code>int</code>, timestamp là <code>timestamp</code>, event ID là <code>uuid</code>. Không biến tất cả thành chuỗi rồi kỳ vọng Cassandra tự ép kiểu cho mọi command.

### 12.1. Truy vấn không hợp partition key

Ví dụ sai với access pattern hiện tại:

~~~sql
-- Không cung cấp đủ partition key nên không phải đường
-- đọc định tuyến một partition như yêu cầu.
SELECT * FROM activity_app.activities_by_customer_month
WHERE event_type = 'PAYMENT_OK';

-- Chỉ cung cấp tenant không đủ ba thành phần
-- của composite partition key.
SELECT * FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a';
~~~

Cassandra có thể từ chối các truy vấn kiểu này hoặc đòi cơ chế index/filtering đặc biệt. Không thêm <code>ALLOW FILTERING</code> để biến chúng thành API production mà không xem xét quy mô và phương án dữ liệu phù hợp.

### 12.2. Range trên clustering và ràng buộc thứ tự

Một query có partition key đầy đủ và range trên clustering column đầu thường phù hợp:

~~~sql
SELECT occurred_at, event_id, event_type
FROM activity_app.activities_by_customer_month
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'cust-01'
  AND bucket_yyyymm = 202611
  AND occurred_at >= '2026-11-20T00:00:00Z'
  AND occurred_at < '2026-12-01T00:00:00Z'
LIMIT 100;
~~~

Các ràng buộc với nhiều clustering columns tuân theo thứ tự khóa, kiểu điều kiện equality/range và giới hạn CQL. Không được giả định có thể viết bất kỳ tổ hợp filter nào trên clustering columns mà vẫn giữ một truy vấn hiệu quả.

### 12.3. Vì sao không SELECT * trong endpoint?

Một row có <code>payload_json</code> lớn, field bổ sung hoặc dữ liệu nhạy cảm. <code>SELECT *</code> khiến Java tải nhiều hơn mức cần thiết; thay bằng danh sách cột và phân trang theo nhu cầu. Projection CQL không làm server đọc miễn phí nhưng giúp giảm payload và deserialize khi không cần mọi field.

### 12.4. CQL ORDER BY không phải global sort

<code>ORDER BY</code> trong Cassandra được thiết kế xoay quanh clustering order bên trong partition khi đáp ứng các ràng buộc. Yêu cầu “tất cả events của toàn cluster mới nhất đầu tiên” không thể chỉ thêm <code>ORDER BY occurred_at DESC</code> trên bảng bất kỳ và mong kết quả có cùng chi phí như sort một partition. Thiết kế read model phù hợp hoặc dùng pipeline phân tích chuyên dụng.

## 13. Java CqlSession: kết nối và quản lý vòng đời

Ứng dụng Java nên dùng **Apache Cassandra Java Driver 4.x** với package API <code>com.datastax.oss.driver.api</code> trong ví dụ dưới đây. Tên nhà phát hành/artifact và nhánh hỗ trợ có thể thay đổi theo dự án, bản server hoặc môi trường quản lý; phải xác nhận compatibility ở thời điểm triển khai.

Maven minh họa:

~~~xml
<dependency>
    <groupId>com.datastax.oss</groupId>
    <artifactId>java-driver-core</artifactId>
    <version>4.17.0</version>
</dependency>
~~~

Version này là **ví dụ thuộc dòng 4.x**, không được hiểu là phiên bản mới nhất. Kiểm tra dependency management, driver compatible với Cassandra server, JDK và các yêu cầu security của tổ chức trước khi chọn.

### 13.1. Tạo CqlSession

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class CassandraHello {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build()) {

            session.execute(
                "SELECT release_version FROM system.local")
                .forEach(row -> System.out.println(
                    row.getString("release_version")));
        }
    }
}
~~~

Đối với production, host/port, local datacenter, auth provider, TLS và các tham số driver được quản lý bằng cấu hình an toàn, không hard-code. <code>withLocalDatacenter("dc1")</code> phải đúng tên DC thực; đặt sai có thể gây không chọn được node phù hợp hoặc routing sai.

<code>CqlSession</code> được thiết kế để **dùng chung qua nhiều thread**, quản lý pool và metadata về topology. Không tạo một session mới cho từng HTTP request; việc khởi tạo thường tốn handshake, discovery và kết nối tới các node.

### 13.2. Bean CqlSession trong Spring

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.net.InetSocketAddress;

@Configuration
public class CassandraConfiguration {

    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("activity_app")
                .build();
    }
}
~~~

Trong dự án thực, externalize properties và security config. Nếu dùng **Spring Data Cassandra/Spring Boot Cassandra auto-configuration**, không khai báo thêm CqlSession tùy tiện khi framework đã tạo session; có thể có hai pool, hai cấu hình DC khác nhau hoặc bean injection mơ hồ. Tách ownership rõ: Spring đóng bean một lần lúc shutdown, repository không gọi <code>session.close()</code> sau thao tác.

### 13.3. Driver không tự tạo transaction MongoDB hay Redis

Một <code>CqlSession</code> chỉ quản lý kết nối/query Cassandra. Nó không chia sẻ transaction với MongoDB <code>MongoClient</code>, Lettuce RedisClient hay Neo4j Driver. Nếu Java service ghi nhiều kho, cần phân định source of truth, outbox/eventual synchronization, idempotency và reconciliation.

## 14. Prepared statements: ghi đúng composite partition key

Chuẩn bị INSERT CQL một lần và dùng lại prepared statement; không ghép string chứa giá trị người dùng:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

import java.time.Instant;
import java.util.UUID;

PreparedStatement insert = session.prepare(
    "INSERT INTO activity_app.activities_by_customer_month " +
    "(tenant_id, customer_id, bucket_yyyymm, " +
    "occurred_at, event_id, event_type, order_id, payload_json) " +
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)");

BoundStatement statement = insert.bind(
        "tenant-a",
        "cust-01",
        202611,
        Instant.parse("2026-11-29T08:30:00Z"),
        UUID.fromString("7b69022e-8f5b-4b64-b4e6-19248df672c9"),
        "ORDER_CREATED",
        "ord-102",
        "{\"source\":\"orders\"}")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
~~~

Ví dụ này giả định keyspace <code>activity_app</code> có <code>RF=3</code> trong DC địa phương đang hoạt động bình thường; <code>LOCAL_QUORUM</code> ở một Cassandra dev node với RF=1 được cấu hình riêng không mang cùng ý nghĩa khả dụng.

### 14.1. Bound values đúng datatype

| CQL type | Java Driver API 4.x thường dùng | Chú ý |
|---|---|---|
| <code>text</code> | <code>String</code> | Encoding UTF-8, chuẩn hóa key |
| <code>int</code> | <code>int</code>/<code>Integer</code> | Bucket YYYYMM đúng công thức |
| <code>bigint</code> | <code>long</code>/<code>Long</code> | Tránh overflow và type mismatch |
| <code>timestamp</code> | <code>Instant</code> | Precision ms, quy tắc UTC |
| <code>uuid</code> | <code>UUID</code> | Giữ stable ID khi retry |
| <code>timeuuid</code> | <code>UUID</code> có UUID version 1 phù hợp | Không giả định UUID v4 là timeuuid |
| <code>boolean</code> | <code>boolean</code> | Xử lý null với boxed type |
| <code>blob</code> | <code>ByteBuffer</code> | Không biến binary thành string tùy ý |

Prepared statements giúp driver biết schema/bind marker và có thể hỗ trợ token-aware routing khi xác định được routing key từ những thành phần partition key. Không suy “prepared = mọi query nhanh” nếu CQL vẫn truy cập partition quá rộng hoặc thiếu khóa định tuyến.

### 14.2. Tính bucket một cách xác định

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.YearMonth;

static int monthBucket(Instant occurredAt) {
    YearMonth month = YearMonth.from(
            occurredAt.atZone(ZoneOffset.UTC));

    return month.getYear() * 100
            + month.getMonthValue();
}
~~~

Nên dùng **thời điểm sự kiện từ nguồn** thay vì <code>Instant.now()</code> ở consumer, để retry/replay không đổi partition key. Nếu nghiệp vụ dùng ngày địa phương theo một timezone, hãy xác định zone và hợp đồng rõ ràng, không ngầm dùng timezone của JVM.

### 14.3. Khóa chính không được thiếu/null

Mỗi thành phần primary key phải được cung cấp hợp lệ theo quy tắc Cassandra. Không thiết kế một partition key gồm field tùy chọn thường xuyên null. Với dữ liệu thiếu tenant/customer hoặc timestamp, cần validation/sơ đồ fallback riêng ở application; nếu không, thao tác ghi có thể thất bại.

### 14.4. Tại sao không nối SQL string?

Sai:

~~~java
// Không làm: dữ liệu người dùng trở thành một phần CQL.
String cql = "SELECT * FROM activity_app.activities_by_customer_month "
        + "WHERE customer_id = '" + userInput + "'";
~~~

Ngoài rủi ro injection/escaping, query này còn thiếu partition key. Dùng prepared statement và whitelist mọi field/operator do ứng dụng quyết định. Bind marker dùng cho **giá trị**, không phải thay thế tùy ý tên table, tên column hay mệnh đề CQL.

## 15. Java: đọc một partition theo thứ tự clustering

Prepared SELECT:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement recent = session.prepare(
    "SELECT occurred_at, event_id, event_type, order_id " +
    "FROM activity_app.activities_by_customer_month " +
    "WHERE tenant_id = ? AND customer_id = ? " +
    "AND bucket_yyyymm = ? LIMIT ?");
~~~

Thực thi:

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

BoundStatement bound = recent.bind(
        "tenant-a", "cust-01", 202611, 30)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM);

ResultSet rows = session.execute(bound);

for (Row row : rows) {
    System.out.println(
        row.getInstant("occurred_at") + " " +
        row.getUuid("event_id") + " " +
        row.getString("event_type"));
}
~~~

Vì bảng có <code>CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)</code>, truy vấn trong một partition có thể tận dụng thứ tự đã định, không cần Java tải mọi event rồi sort.

**Lưu ý:** <code>ResultSet</code> synchronous có thể fetch thêm page khi duyệt tiếp tùy driver/paging. Không đổ nhiều triệu row vào một List nếu endpoint chỉ cần 30 row. <code>LIMIT 30</code> và projection giúp giới hạn đường đọc theo use case.

### 15.1. Tại sao không quét các bucket tự động?

<code>monthBucket</code> là thành phần partition key. Java muốn đọc 30 event xuyên tháng phải biết bucket nào cần thử. Một chiến lược đơn giản:

1. Truy vấn bucket tháng hiện tại, mới nhất trước.
2. Nếu chưa đủ 30, truy vấn tháng trước.
3. Dừng khi đủ 30 hoặc đạt giới hạn số bucket/retention.
4. Nếu fan-out song song, merge-sort theo <code>occurred_at, event_id</code> ổn định.
5. Thiết kế response cursor chứa bucket và vị trí thích hợp để tiếp tục trang.

Không thể chỉ thêm <code>WHERE bucket_yyyymm >= 202601</code> mà thiếu các phần còn lại của composite partition key rồi kỳ vọng một truy vấn partition-local tự xuất hiện.

### 15.2. Multi-bucket query và giới hạn công suất

Truy vấn 24 tháng cho mỗi request có thể tạo 24 partition reads, chưa kể retry và nhiều shards. Hãy định nghĩa rõ:

- Số bucket tối đa cho một API call.
- Khoảng thời gian được sản phẩm hỗ trợ.
- Độ trễ p95/p99 khi bucket rỗng.
- Giá trị của precomputed timeline hoặc summary table cho use case liên tục.
- Cách xử lý sự kiện đến muộn thuộc bucket cũ.

Nếu người dùng cần analytics trên toàn bộ lịch sử/tenant, có thể tách sang workload phân tích thay vì biến Cassandra query-path thành full scan.

## 16. Java paging: page size khác LIMIT và cursor

Trong Cassandra Java Driver, **page size** thường điều khiển số row fetch mỗi trang từ server, còn CQL <code>LIMIT</code> giới hạn tổng số row được xét trả theo truy vấn.

~~~java
BoundStatement query = recent.bind(
        "tenant-a", "cust-01", 202611, 100)
    .setPageSize(25);

ResultSet results = session.execute(query);

// Lấy các row theo stream/paging phù hợp; việc duyệt hết
// ResultSet có thể kích hoạt thêm request đến server.
for (Row row : results) {
    // Xử lý một row; dừng khi đã đủ nhu cầu.
}
~~~

Ví dụ trên chỉ minh họa hai mức giới hạn, không đưa ra một cách lưu paging state đầy đủ cho API. Khi xây cursor API, cần dùng paging-state interface/codec của driver phiên bản tương ứng, xác thực token và gắn nó với **cùng statement, cùng bind values, cùng policy**; không nhận paging state không tin cậy rồi dùng cho một truy vấn khác.

### 16.1. Paging state không phải snapshot dữ liệu bất biến

Khi có insert/update/delete giữa các trang, kết quả có thể thay đổi theo consistency level, timestamp, tombstone và semantics của driver. Không tự hứa “đúng một ảnh chụp nhất quán” chỉ vì có paging state. Nếu yêu cầu tính đầy đủ tuyệt đối, cần xác định watermark, upper-bound timestamp, reconciliation hoặc lưu danh sách ID theo workflow phù hợp.

### 16.2. Không đếm toàn bộ collection để tạo Page.total

Khác nhiều RDBMS, Cassandra không tối ưu truy vấn COUNT(*) trên toàn bộ bảng theo kỳ vọng thông thường. Nó có thể phải quét một lượng lớn dữ liệu, đặc biệt không có partition restriction. Với infinite scroll, dùng <code>hasNext</code>/paging state; nếu cần total count, cân nhắc bảng đếm riêng, precomputed aggregation hoặc một hệ thống phân tích thích hợp.

## 17. Java async và batch requests có kiểm soát

Java Driver 4.x có API async như <code>executeAsync()</code> trả <code>CompletionStage&lt;AsyncResultSet&gt;</code> trong những ngữ cảnh phù hợp. Async không tự làm query nhanh hơn nếu Cassandra đang nóng hoặc có quá nhiều fan-out. Khi quét nhiều bucket/shard:

- Giới hạn số request in-flight bằng semaphore/concurrency budget.
- Dùng deadline tổng thay vì chờ vô hạn.
- Không block event loop của driver bằng xử lý business nặng.
- Hủy/bỏ qua kết quả không còn cần theo semantics driver.
- Theo dõi overloaded coordinator, timeout và p99.

Mẫu phân biệt đường gọi:

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;

CompletionStage<AsyncResultSet> pending =
        session.executeAsync(bound);
~~~

Không coi returned future là kết quả đã sẵn sàng. Nếu compose nhiều futures, cần khống chế concurrency và giữ đủ thông tin correlation để phát hiện partial failure.

### 17.1. Cassandra BATCH không phải công cụ tăng tốc mọi ghi

CQL có batch statements, nhưng **logged batch nhiều partition** thường làm tăng coordination overhead; không giống bulk insert nhanh tùy ý. Batch cùng partition có use case riêng, logged batch giúp tính nguyên tử về mặt phân phối batch theo guarantees của Cassandra ở phạm vi được hỗ trợ, nhưng **không cung cấp full isolation như SQL ACID transaction đa row/partition**.

Nếu muốn ghi hàng trăm nghìn sự kiện độc lập, thường cần prepared statement + bounded asynchronous concurrency hoặc batch theo policy cụ thể, không gộp tất cả vào một logged batch khổng lồ.

## 18. Consistency level theo RF và truy vấn của ứng dụng

Với RF=3 trong một DC, các mức như sau:

| Consistency Level | Ngữ nghĩa giản lược | Trade-off |
|---|---|---|
| <code>ONE</code> | Một replica phù hợp xác nhận | Tính sẵn sàng/latency có thể thuận lợi; dễ đọc stale hơn |
| <code>LOCAL_ONE</code> | Một replica ở local DC | Hữu ích với multi-DC để giữ đường đọc/ghi local |
| <code>LOCAL_QUORUM</code> | Đa số replica của local DC (RF=3 → 2) | Cân bằng safety/availability theo failure model |
| <code>QUORUM</code> | Quorum tính theo phạm vi replication liên quan | Có thể ảnh hưởng cross-DC latency trong cluster nhiều DC |
| <code>ALL</code> | Tất cả replica theo scope có liên quan phải xác nhận | Ít chịu được replica unavailable |
| <code>SERIAL</code>/<code>LOCAL_SERIAL</code> | Dùng trong pha serial/LWT theo cơ chế hỗ trợ | Không phải thay thế cho mọi normal read/write CL |

**RF=3 không có nghĩa mọi request chờ 3 replicas.** Driver/CQL có thể chỉ định CL cho từng statement hoặc execution profile, và policy phải tương ứng business requirement.

### 18.1. Công thức quorum và điều kiện giới hạn

Trong nhiều bài toán cùng phạm vi replication, trực giác quorum là:

\[
R + W > RF
\]

Trong đó R/W là số replica yêu cầu xác nhận đọc/ghi và RF là số bản sao. Với RF=3, <code>R=2, W=2</code> thỏa overlap quorum. Tuy nhiên không nên biến công thức thành lời hứa **linearizability tuyệt đối** trong mọi trường hợp, vì Cassandra dùng last-write-wins timestamp, concurrent writes, read repair/replica health và cơ chế LWT cho các yêu cầu CAS có semantics khác. Cần chọn CL theo nghiệp vụ và kiểm thử race/partition thực.

### 18.2. CL không quyết định thời điểm fsync cục bộ

Cassandra có commit log và chế độ đồng bộ log như periodic/batch tùy phiên bản/config. <code>LOCAL_QUORUM</code> định nghĩa số replica cần ACK, **không trực tiếp bảo đảm hai replica đã fsync xuống thiết bị lưu trữ**. Với RPO rất nghiêm ngặt, đánh giá cả commitlog_sync, replication placement, backup và fault-injection test.

### 18.3. Không cứng hóa LOCAL_QUORUM cho mọi request

Một projection có thể replay từ nguồn chính có yêu cầu khác với dữ liệu gốc không thể tái tạo. Với read model eventual, <code>LOCAL_ONE</code> hoặc cấu hình khác có thể hợp nếu sản phẩm chấp nhận stale; với dữ liệu quan trọng hơn, quorum có thể phù hợp. Cân nhắc fault tolerance, độ trễ và workload, không chọn theo câu thần chú “quorum luôn đúng”.

## 19. Write path: commit log, memtable và SSTable

Sơ đồ logic:

~~~mermaid
flowchart TD
    A["Write đến replica"] --> B["Commit log"]
    A --> C["Memtable"]
    B --> D["Crash recovery nếu cần"]
    C --> E["Flush"]
    E --> F["SSTable bất biến"]
    F --> G["Compaction và cleanup"]
~~~

Cassandra thường ghi mutation vào commit log và memtable; sau đó memtable được flush thành SSTable. Quá trình compaction tổ chức lại SSTables và xử lý dữ liệu lỗi thời/tombstone theo điều kiện an toàn.

**Không diễn giải** rằng việc lệnh CQL đã ACK có nghĩa ngay tức khắc mọi SSTable đã được flush. Ngược lại, chưa flush SSTable không nhất thiết dữ liệu bị mất nếu commit log/replica có thể phục hồi theo cấu hình.

### 19.1. Commit log sync thuộc cấu hình server

Driver Java không trực tiếp đổi <code>commitlog_sync</code> hoặc storage barrier cho từng request thông thường. Nếu cần tuyên bố một độ bền cụ thể sau power loss, phải kiểm tra server configuration, thiết bị lưu trữ và replication/failover, không suy từ <code>session.execute()</code> thành công.

### 19.2. Compaction khác backup

Compaction có thể gộp SSTables và giảm dữ liệu không còn hợp lệ; nó không tạo backup độc lập chống xóa nhầm hoặc lỗi toàn cluster. Snapshot, incremental backup/archive và restore drill cần thiết nếu dữ liệu không thể dựng lại từ nguồn.

### 19.3. Hành vi ghi là upsert, không giống INSERT chỉ thêm

Khi ghi cùng primary key, các field có thể được thay đổi theo timestamp/conflict rules. Cassandra không có foreign key/unique constraint trên các business fields khác ngoài primary-key logic theo kiểu quan hệ. Bất biến nghiệp vụ cần thiết kế cẩn thận với LWT hoặc nguồn dữ liệu authoritative phù hợp.

## 20. TTL, DELETE và tombstone

Cassandra hỗ trợ TTL để tự hết hạn dữ liệu theo thời gian. Ví dụ minh họa:

~~~sql
INSERT INTO activity_app.activities_by_customer_month (
    tenant_id, customer_id, bucket_yyyymm,
    occurred_at, event_id, event_type
) VALUES (
    'tenant-a', 'cust-01', 202611,
    '2026-11-29T08:30:00Z',
    7b69022e-8f5b-4b64-b4e6-19248df672c9,
    'ORDER_CREATED'
) USING TTL 2592000;
~~~

<code>2592000</code> là khoảng 30 ngày tính theo giây, không phải “một tháng lịch” theo múi giờ. TTL áp dụng theo semantics của write/cell, có thể làm các field hết hạn khác thời điểm nếu viết lại không đồng nhất. Cassandra dùng **tombstone** để biểu diễn dữ liệu đã bị xóa/hết hạn sao cho xóa được hội tụ qua replicas.

### 20.1. Tombstone không biến mất tức thời

Tombstone phải được giữ/lan truyền phù hợp cho tới khi Cassandra có thể loại bỏ theo cơ chế compaction và những điều kiện an toàn. Chạy DELETE hoặc TTL nhiều không có nghĩa disk sẽ trống ngay.

Trong partition có rất nhiều tombstone, query có thể phải đi qua nhiều marker, tăng chi phí đọc và gây cảnh báo/tác động latency. Hãy đo <code>tombstone scans</code>, partition sizes, GC grace/repair status và compaction metrics theo version.

### 20.2. gc_grace_seconds không chỉ là “thời gian chờ dọn”

Tham số như <code>gc_grace_seconds</code> liên quan khả năng giữ tombstone đủ lâu để replica đã offline không hồi sinh dữ liệu bị xóa trong những tình huống nhất định. Rút ngắn tùy tiện để tiết kiệm disk có thể gây rủi ro **zombie data** nếu repair/failure model không được kiểm soát.

### 20.3. TTL không thay kiểm tra quyền truy cập hết hạn

Nếu Cassandra giữ token/session với expiry, ứng dụng cần logic expiry và authorization rõ ràng. TTL/compaction là cơ chế vòng đời dữ liệu; không tự thay điều kiện thời điểm API phải từ chối token. Ngoài ra backup và những read models khác có thể giữ dữ liệu lâu hơn TTL của một bảng.

### 20.4. Bucket và retention

Nếu lịch sử chỉ cần 90 ngày, một mô hình bucket theo ngày/tháng có thể hỗ trợ retention và truy vấn lịch sử rõ ràng. Nhưng nếu application chỉ dùng TTL mà để mọi event cùng partition key không giới hạn, partition có thể chứa nhiều tombstone và gây chi phí lớn. Thực tế phải cân bằng TTL, bucket, row sizes, repair/compaction và dữ liệu sống.

## 21. LWT và tính duy nhất: khi nào cần IF NOT EXISTS?

Với một event ID được coi là nguồn định danh:

~~~sql
INSERT INTO activity_app.events_by_id (
    event_id, tenant_id, event_type
) VALUES (
    7b69022e-8f5b-4b64-b4e6-19248df672c9,
    'tenant-a',
    'ORDER_CREATED'
) IF NOT EXISTS;
~~~

<code>IF NOT EXISTS</code> sử dụng cơ chế conditional update/LWT khi được hỗ trợ và có chi phí khác regular write. Nó giúp thực hiện điều kiện “chưa tồn tại” với ngữ nghĩa của Cassandra đối với một row/partition thích hợp, nhưng không tự đảm bảo tính duy nhất event ID trên **mọi bảng projection**, và không rollback side effects ngoài Cassandra.

Với prepared LWT trong Java:

~~~java
PreparedStatement createOnce = session.prepare(
    "INSERT INTO activity_app.events_by_id " +
    "(event_id, tenant_id, event_type) " +
    "VALUES (?, ?, ?) IF NOT EXISTS");

boolean applied = session.execute(
        createOnce.bind(eventId, tenantId, eventType))
    .wasApplied();
~~~

<code>applied=false</code> nghĩa điều kiện chưa được thỏa theo kết quả server, không nhất thiết là lỗi kết nối. Nếu timeout, caller vẫn cần phân biệt **unknown outcome**; không tự khẳng định LWT đã hoặc chưa xảy ra mà thiếu đối soát.

### 21.1. Không áp LWT cho mọi event chỉ để “an toàn”

LWT tốn thêm coordination/round trips so với regular write. Nếu event projection có stable primary key và replay cùng nội dung là an toàn, regular idempotent upsert có thể phù hợp hơn. Nếu cần compare-and-set thực sự trên một bản ghi, LWT có thể chính đáng; hãy đo dưới concurrency thực tế.

### 21.2. LWT không cung cấp foreign key

Cassandra không kiểm tra rằng <code>order_id</code> trong activities có tồn tại trong MongoDB. Nếu yêu cầu tham chiếu giữa các kho, ứng dụng phải thiết kế ownership, validation và reconciliation theo workflow nghiệp vụ.

## 22. Secondary indexes, SAI và ALLOW FILTERING

Cassandra có những công cụ truy vấn ngoài primary key như secondary indexes và **Storage-Attached Indexing (SAI)** trên các phiên bản/distributions hỗ trợ. Tuy nhiên:

- Chúng không thay được việc lựa chọn partition key cho đường đọc phổ biến.
- Hiệu quả phụ thuộc cardinality, selectivity, phân bố dữ liệu, điều kiện phối hợp, số node, phiên bản.
- Không mặc định index trả dữ liệu theo một global order mong muốn.
- Index hỗ trợ một loại filter không tự giải quyết scan/hotspot/partition lớn.

### 22.1. Vì sao ALLOW FILTERING thường là dấu hiệu cần xem lại schema?

~~~sql
-- Ví dụ một đường đọc đáng nghi trên bảng partitioned by customer.
SELECT *
FROM activity_app.activities_by_customer_month
WHERE event_type = 'PAYMENT_OK'
ALLOW FILTERING;
~~~

Dù CQL có thể cho phép một số câu lọc kiểu này, việc lọc mà không có partition restriction phù hợp có thể tốn công trên nhiều partition/node và không có latency có thể dự đoán khi bảng lớn. Đừng chỉ thêm <code>ALLOW FILTERING</code> cho query đang bị Cassandra từ chối, rồi coi là đã tối ưu.

Trong những trường hợp tập dữ liệu nhỏ, truy vấn quản trị giới hạn hoặc phân tích đặc biệt, filtering có thể được cân nhắc với số liệu cụ thể; nhưng API online tải cao thường cần thiết kế lại read model hoặc index phù hợp.

### 22.2. Một read model riêng cho event_type

Nếu nghiệp vụ thường xuyên hỏi “50 sự kiện PAYMENT_OK mới nhất của tenant theo ngày”, thiết kế bảng khác:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.activities_by_type_day (
    tenant_id text,
    event_type text,
    bucket_yyyymmdd int,
    occurred_at timestamp,
    event_id uuid,
    customer_id text,
    order_id text,
    PRIMARY KEY (
        (tenant_id, event_type, bucket_yyyymmdd),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id DESC
);
~~~

Tuy nhiên **tenant/type/day** có thể vẫn là một partition quá nóng nếu tenant có hàng triệu payment event/ngày. Có thể thêm <code>shard_id</code> theo event ID, đổi lại fan-out trên read. Phải làm bài tính sizing trước khi chốt.

## 23. Static columns, collections và kiểu dữ liệu

Cassandra hỗ trợ **static columns** dùng chung cho các row thuộc cùng partition, trong những schema có clustering columns. Chúng phù hợp một số dữ liệu thực sự gắn với partition, ví dụ metadata của bucket; không nên dùng như global configuration table nếu các partition độc lập.

Ví dụ:

~~~sql
CREATE TABLE IF NOT EXISTS activity_app.customer_events_static_demo (
    tenant_id text,
    customer_id text,
    bucket_yyyymm int,
    occurred_at timestamp,
    event_id uuid,
    bucket_label text static,
    event_type text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_yyyymm),
        occurred_at, event_id
    )
);
~~~

<code>bucket_label</code> được lưu ở phạm vi partition, không phải mỗi clustering row. Nếu nhiều writer cập nhật metadata khác nhau trên cùng partition, cần hiểu conflict/timestamp behavior.

### 23.1. Collections trong wide-column table

Cassandra có kiểu <code>list</code>, <code>set</code>, <code>map</code>, UDT và các kiểu khác. Nhưng một collection lớn tăng không giới hạn có thể gây vấn đề về read/write/cell/tombstone. Nếu cần truy vấn từng sự kiện độc lập và phân trang, thường tốt hơn lưu **nhiều row clustering** trong một partition giới hạn, không nhồi mọi event thành một <code>list&lt;frozen&lt;...&gt;&gt;</code> trên một row.

### 23.2. Regular columns linh hoạt nhưng không có arbitrary query

Thêm <code>event_type text</code> hoặc <code>order_id text</code> không tự làm <code>WHERE event_type = ?</code> thành đường truy cập hiệu quả. CQL schema cho biết kiểu dữ liệu; **primary key và access pattern** quyết định đường đọc chủ đạo. Đó là điểm phân biệt với tư duy “thêm cột rồi để optimizer xử lý”.

## 24. Schema migration và vận hành keyspace

### 24.1. Không sửa partition key tại chỗ một cách ngây thơ

Thay đổi từ <code>PRIMARY KEY ((tenant, customer), occurred_at)</code> sang <code>((tenant,customer,bucket),occurred_at,event_id)</code> không đơn giản như thêm một non-key column. Partition key quyết định token/placement; muốn thay thường phải tạo **bảng mới**, backfill/replay dữ liệu, chuyển dual-write/read hoặc migration theo kế hoạch, rồi retire bảng cũ.

Một migration an toàn:

1. Mô tả access pattern hiện tại và giới hạn partition.
2. Tạo bảng mới theo schema mục tiêu.
3. Xác định nguồn sự thật, lịch sử event/backfill và cách tính bucket ổn định.
4. Ghi event mới vào read model mới với idempotency key.
5. Backfill lịch sử theo bounded concurrency và checkpoint.
6. So số event/checksum/version theo tenant/bucket.
7. Chuyển read traffic có canary/rollback.
8. Chỉ bỏ bảng cũ khi được phép, đã có backup và xác minh retention.

### 24.2. Keyspace RF change cũng là thay đổi vận hành

Tăng RF hoặc thêm DC ảnh hưởng replica placement và yêu cầu streaming/repair phù hợp. Không coi lệnh <code>ALTER KEYSPACE</code> thành công là dữ liệu lịch sử đã tự có đủ bản sao bền vững tại mọi node. Phải phối hợp đội vận hành và xác minh topology/repair.

### 24.3. TTL/index/compaction không chỉ là schema text

Thay <code>default_time_to_live</code>, index hoặc compaction strategy có thể tạo tải, ảnh hưởng lượng tombstone và storage. Cần đo trên dữ liệu đại diện, có rollback plan và chú ý dữ liệu cũ không nhất thiết tuân theo TTL/schema mới như dữ liệu mới.

### 24.4. Không chạy DDL từ mọi HTTP request

<code>CREATE KEYSPACE</code>, <code>CREATE TABLE</code> hoặc schema migration nên thuộc một quy trình có owner/đường triển khai rõ, không để hàng trăm Java pods tự đổi schema khi autoscale. CQL driver có schema agreement/metadata và retry behavior riêng; hãy kiểm chứng trạng thái schema trước khi đưa traffic có phụ thuộc bảng mới.

## 25. Quan sát và chẩn đoán partition nóng / truy vấn tệ

| Dấu hiệu | Nguyên nhân đáng kiểm tra | Hướng xử lý |
|---|---|---|
| P99 tăng trên một customer | Partition nóng, nhiều row/bucket hoặc tombstone | Đo partition size/hot keys, cân nhắc bucket/shard |
| Query bị từ chối thiếu partition key | WHERE không hợp primary key | Thiết kế read model khác hoặc index có điều kiện |
| Quét hàng triệu row để lấy 20 | Không có limit/partition restriction, payload lớn | Filter partition-local, clustering range và limit |
| Nhiều timeout LOCAL_QUORUM | Replica unavailable, load/latency, placement | Kiểm tra RF/topology, read/write latency, GC/disk |
| Dung lượng disk tăng khi TTL | Tombstones, compaction lag, write amplification | Quan sát tombstone/compaction, điều chỉnh lifecycle |
| Event bị ghi đè | Primary key thiếu event ID/tie-breaker | Thiết kế row identity ổn định |
| Event trùng giữa các bucket | Bucket tính theo processing time mỗi lần retry | Bucket từ event time bất biến |
| Query theo type không hiệu quả | type là regular column, không có access path | Bảng theo type/day hoặc SAI nếu phù hợp |
| Sự kiện đến muộn không hiện trong trang hiện tại | Event có event time thuộc bucket trước | Định nghĩa late-arrival handling và window |
| Tổng số event sai so với source | Partial writes/failed consumers/retention | Reconciliation theo stable event IDs/checkpoints |

Cassandra có các công cụ quan sát như <code>nodetool</code>, metrics/JMX, tracing và system tables tùy version. Cần dùng đúng công cụ server đang vận hành, tránh kết luận từ một metric duy nhất. Tracing có chi phí; không bật tracing mọi request production mà thiếu kiểm soát.

### 25.1. Không có một EXPLAIN SQL tương đương mọi RDBMS

Cassandra không có giao diện explain plan SQL truyền thống luôn cho ra đầy đủ optimizer plan như một số RDBMS. Đừng viết bài test “CQL EXPLAIN” giả định lệnh đó được hỗ trợ giống MongoDB <code>explain()</code>. Thay vào đó, phân tích schema/primary-key restrictions, Cassandra tracing/metrics, query latency, coordinator/replica load, partition sampling và kết quả query trên workload thực.

### 25.2. Quan sát token-aware routing

Prepared statements có đủ partition-key bind markers thường giúp driver xác định routing key, từ đó lựa chọn coordinator token-aware khi chính sách driver/topology cho phép. Không bảo đảm mỗi request luôn đi đúng một replica như direct TCP single-host: driver cân nhắc DC, node health, load balancing và failover.

### 25.3. Backup và repair độc lập với CQL session

Driver đọc/ghi thành công không chứng minh cluster đã được repair định kỳ, backup có thể restore hoặc các bản sao cùng ở failure domain độc lập. Vận hành cần runbook cho node replacement, repair, snapshot/restore, compaction, tombstones và health của DC.

## 26. Các anti-pattern phổ biến

| Anti-pattern | Vì sao nguy hiểm | Cách thiết kế khác |
|---|---|---|
| Dùng tenant_id làm partition key duy nhất | Một tenant lớn tạo partition cực nóng/lớn | Composite key tenant+entity+bucket |
| Không có bucket cho lịch sử vô hạn | Partition tăng mãi | Time bucket và retention |
| Bucket cực nhỏ cho mọi tenant ít hoạt động | Quá nhiều partition và fan-out đọc | Tính bucket theo volume/query shape |
| Thêm shard mà không có merge strategy | Query fan-out phức tạp, bỏ sót kết quả | Shard deterministic và cursor/merge có giới hạn |
| PRIMARY KEY thiếu event ID | Event trùng timestamp bị ghi cùng row | Stable event ID clustering |
| Dùng processing timestamp để tính bucket | Retry ghi sang partition khác | Dùng immutable event time |
| WHERE không có partition key rồi thêm ALLOW FILTERING | Scan phân tán không kiểm soát | Bảng read-model đúng access pattern |
| Mong ORDER BY trên regular column | Không hợp clustering order/ràng buộc CQL | Bảng có clustering phù hợp |
| Dùng SELECT * và tải toàn partition | Network/JVM phình to | Projection/limit/paging |
| Dùng logged batch cho tất cả writes | Tăng coordination, không là bulk-performance trick | Bounded async writes, batch theo use case |
| Tưởng RF=3 nghĩa ACK cả 3 replica | RF khác CL | Chọn CL theo failure model |
| Tưởng LOCAL_QUORUM tương đương fsync | Replica count khác local durability | Kiểm tra commitlog_sync/storage |
| Giảm gc_grace_seconds chỉ để dọn disk nhanh | Rủi ro hồi sinh dữ liệu xóa | Repair/lifecycle/compaction plan |
| Dùng LWT cho mọi event không cần CAS | Tăng latency và coordination | Stable-key idempotent writes khi đủ |
| Một CqlSession mỗi request | Pool/metadata/handshake overhead | Singleton session theo app lifecycle |
| Ghép CQL string từ input | Injection, lỗi kiểu, query không hợp key | Prepared statements |
| Xem Cassandra write và Redis cache cùng transaction | Không có atomicity tự nhiên | Outbox + idempotent projections |

## 27. Bài tập thực hành: hoạt động đơn hàng có partition hợp lý

**Bối cảnh:** Java Order Service giữ đơn hàng trong MongoDB; Cassandra là read model cho lịch sử hoạt động, Redis là cache và Neo4j là graph quan hệ. Mỗi event có <code>eventId</code>, <code>tenantId</code>, <code>customerId</code>, <code>orderId</code>, <code>occurredAt</code> và <code>eventType</code>.

### Phần A — Thiết kế keyspace

1. Định nghĩa keyspace cho môi trường test một DC và giải thích replication factor phù hợp **số node thực có**.
2. Định nghĩa keyspace production hai DC, mỗi DC RF3 và giải thích LOCAL_QUORUM, LOCAL_ONE, repair/placement.
3. Phân biệt <code>durable_writes</code>, RF, CL, commitlog sync và backup.
4. Nêu rõ một DC Cassandra trong topology không mặc định đồng nghĩa một cloud AZ.

### Phần B — Thiết kế table

Tạo các read models:

~~~text
activities_by_customer_month:
  partition = tenant + customer + yyyymm
  clustering = occurred_at DESC, event_id DESC

activities_by_order:
  partition = tenant + order
  clustering = occurred_at DESC, event_id DESC

events_by_id:
  partition = stable event ID
  read = one event by ID
~~~

Với mỗi bảng, viết CQL CREATE TABLE, 3 ví dụ INSERT và 2 ví dụ SELECT dùng đúng partition key. Giải thích nếu cùng <code>occurredAt</code> có hai event khác nhau.

### Phần C — Java driver

Viết một repository:

~~~java
interface ActivityStore {
    void append(ActivityEvent event);

    List<ActivityEvent> latestByCustomerAndMonth(
            String tenantId,
            String customerId,
            int yearMonth,
            int limit);
}
~~~

Yêu cầu:

- Một CqlSession singleton; đóng khi Spring shutdown.
- Prepared statements khởi tạo/reuse, bind values đúng type.
- Partition bucket tính từ <code>event.occurredAt</code> UTC.
- Không ghép user input vào CQL.
- <code>SELECT</code> có đủ partition key, projection và limit.
- Chọn consistency profile theo môi trường và giải thích vì sao.
- Xử lý timeout/unknown outcome, không tạo event ID mới ở mỗi retry.

### Phần D — Thử phân bố dữ liệu

Sinh ba workload:

1. 10.000 khách, mỗi khách 20 event/ngày.
2. Một khách rất nóng, 300.000 event/ngày.
3. Sự kiện đến trễ 30 ngày và bị replay hai lần.

So sánh các schema:

~~~sql
PRIMARY KEY (tenant_id, customer_id, occurred_at)
PRIMARY KEY ((tenant_id, customer_id), occurred_at, event_id)
PRIMARY KEY ((tenant_id, customer_id, bucket_yyyymm),
             occurred_at, event_id)
PRIMARY KEY ((tenant_id, customer_id, bucket_yyyymmdd, shard_id),
             occurred_at, event_id)
~~~

Nêu với từng schema partition key là gì, rủi ro hotspot/collision, số partition cần đọc cho danh sách mới nhất và chi phí merge.

### Phần E — Fault injection và dữ liệu vòng đời

- Kill một Cassandra node test, đo đọc/ghi theo CL đã chọn.
- Simulate consumer retry cùng event ID, xác minh không tạo row thừa vì bucket thay đổi.
- Truy vấn event theo type trên bảng không được thiết kế cho type; ghi nhận vì sao CQL hạn chế.
- Dùng TTL trong bảng test, đo tombstones và hiệu quả compaction sau lượng xóa lớn.
- Kiểm tra khi một replica bị offline đủ lâu và dữ liệu bị DELETE/TTL, nêu vai trò repair/gc_grace.
- Dựng lại Cassandra read model từ outbox/events nguồn, so số event/ID theo bucket.

### Phần F — Bằng chứng cần nộp

| Nội dung | Bằng chứng |
|---|---|
| Keyspace | CQL, DC names, RF, replication strategy |
| Bảng | PK, composite partition key, clustering order |
| Phân bố | Sơ đồ token/replica và ước lượng partition size |
| Query | CQL có đủ partition key, range/limit |
| Java | CqlSession, PreparedStatement, bind đúng |
| Đồng thời | Stable event IDs, replay/idempotency, LWT khi cần |
| Consistency | RF vs CL vs log durability, failure model |
| Lifecycle | TTL, tombstones, repair/backup |
| Hiệu năng | Partition sizes, hot keys, latency, coordinator/replica load |
| Recovery | Replay/read model reconciliation sau sự cố |

**Tiêu chí đạt:** một query dùng đúng partition key có đường đọc có thể giải thích; một partition được giới hạn theo workload thực tế; Java driver không tạo session theo từng request; replay giữ cùng ID/bucket; người học phân biệt rõ RF/CL và không dùng ALLOW FILTERING làm giải pháp mặc định.

## 28. Câu hỏi tự đánh giá

1. Keyspace khác table ở đâu và vì sao replication nằm ở keyspace?
2. NetworkTopologyStrategy dùng các giá trị DC/RF như thế nào?
3. RF3 có nghĩa mỗi request chờ ba replica ACK không?
4. Một cluster có ba VM cùng AZ có mặc định chịu được mất AZ không?
5. Trong PRIMARY KEY ((tenant,customer,month),timestamp,event_id), đâu là partition key?
6. Nếu bỏ một cặp ngoặc thành PRIMARY KEY (tenant,customer,timestamp), điều gì thay đổi?
7. Partition key khác clustering key ở vai trò placement/order nào?
8. Token của partition key thường được tính từ toàn bộ tuple hay từng row event_id?
9. Hash partition key có tự chia một hot partition ra nhiều node không?
10. Vì sao event_id cần là clustering column khi nhiều event có cùng timestamp?
11. Partition key chỉ có customer_id có giới hạn gì khi lịch sử tăng mãi?
12. Bucket theo tháng khác bucket theo ngày ở số partition và fan-out ra sao?
13. Khi thêm shard_id, đường đọc 30 event mới nhất phải xử lý gì?
14. Vì sao một query chỉ theo event_type không phù hợp với activities_by_customer_month?
15. ALLOW FILTERING có phải công cụ sửa truy vấn online trên bảng rất lớn không?
16. Tại sao ORDER BY không hoạt động như global sort trên bất kỳ regular column nào?
17. Cassandra INSERT với cùng primary key có tạo hai row độc lập không?
18. Vì sao stable event ID vẫn có thể bị ghi hai lần nếu bucket được tính theo processing time?
19. LWT IF NOT EXISTS phù hợp trong trường hợp nào và có chi phí gì?
20. CqlSession được tạo theo request hay theo application lifecycle?
21. PreparedStatement giúp gì ngoài việc tránh ghép CQL string?
22. LOCAL_QUORUM với RF3 trong một DC cần bao nhiêu replica xác nhận?
23. Vì sao R+W>RF không đủ để tuyên bố mọi concurrent write tuyến tính?
24. LOCAL_QUORUM có tự đảm bảo commit log đã fsync trên hai replica không?
25. PAGE SIZE khác LIMIT ở đâu? Paging state có tạo snapshot nhất quán không?
26. Vì sao COUNT(*) toàn bảng không nên là nền tảng tính tổng cho mọi API?
27. Logged batch Cassandra có tương đương ACID transaction SQL đa partition không?
28. TTL và DELETE tạo tombstone; vì sao không được giảm gc_grace_seconds tùy tiện?
29. Static columns khác regular columns ở phạm vi dữ liệu nào?
30. Vì sao thêm cột event_type không tự tạo một access path hiệu quả theo type?
31. Nếu sửa partition key, tại sao thường cần bảng mới/backfill thay vì ALTER cột đơn giản?
32. Trong hệ MongoDB nguồn, Cassandra projection, cần gì để rebuild sau khi projection mất dữ liệu?
33. Khi timeout sau INSERT, tại sao không nên tạo event ID mới rồi retry?
34. Muốn kiểm tra query Cassandra, vì sao không giả định có câu CQL EXPLAIN như MongoDB?
35. Vì sao biết đúng partition key là điều kiện quan trọng hơn việc có một Java DTO đẹp?

**Kết luận:** Trong Cassandra, **keyspace** thiết lập namespace và chính sách replication; **table** tổ chức các row thành những **partition** theo partition key, còn **clustering columns** xác định định danh và thứ tự trong từng partition. Một thiết kế tốt bắt đầu từ truy vấn của ứng dụng Java: chọn đầy đủ thành phần partition key, clustering phù hợp sort/range, bucket/shard có giới hạn và prepared statements với CqlSession dùng chung. RF không phải CL; ACK không tự là fsync; TTL/repair/backup không thể hoán đổi vai trò. Với Cassandra, thiết kế access pattern và partition **là thiết kế hiệu năng lẫn tính đúng đắn**, không phải bước tối ưu có thể để hoàn toàn tới cuối dự án.

