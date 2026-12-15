# Bản chụp giá, địa chỉ và thông tin tại thời điểm phát sinh nghiệp vụ

Một khách hàng mua chiếc máy lọc nước với giá **3.000.000 VND** và yêu cầu giao đến địa chỉ **12 Đường Hoa Mai, Quận A**. Sau một tháng, cửa hàng tăng giá sản phẩm lên **3.500.000 VND**; khách chuyển nhà và cập nhật địa chỉ mặc định trong tài khoản.

Nếu hệ thống xem lại đơn cũ bằng cách luôn nối đến **giá và địa chỉ hiện tại**, hóa đơn có thể bất ngờ hiển thị **3.500.000 VND** và một nơi giao hàng khác. Cả hai thông tin đều sai với **thỏa thuận tại thời điểm đặt hàng**, dù dữ liệu sản phẩm và khách hàng hiện tại vẫn chính xác.

Giải pháp thường dùng trong thiết kế quan hệ là lưu một **bản chụp (snapshot) nghiệp vụ** tại đúng thời điểm phát sinh sự kiện: đơn giá đã chốt, địa chỉ giao hàng được xác nhận, tên hàng trên chứng từ và các thông tin cần tái hiện giao dịch. Đây là một hình thức **phi chuẩn hóa có chủ đích**: một số giá trị được lưu lặp lại, không phải để tùy tiện giảm số phép `JOIN`, mà để bảo vệ **ý nghĩa lịch sử**.

Bài học thuộc chương **Phi chuẩn hóa** của nền tảng cơ sở dữ liệu. Nội dung kết nối mô hình quan hệ, khóa và ràng buộc toàn vẹn với SQL, giao dịch, cách chọn thời điểm ghi dữ liệu, kiểm soát đồng thời, báo cáo và các nguyên tắc vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **thông tin hiện tại**, **bản chụp tại thời điểm phát sinh nghiệp vụ** và **lịch sử thay đổi theo thời gian**.
- Giải thích vì sao giá, địa chỉ, tên sản phẩm hoặc thông tin bên nhận trên đơn hàng không nên phụ thuộc hoàn toàn vào bản ghi gốc có thể thay đổi.
- Chọn **thuộc tính cần chụp**, **mốc thời gian chụp** và **nguồn dữ liệu có thẩm quyền** theo yêu cầu cụ thể.
- Thiết kế bảng quan hệ chứa khóa ngoại tới thực thể gốc **đồng thời** lưu những giá trị lịch sử cần bảo toàn.
- Dùng giao dịch SQL, ràng buộc và nguyên tắc chống xử lý lặp để tránh snapshot thiếu, sai hoặc không nhất quán.
- Xem xét đánh đổi về dung lượng, chi phí ghi, sửa sai, quyền riêng tư, thuế, tiền tệ và khả năng truy vết.

## 2. Phi chuẩn hóa có chủ đích khác với sao chép dữ liệu tùy tiện

### 2.1. Thiết kế đã chuẩn hóa thường lưu một giá trị ở nơi có thẩm quyền

Giả sử ban đầu hệ thống có:

```text
customers(customer_id, full_name, default_address_id, ...)
customer_addresses(address_id, customer_id, recipient_name, street, city, ...)
products(product_id, sku, product_name, current_price, ...)
orders(order_id, customer_id, placed_at, ...)
order_items(order_id, line_no, product_id, quantity, ...)
```

Khi muốn hiển thị tên hàng trên đơn, ứng dụng nối `order_items.product_id` đến `products.product_name`. Khi muốn hiển thị địa chỉ giao, ứng dụng nối đến địa chỉ mặc định trong hồ sơ khách.

Thiết kế này phù hợp cho câu hỏi **“Tên sản phẩm và địa chỉ mặc định hiện nay là gì?”**. Nhưng nó không nhất thiết phù hợp cho câu hỏi **“Sản phẩm đã được bán dưới tên nào, giá nào và giao đến đâu khi đặt đơn này?”**

Một khóa ngoại bảo đảm bản ghi tham chiếu có quan hệ hợp lệ. Nó **không giữ nguyên những cột có thể thay đổi** trong bản ghi được tham chiếu.

### 2.2. Cùng một thông tin, hai ý nghĩa theo thời gian

| Dữ liệu | Giá trị hiện tại | Giá trị tại đơn hàng |
|---|---|---|
| Tên sản phẩm | Tên được dùng trên danh mục hôm nay. | Tên/mô tả mà khách nhìn thấy khi chốt đơn, nếu cần trên chứng từ. |
| Giá sản phẩm | Giá bán hiện hành, có thể thay đổi theo chính sách. | Đơn giá thực sự được hai bên chấp nhận trong giao dịch. |
| Địa chỉ khách hàng | Địa chỉ liên hệ hoặc địa chỉ giao mặc định mới nhất. | Địa chỉ giao hàng cụ thể được xác nhận cho đơn đó. |
| Tên người nhận | Thông tin người nhận mặc định hôm nay. | Tên người nhận được chỉ định cho lần giao hàng. |
| Mức thuế và phí | Biểu phí, quy tắc thuế hiện hành. | Mức thuế/phí đã tính và ghi nhận cho giao dịch theo quy định áp dụng. |
| SKU/mã nghiệp vụ | Mã hàng có thể được đổi theo cách quản lý danh mục. | Mã hàng đã xuất hiện trên dòng đơn hoặc chứng từ, nếu cần đối soát. |

**Đây không chỉ là hai bản sao giống nhau.** Sau khi đơn được xác nhận, `unit_price_at_order` là thuộc tính của **dòng giao dịch**, còn `current_price` là thuộc tính của **sản phẩm ở thời điểm hiện tại**. Chúng có **ngữ nghĩa và vòng đời khác nhau**.

### 2.3. Phân biệt các mục đích sao chép

| Cách lưu | Mục đích chính | Có cần cập nhật khi nguồn thay đổi? |
|---|---|---|
| **Snapshot nghiệp vụ** | Tái hiện dữ kiện đã chốt của một nghiệp vụ. | Thông thường **không**; sửa sai phải theo quy trình riêng. |
| **Cache** | Tăng tốc truy cập dữ liệu thường dùng. | Thường có; cần cơ chế làm mới/vô hiệu hóa. |
| **Cột tổng hợp dẫn xuất** | Đọc nhanh một phép tính như tổng dòng hàng. | Có, hoặc phải tái tính theo quy tắc rõ ràng. |
| **Bản sao đọc (read replica)** | Phân phối tải đọc hoặc phục vụ sẵn sàng. | Có, qua cơ chế sao chép; có thể trễ. |
| **Lịch sử phiên bản** | Truy vấn giá trị có hiệu lực tại nhiều thời điểm. | Thêm phiên bản mới, giữ/quản lý phiên bản cũ. |

Không nên gọi mọi cột trùng nhau là “snapshot”. **Snapshot cố ý giữ thông tin đã có ý nghĩa tại một mốc nghiệp vụ**, còn việc thêm bản sao thuần túy để đọc nhanh phải giải quyết vấn đề đồng bộ khác.

## 3. Tình huống xuyên suốt: giá và địa chỉ thay đổi sau khi đặt hàng

### 3.1. Dòng thời gian nghiệp vụ

Giả sử khách `C101` đặt sản phẩm `P501`:

| Ngày/mốc | Sự kiện | Giá hiện tại ở danh mục | Địa chỉ mặc định hiện tại |
|---|---|---:|---|
| 08/11/2026 | Khách xem sản phẩm, chưa đặt đơn. | 3.000.000 VND | 12 Đường Hoa Mai, Quận A |
| 09/11/2026 | Khách chấp nhận giá, địa chỉ và **xác nhận đơn O9001**. | 3.000.000 VND | 12 Đường Hoa Mai, Quận A |
| 16/11/2026 | Cửa hàng tăng giá cho những đơn mới. | 3.500.000 VND | 12 Đường Hoa Mai, Quận A |
| 25/11/2026 | Khách sửa địa chỉ mặc định trong tài khoản. | 3.500.000 VND | 78 Đường Bình An, Quận B |
| 15/12/2026 | Nhân viên xem lại đơn O9001. | 3.500.000 VND | 78 Đường Bình An, Quận B |

Kết quả cần đạt khi xem đơn `O9001`:

- **Giá đã chốt:** `3.000.000 VND`, không phải giá hiện tại.
- **Địa chỉ trên đơn:** `12 Đường Hoa Mai, Quận A`, không phải địa chỉ mặc định đã sửa.
- **Thông tin sản phẩm hiện tại:** vẫn có thể xem qua khóa ngoại nếu nhân viên cần đối chiếu danh mục.
- **Nhật ký giao hàng thực tế:** có thể khác địa chỉ lúc đặt nếu khách yêu cầu đổi địa điểm giao theo một quy trình được cho phép; không nên âm thầm thay bản chụp gốc.

### 3.2. Bản chụp không tự xuất hiện nhờ JOIN

Sơ đồ mô hình khởi đầu:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : "quản lý"
    ORDERS ||--|| ORDER_SHIPPING_SNAPSHOTS : "chốt địa chỉ"
    ORDERS ||--|{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "được mua"

    CUSTOMERS {
        bigint customer_id PK
        string current_name
    }
    CUSTOMER_ADDRESSES {
        bigint address_id PK
        bigint customer_id FK
        string street_line
        string city
    }
    PRODUCTS {
        bigint product_id PK
        string current_sku
        string current_name
        decimal current_unit_price
        bigint price_version
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        string customer_name_at_order
        string currency_code
        decimal shipping_fee_at_order
        decimal amount_due
        datetime placed_at
    }
    ORDER_SHIPPING_SNAPSHOTS {
        bigint order_id PK,FK
        bigint source_address_id FK
        string recipient_name
        string street_line
        string city
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        string sku_at_order
        string product_name_at_order
        decimal unit_price_at_order
        decimal discount_amount_at_order
        decimal tax_amount_at_order
    }
```

Các đường nối thể hiện quan hệ:

- `order_items.product_id` vẫn kết nối tới **sản phẩm hiện tại** cho các thao tác nội bộ.
- `order_items.sku_at_order`, `product_name_at_order` và `unit_price_at_order` giữ **thông tin đã chốt** của từng dòng hàng.
- `order_shipping_snapshots` lưu **địa chỉ giao hàng theo đơn**, không phụ thuộc việc khách đổi địa chỉ trong sổ địa chỉ.
- `orders.customer_id` vẫn nhận diện khách lâu dài; `customer_name_at_order` chỉ cần lưu nếu tên trên chứng từ/đơn là thông tin cần bảo toàn.

**Giới hạn của ERD:** ký hiệu `ORDERS–ORDER_ITEMS` gợi ý một đơn phải có ít nhất một dòng, nhưng một FK từ con tới cha không tự ngăn việc tồn tại một hàng đơn không có dòng. Điều kiện đó phải được bảo vệ bằng quy trình tạo đơn/hoàn tất đơn hoặc cơ chế bổ sung.

## 4. Chọn mốc chụp: “tại thời điểm nào?” quan trọng hơn “copy cột nào?”

### 4.1. Không phải mọi nghiệp vụ dùng cùng một thời điểm

Một chuỗi mua hàng điển hình có các mốc:

```mermaid
flowchart LR
    A["Xem sản phẩm"] --> B["Tạo giỏ hàng"]
    B --> C["Nhận báo giá"]
    C --> D["Xác nhận đặt hàng"]
    D --> E["Thanh toán được xác nhận"]
    E --> F["Xuất kho / bàn giao"]
    F --> G["Giao hàng hoàn tất"]
```

Cần phân biệt:

| Mốc | Dữ liệu thường cần ghi | Tính chất |
|---|---|---|
| Xem trang sản phẩm | Giá tham khảo, tồn kho tham khảo. | Có thể thay đổi; thường **chưa phải cam kết giao dịch**. |
| Tạo giỏ hàng | Sản phẩm, số lượng dự định mua. | Thường được phép cập nhật. |
| Chấp nhận báo giá | Giá/chính sách ưu đãi được đề nghị, thời hạn hiệu lực. | Có thể cần định danh/phiên bản báo giá. |
| **Xác nhận đơn** | Đơn giá đồng ý, số lượng, giảm giá, địa chỉ giao, người nhận. | Là thời điểm **chốt snapshot của đơn** nếu nghiệp vụ quy định. |
| Xuất hóa đơn | Thông tin người mua, loại chứng từ, thuế và số tiền trên hóa đơn. | Có thể là **snapshot chứng từ riêng**, theo quy định áp dụng. |
| Bàn giao cho vận chuyển | Người nhận và địa điểm giao được bàn giao cho đơn vị giao nhận. | Có thể tạo **bản chụp vận chuyển** nếu địa chỉ được điều chỉnh sau khi đặt. |

**Chụp quá sớm** sẽ biến giá trong giỏ hàng thành giá đã chốt dù chưa có thỏa thuận. **Chụp quá muộn** sẽ lấy giá/địa chỉ mới, làm mất thông tin khách đã đồng ý trước đó.

Hãy ghi rõ trong hợp đồng API và mô hình: `unit_price_at_order` là giá **lúc khách xác nhận đơn hợp lệ**, không phải giá lúc nhân viên mở trang quản trị hay lúc giao hàng.

### 4.2. Đặt tên cột để biểu thị ngữ nghĩa thời gian

Tên cột nên giúp người đọc biết nó là bản hiện tại hay bản đã chốt:

| Tên chưa rõ | Tên gợi ý | Ý nghĩa |
|---|---|---|
| `price` | `current_unit_price` trong Products | Giá hiện hành của sản phẩm. |
| `price` | `unit_price_at_order` trong OrderItems | Đơn giá được chốt trên dòng đơn. |
| `name` | `product_name_at_order` | Tên hàng trên đơn theo thời điểm chốt. |
| `address` | `shipping_address_at_order` hoặc bảng snapshot | Địa chỉ giao do khách xác nhận lúc đặt. |
| `tax` | `tax_amount_at_order` và dữ liệu chính sách cần thiết | Khoản thuế trên giao dịch theo quy tắc đã áp dụng. |

Một khóa ngoại tới dữ liệu hiện tại vẫn có ích, nhưng **không được dùng nó thay cho giá trị lịch sử khi nghiệp vụ đòi hỏi giá trị chốt**.

### 4.3. “Thời điểm phát sinh” có thể gồm hai loại thời gian

Trong một số hệ thống, cần phân biệt:

- **Thời điểm có hiệu lực nghiệp vụ (effective time):** khi đơn được xác nhận, giá có hiệu lực hoặc việc giao hàng thực sự xảy ra.
- **Thời điểm hệ thống ghi nhận (recorded time):** khi sự kiện được lưu vào DBMS, có thể muộn hơn do nhập lô, mất mạng hoặc xử lý đồng bộ.

Ví dụ: khách đặt hàng lúc 22:58 nhưng hệ thống offline đến 23:10 mới đồng bộ. Báo cáo theo **ngày đặt hàng thực tế** có thể khác báo cáo theo **ngày nhận bản ghi**.

Nếu hai mốc đều quan trọng, lưu riêng `placed_at` và `recorded_at` theo định nghĩa nghiệp vụ. Với các thời điểm tuyệt đối, kiểu `TIMESTAMPTZ` (PostgreSQL) hoặc biểu diễn thống nhất theo UTC thường hữu ích; ngày hiển thị trên hóa đơn còn phụ thuộc múi giờ và quy tắc pháp lý tại nơi áp dụng.

**Bản chụp dữ liệu nghiệp vụ không đồng nghĩa với “snapshot isolation” của giao dịch.** Một bên là các giá trị đã chốt được lưu; bên kia là cơ chế DBMS cung cấp góc nhìn nhất quán cho giao dịch theo mức cô lập.

## 5. Thiết kế SQL cho bản chụp giá và địa chỉ

Các ví dụ sau dùng **PostgreSQL** để có một bộ cú pháp nhất quán. Đây là mô hình học tập, không phải schema kế toán, thuế, thanh toán và vận chuyển hoàn chỉnh. Các kiểu số, ràng buộc và độ dài cần được điều chỉnh theo nghiệp vụ, đơn vị tiền và phiên bản DBMS.

### 5.1. Bảng dữ liệu hiện tại

```sql
-- PostgreSQL
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    current_name VARCHAR(160) NOT NULL
);

CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    recipient_name VARCHAR(160) NOT NULL,
    recipient_phone VARCHAR(30),
    street_line TEXT NOT NULL,
    city VARCHAR(120) NOT NULL,
    country_code CHAR(2) NOT NULL,
    postal_code VARCHAR(20)
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    current_sku VARCHAR(50) NOT NULL UNIQUE,
    current_name VARCHAR(200) NOT NULL,
    current_unit_price NUMERIC(18, 2) NOT NULL
        CHECK (current_unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    price_version BIGINT NOT NULL DEFAULT 1
        CHECK (price_version > 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

Điểm đáng chú ý:

- `current_name` và `current_unit_price` mô tả **giá trị hiện tại**, có thể thay đổi.
- `price_version` chỉ hữu ích nếu **mọi đường thay đổi giá** đều tăng phiên bản theo cùng quy tắc. Nó không tự tăng chỉ vì cột được khai báo `DEFAULT 1`.
- `customer_addresses` là sổ địa chỉ hiện tại; địa chỉ có thể được sửa. Việc một địa chỉ có cùng `address_id` không làm nội dung các cột của nó trở nên bất biến.
- `currency_code` cần một chính sách mã tiền tệ thống nhất, thường dựa trên danh mục được quản lý. `CHAR(3)` đơn thuần chưa bảo đảm mã có thật hay tương thích với sản phẩm và đơn hàng.

### 5.2. Bảng đơn và các giá trị đã chốt

```sql
-- PostgreSQL
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    request_key VARCHAR(80) NOT NULL,
    customer_name_at_order VARCHAR(160) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    shipping_fee_at_order NUMERIC(18, 2) NOT NULL
        CHECK (shipping_fee_at_order >= 0),
    amount_due NUMERIC(18, 2) NOT NULL
        CHECK (amount_due >= 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('PENDING_PAYMENT', 'PAID', 'CANCELLED')),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, request_key)
);

CREATE TABLE order_shipping_snapshots (
    order_id BIGINT PRIMARY KEY REFERENCES orders(order_id),
    source_address_id BIGINT NULL
        REFERENCES customer_addresses(address_id) ON DELETE SET NULL,
    recipient_name VARCHAR(160) NOT NULL,
    recipient_phone VARCHAR(30),
    street_line TEXT NOT NULL,
    city VARCHAR(120) NOT NULL,
    country_code CHAR(2) NOT NULL,
    postal_code VARCHAR(20)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    sku_at_order VARCHAR(50) NOT NULL,
    product_name_at_order VARCHAR(200) NOT NULL,
    price_version_at_order BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(18, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    discount_amount_at_order NUMERIC(18, 2) NOT NULL
        CHECK (discount_amount_at_order >= 0),
    tax_amount_at_order NUMERIC(18, 2) NOT NULL
        CHECK (tax_amount_at_order >= 0),
    PRIMARY KEY (order_id, line_no),
    CHECK (
        discount_amount_at_order <= quantity * unit_price_at_order
    )
);
```

**Giải thích trách nhiệm các khóa và giá trị:**

| Trường hoặc quan hệ | Mục đích |
|---|---|
| `orders.customer_id` | Dẫn tới khách hàng hiện tại; phục vụ tài khoản, hỗ trợ và phân quyền. |
| `orders.customer_name_at_order` | Giữ tên được dùng trên đơn/chứng từ nếu nghiệp vụ cần. |
| `order_shipping_snapshots.order_id` | Bảo đảm tối đa một bản chụp địa chỉ cho một đơn trong mô hình này. |
| `order_shipping_snapshots.source_address_id` | Tham chiếu tùy chọn tới địa chỉ nguồn để điều tra; **không dùng nó làm địa chỉ hiển thị lịch sử**. |
| `order_items.product_id` | Nhận diện sản phẩm gốc qua khóa ổn định. |
| `sku_at_order`, `product_name_at_order` | Giữ các thuộc tính xuất hiện khi giao dịch được chốt. |
| `price_version_at_order` | Truy vết phiên bản giá được xác nhận, nếu quy trình sản phẩm thực thi version đúng. |
| `unit_price_at_order` | Đơn giá được chấp nhận; không phải `products.current_unit_price` ngày hôm nay. |
| `discount_amount_at_order`, `tax_amount_at_order` | Giữ các khoản điều chỉnh được tính cho dòng tại mốc đã xác định. |
| `amount_due`, `shipping_fee_at_order` | Số tiền/chi phí cuối cùng theo đơn; phải được xác định và đối soát cùng các dòng. |

Mô hình chọn **một bản chụp địa chỉ giao cho mỗi đơn**. Nếu cho phép giao nhiều kiện tới nhiều địa chỉ, cần mô hình hóa các **shipment/delivery** riêng; không thể suy rằng một đơn luôn có một địa chỉ giao trong mọi doanh nghiệp.

**Giới hạn của DDL:** khóa ngoài `source_address_id` xác nhận địa chỉ nguồn tồn tại, **không chứng minh địa chỉ đó thuộc về `orders.customer_id`**. Ứng dụng phải kiểm tra quyền sở hữu nguồn khi xác nhận, hoặc thiết kế một khóa ngoại kết hợp/quan hệ bảo vệ phạm vi khách hàng. Tương tự, FK không tự bảo đảm có ít nhất một dòng `order_items` hoặc đúng một snapshot địa chỉ cho mọi đơn đã được xác nhận.

### 5.3. Dữ liệu một đơn hàng mẫu

Giả sử tại thời điểm xác nhận:

| Thuộc tính | Giá trị đã chốt |
|---|---|
| `orders.order_id` | 9001 |
| `orders.customer_id` | 101 |
| `orders.customer_name_at_order` | Nguyễn Minh An |
| `orders.currency_code` | VND |
| `orders.shipping_fee_at_order` | 30.000 |
| `order_items.quantity` | 1 |
| `order_items.unit_price_at_order` | 3.000.000 |
| `order_items.discount_amount_at_order` | 100.000 |
| `order_items.tax_amount_at_order` | 0 |
| `orders.amount_due` | 2.930.000 |
| `order_shipping_snapshots.street_line` | 12 Đường Hoa Mai |
| `order_shipping_snapshots.city` | Quận A |

Phép tính ở ví dụ:

\[
\text{Tiền phải trả}
= 1 \times 3.000.000 - 100.000 + 0 + 30.000
= 2.930.000\ \text{VND}
\]

Đây là ví dụ **giả định chính sách giá**, không phải quy định thuế phổ quát. Trong hệ thật, thuế, khuyến mại, phí vận chuyển và đơn vị làm tròn phải được xác định theo loại hàng, khu vực và thời điểm áp dụng.

Sau khi tăng giá sản phẩm thành 3.500.000, **chỉ cột `products.current_unit_price` cần thay đổi**. Các cột `order_items.unit_price_at_order` và `orders.amount_due` của đơn 9001 không được âm thầm tính lại.

## 6. Lưu snapshot trong giao dịch nào để bảo đảm nhất quán?

### 6.1. Nguyên tắc: xác nhận dữ liệu, chụp và tạo đơn trong một phạm vi ghi có kiểm soát

Luồng logic khi khách nhấn **Đặt hàng**:

```mermaid
flowchart TD
    A["Nhận yêu cầu checkout kèm request key"] --> B["Kiểm tra khách, địa chỉ, sản phẩm và quyền"]
    B --> C["Đối chiếu báo giá/phiên bản giá và chính sách hiệu lực"]
    C --> D{"Dữ liệu được chấp nhận?"}
    D -->|"Không"| E["Trả yêu cầu xác nhận lại hoặc lỗi hợp lệ"]
    D -->|"Có"| F["Mở giao dịch, khóa/kiểm tra các hàng liên quan"]
    F --> G["Ghi orders và snapshot địa chỉ"]
    G --> H["Ghi tất cả order_items và khoản tiền đã chốt"]
    H --> I{"Kiểm tra đầy đủ và đối soát tổng"}
    I -->|"Sai"| J["ROLLBACK toàn bộ"]
    I -->|"Đúng"| K["COMMIT"]
    K --> L["Chỉ báo thành công sau khi có kết quả xác nhận"]
```

Hãy lưu ý hai việc:

1. **Giữ đồng nhất dữ liệu nguồn ở thời điểm chốt**, tránh lấy tên sản phẩm của phiên bản này và giá của phiên bản khác trong một thao tác chưa được kiểm soát.
2. **Ghi nguyên vẹn các bản chụp cùng đơn hàng**, tránh tạo đơn thành công nhưng thiếu địa chỉ hoặc thiếu dòng hàng.

Không nên gọi dịch vụ thanh toán bên ngoài bên trong một giao dịch DBMS đang giữ khóa trong thời gian dài nếu có thể thiết kế khác. Giao dịch nội bộ bảo vệ các hàng trên cùng DBMS; thanh toán, vận chuyển hoặc dịch vụ khác cần cơ chế điều phối, sự kiện và retry riêng.

### 6.2. Ví dụ chuỗi thao tác PostgreSQL

Giả sử quy tắc nghiệp vụ là **giá được chốt theo báo giá còn hiệu lực**. Ứng dụng lưu định danh hoặc phiên bản báo giá và so sánh lại khi khách xác nhận.

Một chuỗi thao tác có thể là:

```sql
-- PostgreSQL: mẫu minh họa, không phải script tự chạy độc lập.
BEGIN;

-- Xác minh nguồn địa chỉ thuộc đúng khách và đọc bản sẽ chụp.
SELECT address_id, recipient_name, recipient_phone,
       street_line, city, country_code, postal_code
FROM customer_addresses
WHERE address_id = :address_id
  AND customer_id = :customer_id
FOR SHARE;

-- Đọc sản phẩm và phiên bản giá để so với báo giá được chấp nhận.
SELECT product_id, current_sku, current_name,
       current_unit_price, currency_code, price_version
FROM products
WHERE product_id = :product_id
  AND is_active = TRUE
FOR SHARE;

-- Ứng dụng kiểm tra đã tìm được đúng bản ghi,
-- phiên bản giá và tiền tệ có khớp báo giá không.
-- Nếu không đạt -> ROLLBACK, yêu cầu khách xác nhận lại.

-- Sau khi đã xác thực nguồn dữ liệu và tính các khoản tiền:
INSERT INTO orders (
    customer_id, request_key, customer_name_at_order,
    currency_code, shipping_fee_at_order, amount_due,
    status
) VALUES (
    :customer_id, :request_key, :confirmed_customer_name,
    :currency_code, :shipping_fee, :confirmed_amount_due,
    'PENDING_PAYMENT'
)
RETURNING order_id;

-- Ứng dụng lấy :new_order_id từ RETURNING.
-- Chèn order_shipping_snapshots từ dữ liệu địa chỉ vừa xác nhận.
-- Chèn từng order_items từ giá/mã/tên đã chốt,
-- gồm giảm giá, thuế và số lượng đã kiểm tra.
-- Xác nhận số dòng và tổng tiền trước khi commit.

COMMIT;
```

Đây là **mẫu điều phối**: hai câu chèn snapshot và dòng hàng được mô tả bằng chú thích vì số dòng thay đổi theo giỏ hàng và phải lấy `order_id` trả về từ lệnh trước. Với sản phẩm nhiều dòng, ứng dụng cần thực hiện kiểm tra và khóa/đồng bộ nguồn cho **tất cả** sản phẩm liên quan; nhất quán không được bảo đảm chỉ bằng hai câu `SELECT` minh họa.

Trong PostgreSQL, `FOR SHARE` trên hàng sản phẩm/địa chỉ có thể bảo vệ hàng đó khỏi một số cập nhật cạnh tranh trong thời gian giao dịch; nhưng **không phải mọi kiểu thay đổi giá đều cập nhật chính hàng đó**, ví dụ chính sách ưu đãi nằm ở bảng khác hoặc một dịch vụ báo giá bên ngoài. Khi đó phải kiểm soát **toàn bộ nguồn tham gia tính giá**, hoặc dùng **báo giá có phiên bản và thời hạn** đã được chấp nhận.

### 6.3. Giá hiển thị và giá được chốt phải có hợp đồng rõ ràng

Một lỗi phổ biến:

```text
12:00  Khách xem sản phẩm: 3.000.000
12:03  Bộ phận kinh doanh đổi giá: 3.500.000
12:05  Khách bấm Đặt hàng: client vẫn hiển thị 3.000.000
12:05  Server âm thầm lấy 3.500.000 và tạo đơn
```

Hệ thống cần một quy tắc đã được xác nhận:

- **Giá theo lúc xác nhận:** server kiểm tra phiên bản giá; nếu thay đổi thì báo khách xác nhận lại giá mới.
- **Giữ giá báo trước có thời hạn:** hệ thống cấp một báo giá được ký/định danh đáng tin cậy, có hiệu lực và phạm vi rõ, rồi chốt đúng giá báo nếu còn hợp lệ.
- **Giá phụ thuộc hợp đồng:** đối chiếu hợp đồng, phân khúc khách, ưu đãi, thuế và thời điểm hiệu lực.

Snapshot lưu **giá đã được chấp nhận theo chính sách**, không đơn giản là giá được client gửi lên. Client có thể gửi dữ liệu đã cũ hoặc bị sửa; server phải xác thực nguồn và tính toán theo quy tắc có thẩm quyền.

### 6.4. Chống tạo bản chụp trùng khi retry

`UNIQUE (customer_id, request_key)` trong `orders` ngăn hai hàng có cùng khóa yêu cầu cho một khách. Nhưng hệ thống phải xử lý đúng các trường hợp:

- **Lần đầu `COMMIT` thành công, phản hồi bị mất:** retry phải tìm lại đơn và snapshot đã lưu; không tạo đơn mới.
- **Lần đầu thất bại và rollback:** có thể thử lại theo chính sách, sau khi kiểm tra báo giá còn hiệu lực hay không.
- **Hai yêu cầu gửi đồng thời cùng request key:** ràng buộc duy nhất giúp chỉ một đơn được ghi dưới khóa đó; ứng dụng phải bắt và xử lý lỗi cạnh tranh, không ghi hai lần phí và hàng.
- **Request key cũ dùng cho giỏ hàng khác:** cần lưu hoặc so sánh dấu vân tay nội dung nghiệp vụ để từ chối tái sử dụng sai mục đích.

**Idempotency** và **snapshot** bổ trợ nhau: một lần chốt nghiệp vụ phải tương ứng **một tập giá trị lịch sử nhất quán**, dù cùng yêu cầu được gửi lại nhiều lần.

### 6.5. Ràng buộc SQL nào bảo vệ được và chưa bảo vệ được điều gì?

| Quy tắc | Cơ chế có thể dùng | Giới hạn |
|---|---|---|
| Đơn và dòng có khóa hợp lệ | PK/FK | Không xác minh ý nghĩa giá đã được khách chấp nhận. |
| Số lượng dương, giá không âm | `CHECK`, `NOT NULL` | Không biết chương trình áp đúng chính sách giảm giá/thuế chưa. |
| Cùng khách không tạo hai đơn với cùng request key | `UNIQUE (customer_id, request_key)` | Không tự đảm bảo retry trả cùng nội dung hoặc tránh ngoại tác bên ngoài. |
| Đơn có snapshot địa chỉ và ít nhất một dòng | Quy trình ghi cùng transaction, bước xác nhận trạng thái hoặc cơ chế nâng cao | FK từ con tới cha không tự yêu cầu mọi cha phải có con. |
| Tổng tiền đơn khớp các dòng | Tính/kiểm tra cùng transaction, quy tắc dẫn xuất và đối soát | `CHECK` thông thường không so sánh tổng nhiều hàng ở bảng khác. |
| Snapshot là dữ liệu đúng tại mốc đã chốt | Phiên bản báo giá, xác thực nguồn, transaction và audit | DDL đơn thuần không biết mốc nghiệp vụ nào được hai bên chấp nhận. |

## 7. Bản chụp giá: đừng quên tiền tệ, giảm giá, thuế và làm tròn

### 7.1. Đơn giá không phải lúc nào cũng là toàn bộ giá trị giao dịch

Một dòng hàng có thể có:

- **Số lượng** `quantity`.
- **Đơn giá trước/ sau thuế**, tùy quy ước hợp đồng.
- **Giảm giá trên dòng**, khuyến mại trên đơn hoặc mã ưu đãi.
- **Thuế suất, mã thuế và số tiền thuế** đã áp dụng tại thời điểm giao dịch.
- **Phí vận chuyển, bảo hiểm, phụ phí** theo cấp đơn hoặc cấp lô giao.
- **Đơn vị tiền tệ, tỷ giá và quy tắc làm tròn** nếu có chuyển đổi.

Nếu chỉ chụp `unit_price_at_order`, rất có thể chưa đủ để giải thích vì sao đơn phải trả một số tiền cụ thể. Nhưng **không nên chép toàn bộ bảng chính sách giá** vào mỗi đơn mà không có nhu cầu: phải xác định những yếu tố nào cần bảo toàn để tái hiện tính tiền, chứng từ và đối soát.

### 7.2. Dùng số chính xác, không dùng số thực dấu chấm động cho tiền

Một ví dụ:

```sql
-- PostgreSQL: khoản tiền lưu dạng số thập phân chính xác.
unit_price_at_order NUMERIC(18, 2) NOT NULL
```

`NUMERIC/DECIMAL` thường phù hợp hơn `FLOAT/DOUBLE PRECISION` cho số tiền kế toán vì tránh nhiều sai lệch biểu diễn nhị phân và cho phép kiểm soát số chữ số thập phân.

Tuy nhiên, không phải mọi đồng tiền, sản phẩm tài chính hoặc phép tính tỷ giá đều dùng **2 chữ số thập phân**. Đơn vị làm tròn và cách lưu phải theo miền dữ liệu; ví dụ một số đơn vị tiền phổ biến có quy ước không dùng phần lẻ trong giao dịch thường ngày. **Khai báo `NUMERIC(18,2)` trong ví dụ không có nghĩa mọi hệ thống tiền tệ phải dùng cùng scale**.

### 7.3. Tổng tiền cần được tính từ đúng bộ giá trị đã chốt

Với thiết kế ở phần 5, tổng dòng hàng có thể tính như sau:

```sql
-- Tổng dòng hàng theo giá, giảm giá, thuế đã chốt.
SELECT oi.order_id,
       SUM(
           oi.quantity * oi.unit_price_at_order
           - oi.discount_amount_at_order
           + oi.tax_amount_at_order
       ) AS lines_total
FROM order_items AS oi
WHERE oi.order_id = :order_id
GROUP BY oi.order_id;
```

Ở đây, `discount_amount_at_order` là **tổng giảm giá của cả dòng**, không phải giảm giá cho từng đơn vị; `tax_amount_at_order` cũng là **số tiền thuế của cả dòng**, theo chính sách tính toán được chốt. Nếu các trường này mang ý nghĩa khác, công thức phải đổi.

Số tiền cuối cùng của đơn theo mô hình minh họa:

\[
\text{amount\_due} =
\sum_{\text{các dòng}}
\left(
\text{quantity}\times\text{unit\_price}
-\text{discount\_amount}
+\text{tax\_amount}
\right)
+\text{shipping\_fee}
\]

Nếu lưu cả `amount_due` và các thành phần cấu thành, đây là **dư thừa có chủ đích**. Nó đi kèm trách nhiệm: mọi đường tạo/sửa trước lúc chốt phải cập nhật nhất quán; sau chốt cần chính sách chỉnh sửa hoặc phát hành chứng từ điều chỉnh chứ không tùy tiện thay đổi số gốc.

### 7.4. Tỷ giá cũng là thông tin có thời điểm

Nếu đơn hiển thị bằng USD nhưng thu tiền bằng VND, có thể cần chụp **tỷ giá áp dụng, đơn vị cặp tiền, nguồn tỷ giá và thời điểm hiệu lực**. Tỷ giá hôm nay không thể thay thế tỷ giá từng dùng để tính số tiền đã thanh toán.

Ví dụ, chỉ lưu `amount = 100` mà không lưu `currency_code` sẽ tạo dữ liệu khó giải thích: `100 VND` và `100 USD` khác nhau rất xa. Với đơn đa tiền tệ, nên xác định rõ **tiền gốc, tiền thanh toán và tiền báo cáo** và những dữ liệu chuyển đổi cần tái hiện.

Không phải mọi nghiệp vụ cần lưu tỷ giá; nếu toàn bộ quy trình chỉ dùng VND và không có chuyển đổi, thêm các cột tỷ giá trống có thể không mang giá trị.

## 8. Bản chụp địa chỉ: giao hàng đã xác nhận khác địa chỉ mặc định

### 8.1. Không chỉ copy một khóa ngoại

Một cách lưu yếu:

```text
orders(order_id, customer_id, delivery_address_id)
customer_addresses(address_id, street_line, city, ...)
```

Cách này biết **khách đã chọn bản ghi địa chỉ nào**, nhưng nếu người dùng sửa chính bản ghi đó, hiển thị lịch sử sẽ thay theo.

Thiết kế snapshot:

```text
orders(order_id, customer_id, ...)
order_shipping_snapshots(
    order_id,
    source_address_id,
    recipient_name,
    recipient_phone,
    street_line,
    city,
    country_code,
    postal_code
)
```

`source_address_id` (nếu giữ) dùng để tra cứu nguồn; các trường địa chỉ trong snapshot dùng để **in nhãn và xem lịch sử**. **Không dùng JOIN tới sổ địa chỉ rồi ghi đè các giá trị snapshot lên màn hình chứng từ.**

### 8.2. Những trường nào của địa chỉ cần chụp?

Địa chỉ giao hàng có thể bao gồm:

| Nhóm | Thông tin ví dụ | Vì sao cần đánh giá |
|---|---|---|
| Người nhận | Tên, số điện thoại được cung cấp cho việc giao hàng. | Có thể khác tên chủ tài khoản. |
| Địa điểm | Số nhà, đường, phường/xã, thành phố/tỉnh, quốc gia, mã bưu chính. | Cần tái hiện địa điểm được xác nhận, kể cả khi địa chỉ mặc định đổi. |
| Hướng dẫn | Tòa nhà, tầng, mã cổng, ghi chú cho người giao. | Có thể cần cho vận chuyển nhưng mang rủi ro dữ liệu nhạy cảm. |
| Phân vùng vận chuyển | Vùng tính phí, mã dịch vụ giao nhận, cách giao. | Quy tắc phí tại ngày đặt có thể thay đổi. |
| Chứng từ | Tên/địa chỉ xuất hóa đơn hoặc tên pháp nhân. | Có thể khác địa chỉ nhận hàng và có thời điểm chốt khác. |

**Địa chỉ giao hàng không đồng nghĩa địa chỉ xuất hóa đơn.** Nếu có chứng từ thuế hoặc khách doanh nghiệp, thông tin pháp nhân, mã số thuế và địa chỉ xuất hóa đơn có thể thuộc một snapshot chứng từ riêng. Không nên lấy địa chỉ giao để điền hóa đơn chỉ vì hai nơi đôi khi giống nhau.

Địa chỉ quốc tế cũng có cấu trúc khác nhau; không mặc định quốc gia nào cũng dùng mô hình “số nhà – phường – quận – thành phố” giống nhau. Nếu cần in nhãn chính xác, có thể lưu cả **các thành phần chuẩn hóa** lẫn **chuỗi định dạng được chấp nhận**, nhưng phải định nghĩa rõ giá trị nào là nguồn tin cậy.

### 8.3. Nếu khách đổi địa chỉ khi đơn chưa giao thì sao?

Có hai việc khác nhau:

1. **Sửa địa chỉ mặc định trong hồ sơ:** chỉ làm thay đổi lựa chọn cho đơn tương lai, **không tự thay snapshot đơn đã chốt**.
2. **Yêu cầu đổi địa chỉ giao cho đơn cụ thể:** là một **nghiệp vụ mới**, cần xác minh đơn còn cho phép đổi hay không, tính lại phí nếu cần và ghi rõ ai đã đổi, lúc nào, từ đâu sang đâu.

Một mô hình mở rộng có thể có:

```text
order_shipping_snapshots(order_id, ...dia_chi_luc_dat...)
shipments(shipment_id, order_id, carrier, status, ...)
shipment_address_versions(
    shipment_id,
    version_no,
    recipient_name,
    street_line,
    city,
    effective_at,
    changed_reason,
    ...
)
```

Mẫu này phân biệt **địa chỉ trên đơn lúc đặt** với **địa chỉ thực sự được chỉ định cho lần giao mới nhất**. Một điều chỉnh hợp lệ không nhất thiết có nghĩa phải xóa lịch sử địa chỉ gốc.

## 9. Giữ liên kết đến thực thể gốc nhưng không dựa vào dữ liệu hiện tại để giải thích quá khứ

### 9.1. Hai loại câu hỏi cần hai cách truy vấn

**Hỏi “Đơn đã mua gì với giá nào?”**

```sql
SELECT o.order_id,
       oi.line_no,
       oi.sku_at_order,
       oi.product_name_at_order,
       oi.quantity,
       oi.unit_price_at_order,
       oi.discount_amount_at_order,
       oi.tax_amount_at_order
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = :order_id
ORDER BY oi.line_no;
```

Câu này lấy **giá trị tại thời điểm đặt**; nó không cần JOIN `products` để tìm tên hoặc giá cũ.

**Hỏi “Đơn này tương ứng sản phẩm nào trong danh mục hôm nay?”**

```sql
SELECT oi.order_id,
       oi.line_no,
       oi.sku_at_order,
       oi.product_name_at_order,
       p.current_sku,
       p.current_name,
       oi.unit_price_at_order,
       p.current_unit_price
FROM order_items AS oi
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = :order_id
ORDER BY oi.line_no;
```

Câu thứ hai chủ đích so sánh **quá khứ và hiện tại**. Không được lấy `p.current_unit_price` làm số tiền đơn cũ nếu mục đích là tái hiện giao dịch.

### 9.2. Đổi tên, đổi SKU hoặc ngừng bán sản phẩm

Nếu sản phẩm được đổi tên hoặc SKU, `product_id` ổn định vẫn giúp kết nối. Các trường `sku_at_order` và `product_name_at_order` lưu thông tin tại mốc chốt.

Nếu sản phẩm ngừng kinh doanh, việc đặt `is_active = FALSE` ở bảng `products` thường dễ bảo toàn lịch sử hơn xóa vật lý bản ghi và làm mất quan hệ. Việc xóa hàng gốc phải tính tới FK, yêu cầu lưu giữ hồ sơ và chính sách dữ liệu áp dụng.

### 9.3. Bản chụp không làm mất nhu cầu dữ liệu gốc được chuẩn hóa

Snapshot ở `order_items` **không thay thế** `products`; nó chỉ phục vụ một câu hỏi khác. Nếu sao chép toàn bộ mô tả, hình ảnh, giá nhập, số lượng tồn, thương hiệu, phân loại và cài đặt vận chuyển vào mọi dòng đơn, dung lượng và nguy cơ rò rỉ sẽ tăng mà có thể không có nhu cầu lịch sử tương ứng.

Hãy chọn **tối thiểu những trường thực sự cần tái hiện, giải thích hoặc đối soát nghiệp vụ**.

## 10. Snapshot, lịch sử phiên bản và event sourcing khác nhau thế nào?

### 10.1. Snapshot tại sự kiện

`order_items.unit_price_at_order` được ghi khi đơn được chốt. Nó trả lời câu hỏi **“đơn này đã chốt giá nào?”** mà không cần tái dựng toàn bộ lịch sử thay đổi sản phẩm.

Ưu điểm: truy vấn lịch sử trực tiếp, độ phụ thuộc thấp vào hệ thống giá hiện tại. Đánh đổi: thêm dung lượng và trách nhiệm kiểm tra/chốt giá đúng lúc.

### 10.2. Bảng phiên bản theo thời gian

Nếu cần trả lời **“giá niêm yết của sản phẩm P501 tại ngày 10/11/2026 là bao nhiêu?”** cho *mọi thời điểm*, có thể cần bảng:

```text
product_price_history(
    product_id,
    price_version,
    valid_from,
    valid_to,
    amount,
    currency_code,
    ...
)
```

Đây là **lịch sử trạng thái**. Phải quy định rõ khoảng hiệu lực, cách tránh chồng lấn, múi giờ, trường hợp sửa dữ liệu nhập sai và phân biệt thời điểm có hiệu lực với thời điểm ghi vào DBMS. Nếu yêu cầu cả hai trục thời gian, mô hình có thể tiến tới **bitemporal**.

Chỉ dùng bảng giá lịch sử cũng chưa chắc tái hiện đúng **giá đã thỏa thuận trên đơn**, vì khách có thể nhận giá riêng, ưu đãi, hợp đồng hoặc báo giá trước đó. Do vậy snapshot giá trên dòng đơn vẫn có ý nghĩa độc lập.

### 10.3. Event sourcing và nhật ký thay đổi

**Event sourcing** lưu chuỗi sự kiện như `PriceChanged`, `OrderPlaced`, `AddressCorrectionRequested` để tái dựng trạng thái theo thời gian. Nó khác việc đơn giản lưu một bản chụp trên dòng đơn.

**Audit log** ghi ai sửa gì, lúc nào và có thể dùng để truy vết, nhưng không phải lúc nào cũng là nguồn có thẩm quyền để tính tiền hoặc tái lập dữ liệu. Nếu chỉ có audit log nhưng luồng ghi sự kiện có thể thiếu hoặc không cùng giao dịch, việc tái dựng bản chụp có thể sai.

Một hệ thống có thể dùng **cả snapshot giao dịch, lịch sử phiên bản và audit** vì chúng giải quyết những câu hỏi khác nhau. Không nên mặc định phải triển khai đủ ba kỹ thuật cho mọi ứng dụng nhỏ.

## 11. Xử lý sửa sai, hủy và hoàn tiền mà không viết lại quá khứ

### 11.1. “Bất biến” là nguyên tắc nghiệp vụ, không phải không bao giờ được sửa một byte

Sau khi đơn đã chốt, thay đổi `unit_price_at_order` vì giá hiện hành thay đổi thường **không hợp lệ**. Tuy nhiên, có những trường hợp nhập sai dữ liệu ban đầu hoặc cần lập chứng từ điều chỉnh.

Khi đó phải phân biệt:

- **Sửa lỗi kỹ thuật trước khi đơn được xác nhận:** có thể cập nhật trong giao dịch tạo đơn nếu nghiệp vụ cho phép.
- **Đính chính thông tin sau khi đơn có hiệu lực:** cần lưu lý do, người thực hiện, thời điểm và trước/sau; có thể tạo bản điều chỉnh thay vì ghi đè bản gốc.
- **Hoàn tiền/đổi trả:** là nghiệp vụ mới, không phải đổi ngược đơn giá gốc để làm như giao dịch ban đầu chưa từng xảy ra.

Ví dụ, nếu đơn đã thu 2.930.000 VND và hoàn 500.000 VND, báo cáo có thể cần:

```text
Giá trị đơn ban đầu:        2.930.000 VND
Tổng hoàn tiền hợp lệ:       500.000 VND
Giá trị còn lại sau hoàn:  2.430.000 VND
```

Không nhất thiết sửa `orders.amount_due` từ 2.930.000 xuống 2.430.000 để thể hiện hoàn tiền. Cách lưu phù hợp thường là **bản ghi refund/adjustment riêng**, liên kết về đơn, kèm trạng thái và thời điểm.

### 11.2. Sửa dữ liệu phải giữ được bằng chứng

Nếu phải điều chỉnh một trường snapshot:

1. Xác minh người yêu cầu và quyền sửa.
2. Xác định giá trị gốc, giá trị mới, nguyên nhân, thời điểm có hiệu lực.
3. Kiểm tra chứng từ/hoạt động bên ngoài đã phụ thuộc vào giá trị cũ chưa.
4. Ghi thay đổi cùng audit, hoặc thêm **phiên bản/chứng từ điều chỉnh** theo quy trình.
5. Đối soát lại đơn, thanh toán, vận chuyển và báo cáo liên quan.

**Không khuyên dùng trigger cấm mọi `UPDATE` lên bảng snapshot mà chưa có chính sách sửa sai**. Cấm tuyệt đối có thể bảo vệ khỏi ghi nhầm nhưng khiến xử lý đính chính hợp lệ khó khăn. Có thể phân quyền theo trạng thái, lưu phiên bản và cho phép thao tác riêng qua một quy trình kiểm soát.

## 12. Quyền riêng tư và chi phí lưu trữ của bản chụp

Snapshot địa chỉ và người nhận có thể chứa **thông tin cá nhân**: họ tên, số điện thoại, địa chỉ nhà, hướng dẫn giao hàng. Vì vậy phi chuẩn hóa không chỉ là câu chuyện hiệu năng.

### 12.1. Tối thiểu hóa những gì được sao chép

Hãy hỏi:

- Có thực sự cần lưu **số điện thoại người nhận** sau khi hoàn thành giao hàng không?
- Có cần sao chép ghi chú về mã cửa/căn hộ vào đơn lịch sử?
- Dữ liệu có được sử dụng trong chứng từ, bảo hành, hỗ trợ hoặc giải quyết tranh chấp không?
- Có thể lưu một mã tham chiếu nội bộ hoặc phần dữ liệu được che bớt thay vì toàn bộ trường nhạy cảm không?

Giữ dữ liệu lâu hơn hoặc nhân thành nhiều bản sao làm tăng phạm vi truy cập và trách nhiệm bảo vệ. Cần lựa chọn theo mục đích, chính sách lưu giữ và quy định pháp luật thực sự áp dụng; không thể dùng một khoảng thời gian cố định cho mọi quốc gia và mọi loại chứng từ.

### 12.2. Bảo vệ cả snapshot lẫn nguồn

Các biện pháp thường cần xem xét:

- Phân quyền truy cập theo vai trò; người chăm sóc khách hàng có thể chỉ cần một phần địa chỉ hoặc số điện thoại.
- Mã hóa khi truyền và khi lưu theo kiến trúc an toàn được chọn.
- Tránh ghi toàn bộ địa chỉ, số điện thoại và nội dung snapshot vào log truy vấn hoặc sự kiện phát tán rộng.
- Chính sách che dữ liệu ở môi trường test và khi xuất báo cáo.
- Quy trình xử lý yêu cầu chỉnh sửa/xóa dữ liệu cá nhân, bao gồm các trường hợp bị ràng buộc bởi nghĩa vụ lưu giữ chứng từ.
- Kiểm tra bản sao lưu, kho dữ liệu và hệ thống tích hợp đang lưu bao nhiêu bản sao.

**Không nên đồng nhất “phải giữ đúng lịch sử nghiệp vụ” với “phải giữ mọi dữ liệu cá nhân vô thời hạn”.** Có thể cần bảo toàn số tiền, mã chứng từ và mốc giao dịch nhưng hạn chế/ẩn danh những phần dữ liệu không còn mục đích lưu giữ hợp lệ.

## 13. Đánh đổi hiệu năng và vận hành

### 13.1. Lợi ích đọc có thể đến kèm chi phí ghi

Một dòng `order_items` có thêm `sku_at_order` và `product_name_at_order` thường:

- Giúp màn hình đơn cũ hiển thị **đúng thông tin lịch sử** mà không phải đọc lịch sử tên sản phẩm.
- Đọc nhanh hơn trong một số trường hợp vì không cần JOIN chỉ để lấy tên đã chốt.
- Tăng kích thước hàng, dung lượng bảng, backup, log và lưu lượng sao chép.
- Yêu cầu ứng dụng lấy đúng tên/giá và ghi đủ trường ở thời điểm chốt.

**Không được kết luận phi chuẩn hóa luôn nhanh hơn.** Nếu truy vấn chủ yếu lọc theo ID sản phẩm hiện tại, thêm bản chụp tên có thể không mang lại lợi ích tốc độ nào đáng kể. Động cơ chính trong bài là **độ đúng của dữ liệu lịch sử**.

### 13.2. Chỉ mục cần dựa trên truy vấn thật

Một ứng dụng có thể cần:

```sql
-- PostgreSQL: ví dụ chỉ mục xem đơn gần đây của khách.
CREATE INDEX idx_orders_customer_placed
ON orders (customer_id, placed_at DESC, order_id DESC);
```

Chỉ mục này phục vụ lọc theo khách và sắp xếp thời điểm đặt, **không phải vì bảng có snapshot**. Đừng tạo chỉ mục cho mọi cột `*_at_order` chỉ vì chúng vừa được thêm. Mỗi chỉ mục khiến ghi/backup/replication tốn thêm tài nguyên.

Nếu báo cáo lọc theo SKU tại thời điểm giao dịch, có thể xem xét chỉ mục trên `order_items.sku_at_order`; nhưng đó là nhu cầu khác với tìm theo `order_items.product_id`. Trước khi quyết định cần đo `EXPLAIN`, tần suất truy vấn và độ lớn dữ liệu.

### 13.3. Truy vấn đối soát snapshot đúng mục đích

Một câu hỏi hữu ích là **“bao nhiêu đơn có giá chốt khác giá hiện tại?”**:

```sql
SELECT oi.order_id, oi.line_no,
       oi.unit_price_at_order,
       p.current_unit_price
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.unit_price_at_order <> p.current_unit_price;
```

**Kết quả khác nhau không phải lỗi.** Đây là hiện tượng có thể hoàn toàn đúng vì giá thay đổi hoặc có ưu đãi. Đừng chạy lệnh cập nhật đồng bộ `unit_price_at_order = current_unit_price` để “sửa lệch”.

Ngược lại, một truy vấn đối soát **tổng đơn với dữ liệu đã chốt** có thể phát hiện lỗi thật:

```sql
-- PostgreSQL: mô hình của bài có snapshot tiền trong các bảng.
SELECT o.order_id,
       o.amount_due,
       COALESCE(
           SUM(
               oi.quantity * oi.unit_price_at_order
               - oi.discount_amount_at_order
               + oi.tax_amount_at_order
           ),
           0
       ) + o.shipping_fee_at_order AS recomputed_amount
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.amount_due, o.shipping_fee_at_order
HAVING o.amount_due <>
       COALESCE(
           SUM(
               oi.quantity * oi.unit_price_at_order
               - oi.discount_amount_at_order
               + oi.tax_amount_at_order
           ),
           0
       ) + o.shipping_fee_at_order;
```

Trên mô hình ví dụ, câu truy vấn giúp chỉ ra đơn có `amount_due` khác công thức đã thống nhất, **không dùng giá danh mục hiện tại**. Trong hệ thật, công thức có thể cần thêm phí, khoản giảm giá cấp đơn, làm tròn, khoản thuế riêng và điều chỉnh; phải cập nhật truy vấn theo **hợp đồng nghiệp vụ**, không chỉ theo tên cột.

## 14. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tiếp cận đúng |
|---|---|---|
| Chỉ lưu `product_id` rồi tính đơn cũ từ `current_price`. | Giá lịch sử thay đổi theo danh mục. | Lưu `unit_price_at_order`, các khoản điều chỉnh cần thiết và mốc chốt. |
| Chỉ lưu `address_id`, sửa địa chỉ nguồn thì đơn cũ đổi theo. | Không còn tái hiện địa chỉ giao đã xác nhận. | Lưu bản chụp địa chỉ trên đơn/shipment phù hợp. |
| Copy giá từ client mà không kiểm tra. | Có thể chốt giá sai, giá hết hạn hoặc dữ liệu bị sửa. | Server xác thực báo giá, thời hạn, phiên bản, tiền tệ và quyền. |
| Tạo đơn trước, ghi snapshot sau bằng giao dịch riêng. | Đơn có thể tồn tại thiếu giá hoặc địa chỉ. | Ghi cùng giao dịch hoặc dùng trạng thái có kiểm soát cho luồng nhiều bước. |
| Giữ tất cả dữ liệu hiện tại trong mọi bản chụp. | Dung lượng, rủi ro quyền riêng tư và chi phí vận hành tăng. | Chỉ giữ những thuộc tính có mục đích lịch sử rõ. |
| Cập nhật snapshot cũ mỗi khi sửa danh mục. | Xóa đi sự thật lịch sử. | Phân biệt nguồn hiện tại với bản chụp giao dịch. |
| Coi mọi chênh lệch giá snapshot/giá hiện tại là lỗi dữ liệu. | Có thể sửa sai hàng loạt những đơn hợp lệ. | Đối soát theo giá và chính sách đã chốt, không theo giá hôm nay. |
| Lưu `FLOAT` cho số tiền và dùng một tỷ giá luôn thay đổi. | Sai lệch làm tròn, không tái hiện số tiền đã tính. | Dùng biểu diễn tiền phù hợp; chụp tỷ giá/thành phần giá cần thiết. |
| Ghi đè dữ liệu gốc khi có hoàn tiền. | Mất khả năng đối soát giao dịch ban đầu. | Lưu refund/adjustment và audit phù hợp. |
| Gọi snapshot là lịch sử đầy đủ của sản phẩm. | Không tra cứu được giá ở thời điểm bất kỳ ngoài các đơn đã phát sinh. | Bổ sung bảng lịch sử phiên bản nếu nghiệp vụ thật sự cần. |
| Dùng `ON UPDATE CASCADE` rồi nghĩ địa chỉ/tên sẽ được chụp. | Chỉ liên quan cập nhật khóa FK, không bảo toàn giá trị cột khác. | Snapshot phải được ghi theo mốc nghiệp vụ xác định. |
| Cho rằng snapshot tự giải quyết mọi tranh chấp đồng thời. | Ghi giá và địa chỉ từ các phiên bản không tương ứng. | Dùng giao dịch, kiểm tra phiên bản và nguồn dữ liệu có thẩm quyền. |

## 15. Quy trình thiết kế một snapshot nghiệp vụ

Khi phát hiện cần lưu một giá trị lịch sử, hãy thực hiện các bước:

1. **Chọn sự kiện làm mốc:** đặt hàng thành công, xuất hóa đơn, giao hàng, ký hợp đồng hay xác nhận thanh toán?
2. **Viết câu hỏi cần trả lời về sau:** “Giá khách đã đồng ý là gì?”, “Gửi đến địa chỉ nào?”, “Tổng tiền trên chứng từ gốc là bao nhiêu?”.
3. **Liệt kê trường cần giữ:** chọn ít nhất các dữ liệu đủ tái hiện sự kiện; cân nhắc tiền tệ, mã, tên, thuế, giảm giá và địa chỉ.
4. **Ghi rõ nguồn có thẩm quyền:** bảng danh mục, hồ sơ khách, báo giá được chấp nhận hay dịch vụ giá? Cần kiểm tra phiên bản nào?
5. **Xác định ranh giới ghi:** những bảng nào phải cùng thành công, xử lý rollback và retry ra sao?
6. **Định nghĩa tính bất biến và sửa sai:** khi nào cấm sửa; lúc nào cho phép điều chỉnh có audit; giữ chứng từ gốc như thế nào?
7. **Bảo vệ dữ liệu:** phân quyền, hạn lưu, thông tin nhạy cảm, dữ liệu đưa vào log/warehouse.
8. **Lập kiểm thử và đối soát:** giá/địa chỉ nguồn thay đổi, lỗi giữa giao dịch, request gửi lặp, hoàn tiền, thay đổi chính sách.

### Ma trận quyết định mẫu

| Thuộc tính | Có thay đổi ở nguồn? | Có cần tái hiện lịch sử? | Nơi lưu đề xuất |
|---|---|---|---|
| Tên sản phẩm dùng trên hóa đơn | Có | Có | `order_items.product_name_at_order` hoặc snapshot chứng từ. |
| Giá bán hiện tại của sản phẩm | Có | Không cho câu hỏi “giá bây giờ” | `products.current_unit_price`. |
| Đơn giá khách đã chấp nhận | Có | Có | `order_items.unit_price_at_order`. |
| Tồn kho hiện tại | Có liên tục | Không phải thành phần đơn giá lịch sử | `inventory` hoặc mô hình tồn kho phù hợp. |
| Địa chỉ mặc định của khách | Có | Không cho lần đặt mới | `customer_addresses`. |
| Địa chỉ giao cụ thể của đơn | Có thể khác theo đơn | Có | `order_shipping_snapshots` hoặc snapshot shipment. |
| Tỷ giá đã dùng quy đổi tiền | Có | Có nếu nghiệp vụ quy đổi | Snapshot tỷ giá và số tiền quy đổi theo giao dịch. |
| Số điện thoại bất kỳ trong hồ sơ khách | Có | Chỉ khi có mục đích lịch sử hợp lệ | Không sao chép mặc định nếu không cần. |
| Mã/phiên bản hợp đồng tại thời điểm giao dịch | Có thể đổi theo đợt | Có nếu liên quan điều khoản đã chốt | Tham chiếu phiên bản hợp đồng ổn định và/hoặc snapshot điều khoản cần thiết. |

## 16. Bài tập tình huống

**Tình huống 1 — Đổi giá sau khi đặt hàng.** Khách mua 2 sản phẩm với đơn giá 150.000 VND, sau đó giá hiện tại tăng lên 170.000 VND. Màn hình đơn cũ nên lấy giá ở đâu?

**Gợi ý:** từ `order_items.unit_price_at_order` và các thành phần giá đã chốt, không lấy lại `products.current_unit_price`. Giá danh mục chỉ dùng để hiển thị/so sánh thông tin hiện tại.

**Tình huống 2 — Sửa địa chỉ mặc định.** Khách đã đặt giao tới địa chỉ A, sau đó đổi địa chỉ mặc định thành B. Có được tự cập nhật địa chỉ của đơn cũ thành B không?

**Gợi ý:** không. Đó là hai nhu cầu khác nhau. Nếu cần đổi điểm giao cho đơn cụ thể, phải đi qua quy trình đổi địa chỉ của đơn/vận chuyển, giữ bằng chứng thời điểm và các điều chỉnh phí nếu có.

**Tình huống 3 — Giá biến động khi checkout.** Khách xem giá 3.000.000 VND nhưng trước lúc nhấn xác nhận, quản trị viên đã đổi thành 3.500.000 VND. Server nên chụp giá nào?

**Gợi ý:** phụ thuộc **chính sách chốt giá**. Nếu giá theo lúc xác nhận, cần báo thay đổi và yêu cầu khách đồng ý. Nếu có báo giá còn hạn, phải xác minh quyền áp giá cũ. Không tự tin giá client và cũng không âm thầm đổi số tiền khách đã duyệt.

**Tình huống 4 — Chỉ lưu khóa địa chỉ.** Bảng `orders` có `delivery_address_id` tham chiếu tới sổ địa chỉ, không có các trường snapshot. Sau khi người dùng sửa địa chỉ đó, lịch sử giao hàng hiển thị sai. Cần sửa mô hình ở đâu?

**Gợi ý:** thêm snapshot địa chỉ có ý nghĩa ở cấp đơn hoặc cấp lần giao; `delivery_address_id` chỉ là liên kết nguồn. Cần lựa chọn trường lịch sử và thời điểm chốt.

**Tình huống 5 — Hai lần bấm đặt hàng.** Hai request có cùng `request_key` và cùng khách. Nếu cả hai đều chụp giá và trừ kho, hệ thống có an toàn không?

**Gợi ý:** chưa. Cần idempotency, `UNIQUE(customer_id, request_key)` và ranh giới giao dịch để chỉ một nghiệp vụ tạo đơn, tránh trừ kho lặp và xử lý retry sau timeout.

**Tình huống 6 — Hoàn tiền.** Đơn gốc có giá trị 2.930.000 VND, sau đó hoàn 500.000 VND. Có nên sửa `amount_due` của đơn gốc thành 2.430.000 để “bằng số tiền còn lại” không?

**Gợi ý:** không nên mặc định. Giữ số tiền của giao dịch ban đầu và ghi một nghiệp vụ refund/adjustment riêng; báo cáo có thể tính giá trị ròng theo quy tắc được định nghĩa.

**Tình huống 7 — Cùng một SKU nhưng đổi tên.** Sản phẩm giữ `product_id` nhưng đổi `current_name`. Khách mở lại đơn được đặt trước lần đổi tên. Nên hiển thị tên nào?

**Gợi ý:** nếu mục đích là xem chứng từ lúc đặt, lấy `product_name_at_order`. Khi cần tra cứu sản phẩm trong danh mục hôm nay, có thể hiển thị `current_name` như một trường riêng, được gắn nhãn rõ ràng.

**Tình huống 8 — Thuế và tiền tệ.** Đơn có `unit_price_at_order` nhưng không lưu đơn vị tiền, ưu đãi, thuế hoặc phí. Có đủ thông tin để tái tạo số tiền đã thu không?

**Gợi ý:** chưa chắc. Phải xác định công thức tính tiền và lưu đúng các thành phần đã áp dụng hoặc tài liệu/phiên bản có hiệu lực; không dùng thuế suất và tỷ giá hôm nay để tính lại giao dịch cũ.

**Tình huống 9 — Muốn xem mọi lần thay đổi giá.** Quản lý yêu cầu biết giá sản phẩm P501 tại mọi ngày trong năm, kể cả những ngày không có đơn hàng. Chỉ lưu snapshot trong `order_items` có đủ không?

**Gợi ý:** không. Snapshot đơn trả lời giá được chốt trong các đơn. Cần bảng lịch sử giá hoặc cơ chế version/event phù hợp để tra cứu giá có hiệu lực ở thời điểm bất kỳ.

**Tình huống 10 — Đơn được tạo nhưng thiếu địa chỉ.** Lệnh chèn `orders` đã commit, sau đó một lệnh ở giao dịch khác chèn `order_shipping_snapshots` bị lỗi. Có thể kết luận đơn đã được chốt hợp lệ không?

**Gợi ý:** không theo mô hình yêu cầu đơn giao hàng có đầy đủ địa chỉ. Ghi đơn, snapshot địa chỉ và các dòng hàng trong cùng giao dịch, hoặc dùng trạng thái chưa hoàn tất và không cho phép xác nhận khi còn thiếu.

**Tình huống 11 — Muốn xóa toàn bộ địa chỉ cũ.** Khách yêu cầu xóa thông tin địa chỉ giao trong những đơn từ nhiều năm trước. Có thể trả lời “snapshot phải bất biến nên không bao giờ xóa” không?

**Gợi ý:** không. Phải xem mục đích lưu giữ, nghĩa vụ chứng từ và quy định bảo vệ dữ liệu áp dụng; có thể cần giới hạn truy cập, xóa hoặc ẩn danh theo chính sách hợp lệ mà vẫn bảo toàn những thông tin giao dịch bắt buộc.

**Tình huống 12 — Dùng JOIN để sửa chênh lệch.** Báo cáo tìm thấy 20.000 dòng `order_items.unit_price_at_order <> products.current_unit_price`. Nhân viên đề nghị chạy `UPDATE` để các giá bằng nhau. Đề nghị đó có hợp lý không?

**Gợi ý:** không. Sự khác nhau có thể là **bằng chứng snapshot đang hoạt động đúng**. Cần đối soát với báo giá/giá tại thời điểm chốt, chứng từ gốc và quy tắc kinh doanh trước khi kết luận lỗi.

## Tổng kết

**Bản chụp giá, địa chỉ và thông tin tại thời điểm phát sinh nghiệp vụ** là một lựa chọn **phi chuẩn hóa có chủ đích** để giữ sự thật lịch sử trước những thay đổi hợp lệ của dữ liệu hiện tại. Khóa ngoại giúp tiếp tục liên kết sản phẩm hoặc khách hàng với đơn; các trường `*_at_order` giúp trả lời điều gì đã được hai bên chốt trong giao dịch cụ thể.

Một snapshot đáng tin cậy phải có **mốc chụp rõ ràng**, **nguồn dữ liệu được xác minh**, **giao dịch ghi nhất quán**, **chính sách sửa sai**, **quy tắc tiền tệ/thuế/địa chỉ có ý nghĩa**, và **kiểm soát quyền riêng tư**. Snapshot không thay thế toàn bộ lịch sử phiên bản, không tự giải quyết tranh chấp đồng thời và không phải lý do để sao chép mọi dữ liệu hiện có.

Khi thiết kế, hãy luôn phân biệt hai câu hỏi: **“Giá trị hiện tại của thực thể là gì?”** và **“Giá trị nào đã có hiệu lực, được chấp nhận hoặc được sử dụng trong nghiệp vụ này?”**. Câu trả lời khác nhau thì thiết kế lưu trữ cũng phải có khả năng biểu diễn chúng khác nhau.

