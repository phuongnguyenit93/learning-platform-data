# Khóa phân vùng, thứ tự bên trong phân vùng và giới hạn kích thước

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các hệ lưu trữ NoSQL theo mô hình document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j). Để thiết kế đọc/ghi hiệu quả, cần biết dữ liệu được chia nhóm thế nào, kết quả có thứ tự ra sao và mỗi nhóm dữ liệu có thể tăng lớn hoặc chịu tải đến mức nào.

Ba khái niệm cốt lõi của bài:

1. **Khóa phân vùng (partition key)** xác định những hàng được đặt cùng một phân vùng logic và giúp hệ thống tìm nơi phục vụ yêu cầu.
2. **Thứ tự trong phân vùng (clustering order)** giúp truy xuất một khoảng bản ghi hoặc các bản ghi mới nhất mà không phải sắp xếp toàn bộ tập dữ liệu.
3. **Giới hạn kích thước và tải** buộc ta kiểm soát số bản ghi, dung lượng, tốc độ đọc/ghi và chi phí bảo trì của từng phân vùng.

Các khái niệm này thể hiện rõ nhất trong **Apache Cassandra**. Khi đối chiếu MongoDB, Redis và Neo4j, cần phân biệt partition key của Cassandra với shard key của MongoDB, hash slot của Redis Cluster và quan hệ giữa các node trong Neo4j: đây là những cơ chế có mục đích khác nhau.

## 1. Partition key giải quyết bài toán gì?

Hãy xét API **lấy 20 sự kiện đơn hàng mới nhất của một khách hàng**. Khi hệ thống có hàng trăm triệu sự kiện, cách đọc tất cả rồi lọc trong Java sẽ không thể mở rộng. Truy vấn phải tìm được nhóm dữ liệu cần đọc và đọc trực tiếp theo thứ tự thích hợp.

Trong Cassandra, những hàng có cùng **partition key** thuộc cùng một **logical partition**. Cassandra tính token từ khóa này và phân phối partition trên các node theo cấu hình cluster. Nếu hệ thống có replication, bản sao của cùng partition có thể nằm trên nhiều node; “cùng một partition” không có nghĩa là chỉ có một bản vật lý duy nhất.

**Clustering columns** sắp xếp các hàng trong từng partition. Hai thành phần có nhiệm vụ khác nhau: partition key quyết định *hàng thuộc nhóm nào*, còn clustering key quyết định *hàng nằm ở vị trí nào trong nhóm*.

~~~text
Logical partition A: (shop-a, customer-42, 2026-11)
  2026-11-29 16:00  event-003
  2026-11-29 15:50  event-002
  2026-11-28 08:12  event-001

Logical partition B: (shop-a, customer-42, 2026-10)
  2026-10-31 23:40  event-009
  2026-10-30 09:15  event-008

hash(token(partition key)) -> vùng token -> các replica của partition
~~~

Thứ tự trên chỉ có ý nghĩa **bên trong từng partition**. Cassandra không tự tạo thứ tự thời gian toàn cục giữa hai partition tháng 10 và tháng 11. Đây là điểm dễ bỏ sót khi thiết kế màn hình lịch sử, báo cáo theo năm hoặc truy vấn dữ liệu đa khách hàng.

## 2. Phân tích PRIMARY KEY trong Cassandra

Bảng CQL dưới đây phục vụ màn hình lịch sử sự kiện của một khách hàng, được chia theo tháng:

~~~sql
CREATE TABLE order_events_by_customer (
    tenant_id    text,
    customer_id  uuid,
    bucket_month text,
    occurred_at  timestamp,
    event_id     uuid,
    order_id     uuid,
    event_type   text,
    payload      text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
~~~

| Cấu phần | Cột | Ý nghĩa |
| --- | --- | --- |
| **Composite partition key** | `(tenant_id, customer_id, bucket_month)` | Tổ hợp đầy đủ xác định một partition; Cassandra tính token dựa trên tổ hợp này. |
| **Clustering columns** | `(occurred_at, event_id)` | Xác định hàng trong partition và sắp thứ tự giảm dần; `event_id` tránh trùng khóa khi sự kiện có cùng timestamp. |
| **Regular columns** | `order_id`, `event_type`, `payload` | Lưu nội dung nghiệp vụ; không tự quyết định phân vùng hay clustering order. |

Hãy phân biệt cú pháp:

~~~sql
-- Chỉ customer_id là partition key:
PRIMARY KEY (customer_id, occurred_at, event_id)

-- Cả ba cột trong dấu ngoặc trong là composite partition key:
PRIMARY KEY ((tenant_id, customer_id, bucket_month), occurred_at, event_id)
~~~

Với thiết kế thứ hai, truy vấn tìm một partition phải biết **đủ `tenant_id`, `customer_id` và `bucket_month`**. Chỉ biết `customer_id` không đủ định tuyến một phép đọc partition cụ thể. Một key gồm nhiều cột không đồng nghĩa với việc Cassandra tự hỗ trợ tìm hiệu quả bằng một phần bất kỳ của key.

**Ngữ nghĩa ghi:** tổ hợp toàn bộ primary key xác định một hàng. Thao tác ghi thông thường của Cassandra theo kiểu **upsert**; ghi lại đúng primary key có thể cập nhật giá trị, không mặc nhiên báo lỗi khóa trùng như unique constraint trong RDBMS. Nếu yêu cầu chỉ tạo khi chưa tồn tại, có thể cân nhắc câu lệnh điều kiện `IF NOT EXISTS` (LWT), nhưng phải đánh giá chi phí và phạm vi bảo đảm.

### 2.1. Đọc đúng partition, tận dụng clustering order

~~~sql
SELECT occurred_at, event_id, order_id, event_type
FROM order_events_by_customer
WHERE tenant_id = 'shop-a'
  AND customer_id = 11111111-1111-1111-1111-111111111111
  AND bucket_month = '2026-11'
LIMIT 20;
~~~

Với `CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)`, các hàng trong partition được tổ chức để đọc bản ghi mới trước. Khi cần một khoảng thời gian, có thể dùng điều kiện trên clustering prefix:

~~~sql
SELECT occurred_at, event_id, order_id, event_type
FROM order_events_by_customer
WHERE tenant_id = 'shop-a'
  AND customer_id = 11111111-1111-1111-1111-111111111111
  AND bucket_month = '2026-11'
  AND occurred_at >= '2026-11-01T00:00:00Z'
  AND occurred_at <  '2026-12-01T00:00:00Z'
LIMIT 20;
~~~

Các truy vấn này phù hợp vì điều kiện bằng bao phủ đầy đủ partition key và điều kiện khoảng áp dụng cho clustering column đầu tiên. Thứ tự theo clustering column chỉ có phạm vi trong partition. Một `ORDER BY` tùy ý theo `event_type` hoặc toàn bộ các tenant không trở thành truy vấn hiệu quả chỉ nhờ có bảng trên.

Nếu API khác tìm bằng `order_id` mà không biết customer và bucket, phải thiết kế **access path** khác, chẳng hạn bảng `events_by_order` với partition key phù hợp. Có thể cân nhắc index theo tính năng và khối lượng công việc thực tế, nhưng không nên kỳ vọng một bảng wide-column phục vụ mọi tổ hợp điều kiện giống SQL quan hệ.

`ALLOW FILTERING` không sửa được partition key thiết kế sai: hệ có thể phải đọc nhiều dữ liệu rồi mới loại bỏ phần không khớp. `LIMIT 20` chỉ giới hạn số hàng trả về, **không làm partition nhỏ lại** và không xử lý hot partition.

### 2.2. Thứ tự không tự lan sang các partition khác

Nếu tháng 11 có 8 sự kiện và màn hình cần 20 sự kiện, service có thể đọc 8 hàng từ tháng 11 rồi đọc tiếp tháng 10 cho đủ số lượng. Đây là **hai truy vấn** qua hai partition; không phải một phép sort toàn cục do Cassandra cung cấp.

Nếu sự kiện có thể đến muộn hoặc bị sửa thời gian, ứng dụng phải định nghĩa cách hợp nhất, giới hạn khoảng truy vấn và phân trang khi dữ liệu thay đổi. Cursor nghiệp vụ thường cần ghi nhớ `bucket_month` và clustering key cuối cùng như `(occurred_at, event_id)`. **Paging state** của driver dành cho một truy vấn nhất định, không tự trở thành cursor hợp nhất của nhiều bucket.

Trường hợp nhiều sự kiện cùng timestamp, `event_id` bảo đảm hai hàng có khóa khác nhau trong partition; tuy nhiên UUID ngẫu nhiên **không chứng minh trình tự xảy ra thực tế**. Nếu cần thứ tự tuyệt đối, nguồn phát sự kiện phải cung cấp sequence/offset hoặc khóa sắp xếp đáng tin cậy.

## 3. Chọn partition key theo truy vấn và sự phân bố tải

Partition key tốt cân bằng hai mục tiêu: **tìm nhanh dữ liệu cần đọc** và **phân tán tải cùng kích thước giữa nhiều partition**. Không có khóa nào tối ưu cho mọi cách đọc.

| Thiết kế partition key | Thuận lợi | Bất lợi |
| --- | --- | --- |
| `customer_id` | Truy vấn tất cả lịch sử của một khách hàng dễ dàng | Partition tăng không giới hạn; khách lớn dễ nóng |
| `tenant_id` | Truy vấn theo tenant đơn giản | Tenant lớn gom lượng dữ liệu khổng lồ vào một partition |
| `(tenant_id, customer_id)` | Phân biệt khách giữa các tenant | Khách có lịch sử nhiều năm vẫn tạo partition lớn |
| `(tenant_id, customer_id, bucket_month)` | Giới hạn tăng trưởng theo tháng | Muốn đọc nhiều tháng phải truy vấn nhiều bucket; khách cực nóng vẫn có thể quá tải |
| `(tenant_id, customer_id, bucket_day)` | Partition thường nhỏ hơn | Truy vấn lịch sử dài làm tăng round trip |
| `(tenant_id, customer_id, bucket_day, stripe)` | Có thể phân tán tải ghi cho một khách rất nóng | Đọc phải fan-out nhiều stripe rồi merge |

**Phân phối khóa khác nhau không đảm bảo một khóa nóng được chia tải.** Cassandra hash partition key để đưa các partition vào vùng token; nếu một khách hàng có tốc độ ghi rất cao vào một partition, nhóm replica của partition ấy vẫn có thể chịu áp lực. Chỉ tăng số node mà giữ nguyên khóa không nhất thiết giải quyết hotspot.

Khi chọn partition key, cần biết: API có sẵn tenant/customer/time range hay không; số hàng mỗi khách mỗi ngày; độ lệch giữa khách bình thường và khách rất lớn; có TTL/xóa hay không; hệ cần phân trang bao xa; replication factor, mức nhất quán và giới hạn độ trễ.

Một khóa phức hợp không tự phân bố đều nếu các thành phần ít biến thiên. Chẳng hạn thêm `tenant_id` không giúp chia tải trong một hệ chỉ có một tenant; ngược lại thêm cột vào partition key có thể khiến một API không biết đủ khóa để đọc trực tiếp.

## 4. Bounded partition: kiểm soát dung lượng và tải

Không có **một ngưỡng kích thước partition tối ưu phổ quát** cho mọi phiên bản Cassandra, phần cứng và workload. Hệ triển khai có thể có giới hạn kỹ thuật/guardrail cấu hình riêng. Khi thiết kế, cần đo **dung lượng dữ liệu, số hàng/cell, kích thước hàng, số tombstone, read/write latency, compaction và streaming/repair** thay vì chỉ hỏi “database còn chấp nhận ghi được không?”.

### 4.1. Tính thử trước khi chọn bucket

~~~text
rows_per_partition ≈ average_events_per_day × days_per_bucket
payload_bytes ≈ rows_per_partition × avg_serialized_row_bytes

actual_storage_cost = payload + metadata/index/encoding overhead
                    + tombstones + chi phí lưu trữ/compaction liên quan
~~~

Ví dụ một khách hàng sinh **10.000 sự kiện/ngày**, mỗi sự kiện trung bình **2 KiB**, chưa tính overhead:

| Độ dài bucket | Số sự kiện | Payload ước tính |
| --- | ---: | ---: |
| 1 ngày | 10.000 | Khoảng 19,5 MiB |
| 30 ngày | 300.000 | Khoảng 586 MiB |
| 90 ngày | 900.000 | Khoảng 1,72 GiB |

Với tốc độ này, bucket tháng có nguy cơ tạo partition rộng, tăng chi phí quét và bảo trì. Chia bucket theo ngày giảm kích thước mỗi partition nhưng tăng số partition khi truy vấn lịch sử. Nếu một khách sinh **200.000 sự kiện/ngày**, bucket ngày vẫn có thể rất lớn, đòi hỏi chia thành các stripe hoặc thay đổi mô hình ghi.

Đây là **phép ước lượng cho bài toán**, không phải giới hạn cứng hoặc khuyến nghị mặc định của Cassandra. Giá trị mục tiêu cần kiểm chứng bằng dữ liệu gần production, ưu tiên phân vị cao của số sự kiện mỗi khách, tốc độ ghi cực đại và p95/p99 latency.

### 4.2. Partition rộng khác với partition nóng

**Wide partition** chứa nhiều dữ liệu. Việc đọc phạm vi rộng, compaction, backup/streaming hoặc repair có thể tốn RAM, I/O và thời gian hơn. Dù một câu lệnh chỉ đọc 20 hàng gần nhất, các tác vụ khác tác động đến partition rộng vẫn cần xét.

**Hot partition** nhận rất nhiều truy cập trong thời gian ngắn. Một partition còn nhỏ vẫn có thể nóng nếu hàng chục nghìn ghi/giây cùng nhắm vào đó; tăng node không tự chia nhỏ một logical partition. Ngược lại một partition rất lớn nhưng ít được đọc có thể ít nóng nhưng gây vấn đề trong bảo trì.

**TTL và tombstone:** dữ liệu hết hạn hoặc bị xóa không biến mất vật lý tức thì; các tombstone phải tồn tại đủ lâu theo cơ chế an toàn và được dọn qua compaction. Nhiều hàng ngắn hạn hoặc xóa theo phạm vi lớn có thể làm tăng chi phí đọc trong một khoảng thời gian. Khi tinh chỉnh retention, `gc_grace_seconds`, repair và compaction phải xét cấu hình replica, tránh bỏ sót khả năng dữ liệu đã xóa xuất hiện lại.

### 4.3. Bucket theo thời gian và stripe

**Time bucketing** tạo partition mới theo tháng, ngày hoặc giờ:

~~~text
(shop-a, customer-42, 2026-11)
(shop-a, customer-42, 2026-12)
(shop-a, customer-42, 2027-01)
~~~

Ưu điểm là lịch sử có điểm phân chia rõ ràng, dễ đặt chính sách lưu giữ và hỗ trợ truy vấn từ mới đến cũ. Nhược điểm là fan-out khi tìm xuyên nhiều bucket. Bucket quá ngắn tăng số request; bucket quá dài khiến partition lớn.

**Striping** thêm phân đoạn do ứng dụng tính, ví dụ `stripe = hash(eventId) % 8`:

~~~text
(shop-a, customer-42, 2026-11-29, 0)
(shop-a, customer-42, 2026-11-29, 1)
...
(shop-a, customer-42, 2026-11-29, 7)
~~~

Khi mỗi stripe là một partition key khác nhau, tải ghi được trải ra nhiều partition hơn. Nhưng đọc 20 sự kiện mới nhất phải lấy ứng viên từ các stripe rồi **merge theo clustering key** ở Java. Đây là đánh đổi chủ đích giữa giảm hotspot ghi và tăng chi phí đọc; chỉ thêm stripe khi đo đạc chứng minh cần thiết.

Tính bucket phải có quy ước thống nhất (thường dùng **UTC**), kể cả trường hợp sự kiện đến muộn. Nếu writer tính bucket theo giờ địa phương còn reader theo UTC, dữ liệu có thể bị ghi vào phân vùng ngoài phạm vi được đọc. Khi đổi quy tắc bucket/stripe, cần kế hoạch migration, backfill và hỗ trợ đọc dữ liệu lịch sử.

## 5. Truy cập từ Java: query phải biết partition key

Cassandra Java Driver hỗ trợ CQL, prepared statement và phân trang kết quả; nó **không tự chọn bucket, sửa hot partition hoặc tổng hợp thứ tự giữa nhiều partition**.

Ví dụ đọc sự kiện trong một bucket bằng Java Driver dòng 4.x (giả sử `session` đã được cấu hình keyspace và quản lý lifecycle):

~~~java
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Instant;
import java.util.UUID;

// Nên prepare một lần, tái sử dụng trong nhiều request.
PreparedStatement recentEvents = session.prepare(
    "SELECT occurred_at, event_id, order_id, event_type " +
    "FROM order_events_by_customer " +
    "WHERE tenant_id = ? AND customer_id = ? AND bucket_month = ? " +
    "AND occurred_at >= ? AND occurred_at < ? LIMIT 20"
);

// tenantId: String; customerId: UUID; bucketMonth: String.
// fromUtc và toUtc: Instant, ứng với cùng bucket đang đọc.
BoundStatement statement = recentEvents.bind(
    tenantId, customerId, bucketMonth, fromUtc, toUtc
);

for (Row row : session.execute(statement)) {
    UUID eventId = row.getUuid("event_id");
    Instant occurredAt = row.getInstant("occurred_at");
    String type = row.getString("event_type");
    // Ánh xạ DTO hoặc đẩy vào luồng xử lý bounded.
}
~~~

Ví dụ tập trung vào *access pattern*, nên bỏ qua phần khởi tạo cluster, xác thực, timeout và mapping DTO. Ứng dụng thật cần cấu hình timeout, retry theo ngữ nghĩa thao tác, connection pool và metrics. `PreparedStatement` nên tái sử dụng; với truy vấn đồng bộ, driver có thể lấy trang tiếp theo khi lặp kết quả.

Nếu 20 sự kiện gần nhất nằm trên nhiều bucket, service thực hiện logic như sau:

~~~text
1. Xác định bucket hiện tại theo UTC.
2. Đọc tối đa N sự kiện trong bucket đó.
3. Nếu chưa đủ N, chuyển về bucket trước.
4. Dừng khi đủ N, chạm ranh giới retention hoặc hết dữ liệu.
5. Trả cursor ghi nhớ bucket và clustering key cuối.
~~~

Với nhiều stripe được ghi song song, không thể chỉ đọc một stripe rồi chuyển sang stripe khác; phải lấy các ứng viên và merge theo thứ tự. Nếu dữ liệu có thể được chèn trễ vào bucket cũ, phân trang trong khi dữ liệu thay đổi **không mặc định là một snapshot bất biến**. Các yêu cầu báo cáo lặp lại chính xác có thể cần cutoff, snapshot hoặc pipeline chuyên biệt.

**Fetch size khác với LIMIT và kích thước partition.** Fetch size điều khiển việc driver lấy từng trang dữ liệu từ server; `LIMIT` giới hạn kết quả của query; cả hai không thay đổi dữ liệu thực đang nằm trong partition. Cassandra không có mô hình `OFFSET` linh hoạt tương tự SQL quan hệ để thay thế paging state/cursor theo khóa.

### 5.1. Ghi an toàn và retry

~~~sql
INSERT INTO order_events_by_customer (
    tenant_id, customer_id, bucket_month,
    occurred_at, event_id, order_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
~~~

`bucket_month` cần tính từ `occurred_at` theo quy tắc chung. Khi retry cùng một sự kiện, nên giữ nguyên `event_id` để ghi lại **cùng primary key**, tránh tạo hai hàng nghiệp vụ vì mỗi lần thử lại sinh UUID mới. Với sự kiện có thể đến sai thứ tự, cần thiết kế quy tắc version/event sequence tại nguồn.

Nếu một sự kiện được lưu trong nhiều bảng phục vụ các truy vấn khác nhau, cần cơ chế đồng bộ, phát lại và sửa lệch. Lệnh `BATCH` trong Cassandra không đồng nghĩa transaction ACID cách ly và rollback tổng quát trên nhiều partition như RDBMS. LWT chỉ nên dùng khi bất biến yêu cầu ghi có điều kiện trong phạm vi được hỗ trợ và chi phí đồng thuận là chấp nhận được.

## 6. Đối chiếu MongoDB, Redis và Neo4j

| Hệ | Cơ chế định vị hoặc phân bố | Cách có thứ tự | Giới hạn/nguy cơ đáng chú ý |
| --- | --- | --- | --- |
| **Cassandra** | Partition key xác định logical partition và token; replicas do topology quyết định | Clustering columns sắp trong partition | Wide/hot partition, tombstone, compaction, fan-out |
| **MongoDB sharded cluster** | Shard key phân phối document/chunk lên shard | Index hỗ trợ filter và sort; shard key không tự tạo clustering order kiểu Cassandra | Hot shard, scatter-gather, khóa phân mảnh thiếu chọn lọc, BSON document tối đa khoảng 16 MiB |
| **Redis Cluster** | Hash slot của key quyết định node chứa key | Sorted set sắp theo score **trong một key** | Key nóng/lớn, áp lực RAM, thao tác nhiều key khác slot |
| **Neo4j** | Node và relationship; cơ chế lưu trữ/phân phối tùy bản triển khai | Traversal và `ORDER BY` theo truy vấn/index | Supernode, mở rộng traversal, chi phí sắp xếp |

### 6.1. MongoDB: shard key và index là hai quyết định

MongoDB lưu document; với sharded cluster, **shard key** ảnh hưởng định tuyến và phân phối document lên shard. Nhưng muốn lấy đơn mới nhất theo khách hàng vẫn phải xét index:

~~~javascript
db.orders.createIndex({ customerId: 1, createdAt: -1 });

db.orders.find({ customerId: "customer-42" })
         .sort({ createdAt: -1 })
         .limit(20);
~~~

Nếu truy vấn có shard key thích hợp, router có thể hướng request đến shard cần thiết. Thiếu shard key có thể gây truy vấn nhiều shard; shard key dạng hash giúp phân bố một số kiểu ghi nhưng có thể làm truy vấn khoảng theo key ít tập trung hơn. Một shard key **không phải** clustering order bên trong Cassandra partition.

MongoDB còn có giới hạn **một BSON document khoảng 16 MiB**. Nhúng toàn bộ sự kiện lịch sử trong một array tăng vô hạn của một document có nguy cơ chạm giới hạn này hoặc gây tranh chấp cập nhật. Đó là vấn đề kích thước *document*, khác với wide partition chứa nhiều hàng ở Cassandra.

### 6.2. Redis: slot, key và sorted set

Redis Cluster ánh xạ key vào **16.384 hash slot**, sau đó phân bố slot lên node. Hash tag trong dấu ngoặc nhọn có thể khiến các key cùng tag nằm cùng slot để hỗ trợ những thao tác đa key được phép; nhưng điều này không tạo thứ tự thời gian.

~~~text
ZADD recent-orders:{customer-42} 1795920000 order-1001
ZADD recent-orders:{customer-42} 1795920100 order-1002
ZRANGE recent-orders:{customer-42} 0 19 REV
~~~

Sorted set cho phép đọc 20 member có score cao nhất trong **một key**. Nếu hai member trùng score, thứ tự thứ cấp của Redis dựa vào member, không nhất thiết phản ánh trình tự nghiệp vụ; có thể cần quy tắc tie-break riêng.

Một key có rất nhiều member hoặc lượng request lớn vẫn gây áp lực lên node và RAM. Chia thành nhiều key theo ngày/tháng có thể giảm kích thước từng key nhưng đòi hỏi ứng dụng merge kết quả. Gộp mọi key nóng vào một hash tag cũng có thể tạo hotspot vì những key này bị đặt cùng slot.

### 6.3. Neo4j: đường đi quan hệ không phải clustering key

Neo4j mô hình hóa dữ liệu bằng node và relationship. Có thể truy vấn đơn hàng theo khách hàng:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
RETURN o.id, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

`ORDER BY` là yêu cầu của query, không chứng minh các relationship trong graph được lưu mặc định theo thời gian như clustering columns trong Cassandra. Nếu `Customer` có hàng triệu relationship, query có thể phải duyệt, lọc và sắp xếp nhiều kết quả. Cần xem execution plan, index ở node xuất phát, độ lớn neighborhood và khả năng mở rộng traversal.

Graph thường phát huy lợi thế ở truy vấn nhiều bước quan hệ; lựa chọn Neo4j hay Cassandra phải dựa trên **tập hợp access pattern**, không chỉ một API lấy đơn gần đây.

## 7. Ví dụ thiết kế sai và cách sửa

Giả sử tạo bảng:

~~~sql
CREATE TABLE events_bad (
    tenant_id text,
    occurred_at timestamp,
    event_id uuid,
    customer_id uuid,
    payload text,
    PRIMARY KEY (tenant_id, occurred_at, event_id)
);
~~~

Mọi sự kiện của tenant được gom vào một partition `tenant_id`. Khi tenant lớn có hàng trăm triệu sự kiện và API muốn lấy 20 sự kiện mới nhất của một customer:

1. Partition tăng không giới hạn, có thể trở thành wide/hot partition.
2. Điều kiện tìm `customer_id` không khớp partition key nên thiếu access path trực tiếp.
3. Thêm node không tự chia logical partition nóng thành nhiều partition.
4. `LIMIT 20` không thay đổi dữ liệu đã tích lũy dưới cùng partition key.

Cách sửa phù hợp cho màn hình khách hàng là bảng `order_events_by_customer` với partition key `(tenant_id, customer_id, bucket_month)` và clustering `(occurred_at DESC, event_id DESC)`. Nếu còn cần dashboard toàn tenant, hãy xây mô hình đọc/tổng hợp riêng (ví dụ sự kiện đếm theo ngày), thay vì quét lại toàn bộ chi tiết của mọi khách hàng.

Đổi thiết kế này đòi hỏi **backfill dữ liệu, kiểm tra đầy đủ và chuyển đường đọc/ghi**. Chỉ thay prepared statement trong Java mà không chuyển đổi mô hình lưu trữ thì không thể sửa tận gốc.

## 8. Kiểm thử và giám sát

Khi thử nghiệm tải, hãy nạp dữ liệu lệch: nhiều khách nhỏ và ít khách cực lớn. So sánh bucket tháng/ngày/giờ trên các trường hợp sau:

| Thử nghiệm | Chỉ số hoặc vấn đề cần kiểm tra |
| --- | --- |
| Lấy 20 sự kiện mới nhất trong một partition | p50/p95/p99 latency, timeout, số hàng đọc |
| Lấy lịch sử xuyên 3–12 bucket | Số round trip, độ trễ tổng, tính đúng của cursor |
| Một khách ghi ở tốc độ rất cao | Replica hotspot, throughput, pending tasks, latency ghi |
| TTL và xóa dữ liệu cũ | Tombstone scan, compaction backlog, read warnings |
| Mở rộng node hoặc thay replication | Phân bố token/replica, streaming/repair, hotspot còn tồn tại |
| Retry request hoặc nhận message trùng | Có tạo sự kiện trùng nghiệp vụ hoặc ghi sai bucket không? |

Có thể sử dụng công cụ quản trị Cassandra (chẳng hạn `nodetool tablestats`), tracing, log cảnh báo và metrics theo phiên bản được triển khai. Dung lượng partition cần xem cùng mức replication, consistency level, chiến lược compaction và độ trễ thực tế, không suy từ tốc độ ghi trung bình toàn cluster.

**Bài tập thực hành:** mỗi khách bình thường tạo 5.000 sự kiện/ngày, nhưng 1% khách tạo 150.000 sự kiện/ngày. Kích thước trung bình 1,5 KiB/sự kiện. API cần lấy 50 sự kiện mới nhất và truy vấn lịch sử 90 ngày. Hãy ước lượng dung lượng của bucket ngày và bucket tháng, đề xuất partition key/clustering key, đánh giá khi nào cần stripe và mô tả cursor qua nhiều bucket. Sau đó dùng kết quả benchmark để điều chỉnh thiết kế; không chọn bucket chỉ bằng một ngưỡng dung lượng tùy ý.

## 9. Nguyên tắc vận dụng

Ở Cassandra, một mô hình truy cập tốt phải đáp ứng đồng thời: **API biết đủ partition key** để tìm đúng dữ liệu; **clustering columns phản ánh thứ tự hoặc khoảng truy vấn thực tế**; và **số hàng, dung lượng cùng lưu lượng trên mỗi partition được khống chế** bằng bucketing, retention hoặc chia tải dựa trên đo đạc.

Khi làm việc với MongoDB, Redis hoặc Neo4j, cần đánh giá lại cơ chế riêng của chúng: shard key/index ở MongoDB, key/slot/sorted set ở Redis, index/relationship/traversal ở Neo4j. Hiểu rõ sự khác biệt này giúp ứng dụng Java chọn driver, lập mô hình dữ liệu, tổ chức truy vấn và xử lý lỗi một cách có thể mở rộng khi khối lượng dữ liệu tăng.
