# PRIMARY KEY và UNIQUE: bảo đảm duy nhất theo mục đích

> **Chương:** Ràng buộc toàn vẹn  
> **Module:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, khóa, ràng buộc toàn vẹn, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành dữ liệu.  
> **Bối cảnh xuyên suốt:** Hệ thống thương mại điện tử quản lý khách hàng, sản phẩm, đơn hàng và các lần thử thanh toán. SQL minh họa bằng **PostgreSQL**; một số chi tiết về `NULL`, chỉ mục và xử lý xung đột khác nhau giữa các hệ quản trị.

Khi thiết kế cơ sở dữ liệu, câu hỏi “giá trị này có được trùng không?” cần thêm ít nhất hai câu hỏi: **“trùng trong phạm vi nào?”** và **“trùng theo ý nghĩa nghiệp vụ nào?”**.

Hai khách hàng có thể cùng tên. Một khách hàng không được có hai bản ghi cùng `customer_id`. Hai cửa hàng thuộc hai doanh nghiệp có thể dùng cùng mã SKU nếu quy tắc chỉ yêu cầu SKU duy nhất *trong từng doanh nghiệp*. Một lần thanh toán bị hệ thống gửi lại do lỗi mạng cần được nhận diện để không ghi nhận thành hai giao dịch khác nhau.

Hai ràng buộc SQL quan trọng giải quyết nhiều tình huống ấy là **`PRIMARY KEY`** và **`UNIQUE`**. Chúng cùng bảo vệ tính duy nhất nhưng **khác vai trò, cách xử lý `NULL`, số lượng được phép trên một bảng và phạm vi áp dụng**. Chọn đúng ràng buộc bắt đầu từ việc hiểu định danh và quy tắc nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích khóa chính, khóa ứng viên, khóa thay thế và ràng buộc duy nhất trong một bảng quan hệ.
2. Phân biệt `PRIMARY KEY` và `UNIQUE`, đặc biệt về `NOT NULL` và số ràng buộc trên một bảng.
3. Chọn **một cột hoặc nhiều cột** làm phạm vi duy nhất đúng với nghiệp vụ.
4. Dự đoán tác động của `NULL`, quy tắc so sánh chuỗi, trạng thái ngừng hoạt động và dữ liệu lịch sử đến việc kiểm tra duy nhất.
5. Viết ví dụ PostgreSQL tạo bảng, thêm khóa chính, `UNIQUE`, chỉ mục duy nhất có điều kiện và xử lý xung đột chèn.
6. Nhận biết mối quan hệ giữa `PRIMARY KEY`, `UNIQUE` và `FOREIGN KEY`.
7. Giải thích vì sao việc kiểm tra trùng ở ứng dụng chưa đủ trong tình huống ghi đồng thời.
8. Kiểm tra dữ liệu hiện có trước khi thêm ràng buộc và lựa chọn cách bảo trì an toàn.

## 2. Tính duy nhất có nhiều ý nghĩa

Giả sử hệ thống lưu:

| Thực thể | Thuộc tính | Có được trùng không? | Phạm vi xét |
|---|---|---|---|
| Khách hàng | `customer_id` | Không | Toàn bộ bảng khách hàng |
| Khách hàng | `full_name` | Có | Tên người không phải định danh duy nhất |
| Khách hàng | `customer_code` | Không, theo quy tắc ví dụ | Toàn bộ hệ thống |
| Khách hàng | `email` | Tùy chính sách; có thể thiếu | Một email chuẩn hóa có thể được yêu cầu duy nhất |
| Sản phẩm | `product_id` | Không | Toàn bộ bảng sản phẩm |
| Sản phẩm | `sku` | Có thể không được trùng | Toàn hệ thống hoặc **từng doanh nghiệp** |
| Đơn hàng | `order_id` | Không | Toàn hệ thống |
| Dòng đơn hàng | `line_no` | Có thể trùng giữa các đơn | Duy nhất trong một đơn: `(order_id, line_no)` |
| Thanh toán | `provider_transaction_id` | Không trùng khi đã được nhà cung cấp cấp, trong phạm vi nhà cung cấp | `(provider, provider_transaction_id)` |
| Thanh toán | `idempotency_key` | Không trùng theo phạm vi yêu cầu đã định | Ví dụ `(provider, idempotency_key)` |

**Không nên mặc định mọi cột được dùng để tìm kiếm đều cần `UNIQUE`**. Ví dụ, nhiều khách có thể sống trong cùng thành phố; nhiều sản phẩm có cùng tên thương mại; nhiều thanh toán hợp lệ có cùng số tiền. Nếu biến các thuộc tính đó thành duy nhất sẽ từ chối dữ liệu đúng.

Ngược lại, nếu một mã nghiệp vụ *bắt buộc* duy nhất mà không có ràng buộc ở cơ sở dữ liệu, hai yêu cầu ghi đồng thời có thể tạo ra trùng lặp dù ứng dụng có kiểm tra trước.

## 3. Khóa ứng viên, khóa chính và khóa thay thế

Trong lý thuyết cơ sở dữ liệu quan hệ:

- **Superkey:** một tập thuộc tính đủ để định danh duy nhất từng hàng; có thể chứa thuộc tính thừa.
- **Candidate key (khóa ứng viên):** superkey **tối thiểu**, nghĩa là bỏ bất kỳ thuộc tính nào thì không còn đủ để định danh hàng duy nhất.
- **Primary key (khóa chính):** một khóa ứng viên được chọn làm định danh chính thức của hàng.
- **Alternate key (khóa thay thế):** các khóa ứng viên khác không được chọn làm khóa chính, thường có thể được thực thi bằng `UNIQUE` kết hợp `NOT NULL` nếu miền giá trị không cho thiếu.
- **Natural key (khóa tự nhiên):** định danh lấy từ nghiệp vụ, ví dụ mã SKU do đơn vị quản lý.
- **Surrogate key (khóa thay thế do hệ thống sinh):** định danh không mang ý nghĩa kinh doanh trực tiếp, ví dụ `BIGINT IDENTITY` hoặc `UUID`.

Giả sử một khách hàng có `customer_id = 1024` do hệ thống cấp và `customer_code = 'C000024'` theo quy tắc kinh doanh. Cả hai có thể phân biệt các hàng nếu được duy trì duy nhất và không rỗng. Chọn `customer_id` làm `PRIMARY KEY` và `customer_code` làm `UNIQUE` giúp ứng dụng dùng khóa ổn định cho quan hệ bảng, đồng thời bảo vệ mã nghiệp vụ.

**Duy nhất ở dữ liệu hiện tại chưa chứng minh một cột là khóa ứng viên tốt.** Nếu hiện chưa có hai người cùng tên không có nghĩa `full_name` sẽ luôn duy nhất. Phải dựa vào **quy tắc nghiệp vụ duy trì lâu dài**, không suy luận từ một mẫu dữ liệu nhỏ.

## 4. `PRIMARY KEY`: định danh bắt buộc của một hàng

`PRIMARY KEY` yêu cầu **không có hai hàng cùng giá trị khóa** và **mọi thành phần khóa đều không được `NULL`**.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Ở đây:

- `customer_id` là khóa chính. PostgreSQL tự sinh giá trị theo cơ chế `IDENTITY` nếu không có giá trị được chỉ định.
- `customer_code` là mã nghiệp vụ được bảo vệ bằng `UNIQUE`.
- `full_name` không có ràng buộc duy nhất: nhiều người có thể cùng tên.
- `email` được phép `NULL` trong mô hình minh họa; yêu cầu duy nhất đối với email được thiết kế theo chính sách ở phần sau.

Một bảng **chỉ có một ràng buộc `PRIMARY KEY`**, nhưng ràng buộc đó có thể bao gồm nhiều cột. Một bảng có thể có **nhiều ràng buộc `UNIQUE`**.

### 4.1. Khóa chính có thể là khóa ghép

Giả sử dòng hàng được đánh số **trong từng đơn hàng**: dòng 1 của đơn `O101` và dòng 1 của đơn `O102` là hai đối tượng khác nhau. Khóa chỉ gồm `line_no` không đủ; khóa `(order_id, line_no)` mới đúng.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

`PRIMARY KEY (order_id, line_no)` bảo đảm:

- Một đơn có thể chứa nhiều dòng `1`, `2`, `3` theo thứ tự khác nhau.
- Hai đơn khác nhau có thể **cùng** `line_no = 1`.
- Không thể có hai dòng **trong cùng đơn** có cùng `line_no`.
- Cả `order_id` và `line_no` đều không được `NULL`.

Ở mô hình này, `product_id` là mã văn bản minh họa; trong hệ thống thật thường khai báo khóa ngoại tới bảng `products` có kiểu tương thích. Nếu quy tắc còn yêu cầu **mỗi sản phẩm chỉ xuất hiện một dòng trong một đơn**, thêm `UNIQUE (order_id, product_id)`. Nếu cho phép cùng sản phẩm xuất hiện nhiều dòng do cấu hình, ưu đãi hoặc lô hàng khác nhau, **không nên thêm** ràng buộc đó.

### 4.2. Một ví dụ vi phạm khóa chính

Với bảng thử nghiệm độc lập:

```sql
CREATE TEMP TABLE pk_example (
    id INTEGER PRIMARY KEY,
    description TEXT
);

INSERT INTO pk_example (id, description)
VALUES (1, 'Dòng thứ nhất');

-- Lệnh sau cố ý báo lỗi unique_violation:
INSERT INTO pk_example (id, description)
VALUES (1, 'Dòng khác cùng ID');

-- Lệnh sau cố ý báo lỗi not_null_violation:
INSERT INTO pk_example (id, description)
VALUES (NULL, 'Không có khóa');
```

Mã lỗi SQLSTATE của PostgreSQL thường là **`23505`** cho `unique_violation` và **`23502`** cho `not_null_violation`. Các lệnh được đánh dấu “cố ý báo lỗi” nên chạy riêng, hoặc dùng điểm lưu `SAVEPOINT` nếu đang thực hành bên trong transaction.

## 5. `UNIQUE`: duy nhất cho thuộc tính hoặc kết hợp thuộc tính

`UNIQUE` bảo đảm các hàng không có **cùng tổ hợp giá trị hợp lệ để so sánh duy nhất** theo quy tắc của hệ quản trị.

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);
```

Định danh nội bộ `product_id` và mã kinh doanh `sku` đều cần không trùng, nhưng có vai trò khác nhau:

- `product_id`: định danh chính cho các bảng tham chiếu, có thể được tạo tự động.
- `sku`: một mã có ý nghĩa nghiệp vụ; nếu đang áp dụng chính sách duy nhất **toàn hệ thống**, bảo vệ bằng `UNIQUE`.

`UNIQUE` không yêu cầu mọi hàng phải có giá trị của cột như `PRIMARY KEY`. Nếu `sku` là thông tin bắt buộc, cần viết `sku TEXT NOT NULL UNIQUE`, thay vì chỉ `UNIQUE(sku)`.

### 5.1. Khai báo ở mức cột hoặc bảng

Hai cách khai báo sau có cùng ý tưởng duy nhất trên một cột:

```sql
CREATE TEMP TABLE product_codes_a (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE
);

CREATE TEMP TABLE product_codes_b (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    CONSTRAINT uq_product_codes_b_sku UNIQUE (sku)
);
```

Dùng dạng `CONSTRAINT <tên> UNIQUE (...)` giúp đặt tên ràng buộc dễ đọc trong thông báo lỗi và script migration.

Với nhiều cột, phải dùng ràng buộc ở mức bảng:

```sql
CREATE TEMP TABLE inventory_by_warehouse (
    warehouse_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    CONSTRAINT pk_inventory_wh_sku
        PRIMARY KEY (warehouse_id, sku)
);
```

Ở đây cùng SKU có thể tồn tại ở nhiều kho, còn mỗi cặp **kho + SKU** chỉ có một dòng tồn kho.

## 6. Bảng so sánh `PRIMARY KEY` và `UNIQUE`

| Tiêu chí | `PRIMARY KEY` | `UNIQUE` |
|---|---|---|
| Mục đích chính | Định danh mỗi hàng một cách chuẩn tắc | Bảo vệ một hoặc nhiều quy tắc không trùng |
| Số ràng buộc trong một bảng | Tối đa **1** | Có thể **nhiều** |
| Số cột | Một cột hoặc tổ hợp nhiều cột | Một cột hoặc tổ hợp nhiều cột |
| `NULL` | **Không cho phép** ở mọi cột thành phần | Thường cho phép `NULL`, phụ thuộc quy tắc DBMS |
| Mối quan hệ với `FOREIGN KEY` | Đích tham chiếu phổ biến | Có thể là đích tham chiếu nếu thỏa quy tắc hệ quản trị |
| Chỉ mục tự động trong PostgreSQL | Có; chỉ mục B-tree duy nhất | Có; chỉ mục B-tree duy nhất cho ràng buộc |
| Cách chọn | Khóa ổn định, đơn giản, phục vụ định danh | Email, SKU, mã giao dịch, cặp thuộc tính theo phạm vi |

**Điểm cốt lõi:** Khóa chính là **một quyết định về định danh**, còn `UNIQUE` là **một quyết định về quy tắc không trùng**. Một cột có `UNIQUE` không tự biến thành khóa chính; ngược lại, bảng có khóa chính vẫn có thể cần nhiều quy tắc duy nhất khác.

Một ràng buộc `UNIQUE` trên thuộc tính cho phép `NULL` không phải lúc nào cũng tương đương một khóa ứng viên theo định nghĩa chặt chẽ, vì khóa ứng viên cần định danh được mọi hàng và không dựa vào giá trị thiếu.

## 7. `NULL`: khác biệt dễ nhầm nhất

Trong PostgreSQL, `UNIQUE` thông thường cho phép **nhiều `NULL`** trong cùng một cột. SQL `NULL` biểu diễn thiếu hoặc không biết dữ liệu, không phải một giá trị định danh thực để đem so sánh bằng nhau như chuỗi thông thường.

```sql
CREATE TEMP TABLE customers_optional_email (
    customer_id INTEGER PRIMARY KEY,
    email TEXT UNIQUE
);

INSERT INTO customers_optional_email (customer_id, email)
VALUES
    (1, 'lan@example.test'),
    (2, NULL),
    (3, NULL);
-- Hợp lệ trong PostgreSQL với UNIQUE thông thường.

-- Lệnh sau cố ý bị từ chối:
INSERT INTO customers_optional_email (customer_id, email)
VALUES (4, 'lan@example.test');
```

Tại đây, nhiều người chưa có email không được coi là sử dụng **cùng một email**. Đó thường là hành vi phù hợp.

### 7.1. `UNIQUE` không thay `NOT NULL`

Nếu mọi tài khoản bắt buộc có email duy nhất, cần kết hợp:

```sql
email TEXT NOT NULL UNIQUE
```

Với email không bắt buộc, chọn `email TEXT UNIQUE` có thể đúng, nhưng vẫn cần quyết định liệu nhiều tài khoản **được chia sẻ một địa chỉ email** hay không. Tính duy nhất của email là **chính sách sản phẩm**, không phải một chân lý kỹ thuật áp dụng cho mọi hệ thống.

### 7.2. `UNIQUE` ghép có thành phần `NULL`

Giả sử hai cột `(country_code, external_code)` có ràng buộc `UNIQUE`. Trong PostgreSQL với hành vi mặc định, các hàng có cùng `country_code` nhưng `external_code IS NULL` **vẫn có thể cùng tồn tại**. Những cặp có ít nhất một thành phần `NULL` không bị coi là trùng theo cách kiểm tra duy nhất mặc định.

```sql
CREATE TEMP TABLE external_items (
    id INTEGER PRIMARY KEY,
    country_code TEXT NOT NULL,
    external_code TEXT,
    UNIQUE (country_code, external_code)
);

INSERT INTO external_items VALUES
    (1, 'VN', NULL),
    (2, 'VN', NULL),
    (3, 'VN', 'A01');

-- Lệnh sau cố ý bị từ chối:
INSERT INTO external_items VALUES
    (4, 'VN', 'A01');
```

**Không dùng `UNIQUE` ghép với một cột có thể `NULL` rồi mặc định mọi cặp đều bị kiểm soát không trùng như giá trị đầy đủ.** Khi thiết kế khóa nghiệp vụ, phải quyết định cách xử lý dữ liệu thiếu.

### 7.3. `NULLS NOT DISTINCT`: lựa chọn khác trong PostgreSQL

PostgreSQL **15 trở lên** hỗ trợ yêu cầu coi `NULL` như không khác nhau **trong kiểm tra duy nhất**:

```sql
CREATE TEMP TABLE one_missing_reference (
    id INTEGER PRIMARY KEY,
    reference_code TEXT,
    CONSTRAINT uq_reference_code
        UNIQUE NULLS NOT DISTINCT (reference_code)
);

INSERT INTO one_missing_reference VALUES (1, NULL);

-- Lệnh sau cố ý bị từ chối: NULL thứ hai bị coi là trùng.
INSERT INTO one_missing_reference VALUES (2, NULL);
```

Đây là tính năng có **cú pháp và phiên bản cụ thể** của PostgreSQL; không nên coi nó là hành vi mặc định của mọi DBMS.

**Nhiều miền nghiệp vụ không cần cấm hai hàng đều thiếu dữ liệu.** Trong quản lý khách hàng, quy tắc “chỉ một người được thiếu email” thường vô lý. Chỉ chọn `NULLS NOT DISTINCT` khi đã chứng minh đó là yêu cầu thật.

## 8. Duy nhất theo phạm vi: tổ hợp cột mới là khóa nghiệp vụ

Giả sử nền tảng phục vụ nhiều doanh nghiệp (tenant). Mỗi doanh nghiệp được quản lý SKU của riêng mình:

| tenant_id | sku | Có hợp lệ? |
|---|---|---|
| `T01` | `KEY-01` | Có |
| `T02` | `KEY-01` | Có — khác tenant |
| `T01` | `KEY-02` | Có |
| `T01` | `KEY-01` (thêm lần nữa) | Không — trùng trong tenant |

Với quy tắc này, `UNIQUE(sku)` **quá chặt**, vì vô tình cấm hai tenant dùng cùng SKU. Cần:

```sql
CREATE TABLE tenant_products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_tenant_products_tenant_sku
        UNIQUE (tenant_id, sku)
);
```

Sau đó:

```sql
INSERT INTO tenant_products(tenant_id, sku, product_name)
VALUES
    ('T01', 'KEY-01', 'Bàn phím A'),
    ('T02', 'KEY-01', 'Bàn phím B'),
    ('T01', 'KEY-02', 'Bàn phím C');

-- Lệnh sau cố ý bị từ chối vì trùng (tenant_id, sku):
INSERT INTO tenant_products(tenant_id, sku, product_name)
VALUES ('T01', 'KEY-01', 'Một bản ghi thứ hai');
```

**Tính duy nhất phải được phát biểu cùng phạm vi.** “SKU duy nhất” chưa đủ chính xác; “SKU duy nhất trong mỗi tenant” mới chuyển được thành ràng buộc `UNIQUE (tenant_id, sku)`.

### 8.1. Phạm vi khác: danh sách con, thời kỳ và nguồn ngoài

Các ví dụ tương tự:

- `UNIQUE(order_id, line_no)`: số thứ tự dòng duy nhất **trong một đơn**.
- `UNIQUE(warehouse_id, sku)`: SKU duy nhất **trong một kho**.
- `UNIQUE(provider, provider_transaction_id)`: mã giao dịch duy nhất **trong từng cổng thanh toán**, nếu nhà cung cấp chỉ cam kết duy nhất trong phạm vi đó.
- `UNIQUE(tenant_id, external_customer_code)`: mã khách do doanh nghiệp cấp, duy nhất **trong tenant**.

Đối với dữ liệu có yếu tố thời gian, quy tắc “mỗi mã duy nhất trong một năm” có thể dùng `UNIQUE(tenant_id, fiscal_year, code)` nếu đó đúng là định nghĩa nghiệp vụ. Nếu quy tắc là **các khoảng thời gian hiệu lực không được giao nhau**, `UNIQUE` thông thường **không đủ**; cần một mô hình và cơ chế loại trừ xung đột khoảng thời gian phù hợp.

### 8.2. Chống liên kết nhầm tenant

Cặp `(tenant_id, sku)` duy nhất cho phép tra cứu theo phạm vi tenant, nhưng chưa tự bảo đảm mọi bảng liên quan đều kiểm tra cùng tenant. Với hệ thống đa tenant, cần thiết kế **khóa ngoại và truy vấn** tương ứng; chỉ có `product_id` duy nhất toàn hệ thống không thay thế kiểm tra phân quyền tenant.

Một lựa chọn là duy trì thêm ràng buộc `UNIQUE(tenant_id, product_id)` ở bảng sản phẩm để bảng con có thể đặt khóa ngoại ghép chứa `tenant_id`, nếu điều đó phục vụ quy tắc chống tham chiếu chéo tenant. Việc lựa chọn phải nhất quán với sơ đồ khóa ngoại và chính sách truy cập.

## 9. Duy nhất có điều kiện: bản ghi đang hoạt động và soft delete

Có những quy tắc chỉ áp dụng cho một **tập con** bản ghi. Ví dụ sản phẩm đã lưu trữ có thể giữ mã SKU lịch sử, nhưng cửa hàng chỉ yêu cầu **không trùng SKU giữa các sản phẩm đang hoạt động**.

Nếu dùng `UNIQUE (tenant_id, sku)` cho cả lịch sử, việc tạo lại sản phẩm cùng SKU sau khi lưu trữ bản ghi cũ sẽ bị cấm. Trong PostgreSQL, có thể dùng **unique partial index**.

Ví dụ bảng khác, độc lập với `tenant_products` ở phần 8:

```sql
CREATE TABLE tenant_products_history (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    archived_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_active_tenant_sku
ON tenant_products_history (tenant_id, sku)
WHERE archived_at IS NULL;
```

Ý nghĩa:

- Hai sản phẩm **chưa lưu trữ** trong cùng tenant không được có cùng SKU.
- Bản ghi có `archived_at IS NOT NULL` không tham gia chỉ mục một phần này, nên dữ liệu lịch sử có thể chứa mã trùng.
- Muốn “kích hoạt lại” một bản ghi, phải kiểm tra xem đã có sản phẩm đang hoạt động dùng mã đó hay chưa. Việc thay `archived_at` về `NULL` cũng có thể gây lỗi duy nhất.

```sql
INSERT INTO tenant_products_history
    (tenant_id, sku, product_name, archived_at)
VALUES
    ('T01', 'MOU-01', 'Chuột đời cũ', '2026-12-01 00:00:00+07'),
    ('T01', 'MOU-01', 'Chuột đời mới', NULL);

-- Lệnh sau cố ý bị từ chối vì đã có bản ghi active:
INSERT INTO tenant_products_history
    (tenant_id, sku, product_name, archived_at)
VALUES ('T01', 'MOU-01', 'Chuột trùng active', NULL);
```

**Phân biệt:** `UNIQUE` khai báo trong bảng là **ràng buộc**; `CREATE UNIQUE INDEX ... WHERE ...` là **chỉ mục duy nhất có điều kiện** trong PostgreSQL, không phải một ràng buộc `UNIQUE` ở cú pháp khai báo bảng. Chỉ mục một phần không được dùng tùy tiện làm mục tiêu của khóa ngoại; khóa ngoại cần một đích tham chiếu đáp ứng yêu cầu duy nhất của DBMS.

Soft delete không làm mất nghĩa vụ lưu giữ và nhất quán lịch sử. Nếu mã từng được ghi vào đơn hàng, nên tham chiếu bằng **ID bất biến của sản phẩm**, không chỉ bằng SKU có thể được tái sử dụng.

## 10. Duy nhất của văn bản: chữ hoa, khoảng trắng và chuẩn hóa

Hệ thống nhận hai email:

- `Lan@Example.test`
- `lan@example.test`

Nếu chính sách ứng dụng coi chúng là cùng địa chỉ khi kiểm tra duy nhất, một `UNIQUE(email)` đơn thuần trên `TEXT` có thể **không diễn đạt đúng yêu cầu**. PostgreSQL mặc định thường so sánh các chuỗi khác nhau về chữ hoa/thường là các giá trị phân biệt trong nhiều cấu hình.

Một cách thiết kế theo **quy tắc so khớp do ứng dụng chọn**:

```sql
CREATE TABLE customer_contacts (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT,
    CHECK (
        email IS NULL
        OR (
            char_length(btrim(email)) > 0
            AND email = btrim(email)
        )
    )
);

CREATE UNIQUE INDEX uq_customer_contacts_email_ci
ON customer_contacts (lower(email))
WHERE email IS NOT NULL;
```

Theo quy tắc trên, nếu đã có `Lan@Example.test`, không thể thêm `lan@example.test` vào một dòng khác vì giá trị `lower(email)` trùng. `CHECK` ngăn email chỉ toàn khoảng trắng và cấm khoảng trắng bao quanh theo chính sách minh họa.

**Đây là một chính sách đơn giản hóa, không phải trình xác thực email hoàn chỉnh.** Phần miền của email không phân biệt hoa/thường theo tiêu chuẩn DNS, nhưng phần địa chỉ local có những quy tắc kỹ thuật riêng; thực tế nhiều ứng dụng chọn so khớp không phân biệt hoa/thường cho trải nghiệm người dùng. Cần thống nhất chính sách về Unicode, dấu, chuẩn hóa và quy tắc của nhà cung cấp email trước khi áp dụng cho dữ liệu thật.

### 10.1. Không tự biến mọi văn bản thành một dạng chung

- Mã SKU có thể phân biệt `ab-01` và `AB-01` nếu đơn vị kinh doanh quy định khác nhau.
- Email có thể áp dụng so khớp riêng.
- Số điện thoại cần chuẩn hóa dạng quốc tế theo thư viện phù hợp nếu dùng làm khóa, nhưng một số điện thoại có thể được nhiều người dùng chung.
- Tên khách hàng **không nên duy nhất**; nhiều người thật có cùng họ tên.

Chỉ mục biểu thức như `lower(email)` có thể bảo vệ một quy tắc không trùng mà không cần lưu thêm cột riêng. Nhưng với hệ thống nhiều DBMS hoặc quy tắc so khớp phức tạp, có thể cân nhắc một trường **canonical value** được quản lý nhất quán ở ứng dụng và database.

### 10.2. Collation có ảnh hưởng tới duy nhất không?

Có. Cơ chế so sánh chuỗi và collation có thể làm thay đổi tiêu chí hai chuỗi được coi là tương đương đối với một số kiểu chỉ mục/ràng buộc. Không mặc định cùng một DDL sẽ cho kết quả giống nhau giữa các database, phiên bản hoặc cấu hình collation. Khi nâng cấp/cập nhật collation, cần kiểm thử lại kết quả so sánh và chỉ mục liên quan.

## 11. Khóa chính, khóa duy nhất và khóa ngoại phối hợp thế nào?

`PRIMARY KEY` và `UNIQUE` bảo vệ bản ghi **ở bảng đích**; `FOREIGN KEY` bảo vệ **tham chiếu từ bảng khác tới bản ghi đích**.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears_in"
    ORDERS ||--o{ PAYMENTS : "has_attempts"

    CUSTOMERS {
      bigint customer_id PK
      text customer_code UK
      text full_name
    }
    ORDERS {
      bigint order_id PK
      bigint customer_id FK
    }
    PRODUCTS {
      bigint product_id PK
      text sku UK
    }
    ORDER_ITEMS {
      bigint order_id PK,FK
      int line_no PK
      bigint product_id FK
    }
    PAYMENTS {
      bigint payment_id PK
      bigint order_id FK
      text request_key UK
    }
```

Sơ đồ thể hiện cấu trúc minh họa. Quan hệ “đơn có ít nhất một dòng hàng” là **quy tắc nghiệp vụ** cần thêm kiểm soát; `FOREIGN KEY` và `PRIMARY KEY` riêng lẻ không tự buộc mỗi đơn phải có ít nhất một dòng.

### 11.1. Khóa ngoại không tự làm cột con duy nhất

```sql
CREATE TABLE order_notes (
    note_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    note_text TEXT NOT NULL
);
```

Một đơn có thể có **nhiều** `order_notes` vì `order_id` trong bảng con **không có `UNIQUE`**. `FOREIGN KEY` chỉ kiểm tra rằng mỗi `order_id` trỏ tới một đơn tồn tại.

Nếu muốn mỗi đơn có **tối đa một** bản ghi thông tin bổ sung:

```sql
CREATE TABLE order_receipt_details (
    order_id BIGINT PRIMARY KEY REFERENCES orders(order_id),
    recipient_name TEXT NOT NULL,
    recipient_address TEXT NOT NULL
);
```

`order_id` vừa là khóa ngoại vừa là khóa chính của bảng con, cho quan hệ **0 hoặc 1 bản ghi con trên mỗi đơn**. Muốn buộc mọi đơn đều phải có bản ghi con, cần thêm quy trình và cơ chế bảo đảm tương ứng; ràng buộc một chiều trên bảng con chưa làm được điều đó.

### 11.2. Có thể khóa ngoại tham chiếu một `UNIQUE` không?

Có, nếu tập cột đích được bảo vệ theo điều kiện hệ quản trị cho phép. Trong PostgreSQL, mục tiêu FK phải là khóa chính, một ràng buộc duy nhất **không trì hoãn**, hoặc các cột của chỉ mục duy nhất **không phải chỉ mục một phần** đáp ứng yêu cầu.

Ví dụ nếu `products.sku TEXT NOT NULL UNIQUE` là mã ổn định, một bảng con có thể tham chiếu `products(sku)`. Tuy nhiên, tham chiếu bằng `product_id` thường bền hơn khi SKU được phép thay đổi hoặc tái sử dụng.

**Khóa ngoại và tính duy nhất không thay thế nhau:** muốn chặn ID trùng thì dùng PK/UNIQUE ở bảng sở hữu; muốn chặn tham chiếu đến dữ liệu không tồn tại thì dùng FK ở bảng con.

## 12. Ghi đồng thời: kiểm tra trước ở ứng dụng vẫn có thể trùng

Giả sử hai yêu cầu đăng ký cùng mã khách `C009` diễn ra gần như đồng thời.

```mermaid
sequenceDiagram
    participant A as Yêu cầu A
    participant B as Yêu cầu B
    participant DB as Database

    A->>DB: SELECT có customer_code C009?
    DB-->>A: Chưa có
    B->>DB: SELECT có customer_code C009?
    DB-->>B: Chưa có
    A->>DB: INSERT C009
    DB-->>A: Thành công
    B->>DB: INSERT C009
    DB-->>B: unique_violation 23505
```

Nếu database **không có** `UNIQUE(customer_code)`, cả hai lần `INSERT` có thể cùng thành công và tạo trùng. Nếu có `UNIQUE`, hệ quản trị xử lý xung đột ở thời điểm ghi; một yêu cầu thành công, yêu cầu còn lại phải xử lý lỗi hoặc quy trình upsert theo thiết kế.

Cách “`SELECT` trước rồi `INSERT` nếu không có” **vẫn có thể hữu ích để đưa thông báo sớm**, nhưng **không phải cơ chế bảo vệ duy nhất cuối cùng**. Một kiểm tra trước không bảo đảm không có giao dịch khác chèn dữ liệu vào giữa hai bước.

### 12.1. Ứng dụng cần phân loại lỗi

Ví dụ khi đăng ký mã khách:

1. Kiểm tra định dạng và miền giá trị trước khi gửi DB.
2. Gửi lệnh `INSERT` thông qua tham số hóa.
3. Nếu thành công, dùng mã định danh do DB trả về.
4. Nếu DB báo `23505`, xác định **ràng buộc nào** bị vi phạm để đưa thông báo phù hợp (“mã khách đã tồn tại” hoặc “email đã được sử dụng”).
5. Tránh tự động retry vô hạn một lệnh chèn vi phạm ràng buộc rõ ràng; chỉ retry khi nghiệp vụ hoặc lỗi tạm thời cho phép.

Cần phân biệt lỗi dữ liệu trùng thật với lỗi mạng khiến khách **không biết thao tác trước đã thành công hay chưa**. Với các thao tác cần chống gửi lại, nên dùng **idempotency key** có phạm vi và thời gian sống rõ ràng.

### 12.2. `ON CONFLICT` cho ghi idempotent

PostgreSQL hỗ trợ `INSERT ... ON CONFLICT`. Ví dụ một yêu cầu tạo khách hàng có mã `C009`:

```sql
INSERT INTO customers (customer_code, full_name, email)
VALUES ('C009', 'Nguyễn Lan', 'lan9@example.test')
ON CONFLICT (customer_code) DO NOTHING
RETURNING customer_id;
```

Nếu `customer_code` chưa tồn tại, lệnh trả về ID hàng mới. Nếu mã đã tồn tại, `DO NOTHING` không tạo bản ghi và **`RETURNING` không trả hàng mới**. Ứng dụng phải phân biệt hai kết quả.

**Không mặc định “trùng khóa thì thành công cùng nghĩa”**: nếu lệnh cũ ghi khách A và lệnh mới cố ghi khách B với cùng mã, bỏ qua xung đột có thể che lỗi dữ liệu. Với idempotency key thanh toán, hãy kiểm tra dữ liệu yêu cầu gốc và yêu cầu lặp có cùng ý nghĩa trước khi trả kết quả cũ.

### 12.3. Upsert cần giữ đúng quy tắc nghiệp vụ

Có thể dùng `DO UPDATE` khi muốn cập nhật bản ghi có sẵn:

```sql
INSERT INTO products (sku, product_name, current_price_vnd)
VALUES ('MOU-01', 'Chuột không dây', 250000)
ON CONFLICT (sku) DO UPDATE
SET product_name = EXCLUDED.product_name,
    current_price_vnd = EXCLUDED.current_price_vnd
RETURNING product_id, sku, current_price_vnd;
```

Đây là lựa chọn phù hợp **chỉ nếu** nghiệp vụ định nghĩa “nhận cùng SKU thì cập nhật sản phẩm đó”. Nó không phù hợp để tự ý đổi giá chốt trên các đơn đã mua hoặc ghi đè dữ liệu của tenant khác. `ON CONFLICT` dựa vào chỉ mục/ràng buộc phù hợp; với `UNIQUE` dạng deferrable hoặc partial index có những điều kiện và giới hạn riêng cần đọc theo DBMS.

## 13. Thanh toán: bảo vệ hai loại duy nhất khác nhau

Hệ thống thanh toán thường cần phân biệt:

- **Mã yêu cầu do hệ thống tạo** để chống xử lý lặp khi client gửi lại.
- **Mã giao dịch do nhà cung cấp cấp** để đối soát callback, có thể chưa tồn tại lúc yêu cầu đang `pending`.

Một lược đồ tối giản:

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    provider TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    provider_transaction_id TEXT,
    amount_vnd NUMERIC(14,0) NOT NULL CHECK (amount_vnd > 0),
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'succeeded', 'failed')),
    CONSTRAINT uq_payments_provider_request
        UNIQUE (provider, idempotency_key),
    CONSTRAINT uq_payments_provider_tx
        UNIQUE (provider, provider_transaction_id)
);
```

Giải thích:

- `payment_id`: PK cho bản ghi lần thử thanh toán.
- `(provider, idempotency_key)`: khóa nghiệp vụ chống tạo **hai lần thử** từ cùng yêu cầu trong phạm vi nhà cung cấp của ví dụ.
- `(provider, provider_transaction_id)`: ngăn dùng lại một mã giao dịch nhà cung cấp cho hai bản ghi, **nếu mã có giá trị**.
- `provider_transaction_id` có thể `NULL` khi pending; với `UNIQUE` thông thường PostgreSQL cho phép nhiều bản ghi pending chưa có mã provider.

**Không đồng nghĩa** rằng chỉ khai báo hai `UNIQUE` là đủ ngăn thu tiền hai lần. Hệ thống vẫn cần kiểm tra chữ ký callback, trạng thái giao dịch, số tiền, mã đơn, thao tác cập nhật nguyên tử, kiểm soát hai lần thanh toán thành công và đối soát với nhà cung cấp. `UNIQUE` là một lớp bảo vệ định danh, không thay thế quy trình thanh toán.

### 13.1. Cùng một mã giao dịch ở hai cổng có được trùng không?

Nếu hai cổng `GW_A` và `GW_B` có thể độc lập cấp cùng chuỗi mã `TX001`, cặp `(provider, provider_transaction_id)` mới đúng phạm vi.

Nếu một nhà cung cấp **bảo đảm mã giao dịch duy nhất toàn cầu** và nghiệp vụ yêu cầu theo chính cam kết đó, `UNIQUE(provider_transaction_id)` có thể là quy tắc mạnh hơn. Phải lấy **hợp đồng của nguồn dữ liệu** làm chuẩn, không chọn phạm vi ngẫu nhiên.

## 14. Ràng buộc duy nhất và chỉ mục: liên quan nhưng khác mục tiêu

Trong PostgreSQL, khai báo `PRIMARY KEY` hoặc `UNIQUE` thường làm DBMS tạo **chỉ mục B-tree duy nhất** để thực thi ràng buộc.

```sql
CREATE TABLE simple_devices (
    device_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    serial_number TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL
);
```

Bảng này đã có chỉ mục hỗ trợ PK và `UNIQUE(serial_number)`, nên không cần thêm một `CREATE INDEX ON simple_devices(serial_number)` giống hệt chỉ để tìm bằng dấu `=`. Chỉ mục thừa chiếm dung lượng và làm tăng chi phí ghi.

### 14.1. `CREATE INDEX` thông thường không ngăn trùng

```sql
CREATE INDEX idx_simple_devices_model
ON simple_devices (model);
```

Chỉ mục thường có thể giúp truy vấn theo `model` nhanh hơn, nhưng **cho phép nhiều hàng cùng model**. Muốn cấm trùng, cần cơ chế **unique constraint / unique index** phù hợp.

Tương tự:

```sql
SELECT DISTINCT model FROM simple_devices;
```

`DISTINCT` chỉ loại kết quả trùng **trong truy vấn**, không thay đổi dữ liệu và không ngăn chèn trùng sau này. Đây là sự khác biệt giữa **truy vấn kết quả duy nhất** và **bảo vệ bất biến dữ liệu duy nhất**.

### 14.2. Khóa chính không đồng nghĩa “cột đầu tiên cần index”

Chọn `PRIMARY KEY` theo **định danh ổn định của hàng**, không chỉ vì cột đó thường xuất hiện trong `WHERE`. Chỉ mục phục vụ tra cứu có thể được tạo bổ sung cho nhiều bộ lọc khác.

Với khóa ghép `(order_id, line_no)`, thứ tự cột ảnh hưởng cách hệ quản trị có thể dùng chỉ mục cho truy vấn; thứ tự `(order_id, line_no)` phù hợp khi thường đọc các dòng theo đơn. Nhưng **đúng về tính duy nhất** của bộ hai cột không phụ thuộc thứ tự viết: cả hai cách đều chặn trùng cùng tổ hợp giá trị, trong khi khả năng tối ưu truy vấn có thể khác.

## 15. Thêm `UNIQUE` vào bảng đã có dữ liệu

Dữ liệu từ giai đoạn trước có thể đang trùng, vì hệ thống chưa có ràng buộc hoặc ứng dụng cũ đã cho phép ghi sai. Trước khi thêm, cần **khảo sát và xác định quy tắc xử lý**, không xóa dữ liệu tùy tiện.

### 15.1. Tìm giá trị trùng hiện tại

Giả sử bảng `legacy_products` đang tồn tại và có `sku`:

```sql
SELECT sku, COUNT(*) AS occurrences
FROM legacy_products
WHERE sku IS NOT NULL
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, sku;
```

Truy vấn tìm mã trùng đúng theo cách nhóm của cơ sở dữ liệu. Nếu quy tắc nghiệp vụ **không phân biệt hoa/thường**, kiểm tra theo cùng biểu thức chuẩn hóa mà ràng buộc tương lai sẽ dùng:

```sql
SELECT lower(btrim(sku)) AS normalized_sku,
       COUNT(*) AS occurrences
FROM legacy_products
WHERE sku IS NOT NULL
GROUP BY lower(btrim(sku))
HAVING COUNT(*) > 1
ORDER BY occurrences DESC;
```

**Không tự động quyết định xóa dòng nào** chỉ vì chúng có cùng mã. Có thể một dòng chứa đơn hàng lịch sử, một dòng là bản ghi ngừng hoạt động, hoặc phạm vi duy nhất cần tính theo tenant. Xác định định danh chính thức, quan hệ khóa ngoại và quy tắc hợp nhất trước khi thay đổi.

### 15.2. Quy trình triển khai ở mức tổng quan

1. **Xác định bất biến:** cột nào, phạm vi nào, có cho `NULL` không, có phân biệt hoa/thường không, áp dụng cho bản ghi active hay toàn bộ lịch sử.
2. **Kiểm tra dữ liệu hiện tại:** phát hiện trùng, rỗng, biến thể chuẩn hóa và phụ thuộc từ bảng con.
3. **Lập kế hoạch sửa sai:** chỉnh nguồn phát sinh trùng, xử lý dữ liệu trùng với người sở hữu nghiệp vụ, giữ log và mapping cần thiết.
4. **Triển khai ràng buộc/chỉ mục:** lựa chọn phương án tạo chỉ mục và mức gián đoạn chấp nhận được theo kích thước bảng, quyền vận hành và phiên bản DB.
5. **Đánh giá ảnh hưởng:** ứng dụng cần xử lý `23505`, đơn vị triển khai cần kiểm tra truy vấn, ghi đồng thời và giám sát sau thay đổi.

Ví dụ DDL trên một bảng **đã sạch dữ liệu**:

```sql
ALTER TABLE legacy_products
ADD CONSTRAINT uq_legacy_products_sku UNIQUE (sku);
```

**Thao tác thêm ràng buộc có thể thất bại nếu còn dữ liệu trùng hoặc cần khóa tài nguyên.** Với bảng PostgreSQL lớn, có thể cần tạo chỉ mục duy nhất `CONCURRENTLY` rồi gắn constraint theo chiến lược thích hợp, nhưng cách này có giới hạn (ví dụ `CREATE INDEX CONCURRENTLY` không chạy trong transaction block) và cần xử lý cả tình huống tạo index thất bại. Đây là công việc migration có kế hoạch, không phải lệnh nên chạy tùy tiện trên production.

## 16. `UNIQUE` có thể biểu diễn mọi quy tắc “không trùng” không?

Không. Các trường hợp dưới đây yêu cầu mô hình hoặc cơ chế bổ sung:

| Quy tắc | Vì sao `UNIQUE` thông thường chưa đủ? | Hướng thiết kế |
|---|---|---|
| Không được có hai đơn hàng cùng mã `order_id` | Đủ với `PRIMARY KEY` | Định danh duy nhất, không `NULL` |
| Một mã SKU không trùng **trong tenant** | `UNIQUE(sku)` sai phạm vi | `UNIQUE(tenant_id, sku)` |
| Chỉ bản ghi **đang hoạt động** mới cần không trùng | `UNIQUE` toàn bảng quá chặt | Unique partial index (nếu DBMS hỗ trợ) |
| Email so sánh không phân biệt chữ hoa | `UNIQUE(email)` có thể không đúng cách so sánh | Chỉ mục biểu thức/chuẩn hóa |
| Khoảng thời gian đặt phòng không được chồng lấn | Hai khoảng khác nhau vẫn có thể giao nhau | Ràng buộc loại trừ khoảng thời gian hoặc logic giao dịch phù hợp |
| Một đơn phải có ít nhất một dòng hàng | Không liên quan tính duy nhất của một giá trị | Transaction, quy trình hoặc constraint nâng cao |
| Tổng thanh toán thành công không vượt tổng đơn | Liên quan nhiều bản ghi và phép tổng hợp | Transaction, khóa/đối soát nghiệp vụ |
| Gửi lại callback không làm cập nhật tiền hai lần | Một khóa duy nhất chưa bảo vệ toàn bộ chuyển trạng thái | Idempotency + xác thực callback + cập nhật nguyên tử |

**Bài học:** `UNIQUE` rất mạnh khi quy tắc là **hai hàng không được có cùng giá trị/cùng bộ giá trị trong phạm vi xác định**. Nó không thể thay thế mọi ràng buộc liên bảng, ràng buộc tổng hợp và quy tắc thời gian.

## 17. Trong cơ sở dữ liệu phi quan hệ thì sao?

Module `DATABASE_FUNDAMENTALS` cũng xét các mô hình phi quan hệ. Chức năng “không trùng” vẫn cần, nhưng **khả năng ràng buộc và phạm vi kiểm tra** có thể khác nhau giữa hệ quản trị:

- Cơ sở dữ liệu tài liệu có thể có `_id` duy nhất và unique index cho trường tài liệu, nhưng quy tắc với dữ liệu thiếu, dữ liệu lồng và shard cần đọc tài liệu của công cụ cụ thể.
- Kho khóa–giá trị có thể dùng một khóa duy nhất làm định danh bản ghi, nhưng không nhất thiết có cơ chế `UNIQUE` cho mọi thuộc tính khác.
- Cache hoặc search index có thể dùng ID tài liệu để ghi đè/khử trùng ở một số thao tác, nhưng không mặc nhiên bảo đảm quy tắc giao dịch của nguồn nghiệp vụ.
- Nếu dữ liệu có nhiều bản sao hoặc partition, cần biết **điểm kiểm soát duy nhất và transaction** của từng hệ thống; một thao tác chỉ “đọc xem có rồi” không ngăn ghi trùng đồng thời.

Lựa chọn DBMS phải xét **ngôn ngữ truy vấn, mô hình dữ liệu, mức nhất quán, ràng buộc, chỉ mục và cơ chế vận hành**. Đừng giả định `UNIQUE` có cùng hành vi ở mọi sản phẩm chỉ vì tên tính năng giống nhau.

## 18. Bài tập tự luyện có đáp án

### Bài 1 — Tên khách hàng có nên `UNIQUE`?

Hai khách đều tên “Nguyễn Văn An”. Có nên viết `full_name TEXT UNIQUE` để “giữ dữ liệu sạch”?

**Đáp án:** Không. Tên không phải định danh duy nhất trong nghiệp vụ. Dùng `customer_id` làm PK; tên có thể trùng và thay đổi.

### Bài 2 — Khóa chính và mã nghiệp vụ

Một bảng `products` có `product_id BIGINT` sinh bởi hệ thống, `sku TEXT` bắt buộc duy nhất toàn cửa hàng. Hãy chọn ràng buộc.

**Đáp án:**

```sql
product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
sku TEXT NOT NULL UNIQUE
```

`product_id` là định danh chính, `sku` là quy tắc không trùng độc lập.

### Bài 3 — Khóa ghép dòng đơn

Có hai đơn `101` và `102`, mỗi đơn đều có dòng `1`. Cần ngăn hai dòng cùng số trong một đơn nhưng vẫn cho hai đơn cùng dòng 1. Dùng khóa nào?

**Đáp án:** `PRIMARY KEY (order_id, line_no)` hoặc một khóa surrogate kèm `UNIQUE (order_id, line_no)` nếu thiết kế có lý do riêng.

### Bài 4 — `UNIQUE` và `NULL`

Với `email TEXT UNIQUE` trong PostgreSQL (cấu hình mặc định), hai hàng khác nhau có `email = NULL` có hợp lệ không?

**Đáp án:** Có. `UNIQUE` thông thường cho phép nhiều `NULL`. Nếu bắt buộc mọi hàng có email, cần thêm `NOT NULL`; nếu cần chính sách xử lý `NULL` khác, phải thiết kế riêng.

### Bài 5 — Duy nhất theo tenant

Tenant A và tenant B đều có SKU `PEN-01`. Ràng buộc nào cho phép hai trường hợp đó nhưng cấm trùng trong từng tenant?

**Đáp án:** `UNIQUE (tenant_id, sku)` với các cột tham gia được xác định `NOT NULL` theo quy tắc tương ứng.

### Bài 6 — Khóa ngoại có khiến chỉ một bản ghi con được tham chiếu?

Bảng `order_notes` có `order_id REFERENCES orders(order_id)`. Một đơn có thể có ba ghi chú không?

**Đáp án:** Có, nếu không có ràng buộc duy nhất trên `order_notes.order_id`. FK chỉ bảo đảm mỗi ghi chú tham chiếu tới đơn tồn tại.

### Bài 7 — Soft delete

Sản phẩm đã lưu trữ và sản phẩm đang bán có cùng SKU, trong cùng tenant. Nếu quy tắc chỉ cấm trùng **giữa các sản phẩm đang bán**, `UNIQUE(tenant_id, sku)` có phù hợp không?

**Đáp án:** Quá chặt. Trên PostgreSQL, có thể dùng unique partial index theo `archived_at IS NULL`; đồng thời tham chiếu lịch sử bằng ID ổn định.

### Bài 8 — Ghi đồng thời

Hai yêu cầu cùng kiểm tra mã `C009` chưa tồn tại, sau đó cùng `INSERT`. Tại sao kiểm tra `SELECT` trước chưa đủ?

**Đáp án:** Do race condition: cả hai có thể đọc cùng trạng thái trước khi một yêu cầu ghi. Ràng buộc `UNIQUE(customer_code)` ở database mới bảo vệ kết quả ghi, một yêu cầu sẽ nhận lỗi/xử lý xung đột.

### Bài 9 — Email và chữ hoa

Ứng dụng coi `Lan@Example.test` và `lan@example.test` tương đương. Có chắc `UNIQUE(email)` trên `TEXT` mặc định đáp ứng không?

**Đáp án:** Không. Cần chính sách so sánh và chỉ mục biểu thức hoặc chuẩn hóa giá trị, ví dụ `CREATE UNIQUE INDEX ... ON ... (lower(email))` theo điều kiện phù hợp.

### Bài 10 — `DISTINCT` có sửa lỗi trùng dữ liệu?

Truy vấn `SELECT DISTINCT sku FROM products` không trả trùng SKU. Điều đó có chứng minh bảng không có hai hàng trùng SKU không?

**Đáp án:** Không. `DISTINCT` chỉ khử trùng kết quả truy vấn; bảng vẫn có thể chứa nhiều dòng cùng SKU. Cần `UNIQUE`/unique index theo đúng phạm vi để bảo vệ dữ liệu.

### Bài 11 — Mã giao dịch thanh toán

Cổng A và cổng B đều có mã giao dịch `TX-001`, nhưng mỗi cổng cam kết mã duy nhất trong phạm vi của nó. Nên ràng buộc như thế nào?

**Đáp án:** `UNIQUE(provider, provider_transaction_id)`, đồng thời cân nhắc cho phép `NULL` khi nhà cung cấp chưa cấp mã và quy tắc idempotency riêng.

### Bài 12 — Kiểm tra dữ liệu cũ

Trước khi thêm `UNIQUE(sku)` vào bảng lịch sử, cần làm gì?

**Đáp án:** Xác định đúng phạm vi và quy tắc lịch sử, chạy truy vấn `GROUP BY sku HAVING COUNT(*) > 1` (hoặc theo dạng chuẩn hóa tương ứng), kiểm tra quan hệ FK, xử lý bản ghi trùng theo quyết định nghiệp vụ và lập kế hoạch migration.

## 19. Checklist quyết định khóa và ràng buộc duy nhất

Trước khi tạo `PRIMARY KEY` hoặc `UNIQUE`, hãy trả lời:

1. **Đối tượng nào cần được định danh?** ID này có ổn định qua thay đổi tên, email, SKU hoặc trạng thái không?
2. **Khóa ứng viên là gì?** Cột/tổ hợp nào thực sự duy nhất theo quy tắc lâu dài, không chỉ theo dữ liệu mẫu?
3. **Khóa chính có bắt buộc và không `NULL` không?** Mỗi bảng có đúng một lựa chọn khóa chính hay chưa?
4. **Quy tắc duy nhất nằm trong phạm vi nào?** Toàn bộ bảng, tenant, kho, đơn, nhà cung cấp hay thời kỳ?
5. **Tổ hợp nào mới định danh được dòng?** Ví dụ `(order_id, line_no)` hay `(tenant_id, sku)`.
6. **`NULL` được phép không?** Nếu cho phép, những hàng có giá trị thiếu được xem thế nào?
7. **So sánh văn bản theo quy tắc nào?** Phân biệt hoa/thường, khoảng trắng, dấu và chuẩn hóa Unicode ra sao?
8. **Áp dụng cho mọi bản ghi hay chỉ bản ghi hoạt động?** Có soft delete hoặc lịch sử mã tái sử dụng không?
9. **Những bảng nào sẽ tham chiếu khóa?** Đã chọn PK/FK/unique phù hợp để giữ tính toàn vẹn tham chiếu chưa?
10. **Hệ thống xử lý ghi đồng thời thế nào?** Có dựa vào ràng buộc ở database, phân loại `23505` và xử lý idempotency không?
11. **Dữ liệu cũ có trùng không?** Đã profiling, lên kế hoạch chuẩn hóa, xử lý các mối quan hệ và migration chưa?
12. **Chỉ mục có cần bổ sung không?** Ràng buộc đã tạo index gì, truy vấn thực tế và chi phí ghi ra sao?

## 20. Ghi nhớ cốt lõi

**`PRIMARY KEY`** chọn định danh chuẩn tắc của hàng: duy nhất, không `NULL`, một ràng buộc trên mỗi bảng và có thể là khóa ghép. **`UNIQUE`** bảo vệ những quy tắc duy nhất khác theo **một cột hoặc tổ hợp cột**, có thể có nhiều ràng buộc trên cùng bảng; cách xử lý `NULL` cần được xác định theo DBMS và yêu cầu cụ thể.

Hai công cụ này chỉ tạo ra kết quả đúng khi phạm vi duy nhất được phát biểu rõ: `customer_id` duy nhất toàn bảng, `(order_id, line_no)` duy nhất trong mỗi đơn, `(tenant_id, sku)` duy nhất trong mỗi doanh nghiệp, `(provider, transaction_id)` duy nhất trong từng cổng thanh toán. Với bản ghi đã lưu trữ, chuỗi cần chuẩn hóa hay quy tắc phức tạp hơn, có thể cần **unique index có điều kiện, chỉ mục biểu thức và logic nghiệp vụ bổ sung**.

Trong **DATABASE_FUNDAMENTALS**, hiểu `PRIMARY KEY` và `UNIQUE` là bước nền để thiết kế **khóa ngoại, chuẩn hóa dữ liệu, truy vấn SQL, transaction chống ghi trùng, chỉ mục và các luồng tích hợp ổn định**. Ràng buộc đúng là một cam kết được cơ sở dữ liệu thực thi trên mọi đường ghi hợp lệ, giúp các thành phần khác có thể dựa vào dữ liệu nhất quán.
