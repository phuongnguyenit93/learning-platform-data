# Chế độ tự xác nhận (autocommit) và giao dịch tường minh

> **Chương:** Giao dịch  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một khách hàng chuyển 100.000 VND từ tài khoản A sang tài khoản B. Hệ thống phải trừ tiền ở A và cộng tiền vào B. Nếu thao tác trừ tiền thành công nhưng thao tác cộng tiền thất bại, tổng tiền trong hệ thống sẽ bị sai. Vì vậy, hai thay đổi cần được xem như **một đơn vị công việc**: hoặc cùng thành công, hoặc cùng bị hủy.

Đây là lý do cơ sở dữ liệu quan hệ có **giao dịch (transaction)**. Khi làm việc với SQL, bạn thường gặp hai cách quản lý ranh giới giao dịch:

- **Autocommit (tự xác nhận):** mỗi câu lệnh được thực hiện như một giao dịch riêng và tự động commit khi thành công, theo chế độ của client/driver hoặc công cụ kết nối.
- **Giao dịch tường minh (explicit transaction):** ứng dụng hoặc người dùng chủ động mở giao dịch, chạy một hay nhiều câu lệnh, rồi xác nhận bằng `COMMIT` hoặc hủy bằng `ROLLBACK`.

Hai cách đều hữu ích. Autocommit thuận tiện cho thao tác độc lập; giao dịch tường minh cần thiết khi nhiều thao tác phải giữ tính nhất quán cùng nhau. Chọn sai ranh giới có thể gây mất dữ liệu, cập nhật một phần, giữ khóa quá lâu hoặc khiến ứng dụng báo thành công khi nghiệp vụ thực tế chưa hoàn tất.

Bài học này thuộc mô-đun **DATABASE_FUNDAMENTALS**, kết nối với SQL, khóa và ràng buộc toàn vẹn, giao dịch ACID, truy cập đồng thời, hệ quản trị cơ sở dữ liệu và vận hành dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích autocommit và giao dịch tường minh khác nhau ở đâu.
2. Phân biệt **một câu lệnh được tự commit** với **nhiều câu lệnh thuộc cùng một giao dịch**.
3. Sử dụng `BEGIN`, `COMMIT`, `ROLLBACK` và `SAVEPOINT` trong PostgreSQL.
4. Giải thích cách xử lý lỗi khi câu lệnh thất bại trong giao dịch đang mở.
5. Chọn ranh giới giao dịch cho nghiệp vụ nhiều bước như chuyển tiền, đặt chỗ hoặc tạo đơn.
6. Hiểu ảnh hưởng của khóa, mức cô lập, thời gian giữ giao dịch và các yêu cầu retry.
7. Nhận diện khác biệt về autocommit và DDL giữa các DBMS, driver và công cụ.
8. Xây dựng quy trình kiểm tra kết quả, rollback và phục hồi khi kết nối bị gián đoạn.

## 1. Giao dịch là gì?

**Giao dịch** là một nhóm thao tác cơ sở dữ liệu được quản lý như một đơn vị logic. Tùy kết quả, DBMS xác nhận các thay đổi hoặc hoàn tác chúng.

Ví dụ chuyển tiền gồm:

1. Kiểm tra tài khoản gửi có tồn tại và đủ số dư.
2. Trừ tiền tài khoản gửi.
3. Cộng tiền tài khoản nhận.
4. Ghi nhận giao dịch chuyển tiền nếu hệ thống có bảng lịch sử.
5. Xác nhận tất cả thay đổi.

Nếu bước 3 hoặc bước 4 thất bại, hệ thống không được để lại kết quả chỉ trừ tiền ở tài khoản gửi. Một giao dịch tường minh giúp gom các thao tác vào cùng một ranh giới commit/rollback.

### 1.1. Bốn tính chất ACID

| Tính chất | Tên | Ý nghĩa |
|---|---|---|
| **A** | Atomicity — nguyên tử | Các thay đổi trong giao dịch cùng được xác nhận hoặc bị hủy theo cơ chế giao dịch |
| **C** | Consistency — nhất quán | Giao dịch phải giữ các ràng buộc và bất biến dữ liệu đã được định nghĩa |
| **I** | Isolation — cô lập | Các giao dịch đồng thời được điều phối theo mức cô lập; kết quả quan sát phụ thuộc mức này |
| **D** | Durability — bền vững | Thay đổi đã commit được duy trì theo cơ chế lưu trữ và khôi phục của DBMS |

ACID không có nghĩa DBMS tự hiểu mọi quy tắc nghiệp vụ. Ví dụ, DBMS có thể kiểm tra `balance >= 0` nếu có `CHECK` phù hợp, nhưng nó không tự biết “mỗi khách chỉ được chuyển tối đa 5 lần trong một ngày” nếu quy tắc đó chưa được mô hình hóa và thực thi.

### 1.2. Ranh giới giao dịch quan trọng hơn số lượng câu lệnh

Một giao dịch có thể chỉ chứa **một câu lệnh**, hoặc có nhiều câu lệnh. Một câu `INSERT` nhiều hàng vẫn là một câu lệnh duy nhất; nếu câu lệnh thất bại, DBMS xử lý tính nguyên tử của câu lệnh theo quy tắc hệ quản trị.

Điều cần phân biệt:

- **Một câu lệnh:** một đơn vị thực thi SQL.
- **Một giao dịch:** ranh giới commit/rollback bao quanh một hay nhiều thao tác.
- **Một yêu cầu nghiệp vụ:** có thể bao gồm nhiều giao dịch và cả thao tác ngoài DBMS; không phải lúc nào cũng tương đương một transaction SQL.

Nếu một yêu cầu nghiệp vụ gửi email sau khi commit, `ROLLBACK` của SQL không thể thu hồi email đã gửi. Khi đó cần thiết kế tích hợp riêng.

## 2. Autocommit: mỗi câu lệnh tự xác nhận

**Autocommit** là chế độ trong đó mỗi câu lệnh được chạy như một giao dịch độc lập và được tự động xác nhận khi thành công, nếu không có giao dịch tường minh đang mở.

Ví dụ:

```sql
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2;
```

Nếu kết nối chạy ở chế độ autocommit và không mở giao dịch tường minh, hai câu `UPDATE` này thường được commit **riêng biệt**:

- Câu đầu thành công → thay đổi ở tài khoản 1 được commit.
- Câu thứ hai thất bại → thay đổi ở tài khoản 1 vẫn đã commit.

Kết quả là tiền có thể bị trừ khỏi tài khoản gửi mà chưa được cộng vào tài khoản nhận. Đây là lỗi **ranh giới giao dịch không phù hợp**.

### 2.1. Autocommit không có nghĩa “không có transaction”

Trong PostgreSQL, mỗi câu lệnh SQL chạy ngoài một transaction block vẫn được thực thi trong một giao dịch ngầm định. Khi câu lệnh kết thúc, giao dịch ngầm định đó được commit hoặc rollback.

Từ **autocommit** thường mô tả hành vi của client, driver hoặc công cụ kết nối: client tự xác nhận từng câu lệnh sau khi chạy thành công. Vì vậy:

- Autocommit **không loại bỏ** cơ chế giao dịch của DBMS.
- Nó quyết định **ranh giới commit mặc định** khi ứng dụng không mở giao dịch tường minh.
- Cài đặt có thể thuộc về kết nối/driver, không nhất thiết là một tùy chọn SQL giống nhau ở mọi DBMS.

### 2.2. Khi autocommit phù hợp

Autocommit thường phù hợp cho các thao tác độc lập:

- Đọc một danh sách đơn hàng bằng một câu `SELECT`.
- Thêm một bản ghi cấu hình không phụ thuộc thao tác ghi khác.
- Cập nhật một trường đơn lẻ mà không cần phối hợp nhiều bảng.
- Chạy một câu lệnh DML có điều kiện, với ràng buộc và hậu điều kiện đã rõ.
- Thực hiện truy vấn khám phá dữ liệu trong môi trường phù hợp.

Ví dụ cập nhật trạng thái một đơn bằng một câu lệnh:

```sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 1001
  AND status = 'DRAFT'
RETURNING order_id, status;
```

Câu lệnh này tự nó thực hiện một cập nhật có điều kiện. Nếu chỉ cần thay đổi trạng thái của một hàng và không có thao tác khác phải cùng commit, autocommit có thể đủ. Ứng dụng vẫn phải kiểm tra số hàng trả về: **0 hàng** có thể nghĩa là không tìm thấy đơn hoặc trạng thái hiện tại không còn là `DRAFT`.

### 2.3. Một câu lệnh nhiều hàng vẫn có thể nguyên tử

Ví dụ:

```sql
INSERT INTO students (full_name, email)
VALUES
    ('An', 'an@example.test'),
    ('Bình', 'binh@example.test');
```

Đây là một câu `INSERT` nhiều hàng. Trong PostgreSQL, câu lệnh được xử lý nguyên tử: nếu vi phạm ràng buộc làm câu lệnh thất bại, câu lệnh không để lại một phần các hàng đã chèn như thể thành công một nửa.

Nhưng nếu chia thành hai câu `INSERT` riêng và autocommit bật, câu đầu có thể đã commit trước khi câu thứ hai thất bại. Khi cần cả hai hàng cùng xuất hiện hoặc cùng không xuất hiện, hãy dùng một câu lệnh phù hợp hoặc giao dịch tường minh.

## 3. Giao dịch tường minh: chủ động mở và đóng

Giao dịch tường minh cho phép nhóm nhiều câu lệnh thành một đơn vị. Trong PostgreSQL, các lệnh cơ bản là:

| Lệnh | Chức năng |
|---|---|
| `BEGIN` hoặc `START TRANSACTION` | Mở transaction block |
| `COMMIT` | Xác nhận các thay đổi trong giao dịch |
| `ROLLBACK` | Hủy các thay đổi chưa commit |
| `SAVEPOINT` | Đặt mốc có thể quay lại bên trong giao dịch |
| `ROLLBACK TO SAVEPOINT` | Hoàn tác phần sau savepoint |
| `RELEASE SAVEPOINT` | Giải phóng savepoint, không commit toàn giao dịch |

Cấu trúc cơ bản:

```sql
BEGIN;

-- Một hoặc nhiều câu lệnh SQL
UPDATE ...;
INSERT ...;

COMMIT;
```

Nếu có lỗi cần hủy các thay đổi chưa commit:

```sql
BEGIN;

UPDATE ...;
INSERT ...;

ROLLBACK;
```

**Không phải cứ viết `BEGIN` là dữ liệu đã được xác nhận.** Thay đổi chỉ trở thành chính thức khi giao dịch commit thành công.

### 3.1. Ví dụ giao dịch cập nhật hai bảng

Giả sử một đơn hàng được xác nhận và hệ thống ghi thêm một dòng nhật ký. Cả trạng thái đơn và nhật ký cần cùng thành công:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = 1001
  AND status = 'DRAFT';

INSERT INTO order_status_history
    (order_id, old_status, new_status, changed_at)
VALUES
    (1001, 'DRAFT', 'CONFIRMED', CURRENT_TIMESTAMP);

COMMIT;
```

Đây là **mẫu cấu trúc**. Hệ thống thực tế phải kiểm tra câu `UPDATE` có ảnh hưởng đúng một hàng trước khi chèn lịch sử. Nếu không, không được tự ghi một sự kiện xác nhận khi trạng thái chưa đổi. Ứng dụng có thể đọc số hàng ảnh hưởng và rollback nếu hậu điều kiện không đạt.

### 3.2. COMMIT và ROLLBACK

`COMMIT` xác nhận thay đổi trong giao dịch nếu mọi điều kiện và kiểm tra commit đều thành công. Sau commit, giao dịch kết thúc.

`ROLLBACK` hủy thay đổi chưa commit trong giao dịch. Sau rollback, giao dịch kết thúc; muốn tiếp tục cần mở giao dịch mới.

Ví dụ:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50000
WHERE account_id = 1;

-- Kiểm tra thấy yêu cầu không hợp lệ:
ROLLBACK;
```

Số dư sau rollback trở về giá trị trước giao dịch, nếu đây là bảng transactional và thao tác nằm trong cùng transaction.

**Lưu ý:** nếu client đã commit rồi, một lệnh rollback sau đó không thể “quay ngược” thay đổi đã commit. Muốn sửa sai sau commit cần một giao dịch bù trừ (compensating transaction) hoặc thao tác nghiệp vụ mới.

## 4. Ví dụ xuyên suốt: chuyển tiền an toàn

Ta tạo bảng tài khoản trong PostgreSQL để minh họa:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name VARCHAR(120) NOT NULL,
    balance NUMERIC(18,2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 500000),
    (2, 'Bình', 200000);
```

Giả sử cần chuyển **100.000 VND** từ tài khoản 1 sang tài khoản 2. Sau khi thành công, số dư kỳ vọng:

| Tài khoản | Trước | Thay đổi | Sau |
|---|---:|---:|---:|
| An | 500.000 | −100.000 | 400.000 |
| Bình | 200.000 | +100.000 | 300.000 |
| **Tổng** | **700.000** | **0** | **700.000** |

### 4.1. Điều gì sai nếu dùng autocommit cho hai câu riêng?

```sql
-- Minh họa tình huống rủi ro nếu autocommit bật:
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1
  AND balance >= 100000;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 999;
```

Câu đầu có thể thành công và commit; câu thứ hai không tìm thấy tài khoản nhận nên ảnh hưởng 0 hàng. Tiền đã bị trừ nhưng không được cộng vào đâu.

Điều này không phải lỗi của autocommit. Autocommit đang thực hiện đúng chính sách: **mỗi câu lệnh là một đơn vị độc lập**. Sai lầm nằm ở chỗ nghiệp vụ chuyển tiền cần hai thay đổi cùng thành công/thất bại nhưng ứng dụng lại chia chúng thành hai giao dịch.

### 4.2. Gom hai cập nhật trong một giao dịch

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1
  AND balance >= 100000
RETURNING account_id, balance;

-- Ứng dụng phải kiểm tra đúng 1 hàng được trả về.
-- Nếu không: ROLLBACK và dừng quy trình.

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2
RETURNING account_id, balance;

-- Ứng dụng phải kiểm tra đúng 1 hàng được trả về.
-- Nếu không: ROLLBACK và dừng quy trình.

COMMIT;
```

Cách hiểu:

1. `BEGIN` mở giao dịch.
2. Cập nhật tài khoản gửi chỉ khi số dư đủ.
3. Ứng dụng kiểm tra cập nhật tài khoản gửi có đúng một hàng.
4. Cập nhật tài khoản nhận.
5. Ứng dụng kiểm tra tài khoản nhận có đúng một hàng.
6. Chỉ khi cả hai bước đều đạt mới `COMMIT`.

Nếu bước đầu ảnh hưởng 0 hàng, có thể tài khoản gửi không tồn tại hoặc không đủ số dư. Nếu bước sau ảnh hưởng 0 hàng, tài khoản nhận có thể không tồn tại. Ứng dụng phải `ROLLBACK` thay vì commit một giao dịch không hoàn chỉnh.

**Các dòng kiểm tra trong chú thích là logic ứng dụng**, không phải câu lệnh SQL tự thực thi. Không được gửi tất cả câu lệnh rồi luôn commit bất kể kết quả. Một cách triển khai khác là đóng gói quy trình trong thủ tục/hàm có kiểm tra và xử lý lỗi ở DBMS.

### 4.3. Kiểm tra kết quả sau commit

```sql
SELECT account_id, owner_name, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;
```

Sau khi commit thành công, số dư phải là **400.000 VND** và **300.000 VND**. Nếu rollback, số dư phải giữ nguyên **500.000 VND** và **200.000 VND**.

Trong môi trường thực tế, cần ghi thêm bản ghi lịch sử chuyển tiền với mã giao dịch duy nhất, tài khoản gửi/nhận, số tiền, thời điểm và trạng thái. Bảng lịch sử phải được cập nhật trong **cùng giao dịch** nếu yêu cầu đảm bảo mọi chuyển tiền thành công đều có nhật ký nội bộ tương ứng.

## 5. Xử lý lỗi trong giao dịch đang mở

Hành vi sau lỗi phụ thuộc DBMS. Trong PostgreSQL, khi một câu lệnh trong transaction block thất bại, giao dịch thường chuyển sang **trạng thái lỗi (aborted)**. Các câu lệnh tiếp theo không thể tiếp tục như bình thường cho đến khi rollback toàn bộ hoặc quay lại savepoint hợp lệ.

Ví dụ:

```sql
BEGIN;

INSERT INTO students (full_name, email)
VALUES ('An', 'an@example.test');

-- Nếu email đã tồn tại, câu INSERT vi phạm UNIQUE.
INSERT INTO students (full_name, email)
VALUES ('An khác', 'an@example.test');

-- Trong PostgreSQL, giao dịch đã ở trạng thái lỗi.
-- Câu lệnh bình thường tiếp theo sẽ không chạy như mong muốn.
SELECT COUNT(*) FROM students;

ROLLBACK;
```

Sau khi câu lệnh thứ hai vi phạm `UNIQUE`, transaction block bị đánh dấu lỗi. Lệnh `ROLLBACK` hủy cả câu lệnh đầu đã chạy trong giao dịch đó.

Nếu cùng hai câu `INSERT` chạy độc lập với autocommit bật, câu đầu có thể đã commit trước khi câu thứ hai thất bại. Đây là khác biệt quan trọng về phạm vi rollback.

### 5.1. Lỗi trong autocommit

Khi mỗi câu lệnh là một transaction riêng:

- Một câu lệnh thất bại được rollback theo cơ chế DBMS.
- Các câu lệnh trước đó đã commit không tự động bị hủy.
- Ứng dụng có thể tiếp tục gửi câu lệnh khác trên kết nối, tùy driver và trạng thái phiên.

Autocommit giảm nguy cơ quên đóng transaction tường minh, nhưng không bảo vệ một quy trình nhiều bước khỏi cập nhật dở dang.

### 5.2. Lỗi trong giao dịch tường minh

Trong PostgreSQL:

- Nếu một câu lệnh thất bại, giao dịch chuyển sang trạng thái lỗi.
- Cần `ROLLBACK` hoặc `ROLLBACK TO SAVEPOINT` phù hợp.
- Không được bỏ qua lỗi rồi gửi `COMMIT` với kỳ vọng các thao tác trước đó vẫn tự động được giữ.
- Ứng dụng cần đảm bảo mọi nhánh xử lý đều kết thúc bằng commit hoặc rollback.

Một số DBMS có hành vi xử lý lỗi khác, có thể rollback câu lệnh, rollback transaction hoặc cho phép tiếp tục tùy loại lỗi và cấu hình. Hãy kiểm tra tài liệu của DBMS thực tế.

## 6. SAVEPOINT: hoàn tác một phần bên trong giao dịch

`SAVEPOINT` tạo một điểm quay lại bên trong giao dịch đang mở. Nó hữu ích khi một phần công việc có thể thất bại nhưng các thao tác trước đó vẫn có thể được giữ nếu nghiệp vụ cho phép.

Ví dụ:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 50000
WHERE account_id = 1;

SAVEPOINT after_debit;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 2;
-- CHECK (balance >= 0) thất bại; PostgreSQL đánh dấu transaction lỗi.

-- Quay lại savepoint để phục hồi trạng thái giao dịch.
ROLLBACK TO SAVEPOINT after_debit;

-- Phần trừ 50.000 ở tài khoản 1 vẫn còn trong transaction.
-- Có thể thực hiện phương án khác nếu nghiệp vụ cho phép.

ROLLBACK;
```

Trong ví dụ này, câu lệnh thứ hai vi phạm `CHECK (balance >= 0)`. `ROLLBACK TO SAVEPOINT` đưa transaction ra khỏi trạng thái lỗi và hủy phần sau savepoint; khoản trừ 50.000 ở tài khoản 1 vẫn còn trong transaction. Lệnh `ROLLBACK` cuối cùng hủy toàn bộ, nên khoản trừ đó cũng không được commit. Trong một quy trình khác, ứng dụng có thể quay lại savepoint, thực hiện phương án thay thế rồi commit nếu quy tắc nghiệp vụ cho phép.

### 6.1. SAVEPOINT không phải giao dịch lồng nhau độc lập

Savepoint **không tạo một transaction độc lập**. `COMMIT` vẫn xác nhận toàn bộ giao dịch bên ngoài; `ROLLBACK` toàn bộ vẫn hủy cả phần trước và sau savepoint.

Một số DBMS hoặc framework có khái niệm nested transaction ở mức trừu tượng, nhưng trong PostgreSQL, savepoint là cơ chế thường dùng để mô phỏng khả năng rollback một phần.

### 6.2. Khi nào dùng savepoint?

- Một phần thao tác tùy chọn có thể thất bại mà giao dịch chính vẫn tiếp tục.
- Nhập dữ liệu theo lô và cần xử lý một nhóm lỗi có kiểm soát.
- Một quy trình có nhiều nhánh, mỗi nhánh có thể quay lại một mốc.
- Thủ tục cần bắt lỗi cục bộ mà vẫn giữ phần công việc trước đó.

Không nên đặt savepoint trước mọi câu lệnh một cách máy móc. Mỗi savepoint làm tăng độ phức tạp; cần xác định rõ **phần nào có thể bỏ qua** và **phần nào bắt buộc phải cùng thành công**.

## 7. Autocommit, explicit transaction và trạng thái kết nối

Autocommit thường được cấu hình ở **client hoặc driver**. Một ứng dụng có thể dùng nhiều kết nối tới cùng database, mỗi kết nối có trạng thái giao dịch riêng.

### 7.1. Cùng một câu lệnh nhưng ranh giới khác nhau

| Cách chạy | Ranh giới |
|---|---|
| Autocommit bật, chạy một `UPDATE` | Câu lệnh là một giao dịch độc lập |
| Autocommit bật, chạy hai `UPDATE` liên tiếp | Hai giao dịch riêng nếu không mở transaction block |
| `BEGIN`, hai `UPDATE`, `COMMIT` | Hai cập nhật nằm trong một giao dịch |
| Autocommit tắt ở driver | Driver có thể yêu cầu ứng dụng commit/rollback rõ ràng; chi tiết bắt đầu transaction phụ thuộc driver/DBMS |

**Autocommit tắt không có nghĩa giao dịch tự kết thúc an toàn.** Nếu ứng dụng không commit hoặc rollback, kết nối có thể giữ transaction mở và khóa/snapshot lâu hơn dự kiến.

### 7.2. Ví dụ ở PostgreSQL và psql

Trong PostgreSQL, có thể kiểm tra ngữ cảnh phiên bằng các lệnh SQL thông thường:

```sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    transaction_timestamp() AS transaction_started_at;
```

Trong công cụ `psql`, autocommit mặc định bật. `psql` còn có biến điều khiển riêng:

```text
\echo :AUTOCOMMIT
\set AUTOCOMMIT off
\set AUTOCOMMIT on
```

Đây là **meta-command của psql**, không phải SQL chuẩn để gửi qua JDBC, ứng dụng web hoặc mọi công cụ SQL. Khi tắt autocommit trong psql, công cụ sẽ quản lý transaction block theo quy tắc riêng; cần đọc hướng dẫn psql trước khi dùng trong script.

### 7.3. Driver và connection pool

Một ứng dụng web thường mượn kết nối từ **connection pool**. Cần chú ý:

- Trạng thái autocommit có thể được cấu hình trên đối tượng connection.
- Mỗi transaction phải được kết thúc trước khi trả kết nối về pool.
- Nếu có lỗi, ứng dụng phải rollback và khôi phục trạng thái kết nối.
- Không để transaction mở khi chờ người dùng nhập dữ liệu hoặc gọi dịch vụ mạng lâu.
- Không giả định kết nối mượn lần sau có cùng trạng thái phiên nếu pool reset hoặc cấu hình khác.
- Đặt mức cô lập và tùy chọn phiên một cách có chủ đích; trả kết nối về pool trong trạng thái sạch.

Một lỗi thường gặp là nhánh thành công có `COMMIT` nhưng nhánh ngoại lệ quên `ROLLBACK`. Kết nối được trả về pool trong trạng thái transaction lỗi hoặc còn mở, gây lỗi khó đoán cho yêu cầu tiếp theo.

### 7.4. Thời gian sống của giao dịch

Giao dịch nên **ngắn và có ranh giới rõ**. Giao dịch kéo dài có thể:

- Giữ khóa khiến giao dịch khác phải chờ.
- Giữ snapshot cũ, làm tăng áp lực dọn dữ liệu phiên bản cũ trong MVCC.
- Tăng nguy cơ deadlock hoặc timeout.
- Chiếm kết nối trong pool.
- Làm một số thay đổi bị trì hoãn lâu hơn.

Không mở transaction trước khi hiển thị biểu mẫu cho người dùng rồi giữ nó mở cho đến khi người dùng bấm nút. Hãy thu thập đầu vào trước, sau đó mở transaction ngay trước nhóm thao tác cần tính nguyên tử.

## 8. Mức cô lập và dữ liệu nhìn thấy trong giao dịch

Giao dịch tường minh xác định **ranh giới**, còn **isolation level** xác định mức các giao dịch đồng thời có thể quan sát ảnh hưởng của nhau.

### 8.1. READ COMMITTED trong PostgreSQL

`READ COMMITTED` là mức cô lập mặc định của PostgreSQL. Ở mức này, mỗi câu lệnh thường đọc một snapshot gồm các thay đổi đã commit trước khi câu lệnh bắt đầu, cộng với thay đổi của chính giao dịch hiện tại.

Vì vậy, hai câu `SELECT` trong cùng một explicit transaction có thể thấy kết quả khác nhau nếu một giao dịch khác commit giữa hai câu lệnh.

Ví dụ:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM accounts
WHERE account_id = 1;

-- Một giao dịch khác có thể commit thay đổi số dư ở đây.

SELECT balance
FROM accounts
WHERE account_id = 1;

COMMIT;
```

Đây là lý do **mở giao dịch tường minh không đồng nghĩa mọi truy vấn luôn nhìn cùng một snapshot**.

### 8.2. REPEATABLE READ

Trong PostgreSQL, `REPEATABLE READ` cung cấp snapshot ổn định cho các truy vấn thông thường trong cùng giao dịch (ngoại trừ thay đổi của chính giao dịch đó). Điều này hữu ích khi cần đọc nhiều bảng/nhiều lần và muốn kết quả dựa trên cùng một ảnh chụp.

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT COUNT(*) FROM students;
SELECT COUNT(*) FROM enrollments;

COMMIT;
```

Đây là giao dịch chỉ đọc. Mức cô lập cao hơn có thể tăng khả năng phải xử lý xung đột hoặc retry tùy DBMS và kiểu truy cập.

### 8.3. SERIALIZABLE

`SERIALIZABLE` hướng tới kết quả tương đương một thứ tự thực hiện tuần tự của các giao dịch thành công. PostgreSQL có thể hủy một giao dịch bằng lỗi serialization nếu phát hiện lịch thực thi không thể được coi là tuần tự.

Ứng dụng cần sẵn sàng **retry toàn bộ giao dịch** khi gặp lỗi loại này, với số lần và thời gian chờ có giới hạn. Không chỉ retry câu lệnh cuối vì các kết quả đã đọc trước đó có thể không còn hợp lệ.

### 8.4. Isolation không thay thế ràng buộc

Nếu quy tắc là email học viên duy nhất, nên khai báo `UNIQUE(email)`. Không nên chỉ viết `SELECT` kiểm tra email chưa tồn tại rồi `INSERT`, vì hai giao dịch có thể cùng thấy chưa có email đó.

Ràng buộc duy nhất được DBMS thực thi bảo vệ bất biến ở mọi đường ghi. Giao dịch và mức cô lập giải quyết những vấn đề rộng hơn về phối hợp đọc/ghi.

## 9. Khóa, deadlock và retry

### 9.1. Giao dịch giữ khóa đến khi kết thúc

Trong PostgreSQL, thao tác `UPDATE` thường lấy khóa hàng phù hợp. Khóa được giữ đến khi giao dịch commit hoặc rollback. Nếu giao dịch mở lâu, các thao tác khác trên hàng liên quan có thể phải chờ.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 10000
WHERE account_id = 1;

-- Giả sử ứng dụng chờ 30 giây trước khi commit.
-- Khóa liên quan vẫn có thể được giữ trong thời gian chờ.

COMMIT;
```

Không nên chờ thao tác mạng, nhập liệu hoặc công việc nặng trong khi đang giữ khóa nếu có thể tách chúng khỏi transaction.

### 9.2. Deadlock là gì?

Deadlock xảy ra khi các giao dịch giữ khóa mà giao dịch kia cần, tạo thành vòng chờ.

Ví dụ:

```mermaid
sequenceDiagram
    participant A as Giao dịch A
    participant B as Giao dịch B
    participant X as Tài khoản 1
    participant Y as Tài khoản 2
    A->>X: Khóa / cập nhật tài khoản 1
    B->>Y: Khóa / cập nhật tài khoản 2
    A->>Y: Chờ khóa tài khoản 2
    B->>X: Chờ khóa tài khoản 1
    Note over A,B: Hình thành vòng chờ (deadlock)
```

DBMS có thể phát hiện deadlock và hủy một giao dịch để giải phóng vòng chờ. Ứng dụng cần xử lý lỗi và có thể retry giao dịch bị hủy.

### 9.3. Giảm nguy cơ deadlock

- Truy cập các hàng theo **thứ tự nhất quán**, ví dụ khóa tài khoản có ID nhỏ trước.
- Giữ transaction ngắn.
- Chỉ khóa những hàng thực sự cần thiết.
- Không giữ khóa khi gọi API bên ngoài.
- Dùng timeout hợp lý và ghi log để điều tra.
- Thiết kế retry có giới hạn, có backoff và bảo đảm idempotency khi cần.

Thứ tự khóa nhất quán làm giảm khả năng deadlock, nhưng không loại bỏ mọi nguyên nhân; cần vẫn xử lý lỗi do DBMS trả về.

## 10. Autocommit và giao dịch tường minh trong các DBMS

Khái niệm chung giống nhau, nhưng mặc định, cú pháp và hành vi DDL khác nhau. Không sao chép một ví dụ từ DBMS này sang DBMS khác mà không kiểm tra.

| DBMS | Autocommit và giao dịch | Điểm cần lưu ý |
|---|---|---|
| **PostgreSQL** | Mỗi câu lệnh ngoài transaction block được xử lý trong giao dịch ngầm định; client như psql thường bật autocommit. Dùng `BEGIN`/`COMMIT`/`ROLLBACK` cho giao dịch tường minh. | Nhiều DDL có thể nằm trong transaction; một số lệnh như `CREATE DATABASE`, `VACUUM` và `CREATE INDEX CONCURRENTLY` không chạy trong transaction block thông thường. |
| **MySQL** | `autocommit` thường bật mặc định; dùng `START TRANSACTION` hoặc `BEGIN` để gom DML. | Dùng engine có hỗ trợ transaction như InnoDB; nhiều lệnh DDL gây implicit commit. |
| **SQL Server** | Chế độ autocommit thường là mặc định; có thể dùng `BEGIN TRANSACTION`, `COMMIT TRANSACTION`, `ROLLBACK TRANSACTION` hoặc chế độ implicit transactions. | Hành vi lỗi, nested transaction và DDL cần xét theo lệnh/cấu hình; `@@TRANCOUNT` hữu ích khi quản lý cấp transaction. |
| **Oracle Database** | DML được quản lý trong transaction và thường cần `COMMIT`/`ROLLBACK`; client có thể có tùy chọn tự commit. | DDL thường thực hiện implicit commit trước và sau lệnh; không giả định có thể rollback DDL như PostgreSQL. |
| **SQLite** | Có chế độ autocommit ở mức engine khi không có transaction tường minh; dùng `BEGIN`/`COMMIT`/`ROLLBACK` hoặc savepoint. | Driver có thể thay đổi cách bắt đầu transaction; SQLite có các chế độ `DEFERRED`, `IMMEDIATE` và `EXCLUSIVE` với ý nghĩa khóa khác nhau. |

### 10.1. PostgreSQL: lưu ý về DDL

Nhiều thao tác DDL PostgreSQL có thể được đưa vào transaction:

```sql
BEGIN;

CREATE TABLE demo_transactional_ddl (
    id BIGINT PRIMARY KEY
);

ROLLBACK;
```

Sau rollback, bảng vừa tạo không còn tồn tại. Nhưng **không phải mọi lệnh quản trị đều có thể chạy trong transaction block**. Ví dụ `CREATE DATABASE` và `CREATE INDEX CONCURRENTLY` có giới hạn riêng.

### 10.2. MySQL: storage engine và implicit commit

Trong MySQL, khả năng rollback DML phụ thuộc storage engine. Với bảng InnoDB, DML hỗ trợ transaction; với engine không hỗ trợ transaction, không được kỳ vọng `ROLLBACK` khôi phục thay đổi như InnoDB.

Nhiều DDL như `CREATE TABLE` hoặc `ALTER TABLE` có thể gây implicit commit. Vì vậy, script migration cần kiểm tra thứ tự thao tác và khả năng rollback thực tế.

### 10.3. Oracle: DDL và commit ngầm định

Oracle thường thực hiện commit ngầm định trước và sau nhiều câu lệnh DDL. Vì vậy, đặt `CREATE TABLE` giữa một giao dịch DML không có nghĩa có thể rollback toàn bộ như PostgreSQL.

Nếu một migration cần vừa thay đổi dữ liệu vừa đổi lược đồ, hãy chia bước và lập kế hoạch khôi phục phù hợp cho Oracle thay vì giả định một transaction bao trùm tất cả.

### 10.4. Driver có thể quyết định autocommit

Một DBMS có thể hỗ trợ transaction, nhưng driver và framework lại thiết lập chế độ autocommit mặc định khác nhau. Khi đọc code, hãy kiểm tra:

- Cấu hình connection/driver.
- Framework có mở transaction tự động theo annotation hoặc middleware không.
- Pool có reset trạng thái khi trả connection không.
- Khi exception, framework commit, rollback hay đánh dấu transaction rollback-only.
- Script chạy qua CLI có cùng hành vi với ứng dụng không.

**Không kết luận autocommit chỉ từ DBMS**; cần xem cả driver, client và cấu hình phiên.

## 11. DDL trong giao dịch và migration

Một thay đổi cấu trúc như thêm cột hoặc ràng buộc có thể ảnh hưởng nhiều ứng dụng. Việc dùng giao dịch cho migration phụ thuộc khả năng DDL transactional của DBMS.

Ví dụ PostgreSQL:

```sql
BEGIN;

ALTER TABLE students
ADD COLUMN preferred_language VARCHAR(10);

UPDATE students
SET preferred_language = 'vi'
WHERE preferred_language IS NULL;

ALTER TABLE students
ALTER COLUMN preferred_language SET DEFAULT 'vi';

COMMIT;
```

Các bước được gom lại để giảm khả năng lộ ra trạng thái trung gian trong quá trình migration, nhưng cần cân nhắc khóa bảng, thời gian chạy và tác động đến ứng dụng. Thêm cột, backfill hàng triệu dòng và đổi constraint có thể cần triển khai nhiều giai đoạn thay vì một transaction dài.

### 11.1. Migration không phải lúc nào cũng rollback đơn giản

- DDL có thể implicit commit trên DBMS.
- Thay đổi lớn có thể giữ khóa lâu hoặc tạo tải ghi cao.
- Ứng dụng phiên bản cũ có thể không tương thích với lược đồ mới.
- Một số thay đổi dữ liệu không thể phục hồi nếu không có bản sao hoặc dữ liệu đối chiếu.
- Lệnh quản trị có thể không được hỗ trợ trong transaction block.

Trước khi triển khai, cần xác định **cách rollback**, **khả năng tương thích phiên bản ứng dụng**, **backup**, **thời gian khóa** và **kế hoạch phục hồi**.

## 12. Các lỗi ứng dụng thường gặp

### 12.1. Quên commit hoặc rollback

Khi autocommit tắt, ứng dụng thực hiện DML nhưng không commit. Dữ liệu có thể chưa được các giao dịch khác nhìn thấy; kết nối giữ transaction và khóa lâu.

Giải pháp: dùng cấu trúc quản lý transaction tự động (transaction context/try-finally), đảm bảo nhánh thành công commit và nhánh lỗi rollback.

### 12.2. Commit quá sớm

Ứng dụng commit sau khi trừ tiền, rồi mới cộng tiền cho tài khoản nhận. Nếu bước sau thất bại, không thể dùng rollback để hủy khoản trừ đã commit.

Giải pháp: xác định tất cả thay đổi thuộc cùng bất biến nghiệp vụ và đặt chúng trong một transaction phù hợp.

### 12.3. Giao dịch mở quá lâu

Ứng dụng bắt đầu transaction trước khi gọi dịch vụ bên ngoài hoặc chờ người dùng. Khóa và snapshot bị giữ trong lúc không cần thiết.

Giải pháp: thu thập dữ liệu đầu vào và thực hiện các bước không thuộc DBMS trước; mở transaction sát thời điểm cần cập nhật dữ liệu, giữ nó ngắn và commit/rollback sớm.

### 12.4. Retry không an toàn

Client mất kết nối ngay sau khi gửi `COMMIT`. Nó không biết commit đã thành công hay chưa. Nếu gửi lại thao tác chuyển tiền mà không có cơ chế nhận diện yêu cầu trùng, khách có thể bị trừ tiền hai lần.

Giải pháp có thể gồm:

- Mã yêu cầu/giao dịch duy nhất.
- Ràng buộc `UNIQUE` cho khóa idempotency.
- Ghi kết quả yêu cầu trong cùng transaction.
- Khi retry, tra cứu kết quả cũ thay vì thực hiện lại nghiệp vụ vô điều kiện.

### 12.5. Bỏ qua số hàng ảnh hưởng

Một câu `UPDATE` không báo lỗi nhưng ảnh hưởng 0 hàng. Ứng dụng vẫn trả thông báo thành công.

Giải pháp: kiểm tra `RETURNING` hoặc số hàng bị ảnh hưởng; chỉ commit khi hậu điều kiện đạt.

### 12.6. Giả định mọi lỗi đều rollback toàn bộ

Trong PostgreSQL, lỗi trong explicit transaction làm transaction ở trạng thái aborted cho tới khi rollback. Trong DBMS khác, phạm vi rollback có thể khác. Ứng dụng phải dựa vào hành vi của hệ quản trị thực tế, không dựa vào giả định chung.

## 13. Kiểm thử ranh giới giao dịch

Một chiến lược kiểm thử tốt nên bao gồm cả thành công, thất bại và đồng thời.

| Tình huống | Kết quả mong đợi |
|---|---|
| Một câu INSERT chạy ở autocommit và hợp lệ | Hàng được commit |
| Một câu INSERT vi phạm UNIQUE ở autocommit | Câu lệnh thất bại, không tạo hàng trùng |
| Hai câu UPDATE độc lập ở autocommit, câu đầu thành công và câu sau thất bại | Câu đầu có thể vẫn đã commit |
| Hai UPDATE trong một explicit transaction, bước hai thất bại rồi rollback | Không giữ lại bước một |
| Giao dịch commit thành công | Thay đổi trở nên bền vững theo DBMS |
| Giao dịch rollback | Thay đổi chưa commit bị hủy |
| Rollback tới savepoint | Chỉ phần sau savepoint bị hoàn tác |
| Hai giao dịch cùng cập nhật một hàng | Cần kiểm tra khóa, chờ, isolation và kết quả |
| Hai giao dịch khóa hai hàng theo thứ tự ngược | Có thể phát sinh deadlock; ứng dụng phải xử lý |
| Mất kết nối khi chưa biết commit đã thành công chưa | Cần idempotency/tra cứu kết quả để retry an toàn |

### Kiểm thử bằng hai kết nối

Để kiểm tra đồng thời, cần hai phiên/kết nối thực sự:

```sql
-- SESSION A
BEGIN;
UPDATE accounts
SET balance = balance - 10000
WHERE account_id = 1;

-- Chưa COMMIT; khóa có thể còn được giữ.
```

```sql
-- SESSION B
UPDATE accounts
SET balance = balance + 5000
WHERE account_id = 1;

-- Có thể phải chờ SESSION A kết thúc tùy thao tác/khóa.
```

Sau đó quay lại SESSION A và chạy `COMMIT` hoặc `ROLLBACK`; quan sát kết quả SESSION B. Một script tuần tự trong cùng một kết nối không mô phỏng được đầy đủ tranh chấp giữa hai phiên.

## 14. Quy trình chọn autocommit hay explicit transaction

Trước khi viết SQL, hãy trả lời:

1. **Có bao nhiêu thay đổi dữ liệu?** Một câu lệnh hay nhiều câu lệnh?
2. **Có bất biến nào cần được giữ cùng nhau?** Ví dụ giảm tồn kho và tạo đơn.
3. **Nếu một bước thất bại, những bước trước có phải bị hủy không?**
4. **Có cần đọc dữ liệu trước khi ghi không?** Nếu có, mức cô lập hoặc khóa có phù hợp không?
5. **Có giao dịch khác cùng cập nhật dữ liệu không?** Cần ràng buộc, khóa hoặc retry nào?
6. **Ai sở hữu ranh giới transaction?** Driver, framework, stored procedure hay đoạn SQL?
7. **Mọi nhánh có commit/rollback không?** Kể cả timeout, exception và hủy yêu cầu?
8. **Nếu mất kết nối ngay lúc commit, có thể xác định kết quả không?** Có khóa idempotency hoặc bảng giao dịch không?

### Ma trận lựa chọn nhanh

| Tình huống | Cách thường phù hợp | Lý do |
|---|---|---|
| Một SELECT độc lập | Autocommit | Không cần giữ nhiều bước trong một transaction |
| Một UPDATE độc lập có điều kiện và ràng buộc | Autocommit có thể đủ | Một câu lệnh là một đơn vị |
| Chuyển tiền giữa hai tài khoản | Explicit transaction | Trừ và cộng phải cùng thành công/thất bại |
| Tạo đơn và giữ tồn kho | Explicit transaction | Nhiều thay đổi duy trì cùng bất biến |
| Đọc nhiều bảng cần cùng snapshot | Transaction chỉ đọc với isolation phù hợp | Các truy vấn cần nhìn dữ liệu nhất quán |
| Chạy một batch có bước tùy chọn | Explicit transaction và savepoint nếu phù hợp | Có thể rollback một phần theo chính sách |
| Gửi email hoặc gọi API bên ngoài | Không giữ transaction SQL xuyên suốt nếu tránh được | Giao dịch DB không rollback được tác động bên ngoài |
| Migration DDL | Theo khả năng DDL transaction của DBMS | DDL và implicit commit khác nhau giữa sản phẩm |

## 15. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Autocommit nghĩa là DBMS không dùng transaction.” | Mỗi câu lệnh vẫn được thực thi trong giao dịch ngầm định; autocommit xác định việc tự commit của client/driver. |
| “Hai câu UPDATE liên tiếp ở autocommit sẽ tự thuộc cùng một transaction.” | Thông thường mỗi câu là một giao dịch riêng nếu không mở transaction block. |
| “Explicit transaction luôn cho cùng snapshot ở mọi mức cô lập.” | Snapshot phụ thuộc isolation level; PostgreSQL READ COMMITTED có thể lấy snapshot mới ở mỗi câu lệnh. |
| “BEGIN làm thay đổi dữ liệu trở nên bền vững.” | Chỉ COMMIT xác nhận giao dịch; ROLLBACK hủy thay đổi chưa commit. |
| “Nếu câu lệnh sau lỗi thì câu trước tự rollback trong autocommit.” | Câu trước có thể đã commit riêng. |
| “COMMIT có thể hoàn tác bằng ROLLBACK sau đó.” | Không; cần giao dịch bù trừ hoặc sửa dữ liệu mới. |
| “SAVEPOINT là transaction lồng nhau độc lập.” | Savepoint là mốc rollback một phần trong giao dịch bên ngoài. |
| “Giao dịch tường minh càng dài càng an toàn.” | Giao dịch dài giữ khóa/snapshot và có thể gây nghẽn, deadlock, timeout. |
| “Có CHECK balance >= 0 là chuyển tiền đã an toàn.” | CHECK bảo vệ một điều kiện trên hàng; vẫn cần transaction cho nhiều cập nhật và kiểm tra kết quả. |
| “Mất kết nối khi COMMIT nghĩa là transaction chắc chắn rollback.” | Kết quả có thể chưa rõ với client; cần tra cứu/idempotency trước khi retry. |
| “Mọi DDL đều rollback được.” | PostgreSQL, MySQL, Oracle và các DBMS khác có quy tắc DDL/implicit commit khác nhau. |
| “Autocommit tắt thì driver sẽ tự commit khi đóng kết nối.” | Không nên dựa vào hành vi này; phải commit/rollback rõ ràng và trả kết nối về trạng thái sạch. |
| “Retry câu lệnh cuối là đủ sau serialization failure.” | Có thể phải retry toàn bộ transaction vì dữ liệu đã đọc trước đó không còn hợp lệ. |

## 16. Bài tập tự kiểm tra

**Câu 1.** Autocommit là gì? Nó có nghĩa là DBMS không sử dụng transaction không?

**Câu 2.** Trong PostgreSQL, hai câu UPDATE chạy riêng khi autocommit bật có nhất thiết rollback cùng nhau nếu câu thứ hai lỗi không?

**Câu 3.** Nêu một tình huống chỉ cần autocommit và một tình huống nên dùng giao dịch tường minh.

**Câu 4.** Trong giao dịch chuyển tiền, vì sao không được commit sau khi trừ tiền rồi mới cộng tiền vào tài khoản nhận?

**Câu 5.** `BEGIN`, `COMMIT` và `ROLLBACK` có vai trò gì?

**Câu 6.** Nếu câu UPDATE ảnh hưởng 0 hàng nhưng không phát sinh lỗi SQL, ứng dụng có nên báo nghiệp vụ thành công không?

**Câu 7.** Trong PostgreSQL, một câu lệnh vi phạm UNIQUE xảy ra bên trong transaction block. Trạng thái giao dịch sau lỗi như thế nào?

**Câu 8.** SAVEPOINT dùng để làm gì? Nó có tạo một transaction độc lập không?

**Câu 9.** Vì sao explicit transaction không đồng nghĩa mọi SELECT trong giao dịch đều nhìn cùng một snapshot ở PostgreSQL mặc định?

**Câu 10.** Nêu hai cách giảm nguy cơ deadlock khi nhiều giao dịch cập nhật nhiều tài khoản.

**Câu 11.** Vì sao không nên mở transaction trước khi gọi một dịch vụ mạng chậm?

**Câu 12.** Client mất kết nối ngay khi gửi COMMIT. Vì sao không nên gửi lại thao tác chuyển tiền một cách vô điều kiện?

**Câu 13.** Autocommit bật có thể phù hợp cho một INSERT nhiều hàng không? Vì sao?

**Câu 14.** PostgreSQL và Oracle khác nhau thế nào về khả năng rollback một số thay đổi DDL?

**Câu 15.** Khi connection pool trả kết nối về pool, vì sao cần bảo đảm transaction đã được commit hoặc rollback?

**Câu 16.** Với một giao dịch ở mức SERIALIZABLE bị serialization failure, ứng dụng nên retry câu lệnh cuối hay toàn bộ giao dịch? Vì sao?

### Đáp án gợi ý

1. Autocommit là chế độ tự commit mỗi câu lệnh thành công khi không có giao dịch tường minh đang mở. DBMS vẫn dùng giao dịch ngầm định cho câu lệnh.
2. **Không.** Câu đầu có thể đã commit riêng; lỗi câu thứ hai không tự hủy thay đổi đã commit.
3. SELECT độc lập hoặc UPDATE một trường độc lập có thể dùng autocommit; chuyển tiền hoặc tạo đơn kèm giữ tồn kho nên dùng explicit transaction.
4. Vì nếu bước cộng tiền thất bại, khoản trừ đã commit không thể rollback bằng transaction sau; số dư hai bên mất cân bằng.
5. BEGIN mở giao dịch; COMMIT xác nhận; ROLLBACK hủy thay đổi chưa commit.
6. Không mặc định. Cần kiểm tra hậu điều kiện; 0 hàng có thể là không tìm thấy đối tượng hoặc điều kiện trạng thái không còn đúng.
7. Transaction block chuyển sang trạng thái lỗi (aborted); cần ROLLBACK hoặc ROLLBACK TO SAVEPOINT phù hợp trước khi tiếp tục.
8. Đặt mốc rollback một phần; **không** tạo transaction độc lập.
9. Vì PostgreSQL READ COMMITTED lấy snapshot mới cho mỗi câu lệnh; giao dịch khác có thể commit giữa hai truy vấn.
10. Khóa/cập nhật các hàng theo thứ tự nhất quán; giữ giao dịch ngắn; chỉ khóa hàng cần thiết; xử lý và retry lỗi deadlock.
11. Vì transaction có thể giữ khóa và snapshot trong lúc chờ mạng, làm tăng thời gian chờ và nguy cơ nghẽn.
12. Vì client chưa biết commit đã thành công hay chưa; retry vô điều kiện có thể thực hiện nghiệp vụ hai lần. Cần idempotency hoặc tra cứu kết quả.
13. **Có.** Một câu INSERT nhiều hàng được xử lý như một câu lệnh; trong PostgreSQL, câu lệnh có tính nguyên tử.
14. Nhiều DDL PostgreSQL có thể nằm trong transaction; Oracle thường implicit commit trước và sau nhiều lệnh DDL nên không thể giả định rollback giống PostgreSQL.
15. Để tránh giao dịch mở, khóa và trạng thái lỗi bị mang sang yêu cầu tiếp theo; pool cần nhận lại kết nối ở trạng thái sạch.
16. Thường phải retry **toàn bộ giao dịch**, vì các dữ liệu đã đọc và quyết định trước đó có thể không còn hợp lệ.

## Ghi nhớ

- **Autocommit** thuận tiện cho thao tác độc lập; mỗi câu lệnh thành công được tự commit theo chế độ client/driver.
- **Giao dịch tường minh** gom nhiều câu lệnh thành một đơn vị; dùng `BEGIN`, `COMMIT` và `ROLLBACK` đúng nhánh.
- Chuyển tiền, đặt chỗ hoặc cập nhật nhiều bảng cần ranh giới transaction phù hợp để tránh trạng thái chỉ hoàn thành một phần.
- Trong PostgreSQL, lỗi bên trong explicit transaction thường làm transaction ở trạng thái aborted; cần rollback hoặc quay lại savepoint.
- **Isolation, khóa, deadlock và retry** ảnh hưởng kết quả khi nhiều giao dịch chạy đồng thời; transaction dài có thể làm hệ thống nghẽn.
- Autocommit, DDL và driver khác nhau giữa các DBMS; luôn kiểm tra hành vi thực tế, quản lý kết nối sạch và thiết kế idempotency cho retry.
