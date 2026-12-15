# Ranh giới giao dịch, bắt đầu, xác nhận và hoàn tác

> **Chương:** Giao dịch  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL. Ví dụ ứng dụng dùng Python `psycopg 3`, Node.js `pg` và Java JDBC.

Một nghiệp vụ thường gồm nhiều câu SQL nhưng người dùng chỉ mong thấy **một kết quả hoàn chỉnh**. Chuyển tiền cần trừ số dư tài khoản gửi, cộng số dư tài khoản nhận và ghi lịch sử giao dịch. Nếu trừ tiền thành công nhưng cộng tiền thất bại, dữ liệu sẽ sai. Nếu ghi lịch sử nhưng cập nhật số dư không thành công, hệ thống cũng không còn phản ánh cùng một sự thật.

**Giao dịch (transaction)** gom một nhóm thao tác cơ sở dữ liệu thành một đơn vị công việc có ranh giới rõ ràng. Ứng dụng bắt đầu giao dịch, thực hiện các câu lệnh liên quan, rồi **xác nhận (COMMIT)** để lưu toàn bộ thay đổi hoặc **hoàn tác (ROLLBACK)** để hủy các thay đổi chưa xác nhận. Các thao tác trong giao dịch phải được thực hiện trên **cùng một phiên/kết nối database**.

Bài học tập trung vào việc xác định đúng ranh giới giao dịch, bắt đầu và kết thúc giao dịch, xử lý lỗi, dùng savepoint và hiểu giới hạn của transaction khi có truy cập đồng thời hoặc tác động bên ngoài database.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích transaction là gì và vì sao một nghiệp vụ có thể cần nhiều câu SQL trong cùng một giao dịch.
2. Xác định **ranh giới bắt đầu/kết thúc** và chọn đúng thời điểm `BEGIN`, `COMMIT` hoặc `ROLLBACK`.
3. Phân biệt **autocommit** với giao dịch tường minh.
4. Giải thích bốn thuộc tính ACID và giới hạn của từng thuộc tính.
5. Thực hiện thao tác nhiều bước có tính nguyên tử bằng PostgreSQL.
6. Xử lý lỗi trong giao dịch, hiểu trạng thái transaction bị lỗi và dùng `SAVEPOINT` khi cần hoàn tác một phần.
7. Dùng một connection/client cho toàn bộ giao dịch trong Python, Node.js và JDBC.
8. Phân biệt **atomicity** với **isolation**, hiểu vì sao transaction không tự giải quyết mọi tranh chấp đồng thời.
9. Nhận biết deadlock, serialization failure và các trường hợp cần retry toàn bộ giao dịch.
10. Hiểu rollback không hoàn tác email, HTTP request, message đã gửi hoặc mọi tác động ngoài database.
11. Áp dụng idempotency và transactional outbox cho thao tác có thể được gửi lại hoặc cần phát sự kiện.
12. Thiết kế giao dịch ngắn, có kiểm thử và có quy trình xử lý khi kết quả COMMIT không xác định.

## 2. Transaction là gì và ranh giới giao dịch nằm ở đâu?

Một **transaction** là chuỗi thao tác database được hệ quản trị xử lý như một đơn vị logic. Ranh giới tường minh thường có dạng:

```sql
BEGIN;

-- Một hoặc nhiều câu SQL thuộc cùng nghiệp vụ.

COMMIT;
```

Nếu một bước thất bại và ứng dụng quyết định không thể tiếp tục:

```sql
BEGIN;

-- Các thao tác đã thực hiện nhưng không muốn giữ lại.

ROLLBACK;
```

Ba thời điểm quan trọng:

- **BEGIN:** bắt đầu transaction tường minh.
- **COMMIT:** xác nhận toàn bộ thay đổi thuộc transaction.
- **ROLLBACK:** hủy các thay đổi chưa commit trong transaction hiện tại.

Ranh giới giao dịch nên tương ứng với **một đơn vị nghiệp vụ cần nhất quán**. Ví dụ tạo đơn có thể gồm tạo header, tạo các dòng đơn, ghi audit/outbox và cập nhật trạng thái liên quan. Nếu các bước đó phải cùng thành công hoặc cùng thất bại, chúng thuộc cùng một transaction.

### 2.1. Transaction không nhất thiết chỉ có một câu SQL

Một câu `UPDATE` đơn lẻ vốn được database thực thi như một đơn vị câu lệnh. Khi cần phối hợp nhiều câu lệnh, hãy xác định ranh giới giao dịch thích hợp.

Ví dụ chuyển tiền:

1. Kiểm tra và khóa các tài khoản liên quan.
2. Trừ tiền tài khoản gửi.
3. Cộng tiền tài khoản nhận.
4. Ghi lịch sử chuyển tiền.
5. Xác nhận toàn bộ.

Nếu bước 4 lỗi, bước 2 và 3 cũng phải được hoàn tác. Đó là lý do cần transaction.

### 2.2. Một transaction phải dùng cùng phiên/kết nối

`BEGIN` mở transaction trên **một session/connection**. Các câu tiếp theo phải chạy trên session ấy cho tới `COMMIT` hoặc `ROLLBACK`.

Nếu `BEGIN` chạy trên kết nối A nhưng `UPDATE` chạy trên kết nối B, lệnh update **không nằm trong transaction A**. Điều này dễ xảy ra khi dùng connection pool và gọi API tự lấy kết nối cho từng câu SQL.

### 2.3. Ranh giới không nên bao trùm cả thời gian người dùng suy nghĩ

Không nên mở transaction khi người dùng bắt đầu điền form rồi giữ nó mở trong vài phút chờ nhấn “Lưu”. Trong thời gian đó, kết nối và khóa có thể bị giữ, gây tranh chấp và cản trở bảo trì database.

Hãy bắt đầu transaction **ngay trước nhóm thao tác database cần nguyên tử**, thực hiện nhanh, commit/rollback rồi mới trả phản hồi.

```mermaid
flowchart TD
    A["BEGIN: mở ranh giới giao dịch"] --> B["Thực hiện các thao tác DB"]
    B --> C{"Mọi điều kiện nghiệp vụ đạt?"}
    C -->|Có| D["COMMIT: xác nhận toàn bộ"]
    C -->|Không| E["ROLLBACK: hủy thay đổi chưa commit"]
    D --> F["Trả kết quả đã xác nhận"]
    E --> G["Trả lỗi / cho phép thử lại"]
```

## 3. Autocommit và giao dịch tường minh

Nhiều client database mặc định chạy **autocommit**: mỗi câu lệnh được xem như một transaction riêng nếu ứng dụng không mở transaction tường minh.

Ví dụ khi autocommit bật:

```sql
UPDATE accounts
SET balance_vnd = balance_vnd - 300000
WHERE account_id = 101;

UPDATE accounts
SET balance_vnd = balance_vnd + 300000
WHERE account_id = 202;
```

Hai câu lệnh có thể được commit riêng. Nếu câu thứ nhất thành công nhưng câu thứ hai lỗi, tiền đã bị trừ mà chưa được cộng. Đây là **hai giao dịch riêng**, không phải một thao tác chuyển tiền nguyên tử.

Để gộp chúng:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 300000
WHERE account_id = 101;

UPDATE accounts
SET balance_vnd = balance_vnd + 300000
WHERE account_id = 202;

COMMIT;
```

### 3.1. Mặc định autocommit phụ thuộc client/driver

Không được giả định mọi thư viện có cùng chế độ mặc định:

| Môi trường | Hành vi thường gặp |
|---|---|
| PostgreSQL khi không có transaction block | Mỗi statement chạy trong implicit transaction |
| psql | `AUTOCOMMIT` mặc định bật |
| Node.js `pg` | Query riêng lẻ chạy trong implicit transaction nếu không gửi `BEGIN` |
| Java JDBC | `autoCommit` mặc định thường là `true` |
| Python `psycopg 3` | Connection mặc định `autocommit=False`; câu lệnh đầu tiên có thể mở transaction ngầm |

Trong `psycopg`, một lệnh `SELECT` cũng có thể mở transaction khi autocommit tắt. Nếu giữ connection lâu và không commit/rollback, ứng dụng có thể để transaction ở trạng thái **idle in transaction**. Hãy đọc cách quản lý transaction của đúng driver.

### 3.2. Autocommit không có nghĩa là “không có transaction”

Ngay cả khi ứng dụng không gửi `BEGIN`, database vẫn thực hiện statement trong một đơn vị transaction ngầm để bảo đảm tính nguyên tử của statement. Khác biệt là ứng dụng **không gom nhiều statement vào một ranh giới do mình quản lý**.

### 3.3. Khi nào dùng autocommit?

Phù hợp với thao tác độc lập, không cần phối hợp nhiều statement như một truy vấn đọc đơn giản hoặc một lệnh cập nhật đơn có điều kiện đầy đủ. Khi nghiệp vụ gồm nhiều bước phụ thuộc nhau, hãy dùng transaction tường minh.

## 4. Bốn thuộc tính ACID

ACID là bốn thuộc tính nền tảng thường dùng để mô tả transaction:

| Thuộc tính | Ý nghĩa | Ví dụ chuyển tiền |
|---|---|---|
| **Atomicity** — Tính nguyên tử | Các thay đổi thuộc transaction cùng commit hoặc cùng rollback | Không để tiền bị trừ mà không được cộng |
| **Consistency** — Tính nhất quán | Giao dịch giữ các bất biến/ràng buộc đã định nghĩa | Số dư không âm; tài khoản phải tồn tại |
| **Isolation** — Tính cô lập | Giao dịch đồng thời không quan sát/ghi đè nhau theo cách vi phạm mức cô lập đã chọn | Hai lần rút tiền không cùng tiêu một số dư |
| **Durability** — Tính bền vững | Khi commit thành công, thay đổi được lưu bền theo cam kết DBMS/cấu hình | Sau khi xác nhận, số dư và lịch sử vẫn còn theo chính sách durability |

### 4.1. Atomicity không tự định nghĩa tính hợp lệ

Database có thể commit thành công một transaction mà ứng dụng đã cho phép số dư âm nếu không có `CHECK` hoặc logic cập nhật phù hợp. **Consistency phụ thuộc vào các bất biến được mô hình hóa và thực thi** qua constraint, transaction logic và quy tắc nghiệp vụ.

### 4.2. Isolation có mức và cơ chế riêng

Transaction có thể nguyên tử nhưng vẫn đọc/ghi dữ liệu theo mức cô lập chưa đủ cho nghiệp vụ. `BEGIN`/`COMMIT` không tự có nghĩa mọi giao dịch chạy tuần tự hoàn toàn.

PostgreSQL mặc định dùng `READ COMMITTED`. Các mức `REPEATABLE READ` và `SERIALIZABLE` có hành vi khác, có thể cần khóa hàng hoặc retry. Phần 14 phân biệt chi tiết hơn.

### 4.3. Durability không đồng nghĩa mọi hệ thống ngoài đã cập nhật

`COMMIT` thành công xác nhận transaction ở database theo chính sách durability của DBMS/cấu hình. Nó không tự phát email, cập nhật cache ngoài hay gửi message đến broker.

## 5. Bắt đầu, xác nhận và hoàn tác trong PostgreSQL

Các lệnh cơ bản:

```sql
BEGIN;

-- Đọc/ghi dữ liệu trong transaction.

COMMIT;
```

Hoặc:

```sql
BEGIN;

-- Các thao tác đã thực hiện nhưng không muốn giữ lại.

ROLLBACK;
```

Trong PostgreSQL, `START TRANSACTION` có thể dùng thay `BEGIN`. `END` là từ đồng nghĩa với `COMMIT`. Thực hành phổ biến là dùng `BEGIN`, `COMMIT` và `ROLLBACK` để biểu đạt rõ ràng.

### 5.1. COMMIT

`COMMIT` xác nhận các thay đổi trong transaction. Sau khi commit thành công, `ROLLBACK` sau đó **không thể hoàn tác transaction đã commit**.

```sql
BEGIN;

UPDATE customers
SET status = 'inactive'
WHERE tenant_id = 10
  AND customer_code = 'C003';

COMMIT;
```

Sau commit, trạng thái mới đã được xác nhận trong database. Nếu muốn đổi lại, cần thực hiện **một transaction mới** với thao tác bù phù hợp, không thể dùng rollback của transaction cũ.

### 5.2. ROLLBACK

`ROLLBACK` hủy các thay đổi chưa commit trong transaction hiện tại:

```sql
BEGIN;

UPDATE customers
SET status = 'inactive'
WHERE tenant_id = 10
  AND customer_code = 'C001';

ROLLBACK;
```

Sau rollback, khách C001 giữ trạng thái trước transaction. Lệnh rollback không xóa lịch sử đã commit; nó hủy các thay đổi đang chờ xác nhận.

### 5.3. Lỗi giữa transaction trong PostgreSQL

Nếu một statement gây lỗi trong transaction, PostgreSQL đánh dấu transaction là **failed/aborted**. Các câu tiếp theo thường trả thông báo dạng `current transaction is aborted` cho tới khi ứng dụng rollback toàn bộ hoặc rollback về savepoint hợp lệ.

```sql
BEGIN;

INSERT INTO customers (
    tenant_id, customer_code, full_name, city, status
)
VALUES (10, 'C001', 'Trùng mã', 'Hà Nội', 'active');
-- Lỗi UNIQUE: transaction ở trạng thái aborted.

SELECT * FROM customers;
-- Không chạy bình thường trong transaction đang aborted.

ROLLBACK;
```

`UNIQUE(tenant_id, customer_code)` ngăn bản ghi trùng. Sau lỗi, ứng dụng cần rollback trước khi dùng lại transaction/connection.

## 6. Lược đồ thực hành: chuyển tiền giữa hai tài khoản

Bài toán xuyên suốt là chuyển tiền VND từ tài khoản A sang tài khoản B. Một thao tác hợp lệ phải:

1. Xác định hai tài khoản khác nhau và tồn tại.
2. Đảm bảo tài khoản gửi có đủ tiền.
3. Trừ tiền tài khoản gửi.
4. Cộng tiền tài khoản nhận.
5. Ghi lịch sử chuyển tiền.
6. Commit cả ba thay đổi dữ liệu; nếu bất kỳ bước nào thất bại, rollback.

### 6.1. Tạo bảng tài khoản và lịch sử

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance_vnd NUMERIC(18,0) NOT NULL
        CHECK (balance_vnd >= 0)
);

CREATE TABLE transfers (
    transfer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    from_account_id BIGINT NOT NULL
        REFERENCES accounts(account_id),
    to_account_id BIGINT NOT NULL
        REFERENCES accounts(account_id),
    amount_vnd NUMERIC(18,0) NOT NULL
        CHECK (amount_vnd > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_account_id <> to_account_id)
);
```

`accounts.balance_vnd` không được âm. `transfers.request_id` là khóa idempotency minh họa: cùng một yêu cầu chuyển tiền không được ghi nhận lặp. `CHECK` cuối cùng ngăn tài khoản gửi và nhận trùng nhau.

Bài thực hành chỉ mô hình VND nguyên đơn vị; hệ thống nhiều loại tiền phải lưu/kiểm tra **currency code**, quy tắc scale, tỷ giá và phí riêng. Không tự cộng hai số dư khác tiền tệ.

### 6.2. Nạp dữ liệu mẫu

```sql
INSERT INTO accounts(account_id, owner_name, balance_vnd)
VALUES
    (101, 'Lan', 2000000),
    (202, 'Minh', 500000),
    (303, 'Hoa', 0);
```

Trạng thái ban đầu:

| account_id | Chủ tài khoản | balance_vnd |
|---:|---|---:|
| 101 | Lan | 2.000.000 |
| 202 | Minh | 500.000 |
| 303 | Hoa | 0 |
| **Tổng** | | **2.500.000** |

Chuyển 300.000 VND từ 101 sang 202 phải tạo kết quả:

| account_id | Chủ tài khoản | Số dư sau |
|---:|---|---:|
| 101 | Lan | 1.700.000 |
| 202 | Minh | 800.000 |
| 303 | Hoa | 0 |
| **Tổng** | | **2.500.000** |

Tổng tiền trong ví dụ được bảo toàn vì không có phí hoặc tạo/hủy tiền. Đây là một **bất biến nghiệp vụ** cần kiểm tra; constraint số dư không âm riêng lẻ chưa chứng minh tổng tiền được bảo toàn.

## 7. Thực hiện chuyển tiền trong một transaction

Một transaction tường minh trong PostgreSQL:

```sql
BEGIN;

-- 1. Khóa hai tài khoản theo thứ tự ID nhất quán.
SELECT account_id
FROM accounts
WHERE account_id IN (101, 202)
ORDER BY account_id
FOR UPDATE;

-- Ứng dụng kiểm tra đúng hai tài khoản được trả về.
-- Nếu thiếu tài khoản, ROLLBACK và báo lỗi.

-- 2. Trừ tiền từ tài khoản gửi, đồng thời kiểm tra đủ số dư.
UPDATE accounts
SET balance_vnd = balance_vnd - 300000
WHERE account_id = 101
  AND balance_vnd >= 300000
RETURNING balance_vnd;

-- Ứng dụng phải xác nhận đúng một hàng được cập nhật.
-- Nếu không, ROLLBACK.

-- 3. Cộng tiền vào tài khoản nhận.
UPDATE accounts
SET balance_vnd = balance_vnd + 300000
WHERE account_id = 202
RETURNING balance_vnd;

-- Ứng dụng phải xác nhận đúng một hàng được cập nhật.
-- Nếu không, ROLLBACK.

-- 4. Ghi lịch sử chuyển tiền.
INSERT INTO transfers (
    request_id, from_account_id, to_account_id, amount_vnd
)
VALUES (
    '11111111-1111-4111-8111-111111111111',
    101, 202, 300000
);

-- 5. Chỉ xác nhận khi mọi bước đều thành công.
COMMIT;
```

Các lệnh này cần được thực thi trong **cùng session**. Trong script tương tác, người vận hành có thể xem số hàng trả về; trong ứng dụng, code phải kiểm tra số hàng cập nhật và quyết định rollback khi điều kiện không đạt.

### 7.1. Vì sao khóa hàng trước?

`SELECT ... FOR UPDATE` lấy khóa hàng trên hai tài khoản và giữ chúng tới khi transaction kết thúc. Giao dịch khác muốn khóa/sửa cùng hàng phải chờ theo quy tắc PostgreSQL.

Sắp xếp theo `account_id` trước khi khóa giúp các giao dịch chuyển tiền tuân theo **một thứ tự khóa nhất quán**, giảm nguy cơ deadlock khi A→B xảy ra đồng thời với B→A. Đây là quy ước cần mọi đường ghi liên quan tuân thủ; nó không loại bỏ mọi khả năng deadlock trong hệ thống lớn.

### 7.2. Vì sao kiểm tra đủ tiền ngay trong UPDATE?

`WHERE balance_vnd >= 300000` khiến điều kiện kiểm tra và cập nhật được database thực hiện trong cùng statement. Nếu tài khoản không đủ số dư, câu lệnh cập nhật 0 hàng.

Ứng dụng phải kiểm tra **row count/RETURNING result**. Nếu không có hàng, không được tiếp tục cộng tiền và ghi lịch sử.

### 7.3. Vì sao ghi lịch sử cũng nằm trong transaction?

Nếu trừ/cộng tiền thành công nhưng `INSERT transfers` thất bại do `request_id` bị trùng hoặc lỗi constraint, transaction phải rollback cả hai thay đổi số dư. Nhờ vậy không xuất hiện một lần chuyển tiền trong số dư nhưng thiếu bản ghi lịch sử tương ứng.

### 7.4. Những điều kiện cần kiểm tra

- `from_account_id != to_account_id`.
- Số tiền là số nguyên dương trong giới hạn.
- Hai tài khoản tồn tại và được phép giao dịch.
- Hai tài khoản cùng đơn vị tiền hoặc có quy tắc chuyển đổi rõ.
- Tài khoản nguồn đủ số dư.
- Cập nhật cả hai tài khoản thành công đúng một hàng.
- Ghi lịch sử không xung đột idempotency.
- Chỉ commit sau khi mọi điều kiện đạt.

## 8. Khi nào phải ROLLBACK?

Một transaction nên rollback khi không thể hoàn thành toàn bộ nghiệp vụ hoặc một bất biến bắt buộc không được đáp ứng.

| Tình huống | Hành động |
|---|---|
| Tài khoản gửi không tồn tại | Rollback |
| Tài khoản nhận không tồn tại | Rollback |
| Hai tài khoản trùng nhau | Từ chối trước hoặc rollback |
| Số tiền bằng 0/âm | Từ chối validation trước transaction |
| Không đủ số dư | Rollback |
| UPDATE tác động 0 hoặc nhiều hàng ngoài dự kiến | Rollback và điều tra |
| FK/CHECK/UNIQUE thất bại | Rollback hoặc xử lý savepoint nếu đúng thiết kế |
| Lỗi kết nối trước commit | Xác định trạng thái; không giả định đã commit |
| COMMIT thành công | Không thể rollback transaction đó nữa |

### 8.1. Minh họa thiếu tiền

Bắt đầu với tài khoản 101 có 2.000.000 VND, thử chuyển 3.000.000:

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 3000000
WHERE account_id = 101
  AND balance_vnd >= 3000000
RETURNING balance_vnd;

-- Không có hàng trả về: tài khoản không đủ số dư.
ROLLBACK;
```

Không có thay đổi số dư nào được giữ lại. `CHECK(balance_vnd >= 0)` cũng là lớp bảo vệ cuối cùng nếu một đường cập nhật khác cố ghi số âm.

### 8.2. Không tiếp tục transaction sau lỗi mà chưa xử lý

Trong PostgreSQL, sau lỗi constraint hoặc lỗi statement trong transaction, cần `ROLLBACK` hoặc `ROLLBACK TO SAVEPOINT` phù hợp. Bắt exception trong code rồi tiếp tục gửi lệnh SQL khác mà không phục hồi trạng thái transaction sẽ dẫn đến lỗi `current transaction is aborted`.

### 8.3. Rollback không đảo ngược transaction đã commit

Nếu tiền đã chuyển và commit thành công, muốn trả lại phải tạo **một giao dịch bù** (ví dụ chuyển ngược tiền) có lịch sử riêng theo quy tắc nghiệp vụ. Không thể gọi `ROLLBACK` muộn để xóa transaction đã commit.

## 9. SAVEPOINT: hoàn tác một phần trong transaction lớn

Đôi khi một nghiệp vụ có bước chính bắt buộc và một bước phụ có thể bỏ qua. `SAVEPOINT` đánh dấu một vị trí bên trong transaction để có thể quay lại đó mà không hủy mọi thao tác trước nó.

```sql
BEGIN;

UPDATE accounts
SET balance_vnd = balance_vnd - 100000
WHERE account_id = 101
  AND balance_vnd >= 100000;

SAVEPOINT optional_step;

-- Giả sử bước phụ có thể thất bại.
INSERT INTO transfer_notes(transfer_id, note)
VALUES (999, 'Ghi chú bổ sung');

-- Nếu bước phụ lỗi và ứng dụng quyết định bỏ qua:
ROLLBACK TO SAVEPOINT optional_step;
RELEASE SAVEPOINT optional_step;

-- Các thay đổi trước savepoint vẫn còn trong transaction.
COMMIT;
```

Bảng `transfer_notes` chỉ minh họa một bảng phụ giả định; phải tạo bảng và bảo đảm khóa ngoại hợp lệ trước khi chạy ví dụ.

### 9.1. SAVEPOINT không phải transaction độc lập

- `SAVEPOINT` tạo mốc trong transaction hiện tại.
- `ROLLBACK TO SAVEPOINT` hoàn tác các thay đổi sau mốc đó.
- `RELEASE SAVEPOINT` bỏ mốc, không commit transaction ngoài.
- `COMMIT` cuối cùng vẫn quyết định các thay đổi còn lại có được lưu không.

Nếu transaction ngoài rollback, các thay đổi trước và sau savepoint đều bị hủy.

### 9.2. PostgreSQL không có nested BEGIN theo nghĩa transaction lồng nhau

Gọi `BEGIN` khi đã ở trong transaction không tạo transaction độc lập có thể commit riêng. Dùng `SAVEPOINT` cho mục đích hoàn tác từng phần. Các thư viện có API “nested transaction” thường triển khai bằng savepoint khi đã có transaction ngoài.

### 9.3. Khi nào nên dùng savepoint?

Dùng khi có bước phụ được phép thất bại nhưng nghiệp vụ chính vẫn có thể tiếp tục theo quy tắc rõ ràng. Không nên lạm dụng để nuốt mọi lỗi: nếu bước phụ thực ra là bắt buộc (ví dụ ghi sổ cái), rollback toàn bộ mới là hành vi đúng.

## 10. Python `psycopg 3`: quản lý transaction bằng context manager

Trong `psycopg 3`, connection mặc định `autocommit=False`. Connection context manager commit nếu block kết thúc bình thường, rollback nếu exception thoát ra, rồi đóng connection khi thoát context.

```python
import psycopg

def transfer_money(dsn, from_id, to_id, amount, request_id):
    if from_id == to_id:
        raise ValueError("Tài khoản gửi và nhận phải khác nhau")
    if amount <= 0:
        raise ValueError("Số tiền phải lớn hơn 0")

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT account_id
                FROM accounts
                WHERE account_id = ANY(%s::BIGINT[])
                ORDER BY account_id
                FOR UPDATE
                """,
                ([from_id, to_id],)
            )
            locked = cur.fetchall()
            if len(locked) != 2:
                raise ValueError("Không tìm thấy đủ hai tài khoản")

            cur.execute(
                """
                UPDATE accounts
                SET balance_vnd = balance_vnd - %s
                WHERE account_id = %s
                  AND balance_vnd >= %s
                RETURNING balance_vnd
                """,
                (amount, from_id, amount)
            )
            if cur.fetchone() is None:
                raise ValueError("Không đủ số dư hoặc tài khoản không hợp lệ")

            cur.execute(
                """
                UPDATE accounts
                SET balance_vnd = balance_vnd + %s
                WHERE account_id = %s
                RETURNING balance_vnd
                """,
                (amount, to_id)
            )
            if cur.fetchone() is None:
                raise ValueError("Không cập nhật được tài khoản nhận")

            cur.execute(
                """
                INSERT INTO transfers (
                    request_id, from_account_id,
                    to_account_id, amount_vnd
                )
                VALUES (%s, %s, %s, %s)
                """,
                (request_id, from_id, to_id, amount)
            )

    # Chỉ tới đây sau khi connection context commit thành công.
```

Nếu bất kỳ câu lệnh hoặc validation trong block ném exception, exception thoát ra khỏi connection context và transaction được rollback. Hàm minh họa không trả một giá trị cụ thể; ứng dụng có thể trả receipt sau khi commit thành công.

**Lưu ý:** `psycopg` có thể tự mở transaction khi thực thi câu lệnh đầu tiên vì autocommit mặc định tắt. Nếu muốn quản lý autocommit hoặc nested transaction, đọc rõ API phiên bản đang dùng; không vừa để context tự commit vừa gọi commit ở nơi không hiểu vòng đời.

## 11. Node.js `pg`: mọi câu trong transaction dùng cùng client

Với connection pool của `pg`, lấy một client và dùng client đó cho `BEGIN`, mọi thao tác, `COMMIT` hoặc `ROLLBACK`.

```javascript
async function transferMoney(pool, fromId, toId, amount, requestId) {
  if (fromId === toId) {
    throw new Error("Tài khoản gửi và nhận phải khác nhau");
  }
  if (!Number.isSafeInteger(amount) || amount <= 0) {
    throw new Error("Số tiền không hợp lệ");
  }

  const client = await pool.connect();
  let released = false;

  try {
    await client.query("BEGIN");

    const locked = await client.query(
      "SELECT account_id FROM accounts " +
      "WHERE account_id = ANY($1::BIGINT[]) " +
      "ORDER BY account_id FOR UPDATE",
      [[fromId, toId]]
    );

    if (locked.rowCount !== 2) {
      throw new Error("Không tìm thấy đủ hai tài khoản");
    }

    const debit = await client.query(
      "UPDATE accounts " +
      "SET balance_vnd = balance_vnd - $1 " +
      "WHERE account_id = $2 AND balance_vnd >= $1 " +
      "RETURNING balance_vnd",
      [amount, fromId]
    );

    if (debit.rowCount !== 1) {
      throw new Error("Không đủ số dư");
    }

    const credit = await client.query(
      "UPDATE accounts " +
      "SET balance_vnd = balance_vnd + $1 " +
      "WHERE account_id = $2 RETURNING balance_vnd",
      [amount, toId]
    );

    if (credit.rowCount !== 1) {
      throw new Error("Không cập nhật được tài khoản nhận");
    }

    await client.query(
      "INSERT INTO transfers " +
      "(request_id, from_account_id, to_account_id, amount_vnd) " +
      "VALUES ($1, $2, $3, $4)",
      [requestId, fromId, toId, amount]
    );

    await client.query("COMMIT");
    return { committed: true };
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      // Không tái sử dụng connection nếu rollback cũng thất bại.
      client.release(rollbackError);
      released = true;
    }
    throw error;
  } finally {
    if (!released) {
      client.release();
    }
  }
}
```

Đoạn code minh họa việc dùng cùng client và không release hai lần nếu rollback lỗi. Ứng dụng production vẫn cần xử lý kết nối hỏng, lỗi khi COMMIT và trạng thái kết quả không xác định; không được mặc định một lần mất kết nối nghĩa là transaction chắc chắn rollback.

### 11.1. Lỗi thường gặp với pool

```javascript
// SAI: BEGIN có thể chạy trên một kết nối...
await pool.query("BEGIN");

// ...nhưng UPDATE lấy kết nối khác.
await pool.query(
  "UPDATE accounts SET balance_vnd = balance_vnd - $1 WHERE account_id = $2",
  [100000, 101]
);

await pool.query("COMMIT");
```

`pool.query` có thể lấy client khác nhau cho mỗi lần gọi. Các câu lệnh không được bảo đảm nằm trong cùng transaction. Hãy lấy một `client` từ pool rồi dùng nó cho toàn bộ bước.

## 12. Java JDBC: tắt autocommit và tự commit/rollback

JDBC thường bật `autoCommit` mặc định. Muốn nhiều statement thuộc cùng transaction, đặt `setAutoCommit(false)`.

```java
Connection conn = dataSource.getConnection();

try {
    conn.setAutoCommit(false);

    try (PreparedStatement debit = conn.prepareStatement(
            "UPDATE accounts " +
            "SET balance_vnd = balance_vnd - ? " +
            "WHERE account_id = ? AND balance_vnd >= ?")) {

        debit.setBigDecimal(1, amount);
        debit.setLong(2, fromId);
        debit.setBigDecimal(3, amount);

        int changed = debit.executeUpdate();
        if (changed != 1) {
            throw new IllegalStateException("Không đủ số dư");
        }
    }

    try (PreparedStatement credit = conn.prepareStatement(
            "UPDATE accounts " +
            "SET balance_vnd = balance_vnd + ? " +
            "WHERE account_id = ?")) {

        credit.setBigDecimal(1, amount);
        credit.setLong(2, toId);

        int changed = credit.executeUpdate();
        if (changed != 1) {
            throw new IllegalStateException("Không cập nhật được tài khoản nhận");
        }
    }

    conn.commit();
} catch (Exception e) {
    try {
        conn.rollback();
    } catch (SQLException rollbackError) {
        e.addSuppressed(rollbackError);
    }
    throw e;
} finally {
    conn.close();
}
```

Ví dụ lược bỏ bước khóa hàng và ghi bảng `transfers` để tập trung vào API JDBC; trong ứng dụng thực, phải thêm chúng cùng transaction và kiểm tra dữ liệu/định danh như phần 7.

Sau transaction, nếu connection được tái sử dụng thay vì đóng, cần khôi phục `autoCommit` theo hợp đồng pool/connection manager. Không tự thay đổi trạng thái connection dùng chung mà không hiểu vòng đời của nó.

## 13. Transaction và truy cập đồng thời: atomicity không phải isolation

Transaction đảm bảo nhóm thao tác commit/rollback cùng nhau. Nhưng nhiều transaction có thể chạy đồng thời và đọc/ghi cùng một hàng. **Tính nguyên tử không tự giải quyết mọi tranh chấp.**

Ví dụ hai khách cùng đặt sản phẩm cuối cùng trong kho:

1. T1 đọc tồn kho = 1.
2. T2 đọc tồn kho = 1.
3. T1 quyết định mua 1.
4. T2 cũng quyết định mua 1.
5. Nếu cả hai cập nhật theo giá trị đã tính ở ứng dụng mà không khóa/kiểm tra lại, hệ thống có thể ghi nhận vượt tồn hoặc ghi đè kết quả.

### 13.1. Dùng cập nhật có điều kiện

```sql
UPDATE inventory
SET available_qty = available_qty - $1
WHERE product_id = $2
  AND available_qty >= $1
RETURNING available_qty;
```

Nếu `row count` bằng 1, cập nhật được chấp nhận; nếu bằng 0, không đủ tồn hoặc không có sản phẩm. Khi thao tác này nằm trong transaction tạo đơn, nếu bước sau thất bại thì cập nhật tồn có thể rollback cùng đơn.

### 13.2. Dùng `SELECT ... FOR UPDATE` khi cần đọc rồi quyết định

```sql
BEGIN;

SELECT available_qty
FROM inventory
WHERE product_id = 10
FOR UPDATE;

-- Ứng dụng kiểm tra tồn và cập nhật khi hàng đã khóa.

UPDATE inventory
SET available_qty = available_qty - 1
WHERE product_id = 10;

COMMIT;
```

Khóa hàng được giữ tới commit/rollback. Transaction khác muốn khóa/sửa cùng hàng phải chờ. Tuy nhiên, phải đảm bảo mọi đường cập nhật tuân thủ logic, kiểm tra hàng tồn tại và xử lý thời gian chờ.

### 13.3. Mức cô lập PostgreSQL

| Mức | Ý nghĩa khái quát |
|---|---|
| `READ COMMITTED` | Mỗi statement nhìn snapshot phù hợp tại đầu statement; là mặc định PostgreSQL |
| `REPEATABLE READ` | Các lần đọc trong transaction dùng snapshot ổn định hơn; PostgreSQL dùng snapshot isolation và vẫn có thể gặp một số bất thường tuần tự hóa |
| `SERIALIZABLE` | Cố gắng bảo đảm kết quả tương đương một thứ tự tuần tự; PostgreSQL có thể hủy transaction khi phát hiện xung đột cần retry |

Ví dụ bắt đầu transaction với mức cô lập:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

-- Các thao tác cần bảo vệ theo logic nghiệp vụ.

COMMIT;
```

Nếu PostgreSQL trả `serialization_failure` (SQLSTATE `40001`), ứng dụng có thể cần **retry toàn bộ transaction** theo chính sách giới hạn số lần và backoff. Không chỉ chạy lại câu lệnh cuối vì các quyết định trước đó dựa trên snapshot đã không còn hợp lệ.

### 13.4. Transaction không tự động khóa tất cả dữ liệu

Ở mức cô lập mặc định, transaction không có nghĩa mọi hàng được đọc đều bị khóa. Dùng khóa tường minh hoặc mức cô lập phù hợp với bất biến nghiệp vụ. Khóa càng rộng và giữ càng lâu thì càng có nguy cơ tranh chấp.

## 14. Deadlock và retry giao dịch

**Deadlock** xảy ra khi các transaction giữ khóa mà transaction kia cần, tạo vòng chờ. Ví dụ:

- T1 khóa tài khoản 101 rồi đợi 202.
- T2 khóa tài khoản 202 rồi đợi 101.

Database phát hiện vòng chờ và hủy một transaction để giải phóng hệ thống. PostgreSQL thường trả SQLSTATE `40P01`.

### 14.1. Giảm deadlock bằng thứ tự khóa nhất quán

Nếu mọi thao tác chuyển tiền khóa các tài khoản theo thứ tự `account_id` tăng dần, T1 và T2 sẽ cố lấy cùng thứ tự. Điều này giảm một nguồn deadlock phổ biến.

Tuy nhiên, deadlock vẫn có thể phát sinh khi transaction khóa thêm bảng khác, trigger hoặc tài nguyên theo thứ tự khác. Cần xem log và xây quy ước khóa cho toàn luồng.

### 14.2. Retry đúng đơn vị

Với `40001` hoặc một số trường hợp `40P01`, retry thường phải chạy lại **toàn bộ transaction từ đầu**, vì mọi dữ liệu đã đọc và quyết định trong transaction bị hủy.

Quy trình:

1. Rollback transaction thất bại (hoặc xác nhận driver đã rollback).
2. Đợi khoảng thời gian ngắn có backoff và jitter.
3. Bắt đầu transaction mới.
4. Đọc lại dữ liệu mới nhất.
5. Tính lại quyết định và thực hiện lại toàn bộ.
6. Giới hạn số lần retry và trả lỗi nếu vẫn thất bại.

Không retry vô hạn; không retry mọi lỗi như sai dữ liệu, thiếu quyền hoặc vi phạm CHECK.

### 14.3. Retry cần idempotency

Nếu transaction có side effect ngoài database, chạy lại toàn bộ có thể gửi email/thu tiền/phát message lặp. Hãy thiết kế **idempotency key** hoặc outbox, và không gọi dịch vụ ngoài trong transaction rồi giả định rollback sẽ hoàn tác nó.

## 15. COMMIT không rõ kết quả: lỗi mạng và idempotency

Một tình huống tinh tế: ứng dụng gửi `COMMIT` nhưng kết nối bị đứt trước khi nhận phản hồi. Điều gì đã xảy ra?

- Database có thể đã commit, nhưng phản hồi bị mất.
- Hoặc database chưa commit.
- Client không thể kết luận chỉ từ việc không nhận được phản hồi.

Đây là **kết quả không xác định từ góc nhìn client**, không nên mặc định “lỗi nghĩa là rollback”.

### 15.1. Khóa idempotency trong ví dụ chuyển tiền

Bảng `transfers` có `request_id UUID UNIQUE`. Ứng dụng tạo một ID duy nhất cho **một yêu cầu nghiệp vụ**, giữ ID đó qua các lần retry của cùng yêu cầu.

Nếu client mất kết nối trong lúc commit:

1. Client kết nối lại.
2. Tra `request_id`.
3. Nếu đã có transfer với đúng thông tin yêu cầu, trả kết quả đã hoàn thành.
4. Nếu chưa có, có thể thử lại theo giao thức đã thiết kế.
5. Nếu cùng request ID nhưng payload khác, từ chối và điều tra.

Ràng buộc `UNIQUE` là lớp bảo vệ ở database; chỉ kiểm tra trong code trước khi insert không đủ chống hai request đồng thời.

### 15.2. Một request ID phải gắn với payload bất biến

Không được tái sử dụng `request_id` cho một khoản tiền hoặc hai tài khoản khác nhau. Có thể lưu thêm hash/payload chuẩn hóa để kiểm tra request lặp có đúng nội dung ban đầu. Nếu không, request cũ có thể bị hiểu nhầm thành request mới.

### 15.3. Idempotency không có nghĩa mọi thao tác chỉ chạy một lần

Hệ thống phân tán thường cần retry. Mục tiêu thực tế là **cùng một yêu cầu có thể được gửi lại nhưng chỉ tạo một kết quả nghiệp vụ có hiệu lực** theo khóa idempotency và quy trình kiểm tra.

## 16. Rollback không hoàn tác tác động bên ngoài database

Giả sử một transaction:

1. Trừ tiền tài khoản.
2. Gọi API gửi email.
3. Ghi lịch sử transfer.
4. Lỗi trước commit và rollback.

Email đã gửi **không bị thu hồi** bởi `ROLLBACK`. Tương tự, HTTP request tới dịch vụ khác, tệp ghi trên filesystem hoặc message đã publish không tự biến mất.

### 16.1. Transactional outbox

Một cách thiết kế là ghi **sự kiện cần phát** vào bảng outbox trong cùng transaction với thay đổi nghiệp vụ:

```sql
CREATE TABLE outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_key UUID NOT NULL UNIQUE,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Trong transaction chuyển tiền, sau khi cập nhật số dư và ghi transfer:

```sql
INSERT INTO outbox_events (
    event_key, aggregate_type, aggregate_id, event_type, payload
)
VALUES (
    '22222222-2222-4222-8222-222222222222',
    'transfer',
    1,
    'transfer.completed',
    '{"from_account_id":101,"to_account_id":202,"amount_vnd":300000}'::JSONB
);
```

Nếu transaction rollback, hàng outbox cũng rollback. Worker bên ngoài chỉ phát event sau khi nhìn thấy hàng đã commit. Worker phải hỗ trợ retry/idempotency vì cùng event có thể được phát lại nếu lỗi xảy ra giữa publish và đánh dấu hoàn tất.

**Outbox không tự gửi message**; nó tạo một bản ghi bền vững để worker có thể phát sau. Việc giao hàng và xử lý lặp vẫn cần thiết kế.

### 16.2. Giữ transaction ngắn

Không nên giữ khóa hàng trong lúc chờ cổng thanh toán hoặc gửi email qua mạng. Hãy thực hiện thay đổi DB cần nguyên tử nhanh chóng, ghi outbox trong cùng transaction, commit, rồi xử lý tích hợp bên ngoài theo luồng riêng.

## 17. Transaction dài và các giới hạn vận hành

Một transaction mở quá lâu có thể:

- Giữ row/table lock, làm các transaction khác phải chờ.
- Giữ snapshot cũ, cản trở việc dọn phiên bản hàng không còn cần thiết.
- Giữ connection trong pool, làm cạn số kết nối ứng dụng.
- Tăng lượng công việc rollback nếu lỗi xảy ra muộn.
- Làm tăng độ khó quan sát và khôi phục khi sự cố.

### 17.1. Những việc nên tránh bên trong transaction

- Chờ người dùng nhập dữ liệu.
- Gọi API ngoài với thời gian phản hồi không xác định.
- Tải hoặc xử lý tệp lớn.
- Chạy vòng lặp dài không cần giữ transaction.
- Giữ connection mở trong khi thực hiện công việc không liên quan database.

### 17.2. Giới hạn thời gian PostgreSQL

Có thể đặt timeout phù hợp theo transaction/session:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';

-- Các câu SQL có giới hạn.

COMMIT;
```

`SET LOCAL` chỉ có hiệu lực trong transaction hiện tại. Các giá trị 2 giây và 10 giây là ví dụ; hệ thống thực phải chọn theo SLO và loại workload. Timeout làm statement lỗi, và trong transaction PostgreSQL cần rollback hoặc xử lý qua savepoint.

### 17.3. Transaction đọc chỉ

PostgreSQL hỗ trợ:

```sql
BEGIN READ ONLY;

SELECT customer_id, customer_code
FROM customers
WHERE tenant_id = 10;

COMMIT;
```

`READ ONLY` phù hợp cho nhóm truy vấn cần bảo đảm không ghi trong transaction. Nó không thay thế quyền DB và không tự làm truy vấn nhanh hơn.

## 18. DDL, sequence và những điều rollback không giống trực giác

Nhiều lệnh DDL PostgreSQL có thể tham gia transaction, ví dụ `CREATE TABLE` trong transaction thường được rollback cùng các thay đổi khác. Nhưng **không phải mọi lệnh đều được phép trong transaction block**. Ví dụ `CREATE INDEX CONCURRENTLY` không được chạy trong transaction block thông thường.

Sequence PostgreSQL cũng có hành vi đặc biệt: giá trị lấy bằng `nextval` **không được trả lại khi transaction rollback**. Vì vậy ID có thể bị nhảy số; điều đó bình thường và không chứng minh dữ liệu đã commit.

```sql
CREATE SEQUENCE demo_seq;

BEGIN;
SELECT nextval('demo_seq'); -- ví dụ trả 1
ROLLBACK;

SELECT nextval('demo_seq'); -- thường trả 2, không quay lại 1
```

**Không dùng tính liên tục của sequence làm bằng chứng transaction không bị rollback.** Khóa định danh thường cần duy nhất, không nhất thiết không có khoảng trống.

## 19. Kiểm thử giao dịch: kiểm tra cả thành công lẫn thất bại

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Chuyển tiền hợp lệ | Số dư nguồn giảm, đích tăng, lịch sử được ghi |
| Thiếu số dư | Không tài khoản nào đổi; không có transfer mới |
| Tài khoản đích không tồn tại | Không giữ khoản trừ nguồn |
| Hai tài khoản trùng nhau | Từ chối; không ghi lịch sử |
| INSERT transfer lỗi UNIQUE | Các cập nhật số dư bị rollback |
| Cùng request gửi lại | Chỉ một kết quả nghiệp vụ có hiệu lực |
| Hai request đồng thời cùng nguồn | Không thể chi vượt số dư |
| Hai giao dịch chuyển ngược chiều | Có thể gặp chờ/deadlock; xử lý retry |
| Lỗi kết nối trước commit | Không báo thành công khi chưa biết trạng thái |
| Mất phản hồi lúc commit | Tra cứu bằng idempotency key |
| Bước phụ lỗi sau savepoint | Chỉ phần sau savepoint bị rollback nếu nghiệp vụ cho phép |
| Rollback toàn transaction | Mọi thay đổi database chưa commit đều không còn |

### 19.1. Test bất biến, không chỉ test một hàng

Sau mỗi tình huống, kiểm tra:

- Số dư mỗi tài khoản không âm.
- Tổng số dư thay đổi đúng theo phí/quy tắc nghiệp vụ.
- Số hàng `transfers` tương ứng yêu cầu đã commit.
- Không có transfer trùng `request_id`.
- Không có bản ghi outbox nếu transaction chính rollback.
- Trạng thái giao dịch và số dư không mâu thuẫn.

### 19.2. Test lỗi ở giữa giao dịch

Một cách đơn giản trong môi trường test là cố ý tạo lỗi constraint sau bước trừ tiền, rồi kiểm tra số dư nguồn vẫn như ban đầu. Không dùng cách cố ý làm lỗi trên tài khoản production thật.

### 19.3. Test concurrency

Chạy hai transaction trên hai connection riêng, cùng cố rút tiền từ một tài khoản. Kiểm tra kết quả cuối cùng theo bất biến; không chỉ kiểm tra từng request có nhận HTTP 200. Cần quan sát lock wait, SQLSTATE, retry và trạng thái idempotency.

## 20. Những lỗi thường gặp khi quản lý ranh giới transaction

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi câu lệnh autocommit riêng trong nghiệp vụ nhiều bước | Một phần nghiệp vụ có thể commit, phần còn lại thất bại | Dùng transaction tường minh |
| BEGIN trên connection A, UPDATE trên B | Các câu không cùng transaction | Dùng một connection/client xuyên suốt |
| Quên COMMIT/ROLLBACK | Transaction treo, giữ kết nối/khóa | Dùng context manager hoặc try/catch/finally |
| Bắt exception nhưng tiếp tục query trong transaction aborted | Nhận lỗi “current transaction is aborted” | Rollback hoặc rollback to savepoint |
| Gọi ROLLBACK sau COMMIT để mong hủy dữ liệu | Không thể hoàn tác transaction đã commit | Tạo transaction bù theo nghiệp vụ |
| Dùng BEGIN lồng nhau như nested transaction | Không có ranh giới độc lập như mong đợi | Dùng SAVEPOINT |
| Giữ transaction khi gọi HTTP/email | Khóa và connection bị giữ lâu; rollback không thu hồi side effect | Commit/outbox rồi xử lý ngoài |
| Chỉ đọc số dư rồi tính ở ứng dụng, không khóa/điều kiện | Race condition, mất cập nhật | Atomic UPDATE, row lock hoặc isolation phù hợp |
| Retry riêng câu cuối sau serialization failure | Quyết định cũ dựa trên snapshot không hợp lệ | Retry toàn bộ transaction |
| Không có idempotency khi client retry | Ghi nhận giao dịch trùng | Request ID UNIQUE và kiểm tra payload |
| Coi COMMIT mất phản hồi là chắc chắn rollback | Có thể chạy lại giao dịch đã commit | Tra cứu idempotency key |
| Dùng sequence liên tục làm tiêu chí thành công | Hiểu sai khoảng trống do rollback | Chỉ yêu cầu tính duy nhất |
| Dùng timeout quá dài/không giới hạn | Tắc pool, lock wait kéo dài | Giới hạn statement/lock/transaction |
| Ghi event bên ngoài trước commit | Event có thể được phát dù transaction rollback | Outbox hoặc cơ chế phối hợp đáng tin cậy |

## 21. Bài tập tự luyện có đáp án

### Bài 1 — Định nghĩa ranh giới

Một nghiệp vụ tạo đơn gồm insert header, insert ba dòng hàng và cập nhật tồn kho. Nếu cả bốn bước phải cùng thành công, transaction bắt đầu và kết thúc ở đâu?

**Đáp án:** Bắt đầu trước bước ghi đầu tiên; thực hiện header, các dòng hàng và cập nhật tồn trên cùng connection; chỉ COMMIT sau khi mọi bước hợp lệ. Nếu bước bất kỳ thất bại, ROLLBACK toàn bộ.

### Bài 2 — Autocommit

Hai câu UPDATE chạy riêng với autocommit bật. Câu đầu thành công, câu thứ hai lỗi. Có thể giả định câu đầu được rollback không?

**Đáp án:** Không. Hai câu có thể đã được commit như hai transaction riêng. Muốn cùng nguyên tử phải mở transaction tường minh trước cả hai.

### Bài 3 — COMMIT và ROLLBACK

Sau khi COMMIT thành công, gọi ROLLBACK có hủy dữ liệu đã commit không?

**Đáp án:** Không. Muốn sửa lại phải tạo một transaction mới hoặc thao tác bù theo nghiệp vụ.

### Bài 4 — Lỗi constraint giữa transaction

Trong PostgreSQL, một INSERT vi phạm UNIQUE trong transaction. Ứng dụng có thể lập tức chạy SELECT tiếp theo mà không rollback không?

**Đáp án:** Không theo cách bình thường; transaction đã ở trạng thái aborted. Phải ROLLBACK toàn bộ hoặc ROLLBACK TO SAVEPOINT đã tạo trước lỗi.

### Bài 5 — Chuyển tiền thiếu số dư

Nguồn có 100.000, ứng dụng yêu cầu chuyển 150.000. Câu UPDATE có điều kiện `balance >= amount` trả 0 hàng. Cần làm gì?

**Đáp án:** Không cộng tài khoản nhận và không ghi transfer. Rollback transaction, trả lỗi nghiệp vụ “không đủ số dư”.

### Bài 6 — Savepoint

Một transaction có ba bước bắt buộc và một bước ghi chú tùy chọn. Bước ghi chú lỗi nhưng ba bước chính hợp lệ. Cơ chế nào có thể hoàn tác riêng bước tùy chọn?

**Đáp án:** Đặt SAVEPOINT trước bước tùy chọn, khi lỗi thì ROLLBACK TO SAVEPOINT, RELEASE SAVEPOINT và tiếp tục nếu nghiệp vụ cho phép. Cuối cùng vẫn COMMIT transaction ngoài.

### Bài 7 — Nested BEGIN

PostgreSQL có cho hai lệnh BEGIN lồng nhau tạo hai transaction độc lập, mỗi cái commit riêng không?

**Đáp án:** Không. Dùng SAVEPOINT để đánh dấu và hoàn tác từng phần trong transaction ngoài.

### Bài 8 — Connection pool

Ứng dụng gửi BEGIN qua `pool.query`, UPDATE qua `pool.query`, rồi COMMIT qua `pool.query`. Điều gì sai?

**Đáp án:** Mỗi lời gọi có thể dùng connection khác nhau. Các câu không được bảo đảm cùng transaction. Phải lấy một client và dùng nó cho toàn bộ chuỗi.

### Bài 9 — Atomicity và isolation

Transaction chuyển tiền có BEGIN/COMMIT đầy đủ. Điều đó có bảo đảm hai request rút tiền đồng thời không thể cùng tiêu một số dư không?

**Đáp án:** Không tự động. Cần cơ chế bảo vệ đồng thời như UPDATE có điều kiện, row lock hoặc mức isolation phù hợp.

### Bài 10 — Deadlock

T1 khóa tài khoản 101 rồi 202; T2 khóa 202 rồi 101. Vì sao có thể deadlock và giảm nguy cơ bằng cách nào?

**Đáp án:** Mỗi transaction giữ một khóa mà transaction kia cần, tạo vòng chờ. Quy ước mọi luồng khóa theo account_id tăng dần giúp giảm loại deadlock này; vẫn cần xử lý retry.

### Bài 11 — Serialization failure

Transaction SERIALIZABLE bị SQLSTATE 40001. Có nên chỉ chạy lại câu UPDATE cuối cùng?

**Đáp án:** Không. Toàn bộ transaction và các quyết định dựa trên snapshot trước phải được thực hiện lại từ đầu trong transaction mới.

### Bài 12 — Rollback và email

Transaction ghi đơn, gửi email, rồi rollback. Email có bị thu hồi không?

**Đáp án:** Không. Email là side effect bên ngoài database. Ghi sự kiện outbox trong transaction, commit rồi worker gửi email; worker phải hỗ trợ retry/idempotency.

### Bài 13 — Sequence

Một transaction lấy nextval rồi rollback. Lần tiếp theo có thể nhận ID lớn hơn không?

**Đáp án:** Có. PostgreSQL sequence không rollback giá trị nextval đã cấp. Khoảng trống là bình thường; sequence chủ yếu cấp giá trị định danh duy nhất, không bảo đảm liên tục.

### Bài 14 — Mất kết nối khi COMMIT

Ứng dụng không nhận phản hồi sau khi gửi COMMIT. Có thể chắc chắn giao dịch thất bại không?

**Đáp án:** Không. Database có thể đã commit nhưng phản hồi bị mất. Tra cứu bằng request_id/idempotency key trước khi quyết định retry.

### Bài 15 — Transaction dài

Ứng dụng mở transaction rồi gọi dịch vụ thanh toán bên ngoài trong 30 giây trước khi commit. Rủi ro gì?

**Đáp án:** Giữ connection/khóa/snapshot lâu, gây contention và timeout. Rollback không hoàn tác giao dịch đã thực hiện ở dịch vụ ngoài. Nên thiết kế trạng thái nghiệp vụ, outbox/saga hoặc quy trình phối hợp phù hợp.

### Bài 16 — Hai tài khoản cùng ID

Nếu from_account_id bằng to_account_id, điều gì cần làm?

**Đáp án:** Từ chối trước khi cập nhật và có CHECK bảo vệ ở bảng transfer. Không coi việc trừ rồi cộng lại cùng tài khoản là một giao dịch chuyển tiền hợp lệ.

### Bài 17 — Tại sao ghi lịch sử trong transaction?

Nếu cập nhật số dư commit nhưng ghi lịch sử ở một câu autocommit sau đó thất bại, vấn đề là gì?

**Đáp án:** Số dư và sổ lịch sử không còn nhất quán. Nếu lịch sử là phần bắt buộc của nghiệp vụ, phải ghi trong cùng transaction.

### Bài 18 — Idempotency và UNIQUE

Hai request cùng request_id chạy đồng thời. Chỉ kiểm tra “đã tồn tại chưa” trong code có đủ không?

**Đáp án:** Không, vì cả hai có thể cùng kiểm tra chưa tồn tại trước khi insert. Ràng buộc UNIQUE ở database là lớp đồng bộ cuối cùng; ứng dụng xử lý conflict và so sánh payload.

## 22. Checklist thiết kế và review transaction

1. **Đơn vị nghiệp vụ nào cần cùng thành công hoặc thất bại?**
2. Transaction bắt đầu ngay trước nhóm thao tác database cần nguyên tử chưa?
3. Mọi câu SQL có chạy trên **cùng connection/client/session** không?
4. Có đường nào vô tình autocommit một bước giữa nghiệp vụ nhiều bước không?
5. Mọi nhánh thành công có COMMIT, mọi nhánh lỗi có ROLLBACK không?
6. Có bắt exception rồi tiếp tục query khi PostgreSQL transaction đang aborted không?
7. Có constraint PK/FK/UNIQUE/CHECK bảo vệ bất biến không?
8. Các câu UPDATE có kiểm tra số hàng tác động và điều kiện nghiệp vụ không?
9. Có đọc rồi ghi dữ liệu trong môi trường đồng thời mà thiếu khóa/điều kiện/isolation phù hợp không?
10. Có quy ước thứ tự khóa để giảm deadlock không?
11. Có xử lý SQLSTATE 40001/40P01 bằng retry toàn bộ transaction có giới hạn không?
12. Có idempotency key khi client hoặc worker có thể gửi lại yêu cầu không?
13. Nếu COMMIT mất phản hồi, ứng dụng có thể xác minh kết quả bằng cách nào?
14. Có gọi HTTP, email, filesystem hoặc broker bên trong transaction không?
15. Nếu cần phát sự kiện, đã xem xét outbox và xử lý lặp chưa?
16. Transaction có giữ connection/khóa lâu không? Có timeout phù hợp không?
17. Savepoint có thật sự cần thiết và chỉ dùng cho phần nghiệp vụ được phép bỏ qua không?
18. Có hiểu driver đang bật autocommit hay không?
19. Có test thành công, lỗi giữa chừng, constraint, concurrency và rollback không?
20. Log có đủ để điều tra nhưng không lộ thông tin nhạy cảm không?

## 23. Ghi nhớ cốt lõi

**Transaction xác định ranh giới của một đơn vị công việc database.** Bắt đầu bằng `BEGIN` hoặc API transaction của driver, thực hiện các thao tác liên quan trên **cùng kết nối**, rồi `COMMIT` khi mọi điều kiện đạt hoặc `ROLLBACK` khi không thể hoàn thành. Nếu cần hoàn tác một phần có kiểm soát, dùng `SAVEPOINT`; nó không phải transaction độc lập.

Hãy nhớ những giới hạn quan trọng:

- **Autocommit** thường biến mỗi statement thành một transaction riêng; nghiệp vụ nhiều bước cần ranh giới tường minh.
- **Atomicity** không tự giải quyết **isolation**; truy cập đồng thời cần khóa, điều kiện cập nhật hoặc mức cô lập phù hợp.
- Sau lỗi trong PostgreSQL, transaction có thể bị đánh dấu aborted; cần rollback hoặc rollback tới savepoint.
- **Rollback không hủy** email, HTTP request, file hoặc message đã phát bên ngoài database.
- Lỗi mạng khi COMMIT có thể làm kết quả không xác định từ góc nhìn client; idempotency key và tra cứu kết quả giúp xử lý retry.
- Transaction nên ngắn, dùng đúng connection, có ràng buộc dữ liệu và được kiểm thử cả đường thành công lẫn thất bại.

Trong **DATABASE_FUNDAMENTALS**, hiểu ranh giới transaction là nền tảng để học sâu hơn về ACID, isolation level, khóa, deadlock, truy cập đồng thời, SQL, kết nối ứng dụng và vận hành hệ quản trị cơ sở dữ liệu. Một giao dịch tốt phải **đúng ở mọi bước, có kết quả xác định và phục hồi được khi lỗi xảy ra**.
