# Bộ lọc phía máy chủ, bộ lọc phía ứng dụng và chi phí dữ liệu truyền về

## 1. Vì sao vị trí đặt bộ lọc quyết định cả hiệu năng lẫn tính đúng đắn?

Giả sử ứng dụng Java có màn hình **“20 đơn đã thanh toán gần nhất của khách hàng”**. Một cách viết là lấy 1.000 đơn gần nhất từ MongoDB rồi lọc <code>status = PAID</code> bằng Java Stream. Cách khác là gửi điều kiện <code>customerId</code>, <code>status</code> và sắp xếp xuống MongoDB rồi chỉ nhận tối đa 20 bản ghi.

Hai cách có thể cùng tạo ra một danh sách đơn đã thanh toán trong một bộ dữ liệu nhỏ, nhưng không tương đương về chi phí hoặc kết quả khi dữ liệu lớn. Nếu lấy đúng 20 đơn trước rồi mới lọc, ứng dụng thậm chí có thể trả thiếu kết quả dù database còn nhiều đơn phù hợp.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập NoSQL theo bốn mô hình: document với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. Chủ đề thuộc chương **Truy vấn và chỉ mục** tập trung vào câu hỏi:

> Nên áp dụng điều kiện lọc ở datastore hay sau khi dữ liệu đã đến ứng dụng, và tổng chi phí của mỗi lựa chọn là gì?

Bài học giúp người học:

1. Phân biệt **server-side filtering**, **application-side filtering**, **projection**, **pagination** và **index lookup**.
2. Tính gần đúng số bản ghi, byte truyền, thời gian giải mã và chi phí bộ nhớ.
3. Hiểu rằng **lọc ở máy chủ không nhất thiết có index**, và **truyền ít dữ liệu không nhất thiết đọc ít dữ liệu từ đĩa**.
4. Thiết kế truy vấn tương ứng MongoDB, Redis, Cassandra, Neo4j thay vì áp một API <code>findAll()</code> cho mọi datastore.
5. Dùng Java driver để chỉ tải dữ liệu cần thiết và xử lý điều kiện không thể đẩy xuống database một cách an toàn.
6. Đo, kiểm thử độ đúng, giới hạn tải và nhận biết các tối ưu làm đổi nghĩa truy vấn.

## 2. Dữ liệu đi qua những giai đoạn nào?

Một yêu cầu đọc gồm nhiều bước logic:

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Java service]
    B --> C[Driver / query]
    C --> D[(NoSQL datastore)]
    D --> E[Chọn đường truy cập / index]
    E --> F[Lọc tại server]
    F --> G[Projection và limit]
    G --> H[Network và driver decode]
    H --> I[Lọc thêm trong Java nếu cần]
    I --> J[Response]
~~~

Thứ tự trong sơ đồ là **mô hình khái niệm**. Trình tối ưu hóa của MongoDB hoặc Neo4j có thể sắp xếp lại một số thao tác khi bảo toàn ngữ nghĩa; Redis và Cassandra có cơ chế truy cập khác biệt. Nhiều datastore có thể kết hợp bước lọc, index và projection; không thể giả định mọi database đều thực hiện chính xác từng hộp như trên.

| Khái niệm | Công việc thực hiện | Ví dụ |
|---|---|---|
| **Server-side filter / predicate pushdown** | Loại những bản ghi không thỏa điều kiện trước khi trả về client | MongoDB <code>find(eq("status", "PAID"))</code>; Cypher <code>WHERE</code> |
| **Application-side filter** | Đọc bản ghi từ datastore, rồi dùng mã Java để giữ/bỏ | <code>stream().filter(...)</code> |
| **Projection** | Chỉ trả các trường/thuộc tính cần dùng | <code>orderId</code>, <code>totalCents</code>, <code>createdAt</code> thay vì cả document |
| **Index lookup** | Thu hẹp phần dữ liệu phải truy cập dựa trên cấu trúc chỉ mục | Index ghép cho khách, trạng thái, thời gian |
| **Sort + limit** | Chọn một tập bản ghi theo thứ tự được xác định | 20 đơn PAID mới nhất |
| **Pagination** | Đọc theo trang có giới hạn, giảm bộ nhớ và độ trễ mỗi lượt | Cursor hoặc paging state |
| **Client-side aggregation** | Tính toán sau khi tải dữ liệu | Tổng số tiền từ danh sách đơn trong Java |
| **Server-side aggregation** | Tính toán tại datastore khi được hỗ trợ và hiệu quả | MongoDB <code>$group</code>, Cypher <code>count()</code> |

Đặt bộ lọc trên server thường giảm byte trên mạng và lượng đối tượng Java cần tạo. Tuy nhiên, nếu database vẫn phải quét toàn bộ tập dữ liệu, phần tải đã được chuyển sang server chứ chưa được loại bỏ. Muốn đánh giá đúng cần xem **đường truy cập**, **số bản ghi được xét**, **số bản ghi trả về** và **dữ liệu truyền**.

## 3. Đặt con số vào chi phí dữ liệu truyền về

### 3.1. Mô hình chi phí đơn giản

Gọi:

- <code>N</code>: số bản ghi ứng dụng có thể phải đọc nếu chưa lọc.
- <code>s</code>: tỷ lệ bản ghi đáp ứng điều kiện, gọi là **selectivity** theo nghĩa tỷ lệ giữ lại, từ 0 đến 1.
- <code>S_full</code>: kích thước trung bình một bản ghi đầy đủ sau khi mã hóa trên đường truyền.
- <code>S_selected</code>: kích thước trung bình bản ghi đã projection.
- <code>L</code>: giới hạn kết quả cần trả về, nếu có.

Ước tính thô khi tải tất cả rồi lọc:

\[
B_{\text{app}} \approx N \times S_{\text{full}}
\]

Nếu server áp dụng filter và projection nhưng chưa limit:

\[
B_{\text{server}} \approx N \times s \times S_{\text{selected}}
\]

Nếu server có thể áp dụng limit đúng ngữ nghĩa, số kết quả có thể giảm tiếp xuống tối đa <code>L</code>. Các biểu thức trên **không** bao gồm header/protocol, compression, metadata, nhiều batch, cursor, retry hay dữ liệu trung gian của graph. Chúng là công cụ ước lượng ban đầu.

### 3.2. Ví dụ định lượng

Giả sử có 400.000 đơn ứng viên, mỗi document đầy đủ trung bình 800 byte. Chỉ 2% đã thanh toán. Nếu cần tải ba trường với kích thước trung bình 160 byte cho mỗi đơn phù hợp:

| Phương án | Số bản ghi gửi về | Byte payload ước tính |
|---|---:|---:|
| Tải toàn bộ rồi lọc Java | 400.000 | 320.000.000 B, xấp xỉ 305 MiB |
| Lọc tại server, trả mọi kết quả phù hợp | 8.000 | 1.280.000 B, xấp xỉ 1,22 MiB |
| Lọc + sắp xếp + limit đúng 20 kết quả | Tối đa 20 | Khoảng 3.200 B, chưa tính overhead |

So với phương án thứ nhất, phương án thứ hai giảm payload khoảng **250 lần** trong giả định này. Phương án thứ ba giảm nhiều hơn nếu 20 dòng đủ đáp ứng use case.

**Nhưng:** server có thể vẫn phải xem xét 400.000 document nếu thiếu index. Khi có index và query plan phù hợp, số bản ghi cần đọc có thể giảm rất đáng kể. Vì vậy cần phân tích **hai trục chi phí độc lập**: server scan và network transfer.

### 3.3. Latency không chỉ do byte mạng

Một ước lượng thực dụng:

~~~text
Thời gian tổng ≈ chờ connection / queue
               + thời gian server tìm và xử lý dữ liệu
               + thời gian truyền payload
               + thời gian driver deserialize / cấp phát object
               + thời gian Java filter / map / aggregate
               + thời gian serialize HTTP response
~~~

Nếu chạy trong cùng mạng tốc độ cao, giảm payload không luôn đem lại tỉ lệ giảm latency tương ứng. Nhưng việc truyền nhiều dữ liệu còn gây áp lực heap, garbage collection, pool, băng thông và tài nguyên khác khi số request đồng thời tăng.

## 4. Điều kiện lọc, sắp xếp và limit phải giữ nguyên nghĩa

### 4.1. Lỗi kinh điển: limit trước, filter sau

Yêu cầu: lấy 20 đơn PAID mới nhất.

~~~text
Sai:
  database: lấy 20 đơn mới nhất bất kể trạng thái
  Java:     bỏ đơn không PAID
  Kết quả:  có thể chỉ còn 3 đơn dù còn hàng nghìn đơn PAID cũ hơn

Đúng:
  database: chỉ chọn đơn PAID
  database: sắp theo createdAt DESC, orderId DESC
  database: lấy tối đa 20
  Java:     map sang DTO
~~~

Mệnh đề “lọc rồi limit” và “limit rồi lọc” **không giao hoán**. Khi filter phải thực hiện ở application, không thể chỉ tăng limit tùy tiện rồi khẳng định luôn trả đúng 20 kết quả: số bản ghi cần đọc phụ thuộc phân phối dữ liệu và điều kiện.

### 4.2. Sort trước khi limit, và thứ tự phải ổn định

Nếu hai đơn có cùng <code>createdAt</code>, sắp xếp chỉ theo thời gian có thể trả thứ tự khác giữa các lần đọc. Bổ sung khóa phụ duy nhất:

~~~text
ORDER BY createdAt DESC, orderId DESC
LIMIT 20
~~~

Nếu datastore không hỗ trợ truy vấn đúng tổ hợp filter và sort, phải thiết kế index hoặc read model tương ứng. Khi dữ liệu thay đổi liên tục, offset pagination có thể lặp/bỏ sót; keyset pagination hoặc paging state là lựa chọn cần đánh giá. Không tự giả định cursor là snapshot nhất quán qua nhiều trang.

### 4.3. Projection sau khi đã biết cần trường nào

Nếu màn hình chỉ hiển thị ID, ngày tạo, trạng thái và tổng tiền, việc kéo danh sách item, địa chỉ giao hàng, ghi chú nội bộ hoặc binary lớn thường không cần thiết. Projection giảm payload và chi phí mapping. Nhưng nếu ứng dụng sau đó lại gọi database cho từng đơn để lấy một field bị loại, có thể sinh lỗi **N+1 queries** và làm tổng chi phí tăng. Thiết kế projection theo toàn bộ nhu cầu của use case.

## 5. MongoDB: filter + projection + index

### 5.1. Ví dụ dữ liệu và truy vấn

Giả sử collection <code>orders</code> chứa:

~~~javascript
{
  _id: "ord-901",
  customerId: "cust-01",
  status: "PAID",
  createdAt: ISODate("2026-11-29T03:15:30Z"),
  totalCents: NumberLong(259000),
  items: [ /* nhiều mục hàng */ ],
  shippingAddress: { /* thông tin địa chỉ */ }
}
~~~

Yêu cầu lấy 20 đơn PAID từ một thời điểm, mới nhất trước. MongoDB Java Sync Driver có thể gửi đầy đủ filter, sort, limit và projection cho server:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

final class MongoPaidOrderReader {
    private final MongoCollection<Document> orders;

    MongoPaidOrderReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> recentPaid(
            String customerId, Instant fromInclusive) {

        return orders.find(Filters.and(
                    Filters.eq("customerId", customerId),
                    Filters.eq("status", "PAID"),
                    Filters.gte("createdAt", Date.from(fromInclusive))))
                .projection(Projections.include(
                    "_id", "totalCents", "createdAt"))
                .sort(Sorts.orderBy(
                    Sorts.descending("createdAt"),
                    Sorts.descending("_id")))
                .limit(20)
                .into(new ArrayList<>());
    }
}
~~~

Đoạn trên trả <code>Document</code> ở ranh giới adapter để minh họa. Trong hệ thống thật, mapping sang DTO/record nghiệp vụ ngay tại adapter, tránh để service phụ thuộc kiểu driver.

Tương đương về ý định ở MongoDB shell:

~~~javascript
db.orders.find(
  {
    customerId: "cust-01",
    status: "PAID",
    createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
  },
  { _id: 1, totalCents: 1, createdAt: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Không nên làm cách này nếu không có lý do:

~~~java
// MINH HỌA ANTI-PATTERN: đã tải nhiều tài liệu về JVM.
List<Document> loaded = orders.find().into(new ArrayList<>());

List<Document> recent = loaded.stream()
        .filter(o -> customerId.equals(o.getString("customerId")))
        .filter(o -> "PAID".equals(o.getString("status")))
        .limit(20)
        .toList();
~~~

Ngoài chi phí, ví dụ anti-pattern còn **không đảm bảo sắp xếp mới nhất**. Tăng batch size hoặc stream từng document làm giảm nhu cầu giữ toàn bộ danh sách trong heap, nhưng không loại bỏ chi phí truyền document không phù hợp.

### 5.2. Index phải khớp bộ lọc và thứ tự

Với query trên, có thể xem xét chỉ mục ghép:

~~~javascript
db.orders.createIndex(
  { customerId: 1, status: 1, createdAt: -1, _id: -1 }
);
~~~

Hai trường equality đứng trước các trường dùng sắp xếp/range là một hướng thiết kế thường hợp lý, nhưng quyết định thực tế cần kiểm tra workload và execution plan. Khi kết hợp range filter và sort, khả năng tận dụng index tùy truy vấn, cấu trúc chỉ mục và optimizer.

Truy vấn trả <code>totalCents</code> nhưng field này chưa có trong index trên, nên không mặc nhiên là **covered query**. Để xác định có cần FETCH document, xem kế hoạch thực thi. Không thêm mọi field vào index một cách máy móc vì index tiêu tốn bộ nhớ/đĩa và làm tăng chi phí ghi.

### 5.3. Filter pushdown không đồng nghĩa index lookup

Ngay cả khi <code>find({status: "PAID"})</code> chạy tại server, nếu thiếu đường truy cập phù hợp, MongoDB có thể phải thực hiện collection scan. Network đã giảm vì không trả các document bị loại, nhưng thời gian server và I/O vẫn có thể lớn.

Đọc <code>explain("executionStats")</code> để tìm:

- <code>winningPlan</code>, các bước <code>IXSCAN</code>, <code>COLLSCAN</code>, <code>FETCH</code>, <code>SORT</code> nếu có.
- <code>totalKeysExamined</code>: số mục index đã xét.
- <code>totalDocsExamined</code>: số document đã xét.
- <code>nReturned</code>: số kết quả sau truy vấn.

Không dùng tỷ lệ <code>nReturned / totalDocsExamined</code> làm số đo duy nhất về hiệu suất; phải xem cả sort, thời gian, bytes và điều kiện thực thi.

### 5.4. Aggregation tại server

Nếu API chỉ cần tổng tiền của các đơn PAID, trả về tất cả đơn rồi <code>sum()</code> trong Java là một lựa chọn tốn mạng. Có thể dùng aggregation:

~~~javascript
db.orders.aggregate([
  {
    $match: {
      customerId: "cust-01",
      status: "PAID"
    }
  },
  {
    $group: {
      _id: null,
      totalPaidCents: { $sum: "$totalCents" },
      orderCount: { $sum: 1 }
    }
  }
]);
~~~

Pipeline có điều kiện <code>$match</code> đủ sớm thường giúp giảm dữ liệu cần xử lý và có thể tận dụng index, tùy optimizer. Nếu phép tính cần dữ liệu từ hệ thống bên ngoài hoặc quy tắc phức tạp không có trong MongoDB, một phần xử lý ứng dụng vẫn cần thiết.

**Cần đo:** server có thể chỉ trả một bản ghi tổng hợp nhưng phải đọc nhiều đơn để tính tổng. Network nhỏ không đồng nghĩa phép truy vấn rẻ hay phù hợp cho mọi request tần suất cao. Có thể cần summary/read model được cập nhật trước.

## 6. Redis: truy cập theo khóa, tập hợp và chỉ mục do ứng dụng duy trì

### 6.1. Redis không mặc định là công cụ truy vấn document tùy ý

Redis cốt lõi tổ chức truy cập theo key và các cấu trúc như string, hash, set, sorted set. Không có bộ lọc SQL tổng quát tự động tìm các khóa có value <code>status = PAID</code> trên toàn keyspace.

Một anti-pattern là:

~~~text
SCAN các key order:*
  -> GET/HGETALL từng key
  -> Java parse JSON
  -> Java lọc customerId và status
  -> Java sort, lấy 20
~~~

<code>SCAN</code> thích hợp cho một số tác vụ duyệt keyspace/bảo trì có kiểm soát; nó không bảo đảm snapshot ổn định khi keyspace thay đổi và có thể trả trùng phần tử. Trong endpoint nóng, số lượng lệnh và bytes có thể tăng theo tổng keyspace. Tuyệt đối tránh dùng <code>KEYS *</code> hoặc tìm mọi khóa để xây một truy vấn phân trang trực tiếp trên hệ thống lớn.

### 6.2. Thiết kế đường truy cập từ đầu

Nếu cần truy vấn “20 đơn PAID mới nhất của khách”, có thể duy trì một sorted set:

~~~text
order:ord-901                  -> JSON/Hash của đơn
order:ord-902                  -> JSON/Hash của đơn

paid-orders-by-customer:cust-01
  score: epochMillis(createdAt)
  member: ord-901
  ...
~~~

Truy vấn lấy danh sách ID bằng **một phép truy cập có thứ tự** rồi lấy các giá trị tương ứng. Ví dụ Lettuce:

~~~java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

final class RedisPaidOrderIndex {
    private final RedisCommands<String, String> redis;

    RedisPaidOrderIndex(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    List<String> latestPaidIds(String customerId, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit out of range");
        }

        String indexKey =
                "paid-orders-by-customer:" + customerId;

        return redis.zrevrange(indexKey, 0, limit - 1);
    }
}
~~~

Ví dụ giả định index chỉ chứa các đơn PAID. Khi đơn đổi từ CREATED sang PAID, quy trình ghi phải cập nhật membership và score của sorted set; khi đơn không còn đủ điều kiện, phải xóa hoặc cập nhật. Việc đặt TTL riêng cho bản ghi và index có thể để lại **ID mồ côi**, cần chiến lược làm sạch hoặc đọc nguồn chính khi không có value.

Đọc nhiều value một lượt có thể cân nhắc <code>MGET</code> nếu biểu diễn lưu trữ phù hợp, hoặc pipelining có kiểm soát. Không chuyển một truy vấn N phần tử thành N chuyến khứ hồi tuần tự không cần thiết.

### 6.3. Chi phí đổi từ đọc sang ghi

Bộ lọc dựa trên sorted set giúp truy vấn đọc nhanh và trả ít byte, nhưng tăng:

- Chi phí cập nhật index khi ghi đơn.
- Bộ nhớ chứa index và đồng bộ TTL.
- Nhu cầu xử lý đồng thời khi đơn thay đổi trạng thái.
- Quy trình đối soát nếu nguồn chính nằm ở MongoDB/Cassandra.

Redis script hoặc transaction có thể giúp nguyên tử ở phạm vi lệnh/instance thích hợp, nhưng không tự tạo giao dịch nguyên tử xuyên Redis và một datastore khác. Nếu Redis chỉ là cache/read projection, phải ghi rõ mức stale chấp nhận được và khả năng rebuild.

Nếu có Redis Stack với chức năng tìm kiếm được triển khai và cấu hình, có thể đánh giá indexing/query chuyên biệt. Không mặc định mọi Redis server đều có chức năng đó.

### 6.4. Lọc Java khi nào hợp lý?

Nếu chỉ cần đọc vài key đã biết rồi quyết định có hiển thị một trường theo quyền người dùng, ứng dụng có thể lọc thêm sau khi GET. Điều kiện tiên quyết là dữ liệu được truy cập trong phạm vi nhỏ, được phép đưa về ứng dụng và kết quả không bị sai do limit trước filter.

Khi bộ lọc quyết định tập ứng viên khổng lồ, nên thiết kế key/index phù hợp hoặc dùng datastore có khả năng truy vấn theo thuộc tính cần thiết.

## 7. Cassandra: thiết kế bảng theo điều kiện truy vấn, tránh lọc sau khi tải partition rộng

### 7.1. Cassandra yêu cầu biết đường truy cập

Trong Cassandra, partition key quyết định vị trí dữ liệu; clustering column tổ chức thứ tự trong partition. Không thể mặc định gửi điều kiện cho bất kỳ cột nào như trong một hệ quản trị quan hệ có nhiều secondary index.

Ví dụ cần lấy đơn PAID của một khách trong một tháng:

~~~sql
CREATE TABLE shop.paid_orders_by_customer_month (
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    total_cents bigint,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Bảng được đặt tên theo **truy vấn** và giả định chỉ chứa những đơn thuộc trạng thái PAID. Một truy vấn:

~~~sql
SELECT order_id, created_at, total_cents
FROM shop.paid_orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND created_at < ?
LIMIT 20;
~~~

Có thể được phục vụ theo partition và clustering đã thiết kế. Điều kiện thời gian phục vụ keyset pagination đơn giản nhưng riêng nó chưa diễn đạt trường hợp nhiều bản ghi cùng <code>created_at</code>; ứng dụng cần xử lý khóa phụ <code>order_id</code> hoặc paging state để tránh thiếu/lặp khi phân trang.

**Bảo đảm quan trọng:** nếu bảng chỉ chứa đơn PAID, quá trình chuyển trạng thái phải cập nhật read model này chính xác theo chính sách nhất quán. Trong hệ thống sự kiện bất đồng bộ, read model có thể trễ so với nguồn chính và phải có cơ chế đối soát.

### 7.2. Java driver thực thi query có giới hạn

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

record PaidOrderRow(
        UUID orderId, Instant createdAt, long totalCents) {}

final class CassandraPaidOrderReader {
    private final CqlSession session;
    private final PreparedStatement select;

    CassandraPaidOrderReader(CqlSession session) {
        this.session = session;
        select = session.prepare(
            "SELECT order_id, created_at, total_cents " +
            "FROM paid_orders_by_customer_month " +
            "WHERE customer_id = ? AND month_bucket = ? " +
            "AND created_at < ? LIMIT 20");
    }

    List<PaidOrderRow> recent(
            String customerId, String monthBucket, Instant before) {

        List<PaidOrderRow> result = new ArrayList<>();
        for (Row row : session.execute(
                select.bind(customerId, monthBucket, before))) {
            result.add(new PaidOrderRow(
                    row.getUuid("order_id"),
                    row.getInstant("created_at"),
                    row.getLong("total_cents")));
        }
        return result;
    }
}
~~~

Ví dụ giả định <code>CqlSession</code> đã chọn keyspace <code>shop</code>. CQL có <code>LIMIT 20</code> để giới hạn số row trả về. Driver session được tạo và tái sử dụng ở lớp hạ tầng; không mở mới cho từng request.

### 7.3. Tại sao không dùng ALLOW FILTERING như cách sửa nhanh?

Nếu bảng chỉ có partition theo customer ID nhưng ứng dụng muốn lọc một cột ngoài khóa, điều kiện có thể bị từ chối hoặc cần cơ chế index/allow filtering tùy schema. <code>ALLOW FILTERING</code> không phải lời hứa rằng database sẽ thực hiện hiệu quả; nó có thể khiến coordinator/cluster phải xét nhiều dữ liệu.

Một số phiên bản Cassandra hỗ trợ cơ chế index thích hợp như Storage-Attached Index (SAI), nhưng chỉ dùng khi đặc điểm truy vấn, phiên bản và kế hoạch truy cập cho thấy hiệu quả. Với workload có pattern rõ và lưu lượng lớn, một bảng truy vấn chuyên biệt thường cần được cân nhắc.

### 7.4. Chi phí của lọc ngoài partition

Một khách có hàng triệu sự kiện/tháng. Nếu đọc toàn partition rồi lọc status trong Java, ứng dụng có thể tạo nhiều request phân trang, truyền dữ liệu lớn và giữ tài nguyên lâu. Khi nhiều khách đồng thời làm vậy, tail latency, tải mạng và tombstone/compaction có thể trở thành vấn đề.

Ngược lại, nếu tạo một bảng cho mỗi loại query, write amplification và đồng bộ read model tăng. Quyết định thiết kế phải đánh đổi **chi phí đọc** với **chi phí ghi và nhất quán**.

## 8. Neo4j: WHERE, traversal, RETURN và giới hạn số quan hệ

### 8.1. Lọc tại server trước khi trả object graph

Giả sử có <code>Customer</code> kết nối với các <code>Order</code> qua quan hệ <code>PLACED</code>. Muốn lấy 20 đơn PAID gần nhất:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
WHERE o.status = "PAID"
  AND o.createdAt >= $fromInclusive
RETURN o.id AS orderId,
       o.totalCents AS totalCents,
       o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId DESC
LIMIT $limit
~~~

Cypher trả **ba thuộc tính** thay vì toàn bộ node và tất cả quan hệ. Điều kiện nằm ở query, nên driver không cần kéo những đơn không đáp ứng điều kiện về để lọc Java.

### 8.2. Ví dụ Java Neo4j Driver

~~~java
import org.neo4j.driver.Session;
import java.time.ZonedDateTime;
import java.util.List;
import java.util.Map;

final class Neo4jPaidOrderReader {
    private final Session session;

    Neo4jPaidOrderReader(Session session) {
        this.session = session;
    }

    List<String> recentIds(
            String customerId, ZonedDateTime fromInclusive) {

        return session.executeRead(tx -> tx.run(
                "MATCH (c:Customer {id: $customerId})" +
                "-[:PLACED]->(o:Order) " +
                "WHERE o.status = $status " +
                "AND o.createdAt >= $fromInclusive " +
                "RETURN o.id AS orderId, " +
                "o.createdAt AS createdAt " +
                "ORDER BY createdAt DESC, orderId DESC " +
                "LIMIT $limit",
                Map.of(
                    "customerId", customerId,
                    "status", "PAID",
                    "fromInclusive", fromInclusive,
                    "limit", 20
                )).list(record ->
                    record.get("orderId").asString()));
    }
}
~~~

Trong ví dụ, <code>createdAt</code> cần lưu dưới dạng temporal tương thích với <code>ZonedDateTime</code>. Dùng tham số tránh ghép chuỗi đầu vào người dùng vào Cypher. <code>executeRead</code> có thể retry callback với lỗi transient theo policy driver; callback chỉ thực hiện đọc.

### 8.3. Query có WHERE vẫn có thể mở rộng rất nhiều quan hệ

Nếu một khách có hàng triệu cạnh <code>PLACED</code>, Neo4j có thể phải mở rộng nhiều quan hệ rồi kiểm tra <code>o.status</code> và <code>o.createdAt</code>. Việc chỉ trả 20 kết quả không chứng minh query chỉ duyệt 20 node.

Điểm xuất phát truy vấn cần có index hoặc constraint phù hợp, chẳng hạn:

~~~cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.id IS UNIQUE;
~~~

Với quan hệ có degree cao, có thể cần thiết kế lại model để truy vấn trực tiếp thuộc tính trên node <code>Order</code>, thêm index tương ứng hoặc tạo read projection. Chạy <code>EXPLAIN</code> và <code>PROFILE</code> để xem operator, số db hits, số row trung gian, bộ nhớ và sort. Không suy luận rằng mọi <code>WHERE</code> đều được đẩy xuống trước traversal một cách tối ưu.

### 8.4. Đặc thù của đường đi nhiều bước

Một truy vấn như “bạn của bạn của bạn” hoặc “sản phẩm liên quan qua nhiều bước” có thể sinh số đường đi tăng rất nhanh. Nếu kéo toàn bộ subgraph về Java để lọc, network, heap và số phần tử trung gian có thể lớn hơn nhiều so với số kết quả cuối.

Ưu tiên giới hạn điểm vào bằng index, chiều sâu traversal theo yêu cầu, loại quan hệ, predicate sớm khi đúng ngữ nghĩa, và số kết quả. Khi nghiệp vụ cần một phép tính đồ thị phức tạp, đánh giá khả năng xử lý bằng Cypher hoặc cơ chế tính toán khác thay vì luôn trả nguyên đồ thị về Java.

## 9. So sánh bốn hệ lưu trữ theo khả năng lọc

| Câu hỏi | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Có truy vấn thuộc tính trực tiếp không? | Có, filter và aggregation | Redis lõi chủ yếu truy cập key/structure; cần index ứng dụng hoặc tính năng tìm kiếm được cài | Chủ yếu theo partition/clustering và index phù hợp | Có, property predicate trong Cypher |
| Cách giảm tập ứng viên | Index theo filter/sort | Key naming, set/zset, read model | Partition key, clustering key, bảng chuyên biệt | Index điểm vào, giới hạn traversal |
| Cách giảm payload | Projection, aggregate, limit | GET các key cần; không quét keyspace | SELECT cột cần, giới hạn row và page | RETURN property/aggregate thay node hoặc path lớn |
| Rủi ro khi chỉ filter tại server | Scan/sort tốn CPU nếu index sai | Không có bộ lọc thuộc tính tùy ý mặc định | Scan/fan-out/ALLOW FILTERING | Mở rộng rất nhiều quan hệ trước khi lọc |
| Chi phí khi tạo đường truy cập tối ưu | Index/storage/write amplification | Duy trì key/index và TTL | Nhân bản bảng đọc, điều phối consistency | Index, mô hình hóa cạnh và dữ liệu |
| Truy vấn cần dữ liệu từ dịch vụ khác | Có thể cần filter thêm ở Java | Cần filter thêm ở Java | Cần filter thêm ở Java | Cần filter thêm ở Java |

Dù công nghệ khác nhau, một nguyên tắc chung có hiệu quả: **đưa predicate và projection có thể thực thi an toàn xuống nơi đã lưu dữ liệu**, nhưng không bỏ qua chi phí index, sắp xếp, traversal, duy trì read model và bảo đảm nhất quán.

## 10. Khi nào lọc trong Java vẫn là lựa chọn đúng?

Không phải mọi điều kiện đều có thể hoặc nên chuyển thành câu truy vấn database.

### 10.1. Điều kiện phụ thuộc dịch vụ bên ngoài

Ví dụ: “Đơn PAID của khách, đồng thời mặt hàng thuộc nhóm được hệ thống quyền truy cập bên thứ ba chấp thuận”. Database đơn hàng có thể không có thông tin quyền mới nhất. Một chiến lược gồm hai bước:

1. **Server-side prefilter:** lấy đơn đúng khách, đúng trạng thái, đúng khoảng thời gian; chỉ đọc các trường tối thiểu cần cho bước tiếp theo.
2. **Application-side verification:** gọi thành phần quyền hoặc business rule, chỉ giữ kết quả được chấp thuận.

Điểm quan trọng là prefilter **không được loại bỏ bản ghi có thể phù hợp** theo điều kiện cuối cùng. Nếu cần đủ 20 kết quả hợp lệ, có thể phải đọc nhiều trang ứng viên với **giới hạn tài nguyên và deadline**, và trả lời rõ khi không thể quét đủ; không thể mặc định lấy 20 trước rồi lọc sẽ chính xác.

Nếu chỉ vài bản ghi biết trước theo ID, lọc thêm trong Java có thể đơn giản và đủ nhanh. Nếu tập ứng viên rất lớn hoặc yêu cầu chính xác toàn bộ tập kết quả, cân nhắc xây dựng read model/index hoặc thay đổi kiến trúc truy vấn.

### 10.2. Điều kiện không diễn đạt thuận tiện bằng query

Một số quy tắc nghiệp vụ dùng thuật toán độc lập với datastore, mô hình học máy, cấu hình động hoặc chính sách phức tạp. Đưa toàn bộ logic xuống database có thể tăng độ khó kiểm thử, vận hành và di chuyển công nghệ. Có thể để ứng dụng xử lý sau khi đã thu hẹp ứng viên hợp lý.

Nếu dữ liệu rất nhạy cảm, cần đánh giá quyền truy cập trước khi tải hoặc chia sẻ dữ liệu cho thành phần ứng dụng. “Chúng ta sẽ lọc sau trong Java” không tự bảo đảm nguyên tắc tối thiểu hóa dữ liệu.

### 10.3. Định rõ giới hạn của hai giai đoạn

Một thiết kế hai giai đoạn cần ghi:

- Tiêu chí prefilter và bằng chứng không loại nhầm ứng viên hợp lệ.
- Tối đa bao nhiêu bản ghi/byte có thể đọc ở một request.
- Có được trả kết quả một phần hay không, và cách client nhận biết.
- Thứ tự sắp xếp cuối cùng có phải sau bước lọc nghiệp vụ không.
- Cách phân trang qua dữ liệu biến đổi, token và giới hạn thời gian.
- Cách đo lại khi điều kiện nghiệp vụ hoặc phân bố dữ liệu thay đổi.

Ví dụ màn hình “tối đa 20 gợi ý tốt nhất theo mô hình ML” có thể chọn trước một tập ứng viên có giới hạn rồi rank trong Java, **nếu hợp đồng là best effort trong tập ứng viên ấy**. Không được gọi đó là top 20 toàn cục nếu thuật toán chưa xét toàn bộ ứng viên cần thiết.

## 11. Những trường hợp filter thay đổi nghĩa mà dễ bỏ qua

### 11.1. Null, missing và giá trị mặc định

Document MongoDB có thể thiếu field <code>status</code>, hoặc field có giá trị null. Java dùng <code>o.getString("status") == null</code> không phân biệt hai trường hợp này. Tương tự, bảng Cassandra, Redis hash và node Neo4j có các ngữ nghĩa “không có giá trị” khác nhau.

Trước khi chuyển filter từ Java xuống datastore, phải xác định:

- Field vắng mặt có được coi là giá trị mặc định không?
- Null có giống missing không?
- Field sai kiểu (ví dụ number thay string) được loại, báo lỗi hay chuyển đổi?
- Các so sánh <code>AND</code>/<code>OR</code>/<code>NOT</code> trên null có giữ cùng logic không?

Đây là vấn đề **tính đúng đắn**, không chỉ hiệu năng.

### 11.2. Chuỗi ký tự, chữ hoa và collation

Java <code>String.equalsIgnoreCase</code> không mặc nhiên giống so sánh chuỗi của database theo collation và Unicode. Nếu lọc trạng thái theo enum chuẩn, hãy chuẩn hóa khi ghi. Nếu tìm tên khách hàng không phân biệt dấu/chữ hoa, phải định nghĩa collation hoặc index tìm kiếm tương ứng và test dữ liệu đa ngôn ngữ.

### 11.3. Số thực, tiền tệ và thời gian

Không viết điều kiện tiền tệ dựa trên <code>double</code> rồi kỳ vọng kết quả giống một field decimal hoặc integer cents ở server. Với timestamp, điều kiện Java ở độ phân giải nano có thể khác truy vấn MongoDB/Cassandra lưu mili giây.

Khi tối ưu filter, kiểm tra cả precision và quy tắc làm tròn. Một predicate tương đương về mặt cú pháp có thể **khác nghĩa** nếu hai phía dùng loại số khác nhau.

### 11.4. Tính nhất quán qua nhiều trang

Dùng keyset hoặc paging state thường giúp giảm chi phí và giữ thứ tự tốt hơn offset lớn, nhưng không tự đảm bảo tất cả trang được đọc từ cùng một snapshot. Dữ liệu có thể được tạo, xóa hoặc cập nhật giữa các trang. Nếu nghiệp vụ yêu cầu snapshot nhất quán, phải chọn cơ chế phù hợp của datastore và giới hạn chi phí, hoặc đưa ra hợp đồng eventual pagination.

### 11.5. Filter phía server không đồng nghĩa lọc theo quyền

Các quyền row-level hoặc field-level có thể cần mô hình bảo mật riêng. Nếu ứng dụng tải toàn bộ hồ sơ rồi chỉ bỏ trường nhạy cảm trước HTTP response, dữ liệu đã xuất hiện trong heap, log/traces hoặc những component không cần biết. Cần xét **giảm dữ liệu ngay ở biên truy cập** và kiểm soát quyền ở nơi được tin cậy; projection không thay thế xác thực/ủy quyền.

## 12. Java: chọn cách lấy kết quả an toàn cho bộ nhớ

### 12.1. Materialize toàn bộ hay đọc tăng dần?

~~~java
// Với một collection rất lớn, mã này có thể chiếm nhiều heap:
List<Document> all = orders.find().into(new ArrayList<>());

// Một cursor trả kết quả tăng dần; cần đóng khi dùng xong:
try (var cursor = orders.find(filter)
        .projection(projection)
        .batchSize(100)
        .iterator()) {

    while (cursor.hasNext()) {
        Document document = cursor.next();
        // Xử lý từng bản ghi, có giới hạn tổng số bản ghi/thời gian.
    }
}
~~~

Cursor/batching giảm đỉnh bộ nhớ JVM, nhưng nếu cuối cùng vẫn duyệt mọi bản ghi thì **tổng byte truyền** và tổng tải server vẫn lớn. Streaming không phải phương pháp thay thế cho predicate pushdown.

Đối với Cassandra, driver tự phân trang; tránh vô ý gọi <code>all()</code> hoặc gom không giới hạn khi query có thể trả dữ liệu lớn. Với Neo4j, xử lý <code>Result</code> và transaction/session đúng vòng đời; chuyển nguyên một graph thành collection Java lớn có thể gây áp lực bộ nhớ. Với Redis, tránh vòng lặp <code>GET</code> N lần tuần tự khi có thể dùng cấu trúc hoặc batch phù hợp.

### 12.2. Batching không thay đổi ý nghĩa query

Một batch size 100 là gợi ý cách trao đổi kết quả, không có nghĩa query chỉ có 100 bản ghi hoặc CPU server chỉ xử lý 100. <code>limit</code>, cursor, page size và số lượng bản ghi thực tế là các khái niệm khác nhau theo từng driver.

Không tự động tăng batch size rất lớn để “tối ưu” khi dữ liệu một bản ghi có kích thước lớn; cần đánh giá memory footprint, network packets, backpressure và thời gian giữa những lần phản hồi.

### 12.3. Đặt ngân sách tối đa

Một endpoint nên quy định:

~~~text
maxReturnedRows      = 100
maxCandidateRows     = 1000  (nếu cần lọc trong Java)
maxTransferBytes     = theo SLA và kích thước record thực
requestDeadline      = theo nhu cầu người dùng
maxConcurrentQueries = giới hạn để bảo vệ database
~~~

Các con số chỉ là minh họa. Nếu vượt ngân sách, trả lỗi có ý nghĩa hoặc cho người dùng tiếp tục qua cursor theo hợp đồng; không âm thầm khẳng định đã trả **tất cả** kết quả khi chỉ mới duyệt một phần.

## 13. Đo lường: kiểm tra server scan, payload và ứng dụng

### 13.1. Một bảng metric tối thiểu

| Vị trí | Metric / bằng chứng | Dùng để phân biệt |
|---|---|---|
| HTTP/service | p50/p95/p99, request count, timeout, số record trả về | Độ trễ người dùng |
| Driver | Command/request duration, số lần gọi, retry, số batch, pool wait | Query chậm hay chờ tài nguyên |
| Network | Byte gửi/nhận, packets, thời gian truyền | Payload lớn hay mạng chậm |
| JVM | Heap, allocation rate, GC pause, CPU khi decode/filter | Chi phí ứng dụng do tải dữ liệu |
| MongoDB | <code>explain</code>: keys/docs examined, returned, sort, plan | Có dùng index và lọc hiệu quả không |
| Redis | Số lệnh/key được duyệt, bytes và latency, hot key | Có đang quét keyspace hoặc N round trips không |
| Cassandra | Partition touched, read latency, paging, tombstone, coordinator/node load | Query có bám partition và tải có tập trung không |
| Neo4j | <code>PROFILE</code>: db hits, rows, expansion, memory/sort | Traversal/filter có tạo trung gian lớn không |

Các metric cụ thể phụ thuộc driver/server và cấu hình giám sát; không phải mọi giá trị đều có sẵn trong một counter. Có thể thêm ghi nhận ở adapter như số ứng viên tải về và số kết quả sau filter trong Java.

Tránh dùng <code>customerId</code> hoặc <code>orderId</code> làm nhãn metric vì cardinality cao. Dùng operation name cố định như <code>orders.recentPaid</code>, stage <code>server_query</code>/<code>app_filter</code>, query category và datastore.

### 13.2. Một phép thử A/B có ý nghĩa

Dùng cùng dataset, cùng chỉ mục, cùng điều kiện, cùng concurrency và cùng tỷ lệ dữ liệu hợp lệ. So sánh:

- **A:** tải tất cả ứng viên về Java, filter + project.
- **B:** filter + projection tại server, có/không index phù hợp.
- **C:** filter + projection + sort + limit tại server.

Đo tổng byte, rows examined (nếu có), nReturned, p95/p99, heap allocation, CPU server và client. Nếu chỉ đo thời gian của một request trên máy local ít dữ liệu, có thể không nhận thấy chi phí ở production.

Thử thêm khi tỷ lệ match là 0,1%, 10%, 90%; khi payload lớn hơn; khi offset trang tăng; khi 100 request đồng thời. Một index phù hợp cho selectivity thấp không mặc nhiên là lựa chọn tối ưu cho mọi tỷ lệ match.

## 14. Chỉ mục và chi phí ghi: tối ưu đọc có giá

### 14.1. Index tăng tốc tìm kiếm nhưng chiếm tài nguyên

Một index MongoDB, read table Cassandra, sorted set Redis hoặc property index Neo4j đều cần được xây dựng và cập nhật. Chi phí đi kèm:

- Thêm dung lượng lưu trữ và bộ nhớ cache.
- Tăng thao tác ghi hoặc số lần cập nhật mỗi sự kiện.
- Có thể làm chậm cập nhật dữ liệu và backup/restore.
- Cần lifecycle: thêm, backfill, đổi schema, xóa index cũ.
- Có thể làm thay đổi consistency khi index/read projection được đồng bộ bất đồng bộ.

Không nên thêm index chỉ vì một query hiếm xuất hiện trong dev. Ưu tiên access pattern thường dùng, SLA rõ ràng và số đo trên dữ liệu đại diện.

### 14.2. Materialized read model thay lọc ứng dụng quy mô lớn

Nếu một truy vấn phức tạp thường xuyên phải tải hàng trăm nghìn bản ghi và chỉ dùng vài chục kết quả, có thể cần read model chuyên biệt:

~~~mermaid
flowchart LR
    W[Order write model] --> E[Sự kiện / outbox]
    E --> P[Projection worker]
    P --> R[(Read model đã tổ chức theo truy vấn)]
    Q[Java API] --> R
~~~

Read model có thể là bảng Cassandra theo partition, Redis sorted set được cập nhật, MongoDB collection/index hoặc node/relationship Neo4j. Cần mô tả độ trễ đồng bộ, xử lý sự kiện lặp, phát hiện mất sự kiện, cách rebuild và đối soát với nguồn chính. Một đường đọc nhanh đổi lại thêm chi phí và trách nhiệm vận hành.

## 15. Sai lầm phổ biến và cách nhận biết

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Tải mọi document rồi <code>stream().filter()</code> | Nhiều byte, heap và GC | Đẩy predicate/projection xuống MongoDB; dùng index |
| Lọc trong Java sau <code>LIMIT 20</code> | Trả thiếu kết quả hợp lệ | Lọc trước sort/limit hoặc thiết kế quy trình phân trang đúng |
| Chỉ đưa <code>WHERE</code> xuống server rồi cho rằng đã tối ưu | Server có thể scan rất lớn | Đọc execution plan, đo examined/returned |
| MongoDB index theo status nhưng bỏ qua customer và sort | Query có thể không tận dụng index tốt | Thiết kế index theo workload thật |
| Redis <code>SCAN</code> mọi key mỗi HTTP request | Tải tăng theo keyspace, kết quả duyệt không ổn định | Dùng key/index theo access pattern |
| Redis sorted set không đồng bộ với nguồn đơn hàng | Kết quả stale hoặc ID mồ côi | Thiết kế cập nhật/TTL/reconciliation |
| Cassandra dùng <code>ALLOW FILTERING</code> để tránh thiết kế bảng | Quét quá nhiều partition/row | Thiết kế partition/clustering, index/read model khi cần |
| Neo4j lọc sau khi expand subgraph rất lớn | Traversal và trung gian tốn tài nguyên | Chọn điểm vào index, giới hạn graph, dùng PROFILE |
| Projection quá hẹp khiến gọi N+1 query | Tổng latency có thể tăng | Thiết kế projection cho toàn bộ use case |
| Đưa object chứa dữ liệu riêng tư về JVM rồi mới loại | Rủi ro dữ liệu và log | Tối thiểu hóa field, kiểm soát quyền ở biên |
| Chuỗi/NULL/precision khác nhau giữa hai phía | Tối ưu làm đổi kết quả | Contract tests cho edge case |
| Dùng cursor nhưng cuối cùng duyệt toàn bộ DB | Vẫn tốn tổng network/CPU | Có điều kiện lọc và budget, không chỉ streaming |
| Tối ưu trên 100 bản ghi thử nghiệm | Không thấy hot partition/scan | Benchmark với dữ liệu và concurrency đại diện |

## 16. Thực hành: tối ưu API danh sách đơn hàng

**Bài toán:** viết endpoint Java <code>GET /customers/{customerId}/paid-orders?from=...&limit=20</code>. Màn hình chỉ cần <code>orderId</code>, <code>createdAt</code>, <code>totalCents</code>. Dataset thử nghiệm có 400.000 đơn thuộc nhiều khách, trạng thái khác nhau và một số document lớn.

### Phần A — Định nghĩa hợp đồng

Viết rõ:

1. Chỉ trả đơn của khách được phép xem.
2. Chỉ trả trạng thái PAID và <code>createdAt >= from</code>.
3. Sắp theo <code>createdAt DESC, orderId DESC</code>.
4. <code>limit</code> có giới hạn trên; API phân trang bằng cursor nếu cần.
5. Dữ liệu nào được xem là mới nhất và mức stale chấp nhận khi dùng cache/read projection.
6. Khi thiếu quyền, lỗi database hoặc timeout, trả lỗi phù hợp; không coi timeout là danh sách rỗng.

### Phần B — Triển khai hai cách và so sánh

**Cách A:** lấy dữ liệu nhiều hơn nhu cầu rồi lọc tại Java (chỉ chạy trong môi trường kiểm thử và giới hạn dataset để tránh quá tải). Ghi lại số record đã tải, byte, allocations và độ trễ.

**Cách B:** filter + projection + sort + limit tại MongoDB; thêm index được chọn dựa trên query plan. Ghi lại <code>totalDocsExamined</code>, <code>totalKeysExamined</code>, <code>nReturned</code>, payload và độ trễ.

Viết test chứng minh việc lấy 20 đơn gần nhất rồi lọc PAID trong Java cho kết quả khác với lọc PAID tại server rồi lấy 20; bộ test phải có đủ đơn không hợp lệ chen giữa các đơn hợp lệ.

### Phần C — Mở rộng theo mô hình NoSQL

- **Redis:** thiết kế sorted set cho đơn PAID theo khách, nêu quy trình cập nhật và cách xử lý ID mồ côi/TTL.
- **Cassandra:** thiết kế bảng <code>paid_orders_by_customer_month</code>, giải thích partition key, clustering và đọc qua nhiều tháng.
- **Neo4j:** tạo truy vấn Cypher từ Customer qua PLACED đến Order có WHERE, RETURN field và LIMIT; dùng PROFILE để xem số relationship được mở rộng.

### Phần D — Báo cáo so sánh

| Tiêu chí | Cần nộp |
|---|---|
| Tính đúng đắn | Contract test filter/sort/limit, null, missing, phân trang |
| Chi phí truyền | Bytes ước tính và đo thực tế cho hai phương án |
| Đường truy cập | MongoDB explain hoặc bằng chứng tương đương |
| Tài nguyên Java | Heap/GC/CPU và số bản ghi deserialize |
| Khả năng mở rộng | Đo concurrency và p95/p99 với tỷ lệ match khác nhau |
| Chi phí duy trì index | Dung lượng, ảnh hưởng ghi, quy trình cập nhật/đối soát |
| Rủi ro | Stale reads, lỗi/timeout, an toàn dữ liệu và trường hợp phải lọc tại ứng dụng |

**Tiêu chí đạt:** API trả đúng 20 đơn hợp lệ khi đủ dữ liệu; không kéo những field không cần; mô tả được network giảm bao nhiêu và server đã quét bao nhiêu; adapter dùng driver có giới hạn; kết quả có bằng chứng đo và quy tắc cho các điều kiện phải xử lý sau tại Java.

## 17. Câu hỏi tự đánh giá

1. Vì sao hai cách “lọc PAID rồi LIMIT 20” và “LIMIT 20 rồi lọc PAID” có thể cho kết quả khác?
2. Server-side filtering giúp giảm byte truyền khi nào? Khi nào database vẫn phải scan rất nhiều bản ghi?
3. Nếu 400.000 bản ghi, mỗi bản ghi 800 byte và tỷ lệ match là 2%, việc projection xuống 160 byte tiết kiệm được khoảng bao nhiêu payload?
4. Vì sao cursor/batch size nhỏ không tự giảm **tổng** byte truyền khi vẫn duyệt tất cả dữ liệu?
5. Một MongoDB index được chọn theo filter nhưng không khớp sort có thể gây vấn đề gì?
6. Vì sao Redis SCAN không phù hợp làm chiến lược mặc định cho tìm kiếm giá trị theo thuộc tính trong HTTP endpoint?
7. Cassandra yêu cầu suy nghĩ về partition key và clustering trước khi viết filter như thế nào?
8. Vì sao một Neo4j query trả 20 node vẫn có thể xử lý hàng triệu quan hệ?
9. Khi nào hợp lý để application-side filter sau server-side prefilter? Cần công bố giới hạn gì?
10. Tại sao lọc theo quyền truy cập chỉ ở tầng Java có thể gây rủi ro ngay cả khi response cuối đã loại dữ liệu nhạy cảm?
11. Khi tối ưu filter, null, missing, collation và timestamp precision có thể làm kết quả thay đổi ra sao?
12. Vì sao read model để trả truy vấn nhanh hơn cần cả cơ chế chống lặp và reconciliation?

**Kết quả mong đợi:** khi thiết kế truy vấn NoSQL từ Java, người học tách rõ ba câu hỏi: **(1) Server phải xét bao nhiêu dữ liệu? (2) Mạng phải chuyển bao nhiêu dữ liệu? (3) Java phải giữ và xử lý bao nhiêu dữ liệu?** Predicate pushdown, projection và index giải quyết các phần khác nhau của chi phí; chỉ khi xem đồng thời tính đúng đắn, đường truy cập và độ trễ mới có thể chọn vị trí lọc phù hợp cho MongoDB, Redis, Cassandra và Neo4j.
