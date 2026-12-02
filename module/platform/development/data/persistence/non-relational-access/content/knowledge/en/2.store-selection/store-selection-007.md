# Khi nào dùng nhiều loại kho và chi phí phối hợp dữ liệu

## 1. Bối cảnh: một ứng dụng, nhiều nhu cầu truy cập

Trong một ứng dụng Java, lựa chọn kho dữ liệu không chỉ là so sánh Redis, MongoDB, Cassandra và Neo4j rồi chọn sản phẩm “nhanh nhất”. Một tính năng thường có nhiều đường đọc/ghi với đặc tính khác nhau: dữ liệu giao dịch cần chính xác, dữ liệu cache cần phản hồi nhanh, chuỗi sự kiện tăng liên tục và quan hệ giữa thực thể cần được duyệt nhiều bước.

**Polyglot persistence** là cách chủ động sử dụng nhiều mô hình/kho lưu trữ, mỗi kho phục vụ một nhóm nhu cầu rõ ràng. Cách này có thể cải thiện hiệu năng hoặc đơn giản hóa một số truy vấn, nhưng đồng thời phát sinh chi phí sao chép, đồng bộ, theo dõi, sửa lỗi và bảo đảm tính đúng đắn của dữ liệu.

Bài học tập trung vào một câu hỏi thực hành:

> **Khi nào lợi ích của việc bổ sung một kho dữ liệu mới đủ lớn để chấp nhận chi phí phối hợp dữ liệu giữa các kho?**

Sau bài học, người học có thể:
- Nhận diện tình huống nên giữ một kho và tình huống đáng cân nhắc nhiều kho.
- Xác định **nguồn sự thật** (*source of truth*) và những bản sao dữ liệu chỉ phục vụ đọc.
- Phân tích cơ chế **cache-aside**, **transactional outbox**, consumer **idempotent** và **eventual consistency**.
- Tính được phần chi phí từ bản sao dữ liệu, lưu lượng sự kiện, độ trễ và vận hành.
- Thiết kế cách ứng dụng Java ứng phó với ghi một phần, retry, dữ liệu cũ, sự kiện trùng và sự kiện đến sai thứ tự.

### Ví dụ xuyên suốt

Một sàn thương mại điện tử có các nhu cầu:

| Nhu cầu | Truy cập chính | Kho có thể phù hợp |
| --- | --- | --- |
| Chỉnh sửa thông tin sản phẩm, cập nhật giá niêm yết | Đọc/ghi thực thể theo mã; lọc thuộc tính sản phẩm | **MongoDB** cho dữ liệu sản phẩm chính |
| Trả thông tin sản phẩm phổ biến trong vài mili giây | Lấy bằng khóa, chịu được cache miss | **Redis** làm cache |
| Lưu và truy xuất nhiều sự kiện xem sản phẩm theo thiết bị/ngày | Ghi liên tục; lấy theo khóa phân vùng và thời gian | **Cassandra** làm bản ghi sự kiện/truy vấn theo thời gian |
| Tìm các sản phẩm thường được xem cùng hoặc có quan hệ với nhau | Duyệt nhiều bước qua các liên kết | **Neo4j** làm mô hình đồ thị phục vụ gợi ý |

Đây là **ứng viên kiến trúc**, chưa phải quyết định bắt buộc. Nếu quy mô nhỏ, một MongoDB có chỉ mục phù hợp và cache trong tiến trình có thể đã đủ. Mỗi kho thêm vào phải giải quyết được một giới hạn có đo lường.

## 2. Bắt đầu bằng một kho, chỉ tách khi có nhu cầu rõ

Sử dụng nhiều công nghệ lưu trữ nên là **quyết định có căn cứ**, không phải mục tiêu tự thân. Một kho dữ liệu đơn giản thường có ưu điểm: ít kết nối, ít cách xử lý lỗi, ít bản sao phải đồng bộ và dễ xác định giao dịch có thành công hay không.

### 2.1. Những dấu hiệu đáng thêm kho

1. **Mẫu truy vấn khác biệt lớn.** Kho hiện tại lưu thực thể tốt, nhưng truy vấn qua nhiều cạnh của đồ thị rất đắt; hoặc quét hàng tỷ sự kiện theo thời gian gây ảnh hưởng đến truy vấn nghiệp vụ.
2. **Yêu cầu tải khác biệt.** Cache giảm số lần đọc vào kho chính, hoặc kho sự kiện tách tải ghi phân tích khỏi tải ghi giao dịch.
3. **Mục tiêu giữ dữ liệu khác nhau.** Session cần TTL ngắn; đơn hàng cần lưu lâu; sự kiện phân tích giữ theo chính sách riêng.
4. **Cách mở rộng khác nhau.** Dịch vụ sản phẩm tăng theo số thực thể; luồng sự kiện tăng theo số sự kiện mỗi giây; gợi ý tăng theo số cạnh cần duyệt.
5. **Có yêu cầu độc lập về khả dụng và hiệu năng.** Hệ gợi ý chậm không được làm API thanh toán thất bại; hệ phân tích ngừng cập nhật không được chặn việc tra cứu sản phẩm chính.

Các dấu hiệu trên chỉ là điều kiện để **đánh giá**. Cần đo truy vấn, chi phí và các phương án đơn giản hơn trước khi tách.

### 2.2. Khi nào chưa nên dùng nhiều kho?

| Tình huống | Cách thử trước |
| --- | --- |
| Truy vấn chậm do thiếu chỉ mục | Thiết kế/chỉnh chỉ mục, xem kế hoạch truy vấn và phân trang |
| Lượng dữ liệu còn nhỏ, tải nhẹ | Dùng một hệ dữ liệu, giữ mô hình nhất quán dễ hiểu |
| Chỉ cần vài phép truy vấn phân tích định kỳ | Thử aggregation, batch export hoặc hệ phân tích dùng chung hiện có |
| Quan hệ chỉ gồm một đến hai bảng liên kết đơn giản | Xem xét truy vấn và chỉ mục trong kho hiện tại |
| Cần thao tác cập nhật nhiều thực thể **cùng thành công hoặc cùng thất bại** | Ưu tiên giữ trong một ranh giới giao dịch đã được kho chính hỗ trợ |
| Chưa có cách giám sát, sao lưu và khôi phục kho thứ hai | Hoàn thiện năng lực vận hành trước khi mở rộng kiến trúc |

**Nguyên tắc:** chỉ đưa kho mới vào sau khi đã xác định được truy vấn nó sẽ phục vụ, chỉ số đánh giá thành công và cơ chế sửa dữ liệu khi bản sao lệch nguồn.

## 3. Quyền sở hữu dữ liệu: một sự thật, nhiều cách đọc

Kiến trúc nhiều kho dễ sai nhất khi các kho **cùng được phép tự ý thay đổi một thuộc tính nghiệp vụ**. Giả sử giá sản phẩm nằm ở cả MongoDB, Redis và Neo4j. Nếu từng kho nhận yêu cầu sửa giá độc lập thì giá nào đúng khi chúng không khớp nhau?

Một hướng thiết kế rõ ràng là:

- **MongoDB** sở hữu bản ghi sản phẩm chính và quyết định kết quả cập nhật tên, giá, trạng thái.
- **Redis** giữ bản sao có TTL để tăng tốc đọc; có thể bị xóa và tạo lại.
- **Neo4j** giữ các nút/quan hệ cần cho truy vấn gợi ý; thuộc tính sản phẩm trên nút chỉ là bản chiếu (*projection*) phục vụ đồ thị.
- **Cassandra** lưu sự kiện truy cập và hỗ trợ các truy vấn theo thiết bị/ngày; đây có thể là dữ liệu nghiệp vụ riêng có **nguồn gốc sự kiện** riêng, không mặc nhiên là bản sao của tài liệu MongoDB.

### 3.1. Sơ đồ luồng dữ liệu tham khảo

```mermaid
flowchart LR
    API["Java API"] -->|Lệnh ghi sản phẩm| Mongo[("MongoDB\nsản phẩm gốc")]
    API -->|Đọc theo khóa| Redis[("Redis\ncache sản phẩm")]
    API -->|Cache miss| Mongo
    Mongo -->|Outbox sau commit| Publisher["Outbox publisher"]
    Publisher --> Bus[("Event stream / broker")]
    Bus --> Graph["Neo4j consumer\nprojection"]
    Bus --> Cache["Cache invalidation consumer"]
    Cache --> Redis
    API -->|Sự kiện xem sản phẩm| Ingest["Ingestion pipeline"]
    Ingest --> EventBus[("Event stream")]
    EventBus --> History["Cassandra consumer\nsự kiện theo thiết bị/ngày"]
    EventBus --> Graph
```

Không nên hiểu sơ đồ rằng MongoDB, Redis, Cassandra và Neo4j đều bắt buộc phải có hoặc dữ liệu trong bốn kho phải giống nhau. Có hai kiểu liên kết khác biệt:

**Bản sao dữ liệu (projection):** cùng một sự thật nguồn được biểu diễn theo cấu trúc phục vụ truy vấn khác. Ví dụ tên sản phẩm trên Neo4j có thể được cập nhật từ sự kiện `ProductRenamed` của MongoDB.

**Dữ liệu nghiệp vụ khác nhau:** luồng `ProductViewed` phát sinh từ hành vi xem sản phẩm, do hệ thu nhận sự kiện sở hữu. Cassandra lưu lịch sử; Neo4j có thể dựng quan hệ `VIEWED`/`SIMILAR` từ luồng đó. Không cần MongoDB làm chủ từng lượt xem.

### 3.2. Lập bảng quyền sở hữu ngay từ đầu

| Loại dữ liệu | Chủ sở hữu / nguồn gốc | Bản sao, chỉ mục phụ | Ai được ghi trực tiếp? | Cách phục hồi |
| --- | --- | --- | --- | --- |
| Tên/giá/trạng thái sản phẩm | MongoDB | Redis cache; metadata trong Neo4j | Dịch vụ Product | Xây lại cache/graph projection từ nguồn hoặc sự kiện |
| Session đăng nhập | Redis hoặc dịch vụ session được chọn | Thường không cần bản sao sản phẩm | Dịch vụ Identity/Session | Chính sách đăng nhập lại hoặc lưu bền theo yêu cầu |
| Lượt xem sản phẩm | Hệ thu nhận sự kiện | Cassandra; liên kết trong Neo4j | Event ingestor | Replay event log còn lưu hoặc từ kho sự kiện có bản gốc |
| Quan hệ người dùng tự tạo | Cần quyết định rõ một nguồn sở hữu | Bản chiếu trên graph nếu dữ liệu gốc ở nơi khác | Dịch vụ quan hệ được chỉ định | Replay hoặc rebuild theo nguồn đã chọn |

Cần ghi rõ **đường ghi có thẩm quyền**, **khả năng tái tạo** và **thời gian giữ nguồn**. Nếu luồng sự kiện chỉ giữ 7 ngày nhưng phải xây lại toàn bộ đồ thị từ một năm trước, quy trình rebuild sẽ thiếu dữ liệu. Vì vậy, khả năng tái tạo phải được kiểm chứng bằng một nguồn đủ lâu hoặc snapshot đáng tin cậy.

## 4. Bài toán cốt lõi: một yêu cầu không tạo giao dịch chung giữa nhiều kho

Giả sử người bán đổi tên sản phẩm từ “Áo xanh” thành “Áo navy”. Hệ thống muốn cập nhật:

1. MongoDB: tài liệu sản phẩm.
2. Redis: giá trị cache.
3. Neo4j: nhãn/tên trên nút sản phẩm.
4. Một hệ thống sự kiện dùng để thông báo thay đổi.

Cách gọi bốn API ghi liên tiếp trong một request có thể gặp tình huống:

```text
MongoDB:  ghi thành công
Redis:    xóa cache thành công
Neo4j:    mất kết nối -> thất bại
Broker:   chưa gửi event
```

API đã làm gì? Nếu trả lỗi rồi client retry, MongoDB có thể bị cập nhật lại; nếu trả thành công, Neo4j đang cũ. Một lệnh `try/catch` trong Java **không thể rollback** các lệnh đã commit ở kho khác.

### 4.1. Không tự suy ra ACID xuyên kho

- MongoDB có giao dịch trong phạm vi MongoDB khi cấu hình triển khai đáp ứng điều kiện.
- Redis có thao tác nguyên tử và cơ chế giao dịch riêng, nhưng không tham gia giao dịch MongoDB chỉ vì hai client được gọi trong cùng phương thức Java.
- Cassandra có mô hình ghi, nhất quán và thao tác điều kiện riêng, không tự đồng bộ commit với MongoDB.
- Neo4j có giao dịch trong hệ Neo4j, nhưng giao dịch đó cũng không tự trở thành một phần của MongoDB transaction.

Hình thức **distributed transaction/2PC** chỉ khả thi khi các thành phần liên quan thực sự hỗ trợ giao thức và có thể chấp nhận độ phức tạp của nó. Trong hệ MongoDB–Redis–Cassandra–Neo4j thông thường, không nên giả định có một giao dịch nguyên tử xuyên cả bốn kho.

### 4.2. Chọn mức nhất quán theo chức năng

| Dữ liệu/tính năng | Người dùng mong đợi | Hướng xử lý |
| --- | --- | --- |
| Giá thanh toán và số tiền phải thu | Chính xác tại bước xác nhận đơn | Lấy/kiểm tra từ nguồn nghiệp vụ có thẩm quyền trong ranh giới giao dịch thích hợp |
| Danh sách sản phẩm đã sửa trên trang quản trị | Người sửa nhìn thấy ngay thay đổi | Đọc từ kho chính hoặc cơ chế nhất quán theo phiên |
| Cache trang sản phẩm cho khách | Có thể chịu dữ liệu cũ rất ngắn trong giới hạn nghiệp vụ | TTL, invalidation và kiểm soát thời gian cũ |
| Gợi ý “sản phẩm liên quan” | Có thể chậm vài giây tùy yêu cầu | Projection bất đồng bộ, dữ liệu cuối cùng nhất quán |
| Dashboard tổng lượt xem | Có thể trễ theo nhịp xử lý sự kiện | Event stream và materialized view |

Không nên dùng **cache hoặc bản chiếu chậm cập nhật** để đưa ra một quyết định vốn phải chính xác tại thời điểm giao dịch, trừ khi có cơ chế kiểm tra lại với nguồn sự thật.

## 5. Ba cách phối hợp dữ liệu phổ biến

### 5.1. Cache-aside với Redis: đọc nhanh nhưng phải giải quyết dữ liệu cũ

Luồng đọc:

1. Java hỏi Redis theo khóa `product:{id}`.
2. Nếu có giá trị hợp lệ, trả về.
3. Nếu cache miss, đọc MongoDB, tạo bản sao trong Redis với TTL và trả kết quả.

Luồng ghi thường gặp:

1. Commit thay đổi ở MongoDB.
2. Phát yêu cầu xóa hoặc cập nhật khóa cache.
3. Lần đọc tiếp theo bị miss và lấy lại dữ liệu từ nguồn.

Ví dụ Java giản lược (các client đã được khởi tạo và được quản lý vòng đời ở nơi khác):

```java
public Product findProduct(String productId) {
    String key = "product:" + productId;

    String cachedJson = redis.get(key);
    if (cachedJson != null) {
        return jsonCodec.fromJson(cachedJson, Product.class);
    }

    Product product = mongoProductRepository.findById(productId);
    if (product != null) {
        redis.setex(key, 60, jsonCodec.toJson(product));
    }
    return product;
}
```

**Rủi ro race condition:** yêu cầu A đọc bản cũ từ MongoDB rồi tạm dừng; yêu cầu B cập nhật MongoDB và xóa cache; sau đó A ghi bản cũ vào Redis. Cache có thể trả giá trị sai đến khi TTL hết. Vì vậy, “ghi nguồn rồi xóa cache” giúp giảm xác suất cũ dữ liệu nhưng **không bảo đảm không bao giờ có stale read**.

Có thể tăng an toàn bằng cách dùng khóa theo `version`, chỉ cập nhật cache khi phiên bản mới hơn, TTL ngắn, đọc lại nguồn cho thao tác nhạy cảm hoặc các cơ chế đồng bộ phù hợp với SLA. Việc dùng version phải nhất quán ở cả khóa và bước xác định version hiện hành; bản thân đặt version trong payload không tự ngăn việc ghi lùi.

### 5.2. Transactional outbox: ghi nguồn và ý định phát sự kiện cùng một giao dịch

Vấn đề của cách “commit MongoDB xong mới publish sự kiện” là ứng dụng có thể chết **giữa hai bước**: dữ liệu gốc đã đổi nhưng không có sự kiện để dựng lại Neo4j hoặc xóa cache.

**Transactional outbox** lưu một bản ghi sự kiện ở *outbox collection* **trong cùng giao dịch** với cập nhật sản phẩm tại MongoDB. Sau commit, một publisher riêng đọc outbox và phát sự kiện ra broker. Khi broker xác nhận, publisher ghi nhận trạng thái đã gửi.

```mermaid
sequenceDiagram
    participant API as Java Product API
    participant DB as MongoDB
    participant P as Outbox publisher
    participant Q as Event broker
    participant C as Consumers
    API->>DB: Begin transaction
    API->>DB: Update product + Insert outbox event
    DB-->>API: Commit thành công
    API-->>API: Trả kết quả ghi nguồn
    P->>DB: Đọc các event chưa phát
    P->>Q: Publish event(id, aggregateId, version)
    Q-->>P: ACK
    P->>DB: Mark published
    Q->>C: Deliver event (có thể lặp)
    C->>C: Kiểm tra version/id và cập nhật projection
```

Nếu publisher gặp lỗi, bản ghi outbox vẫn còn để thử lại. Nếu broker đã nhận nhưng publisher chết trước khi đánh dấu đã gửi, sự kiện **có thể được phát lại**. Outbox giải quyết việc **không đánh mất ý định phát sau commit**, chứ không tự tạo khả năng xử lý **exactly once** từ đầu đến cuối.

Ví dụ Java với MongoDB Sync Driver; giả định `products` và `outbox` là `MongoCollection<Document>`, đối tượng sản phẩm có trường `version` kiểu `long` đã được khởi tạo, và triển khai MongoDB hỗ trợ transaction:

```java
public void renameProduct(String productId, String newName) {
    String eventId = UUID.randomUUID().toString();

    try (ClientSession session = mongoClient.startSession()) {
        session.withTransaction(() -> {
            Document updated = products.findOneAndUpdate(
                session,
                Filters.eq("_id", productId),
                Updates.combine(
                    Updates.set("name", newName),
                    Updates.inc("version", 1L)
                ),
                new FindOneAndUpdateOptions()
                    .returnDocument(ReturnDocument.AFTER)
            );

            if (updated == null) {
                throw new IllegalArgumentException("Product not found");
            }

            Document event = new Document("_id", eventId)
                .append("type", "ProductRenamed")
                .append("aggregateId", productId)
                .append("version", updated.getLong("version"))
                .append("name", newName)
                .append("createdAt", new Date())
                .append("published", false);

            outbox.insertOne(session, event);
            return null;
        });
    }
}
```

Đoạn mã minh họa **ranh giới ghi nguyên tử ở MongoDB**. Ứng dụng thực tế phải cấu hình session/transaction đúng với topology, index cần thiết, timeout, quyền truy cập, xử lý xung đột giao dịch, cập nhật version và idempotency cho **yêu cầu nghiệp vụ**. Nếu client gửi cùng lệnh đổi tên lần thứ hai sau khi mất kết quả trả về, việc tăng version lại có thể là một lần ghi khác; outbox một mình không làm thao tác đầu vào trở thành idempotent. Có thể dùng `requestId`/idempotency key và ràng buộc duy nhất để nhận diện cùng yêu cầu.

Publisher có thể poll outbox, dùng change streams khi triển khai hỗ trợ, hoặc dùng nền tảng CDC phù hợp. Dù chọn cách nào, cần quản lý điểm tiếp tục (*resume*), cơ chế tránh nhiều publisher xử lý cùng bản ghi ngoài ý muốn, retry, quyền truy cập và sự kiện tồn đọng.

### 5.3. Consumer idempotent: chịu được trùng, chậm và đảo thứ tự

Giả sử cùng một sản phẩm có các sự kiện:

```text
event-31: ProductRenamed, productId=P7, version=12, name="Áo navy"
event-32: ProductRenamed, productId=P7, version=13, name="Áo đen"
```

Nếu consumer nhận `version=13` rồi sau đó nhận `version=12`, việc ghi đè vô điều kiện sẽ khiến Neo4j trở về tên cũ. Vì vậy, projection cần **chỉ áp dụng phiên bản mới hơn**. Việc so sánh version và ghi dữ liệu phải được thực hiện nguyên tử hoặc được bảo vệ bằng một cơ chế xử lý tuần tự phù hợp.

Một giao diện Java có thể diễn đạt ý định rõ ràng:

```java
public void onProductRenamed(ProductRenamed event) {
    boolean applied = graphProjection.applyIfNewer(
        event.productId(),
        event.version(),
        event.newName()
    );

    // applied == false khi phiên bản đã áp dụng mới hơn hoặc bằng.
    // Chỉ ACK sau khi đã xử lý bền vững, kể cả khi bỏ qua sự kiện cũ.
}
```

`applyIfNewer` là phương thức nghiệp vụ **cần tự cài đặt**, không phải API có sẵn của Neo4j. Khi triển khai phải bảo đảm kiểm tra version và cập nhật projection cùng nằm trong một ranh giới an toàn. Với Cassandra, lưu bản chiếu theo khóa xác định và dùng cơ chế chống xử lý lặp/thứ tự phù hợp; các ghi có điều kiện như LWT có chi phí cần đo. Chỉ dựa vào thứ tự thời gian nhận sự kiện hoặc `createdAt` không đủ an toàn khi đồng hồ và mạng có sai lệch.

Tối thiểu mỗi sự kiện nên có: `eventId` ổn định, `aggregateId`, `aggregateVersion` (nếu áp dụng thứ tự theo thực thể), `eventType`, `schemaVersion`, thời điểm phát sinh và payload tối thiểu. Để kiểm soát thứ tự, broker nên phân vùng theo `aggregateId` khi hỗ trợ; tuy vậy consumer vẫn cần thiết kế phù hợp với retry và replay.

**Chọn quy tắc cho dữ liệu thiếu:** nếu nhận version 15 khi chưa từng thấy version 14, projection lưu **trạng thái đầy đủ** có thể áp dụng bản mới nhất; projection thực hiện **thay đổi gia tăng** (ví dụ “tăng số đếm lên 1”) có thể phải giữ thứ tự, yêu cầu đầy đủ sự kiện hoặc dùng phép gộp có đặc tính toán học phù hợp. Không nên áp dụng chung một thuật toán cho cả hai loại.

## 6. Chi phí phối hợp dữ liệu không dừng ở dung lượng lưu trữ

### 6.1. Chi phí đầu tư và vận hành

| Khoản chi phí | Phát sinh từ đâu | Cần đo/kiểm soát |
| --- | --- | --- |
| **Hạ tầng** | Thêm cụm, replica, dung lượng đĩa, bộ nhớ và kết nối | Tài nguyên tối thiểu, đỉnh tải, chính sách autoscaling |
| **Sao chép dữ liệu** | Product tồn tại ở MongoDB, cache Redis và projection Neo4j | Dung lượng bản sao, mức tăng theo số đối tượng, chi phí backup |
| **Vận chuyển dữ liệu** | Broker, outbox polling, CDC, network traffic | Sự kiện/s, kích thước sự kiện, egress, backlog |
| **Độ trễ đồng bộ** | Hàng đợi, retry, batch, thiếu tài nguyên consumer | P95/P99 propagation lag, độ trễ hiển thị |
| **Độ phức tạp mã** | Nhiều driver, mapping, version, retry, xử lý lỗi | Số điểm tích hợp, contract tests cần thiết |
| **Vận hành và hỗ trợ sự cố** | Theo dõi, nâng cấp, sao lưu, phục hồi và trực hệ thống | Thời gian khắc phục, người vận hành, mức độ sẵn sàng |
| **An toàn và tuân thủ** | Dữ liệu người dùng hiện diện ở nhiều nơi | Phân quyền, mã hóa, thời hạn giữ, xóa dữ liệu cá nhân |
| **Thay đổi schema** | Mỗi thay đổi nguồn ảnh hưởng nhiều consumer | Tương thích schema, backfill, rollout và rollback |

Chi phí quan trọng nhất đôi khi là **khó xác định một lỗi dữ liệu xuất phát ở đâu**. Nếu giá hiển thị cũ, người vận hành phải biết nguồn MongoDB đã cập nhật chưa, outbox đã ghi chưa, sự kiện đã vào broker chưa, consumer có bị trễ không và cache có còn bản cũ không.

### 6.2. Tính thử tải dữ liệu

Giả định hệ thống nhận **1.000 sự kiện/giây**, mỗi sự kiện có payload trung bình **1 KB** (quy ước 1 KB = 1.000 byte). Khối lượng dữ liệu thô:

```text
1.000 event/s × 1.000 byte/event = 1.000.000 byte/s ≈ 1 MB/s
1 MB/s × 86.400 s/ngày = 86,4 GB/ngày
86,4 GB/ngày × 30 ngày = 2.592 GB ≈ 2,59 TB / 30 ngày
```

Nếu đồng thời lưu vào broker, một bảng Cassandra và một bản chiếu khác, tổng lượng ghi/lưu trữ có thể tăng đáng kể. Đây chỉ là **ước lượng payload thô**; dung lượng thực tế còn phụ thuộc vào định dạng, index, compression, replication factor, bản sao giữa vùng, metadata, retention và backup. **Không** được suy ra chi phí tiền thực tế bằng cách nhân thẳng số TB với một đơn giá chung.

Với mỗi event đầu vào, nếu hai consumer đều ghi một projection, hệ thống có thể phát sinh thêm khoảng **2.000 thao tác ghi projection/giây** trước khi xét batch, gộp sự kiện hoặc ghi trùng do retry. Vì thế một thay đổi nhỏ trong lượng sự kiện có thể kéo theo tải ở nhiều thành phần.

### 6.3. Độ trễ “tổng” và ngân sách nhất quán

Với một projection bất đồng bộ, thời gian dữ liệu xuất hiện ở kho đích xấp xỉ:

```text
Propagation lag =
  thời gian phát hiện outbox
+ thời gian publish và chờ broker
+ thời gian chờ consumer
+ thời gian xử lý/ghi projection
+ thời gian chờ invalidation/TTL (nếu có)
```

Những thành phần này là độ trễ có thể đo, không phải một giá trị cố định. Ví dụ SLA **minh họa** là “99% cập nhật tên sản phẩm nhìn thấy trên trang gợi ý trong 5 giây”. Khi đó phải đo **độ trễ đầu cuối p99**, không chỉ thời gian consumer ghi Neo4j.

Trong khi đó, yêu cầu “giá thanh toán luôn xác nhận từ nguồn giao dịch mới nhất” có thể không chấp nhận một projection bất đồng bộ cho quyết định cuối cùng. Hai chức năng cần **hợp đồng nhất quán khác nhau**, dù cùng tham khảo một sản phẩm.

## 7. Xử lý lỗi theo điểm hỏng thực tế

Một sơ đồ đồng bộ chỉ đáng tin khi mô tả được hệ thống làm gì sau khi lỗi xảy ra.

| Điểm hỏng | Tác động thường gặp | Cách xử lý |
| --- | --- | --- |
| MongoDB transaction thất bại | Product và outbox không cùng commit | Báo lỗi/tiếp tục theo chính sách retry; không phát sự kiện giả |
| MongoDB commit thành công nhưng API mất kết nối trước phản hồi | Client không biết lệnh đã thành công chưa | Dùng request ID/idempotency key, kiểm tra trạng thái thay vì lặp mù |
| Outbox publisher tạm dừng | Kho chính mới, projections cũ | Theo dõi tuổi bản ghi outbox, retry và phát lại khi hoạt động |
| Publisher phát xong rồi chết trước đánh dấu | Broker có thể nhận sự kiện trùng | Dùng event ID ổn định và consumer idempotent |
| Consumer nhận sự kiện sai thứ tự | Projection có nguy cơ ghi lùi | Version per aggregate, phân vùng theo khóa và xử lý nguyên tử |
| Neo4j tạm thời không khả dụng | Tính năng gợi ý có thể chậm cập nhật hoặc lỗi | Queue/retry có giới hạn, suy giảm chức năng có kiểm soát |
| Redis chứa bản cũ | Người dùng thấy thông tin cũ | TTL/invalidation, chống race, đọc lại nguồn cho quyết định quan trọng |
| Cassandra có phân vùng quá lớn | Truy vấn chậm, tác động tài nguyên | Giới hạn partition theo kỳ, đo cardinality và hotspot |
| Consumer gặp event không hiểu schema | Ngừng xử lý một phần luồng | Schema versioning, dead-letter queue và quy trình sửa/replay |
| Phải xóa dữ liệu cá nhân | Bản gốc xóa nhưng cache/projection vẫn còn | Quy trình xóa lan truyền có trạng thái, xác minh và đối soát |

### 7.1. Retry không phải lúc nào cũng an toàn

Nếu request bị timeout, phía client không biết server có thực hiện thao tác hay chưa. Với thao tác đặt hàng, chuyển tiền hoặc cộng số lượt dùng, gửi lại có thể gây **ghi trùng**.

Phân biệt:
- **Idempotent**: thực hiện lại cùng yêu cầu cho cùng kết quả nghiệp vụ; ví dụ cập nhật trạng thái sản phẩm theo version hoặc xử lý một `eventId` đã ghi nhận.
- **Non-idempotent**: mỗi lần thực hiện lại có thể đổi kết quả, ví dụ tăng `counter` không có khóa chống trùng.
- **Retryable**: lỗi được phân loại là tạm thời và thao tác có cơ chế lặp an toàn; cần backoff theo cấp số nhân với jitter, giới hạn số lần và timeout.

Không dùng retry vô hạn vì có thể khuếch đại quá tải và làm hàng đợi tăng nhanh. Khi vượt ngưỡng, giữ event để xử lý lại, chuyển luồng lỗi có kiểm soát hoặc hiển thị trạng thái xử lý cho nghiệp vụ thích hợp.

### 7.2. Reconciliation và rebuild là chức năng cần thiết

Ngay cả khi đã có outbox, hệ thống vẫn có thể lệch dữ liệu do bug consumer, phát hiện sự kiện thiếu, thay đổi schema hoặc triển khai sai. Cần:

1. **Reconciliation:** đối soát định kỳ giữa nguồn và projection, ví dụ kiểm số sản phẩm, checksum theo nhóm, phiên bản mới nhất, tần suất sai lệch.
2. **Repair:** cập nhật lại những thực thể bị lệch một cách idempotent; lưu dấu lỗi để truy vết.
3. **Backfill:** nạp lại lịch sử khi tạo projection mới hoặc thay đổi mô hình dữ liệu; cần nguồn đủ lâu và cách xử lý thay đổi xảy ra trong lúc nạp.
4. **Replay:** xử lý lại event theo mốc đã biết; tránh tạo ra tác dụng phụ bên ngoài một lần nữa nếu bản thân consumer không idempotent.

Ví dụ muốn dựng lại Neo4j từ MongoDB, có thể snapshot trạng thái sản phẩm tại một mốc, áp dụng các thay đổi phát sinh sau mốc rồi chuyển hệ đọc sang projection mới. Cách xác định mốc nhất quán phụ thuộc vào topology và khả năng CDC; không thể chỉ “quét một lần” rồi mặc định sẽ không bỏ sót dữ liệu đang cập nhật.

## 8. Tổ chức mã Java để cô lập sự phối hợp

Một lớp service gọi trực tiếp bốn driver dễ trộn logic nghiệp vụ với truyền dữ liệu. Có thể chia các ranh giới rõ ràng:

```text
ProductCommandService
  -> ProductRepository (MongoDB, nguồn ghi)
  -> OutboxRepository  (MongoDB, cùng transaction)

OutboxPublisher
  -> EventBroker

ProductCacheReader
  -> RedisCache
  -> ProductRepository (cache miss)

ProductProjectionConsumer
  -> Neo4jProductProjection

ProductViewConsumer
  -> CassandraViewEventStore
  -> Neo4jRecommendationProjection
```

### 8.1. Giao diện nên nói về nghiệp vụ, không buộc toàn hệ thống hiểu driver

```java
interface ProductRepository {
    Product findById(String id);
    Product rename(String id, String newName, String requestId);
}

interface ProductCache {
    Optional<Product> find(String productId);
    void put(Product product, Duration ttl);
    void evict(String productId);
}

interface ProductGraphProjection {
    // Phải bảo đảm cập nhật version an toàn trong kho đích.
    boolean applyIfNewer(ProductChanged event);
}
```

Không nhất thiết tạo abstraction quá tổng quát như `UniversalNoSqlRepository` vì Redis, Cassandra và Neo4j có cấu trúc và năng lực khác nhau. Mục tiêu là ngăn nghiệp vụ phụ thuộc vào câu lệnh riêng của từng kho, trong khi repository vẫn tận dụng ưu điểm của hệ tương ứng.

### 8.2. Tránh “dual write” trong command handler

Cách dễ mắc lỗi:

```java
// KHÔNG BẢO ĐẢM CÙNG THÀNH CÔNG:
mongoProducts.save(product);
neo4jProducts.save(product);
redisCache.delete(product.id());
```

Nếu dòng thứ hai thất bại, kho đầu đã commit. Lúc đó request có thể rơi vào trạng thái không rõ và không có bản ghi bền vững để phát lại cập nhật Neo4j.

Một thiết kế có thể bảo đảm **MongoDB commit + outbox event** trong một giao dịch, rồi dùng consumer cập nhật Neo4j và cache. API trả thành công sau khi nghiệp vụ nguồn đã được ghi; giao diện có thể hiển thị rằng dữ liệu gợi ý sẽ cập nhật bất đồng bộ. Nếu nghiệp vụ yêu cầu tất cả hệ đích hoàn tất trước khi báo thành công, phải thiết kế một workflow có trạng thái, bước bù trừ hoặc thay đổi ranh giới sở hữu dữ liệu; không thể dùng outbox để biến toàn luồng thành giao dịch nguyên tử.

### 8.3. Chọn cách điều phối khi phải thay đổi nhiều nghiệp vụ

**Eventual projection** thích hợp khi kho đích chỉ là hình chiếu có thể dựng lại.

**Saga/workflow với trạng thái và bước bù** phù hợp hơn khi cần phối hợp nhiều **hành động nghiệp vụ có chủ sở hữu khác nhau**, chẳng hạn đặt hàng, giữ tồn kho và thanh toán. Saga không tự tạo tính nguyên tử; bước bù có thể thất bại và phải được theo dõi, thử lại, đối soát.

**Đọc trực tiếp từ nguồn** phù hợp khi yêu cầu chính xác tức thì nhưng số lần đọc vừa phải. Nếu mọi API luôn phải chờ cả MongoDB và Neo4j thì hệ thống phụ thuộc vào cả hai điểm lỗi; cần xác định thành phần nào là bắt buộc cho chức năng cụ thể.

## 9. Quyết định trước khi thêm kho: bài kiểm tra hiệu quả

Lập một **decision record** ngắn cho mỗi đề xuất bổ sung kho:

| Câu hỏi | Ví dụ câu trả lời cần có |
| --- | --- |
| Truy vấn/tính năng nào chưa đạt? | “P95 đọc danh sách 50 sự kiện gần nhất mỗi thiết bị vượt mục tiêu khi tăng tải.” |
| Đã tối ưu kho hiện tại ra sao? | “Đã thử index, phân vùng logic, giới hạn trả về và kiểm tra execution plan.” |
| Kho mới cải thiện điều gì đo được? | “Cassandra tổ chức theo partition device/day để đọc trong giới hạn.” |
| Dữ liệu gốc nằm ở đâu? | “Hệ ingestor sở hữu event; Cassandra là kho lịch sử truy vấn.” |
| Ai đồng bộ và khi nào? | “Consumer đọc stream, ghi theo khóa sự kiện, độ trễ được đo.” |
| Khi cập nhật bị trễ hoặc mất thì sao? | “Có backlog, retry, replay; dashboard báo trễ và API suy giảm phù hợp.” |
| Dự tính chi phí bao nhiêu? | “Tổng tài nguyên, lưu lượng, sao lưu, triển khai, on-call và sửa sự cố.” |
| Làm sao bỏ kho mới nếu không hiệu quả? | “Có kế hoạch ngừng ghi, chuyển truy vấn, xóa bản sao an toàn.” |

Có thể bắt đầu bằng **một vertical slice** thay vì chuyển toàn bộ hệ thống: chọn một truy vấn, ghi dữ liệu mẫu, benchmark trên phân bố tải thật, cố ý ngắt broker/consumer và đo thời gian phục hồi. Nếu lợi ích không vượt chi phí vận hành mới, giữ kiến trúc đơn giản hơn.

### 9.1. Các chỉ số cần thu thập

| Nhóm | Chỉ số hữu ích |
| --- | --- |
| Trải nghiệm API | P50/P95/P99 latency, throughput, error rate |
| Nguồn ghi | Commit latency, lỗi transaction, xung đột phiên bản |
| Outbox/broker | Số event chưa phát, tuổi event cũ nhất, publish failure, consumer lag |
| Projection | P95/P99 propagation lag, số event trùng/bỏ qua, độ lệch version |
| Cache | Hit/miss rate, stale rate theo kiểm tra mẫu, eviction rate |
| Vận hành | Storage growth, backup/restore success, chi phí tài nguyên, giờ xử lý sự cố |

Các số liệu phải gắn với **SLO nghiệp vụ**. Ví dụ đặt mục tiêu minh họa “99% thay đổi hiện diện trên trang gợi ý trong 5 giây” và “không dùng dữ liệu projection để chốt giá thanh toán”. Hai quy tắc này giúp đội phát triển biết lỗi trễ bao lâu thì phải cảnh báo và đường đọc nào phải kiểm tra nguồn.

## 10. Bảo mật, quyền riêng tư và vòng đời dữ liệu

Một bản ghi cá nhân nằm ở nhiều kho làm tăng bề mặt truy cập và số thao tác cần thực hiện khi sửa/xóa dữ liệu. Cần thiết kế:

- **Giảm dữ liệu sao chép:** Neo4j chỉ cần mã thực thể và thuộc tính để duyệt quan hệ thì không nên chép toàn bộ thông tin nhạy cảm của người dùng.
- **Phân quyền riêng:** API Java và consumer dùng tài khoản với quyền tối thiểu; không dùng cùng một bộ thông tin xác thực có quyền quản trị mọi kho.
- **Mã hóa và bí mật:** TLS trong truyền dữ liệu, chính sách mã hóa khi lưu và quản lý credentials/keys theo hệ thống triển khai.
- **Xóa và thay đổi dữ liệu:** quy trình xóa từ nguồn phải lan đến Redis, Cassandra, Neo4j, bản sao lưu và log theo chính sách áp dụng. Sự kiện cũ khi replay không được tự ý tái tạo dữ liệu đã bị yêu cầu xóa; có thể cần tombstone hoặc danh sách chặn tái tạo.
- **Thời hạn lưu:** TTL ở cache không đồng nghĩa đã xóa dữ liệu khỏi broker, backup hay bản chiếu khác.
- **Kiểm toán:** theo dõi actor, thời điểm, version và quyết định cập nhật của nguồn, nhưng không ghi payload nhạy cảm vào log tràn lan.

Một pipeline đồng bộ “chạy được” chưa đủ; nó phải hỗ trợ sửa, xóa, phục hồi và truy vết trong vòng đời dữ liệu.

## 11. Bài tập tình huống: thêm Neo4j vào hệ thống hiện có?

Hệ thống hiện chỉ dùng **MongoDB** để quản lý sản phẩm và **Redis** để cache. Nhóm sản phẩm muốn thêm tính năng “khách mua sản phẩm A thường quan tâm sản phẩm B”, đồng thời giữ nguyên yêu cầu giá thanh toán phải chính xác.

**Đề bài:**

1. Tính năng gợi ý có thật sự cần Neo4j ngay không? Hãy đề xuất một phép đo hoặc prototype để so sánh với truy vấn/aggregation hiện có.
2. Nếu chọn Neo4j, trường nào từ tài liệu MongoDB cần sao chép? Trường nào không cần?
3. Viết luồng khi tên sản phẩm đổi và giải thích chuyện gì xảy ra nếu Neo4j mất kết nối 10 phút.
4. Hai sự kiện cùng sản phẩm đến sai thứ tự; consumer phải dùng dữ liệu nào để biết sự kiện mới?
5. Người dùng xóa lịch sử xem sản phẩm. Cần kiểm tra các kho và luồng sự kiện nào để tránh tái xuất hiện dữ liệu?
6. Nêu ba chỉ số cho phép quyết định kho mới có đáng giữ hay không.

**Gợi ý phương án:**

- Đầu tiên đo thời gian truy vấn gợi ý, lưu lượng, độ sâu quan hệ, chất lượng kết quả và chi phí của giải pháp hiện tại. Thử dữ liệu thực tế với Neo4j khi truy vấn nhiều bước là điểm nghẽn đã rõ.
- Chỉ sao chép `productId`, trạng thái hiển thị và thuộc tính tối thiểu để dựng quan hệ; **giá thanh toán** vẫn được kiểm tra từ nguồn nghiệp vụ.
- Khi đổi tên, ghi MongoDB + outbox trong cùng transaction. Publisher phát `ProductRenamed(eventId, productId, version, newName)`; projection consumer ghi Neo4j theo version. Khi Neo4j ngừng hoạt động, sự kiện được giữ để retry/replay và UI gợi ý có thể dùng dữ liệu cũ trong ngưỡng được công bố hoặc tạm ẩn tính năng.
- Consumer dùng `aggregateVersion` và thao tác cập nhật có điều kiện để tránh ghi lùi; trùng `eventId` không được gây tác dụng phụ thêm.
- Quy trình xóa phải bao gồm nguồn của lịch sử, bản chiếu Cassandra/Neo4j nếu có, cache, retention trong stream và khả năng replay; cần lưu dấu xóa phù hợp.
- Đo độ trễ gợi ý p95/p99, propagation lag và chi phí vận hành/tài nguyên, kèm độ chính xác hoặc hiệu quả của gợi ý nếu nghiệp vụ yêu cầu.

## 12. Các điểm cần ghi nhớ

- **Thêm kho để phục vụ mẫu truy cập khác biệt có đo lường**, ví dụ cache theo khóa, sự kiện theo thời gian và truy vấn nhiều bước quan hệ.
- **Chỉ định nguồn sự thật và ranh giới quyền ghi** cho từng loại dữ liệu; projection là bản sao có thể trễ và cần khả năng dựng lại.
- **Nhiều lệnh ghi liên tiếp trong Java không phải giao dịch xuyên kho.** Dùng transaction của nguồn + outbox cho thông điệp thay đổi, consumer idempotent, version và replay khi phù hợp.
- **Chi phí phối hợp** bao gồm dung lượng, băng thông, độ trễ nhất quán, công viết mã, theo dõi, phục hồi, bảo mật và thời gian trực xử lý sự cố.
- **Thiết kế cả lúc hệ thống hỏng:** retry giới hạn, queue tồn đọng, dữ liệu đến sai thứ tự, cache cũ, backfill và xóa dữ liệu là các tình huống phải giải quyết trước khi đưa vào vận hành.
- **Giữ giải pháp ít kho nhất vẫn đáp ứng SLO và tính đúng đắn.** Khi thêm kho, phải có bằng chứng lợi ích vượt chi phí phối hợp.
