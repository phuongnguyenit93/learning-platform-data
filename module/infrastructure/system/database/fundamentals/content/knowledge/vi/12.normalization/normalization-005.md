# Dạng chuẩn thứ nhất (1NF) và việc loại bỏ nhóm lặp

> **Chương:** Chuẩn hóa dữ liệu  
> **Module:** `DATABASE_FUNDAMENTALS` — học về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục và vận hành dữ liệu.  
> **Bài toán xuyên suốt:** Thiết kế dữ liệu đơn hàng của một cửa hàng trực tuyến. Các ví dụ sử dụng **PostgreSQL**; quy tắc mô hình hóa có thể áp dụng cho nhiều DBMS quan hệ.

Trong một bảng quản lý đơn hàng, có người đề xuất các cột `product_1`, `product_2`, `product_3` vì “mỗi đơn thường mua không quá ba món”. Người khác đề xuất nhét các mã sản phẩm vào một ô: `'P001,P002,P003'`. Cả hai phương án có vẻ thuận tiện khi dựng form ban đầu nhưng sẽ gây vấn đề khi khách mua bốn món, khi cần đếm tồn kho theo từng sản phẩm, hoặc khi muốn đảm bảo mỗi mã sản phẩm tham chiếu một bản ghi tồn tại.

**Dạng chuẩn thứ nhất (First Normal Form, 1NF)** là điểm khởi đầu để thiết kế bảng có cấu trúc nhất quán: các thuộc tính của một quan hệ không được dùng để chứa *nhóm lặp/nested relation* mà nghiệp vụ cần thao tác như nhiều phần tử độc lập; mỗi hàng thể hiện một đơn vị dữ liệu được xác định rõ. Trong cách giảng dạy thực hành, người ta thường tóm tắt bằng câu **“mỗi ô một giá trị, không có nhóm lặp”**. Câu này hữu ích, nhưng cần hiểu đúng *“một giá trị”* theo **miền dữ liệu và nhu cầu thao tác**, chứ không chỉ nhìn dấu phẩy hoặc kiểu SQL.

Bài học tập trung vào cách **phát hiện nhóm lặp, chọn thực thể con và tách bảng có khóa, ràng buộc, truy vấn phù hợp**. Chuẩn hóa không chỉ là làm đẹp dữ liệu: nó giúp mô hình phản ánh được số lượng và quan hệ thật giữa các đối tượng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý tưởng 1NF trong lý thuyết quan hệ và cách hiểu thực hành trong SQL.
2. Nhận diện **cột lặp có hậu tố số**, **danh sách trong một ô** và **nhóm thuộc tính lặp** cần mô hình hóa thành nhiều hàng.
3. Phân biệt thuộc tính **đơn trị**, **đa trị** và **cấu trúc có thể tách nhỏ**, dựa vào ý nghĩa nghiệp vụ.
4. Chuyển bảng đơn hàng chứa nhiều nhóm sản phẩm sang các bảng `orders`, `products` và `order_items` với `PRIMARY KEY`, `FOREIGN KEY` và `CHECK`.
5. Chọn khóa chính, khóa ghép hoặc khóa thay thế cho bảng con; giải thích khi nào được phép xuất hiện cùng sản phẩm nhiều lần trong một đơn.
6. Viết `JOIN`, `LEFT JOIN`, `EXISTS` và phép tổng hợp trên lược đồ sau khi tách.
7. Nhận diện vấn đề khi cùng bảng có **hai nhóm đa trị độc lập** như số điện thoại và địa chỉ, gây tổ hợp tích Descartes nếu nối không đúng.
8. Lập kế hoạch chuyển đổi từ dữ liệu cũ mà không làm mất số lượng, thứ tự và giá lịch sử.
9. Phân biệt phạm vi 1NF với các dạng chuẩn sau như 2NF, 3NF; hiểu vì sao mảng/JSON và phi chuẩn hóa không phải câu hỏi chỉ trả lời được bằng một khẩu hiệu.

## 2. Tình huống gốc: bảng đơn hàng có ba bộ cột sản phẩm

Giả sử dữ liệu ban đầu đang nằm trong một bảng:

| order_code | customer_code | product_1 | qty_1 | price_1_vnd | product_2 | qty_2 | price_2_vnd | product_3 | qty_3 | price_3_vnd |
|---|---|---|---:|---:|---|---:|---:|---|---:|---:|
| O1001 | C001 | P001 | 1 | 450000 | P002 | 2 | 250000 | `NULL` | `NULL` | `NULL` |
| O1002 | C002 | P003 | 1 | 150000 | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` | `NULL` |
| O1003 | C001 | P002 | 1 | 250000 | P003 | 1 | 150000 | P001 | 1 | 450000 |

Bảng trên đang lặp lại nhóm thuộc tính **(mã sản phẩm, số lượng, đơn giá)** ba lần. Mỗi nhóm diễn đạt cùng một loại sự thật: **một dòng hàng trong đơn**.

### Các câu hỏi làm lộ vấn đề

- Nếu đơn `O1004` có **bốn sản phẩm**, phải làm gì? Thêm `product_4`, `qty_4`, `price_4_vnd` bằng `ALTER TABLE`? Và đơn 10 sản phẩm thì sao?
- Nếu chỉ có một sản phẩm, phần lớn cột còn lại để `NULL`. Có phân biệt được “đơn chưa có dòng” với “khách chỉ đặt một dòng” không?
- Muốn tính tổng số lượng `P002` đã bán, phải kiểm tra `product_1`, `product_2`, `product_3`; nếu bổ sung cột thứ tư phải sửa mọi báo cáo.
- Muốn ràng buộc “mã sản phẩm tồn tại trong bảng `products`”, phải đặt FK lên từng `product_n` và kiểm soát số lượng/giá đi kèm từng nhóm.
- Nếu xóa dòng thứ hai, ta `NULL` bộ cột thứ hai hay dồn dòng thứ ba lên vị trí thứ hai? Các chương trình khác có dựa vào vị trí cột không?
- Khi ứng dụng cập nhật một dòng hàng, SQL phải có nhiều nhánh xử lý riêng theo `n` thay vì thao tác trên một hàng con được định danh.

**Nguyên nhân không nằm ở việc có nhiều `NULL`**, mà ở chỗ cấu trúc cột phụ thuộc vào số lượng phần tử trong một tập con. Bảng chưa mô hình hóa `OrderItem` như một loại thực thể/quan hệ có thể xuất hiện nhiều lần.

## 3. 1NF chính xác có ý nghĩa gì?

Trong lý thuyết quan hệ, dạng chuẩn thứ nhất liên quan đến việc thuộc tính của một quan hệ nhận giá trị từ một **miền giá trị được coi là đơn nhất (atomic) đối với mô hình**, thay vì chứa một **quan hệ lồng hoặc tập nhóm thuộc tính lặp** cần được truy cập như các bộ dữ liệu độc lập.

Trong cách triển khai nhập môn bằng SQL, dấu hiệu thiết kế chưa đạt mục tiêu 1NF thường gồm:

1. Một hàng có các cột `phone_1`, `phone_2`, `phone_3` cùng vai trò và cùng cấu trúc.
2. Một cột `product_codes` chứa nhiều mã sản phẩm ghép bằng dấu phẩy hoặc ký tự phân tách.
3. Một ô chứa nhiều bộ dữ liệu đồng dạng như `(sku, quantity, price)`, nhưng các bộ ấy cần được lọc, nối, cập nhật và ràng buộc riêng.
4. Số lượng thành phần nghiệp vụ tăng lên làm **phải thêm cột mới**, thay vì chỉ thêm hàng.

Cần phân biệt cách hiểu thực hành này với định nghĩa học thuật về **tính nguyên tử phụ thuộc miền**. Ví dụ:

- `birth_date DATE` là một giá trị ngày hợp lệ dù ứng dụng đôi khi lấy riêng năm, tháng, ngày.
- `full_name TEXT` có thể là một giá trị tên hiển thị hợp lệ nếu hệ thống chỉ cần giữ/hiển thị nguyên văn; nếu cần tra cứu tên họ riêng, việc tách thêm thuộc tính là **quyết định nghiệp vụ**, không phải chỉ vì chuỗi chứa khoảng trắng.
- `money NUMERIC(14,0)` là một giá trị tiền, dù về toán học chứa nhiều chữ số.
- `address TEXT` có thể phù hợp khi chỉ cần lưu nguyên văn, nhưng nếu cần lọc theo tỉnh/thành thì cần thuộc tính có cấu trúc hơn.
- `JSONB` hoặc `ARRAY` là các kiểu giá trị được nhiều DBMS hỗ trợ. Dùng chúng **không tự động** kết luận “schema không đạt 1NF” trong mọi cách hiểu, nhưng nếu nội dung là **một tập dòng sản phẩm cần FK/UNIQUE/truy vấn độc lập**, thiết kế lồng mảng/JSON có thể làm yếu đi những ràng buộc và thao tác của mô hình quan hệ thông thường.

**Trọng tâm là đơn vị dữ liệu nghiệp vụ.** Khi một ô chứa một tập đối tượng mà ứng dụng phải xử lý riêng từng đối tượng, bạn cần xem đó có phải một quan hệ con chưa được mô hình hóa đúng không.

### 3.1. 1NF không chỉ là “có khóa chính”

Trong SQL, bạn có thể tạo bảng với `PRIMARY KEY` mà vẫn lặp các nhóm cột `product_1`, `product_2`. Khóa chính giúp **định danh hàng**, nhưng **không sửa cấu trúc nhóm lặp**.

Ngược lại, một bảng chứa các cột đơn trị, mỗi hàng có cùng cấu trúc nhưng thiếu khóa khai báo có thể gây trùng lặp khi vận hành. Vì vậy trong thiết kế thực hành nên có **PK hoặc khóa ứng viên rõ ràng**, nhưng đừng nhầm tiêu chí của 1NF với toàn bộ hệ thống chuẩn hóa và ràng buộc toàn vẹn.

### 3.2. 1NF không tự động loại mọi dư thừa

Một bảng có thể lưu mỗi ô một giá trị nhưng vẫn lặp `customer_name` ở 100 dòng đơn, hoặc lặp `product_name` theo từng dòng mua. Nó có thể thỏa mục tiêu 1NF về cấu trúc nhóm lặp mà vẫn gặp **phụ thuộc hàm, phụ thuộc bộ phận hoặc bắc cầu** cần xem xét ở các dạng chuẩn cao hơn.

Do đó **đạt 1NF là bước đầu, không phải chứng chỉ thiết kế tối ưu**.

## 4. Những dấu hiệu nhóm lặp thường gặp

| Dữ liệu ban đầu | Dấu hiệu | Mô hình thường phù hợp |
|---|---|---|
| `product_1`, `product_2`, `product_3` | Cùng ý nghĩa, khác số thứ tự cột | `orders` và `order_items` |
| `phone_1`, `phone_2`, `phone_3` | Một người có nhiều số điện thoại | `customers` và `customer_phones` |
| `course_1`, `course_2` | Một học viên đăng ký nhiều khóa | `students`, `courses`, `enrollments` |
| `tag_codes='sql,db,backend'` | Nhiều mã trong một chuỗi | `tags` và `post_tags` nếu cần quan hệ độc lập |
| `member_ids='1|3|9'` | Nhiều ID trong một ô | `project_memberships` với FK và ràng buộc |
| `work_day_1`, `work_day_2`... | Tập lịch làm việc có số lượng thay đổi | Bảng `work_schedules` với ngày/giờ/nhân viên |
| `billing_address` và `shipping_address` | Hai **vai trò khác nhau** dù cùng kiểu dữ liệu | Không tự động là nhóm lặp; xét yêu cầu để tách hay giữ |
| `latitude`, `longitude` | Hai thành phần cùng mô tả một tọa độ | Không phải hai bản ghi lặp |
| `first_name`, `last_name` | Hai thuộc tính có ý nghĩa riêng | Không phải nhóm lặp chỉ vì đều là văn bản |

**Không được suy rằng hai cột cùng kiểu hoặc cùng tiền tố luôn là nhóm lặp.** Câu hỏi cần hỏi là: **“Có bao nhiêu giá trị cùng vai trò có thể xuất hiện cho một đối tượng?”** Nếu số lượng ấy có thể tăng tùy ý, thường cần **nhiều hàng**.

## 5. Phân tích lỗi nghiệp vụ của bảng nhóm lặp

### 5.1. Bất thường khi chèn (insertion anomaly)

Thêm dòng thứ tư cho một đơn đang có ba sản phẩm cần **thay schema** hoặc chuyển sang cột chứa danh sách ghép chuỗi. Một sự kiện nghiệp vụ bình thường không nên bắt buộc `ALTER TABLE`.

Nếu form nhận sản phẩm thứ tư nhưng chưa có cột, hệ thống có thể **từ chối đơn hợp lệ** hoặc âm thầm mất dữ liệu.

### 5.2. Bất thường khi cập nhật (update anomaly)

Mỗi vị trí cột cần logic riêng:

```sql
-- Ví dụ thao tác trên schema chưa phù hợp:
UPDATE orders_repeating
SET quantity_2 = 3
WHERE order_code = 'O1001';
```

Nếu có 20 vị trí, câu lệnh ứng dụng phải tìm đúng vị trí sản phẩm. Nếu cùng một sản phẩm xuất hiện hai lần ở hai vị trí, logic phải xác định rõ muốn sửa **dòng nào**.

### 5.3. Bất thường khi xóa (deletion anomaly)

Xóa `product_1` bằng cách đặt nó thành `NULL` có thể để lại `product_2` ở một vị trí trống khó giải thích, trong khi các phần mềm trước đó mặc định dòng 1 luôn tồn tại. Việc dồn vị trí làm thay đổi danh tính dòng và gây sai lệch nếu có bảng khác tham chiếu “dòng số 2”.

### 5.4. Bất thường trong truy vấn

Muốn đếm tổng lượng bán của P002:

```sql
-- Minh họa phức tạp trên bảng có đúng 3 slot cố định:
SELECT
    SUM(
        CASE WHEN product_1 = 'P002' THEN COALESCE(quantity_1, 0) ELSE 0 END
      + CASE WHEN product_2 = 'P002' THEN COALESCE(quantity_2, 0) ELSE 0 END
      + CASE WHEN product_3 = 'P002' THEN COALESCE(quantity_3, 0) ELSE 0 END
    ) AS total_p002
FROM orders_repeating;
```

Mỗi lần thêm slot mới, câu truy vấn này có thể trở thành **sai mà không báo lỗi** vì bỏ qua sản phẩm ở slot mới. Khi đã tách bảng, tổng bán chỉ cần một truy vấn `WHERE product_code = 'P002'`.

## 6. Phân rã thành hai cấp: đơn hàng và dòng hàng

Một đơn hàng là **thực thể cha**; một dòng hàng là **thực thể con**.

- `orders`: mã đơn, khách đặt, thời điểm, trạng thái đơn.
- `order_items`: mã đơn tham chiếu, số dòng, mã sản phẩm, số lượng, giá tại thời điểm mua.
- `products`: danh mục sản phẩm, mã sản phẩm, tên, giá hiện hành.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "referenced by"

    CUSTOMERS {
        text customer_code PK
        text full_name
    }

    ORDERS {
        bigint order_id PK
        text order_code UK
        text customer_code FK
        timestamptz placed_at
        text order_status
    }

    PRODUCTS {
        text product_code PK
        text product_name
        numeric current_price_vnd
    }

    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        text product_code FK
        int quantity
        numeric unit_price_vnd
    }
```

Mối quan hệ:

- Một khách có thể có nhiều đơn; mỗi đơn thuộc một khách.
- Một đơn có thể có nhiều dòng; mỗi dòng thuộc một đơn.
- Một sản phẩm có thể xuất hiện trong nhiều dòng của nhiều đơn; mỗi dòng tham chiếu một sản phẩm.

**Số lượng dòng hàng không làm thay đổi số cột của bảng.** Khi đơn có bốn hoặc bốn trăm dòng, ta thêm bốn hoặc bốn trăm **hàng `order_items`** (theo giới hạn nghiệp vụ và năng lực hệ thống), không thêm cột `product_4` đến `product_400`.

### 6.1. Trước và sau khi tách

**Trước:** Một hàng `orders_repeating`:

```text
O1001 | C001 | P001 | 1 | 450000 | P002 | 2 | 250000 | ...
```

**Sau:**

```text
orders
order_id | order_code | customer_code
---------+------------+--------------
101      | O1001      | C001

order_items
order_id | line_no | product_code | quantity | unit_price_vnd
---------+---------+--------------+----------+---------------
101      | 1       | P001         | 1        | 450000
101      | 2       | P002         | 2        | 250000
```

Giá bán và số lượng thuộc **lần sản phẩm xuất hiện trong đơn**, không phải thuộc tính cố định của `Product`. Vì vậy chúng được chuyển theo dòng sang `order_items`.

### 6.2. Không nhân bản toàn bộ thông tin cha ở mỗi dòng con

Nếu mỗi `order_items` lại chứa `customer_name`, `customer_address`, `placed_at`, thông tin cha sẽ bị lặp và có nguy cơ không nhất quán khi thay đổi. 1NF chủ yếu xử lý **nhóm lặp**, còn việc tách đúng phụ thuộc hàm và bỏ dư thừa thuộc về các bước thiết kế/chuẩn hóa tiếp theo.

Trong ví dụ, giữ `customer_code` ở `orders`. Khi cần tên khách, truy vấn `JOIN customers`. Nếu cần địa chỉ giao hàng **đã chốt tại thời điểm đặt**, có thể lưu snapshot riêng theo nghiệp vụ; không mặc định mọi dữ liệu lặp đều phải xóa vì những dữ liệu lịch sử có ý nghĩa khác với dữ liệu hiện hành.

## 7. Lược đồ PostgreSQL có khóa và ràng buộc

Đây là bộ SQL đầy đủ để thực hành trong một **database thử nghiệm trống**. Nó tập trung minh họa thiết kế sau khi bỏ nhóm lặp, không phải toàn bộ chức năng của một hệ thống thương mại điện tử.

```sql
CREATE TABLE customers (
    customer_code TEXT PRIMARY KEY,
    full_name TEXT NOT NULL
        CHECK (char_length(btrim(full_name)) > 0)
);

CREATE TABLE products (
    product_code TEXT PRIMARY KEY,
    product_name TEXT NOT NULL
        CHECK (char_length(btrim(product_name)) > 0),
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_code TEXT NOT NULL
        REFERENCES customers(customer_code) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    order_status TEXT NOT NULL DEFAULT 'created'
        CHECK (order_status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_code TEXT NOT NULL
        REFERENCES products(product_code) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),

    PRIMARY KEY (order_id, line_no)
);
```

### Vì sao dùng `PRIMARY KEY (order_id, line_no)`?

Vì **mỗi dòng trong một đơn** cần phân biệt. Dòng số 1 của đơn O1001 và dòng số 1 của đơn O1002 là hai bản ghi khác nhau, nên `line_no` đơn lẻ không duy nhất toàn bảng.

Cặp khóa:

- Không cho hai dòng có cùng `line_no` trong cùng đơn.
- Cho phép hai đơn khác nhau cùng có `line_no = 1`.
- Cho phép cùng sản phẩm xuất hiện nhiều dòng trong **cùng một đơn** nếu nghiệp vụ có khuyến mãi, lô hoặc cấu hình khác nhau.

Nếu bài toán yêu cầu mỗi sản phẩm chỉ xuất hiện **một dòng trong từng đơn**, có thể bổ sung:

```sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_item_product_per_order
UNIQUE (order_id, product_code);
```

**Chỉ thêm khi quy tắc thực sự tồn tại.** Việc đưa các phần tử lặp thành hàng không có nghĩa cần gộp mọi lần xuất hiện của cùng sản phẩm; một số sự kiện lặp mang ý nghĩa nghiệp vụ riêng.

### Giá lịch sử và giá hiện tại

`products.current_price_vnd` có thể thay đổi, còn `order_items.unit_price_vnd` là giá tại lần mua. Khi tính tổng đơn lịch sử, dùng **`unit_price_vnd` trên dòng đơn**, không tự lấy giá hiện tại từ bảng sản phẩm. Đây là một ví dụ giữ lại thông tin có vẻ giống nhau nhưng **ngữ nghĩa thời gian khác nhau**.

### Vai trò của FK

`order_items.product_code` được bảo vệ bởi `FOREIGN KEY`, nên không thể tham chiếu một sản phẩm không tồn tại trong bảng `products`. Nếu mã sản phẩm được nhét trong chuỗi `'P001,P002'`, không thể áp dụng FK chuẩn cho **từng phần tử mã** theo cùng cách đơn giản.

`orders.order_id` có chỉ mục khóa chính, và `order_items` có khóa ghép bắt đầu bằng `order_id`; việc truy vấn dòng theo đơn thường có thể tận dụng chỉ mục đó. Tìm các đơn theo `product_code` có thể cần thêm chỉ mục riêng.

## 8. Tạo dữ liệu mẫu sau khi chuẩn hóa

```sql
INSERT INTO customers (customer_code, full_name)
VALUES
    ('C001', 'Lan'),
    ('C002', 'Minh');

INSERT INTO products
    (product_code, product_name, current_price_vnd)
VALUES
    ('P001', 'Bàn phím', 450000),
    ('P002', 'Chuột', 250000),
    ('P003', 'Lót chuột', 150000);

INSERT INTO orders (order_code, customer_code, order_status)
VALUES
    ('O1001', 'C001', 'confirmed'),
    ('O1002', 'C002', 'confirmed'),
    ('O1003', 'C001', 'created');

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT
    o.order_id,
    v.line_no,
    v.product_code,
    v.quantity,
    v.unit_price_vnd
FROM (
    VALUES
        ('O1001', 1, 'P001', 1, 450000::NUMERIC),
        ('O1001', 2, 'P002', 2, 250000::NUMERIC),
        ('O1002', 1, 'P003', 1, 150000::NUMERIC),
        ('O1003', 1, 'P002', 1, 250000::NUMERIC),
        ('O1003', 2, 'P003', 1, 150000::NUMERIC),
        ('O1003', 3, 'P001', 1, 450000::NUMERIC)
) AS v(order_code, line_no, product_code, quantity, unit_price_vnd)
JOIN orders AS o ON o.order_code = v.order_code;
```

Không suy đoán `order_id` mà cơ sở dữ liệu đã sinh. Dùng `order_code` để tra chính xác ID khi nạp các dòng minh họa.

Tổng số dòng đơn là **6**: O1001 có 2, O1002 có 1, O1003 có 3. Từ thời điểm này, thêm một dòng thứ tư vào O1003 **không cần đổi schema**:

```sql
-- Trong thực tế, chỉ thực hiện nếu nghiệp vụ cho phép và số lượng hợp lệ.
INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT order_id, 4, 'P002', 1, 250000
FROM orders
WHERE order_code = 'O1003';
```

Sau câu lệnh bổ sung này, O1003 có **4 dòng**. Các bảng kết quả phía dưới sử dụng **bộ dữ liệu gốc 6 dòng trước thao tác bổ sung**; khi chạy lệnh trên, kết quả tổng hợp sẽ thay đổi.

## 9. Truy vấn trở nên đơn giản hơn sau khi tách bảng

### 9.1. Liệt kê từng dòng của một đơn

```sql
SELECT
    o.order_code,
    oi.line_no,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_code = oi.product_code
WHERE o.order_code = 'O1001'
ORDER BY oi.line_no;
```

| order_code | line_no | product_name | quantity | unit_price_vnd | line_total_vnd |
|---|---:|---|---:|---:|---:|
| O1001 | 1 | Bàn phím | 1 | 450000 | 450000 |
| O1001 | 2 | Chuột | 2 | 250000 | 500000 |

Tổng tiền các dòng của O1001 là **950000 VND**. Mỗi hàng của kết quả tương ứng **một dòng hàng thật** chứ không phải một vị trí cột cố định.

### 9.2. Tổng lượng bán theo sản phẩm

```sql
SELECT
    p.product_code,
    p.product_name,
    COALESCE(SUM(oi.quantity), 0) AS units_in_all_rows
FROM products AS p
LEFT JOIN order_items AS oi
    ON oi.product_code = p.product_code
GROUP BY p.product_code, p.product_name
ORDER BY p.product_code;
```

Với dữ liệu gốc:

| product_code | product_name | units_in_all_rows |
|---|---|---:|
| P001 | Bàn phím | 2 |
| P002 | Chuột | 3 |
| P003 | Lót chuột | 2 |

Vì ví dụ có đơn `O1003` còn trạng thái `created`, truy vấn này đếm **mọi dòng đơn**, chưa phải “đã bán thành công”. Nếu báo cáo chỉ tính đơn `confirmed`, phải nối `orders` và lọc trạng thái theo chính sách kế toán:

```sql
SELECT
    oi.product_code,
    SUM(oi.quantity) AS confirmed_units
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id
WHERE o.order_status = 'confirmed'
GROUP BY oi.product_code
ORDER BY oi.product_code;
```

Kết quả theo dữ liệu gốc: P001 = 1, P002 = 2, P003 = 1. **Chuẩn hóa cấu trúc giúp truy vấn dễ hơn, nhưng truy vấn vẫn phải chọn đúng ý nghĩa nghiệp vụ**.

### 9.3. Tổng tiền của từng đơn

```sql
SELECT
    o.order_code,
    COALESCE(
        SUM(oi.quantity * oi.unit_price_vnd),
        0
    ) AS order_item_total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code
ORDER BY o.order_code;
```

| order_code | order_item_total_vnd |
|---|---:|
| O1001 | 950000 |
| O1002 | 150000 |
| O1003 | 850000 |

Chú ý: O1003 gồm 250000 + 150000 + 450000 = **850000 VND**, chưa gồm thuế/phí và không khẳng định đã thanh toán.

`COALESCE(SUM(...), 0)` ở đây có ý nghĩa hiển thị/tính tổng **các dòng hiện có**. Nhưng đơn không có dòng có được phép tồn tại đến trạng thái nào là **quy tắc riêng** (xem phần 13).

### 9.4. Đếm số dòng và số sản phẩm khác nhau

```sql
SELECT
    o.order_code,
    COUNT(oi.line_no) AS line_count,
    COUNT(DISTINCT oi.product_code) AS distinct_product_count
FROM orders AS o
LEFT JOIN order_items AS oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code
ORDER BY o.order_code;
```

Hai đại lượng **không nhất thiết giống nhau**. Nếu cùng một sản phẩm xuất hiện ở hai dòng vì chương trình khuyến mãi, `line_count = 2` còn `distinct_product_count = 1`.

Không dùng `COUNT(*)` sau `LEFT JOIN` để đếm dòng con khi muốn giữ cả đơn có 0 dòng: một đơn không có dòng vẫn tạo một hàng nối với phần con `NULL`. Dùng `COUNT(oi.line_no)` hoặc khóa con không rỗng.

## 10. Một ô chứa danh sách: vì sao không chỉ tách theo dấu phẩy?

Phương án khác thường gặp:

| order_code | product_codes |
|---|---|
| O1001 | `'P001,P002'` |
| O1002 | `'P003'` |
| O1003 | `'P002,P003,P001'` |

Nó loại bỏ các cột `product_1`, `product_2` nhưng **không làm rõ mối quan hệ**.

Vấn đề:

1. `'P001,P002'` là **một chuỗi**, không phải hai giá trị khóa ngoại.
2. `WHERE product_codes LIKE '%P00%'` có thể khớp sai mã con hoặc đoạn ký tự; phân tách bằng dấu phẩy không có ràng buộc hệ quản trị cho từng mã.
3. Nếu mã được phép chứa dấu phẩy, không thể tách lại không nhập nhằng nếu thiếu quy tắc escape.
4. Số lượng và đơn giá của từng sản phẩm sẽ lưu ở đâu, và làm sao ghép đúng phần tử cùng vị trí?
5. Khi một phần tử bị xóa/sửa, thường phải đọc và viết lại cả chuỗi, dễ đè dữ liệu khi ghi đồng thời.

**Chuyển `product_1, product_2` thành một danh sách trong `TEXT` không giải quyết bài toán mô hình hóa**; nó chỉ che nhóm lặp bên trong một ô.

### 10.1. Một danh sách có thể vô hại trong trường hợp khác

Ví dụ `notes = 'Giao cổng B, gọi trước 15 phút'` có dấu phẩy nhưng là **một ghi chú** của đơn hàng; không phải danh sách các khóa/quan hệ cần kiểm tra độc lập. Không nên tách ghi chú thành bảng con chỉ vì thấy dấu phẩy.

Nếu trường là một **cấu trúc duy nhất** như tọa độ địa lý, bản đồ thông số hoặc tài liệu JSON cần được xử lý nguyên khối, có thể có lý do hợp lệ để lưu kiểu phức hợp. Tiêu chí là **từng phần tử có phải thực thể/quan hệ cần được cập nhật, ràng buộc và truy vấn riêng hay không**.

## 11. Hai nhóm lặp độc lập: điện thoại và địa chỉ

Giả sử một khách có **hai số điện thoại** và **ba địa chỉ**, mỗi nhóm có vòng đời riêng.

Thiết kế không hợp lý:

```text
customers
customer_code | phone_1    | phone_2    | address_1 | address_2 | address_3
--------------+------------+------------+-----------+-----------+----------
C001          | 0901...    | 0902...    | A         | B         | C
```

Không nên tạo một bảng con `customer_contacts` với tất cả tổ hợp số điện thoại–địa chỉ nếu nghiệp vụ **không xác nhận mỗi điện thoại gắn với một địa chỉ**. Hai nhóm đa trị **độc lập** có 2 × 3 = 6 cặp kết hợp; việc lưu sáu hàng vì phép nhân đó sẽ tạo ra dữ liệu quan hệ không có thật.

Nên tách theo **hai quan hệ một–nhiều độc lập**:

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_PHONES : "has phones"
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : "has addresses"

    CUSTOMERS {
        text customer_code PK
        text full_name
    }
    CUSTOMER_PHONES {
        bigint phone_id PK
        text customer_code FK
        text phone_e164
        boolean is_primary
    }
    CUSTOMER_ADDRESSES {
        bigint address_id PK
        text customer_code FK
        text address_text
        text address_role
    }
```

SQL minh họa:

```sql
CREATE TABLE customer_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL
        REFERENCES customers(customer_code) ON DELETE RESTRICT,
    phone_e164 TEXT NOT NULL
        CHECK (char_length(phone_e164) > 0),
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (customer_code, phone_e164)
);

CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL
        REFERENCES customers(customer_code) ON DELETE RESTRICT,
    address_text TEXT NOT NULL
        CHECK (char_length(btrim(address_text)) > 0),
    address_role TEXT NOT NULL
        CHECK (address_role IN ('shipping', 'billing', 'other'))
);
```

Mỗi bảng có **một loại bản ghi** và một quy tắc tồn tại riêng. Mỗi khách có thể có 0..N điện thoại và 0..N địa chỉ.

Nếu nghiệp vụ yêu cầu **tối đa một số điện thoại chính mỗi khách**, một unique partial index PostgreSQL có thể giúp:

```sql
CREATE UNIQUE INDEX uq_primary_phone_per_customer
ON customer_phones(customer_code)
WHERE is_primary = TRUE;
```

Điều này chặn **hai số chính**, nhưng **không tự buộc mỗi khách phải có một số chính**. Quy tắc ít nhất một số chính, nếu cần, phải được thực thi thêm trong quy trình/giao dịch hoặc cơ chế nâng cao.

### 11.1. Cảnh giác khi JOIN hai bảng con

Nếu khách C001 có 2 số và 3 địa chỉ:

```sql
SELECT c.customer_code, p.phone_e164, a.address_text
FROM customers AS c
LEFT JOIN customer_phones AS p
    ON p.customer_code = c.customer_code
LEFT JOIN customer_addresses AS a
    ON a.customer_code = c.customer_code
WHERE c.customer_code = 'C001';
```

Tập kết quả có thể gồm **6 hàng** do mỗi số kết hợp mỗi địa chỉ, dù không có “6 liên hệ” thật. Đây là **kết quả JOIN của hai quan hệ 1:N**, không có nghĩa schema sau tách sai.

Khi chỉ cần đếm số điện thoại và địa chỉ, tổng hợp **riêng từng bảng con** rồi nối kết quả:

```sql
WITH phone_counts AS (
    SELECT customer_code, COUNT(*) AS phone_count
    FROM customer_phones
    GROUP BY customer_code
),
address_counts AS (
    SELECT customer_code, COUNT(*) AS address_count
    FROM customer_addresses
    GROUP BY customer_code
)
SELECT
    c.customer_code,
    COALESCE(p.phone_count, 0) AS phone_count,
    COALESCE(a.address_count, 0) AS address_count
FROM customers AS c
LEFT JOIN phone_counts AS p
    ON p.customer_code = c.customer_code
LEFT JOIN address_counts AS a
    ON a.customer_code = c.customer_code
ORDER BY c.customer_code;
```

Đó là một lợi ích quan trọng của việc tách đúng **nhóm lặp độc lập**: dữ liệu được ghi thành quan hệ có nghĩa, còn truy vấn phải giữ đúng cấp hạt (grain) khi tổng hợp.

## 12. Từ thuộc tính đa trị tới quan hệ nhiều–nhiều

Không phải mọi thuộc tính đa trị đều trở thành bảng con chỉ có một FK. Xét một học viên có thể đăng ký nhiều khóa học, và mỗi khóa có nhiều học viên.

Nếu lưu `student.course_1`, `course_2`..., sẽ mắc nhóm lặp. Nhưng khi tách thành bảng `enrollments`, ta còn có **hai đầu quan hệ**, mỗi đầu là một thực thể độc lập:

```sql
-- Giả định students và courses đã tồn tại, có PK như khai báo.
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (student_id, course_id)
);
```

Trong trường hợp một học viên có thể đăng ký lại cùng khóa học ở **học kỳ khác nhau**, khóa `(student_id, course_id)` sẽ quá chặt; cần thêm `term_id` hoặc định danh một lần enrollment và ràng buộc phù hợp.

**Bài học:** Loại bỏ nhóm lặp dẫn tới việc xác định đúng **các thực thể và quan hệ**, không chỉ “đẩy mọi thứ sang một bảng có hậu tố `_items`”.

## 13. Bảo vệ những ràng buộc mà 1NF chưa tự làm được

Đạt 1NF giúp có chỗ rõ ràng để đặt PK/FK/CHECK, nhưng **không tự viết các ràng buộc thay bạn**.

### 13.1. Không có dòng hàng mồ côi

Với `order_items.order_id REFERENCES orders(order_id)`, không thể tạo một dòng có mã đơn không tồn tại. Với `product_code REFERENCES products(product_code)`, không thể gán mã sản phẩm không có trong danh mục.

### 13.2. Số lượng và giá hợp lệ

`quantity INTEGER NOT NULL CHECK (quantity > 0)` loại số lượng âm, 0 hoặc `NULL`. `unit_price_vnd NUMERIC(14,0) NOT NULL CHECK (unit_price_vnd >= 0)` bảo đảm miền giá không âm **sau khi số được chuyển vào kiểu cột**.

Nếu ứng dụng cấm nhập tiền có phần lẻ ngay từ đầu, cần kiểm tra **trước khi ép** sang `NUMERIC(14,0)`, vì PostgreSQL có thể làm tròn phần lẻ khi gán vào scale 0.

### 13.3. Đơn hàng bắt buộc có ít nhất một dòng?

`FOREIGN KEY` từ `order_items` sang `orders` chỉ nói: **“nếu có dòng thì phải có đơn”**. Nó **không buộc một đơn phải có ít nhất một dòng**.

Nhiều hệ thống cần cho phép đơn `created` có 0 dòng để khách sửa giỏ. Khi chuyển sang `confirmed` có thể yêu cầu ≥1 dòng, giá và tồn kho hợp lệ. Đây là **bất biến liên bảng hoặc liên giao dịch**, cần quy trình xác nhận trong transaction và chiến lược khóa/mức cô lập phù hợp, hoặc cơ chế DBMS nâng cao. Không nên cho rằng `PRIMARY KEY` + `FOREIGN KEY` đã giải quyết hết.

### 13.4. Tồn kho và giao dịch

Tách `order_items` giúp dòng nào cũng có số lượng, nhưng không tự bảo đảm tổng số lượng đặt không vượt tồn. Hai người có thể đồng thời đặt cùng sản phẩm. Cần thiết kế **transaction, cập nhật tồn nguyên tử và chính sách dự trữ hàng** để bảo vệ tính nhất quán.

Chuẩn hóa là nền tảng mô hình; **truy cập đồng thời** là lớp vấn đề khác.

## 14. Chuyển đổi dữ liệu cũ có cột `product_1`, `product_2`

Một ví dụ thực hành giúp thấy quy trình **đưa nhóm cột lặp thành hàng con**. Để tự chạy thử, hãy thực hiện từ đầu trên database học tập đã có bốn bảng ở phần 7; đoạn dưới tạo bảng dữ liệu cũ độc lập.

### 14.1. Bảng nguồn cố định hai slot

```sql
CREATE TABLE legacy_orders_two_slots (
    order_code TEXT PRIMARY KEY,
    customer_code TEXT NOT NULL,
    product_1 TEXT,
    quantity_1 INTEGER,
    price_1_vnd NUMERIC(14,0),
    product_2 TEXT,
    quantity_2 INTEGER,
    price_2_vnd NUMERIC(14,0)
);

INSERT INTO legacy_orders_two_slots
    (order_code, customer_code,
     product_1, quantity_1, price_1_vnd,
     product_2, quantity_2, price_2_vnd)
VALUES
    ('L2001', 'C001', 'P001', 1, 450000, 'P002', 2, 250000),
    ('L2002', 'C002', 'P003', 1, 150000, NULL, NULL, NULL);
```

Để **tối thiểu hóa nguy cơ mất dữ liệu**, cần kiểm tra bất biến nguồn trước khi tách:

- Trong mỗi slot, **hoặc cả mã, số lượng, đơn giá đều hiện diện, hoặc cả ba đều thiếu**.
- Số lượng dương, giá không âm.
- Mã sản phẩm tồn tại trong danh mục.
- `order_code` hợp lệ, không trùng với dữ liệu đơn mục tiêu.
- Thứ tự slot mang ý nghĩa gì? Nếu người dùng muốn giữ thứ tự hiển thị, phải lưu `line_no`.

### 14.2. Tìm nhóm thiếu không đồng bộ

```sql
SELECT order_code
FROM legacy_orders_two_slots
WHERE
    (
        (product_1 IS NULL OR quantity_1 IS NULL OR price_1_vnd IS NULL)
        AND
        (product_1 IS NOT NULL OR quantity_1 IS NOT NULL OR price_1_vnd IS NOT NULL)
    )
    OR
    (
        (product_2 IS NULL OR quantity_2 IS NULL OR price_2_vnd IS NULL)
        AND
        (product_2 IS NOT NULL OR quantity_2 IS NOT NULL OR price_2_vnd IS NOT NULL)
    );
```

Truy vấn kiểm tra trường hợp **một phần trong bộ ba bị thiếu**. Với hai hàng mẫu, không có kết quả. Nếu cột mã có chuỗi rỗng hoặc toàn khoảng trắng, cần kiểm tra bổ sung theo hợp đồng mã. Mỗi slot còn cần kiểm tra `quantity > 0`, giá không âm và tham chiếu tới danh mục.

Vì biểu thức lặp giống nhau, trong hệ thống thật nên xây **bộ quy tắc import** đủ rõ và tạo kiểm thử tự động, thay vì sửa thủ công từng hàng khi phát hiện sai.

### 14.3. Nạp dữ liệu cha, rồi chuyển slot thành hàng

**Không tự chạy nếu bảng `orders` đã chứa các `order_code` này.** Ở ví dụ, `L2001` và `L2002` chưa tồn tại.

```sql
BEGIN;

INSERT INTO orders (order_code, customer_code, order_status)
SELECT order_code, customer_code, 'created'
FROM legacy_orders_two_slots;

INSERT INTO order_items
    (order_id, line_no, product_code, quantity, unit_price_vnd)
SELECT
    o.order_id,
    slot.line_no,
    slot.product_code,
    slot.quantity,
    slot.price_vnd
FROM legacy_orders_two_slots AS l
JOIN orders AS o ON o.order_code = l.order_code
CROSS JOIN LATERAL (
    VALUES
        (1, l.product_1, l.quantity_1, l.price_1_vnd),
        (2, l.product_2, l.quantity_2, l.price_2_vnd)
) AS slot(line_no, product_code, quantity, price_vnd)
WHERE slot.product_code IS NOT NULL;

COMMIT;
```

`CROSS JOIN LATERAL` cho phép tạo **hai hàng ứng viên** từ hai nhóm cột của từng đơn, sau đó `WHERE slot.product_code IS NOT NULL` chỉ giữ các slot có sản phẩm. Trên nguồn đã được xác thực đồng bộ, giá và số lượng tương ứng đi theo đúng slot.

**Không chạy lệnh nạp trước khi kiểm tra dữ liệu nguồn.** Nếu nguồn có `product_2` nhưng `quantity_2 IS NULL`, câu `INSERT` vào bảng đích sẽ bị `NOT NULL` từ chối; trong transaction trên, toàn bộ thao tác có thể rollback. Nếu nguồn có giá sai mà vẫn hợp lệ kiểu, FK/CHECK không tự biết giá ban đầu đúng hay sai. Cần đối soát với hệ thống gốc.

### 14.4. Kiểm tra số dòng trước và sau

Đếm số slot có mã sản phẩm:

```sql
SELECT
    SUM(
        (CASE WHEN product_1 IS NOT NULL THEN 1 ELSE 0 END)
      + (CASE WHEN product_2 IS NOT NULL THEN 1 ELSE 0 END)
    ) AS source_line_count
FROM legacy_orders_two_slots;
```

Kết quả nguồn mẫu là **3** dòng hàng (L2001 có 2, L2002 có 1).

Kiểm tra số dòng đã nạp:

```sql
SELECT COUNT(*) AS imported_line_count
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id
WHERE o.order_code IN ('L2001', 'L2002');
```

Kết quả kỳ vọng cũng là **3**.

Cần đối soát thêm **số lượng từng sản phẩm, tổng tiền từng đơn, mã sản phẩm, thứ tự dòng** và bản ghi lỗi. Hai tập cùng có 3 dòng **chưa chắc đã tương đương về dữ liệu**.

### 14.5. Khi nào không dùng `LATERAL VALUES`?

Cách này thích hợp với **số slot cố định của nguồn legacy**. Nó là công cụ **chuyển đổi một lần**, không phải lời khuyên giữ schema nguồn lặp lâu dài. Nếu nguồn là CSV có dấu phân tách, JSON array, dữ liệu sự kiện hoặc XML, chọn parser phù hợp với **định dạng và escape** của nguồn.

Không dùng `string_to_array` một cách tùy tiện nếu mã sản phẩm hoặc dữ liệu tự do có thể chứa dấu phân cách; không “zip” hai danh sách mã và số lượng theo vị trí khi chúng có thể có độ dài khác nhau. Nếu JSON array chứa từng object đầy đủ `{product_code, quantity, unit_price}`, có thể parse từng object có kiểm tra schema/loại giá trị rồi nạp thành hàng.

## 15. Thực tế với JSON, ARRAY và tài liệu phi quan hệ

Nhiều người diễn giải 1NF thành “cấm mọi array/JSON trong cơ sở dữ liệu”. Cách hiểu đó **quá cứng nhắc** nếu không nói rõ mô hình và mục đích.

### 15.1. Khi nào nên ưu tiên bảng con quan hệ?

Nếu từng phần tử:

- Cần được tham chiếu bởi **FK** hoặc bản ghi khác;
- Có định danh, số lượng, trạng thái hay vòng đời riêng;
- Được cập nhật/xóa độc lập trong transaction;
- Được lọc, nhóm, tổng hợp, nối thường xuyên;
- Cần `UNIQUE`, `CHECK` hoặc quy tắc không trùng theo phạm vi;

thì **bảng con có một hàng cho mỗi phần tử** thường là lựa chọn rõ ràng và dễ bảo vệ tính toàn vẹn.

### 15.2. Khi nào JSON/ARRAY có thể hợp lý?

- Dữ liệu **bán cấu trúc** có cấu trúc biến thiên theo loại sản phẩm, không được tham chiếu độc lập từ nhiều bảng.
- Danh sách metadata nhỏ được **đọc/ghi như một khối** và không có quy tắc FK riêng.
- Tài liệu sự kiện **nguyên bản** được lưu trong vùng staging/audit để giữ bằng chứng.
- Trong document database, một đơn có thể **nhúng các dòng đơn** khi vòng đời và truy vấn gắn chặt với tài liệu đơn; lúc đó phải thiết kế tính nhất quán, chỉ mục và cập nhật theo khả năng hệ thống.

Ví dụ PostgreSQL:

```sql
-- Có thể phù hợp cho thông số linh hoạt của sản phẩm
-- nếu không dùng JSON để che các khóa quan hệ quan trọng.
ALTER TABLE products
ADD COLUMN specifications JSONB NOT NULL DEFAULT '{}'::JSONB
CHECK (jsonb_typeof(specifications) = 'object');
```

Không nên lấy ví dụ trên để suy ra “mọi JSONB luôn tốt” hoặc “mọi JSONB luôn không đạt 1NF”. Cần phân biệt **một giá trị tài liệu** với **một tập phần tử nghiệp vụ đòi hỏi quan hệ độc lập**.

### 15.3. Thiết kế quan hệ và vật lý không nhất thiết giống nhau

Một hệ thống có thể giữ nguồn chuẩn hóa ở PostgreSQL, nhưng xây **read model** denormalized trong cache/search index để đọc nhanh. Quy tắc chính: có một nguồn dữ liệu có thẩm quyền, cơ chế đồng bộ, và không cho bản sao tiện lợi làm thay đổi ngữ nghĩa nghiệp vụ của dữ liệu.

Chuẩn hóa trong mô hình giao dịch và denormalization có chủ đích ở lớp đọc là hai quyết định có thể **cùng tồn tại**.

## 16. 1NF khác gì 2NF và 3NF?

Bài này chỉ đi sâu vào **1NF**, nhưng người học cần tránh đồng nhất toàn bộ chuẩn hóa với việc tách nhóm lặp.

| Dạng chuẩn | Vấn đề trọng tâm ở mức nhập môn | Ví dụ gợi ý |
|---|---|---|
| **1NF** | Loại bỏ nhóm lặp/quan hệ lồng; mô hình hóa từng phần tử thành hàng có miền và quan hệ rõ | `product_1, product_2` → `order_items` |
| **2NF** | Trong lược đồ đã đạt 1NF, các thuộc tính không thuộc khóa không phụ thuộc vào **một phần thích hợp** của khóa ứng viên ghép | Trong bảng có khóa `(order_id, line_no)`, `order_date` chỉ phụ thuộc `order_id` nên nên ở `orders` |
| **3NF** | Hạn chế phụ thuộc bắc cầu không phù hợp giữa các thuộc tính, theo định nghĩa dựa trên khóa/phụ thuộc hàm | `customer_code → customer_name` đặt ở bảng khách; không lặp tên khách ở mọi đơn chỉ để làm nguồn chuẩn |

Định nghĩa nghiêm ngặt của 2NF/3NF dựa trên **phụ thuộc hàm, thuộc tính thuộc khóa (prime attributes) và khóa ứng viên**; bảng trên là cách nhớ nhanh, không phải thay thế đầy đủ cho định nghĩa hình thức.

**Ví dụ minh họa:** Một bảng `order_items(order_id, line_no, product_code, quantity, order_date)` không có nhóm lặp trong một ô. Nhưng `order_date` phụ thuộc vào `order_id`, không phụ thuộc đủ `(order_id, line_no)`. Đó là một câu hỏi 2NF (giả định khóa ứng viên duy nhất như đã chọn), dù bảng nhìn bề ngoài đã “mỗi ô một giá trị”.

1NF giải quyết cách biểu diễn **tập phần tử**, trong khi các dạng chuẩn cao hơn giúp phân tích **phụ thuộc và dư thừa**.

## 17. Hiệu năng, chỉ mục và chi phí khi tách bảng

Tách bảng thường tăng số phép `JOIN` khi lấy toàn bộ một đơn cùng dòng, nhưng đổi lại:

- Số lượng dòng tăng bằng **thêm hàng**, không cần sửa schema.
- Mỗi hàng nhỏ hơn và chỉ chứa các cột có ý nghĩa đối với loại bản ghi đó.
- Có thể xây chỉ mục trên `order_items.product_code` để tìm theo sản phẩm.
- Có thể dùng FK/UNIQUE/CHECK ở cấp một dòng, cải thiện chất lượng dữ liệu.
- Có thể tính `SUM(quantity)`, `COUNT(*)`, `GROUP BY product_code` trực tiếp trên tập dòng.
- Có thể cập nhật **một dòng đơn**, thay vì điều chỉnh nhiều slot.

Ví dụ:

```sql
CREATE INDEX idx_order_items_product
ON order_items(product_code);
```

PostgreSQL tạo chỉ mục cho PK/UNIQUE, nhưng **FK ở bảng con không tự động tạo chỉ mục riêng** cho cột tham chiếu. Chỉ mục `order_items(product_code)` có thể hữu ích khi hỏi “sản phẩm P002 xuất hiện ở những đơn nào?”, nhưng vẫn cần đo kế hoạch thực thi trên dữ liệu thực.

### 17.1. Không phải cứ ít JOIN là thiết kế tốt hơn

Một bảng “siêu rộng” có thể giảm số phép JOIN trong một màn hình, nhưng gây khó khăn cho mọi thao tác cập nhật, mở rộng và ràng buộc. Ngược lại, tách quá nhiều bảng chỉ vì “muốn chuẩn hóa tối đa” có thể làm truy vấn phức tạp không cần thiết.

Quy trình hợp lý:

1. Thiết kế **mô hình logic đúng ý nghĩa** và ràng buộc.
2. Xác định **dạng truy vấn, khối lượng ghi/đọc, tính nhất quán**.
3. Đo hiệu năng và chọn chỉ mục.
4. Nếu cần, tạo view, materialized view, cache hoặc mô hình đọc chuyên dụng.
5. Giữ rõ nguồn có thẩm quyền và quy tắc đồng bộ.

### 17.2. Đừng nhân dữ liệu khi nối nhiều bảng con

Một đơn có 3 dòng hàng và 2 bản ghi thanh toán sẽ tạo **6 hàng** nếu nối cả hai quan hệ 1:N trực tiếp mà không tổng hợp trước. Khi cần cả tổng hàng và tổng thanh toán, tính riêng theo `order_id` trong từng bảng rồi mới nối. Đây là lỗi truy vấn thường xuất hiện **sau khi** mô hình đã được tách đúng, không phải lý do để quay về nhóm cột lặp.

## 18. Một quy trình thiết kế 1NF có thể áp dụng lại

Khi nhận bảng dữ liệu từ spreadsheet, API hoặc hệ thống cũ, hãy làm theo các bước:

1. **Xác định hạt dữ liệu (grain):** một hàng hiện tại biểu diễn **một khách, một đơn, một dòng sản phẩm hay một sự kiện**?
2. **Liệt kê tất cả nhóm lặp:** tên cột có hậu tố số, danh sách phân tách, mảng phần tử có cấu trúc giống nhau, các bộ thuộc tính lặp.
3. **Gọi tên đơn vị bên trong:** một `OrderItem`, `CustomerPhone`, `Enrollment`, `Assignment` hay `PaymentAttempt`?
4. **Xác định lực lượng quan hệ:** 1:1, 1:N, N:M; mỗi bên có bắt buộc tồn tại không?
5. **Phân bổ thuộc tính:** trường nào thuộc cha, con, hay sự kiện liên kết; loại bỏ phép gán nhầm đơn giá lịch sử cho sản phẩm hiện tại.
6. **Chọn PK và FK:** bảng con cần định danh gì; số thứ tự có ý nghĩa không; có thể có trùng cùng sản phẩm trong một đơn không?
7. **Đặt ràng buộc:** `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, miền kiểu dữ liệu phù hợp.
8. **Migrate có kiểm soát:** giữ nguồn, kiểm tra các bộ thiếu một phần, chuyển mỗi nhóm thành một hàng con, đối soát đếm/tổng.
9. **Kiểm thử truy vấn:** ít nhất một, nhiều, không có con; giá trị trùng; trường hợp lỗi FK; kết quả tổng hợp và JOIN.
10. **Kiểm tra giao dịch:** một thao tác tạo đơn có các dòng phải ghi nguyên tử theo yêu cầu; kiểm soát xác nhận đơn, tồn kho và tranh chấp.
11. **Đánh giá vận hành:** chỉ mục FK, tốc độ đọc, đồng bộ hệ thống phụ và các kế hoạch thay đổi schema sau này.

```mermaid
flowchart TD
    A["Một hàng có nhiều giá trị cùng vai trò?"] -->|Không| B["Xác nhận miền, khóa và quy tắc khác"]
    A -->|Có| C["Xác định phần tử nghiệp vụ lặp"]
    C --> D{"Phần tử là thực thể / liên kết độc lập?"}
    D -->|Có| E["Tạo bảng con hoặc bảng liên kết"]
    D -->|Chưa rõ| F["Làm rõ cách đọc, sửa, ràng buộc và vòng đời"]
    F --> D
    E --> G["Định nghĩa PK, FK, miền, CHECK, UNIQUE"]
    G --> H["Chuyển dữ liệu: một phần tử → một hàng"]
    H --> I["Đối soát dữ liệu và kiểm thử SQL"]
    I --> J["Đánh giá chỉ mục, transaction và vận hành"]
```

## 19. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Dùng `product_1, product_2, product_3` như schema cuối cùng | Số dòng bị giới hạn; thêm cột liên tục | Bảng `order_items`: mỗi phần tử là một hàng |
| Đưa nhiều ID vào một `TEXT` phân tách bởi dấu phẩy | Khó FK, tìm kiếm, sửa từng phần tử và kiểm tra trùng | Bảng liên kết với FK và khóa |
| Chỉ tách chuỗi ra nhiều cột mà không tạo bảng con | Vẫn có nhóm lặp, số slot cố định | Tách thành nhiều **hàng** có cùng schema |
| Đưa `quantity` của dòng đơn vào `products` | Gộp số lượng của các lần mua khác nhau | `quantity` thuộc `order_items` |
| Lấy `current_price` để tính đơn lịch sử | Sai giá đã chốt tại thời điểm mua | Lưu `unit_price_vnd` tại dòng đơn |
| Gắn `UNIQUE(order_id, product_code)` không xét nghiệp vụ | Cấm cùng sản phẩm nhiều dòng dù hợp lệ | Chọn khóa theo định nghĩa dòng thật |
| Tạo `order_items` mà không có FK tới sản phẩm | Dòng mồ côi hoặc mã không tồn tại | `FOREIGN KEY` và kiểm soát nguồn |
| Dùng `COUNT(*)` sau `LEFT JOIN` để đếm con | Đơn không có dòng có thể bị đếm 1 | `COUNT(child_pk)` |
| Nối hai tập con đa trị rồi cộng tiền trực tiếp | Nhân số tiền lên do tổ hợp hàng | Tổng hợp từng bảng con trước khi JOIN |
| Tự động tách mọi chuỗi có dấu phẩy | Chia sai ghi chú hoặc tên nguyên khối | Xác định miền và ý nghĩa nghiệp vụ |
| Khẳng định mọi JSON/ARRAY đều “vi phạm 1NF” | Đánh đồng cấu trúc tài liệu với quan hệ lồng | Xét đơn vị thao tác và ràng buộc cần có |
| Cho rằng đạt 1NF tức đạt 2NF/3NF | Còn phụ thuộc bộ phận, bắc cầu, dữ liệu dư thừa | Phân tích phụ thuộc hàm tiếp ở dạng chuẩn cao hơn |
| Migrate mà không kiểm tra slot thiếu số lượng/giá | Mất dữ liệu, tạo dòng sai hoặc rollback | Validate trước, chuyển trong transaction, đối soát |
| Giữ nguồn nhóm lặp trên production vì “JOIN chậm” mà chưa đo | Nợ kỹ thuật và lỗi dữ liệu lâu dài | Đo truy vấn/chỉ mục; denormalize có chủ đích ở lớp đọc khi cần |

## 20. Bài tập thực hành kèm đáp án

### Bài 1 — Nhận diện nhóm lặp

Một bảng `customers` có `phone_1`, `phone_2`, `phone_3`, đều cùng ý nghĩa “số điện thoại liên hệ”. Vấn đề thiết kế là gì?

**Đáp án:** Đó là nhóm thuộc tính lặp có số slot cố định. Nên mô hình hóa thành bảng `customer_phones` với một hàng cho mỗi số, khóa ngoại tới `customers` và ràng buộc/nhãn như `phone_type`, `is_primary` nếu cần.

### Bài 2 — Hai cột giống kiểu có phải nhóm lặp?

`billing_address` và `shipping_address` đều là `TEXT`. Có bắt buộc tách thành bảng con chỉ vì hai trường đều chứa địa chỉ không?

**Đáp án:** Không. Chúng có **vai trò nghiệp vụ khác nhau**, không tự động là nhóm lặp. Tách hay không còn tùy khả năng một khách có nhiều địa chỉ, vòng đời, truy vấn, quyền và nhu cầu giữ snapshot lịch sử.

### Bài 3 — Đơn có bốn sản phẩm

Bảng cũ chỉ có `product_1` đến `product_3`. Khi đơn có bốn sản phẩm, cách sửa đúng về mô hình là gì?

**Đáp án:** Tạo bảng `order_items` với một hàng cho mỗi dòng; số lượng phần tử tăng bằng **thêm hàng**, không thêm cột `product_4`.

### Bài 4 — Một giá trị chuỗi hay nhiều quan hệ?

Trường `note = 'Gọi trước, giao sau 18h'` có dấu phẩy. Có cần tách vì vi phạm 1NF?

**Đáp án:** Không, nếu `note` có ý nghĩa là **một ghi chú văn bản**. Phân tách bằng ký tự không phải tiêu chí đủ để phát hiện nhóm lặp.

### Bài 5 — Khóa dòng đơn

Vì sao `PRIMARY KEY(order_id, line_no)` phù hợp nếu mỗi đơn có dòng `1`, `2`, nhưng đơn khác cũng có dòng `1`?

**Đáp án:** `line_no` chỉ duy nhất **trong một đơn**, nên cặp `(order_id, line_no)` định danh đúng một dòng. Không dùng `PRIMARY KEY(line_no)` toàn bảng.

### Bài 6 — Quan hệ N:M

Học viên có nhiều khóa học; mỗi khóa học có nhiều học viên. Sau khi bỏ `course_1`, `course_2`, cần bảng nào?

**Đáp án:** Bảng liên kết `enrollments(student_id, course_id, ...)` với hai FK; khóa ghép phù hợp nếu chỉ có một ghi danh mỗi cặp. Nếu có nhiều kỳ, thêm chiều kỳ hoặc ID cho một lần ghi danh.

### Bài 7 — Truy vấn sau khi tách

Viết SQL tính số lượng bán theo `product_code` từ bảng `order_items`.

**Đáp án:**

```sql
SELECT product_code, SUM(quantity) AS units
FROM order_items
GROUP BY product_code
ORDER BY product_code;
```

Nếu chỉ tính đơn đã `confirmed`, cần JOIN `orders` và lọc đúng trạng thái.

### Bài 8 — Tổng tiền O1001

O1001 có P001 × 1 giá 450000 và P002 × 2 giá 250000. Tổng tiền hàng của đơn là bao nhiêu?

**Đáp án:** `1 × 450000 + 2 × 250000 = 950000` VND, chưa tính thuế/phí. Sử dụng giá ở `order_items`.

### Bài 9 — Hai nhóm đa trị độc lập

Một khách có 3 số điện thoại và 2 địa chỉ không phụ thuộc nhau. Có nên lưu 6 hàng kết hợp mỗi số với mỗi địa chỉ không?

**Đáp án:** Không. Nếu không có quan hệ “mỗi số gắn với địa chỉ”, sáu tổ hợp là dữ liệu nhân tạo. Tách `customer_phones` và `customer_addresses` thành hai quan hệ 1:N độc lập; khi JOIN cả hai phải chú ý nhân hàng.

### Bài 10 — Đơn có 0 dòng

`order_items.order_id REFERENCES orders(order_id)` có bảo đảm mọi đơn phải có ≥1 dòng không?

**Đáp án:** Không. FK chỉ bảo đảm **dòng đã tồn tại** tham chiếu đúng đơn. Khi xác nhận đơn, cần kiểm tra tối thiểu một dòng trong transaction hoặc cơ chế ràng buộc nâng cao theo nghiệp vụ.

### Bài 11 — Một ô JSON chứa danh sách sản phẩm

Lưu tất cả dòng đơn vào `items JSONB` có tự động đúng hay tự động sai vì 1NF không?

**Đáp án:** Không thể kết luận chỉ từ tên kiểu. Cần xét **mô hình và các bất biến**. Nếu cần FK từng sản phẩm, cập nhật từng dòng, kiểm soát số lượng/trạng thái độc lập và báo cáo SQL thường xuyên, bảng `order_items` rõ ràng và mạnh hơn. JSONB có thể hợp lý cho dữ liệu tài liệu/metadata hoặc trong mô hình đọc có chủ đích.

### Bài 12 — 1NF hay 2NF?

Một bảng đã có một hàng cho mỗi dòng đơn với khóa `(order_id, line_no)`, nhưng vẫn lưu `order_date` lặp trên từng dòng, trong khi `order_date` chỉ phụ thuộc vào `order_id`. Vấn đề chủ yếu thuộc dạng chuẩn nào?

**Đáp án:** Đây là trường hợp điển hình về **phụ thuộc bộ phận của thuộc tính không khóa** và thuộc phạm vi phân tích **2NF**, không phải lỗi nhóm lặp của 1NF.

### Bài 13 — Migration thiếu dữ liệu

Slot thứ hai của một đơn có `product_2 = 'P003'` nhưng `quantity_2 IS NULL`. Có nên bỏ slot đó vì chỉ muốn nạp những hàng không thiếu mã không?

**Đáp án:** Không. Đây là **dữ liệu nguồn không nhất quán**, cần báo lỗi/đối chiếu, không được âm thầm mất một dòng sản phẩm. Xác thực bộ ba mã–số lượng–giá trước khi chuyển, và chỉ nạp khi đáp ứng hợp đồng hoặc có quyết định xử lý rõ ràng.

### Bài 14 — Đếm sai sau JOIN

Một đơn có 3 dòng hàng và 2 lần thử thanh toán. Nếu JOIN hai bảng con theo đơn, tối đa có bao nhiêu cặp dòng xuất hiện cho đơn đó nếu mọi hàng đều khớp?

**Đáp án:** **6 hàng (3 × 2)**. Không cộng tổng dòng hàng trực tiếp trên kết quả đã nhân; tính tổng riêng `order_items` trước khi JOIN bảng thanh toán.

### Bài 15 — Phân biệt lỗi schema và lỗi truy vấn

Bảng `order_items` được thiết kế đúng với PK/FK, nhưng truy vấn doanh thu vẫn cộng các đơn `created` như đã thanh toán. Đây có phải lỗi 1NF không?

**Đáp án:** Không. Schema có thể đúng 1NF nhưng báo cáo **sai điều kiện nghiệp vụ**. Cần định nghĩa doanh thu (đơn confirmed, đã thanh toán, đã hoàn tất, xử lý hoàn tiền...) rồi lọc/truy vấn theo chính sách thích hợp.

## 21. Checklist đánh giá 1NF cho một bảng

Hãy kiểm tra mỗi bảng bằng các câu hỏi:

1. **Một hàng biểu diễn chính xác một đơn vị gì?** Khách, đơn, dòng đơn, số điện thoại, kỳ tham gia hay sự kiện?
2. **Có nhóm cột cùng vai trò được đánh số `_1, _2, _3` không?**
3. **Có ô nào chứa danh sách các mã/ID cần tra cứu hoặc ràng buộc độc lập không?**
4. **Khi số lượng phần tử tăng, có phải thêm cột hay sửa SQL ứng dụng không?**
5. **Mỗi phần tử lặp có thuộc tính riêng không?** Ví dụ số lượng/giá, loại số điện thoại, thời gian, trạng thái.
6. **Đã xác định quan hệ cha–con hoặc N:M chưa?** Có mô tả được số liên kết tối thiểu/tối đa không?
7. **Bảng con có khóa định danh rõ ràng không?** Cặp FK, số thứ tự hay surrogate key?
8. **FK và CHECK có bảo vệ từng phần tử không?** Nếu từng mã vẫn nằm trong chuỗi/mảng, có mất khả năng dùng ràng buộc quan hệ không?
9. **Hai nhóm đa trị độc lập có được tách riêng không?** Tránh nhân tạo quan hệ giữa số điện thoại và địa chỉ.
10. **Có giữ thứ tự hoặc lịch sử khi cần không?** Nếu thứ tự slot có ý nghĩa, lưu `line_no`; không suy ra thứ tự vật lý hàng.
11. **Dữ liệu migration có được validate và đối soát?** Không bỏ slot lỗi hay tự làm tròn tiền mà chưa xác nhận.
12. **Truy vấn có tính đúng hạt dữ liệu và trạng thái nghiệp vụ?** Tránh `COUNT(*)` sai sau LEFT JOIN hoặc cộng trùng khi JOIN hai bảng con.
13. **Đã phân biệt 1NF với phụ thuộc hàm của 2NF/3NF chưa?**
14. **Có đo hiệu năng trước khi denormalize không?** Nếu tạo read model, có cơ chế đồng bộ và nguồn có thẩm quyền không?
15. **Có kiểm thử dữ liệu trống, một phần tử và nhiều phần tử không?** Đặc biệt trường hợp vượt giới hạn slot cũ.

## 22. Ghi nhớ cốt lõi

**1NF hướng tới biểu diễn các thuộc tính như giá trị có miền rõ ràng và tránh dùng nhóm lặp thay cho quan hệ.** Dấu hiệu phổ biến là cột `product_1`, `product_2`... hoặc chuỗi chứa danh sách mã sản phẩm. Nếu mỗi phần tử có ý nghĩa và cần xử lý độc lập, hãy mô hình hóa **một phần tử bằng một hàng con**, gắn khóa chính và khóa ngoại phù hợp.

Trong ví dụ bán hàng, `orders` giữ thông tin cấp đơn, `order_items` giữ từng dòng hàng, và `products` giữ danh mục sản phẩm. Cách phân rã cho phép thêm hàng không cần đổi schema, đặt `CHECK/FK` cho từng dòng, tính tổng bằng `SUM` và truy vấn đúng các quan hệ 1:N/N:M.

Tuy nhiên, 1NF **không tự động** bảo đảm không có phụ thuộc bộ phận/bắc cầu, không bảo đảm đủ dòng hàng khi chốt đơn, không thay thế transaction chống bán quá tồn và không mặc nhiên cấm mọi kiểu giá trị phức hợp như JSON. Cần hiểu **ý nghĩa nghiệp vụ, độ hạt dữ liệu và trách nhiệm từng bảng** trước khi chọn hình thức lưu trữ.

Trong **DATABASE_FUNDAMENTALS**, nắm chắc 1NF là nền móng để tiếp tục học **2NF/3NF, khóa và ràng buộc, thiết kế quan hệ, SQL JOIN, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu**. Mô hình tốt không chỉ có vẻ gọn: nó phải giữ đúng các sự thật mà hệ thống cần lưu, sửa và kiểm chứng.
