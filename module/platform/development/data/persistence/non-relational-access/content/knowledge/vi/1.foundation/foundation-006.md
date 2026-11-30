# Khác biệt với truy cập quan hệ về truy vấn, ràng buộc và ranh giới giao dịch

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, mục tiêu không chỉ là biết gọi driver Java để đọc và ghi dữ liệu ở MongoDB, Redis, Cassandra hay Neo4j. Quan trọng hơn là nhận ra khi thay đổi mô hình lưu trữ, **cách đặt câu hỏi với dữ liệu, nơi bảo vệ tính đúng đắn và phạm vi một lần ghi được xem là nguyên tử** cũng thay đổi. Ba khác biệt đó quyết định cấu trúc dữ liệu, API, chỉ mục, xử lý lỗi và khả năng mở rộng của ứng dụng.

Xét một ứng dụng bán hàng cần thực hiện ba thao tác:

1. Hiển thị 20 đơn hàng mới nhất của một khách hàng.
2. Không cho hai tài khoản đăng ký cùng một email.
3. Tạo đơn hàng và trừ tồn kho mà không bán vượt số lượng có sẵn.

Ở cơ sở dữ liệu quan hệ, ta thường bắt đầu từ bảng, khóa ngoại, truy vấn SQL và giao dịch. Với NoSQL, lời giải phụ thuộc vào mô hình **document**, **key-value**, **wide-column** hay **graph**. Không có một bộ quy tắc chung cho tất cả hệ NoSQL: MongoDB và Neo4j đều có giao dịch nhiều bản ghi; Cassandra có cơ chế ghi có điều kiện; Redis có lệnh và script nguyên tử, nhưng mỗi cơ chế có phạm vi và chi phí khác nhau.

## 1. Từ mô hình quan hệ đến mô hình truy cập dữ liệu

### 1.1. Điểm xuất phát của cơ sở dữ liệu quan hệ

Với PostgreSQL hoặc một RDBMS tương đương, một thiết kế thông dụng là:

```sql
CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    email       VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id          BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    created_at  TIMESTAMP NOT NULL,
    status      VARCHAR(30) NOT NULL
);

CREATE INDEX orders_customer_recent_idx
    ON orders (customer_id, created_at DESC);

SELECT o.id, o.created_at, o.status
FROM orders AS o
WHERE o.customer_id = :customer_id
ORDER BY o.created_at DESC
LIMIT 20;
```

`customers` và `orders` là hai thực thể độc lập, nối với nhau bằng khóa ngoại. Truy vấn có thể kết hợp nhiều bảng qua `JOIN`; bộ tối ưu hóa lựa chọn kế hoạch thực thi dựa vào thống kê và chỉ mục. **SQL không đồng nghĩa truy vấn luôn hiệu quả**: vẫn phải xét kế hoạch truy vấn, độ chọn lọc của điều kiện, số hàng phải quét và chi phí `JOIN`/sắp xếp.

Trong NoSQL, ứng dụng thường thiết kế dữ liệu **theo kiểu đọc/ghi thực tế** ngay từ đầu. Một bộ dữ liệu tối ưu cho màn hình “đơn hàng gần đây” có thể không tối ưu cho báo cáo tổng doanh thu, và có khi cần duy trì hai biểu diễn dữ liệu.

### 1.2. Cùng một yêu cầu, bốn cách hỏi khác nhau

| Hệ lưu trữ | Cách tổ chức và truy vấn điển hình | Điều phải quyết định trước |
| --- | --- | --- |
| **Quan hệ** | Bảng, khóa, `SELECT`, `JOIN`, `GROUP BY`; nhiều kiểu truy vấn trên dữ liệu chuẩn hóa | Khóa, quan hệ, chỉ mục và kế hoạch truy vấn |
| **MongoDB (document)** | Document chứa trường/array lồng nhau; `find`, aggregation pipeline, có `$lookup` khi cần | Những trường nào đi cùng một document; chỉ mục cho filter/sort; khi nào cần liên kết document |
| **Redis (key-value)** | Truy cập theo key với `GET`, `HGETALL`, `ZREVRANGE`…; tìm kiếm thứ cấp chỉ có khi chọn cấu trúc/chỉ mục hoặc tính năng phù hợp | Quy ước key, kiểu dữ liệu, TTL, cách tra cứu ngược và dung lượng bộ nhớ |
| **Cassandra (wide-column)** | CQL truy cập chủ yếu theo partition key và clustering columns; mỗi bảng thường phục vụ một access pattern | Partition key, kích thước partition, thứ tự sắp xếp và mức nhân bản dữ liệu |
| **Neo4j (graph)** | Cypher `MATCH` để đi theo quan hệ giữa node; query có thể tìm mẫu đồ thị nhiều bước | Kiểu node/relationship, hướng quan hệ, điểm xuất phát được lập chỉ mục |

**MongoDB:** nếu một đơn hàng thường được đọc cùng các dòng hàng, có thể nhúng `items` vào document đơn hàng:

```javascript
// Minh họa mongo shell
db.orders.createIndex({ customerId: 1, createdAt: -1 });

db.orders.find({ customerId: "u-42" })
         .sort({ createdAt: -1 })
         .limit(20);

// Một document có thể chứa:
// { _id: "o-7", customerId: "u-42", createdAt: ISODate(...),
//   items: [{ sku: "P1", quantity: 2, unitPrice: 120000 }], status: "NEW" }
```

Nhờ dữ liệu liên quan nằm chung document, việc đọc một đơn hàng có thể không cần `JOIN`. Đổi lại, nhúng dữ liệu bị cập nhật riêng rẽ ở nhiều nơi sẽ làm tăng nguy cơ trùng lặp hoặc document lớn quá mức. MongoDB có `$lookup`, vì vậy không nên khẳng định document database “không hỗ trợ join”; cần đánh giá chi phí thực tế của pipeline, chỉ mục và khối lượng dữ liệu.

**Redis:** giỏ hàng có thể nằm dưới key `cart:u-42`, còn danh sách đơn hàng gần đây có thể là một sorted set `recent-orders:u-42` với score là thời điểm tạo đơn. Truy xuất một key rất tiện cho đường đọc xác định, nhưng Redis không tự suy ra cách lọc mọi giỏ hàng theo thuộc tính bất kỳ. Nếu cần tìm kiếm theo trường, phải xây cấu trúc phụ hoặc dùng tính năng lập chỉ mục phù hợp (chẳng hạn Redis Search khi được triển khai).

**Cassandra:** một bảng thiết kế riêng cho màn hình đơn hàng có thể như sau:

```sql
CREATE TABLE orders_by_customer (
    customer_id UUID,
    created_at  TIMESTAMP,
    order_id    UUID,
    status      TEXT,
    total       DECIMAL,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

SELECT order_id, created_at, status, total
FROM orders_by_customer
WHERE customer_id = ?
LIMIT 20;
```

Partition key `customer_id` xác định nhóm dữ liệu, còn `created_at`/`order_id` quyết định thứ tự trong partition. Muốn tìm đơn theo `order_id` mà không biết `customer_id`, thường cần **bảng truy cập khác**, chỉ mục phù hợp hoặc thay đổi thiết kế; không thể mặc định dùng các phép `JOIN` linh hoạt như SQL quan hệ. Nếu một khách hàng tạo quá nhiều đơn hàng, partition có thể phình lớn: cần cân nhắc chia bucket theo thời gian và điều chỉnh đường đọc.

**Neo4j:** khi bài toán cần khám phá chuỗi liên kết, ví dụ khách hàng mua những sản phẩm nào mà bạn bè của họ cũng mua, graph có thể biểu đạt trực tiếp bằng pattern:

```cypher
MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

Tìm 20 đơn mới nhất có thể làm ở cả quan hệ lẫn graph; ưu thế của graph thường rõ hơn khi cần đi qua nhiều mối quan hệ có cấu trúc thay đổi. Với Neo4j, cần lập chỉ mục cho điểm bắt đầu như `User.id`, xem execution plan và tránh mở rộng đồ thị qua quá nhiều cạnh không cần thiết.

### 1.3. Hệ quả với thiết kế ứng dụng Java

Thay vì chọn database theo khẩu hiệu “NoSQL nhanh hơn SQL”, hãy bắt đầu bằng **access patterns**: API nào được gọi, điều kiện lọc nào bắt buộc, kết quả sắp xếp thế nào, tần suất đọc/ghi, độ trễ mục tiêu và dữ liệu tối đa. Sau đó mới lựa chọn driver và cấu trúc lưu trữ.

- JDBC/JPA thường ánh xạ câu truy vấn và giao dịch vào các bảng/quan hệ.
- MongoDB Java Driver hoặc Spring Data MongoDB thao tác với collection, document và aggregation.
- Lettuce/Jedis hoặc Spring Data Redis thao tác với key, hash, list, sorted set và các lệnh nguyên tử.
- Java Driver cho Cassandra thực hiện CQL đã được thiết kế theo partition; prepared statement giúp truyền tham số và tái sử dụng truy vấn.
- Neo4j Java Driver hoặc Spring Data Neo4j thao tác với Cypher và transaction trên đồ thị.

Driver **không thể bù** cho một khóa phân vùng sai, một chỉ mục thiếu hoặc kiểu truy vấn đi ngược mô hình dữ liệu. Ví dụ đoạn Java sau thể hiện rõ điều kiện lọc và sắp xếp cần được hỗ trợ bởi chỉ mục MongoDB `(customerId, createdAt DESC)`:

```java
// Ví dụ rút gọn với MongoDB Java Sync Driver; giả sử db đã được khởi tạo.
var collection = db.getCollection("orders");
var recentOrders = collection
        .find(com.mongodb.client.model.Filters.eq("customerId", customerId))
        .sort(com.mongodb.client.model.Sorts.descending("createdAt"))
        .limit(20)
        .into(new java.util.ArrayList<org.bson.Document>());
```

Việc giới hạn kết quả và đóng cursor/session/connection đúng cách vẫn quan trọng. Ứng dụng production còn phải đặt timeout, cơ chế retry theo loại lỗi, mức nhất quán và số lượng kết nối phù hợp.

## 2. Ràng buộc dữ liệu: ai chịu trách nhiệm giữ dữ liệu đúng?

“Schema linh hoạt” **không có nghĩa** “dữ liệu không cần quy tắc”. Ví dụ tính duy nhất của email, số lượng hàng không âm, tham chiếu đến khách hàng có tồn tại hay không và trạng thái đơn hàng hợp lệ đều là **bất biến nghiệp vụ** cần được giữ đúng khi nhiều request xử lý đồng thời.

Trong RDBMS, ta thường khai báo `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`, `NOT NULL`; database thực thi khi ghi. Trong NoSQL, các ràng buộc có thể nằm ở **cấu trúc khóa/document, chỉ mục duy nhất, schema validation, ghi có điều kiện, giao dịch**, hoặc ở tầng ứng dụng. Phải biết cụ thể loại ràng buộc nào được hệ lưu trữ thực thi.

| Ràng buộc cần bảo vệ | Quan hệ | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- | --- |
| **ID duy nhất** | Primary key/unique index | `_id` duy nhất, unique index trên trường khác khi khai báo | Tên key duy nhất; `SET ... NX` để chỉ tạo nếu chưa tồn tại | Primary key xác định hàng; `IF NOT EXISTS` cho ghi có điều kiện | Uniqueness constraint cho property theo label/type được cấu hình |
| **Kiểu/định dạng dữ liệu** | Kiểu cột, `CHECK`, `NOT NULL` | BSON + collection schema validation tùy chọn | Phần lớn do ứng dụng và lựa chọn kiểu cấu trúc đảm bảo | Kiểu cột CQL; quy tắc nghiệp vụ bổ sung tại ứng dụng | Kiểu property và các constraint được hỗ trợ theo phiên bản/edition |
| **Tham chiếu hợp lệ** | Foreign key | Không có foreign key quan hệ tự động giữa hai collection; thường kiểm tra trong ứng dụng/giao dịch | Không có foreign key; cần tự quản lý key tham chiếu | Không có foreign key giữa các bảng | Relationship nối các node tồn tại; các quy tắc miền bổ sung cần kiểm tra |
| **Quy tắc liên bản ghi** | `CHECK` cho một hàng, trigger/giao dịch/logic SQL cho quy tắc rộng hơn | Có thể cần transaction nếu quy tắc trải trên nhiều document | Script, chức năng giao dịch phù hợp hoặc phối hợp ở ứng dụng | Thiết kế partition, LWT trong phạm vi thích hợp, hoặc phối hợp ứng dụng | Transaction + constraint/logic nghiệp vụ |

### 2.1. Ví dụ: email duy nhất dưới tải đồng thời

Hai luồng đồng thời cùng chạy `findByEmail(email)` rồi mới `insert` có thể **đều thấy chưa có email**. Kiểm tra trước trong Java không đủ để đảm bảo duy nhất.

Với PostgreSQL, một unique constraint trên `customers.email` sẽ chặn lần ghi trùng. Với MongoDB, nên tạo **unique index** cho trường email chuẩn hóa theo quy tắc nghiệp vụ, ví dụ:

```javascript
db.users.createIndex({ normalizedEmail: 1 }, { unique: true });
```

Sau đó ứng dụng xử lý lỗi duplicate key như xung đột nghiệp vụ. Chuẩn hóa chữ hoa/chữ thường, khoảng trắng và chính sách email phải thống nhất trước khi lập chỉ mục. Unique index trên một trường chỉ đúng theo giá trị được lưu và các quy tắc so sánh/collation đã chọn; nếu có tài khoản xóa mềm hoặc nhiều tenant, có thể cần **compound/partial unique index** theo chính sách cụ thể.

Với Redis, lệnh `SET email-owner:<email> <userId> NX` chỉ gán key khi chưa tồn tại, nên thao tác kiểm tra-và-tạo tại **một key** là nguyên tử. Tuy nhiên, tạo key ánh xạ email rồi tạo hồ sơ người dùng dưới key khác đã thành quy trình nhiều bước: phải xử lý trường hợp một bước thành công, bước sau thất bại, TTL hết hạn hoặc failover. Redis không mặc nhiên cho ta unique constraint trên toàn bộ hồ sơ theo mọi field.

Với Cassandra, `INSERT ... IF NOT EXISTS` là một dạng **lightweight transaction (LWT)** cho ghi có điều kiện, nhưng điều kiện đó áp dụng cho khóa/partition được chọn và có chi phí đồng thuận; nó không biến mọi phép kiểm tra trên bảng thành unique index toàn cục. Nếu muốn email là khóa duy nhất, cần thiết kế bảng/partition tra cứu theo email và luồng tạo người dùng để không xảy ra hai nguồn sự thật mâu thuẫn.

Với Neo4j, uniqueness constraint có thể bảo vệ `User.email` nếu được khai báo. Việc liên kết một `User` với `Order` qua relationship là một phần của mô hình graph; các quy tắc như “mỗi đơn chỉ thuộc một người mua” vẫn cần thiết kế constraint/transaction/logic phù hợp.

### 2.2. Không biến validation thành lời hứa về tính nhất quán

Kiểm tra ở DTO, Bean Validation (`@NotBlank`, `@Positive`), service hay API giúp trả lỗi dễ hiểu, nhưng **không thay thế** ràng buộc cuối cùng tại nơi ghi dữ liệu khi có cạnh tranh đồng thời. Một quy tắc cần bảo đảm tuyệt đối phải có cơ chế thực thi nguyên tử, hoặc được mô tả là quy tắc **nhất quán cuối cùng** với cách phát hiện và sửa lệch.

Ví dụ `quantity >= 0` cần được kiểm tra ngay trong thao tác trừ kho có điều kiện; không chỉ đọc tồn kho rồi trừ sau. `FOREIGN KEY` cũng không tự xuất hiện khi chuyển dữ liệu từ SQL sang MongoDB hoặc Cassandra, nên cần chính sách xử lý tham chiếu mồ côi, xóa dữ liệu và đồng bộ bản sao.

## 3. Ranh giới giao dịch: nguyên tử đến đâu?

**Giao dịch** không chỉ là “gọi nhiều lệnh trong một hàm Java”. Nó cần trả lời ba câu hỏi: các thay đổi nào cùng thành công hoặc cùng thất bại; các phiên xử lý đồng thời nhìn thấy trạng thái gì; và sau crash/failover hệ lưu trữ bảo đảm điều gì. Khái niệm **atomicity**, **isolation**, **durability** và **consistency** phải được đánh giá theo cấu hình cùng phạm vi cụ thể.

### 3.1. Một lần thanh toán, nhiều thay đổi

Tình huống: tạo `orders`, thêm `order_items` và trừ `inventory.available`. Nếu tất cả dữ liệu nằm trong cùng RDBMS, thường đặt chúng trong **một transaction**:

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
-- Bắt buộc kiểm tra số hàng đã UPDATE = 1; nếu bằng 0 thì ROLLBACK.

INSERT INTO orders (id, customer_id, created_at, status)
VALUES (:order_id, :customer_id, CURRENT_TIMESTAMP, 'CREATED');

INSERT INTO order_items (order_id, sku, quantity)
VALUES (:order_id, :sku, :quantity);

COMMIT;
```

Đây là ví dụ khái niệm; mã thật cần kiểm tra số dòng cập nhật, xử lý exception, rollback và mức cô lập thích hợp. `UPDATE ... WHERE available >= ...` gom **kiểm tra và thay đổi** vào một câu lệnh để tránh mất cập nhật. Với nhiều SKU, cần xác định thứ tự khóa, xử lý deadlock/retry và điều kiện hết hàng.

Ranh giới này chỉ gồm **dữ liệu do cùng database transaction quản lý**. Gọi dịch vụ thanh toán bên ngoài, gửi email hay publish message không tự rollback khi transaction SQL thất bại.

### 3.2. Ranh giới thực tế ở từng hệ NoSQL

| Hệ | Phạm vi nguyên tử/giao dịch thường dùng | Giới hạn cần nhớ |
| --- | --- | --- |
| **MongoDB** | Một thao tác sửa **một document** là nguyên tử; hỗ trợ transaction nhiều document/collection khi deployment hỗ trợ | Transaction nhiều document có chi phí, giới hạn tài nguyên và retry; thiết kế nhúng theo aggregate giúp nhiều thay đổi cùng ở một document |
| **Redis** | Một lệnh nguyên tử; Lua script/Redis Function thực thi nguyên tử trên những key hợp lệ; `MULTI/EXEC` thực hiện chuỗi lệnh không bị chen giữa | `MULTI/EXEC` **không rollback** các lệnh đã chạy khi một lệnh báo lỗi thực thi; với Redis Cluster, thao tác nhiều key bị ràng buộc bởi hash slot; độ bền còn phụ thuộc persistence/replication |
| **Cassandra** | Ghi theo primary key; LWT hỗ trợ so sánh-và-ghi có điều kiện; `BATCH` phối hợp nhóm mutation | `BATCH` **không phải** transaction quan hệ có isolation/rollback tổng quát; có thể quan sát trạng thái trung gian và phải xét partition/consistency level |
| **Neo4j** | Transaction ACID cho nhiều thay đổi node và relationship trong graph database | Phạm vi giao dịch trong database; ghi sang Redis, Kafka hoặc API bên ngoài vẫn cần điều phối riêng |
| **RDBMS** | Transaction nhiều bảng/hàng với ACID, constraint và mức cô lập có thể cấu hình | Không bảo đảm nguyên tử cùng hệ ngoài database; isolation mặc định và hiện tượng cạnh tranh tùy RDBMS/cấu hình |

**MongoDB:** lưu `order` và toàn bộ `items` trong một document cho phép cập nhật trạng thái đơn cùng các thông tin nhúng một cách nguyên tử. Nhưng `inventory` ở document khác hoặc `account.balance` ở collection khác thì **không cùng phạm vi** một thao tác document. Có thể dùng multi-document transaction, song cần cân nhắc contention, timeout, retry và cấu hình cluster. Nếu cần vừa đặt đơn vừa trừ kho chính xác, không thể chỉ gọi hai `updateOne()` độc lập rồi mặc định chúng là một giao dịch.

**Redis:** `DECRBY stock:P1 2` tự nó nguyên tử nhưng **không ngăn số dư âm**. Có thể viết Lua script đọc tồn kho, kiểm tra đủ hàng rồi trừ trong cùng lần thực thi trên Redis; nếu đồng thời phải cập nhật một key khác, cần xét phạm vi script và hash slot. `WATCH` + `MULTI/EXEC` hỗ trợ kiểm soát cạnh tranh kiểu optimistic, nhưng ứng dụng phải retry khi transaction bị hủy do key bị sửa. Cần phân biệt **nguyên tử khi thực thi** với **độ bền sau mất điện hoặc failover**.

**Cassandra:** dữ liệu `orders_by_customer` và `orders_by_id` có thể là hai bản sao theo hai cách đọc. Một `BATCH` không biến toàn bộ các bản sao và quy trình cấp phát kho thành transaction cô lập kiểu RDBMS. LWT có thể hữu ích cho “chỉ đặt chỗ nếu trạng thái hiện tại còn hợp lệ”, nhưng thiết kế phải giới hạn rõ khóa/partition chứa bất biến cần bảo vệ. Consistency level của thao tác đọc/ghi tác động đến khả năng nhìn thấy dữ liệu, **không tự tạo foreign key hay transaction xuyên nhiều aggregate**.

**Neo4j:** có thể tạo node `Order`, relationship `PLACED` và cập nhật trạng thái các node liên quan trong cùng transaction ACID. Đây là ví dụ cho thấy nhận định “mọi NoSQL đều không có transaction” là sai. Dù vậy, transaction Neo4j không bao trùm bước ghi thêm cache Redis hoặc gọi hệ thống thanh toán.

### 3.3. Tính nhất quán và ranh giới giao dịch là hai câu hỏi khác nhau

“Một thao tác nguyên tử” không đồng nghĩa “mọi client luôn đọc thấy dữ liệu mới nhất”, nhất là khi có replication, cache hoặc nhiều vùng địa lý. Các hệ hỗ trợ các mức hoặc cơ chế nhất quán khác nhau:

- MongoDB có `readConcern`, `writeConcern` và các lựa chọn session/read preference cần được thiết kế cùng yêu cầu đọc sau ghi.
- Redis thường có sao chép primary-replica bất đồng bộ; đọc từ replica hoặc failover có thể ảnh hưởng dữ liệu quan sát được và độ bền.
- Cassandra cho chọn consistency level cho từng đọc/ghi; các lựa chọn như quorum cần hiểu cùng replication factor, topology và quá trình sửa chữa dữ liệu.
- Neo4j hỗ trợ transaction cho graph và cơ chế triển khai cluster; ứng dụng cần dùng đúng session/transaction/bookmark và chính sách routing nếu cần đọc theo sau ghi.

Chọn mức nhất quán phải bám **bất biến nghiệp vụ**. Trang “đề xuất sản phẩm gần đây” có thể chấp nhận trễ vài giây; thao tác “mỗi sản phẩm chỉ được bán khi còn hàng” cần một cơ chế cạnh tranh rõ ràng tại nguồn dữ liệu có thẩm quyền.

## 4. Ví dụ thiết kế: luồng đặt hàng không bán vượt kho

Giả sử kiến trúc sử dụng MongoDB để lưu đơn hàng, Redis để lưu giỏ hàng và Cassandra để phục vụ báo cáo đọc lớn. Giỏ hàng có thể mất hiệu lực hoặc được xây dựng lại; nhưng tồn kho đã xác nhận và trạng thái đơn cần quy tắc chặt hơn.

```text
Client
   |
   v
Java CheckoutService
   |-- (1) đọc cart theo key trên Redis
   |-- (2) yêu cầu giữ/trừ tồn kho tại nguồn có thẩm quyền
   |-- (3) tạo đơn hàng với idempotency key, lưu trạng thái
   |-- (4) phát sự kiện OrderCreated qua outbox/relay
   +-- (5) cập nhật orders_by_customer trên Cassandra để phục vụ đọc
```

Sơ đồ cho thấy **mỗi mũi ghi có thể thuộc một ranh giới giao dịch khác nhau**. Không có transaction ACID tự động chạy qua MongoDB + Redis + Cassandra. Quy tắc cần xác định trước là: trạng thái nào được coi là đơn đã nhận, khi nào kho bị giữ, giữ bao lâu, lỗi giữa bước (2) và (3) được phục hồi thế nào, và bước nào được phép lặp lại.

Một phương án thực tế là chọn **một hệ có thẩm quyền cho tồn kho và đặt chỗ**. Thực hiện kiểm tra đủ hàng và giữ hàng trong cùng đơn vị nguyên tử của hệ đó; mỗi yêu cầu checkout mang một `idempotencyKey` duy nhất. Ghi kết quả vào trạng thái bền vững và dùng sự kiện có khả năng phát lại để cập nhật các mô hình đọc. Nếu tạo đơn thất bại sau khi giữ kho, cần bước **bù trừ có kiểm soát** hoặc cơ chế hết hạn giữ kho. Nếu sự kiện gửi trùng, consumer phải xử lý idempotent dựa trên `eventId`/phiên bản dữ liệu.

Khi dữ liệu đơn, tồn kho và outbox đều được lưu trong **cùng** MongoDB deployment và cùng transaction hợp lệ, có thể cân nhắc transaction nhiều document để gom các thay đổi nội bộ. Với kiến trúc đa hệ, saga/outbox và idempotency giải quyết phối hợp; chúng **không tạo ra** một commit toàn cục tức thời. Các chỉ số cần giám sát gồm đơn ở trạng thái chờ quá lâu, số lần retry, bản sao đọc bị trễ, giữ kho hết hạn và sự kiện chưa được xử lý.

## 5. Chọn ranh giới theo aggregate và access pattern

Trong thiết kế hướng document, **aggregate** có thể hiểu là cụm dữ liệu phải được thay đổi và bảo vệ bất biến cùng nhau. Việc nhúng `order.items` vào `order` thường hợp lý khi các dòng hàng luôn thuộc một đơn, được đọc cùng nhau và không cần cập nhật độc lập khắp hệ thống. Ngược lại, nhúng `product.stock` vào từng đơn hàng sẽ tạo nhiều bản sao tồn kho và khó giữ đúng khi nhiều khách đặt cùng một SKU.

Các quyết định cần ghi lại trước khi viết repository/DAO Java:

| Câu hỏi thiết kế | Vì sao ảnh hưởng trực tiếp đến code |
| --- | --- |
| Các truy vấn chủ đạo là gì? | Quyết định compound index, key Redis, partition key Cassandra, hướng relationship trong Neo4j |
| Bất biến nào bắt buộc đúng ngay sau khi ghi? | Quyết định unique constraint, conditional write, Lua/LWT hay database transaction |
| Một thao tác nghiệp vụ sửa bao nhiêu document/key/partition/node? | Cho biết phạm vi nguyên tử sẵn có đã đủ chưa |
| Có bao nhiêu bản sao của cùng thông tin? | Quyết định cách phát sự kiện, thứ tự cập nhật, version và phát hiện lệch |
| Có chấp nhận đọc dữ liệu cũ không? | Quyết định read/write concern, consistency level, cache invalidation và UX |
| Khi timeout, có thể lặp lại thao tác an toàn không? | Quyết định idempotency key, deduplication, xử lý kết quả không xác định và retry |

Đặc biệt, **timeout không chứng minh thao tác đã thất bại**: server có thể đã ghi thành công nhưng response bị mất. Vì vậy một lệnh như “trừ kho thêm 2” rất nguy hiểm nếu client retry không có bảo vệ. Gắn `requestId` ổn định, dùng điều kiện theo phiên bản hoặc lưu kết quả theo idempotency key giúp hệ xử lý lại an toàn hơn. Với transaction có cơ chế retry của driver, cũng phải kiểm tra điều kiện idempotent đối với các side effect bên ngoài transaction.

## 6. Đánh đổi thực tế và những nhận định cần tránh

**“NoSQL không hỗ trợ `JOIN`”** là quá rộng: MongoDB có `$lookup`; Neo4j truy vấn liên kết là năng lực cốt lõi; Cassandra chủ yếu hướng truy vấn theo khóa. Câu hỏi đúng là truy vấn liên kết đó có được hệ và mô hình dữ liệu hỗ trợ hiệu quả hay không.

**“NoSQL không có schema hoặc constraint”** cũng sai: MongoDB hỗ trợ schema validation và unique index; Cassandra có schema CQL và primary key; Neo4j có schema constraints. Khả năng diễn đạt ràng buộc và phạm vi thực thi khác với RDBMS, đặc biệt với foreign key và quy tắc liên nhiều bản ghi.

**“NoSQL chỉ eventual consistency, SQL luôn strong consistency”** không đúng cho mọi cấu hình. Replication, mức đọc/ghi, mức cô lập và cách dùng cache đều ảnh hưởng đến điều client thấy. Cần đọc cam kết của hệ đang dùng và kiểm thử với topology thật.

**“Dùng transaction là giải quyết xong mọi lỗi”** bỏ qua thanh toán ngoài hệ, message broker, timeout, retry và trạng thái chưa biết. Ngay trong RDBMS, thiết kế transaction dài cũng gây giữ khóa và giảm throughput. Nên thu hẹp transaction vào bất biến cần bảo vệ và thiết kế cơ chế phục hồi cho phần còn lại.

**“Nhân bản dữ liệu giúp đọc nhanh mà không có giá”** bỏ qua chi phí ghi, dung lượng, xử lý sự kiện trễ và các bản sao lệch nhau. MongoDB embedding, bảng theo truy vấn của Cassandra và projection Redis đều cần chiến lược cập nhật, đồng bộ và tái xây dựng.

## 7. Vận dụng khi triển khai bằng Java

Trước khi viết `Repository`, `Dao` hay `Service`, hãy mô tả từng thao tác bằng bộ bốn **truy vấn – ràng buộc – ranh giới nguyên tử – xử lý lỗi**. Ví dụ đối với `placeOrder(customerId, items, requestId)`:

1. **Truy vấn:** đọc cart theo key, đọc giá/tồn kho theo SKU, ghi đơn và cho phép tra cứu đơn theo `orderId` cũng như theo `customerId`.
2. **Ràng buộc:** `requestId` không được tạo hai đơn; số lượng phải dương; kho không được âm; mỗi đơn phải có trạng thái hợp lệ.
3. **Ranh giới nguyên tử:** quy định hệ nào giữ kho và điều kiện cập nhật nguyên tử; nếu dùng nhiều hệ thì xác định trạng thái trung gian và hành động bù trừ.
4. **Lỗi:** phân loại duplicate key, conflict/conditional write thất bại, timeout, mất kết nối và trạng thái commit không chắc chắn; retry với backoff chỉ khi thao tác có thể lặp lại an toàn.

Khi kiểm thử tích hợp, cần có tình huống **hai request đồng thời đặt SKU còn đúng một sản phẩm**, service crash giữa các bước, retry cùng `requestId`, replica đọc chậm và consumer nhận sự kiện hai lần. Kết quả mong đợi không chỉ là API trả mã HTTP đúng, mà còn là **bất biến nghiệp vụ được giữ**, các trạng thái treo có thể phục hồi và mọi bản sao cuối cùng hội tụ theo chính sách đã công bố.

Từ góc nhìn kỹ thuật, cơ sở dữ liệu quan hệ thường cho một bộ công cụ thống nhất để truy vấn liên kết, khai báo ràng buộc và giao dịch nhiều hàng/bảng. Truy cập NoSQL mở ra các mô hình đọc/ghi chuyên biệt và khả năng mở rộng phù hợp từng bài toán, nhưng buộc ứng dụng Java phải mô tả rõ hơn **đường truy vấn, nơi dữ liệu có thẩm quyền và phạm vi giao dịch thực sự được bảo đảm**. Đó là cơ sở để quyết định có nên dùng một hệ hay phối hợp MongoDB, Redis, Cassandra và Neo4j trong cùng kiến trúc.
