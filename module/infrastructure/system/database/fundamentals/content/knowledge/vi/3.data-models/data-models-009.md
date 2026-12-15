# SQL và NoSQL: phân loại mô hình, khả năng truy vấn và các ngộ nhận

Khi thiết kế cơ sở dữ liệu cho một sản phẩm, câu hỏi “nên dùng SQL hay NoSQL?” xuất hiện rất sớm. Cách đặt câu hỏi này hữu ích để mở đầu thảo luận, nhưng dễ dẫn tới quyết định sai nếu coi **SQL** và **NoSQL** là hai loại công nghệ có những đặc điểm tuyệt đối đối lập nhau.

**SQL (Structured Query Language)** là một **ngôn ngữ** để định nghĩa, truy vấn và thao tác dữ liệu, thường gắn với cơ sở dữ liệu quan hệ. **NoSQL** là tên gọi rộng cho nhiều **hệ quản trị và mô hình dữ liệu** ngoài mô hình bảng quan hệ truyền thống (thường được diễn giải là *Not Only SQL*). Một hệ NoSQL vẫn có thể hỗ trợ ngôn ngữ tương tự SQL; một RDBMS vẫn có thể lưu JSON, cung cấp khả năng tìm kiếm hoặc triển khai phân tán.

Bài này thuộc phần **Các mô hình dữ liệu** của module **DATABASE_FUNDAMENTALS**. Mục đích là hiểu cách phân loại hệ quản trị theo mô hình, cách mô hình tác động tới truy vấn, ràng buộc và vận hành, từ đó có cơ sở lựa chọn công nghệ cho từng yêu cầu thực tế.

## 1. Nhận diện đúng các lớp khái niệm

Một hệ thống lưu trữ dữ liệu có thể được xem qua những lớp khác nhau:

| Lớp cần phân biệt | Câu hỏi | Ví dụ |
|---|---|---|
| **Mô hình dữ liệu** | Dữ liệu được tổ chức và liên kết về mặt logic như thế nào? | Quan hệ, tài liệu, key–value, đồ thị, wide-column |
| **Ngôn ngữ / API truy vấn** | Ứng dụng dùng cách nào để đọc và ghi? | SQL, MongoDB Query API, Redis commands, Cypher, CQL |
| **Cơ chế bảo đảm dữ liệu** | Hệ thống thực thi những quy tắc nhất quán, ràng buộc, giao dịch nào? | Khóa ngoại, tính duy nhất, giao dịch ACID, mức nhất quán |
| **Kiến trúc triển khai** | Dữ liệu được lưu và phân phối trên hạ tầng ra sao? | Một máy chủ, primary–replica, phân mảnh (*sharding*), cụm phân tán |
| **Tối ưu cho tải công việc** | Hệ thống hiệu quả với những cách truy cập nào? | Truy vấn kết hợp, tra khóa, ghi chuỗi sự kiện, duyệt quan hệ |

Các lớp này liên quan nhưng không thay thế cho nhau. Ví dụ, **RDBMS** (Relational Database Management System) là hệ quản trị dựa trên **mô hình quan hệ** và thường sử dụng **SQL**. Một cơ sở dữ liệu tài liệu có thể cung cấp truy vấn mạnh và giao dịch, nhưng mô hình dữ liệu và cách thiết kế truy cập vẫn khác cơ sở dữ liệu quan hệ.

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ và mẫu truy cập"] --> B{"Chọn mô hình dữ liệu phù hợp"}
    B --> C["Quan hệ"]
    B --> D["Tài liệu"]
    B --> E["Key–value"]
    B --> F["Wide-column"]
    B --> G["Đồ thị"]
    C --> H["Ngôn ngữ / API truy vấn"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Ràng buộc, giao dịch, chỉ mục, phân phối, vận hành"]
```

**Lưu ý:** hình trên là các bước tư duy, không phải quy trình cứng. Trong thực tế, mẫu truy cập, ngân sách vận hành, hệ sinh thái kỹ thuật và yêu cầu nhất quán cùng tác động đến lựa chọn mô hình.

## 2. Các nhóm mô hình dữ liệu thường gặp

| Mô hình | Cách tổ chức dữ liệu | Mẫu truy cập thường phù hợp | Ví dụ hệ quản trị |
|---|---|---|---|
| **Quan hệ (relational)** | Bảng, hàng, cột; quan hệ logic qua khóa | Lọc, `JOIN`, tổng hợp, truy vấn đa dạng, giao dịch liên bảng | PostgreSQL, MySQL, SQL Server, SQLite |
| **Key–value** | Khóa định danh ánh xạ tới giá trị | Đọc/ghi theo khóa, bộ đếm, cache, phiên làm việc | Redis, Aerospike |
| **Tài liệu (document)** | Tài liệu JSON/BSON hoặc cấu trúc tương tự; có thể lồng đối tượng, mảng | Lấy/cập nhật một thực thể tổng hợp, lọc theo trường, tổng hợp tài liệu | MongoDB, Couchbase |
| **Wide-column / column-family** | Hàng phân nhóm theo khóa phân vùng, cột có thể thay đổi; thiết kế gắn với truy vấn | Đọc/ghi theo khóa phân vùng, chuỗi sự kiện lớn, tải ghi phân tán | Apache Cassandra, ScyllaDB |
| **Đồ thị (graph)** | Đỉnh, cạnh và thuộc tính của chúng | Duyệt nhiều bước quan hệ, tìm đường đi, mạng lưới liên kết | Neo4j, Amazon Neptune |

### 2.1. Quan hệ: cấu trúc và liên kết được mô tả rõ

Trong mô hình quan hệ, thực thể như `customers` và `orders` thường được lưu ở các bảng riêng. Khóa chính định danh bản ghi; khóa ngoại diễn đạt tham chiếu hợp lệ giữa các bảng. SQL hỗ trợ các phép lọc, nối, nhóm, sắp xếp và thao tác dữ liệu.

**Điểm mạnh thường gặp:** lược đồ rõ, ràng buộc toàn vẹn được thực thi tập trung, truy vấn linh hoạt và giao dịch nhiều bảng. **Chi phí cần cân nhắc:** thiết kế bảng, di trú lược đồ, chỉ mục, truy vấn nhiều phép nối và phân phối dữ liệu trên nhiều nút có thể trở nên phức tạp khi tải hoặc quy mô tăng.

### 2.2. Key–value: tối ưu theo khóa truy cập

Một khóa như `session:abc123` có thể ánh xạ tới dữ liệu phiên đăng nhập. Ứng dụng biết khóa thì tra cứu nhanh theo cơ chế của hệ quản trị. Tuy nhiên, nếu cần tìm “mọi phiên đến từ một thành phố” mà dữ liệu chỉ được lưu theo khóa phiên, ứng dụng thường phải bổ sung chỉ mục, cấu trúc phụ hoặc chuyển một phần truy vấn sang hệ khác.

Không nên suy ra rằng **mọi hệ key–value chỉ hỗ trợ hai lệnh GET/SET**. Tập lệnh, kiểu dữ liệu, truy vấn phụ và mức bền vững thực tế phụ thuộc từng sản phẩm.

### 2.3. Tài liệu: lưu một thực thể cùng dữ liệu liên quan

Một tài liệu khách hàng có thể lồng địa chỉ và danh sách đơn hàng. Cách này hữu ích khi các phần dữ liệu thường được đọc cùng nhau. Nếu danh sách đơn hàng tăng không giới hạn, bị cập nhật độc lập hoặc nhiều bộ phận cùng sử dụng, **tham chiếu giữa các tài liệu hoặc tách collection** có thể phù hợp hơn lồng tất cả vào một tài liệu.

“Tài liệu” không đồng nghĩa với “không có cấu trúc”: nhiều cơ sở dữ liệu tài liệu hỗ trợ chỉ mục, xác thực cấu trúc (*schema validation*), quy tắc duy nhất và các dạng giao dịch.

### 2.4. Wide-column: tổ chức theo phân vùng và truy vấn dự kiến

Ở nhiều hệ wide-column, **khóa phân vùng (partition key)** quyết định dữ liệu thuộc phân vùng nào, còn **clustering key** tổ chức dữ liệu bên trong phân vùng. Thiết kế thường xuất phát từ câu hỏi đã biết trước: “Lấy các đơn hàng gần nhất của một khách hàng”.

Suy nghĩ theo truy vấn quan trọng ở đây: tạo bảng thuận tiện cho một mẫu truy cập thường không đồng nghĩa với khả năng `JOIN` hay truy vấn bất kỳ cột nào giống RDBMS. Tên gọi *wide-column* cũng **không đồng nghĩa** với cơ sở dữ liệu phân tích lưu trữ theo cột (*columnar analytics database*); đó là những khái niệm kiến trúc khác nhau.

### 2.5. Đồ thị: quan hệ là đối tượng truy vấn trực tiếp

Mô hình đồ thị biểu diễn người dùng, sản phẩm hoặc tổ chức bằng **đỉnh (node/vertex)** và biểu diễn “mua”, “theo dõi”, “thuộc về” bằng **cạnh (edge)**. Nó hữu ích khi cần duyệt nhiều bước như “bạn của bạn”, đường đi ngắn hoặc phân tích mạng lưới.

Một RDBMS vẫn có thể lưu cạnh ở bảng quan hệ và truy vấn đồ thị bằng SQL, kể cả với truy vấn đệ quy trong hệ hỗ trợ. Chọn cơ sở dữ liệu đồ thị khi cách biểu diễn và khả năng duyệt quan hệ thường xuyên mang lại lợi ích rõ rệt.

### Những nhãn khác không phải luôn là mô hình độc lập

Cơ sở dữ liệu **time-series** tối ưu dữ liệu có dấu thời gian; hệ **search** tối ưu tìm kiếm toàn văn; **vector database** tối ưu tìm kiếm tương đồng theo vector; **data warehouse** tối ưu truy vấn phân tích. Các nhãn này chủ yếu nói về **tải công việc, chỉ mục hoặc kiến trúc**, có thể giao thoa với quan hệ, tài liệu hay nhiều mô hình khác. Hệ **multi-model** có thể cung cấp nhiều cách tổ chức và truy vấn trên cùng một sản phẩm.

## 3. Một bài toán, nhiều cách biểu diễn dữ liệu

Xét hệ thống bán hàng đơn giản:

- Khách hàng An (`C01`) có hai đơn: `O101` đã thanh toán 500.000 đồng và `O102` chưa thanh toán 200.000 đồng.
- Khách hàng Bình (`C02`) có đơn `O103` đã thanh toán 300.000 đồng.
- Khách hàng Chi (`C03`) chưa có đơn.
- Nghiệp vụ cần tìm đơn đã thanh toán theo khách hàng và tính tổng doanh thu.

Ba yêu cầu truy vấn minh họa:

1. **Q1:** Tìm các đơn đã thanh toán của An.
2. **Q2:** Tính tổng tiền đã thanh toán của từng khách hàng, kể cả người chưa có đơn.
3. **Q3:** Bảo đảm không có đơn hàng tham chiếu đến khách hàng không tồn tại.

Các mô hình khác nhau thể hiện và giải quyết yêu cầu này bằng cách khác nhau.

### 3.1. Mô hình quan hệ và SQL

Sử dụng các bảng tách biệt (cú pháp minh họa gần với PostgreSQL):

```sql
CREATE TABLE customers (
    customer_id VARCHAR(16) PRIMARY KEY,
    full_name   VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id     VARCHAR(16) PRIMARY KEY,
    customer_id  VARCHAR(16) NOT NULL
                 REFERENCES customers(customer_id),
    total_amount NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    status       VARCHAR(12) NOT NULL
                 CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

INSERT INTO customers (customer_id, full_name)
VALUES ('C01', 'An'), ('C02', 'Bình'), ('C03', 'Chi');

INSERT INTO orders (order_id, customer_id, total_amount, status)
VALUES
    ('O101', 'C01', 500000, 'PAID'),
    ('O102', 'C01', 200000, 'NEW'),
    ('O103', 'C02', 300000, 'PAID');
```

Để trả lời **Q1**, sử dụng `WHERE` kết hợp `JOIN`:

```sql
SELECT o.order_id, c.full_name, o.total_amount
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id = 'C01'
  AND o.status = 'PAID'
ORDER BY o.order_id;
```

Kết quả: `O101 | An | 500000`.

Để trả lời **Q2**, sử dụng `LEFT JOIN` và tổng hợp:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count,
    COALESCE(SUM(o.total_amount), 0) AS paid_total
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

| Khách hàng | Số đơn đã thanh toán | Tổng tiền đã thanh toán |
|---|---:|---:|
| An | 1 | 500000 |
| Bình | 1 | 300000 |
| Chi | 0 | 0 |

`LEFT JOIN` giữ cả Chi. Điều kiện `status = 'PAID'` đặt trong `ON` để khách hàng không có đơn thanh toán không bị loại khỏi kết quả. `COUNT(o.order_id)` đếm các đơn có mã, còn `COALESCE` chuyển kết quả `SUM` rỗng thành 0.

Với **Q3**, `FOREIGN KEY` cho phép RDBMS từ chối đơn hàng trỏ tới khách hàng không tồn tại. Ràng buộc này được thực thi bởi hệ quản trị, độc lập với việc dữ liệu được ghi từ giao diện nào. Nếu yêu cầu một nhóm thay đổi phải chốt cùng nhau, dùng giao dịch qua `BEGIN`/`COMMIT` (cú pháp cụ thể tùy hệ).

### 3.2. Mô hình tài liệu: đọc dữ liệu đã được lồng

Ví dụ một tài liệu khách hàng, biểu diễn bằng JSON:

```json
{
  "_id": "C01",
  "fullName": "An",
  "orders": [
    { "orderId": "O101", "status": "PAID", "totalAmount": 500000 },
    { "orderId": "O102", "status": "NEW",  "totalAmount": 200000 }
  ]
}
```

Nếu mỗi khách hàng là một tài liệu và đơn hàng được lồng trong mảng `orders`, có thể lấy thông tin An trong **một lần đọc tài liệu**. Ví dụ cú pháp MongoDB:

```javascript
db.customers.findOne(
  { _id: "C01" },
  { fullName: 1, orders: 1 }
);
```

Muốn lấy riêng các đơn đã thanh toán và tính tổng **Q1/Q2** có thể sử dụng *aggregation pipeline*; ví dụ tính tổng cho An:

```javascript
db.customers.aggregate([
  { $match: { _id: "C01" } },
  { $unwind: "$orders" },
  { $match: { "orders.status": "PAID" } },
  {
    $group: {
      _id: "$_id",
      paidOrderCount: { $sum: 1 },
      paidTotal: { $sum: "$orders.totalAmount" }
    }
  }
]);
```

Kết quả cho An: `{ _id: "C01", paidOrderCount: 1, paidTotal: 500000 }`.

**Không có quy tắc “NoSQL không thể JOIN hoặc tổng hợp”.** MongoDB có pipeline tổng hợp và `$lookup` để kết hợp collection trong các trường hợp phù hợp. Tuy vậy, **embedding**, **tham chiếu** và cơ chế `$lookup` mang chi phí, giới hạn và hành vi khác nhau; cần chọn theo kích thước dữ liệu và mẫu truy cập.

Với **Q3**, nếu đơn hàng là phần tử trong tài liệu khách hàng, bản thân cấu trúc lồng đã gắn các đơn ấy với khách hàng chứa chúng, nhưng ứng dụng vẫn phải bảo vệ những quy tắc nghiệp vụ khác, chẳng hạn không trùng mã đơn giữa các tài liệu. Nếu lưu đơn hàng trong collection riêng theo `customerId`, không nên tự giả định có khóa ngoại như bảng quan hệ: cần kiểm tra cơ chế thực thi toàn vẹn và chiến lược kiểm soát của hệ cụ thể.

**Đổi lại:** mảng đơn hàng tăng rất lớn hoặc được cập nhật liên tục có thể khiến mô hình lồng trở nên bất tiện. Thiết kế tách tài liệu đơn hàng, dùng chỉ mục và truy vấn theo `customerId` thường phù hợp hơn trong trường hợp này.

### 3.3. Key–value: tra cứu theo khóa đã biết

Ví dụ lưu dữ liệu đọc thường xuyên trong Redis:

```text
SET customer:C01:name "An"
SET order:O101:status "PAID"
SET order:O101:total "500000"

GET customer:C01:name
GET order:O101:status
```

Thao tác theo khóa tương đối trực tiếp. Nhưng câu hỏi **“Tất cả đơn PAID của An là gì?”** không thể được suy ra chỉ từ các cặp khóa–giá trị này nếu không có cấu trúc phụ, quy ước khóa phù hợp, chỉ mục/tính năng truy vấn của sản phẩm hoặc hệ lưu trữ khác.

Ví dụ cũng **không** bảo đảm Q3: ba khóa trên không tự tạo ràng buộc quan hệ giữa khách hàng và đơn hàng. Một số hệ key–value hỗ trợ cấu trúc dữ liệu và thao tác nguyên tử mạnh, nhưng khả năng duy trì toàn vẹn nhiều thực thể phải được kiểm tra riêng.

### 3.4. Wide-column: tối ưu một mẫu truy vấn cụ thể

Nếu bài toán chủ yếu là **đọc các đơn mới nhất của một khách hàng**, có thể tổ chức các đơn theo khóa phân vùng `customer_id`, với các khóa sắp xếp `ordered_at` và `order_id`.

Ví dụ minh họa CQL trên hệ thuộc họ Cassandra:

```sql
CREATE TABLE orders_by_customer (
    customer_id  text,
    ordered_at   timestamp,
    order_id     uuid,
    status       text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), ordered_at, order_id)
) WITH CLUSTERING ORDER BY (ordered_at DESC, order_id ASC);
```

Lúc đó có thể truy vấn theo phân vùng:

```sql
SELECT order_id, ordered_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = 'C01';
```

Ví dụ dùng `uuid` và thời gian để minh họa khóa sắp xếp; nó **không** phải lược đồ cần có để nhập trực tiếp ba mã đơn dạng `O101` ở phần đầu. CQL có cú pháp giống SQL ở một số câu lệnh, nhưng không có nghĩa nó cung cấp cùng tập phép nối, tổng hợp và giao dịch như một RDBMS. Thiết kế bảng trong các hệ này thường ưu tiên những truy vấn cần phục vụ, và đôi khi phải lưu dữ liệu ở nhiều dạng để đáp ứng nhiều mẫu truy cập.

### 3.5. Đồ thị: truy vấn theo liên kết

Biểu diễn khách hàng và đơn hàng thành các đỉnh, nối bằng cạnh `PLACED`:

```mermaid
flowchart LR
    C1["Khách hàng C01: An"] -->|"PLACED"| O1["Đơn O101: PAID"]
    C1 -->|"PLACED"| O2["Đơn O102: NEW"]
    C2["Khách hàng C02: Bình"] -->|"PLACED"| O3["Đơn O103: PAID"]
    C3["Khách hàng C03: Chi"]
```

Ví dụ Cypher:

```cypher
MATCH (c:Customer {customerId: 'C01'})-[:PLACED]->(o:Order)
WHERE o.status = 'PAID'
RETURN c.customerId, o.orderId, o.totalAmount
ORDER BY o.orderId;
```

Một bước quan hệ như trên có thể được diễn đạt bằng `JOIN` trong SQL. Cơ sở dữ liệu đồ thị thường bộc lộ ưu điểm rõ hơn khi cần liên tục đi qua **nhiều loại và nhiều cấp liên kết**, như đường đi trong mạng xã hội, phát hiện chuỗi gian lận hoặc phụ thuộc giữa các dịch vụ.

## 4. Khả năng truy vấn phụ thuộc thiết kế dữ liệu

Không thể đánh giá sức mạnh truy vấn chỉ bằng nhãn SQL/NoSQL. Cần phân biệt ít nhất bốn yếu tố:

1. **Ngôn ngữ có diễn đạt được truy vấn không?** SQL hỗ trợ biểu thức quan hệ phong phú; một số hệ tài liệu hỗ trợ phép kết hợp và pipeline; hệ đồ thị có ngôn ngữ duyệt cạnh; API key–value có thể thiên về khóa trực tiếp.
2. **Lược đồ có đặt dữ liệu cần truy cập gần nhau không?** Dữ liệu được lồng, được chuẩn hóa thành bảng hay phân vùng theo khóa sẽ tác động số lần đọc, lượng dữ liệu truyền và mức phức tạp.
3. **Có chỉ mục và kế hoạch thực thi phù hợp không?** `JOIN` có thể nhanh khi có chỉ mục đúng; đọc một tài liệu lớn cũng có thể đắt nếu chỉ cần vài trường; truy vấn không theo partition key có thể kém hiệu quả hoặc bị hạn chế.
4. **Kết quả có đáp ứng độ tươi mới và tính nhất quán yêu cầu không?** Truy vấn phân tích có thể chấp nhận dữ liệu cập nhật chậm; chuyển tiền hay giữ chỗ tồn kho thường không thể tùy tiện dùng dữ liệu cũ.

Bảng dưới đây mang tính **định hướng**, không phải bảo đảm cho mọi sản phẩm:

| Nhu cầu | Mô hình/công cụ đáng cân nhắc | Điều cần kiểm chứng |
|---|---|---|
| Truy vấn nhiều bảng, báo cáo theo nhiều chiều | RDBMS, data warehouse hỗ trợ SQL | Chỉ mục, cấu trúc join, dung lượng, kế hoạch truy vấn |
| Lấy nhanh hồ sơ theo ID, có dữ liệu lồng | Document hoặc relational có JSON | Kích thước tài liệu, tần suất cập nhật các trường |
| Cache hoặc trạng thái truy cập theo khóa | Key–value | TTL, độ bền, chính sách cache và xử lý dữ liệu lỗi thời |
| Chuỗi sự kiện rất lớn, đọc theo thực thể/thời gian | Wide-column, time-series hoặc hệ lưu sự kiện | Khóa phân vùng, phân bố tải, thời gian giữ dữ liệu |
| Tìm đường qua nhiều lớp quan hệ | Graph hoặc relational phù hợp | Độ sâu và kiểu duyệt, cardinality, độ trễ |
| Tổng hợp nhiều nguồn dữ liệu cho phân tích | Hệ phân tích hỗ trợ SQL và connector thích hợp | Độ trễ đồng bộ, chi phí quét, định nghĩa chỉ số |

Một hệ có thể dùng **nhiều công nghệ**: RDBMS giữ dữ liệu giao dịch; key–value làm cache; search engine lập chỉ mục tìm kiếm; warehouse phục vụ phân tích. Khi đó phải thiết kế cơ chế đồng bộ, xử lý trùng/sai lệch và quyền truy cập xuyên hệ.

## 5. Schema, ràng buộc và chuẩn hóa: khác nhau ở cách kiểm soát

**Schema** mô tả cấu trúc và các quy tắc của dữ liệu. Mô hình quan hệ thường được xây dựng với lược đồ bảng và ràng buộc được RDBMS thực thi; hệ tài liệu có thể chấp nhận trường linh hoạt, đồng thời vẫn hỗ trợ xác thực tài liệu. “Schema-less” thường chỉ có nghĩa là **không buộc mọi tài liệu có cùng tập trường ngay tại thời điểm ghi**, không có nghĩa là ứng dụng không cần hiểu hoặc quản trị cấu trúc.

Với dữ liệu đơn hàng, hãy đặt các câu hỏi:

- Mã đơn phải duy nhất trong toàn hệ thống hay chỉ trong một khách hàng?
- Tổng tiền có bắt buộc không âm?
- Có được xóa khách hàng khi còn đơn hàng?
- Thay đổi cấu trúc đơn hàng từ phiên bản cũ sang phiên bản mới thế nào?
- Báo cáo có phải tính trên trạng thái dữ liệu tức thời hay bản sao cập nhật chậm?

RDBMS thường đáp ứng một số câu hỏi bằng `PRIMARY KEY`, `UNIQUE`, `CHECK` và `FOREIGN KEY`. Trong mô hình tài liệu, có thể kết hợp xác thực schema, chỉ mục duy nhất, giao dịch và quy tắc ứng dụng. Trong mô hình phân tán theo khóa, có thể cần thiết kế thao tác có điều kiện và kiểm soát xung đột.

### Chuẩn hóa và phi chuẩn hóa không phải “đúng” và “sai”

**Chuẩn hóa (normalization)** giúp giảm lặp thông tin và hạn chế bất thường cập nhật. Ví dụ, thông tin email khách hàng nên có một nguồn sự thật rõ ràng; lưu một bản sao email trong mọi đơn hàng có thể khiến sửa email trở nên khó nhất quán.

**Phi chuẩn hóa có chủ đích (denormalization)** có thể giảm phép kết hợp và số lần đọc. Ví dụ, một đơn hàng có thể lưu **địa chỉ giao hàng tại thời điểm đặt hàng** để giữ lịch sử, ngay cả khi khách hàng thay đổi địa chỉ hồ sơ. Đây không nhất thiết là dữ liệu trùng lặp sai, vì hai trường mang **ngữ nghĩa khác nhau**.

Trong hệ NoSQL, phi chuẩn hóa thường là một chiến lược để phục vụ truy vấn; trong RDBMS cũng có thể dùng bảng tổng hợp, vật hóa hoặc lưu một số thông tin dẫn xuất. Quan trọng là định nghĩa **nguồn dữ liệu chuẩn**, chiến lược cập nhật và mức độ trễ chấp nhận được.

## 6. Giao dịch, truy cập đồng thời và tính nhất quán

### 6.1. ACID không chỉ dành cho SQL

**ACID** mô tả các thuộc tính của giao dịch: **Atomicity** (nguyên tử), **Consistency** (giữ các quy tắc nhất quán đã định), **Isolation** (cô lập theo mức được áp dụng) và **Durability** (bền vững sau chốt).

Hệ quan hệ thường cung cấp giao dịch ACID, nhiều hệ NoSQL cũng có **giao dịch hoặc thao tác nguyên tử** ở phạm vi nhất định, có hệ hỗ trợ giao dịch nhiều tài liệu, nhiều khóa hay nhiều phân vùng. Phải kiểm tra **phạm vi giao dịch**, mức cô lập, lỗi một phần và giới hạn thực tế của sản phẩm/phiên bản đang dùng.

Không nên suy luận rằng một hệ có hỗ trợ “transaction” thì mọi thao tác phân tán đều có cùng bảo đảm hoặc chi phí như một giao dịch cục bộ.

### 6.2. Nhất quán đọc/ghi khác với nhất quán ràng buộc

Từ **consistency** xuất hiện ở nhiều ngữ cảnh:

- **Nhất quán trong ACID:** giao dịch tôn trọng các ràng buộc được thiết kế và thực thi.
- **Strong consistency / linearizability:** một mô hình về cách thao tác đồng thời được quan sát như xảy ra tức thời theo thứ tự phù hợp với thời gian thực.
- **Eventual consistency:** khi ngừng có cập nhật mới và hệ thống hoạt động bình thường theo giả định của mô hình, các bản sao cuối cùng hội tụ.

Một hệ có thể cho cấu hình mức nhất quán khác nhau theo loại thao tác hoặc vùng triển khai. “NoSQL luôn eventual consistency” là nhận định sai; “SQL luôn đọc dữ liệu mới nhất từ mọi replica” cũng sai.

### 6.3. CAP được hiểu như thế nào?

**Định lý CAP** nói về sự đánh đổi trong **hệ phân tán khi xảy ra phân hoạch mạng** giữa:

- **Consistency (C):** theo nghĩa nhất quán mạnh/linearizability của CAP.
- **Availability (A):** mỗi yêu cầu được gửi tới nút còn hoạt động nhận được phản hồi không lỗi theo định nghĩa của định lý.
- **Partition tolerance (P):** hệ thống có thể đối mặt việc các nhóm nút không trao đổi được thông điệp.

Khi phân hoạch mạng thực sự xảy ra, hệ không thể đồng thời bảo đảm đầy đủ cả **C** và **A** theo định nghĩa của CAP. **CAP không phải bảng xếp hạng SQL = CA, NoSQL = AP**; mọi hệ phân tán thực tế đều phải đối mặt với lỗi mạng và đưa ra cách ứng xử. Bên ngoài thời điểm phân hoạch, người thiết kế còn cân nhắc độ trễ, tải, cơ chế đồng bộ và các mức nhất quán khác.

### 6.4. Ví dụ cạnh tranh cập nhật tồn kho

Giả sử kho còn 1 sản phẩm và hai người cùng đặt mua. Nếu ứng dụng lần lượt “đọc tồn kho → kiểm tra → trừ 1” mà không kiểm soát đồng thời, cả hai có thể cùng đọc giá trị 1 rồi đều cho rằng đặt hàng thành công.

Trong RDBMS, một cách xử lý là cập nhật có điều kiện trong giao dịch:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 'P01'
  AND quantity >= 1;
```

Ứng dụng phải kiểm tra **số hàng thực sự được cập nhật** để quyết định có đặt hàng thành công hay không. Đoạn SQL này giả định bảng `inventory` với `product_id` xác định duy nhất sản phẩm và cột `quantity` đã tồn tại; đây là ví dụ độc lập, không thuộc hai bảng khách hàng/đơn hàng ở phần 3.

Ở một hệ khác, giải pháp có thể là **conditional write**, **compare-and-set**, giao dịch hay cơ chế khóa phù hợp. Mấu chốt là bảo đảm được tính chất nghiệp vụ khi có thao tác đồng thời, không phải nhãn SQL/NoSQL.

## 7. Khả năng mở rộng và hiệu năng: không có lựa chọn thắng tuyệt đối

Một số khẳng định phổ biến cần được xem như giả thuyết phải kiểm chứng:

| Khẳng định | Đánh giá chính xác hơn |
|---|---|
| “SQL không thể mở rộng ngang.” | Có các RDBMS phân tán, cơ chế sharding và dịch vụ quan hệ quản lý nhiều nút. Mức dễ dàng và giới hạn phụ thuộc hệ thống. |
| “NoSQL luôn nhanh hơn SQL.” | Độ trễ và thông lượng phụ thuộc truy vấn, chỉ mục, dữ liệu, phân vùng, tải, cache và bảo đảm nhất quán. |
| “Không JOIN thì chắc chắn nhanh.” | Phi chuẩn hóa có thể giảm lần đọc nhưng tăng chi phí cập nhật, dung lượng và rủi ro sai lệch; tài liệu quá lớn cũng có thể gây chậm. |
| “Có nhiều replica thì ghi sẽ nhanh hơn.” | Replica có thể tăng khả năng phục vụ đọc và sẵn sàng, nhưng ghi có thể chịu chi phí đồng bộ; điều này phụ thuộc cấu hình. |
| “Thêm chỉ mục không có tác dụng phụ.” | Chỉ mục tốn dung lượng, chi phí bảo trì và có thể làm tăng thời gian ghi. |
| “Dữ liệu lớn thì tự động dùng NoSQL.” | Dung lượng chỉ là một yếu tố; dạng truy vấn, cấu trúc, giao dịch, chi phí và đội ngũ vận hành cũng quan trọng. |

Với hệ phân tán, còn cần quan sát **độ lệch phân vùng (hot partition)**, phân phối khóa, đồng bộ replica, khả năng phục hồi và chi phí truyền dữ liệu giữa vùng. Một thiết kế có thể rất nhanh trên dữ liệu mẫu nhỏ nhưng kém hiệu quả khi một khách hàng phát sinh hàng triệu bản ghi.

## 8. Chọn SQL, NoSQL hay kết hợp: quy trình quyết định

Không cần bắt đầu bằng tên sản phẩm. Hãy mô tả các yêu cầu kiểm chứng được:

1. **Thực thể và quan hệ:** Có những đối tượng nào? Quan hệ một–nhiều, nhiều–nhiều hay cần duyệt nhiều bước?
2. **Truy vấn quan trọng:** Những truy vấn nào chiếm phần lớn tải? Có báo cáo tổng hợp tự do, truy vấn theo ID, theo thời gian hay tìm đường đi?
3. **Quy tắc dữ liệu:** Cần duy nhất, tham chiếu hợp lệ, cập nhật nhiều thực thể cùng chốt, kiểm soát ghi đồng thời ở mức nào?
4. **Mức tải và phân phối:** Tốc độ đọc/ghi, kích thước dữ liệu, vùng địa lý, mục tiêu độ trễ và khả năng mở rộng dự kiến?
5. **Vận hành:** Khả năng sao lưu/khôi phục, giám sát, bảo mật, di trú schema, chi phí nhân sự và kiến thức đội ngũ?
6. **Chứng minh bằng thử nghiệm:** Tạo mẫu dữ liệu và chỉ mục gần thực tế; đo truy vấn chính, tải ghi, lỗi nút, khôi phục và chi phí tổng thể.

Ví dụ các lựa chọn mang tính định hướng:

| Bài toán | Khởi điểm hợp lý để đánh giá | Lý do |
|---|---|---|
| Thanh toán, sổ cái, đơn hàng có nhiều ràng buộc | RDBMS với giao dịch và ràng buộc được xác định rõ | Cần sự chính xác của thay đổi và truy vấn liên kết |
| Hồ sơ người dùng với dữ liệu cấu trúc lồng, biến đổi theo tính năng | Document hoặc RDBMS có cột JSON | Truy cập theo hồ sơ, cần cân nhắc schema và cập nhật |
| Cache danh mục, token phiên ngắn hạn | Key–value | Đọc theo khóa và chính sách hết hạn là trọng tâm |
| Sự kiện theo thiết bị và thời gian với lượng ghi rất lớn | Time-series hoặc wide-column | Mẫu truy cập thường biết trước và hướng theo thời gian |
| Mạng liên kết giữa tài khoản, phát hiện đường đi nhiều bước | Graph hoặc giải pháp quan hệ có hỗ trợ phù hợp | Quan hệ và phép duyệt là trung tâm |

**Công nghệ kết hợp** là lựa chọn hợp lý khi mỗi hệ giải một phần rõ ràng. Nhưng mỗi hệ mới mang thêm trách nhiệm đồng bộ, xử lý lỗi, phân quyền và vận hành. Chỉ bổ sung hệ thứ hai khi lợi ích đo được vượt chi phí tích hợp.

## 9. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| **“SQL là cơ sở dữ liệu; NoSQL là ngôn ngữ đối thủ.”** | SQL là ngôn ngữ; NoSQL là nhóm hệ quản trị/mô hình ngoài quan hệ truyền thống. |
| **“NoSQL nghĩa là không được dùng SQL.”** | Một số hệ NoSQL hỗ trợ SQL hoặc cú pháp giống SQL; SQL cũng có thể truy vấn nguồn dữ liệu không quan hệ qua các lớp tích hợp. |
| **“NoSQL không có schema.”** | Có thể linh hoạt về cấu trúc nhưng vẫn cần hợp đồng dữ liệu, xác thực và quản lý thay đổi. |
| **“NoSQL không có giao dịch ACID.”** | Nhiều hệ có cơ chế nguyên tử hoặc giao dịch; phải xem phạm vi và bảo đảm thực tế. |
| **“SQL luôn bảo đảm dữ liệu nghiệp vụ đúng.”** | Ràng buộc và giao dịch chỉ thực thi quy tắc được mô hình hóa; lỗi logic nghiệp vụ vẫn có thể xảy ra. |
| **“NoSQL không hỗ trợ JOIN, lọc, tổng hợp.”** | Khả năng tùy loại hệ; document và graph có thể cung cấp các cơ chế kết hợp, lọc, tổng hợp rất mạnh. |
| **“RDBMS chỉ có bảng cố định, không chứa JSON.”** | Nhiều RDBMS hiện đại hỗ trợ kiểu JSON và truy vấn/đánh chỉ mục bên trong JSON. |
| **“SQL = nhất quán, NoSQL = sẵn sàng.”** | Cấu hình nhất quán, giao dịch và khả năng phục vụ khi lỗi phụ thuộc kiến trúc, không thể gắn nhãn đơn giản. |
| **“Chỉ hệ NoSQL mới chạy được phân tán.”** | Có RDBMS phân tán; cả hai nhóm đều có kiến trúc một nút hoặc nhiều nút. |
| **“NoSQL luôn tốt cho Big Data.”** | Phải xem đặc điểm truy cập và hệ sinh thái phân tích, không chỉ kích thước dữ liệu. |

## 10. Thực hành tư duy thiết kế

### Bài 1. Phân loại theo nhu cầu

Chọn **một mô hình nên đánh giá trước** và giải thích vì sao:

- Hệ thống cần đọc hồ sơ thiết bị theo `device_id`, mỗi hồ sơ gồm thông tin cấu hình thay đổi theo loại thiết bị.
- Hệ thống cần báo cáo doanh thu theo khách hàng, mặt hàng, khu vực và kỳ kế toán, đồng thời bảo đảm các khóa tham chiếu hợp lệ.
- Hệ thống cần tìm đường đi ngắn giữa các tài khoản có quan hệ chuyển tiền.
- Hệ thống cần tra trạng thái phiên theo token với thời hạn hết hạn ngắn.

**Gợi ý:** lần lượt cân nhắc document, relational/SQL, graph và key–value. Đây là hướng bắt đầu đánh giá; các giải pháp khác vẫn có thể đáp ứng nếu được thiết kế hợp lý.

### Bài 2. Phân biệt “truy vấn được” và “truy vấn hiệu quả”

Một collection chứa tài liệu khách hàng với hàng chục nghìn đơn hàng được nhúng trong mỗi tài liệu. Ứng dụng chỉ cần lấy **20 đơn gần nhất**. Hãy nêu hai rủi ro của cách lưu này và đề xuất cấu trúc thay thế.

**Gợi ý:** tài liệu có thể quá lớn hoặc cần truyền/ghi nhiều dữ liệu; các đơn có thể được tách thành collection riêng, đánh chỉ mục theo `customerId` và thời gian, phân trang theo phương án phù hợp. Cần đo khả năng đọc, ghi và giới hạn kích thước tài liệu.

### Bài 3. Đọc yêu cầu nhất quán

Một ứng dụng quản lý phiếu giảm giá chỉ cho phép sử dụng tối đa 100 lần, nhiều người dùng truy cập đồng thời. Chọn giao dịch, cập nhật có điều kiện hoặc cơ chế nguyên tử của hệ quản trị nào để thực thi hạn mức? Vì sao chỉ đọc bộ đếm trước rồi ghi lại không đủ?

**Gợi ý:** yêu cầu không phải “dùng SQL hay NoSQL” mà là bảo đảm tăng bộ đếm và kiểm tra giới hạn xảy ra đúng khi cạnh tranh, đồng thời xử lý retry và lỗi kết nối.

### Bài 4. Đánh giá phát biểu

Nhận định nào dưới đây có thể chấp nhận mà không cần sửa?

A. Mọi hệ NoSQL đều không có schema.

B. Mọi hệ dùng SQL đều lưu dữ liệu theo một máy chủ duy nhất.

C. Ngôn ngữ truy vấn, mô hình dữ liệu và kiến trúc phân tán là các khía cạnh khác nhau, cần được đánh giá cùng nhau.

D. Dùng nhiều replica luôn làm độ trễ ghi giảm.

**Đáp án:** **C**. A, B và D là những khẳng định tuyệt đối không đúng.

## 11. Ghi nhớ

- **SQL là ngôn ngữ**, còn **NoSQL là họ hệ quản trị/mô hình**; hai nhãn không đối xứng về mặt khái niệm.
- **Mô hình quan hệ, tài liệu, key–value, wide-column và đồ thị** khác nhau chủ yếu ở cách biểu diễn dữ liệu và mẫu truy cập được tối ưu.
- **Khả năng truy vấn không thể suy ra chỉ từ nhãn SQL/NoSQL**: hãy xem phép nối, tổng hợp, chỉ mục, khóa phân vùng, truy vấn theo thời gian, phân phối và độ tươi mới dữ liệu.
- **Schema, ràng buộc, ACID, mức nhất quán, khả năng mở rộng** là các thuộc tính phải kiểm chứng ở hệ quản trị, phiên bản và cấu hình cụ thể.
- Chọn công nghệ từ **quy tắc nghiệp vụ và truy vấn thực tế**, sau đó thử nghiệm với dữ liệu, tải và điều kiện lỗi gần môi trường sử dụng.

