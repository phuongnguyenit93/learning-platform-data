# Rủi ro dual write giữa cơ sở dữ liệu nghiệp vụ và Elasticsearch

Nhiều hệ thống dùng cơ sở dữ liệu quan hệ làm nơi lưu dữ liệu nghiệp vụ và Elasticsearch làm nơi tìm kiếm, lọc, sắp xếp hoặc phân tích. Khi một thao tác nghiệp vụ phải ghi vào cả hai nơi, ứng dụng thường gặp bài toán **dual write**: hai hệ thống phải nhận được thay đổi tương ứng, nhưng không có một transaction thông thường nào bảo đảm cả hai cùng commit hoặc cùng rollback.

Nếu ứng dụng ghi database thành công rồi Elasticsearch lỗi, dữ liệu tìm kiếm bị cũ. Nếu Elasticsearch ghi thành công nhưng transaction database rollback, kết quả tìm kiếm có thể xuất hiện một bản ghi chưa từng được nghiệp vụ chấp nhận. Timeout còn khó hơn: client không biết server đã xử lý request hay chưa. Retry thiếu kiểm soát có thể tạo bản ghi trùng, ghi đè dữ liệu mới bằng sự kiện cũ hoặc làm một document bị xóa xuất hiện trở lại.

Cách thiết kế an toàn bắt đầu bằng việc xác định **database nghiệp vụ là nguồn dữ liệu chuẩn**, còn Elasticsearch là một bản chiếu phục vụ truy vấn. Transactional outbox hoặc Change Data Capture (CDC) giúp ghi nhận thay đổi bền vững cùng transaction nghiệp vụ, sau đó đồng bộ bất đồng bộ sang Elasticsearch. Consumer phải xử lý lặp an toàn, kiểm soát thứ tự sự kiện, lưu lỗi để phát lại và có quy trình đối soát để phát hiện sai lệch.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Đồng bộ dữ liệu**, bài này tập trung vào rủi ro dual write giữa cơ sở dữ liệu nghiệp vụ và Elasticsearch, cùng các mẫu kiến trúc giúp duy trì tính nhất quán của dữ liệu tìm kiếm.

## 1. Vì sao dual write dễ tạo dữ liệu không nhất quán?

Giả sử một dịch vụ quản lý sản phẩm lưu dữ liệu chính trong PostgreSQL và tạo document tương ứng trong Elasticsearch để phục vụ tìm kiếm. Một request cập nhật giá phải thay đổi cả hai hệ thống.

Luồng ghi trực tiếp thường trông như sau:

~~~mermaid
sequenceDiagram
    participant API as Application
    participant DB as Relational DB
    participant ES as Elasticsearch
    API->>DB: UPDATE product
    DB-->>API: COMMIT
    API->>ES: INDEX product document
    ES-->>API: Success or failure
~~~

Database và Elasticsearch là hai resource độc lập. Transaction do database quản lý không tự động bao gồm request HTTP gửi tới Elasticsearch. Vì vậy, annotation transaction của Spring hoặc transaction SQL không biến hai thao tác này thành một distributed atomic transaction.

### Cửa sổ lỗi thứ nhất: database commit, Elasticsearch thất bại

1. Ứng dụng cập nhật sản phẩm trong database.
2. Database commit thành công.
3. Ứng dụng gửi document tới Elasticsearch.
4. Request lỗi do timeout, node không khả dụng, mapping sai hoặc mất kết nối.

Database đã có giá trị mới nhưng index vẫn giữ giá trị cũ. Nếu ứng dụng trả lỗi cho người dùng và người dùng gửi lại, thao tác nghiệp vụ có thể bị thực hiện lặp dù database đã commit lần đầu.

### Cửa sổ lỗi thứ hai: Elasticsearch thành công, database rollback

Nếu ứng dụng ghi Elasticsearch trước:

1. Elasticsearch index document mới.
2. Database transaction gặp lỗi và rollback.
3. Document tìm kiếm chứa dữ liệu không tồn tại trong nguồn nghiệp vụ.

Kết quả này đặc biệt nguy hiểm khi document có thể dẫn người dùng tới một đối tượng chưa được tạo thành công hoặc đã bị từ chối bởi quy tắc nghiệp vụ.

### Cửa sổ lỗi thứ ba: timeout không xác định kết quả

Một request index có thể đã được Elasticsearch xử lý, nhưng response bị mất trên đường truyền. Ứng dụng nhận timeout và không biết thao tác đã thành công hay chưa.

Retry có thể an toàn nếu dùng document ID ổn định và nội dung ghi là thay thế toàn bộ document. Nhưng retry không tự động an toàn với update script tăng counter, thao tác append, ID ngẫu nhiên hoặc sự kiện cũ đến sau sự kiện mới.

Đây còn là vấn đề idempotency ở API nghiệp vụ: nếu database đã commit nhưng response về client bị mất, client có thể gửi lại cùng command. Hãy dùng idempotency key do client tạo hoặc request ID ổn định, lưu kết quả xử lý trong database với unique constraint và kiểm tra trong cùng transaction. Cơ chế này ngăn một command nghiệp vụ bị áp dụng hai lần; nó khác với event_id dùng để nhận diện delivery lặp ở consumer.

### Cửa sổ lỗi thứ tư: sự kiện đến sai thứ tự

Giả sử sản phẩm được cập nhật hai lần:

- Event version 10 đổi giá thành 100.
- Event version 11 đổi giá thành 120.

Nếu event 11 được xử lý trước, sau đó event 10 mới được retry, Elasticsearch có thể bị ghi lùi về giá 100 nếu consumer không kiểm tra version.

### Các rủi ro thường gặp

| Rủi ro | Hậu quả |
|---|---|
| Partial failure | Database và Elasticsearch chứa hai trạng thái khác nhau |
| Ambiguous timeout | Không biết request đã được xử lý hay chưa |
| Duplicate delivery | Cùng một sự kiện được xử lý nhiều lần |
| Out-of-order delivery | Trạng thái cũ ghi đè trạng thái mới |
| Lost event | Database commit nhưng không có thông tin để đồng bộ lại |
| Delete race | Document bị xóa nhưng event cũ tạo lại document |
| Mapping drift | Dữ liệu nguồn không phù hợp mapping index |
| Bulk partial failure | Một phần item thành công, phần còn lại thất bại |
| Replay sai | Phát lại event cũ làm sai thứ tự hoặc tái tạo dữ liệu lỗi thời |

Dual write không chỉ là vấn đề xử lý exception. Đây là bài toán về ranh giới transaction, độ bền của sự kiện, thứ tự xử lý và khả năng khôi phục.

## 2. Xác định nguồn dữ liệu chuẩn và mức nhất quán

Trong kiến trúc phổ biến, database nghiệp vụ là **system of record**. Elasticsearch giữ bản chiếu được tối ưu cho tìm kiếm và có thể xây dựng lại từ database hoặc event log.

Điều này có nghĩa:

- Quy tắc nghiệp vụ và transaction quan trọng được thực thi trong database.
- Elasticsearch không được coi là nơi duy nhất lưu dữ liệu nghiệp vụ nếu hệ thống còn phụ thuộc database.
- Nếu Elasticsearch mất dữ liệu, có thể xây dựng lại index từ nguồn chuẩn hoặc event log còn đủ lịch sử.
- Các endpoint đọc search chấp nhận một khoảng trễ đồng bộ đã được định nghĩa.
- Các thao tác cần xác nhận trạng thái mới nhất có thể đọc từ database hoặc dùng một chiến lược read-your-writes riêng.

### Strong consistency và eventual consistency

**Strong consistency** đòi hỏi các lần đọc nhìn thấy kết quả ghi theo một thứ tự nhất quán đã xác định. Dual write giữa database và Elasticsearch không tự có bảo đảm này.

**Eventual consistency** cho phép Elasticsearch chậm hơn database trong một khoảng thời gian, nhưng nếu hệ thống ngừng phát sinh lỗi và các sự kiện được xử lý hết, index sẽ hội tụ về trạng thái nguồn.

Cần đặt mục tiêu vận hành rõ ràng:

- Độ trễ đồng bộ p95/p99 tối đa.
- Thời gian tối đa một event được phép nằm trong backlog.
- Số event lỗi được phép tồn tại trước khi cảnh báo.
- Thời gian khôi phục sau khi Elasticsearch hoặc pipeline ngừng hoạt động.
- Cách xử lý request đọc ngay sau khi ghi.

Không nên nói hệ thống "real-time" nếu không có SLA đo được cho độ trễ từ commit database tới khi document tìm thấy được trong Elasticsearch.

### Read-your-writes

Nếu người dùng vừa cập nhật sản phẩm và cần thấy giá mới ngay, có một số lựa chọn:

1. Trả kết quả từ database trong response của thao tác ghi.
2. Endpoint chi tiết đọc database, trong khi trang tìm kiếm đọc Elasticsearch.
3. Trả về trạng thái indexing pending và cho client kiểm tra trạng thái đồng bộ.
4. Chờ một event được xử lý trong một khoảng timeout ngắn có giới hạn, nếu yêu cầu sản phẩm thực sự cần.
5. Thiết kế luồng đọc có thể fallback sang database cho một số trường hợp đặc biệt.

Không nên giữ transaction database mở trong lúc đợi Elasticsearch index. Việc đó kéo dài lock và làm tăng contention nhưng vẫn không tạo atomic commit xuyên hai hệ thống.

## 3. Vì sao transaction thông thường không giải quyết dual write?

Ví dụ Java/Spring thường gặp:

~~~java
@Transactional
public Product updateProduct(ProductCommand command) {
    Product product = productRepository.findById(command.id())
        .orElseThrow();

    product.changePrice(command.price());
    productRepository.save(product);

    elasticsearchOperations.save(
        ProductDocument.from(product)
    );

    return product;
}
~~~

Annotation @Transactional thường điều khiển transaction của resource được transaction manager quản lý, ví dụ datasource quan hệ. Elasticsearch request được gửi qua HTTP client và không tự tham gia transaction database đó.

Một số tình huống có thể xảy ra:

- Elasticsearch save thành công, sau đó database transaction rollback.
- Database commit thành công nhưng request Elasticsearch timeout.
- Request Elasticsearch thành công nhưng ứng dụng mất response và rollback database.
- Elasticsearch có lỗi mapping nhưng database đã thay đổi nếu transaction boundary không bao gồm thao tác đó.

Đưa lời gọi Elasticsearch vào bên trong method @Transactional không tự tạo distributed transaction. Nó còn kéo dài thời gian giữ transaction database và lock trong lúc chờ network.

### Có thể dùng distributed transaction không?

Two-phase commit hoặc distributed transaction có thể phối hợp một số resource nếu cả hai hỗ trợ cùng protocol và transaction coordinator. Tuy nhiên, Elasticsearch không phải transactional resource XA thông thường để ghép trực tiếp vào transaction database theo cách phổ biến. Cố xây một cơ chế commit phân tán tự phát triển cho hai hệ thống này làm tăng độ phức tạp, failure mode và chi phí vận hành.

Với search index có thể xây dựng lại, kiến trúc outbox/CDC và eventual consistency thường phù hợp hơn. Nếu nghiệp vụ yêu cầu một quyết định đồng bộ, giữ quyết định đó trong database và thiết kế API đọc theo nguồn chuẩn.

## 4. Transactional Outbox giải quyết lost event như thế nào?

Transactional Outbox ghi thay đổi nghiệp vụ và một bản ghi sự kiện vào **cùng transaction database**. Sau khi transaction commit, một relay đọc outbox và chuyển sự kiện tới message broker hoặc trực tiếp tới consumer đồng bộ Elasticsearch.

Luồng:

~~~mermaid
flowchart LR
    API[Application] --> TX[Database transaction]
    TX --> DB[(Business tables)]
    TX --> OB[(Outbox table)]
    OB --> RELAY[Outbox relay or CDC]
    RELAY --> MQ[Message broker]
    MQ --> CONSUMER[Indexer consumer]
    CONSUMER --> ES[(Elasticsearch)]
~~~

Điểm cốt lõi: database không thể commit thay đổi nghiệp vụ mà bỏ quên bản ghi outbox, vì cả hai nằm trong cùng transaction.

Nếu transaction rollback, cả thay đổi nghiệp vụ và event outbox đều rollback. Nếu transaction commit, event vẫn nằm bền vững trong database ngay cả khi broker hoặc Elasticsearch đang ngừng hoạt động.

### Thiết kế bảng outbox

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(200) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    claim_token UUID,
    locked_until TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_event (occurred_at, event_id)
    WHERE published_at IS NULL;

CREATE UNIQUE INDEX uq_outbox_aggregate_version
    ON outbox_event (
        aggregate_type,
        aggregate_id,
        aggregate_version
    );
~~~

Các cột quan trọng:

- **event_id:** ID duy nhất cho event, dùng để truy vết và chống xử lý lặp.
- **aggregate_type:** loại đối tượng nghiệp vụ như Product hoặc Order.
- **aggregate_id:** khóa ổn định của đối tượng.
- **aggregate_version:** phiên bản tăng theo mỗi thay đổi của đối tượng.
- **event_type:** loại sự kiện như ProductCreated, ProductUpdated hoặc ProductDeleted.
- **payload:** dữ liệu cần thiết để cập nhật search projection.
- **occurred_at:** thời điểm nghiệp vụ tạo sự kiện.
- **published_at:** thời điểm relay xác nhận broker đã nhận event; không có nghĩa Elasticsearch đã index hoặc document đã searchable.
- **attempts/last_error:** hỗ trợ quan sát và điều tra retry.
- **claim_token/locked_until:** lease để worker claim event trong thời gian hữu hạn mà không giữ row lock trong lúc publish.

Outbox tăng liên tục nên cần chính sách archive hoặc xóa các event đã publish sau thời gian lưu giữ và sau khi đã đáp ứng yêu cầu audit/replay. Không xóa event còn cần cho CDC, consumer recovery hoặc rebuild index.

Unique key theo aggregate và version giúp phát hiện hai event cùng version cho một đối tượng. Cần chọn kiểu ID, retention và partition strategy theo database và quy mô event.

Unique constraint trên giả định mỗi aggregate chỉ phát một event projection cho mỗi version. Nếu một transaction tạo nhiều event ở cùng version, thêm event_sequence hoặc một khóa phân biệt phù hợp vào schema và quy tắc sắp xếp; không bỏ constraint mà không có cách phát hiện event trùng.

### Ghi business data và outbox trong cùng transaction

Ví dụ Spring:

~~~java
@Service
public class ProductService {

    private final ProductRepository products;
    private final OutboxRepository outbox;
    private final ObjectMapper objectMapper;

    @Transactional
    public Product updatePrice(String id, BigDecimal newPrice) {
        Product product = products.findById(id)
            .orElseThrow();

        product.changePrice(newPrice);
        product.incrementVersion();

        products.save(product);

        ProductChanged payload = new ProductChanged(
            product.getId(),
            product.getVersion(),
            product.getName(),
            product.getPrice(),
            product.getStatus()
        );

        outbox.save(OutboxEvent.create(
            UUID.randomUUID(),
            "Product",
            product.getId(),
            product.getVersion(),
            "ProductChanged",
            serialize(payload)
        ));

        return product;
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", e
            );
        }
    }
}
~~~

Ví dụ này minh họa ranh giới transaction: Product và OutboxEvent được lưu qua cùng datasource và transaction manager. Nếu serialize hoặc lưu outbox thất bại, transaction không commit thay đổi sản phẩm.

Trong ứng dụng thực tế, cần thiết kế optimistic locking hoặc cơ chế cập nhật version để hai request đồng thời không tạo cùng aggregate_version. Có thể dùng cột version của JPA, câu UPDATE có điều kiện version, hoặc khóa phù hợp theo mô hình dữ liệu.

Không tạo event sau khi transaction commit bằng một callback trong bộ nhớ nếu yêu cầu không mất event. Process có thể chết giữa thời điểm commit database và lúc callback chạy; outbox phải được ghi bền vững ngay trong transaction.

## 5. Relay outbox bằng polling

Cách đơn giản là một worker định kỳ truy vấn các event chưa publish, gửi tới broker rồi đánh dấu đã publish.

Ví dụ claim một batch bằng lease để nhiều worker không gửi cùng một event đồng thời:

~~~sql
WITH picked AS (
    SELECT event_id
    FROM outbox_event
    WHERE published_at IS NULL
      AND (locked_until IS NULL OR locked_until < now())
    ORDER BY occurred_at, event_id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_event AS o
SET claim_token = :claim_token,
    locked_until = now() + interval '30 seconds',
    attempts = o.attempts + 1
FROM picked
WHERE o.event_id = picked.event_id
RETURNING o.event_id,
          o.aggregate_type,
          o.aggregate_id,
          o.aggregate_version,
          o.event_type,
          o.payload,
          o.occurred_at;
~~~

Trong ví dụ, claim_token là tham số duy nhất do worker tạo cho batch. Commit transaction claim ngay sau câu UPDATE, rồi mới publish message để không giữ row lock trong lúc gọi mạng. Khi broker xác nhận, đánh dấu event đã publish bằng điều kiện claim_token:

~~~sql
UPDATE outbox_event
SET published_at = now(),
    claim_token = NULL,
    locked_until = NULL
WHERE event_id = :event_id
  AND claim_token = :claim_token
  AND published_at IS NULL;
~~~

Nếu publish thất bại, worker có thể ghi last_error và đặt locked_until về thời điểm retry hoặc để lease hết hạn. Cần có lease timeout đủ dài cho batch bình thường và cơ chế gia hạn nếu publish kéo dài. Nếu process chết sau khi broker nhận message nhưng trước khi cập nhật published_at, lease hết hạn và event được phát lại; consumer vẫn phải idempotent.

### Failure window khi relay publish

Có một cửa sổ lỗi quan trọng:

1. Relay publish event thành công.
2. Broker xác nhận đã nhận message.
3. Relay chết trước khi cập nhật published_at.
4. Sau khi khởi động lại, relay publish event đó lần nữa.

Vì vậy, polling outbox thường cung cấp **at-least-once delivery**, không bảo đảm exactly-once xuyên database và broker. Consumer phải xử lý duplicate an toàn.

Nếu đánh dấu published trước khi publish, một lỗi mạng có thể làm event mất vĩnh viễn. Thứ tự an toàn thường là publish rồi mới ghi nhận thành công, chấp nhận khả năng phát trùng và giải quyết bằng idempotency.

### CDC thay cho polling

Change Data Capture đọc transaction log của database để phát hiện bản ghi outbox mới. Ví dụ, Debezium có thể đọc WAL/binlog và phát event sang Kafka hoặc một broker được hỗ trợ.

Ưu điểm:

- Không phải liên tục quét bảng outbox bằng query polling.
- Có thể giảm tải truy vấn định kỳ trên bảng nghiệp vụ.
- Giữ thứ tự log trong phạm vi partition/log mà connector bảo đảm.
- Có thể tích hợp với Kafka Connect và hệ thống streaming.

Cần vận hành connector, replication slot hoặc log retention, schema registry nếu dùng, topic retention và consumer offset. Nếu connector ngừng lâu, transaction log có thể tăng dung lượng hoặc bị mất khỏi retention trước khi connector bắt kịp. Theo dõi lag và dung lượng log là bắt buộc.

CDC từ outbox table khác với CDC toàn bộ bảng nghiệp vụ. Outbox CDC phát event đã được ứng dụng thiết kế theo ý nghĩa nghiệp vụ; CDC trực tiếp từ bảng yêu cầu consumer hiểu thay đổi row, delete, schema và cách ghép nhiều row thành một document.

## 6. Consumer phải idempotent

At-least-once delivery nghĩa là cùng event có thể tới consumer nhiều lần. Consumer cần bảo đảm xử lý một event lặp không làm thay đổi kết quả cuối theo cách sai.

Một cách phổ biến là dùng document ID ổn định bằng aggregate_id. Khi nhận ProductChanged, consumer index lại toàn bộ search document cho sản phẩm đó:

~~~java
public void handle(ProductChanged event) {
    ProductDocument document = new ProductDocument(
        event.productId(),
        event.name(),
        event.price(),
        event.status(),
        event.version()
    );

    elasticsearchClient.index(request -> request
        .index("products-write")
        .id(event.productId())
        .version(event.version())
        .versionType(VersionType.External)
        .document(document)
    );
}
~~~

Nếu cùng event được gửi hai lần với cùng payload và cùng ID, thao tác index thay thế document có cùng ID. Trạng thái cuối giống nhau. Đây là tính idempotent ở mức kết quả document.

Nhưng chỉ dùng ID ổn định chưa đủ nếu:

- Payload event không phải trạng thái đầy đủ mà chỉ chứa delta.
- Consumer áp dụng increment hoặc append.
- Event cũ đến sau event mới.
- ID được tạo ngẫu nhiên cho mỗi lần xử lý.
- Event delete và update bị đảo thứ tự.

### Lưu dấu event đã xử lý

Có thể lưu event_id đã xử lý vào bảng inbox hoặc bảng deduplication:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer ghi dấu event và thực hiện side effect trong một transaction phù hợp với nơi lưu dấu. Tuy nhiên, nếu Elasticsearch và bảng inbox nằm ở hai hệ thống khác nhau, không có transaction chung giữa chúng. Một failure window vẫn tồn tại:

- Ghi Elasticsearch thành công nhưng ghi inbox thất bại: event có thể được xử lý lại.
- Ghi inbox thành công trước rồi Elasticsearch thất bại: event có thể bị đánh dấu xong dù index chưa được cập nhật.

Vì vậy, dedup table hữu ích cho theo dõi và giảm xử lý trùng, nhưng không thay thế idempotent write ở Elasticsearch. Kết hợp document ID ổn định và version guard thường quan trọng hơn.

## 7. Kiểm soát thứ tự bằng aggregate version

Mỗi aggregate nên có version tăng đơn điệu khi trạng thái nghiệp vụ thay đổi. Event mang version đó để consumer có thể từ chối event cũ.

Ví dụ:

| Event | Aggregate ID | Version | Trạng thái |
|---|---|---:|---|
| ProductChanged | p-100 | 8 | price = 90 |
| ProductChanged | p-100 | 9 | price = 95 |
| ProductChanged | p-100 | 10 | price = 110 |

Nếu version 10 đã được index, event version 9 không được phép ghi đè.

### Dùng external version trong Elasticsearch

Elasticsearch hỗ trợ versioning cho index operation. Với external version, client gửi version do nguồn dữ liệu quản lý:

~~~http
PUT products-write/_doc/p-100?version=10&version_type=external
{
  "product_id": "p-100",
  "price": 110,
  "version": 10
}
~~~

Elasticsearch chỉ chấp nhận thao tác nếu version bên ngoài lớn hơn version hiện tại của document. Nếu event cũ version 9 đến sau version 10, request bị từ chối do version conflict.

Một số lựa chọn:

- **external:** version mới phải lớn hơn version đang lưu.
- **external_gte:** version mới phải lớn hơn hoặc bằng version đang lưu.

external_gte có thể hữu ích khi cùng event/version được retry và payload giống nhau. Nhưng nếu hai payload khác nhau cùng mang một version, request đến sau có thể ghi đè request trước. Vì vậy, hệ thống phải bảo đảm một aggregate version chỉ đại diện cho một trạng thái xác định.

Với external version, cùng một version được gửi lại sẽ nhận conflict vì version phải lớn hơn bản hiện tại. Consumer có thể xác minh version đang lưu để phân loại duplicate/stale event rồi đánh dấu hoàn tất theo chính sách. Nếu dùng external_gte, cùng version được chấp nhận; chỉ dùng khi một aggregate version luôn ánh xạ tới đúng một payload xác định.

Ví dụ Java API Client có thể truyền version và version type trong IndexRequest theo API của phiên bản client:

~~~java
elasticsearchClient.index(request -> request
    .index("products-write")
    .id(event.productId())
    .version(event.version())
    .versionType(VersionType.External)
    .document(document)
);
~~~

Tên enum và builder API có thể khác giữa các phiên bản Java API Client. Kiểm tra generated client API đang dùng trước khi tích hợp.

### Phân biệt version conflict do event cũ và lỗi thật

HTTP 409/version conflict có thể có nghĩa event đang xử lý đã lỗi thời vì một event mới hơn được index trước. Trong trường hợp đó, không retry event cũ mãi.

Consumer cần:

1. Xác định conflict là do version thấp hơn hiện tại hay do nguyên nhân khác.
2. Ghi nhận event đã được superseded.
3. Đưa metric vào nhóm stale-event.
4. Commit offset hoặc đánh dấu xử lý theo chính sách sau khi chắc chắn trạng thái mới hơn đã tồn tại.

Nếu conflict đến từ hai event cùng version nhưng khác payload, đó là lỗi thiết kế event hoặc version generation và cần cảnh báo.

### Giữ thứ tự ở message broker

Với Kafka, chọn message key bằng aggregate_id để các event của cùng một đối tượng được đưa vào cùng partition. Điều này giúp giữ thứ tự trong partition theo thứ tự broker nhận message.

Tuy nhiên, key theo aggregate không tự sửa mọi sai lệch nếu publisher gửi event ngược thứ tự, nhiều producer phát song song hoặc consumer xử lý bất đồng bộ ngoài partition. Polling relay có nhiều worker cũng có thể claim hai version của cùng aggregate và publish ngược thứ tự. Có thể serialize publish theo aggregate hoặc partition relay theo aggregate_id; version guard ở Elasticsearch vẫn là lớp bảo vệ cuối cùng.

## 8. Xử lý create, update và delete

Đồng bộ delete cần được thiết kế rõ vì một event cũ có thể tái tạo document đã xóa.

### Create và update

Một event có thể mang toàn bộ trạng thái mới nhất của aggregate. Consumer dùng Index API với ID ổn định để thay thế document.

Nếu event chỉ mang thay đổi một phần, consumer phải bảo đảm delta được áp dụng theo thứ tự. Với search projection, phát event chứa trạng thái đầy đủ thường giúp retry và replay đơn giản hơn, dù payload có thể lớn hơn.

### Delete

Khi xóa sản phẩm trong database, ghi event ProductDeleted vào outbox trong cùng transaction. Consumer xóa document tương ứng:

~~~java
public void handle(ProductDeleted event) {
    elasticsearchClient.delete(request -> request
        .index("products-write")
        .id(event.productId())
        .version(event.version())
        .versionType(VersionType.External)
    );
}
~~~

Nếu delete được xử lý trước một event update cũ, update cũ có thể tạo lại document. Có thể dùng một trong các chiến lược:

- Giữ tombstone document chứa ID và version xóa.
- Lưu version đã xóa ở nơi consumer có thể kiểm tra.
- Dùng external version cho delete và các index operation để event cũ bị từ chối.
- Giữ thứ tự theo aggregate trong partition và không cho consumer xử lý song song cùng aggregate.

External version trên Delete API giúp từ chối delete cũ hơn document hiện tại. Tuy nhiên, Elasticsearch chỉ giữ delete tombstone nội bộ trong khoảng thời gian giới hạn bởi cơ chế garbage collection; sau khi tombstone bị dọn, version cũ có thể không còn được bảo vệ. Nếu cần bảo vệ lâu dài trước replay rất cũ, dùng tombstone document có version hoặc lưu version đã xóa trong một kho trạng thái bền vững mà consumer kiểm tra trước khi index.

Elasticsearch lưu delete tombstone nội bộ trong một thời gian để phục vụ replication/merge, nhưng không nên xem cơ chế này là một kho lưu version xóa vĩnh viễn cho ứng dụng. Sau khi tombstone được dọn, một event cũ không có version guard có thể tạo lại document.

### Soft delete

Một số hệ thống dùng soft delete: database giữ row với deleted=true. Search projection có thể xóa document hoặc giữ field deleted để lọc. Chọn một cách thống nhất:

- Xóa document giúp index gọn hơn.
- Giữ tombstone trong index có thể hữu ích cho audit hoặc đồng bộ nhưng cần filter và retention.
- Không để document đã xóa xuất hiện trong truy vấn tìm kiếm thông thường.

## 9. Retry, backoff và Dead Letter Queue

Không phải lỗi đồng bộ nào cũng có cùng cách xử lý.

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| Tạm thời | Network reset, node restart, 429, 503 | Retry có giới hạn với exponential backoff và jitter |
| Xác thực/quyền | 401, 403 | Dừng retry nhanh, sửa credential hoặc privilege |
| Dữ liệu/schema | mapper_parsing_exception, field sai kiểu | Đưa vào DLQ, sửa mapping/payload hoặc transform |
| Stale event | External version conflict do event cũ | Đánh dấu superseded, không retry vô hạn |
| Không xác định | Timeout sau khi gửi request | Retry idempotently và kiểm tra version/result |
| Resource pressure | Queue đầy, bulk reject | Giảm concurrency/batch size, backoff và cảnh báo |

Exponential backoff làm thời gian giữa các lần retry tăng dần. Jitter thêm ngẫu nhiên để nhiều consumer không cùng retry tại một thời điểm sau sự cố.

Ví dụ lịch retry minh họa: 1 giây, 2 giây, 4 giây, 8 giây, 16 giây, có giới hạn tối đa và jitter. Giá trị thực tế cần dựa trên SLA, retry budget và khả năng cluster.

### Bulk API có lỗi từng item

Một Bulk API request có thể chứa nhiều thao tác. Response có trường errors và trạng thái riêng cho từng item. Consumer phải kiểm tra từng item:

- Item thành công được đánh dấu hoàn tất.
- Item tạm thời lỗi được retry riêng hoặc đưa lại queue.
- Item dữ liệu lỗi được chuyển DLQ.
- Item stale version được ghi nhận theo chính sách version guard.

Không retry toàn bộ batch chỉ vì một item thất bại nếu các item khác đã thành công và thao tác không được thiết kế idempotent.

### DLQ lưu gì?

Dead Letter Queue nên giữ đủ thông tin để điều tra và phát lại:

- event_id, aggregate_id, aggregate_version.
- event_type và schema version.
- Payload gốc hoặc payload đã chuẩn hóa.
- Thời điểm phát sinh, thời điểm xử lý và số lần retry.
- Index đích, consumer name và partition/offset nếu có.
- Error type, status, reason và caused_by.
- Correlation ID hoặc trace ID.

DLQ có thể là Kafka topic riêng, bảng database hoặc hệ thống queue chuyên biệt. Cần đặt retention, quyền truy cập và cảnh báo cho DLQ. Payload có dữ liệu nhạy cảm phải được bảo vệ và che theo chính sách.

Không xóa event khỏi DLQ chỉ vì đã gửi lại. Chỉ đánh dấu đã xử lý sau khi xác nhận document đã được index hoặc sự kiện được phân loại rõ là stale/invalid theo quy tắc.

## 10. Độ trễ đồng bộ và quan sát pipeline

Một pipeline đồng bộ cần đo được thời gian từ commit nghiệp vụ tới khi document tìm kiếm được.

Các metric hữu ích:

- **Outbox pending count:** số event chưa publish.
- **Oldest pending age:** tuổi của event chưa publish lâu nhất.
- **CDC lag:** độ trễ đọc transaction log hoặc connector offset.
- **Consumer lag:** số message hoặc thời gian consumer chậm hơn broker.
- **Indexing latency:** thời gian từ nhận event tới khi Elasticsearch chấp nhận thao tác.
- **Search visibility latency:** thời gian từ database commit tới khi document có thể được search sau refresh.
- **Retry count:** số lần retry theo error class.
- **DLQ count/age:** số event lỗi và tuổi event lâu nhất.
- **Version conflict count:** số event bị từ chối vì đã cũ.
- **Reconciliation mismatch:** số đối tượng khác nhau giữa nguồn và index.

### Phân biệt indexed và searchable

Elasticsearch có thể chấp nhận index operation nhưng document chưa xuất hiện ngay trong search vì refresh chưa chạy. Do đó, hai thời điểm khác nhau:

1. **Index acknowledgement:** Elasticsearch xác nhận thao tác index đã được xử lý.
2. **Search visibility:** document đã xuất hiện trong search sau refresh.

Không nên gọi refresh ngay sau từng document trong production vì có thể làm tăng chi phí indexing. Dùng refresh policy phù hợp với workload; chỉ dùng wait_for hoặc refresh chủ động ở những luồng cần read-after-write và đã đánh giá tác động.

### Ví dụ tính đồng bộ end-to-end

Giả sử:
- Database commit lúc 10:00:00.000.
- Outbox relay publish lúc 10:00:00.120.
- Consumer nhận lúc 10:00:00.180.
- Elasticsearch xác nhận index lúc 10:00:00.240.
- Document searchable sau refresh lúc 10:00:01.000.

Khi đó:
- Publish lag khoảng 120 ms.
- Consumer/indexing lag khoảng 120 ms.
- Search visibility lag khoảng 1 giây tính từ database commit.

Đo cả ba giai đoạn giúp xác định pipeline chậm ở database relay, broker, consumer, Elasticsearch indexing hay refresh.

## 11. Reconciliation: phát hiện và sửa sai lệch

Outbox/CDC giảm nguy cơ mất event nhưng không loại bỏ mọi lỗi vận hành. Event có thể vào DLQ, connector có thể bị reset, mapping có thể thay đổi hoặc index bị xóa nhầm. Cần có reconciliation để so sánh database và Elasticsearch.

Một số cách:

**Đối chiếu theo ID và version.** Lấy một tập ID từ database, đọc document tương ứng trong Elasticsearch và so sánh version hoặc checksum.

**Đếm theo phân vùng.** So sánh số lượng bản ghi theo tenant, ngày hoặc nhóm nghiệp vụ. Chênh lệch count là tín hiệu điều tra, nhưng count bằng nhau không chứng minh nội dung giống nhau.

**Checksum theo batch.** Chuẩn hóa các field quan trọng, tạo hash theo từng nhóm ID rồi so sánh hai phía. Nếu hash khác, chia nhỏ nhóm để tìm bản ghi sai lệch.

**Kiểm tra event backlog.** Đối chiếu outbox pending, consumer lag và DLQ. Một index mismatch có thể xuất phát từ pipeline chưa xử lý hết chứ không phải dữ liệu đã mất.

### Sửa sai lệch

Khi phát hiện document thiếu hoặc cũ:

1. Xác nhận database là nguồn chuẩn.
2. Đọc trạng thái mới nhất và version hiện tại của aggregate.
3. Tạo projection từ trạng thái chuẩn hoặc phát một event repair có version hợp lệ.
4. Ghi document bằng ID ổn định và version guard.
5. Đọc lại Elasticsearch và so sánh field/checksum.
6. Lưu audit record của đợt repair.

Không sửa database chỉ để khớp với Elasticsearch nếu Elasticsearch là bản chiếu. Nếu nguồn chuẩn có dữ liệu sai, sửa bằng quy trình nghiệp vụ và để event mới cập nhật projection.

## 12. Backfill và rebuild index

Khi tạo index mới, đổi mapping hoặc cần khôi phục sau khi mất dữ liệu, phải backfill từ nguồn chuẩn. Cần xử lý race giữa snapshot database và các thay đổi phát sinh trong lúc backfill.

Một chiến lược phổ biến:

1. Ghi nhận một watermark hoặc database snapshot boundary.
2. Đọc dữ liệu database theo batch và tạo document cho index mới.
3. Đồng thời tiếp tục thu nhận event sau watermark vào queue hoặc outbox.
4. Khi backfill xong, replay event phát sinh sau watermark.
5. Dùng aggregate version để tránh event cũ ghi đè trạng thái mới.
6. Chạy reconciliation.
7. Chuyển alias đọc sang index mới sau khi xác minh.

Luồng:

~~~mermaid
flowchart TD
    DB[(Database snapshot)] --> BACKFILL[Batch backfill]
    BACKFILL --> NEWIDX[(New Elasticsearch index)]
    LOG[Events after watermark] --> REPLAY[Replay events]
    REPLAY --> NEWIDX
    NEWIDX --> VERIFY[Count, version and checksum checks]
    VERIFY --> SWITCH[Switch read alias]
~~~

Nếu chỉ chạy scan database rồi index từng document trong khi ứng dụng tiếp tục ghi, một bản ghi có thể thay đổi giữa thời điểm scan và thời điểm index. Event version và replay sau watermark giúp hội tụ về trạng thái mới nhất.

Không dùng timestamp ứng dụng đơn lẻ làm watermark nếu đồng hồ không đồng bộ hoặc transaction commit order khác với event timestamp. Ưu tiên database log position, transaction snapshot boundary hoặc một cơ chế watermark được xác định rõ.

### Chuyển alias

Sau khi index mới hoàn tất và được xác minh, chuyển alias đọc trong một request:

~~~json
POST _aliases
{
  "actions": [
    {
      "remove": {
        "index": "products-v1",
        "alias": "products-read"
      }
    },
    {
      "add": {
        "index": "products-v2",
        "alias": "products-read"
      }
    }
  ]
}
~~~

Giữ index cũ trong thời gian rollback theo chính sách. Chỉ xóa sau khi đã xác nhận truy vấn, dữ liệu và luồng ghi hoạt động ổn định.

## 13. Chọn giữa Outbox, CDC và dual write trực tiếp

| Tiêu chí | Dual write trực tiếp | Transactional Outbox + relay | CDC từ outbox |
|---|---|---|---|
| Atomic DB change + event | Không | Có, trong cùng DB transaction | Có, nếu outbox được ghi cùng transaction |
| Mất event sau DB commit | Có thể xảy ra | Outbox giữ event bền vững | Outbox/WAL cung cấp event |
| Độ phức tạp ban đầu | Thấp | Trung bình | Trung bình đến cao |
| Hệ thống phụ trợ | DB và Elasticsearch | DB, relay, có thể broker | DB log, CDC connector, broker |
| Delivery | Phụ thuộc code retry | Thường at-least-once | Thường at-least-once tùy connector/broker |
| Quan sát backlog | Tự xây | Outbox pending và relay metrics | Connector lag và consumer lag |
| Phù hợp | Prototype hoặc dữ liệu có thể tái tạo, ít rủi ro | Hệ thống cần event bền vững và kiểm soát | Hệ thống streaming hoặc nhiều consumer |

### Khi nào dual write trực tiếp có thể chấp nhận?

Có thể dùng cho prototype, dữ liệu cache không quan trọng hoặc index có thể tái tạo dễ dàng, nếu ứng dụng có cơ chế repair và chấp nhận sai lệch ngắn hạn. Ngay cả khi chọn cách đơn giản, vẫn nên:

- Dùng ID ổn định.
- Không giả định timeout nghĩa là thao tác chưa chạy.
- Ghi log và metric lỗi đồng bộ.
- Có job reconciliation.
- Không để Elasticsearch trở thành nguồn dữ liệu chuẩn ngoài ý muốn.

### Khi nào nên dùng outbox?

Outbox phù hợp khi mỗi thay đổi database cần được phát đi bền vững, nhưng hệ thống không cần transaction đồng bộ xuyên database và Elasticsearch. Đây là lựa chọn tốt cho ứng dụng nghiệp vụ có yêu cầu không mất event.

### Khi nào nên dùng CDC?

CDC phù hợp khi đã có nền tảng streaming, cần throughput cao, nhiều consumer hoặc muốn đọc thay đổi từ transaction log. Cần đội ngũ vận hành connector, broker, schema và retention log.

Outbox và CDC có thể kết hợp: ứng dụng ghi outbox; Debezium đọc outbox qua transaction log và phát event sang Kafka; consumer index Elasticsearch.

## 14. Xử lý bulk và throughput

Khi lượng event lớn, index từng document bằng một request có thể tạo overhead mạng và làm giảm throughput. Bulk API cho phép gom nhiều thao tác.

Ví dụ consumer gửi bulk:

~~~java
BulkResponse response = elasticsearchClient.bulk(request -> request
    .operations(operations)
);

for (BulkResponseItem item : response.items()) {
    if (item.error() != null) {
        // Classify item failure and retry or send to DLQ.
    }
}
~~~

Bulk size cần được điều chỉnh theo kích thước payload, số shard, latency và tài nguyên cluster. Batch quá lớn có thể gây heap pressure, request timeout hoặc indexing pressure. Batch quá nhỏ làm tăng overhead request.

Nguyên tắc vận hành:

- Giới hạn cả số operation và tổng byte trong một batch.
- Kiểm tra từng item trong response.
- Tách lỗi retryable khỏi lỗi mapping/validation.
- Giới hạn số batch chạy song song.
- Dùng backoff khi nhận 429 hoặc rejection.
- Theo dõi bulk latency, indexing pressure và queue.
- Không commit message offset trước khi các thao tác cần thiết đã được xác nhận theo semantics của consumer.

Với Kafka consumer, nếu một bulk chứa message từ nhiều partition, cần quản lý offset theo partition và chỉ commit đến offset liên tục đã hoàn tất. Không commit vượt qua một message thất bại chưa được xử lý nếu muốn bảo đảm không mất event.

## 15. Schema evolution và version hóa event

Event có thể sống lâu hơn phiên bản ứng dụng đã tạo ra nó. Consumer mới phải đọc được event cũ trong thời gian replay hoặc khi backlog kéo dài.

Nên thêm metadata:

~~~json
{
  "event_id": "c9a4fbd3-6d2f-4f2b-8ef3-9dfe8d7a1001",
  "event_type": "ProductChanged",
  "schema_version": 2,
  "aggregate_type": "Product",
  "aggregate_id": "p-100",
  "aggregate_version": 12,
  "occurred_at": "2026-11-29T10:30:00Z",
  "payload": {
    "product_id": "p-100",
    "name": "Mechanical Keyboard",
    "price": 89.9,
    "status": "ACTIVE"
  }
}
~~~

Một số quy tắc:

- Ưu tiên thay đổi tương thích ngược như thêm field optional.
- Không đổi ý nghĩa field đang dùng mà không tăng schema version.
- Consumer bỏ qua field không cần thiết nhưng phải xử lý field bắt buộc bị thiếu.
- Có adapter chuyển event version cũ sang projection model hiện tại.
- Giữ event cũ đủ lâu để đáp ứng replay và rebuild.
- Mapping Elasticsearch mới phải được triển khai trước khi consumer phát dữ liệu theo schema mới.

Nếu đổi kiểu field Elasticsearch không tương thích, tạo index version mới và backfill. Không mong muốn mapping cũ tự chuyển đổi theo event mới.

## 16. Bảo mật và quyền trong pipeline đồng bộ

Pipeline đồng bộ có thể mang dữ liệu khách hàng, đơn hàng hoặc thông tin nội bộ. Cần bảo vệ cả outbox, broker, consumer và Elasticsearch.

- Chỉ lưu các field cần cho search projection trong event.
- Mã hóa kết nối giữa application, database, broker và Elasticsearch.
- Giới hạn quyền đọc outbox và topic cho đúng relay/consumer.
- Dùng credential riêng cho từng service.
- Không ghi toàn bộ payload hoặc secret vào log.
- Áp dụng retention và xóa dữ liệu nhạy cảm theo chính sách.
- Bảo vệ DLQ vì payload lỗi vẫn có thể chứa dữ liệu gốc.
- Theo dõi audit cho replay, repair và thao tác xóa.

Elasticsearch index thường được tối ưu cho truy vấn, không nhất thiết cần chứa mọi cột của database. Giảm dữ liệu sao chép giúp hạn chế bề mặt lộ dữ liệu và giảm chi phí lưu trữ.

## 17. Quy trình điều tra khi database và Elasticsearch lệch nhau

Khi phát hiện search result khác database:

1. **Chọn aggregate cụ thể:** xác định ID nghiệp vụ và thời điểm sai lệch.
2. **Đọc database:** lấy trạng thái chuẩn và aggregate version hiện tại.
3. **Đọc Elasticsearch:** lấy document, version và metadata liên quan.
4. **Kiểm tra event:** tìm event tương ứng trong outbox, broker, consumer log hoặc DLQ.
5. **Kiểm tra thứ tự:** xác định có event cũ đến sau event mới không.
6. **Kiểm tra consumer:** tìm lỗi mapping, 401/403, 429, timeout hoặc version conflict.
7. **Xác định search visibility:** phân biệt thao tác index chưa thành công với document chưa refresh.
8. **Repair:** tạo lại projection từ database hoặc phát event repair có version hợp lệ.
9. **Xác minh:** đọc lại document, so sánh version/checksum và kiểm tra truy vấn người dùng.
10. **Ngăn tái diễn:** bổ sung metric, cảnh báo, validation hoặc kiểm soát concurrency.

Không chỉ sửa một document bằng tay rồi kết thúc điều tra. Cần tìm xem sự cố có ảnh hưởng tới một nhóm event, một partition, một index hay toàn bộ consumer.

## 18. Checklist thiết kế dual write an toàn

- [ ] Database nghiệp vụ được xác định là nguồn dữ liệu chuẩn.
- [ ] Độ trễ đồng bộ và mức nhất quán được công bố rõ.
- [ ] Thay đổi nghiệp vụ và outbox event được commit trong cùng transaction.
- [ ] Event có ID duy nhất, aggregate ID và aggregate version.
- [ ] Relay/CDC có cơ chế phục hồi khi process hoặc connector dừng.
- [ ] Delivery được xem là at-least-once và consumer xử lý duplicate an toàn.
- [ ] Document ID Elasticsearch ổn định theo aggregate.
- [ ] Version guard ngăn event cũ ghi đè trạng thái mới.
- [ ] Delete có tombstone/version strategy để tránh resurrection.
- [ ] Retry có giới hạn, backoff và jitter.
- [ ] Lỗi dữ liệu được đưa vào DLQ và có quy trình replay.
- [ ] Bulk response được kiểm tra theo từng item.
- [ ] Consumer chỉ commit offset sau khi xử lý theo semantics đã chọn.
- [ ] Có metric outbox age, consumer lag, indexing latency và DLQ.
- [ ] Có reconciliation theo ID/version/checksum.
- [ ] Có kế hoạch backfill, replay và alias cutover khi rebuild index.
- [ ] Event schema được version hóa và tương thích trong thời gian replay.
- [ ] Credential, topic, outbox và DLQ được bảo vệ.
- [ ] Có diễn tập database outage, broker outage và Elasticsearch outage.

Dual write trực tiếp dễ tạo ra khoảng thời gian mà database và Elasticsearch không đồng nhất vì hai hệ thống không cùng tham gia một transaction thông thường. Transactional outbox hoặc CDC bảo đảm thay đổi nghiệp vụ đi kèm một event bền vững; consumer idempotent, aggregate version và reconciliation giúp hệ thống hội tụ về trạng thái chuẩn. Khi thiết kế rõ mức nhất quán, thứ tự sự kiện, retry và quy trình rebuild, Elasticsearch có thể phục vụ tìm kiếm tin cậy mà không phải trở thành nguồn dữ liệu nghiệp vụ thứ hai.

