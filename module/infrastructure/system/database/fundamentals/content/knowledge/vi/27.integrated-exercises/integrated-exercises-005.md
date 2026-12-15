# Chuẩn hóa thiết kế và giải thích các bản chụp lịch sử cần giữ

Một cửa hàng trực tuyến muốn xây dựng cơ sở dữ liệu cho khách hàng, sản phẩm, đơn hàng, thanh toán và lịch sử giao hàng. Bản Excel ban đầu gom tất cả thông tin vào một bảng: mỗi dòng là một sản phẩm trong đơn hàng, còn tên khách hàng, email, địa chỉ, tên sản phẩm, giá hiện tại và trạng thái đơn được lặp lại trên nhiều dòng.

Thiết kế này dễ bắt đầu nhưng nhanh chóng tạo ra lỗi: cập nhật email phải sửa nhiều dòng, đổi tên sản phẩm làm báo cáo đơn cũ thay đổi, xóa địa chỉ có thể làm mất thông tin giao hàng đã thực hiện, và không thể giải thích đơn hàng đã đi qua những trạng thái nào.

Bài thực hành này kết hợp hai việc:

1. **Chuẩn hóa dữ liệu giao dịch** để giảm lặp, tránh bất nhất và bảo vệ tính toàn vẹn.
2. **Giữ đúng các bản chụp lịch sử cần thiết** để giải thích một giao dịch đã xảy ra trong quá khứ, ngay cả khi dữ liệu chủ thay đổi.

Nguyên tắc quan trọng là chuẩn hóa dữ liệu chủ và quan hệ nghiệp vụ, đồng thời lưu có chủ đích những giá trị đã trở thành sự thật của giao dịch tại thời điểm phát sinh. Không phải mọi giá trị lặp lại đều là lỗi thiết kế; một số bản chụp là bằng chứng cần giữ.

Bài học thuộc chương **Thực hành tổng hợp** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối mô hình quan hệ, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, lưu trữ và vòng đời dữ liệu. Ví dụ sử dụng PostgreSQL và một cửa hàng trực tuyến giả định.

## 1. Mục tiêu học tập

Sau bài thực hành, người học có thể:

1. Phân tích bảng dữ liệu phẳng và nhận diện nhóm thuộc tính bị lặp.
2. Xác định khóa chính, khóa ngoại và phụ thuộc hàm cơ bản.
3. Phân rã thiết kế đến 1NF, 2NF và 3NF.
4. Thiết kế bảng chủ, bảng giao dịch, bảng chi tiết và bảng lịch sử trạng thái.
5. Phân biệt dữ liệu hiện tại với dữ liệu chụp tại thời điểm giao dịch.
6. Giải thích vì sao cần giữ snapshot giá bán, tên sản phẩm, thuế, chiết khấu và địa chỉ giao nhận.
7. Chọn các ràng buộc và index để bảo đảm tính nhất quán.
8. Dùng transaction để tạo đơn và ghi lịch sử trạng thái nguyên tử.
9. Viết truy vấn tái dựng đơn hàng tại thời điểm đã đặt.
10. Đề xuất retention cho snapshot nghiệp vụ, audit và backup.

## 2. Tình huống và yêu cầu nghiệp vụ

Một cửa hàng có các nghiệp vụ:

- Khách hàng đăng ký, cập nhật thông tin liên hệ và lưu nhiều địa chỉ.
- Quản trị viên tạo sản phẩm, đổi SKU, tên, giá và trạng thái kinh doanh.
- Khách hàng tạo đơn hàng gồm nhiều sản phẩm.
- Đơn hàng được xác nhận, thanh toán, đóng gói, giao hàng hoặc hủy.
- Mỗi đơn hàng có thể có nhiều lần thử thanh toán.
- Nhân viên cần xem lại chính xác nội dung và số tiền của đơn cũ.
- Bộ phận chăm sóc khách hàng cần biết đơn đã đổi trạng thái khi nào và do ai thực hiện.

### 2.1. Các quy tắc cần bảo toàn

1. Một khách hàng có thể có nhiều đơn hàng.
2. Một đơn hàng có một hoặc nhiều dòng hàng.
3. Một sản phẩm có thể xuất hiện trong nhiều đơn hàng.
4. Mỗi dòng hàng thuộc đúng một đơn hàng và tham chiếu một sản phẩm.
5. Đơn hàng dùng một currency cho toàn bộ giá trị tiền trong đơn.
6. Đổi tên hoặc giá sản phẩm không được làm thay đổi hóa đơn của đơn đã đặt.
7. Khách hàng đổi địa chỉ không được làm thay đổi địa chỉ của đơn đã giao.
8. Xóa hoặc ngừng kinh doanh sản phẩm không được làm mất lịch sử đơn hàng.
9. Trạng thái hiện tại phải nhất quán với lịch sử chuyển trạng thái.
10. Thông tin cá nhân chỉ được chụp và giữ trong phạm vi cần thiết theo chính sách lưu trữ.

### 2.2. Giả định phạm vi

Để bài tập tập trung vào thiết kế dữ liệu:

- Mỗi đơn hàng chỉ dùng một loại tiền tệ.
- Mỗi đơn hàng có một địa chỉ giao hàng.
- Giá sản phẩm hiện tại được lưu trong bảng sản phẩm cho cửa hàng giả định này.
- Giá, thuế, chiết khấu và tổng tiền được xác định khi đặt hàng và lưu lại trên đơn.
- Một số thông tin lịch sử phải giữ ngay cả khi bản ghi chủ được cập nhật.

Trong hệ thống đa quốc gia hoặc nhiều bảng giá, có thể cần bảng giá theo currency, khu vực và khoảng hiệu lực riêng.

## 3. Thiết kế ban đầu chưa chuẩn hóa

Giả sử nhóm phát triển tạo bảng phẳng:

| order_id | order_date | customer_id | customer_name | customer_email | address | product_id | product_name | unit_price_at_order | quantity | status |
|---|---|---|---|---|---|---|---|---:|---:|---|
| 501 | 2026-06-10 | 21 | An | an@example.test | 12 Lê Lợi | 301 | Bàn phím | 850000 | 1 | paid |
| 501 | 2026-06-10 | 21 | An | an@example.test | 12 Lê Lợi | 302 | Chuột | 250000 | 2 | paid |
| 502 | 2026-06-11 | 21 | An | an@example.test | 12 Lê Lợi | 301 | Bàn phím | 900000 | 1 | shipped |

Bảng này có một dòng cho mỗi sản phẩm trong đơn hàng. Các thuộc tính của đơn và khách hàng bị lặp trên từng dòng. Tên và giá sản phẩm ở dòng 501 cũng có thể bị ghi đè nếu nhóm phát triển lấy dữ liệu hiện tại từ bảng sản phẩm khi hiển thị đơn cũ.

### 3.1. Các bất thường dữ liệu

**Update anomaly:** khách hàng đổi email phải cập nhật nhiều dòng. Nếu một dòng bị bỏ sót, cùng customer_id có hai email.

**Insert anomaly:** không thể thêm sản phẩm mới nếu chưa có đơn hàng vì thông tin sản phẩm chỉ tồn tại trong bảng đơn.

**Delete anomaly:** xóa dòng đơn cuối cùng của một sản phẩm có thể làm mất luôn thông tin duy nhất về sản phẩm đó.

**Historical anomaly:** giá và tên hiện tại có thể thay thế giá và tên đã áp dụng lúc đặt hàng, khiến hóa đơn lịch sử sai.

**Status anomaly:** status lặp trên từng dòng; một dòng có thể ghi paid còn dòng khác ghi shipped dù cùng order_id.

### 3.2. Phân biệt dữ liệu chủ và dữ liệu giao dịch

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Dữ liệu chủ khách hàng | Tên hiện tại, email, số điện thoại | Bảng customers |
| Dữ liệu chủ địa chỉ | Địa chỉ đang lưu trong hồ sơ | Bảng customer_addresses |
| Dữ liệu chủ sản phẩm | SKU, tên và giá hiện tại | Bảng products |
| Đầu đơn hàng | Khách đặt, thời điểm đặt, currency, trạng thái hiện tại | Bảng orders |
| Dòng đơn hàng | Sản phẩm, số lượng, giá đã áp dụng | Bảng order_items |
| Lịch sử trạng thái | Trạng thái, thời điểm, người thực hiện | Bảng order_status_history |
| Thanh toán | Lần thanh toán, số tiền, mã giao dịch nhà cung cấp | Bảng payments |

Tách dữ liệu theo vai trò giúp xác định thuộc tính nào là sự thật hiện tại và thuộc tính nào là sự thật tại thời điểm giao dịch.

## 4. Chuẩn hóa thiết kế

### 4.1. First Normal Form (1NF)

Một bảng ở 1NF khi mỗi ô chứa một giá trị thuộc miền dữ liệu của cột, không lưu nhóm lặp hoặc danh sách nhiều giá trị trong một ô để thay thế quan hệ.

Bảng phẳng ở phần trước có thể đã đạt 1NF nếu mọi ô là giá trị đơn; vấn đề chính của nó là phụ thuộc một phần/bắc cầu và lặp dữ liệu. Ví dụ danh sách product_ids dưới đây minh họa một biến thể còn chưa đạt 1NF.

Ví dụ không nên lưu:

```text
order_id = 501
product_ids = "301,302"
quantities = "1,2"
```

Thay vào đó, mỗi sản phẩm trong đơn là một hàng riêng trong order_items. Điều này cho phép đặt khóa, kiểm tra số lượng, JOIN, lọc và cập nhật từng dòng.

1NF không có nghĩa mọi cột phải là kiểu đơn giản nhất; PostgreSQL có JSON/array cho một số mục đích. Nhưng nếu các phần tử cần được tham chiếu, kiểm tra, JOIN hoặc cập nhật độc lập, nên mô hình hóa chúng thành hàng có khóa rõ ràng.

### 4.2. Second Normal Form (2NF)

2NF yêu cầu bảng đã ở 1NF và mọi thuộc tính không khóa phải phụ thuộc đầy đủ vào toàn bộ khóa ứng viên, không phụ thuộc một phần của khóa ghép.

Trong bảng dòng đơn hàng, nếu khóa là (order_id, line_no):

- quantity, unit_price và product_id phụ thuộc vào cả dòng (order_id, line_no).
- order_date, customer_id và status chỉ phụ thuộc order_id, không phụ thuộc line_no.
- customer_name phụ thuộc customer_id.
- Tên sản phẩm hiện tại phụ thuộc product_id.

Vì vậy, thuộc tính đầu đơn phải chuyển sang orders; thông tin khách hàng chuyển sang customers; thông tin sản phẩm hiện tại chuyển sang products.

### 4.3. Third Normal Form (3NF)

3NF yêu cầu bảng đã ở 2NF và thuộc tính không khóa không phụ thuộc bắc cầu vào khóa thông qua một thuộc tính không khóa khác.

Ví dụ nếu orders lưu cả customer_id, customer_email và customer_name, thì:

```text
order_id -> customer_id
customer_id -> customer_email, customer_name
```

Email và tên khách hàng phụ thuộc vào customer_id, không trực tiếp là thuộc tính riêng của đơn hàng. Đưa chúng về customers tránh việc cập nhật một khách hàng phải sửa mọi đơn hàng.

Tương tự, tên và giá hiện tại của sản phẩm nằm ở products; mô tả trạng thái và metadata danh mục có thể nằm trong order_statuses.

### 4.4. Sơ đồ phân rã

```mermaid
flowchart TD
    A["Bảng phẳng order_export"] --> B["customers"]
    A --> C["customer_addresses"]
    A --> D["products"]
    A --> E["orders"]
    A --> F["order_items"]
    A --> G["order_statuses"]
    E --> H["order_status_history"]
    E --> I["payments"]
    B --> E
    C --> E
    D --> F
    G --> E
    E --> F
```

Sơ đồ cho thấy dữ liệu được tách theo thực thể và quan hệ. Các snapshot lịch sử được lưu có chủ đích trong orders và order_items; chúng sẽ được giải thích ở phần sau.

## 5. Thiết kế schema quan hệ

### 5.1. Bảng customers

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone_number VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

Bảng này lưu thông tin hiện tại của khách hàng. Việc đổi email hoặc số điện thoại chỉ cập nhật một nơi. Nếu tổ chức cần lịch sử thay đổi hồ sơ khách hàng, có thể bổ sung bảng customer_profile_history hoặc audit event riêng; không nên mặc định mọi lần cập nhật đều cần snapshot toàn bộ hồ sơ.

### 5.2. Bảng customer_addresses

```sql
CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    recipient_name TEXT NOT NULL,
    address_line1 TEXT NOT NULL,
    address_line2 TEXT,
    city TEXT NOT NULL,
    region TEXT,
    postal_code VARCHAR(16),
    country_code CHAR(2) NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX customer_one_default_address_uq
ON customer_addresses(customer_id)
WHERE is_default;
```

Một khách hàng có thể có nhiều địa chỉ, nhưng trong ví dụ chỉ cho phép một địa chỉ mặc định. Partial unique index bảo đảm quy tắc đó ở DBMS. Ứng dụng cần đổi địa chỉ mặc định trong transaction để không tạo khoảng thời gian không có hoặc có hai địa chỉ mặc định ngoài ý muốn.

### 5.3. Bảng products

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_unit_price NUMERIC(19, 4) NOT NULL
        CHECK (current_unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

products giữ mô tả và giá hiện tại để hiển thị catalog. Khi sản phẩm đổi tên hoặc giá, cập nhật ở đây không được làm thay đổi order_items đã tạo.

### 5.4. Bảng order_statuses

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(24) PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO order_statuses (status_code, display_name, is_terminal)
VALUES
    ('pending', 'Chờ xác nhận', FALSE),
    ('paid', 'Đã thanh toán', FALSE),
    ('packing', 'Đang đóng gói', FALSE),
    ('shipped', 'Đang giao', FALSE),
    ('completed', 'Hoàn tất', TRUE),
    ('cancelled', 'Đã hủy', TRUE);
```

Lookup table phù hợp khi trạng thái có tên hiển thị, metadata hoặc có thể được quản trị. Bảng này xác định tập trạng thái hợp lệ; quy tắc chuyển từ trạng thái nào sang trạng thái nào cần được thực thi riêng.

### 5.5. Bảng orders

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    currency_code CHAR(3) NOT NULL,
    shipping_address_id BIGINT
        REFERENCES customer_addresses(address_id) ON DELETE SET NULL,
    buyer_name_snapshot TEXT NOT NULL,
    buyer_email_snapshot TEXT NOT NULL,
    shipping_recipient_snapshot TEXT NOT NULL,
    shipping_line1_snapshot TEXT NOT NULL,
    shipping_line2_snapshot TEXT,
    shipping_city_snapshot TEXT NOT NULL,
    shipping_region_snapshot TEXT,
    shipping_postal_code_snapshot VARCHAR(16),
    shipping_country_code_snapshot CHAR(2) NOT NULL,
    subtotal_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (subtotal_snapshot >= 0),
    discount_total_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (discount_total_snapshot >= 0),
    tax_total_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (tax_total_snapshot >= 0),
    grand_total_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (grand_total_snapshot >= 0),
    pricing_rule_version VARCHAR(40) NOT NULL,
    CHECK (discount_total_snapshot <= subtotal_snapshot),
    CHECK (
        grand_total_snapshot =
        subtotal_snapshot - discount_total_snapshot + tax_total_snapshot
    )
);
```

customer_id liên kết đơn với khách hàng để tra cứu quan hệ hiện tại. Các cột snapshot giữ thông tin cần thiết để giải thích đơn đã đặt. shipping_address_id là tham chiếu tùy chọn tới địa chỉ nguồn; nếu địa chỉ bị xóa, FK đặt giá trị tham chiếu thành NULL nhưng các cột snapshot vẫn còn.

Không xóa khách hàng hoặc sản phẩm đang được đơn hàng tham chiếu theo kiểu cascade. Thông thường nên ngừng hoạt động hoặc ẩn bản ghi chủ, giữ quan hệ lịch sử và áp dụng chính sách retention riêng.

### 5.6. Bảng order_items

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    sku_snapshot VARCHAR(40) NOT NULL,
    product_name_snapshot TEXT NOT NULL,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (unit_price_snapshot >= 0),
    line_subtotal_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (line_subtotal_snapshot >= 0),
    discount_amount_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (discount_amount_snapshot >= 0),
    tax_rate_snapshot NUMERIC(9, 6) NOT NULL
        CHECK (tax_rate_snapshot >= 0),
    tax_amount_snapshot NUMERIC(19, 4) NOT NULL DEFAULT 0
        CHECK (tax_amount_snapshot >= 0),
    line_total_snapshot NUMERIC(19, 4) NOT NULL
        CHECK (line_total_snapshot >= 0),
    PRIMARY KEY (order_id, line_no),
    CHECK (discount_amount_snapshot <= line_subtotal_snapshot),
    CHECK (
        line_total_snapshot =
        line_subtotal_snapshot - discount_amount_snapshot + tax_amount_snapshot
    )
);

CREATE INDEX order_items_product_idx
ON order_items(product_id);
```

Khóa chính ghép (order_id, line_no) xác định duy nhất một dòng trong đơn. product_id giữ liên kết tới sản phẩm chủ; SKU, tên và giá snapshot là giá trị đã được chốt tại thời điểm đặt hàng. ON DELETE RESTRICT ngăn xóa sản phẩm còn được dùng trong lịch sử.

Trong ví dụ, line_subtotal_snapshot, discount_amount_snapshot, tax_rate_snapshot, tax_amount_snapshot và line_total_snapshot được tính theo quy tắc giá/thuế tại thời điểm đặt hàng. Công thức thực tế phải tuân theo luật thuế, thứ tự áp dụng chiết khấu và quy tắc làm tròn của tổ chức.

### 5.7. Bảng order_status_history

```sql
CREATE TABLE order_status_history (
    history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by TEXT NOT NULL,
    reason TEXT
);

CREATE INDEX order_status_history_order_time_idx
ON order_status_history(order_id, changed_at, history_id);
```

Bảng này là lịch sử sự kiện: mỗi lần trạng thái đổi thì thêm một hàng. Không ghi đè lịch sử cũ bằng cách chỉ cập nhật orders.status_code. orders.status_code giữ trạng thái hiện tại để truy vấn nhanh; order_status_history giải thích quá trình đã diễn ra.

### 5.8. Bảng payments

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    provider_code VARCHAR(32) NOT NULL,
    provider_reference VARCHAR(100),
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    amount NUMERIC(19, 4) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL,
    payment_status VARCHAR(24) NOT NULL
        CHECK (payment_status IN ('initiated', 'authorized', 'captured', 'failed', 'refunded')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

CREATE INDEX payments_order_idx ON payments(order_id);
```

Mỗi lần thử thanh toán là một bản ghi riêng để giữ được retry, thất bại và giao dịch thành công. idempotency_key giúp nhận diện yêu cầu lặp từ client/provider; logic xử lý cần bảo đảm một yêu cầu lặp không tạo ra tác động nghiệp vụ hai lần.

### 5.9. Sơ đồ quan hệ tổng thể

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : has
    CUSTOMERS ||--o{ ORDERS : places
    CUSTOMER_ADDRESSES o|--o{ ORDERS : source_for
    ORDER_STATUSES ||--o{ ORDERS : current_status
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    ORDERS ||--o{ ORDER_STATUS_HISTORY : records
    ORDER_STATUSES ||--o{ ORDER_STATUS_HISTORY : status_event
    ORDERS ||--o{ PAYMENTS : paid_by
```

Sơ đồ tập trung vào quan hệ chính. Các cột snapshot được lưu ngay trên đơn và dòng đơn, không phải FK tới dữ liệu chủ hiện tại.

## 6. Vì sao phải giữ snapshot lịch sử?

Chuẩn hóa giải quyết lặp dữ liệu chủ; snapshot giữ sự thật của giao dịch tại thời điểm xảy ra. Hai mục tiêu này bổ sung cho nhau.

### 6.1. Giá và mô tả sản phẩm tại thời điểm bán

Giả sử sản phẩm P301 có tên “Bàn phím cơ” và giá 850.000. Khách đặt một chiếc vào ngày 10/06. Ngày 20/06, cửa hàng đổi tên thành “Bàn phím cơ Pro” và giá thành 920.000.

Nếu hóa đơn cũ JOIN products để lấy tên và giá hiện tại, hóa đơn ngày 10/06 sẽ hiển thị tên/giá mới. Điều đó làm sai lịch sử.

Vì vậy order_items giữ:

- product_id: liên kết tới sản phẩm chủ.
- sku_snapshot: SKU được ghi nhận trong đơn.
- product_name_snapshot: tên hiển thị khi bán.
- unit_price_snapshot: đơn giá đã áp dụng.
- tax_rate_snapshot, tax_amount_snapshot: quy tắc/giá trị thuế đã áp dụng.
- discount_amount_snapshot: chiết khấu đã áp dụng.
- line_total_snapshot: tổng dòng đã chốt.

Sản phẩm chủ có thể đổi tên, giá hoặc ngừng kinh doanh mà không thay đổi chứng từ giao dịch cũ.

### 6.2. Địa chỉ giao hàng tại thời điểm đặt

Khách hàng có thể chuyển nhà hoặc sửa địa chỉ trong hồ sơ. Nếu đơn chỉ lưu address_id rồi luôn JOIN địa chỉ hiện tại, đơn cũ có thể hiển thị địa chỉ mới.

orders vì vậy giữ snapshot người nhận, địa chỉ, thành phố, mã bưu chính và quốc gia tại thời điểm đặt. shipping_address_id là tham chiếu nguồn để hỗ trợ tra cứu; snapshot mới là dữ liệu dùng để tái dựng địa chỉ giao hàng của đơn.

### 6.3. Danh tính người mua và thông tin hóa đơn

Tùy yêu cầu nghiệp vụ và pháp lý, chứng từ có thể cần giữ tên người mua, email nhận hóa đơn, tên pháp nhân, mã số thuế hoặc địa chỉ thanh toán tại thời điểm phát hành. Chỉ chụp các trường thực sự cần cho chứng từ và thời hạn lưu trữ.

Không nên sao chép toàn bộ hồ sơ khách hàng vào mọi đơn hàng nếu không có mục đích rõ ràng. Mỗi snapshot cá nhân bổ sung một bản sao dữ liệu cần bảo vệ và quản lý retention.

### 6.4. Tổng tiền và quy tắc tính

Một hóa đơn cần giải thích được tổng tiền được tạo ra từ đâu. Vì vậy có thể giữ:

- Subtotal trước chiết khấu.
- Chiết khấu.
- Thuế suất và tiền thuế.
- Tổng cuối cùng.
- Currency.
- Phiên bản quy tắc giá/thuế hoặc mã chương trình khuyến mại.

Nếu chỉ lưu tổng cuối cùng, khi quy tắc thuế hoặc khuyến mại thay đổi sẽ khó tái hiện cách tính. Nếu chỉ lưu giá hiện tại và tính lại, kết quả lịch sử có thể đổi.

Không phải mọi giá trị tổng hợp đều cần snapshot. Hãy quyết định theo yêu cầu kiểm toán, chứng từ, đối soát và khả năng tái tính chính xác.

## 7. Snapshot có vi phạm chuẩn hóa không?

Đây là câu hỏi quan trọng trong bài tập.

Nếu lưu product_name hiện tại trong products và đồng thời sao chép vào order_items với tên product_name_snapshot, hai cột có vẻ trùng nội dung. Nhưng ý nghĩa khác nhau:

| Cột | Ý nghĩa | Có được thay đổi khi sản phẩm đổi tên? |
|---|---|---|
| products.product_name | Tên hiện tại trong catalog | Có |
| order_items.product_name_snapshot | Tên được ghi trên dòng hàng tại thời điểm bán | Không |

Snapshot không phải bản sao cập nhật liên tục của dữ liệu chủ. Nó là một thuộc tính bất biến của sự kiện bán hàng.

Với khóa (order_id, line_no), các thuộc tính snapshot mô tả dòng giao dịch cụ thể. Chúng không có nghĩa “tên hiện tại của product_id”; chúng có nghĩa “tên đã dùng trong dòng hàng này”. Do đó không được đồng bộ snapshot bằng trigger mỗi khi products thay đổi.

### 7.1. Nguyên tắc chọn snapshot

Giữ snapshot khi:

- Giá trị có thể thay đổi sau giao dịch.
- Giá trị cần để giải thích, tái dựng hoặc đối soát sự kiện cũ.
- Giá trị đã được áp dụng để tính tiền, quyền lợi hoặc nghĩa vụ.
- Nguồn gốc có thể bị xóa, ẩn hoặc thay đổi theo thời gian.

Chỉ tham chiếu dữ liệu chủ khi:

- Chỉ cần thông tin hiện tại.
- Lịch sử không có ý nghĩa nghiệp vụ.
- Có thể tái tạo dữ liệu từ nguồn có phiên bản đáng tin cậy.
- Việc sao chép làm tăng rủi ro dữ liệu cá nhân hoặc chi phí mà không có lợi ích.

### 7.2. Snapshot không phải giải pháp thay thế mọi lịch sử

Nếu cần biết giá catalog đã thay đổi qua từng ngày, chỉ có giá hiện tại trong products và giá bán trong order_items là chưa đủ. Cần một bảng price history hoặc event log riêng.

Ví dụ:

```sql
CREATE TABLE product_price_history (
    price_history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    currency_code CHAR(3) NOT NULL,
    unit_price NUMERIC(19, 4) NOT NULL CHECK (unit_price >= 0),
    effective_at TIMESTAMPTZ NOT NULL,
    changed_by TEXT NOT NULL,
    change_reason TEXT
);

CREATE INDEX product_price_history_lookup_idx
ON product_price_history(product_id, currency_code, effective_at DESC);
```

Bảng này ghi các lần đổi giá. Nó trả lời “giá catalog được khai báo ở thời điểm nào?”. order_items trả lời “đơn hàng cụ thể đã áp dụng giá nào?”. Hai câu hỏi khác nhau nên hai loại lịch sử có thể cùng cần tồn tại.

Có thể tìm giá gần nhất có hiệu lực tại một thời điểm:

```sql
SELECT unit_price, effective_at
FROM product_price_history
WHERE product_id = 301
  AND currency_code = 'VND'
  AND effective_at <= TIMESTAMPTZ '2026-06-10 09:00:00+07'
ORDER BY effective_at DESC, price_history_id DESC
LIMIT 1;
```

Truy vấn này giả định mỗi lần thay đổi giá được ghi thành một event và effective_at là thời điểm bắt đầu hiệu lực. Nếu cần quản lý các khoảng hiệu lực không chồng lấn, cần bổ sung ràng buộc và quy trình ghi version tương ứng.

## 8. Snapshot trạng thái và lịch sử thay đổi

orders.status_code giữ trạng thái hiện tại để danh sách đơn có thể lọc nhanh. order_status_history lưu từng lần chuyển trạng thái.

Ví dụ một đơn có chuỗi:

| Thời điểm | Trạng thái | Người thực hiện |
|---|---|---|
| 10/06 09:00 | pending | checkout-service |
| 10/06 09:02 | paid | payment-worker |
| 10/06 10:15 | packing | warehouse-user-17 |
| 10/06 15:40 | shipped | fulfillment-service |
| 12/06 11:20 | completed | delivery-webhook |

Nếu chỉ lưu trạng thái cuối cùng completed, không thể giải thích lúc nào thanh toán, đóng gói và giao hàng diễn ra.

### 8.1. Ghi trạng thái và lịch sử trong cùng transaction

```sql
BEGIN;

WITH changed AS (
    UPDATE orders
    SET status_code = 'paid'
    WHERE order_id = 501
      AND status_code = 'pending'
    RETURNING order_id, status_code
)
INSERT INTO order_status_history (
    order_id, status_code, changed_by, reason
)
SELECT order_id, status_code, 'payment-worker', 'Payment confirmed'
FROM changed;

COMMIT;
```

Nếu không có đơn ở trạng thái pending, CTE không trả hàng và không ghi event lịch sử. Trong ứng dụng, cần kiểm tra số hàng được cập nhật để biết chuyển trạng thái có thành công không. Có thể mở rộng kiểm tra quyền chuyển trạng thái bằng bảng transition hoặc logic nghiệp vụ.

Việc cập nhật trạng thái hiện tại và ghi event trong cùng transaction tránh tình huống trạng thái đổi nhưng lịch sử không được ghi, hoặc lịch sử ghi thành công trong khi trạng thái không đổi.

### 8.2. Truy vấn timeline

```sql
SELECT
    status_code,
    changed_at,
    changed_by,
    reason
FROM order_status_history
WHERE order_id = 501
ORDER BY changed_at, history_id;
```

Không sửa các hàng lịch sử cũ khi có sự kiện mới. Nếu cần sửa một sự kiện do nhập sai, hãy dùng quy trình correction có audit hoặc ghi event điều chỉnh thay vì xóa dấu vết mà không có giải thích.

## 9. Tạo đơn hàng và chụp snapshot trong transaction

Snapshot phải được lấy tại thời điểm giao dịch được xác nhận. Không tạo đơn trước, rồi nhiều giờ sau mới JOIN dữ liệu chủ để điền snapshot vì tên, địa chỉ hoặc giá có thể đã thay đổi.

### 9.1. Tạo header từ dữ liệu chủ

Ví dụ tạo đơn từ khách hàng và địa chỉ đã chọn:

```sql
BEGIN;

INSERT INTO orders (
    customer_id,
    status_code,
    currency_code,
    shipping_address_id,
    buyer_name_snapshot,
    buyer_email_snapshot,
    shipping_recipient_snapshot,
    shipping_line1_snapshot,
    shipping_line2_snapshot,
    shipping_city_snapshot,
    shipping_region_snapshot,
    shipping_postal_code_snapshot,
    shipping_country_code_snapshot,
    subtotal_snapshot,
    discount_total_snapshot,
    tax_total_snapshot,
    grand_total_snapshot,
    pricing_rule_version
)
SELECT
    c.customer_id,
    'pending',
    'VND',
    a.address_id,
    c.full_name,
    c.email,
    a.recipient_name,
    a.address_line1,
    a.address_line2,
    a.city,
    a.region,
    a.postal_code,
    a.country_code,
    0, 0, 0, 0,
    'pricing-v1'
FROM customers AS c
JOIN customer_addresses AS a
  ON a.customer_id = c.customer_id
WHERE c.customer_id = 21
  AND a.address_id = 88
  AND c.is_active = TRUE
RETURNING order_id;
```

Ứng dụng lấy order_id được trả về rồi tiếp tục thêm dòng hàng trong cùng transaction. Nếu không tìm thấy khách hàng hoặc địa chỉ không thuộc khách hàng đó, INSERT không tạo đơn.

Các ví dụ phía dưới dùng order_id = 9001 làm giá trị minh họa đã được trả về; ứng dụng phải bind ID thực tế nhận từ RETURNING, không giả định sequence luôn sinh ra 9001.

### 9.2. Chụp dữ liệu sản phẩm vào dòng đơn

Trong cùng transaction, ứng dụng đọc sản phẩm và tạo order_items từ thông tin được xác nhận:

```sql
INSERT INTO order_items (
    order_id,
    line_no,
    product_id,
    sku_snapshot,
    product_name_snapshot,
    quantity,
    unit_price_snapshot,
    line_subtotal_snapshot,
    discount_amount_snapshot,
    tax_rate_snapshot,
    tax_amount_snapshot,
    line_total_snapshot
)
SELECT
    9001,
    1,
    p.product_id,
    p.sku,
    p.product_name,
    2,
    p.current_unit_price,
    2 * p.current_unit_price,
    0,
    0.08,
    2 * p.current_unit_price * 0.08,
    2 * p.current_unit_price * 1.08
FROM products AS p
WHERE p.product_id = 301
  AND p.currency_code = 'VND'
  AND p.is_active = TRUE;
```

Đây là ví dụ minh họa một dòng với thuế suất 8%, không phải quy tắc thuế chung. Trong hệ thống thật, phải áp dụng chính sách thuế, giảm giá, làm tròn và currency chính xác. Cần kiểm tra số hàng được insert; nếu sản phẩm không tồn tại hoặc đã ngừng bán thì hủy transaction.

Điều kiện currency_code bảo đảm ví dụ chỉ lấy sản phẩm được định giá bằng VND, cùng loại tiền của đơn hàng. Với nhiều currency, nên lấy giá từ bảng giá theo product_id và currency_code thay vì dùng một giá duy nhất trên products.

Khi giá có thể được cập nhật đồng thời, ứng dụng cần chốt phiên bản giá nhất quán: có thể đọc/khóa bản ghi giá trong transaction, hoặc đọc từ bảng giá có version/effective time rồi ghi lại version cùng snapshot. Không lấy giá ở một thời điểm, sau đó lấy thuế/chiết khấu ở thời điểm khác mà không có quy tắc rõ ràng.

### 9.3. Tính tổng đơn từ các dòng đã chụp

Sau khi thêm toàn bộ dòng, cập nhật tổng từ snapshot dòng hàng:

```sql
UPDATE orders AS o
SET subtotal_snapshot = x.subtotal,
    discount_total_snapshot = x.discount_total,
    tax_total_snapshot = x.tax_total,
    grand_total_snapshot =
        x.subtotal - x.discount_total + x.tax_total
FROM (
    SELECT
        order_id,
        SUM(line_subtotal_snapshot) AS subtotal,
        SUM(discount_amount_snapshot) AS discount_total,
        SUM(tax_amount_snapshot) AS tax_total
    FROM order_items
    WHERE order_id = 9001
    GROUP BY order_id
) AS x
WHERE o.order_id = x.order_id;
```

Ứng dụng cần kiểm tra số dòng, tổng tiền và quy tắc rounding trước COMMIT. Các giá trị tổng ở orders là snapshot tổng giao dịch đã chốt để tra cứu và đối soát; chúng phải được cập nhật cùng transaction với các dòng hàng.

Nếu không có dòng hàng nào được thêm, ứng dụng phải hủy transaction thay vì commit một đơn đã đặt nhưng không có nội dung.

### 9.4. Ghi trạng thái ban đầu và commit

```sql
INSERT INTO order_status_history (
    order_id, status_code, changed_by, reason
)
VALUES (9001, 'pending', 'checkout-service', 'Order created');

COMMIT;
```

Nếu bất kỳ bước nào thất bại, ROLLBACK để không để lại đơn thiếu dòng, tổng sai hoặc thiếu lịch sử ban đầu.

## 10. Truy vấn đơn lịch sử đúng cách

### 10.1. Hiển thị hóa đơn tại thời điểm đặt

```sql
SELECT
    o.order_id,
    o.placed_at,
    o.buyer_name_snapshot,
    o.buyer_email_snapshot,
    o.shipping_recipient_snapshot,
    o.shipping_line1_snapshot,
    o.shipping_city_snapshot,
    o.shipping_country_code_snapshot,
    oi.line_no,
    oi.sku_snapshot,
    oi.product_name_snapshot,
    oi.quantity,
    oi.unit_price_snapshot,
    oi.discount_amount_snapshot,
    oi.tax_amount_snapshot,
    oi.line_total_snapshot,
    o.currency_code,
    o.grand_total_snapshot
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.order_id = 9001
ORDER BY oi.line_no;
```

Truy vấn dùng snapshot trên đơn và dòng đơn. Không JOIN products để lấy product_name hoặc current_unit_price khi tái dựng hóa đơn cũ.

### 10.2. Hiển thị thông tin sản phẩm hiện tại

Nếu màn hình muốn cho nhân viên biết sản phẩm hiện đang được bán thế nào, có thể JOIN products:

```sql
SELECT
    oi.order_id,
    oi.product_name_snapshot AS product_name_at_order,
    p.product_name AS current_product_name,
    oi.unit_price_snapshot AS sold_unit_price,
    p.current_unit_price AS current_catalog_price
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.order_id = 9001;
```

Đặt tên cột rõ ràng để người đọc không nhầm giá bán lịch sử với giá catalog hiện tại.

### 10.3. Tái dựng trạng thái tại một thời điểm

Để tìm trạng thái cuối cùng đã ghi nhận trước một thời điểm:

```sql
SELECT status_code, changed_at, changed_by
FROM order_status_history
WHERE order_id = 9001
  AND changed_at <= TIMESTAMPTZ '2026-06-11 12:00:00+07'
ORDER BY changed_at DESC, history_id DESC
LIMIT 1;
```

Đây là trạng thái theo event history. Nếu event có thể đến muộn hoặc được backfill, cần thêm quy tắc về thời điểm hiệu lực và thời điểm ghi nhận để tránh hiểu sai thứ tự lịch sử.

## 11. Những loại snapshot cần giữ và không cần giữ

Không nên chụp toàn bộ database mỗi khi một đơn hàng được tạo. Hãy xác định giá trị nào có ý nghĩa lịch sử và nơi lưu phù hợp.

| Dữ liệu | Có nên snapshot? | Lý do / nơi lưu |
|---|---|---|
| SKU và tên sản phẩm trên dòng đơn | Có | Nội dung đã bán; lưu trong order_items |
| Giá bán, currency, chiết khấu và thuế đã áp dụng | Có | Cơ sở đối soát; lưu trong order_items/orders |
| Địa chỉ giao hàng và người nhận | Có | Địa chỉ có thể đổi; lưu trong orders |
| Tên/email người mua trên chứng từ | Theo yêu cầu | Giữ đúng chứng từ; giới hạn dữ liệu cá nhân |
| Trạng thái đơn qua từng lần đổi | Có | Lưu event trong order_status_history |
| Giá catalog qua các lần thay đổi | Nếu cần audit/catalog history | Lưu product_price_history |
| Tên sản phẩm hiện tại | Không cần chụp lại để thay thế catalog | Lấy từ products cho màn hình hiện tại |
| Mô tả marketing không liên quan giao dịch | Thường không | Tránh sao chép dữ liệu không cần thiết |
| Toàn bộ hồ sơ khách hàng mỗi lần đặt | Không mặc định | Chỉ giữ trường cần thiết cho chứng từ |
| Tổng hợp dashboard có thể tính lại | Tùy SLA | Có thể materialize/cache, không nhất thiết là snapshot chứng từ |

### 11.1. Snapshot là bất biến sau khi chốt

Sau khi đơn được xác nhận, các trường snapshot không được cập nhật theo dữ liệu chủ. Nếu phát hiện sai, cần quy trình điều chỉnh có dấu vết:

- Hủy hoặc lập chứng từ điều chỉnh theo quy tắc nghiệp vụ.
- Ghi người thực hiện, thời điểm và lý do.
- Giữ giá trị gốc nếu yêu cầu audit cần truy vết.
- Không sửa âm thầm giá hoặc địa chỉ lịch sử.

### 11.2. Chọn snapshot hay version reference?

Có hai cách lưu lịch sử:

**Snapshot trực tiếp:** sao chép giá trị quan trọng vào dòng giao dịch. Cách này dễ tái dựng và ít phụ thuộc vào bảng lịch sử khác.

**Version reference:** giao dịch tham chiếu một phiên bản dữ liệu đã được lưu bất biến, ví dụ product_price_version_id. Cách này tránh lặp nhiều trường nếu nhiều giao dịch dùng cùng phiên bản, nhưng yêu cầu bảng version không bị sửa/xóa và phải giữ lâu hơn mọi giao dịch tham chiếu.

Có thể kết hợp: giữ version reference để truy nguyên nguồn giá và giữ các trường snapshot cần thiết trên chứng từ để hiển thị độc lập.

## 12. Snapshot nghiệp vụ khác backup database

Hai khái niệm cùng có chữ “snapshot” nhưng mục tiêu khác nhau:

| Tiêu chí | Snapshot nghiệp vụ | Backup / storage snapshot / PITR |
|---|---|---|
| Mục tiêu | Giải thích sự kiện và trạng thái nghiệp vụ trong quá khứ | Khôi phục database sau lỗi hoặc mất dữ liệu |
| Phạm vi | Một đơn, dòng hàng, địa chỉ, trạng thái hoặc phiên bản giá | Một database, cluster, volume hoặc thời điểm |
| Cách truy cập | Truy vấn trực tiếp bằng SQL trong hệ thống hiện tại | Restore vào môi trường khôi phục hoặc replay log |
| Thời hạn | Theo chứng từ, audit và retention nghiệp vụ | Theo chính sách backup/DR |
| Ví dụ | Giá đã bán, địa chỉ giao hàng, lịch sử trạng thái | Base backup, WAL archive, PITR |

Backup tại một thời điểm có thể khôi phục dữ liệu của toàn cluster, nhưng không thuận tiện để truy vấn từng giá bán lịch sử trong hệ thống hiện tại. Ngược lại, order_items snapshot giữ giá bán của đơn nhưng không bảo vệ database khỏi hỏng storage.

**Cần cả hai khi yêu cầu nghiệp vụ và vận hành đòi hỏi:** snapshot nghiệp vụ để giải thích giao dịch; backup/PITR để khôi phục hệ thống.

## 13. Retention, bảo mật và quyền riêng tư

Snapshot lịch sử có thể chứa thông tin cá nhân như tên, email, địa chỉ và số điện thoại. Mỗi bản sao bổ sung một nơi cần bảo vệ và quản lý thời hạn.

Một chính sách retention cần xác định:

1. Loại chứng từ hoặc sự kiện nào phải giữ.
2. Thời hạn theo yêu cầu pháp lý, kế toán, hợp đồng và chính sách tổ chức.
3. Ai được đọc snapshot và vì mục đích nào.
4. Trường nào có thể mask, pseudonymize hoặc xóa sau khi hết mục đích.
5. Backup, replica, export và data warehouse xử lý dữ liệu hết hạn ra sao.
6. Cách ngăn dữ liệu đã xóa bị nạp lại từ bản sao cũ.

Không tự đặt một thời hạn pháp lý chung cho mọi hệ thống. Thời hạn phải được xác định theo khu vực hoạt động và loại dữ liệu. Chỉ lưu những trường cần thiết để chứng minh giao dịch; tránh sao chép toàn bộ profile hoặc dữ liệu nhạy cảm không cần thiết.

### 13.1. Bảng retention minh họa

| Nhóm dữ liệu | Quy tắc retention cần xác định |
|---|---|
| Đơn hàng và dòng hàng | Theo thời hạn lưu chứng từ và nghĩa vụ đối soát |
| Lịch sử trạng thái | Theo thời hạn audit và xử lý khiếu nại |
| Thông tin giao nhận | Theo nhu cầu chứng minh giao hàng; sau đó đánh giá mask/xóa |
| Hồ sơ khách hàng hiện tại | Theo trạng thái tài khoản và mục đích sử dụng |
| Lịch sử giá catalog | Theo nhu cầu audit giá và phân tích |
| Backup và WAL | Theo chính sách backup, RPO/RTO và yêu cầu phục hồi |
| Log ứng dụng | Theo mục đích bảo mật, điều tra và thời hạn lưu log |

Đây là khung để xây dựng chính sách, không phải thời hạn bắt buộc.

## 14. Bài thực hành theo nhóm

### Phần A — Phân tích bảng phẳng

Cho bảng order_export có các cột:

```text
order_id, line_no, placed_at,
customer_id, customer_name, customer_email,
shipping_address,
product_id, sku, product_name, current_price,
quantity, discount, tax_rate, line_total,
order_status, status_changed_at
```

Nhiều dòng có cùng order_id; mỗi dòng biểu diễn một sản phẩm trong đơn.

**Yêu cầu:**

1. Xác định khóa ứng viên của một dòng.
2. Chỉ ra các thuộc tính phụ thuộc vào order_id, customer_id, product_id và (order_id, line_no).
3. Chỉ ra update, insert và delete anomaly.
4. Phân rã bảng thành các thực thể và quan hệ phù hợp.

### Phần B — Xác định snapshot cần giữ

Khách hàng đặt hàng, sau đó:

- Đổi email và tên hiển thị.
- Đổi địa chỉ giao hàng mặc định.
- Sản phẩm đổi tên và tăng giá.
- Thuế suất được điều chỉnh cho các giao dịch mới.
- Đơn hàng chuyển từ pending sang paid, packing, shipped và completed.

**Yêu cầu:**

1. Xác định dữ liệu nào lấy từ bảng chủ hiện tại.
2. Xác định dữ liệu nào phải snapshot vào đơn hoặc dòng đơn.
3. Xác định lịch sử nào cần lưu thành bảng event riêng.
4. Giải thích vì sao không thể chỉ JOIN bảng chủ hiện tại để tái dựng hóa đơn cũ.

### Phần C — Thiết kế khóa và ràng buộc

Đề xuất:

- Primary key cho từng bảng.
- Foreign key giữa customer, address, order, product, status và payment.
- Unique constraint hoặc index cho SKU, email, idempotency key và địa chỉ mặc định.
- CHECK cho số lượng, giá, chiết khấu và tổng tiền.
- Chính sách ON DELETE phù hợp với dữ liệu lịch sử.

### Phần D — Truy vấn và transaction

Viết SQL để:

1. Tạo đơn từ customer và address, chụp snapshot.
2. Thêm một dòng hàng với giá và tên sản phẩm tại thời điểm đặt.
3. Ghi trạng thái ban đầu.
4. Chuyển trạng thái sang paid và ghi lịch sử trong cùng transaction.
5. Hiển thị hóa đơn cũ không phụ thuộc tên/giá sản phẩm hiện tại.
6. Xem trạng thái cuối cùng tại một thời điểm cho trước.

### Phần E — Chính sách giữ dữ liệu

Viết chính sách ngắn cho snapshot đơn hàng, lịch sử trạng thái, lịch sử giá, backup/PITR và dữ liệu cá nhân. Nêu ai được đọc, thời hạn cần xác định và cách xử lý khi hết retention.

## 15. Đáp án tham khảo và giải thích

### 15.1. Phân tích phụ thuộc hàm

Với một dòng được xác định bởi (order_id, line_no), các phụ thuộc điển hình:

```text
order_id -> placed_at, customer_id, order_status
customer_id -> customer_name, customer_email
product_id -> current_sku, current_product_name, current_price
(order_id, line_no) -> product_id, quantity, sold_price, discount, tax
```

Đây là mô tả dữ liệu chủ hiện tại. Các giá trị sold_price, product_name_snapshot, sku_snapshot được chốt theo dòng giao dịch nên phụ thuộc vào khóa dòng, không phải giá hiện tại của product_id.

### 15.2. Phân rã hợp lý

| Bảng | Khóa chính | Thuộc tính tiêu biểu |
|---|---|---|
| customers | customer_id | full_name, email, phone_number |
| customer_addresses | address_id | customer_id, recipient, address fields |
| products | product_id | sku, product_name, current_unit_price |
| orders | order_id | customer_id, status_code, placed_at, header snapshots, totals |
| order_items | (order_id, line_no) | product_id, product snapshots, quantity, applied amounts |
| order_statuses | status_code | display_name, is_terminal |
| order_status_history | history_id | order_id, status_code, changed_at, changed_by |
| payments | payment_id | order_id, provider, idempotency_key, amount, status |

### 15.3. Các snapshot cần giữ

| Snapshot | Lưu ở đâu | Vì sao |
|---|---|---|
| Buyer name/email trên chứng từ | orders | Hồ sơ khách hàng có thể đổi |
| Người nhận và địa chỉ giao hàng | orders | Địa chỉ nguồn có thể đổi hoặc bị xóa |
| SKU và tên sản phẩm lúc bán | order_items | Catalog có thể đổi tên hoặc ngừng bán |
| Đơn giá và số lượng | order_items | Giá hiện tại không phải giá đã bán |
| Thuế suất, tiền thuế, chiết khấu | order_items/orders | Giải thích phép tính của giao dịch |
| Currency và phiên bản quy tắc giá | orders | Tái dựng quy tắc đã áp dụng |
| Các lần đổi trạng thái | order_status_history | Giải thích timeline |
| Các lần đổi giá catalog | product_price_history nếu cần | Phân tích lịch sử giá ngoài giao dịch cụ thể |

Không cần snapshot toàn bộ mô tả marketing, tồn kho hiện tại hoặc mọi trường profile nếu chúng không có ý nghĩa đối với chứng từ và audit.

### 15.4. Truy vấn hóa đơn lịch sử

```sql
SELECT
    o.order_id,
    o.placed_at,
    o.buyer_name_snapshot,
    o.shipping_line1_snapshot,
    oi.sku_snapshot,
    oi.product_name_snapshot,
    oi.quantity,
    oi.unit_price_snapshot,
    oi.line_total_snapshot,
    o.grand_total_snapshot,
    o.currency_code
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.order_id = 9001
ORDER BY oi.line_no;
```

Truy vấn đọc snapshot đã chốt, do đó kết quả không đổi khi tên hoặc giá hiện tại của sản phẩm được cập nhật.

### 15.5. Chính sách xóa và lưu trữ

- Không xóa vật lý sản phẩm hoặc khách hàng đang được đơn hàng tham chiếu nếu việc xóa làm mất quan hệ lịch sử; ưu tiên deactivate hoặc ẩn.
- Giữ snapshot giao dịch và trạng thái theo thời hạn chứng từ/audit đã được tổ chức xác định.
- Hạn chế quyền đọc các trường cá nhân snapshot.
- Khi hết retention, mask, anonymize hoặc purge theo quy trình có audit và kiểm tra bản sao.
- Duy trì backup/PITR riêng để khôi phục DB; không dùng snapshot nghiệp vụ thay cho backup.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lưu toàn bộ đơn trong một bảng phẳng | Lặp khách hàng, sản phẩm và trạng thái | Phân rã theo thực thể và quan hệ |
| Chỉ lưu product_id trong dòng đơn | Không tái dựng được tên/giá đã bán nếu catalog thay đổi | Lưu SKU, tên và giá snapshot |
| Chỉ lưu address_id | Địa chỉ đơn cũ thay đổi theo hồ sơ khách | Snapshot địa chỉ giao hàng |
| Chỉ giữ status hiện tại | Mất timeline xử lý đơn | Bảng order_status_history |
| Cập nhật snapshot khi master thay đổi | Làm sai chứng từ cũ | Snapshot bất biến sau khi chốt |
| Dùng ON DELETE CASCADE cho đơn và dòng hàng | Xóa master có thể xóa lịch sử giao dịch | RESTRICT hoặc deactivate theo retention |
| Chụp toàn bộ profile khách hàng trên mọi đơn | Lặp dữ liệu cá nhân và tăng rủi ro | Chỉ snapshot trường cần thiết |
| Coi backup là lịch sử nghiệp vụ | Không truy vấn thuận tiện từng sự kiện trong DB hiện tại | Lưu event/snapshot nghiệp vụ riêng |
| Coi snapshot là backup | Không phục hồi được khi hỏng cluster | Duy trì backup, WAL và PITR độc lập |
| Ghi trạng thái và event ở hai transaction khác nhau | Current status và history có thể lệch | Ghi cùng transaction |

## 17. Tiêu chí đánh giá bài thực hành

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Phân tích chuẩn hóa | Giải thích 1NF, 2NF, 3NF và phụ thuộc hàm |
| Thiết kế quan hệ | ERD, PK, FK, cardinality và delete behavior |
| Tính toàn vẹn | UNIQUE, CHECK, NOT NULL và index phù hợp |
| Snapshot lịch sử | Chỉ ra trường cần giữ, thời điểm chụp và lý do |
| Transaction | Tạo đơn và ghi lịch sử nguyên tử |
| Truy vấn lịch sử | Hóa đơn không bị thay đổi bởi master data hiện tại |
| Retention và bảo mật | Có phạm vi, thời hạn cần xác định và quyền truy cập |
| Phân biệt backup | Giải thích rõ snapshot nghiệp vụ khác backup/PITR |

## 18. Tổng kết

- Chuẩn hóa dữ liệu chủ và quan hệ giao dịch giúp giảm update, insert và delete anomaly.
- 1NF loại bỏ nhóm lặp; 2NF loại bỏ phụ thuộc một phần vào khóa ghép; 3NF loại bỏ phụ thuộc bắc cầu không phù hợp.
- Customer, address, product, order, order item, status và payment cần được phân tách theo vai trò.
- Snapshot trên đơn và dòng đơn giữ sự thật tại thời điểm giao dịch: người mua, địa chỉ giao hàng, SKU, tên sản phẩm, giá, thuế, chiết khấu, currency và quy tắc áp dụng.
- Lịch sử trạng thái và lịch sử giá cần bảng event/version riêng khi nghiệp vụ cần giải thích quá trình thay đổi.
- Snapshot giao dịch là thuộc tính bất biến của sự kiện; không đồng bộ lại theo dữ liệu chủ hiện tại.
- Backup/storage snapshot/PITR phục vụ khôi phục database, không thay thế lịch sử nghiệp vụ có thể truy vấn.
- Snapshot có thể chứa dữ liệu cá nhân; cần tối thiểu hóa trường lưu, kiểm soát quyền và xác định retention.
- Ghi trạng thái hiện tại và lịch sử trong cùng transaction để tránh lệch dữ liệu.

Một thiết kế tốt vừa trả lời được **“thông tin hiện tại là gì?”** vừa trả lời được **“khi giao dịch xảy ra, các bên đã nhìn thấy và áp dụng những giá trị nào?”**. Chuẩn hóa bảo vệ dữ liệu hiện tại; snapshot và event history bảo vệ khả năng giải thích quá khứ.
