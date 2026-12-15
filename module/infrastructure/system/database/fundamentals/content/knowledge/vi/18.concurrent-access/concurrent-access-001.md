# Các tình huống xen kẽ khi nhiều người đọc và ghi cùng dữ liệu

Một cửa hàng còn đúng **một chiếc máy lọc nước** trong kho. Hai khách gần như cùng lúc bấm nút đặt hàng. Cả hai ứng dụng đều đọc thấy số lượng còn lại là 1, cả hai đều thông báo đặt thành công, và hệ thống ghi nhận hai đơn cho cùng một chiếc hàng.

Một tình huống khác xảy ra tại ngân hàng: hai giao dịch cùng đọc số dư 1.000.000 đồng. Một giao dịch rút 200.000 đồng, giao dịch kia rút 300.000 đồng. Nếu mỗi giao dịch tính số dư mới từ giá trị cũ rồi ghi đè, kết quả cuối cùng có thể chỉ phản ánh một lần rút.

Đây là những ví dụ của **truy cập đồng thời (concurrent access)**: nhiều phiên làm việc đọc và ghi những dữ liệu có liên quan trong khoảng thời gian chồng lấn. Mỗi câu SQL riêng lẻ có thể hợp lệ, nhưng **thứ tự xen kẽ giữa các thao tác** có thể làm dữ liệu sai nếu hệ thống không có cơ chế phối hợp phù hợp.

Bài học thuộc chương **Truy cập đồng thời** của module `DATABASE_FUNDAMENTALS`. Ta sẽ phân tích các lịch thực thi của nhiều giao dịch, nhận diện lỗi đọc/ghi thường gặp và tìm cách bảo vệ dữ liệu bằng giao dịch, khóa, cập nhật có điều kiện, ràng buộc toàn vẹn và kiểm thử.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao nhiều câu SQL đúng khi chạy riêng lẻ vẫn có thể tạo ra kết quả sai khi chạy đồng thời.
- Đọc một **lịch thực thi (schedule)** và xác định thao tác của giao dịch nào đã xen kẽ.
- Nhận diện lost update, dirty read, non-repeatable read, phantom read, read skew, write skew, deadlock và lock contention.
- Phân biệt tính tuần tự (serial execution), tính tương đương tuần tự (serializability) và mức cô lập giao dịch (isolation level).
- Dùng giao dịch, khóa bi quan, cập nhật nguyên tử có điều kiện, khóa lạc quan và ràng buộc duy nhất phù hợp với từng bài toán.
- Hiểu rằng các DBMS có cơ chế MVCC, khóa và mức cô lập khác nhau.
- Thiết kế ca kiểm thử nhiều phiên làm việc, xử lý xung đột, rollback và retry an toàn.

## 2. Vì sao thứ tự thao tác lại quan trọng?

### 2.1. Một giao dịch gồm nhiều thao tác

Một giao dịch (transaction) thường là một nhóm thao tác cần được xử lý như một đơn vị. Ví dụ chuyển tiền giữa hai tài khoản:

1. Đọc số dư tài khoản nguồn.
2. Kiểm tra số dư đủ hay không.
3. Trừ tiền tài khoản nguồn.
4. Cộng tiền tài khoản đích.
5. Ghi nhận giao dịch.
6. Commit để xác nhận.

Nếu chỉ có một người thao tác, thứ tự có vẻ đơn giản. Nhưng khi hai giao dịch cùng chạy, các bước có thể xen kẽ.

Ta ký hiệu:

- **T1, T2**: hai giao dịch độc lập.
- **R(X)**: đọc dữ liệu X.
- **W(X)**: ghi dữ liệu X.
- **C1/C2**: commit giao dịch 1 hoặc 2.
- **A1/A2**: abort/rollback giao dịch 1 hoặc 2.

Ví dụ lịch:

```text
T1: R(balance) -------- W(balance) -------- C1
T2:       R(balance) -------- W(balance) -------- C2
```

Các thao tác đan xen theo thời gian. Chỉ biết mỗi giao dịch gồm những câu SQL nào chưa đủ; cần biết **giao dịch đọc giá trị nào, ghi giá trị nào, khi nào commit và DBMS phối hợp chúng ra sao**.

### 2.2. Lịch tuần tự và lịch xen kẽ

Một lịch tuần tự (serial schedule) chạy trọn T1 rồi mới chạy T2, hoặc ngược lại:

```text
Lịch tuần tự:
T1: R(X) -> W(X) -> COMMIT
T2:                         R(X) -> W(X) -> COMMIT
```

Một lịch xen kẽ (interleaved schedule) trộn các thao tác:

```text
Lịch xen kẽ:
T1: R(X) -------- W(X) ---------------- COMMIT
T2:       R(X) -------- W(X) ---- COMMIT
```

Lịch xen kẽ **không tự động là sai**. DBMS có thể cho phép nhiều giao dịch cùng tiến triển nhưng vẫn bảo đảm kết quả tương đương một lịch tuần tự hợp lệ hoặc đáp ứng mức cô lập đã chọn.

Mục tiêu không phải lúc nào cũng buộc hệ thống chỉ chạy một giao dịch tại một thời điểm. Mục tiêu là giữ **những quy tắc dữ liệu cần thiết**, đồng thời tận dụng đồng thời để tăng khả năng phục vụ.

### 2.3. Ba khái niệm cần tách biệt

- **Concurrency (đồng thời):** nhiều giao dịch có thời gian thực thi chồng lấn.
- **Isolation (cô lập):** mức độ giao dịch bị ảnh hưởng hoặc quan sát thay đổi của giao dịch khác.
- **Serializability (tính tuần tự hóa):** lịch xen kẽ cho kết quả tương đương một lịch tuần tự nào đó theo tiêu chí của DBMS.

Một hệ thống có thể đạt throughput cao nhờ chạy đồng thời. Mức cô lập và cơ chế khóa quyết định loại lịch nào được phép, bị chặn hoặc bị hủy.

## 3. Ví dụ nền: hai khách cùng mua chiếc hàng cuối cùng

Giả sử bảng tồn kho:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO inventory (product_id, available)
VALUES (501, 1);
```

Hai phiên A và B chạy quy trình ngây thơ:

```sql
-- Cả hai phiên đều chạy logic tương tự:
SELECT available
FROM inventory
WHERE product_id = 501;

-- Ứng dụng đọc available = 1 rồi tự tính 1 - 1.
UPDATE inventory
SET available = 0
WHERE product_id = 501;
```

Nếu hai phiên cùng đọc 1 trước khi một phiên ghi, cả hai đều có thể cho rằng mình đã giữ được hàng. Sau cùng, cột tồn kho có thể là 0, nhưng **hai đơn đã được tạo**.

Điều kiện `CHECK (available >= 0)` không phát hiện vấn đề, vì giá trị cuối cùng 0 vẫn hợp lệ. Ràng buộc chỉ kiểm tra miền giá trị của cột, không biết có hai đơn cùng nhận một đơn vị hàng hay không.

Đây là bài học quan trọng: **không phải mọi lỗi đồng thời đều biểu hiện thành giá trị âm hoặc vi phạm khóa**. Một số lỗi làm cho các bảng riêng lẻ trông hợp lệ nhưng tổng thể nghiệp vụ sai.

### 3.1. Cập nhật có điều kiện: kiểm tra và ghi tại cùng một thao tác

Một cách phù hợp hơn:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 501
  AND available >= 1;
```

Ứng dụng phải kiểm tra số hàng bị ảnh hưởng:

- **1 hàng:** đã giữ được một đơn vị.
- **0 hàng:** sản phẩm không tồn tại hoặc không còn đủ hàng theo điều kiện.

Trong PostgreSQL và nhiều DBMS giao dịch, cập nhật cùng một hàng sẽ được phối hợp bằng cơ chế khóa/phiên bản của engine. Với PostgreSQL ở mức READ COMMITTED, nếu câu lệnh phải chờ một cập nhật cạnh tranh trên cùng hàng, điều kiện được đánh giá lại trên phiên bản hàng phù hợp sau khi chờ. Phiên thứ hai vì thế không thể đơn giản trừ thêm khi số lượng đã về 0.

Tuy nhiên, phải thực hiện việc tạo đơn và trừ tồn kho trong **cùng một giao dịch**. Nếu trừ hàng thành công nhưng chèn đơn thất bại, cần rollback để trả lại số lượng.

### 3.2. Giao dịch tạo đơn minh họa

```sql
-- PostgreSQL: minh họa cho một sản phẩm.
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE product_id = 501
  AND available >= 1;

-- Ứng dụng kiểm tra số hàng được cập nhật.
-- Nếu bằng 0: ROLLBACK và trả kết quả hết hàng.

INSERT INTO orders (order_id, product_id, quantity, status)
VALUES (9001, 501, 1, 'PENDING_PAYMENT');

COMMIT;
```

Bảng `orders` ở đây là bảng giả định cho ví dụ, có các cột tương ứng. Trong hệ thống thật, cần kiểm tra request key chống tạo đơn trùng, giá đã chốt, trạng thái sản phẩm và mọi dòng hàng. Nếu câu `INSERT` lỗi sau khi đã trừ kho, giao dịch phải rollback toàn bộ.

**Không giữ transaction mở trong lúc chờ khách xác nhận trên giao diện hoặc gọi dịch vụ ngoài**. Hãy giữ giao dịch ngắn, hoàn tất các kiểm tra cần thiết và xử lý các hệ thống bên ngoài bằng cơ chế phù hợp.

## 4. Lost update — cập nhật bị ghi đè

### 4.1. Tình huống

Một tài khoản có số dư 1.000.000 đồng. Hai giao dịch độc lập:

- T1 muốn trừ 200.000 đồng.
- T2 muốn trừ 300.000 đồng.

Cả hai đọc số dư ban đầu là 1.000.000 đồng, tự tính giá trị mới rồi ghi:

```text
Giá trị ban đầu: 1.000.000

T1 đọc 1.000.000
T2 đọc 1.000.000
T1 tính 800.000
T2 tính 700.000
T1 ghi 800.000 và COMMIT
T2 ghi 700.000 và COMMIT

Giá trị cuối: 700.000
Giá trị đúng nếu cả hai khoản đều được trừ: 500.000
```

Cập nhật của T1 bị mất khi T2 ghi đè giá trị được tính từ dữ liệu cũ. Đây là **lost update**.

### 4.2. Vì sao câu UPDATE kiểu gán giá trị cũ dễ gặp lỗi?

Mẫu dễ gây vấn đề:

```sql
-- Ứng dụng đã đọc :old_balance trước đó.
UPDATE accounts
SET balance = :old_balance - :withdraw_amount
WHERE account_id = :account_id;
```

Giá trị `:old_balance` có thể đã lỗi thời khi câu UPDATE thực sự chạy.

Nếu chỉ muốn trừ một khoản và kiểm tra không âm, có thể diễn đạt trực tiếp:

```sql
UPDATE accounts
SET balance = balance - :withdraw_amount
WHERE account_id = :account_id
  AND balance >= :withdraw_amount;
```

Đây là **cập nhật nguyên tử dựa trên giá trị hiện tại của hàng tại thời điểm ghi**, kết hợp điều kiện nghiệp vụ. Ứng dụng kiểm tra số hàng bị ảnh hưởng để biết thao tác có được chấp nhận không.

Vẫn phải xác thực `:withdraw_amount > 0` và dùng giao dịch cho những thay đổi liên quan khác như ghi sổ giao dịch.

### 4.3. Khóa lạc quan bằng cột version

Một cách khác là dùng phiên bản hàng:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

Khi đọc, ứng dụng lấy cả `body` và `version`. Khi cập nhật, chỉ ghi nếu phiên bản vẫn giống:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :version_seen;
```

Nếu cập nhật **0 hàng**, dữ liệu đã thay đổi sau khi ứng dụng đọc; cần tải lại, so sánh hoặc yêu cầu người dùng giải quyết xung đột. Không được âm thầm gửi lại cùng giá trị mới trên phiên bản khác nếu điều đó có thể ghi đè chỉnh sửa của người khác.

Kỹ thuật này gọi là **optimistic concurrency control** hoặc optimistic locking. Nó phù hợp khi xung đột tương đối hiếm và không muốn khóa hàng trong suốt thời gian người dùng chỉnh sửa.

## 5. Dirty read — đọc dữ liệu chưa commit

### 5.1. Tình huống

T1 chuyển 500.000 đồng từ tài khoản A sang B. T1 đã trừ A nhưng chưa cộng B hoặc chưa commit:

```text
T1: BEGIN
T1: UPDATE A: 1.000.000 -> 500.000
T2: SELECT A -> đọc 500.000
T1: ROLLBACK
T2: đã sử dụng giá trị 500.000 vừa đọc
```

T2 đọc một thay đổi **chưa được commit**. Sau đó T1 rollback, nên số dư A trở lại 1.000.000 đồng. Giá trị T2 từng nhìn thấy chưa bao giờ trở thành dữ liệu đã xác nhận.

Đây là **dirty read** (đọc bẩn).

### 5.2. Tại sao nguy hiểm?

T2 có thể:

- Hiển thị số dư sai cho khách.
- Tính hạn mức tín dụng dựa trên một khoản thay đổi sẽ bị rollback.
- Gửi thông báo hoặc thực hiện tác vụ bên ngoài dựa trên dữ liệu chưa được xác nhận.
- Ghi tiếp một kết quả phụ thuộc vào giá trị không bao giờ tồn tại bền vững.

Một transaction đọc bẩn có thể gây ra chuỗi sai lệch dù giao dịch nguồn đã rollback.

### 5.3. Cách phòng tránh

Dùng mức cô lập không cho phép đọc dữ liệu chưa commit, và tránh bật các tùy chọn như `READ UNCOMMITTED` hoặc `NOLOCK` nếu nghiệp vụ yêu cầu dữ liệu đã xác nhận.

Điểm khác biệt giữa DBMS:

- PostgreSQL chấp nhận tên mức `READ UNCOMMITTED` nhưng thực thi như `READ COMMITTED`; không cho dirty read theo cách đó.
- MySQL InnoDB hỗ trợ các mức cô lập và mặc định thường là `REPEATABLE READ`; `READ UNCOMMITTED` có thể cho đọc bẩn.
- SQL Server có `READ UNCOMMITTED` và gợi ý `NOLOCK` có thể cho đọc bẩn.
- SQLite thông thường không cho một kết nối đọc dữ liệu chưa commit của kết nối khác; ngoại lệ đặc biệt liên quan shared-cache và `PRAGMA read_uncommitted` cần được hiểu đúng.

**Đọc bẩn không giống đọc dữ liệu cũ đã commit.** Một phiên bản cũ nhưng đã commit có thể là kết quả hợp lệ của MVCC; dirty read là nhìn thấy thay đổi chưa được xác nhận.

## 6. Non-repeatable read — cùng một hàng nhưng đọc ra giá trị khác

### 6.1. Lịch thực thi

T1 đọc số dư tài khoản A. T2 cập nhật và commit. T1 đọc lại chính hàng đó:

```text
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id = 1 -> 1.000.000

T2: BEGIN
T2: UPDATE accounts SET balance = 900.000 WHERE id = 1
T2: COMMIT

T1: SELECT balance FROM accounts WHERE id = 1 -> 900.000
T1: COMMIT
```

T1 đã đọc cùng một hàng hai lần nhưng nhận giá trị khác nhau. Đây là **non-repeatable read** (đọc không lặp lại).

### 6.2. Khi nào có thể xảy ra?

Ở mức READ COMMITTED, nhiều DBMS tạo snapshot mới cho mỗi câu lệnh đọc. Vì vậy câu SELECT thứ hai có thể nhìn thấy commit mới của T2.

Ở các mức cung cấp snapshot ổn định theo transaction, T1 có thể tiếp tục thấy phiên bản đã commit tại thời điểm snapshot được tạo. Cách triển khai cụ thể tùy DBMS.

### 6.3. Cách xử lý

Hãy hỏi nghiệp vụ có thực sự cần hai lần đọc phải thấy cùng một phiên bản không:

- Màn hình hiển thị trạng thái mới nhất có thể chấp nhận giá trị thay đổi.
- Báo cáo cần một ảnh chụp nhất quán có thể cần transaction snapshot.
- Quy trình cập nhật phải bảo vệ dữ liệu bằng khóa hoặc kiểm tra version.

Không phải lúc nào cũng cần nâng mọi giao dịch lên mức cô lập cao hơn. Mức cao hơn có thể tăng chi phí, chờ khóa hoặc lỗi retry. Chọn theo **bất biến nghiệp vụ và kết quả cần bảo đảm**.

## 7. Phantom read — lần đọc sau xuất hiện thêm hoặc mất hàng

### 7.1. Tình huống truy vấn theo điều kiện

T1 đếm số đơn đang chờ thanh toán:

```sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING_PAYMENT';
```

T1 nhận kết quả 5. T2 thêm một đơn mới thỏa điều kiện và commit. T1 chạy lại đúng câu truy vấn:

```text
T1: SELECT ... WHERE status = 'PENDING_PAYMENT' -> 5
T2: INSERT một đơn PENDING_PAYMENT; COMMIT
T1: SELECT ... WHERE status = 'PENDING_PAYMENT' -> 6
```

Hàng mới xuất hiện trong tập kết quả của lần đọc sau được gọi là **phantom** (bóng ma). Tương tự, hàng có thể biến mất hoặc thay đổi để không còn thỏa điều kiện.

### 7.2. Khác với non-repeatable read

- **Non-repeatable read:** cùng một hàng được đọc lại nhưng giá trị của nó đã thay đổi hoặc hàng không còn thấy.
- **Phantom read:** tập hàng thỏa điều kiện truy vấn thay đổi, thường do một hàng mới được thêm, xóa hoặc cập nhật để đi vào/ra phạm vi.

Hai hiện tượng có liên quan nhưng không đồng nhất.

### 7.3. Phòng tránh phụ thuộc loại DBMS

Một số cơ chế:

- Snapshot ở cấp transaction có thể giữ tập dữ liệu nhìn thấy ổn định trong các lần đọc.
- Serializable có thể ngăn lịch không tương đương tuần tự.
- Khóa phạm vi hoặc predicate lock có thể bảo vệ điều kiện truy vấn, tùy DBMS.
- Một ràng buộc duy nhất hoặc constraint phù hợp có thể bảo vệ quy tắc cụ thể tốt hơn việc chỉ đếm hàng trước khi chèn.

**Snapshot ổn định không tự bảo đảm mọi quy tắc nghiệp vụ nhiều hàng.** Write skew ở phần sau là ví dụ hai giao dịch cùng thấy snapshot hợp lệ nhưng kết hợp thay đổi lại vi phạm quy tắc.

## 8. Read skew — đọc các giá trị thuộc hai trạng thái khác nhau

### 8.1. Chuyển tiền giữa hai tài khoản

Tổng tiền của hai tài khoản ban đầu là 1.000.000 đồng:

- A = 700.000
- B = 300.000

T2 chuyển 200.000 từ A sang B. T1 đọc A trước khi T2 commit, rồi đọc B sau khi T2 commit:

```text
Trạng thái trước chuyển:
A = 700.000
B = 300.000
Tổng = 1.000.000

T1 đọc A = 700.000
T2 trừ A 200.000, cộng B 200.000, COMMIT
T1 đọc B = 500.000

T1 ghép kết quả:
A = 700.000 (trước giao dịch)
B = 500.000 (sau giao dịch)
Tổng quan sát = 1.200.000
```

T1 đã kết hợp giá trị từ **hai trạng thái dữ liệu khác nhau**, tạo ra tổng không phản ánh trạng thái thực tại một thời điểm nhất quán. Đây là **read skew** (đọc lệch).

### 8.2. Cách tránh

Nếu báo cáo cần tổng A và B ở cùng một snapshot, hãy đọc cả hai trong một transaction có mức cô lập cung cấp snapshot nhất quán theo yêu cầu. Một câu SELECT tổng hợp duy nhất cũng có thể phù hợp nếu toàn bộ dữ liệu cần thiết nằm trong cùng câu lệnh và DBMS cung cấp snapshot nhất quán cho câu lệnh đó.

Không nên đọc từng hàng qua nhiều kết nối/transaction rồi tự ghép nếu yêu cầu là ảnh chụp nhất quán.

## 9. Write skew — mỗi giao dịch ghi hàng khác nhau nhưng phá vỡ quy tắc chung

### 9.1. Quy tắc trực ca

Một nhóm có hai bác sĩ A và B. Quy tắc: **ít nhất một bác sĩ phải đang trực**.

Ban đầu:

| Bác sĩ | Đang trực |
|---|---|
| A | TRUE |
| B | TRUE |

T1 muốn cho A nghỉ trực; T2 muốn cho B nghỉ trực. Mỗi giao dịch đọc thấy người còn lại vẫn trực nên cho rằng thao tác của mình an toàn.

```text
T1: đọc A=TRUE, B=TRUE
T2: đọc A=TRUE, B=TRUE

T1: cập nhật A=FALSE
T2: cập nhật B=FALSE

T1: COMMIT
T2: COMMIT

Kết quả:
A=FALSE, B=FALSE
Vi phạm quy tắc: không còn ai trực
```

Hai giao dịch cập nhật **hai hàng khác nhau** nên khóa ghi trên từng hàng không nhất thiết tạo xung đột trực tiếp. Tuy nhiên, cả hai cùng dựa trên một quy tắc liên hàng; khi kết hợp, kết quả vi phạm.

Đây là **write skew**.

### 9.2. Vì sao khóa hàng đơn lẻ chưa đủ?

T1 khóa hàng A; T2 khóa hàng B. Nếu mỗi transaction chỉ khóa hàng mình thay đổi, hai giao dịch vẫn có thể cùng đọc hàng còn lại và cùng commit. Không có xung đột ghi trực tiếp trên cùng hàng để buộc một giao dịch chờ hoặc thất bại.

### 9.3. Cách bảo vệ quy tắc

Có nhiều cách, tùy mô hình:

1. **Serializable:** yêu cầu DBMS chỉ cho commit lịch tương đương thực thi tuần tự; một giao dịch có thể bị hủy vì serialization failure và cần retry.
2. **Khóa một hàng điều phối chung:** cả hai thao tác đều khóa cùng một hàng đại diện cho lịch trực trước khi kiểm tra và cập nhật.
3. **Thiết kế lại mô hình/ràng buộc:** nếu quy tắc có thể biểu diễn bằng unique/exclusion/constraint phù hợp, để DBMS bảo vệ trực tiếp.
4. **Tuần tự hóa ở ứng dụng:** dùng một cơ chế điều phối đáng tin cậy cho mọi đường ghi liên quan, tránh có luồng bỏ qua.

Không phải lúc nào `CHECK` trên từng hàng cũng có thể bảo vệ điều kiện “tổng số hàng thỏa điều kiện phải lớn hơn 0”. Cần xác định **phạm vi của bất biến** trước khi chọn cơ chế.

## 10. Deadlock — hai giao dịch chờ nhau

### 10.1. Tình huống khóa theo thứ tự ngược nhau

T1 chuyển tiền từ tài khoản A sang B. T2 chuyển từ B sang A.

```text
T1: khóa hàng A
T2: khóa hàng B
T1: yêu cầu khóa hàng B -> phải chờ T2
T2: yêu cầu khóa hàng A -> phải chờ T1

T1 chờ T2
T2 chờ T1
Không giao dịch nào tự tiếp tục được
```

Đây là **deadlock (bế tắc)**. DBMS thường phát hiện chu trình chờ và chọn một giao dịch làm nạn nhân, rollback để giải phóng khóa cho giao dịch còn lại.

### 10.2. Ví dụ SQL

```sql
-- Phiên A
BEGIN;
SELECT account_id, balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;

-- Sau đó yêu cầu khóa account_id = 2.
```

```sql
-- Phiên B
BEGIN;
SELECT account_id, balance
FROM accounts
WHERE account_id = 2
FOR UPDATE;

-- Sau đó yêu cầu khóa account_id = 1.
```

Để tái hiện deadlock, cần chạy hai phiên và điều phối chúng giữ khóa thứ nhất trước khi yêu cầu khóa thứ hai. Không chạy liên tục trong một session duy nhất rồi kỳ vọng deadlock.

### 10.3. Giảm khả năng deadlock

- **Khóa theo thứ tự nhất quán:** nếu giao dịch cần nhiều tài khoản, luôn khóa ID nhỏ trước rồi ID lớn.
- Giữ transaction ngắn; không chờ người dùng hoặc dịch vụ bên ngoài khi đang giữ khóa.
- Truy cập cùng tập bảng/hàng theo thứ tự thống nhất giữa các quy trình.
- Tạo chỉ mục phù hợp để tránh quét và khóa nhiều hàng hơn cần thiết, tùy DBMS.
- Xử lý lỗi deadlock bằng retry **toàn bộ transaction** khi thao tác có thể lặp an toàn.

Không nên retry chỉ câu SQL cuối cùng sau deadlock. Giao dịch đã bị rollback hoặc trạng thái của các bước trước không còn như ứng dụng giả định; cần thực hiện lại toàn bộ đơn vị nghiệp vụ.

## 11. Lock contention — tranh chấp và chờ khóa

Deadlock không phải vấn đề duy nhất. Nhiều giao dịch có thể cùng chờ một khóa mà không tạo chu trình chờ.

Ví dụ, một transaction cập nhật một sản phẩm bán chạy và giữ khóa hàng trong 20 giây. Hàng trăm giao dịch khác cần cập nhật cùng sản phẩm phải xếp hàng. Đây là **lock contention**.

Hậu quả:

- Độ trễ tăng dù số câu SQL không nhiều.
- Connection pool bị chiếm bởi các transaction đang chờ.
- Hàng đợi yêu cầu tăng và timeout xuất hiện.
- Một điểm nóng có thể làm throughput toàn hệ thống giảm.

### 11.1. Nguyên nhân phổ biến

- Transaction quá dài.
- Khóa hàng hoặc bảng quá rộng so với nhu cầu.
- Thiếu chỉ mục khiến câu lệnh phải quét nhiều hàng.
- Một hàng tổng hợp được cập nhật bởi mọi giao dịch, trở thành điểm nóng.
- Đọc dữ liệu rồi giữ transaction trong khi người dùng thao tác lâu.
- Batch update lớn chặn các giao dịch nhỏ.

### 11.2. Cách xử lý

- Rút ngắn transaction và chỉ giữ khóa khi thật sự cần.
- Chọn điều kiện cập nhật chính xác, dùng index hỗ trợ.
- Chia batch lớn thành lô nếu có thể bảo toàn ngữ nghĩa.
- Cân nhắc cập nhật nguyên tử hoặc mô hình dữ liệu giảm điểm nóng.
- Đo thời gian chờ khóa, số transaction đang mở và độ trễ theo phân vị.
- Đặt timeout phù hợp và xử lý timeout theo cách an toàn, không bỏ mặc trạng thái chưa rõ.

**Không phải mọi chờ khóa đều là lỗi.** Một giao dịch chờ ngắn để bảo vệ dữ liệu có thể là hành vi đúng. Vấn đề là thời gian chờ, số lượng giao dịch bị ảnh hưởng và mục tiêu dịch vụ.

## 12. Isolation level và các hiện tượng thường gặp

SQL định nghĩa các mức cô lập kinh điển. Một cách tóm tắt theo các hiện tượng chuẩn:

| Mức cô lập | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ UNCOMMITTED | Có thể xảy ra | Có thể xảy ra | Có thể xảy ra |
| READ COMMITTED | Không | Có thể xảy ra | Có thể xảy ra |
| REPEATABLE READ | Không | Không theo mô hình chuẩn | Có thể xảy ra theo mô hình chuẩn |
| SERIALIZABLE | Không | Không | Không theo mô hình chuẩn |

Bảng trên là **mô tả hiện tượng theo khung SQL chuẩn**, không phải dự báo đầy đủ hành vi mọi DBMS. Các sản phẩm dùng MVCC, khóa phạm vi, snapshot và cơ chế phát hiện xung đột khác nhau. Một số hệ ngăn nhiều hiện tượng hơn mức tối thiểu; một số cung cấp snapshot isolation có thể vẫn cho write skew.

### 12.1. READ UNCOMMITTED

Có thể cho phép đọc thay đổi chưa commit. Không phù hợp với dữ liệu mà quyết định nghiệp vụ phải dựa trên giá trị đã xác nhận.

PostgreSQL coi READ UNCOMMITTED như READ COMMITTED; do đó tên mức được chấp nhận nhưng hành vi dirty read không được cung cấp.

### 12.2. READ COMMITTED

Mỗi câu lệnh thường nhìn thấy dữ liệu đã commit tại một mốc phù hợp với câu lệnh đó. Hai SELECT trong cùng transaction có thể nhận kết quả khác nếu giao dịch khác commit ở giữa.

Đây là mức mặc định của PostgreSQL và SQL Server trong nhiều cấu hình phổ biến; SQL Server còn có tùy chọn READ COMMITTED SNAPSHOT làm thay đổi cách thực hiện đọc.

### 12.3. REPEATABLE READ

Mục tiêu là các lần đọc lại cùng dữ liệu không thay đổi theo cách bị cấm ở mức này. Nhưng tên gọi không đảm bảo cùng một triển khai giữa các sản phẩm.

PostgreSQL dùng snapshot ở cấp transaction cho REPEATABLE READ và có thể vẫn cho các lịch write skew không tuần tự hóa. MySQL InnoDB thường dùng REPEATABLE READ làm mặc định với consistent read và locking read có quy tắc riêng. Cần đọc tài liệu đúng phiên bản và kiểm thử thao tác thực tế.

### 12.4. SERIALIZABLE

Đây là mức cô lập mạnh nhất theo khái niệm chuẩn: kết quả phải tương đương một thứ tự chạy tuần tự hợp lệ.

Một hệ thống có thể đạt điều này bằng khóa, predicate/range locking hoặc cơ chế phát hiện xung đột. PostgreSQL dùng Serializable Snapshot Isolation (SSI) và có thể hủy transaction với lỗi serialization; ứng dụng phải sẵn sàng retry toàn bộ transaction.

**Serializable không có nghĩa mọi transaction chạy lần lượt từ đầu đến cuối**. DBMS có thể chạy đồng thời, nhưng chỉ commit những lịch đáp ứng tính tuần tự hóa.

## 13. MVCC — nhiều phiên bản dữ liệu để đọc và ghi đồng thời

### 13.1. Ý tưởng cơ bản

**MVCC (Multi-Version Concurrency Control)** là kỹ thuật quản lý nhiều phiên bản hàng để hỗ trợ đọc và ghi đồng thời.

Một cách hình dung:

```text
Hàng tài khoản A:

Phiên bản V1: balance = 1.000.000 (đã commit)
Phiên bản V2: balance =   800.000 (được transaction mới tạo)

Reader có snapshot cũ có thể đọc V1.
Reader có snapshot mới phù hợp có thể đọc V2.
Writer phối hợp theo quy tắc của DBMS.
```

Reader không nhất thiết phải chờ writer hoàn tất chỉ để đọc một phiên bản đã commit. Writer cũng không nhất thiết phải chặn mọi reader. Nhưng MVCC **không xóa bỏ mọi xung đột**:

- Hai writer cùng sửa một hàng vẫn phải được phối hợp.
- Dữ liệu phiên bản cũ cần được dọn dẹp theo cơ chế engine.
- Transaction giữ snapshot lâu có thể làm chậm việc thu hồi phiên bản cũ.
- Snapshot isolation có thể cho phép write skew nếu không dùng Serializable hoặc cơ chế khác.

### 13.2. Snapshot khác với khóa

- **Snapshot** xác định phiên bản dữ liệu mà transaction/câu lệnh được phép quan sát.
- **Lock** phối hợp các thao tác có xung đột, ngăn hoặc trì hoãn một số đọc/ghi.
- **Constraint** từ chối trạng thái dữ liệu vi phạm quy tắc đã khai báo.
- **Serializable** kiểm soát kết quả tổng thể của lịch giao dịch theo tính tuần tự hóa.

Một DBMS có thể dùng nhiều cơ chế cùng lúc. Không nên nghĩ “đã có MVCC nên không bao giờ cần khóa”.

## 14. Các cách kiểm soát truy cập đồng thời

### 14.1. Pessimistic locking — khóa bi quan

Khóa bi quan giả định có khả năng xung đột và **giữ khóa trước khi thay đổi**.

PostgreSQL và MySQL InnoDB hỗ trợ dạng locking read như `SELECT ... FOR UPDATE`:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- Sau khi đã khóa, ứng dụng kiểm tra số lượng.
UPDATE inventory
SET available = available - 1
WHERE product_id = 501;

COMMIT;
```

Các giao dịch khác muốn khóa/ghi cùng hàng phải chờ hoặc xử lý theo quy tắc engine. Cần đảm bảo:

- Hàng tồn tại và được khóa đúng phạm vi.
- Transaction không giữ khóa quá lâu.
- Mọi luồng làm thay đổi cùng bất biến đều tuân theo cùng quy tắc.
- Nếu cần nhiều hàng, khóa theo thứ tự nhất quán.
- Lỗi và timeout được xử lý.

SQL Server có cơ chế gợi ý khóa như `UPDLOCK`/`HOLDLOCK` theo tình huống. SQLite không có `FOR UPDATE`; mô hình khóa ghi khác và có thể dùng `BEGIN IMMEDIATE` để xin quyền ghi sớm. Không thay cú pháp mà bỏ qua khác biệt engine.

### 14.2. Optimistic locking — khóa lạc quan

Khóa lạc quan cho phép nhiều bên đọc cùng phiên bản, rồi **kiểm tra phiên bản khi ghi**. Nếu có người đã thay đổi trước, cập nhật của mình không khớp và phải xử lý xung đột.

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :version_seen;
```

Nếu số hàng cập nhật là 0, phiên bản đã đổi hoặc ID không tồn tại. Cách này phù hợp cho chỉnh sửa hồ sơ, cấu hình hoặc tài liệu khi xung đột không quá thường xuyên.

Không dùng optimistic locking như lời giải tự động cho mọi quy tắc nhiều hàng. Nó thường bảo vệ một hàng/phiên bản; write skew giữa nhiều hàng vẫn cần phạm vi kiểm soát lớn hơn.

### 14.3. Atomic conditional update — cập nhật nguyên tử có điều kiện

Khi quy tắc có thể diễn đạt ngay trong câu UPDATE, hãy để DBMS kiểm tra và ghi cùng thao tác:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;
```

Cách này ngắn, dễ kiểm thử và tránh khoảng trống giữa lần đọc kiểm tra với lần ghi. Ứng dụng cần kiểm tra số hàng ảnh hưởng; nếu có thao tác liên quan khác, đặt chúng trong transaction.

### 14.4. Constraint và unique key

Một số quy tắc có thể được bảo vệ trực tiếp bằng constraint. Ví dụ không cho hai khách cùng đặt một ghế:

```sql
CREATE TABLE seat_reservations (
    event_id BIGINT NOT NULL,
    seat_no VARCHAR(20) NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (event_id, seat_no)
);
```

Hai transaction cùng chèn một ghế sẽ tranh chấp khóa duy nhất; chỉ một hàng có thể tồn tại cho cặp `(event_id, seat_no)`. Ứng dụng xử lý lỗi unique violation như kết quả “ghế đã được giữ”.

Đây thường là cách bảo vệ **quy tắc duy nhất** tốt hơn việc SELECT kiểm tra trước rồi INSERT, vì hai phiên có thể cùng thấy ghế còn trống.

## 15. Deadlock và retry an toàn

### 15.1. DBMS có thể hủy một giao dịch

Khi phát hiện deadlock, DBMS thường chọn một transaction để rollback. Ứng dụng nhận lỗi và phải quyết định có retry hay trả lỗi cho người dùng.

Retry hợp lý khi:

- Thao tác có thể thực hiện lại an toàn hoặc có idempotency key.
- Toàn bộ transaction trước đã rollback.
- Logic được chạy lại từ đầu với dữ liệu mới nhất.
- Có giới hạn số lần retry và khoảng chờ phù hợp.

Không retry vô hạn. Nếu cùng một luồng luôn khóa hàng theo thứ tự ngược nhau, retry chỉ lặp lại deadlock.

### 15.2. Serialization failure cũng cần retry toàn transaction

Ở mức Serializable, DBMS có thể phát hiện một lịch không tuần tự hóa và hủy một transaction. Đây không phải lỗi dữ liệu hỏng; đó là cách DBMS bảo vệ tính đúng.

Mẫu xử lý ở ứng dụng:

```text
for attempt in bounded_retries:
    BEGIN
    thực hiện toàn bộ thao tác nghiệp vụ
    nếu COMMIT thành công:
        trả thành công
    nếu deadlock hoặc serialization failure:
        ROLLBACK (nếu transaction còn mở)
        chờ ngắn có jitter
        thử lại toàn bộ transaction
    nếu lỗi nghiệp vụ hoặc constraint:
        không retry mù quáng
        trả kết quả phù hợp
```

Phân loại lỗi theo DBMS/driver (ví dụ SQLSTATE) thay vì dò chuỗi thông báo. Một số lỗi không xác định kết quả commit do mất kết nối cần **tra cứu theo khóa idempotency** trước khi thực hiện lại.

### 15.3. Tránh ngoại tác không thể rollback bên trong transaction

Giả sử transaction trừ tồn kho, gọi API vận chuyển, rồi chèn đơn. Nếu API vận chuyển đã tạo nhãn giao hàng nhưng lệnh SQL sau đó thất bại, rollback DBMS không thể tự xóa nhãn ở dịch vụ ngoài.

Một mẫu thường dùng:

1. Trong transaction DBMS, cập nhật dữ liệu và ghi một sự kiện vào bảng outbox.
2. Commit.
3. Worker đọc outbox và gửi sự kiện đến dịch vụ ngoài.
4. Worker đánh dấu đã xử lý; nếu gửi lặp, dùng event ID/idempotency để tránh tác dụng phụ trùng.
5. Đối soát các trường hợp thất bại giữa chừng.

Đây là lý do transaction nên ngắn và có ranh giới rõ.

## 16. So sánh cách tiếp cận giữa các DBMS

Cùng một mục tiêu có thể cần cú pháp hoặc cơ chế khác nhau:

| DBMS | Đặc điểm đáng nhớ | Lưu ý khi kiểm thử |
|---|---|---|
| **PostgreSQL** | MVCC; READ COMMITTED tạo snapshot theo câu lệnh; REPEATABLE READ dùng snapshot theo transaction; SERIALIZABLE dùng SSI. | Serialization failure/deadlock cần retry; locking read có `FOR UPDATE`. |
| **MySQL InnoDB** | MVCC và khóa; mặc định phổ biến là REPEATABLE READ; locking read và next-key lock có vai trò với truy vấn phạm vi. | Phân biệt consistent read với locking read; kiểm tra index và isolation level. |
| **SQL Server** | Locking truyền thống; có READ COMMITTED SNAPSHOT và SNAPSHOT tùy cấu hình; SERIALIZABLE dùng khóa phạm vi trong các trường hợp phù hợp. | `NOLOCK` có thể đọc dữ liệu chưa commit; kiểm tra RCSI/SNAPSHOT ở database. |
| **SQLite** | Nhiều reader có thể đọc; writer được điều phối với giới hạn một writer tại một thời điểm; WAL thay đổi tương tác reader/writer. | Không có `FOR UPDATE`; thử `BEGIN IMMEDIATE`, busy timeout và retry. |
| **Oracle Database** | MVCC/read consistency; khóa hàng và mức cô lập riêng; SERIALIZABLE có thể trả lỗi khi xung đột. | Kiểm tra snapshot, khóa và retry theo mã lỗi Oracle. |

Đây là tóm tắt định hướng, không thay tài liệu chính thức theo phiên bản và cấu hình. Cùng tên isolation level không đảm bảo mọi chi tiết khóa, snapshot và lỗi giống nhau.

## 17. Lựa chọn mức cô lập theo nghiệp vụ

Không có một mức isolation duy nhất tối ưu cho mọi câu SQL.

| Nhu cầu | Cơ chế có thể cân nhắc | Vì sao |
|---|---|---|
| Hiển thị danh sách cập nhật gần nhất | READ COMMITTED hoặc snapshot phù hợp | Có thể chấp nhận dữ liệu thay đổi giữa các lần tải. |
| Cập nhật một hàng không ghi đè thay đổi mới | Optimistic version hoặc khóa hàng | Phát hiện/điều phối xung đột trực tiếp. |
| Trừ tồn kho không âm | UPDATE có điều kiện trong transaction | Kiểm tra và trừ ở cùng thao tác. |
| Giữ một ghế duy nhất | UNIQUE/PK trên event + seat | DBMS bảo vệ xung đột duy nhất. |
| Đọc báo cáo nhiều bảng tại cùng một snapshot | Snapshot transaction hoặc mức phù hợp | Tránh read skew giữa các câu đọc. |
| Bảo vệ quy tắc liên hàng như write skew | SERIALIZABLE hoặc khóa điều phối chung | Ngăn hai transaction cùng phá bất biến. |
| Chuyển tiền giữa hai tài khoản | Transaction, khóa hàng theo thứ tự, ghi sổ | Cần cập nhật tất cả thành phần cùng thành công. |
| Chỉnh sửa tài liệu từ nhiều người | Optimistic locking | Xung đột được phát hiện tại lúc lưu. |

Cần cân nhắc throughput, độ trễ, tỷ lệ retry và mức thiệt hại nếu dữ liệu sai. **Isolation cao hơn có thể làm tăng chờ hoặc số lần transaction bị hủy**, nhưng isolation thấp hơn cũng có thể cho phép những lịch không phù hợp nghiệp vụ.

## 18. Kiểm thử tình huống đồng thời

### 18.1. Hai session độc lập là điều bắt buộc

Nhiều lỗi chỉ xuất hiện khi hai kết nối thật sự hoạt động đồng thời. Chạy tuần tự hai lần trong một cửa sổ SQL không kiểm tra được race condition.

Một ca kiểm thử tốt xác định:

- Dữ liệu ban đầu.
- Session A và B.
- Điểm đồng bộ để cả hai cùng đọc hoặc giữ khóa trước khi tiếp tục.
- Thao tác và commit/rollback của mỗi session.
- Kết quả cuối cùng và bất biến cần giữ.
- Lỗi dự kiến, số hàng cập nhật và số lần retry.

### 18.2. Lịch kiểm thử cho lost update

Dữ liệu đầu vào: `balance = 1000`, hai phiên muốn cộng lần lượt 100 và 200.

| Bước | Session A | Session B |
|---|---|---|
| 1 | Đọc balance = 1000 | |
| 2 | | Đọc balance = 1000 |
| 3 | Ghi 1100 | |
| 4 | | Ghi 1200 |
| 5 | COMMIT | |
| 6 | | COMMIT |

Nếu ứng dụng dùng giá trị tuyệt đối từ lần đọc cũ, kết quả cuối 1200, mất khoản cộng 100. Nếu dùng `SET balance = balance + :amount`, kết quả mong đợi là 1300 khi cả hai giao dịch thành công.

### 18.3. Lịch kiểm thử hàng cuối

Dữ liệu ban đầu `available = 1`. Hai session cùng thử trừ 1 bằng UPDATE có điều kiện.

Kết quả mong đợi:

- Một session cập nhật 1 hàng.
- Session còn lại cập nhật 0 hàng sau khi điều kiện được đánh giá trên trạng thái thích hợp.
- Số lượng cuối là 0.
- Chỉ một đơn được tạo và xác nhận.
- Nếu chèn đơn thất bại ở session thắng, rollback trả tồn kho về 1.

### 18.4. Dùng barrier thay vì chỉ dùng sleep

Trong test tự động, nên dùng **barrier/latch** hoặc điều phối từ test harness để hai session dừng đúng điểm mong muốn. Lệnh `SLEEP` tùy DBMS có thể hữu ích để tái hiện, nhưng thời gian chờ cố định không đảm bảo lịch thực thi chính xác trên mọi máy.

Không viết test chỉ dựa vào “hai luồng chạy nhanh cùng lúc” rồi hy vọng lỗi xuất hiện. Test phải điều khiển được thứ tự cần kiểm tra.

### 18.5. Danh sách ca kiểm thử hồi quy

| Ca | Mục tiêu | Kết quả cần bảo đảm |
|---|---|---|
| C01 | Hai cập nhật cùng hàng | Không mất cập nhật ngoài hợp đồng. |
| C02 | Đọc khi transaction khác chưa commit | Không có dirty read ở mức được chọn. |
| C03 | Đọc lại cùng hàng | Hành vi đúng theo isolation level. |
| C04 | Truy vấn lại cùng predicate | Hành vi phantom đúng theo isolation level. |
| C05 | Đọc hai tài khoản trong lúc chuyển tiền | Báo cáo không ghép snapshot lệch nếu yêu cầu nhất quán. |
| C06 | Write skew trên nhiều hàng | Bất biến liên hàng vẫn được giữ. |
| C07 | Khóa hàng theo thứ tự ngược | Deadlock được xử lý, không làm mất nghiệp vụ. |
| C08 | Cạnh tranh ghế cuối | Chỉ một reservation cho khóa duy nhất. |
| C09 | Retry sau serialization failure | Toàn bộ transaction được chạy lại an toàn. |
| C10 | Timeout khi commit | Tra cứu idempotency trước khi tạo lại. |
| C11 | Transaction dài | Đo được chờ khóa và tác động đến throughput. |
| C12 | Nhiều hàng trong một đơn | Tất cả cùng commit hoặc rollback theo quy tắc. |

## 19. Quan sát sự cố đồng thời trong vận hành

Khi người dùng báo “lúc được lúc không”, cần kiểm tra dữ liệu và dấu vết thực thi, không chỉ đọc câu SQL.

### 19.1. Các chỉ số nên theo dõi

- Số transaction đang mở và thời gian transaction dài nhất.
- Số lượng lock wait, thời gian chờ và hàng/bảng thường bị tranh chấp.
- Số deadlock theo khoảng thời gian.
- Số lỗi serialization và tỷ lệ retry thành công.
- Số timeout và lỗi khi commit.
- Throughput đọc/ghi, độ trễ p50/p95/p99.
- Connection pool bận và số kết nối đang chờ.
- Các hàng điểm nóng, ví dụ sản phẩm bán chạy hoặc một bản ghi tổng hợp.
- Tỷ lệ vi phạm constraint và số lần cập nhật 0 hàng do điều kiện nghiệp vụ.

### 19.2. Nhật ký phải đủ để tái dựng

Log ứng dụng nên ghi định danh request/transaction, thao tác nghiệp vụ, thời gian bắt đầu/kết thúc, số hàng ảnh hưởng, loại lỗi và số lần retry. Không ghi mật khẩu, token hoặc toàn bộ dữ liệu nhạy cảm.

Nếu DBMS cung cấp lock monitoring, deadlock graph hoặc transaction log phù hợp, hãy dùng chúng để xác định chu trình chờ và câu lệnh gây tranh chấp. Đừng suy ra deadlock chỉ từ việc request bị chậm; có thể đó là lock contention hoặc I/O.

### 19.3. Một lỗi đồng thời có thể bị che bởi dữ liệu cuối

Ví dụ hai giao dịch cùng đặt hàng cuối cùng nhưng bảng tồn kho vẫn bằng 0. Nhìn riêng cột tồn kho, dữ liệu có vẻ hợp lệ. Cần đối soát:

- Có bao nhiêu đơn đã giữ hàng?
- Tổng số lượng đã giữ có vượt số lượng khả dụng ban đầu không?
- Có transaction rollback nhưng ngoại tác bên ngoài đã hoàn tất không?
- Có retry tạo bản ghi trùng do thiếu idempotency không?

Vì vậy **kiểm tra bất biến ở cấp nghiệp vụ** quan trọng không kém kiểm tra constraint trên từng bảng.

## 20. Những lỗi thường gặp khi xử lý truy cập đồng thời

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| SELECT kiểm tra tồn kho rồi UPDATE bằng giá trị ứng dụng tính từ trước | Lost update hoặc bán vượt hàng. | UPDATE có điều kiện hoặc khóa trong transaction. |
| Cho rằng CHECK trên một cột bảo vệ quy tắc nhiều hàng | Mỗi hàng hợp lệ nhưng tổng thể sai. | UNIQUE, SERIALIZABLE, khóa điều phối hoặc mô hình lại. |
| Dùng READ UNCOMMITTED cho báo cáo quan trọng | Có thể đọc dữ liệu chưa commit ở DBMS hỗ trợ. | Dùng isolation phù hợp và hiểu MVCC. |
| Tăng isolation level cho mọi giao dịch | Chờ khóa, retry và chi phí tăng. | Chọn theo bất biến cụ thể. |
| Giữ khóa trong lúc gọi API bên ngoài | Tăng lock contention và deadlock. | Transaction ngắn, outbox/saga. |
| Khóa nhiều hàng theo thứ tự khác nhau | Deadlock. | Quy định thứ tự khóa nhất quán. |
| Retry chỉ câu lệnh cuối | Dữ liệu không phản ánh lại toàn bộ nghiệp vụ. | Retry toàn transaction sau rollback. |
| Retry không giới hạn | Tải tăng khi DBMS đang quá tải. | Giới hạn số lần, backoff và jitter. |
| Coi 0 hàng UPDATE là lỗi kỹ thuật | Bỏ qua kết quả nghiệp vụ như hết hàng hoặc version cũ. | Phân loại kết quả theo hợp đồng. |
| Dùng sleep để giả lập mọi lịch đồng thời | Test không ổn định. | Dùng barrier và hai kết nối được điều khiển. |
| Chỉ kiểm tra dữ liệu cuối trong một bảng | Bỏ sót bất biến xuyên bảng. | Đối soát ở cấp nghiệp vụ, đơn, tồn kho, sổ giao dịch. |
| Cho rằng MVCC loại bỏ mọi khóa | Xung đột ghi và write skew vẫn có thể xảy ra. | Kết hợp snapshot, khóa, constraint và isolation. |

## 21. Quy trình chọn cách kiểm soát đồng thời

Khi một nghiệp vụ có nhiều người cùng đọc/ghi, hãy đi theo thứ tự:

1. **Viết bất biến nghiệp vụ:** số dư không âm, mỗi ghế chỉ có một người, ít nhất một bác sĩ trực, tổng hàng giữ không vượt tồn.
2. **Xác định phạm vi dữ liệu:** một hàng, nhiều hàng, một bảng hay nhiều bảng.
3. **Liệt kê lịch xen kẽ có thể xảy ra:** hai giao dịch cùng đọc, cùng ghi, đọc rồi ghi, cập nhật các hàng khác nhau.
4. **Chọn cơ chế phù hợp:** constraint, atomic update, optimistic version, row lock, predicate/range lock hoặc SERIALIZABLE.
5. **Xác định transaction boundary:** những thao tác nào phải cùng commit/rollback.
6. **Quy định kết quả xung đột:** chờ, từ chối, tải lại, yêu cầu người dùng giải quyết hay retry.
7. **Kiểm thử hai hoặc nhiều session:** điều khiển thứ tự, xác minh kết quả và bất biến.
8. **Đo dưới tải đại diện:** lock wait, deadlock, retry, throughput và độ trễ.
9. **Theo dõi khi vận hành:** log định danh giao dịch, mã lỗi và số hàng ảnh hưởng.
10. **Rà soát khi thay DBMS hoặc isolation:** hành vi khóa/snapshot có thể đổi.

### Sơ đồ lựa chọn khái quát

```mermaid
flowchart TD
    A["Xác định bất biến nghiệp vụ"] --> B{"Có thể biểu diễn bằng constraint?"}
    B -->|"Có"| C["PK / UNIQUE / FK / CHECK"]
    B -->|"Không"| D{"Quy tắc nằm trên một hàng?"}
    D -->|"Có"| E["Atomic UPDATE hoặc optimistic version"]
    D -->|"Nhiều hàng"| F{"Có thể khóa phạm vi chung?"}
    F -->|"Có"| G["Pessimistic lock và transaction"]
    F -->|"Không / phức tạp"| H["Xem xét SERIALIZABLE hoặc thiết kế lại"]
    C --> I["Kiểm thử nhiều session"]
    E --> I
    G --> I
    H --> I
    I --> J["Đo lock wait, retry, deadlock và bất biến"]
```

Sơ đồ là gợi ý bắt đầu, không thay việc phân tích cụ thể. Một bài toán có thể cần phối hợp nhiều cơ chế.

## 22. Bài tập tình huống

**Tình huống 1 — Lost update.** Hai nhân viên cùng mở một hồ sơ có phiên bản 5. Người thứ nhất sửa địa chỉ, người thứ hai sửa số điện thoại. Cả hai gửi toàn bộ hồ sơ cũ kèm một trường đã sửa và cùng UPDATE. Có nguy cơ gì?

**Gợi ý:** lần ghi sau có thể ghi đè trường người trước đã thay đổi nếu ứng dụng gửi lại cả hàng từ snapshot cũ. Dùng cập nhật theo cột cần đổi, optimistic version hoặc cơ chế hợp nhất có kiểm soát.

**Tình huống 2 — Dirty read.** T1 trừ tiền tài khoản rồi chưa commit. T2 đọc số dư mới và cấp một khoản tín dụng. Sau đó T1 rollback. T2 đã mắc lỗi gì?

**Gợi ý:** dirty read; T2 đã dựa vào dữ liệu chưa commit. Chọn mức cô lập không cho đọc bẩn và tránh các tùy chọn cho phép đọc không xác nhận.

**Tình huống 3 — Non-repeatable read.** T1 đọc trạng thái đơn là NEW, T2 chuyển sang PAID và commit, T1 đọc lại thấy PAID. Đây là hiện tượng gì?

**Gợi ý:** cùng một hàng có giá trị khác ở lần đọc thứ hai, tức non-repeatable read. Cần xác định transaction có cần snapshot ổn định hay phải quan sát trạng thái mới nhất.

**Tình huống 4 — Phantom.** T1 đếm 10 đơn có tổng tiền trên 1 triệu. T2 chèn đơn thứ 11 thỏa điều kiện và commit. T1 chạy lại truy vấn được 11. Đây là gì?

**Gợi ý:** phantom read vì tập hàng thỏa predicate đã thay đổi.

**Tình huống 5 — Read skew.** Một báo cáo đọc số dư tài khoản A trước khi chuyển tiền, rồi đọc B sau khi chuyển tiền. Tổng hiển thị không khớp bất kỳ trạng thái thực nào. Cần thay đổi gì?

**Gợi ý:** đọc cả dữ liệu trong cùng snapshot transaction hoặc một câu truy vấn nhất quán, theo cơ chế DBMS và yêu cầu báo cáo.

**Tình huống 6 — Write skew.** Hai bác sĩ trực đều đọc thấy còn người kia trực rồi mỗi người tắt trạng thái trực của mình. Từng UPDATE thành công nhưng cuối cùng không ai trực. Khóa từng hàng đã đủ chưa?

**Gợi ý:** chưa. Hai giao dịch ghi hai hàng khác nhau; cần serializable, khóa hàng điều phối chung hoặc mô hình constraint phù hợp để bảo vệ quy tắc liên hàng.

**Tình huống 7 — Deadlock.** T1 khóa tài khoản 10 rồi yêu cầu 20. T2 khóa 20 rồi yêu cầu 10. Cần sửa điều gì?

**Gợi ý:** thống nhất thứ tự khóa, chẳng hạn luôn khóa ID tăng dần; vẫn phải có xử lý deadlock và retry toàn transaction.

**Tình huống 8 — Lock contention.** Một tác vụ tổng hợp giữ khóa trên hàng thống kê suốt 30 giây. Mọi giao dịch ghi đơn đều phải chờ hàng đó. Đây có nhất thiết là deadlock không?

**Gợi ý:** không. Đây có thể là lock contention: nhiều giao dịch chờ một khóa mà không có chu trình chờ. Cần rút ngắn transaction hoặc thay đổi cách cập nhật thống kê.

**Tình huống 9 — Cập nhật tồn kho.** Câu UPDATE có điều kiện trả 0 hàng. Ứng dụng nên tự động lặp lại vô hạn đến khi có hàng không?

**Gợi ý:** không. 0 hàng có thể có nghĩa hết hàng hoặc sản phẩm không tồn tại; đây là kết quả nghiệp vụ. Retry chỉ khi có lý do cụ thể và giới hạn rõ.

**Tình huống 10 — SERIALIZABLE.** Ứng dụng dùng mức Serializable và đôi khi nhận lỗi serialization. Có phải DBMS làm sai dữ liệu?

**Gợi ý:** không nhất thiết. DBMS có thể chủ động hủy một transaction để ngăn lịch không tuần tự hóa. Ứng dụng cần rollback và retry toàn bộ transaction an toàn.

**Tình huống 11 — MVCC.** Nhóm phát triển cho rằng PostgreSQL dùng MVCC nên không cần quan tâm khóa. Hai giao dịch cùng cập nhật một sản phẩm vẫn có thể phải chờ nhau không?

**Gợi ý:** có. MVCC hỗ trợ nhiều phiên bản và đọc, nhưng các cập nhật cùng hàng vẫn cần phối hợp. MVCC cũng không tự loại bỏ write skew.

**Tình huống 12 — SQLite.** Một ứng dụng di động dùng SQLite và gặp lỗi database busy khi hai luồng ghi cùng lúc. Có nên thêm `SELECT FOR UPDATE`?

**Gợi ý:** không, SQLite không hỗ trợ cú pháp đó như PostgreSQL/MySQL. Cần hiểu mô hình writer, transaction, `BEGIN IMMEDIATE`, busy timeout và cách retry phù hợp.

**Tình huống 13 — Hủy đơn lặp.** Hai yêu cầu cùng hủy một đơn đang chờ và đều hoàn kho. Làm sao tránh cộng hàng hai lần?

**Gợi ý:** chuyển trạng thái bằng UPDATE có điều kiện từ PENDING sang CANCELLED; chỉ transaction cập nhật đúng một hàng mới hoàn kho, cùng transaction. Yêu cầu thứ hai thấy không có chuyển trạng thái thành công nên không hoàn thêm.

**Tình huống 14 — Đọc báo cáo và đọc bẩn.** Một nhóm muốn dùng `NOLOCK` trên SQL Server để báo cáo không chờ giao dịch ghi. Rủi ro là gì?

**Gợi ý:** có thể đọc dữ liệu chưa commit, bỏ sót hoặc đọc trạng thái không nhất quán theo hành vi locking. Cần xem xét READ COMMITTED SNAPSHOT/SNAPSHOT hoặc thiết kế báo cáo phù hợp thay vì mặc định dùng NOLOCK.

**Tình huống 15 — Kiểm thử race condition.** Hai test thread cùng chạy câu đặt hàng, nhưng lỗi chưa từng xuất hiện trong CI. Điều gì cần cải thiện?

**Gợi ý:** test có thể chưa đồng bộ được thời điểm hai phiên đọc/ghi. Dùng hai kết nối độc lập và barrier/latch để điều khiển lịch; kiểm tra số đơn, tồn kho và bất biến sau commit.

## Tổng kết

**Các tình huống xen kẽ khi nhiều người đọc và ghi cùng dữ liệu** có thể tạo ra lost update, dirty read, non-repeatable read, phantom, read skew, write skew, deadlock và lock contention. Những vấn đề này không chỉ xuất hiện khi một hàng bị ghi đồng thời; chúng còn có thể phát sinh từ nhiều hàng cùng tham gia một quy tắc nghiệp vụ.

Không có một mẹo duy nhất giải quyết mọi trường hợp. **Constraint** bảo vệ những quy tắc có thể khai báo ở schema; **cập nhật nguyên tử** tránh khoảng trống giữa kiểm tra và ghi; **optimistic locking** phát hiện dữ liệu đã đổi; **pessimistic locking** điều phối các giao dịch cạnh tranh; **isolation level và serializability** kiểm soát lịch thực thi tổng thể; **transaction** giữ những thay đổi liên quan cùng thành công hoặc cùng thất bại.

Khi thiết kế, hãy bắt đầu từ **bất biến nghiệp vụ**, mô phỏng những lịch xen kẽ có thể xảy ra, chọn cơ chế phù hợp với DBMS, rồi kiểm thử bằng nhiều session thực sự. Khi vận hành, theo dõi chờ khóa, deadlock, serialization failure, retry và các đối soát ở cấp nghiệp vụ. Làm như vậy giúp hệ thống phục vụ nhiều người cùng lúc mà vẫn bảo vệ được tính đúng đắn của dữ liệu.

