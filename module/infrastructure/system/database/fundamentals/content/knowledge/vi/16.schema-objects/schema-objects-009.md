# Vòng đời và sự phụ thuộc giữa các đối tượng lược đồ

## 1. Một thay đổi nhỏ có thể ảnh hưởng cả hệ thống

Một nền tảng bán hàng lưu đơn trong bảng `shop.orders`. Ứng dụng tạo thêm:

- Một **view** `shop.order_summary` để hiển thị thông tin đơn và khách.
- Một **materialized view** `shop.daily_order_totals` để tổng hợp dữ liệu báo cáo.
- Một **index** để tìm đơn theo khách và thời gian.
- Một **trigger** gọi hàm cập nhật thời điểm sửa.
- Một **foreign key** từ dòng hàng đến đơn hàng.

Sau một thời gian, nhóm phát triển muốn đổi cấu trúc bảng `orders`. Nếu chỉ nhìn vào một bảng, việc thêm hoặc đổi cột có vẻ đơn giản. Nhưng thay đổi có thể ảnh hưởng tới view, truy vấn ứng dụng, trigger, hàm, báo cáo và quy trình triển khai.

Nếu xóa bảng bằng lệnh quá rộng, DBMS có thể xóa luôn các đối tượng phụ thuộc. Nếu đổi tên một cột mà không kiểm tra mã ứng dụng, chương trình vẫn có thể gọi tên cũ và lỗi lúc chạy. Nếu tạo view trước bảng nguồn, việc triển khai có thể thất bại vì thứ tự tạo không đúng.

Đây là bài toán về **vòng đời và sự phụ thuộc giữa các đối tượng lược đồ** (*schema objects and dependencies*).

Trong chương **Đối tượng lược đồ** của học phần **DATABASE_FUNDAMENTALS**, bài học giúp người học hiểu rằng cơ sở dữ liệu không chỉ gồm các bảng. Một hệ thống còn có nhiều đối tượng có quan hệ phụ thuộc và có vòng đời riêng.

**Sau bài học, người học có thể:**

1. Phân biệt database, schema và các đối tượng nằm trong schema.
2. Nhận diện những đối tượng phổ biến như bảng, view, materialized view, index, constraint, sequence, function, procedure, trigger, type và extension.
3. Giải thích quan hệ phụ thuộc trực tiếp và gián tiếp giữa các đối tượng.
4. Xác định thứ tự tạo, thay đổi, ngừng sử dụng và xóa đối tượng.
5. Phân biệt `DROP ... RESTRICT` và `DROP ... CASCADE`, hiểu rủi ro của việc xóa dây chuyền.
6. Dùng catalog của PostgreSQL để khảo sát một phần đồ thị phụ thuộc.
7. Thiết kế migration theo giai đoạn, giữ tương thích với ứng dụng đang chạy.
8. Quản lý quyền sở hữu, quyền truy cập và khả năng phục hồi khi thay đổi schema.

Các câu lệnh trong bài dùng **PostgreSQL**. Khái niệm đối tượng và phụ thuộc có ở nhiều DBMS, nhưng tên catalog, hành vi DDL, cú pháp và mức độ theo dõi phụ thuộc khác nhau giữa sản phẩm.

---

## 2. Database, schema và schema object

### 2.1. Ba lớp khái niệm

Trong PostgreSQL, có thể hình dung:

- **Database:** một cơ sở dữ liệu được kết nối trong một cluster PostgreSQL.
- **Schema:** không gian tên (*namespace*) bên trong database, dùng để nhóm và phân biệt các đối tượng.
- **Schema object:** đối tượng được tạo và quản lý trong database/schema, chẳng hạn bảng, view, sequence, function hoặc type.

Ví dụ:

```text
database: learning_shop
    schema: shop
        table: customers
        table: orders
        table: order_items
        view: order_summary
        sequence: ...
        function: set_updated_at()
        trigger: trg_orders_updated_at
    schema: reporting
        materialized view: daily_order_totals
```

Một database có thể có nhiều schema. Hai schema có thể chứa các đối tượng cùng tên mà không xung đột, ví dụ `shop.orders` và `archive.orders` là hai bảng khác nhau.

**Không nhầm schema với database:** tạo schema mới không đồng nghĩa tạo một database mới. Schema giúp tổ chức namespace và quyền truy cập trong cùng database.

### 2.2. Tên đầy đủ và search_path

Tên đầy đủ thường có dạng:

```sql
SELECT *
FROM shop.orders;
```

Nếu bỏ tiền tố schema:

```sql
SELECT *
FROM orders;
```

PostgreSQL tìm đối tượng theo `search_path` của phiên. Nếu nhiều schema trong đường dẫn có bảng cùng tên, đối tượng được tìm thấy đầu tiên sẽ được dùng. Điều này tiện cho câu lệnh ngắn, nhưng có thể gây nhầm lẫn khi triển khai nhiều schema.

Có thể xem đường dẫn hiện tại:

```sql
SHOW search_path;
```

Và đặt tạm cho phiên:

```sql
SET search_path TO shop, public;
```

Trong mã triển khai, migration và truy vấn quan trọng, tên đầy đủ như `shop.orders` giúp ý định rõ hơn, đặc biệt khi có nhiều schema.

### 2.3. Không phải mọi dữ liệu đều là một schema object cùng loại

Một **hàng dữ liệu** trong bảng không phải một schema object độc lập như bảng hoặc view. Ngược lại, bảng, cột, khóa, index và trigger là các thành phần được DBMS quản lý trong metadata.

Cũng cần phân biệt:

- **Schema object:** được định nghĩa trong database.
- **Database role/user:** danh tính và quyền truy cập, không phải bảng nghiệp vụ.
- **Transaction:** phạm vi thực thi các thao tác, không phải schema object.
- **SQL statement:** câu lệnh thao tác, không nhất thiết tạo ra một đối tượng lâu dài.

## 3. Các loại đối tượng lược đồ phổ biến

### 3.1. Bảng và bảng phân vùng

**Table** lưu dữ liệu theo hàng và cột. Bảng thường có:

- Kiểu dữ liệu của cột.
- Primary key, unique, foreign key và check constraints.
- Index.
- Default, identity hoặc generated column.
- Trigger và quyền truy cập.

Ví dụ:

```sql
CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Partitioned table** chia dữ liệu logic thành các partition theo một khóa phân vùng. Bảng cha định nghĩa lược đồ chung; các partition lưu những phần dữ liệu cụ thể. Partition có phụ thuộc cấu trúc vào bảng cha, và việc thay đổi hay xóa partition cần xem xét dữ liệu cùng index/constraint liên quan.

### 3.2. View

**View** là một đối tượng lưu định nghĩa truy vấn. Trong PostgreSQL, view thông thường không lưu cố định toàn bộ kết quả; truy vấn view sẽ được xử lý dựa trên các bảng/đối tượng nguồn.

```sql
CREATE VIEW shop.customer_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.full_name,
    o.created_at,
    o.status
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

View phụ thuộc vào những đối tượng được tham chiếu trong định nghĩa. Nếu bảng hoặc cột nguồn thay đổi, DBMS có thể từ chối thao tác vì view đang phụ thuộc, hoặc hành vi của view cần được kiểm tra tùy loại thay đổi.

### 3.3. Materialized view

**Materialized view** lưu kết quả truy vấn tại thời điểm tạo hoặc refresh. Nó phù hợp với báo cáo tổng hợp tốn kém nhưng chấp nhận một độ trễ cập nhật được định nghĩa.

```sql
CREATE MATERIALIZED VIEW reporting.daily_order_totals AS
SELECT
    (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS order_date,
    COUNT(*) AS order_count,
    SUM(total_vnd) AS total_vnd
FROM shop.orders
GROUP BY (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
```

Làm mới kết quả:

```sql
REFRESH MATERIALIZED VIEW reporting.daily_order_totals;
```

Materialized view có định nghĩa phụ thuộc vào nguồn và dữ liệu kết quả được lưu riêng. Sau khi bảng nguồn thay đổi, kết quả materialized view **không tự cập nhật tức thời**; phải có quy trình refresh hoặc rebuild.

### 3.4. Index

**Index** là cấu trúc hỗ trợ tìm kiếm, nối hoặc sắp xếp. Ví dụ:

```sql
CREATE INDEX idx_orders_customer_created
ON shop.orders(customer_id, created_at DESC);
```

Index phụ thuộc vào bảng và các biểu thức/cột được lập chỉ mục. Xóa bảng sẽ làm các index thuộc bảng đó bị xóa theo; không cần xóa từng index trước.

Index tăng chi phí ghi và dung lượng lưu trữ. Chỉ nên tạo dựa trên truy vấn thực tế và kế hoạch thực thi.

### 3.5. Constraint

Các ràng buộc bảo vệ dữ liệu:

- `PRIMARY KEY`: định danh hàng, duy nhất và không NULL.
- `UNIQUE`: không cho các giá trị/cặp giá trị vi phạm tính duy nhất.
- `FOREIGN KEY`: bảo đảm tham chiếu đến hàng hợp lệ.
- `CHECK`: kiểm tra điều kiện trên hàng.
- `NOT NULL`: không cho phép giá trị thiếu.

Ví dụ:

```sql
ALTER TABLE shop.orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES shop.customers(customer_id);
```

Constraint có vòng đời gắn với bảng và các cột liên quan. Khi thay đổi kiểu hoặc xóa cột, cần kiểm tra các constraint đang sử dụng cột đó.

### 3.6. Sequence và identity

**Sequence** sinh giá trị số theo yêu cầu. Cột `IDENTITY` trong PostgreSQL sử dụng sequence nội bộ để cấp giá trị.

```sql
CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL
);
```

Identity giúp ứng dụng không phải tự chọn ID. Sequence có vòng đời riêng nhưng có thể được gắn quyền sở hữu với cột; khi xóa cột/bảng sở hữu, sequence phụ thuộc có thể được xử lý theo quy tắc của DBMS.

Không đồng nhất sequence với bảng nghiệp vụ: sequence cấp số, không phải nơi lưu toàn bộ thông tin sản phẩm.

### 3.7. Function và procedure

**Function** là đối tượng có thể được gọi trong biểu thức hoặc câu lệnh phù hợp, có kiểu trả về. **Procedure** được gọi bằng `CALL` và có quy tắc thực thi riêng.

Ví dụ function:

```sql
CREATE FUNCTION shop.order_line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Function có thể được trigger gọi, hoặc được dùng trong view/truy vấn. Việc thay đổi chữ ký, kiểu trả về hay hành vi có thể ảnh hưởng tới những đối tượng và ứng dụng gọi nó.

### 3.8. Trigger

**Trigger** là quy tắc tự động chạy khi có sự kiện trên bảng/view (ví dụ INSERT, UPDATE, DELETE hoặc sự kiện DDL tùy DBMS).

Trigger trong PostgreSQL thường gắn với một bảng hoặc view và gọi một function trigger:

```sql
CREATE FUNCTION shop.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_orders_updated_at
BEFORE UPDATE ON shop.orders
FOR EACH ROW
EXECUTE FUNCTION shop.set_updated_at();
```

Trigger phụ thuộc vào bảng gắn trigger và function được gọi. Một trigger có thể làm hành vi ghi dữ liệu khó nhìn thấy nếu người vận hành chỉ đọc câu `UPDATE` ở ứng dụng; vì vậy cần quản lý trigger trong tài liệu schema và kiểm thử.

### 3.9. Type, domain và enum

PostgreSQL cho phép tạo kiểu dữ liệu tùy chỉnh, domain và enum.

```sql
CREATE DOMAIN shop.positive_quantity AS INTEGER
CHECK (VALUE > 0);

CREATE TYPE shop.order_status AS ENUM (
    'OPEN',
    'CONFIRMED',
    'CANCELLED'
);
```

Domain tái sử dụng quy tắc miền giá trị; enum giới hạn giá trị vào danh sách nhãn đã định nghĩa. Các cột sử dụng type/domain tạo ra phụ thuộc: thay đổi hoặc xóa kiểu có thể ảnh hưởng nhiều bảng, function và view.

### 3.10. Extension

**Extension** đóng gói các đối tượng và chức năng được cài đặt như một đơn vị trong PostgreSQL, ví dụ một extension cung cấp kiểu dữ liệu, function hoặc operator.

Extension có metadata và quy trình nâng cấp riêng. Không nên xóa thủ công từng thành phần của extension khi chưa hiểu cách extension quản lý chúng; thao tác cài đặt/gỡ nên dùng cơ chế `CREATE EXTENSION`, `ALTER EXTENSION` hoặc `DROP EXTENSION` thích hợp.

---

## 4. Đồ thị phụ thuộc: đối tượng nào cần đối tượng nào?

### 4.1. Dependency là gì?

Một đối tượng **A phụ thuộc vào B** khi A cần B để được định nghĩa, kiểm tra, thực thi hoặc duy trì hợp lệ theo một quy tắc của DBMS.

Ví dụ:

- View tham chiếu bảng.
- Foreign key ở bảng con tham chiếu khóa của bảng cha.
- Index thuộc về một bảng.
- Trigger gắn với bảng và gọi function.
- Cột sử dụng một kiểu dữ liệu tùy chỉnh.
- Materialized view lấy dữ liệu từ bảng nguồn.

Có thể biểu diễn bằng đồ thị có hướng. Nếu `A → B` có nghĩa “A phụ thuộc vào B”, khi tạo mới thường cần **tạo B trước A**; khi xóa thường cần **xử lý A trước B** hoặc chọn chính sách xóa dây chuyền có chủ đích.

### 4.2. Sơ đồ ví dụ

```mermaid
flowchart BT
    C["shop.customers"]
    P["shop.products"]
    O["shop.orders"]
    I["shop.order_items"]
    V["shop.customer_orders (view)"]
    M["reporting.daily_order_totals"]
    F["shop.set_updated_at()"]
    T["trg_orders_updated_at"]
    X["idx_orders_customer_created"]

    C --> O
    O --> I
    P --> I
    C --> V
    O --> V
    O --> M
    O --> T
    F --> T
    O --> X
```

Trong sơ đồ, mũi tên đi từ **đối tượng nguồn** tới **đối tượng phụ thuộc**. Vì vậy, khi lập kế hoạch tạo, thường đi theo chiều mũi tên; khi xóa, thường xử lý theo chiều ngược lại từ consumer về nguồn.

Sơ đồ là ví dụ khái niệm; đồ thị phụ thuộc thực tế còn có thể gồm schema, type, sequence, function, rule, constraint, extension và các phụ thuộc theo cột.

### 4.3. Phụ thuộc trực tiếp và gián tiếp

- **Trực tiếp:** `customer_orders` tham chiếu `customers`.
- **Gián tiếp:** một báo cáo dựa vào view; view dựa vào bảng; bảng lại dùng một domain.
- **Chuỗi phụ thuộc:** thay đổi một đối tượng ở gốc có thể ảnh hưởng nhiều tầng phía trên.
- **Phụ thuộc vòng:** A cần B trong khi B cũng cần A. Một số trường hợp có thể tạo được bằng cách chia bước, khai báo tham chiếu trì hoãn hoặc thêm đối tượng sau; nhưng vòng phụ thuộc làm thứ tự triển khai phức tạp hơn.

Khi xem xét xóa một bảng, chỉ kiểm tra những view ngay cạnh có thể chưa đủ; phải xem các phụ thuộc gián tiếp và các ứng dụng bên ngoài database.

### 4.4. Dependency trong DBMS khác với mọi phụ thuộc của ứng dụng

PostgreSQL có catalog nội bộ để theo dõi nhiều quan hệ giữa object. Tuy nhiên, không phải mọi tham chiếu văn bản hoặc hành vi runtime đều được catalog nhận biết.

Ví dụ:

- View được định nghĩa bằng truy vấn SQL có thể được DBMS theo dõi phụ thuộc tới các bảng/cột.
- Một chuỗi SQL động trong function được ghép từ text có thể chỉ được phân giải lúc chạy; DBMS không thể luôn biết trước mọi bảng mà chuỗi đó sẽ truy cập.
- Ứng dụng bên ngoài có thể gọi tên view hoặc function qua ORM, file cấu hình, job scheduler hoặc mã nguồn; database catalog không nhất thiết biết các tham chiếu ấy.

**Không dùng kết quả catalog làm danh sách duy nhất của mọi consumer.** Trước migration cần xem cả mã ứng dụng, job, báo cáo, quyền và hệ thống tích hợp.

---

## 5. Vòng đời của một đối tượng lược đồ

Có thể quản lý vòng đời theo các trạng thái vận hành sau:

```mermaid
flowchart LR
    A["Đề xuất / thiết kế"]
    B["Tạo và kiểm thử"]
    C["Đang sử dụng"]
    D["Ngừng khuyến nghị"]
    E["Đã di chuyển consumer"]
    F["Xóa có kiểm soát"]
    A --> B --> C --> D --> E --> F
    D --> C
```

Đây là **quy trình quản trị do nhóm thiết kế**, không phải trạng thái tự động được PostgreSQL gán cho mọi object.

### 5.1. Đề xuất và thiết kế

Trước khi tạo, xác định:

- Mục tiêu nghiệp vụ của object.
- Schema và tên đầy đủ.
- Chủ sở hữu và quyền truy cập.
- Các object nguồn cần tồn tại.
- Những object/ứng dụng sẽ phụ thuộc vào nó.
- Quy tắc dữ liệu và cách kiểm thử.
- Cách rollback hoặc phục hồi nếu triển khai lỗi.

Không nên tạo một view hoặc function chỉ vì “có thể dùng”; mỗi object lâu dài tạo thêm một phần cần quản lý.

### 5.2. Tạo và xác minh

Tạo đối tượng theo thứ tự phụ thuộc:

1. Schema và type/domain cần dùng.
2. Bảng nguồn và khóa.
3. Constraint, sequence/identity và index phù hợp.
4. Function cần thiết.
5. Trigger gọi function.
6. View và materialized view.
7. Quyền truy cập và consumer.

Thứ tự cụ thể tùy thiết kế; một số đối tượng có thể được tạo trong cùng migration hoặc tham chiếu được trì hoãn. Điểm cốt lõi là **đối tượng nguồn phải sẵn sàng trước đối tượng cần nó**.

### 5.3. Vận hành và thay đổi

Trong thời gian sử dụng, một object có thể cần:

- Thêm hoặc đổi cột.
- Thêm constraint.
- Tạo index.
- Thay định nghĩa view.
- Nâng cấp function hoặc extension.
- Chuyển owner hoặc cấp lại quyền.
- Chuyển dữ liệu sang object mới.

Thay đổi cấu trúc cần xem xét cả **consumer hiện tại** lẫn **consumer sẽ được triển khai sau**. Một migration thành công về mặt DDL vẫn có thể làm ứng dụng lỗi nếu code và schema không tương thích.

### 5.4. Ngừng sử dụng (deprecation)

Trước khi xóa object đang được sử dụng, nên đánh dấu nó là không còn khuyến nghị và chuyển consumer:

- Thông báo object mới hoặc API thay thế.
- Cập nhật ứng dụng, báo cáo, job và tài liệu.
- Theo dõi truy cập còn lại.
- Đặt thời hạn ngừng hỗ trợ.
- Có phương án rollback nếu consumer mới có lỗi.

PostgreSQL không tự hiểu nhãn “deprecated” theo quy trình sản phẩm. Đây là một chính sách quản trị và cần được thực thi qua migration, tài liệu, quyền hoặc công cụ theo dõi.

### 5.5. Xóa và lưu trữ

Chỉ xóa khi đã xác nhận:

- Không còn consumer cần object.
- Dữ liệu cần giữ đã được sao lưu/di chuyển theo chính sách.
- Các phụ thuộc đã được xử lý.
- Có người chịu trách nhiệm và kế hoạch rollback/restore.
- Lệnh xóa chỉ tác động đúng phạm vi.

**Xóa object không đồng nghĩa xóa dữ liệu khỏi mọi bản sao, backup hoặc hệ thống downstream.** Phải xem toàn bộ vòng đời dữ liệu, retention và quy định áp dụng.

---

## 6. Tạo đối tượng theo thứ tự phụ thuộc

### 6.1. Một ví dụ triển khai theo lớp

Ta bắt đầu với schema và các bảng chủ:

```sql
CREATE SCHEMA shop;
CREATE SCHEMA reporting;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('OPEN', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE shop.order_items (
    order_id BIGINT NOT NULL REFERENCES shop.orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES shop.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ở đây:

- `shop.orders` phụ thuộc vào `shop.customers` qua FK.
- `shop.order_items` phụ thuộc vào `shop.orders` và `shop.products`.
- Khóa ghép `(order_id,line_no)` định danh dòng trong phạm vi đơn.

Vì vậy, khi tạo mới theo thứ tự, bảng khách và sản phẩm cần có trước bảng đơn; bảng đơn và sản phẩm cần có trước bảng dòng hàng.

### 6.2. Tạo index sau khi biết truy vấn

```sql
CREATE INDEX idx_orders_customer_created
ON shop.orders(customer_id, created_at DESC);

CREATE INDEX idx_order_items_product
ON shop.order_items(product_id);
```

Index gắn với bảng cụ thể. Tên index cần có quy ước nhất quán để dễ nhận diện trong migration và catalog.

Không tạo index trước khi có lý do truy vấn; một index không cần thiết vẫn tiêu tốn dung lượng và làm tăng chi phí INSERT/UPDATE/DELETE.

### 6.3. Tạo function rồi trigger

Bảng `orders` có `updated_at`; ta muốn tự cập nhật khi hàng bị sửa:

```sql
CREATE FUNCTION shop.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_orders_updated_at
BEFORE UPDATE ON shop.orders
FOR EACH ROW
EXECUTE FUNCTION shop.set_updated_at();
```

Function phải tồn tại trước khi tạo trigger tham chiếu đến nó. Trigger lại gắn với bảng `orders`. Đây là một chuỗi phụ thuộc trực tiếp.

### 6.4. Tạo view và materialized view

```sql
CREATE VIEW shop.order_summary AS
SELECT
    o.order_id,
    o.status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;

CREATE MATERIALIZED VIEW reporting.daily_order_counts AS
SELECT
    (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS order_date,
    COUNT(*) AS order_count
FROM shop.orders
GROUP BY (created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
```

Tạo view sau bảng nguồn. Materialized view cũng dựa vào truy vấn nguồn, nhưng giữ kết quả đã tính. Khi dữ liệu đơn thay đổi, phải refresh theo chính sách báo cáo.

### 6.5. Sơ đồ thứ tự tạo

```mermaid
flowchart TD
    S["CREATE SCHEMA"]
    C["CREATE customers / products"]
    O["CREATE orders"]
    I["CREATE order_items"]
    X["CREATE indexes"]
    F["CREATE trigger function"]
    T["CREATE trigger"]
    V["CREATE view"]
    M["CREATE materialized view"]
    S --> C --> O --> I
    O --> X
    I --> X
    O --> F --> T
    O --> V
    C --> V
    O --> M
```

Sơ đồ thể hiện thứ tự phụ thuộc phổ biến, không bắt buộc mọi nhóm object phải tạo đúng thứ tự tuyến tính như hình. Điểm cốt lõi là **đối tượng nguồn phải sẵn sàng trước đối tượng cần nó**.

---

## 7. Thay đổi object: ALTER, REPLACE và giới hạn tương thích

### 7.1. Thêm cột thường tương thích hơn xóa/đổi tên

Ví dụ thêm mã tham chiếu bên ngoài:

```sql
ALTER TABLE shop.orders
ADD COLUMN external_reference TEXT;
```

Đây thường là thay đổi mở rộng: consumer cũ không đọc cột mới vẫn có thể tiếp tục hoạt động. Tuy vậy, thêm cột `NOT NULL` không có default trên bảng đã có dữ liệu hoặc thêm default tốn kém cần xem xét phiên bản PostgreSQL, quy mô bảng và cách triển khai.

### 7.2. Đổi tên cột có thể làm consumer lỗi

```sql
ALTER TABLE shop.orders
RENAME COLUMN external_reference TO source_reference;
```

Sau đổi tên, truy vấn ứng dụng còn gọi `external_reference` có thể lỗi. DBMS có thể duy trì một số dependency nội bộ theo định danh object/cột, nhưng **mã ứng dụng chứa tên cột dạng text không tự được sửa**.

Đổi tên nên được triển khai theo quy trình tương thích: thêm cột mới, chuyển ghi/đọc, backfill, xác minh rồi mới bỏ cột cũ, nếu yêu cầu không gián đoạn.

### 7.3. CREATE OR REPLACE VIEW

PostgreSQL hỗ trợ:

```sql
CREATE OR REPLACE VIEW shop.order_summary AS
SELECT
    o.order_id,
    o.status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

Lệnh này thay định nghĩa view hiện tại trong phạm vi những thay đổi được phép. Với PostgreSQL, các cột đầu ra hiện có phải giữ thứ tự, tên và kiểu tương thích; có thể thêm cột mới ở cuối trong trường hợp được hỗ trợ. Không nên giả định `CREATE OR REPLACE VIEW` cho phép tùy ý đổi tên, xóa hoặc sắp lại các cột hiện tại.

Nếu thay đổi cấu trúc kết quả không tương thích, cần thiết kế migration cho consumer và có thể tạo view phiên bản mới, chuyển consumer rồi mới loại bỏ view cũ.

### 7.4. Thay đổi function

Function được nhận diện bằng tên và chữ ký (đối số/kiểu đối số). Có thể thay thân hàm bằng `CREATE OR REPLACE FUNCTION` khi giữ chữ ký tương thích:

```sql
CREATE OR REPLACE FUNCTION shop.order_line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Đổi kiểu trả về hoặc thay đổi chữ ký có thể cần tạo function khác hoặc drop/recreate theo kế hoạch phụ thuộc. Function có thể được gọi từ view, trigger hoặc ứng dụng; phải rà soát toàn bộ consumer.

### 7.5. Đổi kiểu dữ liệu và constraint

Ví dụ thay kiểu cột:

```sql
ALTER TABLE shop.order_items
ALTER COLUMN quantity TYPE BIGINT
USING quantity::BIGINT;
```

Phải đánh giá dữ liệu hiện có, phép chuyển đổi, index, view, function và ứng dụng. Một phép cast hợp lệ về cú pháp không chứng minh thay đổi có ý nghĩa nghiệp vụ đúng.

Thêm constraint sau khi có dữ liệu:

```sql
ALTER TABLE shop.order_items
ADD CONSTRAINT ck_order_items_quantity_positive
CHECK (quantity > 0) NOT VALID;

ALTER TABLE shop.order_items
VALIDATE CONSTRAINT ck_order_items_quantity_positive;
```

Trong PostgreSQL, `NOT VALID` cho một số loại constraint như FK và CHECK cho phép hoãn kiểm tra toàn bộ dữ liệu lịch sử khi thêm; các thay đổi mới vẫn chịu quy tắc được áp dụng theo cơ chế của DBMS. Sau đó `VALIDATE CONSTRAINT` kiểm tra các hàng hiện có. Cú pháp và khả năng này cần kiểm tra theo loại constraint/phiên bản.

---

## 8. DROP: RESTRICT và CASCADE

Xóa object là một trong những thao tác cần hiểu rõ dependency nhất.

### 8.1. DROP ... RESTRICT

```sql
DROP TABLE shop.customers RESTRICT;
```

`RESTRICT` yêu cầu không xóa đối tượng nếu vẫn còn đối tượng phụ thuộc mà thao tác sẽ làm mất tính hợp lệ. Đây là cách mặc định thường gặp trong PostgreSQL nếu không ghi rõ tùy chọn.

Nếu `shop.orders` đang có FK tham chiếu `shop.customers`, hoặc view còn phụ thuộc, PostgreSQL có thể từ chối thao tác và báo các dependency liên quan.

Lỗi này không phải phiền toái cần “vượt qua” ngay; nó là tín hiệu cho thấy cần xác định consumer và kế hoạch chuyển đổi.

### 8.2. DROP ... CASCADE

```sql
DROP TABLE shop.customers CASCADE;
```

`CASCADE` cho phép xóa object đích và các đối tượng phụ thuộc mà DBMS xác định cần loại bỏ để thực hiện thao tác. Hệ quả chính xác tùy loại dependency:

- View phụ thuộc có thể bị xóa.
- Constraint FK phụ thuộc có thể bị xóa.
- Các đối tượng phụ thuộc khác có thể bị xóa theo chuỗi.

Ví dụ, xóa bảng cha được tham chiếu có thể làm mất **constraint FK ở bảng con**, nhưng không nhất thiết xóa toàn bộ bảng con. Cần đọc thông báo của DBMS và hiểu chính xác những gì bị cascade.

**Không dùng CASCADE chỉ vì RESTRICT báo lỗi.** Trước hết phải xem đối tượng nào phụ thuộc và xác định liệu chúng có cần giữ, chuyển đổi hoặc xóa cùng hay không.

### 8.3. Index và constraint do bảng sở hữu

Khi xóa một bảng, các index và constraint thuộc chính bảng đó thường được DBMS xử lý theo vòng đời bảng. Không cần drop thủ công từng index/PK/constraint trước.

Điều này khác với các đối tượng độc lập tham chiếu đến bảng, như view hoặc FK từ bảng khác. Hãy phân biệt **thành phần thuộc bảng** với **object khác phụ thuộc vào bảng**.

### 8.4. IF EXISTS không thay thế kiểm soát dependency

```sql
DROP VIEW IF EXISTS shop.order_summary;
```

`IF EXISTS` tránh lỗi chỉ vì object không tồn tại. Nó **không** có nghĩa lệnh xóa đã an toàn về nghiệp vụ, cũng không bỏ qua mọi phụ thuộc. `CASCADE` vẫn có ý nghĩa riêng nếu được dùng.

Trong migration, dùng `IF EXISTS` bừa bãi có thể che giấu việc schema ở môi trường hiện tại đã lệch so với kỳ vọng. Chỉ sử dụng khi đó là một phần của quy trình idempotent được thiết kế và kiểm chứng.

---

## 9. Khảo sát dependency bằng catalog PostgreSQL

### 9.1. Vì sao cần catalog?

PostgreSQL lưu metadata về bảng, cột, constraint, function, trigger, index, schema và dependency trong các catalog hệ thống. Một số view trong `information_schema` cung cấp cách nhìn chuẩn hóa hơn, nhưng không phải lúc nào cũng thể hiện mọi chi tiết đặc thù PostgreSQL.

Catalog hữu ích khi:

- Rà soát object trước khi drop/rename.
- Kiểm tra view và constraint đang tham chiếu bảng.
- Kiểm kê function/trigger.
- Tạo tài liệu sơ đồ phụ thuộc.
- Xác minh kết quả migration.

Catalog không tự liệt kê mọi consumer nằm trong mã ứng dụng, file cấu hình hoặc chuỗi SQL động.

### 9.2. Liệt kê các bảng trong schema

```sql
SELECT
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema IN ('shop', 'reporting')
ORDER BY table_schema, table_name;
```

Truy vấn này liệt kê các bảng/view theo metadata nhìn thấy được cho role hiện tại; nó không bao gồm mọi loại object như function, trigger hoặc sequence.

### 9.3. Xem cột và kiểu dữ liệu

```sql
SELECT
    table_schema,
    table_name,
    ordinal_position,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'shop'
ORDER BY table_name, ordinal_position;
```

Đây là cách kiểm tra hợp đồng cấu trúc của các bảng. Khi migration, có thể lưu kết quả trước/sau để đối chiếu thay đổi.

### 9.4. Liệt kê foreign key

```sql
SELECT
    ns_src.nspname AS table_schema,
    src.relname AS table_name,
    con.conname AS constraint_name,
    src_col.attname AS column_name,
    ns_ref.nspname AS referenced_schema,
    ref.relname AS referenced_table,
    ref_col.attname AS referenced_column,
    cols.ord AS column_position
FROM pg_constraint AS con
JOIN pg_class AS src
  ON src.oid = con.conrelid
JOIN pg_namespace AS ns_src
  ON ns_src.oid = src.relnamespace
JOIN pg_class AS ref
  ON ref.oid = con.confrelid
JOIN pg_namespace AS ns_ref
  ON ns_ref.oid = ref.relnamespace
JOIN LATERAL unnest(con.conkey) WITH ORDINALITY AS cols(attnum, ord)
  ON TRUE
JOIN LATERAL unnest(con.confkey) WITH ORDINALITY AS refs(attnum, ord)
  ON refs.ord = cols.ord
JOIN pg_attribute AS src_col
  ON src_col.attrelid = src.oid
 AND src_col.attnum = cols.attnum
 AND NOT src_col.attisdropped
JOIN pg_attribute AS ref_col
  ON ref_col.attrelid = ref.oid
 AND ref_col.attnum = refs.attnum
 AND NOT ref_col.attisdropped
WHERE con.contype = 'f'
  AND ns_src.nspname = 'shop'
ORDER BY src.relname, con.conname, cols.ord;
```

Kết quả giúp thấy bảng nào tham chiếu bảng nào và ghép đúng cột theo thứ tự, kể cả khi FK dùng khóa ghép. Truy vấn dùng catalog PostgreSQL nên đặc thù hơn các view chuẩn trong `information_schema`.

### 9.5. Liệt kê trigger và function được gọi

```sql
SELECT
    event_object_schema,
    event_object_table,
    trigger_name,
    action_timing,
    event_manipulation,
    action_statement
FROM information_schema.triggers
WHERE event_object_schema = 'shop'
ORDER BY event_object_table, trigger_name;
```

`action_statement` có thể cho thấy trigger gọi function nào. Tuy nhiên, để kiểm tra chi tiết function và các trigger PostgreSQL, có thể cần catalog hệ thống và quyền phù hợp.

### 9.6. Xem dependency trực tiếp bằng pg_depend

PostgreSQL có catalog `pg_depend` lưu nhiều quan hệ phụ thuộc giữa object. Có thể dùng các hàm mô tả object để xem tên dễ đọc:

```sql
SELECT
    pg_describe_object(d.classid, d.objid, d.objsubid)
        AS dependent_object,
    pg_describe_object(d.refclassid, d.refobjid, d.refobjsubid)
        AS referenced_object,
    d.deptype
FROM pg_depend AS d
WHERE d.refclassid = 'pg_class'::regclass
  AND d.refobjid = 'shop.orders'::regclass
ORDER BY dependent_object;
```

Kết quả là các dependency catalog trực tiếp có đối tượng tham chiếu là `shop.orders`. Có thể gặp view/rule, constraint hoặc object liên quan; cách mô tả phụ thuộc vào loại object và kiểu dependency.

Một số giá trị `deptype` thường gặp trong PostgreSQL:

| Mã | Ý nghĩa khái quát |
| --- | --- |
| `n` | Normal dependency: object phụ thuộc thông thường |
| `a` | Automatic dependency: object có thể được tự động xử lý khi object sở hữu bị xóa |
| `i` | Internal dependency: object nội bộ gắn chặt với object khác |
| `e` | Extension dependency: object thuộc về extension |

Đây là giải thích khái quát, không phải danh sách đầy đủ mọi kiểu dependency hoặc quy tắc drop. Hãy dùng tài liệu PostgreSQL theo phiên bản khi cần thao tác dựa trên loại dependency cụ thể.

**Giới hạn:** truy vấn trên không phải đồ thị đệ quy hoàn chỉnh. Nó chỉ lấy những bản ghi catalog có `refobjid` là bảng đích; các dependency gián tiếp và tham chiếu không được catalog ghi nhận cần được khảo sát riêng.

### 9.7. Liệt kê view trong schema

```sql
SELECT
    schemaname,
    viewname,
    definition
FROM pg_views
WHERE schemaname = 'shop'
ORDER BY viewname;
```

Đọc định nghĩa giúp xác định bảng/cột nguồn. Với materialized view, có catalog/view tương ứng; cần phân biệt view thông thường với materialized view vì cách lưu kết quả và refresh khác nhau.

---

## 10. Thay đổi schema an toàn khi ứng dụng vẫn đang chạy

### 10.1. Expand – migrate – contract

Một chiến lược phổ biến là triển khai thay đổi theo ba giai đoạn:

```mermaid
flowchart LR
    A["EXPAND<br/>Thêm cấu trúc mới, giữ cấu trúc cũ"]
    B["MIGRATE<br/>Chuyển consumer, backfill, đối soát"]
    C["CONTRACT<br/>Ngừng và xóa cấu trúc cũ"]
    A --> B --> C
```

**Expand:**

- Thêm cột/bảng/view mới.
- Giữ cấu trúc cũ để ứng dụng đang chạy vẫn tương thích.
- Thêm index/constraint theo cách phù hợp với quy mô dữ liệu.
- Triển khai code có thể đọc/ghi cấu trúc mới và cũ khi cần.

**Migrate:**

- Backfill dữ liệu lịch sử.
- Chuyển từng consumer sang cấu trúc mới.
- Kiểm tra số hàng, NULL, giá trị khác biệt và kết quả truy vấn.
- Theo dõi lỗi và khả năng rollback.

**Contract:**

- Xác nhận không còn consumer dùng cấu trúc cũ.
- Ngừng ghi cấu trúc cũ.
- Xóa cột/bảng/view cũ trong migration riêng.
- Chỉ dùng `CASCADE` nếu các dependency đã được hiểu và có chủ đích.

### 10.2. Ví dụ đổi tên cột theo giai đoạn

Giả sử `orders.external_reference` cần đổi thành `source_reference`.

Một quy trình tương thích có thể là:

1. Thêm `source_reference` mới.
2. Cập nhật ứng dụng để ghi đồng bộ cả hai cột trong giai đoạn chuyển tiếp, hoặc chuyển ghi theo một nguồn duy nhất có trigger/logic rõ.
3. Backfill dữ liệu cũ.
4. Đối soát hai cột và chuyển các consumer đọc sang cột mới.
5. Theo dõi để chắc chắn không còn truy vấn dùng cột cũ.
6. Xóa cột cũ trong một migration sau.

Không nên để hai cột cùng là nguồn ghi độc lập lâu dài; chúng sẽ có nguy cơ lệch nhau. Cần xác định **một nguồn quyết định** trong giai đoạn chuyển đổi và quy tắc đồng bộ rõ.

### 10.3. Thêm FK trên bảng lớn

Trên bảng lớn, thêm FK có thể yêu cầu kiểm tra dữ liệu lịch sử và ảnh hưởng đến hoạt động. PostgreSQL hỗ trợ mô hình triển khai theo giai đoạn với `NOT VALID` rồi `VALIDATE CONSTRAINT`:

```sql
ALTER TABLE shop.order_items
ADD CONSTRAINT fk_order_items_product
FOREIGN KEY (product_id)
REFERENCES shop.products(product_id)
NOT VALID;

ALTER TABLE shop.order_items
VALIDATE CONSTRAINT fk_order_items_product;
```

Trước khi dùng, phải kiểm tra dữ liệu hiện có, phiên bản PostgreSQL, thời gian khóa và tải thực tế. `NOT VALID` không có nghĩa constraint bị bỏ qua cho mọi ghi mới; nó cho phép trì hoãn việc xác nhận toàn bộ hàng cũ theo cơ chế PostgreSQL.

### 10.4. Tạo index trên bảng đang phục vụ

PostgreSQL hỗ trợ:

```sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON shop.orders(created_at);
```

`CONCURRENTLY` giúp giảm một số dạng khóa cản trở INSERT/UPDATE/DELETE trong lúc tạo index, nhưng có thêm chi phí và giới hạn. Đặc biệt, `CREATE INDEX CONCURRENTLY` không được chạy trong transaction block thông thường.

Do đó, không phải mọi migration đều có thể gói nguyên vẹn trong một `BEGIN ... COMMIT`. Công cụ migration cần hỗ trợ bước chạy ngoài transaction cho lệnh có yêu cầu đó.

---

## 11. Dependency và thứ tự rollback

### 11.1. Thứ tự tạo và thứ tự xóa thường ngược nhau

Nếu `view A` phụ thuộc `table B`, thường cần:

- Tạo B trước A.
- Khi xóa, xóa A trước B hoặc dùng `CASCADE` nếu muốn xóa dây chuyền đã được duyệt.

Nếu trigger phụ thuộc function, function phải có trước khi tạo trigger. Khi gỡ, xóa trigger trước function nếu function còn được dùng ở nơi khác.

### 11.2. Rollback migration không luôn là DROP ngược máy móc

Một migration có thể:

- Thêm cột và backfill dữ liệu.
- Chuyển ứng dụng sang cột mới.
- Ghi thêm dữ liệu mới trong nhiều ngày.
- Xóa cột cũ sau khi chuyển đổi.

Nếu chỉ chạy lệnh `DROP COLUMN` ngược lại, dữ liệu đã phát sinh ở cột mới có thể mất. Rollback cần kế hoạch **khôi phục dữ liệu hoặc chuyển ngược** nếu mục tiêu là trở về phiên bản cũ.

Một số thay đổi có thể không đảo ngược hoàn toàn (ví dụ xóa dữ liệu hoặc chuyển đổi có mất thông tin). Cần backup, migration bù (*compensating migration*) và quyết định rõ điểm không thể quay lại.

### 11.3. Transactional DDL và ngoại lệ

PostgreSQL hỗ trợ giao dịch cho nhiều lệnh DDL, nên có thể gom các thay đổi liên quan trong transaction để commit/rollback cùng nhau.

Tuy nhiên, có những lệnh/hoạt động bị giới hạn trong transaction block, ví dụ `CREATE INDEX CONCURRENTLY`. Một số thao tác vận hành có thời gian chạy dài hoặc ảnh hưởng lock cần được tách ra.

**Không khẳng định “mọi DDL đều transactional” hoặc “mọi migration luôn rollback được”.** Kiểm tra từng câu lệnh và phiên bản DBMS.

---

## 12. Quyền sở hữu và quyền truy cập là một phần của vòng đời

### 12.1. Owner và privileges khác nhau

**Owner** là role sở hữu object và có quyền quản lý object theo quy tắc PostgreSQL. **Privilege** là quyền được cấp cho role khác, ví dụ SELECT, INSERT, UPDATE, DELETE hoặc EXECUTE.

Ví dụ:

```sql
GRANT USAGE ON SCHEMA shop TO app_reader;
GRANT SELECT ON shop.orders TO app_reader;
GRANT SELECT ON shop.order_items TO app_reader;

GRANT USAGE ON SCHEMA shop TO app_writer;
GRANT SELECT, INSERT, UPDATE ON shop.orders TO app_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON shop.order_items TO app_writer;
```

`USAGE` trên schema cho phép truy cập tên object trong schema theo quyền phù hợp; nó không tự cấp quyền SELECT trên mọi bảng. Quyền schema và quyền object cần được xét riêng.

### 12.2. Default privileges

Đối tượng mới tạo trong schema không tự động nhận mọi quyền mà object cũ đang có. Có thể cấu hình default privileges cho role tạo object:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE app_owner
IN SCHEMA shop
GRANT SELECT ON TABLES TO app_reader;
```

Default privileges gắn với **role tạo object** và schema cụ thể; không nên giả định cấu hình của một role tự áp dụng cho mọi role khác.

### 12.3. Đổi owner hoặc xóa role

Một object có owner. Khi đổi owner, cấp quyền hoặc xóa role, phải kiểm tra:

- Object nào role sở hữu?
- Role có đang là owner của schema, function, sequence hay extension không?
- Quyền đã cấp cho role còn cần thiết không?
- Ứng dụng/job nào đang dùng role đó?

PostgreSQL thường không cho drop role còn sở hữu object hoặc còn privilege/dependency; cần chuyển ownership hoặc xử lý grant/revoke có kiểm soát. Tránh dùng `DROP OWNED` hay các thao tác diện rộng khi chưa kiểm kê vì phạm vi có thể lớn hơn một bảng.

### 12.4. Bảo vệ search_path và function

Function chạy với quyền của invoker hoặc definer tùy khai báo. Function `SECURITY DEFINER` cần đặc biệt cẩn trọng về quyền, `search_path` và việc phân giải tên object để tránh đối tượng giả mạo trong schema không đáng tin.

Một function bảo mật cần:

- Owner chuyên dụng và quyền tối thiểu.
- Schema được kiểm soát.
- Tên object đầy đủ hoặc search_path an toàn.
- Không cho role không tin cậy tạo object trong schema nằm trong search_path nhạy cảm.
- Kiểm thử quyền gọi và quyền truy cập dữ liệu.

Đây là phần vòng đời object liên kết trực tiếp với an toàn dữ liệu và vận hành.

---

## 13. Những loại dependency khó nhìn thấy

### 13.1. SQL động trong function

Ví dụ:

```sql
CREATE FUNCTION shop.read_table_by_name(p_table TEXT)
RETURNS SETOF RECORD
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT * FROM ' || quote_ident(p_table);
END;
$$;
```

Function này chọn bảng theo tên truyền vào lúc chạy. DBMS không thể liệt kê trước mọi bảng sẽ được truy cập như một dependency tĩnh thông thường.

Ngoài vấn đề dependency, ghép tên object từ input cũng cần kiểm soát whitelist/schema và quyền truy cập. `quote_ident` giúp quote identifier đúng cú pháp, nhưng **không** tự xác thực rằng người gọi được phép chọn mọi bảng.

### 13.2. Function body dạng chuỗi

Trong PostgreSQL, nhiều function được khai báo với body là chuỗi văn bản. Dependency đến object được tham chiếu bên trong body không phải lúc nào cũng được theo dõi đầy đủ như dependency của view. SQL-standard function body được phân tích tại thời điểm định nghĩa trong các trường hợp được hỗ trợ có thể có khả năng theo dõi khác.

Do đó, khi thay đổi bảng hoặc function, phải tìm cả tham chiếu trong mã function, job và ứng dụng; không chỉ dựa vào `pg_depend`.

### 13.3. Tên object được lưu trong cấu hình ngoài database

Một job scheduler có thể chứa câu lệnh:

```text
REFRESH MATERIALIZED VIEW reporting.daily_order_counts;
```

DBMS không nhất thiết biết scheduler bên ngoài đang gọi object này. Xóa materialized view có thể không báo lỗi từ catalog dependency nhưng job chạy lần sau sẽ thất bại.

Tương tự, ORM, dashboard BI, notebook, file SQL và pipeline ETL có thể chứa tên bảng/view trong mã nguồn hoặc cấu hình.

### 13.4. Dependency theo dữ liệu không giống dependency schema

Một báo cáo có thể phụ thuộc **ý nghĩa** của dữ liệu hơn là một object cụ thể. Ví dụ báo cáo doanh thu dựa trên các đơn `PAID` nhưng không chứa tham chiếu trực tiếp tới bảng thanh toán vì dữ liệu đã được đồng bộ sang bảng khác.

Đây là dependency nghiệp vụ/data lineage. Quản lý nó cần catalog dữ liệu, tài liệu metric, owner và kiểm thử, không chỉ metadata của DBMS.

---

## 14. Quản lý migration và phiên bản schema

### 14.1. Migration là thay đổi có phiên bản

Một migration nên có:

- ID/phiên bản duy nhất.
- Mục tiêu và lý do.
- Các object được thêm/sửa/xóa.
- Thứ tự thực thi.
- Điều kiện trước và sau.
- Cách kiểm chứng.
- Rủi ro lock/dữ liệu.
- Kế hoạch rollback hoặc phục hồi.

Ví dụ tên migration:

```text
V001__create_shop_schema.sql
V002__add_order_status.sql
V003__create_order_summary_view.sql
V004__add_orders_customer_created_index.sql
V005__deprecate_old_order_view.sql
```

Đây là quy ước tên minh họa, không phải yêu cầu bắt buộc của PostgreSQL hay một công cụ migration cụ thể.

### 14.2. Không sửa migration đã chạy tùy tiện

Nếu migration V002 đã chạy ở một môi trường, sửa file V002 trong repository có thể khiến môi trường mới tạo schema khác với môi trường cũ. Nên tạo migration mới để sửa đổi; công cụ quản lý migration có thể ghi checksum nhằm phát hiện file đã bị thay đổi sau khi áp dụng.

### 14.3. Schema drift

**Schema drift** xảy ra khi cấu trúc thực tế khác với cấu trúc được mong đợi từ mã migration hoặc định nghĩa schema:

- Một môi trường có cột bổ sung do thao tác thủ công.
- Index bị thiếu ở production.
- Constraint được tắt hoặc chưa validate.
- View được sửa trực tiếp nhưng migration không ghi nhận.
- Phiên bản function khác nhau giữa môi trường.

Cần so sánh metadata và quản lý DDL qua quy trình được kiểm soát; không dùng thao tác thủ công trong production như con đường thay đổi thường xuyên.

### 14.4. Mẫu kiểm tra trước/sau migration

Một checklist thực tế:

1. Xác nhận database, schema và role đang kết nối.
2. Kiểm tra phiên bản migration hiện tại.
3. Kiểm kê object và dependency bị tác động.
4. Kiểm tra dữ liệu cũ, khóa, NULL và bản ghi trùng.
5. Thực thi migration theo thứ tự và lock budget.
6. Xác minh cấu trúc, constraint, index, view, trigger và quyền.
7. Chạy truy vấn nghiệp vụ mẫu.
8. Theo dõi lỗi ứng dụng, thời gian truy vấn và replication lag.
9. Ghi nhận kết quả và cập nhật tài liệu.

---

## 15. Ví dụ: thay một view cũ bằng view mới

Giả sử ứng dụng đang dùng `shop.order_summary`. Ta muốn bổ sung `customer_email`.

### 15.1. Kiểm tra định nghĩa hiện tại

```sql
SELECT schemaname, viewname, definition
FROM pg_views
WHERE schemaname = 'shop'
  AND viewname = 'order_summary';
```

Đọc định nghĩa và xác định consumer trước khi thay đổi.

### 15.2. Thay định nghĩa theo hướng tương thích

Nếu chỉ thêm một cột ở cuối và đáp ứng quy tắc của `CREATE OR REPLACE VIEW`, có thể:

```sql
CREATE OR REPLACE VIEW shop.order_summary AS
SELECT
    o.order_id,
    o.status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

Các consumer cũ chọn tên cột cụ thể vẫn có thể tiếp tục hoạt động. Consumer dùng `SELECT *` hoặc phụ thuộc số lượng/thứ tự cột phải được kiểm tra.

### 15.3. Khi cần thay đổi không tương thích

Nếu muốn đổi tên hoặc bỏ cột cũ, có thể tạo view phiên bản mới:

```sql
CREATE VIEW shop.order_summary_v2 AS
SELECT
    o.order_id,
    o.status AS order_status,
    o.created_at,
    c.customer_id,
    c.full_name AS customer_name,
    c.email AS customer_email
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id;
```

Sau đó chuyển consumer sang `order_summary_v2`, theo dõi việc sử dụng view cũ, rồi mới drop view cũ khi không còn phụ thuộc. Đổi tên view cũ thành tên archive có thể hữu ích trong một số quy trình, nhưng cũng cần xét dependency và quyền.

---

## 16. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi schema là database | Tổ chức namespace và quyền bị hiểu sai | Phân biệt database, schema và object |
| Tưởng bảng là toàn bộ schema | Bỏ sót view, index, function, trigger, type | Kiểm kê các loại object liên quan |
| Tạo view trước bảng nguồn | DDL thất bại vì dependency chưa tồn tại | Tạo theo thứ tự nguồn trước, consumer sau |
| Drop bảng với CASCADE để “dọn nhanh” | Có thể xóa view/constraint/object phụ thuộc | Khảo sát dependency và dùng RESTRICT trước |
| Cho rằng RESTRICT phát hiện mọi tham chiếu ứng dụng | SQL động/job/ORM có thể không được catalog theo dõi | Rà soát mã nguồn, scheduler và data lineage |
| Đổi tên cột mà không chuyển consumer | Ứng dụng cũ lỗi lúc chạy | Expand–migrate–contract |
| Nghĩ CREATE OR REPLACE VIEW đổi được mọi cột tùy ý | Có giới hạn tương thích cột đầu ra | Dùng view phiên bản mới nếu cần đổi không tương thích |
| Xóa function đang được trigger gọi | Trigger hoặc thao tác ghi có thể lỗi | Kiểm tra và gỡ trigger/consumer theo thứ tự |
| Quên refresh materialized view | Báo cáo hiển thị dữ liệu cũ | Đặt lịch refresh, SLA và đối soát |
| Nghĩ FK tự tạo index phía con | Một số truy vấn/xóa/cập nhật có thể chậm | Cân nhắc index riêng theo workload |
| Xóa role khi vẫn sở hữu object | Lệnh bị từ chối hoặc cần xử lý nhiều object | Kiểm kê và chuyển ownership/grants |
| Dùng IF EXISTS để che schema drift | Migration có thể bỏ qua sai lệch môi trường | Kiểm tra trạng thái trước và sau migration |
| Sửa migration cũ đã chạy | Các môi trường tạo schema khác nhau | Tạo migration mới có version |
| Nghĩ mọi DDL đều rollback được | Một số lệnh có giới hạn transaction | Kiểm tra từng lệnh và kế hoạch triển khai |
| Không kiểm tra object ngoài database | Job hoặc ứng dụng lỗi sau khi drop | Rà soát consumer và tài liệu phụ thuộc |
| Coi CASCADE là xóa toàn bộ mọi bảng liên quan | Hiểu sai phạm vi xóa thực tế | Đọc dependency cụ thể và thông báo DBMS |
| Chỉ backup bảng mà bỏ function/view/schema | Khôi phục không tái tạo được hành vi ứng dụng | Backup/restore cả schema, metadata và cấu hình liên quan |

---

## 17. Bài tập vận dụng

### Bài 1 — Phân loại object

Một hệ thống có `customers`, `orders`, `order_summary`, `idx_orders_created`, `set_updated_at()` và `trg_orders_updated_at`.

**Yêu cầu:** Phân loại từng object và mô tả object nào phụ thuộc object nào.

**Gợi ý:**

- `customers`, `orders`: table.
- `order_summary`: view.
- `idx_orders_created`: index trên bảng orders.
- `set_updated_at()`: function.
- `trg_orders_updated_at`: trigger gắn bảng orders và gọi function.

### Bài 2 — Xác định thứ tự tạo

Một view nối bảng A với B; bảng B có FK tham chiếu bảng C; trigger trên A gọi function F.

**Yêu cầu:** Đề xuất thứ tự tạo cơ bản.

**Gợi ý:** Tạo schema/type cần thiết trước; tạo C rồi B; tạo A; tạo F trước trigger; cuối cùng tạo trigger và view khi các bảng nguồn đã tồn tại. Nếu có dependency vòng, cần chia bước hoặc thiết kế lại.

### Bài 3 — RESTRICT hay CASCADE?

Bảng `customers` được bảng `orders` tham chiếu bằng FK và view `customer_orders` cũng đọc bảng `customers`.

**Câu hỏi:** `DROP TABLE customers RESTRICT` có thể xảy ra điều gì? `CASCADE` có thể ảnh hưởng object nào?

**Gợi ý:** RESTRICT từ chối khi dependency còn tồn tại. CASCADE có thể xóa view và FK phụ thuộc; FK bị xóa không đồng nghĩa toàn bộ bảng orders bị xóa. Cần xác nhận thông báo cụ thể của DBMS.

### Bài 4 — Thêm cột vào view

Một ứng dụng dùng `SELECT order_id, status FROM shop.order_summary`. Nhóm muốn thêm `customer_email` vào cuối view.

**Yêu cầu:** Vì sao `CREATE OR REPLACE VIEW` có thể phù hợp hơn drop/create? Consumer nào vẫn cần kiểm tra?

**Gợi ý:** Giữ các cột hiện tại cùng tên, thứ tự và kiểu, rồi thêm cột ở cuối là trường hợp phù hợp với giới hạn PostgreSQL. Consumer `SELECT *`, serializer hoặc contract dựa số cột cần kiểm tra.

### Bài 5 — Dependency catalog có đủ không?

Một function ghép câu SQL động từ tên bảng nhận vào tham số. `pg_depend` không hiển thị bảng cụ thể mà function sẽ truy cập.

**Câu hỏi:** Vì sao? Cần rà soát thêm những gì?

**Gợi ý:** Tên bảng chỉ được phân giải lúc chạy, catalog không thể biết mọi giá trị input. Rà soát mã function, caller, cấu hình, quyền và job; kiểm soát whitelist tên object.

### Bài 6 — Thay đổi cột không gián đoạn

Một ứng dụng cần đổi `external_reference` thành `source_reference`, đang có nhiều phiên bản ứng dụng chạy đồng thời.

**Yêu cầu:** Đề xuất quy trình expand–migrate–contract.

**Gợi ý:** Thêm cột mới, triển khai logic tương thích và một nguồn ghi rõ ràng, backfill, đối soát, chuyển consumer đọc, theo dõi, rồi drop cột cũ trong migration riêng.

### Bài 7 — Materialized view cũ

Bảng orders đã có đơn mới nhưng báo cáo từ `daily_order_counts` chưa thay đổi.

**Câu hỏi:** Có nhất thiết là lỗi dependency không? Cần thao tác nào và cần kiểm tra điều gì?

**Gợi ý:** Materialized view lưu kết quả tại lần refresh, nên có thể chỉ là dữ liệu chưa được refresh. Chạy refresh theo lịch/quy trình; kiểm tra định nghĩa, quyền, thời gian refresh và độ trễ chấp nhận.

### Bài 8 — Trigger và function

Một lệnh UPDATE bảng orders thất bại sau khi function trigger bị đổi chữ ký.

**Yêu cầu:** Giải thích chuỗi phụ thuộc và cách triển khai thay đổi an toàn.

**Gợi ý:** Trigger gọi function với chữ ký phù hợp; đổi chữ ký có thể làm trigger không gọi được. Tạo function phiên bản mới hoặc cập nhật trigger theo migration có kiểm soát, kiểm thử trước khi bỏ function cũ.

### Bài 9 — Index và FK

Bảng `order_items` có FK `product_id` tới `products`, nhưng truy vấn tìm dòng hàng theo `product_id` chậm.

**Câu hỏi:** Vì sao FK chưa chắc đã tạo index phía `order_items`? Cần làm gì?

**Gợi ý:** PostgreSQL không tự tạo index trên cột tham chiếu chỉ vì có FK. Đo workload và tạo index `order_items(product_id)` nếu phù hợp.

### Bài 10 — Dọn schema và backup

Nhóm muốn drop schema cũ sau khi chuyển ứng dụng sang schema mới.

**Yêu cầu:** Liệt kê những kiểm tra tối thiểu trước khi xóa.

**Gợi ý:** Kiểm kê object và dependency, consumer trong ứng dụng/job/BI, dữ liệu cần lưu, grants/owner, migration trạng thái, backup/restore, thông báo drop cascade và kế hoạch rollback.

---

## 18. Bảng tự kiểm trước khi thay đổi schema

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Object thuộc database/schema nào? | Tên đầy đủ và môi trường đã xác nhận |
| Object có owner và quyền gì? | Role sở hữu, grants, default privileges |
| Nó phụ thuộc vào object nào? | Dependency catalog và mã/consumer liên quan |
| Có object nào phụ thuộc vào nó? | View, FK, trigger, function, job và báo cáo |
| Thay đổi có tương thích consumer cũ không? | Contract API/SQL, kiểm thử ứng dụng |
| DDL có yêu cầu lock hoặc transaction đặc biệt? | Đánh giá thời gian và điều kiện lệnh |
| Dữ liệu hiện tại có đáp ứng constraint mới? | Kiểm tra NULL, trùng, FK mồ côi, miền giá trị |
| Có migration có version? | Script, thứ tự, checksum và lịch sử áp dụng |
| Có kế hoạch rollback/restore? | Backup, migration bù và điểm không thể quay lại |
| Có kiểm tra sau migration? | Object, quyền, truy vấn, dữ liệu, hiệu năng |
| Đã xử lý object ngừng sử dụng? | Consumer chuyển xong và theo dõi xác nhận |
| Có cần refresh/rebuild bản dẫn xuất? | Lịch refresh, đối soát và SLA |

---

## 19. Ghi nhớ

Một database đang vận hành là **một hệ sinh thái đối tượng có phụ thuộc**, không phải tập hợp các bảng độc lập.

- **Schema** là namespace; **schema objects** gồm bảng, view, materialized view, index, constraint, sequence, function, trigger, type và nhiều thành phần khác.
- **Dependency** mô tả object nào cần object nào. Khi tạo, thường tạo nguồn trước consumer; khi xóa, xử lý consumer trước nguồn hoặc dùng CASCADE có chủ đích.
- **RESTRICT** giúp ngăn xóa object còn dependency được DBMS nhận diện; **CASCADE** có thể xóa dây chuyền các object/constraint phụ thuộc. Cả hai không thay thế việc kiểm tra consumer bên ngoài database.
- **Catalog** giúp khảo sát metadata nhưng không biết mọi tham chiếu trong SQL động, ứng dụng, job và báo cáo.
- **Migration an toàn** thường đi theo expand–migrate–contract, có kiểm tra dữ liệu, quyền, lock, tương thích và khả năng phục hồi.
- **Vòng đời object** cần owner, quyền truy cập, tài liệu, kiểm thử, ngừng sử dụng và quy trình xóa.

Hiểu vòng đời và sự phụ thuộc giữa các đối tượng lược đồ giúp người học thiết kế, thay đổi và vận hành cơ sở dữ liệu có kiểm soát. Đây là phần nền tảng để kết nối mô hình quan hệ, SQL, khóa và ràng buộc toàn vẹn với giao dịch, truy cập đồng thời, chỉ mục, sao lưu và vận hành kho dữ liệu trong **DATABASE_FUNDAMENTALS**.
