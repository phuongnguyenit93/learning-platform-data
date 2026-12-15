# Danh mục hệ thống và cách tra cứu cấu trúc cơ sở dữ liệu

Bạn vừa tiếp nhận một cơ sở dữ liệu chưa có tài liệu đầy đủ. Trước khi viết truy vấn, bạn cần biết **có những bảng nào, mỗi bảng chứa cột gì, khóa nào liên kết các bảng, chỉ mục nào đã tồn tại và một view lấy dữ liệu từ đâu**. Làm sao tìm câu trả lời mà không phải mở thủ công từng bảng hoặc đoán từ tên cột?

Các hệ quản trị cơ sở dữ liệu (DBMS) duy trì **metadata** — dữ liệu mô tả cấu trúc, đối tượng và một số thuộc tính vận hành của chính cơ sở dữ liệu. Những thông tin này được công bố qua **danh mục hệ thống (system catalog)**, các **khung nhìn metadata** và công cụ tra cứu cấu trúc.

Trong chương **Đối tượng lược đồ** của mô-đun **DATABASE_FUNDAMENTALS**, chúng ta tìm hiểu cách dùng metadata để đọc hiểu lược đồ quan hệ, kiểm tra khóa và ràng buộc toàn vẹn, hỗ trợ SQL, chuẩn hóa, kết nối ứng dụng và quản lý thay đổi cơ sở dữ liệu. Trọng tâm là **tra cứu chính xác và diễn giải đúng điều metadata có thể — và không thể — nói với chúng ta**.

**Sau bài này, người học có thể:**

1. Phân biệt dữ liệu nghiệp vụ với metadata, danh mục hệ thống và `information_schema`.
2. Tra cứu schema, bảng, view, cột, kiểu dữ liệu và tính cho phép `NULL`.
3. Xác định khóa chính, khóa duy nhất, khóa ngoại, chỉ mục và định nghĩa view.
4. Nhận biết những khác biệt chính giữa PostgreSQL, MySQL, SQLite và SQL Server.
5. Dùng metadata để hỗ trợ kiểm tra migration, điều tra lỗi truy vấn và viết tài liệu lược đồ mà không nhầm nó với dữ liệu thực tế hoặc một cơ chế bảo mật hoàn chỉnh.

Các ví dụ chuyên sâu sử dụng **PostgreSQL** và một lược đồ thực hành riêng. Truy vấn `information_schema` có tính phổ biến, nhưng tên bảng metadata, cột, phạm vi hiển thị và mức hỗ trợ **không hoàn toàn giống nhau giữa các DBMS**.

## 1. Dữ liệu nghiệp vụ và metadata khác nhau thế nào?

Giả sử một bảng `orders` có đơn hàng số 1001 của khách số 42. Đây là **dữ liệu nghiệp vụ**: nó mô tả một giao dịch.

Trong khi đó, các phát biểu sau là **metadata**:

- Trong cơ sở dữ liệu có bảng `orders`.
- Bảng có cột `order_id` kiểu `BIGINT` và cột `customer_id` kiểu `BIGINT`.
- `order_id` là khóa chính; `customer_id` là khóa ngoại tham chiếu `customers.customer_id`.
- `ordered_at` là cột thời gian không được `NULL`.
- Có chỉ mục theo `(customer_id, ordered_at)`.
- Có view `v_order_lines` kết hợp dữ liệu từ `orders`, `order_items` và `products`.

| Loại câu hỏi | Nên xem ở đâu? | Ví dụ |
| --- | --- | --- |
| “Đơn 1001 thuộc khách nào?” | **Bảng dữ liệu nghiệp vụ** | `SELECT customer_id FROM orders WHERE order_id = 1001`. |
| “Bảng orders có các cột gì?” | **Metadata cột** | `information_schema.columns`. |
| “Khóa chính của orders là gì?” | **Metadata ràng buộc** | `information_schema.table_constraints` và `key_column_usage`. |
| “orders tham chiếu bảng nào?” | **Danh mục khóa ngoại** | PostgreSQL `pg_constraint` hoặc giao diện metadata tương ứng. |
| “Có chỉ mục nào trên orders?” | **Danh mục chỉ mục** | PostgreSQL `pg_indexes`. |
| “Định nghĩa view là gì?” | **Metadata view** | `information_schema.views` hoặc `pg_get_viewdef`. |
| “orders có bao nhiêu hàng thật?” | **Truy vấn dữ liệu hoặc thống kê** | `SELECT COUNT(*)`; thống kê catalog thường chỉ ước lượng. |

**Phân biệt quan trọng:** metadata mô tả **cấu trúc và một phần trạng thái quản trị**. Nó không tự giải thích toàn bộ ngữ nghĩa nghiệp vụ: cột `status` tên như vậy không nói đủ mỗi mã trạng thái có ý nghĩa gì, ai được phép đổi trạng thái hoặc bao lâu phải giữ lịch sử.

## 2. Danh mục hệ thống được tổ chức ra sao?

Một DBMS cần biết đối tượng nào tồn tại và phụ thuộc vào đối tượng nào. Nó lưu thông tin về bảng, cột, kiểu, ràng buộc, view, chỉ mục, chức năng, quyền và những đối tượng khác theo cách riêng của mình.

Trong PostgreSQL có hai nhóm giao diện hữu ích:

- **`information_schema`:** tập view metadata được xây dựng theo định hướng chuẩn SQL, thích hợp cho nhiều truy vấn tra cứu cấu trúc có thể chuyển đổi giữa các hệ.
- **`pg_catalog`:** hệ thống bảng/view và hàm dành riêng cho PostgreSQL, cho phép xem chi tiết hơn về đối tượng, định nghĩa ràng buộc, chỉ mục, materialized view, partition và những tính năng đặc thù.

```mermaid
flowchart TD
    A["DDL: CREATE / ALTER / DROP"] --> B["Đối tượng lược đồ và metadata DBMS"]
    B --> C["information_schema: giao diện metadata theo SQL"]
    B --> D["pg_catalog: danh mục PostgreSQL"]
    C --> E["Truy vấn tra cứu cấu trúc"]
    D --> E
    E --> F["Tài liệu, migration, ứng dụng, kiểm tra"]
    G["DML: INSERT / UPDATE / DELETE"] --> H["Dữ liệu nghiệp vụ trong bảng"]
    H --> I["SELECT: dữ liệu và báo cáo"]
```

Sơ đồ phân biệt **thay đổi cấu trúc bằng DDL** và **thay đổi hàng dữ liệu bằng DML**. Catalog có thể chứa cả các thuộc tính/ước lượng vận hành được cập nhật ngoài DDL; sơ đồ là cách hình dung khái niệm, không phải mô tả chi tiết cách DBMS ghi log và quản trị catalog.

### 2.1. Database, schema và tên đối tượng

Trong PostgreSQL, một **database** có thể chứa nhiều **schema**; schema là không gian tên cho các đối tượng như bảng và view. Ví dụ:

```text
Database: training_db
  └─ Schema: training_store
       ├─ customers
       ├─ products
       ├─ orders
       ├─ order_items
       └─ v_order_lines
```

Hai schema có thể cùng chứa một bảng tên `orders`:

```text
training_store.orders
archive.orders
```

Vì vậy, khi đọc metadata, **chỉ lọc `table_name = 'orders'` có thể chưa đủ**; cần xác định đúng database và schema. Trong PostgreSQL, kết nối được thiết lập tới một database cụ thể; tên đầy đủ thường là `schema.object`, chứ không phải luôn có dạng `database.schema.object` như trong một số DBMS khác.

### 2.2. Search path và tên không đủ điều kiện

PostgreSQL dùng `search_path` để tìm đối tượng khi câu lệnh không nêu schema:

```sql
SELECT current_database(), current_schema(), current_user;
SHOW search_path;
```

Nếu trong một câu truy vấn bạn dùng `SELECT * FROM orders`, kết quả phụ thuộc schema nào được tra cứu theo đường dẫn tìm kiếm. Để kiểm tra chắc chắn đối tượng của bài, các truy vấn thực hành sẽ dùng tên **`training_store.orders`**.

**Không suy đoán rằng schema mặc định luôn là `public`** hoặc rằng hai phiên kết nối có cùng `search_path`. Tên schema, database, người dùng và quyền có thể khác giữa môi trường phát triển, kiểm thử và sản xuất.

## 3. Lược đồ minh họa: đặt tên trước khi tra cứu

Ví dụ này được thiết kế để có đủ bảng, khóa chính, khóa ngoại, khóa ghép, ràng buộc kiểm tra, chỉ mục và view.

**Chỉ chạy phần DDL và dữ liệu mẫu trong một database thực hành.** `CREATE SCHEMA`/`CREATE TABLE` sẽ tạo đối tượng thật; không chạy lên cơ sở dữ liệu sản xuất chỉ để thử.

### 3.1. Tạo schema và bốn bảng

```sql
CREATE SCHEMA training_store;

CREATE TABLE training_store.customers (
    customer_id BIGINT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email)
);

CREATE TABLE training_store.products (
    product_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    product_name VARCHAR(160) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_price CHECK (current_price >= 0)
);

CREATE TABLE training_store.orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES training_store.customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (status IN ('draft', 'confirmed', 'cancelled'))
);

CREATE TABLE training_store.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id)
        REFERENCES training_store.orders(order_id),
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id)
        REFERENCES training_store.products(product_id),
    CONSTRAINT ck_items_line_no CHECK (line_no > 0),
    CONSTRAINT ck_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_items_price CHECK (unit_price >= 0)
);
```

Một đơn có thể có nhiều dòng; cặp `(order_id, line_no)` định danh một dòng. Mỗi dòng trỏ đến một sản phẩm. Giá `unit_price` là giá của **dòng giao dịch**, còn `products.current_price` là giá hiện tại. Các ràng buộc này phù hợp với các chủ đề mô hình quan hệ, khóa, chuẩn hóa và SQL cơ bản trong mô-đun.

### 3.2. Thêm chỉ mục, view và mô tả

```sql
CREATE INDEX idx_orders_customer_time
ON training_store.orders(customer_id, ordered_at DESC);

CREATE VIEW training_store.v_order_lines AS
SELECT
    o.order_id,
    o.customer_id,
    o.ordered_at,
    oi.line_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price
FROM training_store.orders AS o
JOIN training_store.order_items AS oi
    ON oi.order_id = o.order_id
JOIN training_store.products AS p
    ON p.product_id = oi.product_id;

COMMENT ON COLUMN training_store.order_items.unit_price
IS 'Giá được ghi nhận trên từng dòng đơn tại thời điểm bán';
```

`idx_orders_customer_time` là chỉ mục phục vụ một số truy vấn theo khách và thời gian, **không phải** khóa ngoại. `v_order_lines` là view thông thường, đóng gói phép nối; nó không tự lưu một bản sao lâu dài của kết quả.

### 3.3. Một ít dữ liệu để hình dung ý nghĩa

```sql
INSERT INTO training_store.customers
    (customer_id, full_name, email)
VALUES (42, 'Lan', 'lan@example.test');

INSERT INTO training_store.products
    (product_id, sku, product_name, current_price)
VALUES (7, 'BOOK-DB01', 'CSDL căn bản', 120000.00);

INSERT INTO training_store.orders
    (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 42, TIMESTAMPTZ '2026-12-10 09:00:00+07', 'confirmed');

INSERT INTO training_store.order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (1001, 1, 7, 2, 120000.00);
```

Các lệnh tra cứu **metadata** ở phần sau chủ yếu dựa vào **DDL**, không cần các lệnh `INSERT` này để biết tên bảng, cột, khóa hoặc view. `INSERT` chỉ giúp người học hình dung khác biệt giữa cấu trúc và dữ liệu.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : includes
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    CUSTOMERS {
        bigint customer_id PK
        string full_name
        string email UK
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
        string status
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        decimal current_price
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

## 4. information_schema: tra cứu cấu trúc theo giao diện SQL

`information_schema` là nhóm view về metadata theo định hướng tiêu chuẩn SQL. Nó đặc biệt hữu ích khi cần hỏi những câu cơ bản: **schema nào tồn tại, bảng/view nào được công bố, cột gì, ràng buộc gì**.

Không nên coi mọi view/cột trong `information_schema` đều đầy đủ và giống hệt ở mọi DBMS. Các tính năng không thuộc tiêu chuẩn, đối tượng đặc thù và quy tắc hiển thị theo quyền có thể khiến kết quả khác nhau.

### 4.1. Tra cứu các schema đang hiển thị

```sql
SELECT schema_name
FROM information_schema.schemata
WHERE schema_name = 'training_store';
```

Nếu schema được tạo và người kết nối có khả năng nhìn thấy metadata tương ứng, kết quả có một hàng `training_store`. Nếu truy vấn không trả hàng, **chưa đủ kết luận schema không tồn tại**: có thể đang kết nối sai database, thiếu quyền hiển thị hoặc dùng hệ quản trị khác.

### 4.2. Liệt kê bảng và view trong schema

```sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema = 'training_store'
ORDER BY table_name;
```

Trong PostgreSQL, với DDL mẫu và đủ quyền, những đối tượng thông thường được kỳ vọng:

| table_schema | table_name | table_type |
| --- | --- | --- |
| training_store | customers | BASE TABLE |
| training_store | order_items | BASE TABLE |
| training_store | orders | BASE TABLE |
| training_store | products | BASE TABLE |
| training_store | v_order_lines | VIEW |

`table_type` phân biệt **bảng cơ sở** và **view thông thường** trong giao diện này. Các đối tượng như **materialized view**, partitioned table, foreign table hoặc đối tượng mở rộng có thể được trình bày khác hay cần catalog riêng.

Để chỉ xem bảng:

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'training_store'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

### 4.3. Vì sao cần lọc cả schema?

Giả sử schema `archive` cũng có bảng `orders`. Câu:

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_name = 'orders';
```

có thể trả nhiều hàng. Chỉ dùng `table_name` mà bỏ `table_schema` khiến bạn có thể đọc nhầm cấu trúc hoặc sinh mã SQL cho sai đối tượng.

**Thói quen tốt:** xác nhận `current_database()`, schema mong muốn, tên đối tượng và quyền trước khi kết luận.

## 5. Tra cứu cột, kiểu dữ liệu, tính NULL và DEFAULT

Đây là một trong những truy vấn introspection hữu ích nhất:

```sql
SELECT
    ordinal_position,
    column_name,
    data_type,
    is_nullable,
    column_default,
    character_maximum_length,
    numeric_precision,
    numeric_scale
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Kết quả ví dụ rút gọn:

| Vị trí | Cột | Kiểu theo metadata | Nullable |
| ---: | --- | --- | --- |
| 1 | order_id | bigint | NO |
| 2 | customer_id | bigint | NO |
| 3 | ordered_at | timestamp with time zone | NO |
| 4 | status | character varying | NO |

`ordinal_position` là **thứ tự định nghĩa cột trong giao diện metadata**, không phải thứ tự hàng dữ liệu. `is_nullable = 'NO'` biểu thị cột không cho `NULL` theo metadata hiển thị; nó không chứng minh mọi giá trị trong cột đều đúng **nghiệp vụ**.

### 5.1. Đọc các trường cột

| Trường metadata | Ý nghĩa chính | Điều cần thận trọng |
| --- | --- | --- |
| `column_name` | Tên thuộc tính của bảng/view. | Phân biệt chữ hoa/thường và identifier được đặt trong dấu nháy tùy DBMS. |
| `ordinal_position` | Vị trí cột trong cấu trúc được báo cáo. | Không tạo định danh cho dữ liệu; đừng chọn cột bằng số vị trí nếu cần hợp đồng bền vững. |
| `data_type` | Mô tả loại dữ liệu theo giao diện metadata. | Có thể là `USER-DEFINED` hoặc dạng tổng quát, không đầy đủ chi tiết kiểu riêng. |
| `is_nullable` | Cột có thể nhận `NULL` theo metadata. | Không thay thế việc phân tích ràng buộc `CHECK` và quy tắc bảng. |
| `column_default` | Biểu thức mặc định nếu được khai báo. | Không đồng nghĩa với dữ liệu hiện có hoặc mọi giá trị sẽ dùng biểu thức ấy. |
| `character_maximum_length` | Giới hạn chiều dài khi kiểu hỗ trợ. | Có thể `NULL` với các kiểu không áp dụng. |
| `numeric_precision`, `numeric_scale` | Độ chính xác và số chữ số phần thập phân nếu áp dụng. | Cách khai báo kiểu số và phạm vi thực tế phụ thuộc DBMS. |

### 5.2. Kiểu đặc thù và cột sinh

Trong PostgreSQL, nếu cần nhận diện **tên kiểu cơ sở** theo catalog, có thể xem thêm `udt_schema` và `udt_name`:

```sql
SELECT
    column_name, data_type, udt_schema, udt_name,
    is_identity, is_generated
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Các trường như `is_identity` và `is_generated` tồn tại trong những phiên bản PostgreSQL hiện đại nhưng không nên giả định mọi DBMS đều dùng cùng cách báo cáo identity/generated column. Với loại ENUM, DOMAIN, ARRAY hoặc kiểu người dùng định nghĩa, chỉ `data_type` có thể chưa đủ để tái tạo chính xác DDL.

**Không suy ra `order_id` tự tăng** chỉ vì nó là số nguyên và khóa chính. Trong ví dụ, mã được cấp thủ công; khóa chính **không tự sinh giá trị** trừ khi có định nghĩa identity, sequence, default hoặc cơ chế tương đương.

### 5.3. Vì sao không dùng SELECT * từ bảng để đoán cấu trúc?

`SELECT * FROM training_store.orders` trả **dữ liệu**, có thể lớn, nhạy cảm hoặc rỗng; nó không hiển thị đầy đủ `NOT NULL`, khóa ngoại, biểu thức mặc định, chỉ mục và các phụ thuộc.

`information_schema.columns` giúp tra cấu trúc mà **không cần lấy hàng đơn thật**. Đó là lựa chọn tốt khi đang làm tài liệu, kiểm tra quyền, hoặc khám phá database có dữ liệu nhạy cảm.

## 6. Tra cứu khóa chính, UNIQUE và các ràng buộc khác

Trong lược đồ quan hệ, **khóa và ràng buộc** diễn đạt nhiều giả định về tính hợp lệ của dữ liệu. Chỉ xem tên cột không đủ biết đâu là khóa.

### 6.1. Danh sách ràng buộc của các bảng

```sql
SELECT
    table_schema,
    table_name,
    constraint_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'training_store'
ORDER BY table_name, constraint_type, constraint_name;
```

Với DDL mẫu, ta sẽ thấy những tên như:

| Bảng | Ràng buộc | Loại |
| --- | --- | --- |
| customers | pk_customers | PRIMARY KEY |
| customers | uq_customers_email | UNIQUE |
| products | pk_products | PRIMARY KEY |
| products | uq_products_sku | UNIQUE |
| products | ck_products_price | CHECK |
| orders | pk_orders | PRIMARY KEY |
| orders | fk_orders_customer | FOREIGN KEY |
| orders | ck_orders_status | CHECK |
| order_items | pk_order_items | PRIMARY KEY |
| order_items | fk_items_order | FOREIGN KEY |
| order_items | fk_items_product | FOREIGN KEY |

Bảng chỉ là **trích đoạn minh họa**, không liệt kê toàn bộ các `CHECK` trên `order_items` hoặc những ràng buộc được DBMS bổ sung/biểu diễn khác. Truy vấn thật mới là danh sách chi tiết trong môi trường đang dùng.

### 6.2. Xác định cột của PRIMARY KEY và UNIQUE

```sql
SELECT
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    kcu.ordinal_position
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON kcu.constraint_catalog = tc.constraint_catalog
 AND kcu.constraint_schema = tc.constraint_schema
 AND kcu.constraint_name = tc.constraint_name
 AND kcu.table_schema = tc.table_schema
 AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'training_store'
  AND tc.constraint_type IN ('PRIMARY KEY', 'UNIQUE')
ORDER BY
    tc.table_name,
    tc.constraint_name,
    kcu.ordinal_position;
```

Điểm đáng chú ý: bảng `order_items` có **khóa chính ghép** gồm hai cột:

```text
pk_order_items:
  1. order_id
  2. line_no
```

`ordinal_position` trong `key_column_usage` mô tả **vị trí của cột trong ràng buộc khóa**, không phải thứ tự hàng của bảng. Đừng lấy riêng `line_no` làm mã dòng đơn toàn cục; nó chỉ có ý nghĩa kết hợp với `order_id` theo DDL.

### 6.3. CHECK có thể chứa biểu thức

`information_schema.check_constraints` cung cấp thông tin về biểu thức kiểm tra ở những DBMS hỗ trợ:

```sql
SELECT
    cc.constraint_schema,
    cc.constraint_name,
    cc.check_clause
FROM information_schema.check_constraints AS cc
WHERE cc.constraint_schema = 'training_store'
ORDER BY cc.constraint_name;
```

Ví dụ `ck_orders_status` giới hạn `status` trong ba mã. Nhưng `CHECK` không cho biết liệu trạng thái có được phép chuyển từ `confirmed` về `draft`, ai có quyền chuyển trạng thái, hoặc một đơn đã xác nhận phải có ít nhất một dòng hay không.

**Cảnh báo:** `NOT NULL` có thể được DBMS thể hiện qua metadata cột hoặc cơ chế catalog khác; không nên chỉ nhìn `table_constraints` rồi kết luận một cột chắc chắn cho `NULL`.

## 7. Tra cứu khóa ngoại và hướng tham chiếu

Khóa ngoại là nơi metadata giúp ta hiểu **sơ đồ quan hệ thực sự đang được DBMS bảo vệ**.

Ví dụ trong dữ liệu mẫu:

```text
orders.customer_id              → customers.customer_id
order_items.order_id            → orders.order_id
order_items.product_id          → products.product_id
```

Muốn xây dựng sơ đồ ER tự động, ta cần biết **bảng con, cột FK, bảng cha, cột được tham chiếu**, và với khóa ghép cần biết **cách các cột ghép theo đúng thứ tự**.

### 7.1. Cách đọc thông tin chuẩn

Một số view liên quan:

- `information_schema.table_constraints`: tìm các ràng buộc loại `FOREIGN KEY`.
- `information_schema.key_column_usage`: tìm các cột ở phía mang ràng buộc.
- `information_schema.referential_constraints`: thông tin liên hệ giữa FK và ràng buộc duy nhất được tham chiếu, kèm quy tắc cập nhật/xóa.
- `information_schema.constraint_column_usage`: thông tin cột có tham gia ràng buộc trong phạm vi được hỗ trợ.

Khi muốn **ghép từng cột FK sang đúng cột tham chiếu** trong trường hợp khóa ghép, một phép nối tùy tiện chỉ dựa trên `constraint_name` hoặc `column_name` có thể cho kết quả sai. Tên ràng buộc có phạm vi schema/catalog; một số view cung cấp vị trí cột tham chiếu thông qua trường như `position_in_unique_constraint`, nhưng mức hỗ trợ phải được kiểm tra theo DBMS.

### 7.2. PostgreSQL: xem định nghĩa FK qua pg_catalog

Trong PostgreSQL, `pg_constraint` lưu thông tin ràng buộc. Thuộc tính `contype = 'f'` chỉ khóa ngoại.

```sql
SELECT
    n.nspname AS child_schema,
    child.relname AS child_table,
    con.conname AS foreign_key_name,
    parent_ns.nspname AS parent_schema,
    parent.relname AS parent_table,
    pg_get_constraintdef(con.oid) AS definition
FROM pg_catalog.pg_constraint AS con
JOIN pg_catalog.pg_class AS child
    ON child.oid = con.conrelid
JOIN pg_catalog.pg_namespace AS n
    ON n.oid = child.relnamespace
JOIN pg_catalog.pg_class AS parent
    ON parent.oid = con.confrelid
JOIN pg_catalog.pg_namespace AS parent_ns
    ON parent_ns.oid = parent.relnamespace
WHERE con.contype = 'f'
  AND n.nspname = 'training_store'
ORDER BY child.relname, con.conname;
```

Kết quả rút gọn sẽ có:

| child_table | foreign_key_name | parent_table | Nội dung chính |
| --- | --- | --- | --- |
| orders | fk_orders_customer | customers | `FOREIGN KEY (customer_id) REFERENCES ...customers(customer_id)` |
| order_items | fk_items_order | orders | `FOREIGN KEY (order_id) REFERENCES ...orders(order_id)` |
| order_items | fk_items_product | products | `FOREIGN KEY (product_id) REFERENCES ...products(product_id)` |

`pg_get_constraintdef` là **hàm riêng của PostgreSQL**, giúp hiển thị định nghĩa dễ đọc. Không có một tên hàm giống hệt trên mọi hệ quản trị.

### 7.3. Khi FK gồm nhiều cột

Giả sử doanh nghiệp có khách được định danh theo cặp `(store_id, customer_no)`. Một FK hai cột cần giữ đúng thứ tự ánh xạ, không thể chỉ kết luận “có hai cột giống tên”:

```sql
CREATE TABLE training_store.store_customers (
    store_id BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    PRIMARY KEY (store_id, customer_no)
);

CREATE TABLE training_store.store_orders (
    store_id BIGINT NOT NULL,
    order_no BIGINT NOT NULL,
    customer_no BIGINT NOT NULL,
    PRIMARY KEY (store_id, order_no),
    FOREIGN KEY (store_id, customer_no)
        REFERENCES training_store.store_customers
            (store_id, customer_no)
);
```

Đây là **ví dụ mở rộng độc lập** sau lược đồ bốn bảng ở phần 3; nếu chạy thêm nó, các truy vấn liệt kê bảng/FK từ phần trước đương nhiên có thêm đối tượng.

Trong PostgreSQL, `pg_constraint.conkey` và `confkey` chứa thông tin số hiệu thuộc tính ở hai phía. Có thể khai triển theo vị trí bằng câu truy vấn chuyên sâu:

```sql
SELECT
    c.conname AS fk_name,
    src.relname AS child_table,
    ca.attname AS child_column,
    dst.relname AS parent_table,
    pa.attname AS parent_column,
    cols.position AS column_position
FROM pg_catalog.pg_constraint AS c
JOIN pg_catalog.pg_class AS src ON src.oid = c.conrelid
JOIN pg_catalog.pg_namespace AS ns
    ON ns.oid = src.relnamespace
JOIN pg_catalog.pg_class AS dst ON dst.oid = c.confrelid
JOIN LATERAL unnest(c.conkey, c.confkey)
    WITH ORDINALITY AS cols(child_attnum, parent_attnum, position)
    ON TRUE
JOIN pg_catalog.pg_attribute AS ca
    ON ca.attrelid = c.conrelid AND ca.attnum = cols.child_attnum
JOIN pg_catalog.pg_attribute AS pa
    ON pa.attrelid = c.confrelid AND pa.attnum = cols.parent_attnum
WHERE c.contype = 'f'
  AND ns.nspname = 'training_store'
ORDER BY src.relname, c.conname, cols.position;
```

Với FK ghép của `store_orders`, kết quả liên kết cột số 1 `store_id → store_id` và cột số 2 `customer_no → customer_no`. Đây là truy vấn **đặc thù PostgreSQL**, không phải SQL portable; người mới có thể bắt đầu bằng `pg_get_constraintdef` rồi nghiên cứu chi tiết catalog khi cần xây công cụ sinh sơ đồ tự động.

### 7.4. FK không khẳng định mọi quy tắc nghiệp vụ

Catalog biết FK tồn tại, nhưng chưa đủ để trả lời:

- Khách có được đặt đơn khi tài khoản bị khóa không?
- Đơn đã xác nhận có bắt buộc ít nhất một dòng không?
- Một đơn có được chuyển sang khách khác sau khi thanh toán không?

Đó là các quy tắc nghiệp vụ có thể nằm trong dịch vụ, giao dịch, trigger hoặc cơ chế khác. **Metadata ràng buộc chỉ là một phần của hợp đồng dữ liệu.**

## 8. Tra cứu chỉ mục: không nhầm với khóa và ràng buộc

Chỉ mục (*index*) giúp DBMS tổ chức đường truy cập dữ liệu phục vụ một số truy vấn. Trong PostgreSQL, có thể xem chúng qua view `pg_catalog.pg_indexes`:

```sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'training_store'
ORDER BY tablename, indexname;
```

Trong lược đồ mẫu, ta kỳ vọng thấy các chỉ mục hỗ trợ PK/UNIQUE cùng chỉ mục đã tạo:

```text
idx_orders_customer_time
  ON training_store.orders(customer_id, ordered_at DESC)
```

PostgreSQL thường tạo chỉ mục duy nhất để thực thi `PRIMARY KEY` và `UNIQUE`. Nhưng:

- **Chỉ mục thông thường** không tự là một ràng buộc khóa chính hoặc khóa ngoại.
- **Khóa ngoại phía con** không mặc nhiên được PostgreSQL tạo chỉ mục riêng.
- Một **unique index** có thể bảo vệ duy nhất theo điều kiện/biểu thức, nhưng không phải mọi unique index đều tương đương một ràng buộc `UNIQUE` bảng thông thường.
- Một chỉ mục có thể gồm nhiều cột, cột thứ tự giảm dần, biểu thức, điều kiện một phần hoặc cột bổ sung theo tính năng DBMS.

### 8.1. Liên hệ thiết kế chỉ mục với truy vấn thật

Ví dụ ứng dụng thường chạy:

```sql
SELECT order_id, ordered_at, status
FROM training_store.orders
WHERE customer_id = 42
ORDER BY ordered_at DESC;
```

Chỉ mục `idx_orders_customer_time` có thể hữu ích, nhưng không có bảo đảm nó luôn được chọn. Với bảng ít hàng hoặc truy vấn có độ chọn lọc thấp, DBMS có thể chọn quét bảng.

**Metadata trả lời “chỉ mục nào tồn tại?”; không tự trả lời “chỉ mục nào đang được dùng hiệu quả?”** Để đánh giá hiệu năng cần kế hoạch thực thi như `EXPLAIN` và số liệu vận hành đáng tin cậy.

### 8.2. Thống kê sử dụng chỉ mục khác metadata cấu trúc

PostgreSQL có view thống kê như `pg_stat_user_indexes`, nhưng các bộ đếm hoạt động chịu ảnh hưởng của thời điểm reset, workload, phiên bản và cách đo của DBMS. Một chỉ mục có số lần quét thấp trong một giai đoạn chưa đủ kết luận nó vô ích: có thể nó phục vụ ràng buộc duy nhất hoặc ít truy vấn nhưng rất quan trọng.

Không xóa chỉ mục chỉ vì nhìn thấy một con số trong catalog hay thống kê.

## 9. Tra cứu định nghĩa view, materialized view và đối tượng đặc thù

### 9.1. information_schema.views

```sql
SELECT
    table_schema,
    table_name,
    view_definition
FROM information_schema.views
WHERE table_schema = 'training_store'
ORDER BY table_name;
```

Ở ví dụ, `v_order_lines` là một view bình thường. Cột `view_definition` có thể phụ thuộc quyền và cách DBMS công bố định nghĩa, nên **không coi giá trị `NULL` hoặc kết quả rỗng là bằng chứng view không có truy vấn**.

### 9.2. PostgreSQL: pg_views và pg_get_viewdef

```sql
SELECT schemaname, viewname, definition
FROM pg_catalog.pg_views
WHERE schemaname = 'training_store'
ORDER BY viewname;
```

Hoặc gọi hàm:

```sql
SELECT pg_catalog.pg_get_viewdef(
    'training_store.v_order_lines'::regclass,
    true
) AS view_sql;
```

`pg_get_viewdef` trả cách trình bày định nghĩa của view. Kết quả có thể được DBMS chuẩn hóa lại (thêm dấu ngoặc, bí danh, ép kiểu...), không nhất thiết giống **từng ký tự** câu `CREATE VIEW` do người viết ban đầu.

Để quản lý migration, tốt nhất lưu **DDL đã được kiểm soát phiên bản** trong dự án và dùng catalog để xác minh trạng thái thực tế; không xem văn bản định nghĩa tái dựng từ catalog là bản sao tuyệt đối của tệp migration gốc.

### 9.3. Materialized view và các đối tượng PostgreSQL

PostgreSQL có `pg_catalog.pg_matviews` cho materialized view:

```sql
SELECT
    schemaname,
    matviewname,
    ispopulated,
    definition
FROM pg_catalog.pg_matviews
WHERE schemaname = 'training_store'
ORDER BY matviewname;
```

Lược đồ ví dụ **chưa tạo materialized view**, nên bình thường truy vấn không trả hàng. `ispopulated` liên quan việc materialized view đã được nạp dữ liệu theo cơ chế PostgreSQL hay chưa; nó không nói rằng nội dung hiện còn mới so với bảng nguồn.

Các loại đối tượng khác có thể cần catalog riêng như `pg_sequences`, `pg_trigger`, `pg_proc`, `pg_policies` hoặc các view quản trị. **`information_schema.tables` không phải nơi bao quát mọi loại đối tượng của PostgreSQL.**

## 10. Tra cứu chú thích, tên đối tượng và sự phụ thuộc

### 10.1. COMMENT ON và tài liệu kỹ thuật

Chúng ta đã khai báo:

```sql
COMMENT ON COLUMN training_store.order_items.unit_price
IS 'Giá được ghi nhận trên từng dòng đơn tại thời điểm bán';
```

Để đọc chú thích cột trong PostgreSQL có thể dùng catalog:

```sql
SELECT
    a.attname AS column_name,
    pg_catalog.col_description(a.attrelid, a.attnum) AS comment
FROM pg_catalog.pg_attribute AS a
WHERE a.attrelid = 'training_store.order_items'::regclass
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY a.attnum;
```

Chỉ `unit_price` có chú thích theo DDL ví dụ; các cột khác thường trả `NULL` vì chưa được `COMMENT ON`. Trong PostgreSQL, `regclass` phân giải tên đối tượng thành định danh catalog, giúp tránh thao tác thủ công với OID.

Để tài liệu hóa toàn hệ thống, có thể bổ sung các chú thích về nghĩa nghiệp vụ, đơn vị tính, chính sách lưu giữ và người quản lý dữ liệu, nhưng **COMMENT không phải ràng buộc kiểm tra dữ liệu** và không tự cập nhật mọi hệ thống tài liệu bên ngoài.

### 10.2. OID, tên và định danh ổn định

Trong catalog PostgreSQL, nhiều đối tượng có **OID** làm định danh nội bộ trong một database. OID giúp liên kết các bảng catalog nhưng **không nên dùng như mã định danh nghiệp vụ toàn cục hoặc mã trao đổi bền vững giữa các môi trường**.

Một script migration có thể tạo cùng bảng `training_store.orders` ở môi trường A và B với OID khác nhau. Công cụ quản trị nên đối chiếu **schema, tên đối tượng, loại đối tượng và cấu trúc**, thay vì mặc định các OID bằng nhau giữa database.

### 10.3. Quan hệ phụ thuộc khi đổi cấu trúc

View `v_order_lines` phụ thuộc vào các cột của `orders`, `order_items`, `products`. Nếu muốn đổi tên hoặc xóa một cột được view sử dụng, DBMS có thể chặn thao tác hoặc yêu cầu xử lý đối tượng phụ thuộc.

Không nên dùng `DROP ... CASCADE` chỉ để vượt qua lỗi phụ thuộc khi chưa lập danh sách ảnh hưởng: thao tác ấy có thể xóa thêm view, ràng buộc hoặc đối tượng khác ngoài ý định.

## 11. Công cụ trực quan và câu lệnh meta của psql

Không nhất thiết mọi lần xem cấu trúc đều phải tự viết truy vấn `SELECT` từ catalog. Công cụ quản trị thường cung cấp cửa sổ **Tables, Columns, Constraints, Indexes, Views**.

Với **psql** (công cụ dòng lệnh dành riêng cho PostgreSQL):

| Lệnh psql | Mục đích |
| --- | --- |
| `\conninfo` | Xem thông tin kết nối hiện tại. |
| `\dn` | Liệt kê schema. |
| `\dt training_store.*` | Liệt kê bảng theo mẫu tên ở schema. |
| `\dv training_store.*` | Liệt kê view thông thường. |
| `\di training_store.*` | Liệt kê chỉ mục theo mẫu. |
| `\d training_store.orders` | Xem cột, khóa và một số thông tin cấu trúc. |
| `\d+ training_store.orders` | Xem cấu trúc chi tiết hơn, có thể gồm thống kê/dung lượng và thông tin bổ sung. |
| `\d training_store.v_order_lines` | Xem cấu trúc view. |

**Các lệnh bắt đầu bằng dấu `\` là lệnh meta của psql**, không phải câu SQL chuẩn gửi trực tiếp cho DBMS. Nếu copy `\d` vào driver JDBC, một ORM hoặc SQL editor không hỗ trợ psql meta-command, lệnh có thể bị từ chối.

### 11.1. Khi nào dùng GUI, khi nào dùng catalog query?

- **GUI/psql:** nhanh để khám phá thủ công một bảng hoặc đối tượng cụ thể.
- **`information_schema`:** thuận tiện cho báo cáo metadata có thể tái sử dụng, thống kê tên cột, tạo tài liệu và một phần tính di động.
- **`pg_catalog`:** cần chi tiết PostgreSQL như chỉ mục, FK ghép, biểu thức, materialized view hoặc thuộc tính nâng cao.
- **DDL quản lý phiên bản:** nguồn hữu ích để biết thay đổi **được dự định triển khai** và lịch sử thay đổi có kiểm soát.

Không có một lựa chọn thay thế tất cả lựa chọn khác. Tùy câu hỏi, ta phối hợp chúng.

## 12. So sánh nhanh giữa các hệ quản trị

Ý tưởng metadata xuất hiện ở nhiều DBMS, nhưng **hệ thống catalog và công cụ tra cứu khác nhau**.

| Hệ quản trị | Giao diện metadata thường dùng | Chú ý |
| --- | --- | --- |
| **PostgreSQL** | `information_schema`, `pg_catalog`, psql `\d` | `pg_catalog` cung cấp chi tiết đặc thù; quyền và phiên bản ảnh hưởng kết quả. |
| **MySQL** | `information_schema`, `SHOW CREATE TABLE`, `SHOW INDEX`, `DESCRIBE` | Khái niệm “database” và “schema” thường gần như đồng nghĩa trong MySQL; một số cột metadata và engine khác PostgreSQL. |
| **SQLite** | `sqlite_schema` (tên cũ `sqlite_master`), các lệnh `PRAGMA` | Không có cùng mô hình schema namespace như PostgreSQL; cấu trúc được mô tả qua SQL gốc và PRAGMA. |
| **SQL Server** | `sys.tables`, `sys.columns`, `sys.foreign_keys`, `sys.indexes`, `INFORMATION_SCHEMA` | Catalog `sys.*` thường chi tiết hơn cho đối tượng riêng; tên database/schema/định danh theo quy ước SQL Server. |

### 12.1. MySQL

Ví dụ liệt kê cột:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

Ví dụ lệnh dành riêng cho MySQL, giả sử cơ sở dữ liệu `training_store` đã có bảng `orders`:

```sql
SHOW CREATE TABLE training_store.orders;
SHOW INDEX FROM training_store.orders;
DESCRIBE training_store.orders;
```

**Không chạy nguyên DDL PostgreSQL ở phần 3 trên MySQL**: ví dụ có `TIMESTAMPTZ`, cách khai báo schema và những khác biệt cú pháp/kiểu. Các câu trong phần này là minh họa riêng cho **một môi trường MySQL đã có bảng tương ứng**.

### 12.2. SQLite

SQLite có bảng hệ thống `sqlite_schema` mô tả nhiều đối tượng của database hiện tại:

```sql
SELECT type, name, tbl_name, sql
FROM sqlite_schema
WHERE name NOT LIKE 'sqlite_%'
ORDER BY type, name;
```

Với một bảng `orders` tồn tại trong SQLite, có thể xem:

```sql
PRAGMA table_info('orders');
PRAGMA foreign_key_list('orders');
PRAGMA index_list('orders');
```

`PRAGMA table_info` hiển thị các cột thông thường. Với cột sinh hoặc cột ẩn của một số loại bảng, `PRAGMA table_xinfo` có thể cung cấp thông tin đầy đủ hơn. `PRAGMA index_info`/`index_xinfo` cho biết các thành phần chỉ mục theo cơ chế SQLite.

**Không nhầm “khóa ngoại được khai báo” với “khóa ngoại đang được thực thi” trong SQLite.** Việc thực thi FK còn phụ thuộc cấu hình `PRAGMA foreign_keys` của kết nối và khả năng hỗ trợ của bản build/phiên bản:

```sql
PRAGMA foreign_keys;
```

SQLite không có kiểu thao tác nhiều schema cùng mô hình PostgreSQL; nó có thể có database `main`, `temp` và database được `ATTACH`, nhưng đó là cơ chế riêng.

### 12.3. SQL Server

Ví dụ T-SQL liệt kê cột bảng theo schema:

```sql
SELECT
    s.name AS schema_name,
    t.name AS table_name,
    c.column_id,
    c.name AS column_name,
    ty.name AS type_name,
    c.is_nullable
FROM sys.tables AS t
JOIN sys.schemas AS s
    ON s.schema_id = t.schema_id
JOIN sys.columns AS c
    ON c.object_id = t.object_id
JOIN sys.types AS ty
    ON ty.user_type_id = c.user_type_id
WHERE s.name = N'dbo'
  AND t.name = N'orders'
ORDER BY c.column_id;
```

Trong SQL Server, khả năng xem metadata cũng chịu quy tắc phân quyền; việc một truy vấn catalog không trả hàng **không nhất thiết** chứng minh đối tượng không tồn tại.

**Quy tắc chung:** trước khi dùng một câu truy vấn catalog tìm trên Internet, hãy xác nhận **DBMS, phiên bản, database/schema đang kết nối và quyền hiện tại**.

## 13. Quyền truy cập và bảo mật metadata

Tra cứu cấu trúc thường không cần đọc nội dung bảng khách hàng, nhưng **metadata cũng có thể nhạy cảm**: tên cột `password_hash`, `personal_id`, cấu trúc phân quyền, quan hệ giữa các bảng hoặc tên hệ thống nội bộ có thể giúp suy đoán nghiệp vụ.

### 13.1. Kết quả tra cứu phụ thuộc người đang kết nối

Trong PostgreSQL, nhiều view `information_schema` chỉ liệt kê các đối tượng/cột mà vai trò hiện tại có những quyền tương ứng. `pg_catalog` có thể áp dụng cách hiển thị khác, với một số thông tin bị giới hạn vì lý do bảo mật.

Vì vậy:

```sql
SELECT *
FROM information_schema.tables
WHERE table_schema = 'training_store';
```

**không trả hàng** có thể do:

- Schema/bảng chưa tồn tại.
- Kết nối nhầm database.
- Sai chữ hoa/thường hoặc sai tên schema.
- Vai trò hiện tại không nhìn thấy đối tượng qua view metadata đó.
- Đối tượng thuộc loại không được view này liệt kê.

Không tự kết luận “database trống” từ một truy vấn metadata duy nhất.

### 13.2. Quyền đọc metadata không tương đương quyền đọc dữ liệu

Có thể biết một bảng mang tên `customers` mà không được phép đọc mọi hàng khách trong đó. Ngược lại, quyền qua một view có thể cho phép đọc một phần dữ liệu mà không cho quyền truy vấn bảng nguồn trực tiếp, tùy DBMS và cấu hình.

Các câu hỏi phân quyền cần tách bạch:

1. Ai được **xem tên/cấu trúc** đối tượng?
2. Ai được **SELECT dữ liệu**?
3. Ai được **INSERT/UPDATE/DELETE**?
4. Có chính sách **row-level security**, tenant hoặc cơ chế lọc dữ liệu nhạy cảm không?

Không dùng catalog như cách “vượt quyền” người dùng. Tài liệu schema tự động cũng phải có chính sách phát hành và kiểm soát nội dung.

### 13.3. Tên đối tượng truyền từ người dùng cần xử lý an toàn

Các ví dụ tra cứu metadata thường lọc tên bằng một **giá trị chuỗi**:

```sql
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
```

Khi dựng công cụ introspection từ dữ liệu nhập, nên dùng **tham số hóa** cho các giá trị lọc. Với truy vấn DDL động cần nhúng **tên định danh** như schema/bảng/cột vào SQL, không ghép tùy ý chuỗi đầu vào; phải dùng cơ chế quote identifier hoặc API chuyên dụng của DBMS, đồng thời giới hạn danh sách đối tượng được phép xử lý.

`information_schema` giúp đọc metadata có cấu trúc; nó **không tự ngăn SQL injection** trong mã ứng dụng sử dụng nó.

## 14. Metadata và quản lý thay đổi lược đồ (schema migration)

Một tình huống thường gặp: môi trường phát triển đã có cột `channel` ở bảng `orders` nhưng môi trường kiểm thử chưa có. Dùng metadata để biết chính xác trạng thái thay vì đoán.

### 14.1. Kiểm tra trước khi thay đổi

```sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
  AND column_name = 'channel';
```

Với DDL mẫu, truy vấn trả **0 hàng** vì chưa có cột `channel`.

Giả sử migration được phê duyệt:

```sql
ALTER TABLE training_store.orders
ADD COLUMN channel VARCHAR(20);
```

Sau khi chạy thành công, tra cứu lại sẽ có một hàng `channel`, kiểu `character varying`, cho phép `NULL` theo DDL này.

**Lưu ý:** câu lệnh `ALTER TABLE` thực sự sửa lược đồ; đừng chạy chỉ để tra cứu. Với bảng lớn và hệ thống đang hoạt động, thay đổi DDL có thể yêu cầu khóa hoặc phát sinh thời gian xử lý; cần đánh giá chiến lược migration phù hợp.

### 14.2. Không chỉ kiểm tra cột có tồn tại

Hai môi trường cùng có cột `channel` vẫn có thể khác nhau về:

- Kiểu dữ liệu và chiều dài.
- `NOT NULL`, `DEFAULT`, `CHECK`.
- Index liên quan, unique constraint hoặc FK.
- Các view và hàm phụ thuộc.
- Dữ liệu cũ đã được backfill hay chưa.
- Phân quyền và chính sách vận hành.

Vì vậy, kiểm tra migration đầy đủ cần so sánh **đối tượng, thuộc tính, ràng buộc và các phụ thuộc quan trọng**, không chỉ đếm số bảng/cột.

### 14.3. Metadata là trạng thái thực tế, migration là ý định thay đổi

| Nguồn | Trả lời tốt câu hỏi nào? | Giới hạn |
| --- | --- | --- |
| Tệp migration quản lý phiên bản | “Chúng ta **định** triển khai thay đổi gì, theo thứ tự nào?” | Tệp có thể chưa chạy hoặc chạy thất bại. |
| Metadata trong DBMS | “Trong database đang kết nối **hiện có gì**?” | Không tự giải thích động cơ nghiệp vụ và lịch sử thay đổi. |
| Log triển khai/kiểm thử | “Thay đổi đã được áp dụng/kiểm chứng ra sao?” | Có thể thiếu thông tin nếu giám sát chưa đầy đủ. |

Quy trình tốt kết hợp cả ba: đọc migration, xác minh catalog, kiểm thử ứng dụng và giám sát tác động trước/sau khi triển khai.

### 14.4. Sinh tài liệu và ORM: metadata hữu ích nhưng chưa đủ

Một công cụ có thể đọc metadata để tạo sơ đồ ER, migration diff, kiểu dữ liệu cho mã nguồn hoặc mã ánh xạ ORM. Tuy nhiên:

- Khóa ngoại cho biết **quan hệ được thực thi**, không diễn giải mọi quy tắc nghiệp vụ.
- Cột `NUMERIC(12,2)` không tự cho biết đơn vị tiền tệ.
- Cột `created_at` không chứng minh múi giờ, thời điểm sự kiện hay thời gian nhập liệu.
- Không có FK trong catalog **không chứng minh** hai bảng không liên quan về nghiệp vụ; có thể là quan hệ được kiểm soát ngoài DBMS hoặc thiếu ràng buộc.

Tài liệu sinh tự động nên được **bổ sung mô tả nghiệp vụ và chính sách dữ liệu** từ người chịu trách nhiệm hệ thống.

## 15. Quy trình thực tế: điều tra một lỗi không tìm được bảng/cột

Giả sử ứng dụng báo lỗi tương tự:

```text
relation "orders" does not exist
```

hoặc:

```text
column "order_status" does not exist
```

Thay vì sửa tên theo phỏng đoán, hãy kiểm tra theo trình tự:

1. **Xác nhận kết nối:** đang ở database và vai trò nào?
2. **Kiểm tra schema/search path:** bảng nằm trong `training_store` hay schema khác?
3. **Liệt kê đối tượng:** dùng `information_schema.tables` hoặc psql `\dt`.
4. **Tra cứu cột:** xem `information_schema.columns` theo đúng schema/bảng.
5. **Đối chiếu truy vấn ứng dụng:** có dùng `status` hay `order_status`, có dùng bí danh bảng sai, có vấn đề chữ hoa/thường?
6. **Đối chiếu migration:** cột đã được triển khai ở môi trường này chưa?
7. **Kiểm tra quyền:** có thể tồn tại đối tượng nhưng vai trò kết nối không thấy hoặc không dùng được không?
8. **Sau khi hiểu nguyên nhân**, mới sửa SQL, quyền hoặc migration phù hợp.

Những truy vấn PostgreSQL hữu ích:

```sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema_name,
    current_user AS role_name;

SHOW search_path;

SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_name = 'orders'
ORDER BY table_schema;

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

**Chú ý tên có chữ hoa:** PostgreSQL chuyển tên định danh **không đặt trong dấu nháy kép** thành chữ thường. Bảng được tạo dưới dạng `"Orders"` khác với `orders`. Công cụ introspection phải giữ đúng tên thực tế và quote identifier khi sinh SQL.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Metadata chính là dữ liệu hàng trong bảng.” | Metadata mô tả cấu trúc/đối tượng; dữ liệu nghiệp vụ mô tả các thực thể và giao dịch. |
| “`information_schema` có tất cả thông tin giống nhau ở mọi DBMS.” | Mức hỗ trợ, cột và phạm vi hiển thị khác nhau; đối tượng riêng cần catalog riêng. |
| “`SELECT * FROM orders` là cách tốt nhất để xem cấu trúc.” | Nó lấy dữ liệu, có thể lớn/nhạy cảm; không đủ thông tin về ràng buộc và chỉ mục. |
| “Không thấy bảng trong `information_schema` tức bảng không tồn tại.” | Có thể sai database/schema, thiếu quyền hoặc đối tượng không được view hiển thị. |
| “Khóa ngoại là một chỉ mục.” | FK là ràng buộc tham chiếu; chỉ mục là cấu trúc truy cập. |
| “PostgreSQL tự tạo index cho mọi FK.” | Không có bảo đảm tự tạo index cho cột FK phía con. |
| “`BIGINT PRIMARY KEY` mặc nhiên sinh ID.” | PK ngăn trùng và `NULL`; tự sinh cần cấu hình khác. |
| “`ordinal_position` là số thứ tự của hàng hiển thị.” | Đó là vị trí cột trong metadata/khóa, không phải định danh hàng. |
| “Tên cột có hậu tố `_id` chắc chắn là FK.” | Phải kiểm tra ràng buộc trong catalog. |
| “Một FK có hai cột thì ghép cột theo tên là đủ.” | Cần xem đúng thứ tự và ánh xạ phía con–cha. |
| “`pg_get_viewdef` là bản sao nguyên văn migration.” | Nó hiển thị định nghĩa được DBMS tái dựng, có thể khác định dạng câu lệnh gốc. |
| “Materialized view luôn chứa dữ liệu mới nhất.” | Có thể cần refresh và có độ trễ. |
| “`pg_class.reltuples` cho số hàng chính xác.” | Đây là số liệu ước lượng/statistics, có thể cũ; đếm chính xác theo snapshot cần truy vấn phù hợp. |
| “Cùng tên bảng nghĩa là cùng đối tượng trên mọi môi trường.” | Còn phụ thuộc database, schema, quyền, cách quote và cấu trúc thực tế. |
| “Catalog ghi hết mọi quy tắc nghiệp vụ.” | Nhiều quy tắc nằm ngoài DBMS và cần tài liệu riêng. |
| “Tên catalog không quan trọng về bảo mật.” | Metadata có thể tiết lộ cấu trúc nhạy cảm; cần giới hạn quyền, công bố và truy cập. |

## 17. Bài tập vận dụng có lời giải

Các bài tập dựa vào **lược đồ bốn bảng ở phần 3**; phần khóa ngoại ghép ở mục 7.3 là tình huống mở rộng độc lập. Một số câu yêu cầu viết truy vấn PostgreSQL, một số yêu cầu chọn đúng công cụ metadata.

### Bài 1 — Phân loại dữ liệu và metadata

Cho hai câu: “Đơn 1001 có `status = 'confirmed'`” và “Cột `orders.status` là `VARCHAR(20) NOT NULL`”. Câu nào mô tả dữ liệu nghiệp vụ, câu nào mô tả metadata?

**Đáp án:** câu đầu là **dữ liệu hàng nghiệp vụ**; câu sau là **metadata cấu trúc** của cột.

### Bài 2 — Liệt kê bảng thuộc schema

Viết SQL sử dụng `information_schema` để liệt kê bảng cơ sở trong `training_store` theo thứ tự tên.

**Đáp án:**

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'training_store'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

Trước khi tạo thêm đối tượng ví dụ ở phần 7.3, kết quả dự kiến là `customers`, `order_items`, `orders`, `products` với điều kiện vai trò có đủ quyền hiển thị.

### Bài 3 — Liệt kê cột theo đúng vị trí

Viết truy vấn lấy tên, kiểu và tính nullable của mọi cột `training_store.order_items`.

**Đáp án:**

```sql
SELECT ordinal_position, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'order_items'
ORDER BY ordinal_position;
```

### Bài 4 — Phát hiện khóa chính ghép

Khóa chính của `order_items` là cột nào? Riêng `line_no` có duy nhất toàn bảng không?

**Đáp án:** khóa chính là **`(order_id, line_no)`**. `line_no` chỉ cần duy nhất **trong từng đơn**, nên nhiều đơn có thể cùng một `line_no = 1`.

### Bài 5 — Tìm tên constraint khóa ngoại

Viết SQL tìm các ràng buộc FK ở schema `training_store` bằng `information_schema.table_constraints`.

**Đáp án:**

```sql
SELECT table_name, constraint_name
FROM information_schema.table_constraints
WHERE table_schema = 'training_store'
  AND constraint_type = 'FOREIGN KEY'
ORDER BY table_name, constraint_name;
```

Trên lược đồ gốc có `fk_items_order`, `fk_items_product`, `fk_orders_customer`. Cần `pg_constraint` hoặc những view metadata liên quan để xem đầy đủ bảng/cột tham chiếu.

### Bài 6 — FK có tự tạo index không?

Một người khẳng định “đã có `FOREIGN KEY (orders.customer_id)` nên PostgreSQL chắc chắn có index thích hợp trên `orders.customer_id`”. Đúng hay sai?

**Đáp án:** Sai. FK kiểm tra toàn vẹn tham chiếu; PostgreSQL không mặc nhiên tự tạo chỉ mục cho **cột FK phía con**. Trong ví dụ đã chủ động tạo `idx_orders_customer_time` để hỗ trợ một số kiểu truy vấn theo khách và thời gian.

### Bài 7 — Tra cứu chỉ mục bằng PostgreSQL

Viết truy vấn tìm tên và định nghĩa chỉ mục của bảng `orders`.

**Đáp án:**

```sql
SELECT indexname, indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'training_store'
  AND tablename = 'orders'
ORDER BY indexname;
```

Kết quả có thể bao gồm chỉ mục từ PK và chỉ mục tự tạo `idx_orders_customer_time`.

### Bài 8 — View lấy định nghĩa từ đâu?

Cần xem truy vấn định nghĩa `v_order_lines` trong PostgreSQL. Nêu một câu lệnh phù hợp.

**Đáp án:**

```sql
SELECT pg_catalog.pg_get_viewdef(
    'training_store.v_order_lines'::regclass, true
) AS view_sql;
```

Hoặc đọc `pg_catalog.pg_views.definition` theo schema và tên view.

### Bài 9 — Cột có DEFAULT hay không?

Viết truy vấn kiểm tra `column_default` của `customers.created_at`.

**Đáp án:**

```sql
SELECT column_name, column_default
FROM information_schema.columns
WHERE table_schema = 'training_store'
  AND table_name = 'customers'
  AND column_name = 'created_at';
```

Cột được khai báo `DEFAULT CURRENT_TIMESTAMP`; DBMS có thể trình bày biểu thức mặc định dưới dạng đã chuẩn hóa lại.

### Bài 10 — Không thấy bảng trong kết quả

`information_schema.tables` không trả `training_store.orders`. Hãy nêu ít nhất ba khả năng trước khi kết luận bảng đã bị xóa.

**Đáp án:** Có thể đang kết nối **sai database**, **sai schema hoặc sai tên/case**, vai trò kết nối **không được phép nhìn thấy** đối tượng, hoặc đối tượng thuộc **loại khác** không được view ấy biểu diễn. Cần kiểm tra kết nối, quyền và catalog phù hợp.

### Bài 11 — PostgreSQL và psql

`\d+ training_store.orders` là SQL chuẩn hay lệnh của công cụ nào? Dùng được trong JDBC `PreparedStatement` không?

**Đáp án:** Là **lệnh meta của psql**, không phải SQL chuẩn. Không gửi nguyên lệnh qua JDBC như một câu SQL; có thể thay bằng các truy vấn `information_schema`/`pg_catalog`.

### Bài 12 — SQLite khác thế nào?

Nếu ứng dụng dùng SQLite thay vì PostgreSQL, có thể sử dụng `pg_catalog.pg_indexes` để xem index không?

**Đáp án:** Không. SQLite dùng `sqlite_schema` và những lệnh `PRAGMA` như `index_list`, `index_info`/`index_xinfo`. Đồng thời cần kiểm tra `PRAGMA foreign_keys` nếu muốn biết cơ chế kiểm tra FK đang được bật theo kết nối.

### Bài 13 — Metadata và số hàng chính xác

Ứng dụng muốn biết `orders` có bao nhiêu hàng thực tế theo snapshot truy vấn. Có nên dùng trực tiếp thống kê ước lượng catalog làm đáp án chính xác không?

**Đáp án:** Không. Thống kê như `pg_class.reltuples` có thể cũ hoặc chỉ ước lượng. Nếu cần số hàng chính xác trong phạm vi snapshot, dùng truy vấn `COUNT(*)` phù hợp và chấp nhận chi phí thực thi; với bảng rất lớn cần cân nhắc yêu cầu chính xác và tính kịp thời.

### Bài 14 — Kiểm tra migration

Trước khi thêm cột `channel` vào `orders`, cần tra metadata nào? Sau migration, điều gì khác ngoài sự tồn tại của tên cột cần được xác minh?

**Đáp án:** Tra `information_schema.columns` theo đúng `table_schema`, `table_name` và `column_name`. Sau migration, xác minh **kiểu, nullable, default, ràng buộc/chỉ mục liên quan, các đối tượng phụ thuộc và khả năng ứng dụng đọc/ghi**; không chỉ xem một hàng tên cột.

### Bài 15 — Catalog có biết nghiệp vụ không?

Catalog cho biết `orders.status` là một cột `VARCHAR(20)` với `CHECK` giới hạn ba trạng thái. Có thể tự suy ra ai được phép chuyển từ `confirmed` sang `cancelled` không?

**Đáp án:** Không. Catalog mô tả một phần ràng buộc dữ liệu, không đủ giải thích **phân quyền**, điều kiện chuyển trạng thái, thời hạn hoàn tiền hoặc quy trình nghiệp vụ. Cần đọc đặc tả và kiểm tra các cơ chế ứng dụng/DBMS liên quan.

## 18. Checklist khám phá cấu trúc cơ sở dữ liệu

Khi bắt đầu với một hệ thống chưa quen thuộc:

1. **Kết nối đúng nơi:** xác minh DBMS, phiên bản, database, vai trò và schema/search path.
2. **Liệt kê schema và đối tượng:** có bảng, view, materialized view hoặc đối tượng đặc thù nào?
3. **Đọc cột:** tên, thứ tự định nghĩa, kiểu, giới hạn, `NULL`, default, identity/generated.
4. **Đọc ràng buộc:** PK, UNIQUE, FK, CHECK; với FK ghép, ghi đúng ánh xạ từng cột.
5. **Vẽ quan hệ:** xác định phía tham chiếu/phía được tham chiếu, phạm vi định danh và bội số dựa trên quy tắc nghiệp vụ.
6. **Đọc chỉ mục:** tên, cột/thứ tự, unique/partial/expression; không coi index là FK.
7. **Đọc view và phụ thuộc:** view được tạo từ những bảng/cột nào, có định nghĩa tổng hợp và giới hạn cập nhật gì?
8. **Kiểm tra quyền và mức hiển thị:** kết quả có bị giới hạn bởi role không? Có cần cấp quyền an toàn để đọc metadata?
9. **Kiểm tra lịch sử migration:** đối tượng đã được triển khai đúng ở môi trường này chưa?
10. **Đối chiếu với dữ liệu thật khi cần:** metadata không thay `SELECT` hoặc công cụ thống kê để kiểm tra nội dung dữ liệu.
11. **Đánh giá hiệu năng bằng chứng cứ:** kế hoạch thực thi và số liệu vận hành, không chỉ sự tồn tại của chỉ mục.
12. **Ghi tài liệu bổ sung:** mục đích nghiệp vụ, đơn vị đo, chính sách lưu trữ, quyền, thời gian hiệu lực và người sở hữu dữ liệu.

## Ghi nhớ

**Danh mục hệ thống là nguồn metadata của DBMS về các đối tượng và cấu trúc cơ sở dữ liệu.** `information_schema` hỗ trợ nhiều truy vấn tra cứu theo hướng chuẩn SQL; `pg_catalog` cung cấp chi tiết riêng của PostgreSQL; các hệ như MySQL, SQLite và SQL Server có giao diện và công cụ tương ứng.

Để đọc một lược đồ quan hệ, hãy xác định **đúng database/schema**, tra **bảng và cột**, sau đó xem **khóa chính, khóa ngoại, ràng buộc, chỉ mục và định nghĩa view**. Đừng nhầm tên cột có hậu tố `_id` với một FK đã được khai báo; đừng coi chỉ mục là khóa ngoại; đừng lấy thứ tự cột làm định danh dữ liệu; và đừng suy ra **mọi quy tắc nghiệp vụ** chỉ từ metadata.

**Metadata giúp biết cơ sở dữ liệu đã được định nghĩa ra sao, không tự chứng minh hệ thống đang vận hành đúng toàn bộ nghiệp vụ.** Hãy kết hợp nó với migration quản lý phiên bản, phân quyền, kiểm thử, tài liệu nghiệp vụ và quan sát dữ liệu thực tế để thiết kế, kết nối và vận hành kho dữ liệu đáng tin cậy.
