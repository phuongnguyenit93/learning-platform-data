# Giao dịch cơ sở dữ liệu và giới hạn với thao tác ở hệ thống bên ngoài

> **Chương:** Giao dịch  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành dữ liệu.

## 1. Một thao tác nghiệp vụ thường đi qua nhiều hệ thống

Khi khách hàng đặt mua một đơn hàng, hệ thống có thể cần thực hiện nhiều việc:

1. Tạo đơn hàng trong cơ sở dữ liệu.
2. Ghi các dòng sản phẩm và số tiền.
3. Giữ chỗ tồn kho.
4. Gửi yêu cầu thanh toán tới nhà cung cấp bên ngoài.
5. Gửi email xác nhận.
6. Phát sự kiện để dịch vụ vận chuyển hoặc hệ thống báo cáo xử lý.

Nhìn từ người dùng, đây là **một hành động đặt hàng**. Nhưng về kỹ thuật, nó có thể đi qua một DBMS, một dịch vụ thanh toán, một message broker, một dịch vụ email và nhiều dịch vụ khác. Những thành phần này không tự động cùng tham gia vào một giao dịch cơ sở dữ liệu.

Giả sử ứng dụng mở transaction, tạo đơn hàng, gọi cổng thanh toán và sau đó DBMS báo lỗi khi commit. Giao dịch trong database có thể rollback, nhưng cổng thanh toán có thể đã trừ tiền. Ngược lại, nếu database commit thành công rồi ứng dụng bị dừng trước khi gửi email, đơn đã tồn tại nhưng email chưa được gửi.

**Giao dịch cơ sở dữ liệu bảo vệ một nhóm thay đổi trong phạm vi tài nguyên mà DBMS quản lý. Nó không tự biến lời gọi HTTP, thao tác ở cổng thanh toán, email hoặc message broker thành một phần nguyên tử của transaction đó.**

Bài học này tập trung vào hai câu hỏi:

- Làm thế nào để bảo đảm nhiều thay đổi dữ liệu liên quan cùng thành công hoặc cùng thất bại?
- Khi quy trình còn có thao tác ở hệ thống bên ngoài, làm thế nào để xử lý lỗi, retry, sự kiện trùng và trạng thái chưa rõ kết quả?

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích transaction và bốn thuộc tính ACID.
2. Dùng `BEGIN`, `COMMIT`, `ROLLBACK` và `SAVEPOINT` đúng mục đích.
3. Phân biệt transaction, câu lệnh SQL và một quy trình nghiệp vụ nhiều dịch vụ.
4. Nhận diện các vấn đề truy cập đồng thời như lost update, non-repeatable read, phantom và write skew.
5. Chọn cơ chế khóa, mức cô lập và kiểm soát phiên bản phù hợp.
6. Xử lý deadlock, timeout, lỗi kết nối và kết quả commit chưa rõ ràng.
7. Giải thích vì sao transaction cục bộ không rollback được một thao tác HTTP/email/thanh toán đã thành công.
8. Áp dụng transactional outbox, inbox, idempotency và saga ở mức nhập môn.
9. Thiết kế retry và đối soát để tránh tạo tác động lặp hoặc bỏ sót sự kiện.
10. Phân biệt bảo đảm trong database với cam kết ở cấp toàn bộ quy trình phân tán.

## 2. Transaction là gì?

**Transaction (giao dịch)** là một đơn vị công việc gồm một hoặc nhiều thao tác dữ liệu mà DBMS quản lý theo một ranh giới xác định. Ứng dụng bắt đầu transaction, thực hiện các câu lệnh, sau đó yêu cầu commit hoặc rollback.

Ví dụ chuyển 500.000 đồng từ tài khoản A sang tài khoản B cần hai thay đổi:

- Trừ 500.000 đồng khỏi A.
- Cộng 500.000 đồng vào B.

Nếu chỉ trừ A nhưng không cộng B, tổng số dư bị sai. Hai thao tác cần được thực hiện trong **cùng một transaction** để DBMS không để lại trạng thái nửa chừng khi transaction thất bại.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 10;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 20;

COMMIT;
```

Đây mới là minh họa cấu trúc. Trong hệ thống thật, cần kiểm tra số dư, số hàng được cập nhật, tài khoản tồn tại, số tiền hợp lệ, quyền giao dịch và bảo vệ truy cập đồng thời. Chỉ viết hai lệnh `UPDATE` cạnh nhau mà không kiểm tra điều kiện không đủ để triển khai chuyển tiền an toàn.

### 2.1. Ranh giới transaction

Ranh giới transaction quyết định những thao tác nào phải cùng thành công hoặc cùng thất bại.

Ví dụ, khi tạo đơn:

- Ghi đơn hàng.
- Ghi các dòng hàng.
- Giảm tồn kho trong cùng database.

Nếu chính sách yêu cầu ba thay đổi này nguyên tử và chúng cùng nằm trong một DBMS, có thể đặt chúng trong một transaction.

Nhưng nếu gửi email xác nhận qua nhà cung cấp bên ngoài, thao tác gửi email không nằm trong transaction DBMS chỉ vì nó được gọi giữa `BEGIN` và `COMMIT` trong mã ứng dụng.

**Ranh giới kỹ thuật cần bám theo ranh giới mà hệ thống thực sự có thể bảo đảm.** Không nên đặt tên một đoạn mã là “transaction đặt hàng” rồi suy ra mọi dịch vụ bên ngoài đều rollback được.

## 3. Bốn thuộc tính ACID

ACID là nhóm thuộc tính thường dùng để mô tả đặc tính của transaction trong hệ cơ sở dữ liệu.

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| **Atomicity — Tính nguyên tử** | Các thay đổi thuộc transaction được commit cùng nhau hoặc rollback cùng nhau | Không để tài khoản bị trừ tiền mà tài khoản nhận không được cộng |
| **Consistency — Tính nhất quán** | Transaction hợp lệ đưa database từ một trạng thái thỏa ràng buộc sang một trạng thái cũng thỏa ràng buộc | Số dư không âm nếu có constraint tương ứng |
| **Isolation — Tính cô lập** | Các transaction đồng thời không quan sát/ảnh hưởng lẫn nhau theo cách vượt quá mức cô lập đã cam kết | Hai giao dịch không cùng tiêu một khoản tiền mà cả hai đều tưởng còn đủ |
| **Durability — Tính bền vững** | Sau khi commit được xác nhận theo bảo đảm của DBMS, thay đổi được lưu bền vững theo cấu hình hệ thống | Đơn đã commit vẫn tồn tại sau sự cố và khởi động lại theo bảo đảm lưu trữ |

### 3.1. Atomicity không có nghĩa toàn bộ nghiệp vụ bên ngoài là nguyên tử

Giả sử transaction ghi đơn hàng rồi gọi:

```text
BEGIN
  INSERT order
  HTTP POST payment-provider
  INSERT payment-result
COMMIT
```

DBMS có thể rollback hai thao tác INSERT, nhưng không có lệnh SQL nào khiến cổng thanh toán tự hoàn lại tiền. Nếu nhà cung cấp đã xử lý yêu cầu, tác động đó nằm ngoài khả năng rollback của transaction database.

Đây là điểm khác biệt quan trọng giữa:

- **Atomicity trong một transaction DBMS**.
- **Tính nhất quán của một quy trình nghiệp vụ xuyên nhiều hệ thống**.

Muốn phối hợp nhiều hệ thống, cần thiết kế quy trình phân tán như outbox, idempotency, saga hoặc một giao thức phối hợp giao dịch được hỗ trợ rõ ràng.

### 3.2. Consistency dựa vào những quy tắc đã được mô hình hóa

DBMS không tự hiểu mọi chính sách kinh doanh. Nó có thể bảo vệ những quy tắc được thể hiện bằng:

- `PRIMARY KEY`, `UNIQUE`.
- `FOREIGN KEY`.
- `NOT NULL`, `CHECK`.
- Trigger, procedure hoặc logic transaction.
- Quyền truy cập và chính sách bảo mật.

Nếu chính sách “một học viên chỉ được đăng ký tối đa một lớp đang mở trong cùng kỳ” chưa được biểu diễn hoặc thực thi, không thể chỉ nói transaction có ACID rồi mặc định quy tắc đó được bảo đảm.

### 3.3. Durability phụ thuộc cấu hình và nền tảng vận hành

Commit được xác nhận là cam kết quan trọng của DBMS, nhưng phạm vi bảo vệ cụ thể phụ thuộc cấu hình ghi log, replication, storage và chế độ xác nhận đồng bộ. Ví dụ một hệ thống có replication bất đồng bộ có thể có rủi ro khác khi mất toàn bộ primary trước khi replica nhận đủ WAL.

Khi thiết kế yêu cầu phục hồi, cần hiểu:
- DBMS đã xác nhận commit theo chế độ nào.
- WAL/redo log được ghi và đồng bộ ra storage ra sao.
- Replication là synchronous hay asynchronous.
- Backup, point-in-time recovery và kiểm tra restore được vận hành thế nào.

## 4. Các lệnh transaction cơ bản trong SQL

Cú pháp dưới đây dùng PostgreSQL và cũng tương tự ở nhiều DBMS quan hệ.

### 4.1. BEGIN, COMMIT và ROLLBACK

```sql
BEGIN;

INSERT INTO audit_notes(note_text)
VALUES ('Tạo đơn hàng thử nghiệm');

UPDATE sales_orders
SET status = 'PAID'
WHERE order_id = 101;

COMMIT;
```

- `BEGIN` bắt đầu transaction tường minh.
- Các thao tác sau đó thuộc transaction hiện tại trên connection đó.
- `COMMIT` xác nhận các thay đổi.
- `ROLLBACK` hủy các thay đổi chưa commit trong transaction.

Nếu phát hiện lỗi trước commit:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10;

ROLLBACK;
```

Thay đổi số dư trong transaction này bị hủy theo ngữ nghĩa transaction DBMS.

**Chú ý:** sequence trong PostgreSQL là trường hợp đặc biệt: giá trị đã cấp bằng `nextval` không được trả lại khi rollback. Vì vậy rollback dữ liệu bảng không có nghĩa mọi trạng thái của mọi đối tượng DB đều quay về trước transaction.

### 4.2. Transaction tự động (autocommit)

Nhiều driver và công cụ SQL mặc định chạy mỗi câu lệnh độc lập trong một transaction tự động nếu ứng dụng chưa mở transaction tường minh.

Ví dụ một câu:

```sql
UPDATE products
SET stock_quantity = stock_quantity - 1
WHERE product_id = 501;
```

có thể tự commit khi hoàn tất, tùy chế độ driver/session. Nếu ứng dụng cần nhiều câu lệnh cùng nguyên tử, phải cấu hình transaction rõ ràng.

Không nên giả định một chuỗi câu lệnh từ nhiều lần gọi API luôn nằm trong cùng transaction. Transaction gắn với connection/session và phải được quản lý đúng qua connection pool.

### 4.3. SAVEPOINT và ROLLBACK TO SAVEPOINT

Savepoint đánh dấu một vị trí trong transaction để có thể quay lại một phần thay đổi mà không hủy toàn bộ transaction.

```sql
BEGIN;

INSERT INTO orders(customer_id)
VALUES (42);

SAVEPOINT before_optional_note;

INSERT INTO order_notes(order_id, note_text)
VALUES (currval('orders_order_id_seq'), 'Ghi chú tùy chọn');

-- Nếu phần ghi chú thất bại và muốn bỏ riêng phần này:
ROLLBACK TO SAVEPOINT before_optional_note;

-- Tiếp tục các thao tác hợp lệ khác.
COMMIT;
```

Trong ví dụ, phần tạo đơn vẫn có thể được commit dù phần ghi chú bị rollback tới savepoint, nếu chính sách nghiệp vụ cho phép.

Savepoint không phải transaction độc lập. Nó vẫn nằm trong transaction cha; nếu transaction cha rollback, mọi thay đổi còn lại trong transaction đó cũng bị hủy.

### 4.4. RELEASE SAVEPOINT

```sql
RELEASE SAVEPOINT before_optional_note;
```

`RELEASE SAVEPOINT` bỏ mốc savepoint, không commit transaction. Một số DBMS có khác biệt cú pháp hoặc hành vi chi tiết; kiểm tra tài liệu sản phẩm đích.

### 4.5. Xử lý transaction đang ở trạng thái lỗi

Trong PostgreSQL, sau khi một câu lệnh trong transaction gặp lỗi, transaction thường ở trạng thái aborted. Các câu lệnh tiếp theo sẽ báo lỗi cho tới khi rollback toàn transaction hoặc rollback về savepoint còn hiệu lực.

Đây là lý do một số ứng dụng cần savepoint khi muốn xử lý một thao tác tùy chọn có thể thất bại rồi tiếp tục phần còn lại. Tuy nhiên, savepoint không nên được dùng để che giấu lỗi dữ liệu quan trọng hoặc tiếp tục một quy trình sau khi bất biến chính đã bị vi phạm.

## 5. Ví dụ chuyển tiền có kiểm tra điều kiện

Ta tạo bảng tài khoản đơn giản:

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts(account_id, balance)
VALUES
    (10, 1000000.00),
    (20, 250000.00);
```

Yêu cầu: chuyển 200.000 từ tài khoản 10 sang tài khoản 20.

### 5.1. Không chỉ kiểm tra số dư ở giao diện

Một cách thiếu an toàn:

1. Ứng dụng đọc số dư A là 1.000.000.
2. Ứng dụng kiểm tra 1.000.000 lớn hơn 200.000.
3. Một giao dịch khác đồng thời tiêu 900.000.
4. Giao dịch đầu vẫn trừ 200.000 dựa trên giá trị cũ.

Đây là vấn đề **check-then-act**: điều kiện được kiểm tra trước, nhưng dữ liệu có thể thay đổi trước khi ghi.

### 5.2. Dùng UPDATE có điều kiện

Có thể dùng câu lệnh ghi với điều kiện số dư:

```sql
UPDATE accounts
SET balance = balance - 200000.00
WHERE account_id = 10
  AND balance >= 200000.00
RETURNING account_id, balance;
```

Nếu không có hàng trả về, không thể coi việc trừ tiền đã thành công. Điều kiện được kiểm tra trong thao tác UPDATE trên trạng thái hàng được DBMS quản lý.

Nhưng chuyển tiền còn cần cộng vào tài khoản nhận. Hai thay đổi phải thuộc cùng transaction.

### 5.3. Transaction chuyển tiền có kiểm tra số hàng

Một luồng minh họa ở phía ứng dụng:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200000.00
WHERE account_id = 10
  AND balance >= 200000.00
RETURNING account_id;

-- Ứng dụng phải xác nhận UPDATE thứ nhất trả đúng 1 hàng.
-- Nếu không: ROLLBACK và trả lỗi không đủ số dư/tài khoản không tồn tại.

UPDATE accounts
SET balance = balance + 200000.00
WHERE account_id = 20
RETURNING account_id;

-- Ứng dụng phải xác nhận UPDATE thứ hai trả đúng 1 hàng.
-- Nếu không: ROLLBACK toàn bộ transaction.

COMMIT;
```

Đây là mẫu minh họa logic, trong đó ứng dụng phải kiểm tra kết quả từng bước trước khi commit. Trong triển khai thực tế, có thể đóng gói bằng stored procedure hoặc một transaction service để tránh quên kiểm tra.

Nếu tài khoản nhận không tồn tại, UPDATE thứ hai trả 0 hàng. Ứng dụng phải rollback, khôi phục phần trừ ở tài khoản gửi.

### 5.4. Khóa hàng và thứ tự khóa

Nếu hai giao dịch chuyển tiền ngược chiều A→B và B→A cùng lúc, mỗi giao dịch có thể khóa một hàng rồi chờ hàng còn lại, tạo nguy cơ deadlock.

Một cách giảm nguy cơ là:
- Xác định trước hai ID tài khoản.
- Khóa các hàng theo một thứ tự ổn định (ví dụ tăng dần account_id).
- Kiểm tra cả hai hàng tồn tại.
- Thực hiện trừ/cộng trong cùng transaction.
- Nếu DBMS báo deadlock, rollback và retry toàn transaction theo chính sách.

Thứ tự khóa nhất quán không loại bỏ mọi deadlock trong hệ thống, nhưng giúp giảm một nhóm nguyên nhân thường gặp.

### 5.5. Ghi sổ giao dịch

Trong hệ thống tài chính, chỉ cập nhật số dư thường chưa đủ. Cần một ledger ghi nhận bút toán để có thể kiểm toán, đối soát và xây dựng lại số dư.

Một mô hình ledger thường ghi:
- ID giao dịch chuyển tiền.
- Tài khoản nguồn và tài khoản đích.
- Số tiền và đơn vị tiền.
- Thời điểm và trạng thái.
- Hai bút toán ghi nợ/ghi có hoặc cấu trúc tương đương.
- Khóa idempotency để tránh ghi cùng một yêu cầu hai lần.

Số dư có thể là giá trị dẫn xuất/lưu sẵn từ ledger, nhưng cần quy tắc rõ về tính cân bằng, điều chỉnh và đối soát.

## 6. Truy cập đồng thời và những hiện tượng cần hiểu

Nhiều transaction có thể chạy cùng lúc. DBMS cần quản lý cách chúng đọc/ghi để bảo vệ các mức cô lập đã cam kết.

### 6.1. Dirty read

Một transaction đọc dữ liệu do transaction khác ghi nhưng **chưa commit**. Nếu transaction ghi sau đó rollback, transaction đọc đã thấy dữ liệu chưa bao giờ trở thành trạng thái đã commit.

Đây là hiện tượng dirty read. PostgreSQL không cho phép dirty read ở các mức cô lập SQL được hỗ trợ; mức `READ UNCOMMITTED` của PostgreSQL được xử lý như `READ COMMITTED`.

### 6.2. Non-repeatable read

Một transaction đọc cùng một hàng hai lần nhưng nhận giá trị khác nhau vì transaction khác đã commit cập nhật giữa hai lần đọc.

Ví dụ:
- T1 đọc số dư là 500.
- T2 cập nhật số dư thành 400 và commit.
- T1 đọc lại ở một snapshot mới theo mức cô lập phù hợp và thấy 400.

Mức cô lập cao hơn có thể bảo vệ tính nhất quán của các lần đọc theo snapshot, tùy DBMS.

### 6.3. Phantom read

Một transaction chạy cùng điều kiện truy vấn hai lần nhưng số hàng khớp thay đổi vì transaction khác thêm/xóa hàng thỏa điều kiện.

Ví dụ:
- T1 đếm số đơn PAID của khách là 3.
- T2 thêm một đơn PAID và commit.
- T1 chạy lại cùng truy vấn và thấy 4 ở mức cô lập cho phép snapshot mới mỗi statement.

Đây là thay đổi tập hàng thỏa điều kiện, không chỉ thay đổi giá trị của một hàng đã đọc.

### 6.4. Lost update

Hai transaction cùng đọc một giá trị rồi ghi kết quả tính toán dựa trên bản cũ, khiến cập nhật của một bên bị ghi đè.

Ví dụ số lượt thích đang là 10:
- T1 đọc 10, tính 11.
- T2 đọc 10, tính 11.
- T1 ghi 11.
- T2 ghi 11.
- Kết quả là 11 thay vì 12.

Cách tốt hơn cho phép tăng nguyên tử:

```sql
UPDATE posts
SET like_count = like_count + 1
WHERE post_id = 42;
```

DBMS thực hiện phép tăng trên hàng được cập nhật, thay vì ứng dụng gửi lại một giá trị tính từ bản đọc cũ. Tuy nhiên, nếu một sự kiện bị retry hai lần, bộ đếm vẫn có thể tăng hai lần; cần idempotency nếu yêu cầu mỗi sự kiện chỉ được tính một lần.

### 6.5. Write skew

Write skew có thể xảy ra khi hai transaction đọc một điều kiện tổng thể rồi cập nhật **các hàng khác nhau**, khiến bất biến liên hàng bị vi phạm dù không có hai transaction ghi đè cùng một hàng.

Ví dụ chính sách trực ca:
- Luôn phải có ít nhất một bác sĩ đang trực.
- Hai bác sĩ A và B đều đang trực.
- T1 đọc thấy B còn trực nên cho A nghỉ.
- T2 đọc thấy A còn trực nên cho B nghỉ.
- Hai transaction cập nhật hai hàng khác nhau rồi cùng commit ở mức cô lập chưa ngăn được write skew.
- Kết quả không còn ai trực.

Đây là lý do chỉ khóa hàng đang sửa có thể chưa đủ cho các quy tắc liên quan nhiều hàng. Có thể cần Serializable, khóa phạm vi phù hợp, một hàng điều phối chung hoặc thiết kế lại mô hình ràng buộc.

### 6.6. Bảng tổng hợp hiện tượng

| Hiện tượng | Điều gì thay đổi? | Rủi ro |
|---|---|---|
| Dirty read | Đọc thay đổi chưa commit | Dùng dữ liệu có thể bị rollback |
| Non-repeatable read | Giá trị một hàng giữa hai lần đọc | Một transaction thấy hai phiên bản |
| Phantom read | Tập hàng thỏa điều kiện | Kết quả tổng hợp/điều kiện thay đổi |
| Lost update | Ghi đè cập nhật của transaction khác | Mất một thay đổi |
| Write skew | Nhiều hàng khác nhau vi phạm bất biến chung | Mỗi cập nhật riêng hợp lệ nhưng kết quả tổng thể sai |

## 7. Mức cô lập transaction

SQL định nghĩa các mức cô lập để mô tả giới hạn những hiện tượng có thể quan sát. DBMS có thể hiện thực bằng khóa, MVCC hoặc kết hợp.

| Mức cô lập SQL | Dirty read | Non-repeatable read | Phantom theo chuẩn | Ghi chú |
|---|---|---|---|---|
| READ UNCOMMITTED | Có thể | Có thể | Có thể | Mức thấp nhất theo chuẩn |
| READ COMMITTED | Không | Có thể | Có thể | Mỗi statement thường thấy snapshot mới |
| REPEATABLE READ | Không | Không theo định nghĩa chuẩn | Chuẩn vẫn cho phép phantom | Cách hiện thực cụ thể khác nhau |
| SERIALIZABLE | Không | Không | Không theo mô hình tuần tự | Có thể phải abort/retry transaction |

### 7.1. PostgreSQL READ COMMITTED

Đây là mức mặc định phổ biến trong PostgreSQL. Mỗi câu lệnh trong transaction nhìn thấy snapshot các thay đổi đã commit trước khi câu lệnh đó bắt đầu.

Do đó, hai câu SELECT trong cùng transaction có thể thấy dữ liệu khác nhau nếu transaction khác commit giữa hai câu, tùy loại thao tác và khóa đang giữ.

### 7.2. PostgreSQL REPEATABLE READ

PostgreSQL dùng snapshot isolation cho mức này: các câu lệnh trong transaction thường nhìn cùng snapshot dữ liệu đã commit tại thời điểm transaction bắt đầu (cùng với các thay đổi của chính transaction). Điều này ngăn nhiều dạng non-repeatable read và phantom theo cách biểu diễn thông thường.

Tuy nhiên, **snapshot isolation không đồng nghĩa luôn tương đương Serializable**. Một số lịch thực thi write skew vẫn có thể xảy ra ở mức này nếu bất biến không được bảo vệ bằng cách khác.

### 7.3. PostgreSQL SERIALIZABLE

PostgreSQL triển khai Serializable Snapshot Isolation. DBMS theo dõi các phụ thuộc có thể tạo lịch thực thi không tuần tự hóa được và có thể hủy một transaction với lỗi serialization.

Ứng dụng phải:
1. Nhận diện lỗi serialization.
2. Rollback transaction thất bại.
3. Retry **toàn bộ đơn vị transaction** từ đầu với dữ liệu mới.
4. Giới hạn số lần retry và có backoff phù hợp.
5. Bảo đảm thao tác ngoài DB không bị lặp ngoài ý muốn khi transaction được retry.

Serializable không có nghĩa “không bao giờ có lỗi”; nó có thể từ chối một lịch đồng thời để giữ kết quả tương đương một thứ tự tuần tự hợp lệ.

### 7.4. Đặt mức cô lập trong PostgreSQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Các câu lệnh thuộc transaction.

COMMIT;
```

Hoặc:

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

-- Các câu lệnh thuộc transaction.

COMMIT;
```

Thiết lập phải được đặt đúng thời điểm theo quy tắc DBMS, thường trước các truy vấn dữ liệu đầu tiên của transaction.

**Không nên nâng mọi transaction lên SERIALIZABLE theo thói quen.** Mức cô lập cao hơn có thể làm tăng xung đột và retry; chọn theo bất biến cần bảo vệ, tải và khả năng xử lý lỗi.

## 8. Khóa hàng, khóa bảng và kiểm soát phiên bản

### 8.1. SELECT ... FOR UPDATE

PostgreSQL hỗ trợ khóa hàng để transaction khác không thể sửa/xóa hàng đang bị khóa theo cách xung đột cho tới khi transaction kết thúc.

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id = 10
FOR UPDATE;

-- Kiểm tra số dư và thực hiện cập nhật trong cùng transaction.

COMMIT;
```

`FOR UPDATE` hữu ích khi ứng dụng cần đọc hàng rồi quyết định cập nhật dựa trên trạng thái đã khóa. Khóa chỉ tồn tại tới khi transaction commit/rollback.

### 8.2. Khóa hàng không khóa mọi hàng thỏa một điều kiện

```sql
SELECT *
FROM sales_orders
WHERE status = 'PENDING'
FOR UPDATE;
```

Câu này khóa các hàng được truy vấn và khóa theo ngữ nghĩa PostgreSQL. Nó không có nghĩa mọi hàng tương lai có thể được thêm vào trạng thái PENDING đều bị khóa trước. Nếu bất biến liên quan tập hàng hoặc khoảng giá trị, cần xem xét isolation, predicate lock ở Serializable, advisory lock hoặc mô hình dữ liệu khác.

### 8.3. SELECT ... FOR UPDATE và deadlock

Hai transaction có thể khóa các hàng theo thứ tự khác nhau:

- T1 khóa A rồi chờ B.
- T2 khóa B rồi chờ A.

DBMS phát hiện chu trình chờ và chọn một transaction làm nạn nhân để rollback. Ứng dụng phải xử lý lỗi deadlock và có thể retry toàn transaction nếu thao tác có thể lặp an toàn.

Giảm nguy cơ bằng cách:
- Khóa theo thứ tự ổn định.
- Giữ transaction ngắn.
- Tránh chờ người dùng hoặc gọi HTTP trong khi đang giữ khóa.
- Truy cập các bảng theo quy ước nhất quán.
- Tạo chỉ mục phù hợp để hạn chế thời gian tìm hàng.

### 8.4. Optimistic concurrency với cột version

Một lựa chọn khác là dùng cột phiên bản:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

Ứng dụng đọc `version = 7`. Khi ghi, nó gửi phiên bản đã đọc:

```sql
UPDATE documents
SET body = 'Nội dung mới',
    version = version + 1
WHERE document_id = 100
  AND version = 7
RETURNING version;
```

- Nếu trả một hàng, cập nhật dựa trên phiên bản hiện tại thành công.
- Nếu trả 0 hàng, tài liệu có thể đã bị người khác cập nhật hoặc không tồn tại; ứng dụng cần đọc lại và xử lý xung đột.

Cách này thường gọi là optimistic locking hoặc compare-and-swap ở mức dữ liệu. Nó phù hợp khi xung đột không quá thường xuyên và muốn tránh giữ khóa lâu trong suốt thời gian người dùng chỉnh sửa.

## 9. Deadlock, timeout và retry

### 9.1. Deadlock là gì?

Deadlock là tình huống các transaction chờ tài nguyên do nhau giữ, tạo thành chu trình chờ không thể tự tiến triển.

Ví dụ:

```text
T1 giữ khóa A, chờ khóa B.
T2 giữ khóa B, chờ khóa A.

T1 ---- chờ B ----> T2
T2 ---- chờ A ----> T1
```

DBMS thường phát hiện deadlock và hủy một transaction để giải phóng chu trình. Ứng dụng nhận lỗi và phải xử lý.

### 9.2. Lock timeout khác deadlock

- **Deadlock:** có chu trình chờ; DBMS có thể chủ động hủy một transaction.
- **Lock timeout:** một thao tác chờ khóa quá thời gian được cấu hình; có thể không có chu trình deadlock.
- **Statement timeout:** câu lệnh chạy quá thời gian cho phép.
- **Connection timeout:** không kết nối được DBMS hoặc không lấy được connection.

Các lỗi này có nguyên nhân và cách khôi phục khác nhau. Không nên bắt mọi lỗi rồi retry vô hạn.

### 9.3. Retry phải bao trọn transaction

Nếu lỗi serialization/deadlock làm transaction thất bại, không chỉ chạy lại câu lệnh cuối cùng. Các quyết định trước đó có thể dựa trên snapshot hoặc trạng thái đã lỗi thời.

Quy trình thường là:

1. Rollback transaction hiện tại.
2. Chờ ngắn theo backoff có giới hạn nếu cần.
3. Bắt đầu transaction mới.
4. Đọc lại dữ liệu.
5. Thực hiện lại toàn bộ thao tác DB.
6. Commit và trả kết quả.

Chỉ retry tự động khi đã phân loại lỗi có thể retry và mọi tác động ngoài DB được bảo vệ bằng idempotency/thiết kế riêng.

### 9.4. Không retry mù quáng khi không biết COMMIT đã thành công chưa

Một tình huống khó:

1. Ứng dụng gửi lệnh COMMIT.
2. DBMS commit thành công.
3. Kết nối mạng đứt trước khi ứng dụng nhận phản hồi.
4. Ứng dụng chỉ biết “không nhận được phản hồi”, không biết transaction đã commit hay chưa.

Đây là **kết quả không rõ ràng (ambiguous outcome)**. Nếu ứng dụng tạo lại đơn mới ngay, có thể tạo hai đơn.

Giải pháp thường dùng:
- Mỗi yêu cầu nghiệp vụ có một **idempotency key** ổn định.
- Lưu key cùng kết quả nghiệp vụ trong DB, có ràng buộc UNIQUE.
- Khi retry, tra cứu kết quả đã xử lý theo key.
- Nếu trạng thái chưa rõ, truy vấn trạng thái bằng khóa nghiệp vụ trước khi lặp thao tác.

Mất phản hồi không đồng nghĩa thao tác chắc chắn thất bại.

## 10. Transaction DB và thao tác bên ngoài: hai ranh giới khác nhau

Giả sử một đoạn code:

```text
BEGIN DATABASE TRANSACTION
  INSERT order
  CALL payment-provider
  SEND confirmation-email
  COMMIT DATABASE TRANSACTION
```

Có thể thấy nó được bao bởi BEGIN/COMMIT, nhưng chỉ các thao tác DB tham gia transaction đó. Payment provider và email service không tự nhận lệnh rollback khi database rollback.

### 10.1. Tình huống A: gọi bên ngoài thành công, DB rollback

```text
1. DB: tạo đơn PENDING trong transaction.
2. HTTP: nhà cung cấp đã thu tiền thành công.
3. DB: một câu lệnh khác lỗi.
4. DB: ROLLBACK.
5. Kết quả: database không có đơn đã commit,
           nhưng khoản thanh toán bên ngoài có thể đã xảy ra.
```

Đây là **side effect đã thoát khỏi ranh giới transaction**.

### 10.2. Tình huống B: DB commit thành công, gọi bên ngoài thất bại

```text
1. DB: tạo đơn và COMMIT.
2. Ứng dụng gọi email service.
3. Email service timeout hoặc lỗi.
4. Kết quả: đơn tồn tại, nhưng email chưa được gửi.
```

Nếu ứng dụng không lưu việc cần gửi email ở nơi bền vững, sự kiện gửi có thể bị mất sau khi process dừng.

### 10.3. Tình huống C: nhà cung cấp thành công nhưng phản hồi bị mất

```text
1. Ứng dụng gửi yêu cầu thanh toán.
2. Nhà cung cấp xử lý và trừ tiền.
3. Phản hồi bị mất trên mạng.
4. Ứng dụng timeout, không biết thanh toán thành công hay thất bại.
```

Nếu retry bằng một yêu cầu thanh toán mới không có khóa idempotency, khách hàng có thể bị thu tiền hai lần. Nếu tự đánh dấu FAILED, database có thể sai so với trạng thái thực tế của nhà cung cấp.

### 10.4. Vì sao không giữ transaction DB mở trong lúc gọi HTTP?

Gọi hệ thống ngoài có thể mất hàng giây hoặc lâu hơn. Trong lúc chờ:
- Khóa DB có thể bị giữ lâu.
- Connection bị chiếm dụng.
- Transaction kéo dài làm tăng áp lực lên MVCC/cleanup.
- Tăng nguy cơ deadlock và timeout.
- DB có thể rollback trong khi dịch vụ ngoài đã thực hiện side effect.

Một nguyên tắc thiết kế phổ biến là **không giữ transaction DB mở trong lúc chờ mạng bên ngoài**, trừ khi có lý do và mô hình phối hợp được thiết kế rõ ràng. Hãy chia quy trình thành các transaction cục bộ ngắn, trạng thái bền vững và bước xử lý có thể retry.

## 11. Transactional outbox: ghi dữ liệu và sự kiện cùng transaction

Một vấn đề thường gặp là ứng dụng phải vừa:
1. Ghi thay đổi vào database.
2. Gửi sự kiện lên message broker.

Nếu ghi DB trước rồi gửi broker, process có thể dừng sau commit và trước khi publish. Nếu publish trước rồi DB rollback, consumer nhận sự kiện về thay đổi chưa tồn tại.

**Transactional outbox** lưu sự kiện cần gửi vào một bảng outbox **trong cùng transaction với thay đổi nghiệp vụ**. Một worker riêng đọc outbox và gửi thông điệp sau khi transaction commit.

### 11.1. Tạo bảng đơn hàng và outbox

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(50) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (occurred_at)
    WHERE published_at IS NULL;
```

`event_id` là định danh duy nhất của sự kiện. `aggregate_id` chỉ ra đối tượng nghiệp vụ mà sự kiện liên quan. `payload` lưu dữ liệu sự kiện theo hợp đồng đã định nghĩa.

### 11.2. Ghi đơn và outbox cùng transaction

```sql
BEGIN;

WITH new_order AS (
    INSERT INTO orders (customer_id, status)
    VALUES (42, 'PENDING')
    RETURNING order_id, customer_id, status
)
INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    event_type,
    payload
)
SELECT
    gen_random_uuid(),
    'Order',
    order_id,
    'OrderCreated',
    jsonb_build_object(
        'orderId', order_id,
        'customerId', customer_id,
        'status', status
    )
FROM new_order;

COMMIT;
```

Trong ví dụ, việc tạo đơn và ghi sự kiện outbox nằm trong cùng một câu lệnh/transaction:
- Nếu transaction rollback, cả đơn và outbox event đều không được commit.
- Nếu transaction commit, cả hai đều có mặt trong database.
- Worker có thể phát hiện outbox event sau commit và publish.

Cần xác minh hàm tạo UUID và extension/phiên bản PostgreSQL của môi trường; nếu không có hàm phù hợp, ứng dụng có thể tạo UUID rồi truyền làm tham số.

### 11.3. Worker publish sự kiện

Một worker có thể:
1. Đọc các hàng chưa publish.
2. Gửi payload tới broker.
3. Đánh dấu `published_at` sau khi broker xác nhận.

Với nhiều worker, có thể dùng cơ chế khóa hàng như `FOR UPDATE SKIP LOCKED` để chia việc:

```sql
BEGIN;

SELECT event_id, event_type, payload
FROM outbox_events
WHERE published_at IS NULL
ORDER BY occurred_at
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Worker gửi các sự kiện đã lấy ra tới broker.
-- Việc gọi broker không thuộc transaction DB.

COMMIT;
```

Đoạn trên chỉ minh họa cách lấy việc. Trong triển khai thực tế, **không nên giữ transaction và row lock trong suốt thời gian gọi broker**. Có thể claim/lease một nhóm event bằng transaction ngắn, commit trạng thái claim, publish ngoài transaction rồi đánh dấu hoàn tất bằng transaction khác. Cần xử lý worker chết giữa các bước.

### 11.4. Vì sao outbox có thể phát sự kiện trùng?

Trình tự:
1. Worker gửi event thành công tới broker.
2. Broker xác nhận.
3. Worker dừng trước khi cập nhật `published_at`.
4. Worker khác thấy event chưa publish và gửi lại.

Outbox bảo đảm thay đổi nghiệp vụ và **ý định phát sự kiện** được lưu cùng nhau. Nó không tự bảo đảm broker chỉ nhận đúng một lần.

Vì vậy, consumer cần idempotency hoặc deduplication bằng `event_id`. Mô hình phổ biến là **at-least-once delivery + consumer idempotent**.

### 11.5. Outbox không phải một transaction phân tán

Outbox giải quyết dual-write giữa **database cục bộ và ý định phát sự kiện** bằng cách ghi chung transaction. Việc gửi thông điệp tới broker vẫn là một bước riêng có thể retry và trùng. Đây là một thiết kế chịu lỗi thực tế, không phải phép màu biến DB và broker thành một transaction ACID chung.

## 12. Inbox và xử lý thông điệp idempotent

Ở phía consumer, một message có thể được giao lại nhiều lần. Nếu consumer cộng doanh thu, trừ kho hoặc tạo hóa đơn mỗi lần nhận, dữ liệu có thể bị tác động lặp.

**Inbox pattern** lưu các message ID đã xử lý trong database của consumer và đặt ràng buộc duy nhất.

### 12.1. Bảng inbox

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

Khóa chính kết hợp cho phép cùng một message được xử lý bởi các consumer logic khác nhau, nhưng mỗi consumer chỉ ghi nhận một lần theo ID.

### 12.2. Ghi nhận message và thay đổi nghiệp vụ cùng transaction

Ví dụ consumer nhận sự kiện `OrderPaid` và cập nhật trạng thái đơn trong database của nó:

```sql
BEGIN;

INSERT INTO processed_messages (consumer_name, message_id)
VALUES ('shipping-service', $1)
ON CONFLICT DO NOTHING
RETURNING message_id;

-- Ứng dụng kiểm tra INSERT trả 1 hàng:
-- nếu không có hàng trả về, message đã được xử lý; bỏ qua.
-- nếu có, thực hiện cập nhật nghiệp vụ trong cùng transaction.

UPDATE shipments
SET payment_confirmed = TRUE
WHERE order_id = $2;

COMMIT;
```

Đây là mẫu logic: consumer phải kiểm tra kết quả INSERT trước khi cập nhật và phải rollback nếu thao tác nghiệp vụ không hợp lệ. Trong code thật, có thể dùng CTE để kết hợp điều kiện hoặc xử lý trong một transaction service.

Nếu process chết trước commit, cả inbox record và thay đổi nghiệp vụ rollback; broker có thể giao lại message. Nếu commit thành công, lần giao lại sẽ gặp khóa chính trùng và consumer biết không cần áp dụng lần nữa.

### 12.3. Idempotency là gì?

Một thao tác **idempotent** có đặc tính: thực hiện lại cùng một yêu cầu logic nhiều lần không tạo thêm hiệu ứng nghiệp vụ so với thực hiện một lần, trong phạm vi khóa và thời hạn được định nghĩa.

Ví dụ:
- `SET status = 'PAID'` có thể idempotent nếu chuyển trạng thái có điều kiện và không tạo side effect lặp.
- `balance = balance + 100` không idempotent nếu chạy lại.
- Ghi một event có `event_id` duy nhất và chỉ áp dụng lần đầu có thể tạo hành vi idempotent.
- Gửi email không tự idempotent nếu nhà cung cấp gửi một email mới mỗi lần nhận request.

**Idempotency key phải ổn định qua retry.** Nếu mỗi lần thử tạo key mới, hệ thống không thể nhận ra đó là cùng một yêu cầu.

## 13. Thanh toán bên ngoài: idempotency và trạng thái chưa rõ

Cổng thanh toán là ví dụ điển hình vì yêu cầu có thể thành công ở nhà cung cấp nhưng phản hồi không tới ứng dụng.

### 13.1. Không đánh dấu PAID chỉ vì đã gửi request

Trạng thái hợp lý có thể gồm:

- `PENDING_PAYMENT`: đơn chờ kết quả thanh toán.
- `PAYMENT_PROCESSING`: yêu cầu đang được xử lý hoặc cần xác minh.
- `PAID`: đã nhận xác nhận hợp lệ.
- `PAYMENT_FAILED`: nhà cung cấp xác nhận thất bại.
- `PAYMENT_UNKNOWN`: chưa xác định được kết quả sau timeout/mất kết nối.
- `REFUNDED`: đã hoàn tiền theo quy trình riêng.

Không phải hệ thống nào cũng cần đúng những trạng thái này, nhưng phải phân biệt **đã gửi yêu cầu**, **đang xử lý**, **đã được xác nhận**, và **chưa biết kết quả**.

### 13.2. Luồng thanh toán an toàn hơn

Một luồng tham khảo:

1. Transaction DB tạo đơn `PENDING_PAYMENT` và payment attempt với idempotency key.
2. Commit transaction.
3. Worker hoặc request handler gọi provider ngoài transaction DB.
4. Gửi **cùng idempotency key** nếu retry cùng payment attempt, theo hợp đồng provider.
5. Nhận phản hồi xác nhận hoặc trạng thái chưa rõ.
6. Transaction DB cập nhật payment attempt và trạng thái đơn; ghi outbox event nếu cần thông báo hệ khác.
7. Webhook từ provider được xác minh, deduplicate và áp dụng theo transaction.
8. Job đối soát tra cứu các payment attempt bị treo/không rõ kết quả.

### 13.3. Ví dụ lưu payment attempt

```sql
CREATE TABLE payment_attempts (
    payment_attempt_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    provider_name VARCHAR(50) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    provider_reference VARCHAR(150),
    status VARCHAR(24) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (provider_name, idempotency_key)
);
```

Ràng buộc UNIQUE ngăn ứng dụng tạo hai payment attempt nội bộ có cùng khóa trong cùng provider. Nhưng nó **không thay thế** idempotency mà provider phải hỗ trợ ở phía họ.

### 13.4. Timeout không phải bằng chứng thất bại

Nếu HTTP timeout:
- Không tự kết luận đã thu tiền.
- Không tự kết luận chưa thu tiền.
- Giữ trạng thái phù hợp như `UNKNOWN` hoặc `PROCESSING`.
- Tra cứu theo provider reference/idempotency key nếu provider hỗ trợ.
- Nhận webhook có xác thực.
- Đối soát định kỳ.
- Chỉ retry thao tác tạo thanh toán theo đúng hợp đồng idempotency của provider.

Nếu provider không hỗ trợ idempotency hoặc tra cứu kết quả đáng tin cậy, cần quy trình điều tra/đối soát và có thể cần xử lý thủ công. Không thể tự tạo bảo đảm exactly-once chỉ bằng cách retry HTTP.

### 13.5. Webhook cũng có thể lặp hoặc đến sai thứ tự

Provider có thể gửi webhook nhiều lần; mạng có thể giao lại, event cũ có thể đến sau event mới. Consumer nên:
- Xác minh chữ ký và nguồn gửi.
- Lưu ID event provider với unique constraint.
- Kiểm tra trạng thái hiện tại và tính hợp lệ của chuyển trạng thái.
- Ghi nhận event và cập nhật nghiệp vụ trong cùng transaction.
- Xử lý sự kiện đến sai thứ tự theo timestamp/sequence/version của provider nếu có.
- Đối soát trạng thái cuối với provider khi có mâu thuẫn.

Không được tin một payload chỉ vì nó chứa `status = 'PAID'`; cần xác minh nguồn và đối chiếu amount, currency, order reference.

## 14. Saga: phối hợp quy trình nhiều transaction cục bộ

Khi một nghiệp vụ đi qua nhiều dịch vụ có database riêng, thường không có một transaction ACID duy nhất bao trùm tất cả. **Saga** mô hình hóa quy trình thành một chuỗi các transaction cục bộ; nếu bước sau thất bại, hệ thống chạy các **hành động bù trừ (compensating actions)** phù hợp.

Ví dụ đặt hàng:

```mermaid
flowchart TD
    A["Tạo đơn PENDING"] --> B["Giữ tồn kho"]
    B --> C["Yêu cầu thanh toán"]
    C --> D{"Thanh toán thành công?"}
    D -->|Có| E["Xác nhận đơn"]
    E --> F["Phát sự kiện giao hàng"]
    D -->|Không| G["Hủy giữ tồn kho"]
    G --> H["Đánh dấu đơn PAYMENT_FAILED"]
    B -->|Giữ kho thất bại| I["Hủy đơn"]
```

Mỗi bước có thể commit trong database của dịch vụ sở hữu bước đó. Nếu thanh toán thất bại sau khi kho đã giữ, hệ thống có thể gửi lệnh bù để **giải phóng phần tồn kho đã giữ**.

### 14.1. Compensation không phải rollback thời gian

Rollback DB hoàn tác thay đổi chưa commit trong cùng transaction. Compensation là một hành động nghiệp vụ mới để đưa hệ thống về trạng thái chấp nhận được.

Ví dụ:
- Đã giữ hàng → compensation là bỏ giữ hàng.
- Đã tạo vận đơn → có thể yêu cầu hủy vận đơn, nhưng hãng vận chuyển có thể đã nhận hàng.
- Đã thu tiền → có thể phát lệnh refund, nhưng hoàn tiền có thể mất thời gian và có phí.
- Email đã gửi → không thể “thu hồi email” một cách đáng tin cậy.

Vì vậy, compensation không nhất thiết khôi phục chính xác trạng thái ban đầu; nó phải thực hiện theo quy tắc nghiệp vụ và có thể thất bại, cần retry/đối soát.

### 14.2. Orchestration và choreography

Hai cách tổ chức Saga thường gặp:

- **Orchestration:** một bộ điều phối lưu trạng thái quy trình và gửi lệnh cho các dịch vụ theo từng bước.
- **Choreography:** mỗi dịch vụ phản ứng với sự kiện của dịch vụ khác và phát sự kiện tiếp theo.

Orchestration dễ nhìn thấy trạng thái luồng tổng thể hơn nhưng tạo trách nhiệm ở bộ điều phối. Choreography giảm một điểm điều phối trung tâm nhưng luồng có thể khó theo dõi khi nhiều sự kiện nối tiếp.

### 14.3. Mỗi bước Saga cần trạng thái bền vững

Một saga thực tế cần lưu:
- Saga ID/correlation ID.
- Trạng thái hiện tại và bước đã hoàn tất.
- ID giao dịch cục bộ hoặc event.
- Thời điểm bắt đầu/cập nhật.
- Số lần retry và lỗi cuối.
- Hành động bù đã yêu cầu/hoàn thành.
- Deadline hoặc chính sách timeout.
- Dữ liệu đủ để tiếp tục sau khi process khởi động lại.

Không nên giữ trạng thái saga chỉ trong RAM của một request web. Process có thể bị dừng giữa hai bước.

### 14.4. Saga không làm mọi dịch vụ thành một transaction nguyên tử

Trong khi saga chạy, người dùng hoặc hệ thống khác có thể quan sát trạng thái trung gian như `PENDING`, `RESERVING_INVENTORY` hoặc `PAYMENT_UNKNOWN`. Thiết kế cần quyết định:
- Những hành động nào được phép trong trạng thái trung gian?
- Có cho người dùng hủy không?
- Khi nào được xem là thất bại cuối?
- Compensation có thời hạn bao lâu?
- Nếu compensation không thành công thì ai xử lý?

Saga cung cấp **quy trình phục hồi ở cấp nghiệp vụ**, không cung cấp isolation toàn cục như một transaction DB duy nhất.

## 15. Two-phase commit và giới hạn thực tế

**Two-phase commit (2PC)** là một giao thức phối hợp giao dịch phân tán giữa các resource manager tham gia, thường thông qua transaction coordinator:

1. **Prepare phase:** coordinator yêu cầu các participant chuẩn bị commit và giữ trạng thái có thể hoàn tất sau đó.
2. **Commit/abort phase:** nếu mọi participant sẵn sàng, coordinator yêu cầu commit; nếu không, yêu cầu abort.

2PC có thể cung cấp tính nguyên tử xuyên các resource manager nếu tất cả thành phần, driver, coordinator và cấu hình đều hỗ trợ giao thức phù hợp.

Tuy nhiên:
- HTTP API của cổng thanh toán thông thường không tham gia XA/2PC.
- Email service hoặc webhook không tự có prepare/commit.
- Transaction có thể giữ tài nguyên và bị block khi coordinator gặp sự cố.
- Vận hành transaction phân tán đòi hỏi hạ tầng và giám sát chuyên biệt.

Vì vậy, không nên nói “mở transaction DB rồi gọi API” tương đương 2PC. Với phần lớn tích hợp HTTP/broker, outbox, idempotency và saga thường thực tế hơn.

## 16. Transactional outbox và saga kết hợp

Một saga vẫn cần cách phát lệnh/sự kiện đáng tin cậy từ database cục bộ. Outbox có thể được dùng ở mỗi dịch vụ:

1. Dịch vụ A cập nhật trạng thái cục bộ và ghi sự kiện/lệnh tiếp theo vào outbox trong cùng transaction.
2. Publisher gửi event.
3. Dịch vụ B nhận event, ghi inbox và thay đổi trạng thái cục bộ trong cùng transaction.
4. B ghi outbox cho bước kế tiếp.
5. Bộ điều phối hoặc dịch vụ liên quan cập nhật trạng thái saga.

```mermaid
flowchart LR
    A[("DB dịch vụ Đơn hàng")] --> OA["Outbox A"]
    OA --> M["Message broker"]
    M --> IB["Inbox dịch vụ Kho"]
    IB --> B[("DB dịch vụ Kho")]
    B --> OB["Outbox B"]
    OB --> M
    M --> IC["Inbox dịch vụ Thanh toán"]
    IC --> C[("DB dịch vụ Thanh toán")]
```

Mỗi dịch vụ bảo vệ **transaction cục bộ** của chính nó. Việc truyền thông điệp có thể giao lại; inbox/idempotency giúp consumer không áp dụng cùng event hai lần. Sự kiện vẫn cần version, correlation ID, schema và chính sách lỗi.

## 17. Thiết kế trạng thái nghiệp vụ thay vì giả định thành công tức thời

Khi quy trình bất đồng bộ, trạng thái dữ liệu nên phản ánh tiến trình thật.

Ví dụ trạng thái đơn:

| Trạng thái | Ý nghĩa |
|---|---|
| `DRAFT` | Đơn đang được chỉnh sửa |
| `PENDING_PAYMENT` | Đã tạo đơn, đang chờ thanh toán |
| `PAYMENT_PROCESSING` | Đã gửi/đang xử lý yêu cầu thanh toán |
| `PAID` | Đã xác minh thanh toán thành công |
| `PAYMENT_FAILED` | Có kết quả thất bại xác định |
| `PAYMENT_UNKNOWN` | Chưa thể kết luận kết quả |
| `CANCEL_PENDING` | Đang xử lý hủy/giải phóng tài nguyên |
| `CANCELED` | Đã hủy theo quy trình |
| `REFUND_PENDING` | Đang chờ hoàn tiền |
| `REFUNDED` | Đã xác nhận hoàn tiền |

Không phải hệ thống nào cũng cần tất cả trạng thái. Nhưng nếu chỉ có `PAID` và `FAILED`, ứng dụng dễ phải ép một kết quả chưa rõ vào một trong hai trạng thái sai.

### 17.1. Chuyển trạng thái có điều kiện

Một chuyển trạng thái nên kiểm tra trạng thái hiện tại:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = $1
  AND status IN ('PENDING_PAYMENT', 'PAYMENT_PROCESSING')
RETURNING order_id, status;
```

Nếu không trả hàng, trạng thái có thể đã đổi hoặc ID không tồn tại. Ứng dụng cần đọc lại và xử lý theo hợp đồng, không mặc định đây là thành công.

Đối với webhook lặp, trạng thái đã PAID có thể khiến lệnh cập nhật không thay đổi hàng; nhưng nếu quy trình còn ghi ledger, gửi email hoặc phát event, các side effect đó cũng cần idempotency riêng.

## 18. Các loại bảo đảm và điều không nên hứa

| Cơ chế | Có thể bảo vệ | Không tự bảo đảm |
|---|---|---|
| Transaction DB | Nhóm thay đổi trong một DB transaction | Rollback API thanh toán/email đã thành công |
| Constraint DB | PK, FK, unique, miền dữ liệu được khai báo | Toàn bộ quy tắc nhiều dịch vụ chưa được mô hình hóa |
| Isolation/locking | Kiểm soát lịch truy cập đồng thời theo mức DBMS | Giao dịch ở hệ thống khác |
| Retry | Khôi phục lỗi tạm thời nếu thao tác có thể lặp an toàn | Không tạo side effect trùng nếu thiếu idempotency |
| Outbox | Ghi thay đổi nghiệp vụ và ý định phát event cùng transaction | Broker/consumer chỉ xử lý đúng một lần |
| Inbox/dedup | Ngăn consumer áp dụng lại cùng message ID trong phạm vi lưu trữ | Hai message ID khác nhau nhưng cùng ý nghĩa nghiệp vụ |
| Idempotency key | Nhận diện cùng yêu cầu logic qua retry | Provider không hỗ trợ hoặc key bị thay đổi |
| Saga | Phối hợp nhiều transaction cục bộ và compensation | Rollback tức thời toàn hệ thống |
| 2PC/XA | Atomic commit giữa resource manager tham gia giao thức | API HTTP tùy ý hoặc dịch vụ không hỗ trợ prepare |

Khi mô tả kiến trúc, cần dùng đúng từ:
- **Atomic trong DB**.
- **At-least-once delivery**.
- **Idempotent consumer**.
- **Eventual consistency**.
- **Compensating action**.
- **Reconciliation**.

Tránh hứa “exactly once toàn hệ thống” nếu thực tế chỉ có broker giao lại, worker retry và DB transaction cục bộ.

## 19. Kiểm thử transaction và lỗi phân tán

Một thiết kế transaction không được kiểm chứng chỉ bằng một lần chạy thành công tuần tự. Hãy thử các trường hợp lỗi và đồng thời.

### 19.1. Kiểm thử atomicity

- Cố ý làm câu lệnh thứ hai thất bại sau câu lệnh thứ nhất.
- Xác minh transaction rollback không để lại thay đổi nửa chừng.
- Kiểm tra savepoint có rollback đúng phần mong muốn.
- Kiểm tra FK/UNIQUE/CHECK vẫn được áp dụng.

### 19.2. Kiểm thử cạnh tranh

- Hai request cùng giữ một chỗ cuối.
- Hai giao dịch chuyển tiền ngược chiều.
- Hai request cập nhật cùng một hàng.
- Hai transaction thực hiện quy tắc write skew trên các hàng khác nhau.
- Kiểm tra isolation level và lỗi serialization/deadlock.

### 19.3. Kiểm thử outbox/inbox

- DB commit nhưng worker chưa chạy.
- Worker gửi broker thành công rồi crash trước khi đánh dấu published.
- Broker giao cùng message nhiều lần.
- Consumer commit thành công nhưng mất ACK.
- Message đến sai thứ tự.
- Worker restart giữa quá trình claim và publish.
- Sự kiện lỗi kéo dài, cần dead-letter hoặc can thiệp vận hành.

### 19.4. Kiểm thử thanh toán

- Provider từ chối rõ ràng.
- Provider xử lý thành công nhưng phản hồi timeout.
- Retry với cùng idempotency key.
- Webhook lặp.
- Webhook đến trước phản hồi HTTP.
- Webhook cũ đến sau trạng thái mới.
- Số tiền/đơn vị tiền/provider reference không khớp.
- Đối soát phát hiện giao dịch provider có nhưng DB chưa cập nhật.

### 19.5. Kiểm thử compensation

- Giữ kho thành công, thanh toán thất bại.
- Compensation giải phóng kho thành công.
- Compensation thất bại tạm thời và được retry.
- Đơn đã giao một phần nên không thể hủy như lúc đầu.
- Quy trình bị dừng lâu và cần người vận hành can thiệp.

Nên có log/correlation ID để ghép các bước của cùng một quy trình qua nhiều dịch vụ.

## 20. Quan sát và vận hành transaction

Trong production, các vấn đề transaction thường bộc lộ qua thời gian chờ, transaction kéo dài, retry và trạng thái pending.

### 20.1. Các chỉ số cần theo dõi

- Số transaction mỗi giây và thời lượng transaction.
- Số transaction đang mở lâu.
- Thời gian chờ khóa, deadlock và lock timeout.
- Số lỗi serialization và tỷ lệ retry.
- Số transaction rollback.
- Connection pool usage và thời gian chờ connection.
- Outbox backlog, tuổi của event chưa publish.
- Consumer lag và số message retry.
- Số payment attempt ở trạng thái UNKNOWN/PROCESSING quá hạn.
- Số saga đang treo và compensation thất bại.
- Chênh lệch đối soát giữa DB và provider.

### 20.2. Transaction dài gây áp lực gì?

Transaction mở lâu có thể:
- Giữ khóa và làm transaction khác chờ.
- Giữ snapshot cũ, ảnh hưởng dọn dẹp phiên bản dữ liệu trong DBMS dùng MVCC.
- Giữ connection trong pool.
- Tăng lượng WAL hoặc dữ liệu phiên bản cần quản lý.
- Làm việc triển khai migration/DDL khó khăn hơn.

Không chờ người dùng bấm xác nhận, upload tệp hoặc gọi dịch vụ mạng trong lúc giữ transaction DB nếu có thể tránh bằng cách tách quy trình.

### 20.3. Truy vết một quy trình nhiều dịch vụ

Dùng các ID thống nhất:
- `order_id`: đối tượng nghiệp vụ.
- `payment_attempt_id`: một lần thử thanh toán.
- `idempotency_key`: cùng một yêu cầu logic qua retry.
- `event_id`: một sự kiện cụ thể.
- `correlation_id` hoặc `saga_id`: liên kết các bước của quy trình.

Không dùng một ID duy nhất cho mọi khái niệm nếu chúng có vòng đời khác nhau. Log nên ghi đủ thông tin để tìm được các bước, nhưng không ghi thông tin thẻ thanh toán hoặc dữ liệu nhạy cảm không cần thiết.

## 21. Quy trình thiết kế một nghiệp vụ có cả DB và hệ thống ngoài

Khi thiết kế “đặt hàng và thanh toán”, hãy làm theo thứ tự:

1. **Liệt kê dữ liệu thuộc DB nào.** Xác định nguồn sự thật của đơn, tồn kho, thanh toán và vận chuyển.
2. **Xác định transaction cục bộ.** Những thay đổi nào cùng một DB phải commit/rollback với nhau?
3. **Định nghĩa trạng thái.** Đơn, payment attempt và reservation có những trạng thái nào?
4. **Xác định side effect.** Gọi HTTP, publish event, gửi email, tạo vận đơn xảy ra ở bước nào?
5. **Định nghĩa idempotency.** Retry cùng yêu cầu có nhận diện được cùng một thao tác không?
6. **Chọn cơ chế phát sự kiện.** Outbox, CDC, broker transaction hoặc cơ chế phù hợp khác.
7. **Định nghĩa consumer.** Có inbox/dedup, unique key và transaction cục bộ không?
8. **Thiết kế timeout và kết quả chưa rõ.** Làm sao tra cứu trạng thái provider?
9. **Định nghĩa compensation.** Nếu bước sau thất bại, cần hành động bù nào và hành động đó có thể thất bại không?
10. **Thiết kế đối soát.** So DB với provider, broker hoặc hệ thống ngoài bằng ID nào?
11. **Đặt deadline và người vận hành.** Ai xử lý saga treo, event lỗi, refund chưa xong?
12. **Kiểm thử lỗi và đồng thời.** Mô phỏng crash ở mọi ranh giới giữa hai bước.

### 21.1. Bảng quyết định ví dụ

| Bước | Cơ chế | Ranh giới bảo đảm |
|---|---|---|
| Tạo đơn và ghi OrderCreated vào outbox | Một DB transaction | Đơn và ý định phát event cùng commit |
| Publish OrderCreated | Worker + broker | Có thể retry/giao trùng |
| Giữ tồn kho | Transaction cục bộ của dịch vụ kho | Số lượng kho không âm theo constraint/logic |
| Yêu cầu thanh toán | HTTP với idempotency key | Provider phải hỗ trợ hợp đồng key |
| Cập nhật kết quả thanh toán | Transaction DB cục bộ | Payment attempt và trạng thái đơn cập nhật cùng nhau |
| Phát OrderPaid | Outbox trong transaction cập nhật trạng thái | Trạng thái PAID và ý định phát event cùng commit |
| Tạo vận đơn | Consumer inbox + transaction + API hãng vận chuyển | Consumer dedupe; API ngoài cần idempotency riêng |
| Hủy giữ kho khi thanh toán thất bại | Saga compensation | Một hành động nghiệp vụ mới, có retry/đối soát |

## 22. Những hiểu lầm thường gặp

**“Đặt HTTP call giữa BEGIN và COMMIT thì HTTP cũng rollback.”** Không. Transaction DBMS chỉ quản lý resource tham gia transaction đó. API ngoài cần idempotency, compensation hoặc giao thức phối hợp được hỗ trợ.

**“Nếu DB rollback thì khách chắc chắn chưa bị trừ tiền.”** Không. Provider có thể đã xử lý thành công trước khi DB rollback hoặc trước khi phản hồi bị mất.

**“Nếu DB commit thì email chắc chắn đã gửi.”** Không. Commit không xác nhận dịch vụ email đã nhận hoặc gửi thư. Cần outbox/worker và theo dõi trạng thái gửi.

**“Retry mọi lỗi sẽ làm hệ thống đáng tin cậy hơn.”** Retry mù quáng có thể tạo đơn, thanh toán, email hoặc sự kiện trùng. Phải phân loại lỗi, dùng idempotency key ổn định và giới hạn retry.

**“Timeout có nghĩa request thất bại.”** Timeout chỉ có nghĩa caller không nhận được kết quả trong thời gian cho phép. Side effect có thể đã xảy ra.

**“Exactly once chỉ cần cấu hình broker.”** Thực tế thường phải phối hợp giao hàng, inbox/dedup, transaction cục bộ và idempotency ở mọi side effect. Một message có thể được giao nhiều lần.

**“Outbox bảo đảm broker nhận đúng một lần.”** Outbox bảo đảm dữ liệu nghiệp vụ và ý định phát event cùng commit. Publisher có thể gửi trùng nếu crash ở ranh giới ACK/mark-published.

**“Saga rollback mọi bước như một DB transaction.”** Compensation là hành động mới, không phải quay ngược thời gian. Nó có thể thất bại hoặc chỉ khôi phục một trạng thái nghiệp vụ tương đương.

**“Serializable nghĩa là transaction không bao giờ bị lỗi.”** DBMS có thể abort một transaction để bảo vệ khả năng tuần tự hóa; ứng dụng phải retry toàn bộ đơn vị công việc khi phù hợp.

**“FOR UPDATE khóa mọi hàng tương lai thỏa điều kiện.”** Thông thường nó khóa hàng được chọn, không mặc nhiên khóa mọi hàng có thể được chèn sau đó. Cần xử lý phantom/write skew theo cơ chế phù hợp.

**“Hai UPDATE liên tiếp là chuyển tiền an toàn.”** Cần cùng transaction, kiểm tra số hàng, kiểm tra số dư và xử lý đồng thời.

**“ID tăng dần cho biết thứ tự commit.”** Sequence có thể cấp ID trước cho transaction commit sau; ID không phải thứ tự nghiệp vụ.

**“Một transaction càng dài càng an toàn vì gom được nhiều việc.”** Transaction dài giữ khóa, connection và snapshot lâu, tăng tranh chấp và rủi ro vận hành. Chỉ gom các thay đổi cần nguyên tử trong cùng ranh giới DB.

**“Có outbox thì không cần đối soát.”** Worker có thể lỗi, payload có thể không hợp lệ, consumer có thể bị treo. Outbox cần giám sát, retry, dead-letter và reconciliation.

## 23. Bài tập thực hành

### Bài 1. Xác định ranh giới ACID

Một giao dịch chuyển tiền có hai UPDATE ở cùng database. Cần thuộc tính nào để không có trạng thái chỉ trừ mà chưa cộng?

*Đáp án:* Atomicity trong cùng transaction DB; cần commit/rollback chung và kiểm tra kết quả từng bước.

### Bài 2. HTTP nằm trong transaction DB

Ứng dụng bắt đầu transaction, insert đơn, gọi provider thanh toán thành công, rồi DB rollback. Điều gì có thể xảy ra?

*Đáp án:* Đơn không tồn tại ở trạng thái đã commit, nhưng khoản thanh toán bên provider có thể đã xảy ra. Cần quy trình đối soát/refund/compensation và không coi DB rollback là rollback payment.

### Bài 3. Phân biệt lỗi timeout

Client gọi API thanh toán và timeout. Có thể đánh dấu payment FAILED ngay không?

*Đáp án:* Không nếu chưa có bằng chứng provider từ chối. Timeout là kết quả chưa rõ; cần tra cứu trạng thái theo provider reference/idempotency key hoặc chờ webhook/đối soát.

### Bài 4. Lost update

Hai transaction cùng đọc `like_count=10` và cùng ghi 11. Vì sao kết quả sai? Viết câu lệnh tăng nguyên tử.

*Đáp án:* Cả hai dùng bản đọc cũ nên một cập nhật bị mất. Dùng `UPDATE posts SET like_count = like_count + 1 WHERE post_id = ...`; nếu sự kiện retry cần thêm idempotency.

### Bài 5. Write skew

Hai bác sĩ cùng trực. Mỗi transaction thấy người kia vẫn trực rồi cho chính mình nghỉ. Hai transaction cập nhật hai hàng khác nhau và cùng commit. Hiện tượng gì và cách bảo vệ?

*Đáp án:* Write skew. Có thể dùng Serializable và retry, khóa/điều phối trên một hàng chung hoặc thiết kế constraint phù hợp.

### Bài 6. Deadlock

T1 khóa hàng A rồi cần B; T2 khóa B rồi cần A. DBMS có thể làm gì?

*Đáp án:* Phát hiện chu trình chờ và rollback một transaction. Ứng dụng xử lý lỗi và retry toàn transaction khi an toàn; thống nhất thứ tự khóa giúp giảm nguy cơ.

### Bài 7. Savepoint

Một transaction tạo đơn và thêm ghi chú tùy chọn. Ghi chú lỗi nhưng đơn vẫn hợp lệ. Có thể dùng gì?

*Đáp án:* Đặt SAVEPOINT trước ghi chú, rollback về savepoint nếu lỗi rồi tiếp tục và commit đơn, nếu chính sách nghiệp vụ cho phép.

### Bài 8. Commit mất phản hồi

Ứng dụng gửi COMMIT nhưng kết nối đứt trước khi nhận ACK. Có nên tạo đơn mới ngay không?

*Đáp án:* Không. Kết quả có thể đã commit. Dùng idempotency key/khóa yêu cầu để tra cứu trạng thái trước khi retry tạo mới.

### Bài 9. Dual-write

Ứng dụng commit đơn hàng rồi publish event. Process chết giữa hai thao tác. Hệ quả?

*Đáp án:* Đơn đã tồn tại nhưng event không được gửi. Transactional outbox ghi đơn và event trong cùng transaction, worker publish sau commit.

### Bài 10. Outbox publish trùng

Worker gửi message thành công, crash trước khi đánh dấu published. Worker mới gửi lại. Consumer cần làm gì?

*Đáp án:* Dùng event_id ổn định, inbox/unique constraint và áp dụng thay đổi nghiệp vụ trong cùng transaction với việc ghi nhận đã xử lý.

### Bài 11. Idempotency key

Client timeout rồi retry payment request. Tại sao phải dùng lại cùng idempotency key?

*Đáp án:* Provider có thể nhận ra cùng yêu cầu logic và trả kết quả đã xử lý thay vì tạo khoản thanh toán mới. Key mới sẽ không dedupe được lần thử trước.

### Bài 12. Compensation

Đã giữ kho nhưng thanh toán thất bại. Hành động bù là gì? Nó có phải rollback DB không?

*Đáp án:* Gửi lệnh giải phóng reservation/hoàn tồn kho. Đây là transaction nghiệp vụ mới ở dịch vụ kho, không phải rollback transaction cũ; có thể thất bại và cần retry.

### Bài 13. Chọn isolation

Một transaction cần bảo vệ quy tắc “ít nhất một bác sĩ luôn trực” trong khi nhiều người cập nhật đồng thời. Chỉ READ COMMITTED có chắc đủ không?

*Đáp án:* Không. Đây là bất biến liên hàng dễ gặp write skew. Cân nhắc Serializable, khóa điều phối hoặc mô hình dữ liệu/ràng buộc phù hợp.

### Bài 14. Outbox có exactly once không?

Outbox đã ghi event trong cùng transaction với đơn. Có thể cam kết broker nhận đúng một lần không?

*Đáp án:* Không. Publisher có thể gửi thành công rồi crash trước khi đánh dấu, dẫn đến gửi lại. Consumer phải idempotent; cam kết thực tế thường là at-least-once delivery với xử lý trùng an toàn.

### Bài 15. Phân biệt trạng thái payment

Provider timeout nhưng webhook chưa tới. Nên ghi PAID, FAILED hay trạng thái nào?

*Đáp án:* Một trạng thái chưa rõ như PAYMENT_UNKNOWN/PROCESSING, tùy mô hình. Sau đó tra cứu provider, chờ webhook xác thực và đối soát; không tự kết luận thành công hoặc thất bại.

### Bài 16. Kiểm tra số hàng cập nhật

Một câu UPDATE trừ tiền có `WHERE balance >= amount` nhưng trả 0 hàng. Ứng dụng nên làm gì?

*Đáp án:* Không tiếp tục cộng tiền cho tài khoản nhận. Xử lý như tài khoản không tồn tại hoặc không đủ số dư theo chính sách; rollback transaction nếu đây là một phần chuyển tiền.

### Bài 17. Transaction dài

Ứng dụng mở transaction, khóa hàng đơn hàng rồi chờ người dùng xác nhận trên giao diện trong 30 giây. Rủi ro gì?

*Đáp án:* Giữ lock và connection quá lâu, tăng chờ, deadlock và áp lực MVCC. Nên lưu trạng thái pending/reservation có thời hạn, kết thúc transaction ngắn rồi xử lý xác nhận ở bước riêng.

### Bài 18. Exactly-once trong consumer

Consumer cập nhật DB thành công rồi crash trước khi ACK broker. Khi nhận lại message, phải làm gì?

*Đáp án:* Inbox/dedup theo message_id trong cùng transaction với cập nhật nghiệp vụ. Lần giao lại thấy message đã xử lý và không áp dụng hiệu ứng lần nữa, sau đó ACK.

### Bài 19. Saga bị treo

Một saga giữ hàng thành công nhưng không nhận được kết quả thanh toán nhiều giờ. Những dữ liệu nào cần để phục hồi?

*Đáp án:* Saga ID, order ID, payment attempt/provider reference, idempotency key, trạng thái từng bước, thời điểm/deadline, số lần retry, event IDs và trạng thái compensation. Job đối soát hoặc operator có thể tra cứu provider và tiếp tục/compensate.

### Bài 20. Phân biệt transaction và quy trình nghiệp vụ

Một đơn hàng tạo trong DB, thanh toán qua provider, gửi email và tạo vận đơn. Có thể gọi toàn bộ chuỗi là một ACID transaction DB không?

*Đáp án:* Không. DB có các transaction cục bộ; provider/email/vận chuyển là hệ thống ngoài. Cần outbox, idempotency, inbox, saga/compensation và đối soát để phối hợp quy trình.

## 24. Checklist thiết kế transaction và tích hợp hệ thống ngoài

- [ ] Đã xác định rõ những thay đổi nào thuộc cùng một DB transaction.
- [ ] Mọi transaction có ranh giới BEGIN/COMMIT/ROLLBACK rõ ràng.
- [ ] Có kiểm tra số hàng cập nhật và điều kiện nghiệp vụ trước khi commit.
- [ ] Constraint DB bảo vệ PK/FK/UNIQUE/CHECK cần thiết.
- [ ] Đã chọn isolation level dựa trên bất biến và hiện tượng đồng thời có thể xảy ra.
- [ ] Các luồng ghi có thứ tự khóa nhất quán hoặc xử lý deadlock.
- [ ] Transaction ngắn; không chờ người dùng hoặc network ngoài khi đang giữ lock.
- [ ] Lỗi serialization/deadlock được phân loại và retry toàn transaction có giới hạn.
- [ ] Kết quả COMMIT không rõ được xử lý bằng idempotency/tra cứu trạng thái, không tạo bản ghi mới mù quáng.
- [ ] Mọi side effect ngoài DB được nhận diện riêng: payment, email, broker, shipping, API.
- [ ] Không giả định DB rollback sẽ hoàn tác side effect ngoài.
- [ ] Ghi nghiệp vụ và outbox event cùng transaction khi cần publish đáng tin cậy.
- [ ] Publisher chấp nhận giao trùng; consumer có inbox/dedup.
- [ ] Idempotency key ổn định qua retry và được ràng buộc trong phạm vi đúng.
- [ ] Payment timeout/unknown có quy trình tra cứu, webhook và đối soát.
- [ ] Saga có trạng thái bền vững, deadline, retry và compensation.
- [ ] Compensation được coi là hành động nghiệp vụ mới, có thể thất bại.
- [ ] Có correlation ID/log/metrics để truy vết nhiều dịch vụ.
- [ ] Có kiểm thử crash, timeout, duplicate, sai thứ tự, deadlock và retry.
- [ ] Có giám sát outbox backlog, consumer lag, saga treo và sai lệch đối soát.

## 25. Ghi nhớ

- **Transaction** là đơn vị công việc mà DBMS quản lý; `BEGIN` mở transaction, `COMMIT` xác nhận, `ROLLBACK` hủy thay đổi chưa commit và `SAVEPOINT` hỗ trợ quay lại một phần.
- **ACID** gồm Atomicity, Consistency, Isolation và Durability. Những bảo đảm cụ thể phụ thuộc ràng buộc, mức cô lập, cấu hình DBMS và nền tảng vận hành.
- **Truy cập đồng thời** có thể gây dirty read, non-repeatable read, phantom, lost update, write skew và deadlock; chọn isolation, khóa và optimistic version theo bất biến.
- **Retry** phải được giới hạn, phân loại lỗi và thường cần chạy lại toàn bộ transaction thất bại; không retry side effect ngoài DB một cách mù quáng.
- **Mất phản hồi COMMIT hoặc HTTP timeout không chứng minh thao tác thất bại**. Kết quả có thể chưa rõ và cần idempotency/tra cứu trạng thái.
- **Transaction DB không tự rollback HTTP, thanh toán, email hoặc broker**. Mỗi hệ thống có ranh giới commit riêng.
- **Transactional outbox** ghi thay đổi nghiệp vụ và ý định phát sự kiện trong cùng transaction; publisher có thể gửi trùng nên consumer cần idempotency/inbox.
- **Saga** phối hợp nhiều transaction cục bộ bằng trạng thái và hành động bù; compensation là hành động mới, không phải rollback thời gian.
- **Two-phase commit** chỉ áp dụng khi các resource manager tham gia hỗ trợ giao thức; một API HTTP thông thường không tự tham gia 2PC.
- **Thiết kế tốt phải có đối soát và quan sát**: event backlog, payment unknown, saga treo, retry, deadlock và trạng thái không khớp cần được phát hiện và xử lý.

Khi hiểu ranh giới transaction, bạn có thể bảo vệ tính toàn vẹn dữ liệu trong database và phối hợp các dịch vụ bên ngoài một cách thực tế. Mục tiêu không phải hứa rằng mọi thành phần luôn thành công cùng lúc, mà là thiết kế để **thành công, thất bại, timeout, retry và phục hồi đều có trạng thái rõ ràng, có thể truy vết và có cách xử lý an toàn**.
