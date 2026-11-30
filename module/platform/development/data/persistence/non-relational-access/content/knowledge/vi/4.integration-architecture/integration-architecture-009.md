# Tránh giả định mọi cơ chế Spring Data có cùng hành vi giữa các kho

## 1. Một giao diện lập trình chung không có nghĩa là một mô hình dữ liệu chung

**Spring Data** cung cấp các khái niệm quen thuộc như repository, entity mapping, truy vấn suy ra từ tên phương thức, template/client và một số cơ chế giao dịch. Những tiện ích này làm ứng dụng Java dễ tổ chức hơn, nhưng **hành vi thực tế phụ thuộc vào kho lưu trữ, driver, phiên bản Spring Data và cấu hình triển khai**.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java có thể dùng MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Cùng gọi `save(entity)` hoặc `findById(id)` chưa có nghĩa là bốn lời gọi có cùng đặc điểm về cập nhật, chỉ mục, tính nhất quán, giao dịch, độ trễ hay khả năng mở rộng.

Ví dụ một hệ thống thương mại điện tử cần:

- MongoDB lưu thông tin sản phẩm và lọc theo tenant, danh mục, giá.
- Redis làm cache thông tin sản phẩm đang được truy cập nhiều.
- Cassandra lưu sự kiện theo thiết bị và thời gian trong các partition.
- Neo4j quản lý quan hệ giữa người dùng và sản phẩm để gợi ý.

Trong kiến trúc ấy, mỗi kho giải quyết một mẫu truy vấn cụ thể. Nếu áp dụng cùng một giả định, như “mọi repository đều hỗ trợ lọc và phân trang tùy ý” hoặc “`@Transactional` tự bảo vệ mọi kho”, ứng dụng dễ hoạt động đúng trên dữ liệu nhỏ nhưng thất bại ở tải thực tế.

Mục tiêu của bài là nhận diện **ranh giới của abstraction** và thiết kế tầng tích hợp Java bộc lộ rõ những bảo đảm mà từng kho thực sự cung cấp.

## 2. Cùng một API, những hợp đồng khác nhau

Hãy xem các phương thức quen thuộc:

```java
interface ProductRepository extends CrudRepository<Product, String> {
    Optional<Product> findById(String id);
}

// Lời gọi có hình thức giống nhau:
repository.save(product);
repository.findById("p-42");
repository.deleteById("p-42");
```

Đoạn mã trên minh họa hình thức repository, không phải một repository có thể tự động kết nối với tất cả các kho. Mỗi Spring Data module có loại repository, metadata mapping, cơ chế định danh và triển khai riêng. Trong dự án có nhiều module, còn phải cấu hình để **mỗi repository được gắn với đúng datastore**.

| Chủ đề | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Mô hình lưu trữ | Document trong collection | Key và cấu trúc dữ liệu; Spring Data Redis repository thường ánh xạ object thành hash | Row thuộc partition, theo clustering key | Node, relationship và property |
| Truy cập tự nhiên | Theo `_id`, filter/index và aggregation | Theo key, hash, set, sorted set; secondary index do cơ chế mapping/quy ước cụ thể quản lý | Theo partition key và thứ tự clustering | Bắt đầu ở node có index rồi duyệt graph |
| Định danh | `@Id` gắn với `_id`; kiểu và chuyển đổi cần kiểm tra | `@Id` thường tham gia tạo khóa Redis cùng keyspace/prefix | Primary key có thể là tổ hợp partition/clustering columns | Định danh node do mapping và chiến lược tạo ID quản lý |
| Điều kiện truy vấn | Filter và aggregation phong phú | Repository query bị giới hạn theo kiểu index được hỗ trợ | Mẫu truy vấn bị ràng buộc mạnh bởi partition/clustering | Cypher và traversal theo cạnh |
| Giao dịch | Atomic trong một document; có giao dịch nhiều document khi triển khai hỗ trợ | Lệnh nguyên tử/MULTI-EXEC và các giới hạn của Redis | Atomicity, conditional update, batch theo quy tắc Cassandra; không tương đương SQL transaction | Giao dịch graph do Neo4j hỗ trợ |
| TTL/hết hạn | TTL index và tiến trình xóa nền | TTL gắn với key, cơ chế eviction khác TTL | TTL trên dữ liệu theo write/cell/row semantics | Không mặc định có cơ chế TTL giống Redis |
| Phân trang | Skip/limit hoặc keyset theo index | Phụ thuộc cấu trúc dữ liệu và truy vấn | Paging state theo dòng kết quả, không phải offset tùy ý | `SKIP`/`LIMIT` trong Cypher, cần chú ý sort/count |

Bảng là cách định hướng chọn thiết kế. Một số khả năng còn tùy phiên bản, cấu hình, extension và API cụ thể. **Luôn kiểm tra hành vi của đúng phiên bản framework, driver và server đang sử dụng** trước khi coi một annotation hay interface là bảo đảm về hiệu năng hoặc giao dịch.

## 3. Repository là lớp truy cập, không phải hợp đồng lưu trữ thống nhất

Spring Data định nghĩa những interface như `Repository`, `CrudRepository`, `PagingAndSortingRepository` và các biến thể theo store. Một số module hỗ trợ `MongoRepository`, `CassandraRepository`, `Neo4jRepository`; Redis cũng hỗ trợ repository cho entity được ánh xạ bằng cơ chế của Spring Data Redis.

Cần phân biệt ba lớp:

1. **Interface Java** chỉ mô tả lời gọi mà mã nguồn được phép thực hiện.
2. **Store module** chuyển lời gọi thành lệnh và cách ánh xạ cụ thể.
3. **Database** mới quyết định dữ liệu nào được ghi/đọc, phạm vi atomicity, độ mới và chi phí thực thi.

### 3.1. Không suy luận `save` luôn có nghĩa là “ghi phần thay đổi”

`save` có thể làm phát sinh insert hoặc update/upsert tùy nhận dạng entity, trạng thái mới/cũ, versioning và store. Quan trọng hơn, cách ánh xạ object sang dữ liệu có thể khiến **một DTO thiếu trường trở thành thao tác ghi không mong muốn**.

Ví dụ: document MongoDB có `name`, `price`, `description` nhưng code chỉ ánh xạ `name` và `price` vào một entity mới rồi gọi `save`. Tùy phép lưu và mapping, thuộc tính `description` có nguy cơ bị mất khi thay thế document. Thao tác mong muốn “đổi giá” nên được biểu diễn thành cập nhật đúng field bằng `MongoTemplate` hoặc repository method được thiết kế rõ ràng.

Với Redis, thay đổi một field bên trong hash và ghi lại toàn entity là hai kiểu thao tác khác nhau. Với Cassandra, các lệnh `INSERT`/`UPDATE` thường có semantics upsert theo cột được ghi; một field null, unset hoặc không được binding có thể tạo kết quả khác nhau. Với Neo4j, việc lưu một aggregate chứa quan hệ có thể cập nhật tập relationship mà mapping coi là do entity quản lý. **Không dùng một aggregate chưa được tải đầy đủ để suy đoán an toàn khi lưu lại graph**.

Nếu nghiệp vụ là *điều chỉnh một trường*, hãy thiết kế một phương thức có ý định cụ thể như `changePrice(productId, expectedRevision, newPrice)`; trong adapter mỗi kho, triển khai thao tác native phù hợp.

### 3.2. Không coi `findById` tương đương với phép đọc “mới nhất”

Trong mọi kho, `findById` có thể trả về entity nếu tìm được khóa. Nhưng câu hỏi về **đọc sau ghi**, replica, consistency level và snapshot giao dịch vẫn tồn tại:

- MongoDB: read preference, read concern, write concern và topology ảnh hưởng điều người gọi quan sát được.
- Redis: primary/replica, expiration, eviction, persistence và đường đi request ảnh hưởng kết quả.
- Cassandra: consistency level đọc/ghi, replication factor và xung đột theo timestamp ảnh hưởng mức độ dữ liệu được quan sát.
- Neo4j: session, transaction và chế độ định tuyến đọc/ghi trong cụm ảnh hưởng cách duy trì causal consistency.

Ngay cả khi trả về cùng một Java `Optional<T>`, nó chỉ biểu diễn kết quả của **lần đọc cụ thể**: `empty` không chứng minh bản ghi chưa từng tồn tại hoặc không có ở node khác tại cùng thời điểm.

## 4. Ánh xạ entity và khóa: annotation giống tên nhưng ý nghĩa khác

### 4.1. MongoDB: document và khóa `_id`

Ví dụ minh họa với Spring Data MongoDB:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("products")
@CompoundIndex(
    name = "tenant_category_price",
    def = "{'tenantId': 1, 'category': 1, 'price': 1}"
)
public class ProductDocument {
    @Id
    private String id;
    private String tenantId;
    private String category;
    private long price;

    // Constructor, getters và setters được lược bớt.
}
```

`@Document` mô tả collection, `@Id` ánh xạ đến `_id`. Với ID kiểu `String`, một số giá trị có thể được chuyển thành BSON `ObjectId` tùy quy tắc mapping và annotation đang dùng; nếu cần bảo toàn kiểu String, cần kiểm tra chiến lược như `@MongoId` và dữ liệu đang lưu. Không dựa vào việc hai khóa *trông giống nhau* khi so sánh khóa BSON ObjectId với khóa String.

`@CompoundIndex` biểu diễn khai báo chỉ mục cho mapping. Nó **không tự bảo đảm index tồn tại trên mọi môi trường**: cần kiểm tra chính sách tự tạo index, migration đã áp dụng và index thực tế trên database. Có index cũng không có nghĩa mọi biến thể của truy vấn đều dùng index đó.

### 4.2. Redis: `@RedisHash` xác định keyspace, TTL và cơ chế ánh xạ

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;

@RedisHash(value = "product-summary", timeToLive = 300)
public class ProductSummaryCache {
    @Id
    private String id;
    private String name;
    private long price;

    // Constructor, getters và setters được lược bớt.
}
```

Ví dụ trên sử dụng repository mapping của Spring Data Redis, thường biểu diễn object bằng Redis hash và tạo khóa theo quy tắc keyspace + id. TTL ở đây là **300 giây cho entry được lưu**, không phải thời gian tồn tại của từng property như trường của document MongoDB.

Redis còn có thể được truy cập bằng `RedisTemplate`, `StringRedisTemplate` hoặc các API native để dùng hash, set, sorted set, stream và lệnh chuyên biệt. Một object được lưu qua `RedisRepository` không tự động có các khả năng truy vấn giống một collection document.

Không xây API “liệt kê tất cả sản phẩm” bằng cách quét toàn bộ không gian key. Duy trì index/phân vùng cache phục vụ truy vấn, hoặc chuyển truy vấn đó đến kho dữ liệu gốc. Trong môi trường nhiều tenant, định danh cache nên có tenant hoặc sử dụng quy tắc keyspace tách biệt phù hợp để không trả dữ liệu của tenant khác.

### 4.3. Cassandra: primary key là thiết kế truy vấn

Một bảng Cassandra dùng cho luồng sự kiện theo thiết bị:

```sql
CREATE TABLE events_by_device (
    device_id text,
    day_bucket text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Ở đây `(device_id, day_bucket)` là partition key ghép; `occurred_at` và `event_id` là clustering columns. Khi ánh xạ với Spring Data Cassandra, có thể dùng `@Table`, `@PrimaryKeyClass` và `@PrimaryKeyColumn` để diễn đạt các thành phần đó. **Không thay bằng một `@Id String id` đơn giản** nếu câu truy vấn quan trọng cần định tuyến theo tổ hợp partition.

Truy vấn điển hình:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device
WHERE device_id = 'device-17'
  AND day_bucket = '2026-11-29'
LIMIT 50;
```

Nó khác với yêu cầu “tìm tất cả sự kiện `event_type = 'ERROR'` trên mọi device”. Nếu kho chưa có bảng hoặc indexing phục vụ truy vấn thứ hai, việc đặt tên phương thức repository `findByEventType` không tự sinh ra một access path hiệu quả.

### 4.4. Neo4j: node ID và relationship là thành phần cấu trúc

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("User")
public class UserNode {
    @Id
    private String id;
    private String displayName;

    @Relationship(type = "FOLLOWS")
    private java.util.Set<UserNode> follows;

    // Constructor, getters và setters được lược bớt.
}
```

`@Node` và `@Relationship` biểu diễn cấu trúc graph. Khi tải một `UserNode`, phạm vi quan hệ đã tải phụ thuộc truy vấn và cấu hình mapping. Việc truy cập `follows` không tương đương với một phép join tự do của ORM quan hệ, và tải graph lớn có thể làm tăng dữ liệu trung gian rất nhanh.

Để duyệt quan hệ nhiều bước, ưu tiên một truy vấn Cypher rõ ràng khi cần giới hạn đường đi, loại cạnh, điều kiện và số lượng kết quả, thay vì cố tạo phương thức derived query dài khó kiểm soát.

## 5. Derived query và `@Query`: tên phương thức không bảo đảm tính khả thi

Spring Data có thể suy diễn query từ tên phương thức theo các quy tắc riêng của module. **Một tên method Java hợp lệ chưa chứng minh được backend hỗ trợ điều kiện đó, query có index, hay độ phức tạp chấp nhận được.**

Ví dụ Spring Data MongoDB:

```java
import org.springframework.data.mongodb.repository.MongoRepository;
import java.util.List;

interface MongoProducts
        extends MongoRepository<ProductDocument, String> {

    List<ProductDocument>
        findTop20ByTenantIdAndCategoryOrderByPriceAsc(
            String tenantId, String category);
}
```

Phương thức trên thể hiện lọc và sắp xếp theo thuộc tính. Tính hiệu quả vẫn cần đo bằng `explain` trên dữ liệu thực, kiểm tra index cho `tenantId`, `category` và `price`. Khi filter thay đổi, index phù hợp cũng có thể đổi.

Với Cassandra, truy vấn phải khớp mô hình partition/clustering hoặc dùng khả năng indexing được triển khai và kiểm chứng. Redis repository dựa trên các cấu trúc/index riêng, không nên kỳ vọng toàn bộ các keyword truy vấn và sắp xếp MongoDB đều khả dụng. Neo4j có thể suy ra một số truy vấn từ tên phương thức, nhưng các pattern graph phức tạp thường cần Cypher.

`@Query` cũng không đồng nhất giữa các module:

| Module | Ngôn ngữ hoặc cách mô tả truy vấn thường gặp | Điều cần kiểm tra |
|---|---|---|
| Spring Data MongoDB | BSON/JSON query, aggregation pipeline và các thao tác qua `MongoTemplate` | Index, projection, collation, filter tenant, read concern |
| Spring Data Cassandra | CQL, `CassandraTemplate` và các thao tác qua driver | Partition key, clustering, consistency, paging |
| Spring Data Neo4j | Cypher, `Neo4jClient` và repository query | Số bước duyệt, bậc node, result mapping, transaction |
| Spring Data Redis | Redis operations, key-value repository và chỉ mục được hỗ trợ | Loại key/command, TTL, việc duy trì secondary index, cluster slot |

Không có cú pháp `@Query` duy nhất có thể di chuyển nguyên văn qua MongoDB, Cassandra và Neo4j rồi giữ nguyên nghĩa. Sử dụng các API native hoặc template đúng lúc là cách **biểu đạt rõ yêu cầu** thay vì ép các kho khác mô hình vào interface giả lập.

### 5.1. Query trả về đúng dữ liệu cũng có thể sai về chi phí

Một truy vấn chạy 5 ms trên 100 bản ghi có thể rất chậm khi có 10 triệu bản ghi. Kiểm tra:

- Có dùng index đúng với filter và order hay đang quét dữ liệu?
- Cassandra có truy cập đúng partition hay phải truy vấn rải rác trên nhiều partition?
- Redis có tra cứu trực tiếp bằng key hay xây danh sách bằng cách quét?
- Neo4j có bắt đầu từ node có index và giới hạn số cạnh phải duyệt?
- Việc lấy entity có kéo theo graph lớn, fields không cần thiết hoặc nhiều lần truy vấn phụ?

Tạo ra được một repository method mới không phải là bằng chứng cho việc nó mở rộng tốt.

## 6. Phân trang, sắp xếp và tổng số kết quả không giống nhau

Một controller nhận `page=5&size=20` có thể gợi ý sử dụng `Pageable`. Nhưng điều cần xác định là kho dữ liệu có hỗ trợ **offset**, **cursor**, **paging state** hay chỉ thứ tự trong một partition.

| Kiểu phân trang | Đặc trưng | Điểm cần cẩn trọng |
|---|---|---|
| MongoDB với skip/limit | Bỏ qua N bản ghi rồi trả trang | Offset lớn có thể tốn kém; cần sort ổn định |
| MongoDB keyset | Tiếp tục sau cặp khóa sắp xếp, ví dụ `(createdAt, _id)` | Điều kiện tiếp nối phải đúng khi có giá trị trùng |
| Cassandra paging state | Driver tiếp tục đọc từ vị trí được backend mã hóa | Không có khái niệm nhảy tùy ý tới “trang 500” giống offset SQL |
| Redis | Phụ thuộc việc dùng sorted set, index hoặc cấu trúc khác | Không suy ra một `Page<T>` có thể lọc/sắp xếp tùy ý |
| Neo4j `SKIP/LIMIT` | Giới hạn kết quả Cypher | `ORDER BY` ổn định, chi phí sort/count và fan-out graph |

`Page<T>` thường hàm ý thông tin **tổng số phần tử**; việc tính tổng có thể cần một count query riêng và gây tốn kém. `Slice<T>` thường chỉ cần biết có trang kế tiếp, nhưng cách triển khai và giới hạn vẫn phụ thuộc module. Khi sử dụng Cassandra, phải tôn trọng cơ chế paging state và hạn chế truy vấn; không hứa frontend có thể nhảy tới mọi số trang chỉ vì Java có kiểu `Pageable`.

Đối với dữ liệu thay đổi liên tục, phân trang cũng phải giải quyết các bản ghi bị thêm/xóa hoặc đổi trường sort giữa hai request. Một thứ tự không có khóa phân xử duy nhất có thể làm lặp hoặc mất bản ghi khi lật trang.

## 7. `@Transactional` và tính nhất quán: xác định ranh giới thật

Nhìn một annotation:

```java
@Transactional
public void placeOrder(CreateOrder command) {
    orderRepository.save(toOrder(command));
    cacheRepository.deleteById(command.productId());
    recommendationRepository.save(toRecommendation(command));
}
```

Đoạn mã minh họa **một giả định nguy hiểm**: annotation đặt trên method không mặc nhiên tạo một giao dịch atomic trải qua MongoDB, Redis và Neo4j. Spring chọn một transaction manager theo cấu hình, trong khi các kho khác có thể vận hành ngoài phạm vi giao dịch đó. Nếu lời gọi thứ hai hoặc thứ ba lỗi, dữ liệu có thể đã ghi một phần.

### 7.1. Đặc điểm theo từng kho

| Kho | Giao dịch/atomicity cần hiểu đúng |
|---|---|
| MongoDB | Thay đổi trong một document có tính atomic; giao dịch nhiều document cần backend/topology và transaction manager phù hợp, cùng các giới hạn của transaction |
| Redis | Mỗi command có quy tắc atomic riêng; `MULTI/EXEC` nhóm lệnh theo cơ chế Redis nhưng không phải rollback kiểu SQL, và chịu ràng buộc cluster/slot |
| Cassandra | Các write và batch có bảo đảm riêng; `IF ...` có thể dùng lightweight transaction cho điều kiện; không cung cấp giao dịch SQL tổng quát cho nhiều bảng/partition |
| Neo4j | Hỗ trợ transaction cho các thay đổi graph trong phạm vi một giao dịch Neo4j; lỗi ở hệ thống ngoài không tự rollback thay đổi này |

Khi có nhiều `PlatformTransactionManager`, cấu hình sai hoặc không chỉ rõ transaction manager có thể dẫn đến giao dịch được mở ở nhầm kho hoặc lỗi chọn bean. Trong code cần tên rõ ràng nếu dự án dùng nhiều manager, chẳng hạn:

```java
@Transactional("mongoTransactionManager")
public void updateProductInsideMongo(ProductChange command) {
    // Chỉ có ý nghĩa giao dịch khi bean manager đã cấu hình
    // và các thao tác MongoDB tham gia đúng transaction/session.
}
```

Tên `mongoTransactionManager` là ví dụ; dự án phải thực sự khai báo bean và cấu hình kết nối tương thích. Với Redis, `RedisTemplate` chỉ tham gia các cơ chế transaction khi được cấu hình đúng; với Cassandra, không thể tạo thêm bảo đảm ACID tổng quát chỉ bằng annotation Spring.

### 7.2. Khi phải cập nhật nhiều kho: thiết kế cho trạng thái trung gian

Một cách tiếp cận thường dùng là **lưu nguồn dữ liệu có thẩm quyền trong một giao dịch nội bộ**, rồi phát sự kiện phục vụ cache/index/read model:

```mermaid
flowchart LR
    A[Java service] --> B[MongoDB: ghi dữ liệu chính]
    B --> C[Outbox cùng phạm vi commit khả thi]
    C --> D[Event publisher]
    D --> E[Consumer: Redis cache]
    D --> F[Consumer: Neo4j read model]
    D --> G[Consumer: search index]
```

Trong thiết kế dùng outbox, sự kiện phải được ghi trong cùng transaction với dữ liệu chính **nếu datastore hỗ trợ đúng ranh giới đó**. Consumer cần idempotent và có retry, dead-letter/reconciliation phù hợp. “Exactly once trên mọi kho” không thể tự suy ra từ event bus hoặc Spring Data.

Nếu dịch vụ chỉ cần cache, mô hình **cache-aside** với invalidate sau khi commit thường đơn giản hơn. Nhưng thao tác xóa cache thất bại có thể làm lộ dữ liệu cũ; cần TTL, retry/invalidation hoặc chiến lược cập nhật phù hợp với mức độ mới mà nghiệp vụ chấp nhận.

## 8. Optimistic locking, lệnh cập nhật nguyên tử và retry

`@Version` là một khái niệm hữu ích của Spring Data, nhưng **không giả định mọi module đều có cùng hỗ trợ, cùng kiểu version, hoặc cùng điều kiện lỗi khi xung đột**. Kiểm tra tài liệu và hành vi của đúng module trước khi dùng. Ngay cả khi versioning hoạt động cho một entity, nó không bảo vệ đồng thời bản sao trong cache, chỉ mục và graph.

Ví dụ MongoDB:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("inventory")
public class InventoryDocument {
    @Id
    private String id;

    @Version
    private Long revision;

    private long quantity;

    // Constructor, getters và setters được lược bớt.
}
```

Khi framework thực hiện lưu với optimistic locking, version có thể được sử dụng để phát hiện writer cạnh tranh; code phải xử lý lỗi xung đột (ví dụ `OptimisticLockingFailureException`) theo chính sách nghiệp vụ. Cũng cần cấu hình write concern phù hợp để việc phát hiện cập nhật thất bại có ý nghĩa. **Không dùng `@Version` để suy diễn rằng mọi tác vụ tăng/giảm tồn kho đều an toàn với retry**.

Tùy kho, lệnh native thường rõ ràng hơn một chu trình “đọc → sửa object → save”:

- MongoDB: `$inc`, `$set` và bộ lọc theo `revision`/điều kiện; có thể kết hợp thành một update atomic trên document.
- Redis: `INCR`/`HINCRBY` là lệnh cập nhật số nguyên theo key/field; retry sau timeout phải đánh giá nguy cơ tăng hai lần.
- Cassandra: conditional write bằng `IF`/LWT khi thực sự cần compare-and-set; không dùng mặc định cho mọi write vì có chi phí.
- Neo4j: cập nhật property hoặc relationship trong Cypher transaction, xử lý cạnh tranh và tính idempotent theo nghiệp vụ.

Khi request timeout, client có thể **không biết** server đã ghi thành công hay chưa. Với lệnh không idempotent, retry mù có thể tạo hiệu ứng kép. Tạo idempotency key, kiểm tra request ID đã xử lý, hoặc dùng thao tác điều kiện phù hợp với từng kho.

## 9. TTL, xóa và index không có nghĩa tương đương

Cùng mục tiêu “tự hết hạn dữ liệu sau 5 phút”, từng kho có cách thực hiện khác nhau:

| Kho | Cơ chế | Điểm cần hiểu |
|---|---|---|
| Redis | `EXPIRE`/TTL của key; `@RedisHash(timeToLive = ...)` khi dùng repository mapping | Key có thể hết hạn; eviction theo giới hạn bộ nhớ là cơ chế khác |
| MongoDB | TTL index trên trường thời gian | Xóa được tiến hành bất đồng bộ; không cam kết biến mất đúng từng mili giây tại mốc hết hạn |
| Cassandra | TTL gắn với dữ liệu được ghi | Giá trị hết hiệu lực tạo tác động liên quan tombstone/compaction; không tương đương xóa key Redis |
| Neo4j | Thường cần quy tắc cleanup hoặc tiến trình riêng | Không có bảo đảm chung “thêm annotation TTL là tự xóa node và quan hệ” |

Một metadata annotation giống tên có thể được hỗ trợ ở module này nhưng không có ở module khác. Ngoài expiration, cả ngữ nghĩa của xóa cũng khác: xóa một document, xóa một Redis key, ghi tombstone Cassandra và xóa node kèm relationship trong graph không có cùng chi phí hoặc giới hạn.

**Lập chỉ mục cũng là quyết định theo store**. `@Indexed` không tự biến Redis thành công cụ lọc tùy ý, không làm Cassandra hỗ trợ mọi `WHERE`, và không giúp Neo4j duyệt graph với bậc node không giới hạn. Các annotation cần gắn với câu truy vấn cụ thể, index thực tế và plan/profile.

## 10. Reactive API không biến thao tác blocking thành non-blocking

Spring Data có cả API blocking và reactive ở những module/driver hỗ trợ. Nhưng:

- `CrudRepository<T, ID>` là một interface đồng bộ; `ReactiveCrudRepository<T, ID>` có hợp đồng luồng dữ liệu phản ứng khác.
- Có phiên bản, module hoặc phương thức hỗ trợ reactive ở phạm vi khác nhau. Không suy ra khả năng của một datastore từ việc datastore khác có loại repository reactive tương tự.
- Bọc lời gọi blocking bằng `Mono.just(repository.findById(id))` vẫn thực hiện lời gọi blocking **trước khi tạo Mono**; không biến driver thành reactive.
- Nếu phối hợp reactive và blocking, phải quản lý thread, connection pool, backpressure và cancellation đúng cách; không tự gọi `block()` trong event loop.

Một ví dụ về sai cách:

```java
// findById chạy ngay trên thread hiện tại; Mono.just không làm nó non-blocking.
Mono<Optional<ProductDocument>> wrong =
    Mono.just(mongoProducts.findById(productId));
```

Nếu cần pipeline reactive, ưu tiên các driver và repository reactive được module hỗ trợ; định nghĩa timeout, retry, transaction context và kết nối tương ứng. Đừng trộn `@Transactional` đồng bộ với reactive flow rồi giả định transaction vẫn bao trùm các thao tác phát sinh sau đó.

## 11. Thiết kế tầng tích hợp theo năng lực, không theo tên repository

Thay vì buộc bốn datastore chia sẻ một `GenericNoSqlRepository<T>` chứa mọi thao tác, định nghĩa các **port theo nghiệp vụ và mẫu truy vấn**:

```java
public interface ProductCatalog {
    Optional<Product> findProduct(String tenantId, String productId);
    List<Product> findByCategory(
        String tenantId, String category, int limit);
    void changePrice(
        String tenantId, String productId, long newPrice);
}

public interface ProductSnapshotCache {
    Optional<Product> get(String tenantId, String productId);
    void put(Product product, Duration ttl);
    void evict(String tenantId, String productId);
}

public interface DeviceEventFeed {
    List<DeviceEvent> recentEvents(
        String deviceId, String dayBucket, int limit);
}

public interface FollowRecommendations {
    List<String> recommendUserIds(String userId, int limit);
}
```

Đây là các interface thiết kế nghiệp vụ; `Product`, `DeviceEvent` và `Duration` là các kiểu miền dữ liệu/import tương ứng cần định nghĩa trong ứng dụng. Các adapter tương ứng có thể triển khai bằng MongoDB, Redis, Cassandra và Neo4j. **Tầng service gọi port theo nhu cầu**, còn adapter chịu trách nhiệm query native, consistency, mapping và lỗi từng kho.

```mermaid
flowchart TB
    S[Application service] --> P[ProductCatalog port]
    S --> C[ProductSnapshotCache port]
    S --> E[DeviceEventFeed port]
    S --> R[FollowRecommendations port]
    P --> M[MongoDB adapter]
    C --> RD[Redis adapter]
    E --> CA[Cassandra adapter]
    R --> N[Neo4j adapter]
```

Ưu điểm của cách này là signature thể hiện rõ năng lực. Chẳng hạn `DeviceEventFeed.recentEvents(deviceId, dayBucket, limit)` yêu cầu partition key, nên caller khó vô tình yêu cầu quét toàn bộ Cassandra. Một repository generic nhận `Specification<T>` tùy ý sẽ che khuất chính ràng buộc quan trọng ấy.

### 11.1. Cache-aside giữa MongoDB và Redis

Một luồng đọc có thể kiểm tra Redis trước, rồi đọc MongoDB khi cache miss:

```java
public final class ProductReadService {
    private final ProductCatalog catalog;
    private final ProductSnapshotCache cache;

    public ProductReadService(
            ProductCatalog catalog, ProductSnapshotCache cache) {
        this.catalog = catalog;
        this.cache = cache;
    }

    public Optional<Product> findProduct(
            String tenantId, String productId) {

        Optional<Product> cached = cache.get(tenantId, productId);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<Product> original =
            catalog.findProduct(tenantId, productId);

        original.ifPresent(product ->
            cache.put(product, Duration.ofMinutes(5)));
        return original;
    }
}
```

Ví dụ chỉ minh họa cache-aside. Mã sản xuất cần quy tắc khi Redis unavailable (fallback hay fail), chặn cache stampede, versioning cho payload cache, chính sách không lưu dữ liệu nhạy cảm, và bảo đảm key cache tách tenant. Thay đổi sản phẩm cần cơ chế invalidation sau commit; không phụ thuộc vào giả định `@Transactional` chung cho MongoDB/Redis.

Tầng service cũng không nên trả đối tượng đang lưu trong Redis như thể nó luôn là dữ liệu nguồn, nhất là với giá, tồn kho hoặc quyền truy cập yêu cầu kiểm tra mới nhất.

## 12. Quản lý lỗi theo khả năng của từng kho

Cùng thấy `DataAccessException` của Spring không có nghĩa mọi nguyên nhân hay thao tác phục hồi đều giống nhau. Driver/module có thể ánh xạ lỗi mạng, lỗi timeout, unique constraint, optimistic lock, unavailable replica và lỗi CQL/Cypher theo cách khác.

Một số quyết định cần có trong adapter:

| Tình huống | Quyết định cần làm rõ |
|---|---|
| Redis cache không kết nối được | Trả lỗi hay đọc fallback từ nguồn chính? Chặn stampede khi nhiều request đồng thời ra fallback? |
| MongoDB xảy ra xung đột revision | Trả lỗi xung đột nghiệp vụ, đọc lại hay retry có giới hạn? |
| Cassandra unavailable ở consistency level yêu cầu | Chấp nhận giảm consistency hay trả lỗi? Ai được phép đưa ra quyết định đó? |
| Neo4j transaction bị timeout | Có thể retry an toàn không? Cypher có tạo trùng node/relationship khi lặp? |
| Xóa cache thành công nhưng ghi nguồn thất bại | Dữ liệu nguồn vẫn là thẩm quyền; cache cần được làm mới như thế nào? |
| Ghi nguồn thành công nhưng cập nhật read model thất bại | Hàng đợi retry, reconciliation và chỉ báo trễ đồng bộ nào được dùng? |

Phân loại lỗi thành nhóm có ý nghĩa nghiệp vụ: không tìm thấy, xung đột, truy vấn không hợp lệ, tạm thời không khả dụng, timeout không rõ trạng thái, vi phạm ràng buộc, và lỗi dữ liệu/mapping. Chỉ retry nhóm phù hợp và phải có timeout, giới hạn lần thử, backoff/jitter cùng cơ chế chống lặp khi cần.

Trong hệ thống nhiều tenant, filter theo tenant và authorization phải nằm trong đường truy vấn phù hợp. `findById(productId)` không tự áp dụng phân quyền chỉ vì nó đi qua Spring Data repository.

## 13. Kiểm thử bằng backend thật và đo bằng truy vấn thật

Mock repository có thể giúp kiểm tra xử lý service, nhưng **không xác minh** semantics của MongoDB, Redis, Cassandra hoặc Neo4j. Khi kết hợp nhiều kho, cần các phép thử tích hợp với phiên bản server/driver tương ứng (có thể dùng Testcontainers trong môi trường phát triển và CI nếu phù hợp).

| Nhóm kiểm thử | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Mapping/ID | `_id` String/ObjectId, null/missing, version | Quy tắc keyspace và serialization, TTL | Khóa ghép, cột unset/null, kiểu CQL | Node ID, nhãn, relationship và projection |
| Truy vấn | Filter, index, sort và `explain` | Đúng key/index, command, TTL | Đúng partition, paging, tracing | Cypher `PROFILE`, số cạnh và số hàng trung gian |
| Ghi cạnh tranh | Revision, write concern | Atomic command, retry của counter | LWT, consistency level, timestamp | Transaction và thao tác quan hệ |
| Lỗi | Failover/timeout và lỗi commit | Cache outage, eviction, expiration | Unavailable, timeout, partition nóng | Transaction retry, cụm read/write |
| Tải lớn | Selectivity và cardinality | Hot key, bộ nhớ và cache miss | Partition size, tombstone, fan-out | Node bậc cao, traversal depth |

Một phép kiểm thử hiệu quả cần xác nhận cả **kết quả lẫn access path**: trả đúng 20 bản ghi chưa đủ nếu MongoDB quét toàn bộ collection, Cassandra fan-out nhiều partition hay Neo4j tạo hàng triệu kết quả trung gian.

Các chỉ số đáng theo dõi gồm p50/p95/p99 của mỗi endpoint và từng datastore call, timeout, connection pool saturation, tỉ lệ cache hit/miss, conflict/retry, độ trễ đồng bộ read model và lượng dữ liệu quét mỗi truy vấn.

### 13.1. Kiểm thử việc thay đổi repository interface

Khi thay `findById` bằng `findByTenantIdAndId` hoặc thêm `Pageable`, không chỉ sửa tên method rồi coi như xong. Kiểm tra từng khía cạnh:

1. Phương thức có được module hỗ trợ và tạo ra câu truy vấn đúng không?
2. Filter tenant có được áp dụng ở database trước khi trả dữ liệu không?
3. Khóa/index/partition/đường đi graph nào phục vụ truy vấn?
4. Sort và phân trang có ổn định khi dữ liệu thay đổi không?
5. Lệnh ghi song song hoặc retry có làm sai kết quả không?
6. Có sự khác nhau giữa môi trường một node và topology production không?

## 14. Tình huống thực hành: từ một interface chung tới các adapter đúng năng lực

Một dự án khai báo:

```java
interface UniversalNoSqlRepository<T> {
    T save(T entity);
    Optional<T> findById(String id);
    List<T> search(String keyword, int page, int size);
    void delete(String id);
}
```

Nhóm phát triển dự định triển khai interface này cho MongoDB, Redis, Cassandra và Neo4j. Trước khi viết adapter, hãy trả lời:

1. `search(keyword, page, size)` dùng loại search nào: exact match, full-text hay graph traversal? Kho nào có access path tự nhiên cho nghiệp vụ đó?
2. `save` cần tạo mới, upsert, thay đúng một field hay ghi cả aggregate? Nó có bảo đảm optimistic locking và mức atomicity nào?
3. `findById` có cần tenant ID, read-your-writes hoặc mức consistency cụ thể không?
4. `delete` có cần xóa cache, cạnh graph, tombstone/TTL hoặc gửi event thông báo không?
5. Nếu một lệnh thành công và lệnh ở kho khác thất bại, nghiệp vụ chấp nhận trạng thái trung gian nào?

**Gợi ý hướng thiết kế:** bỏ `search` tổng quát và thay bằng các port theo mẫu truy vấn đã thống nhất, ví dụ `searchProducts(tenantId, filters, cursor)`, `recentDeviceEvents(deviceId, bucket, limit)`, `findRecommendations(userId, depth, limit)`. Mỗi phương thức có input, output, consistency và ngưỡng tải riêng; adapter chọn lệnh và đường truy cập được backend hỗ trợ.

### Tự kiểm tra

- Vì sao `CrudRepository.save` không phải bảo đảm rằng chỉ các property bị thay đổi được ghi?
- Vì sao gọi `findByEventType` trong Cassandra không thay thế việc thiết kế partition key và indexing?
- `Pageable` trong Java có luôn cho phép nhảy đến trang thứ 500 của Cassandra hay không?
- `@Transactional` có tự rollback một lần ghi MongoDB khi lệnh Redis bên ngoài giao dịch thất bại không?
- TTL ở Redis khác TTL index MongoDB và TTL của Cassandra ở những điểm quan trọng nào?
- Tại sao `Mono.just(blockingRepository.findById(id))` vẫn có thể block thread?
- Vì sao kiểm thử bằng mock không chứng minh được query plan, atomicity hoặc khả năng đọc sau ghi?

**Ghi nhớ:** Spring Data giúp các adapter Java có hình thức lập trình gần nhau, nhưng không xóa bỏ bản chất của document, key-value, wide-column và graph. Hãy thiết kế API theo truy vấn nghiệp vụ, xác định rõ ranh giới transaction và consistency, kiểm tra mapping/index/pagination/TTL của từng module, rồi xác minh bằng driver và backend thật. **Tính đúng và hiệu năng phải được kiểm chứng ở tầng datastore**, không suy ra chỉ từ tên annotation hoặc interface Spring Data.
