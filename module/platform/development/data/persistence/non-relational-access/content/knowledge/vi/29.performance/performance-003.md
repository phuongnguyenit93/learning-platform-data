# Chọn projection, kích thước trang và số trường cần truyền

## 1. Vì sao đây là quyết định hiệu năng?

Trong ứng dụng Java truy cập NoSQL, thời gian của một yêu cầu đọc không chỉ nằm ở câu lệnh truy vấn. Dữ liệu còn phải được tìm trên máy chủ, chuyển qua mạng, giải mã thành đối tượng Java, xử lý nghiệp vụ rồi tuần tự hóa thành phản hồi JSON. Một truy vấn tìm đúng bản ghi nhưng trả về **quá nhiều trường** hoặc **quá nhiều bản ghi cùng lúc** vẫn có thể làm API chậm, tốn bộ nhớ và tăng chi phí vận hành.

Ba quyết định có liên hệ trực tiếp:

- **Projection**: chọn chính xác thuộc tính/cột cần lấy từ kho dữ liệu.
- **Kích thước trang (page size)**: giới hạn số phần tử được đọc và đưa đến người dùng trong một lần.
- **Số trường cần truyền**: thiết kế dạng dữ liệu đầu ra phù hợp với từng mục đích, kể cả các trường lồng nhau và trường có dung lượng lớn.

Mục tiêu là đáp ứng đủ nhu cầu của màn hình hoặc API, giảm lượng dữ liệu đi qua các tầng và giữ độ trễ ổn định khi dữ liệu tăng. Cách triển khai khác nhau giữa **MongoDB** (document), **Redis** (key-value/hash), **Cassandra** (wide-column) và **Neo4j** (graph).

### 1.1. Đường đi của dữ liệu

```mermaid
flowchart LR
    A[Client yêu cầu danh sách] --> B[Java API]
    B --> C[Truy vấn có filter, sort và projection]
    C --> D[(NoSQL)]
    D --> E[Trang kết quả đã giới hạn]
    E --> F[Ánh xạ thành DTO]
    F --> G[JSON chỉ chứa trường cần thiết]
    G --> A
```

Nếu tầng cơ sở dữ liệu trả về 100 trường nhưng DTO chỉ dùng 6 trường, thì phần dữ liệu còn lại đã đi qua mạng và được giải mã vô ích. Ngược lại, nếu truy vấn quá ít trường khiến Java phải gửi thêm một truy vấn cho *mỗi* bản ghi để hoàn thiện danh sách, hiệu năng có thể còn tệ hơn do **N+1 queries**.

## 2. Phân biệt projection, pagination và DTO

| Khái niệm | Tác động chính | Ví dụ |
|---|---|---|
| Projection phía database | Giảm thuộc tính/cột được trả về từ database | Chỉ lấy `id`, `name`, `price` |
| Giới hạn trang | Giảm số phần tử trong một lượt đáp ứng | 30 sản phẩm/trang |
| DTO/response projection | Chỉ công bố dữ liệu client thực sự dùng | `ProductListItem` khác `ProductDetail` |
| Batch/fetch size của driver | Điều khiển số phần tử driver tải qua từng lượt | Cassandra `pageSize = 50` |
| Index và thiết kế khóa | Quyết định chi phí tìm và sắp xếp dữ liệu | Index theo `category, updatedAt, id` |

**Không đồng nhất projection của DTO với projection ở database.** Việc đọc toàn bộ document rồi bỏ trường ở Java chỉ làm phản hồi nhỏ đi; nó không loại bỏ chi phí đọc, truyền và giải mã những trường không cần.

**Không đồng nhất kích thước trang hiển thị với fetch size nội bộ.** Driver có thể tự tải thêm nhiều trang khi vòng lặp duyệt tiếp. Đọc hết một cursor rồi mới cắt danh sách trong Java không phải là phân trang hiệu quả.

## 3. Thiết kế từ nhu cầu dữ liệu của từng endpoint

Giả sử hệ thống bán hàng có màn hình **danh sách đơn hàng** và **chi tiết đơn hàng**.

| Trường dữ liệu | Danh sách | Chi tiết | Nhận xét |
|---|---:|---:|---|
| `orderId`, `createdAt`, `status` | Có | Có | Dùng để hiển thị, sắp xếp, tạo cursor |
| `totalAmount`, `currency` | Có | Có | Dữ liệu nhỏ và cần cho danh sách |
| `customerId` | Tùy API | Có | Có thể chỉ cần để lọc, không cần trả ra |
| `lineItems` (nhiều phần tử) | Không | Có | Có thể lớn; hạn chế ở màn hình danh sách |
| `shippingAddress` | Không | Khi được phép | Chứa dữ liệu riêng tư |
| `internalNotes`, `auditTrail` | Không | Endpoint chuyên biệt | Không đưa mặc định vào API công khai |
| `attachmentContent` | Không | Đường dẫn/tải riêng | Không nhúng tệp vào từng dòng danh sách |

Từ bảng này, tạo hai hợp đồng phản hồi: `OrderSummaryDto` và `OrderDetailDto`. Endpoint danh sách chỉ truy vấn các cột/thuộc tính tương ứng `OrderSummaryDto`, cộng thêm **khóa cần cho cursor** nếu có phân trang.

Một số quy tắc chọn trường:

1. Chỉ lấy trường được sử dụng bởi nghiệp vụ và phản hồi; thuộc tính dùng làm điều kiện lọc không nhất thiết phải được trả về.
2. Ưu tiên trả các giá trị tóm tắt nhỏ thay vì mảng, blob, lịch sử hoặc đối tượng lồng nhau lớn.
3. Nếu một trường lồng nhau chỉ cần một thuộc tính, chọn đường dẫn thuộc tính đó khi database hỗ trợ.
4. Giữ khóa định danh và khóa sắp xếp cần thiết để tạo trang kế tiếp; có thể ẩn chúng khỏi JSON nếu API chỉ dùng cursor đã mã hóa.
5. Tránh lấy thiếu trường rồi truy vấn lại từng dòng. Khi cần dữ liệu bổ sung của nhiều đối tượng, dùng batch hợp lý hoặc tổ chức lại mô hình đọc.

**Ít trường hơn không luôn có nghĩa là rẻ hơn tương ứng.** Chi phí cũng phụ thuộc kích thước từng trường, truy cập index, cách lưu dữ liệu của engine, độ chọn lọc của filter và lượng bản ghi phải xem xét.

## 4. Chọn kích thước trang dựa trên số byte và độ trễ

Với danh sách có `n` phần tử và kích thước trung bình của một phần tử sau projection là `b` byte:

```text
Dung lượng dữ liệu trang xấp xỉ: P = n × b
Thời gian đọc tổng thể ≈ RTT + xử lý truy vấn + truyền dữ liệu + giải mã + tạo response
```

Ví dụ: mỗi bản ghi gốc khoảng **8 KiB**. Đọc 1.000 bản ghi cùng lượt tương đương khoảng **8 MiB** dữ liệu thô. Nếu chỉ lấy các trường cần thiết còn **1 KiB/bản ghi**, một trang **20 bản ghi** chỉ khoảng **20 KiB**. Lượng dữ liệu thay đổi khoảng **400 lần** trong ví dụ giả định này, chưa tính nén và chi phí giao thức. Đây là minh họa về dung lượng, không phải lời hứa giảm thời gian 400 lần.

Có thể bắt đầu với trang 20–50 dòng cho danh sách người dùng và cấu hình giới hạn tối đa (chẳng hạn 100), sau đó đo thực tế. Không có một kích thước trang tối ưu cho mọi loại bản ghi.

| Page size | Lợi ích | Rủi ro |
|---|---|---|
| Nhỏ (10–20) | Tải nhanh từng trang, ít bộ nhớ đỉnh | Nhiều lượt request khi người dùng xem sâu |
| Trung bình (20–100) | Thường phù hợp danh sách tương tác | Phải kiểm soát bản ghi lớn |
| Lớn (hàng trăm+) | Ít lượt request cho tác vụ xử lý theo lô | Tăng payload, thời gian chờ, memory/GC, timeout |
| Không giới hạn | Đơn giản lúc thử nghiệm | Không an toàn khi dữ liệu hoặc lưu lượng tăng |

**Một cách chọn có đo lường:**

- Đo kích thước bản ghi **sau projection**, ở mức trung vị và p95, không chỉ lấy trung bình.
- Đặt ngân sách byte phản hồi phù hợp thiết bị và mạng; ví dụ 100 KiB dữ liệu thô/trang là một điểm thử nghiệm, không phải chuẩn bắt buộc.
- Chọn `pageSize ≈ byteBudget / estimatedItemBytes`, sau đó chặn trong khoảng min/max do API quy định.
- Thử các mức 20, 50, 100 với tải tương đương và so sánh p95 latency, bytes transferred, CPU, heap, GC, throughput.
- Khi bản ghi có kích thước biến thiên mạnh, thêm giới hạn byte/kích thước kết quả hoặc tách trường lớn khỏi endpoint danh sách.

Ở API công khai, **server phải kiểm tra và chặn page size** do client gửi. Một giá trị `limit=1000000` không được đi thẳng vào truy vấn.

## 5. Chọn cơ chế phân trang phù hợp

### 5.1. Offset pagination

Cách hiểu: trả các phần tử từ vị trí `offset`, lấy `limit` phần tử.

```text
GET /products?offset=60&limit=20
```

Ưu điểm là dễ triển khai nút “đến trang N” ở những hệ có hỗ trợ offset. Nhược điểm là khi offset lớn, database có thể phải duyệt/bỏ qua nhiều kết quả; khi dữ liệu mới chèn hoặc xóa giữa hai lượt đọc, người dùng có thể gặp phần tử trùng hoặc bị bỏ qua.

### 5.2. Keyset/cursor pagination

Cách hiểu: trang tiếp theo bắt đầu **sau** bản ghi cuối của trang trước, dựa trên thứ tự đã xác định.

```text
GET /orders?limit=20
GET /orders?limit=20&cursor=<opaque-token>
```

Ví dụ sắp xếp giảm dần theo `createdAt`, khi bằng nhau dùng `orderId`:

```text
ORDER BY createdAt DESC, orderId DESC
Trang sau: createdAt < lastCreatedAt
          OR (createdAt = lastCreatedAt AND orderId < lastOrderId)
```

Cursor phải lưu đủ cặp giá trị này. Nếu chỉ lưu thời gian tạo, các đơn hàng có cùng timestamp có thể bị lặp hoặc bị mất. Cursor là token do server tạo; cần gắn với điều kiện lọc, tenant/người dùng và chiều sắp xếp, kiểm tra chữ ký hoặc xác thực thích hợp và có thể đặt thời hạn dùng. Không tin dữ liệu cursor do client tự sửa.

Keyset hữu ích cho feed hoặc lịch sử lớn, nhưng cần khóa sắp xếp ổn định và hỗ trợ index/truy vấn phù hợp. Nó cũng không tự bảo đảm ảnh chụp dữ liệu nhất quán nếu tập dữ liệu đang thay đổi: các bản ghi bị cập nhật khóa sắp xếp vẫn có thể dịch chuyển giữa các trang.

### 5.3. Số phần tử thực sự gửi

Một kỹ thuật đơn giản để xác định `hasNext` là đọc `pageSize + 1` phần tử, trả tối đa `pageSize`, và dùng phần tử dư làm tín hiệu còn trang tiếp theo. Không nên truy vấn `COUNT(*)` trên mọi request chỉ để hiển thị tổng số trang nếu việc đếm tốn kém hoặc không thật sự cần.

Nếu API cần “tổng số kết quả”, hãy đo riêng chi phí của việc đếm; cân nhắc số liệu ước lượng, cache hoặc tác vụ tổng hợp, đồng thời ghi rõ mức độ chính xác.

## 6. MongoDB: projection ở cấp document

Trong MongoDB, áp dụng `find(filter).projection(...).sort(...).limit(...)` để giới hạn cả trường lẫn số document. Ví dụ với **MongoDB Java Sync Driver** (minh họa, các biến `collection`, `customerId`, `afterCreatedAt`, `afterId` đã được khởi tạo):

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Projections.*;
import static com.mongodb.client.model.Sorts.*;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.types.ObjectId;

int pageSize = 20; // Đã được server kiểm tra giới hạn
var filter = eq("customerId", customerId);

if (afterCreatedAt != null && afterId != null) {
    filter = and(
        filter,
        or(
            lt("createdAt", afterCreatedAt),
            and(eq("createdAt", afterCreatedAt), lt("_id", afterId))
        )
    );
}

List<Document> rows = collection.find(filter)
    .projection(include("_id", "createdAt", "status", "totalAmount", "currency"))
    .sort(orderBy(descending("createdAt"), descending("_id")))
    .limit(pageSize + 1)
    .batchSize(pageSize + 1)
    .into(new ArrayList<>());

boolean hasNext = rows.size() > pageSize;
List<Document> page = rows.subList(0, Math.min(rows.size(), pageSize));
// Tạo cursor từ createdAt + _id của phần tử cuối trong page.
```

Ở đây, `batchSize` là gợi ý số document driver nhận trong một lượt, còn `limit` mới giới hạn số document tối đa được truy vấn. Nên triển khai DTO thay cho việc trả `Document` trực tiếp qua HTTP.

Cần lưu ý:

- MongoDB mặc định bao gồm `_id` trong inclusion projection, trừ khi loại `_id` một cách tường minh. Ví dụ giữ `_id` để sắp xếp và tạo cursor.
- Với trường lồng nhau, có thể dùng `include("customer.name", "customer.avatarUrl")` thay vì lấy toàn bộ `customer`.
- Index phù hợp cho ví dụ là một hướng thử nghiệm: `{ customerId: 1, createdAt: -1, _id: -1 }`. Dùng `explain("executionStats")` để kiểm tra kế hoạch thật; projection nhỏ không khắc phục được filter quét quá nhiều document.
- *Covered query* có thể tránh đọc document đầy đủ nếu filter, sort và trường cần trả đều được index đáp ứng. Việc trả `_id` mặc định cũng ảnh hưởng đến khả năng này khi `_id` không nằm trong index.
- Tránh `skip` rất lớn cho các trang sâu. Nếu sort theo nhiều trường, bảo đảm có khóa phụ duy nhất và điều kiện cursor tương ứng.
- Với document chứa mảng cực lớn, xem xét mô hình tách collection hoặc endpoint riêng; chỉ giảm `limit` chưa xử lý hết nguyên nhân.

## 7. Redis: lựa chọn trường bắt đầu từ kiểu dữ liệu và cấu trúc key

Redis không có một cú pháp projection thống nhất cho mọi cấu trúc dữ liệu. Hiệu quả phụ thuộc kiểu key:

| Kiểu dữ liệu | Cách đọc | Lưu ý |
|---|---|---|
| String chứa JSON | `GET key` | Thường lấy toàn bộ chuỗi; muốn đọc vài thuộc tính phải cân nhắc mô hình khác |
| Hash | `HMGET key field1 field2` | Chỉ lấy những hash field cần thiết |
| Hash | `HGETALL key` | Trả toàn bộ hash, không thích hợp cho tóm tắt khi hash lớn |
| Sorted set | `ZRANGE`/`ZREVRANGE` theo khoảng | Giới hạn số ID đọc cho danh sách, sau đó tải tóm tắt |
| RedisJSON (nếu có module) | `JSON.GET` với path | Lấy một số nhánh JSON; phụ thuộc module và cú pháp path |

Ví dụ đơn giản với **Jedis** và một Redis hash:

```java
// Hash: user:42 có nhiều field, nhưng danh sách chỉ cần hai field.
List<String> values = jedis.hmget("user:42", "displayName", "avatarUrl");
String displayName = values.get(0);
String avatarUrl = values.get(1);
```

Khi cần lấy 20 người dùng, tránh gọi tuần tự 20 lần qua mạng nếu latency đáng kể. Có thể dùng pipeline/batching để giảm round-trip, đồng thời giới hạn số key trên một batch. **Pipelining không làm giảm số byte của kết quả**; vẫn phải chọn đúng field.

Redis `SCAN`/`HSCAN` dùng cursor để duyệt tập key/hash theo đợt; thứ tự và số phần tử từng lượt không tương đương phân trang ổn định cho giao diện người dùng. Nếu cần feed có thứ tự, hãy dùng cấu trúc dữ liệu và khóa sắp xếp phù hợp; tránh coi SCAN cursor là trang 1, 2, 3.

## 8. Cassandra: chỉ chọn cột cần và hiểu paging state

Trong Cassandra, câu `SELECT *` khiến driver nhận các cột không cần cho màn hình. Chỉ định rõ cột:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = ?;
```

Ví dụ **DataStax Java Driver 4**:

```java
SimpleStatement stmt = SimpleStatement.builder(
        "SELECT order_id, created_at, status, total_amount " +
        "FROM orders_by_customer WHERE customer_id = ?")
    .addPositionalValue(customerId)
    .setPageSize(50)
    .build();

ResultSet result = session.execute(stmt);
// Chỉ tiêu thụ số phần tử mà ứng dụng thực sự cần cho một lượt.
```

Đây là **fetch size của driver**, không tự động bảo đảm HTTP response chỉ có 50 phần tử. Nếu duyệt `ResultSet` cho đến hết, driver có thể tiếp tục tải nhiều trang. Để thiết kế API phân trang, cần kiểm soát mức tiêu thụ kết quả và quản lý **paging state** của driver theo hợp đồng API.

Cassandra có các đặc điểm khác MongoDB:

- Tối ưu dựa trên **partition key** và **clustering columns**; hãy thiết kế bảng theo truy vấn, tránh dựa vào quét/filter tùy ý.
- Không xem `LIMIT n` và `setPageSize(n)` là một: `LIMIT` đặt số dòng tối đa của truy vấn, trong khi page size quản lý lượng dữ liệu fetch từng đợt.
- Paging state là token tiếp tục truy vấn, phải coi là **opaque**, gắn đúng câu truy vấn/tham số/tenant, và không để người dùng tự sửa. Nó không là ảnh chụp dữ liệu bất biến.
- Page size tính theo số dòng mong muốn, nhưng lượng byte và bộ nhớ thực tế có thể khác đáng kể vì các cột lớn.
- Chọn ít cột giúp giảm dữ liệu trả về, nhưng không thay thế việc xử lý **partition quá lớn**, **tombstone nhiều** hoặc truy vấn sai partition key.

## 9. Neo4j: chỉ trả về thuộc tính cần dùng, giới hạn số hàng

Trả nguyên một node hay path khi UI chỉ dùng ba thuộc tính có thể làm phản hồi phình to. Dùng `RETURN` với thuộc tính tường minh:

```cypher
MATCH (p:Product {category: $category})
RETURN p.id AS id,
       p.title AS title,
       p.price AS price,
       p.updatedAt AS updatedAt
ORDER BY updatedAt DESC, id DESC
LIMIT $limit
```

Để duyệt trang tiếp theo theo thứ tự giảm dần, thêm điều kiện keyset dựa trên `updatedAt` và `id`, rồi dùng cùng thứ tự `ORDER BY`:

```cypher
MATCH (p:Product {category: $category})
WHERE p.updatedAt < $afterUpdatedAt
   OR (p.updatedAt = $afterUpdatedAt AND p.id < $afterId)
RETURN p.id AS id, p.title AS title, p.price AS price,
       p.updatedAt AS updatedAt
ORDER BY updatedAt DESC, id DESC
LIMIT $limit
```

Khi chưa có cursor, dùng truy vấn đầu tiên; tránh đưa giá trị null vào điều kiện so sánh. Nên thử index kết hợp theo điều kiện tìm kiếm/sắp xếp và kiểm chứng bằng `EXPLAIN`/`PROFILE`.

`LIMIT` giảm số hàng được trả ở cuối pipeline, nhưng không bảo đảm mọi phép mở rộng đồ thị trước đó đều rẻ. Một `MATCH` nhiều bước có thể sinh lượng kết quả trung gian rất lớn; cần hạn chế độ sâu, độ rộng traversal, hướng quan hệ và điểm bắt đầu. Tránh lấy toàn bộ node/relationship hoặc danh sách path dài khi chỉ cần bảng tóm tắt.

## 10. Cân đối projection với số lượt truy vấn

Có hai cực đoan đều kém hiệu quả:

- **Lấy dư**: mỗi hàng chứa 100 trường, trong đó 90 trường không dùng.
- **Lấy quá thiếu**: mỗi hàng chỉ có ID; sau đó Java gọi thêm một truy vấn để lấy tên và trạng thái của từng hàng.

Giả sử cần trả 30 đơn hàng và tên khách hàng. Nếu tên đã được lưu như dữ liệu tóm tắt ở mô hình đọc, một truy vấn có projection gọn có thể đủ. Nếu tên nằm ở bộ dữ liệu khác, nên đánh giá batch lookup, dữ liệu denormalized phù hợp đặc tính nhất quán, hoặc đổi hợp đồng response. Không tự động mở thêm 30 kết nối/truy vấn riêng lẻ.

Mô hình **CQRS/read model** cũng có thể hữu ích cho danh sách truy cập thường xuyên: lưu đúng các trường phục vụ truy vấn đọc, cập nhật bằng cơ chế đồng bộ có kiểm soát. Đánh đổi là chi phí ghi, trùng lặp dữ liệu và độ trễ đồng bộ.

## 11. Thiết kế API và Java DTO

Tách rõ input đã kiểm tra, truy vấn có projection và DTO đầu ra:

```java
record OrderSummaryDto(
    String orderId,
    String status,
    long totalAmount,
    String currency
) {}

record PageResponse<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext
) {}

int normalizePageSize(Integer requested) {
    int size = requested == null ? 20 : requested;
    if (size < 1) {
        throw new IllegalArgumentException("limit phải lớn hơn 0");
    }
    return Math.min(size, 100);
}
```

Ở tầng repository, chỉ truy vấn đúng trường phục vụ `OrderSummaryDto` và khóa cursor. Ở tầng service, ánh xạ từng record rồi trả `PageResponse`. Tầng HTTP không serialize trực tiếp entity/database document để tránh vô tình lộ field nội bộ khi schema thay đổi.

Nếu frontend dùng infinite scroll, mỗi lần kéo chỉ lấy trang tiếp theo; hủy request không còn cần thiết và ngăn nhiều request trùng. Nếu endpoint dùng cho export hàng triệu bản ghi, nên tách thành luồng xử lý theo batch/backpressure hoặc job export, không nới vô hạn `limit` của API tương tác.

## 12. Đo lường và kiểm chứng trước khi kết luận tối ưu

Nên đo cùng một tập dữ liệu và các mức tải có thể so sánh. Một lần tối ưu phải cải thiện chỉ số có liên quan, chứ không chỉ làm câu truy vấn trông ngắn hơn.

| Chỉ số | Vì sao cần đo |
|---|---|
| Query p50/p95/p99 | Phát hiện tăng độ trễ ở các truy vấn đuôi |
| Response bytes (thô/nén) | Xác nhận projection thực sự giảm dữ liệu |
| Số records/fields trả về | Phát hiện fetch dư hoặc lấy thiếu |
| Database execution plan | Kiểm tra scan, sort, index usage, rows examined |
| Network round-trips | Phát hiện N+1 hoặc paging quá nhỏ |
| Heap, allocation, GC của JVM | Phát hiện chi phí giải mã và giữ danh sách lớn |
| Throughput và error/timeout | Kiểm tra hiệu quả dưới tải đồng thời |

Gợi ý công cụ: MongoDB `explain("executionStats")` và profiler; Redis `SLOWLOG` cùng metrics mạng; Cassandra tracing/driver metrics ở môi trường thích hợp; Neo4j `EXPLAIN`/`PROFILE`. Lưu ý `PROFILE` hoặc tracing có thể tạo overhead, vì vậy dùng có chọn lọc.

### Kịch bản benchmark

Giả định 100.000 đơn hàng, mỗi đơn có metadata khoảng 1 KiB và mảng `lineItems` khoảng 7 KiB. So sánh:

| Phương án | Projection | Số dòng/trang | Mục đích |
|---|---|---:|---|
| A | Tất cả trường | 100 | Baseline |
| B | Trường danh sách (≈1 KiB) | 100 | Tách tác động projection |
| C | Trường danh sách (≈1 KiB) | 20 | Tách tác động page size |
| D | Trường danh sách + keyset | 20 | Đo trang sâu, kiểm tra sort/index |

Với mỗi phương án, thu thập p95 latency, byte mỗi response, CPU database, heap và số vòng truy vấn; chạy cả trang đầu và trang sâu. Đảm bảo filter, index, dữ liệu, concurrency và warm-up tương đương. Không suy ra tốc độ chỉ từ tỉ lệ byte; kiểm chứng bằng số đo.

## 13. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| `find()` lấy cả document rồi lọc ở Java | Tốn mạng, bộ nhớ và thời gian giải mã | Projection ngay trong truy vấn |
| `SELECT *` cho danh sách Cassandra | Trả cột lớn không dùng | Liệt kê cột cụ thể |
| `HGETALL` cho một hash rất rộng | Tải toàn bộ field | Dùng `HMGET` hoặc đổi cấu trúc key |
| `RETURN n`/đường đi đầy đủ trong Neo4j | Payload lớn, nhiều object trung gian | `RETURN` các thuộc tính cần thiết |
| Page size lớn theo ý client | Timeout, tăng GC và memory peak | Mặc định và chặn ngưỡng trên server |
| Đọc hết cursor rồi `subList()` | Database và driver vẫn tải quá nhiều | Giới hạn tại database và kiểm soát fetch |
| Sắp xếp chỉ theo timestamp không duy nhất | Trùng/mất bản ghi giữa trang | Thêm khóa phụ duy nhất vào sort và cursor |
| Dùng offset rất sâu | Duyệt bỏ nhiều bản ghi, nhạy với thay đổi | Keyset/paging state phù hợp hệ lưu trữ |
| Projection quá ít gây N+1 | Tăng round-trip | Batch lookup hoặc read model |
| Chỉ nhìn kích thước JSON | Bỏ sót thời gian scan/sort và cost nội bộ | Đo execution plan lẫn API metrics |

## 14. Bài thực hành

**Bối cảnh:** Một endpoint `GET /orders` dùng MongoDB, trả 200 đơn hàng. Mỗi document gồm `_id`, `customerId`, `createdAt`, `status`, `totalAmount`, `lineItems` và `auditTrail`. Giao diện chỉ hiển thị ngày tạo, trạng thái và tổng tiền; người dùng có thể cuộn để xem tiếp.

**Yêu cầu:**

1. Đề xuất `OrderSummaryDto` và projection ở database. Giải thích vì sao cần giữ `_id` và `createdAt` để phân trang dù không hiển thị `_id`.
2. Thiết kế giới hạn trang mặc định 20, tối đa 100 và lấy `pageSize + 1` để tính `hasNext`.
3. Viết điều kiện lấy trang tiếp theo khi sắp xếp `createdAt DESC, _id DESC`, bao gồm trường hợp nhiều đơn cùng timestamp.
4. Đề xuất index phục vụ filter `customerId` và thứ tự trên; kiểm tra bằng execution stats.
5. So sánh p95 latency, response bytes và JVM allocation giữa truy vấn cũ và mới.

**Tiêu chí hoàn thành:** Trang đầu và các trang tiếp theo không vượt quá giới hạn, payload không còn `lineItems`/`auditTrail`, không phát sinh N+1 queries; kết quả được đo với dữ liệu đủ lớn. Khi có ghi đồng thời, mô tả rõ tính nhất quán mong muốn và kiểm tra trường hợp phần tử bị cập nhật/xóa giữa hai lần lấy trang.

## 15. Ghi nhớ khi áp dụng

- Bắt đầu từ **các trường cần hiển thị**, xác định DTO rồi mới viết truy vấn lấy đúng trường.
- Cân đối **số bản ghi × số byte mỗi bản ghi**, không chỉ đếm số field.
- Dùng phân trang ở nguồn dữ liệu, thứ tự xác định và cursor/paging state phù hợp từng hệ NoSQL.
- Chặn page size, tránh N+1, và xem xét index cùng data model khi tối ưu.
- Đo cả độ trễ truy vấn, payload, round-trip và chi phí JVM; chọn cấu hình dựa trên thử nghiệm của chính ứng dụng.
