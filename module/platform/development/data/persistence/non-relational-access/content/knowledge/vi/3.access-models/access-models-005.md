# Nhân bản dữ liệu có chủ đích và xác định nguồn chịu trách nhiệm

## 1. Bài toán: một dữ liệu, nhiều cách truy cập

Trong hệ thống Java, một đối tượng nghiệp vụ có thể cần xuất hiện ở nhiều nơi. Đơn hàng được lưu để phục vụ giao dịch, một bản tóm tắt được đưa vào Redis nhằm trả lời trang chủ nhanh hơn, lịch sử thay đổi được tổ chức theo thời gian trong Cassandra, còn quan hệ khách hàng–sản phẩm có thể được biểu diễn trong Neo4j để phân tích tương tác. Tất cả đều nói về cùng một thế giới nghiệp vụ, nhưng phục vụ **những kiểu truy cập khác nhau**.

Việc chủ động giữ thêm biểu diễn của dữ liệu được gọi ở đây là **nhân bản dữ liệu có chủ đích** (*intentional data duplication / denormalization*). Quyết định này có thể giúp giảm số lượt truy vấn, tránh phép nối đắt đỏ và thiết kế mô hình đọc phù hợp với từng kho dữ liệu. Đổi lại, hệ thống phải trả lời được:

1. **Ai có quyền quyết định giá trị đúng?** Khi dữ liệu mâu thuẫn, bản nào có thẩm quyền?
2. **Ai được ghi?** Lệnh nghiệp vụ sẽ cập nhật nguồn nào trước?
3. **Bản sao được tạo và đồng bộ bằng cách nào?** Hành vi khi đồng bộ bị trễ hay lỗi là gì?
4. **Người đọc chấp nhận dữ liệu cũ đến mức nào?** Cần tính nhất quán nào cho từng thao tác?
5. **Làm sao sửa sai, xóa dữ liệu và xây dựng lại bản sao?**

Trong chương **Mô hình truy cập** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, đây là quyết định nền tảng trước khi tích hợp driver, repository hoặc các thư viện Java truy cập MongoDB, Redis, Cassandra và Neo4j. Nó liên quan trực tiếp đến chỉ mục, giao dịch, nhất quán, mở rộng, xử lý lỗi và chi phí vận hành.

## 2. Phân biệt các loại “bản sao”

Thuật ngữ *replication* thường được dùng rộng, nhưng cần tách các khái niệm để chọn đúng cơ chế.

| Loại bản sao | Mục đích chính | Ví dụ | Ai chịu trách nhiệm giữ đúng? |
|---|---|---|---|
| **Replica hạ tầng** | Chịu lỗi, tăng độ sẵn sàng, có thể mở rộng đọc | Các replica của MongoDB replica set | Database và chính sách replication/consistency |
| **Cache** | Giảm độ trễ và số lần đọc nguồn | Redis lưu tóm tắt đơn hàng với TTL | Ứng dụng và chính sách cache invalidation/refresh |
| **Read model / projection** | Tối ưu một mẫu truy vấn cụ thể | Cassandra lưu lịch sử hoạt động theo người dùng–thời gian | Pipeline xây dựng projection từ thay đổi của nguồn |
| **Bản sao trong cùng kho** | Tránh join hoặc tối ưu tra cứu | Tên sản phẩm được lưu trong từng dòng đơn hàng | Quy tắc cập nhật của domain và thiết kế lưu trữ |
| **Bản sao tích hợp** | Phục vụ khả năng tìm kiếm hoặc quan hệ ở hệ khác | Neo4j lưu các quan hệ từ sự kiện nghiệp vụ | Chủ dữ liệu gốc và cơ chế đồng bộ sang graph |

**Replica của database không đồng nghĩa với read model độc lập.** Replica thường được đồng bộ bởi chính hệ quản trị lưu trữ. Với Redis cache hoặc projection Cassandra/Neo4j, ứng dụng cần tự xác định sự kiện, phiên bản, thời điểm đồng bộ và cách phục hồi.

Hai khái niệm liên quan:

- **Denormalization:** chấp nhận lưu lặp thông tin để truy cập hiệu quả; có thể ngay trong một MongoDB collection.
- **Polyglot persistence:** dùng nhiều loại kho dữ liệu cho các yêu cầu khác nhau. Có thể áp dụng mà không phải nhân bản mọi dữ liệu, và có thể dùng denormalization ngay cả khi chỉ có một database.

Không nên mặc định một bản sao nằm ở nhiều kho là nhiều “nguồn chân lý” ngang nhau. Khi cùng một thuộc tính được ghi độc lập ở nhiều nơi mà không có quy tắc hòa giải, mâu thuẫn trở thành đặc tính của thiết kế.

## 3. “Nguồn chịu trách nhiệm” nghĩa là gì?

**Nguồn chịu trách nhiệm** (*authoritative source*, thường gọi là *system of record* hoặc *source of truth*) là thành phần có quyền xác nhận trạng thái có hiệu lực của một dữ liệu nghiệp vụ. Nguồn này trả lời các câu hỏi: dữ liệu nào đúng, thay đổi nào hợp lệ, ai được thay đổi và bản sao nào cần sửa khi lệch.

Ví dụ, trong một hệ thống bán hàng:

| Dữ liệu / trường | Nguồn chịu trách nhiệm | Bản sao có thể có | Quy tắc khi mâu thuẫn |
|---|---|---|---|
| Trạng thái đơn hàng | **Order Service**, lưu bền trong kho đơn hàng | Redis cache đơn, Cassandra order timeline | Trạng thái từ Order Service có hiệu lực |
| Giá niêm yết hiện tại | **Catalog/Pricing Service** | Cache tra cứu giá, index tìm kiếm | Dùng giá hiện tại từ chủ sở hữu cho chức năng báo giá |
| Giá đã chốt khi đặt đơn | **Order Service** (snapshot trong đơn) | Read model của trang lịch sử | Giữ giá tại thời điểm chốt; không ghi đè theo giá danh mục mới |
| Số lượng tồn có thể bán | **Inventory Service** | Cache tồn kho hiển thị | Lệnh đặt hàng phải theo quy tắc xác nhận tồn của Inventory Service |
| Quan hệ “đang theo dõi” | **Social/Relationship Service** | Neo4j hoặc mô hình gợi ý | Chủ quan hệ quyết định tạo/hủy quan hệ |

Điểm tinh tế: **quyền sở hữu được xác định theo ý nghĩa nghiệp vụ**, có thể ở cấp aggregate hoặc từng trường, chứ không thể máy móc gán “MongoDB là nguồn chân lý cho mọi thứ”. “Giá hiện tại” và “giá đã chốt” là hai sự kiện nghiệp vụ khác nhau dù cùng mang tên “giá”.

Một **bản sao đọc** có thể chịu trách nhiệm phục vụ truy vấn nhanh, đồng thời **không có quyền tự ý thay đổi dữ liệu gốc**. Ví dụ Redis trả lời “đơn hiện hiển thị trạng thái gì”, nhưng lệnh “hủy đơn” phải đi về Order Service để kiểm tra điều kiện hủy và lưu thay đổi hợp lệ.

### 3.1. Domain ownership khác physical storage

Nên tách ba lớp trách nhiệm:

1. **Chủ nghiệp vụ:** dịch vụ/use case quyết định trạng thái hợp lệ theo quy tắc domain.
2. **Nguồn lưu bền có thẩm quyền:** database/collection/table nơi chủ nghiệp vụ cam kết ghi trạng thái.
3. **Chủ projection:** thành phần tạo, cập nhật, theo dõi và tái tạo bản sao phục vụ đọc.

Trong hệ thống nhỏ, cả ba có thể cùng nằm trong một ứng dụng Java. Trong microservices, chúng có thể nằm ở các dịch vụ riêng. Dù kiến trúc nào, mỗi thao tác ghi nghiệp vụ vẫn cần có **một đường ghi được định nghĩa rõ ràng**.

### 3.2. Bản mô tả quyền sở hữu tối thiểu

Đối với mỗi bản sao, cần ghi thành hợp đồng:

| Thuộc tính | Nội dung ví dụ |
|---|---|
| Tên dữ liệu và key | \`OrderSummary\` theo \`orderId\` |
| Chủ nghiệp vụ | Order Service |
| Nguồn có thẩm quyền | MongoDB \`orders\` |
| Bản sao | Redis \`order:summary:{orderId}\` |
| Chủ đường ghi | API command của Order Service |
| Cơ chế đồng bộ | Outbox event → consumer cập nhật Redis |
| Chính sách nhất quán | Chấp nhận trạng thái trễ tối đa theo SLO của màn hình; lệnh sửa/hủy luôn kiểm tra nguồn |
| Cách giải quyết xung đột | Chỉ áp dụng thay đổi có \`version\` mới hơn |
| Cách phục hồi | Xóa hoặc xây lại cache từ nguồn MongoDB |
| Xóa/retention | Xóa cache khi đơn bị xóa theo chính sách; giới hạn lưu sự kiện/bản sao |

Ghi rõ nguồn chịu trách nhiệm ngay từ thiết kế tránh việc một nhóm mới đọc cache, tưởng đó là nguồn chuẩn rồi bổ sung chức năng ghi trực tiếp vào Redis.

## 4. Khi nào nên cố ý nhân bản dữ liệu?

### 4.1. Truy vấn cần cách sắp xếp hoặc khóa khác

Ví dụ bản ghi đơn hàng được tối ưu cho \`orderId\`, trong khi trang lịch sử cần danh sách đơn theo \`customerId\`, sắp xếp giảm dần theo thời gian. Bạn có thể thêm index phù hợp ngay trong MongoDB. Nếu đường đọc có nhu cầu lưu lượng, retention hoặc mô hình truy vấn khác biệt lớn, có thể xây một read model riêng.

**Quyết định đầu tiên là tối ưu đường truy cập ngay trong hệ đang dùng** (index, projection, phân trang, materialized view khi phù hợp), rồi mới đánh giá lợi ích và chi phí của bản sao độc lập.

### 4.2. Chức năng cần cấu trúc lưu trữ khác

- **MongoDB/document:** lưu tổng thể nghiệp vụ đọc cùng nhau, chẳng hạn đơn hàng và dòng hàng.
- **Redis/key–value:** trả nhanh kết quả theo một key hoặc giữ trạng thái tạm với TTL.
- **Cassandra/wide-column:** tổ chức sự kiện theo partition key và clustering key cho truy vấn theo thời gian.
- **Neo4j/graph:** biểu diễn cạnh giữa thực thể để duyệt quan hệ.

Việc đưa dữ liệu gốc sang một kho chuyên biệt là hợp lý khi phép truy vấn đó thật sự quan trọng. Nhưng mỗi read model riêng phải có chủ sở hữu, cách cập nhật và tiêu chí đo hiệu quả.

### 4.3. Giảm phụ thuộc trên đường đọc

Ví dụ trang chi tiết đơn hàng cần hiển thị tên sản phẩm đã mua. Nếu lưu **tên tại thời điểm mua** trong đơn, API không cần gọi Catalog Service mỗi lần đọc và cũng không bị đổi lịch sử khi sản phẩm được đổi tên.

Đây không đơn thuần là “cache tên sản phẩm”. Tên tại thời điểm mua có thể là **dữ liệu lịch sử có thẩm quyền trong chính đơn hàng**, còn tên sản phẩm hiện tại thuộc Catalog. Phải phân biệt hai ý nghĩa trước khi thiết kế đồng bộ.

## 5. Mẫu kiến trúc: một đường ghi, nhiều đường đọc

Một kiến trúc phổ biến là giữ đường ghi có chủ sở hữu rõ ràng, sau đó tạo các projection được tối ưu cho truy vấn.

~~~mermaid
flowchart TD
    W["Client: lệnh thay đổi đơn"] --> A["Order Application Service"]
    A --> T["Giao dịch tại nguồn"]
    T --> O[("MongoDB: orders có thẩm quyền")]
    T --> X[("MongoDB: outbox")]
    X --> P["Outbox relay / CDC"]
    P --> E[("Message broker / event log")]
    E --> C1["Redis projection consumer"]
    E --> C2["Cassandra timeline consumer"]
    E --> C3["Neo4j relationship consumer"]
    C1 --> R[("Redis: cache tóm tắt")]
    C2 --> D[("Cassandra: dòng thời gian")]
    C3 --> G[("Neo4j: quan hệ")]
    Q["Client: truy vấn đọc"] --> B["Query service / API"]
    B --> R
    B --> D
    B --> G
    B -. "Đọc nguồn khi cần trạng thái có thẩm quyền" .-> O
~~~

Trong mô hình này:

- **Application service** xử lý lệnh và quy tắc nghiệp vụ.
- **Nguồn MongoDB** lưu trạng thái đơn đã chấp nhận.
- **Outbox** ghi ý định xuất bản sự kiện trong cùng giao dịch với thay đổi nguồn, khi nền tảng và cấu hình hỗ trợ giao dịch đó.
- **Relay/broker** chuyển sự kiện cho consumer; consumer không được giả định sự kiện chỉ đến đúng một lần.
- **Redis/Cassandra/Neo4j** nhận dữ liệu cần thiết cho các truy vấn của riêng chúng.
- **Query service** phải biết giới hạn độ mới của bản sao và chọn đọc nguồn khi tính đúng yêu cầu.

Đây là ví dụ có nhiều kho để minh họa cơ chế. Ứng dụng thực tế có thể chỉ cần MongoDB và Redis, hoặc một database với vài index. Không nên tạo ba projection chỉ vì có ba loại database.

### 5.1. Luồng ghi và đồng bộ theo thời gian

~~~mermaid
sequenceDiagram
    participant UI as Client
    participant S as Order Service
    participant DB as MongoDB
    participant R as Outbox relay
    participant MQ as Broker
    participant C as Consumer
    participant P as Projection

    UI->>S: UpdateOrderStatus(orderId, expectedVersion)
    S->>DB: Transaction: update orders + insert outbox event
    DB-->>S: Commit thành công
    S-->>UI: Xác nhận lệnh đã ghi vào nguồn
    Note over UI,P: Projection có thể chưa theo kịp tại thời điểm trả lời
    R->>DB: Đọc các event chưa chuyển
    R->>MQ: Publish OrderStatusChanged
    MQ-->>R: Acknowledgment
    MQ->>C: Deliver event (có thể lặp)
    C->>P: UpsertIfNewer(orderId, version, payload)
    P-->>C: Đã áp dụng hoặc bỏ qua bản cũ
    C-->>MQ: Acknowledge sau khi xử lý an toàn
~~~

Nếu API trả “thành công” ngay khi MongoDB commit, kết quả đó **không đồng nghĩa** tất cả projection đã cập nhật. Tính nhất quán sau ghi cần được định nghĩa như một phần của hợp đồng API và trải nghiệm người dùng.

## 6. Các cơ chế đồng bộ và đánh đổi

| Cơ chế | Cách vận hành | Điểm mạnh | Rủi ro / phạm vi phù hợp |
|---|---|---|---|
| **Cache-aside** | Đọc cache; miss thì đọc nguồn và điền cache | Đơn giản, cache chỉ cần dữ liệu truy cập | Cache cũ, stampede, race giữa miss và update |
| **Write-through qua một thành phần** | Lệnh ghi đi qua một lớp quản lý nguồn và cache | Đường ghi có điểm kiểm soát tập trung | Không tự tạo giao dịch nguyên tử giữa hai kho; phải xử lý lỗi từng bước |
| **Dual write trực tiếp** | Ghi nguồn rồi ghi bản sao trong một request | Dễ hình dung khi mới triển khai | Crash giữa hai lần ghi khiến lệch; retry và xác nhận rất phức tạp |
| **Transactional outbox** | Ghi thay đổi nguồn và event vào cùng giao dịch, chuyển event sau | Tránh mất ý định phát event khi process chết sau commit | Relay, duplicate, backlog và trạng thái consumer cần được xử lý |
| **Change Data Capture (CDC)** | Đọc thay đổi từ log/change stream của nguồn | Không cần mọi caller tự phát event; bắt được thay đổi dữ liệu | Cần quản lý vị trí đọc, retention, schema, snapshot; thay đổi DB không tự có ngữ nghĩa domain |
| **Snapshot/backfill** | Quét nguồn để xây mới projection | Dùng khi khởi tạo hoặc khắc phục lệch dữ liệu | Dữ liệu nguồn vẫn có thể thay đổi khi backfill; cần điểm bắt đầu, watermark và đồng bộ chuyển tiếp |
| **Periodic reconciliation** | So sánh trạng thái nguồn và bản sao, rồi sửa sai | Phát hiện sự cố lặng lẽ, hỗ trợ phục hồi | Có chi phí quét, độ trễ phát hiện và cần quy tắc so khớp |

**Outbox** và **CDC** có thể được kết hợp: ứng dụng ghi outbox cùng thay đổi nguồn, rồi CDC đọc collection outbox để phát sự kiện. Lợi ích là event phản ánh một quyết định nghiệp vụ đã commit; tuy nhiên pipeline vẫn cần khả năng retry và kiểm tra tiến độ.

### 6.1. Tại sao dual write đơn giản dễ hỏng?

Giả sử một handler Java thực hiện:

~~~text
1. MongoDB.updateOrderStatus("PAID")        -> thành công
2. Redis.setOrderSummary(status="PAID")      -> timeout
3. API trả lỗi hoặc retry toàn bộ lệnh
~~~

Tại bước 2, Redis có thể chưa cập nhật **hoặc đã cập nhật nhưng client không nhận được phản hồi**. Nếu retry toàn bộ lệnh mà không có idempotency, nghiệp vụ có thể bị xử lý lại, như tính tiền hoặc phát thông báo hai lần. Nếu không retry thì cache có thể giữ giá trị cũ.

Ngay cả khi cả hai lệnh thành công trong trường hợp bình thường, sự cố process chết giữa bước 1 và 2 vẫn làm lệch. Đây là lý do không thể coi hai lời gọi driver là giao dịch phân tán nguyên tử.

### 6.2. Outbox giải quyết phần nào?

Với **transactional outbox**, thay đổi đơn và bản ghi sự kiện được commit **trong cùng ranh giới giao dịch của nguồn**. Nếu giao dịch rollback, cả hai cùng không có hiệu lực. Nếu commit, bản ghi outbox tồn tại để relay tiếp tục ngay cả khi application process chết.

Outbox **không** làm event và projection hoàn tất đồng thời; event có thể được gửi nhiều lần khi relay/broker retry. Đúng mô hình cần kết hợp **at-least-once delivery**, **idempotent consumers**, theo dõi backlog và reconciliation.

Với MongoDB, giao dịch nhiều document yêu cầu cấu hình triển khai hỗ trợ transaction (ví dụ replica set hoặc sharded cluster phù hợp), và các thao tác phải tham gia cùng MongoDB session/transaction. Chú thích \`@Transactional\` không tự khiến ghi Redis, broker và MongoDB trở thành một giao dịch.

## 7. Ví dụ Java: tách lệnh nghiệp vụ khỏi projection

Đoạn mã sau minh họa hợp đồng ghi dùng **Spring transaction** với nguồn MongoDB. Phần hiện thực \`OrderStore\` và \`OutboxStore\` do tầng infrastructure đảm nhiệm; cả hai phải ghi vào **cùng MongoDB transaction**. Ví dụ giả định trạng thái mới đã được kiểm tra theo luật nghiệp vụ trước khi gọi.

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.transaction.support.TransactionTemplate;

record OrderStatusChanged(
    String eventId,
    String orderId,
    long orderVersion,
    String status,
    Instant occurredAt
) {}

interface OrderStore {
    // Một thao tác ghi nguyên tử tại DB: chỉ cập nhật nếu version khớp.
    boolean changeStatusIfVersion(
        String orderId, long expectedVersion, String nextStatus
    );
}

interface OutboxStore {
    void append(OrderStatusChanged event);
}

final class ChangeOrderStatus {
    private final TransactionTemplate mongoTransaction;
    private final OrderStore orders;
    private final OutboxStore outbox;

    ChangeOrderStatus(
        TransactionTemplate mongoTransaction,
        OrderStore orders,
        OutboxStore outbox
    ) {
        this.mongoTransaction = mongoTransaction;
        this.orders = orders;
        this.outbox = outbox;
    }

    void execute(
        String orderId, long expectedVersion, String nextStatus
    ) {
        mongoTransaction.executeWithoutResult(status -> {
            boolean updated = orders.changeStatusIfVersion(
                orderId, expectedVersion, nextStatus
            );
            if (!updated) {
                throw new OptimisticLockingFailureException(
                    "Order was changed concurrently or does not exist"
                );
            }

            outbox.append(new OrderStatusChanged(
                UUID.randomUUID().toString(),
                orderId,
                expectedVersion + 1,
                nextStatus,
                Instant.now()
            ));
        });
    }
}
~~~

Các điều kiện quan trọng để ví dụ an toàn:

1. \`TransactionTemplate\` phải dùng **MongoTransactionManager** đã cấu hình đúng; hai adapter sử dụng cùng MongoDB resource và tham gia transaction do Spring quản lý.
2. \`changeStatusIfVersion\` phải thực hiện **compare-and-set ở database** (ví dụ filter theo \`_id\` và \`version\`, cập nhật và tăng version trong cùng thao tác), thay vì đọc version rồi ghi không điều kiện.
3. \`outbox.append\` ghi event vào collection của cùng giao dịch, với định danh event duy nhất; không publish trực tiếp sang broker trong transaction này.
4. \`expectedVersion + 1\` chỉ minh họa một chính sách tăng phiên bản cho aggregate. Hệ thống thật phải bảo đảm mọi đường ghi có thẩm quyền tuân theo cùng quy tắc.
5. Ví dụ chưa cài logic phân quyền, state transition, validation, idempotency key của **command** hoặc cấu hình driver. Đây là các yêu cầu của use case thực tế, độc lập với việc projection có lặp hay không.

Điểm đạt được: sau khi commit thành công, nguồn và bản ghi **ý định đồng bộ** đã được lưu cùng nhau. Sự kiện tiếp tục được chuyển đi bởi relay riêng.

### 7.1. Consumer phải chấp nhận sự kiện đến lặp và sai thứ tự

Nếu consumer nhận:

~~~text
Order-42, version=17, status="PAID"
Order-42, version=17, status="PAID"      <- gửi lại
Order-42, version=16, status="CREATED"   <- đến trễ
Order-42, version=18, status="SHIPPED"
~~~

Áp dụng tất cả theo thứ tự nhận sẽ khiến projection bị “quay ngược” từ \`PAID\` về \`CREATED\`. Cần quy tắc **chỉ nhận phiên bản mới hơn**:

~~~java
interface OrderSummaryProjection {
    // Adapter phải so sánh version và cập nhật một cách nguyên tử.
    // Trả true nếu đã áp dụng; false nếu sự kiện cũ hoặc trùng.
    boolean applyIfNewer(
        String orderId, long incomingVersion, String incomingStatus
    );
}

final class OrderSummaryConsumer {
    private final OrderSummaryProjection projection;

    OrderSummaryConsumer(OrderSummaryProjection projection) {
        this.projection = projection;
    }

    void onOrderStatusChanged(OrderStatusChanged event) {
        projection.applyIfNewer(
            event.orderId(),
            event.orderVersion(),
            event.status()
        );
        // Ack chỉ sau khi cập nhật/bỏ qua bản cũ thành công.
    }
}
~~~

**Quan trọng:** không triển khai \`applyIfNewer\` bằng chuỗi “GET version → so sánh trong Java → SET giá trị” khi có nhiều consumer song song, vì hai consumer có thể cùng đọc version cũ rồi ghi sai thứ tự. Tính so sánh và cập nhật phải được bảo đảm nguyên tử bằng cơ chế của kho đích: chẳng hạn thao tác có điều kiện hoặc script Redis cho đúng key, CAS/LWT khi phù hợp, hoặc transaction/conditional update theo công nghệ.

Các trường hợp bổ sung:

- **Event ID** giúp ghi nhận sự kiện đã xử lý khi chỉ phiên bản aggregate là chưa đủ (chẳng hạn sự kiện tác động tới nhiều projection).
- **Version tăng đơn điệu theo aggregate** phân biệt cập nhật mới/cũ; không giả định thứ tự toàn cục giữa các aggregate.
- **Schema version** của event hỗ trợ consumer đọc định dạng cũ/mới khi triển khai lệch thời điểm.
- **Thứ tự trong một aggregate** có thể cần được giữ ở producer/partition hoặc xử lý sự kiện đến trước bằng queue/retry nếu projection yêu cầu đủ chuỗi chuyển trạng thái.
- **Trạng thái bị xóa:** version vẫn cần được kiểm soát qua tombstone hoặc watermark thích hợp. Khi cache hết TTL và quên phiên bản mới nhất, một event cũ đến muộn có thể tái tạo dữ liệu lỗi thời.

Một projection chỉ cần **trạng thái mới nhất** có thể bỏ qua phiên bản trung gian nếu cập nhật mới mang đầy đủ trạng thái cần thiết. Projection **tính doanh thu cộng dồn** hoặc **lịch sử chuyển trạng thái** không thể tùy ý bỏ sự kiện; phải áp dụng chính sách idempotency và phát hiện thiếu phiên bản theo ngữ nghĩa của phép tính.

## 8. Đọc dữ liệu cũ: bảo đảm nhất quán và trải nghiệm người dùng

Khi tách nguồn và read model, hệ thống thường chấp nhận **eventual consistency** đối với một số đường đọc. Cần nói chính xác “eventually” nghĩa là gì với người dùng, thay vì mặc định mọi màn hình đều có thể đọc giá trị cũ.

| Tình huống | Yêu cầu thường gặp | Hướng thiết kế |
|---|---|---|
| Vừa đổi trạng thái đơn và xem lại | Người ra lệnh mong thấy trạng thái vừa ghi | Trả trạng thái mới trong response, đọc nguồn theo ID, hoặc wait-for-version có timeout |
| Trang gợi ý sản phẩm | Có thể chấp nhận dữ liệu trễ | Projection Neo4j/Redis cập nhật bất đồng bộ |
| Kiểm tra tồn kho trước thanh toán | Cần quyết định chính xác theo quy tắc giữ hàng | Yêu cầu xác nhận từ Inventory Service nguồn |
| Thống kê hoạt động gần đây | Có thể chấp nhận độ trễ được công bố | Cassandra read model kèm thời điểm cập nhật/watermark |
| Hủy quyền truy cập | Cần thu hồi hiệu lực theo chính sách bảo mật | Kiểm tra nguồn/phiên bản quyền, hoặc cơ chế thu hồi có bảo đảm; tránh dựa vào cache cũ không kiểm soát |

### 8.1. Read-your-writes và phiên bản

Giả sử API cập nhật trả:

~~~json
{
  "orderId": "O-42",
  "status": "PAID",
  "version": 17
}
~~~

Ngay sau đó, client có thể truy vấn read model với yêu cầu \`minVersion=17\`. Nếu bản sao chỉ có version 16, API có thể:

1. Đợi projection bắt kịp đến version 17, trong **timeout có giới hạn**.
2. Đọc trực tiếp nguồn có thẩm quyền khi nghiệp vụ cho phép.
3. Trả thông tin \`202 Accepted\` hoặc trạng thái “đang đồng bộ” nếu đó là hợp đồng rõ ràng của API.

Không được tự nhận một mô hình “read-your-writes” nếu ứng dụng chỉ đọc cache và không so phiên bản. Đọc nguồn chỉ có ý nghĩa khi lựa chọn read concern/đường truy cập đáp ứng mức nhất quán ứng dụng cần.

### 8.2. Đo độ trễ đồng bộ

Các metrics hữu ích:

- **Projection lag (thời gian):** khoảng cách giữa lúc nguồn đã xác nhận thay đổi và lúc projection áp dụng; dùng clock đồng bộ tương đối và định nghĩa phép đo nhất quán.
- **Event backlog:** lượng bản ghi/sự kiện chưa xử lý; theo dõi cả tuổi bản ghi cũ nhất.
- **Applied version / checkpoint:** mức phiên bản hoặc vị trí log đã được xử lý an toàn.
- **Dead-letter / retry count:** số sự kiện lỗi, số lần thử lại và thời gian trì hoãn.
- **Reconciliation mismatch rate:** tỷ lệ bản sao được kiểm tra có giá trị khác nguồn.

Không phải mọi event stream đều có một con số \`lastAppliedVersion\` toàn cục; version thường là theo aggregate, còn checkpoint của consumer có thể là offset hoặc resume token theo partition/stream.

## 9. Lỗi, xóa và phục hồi: phần thường bị quên

### 9.1. Thất bại sau khi nguồn đã commit

Giả sử MongoDB commit thành công, nhưng process Java chết trước khi trả HTTP. Client có thể không biết lệnh đã thành công và gửi lại. Vì vậy cần **idempotency key cho command** hoặc phép ghi điều kiện có kết quả được diễn giải rõ. Việc consumer idempotent **không tự** ngăn xử lý lặp nghiệp vụ tại nguồn.

### 9.2. Broker hoặc projection ngừng hoạt động

Nguồn vẫn có thể nhận lệnh nếu hợp đồng nghiệp vụ cho phép, còn outbox tích lũy. Hệ thống cần:

- Giới hạn và giám sát kích thước outbox, backlog, thời gian trễ.
- Retry có backoff cho lỗi tạm; phân biệt dữ liệu không hợp lệ, schema không tương thích và lỗi kết nối.
- Không xóa event khỏi outbox trước khi đạt điều kiện xác nhận chuyển giao thích hợp.
- Có quy trình replay và reconciliation; tránh rơi vào vòng retry vô hạn với một *poison message*.
- Đánh giá khi nào phải giảm tải hoặc từ chối lệnh vì độ trễ đồng bộ vượt cam kết.

Những quyết định này nằm ở ranh giới application–infrastructure, không thể giải quyết chỉ bằng tăng timeout của driver.

### 9.3. Xóa có quyền và dữ liệu nhạy cảm

Khi người dùng yêu cầu xóa dữ liệu theo chính sách áp dụng, việc xóa ở nguồn **chưa đủ** nếu bản sao tồn tại trong cache, index, graph, backup và log sự kiện. Cần lập bản đồ vị trí dữ liệu, phát tín hiệu xóa hoặc che danh tính ở các bản sao, theo dõi trạng thái xóa và chính sách retention.

Đối với projection bất đồng bộ, sự kiện \`Deleted(version=20)\` phải thắng bản cập nhật cũ \`Updated(version=19)\` đến sau. Nếu dữ liệu xóa được biểu diễn bằng **tombstone**, phải duy trì thông tin đủ lâu để tránh sự kiện cũ phục hồi bản ghi. Dữ liệu backup cần được xử lý theo quy trình retention/khôi phục đã thiết kế.

### 9.4. Rebuild projection đúng trong khi nguồn vẫn đổi

Xây lại projection từ toàn bộ nguồn không nên bắt đầu bằng cách quét một bảng đang được ghi rồi giả định mọi dữ liệu đều nhất quán theo thời điểm.

Một quy trình thường gặp:

1. Xác định **mốc đồng bộ (checkpoint/watermark)** hoặc snapshot nhất quán phù hợp với nguồn.
2. Tạo projection mới từ snapshot/backfill, không phá projection đang phục vụ đọc.
3. Nhận và áp dụng những thay đổi phát sinh sau mốc đã chọn; xử lý trùng lặp và thứ tự.
4. So sánh số lượng, checksum hoặc các bất biến nghiệp vụ giữa nguồn và projection ở những phạm vi có thể kiểm chứng.
5. Chuyển đường đọc sang projection mới, theo dõi lỗi và giữ khả năng rollback.

Tính khả thi của snapshot + change stream phụ thuộc khả năng của từng hệ, retention log và ngữ nghĩa ghi; cần thiết kế và kiểm thử với công nghệ thực tế. Không thể lấy thời gian trên đồng hồ máy ứng dụng làm checkpoint đáng tin cậy nếu không có ràng buộc đồng bộ tương ứng.

## 10. Chỉ mục, mô hình dữ liệu và chi phí của bản sao

Nhân bản có mục đích vì **đường truy cập cụ thể**. Hãy xác định cần truy vấn gì trước khi sao dữ liệu.

| Kho đích | Ví dụ biểu diễn | Đường đọc được tối ưu | Chi phí cần tính |
|---|---|---|---|
| **Redis** | \`order:summary:{id}\` với TTL | Truy cập nhanh theo order ID | RAM, chính sách eviction, đồng bộ/xóa cache, cache miss |
| **MongoDB** | Document lưu snapshot dòng đơn và địa chỉ lúc mua | Đọc đơn nguyên khối qua \`_id\` | Kích thước document, cập nhật lặp, index và giới hạn document |
| **Cassandra** | Timeline phân vùng theo \`(customerId, timeBucket)\` | Đọc sự kiện của khách theo khoảng thời gian | Phân vùng quá rộng/nóng, tombstone, compaction, replica |
| **Neo4j** | Quan hệ \`(:User)-[:BOUGHT]->(:Product)\` | Duyệt người dùng–sản phẩm và quan hệ liên quan | Nút có bậc lớn, chỉ mục điểm bắt đầu, chi phí cập nhật cạnh |

Ví dụ event \`OrderPaid\` được chuyển đến Cassandra để xây timeline. Consumer cần xác định **partition key, clustering key và chính sách chống ghi lặp** trước khi triển khai. Chọn một partition cho toàn bộ đơn của mọi người dùng sẽ khiến truy cập lệch; còn chia theo \`customerId\` và time bucket có thể hợp lý khi truy vấn phục vụ chính là xem lịch sử của một khách trong khoảng thời gian.

Nhân bản cũng làm tăng:

- **Write amplification:** một thay đổi nghiệp vụ gây nhiều thao tác ghi, index update và network transfer.
- **Storage amplification:** nhiều phiên bản dữ liệu, replica, cache, log và backup.
- **Operational complexity:** job đồng bộ, observability, versioning, xử lý sự cố và on-call.
- **Schema evolution cost:** khi tên hoặc ý nghĩa trường thay đổi, nhiều consumer phải được nâng cấp theo lịch phù hợp.

Lợi ích cần được chứng minh bằng **độ trễ đọc, thông lượng, khả năng mở rộng hoặc sự đơn giản của truy vấn**, so với các khoản tăng chi phí này.

## 11. Những câu hỏi ra quyết định

Trước khi xây thêm một bản sao, hãy hoàn thành bảng sau cho use case của mình:

| Câu hỏi | Trả lời tối thiểu cần có |
|---|---|
| Bản sao phục vụ **truy vấn nào**? | Đầu vào, điều kiện lọc, sắp xếp, số kết quả và SLO |
| Có thể dùng index/projection ngay tại nguồn không? | Giải pháp đơn giản đã thử và kết quả đo |
| **Ai sở hữu** dữ liệu và từng thuộc tính? | Tên service/use case, nguồn có thẩm quyền, owner |
| Có bao nhiêu nơi được nhận **command ghi**? | Một đường ghi rõ ràng; ngoại lệ có quy tắc hòa giải cụ thể |
| Đồng bộ theo cách nào? | Outbox, CDC, cache-aside, batch/snapshot hoặc kết hợp |
| Mất, lặp, đảo thứ tự event xử lý thế nào? | Version, idempotency, checkpoint, retry và replay |
| Người đọc chấp nhận bản sao cũ tới đâu? | Staleness SLO, fallback, read-your-writes khi cần |
| Làm sao **xóa và xây lại** dữ liệu? | Quy trình rebuild, so khớp, retention/tombstone |
| Chi phí tăng là bao nhiêu? | Dung lượng, replica, write load, network, nhân lực |
| Làm sao biết đang sai? | Lag metrics, đối soát và cảnh báo cụ thể |

Nếu chưa xác định rõ chủ sở hữu và cơ chế phục hồi, tốt nhất chưa nên mở thêm đường ghi vào bản sao. Dù vậy, có thể dùng một cache đơn giản khi có TTL, nguồn rõ ràng và khả năng xóa/xây lại phù hợp.

## 12. Bài tập ứng dụng

**Bối cảnh:** một nền tảng bán hàng dùng Java, MongoDB chứa đơn hàng, Redis phục vụ trang lịch sử nhanh, Cassandra lưu dòng thời gian các thay đổi trạng thái và Neo4j quản lý quan hệ sản phẩm–nhóm khách hàng. Trước đây, controller đã ghi đồng thời MongoDB và Redis, thỉnh thoảng xảy ra trạng thái đơn hiển thị sai.

**Yêu cầu:**

1. Chỉ ra nguồn chịu trách nhiệm của \`Order.status\`, giá lúc đặt hàng và quan hệ nhóm khách hàng. Nêu rõ quyền sở hữu có thể khác nhau theo thuộc tính.
2. Vẽ đường ghi \`PAID\` từ application service đến nguồn, outbox và các projection. Xác định lúc nào API được phép báo đã ghi thành công.
3. Thiết kế event mang \`eventId\`, \`orderId\`, \`aggregateVersion\`, \`status\`, \`occurredAt\`, \`schemaVersion\`. Giải thích ý nghĩa từng trường.
4. Consumer nhận version 8, rồi 7, rồi 8 lặp, rồi 9: state của projection sau từng lần nên là gì? Với timeline dạng append, cách xử lý có giống cache trạng thái mới nhất không?
5. Lập cách xử lý khi Redis không truy cập được 15 phút, Cassandra consumer chết sau khi ghi nhưng trước ack, và khi một đơn bị xóa theo chính sách.
6. Đề xuất hai chỉ số vận hành đo **độ mới và độ đúng** của projection, cùng một quy trình đối soát định kỳ.

**Gợi ý lời giải:**

- \`Order.status\` được xác nhận bởi Order Service và kho đơn có thẩm quyền; cache Redis chỉ phục vụ đọc. Giá lúc mua là snapshot trong đơn; giá niêm yết hiện tại thuộc chủ Catalog/Pricing. Quan hệ nhóm khách có thể thuộc Relationship Service nếu nó là chủ nghiệp vụ của quan hệ.
- Command ghi tại MongoDB và outbox trong cùng giao dịch nguồn; API có thể xác nhận **đã ghi vào nguồn** sau commit. Redis/Cassandra/Neo4j đồng bộ sau bằng consumer theo hợp đồng nhất quán được công bố.
- Với **projection trạng thái mới nhất**, version 8 được áp dụng, version 7 và version 8 trùng bị bỏ qua, version 9 thay thế version 8. Điều kiện so phiên bản phải nguyên tử. Với **event timeline**, cần lưu từng event một lần dựa trên event ID hoặc khóa sự kiện duy nhất, không tự bỏ version 7 chỉ vì version 8 đã đến nếu lịch sử đầy đủ là yêu cầu.
- Redis lỗi có thể khiến API đọc nguồn hoặc trả thông tin tạm thời theo SLO; consumer tiếp tục xử lý có giới hạn và replay. Cassandra đã ghi nhưng chưa ack phải xử lý lặp an toàn. Xóa dữ liệu cần lan truyền tới các bản sao và kiểm soát sự kiện cũ.
- Theo dõi **event age/lag** và **mismatch rate** khi đối soát một tập order ID từ projection với nguồn. Khi lag tăng, cần tìm xem nghẽn ở outbox, broker, consumer hay kho đích.

## 13. Ghi nhớ

Nhân bản dữ liệu có chủ đích là cách **đổi chi phí ghi, dung lượng và đồng bộ lấy đường đọc phù hợp hơn**. Nó hiệu quả khi hệ thống xác định rõ dữ liệu nào có thẩm quyền, ai được sửa, bản sao được làm mới ra sao và làm gì khi các bản không khớp.

Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, hãy đặt **quy tắc nghiệp vụ và nguồn chịu trách nhiệm ở đường ghi**, còn adapter, driver và các projection hiện thực cách đọc phù hợp. Outbox/CDC, idempotency, version và reconciliation giúp chuyển dữ liệu có thể phục hồi; nhưng không thay thế quyết định ban đầu về ownership, độ mới chấp nhận được và tính đúng cần bảo đảm.
