# Bài toán xuyên suốt: quản lý khách hàng, sản phẩm, đơn hàng và thanh toán

> **Phạm vi:** Bài học thuộc chương **Bức tranh tổng thể** của module **DATABASE_FUNDAMENTALS**. Ta sử dụng một cửa hàng trực tuyến giả định làm tình huống xuyên suốt để hình dung vì sao cần hệ quản trị cơ sở dữ liệu, mô hình quan hệ, khóa, ràng buộc, chuẩn hóa, SQL, giao dịch, kiểm soát truy cập đồng thời và chỉ mục. Cùng một bài toán còn giúp nhận biết khi nào nên cân nhắc cơ sở dữ liệu phi quan hệ, kết nối dữ liệu và kho dữ liệu phân tích.

## 1. Bối cảnh và câu hỏi cần giải quyết

Một cửa hàng bán thiết bị máy tính cần hệ thống phục vụ bốn hoạt động chính:

1. **Quản lý khách hàng:** lưu thông tin liên hệ, xác định ai đã đặt hàng và tra cứu lịch sử mua.
2. **Quản lý sản phẩm:** quản lý mã hàng (SKU), tên, giá bán hiện tại, trạng thái còn kinh doanh và số lượng tồn.
3. **Quản lý đơn hàng:** một khách hàng có thể đặt nhiều đơn; một đơn chứa nhiều mặt hàng với số lượng và đơn giá tại thời điểm mua.
4. **Quản lý thanh toán:** ghi nhận các lần yêu cầu thanh toán, kết quả từ cổng thanh toán và số tiền thực sự đã thu.

Các câu hỏi tưởng đơn giản sẽ dẫn tới những quyết định nền tảng về dữ liệu: Làm sao biết một đơn thuộc khách hàng nào? Giá sản phẩm thay đổi có làm sai lịch sử đơn hàng không? Hai người mua đồng thời món hàng cuối cùng thì ai được mua? Một cổng thanh toán gửi lại thông báo thành công hai lần có khiến tiền bị ghi nhận hai lần không? Báo cáo doanh thu có được tính cả các giao dịch đang chờ xử lý không?

### Mục tiêu sau bài học

Người học có thể:

- Chuyển yêu cầu nghiệp vụ thành **thực thể, quan hệ, khóa và ràng buộc toàn vẹn**.
- Giải thích vì sao dữ liệu cần được chia thành bảng hợp lý và đâu là trường hợp cố ý lưu một **bản chụp (snapshot)**.
- Đọc và thực hành các truy vấn SQL cơ bản để nối bảng, lọc, nhóm và tổng hợp dữ liệu.
- Nhận ra nhu cầu dùng **giao dịch (transaction)**, **kiểm soát truy cập đồng thời**, **chỉ mục** và **quy tắc thanh toán lặp an toàn**.
- Phân biệt dữ liệu vận hành của cửa hàng với dữ liệu phục vụ báo cáo hoặc các biểu diễn phi quan hệ.

## 2. Chốt phạm vi và các quy tắc nghiệp vụ

Để mọi ví dụ kiểm chứng được, cửa hàng giả định dùng **VND**, không tính phí vận chuyển, thuế, mã giảm giá hoặc hoàn tiền trong phiên bản đầu tiên. Các chức năng đó có thể bổ sung sau khi cấu trúc cơ bản ổn định.

| Khái niệm | Quy tắc trong ví dụ | Hệ quả đối với dữ liệu |
|---|---|---|
| Khách hàng | Một khách hàng có 0 hoặc nhiều đơn hàng; mỗi đơn thuộc đúng 1 khách hàng. | `orders.customer_id` tham chiếu `customers.customer_id`. |
| Sản phẩm | Một sản phẩm có SKU duy nhất; có thể xuất hiện trong nhiều đơn. | Tách bảng `products`; không lấy tên sản phẩm làm khóa. |
| Chi tiết đơn | Một đơn có thể chứa nhiều sản phẩm; mỗi sản phẩm xuất hiện tối đa một dòng trong cùng đơn. | Bảng `order_items`, khóa ghép `(order_id, product_id)`. |
| Giá tại thời điểm mua | Đơn giá đã chốt không đổi theo giá niêm yết mới. | Lưu `order_items.unit_price_vnd` riêng với `products.current_price_vnd`. |
| Số lượng | Số lượng mua phải dương; tồn kho không âm. | `CHECK` và thao tác cập nhật tồn kho có điều kiện. |
| Thanh toán | Một đơn có thể có nhiều lần thử thanh toán; chỉ giao dịch **thành công** mới tính là đã thu. | Bảng `payments` độc lập, có trạng thái và khóa chống xử lý lặp. |
| Lịch sử | Không xóa tùy tiện đơn và thanh toán đã phát sinh. | Dùng trạng thái hủy và chính sách lưu giữ, không dùng xóa bản ghi để biểu diễn hủy đơn. |

Phân biệt hai trạng thái rất quan trọng: **trạng thái đơn hàng** (`created`, `confirmed`, `cancelled`) mô tả tiến trình xử lý đơn; **trạng thái thanh toán** (`pending`, `succeeded`, `failed`) mô tả kết quả một lần thanh toán. Đơn hàng được xác nhận chưa chắc đã thu đủ tiền, và một giao dịch thất bại không đồng nghĩa đơn bị hủy.

Trong ví dụ, tổng tiền hàng của một đơn là:

\[
\text{Tổng tiền đơn} = \sum_{\text{dòng hàng}}(\text{số lượng} \times \text{đơn giá lúc mua})
\]

Một đơn được xem là **đã thanh toán đủ** khi có ít nhất một dòng hàng hợp lệ và tổng số tiền của các giao dịch `succeeded` bằng tổng phải trả. Hệ thống thực tế cần bảo đảm không thu vượt số phải trả; các thanh toán một phần, hoàn tiền và phí sẽ làm quy tắc đối soát chi tiết hơn.

## 3. Bộ dữ liệu mẫu dùng xuyên suốt

Giả sử hệ thống đang có hai khách hàng và ba sản phẩm:

| Mã khách hàng | Họ tên | Email |
|---|---|---|
| `C001` | Nguyễn An | `an@example.test` |
| `C002` | Trần Bình | `binh@example.test` |

| Mã sản phẩm | SKU | Tên sản phẩm | Giá hiện tại |
|---|---|---|---:|
| `P001` | `KEY-01` | Bàn phím cơ | 450.000 VND |
| `P002` | `MOU-01` | Chuột không dây | 250.000 VND |
| `P003` | `HUB-01` | Bộ chia USB | 700.000 VND |

Có hai đơn:

| Đơn hàng | Khách hàng | Mặt hàng | Thành tiền | Thanh toán |
|---|---|---|---:|---|
| `O1001` | `C001` | 1 bàn phím + 2 chuột | 450.000 + 2 × 250.000 = **950.000 VND** | `PAY001`: thành công 950.000 VND |
| `O1002` | `C002` | 1 bộ chia USB | **700.000 VND** | `PAY002`: chờ xử lý 700.000 VND |

Vì vậy, tại thời điểm này **`O1001` đã thanh toán đủ**, **`O1002` chưa thu được tiền**, mặc dù cả hai đều có bản ghi trong bảng thanh toán. Các giá trị tồn kho trong ví dụ SQL bên dưới là tồn khả dụng tại thời điểm dữ liệu mẫu được ghi nhận, không phải lịch sử nhập xuất kho.

## 4. Từ bảng tính phẳng đến mô hình quan hệ

Ban đầu ta có thể ghi mọi thứ vào một bảng duy nhất:

| Đơn | Khách | Email | Sản phẩm | Số lượng | Đơn giá | Kết quả thanh toán |
|---|---|---|---|---:|---:|---|
| `O1001` | Nguyễn An | `an@example.test` | Bàn phím cơ | 1 | 450.000 | Thành công |
| `O1001` | Nguyễn An | `an@example.test` | Chuột không dây | 2 | 250.000 | Thành công |
| `O1002` | Trần Bình | `binh@example.test` | Bộ chia USB | 1 | 700.000 | Đang chờ |

Bảng phẳng có ba vấn đề dễ gặp:

- **Lặp dữ liệu:** tên và email Nguyễn An bị chép lại trên từng dòng; sửa một dòng nhưng quên dòng khác gây mâu thuẫn.
- **Nhập nhằng cấu trúc:** một đơn nhiều sản phẩm và nhiều lần thanh toán làm số dòng tăng theo phép ghép; tính tổng tiền dễ bị nhân đôi.
- **Bất thường khi thao tác:** chưa có đơn hàng thì khó lưu sản phẩm mới; xóa dòng hàng cuối cùng có thể vô tình làm mất thông tin đơn.

Ta tách dữ liệu theo thực thể, rồi liên kết bằng khóa:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "dat"
    ORDERS ||--o{ ORDER_ITEMS : "gom"
    PRODUCTS ||--o{ ORDER_ITEMS : "duoc_mua_trong"
    ORDERS ||--o{ PAYMENTS : "duoc_thanh_toan_qua"

    CUSTOMERS {
        text customer_id PK
        text full_name
        text email UK
    }
    PRODUCTS {
        text product_id PK
        text sku UK
        numeric current_price_vnd
        int stock_on_hand
    }
    ORDERS {
        text order_id PK
        text customer_id FK
        text status
    }
    ORDER_ITEMS {
        text order_id PK,FK
        text product_id PK,FK
        int quantity
        numeric unit_price_vnd
    }
    PAYMENTS {
        text payment_id PK
        text order_id FK
        numeric amount_vnd
        text status
        text idempotency_key UK
    }
```

Ở đây, `PK` là **khóa chính** định danh duy nhất một bản ghi; `FK` là **khóa ngoại** tham chiếu bản ghi ở bảng khác; `UK` là **giá trị duy nhất** theo ràng buộc `UNIQUE`. Các mã `C001`, `P001`, `O1001` là mã nội bộ ổn định do ứng dụng cấp để dễ học; trong hệ thống thật có thể dùng số định danh hoặc UUID. Email và tên không nên làm định danh bất biến của khách hàng.

Quan hệ khách hàng–đơn hàng là **một–nhiều**. Quan hệ đơn hàng–sản phẩm là **nhiều–nhiều**, được giải thành hai quan hệ một–nhiều qua `order_items`. Một đơn có thể có nhiều lần thử thanh toán; mỗi lần thử phải có mã riêng.

## 5. Cài đặt lược đồ với SQL

Đoạn mã sau sử dụng **PostgreSQL**, dùng `NUMERIC(14,0)` để biểu diễn số VND nguyên, tránh sai số của kiểu dấu phẩy động (`FLOAT`) khi tính tiền. Đây là mô hình học tập tối giản, chưa phải toàn bộ lược đồ thương mại điện tử dùng trong sản xuất.

```sql
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE products (
    product_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14, 0) NOT NULL
        CHECK (current_price_vnd >= 0),
    stock_on_hand INTEGER NOT NULL DEFAULT 0
        CHECK (stock_on_hand >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id TEXT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    product_id TEXT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE payments (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    amount_vnd NUMERIC(14, 0) NOT NULL CHECK (amount_vnd > 0),
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'succeeded', 'failed')),
    idempotency_key TEXT NOT NULL UNIQUE,
    provider_transaction_id TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Những ràng buộc đã được cơ sở dữ liệu bảo vệ trực tiếp:

| Ràng buộc | Ví dụ vi phạm | Phản ứng mong đợi |
|---|---|---|
| `PRIMARY KEY` | Chèn hai khách hàng cùng `customer_id = 'C001'` | Từ chối bản ghi trùng khóa. |
| `FOREIGN KEY` | Chèn đơn cho khách hàng `C999` không tồn tại | Từ chối tham chiếu không hợp lệ. |
| `UNIQUE` | Hai sản phẩm có cùng SKU | Từ chối trùng SKU. |
| `NOT NULL` | Thiếu `order_id` | Từ chối dữ liệu thiếu. |
| `CHECK` | `quantity = -2` hoặc `stock_on_hand = -1` | Từ chối giá trị ngoài miền hợp lệ. |

Không phải quy tắc nào cũng diễn đạt được bằng `CHECK`. Chẳng hạn **một đơn phải có ít nhất một dòng hàng**, **tổng thanh toán thành công không được vượt tổng đơn**, và **không được nhận thanh toán của đơn đã hủy** cần thêm logic nghiệp vụ, giao dịch nhất quán và đôi khi trigger/ràng buộc nâng cao. `UNIQUE(email)` trong PostgreSQL mặc định phân biệt chữ hoa–thường; nếu muốn email không trùng theo cách so sánh không phân biệt hoa–thường, cần chuẩn hóa email hoặc thiết kế chỉ mục phù hợp.

### Nạp dữ liệu mẫu

```sql
INSERT INTO customers (customer_id, full_name, email) VALUES
    ('C001', 'Nguyễn An', 'an@example.test'),
    ('C002', 'Trần Bình', 'binh@example.test');

INSERT INTO products
    (product_id, sku, product_name, current_price_vnd, stock_on_hand)
VALUES
    ('P001', 'KEY-01', 'Bàn phím cơ', 450000, 10),
    ('P002', 'MOU-01', 'Chuột không dây', 250000, 20),
    ('P003', 'HUB-01', 'Bộ chia USB', 700000, 5);

INSERT INTO orders (order_id, customer_id, placed_at, status) VALUES
    ('O1001', 'C001', '2026-12-14 09:00:00+07', 'confirmed'),
    ('O1002', 'C002', '2026-12-14 10:00:00+07', 'created');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price_vnd)
VALUES
    ('O1001', 'P001', 1, 450000),
    ('O1001', 'P002', 2, 250000),
    ('O1002', 'P003', 1, 700000);

INSERT INTO payments
    (payment_id, order_id, amount_vnd, status,
     idempotency_key, provider_transaction_id)
VALUES
    ('PAY001', 'O1001', 950000, 'succeeded', 'req-o1001-1', 'GW-001'),
    ('PAY002', 'O1002', 700000, 'pending', 'req-o1002-1', NULL);
```

**Lưu ý:** `stock_on_hand` biểu diễn tồn hiện tại; mã SQL nạp mẫu không mô phỏng toàn bộ lịch sử nhập kho và xuất kho. Trong hệ thống thực, dữ liệu tồn và việc tạo đơn phải cùng tuân thủ quy trình giữ/chốt hàng. Nếu cần truy vết tồn kho, bổ sung bảng ghi biến động (`inventory_movements`).

## 6. Trả lời câu hỏi nghiệp vụ bằng SQL

### 6.1. Khách hàng `C001` đã đặt những đơn nào?

```sql
SELECT o.order_id, o.placed_at, o.status
FROM orders AS o
WHERE o.customer_id = 'C001'
ORDER BY o.placed_at DESC;
```

Kết quả theo dữ liệu mẫu: `O1001`. Câu lệnh minh họa `SELECT`, `FROM`, `WHERE` và `ORDER BY`.

### 6.2. Chi tiết của đơn `O1001` gồm những gì?

```sql
SELECT
    oi.order_id,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.order_id = 'O1001'
ORDER BY p.sku;
```

`JOIN` giúp lấy tên sản phẩm từ bảng sản phẩm, trong khi **thành tiền** được tính bằng `unit_price_vnd` của dòng đơn đã chốt. Nếu ngày mai chuột đổi giá từ 250.000 VND thành 300.000 VND, đơn `O1001` vẫn có tổng là **950.000 VND**.

### 6.3. Tổng tiền của từng đơn là bao nhiêu?

```sql
SELECT
    o.order_id,
    c.full_name,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0) AS total_vnd
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
```

| Đơn hàng | Khách hàng | `total_vnd` |
|---|---|---:|
| `O1001` | Nguyễn An | 950000 |
| `O1002` | Trần Bình | 700000 |

`LEFT JOIN` vẫn giữ đơn chưa có dòng hàng; `SUM` cộng các dòng; `GROUP BY` gom theo đơn. `COALESCE` biến giá trị chưa có tổng (`NULL`) thành `0` để dễ đọc, nhưng **đơn không có dòng hàng chưa phải đơn hợp lệ để thanh toán**.

### 6.4. Đơn nào thực sự đã thu đủ tiền?

Không ghép trực tiếp **cả** `order_items` và `payments` rồi dùng `SUM` trên cùng kết quả: đơn có hai dòng hàng và hai lần thanh toán sẽ khiến các dòng bị nhân lên, dẫn đến tính sai. Hãy tổng hợp **riêng** từng phía trước rồi mới nối:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price_vnd) AS total_vnd
    FROM order_items
    GROUP BY order_id
), successful_payments AS (
    SELECT
        order_id,
        SUM(amount_vnd) AS received_vnd
    FROM payments
    WHERE status = 'succeeded'
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(t.total_vnd, 0) AS total_vnd,
    COALESCE(p.received_vnd, 0) AS received_vnd,
    CASE
        WHEN COALESCE(t.total_vnd, 0) = 0 THEN 'invalid_no_items'
        WHEN COALESCE(p.received_vnd, 0) >= t.total_vnd THEN 'paid'
        WHEN COALESCE(p.received_vnd, 0) > 0 THEN 'partially_paid'
        ELSE 'unpaid'
    END AS payment_state
FROM orders AS o
LEFT JOIN order_totals AS t ON t.order_id = o.order_id
LEFT JOIN successful_payments AS p ON p.order_id = o.order_id
ORDER BY o.order_id;
```

| `order_id` | `total_vnd` | `received_vnd` | `payment_state` |
|---|---:|---:|---|
| `O1001` | 950000 | 950000 | `paid` |
| `O1002` | 700000 | 0 | `unpaid` |

Lưu ý: `PAY002` đang `pending` nên **không** góp vào tiền đã thu. Nhãn `paid` là kết quả suy ra từ dữ liệu trong bài học; trong hệ thống thực, trạng thái được lưu hoặc suy ra theo một quy trình đối soát đáng tin cậy, có xác thực thông báo từ nhà cung cấp thanh toán.

## 7. Vì sao chuẩn hóa dữ liệu, và khi nào giữ bản chụp?

**Chuẩn hóa (normalization)** giúp giảm trùng lặp không cần thiết và tránh các bất thường khi thêm, sửa, xóa dữ liệu:

| Mức chuẩn hóa | Liên hệ với cửa hàng |
|---|---|
| **1NF**: mỗi ô biểu diễn một giá trị đơn; không nhồi danh sách sản phẩm trong một cột văn bản. | Thay `product_ids = 'P001,P002'` bằng nhiều dòng `order_items`. |
| **2NF**: với khóa ghép, thuộc tính không khóa phải phụ thuộc vào toàn bộ khóa. | `quantity` phụ thuộc vào cả `(order_id, product_id)`; tên chuẩn của sản phẩm thuộc `products`. |
| **3NF**: tránh phụ thuộc bắc cầu giữa các thuộc tính không khóa. | `customers.full_name` không bị sao chép sang `orders` chỉ để tra cứu tên khách. |

`order_items.unit_price_vnd` **cố ý** lặp lại giá từ danh mục tại thời điểm đặt hàng. Đây là bản chụp có ý nghĩa nghiệp vụ: giá hiện tại và giá đã được khách chấp nhận là **hai sự thật ở hai thời điểm**, không phải một lỗi chuẩn hóa. Nếu sau này cần lưu tên/thuế/khuyến mãi đúng trên hóa đơn, có thể lưu snapshot thích hợp ngay ở dòng đơn hoặc hóa đơn.

Quy tắc thực hành: chuẩn hóa những dữ liệu có **một nguồn sự thật hiện tại**, nhưng giữ nguyên các giá trị **lịch sử đã chốt** khi nghiệp vụ cần chứng minh giao dịch lúc phát sinh.

## 8. Giao dịch: đơn hàng và tồn kho phải nhất quán

Giả sử còn đúng **một** sản phẩm `P002`, hai người cùng đặt mua. Cách sai là:

1. Mỗi yêu cầu chạy `SELECT stock_on_hand` và đều thấy `1`.
2. Cả hai cùng tạo đơn.
3. Hai yêu cầu đều trừ kho, khiến hệ thống nhận quá số hàng có thể bán.

Đây là **race condition**. Chỉ kiểm tra tồn kho bằng truy vấn đọc trước khi ghi là không đủ. Với PostgreSQL, có thể cập nhật tồn kho **có điều kiện và có tính nguyên tử**:

```sql
BEGIN;

UPDATE products
SET stock_on_hand = stock_on_hand - 2
WHERE product_id = 'P002'
  AND is_active = TRUE
  AND stock_on_hand >= 2
RETURNING current_price_vnd;

-- Ứng dụng phải kiểm tra UPDATE trả về đúng 1 dòng.
-- Nếu trả về 0 dòng (hết hàng/không còn bán): ROLLBACK.
-- Nếu thành công, dùng giá được RETURNING làm giá đã chốt.

INSERT INTO orders (order_id, customer_id, status)
VALUES ('O1003', 'C001', 'created');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price_vnd)
VALUES ('O1003', 'P002', 2, 250000);

COMMIT;
```

Trong dữ liệu mẫu, `P002` đang giá 250.000 VND, nên dòng cuối ghi 250.000 VND. Trong ứng dụng thật, **phải dùng đúng giá do truy vấn `RETURNING` trả về**, không gắn cứng con số này; toàn bộ thao tác phải ở **cùng một giao dịch**, và chỉ được `COMMIT` nếu giữ hàng, tạo đơn, tạo chi tiết đều thành công. Nếu có lỗi, `ROLLBACK` hoàn tác cả việc trừ kho. Với đơn nhiều sản phẩm, phải kiểm tra việc giữ đủ **mọi** mặt hàng, khóa/cập nhật theo thứ tự nhất quán để giảm deadlock.

Qua đây có thể nhận diện các thuộc tính **ACID**:

- **Atomicity (nguyên tử):** hoặc thực hiện đủ thao tác cần thiết, hoặc hủy toàn bộ.
- **Consistency (nhất quán):** trạng thái trước và sau giao dịch tuân thủ ràng buộc dữ liệu và nghiệp vụ.
- **Isolation (cô lập):** các giao dịch đồng thời không được dẫn đến kết quả sai như bán vượt kho; mức cô lập và cách khóa cần chọn theo tình huống.
- **Durability (bền vững):** sau khi giao dịch đã `COMMIT`, hệ quản trị bảo đảm lưu bền vững theo cơ chế của nó.

`CHECK (stock_on_hand >= 0)` là một lớp bảo vệ bổ sung; điều kiện `WHERE stock_on_hand >= 2` cùng việc kiểm tra số dòng cập nhật mới quyết định yêu cầu mua có đủ hàng hay không. Trong hệ thống lớn, có thể tách **giữ chỗ (reservation)** và **xuất kho thực tế**, với thời gian hết hạn giữ chỗ và hoàn trả tồn khi hủy.

### Xử lý thanh toán mà không ghi nhận trùng

Cổng thanh toán có thể gửi cùng một callback nhiều lần do mạng chập chờn. `idempotency_key` cho phép nhận biết một yêu cầu thanh toán đã được ghi nhận trước đó. Ví dụ, khi nhận yêu cầu lần đầu:

```sql
INSERT INTO payments
    (payment_id, order_id, amount_vnd, status, idempotency_key)
VALUES ('PAY003', 'O1003', 500000, 'pending', 'req-o1003-1')
ON CONFLICT (idempotency_key) DO NOTHING;
```

Nếu yêu cầu có cùng khóa được gửi lại, ràng buộc `UNIQUE` giúp tránh tạo thêm bản ghi thanh toán cho cùng yêu cầu. Khi **đã xác thực** kết quả từ cổng thanh toán và kiểm tra số tiền, mã đơn, mã giao dịch khớp, ứng dụng có thể chuyển trạng thái:

```sql
UPDATE payments
SET status = 'succeeded',
    provider_transaction_id = 'GW-003'
WHERE payment_id = 'PAY003'
  AND status = 'pending'
RETURNING payment_id;
```

Callback lặp lại không chuyển một giao dịch đã `succeeded` thêm lần nữa. Ràng buộc duy nhất trên `provider_transaction_id` giúp ngăn một mã giao dịch nhà cung cấp bị gán cho nhiều khoản thanh toán. **Idempotency ở cơ sở dữ liệu không thay thế việc xác thực chữ ký callback, kiểm tra số tiền và bảo vệ toàn bộ luồng thanh toán.** Khi có nhiều lần thanh toán thành công của cùng một đơn, nghiệp vụ còn phải khóa/đối chiếu số còn phải thu trong giao dịch để chống thu vượt. Không giữ một giao dịch cơ sở dữ liệu mở trong lúc chờ HTTP từ cổng thanh toán; nên ghi nhận trạng thái chờ và xử lý kết quả đến sau.

## 9. Truy cập đồng thời, chỉ mục và hiệu năng

Ngoài bài toán tồn kho, nhiều phiên làm việc có thể đồng thời sửa trạng thái đơn, xử lý thanh toán, hủy đơn hoặc đọc báo cáo. Cần hiểu:

- **Khóa dòng** và cập nhật có điều kiện giúp phối hợp các lệnh ghi tranh chấp cùng dữ liệu.
- **Mức cô lập** (`READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` trong PostgreSQL) quyết định phạm vi hiện tượng đồng thời được ngăn chặn. Tăng mức cô lập có thể phát sinh giao dịch cần chạy lại.
- **Deadlock** vẫn có thể xảy ra khi nhiều giao dịch khóa tài nguyên theo thứ tự khác nhau; nên sắp xếp thứ tự thao tác nhất quán và có cơ chế retry an toàn.

Khi dữ liệu lớn lên, hệ thống thường lọc đơn theo khách hàng và sắp theo thời gian, hoặc đối soát thanh toán của một đơn. Ta có thể thêm chỉ mục:

```sql
CREATE INDEX idx_orders_customer_placed
    ON orders (customer_id, placed_at DESC);

CREATE INDEX idx_payments_order_status
    ON payments (order_id, status);
```

Chỉ mục giống như mục lục giúp tìm nhanh dữ liệu phù hợp, nhưng chiếm dung lượng và có chi phí bảo trì khi ghi. PostgreSQL đã tự tạo chỉ mục phục vụ `PRIMARY KEY` và `UNIQUE`, nên không cần lập thêm chỉ mục riêng trùng cấu trúc cho các cột đó. Với bảng lớn, nên kiểm tra kế hoạch thực thi thực tế bằng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường phù hợp, đo truy vấn tiêu biểu trước khi quyết định tạo chỉ mục.

## 10. Quan hệ, phi quan hệ và kho dữ liệu nằm ở đâu?

**Cơ sở dữ liệu quan hệ** phù hợp làm nơi lưu dữ liệu giao dịch chính của tình huống này nhờ khóa ngoại, ràng buộc, SQL và transaction. Tuy vậy, cùng nghiệp vụ có thể tạo thêm những **biểu diễn phục vụ mục tiêu khác**:

| Nhu cầu | Cách tiếp cận có thể cân nhắc | Lưu ý |
|---|---|---|
| Đặt hàng, giữ kho, ghi nhận tiền | PostgreSQL hoặc hệ quản trị quan hệ tương đương | Ưu tiên nhất quán dữ liệu và giao dịch. |
| Xem nhanh trang chi tiết đơn | Truy vấn quan hệ hoặc tài liệu JSON được tạo từ đơn | Nếu có bản sao, phải đồng bộ khi đơn thay đổi. |
| Tìm kiếm sản phẩm theo từ khóa | Chỉ mục tìm kiếm của DB hoặc công cụ tìm kiếm chuyên dụng | Dữ liệu tìm kiếm có thể cập nhật trễ so với danh mục. |
| Phân tích doanh thu nhiều tháng/năm | Kho dữ liệu/phân tích, nhận dữ liệu từ hệ thống vận hành | Cần định nghĩa chỉ tiêu, xử lý hủy/hoàn tiền và tránh tính trùng. |

Ví dụ một biểu diễn đơn hàng dưới dạng **document** (JSON) để hiển thị trang chi tiết:

```json
{
  "order_id": "O1001",
  "customer": { "customer_id": "C001", "full_name": "Nguyễn An" },
  "items": [
    { "product_id": "P001", "quantity": 1, "unit_price_vnd": 450000 },
    { "product_id": "P002", "quantity": 2, "unit_price_vnd": 250000 }
  ],
  "total_vnd": 950000,
  "received_vnd": 950000,
  "payment_state": "paid"
}
```

Tài liệu này dễ đọc cho một màn hình, nhưng có thông tin tổng hợp và thông tin khách hàng được sao chép. Nếu dữ liệu nguồn thay đổi, phải có chính sách đồng bộ. Cơ sở dữ liệu tài liệu/NoSQL cũng có thể là kho dữ liệu chính trong một số hệ thống; lựa chọn phụ thuộc kiểu truy vấn, khả năng transaction, ràng buộc dữ liệu, quy mô và đội ngũ vận hành. Không nên suy ra rằng cứ có JSON là cần thay toàn bộ dữ liệu quan hệ bằng NoSQL.

Với phân tích, câu hỏi **"doanh thu ngày 14/12 là bao nhiêu?"** cần định nghĩa rõ: ngày đặt hàng hay ngày thu tiền, dùng múi giờ nào, giao dịch chờ có tính không, đơn hủy hoặc hoàn tiền xử lý ra sao? Kho dữ liệu có thể chứa bảng sự kiện thu tiền và các chiều khách hàng/sản phẩm/thời gian; luồng ETL/ELT phải giữ nguồn gốc, chống nạp lặp và đối soát với dữ liệu vận hành. Chọn công cụ lưu trữ bắt đầu từ **quy tắc nghiệp vụ và cách truy cập dữ liệu**.

## 11. Vận hành và bảo vệ dữ liệu

Một lược đồ đúng vẫn cần các nguyên tắc vận hành tối thiểu:

1. **Quyền truy cập:** tài khoản phục vụ báo cáo chỉ cần quyền đọc dữ liệu phù hợp; ứng dụng nhận thanh toán chỉ được phép thao tác các bảng và cột cần thiết.
2. **Bảo vệ dữ liệu cá nhân:** giới hạn dữ liệu khách hàng thu thập, kiểm soát truy cập email/địa chỉ; không tự lưu số thẻ, CVV hoặc bí mật thanh toán vào bảng `payments`.
3. **An toàn truy vấn:** dùng truy vấn tham số hóa, không ghép trực tiếp chuỗi từ người dùng thành SQL.
4. **Khôi phục:** sao lưu định kỳ và kiểm tra phục hồi; xác định nhu cầu điểm khôi phục/thời gian gián đoạn có thể chấp nhận.
5. **Quan sát:** theo dõi truy vấn chậm, khóa tranh chấp, lỗi giao dịch, độ trễ đồng bộ, chênh lệch thanh toán và số lượng đơn chưa hoàn tất.
6. **Vòng đời dữ liệu:** ưu tiên lưu vết thay đổi trạng thái và đối soát; thực hiện lưu giữ, ẩn danh hoặc xóa dữ liệu cá nhân theo quy định và nhu cầu hợp pháp tương ứng.

Mô hình học tập này chưa bao gồm tài khoản người dùng, địa chỉ giao hàng, biến thể SKU, thuế, chiết khấu, phí vận chuyển, giữ chỗ hàng, hoàn tiền, nhật ký giao dịch tài chính và nhiều đơn vị tiền tệ. Khi mở rộng, trước tiên cần viết rõ các **bất biến nghiệp vụ** rồi mới thay đổi lược đồ.

## 12. Bài tập áp dụng với đáp án gợi ý

**Bài 1 — Phân biệt khóa.** Nếu hai khách hàng đều tên Nguyễn An, dùng `full_name` để nối đơn hàng có an toàn không?

**Gợi ý:** Không. Tên có thể trùng và thay đổi. Nối bằng `customers.customer_id` và `orders.customer_id`; email là thuộc tính liên hệ, không nên làm khóa ngoại chính.

**Bài 2 — Giá lịch sử.** Nếu đổi giá hiện tại của `P002` thành 300.000 VND, tổng đơn `O1001` sẽ là bao nhiêu?

**Đáp án:** Vẫn **950.000 VND**, vì dòng đơn `O1001` lưu đơn giá mua là 250.000 VND, không lấy lại giá hiện tại từ `products`.

**Bài 3 — Thanh toán đang chờ.** Vì sao `O1002` có bản ghi `PAY002` trị giá 700.000 VND nhưng vẫn là `unpaid`?

**Đáp án:** `PAY002.status = 'pending'`; chỉ những giao dịch `succeeded` mới được cộng vào số tiền đã thu.

**Bài 4 — Nhiều bảng.** Một truy vấn vừa `JOIN order_items` vừa `JOIN payments` trên cùng đơn rồi tính `SUM` có thể sai ở đâu?

**Gợi ý:** Nhiều dòng hàng nhân với nhiều lần thanh toán sẽ tạo ra nhiều dòng trung gian; hãy tính tổng từng bảng bằng `GROUP BY`/CTE trước khi nối.

**Bài 5 — Ghi đồng thời.** Một sản phẩm còn một chiếc nhưng hai yêu cầu mua đến đồng thời. Vì sao câu lệnh `UPDATE products SET stock_on_hand = stock_on_hand - 1 WHERE product_id = ... AND stock_on_hand >= 1` an toàn hơn việc `SELECT` tồn rồi `UPDATE` không điều kiện?

**Gợi ý:** Điều kiện và thay đổi được kiểm tra trong cùng thao tác cập nhật nguyên tử; chỉ yêu cầu thực sự cập nhật được một dòng mới được tạo đơn, trong cùng transaction.

**Bài 6 — Mở rộng.** Muốn hỗ trợ một đơn có hai lần thanh toán thành công, mỗi lần 300.000 VND, trong khi tổng phải trả 700.000 VND, trạng thái nên là gì?

**Đáp án:** `partially_paid`, số tiền đã thu 600.000 VND và còn thiếu 100.000 VND. Cần kiểm soát không thu vượt khi nhiều yêu cầu thanh toán cùng lúc.

## 13. Kết nối bài toán với các chủ đề của module

| Chủ đề nền tảng | Câu hỏi thực tế đặt ra từ cửa hàng |
|---|---|
| Hệ quản trị cơ sở dữ liệu | Hệ thống nào lưu dữ liệu bền vững, cho phép nhiều người dùng và kiểm soát quyền truy cập? |
| Mô hình quan hệ/phi quan hệ | Nên tổ chức khách, sản phẩm, đơn và thanh toán thành bảng hay tài liệu, và phục vụ loại truy vấn nào? |
| Khóa và ràng buộc toàn vẹn | Làm sao chặn đơn tham chiếu khách hàng không tồn tại hay số lượng âm? |
| Chuẩn hóa | Làm sao tránh tên/email bị lặp và giữ đúng giá mua lịch sử? |
| SQL | Làm sao truy vấn lịch sử mua, tính tổng đơn và xác nhận số tiền đã thu? |
| Giao dịch và truy cập đồng thời | Làm sao trừ kho và tạo đơn nhất quán khi nhiều khách mua cùng lúc? |
| Chỉ mục | Làm sao tìm nhanh đơn của một khách hàng khi có hàng triệu đơn? |
| Kết nối và vận hành dữ liệu | Làm sao nhận callback thanh toán, chống ghi lặp, sao lưu và đối soát báo cáo? |
| Kho dữ liệu | Làm sao tổng hợp doanh thu theo ngày, sản phẩm, khách hàng mà vẫn giữ đúng định nghĩa kế toán? |

**Điểm cần ghi nhớ:** Thiết kế cơ sở dữ liệu bắt đầu bằng việc nhận diện **sự thật nghiệp vụ**, **mối quan hệ**, **quy tắc không được vi phạm** và **câu hỏi phải truy vấn**. Từ đó mới lựa chọn mô hình lưu trữ, cú pháp SQL, transaction, chỉ mục và cách đưa dữ liệu sang hệ thống phân tích. Bộ năm bảng `customers` – `products` – `orders` – `order_items` – `payments` sẽ là điểm tham chiếu nhất quán cho những khái niệm tiếp theo.
