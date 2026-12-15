# Đa phiên bản (MVCC) và ảnh chụp dữ liệu: mô hình trực quan

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **MVCC (Multi-Version Concurrency Control — kiểm soát truy cập đồng thời đa phiên bản)** và lý do hệ quản trị duy trì nhiều phiên bản logic của một hàng.
2. Mô tả **snapshot (ảnh chụp dữ liệu)** như một ranh giới xác định phiên bản nào một truy vấn được phép nhìn thấy.
3. Đọc sơ đồ phiên bản hàng khi có các giao dịch `INSERT`, `UPDATE` và `DELETE` chạy xen kẽ.
4. Phân biệt cách PostgreSQL tạo snapshot ở mức `READ COMMITTED` và `REPEATABLE READ`.
5. Hiểu vai trò khái niệm của `xmin`, `xmax`, trạng thái giao dịch và quá trình `VACUUM` dọn phiên bản cũ.
6. Nhận biết giới hạn của MVCC: nó giảm xung đột đọc–ghi nhưng **không loại bỏ mọi khóa, xung đột ghi hoặc bất thường đồng thời**.

Bài thuộc chương **Truy cập đồng thời** trong module `DATABASE_FUNDAMENTALS`. Khi nhiều người dùng cùng đọc và cập nhật dữ liệu, hệ quản trị cần kiểm soát phiên bản để mỗi truy vấn nhận được một góc nhìn nhất quán, đồng thời tránh buộc mọi thao tác đọc phải chờ mọi thao tác ghi.

Các ví dụ cụ thể trong bài dùng **PostgreSQL**. MVCC là một họ kỹ thuật được nhiều DBMS sử dụng, nhưng cách lưu phiên bản, xác định snapshot, thu hồi phiên bản cũ và mức cô lập khác nhau giữa các hệ quản trị.

## 1. Vấn đề: nhiều giao dịch cùng truy cập một hàng

Giả sử bảng tài khoản có một hàng:

| ma_tk | chu_tai_khoan | so_du |
| --- | --- | ---: |
| TK01 | Nguyễn An | 1.000.000 |

Trong cùng khoảng thời gian:

- Giao dịch **T1** đang đọc số dư để tạo báo cáo.
- Giao dịch **T2** cập nhật số dư từ 1.000.000 thành 900.000.
- Giao dịch **T3** cũng cần đọc số dư để kiểm tra một nghiệp vụ khác.

Nếu T1 đọc đúng lúc T2 đang sửa hàng, hệ quản trị phải quyết định:

- T1 nhìn thấy số dư cũ 1.000.000 hay số dư mới 900.000?
- T1 phải chờ T2 hoàn tất không?
- Nếu T1 đọc nhiều hàng hoặc đọc lại cùng một hàng, dữ liệu có thể thay đổi giữa các lần đọc không?

Một cách tiếp cận là khóa hàng để ngăn thao tác khác đọc hoặc ghi trong lúc cập nhật. Nhưng nếu mọi truy vấn đọc đều phải chờ ghi và mọi ghi đều phải chờ đọc, hệ thống có thể giảm khả năng phục vụ nhiều giao dịch cùng lúc.

**MVCC** giải quyết một phần vấn đề bằng cách duy trì nhiều phiên bản của dữ liệu. Một giao dịch đọc có thể nhìn thấy phiên bản phù hợp với snapshot của nó trong khi giao dịch khác đang tạo phiên bản mới.

## 2. MVCC là gì?

**MVCC (Multi-Version Concurrency Control)** là cơ chế kiểm soát truy cập đồng thời trong đó DBMS giữ hoặc quản lý **nhiều phiên bản logic của cùng một hàng** để các giao dịch đọc và ghi có thể hoạt động đồng thời theo quy tắc hiển thị phiên bản.

Thay vì nghĩ rằng một hàng chỉ có duy nhất một giá trị luôn bị ghi đè tại chỗ, hãy hình dung hàng đó có một chuỗi phiên bản:

```text
TK01:
  V1: so_du = 1.000.000
  V2: so_du =   900.000
  V3: so_du =   850.000
```

Mỗi phiên bản gắn với thông tin về giao dịch tạo ra nó và, tùy DBMS, thông tin về giao dịch kết thúc hiệu lực của nó. Snapshot của một truy vấn xác định phiên bản nào được xem là hợp lệ tại góc nhìn đó.

### 2.1. MVCC không có nghĩa mọi phiên bản đều được trả về

Nếu một hàng có ba phiên bản, câu `SELECT` thông thường không trả cả ba phiên bản. Nó trả **phiên bản nhìn thấy được theo snapshot của truy vấn**.

Ví dụ:

- Snapshot cũ có thể nhìn thấy V1.
- Snapshot mới hơn có thể nhìn thấy V2.
- Sau một cập nhật tiếp theo, snapshot mới hơn nữa có thể nhìn thấy V3.

Các phiên bản cũ vẫn có thể cần tồn tại trong một thời gian để những giao dịch đang đọc bằng snapshot cũ không bị mất dữ liệu mà chúng cần quan sát.

### 2.2. Lợi ích chính

- **Đọc không nhất thiết chặn ghi:** một truy vấn đọc thông thường có thể đọc phiên bản cũ trong khi giao dịch khác tạo phiên bản mới.
- **Ghi không nhất thiết chặn đọc:** truy vấn có snapshot phù hợp vẫn có thể đọc dữ liệu đã commit trước snapshot.
- **Góc nhìn nhất quán:** truy vấn chỉ nhìn thấy những phiên bản thỏa quy tắc snapshot, tránh đọc một phần thay đổi chưa được xác nhận.
- **Hỗ trợ mức cô lập:** DBMS có thể dùng snapshot ở phạm vi một câu lệnh hoặc cả giao dịch để xác định dữ liệu được quan sát.

MVCC là cơ chế thực thi quan trọng, không phải lời hứa rằng mọi thao tác đọc và ghi đều không khóa hoặc không bao giờ phải chờ.

## 3. Snapshot (ảnh chụp dữ liệu) là gì?

**Snapshot** là góc nhìn về trạng thái giao dịch mà DBMS dùng để quyết định **giao dịch nào đã hoàn tất, giao dịch nào còn đang chạy và phiên bản hàng nào có thể nhìn thấy**.

Hãy tưởng tượng một camera chụp trạng thái logic của cơ sở dữ liệu tại một thời điểm xác định. Một truy vấn sử dụng snapshot đó không đơn giản lấy giá trị mới nhất đang nằm trong bộ nhớ; nó chọn phiên bản phù hợp với thời điểm và quy tắc hiển thị của snapshot.

Snapshot không nhất thiết là một bản sao vật lý của toàn bộ database. Trong PostgreSQL, nó chủ yếu là metadata về transaction ID và trạng thái giao dịch, được dùng để đánh giá khả năng hiển thị của phiên bản hàng.

### 3.1. Mô hình trực quan

Giả sử phiên bản ban đầu V1 đã commit:

```mermaid
flowchart LR
    A["V1<br/>so_du = 1.000.000<br/>đã commit"] --> B["T2 UPDATE<br/>tạo V2"]
    B --> C["V2<br/>so_du = 900.000<br/>T2 chưa commit"]
    C --> D["T2 COMMIT"]
    D --> E["Snapshot mới<br/>nhìn thấy V2"]
    A -.-> F["Snapshot cũ<br/>vẫn nhìn thấy V1"]
```

Khi T2 chưa commit, một snapshot khác không được phép nhìn thấy thay đổi chưa xác nhận của T2. Nếu T2 commit sau khi snapshot của T1 đã được tạo, snapshot cũ vẫn có thể tiếp tục nhìn thấy V1.

### 3.2. Cùng một thời điểm vật lý, hai giao dịch có thể nhìn khác nhau

| Giao dịch | Snapshot | Phiên bản nhìn thấy |
| --- | --- | --- |
| T1 bắt đầu đọc trước khi T2 commit | Snapshot cũ | V1 — 1.000.000 |
| T2 cập nhật và commit | Snapshot mới sau commit | V2 — 900.000 |
| T3 bắt đầu đọc sau khi T2 commit | Snapshot mới | V2 — 900.000 |

Điều này không phải dữ liệu mâu thuẫn. Hai giao dịch đang dùng **hai góc nhìn hợp lệ ở hai ranh giới snapshot khác nhau**.

## 4. Một phiên bản hàng được tạo và kết thúc hiệu lực như thế nào?

MVCC có thể được hiện thực bằng nhiều cách. Để hiểu trực quan, ta dùng mô hình:

- Một phiên bản có **giao dịch tạo ra** nó.
- Một phiên bản có thể có **giao dịch kết thúc hiệu lực** nó, ví dụ giao dịch cập nhật hoặc xóa.
- Snapshot kiểm tra trạng thái của các giao dịch đó để quyết định phiên bản có hiển thị hay không.

### 4.1. INSERT

Khi giao dịch T1 chèn một hàng mới:

```text
T1: INSERT TK02, so_du = 500.000

Phiên bản V1 được tạo bởi T1.
```

- Giao dịch T1 nhìn thấy thay đổi của chính nó.
- Giao dịch khác không nhìn thấy hàng chưa commit của T1 trong snapshot thông thường.
- Sau khi T1 commit, các snapshot được tạo sau đó có thể nhìn thấy V1.
- Nếu T1 rollback, hàng mới không trở thành dữ liệu đã commit.

### 4.2. UPDATE

Trong PostgreSQL, một `UPDATE` thường tạo **phiên bản tuple mới**. Có thể hình dung:

```text
Trước UPDATE:
  V1: so_du = 1.000.000

T2 UPDATE so_du = 900.000:
  V1: được đánh dấu kết thúc hiệu lực bởi T2
  V2: phiên bản mới do T2 tạo, so_du = 900.000
```

Sau khi T2 commit:

- Snapshot cũ có thể vẫn nhìn thấy V1.
- Snapshot mới có thể nhìn thấy V2.
- V1 chỉ được thu hồi khi không còn snapshot đang hoạt động nào cần nhìn thấy nó và các điều kiện dọn dẹp khác được thỏa.

Đây là mô hình logic. Chi tiết lưu trữ tuple, HOT update, transaction ID và các trường hợp khóa phức tạp hơn được DBMS quản lý nội bộ.

### 4.3. DELETE

Trong PostgreSQL, `DELETE` thường đánh dấu phiên bản hàng là đã bị xóa bởi một giao dịch. Hàng chưa nhất thiết bị xóa vật lý ngay lập tức:

```text
Trước DELETE:
  V1: TK02, so_du = 500.000

T3 DELETE TK02:
  V1: được đánh dấu kết thúc hiệu lực bởi T3
```

- Snapshot cũ được tạo trước khi T3 commit có thể vẫn nhìn thấy V1.
- Snapshot mới được tạo sau khi T3 commit sẽ không xem V1 là hàng đang tồn tại.
- Sau này, cơ chế dọn dẹp có thể thu hồi phiên bản đã xóa khi không còn snapshot cần đến nó.

### 4.4. Bảng tóm tắt

| Thao tác | Thay đổi logic | Snapshot cũ có thể thấy gì? | Snapshot mới sau commit thấy gì? |
| --- | --- | --- | --- |
| `INSERT` | Tạo phiên bản mới. | Không thấy hàng mới. | Thấy hàng mới. |
| `UPDATE` | Kết thúc phiên bản cũ, tạo phiên bản mới. | Thấy phiên bản cũ. | Thấy phiên bản mới. |
| `DELETE` | Đánh dấu phiên bản hiện tại đã bị xóa. | Có thể thấy phiên bản trước xóa. | Không thấy hàng đã xóa. |

## 5. PostgreSQL: xmin và xmax ở mức khái niệm

PostgreSQL lưu metadata MVCC trong tuple. Hai trường thường được nhắc tới:

- **`xmin`**: transaction ID của giao dịch tạo phiên bản tuple.
- **`xmax`**: transaction ID liên quan đến giao dịch xóa hoặc thay thế phiên bản đó; trường này còn có thể được dùng cho thông tin khóa và MultiXact, nên không phải lúc nào cũng có thể đọc như một cờ xóa đơn giản.

Snapshot dùng trạng thái giao dịch và các transaction ID để quyết định tuple có hiển thị hay không.

### 5.1. Sơ đồ đơn giản

```text
Phiên bản V1:
  xmin = T1       -- giao dịch tạo V1
  xmax = T2       -- giao dịch thay thế/xóa V1 (nếu có)
  so_du = 1.000.000

Phiên bản V2:
  xmin = T2       -- giao dịch tạo V2
  xmax = 0/không có giao dịch kết thúc hiệu lực
  so_du = 900.000
```

Sơ đồ trên chỉ là **mô hình nhập môn**. Giá trị `xmax` trong PostgreSQL có nhiều cách diễn giải tùy trạng thái tuple và cơ chế khóa; không nên kết luận một hàng chắc chắn đã bị xóa chỉ vì thấy `xmax` khác 0.

### 5.2. Quan sát metadata trong môi trường thực hành

PostgreSQL cho phép truy vấn các system column để quan sát:

```sql
SELECT
    ma_tk,
    so_du,
    xmin::text AS transaction_tao_phien_ban,
    xmax::text AS transaction_ket_thuc_hoac_khoa
FROM tai_khoan_mvcc
ORDER BY ma_tk;
```

Các system column này phục vụ chẩn đoán và học tập. **Không dùng `xmin` hoặc `xmax` làm khóa nghiệp vụ**, mã giao dịch ứng dụng hoặc dữ liệu đồng bộ giữa các hệ thống. Transaction ID có vòng đời và quy tắc nội bộ riêng; chúng không phải định danh ổn định của bản ghi.

## 6. READ COMMITTED và REPEATABLE READ: snapshot khác nhau

Một điểm quan trọng của MVCC là **snapshot được tạo ở phạm vi nào**. Trong PostgreSQL, hai mức cô lập thường gặp có cách nhìn khác nhau:

| Mức cô lập PostgreSQL | Snapshot được dùng | Hệ quả khi đọc lại cùng hàng |
| --- | --- | --- |
| `READ COMMITTED` (mặc định) | Mỗi câu lệnh thông thường có snapshot mới tại đầu câu lệnh. | Câu lệnh sau có thể thấy thay đổi đã commit kể từ câu lệnh trước. |
| `REPEATABLE READ` | Một snapshot được giữ ổn định cho giao dịch, bắt đầu từ câu lệnh đầu tiên không phải câu lệnh điều khiển giao dịch. | Các lần đọc tiếp theo vẫn thấy cùng góc nhìn, không thấy commit mới từ giao dịch khác sau snapshot đó. |

Tên mức cô lập có thể giống nhau giữa các DBMS nhưng chi tiết triển khai có thể khác. Phần này mô tả hành vi PostgreSQL.

### 6.1. Chuẩn bị bảng thử nghiệm

Chạy một lần trong database thử nghiệm:

```sql
CREATE TABLE tai_khoan_mvcc (
    ma_tk VARCHAR(20) PRIMARY KEY,
    so_du NUMERIC(14, 2) NOT NULL
        CHECK (so_du >= 0)
);

INSERT INTO tai_khoan_mvcc (ma_tk, so_du)
VALUES ('TK01', 1000000.00);
```

Mở **hai cửa sổ SQL độc lập**, gọi là Session A và Session B. Hai cửa sổ phải kết nối tới cùng database và cùng bảng.

### 6.2. READ COMMITTED: mỗi câu lệnh nhận snapshot mới

**Session A**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Kết quả: 1000000.00
```

Giữ Session A mở giao dịch, chuyển sang Session B:

**Session B**

```sql
BEGIN;

UPDATE tai_khoan_mvcc
SET so_du = 900000.00
WHERE ma_tk = 'TK01';

COMMIT;
```

Quay lại Session A và chạy **một câu SELECT mới**:

**Session A**

```sql
SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Kết quả: 900000.00

COMMIT;
```

Vì Session A dùng `READ COMMITTED`, câu `SELECT` thứ hai có snapshot mới và nhìn thấy cập nhật đã commit của Session B.

### 6.3. REPEATABLE READ: giữ snapshot trong suốt giao dịch

Tiếp tục với giá trị hiện tại 900000.00.

**Session A**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Kết quả: 900000.00
```

Sau khi câu SELECT đầu tiên đã thiết lập snapshot của Session A, chạy ở Session B:

**Session B**

```sql
BEGIN;

UPDATE tai_khoan_mvcc
SET so_du = 800000.00
WHERE ma_tk = 'TK01';

COMMIT;
```

Quay lại Session A, đọc lại:

**Session A**

```sql
SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
-- Vẫn thấy 900000.00 trong snapshot của giao dịch A.

COMMIT;
```

Sau khi Session A kết thúc, một câu lệnh mới ngoài giao dịch sẽ thấy giá trị 800000.00.

**Điều cần quan sát:** Session B đã commit 800000.00, nhưng Session A ở `REPEATABLE READ` vẫn đọc phiên bản 900000.00 vì snapshot của A được giữ ổn định. A không đọc dữ liệu chưa commit của B và cũng không tự chuyển sang snapshot mới giữa giao dịch.

### 6.4. Sơ đồ thời gian hai session

```mermaid
sequenceDiagram
    participant A as Session A (REPEATABLE READ)
    participant DB as PostgreSQL / MVCC
    participant B as Session B
    A->>DB: BEGIN REPEATABLE READ
    A->>DB: SELECT so_du
    DB-->>A: 900000 (snapshot A)
    B->>DB: UPDATE so_du = 800000
    B->>DB: COMMIT
    Note over DB: Phiên bản 900000 vẫn được giữ cho snapshot A
    A->>DB: SELECT so_du lần hai
    DB-->>A: 900000 (cùng snapshot)
    A->>DB: COMMIT
    A->>DB: SELECT trong giao dịch mới
    DB-->>A: 800000 (snapshot mới)
```

## 7. UPDATE và DELETE không làm snapshot cũ mất dữ liệu

### 7.1. Một snapshot cũ đọc phiên bản trước UPDATE

Tình huống:

1. Session A bắt đầu `REPEATABLE READ`, đọc số dư 900000.
2. Session B cập nhật số dư thành 800000 và commit.
3. Session A đọc lại trong cùng giao dịch.

Session A vẫn nhìn thấy phiên bản 900000. Phiên bản 800000 đã tồn tại và đã commit, nhưng **không thuộc góc nhìn snapshot của A**.

### 7.2. Một snapshot cũ đọc hàng đã bị DELETE

Tình huống tương tự:

1. Session A tạo snapshot và đọc hàng TK01.
2. Session B xóa TK01 rồi commit.
3. Session A đọc lại trong cùng snapshot.

Session A vẫn có thể nhìn thấy phiên bản TK01 cũ. Một giao dịch mới sau khi B commit sẽ không thấy hàng đó.

### 7.3. Phiên bản cũ không được giữ mãi

DBMS chỉ cần giữ phiên bản cũ **đủ lâu để những snapshot còn hoạt động có thể sử dụng**. Sau đó, phiên bản không còn cần thiết có thể được dọn dẹp để thu hồi không gian.

Vì vậy MVCC không có nghĩa database lưu vô hạn mọi phiên bản. Nó tạo ra yêu cầu quản lý vòng đời phiên bản và dọn dẹp dữ liệu cũ.

## 8. VACUUM và dead tuples trong PostgreSQL

Trong PostgreSQL, `UPDATE` và `DELETE` thường để lại các tuple phiên bản cũ không còn hiển thị với snapshot mới. Những phiên bản này thường được gọi là **dead tuples** khi không còn cần thiết cho việc đọc logic thông thường.

**VACUUM** giúp thu hồi hoặc đánh dấu lại không gian của các tuple đã chết để có thể tái sử dụng, đồng thời hỗ trợ bảo trì metadata MVCC.

### 8.1. Vì sao không xóa phiên bản cũ ngay khi UPDATE commit?

Giả sử:

- Transaction A đã mở snapshot cũ và cần đọc V1.
- Transaction B cập nhật V1 thành V2 và commit.
- Transaction A vẫn còn hoạt động.

Nếu DBMS xóa V1 ngay khi B commit, A sẽ không còn phiên bản mà snapshot của nó cần nhìn thấy. Vì thế phải đợi đến khi không còn snapshot đang hoạt động nào cần V1.

### 8.2. Long-running transaction có thể làm chậm dọn dẹp

Một giao dịch mở quá lâu, dù không chạy truy vấn liên tục, có thể giữ snapshot cũ. Khi đó:

- Một số phiên bản cũ vẫn phải được giữ lại.
- `VACUUM` có thể chưa thu hồi được những tuple đó.
- Bảng có thể tích lũy nhiều dead tuples hơn, làm tăng dung lượng và chi phí quét.
- Tình trạng kéo dài có thể ảnh hưởng hiệu năng và bảo trì database.

Đây là lý do cần tránh để transaction mở lâu không cần thiết, đặc biệt khi ứng dụng mở transaction rồi chờ người dùng thao tác hoặc chờ dịch vụ bên ngoài.

### 8.3. Quan sát và bảo trì cơ bản

Có thể xem thống kê dead tuples ước lượng:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum
FROM pg_stat_user_tables
WHERE relname = 'tai_khoan_mvcc';
```

Trong môi trường thử nghiệm, có thể gọi:

```sql
VACUUM (ANALYZE) tai_khoan_mvcc;
```

`VACUUM (ANALYZE)` vừa hỗ trợ thu hồi không gian tuple đã chết đủ điều kiện, vừa cập nhật thống kê phục vụ bộ tối ưu truy vấn. Nó không đồng nghĩa với việc luôn thu nhỏ tệp bảng về đúng kích thước tối thiểu.

`VACUUM FULL` là thao tác khác: nó viết lại bảng và cần khóa mạnh, nên không được xem là lệnh thay thế thường xuyên cho `VACUUM` thông thường.

## 9. MVCC có loại bỏ khóa không?

**Không.** MVCC giúp nhiều truy vấn đọc thông thường không phải chờ các cập nhật chưa commit, nhưng DBMS vẫn cần khóa để điều phối xung đột ghi và những thao tác yêu cầu bảo vệ hàng.

Ví dụ:

- Hai transaction cùng cập nhật một hàng có thể phải chờ nhau.
- `SELECT ... FOR UPDATE` chủ động khóa hàng để bảo vệ một quyết định cập nhật sau đó.
- Các ràng buộc duy nhất và khóa ngoại có thể gây chờ khi nhiều transaction thay đổi dữ liệu liên quan.
- DDL và một số thao tác bảo trì có thể lấy khóa ở phạm vi bảng.
- Deadlock vẫn có thể xảy ra khi nhiều transaction giữ các khóa khác nhau rồi chờ lẫn nhau.

### 9.1. SELECT thông thường và SELECT FOR UPDATE

`SELECT` thông thường:

```sql
SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01';
```

Trong PostgreSQL, truy vấn này thường đọc phiên bản nhìn thấy theo snapshot mà không lấy khóa hàng để ngăn cập nhật thông thường.

Ngược lại:

```sql
BEGIN;

SELECT so_du
FROM tai_khoan_mvcc
WHERE ma_tk = 'TK01'
FOR UPDATE;

-- Thực hiện thao tác nghiệp vụ dựa trên hàng đã khóa.
COMMIT;
```

`FOR UPDATE` yêu cầu khóa hàng phù hợp. Transaction khác muốn cập nhật hoặc khóa xung đột cùng hàng có thể phải chờ. Dùng nó khi nghiệp vụ cần bảo vệ một hàng trước thay đổi cạnh tranh; không dùng tùy tiện cho mọi truy vấn đọc.

### 9.2. MVCC không tự ngăn mọi lost update

Nếu ứng dụng đọc một giá trị, tính toán ở ngoài database rồi ghi lại bằng giá trị cũ, hai người dùng có thể ghi đè kết quả của nhau nếu không có kiểm soát phù hợp.

Một cách cập nhật an toàn hơn cho phép trừ tiền là biểu diễn điều kiện ngay trong câu lệnh:

```sql
UPDATE tai_khoan_mvcc
SET so_du = so_du - 100000.00
WHERE ma_tk = 'TK01'
  AND so_du >= 100000.00;
```

Ứng dụng phải kiểm tra số hàng bị cập nhật. Với nghiệp vụ phức tạp hơn, cần chọn mức cô lập, khóa hàng, điều kiện cập nhật hoặc cơ chế phát hiện xung đột phù hợp. MVCC cung cấp phiên bản và snapshot; nó không thay thế việc thiết kế giao dịch.

## 10. REPEATABLE READ không phải SERIALIZABLE

Trong PostgreSQL, `REPEATABLE READ` cung cấp snapshot ổn định cho giao dịch và ngăn nhiều hiện tượng đọc thay đổi giữa các câu lệnh. Tuy nhiên, nó vẫn có thể cho phép **serialization anomaly** trong những tình huống nhiều hàng hoặc nhiều điều kiện phụ thuộc lẫn nhau.

`SERIALIZABLE` bổ sung cơ chế phát hiện các tương tác mà nếu chạy tuần tự sẽ không tạo ra kết quả tương đương. PostgreSQL sử dụng Serializable Snapshot Isolation (SSI); một giao dịch có thể bị hủy với lỗi serialization và ứng dụng cần thử lại toàn bộ giao dịch khi phù hợp.

| Mức cô lập PostgreSQL | Góc nhìn dữ liệu | Ghi chú |
| --- | --- | --- |
| `READ COMMITTED` | Snapshot mới cho từng câu lệnh. | Có thể thấy dữ liệu commit giữa hai câu lệnh. |
| `REPEATABLE READ` | Snapshot ổn định cho giao dịch. | Có thể gặp lỗi khi cập nhật hàng đã bị transaction khác sửa sau snapshot. |
| `SERIALIZABLE` | Snapshot cùng kiểm tra xung đột tuần tự hóa. | Có thể hủy giao dịch để ngăn kết quả không tương đương lịch chạy tuần tự. |

Tên gọi và mức bảo đảm có thể khác ở DBMS khác. Khi chuyển ứng dụng giữa các hệ quản trị, cần đọc tài liệu của DBMS đích và kiểm thử lại các giao dịch đồng thời.

### 10.1. Cập nhật một hàng đã bị transaction khác sửa

Trong PostgreSQL, dưới `REPEATABLE READ`, nếu transaction A đã thiết lập snapshot, sau đó transaction B cập nhật và commit một hàng mà A cũng muốn cập nhật, A có thể nhận lỗi:

```text
ERROR: could not serialize access due to concurrent update
```

Đây là hành vi bảo vệ tính nhất quán của snapshot. Ứng dụng phải `ROLLBACK` và, nếu nghiệp vụ cho phép, **thử lại toàn bộ transaction** với snapshot mới; không chỉ chạy lại riêng câu `UPDATE` trong transaction đã lỗi.

## 11. Bài thực hành quan sát snapshot bằng hai session

Bài thực hành dưới đây tổng hợp các thao tác chính. Mỗi phần yêu cầu hai kết nối độc lập tới cùng một PostgreSQL database.

### Bước 1 — Khởi tạo dữ liệu

Chạy một lần:

```sql
DROP TABLE IF EXISTS mvcc_demo;

CREATE TABLE mvcc_demo (
    id INTEGER PRIMARY KEY,
    gia_tri TEXT NOT NULL
);

INSERT INTO mvcc_demo (id, gia_tri)
VALUES (1, 'phien-ban-V1');
```

### Bước 2 — Snapshot cũ được giữ ở Session A

**Session A**

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT id, gia_tri
FROM mvcc_demo
WHERE id = 1;
-- Thấy: phien-ban-V1
```

### Bước 3 — Session B tạo phiên bản mới

**Session B**

```sql
BEGIN;

UPDATE mvcc_demo
SET gia_tri = 'phien-ban-V2'
WHERE id = 1;

COMMIT;
```

### Bước 4 — Session A đọc lại

**Session A**

```sql
SELECT id, gia_tri
FROM mvcc_demo
WHERE id = 1;
-- Vẫn thấy: phien-ban-V1

COMMIT;
```

### Bước 5 — Snapshot mới nhìn thấy phiên bản V2

Sau khi A commit:

```sql
SELECT id, gia_tri
FROM mvcc_demo
WHERE id = 1;
-- Thấy: phien-ban-V2
```

### Bước 6 — Thử với READ COMMITTED

Lặp lại bài tập với Session A:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT gia_tri FROM mvcc_demo WHERE id = 1;
```

Sau đó Session B cập nhật và commit thành `phien-ban-V3`. Quay lại Session A chạy câu `SELECT` mới:

```sql
SELECT gia_tri FROM mvcc_demo WHERE id = 1;
-- Thấy phien-ban-V3 vì câu lệnh mới có snapshot mới.

COMMIT;
```

Ghi lại kết quả quan sát được. Nếu Session B chưa commit tại thời điểm câu `SELECT` bắt đầu, Session A không nhìn thấy phiên bản chưa xác nhận đó.

## 12. Các sai lầm thường gặp

**Sai lầm 1 — “MVCC nghĩa là database luôn lưu mọi phiên bản mãi mãi.”**  
Không. Phiên bản cũ chỉ cần tồn tại khi snapshot hoặc cơ chế nội bộ còn cần đến; VACUUM có thể dọn phiên bản đủ điều kiện.

**Sai lầm 2 — “Một transaction luôn thấy giá trị mới nhất.”**  
Không. Nó thấy phiên bản phù hợp với snapshot của mình. Trong PostgreSQL `REPEATABLE READ`, snapshot được giữ ổn định trong giao dịch.

**Sai lầm 3 — “READ COMMITTED chỉ tạo snapshot một lần khi BEGIN.”**  
Không trong PostgreSQL. Mỗi câu lệnh thông thường có snapshot mới.

**Sai lầm 4 — “REPEATABLE READ và SERIALIZABLE giống nhau.”**  
Không. `SERIALIZABLE` bổ sung kiểm tra để ngăn các kết quả không tương đương lịch chạy tuần tự; giao dịch có thể bị hủy và phải thử lại.

**Sai lầm 5 — “MVCC loại bỏ mọi khóa.”**  
Không. Xung đột ghi, `FOR UPDATE`, ràng buộc và DDL vẫn cần khóa hoặc cơ chế điều phối.

**Sai lầm 6 — “UPDATE sửa trực tiếp phiên bản duy nhất.”**  
Trong PostgreSQL, `UPDATE` thường tạo tuple version mới; phiên bản cũ có thể được giữ cho snapshot đang hoạt động.

**Sai lầm 7 — “xmax khác 0 chắc chắn nghĩa là hàng đã bị xóa.”**  
Không. Trong PostgreSQL `xmax` còn có thể liên quan đến thông tin khóa hoặc MultiXact. Cần xét trạng thái tuple và transaction, không đọc riêng một giá trị.

**Sai lầm 8 — “VACUUM xóa ngay mọi dữ liệu cũ.”**  
Không. Tuple chỉ có thể được dọn khi không còn snapshot cần nhìn thấy; transaction mở lâu có thể trì hoãn dọn dẹp.

**Sai lầm 9 — “SELECT thông thường và SELECT FOR UPDATE giống nhau.”**  
Không. `FOR UPDATE` lấy khóa hàng và có thể khiến giao dịch khác chờ.

**Sai lầm 10 — “Có MVCC là không thể lost update.”**  
Không. Ứng dụng vẫn phải dùng điều kiện cập nhật, khóa, mức cô lập và xử lý xung đột phù hợp.

## 13. Bài tập tự kiểm tra

**Câu 1.** MVCC là gì? Vì sao DBMS cần nhiều phiên bản của cùng một hàng?

*Gợi ý đáp án:* MVCC là kiểm soát đồng thời đa phiên bản. Nhiều phiên bản giúp giao dịch đọc chọn phiên bản phù hợp snapshot trong khi giao dịch khác tạo phiên bản mới, giảm một số xung đột đọc–ghi.

**Câu 2.** Snapshot có phải bản sao vật lý toàn bộ database không?

*Gợi ý đáp án:* Không. Trong PostgreSQL, snapshot chủ yếu là metadata giao dịch dùng để đánh giá phiên bản hàng nào hiển thị.

**Câu 3.** T1 đã mở `REPEATABLE READ` và đọc số dư 1.000.000. T2 cập nhật thành 900.000 rồi commit. T1 đọc lại trong cùng transaction thấy gì?

*Gợi ý đáp án:* T1 vẫn thấy 1.000.000 theo snapshot ổn định của mình.

**Câu 4.** Với PostgreSQL `READ COMMITTED`, hai câu SELECT trong cùng transaction có thể thấy hai giá trị khác nhau không?

*Gợi ý đáp án:* Có. Mỗi câu lệnh thông thường nhận snapshot mới và có thể thấy commit xảy ra giữa hai câu.

**Câu 5.** Trong PostgreSQL, UPDATE thường làm gì với phiên bản cũ?

*Gợi ý đáp án:* Tạo tuple version mới và đánh dấu phiên bản cũ đã kết thúc hiệu lực bởi transaction cập nhật; snapshot cũ vẫn có thể cần phiên bản cũ.

**Câu 6.** `xmin` và `xmax` có nên dùng làm khóa chính nghiệp vụ không?

*Gợi ý đáp án:* Không. Đây là system metadata phục vụ MVCC; không phải định danh ổn định của bản ghi trong ứng dụng.

**Câu 7.** Vì sao transaction mở lâu có thể làm bảng tích lũy dead tuples?

*Gợi ý đáp án:* Snapshot cũ còn hoạt động có thể cần những phiên bản cũ, khiến VACUUM chưa thể thu hồi chúng.

**Câu 8.** MVCC có khiến `SELECT ... FOR UPDATE` không cần khóa hàng không?

*Gợi ý đáp án:* Không. `FOR UPDATE` chủ động lấy khóa hàng và có thể làm transaction khác chờ.

**Câu 9.** Nếu transaction `REPEATABLE READ` muốn cập nhật một hàng mà transaction khác đã cập nhật sau snapshot, điều gì có thể xảy ra trong PostgreSQL?

*Gợi ý đáp án:* Có thể nhận lỗi serialization do concurrent update; cần rollback và thử lại toàn bộ transaction khi phù hợp.

**Câu 10.** MVCC có thay thế backup và disaster recovery không?

*Gợi ý đáp án:* Không. MVCC quản lý phiên bản và khả năng hiển thị khi giao dịch đồng thời; backup/replication/recovery là các cơ chế vận hành khác.

## Tổng kết

**MVCC** cho phép DBMS quản lý nhiều phiên bản logic của một hàng để các giao dịch đọc và ghi có thể hoạt động đồng thời theo quy tắc hiển thị. **Snapshot** xác định phiên bản nào được một truy vấn nhìn thấy; vì thế hai giao dịch ở hai snapshot khác nhau có thể quan sát hai giá trị hợp lệ khác nhau của cùng một hàng.

Trong PostgreSQL, `READ COMMITTED` thường tạo snapshot mới cho từng câu lệnh, còn `REPEATABLE READ` giữ snapshot ổn định cho giao dịch. `xmin` và `xmax` là metadata giúp hiểu vòng đời tuple; `VACUUM` dọn phiên bản cũ khi không còn cần thiết. MVCC giảm nhiều xung đột đọc–ghi nhưng **không loại bỏ khóa, deadlock, xung đột ghi hoặc yêu cầu chọn mức cô lập đúng**. Hiểu mô hình phiên bản và snapshot giúp người phát triển dự đoán chính xác hơn kết quả truy vấn khi nhiều giao dịch chạy đồng thời.
