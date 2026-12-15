# Lựa chọn mô hình quan hệ, tài liệu, khóa–giá trị hay đồ thị

Một nền tảng thương mại điện tử cần lưu khách hàng, đơn hàng, danh mục sản phẩm, phiên đăng nhập và quan hệ giữa sản phẩm với sản phẩm. Có thể lưu tất cả trong một cơ sở dữ liệu quan hệ. Cũng có thể chọn document database cho catalog, key-value store cho session/cache và graph database cho truy vấn quan hệ. Lựa chọn nào hợp lý phụ thuộc vào cách ứng dụng đọc, ghi, cập nhật và vận hành dữ liệu.

Không có một mô hình dữ liệu tốt nhất cho mọi bài toán. Mô hình phù hợp là mô hình biểu diễn được dữ liệu và quan hệ cần thiết, hỗ trợ access pattern quan trọng, đáp ứng yêu cầu nhất quán và có chi phí vận hành chấp nhận được.

Bài học thuộc chương **Lựa chọn giải pháp** của mô-đun **DATABASE_FUNDAMENTALS**. Mô-đun xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu.

Sau bài này, người học có thể:

1. Mô tả cách dữ liệu được tổ chức trong mô hình quan hệ, tài liệu, khóa–giá trị và đồ thị.
2. Chọn mô hình theo access pattern, quan hệ dữ liệu, transaction, consistency, quy mô và yêu cầu vận hành.
3. Nhận diện ưu điểm, giới hạn và chi phí của từng mô hình.
4. Phân biệt việc dùng nhiều mô hình có chủ đích với việc phân tán dữ liệu quá sớm.
5. Đề xuất kiến trúc dữ liệu và giải thích lý do chọn bằng tiêu chí có thể kiểm chứng.

## 1. Bắt đầu từ bài toán và cách truy cập dữ liệu

Sai lầm phổ biến là bắt đầu bằng câu hỏi “nên dùng SQL hay NoSQL?” trước khi hiểu ứng dụng cần làm gì. SQL là ngôn ngữ truy vấn được nhiều hệ quản trị quan hệ hỗ trợ; NoSQL là tên gọi bao quát cho nhiều họ hệ thống phi quan hệ, không phải một mô hình duy nhất.

Trước khi chọn database, hãy mô tả:

- Ứng dụng cần lưu những thực thể nào?
- Các thực thể có quan hệ gì với nhau?
- Những truy vấn nào xảy ra thường xuyên nhất?
- Mỗi thao tác đọc/ghi truy cập bao nhiêu đối tượng?
- Có cần cập nhật nhiều bản ghi như một đơn vị nguyên tử không?
- Dữ liệu cần nhất quán ngay lập tức hay chấp nhận cập nhật trễ?
- Khối lượng dữ liệu, tốc độ tăng trưởng và tải đồng thời dự kiến là bao nhiêu?
- Hệ thống cần tìm kiếm, tổng hợp, duyệt quan hệ hay tra cứu bằng khóa?
- Ai vận hành, sao lưu, phục hồi, giám sát và nâng cấp hệ thống?

### 1.1. Access pattern là gì?

Access pattern là cách ứng dụng thực sự đọc và ghi dữ liệu. Ví dụ:

| Access pattern | Ví dụ thao tác | Đặc điểm |
| --- | --- | --- |
| Tra cứu theo định danh | Lấy đơn hàng theo `order_id`. | Khóa xác định rõ, thường cần độ trễ thấp. |
| Lọc và tổng hợp | Tổng doanh thu theo tháng và khu vực. | Cần lọc, join hoặc aggregate trên tập dữ liệu. |
| Đọc cả đối tượng | Lấy hồ sơ khách hàng cùng địa chỉ và tùy chọn. | Có thể phù hợp với document nếu thường đọc cả cụm. |
| Đọc/ghi theo khóa | Lấy session bằng `session_id`. | Cần tra cứu trực tiếp, TTL hoặc thao tác nguyên tử đơn giản. |
| Duyệt quan hệ nhiều bước | Tìm bạn của bạn hoặc đường đi giữa hai tài khoản. | Quan hệ là trọng tâm của truy vấn. |
| Ghi nhiều đối tượng nguyên tử | Tạo đơn, trừ tồn kho và ghi thanh toán nội bộ. | Cần transaction và ràng buộc nhất quán. |

Một hệ thống có thể có nhiều access pattern. Không nên chọn database chỉ theo một truy vấn đặc biệt rồi bỏ qua phần lớn workload.

### 1.2. Từ yêu cầu đến tiêu chí lựa chọn

Hãy viết một workload profile ngắn:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Read/write ratio | Tỷ lệ đọc/ghi, giờ cao điểm và burst ra sao? |
| Query shape | Tra cứu theo khóa, lọc nhiều trường, join, aggregate hay traversal? |
| Data shape | Dữ liệu có cấu trúc ổn định, linh hoạt hay lồng nhau? |
| Relationship | Quan hệ ít, có cấu trúc hay nhiều liên kết nhiều bước? |
| Atomicity | Những thay đổi nào phải cùng commit/rollback? |
| Consistency | Đọc ngay sau ghi có phải thấy kết quả mới nhất không? |
| Growth | Dự báo số bản ghi, kích thước, tốc độ tăng và phân vùng? |
| Operations | Đội ngũ có kinh nghiệm backup, restore, monitor và nâng cấp hệ thống đó không? |

Đây là cơ sở để so sánh mô hình bằng cùng một bộ tiêu chí thay vì dựa vào xu hướng công nghệ.

## 2. Bốn mô hình dữ liệu cơ bản

### 2.1. Mô hình quan hệ (relational)

Mô hình quan hệ tổ chức dữ liệu thành các quan hệ, thường được triển khai dưới dạng bảng. Mỗi hàng là một bộ giá trị; mỗi cột biểu diễn thuộc tính có kiểu dữ liệu. Khóa chính nhận diện hàng; khóa ngoại biểu diễn quan hệ giữa các bảng; constraint giúp DBMS bảo vệ tính toàn vẹn.

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);
```

Một khách hàng có thể có nhiều đơn hàng. Khóa ngoại bảo đảm mỗi `orders.customer_id` tham chiếu đến khách hàng tồn tại (trừ khi constraint được cấu hình khác).

**Thế mạnh thường gặp:**

- Quan hệ và ràng buộc được mô tả rõ bằng PK, FK, UNIQUE, CHECK và NOT NULL.
- SQL hỗ trợ join, lọc, sắp xếp, aggregate và truy vấn linh hoạt.
- Transaction ACID phù hợp với nghiệp vụ cần nhiều thay đổi nguyên tử.
- Chuẩn hóa giúp giảm dư thừa và tránh bất thường cập nhật.
- Hệ sinh thái công cụ, kỹ năng, giám sát và báo cáo thường phong phú.

**Điểm cần cân nhắc:**

- Mô hình nhiều bảng có thể cần join để dựng một đối tượng ứng dụng.
- Thay đổi schema cần kế hoạch migration và tương thích ứng dụng.
- Quan hệ nhiều bước hoặc traversal sâu có thể cần truy vấn phức tạp.
- Phân tán ghi trên nhiều node và giữ transaction liên node có thể tăng độ phức tạp, tùy sản phẩm.

Không nên kết luận rằng database quan hệ chỉ phù hợp dữ liệu nhỏ hoặc không thể scale. Nhiều hệ quản trị quan hệ có replication, partitioning, sharding hoặc kiến trúc phân tán; cần đánh giá tính năng và giới hạn cụ thể của sản phẩm.

### 2.2. Mô hình tài liệu (document)

Document database lưu mỗi đối tượng dưới dạng document, thường là JSON/BSON hoặc cấu trúc tương tự. Một document có thể chứa object con và array.

Ví dụ một đơn hàng:

```json
{
  "_id": "ORD-1001",
  "customerId": "CUS-20",
  "orderedAt": "2026-12-15T09:30:00Z",
  "status": "confirmed",
  "items": [
    {
      "productId": "P-10",
      "name": "Keyboard",
      "quantity": 1,
      "unitPrice": 850000
    },
    {
      "productId": "P-22",
      "name": "Mouse",
      "quantity": 2,
      "unitPrice": 320000
    }
  ],
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "postalCode": "700000"
  }
}
```

Document có thể chứa snapshot tên và giá sản phẩm tại thời điểm đặt hàng. Khi catalog thay đổi, đơn cũ vẫn giữ thông tin đã bán. Đây là một quyết định mô hình hóa có chủ đích, không phải dữ liệu dư thừa vô nghĩa.

**Thế mạnh thường gặp:**

- Dữ liệu lồng nhau được lưu cùng đối tượng thường đọc.
- Schema linh hoạt, phù hợp thuộc tính thay đổi giữa các loại document.
- Một document có thể là đơn vị đọc/ghi hoặc transaction nguyên tử trong nhiều hệ thống.
- Có thể giảm số lần join khi ứng dụng thường lấy toàn bộ document.

**Điểm cần cân nhắc:**

- Lặp dữ liệu làm tăng chi phí đồng bộ khi cùng một thông tin thay đổi ở nhiều document.
- Quan hệ nhiều-nhiều hoặc join phức tạp có thể khó biểu diễn hơn.
- Schema linh hoạt không có nghĩa không cần quy ước, validation hay migration.
- Kích thước document, giới hạn nesting và transaction đa document phụ thuộc sản phẩm.

Document database không đồng nghĩa “không có schema”. Schema có thể được kiểm soát ở ứng dụng, validation phía database hoặc cả hai.

### 2.3. Mô hình khóa–giá trị (key-value)

Key-value store lưu ánh xạ từ một khóa đến một giá trị. Ứng dụng biết khóa để lấy hoặc cập nhật giá trị; cách hiểu nội dung value tùy hệ thống và cấu hình.

Ví dụ:

```text
session:8f91a2 -> {
  "userId": "CUS-20",
  "role": "customer",
  "expiresAt": "2026-12-15T10:00:00Z"
}
cart:CUS-20 -> serialized shopping cart
rate-limit:ip:203.0.113.8 -> 17
```

Ứng dụng có thể lấy session trực tiếp bằng khóa `session:8f91a2`. Key-value store thường không cần biết cấu trúc bên trong value để thực hiện thao tác cơ bản.

**Thế mạnh thường gặp:**

- Tra cứu theo khóa rất nhanh và đơn giản.
- Mô hình phù hợp cache, session, token, counter, rate limit và trạng thái tạm.
- Nhiều hệ thống hỗ trợ TTL, atomic increment, set-if-absent hoặc thao tác nguyên tử theo key.
- Dễ phân vùng theo key nếu thiết kế key phù hợp.

**Điểm cần cân nhắc:**

- Truy vấn tùy ý theo thuộc tính bên trong value thường hạn chế hoặc cần tính năng riêng.
- Không phù hợp làm nguồn dữ liệu quan hệ phức tạp nếu không có lớp mô hình hóa bổ sung.
- Thiết kế key, TTL, eviction, persistence và invalidation ảnh hưởng trực tiếp độ đúng.
- Giá trị lớn hoặc hotspot trên một key có thể tạo nghẽn.

Một key-value store có thể lưu JSON trong value, nhưng điều đó không tự biến nó thành document database. Khác biệt nằm ở khả năng truy vấn/index/validation và semantics mà hệ thống cung cấp.

### 2.4. Mô hình đồ thị (graph)

Graph database biểu diễn dữ liệu bằng:

- **Node (đỉnh):** thực thể như người dùng, sản phẩm, địa điểm hoặc tài khoản.
- **Relationship/edge (cạnh):** quan hệ có hướng hoặc không hướng giữa các node.
- **Property:** thuộc tính gắn với node hoặc relationship.

Ví dụ:

```text
(Alice)-[:FOLLOWS]->(Bob)
(Bob)-[:PURCHASED]->(Product-10)
(Product-10)-[:SIMILAR_TO]->(Product-22)
```

Graph phù hợp khi quan hệ giữa thực thể là dữ liệu quan trọng và truy vấn thường xuyên duyệt nhiều bước.

**Thế mạnh thường gặp:**

- Biểu diễn trực tiếp quan hệ nhiều-nhiều và thuộc tính của quan hệ.
- Truy vấn traversal như bạn bè của bạn, đường đi, chuỗi sở hữu hoặc phụ thuộc.
- Có thể diễn đạt các câu hỏi quan hệ phức tạp tự nhiên hơn so với nhiều self-join.
- Phù hợp knowledge graph, phát hiện gian lận theo mạng lưới và recommendation theo quan hệ.

**Điểm cần cân nhắc:**

- Truy vấn tổng hợp dạng bảng hoặc giao dịch nghiệp vụ nhiều hàng có thể không phải thế mạnh.
- Hiệu năng traversal phụ thuộc topology, độ sâu, degree và index.
- Mô hình, ngôn ngữ truy vấn, transaction và khả năng scale khác nhau giữa graph engine.
- Không nên dùng graph chỉ vì dữ liệu có quan hệ; hầu hết database đều có quan hệ theo một nghĩa nào đó.

## 3. So sánh bốn mô hình theo cùng tiêu chí

| Tiêu chí | Quan hệ | Tài liệu | Khóa–giá trị | Đồ thị |
| --- | --- | --- | --- | --- |
| Cấu trúc chính | Bảng, hàng, cột | Document lồng nhau | Key → value | Node, edge, property |
| Quan hệ | FK, join, constraint | Embed hoặc reference | Thường do ứng dụng quản lý | Edge là thành phần trung tâm |
| Truy vấn điển hình | SQL, join, aggregate | Tìm document và lọc field | Get/set theo key | Traversal, path, pattern |
| Schema | Tương đối rõ, có thể thay đổi bằng migration | Linh hoạt, có thể validation | Thường do ứng dụng định nghĩa | Labels/type/property tùy engine |
| Transaction | ACID mạnh trong nhiều DBMS | Theo document và có thể đa document tùy sản phẩm | Thường theo key/operation; tính năng rộng hơn tùy hệ thống | Tùy graph engine |
| Tính nhất quán | Tùy isolation/replication; thường hỗ trợ constraint mạnh | Tùy engine và transaction scope | Tùy hệ thống, replication và cấu hình | Tùy engine |
| Trường hợp phù hợp | Giao dịch, dữ liệu liên kết chặt, báo cáo | Đối tượng lồng nhau, catalog, content | Cache, session, lookup, counter | Quan hệ nhiều bước, network, path |
| Rủi ro mô hình hóa | Join/migration hoặc phân tán phức tạp | Lặp dữ liệu, document quá lớn | Query hạn chế, key/hotspot/TTL | Traversal không giới hạn, topology khó kiểm soát |

Đây là đặc điểm khái quát, không phải cam kết của mọi sản phẩm. Một số database hỗ trợ nhiều mô hình; một số document store có transaction đa document, key-value store có cấu trúc dữ liệu nâng cao, và relational DBMS có kiểu JSON hoặc extension graph.

## 4. Chọn mô hình quan hệ khi nào?

Mô hình quan hệ thường là lựa chọn tốt khi:

1. Dữ liệu có thực thể và quan hệ rõ ràng.
2. Nhiều thao tác cần cập nhật đồng bộ qua nhiều bảng.
3. Ràng buộc toàn vẹn cần được DBMS thực thi.
4. Truy vấn cần join, lọc theo nhiều thuộc tính hoặc aggregate linh hoạt.
5. Dữ liệu có giá trị nghiệp vụ cao và cần transaction rõ ràng.
6. Đội ngũ đã có kỹ năng SQL và công cụ vận hành phù hợp.

### 4.1. Ví dụ: đơn hàng và thanh toán

Một lần đặt hàng có thể cần:

- Tạo order.
- Tạo order_items.
- Giữ/trừ inventory.
- Ghi payment transaction nội bộ.
- Ghi event cần phát đi.

Nếu các thay đổi nội bộ phải cùng commit/rollback, transaction quan hệ với constraint và khóa phù hợp thường dễ diễn đạt.

```sql
BEGIN;

INSERT INTO orders (
    order_id, customer_id, status, total_amount
)
VALUES (
    1001, 20, 'PENDING_PAYMENT', 1490000
);

INSERT INTO order_items (
    order_id, product_id, quantity, unit_price
)
VALUES
    (1001, 10, 1, 850000),
    (1001, 22, 2, 320000);

UPDATE inventory AS i
SET available = i.available - v.quantity
FROM (VALUES (10, 1), (22, 2)) AS v(product_id, quantity)
WHERE i.product_id = v.product_id
  AND i.available >= v.quantity;

COMMIT;
```

Ví dụ dùng cú pháp PostgreSQL. Ứng dụng phải kiểm tra câu UPDATE tác động đúng 2 hàng; nếu ít hơn, cần rollback vì một sản phẩm không tồn tại hoặc tồn kho không đủ. Trong triển khai thực tế, cần xử lý mọi nhánh lỗi và ghi outbox trong cùng transaction nếu cần. Mục đích là minh họa nhiều thay đổi liên quan có thể được bảo vệ bởi một transaction.

### 4.2. Khi nào quan hệ không phải lựa chọn duy nhất?

Một số phần của hệ thống có thể có access pattern khác:

- Session đăng nhập cần tra cứu theo token và TTL.
- Catalog có thuộc tính khác nhau theo loại sản phẩm.
- Recommendation cần duyệt mạng lưới sản phẩm, người dùng và hành vi.

Có thể giữ đơn hàng ở relational database và dùng hệ thống chuyên biệt cho các access pattern trên, nếu lợi ích vượt chi phí đồng bộ và vận hành.

## 5. Chọn mô hình tài liệu khi nào?

Document model thường phù hợp khi:

- Ứng dụng thường đọc/ghi cả một aggregate hoặc object lồng nhau.
- Các trường thay đổi theo loại đối tượng hoặc theo phiên bản.
- Quan hệ chủ yếu nằm bên trong một document hoặc có thể tham chiếu bằng ID.
- Cần phát triển schema linh hoạt nhưng vẫn có validation rõ ràng.
- Workload thiên về truy xuất document theo ID hoặc một số field đã index.

### 5.1. Embed hay reference?

Khi dùng document database, quyết định quan trọng là nhúng (embed) hay tham chiếu (reference).

**Embed** khi:

- Dữ liệu con thường được đọc cùng dữ liệu cha.
- Dữ liệu con có vòng đời gắn với cha.
- Số lượng phần tử có giới hạn hợp lý.
- Cập nhật cùng document đáp ứng tính nguyên tử cần thiết.

**Reference** khi:

- Dữ liệu con được dùng độc lập ở nhiều nơi.
- Quan hệ có số lượng rất lớn hoặc tăng không giới hạn.
- Cần cập nhật thực thể con độc lập.
- Việc nhúng làm document quá lớn hoặc gây tranh chấp ghi.

Ví dụ, snapshot địa chỉ giao hàng và tên/giá tại thời điểm mua có thể embed trong order. Danh mục sản phẩm dùng chung có thể lưu riêng và được tham chiếu bằng `productId`.

### 5.2. Denormalization có chủ đích

Document model có thể lặp tên sản phẩm trong nhiều order item để giữ snapshot tại thời điểm bán. Nếu catalog đổi tên, đơn lịch sử không bị thay đổi.

Đây là denormalization có chủ đích. Cần xác định dữ liệu nào là snapshot bất biến và dữ liệu nào phải cập nhật theo nguồn chuẩn. Nếu lặp một thông tin mutable ở nhiều document, phải có quy trình đồng bộ hoặc chấp nhận eventual consistency.

### 5.3. Ví dụ MongoDB

```javascript
db.orders.insertOne({
  _id: "ORD-1001",
  customerId: "CUS-20",
  status: "confirmed",
  orderedAt: new Date(),
  items: [
    { productId: "P-10", name: "Keyboard", quantity: 1, unitPrice: 850000 },
    { productId: "P-22", name: "Mouse", quantity: 2, unitPrice: 320000 }
  ],
  shippingAddress: {
    city: "Ho Chi Minh City",
    postalCode: "700000"
  }
});

db.orders.createIndex({ customerId: 1, orderedAt: -1 });

db.orders.find({
  customerId: "CUS-20",
  status: "confirmed"
}).sort({ orderedAt: -1 });
```

Ví dụ dùng cú pháp MongoDB shell. Trong ứng dụng thực, cần validation cho cấu trúc document, kiểu dữ liệu, quy tắc trạng thái, index theo workload và kế hoạch migration khi schema thay đổi.

## 6. Chọn mô hình khóa–giá trị khi nào?

Key-value phù hợp khi ứng dụng biết key cần truy cập và phần lớn thao tác là đọc/ghi value theo key:

- Session và trạng thái đăng nhập.
- Cache kết quả truy vấn hoặc cấu hình đã tính.
- Token, mã xác thực có thời hạn.
- Counter, rate limit và quota.
- Trạng thái tạm của workflow.
- Một số loại giỏ hàng hoặc dữ liệu realtime.

### 6.1. Thiết kế key là một phần của schema

Key nên có quy tắc dễ dự đoán, phân vùng hợp lý và tránh xung đột:

```text
session:{session_id}
cart:{customer_id}
product-cache:{product_id}
rate-limit:{tenant_id}:{window}
```

Quy tắc key cần quyết định:

- Namespace và version của key.
- TTL và chính sách hết hạn.
- Phạm vi tenant/user.
- Khả năng phân vùng và phân bố tải.
- Kích thước value và serialization format.
- Cách invalidation khi dữ liệu nguồn thay đổi.

### 6.2. Ví dụ Redis

```text
SET session:8f91a2 '{"userId":"CUS-20","role":"customer"}' EX 1800
GET session:8f91a2
INCR rate-limit:tenant-7:202612150930
EXPIRE rate-limit:tenant-7:202612150930 60
```

`SET ... EX` đặt thời hạn cho session. `INCR` là thao tác tăng nguyên tử trên key trong Redis. Ví dụ rate limit thực tế cần thiết kế việc tạo counter và TTL an toàn khi key chưa tồn tại, xử lý clock/window, tenant và chính sách vượt ngưỡng.

### 6.3. Cache không phải nguồn dữ liệu chuẩn mặc định

Nếu cache bị xóa hoặc eviction, ứng dụng cần biết lấy dữ liệu chuẩn từ đâu. Một mẫu phổ biến là cache-aside:

1. Đọc cache theo key.
2. Nếu có, trả kết quả.
3. Nếu miss, đọc nguồn dữ liệu chuẩn.
4. Ghi kết quả vào cache với TTL phù hợp.
5. Khi cập nhật nguồn, invalidation/update cache theo chính sách.

Cache có thể chứa dữ liệu stale. Nếu quyết định nghiệp vụ như số dư, tồn kho hoặc quyền truy cập dựa trên cache không nhất quán, hệ thống có thể cho phép thao tác sai. Hãy xác định rõ dữ liệu nào chấp nhận stale và dữ liệu nào phải đọc từ nguồn có consistency phù hợp.

## 7. Chọn mô hình đồ thị khi nào?

Graph phù hợp khi quan hệ là trọng tâm của nghiệp vụ, đặc biệt khi cần duyệt nhiều bước hoặc tìm pattern giữa các thực thể:

- Mạng xã hội: người theo dõi, bạn bè, nhóm và tương tác.
- Recommendation: người dùng → sản phẩm → danh mục → sản phẩm tương tự.
- Phát hiện gian lận: tài khoản, thiết bị, địa chỉ, giao dịch và mạng lưới dùng chung.
- Knowledge graph: thực thể và mối quan hệ tri thức.
- Quản lý phụ thuộc: dịch vụ, thư viện, hệ thống và dependency.

### 7.1. Ví dụ Neo4j/Cypher

Tạo node và relationship:

```cypher
CREATE (alice:Person {id: "U-1", name: "Alice"})
CREATE (bob:Person {id: "U-2", name: "Bob"})
CREATE (product:Product {id: "P-10", name: "Keyboard"})
CREATE (alice)-[:FOLLOWS]->(bob)
CREATE (bob)-[:PURCHASED]->(product);
```

Tìm sản phẩm được mua bởi người mà Alice theo dõi:

```cypher
MATCH (:Person {id: "U-1"})-[:FOLLOWS]->(:Person)
      -[:PURCHASED]->(p:Product)
RETURN DISTINCT p.id, p.name;
```

Truy vấn này thể hiện đường đi quan hệ trực tiếp. Trong hệ thống thật, cần index/constraint cho ID, kiểm soát độ sâu traversal, giới hạn số kết quả và đo chi phí trên topology thực tế.

### 7.2. Không phải mọi quan hệ đều cần graph database

Một quan hệ một-nhiều đơn giản giữa khách hàng và đơn hàng có thể được biểu diễn hiệu quả bằng FK trong relational database. Graph database phát huy giá trị khi nhiều truy vấn thường xuyên đi qua các quan hệ nhiều bước, có nhiều loại cạnh và cần khám phá đường đi/pattern.

Nếu ứng dụng chỉ cần tra cứu một thực thể theo ID hoặc join một vài bảng ổn định, graph database có thể tạo thêm chi phí vận hành mà không mang lại lợi ích tương xứng.

## 8. Quan hệ dữ liệu, chuẩn hóa và dư thừa

Mỗi mô hình xử lý quan hệ theo cách khác nhau:

| Mô hình | Cách biểu diễn quan hệ | Câu hỏi thiết kế |
| --- | --- | --- |
| Quan hệ | PK/FK, join table và constraint. | Khi nào tách bảng, khi nào join, constraint nào phải enforce? |
| Tài liệu | Embed object/array hoặc reference bằng ID. | Dữ liệu con có vòng đời riêng không? Có tăng không giới hạn không? |
| Khóa–giá trị | Key naming, value chứa ID hoặc cấu trúc do ứng dụng quản lý. | Có cần truy vấn theo quan hệ hay chỉ cần tra theo key? |
| Đồ thị | Node và edge có type/property. | Truy vấn cần duyệt bao nhiêu bước và quan hệ nào là trọng tâm? |

### 8.1. Chuẩn hóa trong relational model

Chuẩn hóa giúp mỗi sự kiện hoặc thuộc tính được lưu ở nơi phù hợp, giảm dư thừa và bất thường khi insert/update/delete. Ví dụ lưu `customer_email` lặp ở mọi dòng order item có thể tạo ra nhiều bản sao khó đồng bộ.

Tuy nhiên, chuẩn hóa không có nghĩa mọi truy vấn phải join hàng chục bảng bằng mọi giá. Có thể dùng materialized view, summary table hoặc cache được cập nhật có kiểm soát cho workload đọc cụ thể.

### 8.2. Denormalization trong document/key-value

Denormalization có thể giảm số lần đọc và join bằng cách lưu bản sao của dữ liệu. Đổi lại, hệ thống phải quyết định:

- Nguồn nào là source of truth?
- Khi nguồn thay đổi, bản sao cập nhật lúc nào?
- Có chấp nhận stale data không?
- Làm sao phát hiện và sửa bản sao lệch?
- Nếu một lần cập nhật chỉ thành công một phần thì phục hồi ra sao?

Không có câu trả lời rõ cho các câu hỏi này thì việc lặp dữ liệu dễ trở thành lỗi nhất quán.

### 8.3. Quan hệ phức tạp trong graph

Graph biến quan hệ thành đối tượng có thể truy vấn trực tiếp. Relationship có thể mang thuộc tính như thời gian, trọng số, nguồn hoặc trạng thái.

Tuy vậy, graph vẫn cần constraint, định danh, transaction, index và quy tắc vòng đời. Một graph không tự động bảo đảm dữ liệu không có cạnh trùng, node mồ côi hoặc vòng lặp sai nghiệp vụ.

## 9. Transaction và consistency ảnh hưởng đến quyết định

Mô hình dữ liệu không thể được chọn tách rời yêu cầu nhất quán. Hãy phân loại:

- **Strong/immediate consistency:** sau khi ghi thành công, lần đọc phù hợp phải thấy giá trị mới nhất theo semantics của hệ thống.
- **Eventual consistency:** các bản sao có thể tạm thời khác nhau nhưng hội tụ nếu không có cập nhật mới và replication hoàn tất.
- **Read-your-writes:** người dùng thấy được thay đổi do chính mình vừa ghi.
- **Monotonic reads:** một người dùng không bị đọc lùi về phiên bản cũ hơn sau khi đã thấy phiên bản mới hơn.

Tên gọi và bảo đảm chính xác phụ thuộc hệ thống; cần đọc semantics của sản phẩm, topology và cấu hình.

### 9.1. Relational transaction

Relational DBMS thường cung cấp transaction ACID với isolation level và constraint để bảo vệ các thay đổi liên quan. Cần hiểu mức isolation, lock, serialization failure và cách retry.

### 9.2. Document transaction

Nhiều document database bảo đảm thao tác nguyên tử ở cấp một document và một số sản phẩm hỗ trợ transaction nhiều document/collection. Phạm vi, chi phí và giới hạn khác nhau theo sản phẩm, cluster mode và phiên bản.

Nếu aggregate được thiết kế để cập nhật trong một document, có thể giảm nhu cầu transaction đa document. Nhưng không nên embed quá nhiều dữ liệu chỉ để né transaction nếu kích thước và vòng đời không phù hợp.

### 9.3. Key-value atomicity

Key-value store có thể bảo đảm atomicity cho một command hoặc một số thao tác theo key. Một số hệ thống hỗ trợ transaction, script hoặc compare-and-set. Điều đó không tự bảo đảm nguyên tử xuyên nhiều key trên mọi cluster/shard.

Ví dụ, tăng counter bằng `INCR` là thao tác nguyên tử trên key. Nhưng cập nhật counter, ghi audit ở relational database và gửi event đến broker là workflow nhiều hệ thống; cần outbox/saga hoặc cơ chế phối hợp riêng.

### 9.4. Graph transaction

Graph engine có thể hỗ trợ transaction cho thao tác trên node/edge; mức cô lập và khả năng phân tán tùy engine. Nếu nghiệp vụ cần cập nhật graph và relational database cùng lúc, transaction của graph không tự bao trùm database còn lại.

### 9.5. Chọn consistency theo dữ liệu, không theo nhãn NoSQL

Không phải mọi relational database đều có cùng consistency trong mọi cấu hình replication; cũng không phải mọi NoSQL đều eventual consistency. Một số hệ thống NoSQL cung cấp strong consistency trong phạm vi cụ thể; một số relational triển khai distributed có trade-off riêng.

Hãy xác minh:

1. Ghi được xác nhận ở node nào?
2. Đọc từ primary hay replica?
3. Read-after-write có được bảo đảm không?
4. Khi mất mạng hoặc node, hệ thống ưu tiên availability hay consistency ra sao?
5. Transaction có bao trùm các key/document/partition cần thiết không?

## 10. Index và truy vấn theo mô hình

Chọn database cần xét cả cách truy vấn và khả năng index. Index giúp truy cập nhanh hơn cho pattern cụ thể nhưng tốn dung lượng và làm tăng chi phí ghi/cập nhật.

### 10.1. Relational index

```sql
CREATE INDEX idx_orders_customer_date
ON orders (customer_id, ordered_at DESC);

SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 20
ORDER BY ordered_at DESC
LIMIT 20;
```

Index ghép phù hợp với pattern lọc theo customer và sắp xếp theo ngày. Thứ tự cột index quan trọng; cần kiểm tra execution plan và workload thực tế.

### 10.2. Document index

Document database có thể index field ở cấp cao nhất, field lồng nhau hoặc array theo khả năng sản phẩm. Ví dụ MongoDB:

```javascript
db.orders.createIndex({
  customerId: 1,
  orderedAt: -1
});

db.orders.find({
  customerId: "CUS-20",
  status: "confirmed"
}).sort({ orderedAt: -1 });
```

Nếu truy vấn thường lọc thêm `status`, hãy đánh giá index có `status` theo thứ tự phù hợp. Không tạo index cho mọi field vì index chiếm storage và làm tăng write amplification.

### 10.3. Key-value lookup

Key-value store thường tối ưu đường truy cập bằng primary key. Nếu cần tìm “mọi session của user” hoặc “mọi cart theo trạng thái”, cần thêm index phụ, set/list hoặc một mô hình dữ liệu phụ nếu sản phẩm hỗ trợ.

Đừng giả định có thể truy vấn tùy ý trong value với chi phí thấp. Nếu truy vấn theo field trở thành yêu cầu chính, document hoặc relational store có thể phù hợp hơn.

### 10.4. Graph index và traversal

Graph database thường cần index/constraint cho thuộc tính định danh để bắt đầu traversal từ node phù hợp. Sau điểm bắt đầu, chi phí có thể phụ thuộc degree, độ sâu và số nhánh.

Một truy vấn traversal không giới hạn độ sâu có thể bùng nổ số đường đi. Hãy giới hạn depth, filter sớm, đặt timeout và kiểm tra explain/profile theo engine.

## 11. Hiệu năng, mở rộng và phân vùng

Không nên chọn mô hình chỉ vì một khẩu hiệu như “NoSQL scale ngang tốt hơn”. Khả năng scale phụ thuộc sản phẩm, workload, thiết kế khóa, topology, transaction và năng lực vận hành.

### 11.1. Relational

Có thể scale bằng cách tối ưu index/query, partitioning, read replica, connection pooling, caching, vertical scaling hoặc sharding/distributed SQL tùy DBMS. Khi phân tán dữ liệu, join và transaction qua shard có thể phức tạp hơn.

### 11.2. Document

Có thể phân vùng document theo shard key. Chọn shard key ảnh hưởng phân bố dữ liệu, query targeting và hotspot. Key có cardinality thấp hoặc phân bố lệch có thể khiến một shard chịu tải quá lớn.

### 11.3. Key-value

Key-value store thường dễ phân vùng theo key, nhưng key skew có thể làm một node/shard nóng. Cần thiết kế namespace, hash distribution, hotspot, TTL, eviction và replication theo yêu cầu.

### 11.4. Graph

Graph phân tán có thể khó hơn khi các node liên kết dày đặc qua nhiều partition. Traversal có thể phải đi qua mạng giữa các shard. Cần xem sản phẩm hỗ trợ graph partitioning và distributed traversal ra sao.

### 11.5. Ước lượng bằng đo lường

Benchmark cần dùng dữ liệu và access pattern đại diện:

- Cùng kích thước dữ liệu và phân bố.
- Cùng tỷ lệ đọc/ghi và concurrency.
- Cùng mức durability/replication.
- Đo p50/p95/p99 latency, throughput, error rate và recovery behavior.
- Đo cả lúc tải bình thường, burst, failover và rebuild index.

Một benchmark chỉ đo `GET` theo key không thể dùng để kết luận database đó phù hợp cho truy vấn join hoặc transaction đa thực thể.

## 12. Schema evolution, migration và vòng đời dữ liệu

Schema linh hoạt không loại bỏ công việc quản lý thay đổi. Mỗi mô hình đều cần kế hoạch khi field, quan hệ, format hoặc yêu cầu nghiệp vụ thay đổi.

### 12.1. Relational migration

Migration thường gồm thêm cột nullable, backfill, cập nhật ứng dụng, thêm constraint và loại bỏ cấu trúc cũ theo nhiều bước tương thích. Tránh thay đổi phá vỡ ứng dụng đang chạy mà không có rollout plan.

### 12.2. Document evolution

Document cũ và mới có thể cùng tồn tại. Có thể dùng `schemaVersion`, đọc nhiều phiên bản và migrate dần khi document được cập nhật hoặc qua batch job.

```json
{
  "_id": "ORD-1001",
  "schemaVersion": 2,
  "status": "confirmed",
  "shippingAddress": {
    "city": "Ho Chi Minh City"
  }
}
```

Khi đổi cấu trúc, cần quyết định đọc tương thích ngược, ghi phiên bản mới, backfill toàn bộ hay migrate theo nhu cầu.

### 12.3. Key-value evolution

Key và value serialization là hợp đồng giữa producer/consumer. Khi thay format, có thể version hóa key (`session:v2:{id}`), hỗ trợ đọc cả v1/v2 trong giai đoạn chuyển đổi và đặt lịch xóa key cũ.

### 12.4. Graph evolution

Thay đổi label, relationship type hoặc property cần đánh giá truy vấn traversal, constraint và dữ liệu lịch sử. Nếu một relationship đổi ý nghĩa, hãy version hóa hoặc migrate rõ ràng thay vì âm thầm tái sử dụng type cũ.

## 13. Vận hành, bảo mật và chi phí sở hữu

Database phù hợp về mặt truy vấn nhưng đội ngũ không thể backup, restore hoặc giám sát nó thì vẫn là lựa chọn rủi ro.

Đánh giá:

| Khía cạnh | Câu hỏi vận hành |
| --- | --- |
| Backup/restore | Có backup nhất quán? Có PITR? Đã restore thử và đo RTO chưa? |
| Availability | Replication/failover hoạt động thế nào? Có split-brain hoặc failover caveat không? |
| Monitoring | Theo dõi query, index, memory, disk, replication lag và connection ra sao? |
| Security | Authentication, authorization, encryption, audit và secret rotation có đáp ứng không? |
| Retention | TTL, archive, deletion và legal hold được thực hiện thế nào? |
| Upgrade | Có quy trình nâng cấp, rollback và compatibility test không? |
| Skills | Đội ngũ có kinh nghiệm debug, tune và phục hồi sản phẩm này không? |
| Cost | License, cloud usage, storage, network, backup, support và nhân lực là bao nhiêu? |

### 13.1. Backup không giống nhau giữa các mô hình

- Relational: logical dump, physical backup, WAL/binlog/transaction log và PITR tùy DBMS.
- Document: snapshot/backup theo collection/database/cluster; cần hiểu transaction consistency và index/config metadata.
- Key-value: RDB/AOF hoặc snapshot/replication tùy sản phẩm; cần xác định durability, fsync policy và khả năng mất dữ liệu được chấp nhận.
- Graph: backup engine-aware, transaction log và metadata index/schema theo hướng dẫn sản phẩm.

Không chỉ dựa vào replica hoặc snapshot của cloud mà bỏ qua kiểm tra restore. Hãy xác minh bản backup chứa đúng dữ liệu, index, metadata và quyền cần thiết.

### 13.2. Bảo mật theo mô hình

Phân quyền cần theo least privilege và scope phù hợp:

- Relational: database/schema/table/column/row-level policy tùy DBMS.
- Document: database/collection/role và field-level controls nếu sản phẩm hỗ trợ.
- Key-value: key namespace, command permissions, tenant isolation và secret handling.
- Graph: quyền trên database/label/property/graph hoặc cơ chế tương đương tùy engine.

Không mặc định key khó đoán là cơ chế authorization. Key-value key chứa session/token phải được bảo vệ như credential; document và graph cũng có thể chứa PII hoặc thông tin nhạy cảm.

## 14. Polyglot persistence: dùng nhiều mô hình có chủ đích

Polyglot persistence là cách dùng nhiều loại database/mô hình trong cùng hệ thống, mỗi loại phục vụ một workload phù hợp.

Ví dụ:

| Nhu cầu | Nguồn dữ liệu phù hợp có thể chọn | Vai trò |
| --- | --- | --- |
| Đơn hàng, thanh toán nội bộ | Relational | Nguồn chuẩn cho giao dịch và ràng buộc. |
| Catalog có thuộc tính linh hoạt | Document | Lưu document sản phẩm theo loại. |
| Session và cache | Key-value | Tra cứu theo key, TTL, counter. |
| Recommendation theo quan hệ | Graph | Duyệt user-product-category và quan hệ tương tự. |

Đây là ví dụ kiến trúc, không phải yêu cầu phải triển khai bốn database. Có thể dùng một relational DBMS với JSON, index và cache nếu workload chưa đủ lớn hoặc chưa cần graph chuyên biệt.

### 14.1. Chi phí của polyglot persistence

Mỗi database bổ sung mang theo:

- Hạ tầng, license hoặc cloud service.
- Backup, restore, monitoring và security riêng.
- Kỹ năng vận hành và quy trình incident mới.
- Đồng bộ dữ liệu, event, retry và xử lý sai lệch.
- Consistency giữa source of truth và read model.
- Chi phí migration, test và nâng cấp.

Chỉ thêm database khi có access pattern hoặc yêu cầu kỹ thuật rõ ràng mà mô hình hiện tại không đáp ứng hợp lý.

### 14.2. Xác định source of truth

Nếu order nằm trong relational database nhưng graph có node Order để recommendation, cần xác định:

- Nơi nào là nguồn chuẩn?
- Graph cập nhật bằng CDC, outbox hay batch?
- Độ trễ đồng bộ được chấp nhận bao lâu?
- Khi event mất hoặc trùng thì rebuild/replay thế nào?
- Người dùng cần đọc từ nguồn nào sau khi vừa ghi?

Read model phụ có thể eventual consistent. Không nên dùng graph/cache stale làm căn cứ duy nhất cho thao tác tài chính hoặc kiểm soát tồn kho nếu nghiệp vụ cần consistency mạnh hơn.

### 14.3. Khi nào chưa nên dùng nhiều database?

- Workload còn nhỏ và một relational database đáp ứng tốt.
- Chưa có số liệu chứng minh bottleneck.
- Đội ngũ chưa có quy trình backup/restore cho hệ thống mới.
- Chưa định nghĩa source of truth và cách đồng bộ.
- Chi phí vận hành lớn hơn lợi ích latency/scale dự kiến.

## 15. Quy trình lựa chọn mô hình dữ liệu

Có thể dùng quy trình sau cho một dự án mới:

1. **Mô tả nghiệp vụ:** xác định thực thể, thuộc tính, quan hệ và quy tắc dữ liệu.
2. **Liệt kê access pattern:** ghi các truy vấn/ghi chính, tần suất và độ trễ mục tiêu.
3. **Xác định transaction boundary:** thao tác nào phải nguyên tử? Ranh giới nằm trong một object, nhiều bảng hay nhiều hệ thống?
4. **Xác định consistency:** read-after-write, stale tolerance, replication lag và failover behavior.
5. **Đánh giá cấu trúc dữ liệu:** bảng chuẩn hóa, document aggregate, lookup theo key hay graph traversal?
6. **Đánh giá scale:** kích thước, tốc độ tăng, concurrency, partition/shard key và hotspot.
7. **Đánh giá vận hành:** backup, restore, monitoring, security, upgrade và kỹ năng đội ngũ.
8. **Lập shortlist:** chọn tối đa vài giải pháp phù hợp và nêu trade-off.
9. **Prototype/benchmark:** dùng dữ liệu, query và concurrency đại diện.
10. **Kiểm tra phục hồi:** thử backup/restore và failover trước khi quyết định production.
11. **Ghi quyết định:** lưu lý do chọn, giả định, giới hạn và điều kiện cần đánh giá lại.

### 15.1. Cây quyết định định hướng

```mermaid
flowchart TD
    A["Bắt đầu từ workload"] --> B{"Nhiều transaction và ràng buộc liên bảng?"}
    B -->|Có| C["Ưu tiên đánh giá relational"]
    B -->|Không| D{"Thường đọc/ghi một object lồng nhau?"}
    D -->|Có| E["Đánh giá document"]
    D -->|Không| F{"Chủ yếu tra cứu theo key?"}
    F -->|Có| G["Đánh giá key-value"]
    F -->|Không| H{"Truy vấn thường duyệt nhiều quan hệ?"}
    H -->|Có| I["Đánh giá graph"]
    H -->|Không| J["Làm rõ access pattern và prototype"]
    C --> K["Kiểm tra consistency, scale và vận hành"]
    E --> K
    G --> K
    I --> K
    J --> K
    K --> L["Benchmark và kiểm thử restore"]
    L --> M["Ghi quyết định và trade-off"]
```

Cây quyết định chỉ giúp định hướng shortlist. Một workload có thể phù hợp nhiều mô hình; cần đo lường và xem xét chi phí vận hành trước khi chốt.

## 16. Những sai lầm thường gặp

| Sai lầm | Vì sao không phù hợp | Cách làm tốt hơn |
| --- | --- | --- |
| Chọn NoSQL vì nghĩ SQL không scale | Bỏ qua khả năng scale của relational DBMS và workload thực. | Đo query, contention và growth trước khi đổi mô hình. |
| Chọn document vì JSON dễ viết | Có thể làm phức tạp quan hệ và cập nhật chéo document. | Xác định aggregate, embed/reference và transaction boundary. |
| Dùng key-value cho mọi loại dữ liệu | Truy vấn theo field và quan hệ trở nên khó. | Dùng key-value cho access pattern theo key; chọn mô hình khác cho truy vấn phong phú. |
| Dùng graph vì dữ liệu có quan hệ | FK và join có thể đủ cho quan hệ đơn giản. | Chọn graph khi traversal nhiều bước là workload cốt lõi. |
| Nhúng mọi thứ vào một document | Document phình lớn, cập nhật tranh chấp và lặp dữ liệu. | Embed theo vòng đời/access pattern; reference phần độc lập hoặc tăng không giới hạn. |
| Dùng cache làm nguồn chuẩn | Eviction, stale data hoặc mất cache có thể làm sai nghiệp vụ. | Xác định source of truth và chính sách cache invalidation. |
| Tạo nhiều database quá sớm | Tăng chi phí đồng bộ, backup, security và nhân lực. | Bắt đầu đơn giản; chỉ tách khi có lý do đo được. |
| Bỏ qua consistency | Người dùng có thể đọc dữ liệu cũ hoặc thấy trạng thái nửa chừng. | Viết rõ consistency requirement và test failure scenario. |
| Chỉ benchmark thao tác đơn giản | Kết quả không đại diện workload thật. | Dùng dữ liệu, query, concurrency và durability tương đương production. |
| Quên backup/restore | Hệ thống nhanh nhưng không phục hồi được khi có sự cố. | Diễn tập restore và đo RPO/RTO trước khi triển khai. |

## 17. Bài tập vận dụng có lời giải

### Bài 1 — Giao dịch tài chính

Một hệ thống chuyển tiền cần trừ số dư tài khoản A và cộng số dư B trong cùng một đơn vị nguyên tử. Mô hình nào thường là điểm xuất phát phù hợp?

**Đáp án:** Relational database thường là lựa chọn phù hợp vì transaction, constraint và khóa giúp bảo vệ invariant giữa nhiều bản ghi. Cần đánh giá isolation và thiết kế retry theo DBMS cụ thể.

### Bài 2 — Catalog linh hoạt

Một catalog có sản phẩm điện tử, quần áo và thực phẩm với tập thuộc tính khác nhau. Ứng dụng thường lấy cả đối tượng sản phẩm. Mô hình nào đáng đánh giá?

**Đáp án:** Document model đáng đánh giá vì có thể lưu thuộc tính lồng nhau theo loại sản phẩm. Cần validation, index và quy tắc reference cho dữ liệu dùng chung.

### Bài 3 — Session đăng nhập

Ứng dụng cần lấy session bằng token, cập nhật TTL và xóa khi logout. Mô hình nào phù hợp?

**Đáp án:** Key-value store thường phù hợp vì access pattern là tra cứu theo key và có thể dùng TTL. Token phải được bảo vệ như credential.

### Bài 4 — Recommendation theo quan hệ

Ứng dụng tìm sản phẩm được mua bởi bạn bè của người dùng, sau đó tìm sản phẩm tương tự. Mô hình nào đáng thử?

**Đáp án:** Graph database đáng thử vì truy vấn đi qua nhiều loại relationship. Cần kiểm tra degree, traversal depth và workload; relational hoặc search engine vẫn có thể đáp ứng nếu quy mô và truy vấn đơn giản.

### Bài 5 — Quan hệ một-nhiều đơn giản

Một khách hàng có nhiều đơn hàng. Chỉ vì có quan hệ này có cần graph database không?

**Đáp án:** Không. PK/FK trong relational database thường biểu diễn tốt quan hệ một-nhiều và hỗ trợ truy vấn join đơn giản.

### Bài 6 — Embed hay reference

Địa chỉ giao hàng của đơn phải giữ nguyên như lúc khách đặt, dù khách đổi địa chỉ hồ sơ sau đó. Nên lưu thế nào?

**Đáp án:** Có thể embed snapshot địa chỉ vào order để giữ lịch sử tại thời điểm mua. Hồ sơ địa chỉ hiện tại vẫn có thể lưu riêng trong customer profile.

### Bài 7 — Danh sách con không giới hạn

Một document người dùng có mảng `events` tăng hàng triệu phần tử và mỗi event cần truy vấn độc lập. Có nên tiếp tục embed tất cả?

**Đáp án:** Thường không. Có thể tách event thành collection/bảng riêng, tham chiếu user ID và index theo user/time để tránh document phình lớn và cập nhật tranh chấp.

### Bài 8 — Cache stale

Cache tồn kho chưa được invalidation sau khi đơn mới mua hàng. Có nên dùng giá trị cache đó để quyết định cho phép bán không?

**Đáp án:** Không nếu tồn kho phải chính xác. Cần kiểm tra và cập nhật nguồn chuẩn bằng thao tác nguyên tử/transaction; cache chỉ phục vụ hiển thị nếu chấp nhận stale.

### Bài 9 — Key-value và truy vấn field

Ứng dụng ban đầu lưu profile theo key nhưng nay cần tìm mọi người theo thành phố, tuổi và sở thích. Điều gì cần đánh giá?

**Đáp án:** Key-value thuần theo key không tối ưu truy vấn tùy ý. Có thể cần index phụ/search engine, document database hoặc relational database tùy filter, join và transaction.

### Bài 10 — Denormalization

Một tên sản phẩm được copy vào mọi order item. Khi catalog đổi tên, có nên cập nhật tất cả đơn lịch sử không?

**Đáp án:** Không nhất thiết. Nếu trường đó là snapshot tên/giá tại thời điểm bán, giữ nguyên là đúng nghiệp vụ. Phải phân biệt snapshot lịch sử với bản sao mutable cần đồng bộ.

### Bài 11 — Consistency

Một dashboard recommendation chậm cập nhật 30 giây nhưng giao dịch thanh toán không được phép đọc số dư cũ. Có thể dùng cùng consistency policy cho cả hai không?

**Đáp án:** Không nên mặc định. Recommendation có thể chấp nhận eventual consistency; số dư thanh toán cần consistency/transaction phù hợp với invariant tài chính.

### Bài 12 — Polyglot persistence

Một ứng dụng dùng relational cho order, Redis cho session và graph cho recommendation. Nêu hai vấn đề cần giải quyết.

**Đáp án:** Xác định source of truth và cách đồng bộ/event/replay; thiết kế backup/restore, monitoring, security và vận hành cho từng database. Cần xử lý duplicate/out-of-order event và consistency giữa read model.

### Bài 13 — Scale ngang

Một nhóm chọn document database chỉ vì nghĩ mọi NoSQL đều scale ngang dễ dàng. Thiếu những phân tích nào?

**Đáp án:** Cần phân tích shard key, phân bố key, hotspot, query targeting, transaction, replication, consistency, index, backup/restore, network và vận hành. Khả năng scale phụ thuộc sản phẩm và workload.

### Bài 14 — Đánh giá graph

Một hệ thống chỉ cần tra cứu node theo ID và lấy một quan hệ trực tiếp. Graph database có chắc là lựa chọn tốt nhất không?

**Đáp án:** Không. Nếu quan hệ đơn giản, relational hoặc mô hình khác có thể dễ vận hành hơn. Graph đáng giá khi traversal nhiều bước/pattern là yêu cầu thường xuyên.

### Bài 15 — Viết quyết định kiến trúc

Một nhóm chọn relational database cho order và key-value cho session. Nêu bốn tiêu chí nên ghi vào quyết định.

**Đáp án gợi ý:** (1) Access pattern và lý do chọn; (2) transaction/consistency cần thiết; (3) quy mô, latency và key design/TTL; (4) source of truth, backup/restore, bảo mật, monitoring và chi phí vận hành. Ghi cả trade-off và điều kiện đánh giá lại.

## Ghi nhớ

**Chọn mô hình dữ liệu theo workload và cách ứng dụng truy cập dữ liệu.** Relational phù hợp với dữ liệu có quan hệ rõ, transaction và ràng buộc toàn vẹn. Document phù hợp với aggregate/object lồng nhau và thuộc tính linh hoạt. Key-value phù hợp với tra cứu theo khóa, cache, session và trạng thái tạm. Graph phù hợp khi quan hệ nhiều bước là trọng tâm của truy vấn.

Không có mô hình nào luôn nhanh hơn hoặc scale tốt hơn trong mọi tình huống. Hãy xác định access pattern, transaction boundary, consistency, index, quy mô, khả năng phục hồi và kỹ năng vận hành trước khi quyết định. Embed, reference, normalize hay denormalize đều là lựa chọn có trade-off cần được ghi rõ.

Có thể kết hợp nhiều mô hình khi mỗi loại phục vụ một workload riêng, nhưng cần xác định source of truth, đồng bộ, retry, backup và trách nhiệm vận hành. **Một quyết định tốt là quyết định giải thích được bằng yêu cầu nghiệp vụ, số liệu workload và chi phí sở hữu trong suốt vòng đời hệ thống.**
