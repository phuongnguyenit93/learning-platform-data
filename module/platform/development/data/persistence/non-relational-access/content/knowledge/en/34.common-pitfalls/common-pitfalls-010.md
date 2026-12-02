# Xem kho tìm kiếm hoặc bản sao dẫn xuất là luôn đồng bộ với nguồn

## 1. Sai lầm nằm ở đâu?

Trong ứng dụng Java sử dụng MongoDB, Redis, Cassandra, Neo4j hoặc công cụ tìm kiếm như OpenSearch/Elasticsearch, cùng một thông tin nghiệp vụ có thể xuất hiện ở nhiều nơi:

- MongoDB lưu hồ sơ sản phẩm, đơn hàng hoặc tài khoản làm **nguồn dữ liệu có thẩm quyền** (*source of truth*).
- Redis giữ cache, bảng xếp hạng hoặc trạng thái phiên; một số dữ liệu có thể tái tạo từ nguồn, số khác có thể là dữ liệu gốc.
- OpenSearch/Elasticsearch lưu chỉ mục phục vụ tìm kiếm toàn văn, lọc và sắp xếp.
- Cassandra có thể lưu bảng đọc được thiết kế riêng cho một kiểu truy vấn, chẳng hạn lịch sử đơn hàng theo khách hàng.
- Neo4j có thể lưu hình chiếu quan hệ như «khách hàng đã mua sản phẩm nào» để gợi ý.

Mỗi bản sao có mục tiêu truy vấn, cách cập nhật và thời điểm quan sát riêng. Khi nguồn đã ghi thành công, điều đó **không chứng minh** rằng mọi bản sao dẫn xuất cũng đã cập nhật. Kết luận “dữ liệu ở tất cả hệ thống đang giống nhau” chỉ đúng khi có hợp đồng nhất quán và cơ chế xác minh cụ thể.

Giả sử lúc 10:00:00, dịch vụ Java cập nhật MongoDB: sản phẩm `P42` giảm giá từ 120.000 xuống 95.000 đồng và ngừng bán. OpenSearch vẫn có tài liệu cũ đến 10:00:18, còn Redis cache chưa hết hạn. Người dùng có thể tìm thấy sản phẩm với giá cũ hoặc tiếp tục thấy nút mua. Nếu dịch vụ đặt hàng tin giá và trạng thái từ chỉ mục, hệ thống có nguy cơ tính tiền sai hoặc nhận đơn không hợp lệ.

Vấn đề không chỉ là việc «chậm vài giây». Nó còn có thể gây mất cập nhật, dữ liệu bị đảo ngược về phiên bản cũ, bản ghi đã xóa xuất hiện lại hoặc các bảng dẫn xuất lệch nhau vô thời hạn nếu không có cơ chế phát hiện và sửa chữa.

## 2. Phân biệt nguồn dữ liệu, bản sao và mức nhất quán

“Nguồn dữ liệu có thẩm quyền” phải được xác định **cho từng thực thể và từng thuộc tính**. MongoDB có thể là nguồn giá sản phẩm, nhưng một dịch vụ thanh toán hoặc sổ cái giao dịch mới là nguồn trạng thái thanh toán. Một bản sao dẫn xuất không trở thành nguồn có thẩm quyền chỉ vì nó trả lời truy vấn nhanh.

| Loại kho / dữ liệu | Vai trò thường gặp | Vì sao có thể lệch nguồn? | Cách sử dụng an toàn |
| --- | --- | --- | --- |
| MongoDB collection gốc | Ghi dữ liệu nghiệp vụ đã được xác thực | Có độ trễ giữa primary/secondary khi đọc từ replica, hoặc lỗi giao dịch nhiều hệ thống | Chọn chính sách read/write concern theo yêu cầu; kiểm tra điều kiện nghiệp vụ tại nguồn |
| OpenSearch/Elasticsearch | Chỉ mục tìm kiếm, lọc, gợi ý | Pipeline sự kiện và thời điểm refresh chỉ mục có độ trễ | Dùng tìm ID và hiển thị dữ liệu chịu được độ trễ; xác thực lại thuộc tính quan trọng tại nguồn |
| Redis cache | Giảm số lần đọc nguồn | Invalidate chậm, TTL dài, đua ghi cache hoặc cache nhiều phiên bản | Đặt TTL theo độ nhạy, dùng key/version/invalidate phù hợp, dự phòng đọc nguồn |
| Cassandra read model | Bảng truy vấn theo partition/khách hàng | Đồng bộ bất đồng bộ, ghi thất bại một phần, sự kiện không có thứ tự toàn cục | Xác định độ trễ chấp nhận được và đối soát theo partition |
| Neo4j graph projection | Quan hệ và truy vấn đồ thị | Event chậm, quan hệ xóa chưa được xử lý, đổi identity của node | Xem graph như hình chiếu; xác minh những quan hệ quyết định quyền hoặc giao dịch ở nguồn |

Các mức bảo đảm dễ bị nhầm lẫn:

| Thuật ngữ | Ý nghĩa thực tế | Điều chưa được bảo đảm |
| --- | --- | --- |
| **Eventual consistency** | Khi ngừng phát sinh thay đổi, pipeline còn hoạt động đúng và xử lý hết tồn đọng, bản sao cuối cùng sẽ hội tụ | Không có giới hạn thời gian hội tụ mặc định; nếu sự kiện mất hoặc consumer ngừng, không tự hội tụ |
| **Read-your-writes** | Sau khi một người dùng ghi, lần đọc tiếp theo của họ thấy tối thiểu phiên bản vừa ghi | Không tự tồn tại khi đọc bằng chỉ mục tìm kiếm bất đồng bộ |
| **Monotonic reads** | Một phiên đọc không “đi lùi” từ phiên bản mới đã thấy sang phiên bản cũ | Không có nếu các request được phục vụ từ replica/cache có độ trễ khác nhau |
| **Strong consistency / linearizability** | Thao tác đọc sau một lần ghi đã hoàn tất thấy trạng thái nhất quán theo thứ tự thời gian thực, trong phạm vi hệ thống cung cấp bảo đảm đó | Không tự mở rộng qua MongoDB + Redis + search + Neo4j |
| **Đã nhận event** | Consumer hoặc broker tiếp nhận thông điệp | Chưa chắc đã ghi thành công, chỉ mục đã refresh hoặc truy vấn tìm kiếm thấy dữ liệu mới |

Đặc biệt, *đã ghi chỉ mục thành công* và *đã tìm thấy tài liệu vừa ghi* vẫn có thể là hai thời điểm khác nhau trong hệ thống tìm kiếm có chu kỳ refresh.

## 3. Các tình huống tạo ra sai lệch

### 3.1. Ghi đồng thời vào hai kho (dual-write) không nguyên tử

```mermaid
sequenceDiagram
    participant API as Java API
    participant DB as MongoDB (nguồn)
    participant Search as Search index (dẫn xuất)
    API->>DB: Cập nhật P42 phiên bản 8
    DB-->>API: Thành công
    API->>Search: Cập nhật P42 phiên bản 8
    Search--xAPI: Timeout / lỗi mạng
    Note over DB,Search: MongoDB đã là v8; search vẫn là v7
```

Không có giao dịch ACID chung mặc định giữa MongoDB và một hệ thống tìm kiếm. Đảo thứ tự ghi (search trước, MongoDB sau) cũng không giải quyết vấn đề: nguồn có thể từ chối ghi sau khi chỉ mục đã đổi. Nếu tiến trình Java sập giữa hai lần gọi, phần cập nhật còn lại có thể không bao giờ được thực hiện.

### 3.2. Sự kiện bị lặp, đến sai thứ tự hoặc bị giữ trong hàng đợi

Một luồng CDC hoặc message broker thường có cơ chế giao hàng *ít nhất một lần* (*at least once*), nên consumer phải chấp nhận event trùng. Nếu xử lý song song, các sự kiện cùng thực thể có thể được áp dụng sai thứ tự khi không partition và không có kiểm tra version.

Ví dụ nguồn lưu:

| Event | Phiên bản sản phẩm | Giá | Còn bán? |
| --- | ---: | ---: | --- |
| E21 | 21 | 120.000 | Có |
| E22 | 22 | 120.000 | Không |
| E23 | 23 | 95.000 | Không |

Search nhận lần lượt **E23 → E21 → E22**. Nếu dùng ghi đè mù quáng, chỉ mục cuối cùng hiển thị 120.000 đồng và trạng thái ngừng bán, dù nguồn đang có giá 95.000 đồng. Nếu E23 chỉ chứa phần *thay đổi giá* thay vì ảnh chụp đầy đủ, việc bỏ E21/E22 khi cần tạo index mới còn có thể làm thiếu trạng thái bán; vì vậy phải thiết kế rõ payload event và xử lý khoảng trống phiên bản (*version gap*).

### 3.3. Xóa và TTL không được truyền đầy đủ

Sự kiện xóa bị mất có thể khiến tài liệu vẫn xuất hiện trong kết quả tìm kiếm. Ngược lại, nếu search xóa vật lý một tài liệu rồi nhận event `UPSERT` cũ tới trễ, tài liệu có thể xuất hiện trở lại. Với Redis, key hết TTL không có nghĩa là hệ thống khác cũng đã xóa dữ liệu. TTL của Cassandra hoặc một kho cache dẫn xuất cũng không tự phát tín hiệu xóa có thể dùng như bản ghi thay đổi nghiệp vụ đáng tin cậy ở mọi cấu hình.

Việc thu hồi quyền truy cập, ẩn sản phẩm và yêu cầu xóa dữ liệu cá nhân là những trường hợp mà stale projection có thể gây hậu quả nghiêm trọng hơn sai lệch hiển thị.

### 3.4. Backfill và lưu lượng trực tuyến đè lẫn nhau

Khi dựng lại index từ snapshot lúc 09:00, job có thể gặp bản ghi `P42` ở phiên bản 7 sau khi luồng sự kiện đã đưa `P42` lên phiên bản 8. Nếu job backfill ghi đè không điều kiện, trạng thái tìm kiếm “đi lùi”. Nếu backfill chỉ đọc một tập bản ghi mà thiếu cách bắt các cập nhật xảy ra trong lúc quét, index mới sẽ thiếu dữ liệu ngay khi được bật.

### 3.5. Đọc nhiều hình chiếu rồi suy ra một giao dịch duy nhất

Trang chủ có thể đọc tên sản phẩm từ search, giá từ Redis và tồn kho từ MongoDB. Ba kết quả đều hợp lệ ở các thời điểm khác nhau nhưng **không cùng một snapshot**. Không nên coi kết quả tổng hợp đó là một giao dịch nhất quán, nhất là khi dùng làm căn cứ tính tiền, giữ hàng hay phân quyền.

## 4. Thiết kế đường cập nhật có thể phục hồi

Một cách triển khai phổ biến là **transactional outbox**: ghi dữ liệu nghiệp vụ và một sự kiện chờ phát đi trong cùng phạm vi giao dịch của nguồn; bộ phát nền chuyển event sang broker, rồi consumer cập nhật chỉ mục. Nếu hệ thống hỗ trợ CDC đáng tin từ log thay đổi, có thể dùng CDC thay thế hoặc phối hợp với outbox tùy yêu cầu.

```mermaid
flowchart LR
    A["Java API"] -->|"Một transaction tại nguồn"| B["MongoDB: products + outbox"]
    B --> C["Outbox publisher / CDC"]
    C --> D["Message broker"]
    D --> E["Indexer idempotent"]
    E --> F["Search index"]
    D --> G["Cache invalidator"]
    G --> H["Redis"]
    D --> I["Graph projector"]
    I --> J["Neo4j / Cassandra read model"]
    K["Đối soát và replay"] --> E
    K --> G
    K --> I
```

Lợi ích cốt lõi là: khi transaction nguồn commit, thông tin cần thiết để phát event đã được lưu bền cùng nó. Publisher lỗi có thể chạy lại. Điều này **không tạo ra exactly-once end-to-end** giữa database, broker và các đích; consumer vẫn phải xử lý idempotency, lỗi một phần, retry và kiểm tra hội tụ.

### 4.1. Ví dụ Java: cập nhật MongoDB kèm outbox

Giả sử MongoDB deployment hỗ trợ multi-document transaction, sản phẩm đã có trường `version` kiểu `long`, collection `products` và `outbox` dùng cùng transaction. Đoạn mã sau thể hiện hai thay đổi commit hoặc rollback cùng nhau:

```java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import org.bson.Document;

import java.util.Date;
import java.util.UUID;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class ProductService {
    private final MongoClient mongoClient;
    private final MongoCollection<Document> products;
    private final MongoCollection<Document> outbox;

    public ProductService(
        MongoClient mongoClient,
        MongoCollection<Document> products,
        MongoCollection<Document> outbox
    ) {
        this.mongoClient = mongoClient;
        this.products = products;
        this.outbox = outbox;
    }

    public void changePrice(String productId, long newPriceVnd) {
        if (newPriceVnd < 0) {
            throw new IllegalArgumentException("Price must be non-negative");
        }

        try (ClientSession session = mongoClient.startSession()) {
            session.withTransaction(() -> {
                Document updated = products.findOneAndUpdate(
                    session,
                    eq("_id", productId),
                    combine(
                        set("priceVnd", newPriceVnd),
                        inc("version", 1L)
                    ),
                    new FindOneAndUpdateOptions()
                        .returnDocument(ReturnDocument.AFTER)
                );
                if (updated == null) {
                    throw new IllegalArgumentException("Unknown product");
                }

                outbox.insertOne(session, new Document()
                    .append("_id", UUID.randomUUID().toString())
                    .append("aggregateId", productId)
                    .append("aggregateVersion", updated.getLong("version"))
                    .append("eventType", "PRODUCT_UPSERT")
                    .append("payload", new Document("priceVnd", newPriceVnd)
                        .append("sellable", updated.getBoolean("sellable")))
                    .append("createdAt", new Date())
                    .append("published", false)
                );
                return null;
            });
        }
    }
}
```

Đây là phần minh họa ghi nguồn và outbox, chưa bao gồm xác thực quyền cập nhật, retry nghiệp vụ, idempotency của request, gửi broker hay quản lý vòng đời outbox. Phải cấu hình transaction support, write concern thích hợp, khóa định danh và chỉ mục cho outbox. Trong production, event ID cùng thao tác nghiệp vụ cần ổn định trước các lần thử lại có thể tạo giao dịch mới; tuyệt đối không phát message hoặc gọi hệ thống bên ngoài trong transaction callback có thể được driver gọi lại.

Một **outbox publisher** đọc event chưa phát, gửi đến broker, chỉ đánh dấu hoàn tất sau khi nhận xác nhận phù hợp. Publisher có thể sập sau khi broker đã nhận nhưng trước khi đánh dấu; khi chạy lại, cùng event sẽ được gửi lần nữa. Vì vậy, indexer phải chấp nhận giao hàng lặp.

### 4.2. Hợp đồng event giúp phát hiện và tránh cập nhật cũ

Ví dụ một sự kiện được truyền qua broker:

```json
{
  "eventId": "d8be0f2d-5fe5-4b4d-a660-9a2d10a592c7",
  "aggregateType": "Product",
  "aggregateId": "P42",
  "aggregateVersion": 23,
  "operation": "UPSERT",
  "payload": {
    "name": "Bàn phím cơ",
    "priceVnd": 95000,
    "sellable": false
  },
  "sourceCommittedAt": "2026-11-29T10:00:00Z"
}
```

Một hợp đồng tốt phân biệt:

- `eventId`: nhận diện **một sự kiện** để phát hiện và loại bỏ lặp.
- `aggregateId`: giúp đặt cùng một thực thể vào cùng partition/luồng xử lý khi có thể.
- `aggregateVersion`: số tăng đơn điệu **trong từng thực thể tại nguồn**, là căn cứ xử lý event trễ hoặc đảo thứ tự; không dùng timestamp từ hai máy khác nhau làm thứ tự duy nhất.
- `operation`: `UPSERT` hoặc `DELETE`; thông điệp xóa cần giữ nhận diện và version.
- `payload`: định nghĩa rõ là **toàn bộ snapshot của projection** hay **delta**. Nếu chỉ chứa delta, consumer phải phát hiện thiếu version và replay/bù bằng dữ liệu nguồn.
- `sourceCommittedAt`: dùng tính độ trễ và điều tra, không thay thế quan hệ thứ tự do version xác lập.

**Quy tắc xử lý trong indexer (mã giả):**

```text
handle(event):
    current = projection.get(event.aggregateId)

    if event.eventId đã được xử lý:
        acknowledge(event)
        return

    if current tồn tại và event.aggregateVersion <= current.version:
        acknowledge(event)    # event trùng hoặc cũ
        return

    if event chứa delta và phiên bản nhảy cóc:
        đưa vào luồng bổ sung/replay, chưa áp dụng mù quáng
        return

    projection.atomicCompareAndApply(
        key = event.aggregateId,
        onlyIfVersionLessThan = event.aggregateVersion,
        fullSnapshotOrDelete = event.payload,
        newVersion = event.aggregateVersion
    )
    acknowledge(event)
```

Phép kiểm tra version và cập nhật phải **nguyên tử tại đích**; nếu hai consumer cùng đọc version cũ rồi ghi song song, một phép `if` thuần Java không bảo vệ được dữ liệu. Dùng cơ chế version/conditional update phù hợp với đích hoặc đảm bảo cùng khóa được xử lý tuần tự và vẫn phòng lỗi khi rebalance.

Với delete, cần **tombstone có version** hoặc một cơ chế bảo vệ tương đương để event `UPSERT` cũ không làm sống lại bản ghi đã xóa. Nếu cần tái tạo index từ nguồn mới nhất, full snapshot event giúp indexer áp dụng version mới ngay cả khi đã bỏ lỡ vài event; nhưng các tác dụng phụ phải xử lý đủ và điều kiện nghiệp vụ không được dựa vào những delta đã mất.

### 4.3. Thay outbox bằng CDC khi nào?

CDC đọc luồng thay đổi đã commit tại database và chuyển tới broker/indexer. Với MongoDB, change streams có thể hỗ trợ cập nhật theo luồng nếu môi trường và cấu hình đáp ứng; cần quản lý resume token và khoảng thời gian lưu log sự kiện. Cassandra, Redis hoặc Neo4j có khả năng và cách triển khai CDC/event khác nhau; không mặc định rằng có một API CDC thống nhất hoặc mọi thao tác đều được lưu đủ để phát lại vô hạn.

Chọn outbox nếu cần công khai **ý nghĩa nghiệp vụ của sự kiện** (ví dụ `PRODUCT_UNPUBLISHED`), bắt buộc source write và ý định phát event được commit cùng nhau. Chọn CDC khi muốn giảm phụ thuộc vào việc mọi code path tự phát event và chấp nhận xây dựng hợp đồng diễn giải thay đổi từ log. Trong cả hai trường hợp, cần quy trình xử lý khi log hết retention, schema thay đổi hoặc consumer bị gián đoạn lâu.

## 5. Đọc dữ liệu sao cho đúng yêu cầu nghiệp vụ

Không phải màn hình nào cũng cần độ mới như nhau. Tính năng tìm kiếm cho phép một khoảng trễ có đo lường có thể dùng projection; đặt hàng, thanh toán, kiểm tra quyền và cập nhật số dư thường cần xác nhận bằng nguồn có thẩm quyền.

| Nghiệp vụ | Đọc đề xuất | Lý do |
| --- | --- | --- |
| Tìm sản phẩm theo từ khóa, gợi ý | Search index để lấy ID và thông tin hiển thị có ghi nhận độ trễ | Tối ưu tìm kiếm; không mặc định giá, tồn kho luôn mới |
| Xem giá cuối cùng trước checkout | Đọc và xác thực giá/khuyến mãi ở nguồn giá | Tránh chốt giá từ chỉ mục cũ |
| Giữ hàng, trừ tồn, tạo đơn | Kiểm tra và cập nhật tại nguồn tồn kho bằng cơ chế đồng thời phù hợp | Invariant tồn kho không thể dựa vào projection bất đồng bộ |
| Kiểm tra quyền truy cập | Dựa vào nguồn quyền có thẩm quyền hoặc cơ chế nhất quán được chứng minh | ACL stale có thể lộ dữ liệu sau khi thu hồi quyền |
| Lịch sử đơn hàng phục vụ tra cứu | Cassandra read model có chỉ báo “cập nhật đến…”; fallback nguồn khi cần | Có thể chấp nhận độ trễ nhỏ nhưng phải hiển thị đúng kỳ vọng |
| Gợi ý quan hệ mua hàng | Neo4j projection | Dữ liệu dẫn xuất có thể cập nhật sau |

Đối với **read-your-writes**, API ghi có thể trả `aggregateVersion` vừa commit. Khi người dùng tải lại, API đọc kiểm tra projection đã đạt phiên bản đó chưa; nếu chưa, chọn đọc trực tiếp nguồn hoặc đợi có thời hạn rồi trả trạng thái “đang đồng bộ”. Nếu đích là search, cần kiểm tra tài liệu đã **thực sự khả dụng cho truy vấn**, vì một version được xử lý xong chưa chắc đã hiện trong kết quả tìm kiếm trước refresh.

Ví dụ luồng giao diện:

```text
PATCH /products/P42
=> 200 OK, { "version": 23, "priceVnd": 95000 }

GET /products/P42?minVersion=23
=> nếu projection đã sẵn sàng: trả từ projection
=> nếu chưa: đọc MongoDB, hoặc trả 202/ trạng thái đồng bộ
   theo hợp đồng API đã thống nhất
```

Không tự lấy `202 Accepted` làm tín hiệu “đã cập nhật nguồn” nếu API vẫn đang xử lý bất đồng bộ. Phải mô tả rõ phần nào đã commit, phần nào đang chờ đồng bộ và người dùng được bảo đảm nhìn thấy điều gì.

## 6. Redis cache: đồng bộ bằng invalidate vẫn có cuộc đua

Mẫu `cache-aside` thường gồm đọc cache, cache miss thì đọc database, sau khi ghi database thì xóa key cache. Tuy nhiên, một cuộc đua vẫn có thể xảy ra:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as MongoDB
    participant W as Writer
    participant C as Redis
    R->>C: GET product:P42 (miss)
    R->>DB: Đọc sản phẩm v7
    W->>DB: Ghi sản phẩm v8
    DB-->>W: Commit thành công
    W->>C: DEL product:P42
    C-->>W: Đã xóa
    DB-->>R: Trả v7 đã đọc trước đó
    R->>C: SET product:P42 = v7
    Note over C: Cache lưu v7 sau khi writer đã invalidate
```

TTL giúp giới hạn thời gian một bản cache tồn tại nhưng không đưa ra bảo đảm tuyệt đối về giá trị mới ngay sau khi ghi. Xóa cache hai lần có trì hoãn có thể giảm xác suất cuộc đua nhưng không thay thế được thiết kế nhất quán và đo đạc.

Tùy yêu cầu, cân nhắc:

- Lưu kèm `sourceVersion`, chỉ cập nhật cache nếu phiên bản mới hơn bằng một lệnh so sánh và ghi nguyên tử tại Redis.
- Đặt key theo version hoặc thế hệ (`product:P42:v23`) và thay đổi con trỏ sử dụng có điều kiện; quản lý dọn key cũ.
- Với những thuộc tính quan trọng, luôn xác nhận lại tại nguồn trước khi quyết định giao dịch.
- Cho cache có TTL hữu hạn và fallback khi Redis lỗi; giới hạn tốc độ để tránh *cache stampede* khi nhiều key cùng hết hạn.
- Bảo đảm sự kiện invalidate được gửi đủ và có retry; đồng thời chấp nhận việc chỉ dựa vào invalidate đơn giản sẽ có cửa sổ sai lệch.

Version được so sánh cần xuất phát từ nguồn có thẩm quyền; tăng một counter riêng trên từng instance Java không tạo version đáng tin khi service chạy nhiều replica.

## 7. Dựng lại projection và sửa lệch dữ liệu

**Reindex/rebuild** là năng lực thiết yếu, vì pipeline có thể từng lỗi, mapping thay đổi, hoặc một consumer đã bỏ lỡ sự kiện ngoài thời gian retention. Một quy trình an toàn thường gồm:

1. Ghi nhận snapshot/checkpoint có thể đối chiếu từ nguồn, thiết kế cách bắt các cập nhật phát sinh **trong khi** quét.
2. Dựng projection mới tại một namespace/index/table mới; không xóa projection hiện đang phục vụ ngay từ đầu.
3. Quét nguồn theo batch nhỏ, dùng checkpoint và rate limit; ghi version lên từng bản ghi để tránh backfill đè event mới.
4. Song song áp dụng các sự kiện phát sinh sau checkpoint hoặc thực hiện catch-up có điểm dừng rõ ràng; phát hiện gap và trường hợp xóa.
5. Đối soát số lượng, các tổng hợp nghiệp vụ và mẫu so sánh từng bản ghi; kiểm tra mapping, query, latency và lỗi xử lý.
6. Chỉ chuyển read alias/route sang projection mới khi đã đạt tiêu chí độ đầy đủ và độ mới; giữ phương án quay lui alias và giám sát sau cutover.

Nếu dùng OpenSearch/Elasticsearch, cơ chế alias có thể giúp chuyển index đang phục vụ. Cần bảo đảm alias, thời điểm refresh, checkpoint và thứ tự xử lý event nhất quán với chiến lược cutover. Nếu dùng Redis cache, thay namespace/version và làm ấm có kiểm soát thường phù hợp hơn việc “sửa mọi key”. Nếu dùng Cassandra hoặc Neo4j, cần định nghĩa riêng cách tạo bảng đọc/đồ thị mới và đối soát quan hệ, partition.

**Đối soát định kỳ** không chỉ là so sánh tổng số document:

| Kiểm tra | Điều phát hiện |
| --- | --- |
| Số lượng ID ở nguồn và projection theo trạng thái | Thiếu hoặc thừa bản ghi |
| `sourceVersion` so với `indexedVersion` theo ID | Bản ghi tồn tại nhưng cũ |
| Hash/checksum trên các trường nằm trong hợp đồng projection | Nội dung sai dù version có vẻ đúng |
| Kiểm tra `DELETE`/tombstone và TTL | Bản ghi đáng lẽ biến mất nhưng vẫn còn |
| So sánh tổng giá trị, số lượng theo nhóm nghiệp vụ | Sai lệch tổng hợp, lỗi transform hoặc thiếu partition |
| Mẫu kiểm tra truy vấn tìm kiếm và quan hệ graph | Mapping/search analyzer/relationship sai dù dữ liệu thô có mặt |

Hash cần được chuẩn hóa theo một serialization ổn định (thứ tự trường, kiểu số, timezone, null/missing); đừng so sánh raw JSON khi hai hệ thống dùng cách biểu diễn khác nhau. Một số projection cố ý bỏ trường hoặc biến đổi dữ liệu, nên đối soát theo **hợp đồng dẫn xuất**, không ép hai document phải hoàn toàn giống nhau.

Đối với dữ liệu nhạy cảm, việc lưu index và replay có thể tạo thêm bản sao PII. Cần áp dụng chính sách lưu giữ, phân quyền, xóa và bảo vệ log phù hợp; không in toàn bộ payload nhạy cảm ra log chỉ để điều tra độ trễ.

## 8. Quan sát được độ trễ và lỗi đồng bộ

Nếu hệ thống chấp nhận trễ, hãy đặt **mức trễ tối đa theo yêu cầu nghiệp vụ** (ví dụ, kết quả tìm kiếm thông thường cần cập nhật trong vài giây; thu hồi quyền yêu cầu kiểm tra ngay ở nguồn). Không dùng một con số chung cho mọi thực thể.

Các chỉ số nên có:

| Chỉ số | Ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| `outbox_pending_count` và tuổi event chờ lâu nhất | Nguồn đã commit nhưng chưa chuyển hết sự kiện | Phân biệt tồn đọng hợp lệ với publisher bị kẹt |
| `consumer_lag` theo partition/queue | Event chưa được consumer xử lý | Trung bình toàn hệ thống có thể che một partition bị nghẽn |
| `projection_apply_errors_total` / retry / dead-letter queue | Event bị lỗi chuyển đổi hoặc ghi đích | Có phương án khắc phục và replay DLQ, không chỉ phát cảnh báo |
| `source_version - indexed_version` theo thực thể mẫu | Độ lệch phiên bản | Không trừ version giữa các thực thể không chung chuỗi |
| `oldest_unapplied_event_age` | Thời gian một thay đổi chưa được phản ánh | Phát hiện pipeline đứng yên cả khi traffic thấp |
| `reconciliation_mismatch_count` | Bản ghi đang không khớp theo hợp đồng | Cần phân biệt sai lệch tạm thời với lỗi dai dẳng |
| `search_visibility_latency` (p95/p99) | Thời gian từ commit nguồn đến khi query search nhìn thấy cập nhật | Bao gồm độ trễ refresh, không chỉ thời gian ghi index |

Các mốc có thể khác đồng hồ giữa các hệ thống. Đo độ trễ bằng timestamp có nguồn đáng tin, đồng bộ clock và/hoặc mốc quan sát end-to-end; không thay thế tính đúng của thứ tự bằng so sánh timestamp. Với low traffic, chỉ số lag do “không có message mới” có thể trông bình thường dù pipeline ngừng; cần heartbeat/canary được xử lý tới đích và kiểm tra truy vấn thực tế.

Mục tiêu vận hành ví dụ: ít nhất 99% thay đổi sản phẩm xuất hiện trong truy vấn tìm kiếm trong vòng 10 giây, và mọi event lỗi phải có đường replay. Đây là ví dụ cách viết SLO; ngưỡng thực tế cần dựa trên nhu cầu sản phẩm, tải và khả năng hệ thống.

## 9. Runbook khi phát hiện tìm kiếm hoặc bản sao bị lệch

Giả sử người dùng thấy `P42` còn bán trong search, nhưng MongoDB đã đánh dấu `sellable=false`:

1. **Khoanh vùng:** xác định ID, `sourceVersion`, `indexedVersion`, `eventId`, thời điểm phát sinh, số bản ghi có cùng biểu hiện và ảnh hưởng tới nghiệp vụ.
2. **Giảm rủi ro:** nếu lệch liên quan giá, tồn kho, quyền hoặc xóa dữ liệu, tạm dùng nguồn khi xác nhận giao dịch hoặc lọc kết quả nhạy cảm; nếu cần, tạm ngừng tính năng dựa trên projection.
3. **Kiểm tra pipeline:** đối chiếu bản ghi nguồn với outbox/change stream, broker offset, consumer log, DLQ, thao tác ghi index và thời điểm tài liệu có thể tìm thấy.
4. **Phân loại nguyên nhân:** event chưa phát, message trùng/đảo thứ tự, lỗi mapping, consumer dừng, sự kiện delete bị mất, hay reindex ghi đè dữ liệu mới.
5. **Khắc phục có kiểm soát:** sửa consumer/mapping, replay các event bị thiếu hoặc rebuild từ nguồn; dùng version guard để event cũ không ghi đè trạng thái mới. Không “retry all” tùy tiện khi có side effect.
6. **Xác nhận hội tụ:** kiểm tra các ID bị ảnh hưởng, đối soát số lượng và invariant, đo search visibility thực tế, theo dõi sau khi traffic phục hồi.
7. **Ngăn tái diễn:** cập nhật test lỗi mạng, idempotency, cảnh báo lag, retention, runbook và quy trình reindex.

Trong mỗi bước, xác định rõ data owner và nguồn sự thật. Việc sửa index thủ công trong lúc pipeline vẫn chạy có thể bị các event kế tiếp ghi đè; cần khắc phục nguyên nhân trước hoặc kết hợp sửa và replay có checkpoint.

## 10. Những cách làm sai và phương án tốt hơn

| Cách làm sai | Tác động | Hướng xử lý |
| --- | --- | --- |
| Ghi MongoDB rồi ghi search trong cùng request và coi như giao dịch | Một bên có thể thành công, bên kia lỗi | Outbox/CDC + consumer idempotent + theo dõi lag |
| Chỉ retry HTTP khi indexer lỗi | Event trùng/đảo thứ tự có thể ghi đè dữ liệu mới | Event ID, version tăng tại nguồn và conditional update nguyên tử |
| Dùng timestamp của các máy khác nhau để quyết định bản mới nhất | Clock skew làm đảo cập nhật | Per-aggregate version/sequence hoặc thứ tự được chứng minh |
| Thấy index có ID là coi đã đồng bộ | Nội dung có thể sai phiên bản | So sánh version, checksum logic và khả năng search nhìn thấy |
| Xóa index rồi tạo lại trực tiếp trên môi trường đang đọc | Gây gián đoạn và có nguy cơ mất cập nhật trong lúc quét | Rebuild song song, catch-up, đối soát rồi chuyển alias |
| Xóa cache ngay sau ghi rồi tuyên bố luôn nhất quán | Reader có thể ghi lại cache cũ sau lệnh DEL | Version-aware write, TTL, fallback nguồn cho dữ liệu quan trọng |
| Cho checkout hoặc phân quyền quyết định theo search index | Giá/quyền có thể cũ | Xác nhận bằng nguồn có thẩm quyền khi thực hiện thao tác |
| Bỏ qua delete vì “đến lúc TTL sẽ hết” | Bản ghi đã xóa có thể tồn tại quá lâu hoặc sống lại | Sự kiện xóa và tombstone versioned, kiểm thử xóa/replay |
| Chỉ theo dõi độ dài queue | Không phát hiện dữ liệu đã ghi sai hoặc index không refresh | Đo visibility latency, mismatch và canary end-to-end |

## 11. Bài tập thực hành cho ứng dụng Java truy cập NoSQL

**Bối cảnh:** hệ thống bán hàng dùng MongoDB làm nguồn sản phẩm, OpenSearch làm chỉ mục, Redis làm cache chi tiết và Neo4j làm đồ thị gợi ý. Một dịch vụ Java xử lý cập nhật:

- `v51`: sản phẩm `P42` có giá 120.000 đồng, `sellable=true`.
- `v52`: sản phẩm bị ẩn, `sellable=false`.
- `v53`: giá đổi thành 95.000 đồng; vẫn `sellable=false`.
- Broker giao các sự kiện theo thứ tự `v53, v51, v52, v53`.
- Trong lúc đó, Redis vẫn có bản `v51`, Neo4j chưa xóa quan hệ gợi ý tới `P42`.

Hãy trả lời:

1. Điều gì xảy ra nếu consumer search ghi đè mọi event theo thứ tự nhận? Kết quả sau event cuối cùng có đáng tin nếu chỉ dựa vào “event mới đến cuối” không?
2. Nếu mọi event là full snapshot, viết quy tắc so sánh `aggregateVersion` để chỉ mục giữ `v53`; giải thích vì sao so sánh và ghi phải nguyên tử.
3. Nếu sự kiện chỉ có các trường thay đổi, `v53` đến đầu tiên có thể tạo projection hợp lệ không? Cần xử lý gap hoặc lấy snapshot nguồn thế nào?
4. Người dùng nhấn “Mua ngay” lúc Redis đang giữ `v51`. Dịch vụ đặt hàng nên xác minh thuộc tính nào ở đâu?
5. Nếu event xóa thật đến trước một event upsert cũ, phải lưu thông tin gì để sản phẩm không xuất hiện lại?
6. Đề xuất ít nhất ba chỉ số và một kịch bản diễn tập để chứng minh pipeline phục hồi được sau khi indexer dừng 30 phút.

**Gợi ý đáp án:** với full snapshot, consumer áp dụng `v53` rồi bỏ `v51`, `v52` và bản sao `v53`; Redis và Neo4j phải được làm mới hoặc lọc bằng nguồn khi quyết định hành động quan trọng. Với delta event, nhận `v53` trước không đủ tái tạo đầy đủ bản ghi nếu thiếu nền `v52`; cần đưa vào luồng replay hoặc dựng từ snapshot nguồn. Mọi thao tác đặt hàng phải kiểm tra trạng thái bán và giá theo nguồn có thẩm quyền.

## 12. Ghi nhớ

Một kho tìm kiếm, cache hoặc read model là **hình chiếu của dữ liệu tại một thời điểm**, với hợp đồng sử dụng và độ trễ cần quản lý. Độ nhất quán không tự xuất hiện chỉ vì các hệ thống cùng lưu một ID. Ứng dụng Java cần xác định nguồn dữ liệu cho từng quyết định, ghi thay đổi có khả năng phát lại, bảo vệ thứ tự phiên bản, xử lý idempotency và delete, đo được độ trễ truy vấn thực tế, và có quy trình đối soát/rebuild khi bản sao lệch nguồn.

Với các quyết định không chịu được dữ liệu cũ như thanh toán, tồn kho và phân quyền, hãy xác nhận tại nguồn hoặc sử dụng cơ chế nhất quán được chứng minh cho đúng phạm vi; không biến lời hứa “eventual” thành giả định “luôn luôn đồng bộ”.
