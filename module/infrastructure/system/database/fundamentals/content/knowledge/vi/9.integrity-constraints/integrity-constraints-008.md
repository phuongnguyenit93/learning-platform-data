# Ràng buộc đơn cột, nhiều cột và quy tắc nghiệp vụ

> **Chương:** Ràng buộc toàn vẹn  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một hệ thống bán hàng có thể chạy được câu lệnh `INSERT` nhưng vẫn lưu dữ liệu vô nghĩa: số lượng hàng là `-3`, đơn hàng đã thanh toán nhưng số tiền thanh toán nhỏ hơn tổng tiền, hoặc đơn thuộc doanh nghiệp A lại tham chiếu khách hàng của doanh nghiệp B. Những lỗi này không chỉ làm sai báo cáo; chúng còn có thể ảnh hưởng đến đối soát, giao dịch đồng thời và khả năng tin cậy của các hệ thống kết nối.

**Ràng buộc toàn vẹn (integrity constraints)** là các điều kiện xác định những **trạng thái dữ liệu hợp lệ**. Hệ quản trị cơ sở dữ liệu (DBMS) có thể thực thi nhiều điều kiện ngay khi ghi dữ liệu, giúp bảo vệ tính đúng đắn dù thao tác đến từ ứng dụng, tác vụ nhập liệu hay nhiều kết nối đồng thời.

Bài học này tập trung vào ba phạm vi cần phân biệt: **ràng buộc đơn cột**, **ràng buộc kết hợp nhiều cột** và **quy tắc nghiệp vụ cần xét nhiều hàng, nhiều bảng hoặc cả một quy trình**. Nội dung gắn với bảng, khóa chính/khóa ngoại, mô hình quan hệ, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành dữ liệu của mô-đun DATABASE_FUNDAMENTALS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ràng buộc toàn vẹn là gì và vì sao kiểm tra ở giao diện ứng dụng chưa đủ.
2. Dùng `NOT NULL`, kiểu dữ liệu, `DEFAULT`, `CHECK` và `UNIQUE` để bảo vệ dữ liệu ở mức **một cột**.
3. Dùng `CHECK` nhiều cột, `UNIQUE` ghép và `FOREIGN KEY` ghép để bảo vệ **tương quan giữa các trường**.
4. Phân biệt ràng buộc kiểm tra **một hàng** với các quy tắc phải xét **nhiều hàng hoặc nhiều bảng**.
5. Giải thích vai trò của **giao dịch, khóa và mức cô lập** khi đảm bảo các quy tắc nghiệp vụ dưới tải đồng thời.
6. Nhận biết giới hạn của từng cơ chế và xây dựng kế hoạch kiểm thử, triển khai ràng buộc trên dữ liệu có sẵn.

## 1. Ràng buộc toàn vẹn là gì?

Trong mô hình quan hệ, mỗi bảng mô tả một loại dữ liệu; ràng buộc xác định những giá trị hoặc tổ hợp giá trị được phép tồn tại trong cơ sở dữ liệu. Nếu một thao tác vi phạm ràng buộc do DBMS thực thi, thao tác đó thường bị từ chối hoặc giao dịch không thể hoàn tất cho đến khi vi phạm được giải quyết theo cơ chế áp dụng.

Ví dụ:

- Một sản phẩm có giá bán **không âm**.
- Một mã sản phẩm **không được trùng** trong phạm vi đã quy định.
- Một đơn hàng có `paid_amount_vnd` **không lớn hơn** `total_amount_vnd`.
- Một đơn hàng của khách thuê A **không được gắn** với khách hàng thuộc khách thuê B.
- Tổng giá trị đơn hàng phải **khớp với chi tiết** theo quy tắc tính và làm tròn đã thỏa thuận.

Những điều kiện này khác nhau về **phạm vi thông tin cần kiểm tra**.

| Phạm vi | Câu hỏi | Cơ chế điển hình |
|---|---|---|
| **Một cột của một hàng** | Giá có âm không? Tên có bị bỏ trống không? | Kiểu dữ liệu, `NOT NULL`, `CHECK` |
| **Nhiều cột trong một hàng** | Tiền đã trả có vượt tiền phải trả không? | `CHECK` trên biểu thức nhiều cột |
| **Nhiều hàng trong một bảng** | Có hai khách hàng cùng mã trong một tenant không? | `UNIQUE` ghép, khóa chính, chỉ mục duy nhất phù hợp |
| **Quan hệ giữa các bảng** | Khách hàng được tham chiếu có tồn tại và thuộc đúng tenant không? | `FOREIGN KEY`, kể cả khóa ngoại ghép |
| **Nhiều hàng/bảng và nhiều bước** | Tổng chi tiết bằng tổng đầu đơn? Có bán vượt tồn kho không? | Thiết kế dữ liệu, giao dịch, khóa, trigger hoặc dịch vụ nghiệp vụ có kiểm soát |

Một nguyên tắc quan trọng: **điều kiện càng được biểu diễn rõ và thực thi gần nơi lưu dữ liệu, càng ít phụ thuộc vào việc mọi ứng dụng đều viết kiểm tra giống nhau**. Nhưng không phải quy tắc nào cũng biểu diễn được bằng một câu `CHECK` hay `UNIQUE`.

### Toàn vẹn không chỉ là “cột có đúng kiểu”

Một số nguyên `-10` hoàn toàn hợp lệ đối với kiểu `INTEGER`, nhưng có thể **không hợp lệ đối với số lượng tồn kho**. Một mã khách hàng không rỗng vẫn có thể **trùng với mã của khách khác**. Một khóa ngoại tham chiếu tới khách hàng tồn tại vẫn có thể **sai phạm vi tenant** nếu thiết kế thiếu ràng buộc phù hợp.

Vì thế, cần kết hợp **miền giá trị**, **định danh**, **quan hệ** và **quy tắc nghiệp vụ**.

## 2. Ràng buộc đơn cột: kiểm soát từng giá trị

Ràng buộc đơn cột giúp đảm bảo một trường được lưu đúng kiểu, có mặt khi bắt buộc, thuộc phạm vi cho phép và có thể duy nhất khi nghiệp vụ yêu cầu.

### 2.1. Ví dụ bảng sản phẩm

Các ví dụ SQL dưới đây sử dụng **PostgreSQL**. Các DBMS khác có thể khác về cú pháp và chi tiết thực thi.

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(32) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    price_vnd NUMERIC(18,0) NOT NULL CHECK (price_vnd >= 0),
    stock_qty INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    discount_pct NUMERIC(5,2) NOT NULL DEFAULT 0
                 CHECK (discount_pct BETWEEN 0 AND 100),
    CONSTRAINT ck_sku_not_blank CHECK (BTRIM(sku) <> '')
);
```

Ý nghĩa:

| Cấu phần | Điều được bảo vệ | Điều **không** tự được bảo vệ |
|---|---|---|
| `NUMERIC(18,0)` | Số thập phân chính xác với số chữ số theo khai báo; trong ví dụ lưu VND nguyên | Giá có đúng bảng giá kinh doanh hay không |
| `NOT NULL` | Cột bắt buộc có giá trị SQL khác `NULL` | Chuỗi có nội dung hữu ích hay chỉ chứa khoảng trắng |
| `CHECK (price_vnd >= 0)` | Giá không âm khi có giá trị | Giá phải lớn hơn 0 hoặc phải khớp với mức niêm yết |
| `DEFAULT 0` | Dùng giá trị 0 khi chèn mà bỏ qua cột hoặc chỉ rõ `DEFAULT` | Không tự thay `NULL` truyền tường minh thành 0 |
| `UNIQUE (sku)` | Không có hai hàng cùng mã SKU theo quy tắc đối sánh của DBMS | Không tự xử lý khác biệt chữ hoa–thường, khoảng trắng hoặc mã đã bị nhập sai ngữ nghĩa |
| `CHECK (BTRIM(sku) <> '')` | Không cho mã chỉ gồm khoảng trắng thông thường | Không tự chuẩn hóa mọi loại ký tự trắng Unicode |

Lệnh chèn hợp lệ:

```sql
INSERT INTO products (sku, product_name, price_vnd, stock_qty)
VALUES ('SP-001', 'Sổ tay', 25000, 12)
RETURNING product_id, sku, stock_qty, discount_pct;
-- stock_qty = 12; discount_pct = 0 theo DEFAULT
```

Các câu lệnh sau là **tình huống kiểm tra độc lập, cố ý gây lỗi**; không chạy chúng như một lô thành công:

```sql
-- Vi phạm CHECK: giá âm.
INSERT INTO products (sku, product_name, price_vnd)
VALUES ('SP-002', 'Bút', -100);

-- Vi phạm NOT NULL: tên sản phẩm bị thiếu.
INSERT INTO products (sku, price_vnd)
VALUES ('SP-003', 5000);

-- Vi phạm UNIQUE: SKU đã có.
INSERT INTO products (sku, product_name, price_vnd)
VALUES ('SP-001', 'Sản phẩm khác', 10000);
```

### 2.2. `NULL`, `CHECK` và `NOT NULL` là những cơ chế khác nhau

Trong PostgreSQL, một điều kiện `CHECK` bị vi phạm khi kết quả của biểu thức là **FALSE**. Nếu biểu thức trả về **UNKNOWN** do `NULL`, `CHECK` đơn thuần thường **không từ chối**.

```sql
CREATE TABLE demo_quantities (
    quantity INTEGER CHECK (quantity >= 0)
);

-- Hàng sau vẫn hợp lệ trong PostgreSQL:
INSERT INTO demo_quantities (quantity) VALUES (NULL);
```

Vì `NULL >= 0` có kết quả UNKNOWN, `CHECK` trên không thay thế được `NOT NULL`. Nếu số lượng phải luôn có giá trị:

```sql
CREATE TABLE demo_quantities_required (
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

Tương tự, `UNIQUE` trên một cột cho phép `NULL` có hành vi phụ thuộc DBMS và cấu hình. Trong PostgreSQL, ràng buộc `UNIQUE` thông thường cho phép **nhiều giá trị `NULL`**; vì vậy mã bắt buộc và duy nhất cần đi cùng `NOT NULL`. Những tính năng mở rộng như `NULLS NOT DISTINCT` có thể thay đổi hành vi khi được khai báo rõ.

### 2.3. `DEFAULT` không phải ràng buộc về dữ liệu đầu vào

Giả sử `stock_qty` có `DEFAULT 0 NOT NULL`:

- `INSERT` **không đưa cột `stock_qty`** vào danh sách cột → DBMS áp dụng giá trị mặc định 0.
- `INSERT` đưa `stock_qty = DEFAULT` → áp dụng giá trị mặc định 0.
- `INSERT` đưa `stock_qty = NULL` → **vi phạm `NOT NULL`**; mặc định không tự sửa thành 0.
- `INSERT` đưa `stock_qty = -2` → vi phạm `CHECK (stock_qty >= 0)`.

Đây là khác biệt giữa **giá trị khởi tạo** và **quy tắc cho phép**. Chỉ nên dùng mặc định 0 nếu “mới tạo sản phẩm thì tồn kho bắt đầu bằng 0” đúng với nghiệp vụ; nếu “chưa kiểm kê” khác “bằng 0”, cần mô hình trạng thái phù hợp.

## 3. Ràng buộc nhiều cột trong cùng một hàng

Một số quy tắc không thể kiểm tra từng cột riêng lẻ vì ý nghĩa phụ thuộc **quan hệ giữa các cột**:

- `paid_amount_vnd <= total_amount_vnd`;
- `delivery_date >= order_date` khi đã có ngày giao;
- `status = 'PAID'` chỉ khi tiền đã trả bằng tổng tiền;
- Giá giảm sau khuyến mại không vượt giá gốc, nếu đó là quy định của hệ thống.

Trong PostgreSQL, `CHECK` trên bảng có thể đọc nhiều cột **của chính hàng đó**. Ví dụ sau cũng dùng khóa ngoại ghép để bảo vệ phạm vi khách hàng ở phần tiếp theo.

### 3.1. Khởi tạo bảng tenant, khách hàng và đơn hàng

Để các ví dụ tiếp theo có cùng một bối cảnh, ta tạo ba bảng:

```sql
CREATE TABLE tenants (
    tenant_id BIGINT PRIMARY KEY,
    tenant_name VARCHAR(100) NOT NULL
);

CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_code VARCHAR(24) NOT NULL,
    full_name VARCHAR(150) NOT NULL,

    CONSTRAINT ck_customer_code_nonblank
        CHECK (BTRIM(customer_code) <> ''),
    CONSTRAINT uq_customer_code_per_tenant
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customer_id_per_tenant
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_id BIGINT NOT NULL,
    order_date DATE NOT NULL DEFAULT CURRENT_DATE,
    delivery_date DATE,
    status VARCHAR(12) NOT NULL DEFAULT 'DRAFT'
           CHECK (status IN ('DRAFT', 'OPEN', 'PAID', 'CANCELLED')),
    total_amount_vnd NUMERIC(18,0) NOT NULL
                     CHECK (total_amount_vnd >= 0),
    paid_amount_vnd NUMERIC(18,0) NOT NULL DEFAULT 0
                    CHECK (paid_amount_vnd >= 0),

    CONSTRAINT ck_paid_not_above_total
        CHECK (paid_amount_vnd <= total_amount_vnd),

    CONSTRAINT ck_paid_status_consistent
        CHECK (status <> 'PAID'
               OR paid_amount_vnd = total_amount_vnd),

    CONSTRAINT ck_delivery_not_before_order
        CHECK (delivery_date IS NULL
               OR delivery_date >= order_date),

    CONSTRAINT fk_order_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
```

Ở bảng `orders`, các ràng buộc thể hiện ba nhóm ý nghĩa:

| Ràng buộc | Phạm vi | Ý nghĩa |
|---|---|---|
| `CHECK (total_amount_vnd >= 0)` | Một cột | Tổng tiền không âm |
| `CHECK (paid_amount_vnd >= 0)` | Một cột | Tiền đã thanh toán không âm |
| `ck_paid_not_above_total` | **Hai cột cùng hàng** | Không được thanh toán nhiều hơn tổng tiền theo mô hình minh họa |
| `ck_paid_status_consistent` | **Status và hai cột tiền** | Nếu trạng thái là PAID, hai khoản tiền phải bằng nhau |
| `ck_delivery_not_before_order` | **Hai cột ngày** | Ngày giao, nếu có, không trước ngày đặt |
| `fk_order_customer_same_tenant` | **Hai bảng và hai cột khóa** | Đơn chỉ liên kết với khách hàng của đúng tenant |

Ví dụ nghiệp vụ này **cho phép đơn có tổng tiền 0 và trạng thái PAID**, đồng thời không yêu cầu mọi đơn đã trả đủ phải tự chuyển thành PAID. Nếu nghiệp vụ muốn “PAID **khi và chỉ khi** đã thanh toán đủ”, cần định nghĩa ràng buộc chặt hơn và xử lý đơn giá 0, hoàn tiền, trạng thái CANCELLED... một cách rõ ràng. Không nên áp một quy tắc tưởng như hợp lý mà chưa xác nhận với người phụ trách nghiệp vụ.

### 3.2. Cách đọc biểu thức điều kiện

Ràng buộc:

```sql
CHECK (status <> 'PAID'
       OR paid_amount_vnd = total_amount_vnd)
```

có nghĩa: “Hoặc đơn **không** có trạng thái PAID, hoặc số tiền đã trả phải bằng tổng tiền”. Vì `status` và hai cột tiền đều `NOT NULL`, điều kiện này không bị mơ hồ bởi UNKNOWN do `NULL` ở các cột đó.

Ràng buộc ngày giao:

```sql
CHECK (delivery_date IS NULL
       OR delivery_date >= order_date)
```

cho phép **chưa biết/chưa gán ngày giao** qua `NULL`, nhưng nếu có ngày giao thì nó không được sớm hơn ngày đặt. Việc dùng `IS NULL` là quyết định nghiệp vụ có chủ đích, không đồng nghĩa `NULL` là một ngày đặc biệt.

### 3.3. Tạo dữ liệu hợp lệ

```sql
INSERT INTO tenants (tenant_id, tenant_name)
VALUES (1, 'Cửa hàng A'), (2, 'Cửa hàng B');

-- Hai tenant có thể dùng cùng mã khách hàng.
INSERT INTO customers (tenant_id, customer_code, full_name)
VALUES (1, 'C001', 'An'), (2, 'C001', 'Bình');

-- Tìm khóa kỹ thuật đúng tenant để tạo đơn.
INSERT INTO orders
    (tenant_id, customer_id, status,
     total_amount_vnd, paid_amount_vnd)
SELECT
    c.tenant_id, c.customer_id, 'OPEN', 120000, 0
FROM customers AS c
WHERE c.tenant_id = 1 AND c.customer_code = 'C001';
```

Dữ liệu hợp lệ vì hai khách hàng cùng mã `C001` ở **hai tenant khác nhau** và đơn hàng tham chiếu khách hàng của **tenant 1**.

Các câu lệnh tiếp theo minh họa trường hợp **bị từ chối**; hãy thử riêng lẻ, không gộp trong một giao dịch chưa xử lý lỗi:

```sql
-- Vi phạm UNIQUE(tenant_id, customer_code).
INSERT INTO customers (tenant_id, customer_code, full_name)
VALUES (1, 'C001', 'Người khác');

-- Vi phạm CHECK: tiền trả vượt tổng đơn.
UPDATE orders
SET paid_amount_vnd = total_amount_vnd + 1
WHERE status = 'OPEN';

-- Vi phạm CHECK: chưa trả đủ nhưng đánh dấu PAID.
UPDATE orders
SET status = 'PAID'
WHERE status = 'OPEN' AND paid_amount_vnd < total_amount_vnd;
```

Lưu ý `UPDATE` có thể ảnh hưởng 0 hàng nếu dữ liệu đã thay đổi; để kiểm chứng kỳ vọng trên, dùng đúng bộ dữ liệu `OPEN` được tạo ở phần 3.3.

## 4. Ràng buộc nhiều cột và nhiều hàng: khóa ghép

### 4.1. Khóa duy nhất ghép theo phạm vi nghiệp vụ

Trong `customers`:

```sql
CONSTRAINT uq_customer_code_per_tenant
    UNIQUE (tenant_id, customer_code)
```

Đây là điều kiện **trên toàn bộ các hàng của bảng**, không phải một `CHECK` độc lập trong từng hàng. Nó đảm bảo không có **hai hàng có cùng cặp giá trị** `(tenant_id, customer_code)`, nhưng vẫn cho phép:

| tenant_id | customer_code | full_name | Hợp lệ? |
|---:|---|---|---|
| 1 | C001 | An | Có |
| 2 | C001 | Bình | Có |
| 1 | C002 | Chi | Có |
| 1 | C001 | Dũng | **Không** nếu cùng tồn tại với hàng đầu |

`UNIQUE(tenant_id, customer_code)` không có nghĩa **mỗi tenant chỉ có một khách hàng**; nó chỉ cấm **trùng cùng một mã trong cùng một tenant**. Đây cũng là lý do phải xác định **phạm vi duy nhất** trước khi quyết định ràng buộc.

Cần phân biệt:

- `UNIQUE (customer_code)`: mã duy nhất **toàn bảng**.
- `UNIQUE (tenant_id, customer_code)`: mã duy nhất **trong một tenant**.
- `PRIMARY KEY (customer_id)`: định danh kỹ thuật của mỗi hàng khách hàng.

Một bảng có thể có khóa chính kỹ thuật đồng thời có **nhiều khóa nghiệp vụ** được bảo vệ bằng ràng buộc duy nhất.

### 4.2. Khóa ngoại ghép chống tham chiếu sai tenant

Đơn hàng có cả `tenant_id` và `customer_id`. Nếu chỉ dùng:

```sql
FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
```

thì DBMS chỉ xác nhận **khách hàng tồn tại**; nó **không tự xác nhận** khách hàng thuộc cùng tenant với đơn. Một đơn của tenant 2 có thể tham chiếu `customer_id` thuộc tenant 1 nếu không có quy tắc bổ sung.

Vì vậy, bảng `orders` sử dụng:

```sql
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, customer_id)
```

Cặp giá trị `(tenant_id, customer_id)` của đơn phải xuất hiện ở cùng hàng của `customers`. Cột `tenant_id` và `customer_id` trong `orders` đều `NOT NULL`, tránh trường hợp một thành phần khóa ngoại bị `NULL` làm thay đổi cách kiểm tra tham chiếu theo quy tắc mặc định.

Để minh họa một đơn sai tenant, câu lệnh sau cố ý lấy `customer_id` của tenant 1 nhưng ghi `tenant_id = 2`:

```sql
INSERT INTO orders
    (tenant_id, customer_id, status,
     total_amount_vnd, paid_amount_vnd)
SELECT 2, c.customer_id, 'OPEN', 10000, 0
FROM customers AS c
WHERE c.tenant_id = 1 AND c.customer_code = 'C001';
-- Bị từ chối bởi fk_order_customer_same_tenant.
```

Trong PostgreSQL, tập cột được khóa ngoại tham chiếu phải thỏa điều kiện khóa duy nhất/khóa chính phù hợp. Vì thế ta đã khai báo `UNIQUE (tenant_id, customer_id)` tại `customers` dù `customer_id` cũng là khóa chính toàn bảng.

**Giới hạn bảo mật:** khóa ngoại ghép bảo vệ tính đúng đắn của liên kết, **không tự thay thế phân quyền tenant**, kiểm tra quyền API hoặc cơ chế giới hạn hàng theo người dùng.

## 5. Quy tắc nghiệp vụ vượt ra ngoài một hàng

Không phải mọi ràng buộc đều gói gọn trong `CHECK`. Ví dụ:

> “Tổng tiền một đơn phải bằng tổng `quantity × unit_price` của tất cả các dòng chi tiết thuộc đơn.”

Điều này liên quan tới **nhiều hàng `order_items`** và **một hàng `orders`**. Một `CHECK` hàng thông thường trong PostgreSQL **không được phép dựa vào truy vấn con hoặc các hàng khác** để đảm bảo bất biến như vậy.

### 5.1. Thêm bảng chi tiết đơn

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(18,0) NOT NULL
                   CHECK (unit_price_vnd >= 0),

    PRIMARY KEY (order_id, line_no)
);
```

`PRIMARY KEY (order_id, line_no)` bảo vệ việc **một số thứ tự dòng chỉ xuất hiện một lần trong một đơn**. `FOREIGN KEY (order_id)` bảo vệ đơn tham chiếu tồn tại; `CHECK` bảo vệ số lượng và đơn giá.

Với đơn minh họa có tổng `120000` VND, ta thêm hai sản phẩm có số lượng 2 và đơn giá 60000 VND:

```sql
INSERT INTO order_items
    (order_id, line_no, quantity, unit_price_vnd)
SELECT
    o.order_id, 1, 2, 60000
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
WHERE c.tenant_id = 1
  AND c.customer_code = 'C001'
  AND o.total_amount_vnd = 120000;
```

Nếu thực hiện trên bộ dữ liệu sạch của bài học với một đơn phù hợp, tổng chi tiết bằng tổng đầu đơn. Nhưng **không có ràng buộc nào trong DDL hiện tại buộc tổng này luôn bằng nhau**: ai đó có thể cập nhật số lượng một dòng mà không cập nhật tổng đơn.

### 5.2. Truy vấn tìm dữ liệu không khớp

```sql
SELECT
    o.order_id,
    o.total_amount_vnd,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS item_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.total_amount_vnd
HAVING o.total_amount_vnd
       <> COALESCE(SUM(i.quantity * i.unit_price_vnd), 0);
```

Truy vấn trả về các đơn có **tổng đầu đơn khác tổng chi tiết**. `COALESCE` biến kết quả tổng `NULL` thành 0 trong trường hợp không có dòng chi tiết, theo quy tắc đang dùng ở đây.

Đây là **kiểm tra phát hiện sai lệch**, chưa phải cơ chế bắt buộc mọi thao tác ghi đều tạo trạng thái đúng. Nó cũng giả định **không có thuế, chiết khấu hoặc phí khác**, và `unit_price_vnd` đã cùng đơn vị VND với `total_amount_vnd`. Nếu chính sách thực tế có thêm các khoản này, công thức phải thay đổi theo nghiệp vụ.

### 5.3. Những phương án bảo vệ quy tắc liên bảng

| Phương án | Khi phù hợp | Giới hạn/đánh đổi |
|---|---|---|
| **Không lưu tổng dư thừa** | Tổng có thể tính từ chi tiết khi cần | Tính tổng khi đọc có thể tốn chi phí |
| **Lưu tổng và cập nhật trong cùng giao dịch** | Cần đọc tổng nhanh và có quy tắc cập nhật rõ | Phải bảo đảm **mọi** đường ghi và xử lý đồng thời giữ nhất quán |
| **Trigger trong DBMS** | Muốn đặt kiểm tra hoặc đồng bộ gần nơi lưu dữ liệu | Cần thiết kế khóa, lỗi và cạnh tranh ghi; trigger không tự miễn nhiễm race condition |
| **Quy trình ghi qua một dịch vụ được kiểm soát** | Kiểm soát mọi thao tác qua một điểm truy cập | Ghi trực tiếp bên ngoài dịch vụ vẫn có thể phá vỡ bất biến nếu không hạn chế quyền |
| **Đối soát định kỳ** | Phát hiện sai lệch từ nguồn ngoài hoặc dữ liệu cũ | Phát hiện **sau khi** sai lệch xuất hiện, không ngăn được ngay |

Trong những hệ cần bất biến tuyệt đối, thiết kế phải xét **ranh giới giao dịch**, **khóa bảo vệ tài nguyên dùng chung**, **mức cô lập** và cách xử lý lỗi. Ví dụ, hai giao dịch cùng thêm dòng chi tiết có thể cùng nhìn thấy một tổng cũ. Nếu mỗi giao dịch tự cập nhật tổng mà không phối hợp, kết quả cuối có thể không khớp dù từng giao dịch có vẻ đúng khi chạy riêng.

## 6. Quy tắc giữa nhiều hàng trong cùng bảng

### 6.1. Khi `UNIQUE` toàn bảng không đúng nghiệp vụ

Giả sử mỗi tenant có thể tạo nhiều coupon cùng mã theo thời gian, nhưng **tại một thời điểm chỉ được có một coupon đang hoạt động cho mỗi cặp tenant–mã**.

`UNIQUE (tenant_id, coupon_code)` cấm luôn cả các coupon **đã ngừng hoạt động** có cùng mã, quá chặt với yêu cầu. PostgreSQL hỗ trợ **chỉ mục duy nhất có điều kiện (partial unique index)**:

```sql
CREATE TABLE coupons (
    coupon_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    coupon_code VARCHAR(32) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE UNIQUE INDEX uq_active_coupon_per_tenant
ON coupons (tenant_id, coupon_code)
WHERE is_active;
```

Ý nghĩa:

- Có thể lưu nhiều coupon **không hoạt động** cùng mã trong một tenant.
- Với các hàng `is_active = TRUE`, mỗi cặp `(tenant_id, coupon_code)` chỉ được xuất hiện một lần.
- `is_active NOT NULL` làm rõ thế nào là “đang hoạt động”.
- Đây là tính năng PostgreSQL; cú pháp và khả năng tương tự phụ thuộc DBMS.

**Chú ý:** một **partial unique index** không tương đương một khóa duy nhất toàn bảng để làm đích tham chiếu của khóa ngoại thông thường. Nếu bảng khác cần tham chiếu coupon, có thể tham chiếu `coupon_id` là khóa chính.

### 6.2. Quy tắc khoảng thời gian không chồng lấn

Ví dụ “một phòng họp không được có hai lịch đặt **chồng thời gian**” đòi hỏi so sánh **hai hoặc nhiều hàng**. `CHECK (end_at > start_at)` chỉ xác nhận **từng hàng có khoảng thời gian hợp lệ**; nó không phát hiện hai hàng khác nhau dùng cùng phòng và giao nhau.

Các giải pháp có thể gồm:

- Ràng buộc loại trừ (**exclusion constraint**) theo khoảng thời gian trên PostgreSQL khi mô hình và chỉ mục hỗ trợ.
- Một thủ tục đặt lịch có **giao dịch, khóa và cách xử lý xung đột** đã được kiểm chứng.
- Ràng buộc ở dịch vụ nghiệp vụ kèm cơ chế chống cạnh tranh ghi phù hợp.

Chỉ chạy `SELECT` để kiểm tra “chưa có lịch trùng” rồi `INSERT` **không bảo đảm an toàn dưới đồng thời** nếu hai giao dịch đều nhìn thấy chưa có đặt chỗ của giao dịch kia.

### 6.3. Quy tắc đếm hoặc tổng theo nhóm

Các điều kiện kiểu “mỗi khóa học có tối đa 30 học viên”, “mỗi người chỉ được nợ tối đa một mức quy định” hoặc “tổng số lượng bán không được vượt tồn kho” cần xét **tập bản ghi và thời điểm cập nhật**. Chúng thường không thể được đảm bảo bằng `CHECK` trên từng hàng của bảng đăng ký, mà cần thiết kế giao dịch hoặc cấu trúc dữ liệu cho phép cập nhật nhất quán.

## 7. Giao dịch và truy cập đồng thời là phần của toàn vẹn nghiệp vụ

### 7.1. Ví dụ bán hàng không vượt số lượng tồn kho

Giả sử bảng `products` có `stock_qty = 5`. Hai yêu cầu đồng thời mỗi yêu cầu bán 3 sản phẩm. Nếu mỗi yêu cầu:

1. `SELECT stock_qty`, thấy 5;
2. tự kết luận đủ hàng;
3. ghi `UPDATE stock_qty = 2`;

thì hai yêu cầu đều có thể tưởng đã bán 3 món nhưng tồn kho cuối chỉ giảm 3, không phải 6. Đây là tình huống **mất cập nhật do kiểm tra rồi ghi không an toàn**.

Với PostgreSQL, một cách xử lý cho **một hàng tồn kho** là cập nhật có điều kiện ngay trong một câu lệnh:

```sql
UPDATE products
SET stock_qty = stock_qty - 3
WHERE product_id = 15
  AND stock_qty >= 3
RETURNING product_id, stock_qty;
```

- Nếu có hàng và đủ 3 sản phẩm, lệnh cập nhật và trả về hàng đã đổi.
- Nếu **không có hàng** hoặc **không đủ tồn kho**, lệnh trả **0 hàng**.
- Khi hai thao tác `UPDATE` tranh chấp cùng một hàng ở PostgreSQL, cơ chế khóa hàng và đánh giá lại điều kiện trong trường hợp phù hợp giúp ngăn cả hai cùng trừ vượt số lượng theo mẫu lệnh này.

`CHECK (stock_qty >= 0)` là **hàng rào cuối** không cho lưu số âm; nhưng chỉ kiểm tra số âm không đủ đảm bảo mọi yêu cầu bán được xử lý chính xác. Ứng dụng phải kiểm tra **số hàng được cập nhật**, rồi hoàn tất hoặc từ chối giao dịch theo kết quả thực tế.

Nếu một giao dịch còn tạo đơn, trừ tồn nhiều sản phẩm, ghi thanh toán hoặc phát sự kiện, cần thiết kế **tính nguyên tử và cách phối hợp nhiều bước**. Không thể lấy ví dụ cập nhật một hàng rồi suy ra mọi quy tắc nhiều bảng đều an toàn.

### 7.2. Phân biệt các lớp bảo vệ

| Lớp | Trách nhiệm |
|---|---|
| **Ràng buộc trong lược đồ** | Loại bỏ các giá trị/cặp khóa/trạng thái bị cấm có thể biểu diễn trong DBMS |
| **Giao dịch** | Gộp những thao tác cần thành công hoặc thất bại như một đơn vị |
| **Cơ chế đồng thời** | Điều phối những cập nhật cạnh tranh; mức cô lập và khóa quyết định những gì có thể xảy ra |
| **Ứng dụng/dịch vụ nghiệp vụ** | Quyết định nghiệp vụ phức tạp, quyền, trải nghiệm lỗi và thao tác với hệ thống bên ngoài |
| **Đối soát và giám sát** | Phát hiện dữ liệu lệch từ các luồng nhập, lỗi cũ, thay đổi quy tắc hoặc tích hợp |

Không nên chỉ dựa vào **một lớp**. Ví dụ, `UNIQUE` ngăn mã trùng trong DBMS ngay cả khi hai ứng dụng cùng tạo mã, nhưng ứng dụng vẫn cần xử lý lỗi trùng một cách có nghĩa thay vì trả về thông báo kỹ thuật khó hiểu.

### 7.3. Thời điểm kiểm tra ràng buộc

Nhiều ràng buộc được kiểm tra ngay trong thao tác ghi. Một số DBMS, trong đó có PostgreSQL, hỗ trợ khai báo **`DEFERRABLE`** đối với một số loại ràng buộc nhất định, chẳng hạn khóa ngoại và ràng buộc duy nhất; khi được cấu hình phù hợp, thời điểm kiểm tra có thể dời đến cuối giao dịch.

Điều đó **không có nghĩa** dữ liệu sai được chấp nhận vĩnh viễn: giao dịch chỉ commit thành công nếu thỏa ràng buộc tại thời điểm kiểm tra. Không phải mọi loại ràng buộc đều hỗ trợ trì hoãn; trong PostgreSQL, `CHECK` và `NOT NULL` thông thường không thể dùng cơ chế này theo cùng cách.

Nên dùng trì hoãn khi hiểu rõ nhu cầu chuyển đổi nhiều bước; đừng dùng nó để che giấu thiết kế hoặc thứ tự thao tác không phù hợp.

## 8. Quy tắc nào nên ở cơ sở dữ liệu, quy tắc nào ở ứng dụng?

Câu trả lời thực tế thường là **kết hợp**, nhưng phải có nguồn quy tắc rõ ràng.

### Những quy tắc nên ưu tiên khai báo ở DBMS

- Khóa chính, khóa ngoại, duy nhất theo đúng phạm vi.
- Cột bắt buộc và miền giá trị đơn giản.
- Quan hệ giữa vài cột của một hàng, chẳng hạn tiền đã trả không vượt tổng.
- Một số điều kiện đa hàng được DBMS hỗ trợ bằng chỉ mục/ràng buộc thích hợp.

Lý do: chúng có thể được thực thi **đồng nhất ở mọi đường ghi**, kể cả thao tác SQL trực tiếp, tác vụ nhập dữ liệu hoặc ứng dụng thứ hai, trong phạm vi quyền và cấu hình cho phép.

### Những quy tắc thường cần thêm logic nghiệp vụ

- “Khách được hoàn tiền trong vòng N ngày theo chính sách tại ngày mua.”
- “Chỉ người được ủy quyền mới có thể xác nhận đơn hàng.”
- “Giá bán được lấy theo bảng giá có thời hạn hiệu lực và mức chiết khấu của hợp đồng.”
- “Khi xuất kho phải gọi hệ thống vận chuyển và gửi email.”
- “Một yêu cầu thanh toán không được thực hiện hai lần tại cổng bên ngoài.”

Các quy tắc này có thể cần trạng thái, lịch sử, kiểm tra quyền, dữ liệu nhiều bảng hoặc dịch vụ ngoài. DBMS vẫn bảo vệ phần **bất biến dữ liệu nội bộ** mà nó có thể kiểm soát. Các thao tác với hệ thống bên ngoài thường cần **idempotency**, thông điệp tin cậy và quy trình bù trừ; một giao dịch SQL đơn lẻ không thể tự bảo đảm tính nguyên tử với mọi dịch vụ ngoài.

**Quy tắc lựa chọn:** bảo vệ trực tiếp bằng ràng buộc khai báo khi khả thi; dùng giao dịch và logic có kiểm chứng cho phần không thể biểu diễn khai báo; thêm đối soát khi dữ liệu đến từ nhiều nguồn.

## 9. Thêm ràng buộc vào bảng đã có dữ liệu

Khi hệ thống đang vận hành, thêm một ràng buộc mới không chỉ là sửa DDL. Nếu dữ liệu lịch sử đã vi phạm quy tắc, DBMS có thể từ chối thêm ràng buộc hoặc bước xác thực thất bại.

Ví dụ, muốn yêu cầu tất cả mã khách hàng khác rỗng:

1. **Kiểm tra dữ liệu cũ:** có `NULL`, `''`, mã chỉ chứa khoảng trắng hay mã trùng không?
2. **Xác định quy tắc xử lý:** sửa dữ liệu, bổ sung định danh hoặc tách những bản ghi không thể phân biệt.
3. **Kiểm tra đường ghi hiện tại:** ứng dụng và tác vụ nhập có thể tạo dữ liệu không hợp lệ nữa không?
4. **Bổ sung ràng buộc:** kiểm tra khả năng khóa bảng, thời gian tạo chỉ mục và ảnh hưởng đến tải.
5. **Xác thực lại dữ liệu:** chạy kiểm tra độc lập và quan sát lỗi khi triển khai.
6. **Chuẩn bị phương án quay lui:** biết rõ cách khôi phục nếu tính năng ứng dụng chưa tương thích.

Với PostgreSQL, một số ràng buộc như **`CHECK`** và **`FOREIGN KEY`** có thể được thêm bằng tùy chọn **`NOT VALID`** để trì hoãn việc quét xác minh dữ liệu cũ, rồi dùng **`VALIDATE CONSTRAINT`**. Các thao tác ghi mới hoặc cập nhật có thể vẫn bị kiểm tra ngay theo quy tắc mới. **Không áp dụng cơ chế này tùy ý cho mọi loại ràng buộc**: ví dụ `UNIQUE` cần cân nhắc quy trình tạo chỉ mục duy nhất và xử lý trùng riêng.

Ví dụ kiểm tra các đơn có mối quan hệ tiền không hợp lệ trước khi triển khai ràng buộc:

```sql
SELECT order_id, total_amount_vnd, paid_amount_vnd
FROM orders
WHERE paid_amount_vnd > total_amount_vnd;
```

Lưu ý: trong DDL của bài học, quy tắc này **đã được khai báo** nên cơ sở dữ liệu sạch sẽ không chứa những hàng như vậy. Câu truy vấn hữu ích khi khảo sát một **hệ thống cũ chưa có ràng buộc**, không phải bằng chứng rằng PostgreSQL đang cho phép vi phạm ở bảng ví dụ.

### Quy tắc thay đổi khi nghiệp vụ thay đổi

Giả sử nghiệp vụ mới cho phép **trả dư tiền để tạo số dư ứng trước**. Lúc đó `paid_amount_vnd <= total_amount_vnd` có thể không còn đúng. Trước khi xóa hoặc nới ràng buộc, cần làm rõ:

- Tiền ứng trước thuộc **đơn hàng** hay một **tài khoản công nợ** riêng?
- Cách hoàn tiền, phân bổ tiền và xử lý đơn hủy?
- Báo cáo hiện tại có giả định không bao giờ trả dư không?
- Có cần di chuyển dữ liệu và thay đổi hợp đồng API không?

**Ràng buộc phản ánh một quy tắc nghiệp vụ đã chọn**, không phải một sự thật bất biến cho mọi hệ thống.

## 10. Kiểm thử ràng buộc: trường hợp đúng, sai và đồng thời

Một chiến lược kiểm thử tốt không chỉ chạy vài câu `INSERT` thành công. Hãy xây dựng **ma trận tình huống**:

| Tình huống | Kết quả kỳ vọng | Cơ chế kiểm soát |
|---|---|---|
| Tạo sản phẩm với giá 0 | Chấp nhận nếu cho phép hàng miễn phí | `CHECK (price_vnd >= 0)` |
| Tạo sản phẩm với giá −1 | Từ chối | `CHECK` |
| Tạo sản phẩm với SKU rỗng | Từ chối | `NOT NULL` + `CHECK` |
| Tạo hai sản phẩm cùng SKU | Từ chối bản ghi trùng | `UNIQUE` |
| Tạo khách `C001` ở tenant 1 và tenant 2 | Chấp nhận | `UNIQUE(tenant_id, customer_code)` |
| Tạo hai khách `C001` trong tenant 1 | Từ chối | `UNIQUE` ghép |
| Đơn tenant 2 tham chiếu khách tenant 1 | Từ chối | `FOREIGN KEY` ghép |
| Ghi paid_amount lớn hơn total_amount | Từ chối | `CHECK` hai cột |
| Ghi PAID khi chưa trả đủ | Từ chối | `CHECK` kết hợp trạng thái |
| Hai giao dịch cùng bán 3 sản phẩm từ tồn 5 | Không được cả hai cùng bán thành công theo thiết kế đã định | Cập nhật có điều kiện + khóa/giao dịch |
| Sửa chi tiết đơn nhưng không sửa tổng đầu đơn | Phát hiện hoặc ngăn, tùy kiến trúc lựa chọn | Truy vấn đối soát/trigger/giao dịch phù hợp |

Trong kiểm thử tích hợp, cần dùng **nhiều kết nối thực sự** để thử cạnh tranh ghi. Các câu lệnh chạy tuần tự trong một phiên không mô phỏng được đầy đủ các lỗi đồng thời.

Sau khi thay đổi lược đồ, cần xác minh thêm:

- Không mất dữ liệu cũ, không tạo khóa trùng hoặc tham chiếu sai.
- Ứng dụng hiển thị thông báo có nghĩa khi gặp lỗi ràng buộc.
- Các chỉ mục bổ sung có ảnh hưởng đến thời gian `INSERT`/`UPDATE` và kích thước lưu trữ không.
- Luồng sao lưu, khôi phục và nhập dữ liệu vẫn đáp ứng quy định.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`NOT NULL` đảm bảo tên không rỗng.” | Nó chỉ cấm `NULL`; chuỗi `''` hoặc toàn khoảng trắng vẫn cần kiểm tra khác. |
| “`DEFAULT 0` biến mọi `NULL` thành 0.” | `DEFAULT` áp dụng khi bỏ qua cột hoặc yêu cầu dùng mặc định; `NULL` tường minh vẫn có thể bị `NOT NULL` từ chối. |
| “`CHECK (x >= 0)` cũng cấm `NULL`.” | Trong PostgreSQL, kết quả UNKNOWN của `CHECK` được chấp nhận; cần `NOT NULL` khi bắt buộc. |
| “Một khóa chính kỹ thuật ngăn mọi mã nghiệp vụ trùng.” | PK của `id` không tự bảo vệ `UNIQUE(code)` hay `UNIQUE(tenant_id, code)`. |
| “`UNIQUE(tenant_id, code)` có nghĩa code duy nhất toàn hệ thống.” | Nó chỉ cấm **cặp giá trị** trùng; code có thể được dùng lại ở tenant khác. |
| “Khóa ngoại trên `customer_id` chắc chắn kiểm tra đúng tenant.” | Nếu bảng có nhiều tenant, cần ràng buộc phạm vi phù hợp, chẳng hạn FK ghép. |
| “Có thể dùng `CHECK` để tính `SUM` của các hàng bảng khác.” | `CHECK` thường dùng cho chính hàng đang ghi; điều kiện tổng liên bảng cần thiết kế khác. |
| “Trigger hoặc SELECT kiểm tra trước khi INSERT là đủ chống race condition.” | Phải xét giao dịch, khóa, mức cô lập và cách các kết nối chạy đồng thời. |
| “Chỉ mục duy nhất có điều kiện giống hệt UNIQUE toàn bảng.” | Phạm vi và cách dùng làm đích khóa ngoại có thể khác. |
| “Có giao dịch thì mọi quy tắc nghiệp vụ tự đúng.” | Giao dịch giúp tính nguyên tử/cô lập theo cơ chế áp dụng, nhưng bất biến vẫn phải được định nghĩa và thực thi đúng. |
| “Ràng buộc càng chặt càng tốt trong mọi trường hợp.” | Một ràng buộc sai nghiệp vụ có thể chặn dữ liệu hợp lệ; phải xác minh điều kiện và kế hoạch thay đổi. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Một bảng có `quantity INTEGER CHECK (quantity >= 0)` nhưng không có `NOT NULL`. Trong PostgreSQL, `quantity = NULL` có bị từ chối không? Vì sao?

**Câu 2.** Sản phẩm có `sku VARCHAR(32) NOT NULL UNIQUE`. Vì sao mã `''` vẫn có thể được chấp nhận nếu chưa có `CHECK` bổ sung?

**Câu 3.** So sánh `UNIQUE(customer_code)` với `UNIQUE(tenant_id, customer_code)` khi mã khách hàng chỉ cần duy nhất trong từng tenant.

**Câu 4.** Đơn có `tenant_id = 2`, `customer_id` thuộc tenant 1. Chỉ `FOREIGN KEY(customer_id)` có đủ bảo vệ quy tắc “khách hàng cùng tenant” không?

**Câu 5.** Viết điều kiện `CHECK` yêu cầu `delivery_date` không trước `order_date` nhưng cho phép chưa có ngày giao.

**Câu 6.** Điều kiện `CHECK (status <> 'PAID' OR paid_amount_vnd = total_amount_vnd)` bảo vệ được gì? Nó có tự bắt buộc mọi đơn trả đủ tiền phải chuyển sang PAID không?

**Câu 7.** Vì sao không dùng một `CHECK` hàng đơn giản để đảm bảo tổng chi tiết `order_items` bằng `orders.total_amount_vnd`?

**Câu 8.** Khi hai yêu cầu đồng thời cùng cấp mã sản phẩm, vì sao chỉ chạy `SELECT` kiểm tra trùng ở ứng dụng trước `INSERT` chưa đủ?

**Câu 9.** Có cần `UNIQUE(tenant_id, coupon_code)` toàn bảng nếu nghiệp vụ cho phép mã coupon được tái sử dụng sau khi vô hiệu hóa không? Cơ chế PostgreSQL nào có thể phù hợp?

**Câu 10.** Tồn kho là 5; hai yêu cầu đồng thời mỗi yêu cầu bán 3. Nêu ý tưởng câu lệnh cập nhật để không chấp nhận bán vượt tồn kho trong ví dụ một hàng.

**Câu 11.** Một bảng cũ có dữ liệu vi phạm `CHECK` mới. Tại sao không nên thêm ràng buộc mà bỏ qua kiểm tra lịch sử và những ứng dụng đang ghi dữ liệu?

### Đáp án gợi ý

1. **Không bị từ chối chỉ bởi `CHECK` đó**: `NULL >= 0` có kết quả UNKNOWN và `CHECK` của PostgreSQL chấp nhận UNKNOWN. Muốn bắt buộc có số lượng, thêm `NOT NULL`.
2. `''` là chuỗi có giá trị, khác `NULL`. `UNIQUE` cấm trùng nhưng **không cấm chuỗi rỗng đầu tiên**; cần `CHECK` nội dung hợp lệ.
3. Cách đầu yêu cầu mã duy nhất **toàn bảng**; cách thứ hai yêu cầu **cặp tenant–mã** duy nhất, cho phép mã lặp ở tenant khác.
4. **Không đủ.** FK đơn chỉ bảo đảm khách tồn tại; FK ghép `(tenant_id, customer_id)` mới bảo vệ liên kết cùng tenant như lược đồ minh họa.
5. `CHECK (delivery_date IS NULL OR delivery_date >= order_date)`, với `order_date NOT NULL` theo thiết kế.
6. Nếu trạng thái PAID thì số đã trả **phải bằng** tổng tiền. Nó **không** ép tất cả đơn đã trả đủ tự chuyển trạng thái thành PAID.
7. Vì cần đọc và tổng hợp **nhiều hàng ở bảng khác**, vượt phạm vi `CHECK` thông thường; cần thiết kế tổng hợp/giao dịch/trigger hoặc cơ chế khác phù hợp.
8. Cả hai kết nối có thể cùng nhìn thấy “chưa có mã” trước khi một trong hai chèn. `UNIQUE` ở DBMS giúp ngăn hai bản ghi trùng được chấp nhận.
9. `UNIQUE` toàn bảng có thể quá chặt. **Partial unique index** chỉ áp dụng cho các coupon `is_active = TRUE` có thể phù hợp.
10. `UPDATE products SET stock_qty = stock_qty - 3 WHERE product_id = ... AND stock_qty >= 3 RETURNING ...`; kiểm tra có hàng được cập nhật hay không.
11. Dữ liệu cũ có thể làm thêm ràng buộc thất bại; đường ghi cũ có thể tiếp tục gây lỗi. Cần rà soát, sửa dữ liệu, kiểm thử, đánh giá khóa/tải và xác thực theo kế hoạch.

## Ghi nhớ

- **Ràng buộc đơn cột** bảo vệ sự hiện diện, kiểu, miền giá trị và một số điều kiện duy nhất của từng thuộc tính.
- **Ràng buộc nhiều cột** có thể bảo vệ quan hệ giữa các giá trị **trong một hàng** (`CHECK`) hoặc tính duy nhất của **tổ hợp khóa giữa nhiều hàng** (`UNIQUE` ghép).
- **Khóa ngoại ghép** giúp bảo vệ những quan hệ có phạm vi nghiệp vụ, chẳng hạn đơn hàng và khách hàng phải thuộc cùng tenant.
- **Quy tắc liên hàng/liên bảng** như tổng chi tiết, giới hạn số chỗ và tồn kho cần xem xét giao dịch, đồng thời và các cơ chế bổ sung; không thể giải quyết mọi thứ bằng `CHECK`.
- **DBMS, ứng dụng và kiểm thử vận hành** cùng có vai trò: khai báo ràng buộc đúng, xử lý lỗi có nghĩa, theo dõi tác động và kiểm chứng khi quy tắc thay đổi.
