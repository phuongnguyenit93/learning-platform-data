# Tính cô lập (Isolation) và khả năng nhiều giao dịch cùng hoạt động

Một cửa hàng chỉ còn **một sản phẩm trong kho**. Hai khách hàng cùng đặt sản phẩm gần như đồng thời. Nếu cả hai giao dịch đều đọc thấy tồn kho bằng 1 rồi cùng xác nhận đơn, hệ thống có thể bán hai sản phẩm trong khi chỉ có một sản phẩm thực tế. Một ngân hàng cũng có thể gặp lỗi tương tự khi hai giao dịch cùng đọc số dư, cùng tính toán và ghi đè kết quả của nhau.

Hệ quản trị cơ sở dữ liệu cho phép nhiều giao dịch chạy đồng thời để phục vụ nhiều người dùng và tận dụng tài nguyên. Nhưng khi các giao dịch cùng đọc hoặc thay đổi dữ liệu liên quan, **thứ tự thực thi có thể ảnh hưởng kết quả**. Cơ chế **kiểm soát đồng thời (concurrency control)** và **mức cô lập (isolation level)** quyết định những tương tác nào được phép, khi nào giao dịch phải chờ và khi nào hệ thống phải từ chối một giao dịch để bảo vệ tính đúng đắn.

Bài học thuộc chương **Giao dịch** của học phần **DATABASE_FUNDAMENTALS**. Nội dung kết nối giao dịch với mô hình dữ liệu, khóa và ràng buộc toàn vẹn, SQL, truy cập đồng thời, chỉ mục và vận hành cơ sở dữ liệu. Các ví dụ thực hành dùng **PostgreSQL**; hành vi và cú pháp ở DBMS khác có thể khác nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao nhiều giao dịch đồng thời cần cơ chế cô lập và phân biệt **thực thi tuần tự** với **thực thi xen kẽ**.
2. Mô tả các bất thường phổ biến: **dirty read**, **non-repeatable read**, **phantom read**, **lost update**, **read skew** và **write skew**.
3. Nêu bốn mức cô lập SQL thường gặp và hiểu cách PostgreSQL triển khai chúng.
4. Giải thích khái niệm **MVCC**, snapshot, khóa và vai trò của chúng trong việc đọc/ghi đồng thời.
5. Chọn mức cô lập và kỹ thuật bảo vệ dữ liệu phù hợp với quy tắc nghiệp vụ.
6. Sử dụng `BEGIN`, `COMMIT`, `ROLLBACK`, `SET TRANSACTION`, `SELECT ... FOR UPDATE` và các câu lệnh cập nhật nguyên tử.
7. Nhận biết **deadlock**, lỗi serialization và cách thiết kế retry an toàn.
8. Thực hành hai phiên SQL để quan sát giao dịch chờ, dữ liệu nhìn thấy và xung đột.
9. Phân biệt trách nhiệm của isolation với `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK` và các quy tắc nghiệp vụ.

## 2. Vì sao cần tính cô lập?

### 2.1. Giao dịch và thao tác đồng thời

**Giao dịch (transaction)** là một đơn vị công việc gồm một hoặc nhiều thao tác đọc/ghi dữ liệu. Giao dịch thường bắt đầu bằng `BEGIN` và kết thúc bằng `COMMIT` hoặc `ROLLBACK`.

Ví dụ chuyển tiền giữa hai tài khoản:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 101;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 202;

COMMIT;
~~~

Hai câu `UPDATE` thuộc cùng một giao dịch. Nếu thao tác thứ hai thất bại và ứng dụng rollback, thao tác trừ tiền cũng bị hoàn tác. Tuy nhiên, một giao dịch đúng khi chạy một mình chưa chắc còn đúng khi **nhiều giao dịch chạy xen kẽ**.

Giả sử có hai giao dịch:

- **T1:** khách A đặt hàng và giảm tồn kho.
- **T2:** khách B đặt cùng sản phẩm và cũng giảm tồn kho.

Hai giao dịch có thể chạy đồng thời trên nhiều kết nối. DBMS cần xác định giao dịch nào được nhìn thấy thay đổi của giao dịch kia, giao dịch nào phải đợi và có cần hủy một giao dịch hay không.

### 2.2. Thực thi tuần tự và thực thi xen kẽ

Một lịch thực thi **tuần tự (serial schedule)** chạy trọn T1 rồi mới chạy T2, hoặc ngược lại:

~~~text
T1: R(A)  W(A)  COMMIT
T2:                    R(A)  W(A)  COMMIT
~~~

Một lịch thực thi **xen kẽ (interleaved schedule)** trộn các thao tác:

~~~text
T1: R(A)       W(A)              COMMIT
T2:       R(A)       W(A)        COMMIT
~~~

Thực thi xen kẽ có thể cho kết quả tương đương một thứ tự tuần tự hợp lệ, nhưng không phải mọi cách xen kẽ đều an toàn. Một lịch được gọi là **tuần tự hóa được (serializable)** nếu kết quả và ảnh hưởng quan sát được tương đương với ít nhất một thứ tự chạy tuần tự của các giao dịch.

**Isolation** mô tả mức độ giao dịch bị tách khỏi các thay đổi đồng thời. Mục tiêu của các mức cao hơn là loại bỏ thêm những lịch thực thi có thể dẫn đến kết quả không nhất quán, đổi lại có thể tăng chờ đợi hoặc khiến giao dịch phải chạy lại.

### 2.3. Isolation không có nghĩa mọi giao dịch phải chạy lần lượt

DBMS tìm cách cho phép các giao dịch độc lập tiếp tục đồng thời, chỉ phối hợp khi chúng tranh chấp dữ liệu hoặc có thể vi phạm quy tắc chung. Cơ chế thực tế có thể kết hợp:

- **MVCC (Multi-Version Concurrency Control):** duy trì nhiều phiên bản hàng để giao dịch đọc snapshot phù hợp.
- **Khóa (locks):** phối hợp hoặc ngăn các thao tác ghi/xung đột.
- **Kiểm tra xung đột:** phát hiện lịch thực thi có nguy cơ không tuần tự hóa được.
- **Hủy và retry:** từ chối một giao dịch để giữ tính đúng đắn.

Isolation là một phần của tính chất **ACID**, nhưng không thay thế các quy tắc nghiệp vụ hay ràng buộc dữ liệu.

## 3. Nhắc lại ACID và vị trí của Isolation

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| **Atomicity – Tính nguyên tử** | Các thao tác trong giao dịch cùng thành công hoặc cùng bị hoàn tác. | Trừ tiền và cộng tiền trong chuyển khoản. |
| **Consistency – Tính nhất quán** | Giao dịch hợp lệ đưa dữ liệu từ một trạng thái thỏa ràng buộc sang trạng thái thỏa ràng buộc khác. | Số dư không âm nếu nghiệp vụ và constraint yêu cầu. |
| **Isolation – Tính cô lập** | Các giao dịch đồng thời không quan sát ảnh hưởng xen kẽ theo cách vi phạm mức cô lập đã chọn. | Hai giao dịch không cùng bán vượt tồn kho. |
| **Durability – Tính bền vững** | Sau khi commit thành công, kết quả được lưu bền theo cam kết của DBMS. | Khởi động lại hệ thống không làm mất giao dịch đã commit trong điều kiện vận hành được bảo đảm. |

**Consistency không tự xuất hiện chỉ vì dùng transaction.** Người thiết kế phải xác định quy tắc và thực thi bằng khóa, `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, logic giao dịch hoặc cơ chế phù hợp khác.

Ví dụ, nếu nghiệp vụ yêu cầu mỗi mã đơn duy nhất, transaction đơn lẻ không ngăn hai kết nối cùng tạo mã trùng. Cần ràng buộc `UNIQUE` ở DBMS để xử lý cả hai thao tác ghi đồng thời.

## 4. Những bất thường khi giao dịch chạy đồng thời

Để đọc ví dụ, dùng ký hiệu:

- `R1(x)`: giao dịch T1 đọc dữ liệu x.
- `W1(x)`: giao dịch T1 ghi dữ liệu x.
- `C1`: T1 commit.
- `A1`: T1 rollback/abort.

### 4.1. Dirty read – đọc dữ liệu chưa commit

Dirty read xảy ra khi một giao dịch đọc giá trị do giao dịch khác ghi nhưng **chưa commit**. Nếu giao dịch ghi sau đó rollback, giao dịch đọc đã dựa trên một giá trị không bao giờ trở thành dữ liệu đã commit.

Ví dụ:

~~~text
T1: UPDATE accounts SET balance = 0 WHERE id = 1
T2: SELECT balance FROM accounts WHERE id = 1  -- thấy 0
T1: ROLLBACK
T2: tiếp tục xử lý dựa trên 0
~~~

T2 đã đọc một thay đổi bị hủy. Đây là dirty read.

**PostgreSQL không cho phép dirty read**, kể cả khi khai báo `READ UNCOMMITTED`; mức này được xử lý như `READ COMMITTED`. DBMS khác có thể có hành vi khác.

### 4.2. Non-repeatable read – đọc lại cùng dòng nhưng giá trị đổi

T1 đọc một hàng, T2 cập nhật và commit hàng đó, sau đó T1 đọc lại cùng hàng và thấy giá trị mới:

~~~text
T1: SELECT balance FROM accounts WHERE id = 1  -- 1000
T2: UPDATE accounts SET balance = 1200 WHERE id = 1
T2: COMMIT
T1: SELECT balance FROM accounts WHERE id = 1  -- 1200
~~~

Trong một giao dịch, cùng một truy vấn theo khóa có thể trả giá trị khác ở hai thời điểm. Đây là **non-repeatable read**.

### 4.3. Phantom read – tập hàng thỏa điều kiện thay đổi

Phantom read liên quan đến **một điều kiện lọc**. T1 đọc tất cả đơn có trạng thái `PENDING`; T2 chèn một đơn mới thỏa điều kiện rồi commit; T1 chạy lại truy vấn và thấy thêm hàng:

~~~text
T1: SELECT * FROM orders WHERE status = 'PENDING' -- 5 hàng
T2: INSERT INTO orders(order_id, status) VALUES (99, 'PENDING')
T2: COMMIT
T1: SELECT * FROM orders WHERE status = 'PENDING' -- 6 hàng
~~~

Hàng mới xuất hiện trong lần đọc sau được gọi là **phantom**. Khác với non-repeatable read tập trung vào một hàng đã đọc, phantom liên quan đến việc **tập hàng phù hợp điều kiện** thay đổi.

### 4.4. Lost update – cập nhật của một giao dịch bị ghi đè

Giả sử tồn kho ban đầu là 10. Hai giao dịch đọc số lượng và ứng dụng tự tính giá trị mới:

~~~text
T1 đọc stock = 10
T2 đọc stock = 10
T1 tính 10 - 2 = 8
T2 tính 10 - 3 = 7
T1 ghi stock = 8 và COMMIT
T2 ghi stock = 7 và COMMIT
~~~

Kết quả cuối là 7, trong khi nếu cả hai lần bán đều hợp lệ thì tồn kho phải là 5. Kết quả T2 đã ghi đè thay đổi của T1: **lost update**.

Trong PostgreSQL `READ COMMITTED`, câu `UPDATE inventory SET stock = stock - 2 ...` thực hiện phép trừ trên phiên bản hàng được cập nhật sau khi chờ khóa thích hợp; đây là cách an toàn hơn so với đọc số vào ứng dụng rồi ghi lại một hằng số đã tính từ dữ liệu cũ. Tuy nhiên, điều kiện nghiệp vụ và mọi thao tác liên quan vẫn phải được thiết kế đúng.

### 4.5. Read skew – đọc một trạng thái kết hợp không nhất quán

Một giao dịch đọc hai hàng liên quan ở hai thời điểm khác nhau, trong khi giao dịch khác cập nhật cả hai hàng trong một giao dịch. T1 có thể thấy một phần trước cập nhật và một phần sau cập nhật.

Ví dụ hai tài khoản có tổng số dư 1000:

~~~text
Ban đầu: A = 600, B = 400

T1 đọc A = 600
T2 chuyển 100 từ A sang B và COMMIT
    A = 500, B = 500
T1 đọc B = 500

T1 nhìn thấy tổng 1100, dù tổng thực tế trước và sau chuyển khoản đều là 1000.
~~~

Nếu hai lần đọc của T1 thuộc hai statement ở `READ COMMITTED`, mỗi statement có thể có snapshot khác. Một snapshot ổn định cho toàn transaction như PostgreSQL `REPEATABLE READ` tránh kiểu read skew này.

### 4.6. Write skew – hai giao dịch cập nhật các hàng khác nhau nhưng cùng phá vỡ quy tắc chung

Write skew là bất thường khó nhận diện hơn. Mỗi giao dịch đọc cùng một trạng thái hợp lệ, sau đó cập nhật **các hàng khác nhau**. Vì không ghi đè cùng một hàng, khóa hàng thông thường không nhất thiết ngăn được vi phạm.

Ví dụ quy tắc trực ca:

> Mỗi ca phải có ít nhất một bác sĩ đang trực.

Ban đầu bác sĩ A và B đều đang trực. T1 kiểm tra thấy B vẫn trực rồi cho A nghỉ; T2 cũng kiểm tra thấy A vẫn trực rồi cho B nghỉ:

~~~text
T1: đọc A=ON, B=ON
T2: đọc A=ON, B=ON
T1: ghi A=OFF
T2: ghi B=OFF
T1: COMMIT
T2: COMMIT

Kết quả: A=OFF, B=OFF (không còn ai trực)
~~~

Hai giao dịch ghi hai hàng khác nhau nên một số mức cô lập dựa trên snapshot vẫn có thể cho cả hai commit. `SERIALIZABLE` có thể phát hiện lịch này không thể tương đương một thứ tự tuần tự và hủy một giao dịch. Một thiết kế khác là lưu số lượng trực trong một hàng được khóa hoặc thực thi quy tắc bằng cấu trúc dữ liệu/constraint phù hợp.

### 4.7. Bảng tổng hợp bất thường

| Bất thường | Điều gì thay đổi? | Ví dụ |
|---|---|---|
| Dirty read | Đọc giá trị chưa commit. | Đọc số dư 0 rồi giao dịch ghi rollback. |
| Non-repeatable read | Cùng một hàng được đọc lại với giá trị khác. | Số dư đổi từ 1000 thành 1200. |
| Phantom read | Tập hàng thỏa điều kiện thay đổi. | Truy vấn đơn PENDING tăng từ 5 lên 6. |
| Lost update | Một cập nhật ghi đè cập nhật khác. | Tồn kho cuối 7 thay vì 5. |
| Read skew | Một giao dịch thấy các hàng ở những trạng thái thời điểm không đồng nhất. | Tổng hai tài khoản tạm thành 1100. |
| Write skew | Các giao dịch sửa các hàng khác nhau nhưng phá quy tắc chung. | Cả hai bác sĩ cùng nghỉ. |

Các bất thường này là **mẫu tình huống**, không phải mọi DBMS hoặc mọi isolation level đều cho phép tất cả.

## 5. Bốn mức cô lập trong SQL

SQL định nghĩa bốn mức phổ biến. Mỗi mức đưa ra cam kết khác nhau về các hiện tượng đọc. Các DBMS có thể triển khai bằng khóa, MVCC hoặc cơ chế khác; vì vậy cần xem **tài liệu của hệ quản trị cụ thể**, không chỉ dựa vào tên mức.

### 5.1. READ UNCOMMITTED

Mức cô lập thấp nhất theo chuẩn SQL. Về mặt chuẩn, có thể cho phép đọc dữ liệu chưa commit và các hiện tượng đọc khác.

Đặc điểm:

- Có thể đọc thay đổi chưa commit của giao dịch khác trong hệ quản trị hỗ trợ dirty read.
- Không phù hợp khi kết quả đọc được dùng để quyết định nghiệp vụ quan trọng mà chưa có kiểm soát khác.
- PostgreSQL chấp nhận cú pháp nhưng thực thi tương đương `READ COMMITTED`, không cho dirty read.

### 5.2. READ COMMITTED

Chỉ đọc dữ liệu đã commit. Trong PostgreSQL, **mỗi statement** có snapshot riêng tại thời điểm statement bắt đầu.

Đặc điểm trong PostgreSQL:

- Không dirty read.
- Có thể gặp non-repeatable read: đọc lại cùng hàng ở statement sau có thể thấy giá trị mới đã commit.
- Có thể gặp phantom: truy vấn điều kiện ở statement sau có thể thấy hàng mới đã commit.
- Các thao tác cập nhật cùng hàng thường phối hợp qua khóa hàng; một câu UPDATE có thể chờ giao dịch khác.

Đây là mức mặc định của PostgreSQL. Nó phù hợp với nhiều ứng dụng giao dịch khi các thao tác được viết thành câu lệnh nguyên tử và có constraint bảo vệ quy tắc.

### 5.3. REPEATABLE READ

Theo chuẩn SQL, mức này ngăn dirty read và non-repeatable read, nhưng **vẫn có thể cho phép phantom read**. PostgreSQL triển khai `REPEATABLE READ` bằng snapshot isolation mạnh hơn yêu cầu tối thiểu đó và ngăn phantom read trong cùng transaction.

Trong PostgreSQL:

- Snapshot được giữ ổn định trong transaction (sau statement đầu tiên phù hợp).
- Không dirty read, không non-repeatable read và không phantom read theo mô hình snapshot của PostgreSQL.
- **Vẫn có thể có serialization anomaly**, đặc biệt write skew; do đó không đồng nghĩa với `SERIALIZABLE`.
- Nếu một transaction cố cập nhật hàng đã bị transaction khác sửa sau snapshot của nó, PostgreSQL có thể báo lỗi serialization và yêu cầu chạy lại.

### 5.4. SERIALIZABLE

Mức cô lập mạnh nhất trong bốn mức. Kết quả của các giao dịch đã commit phải tương đương một thứ tự thực thi tuần tự hợp lệ.

Trong PostgreSQL, `SERIALIZABLE` dùng **Serializable Snapshot Isolation (SSI)** để theo dõi các phụ thuộc đọc/ghi có thể tạo chu trình serialization. DBMS có thể hủy một transaction để ngăn kết quả không tuần tự hóa được.

Đặc điểm:

- Tránh các anomaly mà `REPEATABLE READ` của PostgreSQL vẫn có thể cho phép, bao gồm write skew.
- Có thể gặp lỗi serialization dù không có deadlock khóa truyền thống.
- Ứng dụng phải sẵn sàng **retry toàn bộ transaction** khi nhận lỗi serialization.
- Có chi phí theo dõi xung đột và có thể giảm tỷ lệ transaction commit khi tranh chấp cao.

### 5.5. So sánh theo chuẩn và PostgreSQL

| Mức cô lập | Dirty read theo chuẩn SQL | Non-repeatable read theo chuẩn | Phantom read theo chuẩn | Ghi chú PostgreSQL |
|---|---|---|---|---|
| `READ UNCOMMITTED` | Có thể | Có thể | Có thể | Thực thi như `READ COMMITTED`; không dirty read. |
| `READ COMMITTED` | Không | Có thể | Có thể | Snapshot riêng cho mỗi statement. |
| `REPEATABLE READ` | Không | Không | Có thể | PostgreSQL dùng snapshot ổn định và ngăn phantom read; vẫn có thể có serialization anomaly/write skew. |
| `SERIALIZABLE` | Không | Không | Không | Bảo đảm tương đương tuần tự; transaction có thể bị abort để retry. |

**Lưu ý:** bảng mô tả hiện tượng theo chuẩn SQL; nó không phải ma trận đầy đủ cho mọi loại lỗi đồng thời. Ví dụ lost update, read skew và write skew còn phụ thuộc cách ứng dụng đọc/ghi, mô hình dữ liệu và cơ chế DBMS. Tên mức cô lập giống nhau ở hai DBMS không bảo đảm triển khai giống nhau.

## 6. MVCC: nhiều phiên bản dữ liệu

### 6.1. Ý tưởng của Multi-Version Concurrency Control

**MVCC** là cơ chế quản lý nhiều phiên bản của dữ liệu. Thay vì buộc mọi thao tác đọc phải chờ mọi thao tác ghi, DBMS có thể cho truy vấn đọc một phiên bản phù hợp với snapshot của transaction.

Ví dụ đơn giản:

~~~text
Giá trị ban đầu: balance = 1000

T1 bắt đầu và đọc snapshot cũ: balance = 1000
T2 cập nhật balance = 1200 và COMMIT
T1 đọc lại:
  - Với snapshot ổn định: vẫn thấy phiên bản 1000
  - Với snapshot mới ở statement sau: có thể thấy 1200
~~~

MVCC giúp nhiều reader tiếp tục đọc trong khi writer đang thay đổi dữ liệu. Nhưng **MVCC không tự làm mọi giao dịch tuần tự hóa được**; snapshot isolation vẫn có thể gặp write skew.

### 6.2. Snapshot là gì?

Snapshot xác định phiên bản dữ liệu nào được một statement hoặc transaction phép nhìn thấy. Trong PostgreSQL:

- `READ COMMITTED`: mỗi statement lấy snapshot mới, phản ánh các transaction đã commit trước thời điểm snapshot của statement đó.
- `REPEATABLE READ` và `SERIALIZABLE`: transaction dùng snapshot ổn định được thiết lập khi bắt đầu thao tác dữ liệu đầu tiên phù hợp.

Do đó, hai câu SELECT trong cùng transaction `READ COMMITTED` có thể thấy hai trạng thái đã commit khác nhau. Hai câu SELECT trong transaction `REPEATABLE READ` thường đọc từ cùng snapshot, kể cả khi transaction khác commit thay đổi giữa hai lần đọc.

### 6.3. MVCC không có nghĩa không cần khóa

Trong PostgreSQL, UPDATE/DELETE vẫn cần phối hợp khóa với những thao tác ghi khác. `SELECT ... FOR UPDATE` cũng lấy khóa hàng. MVCC chủ yếu giúp **đọc snapshot** mà không cần chờ mọi thay đổi chưa commit.

Một số hệ quả vận hành:

- Transaction mở quá lâu có thể giữ snapshot cũ, làm phiên bản cũ chưa được dọn dẹp.
- Các bản ghi đã cập nhật/xóa cần được vacuum xử lý theo cơ chế của PostgreSQL.
- Transaction dài có thể làm tăng áp lực lưu trữ và ảnh hưởng vacuum.
- MVCC không thay thế chỉ mục, constraint, thiết kế transaction hoặc giám sát khóa.

Không nên giữ transaction mở trong lúc chờ người dùng điền biểu mẫu hoặc gọi dịch vụ bên ngoài nếu không thật sự cần; điều đó kéo dài thời gian giữ snapshot/khóa và làm tăng tranh chấp.

## 7. Thực hành PostgreSQL: chọn mức cô lập cho transaction

### 7.1. Cấu trúc câu lệnh

~~~sql
BEGIN;

SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

-- Các câu SELECT / INSERT / UPDATE / DELETE

COMMIT;
~~~

Trong PostgreSQL, `SET TRANSACTION` phải được gọi **trước câu lệnh đầu tiên thực hiện truy vấn hoặc sửa dữ liệu** trong transaction. Có thể chọn:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;
-- ...
COMMIT;
~~~

Hoặc đặt mức mặc định cho session:

~~~sql
SET SESSION CHARACTERISTICS AS TRANSACTION
ISOLATION LEVEL SERIALIZABLE;
~~~

Thiết lập session ảnh hưởng các transaction tiếp theo trong session; cần cẩn trọng khi dùng connection pool vì kết nối có thể được tái sử dụng. Không nên thay đổi mặc định toàn hệ thống chỉ để sửa một tình huống chưa được phân tích.

### 7.2. Kiểm tra mức cô lập hiện tại

Trong PostgreSQL:

~~~sql
SHOW transaction_isolation;
~~~

Kết quả thường là `read committed` nếu đang dùng mặc định. Để xem cấu hình session, có thể dùng `SHOW default_transaction_isolation;`.

### 7.3. Commit và rollback

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;

-- Kiểm tra kết quả trong transaction nếu cần.
SELECT balance
FROM accounts
WHERE account_id = 101;

ROLLBACK;
~~~

Sau `ROLLBACK`, thay đổi bị hủy. Trong ví dụ thực hành, dùng rollback để thử câu lệnh mà không giữ lại dữ liệu cập nhật. Trong ứng dụng, phải xử lý lỗi và kết thúc transaction đúng cách; một transaction PostgreSQL đã gặp lỗi thường cần rollback trước khi tiếp tục.

## 8. Cập nhật an toàn: ưu tiên thao tác nguyên tử và constraint

### 8.1. Tránh read–calculate–write bằng giá trị cũ

Một mẫu nguy hiểm:

~~~text
1. SELECT stock FROM inventory WHERE product_id = 201;
2. Ứng dụng tính stock - quantity.
3. UPDATE inventory SET stock = <giá trị ứng dụng vừa tính>.
~~~

Nếu hai request đọc cùng một giá trị rồi ghi hai kết quả tính từ dữ liệu cũ, có thể xảy ra lost update.

### 8.2. Dùng UPDATE có điều kiện

Tạo bảng minh họa:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

INSERT INTO inventory(product_id, stock)
VALUES (201, 1);
~~~

Một thao tác bán một sản phẩm:

~~~sql
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 201
  AND stock >= 1
RETURNING product_id, stock;
~~~

Nếu có tồn kho, UPDATE giảm đúng một đơn vị. Nếu hai giao dịch cùng tranh sản phẩm cuối:

- Một giao dịch cập nhật hàng trước.
- Giao dịch còn lại có thể phải đợi.
- Ở PostgreSQL `READ COMMITTED`, sau khi chờ, điều kiện `stock >= 1` được đánh giá trên phiên bản hàng đã cập nhật; nếu stock đã về 0, dòng không còn khớp và UPDATE trả **không có dòng**.

Ứng dụng phải kiểm tra số dòng trả về:

- Một dòng: giữ chỗ/bán thành công theo quy tắc minh họa.
- Không dòng: sản phẩm không tồn tại hoặc không đủ tồn kho; cần phân biệt hai trường hợp nếu nghiệp vụ yêu cầu.

`CHECK(stock >= 0)` là lớp bảo vệ bổ sung. Nó không thay thế điều kiện giảm tồn có điều kiện và không tự kiểm tra toàn bộ quy trình đơn hàng.

### 8.3. Chuyển tiền: cập nhật có điều kiện trong cùng transaction

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500
WHERE account_id = 101
  AND balance >= 500;

-- Ứng dụng phải kiểm tra đúng một dòng đã được cập nhật.
-- Nếu không đủ tiền, ROLLBACK và báo lỗi nghiệp vụ.

UPDATE accounts
SET balance = balance + 500
WHERE account_id = 202;

COMMIT;
~~~

Đoạn SQL minh họa cần được ứng dụng điều khiển: **chỉ chạy câu cộng tiền nếu câu trừ tiền cập nhật đúng một dòng**. Nếu tài khoản đích không tồn tại, phải rollback để không giữ thao tác trừ tiền. Trong hệ thống thật, còn cần kiểm tra tài khoản nguồn/đích, loại tiền, trạng thái, quyền giao dịch, mã giao dịch duy nhất và khả năng retry.

### 8.4. Dùng UNIQUE cho quy tắc không trùng

Giả sử mỗi yêu cầu thanh toán có một mã idempotency duy nhất:

~~~sql
CREATE TABLE payment_requests (
    request_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    idempotency_key TEXT NOT NULL UNIQUE,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
);
~~~

Ràng buộc `UNIQUE(idempotency_key)` được DBMS kiểm tra cả khi nhiều kết nối đồng thời ghi. Kiểm tra bằng ứng dụng kiểu “SELECT trước, nếu chưa có thì INSERT” **không đủ**, vì hai giao dịch có thể cùng không tìm thấy rồi cùng chèn. Phải dựa vào constraint và xử lý xung đột.

## 9. Khóa tường minh và khóa lạc quan

### 9.1. SELECT ... FOR UPDATE

Khi cần đọc một hàng rồi đưa ra quyết định dựa trên giá trị hiện tại trước khi cập nhật, có thể khóa hàng:

~~~sql
BEGIN;

SELECT stock
FROM inventory
WHERE product_id = 201
FOR UPDATE;

-- Ứng dụng kiểm tra tồn kho trong khi khóa còn hiệu lực.
UPDATE inventory
SET stock = stock - 1
WHERE product_id = 201;

COMMIT;
~~~

`FOR UPDATE` yêu cầu khóa hàng phù hợp, làm các giao dịch ghi/khóa xung đột phải chờ cho đến khi transaction kết thúc. Khóa thường được giữ đến `COMMIT` hoặc `ROLLBACK`.

**Lưu ý:** truy vấn SELECT thông thường theo MVCC vẫn có thể đọc snapshot mà không phải chờ khóa hàng `FOR UPDATE`. Khóa này chủ yếu phối hợp với các thao tác ghi và khóa xung đột, không phải khóa toàn bộ bảng khỏi mọi người đọc.

Nếu không tìm thấy hàng, không có hàng nào được khóa; ứng dụng phải xử lý trường hợp đó.

### 9.2. NOWAIT và SKIP LOCKED

PostgreSQL hỗ trợ các tùy chọn:

~~~sql
-- Báo lỗi ngay nếu hàng đang bị khóa xung đột.
SELECT *
FROM inventory
WHERE product_id = 201
FOR UPDATE NOWAIT;

-- Bỏ qua các hàng hiện bị khóa, không chờ.
SELECT *
FROM jobs
WHERE status = 'READY'
ORDER BY job_id
LIMIT 10
FOR UPDATE SKIP LOCKED;
~~~

`NOWAIT` phù hợp khi ứng dụng muốn phản hồi ngay thay vì chờ. `SKIP LOCKED` hữu ích cho nhiều worker cùng lấy việc từ hàng đợi: worker này khóa các job mình nhận, worker khác bỏ qua các hàng đang bị khóa và lấy job khác.

`SKIP LOCKED` **không phải** cách đọc nhất quán tổng quát: kết quả có thể bỏ qua hàng đang được xử lý. Nó phù hợp cho hàng đợi/claim work khi nghiệp vụ chấp nhận semantics đó, không phù hợp để lập báo cáo cần thấy toàn bộ hàng.

### 9.3. Khóa lạc quan bằng cột version

Nếu xung đột hiếm và không muốn giữ khóa trong lúc người dùng chỉnh sửa, có thể dùng **optimistic concurrency control**. Mỗi hàng có cột phiên bản:

~~~sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
~~~

Ứng dụng đọc `body` cùng `version`. Khi lưu, gửi lại phiên bản đã đọc:

~~~sql
UPDATE documents
SET body = 'Nội dung mới',
    version = version + 1
WHERE document_id = 10
  AND version = 7
RETURNING version;
~~~

Nếu một giao dịch khác đã cập nhật phiên bản lên 8, câu UPDATE không tìm thấy hàng thỏa `version = 7`. Ứng dụng nhận biết xung đột và yêu cầu đọc lại/giải quyết thay đổi.

Đây là cách phát hiện cập nhật dựa trên phiên bản, không phải một isolation level riêng. Cần bảo đảm **mọi đường ghi** đều tăng version; nếu có đường cập nhật không tăng, cơ chế sẽ mất tác dụng.

## 10. Deadlock và cách xử lý

### 10.1. Deadlock là gì?

Deadlock (khóa chết) xảy ra khi các transaction chờ nhau theo một chu trình, không transaction nào có thể tiếp tục nếu không có can thiệp.

Ví dụ:

~~~text
T1 khóa hàng A
T2 khóa hàng B
T1 cần khóa hàng B -> chờ T2
T2 cần khóa hàng A -> chờ T1

T1 chờ T2 và T2 chờ T1: deadlock.
~~~

PostgreSQL phát hiện deadlock và **hủy một transaction làm nạn nhân** để phá vòng chờ. Ứng dụng phải xử lý lỗi và quyết định retry toàn bộ transaction nếu thao tác còn hợp lệ.

### 10.2. Ví dụ hai phiên

Giả sử có hai hàng tài khoản `101` và `202`. Mở hai session SQL.

**Session 1**

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE account_id = 101;
-- Chưa commit; đang giữ khóa hàng 101.
~~~

**Session 2**

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 10 WHERE account_id = 202;
-- Chưa commit; đang giữ khóa hàng 202.
~~~

Tiếp tục:

**Session 1**

~~~sql
UPDATE accounts SET balance = balance + 10 WHERE account_id = 202;
-- Có thể chờ Session 2.
~~~

**Session 2**

~~~sql
UPDATE accounts SET balance = balance + 10 WHERE account_id = 101;
-- Tạo chu trình chờ; PostgreSQL sẽ phát hiện deadlock.
~~~

Một session sẽ nhận lỗi deadlock. Session còn lại có thể tiếp tục khi khóa được giải phóng. Sau lỗi, session bị hủy transaction phải rollback trước khi chạy lệnh mới.

### 10.3. Giảm nguy cơ deadlock

1. **Khóa theo thứ tự nhất quán**: nếu nhiều giao dịch cần hàng 101 và 202, đều khóa 101 trước rồi 202.
2. **Giữ transaction ngắn**: không đợi người dùng, gọi API ngoài hoặc thực hiện tác vụ lâu trong khi đang giữ khóa.
3. **Cập nhật phạm vi tối thiểu**: tránh khóa nhiều hàng hơn cần thiết.
4. **Tạo chỉ mục phù hợp** để câu UPDATE/DELETE tìm hàng nhanh hơn, giảm thời gian giữ khóa do quét quá rộng.
5. **Retry có giới hạn** đối với lỗi deadlock sau khi rollback toàn bộ transaction.
6. **Quan sát log và thống kê** để xác định hai đường thao tác nào đang khóa theo thứ tự ngược nhau.

Khóa theo cùng thứ tự làm giảm nguy cơ nhưng không bảo đảm mọi deadlock biến mất, vì trigger, khóa ngoại và các bảng khác cũng có thể tham gia chuỗi khóa.

## 11. SERIALIZABLE và retry transaction

### 11.1. Vì sao Serializable có thể hủy một transaction?

`SERIALIZABLE` không hứa rằng mọi transaction đều được commit. Nó hứa rằng **các transaction đã commit** tạo ra kết quả tương đương một thứ tự tuần tự hợp lệ. Nếu DBMS phát hiện xung đột khiến không thể đảm bảo điều đó, một transaction có thể bị hủy.

Với ví dụ hai bác sĩ trực, cả T1 và T2 đọc cùng snapshot hai bác sĩ đều đang trực rồi cập nhật hai hàng khác nhau. PostgreSQL `SERIALIZABLE` có thể phát hiện phụ thuộc đọc/ghi nguy hiểm và báo lỗi serialization cho một giao dịch. Ứng dụng phải chạy lại giao dịch bị hủy; khi chạy lại, nó sẽ thấy trạng thái mới và không thể đưa cả hai bác sĩ về OFF theo cùng quyết định cũ.

### 11.2. Mẫu retry ở tầng ứng dụng

Mẫu logic:

~~~text
Lặp lại tối đa N lần:
    BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE
    Thực hiện toàn bộ thao tác nghiệp vụ
    COMMIT
    Nếu thành công: kết thúc
    Nếu lỗi serialization:
        ROLLBACK
        chờ ngắn với backoff/jitter
        chạy lại từ đầu
    Nếu lỗi khác:
        xử lý theo loại lỗi; không retry mù
~~~

Trong PostgreSQL, lỗi serialization thường có SQLSTATE `40001`; deadlock detected thường có SQLSTATE `40P01`. Ứng dụng nên phân loại lỗi theo mã SQLSTATE, không dựa vào việc dò chuỗi thông báo lỗi.

### 11.3. Không retry một phần transaction

Nếu transaction bị hủy do serialization failure, các quyết định đọc trước đó không còn là cơ sở an toàn. Phải **đọc lại và chạy lại toàn bộ đơn vị nghiệp vụ**, không chỉ lặp câu UPDATE cuối.

Các thao tác ngoài DBMS như gửi email, gọi cổng thanh toán hoặc phát thông báo không nên được thực hiện lặp lại một cách vô điều kiện trong mỗi lần retry. Có thể dùng **transactional outbox**, khóa idempotency hoặc tách side effect ra sau khi commit thành công.

### 11.4. Retry phải có giới hạn

Một thiết kế retry thực tế cần:

- Giới hạn số lần thử và thời gian tổng.
- Backoff có jitter để các giao dịch không tiếp tục va chạm đồng thời.
- Chỉ retry lỗi được xác định là tạm thời và có thể chạy lại an toàn.
- Bảo đảm thao tác có tính idempotent hoặc có khóa chống xử lý trùng.
- Ghi log số lần retry, loại lỗi và thời gian chờ để phát hiện tranh chấp kéo dài.

Không retry mọi lỗi: lỗi dữ liệu không hợp lệ, vi phạm quyền, mã nghiệp vụ sai hoặc thiếu tài khoản thường cần phản hồi nghiệp vụ thay vì lặp lại.

## 12. Thực hành hai session: quan sát READ COMMITTED và REPEATABLE READ

Các bài thử sau dùng PostgreSQL. Cần hai kết nối độc lập tới cùng một database và cùng dữ liệu. Chạy từng kịch bản trên schema thử nghiệm, không dùng dữ liệu sản xuất.

### 12.1. Chuẩn bị dữ liệu

~~~sql
CREATE TABLE isolation_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO isolation_demo(id, value)
VALUES (1, 100);
~~~

### 12.2. Kịch bản A – READ COMMITTED có thể đọc lại thấy giá trị mới

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT value
FROM isolation_demo
WHERE id = 1;
-- Kết quả: 100
~~~

**Session 2**

~~~sql
BEGIN;

UPDATE isolation_demo
SET value = 200
WHERE id = 1;

COMMIT;
~~~

**Session 1 tiếp tục**

~~~sql
SELECT value
FROM isolation_demo
WHERE id = 1;
-- Kết quả: 200 trong PostgreSQL READ COMMITTED.

COMMIT;
~~~

Hai câu SELECT của Session 1 dùng hai snapshot khác nhau, nên đọc cùng một hàng có thể thấy hai giá trị.

### 12.3. Kịch bản B – REPEATABLE READ giữ snapshot

Đưa dữ liệu về 100 trước khi bắt đầu:

~~~sql
UPDATE isolation_demo
SET value = 100
WHERE id = 1;
~~~

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT value
FROM isolation_demo
WHERE id = 1;
-- Kết quả: 100
~~~

**Session 2**

~~~sql
BEGIN;
UPDATE isolation_demo SET value = 200 WHERE id = 1;
COMMIT;
~~~

**Session 1 tiếp tục**

~~~sql
SELECT value
FROM isolation_demo
WHERE id = 1;
-- Vẫn thấy 100 trong snapshot của transaction.

COMMIT;
~~~

Sau khi Session 1 kết thúc, một transaction mới sẽ thấy 200.

### 12.4. Kịch bản C – cập nhật hàng đã thay đổi trong REPEATABLE READ

Đưa dữ liệu về 100, sau đó:

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT value FROM isolation_demo WHERE id = 1;
-- 100
~~~

**Session 2**

~~~sql
BEGIN;
UPDATE isolation_demo SET value = 200 WHERE id = 1;
COMMIT;
~~~

**Session 1**

~~~sql
UPDATE isolation_demo
SET value = 150
WHERE id = 1;
~~~

Trong PostgreSQL, Session 1 có thể nhận lỗi serialization vì hàng đã bị transaction khác cập nhật sau khi snapshot của Session 1 được thiết lập. Khi đó cần rollback transaction.

### 12.5. Kịch bản D – SERIALIZABLE và write skew

Đây là kịch bản khái niệm có thể chạy trên PostgreSQL để quan sát lỗi serialization. Chuẩn bị:

~~~sql
CREATE TABLE on_call (
    doctor_id INTEGER PRIMARY KEY,
    is_on_call BOOLEAN NOT NULL
);

INSERT INTO on_call(doctor_id, is_on_call)
VALUES (1, TRUE), (2, TRUE);
~~~

**Session 1**

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM on_call WHERE is_on_call;
-- 2
~~~

**Session 2**

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM on_call WHERE is_on_call;
-- 2
~~~

**Session 1**

~~~sql
UPDATE on_call
SET is_on_call = FALSE
WHERE doctor_id = 1;
COMMIT;
~~~

**Session 2**

~~~sql
UPDATE on_call
SET is_on_call = FALSE
WHERE doctor_id = 2;
COMMIT;
~~~

Trong PostgreSQL `SERIALIZABLE`, một transaction có thể bị từ chối với serialization failure để tránh cả hai cùng commit và phá quy tắc. Kịch bản này minh họa ý tưởng SSI; thời điểm phát hiện và transaction nào bị hủy phụ thuộc lịch thực thi.

Nếu chạy lại cùng kịch bản với `REPEATABLE READ`, PostgreSQL có thể cho cả hai transaction commit vì mỗi transaction sửa một hàng khác nhau và đều đọc snapshot có hai bác sĩ trực. Đây là ví dụ write skew.

## 13. Chọn isolation level theo nghiệp vụ

Không có một mức cô lập duy nhất tối ưu cho mọi thao tác. Hãy xem quy tắc nào phải giữ và có thể thực thi bằng constraint hoặc cập nhật nguyên tử hay không.

| Tình huống | Cách tiếp cận có thể phù hợp | Lưu ý |
|---|---|---|
| Đọc danh sách và cập nhật một hàng độc lập | `READ COMMITTED` + UPDATE nguyên tử | Phù hợp với nhiều luồng CRUD thông thường. |
| Đọc nhiều lần cùng một snapshot để lập báo cáo trong transaction | `REPEATABLE READ` | Cần hiểu snapshot ổn định và thời gian transaction. |
| Kiểm tra quy tắc liên quan nhiều hàng và có nguy cơ write skew | `SERIALIZABLE` hoặc thiết kế khóa/constraint chuyên biệt | Cần retry serialization failure. |
| Không cho phép hai request tạo cùng mã | `UNIQUE` + xử lý `ON CONFLICT` | Constraint là lớp bảo vệ cuối cùng. |
| Giảm tồn kho nhưng không được âm | `UPDATE ... WHERE stock >= quantity` + `CHECK` | Kiểm tra số dòng cập nhật. |
| Worker lấy job từ hàng đợi | `FOR UPDATE SKIP LOCKED` | Phù hợp khi bỏ qua hàng đang được worker khác giữ là chấp nhận được. |
| Người dùng chỉnh sửa tài liệu lâu | Cột `version` và optimistic concurrency | Không giữ khóa trong suốt thời gian người dùng suy nghĩ. |
| Chuyển nhiều tài khoản hoặc nhiều hàng | Transaction + thứ tự khóa nhất quán | Kiểm tra số dòng và xử lý rollback/deadlock. |

### 13.1. Đặt constraint trước khi tăng isolation

Nếu quy tắc chỉ là “mã đơn không trùng”, dùng `UNIQUE(order_number)` thường rõ ràng và hiệu quả hơn việc nâng toàn bộ ứng dụng lên `SERIALIZABLE` rồi kiểm tra trước khi insert.

Nếu quy tắc là “tồn kho không âm”, `CHECK(stock >= 0)` kết hợp UPDATE có điều kiện có thể là giải pháp trực tiếp.

Nếu quy tắc phụ thuộc nhiều hàng hoặc một tập kết quả, constraint đơn giản có thể không đủ; khi đó cần xem xét cấu trúc dữ liệu, khóa, transaction và `SERIALIZABLE`.

### 13.2. Phân biệt consistency của nghiệp vụ với isolation

Isolation kiểm soát **cách các transaction quan sát và tương tác**. Nó không tự hiểu một khách chỉ được đặt tối đa ba đơn, một ca phải có ít nhất một người trực hay một tài khoản không được âm.

Những quy tắc đó phải được diễn đạt bằng:

- Constraint ở DBMS khi có thể.
- Câu lệnh cập nhật nguyên tử và điều kiện rõ ràng.
- Transaction đủ phạm vi.
- Khóa hoặc isolation phù hợp nếu quy tắc vượt qua nhiều hàng.
- Retry và đối soát nếu hệ thống có thao tác bất đồng bộ.

## 14. Những lỗi thiết kế và vận hành thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Nghĩ `BEGIN/COMMIT` tự ngăn mọi xung đột | Giao dịch có thể vẫn lost update hoặc write skew. | Xác định bất biến và chọn constraint/atomic update/isolation. |
| Dùng `READ UNCOMMITTED` và nghĩ PostgreSQL sẽ dirty read | PostgreSQL thực thi như `READ COMMITTED`. | Đọc tài liệu đúng DBMS và phiên bản. |
| Dùng `REPEATABLE READ` rồi cho rằng không có serialization anomaly | PostgreSQL vẫn có thể gặp write skew. | Dùng `SERIALIZABLE` hoặc thiết kế bảo vệ quy tắc cụ thể. |
| Đọc số liệu vào ứng dụng rồi ghi giá trị tính từ snapshot cũ | Có thể lost update. | Cập nhật nguyên tử, khóa hàng hoặc version check. |
| Kiểm tra `SELECT` rồi `INSERT` mà không có UNIQUE | Hai giao dịch có thể cùng vượt qua bước kiểm tra. | Dùng constraint `UNIQUE` và xử lý conflict. |
| Khóa hàng nhưng giữ transaction quá lâu | Tăng chờ, deadlock và giảm thông lượng. | Transaction ngắn, thứ tự khóa nhất quán. |
| Dùng `SKIP LOCKED` cho báo cáo cần đầy đủ | Bỏ sót hàng đang bị khóa. | Chỉ dùng cho hàng đợi/claim work phù hợp. |
| Retry chỉ câu lệnh cuối sau serialization failure | Quyết định dựa trên snapshot cũ vẫn còn. | Rollback và chạy lại toàn bộ transaction. |
| Retry không giới hạn | Tạo vòng lặp tranh chấp và tăng tải. | Giới hạn, backoff, jitter và theo dõi. |
| Gửi email/gọi thanh toán bên ngoài trong transaction rồi retry | Side effect có thể xảy ra nhiều lần. | Outbox, idempotency key và xử lý sau commit. |
| Không xét deadlock vì “đã dùng MVCC” | Các thao tác ghi/khóa vẫn có thể deadlock. | Thứ tự khóa, transaction ngắn, log và retry. |
| Không theo dõi transaction dài | Snapshot cũ, khóa và phiên bản dữ liệu tồn tại lâu. | Giới hạn thời gian, quan sát session và vacuum. |

## 15. Checklist thiết kế giao dịch đồng thời

Trước khi triển khai một luồng nghiệp vụ có nhiều người dùng cùng thao tác, hãy trả lời:

1. **Bất biến nào phải luôn đúng?** Ví dụ tồn kho không âm, mỗi mã đơn duy nhất, mỗi ca có ít nhất một người trực.
2. **Bất biến nằm ở một hàng, một bảng hay nhiều hàng/bảng?**
3. Có thể thực thi bằng **PRIMARY KEY, UNIQUE, FOREIGN KEY, CHECK** không?
4. Có thể dùng **UPDATE có điều kiện** thay cho đọc–tính–ghi ở ứng dụng không?
5. Có cần đọc một snapshot ổn định qua nhiều statement không?
6. Có nguy cơ **write skew** vì nhiều transaction đọc cùng điều kiện rồi sửa các hàng khác nhau không?
7. Nên dùng `READ COMMITTED`, `REPEATABLE READ` hay `SERIALIZABLE`? Lý do và hành vi DBMS đã được xác minh chưa?
8. Có cần `SELECT ... FOR UPDATE`, `NOWAIT`, `SKIP LOCKED` hoặc version check không?
9. Thứ tự khóa có nhất quán trên mọi đường thực thi không?
10. Ứng dụng xử lý `40001`, `40P01`, vi phạm `UNIQUE` và các lỗi khác thế nào?
11. Retry có chạy lại toàn transaction, có giới hạn và an toàn với side effect không?
12. Có kiểm thử bằng **hai session đồng thời**, không chỉ chạy tuần tự không?
13. Có theo dõi transaction dài, lock wait, deadlock, serialization failure và tỷ lệ retry không?

Một thiết kế chỉ được xem là đã kiểm chứng khi có thể giải thích **điều gì xảy ra nếu hai người dùng thực hiện cùng lúc**, và kết quả vẫn thỏa quy tắc nghiệp vụ.

## 16. Bài tập tự kiểm tra

### Câu 1. Dirty read

T1 cập nhật số dư nhưng chưa commit. T2 đọc thấy số dư mới. Sau đó T1 rollback. T2 đã gặp hiện tượng gì?

**Đáp án:** dirty read. Trong PostgreSQL, hiện tượng này không được phép kể cả khi yêu cầu `READ UNCOMMITTED`.

### Câu 2. Non-repeatable read

T1 đọc `status = 'PENDING'`. T2 đổi thành `PAID` và commit. T1 đọc lại cùng hàng và thấy `PAID` ở `READ COMMITTED`. Đây là hiện tượng gì?

**Đáp án:** non-repeatable read; cùng một hàng được đọc ở hai statement và cho giá trị khác.

### Câu 3. Phantom read

T1 đếm đơn `PENDING`. T2 thêm một đơn `PENDING` và commit. T1 chạy lại truy vấn và số dòng tăng. Đây là gì?

**Đáp án:** phantom read; tập hàng thỏa điều kiện truy vấn đã thay đổi.

### Câu 4. Lost update

Tồn kho là 10. T1 và T2 cùng đọc 10; T1 bán 2, T2 bán 3; cả hai ghi lại giá trị tính từ 10. Kết quả cuối có thể là 7 thay vì 5. Hãy nêu một cách tránh.

**Đáp án:** dùng `UPDATE inventory SET stock = stock - quantity WHERE stock >= quantity` và kiểm tra số dòng cập nhật; hoặc khóa hàng/version check phù hợp.

### Câu 5. Read skew

Hai tài khoản có tổng 1000. Một transaction chuyển 100 giữa hai tài khoản. Transaction đọc tài khoản A trước và B sau khi chuyển, thấy tổng 1100. Vì sao?

**Đáp án:** hai statement có thể dùng snapshot khác nhau ở `READ COMMITTED`; snapshot ổn định của PostgreSQL `REPEATABLE READ` tránh kiểu đọc lệch này.

### Câu 6. Write skew

Hai bác sĩ đều đang trực. T1 đọc cả hai đang trực rồi tắt A; T2 cũng đọc cả hai đang trực rồi tắt B. Vì sao hai transaction có thể cùng commit ở `REPEATABLE READ` của PostgreSQL?

**Đáp án:** chúng sửa hai hàng khác nhau, cùng dựa trên snapshot có hai người trực; snapshot isolation không tự ngăn mọi serialization anomaly. `SERIALIZABLE` có thể hủy một transaction.

### Câu 7. Isolation khác constraint như thế nào?

Hai transaction cùng kiểm tra mã đơn `SO-001` chưa tồn tại rồi cùng insert. Cần nâng isolation hay cần `UNIQUE`?

**Đáp án:** cần `UNIQUE(order_number)` để DBMS bảo vệ tính duy nhất ngay cả khi hai transaction đồng thời; isolation và xử lý lỗi vẫn cần thiết cho các thao tác còn lại.

### Câu 8. PostgreSQL READ UNCOMMITTED

Nếu chạy `SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED` trên PostgreSQL, có thể đọc thay đổi chưa commit không?

**Đáp án:** không. PostgreSQL xử lý mức này tương đương `READ COMMITTED`.

### Câu 9. Retry

Một transaction `SERIALIZABLE` nhận SQLSTATE `40001`. Ứng dụng nên retry câu lệnh cuối hay toàn transaction?

**Đáp án:** rollback và chạy lại **toàn bộ transaction**, vì các quyết định trước đó dựa trên snapshot và lịch thực thi đã bị từ chối.

### Câu 10. Deadlock

T1 khóa A rồi chờ B; T2 khóa B rồi chờ A. Tình huống này gọi là gì? Nêu hai biện pháp giảm nguy cơ.

**Đáp án:** deadlock. Có thể khóa theo cùng thứ tự trên mọi transaction và giữ transaction ngắn; ngoài ra cần retry có giới hạn khi DBMS hủy một giao dịch.

### Câu 11. SKIP LOCKED

Vì sao `FOR UPDATE SKIP LOCKED` phù hợp với worker lấy job nhưng không phù hợp cho báo cáo cần liệt kê toàn bộ job đang READY?

**Đáp án:** truy vấn bỏ qua hàng đang bị khóa nên có thể không trả đầy đủ tập READY. Với hàng đợi, bỏ qua job đang do worker khác xử lý là chủ đích; với báo cáo, đó là thiếu dữ liệu.

### Câu 12. Chọn mức cô lập

Một thao tác cần bảo đảm quy tắc “ít nhất một bác sĩ còn trực”, trong khi các transaction có thể cập nhật nhiều hàng khác nhau. Hãy đề xuất cách tiếp cận và nêu lý do.

**Gợi ý đáp án:** dùng `SERIALIZABLE` kèm retry toàn transaction, hoặc thiết kế một hàng đại diện được khóa/counter được cập nhật nguyên tử hay cơ chế constraint phù hợp. Chỉ dùng `REPEATABLE READ` và khóa từng hàng riêng có thể vẫn gặp write skew.

## 17. Ghi nhớ

1. **Isolation** kiểm soát cách các giao dịch đồng thời nhìn thấy và tác động lẫn nhau; không có nghĩa mọi transaction phải chạy lần lượt.
2. Cần phân biệt **dirty read, non-repeatable read, phantom read, lost update, read skew và write skew** vì chúng có nguyên nhân và cách xử lý khác nhau.
3. Bốn mức thường gặp là `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE`; hành vi thực tế phụ thuộc DBMS. PostgreSQL `READ UNCOMMITTED` tương đương `READ COMMITTED`, còn `REPEATABLE READ` vẫn có thể có serialization anomaly.
4. **MVCC** dùng snapshot và nhiều phiên bản để hỗ trợ đọc/ghi đồng thời; nó không thay thế khóa, constraint hoặc thiết kế transaction.
5. Dùng **UPDATE nguyên tử, điều kiện WHERE, khóa chính/duy nhất và khóa hàng** khi chúng giải quyết trực tiếp quy tắc nghiệp vụ; không nâng isolation thay cho một constraint còn thiếu.
6. `SERIALIZABLE` bảo đảm tương đương tuần tự cho các transaction đã commit, nhưng có thể hủy transaction. Ứng dụng phải rollback và retry **toàn bộ** giao dịch một cách an toàn.
7. **Deadlock** vẫn có thể xảy ra; giảm nguy cơ bằng thứ tự khóa nhất quán, transaction ngắn, quan sát và retry có giới hạn.
8. Kiểm thử đồng thời cần **nhiều session chạy xen kẽ** và dữ liệu đại diện. Một câu SQL chạy đúng một mình chưa chứng minh luồng nghiệp vụ an toàn khi nhiều người dùng cùng thao tác.
