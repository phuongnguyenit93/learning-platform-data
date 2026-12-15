# Đối chiếu thiết kế logic với các thao tác đọc và ghi dự kiến

Một thiết kế quan hệ có thể đạt dạng chuẩn hợp lý, khóa chính và khóa ngoại đầy đủ, nhưng khi đưa vào ứng dụng lại gặp ba vấn đề: màn hình danh sách đơn hàng phải truy vấn hàng chục lần, truy vấn báo cáo đọc quá nhiều dữ liệu, và hai khách cùng đặt món hàng cuối cùng đều nhận thông báo thành công.

Các vấn đề đó cho thấy **thiết kế logic đúng chưa đủ để hệ thống hoạt động đúng và hiệu quả**. Cần đối chiếu mô hình dữ liệu với những **thao tác đọc (read)** và **ghi (write)** mà ứng dụng thật sự thực hiện: đọc gì, từ bảng nào, lọc và sắp xếp theo cột nào, cập nhật những đối tượng nào trong một giao dịch, khối lượng bao nhiêu và cần mức nhất quán nào.

Bài học này thuộc chương **Thiết kế quan hệ** của module cơ sở dữ liệu nền tảng. Nội dung kết nối thực thể, quan hệ, khóa và ràng buộc toàn vẹn với SQL, chỉ mục, giao dịch, truy cập đồng thời và vận hành. Ta sẽ dùng một hệ thống bán hàng nhỏ để học **cách kiểm tra một lược đồ trước những nhu cầu truy cập cụ thể**, thay vì chọn bảng hay chỉ mục theo cảm tính.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển yêu cầu nghiệp vụ thành **danh mục thao tác đọc/ghi có đầu vào, đầu ra, tần suất và điều kiện đúng đắn**.
- Đọc lược đồ quan hệ để kiểm tra một thao tác có thể dùng **khóa, khóa ngoại, JOIN, điều kiện lọc và chỉ mục** như thế nào.
- Phát hiện mẫu truy vấn tốn kém như **N+1**, phân trang không ổn định, lấy thừa cột, JOIN làm nhân bản hàng và tổng hợp sai.
- Mô tả **ranh giới giao dịch** của thao tác tạo đơn, trừ tồn kho, hủy đơn và cập nhật trạng thái.
- Đánh giá đánh đổi giữa **chuẩn hóa và phi chuẩn hóa có kiểm soát**, giữa tốc độ đọc và chi phí ghi.
- Lập một **ma trận đối chiếu thiết kế – thao tác – ràng buộc – kiểm thử**, rồi dùng số liệu và kế hoạch thực thi để quyết định có cần thay đổi lược đồ hay không.

## 2. Hai góc nhìn bổ sung: mô hình dữ liệu và khối lượng công việc

### 2.1. Thiết kế logic nói dữ liệu “là gì”

Một **lược đồ quan hệ ở mức logic** xác định:

- Những **thực thể và bảng** cần quản lý.
- Những **thuộc tính** thuộc từng thực thể.
- **Khóa chính, khóa ứng viên, khóa ngoại** và ranh giới của các quan hệ.
- **Bản số**: một khách có nhiều đơn; một đơn có nhiều dòng hàng; một sản phẩm có thể xuất hiện trong nhiều dòng hàng.
- **Ràng buộc toàn vẹn**: duy nhất, không được thiếu, giá trị hợp lệ, các quan hệ phải tồn tại.
- Phụ thuộc dữ liệu và mức **chuẩn hóa** để giảm dư thừa hoặc bất thường cập nhật.

Sơ đồ logic tốt phải giữ đúng **ý nghĩa và tính toàn vẹn** của dữ liệu. Chưa cần xác định tất cả chi tiết engine lưu trữ hoặc chỉ mục ở bước này.

### 2.2. Khối lượng công việc nói ứng dụng “làm gì với dữ liệu”

**Workload** là tập những thao tác hệ thống thực hiện và tần suất, quy mô, điều kiện của chúng. Ví dụ:

- Tra cứu sản phẩm theo mã SKU.
- Đọc 20 đơn mới nhất của một khách.
- Xem chi tiết một đơn cùng các dòng hàng.
- Giữ hàng và tạo đơn trong cùng giao dịch.
- Nhận kết quả thanh toán từ hệ thống bên ngoài.
- Tổng hợp doanh thu theo ngày và đối soát số tiền đã thanh toán.

Mỗi thao tác nên có **hợp đồng truy cập**:

| Câu hỏi | Ý nghĩa khi thiết kế |
|---|---|
| **Đọc hoặc ghi đối tượng nào?** | Chọn bảng, quan hệ và phạm vi giao dịch. |
| **Đầu vào là khóa gì?** | Xác định điều kiện `WHERE`, tìm theo PK, mã nghiệp vụ hay khoảng thời gian. |
| **Trả về bao nhiêu hàng/cột?** | Ước lượng JOIN, dữ liệu truyền, phân trang và chỉ mục. |
| **Tần suất, mức đồng thời, độ lớn?** | Đánh giá điểm nóng, chi phí đọc/ghi và sức chứa. |
| **Cần mới đến mức nào?** | Quyết định đọc từ nguồn ghi hay bản sao, cache hay dữ liệu tổng hợp. |
| **Điều gì phải đúng tuyệt đối?** | Chọn khóa, constraint, transaction và cách xử lý retry. |

**Nguyên tắc:** không tối ưu trước theo giả định rằng “JOIN luôn chậm”, “càng ít bảng càng tốt” hoặc “cứ thêm chỉ mục là nhanh”. Hãy bắt đầu bằng **thao tác cụ thể và kết quả cần bảo đảm**.

## 3. Tình huống xuyên suốt: đặt hàng trực tuyến

Một cửa hàng có quy tắc:

1. Mỗi **khách hàng** có thể đặt nhiều đơn.
2. Một **đơn hàng** thuộc đúng một khách; có nhiều **dòng hàng**.
3. Mỗi dòng hàng tham chiếu một **sản phẩm** và lưu **số lượng, đơn giá tại thời điểm đặt**.
4. Mỗi sản phẩm có số lượng **có thể bán** (`available`) được quản lý trong kho.
5. Đơn mới được tạo ở trạng thái `PENDING_PAYMENT`; khi xác nhận thanh toán hợp lệ sẽ chuyển sang `PAID`; một đơn chưa thanh toán có thể được hủy.
6. Không cho phép bán vượt số lượng có thể bán. Lệnh tạo đơn cần chống **ghi trùng do người dùng bấm lại hoặc hệ thống thử lại**.
7. Khi giá hiện tại của sản phẩm thay đổi, **giá đã chốt trong đơn cũ không tự đổi**.

Ở đây, `available` nghĩa là số lượng còn có thể phân phối cho đơn mới. Khi tạo đơn, hệ thống trừ số lượng đó ngay; nếu đơn bị hủy hợp lệ trước thanh toán thì có thể hoàn lại. Đây là **giả định nghiệp vụ minh họa**: doanh nghiệp thật có thể cần tách hàng tồn vật lý, lượng giữ chỗ, hàng đang vận chuyển và quy trình hoàn hàng.

### 3.1. Sơ đồ quan hệ khởi đầu

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "được mua"
    PRODUCTS ||--|| INVENTORY : "có tồn kho"

    CUSTOMERS {
        bigint customer_id PK
        string customer_code UK
        string display_name
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
        boolean is_active
    }
    INVENTORY {
        bigint product_id PK,FK
        int available
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        string request_key
        string status
        datetime created_at
        datetime paid_at
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price_at_order
    }
```

Sơ đồ giúp nhận diện quan hệ. Nhưng một đường nối `ORDERS–ORDER_ITEMS` **không tự bảo đảm đơn nào cũng có ít nhất một dòng hàng**; điều đó cần quy trình ghi hoặc cơ chế kiểm tra riêng. Tương tự, sơ đồ không tự ngăn **hai giao dịch cạnh tranh cùng trừ tồn kho**.

### 3.2. Lược đồ SQL triển khai minh họa

Các ví dụ thực hành bên dưới sử dụng **PostgreSQL** để có cú pháp nhất quán. Ý tưởng thiết kế có thể áp dụng cho DBMS quan hệ khác, nhưng tên kiểu, cú pháp identity, thời gian, cách khóa và khả năng chỉ mục phải điều chỉnh theo sản phẩm.

```sql
-- PostgreSQL: ví dụ cho môi trường học tập.
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id),
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    request_key VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('PENDING_PAYMENT', 'PAID', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at TIMESTAMPTZ,
    UNIQUE (customer_id, request_key),
    CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Những quyết định logic cần giải thích:**

- `orders.customer_id` là **khóa ngoại**; không lưu tên khách lặp lại trên mọi đơn trừ khi cần snapshot nghiệp vụ.
- `products.sku` là **khóa nghiệp vụ duy nhất**; `product_id` là định danh ổn định dùng trong quan hệ, tránh phải thay tất cả khóa ngoại khi SKU đổi.
- `order_items` giải quyết quan hệ **nhiều–nhiều** giữa đơn và sản phẩm, đồng thời có thuộc tính riêng `quantity`, `unit_price_at_order`.
- `inventory.product_id` vừa là PK vừa FK: trong mô hình này, mỗi sản phẩm có **tối đa một** hàng tồn kho; yêu cầu **phải luôn có hàng tồn kho** cần được đảm bảo trong quy trình tạo sản phẩm.
- `UNIQUE (customer_id, request_key)` giúp nhận diện **cùng một yêu cầu đặt hàng** được gửi lại cho cùng một khách. Nó không tự quyết định kết quả xử lý mọi trường hợp timeout; ứng dụng phải diễn giải lại đơn tương ứng.
- `CHECK (status <> 'PAID' OR paid_at IS NOT NULL)` buộc đơn đã thanh toán có thời điểm thanh toán. Để cấm `paid_at` khi trạng thái `CANCELLED`, cần thêm quy tắc nếu nghiệp vụ thật sự yêu cầu.

Tất cả khóa chính trong ví dụ được DBMS sinh tự động. Nếu hệ sử dụng ID phân tán, cách sinh có thể thay đổi nhưng **ngữ nghĩa khóa và quan hệ** vẫn cần giữ.

## 4. Viết danh mục thao tác trước khi quyết định chỉ mục

### 4.1. Ma trận workload đầu tiên

Các con số dưới đây là **giả định để luyện cách phân tích**, không phải số đo của một hệ thống thực tế.

| ID | Thao tác | Hình thức | Đầu vào chính | Quy mô/tần suất giả định | Yêu cầu đúng đắn |
|---|---|---|---|---|---|
| R01 | Tra cứu sản phẩm khi nhập mã SKU | Đọc | `sku` | Rất thường xuyên; 1 sản phẩm/lần | SKU khớp chính xác; chỉ hiển thị hàng còn kinh doanh. |
| R02 | Xem chi tiết đơn | Đọc | `order_id`, người dùng hiện tại | Thường xuyên; 1 đơn + 1..N dòng | Không lộ đơn người khác; giá trong đơn là giá chốt. |
| R03 | Xem 20 đơn gần nhất của khách | Đọc | `customer_id`, con trỏ trang | Thường xuyên; phân trang | Thứ tự ổn định, không nhân dòng vì JOIN. |
| R04 | Báo cáo doanh thu theo ngày | Đọc tổng hợp | Khoảng thời gian thanh toán | Ít hơn nhưng đọc nhiều dữ liệu | Không đếm đôi; quy tắc doanh thu minh bạch. |
| R05 | Xem khả năng bán hiện tại | Đọc | `product_id` | Rất thường xuyên | Có thể dùng để hiển thị, **không phải xác nhận đặt hàng**. |
| W01 | Tạo đơn và giữ hàng | Ghi nhiều bảng | Khách, các dòng hàng, request key | Thường xuyên; có đồng thời | Không trùng đơn/giữ hàng, không âm tồn kho. |
| W02 | Ghi nhận thanh toán | Ghi | Đơn, mã giao dịch/callback | Theo sự kiện bên ngoài | Đúng trạng thái, xử lý callback lặp. |
| W03 | Hủy đơn chưa thanh toán | Ghi nhiều bảng | `order_id` | Ít hơn W01 | Hoàn hàng đúng một lần, không hủy nhầm đơn đã trả tiền. |
| W04 | Cập nhật giá hiện tại | Ghi | `product_id`, giá mới | Tương đối ít | Giá cũ trong đơn đã chốt không đổi. |

Ma trận cho biết thứ tự ưu tiên: **R03 có thể cần chỉ mục theo khách và thời gian; W01 cần giao dịch bảo vệ tồn kho**. Đó là hai loại vấn đề khác nhau, không thể giải quyết chỉ bằng thêm một cột hoặc chỉ mục.

### 4.2. Đặt câu hỏi về kích thước và phân bố dữ liệu

Ví dụ một kịch bản lập kế hoạch:

| Đối tượng | Giả định dung lượng/tăng trưởng | Ý nghĩa |
|---|---|---|
| `customers` | 300 nghìn khách, tăng đều | Tra cứu mã khách thường ít hàng; mỗi khách có số đơn rất khác nhau. |
| `products` | 50 nghìn sản phẩm | SKU cần tra cứu duy nhất; lọc tên sản phẩm có yêu cầu khác. |
| `orders` | 5 triệu đơn, tăng hàng ngày | Trang lịch sử theo khách và thời gian là đường truy cập chính. |
| `order_items` | Trung bình 3 dòng/đơn | JOIN toàn bộ 5 triệu đơn với khoảng 15 triệu dòng có thể tốn kém. |
| `inventory` | Một hàng/sản phẩm trong ví dụ | Cạnh tranh ghi có thể tập trung vào một số mặt hàng bán chạy. |

**Trung bình không mô tả đầy đủ tải thực tế.** Một khách doanh nghiệp có thể có hàng trăm nghìn đơn, còn đa số chỉ có vài đơn; một sản phẩm khuyến mại có thể tạo hàng nghìn yêu cầu cạnh tranh. Cần đo **phân bố**, giờ cao điểm, độ trễ p95/p99, không chỉ tổng số dòng.

Nếu chưa có số liệu sản xuất, có thể tạo dữ liệu thử với kích thước và độ lệch giống kịch bản dự kiến. Không nên khẳng định lược đồ “đủ nhanh” dựa trên vài chục bản ghi mẫu.

## 5. Đối chiếu các thao tác đọc với thiết kế logic

### 5.1. R01 — Tra cứu một sản phẩm theo mã nghiệp vụ

```sql
SELECT product_id, sku, product_name, current_price
FROM products
WHERE sku = :sku
  AND is_active = TRUE;
```

**Đối chiếu với lược đồ:**

- `sku` được khai báo `UNIQUE` và `NOT NULL`, nên về nghiệp vụ trả tối đa một sản phẩm, với điều kiện so sánh chuỗi phù hợp.
- Chỉ mục phục vụ `UNIQUE` thường giúp tra cứu theo SKU hiệu quả; không cần tạo thêm chỉ mục trùng hệt trước khi đo.
- `is_active` kiểm soát hàng còn kinh doanh. Việc sản phẩm còn kinh doanh **không đồng nghĩa còn số lượng có thể bán**; cần xem tồn kho nếu màn hình muốn hiển thị.

Nếu nghiệp vụ muốn tìm theo **một phần tên** bằng `ILIKE '%sua%'` trong PostgreSQL, chỉ mục B-tree của SKU không giúp giải quyết trực tiếp. Có thể cần chỉ mục/tính năng tìm kiếm phù hợp (ví dụ trigram hoặc full-text search, tùy nhu cầu). **Không nên thay khóa chính bằng tên sản phẩm** để giải quyết việc tìm kiếm.

### 5.2. R02 — Đọc chi tiết đơn và tránh truy vấn N+1

Một cách triển khai kém:

```text
1 truy vấn SELECT orders WHERE order_id = ...
1 truy vấn SELECT order_items WHERE order_id = ...
N truy vấn SELECT products WHERE product_id = ... cho N dòng hàng
```

Nếu một đơn có 30 dòng, ứng dụng có thể tạo đến hàng chục lượt truy cập DBMS. Đây là **mẫu N+1**: phần lớn thời gian mất vào nhiều vòng trao đổi và điều phối, không phải phép JOIN đơn lẻ.

Truy vấn có thể lấy dữ liệu liên quan trong một lượt:

```sql
SELECT o.order_id,
       o.customer_id,
       o.status,
       oi.line_no,
       oi.product_id,
       p.sku,
       p.product_name,
       oi.quantity,
       oi.unit_price_at_order
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id = :order_id
  AND o.customer_id = :authenticated_customer_id
ORDER BY oi.line_no;
```

**Những điều cần kiểm tra:**

- `o.order_id` là PK; `order_items` có PK `(order_id, line_no)` nên thuận tiện truy vấn theo `order_id`.
- `p.product_id` là PK; JOIN tới sản phẩm có mục tiêu hiển thị tên/SKU **hiện tại**. Nếu cần tên/SKU **tại lúc đặt**, phải lưu snapshot hoặc lịch sử đúng nghiệp vụ.
- `oi.unit_price_at_order` là **đơn giá tại thời điểm đặt**, không lấy `products.current_price` để tính lại đơn cũ.
- Điều kiện `o.customer_id = :authenticated_customer_id` là một phần kiểm soát quyền đơn giản cho ví dụ mỗi đơn thuộc một khách. Hệ thống thực tế cần chính sách quyền phù hợp với vai trò quản trị, nhân viên và chủ sở hữu.

**Kết quả có một hàng trên mỗi dòng hàng**, nên thông tin đơn bị lặp lại ở các hàng kết quả JOIN. Ứng dụng có thể nhóm chúng thành một đơn có mảng dòng hàng; đừng hiểu “JOIN trả nhiều hàng” là DBMS đã nhân bản bản ghi đơn trong bảng gốc.

Nếu đơn có khả năng chưa có dòng hàng do trạng thái tạo dở, `INNER JOIN` sẽ không trả đơn đó. Ứng dụng cần quyết định có cho phép đơn trống hay không; nếu cần hiển thị trạng thái tạo dở, có thể truy vấn phần đầu đơn riêng hoặc dùng `LEFT JOIN` phù hợp.

### 5.3. R03 — Danh sách đơn gần đây và phân trang ổn định

Truy vấn thường gặp:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Một chỉ mục phù hợp với **điều kiện lọc và thứ tự sắp xếp** ở PostgreSQL có thể là:

```sql
CREATE INDEX idx_orders_customer_time
ON orders (customer_id, created_at DESC, order_id DESC);
```

Tại sao chọn thứ tự cột?

1. `customer_id` thường dùng điều kiện bằng để giới hạn phạm vi.
2. `created_at DESC` phản ánh thứ tự đơn mới nhất trước.
3. `order_id DESC` phân định ổn định khi nhiều đơn có cùng `created_at`.

Đây là ví dụ **thiết kế chỉ mục từ thao tác truy vấn**. Nếu phần lớn truy vấn lại lọc theo trạng thái toàn hệ thống và ngày, chỉ mục phù hợp có thể khác. Một chỉ mục không tự động tối ưu cho mọi `WHERE` và `ORDER BY`.

**Phân trang kiểu OFFSET:**

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20000;
```

`OFFSET` lớn có thể khiến DBMS phải duyệt hoặc xử lý nhiều hàng trước khi bỏ qua; khi có đơn mới được thêm giữa hai lần tải, trang có thể **lặp hoặc thiếu một số đơn**.

**Phân trang theo con trỏ (keyset pagination):**

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = :customer_id
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND order_id < :last_order_id
       )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Con trỏ được lấy từ **hàng cuối của trang trước**, gồm `created_at` và `order_id`. Trong PostgreSQL, có thể diễn đạt ngắn bằng phép so sánh bộ giá trị:

```sql
AND (created_at, order_id) < (:last_created_at, :last_order_id)
```

Phải thống nhất kiểu dữ liệu của con trỏ; bảo vệ con trỏ nếu client không được tự điều chỉnh phạm vi truy cập. Keyset giúp tránh nhiều vấn đề của `OFFSET` sâu, nhưng **không tự đảm bảo ảnh chụp bất biến qua nhiều yêu cầu** nếu dữ liệu bị sửa hoặc thứ tự có thể đổi. Việc xóa, đổi thời điểm hay chính sách phân trang vẫn cần được xác định.

**Một lỗi quan trọng:** đừng phân trang trực tiếp kết quả `JOIN orders–order_items` rồi mới nhóm thành đơn. Một đơn có 15 dòng có thể chiếm 15 hàng trong trang `LIMIT 20`, khiến trang chỉ chứa vài đơn hoặc cắt ngang một đơn. Hãy **lấy danh sách ID đơn trước**, sau đó lấy chi tiết dòng hàng cho những ID đó.

### 5.4. R04 — Báo cáo không được đếm đôi vì JOIN

Giả sử một đơn có hai dòng hàng:

| order_id | line_no | quantity | unit_price_at_order |
|---:|---:|---:|---:|
| 9001 | 1 | 1 | 120000 |
| 9001 | 2 | 2 | 50000 |

Giá trị các dòng là **120.000 + 2 × 50.000 = 220.000** theo ví dụ chưa có giảm giá, phí vận chuyển và thuế.

Câu truy vấn đúng để tính tổng giá trị hàng theo đơn:

```sql
SELECT oi.order_id,
       SUM(oi.quantity * oi.unit_price_at_order) AS item_total
FROM order_items AS oi
WHERE oi.order_id = :order_id
GROUP BY oi.order_id;
```

Không nên dùng giá hiện tại của sản phẩm trong phép tổng, vì giá có thể đã thay đổi.

Giả sử mỗi đơn có một số tiền thanh toán lưu trong bảng `payments` và ta JOIN `orders`, `order_items`, `payments` mà **không biết bội số quan hệ**, tổng số có thể bị nhân lên. Ví dụ, một đơn có 3 dòng và 2 lần thử thanh toán sẽ tạo 6 hàng khi JOIN tự nhiên trên `order_id`; cộng tiền thanh toán hoặc giá trị đơn mà không gom đúng cấp độ sẽ **đếm trùng**.

**Nguyên tắc đối chiếu:** trước khi `SUM` hoặc `COUNT`, phải xác định **một hàng đầu vào đang đại diện cho điều gì**. Có thể tổng hợp dòng hàng theo `order_id` trong CTE rồi JOIN kết quả đã gom một-hàng-mỗi-đơn, hoặc tính theo mô hình sự kiện thanh toán với quan hệ được định nghĩa rõ.

Trong mô hình của bài, có thể lập báo cáo **giá trị hàng của các đơn có trạng thái PAID theo ngày ghi nhận thanh toán**:

```sql
-- PostgreSQL; ngày được quy về UTC trong ví dụ.
SELECT (o.paid_at AT TIME ZONE 'UTC')::date AS paid_day_utc,
       SUM(oi.quantity * oi.unit_price_at_order) AS gross_item_value
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.status = 'PAID'
  AND o.paid_at >= :from_instant
  AND o.paid_at < :to_instant
GROUP BY (o.paid_at AT TIME ZONE 'UTC')::date
ORDER BY paid_day_utc;
```

Giá trị này được đặt tên **`gross_item_value`**, không mặc định là **doanh thu kế toán thuần**: nếu có hoàn tiền, giảm giá, VAT, phí giao hàng, thanh toán thất bại hoặc chênh lệch thời điểm ghi nhận, cần mô hình nghiệp vụ và công thức báo cáo riêng. **Đặt tên số liệu đúng ý nghĩa là một phần của thiết kế logic.**

Báo cáo đọc lượng dữ liệu lớn có thể cần chỉ mục theo `paid_at`, bảng tổng hợp hoặc kho dữ liệu. Nhưng trước tiên phải xác định **công thức đúng**, rồi mới tối ưu hiệu năng.

### 5.5. R05 — Đọc tồn kho để hiển thị khác với xác nhận đặt hàng

```sql
SELECT i.product_id, i.available
FROM inventory AS i
WHERE i.product_id = :product_id;
```

Truy vấn này phù hợp để **hiển thị tình trạng tham khảo**. Tuy nhiên, giữa lúc đọc và lúc khách bấm xác nhận, người khác có thể đã mua sản phẩm. Vì vậy **không được dùng kết quả đọc trước đó như bằng chứng chắc chắn đủ hàng khi ghi**.

Đối với thao tác tạo đơn, điều kiện còn hàng phải được kiểm tra tại **mốc ghi có bảo vệ đồng thời**, ví dụ bằng một câu `UPDATE` có điều kiện bên trong giao dịch.

## 6. Đối chiếu thao tác ghi với phạm vi giao dịch

### 6.1. W01 — Tạo đơn không bán vượt kho

Một thao tác tạo đơn có thể tác động đồng thời tới:

- `orders`: tạo bản ghi đơn.
- `order_items`: tạo những dòng hàng đã xác nhận.
- `inventory`: giảm số lượng có thể bán của từng sản phẩm.
- Quy tắc chống trùng: cùng một khách và `request_key` không được tạo hai đơn khác nhau.

Nếu cập nhật `inventory` thành công nhưng thêm `orders` thất bại, tồn kho sẽ sai. Nếu thêm đơn thành công nhưng trừ kho thất bại, hệ thống có thể xác nhận đơn không thể thực hiện. Do đó, những thay đổi này cần **một phạm vi giao dịch nhất quán** trên cùng DBMS hỗ trợ ACID.

Một đoạn SQL minh họa cho **một sản phẩm**:

```sql
BEGIN;

-- Câu lệnh dưới vừa kiểm tra vừa trừ hàng ở mốc ghi.
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;

-- Ứng dụng kiểm tra số hàng đã cập nhật:
-- 1: có đủ số lượng và trừ thành công.
-- 0: không đủ hàng hoặc không có sản phẩm -> ROLLBACK.

INSERT INTO orders (customer_id, request_key, status)
VALUES (:customer_id, :request_key, 'PENDING_PAYMENT')
RETURNING order_id;

-- Ứng dụng dùng order_id vừa nhận được và đơn giá đã xác định.
INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_at_order
)
VALUES (:new_order_id, 1, :product_id, :quantity, :agreed_unit_price);

COMMIT;
```

Đây là **sơ đồ điều khiển có SQL minh họa**, chưa phải đoạn mã tự đủ cho ứng dụng sản xuất. Ứng dụng phải kiểm tra `:quantity > 0`, tham số thuộc đúng miền, sản phẩm đang hoạt động, giá được chấp nhận, khách có quyền tạo đơn, trạng thái rollback khi lỗi và cách thử lại. Giá `:agreed_unit_price` cần được xác định theo **chính sách chốt giá và giao dịch**; không nhận giá tùy ý từ client rồi ghi thẳng.

Câu `UPDATE ... WHERE available >= :quantity` giúp phép **kiểm tra và trừ tồn kho diễn ra trong một thao tác ghi có điều kiện**. Với PostgreSQL và nhiều DBMS giao dịch có cơ chế khóa hàng/điều phối phù hợp, hai lệnh ghi tranh chấp cùng hàng tồn kho không thể đơn giản cùng trừ dựa trên bản đọc cũ mà bỏ qua điều kiện. Tuy vậy, hệ thống vẫn phải xử lý chờ khóa, deadlock, timeout, cách rollback và các thay đổi khác với hàng tồn kho.

### 6.2. Một đơn có nhiều sản phẩm: điều gì phải cùng thành công?

Giả sử đơn chứa ba sản phẩm. Quy tắc ví dụ là **có đủ cả ba mới tạo đơn**. Ứng dụng phải thực hiện:

1. Xác thực và gộp các dòng trùng `product_id` theo quy tắc nghiệp vụ, kiểm tra `quantity` dương.
2. Kiểm tra sản phẩm hợp lệ và chốt đơn giá theo chính sách.
3. Mở giao dịch, thực hiện `UPDATE inventory` có điều kiện cho **từng sản phẩm**, kiểm tra số hàng ảnh hưởng.
4. Nếu **bất kỳ sản phẩm nào** thiếu số lượng hoặc ghi lỗi: `ROLLBACK` toàn bộ.
5. Nếu tất cả thành công: chèn `orders` và toàn bộ `order_items`.
6. `COMMIT`; chỉ sau khi commit thành công mới thông báo tạo đơn thành công.

Trong các hệ DBMS có khóa hàng, cập nhật các sản phẩm theo **thứ tự `product_id` cố định** có thể giúp giảm một số dạng deadlock khi nhiều giao dịch cùng cập nhật nhiều hàng. Tuy nhiên, không thể đảm bảo không còn deadlock; cần có cơ chế phát hiện lỗi và thử lại toàn bộ giao dịch theo chính sách an toàn.

**Đơn giá lịch sử:** `unit_price_at_order` lưu snapshot. Nếu giá sản phẩm thay đổi trong lúc đang đặt hàng, ứng dụng phải định nghĩa rõ “giá được chốt lúc nào”: lúc thêm vào giỏ, lúc xác nhận checkout hay trong giao dịch? Có thể cần phiên bản giá, thời hạn báo giá hoặc cơ chế chốt giá; không dùng khóa ngoại để giả định giá luôn ổn định.

### 6.3. Chống gửi trùng bằng request key

Khi khách bấm hai lần hoặc API timeout, hai yêu cầu có thể mang cùng `request_key`. Ràng buộc:

```sql
UNIQUE (customer_id, request_key)
```

ngăn tạo **hai hàng đơn** có cùng khóa yêu cầu trong phạm vi khách. Nhưng còn một số trách nhiệm của ứng dụng:

- `request_key` phải đại diện cho **cùng một yêu cầu nghiệp vụ** và được gửi lại nguyên giá trị khi retry.
- Nếu lần đầu đã `COMMIT` nhưng phản hồi thất lạc, lần sau cần **truy vấn đơn đã tạo và trả kết quả nhất quán**, không trừ kho lại.
- Nếu gặp lỗi `UNIQUE` sau khi đã trừ kho trong **cùng giao dịch**, phải rollback để không giữ hàng lần thứ hai.
- Nếu client dùng lại request key cho **một giỏ hàng khác**, cần chính sách phát hiện dữ liệu yêu cầu không khớp, ví dụ lưu dấu vân tay nội dung yêu cầu và từ chối thao tác khác.
- Nếu có lỗi mạng ngay khi `COMMIT`, trạng thái thành công có thể **không xác định từ phía client**; phải đối chiếu qua khóa yêu cầu trước khi thử ghi lại.

**Khóa chính của đơn** và **request key** khác mục đích: khóa chính định danh một đơn; request key định danh một ý định thao tác có thể bị gửi lại.

### 6.4. W02 — Ghi nhận thanh toán không chỉ là một UPDATE

Đơn thanh toán qua nhà cung cấp bên ngoài không thể mặc định đặt lời gọi API thanh toán vào cùng một giao dịch ACID với `orders`. Có thể xảy ra:

- Nhà cung cấp xác nhận thanh toán thành công nhưng ứng dụng mất kết nối trước khi ghi `PAID`.
- Nhà cung cấp gửi **webhook lặp** hoặc gửi trễ.
- Thông điệp về đơn đã hủy đến trước một thông điệp thanh toán cũ.
- Ứng dụng retry sau timeout và không biết thao tác trước đã hoàn tất hay chưa.

Luồng xử lý cần **xác minh nguồn thông tin thanh toán**, lưu mã sự kiện/giao dịch duy nhất khi thích hợp, kiểm tra chuyển trạng thái và dùng giao dịch DBMS để bảo vệ các thay đổi cục bộ.

Ví dụ lệnh chuyển trạng thái có điều kiện:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = :verified_paid_at
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;
```

**Một hàng được cập nhật** nghĩa là đơn được chuyển từ trạng thái chờ sang đã trả tiền tại thời điểm câu lệnh thành công. **Không có hàng** có thể do đơn không tồn tại, đã thanh toán, đã hủy hoặc trạng thái khác; ứng dụng phải đọc lại trạng thái để xử lý chính xác, không tự kết luận “thanh toán thất bại”.

Đối với hệ thống thực tế, quản lý giao dịch tiền, hoàn tiền, thuế và đối soát thường cần **bảng payment/ledger độc lập với đơn**, ràng buộc duy nhất trên mã sự kiện, nhật ký và cơ chế chống xử lý lặp. Bài này tập trung kiểm tra **sự phù hợp giữa quan hệ và thao tác**, không xây dựng đầy đủ hệ thống kế toán.

### 6.5. W03 — Hủy đơn và trả hàng đúng một lần

Một đơn ở trạng thái `PENDING_PAYMENT` có thể được hủy; nếu hàng đã bị trừ `available` lúc tạo đơn, việc hủy cần trả lại lượng đã giữ. Lỗi thường gặp là **hai yêu cầu hủy cùng cộng lại số lượng hai lần**.

Luồng hợp lý trong cùng một giao dịch:

1. Chuyển `orders.status` từ `PENDING_PAYMENT` sang `CANCELLED` bằng `UPDATE ... WHERE status = 'PENDING_PAYMENT' RETURNING ...`.
2. Chỉ khi **chuyển trạng thái thành công**, cập nhật `inventory.available` theo số lượng trong `order_items` của đúng đơn.
3. `COMMIT` các thay đổi. Nếu không có đơn chuyển trạng thái, không tự động cộng lại tồn kho.

Ví dụ bước chuyển trạng thái:

```sql
BEGIN;

UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;

-- Nếu trả về 1 hàng: hoàn kho theo order_items,
-- rồi COMMIT khi tất cả thành công.
-- Nếu trả về 0 hàng: không hoàn kho tự động;
-- kiểm tra trạng thái, rollback hoặc kết thúc theo thiết kế.

COMMIT;
```

Đây vẫn là **pseudocode có SQL**, vì nhánh xử lý và việc hoàn kho nhiều dòng phải được ứng dụng thực hiện có kiểm tra. Nếu nghiệp vụ hỗ trợ hủy sau thanh toán, phải xử lý hoàn tiền và trạng thái riêng, không “chỉ sửa `PAID` thành `CANCELLED`”.

### 6.6. W04 — Cập nhật giá và tính bất biến của lịch sử

Giả sử giá sản phẩm `501` đổi từ `120000` lên `150000`:

```sql
UPDATE products
SET current_price = 150000.00
WHERE product_id = 501;
```

Nếu chi tiết đơn cũ tính tổng bằng `current_price`, màn hình sẽ bất ngờ hiển thị số tiền khác ban đầu. Trong thiết kế hiện tại, `order_items.unit_price_at_order` giữ giá đã chốt. Điều này là một dạng **sao chép có chủ đích thông tin theo thời điểm**, không phải “trùng cột vô nghĩa”.

Tuy nhiên, nếu giá lúc đặt còn kèm giảm giá, tỷ giá, thuế hoặc quy định phí, có thể cần lưu **những thành phần giá đã được chốt** để tính và đối soát đúng. Chỉ lưu một cột giá đơn vị chưa đủ cho mọi quy tắc tài chính.

## 7. Từ truy vấn thực tế đến chiến lược chỉ mục

### 7.1. Ma trận đường truy cập

| Truy vấn/thao tác | Điều kiện và thứ tự quan trọng | Chỉ mục/ràng buộc ứng viên | Lưu ý đánh đổi |
|---|---|---|---|
| R01: sản phẩm theo SKU | `WHERE sku = ...` | `UNIQUE(products.sku)` đã có chỉ mục tương ứng. | Tránh tạo thêm chỉ mục tương đương. |
| R02: chi tiết đơn | `orders.order_id`, `order_items.order_id` | PK `orders(order_id)` và PK `order_items(order_id, line_no)`. | JOIN sản phẩm qua PK; không cần đọc toàn bộ bảng. |
| R03: 20 đơn mới nhất | `customer_id` + `created_at DESC` + `order_id DESC` | `(customer_id, created_at DESC, order_id DESC)`. | Thêm chỉ mục làm tăng chi phí chèn đơn và lưu trữ. |
| R04: báo cáo thanh toán | `paid_at` theo khoảng, `status = 'PAID'` | Cân nhắc index theo `paid_at` hoặc partial index của PostgreSQL khi có số liệu. | Tổng hợp nhiều hàng có thể vẫn cần quét lượng lớn dữ liệu. |
| R05: tồn kho hiện tại | `product_id` | PK `inventory(product_id)`. | Tìm theo PK nhanh không tự ngăn bán vượt kho. |
| W01: giữ kho | `WHERE product_id = ... AND available >= ...` | PK `inventory(product_id)`, cộng giao dịch và điều kiện ghi. | Chỉ mục không thay thế kiểm soát đồng thời. |
| Tra cứu đơn của khách | `orders.customer_id` | Chỉ mục R03 có tiền tố `customer_id`. | Không nhất thiết cần thêm index đơn cột tương đương. |
| Tìm đơn theo sản phẩm | `order_items.product_id` | Có thể cần index riêng theo `product_id` nếu nghiệp vụ yêu cầu. | FK không bảo đảm tự sinh chỉ mục phía bảng con trên mọi DBMS. |

**Chỉ mục được thiết kế theo tập các câu truy vấn thực tế**. Thêm tất cả chỉ mục có thể nghĩ ra không giúp ứng dụng luôn nhanh hơn; mỗi chỉ mục còn phải bảo trì khi `INSERT`, `UPDATE` và `DELETE`.

### 7.2. Tại sao thứ tự các cột của chỉ mục quan trọng?

Với PostgreSQL B-tree:

```sql
CREATE INDEX idx_orders_customer_time
ON orders (customer_id, created_at DESC, order_id DESC);
```

Chỉ mục này được đề xuất cho truy vấn **lọc theo khách, rồi sắp xếp thời điểm**. Nếu một màn hình quản trị chỉ có:

```sql
SELECT order_id
FROM orders
WHERE status = 'PENDING_PAYMENT'
ORDER BY created_at DESC
LIMIT 50;
```

thì chỉ mục bắt đầu bằng `customer_id` chưa chắc phù hợp. Không thể dùng một chỉ mục duy nhất để giải quyết mọi kết hợp cột lọc và sắp xếp.

Nếu truy vấn đơn chờ thanh toán xuất hiện liên tục và số lượng đơn chờ tương đối nhỏ, có thể thử **partial index** của PostgreSQL:

```sql
CREATE INDEX idx_orders_pending_recent
ON orders (created_at DESC, order_id DESC)
WHERE status = 'PENDING_PAYMENT';
```

Lợi thế là chỉ lưu các hàng theo điều kiện, nhưng mỗi lần trạng thái đơn đổi, chỉ mục vẫn phải được bảo trì. Khả năng sử dụng chỉ mục còn phụ thuộc kiểu truy vấn, biểu thức điều kiện, tham số và cách lập kế hoạch của PostgreSQL.

### 7.3. Không mặc định mọi khóa ngoại có chỉ mục phía bảng con

Trong PostgreSQL, khai báo `FOREIGN KEY` **không tự động luôn tạo một chỉ mục trên các cột tham chiếu ở bảng con**. Bên được tham chiếu phải có cơ chế khóa hợp lệ; còn chỉ mục trên cột FK của bảng con thường cần thiết kế theo truy vấn và chi phí kiểm tra quan hệ.

Ví dụ, PK `order_items(order_id, line_no)` hỗ trợ truy vấn theo `order_id` ở tiền tố. Nhưng nếu quản trị viên cần tìm tất cả đơn có sản phẩm `501`, có thể cần:

```sql
CREATE INDEX idx_order_items_product
ON order_items (product_id, order_id);
```

Thêm chỉ mục này chỉ nên làm khi truy vấn theo sản phẩm đủ thường xuyên hoặc đủ tốn kém. Nó làm tăng chi phí chèn dòng đơn — thao tác W01 đang là đường ghi quan trọng.

### 7.4. Đừng chỉ hỏi “có index hay không”

Một truy vấn không nhanh có thể do:

- Số lượng hàng phù hợp quá lớn: dù có chỉ mục, vẫn phải đọc và trả nhiều dữ liệu.
- Thống kê cũ hoặc phân bố dữ liệu lệch khiến bộ tối ưu chọn kế hoạch không phù hợp.
- Áp dụng hàm lên cột hoặc đổi collation làm giảm khả năng dùng chỉ mục sẵn có.
- Truy vấn lấy nhiều cột không cần thiết khiến I/O và lưu lượng mạng tăng.
- Phân trang quá sâu hoặc dùng `ORDER BY` không ổn định.
- Tranh chấp khóa giữa các giao dịch, không phải thiếu index.
- Báo cáo JOIN và tổng hợp hàng triệu dòng khi nhu cầu thực tế chỉ cần số liệu theo ngày.

Vì vậy, phải **đo chi phí và kế hoạch thực thi** trước khi thêm cấu trúc vật lý.

## 8. Kiểm tra bằng dữ liệu mẫu, EXPLAIN và phép đo

### 8.1. Bộ dữ liệu nhỏ để kiểm tra tính đúng

Trước khi tối ưu, hãy thử các tình huống sau:

| Dữ liệu mẫu | Yêu cầu cần đúng |
|---|---|
| Khách 101 chưa có đơn | R03 trả danh sách rỗng; không lỗi khi JOIN. |
| Khách 102 có 2 đơn cùng thời điểm | R03 có thứ tự rõ nhờ `order_id`, không phụ thuộc thứ tự ngầm định. |
| Đơn 9001 có 2 dòng, tổng hàng 220.000 | R02 trả 2 dòng; phép SUM theo giá lúc đặt cho kết quả 220.000. |
| SKU `SP-01` đã đổi giá hiện tại | Đơn 9001 vẫn giữ `unit_price_at_order` ban đầu. |
| Hàng 501 có `available = 1` | Hai giao dịch đặt mỗi giao dịch một đơn không thể cùng giữ một đơn vị hàng. |
| Một request key được gửi hai lần | Tối đa một đơn thuộc cùng khách và request key; không trừ kho lặp. |
| Đơn đã `CANCELLED` nhận lại yêu cầu hủy | Không hoàn kho thêm lần nữa. |
| Một callback thanh toán đến sau khi đơn bị hủy | Không tự chuyển sai sang `PAID`; quy trình đối soát xử lý trạng thái. |

Những trường hợp này kiểm tra **ngữ nghĩa truy vấn, giao dịch và ràng buộc**, chứ chưa đánh giá hiệu năng trên hàng triệu bản ghi. Hai loại kiểm thử phải được tách bạch.

### 8.2. Dữ liệu lớn để kiểm tra khả năng mở rộng

Với bộ dữ liệu sinh tải, nên kiểm soát:

- **Phân bố khách–đơn:** nhiều khách ít đơn, một nhóm nhỏ có rất nhiều đơn.
- **Phân bố số dòng/đơn:** có đơn 1 dòng, có đơn 50–100 dòng.
- **Phân bố trạng thái:** đa số đã thanh toán hay còn chờ? Tỷ lệ ảnh hưởng partial index.
- **Mức cạnh tranh tồn kho:** một sản phẩm thường vs. một sản phẩm cực kỳ “nóng”.
- **Tốc độ thay đổi:** đơn mới liên tục được thêm trong lúc xem phân trang và báo cáo.
- **Tỷ lệ đọc/ghi và nhu cầu báo cáo:** tải đọc từ màn hình giao dịch khác với truy vấn tổng hợp chạy theo lịch.

Một phép kiểm tra thực tế là đo cùng một truy vấn khi khách có 3 đơn và khi khách có 300 nghìn đơn. Sự khác biệt này quan trọng hơn một “số hàng trung bình” chung chung.

### 8.3. Dùng EXPLAIN theo DBMS

PostgreSQL có thể hiển thị kế hoạch và chi phí thực thi:

```sql
-- PostgreSQL: dùng dữ liệu thử, không áp dụng mù quáng ở production.
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Các điểm cần đọc:

- DBMS quét **bảng** hay **chỉ mục**, theo con đường nào?
- Ước lượng số hàng có gần với số hàng thực tế không?
- Có bước `Sort` riêng hay sử dụng được thứ tự từ chỉ mục?
- Có đọc rất nhiều hàng rồi mới giữ lại 20 hàng không?
- Các thống kê `BUFFERS` và thời gian thực thi thể hiện điều gì trong điều kiện thử?

**`EXPLAIN ANALYZE` thật sự chạy câu SQL.** Với câu `UPDATE`, `DELETE` hoặc lệnh có tác dụng phụ, phải rất cẩn thận và thử trong môi trường an toàn, theo cơ chế rollback hoặc công cụ phù hợp. Không cần mang câu lệnh ghi sản xuất ra chạy thử chỉ để lấy kế hoạch.

Không nên xem chi phí ước lượng như thời gian thực thi chính xác. Cần đo độ trễ p50/p95/p99, lượng CPU/I/O, khóa chờ và tốc độ giao dịch trong **tải đại diện**, không chỉ một lần truy vấn khi cache nóng.

### 8.4. Tối ưu theo vòng lặp có bằng chứng

```mermaid
flowchart TD
    A["Xác định thao tác đọc/ghi và tiêu chí thành công"] --> B["Viết SQL và khai báo khóa/ràng buộc"]
    B --> C["Kiểm tra đúng đắn bằng dữ liệu mẫu"]
    C --> D["Đo trên dữ liệu và tải đại diện"]
    D --> E{"Đạt tính đúng và mục tiêu vận hành?"}
    E -->|"Có"| F["Giữ thiết kế; theo dõi và hồi quy"]
    E -->|"Không"| G["Đọc kế hoạch, chẩn đoán JOIN/index/khóa/tải"]
    G --> H["Thay đổi nhỏ nhất có kiểm chứng"]
    H --> C
```

Đo trước và sau trên cùng điều kiện tương đối công bằng. Nếu thêm chỉ mục giúp R03 nhanh hơn nhưng làm W01 chậm đáng kể, phải đánh giá **toàn bộ workload**, không chỉ một câu `SELECT`.

## 9. Khi nào giữ chuẩn hóa, khi nào phi chuẩn hóa có kiểm soát?

### 9.1. Giữ chuẩn hóa để bảo vệ nguồn dữ liệu chính

Thiết kế ban đầu giữ:

- Thông tin hiện tại của sản phẩm trong `products`.
- Đơn hàng trong `orders`.
- Dòng hàng trong `order_items`.
- Tồn kho trong `inventory`.

Ưu điểm:

- Đổi tên khách không phải sửa từng đơn.
- Thêm một sản phẩm không đòi hỏi tạo nhiều bản ghi đơn hàng.
- Khóa ngoại giúp phát hiện tham chiếu sai.
- Giá trị đơn theo dòng có thể được kiểm tra và truy xuất có ngữ nghĩa rõ ràng.

Nếu R02 cần tên sản phẩm, JOIN phù hợp thường tốt hơn **sao chép tên hiện tại của sản phẩm vào từng dòng hàng chỉ để tránh JOIN**, trừ khi nghiệp vụ cần **tên lịch sử**. Khi sao chép tên vì yêu cầu lịch sử, phải đặt tên thuộc tính như `product_name_at_order` để phản ánh ý nghĩa.

### 9.2. Phi chuẩn hóa có thể hợp lý khi có mục tiêu đã đo

Giả sử báo cáo thường xuyên tính tổng dòng hàng cho một đơn. Ta có thể cân nhắc thêm `orders.item_total` được lưu sẵn.

Lợi ích tiềm năng: đọc nhanh khi cần tổng và không phải SUM các dòng mỗi lần. Đánh đổi:

- Khi thêm/sửa/xóa dòng hàng, **`orders.item_total` phải được cập nhật cùng giao dịch**.
- Nếu một đường ghi quên cập nhật, tổng sẽ sai dù tất cả FK/PK hợp lệ.
- Khi tính thêm chiết khấu, VAT, phí vận chuyển, cần xác định `item_total` có bao gồm những thành phần nào.

Đây là **dữ liệu dẫn xuất có chủ đích**. Muốn dùng an toàn phải xác định **nguồn sự thật**, thời điểm tính, cơ chế cập nhật, kiểm thử và truy vấn đối soát:

```sql
-- Minh họa đối soát khi orders đã có cột item_total.
SELECT o.order_id, o.item_total, x.calculated_total
FROM orders AS o
JOIN (
    SELECT order_id,
           SUM(quantity * unit_price_at_order) AS calculated_total
    FROM order_items
    GROUP BY order_id
) AS x ON x.order_id = o.order_id
WHERE o.item_total <> x.calculated_total;
```

Câu SQL trên là **minh họa cho một schema đã mở rộng `orders.item_total`**, không chạy trên DDL ban đầu chưa có cột đó. Nếu `item_total` cho phép `NULL`, cần so sánh có xét `NULL` phù hợp; nếu đơn không có dòng, còn phải kiểm tra cách biểu diễn giá trị tổng rỗng.

### 9.3. Bảng tổng hợp và kho dữ liệu

Với R04 đọc hàng triệu dòng mỗi ngày, có thể tạo **bảng báo cáo tổng hợp theo ngày**, materialized view hoặc kho phân tích riêng. Nhưng trước khi chọn:

- Báo cáo chấp nhận dữ liệu **trễ bao lâu**?
- Khi có điều chỉnh hoặc hoàn tiền, bảng tổng hợp được cập nhật thế nào?
- Có cần xem số liệu ngay sau thanh toán hay chỉ trong báo cáo cuối ngày?
- Chuyển dữ liệu qua luồng sự kiện/ETL thì làm thế nào để phát hiện mất hoặc lặp sự kiện?
- Có cơ chế **đối soát** với dữ liệu gốc và tái xây tổng hợp không?

**Tối ưu đọc bằng cách tạo bản sao thường làm tăng trách nhiệm đồng bộ.** Đó là đánh đổi giữa tốc độ truy vấn, độ mới dữ liệu và khả năng vận hành — không phải lý do để bỏ ràng buộc toàn vẹn ở hệ giao dịch gốc.

## 10. Một số dấu hiệu thiết kế logic chưa phù hợp với thao tác

| Dấu hiệu khi đối chiếu | Nguyên nhân mô hình thường gặp | Hướng xem xét |
|---|---|---|
| Đổi SKU phải cập nhật hàng triệu dòng đơn | Dùng mã nghiệp vụ dễ thay đổi làm khóa ngoại ở nhiều nơi. | Tách `product_id` ổn định và `sku` có ràng buộc riêng. |
| Tổng đơn cũ đổi theo giá mới | Không lưu giá tại thời điểm đặt. | Lưu `unit_price_at_order` hoặc mô hình lịch sử giá phù hợp. |
| Đơn có thể tồn tại không có dòng hàng dù nghiệp vụ cấm | Một FK không bảo đảm “ít nhất một con”. | Giao dịch tạo đơn đầy đủ, trạng thái tạo dở hoặc quy tắc bổ sung. |
| Xem đơn gây hàng chục truy vấn | Đọc N+1 hoặc ORM tải từng quan hệ. | JOIN hoặc batch-fetch theo tập ID có giới hạn. |
| Màn hình khách nhận trang lặp khi có đơn mới | Phân trang `OFFSET` sâu, thiếu khóa phụ để ổn định. | Keyset pagination, thứ tự xác định, chính sách snapshot. |
| Cộng doanh thu gấp đôi | JOIN quan hệ có bội số khác nhau trước khi SUM. | Xác định grain, tổng hợp theo đúng cấp độ. |
| Hai giao dịch cùng giữ một chỗ hàng cuối | Đọc tồn kho trước rồi ghi không có điều kiện nguyên tử. | Giao dịch và `UPDATE` có điều kiện/khóa thích hợp. |
| Bấm lại tạo hai đơn | Thiếu ràng buộc request key và xử lý retry. | Idempotency, `UNIQUE`, truy vấn trạng thái sau timeout. |
| Tìm theo tên sản phẩm rất chậm | Chỉ có index SKU nhưng tìm theo văn bản tự do. | Chọn chiến lược tìm kiếm/index riêng và đo. |
| Chỉ mục chồng chất, ghi chậm | Tối ưu từng SELECT rời rạc mà không xem workload ghi. | Gỡ chỉ mục thừa sau đo và xác minh truy vấn phụ thuộc. |
| Báo cáo quá nặng khi cao điểm | Trộn truy vấn phân tích lớn với tải OLTP mà không đánh giá chi phí. | Tối ưu báo cáo, tổng hợp hoặc tách workload khi cần. |

**Không phải mọi dấu hiệu đều buộc phải sửa thiết kế logic.** Đôi khi chỉ cần đổi câu truy vấn, thêm một chỉ mục phù hợp, thay cách ORM lấy dữ liệu hoặc chỉnh luồng giao dịch. Ngược lại, nếu nhu cầu không thể biểu diễn chính xác bằng dữ liệu hiện có, việc thêm chỉ mục chỉ che bớt triệu chứng.

## 11. Đối chiếu thay đổi lược đồ với hợp đồng truy cập

Thiết kế thường tiến hóa theo thời gian. Một thay đổi tưởng nhỏ có thể làm hỏng truy vấn hoặc luồng ghi:

- Đổi `product_id` từ mã kỹ thuật sang SKU có thể làm FK và tích hợp mất ổn định.
- Thêm `orders.item_total` mà không cập nhật trong mọi đường ghi sẽ tạo số liệu lệch.
- Đổi quy tắc `status` cần cập nhật điều kiện `CHECK`, API, bộ lọc và báo cáo.
- Chuyển từ đơn một sản phẩm sang nhiều sản phẩm yêu cầu bảng `order_items`; nếu API đang đọc từ cột `orders.product_id` cũ, phải chuyển đổi hợp đồng.
- Tách dữ liệu sang nhiều shard có thể khiến một giao dịch trước đây nằm trong một DBMS trở thành giao dịch qua nhiều nút, đổi chi phí và mức bảo đảm.

### 11.1. Quy trình migration gắn với thao tác

1. **Liệt kê thao tác phụ thuộc:** câu `SELECT`, `INSERT`, `UPDATE`, luồng API, job và báo cáo.
2. **Mở rộng schema an toàn:** thêm cột/bảng/index mới theo khả năng DBMS, tránh xóa cột cũ quá sớm.
3. **Backfill có kiểm tra:** chuyển dữ liệu cũ theo khóa, chạy đối soát số lượng và các bản ghi chưa ghép được.
4. **Duy trì tính nhất quán trong giai đoạn chuyển:** chọn phương án ghi kép hoặc chuyển đổi có kiểm soát; không để hai nguồn giá trị cùng tự nhận là chuẩn.
5. **Chuyển truy vấn và API:** xác minh kết quả của R01–R05 và W01–W04 vẫn đúng trong kịch bản bình thường, lỗi và đồng thời.
6. **Tối ưu và dọn dẹp:** khi tất cả bên phụ thuộc đã chuyển và có phương án rollback, mới gỡ cột/chỉ mục/luồng cũ.

Với dữ liệu lớn, cần đánh giá chi phí khóa bảng, thời gian tạo chỉ mục, backfill, log replication và độ trễ của các bản sao. Một migration chỉ “chạy được” trên bảng nhỏ không đủ bằng chứng rằng an toàn trong môi trường thật.

### 11.2. Bảo vệ quy tắc nghiệp vụ khi thay đổi tải

Nếu số đơn tăng 20 lần, phản ứng đầu tiên không nhất thiết là phân mảnh cơ sở dữ liệu. Hãy kiểm tra:

- Truy vấn có dùng đúng khóa và chỉ mục không?
- Có N+1 hoặc truy vấn lấy thừa dữ liệu không?
- Có thể phân trang hoặc gom đọc không?
- Dữ liệu báo cáo có thể tổng hợp tách khỏi đường giao dịch không?
- Nút ghi có đang bị tranh chấp theo **một sản phẩm nóng** hay không?
- Mục tiêu độ trễ và tính sẵn sàng có yêu cầu cơ chế sao chép/phân phối mới không?

Nếu cần kiến trúc phân tán, phải xem lại **ranh giới giao dịch, nơi có thẩm quyền ghi, độ mới bản sao và truy vấn xuyên phân mảnh**. Mô hình quan hệ logic và nhu cầu đọc/ghi tiếp tục là cơ sở để chọn chiến lược phân chia.

## 12. Ma trận đối chiếu cuối cùng

Đến đây có thể gom các quyết định thành một bảng ngắn để sử dụng trong buổi review thiết kế:

| Thao tác | Phần mô hình liên quan | Điều bảo vệ tính đúng | Điều phục vụ tốc độ | Test bắt buộc |
|---|---|---|---|---|
| R01: tra SKU | `products.sku` | `UNIQUE`, quy tắc SKU | Index từ `UNIQUE` | SKU đúng/sai, không hoạt động, trùng mã. |
| R02: đọc đơn | `orders`, `order_items`, `products` | PK/FK, quyền trên đơn, snapshot giá | PK và JOIN/batch-fetch | Đơn không có quyền, 1 dòng, 50 dòng, giá đã đổi. |
| R03: trang đơn gần đây | `orders.customer_id, created_at, order_id` | FK khách, thứ tự xác định | Index theo khách/thời điểm | 0 đơn, nhiều đơn cùng thời điểm, thêm đơn giữa hai trang. |
| R04: báo cáo ngày | `orders.paid_at`, `order_items` | Định nghĩa trạng thái và công thức | Index thời gian, tổng hợp nếu cần | Đơn nhiều dòng, hủy, hoàn tiền, khác múi giờ. |
| R05: tồn kho hiển thị | `inventory.product_id` | `CHECK (available >= 0)` | PK | Sản phẩm không có kho, số lượng 0 và lớn. |
| W01: tạo đơn | `inventory`, `orders`, `order_items` | Transaction, kiểm tra số dòng, request key `UNIQUE` | PK khi cập nhật, chỉ mục vừa đủ | Hết hàng, nhiều dòng, hai giao dịch cạnh tranh, retry. |
| W02: thanh toán | `orders.status, paid_at`; hệ thanh toán | Xác minh sự kiện, trạng thái có điều kiện, idempotency | Tìm theo ID và mã sự kiện phù hợp | Callback trùng, đến trễ, timeout. |
| W03: hủy đơn | `orders`, `order_items`, `inventory` | Chỉ hoàn kho khi đổi trạng thái thành công trong giao dịch | Truy cập qua PK và FK | Hủy hai lần, đã PAID, lỗi giữa chừng. |
| W04: đổi giá | `products.current_price`, `order_items.unit_price_at_order` | Snapshot giá và chính sách chốt giá | PK sản phẩm | Đơn cũ không đổi tiền, giá đổi giữa checkout. |

Một **đánh giá thiết kế đầy đủ** cần chỉ ra cả **cơ chế bảo vệ đúng đắn** lẫn **cơ chế phục vụ hiệu năng**. Hai cột ấy thường khác nhau: chỉ mục không bảo vệ khỏi race condition; giao dịch đúng không tự làm mọi truy vấn nhanh.

## 13. Bài tập và tình huống tự kiểm tra

**Tình huống 1 — Thiết kế đã chuẩn hóa nhưng chậm.** Màn hình lịch sử đơn hàng gọi một truy vấn để lấy 20 đơn, sau đó gọi thêm một truy vấn cho mỗi đơn để lấy dòng hàng. Có cần gộp mọi dữ liệu vào một bảng?

**Gợi ý:** chưa. Đây là dấu hiệu N+1. Cân nhắc truy vấn danh sách đơn trước, rồi lấy `order_items` cho tập ID bằng một truy vấn/batch, hoặc JOIN phù hợp; giữ ranh giới quan hệ nếu nó vẫn phản ánh đúng dữ liệu.

**Tình huống 2 — Chỉ mục không phục vụ truy vấn chính.** Bảng `orders` có index `(status, created_at)`, nhưng 90% truy vấn lịch sử lọc theo `customer_id` và sắp xếp `created_at DESC`. Nên kiểm tra gì?

**Gợi ý:** xem `EXPLAIN` và mức sử dụng index theo workload; có thể cần index `(customer_id, created_at DESC, order_id DESC)`. Không tự kết luận index cũ vô ích nếu nó phục vụ thao tác quản trị khác.

**Tình huống 3 — Phân trang nhân dòng.** Ứng dụng JOIN `orders` với `order_items` rồi `LIMIT 20` và nhận 5 đơn, mỗi đơn nhiều dòng. Tại sao?

**Gợi ý:** `LIMIT` cắt **hàng sau JOIN**, không cắt theo số đơn. Lấy trang `order_id` trước, rồi lấy các dòng hàng liên quan.

**Tình huống 4 — Bán hai đơn vị khi kho còn một.** Hai khách đọc `available = 1` và cùng gửi lệnh đặt một sản phẩm. Tại sao `CHECK (available >= 0)` chưa đủ nếu ứng dụng chỉ đọc rồi cập nhật một cách không an toàn?

**Gợi ý:** kiểm tra trước ở ứng dụng không đảm bảo giá trị còn đúng khi ghi; cần phép cập nhật có điều kiện hoặc khóa phù hợp trong giao dịch, kiểm tra số hàng bị ảnh hưởng và rollback khi không đủ.

**Tình huống 5 — Giá sản phẩm thay đổi.** Sản phẩm tăng giá từ 120.000 lên 150.000 sau khi đơn đã tạo. Báo cáo dùng `order_items.quantity * products.current_price`. Sai ở đâu?

**Gợi ý:** đang dùng **giá hiện tại** để tính giá trị **đã chốt**. Cần sử dụng `unit_price_at_order` và xác định rõ công thức tổng tiền theo thời điểm nghiệp vụ.

**Tình huống 6 — Retry tạo đơn.** Client gửi cùng một request key hai lần; lần đầu đã commit nhưng phản hồi bị mất. Hệ thống cần làm gì?

**Gợi ý:** tra cứu đơn theo `(customer_id, request_key)` và trả về trạng thái đã ghi, không tự trừ tồn kho thêm lần nữa. Bảo đảm xử lý xung đột UNIQUE và kết quả không xác định khi timeout.

**Tình huống 7 — Báo cáo đếm đôi.** Một đơn có 3 dòng hàng và 2 lần thử thanh toán. Truy vấn JOIN cả hai bảng rồi cộng tổng `payments.amount`. Vấn đề gì xảy ra?

**Gợi ý:** số hàng có thể nhân theo tích bội số quan hệ, làm cộng trùng. Phải xác định grain của phép tổng và tổng hợp đúng cấp (ví dụ tiền thanh toán theo mã giao dịch đã hoàn tất) trước khi JOIN.

**Tình huống 8 — Phi chuẩn hóa tổng tiền.** Công ty thêm `orders.item_total` để giảm tải truy vấn, nhưng một thao tác sửa dòng hàng quên cập nhật tổng. Nên làm gì?

**Gợi ý:** xác định nguồn sự thật, bảo đảm cập nhật đồng thời trong một giao dịch hoặc cơ chế dẫn xuất nhất quán; thêm test và truy vấn đối soát. Nếu chi phí đồng bộ lớn hơn lợi ích đọc, cân nhắc không lưu tổng dẫn xuất.

**Tình huống 9 — Báo cáo chạy trên nguồn ghi.** R04 chạy mỗi phút, quét hàng triệu dòng, làm độ trễ W01 tăng rõ. Có nên lập tức thêm nhiều bảng dư thừa trong cơ sở dữ liệu giao dịch?

**Gợi ý:** đo và phân tích truy vấn, chỉ mục, nhu cầu độ mới dữ liệu; cân nhắc tổng hợp tăng dần, job theo lịch hoặc kho dữ liệu/replica đọc nếu đáp ứng tính nhất quán. Không thay đổi mô hình cốt lõi nếu chưa đánh giá đánh đổi.

**Tình huống 10 — Sai lệch vì replica trễ.** Tạo đơn đã commit trên nút ghi, nhưng trang xác nhận đọc từ bản sao chưa cập nhật và báo “không tìm thấy”. Có phải đơn chắc chắn chưa được tạo?

**Gợi ý:** không. Cần xét cơ chế sao chép và cam kết **đọc sau ghi**; ví dụ đọc đơn vừa tạo ở nguồn có thẩm quyền hoặc dùng cơ chế phiên/phiên bản theo khả năng DBMS.

**Tình huống 11 — Xóa sản phẩm.** Một sản phẩm ngừng kinh doanh nhưng xuất hiện trong hàng triệu đơn cũ. Có nên xóa vật lý hàng sản phẩm và cascade xóa tất cả `order_items` để “dọn dữ liệu”?

**Gợi ý:** không nên mặc định. Lịch sử đơn và chứng từ cần được bảo toàn theo quy tắc nghiệp vụ. Có thể đặt `is_active = FALSE` và giữ bản ghi, kết hợp chính sách lưu giữ dữ liệu được phê duyệt.

**Tình huống 12 — Đổi bảng mà không đổi test.** Nhóm phát triển tách `orders.total_amount` thành những dòng `order_items` nhưng API cũ vẫn đọc `total_amount`. Test viết mới chỉ kiểm tra ràng buộc FK, không kiểm tra kết quả tổng tiền. Thiếu gì?

**Gợi ý:** thiếu đối chiếu với **hợp đồng đọc/ghi**. Migration cần cập nhật API, query, báo cáo và kiểm thử hồi quy giá trị hiển thị/tổng hợp, chứ không chỉ bảo đảm bảng tạo thành công.

## Tổng kết

**Đối chiếu thiết kế logic với các thao tác đọc và ghi dự kiến** nghĩa là kiểm tra lược đồ qua những câu hỏi cụ thể: *người dùng tìm gì, ứng dụng JOIN những bảng nào, đọc bao nhiêu dòng, cập nhật những bản ghi nào cùng lúc, dữ liệu cần mới đến đâu và quy tắc gì phải luôn đúng?*

Một thiết kế quan hệ tốt giữ **khóa, quan hệ và ràng buộc** phù hợp với nghiệp vụ; đồng thời có **đường truy cập và chỉ mục** phục vụ những truy vấn quan trọng. Với thao tác ghi, cần **giao dịch, điều kiện cập nhật, cơ chế chống trùng và xử lý đồng thời**. Với thao tác đọc lớn, cần chú ý **JOIN, bội số quan hệ, phân trang, thống kê và kế hoạch thực thi**.

Hãy xây dựng **ma trận thao tác – dữ liệu – ràng buộc – chỉ mục – kiểm thử**, dùng cả trường hợp biên và tải đại diện, rồi cải tiến bằng số liệu. Tối ưu hiệu năng chỉ có giá trị lâu dài khi **không làm mất ý nghĩa dữ liệu và những bảo đảm toàn vẹn mà hệ thống cần giữ**.

