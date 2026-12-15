# Đọc dữ liệu chưa xác nhận, đọc không lặp lại và bản ghi ảo

Hai nhân viên cùng mở màn hình tồn kho của một sản phẩm. Nhân viên A nhìn thấy còn 5 đơn vị. Trong lúc đó, nhân viên B đang cập nhật tồn kho nhưng chưa commit. Nếu A đọc được con số B đang sửa rồi B rollback, A đã dựa vào một giá trị **chưa từng trở thành dữ liệu đã xác nhận**. Đây là nguy cơ **dirty read (đọc bẩn)**.

Một tình huống khác: A đọc số dư tài khoản là 500.000 đồng, thực hiện một phép tính, rồi đọc lại chính tài khoản đó trong cùng transaction. Giữa hai lần đọc, B đã cập nhật và commit số dư thành 400.000 đồng. A nhìn thấy hai giá trị khác nhau cho cùng một hàng: đó là **non-repeatable read (đọc không lặp lại)**.

Còn nếu A đếm các đơn hàng đang chờ xử lý và nhận được 2 đơn, sau đó B thêm một đơn mới phù hợp với điều kiện lọc rồi commit, A chạy lại cùng truy vấn và nhận 3 đơn. Hàng mới xuất hiện trong tập kết quả theo điều kiện truy vấn được gọi là **phantom row (bản ghi ảo)**; hiện tượng thay đổi tập hàng phù hợp đó là **phantom read (đọc bản ghi ảo)**.

Ba hiện tượng đều liên quan đến việc nhiều transaction truy cập cùng dữ liệu, nhưng chúng khác nhau về bản chất. Hiểu rõ chúng giúp chọn isolation level, thiết kế transaction, dùng khóa và xử lý xung đột phù hợp.

Bài thuộc chương **Truy cập đồng thời** của **DATABASE_FUNDAMENTALS**. Người học sẽ phân biệt dữ liệu đã commit và chưa commit, hiểu cách snapshot/MVCC ảnh hưởng kết quả đọc, tái hiện ba hiện tượng bằng hai phiên SQL, so sánh các mức READ COMMITTED, REPEATABLE READ, SERIALIZABLE trong PostgreSQL và nhận biết giới hạn của khóa hàng. Các ví dụ dùng **PostgreSQL**; hành vi mặc định và chi tiết isolation khác nhau giữa các DBMS.

## 1. Truy cập đồng thời và trạng thái dữ liệu

Một DBMS thường phục vụ nhiều người dùng hoặc tiến trình cùng lúc. Các transaction có thể chạy xen kẽ: một transaction đọc dữ liệu, transaction khác cập nhật hoặc xóa dữ liệu, transaction thứ ba chèn hàng mới, và nhiều transaction có thể cùng muốn cập nhật một hàng hoặc một phạm vi dữ liệu.

Nếu mọi thao tác đều bị buộc chạy lần lượt hoàn toàn, hệ thống có thể an toàn nhưng giảm khả năng phục vụ đồng thời. DBMS hiện đại thường phối hợp **khóa (locking)**, **phiên bản dữ liệu (MVCC)**, **snapshot**, và cơ chế phát hiện xung đột để cân bằng tính đúng đắn với hiệu năng.

### 1.1. Transaction và trạng thái commit

Một transaction có thể ở các trạng thái khái quát:

- **Đang thực hiện (active):** các câu lệnh đang chạy.
- **Đã commit:** thay đổi được xác nhận.
- **Đã rollback/aborted:** các thay đổi chưa commit bị hủy theo ranh giới transaction.
- **Đang chờ:** có thể chờ khóa, tài nguyên hoặc kết quả của transaction khác.

Một transaction khác không phải lúc nào cũng được phép nhìn thấy những thay đổi đang thực hiện. Điều này phụ thuộc DBMS, isolation level và cơ chế truy cập.

### 1.2. Hai phiên làm việc

Để tái hiện truy cập đồng thời, hãy mở **hai kết nối độc lập** tới cùng một database:

- **Session A:** transaction thứ nhất.
- **Session B:** transaction thứ hai.

Mỗi cửa sổ có kết nối riêng. Khi A chạy `BEGIN`, transaction của A vẫn mở trong khi B có thể thực hiện câu lệnh khác. Ta sẽ ghi rõ câu lệnh nào cần chạy ở A và câu lệnh nào ở B.

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as PostgreSQL
    participant B as Session B
    A->>DB: BEGIN
    A->>DB: UPDATE dữ liệu (chưa COMMIT)
    B->>DB: SELECT dữ liệu
    DB-->>B: Kết quả theo snapshot/isolation
    B->>DB: COMMIT
    A->>DB: COMMIT hoặc ROLLBACK
```

Kết quả B nhìn thấy phụ thuộc **dữ liệu nào đã commit và snapshot mà transaction B được phép dùng**.

## 2. Ba hiện tượng cần phân biệt

| Hiện tượng | Định nghĩa | Điều thay đổi giữa hai lần đọc | Câu hỏi nhận diện |
| --- | --- | --- | --- |
| **Dirty read** | Đọc thay đổi của transaction khác khi thay đổi đó chưa commit | Một giá trị chưa được xác nhận | “Tôi có đọc dữ liệu mà người ghi sau đó rollback không?” |
| **Non-repeatable read** | Đọc lại cùng một hàng trong một transaction nhưng thấy giá trị khác do transaction khác commit cập nhật hoặc xóa | Nội dung/trạng thái của hàng đã đọc | “Cùng hàng này có còn giá trị như lần đầu không?” |
| **Phantom read** | Chạy lại truy vấn theo cùng điều kiện nhưng tập hàng phù hợp thay đổi do transaction khác commit chèn, xóa hoặc sửa hàng để vào/ra điều kiện | Thành viên hoặc số lượng hàng trong tập kết quả | “Có hàng mới xuất hiện hoặc biến mất trong phạm vi lọc không?” |

### 2.1. Dirty read — Đọc dữ liệu chưa xác nhận

Một transaction ghi dữ liệu nhưng chưa commit. Transaction khác đọc giá trị mới đó. Sau đó transaction ghi rollback. Transaction đọc đã sử dụng dữ liệu **không bao giờ được xác nhận**.

```text
Giá trị đã commit ban đầu: 500.000

Transaction A:
    cập nhật thành 400.000
    chưa COMMIT

Transaction B:
    đọc được 400.000 (nếu DBMS/isolation cho phép)

Transaction A:
    ROLLBACK

Giá trị cuối cùng đã commit: 500.000
```

Nếu B đã ra quyết định dựa trên 400.000, nó đã đọc một trạng thái tạm thời rồi bị hủy. Đây là rủi ro của dirty read.

### 2.2. Non-repeatable read — Đọc không lặp lại

Transaction A đọc một hàng đã commit. Transaction B cập nhật cùng hàng và commit. Khi A đọc lại chính hàng đó, A thấy giá trị mới.

```text
Ban đầu account 1 có balance = 500.000

A đọc account 1 -> 500.000
B cập nhật balance = 400.000 và COMMIT
A đọc lại account 1 -> 400.000
```

Không có dữ liệu chưa commit được đọc. B đã commit hợp lệ. Vấn đề là trong cùng transaction A, một lần đọc lại **không lặp lại cùng kết quả**.

Nếu B xóa hàng thay vì cập nhật, lần đọc sau của A có thể không còn tìm thấy hàng đó. Đây cũng là một dạng thay đổi không lặp lại của hàng đã đọc.

### 2.3. Phantom read — Đọc bản ghi ảo

Transaction A chạy truy vấn theo một điều kiện, ví dụ tất cả đơn có trạng thái pending, và nhận 2 hàng. Transaction B chèn một đơn mới có trạng thái pending rồi commit. A chạy lại cùng truy vấn và nhận 3 hàng.

```text
A truy vấn WHERE status = 'pending' -> 2 hàng
B INSERT một hàng status = 'pending'; COMMIT
A chạy lại cùng điều kiện -> 3 hàng
```

Hàng mới là “phantom” vì nó xuất hiện trong tập kết quả của một truy vấn lặp lại. Hiện tượng cũng có thể xảy ra khi một hàng cũ được cập nhật từ trạng thái không phù hợp sang phù hợp, hoặc bị xóa/chuyển ra ngoài điều kiện.

### 2.4. Non-repeatable read và phantom read khác nhau thế nào?

- **Non-repeatable read:** tập trung vào **một hàng đã đọc**; lần sau đọc lại hàng đó thấy giá trị khác hoặc không còn hàng.
- **Phantom read:** tập trung vào **tập hàng thỏa một điều kiện**; lần chạy lại truy vấn có thêm/bớt hàng phù hợp.

| Lần đọc | Non-repeatable read | Phantom read |
| --- | --- | --- |
| Truy vấn đầu | account_id=1 trả số dư 500.000 | status=pending trả hai đơn 101, 102 |
| Transaction B commit | Sửa số dư tài khoản 1 thành 400.000 | Chèn đơn 103 với trạng thái pending |
| Truy vấn lặp | account_id=1 trả 400.000 | status=pending trả 101, 102, 103 |
| Điểm thay đổi | Giá trị của cùng một hàng | Thành viên của tập hàng theo điều kiện |

Phân biệt này là cách diễn giải dễ học; một số tài liệu phân loại hiện tượng theo định nghĩa hình thức có thể mô tả chi tiết hơn về tập kết quả và predicate.

## 3. Tạo dữ liệu thực hành PostgreSQL

Ta tạo hai bảng độc lập để minh họa:

- `demo_accounts`: phục vụ dirty read và non-repeatable read.
- `demo_orders`: phục vụ phantom read.

SQL dành cho một schema thực hành trống, chưa có các bảng cùng tên.

### 3.1. Tạo bảng tài khoản

```sql
CREATE TABLE demo_accounts (
    account_id   BIGINT PRIMARY KEY,
    owner_name   TEXT NOT NULL,
    balance_vnd  NUMERIC(18, 2) NOT NULL
                 CHECK (balance_vnd >= 0)
);

INSERT INTO demo_accounts (
    account_id, owner_name, balance_vnd
) VALUES
    (1, 'An',   500000.00),
    (2, 'Bình', 200000.00);
```

Kiểm tra:

```sql
SELECT account_id, owner_name, balance_vnd
FROM demo_accounts
ORDER BY account_id;
```

| account_id | owner_name | balance_vnd |
| ---: | --- | ---: |
| 1 | An | 500000.00 |
| 2 | Bình | 200000.00 |

### 3.2. Tạo bảng đơn hàng

```sql
CREATE TABLE demo_orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status      TEXT NOT NULL
                CHECK (status IN ('pending', 'paid', 'cancelled')),
    amount_vnd  NUMERIC(14, 2) NOT NULL
                CHECK (amount_vnd >= 0),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO demo_orders (
    order_id, customer_id, status, amount_vnd
) VALUES
    (101, 1, 'pending',   150000),
    (102, 2, 'pending',   200000),
    (103, 1, 'paid',      300000),
    (104, 3, 'cancelled',  50000);
```

Dữ liệu ban đầu có hai đơn pending với số tiền từ 100.000 đồng trở lên: đơn 101 và 102.

```sql
SELECT order_id, customer_id, status, amount_vnd
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000
ORDER BY order_id;
```

Kết quả:

| order_id | customer_id | status | amount_vnd |
| ---: | ---: | --- | ---: |
| 101 | 1 | pending | 150000 |
| 102 | 2 | pending | 200000 |

## 4. Dirty read: đọc thay đổi chưa commit

Dirty read chỉ xảy ra khi DBMS/isolation level cho phép một transaction đọc thay đổi chưa commit của transaction khác. Không phải mọi DBMS đều cho phép hiện tượng này; PostgreSQL **không cho phép dirty read** ngay cả khi yêu cầu mức READ UNCOMMITTED.

### 4.1. Kịch bản khái niệm trên hệ cho phép dirty read

Giả sử tài khoản 1 có số dư 500.000.

```text
Session A:
    BEGIN
    UPDATE demo_accounts SET balance_vnd = 400000
    WHERE account_id = 1
    -- Chưa commit

Session B:
    SELECT balance_vnd
    FROM demo_accounts
    WHERE account_id = 1
    -- Trong một DBMS/isolation cho phép dirty read,
    -- B có thể thấy 400000

Session A:
    ROLLBACK

Giá trị cuối cùng: 500000
```

B đã đọc 400.000 dù giá trị đó bị rollback. Nếu B dùng con số này để duyệt một khoản thanh toán, nó có thể ra quyết định sai.

### 4.2. Thử trên PostgreSQL: dirty read bị ngăn

Mở hai session PostgreSQL.

**Session A:**

```sql
BEGIN;

UPDATE demo_accounts
SET balance_vnd = 400000
WHERE account_id = 1;

-- Dừng tại đây, chưa COMMIT hoặc ROLLBACK.
```

**Session B:**

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;

SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;

COMMIT;
```

Trên PostgreSQL, Session B đọc **500000.00**, là giá trị đã commit trước đó. B không nhìn thấy giá trị 400000 chưa commit của A. PostgreSQL xử lý READ UNCOMMITTED như READ COMMITTED, nên dirty read không xuất hiện.

**Quay lại Session A:**

```sql
ROLLBACK;
```

Giá trị cuối cùng vẫn là 500000.00.

### 4.3. Vì sao PostgreSQL không cho dirty read?

PostgreSQL dùng **MVCC (Multi-Version Concurrency Control)**. Thay vì buộc mọi thao tác đọc phải chờ mọi thao tác ghi, DBMS duy trì các phiên bản hàng và dùng snapshot để xác định phiên bản nào được phép nhìn thấy.

Khi A cập nhật nhưng chưa commit:

- Phiên bản mới chưa được xác nhận.
- B ở READ COMMITTED không đọc phiên bản chưa commit đó.
- B đọc phiên bản đã commit phù hợp với snapshot của câu lệnh.
- Nếu A rollback, phiên bản chưa commit không trở thành trạng thái cuối cùng.

Đây là một lý do PostgreSQL có thể cho phép đọc và ghi đồng thời mà vẫn ngăn dirty read.

### 4.4. Dirty read có thể dẫn tới điều gì?

- Một báo cáo đọc số dư tạm thời rồi dùng làm căn cứ xử lý.
- Một transaction đọc trạng thái đơn sắp bị rollback và phát sự kiện.
- Một luồng xử lý thấy tồn kho tạm thời giảm, rồi từ chối một đơn hợp lệ.
- Hai transaction tạo ra quyết định phụ thuộc vào dữ liệu chưa được xác nhận.

Dirty read đặc biệt nguy hiểm khi giá trị đọc được dùng để tạo **một thay đổi không thể tự động hoàn tác** ở nơi khác, chẳng hạn gửi thông báo, gọi API hoặc phát hành chứng từ.

## 5. Non-repeatable read: cùng một hàng nhưng giá trị thay đổi

Trong PostgreSQL READ COMMITTED, mỗi câu lệnh thường lấy snapshot tại thời điểm câu lệnh bắt đầu. Vì vậy hai lần SELECT trong cùng transaction có thể nhìn thấy hai trạng thái đã commit khác nhau.

### 5.1. Tái hiện bằng hai session

Đảm bảo số dư tài khoản 1 đang là 500.000 (ví dụ dirty read trước đã rollback).

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT account_id, balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Kết quả lần 1: 500000.00
-- Giữ transaction mở.
```

**Session B:**

```sql
BEGIN;

UPDATE demo_accounts
SET balance_vnd = 400000
WHERE account_id = 1;

COMMIT;
```

**Quay lại Session A:**

```sql
SELECT account_id, balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Kết quả lần 2: 400000.00

COMMIT;
```

A đọc cùng hàng account_id = 1 hai lần nhưng nhận hai số dư khác nhau. Đây là non-repeatable read.

### 5.2. Điều gì đã thay đổi?

- A không đọc dữ liệu chưa commit.
- B đã commit cập nhật trước lần đọc thứ hai của A.
- Mỗi câu SELECT ở READ COMMITTED có snapshot riêng.
- Vì thế kết quả lần hai phản ánh phiên bản mới đã commit.

**Đọc không lặp lại không phải lỗi của PostgreSQL.** Đây là hành vi được cho phép ở mức cô lập READ COMMITTED. Ứng dụng phải chọn isolation level phù hợp với yêu cầu.

### 5.3. Cùng truy vấn có thể trả giá trị khác trong một transaction

Ví dụ nghiệp vụ: nhân viên đọc số dư để hiển thị, sau đó đọc lại để tính hạn mức. Nếu giá trị thay đổi giữa hai câu lệnh, hai bước có thể dựa trên hai trạng thái khác nhau.

Không phải mọi trường hợp đều cần ngăn non-repeatable read. Với trang dashboard cần hiển thị trạng thái mới nhất, READ COMMITTED thường phù hợp. Nhưng một phép tính nhiều bước yêu cầu cùng một snapshot có thể cần isolation cao hơn hoặc khóa rõ ràng.

## 6. Phantom read: cùng điều kiện nhưng tập hàng thay đổi

Phantom read liên quan đến **tập hàng phù hợp với một predicate** (điều kiện truy vấn), không chỉ giá trị của một hàng cụ thể.

### 6.1. Tái hiện phantom read ở READ COMMITTED

Mở hai session. Đầu tiên đảm bảo bảng demo_orders đang có dữ liệu ban đầu ở mục 3.

**Session A:**

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT order_id, customer_id, amount_vnd
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000
ORDER BY order_id;

-- Kết quả lần 1: đơn 101 và 102 (2 hàng).
-- Giữ transaction mở.
```

**Session B:**

```sql
BEGIN;

INSERT INTO demo_orders (
    order_id, customer_id, status, amount_vnd
) VALUES (
    105, 2, 'pending', 180000
);

COMMIT;
```

**Quay lại Session A:**

```sql
SELECT order_id, customer_id, amount_vnd
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000
ORDER BY order_id;

-- Kết quả lần 2: đơn 101, 102 và 105 (3 hàng).

COMMIT;
```

Đơn 105 là **phantom row**: nó được thêm sau lần đọc đầu, đã commit và thỏa cùng điều kiện lọc.

### 6.2. Phantom không chỉ do INSERT

Một hàng có thể vào/ra tập kết quả do:

- INSERT: thêm hàng mới thỏa predicate.
- DELETE: xóa hàng đang thỏa predicate.
- UPDATE: thay đổi cột điều kiện khiến hàng từ không thỏa thành thỏa hoặc ngược lại.

Ví dụ A truy vấn trạng thái pending. B cập nhật một đơn từ draft thành pending rồi commit. Khi A truy vấn lại, đơn đó xuất hiện dù không có INSERT.

### 6.3. Tại sao phantom quan trọng?

Giả sử hệ thống kiểm tra có bao nhiêu phòng trống bằng truy vấn:

```sql
SELECT COUNT(*)
FROM reservations
WHERE room_id = 10
  AND booking_date = DATE '2026-12-20';
```

A thấy chưa có đặt chỗ. Trước khi A tạo đặt chỗ, B cũng thêm một đặt chỗ phù hợp. Nếu ứng dụng chỉ dựa vào kết quả đọc mà không có constraint/khóa/isolation phù hợp, cả hai có thể cùng nghĩ còn phòng.

Đây là vấn đề **predicate trên một tập hàng**, không thể luôn giải quyết chỉ bằng cách khóa những hàng đã tìm thấy, bởi ban đầu có thể chưa có hàng nào để khóa.

## 7. So sánh ba hiện tượng bằng cùng một góc nhìn

| Tiêu chí | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- |
| Dữ liệu transaction khác đã commit? | **Chưa** | **Rồi** | **Rồi** |
| Thứ thay đổi | Giá trị chưa xác nhận | Giá trị/trạng thái của hàng đã đọc | Tập hàng thỏa điều kiện |
| Có thể do UPDATE? | Có, đọc phiên bản chưa commit | Có, đọc lại hàng sau commit | Có, hàng được cập nhật để vào/ra predicate |
| Có thể do INSERT? | Có, nếu đọc hàng mới chưa commit | Không phải trường hợp điển hình | Có, hàng mới thỏa predicate |
| Có thể do DELETE? | Có, nếu đọc trạng thái xóa chưa commit theo DBMS cho phép | Có, hàng đọc lần đầu bị xóa và commit | Có, hàng bị loại khỏi tập predicate |
| Ví dụ | Đọc 400.000 rồi người ghi rollback | Cùng tài khoản đọc 500.000 rồi 400.000 | Đếm 2 đơn pending rồi 3 đơn pending |
| Câu hỏi chính | “Có đọc dữ liệu chưa commit không?” | “Cùng hàng có còn giống lần trước không?” | “Tập kết quả theo điều kiện có đổi không?” |

**Ghi nhớ:** dirty read liên quan trạng thái chưa commit; hai hiện tượng còn lại liên quan thay đổi đã commit nhưng snapshot/độ cô lập cho phép transaction đọc nhìn thấy khác nhau.

## 8. Isolation level và những hiện tượng có thể xảy ra

SQL định nghĩa các mức cô lập tối thiểu theo những hiện tượng đọc. Tuy nhiên, DBMS có thể triển khai mạnh hơn mức tối thiểu. Vì vậy cần tách **ma trận khái niệm theo SQL** với **hành vi cụ thể của PostgreSQL**.

### 8.1. Ma trận khái niệm theo SQL

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- |
| READ UNCOMMITTED | Có thể | Có thể | Có thể |
| READ COMMITTED | Không | Có thể | Có thể |
| REPEATABLE READ | Không | Không | SQL standard cho phép |
| SERIALIZABLE | Không | Không | Không |

Đây là cách trình bày mức bảo vệ tối thiểu theo chuẩn. Không nên lấy bảng này làm dự đoán chính xác cho mọi DBMS, vì một hệ có thể ngăn nhiều hiện tượng hơn mức tối thiểu.

### 8.2. Hành vi của PostgreSQL

| Mức isolation PostgreSQL | Dirty read | Non-repeatable read | Phantom read | Ghi chú |
| --- | --- | --- | --- | --- |
| READ UNCOMMITTED | Không xảy ra | Có thể | Có thể | Được xử lý như READ COMMITTED |
| READ COMMITTED | Không xảy ra | Có thể | Có thể | Mặc định; snapshot theo từng câu lệnh |
| REPEATABLE READ | Không xảy ra | Không xảy ra | Không xảy ra theo định nghĩa hiện tượng chuẩn | Snapshot ổn định trong transaction; vẫn có thể có serialization anomaly |
| SERIALIZABLE | Không xảy ra | Không xảy ra | Không xảy ra | Bảo đảm tương đương một thứ tự tuần tự; có thể hủy transaction để bảo vệ |

PostgreSQL REPEATABLE READ mạnh hơn mức tối thiểu mà SQL standard yêu cầu về phantom read. Tuy nhiên, **không được kết luận REPEATABLE READ loại bỏ mọi anomaly**. Snapshot isolation vẫn có thể cho phép write skew hoặc một số serialization anomaly khi các transaction đọc cùng điều kiện nhưng ghi những hàng khác nhau.

### 8.3. Kiểm tra mức isolation hiện tại trong PostgreSQL

```sql
SHOW transaction_isolation;
```

Kết quả thường là:

```text
read committed
```

Để đặt isolation level cho một transaction:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

-- Các câu lệnh trong transaction

COMMIT;
```

Hoặc:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Các câu lệnh trong transaction

COMMIT;
```

Trong PostgreSQL, đặt mức cô lập cần thực hiện trước các câu lệnh dữ liệu của transaction. Cú pháp và thời điểm cho phép đổi isolation có thể khác giữa DBMS.

## 9. READ COMMITTED: snapshot riêng cho mỗi câu lệnh

READ COMMITTED là mức mặc định của PostgreSQL. Một câu lệnh đọc nhìn thấy các thay đổi đã commit trước khi câu lệnh bắt đầu, theo snapshot của câu lệnh đó.

Điều này có nghĩa:

- Không đọc dirty data.
- Hai câu SELECT trong cùng transaction có thể nhìn thấy hai snapshot khác nhau.
- Một hàng có thể đổi giữa hai lần đọc (non-repeatable read).
- Một truy vấn theo predicate có thể thấy thêm/bớt hàng (phantom read).

### 9.1. Mô hình thời gian

```text
A: BEGIN READ COMMITTED
A: SELECT balance -> 500000

B: UPDATE balance = 400000
B: COMMIT

A: SELECT balance -> 400000
A: COMMIT
```

Mỗi câu lệnh của A có thể nhìn thấy trạng thái commit mới nhất tại thời điểm câu lệnh bắt đầu.

### 9.2. Khi nào READ COMMITTED phù hợp?

- Trang hiển thị dữ liệu cần cập nhật thường xuyên.
- Truy vấn độc lập không cần cùng snapshot qua nhiều câu lệnh.
- Một thao tác ghi có thể được bảo vệ bằng điều kiện nguyên tử, khóa hoặc constraint.
- Ứng dụng đã hiểu và chấp nhận khả năng đọc lại thấy giá trị mới.

### 9.3. Khi nào cần cẩn trọng?

Nếu nghiệp vụ thực hiện:

1. Đọc tổng tồn kho của một nhóm sản phẩm.
2. Tính số lượng có thể phân bổ.
3. Đọc lại hoặc ghi các hàng liên quan.
4. Dựa vào tổng ban đầu để quyết định.

Ở READ COMMITTED, các câu đọc có thể nhìn thấy những trạng thái khác nhau. Khi bất biến trải qua nhiều hàng hoặc một tập predicate, cần thiết kế bảo vệ rõ hơn thay vì chỉ dựa vào một lần đọc.

## 10. REPEATABLE READ: giữ snapshot ổn định trong transaction

Trong PostgreSQL, REPEATABLE READ dùng một snapshot ổn định được xác lập khi transaction thực hiện câu lệnh đầu tiên cần snapshot. Những lần đọc sau trong transaction tiếp tục nhìn thấy trạng thái phù hợp với snapshot đó, kể cả khi transaction khác đã commit thay đổi mới.

### 10.1. Thử non-repeatable read ở REPEATABLE READ

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Giả sử kết quả: 500000.00
```

**Session B:**

```sql
BEGIN;

UPDATE demo_accounts
SET balance_vnd = 400000
WHERE account_id = 1;

COMMIT;
```

**Session A đọc lại:**

```sql
SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;

-- Vẫn thấy 500000.00 trong snapshot của A.

COMMIT;
```

A vẫn nhìn thấy phiên bản hàng tại snapshot của transaction. B đã commit 400.000, nhưng thay đổi đó không làm snapshot hiện tại của A chuyển sang trạng thái mới.

### 10.2. Thử phantom read ở REPEATABLE READ

Khôi phục dữ liệu bảng đơn hàng theo trạng thái ban đầu hoặc dùng một ID mới cho mỗi lần chạy. Giả sử A bắt đầu transaction:

**Session A:**

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000;

-- Kết quả lần 1: 2
```

**Session B:**

```sql
BEGIN;

INSERT INTO demo_orders (
    order_id, customer_id, status, amount_vnd
) VALUES (
    106, 4, 'pending', 180000
);

COMMIT;
```

**Session A chạy lại:**

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000;

-- Vẫn thấy 2 trong snapshot của A.

COMMIT;
```

Trong PostgreSQL, REPEATABLE READ ngăn phantom read theo định nghĩa hiện tượng này bằng snapshot ổn định.

### 10.3. REPEATABLE READ không đồng nghĩa SERIALIZABLE

Snapshot ổn định không tự bảo vệ mọi bất biến nhiều hàng. Có thể xảy ra **write skew**: hai transaction đọc cùng tập dữ liệu rồi cập nhật hai hàng khác nhau, khiến kết quả kết hợp vi phạm quy tắc nghiệp vụ.

Ví dụ lịch trực: luôn phải có ít nhất một bác sĩ trực. Hai bác sĩ đều đang trực. A đọc thấy hai người, B cũng đọc thấy hai người. A tắt lịch trực của bác sĩ 1; B tắt lịch trực của bác sĩ 2. Vì hai transaction ghi hai hàng khác nhau, ở snapshot isolation cả hai có thể commit, để lại không ai trực.

Đây không phải dirty read, non-repeatable read hay phantom read; nó là một serialization anomaly khác. Nếu bất biến cần tương đương thực thi tuần tự, cân nhắc SERIALIZABLE, constraint phù hợp hoặc thiết kế khóa trên một hàng đại diện.

## 11. SERIALIZABLE: kết quả tương đương một thứ tự tuần tự

SERIALIZABLE là mức cô lập mạnh nhất trong các mức SQL tiêu chuẩn. Mục tiêu là kết quả của các transaction đồng thời phải tương đương với **một thứ tự chạy tuần tự hợp lệ**.

Trong PostgreSQL, SERIALIZABLE được triển khai bằng **Serializable Snapshot Isolation (SSI)**. DBMS theo dõi các phụ thuộc đọc/ghi nguy hiểm và có thể hủy một transaction để tránh kết quả không thể tương đương thứ tự tuần tự.

### 11.1. Không phải mọi transaction đều bị chạy lần lượt

SERIALIZABLE không có nghĩa DBMS bắt buộc chỉ chạy một transaction tại một thời điểm. PostgreSQL vẫn cho phép chạy đồng thời; khi phát hiện cấu trúc xung đột có nguy cơ, nó có thể trả lỗi serialization để ứng dụng retry.

### 11.2. Ứng dụng phải xử lý serialization failure

Trong PostgreSQL, lỗi serialization thường có SQLSTATE 40001. Ứng dụng cần:

1. Bắt lỗi serialization.
2. Rollback transaction bị hủy.
3. Chờ một khoảng ngắn theo chính sách retry/backoff.
4. Chạy lại **toàn bộ transaction** với các câu đọc và quyết định từ đầu.
5. Giới hạn số lần retry và ghi log khi hết số lần cho phép.

Không nên chỉ chạy lại câu UPDATE cuối cùng, vì những kết luận từ các câu đọc trước đó có thể đã lỗi thời.

### 11.3. Khi nào cân nhắc SERIALIZABLE?

- Quy tắc nghiệp vụ phụ thuộc vào một tập hàng hoặc predicate.
- Việc đọc rồi cập nhật nhiều hàng có thể tạo write skew.
- Không thể dễ dàng diễn đạt bất biến bằng constraint hay cập nhật nguyên tử.
- Ứng dụng có khả năng retry toàn transaction và đã đo tác động hiệu năng.

Không nên nâng mọi transaction lên SERIALIZABLE theo cảm tính. Cần xác định bất biến cần bảo vệ, thử với workload đồng thời và theo dõi số lần abort/retry.

## 12. Khóa hàng và khóa phạm vi/predicate

Một cách bảo vệ dữ liệu là khóa. Nhưng phải hiểu **khóa những hàng đang tồn tại** khác với **khóa mọi hàng có thể thỏa một điều kiện trong tương lai**.

### 12.1. Khóa hàng với FOR UPDATE

PostgreSQL:

```sql
BEGIN;

SELECT account_id, balance_vnd
FROM demo_accounts
WHERE account_id = 1
FOR UPDATE;

-- Đọc và quyết định cập nhật khi hàng đã được khóa.

UPDATE demo_accounts
SET balance_vnd = balance_vnd - 10000
WHERE account_id = 1
  AND balance_vnd >= 10000;

COMMIT;
```

FOR UPDATE khóa những hàng được chọn để transaction khác muốn cập nhật hoặc khóa xung đột phải chờ. Một SELECT thông thường ở PostgreSQL thường vẫn có thể đọc phiên bản đã commit theo MVCC; khóa hàng không có nghĩa chặn mọi truy vấn đọc.

### 12.2. Khóa hàng hiện có không tự ngăn phantom

Giả sử A chạy:

```sql
BEGIN;

SELECT order_id
FROM demo_orders
WHERE status = 'pending'
FOR UPDATE;
```

A đã khóa các hàng pending hiện có. Nhưng nếu không có hàng phù hợp nào trong một phạm vi, không có hàng cụ thể để khóa. Một transaction khác có thể chèn hàng mới thỏa điều kiện, tùy isolation và cơ chế DBMS.

Vì vậy, **row lock không đồng nghĩa predicate lock**. Bảo vệ một quy tắc trên toàn bộ tập hàng cần cân nhắc:

- SERIALIZABLE/cơ chế predicate conflict của DBMS.
- Khóa một hàng đại diện hoặc hàng cha được mọi luồng ghi tuân thủ.
- Constraint UNIQUE/EXCLUDE nếu quy tắc có thể biểu diễn bằng constraint.
- Cơ chế range/gap/next-key lock trên DBMS hỗ trợ.
- Một thao tác cập nhật nguyên tử phù hợp.

### 12.3. Predicate lock trong PostgreSQL SERIALIZABLE

PostgreSQL dùng predicate lock (thường được gọi là SIREAD lock trong triển khai SSI) để theo dõi những vùng dữ liệu được đọc ở SERIALIZABLE. Các khóa này chủ yếu phục vụ **phát hiện phụ thuộc đọc/ghi**, không đơn giản là khóa chặn mọi transaction khác chèn hàng.

Nếu phát hiện cấu trúc xung đột có thể dẫn tới kết quả không tuần tự hóa được, PostgreSQL có thể hủy một transaction. Điều này khác với cách một số DBMS dùng range lock/gap lock để chặn thao tác chèn ngay từ đầu.

### 12.4. Constraint có thể bảo vệ quy tắc tốt hơn một lần đọc

Nếu nghiệp vụ yêu cầu mỗi phòng chỉ có một đặt chỗ cho cùng khung giờ, một constraint duy nhất hoặc exclusion constraint phù hợp có thể bảo vệ trực tiếp. Đừng chỉ đọc COUNT(*) = 0 rồi tin rằng không transaction nào khác cũng nhìn thấy 0.

Trong PostgreSQL, một ví dụ ràng buộc đơn giản là:

```sql
CREATE TABLE room_bookings (
    booking_id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    booking_date DATE NOT NULL,
    slot_no INTEGER NOT NULL,
    customer_id BIGINT NOT NULL,
    UNIQUE (room_id, booking_date, slot_no)
);
```

UNIQUE bảo vệ không có hai hàng cùng phòng/ngày/khung giờ. Nếu quy tắc là **khoảng thời gian chồng lấn**, cần một thiết kế phù hợp hơn, chẳng hạn range type và exclusion constraint trong PostgreSQL. Constraint bảo vệ dữ liệu ngay cả khi nhiều request cùng thử đặt.

## 13. MVCC: vì sao có thể đọc và ghi đồng thời?

**MVCC (Multi-Version Concurrency Control)** là cơ chế quản lý nhiều phiên bản dữ liệu để các transaction đọc được phiên bản phù hợp với snapshot của mình, trong khi transaction khác có thể tạo phiên bản mới.

### 13.1. Ý tưởng phiên bản

Giả sử hàng tài khoản có các phiên bản:

```text
Version 1: balance = 500.000 (đã commit)
Version 2: balance = 400.000 (đang được transaction A cập nhật)
```

Trong khi A chưa commit, transaction B ở PostgreSQL không đọc phiên bản 2 như dữ liệu đã xác nhận. B đọc phiên bản đã commit phù hợp với snapshot. Khi A commit, những câu lệnh ở snapshot mới có thể thấy phiên bản 2. Nếu A rollback, phiên bản chưa commit không trở thành trạng thái cuối cùng.

### 13.2. Snapshot là gì?

Snapshot là góc nhìn về những transaction/phiên bản dữ liệu được xem là đã commit và có thể nhìn thấy tại một thời điểm logic.

- Ở READ COMMITTED PostgreSQL, snapshot thường được tạo cho từng câu lệnh.
- Ở REPEATABLE READ, snapshot ổn định được dùng cho các lần đọc trong transaction.
- Ở SERIALIZABLE, snapshot kết hợp theo dõi phụ thuộc để phát hiện các cấu trúc xung đột.

Snapshot không phải bản sao vật lý đầy đủ của toàn database. Nó là quy tắc xác định phiên bản nào được nhìn thấy.

### 13.3. MVCC không có nghĩa không cần khóa

Các thao tác ghi vẫn cần phối hợp để tránh ghi đè và bảo vệ constraint. UPDATE, DELETE, SELECT FOR UPDATE, unique index và các thao tác DDL vẫn có thể cần khóa.

MVCC giúp đọc/ghi đồng thời trong nhiều tình huống, nhưng không loại bỏ deadlock, serialization failure, lock wait, write skew ở isolation chưa đủ mạnh, tranh chấp trên hàng nóng hoặc chi phí lưu và dọn dẹp phiên bản cũ.

## 14. Một số hiện tượng đồng thời khác cần nhận biết

Ba hiện tượng trong tiêu đề là nền tảng, nhưng không phải toàn bộ vấn đề đồng thời.

### 14.1. Lost update

Hai transaction cùng đọc giá trị cũ rồi ghi giá trị mới dựa trên cùng giá trị đó. Một thay đổi có thể bị ghi đè.

Ví dụ tồn kho 10:

```text
T1 đọc 10, muốn giảm 3, tính 7
T2 đọc 10, muốn giảm 4, tính 6
T1 ghi 7
T2 ghi 6
Kết quả 6, thay vì 3
```

Dùng cập nhật tương đối và điều kiện ở DBMS, khóa hàng hoặc optimistic version phù hợp để tránh.

### 14.2. Write skew

Hai transaction đọc cùng một điều kiện tổng thể nhưng cập nhật những hàng khác nhau. Mỗi transaction riêng lẻ không vi phạm điều kiện trên snapshot của nó, nhưng kết hợp hai thay đổi lại vi phạm bất biến.

Ví dụ hai bác sĩ cùng trực; mỗi người thấy người còn lại vẫn trực nên tự tắt lịch của mình. Cuối cùng không ai trực. REPEATABLE READ kiểu snapshot isolation có thể cho phép dạng này; SERIALIZABLE của PostgreSQL có thể phát hiện và hủy một transaction.

### 14.3. Read skew

Một transaction đọc nhiều hàng liên quan ở các thời điểm khác nhau và thấy một tổ hợp trạng thái chưa từng tồn tại đồng thời. Ví dụ đọc số dư tài khoản A trước khi chuyển tiền, rồi đọc số dư B sau khi transaction chuyển tiền commit. Tổng hai giá trị có thể không phản ánh một snapshot nhất quán.

Cần snapshot ổn định nếu nghiệp vụ yêu cầu nhiều phép đọc cùng phản ánh một thời điểm logic.

## 15. Chọn isolation level theo yêu cầu nghiệp vụ

Không có mức cô lập “tốt nhất cho mọi truy vấn”. Chọn theo **bất biến cần bảo vệ**, **kiểu truy cập**, **mức cạnh tranh** và **khả năng retry**.

| Nhu cầu | Cân nhắc |
| --- | --- |
| Trang danh sách cần trạng thái mới nhất ở mỗi lần truy vấn | READ COMMITTED thường phù hợp |
| Báo cáo nhiều câu SELECT cần cùng snapshot | PostgreSQL REPEATABLE READ có thể phù hợp |
| Kiểm tra predicate rồi cập nhật nhiều hàng, cần kết quả tương đương tuần tự | Cân nhắc SERIALIZABLE hoặc thiết kế constraint/khóa phù hợp |
| Giảm tồn một sản phẩm trên một hàng | Cập nhật có điều kiện nguyên tử có thể đủ |
| Bảo vệ một phòng/khung giờ không bị đặt trùng | UNIQUE/EXCLUDE hoặc cơ chế khóa phù hợp |
| Hệ thống ngoài cần nhận sự kiện sau commit | Transactional outbox; isolation cục bộ không bao trùm dịch vụ ngoài |

### 15.1. Câu hỏi trước khi tăng isolation

1. Có cần ngăn đọc dữ liệu chưa commit không? (Thông thường có.)
2. Cùng một hàng có cần giữ giá trị ổn định qua nhiều lần đọc không?
3. Tập hàng theo điều kiện có phải giữ nguyên trong transaction không?
4. Bất biến có liên quan nhiều hàng hoặc predicate không?
5. Có thể bảo vệ bằng constraint, update có điều kiện hay khóa hàng đại diện không?
6. Ứng dụng có thể retry toàn transaction nếu DBMS hủy do xung đột không?
7. Tải thực tế và số lần chờ/abort có chấp nhận được không?

### 15.2. Isolation cao hơn có chi phí gì?

- Có thể tăng số transaction phải chờ hoặc bị hủy.
- Cần retry toàn transaction.
- Có thể tăng CPU, theo dõi xung đột và chi phí xử lý.
- Một số transaction đọc/ghi dài làm tăng áp lực lên snapshot và dọn dẹp dữ liệu.
- Lỗi serialization cần được xử lý có chủ đích ở tầng ứng dụng.

Đổi lại, ứng dụng có thể dựa vào bảo đảm mạnh hơn thay vì tự xây dựng nhiều khóa/logic phức tạp. Quyết định nên dựa trên phép đo và kiểm thử đồng thời.

## 16. Kiểm thử ba hiện tượng bằng hai session

Khi kiểm thử, điều quan trọng là không chạy toàn bộ câu lệnh liên tiếp trong cùng một cửa sổ. Cần điều phối hai session để transaction A còn mở trong lúc B commit hoặc rollback.

### 16.1. Checklist chuẩn bị

- [ ] Có hai kết nối độc lập tới cùng database.
- [ ] Dữ liệu mẫu được nạp và commit trước khi bắt đầu.
- [ ] Đặt isolation level rõ ràng cho từng transaction.
- [ ] Giữ Session A mở ở đúng điểm được chỉ dẫn.
- [ ] Chạy câu lệnh ở Session B và commit/rollback như kịch bản.
- [ ] Quay lại Session A chạy lại đúng truy vấn.
- [ ] Ghi kết quả từng lần đọc.
- [ ] Kết thúc transaction còn mở bằng COMMIT hoặc ROLLBACK.

### 16.2. Thứ tự thử nghiệm đề xuất

| Thử nghiệm | Session A | Session B | Kết quả mong đợi trên PostgreSQL |
| --- | --- | --- | --- |
| Dirty read | Mở transaction, cập nhật chưa commit | READ UNCOMMITTED rồi SELECT | B vẫn thấy phiên bản đã commit |
| Non-repeatable read | READ COMMITTED, đọc một hàng hai lần | Cập nhật hàng và commit giữa hai lần | A thấy giá trị mới ở lần đọc thứ hai |
| Phantom read | READ COMMITTED, chạy truy vấn predicate hai lần | Chèn hàng phù hợp và commit | A thấy thêm hàng ở lần hai |
| Repeatable snapshot | REPEATABLE READ, đọc hai lần | Cập nhật/chèn và commit | A tiếp tục thấy snapshot ban đầu |
| Serialization | Hai transaction đọc predicate rồi ghi khác hàng | Chạy ở SERIALIZABLE | Có thể một transaction bị hủy và cần retry |

### 16.3. Tránh dữ liệu cũ làm sai kết quả kiểm thử

Nếu đã chèn đơn 105 ở thử nghiệm phantom, lần chạy sau cần xóa đơn thử nghiệm sau khi các transaction đã kết thúc, dùng một order_id mới, hoặc reset bảng trong môi trường thực hành riêng.

Không chạy TRUNCATE hoặc reset dữ liệu trên database thật chỉ để làm lại bài học. Các ví dụ trong bài giả định môi trường sandbox.

## 17. Quan sát transaction, khóa và xung đột trong PostgreSQL

Ngoài việc nhìn kết quả SQL, có thể quan sát trạng thái transaction đang mở và chờ khóa.

### 17.1. Xem transaction đang hoạt động

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Một transaction mở lâu có thể giữ snapshot hoặc khóa lâu hơn dự kiến. Không phải mọi transaction lâu đều là lỗi, nhưng nên hiểu lý do và tác động.

### 17.2. Xem khóa hiện tại

```sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name,
    pid
FROM pg_locks
ORDER BY granted, pid, relation_name;
```

`pg_locks` giúp xem loại khóa, chế độ khóa và trạng thái đã được cấp hay đang chờ. Cần kết hợp với `pg_stat_activity` và log để xác định transaction nào đang chặn transaction nào.

### 17.3. Không phải mọi lock đều là lock hàng

PostgreSQL có nhiều loại khóa: khóa quan hệ/bảng, khóa hàng, khóa transaction ID, khóa predicate/SIREAD trong serializable và các khóa nội bộ khác.

Một câu SELECT thông thường vẫn có thể lấy khóa bảng ở mức phù hợp nhưng không nhất thiết chặn UPDATE hàng theo cách người mới thường tưởng. Hãy phân biệt **table lock**, **row lock**, **predicate lock** và **snapshot visibility**.

## 18. Lỗi thường gặp khi học ba hiện tượng

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Dirty read là đọc dữ liệu mới nhất | Dirty read là đọc dữ liệu **chưa commit**, có thể bị rollback |
| PostgreSQL READ UNCOMMITTED cho phép dirty read | PostgreSQL xử lý nó như READ COMMITTED |
| Non-repeatable read và phantom read giống hệt nhau | Một bên tập trung vào hàng đã đọc; bên kia tập trung vào tập hàng thỏa predicate |
| Phantom chỉ xảy ra khi INSERT | UPDATE/DELETE cũng có thể làm hàng vào/ra tập kết quả |
| REPEATABLE READ ở mọi DBMS ngăn phantom | SQL standard cho phép phantom ở mức này; PostgreSQL triển khai mạnh hơn |
| PostgreSQL REPEATABLE READ giống SERIALIZABLE | Snapshot ổn định vẫn có thể cho write skew/serialization anomaly |
| SELECT FOR UPDATE khóa mọi hàng tương lai có thể khớp | Nó khóa hàng được chọn; không mặc định khóa khoảng predicate chưa có hàng |
| MVCC có nghĩa không có khóa | Ghi, constraint và DDL vẫn dùng khóa; MVCC không loại bỏ mọi xung đột |
| Transaction dài luôn an toàn hơn | Transaction dài giữ tài nguyên và tăng rủi ro chờ/deadlock |
| Chỉ cần retry câu SQL gây lỗi | Serialization failure thường cần retry **toàn transaction** |
| Không có hàng trả về từ UPDATE là lỗi SQL | Có thể là câu lệnh hợp lệ nhưng cập nhật 0 hàng; ứng dụng phải kiểm tra |
| SERIALIZABLE buộc mọi transaction chạy tuần tự vật lý | DBMS có thể chạy đồng thời và hủy transaction khi cần bảo vệ tính tuần tự hóa |
| Thêm chỉ mục tự ngăn phantom | Chỉ mục tăng hiệu quả truy cập; không tự bảo đảm predicate không đổi |
| Đếm được 2 hàng lần đầu thì cả transaction luôn phải thấy 2 | Điều này phụ thuộc isolation level và snapshot |
| Bản ghi ảo là hàng không tồn tại trong bảng | Đó là hàng thật đã commit, nhưng xuất hiện trong lần truy vấn lặp theo predicate |

## 19. Bài thực hành kèm đáp án

Các bài dưới đây dùng hai bảng demo_accounts và demo_orders ở mục 3, trên PostgreSQL. Mỗi bài có thể được kiểm tra bằng hai session độc lập. Hãy kết thúc transaction còn mở trước khi reset dữ liệu.

### Bài 1 — Nhận diện dirty read

A cập nhật số dư từ 500.000 xuống 400.000 nhưng chưa commit. B đọc được 400.000. Sau đó A rollback.

**Câu hỏi:** B đã gặp hiện tượng gì?

**Đáp án:** Dirty read. B đọc thay đổi chưa commit, rồi giá trị đó bị rollback.

### Bài 2 — PostgreSQL READ UNCOMMITTED

Lặp bài 1 nhưng B chạy:

```sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
SELECT balance_vnd
FROM demo_accounts
WHERE account_id = 1;
COMMIT;
```

**Câu hỏi:** PostgreSQL trả giá trị nào khi A chưa commit?

**Đáp án:** 500.000, tức phiên bản đã commit. PostgreSQL xử lý READ UNCOMMITTED như READ COMMITTED, nên không cho dirty read.

### Bài 3 — Nhận diện non-repeatable read

A đọc số dư tài khoản 1 là 500.000. B cập nhật thành 400.000 rồi commit. A đọc lại và thấy 400.000.

**Đáp án:** Non-repeatable read vì cùng một hàng được đọc hai lần trong transaction A nhưng giá trị thay đổi sau commit của B.

### Bài 4 — Nhận diện phantom read

A truy vấn các đơn pending có số tiền ít nhất 100.000 và nhận 2 hàng. B chèn một đơn mới thỏa điều kiện rồi commit. A chạy lại truy vấn và nhận 3 hàng.

**Đáp án:** Phantom read vì tập hàng phù hợp với predicate thay đổi.

### Bài 5 — Non-repeatable hay phantom?

A đọc hàng order_id = 101, lần sau vẫn thấy cùng hàng nhưng amount_vnd thay đổi. Đây là gì?

**Đáp án:** Non-repeatable read. Cùng một hàng được đọc lại với giá trị khác.

### Bài 6 — Một hàng mới vào predicate

A truy vấn status=pending. B cập nhật một đơn từ draft thành pending rồi commit. A chạy lại và thấy đơn đó.

**Đáp án:** Phantom read vì một hàng đã vào tập kết quả theo predicate. Không nhất thiết phải có INSERT.

### Bài 7 — So sánh READ COMMITTED và REPEATABLE READ

Trong PostgreSQL, A mở transaction ở READ COMMITTED, đọc một hàng; B cập nhật và commit; A đọc lại. Sau đó lặp lại với REPEATABLE READ.

**Đáp án:** Ở READ COMMITTED, A có thể thấy giá trị mới ở lần hai. Ở REPEATABLE READ, A tiếp tục thấy phiên bản trong snapshot ban đầu.

### Bài 8 — Phân biệt chuẩn SQL và PostgreSQL

SQL standard cho phép phantom read ở REPEATABLE READ, nhưng PostgreSQL ngăn hiện tượng này ở mức đó.

**Câu hỏi:** hai phát biểu có mâu thuẫn không?

**Đáp án:** Không. Chuẩn quy định mức bảo đảm tối thiểu; DBMS có thể triển khai mạnh hơn. PostgreSQL dùng snapshot ổn định để ngăn phantom read trong REPEATABLE READ.

### Bài 9 — Khóa hàng có ngăn mọi phantom không?

A chạy SELECT ... FOR UPDATE để khóa các đơn pending đang có. B chèn một đơn pending mới.

**Đáp án:** Không thể mặc định row lock của các hàng hiện có ngăn chèn hàng mới thỏa predicate. Cần cơ chế predicate/range phù hợp, serializable hoặc constraint/khóa đại diện theo thiết kế.

### Bài 10 — Vì sao SERIALIZABLE cần retry?

Hai transaction cùng đọc trạng thái, rồi ghi các hàng khác nhau. PostgreSQL SERIALIZABLE hủy một transaction do serialization failure.

**Đáp án:** DBMS không thể chấp nhận kết quả như một thứ tự tuần tự hợp lệ, nên hủy một transaction. Ứng dụng phải retry toàn transaction, không chỉ câu lệnh cuối.

### Bài 11 — Phân biệt write skew với phantom

Hai bác sĩ cùng trực. Hai transaction đều đọc thấy hai bác sĩ trực rồi mỗi transaction tắt một bác sĩ khác nhau. Cuối cùng không còn ai trực.

**Đáp án:** Đây là write skew/serialization anomaly. Nó không nhất thiết là phantom read hoặc non-repeatable read; các transaction có thể đọc snapshot ổn định nhưng cập nhật những hàng khác nhau.

### Bài 12 — Đọc snapshot hay đọc mới nhất?

Một báo cáo cần đọc số dư hai tài khoản và tính tổng tại cùng một snapshot. Trong lúc báo cáo chạy, một transaction chuyển tiền giữa hai tài khoản và commit.

**Câu hỏi:** cần quan tâm điều gì?

**Đáp án:** Nếu các câu đọc của báo cáo phải phản ánh cùng một trạng thái logic, cân nhắc transaction REPEATABLE READ trong PostgreSQL. READ COMMITTED có thể cho mỗi câu lệnh một snapshot khác nhau.

### Bài 13 — Viết truy vấn phantom

Viết truy vấn đếm số đơn đang chờ có giá trị ít nhất 100.000 đồng.

**Đáp án:**

```sql
SELECT COUNT(*)
FROM demo_orders
WHERE status = 'pending'
  AND amount_vnd >= 100000;
```

Nếu một transaction khác chèn/cập nhật đơn để thỏa predicate và commit giữa hai lần đọc ở READ COMMITTED, kết quả đếm có thể thay đổi.

### Bài 14 — Quan sát lock

Chạy transaction A với SELECT ... FOR UPDATE trên tài khoản 1. Ở session B, thử cập nhật cùng tài khoản rồi quan sát trạng thái chờ bằng pg_stat_activity/pg_locks.

**Đáp án gợi ý:** câu cập nhật B có thể chờ khóa của A. Khi A commit/rollback, B có thể tiếp tục theo quy tắc PostgreSQL. Một SELECT thông thường của B vẫn có thể đọc phiên bản đã commit nhờ MVCC.

### Bài 15 — Chọn mức cô lập

Đề xuất mức cô lập/cơ chế cho các tình huống:

1. Trang danh sách cần cập nhật thường xuyên.
2. Báo cáo nhiều câu SELECT cần cùng snapshot.
3. Kiểm tra predicate rồi cập nhật nhiều hàng có nguy cơ write skew.
4. Đặt chỗ duy nhất cho một phòng/khung giờ.

**Đáp án gợi ý:**

1. READ COMMITTED thường phù hợp.
2. REPEATABLE READ có thể phù hợp trên PostgreSQL.
3. Cân nhắc SERIALIZABLE, constraint hoặc khóa đại diện; chuẩn bị retry.
4. Dùng UNIQUE/EXCLUDE hoặc cơ chế khóa phù hợp để bảo vệ trực tiếp quy tắc.

## 20. Checklist khi thiết kế truy cập đồng thời

Trước khi triển khai transaction có nhiều người dùng đọc/ghi cùng dữ liệu, hãy kiểm tra:

- [ ] Có xác định các hàng và predicate mà transaction đọc không?
- [ ] Dữ liệu nào được phép đọc khi chưa commit? Thông thường không nên cho phép dirty read.
- [ ] Cùng một hàng có cần giữ nguyên giá trị qua nhiều câu đọc không?
- [ ] Tập hàng thỏa điều kiện có cần ổn định trong transaction không?
- [ ] Isolation level đang dùng là gì, mặc định của DBMS có đúng với giả định không?
- [ ] Đã kiểm tra hành vi cụ thể của PostgreSQL/DBMS thay vì chỉ dựa trên tên mức isolation?
- [ ] Có bất biến nhiều hàng có thể bị write skew không?
- [ ] Có thể bảo vệ bằng CHECK, UNIQUE, EXCLUDE, khóa hàng đại diện hoặc cập nhật có điều kiện không?
- [ ] SELECT FOR UPDATE có khóa đúng hàng cần sửa và mọi luồng ghi có tuân thủ cùng giao thức không?
- [ ] Có nhầm row lock với predicate/range lock không?
- [ ] Transaction có đủ ngắn để tránh giữ khóa/snapshot quá lâu không?
- [ ] Có xử lý deadlock, serialization failure và retry toàn transaction không?
- [ ] Có idempotency để tránh thao tác lặp khi client timeout không?
- [ ] Đã thử hai session đồng thời với các kịch bản commit/rollback có kiểm soát chưa?
- [ ] Đã quan sát pg_stat_activity, pg_locks, thời gian chờ và số lần retry khi cần chưa?

## 21. Tổng kết

**Dirty read**, **non-repeatable read** và **phantom read** là ba hiện tượng khác nhau khi nhiều transaction truy cập dữ liệu đồng thời:

1. **Dirty read:** đọc thay đổi chưa commit, có thể bị rollback; PostgreSQL ngăn hiện tượng này ở mọi mức isolation được hỗ trợ.
2. **Non-repeatable read:** đọc lại cùng một hàng nhưng giá trị thay đổi sau khi transaction khác commit; có thể xảy ra ở PostgreSQL READ COMMITTED.
3. **Phantom read:** chạy lại cùng truy vấn predicate nhưng tập hàng phù hợp thay đổi sau commit của transaction khác; có thể xảy ra ở PostgreSQL READ COMMITTED.

Các nguyên tắc cần nhớ:

- READ COMMITTED trong PostgreSQL dùng snapshot theo câu lệnh; hai lần đọc trong cùng transaction có thể thấy trạng thái khác nhau.
- REPEATABLE READ dùng snapshot ổn định cho transaction và ngăn ba hiện tượng trên theo hành vi PostgreSQL, nhưng vẫn có thể có write skew/serialization anomaly.
- SERIALIZABLE hướng tới kết quả tương đương một thứ tự tuần tự; DBMS có thể hủy transaction và ứng dụng phải retry toàn bộ transaction.
- Khóa hàng bảo vệ những hàng được khóa; không mặc định khóa mọi hàng tương lai thỏa predicate.
- MVCC giúp đọc/ghi đồng thời, nhưng không loại bỏ mọi khóa, xung đột hoặc yêu cầu kiểm tra nghiệp vụ.
- Isolation level phải được chọn theo bất biến cần bảo vệ, mức cạnh tranh và khả năng retry, không chỉ theo mong muốn “an toàn hơn”.

Câu hỏi quan trọng khi thiết kế không chỉ là **“transaction có đọc được dữ liệu mới không?”**, mà là **“nó cần nhìn thấy phiên bản nào, tập hàng nào phải ổn định, và nếu hai transaction cùng dựa vào một điều kiện thì hệ thống sẽ bảo vệ bất biến đó bằng cách nào?”**. Trả lời rõ những câu hỏi này giúp tránh quyết định dựa trên dữ liệu chưa xác nhận, kiểm soát kết quả đọc lặp lại và thiết kế truy cập đồng thời đúng với yêu cầu nghiệp vụ.
