# Mức cô lập và giả định về dữ liệu được quan sát

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao hai transaction chạy đồng thời có thể quan sát những phiên bản dữ liệu khác nhau.
- Phân biệt transaction, commit, rollback và các thuộc tính ACID.
- Nhận diện dirty read, non-repeatable read, phantom read, lost update, read skew và write skew.
- Mô tả các mức cô lập theo SQL và hiểu giới hạn của bảng phân loại ANSI.
- Phân biệt locking, multi-version concurrency control (MVCC) và snapshot isolation.
- Hiểu vì sao snapshot nhất quán vẫn có thể cho phép một số serialization anomaly.
- Chọn chiến lược kiểm soát đồng thời phù hợp với invariant và workload.
- Nhận biết ảnh hưởng của replica lag, cache và dữ liệu ngoài transaction đến giả định đọc.
- Thiết kế retry, idempotency, transactional outbox và saga khi có side effect bên ngoài database.
- Kiểm thử các interleaving đồng thời thay vì chỉ kiểm thử từng transaction riêng lẻ.

## 1. Một transaction nhìn thấy dữ liệu nào?

Một câu lệnh SQL có thể mô tả dữ liệu cần truy vấn mà không quy định từng bước đọc file, duyệt index hay kết hợp bảng. Database engine chọn kế hoạch thực thi. Tuy nhiên, kết quả truy vấn còn phụ thuộc vào **transaction đang được phép quan sát phiên bản dữ liệu nào**.

Giả sử hai người dùng cùng cập nhật một tài khoản:

- Transaction A đọc số dư là 100.
- Transaction B đọc số dư là 100.
- A cộng 20 và ghi 120.
- B trừ 10 và ghi 90.

Nếu cả hai cùng ghi dựa trên giá trị đã đọc, kết quả cuối có thể là 90 hoặc 120 thay vì 110. Đây là một dạng lost update.

Câu lệnh SQL riêng lẻ có thể đúng cú pháp và mỗi transaction có thể commit thành công, nhưng lịch xen kẽ giữa chúng làm kết quả sai với quy tắc nghiệp vụ.

Vì vậy, khi nói một transaction đọc dữ liệu, cần đặt câu hỏi:

- Nó thấy dữ liệu đã commit tại thời điểm nào?
- Nó có thể thấy thay đổi chưa commit của transaction khác không?
- Hai lần đọc cùng một hàng có thể cho kết quả khác nhau không?
- Một truy vấn theo điều kiện có thể thấy thêm hàng mới ở lần đọc sau không?
- Các hàng liên quan có được quan sát từ cùng một snapshot không?
- Khi hai transaction cùng bảo vệ một invariant, database có phát hiện xung đột hay không?

Các câu hỏi này thuộc về **isolation**, tức mức cô lập giữa những transaction chạy đồng thời.

## 2. Transaction và các thuộc tính ACID

Transaction là một đơn vị công việc logic gồm một hoặc nhiều thao tác đọc/ghi. Ứng dụng thường muốn các thao tác đó được xem như một đơn vị nhất quán.

Bốn thuộc tính ACID:

| Thuộc tính | Ý nghĩa |
|---|---|
| Atomicity | Các thay đổi trong transaction được commit như một đơn vị hoặc bị rollback theo cơ chế của database |
| Consistency | Transaction hợp lệ đưa dữ liệu từ trạng thái thỏa invariant sang trạng thái cũng thỏa invariant |
| Isolation | Các transaction đồng thời không quan sát hoặc can thiệp lẫn nhau theo cách vượt quá mức cô lập được chọn |
| Durability | Sau khi commit thành công, thay đổi được bảo đảm tồn tại theo cam kết durability của database |

ACID không có nghĩa mọi transaction chạy tuần tự hoàn toàn. Database có thể chạy đồng thời nhiều transaction và dùng locking, MVCC hoặc kỹ thuật khác để duy trì các bảo đảm tương ứng.

### 2.1. Atomicity không đồng nghĩa với rollback mọi side effect

Một transaction database có thể rollback những thay đổi nằm trong cùng transaction và cùng resource manager. Nó không tự động hoàn tác:

- Email đã gửi.
- HTTP request đã gọi sang dịch vụ khác.
- Tin nhắn đã đẩy vào broker không tham gia transaction.
- File đã ghi ra filesystem.
- Lệnh thanh toán đã được hệ thống bên ngoài chấp nhận.

Đây là ranh giới quan trọng khi một luồng nghiệp vụ kết hợp database với side effect bên ngoài. Phần sau sẽ quay lại vấn đề này.

### 2.2. Consistency cần invariant được định nghĩa

Database có thể bảo vệ một số invariant bằng:

- PRIMARY KEY và UNIQUE.
- FOREIGN KEY.
- NOT NULL.
- CHECK constraint.
- Trigger hoặc stored procedure.
- Quy tắc nghiệp vụ được kiểm tra trong transaction.

Nếu invariant chỉ tồn tại trong suy nghĩ của lập trình viên mà không được bảo vệ bằng constraint hoặc concurrency control phù hợp, hai transaction có thể cùng kiểm tra điều kiện đúng rồi cùng thực hiện thay đổi khiến điều kiện cuối cùng sai.

## 3. Lịch thực thi và các anomaly khi đọc dữ liệu

Database có thể xen kẽ các thao tác của nhiều transaction. Một lịch thực thi (schedule) là thứ tự các thao tác đọc, ghi, commit và rollback của những transaction đó.

Khi lịch thực thi cho phép một transaction quan sát trạng thái không mong muốn, ta có thể gặp các anomaly.

### 3.1. Dirty read

Dirty read xảy ra khi transaction đọc một thay đổi chưa được transaction khác commit.

Ví dụ:

~~~text
T1: UPDATE account SET balance = 0 WHERE id = 7
T1: chưa COMMIT

T2: SELECT balance FROM account WHERE id = 7
T2: đọc được 0

T1: ROLLBACK
~~~

T2 đã đọc giá trị 0, nhưng giá trị đó chưa bao giờ trở thành dữ liệu đã commit. Nếu T2 dùng nó để quyết định nghiệp vụ, quyết định đó dựa trên một trạng thái tạm thời bị hủy.

Dirty read thường bị ngăn ở mức READ COMMITTED trở lên. Tuy nhiên, mức bảo đảm cụ thể cần đọc tài liệu của database đang dùng.

### 3.2. Non-repeatable read

Non-repeatable read xảy ra khi cùng một transaction đọc lại cùng một hàng nhưng nhận giá trị khác vì transaction khác đã commit thay đổi giữa hai lần đọc.

~~~text
T1: SELECT balance FROM account WHERE id = 7
    -> 100

T2: UPDATE account SET balance = 150 WHERE id = 7
T2: COMMIT

T1: SELECT balance FROM account WHERE id = 7
    -> 150
~~~

T1 đã quan sát hai giá trị khác nhau của cùng một hàng trong một transaction.

Điều này có thể gây khó khăn nếu transaction cần tính toán dựa trên một góc nhìn ổn định xuyên suốt nhiều truy vấn.

### 3.3. Phantom read

Phantom read xảy ra khi một transaction thực hiện lại truy vấn theo một điều kiện và tập hàng phù hợp đã thay đổi do transaction khác commit.

Ví dụ:

~~~text
T1: SELECT * FROM orders WHERE status = 'PENDING'
    -> 5 hàng

T2: INSERT INTO orders(id, status)
    VALUES (900, 'PENDING')
T2: COMMIT

T1: SELECT * FROM orders WHERE status = 'PENDING'
    -> 6 hàng
~~~

Khác với non-repeatable read tập trung vào một hàng đã đọc, phantom read liên quan tới tập kết quả của một predicate hoặc điều kiện truy vấn.

Việc chỉ khóa những hàng hiện có có thể chưa đủ để ngăn một hàng mới thỏa predicate được chèn vào. Một số database dùng range lock, predicate lock hoặc cơ chế MVCC/serializable khác để xử lý tình huống này.

### 3.4. Lost update

Lost update xảy ra khi hai transaction cùng đọc một giá trị cũ, tính toán độc lập rồi ghi đè lẫn nhau. Một cập nhật bị mất khỏi kết quả cuối.

~~~text
Initial balance = 100

T1: READ balance -> 100
T2: READ balance -> 100

T1: WRITE balance = 120
T1: COMMIT

T2: WRITE balance = 90
T2: COMMIT

Final balance = 90
Expected balance = 110
~~~

Một cách tránh là cập nhật nguyên tử ở database:

~~~sql
UPDATE account
SET balance = balance + 20
WHERE id = 7;
~~~

Nếu nghiệp vụ cần kiểm tra giá trị trước khi cập nhật, có thể dùng SELECT ... FOR UPDATE, optimistic version column hoặc mức cô lập phù hợp. Không nên giả định mọi database đều ngăn lost update giống nhau ở mọi isolation level.

### 3.5. Read skew và inconsistent read

Read skew xảy ra khi một transaction đọc nhiều giá trị liên quan nhưng quan sát chúng ở những thời điểm khác nhau, dẫn tới một tổ hợp chưa từng tồn tại như một trạng thái nhất quán.

Ví dụ hệ thống chuyển 10 đơn vị từ tài khoản A sang B:

~~~text
Initial:
A = 80
B = 20
Total = 100

T1: BEGIN
T1: READ A -> 80

T2: UPDATE A = 70
T2: UPDATE B = 30
T2: COMMIT

T1: READ B -> 30
~~~

T1 nhìn thấy A = 80 và B = 30, tổng 110. Không có trạng thái đã commit nào có tổng 110; T1 đã kết hợp giá trị trước và sau transaction chuyển tiền.

Một snapshot nhất quán ở cấp transaction có thể ngăn kiểu đọc lệch này bằng cách cho T1 nhìn cả hai hàng tại cùng một snapshot.

### 3.6. Write skew

Write skew có thể xảy ra dưới snapshot isolation khi hai transaction đọc cùng một tập dữ liệu, kiểm tra một invariant rồi ghi vào các hàng khác nhau.

Ví dụ quy tắc trực ca: luôn phải có ít nhất một bác sĩ đang trực.

Ban đầu Alice và Bình đều đang trực:

~~~text
Alice.on_call = true
Binh.on_call  = true
Invariant: at least one doctor remains on call
~~~

Hai transaction chạy đồng thời:

~~~text
T1: đọc Alice=true, Bình=true
T2: đọc Alice=true, Bình=true

T1: đặt Alice.on_call=false
T2: đặt Bình.on_call=false

T1: COMMIT
T2: COMMIT
~~~

Nếu mỗi transaction chỉ ghi một hàng khác nhau và database chỉ phát hiện xung đột ghi trực tiếp trên cùng hàng, cả hai có thể commit. Kết quả là không còn ai trực.

Mỗi transaction riêng lẻ đều thấy có người khác đang trực, nhưng kết hợp hai thay đổi làm invariant bị vi phạm. Serializable isolation hoặc một thiết kế khóa/constraint phù hợp có thể ngăn tình huống này.

### 3.7. Serialization anomaly

Một lịch thực thi có serialization anomaly nếu kết quả của nó không tương đương với bất kỳ thứ tự chạy tuần tự nào của các transaction đó.

Serializable isolation nhằm bảo đảm các transaction đồng thời có kết quả tương đương một thứ tự tuần tự hợp lệ.

Không có nghĩa database thật sự chạy từng transaction một. Engine có thể cho chạy song song, nhưng phải phát hiện, chặn hoặc hủy những lịch không thể được xem như tuần tự.

## 4. Các mức cô lập theo SQL

SQL định nghĩa bốn mức isolation truyền thống. Chúng được mô tả bằng những hiện tượng đọc mà transaction phải ngăn hoặc có thể cho phép.

| Mức cô lập | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ UNCOMMITTED | Có thể | Có thể | Có thể |
| READ COMMITTED | Không | Có thể | Có thể |
| REPEATABLE READ | Không | Không | Có thể theo định nghĩa chuẩn |
| SERIALIZABLE | Không | Không | Không |

Bảng này mô tả các mức tối thiểu theo hiện tượng ANSI/SQL truyền thống. Nó không mô tả toàn bộ mọi anomaly có thể xảy ra và không thay thế tài liệu của từng hệ quản trị database.

### 4.1. READ UNCOMMITTED

READ UNCOMMITTED cho phép mức quan sát yếu nhất. Transaction có thể đọc dữ liệu chưa commit của transaction khác.

Điều này có thể giảm một số loại chờ đọc trong hệ thống cụ thể, nhưng dữ liệu đọc có thể bị rollback sau đó. Nhiều ứng dụng nghiệp vụ không phù hợp với giả định này.

Một số database không triển khai dirty read theo nghĩa thực tế dù người dùng yêu cầu READ UNCOMMITTED; chúng có thể cung cấp hành vi mạnh hơn, tương đương READ COMMITTED.

### 4.2. READ COMMITTED

READ COMMITTED chỉ cho phép đọc dữ liệu đã commit.

Ở nhiều hệ quản trị, mỗi statement nhận một góc nhìn nhất quán tại thời điểm bắt đầu statement. Vì vậy, hai câu SELECT trong cùng transaction có thể thấy hai trạng thái đã commit khác nhau nếu transaction khác thay đổi dữ liệu ở giữa.

Mức này thường phù hợp cho các thao tác độc lập, nơi không yêu cầu nhiều lần đọc phải nhìn cùng một snapshot. Nhưng cần cẩn thận với logic đọc rồi quyết định ghi dựa trên dữ liệu vừa đọc.

### 4.3. REPEATABLE READ

REPEATABLE READ nhằm bảo đảm dữ liệu đã đọc không thay đổi theo cách gây non-repeatable read trong transaction.

Tuy nhiên, cách database thực hiện mức này có thể khác nhau:

- Một số hệ thống dùng snapshot isolation dựa trên MVCC.
- Một số hệ thống dùng locking hoặc kết hợp khóa hàng và khóa phạm vi.
- Cách xử lý phantom và các anomaly khác có thể khác nhau.

Theo bảng hiện tượng SQL truyền thống, phantom read vẫn có thể xảy ra ở REPEATABLE READ. Nhưng có database cung cấp bảo đảm mạnh hơn cho một số trường hợp. Không nên suy ra toàn bộ semantics chỉ từ tên isolation level.

### 4.4. SERIALIZABLE

SERIALIZABLE là mức cô lập mạnh nhất theo mô hình SQL truyền thống. Kết quả các transaction đồng thời phải tương đương với một thứ tự tuần tự.

Database có thể đạt điều này bằng locking, predicate/range lock, serialization graph validation hoặc cơ chế khác.

Một số transaction có thể bị block hoặc bị hủy với serialization failure để ứng dụng chạy lại. Điều đó không nhất thiết là lỗi database; đó là một cách bảo vệ tính đúng đắn.

Serializable có thể giảm concurrency hoặc làm tăng retry trong workload xung đột cao. Chỉ nên chọn sau khi hiểu invariant và đo hiệu năng trên workload thực tế.

## 5. Tên isolation level không bảo đảm semantics giống nhau ở mọi database

Các mức SQL là một ngôn ngữ chung, nhưng triển khai thực tế có khác biệt:

- Cơ chế MVCC và locking khác nhau.
- Snapshot được tạo theo statement hay transaction có thể khác.
- Predicate lock và range lock có thể khác.
- Một số anomaly ngoài bảng ANSI có thể vẫn xảy ra.
- Một mức có cùng tên trong hai database không nhất thiết cho cùng hành vi.

Ví dụ, trong một số hệ thống, REPEATABLE READ được triển khai như snapshot isolation và có thể ngăn phantom theo cách riêng, nhưng vẫn cho phép write skew. Một hệ thống khác có thể dùng next-key lock để khóa cả phạm vi index trong một số truy vấn.

Khi chọn isolation, hãy xác minh:

1. Database engine và version.
2. Isolation mặc định của connection hoặc transaction.
3. Snapshot được tạo lúc nào.
4. Các câu SELECT có nhìn cùng snapshot không.
5. Cơ chế update conflict hoạt động ra sao.
6. Predicate/range query được bảo vệ thế nào.
7. Serializable failure được trả về bằng lỗi nào.
8. Có cần retry toàn bộ transaction hay không.

## 6. MVCC và snapshot isolation

Multi-Version Concurrency Control (MVCC) là kỹ thuật database giữ nhiều phiên bản của một hàng để transaction đọc một phiên bản phù hợp với snapshot của nó.

Thay vì buộc mọi reader chờ writer hoặc ngược lại, MVCC có thể cho reader đọc phiên bản đã commit trước đó trong khi writer tạo phiên bản mới.

~~~text
Row version:
v1: balance = 100  (committed)
v2: balance = 120  (new version by T2)

T1 snapshot sees v1
T2 writes v2 and commits
T1 may continue seeing v1
New transaction sees v2
~~~

Cách quản lý version, vacuum/garbage collection và snapshot visibility phụ thuộc database.

### 6.1. Snapshot isolation

Snapshot isolation thường cho mỗi transaction một snapshot nhất quán của dữ liệu đã commit tại một thời điểm xác định. Các lần đọc trong transaction nhìn cùng snapshot, cộng với thay đổi do chính transaction đó tạo ra theo semantics của database.

Lợi ích:

- Reader ít bị writer chặn trong nhiều tình huống.
- Một transaction có thể đọc nhiều bảng trên cùng một góc nhìn.
- Giảm read skew.
- Phù hợp với nhiều workload đọc/ghi.

Nhưng snapshot isolation không đồng nghĩa serializable. Hai transaction có thể đọc cùng một snapshot rồi ghi các hàng khác nhau, khiến invariant liên hàng bị phá vỡ như ví dụ write skew.

### 6.2. Read-your-writes

Một transaction thường nhìn thấy những thay đổi mà chính nó đã thực hiện, dù các thay đổi đó chưa commit.

Đây là read-your-writes consistency. Nó không có nghĩa transaction nhìn thấy mọi thay đổi mới nhất từ các transaction khác.

Khi debug, cần phân biệt:

- Giá trị transaction vừa ghi.
- Giá trị đã commit bởi transaction khác.
- Giá trị snapshot của transaction hiện tại.
- Giá trị có thể đang được cache hoặc đọc từ replica.

### 6.3. Snapshot lifetime

Snapshot có thể được giữ trong suốt transaction hoặc chỉ trong một statement tùy isolation và database.

Transaction dài có thể giữ lại các phiên bản cũ lâu hơn, làm tăng chi phí lưu version, cleanup hoặc vacuum. Vì vậy, không nên mở transaction rồi giữ qua một luồng xử lý dài, chờ người dùng hoặc gọi mạng lâu.

## 7. Locking và kiểm soát xung đột

Locking là một cách kiểm soát đồng thời. Database đặt khóa trên dữ liệu hoặc phạm vi để ngăn các thao tác xung đột diễn ra cùng lúc.

### 7.1. Pessimistic locking

Pessimistic locking giả định xung đột có thể xảy ra và khóa tài nguyên trước khi cập nhật.

Ví dụ:

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE id = 7
FOR UPDATE;

UPDATE account
SET balance = balance - 10
WHERE id = 7;

COMMIT;
~~~

SELECT FOR UPDATE yêu cầu khóa hàng theo semantics của database. Transaction khác muốn cập nhật hàng đó có thể phải chờ cho tới khi khóa được giải phóng.

Dùng locking khi:

- Xung đột có khả năng cao.
- Thao tác đọc rồi ghi phải bảo vệ cùng một hàng.
- Chờ khóa chấp nhận được.
- Cần tuần tự hóa một vùng dữ liệu cụ thể.

### 7.2. Optimistic concurrency control

Optimistic concurrency control cho phép nhiều transaction đọc và tính toán, sau đó kiểm tra xem dữ liệu có thay đổi kể từ lúc đọc hay không trước khi ghi.

Một cách phổ biến là version column:

~~~sql
UPDATE inventory
SET quantity = 8,
    version = version + 1
WHERE id = 42
  AND version = 5;
~~~

Nếu số hàng bị cập nhật là 0, version đã thay đổi hoặc hàng không còn phù hợp. Ứng dụng cần đọc lại, tính toán lại hoặc báo conflict.

Trong ORM, cơ chế này thường được gọi là optimistic locking và có thể được triển khai bằng version field.

### 7.3. Atomic update

Nếu nghiệp vụ chỉ cần tăng hoặc giảm một giá trị, hãy để database thực hiện phép cập nhật nguyên tử:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE id = 42
  AND quantity >= 1;
~~~

Số hàng được cập nhật cho biết thao tác có thành công theo điều kiện hay không. Cách này tránh mẫu read-modify-write ở phía ứng dụng vốn dễ bị lost update.

### 7.4. Deadlock

Deadlock xảy ra khi các transaction giữ khóa và chờ khóa do transaction khác giữ theo một vòng chờ.

Ví dụ:

~~~text
T1 holds lock A, waits for B
T2 holds lock B, waits for A
~~~

Database thường phát hiện deadlock và hủy một transaction để phá vòng chờ.

Giảm nguy cơ bằng cách:

- Truy cập nhiều hàng theo thứ tự nhất quán.
- Giữ transaction ngắn.
- Không gọi dịch vụ bên ngoài khi đang giữ lock.
- Chỉ khóa phạm vi cần thiết.
- Có retry có giới hạn khi nhận lỗi deadlock phù hợp.

Không nên retry mọi lỗi database một cách mù quáng. Cần phân biệt deadlock, serialization failure, constraint violation và lỗi kết nối.

## 8. Bảo vệ invariant liên hàng

Một lỗi thiết kế thường gặp là kiểm tra invariant bằng SELECT rồi cập nhật nhiều hàng mà không bảo vệ điều kiện giữa hai bước.

Ví dụ quy tắc hạn mức: tổng số tiền đang giữ chỗ không vượt 1.000.

~~~text
Current reservations = 900
T1 reads total = 900
T2 reads total = 900

T1 reserves 80
T2 reserves 80

Final total = 1,060
~~~

Mỗi transaction riêng lẻ đều thấy còn 100 hạn mức và nghĩ rằng đặt 80 là hợp lệ. Kết hợp hai transaction làm tổng vượt giới hạn.

Các cách bảo vệ có thể gồm:

- Dùng một hàng quota tổng và atomic conditional update.
- Khóa hàng đại diện cho invariant trước khi kiểm tra.
- Dùng serializable isolation.
- Mô hình hóa invariant thành constraint có thể được database bảo vệ.
- Thiết kế reservation ledger và cơ chế phân bổ có tính đồng thời rõ ràng.

Không phải mọi invariant có thể được diễn đạt bằng CHECK constraint đơn giản, đặc biệt khi cần tổng hợp nhiều hàng. Cần chọn concurrency control dựa trên phạm vi dữ liệu mà invariant phụ thuộc.

## 9. Chọn isolation level theo yêu cầu nghiệp vụ

Không nên chọn mức mạnh nhất cho mọi truy vấn hoặc mức yếu nhất chỉ vì hiệu năng. Hãy xác định điều gì phải đúng.

| Nhu cầu | Cân nhắc |
|---|---|
| Đọc danh sách độc lập, chấp nhận dữ liệu thay đổi giữa các statement | READ COMMITTED có thể đủ |
| Nhiều lần đọc cần cùng góc nhìn trong transaction | REPEATABLE READ hoặc snapshot semantics phù hợp |
| Cập nhật một hàng theo giá trị hiện tại | Atomic update hoặc optimistic/pessimistic locking |
| Bảo vệ invariant liên hàng phức tạp | SERIALIZABLE hoặc khóa/constraint được thiết kế rõ |
| Đọc báo cáo cần snapshot nhất quán | Snapshot transaction hoặc snapshot export phù hợp |
| Workload xung đột cao, cần throughput | Đo contention, lock scope, retry và mức isolation |

### 9.1. Bắt đầu từ invariant

Hãy viết quy tắc nghiệp vụ dưới dạng điều kiện có thể kiểm tra:

- Số dư không được âm.
- Mỗi đơn hàng chỉ được thanh toán một lần.
- Luôn có ít nhất một nhân viên trực.
- Tổng reservation không vượt quota.
- Một mã coupon chỉ được dùng tối đa N lần.

Sau đó xác định dữ liệu nào tham gia invariant và các transaction nào có thể thay đổi dữ liệu đó đồng thời.

### 9.2. Chọn cơ chế nhỏ nhất vẫn bảo vệ được invariant

Nếu invariant chỉ liên quan một hàng, atomic update hoặc row lock có thể đủ.

Nếu invariant liên quan nhiều hàng, cần xem xét predicate/range locking, serializable transaction hoặc một hàng điều phối đại diện.

Không nên tăng isolation toàn hệ thống nếu chỉ một thao tác nhỏ cần bảo vệ đặc biệt. Có thể cấu hình isolation theo transaction hoặc theo use case nếu framework và database hỗ trợ.

## 10. Dữ liệu đọc từ replica, cache và hệ thống khác

Isolation trong database không tự bảo đảm mọi nguồn dữ liệu của ứng dụng đều nhìn cùng một trạng thái.

### 10.1. Replica lag

Một read replica có thể cập nhật chậm hơn primary. Sau khi ghi thành công vào primary, lần đọc từ replica có thể chưa thấy thay đổi vừa commit.

Điều này tạo ra read-after-write inconsistency ở cấp ứng dụng, dù transaction trên primary đã commit đúng.

Nếu nghiệp vụ cần đọc ngay dữ liệu vừa ghi, có thể:

- Đọc từ primary trong khoảng thời gian cần thiết.
- Dùng cơ chế session consistency hoặc replication position nếu database hỗ trợ.
- Trả dữ liệu vừa ghi từ kết quả command thay vì đọc lại replica.
- Chấp nhận eventual consistency và thể hiện trạng thái chờ trong UI.

### 10.2. Cache

Cache có thể chứa giá trị cũ sau khi database đã commit.

Nếu cache invalidation diễn ra trước commit, một reader có thể tải lại dữ liệu cũ từ database rồi ghi ngược vào cache. Nếu invalidation không xảy ra, cache tiếp tục phục vụ giá trị stale.

Cần xác định cache consistency contract:

- Cache-aside.
- Write-through.
- Write-behind.
- TTL-based expiration.
- Event-driven invalidation.

Không nên giả định transaction database và cache update là một atomic transaction trừ khi có cơ chế tích hợp thực sự bảo đảm điều đó.

### 10.3. Nhiều nguồn dữ liệu

Một màn hình có thể kết hợp:

- Database chính.
- Read replica.
- Redis.
- Search index.
- API dịch vụ khác.

Mỗi nguồn có thể có snapshot và độ trễ riêng. Một kết quả tổng hợp có thể không phản ánh cùng một thời điểm toàn cục.

Nếu nghiệp vụ cần một góc nhìn nhất quán, hãy xác định nguồn chân lý và cơ chế đồng bộ, hoặc thiết kế giao diện để thể hiện dữ liệu có thể trễ.

## 11. Transaction boundary và side effect bên ngoài

Một transaction database không tự mở rộng tính nguyên tử sang HTTP service, message broker, email hoặc filesystem.

Ví dụ không an toàn:

~~~text
BEGIN DATABASE TRANSACTION
  1. Insert order
  2. Call payment service
  3. Send confirmation email
  4. Update inventory
COMMIT
~~~

Nếu payment service đã thu tiền nhưng bước update inventory thất bại và database rollback, database có thể không có order trong khi thanh toán bên ngoài đã xảy ra.

Ngược lại, nếu email đã gửi nhưng commit database thất bại, khách hàng nhận thông báo cho một đơn hàng không tồn tại.

### 11.1. Không giữ transaction mở trong khi chờ mạng lâu

Gọi HTTP service bên ngoài trong transaction có thể:

- Giữ row lock lâu.
- Tăng thời gian transaction.
- Tăng deadlock và contention.
- Làm rollback database nhưng không hoàn tác request đã gửi.
- Làm transaction phụ thuộc vào availability của hệ thống khác.

Nên giữ transaction database ngắn và đặt ranh giới side effect rõ ràng.

### 11.2. Transactional outbox

Transactional outbox giải quyết khoảng trống giữa commit database và gửi message.

Trong cùng một database transaction:

1. Ghi order.
2. Ghi một outbox event mô tả OrderCreated.
3. Commit cả hai.

Một publisher riêng đọc outbox và gửi message tới broker. Sau khi gửi thành công, publisher đánh dấu event đã được xử lý hoặc lưu trạng thái tương ứng.

~~~text
Application transaction
    |
    +--> INSERT order
    |
    +--> INSERT outbox event
    |
    +--> COMMIT
             |
             v
       Outbox publisher
             |
             v
         Message broker
             |
             v
          Consumer
~~~

Vì order và outbox event nằm trong cùng transaction database, không xảy ra tình huống order commit nhưng event chưa được ghi vào outbox do hai thao tác database tách rời.

Publisher vẫn có thể gửi lặp nếu gặp lỗi sau khi broker nhận message nhưng trước khi publisher ghi nhận đã gửi. Vì vậy consumer cần idempotent hoặc có cơ chế deduplication.

### 11.3. Idempotent consumer

Consumer nên xử lý message theo cách có thể nhận lại cùng event mà không tạo tác dụng phụ trùng.

Một cách phổ biến là lưu event ID đã xử lý trong database cùng transaction với thay đổi nghiệp vụ:

~~~text
BEGIN
  Check event_id
  If already processed:
      return existing result
  Else:
      apply business update
      insert processed_event(event_id)
COMMIT
~~~

Unique constraint trên event ID có thể giúp bảo vệ khỏi hai lần xử lý đồng thời.

## 12. Saga và quy trình nhiều bước

Khi một nghiệp vụ đi qua nhiều dịch vụ hoặc database độc lập, một transaction ACID duy nhất thường không thể bao trùm tất cả.

Saga chia quy trình thành nhiều local transaction. Mỗi bước commit riêng và có thể có một compensating action để xử lý khi bước sau thất bại.

Ví dụ đặt hàng:

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Charge payment
    |
    v
Arrange shipment
    |
    v
Confirm order
~~~

Nếu charge payment thất bại sau khi inventory đã được reserve, saga có thể chạy hành động bù để release inventory.

### 12.1. Compensation không phải rollback nguyên tử

Compensating action là một thao tác nghiệp vụ mới nhằm đưa hệ thống về trạng thái chấp nhận được. Nó không xóa lịch sử sự kiện đã xảy ra và không bảo đảm mọi side effect được đảo ngược hoàn hảo.

Ví dụ:

- Hoàn tiền không xóa được việc ngân hàng đã từng ghi nhận giao dịch.
- Hủy shipment không bảo đảm kiện hàng chưa rời kho.
- Gửi email xin lỗi không thu hồi được email ban đầu.

Saga cần xác định rõ:

- Các bước và trạng thái.
- Timeout.
- Retry policy.
- Compensation cho từng bước.
- Bước nào không thể bù.
- Cách xử lý khi compensation cũng thất bại.
- Cách người vận hành can thiệp thủ công.

### 12.2. Orchestration và choreography

- Orchestration: một coordinator quyết định bước tiếp theo và theo dõi kết quả.
- Choreography: các dịch vụ phản ứng với event của nhau mà không có một coordinator trung tâm.

Orchestration dễ quan sát trạng thái quy trình nhưng tạo thêm thành phần điều phối. Choreography giảm phụ thuộc trung tâm nhưng có thể khó theo dõi luồng và phát hiện vòng event.

Dù chọn cách nào, cần correlation ID, event ID, idempotency và trạng thái quy trình có thể truy vấn.

## 13. Retry khi transaction thất bại

Một số database hủy transaction vì serialization failure hoặc deadlock. Ứng dụng có thể cần chạy lại transaction.

Retry đúng cách cần:

- Nhận diện lỗi có thể retry.
- Retry toàn bộ transaction từ đầu, không chỉ câu lệnh cuối nếu các lần đọc trước đã dùng snapshot cũ.
- Dùng giới hạn số lần retry.
- Áp dụng backoff và jitter khi phù hợp.
- Không lặp side effect bên ngoài database một cách vô điều kiện.
- Bảo đảm command có idempotency key nếu client có thể gửi lại.

Ví dụ logic khái quát:

~~~text
for attempt in bounded attempts:
    BEGIN
    try:
        read required state
        validate invariant
        write changes
        COMMIT
        return success
    catch retryable concurrency failure:
        ROLLBACK
        wait with backoff
        retry from BEGIN
    catch non-retryable failure:
        ROLLBACK
        return error
~~~

Không nên retry constraint violation do dữ liệu không hợp lệ như thể đó là lỗi contention. Cũng không nên retry vô hạn vì có thể làm hệ thống quá tải khi database đang có xung đột cao.

## 14. Isolation trong Spring và ứng dụng Java

Spring có thể khai báo ranh giới transaction bằng annotation hoặc TransactionTemplate. Ví dụ:

~~~java
@Service
public class AccountService {
    private final AccountRepository repository;

    public AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.REPEATABLE_READ)
    public AccountSummary summarize(long accountId) {
        Account account = repository.findById(accountId);
        List<Entry> entries = repository.findEntries(accountId);
        return summarize(account, entries);
    }
}
~~~

Isolation được yêu cầu cho transaction do Spring transaction manager quản lý. Hành vi thực tế phụ thuộc transaction manager, database và cách transaction được bắt đầu.

### 14.1. Propagation và transaction hiện có

Với propagation mặc định REQUIRED, method thường tham gia transaction hiện có nếu đã có một transaction bao quanh. Khi tham gia transaction hiện tại, isolation mới khai báo trên method bên trong không nhất thiết được áp dụng lại.

Nếu cần kiểm soát chặt, hãy hiểu propagation, transaction manager và cấu hình validateExistingTransaction tương ứng. Không nên cho rằng annotation isolation trên mọi method lồng nhau luôn tạo ra một transaction với mức riêng.

### 14.2. Self-invocation và proxy boundary

Trong cấu hình proxy mặc định, lời gọi method nội bộ từ cùng instance có thể không đi qua proxy Spring. Khi đó annotation @Transactional trên method được gọi nội bộ có thể không được áp dụng như mong đợi.

Hãy đặt transaction boundary ở method được gọi qua proxy hoặc dùng cách điều phối transaction phù hợp. Unit test trực tiếp gọi object không có Spring context cũng không tự kiểm tra semantics của transaction proxy.

### 14.3. Kiểm thử transaction thật

H2 hoặc database in-memory có thể khác database production về isolation, locking, MVCC và SQL semantics. Với logic phụ thuộc vào concurrency, nên có integration test trên cùng engine hoặc môi trường tương thích với production.

## 15. Kiểm thử isolation và concurrency

Một unit test chạy tuần tự thường không phát hiện được anomaly do hai transaction xen kẽ. Cần kiểm thử nhiều transaction đồng thời với điểm đồng bộ có kiểm soát.

### 15.1. Dùng barrier để tái hiện interleaving

Một test có thể tổ chức:

1. T1 đọc dữ liệu và chờ barrier.
2. T2 đọc dữ liệu, cập nhật và commit.
3. T1 tiếp tục cập nhật hoặc đọc lại.
4. Kiểm tra kết quả cuối và trạng thái transaction.

Không dùng sleep cố định để giả định thứ tự thread. Dùng CountDownLatch, CyclicBarrier hoặc cơ chế đồng bộ tương ứng để xác định rõ điểm mỗi transaction đã đạt tới.

### 15.2. Các kịch bản nên kiểm thử

- Dirty read: transaction đọc dữ liệu chưa commit có bị ngăn không?
- Non-repeatable read: cùng hàng có giữ nguyên giá trị trong transaction không?
- Phantom: predicate query có thể thấy thêm hàng không?
- Lost update: hai cập nhật đồng thời có làm mất thay đổi không?
- Write skew: invariant liên hàng có bị vi phạm không?
- Deadlock: lỗi được nhận diện và xử lý ra sao?
- Serialization failure: transaction có retry đúng toàn bộ không?
- Replica lag: read-after-write có được bảo đảm theo yêu cầu không?
- Outbox duplicate: consumer xử lý lặp có tạo tác dụng phụ trùng không?

### 15.3. Kiểm thử theo database engine

Cùng một test có thể cho kết quả khác giữa PostgreSQL, MySQL, SQL Server, Oracle hoặc một database in-memory.

Cần ghi nhận:

- Database engine và version.
- Isolation level được cấu hình thực tế.
- Autocommit và transaction boundary.
- Lock timeout và deadlock policy.
- Replica hay primary được truy vấn.
- ORM có flush hoặc batch update vào thời điểm nào.

Không nên dùng một bài test trên H2 để khẳng định production PostgreSQL hoặc MySQL có cùng hành vi đồng thời.

## 16. Quan sát và chẩn đoán vấn đề isolation

Các dấu hiệu thường gặp:

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Số dư hoặc tồn kho sai khi tải cao | Lost update, atomicity của update, locking |
| Báo cáo cộng các giá trị không khớp | Read skew, snapshot boundary |
| Vi phạm invariant dù mỗi request riêng lẻ hợp lệ | Write skew hoặc race condition |
| Request chờ lâu | Lock contention, transaction dài |
| Deadlock | Thứ tự khóa, phạm vi khóa, transaction overlap |
| Serialization failure | Serializable validation hoặc xung đột snapshot |
| Đọc sau ghi thấy dữ liệu cũ | Replica lag hoặc cache stale |
| Message bị xử lý hai lần | Outbox delivery semantics, consumer idempotency |

Nên thu thập:

- Transaction duration.
- Lock wait duration.
- Deadlock count.
- Serialization retry count.
- Query latency.
- Connection pool saturation.
- Replica replay lag.
- Cache hit/miss và invalidation delay.
- Outbox backlog và số lần delivery lại.

Log không nên ghi dữ liệu nhạy cảm không cần thiết. Có thể dùng transaction ID, request ID, correlation ID và entity key đã được bảo vệ để nối các sự kiện.

## 17. Những hiểu lầm thường gặp

**"Transaction là chạy tuần tự."** Không đúng. Database có thể chạy transaction đồng thời và dùng concurrency control để duy trì isolation.

**"READ COMMITTED nghĩa là mọi lần đọc trong transaction thấy cùng dữ liệu."** Không đúng. Nhiều database tạo snapshot theo statement nên hai SELECT có thể thấy các trạng thái đã commit khác nhau.

**"REPEATABLE READ luôn có cùng semantics ở mọi database."** Không đúng. Cách triển khai MVCC, locking và xử lý phantom khác nhau.

**"Snapshot isolation tương đương SERIALIZABLE."** Không đúng. Snapshot nhất quán vẫn có thể cho phép write skew và serialization anomaly.

**"Không có dirty read nghĩa là không có lost update."** Không đúng. Đây là những anomaly khác nhau; cần atomic update, locking, version check hoặc mức cô lập phù hợp.

**"Khóa các hàng đã đọc luôn ngăn phantom."** Không nhất thiết. Một hàng mới có thể được chèn vào predicate range nếu database không bảo vệ phạm vi đó.

**"Rollback database sẽ hoàn tác email và HTTP request."** Không đúng. Side effect bên ngoài cần outbox, saga, compensation hoặc cơ chế tích hợp transaction phù hợp.

**"Retry câu SQL cuối là đủ."** Không đúng nếu quyết định ghi dựa trên snapshot và các lần đọc trước. Thường cần retry toàn bộ transaction.

**"Serializable luôn là lựa chọn tốt nhất."** Không phải lúc nào cũng vậy. Nó tăng bảo đảm nhưng có thể tăng blocking, abort và retry; cần đánh giá workload.

**"Một transaction dài giúp mọi thứ nhất quán hơn."** Không đúng. Transaction dài có thể giữ snapshot và lock lâu, làm tăng contention và chi phí quản lý version.

**"Database in-memory cho kết quả concurrency giống production."** Không bảo đảm. Isolation và locking semantics có thể khác engine thật.

## 18. Quy trình chọn và xác minh isolation

Khi thiết kế một thao tác nghiệp vụ có đọc/ghi đồng thời, hãy đi theo trình tự:

1. **Viết invariant**: điều kiện nào phải luôn đúng sau commit?
2. **Liệt kê dữ liệu liên quan**: hàng, tập hàng, predicate và bảng nào tham gia invariant?
3. **Xác định interleaving**: transaction khác có thể đọc hoặc ghi dữ liệu đó cùng lúc không?
4. **Chọn snapshot assumption**: cần đọc đã commit theo statement hay cần một snapshot ổn định xuyên transaction?
5. **Chọn concurrency control**: atomic update, optimistic version, row lock, range/predicate lock hoặc serializable.
6. **Xác định failure mode**: lock timeout, deadlock, serialization failure hay constraint violation.
7. **Thiết kế retry**: chỉ retry lỗi phù hợp, retry toàn transaction và giới hạn số lần.
8. **Tách side effect**: không giả định rollback database có thể hoàn tác dịch vụ bên ngoài.
9. **Dùng outbox hoặc saga**: khi cần truyền event hoặc phối hợp nhiều resource manager.
10. **Kiểm thử interleaving**: dùng barrier và database engine tương thích production.
11. **Quan sát workload**: đo lock wait, transaction duration, retry và replica lag.
12. **Tài liệu hóa hợp đồng nhất quán**: nói rõ dữ liệu nào có thể stale và thao tác nào yêu cầu read-after-write.

## Kết luận

Isolation xác định những giả định mà một transaction có thể dùng khi quan sát dữ liệu trong lúc các transaction khác đang thay đổi dữ liệu. READ COMMITTED, REPEATABLE READ và SERIALIZABLE đưa ra các bảo đảm khác nhau; tên mức cô lập không đủ để suy ra mọi hành vi của một database cụ thể. Cần hiểu dirty read, non-repeatable read, phantom, lost update, read skew và write skew để biết loại lỗi nào có thể xuất hiện.

MVCC và snapshot isolation giúp nhiều workload đọc/ghi đồng thời hiệu quả, nhưng snapshot nhất quán không tự bảo vệ mọi invariant liên hàng. Khi cần, hãy dùng atomic update, optimistic version, locking hoặc serializable transaction và kiểm thử các interleaving thực tế.

Cuối cùng, transaction database chỉ kiểm soát những thay đổi nằm trong phạm vi resource manager của nó. Email, HTTP request, message broker và dịch vụ bên ngoài cần ranh giới riêng như transactional outbox, idempotent consumer hoặc saga. Một thiết kế khai báo đáng tin cậy phải nói rõ transaction nhìn thấy dữ liệu nào, invariant nào được bảo vệ, side effect nào có thể xảy ra và cách hệ thống phục hồi khi có xung đột hoặc lỗi.
