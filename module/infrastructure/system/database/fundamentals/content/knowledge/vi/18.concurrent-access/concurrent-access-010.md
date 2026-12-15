# Bài thực nghiệm hai phiên làm việc để quan sát dữ liệu đồng thời

> **Chương:** Truy cập đồng thời  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành dữ liệu.  
> **Môi trường thực hành:** PostgreSQL với hai phiên kết nối độc lập (Session A và Session B).

Khi hai người dùng cùng xem và sửa dữ liệu, database phải quyết định mỗi giao dịch được nhìn thấy dữ liệu ở thời điểm nào, thao tác nào phải chờ và khi nào một giao dịch cần thất bại để giữ tính đúng. Những hiện tượng này khó hiểu nếu chỉ đọc một câu SQL đơn lẻ. Cách học trực quan là mở **hai phiên database độc lập**, thực hiện câu lệnh xen kẽ và quan sát kết quả sau từng bước.

Bài này là một **phòng thực nghiệm có hướng dẫn**. Bạn sẽ quan sát dữ liệu chưa commit, lần đọc thay đổi giữa hai câu SELECT, phantom row, lost update, khóa hàng, deadlock và write skew. Mỗi thí nghiệm đều nêu rõ câu lệnh của Session A, Session B, thời điểm chuyển phiên và kết quả mong đợi.

**Điều quan trọng:** Hãy thực hiện từng bước đúng thứ tự và không chạy toàn bộ câu lệnh của một phiên trong một lần. Các điểm dừng giữa hai phiên chính là phần cốt lõi của bài học.

## 1. Mục tiêu học tập

Sau khi hoàn thành phòng thực nghiệm, bạn có thể:

1. Mở hai session database độc lập và nhận biết session nào đang giữ transaction/lock.
2. Quan sát vì sao PostgreSQL không cho session đọc dữ liệu chưa commit của session khác.
3. So sánh kết quả đọc ở mức `READ COMMITTED` và `REPEATABLE READ`.
4. Nhận diện **non-repeatable read**, **phantom read**, **lost update** và **write skew**.
5. Quan sát khóa hàng bằng `SELECT ... FOR UPDATE` và hiểu một câu UPDATE có thể phải chờ.
6. Tạo deadlock có kiểm soát, đọc lỗi SQLSTATE `40P01` và phục hồi session.
7. Quan sát vì sao `SERIALIZABLE` có thể hủy một transaction với SQLSTATE `40001`.
8. Chọn mức cô lập và chiến lược cập nhật phù hợp với bất biến nghiệp vụ.
9. Biết khi nào dùng atomic UPDATE, khóa hàng, version hoặc retry toàn bộ transaction.
10. Đọc thông tin cơ bản từ `pg_stat_activity` và `pg_blocking_pids`.

## 2. Chuẩn bị hai phiên làm việc độc lập

Bạn cần một PostgreSQL database thực hành và **hai kết nối riêng biệt**:

- **Session A:** cửa sổ terminal/psql thứ nhất, hoặc một query tool đã mở connection thứ nhất.
- **Session B:** cửa sổ terminal/psql thứ hai, hoặc query tool mở connection thứ hai.

Có thể dùng hai terminal:

```bash
psql "postgresql://user:password@localhost:5432/lab_database"
```

Chạy lệnh trên hai terminal độc lập để tạo hai session. Thay thông tin kết nối bằng môi trường thực hành của bạn. Nếu dùng GUI, hãy xác nhận mỗi query tab thực sự dùng **một connection riêng**, không chỉ là hai tab chia sẻ cùng một session.

Một thí nghiệm luôn có ba vai trò: Session A giữ transaction đang quan sát, Session B tạo thay đổi độc lập, PostgreSQL quyết định snapshot/khóa và kết quả mỗi phiên được phép nhìn thấy.

```mermaid
sequenceDiagram
    participant A as Session A
    participant B as Session B
    participant DB as PostgreSQL
    A->>DB: BEGIN READ COMMITTED
    A->>DB: SELECT balance
    DB-->>A: 1000
    B->>DB: UPDATE balance = 850
    B->>DB: COMMIT
    A->>DB: SELECT balance lần hai
    DB-->>A: 850
    A->>DB: COMMIT
```

### 2.1. Xác định PID của từng session

Chạy trong Session A:

```sql
SELECT pg_backend_pid() AS session_a_pid;
```

Chạy trong Session B:

```sql
SELECT pg_backend_pid() AS session_b_pid;
```

Hai PID phải khác nhau. Ghi lại để dễ nhận biết khi xem lock hoặc truy vấn đang chờ.

### 2.2. Quy tắc an toàn cho phòng lab

- Chỉ chạy script trong **database thực hành riêng**. Script khởi tạo có lệnh DROP bảng lab.
- Chỉ chạy phần setup một lần, sau đó làm từng thí nghiệm.
- Mỗi khi hướng dẫn nói “dừng ở đây”, giữ nguyên session và chuyển sang phiên còn lại.
- Không chạy câu lệnh đang được mô tả là **đang chờ** lần thứ hai.
- Nếu một transaction gặp lỗi, hãy đọc thông báo, rồi `ROLLBACK` trước khi tiếp tục session đó.
- Nếu lỡ đóng tab, kết nối có thể rollback transaction chưa commit khi session kết thúc; hãy mở session mới và kiểm tra lại trạng thái.
- Không áp dụng thí nghiệm deadlock, write skew hoặc câu lệnh DROP lên database production.

## 3. Tạo dữ liệu thực hành

Chạy phần setup **một lần** trong một phiên bất kỳ khi Session A và B chưa mở transaction.

### 3.1. Tạo các bảng lab

```sql
DROP TABLE IF EXISTS lab_on_call;
DROP TABLE IF EXISTS lab_reservations;
DROP TABLE IF EXISTS lab_stock;
DROP TABLE IF EXISTS lab_accounts;

CREATE TABLE lab_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance NUMERIC(12,0) NOT NULL
        CHECK (balance >= 0)
);

CREATE TABLE lab_stock (
    product_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    version INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE lab_reservations (
    reservation_id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL,
    reservation_date DATE NOT NULL,
    state TEXT NOT NULL
        CHECK (state IN ('confirmed', 'cancelled'))
);

CREATE TABLE lab_on_call (
    shift_id INTEGER NOT NULL,
    doctor_id INTEGER NOT NULL,
    on_call BOOLEAN NOT NULL,
    PRIMARY KEY (shift_id, doctor_id)
);
```

### 3.2. Nạp dữ liệu ban đầu

```sql
INSERT INTO lab_accounts(account_id, owner_name, balance)
VALUES
    (1, 'Lan', 1000),
    (2, 'Minh', 1000);

INSERT INTO lab_stock(product_id, quantity, version)
VALUES (10, 10, 0);

INSERT INTO lab_reservations
    (reservation_id, room_id, reservation_date, state)
VALUES
    (1, 101, DATE '2026-12-20', 'confirmed');

INSERT INTO lab_on_call(shift_id, doctor_id, on_call)
VALUES
    (1, 101, TRUE),
    (1, 102, TRUE);
```

Kiểm tra dữ liệu:

```sql
SELECT * FROM lab_accounts ORDER BY account_id;
SELECT * FROM lab_stock;
SELECT * FROM lab_reservations;
SELECT * FROM lab_on_call ORDER BY doctor_id;
```

Trạng thái mong đợi:

| Bảng | Dữ liệu ban đầu |
|---|---|
| `lab_accounts` | Tài khoản 1 = 1000; tài khoản 2 = 1000 |
| `lab_stock` | Sản phẩm 10 có số lượng 10, version 0 |
| `lab_reservations` | Phòng 101 ngày 20/12/2026 có 1 đặt chỗ confirmed |
| `lab_on_call` | Bác sĩ 101 và 102 đều đang trực |

### 3.3. Hàm kiểm tra trạng thái

Trong mỗi thí nghiệm, dùng truy vấn phù hợp để kiểm tra giá trị cuối. Ví dụ:

```sql
SELECT * FROM lab_accounts ORDER BY account_id;
SELECT * FROM lab_stock WHERE product_id = 10;
SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
SELECT * FROM lab_on_call
WHERE shift_id = 1
ORDER BY doctor_id;
```

Đừng dùng kết quả của một truy vấn trước khi commit làm bằng chứng cho dữ liệu đã được xác nhận. Mỗi session có thể nhìn snapshot khác nhau tùy mức cô lập.

## 4. Thí nghiệm 1 — Dữ liệu chưa commit có được session khác nhìn thấy?

**Câu hỏi:** Session A đã UPDATE nhưng chưa COMMIT. Session B có đọc được giá trị mới chưa?

PostgreSQL không cho dirty read. Mức `READ UNCOMMITTED` trong PostgreSQL được xử lý như `READ COMMITTED`.

### Bước 1 — Session A mở transaction và sửa số dư

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 900
WHERE account_id = 1;

SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;
```

Session A nhìn thấy **900** vì transaction của chính nó nhìn thấy thay đổi của mình. **Chưa commit. Giữ transaction A mở.**

### Bước 2 — Session B thử đọc ở READ UNCOMMITTED

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;
```

Kết quả mong đợi trong Session B: **1000**, không phải 900. PostgreSQL không để B nhìn thấy thay đổi chưa commit của A.

### Bước 3 — Session A hoàn tác

```sql
ROLLBACK;
```

### Bước 4 — Session B đọc lại

```sql
SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;

COMMIT;
```

Kết quả vẫn là **1000**.

### Quan sát và giải thích

- A nhìn thấy dữ liệu do chính A sửa trong transaction của A.
- B chỉ thấy phiên bản đã commit trước đó.
- Sau khi A rollback, giá trị 900 biến mất hoàn toàn.
- PostgreSQL xem `READ UNCOMMITTED` như `READ COMMITTED`; vì vậy không thể dùng mức này để quan sát dirty read trong PostgreSQL.

**Kết luận:** Không thể đọc bẩn (dirty read) trong PostgreSQL, kể cả khi khai báo `READ UNCOMMITTED`.

## 5. Thí nghiệm 2 — READ COMMITTED và non-repeatable read

**Câu hỏi:** Cùng một transaction A đọc một hàng hai lần. Nếu B commit một thay đổi giữa hai lần đọc, A có nhìn thấy giá trị mới không?

### Bước 1 — Session A đọc lần thứ nhất

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Kết quả: **1000**. Giữ transaction A mở.

### Bước 2 — Session B cập nhật và commit

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 850
WHERE account_id = 1;

COMMIT;
```

Bây giờ thay đổi 850 đã được commit.

### Bước 3 — Session A đọc lại cùng hàng

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Kết quả trong A: **850**.

### Bước 4 — Kết thúc Session A

```sql
COMMIT;
```

### Quan sát và giải thích

Ở `READ COMMITTED` của PostgreSQL, mỗi câu lệnh thông thường nhìn một snapshot mới được xác lập khi statement bắt đầu. Do đó:

- SELECT thứ nhất của A nhìn giá trị 1000.
- B commit giá trị 850.
- SELECT thứ hai của A nhìn giá trị 850.

Một transaction đã đọc cùng một hàng nhưng nhận hai giá trị khác nhau. Hiện tượng này được gọi là **non-repeatable read**.

### 5.1. Kiểm tra trạng thái

```sql
SELECT account_id, balance
FROM lab_accounts
WHERE account_id = 1;
```

Giá trị đã commit là **850**. Nếu muốn lặp lại thí nghiệm, reset về 1000 trước:

```sql
UPDATE lab_accounts SET balance = 1000 WHERE account_id = 1;
```

## 6. Thí nghiệm 3 — READ COMMITTED và phantom read

**Câu hỏi:** A truy vấn một tập hàng theo điều kiện. B thêm một hàng mới thỏa điều kiện và commit. Khi A chạy lại cùng truy vấn, số hàng có đổi không?

### Bước 1 — Session A đếm số đặt chỗ confirmed

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Kết quả: **1**. Giữ A mở.

### Bước 2 — Session B thêm một đặt chỗ cùng điều kiện

```sql
BEGIN;

INSERT INTO lab_reservations (
    reservation_id, room_id, reservation_date, state
)
VALUES (
    2, 101, DATE '2026-12-20', 'confirmed'
);

COMMIT;
```

### Bước 3 — Session A chạy lại truy vấn

```sql
SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Kết quả: **2**.

### Bước 4 — Kết thúc A

```sql
COMMIT;
```

### Quan sát và giải thích

Một hàng mới thỏa điều kiện truy vấn xuất hiện giữa hai lần đọc. Hàng mới này thường được gọi là **phantom row**; hiện tượng quan sát thấy tập kết quả thay đổi được gọi là **phantom read**.

Ở PostgreSQL `READ COMMITTED`, mỗi statement có snapshot riêng, nên A nhìn thấy hàng mới sau khi B commit.

### 6.1. Đặt lại dữ liệu

```sql
DELETE FROM lab_reservations
WHERE reservation_id = 2;
```

Chỉ chạy reset khi cả A và B đã kết thúc transaction.

## 7. Thí nghiệm 4 — REPEATABLE READ giữ snapshot ổn định

Bây giờ lặp lại ý tưởng của thí nghiệm non-repeatable read nhưng dùng `REPEATABLE READ`.

### Bước 1 — Đặt số dư về 1000

```sql
UPDATE lab_accounts
SET balance = 1000
WHERE account_id = 1;
```

### Bước 2 — Session A bắt đầu REPEATABLE READ và đọc

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Kết quả: **1000**. Lần đọc này thiết lập snapshot của transaction A trong PostgreSQL.

### Bước 3 — Session B cập nhật và commit

```sql
BEGIN;

UPDATE lab_accounts
SET balance = 850
WHERE account_id = 1;

COMMIT;
```

### Bước 4 — Session A đọc lại

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Kết quả vẫn là **1000** trong A, dù B đã commit 850.

### Bước 5 — A kết thúc

```sql
COMMIT;
```

Một truy vấn mới sau transaction sẽ nhìn giá trị mới:

```sql
SELECT balance
FROM lab_accounts
WHERE account_id = 1;
```

Kết quả: **850**.

### Quan sát và giải thích

PostgreSQL `REPEATABLE READ` dùng một snapshot ổn định cho các lần đọc trong transaction. Một thay đổi đã commit sau khi snapshot của A được thiết lập không xuất hiện trong các lần đọc tiếp theo của A.

Trong PostgreSQL, `REPEATABLE READ` cũng ngăn phantom read theo cách snapshot này: các hàng được chèn sau snapshot không xuất hiện trong các truy vấn tiếp theo của transaction.

**Chú ý:** Theo chuẩn SQL, cách mô tả mức REPEATABLE READ và phantom có thể khác giữa hệ quản trị. Ở bài này, kết luận cụ thể dựa trên hành vi PostgreSQL.

## 8. Thí nghiệm 5 — REPEATABLE READ và phantom row

Lặp lại thí nghiệm đặt chỗ ở `REPEATABLE READ`.

### Bước 1 — Đảm bảo chỉ còn một đặt chỗ

```sql
DELETE FROM lab_reservations WHERE reservation_id = 2;
```

### Bước 2 — Session A lấy snapshot và đếm

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Kết quả: **1**.

### Bước 3 — Session B thêm hàng và commit

```sql
BEGIN;

INSERT INTO lab_reservations (
    reservation_id, room_id, reservation_date, state
)
VALUES (2, 101, DATE '2026-12-20', 'confirmed');

COMMIT;
```

### Bước 4 — A đếm lại

```sql
SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Kết quả trong A vẫn là **1**.

### Bước 5 — A commit và kiểm tra mới

```sql
COMMIT;

SELECT COUNT(*) AS confirmed_count
FROM lab_reservations
WHERE room_id = 101
  AND reservation_date = DATE '2026-12-20'
  AND state = 'confirmed';
```

Kết quả sau transaction: **2**.

### Kết luận

Ở PostgreSQL `REPEATABLE READ`, A không thấy hàng mới được B commit sau snapshot. Nhưng điều đó **không có nghĩa mọi bất biến nghiệp vụ đều tự được bảo vệ**. Phần 12 sẽ quan sát write skew, một dạng bất thường vẫn có thể xảy ra ở mức này.

## 9. Thí nghiệm 6 — Lost update khi ứng dụng ghi giá trị cũ

**Câu hỏi:** Hai session cùng đọc số lượng 10. Mỗi session muốn bán một đơn vị. Nếu ứng dụng tự tính số lượng mới rồi ghi đè bằng con số cũ, kết quả ra sao?

Đây là một cách triển khai dễ mắc lỗi:

1. Đọc số lượng trong database.
2. Tính ở ứng dụng: `new_quantity = old_quantity - 1`.
3. Ghi giá trị tuyệt đối `new_quantity` trở lại.

### Bước 1 — Reset kho

```sql
UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;
```

### Bước 2 — Session A đọc số lượng

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT quantity
FROM lab_stock
WHERE product_id = 10;
```

A đọc **10** và tính trong ứng dụng: số mới = 9. Chưa UPDATE.

### Bước 3 — Session B cũng đọc số lượng

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT quantity
FROM lab_stock
WHERE product_id = 10;
```

B cũng đọc **10** và tính số mới = 9. Chưa UPDATE.

### Bước 4 — A ghi 9 và commit

```sql
UPDATE lab_stock
SET quantity = 9
WHERE product_id = 10;

COMMIT;
```

### Bước 5 — B ghi giá trị đã tính từ snapshot cũ

```sql
UPDATE lab_stock
SET quantity = 9
WHERE product_id = 10;

COMMIT;
```

### Bước 6 — Kiểm tra kết quả

```sql
SELECT quantity
FROM lab_stock
WHERE product_id = 10;
```

Kết quả là **9**. Nhưng hai đơn vị đã được bán theo hai yêu cầu độc lập; nếu cả hai đều được chấp nhận, số lượng đúng phải là **8**. Lần ghi của B đã ghi đè thay đổi A. Đây là **lost update** theo cách cập nhật giá trị tuyệt đối dựa trên dữ liệu cũ.

### 9.1. Cách sửa 1 — Atomic UPDATE

Reset:

```sql
UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;
```

Cả A và B dùng câu lệnh cập nhật theo giá trị hiện tại trong database:

```sql
UPDATE lab_stock
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 10
  AND quantity >= 1
RETURNING quantity, version;
```

Thực hiện hai lần cập nhật, mỗi session commit transaction của mình. PostgreSQL sẽ khóa hàng khi cập nhật; ở `READ COMMITTED`, nếu một UPDATE phải chờ transaction khác, điều kiện được đánh giá lại trên phiên bản hàng thích hợp sau khi chờ.

Kết quả sau hai lần cập nhật thành công: **quantity = 8**, **version = 2**.

### 9.2. Cách sửa 2 — Optimistic concurrency với version

Nếu ứng dụng phải đọc rồi tính ở ngoài database, hãy gửi kèm version đã đọc:

```sql
UPDATE lab_stock
SET quantity = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING quantity, version;
```

Trong PostgreSQL, `$1`, `$2`, `$3` là tham số của driver. Nếu version đã đổi, UPDATE tác động **0 hàng**. Ứng dụng biết dữ liệu đã thay đổi và phải đọc lại/tính lại hoặc báo xung đột.

**Không retry mù** với cùng giá trị cũ; phải lấy trạng thái mới rồi tính lại.

## 10. Thí nghiệm 7 — Quan sát khóa hàng và câu UPDATE đang chờ

**Câu hỏi:** Khi A giữ khóa hàng, B cập nhật cùng hàng sẽ xảy ra điều gì?

### Bước 1 — Reset kho

```sql
UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;
```

### Bước 2 — A khóa hàng

Session A:

```sql
BEGIN;

SELECT product_id, quantity
FROM lab_stock
WHERE product_id = 10
FOR UPDATE;
```

A giữ khóa hàng tới khi transaction kết thúc.

### Bước 3 — B thử cập nhật

Session B:

```sql
BEGIN;

UPDATE lab_stock
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 10
  AND quantity >= 1
RETURNING quantity, version;
```

B có thể **bị chờ** vì A đang giữ khóa hàng. Đừng gửi lại lệnh UPDATE nhiều lần; giữ B ở trạng thái chờ.

### Bước 4 — A cập nhật và commit

Session A:

```sql
UPDATE lab_stock
SET quantity = quantity - 1,
    version = version + 1
WHERE product_id = 10
RETURNING quantity, version;

COMMIT;
```

### Bước 5 — Quan sát B tiếp tục

Sau khi A commit, B được tiếp tục. PostgreSQL `READ COMMITTED` áp dụng điều kiện UPDATE trên phiên bản hàng mới nhất thích hợp. Vì câu lệnh của B là `quantity = quantity - 1`, B trừ tiếp từ 9 thành 8.

Nếu B nhận được một hàng trả về, hãy commit:

```sql
COMMIT;
```

Kiểm tra:

```sql
SELECT quantity, version
FROM lab_stock
WHERE product_id = 10;
```

Kết quả: quantity **8**, version **2**.

### 10.1. Theo dõi session đang chờ

Trong một session thứ ba (hoặc A sau khi đã hoàn tất), có thể xem trạng thái hoạt động:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocked_by,
    LEFT(query, 120) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY pid;
```

Nếu có quyền quan sát các session liên quan, cột `blocked_by` giúp tìm PID đang chặn một backend. Quyền hiển thị thông tin truy vấn của session khác phụ thuộc role và cấu hình PostgreSQL.

## 11. Thí nghiệm 8 — Deadlock khi khóa theo thứ tự ngược nhau

**Câu hỏi:** Điều gì xảy ra nếu A khóa hàng 1 rồi đợi hàng 2, trong khi B khóa hàng 2 rồi đợi hàng 1?

Đảm bảo không còn transaction nào đang giữ khóa `lab_accounts`.

### Bước 1 — A khóa tài khoản 1

Session A:

```sql
BEGIN;

SELECT *
FROM lab_accounts
WHERE account_id = 1
FOR UPDATE;
```

### Bước 2 — B khóa tài khoản 2

Session B:

```sql
BEGIN;

SELECT *
FROM lab_accounts
WHERE account_id = 2
FOR UPDATE;
```

### Bước 3 — A yêu cầu tài khoản 2

Session A:

```sql
SELECT *
FROM lab_accounts
WHERE account_id = 2
FOR UPDATE;
```

A bị chờ vì B giữ khóa hàng 2. Giữ A ở trạng thái chờ.

### Bước 4 — B yêu cầu tài khoản 1

Session B:

```sql
SELECT *
FROM lab_accounts
WHERE account_id = 1
FOR UPDATE;
```

Lúc này có vòng chờ:

- A giữ khóa 1, chờ khóa 2.
- B giữ khóa 2, chờ khóa 1.

PostgreSQL phát hiện deadlock và hủy một transaction để giải phóng vòng chờ. Session bị chọn làm nạn nhân nhận lỗi SQLSTATE **`40P01` (deadlock_detected)**. Transaction của session đó bị aborted.

### Bước 5 — Phục hồi

Trong session nhận lỗi:

```sql
ROLLBACK;
```

Session còn lại sẽ được giải phóng khỏi trạng thái chờ khi khóa của transaction bị hủy được nhả. Sau khi câu SELECT của session còn lại hoàn tất, kết thúc nó:

```sql
COMMIT;
```

Nếu client GUI/driver tự đánh dấu transaction lỗi, hãy rollback đúng session trước khi dùng lại connection.

### 11.1. Vì sao thứ tự khóa quan trọng?

Nếu mọi luồng chuyển tiền luôn khóa các tài khoản theo thứ tự tăng dần account ID, A→B và B→A đều cố khóa cùng thứ tự. Điều này giảm khả năng hình thành vòng chờ do hai tài khoản.

Deadlock không phải lúc nào cũng là lỗi logic dữ liệu; đó là một tình huống đồng thời mà ứng dụng cần nhận diện, rollback và **retry toàn bộ transaction** nếu nghiệp vụ cho phép.

## 12. Thí nghiệm 9 — Write skew ở REPEATABLE READ

Các thí nghiệm trước tập trung vào cùng một hàng. Nhưng có một kiểu bất thường tinh vi hơn: hai transaction đọc cùng một quy tắc tổng thể, sau đó cập nhật **hai hàng khác nhau**, khiến bất biến chung bị phá vỡ.

**Bài toán:** Mỗi ca trực phải có ít nhất một bác sĩ đang trực. Ban đầu có hai bác sĩ cùng trực. A và B mỗi bên đọc thấy có hai người, rồi mỗi bên cho một bác sĩ nghỉ. Nếu cả hai cùng commit, ca trực không còn ai trực.

### 12.1. Xác định bất biến nghiệp vụ

Với mỗi `shift_id`:

\[
\text{COUNT(doctors where on\_call = TRUE)} \geq 1
\]

Bảng `lab_on_call` có hai hàng độc lập:

| shift_id | doctor_id | on_call |
|---:|---:|---|
| 1 | 101 | TRUE |
| 1 | 102 | TRUE |

Constraint trên từng hàng không thể tự bảo đảm tổng số bác sĩ đang trực luôn lớn hơn hoặc bằng 1. Đây là bất biến **liên hàng**.

### 12.2. Session A đọc dưới REPEATABLE READ

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Kết quả: **2**.

### 12.3. Session B cũng đọc dưới REPEATABLE READ

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Kết quả: **2**.

### 12.4. A cho bác sĩ 101 nghỉ

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1
  AND doctor_id = 101;
```

Chưa commit.

### 12.5. B cho bác sĩ 102 nghỉ

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1
  AND doctor_id = 102;
```

B cập nhật một hàng khác với A, nên hai UPDATE không trực tiếp tranh chấp cùng một row. Chưa commit.

### 12.6. Cả hai commit

Session A:

```sql
COMMIT;
```

Session B:

```sql
COMMIT;
```

Ở PostgreSQL `REPEATABLE READ`, cả hai transaction có thể commit vì mỗi bên cập nhật một hàng riêng và dùng snapshot cũ. Kiểm tra:

```sql
SELECT *
FROM lab_on_call
WHERE shift_id = 1
ORDER BY doctor_id;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Kết quả: **0 bác sĩ đang trực**. Bất biến nghiệp vụ đã bị phá vỡ. Đây là ví dụ **write skew**, một dạng serialization anomaly.

## 13. Thí nghiệm 10 — SERIALIZABLE phát hiện write skew

Bây giờ đặt lại hai bác sĩ đang trực và lặp lại cùng lịch thao tác, nhưng dùng `SERIALIZABLE`.

### Bước 1 — Reset dữ liệu

```sql
UPDATE lab_on_call
SET on_call = TRUE
WHERE shift_id = 1;
```

### Bước 2 — A bắt đầu SERIALIZABLE và đọc

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

A thấy 2.

### Bước 3 — B bắt đầu SERIALIZABLE và đọc

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

B cũng thấy 2.

### Bước 4 — Cập nhật hai hàng khác nhau

A:

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1 AND doctor_id = 101;
```

B:

```sql
UPDATE lab_on_call
SET on_call = FALSE
WHERE shift_id = 1 AND doctor_id = 102;
```

### Bước 5 — Thử commit A rồi B

A:

```sql
COMMIT;
```

B:

```sql
COMMIT;
```

Một trong các transaction sẽ bị PostgreSQL từ chối để ngăn kết quả không tuần tự hóa được. Lỗi thường là **SQLSTATE `40001` (serialization_failure)**; nó có thể xuất hiện khi thực thi câu lệnh hoặc lúc commit tùy lịch thực thi.

Nếu B nhận lỗi, B phải:

```sql
ROLLBACK;
```

Nếu A là transaction bị từ chối thì xử lý tương tự ở A. **Không giả định session nào luôn là nạn nhân**.

### 13.1. Kiểm tra bất biến sau thí nghiệm

```sql
SELECT COUNT(*) AS on_call_count
FROM lab_on_call
WHERE shift_id = 1
  AND on_call = TRUE;
```

Kết quả phải là **1**, không phải 0. Một transaction được commit, transaction còn lại thất bại và cần đọc lại dữ liệu rồi quyết định lại.

### 13.2. Ý nghĩa của SERIALIZABLE

Mức SERIALIZABLE cố gắng đảm bảo kết quả tương đương một thứ tự tuần tự của các transaction. Để làm điều đó, PostgreSQL có thể **hủy transaction** khi phát hiện xung đột nguy hiểm. Ứng dụng phải có cơ chế retry toàn bộ transaction có giới hạn.

SERIALIZABLE không có nghĩa mọi transaction đều được chạy lần lượt từ đầu đến cuối; hệ quản trị có thể thực thi đồng thời và từ chối một transaction để bảo đảm tính tương đương tuần tự.

## 14. Tổng hợp các hiện tượng đã quan sát

| Hiện tượng | Thí nghiệm | Quan sát trong PostgreSQL |
|---|---|---|
| Dirty read | 1 | Không xảy ra; READ UNCOMMITTED được xử lý như READ COMMITTED |
| Non-repeatable read | 2 và 4 | Có ở READ COMMITTED; không thấy thay đổi trong snapshot REPEATABLE READ |
| Phantom read | 3 và 5 | Có ở READ COMMITTED; snapshot REPEATABLE READ không thấy hàng mới |
| Lost update | 6 | Có thể xảy ra khi ứng dụng ghi đè giá trị tuyệt đối đã đọc cũ |
| Row lock/wait | 7 | UPDATE/SELECT FOR UPDATE của session khác có thể chờ khóa |
| Deadlock | 8 | PostgreSQL hủy một transaction, thường với SQLSTATE 40P01 |
| Write skew | 9 | Có thể xảy ra ở REPEATABLE READ khi cập nhật các hàng khác nhau |
| Serialization failure | 10 | SERIALIZABLE từ chối một transaction, thường SQLSTATE 40001 |

**Đừng gộp các hiện tượng này thành một khái niệm chung “race condition”.** Mỗi hiện tượng có điều kiện xuất hiện và biện pháp xử lý khác nhau.

## 15. Chọn chiến lược bảo vệ theo nghiệp vụ

| Nhu cầu | Chiến lược thường phù hợp |
|---|---|
| Trừ tồn kho, không cho số lượng âm | Atomic UPDATE có điều kiện và CHECK |
| Đọc rồi sửa một hàng cụ thể | SELECT FOR UPDATE hoặc optimistic version |
| Ngăn ghi đè dữ liệu cũ | Version column/compare-and-swap hoặc logic cập nhật nguyên tử |
| Bảo vệ bất biến liên quan nhiều hàng | SERIALIZABLE, khóa một hàng đại diện hoặc thiết kế constraint/model phù hợp |
| Nhiều transaction có thể khóa cùng nhóm hàng | Thứ tự khóa nhất quán, transaction ngắn |
| Xử lý deadlock | Nhận SQLSTATE, rollback và retry toàn bộ transaction có giới hạn |
| Xử lý serialization failure | Retry toàn bộ transaction, đọc lại snapshot mới |
| Chỉ cần đọc dữ liệu ổn định trong báo cáo | REPEATABLE READ tùy yêu cầu snapshot |
| Cần đọc mới ở từng statement | READ COMMITTED |

Không có mức isolation “tốt nhất” cho mọi nghiệp vụ. Cần xác định **bất biến nào phải giữ**, sau đó chọn cơ chế đủ mạnh và đo chi phí.

## 16. Đọc trạng thái chờ và khóa trong PostgreSQL

Khi một statement bị chờ, có thể xem session đang hoạt động:

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocked_by,
    LEFT(query, 160) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
```

Các cột hữu ích:

- `pid`: ID của backend/session.
- `state`: trạng thái, ví dụ active hoặc idle in transaction.
- `xact_start`: thời điểm transaction bắt đầu.
- `wait_event_type`/`wait_event`: loại và tên sự kiện đang chờ.
- `pg_blocking_pids(pid)`: các backend đang chặn PID được hỏi.
- `query_text`: truy vấn gần nhất/đang chạy, tùy trạng thái.

Thông tin truy vấn của session khác có thể bị giới hạn theo role/quyền. Không cấp quyền quản trị rộng chỉ để hiển thị dashboard; dùng role giám sát phù hợp.

### 16.1. Phân biệt lock wait với query chạy lâu

Một truy vấn mất 10 giây không nhất thiết đang chờ khóa. Nó có thể quét nhiều hàng, sort, đọc disk hoặc thực hiện tính toán. Xem `wait_event_type`, plan và thống kê hệ thống để phân biệt.

### 16.2. Idle in transaction

Session ở trạng thái `idle in transaction` nghĩa là transaction vẫn mở nhưng hiện không chạy statement. Nó có thể tiếp tục giữ khóa hoặc snapshot. Nếu một bài lab bị quên kết thúc transaction, hãy commit/rollback trước khi làm thí nghiệm tiếp.

## 17. Quy trình reset giữa các thí nghiệm

Để các kết quả không ảnh hưởng lẫn nhau, chỉ reset khi **mọi transaction ở A và B đã kết thúc**.

```sql
UPDATE lab_accounts
SET balance = CASE account_id
    WHEN 1 THEN 1000
    WHEN 2 THEN 1000
    ELSE balance
END
WHERE account_id IN (1, 2);

UPDATE lab_stock
SET quantity = 10, version = 0
WHERE product_id = 10;

DELETE FROM lab_reservations
WHERE reservation_id <> 1;

UPDATE lab_on_call
SET on_call = TRUE
WHERE shift_id = 1;
```

Kiểm tra:

```sql
SELECT * FROM lab_accounts ORDER BY account_id;
SELECT * FROM lab_stock;
SELECT * FROM lab_reservations ORDER BY reservation_id;
SELECT * FROM lab_on_call ORDER BY doctor_id;
```

Kết quả phải quay về trạng thái ban đầu ở phần 3. Nếu một session vẫn giữ transaction, lệnh reset có thể bị chờ hoặc không nhìn thấy trạng thái như mong đợi.

## 18. Những lỗi thường gặp khi thực hiện lab

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng hai tab nhưng cùng connection | Không có hai session độc lập | Kiểm tra PID backend khác nhau |
| Chạy cả A và B một mạch | Không còn điểm xen kẽ để quan sát | Dừng đúng bước, chuyển phiên |
| Quên COMMIT/ROLLBACK | Transaction và khóa vẫn tồn tại | Kết thúc mỗi thí nghiệm rõ ràng |
| Mong PostgreSQL READ UNCOMMITTED đọc bẩn | PostgreSQL xử lý như READ COMMITTED | Dùng thí nghiệm để quan sát việc không có dirty read |
| Nhầm READ COMMITTED với snapshot toàn transaction | Mỗi statement có snapshot mới | So sánh hai SELECT trong cùng transaction |
| Nhầm REPEATABLE READ PostgreSQL với mọi DBMS | Hành vi cụ thể tùy hệ quản trị | Ghi rõ kết quả theo PostgreSQL |
| Ghi giá trị tuyệt đối đã đọc cũ | Có thể mất cập nhật | Atomic UPDATE hoặc optimistic version |
| Nghĩ FOR UPDATE khóa mọi hàng thỏa predicate vĩnh viễn | Khóa hàng và phạm vi predicate khác nhau | Hiểu đúng loại khóa và isolation |
| Sau deadlock không rollback session bị lỗi | Transaction có thể aborted | ROLLBACK rồi mới dùng lại |
| Retry riêng statement cuối sau 40001 | Các quyết định cũ đã dựa trên snapshot không hợp lệ | Retry toàn bộ transaction |
| Cho rằng SERIALIZABLE không bao giờ lỗi | DB có thể hủy transaction để giữ tính tuần tự | Xử lý retry có giới hạn |
| Chạy reset khi A/B còn transaction | Có thể bị chờ hoặc dữ liệu không như mong đợi | Kết thúc mọi transaction trước |

## 19. Bài tập tự luyện có đáp án

### Bài 1 — Hai session có thật sự độc lập?

Session A và B cùng chạy `SELECT pg_backend_pid()`. Hai kết quả giống nhau. Có thể quan sát concurrency bằng hai cửa sổ này không?

**Đáp án:** Không. Hai cửa sổ đang dùng cùng backend/session. Cần mở hai connection riêng và xác nhận PID khác nhau.

### Bài 2 — Dirty read

A update balance từ 1000 xuống 900 nhưng chưa commit. B dùng READ UNCOMMITTED trong PostgreSQL. B nhìn thấy giá trị nào?

**Đáp án:** 1000. PostgreSQL xử lý READ UNCOMMITTED như READ COMMITTED nên không cho B đọc giá trị chưa commit.

### Bài 3 — Non-repeatable read

A ở READ COMMITTED đọc 1000. B cập nhật và commit 850. A đọc lại cùng hàng. Kết quả?

**Đáp án:** 850 vì mỗi statement ở READ COMMITTED có snapshot mới.

### Bài 4 — Snapshot ổn định

Lặp lại bài 3 ở REPEATABLE READ PostgreSQL. A đọc lần hai thấy gì?

**Đáp án:** Vẫn 1000 trong transaction A. Sau khi A commit, truy vấn mới có thể thấy 850.

### Bài 5 — Phantom row

A đếm một đặt chỗ theo điều kiện và nhận 1. B insert một hàng mới thỏa điều kiện rồi commit. A chạy lại ở READ COMMITTED nhận bao nhiêu?

**Đáp án:** 2. Hàng mới là phantom đối với truy vấn của A.

### Bài 6 — Phantom ở PostgreSQL REPEATABLE READ

Cùng thí nghiệm bài 5 nhưng A dùng REPEATABLE READ. A có nhìn thấy hàng mới không?

**Đáp án:** Không trong snapshot của A. PostgreSQL REPEATABLE READ dùng snapshot ổn định và ngăn phantom read trong tình huống này.

### Bài 7 — Lost update

A và B cùng đọc quantity=10, cả hai tính 9. A ghi 9 commit, B sau đó ghi giá trị 9 đã tính cũ và commit. Kết quả cuối?

**Đáp án:** 9, dù hai lần bán đều được chấp nhận. Một lần giảm đã bị mất do B ghi đè giá trị tuyệt đối cũ.

### Bài 8 — Atomic UPDATE

Tại sao `SET quantity = quantity - 1 WHERE quantity >= 1` tốt hơn đọc số lượng rồi tính giá trị tuyệt đối ở ứng dụng?

**Đáp án:** Database thực hiện phép giảm trên phiên bản hàng hiện tại và kiểm tra điều kiện trong cùng statement. Hai cập nhật được tuần tự hóa trên row lock; không ghi đè một con số đã đọc cũ.

### Bài 9 — Optimistic version

Ứng dụng đọc version=3. Một transaction khác cập nhật version lên 4. Câu UPDATE của ứng dụng có `WHERE version=3` sẽ tác động bao nhiêu hàng?

**Đáp án:** 0 hàng. Ứng dụng phát hiện xung đột và phải đọc lại/tính lại.

### Bài 10 — FOR UPDATE

A đã SELECT FOR UPDATE hàng sản phẩm 10. B UPDATE cùng hàng. B thường xảy ra điều gì?

**Đáp án:** B chờ khóa cho tới khi A commit/rollback. Sau đó statement B có thể tiếp tục theo quy tắc isolation.

### Bài 11 — Deadlock

A giữ khóa hàng 1 chờ hàng 2; B giữ khóa hàng 2 chờ hàng 1. PostgreSQL làm gì?

**Đáp án:** Phát hiện vòng chờ và hủy một transaction, thường với SQLSTATE 40P01. Session bị lỗi phải rollback; session còn lại được giải phóng.

### Bài 12 — Thứ tự khóa

Vì sao các thao tác chuyển tiền nên khóa hai tài khoản theo account_id tăng dần?

**Đáp án:** Các giao dịch ngược chiều vẫn yêu cầu khóa theo cùng thứ tự, giảm nguy cơ vòng chờ do thứ tự khóa không thống nhất.

### Bài 13 — Write skew

Hai transaction REPEATABLE READ đều đếm hai bác sĩ trực, mỗi bên cho một bác sĩ khác nhau nghỉ rồi commit. Vì sao có thể còn 0 người trực?

**Đáp án:** Hai transaction đọc snapshot cũ và cập nhật hai hàng khác nhau nên không có xung đột ghi trực tiếp. Bất biến tổng hợp liên hàng bị phá vỡ; đây là write skew.

### Bài 14 — SERIALIZABLE

Lặp lại bài 13 ở SERIALIZABLE. Điều gì có thể xảy ra?

**Đáp án:** PostgreSQL phát hiện lịch thực thi không thể tuần tự hóa và hủy một transaction, thường SQLSTATE 40001. Ứng dụng phải retry toàn bộ transaction.

### Bài 15 — Retry

Sau SQLSTATE 40001, vì sao không chỉ chạy lại UPDATE cuối?

**Đáp án:** Các quyết định trước đó dựa trên snapshot và dữ liệu đã bị vô hiệu bởi xung đột. Cần bắt đầu transaction mới, đọc lại và tính lại toàn bộ.

### Bài 16 — Quan sát lock

Hàm nào giúp xem backend đang chặn một PID khác?

**Đáp án:** `pg_blocking_pids(pid)` kết hợp `pg_stat_activity` để xem danh sách backend chặn.

### Bài 17 — Transaction bị quên

Một session ở trạng thái idle in transaction có thể gây vấn đề gì?

**Đáp án:** Nó có thể giữ khóa, snapshot và connection trong pool quá lâu, cản trở giao dịch khác hoặc dọn dẹp phiên bản dữ liệu. Cần kết thúc transaction và sửa vòng đời connection.

### Bài 18 — Chọn chiến lược

Một nghiệp vụ cần đảm bảo tồn kho không âm và chỉ cập nhật một hàng sản phẩm. Bạn ưu tiên giải pháp nào?

**Đáp án:** Atomic UPDATE có điều kiện `quantity >= requested` cùng CHECK không âm. Nếu cần đọc rồi quyết định nhiều bước, thêm row lock hoặc mức isolation phù hợp.

## 20. Checklist sau mỗi lần thực nghiệm

1. A và B có **PID khác nhau** không?
2. Mỗi session đang dùng mức isolation nào?
3. Snapshot được xác lập ở thời điểm nào?
4. Câu lệnh nào đã commit và câu lệnh nào vẫn chưa commit?
5. A có nhìn thấy thay đổi chưa commit của B không?
6. Kết quả SELECT lặp lại có thay đổi không?
7. Tập hàng thỏa predicate có xuất hiện thêm phantom không?
8. Hai session có đọc cùng giá trị cũ trước khi cập nhật không?
9. UPDATE dùng giá trị hiện tại của hàng hay ghi đè số tính sẵn ở ứng dụng?
10. Session nào đang giữ khóa và session nào đang chờ?
11. Có deadlock không? SQLSTATE nào được trả về?
12. Nếu serialization failure, đã rollback/retry **toàn bộ transaction** chưa?
13. Bất biến nghiệp vụ cuối cùng có còn đúng không?
14. Tất cả transaction đã commit/rollback trước khi reset chưa?
15. Kết quả ghi lại có đúng với mức isolation và DBMS cụ thể không?

## 21. Ghi nhớ cốt lõi

**Truy cập đồng thời phải được quan sát trên nhiều session độc lập.** Một câu SQL riêng lẻ không cho thấy hết cách các transaction tương tác. Khi xen kẽ thao tác ở Session A và B, bạn có thể thấy snapshot, khóa, chờ, xung đột và cách hệ quản trị từ chối một lịch thực thi không an toàn.

Các kết luận chính của phòng lab PostgreSQL:

- **READ COMMITTED:** không đọc dữ liệu chưa commit; mỗi statement có snapshot mới nên có thể gặp non-repeatable read và phantom read.
- **REPEATABLE READ:** giữ snapshot ổn định cho transaction, ngăn các hiện tượng đọc lặp/phantom trong ví dụ; vẫn có thể xảy ra write skew.
- **SERIALIZABLE:** có thể hủy một transaction với serialization failure để ngăn kết quả không tuần tự hóa được; ứng dụng cần retry toàn bộ.
- **Lost update:** tránh ghi giá trị tuyệt đối dựa trên dữ liệu cũ; dùng atomic UPDATE hoặc optimistic version.
- **Row lock và deadlock:** khóa hàng giúp phối hợp cập nhật nhưng cần thứ tự khóa nhất quán và xử lý lỗi.
- **Kiểm chứng cuối:** luôn xem trạng thái đã commit và bất biến nghiệp vụ, không chỉ dựa trên kết quả một session vừa đọc.

Trong **DATABASE_FUNDAMENTALS**, thực hành hai phiên là cầu nối giữa transaction, ACID, khóa, isolation level, SQL và vận hành DBMS. Khi hiểu điều gì xảy ra giữa hai giao dịch đồng thời, bạn có thể chọn cơ chế bảo vệ dữ liệu dựa trên **bằng chứng quan sát được**, thay vì đoán rằng một lệnh BEGIN hoặc một mức isolation bất kỳ sẽ tự giải quyết mọi vấn đề.
