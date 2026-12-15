# Điểm lưu (savepoint) và hoàn tác một phần

Một đơn hàng gồm những bước bắt buộc: tạo đơn, trừ tồn kho và ghi các dòng hàng. Sau đó hệ thống thử thêm **một món quà tùy chọn**. Nếu món quà hết hàng hoặc bước ghi quà gặp lỗi, doanh nghiệp vẫn muốn giữ đơn hàng chính nếu mọi bước bắt buộc đã thành công. Làm sao hủy riêng phần quà mà không hủy toàn bộ đơn?

Trong một giao dịch SQL, **điểm lưu (savepoint)** cho phép đánh dấu một vị trí trung gian. Khi cần, ta có thể **hoàn tác các thay đổi sau điểm lưu**, giữ lại những thay đổi trước đó và tiếp tục làm việc trong giao dịch hiện tại. Ba lệnh cốt lõi là:

- `SAVEPOINT`: tạo điểm lưu.
- `ROLLBACK TO SAVEPOINT`: quay lại điểm lưu, hoàn tác phần phát sinh sau điểm đó.
- `RELEASE SAVEPOINT`: bỏ điểm lưu khi không còn cần nó.

Bài thuộc chương **Giao dịch** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung kết nối giao dịch với SQL, ràng buộc toàn vẹn, cập nhật nhiều bảng, truy cập đồng thời và vận hành cơ sở dữ liệu. Mục tiêu là biết **khi nào nên hoàn tác một phần, điều gì vẫn còn trong giao dịch, và vì sao savepoint không phải một giao dịch độc lập hay một lần commit nhỏ**.

## 1. Ôn lại giao dịch trước khi dùng savepoint

**Giao dịch (transaction)** là một đơn vị công việc gồm một hoặc nhiều câu lệnh dữ liệu, được DBMS quản lý theo các quy tắc nhất quán và tính nguyên tử. Hai lệnh kết thúc thường gặp:

```sql
COMMIT;
ROLLBACK;
```

- `COMMIT` xác nhận các thay đổi của giao dịch hiện tại theo cơ chế DBMS.
- `ROLLBACK` hủy các thay đổi chưa commit của giao dịch hiện tại.

### 1.1. Ví dụ: chuyển tiền phải thành công cả hai phía

Giả sử có bảng tài khoản tối giản và tài khoản A chuyển 500.000 đồng sang tài khoản B:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 1000000), (2, 200000);
```

Cần trừ A và cộng B như một đơn vị công việc:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 1
  AND balance >= 500000;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 2;

COMMIT;
```

Đây chỉ là **khung minh họa**, chưa phải quy trình chuyển tiền hoàn chỉnh: ứng dụng còn phải kiểm tra số hàng cập nhật ở cả hai lệnh, xác nhận tài khoản nhận tồn tại, xử lý đồng thời và rollback toàn bộ nếu một bước bắt buộc thất bại. Nếu đã trừ tiền A nhưng không cộng được B, không được commit trạng thái dở dang.

### 1.2. ACID là nền tảng, savepoint là công cụ bên trong giao dịch

| Thuộc tính | Ý nghĩa ngắn gọn | Liên hệ với savepoint |
| --- | --- | --- |
| **Atomicity** — nguyên tử | Giao dịch được xác nhận hoặc hủy theo đơn vị giao dịch. | Savepoint cho phép bỏ một đoạn công việc rồi tiếp tục giao dịch; cuối cùng vẫn commit/rollback giao dịch ngoài. |
| **Consistency** — nhất quán | Giao dịch hợp lệ phải đưa dữ liệu từ trạng thái hợp lệ sang trạng thái hợp lệ theo các ràng buộc được áp dụng. | Savepoint không miễn trừ PK, FK, CHECK hay quy tắc nghiệp vụ. |
| **Isolation** — cô lập | Các giao dịch đồng thời được quan sát/điều phối theo mức cô lập của DBMS. | Savepoint không tự tạo mức cô lập mới và không thay thế khóa hay kiểm soát đồng thời. |
| **Durability** — bền vững | Thay đổi đã commit được bảo vệ theo cam kết bền vững của hệ thống. | Tạo hoặc release savepoint không làm thay đổi nào trở nên bền vững như commit. |

**Điểm cần nhớ:** savepoint là một dấu mốc *bên trong* giao dịch. Nó không phá vỡ nguyên tắc rằng kết quả cuối cùng vẫn thuộc một giao dịch có thể commit hoặc rollback toàn bộ.

## 2. SAVEPOINT, ROLLBACK TO và RELEASE hoạt động ra sao?

Mẫu cú pháp phổ biến trong PostgreSQL:

```sql
BEGIN;

-- Các thao tác bắt buộc trước điểm lưu
SAVEPOINT optional_step;

-- Các thao tác tùy chọn sau điểm lưu
ROLLBACK TO SAVEPOINT optional_step;

-- Hoặc nếu giữ phần tùy chọn:
RELEASE SAVEPOINT optional_step;

COMMIT;
```

Ba lệnh có ý nghĩa khác nhau:

| Lệnh | Tác động | Điều không có nghĩa |
| --- | --- | --- |
| `SAVEPOINT name` | Đánh dấu vị trí hiện tại trong giao dịch. | Không commit các thay đổi trước đó. |
| `ROLLBACK TO SAVEPOINT name` | Hoàn tác các thay đổi phát sinh sau điểm lưu, giữ giao dịch còn mở. | Không rollback toàn bộ giao dịch và không commit phần trước điểm lưu. |
| `RELEASE SAVEPOINT name` | Xóa điểm lưu và các điểm lưu nằm sau nó theo quy tắc của DBMS; thay đổi vẫn thuộc giao dịch ngoài. | Không commit và không hoàn tác các thay đổi. |

### 2.1. Sơ đồ thời gian

```mermaid
flowchart TD
    A["BEGIN"] --> B["Thay đổi bắt buộc A"]
    B --> C["SAVEPOINT s1"]
    C --> D["Thay đổi tùy chọn B"]
    D --> E{"B có được giữ?"}
    E -->|Có| F["RELEASE s1 hoặc tiếp tục"]
    E -->|Không| G["ROLLBACK TO s1"]
    F --> H["Các bước còn lại"]
    G --> H
    H --> I{"Kết quả toàn giao dịch"}
    I -->|Hợp lệ| J["COMMIT"]
    I -->|Không thể tiếp tục| K["ROLLBACK toàn bộ"]
```

Nếu chọn nhánh `ROLLBACK TO s1`, phần A trước điểm lưu vẫn còn trong giao dịch; phần B sau điểm lưu bị hủy. Sau đó ứng dụng vẫn phải quyết định tiếp tục và `COMMIT` hay hủy toàn bộ bằng `ROLLBACK`.

### 2.2. Savepoint không phải nested transaction độc lập

Một giao dịch có thể có nhiều savepoint, nhưng chúng **không phải các giao dịch con có thể commit độc lập**:

- Không thể commit riêng phần trước hoặc sau savepoint.
- `RELEASE SAVEPOINT` không biến phần thay đổi thành dữ liệu đã commit.
- Nếu giao dịch ngoài bị `ROLLBACK`, mọi thay đổi chưa commit, kể cả phần trước và sau savepoint còn được giữ, đều bị hủy.
- Savepoint không tồn tại bền vững sau khi giao dịch kết thúc.

Ví dụ:

```sql
BEGIN;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
SAVEPOINT s1;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 8 AND stock_qty >= 1;
RELEASE SAVEPOINT s1;
ROLLBACK;
```

Kết quả cuối của giao dịch là **cả hai cập nhật đều bị hủy**. `RELEASE` chỉ bỏ mốc s1, không bảo vệ cập nhật tồn kho khỏi lệnh `ROLLBACK` cuối cùng.

## 3. Ví dụ xuyên suốt: đặt hàng có món quà tùy chọn

Ta xây dựng ví dụ đơn giản để thấy savepoint có ích khi một quy trình gồm:

1. Tạo đơn hàng.
2. Trừ tồn kho của sản phẩm khách mua.
3. Ghi dòng hàng bắt buộc.
4. Thử dành thêm một sản phẩm quà tặng.
5. Nếu bước quà thất bại, chỉ bỏ phần quà và vẫn có thể xác nhận đơn chính.

**Giả định nghiệp vụ quan trọng:** món quà chỉ là ưu đãi tùy chọn. Đơn hàng chính vẫn hợp lệ nếu không có quà. Nếu quà là điều kiện bắt buộc của đơn, phải rollback toàn bộ thay vì giữ đơn thiếu quà.

### 3.1. Lược đồ thực hành

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL
        CHECK (order_status IN ('draft', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Các ràng buộc:

- `inventory.stock_qty` không được âm.
- Mỗi đơn có khóa chính `order_id`.
- `order_items` có khóa chính ghép `(order_id, line_no)`.
- Mỗi dòng phải tham chiếu đơn và sản phẩm có thật.
- Số lượng phải dương, đơn giá không âm.

### 3.2. Dữ liệu khởi đầu

```sql
INSERT INTO inventory (product_id, product_name, stock_qty)
VALUES
    (7, 'Bàn phím', 10),
    (8, 'Chuột', 5),
    (99, 'Túi quà', 0);
```

| product_id | product_name | stock_qty |
| ---: | --- | ---: |
| 7 | Bàn phím | 10 |
| 8 | Chuột | 5 |
| 99 | Túi quà | 0 |

Ta sẽ tạo đơn `order_id = 5001` mua hai bàn phím. Sản phẩm 99 là quà tặng tùy chọn nhưng hiện đang hết hàng.

## 4. Tạo savepoint sau phần bắt buộc

Trước hết, tạo đơn, giữ hàng chính và ghi dòng hàng chính. Chỉ khi các bước bắt buộc thành công mới tạo savepoint cho phần tùy chọn:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, order_status)
VALUES (5001, 42, 'draft');

UPDATE inventory
SET stock_qty = stock_qty - 2
WHERE product_id = 7
  AND stock_qty >= 2;

-- Ứng dụng phải xác nhận UPDATE vừa tác động đúng 1 hàng.

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES (5001, 1, 7, 2, 450000.00);

SAVEPOINT optional_gift;
```

Đến đây:

- Đơn 5001 đã được tạo nhưng vẫn ở trạng thái `draft`.
- Tồn kho bàn phím giảm từ 10 xuống 8.
- Dòng hàng chính đã được ghi.
- Savepoint `optional_gift` đánh dấu vị trí bắt đầu phần quà.

**Nếu không thể dành đủ hai bàn phím hoặc lệnh cập nhật tồn kho tác động 0 hàng**, đây là lỗi ở bước bắt buộc. Ứng dụng phải `ROLLBACK` toàn bộ giao dịch; không được tiếp tục tạo đơn như thể hàng đã được giữ.

### 4.1. Kiểm tra kết quả sau phần bắt buộc

Trong PostgreSQL, có thể kiểm tra các hàng trong chính giao dịch hiện tại:

```sql
SELECT order_id, customer_id, order_status
FROM orders
WHERE order_id = 5001;

SELECT product_id, stock_qty
FROM inventory
WHERE product_id = 7;

SELECT order_id, line_no, product_id, quantity
FROM order_items
WHERE order_id = 5001;
```

Các thay đổi chưa commit vẫn nhìn thấy trong giao dịch hiện tại theo quy tắc DBMS. Giao dịch khác không nhất thiết nhìn thấy chúng trước khi commit.

## 5. Hoàn tác riêng phần tùy chọn

Giờ thử dành một túi quà. Tồn kho `product_id = 99` hiện bằng 0:

```sql
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 99
  AND stock_qty >= 1;
```

Trên dữ liệu mẫu, câu lệnh tác động **0 hàng** vì không đủ tồn kho. Đây không nhất thiết là lỗi SQL; nó là kết quả kiểm tra điều kiện.

Nếu phần quà gồm nhiều thao tác tùy chọn, một thao tác trước đó có thể đã thay đổi dữ liệu. Ta dùng:

```sql
ROLLBACK TO SAVEPOINT optional_gift;
```

Lệnh này đưa giao dịch trở lại điểm lưu, hủy mọi thay đổi sau điểm đó. Phần tạo đơn, trừ tồn kho bàn phím và ghi dòng hàng chính **vẫn còn trong giao dịch**.

Sau khi quyết định không tặng quà, bỏ điểm lưu:

```sql
RELEASE SAVEPOINT optional_gift;
```

Rồi xác nhận đơn chính:

```sql
UPDATE orders
SET order_status = 'confirmed'
WHERE order_id = 5001
  AND order_status = 'draft';

COMMIT;
```

### 5.1. Trạng thái cuối kỳ vọng

Sau khi giao dịch commit thành công:

| Đối tượng | Kết quả |
| --- | --- |
| `orders` | Có đơn 5001, trạng thái `confirmed`. |
| `inventory` sản phẩm 7 | Còn 8 bàn phím. |
| `inventory` sản phẩm 99 | Vẫn 0 túi quà. |
| `order_items` | Có dòng hàng chính sản phẩm 7, số lượng 2. |
| Dòng quà | Không có. |

**Điểm cốt lõi:** thao tác hoàn tác phần quà không làm mất đơn chính. Tuy nhiên, toàn bộ các thay đổi được giữ vẫn chỉ trở thành bền vững sau `COMMIT` cuối cùng.

## 6. Savepoint hữu ích khi một câu lệnh phát sinh lỗi

Một lý do quan trọng để đặt savepoint trước một thao tác rủi ro là **khôi phục trạng thái giao dịch sau lỗi**.

### 6.1. PostgreSQL: lỗi có thể làm transaction rơi vào trạng thái aborted

Trong PostgreSQL, nếu một câu lệnh trong giao dịch phát sinh lỗi, giao dịch thường chuyển sang trạng thái lỗi (*aborted*). Những câu SQL tiếp theo không thể tiếp tục bình thường cho đến khi giao dịch được rollback toàn bộ hoặc rollback về một savepoint được tạo **trước câu lệnh lỗi**.

Ví dụ:

```sql
BEGIN;

INSERT INTO orders (order_id, customer_id, order_status)
VALUES (5002, 42, 'draft');

UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7
  AND stock_qty >= 1;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES (5002, 1, 7, 1, 450000.00);

SAVEPOINT before_optional_insert;

-- Giả sử câu lệnh sau vi phạm một ràng buộc và báo lỗi.
INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES (5002, 2, 999999, 1, 0);

-- Sau lỗi PostgreSQL, cần phục hồi về savepoint:
ROLLBACK TO SAVEPOINT before_optional_insert;

-- Giao dịch có thể tiếp tục nếu các điều kiện khác vẫn hợp lệ.
RELEASE SAVEPOINT before_optional_insert;
UPDATE orders
SET order_status = 'confirmed'
WHERE order_id = 5002 AND order_status = 'draft';
COMMIT;
```

Trong ví dụ, đơn 5002 và dòng hàng chính đã được tạo trước savepoint. `product_id = 999999` không tồn tại trong `inventory` nên `FOREIGN KEY` làm `INSERT` dòng tùy chọn thất bại. Sau lỗi, PostgreSQL không cho chạy `COMMIT` như thể mọi thứ đều ổn; phải rollback về mốc đã tạo trước lỗi hoặc rollback toàn bộ. Nếu rollback về mốc thành công, phần đơn chính còn lại có thể được xác nhận và commit theo giả định nghiệp vụ.

**Cảnh báo:** đoạn SQL này là minh họa cách phục hồi sau lỗi trong PostgreSQL. Trong ứng dụng thực, mã xử lý lỗi phải bắt ngoại lệ và gửi `ROLLBACK TO SAVEPOINT` trên **cùng kết nối/giao dịch**. Không nên để một script tiếp tục chạy mù quáng sau lỗi.

### 6.2. Vì sao phải tạo savepoint trước thao tác có rủi ro?

Nếu lệnh `INSERT` ở trên lỗi mà trước đó chưa tạo `before_optional_insert`, ta không có điểm quay về bên trong giao dịch. Với PostgreSQL, khi transaction đã aborted, không thể tạo một savepoint mới bằng câu lệnh tiếp theo; cần `ROLLBACK` toàn bộ.

Quy tắc thực hành:

1. Xác định đoạn công việc có thể thất bại nhưng không nhất thiết hủy toàn giao dịch.
2. Tạo savepoint **ngay trước** đoạn đó.
3. Thực hiện các thao tác trong đoạn.
4. Nếu thành công, `RELEASE SAVEPOINT` khi không còn cần mốc.
5. Nếu thất bại, bắt lỗi và `ROLLBACK TO SAVEPOINT`.
6. Tiếp tục chỉ khi trạng thái còn lại vẫn thỏa nghiệp vụ.

### 6.3. Không phải mọi lỗi ở mọi DBMS đều có hành vi giống nhau

PostgreSQL thường đánh dấu giao dịch lỗi sau một lỗi SQL; MySQL/InnoDB có một số lỗi chỉ rollback câu lệnh, một số lỗi có thể rollback giao dịch; SQL Server và Oracle có cơ chế xử lý lỗi khác. **Không sao chép logic xử lý lỗi từ một DBMS sang DBMS khác mà chưa kiểm tra trạng thái giao dịch sau lỗi.**

## 7. Nhiều savepoint: các mốc lồng nhau

Một giao dịch có thể đánh dấu nhiều giai đoạn:

```sql
BEGIN;

-- Giai đoạn A: tạo đơn và dòng chính
SAVEPOINT after_order;

-- Giai đoạn B: thêm quà
SAVEPOINT after_gift;

-- Giai đoạn C: thử áp dụng dịch vụ gói quà
SAVEPOINT before_wrapping;

-- Nếu phần gói quà thất bại:
ROLLBACK TO SAVEPOINT after_gift;

-- Tiếp tục từ trạng thái sau khi thêm quà.
COMMIT;
```

Khi rollback về `after_gift`:

- Các thay đổi sau `after_gift` bị hoàn tác.
- `before_wrapping` được tạo sau đó nên không còn hiệu lực.
- `after_gift` vẫn là mốc có thể dùng lại theo hành vi PostgreSQL.
- `after_order` nằm trước mốc đích nên vẫn còn.

### 7.1. Minh họa thứ tự

```mermaid
flowchart TD
    A["BEGIN"] --> B["Thay đổi A"]
    B --> C["SAVEPOINT after_order"]
    C --> D["Thay đổi B"]
    D --> E["SAVEPOINT after_gift"]
    E --> F["Thay đổi C"]
    F --> G["SAVEPOINT before_wrapping"]
    G --> H["Thay đổi D"]
    H --> I["ROLLBACK TO after_gift"]
    I --> J["B còn; C và D bị hủy"]
    J --> K["after_order và after_gift còn hiệu lực"]
```

### 7.2. Rollback về mốc nào phụ thuộc phạm vi muốn giữ

| Điểm quay về | Phần được giữ | Phần bị hủy |
| --- | --- | --- |
| `after_order` | Thay đổi A | B, C, D |
| `after_gift` | A, B | C, D |
| `before_wrapping` | A, B, C | D |
| `ROLLBACK` toàn bộ | Không giữ thay đổi chưa commit | A, B, C, D |

Đừng chọn savepoint chỉ dựa trên tên nghe có vẻ đúng. Hãy xác định **chính xác các thay đổi nào phải còn lại** và mốc được đặt ở đâu.

## 8. RELEASE SAVEPOINT không phải COMMIT

Đây là một nhầm lẫn phổ biến.

```sql
BEGIN;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7;

SAVEPOINT s1;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 8;

RELEASE SAVEPOINT s1;

ROLLBACK;
```

Kết quả cuối: cả hai thay đổi tồn kho chưa commit đều bị hủy. `RELEASE` chỉ xóa mốc `s1`; nó không commit thay đổi sản phẩm 8.

### 8.1. So sánh ba lệnh

| Lệnh | Xóa thay đổi sau mốc? | Xóa mốc? | Kết thúc transaction? |
| --- | --- | --- | --- |
| `ROLLBACK TO SAVEPOINT s1` | Có, từ sau s1 | Trong PostgreSQL, mốc s1 vẫn còn; các mốc sau nó bị bỏ. | Không |
| `RELEASE SAVEPOINT s1` | Không | Có; trong PostgreSQL, các mốc sau s1 cũng bị bỏ. | Không |
| `COMMIT` | Không; các thay đổi còn lại được commit | Tất cả savepoint hết phạm vi | Có |
| `ROLLBACK` | Hủy mọi thay đổi chưa commit | Tất cả savepoint hết phạm vi | Có |

Một savepoint được release **không thể dùng lại** bằng tên ấy trong giao dịch hiện tại, trừ khi tạo một savepoint mới cùng tên. Chi tiết tên trùng và cách xử lý mốc theo tầng có thể khác theo DBMS; nên đặt tên riêng, rõ nghĩa và không tái sử dụng không cần thiết.

## 9. Savepoint và khóa, truy cập đồng thời

Savepoint không tách giao dịch thành một vùng cô lập độc lập. Nó không ngăn một giao dịch khác đọc/ghi theo mức cô lập đang áp dụng, và không tự giải quyết lost update, deadlock hay vi phạm quy tắc nghiệp vụ.

### 9.1. Không phải cách khóa dữ liệu

Ví dụ:

```sql
BEGIN;
SAVEPOINT before_stock_change;
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
ROLLBACK TO SAVEPOINT before_stock_change;
COMMIT;
```

Savepoint giúp hủy cập nhật tồn kho chưa commit sau mốc. Nó không phải lệnh khóa sản phẩm; cơ chế khóa hàng/đọc dữ liệu vẫn do câu SQL, mức cô lập và DBMS quyết định.

### 9.2. Rollback một phần không xóa tác động bên ngoài database

Giả sử sau savepoint, ứng dụng:

1. Ghi một thay đổi trong DB.
2. Gửi email xác nhận.
3. Gọi API của nhà vận chuyển.
4. Sau đó `ROLLBACK TO SAVEPOINT`.

Rollback chỉ có thể hoàn tác **các thay đổi thuộc giao dịch database**. Nó không thu hồi được email đã gửi hoặc yêu cầu API bên ngoài đã thực hiện.

Để phối hợp với hệ thống bên ngoài, thường cần thiết kế như **transactional outbox**, ghi sự kiện cần gửi trong cùng giao dịch DB rồi một tiến trình riêng gửi sau commit, kèm idempotency/retry. Savepoint không thay thế thiết kế nhất quán phân tán.

### 9.3. Sequence và ID có thể có khoảng trống

Trong PostgreSQL, giá trị lấy từ sequence qua `nextval` không được hoàn tác theo cách thông thường khi transaction rollback. Vì vậy, một giao dịch dùng ID tự sinh rồi rollback về savepoint có thể để lại **khoảng trống trong dãy ID**.

Không dùng ID tăng dần làm bằng chứng số lượng hàng đã commit hoặc làm số thứ tự liên tục không có khoảng trống. Với MySQL/InnoDB và các hệ khác, giá trị auto-increment cũng không nên được giả định sẽ được tái sử dụng sau rollback.

## 10. Savepoint có thể dùng để xử lý nhiều lỗi dữ liệu theo từng hàng

Một tình huống nhập dữ liệu theo lô: phần lớn hàng hợp lệ, nhưng một số hàng lỗi. Ta có thể đặt savepoint trước từng hàng để bỏ riêng hàng lỗi, tiếp tục xử lý hàng sau, **nếu nghiệp vụ cho phép chấp nhận một phần lô**.

Ví dụ nhập sản phẩm dùng một bảng độc lập có SKU duy nhất:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(100) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL CHECK (current_price >= 0)
);
```

Sau khi bảng đã tồn tại, có thể dùng mẫu PostgreSQL sau:

```sql
BEGIN;

SAVEPOINT row_1;
INSERT INTO products (product_id, sku, product_name, current_price)
VALUES (201, 'P201', 'Sản phẩm 201', 100000);
RELEASE SAVEPOINT row_1;

SAVEPOINT row_2;
-- Giả sử SKU bị trùng và INSERT phát sinh lỗi.
INSERT INTO products (product_id, sku, product_name, current_price)
VALUES (202, 'P201', 'Sản phẩm khác', 90000);
-- Ứng dụng bắt lỗi:
ROLLBACK TO SAVEPOINT row_2;
RELEASE SAVEPOINT row_2;

SAVEPOINT row_3;
INSERT INTO products (product_id, sku, product_name, current_price)
VALUES (203, 'P203', 'Sản phẩm 203', 120000);
RELEASE SAVEPOINT row_3;

COMMIT;
```

Trong PostgreSQL, nếu `row_2` lỗi do `UNIQUE(sku)`, giao dịch chuyển sang trạng thái lỗi; `ROLLBACK TO SAVEPOINT row_2` cho phép bỏ riêng hàng lỗi và tiếp tục. Kết quả mong đợi là sản phẩm 201 và 203 được commit, còn 202 không được thêm.

**Đây là mẫu xử lý từng hàng, không phải lựa chọn luôn tốt nhất.** Hàng nghìn savepoint có thể làm quy trình phức tạp và tăng chi phí; nếu nhập khối lượng lớn, cân nhắc staging table, kiểm tra dữ liệu trước, bulk load, bảng lỗi và quy trình đối soát.

### 10.1. Khi nào không nên bỏ qua hàng lỗi?

Nếu lô nhập đại diện cho một **hồ sơ bắt buộc phải đầy đủ**, bỏ qua một hàng có thể làm dữ liệu sai nhưng vẫn commit. Khi đó lỗi ở bất kỳ hàng nào có thể phải rollback toàn bộ lô. Savepoint chỉ cung cấp khả năng kỹ thuật; **nghiệp vụ quyết định có được chấp nhận kết quả một phần hay không**.

## 11. Savepoint trong các hệ quản trị khác nhau

Ý tưởng savepoint phổ biến, nhưng tên lệnh, cách quản lý mốc và hành vi khi lỗi không giống hoàn toàn.

| DBMS | Tạo mốc | Hoàn tác đến mốc | Bỏ mốc |
| --- | --- | --- | --- |
| PostgreSQL | `SAVEPOINT s1` | `ROLLBACK TO SAVEPOINT s1` | `RELEASE SAVEPOINT s1` |
| MySQL/InnoDB | `SAVEPOINT s1` | `ROLLBACK TO SAVEPOINT s1` | `RELEASE SAVEPOINT s1` |
| SQL Server | `SAVE TRANSACTION s1` | `ROLLBACK TRANSACTION s1` | Không có lệnh RELEASE SAVEPOINT tương đương trực tiếp. |
| Oracle | `SAVEPOINT s1` | `ROLLBACK TO s1` | Không có lệnh RELEASE SAVEPOINT theo cú pháp PostgreSQL. |
| SQLite | `SAVEPOINT s1` | `ROLLBACK TO s1` | `RELEASE s1` |

### 11.1. PostgreSQL

Ví dụ đầy đủ:

```sql
BEGIN;
SAVEPOINT before_optional;
-- Các thay đổi tùy chọn
ROLLBACK TO SAVEPOINT before_optional;
RELEASE SAVEPOINT before_optional;
COMMIT;
```

Một lỗi câu lệnh thường làm transaction ở trạng thái aborted; savepoint tạo trước lỗi là cách phục hồi cục bộ. `ROLLBACK TO` không kết thúc transaction và giữ mốc đích theo hành vi PostgreSQL.

### 11.2. MySQL với InnoDB

Ví dụ:

```sql
START TRANSACTION;
SAVEPOINT before_optional;
-- Các thay đổi tùy chọn
ROLLBACK TO SAVEPOINT before_optional;
RELEASE SAVEPOINT before_optional;
COMMIT;
```

Chỉ những thay đổi trên **storage engine có hỗ trợ transaction** mới được rollback theo cơ chế này. Trong MySQL, InnoDB là engine giao dịch thông dụng; không giả định bảng dùng engine không giao dịch sẽ được hoàn tác.

Một số câu lệnh DDL hoặc lệnh quản trị có thể gây **implicit commit**, nên không đặt chúng tùy tiện giữa một luồng savepoint nếu kỳ vọng rollback DML. Cần kiểm tra tài liệu phiên bản MySQL đang dùng.

### 11.3. SQL Server

SQL Server dùng tên cú pháp khác:

```sql
BEGIN TRANSACTION;

SAVE TRANSACTION before_optional;

-- Các thay đổi tùy chọn

ROLLBACK TRANSACTION before_optional;

COMMIT TRANSACTION;
```

`ROLLBACK TRANSACTION before_optional` rollback tới savepoint trong transaction; nó không giống `ROLLBACK TRANSACTION` không tên, vốn hủy toàn bộ transaction. SQL Server không có `RELEASE SAVEPOINT` tương đương trực tiếp như PostgreSQL.

### 11.4. Oracle

Oracle dùng:

```sql
SAVEPOINT before_optional;
-- Các thay đổi tùy chọn
ROLLBACK TO before_optional;
```

Transaction được quản lý theo phiên; có thể commit hoặc rollback toàn bộ sau đó. Không dùng cú pháp `RELEASE SAVEPOINT` của PostgreSQL trong Oracle.

### 11.5. SQLite

SQLite hỗ trợ savepoint và có thể dùng để tạo cấu trúc giao dịch lồng theo mốc:

```sql
SAVEPOINT before_optional;
-- Các thay đổi
ROLLBACK TO before_optional;
RELEASE before_optional;
```

Trong SQLite, `RELEASE` xóa mốc và có thể kết thúc transaction ngoài cùng nếu đó là savepoint ngoài cùng được mở trong trạng thái không có transaction trước đó. Vì vậy, **đọc đúng ngữ nghĩa lồng của SQLite** trước khi xem `RELEASE` luôn chỉ là xóa một nhãn.

**Quy tắc an toàn:** xác nhận DBMS/phiên bản, storage engine và trạng thái transaction trước khi viết logic xử lý lỗi dựa vào savepoint.

## 12. Những giới hạn và lỗi thường gặp

| Lỗi/nhầm lẫn | Hậu quả hoặc cách hiểu đúng |
| --- | --- |
| Dùng `SAVEPOINT` ngoài transaction | DBMS có thể báo lỗi hoặc xử lý theo ngữ cảnh phiên; hãy mở transaction trước. |
| Nghĩ `SAVEPOINT` tự commit phần trước | Không; phần trước vẫn thuộc transaction ngoài. |
| Nghĩ `RELEASE` tương đương `COMMIT` | Sai; release bỏ mốc, thay đổi vẫn chưa commit. |
| Dùng `ROLLBACK TO` nhưng quên commit/rollback cuối | Transaction vẫn mở và có thể giữ tài nguyên/khóa lâu hơn dự kiến. |
| Tạo savepoint sau khi transaction PostgreSQL đã aborted | Không khôi phục được; cần quay về mốc đã tạo trước lỗi hoặc rollback toàn bộ. |
| Rollback về mốc quá sớm | Có thể hủy cả những thay đổi bắt buộc cần giữ. |
| Rollback về mốc quá muộn | Một phần thay đổi không mong muốn vẫn còn. |
| Nhầm savepoint là nested transaction độc lập | Không thể commit một savepoint độc lập với transaction ngoài. |
| Gọi `RELEASE` rồi mong rollback về mốc đó | Mốc đã bị xóa nên không còn dùng được. |
| Dùng lại cùng tên savepoint tùy tiện | Có thể làm tham chiếu tới mốc mới nhất và gây nhầm lẫn; dùng tên riêng. |
| Cho rằng rollback hủy email hoặc HTTP request | Side effect bên ngoài DB không tự được hoàn tác. |
| Cho rằng ID tự tăng sẽ không có khoảng trống | Sequence/auto-increment có thể tiêu thụ giá trị dù giao dịch rollback. |
| Nghĩ savepoint giải quyết deadlock hoặc lost update | Cần mức cô lập, khóa, điều kiện phiên bản và retry phù hợp. |
| Dùng savepoint để bỏ lỗi nhưng vẫn commit lô bắt buộc đầy đủ | Có thể commit dữ liệu thiếu; quyết định theo yêu cầu nghiệp vụ. |
| Dùng DDL trong giao dịch MySQL rồi kỳ vọng rollback savepoint | DDL có thể gây implicit commit; phải kiểm tra hành vi cụ thể. |

## 13. Quy trình thiết kế savepoint trong ứng dụng

Trước khi thêm savepoint, hãy trả lời:

1. **Đâu là phần bắt buộc?** Nếu phần này thất bại, toàn bộ nghiệp vụ phải hủy.
2. **Đâu là phần tùy chọn?** Có thể bỏ phần này mà vẫn tạo trạng thái hợp lệ không?
3. **Mốc cần đặt ở đâu?** Đặt sau khi phần bắt buộc đã hoàn thành và trước phần có thể bỏ.
4. **Lỗi nào có thể phục hồi cục bộ?** Phân biệt lỗi kiểm tra nghiệp vụ (0 hàng) với lỗi SQL làm transaction aborted.
5. **Có dùng cùng kết nối không?** Savepoint thuộc transaction/session; rollback trên kết nối khác không thể quay lại mốc này.
6. **Sau rollback, giao dịch còn hợp lệ không?** Kiểm tra ràng buộc, dữ liệu đã giữ và các bước tiếp theo.
7. **Có cần release không?** Bỏ các mốc không còn cần để giảm nhầm lẫn.
8. **Kết thúc thế nào?** Chỉ commit khi toàn bộ phần bắt buộc và kết quả được giữ đều hợp lệ; nếu không, rollback toàn bộ.
9. **Có side effect ngoài DB không?** Email, API, file, message broker cần cơ chế phối hợp riêng.
10. **Có xử lý đồng thời không?** Kiểm tra row count, version, khóa, isolation và retry.

### 13.1. Mẫu xử lý giả mã

```text
BEGIN TRANSACTION

thực hiện các bước bắt buộc
nếu một bước bắt buộc thất bại:
    ROLLBACK toàn bộ
    trả lỗi

SAVEPOINT before_optional

thử thực hiện các bước tùy chọn
nếu bước tùy chọn thất bại:
    ROLLBACK TO before_optional
    ghi nhận phần tùy chọn đã bỏ (theo chính sách)
ngược lại:
    RELEASE before_optional

kiểm tra trạng thái cuối
nếu trạng thái hợp lệ:
    COMMIT
ngược lại:
    ROLLBACK toàn bộ
```

Đây là **mã giả**, không phải cú pháp SQL có thể chạy. Trong code ứng dụng, phải xử lý ngoại lệ, timeout, kết nối mất, deadlock và lỗi commit. Đặc biệt, lỗi khi `COMMIT` cũng cần được xử lý cẩn thận vì ứng dụng có thể không biết ngay kết quả cuối nếu kết nối đứt đúng thời điểm xác nhận.

## 14. Bài tập vận dụng có lời giải

Các bài tập dưới đây kiểm tra cả cú pháp và việc hiểu phạm vi thay đổi. Ví dụ dùng cú pháp PostgreSQL trừ khi nêu DBMS khác.

### Bài 1 — Tạo và quay lại savepoint

Viết chuỗi lệnh mở transaction, cập nhật một hàng, tạo savepoint, cập nhật hàng thứ hai, rồi hoàn tác phần sau savepoint và commit.

**Đáp án:**

```sql
BEGIN;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
SAVEPOINT s1;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 8 AND stock_qty >= 1;
ROLLBACK TO SAVEPOINT s1;
COMMIT;
```

Kết quả: tồn kho sản phẩm 7 giảm một và được commit; cập nhật tồn kho sản phẩm 8 bị hoàn tác. Đây chỉ là bài tập về savepoint, không phải quy trình đặt hàng hoàn chỉnh.

### Bài 2 — RELEASE có commit không?

Sau `RELEASE SAVEPOINT s1`, lệnh `ROLLBACK` toàn bộ có còn hủy được các thay đổi đã thực hiện trước/sau s1 nhưng chưa commit không?

**Đáp án:** Có. Release không commit; tất cả thay đổi chưa commit còn lại vẫn bị rollback.

### Bài 3 — Rollback toàn bộ hay một phần?

Một đơn đã được tạo và trừ tồn kho bắt buộc thành công. Chỉ bước tặng quà tùy chọn bị lỗi. Theo giả định bài, nên dùng lệnh nào để giữ phần bắt buộc?

**Đáp án:** `ROLLBACK TO SAVEPOINT optional_gift`, với điều kiện savepoint được tạo **sau các bước bắt buộc và trước bước quà**. Sau đó có thể tiếp tục xác nhận đơn rồi commit.

### Bài 4 — Savepoint không phải giao dịch con

Vì sao `RELEASE SAVEPOINT s1; COMMIT;` không phải hai lần commit độc lập?

**Đáp án:** `RELEASE` chỉ bỏ mốc s1. Chỉ lệnh `COMMIT` kết thúc transaction ngoài và xác nhận các thay đổi còn lại.

### Bài 5 — Thứ tự mốc

Trong chuỗi `SAVEPOINT a; SAVEPOINT b; SAVEPOINT c; ROLLBACK TO b`, theo hành vi PostgreSQL, mốc nào còn?

**Đáp án:** `a` và `b` còn; `c` được tạo sau b nên bị bỏ. Mốc b vẫn tồn tại sau `ROLLBACK TO b`.

### Bài 6 — Phục hồi sau lỗi PostgreSQL

Một `INSERT` vi phạm FK trong transaction PostgreSQL. Có thể chạy ngay `SAVEPOINT retry` sau lỗi không?

**Đáp án:** Không. Transaction đã ở trạng thái aborted; phải `ROLLBACK TO SAVEPOINT` đã được tạo trước lỗi hoặc rollback toàn bộ. Sau khi phục hồi về savepoint, giao dịch mới có thể tiếp tục.

### Bài 7 — Điểm lưu đặt quá muộn

Bạn tạo savepoint **sau** khi đã cập nhật tồn kho quà tặng, rồi rollback về mốc đó. Thay đổi tồn kho quà có bị hủy không?

**Đáp án:** Không. Thay đổi đã xảy ra trước điểm lưu, nên vẫn được giữ. Muốn hủy phải đặt savepoint trước thao tác tồn kho hoặc rollback về mốc sớm hơn.

### Bài 8 — Lỗi tùy chọn hay lỗi bắt buộc?

Sản phẩm khách mua chính đã hết hàng, nhưng món quà còn hàng. Có nên rollback về savepoint trước quà rồi vẫn commit đơn không?

**Đáp án:** Không. Hết hàng sản phẩm chính làm thất bại bước **bắt buộc**. Theo giả định bài, cần rollback toàn bộ đơn; không thể giữ đơn thiếu hàng chính chỉ vì phần quà còn có thể thực hiện.

### Bài 9 — Side effect bên ngoài

Ứng dụng gửi email trước `ROLLBACK TO SAVEPOINT`. Email có bị thu hồi không?

**Đáp án:** Không. Database rollback không thu hồi email đã gửi; cần outbox/worker hoặc cơ chế phối hợp bên ngoài giao dịch.

### Bài 10 — ID có khoảng trống

Một transaction PostgreSQL gọi `nextval` để lấy ID, sau đó rollback toàn bộ. Có thể khẳng định ID đó sẽ được dùng lại không?

**Đáp án:** Không. Giá trị sequence thường không được hoàn tác; khoảng trống trong dãy ID là bình thường và không nên dùng sequence như bộ đếm không mất số.

### Bài 11 — SQL Server dùng cú pháp nào?

Viết cú pháp tạo savepoint tên `s1` và rollback về nó trong SQL Server.

**Đáp án:**

```sql
BEGIN TRANSACTION;
SAVE TRANSACTION s1;
-- Các thay đổi
ROLLBACK TRANSACTION s1;
COMMIT TRANSACTION;
```

SQL Server không dùng trực tiếp `SAVEPOINT s1`/`RELEASE SAVEPOINT s1` theo cú pháp PostgreSQL.

### Bài 12 — MySQL cần chú ý gì?

Một bảng MySQL dùng storage engine không hỗ trợ transaction. Có thể chắc chắn các thay đổi của bảng ấy được rollback về savepoint không?

**Đáp án:** Không. Chỉ thay đổi trên engine có hỗ trợ transaction mới được rollback theo cơ chế giao dịch. Cần kiểm tra engine bảng và hành vi DDL/implicit commit.

### Bài 13 — Release rồi rollback

Trong PostgreSQL:

```sql
BEGIN;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 7 AND stock_qty >= 1;
SAVEPOINT s1;
UPDATE inventory SET stock_qty = stock_qty - 1
WHERE product_id = 8 AND stock_qty >= 1;
RELEASE SAVEPOINT s1;
ROLLBACK;
```

Tồn kho cuối cùng của sản phẩm 7 và 8 thay đổi thế nào?

**Đáp án:** Không thay đổi so với trước transaction. Rollback toàn bộ hủy cả hai cập nhật; `RELEASE` không commit cập nhật sản phẩm 8.

### Bài 14 — Chọn chiến lược nhập lô

Một lô dữ liệu có 1.000 hàng; nghiệp vụ yêu cầu **tất cả phải hợp lệ hoặc không nhập hàng nào**. Có nên đặt savepoint từng hàng, bỏ qua hàng lỗi rồi commit các hàng còn lại không?

**Đáp án:** Không theo yêu cầu đã cho. Một lỗi phải khiến toàn bộ lô rollback. Có thể dùng staging/validate trước, hoặc transaction toàn lô; savepoint từng hàng chỉ phù hợp nếu nghiệp vụ cho phép chấp nhận một phần lô.

### Bài 15 — Savepoint và concurrency

Hai transaction cùng cập nhật một sản phẩm. Một transaction rollback về savepoint. Có thể kết luận transaction kia không nhìn thấy thay đổi nào và không bị ảnh hưởng không?

**Đáp án:** Không. Khả năng đọc/ghi phụ thuộc isolation, khóa và lịch thực thi. Savepoint chỉ điều khiển phần thay đổi **của transaction hiện tại**, không phải cơ chế cô lập các transaction khác.

## Ghi nhớ

**SAVEPOINT** đánh dấu một vị trí trong giao dịch; **ROLLBACK TO SAVEPOINT** hủy các thay đổi sau mốc nhưng giữ giao dịch tiếp tục; **RELEASE SAVEPOINT** bỏ mốc mà không commit. Sau đó, ứng dụng vẫn phải quyết định **COMMIT** toàn bộ phần còn lại hoặc **ROLLBACK** toàn bộ giao dịch.

Đặt savepoint **sau các bước bắt buộc và trước bước tùy chọn có thể thất bại**. Khi lỗi xảy ra, chỉ hoàn tác một phần nếu trạng thái còn lại vẫn đúng nghiệp vụ. Savepoint không phải nested transaction độc lập, không thay thế khóa/isolation, không hủy side effect ngoài database và không bảo đảm ID liên tục sau rollback.

Trước khi triển khai, hãy xác nhận **DBMS, phiên bản, storage engine, trạng thái transaction và cách xử lý lỗi**. Cú pháp giữa PostgreSQL, MySQL/InnoDB, SQL Server, Oracle và SQLite có khác biệt; một mẫu SQL đúng trên hệ này có thể không đúng trên hệ khác. Điều quan trọng nhất là xác định rõ **phần nào phải giữ, phần nào được phép bỏ và khi nào giao dịch cuối cùng mới được commit**.
