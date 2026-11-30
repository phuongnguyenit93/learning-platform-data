# Thiết kế đơn vị dữ liệu theo thao tác thường đọc hoặc ghi cùng nhau

Trong thiết kế NoSQL, **đơn vị dữ liệu** là phần thông tin mà ứng dụng chủ yếu tìm kiếm, đọc, ghi hoặc bảo vệ tính nhất quán như một khối. Đơn vị này có thể là một document MongoDB, một khóa và giá trị Redis, một partition Cassandra hoặc một nhóm node/relationship được xử lý trong một giao dịch Neo4j. Ranh giới đó cần xuất phát từ **thao tác nghiệp vụ thực tế**, không xuất phát trực tiếp từ danh sách lớp Java hay sơ đồ thực thể.

Bài học thuộc phần **Mô hình truy cập** của `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong hệ thống Java truy cập document, key–value, wide-column và graph, xác định đúng ranh giới dữ liệu giúp giảm số lần đọc/ghi, giữ các bất biến quan trọng, lập chỉ mục đúng hướng và kiểm soát chi phí khi dữ liệu lớn dần.

Sau bài học, người học có thể:

- Lập bảng thao tác đọc/ghi để xác định những trường nào thường được xử lý cùng nhau và những trường nào phải cập nhật nguyên tử.
- Phân biệt đơn vị nghiệp vụ, đơn vị lưu trữ vật lý, đơn vị nhất quán và mô hình đọc được tổng hợp cho từng API.
- Quyết định khi nào nên nhúng dữ liệu, tách bản ghi, lưu bản sao phục vụ đọc hoặc dùng quan hệ đồ thị.
- Áp dụng các quyết định đó vào MongoDB, Redis, Cassandra và Neo4j, có tính đến ràng buộc giao dịch, partition, chỉ mục và lỗi đồng bộ.
- Thiết kế interface Java và kịch bản thử nghiệm để chứng minh lựa chọn của mình.

## 1. Mô hình truy cập bắt đầu từ hành vi nghiệp vụ

Giả sử dịch vụ bán hàng hỗ trợ các API sau:

| Thao tác | Trường thường dùng cùng nhau | Tần suất minh họa | Yêu cầu cần quan tâm |
| --- | --- | --- | --- |
| `GET /orders/{id}` | Mã đơn, khách hàng, mặt hàng, số lượng, tổng tiền, trạng thái | Đọc rất thường xuyên | Trả một đơn trong ít lượt truy cập, dữ liệu đủ nhất quán |
| `POST /orders` | Đầu đơn, dòng hàng, tổng tiền, trạng thái khởi tạo | Ghi khi đặt hàng | Không để đơn thiếu dòng hàng hoặc tổng tiền sai |
| `PATCH /orders/{id}/status` | Trạng thái, phiên bản, thời điểm cập nhật | Ghi nhiều lần/đơn | Ngăn cập nhật đồng thời làm mất trạng thái |
| `GET /customers/{id}/orders` | ID, ngày tạo, trạng thái, tổng tiền của nhiều đơn | Đọc danh sách | Sắp xếp và phân trang theo ngày tạo |
| `GET /orders/{id}/events` | Những sự kiện trạng thái theo thời gian | Ít đọc, tăng liên tục | Không để lịch sử làm đơn hàng phình mãi |
| `GET /carts/{customerId}` | Giỏ hàng đang hoạt động, thời hạn tồn tại | Đọc/ghi ngắn hạn | Truy cập theo khóa, TTL, tranh chấp khi cập nhật |
| Gợi ý sản phẩm liên quan | Quan hệ giữa sản phẩm và khách hàng | Duyệt nhiều cạnh | Độ sâu duyệt và độ phân nhánh |

Các tần suất trên là giả định phục vụ lập luận; dự án thật phải đo bằng log truy vấn, trace, số lần ghi và mục tiêu độ trễ. Một cấu trúc lưu trữ tối ưu cho `GET /orders/{id}` chưa chắc phù hợp với lịch sử sự kiện hay danh sách tất cả đơn hàng của khách.

**Quy tắc đầu tiên:** mô tả đầy đủ *đọc cái gì, ghi cái gì, cùng lúc với cái gì, theo khóa nào, ở mức nhất quán nào* rồi mới chọn ranh giới lưu trữ.

### Bảng khảo sát có thể dùng cho mỗi API

Với mỗi thao tác, nên ghi ít nhất:

1. **Đầu vào định vị:** tenant ID, khóa chính, khoảng thời gian, bộ lọc, sắp xếp và số kết quả dự kiến.
2. **Read set:** những đối tượng/trường được lấy cùng nhau; có cần tải toàn bộ hay chỉ một phần?
3. **Write set:** những đối tượng/trường thay đổi trong cùng lệnh nghiệp vụ.
4. **Bất biến:** điều kiện phải đúng sau khi cập nhật, ví dụ tổng tiền bằng tổng các dòng hàng.
5. **Nhất quán:** có cần đọc thấy kết quả vừa ghi ngay lập tức không; độ trễ đồng bộ tối đa chấp nhận được là bao lâu?
6. **Phân phối:** số dòng hàng/đơn, sự kiện/đơn, đơn/khách và khách hàng có lưu lượng bất thường.
7. **Tải:** tần suất trung bình/đỉnh, P95/P99 độ trễ, tỷ lệ đọc/ghi, số lần thao tác lặp do retry.

Nếu bỏ qua write set và bất biến, một mô hình đọc rất nhanh có thể dẫn đến hàng loạt cập nhật nhiều nơi không an toàn. Ngược lại, nếu chỉ dựa vào giao dịch, một mô hình ghi đẹp có thể khiến API đọc phải kết hợp hàng trăm bản ghi.

## 2. Phân biệt bốn loại ranh giới

Các khái niệm này liên quan nhau nhưng không đồng nhất:

| Ranh giới | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thực thể nghiệp vụ (entity)** | Đối tượng nào có danh tính và vòng đời riêng? | Đơn hàng `O-100`, khách hàng `C-7` |
| **Aggregate / đơn vị bất biến** | Những thay đổi nào phải cùng giữ một tập quy tắc nghiệp vụ? | Đơn và các dòng hàng trong lúc chốt tổng tiền |
| **Đơn vị lưu trữ/truy cập** | Kho dữ liệu có thể lấy hoặc cập nhật phần nào hiệu quả theo khóa? | Document, Redis key, Cassandra partition, node và cạnh |
| **Read model / bản chiếu** | API cần hình ảnh dữ liệu nào để trả lời nhanh? | Danh sách đơn của khách chỉ có ngày, tổng tiền, trạng thái |

Ví dụ, `Customer` và `Order` đều là entity nhưng không nhất thiết nằm chung một aggregate: một khách có thể tạo hàng nghìn đơn; đổi địa chỉ hiển thị của khách không nên buộc ghi lại mọi đơn. Khi cần giữ địa chỉ giao hàng **tại thời điểm đặt đơn**, lưu một bản snapshot địa chỉ bên trong đơn có thể hợp lý. Snapshot đó là dữ liệu lịch sử của đơn, không có nghĩa là phải đồng bộ mọi thay đổi địa chỉ sau này.

Aggregate là **quyết định về nghiệp vụ và tính nhất quán**. MongoDB thuận tiện hiện thực nhiều aggregate bằng một document; Redis có thể hiện thực một giỏ hàng bằng một key; Cassandra có thể tổ chức dữ liệu cùng truy vấn trong một partition; Neo4j cho phép thao tác một nhóm node và relationship trong giao dịch. Tuy nhiên các engine có bảo đảm khác nhau; không được suy ra rằng “nằm chung partition” hoặc “cùng đọc trong một lệnh” thì tương đương giao dịch ACID tổng quát.

### Ranh giới tốt thường có những đặc điểm nào?

- **Đọc cùng nhau:** phần lớn API lấy đủ dữ liệu từ ít đơn vị truy cập; nếu chỉ cần vài trường, có projection hoặc chỉ mục phù hợp.
- **Ghi cùng nhau:** bất biến quan trọng được thực thi trong đơn vị hỗ trợ nguyên tử hoặc trong một giao dịch được thiết kế rõ.
- **Có giới hạn tăng trưởng:** không nhúng lịch sử, comment hoặc danh sách quan hệ có thể tăng vô hạn vào một bản ghi cố định.
- **Có khóa tự nhiên cho truy vấn:** truy cập bằng `orderId`, `customerId + dateBucket` hoặc ID node xuất phát thay vì quét toàn tập.
- **Ít điểm nóng:** tải không tập trung vào một khóa hoặc partition vượt khả năng xử lý.
- **Dễ tiến hóa:** có thể thêm trường/kiểu sự kiện và thay đổi read model mà không phải di chuyển toàn bộ lịch sử.

Hai yêu cầu thường xung đột: *đọc nhiều đối tượng cùng nhau* và *cập nhật chúng độc lập*. Khi đó, thường giữ ranh giới ghi theo bất biến và tạo read model phụ phục vụ truy vấn; việc đồng bộ read model cần có quy trình rõ ràng.

## 3. Thiết kế aggregate: dữ liệu nào đặt cùng một document?

Với ví dụ đơn hàng, một cấu trúc MongoDB khả thi là:

```json
{
  "_id": "O-100",
  "tenantId": "T-1",
  "customerId": "C-7",
  "version": 4,
  "status": "CONFIRMED",
  "currency": "VND",
  "items": [
    {"sku": "BOOK-1", "quantity": 2, "unitPriceVnd": 150000}
  ],
  "totalVnd": 300000,
  "shippingAddressSnapshot": {
    "city": "Hanoi",
    "street": "12 Example Street"
  },
  "createdAt": "2026-11-20T07:00:00Z"
}
```

Trong ví dụ này, `items`, `totalVnd` và `status` thường được đọc cùng nhau; số dòng hàng của một đơn thông thường có giới hạn nghiệp vụ. Vì vậy, một document có thể là ranh giới tốt cho thao tác tạo và hiển thị đơn.

**Không nên nhúng mặc định** tất cả sự kiện trạng thái, tin nhắn hỗ trợ hoặc phản hồi của khách vào một mảng tăng mãi trong document đó. Chúng có vòng đời, số lượng và kiểu truy vấn khác, nên có thể lưu trong collection `order_events`:

```json
{
  "orderId": "O-100",
  "eventId": "E-921",
  "occurredAt": "2026-11-20T07:03:00Z",
  "type": "PAYMENT_CONFIRMED",
  "details": {"provider": "sample"}
}
```

Truy vấn lịch sử dùng chỉ mục thích hợp, ví dụ `{ orderId: 1, occurredAt: -1 }`. Khi phân trang, nên có khóa phụ ổn định như `eventId` nếu nhiều sự kiện trùng thời điểm. Một document có giới hạn kích thước BSON 16 MiB trong MongoDB, nhưng quyết định tách mảng phải dựa cả vào chi phí cập nhật, ghi nóng và độ trễ trước khi chạm giới hạn đó.

### Ghi nguyên tử và cập nhật đồng thời

MongoDB bảo đảm cập nhật **một document** là nguyên tử. Khi hai yêu cầu cùng sửa trạng thái, có thể dùng optimistic locking bằng trường `version`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public class OrderStatusRepository {
    private final MongoCollection<Document> orders;

    public OrderStatusRepository(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public boolean changeStatus(
            String tenantId, String orderId, long expectedVersion, String newStatus) {
        UpdateResult result = orders.updateOne(
            and(eq("_id", orderId),
                eq("tenantId", tenantId),
                eq("version", expectedVersion)),
            combine(set("status", newStatus), inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
```

Với `version` ở kiểu số nhất quán và mỗi lần thay đổi đều kiểm tra phiên bản, chỉ một yêu cầu có phiên bản mong đợi mới thành công. Khi trả `false`, tầng nghiệp vụ cần đọc lại trạng thái và quyết định retry hay báo xung đột. Nếu có quy tắc chuyển trạng thái (ví dụ `PAID` không thể quay về `CREATED`), phải kiểm tra quy tắc đó trước và trong điều kiện ghi phù hợp; chỉ tăng `version` không tự kiểm tra mọi bất biến.

Nếu một nghiệp vụ đồng thời cập nhật **đơn hàng và tồn kho**, đó là bất biến vượt ranh giới một document. Có thể cân nhắc transaction nhiều document khi cùng MongoDB và yêu cầu nguyên tử thực sự cần thiết, hoặc thiết kế quy trình giữ chỗ/đặt hàng với trạng thái trung gian và xử lý bù. Tính nguyên tử của document đơn không lan sang Redis, Cassandra hay dịch vụ khác.

### Read model cho danh sách đơn

`GET /customers/{id}/orders` thường chỉ cần `orderId`, `createdAt`, `status`, `totalVnd`. Có hai hướng:

- **Truy vấn trực tiếp collection `orders`:** dùng chỉ mục theo `tenantId, customerId, createdAt`, áp dụng projection và cursor pagination. Đơn giản khi hiệu năng đáp ứng yêu cầu.
- **Duy trì bảng/collection read model riêng:** lưu mỗi dòng tóm tắt đơn theo customer và ngày để tối ưu tải đọc lớn hoặc giao diện đặc thù. Đây là dữ liệu dẫn xuất cần đồng bộ, khôi phục và đo độ trễ làm mới.

Không cần tạo read model thứ hai trước khi có truy vấn hoặc SLO chứng minh lợi ích của nó.

## 4. Redis: gom theo khóa của một phiên hoặc một giỏ hàng

Trong key–value store, “cùng nhau” thường có nghĩa là các trường được lấy/đổi qua **một key** hoặc một nhóm lệnh nguyên tử được thiết kế cụ thể. Với giỏ hàng:

```text
Key: cart:{C-7}
Type: hash
Fields:
  BOOK-1 -> 2
  PEN-4  -> 5
TTL: 30 phút kể từ lần hoạt động phù hợp với chính sách phiên
```

Khi ứng dụng chủ yếu cần toàn giỏ, một Redis hash thường thuận tiện hơn hàng loạt key cho từng sản phẩm. Lệnh `HGETALL cart:{C-7}` đọc nội dung giỏ; `HINCRBY cart:{C-7} BOOK-1 1` tăng số lượng của một mặt hàng bằng một lệnh nguyên tử. Tuy nhiên, nếu một giỏ có hàng chục nghìn trường, `HGETALL` trả toàn bộ và có thể gây chi phí mạng cao; phải giới hạn số dòng hàng theo nghiệp vụ và phân tích hành vi của key lớn.

TTL áp dụng cho **key** giỏ hàng, không mặc nhiên có TTL riêng cho từng field trong mô hình minh họa. Việc vừa tăng số lượng vừa gia hạn TTL bằng hai lệnh độc lập không bảo đảm nguyên tử của *cả hai thao tác*. Nếu yêu cầu đó quan trọng, dùng một Lua script hoặc cơ chế transaction phù hợp, kèm đánh giá retry và xử lý lỗi. Với Redis Cluster, các thao tác nhiều key cần tuân theo quy tắc hash slot; cú pháp `{C-7}` trong ví dụ tạo hash tag hữu ích khi phải đặt các key liên quan cùng slot.

Redis thích hợp cho dữ liệu truy cập nhanh theo khóa hoặc dữ liệu có vòng đời ngắn, nhưng giỏ hàng có thể bị mất do expiry/eviction hoặc cấu hình durability. Nếu ứng dụng coi giỏ là dữ liệu quan trọng phải phục hồi, cần xác định nguồn dữ liệu chuẩn và chiến lược persistence. Giá sản phẩm và tồn kho phải được kiểm tra lại tại bước checkout; giỏ chỉ lưu mong muốn mua, không quyết định giá cuối cùng hay khả năng bán.

### Khi nào không gom nhiều thứ vào một key?

Không gom tất cả giỏ của một tenant vào `carts:{tenantId}` chỉ để đọc nhanh một tập lớn: key quá nóng, khó đặt TTL riêng từng khách và thao tác cập nhật cạnh tranh. Tốt hơn là có ranh giới theo giỏ của từng khách. Cũng không nên dùng một counter chung nếu tải ghi cao hơn năng lực xử lý trên một key; lúc đó phải cân nhắc phân mảnh hoặc thiết kế cộng gộp.

## 5. Cassandra: đơn vị truy cập là partition thiết kế theo truy vấn

Cassandra tổ chức hàng theo **partition key** và **clustering columns**. Những hàng cần đọc trong cùng một truy vấn thường nên nằm trong số ít partition có kích thước kiểm soát được; đây là quyết định về locality và hiệu năng, không phải cam kết giao dịch ACID chung cho mọi hàng.

Giả sử yêu cầu chính là “liệt kê các đơn của một khách trong tháng, mới nhất trước”. Có thể dựng read table:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd bigint,
    PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Partition key ở đây gồm `tenant_id, customer_id, month_bucket`; từng partition giữ các đơn của một khách trong một tháng. `created_at` là clustering column giúp truy vấn theo thời gian và sắp xếp ngay trong partition; `order_id` làm thành phần phân biệt khi nhiều đơn trùng thời điểm.

Một truy vấn tương ứng:

```sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?;
```

Nếu khách có số đơn cực lớn, partition theo tháng vẫn có thể lớn hoặc nóng; cần đo kích thước partition P95/P99 và có thể giảm bucket theo ngày hoặc bổ sung cách phân tán. Đổi lại, đọc khoảng nhiều ngày/tháng sẽ phải truy vấn nhiều partition và tổng hợp kết quả. Không có bucket tối ưu cho mọi workload.

Dữ liệu đầy đủ của đơn có thể ở bảng `orders_by_id` với khóa theo `tenant_id, order_id`. Việc **ghi lặp** `status` và `total_vnd` vào bảng danh sách theo khách là lựa chọn để tối ưu truy vấn, nhưng buộc ứng dụng có cơ chế cập nhật và đối soát hai bảng. BATCH không biến mọi ghi nhiều partition thành một giao dịch cách ly kiểu cơ sở dữ liệu quan hệ; Cassandra có những giới hạn nhất quán và conditional update riêng cần đánh giá theo phiên bản đang dùng.

### Java phải truy vấn đúng với partition key

Với Java Driver của Cassandra, repository nên biểu diễn rõ partition và khoảng thời gian, thay vì cung cấp một API quét mọi đơn:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.time.Instant;

public final class CustomerOrderFeed {
    private final CqlSession session;
    private final PreparedStatement byCustomerMonth;

    public CustomerOrderFeed(CqlSession session) {
        this.session = session;
        this.byCustomerMonth = session.prepare(
            "SELECT order_id, created_at, status, total_vnd " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id=? AND customer_id=? AND month_bucket=? " +
            "AND created_at>=? AND created_at<?"
        );
    }

    public ResultSet load(
            String tenantId, String customerId, String monthBucket,
            Instant fromInclusive, Instant toExclusive) {
        return session.execute(byCustomerMonth.bind(
            tenantId, customerId, monthBucket, fromInclusive, toExclusive
        ));
    }
}
```

Đoạn mã minh họa cách dùng prepared statement cho một bucket; trong hệ thống thật phải cấu hình `CqlSession`, timeout, retry, paging và ánh xạ dữ liệu. Đừng âm thầm cho phép API yêu cầu cả năm rồi quét một số lượng partition không giới hạn. Phải định nghĩa số bucket tối đa hoặc phân trang ở lớp dịch vụ.

## 6. Neo4j: truy cập một phần đồ thị liên kết

Với graph database, đơn vị đọc thường là một **subgraph**: bắt đầu từ node có thể tìm được nhanh, đi theo quan hệ rồi lấy các thuộc tính cần thiết. Không cần nhúng toàn bộ quan hệ vào một object hay lưu cả mạng lưới như một JSON lớn.

Ví dụ ứng dụng gợi ý sản phẩm dựa vào sở thích của người dùng được theo dõi:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
MATCH (friend)-[:LIKES]->(product:Product)
RETURN product.id AS productId, count(*) AS score
ORDER BY score DESC, productId
LIMIT 20
```

Trước khi chạy ở quy mô lớn, nên có constraint/index định vị `User.id`, kiểm tra bậc của các node và phân tích kế hoạch thực thi. Truy vấn đi hai bước qua graph có thể hiệu quả khi số quan hệ mỗi bước được kiểm soát. Nếu một tài khoản theo dõi hàng triệu người hoặc một sản phẩm có lượng quan hệ quá lớn, truy vấn vẫn có thể phải mở rộng hàng triệu cạnh.

Khi tạo một quan hệ có quy tắc nghiệp vụ đi kèm, dùng giao dịch Neo4j để cập nhật các node/relationship cần thiết. Neo4j hỗ trợ transaction trong database; tuy nhiên giao dịch đó không đồng thời cập nhật MongoDB hoặc Redis. Để ngăn tạo node trùng khi nhiều yêu cầu song song, cần khóa duy nhất đúng với định danh và thao tác `MERGE` thích hợp; nếu yêu cầu **không trùng cạnh** trong cạnh tranh cao, phải thiết kế thêm điều kiện/ràng buộc phù hợp thay vì chỉ tin rằng mọi `MERGE` đều giải quyết được tranh chấp.

Graph phát huy lợi thế khi thao tác chính là duyệt quan hệ nhiều bước. Với API `GET /orders/{id}` chỉ lấy một bản ghi theo ID, cấu trúc document đơn giản có thể phù hợp hơn.

## 7. Cùng đọc và cùng ghi là hai lực kéo khác nhau

Hãy xét ba nhu cầu cùng xuất hiện:

1. Checkout cần chốt `Order` và các `OrderLine` như một aggregate nhất quán.
2. Màn hình tài khoản cần đọc nhanh danh sách đơn, không cần chi tiết từng dòng hàng.
3. Bộ phận chăm sóc khách hàng cần xem lịch sử thay đổi trạng thái, có thể có rất nhiều sự kiện.

Không nên vì ba màn hình này mà nhét toàn bộ khách hàng, mọi đơn, mọi sự kiện vào một document hay một key. Thiết kế có thể tách như sau:

```text
                         +-----------------------+
POST /orders ----------> | Đơn hàng nguồn        |
                         | Order + items         |
                         +-----------+-----------+
                                     |
                         Sự kiện có định danh/version
                                     |
                       +-------------+--------------+
                       |                            |
                       v                            v
             +------------------+         +-------------------+
GET /customers/{id}/orders     |         | Lịch sử sự kiện    |
             | Read model đơn   |         | Theo orderId/time  |
             +------------------+         +-------------------+
```

Trong sơ đồ, mỗi nhánh là **một quyết định truy cập**: write model giữ bất biến; read model có thể phản ánh kết quả chậm một khoảng thời gian chấp nhận được; event history hỗ trợ truy vấn nối tiếp. Đây chỉ là kiến trúc ví dụ, không buộc phải dùng ba hệ quản trị khác nhau. Read model và lịch sử có thể ở chung một database với đơn nếu đáp ứng yêu cầu.

### Khi phải nhân bản dữ liệu, phải mô tả cách đồng bộ

Một lệnh nghiệp vụ có thể ghi đơn thành công nhưng thất bại khi cập nhật read model. Để tránh mất sự kiện cập nhật:

- Ghi đơn và thông điệp **outbox** trong cùng giao dịch của kho nguồn khi hệ thống hỗ trợ, sau đó gửi thông điệp đến bộ xử lý read model; hoặc dùng CDC với bảo đảm tương ứng.
- Gắn `eventId`, `aggregateId` và `version`; consumer xử lý trùng lặp theo idempotency và từ chối ghi lùi phiên bản.
- Cho phép replay từ nguồn sự kiện, có công cụ đối soát trạng thái nguồn với bản chiếu và đo độ trễ cập nhật.
- Công khai hành vi nhất quán với API: có thể trả trạng thái ghi vừa thành công từ nguồn dữ liệu hoặc cho client biết bản danh sách chưa bắt kịp.

Nếu thao tác bắt buộc thấy dữ liệu hoàn toàn đồng bộ ở nhiều thực thể, hãy đánh giá transaction trong **một** hệ thống trước khi chia thành nhiều kho; “eventual consistency” không giải quyết yêu cầu nguyên tử tức thời.

### Lưu ý khi ứng dụng Java gọi nhiều kho

Mẫu interface minh họa sự phân tách giữa write model và read model:

```java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public interface OrderStore {
    Optional<OrderSnapshot> get(String tenantId, String orderId);
    boolean changeStatus(
        String tenantId, String orderId, long expectedVersion, String nextStatus);
}

public interface CustomerOrderQueries {
    List<OrderSummary> recentOrders(
        String tenantId, String customerId, Instant before, int limit);
}

record OrderSnapshot(String id, long version, String status, long totalVnd) {}
record OrderSummary(String id, Instant createdAt, String status, long totalVnd) {}
```

Tầng ứng dụng có thể dùng MongoDB Java Driver để hiện thực `OrderStore`, Cassandra Driver để hiện thực một read table, Redis client cho cache hoặc Neo4j Java Driver cho truy vấn graph. Các interface trên là ví dụ về **ý định truy cập**; không ngụ ý phải triển khai đủ bốn công nghệ. Lựa chọn driver dựa trên engine được chọn, yêu cầu đồng bộ/bất đồng bộ, pool kết nối, timeout và nhu cầu truy vấn.

Với thao tác ghi, chỉ retry tự động khi hiểu rõ idempotency và tác động của lỗi mất kết nối. Timeout **không chứng minh** giao dịch đã thất bại: phía server có thể đã ghi thành công. Dùng định danh yêu cầu, kiểm tra phiên bản và đọc lại trạng thái trước khi phát lại một lệnh có tác dụng phụ.

## 8. Những lựa chọn thường gây vấn đề

| Lựa chọn dễ mắc | Vấn đề ở quy mô lớn | Cách đánh giá/sửa |
| --- | --- | --- |
| Nhúng tất cả comment vào document ticket | Bản ghi lớn dần, cập nhật chồng chéo, đọc một ticket phải tải lịch sử lớn | Giữ thông tin hiện tại trong ticket; comment/event phân trang riêng |
| Một key Redis lưu tất cả giỏ của tenant | Hot key, không TTL riêng cho từng giỏ, thao tác một khách ảnh hưởng tất cả | Ranh giới key theo `customerId` và giới hạn giỏ |
| Partition Cassandra theo `tenantId` cho toàn bộ sự kiện | Tenant lớn tạo partition khổng lồ và đỉnh tải tập trung | Thêm thực thể và bucket thời gian theo truy vấn |
| Một bảng Cassandra dùng cho mọi kiểu tra cứu | Truy vấn thiếu partition key, phụ thuộc scan/filter tốn kém | Thiết kế bảng theo các truy vấn chính, dùng read model khi cần |
| Dùng graph cho dữ liệu chỉ đọc theo ID | Không khai thác truy vấn quan hệ, tăng vận hành | Chọn document/key–value nếu phù hợp workload |
| Sao chép trạng thái vào nhiều kho nhưng bỏ qua retry | Các màn hình hiển thị mâu thuẫn, sự kiện bị xử lý lặp/đảo thứ tự | Outbox/CDC, định danh và version, reconciliation |
| Truy cập tất cả bản ghi để lọc trong Java | Độ trễ, băng thông và áp lực bộ nhớ tăng theo tổng dữ liệu | Đưa điều kiện lọc và phân trang vào khóa/index/truy vấn |

Không có phương án nào loại bỏ mọi chi phí. Nhúng dữ liệu giúp lấy trọn một đơn vị nhanh hơn nhưng có thể tăng kích thước và write contention. Tách dữ liệu giảm kích thước mỗi phần nhưng làm tăng số lần gọi hoặc yêu cầu join ở ứng dụng. Nhân bản phục vụ đọc tối ưu truy vấn nhưng cần đồng bộ, replay và quan sát độ trễ.

## 9. Cách kiểm chứng ranh giới đã chọn

Một đề xuất thiết kế cần được kiểm tra bằng dữ liệu và truy vấn đại diện:

1. **Lập access matrix:** lấy các API quan trọng nhất và thống kê khóa truy cập, read set, write set, consistency, fan-out và SLA/SLO.
2. **Xây dữ liệu thử có đuôi phân phối:** đơn hàng thường, đơn nhiều mặt hàng, khách có nhiều đơn, ticket có hàng chục nghìn comment, key nóng, node nhiều cạnh.
3. **Triển khai một đường đọc/ghi đầy đủ:** dùng driver Java thật, kèm chỉ mục, partition key, transaction/conditional update và serialization thực tế.
4. **Đo khi tải đồng thời:** số lượt round-trip, số byte/truy vấn, P95/P99 latency, thông lượng, số lỗi, số thao tác tranh chấp và lượng dữ liệu đọc thừa.
5. **Thử lỗi có chủ đích:** timeout sau ghi, consumer nhận trùng sự kiện, read model chậm, mất node, lệnh đến sai thứ tự. Ghi kết quả và hành vi phục hồi.
6. **Kiểm tra tăng trưởng:** đo kích thước document, Redis key, Cassandra partition, graph fan-out qua các mốc 6–12 tháng và kịch bản tăng lưu lượng.
7. **Ghi nhận quyết định:** mô tả ranh giới, lý do chọn, thao tác được tối ưu, các truy vấn phải trả giá, các bất biến và phương án mở rộng.

Một số chỉ báo hữu ích:

- Một `GET /orders/{id}` thông thường cần bao nhiêu query và bao nhiêu byte từ database?
- Một lệnh cập nhật trạng thái đơn có thể gây mâu thuẫn khi hai request chạy đồng thời không?
- Danh sách đơn của khách được phân trang bằng index/bucket hay đang quét toàn bộ?
- Mảng/partition/key lớn nhất đã gấp bao nhiêu lần P50 và còn tăng theo tuổi dữ liệu không?
- Khi read model chậm 30 giây, giao diện và quy trình nghiệp vụ có hành vi đã định nghĩa không?

Không tự đặt ngưỡng “bao nhiêu KB là tốt” áp dụng cho mọi hệ. Giới hạn sản phẩm là ràng buộc cứng; giới hạn vận hành phải xuất phát từ benchmark, SLO và chi phí thực tế.

## 10. Bài tập tình huống

Một hệ thống hỗ trợ khách hàng viết bằng Java có:

- `GET /tickets/{id}`: đọc tiêu đề, người phụ trách, trạng thái, mức ưu tiên và 10 comment gần nhất.
- `POST /tickets/{id}/comments`: thêm comment; có ticket phát sinh 100.000 comment.
- `PATCH /tickets/{id}/assign`: đổi người phụ trách, không được để hai cập nhật đồng thời vô tình ghi đè nhau.
- `GET /agents/{id}/tickets`: danh sách ticket đang được giao cho nhân viên, lọc theo trạng thái và sắp xếp theo thời điểm cập nhật.

**Yêu cầu:** đề xuất ranh giới dữ liệu cho ticket, comment và danh sách của agent; chỉ ra bất biến nào cần nguyên tử; cân nhắc hai hướng lưu MongoDB hoặc Cassandra cho từng truy vấn; nêu cách ứng dụng xử lý lỗi khi cập nhật bản danh sách.

**Một lời giải tham khảo:**

1. Giữ `ticket` như aggregate hiện tại (ID, tiêu đề, trạng thái, assignee, `version`, `updatedAt`). Không nhúng toàn bộ 100.000 comment vào một document. Lưu comment thành bản ghi riêng, truy vấn theo `ticketId + createdAt + commentId`, đọc trang 10 comment mới nhất. Nếu `POST comment` bắt buộc đồng thời tăng bộ đếm comment, phải xác định bộ đếm có cần tức thời/chính xác tuyệt đối hay có thể cập nhật dẫn xuất.
2. Dùng cập nhật có điều kiện theo `version` cho việc đổi assignee để tránh lost update. Ranh giới nghiệp vụ cần giữ bất biến “ticket có một người phụ trách hiện hành”; bản danh sách của agent là view phụ, có thể cập nhật chậm nếu hệ thống chấp nhận.
3. Với MongoDB, dùng collection `tickets` và `ticket_comments`, chỉ mục trên comment `ticketId, createdAt`, và chỉ mục danh sách ticket theo assignee/trạng thái/thời điểm. Với Cassandra, thiết kế bảng comment theo `ticketId` + bucket thời gian, bảng tóm tắt theo `agentId` + bucket/thuộc tính truy vấn; kiểm tra partition nóng và nhu cầu cập nhật trạng thái/assignee (vì wide-column tối ưu cho nhiều kiểu ghi/đọc khác với update phụ thuộc điều kiện).
4. Nếu duy trì `tickets_by_agent` riêng, phát sự kiện đổi assignee/version từ nguồn đáng tin cậy; consumer idempotent xóa/đánh dấu mục cũ và thêm mục mới, với cách khôi phục khi một bước lỗi. Đo độ trễ đồng bộ và có quy trình đối soát. Không để read model quyết định quyền sở hữu ticket khi nó chưa bắt kịp nguồn.

**Điểm cốt lõi:** đặt cùng nhau những trường thường phải đọc hoặc thay đổi như một đơn vị **khi kích thước và tải còn được kiểm soát**. Với dữ liệu tăng không giới hạn, truy vấn khác hướng hoặc yêu cầu nhất quán khác nhau, chia thành đơn vị phù hợp và thiết kế rõ cách phối hợp giữa chúng.

