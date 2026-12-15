# Toàn vẹn miền giá trị, toàn vẹn thực thể và toàn vẹn tham chiếu

## 1. Vì sao cơ sở dữ liệu cần ràng buộc toàn vẹn?

Giả sử một cửa hàng lưu đơn hàng trong cơ sở dữ liệu. Có ba lỗi có thể xảy ra:

1. Một dòng hàng có `quantity = -5` hoặc `status = 'DA_THANH_TOAN_NHAM'`.
2. Hai khách hàng có cùng một mã định danh, hoặc một đơn hàng không có định danh.
3. Một đơn hàng trỏ tới `customer_id = 999` nhưng không tồn tại khách hàng 999.

Cả ba đều làm dữ liệu không đáng tin, nhưng **khác nhau về loại quy tắc bị vi phạm**. Trong mô hình quan hệ, ta phân biệt:

- **Toàn vẹn miền giá trị (domain integrity):** giá trị của thuộc tính phải thuộc kiểu, miền và điều kiện hợp lệ.
- **Toàn vẹn thực thể (entity integrity):** mỗi bản ghi phải có cách định danh duy nhất và không thiếu giá trị của khóa chính.
- **Toàn vẹn tham chiếu (referential integrity):** liên kết giữa các bản ghi phải trỏ đến các bản ghi đích hợp lệ, theo quy tắc đã khai báo.

Đây là ba nền tảng của chương **Ràng buộc toàn vẹn** trong học phần **DATABASE_FUNDAMENTALS**. Chúng kết nối thiết kế bảng, khóa, mô hình quan hệ, SQL, giao dịch và truy cập đồng thời. Hiểu rõ cả ba giúp phát hiện lỗi ngay tại nơi dữ liệu được ghi, thay vì chỉ phát hiện khi truy vấn hoặc báo cáo đã sai.

**Mục tiêu sau bài học:** người học có thể phân biệt ba loại toàn vẹn; lựa chọn `DATA TYPE`, `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY` và `FOREIGN KEY`; giải thích các lựa chọn `ON DELETE`/`ON UPDATE`; đọc lỗi vi phạm và xác định quy tắc nghiệp vụ nào cần cơ chế bổ sung.

Các ví dụ thực hành dùng **PostgreSQL**. Nguyên tắc tương tự có trong nhiều hệ quản trị quan hệ, nhưng tên kiểu dữ liệu, cách quản lý `NULL`, cú pháp và một số tùy chọn ràng buộc thay đổi theo DBMS.

## 2. Ba loại toàn vẹn khác nhau ở đâu?

| Loại toàn vẹn | Câu hỏi phải trả lời | Công cụ SQL thường dùng | Ví dụ lỗi |
| --- | --- | --- | --- |
| **Miền giá trị** | Một trường được phép chứa giá trị gì? | Kiểu dữ liệu, `NOT NULL`, `CHECK`, `DEFAULT`, đôi khi `DOMAIN` | Số lượng âm; trạng thái ngoài danh sách |
| **Thực thể** | Làm sao phân biệt từng hàng? | `PRIMARY KEY`, khóa ghép; `UNIQUE` và `NOT NULL` cho các khóa thay thế | Hai đơn cùng `order_id`; khóa chính NULL |
| **Tham chiếu** | Một bản ghi được phép liên kết đến bản ghi nào? | `FOREIGN KEY`, tùy chọn cập nhật/xóa bản ghi đích | Đơn hàng trỏ tới khách không tồn tại |

**Ràng buộc toàn vẹn (integrity constraint)** là quy tắc DBMS có thể kiểm tra khi thực hiện thao tác ghi. Ví dụ, ứng dụng gửi lệnh `INSERT` tạo dòng hàng có số lượng âm: nếu bảng có `CHECK (quantity > 0)`, DBMS từ chối lệnh, dù dữ liệu đến từ giao diện web, API nội bộ hay một script nhập dữ liệu.

Không nên coi ràng buộc là toàn bộ luật nghiệp vụ. Những quy tắc liên quan **nhiều hàng, nhiều bảng, trạng thái theo thời gian hoặc nguồn ngoài DBMS** có thể cần giao dịch, câu lệnh có điều kiện, trigger hoặc logic nghiệp vụ được thiết kế cẩn thận.

```mermaid
flowchart TB
    A["Lệnh INSERT / UPDATE / DELETE"] --> B["Kiểm tra kiểu và miền giá trị"]
    B --> C["Kiểm tra khóa và định danh"]
    C --> D["Kiểm tra liên kết tham chiếu"]
    D --> E["Các quy tắc nghiệp vụ bổ sung"]
    E --> F["Chấp nhận thay đổi theo giao dịch"]
    B -. "Sai" .-> X["Từ chối thao tác"]
    C -. "Sai" .-> X
    D -. "Sai" .-> X
    E -. "Sai" .-> X
```

Sơ đồ trình bày **các nhóm kiểm tra theo ý nghĩa**, không khẳng định DBMS luôn kiểm tra theo đúng thứ tự thực thi này. Ràng buộc `DEFERRABLE` có thể được kiểm tra vào cuối giao dịch trong những trường hợp được hỗ trợ.

## 3. Toàn vẹn miền giá trị: kiểu dữ liệu là lớp bảo vệ đầu tiên

Miền giá trị (*domain*) là tập giá trị được xem là hợp lệ đối với một thuộc tính. Miền có thể được giới hạn bằng **kiểu dữ liệu**, khả năng cho phép `NULL` và những điều kiện do nghiệp vụ đặt ra.

Ví dụ, một hệ thống bán hàng có:

| Thuộc tính | Kiểu dữ liệu đề xuất | Điều kiện hợp lệ |
| --- | --- | --- |
| `quantity` | `INTEGER` | Lớn hơn 0 |
| `unit_price_vnd` | `BIGINT` | Không âm |
| `status` | `TEXT` | Chỉ `PENDING`, `PAID` hoặc `CANCELLED` |
| `placed_at` | `TIMESTAMPTZ` | Phải có thời điểm đặt |
| `paid_at` | `TIMESTAMPTZ` | Có thể thiếu khi đơn chưa thanh toán |
| `email` | `TEXT` | Bắt buộc; quy tắc định dạng thực tế do ứng dụng xác định |

### 3.1. Kiểu dữ liệu loại bỏ những giá trị sai loại

```sql
CREATE TABLE demo_type_rules (
    quantity INTEGER NOT NULL,
    price_vnd BIGINT NOT NULL
);
```

Nếu cố đưa văn bản không chuyển đổi được thành số vào cột `quantity`, PostgreSQL sẽ báo lỗi. Tuy nhiên, **`INTEGER` vẫn cho phép số âm và số 0**; chỉ khai báo kiểu chưa đủ cho mọi quy tắc nghiệp vụ.

Với tiền VND không dùng phần thập phân trong ví dụ, `BIGINT` là lựa chọn đơn giản để tránh sai số biểu diễn của kiểu số thực. Với đơn vị tiền có phần lẻ, thường dùng `NUMERIC(p, s)` theo quy tắc làm tròn đã thống nhất. Việc chọn kiểu phải dựa trên **ý nghĩa và giới hạn của dữ liệu**.

### 3.2. NOT NULL: bắt buộc phải có giá trị

```sql
CREATE TABLE demo_required_values (
    record_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    note TEXT
);
```

`display_name` phải khác `NULL`; `note` có thể là `NULL`. Tuy nhiên:

- `NULL` là thiếu/không biết/không áp dụng theo ngữ cảnh.
- `''` là chuỗi rỗng. Trong PostgreSQL, chuỗi rỗng **khác NULL**.
- `0` là số không; không đồng nghĩa với `NULL`.

Vì vậy, `NOT NULL` **không tự chặn** `display_name = ''` hoặc chuỗi toàn dấu cách. Nếu điều đó vi phạm nghiệp vụ, cần kiểm tra thêm, ví dụ `CHECK (length(btrim(display_name)) > 0)` trong PostgreSQL. Cần cân nhắc quy tắc Unicode và không gian trắng phù hợp nếu dữ liệu tên có yêu cầu phức tạp.

### 3.3. CHECK: ràng buộc theo điều kiện

```sql
CREATE TABLE demo_domain_rules (
    item_id        BIGINT PRIMARY KEY,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    status         TEXT NOT NULL
                   CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

`CHECK` đánh giá một điều kiện với dữ liệu của hàng đang được ghi hoặc cập nhật. Nếu biểu thức là **FALSE**, thao tác bị từ chối.

Ví dụ:

```sql
-- Hợp lệ:
INSERT INTO demo_domain_rules
    (item_id, quantity, unit_price_vnd, status)
VALUES (1, 2, 120000, 'PENDING');

-- Không hợp lệ: quantity phải > 0.
INSERT INTO demo_domain_rules
    (item_id, quantity, unit_price_vnd, status)
VALUES (2, 0, 120000, 'PENDING');

-- Không hợp lệ: trạng thái ngoài miền cho phép.
INSERT INTO demo_domain_rules
    (item_id, quantity, unit_price_vnd, status)
VALUES (3, 1, 45000, 'UNKNOWN_STATUS');
```

Hai lệnh không hợp lệ là **ví dụ để thử riêng**, không chạy liên tiếp trong cùng một giao dịch đã bị lỗi rồi mong các lệnh sau tiếp tục thành công.

### 3.4. Bẫy quan trọng: CHECK và NULL

Theo ngữ nghĩa `CHECK` của SQL/PostgreSQL, ràng buộc **không bị vi phạm khi biểu thức cho kết quả UNKNOWN** (thường được biểu diễn bằng `NULL`). Chẳng hạn:

```sql
CREATE TABLE demo_check_null (
    quantity INTEGER CHECK (quantity > 0)
);

-- PostgreSQL chấp nhận: quantity > 0 là UNKNOWN.
INSERT INTO demo_check_null (quantity) VALUES (NULL);
```

Vì vậy, nếu giá trị phải vừa **hiện diện** vừa **lớn hơn 0**, cần:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Đây là một lý do phải xem `NOT NULL` và `CHECK` là hai công cụ bổ sung. Không nên cho rằng `CHECK (quantity > 0)` tự động có nghĩa “bắt buộc nhập số lượng”.

### 3.5. DEFAULT không thay thế ràng buộc

```sql
status TEXT NOT NULL DEFAULT 'PENDING'
       CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
```

`DEFAULT` cung cấp giá trị khi lệnh `INSERT` **không chỉ định** cột hoặc dùng `DEFAULT` tường minh. Nó không tự sửa mọi giá trị sai.

- Nếu bỏ qua cột `status`, lệnh có thể nhận `'PENDING'`.
- Nếu gửi `status = 'NOPE'`, `CHECK` từ chối.
- Nếu gửi `status = NULL`, `NOT NULL` từ chối. Giá trị mặc định không tự thay mọi `NULL` tường minh.

### 3.6. Khi nào dùng DOMAIN hoặc enum?

PostgreSQL hỗ trợ `CREATE DOMAIN` để đặt tên cho miền giá trị có thể dùng lại:

```sql
CREATE DOMAIN positive_quantity AS INTEGER
    CHECK (VALUE > 0);

-- Khi dùng domain, vẫn xem xét quy định NOT NULL ở cột.
CREATE TABLE demo_domain_usage (
    item_id BIGINT PRIMARY KEY,
    quantity positive_quantity NOT NULL
);
```

`DOMAIN` giúp tái sử dụng một số quy tắc nhất quán ở nhiều bảng. PostgreSQL còn có enum type cho tập trạng thái hữu hạn. Tuy nhiên, chọn `CHECK`, domain, enum hay bảng danh mục có FK phụ thuộc yêu cầu thay đổi giá trị, triển khai và quản trị. Với danh sách trạng thái thường xuyên thay đổi và có metadata riêng, một **bảng tham chiếu** có thể thuận lợi hơn chuỗi `CHECK` dài.

## 4. Toàn vẹn thực thể: mỗi hàng phải có danh tính riêng

**Toàn vẹn thực thể** yêu cầu giá trị khóa chính của một quan hệ xác định duy nhất mỗi hàng và **không được NULL**. Nếu không có định danh ổn định, DBMS và ứng dụng khó cập nhật, xóa hoặc tham chiếu chính xác bản ghi cần thao tác.

Ví dụ:

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |

`customer_id` là khóa chính. Nếu hai hàng cùng có `customer_id = 1`, hệ thống không thể sử dụng mã này để nhận diện một khách duy nhất.

### 4.1. PRIMARY KEY: duy nhất và không NULL

```sql
CREATE TABLE demo_entity_rules (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

Hai tình huống phải bị từ chối:

```sql
INSERT INTO demo_entity_rules VALUES (1, 'An');

-- Vi phạm PRIMARY KEY vì ID 1 đã tồn tại:
INSERT INTO demo_entity_rules VALUES (1, 'Bình');

-- Vi phạm PRIMARY KEY vì ID là NULL:
INSERT INTO demo_entity_rules VALUES (NULL, 'Chi');
```

Lưu ý rằng `PRIMARY KEY` không chỉ là “có một cột số”; một bảng có thể dùng **khóa tự nhiên** hoặc **khóa ghép**. Điều cốt lõi là định danh **duy nhất, không NULL và phù hợp với nghiệp vụ**.

### 4.2. Khóa đơn và khóa ghép

Một khách có nhiều đơn, mỗi đơn có nhiều dòng. Dòng hàng có thể được định danh bằng cặp `(order_id, line_no)`:

```sql
CREATE TABLE demo_order_line_key (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

| order_id | line_no | Hợp lệ khi cùng tồn tại? |
| ---: | ---: | --- |
| 1001 | 1 | Có |
| 1001 | 2 | Có |
| 1002 | 1 | Có |
| 1001 | 1 (lần thứ hai) | Không, trùng cặp khóa |

Khóa ghép không có nghĩa mỗi cột trong khóa phải duy nhất riêng lẻ. `order_id` có thể lặp trên nhiều dòng, `line_no` cũng có thể lặp giữa các đơn; **tổ hợp hai cột** phải khác nhau.

### 4.3. PRIMARY KEY khác UNIQUE ra sao?

| Tính chất | PRIMARY KEY | UNIQUE |
| --- | --- | --- |
| Mục tiêu | Định danh chính của hàng | Ngăn trùng theo một khóa ứng viên/quy tắc duy nhất |
| Tự yêu cầu cột khác NULL? | **Có** | **Không nhất thiết**; còn phụ thuộc khai báo `NOT NULL` và ngữ nghĩa DBMS |
| Số lượng trên một bảng | Một ràng buộc PK (có thể nhiều cột) | Có thể có nhiều ràng buộc `UNIQUE` |
| Là đích FK được không? | Có | Có thể, khi cột/nhóm cột thỏa điều kiện khóa duy nhất được DBMS hỗ trợ |

Ví dụ, `customers.customer_id` là PK, còn `email` có thể là một khóa nghiệp vụ duy nhất:

```sql
CREATE TABLE demo_customer_unique (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

Trong PostgreSQL, ràng buộc `UNIQUE` thông thường cho phép nhiều `NULL` vì mỗi giá trị NULL không được xem là trùng nhau theo mặc định. Vì vậy **`UNIQUE` không thay thế `NOT NULL`** khi email bắt buộc. Một số DBMS hoặc chế độ khác xử lý NULL trong khóa duy nhất khác đi; PostgreSQL phiên bản mới còn hỗ trợ `NULLS NOT DISTINCT` trong các ngữ cảnh tương ứng.

### 4.4. Khóa tự nhiên và khóa thay thế

- **Khóa tự nhiên:** phát sinh từ nghiệp vụ, chẳng hạn mã hàng `sku` được cam kết duy nhất và ổn định.
- **Khóa thay thế:** ID kỹ thuật tự sinh, chẳng hạn `customer_id BIGINT GENERATED ALWAYS AS IDENTITY`.

Một khóa tự nhiên có thể thay đổi theo thực tế kinh doanh. Nếu nhiều bảng tham chiếu nó, việc đổi khóa sẽ phức tạp. Vì vậy, một cách thường gặp là dùng **ID kỹ thuật làm PK** và thêm `UNIQUE` cho mã nghiệp vụ cần duy nhất.

Tuy nhiên, **ID tự sinh không ngăn bản ghi trùng về nghiệp vụ**. Nếu người dùng gửi cùng yêu cầu tạo đơn hai lần và DBMS cấp hai ID khác nhau, vẫn có hai đơn. Để chống ghi trùng cần khóa/idempotency key theo nghiệp vụ hoặc điều kiện duy nhất thích hợp.

## 5. Toàn vẹn tham chiếu: liên kết giữa các bảng phải hợp lệ

**Toàn vẹn tham chiếu** yêu cầu giá trị khóa ngoại ở bản ghi con phải hợp lệ theo khóa được tham chiếu ở bảng cha, với các quy tắc `NULL` và hành động cập nhật/xóa đã khai báo.

Ví dụ:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "có"
    PRODUCTS ||--o{ ORDER_ITEMS : "được mua trong"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
    }
```

Mỗi đơn có một `customer_id` trỏ đến khách hợp lệ. Mỗi dòng hàng trỏ đến một đơn và một sản phẩm. Quan hệ một-nhiều được biểu diễn bằng **FK ở bảng phía nhiều**; quan hệ nhiều-nhiều thường dùng **bảng liên kết**.

### 5.1. FOREIGN KEY kiểm tra điều gì?

```sql
CREATE TABLE demo_parent (
    parent_id BIGINT PRIMARY KEY
);

CREATE TABLE demo_child (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL REFERENCES demo_parent(parent_id)
);
```

Nếu chưa có `parent_id = 7`:

```sql
INSERT INTO demo_child (child_id, parent_id)
VALUES (1, 7);
-- Lỗi FK: chưa có parent_id 7 trong demo_parent.
```

Sau khi tạo bản ghi cha:

```sql
INSERT INTO demo_parent(parent_id) VALUES (7);
INSERT INTO demo_child(child_id, parent_id) VALUES (1, 7);
-- Lúc này hợp lệ.
```

Khi bản ghi cha bị xóa hoặc đổi khóa, DBMS phải xét các bản ghi con đang tham chiếu. Cách xử lý cụ thể tùy chính sách `ON DELETE`/`ON UPDATE`.

### 5.2. Khóa ngoại có được NULL không?

Nếu cột FK **được phép NULL**, giá trị NULL có thể biểu diễn “chưa có liên kết” hoặc “liên kết không áp dụng”, tùy quy tắc nghiệp vụ.

```sql
CREATE TABLE demo_optional_child (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT REFERENCES demo_parent(parent_id)
);

-- Hợp lệ vì parent_id được phép NULL.
INSERT INTO demo_optional_child (child_id, parent_id)
VALUES (2, NULL);
```

Nếu mỗi đơn bắt buộc có khách, cần khai báo `customer_id NOT NULL REFERENCES customers(customer_id)`. Khóa ngoại đơn lẻ **không tự cấm NULL** nếu không có `NOT NULL`.

Với **FK ghép**, nhiều DBMS có các kiểu khớp giá trị như `MATCH SIMPLE` và `MATCH FULL`. Trong PostgreSQL, `MATCH SIMPLE` là mặc định: chỉ cần **ít nhất một thành phần FK là NULL** thì hàng có thể không bị yêu cầu tìm bản ghi cha tương ứng. `MATCH FULL` yêu cầu hoặc **toàn bộ thành phần NULL**, hoặc **toàn bộ có giá trị và khớp**. Khi một liên kết ghép là bắt buộc, cách rõ nhất thường là đặt `NOT NULL` ở các cột cần thiết và khai báo FK đầy đủ.

### 5.3. FK không đồng nghĩa với mọi quy tắc bội số

Một FK từ `order_items.order_id` đến `orders.order_id` bảo đảm rằng:

> Mỗi dòng hàng phải thuộc về một đơn hàng tồn tại.

Nó **không tự bảo đảm** rằng:

> Mỗi đơn hàng phải có ít nhất một dòng hàng.

Một hàng trong `orders` vẫn có thể tồn tại khi chưa có hàng nào trong `order_items`. Nếu nghiệp vụ yêu cầu tối thiểu một dòng, ứng dụng cần kiểm tra và tạo đơn cùng dòng hàng trong một giao dịch, hoặc thiết kế cơ chế ràng buộc liên bảng phù hợp. **FK đảm bảo sự tồn tại của đích cho tham chiếu đang có; không đảm bảo phía cha phải có ít nhất một con.**

## 6. Ví dụ hoàn chỉnh: ba loại toàn vẹn trong hệ thống đơn hàng

Ta xây dựng một lược đồ PostgreSQL nhỏ có thể chạy trong cơ sở dữ liệu thử nghiệm mới. Ví dụ này dùng **ID tự sinh cho bảng cha** nhưng cho phép chèn ID tường minh bằng `GENERATED BY DEFAULT AS IDENTITY` để dễ theo dõi dữ liệu mẫu.

### 6.1. Tạo bảng theo thứ tự phụ thuộc

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
              CHECK (length(btrim(full_name)) > 0),
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd BIGINT NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
                REFERENCES customers(customer_id),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status TEXT NOT NULL DEFAULT 'PENDING'
           CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    paid_at TIMESTAMPTZ,
    CONSTRAINT paid_order_has_timestamp
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
             REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
               REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL
                   CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Các ràng buộc được áp dụng:

| Bảng/cột | Ràng buộc | Nhóm toàn vẹn chính |
| --- | --- | --- |
| `customers.customer_id` | `PRIMARY KEY` | Thực thể |
| `customers.email` | `NOT NULL UNIQUE` | Miền giá trị + duy nhất nghiệp vụ |
| `products.current_price_vnd` | `BIGINT NOT NULL CHECK >= 0` | Miền giá trị |
| `orders.order_id` | `PRIMARY KEY` | Thực thể |
| `orders.customer_id` | `NOT NULL FOREIGN KEY` | Tham chiếu + bắt buộc liên kết |
| `orders.status` | `CHECK` tập trạng thái | Miền giá trị |
| `orders.status/paid_at` | `CHECK` trạng thái đã trả phải có thời điểm | Quy tắc miền nhiều cột trong một hàng |
| `order_items.(order_id, line_no)` | `PRIMARY KEY` ghép | Thực thể |
| `order_items.order_id`, `product_id` | `FOREIGN KEY` | Tham chiếu |
| `order_items.quantity` | `INTEGER NOT NULL CHECK > 0` | Miền giá trị |

**Lưu ý:** một ràng buộc có thể phục vụ nhiều mục đích. Chẳng hạn `PRIMARY KEY` đồng thời buộc duy nhất và không NULL; `NOT NULL` của `customer_id` vừa là quy tắc miền vừa khiến quan hệ đến khách trở thành bắt buộc.

### 6.2. Chèn dữ liệu hợp lệ

```sql
INSERT INTO customers(customer_id, full_name, email) VALUES
    (1, 'An', 'an@example.com'),
    (2, 'Bình', 'binh@example.com');

INSERT INTO products(
    product_id, sku, product_name, current_price_vnd
) VALUES
    (10, 'BINH-01', 'Bình giữ nhiệt', 120000),
    (20, 'SO-01', 'Sổ tay', 45000);

INSERT INTO orders(
    order_id, customer_id, placed_at, status
) VALUES (
    1001, 1, TIMESTAMPTZ '2026-12-01 09:00:00+07', 'PENDING'
);

INSERT INTO order_items(
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1001, 1, 10, 2, 120000),
    (1001, 2, 20, 1, 45000);
```

Kết quả: khách An có đơn 1001 gồm hai dòng, với tổng giá trị hàng hóa `2 × 120.000 + 1 × 45.000 = 285.000 VND`. Cùng một sản phẩm có thể xuất hiện trong nhiều đơn; `unit_price_vnd` là giá **chốt tại lúc đặt**, khác với giá hiện tại trong `products`.

### 6.3. Thử các lỗi theo đúng loại toàn vẹn

Mỗi lệnh sau là **một tình huống thử riêng** trên bộ dữ liệu đã chuẩn bị; dự kiến DBMS sẽ từ chối.

```sql
-- Lỗi 1: toàn vẹn miền, quantity không được bằng 0.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES (1001, 3, 10, 0, 120000);

-- Lỗi 2: toàn vẹn thực thể, order_id 1001 đã tồn tại.
INSERT INTO orders (order_id, customer_id)
VALUES (1001, 2);

-- Lỗi 3: toàn vẹn tham chiếu, khách 999 không tồn tại.
INSERT INTO orders (order_id, customer_id)
VALUES (1002, 999);

-- Lỗi 4: kết hợp NOT NULL/CHECK, đơn PAID thiếu paid_at.
INSERT INTO orders (order_id, customer_id, status, paid_at)
VALUES (1003, 1, 'PAID', NULL);

-- Lỗi 5: dòng hàng tham chiếu sản phẩm 999 không tồn tại.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES (1001, 4, 999, 1, 100000);
```

Những lệnh được viết chung để quan sát lỗi, **không phải script chạy liên tục trong một transaction**. Trong PostgreSQL, một lệnh lỗi bên trong một transaction thông thường khiến transaction ở trạng thái lỗi cho đến khi `ROLLBACK` hoặc quay về `SAVEPOINT`; hãy thử từng lệnh tách biệt hoặc dùng savepoint phù hợp.

### 6.4. Kiểm tra dữ liệu vẫn hợp lệ

```sql
SELECT
    o.order_id,
    c.full_name,
    COUNT(oi.line_no) AS item_lines,
    SUM(oi.quantity * oi.unit_price_vnd) AS goods_value_vnd
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, c.full_name;
```

Kết quả dự kiến:

| order_id | full_name | item_lines | goods_value_vnd |
| ---: | --- | ---: | ---: |
| 1001 | An | 2 | 285000 |

Các ràng buộc giúp dữ liệu liên kết nhất quán để truy vấn chính xác. Nhưng **đúng ràng buộc không đồng nghĩa đúng toàn bộ nghiệp vụ**; nếu người dùng cố ý chốt giá sai nhưng không âm, `CHECK` trong ví dụ vẫn chấp nhận vì không biết chính sách giá thực tế.

## 7. Khi bản ghi cha thay đổi: ON DELETE và ON UPDATE

Lược đồ đã có `orders.customer_id REFERENCES customers(customer_id)`. Nếu thử xóa khách đang có đơn, DBMS phải xử lý các đơn tham chiếu.

### 7.1. Các chính sách thường gặp

| Chính sách FK | Khi xóa/đổi khóa cha | Khi nào phù hợp |
| --- | --- | --- |
| `NO ACTION` | Nếu còn tham chiếu không hợp lệ ở thời điểm kiểm tra ràng buộc, từ chối thao tác | Muốn giữ dữ liệu con, tự xử lý quan hệ trước |
| `RESTRICT` | Ngăn thao tác gây mất khóa đích đang được tham chiếu; trong PostgreSQL không trì hoãn kiểm tra theo cách `NO ACTION` có thể làm | Muốn chặn xóa/đổi khóa trực tiếp |
| `CASCADE` | Xóa con khi xóa cha, hoặc cập nhật giá trị FK khi khóa cha đổi (tùy `ON DELETE`/`ON UPDATE`) | Đối tượng con thật sự sống/chết cùng cha |
| `SET NULL` | Đặt FK phía con thành NULL | Quan hệ có thể bỏ trống và cột chấp nhận NULL |
| `SET DEFAULT` | Đặt FK phía con về giá trị mặc định | Giá trị mặc định phải phù hợp, đặc biệt phải tham chiếu được nếu khác NULL |

Trong PostgreSQL, `NO ACTION` là lựa chọn mặc định nếu không chỉ rõ hành động. Sự khác biệt quan trọng giữa `NO ACTION` và `RESTRICT` xuất hiện khi sử dụng các ràng buộc có thể trì hoãn (*deferrable*).

### 7.2. Vì sao không nên CASCADE mọi nơi?

Với dữ liệu đơn hàng, xóa khách rồi tự xóa tất cả đơn và dòng hàng có thể làm mất lịch sử mua bán, đối soát thanh toán và dữ liệu phục vụ nghĩa vụ lưu trữ.

Trong nhiều hệ thống, hướng giải quyết phù hợp hơn là:

- Không cho xóa vật lý khách khi vẫn còn đơn cần lưu.
- Vô hiệu hóa tài khoản hoặc **ẩn danh** thông tin cá nhân theo chính sách phù hợp.
- Giữ mã định danh đơn và thông tin giao dịch mà nghiệp vụ, pháp lý hoặc kiểm toán yêu cầu.
- Chỉ dùng cascade cho dữ liệu phụ thật sự được phép mất cùng đối tượng cha, chẳng hạn cấu hình tạm.

Đây là quyết định về **vòng đời dữ liệu**, không chỉ là lựa chọn cú pháp SQL.

### 7.3. Ví dụ CASCADE trong một quan hệ khác

Đoạn sau dùng **hai bảng minh họa độc lập** để tránh thay đổi lược đồ bán hàng:

```sql
CREATE TABLE demo_drafts (
    draft_id BIGINT PRIMARY KEY
);

CREATE TABLE demo_draft_notes (
    note_id BIGINT PRIMARY KEY,
    draft_id BIGINT NOT NULL
             REFERENCES demo_drafts(draft_id)
             ON DELETE CASCADE
);

INSERT INTO demo_drafts VALUES (1);
INSERT INTO demo_draft_notes VALUES (10, 1), (11, 1);

DELETE FROM demo_drafts WHERE draft_id = 1;
-- Các note 10 và 11 cũng bị xóa theo FK CASCADE.
```

Hành vi này hợp lý **nếu** ghi chú không có giá trị độc lập sau khi bản nháp bị xóa. Cùng một cơ chế có thể nguy hiểm nếu gắn vào đơn hàng đã thanh toán.

### 7.4. Cẩn thận với SET NULL

Ví dụ cột `assigned_staff_id` có thể cho phép NULL để biểu diễn “chưa phân công”, nên `ON DELETE SET NULL` có thể phù hợp nếu nghiệp vụ chấp nhận. Ngược lại, nếu cột khai báo `NOT NULL`, hành động đặt NULL có thể dẫn đến lỗi khi xóa bản ghi cha. Chính sách xóa và miền giá trị phải **tương thích**.

## 8. Giao dịch bảo vệ nhiều thay đổi cùng lúc

Các ràng buộc áp dụng ở mức DBMS, nhưng nhiều hành động nghiệp vụ cần thay đổi **nhiều bảng**. Giả sử tạo một đơn mới bắt buộc có ít nhất một dòng hàng. Ta ghi cả hai trong cùng giao dịch:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status)
VALUES (1002, 1, 'PENDING');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
VALUES
    (1002, 1, 10, 1, 120000);

COMMIT;
```

Nếu chèn dòng hàng lỗi, ứng dụng phải `ROLLBACK` thay vì commit một đơn thiếu chi tiết. Nếu dùng ID tự sinh, ứng dụng lấy ID thực tế bằng `RETURNING` và truyền tiếp; ví dụ cố định 1002 chỉ để dễ đọc.

**Điểm giới hạn:** FK từ `order_items` đến `orders` đảm bảo dòng hàng có đơn, nhưng **không tự chặn việc `COMMIT` một đơn chưa có dòng** nếu ứng dụng bỏ qua bước kiểm tra. Nếu cần bảo đảm tuyệt đối ngay tại DBMS, phải dùng một thiết kế bổ sung như giao thức ghi có kiểm tra, trigger ràng buộc thích hợp hoặc mô hình thể hiện điều kiện tối thiểu theo cách khác.

### 8.1. Tính nhất quán của ACID và tính đúng của quy tắc

Chữ **C — Consistency** trong ACID nói về việc giao dịch đưa cơ sở dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo **các ràng buộc đã định nghĩa**. Nếu quên khai báo `CHECK (quantity > 0)`, DBMS không thể tự suy ra “số lượng âm là sai” chỉ từ ý định của người thiết kế.

Ngoài ra, tính nguyên tử và tính cô lập không tự sửa logic sai. Ví dụ hai tiến trình cùng hoàn tiền cho một đơn và cùng tính “còn tiền để hoàn” từ dữ liệu cũ; cần thiết kế kiểm soát đồng thời đủ mạnh để tổng tiền hoàn không vượt số đã thu.

### 8.2. DEFERRABLE: kiểm tra ở cuối giao dịch khi thích hợp

PostgreSQL hỗ trợ một số ràng buộc như FK, `UNIQUE`, `PRIMARY KEY` với tùy chọn có thể trì hoãn kiểm tra. Ví dụ độc lập:

```sql
CREATE TABLE demo_deferred_parent (
    parent_id BIGINT PRIMARY KEY
);

CREATE TABLE demo_deferred_child (
    child_id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT fk_deferred_parent
        FOREIGN KEY (parent_id)
        REFERENCES demo_deferred_parent(parent_id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;
INSERT INTO demo_deferred_child VALUES (1, 7);
INSERT INTO demo_deferred_parent VALUES (7);
COMMIT;
-- Hợp lệ: khi kiểm tra vào cuối giao dịch, parent 7 đã tồn tại.
```

Nếu cuối giao dịch vẫn không có parent 7, `COMMIT` thất bại. **DEFERRABLE không phải cách bỏ qua toàn vẹn**; nó cho phép tạm thời có thứ tự thao tác khác khi kết quả cuối vẫn hợp lệ.

Trong PostgreSQL, `CHECK` và `NOT NULL` không được trì hoãn kiểm tra theo cách trên. Tính năng và cú pháp có thể khác giữa các DBMS.

## 9. Những quy tắc ba loại toàn vẹn chưa tự giải quyết

Ba loại toàn vẹn rất mạnh, nhưng nhiều quy tắc kinh doanh cần xem **nhiều bản ghi hoặc nhiều thời điểm**.

| Quy tắc nghiệp vụ | Vì sao ràng buộc đơn giản chưa đủ? | Giải pháp cần cân nhắc |
| --- | --- | --- |
| Mỗi đơn có ít nhất một dòng | FK nằm phía con không buộc cha phải có con | Giao dịch, kiểm tra trước commit, trigger/ràng buộc bổ sung |
| Tổng số lượng đặt không vượt tồn kho | Liên quan nhiều đơn, đồng thời và dữ liệu tồn kho | Giao dịch, cập nhật có điều kiện, khóa/mức cô lập phù hợp |
| Tổng tiền hoàn không vượt tiền thu | Cần tổng hợp nhiều sự kiện và chống tranh chấp đồng thời | Ledger/số dư có kiểm soát giao dịch, quy tắc hoàn tiền |
| Chỉ chủ sở hữu được xem đơn | FK xác minh tồn tại, không xác minh quyền của người đọc | Phân quyền ứng dụng hoặc Row-Level Security phù hợp |
| Email phải gửi được | `TEXT`/regex không chứng minh hộp thư tồn tại | Quy trình xác minh email |
| Mỗi người chỉ có một đơn cho một yêu cầu gửi lặp | PK tự sinh vẫn cấp ID mới mỗi lần | Idempotency key/unique business key |
| Giá thanh toán khớp hợp đồng/khuyến mãi | `CHECK >= 0` không biết chính sách giá | Xác minh nghiệp vụ, ghi giá chốt và dữ kiện nguồn |
| Tệp đính kèm được lưu ở storage ngoài phải tồn tại | FK chỉ kiểm tra đối tượng trong DBMS được tham chiếu | Quy trình xác minh object, trạng thái và đối soát |
| Thống kê không tính thiếu dữ liệu | DBMS không tự biết định nghĩa chỉ số | Kiểm tra dữ liệu, truy vấn đúng và chính sách báo cáo |

Có thể dùng **trigger** để thực hiện logic phức tạp ở DBMS, nhưng trigger cũng cần thiết kế để tránh lỗi đồng thời, vòng lặp, ảnh hưởng hiệu năng và khó theo dõi. Không nên giả định một trigger đơn giản đếm hàng luôn xử lý an toàn mọi giao dịch chạy song song.

## 10. SQL NULL và ba loại toàn vẹn

`NULL` thường là nguồn nhầm lẫn lớn.

### 10.1. NULL trong miền giá trị

`NOT NULL` ngăn giá trị thiếu; `CHECK (x > 0)` **không ngăn NULL** khi kết quả điều kiện là UNKNOWN.

```sql
-- Từ bảng demo_check_null ở mục 3:
INSERT INTO demo_check_null(quantity) VALUES (NULL);
-- Hợp lệ do chưa có NOT NULL.
```

### 10.2. NULL trong toàn vẹn thực thể

Mọi thành phần của `PRIMARY KEY` đều phải khác NULL. Với khóa ghép `PRIMARY KEY(order_id, line_no)`, cả hai cột đều bắt buộc.

### 10.3. NULL trong toàn vẹn tham chiếu

Một khóa ngoại có thể là NULL khi cột cho phép và quy tắc khớp FK cho phép. Nếu quan hệ bắt buộc, cần `NOT NULL` cùng với FK. Đây là khác biệt giữa:

- “**Nếu đã có ID tham chiếu thì nó phải hợp lệ**”.
- “**Bản ghi bắt buộc phải có ID tham chiếu**”.

Muốn có cả hai điều, thường cần kết hợp `FOREIGN KEY` và `NOT NULL`.

## 11. Thêm ràng buộc vào hệ thống đang có dữ liệu

Với bảng mới, việc định nghĩa ràng buộc ngay từ `CREATE TABLE` là thuận lợi nhất. Với bảng đã có dữ liệu, phải xem xét **dữ liệu lịch sử** trước khi thêm quy tắc.

### 11.1. Kiểm tra dữ liệu sai trước khi bổ sung

Giả sử bảng `products` cũ chưa có điều kiện giá không âm:

```sql
SELECT product_id, current_price_vnd
FROM products
WHERE current_price_vnd < 0
   OR current_price_vnd IS NULL;
```

Nếu có hàng sai, lệnh thêm `NOT NULL` hay `CHECK` tương ứng có thể không thực hiện được. Việc xử lý nên dựa trên nguồn dữ liệu và quy tắc nghiệp vụ, không tự sửa mọi giá âm thành 0 nếu chưa biết ý nghĩa.

Để tìm bản ghi tham chiếu mồ côi trước khi áp dụng FK:

```sql
SELECT o.order_id, o.customer_id
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;
```

Với lược đồ chuẩn đã tạo ở mục 6, FK vốn đã ngăn tình trạng này; truy vấn hữu ích cho **dữ liệu nhập từ hệ thống cũ hoặc bảng chưa có FK**.

### 11.2. Thêm CHECK có kiểm soát trong PostgreSQL

Trên một bảng cũ chưa có ràng buộc tương ứng, PostgreSQL hỗ trợ ví dụ:

```sql
ALTER TABLE products
ADD CONSTRAINT products_price_nonnegative_new
CHECK (current_price_vnd >= 0) NOT VALID;

ALTER TABLE products
VALIDATE CONSTRAINT products_price_nonnegative_new;
```

**Đây là ví dụ độc lập cho quá trình migration**; bảng `products` của mục 6 đã có `CHECK` tương tự nên không cần thêm một ràng buộc trùng mục đích. Trong PostgreSQL, `NOT VALID` cho phép hoãn việc kiểm tra **toàn bộ hàng đã tồn tại**, nhưng ràng buộc mới vẫn được áp dụng cho các hàng mới hoặc hàng bị cập nhật theo quy tắc của DBMS. `VALIDATE CONSTRAINT` kiểm tra dữ liệu hiện có để đánh dấu ràng buộc đã hợp lệ.

Đối với `FOREIGN KEY`, PostgreSQL cũng hỗ trợ quy trình thêm với `NOT VALID` rồi `VALIDATE CONSTRAINT` trong các tình huống phù hợp. Cần cân nhắc khóa, thời gian chạy, khối lượng dữ liệu và khung bảo trì.

**Không được dùng `NOT VALID` như một cách hợp thức hóa dữ liệu sai vĩnh viễn**. Mục đích là triển khai theo giai đoạn, xác minh và sửa dữ liệu cũ có kiểm soát.

### 11.3. Kiểm soát lỗi ở nhiều tầng

Kiểm tra tại ứng dụng cải thiện trải nghiệm và có thể trả thông báo dễ hiểu. Tuy nhiên, nếu nhiều ứng dụng hoặc tác vụ import cùng ghi vào DBMS, **ràng buộc tại cơ sở dữ liệu** vẫn là tuyến phòng vệ chung.

Một quy trình phù hợp:

1. **API/giao diện:** kiểm tra dữ liệu đầu vào sớm, trả lỗi thân thiện.
2. **DBMS:** thực thi ràng buộc kiểu, miền, PK/UNIQUE, FK và giao dịch.
3. **Ứng dụng:** xử lý mã lỗi DBMS theo tình huống, không giả định mọi lỗi đều do người dùng.
4. **Giám sát:** phát hiện lỗi ràng buộc bất thường, dữ liệu nhập lịch sử và quy tắc nghiệp vụ chưa được mô hình hóa.
5. **Migration:** đánh giá dữ liệu và khả năng khóa bảng trước khi thay đổi lược đồ.

## 12. Chỉ mục và hiệu năng của ràng buộc

Ràng buộc mang lại lợi ích về dữ liệu, nhưng cũng có chi phí ghi và kiểm tra:

- Trong PostgreSQL, PK và `UNIQUE` thường được hỗ trợ bằng chỉ mục duy nhất để ngăn trùng.
- Cột đích của FK phải được bảo đảm duy nhất theo cơ chế DBMS hỗ trợ (thường là PK hoặc một khóa unique hợp lệ).
- **PostgreSQL không tự tạo chỉ mục ở cột FK phía con** chỉ vì bạn khai báo `REFERENCES`.
- Khi xóa hoặc cập nhật khóa ở bảng cha, DBMS có thể cần tìm các hàng con đang tham chiếu; nếu bảng con lớn và thiếu chỉ mục phù hợp, việc kiểm tra có thể chậm.

Ví dụ với truy vấn đơn hàng theo khách:

```sql
CREATE INDEX idx_orders_customer_id
    ON orders(customer_id);
```

Chỉ mục này có thể giúp truy vấn `WHERE customer_id = ?` và một số thao tác kiểm tra tham chiếu, nhưng làm tăng chi phí lưu trữ và ghi. Cần dựa trên mô hình truy vấn, tần suất cập nhật, khối lượng dữ liệu và `EXPLAIN`/`EXPLAIN ANALYZE` trong môi trường phù hợp.

**Không nên tắt FK/CHECK để tăng tốc ghi một cách tùy tiện.** Mất toàn vẹn có thể gây chi phí sửa dữ liệu, vận hành và rủi ro nghiệp vụ lớn hơn nhiều so với tối ưu chưa được đo đạc.

## 13. Phân biệt các loại ràng buộc qua tình huống

| Tình huống | Loại toàn vẹn nổi bật | Cách bảo vệ điển hình |
| --- | --- | --- |
| Số lượng là `-3` | Miền giá trị | `CHECK(quantity > 0)` + `NOT NULL` |
| Đơn có `status = 'UNKNOWN'` | Miền giá trị | `CHECK/ENUM` hoặc FK đến bảng trạng thái |
| Hai khách trùng `customer_id` | Thực thể | `PRIMARY KEY(customer_id)` |
| Một dòng hàng không có `line_no` | Thực thể nếu `line_no` thuộc khóa ghép | `PRIMARY KEY(order_id, line_no)` |
| Hai khách cùng email dù nghiệp vụ yêu cầu email duy nhất | Duy nhất nghiệp vụ | `UNIQUE(email)` và `NOT NULL` nếu bắt buộc |
| Đơn trỏ tới khách không tồn tại | Tham chiếu | `FOREIGN KEY(customer_id)` |
| Xóa khách đang có đơn nhưng muốn giữ đơn | Tham chiếu + vòng đời | `NO ACTION/RESTRICT` và chính sách xóa phù hợp |
| Một đơn phải có ít nhất một dòng | Quy tắc số con tối thiểu, vượt FK đơn giản | Giao dịch + kiểm tra bổ sung |
| Tổng hoàn tiền vượt tổng thu | Quy tắc liên hàng và đồng thời | Giao dịch với kiểm soát đồng thời |
| Người không sở hữu đơn vẫn đọc được đơn | Quyền truy cập | Phân quyền và bảo mật, không chỉ FK |

Hãy phân biệt rõ: **“Dữ liệu có đúng cấu trúc và liên kết?”** là câu hỏi của các ràng buộc toàn vẹn; **“Nghiệp vụ có đúng trong mọi trạng thái và thao tác đồng thời?”** cần thiết kế rộng hơn.

## 14. Bài tập vận dụng

### Bài 1 — Phân loại lỗi

Một bảng `employees` có `employee_id` làm PK, `department_id` là FK đến `departments`, `salary` phải dương. Xác định loại toàn vẹn bị vi phạm khi:

1. Hai nhân viên có cùng `employee_id`.
2. `salary = -1000`.
3. `department_id` tham chiếu phòng ban chưa được tạo.
4. `employee_id IS NULL`.

**Gợi ý:** (1) và (4) là **thực thể**; (2) là **miền giá trị**; (3) là **tham chiếu**.

### Bài 2 — Tìm thiếu sót của CHECK

Bảng:

```sql
CREATE TABLE scores (
    student_id BIGINT PRIMARY KEY,
    score INTEGER CHECK (score BETWEEN 0 AND 100)
);
```

**Câu hỏi:** DBMS có chấp nhận `score = NULL` không? Nếu bài thi nào cũng bắt buộc phải có điểm, sửa thế nào?

**Gợi ý:** `NULL` có thể được chấp nhận vì `CHECK` không từ chối `UNKNOWN`. Bổ sung `score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)`.

### Bài 3 — Khóa ghép

Hệ thống đăng ký lớp học dùng bảng `enrollments(student_id, course_id, enrolled_at)`. Mỗi sinh viên được đăng ký một khóa **tối đa một lần**.

**Yêu cầu:** Chọn PK và FK. Nếu sinh viên được **học lại khóa đó qua các học kỳ**, khóa ban đầu còn phù hợp không?

**Gợi ý:** Có thể dùng `PRIMARY KEY(student_id, course_id)` nếu mỗi cặp chỉ xuất hiện một lần. Khi cho phép học lại, cần thêm `term_id`/lần đăng ký hoặc ID đăng ký riêng cùng ràng buộc duy nhất theo quy tắc mới.

### Bài 4 — Xóa dữ liệu cha

Bảng `orders` có FK đến `customers`. Có 50 đơn thanh toán thuộc khách An.

**Câu hỏi:** Nếu đặt `ON DELETE CASCADE` trên FK này rồi xóa An, điều gì có thể xảy ra? Có nên dùng chính sách ấy không?

**Gợi ý:** Có thể xóa 50 đơn, và các dòng liên quan tùy ràng buộc khác; điều đó có thể phá vỡ lịch sử tài chính. Phải căn cứ nghĩa vụ lưu trữ và chính sách nghiệp vụ trước khi quyết định xóa hay ẩn danh.

### Bài 5 — UNIQUE và NULL

Bảng có cột `email TEXT UNIQUE` nhưng không khai báo `NOT NULL`. Ứng dụng muốn mọi khách đều phải có email và không được trùng email.

**Câu hỏi:** Ràng buộc đã đủ chưa?

**Gợi ý:** Chưa. Cần `NOT NULL`, xử lý chuẩn hóa/case sensitivity theo yêu cầu nghiệp vụ, và `UNIQUE` phù hợp. Trong PostgreSQL, `UNIQUE` thông thường không loại bỏ nhiều NULL.

### Bài 6 — FK có đủ để bảo đảm đơn không rỗng?

Hệ thống có bảng `orders` và `order_items`, trong đó `order_items.order_id` là FK đến `orders.order_id`.

**Câu hỏi:** Có thể tạo một đơn mới nhưng không có dòng hàng nào rồi commit không? Nếu không muốn điều này, cần làm gì?

**Gợi ý:** Có thể, vì FK chỉ kiểm tra từ dòng hàng đến đơn. Cần kiểm tra số dòng trong giao dịch hoặc một cơ chế ràng buộc bổ sung phù hợp.

### Bài 7 — Quy tắc nhiều hàng

Một đơn đã thu 500.000 VND. Hai yêu cầu hoàn tiền 300.000 VND được xử lý đồng thời. Bảng sự kiện hoàn tiền có `CHECK(amount_vnd > 0)` và FK đến đơn.

**Câu hỏi:** Hai ràng buộc trên có ngăn tổng hoàn 600.000 VND không?

**Gợi ý:** Không. Cần quy tắc tổng tiền hoàn và kiểm soát đồng thời ở phạm vi giao dịch; có thể dùng số dư/hạn mức được cập nhật có điều kiện theo thiết kế.

### Bài 8 — Thiết kế bảng từ yêu cầu

Một thư viện cần lưu `books` và `loans` với các quy tắc:

- Mỗi sách có ID duy nhất.
- Mỗi lượt mượn tham chiếu một sách và một người mượn đã tồn tại.
- Ngày phải trả không được sớm hơn ngày mượn.
- Một người có thể có nhiều lượt mượn ở các thời điểm khác nhau.

**Yêu cầu:** Phác thảo bảng, PK, FK, `NOT NULL` và `CHECK`. Chỉ ra quy tắc nào bảo đảm miền giá trị, thực thể và tham chiếu.

**Gợi ý:** Tạo `books(book_id PK, ...)`, `borrowers(borrower_id PK, ...)`, `loans(loan_id PK, book_id FK NOT NULL, borrower_id FK NOT NULL, borrowed_at NOT NULL, due_at NOT NULL CHECK(due_at >= borrowed_at))`. Nếu muốn chặn hai người cùng mượn một bản sách chưa trả, cần thêm mô hình bản sao sách và quy tắc liên hàng/duy nhất có điều kiện phù hợp.

## 15. Ghi nhớ

Ba nguyên tắc toàn vẹn giúp trả lời ba câu hỏi cốt lõi:

1. **Miền giá trị:** trường này **được phép chứa gì**?
2. **Thực thể:** hàng này **là ai, có định danh duy nhất không**?
3. **Tham chiếu:** hàng này **liên kết hợp lệ đến bản ghi nào**?

Trong SQL, hãy bắt đầu bằng **kiểu dữ liệu và `NOT NULL`**, thêm `CHECK` cho điều kiện của thuộc tính/hàng, dùng `PRIMARY KEY` để định danh, `UNIQUE` cho khóa nghiệp vụ cần duy nhất và `FOREIGN KEY` để bảo vệ liên kết giữa bảng. Khi quy tắc trải qua nhiều hàng, nhiều bước hoặc nhiều giao dịch đồng thời, bổ sung cơ chế kiểm soát thích hợp.

Một hệ thống dữ liệu đáng tin không thể chỉ dựa vào giao diện nhập liệu. **Ràng buộc trong DBMS, giao dịch, kiểm tra nghiệp vụ và vận hành** phối hợp với nhau để giữ dữ liệu nhất quán từ lúc ghi đến lúc truy vấn, phân tích và phục hồi. Đây là nền tảng để tiếp tục học chuẩn hóa, SQL, khóa, truy cập đồng thời và các lựa chọn hệ quản trị cơ sở dữ liệu.
