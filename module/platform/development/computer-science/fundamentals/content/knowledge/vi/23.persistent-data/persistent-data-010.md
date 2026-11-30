# Cập nhật đồng thời, mức cô lập và xung đột dữ liệu

Hai học viên cùng đăng ký chỗ cuối trong một lớp học. Hai nhân viên cùng duyệt một khoản hoàn tiền. Một dịch vụ chấm bài cập nhật điểm trong khi dịch vụ báo cáo đang tổng hợp kết quả. Nếu các tác vụ này diễn ra cùng lúc, làm sao bảo đảm **không vượt số chỗ**, **không trừ tiền hai lần**, **không mất lượt cập nhật** và **không đọc một trạng thái thiếu nhất quán**?

Vấn đề không chỉ nằm ở cú pháp SQL. Cơ sở dữ liệu phải xử lý nhiều giao dịch có thể đan xen, tranh cùng bản ghi hoặc cùng một **bất biến nghiệp vụ**. Một giao dịch thành công riêng lẻ chưa chứng minh **tập hợp các giao dịch đồng thời** cho kết quả đúng. Muốn thiết kế tốt, cần hiểu **lịch thực thi, mức cô lập (*isolation level*), cơ chế khóa, kiểm soát phiên bản và chính sách xử lý xung đột**.

Bài thuộc chương **Dữ liệu bền vững** của module **COMPUTER_SCIENCE_FUNDAMENTALS**, nơi người học xây dựng nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, rồi kết nối cách chương trình vận hành với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ chủ yếu dùng **SQL**, **PostgreSQL** ở những nơi cần chỉ rõ hành vi động cơ và **Python 3 / SQLite** cho mô phỏng cục bộ. **Mức cô lập và cơ chế khóa khác nhau giữa DBMS, phiên bản và chế độ cấu hình**; phải đọc phần điều kiện kèm theo trước khi chuyển một ví dụ sang nền tảng khác.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao cập nhật đồng thời gây xung đột dù mỗi yêu cầu có logic đơn giản.
2. Phân biệt **transaction**, thao tác SQL, trạng thái đã commit và trạng thái tạm chưa commit.
3. Mô tả lịch (*schedule*), các thao tác **read/write**, phụ thuộc và khái niệm **serial/serializable**.
4. Tự phân tích **lost update, dirty read, non-repeatable read, phantom read, read skew, write skew** bằng lịch hai giao dịch.
5. Nêu giả định, khác biệt và giới hạn của **READ UNCOMMITTED, READ COMMITTED, REPEATABLE READ, SERIALIZABLE**.
6. Hiểu **snapshot isolation (SI)** và **MVCC**, không đồng nhất SI với serializability.
7. Sử dụng đúng mục đích **row locks, SELECT FOR UPDATE, optimistic locking, version column, conditional update**.
8. Bảo vệ **bất biến xuyên nhiều dòng** bằng constraint hoặc transaction isolation phù hợp.
9. Giải thích **deadlock, lock wait, serialization failure**, retry toàn transaction và giới hạn số lần thử.
10. Phân biệt **conflict trong DB** với **retry do timeout ở phía client**, và thiết kế idempotency.
11. Viết ví dụ Python/SQL để cập nhật có điều kiện mà không dựa vào kiểm tra tách rời dễ race.
12. Kiểm thử các lịch đan xen có kiểm soát và thiết kế quy trình chẩn đoán hiệu năng/độ đúng.

## 2. Ví dụ mở đầu: lớp học chỉ còn một chỗ

Giả sử bảng:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    enrolled INTEGER NOT NULL DEFAULT 0,
    CHECK (enrolled >= 0 AND enrolled <= capacity)
);
```

Với lớp `course_id = 42` có `capacity=30` và `enrolled=29`, hai yêu cầu A và B cùng đọc thấy còn một chỗ.

### 2.1. Cách xử lý không an toàn

```text
Thời gian       A                                  B
   t1       SELECT enrolled -> 29
   t2                                          SELECT enrolled -> 29
   t3       Tính enrolled mới = 30
   t4                                          Tính enrolled mới = 30
   t5       UPDATE enrolled = 30
   t6                                          UPDATE enrolled = 30
   t7       Trả "đăng ký thành công"              Trả "đăng ký thành công"
```

Giá trị cuối của bộ đếm là 30, nhưng **hai người đều được hứa có chỗ**. Nếu việc thêm enrollment record được làm độc lập khỏi điều kiện chỗ, dữ liệu có thể mâu thuẫn giữa bảng lớp và bảng đăng ký.

Đây là ví dụ cho thấy **không chỉ nhìn giá trị cuối của một ô**. Cần đặc tả bất biến thực sự: số enrollment **đã được chấp nhận** không vượt capacity, và từng phản hồi thành công phải tương ứng một enrollment có thể kiểm chứng.

### 2.2. Một câu lệnh cập nhật có điều kiện

Với PostgreSQL, nếu `enrolled` là một bộ đếm được bảo trì nhất quán theo transaction:

```sql
UPDATE courses
SET enrolled = enrolled + 1
WHERE course_id = 42
  AND enrolled < capacity
RETURNING enrolled;
```

Điều kiện và phép tăng diễn ra trong **một câu UPDATE**. Với hai transaction đồng thời tác động cùng hàng, cơ chế khóa và kiểm tra điều kiện của PostgreSQL ở `READ COMMITTED` giúp chỉ một transaction tăng từ 29 lên 30; transaction còn lại khi tới lượt sẽ không tìm được hàng còn thỏa điều kiện.

**Quan trọng:** cần kiểm tra **số hàng trả về**: không có hàng có thể nghĩa là đã đầy hoặc course không tồn tại. Nếu hệ thống còn phải **INSERT dòng đăng ký**, hai thao tác và quy tắc chống đăng ký trùng phải nằm trong **cùng transaction**. Câu UPDATE đơn lẻ chỉ giải quyết riêng biến đếm đang được mô hình hóa.

### 2.3. Bất biến trước khi chọn kỹ thuật

Viết điều kiện đúng trước:

\[
0\le \text{enrolled}(c)\le\text{capacity}(c)
\]

và, nếu dùng bảng `enrollments`:

\[
\text{enrolled}(c)=
\#\{\text{enrollment hợp lệ của khóa }c\}.
\]

Kỹ thuật như **row lock, version check, unique constraint hoặc SERIALIZABLE** phải phục vụ việc duy trì những bất biến đó; không thể thay thế đặc tả nghiệp vụ.

## 3. Transaction là một đơn vị công việc logic

**Transaction (giao dịch)** nhóm nhiều thao tác DB thành một đơn vị được quản lý theo tính chất mà DBMS cam kết. Một transaction thường có giai đoạn:

```sql
BEGIN;
-- Các SELECT, UPDATE, INSERT, DELETE ...
COMMIT;
```

Hoặc khi phát hiện lỗi:

```sql
BEGIN;
-- Các thao tác
ROLLBACK;
```

### 3.1. Auto-commit khác transaction nhiều câu lệnh

Trong nhiều client/driver DB, chế độ **autocommit** khiến mỗi câu SQL độc lập được commit theo chính sách driver. Khi đó:

```text
SELECT số dư;
-- một transaction khác có thể cập nhật tại đây
UPDATE số dư từ giá trị đã đọc;
```

không phải tự nhiên trở thành một transaction chung. **Ngay cả đặt cả hai trong BEGIN...COMMIT cũng chưa chắc đủ**, vì mức cô lập và mẫu câu lệnh quyết định khả năng lost update/write skew.

### 3.2. ACID

| Thuộc tính | Ý nghĩa khái quát | Không bảo đảm điều gì một cách tự động? |
| --- | --- | --- |
| **Atomicity** | Các thay đổi transaction được áp dụng như một đơn vị hoặc không áp dụng theo hợp đồng | Không biến các hiệu ứng ngoài DB thành rollback được |
| **Consistency** | Transaction đúng phải đưa DB từ trạng thái thỏa bất biến sang trạng thái vẫn thỏa bất biến | DB không biết mọi quy tắc nghiệp vụ nếu chưa đặc tả/thiết kế |
| **Isolation** | Giới hạn cách các transaction đồng thời quan sát/ảnh hưởng nhau | Không mặc định tất cả mức cô lập đều serializable |
| **Durability** | Dữ liệu đã commit được lưu giữ theo bảo đảm storage/DB | Không cam kết sống sót sau mọi thảm họa/mất toàn bộ bản sao |

**Tính cô lập (I)** là trọng tâm của bài: trạng thái trung gian, ảnh chụp và xung đột của nhiều transaction cần có các quy tắc rõ ràng.

### 3.3. Transaction không tạo quyền lợi nghiệp vụ

Ví dụ transaction thêm một dòng `enrollments` có thể commit thành công nhưng **vẫn sai** nếu vượt capacity hoặc một học viên được thêm trùng. Cần **constraint và logic đúng** dưới lịch đồng thời được cho phép.

## 4. Mô hình lịch thực thi (schedule)

Ta biểu diễn transaction `T1` và `T2` bằng những thao tác:

- `R1(x)`: transaction 1 đọc x.
- `W1(x)`: transaction 1 ghi x.
- `C1`: transaction 1 commit.
- `A1`: transaction 1 abort/rollback.

**Lịch tuần tự (*serial schedule*)** chạy xong một transaction trước khi chạy transaction khác:

```text
R1(x) W1(x) C1   R2(x) W2(x) C2
```

**Lịch đan xen (*interleaved schedule*)** cho phép thao tác xen kẽ:

```text
R1(x) R2(x) W1(x) C1 W2(x) C2
```

### 4.1. Vì sao DB cho đan xen?

Một transaction có thể đợi disk/network, trong khi transaction khác có thể thực thi. Chạy xen kẽ giúp tăng **concurrency, throughput và sử dụng tài nguyên**, nhưng cần cơ chế để bảo vệ kết quả.

### 4.2. Hai thao tác xung đột khi nào?

Trong mô hình xung đột đọc/ghi trên cùng một mục dữ liệu:

1. Thuộc hai transaction khác nhau.
2. Truy cập cùng một mục dữ liệu.
3. Có ít nhất **một thao tác ghi**.

| Cặp thao tác | Xung đột theo mô hình đọc/ghi? |
| --- | --- |
| `R1(x)`, `R2(x)` | Không |
| `R1(x)`, `W2(x)` | Có |
| `W1(x)`, `R2(x)` | Có |
| `W1(x)`, `W2(x)` | Có |
| `R1(x)`, `W2(y)` khi x≠y | Không trên hai mục riêng trong mô hình đơn giản |

**Điều kiện theo predicate** (ví dụ “mọi bác sĩ đang trực của ca”) còn có thể xung đột logic dù hai transaction ghi hai **hàng khác nhau**. Đây là chìa khóa để hiểu phantom và write skew.

### 4.3. Serializable không có nghĩa “không đan xen”

Một lịch **serializable** có thể đan xen thao tác, miễn kết quả quan sát được tương đương với một **thứ tự tuần tự hợp lệ** theo tiêu chuẩn serializability tương ứng. DB không buộc phải chạy từng transaction nối đuôi một cách vật lý.

## 5. Conflict serializability và đồ thị phụ thuộc

**Conflict serializability** là một tiêu chuẩn lý thuyết: nếu có thể biến lịch thành một lịch tuần tự bằng cách hoán đổi những thao tác không xung đột, lịch đó là conflict-serializable.

Có thể dựng **precedence graph**:

1. Mỗi đỉnh là một transaction.
2. Tạo cạnh `Ti → Tj` nếu một thao tác của `Ti` xảy ra trước và xung đột với thao tác của `Tj` trên cùng dữ liệu.
3. Nếu đồ thị **không có chu trình**, lịch conflict-serializable theo mô hình.

### 5.1. Ví dụ không có chu trình

```text
R1(x) W1(x) R2(x) W2(x)
```

Các xung đột buộc `T1 → T2`, không có cạnh ngược; lịch tương đương thứ tự `T1` trước `T2` theo conflict.

### 5.2. Ví dụ có chu trình

```text
R1(x) R2(y) W1(y) W2(x)
```

Từ `R1(x)` trước `W2(x)` có `T1 → T2`; từ `R2(y)` trước `W1(y)` có `T2 → T1`. Đồ thị có chu trình:

```mermaid
flowchart LR
    T1["Transaction T1"] -->|Đọc x trước ghi x| T2["Transaction T2"]
    T2 -->|Đọc y trước ghi y| T1
```

Do đó lịch không **conflict-serializable**. Trong DB dùng MVCC, các loại **read-write anti-dependency** cũng rất quan trọng khi phân tích một số bất thường snapshot.

### 5.3. Lưu ý về lý thuyết và DB thực

Đồ thị conflict ở đây là **mô hình giáo khoa trên các thao tác cụ thể**. DBMS thực còn có nhiều cấp khóa, snapshot, phantom, predicate, commit/abort và tối ưu hóa; không nên suy tính serializable của một DB thực chỉ bằng cách xem thứ tự vài dòng SQL trong log.

## 6. Lost update: hai bản cập nhật đè lên nhau

Giả sử `counter = 10`:

```text
T1                             T2
R1(counter) -> 10
                               R2(counter) -> 10
W1(counter = 11)
COMMIT
                               W2(counter = 11)
                               COMMIT
```

Mỗi transaction định tăng 1, nhưng kết quả cuối là 11 thay vì 12. **Một lượt tăng bị mất**.

### 6.1. Câu lệnh đọc–sửa–ghi nguy hiểm

```sql
-- Pseudocode tách thành nhiều bước phía ứng dụng:
SELECT count FROM metrics WHERE id = 1;
-- Ứng dụng tính new_count = old_count + 1.
UPDATE metrics SET count = :new_count WHERE id = 1;
```

Nếu hai request cùng đọc giá trị cũ, chúng có thể ghi cùng giá trị mới. **BEGIN...COMMIT không tự là biện pháp đủ** ở mọi isolation level.

### 6.2. Dùng cập nhật tương đối trong SQL

```sql
UPDATE metrics
SET count = count + 1
WHERE id = 1;
```

Trong PostgreSQL với những transaction update cùng hàng, row-level write conflict và quy tắc reevaluate khi cần giúp hai phép tăng không đơn giản ghi đè cùng giá trị lấy từ ứng dụng. **Ngữ nghĩa cụ thể còn phụ thuộc DBMS/isolation**, nhưng cập nhật tương đối trong một statement thường là thiết kế tốt hơn read–modify–write bằng stale value.

### 6.3. Lost update khác “ghi sau thắng” có chủ đích

Nếu nghiệp vụ là “ghi phiên bản mô tả cuối cùng và chấp nhận **last writer wins**”, ghi đè có thể là policy thiết kế. Nhưng nếu mỗi bản ghi chứa thay đổi độc lập phải được giữ, last writer wins có thể là **mất dữ liệu**. Trước khi dùng thuật ngữ “xung đột”, cần rõ ý nghĩa của từng cập nhật.

## 7. Dirty read: đọc dữ liệu chưa commit

Giả sử x ban đầu là 100.

```text
T1                             T2
BEGIN
UPDATE x = 0   (chưa COMMIT)
                               SELECT x -> 0
ROLLBACK
                               Dùng x=0 cho quyết định
```

T2 đã sử dụng giá trị **chưa commit** của T1. Sau khi T1 rollback, giá trị 0 không từng thuộc lịch sử committed có thể quan sát an toàn theo yêu cầu nghiệp vụ. Đây gọi là **dirty read**.

### 7.1. Tác hại

Một dashboard có thể báo sai, gửi thông báo không đúng, hoặc một tác vụ khác dựa trên trạng thái tạm thời. Đặc biệt nguy hiểm nếu T2 gây hiệu ứng ngoài DB (gửi email, thanh toán) không thể rollback cùng T1.

### 7.2. Vì sao nhiều DB không cho dirty read?

Nhiều DB quan hệ hiện đại mặc định **READ COMMITTED** hoặc mức mạnh hơn, nên không cung cấp dirty read theo cơ chế thông thường. Nhưng **READ UNCOMMITTED** tồn tại trong chuẩn và một số hệ thống có cách triển khai riêng; không nên nói mọi DB đều có thể đọc bẩn khi chọn tên level đó.

## 8. Non-repeatable read: cùng hàng, hai lần đọc khác nhau

Một transaction T1 đọc cùng hàng hai lần:

```text
T1                             T2
BEGIN
SELECT price -> 100
                               BEGIN
                               UPDATE price=120
                               COMMIT
SELECT price -> 120
COMMIT
```

Hai truy vấn của T1 nhìn hai phiên bản **đã commit** khác nhau. Đây là **non-repeatable read** theo định nghĩa thường gặp.

### 8.1. Dirty read hay non-repeatable read?

- **Dirty read:** nhìn dữ liệu T2 **chưa commit**.
- **Non-repeatable read:** thấy giá trị **đã commit** thay đổi giữa hai lần đọc cùng một đối tượng.

Không phải một loại lỗi.

### 8.2. Có khi đây là hành vi mong muốn

Trong ứng dụng theo dõi số lượng hàng gần thời gian thực, READ COMMITTED cho mỗi câu lệnh thấy trạng thái mới có thể phù hợp. Nhưng trong báo cáo cần **ảnh chụp nhất quán**, hai lần đọc đổi giá trị có thể gây vấn đề. Mức cô lập phải phù hợp **hợp đồng dữ liệu**.

## 9. Phantom read: tập hàng thỏa điều kiện thay đổi

Một transaction truy vấn:

```sql
SELECT COUNT(*) FROM enrollments
WHERE course_id = 42 AND status = 'active';
```

Giả sử T1 đọc thấy 29 hàng, T2 thêm một enrollment active cho lớp 42 rồi commit, T1 chạy lại cùng predicate và thấy 30 hàng. Hàng mới này là **phantom** đối với lần đọc trước.

```text
T1                              T2
COUNT(active in course 42)=29
                                INSERT một enrollment active
                                COMMIT
COUNT(active in course 42)=30
```

### 9.1. Khác non-repeatable read

Non-repeatable read thường mô tả **giá trị của một hàng đã đọc** thay đổi; phantom nói đến **tập các hàng thỏa predicate** thay đổi vì insert/delete hoặc đổi thuộc tính khiến hàng vào/ra tập.

### 9.2. Khóa những hàng đang có chưa chắc đủ

Nếu chỉ `SELECT ... FOR UPDATE` các hàng enrollment **đã tồn tại**, có thể không khóa được **khoảng giá trị/tập hàng tương lai** để ngăn T2 thêm enrollment mới, tùy DBMS và isolation. Cần thiết kế chống phantom theo mô hình: predicate/range locking, serializable isolation, khóa hàng cha ổn định, constraint hoặc logic có điều kiện phù hợp.

## 10. Read skew: đọc một ảnh trạng thái không nhất quán

Giả sử tổng tiền phân bổ giữa hai ví là 100:

\[
A+B=100.
\]

T1 chuyển 10 từ A sang B trong một transaction, còn T2 đọc A rồi đọc B theo hai statement ở READ COMMITTED:

```text
Khởi đầu A=50, B=50.

T2: đọc A -> 50
T1: cập nhật A=40, B=60; COMMIT
T2: đọc B -> 60

T2 kết luận A+B=110.
```

**Database có thể chưa từng có committed state nào có tổng 110**. T2 ghép dữ liệu từ **hai thời điểm khác nhau**.

### 10.1. Cách giảm rủi ro

Một **snapshot nhất quán cho toàn transaction** có thể bảo đảm các lần đọc lấy cùng một ảnh committed theo semantics DB. Nhưng không nên mặc định mọi “REPEATABLE READ” của mọi DBMS có chính xác cùng cơ chế snapshot, và **snapshot nhất quán vẫn có thể cho write skew** khi update.

### 10.2. Một câu SQL không phải mọi báo cáo

Nhiều DB ở READ COMMITTED dùng snapshot theo **mỗi statement**, nên một query tổng hợp duy nhất có thể nhất quán trong phạm vi statement. Nhưng một báo cáo chạy **nhiều query** rồi ghép kết quả có thể thấy các thời điểm khác nhau. Cần chọn transaction snapshot/reporting isolation hoặc thiết kế khác theo nhu cầu.

## 11. Write skew: mỗi transaction sửa hàng khác nhưng cùng phá bất biến

Đây là bất thường quan trọng vì **hai transaction không nhất thiết ghi đè cùng hàng**, nên chỉ kiểm tra row write conflict có thể không đủ.

Giả sử một ca trực yêu cầu luôn có ít nhất một bác sĩ trực. Ban đầu bác sĩ A và B đều đang trực.

```text
T1 (bác sĩ A xin nghỉ)          T2 (bác sĩ B xin nghỉ)
BEGIN                           BEGIN
SELECT COUNT(on_call)=2
                                SELECT COUNT(on_call)=2
UPDATE doctors
  SET on_call=false
  WHERE doctor='A'
                                UPDATE doctors
                                  SET on_call=false
                                  WHERE doctor='B'
COMMIT                          COMMIT

Kết quả: không còn bác sĩ trực.
```

Mỗi transaction **đọc trạng thái chung** và ghi **một hàng khác nhau**; cả hai tin rằng bác sĩ còn lại vẫn trực. Đây là **write skew**.

### 11.1. Vì sao snapshot isolation có thể cho phép?

Một hệ **snapshot isolation** thường cho các transaction đọc snapshot riêng và ngăn một số xung đột ghi trên cùng hàng (*first-committer/first-updater wins* tùy triển khai), nhưng nếu T1 và T2 **ghi các hàng khác nhau**, chúng có thể cùng commit dù ràng buộc “ít nhất một bác sĩ trực” bị phá.

Do đó:

**Không thể kết luận “đã dùng snapshot/MVCC” tương đương “mọi bất biến đều an toàn như chạy tuần tự”.**

### 11.2. Hai cách giải ở mức thiết kế

1. Dùng **SERIALIZABLE** phù hợp và **retry transaction** khi DB báo serialization failure.
2. Biến xung đột logic thành một **điểm cập nhật/khóa chung** hoặc constraint đúng: ví dụ quản lý hàng ca trực chung, khóa hàng đó và cập nhật trạng thái bác sĩ trong cùng transaction.

Việc dùng `SELECT FOR UPDATE` đối với những hàng nhất định phải được thiết kế đúng để mọi đường cập nhật đều thực thi **cùng quy ước khóa**.

### 11.3. “Mỗi hàng hợp lệ” không chứng minh “toàn tập hợp hợp lệ”

Constraint `CHECK (on_call IN (true,false))` không ngăn được trạng thái **tất cả false** vì nó chỉ kiểm tra từng hàng. Bất biến theo tập hợp cần thiết kế giao dịch, schema hoặc cơ chế bảo vệ **xuyên hàng**.

## 12. Dirty write, cascading abort và xung đột ghi–ghi

Ngoài những bất thường đọc, còn có kiểu một transaction ghi đè lên dữ liệu **chưa commit** của transaction khác (*dirty write*) trong những mô hình cho phép.

```text
Ban đầu x=10.
T1: W1(x=20)   (chưa commit)
T2: W2(x=30)   (trước khi T1 kết thúc)
T1: ROLLBACK
T2: COMMIT
```

Nếu hệ thống không bảo vệ đúng, rollback của T1 có thể gây khó xác định kết quả và khôi phục state. Những hệ DB transactional phổ biến dùng cơ chế write locks/version checks để tránh kiểu ghi đè chưa commit này theo hợp đồng.

### 12.1. Cascading abort

Nếu T2 đọc dữ liệu **chưa commit** của T1 và tiếp tục sử dụng, rồi T1 rollback, T2 có thể phải rollback theo để tránh dùng trạng thái không hợp lệ. Đây là hiện tượng *cascading abort* trong mô hình lý thuyết.

Các mức cô lập cấm dirty read giúp tránh một lớp nguyên nhân gây rollback dây chuyền, nhưng không có nghĩa transaction của ứng dụng không thể lỗi vì nguyên nhân khác.

### 12.2. Xung đột ghi–ghi không cần lost update mới nguy hiểm

Hai transaction có thể cùng sửa một hàng, và hệ thống chọn **đợi khóa**, **báo conflict** hoặc **abort một transaction**. Đây là giải pháp kỹ thuật để duy trì isolation; ứng dụng vẫn phải quyết định **ghi nào hợp lệ** theo thứ tự nghiệp vụ.

## 13. Bốn mức cô lập SQL và điều chúng hứa hẹn

Các tên level quen thuộc:

1. `READ UNCOMMITTED`
2. `READ COMMITTED`
3. `REPEATABLE READ`
4. `SERIALIZABLE`

### 13.1. Bảng theo hiện tượng trong SQL truyền thống

| Isolation level theo bảng hiện tượng cổ điển | Dirty read | Non-repeatable read | Phantom read |
| --- | --- | --- | --- |
| **READ UNCOMMITTED** | Có thể xảy ra | Có thể xảy ra | Có thể xảy ra |
| **READ COMMITTED** | Không | Có thể xảy ra | Có thể xảy ra |
| **REPEATABLE READ** | Không | Không | Có thể xảy ra theo phân loại SQL cổ điển |
| **SERIALIZABLE** | Không | Không | Không |

**Bảng là mô hình phân loại các hiện tượng**, không phải mô tả duy nhất cho mọi DBMS. Nhiều hệ thống mạnh hơn yêu cầu tối thiểu của tên level; chẳng hạn PostgreSQL **REPEATABLE READ** dùng snapshot không để hai lần đọc thông thường thấy phantom kiểu trên, nhưng **vẫn có thể write skew**. Những bất thường quan trọng như write skew và lost update **không được giải thích đầy đủ** chỉ bằng ba cột.

### 13.2. Cú pháp SQL thường gặp

```sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
-- Các truy vấn thuộc transaction.
COMMIT;
```

Cú pháp và thời điểm được phép đổi level phụ thuộc DBMS/driver; với PostgreSQL nên thiết lập isolation **trước khi transaction chạy truy vấn cần bảo vệ**. Nhiều framework cấu hình level qua connection/transaction API thay vì chuỗi SQL.

### 13.3. Chọn level không phải luôn càng cao càng tốt

Isolation mạnh có thể:

- Giảm những lịch gây bất thường.
- Tăng khả năng **đợi khóa, abort/retry hoặc tài nguyên quản lý version**.
- Làm throughput giảm trong một số workload nhiều contention.

Nhưng isolation yếu **không tự nhanh hơn** mọi trường hợp; cơ chế MVCC, index, truy vấn và hình dạng workload quyết định. Đánh giá cả **tính đúng** lẫn **độ trễ, tỷ lệ abort và chi phí**.

## 14. READ UNCOMMITTED: tên không bảo đảm đọc bẩn trên mọi hệ

Theo mô hình level cổ điển, READ UNCOMMITTED cho phép một transaction quan sát dữ liệu transaction khác **chưa commit**. Điều này có thể tạo dirty read và những suy luận không hợp lệ.

### 14.1. PostgreSQL

PostgreSQL chấp nhận tên `READ UNCOMMITTED` nhưng **xử lý như READ COMMITTED**. Vì vậy không dùng PostgreSQL để “chứng minh dirty read” chỉ bằng đổi level này.

### 14.2. SQLite

SQLite thông thường cô lập các connection; chế độ `PRAGMA read_uncommitted` **không tự mở dirty read trong mọi cấu hình**. Muốn thấy chia sẻ cache và hành vi liên quan còn phụ thuộc **shared-cache mode**, cơ chế connection và khóa; không coi nó tương đương READ UNCOMMITTED ở DB khác.

### 14.3. Khi nào nên cẩn thận?

Báo cáo tài chính, dữ liệu điểm hoặc trạng thái nộp bài không nên ra quyết định dựa vào thay đổi **có thể rollback**. Nếu cần giám sát gần real-time, chọn mô hình dữ liệu/độ mới nhất định, không đánh đổi không kiểm soát lấy “nhìn cập nhật sớm”.

## 15. READ COMMITTED: snapshot theo statement, không theo toàn transaction

**READ COMMITTED** thường bảo đảm truy vấn không thấy dữ liệu chưa commit. Trong PostgreSQL, mỗi câu lệnh thông thường lấy **snapshot tại thời điểm bắt đầu statement** (với những chi tiết riêng cho câu ghi và locking operation).

```text
T1: BEGIN (READ COMMITTED)
T1: SELECT A -> phiên bản V1
T2: UPDATE A; COMMIT
T1: SELECT A -> phiên bản V2
T1: COMMIT
```

T1 có thể thấy V1 rồi V2; cả hai đều là phiên bản committed tại thời điểm tương ứng.

### 15.1. Vì sao phù hợp nhiều API?

Các request ngắn, mỗi request làm một thao tác cập nhật có điều kiện hoặc một báo cáo một câu SELECT, đôi khi cần **đọc giá trị mới nhất đã commit** tại từng câu. READ COMMITTED thường là mặc định hợp lý về concurrency, nếu **bất biến đã được bảo vệ bằng statement/constraint/locking phù hợp**.

### 15.2. Không thích hợp cho báo cáo nhiều câu cần một snapshot

Một báo cáo dùng:

```sql
SELECT SUM(amount) FROM ledger WHERE account_id = 1;
SELECT COUNT(*) FROM ledger WHERE account_id = 1;
```

có thể ghép tổng tiền và số hàng thuộc hai trạng thái đã commit khác nhau nếu có transaction khác chèn thêm giữa hai câu. Có thể cần **transaction snapshot nhất quán** hoặc tính cả hai chỉ số trong một câu truy vấn phù hợp.

### 15.3. Có thể dùng UPDATE để tránh check-then-act

Trong PostgreSQL, `UPDATE ... SET quantity = quantity - :n WHERE quantity >= :n` là phép **điều kiện + cập nhật** trong một statement, với các quy tắc khóa/reevaluate khi có concurrent updater. Không cần đọc tồn kho ra ứng dụng rồi quyết định từ snapshot có thể đã cũ.

## 16. REPEATABLE READ: không nhầm tên level với mọi anomaly

Theo tên gọi, REPEATABLE READ nhằm tránh một số tình huống transaction đọc cùng hàng hai lần thấy giá trị khác. Nhưng **định nghĩa thực tế khác nhau** theo DBMS và kiểu đọc.

### 16.1. PostgreSQL

PostgreSQL REPEATABLE READ sử dụng **snapshot ở phạm vi transaction**. Các câu SELECT thông thường nhìn cùng một ảnh committed; phantom trong một lần lặp truy vấn bình thường cũng không xuất hiện như ở bảng SQL cổ điển. Tuy nhiên **write skew/serialization anomaly** vẫn có thể xảy ra; không coi REPEATABLE READ là SERIALIZABLE.

Khi transaction cố cập nhật một hàng đã bị transaction khác thay đổi kể từ snapshot, PostgreSQL có thể báo lỗi **serialization failure** thay vì âm thầm ghi đè. Ứng dụng phải hiểu và xử lý lỗi này ở **phạm vi transaction**.

### 16.2. MySQL InnoDB

Trong nhiều cấu hình MySQL/InnoDB, REPEATABLE READ dùng **consistent read dựa trên read view** và có **locking reads** với ngữ nghĩa khác so với snapshot SELECT. **Gap/next-key locking** có thể ngăn một số phantom đối với các câu đọc khóa và phạm vi index nhất định.

Không được kết luận tất cả truy vấn trong transaction InnoDB đều dùng một snapshot không đổi theo cách PostgreSQL. Cần phân biệt **consistent nonlocking read**, **current/locking read**, chế độ isolation, index và loại câu lệnh.

### 16.3. Khi nào dùng?

Khi một transaction cần đọc một snapshot nhất quán qua nhiều truy vấn hoặc tránh một số anomaly nhưng chấp nhận xử lý cạnh tranh theo đặc tính DB. Nếu bất biến xuyên hàng nghiêm ngặt, phải xem **có thể write skew không** rồi chọn SERIALIZABLE, lock đúng phạm vi hoặc constraint.

## 17. Snapshot Isolation (SI) và MVCC

**Snapshot isolation (SI)** là một mô hình cho transaction đọc một ảnh dữ liệu committed nhất quán và kiểm soát xung đột ghi theo quy tắc phù hợp, thường ngăn hai transaction đồng thời **cùng commit các ghi xung đột lên cùng hàng**.

**MVCC (Multi-Version Concurrency Control)** là **cơ chế** duy trì nhiều phiên bản dữ liệu để phục vụ các phép đọc/ghi theo một hay nhiều mức cô lập. MVCC không tự xác định tất cả bảo đảm isolation.

### 17.1. MVCC nhìn ở cấp phiên bản

```text
Hàng account 42:
Version V1: balance=100, tạo bởi T0 đã commit
Version V2: balance=80, tạo bởi T1 đã commit
Version V3: balance=95, tạo bởi T2 đã commit

Snapshot A có thể nhìn V1.
Snapshot B có thể nhìn V2.
Transaction mới có thể nhìn V3 tùy thời điểm.
```

Trong DB thực, cách ghi dấu thời gian/version, visibility, vacuum và lưu phiên bản tùy engine; đây là sơ đồ khái niệm, không phải một cấu trúc lưu trữ phổ quát.

### 17.2. MVCC giúp reader không luôn chặn writer

Trong nhiều tình huống, reader có thể đọc phiên bản committed phù hợp snapshot mà không phải đợi writer đang sửa hàng khác/phiên bản tương ứng. Điều này giảm contention cho workload đọc nhiều.

Nhưng **writer–writer conflict, locks, schema changes và vacuum/version retention** vẫn ảnh hưởng hiệu năng; MVCC **không có nghĩa không bao giờ phải chờ khóa**.

### 17.3. SI không đủ chống write skew

Hai transaction có snapshot cùng thời điểm, mỗi bên đọc “còn người trực” rồi cập nhật **hàng riêng**; xung đột ghi trực tiếp không xảy ra, nhưng bất biến theo tập bị phá. Đây là lý do **snapshot nhất quán không đồng nghĩa serializable**.

### 17.4. Long-running snapshot và rác phiên bản

Giữ transaction đọc mở rất lâu có thể khiến DB phải giữ các phiên bản cũ lâu hơn theo cơ chế GC/vacuum tương ứng, tăng lưu trữ và chi phí duy trì snapshot. Không giữ transaction mở trong lúc đợi người dùng nhập form hoặc gọi network không cần thiết.

## 18. SERIALIZABLE: hành vi tương đương một thứ tự tuần tự

**Serializability** yêu cầu kết quả của các transaction committed tương đương với một **lịch chạy tuần tự nào đó** theo mô hình đã chọn. Nó bảo vệ những bất biến mà từng transaction kiểm tra và duy trì nếu chạy đơn lẻ từ trạng thái hợp lệ, với điều kiện **mọi đường đọc/ghi liên quan tham gia đúng cơ chế**.

### 18.1. Serializable không bắt buộc “một transaction tại một thời điểm”

DBMS có thể dùng:

- **Strict two-phase locking (S2PL)** hoặc cơ chế khóa với quy tắc tương đương.
- **Serializable Snapshot Isolation (SSI)**, như một triển khai của PostgreSQL.
- **Validation/optimistic concurrency** hoặc điều phối khác.

Chúng có thể cho phép nhiều transaction chạy **đồng thời về vật lý**, nhưng ngăn lịch commit không tương đương một thứ tự serial hợp lệ.

### 18.2. PostgreSQL SSI

Ở PostgreSQL SERIALIZABLE, DB có thể theo dõi **read-write dependencies** và phát hiện **mẫu nguy hiểm** có thể tạo serialization anomaly. Khi cần, hệ thống **abort một transaction** và trả lỗi serialization, thay vì cho cả hai commit một lịch sai.

Ví dụ bác sĩ A/B ở mục 11, với mỗi transaction SERIALIZABLE đọc số bác sĩ trực rồi cập nhật trạng thái của chính mình: nếu cả hai đan xen theo lịch nguy hiểm, một transaction có thể bị abort, và ứng dụng cần **retry transaction từ đầu**.

### 18.3. Không giả định luôn phải có lỗi

Hai transaction serializable không nhất thiết xung đột. Nếu DB lập lịch/khóa được để tuần tự hóa an toàn, cả hai vẫn có thể commit. Khi có conflict, DB có thể **chờ, abort hoặc chọn lịch khác** tùy cách triển khai.

### 18.4. Serializability không tự bao trùm thế giới bên ngoài

Nếu trong transaction có gọi HTTP để gửi email, DB không thể rollback email đã gửi khi transaction bị abort. Serializability của DB chỉ điều chỉnh **các thao tác thuộc giao dịch DB**; side effect ngoài cần **outbox, idempotency hoặc saga/reconciliation**.

### 18.5. Không đồng nhất serializable và linearizable

**Serializability** nói về tương đương một lịch tuần tự, thường không bắt buộc thứ tự serial phải phản ánh **thứ tự thời gian thực giữa các giao dịch không chồng lấp**. **Strict serializability/linearizable transactions** thêm yêu cầu tôn trọng thứ tự real-time phù hợp.

Một DB hỗ trợ SERIALIZABLE **không tự hứa** linearizability cho toàn bộ hệ thống phân tán hoặc mọi thao tác bên ngoài DB. Khi ứng dụng cần bảo đảm real-time mạnh, phải đọc hợp đồng engine và kiến trúc.

## 19. Lựa chọn isolation level theo bất biến, không theo thói quen

| Yêu cầu | Biện pháp cần cân nhắc | Lưu ý |
| --- | --- | --- |
| Đọc một hàng committed tại một thời điểm | READ COMMITTED thông thường | Đọc lại có thể thấy bản mới |
| Báo cáo nhiều câu cùng snapshot | Transaction snapshot như RR theo DB | Kiểm tra long transaction/version retention |
| Cập nhật một số dư không âm | UPDATE có điều kiện + constraint | Kiểm tra affected rows và transaction |
| Chống trùng một khóa nghiệp vụ | UNIQUE constraint/index | Không thay bằng SELECT trước INSERT |
| Chỉ một yêu cầu sửa bản người dùng đã đọc | Version/CAS, compare-and-swap | Bắt và xử lý stale version |
| Bất biến đọc nhiều hàng, ghi hàng khác | SERIALIZABLE hoặc lock/schema hợp lý | Snapshot/RR có thể write skew |
| Một công việc thao tác cả DB và queue | Outbox/consistency pattern | DB isolation không bao trùm broker |
| Báo cáo theo thời điểm và dữ liệu real-time | Chọn snapshot/time-bound semantics | Cần chấp nhận mức “freshness” |

### 19.1. Một nguyên tắc không nên quên

**Isolation level là một phần của hợp đồng, không phải toàn bộ hợp đồng.** Cần kết hợp:

- **Schema constraints** (UNIQUE, FOREIGN KEY, CHECK).
- Transaction boundary đúng.
- Câu lệnh cập nhật đúng (atomic/conditional).
- Cơ chế đồng bộ khi cần.
- Retry và idempotency.
- Kiểm thử đồng thời.

## 20. Khóa bi quan (pessimistic locking)

**Pessimistic locking** giả định xung đột có thể xảy ra và dùng khóa để chặn một số thay đổi/đọc khác trước khi cập nhật, theo ngữ nghĩa DB.

### 20.1. Khóa hàng trong PostgreSQL

```sql
BEGIN;
SELECT capacity, enrolled
FROM courses
WHERE course_id = 42
FOR UPDATE;

-- Ứng dụng kiểm tra enrolled < capacity,
-- sau đó thực hiện cập nhật và ghi enrollment trong transaction này.
UPDATE courses
SET enrolled = enrolled + 1
WHERE course_id = 42
  AND enrolled < capacity;

COMMIT;
```

`FOR UPDATE` giữ khóa phù hợp trên hàng `courses` tới hết transaction, giúp các transaction cùng theo quy ước khóa hàng **course 42** không đồng thời quyết định trên giá trị cũ. Nhưng:

- Nếu course **chưa tồn tại**, không có hàng đó để khóa.
- Nếu một đường viết khác **bỏ qua quy ước khóa**, bất biến có thể vẫn bị phá.
- Nếu cần thêm dòng `enrollments`, làm trong **cùng transaction** và áp UNIQUE.
- Khóa lâu gây **lock waits và deadlock risk**.

### 20.2. Khóa khi cần bảo vệ predicate

Không nên dùng `SELECT FOR UPDATE` một vài dòng hiện có rồi mặc định tất cả dòng **sắp được INSERT** vào predicate cũng bị ngăn trong mọi DB. Tùy DB có **predicate/range/gap locks** hoặc SSI. Khi cần kiểm soát tổng số enrollment theo course, khóa **hàng course làm điểm tuần tự hóa** là một thiết kế có thể bảo vệ capacity, nếu mọi đường đăng ký cập nhật dưới khóa đó.

### 20.3. NOWAIT và SKIP LOCKED

Một số DB như PostgreSQL hỗ trợ:

```sql
SELECT job_id
FROM pending_jobs
WHERE status = 'pending'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

`SKIP LOCKED` giúp nhiều worker lấy job mà không đợi các hàng đang bị khóa, phù hợp một số **queue-like workload**. Nhưng nó cho một **góc nhìn không nhất quán về tập hàng đang bị khóa** và không phù hợp khi ứng dụng cần đọc toàn bộ danh sách theo thứ tự tuyệt đối để ra quyết định tài chính.

`NOWAIT` yêu cầu không đợi khóa theo semantics DB, có thể trả lỗi ngay khi gặp khóa. Cả hai là **công cụ lập lịch công việc**, không phải isolation level.

### 20.4. Khóa dữ liệu khác với khóa ứng dụng

DB row lock chỉ có tác dụng với **những thao tác tham gia khóa/transaction trên DB đó**. Nếu một hệ khác giữ cache hoặc ghi file độc lập, row lock **không khóa các hệ ấy**.

## 21. Khóa lạc quan (optimistic concurrency control)

**Optimistic concurrency control (OCC)** cho phép đọc/làm việc tạm thời mà không khóa lâu, sau đó **kiểm tra trạng thái còn như lúc đọc không** trước khi commit.

### 21.1. Version column

Một bảng đơn giản:

```sql
CREATE TABLE lesson_notes (
    note_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

Client đọc:

```sql
SELECT body, version
FROM lesson_notes
WHERE note_id = 10;
-- Trả về version = 7
```

Khi lưu, client gửi cả **version đã đọc**:

```sql
UPDATE lesson_notes
SET body = :new_body,
    version = version + 1
WHERE note_id = 10
  AND version = 7;
```

Nếu affected rows = 1, bản ghi vẫn khớp version và đã được cập nhật trong transaction thành công. Nếu affected rows = 0, có thể **bản ghi đã đổi hoặc bị xóa**; ứng dụng cần quyết định **merge, báo 409 Conflict hoặc đọc lại**.

### 21.2. Cùng một version không thể cùng thắng

Hai client cùng đọc `version=7`; client A cập nhật thành 8 và commit. Khi client B thử `WHERE version=7`, điều kiện không còn khớp, nên B không âm thầm ghi đè phần của A. Đây là dạng **compare-and-swap** trên phiên bản bản ghi khi DB hỗ trợ cập nhật có điều kiện nguyên tử.

### 21.3. Không tự động retry với nội dung stale

Nếu người dùng vừa viết bài dài trong trình duyệt và bị version conflict, tự động dùng bản mới nhất rồi **ghi nguyên nội dung cũ** vẫn có thể xóa sửa đổi của người khác. Cần **đưa conflict cho người dùng**, hợp nhất có chủ đích hoặc áp dụng delta an toàn theo nghiệp vụ.

### 21.4. OCC không giải quyết mọi invariant xuyên hàng

Hai transaction cập nhật **hai hàng khác nhau**, mỗi hàng có version riêng, vẫn có thể làm hỏng một ràng buộc toàn cục. Bảo vệ mỗi row bằng version **không tự là serializable** cho toàn bảng.

## 22. Compare-and-swap và cập nhật có điều kiện

**Compare-and-swap (CAS)** ở tầng cơ sở dữ liệu thường được hiện thực qua:

```sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested;
```

Ứng dụng phải kiểm tra số hàng đã sửa. Ví dụ với tồn kho `quantity=1`, hai đơn hàng cùng xin 1:

1. Đơn A cập nhật một hàng từ 1 xuống 0 và commit.
2. Đơn B tới lượt điều kiện không còn đúng, cập nhật 0 hàng.
3. B nhận trạng thái **hết hàng** thay vì thành công sai.

### 22.1. Điều kiện phải bao hàm bất biến

Tránh:

```sql
SELECT quantity FROM inventory WHERE sku = :sku;
-- Ở ứng dụng: if quantity >= n:
UPDATE inventory SET quantity = quantity - :requested
WHERE sku = :sku;
```

Vì giữa SELECT và UPDATE, transaction khác có thể đã đổi quantity. Tốt hơn là giữ **kiểm tra và thay đổi trong một statement**, cộng constraint `CHECK (quantity>=0)` để có hàng rào bổ sung.

### 22.2. Giá trị tiền và số học

Với tiền, nên sử dụng kiểu **DECIMAL/NUMERIC hoặc đơn vị nguyên nhỏ nhất** theo policy, không dùng `FLOAT` như một bản biểu diễn tiền tệ chính xác. Một cập nhật nguyên tử nhưng làm tròn sai vẫn không đạt bất biến nghiệp vụ.

### 22.3. CAS ở DB khác atomic CPU instruction

Thuật ngữ CAS gợi liên hệ tới primitive `compare_exchange` của CPU, nhưng ở đây đối tượng là **row trong transaction DB**, chịu sự điều phối, lỗi, isolation và network của DBMS. Không được suy máy client có thể đọc–ghi trực tiếp row mà không cần DB cung cấp atomicity.

## 23. Constraint: ràng buộc là hàng rào thực thi trong DB

Một hệ thống có nhiều service, cron job, công cụ admin hoặc consumer cùng ghi DB. Nếu chỉ một API route kiểm tra bất biến bằng mã ứng dụng, các đường khác có thể phá nó.

### 23.1. UNIQUE chống đăng ký trùng

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    student_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (course_id, student_id)
);
```

Trong PostgreSQL, unique constraint ngăn **hai transaction cùng commit** hai dòng có cùng `course_id` và `student_id`. Một transaction có thể phải **chờ** transaction kia, sau đó thành công/vi phạm uniqueness tùy kết quả.

**Lưu ý:** ví dụ giả định một cặp học viên–lớp chỉ có một enrollment suốt vòng đời. Nếu nghiệp vụ cho phép **hủy rồi đăng ký lại** bằng lịch sử nhiều dòng, cần unique index có điều kiện hoặc mô hình trạng thái khác.

### 23.2. CHECK cho điều kiện trên mỗi hàng

```sql
ALTER TABLE courses
ADD CONSTRAINT courses_capacity_valid
CHECK (enrolled >= 0 AND enrolled <= capacity);
```

CHECK kiểm tra giá trị ngay trên hàng theo cơ chế DB, nhưng **không tự kiểm tra** rằng `enrolled` bằng số dòng ở bảng `enrollments`. Với bất biến xuyên bảng/hàng, cần schema, transaction, trigger hay isolation phù hợp.

### 23.3. FOREIGN KEY

Foreign key giúp tránh bản ghi đăng ký trỏ tới course không tồn tại theo chính sách referential integrity. Nó **không** chứng minh course còn chỗ, vì đó là bất biến khác.

### 23.4. Constraint không thay thế xử lý lỗi

Khi hai transaction đụng unique constraint, một transaction có thể nhận lỗi. Đây là **cơ chế bảo vệ dữ liệu**, nhưng ứng dụng cần chuyển lỗi thành trạng thái đúng: “bạn đã đăng ký”, “đăng ký trùng”, hoặc “thử lại” theo policy. Không được trả 500 mơ hồ rồi tự ghi thêm dòng trùng bằng cách tắt constraint.

## 24. Mẫu transaction đăng ký lớp học có giới hạn chỗ

Từ ví dụ ở đầu, ta cần làm hai việc **trong cùng một transaction**:

1. Giữ chỗ bằng cập nhật `courses.enrolled` có điều kiện.
2. Tạo một enrollment hợp lệ cho đúng học viên.

Với bảng `courses` và `enrollments` ở các mục trên, một luồng lệnh PostgreSQL minh họa:

```sql
BEGIN;

UPDATE courses
SET enrolled = enrolled + 1
WHERE course_id = :course_id
  AND enrolled < capacity
RETURNING enrolled;

-- Chỉ khi câu trên trả đúng một hàng:
INSERT INTO enrollments (course_id, student_id)
VALUES (:course_id, :student_id);

COMMIT;
```

**Đây là pseudocode giao dịch SQL có nhánh xử lý do ứng dụng thực hiện**, không phải một đoạn script có thể chạy nguyên khối mà tự động bỏ qua INSERT nếu UPDATE trả 0 hàng.

### 24.1. Các nhánh cần xử lý

| Kết quả | Xử lý trong cùng transaction | Ý nghĩa |
| --- | --- | --- |
| UPDATE trả 0 hàng | `ROLLBACK`, kiểm tra course/đầy chỗ nếu cần | Không hứa đăng ký thành công |
| UPDATE 1 hàng, INSERT thành công | `COMMIT` | Bộ đếm và enrollment cùng có hiệu lực |
| UPDATE 1 hàng, INSERT vi phạm UNIQUE | `ROLLBACK` toàn transaction | Không được giữ chỗ tăng thêm |
| UPDATE 1 hàng, INSERT lỗi vì DB/network | Rollback nếu còn kết nối; nếu trạng thái không rõ thì tra cứu | Không tự nhận commit thành công |
| COMMIT báo serialization failure | Retry toàn transaction theo policy | Không giữ logic dựa trên snapshot đã cũ |

### 24.2. Hai request của cùng học viên

Nếu cùng học viên gửi hai request đồng thời:

- UNIQUE(course_id, student_id) bảo vệ việc chỉ một enrollment hợp lệ được commit trong schema này.
- Request thứ hai có thể gặp unique violation; phải rollback phần đã tăng bộ đếm.
- Ứng dụng có thể trả “đã đăng ký” thay vì một lỗi 500 theo hợp đồng, nhưng phải xác minh kết quả ở DB.

### 24.3. Bảo trì bất biến khi hủy đăng ký

Nếu có luồng **hủy**, nó cũng phải cập nhật `enrollments` và giảm `courses.enrolled` trong cùng transaction. Không được xóa enrollment ở một worker rồi giảm count trong một worker khác **mà không có cơ chế phối hợp bền vững**, vì có thể phá `enrolled = COUNT(enrollments)`.

### 24.4. Mô hình không lưu bộ đếm

Một lựa chọn khác là không lưu `enrolled` mà tính số dòng đăng ký. Nhưng chỉ “`SELECT COUNT(*)` rồi `INSERT`” ở READ COMMITTED có nguy cơ **check-then-insert race**. Nếu muốn bảo vệ capacity, cần hàng course làm điểm khóa, serializable isolation, token/seat inventory hoặc cơ chế phù hợp; bỏ bộ đếm không tự xóa concurrency problem.

## 25. Chuyển tiền giữa hai tài khoản: tính nguyên tử của nhiều cập nhật

Giả sử tài khoản A có 100 đơn vị, B có 30 đơn vị. Chuyển 20 từ A sang B phải giữ:

\[
A+B=130,
\quad A\ge0,\quad B\ge0.
\]

Một giao dịch mẫu trong PostgreSQL:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :from_id
  AND balance >= :amount
RETURNING balance;

-- Nếu không có hàng trả về: ROLLBACK và báo không đủ số dư/không tồn tại.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :to_id
RETURNING balance;

-- Nếu không có tài khoản đích: ROLLBACK.
-- Chỉ COMMIT sau khi cả hai bước hoàn tất.
COMMIT;
```

**Tiền đề bắt buộc:** `:amount` là số dương, `:from_id` khác `:to_id` khi nghiệp vụ yêu cầu, bảng có constraint số dư không âm và kiểu dữ liệu số chính xác (ví dụ `NUMERIC` hoặc đơn vị nguyên). Mẫu này chỉ mô tả **transaction trong một DB**, không tự là quy trình chuyển tiền đủ tiêu chuẩn tài chính thực tế.

### 25.1. Hai câu UPDATE riêng ngoài transaction sẽ thế nào?

Nếu trừ A commit xong rồi ứng dụng crash trước cộng B, tổng tiền không còn là 130. Đặt hai câu trong **một transaction** cho phép DB rollback khi lỗi trước commit theo bảo đảm ACID.

### 25.2. Nếu hai giao dịch cùng chuyển từ A

Với `UPDATE ... WHERE balance >= :amount` trên cùng hàng, DB sẽ điều phối xung đột ghi. Giao dịch không đủ số dư **không được âm thầm tiếp tục**, phải kiểm tra số hàng trả về và rollback toàn giao dịch.

### 25.3. Nếu giao dịch A→B và B→A đan xen

Mỗi transaction cập nhật hai hàng, có thể khóa theo **thứ tự ngược nhau** và xảy ra **deadlock**; chi tiết ở mục sau. Điều này khác với lost update: cả hai có thể đúng nếu lần lượt commit, nhưng đường khóa tạo chu trình chờ.

### 25.4. Cập nhật số dư và sổ cái

Trong hệ thống thực, **ledger bất biến (append-only)** cùng các ràng buộc đối soát thường có vai trò quan trọng hơn chỉ lưu số dư; thao tác chuyển tiền có thể cần double-entry posting, audit, reconciliation, giới hạn nghiệp vụ và chống trùng request. Các kỹ thuật isolation vẫn là nền tảng, nhưng không thay thiết kế tài chính chuyên biệt.

## 26. Deadlock: hai transaction chờ khóa của nhau

Giả sử T1 và T2 cùng phải sửa hai hàng A, B:

```text
T1                                  T2
UPDATE account A (giữ lock A)
                                    UPDATE account B (giữ lock B)
UPDATE account B -> chờ B
                                    UPDATE account A -> chờ A
```

T1 chờ T2 nhả B; T2 chờ T1 nhả A. Đây là **chu trình wait-for**:

```mermaid
flowchart LR
    T1["T1 giữ A; chờ B"] --> T2["T2 giữ B; chờ A"]
    T2 --> T1
```

### 26.1. DB xử lý thế nào?

DBMS có thể phát hiện deadlock và **abort một transaction** để phá chu trình; PostgreSQL có mã SQLSTATE `40P01` cho deadlock detected. Ứng dụng phải xử lý transaction bị abort như một đơn vị **chưa commit**, không chạy tiếp phần còn lại trên transaction đã lỗi.

### 26.2. Hạn chế deadlock bằng thứ tự khóa nhất quán

Nếu mọi transaction cần cả A và B đều khóa **tài khoản có ID nhỏ trước rồi ID lớn sau**, khả năng chu trình kiểu A↔B giảm:

```sql
BEGIN;

-- Ứng dụng xác định low_id=min(:from_id,:to_id)
-- và high_id=max(:from_id,:to_id).
SELECT account_id FROM accounts
WHERE account_id = :low_id
FOR UPDATE;

SELECT account_id FROM accounts
WHERE account_id = :high_id
FOR UPDATE;

-- Kiểm tra cả hai tài khoản tồn tại, rồi cập nhật và COMMIT.
COMMIT;
```

Tách thành **hai lệnh khóa theo thứ tự có kiểm soát** giúp thể hiện quy tắc rõ ràng; với một câu query nhiều hàng, thứ tự thực tế khóa phụ thuộc planner/cơ chế, không nên suy từ `IN (...)` rằng engine luôn khóa theo thứ tự input. Quy tắc thứ tự cần áp dụng cho **mọi code path liên quan**, không chỉ một chức năng.

### 26.3. Giới hạn của biện pháp

Khóa theo thứ tự không ngăn mọi deadlock có thể liên quan tới **index/foreign key/schema locks, triggers hoặc tài nguyên khác**. Vẫn cần xử lý deadlock do DB báo và giữ transaction ngắn.

### 26.4. Deadlock khác lock wait kéo dài

| Hiện tượng | Bản chất | Phản ứng |
| --- | --- | --- |
| **Lock wait** | Một transaction chờ transaction khác nhả khóa | Có thể tiếp tục sau khi khóa được nhả |
| **Deadlock** | Chu trình chờ không tự tháo gỡ | DB abort nạn nhân theo cơ chế |
| **Lock timeout** | Đợi quá thời hạn được cấu hình | Lệnh/transaction có thể báo lỗi |
| **Statement timeout** | Câu lệnh vượt thời hạn tổng | Có thể do lock, I/O, CPU hoặc truy vấn |

Một statement timeout **không chứng minh** deadlock; cần xem log/wait graph và lỗi cụ thể.

## 27. Lock granularity và đánh đổi throughput

Cơ sở dữ liệu có thể sử dụng khóa ở nhiều phạm vi:

- Row/record lock.
- Index/key-range hoặc gap/predicate-related lock theo engine.
- Table/page/schema locks.
- Advisory locks theo key do ứng dụng quy định.

### 27.1. Khóa rộng

Khóa cả bảng để bảo vệ một quy tắc có thể dễ suy luận, nhưng làm **nhiều request không liên quan phải chờ**. Khi số lượng request tăng, throughput có thể sụt vì một nút cổ chai.

### 27.2. Khóa hẹp

Khóa từng hàng giúp tăng concurrency, nhưng không tự bảo vệ **bất biến trên tập hàng hoặc khoảng giá trị**. Ví dụ khi cần bảo đảm “không trùng khung giờ trên toàn lịch phòng học”, chỉ khóa những booking đã tồn tại có thể không ngăn một insert mới tương tự nếu DB không khóa predicate/gap.

### 27.3. Khóa một hàng “cha” ổn định

Một cách thường gặp là khóa hàng **course** hoặc **room** làm điểm phối hợp trong transaction, rồi kiểm tra/ghi những hàng con. Cách này giúp đơn giản hóa invariant khi mọi writer tuân thủ quy ước, nhưng cũng khiến cùng course/room là một **điểm tuần tự hóa**. Đo contention trước khi tăng tải.

### 27.4. Advisory locks

PostgreSQL hỗ trợ advisory locks, có thể dùng với một khóa ứng dụng để phối hợp những tác vụ khó biểu diễn bằng row lock. Tuy nhiên:

- Chúng chỉ có hiệu lực khi **mọi đường cập nhật liên quan tuân thủ**.
- Có khác biệt giữa lock ở phạm vi **session** và **transaction**.
- Có nguy cơ lock leak khi dùng session-level lock trong connection pool.

Không dùng advisory lock thay thế schema constraint nếu invariant có thể được thực thi trực tiếp bằng UNIQUE/FK/CHECK.

## 28. Retry transaction: lỗi xung đột không phải lúc nào là lỗi nghiệp vụ

Trong môi trường đồng thời, một số transaction phải bị abort để bảo vệ isolation. Ứng dụng cần quyết định có thể **thử lại toàn bộ công việc** hay phải báo lỗi.

### 28.1. Mã lỗi PostgreSQL thường gặp

| SQLSTATE | Tên khái quát | Hướng xử lý |
| --- | --- | --- |
| **40001** | Serialization failure | Có thể retry **toàn transaction** khi phù hợp |
| **40P01** | Deadlock detected | Thường có thể retry toàn transaction với budget |
| **23505** | Unique violation | Thường là conflict nghiệp vụ, không retry mù |
| **23503** | Foreign key violation | Sửa dữ liệu hoặc thứ tự thao tác, không retry mù |
| **55P03** | Lock not available | Quyết định chờ/retry hoặc báo bận theo policy |
| **57014** | Query canceled | Có thể do timeout/cancel; cần xem nguyên nhân |

Các mã trên là **cụ thể cho PostgreSQL**. DBMS khác có error codes, deadlock và retry behavior khác; không sao chép bảng mã một cách máy móc sang MySQL/SQLite.

### 28.2. Retry từ đầu, không tiếp tục giữa chừng

Sai về logic:

```text
T1 đọc số dư, số ghế, version từ snapshot cũ.
T1 cập nhật -> serialization failure.
Ứng dụng thử lại chỉ câu UPDATE bằng dữ liệu cũ.
```

Đúng hơn:

```text
Attempt 1:
  BEGIN
  SELECT điều kiện và tính toán
  UPDATE/INSERT ...
  COMMIT -> 40001
  ROLLBACK nếu cần theo driver

Attempt 2:
  BEGIN mới
  ĐỌC LẠI điều kiện từ snapshot mới
  Tính lại kết quả và thao tác
  COMMIT
```

**Đọc–quyết định–ghi** là một đơn vị logic cần chạy lại khi isolation conflict khiến transaction ban đầu không commit.

### 28.3. Retry budget và backoff

Khi có nhiều client cùng xung đột, retry ngay lập tức có thể tạo **thundering herd**. Dùng:

- Số lần thử tối đa.
- Deadline cho toàn request.
- Backoff tăng dần có **jitter**.
- Giới hạn concurrency và queue.
- Metric tỷ lệ serialization/deadlock failure.

Không phải mọi lỗi có thể hồi phục chỉ bằng retry. Đặc biệt **lỗi UNIQUE do học viên đã đăng ký** nên được chuyển thành trạng thái nghiệp vụ phù hợp sau khi xác minh.

## 29. Python: khuôn mẫu retry với đơn vị transaction rõ ràng

Ví dụ sau không phụ thuộc driver cụ thể; nó mô tả **ranh giới xử lý**, không giả vờ mọi DB có cùng exception type.

```python
import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class RetryableTransactionConflict(Exception):
    """Ứng dụng chỉ map những lỗi DB được phép retry vào đây."""


def run_with_transaction_retry(
    attempt: Callable[[], T],
    *,
    max_attempts: int = 4,
    base_delay_seconds: float = 0.02,
) -> T:
    if max_attempts < 1 or base_delay_seconds < 0:
        raise ValueError("Cấu hình retry không hợp lệ")

    for number in range(1, max_attempts + 1):
        try:
            # attempt() phải tự mở transaction mới, COMMIT/ROLLBACK đúng.
            return attempt()
        except RetryableTransactionConflict:
            if number == max_attempts:
                raise
            cap = min(1.0, base_delay_seconds * (2 ** (number - 1)))
            time.sleep(random.uniform(0.0, cap))

    raise AssertionError("Nhánh không thể tới")
```

### 29.1. Điều kiện cho `attempt()`

- Mỗi lượt mở **transaction mới**.
- Mỗi lượt **đọc lại** dữ liệu đầu vào có thể thay đổi.
- Đường lỗi rollback/đóng connection hợp lệ.
- Không tạo side effect bên ngoài DB trước khi commit hoặc có **idempotency/outbox** tương ứng.
- Không giữ một cursor/snapshot đã lỗi sang lần thử sau.

### 29.2. Không dùng `except Exception: retry`

Lỗi cú pháp SQL, mất quyền, unique constraint hoặc bug Python không tự trở thành “retryable contention”. Adapter driver phải phân loại **theo mã lỗi đáng tin cậy**, không dựa hoàn toàn vào chuỗi thông báo không ổn định.

### 29.3. Đây là ví dụ về cấu trúc, không phải lời hứa đúng cho mọi timeout

Nếu kết nối rớt **sau khi gửi COMMIT**, ứng dụng có thể không biết giao dịch đã commit chưa. Không nên retry tự động một thao tác có side effect chỉ vì nhận `ConnectionError`. Trước hết cần **request ID/idempotency hoặc tra cứu trạng thái**, sẽ phân tích ở mục tiếp.

## 30. Timeout sau COMMIT: trạng thái có thể chưa rõ

Một kịch bản:

```text
Client                               DB
BEGIN -------------------------------->
INSERT payment / enrollment --------->
COMMIT ------------------------------->
                                     COMMIT thành công
                    X response bị mất trên đường mạng
Client nhận timeout
```

**Client timeout không chứng minh transaction chưa commit**. Nếu client phát lại một câu INSERT dưới ID khác, có thể tạo hiệu ứng trùng hoặc một unique violation khó diễn giải.

### 30.1. Idempotency key

Client tạo **request_id ổn định** cho một thao tác logic. Trong transaction, server có thể lưu request ID cùng với outcome/record đã tạo theo unique constraint:

```sql
CREATE TABLE request_results (
    request_id TEXT PRIMARY KEY,
    action_type TEXT NOT NULL,
    resource_id BIGINT,
    outcome TEXT NOT NULL
);
```

Khi retry, server tra cứu kết quả đã commit theo request ID. Nhưng phải đảm bảo **kiểm tra, ghi nhận ID và tác động nghiệp vụ cùng một transaction/điểm commit nhất quán**, và có chính sách xử lý **hai request cùng ID đến đồng thời**.

### 30.2. Không lưu cache idempotency trong RAM như nguồn duy nhất

Một dictionary ở từng app instance có thể mất khi restart và không chia sẻ giữa các worker. Với thao tác cần chống trùng xuyên restart, trạng thái phải nằm trong **kho bền vững** với unique/transaction semantics thích hợp.

### 30.3. Request ID không tự bảo vệ payload khác nhau

Nếu client tái sử dụng cùng `request_id` nhưng đổi nội dung amount/course/student, server cần policy **phát hiện xung đột payload**, ví dụ lưu fingerprint của thông số quan trọng. Không trả một kết quả thành công của request khác như thể hoàn toàn tương đương.

### 30.4. Idempotency khác serializable

**Serializable** bảo vệ thứ tự tương đương giao dịch DB; **idempotency** giúp xử lý một yêu cầu bị gửi lại. Một hệ thống có thể cần **cả hai**.

## 31. Isolation không tạo transaction xuyên hệ thống

Một transaction DB không thể tự động rollback:

- Email đã gửi qua nhà cung cấp ngoài.
- Message đã publish tới broker.
- File đã được đổi tên trên filesystem khác.
- HTTP request đã làm dịch vụ khác commit.

### 31.1. Transactional outbox

Một mẫu:

```text
Trong một DB transaction:
  Cập nhật enrollment
  INSERT outbox_event ("EnrollmentConfirmed", request_id)
  COMMIT

Relay (về sau):
  Đọc outbox đã commit
  Publish tới broker
  Ghi nhận tiến độ phát theo policy

Consumer:
  Dedup/idempotent xử lý event
```

Outbox giúp gắn **ý định phát event** với transaction DB. Tuy nhiên relay có thể crash **sau publish, trước đánh dấu đã publish**, khiến event phát trùng; consumer vẫn cần chính sách xử lý trùng.

### 31.2. Saga và compensation

Khi một quy trình trải qua nhiều service không có transaction toàn cục, có thể dùng **saga** với các bước và compensation phù hợp. Compensation là **hành động nghiệp vụ bù trừ**, không phải phép rollback kỹ thuật xóa mọi dấu vết; nó có thể thất bại và cần reconciliation.

### 31.3. Một mô hình consistency khác

Cache, search index, read replica hoặc hệ thống phân tích có thể **cập nhật sau** so với DB chính. Transaction isolation trên primary **không tự bảo đảm** mọi hệ sao chép và cache được đồng bộ tức thời. Cần định nghĩa **consistency contract** theo từng API.

## 32. Isolation level và replication: đừng đánh đồng

**Isolation** hỏi: các transaction đồng thời trên một hệ DB quan sát nhau như thế nào? **Replication consistency** hỏi: các bản sao/điểm đọc nhìn trạng thái mới nhất ra sao, và thứ tự cập nhật được lan truyền thế nào?

Một client đọc từ **read replica có độ trễ** có thể thấy dữ liệu cũ dù primary đã commit. Đây không phải dirty read; có thể là **replication lag**.

### 32.1. Read-your-writes

Ứng dụng vừa lưu tiến độ rồi lập tức query từ replica: nếu replica chưa nhận cập nhật, học viên có thể thấy “chưa hoàn thành”. Để bảo đảm **read-your-writes**, có thể:

- Đọc từ primary trong một khoảng phù hợp.
- Dùng session consistency/token của hệ DB hỗ trợ.
- Chờ replica bắt kịp một log position/version.

Chi tiết phụ thuộc kiến trúc; **mức SERIALIZABLE của primary không tự buộc read replica trở thành linearizable**.

### 32.2. Consistency và availability

Một số hệ thống phân tán ưu tiên đáp ứng ở nhiều vùng mạng, có thể cho dữ liệu trễ hoặc cần giải quyết conflict. Không nên áp trực tiếp bảng bốn isolation level SQL của một DB đơn máy lên mọi dịch vụ key-value phân tán mà chưa đọc mô hình nhất quán của nó.

## 33. Kiểm soát xung đột ở tầng API

Với tài nguyên HTTP, có thể kết hợp **ETag/If-Match** để thực hiện optimistic concurrency theo hợp đồng API.

```http
GET /notes/10

HTTP/1.1 200 OK
ETag: "v7"

{"body":"Bản ghi hiện tại"}
```

Client sau đó:

```http
PUT /notes/10
If-Match: "v7"
Content-Type: application/json

{"body":"Phiên bản đã chỉnh sửa"}
```

Server cần map điều kiện sang **một phép cập nhật nguyên tử trong DB**, ví dụ `WHERE version=7`. Nếu stale, theo semantics HTTP có thể trả `412 Precondition Failed`, để client biết cần đọc lại/merge.

### 33.1. Nếu chỉ kiểm tra ETag trong RAM

Sai lầm:

```text
Server A kiểm tra ETag v7: đúng.
Server B cập nhật row lên v8.
Server A UPDATE không kèm WHERE version=7.
```

Đây lại là một **check-then-act race**. Cần giữ phép so phiên bản **ở cùng câu cập nhật/transaction**.

### 33.2. ETag không luôn là version integer

HTTP ETag là validator theo hợp đồng tài nguyên, có thể dựa trên hash nội dung hoặc version. Không được tự suy mọi `ETag` đều là số nguyên hoặc dùng một hash yếu như biện pháp chống sửa dữ liệu có chủ đích. Cần có một ánh xạ nhất quán từ representation sang version/validator của API.

## 34. SQLite: mô hình một writer và nhiều cách đọc

SQLite là thư viện database nhúng lưu trữ trong tệp, phù hợp cho ví dụ nhỏ và công cụ nội bộ. Nó có **cơ chế concurrency khác PostgreSQL/MySQL**.

### 34.1. Một writer cùng lúc

Trong mô hình ghi SQLite thông thường, **chỉ một writer có thể giữ quyền ghi tại một thời điểm** đối với database file. Hai connection cùng muốn ghi có thể phải chờ hoặc nhận `SQLITE_BUSY`/`database is locked` tùy mode và timeout.

Không nên suy từ ví dụ PostgreSQL có row locks ra “SQLite khóa mỗi hàng để 100 writer đồng thời cập nhật 100 hàng khác nhau”. Tính tuần tự hóa writers ở SQLite là khác biệt quan trọng khi thiết kế throughput.

### 34.2. Rollback journal và WAL

- **Rollback-journal mode:** cơ chế đọc/ghi và lock theo journal truyền thống.
- **WAL (Write-Ahead Logging) mode:** reader có thể tiếp tục đọc snapshot trong khi writer ghi vào WAL trong nhiều tình huống, nhưng vẫn thường **một writer mỗi lúc**.

WAL làm tăng concurrency giữa reader/writer cho workload phù hợp, **không biến SQLite thành database nhiều writer song song trên cùng file**.

### 34.3. BEGIN, BEGIN DEFERRED, BEGIN IMMEDIATE

Trong SQLite, `BEGIN` thường tương đương transaction **DEFERRED** theo cú pháp; nó chưa xin lock ghi ngay. `BEGIN IMMEDIATE` cố giành quyền bắt đầu transaction ghi sớm hơn, giúp bộc lộ contention ở đầu transaction khi biết chắc cần ghi.

Không dùng `BEGIN IMMEDIATE` cho mọi báo cáo đọc; lock writer quá sớm sẽ làm giảm concurrency không cần thiết.

### 34.4. Snapshot và lỗi nâng read transaction thành write

Ở WAL mode, một read transaction có snapshot cũ rồi muốn chuyển thành writer sau khi một writer khác đã commit có thể gặp `SQLITE_BUSY_SNAPSHOT` thay vì âm thầm cập nhật từ snapshot stale. Cần **rollback và khởi động transaction mới**, không retry một statement vô điều kiện trong cùng transaction cũ.

### 34.5. PRAGMA read_uncommitted

SQLite không mặc định cho phép dirty read giữa mọi connection. `PRAGMA read_uncommitted` có ảnh hưởng theo điều kiện shared-cache đã nói; không coi nó là nút bật dirty read phổ quát.

## 35. Ví dụ Python/SQLite: tăng bộ đếm an toàn theo transaction

Đây là chương trình minh họa **có thể chạy riêng** trên Python 3 với SQLite chuẩn, nhưng trong quy trình viết bài này **không chạy mã hoặc thử tải thực tế**.

```python
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3


def init_database(path: Path) -> None:
    with closing(sqlite3.connect(path)) as conn:
        # Thiết lập WAL ở ngoài một explicit write transaction.
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE counter (
                id INTEGER PRIMARY KEY,
                value INTEGER NOT NULL CHECK (value >= 0)
            )
        """)
        conn.execute("INSERT INTO counter (id, value) VALUES (1, 0)")
        conn.commit()


def increment_many(path: Path, how_many: int) -> None:
    # Mỗi thread dùng connection riêng của nó.
    conn = sqlite3.connect(path, timeout=15.0, isolation_level=None)
    try:
        for _ in range(how_many):
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "UPDATE counter SET value = value + 1 WHERE id = 1"
                )
                conn.execute("COMMIT")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
    finally:
        conn.close()


def demo() -> None:
    with TemporaryDirectory() as folder:
        db_path = Path(folder) / "course.sqlite3"
        init_database(db_path)

        with ThreadPoolExecutor(max_workers=4) as pool:
            jobs = [pool.submit(increment_many, db_path, 50) for _ in range(4)]
            for job in jobs:
                job.result()  # Không bỏ qua exception của worker.

        with closing(sqlite3.connect(db_path)) as conn:
            actual = conn.execute(
                "SELECT value FROM counter WHERE id = 1"
            ).fetchone()[0]
        assert actual == 200
        print("Final counter:", actual)


if __name__ == "__main__":
    demo()
```

### 35.1. Vì sao dùng một connection cho mỗi thread?

Connection SQLite trong Python có quy định luồng/`check_same_thread` và tình trạng nội bộ, nên không nên dùng một connection chia sẻ giữa thread mà thiếu đồng bộ đúng. Mẫu này tạo **connection riêng** cho mỗi worker.

### 35.2. Vì sao dùng `UPDATE value=value+1`?

Phép tăng ở database không dựa vào stale value đọc trước ở Python. SQLite điều phối writers qua transaction/lock. `BEGIN IMMEDIATE` yêu cầu quyền ghi sớm và `COMMIT` hoàn tất từng lần tăng.

### 35.3. Vì sao vẫn có thể lỗi?

Máy quá tải, contention dài hơn timeout hoặc filesystem lỗi vẫn có thể gây `sqlite3.OperationalError`. Một chương trình production cần retry có **giới hạn**, phân loại lỗi cẩn thận và tránh mất dữ liệu đã ACK. Ví dụ chọn 4×50 nhỏ và timeout minh họa, **không bảo đảm luôn thành công trên mọi thiết bị**.

### 35.4. Trong ứng dụng lớn

Với hàng nghìn writers nặng, SQLite không nhất thiết là lựa chọn throughput phù hợp. Có thể cần **một writer queue, batch transaction, hoặc DB server** tùy workload và yêu cầu, thay vì cố mở vô hạn thread.

## 36. Kiểm thử concurrency phải kiểm tra lịch thực, không chỉ kiểm tra một lần

Race condition khó tái hiện vì phụ thuộc scheduler, tốc độ I/O và thời gian chạy. Một chương trình chạy 100 lần đúng **không chứng minh** không có lịch đan xen gây lỗi.

### 36.1. Test có barrier để ép lịch

Trong mô hình đơn giản, muốn thấy lost update:

1. Cho T1 đọc value=10 và tạm dừng.
2. Cho T2 đọc value=10 và tạm dừng.
3. Cho T1 ghi 11 và commit.
4. Cho T2 ghi stale value 11 và commit (nếu DB/level cho phép).
5. Kiểm tra kết quả kỳ vọng 12 nhưng thực tế 11.

Trong DB thực, một số engine/isolation có thể **chặn hoặc abort một transaction** thay vì cho lịch này commit. Đó là **kết quả cần ghi nhận**, không phải lỗi của thí nghiệm.

### 36.2. Test write skew

Khởi tạo hai bác sĩ cùng trực, chạy hai transaction đọc cùng trạng thái trước khi cập nhật hai hàng khác nhau.

Kỳ vọng khi kiểm thử:

- Ở isolation cho phép write skew, có thể quan sát trạng thái cả hai nghỉ nếu không có hàng rào bổ sung.
- Ở serializable phù hợp, **không được cho cả hai transaction commit thành công** làm trạng thái vi phạm bất biến, với điều kiện các transaction và truy vấn được thiết kế đúng theo cơ chế DB.

Không chỉ assert “DB có trả error không”. Phải kiểm tra **trạng thái cuối và bất biến**.

### 36.3. Test deadlock

Cho T1 khóa A rồi muốn B; T2 khóa B rồi muốn A. Cần đặt timeout/sandbox riêng để tránh treo cả bộ test; kiểm tra DB trả lỗi deadlock/chờ theo expected behavior và ứng dụng **retry đúng transaction** hoặc từ chối có kiểm soát.

### 36.4. Test serialization failure

Dùng hai transaction SERIALIZABLE tạo lịch đọc/ghi có dependency nguy hiểm trên DB hỗ trợ phát hiện. Xác nhận:

- Giao dịch không hợp lệ **không commit đồng thời**.
- Transaction bị abort được **làm lại từ đầu**.
- Không tạo side effect ngoài DB trước commit.
- Hệ thống vẫn giữ bất biến sau retry.

### 36.5. Test timeout sau COMMIT

Không cần làm hỏng mạng thật. Có thể dùng adapter/mock:

1. Lưu transaction có `request_id=R42` thành công.
2. Mô phỏng response bị mất.
3. Gửi lại cùng request ID.
4. Kiểm tra DB chỉ có **một tác động nghiệp vụ**, API trả outcome đã commit.

Đây là test **idempotency**, không chỉ test transaction isolation.

## 37. Từ lịch hai transaction tới kiểm tra invariant hệ thống

Trong hệ thực, các cạnh tranh có thể liên quan **hàng trăm request**, nhiều bảng, replication và cả các tác vụ định kỳ.

### 37.1. Thiết kế kiểm tra từ invariant

Ví dụ với enrollment:

\[
\forall c:\ 0\le enrolled(c)\le capacity(c),
\]

\[
\forall(c,s):\ \#enrollment(c,s)\le1
\]

theo mô hình một enrollment mỗi cặp học viên–lớp, và:

\[
enrolled(c)=
\#\{\text{enrollment active đã commit của }c\}.
\]

Đưa các bất biến này thành **assertions/reconciliation queries** trong môi trường kiểm thử. Điều này phát hiện lỗi mà một vài testcase đọc–ghi đơn giản có thể bỏ qua.

### 37.2. Kiểm tra history, không chỉ snapshot cuối

Giả sử hai request được trả “thành công” nhưng database chỉ ghi một enrollment; trạng thái cuối có thể nhìn **không vượt capacity** nhưng vẫn có **một xác nhận sai**.

Vì vậy test nên ghi nhận:

- Request ID và payload.
- Thời điểm bắt đầu/kết thúc theo nguồn đo phù hợp.
- Commit/abort outcome của transaction.
- Response đã gửi cho client.
- Snapshot trạng thái sau từng giai đoạn.

Đối với hệ consistency phức tạp, có thể kiểm tra history với các phép kiểm **serializability/linearizability** theo mục tiêu; việc xem một giá trị cuối không đủ.

### 37.3. Không lạm dụng sleep để “tạo race”

`sleep(0.01)` có thể làm race xuất hiện ở một máy nhưng biến mất ở máy khác. Test tốt hơn dùng **barrier/latch/test hooks có kiểm soát** để tạo thứ tự và assert outcome rõ ràng.

## 38. Công cụ quan sát: transaction đang chờ điều gì?

Một API chậm không nhất thiết do CPU; có thể do transaction **chờ khóa, deadlock, row version cleanup hoặc connection pool**.

### 38.1. Metrics cần thu

| Nhóm | Câu hỏi |
| --- | --- |
| Transaction duration | Giao dịch mở bao lâu, phần nào chiếm thời gian? |
| Lock wait duration | Chờ khóa bao lâu và bị transaction nào chặn? |
| Deadlock count | Chu trình chờ xảy ra thường xuyên không? |
| Serialization failure rate | Tỷ lệ 40001 hoặc mã tương ứng tăng thế nào? |
| Connection pool wait | Request chờ pool hay DB chạy truy vấn chậm? |
| Active/idle-in-transaction | Có connection giữ transaction mà không làm gì không? |
| Row conflicts/updates | Nhiều worker đang tranh cùng khóa/row nào? |
| Long snapshots | Vacuum/version retention có bị kéo dài? |
| Retry count | Retry có gây bão tải và tăng độ trễ không? |
| p95/p99 API latency | Người dùng bị ảnh hưởng ở mức nào? |

### 38.2. PostgreSQL: quan sát ở mức khái niệm

PostgreSQL có những view như `pg_stat_activity` và `pg_locks` để xem session/lock, cùng log deadlock hoặc statement timeouts tùy cấu hình.

Một ví dụ **chỉ đọc** để nhìn các session hiện đang làm gì:

```sql
SELECT pid,
       state,
       wait_event_type,
       wait_event,
       xact_start,
       query_start
FROM pg_stat_activity
WHERE datname = current_database();
```

Thông tin nhìn được phụ thuộc quyền và phiên bản DB. Một transaction `idle in transaction` lâu có thể giữ snapshot/lock, nhưng **một ảnh chụp** không đủ kết luận nó là nguyên nhân chính; cần đối chiếu tiến trình chờ và câu SQL tương ứng.

### 38.3. Lock timeout và statement timeout

Tùy DB, có thể đặt:

- **Lock timeout:** đợi khóa quá lâu thì thất bại.
- **Statement timeout:** toàn câu lệnh quá thời hạn thì bị hủy.
- **Transaction timeout:** giới hạn transaction theo phiên bản/extension/cấu hình.

Các timeout giúp tránh request chờ vô hạn, nhưng **không thay thế** thiết kế thứ tự khóa, retry và transaction ngắn.

### 38.4. Không bật log chứa dữ liệu nhạy cảm tùy tiện

Log truy vấn đầy đủ có thể chứa tên học viên, token, nội dung bài nộp hoặc dữ liệu tài chính. Khi debug concurrency, dùng **request ID, transaction ID, thời gian và query fingerprint** phù hợp, ẩn dữ liệu riêng tư theo chính sách.

## 39. Hiệu năng: isolation mạnh có phải luôn chậm?

Không có câu trả lời “luôn luôn”. Tùy DBMS:

- READ COMMITTED có thể phải **chờ row lock** khi nhiều writer cùng hàng.
- REPEATABLE READ giữ snapshot và có thể phát sinh **conflict/abort**.
- SERIALIZABLE có thể dùng SSI/predicate tracking hoặc khóa mạnh hơn tùy engine.
- Unique constraint vẫn gây contention dù isolation yếu.
- Transaction quá dài, index thiếu và I/O chậm có thể chi phối nhiều hơn chi phí isolation.

### 39.1. Đánh đổi thực tế

| Mục tiêu | Rủi ro khi chỉ tăng concurrency | Hướng tiếp cận |
| --- | --- | --- |
| Throughput đăng ký lớp | Tranh một hàng course | Giới hạn concurrent attempts, partition theo course khi có thể |
| Báo cáo nhất quán | Snapshot lâu, lag/version retention | Chạy snapshot phù hợp, tối ưu query |
| Cập nhật profile | Nhiều user chỉnh cùng một bản | OCC/version để phát hiện stale edit |
| Hàng đợi job | Worker tranh khóa quá nhiều | `SKIP LOCKED` có kiểm soát, batch hợp lý |
| Thanh toán | Deadlock/conflict khi cập nhật nhiều tài khoản | Thứ tự khóa, idempotency và ledger |
| Audit | Trùng event hoặc mất event sau commit | Outbox, dedup, reconciliation |

### 39.2. Thay isolation level để đạt throughput là một thay đổi đúng đắn

Hạ isolation từ SERIALIZABLE xuống READ COMMITTED **không chỉ là tối ưu hiệu năng**. Cần chứng minh mọi bất biến vẫn được constraint/lock/atomic update bảo vệ ở mức yếu hơn. Nếu không, tốc độ nhanh hơn có thể đi kèm **ghi sai dữ liệu không bị phát hiện**.

### 39.3. Kích thước transaction

Một transaction gồm 10.000 câu UPDATE đơn lẻ có thể giữ khóa lâu. Batch có thể cải thiện throughput nhưng làm lock duration, WAL, bộ nhớ hoặc thời gian rollback tăng. Cần chọn kích thước transaction theo tính đúng, độ bền và đo tải.

### 39.4. Connection pool không vô hạn

Nếu DB chỉ xử lý tốt một lượng transaction thực sự song song hữu hạn, tăng pool từ 20 lên 500 có thể **tăng contention và tail latency**. Quản lý connection pool, queue và backpressure là một phần của thiết kế cập nhật đồng thời, dù không phải trực tiếp là isolation level.

## 40. Phân biệt xung đột hợp lệ và lỗi thiết kế

Không phải lúc nào “DB báo 40001/deadlock” cũng là bug. Trong SERIALIZABLE, **abort để bảo vệ tính đúng** là một thành phần của giao thức concurrency control.

### 40.1. Xung đột có thể mong đợi

Ví dụ hai học viên tranh ghế cuối: một thành công, một không còn ghế; hoặc hai người cùng sửa ghi chú: một được lưu, một thấy conflict và cần merge. Đây là những kết quả nghiệp vụ hợp lý.

### 40.2. Lỗi thiết kế

- Hai người đều được báo thành công dù chỉ một được đăng ký.
- Một lần thanh toán bị trừ tiền hai lần khi client retry.
- DB giữ khóa quá lâu vì transaction chờ HTTP.
- Application bỏ qua serialization failure và trả thành công.
- Tự động ghi đè thay đổi mới của người khác vì bỏ version check.
- Ghi event ra broker trước commit, rồi rollback DB nhưng event vẫn còn.

### 40.3. Kết luận đúng là “kết quả hợp lệ”, không chỉ “không có exception”

Một luồng chạy không báo lỗi nhưng phá invariant **không thành công**. Ngược lại, một transaction được abort rõ ràng và retry có kiểm soát có thể là **hành vi bảo vệ tính đúng**.

## 41. Case study: hai học viên đồng thời nộp và chấm bài

Xét một nền tảng có hai bảng khái niệm:

```sql
CREATE TABLE submissions (
    submission_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    assignment_id BIGINT NOT NULL,
    content_hash TEXT NOT NULL,
    status TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE grades (
    submission_id BIGINT PRIMARY KEY
        REFERENCES submissions(submission_id),
    score NUMERIC(5,2) NOT NULL,
    CHECK (score >= 0 AND score <= 100)
);
```

Giả định **mỗi submission chỉ có một grade hiện hành**. Nếu cần lịch sử chấm lại/audit, có thể thiết kế bảng phiên bản hoặc append-only history; không cố nhồi lịch sử nhiều lượt chấm vào một primary key duy nhất.

### 41.1. Hai worker cùng chấm một submission

Một worker A và B nhận cùng job vì message broker có thể giao lại event. Nếu cả hai làm:

```text
SELECT ... grade chưa tồn tại
INSERT grade ...
```

thì phát sinh race. Constraint `PRIMARY KEY(submission_id)` khiến **không thể cùng commit hai dòng grade cho cùng submission** trong schema này; nhưng:

- Worker cần xử lý unique conflict theo policy.
- Nếu hai worker có **kết quả khác nhau**, chỉ “ON CONFLICT DO UPDATE” không điều kiện có thể làm điểm bị ghi đè tùy thứ tự.
- Cần quy định **điểm của job nào có thẩm quyền** và version/chính sách chấm lại.

### 41.2. Bảo vệ bằng phiên bản

Nếu chỉ job tương ứng **version 7** được cập nhật:

```sql
UPDATE submissions
SET status = 'graded',
    version = version + 1
WHERE submission_id = :submission_id
  AND version = :expected_version
  AND status = 'submitted';
```

Chỉ khi statement sửa đúng hàng mới tiếp tục ghi `grades` trong **cùng transaction**, và tất cả đường chuyển trạng thái phải tuân thủ version/transition policy. Nếu affected rows bằng 0, có thể submission đã được chấm/chấm lại, không tồn tại hoặc version stale.

### 41.3. Nếu chấm xong nhưng thông báo điểm thất bại

Không giữ transaction DB mở trong lúc gọi dịch vụ email bên ngoài. Thay vào đó có thể commit **grade + outbox event** trong cùng transaction, sau đó relay xử lý event; consumer cần idempotency để tránh gửi thông báo trùng không mong muốn.

### 41.4. Lớp học còn một chỗ và hai request nộp đồng thời

Việc ghi **bài nộp** và **đăng ký vào lớp** là hai bất biến khác nhau. Không dùng một lời khuyên “SERIALIZABLE cho mọi thứ” để bỏ qua việc mô hình hóa:

- Trạng thái bài nộp nào được phép chuyển đổi.
- Một học viên có bao nhiêu lần nộp.
- Có bao nhiêu chỗ được xác nhận trong lớp.
- Khi timeout, client xác định request cũ đã commit hay chưa.
- Một event có thể được xử lý lại mấy lần.

### 41.5. Một pipeline có những mức nhất quán khác nhau

```mermaid
flowchart LR
    API["API nhận bài"] --> DB["DB: submission transaction"]
    DB --> OUT["Outbox event"]
    OUT --> WORK["Worker chấm bài"]
    WORK --> GRADE["DB: grade transaction"]
    GRADE --> READ["API đọc điểm"]
    GRADE --> CACHE["Cache/read model cập nhật sau"]
```

**DB transaction** cần giữ bất biến local; **outbox** liên kết commit với ý định xử lý; **worker** chống replay; **cache/read model** có thể trễ và cần nói rõ freshness. Không một isolation level duy nhất tự giải quyết hết sơ đồ.

### 41.6. SLO và độ đúng

Một hệ thống đúng có thể cần:

- Không có hai grade hiện hành cho cùng submission.
- Không bỏ sót submission đã được ACK.
- Không cho trạng thái chuyển ngược trái policy.
- Có thể retry worker sau crash mà không chấm/ghi đè sai.
- Trả về “đang xử lý” khi chưa có grade thay vì tự báo điểm 0.
- Cho phép người học nhìn đúng grade đã commit, đồng thời công bố khả năng cache trễ nếu có.

**Điểm cuối cùng:** concurrency control phải bảo vệ **đúng bất biến nghiệp vụ**, không chỉ làm cho transaction không lỗi.

## 42. So sánh ba chiến lược chống xung đột

| Tiêu chí | Cập nhật có điều kiện | Khóa bi quan | Khóa lạc quan/version |
| --- | --- | --- | --- |
| Ý tưởng | Kiểm tra + ghi bằng một statement | Giữ khóa để tránh người khác sửa đồng thời | Kiểm tra dữ liệu/version còn như lúc đọc |
| Hợp với | Bộ đếm, số dư, tồn kho, state transition | Quy trình nhiều bước có conflict đáng kể | Form chỉnh sửa, update ít xung đột |
| Khi conflict | 0 hàng/constraint hoặc lỗi | Chờ khóa/timeout/deadlock | 0 hàng/stale version |
| Điểm mạnh | Ngắn gọn, thường ít round-trip | Dễ bảo vệ nhiều bước nếu khóa đúng phạm vi | Ít giữ khóa lâu khi người dùng sửa nội dung |
| Rủi ro | Điều kiện không bao phủ invariant | Khóa dài, thứ tự khóa, contention | Retry/merge phức tạp; không bảo vệ mọi invariant xuyên hàng |
| Cần bổ sung | Schema constraints, transaction nếu nhiều statement | Tất cả code path tham gia quy ước | Version, affected rows, xử lý xung đột |

### 42.1. Không phải ba lựa chọn loại trừ nhau

Một transaction có thể dùng **SERIALIZABLE**, đồng thời có **UNIQUE constraint**, **UPDATE ... WHERE** và **version column**. Việc kết hợp có thể rất hợp lý, miễn các lớp bảo vệ có mục tiêu rõ ràng và không tăng complexity vô ích.

### 42.2. Đặt câu hỏi theo bất biến

- **Cùng một hàng?** Cân nhắc atomic update, row lock hoặc OCC.
- **Cùng một khóa nghiệp vụ?** Unique/index + transaction.
- **Bất biến trên nhiều hàng?** Serializable, khóa điểm chung hoặc schema model bảo vệ predicate.
- **Cùng một request bị gửi lại?** Idempotency key.
- **Đã commit DB nhưng chưa phát event?** Outbox.
- **Đọc từ replica/cached state?** Consistency/freshness contract.

### 42.3. Đo hiệu năng sau khi chứng minh tính đúng

Trước khi hạ isolation hoặc bỏ row lock để tăng throughput, cần có **các phép thử cạnh tranh và invariant**. Một bản benchmark nhanh nhưng đếm enrollment sai hoặc trả ACK giả không có giá trị như một tối ưu hoàn chỉnh.

## 43. Bài tập vận dụng có lời giải

### Bài 1 — Phân biệt transaction và statement

**Đề:** Hai câu `SELECT` rồi `UPDATE` chạy trong chế độ autocommit. Có chắc chúng là một transaction logic không?

**Lời giải:** **Không.** Chế độ autocommit thường làm mỗi statement là một transaction độc lập theo driver/DB. Transaction boundary phải được khai báo và xác minh. Ngay cả khi cùng transaction, vẫn cần isolation hoặc atomic statement bảo vệ read–modify–write.

### Bài 2 — Đọc–sửa–ghi bị mất cập nhật

**Đề:** `counter=5`; T1 và T2 cùng đọc 5 rồi ghi 6. Kết quả cuối là bao nhiêu và sai ở đâu nếu mỗi request định tăng một?

**Lời giải:** Có thể là **6 thay vì 7** ở lịch cho phép hai ghi; đây là **lost update**. Dùng `UPDATE counter=counter+1` trong DB với cơ chế write concurrency phù hợp hoặc version/CAS.

### Bài 3 — Dirty read

**Đề:** T1 cập nhật điểm từ 60 lên 90 nhưng chưa commit. T2 đọc 90 rồi T1 rollback. T2 đã gặp bất thường nào?

**Lời giải:** **Dirty read** vì T2 đọc trạng thái **chưa commit** của T1.

### Bài 4 — Non-repeatable read

**Đề:** T1 đọc `price=100`; T2 commit `price=110`; T1 đọc lại thấy 110 trong cùng transaction. Đó là gì?

**Lời giải:** **Non-repeatable read** theo mô hình thông thường: cùng hàng, hai giá trị committed khác nhau ở hai thời điểm đọc.

### Bài 5 — Phantom

**Đề:** T1 đếm 12 enrollment active; T2 INSERT một enrollment active và commit; T1 đếm lại thấy 13. Vì sao gọi là phantom?

**Lời giải:** Tập hàng thỏa predicate thay đổi vì **một hàng mới xuất hiện**, không chỉ giá trị của một hàng cũ.

### Bài 6 — Read skew

**Đề:** Tổng A+B luôn 100 tại mỗi trạng thái committed; T1 chuyển tiền và commit giữa hai lần T2 đọc A, B. T2 tính ra 110. Có chứng minh DB đã từng commit trạng thái tổng 110 không?

**Lời giải:** **Không.** T2 đã ghép hai bản chụp khác thời điểm ở READ COMMITTED; đây là read skew.

### Bài 7 — Write skew

**Đề:** Hai bác sĩ đọc cùng snapshot “có hai người trực”, mỗi người sửa hàng của mình thành nghỉ. Cả hai commit và không còn ai trực. Tên anomaly?

**Lời giải:** **Write skew**: cả hai ghi hai hàng khác nhau nhưng cùng phá bất biến xuyên tập, có thể xảy ra dưới snapshot isolation.

### Bài 8 — Tại sao MVCC không đủ?

**Đề:** DB dùng MVCC và transaction đọc một snapshot ổn định. Có chứng minh mọi lịch đều serializable không?

**Lời giải:** Không. **MVCC là cơ chế**, snapshot isolation có thể cho **write skew**. Cần xem isolation level thực, SSI, locks và constraints.

### Bài 9 — SQL standard levels

**Đề:** Trong bảng hiện tượng cổ điển, mức thấp nhất cấm dirty read là mức nào?

**Lời giải:** **READ COMMITTED**. Nhưng triển khai có thể mạnh hơn; PostgreSQL đọc `READ UNCOMMITTED` như READ COMMITTED.

### Bài 10 — PostgreSQL READ UNCOMMITTED

**Đề:** Đổi PostgreSQL sang `READ UNCOMMITTED` có chắc xem được dữ liệu chưa commit của transaction khác không?

**Lời giải:** **Không.** PostgreSQL xử lý mức này như **READ COMMITTED**, không tạo dirty read theo tên level.

### Bài 11 — READ COMMITTED và hai truy vấn

**Đề:** T1 ở PostgreSQL READ COMMITTED chạy hai `SELECT` trong một transaction; T2 commit ở giữa. Vì sao kết quả có thể khác?

**Lời giải:** PostgreSQL dùng snapshot theo **mỗi statement** cho đọc thông thường ở READ COMMITTED, nên T1 có thể nhìn hai ảnh committed khác nhau.

### Bài 12 — PostgreSQL REPEATABLE READ

**Đề:** Có thể kết luận PostgreSQL REPEATABLE READ vẫn cho phantom read đơn giản như bảng chuẩn SQL cổ điển không?

**Lời giải:** Không. PostgreSQL RR dùng **transaction-level snapshot**, nên truy vấn lặp thông thường không thấy phantom kiểu insert committed mới vào snapshot đó. Nhưng **write skew có thể xảy ra**.

### Bài 13 — SERIALIZABLE

**Đề:** Serializable có nghĩa engine phải thực thi T1 xong mới được bắt đầu T2 không?

**Lời giải:** **Không.** Có thể đan xen/chạy đồng thời nhưng kết quả committed phải tương đương một thứ tự tuần tự hợp lệ theo mô hình. DB có thể chờ hoặc abort để bảo vệ.

### Bài 14 — Conflict graph

**Đề:** Có cạnh `T1→T2` do một read/write conflict trên x và `T2→T1` do conflict trên y. Lịch có conflict-serializable không?

**Lời giải:** **Không**, vì precedence graph có chu trình `T1↔T2`.

### Bài 15 — Predicate và hàng mới

**Đề:** `SELECT ... FOR UPDATE` chỉ khóa các hàng enrollment hiện có. Có bảo đảm một transaction khác không thể INSERT enrollment mới cho cùng course trên mọi DB?

**Lời giải:** **Không.** Tùy predicate/range/gap locking, engine và isolation. Có thể cần khóa hàng course, serializable hoặc thiết kế invariant khác.

### Bài 16 — Atomic update

**Đề:** Tồn kho `quantity=1`, hai order cùng mua 1. Vì sao `UPDATE ... SET quantity=quantity-1 WHERE quantity>=1` tốt hơn SELECT trước?

**Lời giải:** Điều kiện và phép trừ được **thực hiện cùng statement**, DB có thể đồng bộ xung đột ghi trên hàng. Chỉ một order có thể giảm từ 1 xuống 0; order còn lại cập nhật 0 hàng theo semantics phù hợp, không vượt tồn kho.

### Bài 17 — Affected rows

**Đề:** Một câu `UPDATE ... WHERE version=7` trả 0 hàng. Ứng dụng có nên ghi “đã lưu thành công”?

**Lời giải:** Không. Có thể bản ghi đã đổi, không tồn tại hoặc điều kiện không còn đúng. Cần **đọc lại/xử lý conflict**.

### Bài 18 — Version column

**Đề:** Hai client cùng đọc version 3, A cập nhật lên 4; B vẫn gửi `WHERE version=3`. Chuyện gì xảy ra?

**Lời giải:** B không nên cập nhật bản stale; trong mô hình CAS, B **sửa 0 hàng**, cần báo conflict hoặc merge.

### Bài 19 — Version trên từng hàng và invariant tổng

**Đề:** Mỗi bác sĩ có version riêng, hai bác sĩ sửa hai hàng khác nhau. Có đủ ngăn cùng nghỉ không?

**Lời giải:** Không. Có thể write skew vì **không tranh cùng version row**; cần bảo vệ bất biến chung.

### Bài 20 — UNIQUE constraint

**Đề:** Tại sao `SELECT 1 FROM enrollments WHERE course=? AND student=?` rồi INSERT nếu không thấy là chưa đủ?

**Lời giải:** Hai transaction có thể cùng đọc “chưa tồn tại” rồi cùng INSERT. **UNIQUE constraint** trên cặp khóa là hàng rào thực thi ở DB; vẫn cần xử lý lỗi.

### Bài 21 — CHECK constraint

**Đề:** `CHECK(enrolled <= capacity)` có bảo đảm `enrolled=COUNT(enrollments)` không?

**Lời giải:** Không. CHECK tại hàng không chứng minh bất biến **xuyên bảng**, cần transaction/thiết kế khác.

### Bài 22 — Enrollment một chỗ

**Đề:** Trong transaction, UPDATE tăng `enrolled` từ 29 lên 30 rồi INSERT enrollment vi phạm UNIQUE. Phải làm gì?

**Lời giải:** **ROLLBACK toàn transaction** để không giữ bộ đếm đã tăng. Không commit UPDATE rồi báo INSERT lỗi riêng rẽ.

### Bài 23 — Chuyển tiền nhiều hàng

**Đề:** Vì sao trừ tài khoản A và cộng B phải trong cùng transaction nếu ở cùng database?

**Lời giải:** Để tránh tình huống trừ A đã commit nhưng hệ thống crash trước cộng B; **atomicity** bảo vệ hai thay đổi như một đơn vị.

### Bài 24 — Deadlock

**Đề:** T1 giữ lock A đợi B; T2 giữ B đợi A. Lỗi gì và cần xử lý thế nào?

**Lời giải:** **Deadlock**. DB có thể abort một transaction; ứng dụng xử lý lỗi, retry toàn transaction có budget, và giảm rủi ro bằng quy tắc **thứ tự khóa nhất quán**.

### Bài 25 — PostgreSQL 40001

**Đề:** PostgreSQL trả SQLSTATE `40001` khi transaction SERIALIZABLE commit. Có thể retry chỉ `COMMIT` mà giữ dữ liệu đã đọc không?

**Lời giải:** Không. Cần **thực thi lại toàn transaction** với snapshot/điều kiện mới, theo retry budget. Không dùng stale decision.

### Bài 26 — Unique violation

**Đề:** PostgreSQL trả SQLSTATE `23505` với cặp student-course đã có. Có nên retry vô hạn?

**Lời giải:** Không. Đây thường là **xung đột nghiệp vụ**, cần tra cứu kết quả và trả trạng thái “đã đăng ký”/conflict phù hợp, không gây retry storm.

### Bài 27 — Timeout sau COMMIT

**Đề:** DB commit tạo enrollment nhưng response bị mất. Client timeout. Có thể kết luận enrollment chưa tồn tại?

**Lời giải:** **Không.** Trạng thái commit có thể **không rõ với client**. Cần request ID/idempotency và tra cứu thay vì blind retry.

### Bài 28 — Outbox

**Đề:** Relay publish event thành công nhưng crash trước đánh dấu đã publish. Event có thể xuất hiện hai lần không?

**Lời giải:** **Có**. Outbox bảo toàn ý định phát, không tự loại bỏ mọi duplicate. Consumer cần idempotency/dedup.

### Bài 29 — SQLite writers

**Đề:** SQLite WAL có cho hai writer ghi cùng một database file thật sự đồng thời không?

**Lời giải:** **Không theo mô hình writers thông dụng**; WAL tăng khả năng reader–writer concurrency, vẫn thường một writer tại một thời điểm. Worker ghi cần timeout/retry và transaction boundary phù hợp.

### Bài 30 — SQLite BEGIN IMMEDIATE

**Đề:** Vì sao `BEGIN IMMEDIATE` hữu ích khi transaction biết chắc sẽ ghi?

**Lời giải:** Nó cố lấy quyền bắt đầu transaction ghi sớm, khiến contention được xử lý sớm hơn thay vì đọc rồi gặp lỗi khi nâng sang writer. Không dùng vô điều kiện cho mọi read-only transaction.

### Bài 31 — Read replica

**Đề:** Primary commit điểm 90 nhưng API đọc từ replica thấy 70 trong vài giây. Đó có phải dirty read không?

**Lời giải:** Không nhất thiết. Đây có thể là **replication lag/stale read**. Cần read-your-writes policy hoặc đọc primary khi cần.

### Bài 32 — ETag và lost update

**Đề:** Backend so `If-Match: "v7"` trong RAM rồi UPDATE không có version condition. Có còn race không?

**Lời giải:** **Có.** Transaction khác có thể đổi version sau check. Phải gắn `WHERE version=7` vào atomic update hoặc transaction bảo vệ tương đương.

### Bài 33 — Lock contention

**Đề:** Thêm 100 worker nhưng mọi transaction đều `FOR UPDATE` một hàng course. Có chắc throughput tăng 100 lần?

**Lời giải:** Không. Hàng course là **điểm tuần tự hóa**; tăng worker có thể chỉ làm queue/lock wait dài, tăng latency và rủi ro timeout.

### Bài 34 — Kiểm thử concurrency

**Đề:** Chạy một test bình thường 1.000 lần không thấy lost update. Có chứng minh hệ thống serializable không?

**Lời giải:** **Không.** Nhiều lịch nguy hiểm có thể chưa xảy ra. Cần kiểm thử lịch đan xen/barrier, phân tích mô hình và dùng cơ chế DB bảo đảm đúng theo hợp đồng.

### Bài 35 — Tính đúng theo kết quả trả cho người dùng

**Đề:** Hai request cùng được trả “đăng ký thành công”, nhưng DB chỉ có một enrollment và counter=1. Vì sao không thể gọi hệ thống đúng?

**Lời giải:** **Một phản hồi thành công sai** đã được gửi. Bất biến cần bao gồm cả **mối quan hệ giữa ACK và dữ liệu đã commit**, không chỉ con số cuối cùng trong bảng.

## 44. Những hiểu nhầm và phản mẫu thường gặp

| Hiểu nhầm / phản mẫu | Nguy cơ | Cách hiểu và sửa |
| --- | --- | --- |
| “Có BEGIN thì không thể lost update” | Isolation yếu và read–modify–write stale | Dùng atomic update, lock/CAS hoặc SERIALIZABLE phù hợp |
| “Transaction luôn chạy theo thứ tự tuần tự” | DB đan xen để tăng throughput | Phân biệt serial schedule và serializable outcome |
| “READ COMMITTED có cùng snapshot cả transaction” | Hai câu SELECT thấy hai phiên bản khác nhau | Xem statement snapshot và loại câu lệnh của DB |
| “READ UNCOMMITTED của PostgreSQL đọc bẩn” | PostgreSQL thực thi như READ COMMITTED | Đọc tài liệu engine, không dựa vào tên |
| “REPEATABLE READ của mọi DB giống nhau” | PG snapshot khác InnoDB consistent/locking reads | Xác định DBMS, phiên bản, mode |
| “Snapshot isolation = SERIALIZABLE” | Write skew phá bất biến xuyên hàng | SSI/SERIALIZABLE hoặc khóa/constraint đúng |
| “MVCC làm DB không bao giờ chờ lock” | Writer vẫn tranh khóa, schema lock tồn tại | Phân tích write conflict và long snapshot |
| “FOR UPDATE mọi hàng hiện có ngăn insert mới” | Phantom/predicate không được khóa đầy đủ | Range/predicate/serializable hoặc khóa hàng cha |
| “Không có dirty read thì không có anomaly” | Non-repeatable, phantom, skew vẫn có thể xảy ra | Xem từng bất biến và mức cô lập |
| “Một unique SELECT trước INSERT đủ chống trùng” | Check-then-insert race | UNIQUE constraint trong DB |
| “Version check ở API trước khi ghi là đủ” | TOCTOU giữa check và UPDATE | Atomic `UPDATE WHERE version=...` |
| “OCC trên mỗi hàng bảo vệ mọi quy tắc xuyên hàng” | Write skew giữa hai hàng | Bảo vệ invariant chung |
| “Lock càng rộng càng an toàn và luôn tốt” | Contention/throughput thấp | Khóa phạm vi vừa đủ, đo bottleneck |
| “Bỏ lock giúp nhanh hơn nên chấp nhận” | Có thể race và ghi sai | Tối ưu thiết kế, không bỏ tính đúng |
| “Deadlock nghĩa là dữ liệu hỏng” | DB abort có thể bảo vệ tính đúng | Retry toàn transaction đúng policy |
| “Mọi lỗi có thể retry vô hạn” | Lỗi nghiệp vụ/quyền và retry storm | Phân loại SQLSTATE, budget, backoff |
| “SQLSTATE 40001 chỉ retry câu lỗi” | Dùng dữ liệu đã đọc ở snapshot lỗi | Đọc/tính/ghi lại toàn transaction |
| “UNIQUE conflict luôn là lỗi hạ tầng” | Có thể request trùng hợp lệ | Trả trạng thái nghiệp vụ theo contract |
| “Timeout = DB chưa commit” | Response có thể mất sau commit | Idempotency/request ID và tra cứu |
| “SERIALIZABLE làm email tự rollback” | Side effect ngoài DB không nằm trong transaction | Outbox/reconciliation |
| “Outbox bảo đảm không bao giờ có duplicate” | Relay publish rồi crash trước ack | Consumer cần idempotency |
| “Đọc replica sau commit luôn thấy dữ liệu mới” | Replication lag | Read-your-writes/session consistency |
| “SQLite WAL có nhiều writer song song” | Vẫn thường một writer cho DB file | WAL giúp reader–writer, quản lý write contention |
| “Tăng connection pool chữa mọi truy vấn chậm” | Chỉ tăng contention và tail latency | Query/index/transaction/lock profiling |
| “Không có exception nghĩa là đã đúng” | ACK sai, lost update có thể không lỗi | Kiểm invariant và history |
| “Một lần test thành công chứng minh thread-safe” | Lịch race hiếm không xuất hiện | Barrier/test hooks và kiểm thử hệ thống |

## 45. Checklist thiết kế cập nhật đồng thời

Trước khi đưa một chức năng ghi dữ liệu vào production, tự trả lời:

1. **Bất biến nghiệp vụ:** luôn phải giữ điều gì sau các transaction committed?
2. **Đơn vị commit:** một thao tác logic gồm bao nhiêu câu SQL/bảng?
3. **Phạm vi lưu trữ:** một database, nhiều database, broker, cache hay filesystem?
4. **Idempotency:** một yêu cầu có thể được gửi lại sau timeout hoặc restart không?
5. **Phụ thuộc dữ liệu:** có bước đọc–quyết định–ghi trên giá trị có thể đổi không?
6. **Các hàng tranh chấp:** các transaction ghi cùng hàng hay các hàng khác cùng phá invariant?
7. **Predicate:** có truy vấn “không tồn tại”, “còn ít nhất một”, “có dưới N hàng”?
8. **Unique constraint:** có một khóa nghiệp vụ cần chống trùng ở DB?
9. **CHECK/FK:** ràng buộc nào DB có thể thực thi trực tiếp?
10. **Isolation:** level nào đang được cấu hình **thực sự** trên connection?
11. **DBMS:** PostgreSQL/MySQL/SQLite hoặc DB khác có semantics level và lock gì?
12. **Snapshot:** câu đọc dùng snapshot statement, transaction hay current read?
13. **Atomic update:** có thể đổi `SELECT + UPDATE` thành một `UPDATE ... WHERE` không?
14. **OCC:** có version, affected rows và chính sách merge/conflict không?
15. **Pessimistic lock:** khóa đủ đúng phạm vi, thời gian đủ ngắn không?
16. **Lock ordering:** mọi đường cập nhật có lấy khóa theo thứ tự nhất quán?
17. **Deadlock:** có handler retry toàn transaction với deadline/budget?
18. **Serialization failure:** SQLSTATE/exception nào được phép retry?
19. **Commit uncertainty:** nếu mất kết nối khi COMMIT, làm sao xác minh outcome?
20. **Side effects:** email, queue, HTTP call có cần outbox/idempotency không?
21. **Read replica:** API cần read-your-writes hay chấp nhận stale read?
22. **Cache:** có invalidation/versioning và công bố freshness phù hợp không?
23. **Connection pool:** có giới hạn số connection và queue/busy policy?
24. **Long transactions:** có giữ lock/snapshot khi chờ người dùng hoặc mạng không?
25. **Metrics:** lock waits, deadlocks, retries, 40001, pool wait và latency được theo dõi?
26. **Test lịch đan xen:** có ép lịch lost update/write skew/duplicate có chủ đích?
27. **Đúng outcome:** response thành công có tương ứng đúng trạng thái committed?
28. **Khôi phục:** restart có mất job đã ACK hoặc phát lại thao tác trùng?
29. **Phân quyền:** các đường ghi từ admin/batch/worker có cùng invariant không?
30. **Tối ưu:** sau khi đạt tính đúng, đã đo throughput và p95/p99 latency?

### Bảng ghi nhớ nhanh

| Thuật ngữ | Ý chính |
| --- | --- |
| **Transaction** | Nhóm các thay đổi DB theo ranh giới commit/rollback |
| **Schedule** | Lịch thực thi các thao tác của nhiều transaction |
| **Serial** | Các transaction chạy lần lượt, không xen kẽ |
| **Serializable** | Tương đương một thứ tự chạy tuần tự theo hợp đồng |
| **Lost update** | Một cập nhật bị ghi đè bằng dữ liệu cũ |
| **Dirty read** | Đọc dữ liệu của transaction chưa commit |
| **Non-repeatable read** | Đọc cùng hàng thấy phiên bản committed khác |
| **Phantom read** | Tập các hàng thỏa predicate thay đổi |
| **Read skew** | Ghép các giá trị từ snapshot khác thời điểm |
| **Write skew** | Cập nhật các hàng khác nhau gây phá bất biến chung |
| **MVCC** | Cơ chế giữ/quản lý nhiều phiên bản dữ liệu |
| **Snapshot isolation** | Đọc snapshot nhất quán, điều phối write conflict theo policy; chưa đủ serializable |
| **Row lock / FOR UPDATE** | Khóa đối tượng dữ liệu để phối hợp ghi nhiều bước |
| **OCC / version check** | Chỉ ghi khi phiên bản vẫn khớp bản đã đọc |
| **Conditional update** | Kiểm tra điều kiện và cập nhật trong một statement |
| **Unique constraint** | Bảo vệ tính duy nhất của khóa theo DB |
| **Deadlock** | Chu trình transaction chờ khóa của nhau |
| **Serialization failure** | DB abort để ngăn lịch committed không hợp lệ |
| **Idempotency key** | Nhận diện một yêu cầu logic qua các lần gửi lại |
| **Transactional outbox** | Lưu ý định phát event cùng transaction DB |
| **Replication lag** | Bản sao đọc có thể chậm hơn primary đã commit |

## 46. Kết luận

**Cập nhật đồng thời** không chỉ là nhiều câu SQL được gửi cùng lúc, mà là bài toán bảo toàn **bất biến dữ liệu dưới mọi lịch giao dịch được phép**. Các bất thường như **lost update, dirty read, non-repeatable read, phantom, read skew và write skew** cho thấy một giao dịch nhìn riêng lẻ hợp lý vẫn có thể dẫn tới trạng thái sai khi đan xen với giao dịch khác. Việc phân tích bắt đầu từ lịch đọc/ghi, xác định **đối tượng xung đột và những predicate xuyên hàng**, rồi mới chọn giải pháp.

**Mức cô lập** quy định những hành vi đồng thời được phép. READ COMMITTED thường cung cấp góc nhìn dữ liệu đã commit theo statement; REPEATABLE READ và snapshot isolation mang lại ảnh đọc ổn định hơn nhưng **không nhất thiết ngăn write skew**; SERIALIZABLE hướng tới kết quả tương đương một lịch tuần tự và có thể phải **abort/retry** một số transaction. Tên level chỉ là điểm khởi đầu: **PostgreSQL, MySQL/InnoDB, SQLite và các hệ phân tán có cách triển khai khác nhau**, nên quyết định phải dựa vào hợp đồng của hệ thống thực.

Để thiết kế đáng tin cậy, hãy **đặc tả bất biến, dùng constraint trong DB, đặt transaction boundary đúng, cập nhật có điều kiện, sử dụng lock hoặc version check khi cần, xử lý deadlock/serialization failure bằng retry toàn transaction có giới hạn**. Sau đó bổ sung **idempotency cho timeout, outbox cho sự kiện ngoài DB và chính sách nhất quán khi đọc replica/cache**. Không đánh đổi tính đúng lấy throughput bằng cách hạ isolation hoặc bỏ khóa mà chưa có bằng chứng.

Trong hệ thống học tập, những nguyên tắc này giúp bảo đảm **mỗi chỗ học được phân phối đúng, mỗi bài nộp được ghi nhận đúng và mỗi kết quả chấm được cập nhật nhất quán**, kể cả khi nhiều worker, request và người dùng cùng hoạt động. **Một hệ thống dữ liệu bền vững không chỉ lưu được các thay đổi, mà còn phải quyết định đúng những thay đổi nào được phép cùng tồn tại.**
