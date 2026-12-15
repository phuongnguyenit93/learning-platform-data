# Mô phỏng lỗi giữa chừng và hai phiên cùng cập nhật dữ liệu

Một cửa hàng trực tuyến nhận hai yêu cầu đặt mua sản phẩm gần như cùng lúc. Cả hai yêu cầu đều đọc thấy còn một sản phẩm trong kho. Nếu mỗi yêu cầu tự tính số lượng mới ở ứng dụng rồi ghi đè lại, hệ thống có thể bán vượt tồn kho hoặc làm mất một lần cập nhật.

Một tình huống khác xảy ra khi ứng dụng đã trừ tồn kho và tạo đơn hàng, nhưng gặp lỗi trước khi ghi chi tiết đơn. Nếu từng câu lệnh được commit riêng, database có thể giữ một đơn hàng dở dang và số tồn kho không còn khớp. Nếu các thay đổi nằm trong một transaction, rollback có thể đưa database về trạng thái trước thao tác.

Bài thực hành này kết hợp schema quan hệ, khóa và ràng buộc, SQL, transaction ACID, xử lý lỗi, concurrency control, chỉ mục và kiểm tra dữ liệu. Bạn sẽ mô phỏng lỗi giữa transaction, quan sát hai phiên cùng sửa một tài khoản, rồi so sánh cập nhật ghi đè với cập nhật nguyên tử, khóa bi quan và khóa lạc quan.

Bài học thuộc chương **Thực hành tổng hợp** của module DATABASE_FUNDAMENTALS. Môi trường minh họa dùng PostgreSQL và hai cửa sổ SQL độc lập. Cú pháp giám sát hoặc một số chi tiết transaction có thể khác giữa các DBMS; mục tiêu là hiểu hành vi và kiểm tra lại trên engine đang sử dụng.

## 1. Mục tiêu thực hành

Sau bài học, bạn có thể:

- Tạo một schema nhỏ có primary key, foreign key, unique key, check constraint và index.
- Giải thích vì sao các thay đổi thuộc cùng một nghiệp vụ cần nằm trong một transaction.
- Gây ra lỗi constraint có chủ đích và quan sát transaction bị hủy.
- Dùng ROLLBACK để bảo đảm không giữ lại một phần thay đổi.
- Phân biệt lỗi trước COMMIT với tình huống client mất kết nối sau khi gửi COMMIT.
- Mô phỏng lost update bằng hai session độc lập.
- Sửa lost update bằng atomic UPDATE, SELECT FOR UPDATE hoặc optimistic version check.
- Xác minh invariant bằng truy vấn kiểm tra sau mỗi thử nghiệm.
- Dùng idempotency key để tra cứu request có kết quả commit chưa rõ.
- Giải thích vai trò của snapshot giao dịch, log tồn kho và read model trong kiến trúc tổng thể.

## 2. Kịch bản và các invariant phải giữ

Ta mô phỏng một cửa hàng có khách hàng, sản phẩm, đơn hàng, dòng đơn, lịch sử biến động tồn kho và tài khoản.

Các quy tắc nghiệp vụ:

1. Số lượng tồn kho không được âm.
2. Mỗi đơn hàng phải thuộc về một khách hàng tồn tại.
3. Mỗi dòng đơn phải thuộc về một đơn hàng và một sản phẩm tồn tại.
4. Số lượng đặt phải lớn hơn 0.
5. Giá tại thời điểm bán phải được giữ trong dòng đơn để lịch sử không đổi khi catalog cập nhật.
6. Một lần checkout có một idempotency key duy nhất.
7. Trừ tồn kho, tạo đơn, tạo dòng đơn và ghi biến động tồn kho phải cùng thành công hoặc cùng bị hủy.
8. Một lần trừ tiền/tài khoản không được ghi đè thay đổi đã commit bởi một session khác.
9. Sau mỗi thử nghiệm, số dư và tồn kho phải thỏa các invariant.

### 2.1. Sơ đồ các thành phần

```mermaid
flowchart TD
    A["Ứng dụng checkout"] --> B["Transaction"]
    B --> C["Products / stock"]
    B --> D["Orders"]
    B --> E["Order items"]
    B --> F["Inventory movements"]
    G["Session A"] --> H["Accounts"]
    I["Session B"] --> H
    J["Constraints / locks / version"] -.-> B
    J -.-> H
    K["Read model / reports"] -.-> D
    K -.-> E
```

### 2.2. Phân biệt dữ liệu nguồn và snapshot

- Bảng products giữ tên, giá và tồn kho hiện tại.
- Bảng orders giữ trạng thái và tổng tiền của giao dịch.
- Bảng order_items lưu tên sản phẩm và đơn giá snapshot tại thời điểm bán.
- Bảng inventory_movements ghi lịch sử tăng/giảm tồn kho.
- Bảng accounts dùng riêng để thử concurrency.

Snapshot tên/giá trong order item không phải bản sao current state cần đồng bộ. Nó ghi lại điều kiện đã được chấp thuận cho giao dịch cụ thể.

## 3. Chuẩn bị môi trường PostgreSQL

Dùng một database thử nghiệm riêng hoặc schema được cấp phép để thực hành. Không chạy script trên database production hoặc schema có dữ liệu thật. Script tạo schema mới tên db_lab; nếu tên này đã tồn tại và không thuộc bài lab của bạn, hãy dùng một tên schema mới do bạn tự chọn.

Mở hai cửa sổ hoặc hai tab SQL độc lập, đặt tên **Session A** và **Session B**. Mỗi cửa sổ phải kết nối cùng một database thử nghiệm. Giữ cả hai cửa sổ mở để quan sát khóa và chờ.

Cần quyền tạo schema/table/index trong database thử nghiệm. Không cần quyền superuser.

## 4. Tạo schema, bảng và ràng buộc

Chạy phần tạo cấu trúc một lần trong một session:

```sql
CREATE SCHEMA db_lab;

CREATE TABLE db_lab.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(160) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE db_lab.products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(160) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    stock_qty INTEGER NOT NULL
        CHECK (stock_qty >= 0),
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0)
);

CREATE TABLE db_lab.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES db_lab.customers(customer_id),
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'PENDING', 'CONFIRMED', 'CANCELLED'
        )),
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE db_lab.order_items (
    order_item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES db_lab.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES db_lab.products(product_id),
    product_name_snapshot VARCHAR(160) NOT NULL,
    unit_price_snapshot NUMERIC(14, 2) NOT NULL
        CHECK (unit_price_snapshot >= 0),
    currency_code CHAR(3) NOT NULL,
    quantity INTEGER NOT NULL
        CHECK (quantity > 0),
    line_total NUMERIC(14, 2) NOT NULL
        CHECK (line_total >= 0)
);

CREATE TABLE db_lab.inventory_movements (
    movement_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES db_lab.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES db_lab.products(product_id),
    quantity_delta INTEGER NOT NULL
        CHECK (quantity_delta <> 0),
    reason VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE db_lab.accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(14, 2) NOT NULL
        CHECK (balance >= 0),
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version > 0)
);
```

### 4.1. Vì sao có các constraint này?

| Thành phần | Ràng buộc | Vai trò |
|---|---|---|
| customers | PRIMARY KEY | Định danh khách hàng |
| products | PRIMARY KEY, UNIQUE(sku) | Định danh sản phẩm và ngăn SKU trùng |
| products | CHECK giá/tồn/version | Chặn giá âm, tồn âm và version không hợp lệ |
| orders | FOREIGN KEY, CHECK status | Bảo vệ quan hệ và miền trạng thái |
| orders | UNIQUE(idempotency_key) | Ngăn cùng operation key tạo nhiều đơn |
| order_items | FOREIGN KEY, CHECK quantity/amount | Bảo vệ quan hệ và giá trị dòng đơn |
| inventory_movements | FOREIGN KEY, CHECK quantity_delta | Gắn lịch sử biến động với đơn và sản phẩm |
| accounts | CHECK(balance >= 0) | Ngăn số dư âm |

CHECK trên từng hàng không tự kiểm tra được tổng tiền của tất cả order items so với orders.total_amount. Quy tắc liên hàng đó cần được bảo vệ trong transaction và kiểm tra bằng truy vấn đối soát, hoặc dùng trigger/constraint trigger theo thiết kế cụ thể.

### 4.2. Tạo index cho các đường truy cập thường dùng

Primary key và unique constraint tự tạo index hỗ trợ tương ứng trong PostgreSQL. Foreign key ở phía bảng tham chiếu không tự động tạo index. Ta thêm index cho các truy vấn tìm đơn theo khách, tìm dòng theo đơn và tra lịch sử theo sản phẩm:

```sql
CREATE INDEX idx_orders_customer_created
    ON db_lab.orders(customer_id, created_at DESC);

CREATE INDEX idx_order_items_order
    ON db_lab.order_items(order_id);

CREATE INDEX idx_order_items_product
    ON db_lab.order_items(product_id);

CREATE INDEX idx_inventory_movements_product_created
    ON db_lab.inventory_movements(product_id, created_at DESC);
```

Index hỗ trợ đọc và kiểm tra tham chiếu nhưng làm tăng chi phí ghi và dung lượng. Không tạo index cho mọi cột một cách máy móc.

## 5. Nạp dữ liệu mẫu và xác minh ban đầu

```sql
INSERT INTO db_lab.customers (customer_id, full_name)
VALUES
    (1, 'Nguyen An'),
    (2, 'Tran Binh');

INSERT INTO db_lab.products (
    product_id, sku, product_name, unit_price,
    currency_code, stock_qty
)
VALUES
    (101, 'KB-101', 'Ban phim co', 100000.00, 'VND', 5),
    (102, 'MS-102', 'Chuot khong day', 250000.00, 'VND', 8);

INSERT INTO db_lab.accounts (
    account_id, owner_name, balance, version
)
VALUES
    (201, 'Tai khoan A', 1000.00, 1);
```

Kiểm tra:

```sql
SELECT * FROM db_lab.customers ORDER BY customer_id;
SELECT product_id, sku, stock_qty, version
FROM db_lab.products
ORDER BY product_id;
SELECT * FROM db_lab.accounts;
```

Kết quả ban đầu cần có sản phẩm 101 với tồn kho 5 và tài khoản 201 với số dư 1.000.

Nếu chạy lại trên cùng schema, các lệnh INSERT có thể báo trùng khóa. Đây là dấu hiệu dữ liệu mẫu đã được nạp; không xóa schema hoặc reset dữ liệu ngoài ý muốn chỉ để làm script chạy lại.

## 6. Thử nghiệm 1: tạo lỗi giữa transaction và rollback

Mục tiêu là chứng minh rằng nhiều thay đổi liên quan phải cùng thành công hoặc cùng bị hủy.

### 6.1. Bắt đầu transaction và trừ tồn kho

Trong Session A, chạy:

```sql
BEGIN;

UPDATE db_lab.products
SET stock_qty = stock_qty - 2,
    version = version + 1
WHERE product_id = 101
  AND stock_qty >= 2
RETURNING product_id, stock_qty, version;
```

Kết quả dự kiến là một hàng với tồn kho 3 và version 2. Điều kiện stock_qty >= 2 khiến thao tác không trừ nếu không đủ hàng.

Nếu UPDATE trả về 0 hàng, dừng nghiệp vụ và chạy ROLLBACK; không tiếp tục tạo đơn.

### 6.2. Tạo đơn hàng trong cùng transaction

Tiếp tục trong Session A:

```sql
INSERT INTO db_lab.orders (
    order_id, customer_id, status, total_amount, idempotency_key
)
VALUES (
    9001, 1, 'CONFIRMED', 200000.00, 'checkout-fail-9001'
);
```

Tại thời điểm này, thay đổi tồn kho và đơn hàng mới chỉ nằm trong transaction chưa commit.

### 6.3. Cố ý vi phạm foreign key

Chạy câu lệnh sau. product_id = 999 chưa tồn tại:

```sql
INSERT INTO db_lab.order_items (
    order_item_id, order_id, product_id,
    product_name_snapshot, unit_price_snapshot,
    currency_code, quantity, line_total
)
VALUES (
    9101, 9001, 999,
    'San pham khong ton tai', 100000.00,
    'VND', 2, 200000.00
);
```

PostgreSQL trả lỗi foreign key. Transaction hiện tại chuyển sang trạng thái aborted; các câu lệnh tiếp theo trong transaction sẽ không thực hiện thành công cho tới khi rollback.

### 6.4. Rollback toàn bộ

Trong Session A, chạy:

```sql
ROLLBACK;
```

Sau đó kiểm tra ở Session A hoặc Session B:

```sql
SELECT product_id, stock_qty, version
FROM db_lab.products
WHERE product_id = 101;

SELECT *
FROM db_lab.orders
WHERE order_id = 9001;

SELECT *
FROM db_lab.order_items
WHERE order_id = 9001;
```

Kết quả mong đợi:

- Sản phẩm 101 vẫn có stock_qty = 5 và version = 1.
- Không có order 9001.
- Không có order item 9101.

Lỗi xảy ra sau khi đã chạy UPDATE và INSERT order, nhưng rollback đã hủy tất cả thay đổi thuộc transaction. Đây là lợi ích của atomicity.

### 6.5. Vì sao không commit từng câu lệnh?

Nếu trừ kho được commit trước, rồi tạo order được commit riêng, lỗi ở bước order item sẽ để lại tồn kho đã giảm mà không có giao dịch hoàn chỉnh. Ứng dụng phải tự viết logic bù trừ và có thể thất bại lần nữa khi chạy bù.

Đặt các thay đổi cần cùng đúng trong một transaction giúp DBMS xử lý rollback nhất quán. Tuy nhiên, transaction chỉ bao trùm các thao tác tham gia cùng transaction manager; nó không tự rollback email, API thanh toán hay message đã gửi ra ngoài.

## 7. Thử nghiệm 2: thực hiện checkout thành công

Bây giờ tạo một giao dịch hợp lệ. Dùng ID khác và idempotency key mới.

```sql
BEGIN;

UPDATE db_lab.products
SET stock_qty = stock_qty - 2,
    version = version + 1
WHERE product_id = 101
  AND stock_qty >= 2
RETURNING product_id, stock_qty, version;

INSERT INTO db_lab.orders (
    order_id, customer_id, status, total_amount, idempotency_key
)
VALUES (
    9002, 1, 'CONFIRMED', 200000.00, 'checkout-success-9002'
);

INSERT INTO db_lab.order_items (
    order_item_id, order_id, product_id,
    product_name_snapshot, unit_price_snapshot,
    currency_code, quantity, line_total
)
VALUES (
    9102, 9002, 101,
    'Ban phim co', 100000.00,
    'VND', 2, 200000.00
);

INSERT INTO db_lab.inventory_movements (
    movement_id, order_id, product_id, quantity_delta, reason
)
VALUES (
    9202, 9002, 101, -2, 'ORDER_CONFIRMED'
);

COMMIT;
```

Trước COMMIT, hãy xác nhận UPDATE trả về đúng một hàng. Trong ứng dụng, nếu không có hàng nào được cập nhật, phải rollback và trả kết quả hết hàng hoặc xung đột; không được tiếp tục insert order.

Kiểm tra kết quả:

```sql
SELECT product_id, stock_qty, version
FROM db_lab.products
WHERE product_id = 101;

SELECT
    o.order_id,
    o.status,
    o.total_amount,
    o.idempotency_key,
    i.product_name_snapshot,
    i.unit_price_snapshot,
    i.quantity,
    i.line_total
FROM db_lab.orders AS o
JOIN db_lab.order_items AS i
    ON i.order_id = o.order_id
WHERE o.order_id = 9002;

SELECT *
FROM db_lab.inventory_movements
WHERE order_id = 9002;
```

Kết quả mong đợi: tồn kho còn 3, có một order, một order item và một inventory movement. Giá snapshot vẫn là 100.000 VND dù giá catalog có thể thay đổi về sau.

## 8. Kiểm tra invariant sau transaction

Một transaction thành công không có nghĩa mọi quy tắc liên bảng đều tự được kiểm tra. Hãy chạy các truy vấn đối soát sau.

### 8.1. Tổng tiền đơn so với tổng dòng

```sql
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(SUM(i.line_total), 0) AS calculated_total
FROM db_lab.orders AS o
LEFT JOIN db_lab.order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <> COALESCE(SUM(i.line_total), 0);
```

Kết quả rỗng nghĩa là không tìm thấy đơn lệch tổng theo công thức đơn giản của lab. Hệ thống thực tế cần tính thêm thuế, phí, chiết khấu và quy tắc làm tròn.

### 8.2. Đối chiếu tồn kho với sổ biến động

```sql
SELECT
    p.product_id,
    p.stock_qty,
    5 + COALESCE(SUM(m.quantity_delta), 0) AS expected_stock_from_lab
FROM db_lab.products AS p
LEFT JOIN db_lab.inventory_movements AS m
    ON m.product_id = p.product_id
WHERE p.product_id = 101
GROUP BY p.product_id, p.stock_qty;
```

Với dữ liệu lab, tồn kho ban đầu là 5 và biến động của đơn 9002 là -2, nên tồn kho kỳ vọng là 3. Trong hệ thống thật, cần có số dư đầu kỳ/ledger đầy đủ, điều chỉnh kho, nhập hàng, hủy đơn và các loại movement khác; không dùng hằng số 5 làm công thức production.

### 8.3. Kiểm tra dữ liệu vi phạm constraint

```sql
SELECT product_id, stock_qty
FROM db_lab.products
WHERE stock_qty < 0;

SELECT account_id, balance
FROM db_lab.accounts
WHERE balance < 0;
```

Cả hai truy vấn phải trả về 0 hàng. Constraint vẫn là lớp bảo vệ tại database; truy vấn profiling cung cấp bằng chứng vận hành và giúp kiểm tra dữ liệu cũ được nhập từ nguồn khác.

## 9. Thử nghiệm 3: lost update với hai session

Giờ ta chuyển sang tài khoản 201. Hai người dùng cùng đọc số dư 1.000. Session A muốn trừ 100; Session B muốn trừ 200. Nếu mỗi session tính số dư mới từ giá trị đã đọc rồi ghi đè, một cập nhật có thể bị mất.

Reset tài khoản về trạng thái thử nghiệm trước khi bắt đầu:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

### 9.1. Lịch thao tác hai phiên

Thực hiện theo đúng thứ tự dưới đây, không chạy tất cả trong một cửa sổ.

| Bước | Session A | Session B |
|---|---|---|
| 1 | BEGIN; | |
| 2 | SELECT balance ... → 1.000 | |
| 3 | | BEGIN; |
| 4 | | SELECT balance ... → 1.000 |
| 5 | UPDATE balance = 900 WHERE account_id = 201; | |
| 6 | COMMIT; | |
| 7 | | UPDATE balance = 800 WHERE account_id = 201; |
| 8 | | COMMIT; |

Ở bước 7, Session B dùng giá trị mới 800 đã tính từ lần đọc cũ 1.000. Nó ghi đè kết quả 900 của Session A.

### 9.2. Quan sát kết quả

```sql
SELECT account_id, balance
FROM db_lab.accounts
WHERE account_id = 201;
```

Kết quả là 800. Nếu cả hai giao dịch rút tiền thành công, số dư đúng phải là 1.000 - 100 - 200 = 700. Kết quả 800 cho thấy thao tác trừ 100 của A đã bị ghi đè.

Đây là lost update do ứng dụng thực hiện read-modify-write mà không bảo vệ phiên bản hoặc khóa phù hợp. Mỗi câu UPDATE riêng lẻ vẫn là atomic; lỗi nằm ở việc giá trị ghi của B được tính từ một lần đọc đã cũ.

## 10. Sửa lost update bằng atomic UPDATE

Thay vì đọc số dư, tính giá trị mới ở ứng dụng rồi ghi một con số tuyệt đối, hãy để database thực hiện phép cộng/trừ trực tiếp trên giá trị hiện tại.

Reset:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

Session A:

```sql
BEGIN;

UPDATE db_lab.accounts
SET balance = balance - 100.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 100.00
RETURNING balance, version;

COMMIT;
```

Session B thực hiện tương tự với 200:

```sql
BEGIN;

UPDATE db_lab.accounts
SET balance = balance - 200.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 200.00
RETURNING balance, version;

COMMIT;
```

Có thể chạy hai đoạn gần như đồng thời ở hai session. PostgreSQL khóa hàng đang được cập nhật; một UPDATE có thể chờ UPDATE còn lại. Ở mức Read Committed, sau khi chờ, điều kiện WHERE được đánh giá trên phiên bản hàng phù hợp để cập nhật. Hai phép trừ được áp dụng nối tiếp thay vì ghi đè bằng số dư cũ.

Kiểm tra:

```sql
SELECT balance, version
FROM db_lab.accounts
WHERE account_id = 201;
```

Nếu cả hai giao dịch đều đủ điều kiện, số dư mong đợi là 700. Nếu số dư không đủ cho một giao dịch, UPDATE của giao dịch đó trả về 0 hàng; ứng dụng phải nhận biết và trả lỗi nghiệp vụ, không coi 0 hàng là thành công.

## 11. Sửa lost update bằng khóa bi quan

Một cách khác là khóa hàng trước khi đọc và tính toán. Session giữ khóa tới COMMIT hoặc ROLLBACK.

Reset tài khoản về 1.000 trước khi thử:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

Session A:

```sql
BEGIN;

SELECT balance
FROM db_lab.accounts
WHERE account_id = 201
FOR UPDATE;
```

Giữ transaction A mở. Trong Session B, chạy:

```sql
BEGIN;

SELECT balance
FROM db_lab.accounts
WHERE account_id = 201
FOR UPDATE;
```

Session B sẽ chờ vì Session A đang giữ row lock. Quay lại Session A và cập nhật:

```sql
UPDATE db_lab.accounts
SET balance = balance - 100.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 100.00;

COMMIT;
```

Sau khi A commit, câu SELECT FOR UPDATE của B tiếp tục. Trong PostgreSQL Read Committed, B sẽ khóa và trả phiên bản hàng đã được cập nhật sau khi chờ; hãy đọc số dư vừa nhận được rồi quyết định có thể trừ tiếp 200 hay không.

Nếu B đủ điều kiện:

```sql
UPDATE db_lab.accounts
SET balance = balance - 200.00,
    version = version + 1
WHERE account_id = 201
  AND balance >= 200.00;

COMMIT;
```

Khóa bi quan phù hợp khi cần đọc rồi quyết định trên cùng một hàng trong khi ngăn session khác sửa hàng đó. Đổi lại, session khác phải chờ; transaction càng dài thì blocking càng lớn. Luôn giữ transaction ngắn và có timeout hợp lý.

## 12. Sửa lost update bằng khóa lạc quan/version

Nếu xung đột ít và không muốn giữ lock trong lúc ứng dụng suy nghĩ, có thể dùng cột version. Mỗi lần cập nhật phải xác nhận version vẫn đúng như lần đọc.

Reset:

```sql
UPDATE db_lab.accounts
SET balance = 1000.00, version = 1
WHERE account_id = 201;
```

Cả Session A và Session B đọc:

```sql
SELECT balance, version
FROM db_lab.accounts
WHERE account_id = 201;
```

Giả sử cả hai đều nhận balance 1.000 và version 1.

Session A cập nhật:

```sql
UPDATE db_lab.accounts
SET balance = 900.00,
    version = version + 1
WHERE account_id = 201
  AND version = 1
RETURNING balance, version;
```

A nhận một hàng với balance 900, version 2 và commit nếu đang ở trong transaction.

Session B cố cập nhật từ version cũ:

```sql
UPDATE db_lab.accounts
SET balance = 800.00,
    version = version + 1
WHERE account_id = 201
  AND version = 1
RETURNING balance, version;
```

B nhận 0 hàng vì version hiện tại không còn là 1. Đây là xung đột cần xử lý, không phải một cập nhật thành công. B phải đọc lại dữ liệu, tính lại theo nghiệp vụ rồi thử lại có giới hạn hoặc trả conflict cho người dùng.

Optimistic locking ngăn ghi đè âm thầm; nó không tự quyết định cách giải quyết xung đột nghiệp vụ.

## 13. So sánh ba cách cập nhật đồng thời

| Cách làm | Cách bảo vệ | Phù hợp khi | Chi phí/rủi ro |
|---|---|---|---|
| Atomic UPDATE | Tính toán ngay trên giá trị hiện tại trong DBMS | Phép cập nhật đơn giản như tăng/giảm số lượng | Cần điều kiện WHERE và kiểm tra row count |
| Pessimistic lock | Khóa hàng trước khi đọc/tính | Xung đột cao hoặc cần đọc rồi quyết định | Blocking, deadlock nếu khóa nhiều hàng sai thứ tự |
| Optimistic version | Chỉ cập nhật nếu version chưa đổi | Xung đột ít, muốn tránh giữ lock lâu | Có conflict/retry; ứng dụng phải xử lý 0 row |

Không có một phương pháp tối ưu cho mọi trường hợp. Hãy chọn dựa trên invariant, tần suất xung đột, thời gian transaction và khả năng retry.

## 14. Thử nghiệm thêm: hai phiên tranh nhau đặt sản phẩm cuối cùng

Reset tồn kho sản phẩm 102 về 1:

```sql
UPDATE db_lab.products
SET stock_qty = 1, version = version + 1
WHERE product_id = 102;
```

Hai session cùng chạy thao tác giữ một sản phẩm:

```sql
UPDATE db_lab.products
SET stock_qty = stock_qty - 1,
    version = version + 1
WHERE product_id = 102
  AND stock_qty >= 1
RETURNING stock_qty, version;
```

Mỗi session chỉ được tiếp tục tạo reservation/order nếu UPDATE trả về đúng một hàng. Một session thành công; session còn lại chờ rồi nhận 0 hàng vì tồn kho đã hết.

Đây là mẫu conditional update bảo vệ invariant “không bán vượt tồn” ngay tại database. Nếu chỉ SELECT stock trước rồi mới UPDATE không điều kiện, hai request có thể cùng thấy 1 và cùng xác nhận bán.

Sau khi thử, nếu chưa tạo order thực tế, hãy khôi phục dữ liệu lab:

```sql
UPDATE db_lab.products
SET stock_qty = 1, version = version + 1
WHERE product_id = 102;
```

Chỉ reset khi chắc chắn không còn transaction lab đang chạy.

## 15. Xử lý timeout và kết quả COMMIT chưa rõ

Có hai trường hợp cần phân biệt:

- **Lỗi xảy ra trước COMMIT và transaction còn kết nối:** ứng dụng có thể ROLLBACK; DBMS hủy thay đổi chưa commit khi transaction kết thúc.
- **Client mất kết nối ngay sau khi gửi COMMIT:** client không biết COMMIT đã được DBMS xử lý hay chưa. Không được mặc định rằng transaction đã rollback.

Trong schema lab, orders.idempotency_key là duy nhất. Nếu request checkout bị timeout sau khi gửi COMMIT, tra cứu bằng cùng key:

```sql
SELECT order_id, status, total_amount, created_at
FROM db_lab.orders
WHERE idempotency_key = 'checkout-success-9002';
```

Nếu tìm thấy đơn, trả lại kết quả đã ghi nhận. Nếu không tìm thấy, kiểm tra trạng thái xử lý và thử lại theo cùng operation key, cùng hợp đồng idempotency. Không tạo key mới cho cùng một ý định chỉ vì client không nhận được phản hồi.

Unique constraint là lớp bảo vệ cuối để ngăn hai đơn cùng dùng một key. Ứng dụng cần xử lý duplicate-key conflict bằng cách tra cứu kết quả đã có.

## 16. Kiểm tra transaction và session khi đang chờ

Trong một session, có thể xem transaction đang mở và query hiện tại bằng:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    now() - xact_start AS transaction_age,
    left(query, 120) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

Để xem blocker trực tiếp:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocker.pid AS blocker_pid,
    blocked.wait_event_type,
    blocked.wait_event,
    now() - blocked.query_start AS blocked_age
FROM pg_stat_activity AS blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
    ON true
JOIN pg_stat_activity AS blocker
    ON blocker.pid = p.blocker_pid;
```

Nếu Session B đang chờ row lock ở thử nghiệm khóa bi quan, các view này có thể giúp nhận diện session chờ và session chặn. Quyền xem query text/session khác phụ thuộc quyền monitoring. Không terminate session chỉ để làm bài chạy tiếp; quay lại session đang giữ transaction và COMMIT/ROLLBACK đúng trình tự.

## 17. Kiểm tra index và đường truy vấn

Sau khi có order 9002, xem kế hoạch truy vấn:

```sql
EXPLAIN
SELECT order_id, created_at, status
FROM db_lab.orders
WHERE customer_id = 1
ORDER BY created_at DESC;
```

Kiểm tra truy vấn dòng đơn:

```sql
EXPLAIN
SELECT order_item_id, product_name_snapshot, quantity, line_total
FROM db_lab.order_items
WHERE order_id = 9002;
```

EXPLAIN cho biết planner dự kiến truy cập dữ liệu thế nào. Với bảng lab rất nhỏ, PostgreSQL có thể chọn sequential scan dù index tồn tại; điều đó không tự chứng minh index vô dụng. Ở môi trường thật, dùng thống kê và workload thực tế, đồng thời cân nhắc chi phí index đối với INSERT/UPDATE.

Chỉ dùng EXPLAIN ANALYZE khi hiểu rằng câu lệnh sẽ thực thi thật. Với SELECT đọc trong lab thì phù hợp; không chạy EXPLAIN ANALYZE cho lệnh thay đổi dữ liệu nếu chưa chuẩn bị transaction rollback và hiểu side effect.

## 18. Mở rộng: transaction, event và kho dữ liệu

Trong ứng dụng thật, transaction checkout có thể ghi thêm một outbox event trong cùng transaction:

- Đơn được xác nhận.
- Dòng đơn và biến động tồn kho được ghi.
- Outbox event OrderConfirmed được thêm.
- Một relay đọc outbox và gửi message cho service khác.

Consumer có thể nhận event lặp hoặc đến muộn, vì vậy cần event ID, idempotency và version. Không gọi broker bên ngoài trong khi giữ transaction database lâu nếu có thể tránh.

Warehouse/read model có thể nhận event bất đồng bộ để phục vụ báo cáo. Dữ liệu báo cáo có thể trễ theo SLA; nó không thay thế bảng nguồn có thẩm quyền khi quyết định giữ tồn kho hoặc xác nhận giao dịch.

Nếu dùng NoSQL, tìm cơ chế tương đương như conditional write, compare-and-set, version check hoặc transaction hỗ trợ bởi hệ thống đó. Không giả định mọi NoSQL có cùng semantics với PostgreSQL; phải đọc guarantee và kiểm thử trên engine cụ thể.

## 19. Bài tập tổng hợp và câu hỏi kiểm tra

### Bài 1 — Dự đoán rollback

Trong transaction, ứng dụng đã trừ kho, tạo order header, rồi lỗi foreign key ở order item. Điều gì phải còn lại sau ROLLBACK?

**Đáp án mong đợi:** không còn thay đổi nào của transaction; tồn kho trở về giá trị ban đầu, order header không tồn tại, order item không tồn tại và inventory movement không tồn tại.

### Bài 2 — Lỗi không đủ tồn kho

UPDATE có điều kiện stock_qty >= quantity trả về 0 hàng. Ứng dụng nên làm gì?

**Đáp án mong đợi:** không tạo order đã xác nhận; rollback các thay đổi đã làm trong transaction và trả kết quả hết hàng/xung đột phù hợp.

### Bài 3 — Lost update

Hai session cùng đọc 1.000. A ghi 900; B ghi 800 dựa trên lần đọc cũ. Vì sao kết quả 800 sai nếu cả hai lệnh là rút tiền?

**Đáp án mong đợi:** cập nhật của A bị ghi đè. Kết quả đúng nếu cả hai rút thành công phải là 700.

### Bài 4 — Chọn concurrency control

Một hàng tồn kho được cập nhật thường xuyên bằng phép trừ đơn giản. Phương pháp nào phù hợp?

**Đáp án mong đợi:** atomic conditional UPDATE thường là lựa chọn gọn; kiểm tra row count và constraint không âm.

### Bài 5 — Xung đột hiếm

Một hồ sơ ít khi được sửa nhưng nhiều người cùng mở để chỉnh sửa. Phương pháp nào có thể phù hợp?

**Đáp án mong đợi:** optimistic locking với version; khi UPDATE trả 0 hàng, đọc lại và yêu cầu xử lý conflict.

### Bài 6 — Giao dịch nhiều bước

Một workflow cập nhật 3 bảng trong cùng database. Một bước lỗi giữa chừng. Vì sao nên dùng transaction?

**Đáp án mong đợi:** bảo đảm atomicity cho các thay đổi cùng ranh giới; không để trạng thái dở dang được commit.

### Bài 7 — External API

Một transaction cập nhật order rồi gọi cổng thanh toán mất 10 giây. Rủi ro là gì?

**Đáp án mong đợi:** giữ connection/lock lâu, tăng blocking và timeout; tách thành workflow trạng thái, idempotency, outbox/Saga khi cần.

### Bài 8 — Ambiguous commit

Client timeout ngay sau khi gửi COMMIT. Có nên gửi lại với idempotency key mới?

**Đáp án mong đợi:** không. Tra cứu cùng key để biết kết quả; giữ operation ID cho lần retry cùng ý định.

### Bài 9 — Snapshot

Catalog đổi tên sản phẩm sau khi bán. Vì sao order item vẫn lưu product_name_snapshot?

**Đáp án mong đợi:** để tái hiện nội dung giao dịch đã xảy ra, không phải sao chép current state để đồng bộ.

### Bài 10 — Index

Vì sao không nên tạo index trên mọi cột?

**Đáp án mong đợi:** index tốn storage và làm INSERT/UPDATE/DELETE đắt hơn; chọn theo truy vấn, join, sort và workload.

## 20. Checklist hoàn thành lab

- [ ] Schema được tạo trong database thử nghiệm.
- [ ] Primary key, foreign key, unique và check constraint hoạt động.
- [ ] Index được tạo cho các đường truy vấn đã xác định.
- [ ] Dữ liệu mẫu được nạp và kiểm tra.
- [ ] Lỗi foreign key giữa transaction được tái hiện.
- [ ] ROLLBACK khôi phục tồn kho và xóa các thay đổi dở dang.
- [ ] Checkout hợp lệ commit đủ order, item và inventory movement.
- [ ] Truy vấn đối soát tổng đơn và tồn kho chạy đúng.
- [ ] Lost update được tái hiện bằng hai session.
- [ ] Atomic UPDATE cho kết quả đúng khi hai session cùng trừ.
- [ ] Pessimistic lock cho thấy session thứ hai phải chờ.
- [ ] Optimistic version check phát hiện cập nhật xung đột.
- [ ] Timeout sau COMMIT được xử lý bằng idempotency key.
- [ ] EXPLAIN được dùng để quan sát kế hoạch truy vấn.
- [ ] Không có thao tác nào chạy trên dữ liệu production.

## 21. Dọn dẹp môi trường lab

Chỉ dọn dẹp nếu schema db_lab được tạo riêng cho bài thực hành, không chứa dữ liệu khác và không còn session/transaction lab đang sử dụng. Có thể giữ lại schema để xem lại kết quả; nếu muốn xóa, xác minh đúng môi trường và đối tượng trước khi thực hiện.

Lệnh xóa schema có thể xóa toàn bộ bảng và dữ liệu bên trong, vì vậy không đưa lệnh đó vào chuỗi chạy mặc định. Trong lớp học hoặc môi trường dùng chung, nhờ người quản trị xác nhận quy trình cleanup.

## Tổng kết

Bài thực hành đã mô phỏng hai nhóm lỗi thường gặp trong hệ thống dữ liệu. Lỗi giữa transaction cho thấy vì sao các thay đổi thuộc cùng nghiệp vụ cần atomic và được bảo vệ bằng constraint. Lost update cho thấy hai câu lệnh UPDATE riêng lẻ có thể hợp lệ nhưng toàn bộ thao tác read-modify-write vẫn sai khi nhiều session cùng cập nhật.

Atomic conditional UPDATE, khóa bi quan và khóa lạc quan/version là ba cách kiểm soát concurrency với chi phí khác nhau. Transaction không giải quyết side effect bên ngoài database; idempotency key giúp xử lý retry và kết quả COMMIT chưa rõ. Snapshot giữ ngữ nghĩa giao dịch, inventory movement hỗ trợ đối soát, còn index hỗ trợ truy vấn nhưng phải được chọn theo workload.

**Một thiết kế dữ liệu đáng tin cậy cần kiểm tra invariant ở nơi ghi, giữ các thay đổi liên quan trong transaction, xử lý xung đột đồng thời có chủ đích và xác minh kết quả bằng truy vấn sau mỗi tình huống lỗi.**

