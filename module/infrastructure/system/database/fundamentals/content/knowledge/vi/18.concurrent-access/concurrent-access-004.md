# Các mức cô lập và sự khác nhau giữa cam kết chuẩn với cách triển khai

Hai ứng dụng cùng truy vấn một cơ sở dữ liệu có thể dùng cùng câu SQL nhưng nhìn thấy những trạng thái dữ liệu khác nhau. Trong một hệ thống, mỗi câu SELECT có thể đọc snapshot riêng; trong hệ thống khác, các câu đọc trong cùng giao dịch có thể nhìn cùng một snapshot. Có DBMS dùng khóa dải để chặn dòng mới thỏa điều kiện, có DBMS dùng phiên bản hàng và có hệ thống từ chối một giao dịch khi phát hiện xung đột.

Vì vậy, tên mức cô lập như **READ COMMITTED**, **REPEATABLE READ** hay **SERIALIZABLE** là điểm bắt đầu để hiểu cam kết của hệ quản trị, không phải lời mô tả đầy đủ về thuật toán nội bộ. **Chuẩn SQL quy định các mức bảo đảm tối thiểu; mỗi DBMS hiện thực chúng bằng cơ chế riêng và có thể cung cấp thêm những mức hoặc tùy chọn ngoài chuẩn.**

Bài học thuộc chương **Truy cập đồng thời** của học phần **DATABASE_FUNDAMENTALS**. Nội dung giúp người học hiểu hệ quản trị cơ sở dữ liệu, giao dịch, khóa và ràng buộc toàn vẹn, SQL, truy cập đồng thời, chỉ mục và các lựa chọn vận hành. Các ví dụ so sánh tập trung vào PostgreSQL, MySQL/InnoDB, Microsoft SQL Server và Oracle Database; luôn cần xác minh phiên bản, storage engine và cấu hình thực tế trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **cam kết mức cô lập theo chuẩn SQL** và **cơ chế thực thi của DBMS**.
2. Nhận diện dirty read, non-repeatable read và phantom read trong các lịch thực thi.
3. Hiểu vì sao ba hiện tượng trên không mô tả hết mọi lỗi đồng thời; phân biệt **serialization anomaly**, **lost update** và **write skew**.
4. So sánh hành vi của PostgreSQL, MySQL/InnoDB, Microsoft SQL Server và Oracle Database ở các mức cô lập thông dụng.
5. Phân biệt **snapshot isolation**, **statement-level snapshot**, **transaction-level snapshot**, khóa hàng, khóa dải và predicate locking.
6. Giải thích những tùy chọn bổ sung như SQL Server RCSI/SNAPSHOT và PostgreSQL Serializable Snapshot Isolation.
7. Đọc cấu hình, viết lệnh đặt mức cô lập và thiết kế thử nghiệm nhiều session để xác nhận hành vi.
8. Chọn mức cô lập và cơ chế bảo vệ phù hợp với quy tắc nghiệp vụ, không suy luận chỉ từ tên mức.

## 2. Chuẩn SQL quy định điều gì?

### 2.1. Ba hiện tượng đọc kinh điển

Chuẩn SQL mô tả các mức cô lập thông qua những hiện tượng có thể hoặc không thể xảy ra. Ba hiện tượng đọc thường được dùng để giải thích là:

**Dirty read – đọc dữ liệu chưa commit**

Một giao dịch đọc thay đổi mà giao dịch khác chưa commit. Nếu giao dịch ghi rollback, dữ liệu đã đọc chưa từng trở thành trạng thái được commit.

~~~text
T1: UPDATE account SET balance = 0 WHERE id = 1
T2: SELECT balance FROM account WHERE id = 1  -- thấy 0
T1: ROLLBACK
~~~

**Non-repeatable read – đọc lại cùng hàng nhưng giá trị khác**

Một giao dịch đọc một hàng; giao dịch khác cập nhật và commit hàng đó; giao dịch đầu đọc lại cùng hàng và thấy giá trị mới.

~~~text
T1: SELECT status FROM orders WHERE id = 10  -- PENDING
T2: UPDATE orders SET status = 'PAID' WHERE id = 10
T2: COMMIT
T1: SELECT status FROM orders WHERE id = 10  -- PAID
~~~

**Phantom read – tập hàng thỏa điều kiện thay đổi**

Một giao dịch chạy truy vấn theo điều kiện; giao dịch khác thêm hoặc xóa hàng khiến kết quả của truy vấn đó thay đổi; giao dịch đầu chạy lại truy vấn và thấy tập hàng khác.

~~~text
T1: SELECT * FROM orders WHERE status = 'PENDING'  -- 5 hàng
T2: INSERT INTO orders(id, status) VALUES (99, 'PENDING')
T2: COMMIT
T1: SELECT * FROM orders WHERE status = 'PENDING'  -- 6 hàng
~~~

Phantom không nhất thiết chỉ là một hàng được chèn; bất kỳ thay đổi đồng thời nào làm tập kết quả theo điều kiện thay đổi đều liên quan đến hiện tượng này.

### 2.2. Bảng cam kết theo chuẩn

Bốn mức cô lập SQL kinh điển có các cam kết tối thiểu sau:

| Mức cô lập | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| **READ UNCOMMITTED** | Có thể | Có thể | Có thể |
| **READ COMMITTED** | Không | Có thể | Có thể |
| **REPEATABLE READ** | Không | Không | Có thể |
| **SERIALIZABLE** | Không | Không | Không |

Đọc bảng:

- **READ UNCOMMITTED** không ngăn ba hiện tượng đọc trên.
- **READ COMMITTED** bảo đảm không đọc dữ liệu chưa commit, nhưng lần đọc sau có thể thấy thay đổi đã commit.
- **REPEATABLE READ** bảo đảm giá trị đã đọc không bị thay đổi theo nghĩa non-repeatable read của chuẩn, nhưng chuẩn vẫn cho phép phantom.
- **SERIALIZABLE** yêu cầu kết quả các giao dịch đã commit tương đương một thứ tự thực thi tuần tự hợp lệ.

Đây là **bảng cam kết theo chuẩn**, không phải bảng mô tả thuật toán khóa hoặc snapshot của một DBMS cụ thể.

### 2.3. “Không xảy ra” không đồng nghĩa với “DBMS phải dùng một thuật toán cụ thể”

Ví dụ, chuẩn yêu cầu READ COMMITTED không đọc dữ liệu chưa commit. Một DBMS có thể đáp ứng bằng:

- Giữ khóa đọc thích hợp cho tới khi đọc xong;
- Đọc phiên bản đã commit bằng MVCC;
- Kết hợp nhiều cơ chế tùy loại câu lệnh.

Hai cách triển khai có thể có tác động hiệu năng và chờ khóa rất khác nhau nhưng cùng đáp ứng cam kết của mức cô lập.

Tương tự, SERIALIZABLE là cam kết về kết quả giao dịch, không bắt buộc mọi DBMS phải khóa toàn bộ bảng hoặc chạy từng giao dịch một. Một hệ quản trị có thể dùng khóa dải; hệ khác dùng kiểm tra phụ thuộc đọc/ghi và hủy giao dịch xung đột.

### 2.4. Ba hiện tượng kinh điển không bao quát mọi bất thường

Không nên dùng riêng bảng dirty/non-repeatable/phantom để kết luận mọi luồng ghi đều an toàn. Những tình huống quan trọng khác:

| Bất thường | Ý nghĩa | Vì sao bảng ba hiện tượng chưa đủ? |
|---|---|---|
| **Lost update** | Một cập nhật ghi đè kết quả của cập nhật khác. | Phụ thuộc cả cách ứng dụng đọc rồi ghi và quy tắc cập nhật hàng. |
| **Read skew** | Một giao dịch đọc các hàng liên quan ở những trạng thái thời điểm không nhất quán. | Có thể xảy ra dù từng câu đọc riêng đều không dirty read. |
| **Write skew** | Các giao dịch đọc cùng điều kiện rồi sửa những hàng khác nhau, cùng làm hỏng một bất biến chung. | Không nhất thiết có hai giao dịch ghi cùng một hàng. |
| **Serialization anomaly** | Kết quả nhóm giao dịch đã commit không tương đương bất kỳ thứ tự chạy tuần tự nào. | Là khái niệm rộng hơn ba hiện tượng đọc. |

Một ví dụ write skew: quy tắc trực ca yêu cầu luôn có ít nhất một bác sĩ trực. Hai giao dịch cùng thấy A và B đều trực; T1 cho A nghỉ, T2 cho B nghỉ. Nếu chúng chỉ cập nhật hai hàng khác nhau và cùng commit, quy tắc chung bị vi phạm. Snapshot ổn định không tự động ngăn được mọi write skew.

## 3. Vì sao cùng tên nhưng cách triển khai khác nhau?

### 3.1. Isolation level và concurrency control là hai lớp khác nhau

**Isolation level** mô tả điều mà giao dịch được phép quan sát và những loại lịch thực thi mà DBMS phải ngăn. **Concurrency control** là cơ chế cụ thể để đạt được cam kết đó.

Các cơ chế thường gặp:

- **Lock-based concurrency control:** giao dịch xin khóa đọc/ghi; giao dịch khác có thể phải chờ.
- **MVCC (Multi-Version Concurrency Control):** lưu nhiều phiên bản hàng; truy vấn đọc phiên bản phù hợp với snapshot.
- **Snapshot isolation:** các câu đọc trong transaction nhìn một ảnh chụp nhất quán tại một thời điểm; cơ chế này có thể cho phép write skew nếu không kiểm tra phụ thuộc đủ mạnh.
- **Key-range/gap/next-key locks:** khóa cả vùng khóa chỉ mục, không chỉ hàng đang tồn tại, để ngăn thao tác chèn tạo phantom trong phạm vi bị khóa.
- **Predicate/SIREAD locks và kiểm tra xung đột:** theo dõi dữ liệu được đọc và phụ thuộc đọc/ghi để phát hiện lịch không tuần tự hóa được.
- **Optimistic conflict detection:** cho phép giao dịch tiến hành rồi từ chối commit hoặc cập nhật khi phát hiện xung đột.

### 3.2. Snapshot theo statement và snapshot theo transaction

Hai cách tổ chức snapshot có ảnh hưởng rõ rệt:

| Loại snapshot | Thời điểm lấy | Hệ quả khi đọc lại |
|---|---|---|
| **Statement-level snapshot** | Mỗi câu truy vấn lấy một snapshot mới. | Hai SELECT trong cùng transaction có thể thấy thay đổi đã commit giữa hai câu. |
| **Transaction-level snapshot** | Transaction giữ snapshot được thiết lập ở lần đọc/ghi đầu tiên hoặc lúc bắt đầu theo DBMS. | Các SELECT sau tiếp tục nhìn cùng trạng thái snapshot, dù transaction khác đã commit. |

Snapshot ổn định giúp đọc nhất quán nhưng **không tự đồng nghĩa với serializable**. Hai giao dịch có thể cùng đọc một snapshot và ghi hai hàng khác nhau, tạo write skew.

### 3.3. Khóa hàng và khóa dải

Khóa hàng bảo vệ bản ghi cụ thể. Nhưng nếu quy tắc phụ thuộc vào **mọi hàng trong một phạm vi**, khóa các hàng đang tồn tại có thể chưa đủ: giao dịch khác vẫn có thể chèn một hàng mới thỏa điều kiện.

Ví dụ:

~~~sql
SELECT *
FROM reservations
WHERE room_id = 7
  AND start_time < TIMESTAMP '2026-12-20 12:00:00'
  AND end_time > TIMESTAMP '2026-12-20 10:00:00';
~~~

Nếu ứng dụng muốn bảo đảm không có hai lượt đặt phòng chồng thời gian, chỉ khóa các hàng hiện tìm thấy có thể không ngăn giao dịch khác chèn một lượt đặt mới vào vùng trống. Một số DBMS dùng khóa dải chỉ mục hoặc cơ chế predicate; thiết kế khác có thể dùng exclusion constraint, hàng đại diện để khóa hoặc cấu trúc dữ liệu khác.

## 4. So sánh bốn DBMS phổ biến

### 4.1. Bảng tổng quan

Bảng dưới đây tóm tắt các hành vi tiêu biểu của **PostgreSQL**, **MySQL với InnoDB**, **Microsoft SQL Server** và **Oracle Database**. Đây là mô tả theo tài liệu sản phẩm; cấu hình, phiên bản và loại câu lệnh có thể làm thay đổi chi tiết.

| Hệ quản trị | Mặc định thường gặp | Cơ chế đọc điển hình | Điểm cần chú ý |
|---|---|---|---|
| **PostgreSQL** | READ COMMITTED | MVCC; snapshot mới theo từng statement ở READ COMMITTED. | READ UNCOMMITTED được xử lý như READ COMMITTED; REPEATABLE READ chặn phantom nhưng vẫn có serialization anomaly; SERIALIZABLE dùng SSI. |
| **MySQL / InnoDB** | REPEATABLE READ | MVCC consistent reads kết hợp khóa ghi; snapshot của plain SELECT trong RR được thiết lập ở consistent read đầu tiên. | Locking range reads dùng gap/next-key locks ở RR; READ COMMITTED fresh snapshot từng consistent read và thường giảm gap locking. |
| **SQL Server** | READ COMMITTED | Mặc định dùng shared locks; có thể bật row versioning qua READ_COMMITTED_SNAPSHOT. | SNAPSHOT là mức bổ sung cần bật tùy chọn database; SERIALIZABLE dùng key-range locks. |
| **Oracle Database** | READ COMMITTED | MVCC/read consistency; mỗi query đọc snapshot tại thời điểm câu lệnh bắt đầu. | Không cung cấp READ UNCOMMITTED hoặc REPEATABLE READ như mức riêng; SERIALIZABLE dùng snapshot transaction và có thể báo ORA-08177 khi xung đột ghi. |

### 4.2. Đừng lấy “mặc định” làm thuộc tính bất biến của sản phẩm

Mặc định có thể thay đổi theo:

- Storage engine (ví dụ MySQL InnoDB khác engine khác).
- Phiên bản hoặc dịch vụ cloud.
- Cấu hình cấp database, session hoặc transaction.
- Connection pool và lệnh thiết lập mức cô lập của ứng dụng.
- Tùy chọn row versioning hoặc snapshot đã bật hay chưa.

Vì vậy, trước khi kết luận ứng dụng đang chạy ở mức nào, hãy kiểm tra cấu hình **trên đúng kết nối và transaction thực tế**, không chỉ đọc file cấu hình hoặc tài liệu cài đặt.

## 5. PostgreSQL: READ COMMITTED, snapshot isolation và SSI

### 5.1. READ COMMITTED là mặc định

Trong PostgreSQL, READ COMMITTED cho mỗi statement một snapshot riêng:

- Một SELECT chỉ nhìn thấy các thay đổi đã commit trước khi câu SELECT bắt đầu.
- Không nhìn thấy thay đổi chưa commit của transaction khác.
- Hai SELECT liên tiếp trong cùng transaction có thể thấy các dữ liệu đã commit khác nhau.

Ví dụ:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT status
FROM orders
WHERE order_id = 10;

-- Một session khác cập nhật và COMMIT tại đây.

SELECT status
FROM orders
WHERE order_id = 10;

COMMIT;
~~~

Nếu session khác đã commit giữa hai SELECT, lần đọc thứ hai có thể thấy trạng thái mới.

### 5.2. READ UNCOMMITTED được ánh xạ sang READ COMMITTED

PostgreSQL chấp nhận câu lệnh:

~~~sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
-- ...
COMMIT;
~~~

Nhưng PostgreSQL **không thực hiện dirty read**. READ UNCOMMITTED được xử lý tương đương READ COMMITTED. Vì vậy, không được suy luận rằng chỉ cần đổi tên mức là PostgreSQL sẽ đọc phiên bản chưa commit.

### 5.3. REPEATABLE READ dùng snapshot ổn định

PostgreSQL REPEATABLE READ sử dụng snapshot ổn định cho transaction. Các câu SELECT tiếp theo nhìn cùng ảnh chụp, tránh non-repeatable read và phantom read trong transaction.

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Session khác thêm một đơn PENDING và COMMIT.

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
-- Vẫn thấy số lượng theo snapshot ban đầu.

COMMIT;
~~~

Đây là điểm **mạnh hơn mức tối thiểu của SQL REPEATABLE READ**, vốn vẫn cho phép phantom read. Nhưng PostgreSQL REPEATABLE READ là snapshot isolation, **không loại bỏ mọi serialization anomaly**. Ví dụ write skew trên hai hàng khác nhau vẫn có thể xảy ra.

Nếu transaction muốn cập nhật một hàng mà transaction khác đã thay đổi sau khi snapshot được thiết lập, PostgreSQL có thể báo lỗi serialization; ứng dụng phải rollback và chạy lại toàn bộ transaction.

### 5.4. SERIALIZABLE dùng Serializable Snapshot Isolation

PostgreSQL triển khai SERIALIZABLE bằng **Serializable Snapshot Isolation (SSI)**:

- Giao dịch vẫn đọc theo snapshot thay vì khóa mọi hàng đã đọc.
- Hệ thống theo dõi phụ thuộc đọc/ghi có khả năng tạo lịch không tuần tự hóa được.
- Một giao dịch có thể bị hủy với serialization failure để ngăn kết quả không hợp lệ.
- Predicate/SIREAD locks phục vụ theo dõi xung đột; chúng không hoạt động giống khóa ghi thông thường.

Mã SQLSTATE serialization failure phổ biến là 40001. Ứng dụng phải retry **toàn bộ transaction**, có giới hạn và có kiểm soát tác động ngoài database.

### 5.5. Tóm tắt PostgreSQL

| Mức | Snapshot đọc | Dirty read | Phantom trong cùng transaction | Serialization anomaly |
|---|---|---|---|---|
| READ UNCOMMITTED | Theo statement như READ COMMITTED | Không | Có thể | Có thể |
| READ COMMITTED | Mỗi statement | Không | Có thể giữa các statement | Có thể |
| REPEATABLE READ | Ổn định theo transaction | Không | Không trong PostgreSQL | Có thể |
| SERIALIZABLE | Ổn định theo transaction + kiểm tra SSI | Không | Không | Bị ngăn bằng cách có thể abort transaction |

## 6. MySQL InnoDB: consistent reads và next-key locks

### 6.1. REPEATABLE READ là mặc định của InnoDB

Với InnoDB:

- Các câu SELECT thông thường, không khóa (consistent nonlocking reads), đọc snapshot.
- Trong REPEATABLE READ, snapshot cho consistent reads được thiết lập bởi lần consistent read đầu tiên trong transaction.
- Các SELECT không khóa tiếp theo trong transaction dùng cùng read view.
- Các câu ghi và locking read có cơ chế khóa riêng.

Ví dụ:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT status
FROM orders
WHERE order_id = 10;

-- Session khác cập nhật và COMMIT.

SELECT status
FROM orders
WHERE order_id = 10;
-- Plain consistent read tiếp tục thấy snapshot cũ.

COMMIT;
~~~

### 6.2. READ COMMITTED lấy snapshot mới cho mỗi consistent read

Ở InnoDB READ COMMITTED, mỗi consistent read lấy snapshot mới, kể cả khi vẫn nằm trong cùng transaction. Do đó, lần đọc sau có thể nhìn thấy thay đổi đã commit giữa hai statement.

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Session khác INSERT một đơn PENDING và COMMIT.

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
-- Có thể thấy thêm hàng mới.

COMMIT;
~~~

### 6.3. Gap locks và next-key locks

Điểm quan trọng của InnoDB là phải phân biệt **plain consistent read** với **locking read**:

- Một truy vấn SELECT ... FOR UPDATE hoặc FOR SHARE, hay một UPDATE/DELETE, có thể khóa phạm vi chỉ mục được quét.
- Ở REPEATABLE READ, InnoDB dùng **gap locks** hoặc **next-key locks** cho một số truy vấn theo phạm vi, ngăn transaction khác chèn vào khoảng khóa tương ứng.
- Với tìm kiếm bằng unique index và điều kiện duy nhất, InnoDB có thể chỉ khóa record tìm thấy, không cần khóa gap trước nó.

Ví dụ:

~~~sql
START TRANSACTION;

SELECT *
FROM reservations
WHERE room_id = 7
  AND start_time >= '2026-12-20 10:00:00'
  AND start_time <  '2026-12-20 12:00:00'
FOR UPDATE;

-- Transaction giữ khóa cho đến COMMIT/ROLLBACK.
COMMIT;
~~~

Khóa thực tế phụ thuộc chỉ mục và phạm vi mà execution plan quét. Nếu không có chỉ mục phù hợp, vùng khóa có thể rộng hơn dự kiến. Không nên nghĩ rằng thêm FOR UPDATE luôn khóa đúng một hàng; hãy kiểm tra chỉ mục và kế hoạch truy vấn.

### 6.4. READ COMMITTED thay đổi cách dùng gap lock

Ở InnoDB READ COMMITTED, gap locking bị tắt cho phần lớn thao tác tìm kiếm thông thường; ngoại lệ gồm kiểm tra khóa ngoại và duplicate-key. Vì vậy, các thao tác chèn vào khoảng trống có thể diễn ra trong khi transaction khác đang khóa record phù hợp, và phantom có thể xuất hiện.

Điều này có thể giảm tranh chấp khóa nhưng thay đổi hành vi của truy vấn theo phạm vi. Chọn mức này cần xem lại mọi giả định về khóa dải và tính duy nhất nghiệp vụ.

### 6.5. READ UNCOMMITTED và SERIALIZABLE

- Ở READ UNCOMMITTED, các SELECT không khóa có thể đọc phiên bản cũ chưa commit; đây là dirty read.
- Ở SERIALIZABLE, nếu autocommit tắt, InnoDB chuyển các plain SELECT thành locking read dạng shared lock. Nếu autocommit bật, một SELECT độc lập có thể là transaction chỉ đọc và được xử lý như consistent read.

Đây là ví dụ cho thấy không thể chỉ nhìn tên isolation level mà bỏ qua **autocommit, loại câu lệnh và engine**.

### 6.6. Tóm tắt InnoDB

| Mức | Plain consistent SELECT | Locking read / DML theo phạm vi | Điểm cần nhớ |
|---|---|---|---|
| READ UNCOMMITTED | Có thể đọc phiên bản chưa commit. | DML vẫn cần khóa ghi. | Không dùng khi kết quả dirty read không thể chấp nhận. |
| READ COMMITTED | Snapshot mới mỗi lần đọc. | Ít gap locking hơn; ngoại lệ cho FK/duplicate check. | Phantom có thể xuất hiện. |
| REPEATABLE READ | Cùng snapshot từ consistent read đầu tiên. | Gap/next-key locks theo phạm vi quét. | Mặc định InnoDB; plain reads và locking reads có thể nhìn trạng thái khác nhau. |
| SERIALIZABLE | Khi autocommit tắt, plain SELECT thành locking read chia sẻ. | Khóa mạnh hơn. | Cần xem autocommit và transaction boundary. |

## 7. Microsoft SQL Server: locking, RCSI, SNAPSHOT và key-range locks

### 7.1. READ COMMITTED mặc định có hai cách thực thi

SQL Server dùng READ COMMITTED làm mức mặc định. Hành vi đọc phụ thuộc tùy chọn database READ_COMMITTED_SNAPSHOT:

**Khi READ_COMMITTED_SNAPSHOT = OFF**

- Cách đọc mặc định dựa trên shared locks.
- Khóa đọc được giữ theo quy tắc của mức và loại tài nguyên; chúng có thể làm writer phải chờ hoặc reader phải chờ writer.
- Mức này ngăn dirty read nhưng vẫn cho phép non-repeatable read và phantom.

**Khi READ_COMMITTED_SNAPSHOT = ON (RCSI)**

- Mỗi statement đọc một snapshot nhất quán tại thời điểm statement bắt đầu.
- Đọc dùng row versioning thay cho shared locks để bảo vệ dữ liệu khỏi các cập nhật đồng thời.
- RCSI vẫn là **READ COMMITTED**, không phải transaction-level SNAPSHOT.

RCSI được bật mặc định trên Azure SQL Database; SQL Server cài đặt truyền thống và Azure SQL Managed Instance thường có mặc định khác. Cần kiểm tra cấu hình database đang dùng.

### 7.2. SNAPSHOT là mức bổ sung

SQL Server có mức cô lập SNAPSHOT ngoài bốn mức kinh điển. Cần bật tùy chọn database ALLOW_SNAPSHOT_ISOLATION trước khi transaction sử dụng.

SNAPSHOT cung cấp transaction-level read consistency:

- Các câu đọc trong transaction nhìn phiên bản dữ liệu đã commit trước khi transaction bắt đầu.
- Reader thường không chặn writer và writer thường không chặn reader chỉ vì đọc snapshot.
- Nếu hai transaction cập nhật cùng một hàng theo cách xung đột, một transaction có thể nhận lỗi cập nhật xung đột snapshot.
- Snapshot isolation **không đồng nghĩa SERIALIZABLE**; các bất biến liên quan nhiều hàng khác nhau vẫn cần phân tích write skew.

Hai tùy chọn dễ nhầm:

| Tùy chọn | Ảnh hưởng |
|---|---|
| READ_COMMITTED_SNAPSHOT = ON | READ COMMITTED dùng snapshot ở **mỗi statement**. |
| ALLOW_SNAPSHOT_ISOLATION = ON | Cho phép ứng dụng chọn mức **SNAPSHOT theo transaction**. |

### 7.3. REPEATABLE READ giữ khóa đọc trên hàng đã đọc

Ở SQL Server REPEATABLE READ, shared locks trên các hàng đã đọc được giữ tới khi transaction kết thúc. Điều này ngăn transaction khác cập nhật hoặc xóa những hàng đã đọc.

Tuy nhiên, mức này **không khóa toàn bộ khoảng khóa của điều kiện**. Giao dịch khác vẫn có thể chèn một hàng mới thỏa điều kiện tìm kiếm, tạo phantom.

### 7.4. SERIALIZABLE dùng key-range locks

SQL Server SERIALIZABLE dùng **key-range locks** để bảo vệ vùng khóa thỏa điều kiện tìm kiếm, ngăn giao dịch khác chèn giá trị khóa mới vào phạm vi đó cho đến khi transaction kết thúc.

Ví dụ:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT *
FROM reservations
WHERE room_id = 7
  AND start_time >= '2026-12-20T10:00:00'
  AND start_time <  '2026-12-20T12:00:00';

-- Transaction khác không thể chèn một khóa thuộc
-- phạm vi được bảo vệ cho tới khi transaction kết thúc.
COMMIT TRANSACTION;
~~~

Key-range locks có thể giảm concurrency và tăng khả năng chờ/deadlock. Phạm vi khóa phụ thuộc điều kiện và chỉ mục; thiếu chỉ mục phù hợp có thể khiến việc bảo vệ phạm vi tốn kém hơn.

### 7.5. Tóm tắt SQL Server

| Cơ chế/mức | Cách đọc | Bảo vệ phantom | Cấu hình/đặc điểm |
|---|---|---|---|
| READ UNCOMMITTED | Có thể đọc dữ liệu chưa commit; tương tự NOLOCK về ảnh hưởng đọc. | Không. | Cho phép dirty read. |
| READ COMMITTED, RCSI OFF | Shared locks. | Không bảo vệ đầy đủ phạm vi giữa các statement. | Mặc định SQL Server truyền thống. |
| READ COMMITTED, RCSI ON | Row versioning, snapshot theo statement. | Không giữ snapshot chung cho toàn transaction. | Cần bật database option. |
| REPEATABLE READ | Giữ shared locks trên hàng đã đọc. | Không; hàng mới thỏa predicate vẫn có thể xuất hiện. | Khóa đọc tồn tại tới cuối transaction. |
| SNAPSHOT | Row versioning, snapshot theo transaction. | Các câu đọc thấy snapshot ổn định. | Mức bổ sung; cần ALLOW_SNAPSHOT_ISOLATION. |
| SERIALIZABLE | Lock-based với key-range locks. | Có. | Khóa dải có thể giảm concurrency. |

## 8. Oracle Database: statement consistency và transaction consistency

### 8.1. Hai mức cô lập giao dịch chính

Oracle Database cung cấp hai isolation level giao dịch:

- READ COMMITTED là mặc định.
- SERIALIZABLE cung cấp transaction-level read consistency.

Oracle **không cung cấp READ UNCOMMITTED** vì không cho phép dirty read, và **không cung cấp REPEATABLE READ như một mức riêng**. Để có snapshot ổn định theo transaction, ứng dụng dùng SERIALIZABLE hoặc transaction READ ONLY tùy nhu cầu.

### 8.2. READ COMMITTED: snapshot theo câu truy vấn

Mỗi query trong transaction Oracle READ COMMITTED chỉ nhìn dữ liệu đã commit trước thời điểm query bắt đầu. Một query không nhìn thấy thay đổi commit giữa lúc chính query đó đang chạy.

Nhưng query thứ hai trong cùng transaction có thể thấy các thay đổi đã commit sau query đầu tiên. Đây là statement-level read consistency.

### 8.3. SERIALIZABLE: snapshot theo transaction và lỗi ORA-08177

Oracle SERIALIZABLE cho các câu truy vấn trong transaction nhìn ảnh chụp dữ liệu ở thời điểm transaction bắt đầu. Nếu transaction cố cập nhật hàng đã bị transaction khác thay đổi và commit sau khi transaction hiện tại bắt đầu, Oracle có thể báo:

~~~text
ORA-08177: can't serialize access for this transaction
~~~

Ứng dụng cần xử lý lỗi này theo chính sách retry hoặc báo xung đột.

### 8.4. Đọc không khóa không bảo vệ mọi bất biến nghiệp vụ

Oracle không giữ read locks trên mọi hàng chỉ vì transaction đã đọc chúng, kể cả ở SERIALIZABLE. Vì vậy, nếu ứng dụng tự kiểm tra một quy tắc nhiều bảng rồi ghi dữ liệu dựa trên kết quả đọc, không được mặc định rằng những hàng đã đọc sẽ không thay đổi trước khi transaction kết thúc.

Ví dụ, bảng `on_call(doctor_id, is_on_call)` có hai bác sĩ A và B đang trực. T1 và T2 đều đọc thấy có hai bác sĩ trực; T1 cập nhật A thành `FALSE`, còn T2 cập nhật B thành `FALSE`. Vì hai transaction sửa hai hàng khác nhau, không có khóa ghi xung đột trực tiếp trên cùng một hàng. Ứng dụng không được giả định rằng việc đọc cả hai hàng đã tự khóa chúng để bảo vệ quy tắc “luôn có ít nhất một bác sĩ trực”.

Để thực thi quy tắc liên hàng, cần dùng constraint phù hợp, khóa hàng đại diện, SELECT ... FOR UPDATE trên tài nguyên kiểm soát chung hoặc thiết kế lại mô hình. **Không nên coi việc đặt mức SERIALIZABLE là thay thế cho mọi ràng buộc nghiệp vụ do ứng dụng tự kiểm tra.**

### 8.5. Cú pháp minh họa Oracle

Đặt mức cho một transaction phải thực hiện ở đầu transaction:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Các thao tác đọc/ghi tiếp theo

COMMIT;
~~~

Hoặc dùng ALTER SESSION SET ISOLATION_LEVEL = SERIALIZABLE để đặt hành vi cho các transaction trong session theo cấu hình cần thiết. Cú pháp và trạng thái session phải được kiểm soát cẩn thận trong connection pool.

### 8.6. Tóm tắt Oracle

| Chế độ | Phạm vi snapshot | Đặc điểm |
|---|---|---|
| READ COMMITTED | Mỗi query | Mặc định; không dirty read; query sau có thể thấy dữ liệu commit mới. |
| SERIALIZABLE | Toàn transaction | Snapshot transaction; có thể nhận ORA-08177 khi cập nhật hàng xung đột. |
| READ ONLY | Toàn transaction | Chỉ đọc, hữu ích cho báo cáo nhất quán; không phải mức thứ năm trong bốn mức SQL thông dụng. |

## 9. Đặt các DBMS cạnh nhau qua cùng một tình huống

### 9.1. Hai SELECT trong cùng transaction

Tình huống: T1 đọc số dư; T2 cập nhật và commit; T1 đọc lại.

| DBMS và chế độ | T1 có thể thấy giá trị mới ở SELECT thứ hai? |
|---|---|
| PostgreSQL READ COMMITTED | Có; mỗi statement có snapshot mới. |
| PostgreSQL REPEATABLE READ | Không; transaction giữ snapshot ổn định. |
| MySQL/InnoDB READ COMMITTED | Có; mỗi consistent read lấy snapshot mới. |
| MySQL/InnoDB REPEATABLE READ | Plain consistent read thường không; dùng snapshot từ consistent read đầu tiên. |
| SQL Server READ COMMITTED, RCSI OFF | Có thể; mỗi câu đọc có khóa và không giữ cùng snapshot cho toàn transaction. |
| SQL Server READ COMMITTED, RCSI ON | Có; snapshot mới theo statement. |
| SQL Server SNAPSHOT | Không; snapshot ổn định theo transaction. |
| Oracle READ COMMITTED | Có; mỗi query có snapshot riêng. |
| Oracle SERIALIZABLE | Không; transaction đọc snapshot từ đầu transaction. |

### 9.2. Một hàng mới được chèn vào phạm vi đã đọc

T1 truy vấn `status = 'PENDING'`; T2 chèn đơn PENDING rồi commit; T1 chạy lại truy vấn.

| DBMS và chế độ | Hành vi đọc điển hình |
|---|---|
| PostgreSQL READ COMMITTED | Có thể thấy phantom ở câu SELECT sau. |
| PostgreSQL REPEATABLE READ | Không thấy hàng mới trong snapshot transaction. |
| MySQL/InnoDB READ COMMITTED | Consistent read mới có thể thấy phantom. |
| MySQL/InnoDB REPEATABLE READ | Plain consistent read giữ snapshot; locking range read có gap/next-key locks theo phạm vi quét. |
| SQL Server READ COMMITTED | Có thể thấy phantom ở câu sau. |
| SQL Server REPEATABLE READ | Có thể thấy phantom vì giữ khóa hàng đã đọc nhưng không khóa dải đầy đủ. |
| SQL Server SERIALIZABLE | Key-range locks ngăn chèn hàng vào phạm vi được bảo vệ. |
| Oracle READ COMMITTED | Query sau có thể thấy hàng đã commit. |
| Oracle SERIALIZABLE | Snapshot transaction không thấy hàng mới. |

### 9.3. Hai transaction sửa các hàng khác nhau nhưng cùng phá quy tắc chung

T1 và T2 cùng đọc điều kiện “còn ít nhất một nhân viên trực”; mỗi transaction tắt trạng thái trực của một nhân viên khác nhau.

- PostgreSQL REPEATABLE READ có thể cho write skew; SERIALIZABLE SSI có thể hủy một transaction.
- SQL Server SNAPSHOT có thể cho phép write skew khi các transaction sửa các hàng khác nhau; SERIALIZABLE dùng khóa phạm vi để bảo vệ điều kiện.
- MySQL/InnoDB REPEATABLE READ cần xem các câu đọc là consistent read hay locking read; locking read với chỉ mục/phạm vi phù hợp có thể tạo khóa dải. Không thể suy luận chỉ từ tên mức.
- Oracle SERIALIZABLE cung cấp snapshot transaction nhưng không khóa mọi hàng chỉ được đọc; quy tắc liên hàng cần cơ chế khóa/constraint bổ sung nếu ứng dụng tự kiểm tra.

**Kết luận:** khi bất biến nghiệp vụ liên quan nhiều hàng, hãy thử đúng lịch đọc/ghi và cơ chế DBMS cụ thể. Không lấy kết quả thử trên PostgreSQL để suy ra MySQL, SQL Server hay Oracle sẽ xử lý giống hệt.

## 10. Cấu hình và cú pháp theo hệ quản trị

### 10.1. PostgreSQL

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT current_setting('transaction_isolation');

COMMIT;
~~~

Có thể đặt mức cho transaction bằng BEGIN ISOLATION LEVEL ... hoặc SET TRANSACTION ISOLATION LEVEL ... trước câu lệnh truy vấn/ghi đầu tiên. PostgreSQL không cho đổi mức cô lập sau khi transaction đã thực hiện truy vấn hoặc thao tác dữ liệu.

### 10.2. MySQL / InnoDB

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;

SELECT @@transaction_isolation;

COMMIT;
~~~

Có thể đặt cho session hoặc global tùy phạm vi. Kiểm tra engine của bảng: các mô tả snapshot và gap/next-key lock ở bài này áp dụng cho **InnoDB**.

### 10.3. SQL Server

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT *
FROM orders
WHERE status = 'PENDING';

COMMIT TRANSACTION;
~~~

Kiểm tra tùy chọn database:

~~~sql
SELECT
    name,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc
FROM sys.databases
WHERE name = DB_NAME();
~~~

Bật row-versioning option là thao tác ở cấp database và cần quyền phù hợp; phải đánh giá ảnh hưởng tới ứng dụng và vận hành trước khi thay đổi.

### 10.4. Oracle Database

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

COMMIT;
~~~

Lệnh SET TRANSACTION phải là câu lệnh đầu tiên của transaction. Oracle chỉ hỗ trợ các lựa chọn mức cô lập nêu trong tài liệu sản phẩm; không sao chép nguyên câu SET TRANSACTION ISOLATION LEVEL REPEATABLE READ từ DBMS khác sang Oracle.

### 10.5. Cấu hình phải được kiểm tra ở đúng phạm vi

Một ứng dụng dùng connection pool có thể nhận lại một connection đã được thiết lập session trước đó. Nếu một request đổi isolation level cho session mà không khôi phục cấu hình, request tiếp theo có thể vô tình chạy ở mức khác dự kiến.

Checklist cấu hình:

1. Mức cô lập mặc định ở server/database là gì?
2. Ứng dụng có ghi đè ở session hoặc transaction không?
3. Connection pool có reset session state khi trả kết nối không?
4. Database option như RCSI hoặc ALLOW_SNAPSHOT_ISOLATION đã bật chưa?
5. Bảng có dùng đúng engine hỗ trợ cơ chế đang mô tả không?
6. Mọi transaction có bắt đầu và kết thúc đúng cách không?

## 11. Thiết kế thử nghiệm để hiểu đúng implementation

### 11.1. Không thử bằng một session duy nhất

Isolation là hành vi của **nhiều transaction tương tác**. Một câu SELECT chạy riêng lẻ không chứng minh hệ thống ngăn dirty read, phantom hoặc write skew.

Mỗi thử nghiệm cần:

- Hai hoặc nhiều session kết nối độc lập tới cùng database.
- Dữ liệu chuẩn bị trước với khóa rõ ràng.
- Các thao tác có thứ tự xen kẽ được ghi lại.
- Ghi nhận session nào chờ, session nào commit/rollback, session nào nhận lỗi.
- Khôi phục dữ liệu sau thử nghiệm.

### 11.2. Ma trận thử nghiệm tối thiểu

| Thử nghiệm | Session 1 | Session 2 | Điều cần quan sát |
|---|---|---|---|
| Dirty read | Cập nhật nhưng chưa commit. | SELECT cùng hàng. | Có nhìn thấy giá trị chưa commit không? |
| Non-repeatable read | SELECT một hàng hai lần. | UPDATE và COMMIT giữa hai lần đọc. | Lần đọc thứ hai có thấy giá trị mới không? |
| Phantom read | SELECT theo predicate hai lần. | INSERT hàng thỏa predicate và COMMIT. | Tập kết quả có thêm hàng không? |
| Lost update | Đọc giá trị rồi cập nhật. | Cùng đọc và cập nhật hàng. | Có thao tác nào bị ghi đè không? |
| Write skew | Cùng đọc một bất biến nhiều hàng. | Sửa hàng khác nhau theo cùng quyết định. | Cả hai có commit và phá bất biến không? |
| Lock wait | Khóa một hàng. | Cập nhật/khóa cùng hàng. | Có chờ, timeout hoặc lỗi không? |

### 11.3. Ghi lại cả kết quả lẫn kế hoạch

Khi kết quả khác kỳ vọng, không vội kết luận DBMS “không tuân chuẩn”. Hãy kiểm tra:

- Mức cô lập thực tế của từng session.
- Có bật RCSI/SNAPSHOT hoặc tùy chọn engine hay không.
- Câu SELECT là consistent read hay locking read.
- autocommit đang bật hay tắt.
- Câu lệnh có nằm trong cùng transaction hay không.
- Chỉ mục và execution plan có làm thay đổi phạm vi khóa hay không.
- Một transaction có thực sự commit hay đã rollback/hủy do timeout, deadlock hoặc serialization failure.

## 12. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Cùng tên REPEATABLE READ thì mọi DBMS giống nhau.” | Chuẩn đặt cam kết tối thiểu; implementation có thể mạnh hơn hoặc dùng cơ chế khác. |
| “REPEATABLE READ theo chuẩn ngăn phantom.” | Theo bảng hiện tượng SQL, mức này vẫn có thể cho phép phantom; PostgreSQL và một số implementation snapshot có thể mạnh hơn. |
| “Có snapshot transaction thì chắc chắn serializable.” | Snapshot isolation có thể cho write skew. |
| “Không dirty read nghĩa là không thể đọc dữ liệu cũ.” | Một snapshot hợp lệ có thể cố ý cho thấy phiên bản cũ đã commit. Đó không phải dirty read. |
| “SERIALIZABLE luôn khóa mọi hàng đã đọc.” | PostgreSQL SSI theo dõi phụ thuộc; Oracle không giữ read locks cho mọi hàng; SQL Server và InnoDB có cơ chế khóa riêng. |
| “SELECT FOR UPDATE khóa cả những hàng chưa tồn tại.” | Khóa hàng không tự bảo vệ khoảng trống; cần hiểu gap/next-key/key-range/predicate mechanism của DBMS. |
| “SQL Server READ COMMITTED luôn dùng khóa.” | Khi RCSI bật, READ COMMITTED dùng row versioning cho snapshot từng statement. |
| “SQL Server SNAPSHOT và SERIALIZABLE giống nhau.” | SNAPSHOT là mức bổ sung transaction-level snapshot; SERIALIZABLE dùng key-range locking để ngăn phantom. |
| “MySQL luôn có REPEATABLE READ.” | Mặc định được nói tới là InnoDB; engine và cấu hình khác có thể khác. |
| “Oracle hỗ trợ đủ bốn mức SQL.” | Oracle cung cấp READ COMMITTED và SERIALIZABLE; không có READ UNCOMMITTED hoặc REPEATABLE READ như mức riêng. |
| “Đặt SERIALIZABLE là không cần retry.” | Một số DBMS từ chối giao dịch khi phát hiện xung đột; ứng dụng phải xử lý lỗi theo đúng sản phẩm. |
| “Isolation thay thế UNIQUE/CHECK/FOREIGN KEY.” | Constraint bảo vệ bất biến dữ liệu; isolation điều phối giao dịch đồng thời. Hai lớp bổ trợ nhau. |

## 13. Chọn mức cô lập và cơ chế phù hợp

### 13.1. Quy trình ra quyết định

~~~mermaid
flowchart TD
    A["Xác định bất biến nghiệp vụ"] --> B{"Quy tắc nằm trong một hàng?"}
    B -->|Có| C["Ưu tiên constraint hoặc UPDATE nguyên tử"]
    B -->|Không| D["Phân tích các hàng và predicate liên quan"]
    C --> E{"Nhiều giao dịch có thể xung đột?"}
    D --> E
    E -->|Không đáng kể| F["READ COMMITTED có thể đủ"]
    E -->|Có| G{"Cần snapshot ổn định hay ngăn phantom/write skew?"}
    G -->|Snapshot ổn định| H["Đánh giá REPEATABLE READ / SNAPSHOT"]
    G -->|Bảo đảm tuần tự| I["Đánh giá SERIALIZABLE hoặc khóa phạm vi"]
    H --> J["Kiểm thử theo đúng DBMS và cấu hình"]
    I --> J
    F --> J
    J --> K["Thiết kế retry, quan sát và kiểm thử tải"]
~~~

### 13.2. Câu hỏi trước khi chọn

1. Bất biến nào phải luôn đúng: duy nhất, tồn kho không âm, còn ít nhất một người trực hay không đặt trùng thời gian?
2. Quy tắc đó có thể được biểu diễn bằng PRIMARY KEY, UNIQUE, CHECK, FOREIGN KEY hoặc constraint chuyên biệt không?
3. Ứng dụng cần snapshot nhất quán trong **một statement** hay **toàn transaction**?
4. Có truy vấn theo predicate cần ngăn phantom hoặc chèn vào phạm vi không?
5. Có nguy cơ write skew do các giao dịch cập nhật những hàng khác nhau không?
6. DBMS cụ thể đang dùng snapshot, row locks, range locks hay SSI?
7. Khi xung đột, DBMS chờ, trả lỗi hay hủy transaction?
8. Ứng dụng đã xử lý retry toàn transaction, idempotency và side effect chưa?
9. Mức cô lập đã được thử với nhiều session và dữ liệu đại diện chưa?
10. Đã đo thời gian chờ khóa, deadlock, serialization failure, throughput và độ trễ chưa?

### 13.3. Nguyên tắc thực hành

- Bắt đầu từ READ COMMITTED nếu phù hợp với yêu cầu và thiết kế câu lệnh nguyên tử; đây là mức mặc định của PostgreSQL, SQL Server truyền thống và Oracle.
- Với InnoDB, hiểu rằng mặc định là REPEATABLE READ, và phân biệt plain consistent reads với locking reads.
- Dùng snapshot transaction khi cần đọc ổn định trong transaction, nhưng kiểm tra write skew và quy tắc liên hàng.
- Dùng SERIALIZABLE khi cần bảo đảm tương đương tuần tự cho các transaction đã commit và ứng dụng xử lý được retry.
- Dùng khóa dải hoặc khóa hàng đại diện khi cần bảo vệ phạm vi cụ thể và có thể chứng minh thứ tự khóa.
- Giữ transaction ngắn; không chờ người dùng hoặc gọi dịch vụ bên ngoài trong lúc giữ khóa.
- Kiểm tra constraint ở DBMS thay vì chỉ SELECT trước rồi tin rằng dữ liệu chưa thay đổi.

## 14. Tài liệu tham khảo chính thức

Các bảng so sánh trong bài dựa trên tài liệu sản phẩm dưới đây. Khi triển khai, hãy mở tài liệu tương ứng với **phiên bản và cấu hình đang vận hành**:

1. [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): mô tả READ COMMITTED, REPEATABLE READ, SERIALIZABLE, snapshot và serialization failure.
2. [PostgreSQL – SET TRANSACTION](https://www.postgresql.org/docs/current/sql-set-transaction.html): cú pháp và phạm vi đặt isolation level.
3. [MySQL 8.4 – InnoDB Transaction Isolation Levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html): mặc định InnoDB, consistent reads, gap/next-key locks và autocommit.
4. [Microsoft SQL Server – SET TRANSACTION ISOLATION LEVEL](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql?view=sql-server-ver17): các mức, READ_COMMITTED_SNAPSHOT, SNAPSHOT và key-range locks.
5. [Microsoft SQL Server – Transaction Locking and Row Versioning Guide](https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-transaction-locking-and-row-versioning-guide?view=sql-server-ver17): cơ chế khóa và row versioning.
6. [Oracle – SQL Processing for Application Developers](https://docs.oracle.com/en/database/oracle/oracle-database/26/adfns/sql-processing-for-application-developers.html): các mức cô lập Oracle cung cấp, read consistency và SERIALIZABLE.
7. [Oracle – SET TRANSACTION](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/SET-TRANSACTION.html): cú pháp đặt isolation level và yêu cầu câu lệnh đầu transaction.

## 15. Bài tập tự kiểm tra

### Câu 1. Cam kết chuẩn

Theo bảng cam kết SQL, mức REPEATABLE READ có bắt buộc ngăn phantom read không?

**Đáp án:** không. Chuẩn SQL cho phép phantom read ở REPEATABLE READ. Một DBMS có thể triển khai mạnh hơn, ví dụ PostgreSQL giữ snapshot transaction và không cho phantom trong mức này.

### Câu 2. PostgreSQL

Vì sao READ UNCOMMITTED trên PostgreSQL không cho phép dirty read?

**Đáp án:** PostgreSQL ánh xạ mức này sang READ COMMITTED; nó không cung cấp dirty read.

### Câu 3. InnoDB

Ở InnoDB REPEATABLE READ, vì sao không nên coi plain SELECT và SELECT ... FOR UPDATE luôn nhìn cùng một trạng thái?

**Đáp án:** plain SELECT là consistent read theo snapshot; locking read và DML dùng trạng thái/khóa phục vụ cập nhật hiện hành. MySQL cảnh báo trộn hai loại đọc này có thể khiến transaction quan sát các trạng thái khác nhau.

### Câu 4. SQL Server

Phân biệt READ_COMMITTED_SNAPSHOT và ALLOW_SNAPSHOT_ISOLATION.

**Đáp án:** RCSI làm READ COMMITTED dùng snapshot ở cấp statement; ALLOW_SNAPSHOT_ISOLATION cho phép chọn mức SNAPSHOT với snapshot ở cấp transaction.

### Câu 5. Oracle

Oracle có thể đặt READ UNCOMMITTED hoặc REPEATABLE READ như các mức riêng không?

**Đáp án:** không. Oracle cung cấp READ COMMITTED và SERIALIZABLE; transaction READ ONLY là một chế độ chỉ đọc với snapshot transaction, không phải mức thứ năm của bảng bốn mức SQL.

### Câu 6. Snapshot và serializable

Một transaction đọc hai hàng rồi cập nhật một hàng; transaction khác đọc cùng hai hàng rồi cập nhật hàng còn lại. Vì sao snapshot isolation có thể cho cả hai commit?

**Đáp án:** các transaction ghi những hàng khác nhau, nên không nhất thiết có xung đột ghi trực tiếp; tuy nhiên, kết quả kết hợp có thể phá một bất biến chung. Đây là write skew và cần cơ chế serializable hoặc khóa/constraint phù hợp.

### Câu 7. Khóa phạm vi

Vì sao khóa các hàng hiện có chưa chắc ngăn được phantom?

**Đáp án:** giao dịch khác có thể chèn một hàng mới vào vùng giá trị thỏa predicate. Cần cơ chế bảo vệ phạm vi như gap/next-key locks, key-range locks, predicate mechanism hoặc thiết kế khác.

### Câu 8. Đọc hai lần

T1 chạy hai SELECT trong cùng transaction, T2 commit thay đổi giữa hai câu. DBMS nào trong bài có thể cho T1 thấy giá trị mới ở lần SELECT thứ hai khi dùng mặc định?

**Đáp án:** PostgreSQL READ COMMITTED, MySQL/InnoDB READ COMMITTED, Oracle READ COMMITTED; SQL Server READ COMMITTED cũng có thể, dù cách đọc phụ thuộc RCSI bật hay tắt. InnoDB mặc định REPEATABLE READ và PostgreSQL mặc định READ COMMITTED nên phải phân biệt mặc định theo DBMS.

### Câu 9. Lỗi serialization

PostgreSQL SERIALIZABLE trả SQLSTATE 40001. Ứng dụng nên làm gì?

**Đáp án:** rollback và retry toàn bộ transaction với giới hạn, backoff/jitter; không chỉ lặp câu lệnh cuối hoặc lặp side effect bên ngoài một cách vô điều kiện.

### Câu 10. Chọn phương án

Một hệ thống đặt phòng phải ngăn hai lượt đặt chồng thời gian. Có thể chỉ dùng READ COMMITTED và kiểm tra SELECT xem đã có phòng trống trước khi INSERT không?

**Đáp án:** không đủ. Hai transaction có thể cùng thấy khoảng thời gian trống rồi cùng chèn. Cần constraint hoặc cơ chế khóa/phạm vi/serializable phù hợp với DBMS và mô hình dữ liệu; phải thử bằng hai session đồng thời.

### Câu 11. Tài liệu phiên bản

Một nhóm phát triển chuyển ứng dụng từ MySQL/InnoDB sang PostgreSQL nhưng giữ nguyên giả định “mặc định REPEATABLE READ”. Rủi ro là gì?

**Đáp án:** mặc định PostgreSQL là READ COMMITTED, còn InnoDB mặc định REPEATABLE READ. Hành vi snapshot và locking khác nhau; phải kiểm tra mức cô lập và thử nghiệm đồng thời lại.

### Câu 12. Kế hoạch kiểm thử

Hãy đề xuất ít nhất năm yếu tố cần ghi lại khi so sánh isolation giữa hai DBMS.

**Gợi ý đáp án:** phiên bản và engine; isolation level thực tế; tùy chọn snapshot/row versioning; autocommit và transaction boundary; hai lịch session; khóa/chờ/lỗi; kết quả đọc; execution plan/index; thời gian thực thi; retry và deadlock.

## 16. Ghi nhớ

1. **Chuẩn SQL quy định cam kết**, còn DBMS chọn cơ chế thực thi. Cùng tên mức cô lập không bảo đảm cùng hành vi chi tiết, mức mặc định hoặc hiệu năng.
2. Bảng chuẩn dùng ba hiện tượng dirty read, non-repeatable read và phantom read; nó **không mô tả hết** lost update, read skew, write skew và mọi serialization anomaly.
3. PostgreSQL mặc định READ COMMITTED; READ UNCOMMITTED được ánh xạ thành READ COMMITTED; REPEATABLE READ dùng snapshot ổn định, ngăn phantom nhưng vẫn có thể write skew; SERIALIZABLE dùng SSI và có thể abort transaction.
4. MySQL/InnoDB mặc định REPEATABLE READ; plain consistent reads dùng snapshot, còn locking reads/DML có gap hoặc next-key locks theo điều kiện và chỉ mục. READ COMMITTED dùng snapshot mới mỗi consistent read và giảm gap locking.
5. SQL Server READ COMMITTED có thể dùng shared locks hoặc RCSI theo cấu hình; SNAPSHOT là mức bổ sung transaction-level; SERIALIZABLE dùng key-range locks.
6. Oracle cung cấp READ COMMITTED và SERIALIZABLE; không hỗ trợ READ UNCOMMITTED/REPEATABLE READ như mức riêng. SERIALIZABLE dùng snapshot transaction và có thể báo ORA-08177 khi xung đột ghi.
7. **Snapshot isolation không tự đồng nghĩa serializable**. Với quy tắc nhiều hàng, cần xem write skew và cách bảo vệ bất biến bằng constraint, khóa hoặc serializable.
8. Trước khi triển khai, kiểm tra phiên bản, engine, cấu hình database/session/transaction, thử nhiều session và đo lock wait, deadlock, serialization failure cùng throughput.
