# Mức cô lập và các bất thường khi giao dịch chạy đồng thời

Một cơ sở dữ liệu thường phục vụ nhiều người dùng và nhiều tiến trình cùng lúc. Hai giao dịch có thể đọc cùng một hàng, cập nhật các hàng liên quan hoặc kiểm tra cùng một điều kiện nghiệp vụ. Nếu hệ quản trị không điều phối đúng, một giao dịch có thể nhìn thấy dữ liệu chưa hoàn tất, ghi đè thay đổi của giao dịch khác hoặc tạo ra trạng thái vi phạm quy tắc nghiệp vụ.

**Mức cô lập (isolation level)** xác định một giao dịch có thể quan sát những thay đổi đồng thời nào và hệ quản trị phải ngăn chặn những bất thường nào. Các mức phổ biến gồm Read Uncommitted, Read Committed, Repeatable Read và Serializable. Bên cạnh ba hiện tượng cổ điển dirty read, non-repeatable read và phantom read, hệ thống còn có thể gặp lost update, read skew và write skew.

Bài này thuộc chương **Hệ quản trị dữ liệu** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ đọc lịch xen kẽ của các giao dịch, nhận diện các bất thường, phân biệt khóa với MVCC, hiểu phạm vi bảo đảm của từng isolation level và lựa chọn cách bảo vệ invariant bằng transaction, khóa, constraint hoặc kiểm soát phiên bản.

## 1. Vì sao cần cô lập giao dịch?

Một transaction gom nhiều thao tác dữ liệu thành một đơn vị logic. Ví dụ chuyển 100.000 đồng từ tài khoản A sang B gồm hai thao tác:

1. Trừ 100.000 đồng khỏi A.
2. Cộng 100.000 đồng vào B.

Nếu chỉ một thao tác thành công, tổng số tiền có thể sai. Transaction giúp hai thay đổi cùng commit hoặc cùng rollback. Nhưng khi nhiều transaction chạy đồng thời, hệ quản trị còn phải kiểm soát cách chúng đọc và ghi dữ liệu của nhau.

~~~mermaid
flowchart LR
    T1["Transaction A: trừ tiền"] --> DB["Database"]
    T2["Transaction B: đọc số dư"] --> DB
    T3["Transaction C: cộng tiền"] --> DB
    DB --> RESULT["Trạng thái quan sát được"]
~~~

Nếu hệ thống chỉ thực thi từng transaction nối tiếp, kết quả dễ suy luận nhưng khả năng sử dụng tài nguyên thấp. Cơ chế concurrency control cho phép các thao tác chồng lấp trong khi vẫn bảo vệ những quy tắc nhất quán mà isolation level yêu cầu.

## 2. Transaction, commit và lịch thực thi

Một transaction có thể gồm nhiều câu lệnh SQL. Ví dụ:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 'B';

COMMIT;
~~~

COMMIT làm cho thay đổi của transaction trở thành thay đổi đã xác nhận theo cơ chế của hệ quản trị. ROLLBACK hủy các thay đổi chưa commit của transaction.

Khi nhiều transaction cùng chạy, các thao tác tạo thành một **lịch thực thi (schedule)**. Một lịch có thể xen kẽ:

~~~text
T1: READ(A) -------- WRITE(A) -------- COMMIT
T2:       READ(A) -------- WRITE(B) -------- COMMIT
~~~

Không phải mọi cách xen kẽ đều an toàn. Hệ quản trị cần quyết định transaction nào được đọc phiên bản nào, thao tác nào phải chờ, hoặc transaction nào phải bị hủy để bảo đảm mức cô lập.

## 3. Ba hiện tượng cổ điển

SQL mô tả các mức cô lập qua một số hiện tượng mà giao dịch có thể gặp. Ba hiện tượng thường được học đầu tiên là dirty read, non-repeatable read và phantom read.

### Dirty read — đọc dữ liệu chưa commit

Dirty read xảy ra khi transaction đọc một thay đổi của transaction khác trước khi thay đổi đó được commit.

Ví dụ số dư ban đầu của A là 500:

~~~text
T1: BEGIN
T1: UPDATE accounts SET balance = 0 WHERE id = 'A'

T2: BEGIN
T2: SELECT balance FROM accounts WHERE id = 'A'  -> 0

T1: ROLLBACK
T2: tiếp tục tính toán dựa trên số dư 0
~~~

T2 đã đọc giá trị 0, nhưng T1 rollback nên giá trị đó chưa từng trở thành dữ liệu đã commit. T2 có thể đưa ra quyết định dựa trên một thay đổi bị hủy.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: UPDATE A = 0 (chưa commit)
    T2->>DB: SELECT A
    DB-->>T2: 0 (dirty value)
    T1->>DB: ROLLBACK
    Note over T2: Đã đọc dữ liệu bị hủy
~~~

Read Uncommitted có thể cho phép dirty read theo định nghĩa chuẩn. Nhiều hệ quản trị thực tế không triển khai dirty read ngay cả khi client chọn mức này; ví dụ PostgreSQL coi Read Uncommitted như Read Committed.

### Non-repeatable read — đọc lại cùng hàng nhưng thấy giá trị khác

Non-repeatable read xảy ra khi một transaction đọc cùng một hàng hai lần nhưng giữa hai lần đọc, transaction khác cập nhật và commit hàng đó.

~~~text
T1: BEGIN
T1: SELECT status FROM orders WHERE id = 42  -> 'PENDING'

T2: BEGIN
T2: UPDATE orders SET status = 'PAID' WHERE id = 42
T2: COMMIT

T1: SELECT status FROM orders WHERE id = 42  -> 'PAID'
T1: COMMIT
~~~

T1 không nhận được cùng một giá trị ở hai lần đọc. Nếu T1 tính toán dựa trên trạng thái PENDING ở lần đầu và PAID ở lần sau, logic có thể khó dự đoán.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: SELECT order 42
    DB-->>T1: PENDING
    T2->>DB: UPDATE order 42 = PAID
    T2->>DB: COMMIT
    T1->>DB: SELECT order 42 lần nữa
    DB-->>T1: PAID
~~~

Read Committed thường ngăn dirty read nhưng cho phép non-repeatable read: mỗi câu SELECT có thể nhìn thấy snapshot mới hơn khi transaction khác commit.

### Phantom read — tập hàng thỏa điều kiện thay đổi

Phantom read xảy ra khi transaction chạy lại một truy vấn theo điều kiện và nhận được một tập hàng khác vì transaction khác đã chèn, xóa hoặc sửa hàng làm thay đổi việc thỏa điều kiện.

~~~text
T1: BEGIN
T1: SELECT COUNT(*) FROM tickets WHERE status = 'OPEN'  -> 5

T2: BEGIN
T2: INSERT INTO tickets(id, status) VALUES (99, 'OPEN')
T2: COMMIT

T1: SELECT COUNT(*) FROM tickets WHERE status = 'OPEN'  -> 6
T1: COMMIT
~~~

Ở đây, hàng mới có id 99 là một “phantom” đối với điều kiện status = 'OPEN'. Phantom không chỉ là hàng được chèn; một hàng cũ được cập nhật để bắt đầu hoặc ngừng thỏa điều kiện cũng có thể làm tập kết quả thay đổi.

~~~mermaid
flowchart TD
    Q1["T1 truy vấn status = OPEN"] --> FIVE["Tập kết quả: 5 hàng"]
    T2["T2 thêm một hàng OPEN và commit"] --> DB["Database"]
    DB --> Q2["T1 chạy lại cùng điều kiện"]
    Q2 --> SIX["Tập kết quả: 6 hàng"]
~~~

Phantom read nói về thay đổi của **tập hàng thỏa predicate**, khác với non-repeatable read vốn tập trung vào cùng một hàng đã đọc trước đó.

## 4. Lost update — cập nhật của một transaction bị ghi đè

Lost update xảy ra khi hai transaction cùng đọc một giá trị cũ, tính toán riêng rồi ghi lại kết quả; một lần ghi có thể ghi đè kết quả của lần kia.

Giả sử số lượng tồn kho ban đầu là 10. Hai giao dịch cùng muốn trừ một sản phẩm:

~~~text
T1: SELECT quantity -> 10
T2: SELECT quantity -> 10
T1: UPDATE inventory SET quantity = 9
T1: COMMIT
T2: UPDATE inventory SET quantity = 9
T2: COMMIT
~~~

Kết quả cuối là 9, trong khi hai đơn hàng đã lấy một sản phẩm thì kết quả mong đợi là 8. Cập nhật của T2 đã ghi lại giá trị dựa trên bản đọc cũ và làm mất hiệu ứng của T1.

Một cách tránh lỗi này là dùng phép cập nhật nguyên tử trong database:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 7
  AND quantity > 0;
~~~

Database điều phối cập nhật trên cùng hàng. Ứng dụng phải kiểm tra số hàng bị ảnh hưởng: nếu bằng 0, sản phẩm có thể không tồn tại hoặc không còn đủ hàng. Cách này tránh mẫu đọc rồi ghi lại một giá trị tuyệt đối đã cũ.

Một lựa chọn khác là optimistic concurrency control với cột version:

~~~sql
UPDATE inventory
SET quantity = 9,
    version = version + 1
WHERE product_id = 7
  AND version = 12;
~~~

Nếu không hàng nào được cập nhật, version đã thay đổi; ứng dụng đọc lại và quyết định thử lại hoặc báo xung đột. Mức cô lập và cách DB xử lý concurrent update vẫn cần được hiểu theo hệ quản trị cụ thể.

## 5. Read skew — đọc một trạng thái không nhất quán

Read skew xảy ra khi một transaction đọc các dữ liệu có liên quan ở những thời điểm khác nhau và kết hợp chúng thành một trạng thái chưa từng tồn tại cùng lúc.

Ví dụ hai tài khoản A và B có tổng 1.000. T1 chuyển 100 từ A sang B:

~~~text
Ban đầu: A = 500, B = 500

T2: đọc A -> 500
T1: trừ A 100, cộng B 100, COMMIT
T2: đọc B -> 600

T2 tính tổng = 500 + 600 = 1100
~~~

T2 đã đọc A trước khi chuyển tiền và B sau khi chuyển tiền. Tổng 1.100 không phải trạng thái nhất quán của hai tài khoản trong một snapshot duy nhất.

Read skew có thể xuất hiện ở Read Committed vì mỗi câu lệnh có thể quan sát một snapshot khác. Snapshot nhất quán cho toàn transaction giúp tránh dạng bất nhất này đối với các lần đọc trong cùng snapshot.

## 6. Write skew — hai transaction cùng giữ invariant cũ rồi cập nhật các hàng khác nhau

Write skew là bất thường tinh vi thường gặp dưới **snapshot isolation**. Hai transaction đọc cùng một snapshot, cùng kết luận một invariant vẫn được giữ, rồi ghi vào các hàng khác nhau. Vì chúng không ghi đè cùng một hàng, xung đột ghi trực tiếp có thể không xảy ra; nhưng kết quả kết hợp lại vi phạm invariant.

Ví dụ một nhóm có hai bác sĩ trực. Quy tắc nghiệp vụ là luôn phải có ít nhất một bác sĩ đang trực. Bảng on_call ban đầu:

| doctor_id | on_call |
|---|---|
| A | true |
| B | true |

Hai transaction đồng thời:

~~~text
T1: đọc số bác sĩ trực -> 2
T2: đọc số bác sĩ trực -> 2

T1: đặt bác sĩ A on_call = false
T2: đặt bác sĩ B on_call = false

T1: COMMIT
T2: COMMIT
~~~

Mỗi transaction đều thấy người còn lại vẫn trực nên cho rằng có thể tự tắt ca. Nhưng cả hai cùng commit sẽ khiến không còn ai trực.

~~~mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant DB as Database
    participant T2 as Transaction 2
    T1->>DB: Đọc A=true, B=true
    T2->>DB: Đọc A=true, B=true
    T1->>DB: UPDATE A=false
    T2->>DB: UPDATE B=false
    T1->>DB: COMMIT
    T2->>DB: COMMIT
    Note over DB: A=false và B=false — invariant bị vi phạm
~~~

Snapshot isolation giúp các lần đọc trong mỗi transaction nhất quán, nhưng không tự bảo đảm mọi lịch tương đương một thứ tự tuần tự. Write skew là lý do không nên coi Repeatable Read hoặc snapshot isolation ở mọi hệ quản trị là tương đương Serializable.

Có thể ngăn write skew bằng Serializable, khóa một hàng đại diện cho invariant, dùng constraint phù hợp hoặc thiết kế lại dữ liệu để các transaction tranh chấp trên cùng một tài nguyên khóa.

## 7. Serialization anomaly

Một lịch thực thi là **serializable** nếu kết quả của nó tương đương với một lịch trong đó các transaction chạy lần lượt theo một thứ tự nào đó, dù thao tác thực tế có thể xen kẽ.

Serialization anomaly là kết quả của lịch đồng thời không tương đương với bất kỳ thứ tự chạy tuần tự hợp lệ nào. Write skew là một ví dụ. Lost update và một số read/write anomaly khác cũng có thể tạo kết quả không thể giải thích bằng thứ tự tuần tự, tùy lịch và mức cô lập.

Serializable là mức cô lập mạnh nhất trong các mức SQL tiêu chuẩn. Hệ quản trị có thể đạt nó bằng khóa, phát hiện xung đột hoặc kết hợp các kỹ thuật. Một transaction có thể bị từ chối/rollback khi hệ quản trị phát hiện nguy cơ không thể tuần tự hóa; ứng dụng cần có chính sách retry toàn transaction.

## 8. Bảng so sánh các mức cô lập SQL

SQL định nghĩa bốn mức cô lập phổ biến thông qua các hiện tượng đọc. Bảng sau mô tả khả năng được phép theo định nghĩa chuẩn:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| Read Uncommitted | Có thể | Có thể | Có thể |
| Read Committed | Không | Có thể | Có thể |
| Repeatable Read | Không | Không | Có thể theo định nghĩa chuẩn |
| Serializable | Không | Không | Không |

Ba hiện tượng cổ điển không mô tả hết mọi bất thường của giao dịch. Ví dụ write skew và một số serialization anomaly không được diễn tả đầy đủ chỉ bằng bảng này. Vì vậy, cần xem tài liệu của hệ quản trị và hiểu cơ chế thực thi thực tế.

~~~mermaid
flowchart TD
    RU["Read Uncommitted"] --> RC["Read Committed"]
    RC --> RR["Repeatable Read"]
    RR --> SER["Serializable"]
    RU -.-> P1["Có thể dirty / non-repeatable / phantom"]
    RC -.-> P2["Ngăn dirty read"]
    RR -.-> P3["Ngăn dirty và non-repeatable theo chuẩn"]
    SER -.-> P4["Kết quả tương đương lịch tuần tự"]
~~~

Mức cô lập cao hơn thường hạn chế nhiều lịch thực thi hơn, nhưng không có nghĩa mọi hệ quản trị phải dùng cùng thuật toán hoặc có cùng hiệu năng.

## 9. Read Uncommitted

Read Uncommitted là mức cô lập thấp nhất trong bốn mức SQL. Theo định nghĩa, transaction có thể đọc thay đổi chưa commit của transaction khác.

Ưu điểm tiềm năng:

- Có thể giảm một số chờ khóa đọc trong hệ thống dùng locking.
- Có thể phù hợp với một số truy vấn ước lượng chấp nhận dữ liệu chưa ổn định.

Rủi ro:

- Dirty read.
- Non-repeatable read.
- Phantom read.
- Kết quả có thể dựa trên dữ liệu sau đó bị rollback.

Trong nhiều hệ quản trị MVCC, Read Uncommitted được ánh xạ sang Read Committed vì engine không cung cấp dirty read. Không nên suy ra tên mức cô lập luôn có nghĩa hành vi giống nhau ở mọi DBMS.

## 10. Read Committed

Read Committed bảo đảm một câu lệnh chỉ đọc dữ liệu đã commit tại thời điểm snapshot hoặc thời điểm đọc theo cơ chế của hệ quản trị. Nó ngăn dirty read.

Tuy nhiên, nếu một transaction chạy nhiều câu SELECT, mỗi câu có thể nhìn thấy các commit mới hơn. Vì vậy:

- Cùng một hàng có thể thay đổi giữa hai lần đọc.
- Một truy vấn theo predicate có thể trả về tập hàng khác ở lần chạy sau.
- Các lần đọc khác nhau có thể kết hợp thành read skew.

Read Committed thường là mức mặc định ở nhiều hệ quản trị quan hệ. Nó cân bằng giữa tính nhất quán cho từng câu lệnh và khả năng xử lý đồng thời, nhưng không bảo vệ mọi invariant nhiều câu lệnh.

## 11. Repeatable Read và snapshot isolation

Repeatable Read ngăn một số thay đổi làm cho transaction đọc lại cùng hàng nhưng nhận giá trị khác theo định nghĩa SQL. Nhiều hệ quản trị triển khai mức này bằng snapshot isolation hoặc cơ chế gần tương đương.

Với snapshot isolation, transaction thường đọc một snapshot nhất quán được xác định ở đầu transaction hoặc tại thời điểm phù hợp theo DBMS. Điều này giúp tránh dirty read, non-repeatable read và nhiều trường hợp read skew.

Nhưng snapshot isolation không tự ngăn write skew. Hai transaction có thể cùng đọc snapshot cũ, rồi cập nhật các hàng khác nhau mà không xung đột trực tiếp. Nếu invariant phụ thuộc nhiều hàng, cần khóa hoặc Serializable.

Tên Repeatable Read trong SQL chuẩn và hành vi Repeatable Read của một DBMS cụ thể không phải lúc nào cũng trùng khít. Ví dụ PostgreSQL ngăn phantom read ở Repeatable Read theo cơ chế snapshot, nhưng vẫn có thể có serialization anomaly như write skew. MySQL InnoDB có cách phối hợp consistent read, locking read và next-key lock riêng. Luôn kiểm tra tài liệu DBMS đang dùng.

## 12. Serializable

Serializable yêu cầu kết quả các transaction đồng thời tương đương với một lịch chạy tuần tự. Nó bảo vệ các invariant phức tạp hơn, kể cả một số trường hợp write skew mà snapshot isolation không ngăn.

Có hai hướng triển khai thường gặp:

- **Lock-based serializability:** giữ khóa đọc/ghi theo quy tắc, thường dùng strict two-phase locking để ngăn xung đột tạo lịch không tuần tự hóa.
- **Optimistic/conflict-detection serializability:** cho phép đọc/ghi chồng lấp, theo dõi phụ thuộc và phát hiện khi các transaction có thể tạo chu trình xung đột; hủy một transaction để bảo vệ tính tuần tự hóa.

PostgreSQL dùng Serializable Snapshot Isolation (SSI) để theo dõi một số phụ thuộc đọc/ghi và có thể hủy transaction với lỗi serialization. Đây là ví dụ về Serializable không nhất thiết khóa mọi lần đọc theo cách truyền thống.

Ứng dụng dùng Serializable phải sẵn sàng retry transaction bị abort do serialization failure. Retry phải chạy lại toàn bộ logic transaction từ đầu, với đầu vào và idempotency phù hợp.

## 13. Khóa đọc và khóa ghi

Một cách điều phối concurrency là dùng lock:

- **Shared/read lock:** nhiều transaction có thể cùng giữ khóa đọc nếu không có khóa ghi xung đột.
- **Exclusive/write lock:** thường ngăn transaction khác đọc/ghi theo kiểu khóa xung đột, tùy hệ quản trị và loại lock.

Khóa giúp ngăn các thao tác xung đột xảy ra đồng thời. Ví dụ một transaction giữ khóa ghi trên hàng tài khoản, transaction khác muốn cập nhật cùng hàng phải chờ hoặc bị xử lý theo timeout/deadlock policy.

Khóa có phạm vi khác nhau:

- Row-level lock: khóa một hoặc một số hàng.
- Table-level lock: khóa ở cấp bảng.
- Predicate/range lock: bảo vệ một điều kiện hoặc khoảng khóa, có thể ngăn phantom trong các engine dùng cơ chế phù hợp.

Không phải mọi câu SELECT đều khóa hàng. Nhiều DBMS cho phép đọc thông thường mà không chặn writer nhờ MVCC. Câu lệnh như SELECT ... FOR UPDATE yêu cầu khóa hàng để bảo vệ thao tác đọc-sửa-ghi.

## 14. Two-phase locking và deadlock

Trong **two-phase locking (2PL)**, transaction có một pha mở rộng để lấy khóa và một pha thu hẹp để giải phóng khóa; sau khi bắt đầu nhả khóa, nó không lấy thêm khóa mới theo mô hình 2PL cổ điển. Strict 2PL giữ các khóa độc quyền (ghi) tới commit/rollback; biến thể rigorous 2PL giữ cả khóa đọc lẫn khóa ghi tới cuối transaction. Các quy tắc này giúp tránh một số lịch đọc/ghi không an toàn và hỗ trợ phục hồi.

Khóa có thể gây deadlock. Ví dụ:

~~~mermaid
flowchart TD
    T1["T1 giữ khóa hàng A"] --> WAITB["T1 chờ khóa hàng B"]
    T2["T2 giữ khóa hàng B"] --> WAITA["T2 chờ khóa hàng A"]
    WAITB --> DEAD["Chu trình chờ: deadlock"]
    WAITA --> DEAD
    DEAD --> ABORT["DB phát hiện và hủy một transaction"]
~~~

Để giảm deadlock:

- Truy cập nhiều hàng theo cùng một thứ tự ở mọi transaction.
- Giữ transaction ngắn, không chờ người dùng hoặc gọi mạng khi đang giữ khóa.
- Chỉ khóa phạm vi cần thiết.
- Xử lý lỗi deadlock bằng retry toàn transaction khi phù hợp.

Deadlock khác với lock wait đơn thuần. Lock wait có thể kết thúc khi transaction đang giữ khóa commit; deadlock là chu trình chờ mà không transaction nào trong chu trình tự tiến lên được.

## 15. MVCC — Multi-Version Concurrency Control

**MVCC** cho phép database giữ nhiều phiên bản của một hàng. Reader có thể đọc phiên bản phù hợp với snapshot của mình trong khi writer tạo phiên bản mới. Nhờ đó, đọc và ghi có thể ít chặn nhau hơn so với mô hình chỉ dùng khóa đọc/ghi truyền thống.

~~~mermaid
flowchart TD
    ROW["Một hàng logic: account A"]
    ROW --> V1["Version 1: balance=500"]
    ROW --> V2["Version 2: balance=400"]
    T1["Transaction đọc snapshot cũ"] --> V1
    T2["Transaction sau commit"] --> V2
~~~

Phiên bản cũ chỉ được thu hồi khi không còn snapshot hoặc transaction nào cần nhìn thấy nó và hệ quản trị xác định có thể dọn dẹp. Trong PostgreSQL, VACUUM giúp thu hồi tuple version không còn cần thiết; các hệ quản trị khác có cơ chế garbage collection/version cleanup riêng.

MVCC không đồng nghĩa không có lock. Writer vẫn có thể khóa hàng để cập nhật; DDL, constraint, khóa tường minh và một số truy vấn có thể chờ nhau. MVCC chủ yếu thay đổi cách đọc phiên bản và phối hợp reader/writer.

## 16. MVCC và locking: so sánh

| Tiêu chí | Lock-based | MVCC |
|---|---|---|
| Đọc khi có writer | Có thể phải chờ khóa tùy loại lock | Có thể đọc phiên bản phù hợp với snapshot |
| Ghi cùng một hàng | Các writer xung đột thường phải tuần tự hóa | Vẫn cần xử lý xung đột ghi; một writer có thể chờ hoặc bị abort |
| Bộ nhớ/lưu trữ | Theo dõi lock và trạng thái chờ | Giữ nhiều phiên bản và cần dọn phiên bản cũ |
| Bất thường cần quan tâm | Deadlock, lock contention | Snapshot anomaly, write skew, version bloat |
| Cách đạt Serializable | Khóa và kiểm soát xung đột | Có thể dùng conflict detection như SSI |

Nhiều hệ quản trị kết hợp cả hai: MVCC cho consistent read, lock cho update và thao tác cần bảo vệ độc quyền.

## 17. Khóa tường minh: SELECT FOR UPDATE

Khi một transaction cần đọc một hàng rồi cập nhật dựa trên giá trị hiện tại, nó có thể khóa hàng trước khi quyết định:

~~~sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 7
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 7
  AND quantity > 0;

COMMIT;
~~~

SELECT ... FOR UPDATE yêu cầu khóa hàng được chọn theo ngữ nghĩa của DBMS. Transaction khác muốn cập nhật hoặc khóa xung đột trên cùng hàng có thể phải chờ. Ứng dụng vẫn cần kiểm tra số hàng bị cập nhật và xử lý trường hợp không đủ hàng.

Khóa hàng không tự bảo vệ một predicate rộng nếu các hàng mới có thể được chèn để thỏa điều kiện. Với invariant kiểu “tổng số bác sĩ trực phải ít nhất một”, khóa một hàng đại diện hoặc dùng Serializable có thể phù hợp hơn.

## 18. Optimistic concurrency control với version

Một mẫu khác là thêm cột version hoặc updated_at. Ứng dụng đọc giá trị cùng version, rồi cập nhật có điều kiện:

~~~sql
UPDATE documents
SET body = 'new content',
    version = version + 1
WHERE document_id = 10
  AND version = 4;
~~~

Nếu một transaction khác đã cập nhật version lên 5, câu UPDATE trên không khớp hàng nào. Ứng dụng biết dữ liệu đã thay đổi và có thể:

- Đọc lại rồi hợp nhất thay đổi.
- Yêu cầu người dùng giải quyết xung đột.
- Thử lại nếu thao tác có thể tính toán lại an toàn.
- Trả lỗi conflict cho client.

Optimistic concurrency phù hợp khi xung đột hiếm và transaction ngắn. Nó không thay thế constraint hoặc bảo vệ invariant nhiều hàng; phải chọn version scope đúng với dữ liệu cần nhất quán.

## 19. Constraint bảo vệ invariant

Một số quy tắc nên được thực thi ngay trong database:

- PRIMARY KEY ngăn khóa chính trùng.
- UNIQUE ngăn giá trị hoặc tổ hợp giá trị trùng.
- FOREIGN KEY bảo đảm tham chiếu hợp lệ.
- CHECK bảo đảm điều kiện trên một hàng.
- NOT NULL ngăn giá trị thiếu.

Ví dụ:

~~~sql
CREATE TABLE inventory (
    product_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
~~~

Constraint giúp bảo vệ dữ liệu ngay cả khi nhiều client cùng ghi. Tuy nhiên, CHECK thông thường chỉ kiểm tra hàng đang được ghi; nó không tự biểu diễn mọi invariant tổng hợp qua nhiều hàng. Ví dụ “ít nhất một bác sĩ đang trực” cần thiết kế khác như bảng trạng thái được khóa, trigger phù hợp với isolation, hoặc Serializable.

Không nên chỉ kiểm tra invariant trong ứng dụng bằng SELECT rồi UPDATE riêng rẽ nếu các transaction khác có thể thay đổi dữ liệu giữa hai thao tác.

## 20. Chọn isolation level theo yêu cầu

Không có mức cô lập tốt nhất cho mọi truy vấn. Cần xét hậu quả nếu dữ liệu thay đổi giữa các lần đọc, mức độ xung đột, latency và khả năng retry.

| Nhu cầu | Cách tiếp cận thường cân nhắc |
|---|---|
| Báo cáo ước lượng, chấp nhận dữ liệu thay đổi giữa các câu lệnh | Read Committed có thể đủ |
| Đọc nhất quán trong một transaction | Repeatable Read/snapshot, tùy DBMS |
| Cập nhật một hàng theo giá trị hiện tại | Atomic UPDATE hoặc SELECT FOR UPDATE |
| Phòng lost update trên một bản ghi | Atomic update hoặc optimistic version |
| Bảo vệ invariant nhiều hàng, write skew | Serializable hoặc khóa tài nguyên đại diện |
| Tạo dữ liệu không trùng | UNIQUE constraint và xử lý conflict |
| Đọc nhiều bảng như một snapshot | Snapshot/Repeatable Read hoặc Serializable theo yêu cầu |

Hãy chọn mức thấp nhất vẫn bảo vệ đúng invariant, nhưng đừng hạ isolation chỉ để tránh lỗi retry mà không hiểu hậu quả. Một transaction Serializable bị abort và retry có kiểm soát thường an toàn hơn một transaction chạy nhanh nhưng ghi dữ liệu sai.

## 21. Retry khi gặp serialization failure hoặc deadlock

Ở mức Serializable, DBMS có thể hủy một transaction để ngăn serialization anomaly. Deadlock cũng có thể khiến một transaction bị chọn làm nạn nhân. Đây thường là lỗi có thể thử lại, nhưng ứng dụng phải retry **toàn bộ transaction**, không chỉ câu lệnh cuối.

Pseudocode:

~~~text
for attempt in 1..MAX_RETRIES:
    begin transaction at required isolation
    try:
        read required rows
        validate business rules
        apply updates
        commit
        return success
    catch serialization_failure or deadlock:
        rollback if transaction is still open
        wait with bounded backoff and jitter
        continue
    catch other error:
        rollback
        return error

return retry_exhausted
~~~

Không retry mù quáng mọi lỗi. Vi phạm constraint có thể là lỗi nghiệp vụ; lỗi quyền truy cập hoặc dữ liệu không hợp lệ thường không tự biến mất. Nếu transaction gọi API ngoài hoặc gửi email trước khi commit, retry có thể lặp side effect; cần idempotency key hoặc transactional outbox.

## 22. Thực hành: quan sát Read Committed và Repeatable Read

Bài lab dùng PostgreSQL làm ví dụ cú pháp. Cần hai terminal hoặc hai cửa sổ psql kết nối cùng một database. Tạo bảng thử nghiệm một lần:

~~~sql
DROP TABLE IF EXISTS isolation_demo;

CREATE TABLE isolation_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO isolation_demo(id, value) VALUES (1, 10);
~~~

### Thử non-repeatable read ở Read Committed

Trong Session A:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT value FROM isolation_demo WHERE id = 1;
~~~

Kết quả là 10. Trong khi Session A vẫn mở transaction, chạy Session B:

~~~sql
BEGIN;
UPDATE isolation_demo SET value = 20 WHERE id = 1;
COMMIT;
~~~

Quay lại Session A:

~~~sql
SELECT value FROM isolation_demo WHERE id = 1;
COMMIT;
~~~

Trong PostgreSQL Read Committed, câu SELECT thứ hai có thể thấy 20 vì mỗi câu lệnh nhận snapshot mới. Đây là non-repeatable read.

### Thử snapshot nhất quán ở Repeatable Read

Đặt lại dữ liệu:

~~~sql
UPDATE isolation_demo SET value = 10 WHERE id = 1;
~~~

Session A:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT value FROM isolation_demo WHERE id = 1;
~~~

Session B:

~~~sql
UPDATE isolation_demo SET value = 30 WHERE id = 1;
COMMIT;
~~~

Session A đọc lại:

~~~sql
SELECT value FROM isolation_demo WHERE id = 1;
COMMIT;
~~~

Trong PostgreSQL, Session A tiếp tục thấy snapshot value là 10. Kết quả cụ thể của Repeatable Read và các thao tác ghi xung đột phụ thuộc DBMS; không dùng kết quả PostgreSQL để suy ra hành vi của mọi hệ quản trị.

## 23. Thực hành: tái hiện write skew

Tạo bảng bác sĩ:

~~~sql
DROP TABLE IF EXISTS doctors_on_call;

CREATE TABLE doctors_on_call (
    doctor_id TEXT PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO doctors_on_call VALUES
    ('A', TRUE),
    ('B', TRUE);
~~~

Trong PostgreSQL, mở hai session và bắt đầu cùng mức Repeatable Read:

Session A:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'A'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Session B, trước khi Session A commit:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'B'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Sau đó commit cả hai session:

~~~sql
COMMIT;
~~~

Vì hai transaction cập nhật hai hàng khác nhau, PostgreSQL Repeatable Read có thể cho cả hai commit; kết quả là không còn bác sĩ nào trực. Đây là write skew dưới snapshot isolation.

Khôi phục dữ liệu rồi thử Serializable:

~~~sql
UPDATE doctors_on_call SET on_call = TRUE;
~~~

Lặp lại lịch trên với SERIALIZABLE.

Session A:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'A'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Session B, trước khi Session A commit:

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT COUNT(*) FROM doctors_on_call WHERE on_call;
UPDATE doctors_on_call
SET on_call = FALSE
WHERE doctor_id = 'B'
  AND (SELECT COUNT(*) FROM doctors_on_call WHERE on_call) > 1;
~~~

Commit hai session. PostgreSQL SSI có thể cho một transaction commit và hủy transaction còn lại với serialization failure để tránh trạng thái cả hai bác sĩ đều nghỉ trực. Transaction bị hủy phải được rollback và chạy lại từ đầu; khi đọc snapshot mới, nó sẽ thấy chỉ còn một bác sĩ trực, điều kiện COUNT(*) > 1 không còn đúng và UPDATE không thay đổi hàng nào. Ứng dụng cần kiểm tra số hàng bị cập nhật để biết invariant đã ngăn thao tác. Không giả định transaction A hay B luôn là bên bị hủy.

## 24. Checklist phân tích một transaction đồng thời

Khi điều tra lỗi dữ liệu, hãy trả lời:

1. Ranh giới transaction bắt đầu và kết thúc ở đâu?
2. Isolation level thực tế là gì? Có bị session hoặc driver ghi đè không?
3. Các transaction có đọc cùng một hàng, cùng một predicate hay nhiều hàng liên quan?
4. Có thao tác read-modify-write dựa trên giá trị cũ không?
5. Có invariant tổng hợp qua nhiều hàng không?
6. DBMS dùng locking, MVCC hay kết hợp?
7. Có SELECT FOR UPDATE, range lock hoặc constraint nào bảo vệ invariant?
8. Có deadlock, serialization failure, lock timeout hoặc retry không?
9. Retry có lặp side effect ngoài database không?
10. Metric và log có transaction ID, query timing và error code để dựng lại lịch không?

Khi lỗi chỉ xuất hiện dưới tải cao, hãy thu thập lịch thao tác và trạng thái commit thay vì chỉ xem giá trị cuối cùng. Hai transaction có thể tạo cùng một kết quả cuối trong một lần chạy nhưng lịch khác lại bộc lộ bất thường.

## 25. Những nhầm lẫn thường gặp

1. **Cho rằng transaction tự động cô lập hoàn toàn:** transaction bảo đảm ACID trong phạm vi DBMS, nhưng isolation level xác định các lịch đồng thời được phép.
2. **Cho rằng Read Committed giữ cùng một snapshot cho cả transaction:** nhiều DBMS lấy snapshot theo từng câu lệnh ở mức này.
3. **Đồng nhất Repeatable Read với Serializable:** snapshot isolation có thể vẫn cho write skew.
4. **Cho rằng phantom chỉ là một hàng mới:** bất kỳ thay đổi nào làm tập kết quả của predicate thay đổi đều có thể tạo phantom.
5. **Cho rằng lost update được mô tả đầy đủ bởi ba hiện tượng ANSI:** lost update là bất thường riêng cần phân tích theo lịch và cách DBMS xử lý ghi.
6. **Cho rằng MVCC không dùng lock:** MVCC vẫn phối hợp với khóa và cơ chế phát hiện xung đột.
7. **Cho rằng SELECT thông thường luôn khóa hàng:** nhiều hệ quản trị cho phép consistent read mà không chặn writer.
8. **Cho rằng Serializable không bao giờ abort:** DBMS có thể hủy transaction để giữ tính tuần tự hóa.
9. **Cho rằng retry một câu UPDATE là đủ:** khi transaction bị abort, cần chạy lại toàn bộ logic với snapshot mới.
10. **Cho rằng constraint đơn hàng bảo vệ invariant nhiều hàng:** CHECK thông thường không tự bảo vệ điều kiện tổng hợp trên nhiều hàng.
11. **Cho rằng ACK/commit ở tầng ứng dụng thay thế transaction:** cần xác định ranh giới commit của database và side effect bên ngoài.

## 26. Ghi nhớ

Isolation level quy định các transaction đồng thời có thể quan sát thay đổi của nhau như thế nào. Dirty read là đọc dữ liệu chưa commit; non-repeatable read là đọc lại cùng hàng nhưng thấy giá trị khác; phantom read là tập hàng thỏa predicate thay đổi. Lost update làm mất một lần cập nhật; read skew kết hợp dữ liệu từ các snapshot khác nhau; write skew có thể vi phạm invariant khi các transaction cùng đọc snapshot rồi ghi vào các hàng khác nhau.

Read Uncommitted, Read Committed, Repeatable Read và Serializable có mức bảo vệ tăng dần theo định nghĩa SQL, nhưng hành vi thực tế phụ thuộc DBMS. Locking điều phối truy cập bằng khóa; MVCC cho phép đọc phiên bản phù hợp với snapshot; nhiều hệ quản trị kết hợp hai kỹ thuật. Atomic UPDATE, SELECT FOR UPDATE, version column, UNIQUE/CHECK constraint và Serializable là các công cụ khác nhau để bảo vệ dữ liệu.

**Hãy bắt đầu từ invariant nghiệp vụ và lịch giao dịch có thể xảy ra, sau đó chọn isolation level cùng cơ chế khóa hoặc constraint phù hợp.** Khi DBMS trả serialization failure hoặc deadlock, retry toàn bộ transaction có kiểm soát và bảo đảm side effect bên ngoài là idempotent.
