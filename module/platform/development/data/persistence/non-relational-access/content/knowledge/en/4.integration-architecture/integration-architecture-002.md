# Tổ chức adapter lưu trữ và ranh giới với dịch vụ ứng dụng

## 1. Vấn đề kiến trúc cần giải quyết

Một ứng dụng Java sử dụng MongoDB, Redis, Cassandra hoặc Neo4j cần gọi driver để đọc/ghi dữ liệu. Nếu lớp xử lý nghiệp vụ tạo truy vấn BSON, CQL, Cypher và lệnh Redis trực tiếp, các quyết định về lưu trữ sẽ lan đến mọi phần của ứng dụng. Một thay đổi nhỏ như đổi cache key, thêm chỉ mục hoặc thay đổi chính sách retry có thể khiến nhiều use case phải sửa, khó kiểm thử và khó xác định nơi chịu trách nhiệm khi xảy ra lỗi.

**Adapter lưu trữ** là thành phần kết nối mô hình và nhu cầu của ứng dụng với API cụ thể của một hệ thống lưu trữ. **Ranh giới với dịch vụ ứng dụng** quy định điều gì use case cần yêu cầu và điều gì adapter phải tự xử lý: truy vấn, ánh xạ dữ liệu, quản lý driver, timeout, lỗi kỹ thuật, transaction trong một kho và các ràng buộc về khả năng truy cập.

Bài này thuộc chủ đề **Kiến trúc tích hợp** trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Mục tiêu là giúp ứng dụng Java sử dụng các mô hình document, key–value, wide-column và graph mà vẫn giữ rõ các quy tắc nghiệp vụ, giới hạn giao dịch, tính nhất quán và cách ứng phó với lỗi.

Sau bài học, người học có thể:

- Xác định trách nhiệm của **domain**, **application service**, **port** và **storage adapter**.
- Thiết kế port theo hành vi của use case, có mô tả về khóa, giới hạn truy vấn, kết quả và lỗi.
- Tổ chức adapter cho MongoDB, Redis, Cassandra, Neo4j mà không làm lộ kiểu của driver vào nghiệp vụ.
- Chọn ranh giới transaction phù hợp, đặc biệt khi một use case phải cập nhật nhiều kho.
- Kiểm thử contract, tính nhất quán, retry, timeout và khả năng thay thế adapter.

## 2. Phân chia trách nhiệm: ai quyết định điều gì?

Xét hệ thống thương mại điện tử có chức năng đổi tên sản phẩm, lấy thông tin sản phẩm, ghi nhận lượt xem và gợi ý sản phẩm liên quan.

| Thành phần | Chịu trách nhiệm | Không nên chịu trách nhiệm |
| --- | --- | --- |
| **API/controller** | Xác thực đầu vào, ánh xạ HTTP request/response, mã trạng thái HTTP | Viết truy vấn kho, xử lý transaction của driver |
| **Application service** | Thực hiện use case, điều phối các port, áp dụng chính sách ứng dụng như phân quyền, idempotency và hành vi khi dependency lỗi | Tự tạo `MongoClient`/`CqlSession`, ghép BSON/Cypher/CQL |
| **Domain model/service** | Bất biến nghiệp vụ, quy tắc thay đổi trạng thái, quyết định hợp lệ của thực thể | Hiểu TTL Redis hay partition key Cassandra |
| **Outbound port** | Hợp đồng ứng dụng cần khi đọc/ghi: tham số, kết quả, ngữ nghĩa lỗi, tính nguyên tử mong đợi | Buộc mọi kho dùng chung CRUD và cách truy vấn |
| **Storage adapter** | Chuyển hợp đồng port thành lệnh driver, ánh xạ dữ liệu, chọn khóa/index thích hợp, xử lý lỗi kỹ thuật | Quyết định tùy ý quy tắc nghiệp vụ mới |
| **Infrastructure configuration** | Tạo, cấu hình, chia sẻ, giám sát và đóng client/connection/driver | Tạo client mới cho mỗi thao tác nghiệp vụ |

Có thể nhìn quan hệ phụ thuộc theo mô hình *Ports and Adapters* (hexagonal architecture):

```mermaid
flowchart LR
    HTTP["REST Controller\n(inbound adapter)"] --> UseCase["Application Service\n(use case)"]
    UseCase --> Domain["Domain model\n(business rules)"]
    UseCase --> Ports["Outbound Ports\n(application interfaces)"]
    Ports -. "được hiện thực bởi" .-> Mongo["MongoDB Adapter"]
    Ports -. "được hiện thực bởi" .-> Redis["Redis Adapter"]
    Ports -. "được hiện thực bởi" .-> Cassandra["Cassandra Adapter"]
    Ports -. "được hiện thực bởi" .-> Neo4j["Neo4j Adapter"]
    Mongo --> M[("MongoDB")]
    Redis --> R[("Redis")]
    Cassandra --> C[("Cassandra")]
    Neo4j --> N[("Neo4j")]
```

Mũi tên từ application service đến port biểu diễn **phụ thuộc của mã nguồn**: ứng dụng biết giao diện mà nó cần. Adapter hiện thực giao diện đó và được kết nối tại bước khởi tạo ứng dụng, chẳng hạn qua dependency injection. Vị trí chính xác của port trong package `application.port.out` hoặc `domain.repository` có thể thay đổi theo phong cách dự án; nguyên tắc quan trọng là **mã nghiệp vụ không import kiểu của driver**.

### 2.1. Một cấu trúc package Java có thể sử dụng

```text
com.example.catalog
├── domain
│   ├── Product.java
│   └── ProductName.java
├── application
│   ├── RenameProductService.java
│   ├── GetProductService.java
│   ├── RecordProductViewService.java
│   └── port
│       ├── ProductWriter.java
│       ├── ProductReader.java
│       ├── ProductCache.java
│       ├── ViewEventWriter.java
│       └── RecommendationReader.java
├── adapter
│   ├── in
│   │   └── http/ProductController.java
│   └── out
│       ├── mongo/MongoProductAdapter.java
│       ├── redis/RedisProductCacheAdapter.java
│       ├── cassandra/CassandraViewEventAdapter.java
│       └── neo4j/Neo4jRecommendationAdapter.java
└── config
    └── StorageConfiguration.java
```

Cấu trúc này là một lựa chọn, không phải chuẩn bắt buộc. Với ứng dụng nhỏ, có thể nhóm theo tính năng thay vì tạo hàng chục package. Tránh để cấu trúc thư mục làm lu mờ quy tắc nghiệp vụ và những dependency thực sự.

## 3. Thiết kế port xuất phát từ use case, không từ driver

### 3.1. Port nên thể hiện câu hỏi nghiệp vụ

Một interface `GenericRepository<T>` với `save`, `findAll`, `deleteAll` và `join` nghe có vẻ tái sử dụng được, nhưng những khả năng đó rất khác nhau giữa MongoDB, Redis, Cassandra và Neo4j. Cố ép tất cả vào cùng một giao diện thường khiến caller tin rằng thao tác hoặc transaction có ngữ nghĩa giống nhau ở mọi kho.

Hãy bắt đầu từ các use case cụ thể:

- Khách cần xem thông tin sản phẩm theo mã.
- Người quản trị cần đổi tên sản phẩm nếu phiên bản hiện tại còn khớp.
- Dịch vụ ghi lượt xem theo thiết bị và thời gian.
- Dịch vụ gợi ý lấy các sản phẩm liên quan đến một sản phẩm.

Một số port có thể viết bằng Java 17 như sau:

```java
public record Product(
    String id,
    String name,
    long priceVnd,
    long version
) {}

public record ViewEvent(
    String eventId,
    String deviceId,
    Instant occurredAt,
    String productId
) {}

public interface ProductReader {
    Optional<Product> findById(String productId);
}

public interface ProductWriter {
    // Phải ghi sản phẩm và ý định phát sự kiện atomically,
    // trong một transaction của cùng kho lưu trữ nguồn.
    RenameResult renameAndRecordEvent(
        String productId,
        String newName,
        long expectedVersion,
        String requestId
    );
}

public interface ProductCache {
    Optional<Product> findById(String productId);
    void put(Product product, Duration ttl);
    void evict(String productId);
}

public interface ViewEventWriter {
    void append(ViewEvent event);
}

public interface RecommendationReader {
    List<String> findRelatedProductIds(String productId, int limit);
}
```

Các kiểu `Product`, `ViewEvent`, `RenameResult` là kiểu **của ứng dụng**. Chúng không chứa `org.bson.Document`, `RedisCommands`, `com.datastax.oss.driver.api.core.cql.Row` hay `org.neo4j.driver.Record`. Khi thay adapter, service vẫn làm việc với cùng hợp đồng.

Giới hạn `limit` trong `RecommendationReader` biểu diễn yêu cầu use case: không trả một đồ thị không giới hạn. `ViewEventWriter.append` cần định nghĩa điều gì có nghĩa là “đã ghi thành công” (đã được một kho xác nhận hay mới vào hàng đợi). Với các thao tác bất đồng bộ, có thể dùng port riêng để diễn đạt trạng thái **accepted** thay vì ngầm coi là đã lưu bền.

### 3.2. Hợp đồng port cần nói rõ hơn tên phương thức

Ví dụ `ProductWriter.renameAndRecordEvent` phải quy định:

| Vấn đề hợp đồng | Quy tắc minh họa |
| --- | --- |
| Định danh | `productId` xác định duy nhất sản phẩm trong phạm vi sở hữu |
| Điều kiện cập nhật | Chỉ đổi tên nếu `version == expectedVersion` |
| Tính nguyên tử | Bản ghi sản phẩm và bản ghi outbox cùng commit hoặc cùng rollback |
| Kết quả | `UPDATED`, `NOT_FOUND`, `VERSION_CONFLICT`; nếu thất bại kỹ thuật, ném lỗi đã được phân loại |
| Yêu cầu lặp | `requestId` giúp nhận diện yêu cầu trùng; cần chính sách rõ về kết quả trả lại |
| Thời gian thực thi | Có timeout/budget được cấu hình và truyền qua luồng gọi theo nền tảng sử dụng |
| Tác động bên ngoài | Không ghi trực tiếp Neo4j/Redis như một phần giao dịch nguồn |

**Hợp đồng tốt mô tả tính chất có thể kiểm chứng**, không chỉ khai báo kiểu tham số. Nhờ đó adapter hoặc thư viện driver có thể thay mà service không phải học lại mọi tình huống lỗi.

### 3.3. Tách command và query khi nhu cầu khác nhau

Không nhất thiết dùng cùng một port cho ghi nguồn và đọc bản chiếu. Ví dụ:

- `ProductWriter` ghi dữ liệu có thẩm quyền trong MongoDB.
- `ProductReader` truy vấn thông tin chuẩn từ MongoDB.
- `ProductCache` đọc/ghi Redis như một thành phần tăng tốc.
- `RecommendationReader` đọc quan hệ đã dựng trong Neo4j.

Việc tách các cổng giúp service thể hiện rõ truy vấn nào chịu được dữ liệu trễ. Tuy nhiên, **tách port không bắt buộc tách microservice**: cả bốn adapter có thể ở trong cùng một ứng dụng Java nếu phù hợp quy mô vận hành.

## 4. Application service giữ luồng use case và quy tắc nghiệp vụ

Ví dụ người quản trị đổi tên sản phẩm. Một application service nên xử lý việc xác thực quyền gọi use case (hoặc phối hợp với thành phần phân quyền), validate yêu cầu, thực thi quy tắc nghiệp vụ và gọi port đúng hợp đồng.

```java
public final class RenameProductService {
    private final ProductWriter productWriter;

    public RenameProductService(ProductWriter productWriter) {
        this.productWriter = productWriter;
    }

    public RenameResult execute(
        String productId,
        String newName,
        long expectedVersion,
        String requestId
    ) {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Missing product id");
        }
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Missing product name");
        }
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("Missing request id");
        }

        // Quy tắc domain phức tạp hơn nên đặt trong Product/ProductName.
        return productWriter.renameAndRecordEvent(
            productId,
            newName.trim(),
            expectedVersion,
            requestId
        );
    }
}
```

Để mã ví dụ tập trung vào ranh giới, `RenameResult` có thể được khai báo như:

```java
public enum RenameResult {
    UPDATED,
    NOT_FOUND,
    VERSION_CONFLICT,
    ALREADY_APPLIED
}
```

**Chú ý:** `ALREADY_APPLIED` chỉ có ý nghĩa nếu adapter thực sự lưu và tra được kết quả của `requestId` đã hoàn tất. Chỉ truyền một chuỗi request ID qua interface không làm thao tác tự động idempotent.

Với quy tắc domain như “không cho phép đổi tên khi sản phẩm đã bị khóa pháp lý”, application service cần tải hoặc kiểm tra trạng thái domain và bảo đảm quy tắc vẫn đúng tại lúc cập nhật. Kiểm tra từ một bản đọc cũ rồi ghi không điều kiện có thể gây lỗi *time-of-check/time-of-use*. Có thể dùng optimistic locking, điều kiện cập nhật nguyên tử hoặc thực hiện kiểm tra trong cùng transaction.

## 5. MongoDB adapter: chuyển port thành truy vấn tài liệu

MongoDB phù hợp khi sản phẩm là một tài liệu có cấu trúc và cần truy vấn theo thuộc tính, nhưng adapter phải chịu trách nhiệm chuyển mô hình Java sang BSON và ngược lại.

### 5.1. Adapter đọc

Ví dụ dưới đây dùng MongoDB Java Sync Driver. `MongoCollection<Document>` được cấu hình và truyền vào adapter; ứng dụng không tạo kết nối mới ở mỗi request.

```java
public final class MongoProductReader implements ProductReader {
    private final MongoCollection<Document> products;

    public MongoProductReader(MongoCollection<Document> products) {
        this.products = products;
    }

    @Override
    public Optional<Product> findById(String productId) {
        Document doc = products.find(
            Filters.eq("_id", productId)
        ).first();

        if (doc == null) {
            return Optional.empty();
        }

        return Optional.of(new Product(
            doc.getString("_id"),
            doc.getString("name"),
            doc.getLong("priceVnd"),
            doc.getLong("version")
        ));
    }
}
```

Giả định schema sử dụng `_id` dạng `String` và hai trường `priceVnd`, `version` lưu dạng BSON Int64. Nếu dữ liệu cũ dùng `ObjectId` hoặc Int32, adapter cần mapper tương thích hoặc migration; không nên âm thầm ép kiểu rồi che lỗi dữ liệu.

Mọi quy tắc BSON, tên field, index, schema và chuyển kiểu nằm bên trong adapter. Vì truy vấn theo `_id`, MongoDB có chỉ mục mặc định trên trường này. Nếu bổ sung tìm kiếm theo danh mục hoặc giá, cần một query port riêng với filter/sort/pagination rõ ràng và chỉ mục phù hợp.

### 5.2. Ghi nguyên tử trong phạm vi một kho

Giả sử một lần đổi tên phải cập nhật tài liệu sản phẩm và tạo bản ghi outbox để sau đó đồng bộ cache hoặc bản chiếu Neo4j. Giao diện `ProductWriter` có thể thể hiện **một thao tác nghiệp vụ nguyên tử**; MongoDB adapter hiện thực bằng transaction trong MongoDB, không đẩy `ClientSession` lên application service.

Một đoạn mã rút gọn minh họa lõi thao tác của adapter:

```java
// Thực hiện trong MongoDB adapter.
// MongoClient, products, outbox đã được inject.
// Hệ MongoDB phải được triển khai với hỗ trợ transaction.
try (ClientSession session = mongoClient.startSession()) {
    Boolean updated = session.withTransaction(() -> {
        UpdateResult result = products.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", productId),
                Filters.eq("version", expectedVersion)
            ),
            Updates.combine(
                Updates.set("name", newName),
                Updates.inc("version", 1L)
            )
        );

        if (result.getModifiedCount() == 0L) {
            return false;
        }

        outbox.insertOne(
            session,
            new Document("eventId", requestId)
                .append("productId", productId)
                .append("version", expectedVersion + 1L)
                .append("type", "ProductRenamed")
                .append("newName", newName)
                .append("published", false)
        );
        return true;
    });
}
```

Đoạn mã chỉ minh họa **ranh giới transaction**, chưa phải hiện thực đầy đủ của `ProductWriter`: cần phân biệt `NOT_FOUND` với `VERSION_CONFLICT`, áp dụng idempotency có ràng buộc duy nhất trên `requestId`, xử lý kết quả transaction không chắc chắn do lỗi mạng và chuyển ngoại lệ driver thành lỗi ở ranh giới ứng dụng. Nếu driver tự thử lại toàn bộ callback khi gặp lỗi transaction có thể retry, callback không nên tạo tác dụng phụ ngoài MongoDB.

Điểm quan trọng là service yêu cầu “đổi tên và ghi ý định phát sự kiện”, adapter bảo đảm hai thay đổi cùng nằm trong **một ranh giới transaction được MongoDB hỗ trợ**. Redis và Neo4j không nằm trong transaction này.

### 5.3. Nơi đặt chính sách giao dịch

Không có quy tắc rằng mọi transaction phải mở trong application service hay luôn phải mở trong adapter. Hãy xét nhu cầu:

- Nếu một use case chỉ cập nhật một tài liệu, một thao tác cập nhật nguyên tử theo điều kiện có thể đã đủ.
- Nếu use case cần ghi nhiều collection trong cùng MongoDB, có thể cung cấp một port nghiệp vụ nguyên tử hoặc một abstraction `UnitOfWork` đủ cụ thể, trong đó adapter quản lý `ClientSession`.
- Nếu use case phải ghi cả MongoDB và Neo4j, không được giả định một transaction MongoDB sẽ rollback được Neo4j. Cần mô hình outbox, consumer, saga hoặc thay đổi ranh giới sở hữu tùy nghiệp vụ.

Một `UnitOfWork` tổng quát không nên biến application layer thành nơi giữ đối tượng transaction của MongoDB, Neo4j hoặc Cassandra.

## 6. Redis adapter: cache là cơ chế hỗ trợ đọc

Redis thường dùng cho key–value, TTL, counter và cấu trúc dữ liệu truy cập nhanh. Một `ProductCache` adapter nên thống nhất quy tắc đặt khóa, serializer, TTL và cách xử lý cache miss.

### 6.1. Ví dụ adapter dùng Lettuce

Ví dụ dùng `RedisCommands<String, String>` của Lettuce; kết nối được cấu hình, tái sử dụng và quản lý ở infrastructure.

```java
public final class RedisProductCache implements ProductCache {
    private final RedisCommands<String, String> redis;
    private final ProductJsonCodec codec;

    public RedisProductCache(
        RedisCommands<String, String> redis,
        ProductJsonCodec codec
    ) {
        this.redis = redis;
        this.codec = codec;
    }

    private String key(String productId) {
        return "product:v1:" + productId;
    }

    @Override
    public Optional<Product> findById(String productId) {
        return Optional.ofNullable(redis.get(key(productId)))
            .map(codec::decode);
    }

    @Override
    public void put(Product product, Duration ttl) {
        long seconds = ttl.getSeconds();
        if (seconds <= 0L) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        redis.setex(
            key(product.id()),
            seconds,
            codec.encode(product)
        );
    }

    @Override
    public void evict(String productId) {
        redis.del(key(productId));
    }
}
```

`ProductJsonCodec` là abstraction do ứng dụng định nghĩa để encode/decode `Product`, không phải API sẵn có của Lettuce. Phải xử lý lỗi deserialize, version định dạng, kích thước value và khả năng nội dung cache cũ không phù hợp schema hiện tại.

### 6.2. Cache-aside trong application service

Use case đọc sản phẩm có thể chấp nhận cache thất bại và quay lại nguồn, nhưng đây là **chính sách của use case**, không phải đặc tính tự nhiên của Redis:

```java
public final class GetProductService {
    private final ProductCache cache;
    private final ProductReader source;

    public GetProductService(ProductCache cache, ProductReader source) {
        this.cache = cache;
        this.source = source;
    }

    public Optional<Product> execute(String productId) {
        try {
            Optional<Product> cached = cache.findById(productId);
            if (cached.isPresent()) {
                return cached;
            }
        } catch (CacheUnavailableException ignored) {
            // Cache là tùy chọn đối với use case đọc này.
            // Adapter/observability ghi nhận nguyên nhân kỹ thuật.
        }

        Optional<Product> product = source.findById(productId);
        product.ifPresent(value -> {
            try {
                cache.put(value, Duration.ofSeconds(60));
            } catch (CacheUnavailableException ignored) {
                // Không làm hỏng kết quả đọc đã lấy từ nguồn.
            }
        });
        return product;
    }
}
```

`CacheUnavailableException` là ngoại lệ ứng dụng/port được adapter ánh xạ từ lỗi kết nối hoặc timeout Redis. **Không bắt mọi `RuntimeException` rồi lặng lẽ bỏ qua**, vì lỗi mapper hay dữ liệu sai schema có thể chỉ ra một vấn đề cần xử lý khác.

Mẫu trên vẫn có nguy cơ **stale cache**: nếu sản phẩm vừa thay đổi ở MongoDB, giá trị Redis có thể chưa bị xóa hoặc có thể bị ghi lại bởi một đọc đồng thời cũ. TTL, xóa cache theo sự kiện, version check và đọc nguồn ở bước quan trọng phải được lựa chọn theo mức nhất quán yêu cầu. Cache sản phẩm không nên được dùng để quyết định giá thanh toán nếu nghiệp vụ cần xác nhận giá mới nhất.

## 7. Cassandra adapter: hợp đồng phải ăn khớp với partition key

Cassandra là mô hình wide-column hướng truy cập theo partition key và clustering columns. Vì vậy, port đọc không nên hứa hẹn một `findAllByAnyField` tổng quát nếu mô hình bảng không hỗ trợ.

Giả sử use case ghi sự kiện xem sản phẩm và đọc 50 sự kiện gần nhất của một thiết bị trong một ngày.

```sql
CREATE TABLE product_views_by_device_day (
    device_id text,
    event_day date,
    occurred_at timestamp,
    event_id text,
    product_id text,
    PRIMARY KEY (
        (device_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
```

Ở đây `(device_id, event_day)` là partition key; các hàng trong phân vùng được sắp xếp theo thời điểm và event ID. Thêm `event_day` để giới hạn kích thước phân vùng trong trường hợp tải phù hợp; vẫn phải đo số sự kiện trên mỗi thiết bị/ngày.

### 7.1. Port theo đường truy cập

```java
public interface ViewEventQueries {
    List<ViewEvent> newestByDeviceAndDay(
        String deviceId,
        LocalDate eventDay,
        int limit
    );
}
```

Port làm rõ rằng ứng dụng **phải biết device ID và ngày**. Nếu cần truy vấn theo `product_id`, hãy đánh giá bảng khác phục vụ truy vấn hoặc một hệ thống phân tích khác, thay vì tự ý dùng lọc phía server kém hiệu quả trên khối dữ liệu lớn.

### 7.2. Adapter với Java Driver

Ví dụ sử dụng Apache Cassandra Java Driver 4.x với session đã được tạo ở infrastructure:

```java
public final class CassandraViewEventReader
        implements ViewEventQueries {
    private final CqlSession session;
    private final PreparedStatement selectRecent;

    public CassandraViewEventReader(CqlSession session) {
        this.session = session;
        this.selectRecent = session.prepare(
            "SELECT event_id, product_id, occurred_at " +
            "FROM product_views_by_device_day " +
            "WHERE device_id = ? AND event_day = ? LIMIT ?"
        );
    }

    @Override
    public List<ViewEvent> newestByDeviceAndDay(
        String deviceId, LocalDate day, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit 1..100");
        }

        BoundStatement stmt = selectRecent.bind(
            deviceId, day, limit
        );

        List<ViewEvent> result = new ArrayList<>();
        for (Row row : session.execute(stmt)) {
            result.add(new ViewEvent(
                row.getString("event_id"),
                deviceId,
                row.getInstant("occurred_at"),
                row.getString("product_id")
            ));
        }
        return result;
    }
}
```

Đoạn mã không thể hiện cấu hình contact points, local datacenter, xác thực, timeout hay consistency level; các thiết lập đó thuộc cấu hình infrastructure và quyết định theo SLO. Nếu kết quả có thể vượt giới hạn trang, adapter cần một cơ chế paging token được thiết kế rõ, có thể dùng token mờ cho application layer; tránh làm lộ toàn bộ `PagingState` của driver vào domain.

Cassandra không bảo đảm transaction giống một RDBMS đa bảng. Khi adapter nhận lệnh ghi, cần nêu rõ consistency level, khả năng retry an toàn, tính idempotent của khóa sự kiện và xử lý timestamp. Gắn ID sự kiện cố định giúp ghi lại cùng một bản ghi xác định dễ kiểm soát hơn việc tạo ID mới mỗi lần retry.

## 8. Neo4j adapter: che Cypher, lộ câu hỏi về quan hệ

Neo4j biểu diễn thực thể bằng node và relationship. Ứng dụng nên hỏi một port về **kết quả nghiệp vụ** như “sản phẩm liên quan”, thay vì bắt mọi service biết ngôn ngữ Cypher.

```java
public final class Neo4jRecommendationReader
        implements RecommendationReader {
    private final Driver driver;

    public Neo4jRecommendationReader(Driver driver) {
        this.driver = driver;
    }

    @Override
    public List<String> findRelatedProductIds(
        String productId, int limit
    ) {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("limit 1..50");
        }

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (p:Product {id: $productId})" +
                    "-[:RELATED_TO]->(related:Product) " +
                    "RETURN related.id AS id LIMIT $limit",
                    Map.of(
                        "productId", productId,
                        "limit", limit
                    )
                ).list(record -> record.get("id").asString())
            );
        }
    }
}
```

Ví dụ dùng Neo4j Java Driver với truy vấn tham số. Tên label, quan hệ và thuộc tính là chi tiết của adapter. Cần index hoặc uniqueness constraint cho `Product.id` nếu truy vấn thường bắt đầu bằng mã sản phẩm. Ngoài ra, phải kiểm tra số cạnh đi qua, chiều sâu quan hệ và giới hạn kết quả để tránh truy vấn quá tải.

Nếu projection Neo4j được cập nhật chậm hơn MongoDB, `RecommendationReader` nên được xem là đường đọc **có thể trễ**. Không nên dùng một query từ graph để xác nhận trạng thái đơn hàng hoặc giá phải trả ở thời điểm giao dịch.

## 9. Đặt ranh giới giao dịch và nhất quán ở đúng chỗ

### 9.1. Không có transaction tự động xuyên bốn adapter

Giả sử một use case gọi tuần tự:

```java
productWriter.renameAndRecordEvent(...);
productCache.evict(productId);
graphProjection.updateProductName(...);
```

Nếu MongoDB đã commit nhưng Redis hoặc Neo4j báo lỗi, việc ném exception trong Java **không rollback được bản ghi MongoDB**. Tương tự, một annotation transaction của framework chỉ có tác dụng trong phạm vi transaction manager và tài nguyên được quản lý đúng cách; không mặc nhiên tạo transaction phân tán giữa MongoDB, Redis, Cassandra và Neo4j.

Phân biệt ba trường hợp:

| Nhu cầu | Ranh giới phù hợp | Điểm phải thiết kế |
| --- | --- | --- |
| Sửa nhiều trường trong một tài liệu MongoDB | Một thao tác cập nhật tài liệu nguyên tử | Điều kiện phiên bản và bất biến nghiệp vụ |
| Sửa tài liệu nguồn và ghi outbox trong MongoDB | Transaction trong MongoDB | Quyền sở hữu dữ liệu, outbox, retry transaction |
| Cập nhật dữ liệu nguồn rồi đồng bộ Redis/Neo4j/Cassandra | Commit nguồn, phát sự kiện, consumer/projection | Eventual consistency, idempotency, replay, reconciliation |

Nếu nghiệp vụ thực sự cần nhiều hệ độc lập cùng xác nhận, phải xét kiến trúc workflow/saga, bước bù, hoặc giới hạn lại một nguồn ghi; **đừng gọi ba adapter rồi gọi đó là “một transaction”**.

### 9.2. Đặt outbox vào ranh giới adapter nguồn

Một flow cụ thể:

```mermaid
sequenceDiagram
    participant API as REST Controller
    participant S as RenameProductService
    participant P as ProductWriter Port
    participant M as MongoDB Adapter
    participant O as Outbox Publisher
    participant B as Broker
    participant C as Projection Consumers
    API->>S: rename(productId, newName, expectedVersion)
    S->>P: renameAndRecordEvent(...)
    P->>M: Adapter implementation
    M->>M: Transaction: update product + outbox
    M-->>S: UPDATED
    S-->>API: Success
    O->>M: Read committed outbox
    O->>B: Publish eventId + aggregateVersion
    B-->>C: Deliver (may repeat)
    C->>C: Idempotent apply to Redis / Neo4j
```

Ứng dụng cần biết kết quả của nguồn; adapter MongoDB quản lý transaction chi tiết. Publisher và consumer thuộc ranh giới tích hợp riêng, có thể chạy trong cùng tiến trình hoặc dịch vụ khác. Trường hợp event trùng, muộn hoặc sai thứ tự phải được xử lý bằng event ID ổn định, phiên bản theo thực thể, checkpoint và khả năng replay.

### 9.3. Lấy dữ liệu từ nguồn nào?

- **Giao dịch quan trọng:** đọc hoặc xác nhận từ nguồn sở hữu trạng thái và ranh giới giao dịch phù hợp.
- **Truy vấn tốc độ cao:** dùng cache nếu nghiệp vụ chịu được một khoảng dữ liệu cũ nhất định.
- **Gợi ý và phân tích:** dùng projection bất đồng bộ khi đã mô tả được thời gian trễ cho phép và cách fallback.

Một giao diện chỉ nói `findById` chưa đủ nếu cùng một dữ liệu tồn tại ở cả nguồn và cache. Tên port hoặc contract cần cho thấy kết quả là **canonical** hay **best-effort/cached**.

## 10. Xử lý lỗi, timeout và retry: dịch lỗi tại ranh giới

Bốn driver có cách báo lỗi khác nhau. Nếu service phải bắt `MongoException`, `RedisCommandTimeoutException`, lỗi CQL và `Neo4jException`, việc đóng gói adapter hầu như mất ý nghĩa.

Hãy định nghĩa các nhóm lỗi ở port/application và bảo đảm adapter ánh xạ nhất quán:

| Loại tình huống | Biểu diễn cho application service | Hành vi |
| --- | --- | --- |
| Không tồn tại | `Optional.empty()` hoặc `NOT_FOUND` | Quyết định response theo use case |
| Xung đột phiên bản | `VERSION_CONFLICT` | Client làm mới dữ liệu trước khi ghi |
| Đầu vào không hợp lệ | Lỗi validate/domain | Không retry |
| Timeout hoặc dependency tạm thời không khả dụng | `StorageUnavailableException` (có metadata phù hợp) | Retry có điều kiện hoặc fallback |
| Lỗi schema/deserialize | `StorageMappingException` | Theo dõi, sửa dữ liệu/mapper; không bỏ qua tùy tiện |
| Vi phạm unique constraint | Kết quả nghiệp vụ hoặc lỗi conflict tương ứng | Phân biệt yêu cầu lặp với xung đột thật |
| Không biết thao tác đã commit chưa | Lỗi “kết quả không xác định” hoặc trạng thái cần đối soát | Dùng idempotency key; kiểm tra trước khi thử lại |

Lỗi có thể được định nghĩa cụ thể hơn nếu use case cần. Không nên biến mọi lỗi thành `null` hoặc `Optional.empty()`: “không tồn tại” khác “không thể liên lạc kho”.

### 10.1. Timeout là ngân sách chung của yêu cầu

Một request có ngân sách 800 ms không nên tuần tự cho phép MongoDB 700 ms, Redis 700 ms và Neo4j 700 ms. Cần cấu hình timeout hợp lý theo **ngân sách end-to-end**, deadline (nếu nền tảng có hỗ trợ) và giới hạn tài nguyên. Dùng circuit breaker hay bulkhead khi thực sự cần bảo vệ đường đọc chính khỏi dependency chậm, nhưng phải xác định trường hợp nào được fallback.

### 10.2. Retry cần nhận biết tính an toàn của lệnh

- Lệnh đọc thường dễ retry hơn nhưng vẫn cần giới hạn số lần, backoff và deadline.
- Lệnh ghi có thể đã commit trước khi client timeout. Retry phải có idempotency hoặc điều kiện phiên bản.
- Driver có thể tự retry một số lỗi. Nếu cả adapter và application service đều retry, số lần gọi thực tế tăng theo tích các tầng. Vì vậy, **chọn một nơi chịu trách nhiệm chính sách retry**, nêu rõ driver còn tự retry những gì.
- Đừng retry vô hạn một lỗi mapping/schema hay điều kiện nghiệp vụ không thỏa mãn.

Một số thao tác như tăng counter không có event ID hay khóa chống trùng có thể tạo tác dụng phụ thêm nếu lặp lại sau timeout.

## 11. Giữ tài nguyên và tính đồng thời ở tầng infrastructure

### 11.1. Vòng đời client

Các driver thường có client hoặc session đủ tốn kém để không tạo/đóng cho từng request:

| Hệ | Cách quản lý phổ biến | Ranh giới cần chú ý |
| --- | --- | --- |
| MongoDB | Tạo `MongoClient` dùng lại, lấy database/collection | Connection pool, timeout, read/write concern |
| Redis (Lettuce) | Quản lý `RedisClient`/connection; cân nhắc thread safety theo API được dùng | Sync/async API, reconnect, backlog, TTL |
| Cassandra | Tạo `CqlSession` dùng lại; prepare statement tái sử dụng | Local datacenter, consistency level, paging, hot partition |
| Neo4j | Tạo `Driver` dùng lại, session/transaction ngắn hạn mỗi tác vụ | Session không chia sẻ tùy tiện giữa luồng, retry transaction, routing |

Các nhận xét trên là khuôn mẫu tổng quát: kiểm tra API/version cụ thể và chính sách thread safety của driver. Ví dụ `Session` của Neo4j không được sử dụng đồng thời tùy tiện như một đối tượng dùng chung, trong khi `Driver` thường được dùng lại.

### 11.2. Chọn sync/async có chủ đích

Không nên khai báo port bất đồng bộ chỉ vì driver hỗ trợ. Quyết định phụ thuộc vào ứng dụng:

- Với ứng dụng Java đồng bộ theo request/thread, một port đồng bộ có thể dễ hiểu và dễ quản lý.
- Với ứng dụng reactive, dùng adapter bất đồng bộ hoặc non-blocking đúng toàn chuỗi; gọi API blocking trong event-loop có thể làm nghẽn luồng.
- Với ghi sự kiện số lượng lớn, xem xét batch, queue, giới hạn in-flight và cơ chế backpressure. `CompletableFuture` tự nó không bảo đảm không-blocking nếu bên trong vẫn gọi driver sync trên thread chung.

Port nên mô tả các đặc tính caller cần, chẳng hạn “trả kết quả khi broker đã xác nhận nhận message” hoặc “trả khi kho đã xác nhận ghi theo cấu hình”, thay vì ngầm đồng nhất `void` với lưu bền.

## 12. Mapping và schema là một phần của adapter contract

Kho NoSQL có thể cho phép schema linh hoạt, nhưng Java vẫn cần hợp đồng dữ liệu rõ ràng.

- **Document:** định nghĩa cách biểu diễn ID, tiền tệ, thời gian, null/missing field, schema version và tài liệu lồng nhau.
- **Key–value:** quy tắc key namespace, TTL, serializer version, giới hạn dung lượng, cách vô hiệu hóa cache.
- **Wide-column:** partition key, clustering order, TTL/tombstone, loại thời gian, consistency và giới hạn phân vùng.
- **Graph:** tên label/relationship, chiều quan hệ, ràng buộc duy nhất, cách cập nhật node/edge và giới hạn đường duyệt.

Ví dụ không nên lưu giá tiền bằng `double` nếu nghiệp vụ yêu cầu chính xác theo đơn vị tiền nhỏ nhất; `long priceVnd` hoặc kiểu tiền tệ phù hợp giúp tránh sai số làm tròn. Nếu MongoDB dùng `ObjectId` còn API dùng `String`, adapter phải định nghĩa phép chuyển đổi và cách xử lý ID sai định dạng.

Khi thay đổi schema, nên hỗ trợ **đọc dữ liệu cũ trong giai đoạn chuyển tiếp**, bổ sung trường mới theo hướng tương thích, backfill có theo dõi, sau đó mới bỏ trường cũ. Không được coi schema linh hoạt là không cần migration.

### 12.1. Index phản ánh các port đọc

| Port | Đường truy cập chính | Quyết định thiết kế/index |
| --- | --- | --- |
| `ProductReader.findById` | MongoDB theo `_id` | Chỉ mục `_id`; mapper đúng loại ID |
| `ProductCache.findById` | Redis theo `product:v1:{id}` | Key namespace, TTL; không có truy vấn lọc tổng quát |
| `ViewEventQueries.newestByDeviceAndDay` | Cassandra theo `(device_id,event_day)` | Partition key, clustering order, giới hạn kích thước |
| `RecommendationReader.findRelatedProductIds` | Neo4j từ `Product.id` rồi duyệt cạnh | Uniqueness/index trên mã, giới hạn số cạnh và kết quả |

Nếu một feature yêu cầu truy vấn mới mà kho hiện tại không hỗ trợ hiệu quả, đó là tín hiệu thay đổi thiết kế storage/projection và có thể thêm **port mới**. Không nên lén triển khai một truy vấn không có index rồi trả danh sách toàn bộ cho application service tự lọc.

## 13. Kiểm thử ranh giới: test điều người gọi được bảo đảm

### 13.1. Unit test cho application service

Dùng fake port để xác minh:

- Tên sản phẩm rỗng bị từ chối trước khi gọi kho.
- `VERSION_CONFLICT` được chuyển thành kết quả use case đúng.
- Cache timeout được fallback theo quy tắc; lỗi nguồn ghi không bị che.
- Dữ liệu từ `RecommendationReader` được giới hạn, không vô tình dùng làm giá thanh toán.

Ví dụ:

```java
@Test
void renameRejectsBlankNameWithoutWriting() {
    ProductWriter writer = (id, name, version, requestId) -> {
        throw new AssertionError("must not write");
    };
    RenameProductService service = new RenameProductService(writer);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.execute("P7", " ", 3L, "req-7")
    );
}
```

Đoạn test giả định JUnit 5 và interface `ProductWriter` là functional interface như ở phần 3.

### 13.2. Contract test cho từng adapter

Fake port không xác nhận được CQL đúng partition key hay MongoDB update có bảo đảm phiên bản. Vì vậy, với adapter quan trọng, cần integration/contract tests trên hệ kho thật trong môi trường test (có thể dùng container test tùy hạ tầng). Các hợp đồng đáng kiểm chứng:

| Adapter | Test có giá trị |
| --- | --- |
| MongoDB | Mapper round-trip; điều kiện version; unique/idempotency; sản phẩm và outbox commit/rollback cùng nhau |
| Redis | Key format, TTL, cache miss, dữ liệu hỏng, outage; hành vi fallback của caller |
| Cassandra | Ghi/đọc theo partition key và clustering order; giới hạn kết quả; retry một event ID |
| Neo4j | Cypher trả ID đúng, giới hạn đường duyệt, transaction và cập nhật projection theo version |
| Luồng sự kiện | Duplicate, out-of-order, replay sau ngắt consumer, backfill và đo propagation lag |

Không cần viết integration test cho mọi dòng mapper không có rủi ro, nhưng cần thử những **cam kết mà unit test không thể chứng minh**.

### 13.3. Thử tình huống lỗi thay vì chỉ happy path

Một bài kiểm thử thiết thực: cho MongoDB commit sản phẩm + outbox, sau đó tắt consumer Neo4j. Xác minh application service trả kết quả ghi nguồn thành công, sự kiện còn có thể phát lại, projection có độ trễ được ghi nhận; khi consumer chạy lại, không cập nhật lùi nếu nhận trùng hoặc sai thứ tự.

Nếu một use case phải trả lỗi khi projection cũ, hợp đồng đó cần được ghi rõ và kiểm thử theo đúng quy tắc nghiệp vụ, không bắt buộc mọi use case phải chấp nhận eventual consistency.

## 14. Quan sát, bảo mật và vận hành

Ranh giới adapter là nơi phù hợp để thu thập **tín hiệu kỹ thuật có kiểm soát**, còn application service ghi nhận kết quả use case:

- Đo latency, timeout, retry, lỗi driver, connection pool và tỉ lệ truy vấn thất bại **theo loại thao tác**; tránh gắn ID sản phẩm/người dùng làm nhãn metric có cardinality quá lớn.
- Gắn correlation ID và trace span qua service, adapter, publisher và consumer để tìm điểm trễ. Không ghi mật khẩu, token Redis, URI chứa secret hoặc payload người dùng vào log.
- Theo dõi số bản ghi outbox chưa phát, tuổi sự kiện cũ nhất, độ trễ projection, cache hit/miss và tỷ lệ lệch phiên bản.
- Cấu hình TLS, tài khoản quyền tối thiểu và secret management riêng cho từng kho; adapter nào cần quyền đọc chỉ nên có quyền đọc.
- Có quy trình backup/restore và schema migration cho dữ liệu gốc; projection phải có kế hoạch rebuild với nguồn đủ lâu, tránh giả định log sự kiện tồn tại vô hạn.
- Khi người dùng yêu cầu xóa dữ liệu, phải có kế hoạch lan truyền thao tác xóa sang cache, graph projection, event store và bản sao theo chính sách lưu giữ.

Không biến mọi câu lệnh trong adapter thành log debug có payload vì điều đó vừa gây tốn tài nguyên vừa tăng rủi ro lộ dữ liệu.

## 15. Khi nào abstraction trở nên quá mức?

Kiến trúc port/adapter hữu ích khi nó làm **ranh giới nghiệp vụ rõ hơn**. Một số dấu hiệu thiết kế quá mức gồm:

- Tạo interface chỉ chuyển tiếp một phương thức mà không có hợp đồng, lý do thay thế hoặc chỗ kiểm thử hữu ích.
- Ép MongoDB, Redis, Cassandra, Neo4j vào một `NoSqlRepository` chung với ngữ nghĩa `save` mơ hồ.
- Bắt service chuyển `Bson`, `BoundStatement` hoặc `Cypher` qua các tầng vì port không phản ánh nhu cầu.
- Che tất cả tính chất quan trọng của kho, khiến caller tưởng giao dịch, pagination và consistency giống nhau.
- Trả `null` với mọi lỗi để giữ interface “đơn giản”, làm mất phân biệt lỗi nghiệp vụ và lỗi hạ tầng.

Có thể chọn một adapter mỏng, thậm chí một repository trực tiếp, nếu hệ nhỏ và ít yêu cầu. Nhưng khi một use case có nhiều nguồn đọc, nhiều chiến lược nhất quán hoặc cần thay đổi driver/schema, **port theo hành vi nghiệp vụ** giúp kiểm soát phạm vi thay đổi.

## 16. Bài tập: thiết kế ranh giới tích hợp cho một use case

Một hệ Java có ba use case:

1. `GET /products/{id}` trả sản phẩm; ưu tiên Redis nhưng có thể đọc MongoDB khi cache lỗi.
2. `PATCH /products/{id}/name` đổi tên với `expectedVersion`; sau commit cần xóa cache và cập nhật tên trên graph.
3. `GET /devices/{id}/views?day=...` trả tối đa 50 lượt xem mới nhất theo ngày từ Cassandra.

**Yêu cầu thực hiện:**

1. Vẽ sơ đồ application services, ports và adapters phù hợp, chỉ ra ai phụ thuộc vào ai.
2. Viết hợp đồng Java cho ba use case, bao gồm kết quả, điều kiện nhập và giới hạn truy vấn.
3. Chỉ ra nơi đặt transaction của use case đổi tên và giải thích vì sao không thể rollback Redis/Neo4j bằng transaction MongoDB.
4. Thiết kế message `ProductRenamed` gồm `eventId`, `productId`, `aggregateVersion`, `name`; nêu cách consumer tránh apply phiên bản cũ.
5. Nêu 3 bài test quan trọng khi Redis mất kết nối, khi MongoDB update version conflict và khi consumer nhận sự kiện trùng.

**Một hướng giải tham khảo:**

```mermaid
flowchart LR
    Controller["HTTP Adapter"] --> Get["GetProductService"]
    Controller --> Rename["RenameProductService"]
    Controller --> Views["GetDeviceViewsService"]

    Get --> CachePort["ProductCache Port"]
    Get --> ReadPort["ProductReader Port"]
    Rename --> WritePort["ProductWriter Port"]
    Views --> ViewsPort["ViewEventQueries Port"]

    CachePort --> Redis["Redis Adapter"]
    ReadPort --> MongoRead["MongoDB Read Adapter"]
    WritePort --> MongoWrite["MongoDB Write + Outbox Adapter"]
    ViewsPort --> Cassandra["Cassandra Adapter"]

    MongoWrite --> Publisher["Outbox Publisher"]
    Publisher --> Consumer["Idempotent Projection Consumer"]
    Consumer --> Neo4j["Neo4j Projection"]
    Consumer --> Redis
```

- `GetProductService` dùng cache-aside, coi cache không khả dụng là cơ hội đọc nguồn; phải ghi nhận lỗi cache, giữ timeout phù hợp và không che lỗi nguồn.
- `RenameProductService` kiểm tra đầu vào/permission; port ghi nguồn bảo đảm MongoDB document và outbox cùng commit. Sau đó một consumer bất đồng bộ xử lý invalidate Redis và update Neo4j theo event ID/version.
- `GetDeviceViewsService` giới hạn `limit <= 50`, ép người gọi cung cấp ngày và thiết bị; Cassandra adapter sử dụng partition key phù hợp.
- Test trọng yếu: fallback Redis có kết quả từ MongoDB; update có version không khớp không ghi event; event `version=12` đến sau `version=13` không làm graph trở lại trạng thái cũ.

## 17. Ghi nhớ

- **Application service điều phối use case và quy tắc nghiệp vụ; adapter phụ trách driver, truy vấn, mapping, connection và lỗi kỹ thuật.**
- **Port là hợp đồng theo hành vi sử dụng**, nên biểu diễn định danh, kết quả, giới hạn, xung đột phiên bản, tính nhất quán và khả năng retry, thay vì mô phỏng CRUD tổng quát cho mọi kho.
- **MongoDB, Redis, Cassandra và Neo4j khác nhau về mô hình truy cập.** Adapter phải tận dụng đặc tính của từng kho mà không làm rò rỉ chi tiết driver vào domain/application.
- **Transaction có ranh giới rõ.** Ghi MongoDB và outbox có thể cùng transaction khi môi trường hỗ trợ; cập nhật Redis, Neo4j hoặc Cassandra sau đó cần cơ chế phối hợp riêng.
- **Lỗi và dữ liệu cũ là một phần contract.** Phân biệt không tìm thấy, xung đột, dependency tạm lỗi, kết quả ghi không xác định; retry có giới hạn và idempotency.
- **Kiểm thử từ hợp đồng ra ngoài:** unit test use case với fake port, contract/integration test cho driver/schema và thử lỗi đồng bộ trên luồng thực tế.
